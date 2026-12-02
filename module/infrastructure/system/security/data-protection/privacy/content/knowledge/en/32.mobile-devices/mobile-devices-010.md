# Kiểm tra privacy trên các nền tảng

> **Chương:** Ứng dụng di động và thiết bị  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xây dựng quy trình **kiểm tra quyền riêng tư liên nền tảng** cho ứng dụng Android, iOS/iPadOS và các biến thể như ứng dụng lai, WebView hoặc thiết bị có cảm biến.
2. Đối chiếu dữ liệu thực sự được ứng dụng/SDK truy cập và gửi đi với mục đích, thông báo, lựa chọn người dùng, quyền hệ điều hành và thông tin khai báo trên cửa hàng ứng dụng.
3. Thiết kế **ma trận kiểm thử theo trạng thái quyền**, bao gồm lần mở đầu tiên, cho phép, từ chối, cấp quyền giới hạn, thu hồi quyền, chạy nền, đăng xuất và gỡ cài đặt.
4. Phát hiện dữ liệu cá nhân rò rỉ qua network, crash log, analytics, backup, clipboard, notification, deep link và thư viện bên thứ ba.
5. Ghi nhận bằng chứng, phân loại phát hiện, phối hợp sửa lỗi và nghiệm thu theo Privacy by Design trong toàn bộ vòng đời dữ liệu.

## 1. “Kiểm tra privacy trên các nền tảng” nghĩa là gì?

Ứng dụng di động thường được phát hành trên **iOS/iPadOS** và **Android**, nhưng cùng một tính năng có thể có hành vi thu thập dữ liệu khác nhau giữa các hệ điều hành, bản OS, SDK, nhà sản xuất, trạng thái đăng nhập và cơ chế cấp quyền. Một kiểm thử “đã hiện hộp thoại xin quyền” không chứng minh rằng ứng dụng đang bảo vệ quyền riêng tư.

Ví dụ: ứng dụng tìm điểm nhận hàng muốn sử dụng vị trí. Trên một thiết bị, người dùng chỉ cấp vị trí gần đúng; trên thiết bị khác, họ chọn “chỉ khi dùng ứng dụng”; trên thiết bị thứ ba, họ từ chối. Nếu SDK bản đồ vẫn truyền vị trí chính xác hoặc định danh thiết bị cho đối tác khi người dùng chọn giới hạn, thì tính năng chưa đạt yêu cầu privacy dù ứng dụng có màn hình giới thiệu quyền truy cập.

Kiểm tra privacy là hoạt động **xác minh hành vi xử lý dữ liệu thực tế** trên từng nền tảng, so sánh với:

- **Mục đích nghiệp vụ:** thu thập thông tin gì để thực hiện chức năng nào?
- **Dữ liệu tối thiểu:** có cách thực hiện bằng dữ liệu ít chi tiết hơn hoặc xử lý ngay trên thiết bị không?
- **Minh bạch và lựa chọn:** nội dung giải thích, quyền OS, cơ sở xử lý, đồng ý hoặc lựa chọn khác được áp dụng thế nào?
- **Luồng dữ liệu:** dữ liệu nằm trong bộ nhớ, lưu trên máy, đi tới backend hay nhà cung cấp nào?
- **Quyền của chủ thể dữ liệu:** xem, sửa, xuất, xóa, rút lại hoặc giới hạn xử lý được thực hiện ra sao?
- **Vòng đời:** dữ liệu tồn tại bao lâu trong cache, backup, thiết bị cũ, hàng đợi, log và bên nhận?

**Quyền hệ điều hành (OS permission) chỉ là một lớp kiểm soát kỹ thuật.** Người dùng cấp quyền truy cập camera hay vị trí không mặc nhiên cho phép ứng dụng sử dụng dữ liệu ấy cho phân tích hành vi, quảng cáo hoặc chia sẻ mục đích khác. Việc xác định cơ sở xử lý phù hợp còn phụ thuộc bối cảnh và pháp luật áp dụng.

## 2. Lập bản đồ dữ liệu trước khi mở máy kiểm thử

Một danh mục quyền và dữ liệu có ích hơn danh sách “màn hình nào hiện popup”:

| Dữ liệu hoặc nguồn | Ví dụ mục đích có thể hợp lệ | Nguồn và bên nhận cần xem xét | Rủi ro phổ biến |
| --- | --- | --- | --- |
| Vị trí | Gợi ý điểm nhận hàng gần nhất | GPS/network location, bản đồ, backend, analytics | Gửi tọa độ chính xác khi chỉ cần vùng gần đúng; theo dõi nền |
| Ảnh và video | Chọn ảnh hồ sơ hoặc đính kèm hóa đơn | Camera, thư viện ảnh, SDK xử lý ảnh, cloud storage | Quét toàn thư viện khi chỉ cần một tệp; lộ metadata EXIF |
| Microphone | Gửi tin nhắn thoại | API ghi âm, bộ nhớ, dịch vụ nhận dạng giọng nói | Thu âm ngoài thời điểm người dùng mong đợi; chuyển âm thanh sang đối tác |
| Contacts | Mời người quen bằng lựa chọn riêng | Danh bạ hệ thống, backend mời, dịch vụ nhắn tin | Đồng bộ toàn bộ danh bạ khi chỉ cần chọn một liên hệ |
| Camera | Quét mã QR hoặc tài liệu | Camera, OCR, analytics/crash SDK | Ghi lại khuôn mặt, giấy tờ, ảnh chụp hoặc frame ngoài mục đích |
| Thiết bị và advertising ID | Chống gian lận, đánh giá chất lượng, quảng cáo | SDK ứng dụng, nền tảng quảng cáo, dịch vụ phân tích | Theo dõi ổn định qua phiên/app hoặc thu định danh dù đã từ chối |
| Push token và thông báo | Gửi trạng thái đơn hàng | Push provider, backend, lock screen | Token bị gắn với sai tài khoản; hiện nội dung nhạy cảm khi màn hình khóa |
| Dữ liệu sức khỏe/cảm biến | Theo dõi hoạt động thể chất | Sensor, health platform, SDK liên kết | Thu thông tin nhạy cảm quá mức; chia sẻ chéo mục đích |
| Tệp cục bộ, cache, log | Đảm bảo tốc độ/khôi phục lỗi | Keychain/Keystore, database, filesystem, backup | Bản rõ ở log, thumbnail, cache và backup ngoài ý muốn |

