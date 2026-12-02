# Quyền truy cập trên thiết bị

> **Chương:** Ứng dụng di động và thiết bị  
> **Phạm vi:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, giới hạn chia sẻ, lưu giữ, xóa dữ liệu, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao quyền truy cập trên thiết bị là vấn đề privacy?

Ứng dụng di động thường cần sử dụng các tài nguyên do hệ điều hành quản lý: vị trí, camera, micro, thư viện ảnh, danh bạ, lịch, kết nối Bluetooth hoặc thiết bị lân cận. Những tài nguyên này có thể chứa thông tin riêng tư của người dùng và cả **người thứ ba**: ảnh chụp bạn bè, số điện thoại trong danh bạ, giọng nói của người xung quanh hoặc địa điểm mà người dùng đã đi qua.

Ví dụ, ứng dụng giao hàng cần vị trí để gợi ý địa chỉ nhận hàng. Nếu ứng dụng xin quyền vị trí chính xác liên tục ở chế độ nền ngay khi vừa mở, người dùng có thể hiểu lầm rằng theo dõi mọi nơi là điều bắt buộc để đặt một đơn hàng. Trong khi đó, tính năng chọn địa chỉ bằng tay có thể đáp ứng cùng mục đích mà không cần đọc GPS.

**Quyền truy cập trên thiết bị (device permission)** là một lớp bảo vệ ở ranh giới giữa ứng dụng và tài nguyên thiết bị. Người dùng có thể cho phép, từ chối hoặc thay đổi phạm vi truy cập theo cơ chế mà hệ điều hành cung cấp. Tuy nhiên, **được hệ điều hành cấp quyền không đồng nghĩa ứng dụng được phép dùng dữ liệu cho mọi mục đích**. Việc xử lý, chia sẻ, lưu giữ và sử dụng dữ liệu còn phải phù hợp với thông báo, lựa chọn của người dùng và các nghĩa vụ pháp lý áp dụng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác biệt giữa quyền hệ điều hành, phân quyền nghiệp vụ và cơ sở xử lý dữ liệu cá nhân.
2. Nhận diện rủi ro quyền riêng tư của các tài nguyên thiết bị phổ biến.
3. Áp dụng nguyên tắc **least privilege**, yêu cầu đúng ngữ cảnh và giới hạn thời gian truy cập.
4. Thiết kế luồng xin quyền, từ chối, giới hạn một phần, thay đổi và thu hồi quyền.
5. Đề xuất biện pháp kỹ thuật ngăn ứng dụng hoặc SDK thu thập dữ liệu ngoài mục đích.
6. Kiểm thử khả năng đáp ứng Privacy by Design, xóa dữ liệu và quyền của chủ thể dữ liệu.

## 2. Phân biệt ba lớp quyết định thường bị nhầm lẫn

| Lớp | Quyết định điều gì? | Ví dụ | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Quyền hệ điều hành** | Ứng dụng có được truy cập tài nguyên thiết bị ở mức hệ điều hành cho phép không? | Cho ứng dụng dùng camera hoặc vị trí khi đang sử dụng. | Phạm vi và trạng thái phụ thuộc phiên bản, nền tảng và lựa chọn của người dùng. |
| **Phân quyền trong ứng dụng** | Người dùng/tài khoản nào được thao tác với dữ liệu hoặc tính năng nghiệp vụ? | Nhân viên hỗ trợ chỉ xem trạng thái đơn, không xem ảnh giấy tờ đã tải lên. | Dù có quyền camera, ứng dụng vẫn phải kiểm tra quyền đọc/ghi dữ liệu tại máy chủ. |
| **Cơ sở, mục đích và lựa chọn xử lý dữ liệu** | Tổ chức được phép thu thập, sử dụng, chia sẻ, lưu giữ dữ liệu với mục đích nào? | Vị trí chỉ để gợi ý điểm giao; không dùng để phân tích hành trình quảng cáo ngoài phạm vi được phép. | Hộp thoại “Allow location” không thay thế thông báo quyền riêng tư và các yêu cầu pháp lý liên quan. |

Ví dụ: người dùng bấm “Cho phép dùng ảnh” để đính kèm biên nhận vào yêu cầu hỗ trợ. Hành động này không tự cho phép ứng dụng quét toàn bộ ảnh có sẵn, phân tích khuôn mặt, giữ ảnh vô thời hạn hoặc gửi ảnh cho mạng quảng cáo. **Phạm vi kỹ thuật và phạm vi mục đích xử lý phải được kiểm soát đồng thời.**

### 2.1. “Không xin permission” không có nghĩa là “không xử lý dữ liệu cá nhân”

Một ứng dụng có thể nhận dữ liệu qua API, bộ chọn tệp của hệ điều hành, clipboard do người dùng chủ động dán, thông báo đẩy hoặc SDK có sẵn. Một số luồng không cần hộp thoại quyền rộng nhưng vẫn có thể thu thập dữ liệu cá nhân. Ngược lại, một quyền hệ điều hành có thể được cấp mà ứng dụng chưa thực sự sử dụng tài nguyên.

Do đó, đánh giá privacy phải dựa trên **dữ liệu thực sự được truy cập và luồng xử lý thực tế**, không chỉ danh sách permission trong cấu hình ứng dụng.

## 3. Những loại tài nguyên thiết bị cần quản lý cẩn trọng

| Tài nguyên | Dữ liệu/rủi ro có thể phát sinh | Thiết kế giảm thu thập và kiểm soát |
| --- | --- | --- |
| **Vị trí** | Tọa độ, lịch sử di chuyển, nơi ở/làm việc, thói quen, địa điểm nhạy cảm | Ưu tiên nhập địa chỉ, vị trí gần đúng, khi dùng tính năng; chỉ yêu cầu nền/chính xác nếu thực sự cần. |
| **Camera** | Ảnh tài liệu, gương mặt, không gian riêng tư, người xung quanh | Mở khi người dùng bắt đầu chụp; xem trước và cho xóa ảnh, không tự tải lên ngoài mục đích. |
| **Microphone** | Giọng nói, cuộc trò chuyện, âm thanh nền | Chỉ ghi khi người dùng yêu cầu, chỉ báo rõ trạng thái, dừng và giải phóng micro khi kết thúc. |
| **Ảnh/video** | Hình ảnh riêng tư, metadata địa điểm/thời gian, nội dung của người khác | Dùng bộ chọn ảnh/tệp cho từng mục được chọn thay vì truy cập toàn bộ thư viện. |
| **Danh bạ** | Tên, số, email và quan hệ xã hội của người dùng cùng người thứ ba | Cho nhập/sử dụng một liên hệ được chọn; tránh đồng bộ toàn bộ danh bạ nếu không thiết yếu. |
| **Lịch** | Thời gian, địa điểm, người tham dự, mô tả sự kiện | Ưu tiên thêm sự kiện cụ thể theo hành động của người dùng thay vì đọc toàn bộ lịch. |
| **Bluetooth/thiết bị lân cận** | Danh sách thiết bị, tín hiệu gần, tương tác có thể suy ra vị trí hay hành vi | Chỉ quét trong khoảng cần kết nối; lọc thiết bị phục vụ tính năng và dừng quét sau đó. |
| **Cảm biến và dữ liệu vận động** | Bước chân, hướng di chuyển, hoạt động thể chất, mẫu hành vi | Chỉ lấy chỉ số tối thiểu với tần suất phù hợp; không suy rộng thành hồ sơ cá nhân không cần thiết. |
| **Tệp/bộ nhớ** | Tài liệu, bản ghi âm, dữ liệu kinh doanh, ảnh và nội dung riêng tư | Dùng bộ chọn tệp, URI/phạm vi truy cập giới hạn; tránh quyền đọc toàn bộ bộ nhớ nếu không có lý do. |
| **Thông báo** | Nội dung thông báo trên màn hình khóa, tương tác và token nhận push | Cho người dùng chọn loại thông báo, giảm nội dung nhạy cảm và quản lý token an toàn. |
| **Dữ liệu sức khỏe/sinh trắc** | Sức khỏe, vận động, thông tin cực kỳ nhạy cảm; kết quả xác thực sinh trắc | Dùng API và quyền chuyên biệt của nền tảng, xử lý theo phạm vi và nghĩa vụ riêng; không thu dữ liệu gốc khi chỉ cần kết quả xác thực. |

