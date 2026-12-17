# Kết nối thiết bị thật, bật chế độ phát triển và kiểm tra debug

> **Chương:** Môi trường phát triển  
> **Phạm vi:** Phát triển ứng dụng Android và iOS, sử dụng SDK gốc hoặc framework đa nền tảng; kết nối, chạy thử và chẩn đoán lỗi trên điện thoại thật trước khi kiểm thử và phát hành.

Emulator và simulator rất hữu ích để viết giao diện, chạy kiểm thử tự động và tái hiện lỗi. Tuy nhiên, một ứng dụng chạy tốt trên thiết bị mô phỏng vẫn có thể gặp vấn đề khi sử dụng camera, cảm biến, Bluetooth, thông báo, bộ nhớ, quyền truy cập, mạng di động hoặc các cơ chế hạn chế tác vụ nền của điện thoại thật. Vì vậy, **kết nối và debug trên thiết bị thật** là một kỹ năng nền tảng của người phát triển ứng dụng di động.

Bài này hướng dẫn quy trình từ chuẩn bị môi trường, bật chế độ phát triển, kết nối thiết bị Android/iPhone, triển khai ứng dụng debug, đọc thông tin chẩn đoán cho đến xác minh các hành vi đặc thù Android/iOS. Các tên menu có thể khác theo phiên bản hệ điều hành và hãng thiết bị; hãy ưu tiên tài liệu chính thức và cấu hình hiện có của dự án khi thao tác.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuẩn bị công cụ và cáp/kết nối phù hợp cho thiết bị Android và iPhone; phân biệt debugging, build, ký ứng dụng và phân phối.
2. Bật **Developer options** và **USB debugging** trên Android; bật **Developer Mode** và thiết lập tin cậy với máy Mac/Xcode trên iPhone.
3. Dùng Android Debug Bridge (**ADB**) hoặc giao diện công cụ phát triển để kiểm tra thiết bị đã được nhận và triển khai ứng dụng.
4. Thực hiện vòng lặp đặt breakpoint, xem log, kiểm tra crash và xác định lỗi phát sinh theo thiết bị, quyền hoặc vòng đời ứng dụng.
5. Lập ma trận kiểm thử tối thiểu trên thiết bị thật cho camera, quyền truy cập, ngoại tuyến, tác vụ nền và trạng thái sau khởi động lại.
6. Chẩn đoán các lỗi kết nối phổ biến mà không làm mất dữ liệu thiết bị hoặc bỏ qua các biện pháp an toàn.

## 1. Vì sao cần thiết bị thật?

Thiết bị thật mang các đặc điểm mà môi trường mô phỏng không thể tái hiện đầy đủ: phần cứng camera thực, chất lượng sóng, giới hạn pin và nhiệt, quyền truy cập do người dùng cấp, nhà sản xuất Android tùy chỉnh hệ thống, cơ chế bàn phím và sinh trắc học, cũng như những tình huống hệ điều hành thu hồi tài nguyên.

| Nội dung | Emulator/simulator thường giúp gì? | Thiết bị thật bổ sung gì? |
| --- | --- | --- |
| **UI và điều hướng** | Kiểm tra nhanh nhiều kích thước, trạng thái và phiên bản OS giả lập. | Cảm giác chạm, cử chỉ, độ sáng, màn hình nhỏ, bàn phím, vùng an toàn thực. |
| **Camera, micro, cảm biến** | Cho phép mô phỏng một phần thiết bị hoặc nguồn dữ liệu giả. | Chất lượng phần cứng, quyền, xoay ảnh, độ trễ và các hạn chế thiết bị. |
| **Mạng/offline** | Dễ tạo kịch bản thay đổi mạng. | Chuyển Wi-Fi/dữ liệu di động, sóng yếu, captive portal, thay đổi địa chỉ mạng. |
| **Tác vụ nền/vòng đời** | Hữu ích để kiểm tra logic cơ bản. | Hạn chế pin, áp lực bộ nhớ, thông báo, chính sách thực tế của Android/iOS. |
| **Hiệu năng** | Phát hiện sớm lỗi và đo một số hành vi. | RAM, nhiệt, pin, GPU và tốc độ thực theo nhóm máy mục tiêu. |
| **Ký và cài đặt** | Chạy nhanh bản build phát triển. | Phát hiện lỗi provision, permission, certificate, entitlement và cấu hình phát hành thực. |

**Không nên chỉ dùng một điện thoại của người phát triển làm đại diện cho toàn bộ sản phẩm.** Nhóm cần xác định mức OS thấp nhất hỗ trợ, một hoặc nhiều thiết bị đang phổ biến trong nhóm người dùng, kích thước màn hình và các tính năng phần cứng bắt buộc. Với giải pháp đa nền tảng, vẫn cần thử **cả Android lẫn iOS**.

### 1.1. Các khái niệm thường bị nhầm

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Chế độ phát triển (Developer options/Developer Mode)** | Cấu hình ở hệ điều hành cho phép một số hành vi phát triển, chẩn đoán và chạy app phục vụ lập trình. |
| **USB debugging / ADB** | Cơ chế để máy phát triển giao tiếp với Android qua công cụ ADB, theo ủy quyền thiết bị. |
| **Trust This Computer** | iPhone xác nhận có tin cậy máy tính được kết nối hay không; không đồng nghĩa đã có ứng dụng được ký hợp lệ. |
| **Debug build** | Bản biên dịch phục vụ chẩn đoán, thường có debug symbols/công cụ quan sát và cấu hình khác bản release. |
| **Run/Install trên thiết bị** | Cài và khởi chạy gói ứng dụng tương thích, có ký/phê duyệt phù hợp nền tảng. |
| **Debugger attach** | Công cụ phát triển kết nối tới tiến trình để xem biến, stack trace và dừng tại breakpoint. |
| **Release/TestFlight/Internal testing** | Kênh phân phối các bản build được chuẩn bị cho kiểm thử/phát hành; có chính sách ký và debug khác nhau. |

**Chế độ phát triển không phải jailbreak hay root.** Bật tùy chọn dành cho nhà phát triển không tự cho phép bỏ qua sandbox, quyền riêng tư hoặc chính sách hệ điều hành.

## 2. Chuẩn bị môi trường và thiết bị

Trước khi thử kết nối, kiểm tra bốn nhóm điều kiện: **máy phát triển**, **SDK/công cụ**, **thiết bị**, và **cách cấp quyền kết nối**.

| Hạng mục | Android | iOS |
| --- | --- | --- |
| **Máy phát triển** | Android Studio và Android SDK chạy trên hệ điều hành được Android Studio hỗ trợ. | **Mac với Xcode** là môi trường chuẩn để build, ký và debug app iOS native trên iPhone. |
| **Công cụ** | Android SDK Platform-Tools chứa ADB; Gradle/JDK và Android SDK theo dự án. | Xcode, command line tools và iOS Device Support theo phiên bản Xcode/OS. |
| **Cáp/kết nối** | Cáp USB **có truyền dữ liệu**, cổng ổn định; tùy thiết bị có thể debug qua Wi-Fi. | Cáp Lightning/USB-C có dữ liệu; sau khi ghép đôi có thể dùng kết nối mạng nếu Xcode và thiết bị hỗ trợ. |
| **Thiết bị** | Có thể mở khóa, bật Developer options và xác nhận khóa RSA cho máy phát triển. | Có thể mở khóa, chấp nhận Trust và bật Developer Mode khi hệ thống yêu cầu. |
| **Ứng dụng** | Gói Android phù hợp ABI/SDK, có package ID và cấu hình debug. | Bundle identifier, Team, Signing & Capabilities và provisioning phù hợp thiết bị. |