**Cần kiểm tra cả định danh gián tiếp:** user ID, installation ID, push token, cookie, IP, advertising ID, model thiết bị, thời điểm sử dụng và tổ hợp tín hiệu có thể tạo dấu vân tay thiết bị. Một ID đã băm hoặc token hóa vẫn có thể là dữ liệu cá nhân nếu dùng để liên kết với một người.

### 2.1. Lập sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    U["Người dùng"] --> OS["Quyền OS<br/>và lựa chọn ứng dụng"]
    OS --> APP["Ứng dụng Android/iOS"]
    APP --> LOCAL[("Lưu trên thiết bị<br/>cache / DB / secure storage")]
    APP -->|"HTTPS / API"| BACK["Backend"]
    APP -->|"SDK / event / request"| VENDOR["Analytics / crash / bản đồ / push"]
    BACK --> STORE[("DB / log / backup")]
    BACK --> PARTNER["Đối tác xử lý"]
    VENDOR --> VSTORE[("Kho và bên phụ<br/>của nhà cung cấp")]
~~~

Sơ đồ này cần được lập riêng cho mỗi luồng quan trọng (vị trí, ảnh, xác thực, analytics, hỗ trợ khách hàng...). Với mỗi mũi tên, ghi rõ **trường dữ liệu, mục đích, hệ thống nhận, thời điểm gửi, căn cứ xử lý, nơi lưu, thời hạn, quyền truy cập và cách xóa**. Khi nền tảng dùng SDK khác nhau, sơ đồ phải phản ánh sự khác biệt ấy.

## 3. Những điểm kiểm tra riêng trên iOS/iPadOS và Android

Hệ điều hành thay đổi API và cơ chế cấp quyền theo từng phiên bản. Danh sách sau nêu **nhóm kiểm soát cần xác minh**, không thay thế việc đối chiếu tài liệu nền tảng tương ứng với phiên bản sản phẩm đang hỗ trợ.

| Chủ đề | iOS / iPadOS | Android | Câu hỏi nghiệm thu chung |
| --- | --- | --- | --- |
| Khai báo mục đích quyền | Các chuỗi giải thích quyền trong `Info.plist` (ví dụ quyền camera, vị trí) | Khai báo permission trong `AndroidManifest.xml`; xin quyền runtime với quyền thuộc nhóm yêu cầu | Nội dung giải thích có đúng mục đích, rõ ràng và nhất quán với hành vi thật không? |
| Vị trí | Quyền khi dùng app, cấp theo tình huống, mức chính xác giảm và hành vi chạy nền theo cấu hình | Quyền vị trí gần đúng/chính xác, khi dùng app, quyền nền theo phiên bản/chính sách | Từ chối hoặc chỉ cấp gần đúng có thực sự ngăn thu/gửi tọa độ chi tiết không? |
| Ảnh/thư viện | Các giao diện chọn ảnh do hệ thống cung cấp và quyền thư viện giới hạn | Photo Picker hoặc cơ chế chọn nội dung; quyền media phụ thuộc phiên bản Android | Có thể chọn đúng một ảnh mà không cấp quyền toàn bộ thư viện không? |
| Camera và microphone | Xin quyền và tín hiệu hệ thống khi cảm biến đang dùng | Xin quyền và các chỉ báo/hạn chế quyền theo nền tảng | Thiết bị có ngừng thu ngay sau khi kết thúc thao tác hay thu hồi quyền không? |
| Theo dõi quảng cáo | App Tracking Transparency (ATT) trong các trường hợp theo dõi thuộc định nghĩa và yêu cầu của Apple | Advertising ID, lựa chọn quảng cáo và chính sách nền tảng theo bản OS/dịch vụ | Từ chối tracking có ngăn hoạt động liên kết nhận diện thuộc phạm vi tương ứng không? |
| Khai báo với store | App Privacy Details và những yêu cầu liên quan Privacy Manifest / required-reason API tùy trường hợp | Data safety trên Google Play, permission declaration và chính sách sử dụng SDK | Khai báo có khớp **tất cả dữ liệu thực sự thu/chia sẻ**, gồm SDK không? |
| Lưu bí mật trên thiết bị | Keychain, Data Protection và biện pháp bảo vệ phù hợp | Android Keystore, cơ chế lưu trữ bảo vệ dữ liệu và chính sách backup | Token/khóa có bị giữ ở tệp bản rõ, log hoặc bản sao lưu không? |
| Quyền và hạn chế nền | Trạng thái app, giới hạn chạy nền, lifecycle và cấu hình vị trí nền | Foreground service, quyền nền, quyền thông báo và các hạn chế theo phiên bản | Có hoạt động thu thập ngoài ý định khi app không hiển thị không? |
| WebView và liên kết ngoài | WKWebView, Universal Links và cơ chế bridge khi có | WebView, App Links và JavaScript interface khi có | Web/cookie/bridge có gửi PII đến miền ngoài hoặc mở liên kết không kiểm soát không? |

### 3.1. Các khác biệt không nên quy về một nhãn “đã cấp quyền”