**Cảnh báo về khả năng suy luận:** Dữ liệu không phải tên hay số điện thoại vẫn có thể tiết lộ danh tính và đời sống cá nhân. Ví dụ chuỗi tọa độ theo thời gian có thể cho thấy nơi ở, cơ sở khám chữa bệnh hoặc lịch làm việc; danh sách thiết bị Bluetooth gần người dùng có thể phản ánh nơi họ thường xuất hiện.

### 3.1. Dữ liệu về người khác cũng nằm trong phạm vi bảo vệ

Khi một người cho phép truy cập danh bạ, những người có thông tin trong danh bạ thường chưa trực tiếp tương tác với ứng dụng. Khi người dùng ghi âm cuộc họp hoặc tải ảnh nhóm lên, dữ liệu cũng có thể liên quan đến nhiều người. Quyết định thu thập phải cân nhắc quyền riêng tư của **chủ thể dữ liệu khác**, không mặc định người cầm điện thoại có quyền đồng ý thay cho tất cả.

## 4. Nguyên tắc Privacy by Design khi xin quyền

### 4.1. Chỉ xin khi chức năng thực sự cần: least privilege

Nguyên tắc **quyền tối thiểu** yêu cầu ứng dụng chỉ xin loại quyền, phạm vi và thời lượng cần cho chức năng đã được người dùng chủ động yêu cầu. Nếu có giải pháp ít xâm lấn hơn vẫn đạt mục tiêu, nên ưu tiên giải pháp đó.

| Nhu cầu | Cách xin quyền quá rộng | Thiết kế giảm quyền |
| --- | --- | --- |
| Người dùng chọn một ảnh đại diện | Yêu cầu đọc toàn bộ thư viện ảnh | Mở bộ chọn ảnh của hệ điều hành để chọn một ảnh. |
| Gợi ý địa chỉ giao hàng | Xin vị trí chính xác luôn bật ở nền | Cho nhập địa chỉ; nếu chọn định vị thì ưu tiên truy cập khi dùng tính năng và độ chính xác cần thiết. |
| Gửi mã QR đã lưu | Xin camera ngay khi mở ứng dụng | Cho chọn ảnh mã QR hoặc chỉ xin camera khi người dùng chọn “Quét QR”. |
| Tạo nhắc lịch | Đọc/ghi toàn bộ lịch | Dùng thao tác thêm sự kiện cụ thể hoặc màn hình chọn sự kiện theo API phù hợp. |
| Kết nối một thiết bị ngoại vi | Quét Bluetooth liên tục kể cả khi ứng dụng không dùng | Quét khi người dùng bấm “Kết nối”, giới hạn thời gian và dừng sau khi chọn. |
| Mời một người bạn | Tải toàn bộ danh bạ lên máy chủ | Cho chia sẻ liên kết mời hoặc chọn một liên hệ qua giao diện hệ điều hành. |

**Không thể thay tính năng bằng giải pháp ít quyền trong mọi trường hợp.** Ví dụ ứng dụng dẫn đường đang hoạt động cần cập nhật vị trí thường xuyên; thiết bị hỗ trợ an toàn có thể có nhu cầu nền cụ thể. Nhưng trường hợp ngoại lệ phải được giải thích và đánh giá riêng về mục đích, mức độ chính xác, thời lượng và rủi ro.

### 4.2. Xin quyền đúng thời điểm (just-in-time)

Không nên mở ứng dụng lần đầu rồi đồng loạt xin camera, micro, vị trí, danh bạ và thông báo dù người dùng chưa biết mình sẽ dùng chức năng nào. Một luồng hợp lý:

1. Người dùng chủ động chọn tính năng, ví dụ **“Quét mã QR”**.
2. Ứng dụng giải thích ngắn gọn: “Cho phép camera để quét mã. Chúng tôi không tự tải hình ảnh quét lên máy chủ.”
3. Ứng dụng kiểm tra trạng thái quyền hiện tại.
4. Nếu chưa được cấp và hệ điều hành cho phép hỏi, ứng dụng hiển thị yêu cầu quyền hệ điều hành.
5. Nếu được cấp, ứng dụng mở camera phục vụ thao tác; nếu từ chối, hiển thị cách nhập mã thủ công hoặc chọn hình ảnh.
6. Khi tác vụ kết thúc, ứng dụng dừng phiên camera và giải phóng tài nguyên.

Cách này kết nối yêu cầu quyền với **mục đích dễ hiểu**, giúp người dùng đánh giá lựa chọn dựa trên nhu cầu thực tế thay vì bấm chấp thuận để thoát khỏi màn hình.

### 4.3. Cung cấp thông tin minh bạch mà không gây áp lực

Thông điệp trước khi xin quyền nên trả lời đủ ngắn:

- Quyền nào cần dùng?
- Dùng để làm gì và vào thời điểm nào?
- Dữ liệu có rời khỏi thiết bị không; nếu có, gửi đến đâu và vì sao?
- Nếu từ chối, tính năng nào không khả dụng và có phương án thay thế không?
- Người dùng có thể thay đổi lựa chọn ở đâu?

Không nên dùng thông báo gây hiểu lầm như “Phải cho phép vị trí để an toàn” nếu chức năng chỉ dùng cho quảng cáo. Cũng không nên che nút từ chối, lặp yêu cầu liên tục hoặc làm chức năng không liên quan bị khóa nhằm ép người dùng chấp thuận.

## 5. Vòng đời và trạng thái của quyền thiết bị

Trạng thái quyền có thể khác nhau giữa Android, iOS, phiên bản hệ điều hành, loại tài nguyên và chính sách của thiết bị. Thiết kế ứng dụng cần hỗ trợ những trạng thái khái niệm sau:

| Trạng thái | Ý nghĩa | Hành vi ứng dụng nên có |
| --- | --- | --- |
| **Chưa yêu cầu (not determined)** | Người dùng chưa quyết định đối với yêu cầu liên quan | Chỉ xin khi chức năng được kích hoạt; giải thích ngữ cảnh. |
| **Được cấp đầy đủ** | Có thể truy cập trong phạm vi hệ điều hành cho phép | Chỉ sử dụng đúng mục đích và thời gian, vẫn áp dụng giới hạn nội bộ. |
| **Được cấp một phần** | Ví dụ chỉ ảnh được chọn, vị trí gần đúng hoặc chỉ khi đang dùng | Tôn trọng phạm vi; không tự coi đây là quyền toàn bộ. |
| **Được cấp tạm thời** | Quyền một lần hoặc theo phiên khi nền tảng hỗ trợ | Xử lý khi quyền hết hiệu lực; không phụ thuộc vào trạng thái được lưu trước đó. |
| **Từ chối** | Người dùng không cấp quyền | Giải thích ảnh hưởng và đưa phương án thay thế; tránh hỏi lặp vô hạn. |
| **Bị hạn chế/chặn ở cấp hệ thống** | Quyền không thể cấp do chính sách thiết bị, kiểm soát của phụ huynh hoặc cài đặt | Thông báo trung thực, hướng dẫn hợp lý nếu cần và tiếp tục phần chức năng không phụ thuộc quyền. |
| **Bị thu hồi sau khi cấp** | Người dùng đổi cài đặt hoặc hệ điều hành tự điều chỉnh | Ngừng truy cập, xử lý lỗi an toàn, làm mới UI và trạng thái tính năng. |

### 5.1. Mô hình trạng thái khái niệm

```mermaid
stateDiagram-v2
    [*] --> ChuaYeuCau
    ChuaYeuCau --> DangHoi: Người dùng bật chức năng
    DangHoi --> DayDu: Hệ điều hành cấp đầy đủ
    DangHoi --> GioiHan: Hệ điều hành cấp giới hạn
    DangHoi --> TuChoi: Người dùng từ chối
    DangHoi --> BiHanChe: Chính sách hệ thống hạn chế
    DayDu --> DaThuHoi: Người dùng/OS thu hồi
    GioiHan --> DaThuHoi: Người dùng/OS thu hồi
    DaThuHoi --> TuChoi: Không được truy cập tiếp
    TuChoi --> DangHoi: Xin lại khi còn được phép và có ngữ cảnh
    GioiHan --> DayDu: Người dùng mở rộng phạm vi
```

Đây là sơ đồ khái niệm; API thực tế có thể trả về trạng thái khác, không bảo đảm mọi chuyển trạng thái đều có hộp thoại hệ thống. **Không suy rằng vì lần trước đã được cấp nên lần này vẫn còn quyền**.

### 5.2. Quyền giới hạn cũng có thể đáp ứng yêu cầu

Người dùng có thể chọn chia sẻ một vài ảnh thay vì toàn bộ thư viện; chỉ chia sẻ vị trí gần đúng thay vì tọa độ chính xác; hoặc chỉ cho phép truy cập vị trí trong lúc ứng dụng đang sử dụng. Ứng dụng nên thiết kế được luồng phù hợp với phạm vi này.

Ví dụ app dự báo thời tiết có thể dự báo theo khu vực với vị trí gần đúng. Nếu người dùng chưa cấp vị trí, họ vẫn có thể tìm và chọn thành phố. Không có lý do tự động yêu cầu quyền chính xác và liên tục chỉ vì khả năng kỹ thuật cho phép.

### 5.3. Khi người dùng thu hồi quyền

Khi ứng dụng quay lại foreground hoặc bắt đầu thao tác mới, cần kiểm tra lại trạng thái. Nếu quyền đã bị thu hồi:

- Dừng truy cập tài nguyên và không gọi API như thể quyền vẫn còn.
- Vô hiệu hóa thao tác liên quan, giữ các phần ứng dụng khác hoạt động.
- Không tự bật lại SDK hoặc chuỗi xử lý cần quyền.
- Hiển thị lý do tính năng bị giới hạn và cách thay đổi qua cài đặt hệ điều hành khi phù hợp.
- Xử lý các yêu cầu đang chờ, bộ đệm, bản sao dữ liệu đã thu thập theo chính sách và quyền của chủ thể dữ liệu.

**Thu hồi quyền thiết bị thường ngăn truy cập tương lai; không tự xóa dữ liệu đã tải lên máy chủ.** Vì thế phải có cơ chế quản lý retention và yêu cầu xóa dữ liệu riêng.

## 6. Android và iOS: khác biệt cần tính đến khi thiết kế

Các nền tảng cung cấp bộ quyền, API và cơ chế trải nghiệm khác nhau, và các tính năng có thể thay đổi theo phiên bản. Nên dựa vào tài liệu nền tảng và thử trên các phiên bản hệ điều hành thực tế mà ứng dụng hỗ trợ.

### 6.1. Android

- Một số quyền nhạy cảm được yêu cầu **tại runtime**; ứng dụng cần khai báo quyền tương ứng khi API yêu cầu và kiểm tra trạng thái trước truy cập.
- Đối với vị trí, hệ điều hành có cơ chế về **gần đúng/chính xác**, **khi dùng ứng dụng/nền** và quyền **một lần** trên những phiên bản hỗ trợ. Quy trình xin quyền vị trí nền có thể được xử lý khác quyền khi sử dụng.
- Với ảnh và video, **system photo picker** là lựa chọn tốt khi người dùng chỉ chọn một hoặc vài tệp, thay vì xin quyền đọc toàn bộ media.
- Những phiên bản Android khác nhau có thể tách quyền theo loại media, Bluetooth/thiết bị lân cận hoặc thông báo. Không xây luồng chỉ dựa vào một permission duy nhất cho mọi phiên bản.
- Quyền có thể bị thu hồi qua Settings hoặc do cơ chế tự quản lý của nền tảng. Ứng dụng phải xử lý việc quyền biến mất trong lúc không chạy.

### 6.2. iOS/iPadOS

- Nhiều tài nguyên nhạy cảm yêu cầu ứng dụng khai báo **lý do sử dụng** bằng chuỗi mô tả dễ hiểu và dùng API xin quyền thích hợp. Mô tả không khớp hành vi sẽ làm người dùng khó hiểu và giảm tính minh bạch.
- Với vị trí, có các lựa chọn liên quan đến **thời điểm được truy cập** và **độ chính xác**; yêu cầu vị trí nền đòi hỏi giải thích và cấu hình theo đúng nhu cầu tính năng.
- Với ảnh, **Photos Picker/PHPicker** cho phép người dùng chọn nội dung cụ thể mà nhiều luồng không cần trao quyền đọc toàn bộ thư viện. Mức độ truy cập của thư viện ảnh có thể được giới hạn theo lựa chọn người dùng.
- Quyền camera, microphone, danh bạ, lịch hoặc dữ liệu sức khỏe có cơ chế riêng. Việc hiển thị thông tin lý do và xử lý trạng thái bị hạn chế phải phù hợp từng API.
- Một số cơ chế như yêu cầu liên quan đến **tracking qua ứng dụng và website** là quyết định riêng so với quyền camera, micro hay vị trí; không thay thế việc xác định mục đích và cơ sở xử lý dữ liệu.

### 6.3. Hai nguyên tắc chung

