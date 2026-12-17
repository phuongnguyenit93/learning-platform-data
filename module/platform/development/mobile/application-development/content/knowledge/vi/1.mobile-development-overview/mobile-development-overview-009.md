# Xây dựng lộ trình thực hành trên trình giả lập và thiết bị thật

Trong mô-đun `MOBILE_APPLICATION_DEVELOPMENT` (phát triển ứng dụng di động), người học đi từ **thiết kế giao diện** đến **kiểm thử và phát hành** ứng dụng Android/iOS. Một ứng dụng chạy được trên máy tính mới chứng minh rằng một phần luồng phát triển hoạt động; nó chưa cho biết ứng dụng có xử lý đúng quyền truy cập, thay đổi vòng đời, mất mạng, lưu trữ ngoại tuyến, giới hạn tác vụ nền và đặc điểm phần cứng thật hay không.

Bài này hướng dẫn xây dựng **lộ trình thực hành có đầu ra kiểm chứng được**, sử dụng cả trình giả lập Android (Android Emulator), trình mô phỏng iOS (iOS Simulator) và thiết bị thật. Lộ trình áp dụng cho ứng dụng viết bằng SDK gốc hoặc framework đa nền tảng; các thao tác công cụ được nêu rõ theo từng hệ điều hành.

## 1. Mục tiêu và sản phẩm thực hành

Sau bài học, người học có thể:

1. Chuẩn bị môi trường xây dựng và chạy một ứng dụng trên ít nhất một thiết bị ảo, sau đó cài và chạy trên thiết bị thật thuộc nền tảng mục tiêu.
2. Phân biệt những đặc tính kiểm tra tốt trên thiết bị ảo với những đặc tính phải kiểm tra trên phần cứng thực.
3. Lập lộ trình theo mốc: giao diện và vòng đời → lưu trữ ngoại tuyến → quyền truy cập/tích hợp hệ thống → độ tin cậy → đóng gói bản thử nghiệm.
4. Viết ca kiểm thử có điều kiện đầu vào, thao tác, kết quả mong đợi và bằng chứng; phát hiện và tái hiện lỗi.
5. Đưa ra quyết định chọn SDK gốc hoặc giải pháp đa nền tảng dựa trên yêu cầu ứng dụng và nguồn lực kiểm thử.

### Bài tập xuyên suốt: Nhật ký công việc ngoại tuyến

Xây một ứng dụng nhỏ có màn hình danh sách và biểu mẫu cho phép:

- Tạo, xem, sửa và xóa mục công việc với các trường `id`, `title`, `note`, `createdAt`, `done`.
- Lưu dữ liệu cục bộ để **tắt mạng, đóng ứng dụng, mở lại vẫn thấy dữ liệu**.
- Đính kèm một ảnh được người dùng chọn qua bộ chọn ảnh của hệ thống (phần mở rộng).
- Đặt lời nhắc cục bộ cho một mục công việc, sau khi người dùng đồng ý quyền thông báo nếu hệ điều hành yêu cầu (phần mở rộng).
- Hiển thị trạng thái rõ ràng khi dữ liệu trống, thao tác lỗi hoặc quyền truy cập bị từ chối.

**Phạm vi tối thiểu** là hai tính năng đầu tiên. Các tính năng ảnh và lời nhắc là mốc mở rộng nhằm thực hành quyền truy cập và tích hợp hệ thống. Không bắt buộc triển khai máy chủ hay đồng bộ tài khoản: tránh đưa thêm phụ thuộc mạng vào bài tập kiểm thử ngoại tuyến. Mỗi nhóm chọn **một nền tảng chính** để làm đủ lộ trình; có thể lặp lại trên nền tảng thứ hai nếu có thiết bị và máy phát triển tương ứng.

**Tiêu chí hoàn tất:** có bản ứng dụng cài được; một bộ ca kiểm thử đã chạy trên môi trường ảo và máy thật; nhật ký lỗi; ảnh/video hoặc bản ghi kiểm thử chứng minh những hành vi quan trọng; bản tổng kết điều kiện còn hạn chế.

## 2. Chọn công cụ và thiết bị trước khi bắt đầu