**Vị trí:** trạng thái “được cấp” có thể chỉ áp dụng khi app đang sử dụng hoặc có độ chính xác hạn chế. Test cần đo cả giá trị thực tế được đọc và dữ liệu gửi đi. Nếu yêu cầu chỉ là đề xuất cửa hàng gần khu vực, hãy ưu tiên vùng gần đúng hoặc để người dùng nhập địa điểm thủ công.

**Ảnh:** người dùng có thể muốn chọn một ảnh hóa đơn thay vì cho ứng dụng đọc toàn bộ thư viện. Giao diện picker của hệ thống thường giúp hạn chế phạm vi cấp quyền, nhưng ứng dụng vẫn phải quản lý dữ liệu ảnh sau khi được chọn và không được âm thầm tải lên trước khi người dùng hoàn tất thao tác.

**Tracking:** ATT là cơ chế của Apple cho hoạt động theo dõi thuộc phạm vi chính sách tương ứng; nó **không phải** phép đồng ý chung cho mọi xử lý dữ liệu cá nhân. Tương tự, trạng thái advertising ID của Android không thay thế việc đánh giá mục đích, cơ sở xử lý và lựa chọn phù hợp với pháp luật.

**Khai báo cửa hàng:** App Privacy Details, Privacy Manifest và Google Play Data safety liên quan đến những nghĩa vụ và phạm vi khác nhau. Không nên coi việc nộp khai báo lên cửa hàng là bằng chứng rằng SDK đã ngừng thu dữ liệu; phải xác minh bằng thực nghiệm.

## 4. Ma trận kiểm thử quyền và lựa chọn

Mỗi dữ liệu nhạy cảm cần kiểm tra **trạng thái trước, trong và sau khi cấp quyền**, và cả khi người dùng thay đổi quyết định trong phần cài đặt của hệ điều hành.

| Trạng thái/tình huống | Hành vi mong đợi |
| --- | --- |
| Cài mới, chưa có lựa chọn | Không truy cập tài nguyên hoặc khởi tạo luồng tracking vượt mục đích/cơ sở xử lý đã được cho phép |
| Người dùng chưa dùng tính năng | Không xin quyền không liên quan ngay khi mở app nếu quyền chỉ cần cho thao tác sau |
| Người dùng nhấn “Dùng vị trí của tôi” | Có giải thích mục đích đúng lúc, xin quyền phù hợp và chỉ gọi API khi được cấp quyền cần thiết |
| Người dùng từ chối | Không “đi đường vòng” bằng SDK hoặc cache cũ; có phương án thủ công nếu chức năng cho phép |
| Người dùng chỉ cấp quyền giới hạn/gần đúng | Ứng dụng chấp nhận mức giới hạn; không nâng lên chính xác/toàn bộ thư viện khi chưa cần |
| Người dùng chỉ cấp một lần/theo thời gian | Quyền không bị hiểu nhầm là vĩnh viễn; lần sau kiểm tra lại trạng thái hiện hành |
| Người dùng thu hồi quyền trong Settings | Ngừng truy cập tài nguyên thuộc quyền đã thu hồi và xử lý mọi task/queue còn chờ theo chính sách |
| Ứng dụng chạy nền hoặc bị hệ thống kết thúc | Không thu thêm dữ liệu ngoài phạm vi đã thông báo/cho phép; hạn chế queue và retry |
| Đăng xuất, chuyển tài khoản | Token/ID, cache và dữ liệu cục bộ của tài khoản cũ không lộ sang tài khoản mới |
| Gỡ cài đặt/cài lại và khôi phục backup | Dữ liệu cũ, ID và phiên đăng nhập được khôi phục đúng chính sách; không tự kéo dài việc theo dõi ngoài dự kiến |
| Mất mạng rồi có mạng lại | Queue không gửi sự kiện đã hết hạn hoặc không còn được phép sau khi lựa chọn thay đổi |
| Thiết bị không có dịch vụ/hardware tương ứng | Tính năng suy giảm an toàn, không thu thập thêm dữ liệu chỉ để “bù” chức năng |

Một trường hợp dễ bỏ sót: người dùng bật vị trí trong một lần truy cập, sau đó tắt quyền và đăng xuất trong khi ứng dụng đang offline. Khi có mạng lại, hàng đợi telemetry có thể gửi tọa độ đã lưu. Phải có quy tắc về **hợp lệ tại thời điểm thu thập, tại thời điểm gửi, thời hạn lưu và trạng thái thu hồi**, không chỉ kiểm tra một cờ ở màn hình UI.

### 4.1. Không ép người dùng cấp quyền ngoài mục đích

Nếu ứng dụng chỉ cần gửi ảnh đại diện, không nên yêu cầu truy cập toàn bộ ảnh hoặc danh bạ. Nếu người dùng từ chối vị trí nhưng có thể tự nhập địa chỉ, thiết kế nên duy trì lựa chọn thủ công đó. Nếu một quyền là điều kiện thực sự thiết yếu của tính năng cụ thể, giải thích rõ phạm vi và cách tính năng bị giới hạn; không dùng lời giải thích chung chung gây hiểu nhầm.

## 5. Quy trình kiểm tra privacy liên nền tảng

### Bước 1 — Khóa phạm vi và mục đích xử lý

Ghi các luồng dữ liệu cần kiểm tra, chẳng hạn `location.search_nearby`, `profile.photo_upload`, `analytics.screen_view` và `push.order_status`. Với từng luồng, nêu rõ tiêu chí thành công và **dữ liệu không được phép xuất hiện** ở đầu ra.

### Bước 2 — Đối chiếu khai báo và mã ứng dụng

Đọc danh sách permission thực tế được đóng gói trong bản build, phần giải thích quyền, cấu hình tracking/consent, danh mục SDK và phiên bản SDK. Đối chiếu với nội dung thông báo quyền riêng tư và khai báo trên App Store/Google Play phù hợp bản phát hành.