1. **Không đồng nhất API permission với logic nghiệp vụ.** Lớp nghiệp vụ nên diễn đạt “cần chọn một ảnh”, “cần vị trí gần đúng để gợi ý cửa hàng” thay vì luôn gọi “xin quyền toàn bộ thư viện” hoặc “xin vị trí chính xác”.
2. **Không đoán trạng thái từ hệ điều hành khác.** Cần adapter riêng theo nền tảng để kiểm tra, xin quyền, nhận thay đổi và hỗ trợ phương án thay thế. Một trạng thái “limited” trên một hệ có thể không tương ứng trực tiếp với trạng thái trên hệ còn lại.

## 7. Thiết kế luồng xin quyền theo hành động của người dùng

### 7.1. Ví dụ: chọn ảnh biên nhận

Một ứng dụng hoàn tiền yêu cầu người dùng đính kèm ảnh biên nhận. Các bước phù hợp:

1. Người dùng bấm **“Đính kèm biên nhận”**.
2. Ứng dụng hiển thị tùy chọn **“Chọn ảnh có sẵn”** hoặc **“Chụp ảnh mới”**.
3. Nếu chọn ảnh có sẵn, mở **bộ chọn ảnh hệ thống** và chỉ nhận ảnh người dùng chọn.
4. Nếu chụp mới, chỉ xin quyền camera vào lúc cần mở camera.
5. Hiển thị bản xem trước; cho người dùng xác nhận hoặc loại bỏ trước khi tải lên.
6. Xử lý metadata ảnh theo mục đích: nếu không cần tọa độ EXIF thì loại bỏ trước khi chia sẻ hoặc lưu dài hạn.
7. Lưu ảnh theo thời hạn hồ sơ yêu cầu; giới hạn quyền xem và có quy trình xóa khi phù hợp.

Luồng này không cần xem toàn bộ thư viện, quét ảnh khác hay tải album lên hệ thống. Nếu người dùng từ chối camera, thao tác **chọn ảnh có sẵn** vẫn hoạt động nếu nền tảng cho phép.

### 7.2. Ví dụ: gợi ý địa chỉ nhận hàng

| Trường hợp | Hành vi được khuyến nghị |
| --- | --- |
| Người dùng nhập địa chỉ thủ công | Không cần xin quyền vị trí. |
| Người dùng chọn “Dùng vị trí hiện tại” | Giải thích và chỉ yêu cầu vị trí ở phạm vi đáp ứng việc gợi ý địa chỉ. |
| Người dùng chỉ cấp vị trí gần đúng | Hiển thị vùng gợi ý; cho phép chỉnh địa chỉ. |
| Người dùng từ chối vị trí | Giữ chức năng nhập địa chỉ, mã bưu chính hoặc chọn điểm trên bản đồ. |
| Đang giao hàng và ứng dụng của tài xế cần định vị | Đánh giá riêng quyền foreground/background theo nhiệm vụ cụ thể, minh bạch và giới hạn thời gian. |
| Kết thúc tác vụ | Ngừng lấy vị trí liên tục; áp dụng thời hạn lưu đã công bố cho tọa độ được ghi nhận. |

**Không tự biến quyền vị trí thành cơ sở tạo hồ sơ hành vi.** Tần suất, độ chính xác, thời điểm đọc và phạm vi chia sẻ vị trí phải phù hợp với chức năng.

## 8. Ví dụ pseudocode: quản lý quyền theo mục đích

Thay vì gắn logic xử lý trực tiếp với một giá trị `permissionGranted` toàn cục, có thể thiết kế bộ điều phối theo **tính năng, phạm vi yêu cầu và mục đích xử lý**.

### 8.1. Kiểm tra và chỉ yêu cầu khi cần

```ts
// Pseudocode TypeScript, không phụ thuộc API Android/iOS cụ thể.
type DeviceCapability = "camera" | "microphone" | "location" | "photos";
type AccessStatus =
  | "not_determined"
  | "granted"
  | "limited"
  | "denied"
  | "restricted";

interface AccessRequest {
  capability: DeviceCapability;
  purpose: string;             // Mục đích nghiệp vụ được phê duyệt
  requestedScope: string;      // Ví dụ: camera-once, approximate-foreground
}

interface PermissionPlatform {
  check(request: AccessRequest): Promise<AccessStatus>;
  request(request: AccessRequest): Promise<AccessStatus>;
}

declare const platformPermissions: PermissionPlatform;
declare function showContextExplanation(request: AccessRequest): Promise<void>;
declare function offerAlternative(request: AccessRequest): void;

async function withDeviceAccess(
  request: AccessRequest,
  execute: () => Promise<void>
): Promise<boolean> {
  let status = await platformPermissions.check(request);

  if (status === "not_determined") {
    await showContextExplanation(request);
    status = await platformPermissions.request(request);
  }

  if (status === "granted") {
    // Mọi thao tác đọc phải vẫn tuân thủ mục đích và phạm vi đã định.
    await execute();
    return true;
  }

  if (status === "limited" && canFulfillWithLimitedAccess(request)) {
    await execute();
    return true;
  }

  offerAlternative(request);
  return false;
}

declare function canFulfillWithLimitedAccess(
  request: AccessRequest
): boolean;
```

Điểm quan trọng: logic xử lý phải đảm bảo `execute()` chỉ sử dụng khả năng thật sự được cấp. API hệ điều hành quyết định chính xác trạng thái; không thể tự gán `requestedScope` để tạo quyền. Với các quyền không còn hiển thị hộp thoại xin lại, ứng dụng chỉ hướng dẫn cách sửa trong Settings khi cần, không liên tục gọi API hoặc tự mở luồng gây phiền.

### 8.2. Phân tách quyền truy cập khỏi quyền chia sẻ dữ liệu

Ví dụ, việc chụp ảnh để gửi biên nhận có thể cần camera, nhưng chia sẻ cho bộ phận kiểm duyệt và thời gian giữ ảnh là quyết định xử lý riêng:

```text
request.cameraPermission()             # Hỏi OS tại thời điểm chụp
capturedImage = camera.capture()        # Xử lý cục bộ
preview(capturedImage)                  # Người dùng xem trước

if userConfirmsUpload():
    minimized = removeUnneededMetadata(capturedImage)
    uploadForPurpose(minimized, "verify_refund")
    applyRetentionPolicy("refund_document")
else:
    deleteTemporaryLocalImage(capturedImage)
```

Đây là mã giả mô tả luồng, **không phải triển khai bảo mật hoàn chỉnh**. Khi thực hiện thật cần xử lý ảnh tạm, bộ nhớ, truyền dữ liệu, lỗi mạng, người nhận và quyền xóa theo chính sách ứng dụng.

### 8.3. Nhật ký nên ghi gì?

```json
{
  "event": "device_permission_flow",
  "capability": "camera",
  "feature": "receipt_capture",
  "result": "denied",
  "request_id": "req-demo-42",
  "timestamp": "2026-11-30T03:00:00Z"
}
```

Mẫu trên chỉ minh họa. Tránh ghi hình ảnh, nội dung ghi âm, vị trí chính xác hoặc danh sách liên hệ vào log “để debug”. Ngay cả trạng thái quyền theo tài khoản cũng có thể tiết lộ hành vi sử dụng, nên chỉ ghi khi cần, giới hạn quyền truy cập và lưu giữ phù hợp. Không tự gắn các định danh trực tiếp như email, số điện thoại vào log.