| Nhánh thực hành | Máy phát triển và bộ công cụ | Môi trường ảo | Thiết bị thật |
|---|---|---|---|
| Android gốc | Windows, macOS hoặc Linux; Android Studio, Android SDK; Kotlin với Jetpack Compose hoặc giao diện Android phù hợp dự án | Android Emulator, cấu hình Android Virtual Device (AVD) | Điện thoại Android; kết nối USB hoặc phương án gỡ lỗi không dây được hỗ trợ; bật gỡ lỗi trong tùy chọn nhà phát triển |
| iOS gốc | **macOS**, Xcode, Swift và SwiftUI hoặc UIKit | iOS Simulator trong Xcode | iPhone; cài ứng dụng bằng Xcode với thiết lập ký mã phù hợp; bật Developer Mode khi hệ điều hành yêu cầu |
| Đa nền tảng | Flutter/Dart hoặc React Native/JavaScript/TypeScript; bộ công cụ Android và/hoặc iOS tương ứng | Android Emulator; iOS Simulator khi có macOS và Xcode | Thiết bị thật của **từng hệ điều hành định phát hành** |

**Lưu ý:** iOS Simulator và quy trình build iOS bằng Xcode cần macOS. Có Windows và Android Studio không đồng nghĩa có thể chạy iOS Simulator. Khi chưa có máy Mac hoặc iPhone, có thể hoàn tất nhánh Android và ghi rõ phần kiểm thử iOS chưa thực hiện; không được suy từ kết quả Android sang iOS.

### Ma trận thiết bị tối thiểu

Hãy ghi lại thiết bị thực có sẵn thay vì giả định một mẫu điện thoại cụ thể:

| Hồ sơ | Gợi ý cấu hình | Mục đích |
|---|---|---|
| Thiết bị ảo A | Màn hình nhỏ/trung bình; phiên bản hệ điều hành đang được dự án hỗ trợ | Vòng lặp sửa–chạy nhanh, thử kích thước màn hình và thao tác cơ bản |
| Thiết bị ảo B (nếu có) | Màn hình hoặc phiên bản hệ điều hành khác A | Phát hiện lỗi giao diện và khác biệt hành vi theo phiên bản |
| Thiết bị thật T1 | Điện thoại thuộc nền tảng chính; có cáp hoặc kết nối gỡ lỗi phù hợp | Kiểm tra cài đặt, tương tác chạm, độ mượt, lưu trữ, quyền và mạng thực |
| Thiết bị thật T2 (nếu có) | Dòng máy hoặc phiên bản hệ điều hành khác T1 | Thử khả năng tương thích và chênh lệch hiệu năng |

Ghi `model`, `OS version`, độ phân giải hoặc cỡ màn hình, phiên bản ứng dụng, kiểu kết nối và ngày thử vào biên bản. Số lượng thiết bị không phải thước đo duy nhất: một bộ thử nhỏ nhưng có ca kiểm thử rõ ràng sẽ hữu ích hơn nhiều lần bấm thử không lưu kết quả.

## 3. Lộ trình tám buổi với đầu ra đo được

Thời lượng là gợi ý cho người đã biết lập trình cơ bản; điều chỉnh theo tiến độ mà **không bỏ bước chạy trên thiết bị thật**.