Không chỉ xem tệp source chính: manifest có thể được **merge** từ thư viện; bản build release có thể khác debug; SDK bên thứ ba có thể tự thêm service, receiver, permission hoặc mạng endpoint.

### Bước 3 — Tạo thiết bị và tài khoản kiểm thử

Dùng dữ liệu giả và thiết bị hoặc môi trường test được cho phép, tối thiểu gồm một cấu hình iOS/iPadOS và một cấu hình Android thuộc phiên bản được hỗ trợ, cùng những biến thể OS/SDK quan trọng. Kiểm tra trạng thái cài mới, upgrade từ bản cũ, cấp quyền giới hạn, từ chối và thu hồi quyền. Khi dữ liệu cảm biến liên quan, kiểm tra cả trường hợp thiết bị không hỗ trợ hoặc đã tắt cảm biến.

### Bước 4 — Quan sát **hành vi thực tế**

Theo dõi các điểm đọc dữ liệu nhạy cảm, request mạng, sự kiện telemetry, dữ liệu lưu cục bộ, log và các bản sao do SDK tạo. Với lưu lượng TLS, sử dụng cấu hình debug/staging đã cho phép để quan sát payload; không hạ hoặc phá cơ chế bảo vệ của ứng dụng production chỉ để kiểm tra.

### Bước 5 — Kiểm tra quyền, chia sẻ, lưu giữ và xóa

Xác minh dữ liệu được truy xuất có giới hạn, endpoint nhận đúng danh sách, không có gửi ngoài ý định sau từ chối/rút lại. Kiểm tra logout, chuyển tài khoản, xóa nội dung, xóa tài khoản và cách xử lý ở backend hoặc nhà cung cấp.

### Bước 6 — Ghi bằng chứng, khắc phục và kiểm thử lại

Lưu phiên bản OS, bản build, phiên bản SDK, điều kiện quyền, thao tác, đầu ra quan sát, mức ảnh hưởng và khuyến nghị. Sửa tại **điểm phát sinh hoặc điều kiện gửi**, sau đó chạy lại test trên cả hai nền tảng và đường dữ liệu liên quan.

~~~mermaid
flowchart TD
    A["Xác định mục đích và dữ liệu"] --> B["Đối chiếu quyền OS,<br/>store disclosure và SDK"]
    B --> C["Chạy ma trận thiết bị,<br/>tài khoản và trạng thái quyền"]
    C --> D["Quan sát network, storage,<br/>log, background và bên nhận"]
    D --> E{"Khớp với mục đích<br/>và lựa chọn?"}
    E -->|"Chưa"| F["Ghi phát hiện và sửa<br/>ở điểm thu/gửi/lưu"]
    F --> C
    E -->|"Có"| G["Lưu bằng chứng nghiệm thu<br/>và theo dõi thay đổi"]
~~~

## 6. Kỹ thuật kiểm thử thực tế

### 6.1. Network: phát hiện dữ liệu đi đâu

Kiểm tra request tới **API của tổ chức** và tới **SDK/nhà cung cấp**. Xem hostname/đích, thời điểm gửi, body, query string, header, cookie, event parameters, số lần retry và dữ liệu được gửi trong nền.

Ví dụ payload thử nghiệm có nguy cơ:

~~~json
{
  "event": "screen_view",
  "screen": "checkout",
  "user_id": "cus_928173",
  "email": "privacy.canary@example.test",
  "latitude": 10.762622,
  "longitude": 106.660172,
  "device_ad_id": "test-ad-id"
}
~~~

Nếu mục đích chỉ là đo lượt xem màn hình checkout, các trường `email`, tọa độ, advertising ID và mã khách hàng ổn định thường cần được **loại khỏi event**; đánh giá riêng nếu có lý do xử lý cụ thể. Một payload tối thiểu hơn:

~~~json
{
  "event": "screen_view",
  "screen": "checkout",
  "platform": "android",
  "app_version": "1.4.0"
}
~~~

Ngay cả mẫu thứ hai vẫn có thể đi kèm **IP, cookie, installation ID hoặc SDK metadata** ngoài object JSON. Vì vậy phải xác nhận request thực tế và cấu hình thu thập tự động, không chỉ kiểm tra hàm tạo payload.

### 6.2. Local storage, backup và dữ liệu ngoài màn hình

Kiểm tra nơi ứng dụng lưu:

- Access token, refresh token, credential và khóa có ở secure storage thích hợp (ví dụ Keychain, cơ chế dựa trên Android Keystore) thay vì file cấu hình, preferences hoặc log bản rõ không?
- Cache database, thumbnail, ảnh tạm, file export, crash dump và tệp download có chứa dữ liệu nhận diện không; có được bảo vệ và dọn khi hết mục đích không?
- Dữ liệu nào có thể được sao lưu/khôi phục qua cơ chế hệ điều hành? Có loại trừ session secret và dữ liệu nhạy cảm khỏi backup hoặc bảo vệ theo mô hình đe dọa không?
- Khi logout/chuyển tài khoản, cache của người dùng A có còn đọc được khi người dùng B đăng nhập cùng thiết bị không?
- Những nội dung nhạy cảm trên **màn hình ứng dụng, app switcher, screenshot, notification preview và clipboard** có bị lộ ngoài tình huống sử dụng được mong đợi không?

Lưu trữ trong sandbox ứng dụng giúp giới hạn truy cập giữa app nhưng không thay thế mã hóa, bảo vệ backup và chính sách xóa. Mức độ cần thiết của các biện pháp tùy loại dữ liệu và mô hình đe dọa.

### 6.3. SDK và telemetry

SDK analytics, crash reporting, bản đồ, push, quảng cáo, hỗ trợ khách hàng hoặc A/B testing có thể tự đọc metadata, tạo installation ID và gửi dữ liệu trước khi người dùng tương tác. Cần đối chiếu:

| Điểm kiểm tra SDK | Cách xác minh |
| --- | --- |
| Khởi tạo SDK | Quan sát request ngay khi cold start, trước khi đăng nhập/đồng ý |
| Auto collection | Kiểm tra màn hình, event, ID cài đặt, địa chỉ IP, device info và crash metadata mặc định |
| Từ chối/rút lại lựa chọn | Quan sát sau khi đổi trạng thái, force stop và mở lại; kiểm tra cả event tồn trong queue |
| Chia sẻ bên thứ ba | Đối chiếu domain request, cấu hình export, chế độ kết hợp dữ liệu và bên nhận phụ |
| Ghi log lỗi | Tạo lỗi bằng canary; xem stack trace, breadcrumb, user property, raw HTTP request |
| Nâng cấp SDK | Kiểm lại quyền, dữ liệu tự thu, manifest merge, Privacy Manifest/Data safety và thay đổi network |

Với SDK có tính năng **screen recording/session replay**, phải bảo đảm masking các trường nhạy cảm từ trước khi thu, kiểm tra cả keyboard input, ảnh giấy tờ, màn hình thanh toán và dữ liệu phát sinh trong WebView. Việc che một số ô giao diện bằng CSS hoặc UI layer có thể chưa đủ nếu recorder nhận nội dung ở tầng khác.

### 6.4. Deep link, clipboard và thông báo đẩy

Các link kiểu `myapp://profile?email=...` hoặc `https://app.example.test/reset?token=...` có thể xuất hiện trong log, clipboard, lịch sử truy cập và được chuyển sang ứng dụng không mong đợi. Dùng deep link đã kiểm soát, xác minh miền/handler, tránh đặt bí mật trong URL; mã callback xác thực phải có thời hạn và kiểm tra ràng buộc giao thức tương ứng.

Push token không phải tên người dùng nhưng có thể gắn với một tài khoản và thiết bị; sau logout/chuyển tài khoản cần **hủy liên kết hoặc cập nhật mapping**. Không để thông báo màn hình khóa hiển thị thông tin nhạy cảm ngoài chính sách hoặc lựa chọn của người dùng. Khi người dùng từ chối thông báo, ứng dụng không nên tự suy ra được phép gửi dữ liệu khác vì push vẫn có token cũ.

## 7. Ví dụ kỹ thuật: kiểm soát truy cập vị trí theo nhu cầu

Đoạn pseudocode sau minh họa thiết kế dùng chung cho iOS và Android. Mục đích là **tìm cửa hàng gần người dùng**, không phải theo dõi lộ trình.

~~~text
onUserTap("Tìm cửa hàng gần tôi"):
    explainPurpose("Dùng vị trí hiện tại để tìm cửa hàng gần đây")

    if permissionNeededAndNotGranted():
        requestMinimumNecessaryLocationPermission()
        return  // Chờ callback kết quả; không đọc vị trí trước đó

    if permissionDeniedOrUnavailable():
        showManualCityOrAddressInput()
        return

    location = getLocationOnce(respectApproximateAccuracy = true)
    nearby = findStoresWithLeastPreciseDataNeeded(location)
    showStores(nearby)

    // Không tự tạo analytics event chứa latitude/longitude.
    // Không tiếp tục theo dõi nền sau khi kết thúc nhu cầu.
    clearTemporaryLocationWhenNoLongerNeeded()

onPermissionRevokedOrAccountChanged():
    stopLocationUpdates()
    cancelPendingTransfersNotAuthorizedAnymore()
    clearTemporaryLocationAccordingToRetentionPolicy()
~~~

Khi hiện thực, mỗi nền tảng cần xử lý lifecycle và callback của API quyền tương ứng. Các tình huống cần thử gồm **chưa cấp quyền**, **từ chối**, **cho phép khi dùng app**, **chỉ cấp gần đúng**, **chỉ cấp một lần**, **thu hồi trong Settings** và **dừng tác vụ trong khi app chạy nền**. Cả hai hệ điều hành đều có cơ chế thay đổi/giới hạn quyền theo phiên bản, do đó không cache một kết quả “granted” rồi dùng mãi.

Nếu backend cần tọa độ để tính cửa hàng gần nhất, hãy làm tròn hoặc giới hạn độ chính xác ở mức đáp ứng mục đích, truyền qua kết nối an toàn, kiểm soát thời hạn lưu và không đưa tọa độ thô vào log/API analytics. Nếu có thể tính trên thiết bị bằng danh sách cửa hàng đã tải, cân nhắc cách đó để giảm dữ liệu gửi đi.

### 7.1. Điều kiện cho chức năng sử dụng dữ liệu nhạy cảm

Ví dụ QR scan chỉ cần **camera trong thời gian mở màn hình quét**. Sau khi đọc được QR, tắt camera, không lưu frame và không chuyển ảnh lên máy chủ trừ khi tính năng thật sự cần. Trường hợp quét tài liệu cần gửi ảnh để xác minh, cần làm rõ mục đích, quyền và thời hạn của ảnh, metadata và kết quả OCR ở cả thiết bị, backend và nhà cung cấp.

## 8. Kiểm tra minh bạch và tính nhất quán giữa các bề mặt

Người dùng có thể nhìn thấy nhiều mô tả về cùng một luồng dữ liệu: màn hình giải thích trong ứng dụng, lời nhắc quyền OS, phần quyền riêng tư trên cửa hàng, chính sách quyền riêng tư, cài đặt trong app và giao diện yêu cầu xóa dữ liệu.

**Các bề mặt phải thống nhất với hành vi thật.** Nếu app nói “chỉ dùng vị trí khi bạn tìm cửa hàng” nhưng SDK nhận vị trí khi khởi động ứng dụng, kiểm thử phải ghi đây là sai lệch kể cả khi quyền vị trí của OS đang được cấp.