Không buộc phải có cùng hệ điều hành máy chủ để viết **mọi** phần ứng dụng đa nền tảng: ví dụ, nhóm có thể phát triển phần Dart/JavaScript trên nhiều hệ điều hành. Tuy nhiên, **để build, ký và debug iOS trên iPhone theo quy trình Xcode, cần macOS/Xcode hoặc hạ tầng Mac phù hợp**. Một máy Windows có thể giao tiếp với iPhone ở những tác vụ khác, nhưng không thay thế được Xcode để chạy chuỗi build native iOS tiêu chuẩn.

### 2.1. Kiểm tra trước khi kết nối

1. Dùng thiết bị thử hoặc tài khoản thử khi có thể; tránh vô tình xóa hoặc ghi đè dữ liệu cá nhân.
2. Kiểm tra pin, dung lượng trống và phiên bản Android/iOS; ghi lại thông tin này trong báo cáo lỗi.
3. Cập nhật hoặc chọn phiên bản Android Studio/Xcode tương thích với SDK và OS mục tiêu. Không nâng toolchain ngay trước ngày phát hành nếu chưa kiểm thử.
4. Kiểm tra cáp truyền dữ liệu, cổng USB, hub và tình trạng màn hình đã mở khóa.
5. Không tắt các biện pháp bảo vệ hệ điều hành trên thiết bị cá nhân chỉ để cài app; giải quyết vấn đề bằng ký đúng, Trust và cấu hình debug phù hợp.

## 3. Android: bật Developer options và USB debugging

Trên hầu hết thiết bị Android, tùy chọn dành cho nhà phát triển được ẩn cho đến khi người dùng bật. Tên đường dẫn thay đổi theo nhà sản xuất và phiên bản.

### 3.1. Bật Developer options

1. Mở **Settings (Cài đặt)**.
2. Tìm **About phone (Giới thiệu điện thoại)**, đôi khi cần vào **Software information (Thông tin phần mềm)**.
3. Tìm **Build number (Số bản dựng)**.
4. Chạm liên tiếp khoảng **7 lần** vào mục đó; có thể cần mã PIN/mật khẩu mở khóa. Thiết bị sẽ thông báo khi chế độ nhà phát triển được bật.
5. Quay lại Settings, tìm **Developer options (Tùy chọn nhà phát triển)**; vị trí có thể trong **System (Hệ thống)** hoặc mục khác của hãng.

Một số hãng đổi tên hoặc vị trí Build number; sử dụng chức năng tìm kiếm trong Settings và hướng dẫn của nhà sản xuất nếu không thấy. **Không cần root** để bật Developer options.

### 3.2. Bật USB debugging

1. Trong **Developer options**, bật **USB debugging (Gỡ lỗi USB)**.
2. Kết nối điện thoại với máy phát triển bằng cáp **truyền dữ liệu**.
3. Mở khóa màn hình. Khi thiết bị hiển thị thông báo **Allow USB debugging?** kèm dấu vân tay khóa RSA của máy tính, kiểm tra rằng đó là máy phát triển bạn đang sử dụng rồi chọn **Allow**.
4. Nếu có tùy chọn “Always allow from this computer”, chỉ sử dụng cho **máy phát triển đáng tin cậy**, tránh máy dùng chung hoặc máy lạ.
5. Nếu thiết bị hiện thông báo chọn mục đích USB, thử chế độ truyền dữ liệu/tệp khi phù hợp. Một số thiết bị hỗ trợ ADB khi ở chế độ sạc; điều này tùy hãng và cấu hình.

Thông báo cấp quyền ADB và yêu cầu truy cập tệp qua USB là **hai loại ủy quyền khác nhau**. Việc điện thoại hiển thị trong ứng dụng quản lý tệp không chứng minh rằng ADB đã được cấp quyền. Ngược lại, ADB có thể hoạt động dù giao diện truyền tệp chưa được bật.

### 3.3. Xác minh bằng Android Debug Bridge

ADB nằm trong **Android SDK Platform-Tools**. Chạy trong terminal tích hợp Android Studio hoặc terminal mà lệnh adb đã có trong PATH:

~~~bash
adb version
adb devices -l
~~~

Ví dụ đầu ra minh họa:

~~~text
List of devices attached
R58M123EXAMPLE  device product:... model:... transport_id:...
~~~

Trong đó, **device** cho biết kết nối đã sẵn sàng cho các lệnh ADB cơ bản. Các trạng thái khác cần được giải thích theo ngữ cảnh:

| Trạng thái/hiện tượng | Diễn giải thường gặp | Bước xử lý |
| --- | --- | --- |
| **device** | Máy đã nhận thiết bị và thiết bị cho phép ADB. | Mở Android Studio, chọn đúng máy để chạy app. |
| **unauthorized** | Thiết bị chưa xác nhận khóa RSA của máy phát triển. | Mở khóa và xác nhận hộp thoại; kiểm tra đúng máy. |
| **offline** | Có nhận kết nối nhưng phiên ADB chưa sẵn sàng. | Kiểm tra cáp, mở khóa, ngắt/kết nối lại hoặc khởi động lại ADB server. |
| **Không hiện thiết bị** | USB, driver, công cụ, cổng hoặc chính sách thiết bị có vấn đề. | Thử cáp dữ liệu/cổng khác; kiểm tra USB debugging, driver OEM trên Windows. |
| **Nhiều thiết bị cùng kết nối** | Lệnh ADB chưa biết phải thao tác trên máy nào. | Chỉ rõ serial của thiết bị bằng **-s**. |

Khi có nhiều máy, thực hiện lệnh theo serial:

~~~bash
adb devices -l
adb -s SERIAL shell getprop ro.build.version.release
adb -s SERIAL shell getprop ro.build.version.sdk
~~~

Thay **SERIAL** bằng serial thấy ở kết quả **adb devices -l**; không nhập nguyên chữ SERIAL. Hai lệnh **getprop** giúp ghi nhận phiên bản Android và API level của thiết bị. Serial là định danh liên kết thiết bị; khi chia sẻ log công khai nên che hoặc thay bằng mã giả.

Nếu công cụ không nhận thiết bị, có thể thử khởi động lại tiến trình ADB trên **máy phát triển**:

~~~bash
adb kill-server
adb start-server
adb devices -l
~~~

Lệnh này khởi động lại dịch vụ ADB, **không xóa dữ liệu thiết bị**. Tuy nhiên, nó có thể ngắt phiên debug đang hoạt động và không khắc phục được cáp hỏng, thiết bị chưa cấp quyền hoặc driver thiếu.

### 3.4. Debug Android qua Wi-Fi

Trên **Android 11 trở lên**, thiết bị có thể hỗ trợ **Wireless debugging** và ghép đôi qua mạng khi công cụ tương thích. Quy trình thường dùng:

1. Cho máy phát triển và thiết bị vào cùng mạng Wi-Fi cho phép hai máy nhìn thấy nhau.
2. Trong **Developer options**, bật **Wireless debugging**.
3. Trong Android Studio, chọn chức năng **Pair Devices Using Wi-Fi** (tên menu có thể thay đổi) rồi ghép đôi bằng mã hoặc QR khi được hỗ trợ.
4. Xác minh điện thoại đã hiện trong danh sách thiết bị của Android Studio hoặc **adb devices**.
5. Tắt Wireless debugging khi không cần.

Trong môi trường chỉ dùng ADB, giao diện Wireless debugging của điện thoại có thể hiển thị IP và cổng ghép đôi. Lệnh chung:

~~~bash
adb pair DEVICE_IP:PAIRING_PORT
~~~

ADB sẽ yêu cầu mã ghép đôi hiển thị trên **đúng thiết bị đó**. Cổng dùng để **pair** có thể **khác** cổng dùng để **connect**. Sau khi ghép đôi, nếu thiết bị chưa tự hiện qua cơ chế khám phá mạng, tham khảo màn hình Wireless debugging và tài liệu Platform-Tools để kết nối đúng **IP:PORT** của phiên ADB. Không dùng ngẫu nhiên một cổng trong ví dụ làm địa chỉ thật.

Mạng khách, mạng công ty có **client isolation**, VPN hoặc firewall có thể ngăn phát hiện/ghép đôi. Wi-Fi debugging cũng dễ bị ngắt khi đổi mạng hoặc thiết bị ngủ; với bước chẩn đoán ban đầu, USB thường đơn giản và ổn định hơn.

### 3.5. Chạy ứng dụng và kiểm tra log

Trong **Android Studio**, mở dự án Android, chờ đồng bộ Gradle, chọn **run configuration** và đúng thiết bị đã kết nối, rồi dùng **Run** hoặc **Debug**. Run dùng để khởi chạy app; Debug cho phép đặt breakpoint và xem biến, luồng, call stack theo cấu hình build.

Nếu cần lọc thông tin qua terminal:

~~~bash
adb -s SERIAL logcat -v time
~~~

Logcat có thể xuất rất nhiều dòng từ hệ điều hành và ứng dụng khác. Hãy lọc trong **Logcat của Android Studio** theo package/process, mức log hoặc thẻ (tag) của ứng dụng. Nếu sử dụng bộ lọc CLI, cần xác định đúng tên tag và cách cú pháp được shell hiện tại xử lý. Khi gửi log, loại bỏ **token, dữ liệu khách hàng, vị trí, nội dung biểu mẫu** và các định danh không cần thiết.

Một debug session hữu ích thường gồm:

1. Đặt breakpoint ở **đầu vào sự kiện** (ví dụ người dùng nhấn “Lưu”).
2. Kiểm tra biến đầu vào, quyền và trạng thái lifecycle.
3. Theo luồng từ UI → ViewModel/controller → repository → database/API.
4. Kiểm tra lỗi hoặc response, đặc biệt khi ứng dụng có nhiều tác vụ bất đồng bộ.
5. Tiếp tục thực thi, quan sát trạng thái UI; ghi lại bước tái hiện và bằng chứng.

**Không coi “không xuất hiện exception trong Logcat” là bằng chứng tính năng đã đúng.** Một số lỗi là logic sai hoặc trạng thái UI không phản ánh dữ liệu, nên cần kết hợp log với kiểm tra kết quả nghiệp vụ.

## 4. iPhone: Trust, Developer Mode và Xcode

Quy trình chạy và debug ứng dụng iOS trên iPhone sử dụng **macOS và Xcode**. Khác với Android/ADB, thiết bị iPhone cần thêm các điều kiện về **tin cậy máy tính, chế độ phát triển và ký ứng dụng**. Đặt đúng các lớp này giúp chẩn đoán khi iPhone được nhận nhưng ứng dụng vẫn không thể chạy.

### 4.1. Kết nối và xác nhận tin cậy

1. Trên Mac, mở **Xcode** đã cài đặt các thành phần cần thiết cho phiên bản iOS đang dùng.
2. Dùng cáp dữ liệu tương thích kết nối iPhone với Mac; **mở khóa iPhone**.
3. Nếu iPhone hỏi **Trust This Computer? (Tin cậy máy tính này?)**, chỉ chọn Trust khi chắc chắn đó là máy bạn đang dùng để phát triển; nhập mật mã mở khóa nếu hệ thống yêu cầu.
4. Mở **Window → Devices and Simulators** trong Xcode, chọn tab **Devices** và tìm iPhone.
5. Nếu hệ thống yêu cầu chờ quá trình chuẩn bị/ghép đôi, giữ điện thoại mở khóa và quan sát thông báo của Xcode. Không nên liên tục rút cáp khi thiết bị đang được chuẩn bị.

Thiết bị hiện trong Finder/ứng dụng ảnh nhưng **không hiện ở Xcode** có thể liên quan đến phiên bản Xcode, hỗ trợ phiên bản iOS, việc ghép đôi hoặc cáp. Máy Mac hỗ trợ truy cập ảnh không đồng nghĩa chuỗi công cụ phát triển đã tương thích với iPhone.

### 4.2. Bật Developer Mode trên iPhone

Trên các phiên bản iOS hiện đại có **Developer Mode** (được đưa vào từ iOS 16), chế độ này thường cần được bật để chạy ứng dụng ký phục vụ phát triển hoặc sử dụng những chức năng debug tương ứng:

1. Vào **Settings → Privacy & Security → Developer Mode** trên iPhone.
2. Bật **Developer Mode**, chấp nhận yêu cầu khởi động lại khi xuất hiện.
3. Sau khi máy khởi động lại, mở khóa và **xác nhận Turn On** nếu hệ thống hiển thị yêu cầu.
4. Quay lại Xcode để tiếp tục chạy ứng dụng.

Nếu mục Developer Mode chưa xuất hiện, hãy kết nối iPhone với Xcode/thiết lập phát triển hoặc thử bắt đầu quy trình cài bản debug theo hướng dẫn của Xcode; vị trí và điều kiện hiển thị thay đổi theo phiên bản iOS. **Không cố tìm một tùy chọn tên khác rồi bật tất cả cài đặt bảo mật**; kiểm tra tài liệu đúng phiên bản thiết bị. Việc bật Developer Mode không tự đăng ký một thiết bị vào Apple Developer Program và không xử lý mọi lỗi signing.

### 4.3. Thiết lập ký ứng dụng để chạy trên iPhone

Trong Xcode, mở target của ứng dụng, tới **Signing & Capabilities** và kiểm tra:

| Thiết lập | Vai trò | Hiện tượng lỗi nếu sai |
| --- | --- | --- |
| **Bundle Identifier** | Định danh ứng dụng, cần phù hợp quy tắc và hồ sơ ký. | App ID không khớp, trùng định danh hoặc provisioning không phù hợp. |
| **Team** | Tài khoản/nhóm phát triển dùng ký app. | “Signing requires a development team”, chưa có team được chọn. |
| **Automatically manage signing** | Xcode tạo/quản lý tài nguyên ký phù hợp trong điều kiện tài khoản cho phép. | Nếu tắt hoặc cấu hình thiếu, có thể thiếu profile/certificate. |
| **Certificate/provisioning** | Cho phép thiết bị chấp nhận ứng dụng đã ký theo loại build. | Cài đặt thất bại hoặc build không được phép chạy trên iPhone. |
| **Capabilities/Entitlements** | Khai báo quyền hệ thống cần entitlement như push, keychain group hoặc tính năng khác. | Provisioning không phù hợp capability hoặc tính năng chạy sai. |