## 9. Kiểm soát dữ liệu sau khi quyền đã được cấp

Quyền hệ điều hành chỉ quyết định liệu API cho phép truy cập; bên trong ứng dụng vẫn cần **data minimization và purpose limitation**. Các lớp kiểm soát nên bao gồm:

| Lớp | Kiểm soát đề xuất | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Điểm gọi API tài nguyên** | Chỉ khởi tạo sau hành động người dùng, đọc phạm vi tối thiểu, dừng khi kết thúc | Thu thập thừa hoặc theo dõi nền. |
| **Xử lý trong bộ nhớ** | Tránh giữ bản sao không cần, giải phóng camera/micro, hạn chế cache | Bị lộ nội dung từ bộ đệm/ảnh tạm. |
| **Bộ nhớ cục bộ** | Lưu có thời hạn, phân quyền, dùng cơ chế bảo vệ dữ liệu phù hợp của thiết bị | Dữ liệu bị đọc khi thiết bị bị mất hoặc qua bản sao lưu. |
| **Giao tiếp mạng** | Chỉ gửi khi có mục đích và quyền xử lý; truyền qua kênh an toàn | Ảnh, tọa độ hoặc danh bạ đi đến máy chủ không cần thiết. |
| **Backend và dịch vụ thứ ba** | Kiểm soát người nhận, trường được chia sẻ, retention, quyền truy cập | Nhà cung cấp SDK hoặc đối tác nhận dữ liệu ngoài phạm vi. |
| **Logging và analytics** | Chỉ ghi metadata cần thiết; không log payload thiết bị | Dữ liệu nhạy cảm tồn tại ở hệ thống giám sát rộng quyền. |
| **Xóa và quyền chủ thể** | Có quy trình xóa bản lưu, cache, bản sao, luồng xử lý tại bên nhận | Thu hồi quyền trên thiết bị nhưng dữ liệu cũ vẫn tồn tại vô thời hạn. |

### 9.1. Kiến trúc xử lý có kiểm soát

```mermaid
flowchart LR
    A[Người dùng chọn tính năng] --> B[Giải thích mục đích và phạm vi]
    B --> C[Kiểm tra / yêu cầu quyền OS]
    C -->|Được cấp phù hợp| D[Đọc tài nguyên tối thiểu]
    C -->|Từ chối / hạn chế| E[Phương án thay thế]
    D --> F[Kiểm tra mục đích và chọn dữ liệu cần thiết]
    F --> G[Xử lý cục bộ khi có thể]
    F --> H[Gửi dữ liệu cần thiết bằng kênh bảo vệ]
    H --> I[Lưu giữ theo thời hạn và quyền truy cập]
    I --> J[Thực hiện quyền, xóa / hạn chế khi áp dụng]
```

Một ứng dụng có thể xử lý ảnh OCR trực tiếp trên thiết bị mà không tải ảnh gốc lên máy chủ. Nếu mục đích chỉ cần số hóa tổng tiền trên biên nhận, có thể chỉ gửi trường đã trích xuất sau khi người dùng kiểm tra, thay vì toàn bộ ảnh. Đây là ví dụ **giảm thu thập ngay trong kiến trúc**.

### 9.2. Đối với SDK của bên thứ ba

SDK phân tích, quảng cáo, crash reporting hoặc thiết bị kết nối có thể sử dụng dữ liệu mà nhóm phát triển không trực tiếp gọi API. Trước khi tích hợp cần kiểm tra:

- SDK có tự khởi tạo, quét tài nguyên hoặc gửi metadata ngay khi ứng dụng mở không?
- Dữ liệu nào được thu, bởi ai, qua endpoint nào và cho mục đích gì?
- Có thể tắt chức năng không cần thiết, vô hiệu hóa nền và tách mục đích không?
- SDK có nhận permission chỉ vì ứng dụng được cấp một quyền rộng không?
- Có bản ghi trạng thái lựa chọn và cơ chế thực thi đến backend/nhà cung cấp không?

**Không mặc định hệ điều hành đã thay ứng dụng kiểm soát toàn bộ SDK.** Nếu một SDK dùng thông tin thiết bị hoặc telemetry không yêu cầu hộp thoại hệ điều hành, việc thu thập vẫn phải được đánh giá privacy. Nếu SDK sử dụng camera/vị trí thông qua quyền của ứng dụng, ứng dụng phải kiểm tra khả năng giới hạn mục đích và đường truyền thực tế.

## 10. Truy cập nền, vị trí và ghi âm: nhóm rủi ro cao

### 10.1. Foreground và background

**Foreground access** thường gắn với một tác vụ người dùng đang sử dụng. **Background access** có thể tiếp diễn khi ứng dụng không còn hiển thị, khiến người dùng khó nhận biết hành vi thu thập. Thiết kế background phải trả lời:

1. Có tác vụ người dùng kỳ vọng tiếp tục chạy ở nền không?
2. Cần loại dữ liệu nào, tần suất bao nhiêu, trong bao lâu?
3. Làm sao để người dùng thấy hoạt động, tạm dừng và kết thúc?
4. Có thể thay bằng cơ chế ít xâm lấn hơn như xử lý theo phiên hoặc theo sự kiện không?
5. Dữ liệu phát sinh nền được lưu và chia sẻ đến đâu?

Ví dụ, ứng dụng ghi lại lộ trình chạy bộ có thể cần vị trí khi người dùng bấm “Bắt đầu buổi chạy” và ứng dụng chuyển nền. Nhưng nên có thao tác “Kết thúc”, trạng thái đang ghi nhận dễ thấy và cơ chế dừng thu thập sau khi buổi chạy kết thúc.

### 10.2. Chính xác và gần đúng

Vị trí chính xác có thể tiết lộ địa chỉ hoặc hành trình rất cụ thể. Với tình huống hiển thị thời tiết theo khu vực hoặc cửa hàng gần nhất, vị trí gần đúng có thể đủ. Nếu cần xác định điểm đón chính xác, người dùng có thể chủ động đặt ghim trên bản đồ thay vì cho phép truy cập chính xác liên tục.

Một lựa chọn “chỉ vị trí gần đúng” không nên dẫn đến việc ứng dụng tìm cách tái dựng tọa độ chính xác bằng Wi-Fi, Bluetooth, địa chỉ IP hoặc fingerprinting để né phạm vi người dùng đã chọn. Các nguồn định vị gián tiếp vẫn phải chịu nguyên tắc mục đích và kiểm soát phù hợp.

### 10.3. Camera và micro

Với các tác vụ camera/micro, ứng dụng nên có tín hiệu UI rõ ràng khi bắt đầu và kết thúc, giải phóng tài nguyên ngay khi kết thúc và bảo vệ bản ghi tạm. Hệ điều hành có thể hiển thị chỉ báo sử dụng cảm biến, nhưng chỉ báo hệ thống **không thay thế** giải thích mục đích và kiểm soát upload trong ứng dụng.

Nếu ghi âm có thể thu tiếng của người xung quanh hoặc phiên họp, cần xem xét trách nhiệm đối với những người liên quan, quy định ghi âm áp dụng và cách người dùng được thông báo trước khi ghi.