| Buổi | Trọng tâm | Thao tác bắt buộc | Bằng chứng bàn giao |
|---|---|---|---|
| **1 — Dựng môi trường** (90–120 phút) | SDK, thiết bị ảo, thiết bị thật | Tạo dự án; mở ứng dụng mẫu trên thiết bị ảo; kết nối và chạy lên máy thật | Ảnh chụp hai lần chạy, thông tin cấu hình hai môi trường |
| **2 — Giao diện và vòng đời** (120 phút) | Danh sách, biểu mẫu, điều hướng, trạng thái màn hình | Tạo/sửa/xóa mục tạm trong bộ nhớ; thử xoay màn hình, đưa ứng dụng xuống nền và quay lại | Sơ đồ luồng màn hình, ca kiểm thử tạo/sửa/xóa và vòng đời |
| **3 — Lưu trữ ngoại tuyến** (120 phút) | Kho dữ liệu cục bộ, khởi tạo lại ứng dụng | Lưu mục vào Room/SQLite, SwiftData/Core Data hoặc kho tương đương; ngắt mạng và mở lại | Video/ảnh dữ liệu vẫn tồn tại; kết quả thử với mạng tắt |
| **4 — Tích hợp hệ thống** (120 phút) | Bộ chọn ảnh, quyền, thông báo cục bộ | Thêm một tính năng mở rộng; thử đồng ý và từ chối quyền khi được hỏi | Bảng kết quả theo các trạng thái quyền và ảnh chức năng |
| **5 — Đối chiếu máy thật** (120 phút) | Cảm ứng, bàn phím, lưu trữ, độ mượt, mạng | Chạy lại các luồng chính trên máy thật; thử chuyển Wi-Fi/dữ liệu di động/chế độ máy bay khi phù hợp | Danh sách khác biệt giữa ảo và thật; lỗi kèm bước tái hiện |
| **6 — Lỗi và tác vụ nền** (120 phút) | Gián đoạn, khôi phục, giới hạn chạy nền | Đóng/mở lại; thử dữ liệu không hợp lệ, bộ nhớ/dung lượng có giới hạn nếu môi trường cho phép; kiểm tra lời nhắc khi ứng dụng ở nền | Biên bản các ca lỗi; mô tả hành vi khi ứng dụng trở lại |
| **7 — Chất lượng sử dụng** (90–120 phút) | Khả năng truy cập, cỡ chữ, chế độ sáng/tối, hiệu năng | Tăng cỡ chữ; thử TalkBack/VoiceOver nếu có; xem thao tác chậm và log lỗi | Bảng lỗi giao diện/khả năng truy cập, trước–sau sửa |
| **8 — Đóng gói và đánh giá** (120 phút) | Bản build thử, hồi quy, quyết định đạt/chưa đạt | Tạo bản debug hoặc bản phân phối nội bộ thích hợp; chạy lại bộ ca quan trọng trên T1 | Gói cài đặt/bản build, ma trận kiểm thử, báo cáo còn tồn tại |

**Cổng kiểm tra sau mỗi buổi:** chỉ chuyển sang buổi tiếp khi có sản phẩm chạy được và ít nhất một kết quả thử có thể tái hiện. Riêng buổi 1 cần xác nhận kết nối máy thật ngay: lỗi driver, quyền gỡ lỗi hoặc ký ứng dụng nếu để cuối lộ trình sẽ cản trở toàn bộ phần nghiệm thu.

## 4. Quy trình thực hành trên trình giả lập và trình mô phỏng

### 4.1 Android Emulator

1. Cài Android Studio và các thành phần Android SDK/Emulator cần thiết cho phiên bản mục tiêu; bảo đảm máy tính hỗ trợ và đã cấu hình tăng tốc ảo hóa phù hợp.
2. Trong Device Manager, tạo **AVD** với thiết bị và system image có sẵn. Ưu tiên cấu hình vừa sức máy để thời gian chạy lại ngắn.
3. Chọn AVD khi chạy ứng dụng từ Android Studio. Kiểm tra màn hình khởi động, thao tác chạm, bàn phím và việc tạo một mục mới.
4. Dùng các thiết lập của emulator hoặc hệ điều hành giả lập để thử xoay màn hình, cỡ chữ lớn, chế độ tối, tắt mạng và thay đổi vị trí thử nghiệm (khi tính năng cần).
5. Ghi nhận một ca thử sau khi đóng và mở lại ứng dụng. **Snapshot của emulator không phải bằng chứng dữ liệu ứng dụng đã được lưu đúng**: cần kiểm tra lưu trữ bằng thao tác mở lại và, khi thích hợp, làm mới tiến trình ứng dụng.

Một số lệnh Android Debug Bridge (ADB) hữu ích khi Android SDK đã được cấu hình trong `PATH`:

```powershell
# Liệt kê thiết bị/AVD mà ADB đang nhận
adb devices

# Cài lại bản debug nếu đã tạo được APK và biết đúng đường dẫn
adb install -r .\app-debug.apk
```

Lệnh cài chỉ là ví dụ về cách thao tác; tên và vị trí APK thực phụ thuộc cấu hình dự án. Khi có nhiều thiết bị đang kết nối, cần chỉ định đúng thiết bị đích trong Android Studio hoặc qua tùy chọn `-s <serial>` của ADB. Không đưa số sê-ri, thông tin tài khoản hay log chứa dữ liệu riêng tư vào báo cáo công khai.

### 4.2 iOS Simulator