| Bề mặt | Cần kiểm tra |
| --- | --- |
| Giới thiệu trước khi xin quyền | Giải thích ngắn, đúng mục đích, dễ hiểu; không tạo áp lực hoặc đánh lạc hướng |
| Hộp thoại quyền OS | Permission phù hợp; chuỗi giải thích chính xác; không xin quá rộng |
| Chính sách quyền riêng tư | Loại dữ liệu, mục đích, bên nhận, lưu giữ, quyền và kênh liên hệ có khớp hành vi? |
| App Store / Google Play | App Privacy Details / Data safety và các khai báo khác có phản ánh SDK và bản build thực tế? |
| Cài đặt privacy trong app | Từ chối/rút lại có tác dụng với các luồng gửi mới và queue theo chính sách không? |
| Dịch vụ khách hàng / yêu cầu quyền | Có cách truy xuất, sửa, xuất, xóa hoặc giới hạn xử lý theo phạm vi/quy định áp dụng? |

Một app không nên chỉ cập nhật lời hứa trong chính sách rồi bỏ quên code cũ. Ngược lại, nếu đã dừng một luồng thu thập, cần cập nhật thông báo/kê khai cho đúng, xét đến dữ liệu lịch sử còn giữ hoặc chia sẻ ở nơi khác.

## 9. Quyền của chủ thể dữ liệu và vòng đời trên thiết bị

Thông tin người dùng có thể nằm ở **thiết bị**, **máy chủ**, **nền tảng mobile** và **bên thứ ba**. Xóa tài khoản ở backend không mặc nhiên xóa file cache, sự kiện offline chờ gửi hoặc bản sao do SDK giữ.

| Giai đoạn | Kiểm soát và kiểm thử |
| --- | --- |
| **Thu thập** | Mục đích, lượng dữ liệu cần, thông báo, cơ sở xử lý và lựa chọn phù hợp trước khi truy cập/gửi |
| **Sử dụng trong phiên** | Chỉ đọc dữ liệu khi tính năng cần, tắt cảm biến khi kết thúc và tránh chuyển mục đích |
| **Lưu cục bộ** | Tách dữ liệu theo tài khoản, bảo vệ secret, cache và file tạm; dọn khi hết mục đích |
| **Chia sẻ** | Chỉ gửi trường cần thiết tới dịch vụ/phía nhận được phê duyệt; kiểm soát SDK và dữ liệu đi kèm |
| **Đồng bộ offline** | Quy định TTL, mã hóa queue và kiểm tra lại trạng thái quyền/lựa chọn trước khi gửi |
| **Yêu cầu truy cập/sửa/xóa** | Ánh xạ dữ liệu liên quan trên máy chủ, thiết bị, bên phụ; hỗ trợ xác minh và xử lý theo pháp luật áp dụng |
| **Đăng xuất/chuyển tài khoản** | Vô hiệu hóa phiên, xóa hoặc cách ly dữ liệu cũ, cập nhật mapping push/installation ID |
| **Gỡ app/khôi phục** | Không dựa hoàn toàn vào sự kiện uninstall để xóa server; thử khôi phục backup và tái cài đặt |
| **Hết thời hạn** | Xóa hoặc ẩn danh theo chính sách ở các bản sao, không “hồi sinh” dữ liệu đã xóa sau restore |

**Rút quyền OS** có thể chặn việc đọc dữ liệu mới, nhưng không tự xóa dữ liệu đã thu hoặc đã chuyển cho nhà cung cấp. Cần có quy trình xử lý dữ liệu tồn theo quyền của người dùng và nghĩa vụ lưu giữ áp dụng. Nếu pháp luật yêu cầu giữ một số thông tin, phải xác định phạm vi ngoại lệ thay vì hứa xóa mọi bản sao ngay lập tức.

### 9.1. Trường hợp đặc biệt: thiết bị dùng chung hoặc bị thay

Với thiết bị gia đình/dùng chung, dữ liệu ở gần đây, màn hình chuyển ứng dụng, lịch sử tìm kiếm và thông báo có thể lộ cho người dùng tiếp theo. Với thiết bị bị mất hoặc bán lại, hệ thống cần giới hạn tồn tại token, hỗ trợ thu hồi phiên và áp dụng chính sách lưu trữ bảo vệ dữ liệu phù hợp. Đây là rủi ro riêng của mobile mà kiểm tra backend API đơn thuần không phát hiện hết.

## 10. Đánh giá tác động quyền riêng tư (DPIA) trong sản phẩm mobile

Đánh giá tác động cần phù hợp rủi ro và nghĩa vụ pháp lý áp dụng. Khi app xử lý vị trí chính xác liên tục, dữ liệu sức khỏe, sinh trắc học, danh bạ quy mô lớn hoặc theo dõi hành vi trên nhiều dịch vụ, có thể cần xem xét sâu hơn trước khi phát hành.

Khung câu hỏi thực hành:

1. **Mục đích và tính cần thiết:** điều gì không thể đạt được nếu chỉ dùng dữ liệu ít hơn?
2. **Chủ thể dữ liệu:** người dùng bình thường, trẻ em hoặc nhóm dễ bị ảnh hưởng có rủi ro gì?
3. **Nguồn và loại dữ liệu:** cảm biến, ảnh, bản ghi âm, định danh, cookie, telemetry nào được dùng?
4. **Khả năng theo dõi và liên kết:** một ID/SDK có giúp xây dựng lịch sử hành vi hoặc kết hợp dữ liệu từ bên khác không?
5. **Bên nhận và chuyển giao:** SDK, nền tảng cloud, nhân viên hỗ trợ và bên phụ ở đâu? Phân quyền thế nào?
6. **Biện pháp giảm thiểu:** xử lý trên thiết bị, precision reduction, allowlist, giới hạn nền, hạn chế quyền, retention và kiểm toán.
7. **Rủi ro còn lại và quyết định:** ai chịu trách nhiệm xử lý, kiểm chứng và chấp thuận trước khi đưa vào production?