## 11. Thông báo, tracking và các quyền dễ bị nhầm

### 11.1. Quyền thông báo không phải quyền dùng dữ liệu cho marketing

Một ứng dụng có thể xin quyền hiển thị push notification để báo trạng thái đơn hàng. Điều đó không tự cho phép gửi thông báo quảng cáo bất kỳ lúc nào. Nội dung, tần suất và loại thông báo phải tuân theo mục đích đã giải thích, lựa chọn người dùng và các quy định áp dụng.

Màn hình khóa có thể làm lộ nội dung nhạy cảm, ví dụ tiêu đề kết quả xét nghiệm hoặc thông điệp riêng tư. Với thông báo nhạy cảm, có thể hiển thị lời nhắc chung như “Bạn có thông tin mới trong ứng dụng”, rồi yêu cầu xác thực trước khi xem nội dung.

### 11.2. Quyền tracking là một vấn đề riêng

Theo dõi người dùng qua ứng dụng, website, định danh quảng cáo hoặc các kỹ thuật fingerprinting có rủi ro riêng. Một app được phép đọc vị trí để tìm cửa hàng không tự được quyền kết hợp lịch sử vị trí với mạng quảng cáo.

Do đó cần tách:

- **Quyền tài nguyên của hệ điều hành:** có thể đọc vị trí, camera, ảnh hay không.
- **Lựa chọn xử lý/track:** có được sử dụng hoặc chia sẻ dữ liệu cho analytics, quảng cáo, cá nhân hóa hay không.
- **Chính sách của nền tảng:** các hạn chế và thông báo bổ sung với hoạt động tracking.

Việc chọn “Không cho phép theo dõi quảng cáo” không đồng nghĩa mọi tính năng kỹ thuật của app đều phải ngừng; và việc chọn “Cho phép camera” cũng không có nghĩa người dùng đồng ý theo dõi quảng cáo.

## 12. Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu thiết bị

Quản lý permission có hiệu quả khi được nối với các giai đoạn dữ liệu đi qua.

| Giai đoạn | Câu hỏi phải trả lời | Kiểm soát thiết thực |
| --- | --- | --- |
| **Xác định mục đích** | Tính năng nào thật sự cần tài nguyên thiết bị? | Bỏ quyền không cần; ghi rõ mục đích và cách dùng. |
| **Thông báo và lựa chọn** | Người dùng hiểu quyền nào được xin và có phương án thay thế không? | Giải thích đúng ngữ cảnh, yêu cầu runtime, không gây áp lực. |
| **Thu thập** | Có cần toàn bộ danh bạ/album/lộ trình không? | Picker, phạm vi giới hạn, độ chính xác/tần suất tối thiểu. |
| **Xử lý** | Có thể xử lý cục bộ thay vì gửi lên server không? | Giảm dữ liệu truyền, phân quyền nội bộ và bảo vệ bộ nhớ/cache. |
| **Chia sẻ** | SDK, nhà cung cấp và nhân viên nào nhận dữ liệu? | Giới hạn trường, hợp đồng và chính sách sử dụng; cơ chế tắt luồng không cần. |
| **Lưu giữ** | Dữ liệu thiết bị được giữ bao lâu? | Retention theo mục đích, hạn chế backup và bản xuất. |
| **Thay đổi/thu hồi** | Người dùng tắt quyền rồi điều gì xảy ra? | Dừng thu mới, xử lý tiến trình đang chạy, điều chỉnh UI và lựa chọn chia sẻ. |
| **Quyền chủ thể dữ liệu** | Có thể tìm, truy xuất, sửa hoặc xóa dữ liệu đã thu theo điều kiện áp dụng không? | Liên kết dữ liệu với yêu cầu phù hợp, phối hợp nơi lưu và bên nhận. |
| **Kết thúc xử lý** | Bản sao tạm, cache, log, backup và nhà cung cấp được xử lý ra sao? | Xóa/ẩn danh hóa có kiểm soát và xác minh theo chính sách áp dụng. |

### 12.1. Thu hồi quyền khác với rút lại đồng ý và yêu cầu xóa

Ba hành động có liên quan nhưng tác dụng khác nhau:

- **Thu hồi quyền thiết bị:** hệ điều hành ngăn app đọc tiếp tài nguyên trong phạm vi liên quan.
- **Rút lại sự đồng ý/đổi lựa chọn xử lý:** tổ chức phải áp dụng thay đổi cho những hoạt động dựa trên lựa chọn đó theo yêu cầu và nghĩa vụ phù hợp.
- **Yêu cầu xóa dữ liệu:** xử lý dữ liệu đã lưu tại thiết bị, máy chủ, bản sao và bên nhận theo quyền và điều kiện áp dụng.

Ví dụ, người dùng tắt quyền vị trí sau chuyến đi. Ứng dụng phải dừng đọc GPS, nhưng tọa độ đã được upload cho chức năng theo dõi giao hàng có thể vẫn cần quy trình retention hoặc xóa riêng. Không hứa rằng “Tắt GPS là dữ liệu vị trí đã xóa hết” khi hệ thống chưa thực thi việc đó.

### 12.2. Bảo vệ dữ liệu cục bộ

Ảnh chụp và bản ghi âm tạm có thể tồn tại ở cache, thư mục tạm, bản export hoặc cơ chế sao lưu. Nên hạn chế lưu plaintext khi không cần, sử dụng cơ chế bảo vệ dữ liệu phù hợp của hệ điều hành và xóa dữ liệu tạm sau khi hoàn tất tác vụ. Cân nhắc thông tin riêng tư trong thumbnail, file log, crash dump và bản sao đồng bộ.

## 13. Đánh giá tác động quyền riêng tư (Privacy Impact Assessment)

Khi tính năng cần dữ liệu nhạy cảm, theo dõi thường xuyên, thu thập ở nền hoặc truy cập thông tin người thứ ba, tổ chức nên đánh giá tác động quyền riêng tư trước triển khai theo quy trình và nghĩa vụ áp dụng.

### 13.1. Bảng câu hỏi đánh giá

| Câu hỏi | Bằng chứng hoặc quyết định cần có |
| --- | --- |
| Mục đích nào cần tài nguyên? | Mô tả tính năng, nhu cầu dữ liệu và lý do không thể dùng phương án ít quyền hơn. |
| Loại quyền nào, phạm vi nào là tối thiểu? | Permission matrix theo nền tảng, foreground/background, độ chính xác, tần suất. |
| Đã thông báo rõ chưa? | Nội dung giải thích ngữ cảnh, mô tả permission trên OS, chính sách quyền riêng tư. |
| Người dùng có thể từ chối/thu hồi không? | Màn hình fallback, hành vi khi từ chối, luồng Settings và kết quả kiểm thử. |
| Có dữ liệu người thứ ba không? | Đánh giá danh bạ, ảnh nhóm, ghi âm, lịch và các quyền liên quan. |
| Dữ liệu xử lý ở đâu? | Sơ đồ luồng dữ liệu từ thiết bị qua backend, SDK, storage, bên nhận. |
| Có đọc hoặc truyền ở nền không? | Thời lượng, cơ chế hiển thị, dừng và giới hạn tần suất. |
| Dữ liệu được giữ và xóa thế nào? | Retention, cache, backup, export, log và quy trình xóa. |
| Nguy cơ nếu thiết bị/SDK hoặc quyền ứng dụng bị lạm dụng? | Kịch bản rủi ro, mức độ tác động và kiểm soát bổ sung. |
| Ai rà soát và chấp thuận? | Chủ sở hữu tính năng, kỹ thuật, an toàn thông tin và phụ trách privacy. |