1. Trên **Mac**, cài Xcode và simulator runtime tương ứng với phiên bản iOS cần thử.
2. Mở dự án trong Xcode, chọn một thiết bị Simulator ở đích chạy, build và chạy ứng dụng.
3. Kiểm tra bố cục, bàn phím ảo, điều hướng, các trạng thái giao diện, chế độ sáng/tối và nội dung với Dynamic Type lớn.
4. Thử kết thúc rồi chạy lại ứng dụng để kiểm tra trạng thái lưu trữ; quan sát log/console khi gặp lỗi.
5. Nếu cần thao tác dòng lệnh, có thể liệt kê simulator hoặc chụp ảnh màn hình của simulator đang boot:

```bash
xcrun simctl list devices available
xcrun simctl io booted screenshot ios-simulator.png
```

Đường dẫn ảnh xuất ra phụ thuộc thư mục đang chạy lệnh. Những khác biệt về phần cứng, tài nguyên, thông báo và dịch vụ hệ thống khiến kết quả Simulator **không thay thế** phép thử trên iPhone.

### 4.3 Ghi giới hạn của môi trường ảo

Emulator và Simulator cho phép tạo lại nhiều trạng thái nhanh chóng, nhưng có thể dùng camera giả lập, vị trí mô phỏng, cấu hình mạng của máy chủ và tài nguyên xử lý khác thiết bị thực. Với ảnh chụp trực tiếp, cảm biến, Bluetooth, sinh trắc học, thông báo đẩy, hao pin hoặc chạy nền, hãy kiểm chứng trên phần cứng thật nếu ứng dụng sử dụng các tính năng đó. Không đồng nhất việc **chọn ảnh có sẵn từ thư viện** với việc **truy cập trực tiếp camera**: hai luồng có thể có yêu cầu quyền khác nhau.

## 5. Quy trình chạy và kiểm thử trên thiết bị thật

### Android

1. Bật tùy chọn nhà phát triển và USB debugging trên điện thoại thử nghiệm; sử dụng thiết bị được phép gỡ lỗi.
2. Kết nối với máy tính, chấp thuận yêu cầu ủy quyền gỡ lỗi trên điện thoại và xác minh điện thoại xuất hiện ở `adb devices` hoặc Device Manager.
3. Chọn đúng thiết bị trong Android Studio, build và chạy ứng dụng. Nếu thiết bị không được nhận, kiểm tra cáp có truyền dữ liệu, chế độ USB, quyền truy cập và driver cần thiết (đặc biệt trên Windows).
4. Rút cáp nếu muốn kiểm tra hành vi sử dụng thông thường; chạy ứng dụng bằng biểu tượng trên điện thoại, thử thao tác chạm, nhập liệu, khóa/mở khóa và chuyển ứng dụng.
5. Lặp lại các ca mất mạng, từ chối quyền, dữ liệu sau mở lại và giao diện trên màn hình thực. Chụp bằng chứng không chứa thông tin cá nhân.

### iOS

1. Dùng máy Mac và Xcode, kết nối iPhone được phép thử; chấp nhận tin cậy máy tính khi được hỏi.
2. Chọn iPhone làm đích chạy và cấu hình **Signing & Capabilities** phù hợp với tài khoản/team và định danh ứng dụng. Xử lý thông báo ký mã trước khi đánh giá chức năng.
3. Bật **Developer Mode** nếu phiên bản iOS yêu cầu, sau đó chạy và kiểm tra ứng dụng trên iPhone.
4. Thử tắt/mở ứng dụng, chuyển nền, đổi mạng, tăng cỡ chữ, từ chối quyền và theo dõi console khi có lỗi.
5. Đối chiếu với ca tương ứng trên Simulator, ghi rõ các khác biệt. Việc cài bản thử nội bộ hay phân phối qua TestFlight có quy trình ký, tài khoản và điều kiện riêng; không mặc định rằng một bản build chạy trên Simulator là gói cài được cho iPhone.

### Điểm cần quan sát khi ra khỏi môi trường ảo

- **Tương tác thực:** cảm ứng nhiều lần, bàn phím che biểu mẫu, nút quay lại trên Android, vùng an toàn quanh camera/notch và thanh điều hướng.
- **Mạng và lưu trữ:** thao tác khi ngoại tuyến, đổi mạng giữa chừng, thiết bị ít dung lượng và mở lại ứng dụng.
- **Quyền riêng tư:** quyền được hỏi đúng lúc cần, nội dung giải thích dễ hiểu; từ chối quyền vẫn có cách tiếp tục sử dụng chức năng không phụ thuộc quyền đó.
- **Vòng đời:** màn hình khóa, cuộc gọi/thông báo làm gián đoạn, đưa ứng dụng xuống nền rồi quay lại, hệ điều hành có thể thu hồi tiến trình.
- **Hiệu năng và năng lượng:** tốc độ mở màn hình, cuộn danh sách dài, thiết bị nóng hoặc hao pin bất thường; dùng công cụ đo thay cho đánh giá chỉ bằng cảm giác.