Để chạy thử cơ bản, Xcode có thể hỗ trợ **Personal Team** khi đăng nhập Apple Account phù hợp; một số capability và hình thức phân phối đòi hỏi chương trình/điều kiện tài khoản cụ thể. Khi phát hành qua App Store hoặc TestFlight, quy trình ký và vai trò tài khoản có thêm yêu cầu. Tránh đồng nhất “debug được trên một iPhone” với “đã đủ điều kiện phát hành công khai”.

### 4.4. Chạy ứng dụng và đọc console

1. Chọn đúng **scheme/target** và chọn iPhone trong danh sách **run destinations** của Xcode.
2. Kiểm tra build configuration; thông thường bản **Debug** phục vụ chạy và đặt breakpoint.
3. Chọn **Run**. Xcode sẽ build, ký, cài và khởi chạy ứng dụng tùy dự án.
4. Nếu có lỗi, phân biệt **build error**, **signing error**, **installation error**, **launch error** và **runtime error** trước khi sửa.
5. Mở **Debug area/console** trong Xcode để xem log và lỗi runtime. Khi cần xem crash/diagnostic, dùng chức năng xem nhật ký thiết bị trong **Devices and Simulators** hoặc công cụ chẩn đoán được Apple hỗ trợ.

Ở breakpoint, có thể kiểm tra **call stack**, biến, trạng thái luồng và vị trí lỗi. Với Swift concurrency, các callback bất đồng bộ có thể hoàn tất theo thứ tự khác dự đoán; cần đối chiếu dấu thời gian, ID yêu cầu và trạng thái dữ liệu thay vì chỉ nhìn một biến tại thời điểm dừng.

**Lưu ý:** thông tin riêng tư có thể được hệ thống che trong log. Không nên chuyển sang ghi đầy đủ token, mật khẩu hoặc dữ liệu cá nhân chỉ để tiện chẩn đoán. Khi báo lỗi, giữ stack trace, mã lỗi, phiên bản OS/Xcode và các bước tái hiện; bỏ thông tin nhạy cảm không cần thiết.

### 4.5. Debug không dây trên iPhone

Sau khi đã ghép đôi và được Xcode nhận bằng USB, một số phiên bản Xcode/iOS hỗ trợ kết nối qua mạng. Quy trình thông thường là chọn iPhone trong **Devices and Simulators**, bật hoặc sử dụng chức năng **Connect via network** khi được cung cấp, đảm bảo Mac và iPhone có kết nối mạng phù hợp, rồi chọn iPhone làm đích chạy. Khi chuyển mạng, iPhone bị khóa hoặc chức năng không được hỗ trợ, kết nối có thể mất.

Trong lúc điều tra **lỗi mạng hoặc trạng thái offline**, kết nối debug qua Wi-Fi có thể bị ngắt đúng lúc bạn tắt Wi-Fi. Khi cần thử mất mạng, ưu tiên **cáp USB và các thao tác chẩn đoán không phụ thuộc kết nối cần bị cắt**. Với hành vi chạy nền thực tế, đôi khi phải chạy app rồi **ngắt debugger** để tránh ảnh hưởng do phiên debug còn gắn với tiến trình.

## 5. Dùng thiết bị thật với Flutter, React Native và giải pháp khác

Framework đa nền tảng chia sẻ được nhiều mã, nhưng quá trình nhận thiết bị và ký ứng dụng vẫn dựa vào **Android SDK hoặc Xcode/iOS SDK**. Một CLI của framework không tự thay thế yêu cầu USB debugging, Developer Mode hoặc provisioning.

| Công nghệ | Android thực | iPhone thực |
| --- | --- | --- |
| **Kotlin/Java native** | Android Studio + Android SDK/ADB; chọn thiết bị và build variant. | Không áp dụng cho app iOS native; dự án iOS dùng toolchain tương ứng. |
| **Swift/SwiftUI/UIKit native** | Không áp dụng trực tiếp cho app Android native. | Mac + Xcode + iPhone + signing/Developer Mode. |
| **Flutter** | Flutter tool dựa vào Android SDK/ADB và cấu hình Gradle của project. | Flutter tool dựa vào Xcode, signing, Pods/Swift Package dependencies theo dự án. |
| **React Native** | CLI/Android Studio và native Android project; có thể cần Metro cho phiên phát triển. | Xcode và native iOS project, signing và Metro phù hợp phiên debug. |
| **Kotlin Multiplatform** | Phần Android qua công cụ Android; mã chia sẻ không xóa yêu cầu SDK. | Phần iOS vẫn build/chạy theo Xcode và cấu hình native/interop. |
| **Capacitor/hybrid** | Web code ở trong native shell Android; kiểm tra ADB, bridge plugin và WebView. | Web code ở trong native shell iOS; kiểm tra WKWebView, signing, permissions và Xcode. |

### 5.1. Ví dụ kiểm tra thiết bị Flutter

Sau khi cài Flutter và cấu hình Android SDK/Xcode theo hệ điều hành máy phát triển, có thể kiểm tra:

~~~bash
flutter doctor
flutter devices
flutter run -d DEVICE_ID
~~~

Thay **DEVICE_ID** bằng ID thực trả về từ **flutter devices**. Lệnh **flutter doctor** giúp tìm vấn đề về công cụ; báo cáo “không có lỗi” cũng chưa chứng minh camera, quyền hoặc đồng bộ của ứng dụng hoạt động đúng. **Hot reload** hữu ích để sửa giao diện nhanh, nhưng một số thay đổi native/plugin hoặc trạng thái khởi tạo yêu cầu hot restart hoặc build lại.

### 5.2. React Native và thiết bị thật

Với React Native, kiểm tra Android bằng **adb devices -l** hoặc iPhone bằng **Xcode Devices and Simulators** trước khi thử lệnh chạy dự án. Một số cấu hình cần ứng dụng truy cập **Metro dev server** đang chạy trên máy phát triển. Nếu gói đã cài nhưng không tải được JavaScript, hãy kiểm tra vấn đề kết nối Metro, địa chỉ máy phát triển và cổng, không vội kết luận native build bị lỗi.

Khi dùng **Expo**, phải phân biệt kiểu môi trường: ứng dụng mẫu, **development build** và bản phát hành có các điều kiện hỗ trợ native module khác nhau. Plugin cần mã native không mặc nhiên hoạt động trong mọi môi trường thử. Kiểm tra đúng luồng build được dự án sử dụng.

### 5.3. Không nhầm localhost trên máy phát triển và trên điện thoại

Đây là lỗi rất thường gặp khi debug API:

- **localhost/127.0.0.1 trên điện thoại** thường chỉ **chính điện thoại**.
- **localhost trên máy phát triển** chỉ máy đang chạy backend/Metro.
- **Android Emulator** có một số địa chỉ đặc biệt để truy cập host tùy cấu hình; **không mặc định dùng nguyên địa chỉ đó trên điện thoại thật**.
- Khi dùng thiết bị thật chung Wi-Fi, có thể cần dùng **địa chỉ LAN của máy phát triển**, mở đúng cổng/tường lửa và cấu hình HTTPS/chứng chỉ phù hợp.