Không nên viết DPIA chỉ dựa trên tài liệu marketing của SDK. Cần dựa trên bằng chứng từ network, build cấu hình, ma trận quyền và kiểm thử các bản sao dữ liệu.

## 11. Tình huống thực hành: ứng dụng chăm sóc sức khỏe trên hai nền tảng

Một ứng dụng cho phép người dùng ghi nhật ký vận động, đính kèm ảnh và nhận nhắc nhở. Nhóm sản phẩm bổ sung SDK analytics và SDK crash reporting. Trên Android app tự động thu một installation ID; trên iOS app có yêu cầu truy cập ảnh trước khi người dùng vào tính năng đính kèm. Khi người dùng từ chối analytics, SDK vẫn gửi event cùng ID cài đặt trong lần mở app tiếp theo.

### 11.1. Phân tích vấn đề

- **Thiết kế xin quyền chưa theo ngữ cảnh:** quyền thư viện chỉ phục vụ chọn ảnh, không nên hiện trước khi người dùng sử dụng tính năng.
- **Analytics không tôn trọng lựa chọn:** SDK vẫn hoạt động khi người dùng đã từ chối đối với mục đích cần lựa chọn đó.
- **Định danh bền vững:** installation ID có thể tạo lịch sử tương tác; mức nhạy cảm tăng vì event gắn với ứng dụng chăm sóc sức khỏe.
- **Sai lệch nền tảng:** hai bản iOS và Android có thể thu các trường khác nhau, trong khi khai báo và test hiện chỉ dựa vào một bản.
- **Nguy cơ từ crash report:** tên màn hình, thông điệp lỗi hoặc breadcrumb có thể tiết lộ nội dung nhật ký hoạt động.

### 11.2. Kế hoạch kiểm thử và cải tiến

1. Lập sơ đồ riêng cho ảnh, nhật ký vận động, push và analytics. Tách loại dữ liệu cần thiết cho chức năng khỏi dữ liệu phân tích sản phẩm.
2. Đưa chọn ảnh vào thời điểm người dùng nhấn “Đính kèm”; ưu tiên system picker, chỉ nhận ảnh đã chọn và xem xét loại metadata EXIF không cần thiết.
3. Rà soát SDK analytics ở cả hai nền tảng: thời điểm khởi tạo, auto collect, ID cài đặt, dữ liệu network và khả năng chặn/khởi tạo theo mục đích được phép.
4. Với crash reporting, chỉ ghi mã lỗi, phiên bản ứng dụng và dữ liệu cần chẩn đoán; loại nội dung nhật ký sức khỏe, token và dữ liệu nhập của người dùng.
5. Kiểm thử các trạng thái cho phép/từ chối/rút lại, chuyển tài khoản, offline/online, chạy nền và gỡ cài đặt; xác nhận SDK không phát request trái chính sách.
6. Đối chiếu lại khai báo với store, tài liệu privacy và hợp đồng với SDK; kiểm tra quyền xóa và retention cả dữ liệu trước đây.
7. Ghi bằng chứng riêng cho từng OS, build và phiên bản SDK; đặt ngưỡng chặn phát hành nếu dữ liệu nhạy cảm vẫn bị gửi trái thiết kế.

**Tiêu chí thành công:** người dùng chỉ cấp quyền ảnh khi cần, từ chối analytics được tôn trọng trên hai nền tảng, các bản ghi sức khỏe không có trong telemetry và quá trình xóa dữ liệu có đầu mối xử lý rõ ràng.

## 12. Ma trận nghiệm thu mẫu

| Mã kiểm thử | Nền tảng/trạng thái | Thao tác | Kết quả cần chứng minh |
| --- | --- | --- | --- |
| PRIV-01 | iOS, cài mới | Mở app nhưng chưa dùng tính năng ảnh | Không yêu cầu quyền thư viện quá sớm hoặc tải nội dung ảnh |
| PRIV-02 | Android, cài mới | Từ chối vị trí và tìm điểm nhận hàng | Có chọn địa chỉ thủ công; không gửi tọa độ qua SDK/API |
| PRIV-03 | Cả hai, cấp quyền giới hạn | Chọn 1 ảnh | Chỉ xử lý ảnh được chọn; không quét toàn bộ thư viện |
| PRIV-04 | Cả hai, chỉ gần đúng | Tìm cửa hàng gần | Không đòi tọa độ chính xác nếu mục đích không cần; output phù hợp mức quyền |
| PRIV-05 | Cả hai, từ chối analytics | Cold start, chuyển màn hình | Không gửi event/định danh thuộc phạm vi đã từ chối |
| PRIV-06 | Cả hai, rút lại lựa chọn | Chạy offline rồi online | Không phát event chờ gửi trái trạng thái hiệu lực; xử lý queue theo chính sách |
| PRIV-07 | Cả hai, chuyển tài khoản | Logout A, login B | Không xem được cache của A; mapping push/token được cập nhật |
| PRIV-08 | Cả hai, luồng lỗi | Tạo lỗi bằng dữ liệu canary | Không có canary trong crash report, APM, alert hoặc SDK thứ ba ngoài quy định |
| PRIV-09 | Cả hai, thiết bị khóa | Nhận thông báo nhạy cảm | Nội dung hiển thị phù hợp privacy setting và chính sách của app |
| PRIV-10 | Cả hai, yêu cầu xóa | Xóa tài khoản và khởi động lại | Dữ liệu thuộc phạm vi xóa được xử lý ở thiết bị, backend và bên nhận; ngoại lệ lưu giữ có căn cứ |
| PRIV-11 | Android/iOS bản build release | Đối chiếu cấu hình | Quyền, SDK, đường truyền và kê khai store khớp hành vi thật |
| PRIV-12 | Cả hai, nâng cấp SDK | Mở lại luồng kiểm thử trọng điểm | Không xuất hiện endpoint, auto event, permission hoặc identifier mới ngoài allowlist |