## 6. Ma trận kiểm thử: chạy ở đâu và kết luận thế nào?

Ký hiệu: **B** = kiểm tra bắt buộc; **K** = kiểm tra khi có điều kiện hoặc tính năng; **—** = không áp dụng nếu không có tính năng. Cột “Máy thật” chỉ tính trên nền tảng mà dự án hỗ trợ.

| Ca | Nội dung và kết quả mong đợi | Thiết bị ảo | Máy thật |
|---|---|:---:|:---:|
| TC-01 | Cài và khởi động: không crash, vào màn hình danh sách | B | B |
| TC-02 | Tạo/sửa/đánh dấu hoàn tất/xóa mục: danh sách phản ánh đúng thao tác | B | B |
| TC-03 | Tạo mục → tắt mạng → đóng/mở lại: nội dung đã lưu còn nguyên | B | B |
| TC-04 | Nhấn lưu khi trường tiêu đề trống: có thông báo hợp lệ, không sinh dữ liệu rác | B | B |
| TC-05 | Xoay màn hình hoặc đổi kích thước: nội dung không bị cắt, dữ liệu không mất ngoài chủ đích thiết kế | B | B |
| TC-06 | Chuyển nền và quay lại: màn hình phục hồi nhất quán, không nhân đôi thao tác | B | B |
| TC-07 | Tăng cỡ chữ, bật chế độ tối: vẫn đọc và thao tác được | B | B |
| TC-08 | Chọn ảnh từ thư viện: ảnh đúng, hủy chọn không làm hỏng biểu mẫu | K | K |
| TC-09 | Từ chối quyền tính năng tùy chọn: ứng dụng giải thích và xử lý an toàn | K | B nếu có tính năng |
| TC-10 | Tạo lời nhắc cục bộ: người dùng nhận thông báo khi điều kiện hệ thống cho phép | K | B nếu có tính năng |
| TC-11 | Dùng mạng thật, khóa màn hình, điều kiện pin và tải máy thông thường: không phát sinh lỗi nghiêm trọng | K | B |
| TC-12 | Chạy lại luồng chính trên bản build cuối: không tái xuất hiện lỗi đã sửa | B | B |

Các ca TC-09 và TC-10 phụ thuộc phiên bản hệ điều hành và cách triển khai. Android 13 trở lên có quyền thông báo khi chạy cho phần lớn ứng dụng gửi thông báo; iOS yêu cầu xin phép người dùng để hiển thị thông báo. Với bộ chọn ảnh hiện đại do hệ điều hành cung cấp, ứng dụng thường không cần xin quyền đọc toàn bộ thư viện ảnh. Quyền camera, vị trí hoặc thư viện chỉ cần đưa vào kịch bản nếu ứng dụng **thật sự** sử dụng API tương ứng.

**Nguyên tắc kết luận:** đánh dấu `PASS` khi kết quả quan sát khớp kỳ vọng, `FAIL` khi khác kỳ vọng, `BLOCKED` khi không đủ điều kiện thử và `N/A` khi ca không thuộc phạm vi chức năng. Không dùng `PASS` thay cho trường hợp chưa chạy.

### Mẫu ca kiểm thử đầy đủ

**TC-03 — Dữ liệu vẫn tồn tại khi ngoại tuyến**

- **Điều kiện đầu vào:** ứng dụng được cài trên Android hoặc iOS; đã tạo mục `CV-001` với tiêu đề “Kiểm tra thiết bị” và ghi chú “Hoàn tất lúc 14:00”.
- **Bước 1:** mở danh sách và xác nhận `CV-001` xuất hiện đúng hai trường trên.
- **Bước 2:** bật chế độ máy bay hoặc ngắt toàn bộ đường mạng dùng được; bảo đảm ứng dụng không còn kết nối mạng.
- **Bước 3:** sửa ghi chú của `CV-001` thành “Hoàn tất lúc 14:30”, nhấn lưu, thoát ứng dụng và mở lại.
- **Bước 4:** mở `CV-001`, đối chiếu ghi chú và trạng thái; nếu ứng dụng có bộ nhớ đệm nhiều tầng thì tải lại màn hình theo cách dùng bình thường.
- **Kết quả mong đợi:** `CV-001` vẫn tồn tại, ghi chú là “Hoàn tất lúc 14:30”, không xuất hiện bản ghi trùng hoặc lỗi đòi kết nối mạng.
- **Bằng chứng:** ảnh màn hình trước/sau, tên thiết bị, phiên bản hệ điều hành, mã bản build, trạng thái mạng, trạng thái `PASS/FAIL`.