Đối với **Android kết nối ADB**, có thể chuyển tiếp cổng từ thiết bị đến máy phát triển bằng **adb reverse**, chẳng hạn backend đang chạy trên cổng 3000 của máy:

~~~bash
adb -s SERIAL reverse tcp:3000 tcp:3000
~~~

Đây là **ví dụ**; chỉ sử dụng nếu backend thực sự chạy trên cổng 3000 và cấu hình hỗ trợ. Sau khi thiết lập, ứng dụng trên Android có thể truy cập cổng được ánh xạ qua loopback tùy cấu hình. Lệnh này **không phải công cụ tương đương trên iPhone**. Với iPhone, thường dùng địa chỉ mạng mà iPhone có thể truy cập hoặc một môi trường backend thử nghiệm phù hợp.

Tránh vô hiệu hóa HTTPS, kiểm tra chứng chỉ hoặc các cơ chế bảo vệ mạng một cách rộng rãi chỉ vì ứng dụng debug không kết nối được API. Nên xử lý đúng DNS, chứng chỉ phát triển và các thiết lập mạng chỉ dành cho môi trường thử.

## 6. Quy trình debug có thể tái hiện

Một phiên debug hiệu quả nên tìm nguyên nhân với bằng chứng, thay vì liên tục thay đổi SDK/cài lại ứng dụng mà không biết thay đổi nào tạo hiệu quả.

~~~mermaid
flowchart TD
    A["Ghi nhận lỗi: bước tái hiện, OS, thiết bị, build"] --> B{"Máy có nhận thiết bị?"}
    B -->|Không| C["Kiểm tra cáp, Trust/ADB, Developer Mode, driver và toolchain"]
    C --> B
    B -->|Có| D{"Build và cài ứng dụng được?"}
    D -->|Không| E["Phân biệt compile, signing, provisioning và installation"]
    E --> D
    D -->|Có| F{"Ứng dụng khởi chạy được?"}
    F -->|Không| G["Xem crash/launch log, cấu hình và quyền"]
    G --> F
    F -->|Có| H["Tái hiện đúng thao tác gây lỗi"]
    H --> I["Log + breakpoint + quan sát trạng thái UI/dữ liệu"]
    I --> J["Đưa ra giả thuyết và sửa một nguyên nhân"]
    J --> K["Chạy lại cùng kịch bản, rồi kiểm tra lỗi hồi quy"]
~~~

### 6.1. Phân lớp lỗi trước khi hành động

| Loại lỗi | Ví dụ | Nơi bắt đầu kiểm tra |
| --- | --- | --- |
| **Thiết bị chưa kết nối** | Android ở trạng thái unauthorized; iPhone chưa Trust. | USB/Wi-Fi, khóa màn hình, xác nhận trên thiết bị. |
| **Môi trường không phù hợp** | Xcode không hỗ trợ phiên bản iOS; Gradle SDK/JDK không đúng. | Toolchain, SDK và cấu hình dự án. |
| **Lỗi build/ký** | Thiếu provisioning profile; compile error của plugin. | Log build, signing, native dependencies. |
| **Lỗi cài đặt/khởi chạy** | App ID trùng, không có quyền chạy bản dev, crash lúc startup. | Log cài đặt/launch, manifest/entitlements và version support. |
| **Lỗi runtime** | Camera báo denied; null reference; API timeout; database error. | Stack trace, breakpoints, quyền, network/database. |
| **Lỗi UI/state** | Dữ liệu đã lưu nhưng không hiện; đồng bộ hiện “Thành công” sai. | Luồng sự kiện, state updates, kết quả repository và dữ liệu nguồn. |
| **Lỗi theo vòng đời/OS** | Ảnh mất sau app bị dừng; background upload bị hoãn. | Thử với thiết bị thật, log vòng đời, chính sách tác vụ nền và lưu cục bộ. |

### 6.2. Mẫu báo cáo lỗi nên ghi lại

~~~text
Mã lỗi: MOB-DEBUG-014
Thiết bị: Android thật / iPhone thật (model đã ẩn định danh cá nhân)
Phiên bản OS: ...
Phiên bản app: ...
Build: Debug/Release/Test distribution
Toolchain: Android Studio/SDK hoặc Xcode phiên bản ...
Kết nối debug: USB/Wi-Fi; debugger có attach hay không

Điều kiện bắt đầu:
- Đã đăng nhập bằng tài khoản thử.
- Có một biên bản chưa đồng bộ.
- Quyền camera: cho phép / từ chối.
- Kết nối mạng: Wi-Fi / dữ liệu di động / offline.

Cách tái hiện:
1. ...
2. ...
3. ...

Kết quả mong đợi: ...
Kết quả thực tế: ...
Tần suất: ... / ... lần thử
Log/stack trace: [đã lọc dữ liệu nhạy cảm]
Giả thuyết hiện tại: ...
Kết quả sau sửa và kiểm thử lại: ...
~~~

Với crash, cần lưu **stack trace** và xác định đúng phiên bản build/symbols để giải mã nếu cần. Với lỗi dữ liệu, nên ghi **ID thử nghiệm hoặc mã tương quan** không chứa dữ liệu khách hàng để theo dõi sự kiện từ màn hình tới API và database. Nếu không biết trạng thái ban đầu, một log dài thường khó tái hiện hơn nhiều so với vài bước cụ thể.

## 7. Ma trận kiểm thử quan trọng trên thiết bị thật

Để minh họa, giả sử ứng dụng **ghi biên bản kiểm tra thiết bị** cho kỹ thuật viên trên Android và iOS. Người dùng cần chụp ảnh, nhập dữ liệu khi mất mạng, lưu cục bộ, sau đó đồng bộ khi kết nối lại. Đây là tình huống thực hành giả định; số lượng ảnh, thiết bị và thời gian trong kiểm thử có thể điều chỉnh theo dự án.

| Kịch bản | Thao tác trên thiết bị thật | Kết quả mong đợi |
| --- | --- | --- |
| **Quyền camera** | Thử cấp quyền, từ chối, rồi thay đổi quyền trong Settings. | Không crash; giải thích rõ; hoạt động đúng khi quyền được cấp hoặc bị thu hồi. |
| **Ảnh bền vững** | Chụp ảnh thử, lưu biên bản, đóng/mở app; thử sau khi hệ thống giải phóng tiến trình nếu có thể. | Ảnh đã được lưu tại nơi phù hợp vẫn truy cập được, không phụ thuộc URI cache tạm. |
| **Mất mạng trước khi lưu** | Tắt Wi-Fi/dữ liệu di động theo kịch bản, nhập và lưu. | Có thể lưu cục bộ; UI hiển thị **Đã lưu trên thiết bị / Chờ đồng bộ** đúng thời điểm. |
| **Mạng đứt khi đang gửi** | Ngắt kết nối giữa một lần upload, sau đó kết nối lại. | Không mất dữ liệu; hàng đợi có thể thử lại; máy chủ không tạo biên bản trùng. |
| **Chuyển app sang nền** | Đang nhập biểu mẫu rồi chuyển app, khóa màn hình, quay lại. | Trạng thái được giữ/khôi phục theo đặc tả; quyền và tài nguyên không bị dùng sai. |
| **Ứng dụng bị kết thúc** | Thử trường hợp người dùng đóng, hệ thống kết thúc khi có thể, rồi mở lại. | Dữ liệu **đã cam kết lưu** được khôi phục; tác vụ chưa hoàn tất không báo thành công giả. |
| **Thiết bị ít RAM / pin hạn chế** | Chạy luồng tạo ảnh và tải dữ liệu trên thiết bị mục tiêu, quan sát gián đoạn. | Không gây treo kéo dài; bộ nhớ/pin trong mức chấp nhận do nhóm đặt ra. |
| **Thông báo và tác vụ nền** | Thử khi app đang mở, chạy nền và sau một khoảng thời gian phù hợp. | Hành vi khớp khả năng API và chính sách Android/iOS, có cơ chế xử lý lại khi bị hoãn. |
| **Trợ năng** | Tăng cỡ chữ, bật TalkBack/VoiceOver khi áp dụng, điều hướng các nút chính. | Nhãn dễ hiểu, phần tử không bị che, thứ tự điều hướng hợp lý. |
| **Bản phát hành thử** | Cài build qua kênh kiểm thử phù hợp thay vì luôn attach debugger. | Không phụ thuộc server phát triển, debug flag hoặc hành vi khi debugger gắn vào. |