Mỗi dòng nên kèm **mã build, phiên bản OS, điều kiện thiết bị, ID tài khoản test, bước tái hiện, bằng chứng đã che PII, kết quả thực tế, chủ sở hữu sửa lỗi và trạng thái kiểm thử lại**. Với dữ liệu kiểm thử, dùng canary giả như `privacy.mobile.canary@example.test`, `CANARY_DEVICE_ID_001` hoặc `CANARY_LOCATION_001` thay cho dữ liệu thật.

## 13. Lỗi thường gặp và cách phát hiện

| Nhận định hoặc lỗi | Vì sao sai | Cách kiểm chứng |
| --- | --- | --- |
| “Người dùng đã bấm Allow nên mọi SDK được dùng dữ liệu đó” | OS permission không tương đương quyền dùng cho mọi mục đích | Kiểm tra sự tách biệt giữa chức năng chính, analytics, quảng cáo và chia sẻ |
| “Không có email trong event tức không có PII” | Installation ID, IP, device fingerprint hoặc vị trí vẫn có thể nhận diện | Phân tích request thực tế và khả năng liên kết |
| “iOS đã test đạt nên Android tương tự” | SDK, OS permission và cấu hình build khác nhau | Chạy ma trận riêng cho từng nền tảng và phiên bản hỗ trợ |
| “Đã cập nhật App Store/Google Play declaration là đủ” | Khai báo không chặn SDK thu thập hoặc gửi request | Đối chiếu build, network, storage và bên nhận |
| “Thu hồi quyền sẽ tự xóa dữ liệu cũ” | OS thường chỉ điều chỉnh quyền truy cập mới; dữ liệu đã gửi có thể còn | Kiểm tra cache, queue, backend, nhà cung cấp và retention |
| “Chỉ cần mã hóa Keychain/Keystore là dữ liệu trên máy an toàn” | Log, ảnh tạm, notification, clipboard và backup còn nhiều điểm lộ | Kiểm kê mọi nơi lưu/hiển thị và kiểm thử logout/restore |
| “Chạy SDK theo chế độ server-side sẽ bỏ qua quyền riêng tư” | Dữ liệu vẫn có thể được nhận, liên kết và chuyển tiếp | Kiểm tra cơ sở xử lý, sự lựa chọn, schema và luồng tới bên nhận |
| “Ẩn thông tin trên giao diện sẽ ngăn session replay lấy được” | SDK ghi ở tầng khác có thể vẫn thu nội dung | Kiểm thử payload và cấu hình SDK từ đầu đến cuối |

## 14. Checklist trước khi phát hành

- [ ] Các mục đích xử lý và trường dữ liệu được ghi rõ cho từng chức năng, nền tảng và SDK.
- [ ] Có sơ đồ luồng thu thập, lưu, chia sẻ và xóa dữ liệu từ thiết bị đến backend và bên thứ ba.
- [ ] Permission trong build và lời giải thích đều phục vụ đúng mục đích, xin đúng lúc và đúng phạm vi.
- [ ] Đã thử từ chối, giới hạn, một lần, thu hồi, chạy nền, offline/online và chuyển tài khoản trên các bản OS được hỗ trợ.
- [ ] Vị trí, ảnh, microphone, camera, danh bạ và thông tin nhạy cảm không được truy cập khi không cần.
- [ ] SDK analytics, crash, bản đồ, push, quảng cáo và session replay đã được kiểm tra cơ chế auto collection, định danh và network request.
- [ ] Thông tin privacy trên App Store/Google Play và trong app nhất quán với **bản build phát hành**, bao gồm SDK.
- [ ] Không lộ token, email, tọa độ, ảnh, ID ổn định hoặc dữ liệu nhạy cảm qua URL, log, trace, notification, clipboard, backup và telemetry ngoài chính sách.
- [ ] Có phương án secure storage, logout, tài khoản dùng chung, session revocation và xử lý dữ liệu sau cài lại/restore.
- [ ] Yêu cầu của chủ thể dữ liệu có quy trình ở thiết bị, server và nhà cung cấp, có xét ngoại lệ pháp lý và thời hạn lưu giữ.
- [ ] Các phát hiện rủi ro, bằng chứng kiểm thử và trách nhiệm khắc phục đã được ghi nhận; đánh giá tác động khi cần.
- [ ] Có quy trình chạy lại ma trận trọng điểm sau khi cập nhật OS, SDK, manifest, privacy setting hoặc tính năng mới.

## 15. Ghi nhớ

**Kiểm tra privacy trên các nền tảng là đối chiếu lời hứa với hành vi dữ liệu thực tế.** iOS/iPadOS và Android có cơ chế quyền, SDK, công cụ khai báo và điều kiện chạy nền khác nhau; bài kiểm tra phải bao gồm từng trạng thái lựa chọn của người dùng và toàn bộ luồng từ cảm biến đến bên nhận.

Áp dụng **Privacy by Design** bằng cách bắt đầu với mục đích rõ ràng, chỉ thu phần tối thiểu, giải thích minh bạch, tôn trọng quyền giới hạn/từ chối, theo dõi dữ liệu qua network và nơi lưu, rồi bảo đảm việc chia sẻ, lưu giữ, xóa và thực hiện quyền chủ thể được vận hành thống nhất. Một tính năng mobile chỉ được xem là phù hợp khi có **bằng chứng kiểm thử trên các nền tảng được hỗ trợ**, không chỉ có hộp thoại xin quyền hoặc một tài liệu khai báo.