Một ca thử cần **đủ điều kiện để người khác thực hiện lại**. Ví dụ, “mất dữ liệu sau khi mở app” là mô tả lỗi chưa đủ; hãy ghi thêm cách tạo dữ liệu, thời điểm ngắt mạng, cách đóng/mở, máy và bản build.

## 7. Xử lý vòng đời, quyền, ngoại tuyến và tác vụ nền

Các nội dung dưới đây dễ bị bỏ qua nếu chỉ thử bằng thao tác “mở ứng dụng rồi bấm một vài nút”.

### 7.1 Vòng đời và khôi phục trạng thái

Trên Android, activity có thể được tạo lại khi thay đổi cấu hình; trên iOS, ứng dụng có các giai đoạn active/inactive/background. Ở cả hai nền tảng, hệ điều hành có thể chấm dứt tiến trình khi cần tài nguyên. Vì vậy:

- **Trạng thái tạm của giao diện** (ví dụ bộ lọc đang chọn) phải có chiến lược lưu/khôi phục phù hợp; **dữ liệu nghiệp vụ đã xác nhận lưu** phải nằm ở kho bền vững.
- Không dùng biến toàn cục hoặc bộ nhớ giao diện làm nguồn lưu trữ duy nhất cho nhật ký công việc.
- Phân biệt **đóng màn hình**, **đưa ứng dụng xuống nền**, **người dùng buộc dừng** và **hệ điều hành thu hồi tiến trình**. Đây là các tình huống khác nhau; một thao tác vuốt đóng ứng dụng không mô phỏng chính xác mọi dạng thu hồi tiến trình.
- Với Android có thể dùng cơ chế lưu trạng thái giao diện như `ViewModel`/`SavedStateHandle` theo nhu cầu; với iOS dùng mô hình trạng thái và lớp lưu trữ tương ứng. Không cần mang toàn bộ dữ liệu lâu dài vào state giao diện.

### 7.2 Quyền truy cập theo nhu cầu

Luồng tốt cho tính năng tùy chọn là: người dùng chủ động chọn hành động → ứng dụng giải thích lợi ích → hệ điều hành hỏi quyền khi cần → ứng dụng xử lý cả **cho phép**, **từ chối**, **đã từ chối trước đó**. Nếu quyền bị chặn ở mức cài đặt, có thể hướng dẫn người dùng mở Cài đặt để thay đổi; không lặp hộp thoại xin quyền vô hạn.

Ví dụ, khi sử dụng bộ chọn ảnh của hệ thống để đính kèm một ảnh sẵn có, hãy ưu tiên API cấp quyền chọn theo từng tệp phù hợp phiên bản hệ điều hành. Chỉ thêm quyền camera khi ứng dụng có chức năng chụp ảnh cần quyền đó. Không yêu cầu quyền vị trí hay truy cập toàn bộ kho ảnh vì tiện cho lập trình.

### 7.3 Ngoại tuyến và dữ liệu an toàn

Với mẫu ứng dụng, lưu dữ liệu trong một kho cục bộ có cấu trúc: Room (Android), SwiftData/Core Data (iOS), SQLite hoặc thư viện tương đương. Đặt định danh ổn định cho từng mục, xác nhận thao tác lưu thành công trước khi báo “Đã lưu”, và kiểm tra lỗi ghi dữ liệu. Tránh ghi dữ liệu nhạy cảm vào log và không đưa khóa bí mật vào gói ứng dụng.

Nếu sau này bổ sung đồng bộ, cần thiết kế riêng cách xếp hàng tác vụ khi mất mạng, xử lý retry và xung đột giữa các bản ghi. **Bài tập hiện tại chỉ yêu cầu dữ liệu cục bộ chính xác**, không suy rằng thử tắt mạng đã kiểm chứng chức năng đồng bộ chưa xây dựng.

### 7.4 Tác vụ nền và thông báo

Nên phân biệt **nhắc việc cục bộ** với **gọi mạng định kỳ ở nền**:

- Thông báo/lời nhắc cục bộ phụ thuộc quyền hiển thị thông báo và cơ chế lập lịch của hệ điều hành; cần thử cả khi ứng dụng không ở màn hình trước.
- Android có `WorkManager` cho công việc nền có thể trì hoãn, với các điều kiện như kết nối mạng. Lịch chạy chịu điều phối hệ thống và **không hứa chính xác đến từng giây**.
- iOS có cơ chế background tasks với thời điểm và thời lượng do hệ thống quyết định; không giả định một vòng lặp nền có thể chạy liên tục như ứng dụng trên desktop.
- Thao tác người dùng **buộc dừng** hoặc những chế độ tiết kiệm pin có thể ảnh hưởng đáng kể đến tác vụ nền. Báo cáo cần ghi điều kiện máy và độ trễ thực tế, không tuyên bố thông báo/tác vụ luôn được thực thi đúng giờ.

## 8. Thu thập bằng chứng, ghi lỗi và nghiệm thu

### Nhật ký tối thiểu cho mỗi ca

| Trường | Ví dụ giá trị |
|---|---|
| `testCaseId` | `TC-03` |
| `build` | `0.1.0-debug (12)` |
| `environment` | `Android Emulator / Android thật / iOS Simulator / iPhone` |
| `deviceOs` | Tên thiết bị và phiên bản OS đã quan sát |
| `precondition` | Đã tạo `CV-001`, đang online |
| `actions` | Tắt mạng → sửa ghi chú → đóng/mở lại |
| `expected` | Ghi chú mới còn nguyên |
| `actual` | Ghi rõ dữ liệu quan sát được |
| `result` | `PASS`, `FAIL`, `BLOCKED` hoặc `N/A` |
| `evidence` | Tên file ảnh/video hoặc đoạn log đã loại dữ liệu riêng tư |

Khi phát hiện lỗi, ghi **mức ảnh hưởng**, **bước tái hiện ngắn nhất**, **kết quả mong đợi**, **kết quả thực tế**, **thiết bị/OS/build**, và trạng thái đã sửa/chưa sửa. Nếu lỗi chỉ xuất hiện trên máy thật, không xóa hoặc hạ mức lỗi vì emulator chạy đúng. Chạy lại đúng ca trên bản sửa và thêm ca liên quan để tránh tái phát.

### Quy tắc chấm đạt cho bài thực hành

Một nhóm được xem là **đạt phạm vi tối thiểu** khi:

1. Ứng dụng cài và mở được trên thiết bị ảo **và** tối thiểu một máy thật của nền tảng chính.
2. Tạo/xem/sửa/xóa mục hoạt động nhất quán; dữ liệu đã lưu còn sau khi ngắt mạng và mở lại.
3. Các ca `TC-01` đến `TC-07` và `TC-12` đã chạy, có kết quả trên những môi trường yêu cầu ở ma trận. Những khác biệt theo nền tảng được giải thích; `BLOCKED` không tính là đạt.
4. Không còn lỗi nghiêm trọng làm crash, mất dữ liệu, ngăn sử dụng luồng chính hoặc làm lộ dữ liệu riêng tư trong phạm vi đã thử.
5. Có bản build xác định được phiên bản, tập bằng chứng và danh sách giới hạn: thiết bị/phiên bản OS chưa thử, tính năng mở rộng chưa làm và lỗi còn tồn tại.

Nếu nhóm chọn làm thêm ảnh hoặc lời nhắc, phải bổ sung kết quả thử tương ứng với `TC-08` đến `TC-10` và xử lý quyền đúng cách. Nếu một nền tảng chưa có thiết bị thật, ghi rõ **chưa đủ bằng chứng nghiệm thu nền tảng đó**.

## 9. Khi nào chọn SDK gốc, khi nào chọn đa nền tảng?

Quyết định này nên được đưa ra trước buổi 1, nhưng có thể đánh giá lại sau buổi 5 khi thấy khác biệt giữa các máy.