**Đánh giá rủi ro còn lại** phải cụ thể. Ví dụ: cho phép vị trí gần đúng giảm mức chi tiết nhưng chuỗi vị trí qua nhiều ngày vẫn có thể tiết lộ thói quen di chuyển; mã hóa upload giảm nguy cơ nghe lén nhưng không kiểm soát được việc SDK bên nhận khai thác dữ liệu.

### 13.2. Ma trận mức độ rủi ro minh họa

| Tình huống | Khả năng ảnh hưởng quyền riêng tư | Hướng xử lý |
| --- | --- | --- |
| Chọn một ảnh bằng picker, chỉ tải khi bấm xác nhận | Thường thấp hơn quyền đọc toàn bộ thư viện | Kiểm tra metadata, quyền xem và retention ảnh đã tải. |
| Xin toàn bộ danh bạ để gợi ý một người bạn | Cao do thu dữ liệu người thứ ba không cần thiết | Chuyển sang chọn liên hệ hoặc gửi liên kết mời. |
| Lấy vị trí gần đúng để dự báo thời tiết theo khu vực | Có thể giảm mức nhạy cảm so với GPS chính xác | Chỉ khi dùng, cho chọn thành phố thủ công, không giữ lịch sử. |
| Theo dõi GPS chính xác cả ngày ở nền để quảng cáo | Rủi ro cao do hành vi, vị trí và mục đích | Đánh giá lại sự cần thiết và cơ sở xử lý; ưu tiên loại bỏ hoạt động. |
| Ghi âm cuộc gọi/tác vụ mà không làm rõ thời điểm bắt đầu | Rủi ro cao đối với người dùng và người xung quanh | Thiết kế thông báo, trạng thái ghi và kiểm soát pháp lý phù hợp. |

Đánh giá thực tế còn phụ thuộc quy mô, số người bị ảnh hưởng, thời lượng, tính nhạy cảm của dữ liệu, đối tượng nhận và ngữ cảnh.

## 14. Kiểm thử quyền thiết bị và việc sử dụng dữ liệu

Kiểm thử cần xác minh cả **hành vi OS permission** lẫn **dòng dữ liệu sau khi có quyền**. Việc nút “Từ chối” không làm ứng dụng crash là cần thiết nhưng chưa đủ.

### 14.1. Ma trận tình huống kiểm thử

| Kịch bản | Thao tác thử | Kết quả kỳ vọng |
| --- | --- | --- |
| Cài ứng dụng mới | Mở ứng dụng, chưa dùng chức năng nhạy cảm | Không xin hàng loạt quyền không liên quan; không tự thu dữ liệu thiết bị ngoài mục đích. |
| Bắt đầu dùng camera | Chọn “Quét QR” lần đầu | Có giải thích đúng ngữ cảnh; chỉ xin camera khi cần. |
| Từ chối camera | Từ chối ở hộp thoại OS | Không crash/treo; cung cấp nhập mã hoặc giải thích giới hạn. |
| Giới hạn ảnh được chọn | Chỉ cho ứng dụng xem ảnh đã chọn | Không yêu cầu toàn bộ album nếu một ảnh đủ; không truy xuất ảnh khác. |
| Cấp vị trí gần đúng | Chọn quyền gần đúng trên OS hỗ trợ | Hoạt động ở phạm vi phù hợp; không tự bắt buộc độ chính xác cao nếu không thiết yếu. |
| Vị trí khi dùng ứng dụng | Chọn “When in use”/tùy chọn tương đương | Không tự theo dõi nền ngoài quyền và mục đích cho phép. |
| Thu hồi quyền trong Settings | Cấp quyền, đưa app nền, thu hồi và quay lại | App phát hiện, dừng API liên quan, cập nhật UI và không tự xử lý dữ liệu mới. |
| Quyền bị hệ thống hạn chế | Thiết bị có chính sách hạn chế | Thông báo trung thực và duy trì chức năng không phụ thuộc quyền. |
| Ngắt/chuyển tác vụ | Đang ghi âm rồi người dùng dừng, đổi màn hình hoặc có sự kiện gián đoạn | Dừng/giải phóng micro theo thiết kế, không lưu hoặc tải lên bản tạm không cần. |
| Mạng không khả dụng | Cho phép camera nhưng upload thất bại | Không log ảnh; xử lý cache tạm và retry theo chính sách, tránh tải lại ngoài ý muốn. |
| SDK bên thứ ba | Tắt lựa chọn tracking, dùng tính năng có camera/vị trí | SDK không nhận dữ liệu ngoài mục đích và lựa chọn cho phép. |
| Xóa dữ liệu | Người dùng yêu cầu xóa ảnh/ghi âm đã tải lên khi đủ điều kiện | Hệ thống xử lý dữ liệu online, bản sao, retention và thông báo kết quả phù hợp. |

### 14.2. Quy trình xác minh

1. **Kiểm kê quyền khai báo và API gọi thực tế** cho từng phiên bản Android/iOS được hỗ trợ.
2. **Dùng thiết bị hoặc giả lập với tài khoản giả**; kiểm thử cả trạng thái chưa hỏi, từ chối, giới hạn, cấp đầy đủ, cấp tạm và thu hồi.
3. **Quan sát hành vi mạng và lưu trữ**: request có chứa tọa độ, ảnh, metadata, danh bạ hay device ID không; gửi đến đúng endpoint/đối tác không?
4. **Kiểm tra nền và vòng đời màn hình**: ứng dụng dừng, chuyển màn hình, khởi động lại, mất mạng, đổi thiết bị và cập nhật hệ điều hành.
5. **Kiểm tra thư viện/SDK và log**: liệu crash report, analytics hoặc log có nhận nội dung tài nguyên không?
6. **Đối chiếu với bản mô tả mục đích, chính sách quyền riêng tư và retention**; ghi nhận rủi ro chưa xử lý.

Với tính năng đặc thù nền tảng, nên ưu tiên kiểm tra trên thiết bị thực tế và các phiên bản OS trong phạm vi hỗ trợ. Mô phỏng quyền trên một giả lập đơn lẻ có thể không cho thấy đầy đủ hành vi phần cứng hoặc chính sách thiết bị.