### 7.1. Tránh các phép thử sai ngữ cảnh

**Không đánh đồng việc tắt Wi-Fi với “hoàn toàn offline”.** Thiết bị có thể tự chuyển sang dữ liệu di động. Kiểm tra trạng thái mạng thật và phân biệt offline, DNS lỗi, backend không trả lời, mạng rất chậm.

**Không đánh đồng Force stop và hệ điều hành tự kết thúc tiến trình.** Trên một số môi trường, hành động người dùng buộc dừng app thay đổi điều kiện lập lịch và nhận tín hiệu nền. Hãy ghi rõ **cách** tiến trình bị dừng, không kết luận “mọi dạng kill đều xử lý giống nhau”.

**Không dùng breakpoint để đo thời gian phản hồi.** Khi debugger dừng tiến trình, tác vụ mạng/timer và giới hạn hệ thống có thể thay đổi. Đánh giá hiệu năng cần build và phép đo phù hợp, thường không attach debugger hoặc dùng profiler có kiểm soát.

**Không coi hàng đợi trong RAM là lưu ngoại tuyến.** Muốn kiểm tra khôi phục, phải xác minh dữ liệu đã ghi database/tệp cục bộ và vẫn đọc được sau khi tiến trình được khởi tạo lại.

### 7.2. Đánh giá tác vụ nền đúng giới hạn nền tảng

Android và iOS đều quản lý tiến trình theo tình trạng tài nguyên, quyền và chính sách pin. Việc cài và debug được app **không** đồng nghĩa một tác vụ nền có thể chạy vô hạn:

- **Android:** chọn cơ chế lập lịch phù hợp, chẳng hạn **WorkManager** cho công việc bền vững, có thể hoãn; các tác vụ yêu cầu foreground service phải tuân thủ loại service, quyền và giới hạn theo OS mục tiêu.
- **iOS:** các cơ chế nền như **BackgroundTasks** do hệ thống điều phối và có điều kiện thực thi; không bảo đảm chạy theo lịch tuyệt đối hoặc khi mọi trạng thái app đều bị chặn.
- **Đa nền tảng:** plugin Flutter, React Native hoặc hybrid vẫn phụ thuộc chính sách API native. Khi framework khởi động lại, JS/Dart runtime hoặc bridge có thể chưa sẵn sàng để xử lý một số sự kiện.
- **Kiểm thử:** lưu thông tin thời điểm được hệ thống cho chạy, thời gian hoàn tất, trạng thái kết nối và hành vi khôi phục; không tự quy lỗi cho plugin khi OS chưa cấp thời gian thực thi.

Nếu yêu cầu sản phẩm là **“biên bản sẽ được gửi khi có kết nối và hệ thống có cơ hội thực thi”**, thiết kế hàng đợi và retry giúp đáp ứng tốt hơn một vòng lặp timer trong UI. Nếu yêu cầu là **“phải gửi chính xác lúc 02:00 dù app đã bị đóng”**, trước hết phải đánh giá tính khả thi ở mức hệ điều hành và điều chỉnh cam kết hoặc kiến trúc nếu cần.

## 8. Xử lý sự cố kết nối theo triệu chứng

Việc chạy qua từng lớp kiểm tra giúp tránh thao tác ngẫu nhiên. Sau mỗi bước sửa, hãy thử lại **một lệnh kiểm chứng cụ thể** để biết tình trạng đã thay đổi hay chưa.

### 8.1. Các sự cố thường gặp trên Android

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và khắc phục |
| --- | --- | --- |
| **adb: command not found** hoặc lệnh không được nhận diện | Chưa cài Platform-Tools, PATH chưa có adb hoặc đang dùng terminal khác. | Kiểm tra SDK Manager trong Android Studio, đường dẫn Platform-Tools và thử gọi đúng công cụ đã cài. |
| **adb devices** trả danh sách trống | Cáp chỉ sạc, cổng USB, USB debugging chưa bật, driver hoặc cài đặt thiết bị. | Mở khóa màn hình, đổi cáp/cổng, bật USB debugging, kiểm tra driver OEM trên Windows. |
| **unauthorized** | Chưa chấp nhận khóa RSA hoặc hộp thoại bị ẩn khi thiết bị khóa. | Mở khóa thiết bị, ngắt/kết nối cáp, kiểm tra prompt; chỉ xác nhận máy phát triển tin cậy. |
| **offline** | Phiên giao tiếp ADB không sẵn sàng hoặc kết nối chập chờn. | Kiểm tra cáp, thử **adb kill-server** rồi **adb start-server**, xác nhận lại trên điện thoại nếu có prompt. |
| **more than one device/emulator** | Nhiều đích ADB cùng kết nối. | Dùng **adb -s SERIAL ...** hoặc chọn đúng thiết bị trong Android Studio. |
| **Không pair được wireless debugging** | Sai cổng pair, hai máy không nhìn thấy nhau, firewall/mạng khách. | Xem lại màn hình pair, mã và cổng; thử USB để phân biệt lỗi mạng với lỗi máy. |
| **Build thành công nhưng app không mở** | App crash, cấu hình activity hoặc permission, thiếu thư viện native/ABI. | Xem Logcat tại thời điểm launch và build variant, đối chiếu stack trace. |
| **Ứng dụng không gọi được API localhost** | Localhost của điện thoại khác localhost máy phát triển. | Dùng địa chỉ LAN phù hợp, **adb reverse** khi có ADB, xem cổng và TLS. |
| **Chạy được bản debug nhưng bản release lỗi** | R8/minification, cấu hình mạng, keys, plugin native hoặc build type khác. | Kiểm tra bản build release theo kênh thử nghiệm, log crash và cấu hình thực tế. |

**Không tùy tiện chọn “Revoke USB debugging authorizations” như bước đầu tiên.** Hành động này xóa các xác nhận ADB trước đó, có thể làm ngắt các máy phát triển khác đang được phép kết nối. Chỉ dùng khi cần thiết và hiểu hậu quả, sau đó xác nhận lại các máy phù hợp.