| Tiêu chí | SDK gốc (Kotlin/Android, Swift/iOS) | Đa nền tảng (ví dụ Flutter, React Native) |
|---|---|---|
| Mục tiêu học | Phù hợp khi muốn hiểu sâu vòng đời, quyền, API nền tảng và công cụ gỡ lỗi | Phù hợp khi cần giao diện và nghiệp vụ tương đồng giữa Android/iOS |
| Độ phủ mã nguồn | Mỗi nền tảng có phần triển khai riêng | Có thể dùng chung đáng kể phần giao diện/nghiệp vụ |
| Tích hợp cảm biến và tác vụ nền | Tiếp cận API gốc trực tiếp, tài liệu và thay đổi theo từng OS | Phụ thuộc khả năng của plugin/bridge; chức năng đặc thù có thể cần mã gốc |
| Kiểm thử và phát hành | Vẫn phải kiểm thử trên các mẫu thiết bị và OS định hỗ trợ | **Vẫn phải** kiểm thử hai nền tảng, quyền, hiệu năng, ký bản build và quy trình phát hành riêng |

**Khuyến nghị theo mục tiêu thực hành:** nếu nhóm cần học sâu một SDK và chỉ có một loại máy thật, bắt đầu bằng SDK gốc của nền tảng đó. Nếu yêu cầu sản phẩm là chạy trên cả Android và iOS với đội nhỏ, cân nhắc framework đa nền tảng nhưng phải dự trù máy Mac/thiết bị iPhone cho phần iOS. Không chọn framework chỉ dựa trên việc giao diện của bản demo chạy được trong emulator.

## 10. Những vướng mắc thường gặp

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Android Emulator chạy quá chậm hoặc không khởi động | Kiểm tra hỗ trợ ảo hóa/tăng tốc của máy, system image, tài nguyên RAM, xung đột công cụ ảo hóa và log của emulator |
| Android Studio không nhận điện thoại | Cáp có hỗ trợ truyền dữ liệu, USB debugging, hộp thoại cho phép gỡ lỗi, driver Windows, danh sách `adb devices` |
| Xcode chạy được Simulator nhưng không cài lên iPhone | Thiết bị đã tin cậy máy Mac chưa, Developer Mode, Signing & Capabilities, định danh ứng dụng và quyền của tài khoản/team |
| Dữ liệu mất sau mở lại | Kiểm tra đã ghi xuống kho bền vững chưa, có xóa dữ liệu khi khởi tạo lại không, thao tác ghi có báo lỗi không |
| Quyền không hiện hộp thoại ở lần chạy tiếp | Kiểm tra trạng thái quyền đã được cấp/từ chối trước đó; thử đặt lại quyền trong môi trường kiểm thử thay vì giả định hộp thoại xuất hiện mỗi lần |
| Thông báo hoặc tác vụ nền đến muộn | Kiểm tra quyền thông báo, cài đặt tiết kiệm pin, cách lập lịch, trạng thái ứng dụng và chính sách nền của OS |
| Emulator ổn, máy thật lỗi bố cục | Kiểm tra kích thước chữ, vùng hiển thị an toàn, mật độ điểm ảnh, bàn phím và thanh điều hướng trên máy thật |

## 11. Bài tự đối chiếu sau khi hoàn thành

Hãy dùng chính ứng dụng và biên bản của nhóm để trả lời:

1. Trình giả lập đã giúp tìm lỗi nào nhanh hơn thiết bị thật? Lỗi nào chỉ lộ ra trên phần cứng thật? Nêu **một ca thực tế và bằng chứng** cho mỗi loại.
2. Dữ liệu `CV-001` còn sau khi đóng/mở ứng dụng chứng minh điều gì? Vì sao kết quả ấy chưa đủ chứng minh cơ chế đồng bộ từ xa?
3. Nếu người dùng từ chối quyền thông báo hoặc không cho truy cập ảnh, màn hình nào còn phải hoạt động? Người dùng nhận được thông tin gì?
4. Nếu một lời nhắc bị trễ do hệ điều hành giới hạn tác vụ nền, cần điều chỉnh giả định thiết kế và cách kiểm thử ra sao?
5. Nếu muốn đưa sản phẩm lên cả hai kho ứng dụng, nhóm còn thiếu những thiết bị, bản build, chữ ký, ca kiểm thử và quy trình phân phối nào?

**Sản phẩm nộp cuối:** mã nguồn ứng dụng, hướng dẫn chạy ngắn, bản build nhận diện được, bảng ca kiểm thử ảo/thật, tập bằng chứng có chú thích và danh sách lỗi còn tồn tại. Lộ trình chỉ thật sự hoàn tất khi người khác có thể cài bản build, thực hiện lại những ca quan trọng và hiểu rõ phạm vi mà nhóm đã kiểm chứng.