## 15. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xin camera/micro/vị trí ngay màn hình onboarding cho mọi người dùng | Người dùng thiếu ngữ cảnh, cảm thấy bị ép; quyền thừa | Chỉ yêu cầu khi khởi động chức năng cần quyền. |
| Cấp quyền OS nghĩa là có thể dùng dữ liệu cho quảng cáo | Vượt mục đích và lựa chọn của người dùng | Tách logic permission khỏi cơ sở xử lý và tracking. |
| Xin quyền đọc toàn bộ ảnh để người dùng gửi một ảnh | Tiếp cận quá nhiều nội dung riêng tư | Dùng photo picker hoặc scoped access khi phù hợp. |
| Từ chối quyền khiến app bị khóa hoàn toàn | Gây áp lực không cần thiết, giảm khả năng sử dụng | Thiết kế fallback cho phần tính năng không phụ thuộc quyền. |
| Chỉ kiểm tra quyền một lần trong onboarding | Quyền có thể bị thu hồi hoặc giới hạn sau này | Kiểm tra lại trước khi truy cập và khi trạng thái ứng dụng đổi. |
| Yêu cầu vị trí nền trong khi chỉ cần địa chỉ một lần | Thu thập lộ trình/thời gian không cần thiết | Ưu tiên vị trí khi dùng hoặc nhập địa chỉ; dừng đọc sau tác vụ. |
| Tắt quyền mà tưởng dữ liệu trên server đã bị xóa | Dữ liệu cũ vẫn tồn tại | Xây quy trình retention, truy xuất và xóa riêng. |
| Log toàn bộ dữ liệu cảm biến để debug | Tạo bản sao dữ liệu nhạy cảm trong hệ giám sát | Log mã sự kiện/trạng thái; không lưu payload thiết bị. |
| Gửi danh bạ cho SDK để “gợi ý bạn bè” khi chưa đánh giá | Ảnh hưởng người thứ ba, chia sẻ vượt mục đích | Chọn một liên hệ, gửi liên kết mời hoặc bỏ tính năng. |
| Không thử trạng thái limited/restricted | Ứng dụng lỗi trên OS/thiết bị cụ thể | Test ma trận trạng thái và phiên bản hỗ trợ. |

## 16. Checklist cho đội sản phẩm, kỹ thuật và quyền riêng tư

- [ ] Đã xác định mục đích nghiệp vụ thật sự cần từng quyền thiết bị.
- [ ] Đã kiểm kê permission khai báo, API truy cập, SDK và dữ liệu thực sự thu thập.
- [ ] Đã so sánh phương án ít quyền hơn: picker, nhập thủ công, xử lý trên thiết bị, vị trí gần đúng.
- [ ] Chỉ xin quyền khi người dùng kích hoạt chức năng; có giải thích dễ hiểu trước thời điểm cần.
- [ ] Mô tả permission ở hệ điều hành, giao diện sản phẩm và chính sách quyền riêng tư nhất quán.
- [ ] Không ép chấp thuận; có fallback cho tính năng không cần tài nguyên bị từ chối.
- [ ] Xử lý quyền giới hạn, tạm thời, bị từ chối, bị hạn chế và bị thu hồi khi đang vận hành.
- [ ] Không tự truy cập nền, liên tục hoặc độ chính xác cao hơn nhu cầu được đánh giá.
- [ ] Chỉ đọc trường/dữ liệu tối thiểu; không tự thu nội dung của người thứ ba khi không cần.
- [ ] Dữ liệu thiết bị được bảo vệ trong bộ nhớ, cache, lưu trữ cục bộ, truyền tải và backend.
- [ ] SDK và bên thứ ba chỉ nhận dữ liệu theo mục đích, lựa chọn, hợp đồng và giới hạn đã xác định.
- [ ] Không ghi tọa độ chính xác, nội dung ảnh/ghi âm, danh bạ vào log hoặc telemetry ngoài mục đích phù hợp.
- [ ] Có chính sách retention, xóa bản tạm, backup và xử lý yêu cầu của chủ thể dữ liệu.
- [ ] Có kiểm thử permission theo nền tảng, trạng thái, phiên bản OS, mạng và lifecycle ứng dụng.
- [ ] Có đánh giá tác động quyền riêng tư đối với chức năng rủi ro cao hoặc dữ liệu nhạy cảm.

## 17. Bài tập tình huống

Một ứng dụng chăm sóc sức khỏe cung cấp lịch đặt hẹn, nhắc uống thuốc và tính năng tải ảnh đơn thuốc. Khi mở lần đầu, app xin quyền vị trí chính xác luôn bật, camera, truy cập tất cả ảnh, danh bạ và thông báo. Người dùng từ chối một quyền thì không vào được trang lịch hẹn. SDK analytics tự gửi tọa độ cùng ID thiết bị lên máy chủ bên thứ ba; ảnh đơn thuốc sau khi tải lên vẫn có bản sao trong thư mục cache và crash report có thể chứa nội dung đường dẫn/metadata của ảnh.

**Yêu cầu:**

1. Xác định ít nhất năm rủi ro riêng tư hoặc thiết kế quyền quá rộng.
2. Xây dựng lại luồng quyền cho tính năng “Tải ảnh đơn thuốc”.
3. Đề xuất phương án nhắc uống thuốc mà không bắt người dùng cho phép mọi loại tracking.
4. Nêu cách kiểm tra ứng dụng khi quyền bị thu hồi và cách xử lý dữ liệu đã tải lên.

**Gợi ý giải:**

1. Hỏi nhiều quyền ngay onboarding thiếu ngữ cảnh; vị trí chính xác nền không phục vụ rõ mục đích đặt hẹn; quyền đọc toàn thư viện và danh bạ không cần cho tải một ảnh; khóa trang lịch khi từ chối quyền không liên quan; SDK analytics chia sẻ tọa độ và ID ngoài mục đích; cache và crash report có thể lộ dữ liệu sức khỏe.
2. Đưa người dùng vào lịch đặt hẹn mà không cần những quyền không liên quan. Khi chọn “Tải đơn thuốc”, mở photo picker để chọn một ảnh hoặc xin camera nếu người dùng muốn chụp mới; cho xem trước, xác nhận upload, hạn chế metadata, bảo vệ nơi lưu và quy định thời gian giữ.
3. Giải thích và xin quyền thông báo khi người dùng bật nhắc thuốc nếu hệ điều hành yêu cầu; thông báo trên màn hình khóa có nội dung tối thiểu. Không mặc định chia sẻ lịch uống thuốc với SDK quảng cáo hay đòi GPS.
4. Thử trạng thái denied, limited, restricted, revoked và mạng gián đoạn; đối chiếu request thực tế với mục đích. Khi người dùng thu hồi quyền, ngừng đọc tài nguyên; đối với dữ liệu đã lưu, thực hiện quy trình retention, yêu cầu truy xuất hoặc xóa khi áp dụng, bao gồm cache, log, backup và bên thứ ba.

## 18. Ghi nhớ

**Quyền thiết bị quyết định khả năng truy cập kỹ thuật; Privacy by Design quyết định việc truy cập và sử dụng đó có cần thiết, minh bạch và được giới hạn hay không.** Ứng dụng nên xin quyền đúng thời điểm, đúng phạm vi, ưu tiên phương án ít xâm lấn, tôn trọng khi người dùng từ chối hoặc thu hồi và không sử dụng dữ liệu cho mục đích mới chỉ vì hệ điều hành đã cấp quyền. Sau khi truy cập, dữ liệu vẫn cần được bảo vệ xuyên suốt quá trình xử lý, chia sẻ, lưu giữ và xóa, đồng thời hỗ trợ quyền của chủ thể dữ liệu. Thiết kế tốt được chứng minh bằng hành vi thực tế của ứng dụng và SDK trên thiết bị, không chỉ bằng một hộp thoại permission.