### 8.2. Các sự cố thường gặp trên iPhone

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và khắc phục |
| --- | --- | --- |
| **Xcode không thấy iPhone** | Cáp, iPhone còn khóa, Trust chưa được chấp nhận, toolchain không tương thích hoặc vấn đề ghép đôi. | Dùng cáp dữ liệu khác, mở khóa, kiểm tra Trust và **Devices and Simulators**. |
| **Developer Mode không xuất hiện** | Chưa bắt đầu luồng phát triển trên thiết bị hoặc đường dẫn menu khác theo phiên bản. | Kết nối với Xcode và bắt đầu quy trình chạy app; đối chiếu hướng dẫn Apple theo iOS hiện tại. |
| **Ứng dụng yêu cầu Developer Mode** | Developer Mode chưa bật/xác nhận sau khởi động lại. | Vào **Privacy & Security → Developer Mode**, hoàn tất các bước trên thiết bị. |
| **Signing requires a development team** | Chưa chọn Team hoặc chưa đăng nhập tài khoản phù hợp trong Xcode. | Chọn Team, kiểm tra Signing & Capabilities và Bundle Identifier. |
| **No matching provisioning profile** | Profile không phù hợp Bundle ID, certificate, capability, thiết bị hoặc loại build. | Xem nguyên văn lỗi Xcode; kiểm tra automatic signing, Team và các capabilities. |
| **iOS version không được hỗ trợ** | Xcode quá cũ so với iOS thiết bị hoặc cấu hình triển khai không tương thích. | Chọn phiên bản Xcode hỗ trợ iOS mục tiêu và cấu hình dự án phù hợp. |
| **App chạy nhưng breakpoint không dừng** | Đang dùng scheme/build không hỗ trợ debug, attach sai process hoặc breakpoint chưa liên kết đúng source. | Kiểm tra Debug configuration, symbols, run destination và process attach. |
| **Thiết bị mất kết nối khi chạy wireless** | Thay đổi mạng, sleep, thiết lập Connect via network hoặc môi trường mạng hạn chế. | Kiểm tra cùng mạng, tính năng ghép đôi; quay lại cáp USB khi cần ổn định. |
| **Chạy được trên simulator, iPhone crash** | Khác biệt API phần cứng, entitlement, quyền, kiến trúc, phiên bản iOS. | Kiểm tra thiết bị thật, Xcode console và crash logs; đối chiếu đúng OS/build. |

Lỗi signing và provisioning phải được giải quyết **theo cấu hình của ứng dụng**, không nên dùng cách giảm bảo mật hệ thống để “cho phép cài mọi ứng dụng”. Phân biệt mục tiêu **chạy bản phát triển trên máy thử** với **đóng gói và phân phối đến người dùng**.

### 8.3. Cách cô lập một lỗi khó

Giả sử một plugin camera chạy trên Android nhưng lỗi trên iOS. Hãy kiểm tra lần lượt:

1. iPhone có được Xcode nhận, app được ký và mở bình thường không?
2. Camera có hoạt động trên chính thiết bị bằng ứng dụng hệ thống không?
3. Plugin có hỗ trợ phiên bản framework, iOS và kiến trúc thiết bị đang dùng không?
4. Thông tin mục đích sử dụng camera trong **Info.plist** đã được cấu hình theo yêu cầu API chưa?
5. Người dùng đã cấp quyền hay từ chối? App xử lý trạng thái **denied/restricted** thế nào?
6. Exception/crash xảy ra ở **cầu nối plugin**, mã ứng dụng hay API hệ điều hành?
7. Cùng một luồng có lỗi khi dùng **một bản iOS khác**, khi đóng/mở app hoặc sau khi quay lại từ nền không?

Kết quả điều tra cần chỉ ra **lớp gây lỗi có bằng chứng**. Việc thay một plugin khác ngay lập tức có thể che giấu lỗi cấu hình quyền vốn sẽ tái xuất hiện ở plugin mới.

## 9. An toàn và quyền riêng tư khi debug thiết bị thật

Chế độ phát triển mở thêm khả năng truy cập thiết bị. Đây là tiện ích kỹ thuật, đồng thời là một **ranh giới tin cậy** phải quản lý chủ động:

- **Chỉ cho máy đáng tin cậy** quyền ADB/Trust; khi không debug, tắt **USB debugging/Wireless debugging** hoặc các chế độ phù hợp theo chính sách thiết bị.
- Không chia sẻ mã ghép đôi không dây, thông tin truy cập nội bộ hoặc serial/định danh thiết bị nếu không cần thiết.
- Dùng **tài khoản thử, dữ liệu giả và môi trường backend thử nghiệm**. Tránh thử xóa ứng dụng, reset dữ liệu hoặc thay đổi quyền trên thiết bị chứa dữ liệu cá nhân quan trọng.
- Log không nên chứa mật khẩu, access token, refresh token, nội dung tin nhắn, vị trí chính xác, hình ảnh riêng tư hoặc dữ liệu khách hàng; lọc trước khi đưa vào bug tracker.
- Giữ **khóa ký, certificate, provisioning assets và bí mật API** trong nơi quản lý phù hợp; không chép vào mã nguồn hoặc chia sẻ qua ảnh chụp màn hình.
- Nếu thiết bị thuộc doanh nghiệp, tuân thủ chính sách MDM và quyền sở hữu; một số tùy chọn debug có thể bị quản trị viên hạn chế.
- Không sử dụng tùy chọn **Stay awake**, thay đổi giới hạn tác vụ nền, vô hiệu hóa tối ưu pin hoặc các tùy chọn developer khác làm điều kiện kiểm thử mặc định nếu sản phẩm cần chạy với cấu hình người dùng thực.

Việc cấp quyền camera/vị trí trong app **khác** với cấp quyền debug cho máy tính. Chế độ Developer Mode không tự cấp quyền truy cập dữ liệu riêng tư của ứng dụng. Kiểm thử quyền phải thực hiện cả đường **được cấp, từ chối và thu hồi** theo API thích hợp.

## 10. Bài thực hành: kết nối và chẩn đoán trên một thiết bị thật

**Bối cảnh giả định:** nhóm đang xây ứng dụng kiểm tra thiết bị trên Android và iOS. Ứng dụng có màn hình lập biên bản, nút chụp ảnh, chức năng lưu khi không có mạng và hàng đợi đồng bộ. Mục tiêu của bài thực hành là chứng minh **môi trường debug và quy trình tái hiện vấn đề đã hoạt động**, chưa yêu cầu hoàn thiện toàn bộ app.

### 10.1. Phần A — Android

1. Chuẩn bị Android Studio, Android SDK Platform-Tools và một điện thoại Android có thể mở khóa.
2. Bật **Developer options** và **USB debugging**, kết nối bằng cáp truyền dữ liệu và xác nhận máy tính.
3. Chạy **adb devices -l**. Ghi lại trạng thái thiết bị; nếu không phải **device**, nêu nguyên nhân và cách xử lý.
4. Trong Android Studio, chạy một ứng dụng mẫu hoặc một màn hình thuộc dự án trên thiết bị thật. Đặt một breakpoint tại thao tác bấm nút và ghi nhận biến được quan sát.
5. Đọc Logcat khi bấm nút; cho biết có thể phân biệt được sự kiện UI và kết quả xử lý hay không. Chỉ lưu log đã lọc dữ liệu nhạy cảm.
6. Ghi cách cấu hình endpoint API nếu ứng dụng kết nối đến backend chạy ở máy phát triển; giải thích vì sao không thể mặc định localhost trên điện thoại là máy phát triển.

### 10.2. Phần B — iPhone

1. Chuẩn bị **Mac + Xcode + iPhone thật**, kết nối cáp và thực hiện **Trust** nếu hệ thống hỏi.
2. Xác minh iPhone xuất hiện trong **Devices and Simulators**.
3. Bật **Developer Mode** nếu iOS yêu cầu; hoàn tất khởi động lại và xác nhận trên thiết bị.
4. Cấu hình **Team**, **Bundle Identifier** và **Signing & Capabilities** phù hợp.
5. Chạy ứng dụng mẫu/dự án trên iPhone; quan sát Xcode console, đặt breakpoint và ghi lại kết quả.
6. Ghi một lỗi kết nối hoặc lỗi signing đã gặp (nếu có), kèm bước xác định nguyên nhân và cách kiểm chứng sau sửa. Nếu mọi bước đều thành công, hãy mô tả bằng chứng cho thấy bạn có thể build, cài, khởi chạy và attach debugger.

**Nếu chỉ có một nền tảng thiết bị**, có thể thực hành đầy đủ trên nền tảng sẵn có rồi viết bảng so sánh quy trình của nền tảng còn lại. Không báo đã thử trên iPhone/Android nếu chưa có thiết bị thật để xác minh.

### 10.3. Phần C — Kiểm thử một luồng nghiệp vụ

Giả sử ứng dụng cho phép tạo biên bản **R-101** và chụp **hai ảnh thử nghiệm**. Hãy thực hiện hoặc thiết kế phương án chạy khi có code tương ứng:

| Bước | Hành động | Dữ liệu cần quan sát |
| --- | --- | --- |
| 1 | Mở app, thử từ chối quyền camera. | UI báo trạng thái quyền và hướng xử lý như thế nào? |
| 2 | Cấp quyền và tạo hai ảnh thử. | File/URI được lưu ở đâu, có phải cache tạm không? |
| 3 | Tắt kết nối mạng theo phương pháp đã ghi, lưu biên bản. | UI hiển thị “Đã lưu trên thiết bị/Chờ đồng bộ” khi nào? |
| 4 | Đóng/mở lại app. | Biên bản và ảnh đã cam kết lưu còn tồn tại không? |
| 5 | Khôi phục mạng và gửi bản ghi. | Có log trạng thái gửi, kết quả xác nhận máy chủ và cơ chế tránh gửi trùng không? |
| 6 | Chạy lại khi không attach debugger. | Hành vi có nhất quán, đặc biệt ở vòng đời/tác vụ nền không? |

Phân biệt rõ **đã quan sát thực tế** và **kỳ vọng chưa được triển khai**. Không dùng thông điệp “Lưu thành công” do UI hiển thị để thay thế bằng chứng từ database hoặc tệp cục bộ.

### 10.4. Sản phẩm bàn giao

Nộp một báo cáo ngắn gồm: thiết bị và phiên bản OS, công cụ và phiên bản build, phương pháp kết nối, bằng chứng thiết bị được nhận, thao tác debug đã thử, kịch bản tái hiện, kết quả thực tế, rủi ro còn tồn đọng. Có thể dùng ảnh chụp màn hình của IDE/console **sau khi che thông tin nhạy cảm**.

**Gợi ý tự đối chiếu:** Báo cáo đạt yêu cầu cho thấy đã phân biệt **kết nối thiết bị**, **ký/cài app**, **debugger**, **log runtime** và **kết quả nghiệp vụ**. Với ứng dụng có lưu ngoại tuyến, cần chỉ ra ranh giới giữa trạng thái trên màn hình và dữ liệu được lưu bền vững; với tác vụ nền, cần ghi điều kiện thực thi và chính sách OS thay vì hứa hẹn chính xác thời điểm chạy.

## 11. Checklist trước khi kết thúc một phiên debug

- [ ] Thiết bị được nhận, đúng phiên bản OS và đúng thiết bị mục tiêu.
- [ ] Máy phát triển và thiết bị đã thiết lập Trust/ADB/Developer Mode hợp lệ.
- [ ] App build, ký, cài và khởi chạy thành công với cấu hình đã ghi rõ.
- [ ] Có thể quan sát log, stack trace hoặc breakpoint ở vị trí cần chẩn đoán.
- [ ] Đã ghi trạng thái quyền truy cập và điều kiện mạng/vòng đời khi tái hiện.
- [ ] Với lỗi offline, đã kiểm tra dữ liệu thực sự được lưu và khôi phục sau khởi động lại.
- [ ] Với lỗi đồng bộ, đã kiểm tra kết quả máy chủ, retry và idempotency thay vì chỉ nhãn UI.
- [ ] Đã thử bản không attach debugger nếu nghi ngờ lỗi liên quan timing/tác vụ nền.
- [ ] Bước tái hiện và kết quả sau sửa có thể được người khác lặp lại.
- [ ] Đã loại bỏ bí mật khỏi log, gỡ quyền debug không còn cần thiết theo chính sách nhóm.
- [ ] Những giới hạn phụ thuộc Android/iOS, SDK và thiết bị đã được ghi lại để tiếp tục kiểm thử hoặc phát hành.

## 12. Tài liệu tham khảo chính thức

Khi phiên bản công cụ hoặc tên menu thay đổi, tham khảo tài liệu theo **phiên bản hệ điều hành, SDK và IDE đang dùng**:

- [Android Developers – Run apps on a hardware device](https://developer.android.com/studio/run/device) — thiết lập thiết bị Android thật, USB debugging và ghép đôi.
- [Android Developers – Android Debug Bridge](https://developer.android.com/tools/adb) — lệnh ADB, trạng thái kết nối, ghép đôi và giao tiếp với thiết bị.
- [Android Developers – Logcat](https://developer.android.com/studio/debug/logcat) — phân tích log và thông tin lỗi runtime.
- [Apple Developer – Xcode](https://developer.apple.com/xcode/) và [Apple Xcode Documentation](https://developer.apple.com/documentation/xcode/) — cấu hình môi trường, chạy, debug và phân phối ứng dụng trên thiết bị.
- [Apple Developer – Developer Mode](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device) — bật chế độ phát triển trên iPhone/iPad theo hướng dẫn hiện hành.
- [Flutter – Set up devices](https://docs.flutter.dev/get-started/install) và [Flutter – Debugging](https://docs.flutter.dev/testing/debugging) — môi trường SDK và công cụ debug đa nền tảng.
- [React Native – Running On Device](https://reactnative.dev/docs/running-on-device) — chạy dự án Android/iOS trên thiết bị vật lý.

**Ghi nhớ:** kết nối thiết bị là bước đầu, **debug có bằng chứng** mới giúp tìm nguyên nhân sự cố. Android tập trung vào Developer options, ADB và Android Studio; iOS yêu cầu ghép đôi, Developer Mode, signing và Xcode. Với cả native lẫn đa nền tảng, chỉ đánh giá chất lượng ứng dụng khi đã thử quyền, mạng, vòng đời và khả năng khôi phục dữ liệu trên **thiết bị thật** với điều kiện được ghi rõ.
