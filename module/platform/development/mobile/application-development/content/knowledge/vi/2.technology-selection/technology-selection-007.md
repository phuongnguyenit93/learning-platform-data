# Xác định rủi ro cập nhật SDK và thay đổi của hệ điều hành

Ứng dụng di động không hoạt động độc lập: mã nguồn phụ thuộc vào bộ SDK, trình biên dịch, công cụ đóng gói, thư viện bên thứ ba, hệ điều hành trên thiết bị và chính sách của cửa hàng ứng dụng. Những thành phần này thay đổi theo thời gian. Một phiên bản mới có thể bổ sung API hữu ích, sửa lỗ hổng bảo mật hoặc tăng hiệu năng, nhưng cũng có thể khiến dự án không biên dịch được, quyền truy cập thay đổi, tác vụ nền ngừng hoạt động hoặc ứng dụng không được chấp nhận khi phát hành.

Trong chương **Lựa chọn công nghệ**, việc **xác định rủi ro cập nhật SDK và thay đổi của hệ điều hành** là một phần quan trọng khi quyết định dùng **Android/iOS native**, **Flutter**, **React Native** hoặc một giải pháp khác. Mục tiêu không phải tránh cập nhật, mà là biết hệ thống đang phụ thuộc vào những gì, thay đổi nào có thể gây lỗi, làm thế nào kiểm chứng và khi nào đủ điều kiện triển khai. Nội dung gắn với toàn bộ vòng đời **thiết kế, kiểm thử và phát hành ứng dụng trên Android và iOS**, đặc biệt ở các vùng dễ chịu tác động như quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và tích hợp SDK gốc.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Phân biệt **nâng phiên bản SDK/toolchain**, **cập nhật hệ điều hành trên thiết bị** và **thay đổi yêu cầu từ Google Play/App Store**.
2. Liệt kê phụ thuộc kỹ thuật, xác định vị trí mã nguồn và luồng nghiệp vụ có thể bị ảnh hưởng bởi một thay đổi.
3. Xây dựng sổ đăng ký rủi ro gồm nguyên nhân, đối tượng bị ảnh hưởng, mức độ ưu tiên, dấu hiệu phát hiện, người phụ trách và hành động giảm thiểu.
4. Thiết kế ma trận kiểm thử có tính đến phiên bản hệ điều hành, phiên bản ứng dụng, loại thiết bị, quyền truy cập, dữ liệu đã tồn tại và trạng thái mạng.
5. Lập kế hoạch nâng cấp có tiêu chí dừng phát hành, quan sát sau triển khai và phương án khôi phục thích hợp.
6. So sánh rủi ro duy trì tương thích giữa ứng dụng native và ứng dụng đa nền tảng mà không nhầm lẫn “dùng chung mã” với “hành vi giống nhau”.

## 2. Những thứ thực sự thay đổi khi nói “cập nhật SDK”

Cần tách ít nhất năm loại thay đổi. Chúng có thể xảy ra cùng lúc nhưng **cơ chế tác động và cách kiểm thử khác nhau**.

| Lớp thay đổi | Ví dụ điển hình | Rủi ro chính |
|---|---|---|
| **Công cụ xây dựng** | Phiên bản Android Gradle Plugin/Gradle/JDK/Kotlin, Android Studio, Xcode/Swift | Không biên dịch, không ký hoặc đóng gói được; pipeline CI thất bại |
| **SDK/API biên dịch** | SDK mới bổ sung API, đánh dấu deprecated API cũ, thay đổi chữ ký hàm | Lỗi biên dịch, cảnh báo, yêu cầu cập nhật mã |
| **Hành vi hệ điều hành lúc chạy** | Quy tắc cấp quyền, chạy nền, thông báo, lưu trữ, WebView, bảo vệ riêng tư thay đổi | Ứng dụng vẫn build được nhưng chức năng lỗi trên một số thiết bị |
| **Thư viện và dịch vụ bên thứ ba** | SDK thanh toán, analytics, bản đồ, đăng nhập, camera hoặc plugin framework cập nhật | Tương thích nhị phân, hành vi API và bảo mật thay đổi; bị khóa ở phiên bản cũ |
| **Chính sách phát hành** | Yêu cầu target SDK, phiên bản Xcode/SDK được chấp nhận, quy tắc quyền và dữ liệu cá nhân | Bản dựng chạy nội bộ nhưng bị cửa hàng ứng dụng từ chối hoặc không thể phát hành bản mới |

**Không đồng nhất “biên dịch thành công” với “tương thích”.** Biên dịch thành công chỉ chứng minh một phần cấu hình xây dựng hợp lệ. Không chứng minh được rằng quyền camera vẫn cấp đúng, ảnh được lưu an toàn, thông báo đến nơi hay dữ liệu ngoại tuyến được đồng bộ.

### 2.1. Hiểu đúng các mức phiên bản của Android

Android có một số khái niệm dễ bị nhầm:

- **minSdk:** API level Android thấp nhất mà ứng dụng tuyên bố hỗ trợ. Tăng minSdk làm mất khả năng cài phiên bản mới trên những thiết bị dưới ngưỡng.
- **compileSdk:** bộ API dùng khi biên dịch. Nâng compileSdk cho phép tham chiếu API mới, nhưng **không tự động** khiến mã chỉ dành cho phiên bản mới chạy được trên máy cũ.
- **targetSdk:** mức API mà ứng dụng tuyên bố được kiểm thử và tối ưu theo hành vi tương ứng. Việc tăng targetSdk có thể kích hoạt thêm quy tắc/hạn chế mới trên hệ điều hành hỗ trợ chúng.
- **Phiên bản Android thực tế trên máy:** quyết định API và hành vi nào tồn tại lúc chạy. Phải kiểm tra khả năng hỗ trợ và thiết kế phương án dự phòng khi gọi tính năng mới.
- **Android Gradle Plugin, Gradle, JDK, Kotlin, thư viện AndroidX:** hình thành chuỗi công cụ có các ràng buộc tương thích; nâng một thành phần có thể buộc nâng những thành phần khác.

Ví dụ: ứng dụng tăng compileSdk và xây dựng thành công, nhưng chưa đổi targetSdk. Khi sau đó tăng targetSdk để đáp ứng yêu cầu phân phối, hành vi quyền hoặc tác vụ nền có thể thay đổi. Hai bước cần **kiểm thử riêng** dù cùng sử dụng một SDK.

### 2.2. Hiểu đúng các mức phiên bản của iOS

Trên iOS, cần phân biệt:

- **Deployment target:** phiên bản iOS thấp nhất mà bản dựng hỗ trợ. Nâng ngưỡng này sẽ loại một nhóm thiết bị/người dùng khỏi khả năng nhận bản cập nhật.
- **Base SDK và Xcode/Swift toolchain:** quyết định các API và công cụ được dùng để biên dịch, ký và xuất bản ứng dụng; các phiên bản công cụ cũng phụ thuộc vào macOS của máy xây dựng.
- **Phiên bản iOS/iPadOS trên thiết bị:** quyết định API hiện diện, chính sách quyền truy cập và hành vi thực tế; mã dùng API mới cần kiểm tra tính sẵn có hoặc có đường thay thế.
- **App Store Connect và quy định App Store:** có thể đặt mức công cụ/SDK tối thiểu và yêu cầu khai báo quyền riêng tư, chính sách nội dung/phân phối.

iOS **không có một công tắc targetSdk hoạt động giống Android**. Khi ứng dụng được xây dựng bằng SDK mới hoặc chạy trên OS mới, cần đọc tài liệu tương thích của Apple và kiểm thử hành vi theo từng phiên bản. Không được suy ra rằng nâng deployment target là tương đương tăng Android targetSdk.

### 2.3. Phiên bản framework đa nền tảng cũng là một lớp phụ thuộc

Với Flutter hoặc React Native, bản dựng còn phụ thuộc vào:

- Runtime/framework và cấu hình build của framework.
- Plugin hoặc native module gắn với camera, vị trí, thanh toán, push notification, keychain/keystore, Bluetooth, lưu tệp, v.v.
- SDK và toolchain riêng của **cả Android lẫn iOS**.

Khi Android/iOS thay đổi, plugin chưa được cập nhật có thể chặn việc nâng SDK hoặc dùng API mới. Khi nâng framework, bản thân framework/plugin cũng có thể thay đổi API, yêu cầu phiên bản công cụ và hành vi render. Do đó cần theo dõi **đồ thị phụ thuộc**, không chỉ số phiên bản framework ở cấp cao nhất.

## 3. Phân loại rủi ro theo điểm chạm của ứng dụng

Một cách có hệ thống là rà soát từng nhóm chức năng và hỏi: “Nếu hệ điều hành thay đổi quy tắc, màn hình nào, dữ liệu nào hoặc người dùng nào sẽ bị ảnh hưởng?”

| Nhóm rủi ro | Ví dụ thay đổi | Triệu chứng có thể xảy ra | Cách tìm và xác minh |
|---|---|---|---|
| **Build/toolchain** | SDK hoặc công cụ build yêu cầu phiên bản phụ thuộc mới | CI lỗi, signing không hợp lệ, bản dựng iOS/Android không xuất được | Ma trận tương thích chính thức, build sạch, build phát hành trên CI |
| **Quyền và riêng tư** | Thêm bước xin quyền, quyền được cấp theo phạm vi, quyền bị thu hồi | Camera/vị trí/ảnh/thông báo không dùng được hoặc chỉ dùng một phần | Kiểm tra luồng xin/từ chối/thu hồi quyền trên OS mới |
| **Vòng đời và tác vụ nền** | Hạn chế khởi chạy dịch vụ nền, thay đổi lịch chạy job | Đồng bộ ngoại tuyến, tải tệp hoặc nhắc việc bị trì hoãn | Đưa app xuống nền, khóa màn hình, bật tiết kiệm pin, kết thúc tiến trình |
| **Lưu trữ và dữ liệu** | API truy cập tệp, backup, mã hóa, giao diện database thay đổi | Không đọc được tệp cũ, lỗi migration, mất dữ liệu chưa gửi | Nâng app từ bản cũ với dữ liệu thật mô phỏng, thử dung lượng thấp |
| **Mạng và bảo mật** | TLS/chứng chỉ, WebView, cookie, chính sách HTTP thay đổi | Đăng nhập lỗi, callback không quay về app, API không truy cập được | Kiểm thử xác thực, HTTPS, deep link, refresh token và mạng lỗi |
| **Giao diện/trợ năng** | Safe area/insets, kiểu hiển thị, cỡ chữ, chế độ đa cửa sổ thay đổi | Nút bị che, chữ bị cắt, màn hình không nhận thao tác | Kiểm thử giao diện trên thiết bị và cấu hình hiển thị đại diện |
| **Phần cứng và API gốc** | Camera/media, Bluetooth, định vị, cảm biến, NFC thay đổi | Một tính năng chỉ lỗi trên một nhóm máy | Kiểm thử trên thiết bị thật, quyền và phần cứng thực |
| **SDK bên thứ ba** | Breaking change, SDK ngừng hỗ trợ OS cũ, plugin không tương thích | Crash, sai dữ liệu tracking, thanh toán/đăng nhập thất bại | Release notes, dependency audit, contract/integration tests |
| **Phân phối và chính sách** | Play/App Store đổi yêu cầu SDK, quyền, khai báo dữ liệu | App bị chặn phát hành hoặc không được duyệt | Kiểm tra thông báo chính thức của cửa hàng và chạy quy trình kiểm tra bản phát hành |
| **Hiệu năng và năng lượng** | Scheduler, quản lý RAM, rendering hoặc thermal policy thay đổi | ANR, giật khung hình, tốn pin, OS kết thúc tiến trình | Đo trên máy thật, kiểm thử phiên dài và quan sát metric theo OS |

Một thay đổi có thể tạo **nhiều rủi ro đồng thời**. Ví dụ SDK camera mới yêu cầu API OS mới có thể gây lỗi build trên máy CI, mất chức năng trên thiết bị cũ và tăng thời gian khởi tạo camera. Cần ghi từng tác động có chủ sở hữu và phép kiểm thử cụ thể.

## 4. Thu thập bằng chứng trước khi đánh giá rủi ro

Việc đánh giá chỉ đáng tin nếu biết **trạng thái hiện tại** và **thay đổi sắp tới**. Cần thu thập bằng chứng theo thứ tự sau.

### 4.1. Lập bản đồ phiên bản và phụ thuộc

Với mỗi nền tảng, ghi lại:

1. Phiên bản framework/ngôn ngữ, SDK compile/build, target/deployment tối thiểu và phiên bản công cụ CI.
2. Danh sách SDK bên thứ ba, plugin, native module, phiên bản trực tiếp **và** phiên bản phụ thuộc gián tiếp quan trọng.
3. Tỷ lệ người dùng theo phiên bản OS và loại thiết bị (chỉ dùng dữ liệu tổng hợp phù hợp quyền riêng tư).
4. Luồng nghiệp vụ quan trọng: đăng nhập, thanh toán, camera, vị trí, offline save/sync, push, background upload, khôi phục dữ liệu.
5. Các giới hạn/hợp đồng với máy chủ: phiên bản giao thức, cấu trúc payload, migration dữ liệu, hệ thống xác thực và webhook/callback.

Mô hình khái niệm:

~~~mermaid
flowchart TD
    A["Phiên bản OS trên thiết bị"] --> E["Hành vi ứng dụng"]
    B["SDK / Toolchain"] --> C["Bản dựng ứng dụng"]
    D["Framework và plugin"] --> C
    C --> E
    F["Dịch vụ máy chủ / API"] --> E
    G["Quy định Play / App Store"] --> H["Khả năng phát hành"]
    C --> H
    E --> I["Trải nghiệm và dữ liệu người dùng"]
~~~

Sơ đồ chỉ ra hai câu hỏi khác nhau: **“Có phát hành được không?”** và **“Bản phát hành có hoạt động đúng trên thiết bị người dùng không?”**. Cả hai đều cần trả lời.

### 4.2. Đọc nguồn chính thức và xác định tính bắt buộc

Các nguồn ưu tiên:

- **Android:** ghi chú phát hành Android/SDK, trang thay đổi hành vi cho ứng dụng và target API, Android Studio/Android Gradle Plugin, chính sách và thời hạn target API của Google Play.
- **iOS:** ghi chú phát hành iOS/iPadOS, tài liệu API và availability, Xcode release notes, thông báo và yêu cầu tải ứng dụng từ Apple, App Store Review Guidelines.
- **Framework và SDK bên thứ ba:** release notes/changelog, migration guide, supported-version matrix, security advisories, issue tracker và chính sách ngừng hỗ trợ.

Cần ghi **ngày tra cứu**, **phiên bản/tình trạng áp dụng**, **mốc bắt buộc nếu có** và liên kết tài liệu cho từng phát hiện. Thời hạn, mức SDK tối thiểu khi nộp ứng dụng và chính sách cửa hàng có thể thay đổi qua các năm; phải kiểm tra nguồn chính thức ở thời điểm thực hiện, không chép một con số cố định từ tài liệu học.

Không phải ghi chú “deprecated” nào cũng có nghĩa là API sẽ ngừng hoạt động ngay. Phân biệt:

- **Tùy chọn:** API mới có thể dùng nếu mang lại lợi ích.
- **Khuyến nghị:** phương án cũ còn chạy nhưng nhà cung cấp đề nghị chuyển đổi.
- **Breaking change:** hành vi hoặc chữ ký thay đổi, có thể gây lỗi.
- **Bắt buộc theo thời hạn:** chính sách phát hành, bảo mật hoặc ngừng hỗ trợ đòi hỏi hành động trong mốc rõ ràng.

### 4.3. Lần theo tác động từ thay đổi đến người dùng

Khi phát hiện một thay đổi, lần theo chuỗi:

**Điều kiện kích hoạt → thành phần phụ thuộc → luồng nghiệp vụ → kiểu lỗi → nhóm thiết bị/người dùng → phép kiểm chứng.**

Ví dụ:

> Hệ điều hành thay đổi giới hạn đối với tác vụ nền → thư viện đồng bộ gọi một cơ chế chạy nền cũ → bản ghi ngoại tuyến không được gửi khi người dùng rời app → nhân viên hiện trường tưởng phiếu đã tới máy chủ → đo tỷ lệ outbox chờ lâu, kiểm thử khóa máy và giới hạn nền trên OS mới.

Nếu không tìm được bằng chứng rằng thư viện hoặc API được sử dụng, đánh dấu **cần xác minh**; không tự kết luận bị ảnh hưởng. Ngược lại, nếu chưa có thống kê phiên bản OS thực tế, không thể mặc nhiên coi nhóm bị ảnh hưởng là nhỏ.

## 5. Ghi nhận và ưu tiên bằng sổ rủi ro

Một nhận xét như “plugin camera có thể lỗi” chưa đủ để quản lý. Mỗi rủi ro cần có điều kiện kích hoạt, hậu quả, cách phát hiện, chủ sở hữu, phương án và tiêu chí đóng.

### 5.1. Trường thông tin tối thiểu

| Trường | Ý nghĩa |
|---|---|
| **ID, tên, nguồn phát hiện** | Nhận diện duy nhất; dẫn chiếu release notes, issue, báo cáo thử nghiệm |
| **Phiên bản và điều kiện kích hoạt** | OS nào, SDK nào, target/build setting nào, hành vi nào mới áp dụng |
| **Luồng và đối tượng ảnh hưởng** | Chức năng, nhóm máy, nhóm người dùng, dữ liệu quan trọng |
| **Tác động và xác suất** | Mất dữ liệu, sai nghiệp vụ, crash, không build/phát hành, chi phí bảo trì |
| **Bằng chứng và mức độ tin cậy** | Kết quả thử, tài liệu chính thức, giả định chưa được xác minh |
| **Owner và hạn xử lý** | Người chịu trách nhiệm điều tra/khắc phục trước mốc phát hành |
| **Biện pháp và kế hoạch kiểm thử** | Thay API, đổi plugin, fallback, sửa cấu hình, thêm case |
| **Tiêu chí đạt, phương án dự phòng** | Điều kiện chấp nhận, cách tạm ngừng triển khai hoặc phục hồi |
| **Trạng thái** | Mới phát hiện, đang điều tra, đã giảm thiểu, chấp nhận có điều kiện, đã đóng |

### 5.2. Ví dụ đánh giá mức ưu tiên

Một nhóm có thể chấm **X = xác suất (1–5)** và **T = tác động (1–5)** rồi tính:

\[
R = X \times T
\]

Ví dụ quy ước nội bộ: **15–25: cao**, **8–14: trung bình**, **1–7: thấp**. Đây là công cụ sắp xếp ưu tiên **do dự án chọn**, không phải chuẩn đánh giá áp dụng chung. Nhóm có thể đổi thang điểm hoặc thêm phạm vi ảnh hưởng khi cần.

| ID | Giả định rủi ro sau nâng SDK/OS | X | T | R | Hướng xử lý |
|---|---|---:|---:|---:|---|
| SDK-01 | Luồng lưu phiếu ngoại tuyến mất dữ liệu khi tiến trình bị kết thúc | 3 | 5 | 15 | Chặn phát hành đến khi kiểm thử khôi phục và migration đạt |
| SDK-02 | Thay đổi quyền ảnh khiến nhân viên không đính kèm được ảnh | 4 | 4 | 16 | Sửa luồng xin quyền, hỗ trợ quyền giới hạn, thử OS mới |
| SDK-03 | Plugin nền chưa hỗ trợ API mới, hàng đợi gửi bị kẹt | 3 | 5 | 15 | Thử plugin trên hai OS, thay/viết native bridge nếu cần |
| SDK-04 | Bản nâng toolchain khiến pipeline ký iOS không hoạt động | 3 | 4 | 12 | Kiểm thử xuất bản và ký trên CI trước ngày phát hành |
| SDK-05 | Biểu tượng phụ bị lệch trên một cấu hình màn hình | 2 | 2 | 4 | Sửa trong đợt kiểm thử UI thường lệ |

**Lưu ý về mức độ nghiêm trọng:** khả năng mất dữ liệu, lộ dữ liệu cá nhân, giao dịch sai hoặc vi phạm yêu cầu phát hành có thể được đặt là **điều kiện chặn phát hành** bất kể điểm số. Điểm số không được dùng để hợp thức hóa việc bỏ qua lỗi nghiêm trọng.

Bảng chỉ là ví dụ học tập: X, T không phải xác suất đo từ dữ liệu thực tế. Trong dự án thật, nên ghi căn cứ chấm điểm và cập nhật khi có kết quả kiểm thử.

## 6. Ví dụ xuyên suốt: nâng SDK cho ứng dụng kiểm tra hiện trường

Giả sử một ứng dụng trên Android và iOS cho phép nhân viên chụp ảnh, nhập biên bản, lưu dữ liệu ngoại tuyến và gửi khi có mạng. Đội phát triển dự kiến nâng bộ công cụ xây dựng, cập nhật SDK camera và đồng bộ, đồng thời hỗ trợ OS mới.

**Yêu cầu nghiệp vụ:** phiếu đã xác nhận lưu không được mất; không được tạo bản ghi trùng khi gửi lại; chức năng ảnh và đồng bộ phải hoạt động trên các phiên bản OS nằm trong phạm vi hỗ trợ.

### 6.1. Lập giả thuyết rủi ro có thể kiểm tra

| Tác nhân thay đổi | Giả thuyết lỗi | Kiểm thử để xác nhận hoặc bác bỏ |
|---|---|---|
| API/quyền chọn ảnh thay đổi | Người dùng chỉ cấp quyền cho một số ảnh; code cũ giả định truy cập toàn thư viện | Từ chối quyền, cấp giới hạn, đổi phạm vi cấp quyền, thử chọn và gửi ảnh |
| Chính sách nền thay đổi | Công việc đồng bộ không được khởi chạy đúng thời điểm khi ứng dụng đã xuống nền | Tạo outbox khi ngoại tuyến, khóa máy, thay đổi mạng, mở lại app và kiểm tra trạng thái |
| Nâng database/SDK lưu trữ | Migration làm mất biên bản cũ hoặc tham chiếu ảnh | Cài bản trước với dữ liệu, nâng đè bản mới, kiểm tra nguyên vẹn và đọc/ghi mới |
| Nâng thư viện HTTP | Timeout dẫn đến retry tạo hai phiếu | Cho máy chủ xử lý nhưng làm mất phản hồi, thử gửi lại cùng operation ID |
| Nâng framework/plugin | Android chạy được nhưng iOS crash khi khởi tạo camera | Build và thử quyền/camera trên **cả hai** nền tảng |
| Nâng toolchain | Bản debug chạy nhưng bản phát hành không ký/đóng gói được | Tạo bản release, kiểm tra signing và chạy quy trình nộp thử |
| Hệ điều hành thay đổi hiển thị | Nút lưu bị che khi bàn phím mở hoặc tăng cỡ chữ | Xoay màn hình, phóng to chữ, mở bàn phím, thử vùng an toàn |

**Quy tắc quan trọng:** việc đồng bộ trong nền là **cơ hội do hệ điều hành cấp**, không có bảo đảm chạy đúng một mốc thời gian. Android thường dùng các API như WorkManager cho công việc bền vững đáp ứng điều kiện; iOS sử dụng các cơ chế được phép như BGTaskScheduler hoặc background URLSession tùy loại công việc. Vì vậy, ngay cả khi OS trì hoãn đồng bộ, phiếu phải còn trên máy và hiển thị “Chờ đồng bộ”.

### 6.2. Ví dụ kiểm tra API theo phiên bản OS

Giả mã dưới đây thể hiện nguyên tắc, không thay thế API và yêu cầu quyền chính thức của từng nền tảng:

~~~text
khi_nguoi_dung_can_tinh_nang():
    neu_he_dieu_hanh_co_API_moi_va_dieu_kien_da_du:
        su_dung_API_moi()
    nguoc_lai_neu_co_giai_phap_duoc_ho_tro_tren_OS_cu:
        su_dung_giai_phap_tuong_thich()
    nguoc_lai:
        giai_thich_ro_tinh_nang_khong_ho_tro()

    neu_can_quyen_nguoi_dung:
        kiem_tra_trang_thai_quyen_hien_tai()
        xin_quyen_tai_thoi_diem_phu_hop()
        xu_ly_cap_du, cap_gioi_han, tu_choi, thu_hoi
~~~

Điểm cần chú ý:

- Kiểm tra **API có tồn tại trên OS thực tế** trước khi gọi, chẳng hạn bằng version/availability check hoặc capability detection đúng nền tảng.
- Kiểm tra quyền khi **thực hiện hành động**, vì người dùng có thể thu hồi quyền trong Settings sau khi từng cấp.
- Nếu quyền bị từ chối, cung cấp thông báo và phương án thay thế; không tự nhắc cấp quyền liên tục.
- Đừng truy cập dữ liệu nhạy cảm khi chưa có quyền hoặc tự động chuyển sang API cũ đã bị hạn chế.
- Không giả định plugin đa nền tảng đã làm thay toàn bộ kiểm tra này; cần thử native behavior của mỗi OS.

Ví dụ cụ thể về nguồn thay đổi: Android 13 giới thiệu quyền runtime **POST_NOTIFICATIONS** cho phần lớn thông báo của ứng dụng; thời điểm và cách hiển thị yêu cầu quyền còn phụ thuộc cấu hình ứng dụng. Một ứng dụng dùng thông báo để báo “đã đồng bộ” cần thiết kế lại trạng thái trong app để việc theo dõi phiếu **không phụ thuộc hoàn toàn** vào việc người dùng cho phép nhận thông báo. Trên iOS cũng phải xin phép hiển thị thông báo theo cơ chế riêng; không sao chép nguyên logic quyền của Android.

### 6.3. Phương án kỹ thuật tương ứng

Đối với ví dụ kiểm tra hiện trường:

1. **Dữ liệu trước:** giữ phiếu và outbox bền vững trong giao dịch cục bộ; có bài kiểm thử migration với dữ liệu đã tồn tại từ bản cũ.
2. **Gửi an toàn:** dùng mã thao tác ổn định/idempotency key kết hợp xử lý chống trùng ở server; retry không vô hạn.
3. **Quyền truy cập:** thao tác camera và ảnh phải hỗ trợ trường hợp được cấp, bị từ chối và phạm vi quyền bị thu hẹp.
4. **Tác vụ nền:** sử dụng cơ chế scheduler chính thức khi cần, xử lý trường hợp bị trì hoãn và tự tiếp tục khi app mở lại.
5. **Tích hợp plugin:** thử nghiệm đường đi native mà plugin sử dụng; nếu plugin bỏ hỗ trợ phiên bản OS cần thiết, có phương án nâng, thay hoặc triển khai phần tích hợp gốc.
6. **Giám sát:** theo dõi số phiếu chờ lâu, lỗi migration, tỷ lệ lỗi camera và tỷ lệ đồng bộ thành công theo phiên bản OS/app, với dữ liệu tổng hợp không chứa nội dung phiếu.

Nếu plugin tương thích trên Android nhưng chưa có phiên bản phù hợp cho iOS, ứng dụng đa nền tảng **vẫn có rủi ro riêng ở từng nền tảng**. Đây là dữ kiện quan trọng khi chọn công nghệ và lập ngân sách bảo trì.

## 7. Quy trình nâng cấp SDK có kiểm soát

Một quy trình phù hợp cho dự án thực tế gồm bảy bước nối tiếp, nhưng có thể lặp lại khi phát hiện thông tin mới.

### Bước 1 — Xác định lý do và hạn nâng cấp

Nguồn kích hoạt có thể là lỗ hổng bảo mật, tính năng mới, chính sách cửa hàng, ngừng hỗ trợ, sửa lỗi hoặc yêu cầu tương thích OS mới. Ghi **tác động nếu không nâng**, hạn yêu cầu và phiên bản liên quan. Nâng cấp vì bảo mật cấp bách cần ưu tiên khác với nâng cấp chỉ để sử dụng API tiện lợi.

### Bước 2 — Chụp lại baseline

Đánh dấu phiên bản ứng dụng và toolchain đang chạy ổn định; lưu lại cấu hình build, dependency lockfile nếu có, tình trạng CI, các chỉ số vận hành và kết quả kiểm thử hiện tại. Việc này giúp xác định một lỗi xuất hiện **sau thay đổi nào**.

### Bước 3 — Phân rã thay đổi

Tránh thay đồng thời mọi SDK, framework, plugin và migration khi chưa có lý do. Tách các nhóm thay đổi có thể kiểm chứng: build tools, compile SDK, target behavior, native SDK, plugin, migration dữ liệu. Mỗi nhóm có mức kiểm thử riêng; các thay đổi buộc phải đồng bộ được ghi rõ phụ thuộc.

### Bước 4 — Cập nhật sổ rủi ro và kế hoạch giảm thiểu

Từ release notes và inventory, lập các giả thuyết lỗi kiểm thử được. Với rủi ro cao, định nghĩa hành động phòng ngừa và điều kiện chặn phát hành. Giao chủ sở hữu cho phần native Android, native iOS, backend, QA và bộ phận phát hành theo thực tế tổ chức.

### Bước 5 — Build, kiểm thử và so sánh

Chạy build debug **và release**, kiểm tra code signing, chạy unit/integration test, thử luồng chính, migration và rủi ro đặc thù. Dùng thiết bị vật lý cho camera, Bluetooth, thông báo, hành vi nền, hiệu năng và các tính năng phụ thuộc phần cứng.

### Bước 6 — Phát hành thận trọng

Dùng kênh thử nghiệm phù hợp (internal testing, TestFlight hoặc hình thức tương đương). Khi hỗ trợ, phát hành theo từng nhóm/tỷ lệ, quan sát chỉ số và dừng mở rộng nếu vượt ngưỡng. Không dựa duy nhất vào việc “có thể tải app từ cửa hàng” để kết luận mọi nhóm người dùng đều an toàn.

### Bước 7 — Quan sát, xử lý sự cố và đóng rủi ro

Theo dõi crash, ANR, thời gian khởi động, lỗi quyền, lỗi đăng nhập/thanh toán, trạng thái đồng bộ, migration và thông số phát hành. So sánh theo phiên bản **ứng dụng và OS**. Khi đã đạt tiêu chí kiểm thử và vận hành, cập nhật rủi ro thành “đã giảm thiểu/đã đóng” cùng bằng chứng, thay vì xóa lịch sử rủi ro.

~~~mermaid
flowchart TD
    A["Nguồn thay đổi / yêu cầu mới"] --> B["Kiểm kê phiên bản và phụ thuộc"]
    B --> C["Phân tích tác động và sổ rủi ro"]
    C --> D["Nâng cấp trong nhánh thử nghiệm"]
    D --> E["Build + test + migration + thiết bị thật"]
    E --> F{"Đạt điều kiện phát hành?"}
    F -- "Chưa" --> C
    F -- "Đạt" --> G["Phát hành thử, quan sát"]
    G --> H{"Chỉ số trong ngưỡng?"}
    H -- "Không" --> I["Tạm dừng / giảm thiểu / sửa tiến tới"]
    I --> C
    H -- "Có" --> J["Mở rộng và ghi nhận kết quả"]
~~~

## 8. Ma trận kiểm thử theo OS, SDK và trạng thái dữ liệu

Không thể kiểm thử tất cả tổ hợp. Hãy xây dựng ma trận theo **rủi ro, tỷ trọng thiết bị đang được hỗ trợ và yêu cầu chức năng**. Các nhóm nên có:

| Trục | Trường hợp ưu tiên | Vì sao cần? |
|---|---|---|
| **Phiên bản OS** | Phiên bản thấp nhất còn hỗ trợ; phiên bản phổ biến; phiên bản ổn định mới; beta nếu đang chuẩn bị hỗ trợ | Phát hiện lỗi API mới/lỗi đường tương thích cũ |
| **Cấu hình build** | SDK/toolchain hiện tại và dự kiến; target/deployment hiện tại và dự kiến | Tách lỗi compile khỏi thay đổi runtime |
| **Loại thiết bị** | Điện thoại cấu hình thấp; thiết bị phổ biến; tablet/màn hình lớn; phần cứng đặc thù | Phát hiện vấn đề RAM, bố cục, camera và phân mảnh |
| **Trạng thái cài đặt** | Cài mới; nâng đè từ bản phát hành gần nhất; nâng từ bản cũ còn được hỗ trợ | Kiểm chứng migration, token và dữ liệu cục bộ |
| **Trạng thái quyền** | Chưa xin; cấp toàn phần; cấp giới hạn khi OS hỗ trợ; từ chối; thu hồi sau khi cấp | Kiểm tra hành vi tuân thủ quyền |
| **Vòng đời** | Đang mở; xuống nền; khóa màn hình; bị hệ thống kết thúc; mở lại | Khôi phục thao tác đang làm và hoạt động nền |
| **Mạng** | Wi-Fi ổn định; di động; mất mạng; timeout; mạng chuyển trạng thái | Kiểm tra offline-first, retry và idempotency |
| **Điều kiện khác** | Pin yếu; tiết kiệm pin; thiếu bộ nhớ; lưu trữ gần đầy; chữ lớn | Lộ lỗi chỉ xuất hiện ngoài môi trường lý tưởng |

### 8.1. Các tình huống kiểm thử có sức phát hiện cao

- **Cập nhật ứng dụng trên thiết bị có dữ liệu cũ:** tạo phiếu bản trước, đóng app, cài đè bản mới, kiểm tra dữ liệu/ảnh/outbox còn nguyên và vẫn đồng bộ được.
- **Cập nhật OS nhưng giữ bản app hiện tại:** thử luồng đăng nhập, camera, lưu trữ và chạy nền để phát hiện rủi ro mà ứng dụng chưa hề phát hành bản mới vẫn gặp.
- **Cập nhật app trên OS cũ:** bảo đảm API mới có nhánh tương thích hoặc thông báo không hỗ trợ đúng cách.
- **Quyền thay đổi giữa hai lần sử dụng:** cấp quyền, vào Settings thu hồi rồi quay lại chức năng; ứng dụng phải xử lý thay vì crash.
- **Chuyển mạng khi request đang chạy:** mô phỏng máy chủ đã ghi dữ liệu nhưng phản hồi không đến; retry không tạo phiếu trùng.
- **Tiến trình bị dừng trong khi có công việc nền:** dữ liệu chờ gửi phải sống qua lần mở lại, trạng thái không giả thành công.
- **Chuỗi build đến cửa hàng:** tạo bản phát hành được ký, cài thử đúng loại gói, kiểm tra metadata/quyền, chính sách SDK và kết quả kiểm tra tự động của kênh phát hành.

Thiết bị giả lập giúp lặp lại nhiều phiên bản OS và kịch bản nhanh, nhưng không thay thế thiết bị thật trong các đánh giá camera, Bluetooth, pin, tác vụ nền và hiệu năng.

### 8.2. Thiết kế kiểm thử tự động ở tầng phù hợp

| Tầng | Điều cần bảo vệ |
|---|---|
| **Unit test** | Quy tắc chọn API theo version/capability, trạng thái permission, business rule, xử lý lỗi, backoff |
| **Integration/contract test** | API, lưu trữ/migration, SDK tích hợp, thao tác gửi có idempotency |
| **UI/end-to-end** | Xin quyền, nhập liệu, mở màn hình, khôi phục sau khi chuyển app, luồng chính |
| **Thiết bị/OS test** | Camera thật, tác vụ nền, áp lực bộ nhớ, notification, quyền riêng tư, lưu lượng và pin |
| **Release test** | Ký và đóng gói, cấu hình môi trường, quyền khai báo, ràng buộc cửa hàng |

Cần test **đặc tính nghiệp vụ bất biến**, ví dụ: “một phiếu đã được báo lưu không biến mất sau khi nâng app”, thay vì chỉ test hàm gọi thư viện mới có trả giá trị.

## 9. Tiêu chí chấp nhận phát hành và kế hoạch khi có sự cố

Trước khi phát hành, nhóm nên thống nhất một bộ **release gate** có thể kiểm chứng:

- Không còn lỗi đã biết gây mất dữ liệu, trùng giao dịch, lộ dữ liệu, vi phạm quyền truy cập hoặc chặn chức năng nghiệp vụ chính.
- Cấu hình build tương thích, bản phát hành có thể ký/đóng gói và đáp ứng chính sách cửa hàng hiện hành.
- Migration dữ liệu từ các bản còn hỗ trợ đã được thử và có cách xử lý thất bại; người dùng không bị bỏ mặc ở trạng thái dữ liệu không đọc được.
- Luồng đăng nhập, tạo/sửa/lưu dữ liệu, thanh toán (nếu có), camera và đồng bộ hoạt động trên ma trận thiết bị được chọn.
- Các rủi ro từ cao xuống trung bình có owner, bằng chứng kiểm thử và trạng thái chấp nhận rõ ràng.
- Chỉ số giám sát, ngưỡng cảnh báo, người quyết định dừng rollout và quy trình xử lý sự cố đã được xác định.

### 9.1. Quan sát sau phát hành

Tùy sản phẩm, các chỉ số có thể gồm:

- **Ổn định:** crash-free sessions/users, ANR trên Android, lỗi khởi tạo SDK, exception theo OS và build.
- **Nghiệp vụ:** tỷ lệ đăng nhập/thanh toán thành công, tỷ lệ ảnh đính kèm thành công, số phiếu chưa đồng bộ quá thời hạn nghiệp vụ, số thao tác gửi trùng bị server từ chối.
- **Hiệu năng:** thời gian khởi động, độ trễ màn hình, dung lượng RAM, mức tăng dung lượng lưu trữ, pin tiêu thụ trên phiên dài.
- **Phân phối:** tỷ lệ cài/nâng cấp thất bại, lỗi signing/upload, phản hồi kiểm duyệt, tỷ lệ chuyển sang phiên bản mới.

So sánh nhóm có cùng phiên bản OS, dòng máy và đặc điểm sử dụng khi có thể để tránh kết luận sai. Ví dụ một số điện thoại cấu hình thấp gặp lỗi tăng sau rollout có thể quan trọng hơn tỷ lệ crash trung bình toàn hệ thống vẫn thấp.

### 9.2. “Rollback” không phải lúc nào cũng là cài lại bản app cũ

Ở di động, người dùng có thể đã tải bản mới và **không có một nút bấm chắc chắn hạ phiên bản đã cài cho tất cả người dùng**. Hơn nữa:

- Migration dữ liệu có thể không đảo ngược an toàn.
- Máy chủ đã xử lý giao dịch hoặc cập nhật giao thức.
- OS trên thiết bị của người dùng có thể đã nâng cấp và không thể hạ phiên bản theo cách quản lý ứng dụng thông thường.
- Chính sách cửa hàng có thể ngăn phân phối lại bản SDK cũ.

Do đó kế hoạch phục hồi thường gồm **dừng mở rộng phát hành**, tắt tính năng qua feature flag nếu an toàn, giảm tác động phía server, phát hành bản sửa mới, hoặc cung cấp chế độ chỉ đọc/bảo toàn dữ liệu trong trường hợp cần thiết. Feature flag cần được thiết kế sẵn; không thể giả định mọi đường lỗi đều điều khiển từ xa được.

Đặc biệt với schema database: cần ưu tiên migration có kiểm thử, bảo toàn dữ liệu và tương thích tiến/lùi ở tầng giao thức khi phù hợp. “Rollback build” không được coi là phương án an toàn duy nhất.

## 10. Rủi ro cập nhật SDK ảnh hưởng đến lựa chọn native hay đa nền tảng

Cả hai chiến lược đều chịu tác động của quy định Android/iOS. Điểm khác biệt nằm ở **cách cập nhật, phụ thuộc tích hợp và năng lực đội ngũ**.

| Câu hỏi đánh giá | Native Android + iOS | Flutter / React Native |
|---|---|---|
| Tiếp cận API OS mới | Dùng API chính thức trực tiếp, vẫn phải xử lý khác biệt hai nền tảng | Có thể cần chờ plugin/framework hoặc tự viết native bridge |
| Độ phức tạp nâng cấp công cụ | Hai bộ toolchain và codebase, theo dõi riêng | Framework/toolchain chung **cộng với** hai toolchain native và plugin |
| Quyền truy cập, tác vụ nền, phần cứng | Kiểm soát trực tiếp trên mỗi nền tảng | Phải kiểm tra plugin có phản ánh đúng hành vi native mới hay không |
| Phạm vi mã nghiệp vụ dùng chung | Cần kiến trúc chia sẻ riêng nếu muốn | Thường chia sẻ được nhiều logic và UI, có thể giảm chi phí sửa những phần chung |
| Rủi ro plugin ít bảo trì | Phụ thuộc SDK/thư viện native vẫn có | Phụ thuộc thêm vào vòng đời của wrapper/plugin và tương thích framework |
| Khả năng phát hành hỗ trợ OS mới ngay | Phụ thuộc năng lực đội native và API chính thức | Phụ thuộc năng lực cập nhật plugin/native module hoặc mức hỗ trợ của framework |
| Kiểm thử trên thiết bị | Cần cả Android và iOS | **Vẫn** cần cả Android và iOS |

Cần hỏi trước khi quyết định:

1. Sản phẩm có phụ thuộc nặng vào API mới, Bluetooth, camera chuyên sâu, tác vụ nền đặc thù hay phần cứng không?
2. Plugin cốt lõi có lịch sử bảo trì tốt, release notes rõ, tương thích OS mới và cách xử lý khi maintainer ngừng hỗ trợ không?
3. Có thành viên đủ khả năng sửa native bridge/SDK khi cần không?
4. Hạn phát hành và thời hạn bắt buộc từ cửa hàng có cho phép chờ phiên bản plugin/framework mới không?
5. Chi phí kiểm thử và bảo trì trong vài năm có được dự trù, đặc biệt khi hai nền tảng thay đổi không đồng thời không?

Không có công nghệ “miễn nhiễm” với cập nhật SDK. Đánh giá tốt nhất là **khả năng chủ động phản ứng trước thay đổi**, thời gian sửa và mức độ ảnh hưởng đến tính năng cốt lõi của sản phẩm.

## 11. Thực hành: viết đánh giá rủi ro cho một đợt nâng SDK

**Bối cảnh:** nhóm phát triển ứng dụng đặt lịch bảo trì cho kỹ thuật viên. Ứng dụng hỗ trợ Android và iOS, có ảnh hiện trường, bản ghi ngoại tuyến, thông báo và tự đồng bộ khi có mạng. Một đợt nâng công cụ build và SDK/plugin được đề xuất vì phiên bản hiện tại sắp không đáp ứng yêu cầu phát hành. Nhóm có ba tuần để chuẩn bị một bản phát hành thử; hiện chưa có kết quả kiểm thử trên OS mới.

**Yêu cầu:** chỉ dựa trên dữ kiện giả định này, hãy làm các bước sau trước khi xem gợi ý:

1. Liệt kê ít nhất **năm câu hỏi** cần xác minh trước khi quyết định nâng.
2. Chọn **ba rủi ro có tác động nghiệp vụ cao**, mô tả điều kiện kích hoạt, hậu quả và ít nhất một bài thử cho từng rủi ro.
3. Thiết kế ma trận kiểm thử tối thiểu gồm **OS cũ còn hỗ trợ, OS ổn định mới, nâng đè ứng dụng, quyền bị thu hồi và mất mạng khi gửi**.
4. Nêu điều kiện khiến bạn **dừng phát hành thử**, cùng phương án bảo toàn dữ liệu nếu đồng bộ lỗi.
5. Giải thích vì sao dùng Flutter/React Native hay native đều không loại bỏ nhu cầu đánh giá chính sách OS và cửa hàng ứng dụng.

### Gợi ý tự đối chiếu

**Câu 1:** cần biết phiên bản SDK/toolchain hiện tại và dự kiến, version OS tối thiểu, yêu cầu nộp app hiện hành, thành phần/plugin có breaking change, tỷ trọng OS người dùng, tình trạng CI, thời hạn bắt buộc, mức độ cần thiết của tác vụ nền và chính sách giữ dữ liệu.

**Câu 2:** ba rủi ro cao có thể là mất bản ghi sau migration, đồng bộ nền không chạy/kẹt outbox và quyền ảnh bị thay đổi dẫn đến mất chức năng. Chẳng hạn, thử tạo phiếu trong bản cũ, nâng app, kết thúc tiến trình, khởi động lại và xác minh dữ liệu/outbox còn nguyên.

**Câu 3:** nên có ít nhất cài mới và nâng đè trên mỗi nhóm OS; kiểm thử cấp/từ chối/thu hồi quyền; tạo phiếu khi mất mạng; giả lập timeout sau khi server nhận; test trên ít nhất một thiết bị thật của mỗi nền tảng cho các tính năng camera và nền.

**Câu 4:** dừng khi có mất dữ liệu, ghi trùng, không build được bản phát hành, chức năng chính lỗi hoặc vi phạm quy định phân phối. Bản ghi chưa gửi cần được lưu bền vững với trạng thái rõ; có cơ chế thử lại và quy trình hỗ trợ khi lỗi kéo dài, không đánh dấu đã gửi khi chưa có xác nhận.

**Câu 5:** framework có thể dùng chung UI và logic, nhưng quyền truy cập, vòng đời, khả năng chạy nền, SDK gốc, chính sách cửa hàng và kiểm thử vẫn phụ thuộc OS; plugin tạo thêm một điểm cần kiểm chứng.

## 12. Checklist áp dụng vào dự án

Trước mỗi lần nâng SDK/OS trong kế hoạch bảo trì, tự kiểm tra:

- [ ] Đã xác định **lý do**, mốc thời gian và các quy định bắt buộc cần xác minh từ nguồn chính thức.
- [ ] Đã ghi phiên bản SDK, toolchain, target/deployment, framework, plugin, dependency và phạm vi OS đang hỗ trợ.
- [ ] Đã nối từng thay đổi với **luồng nghiệp vụ** bị ảnh hưởng và tạo sổ rủi ro có owner, bằng chứng, kế hoạch xử lý.
- [ ] Đã tách trường hợp build thành công khỏi trường hợp chạy đúng trên OS mới, OS cũ và thiết bị thật.
- [ ] Đã kiểm tra quyền, dữ liệu ngoại tuyến, migration, tác vụ nền, mạng lỗi, bảo mật và quá trình ký/phát hành.
- [ ] Đã định nghĩa tiêu chí chặn phát hành, chỉ số theo dõi, điều kiện tạm dừng rollout và phương án phục hồi an toàn.
- [ ] Đã ghi lại kết quả kiểm thử, những rủi ro còn chấp nhận và người chịu trách nhiệm sau phát hành.

Đích đến của bài học là khả năng **biến một thông báo “SDK/OS sắp đổi” thành danh sách tác động và việc cần làm có thể kiểm chứng**. Khi chọn công nghệ cho Android và iOS, một quyết định bền vững phải tính cả công sức cập nhật, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và vòng đời phát hành trong suốt thời gian tồn tại của ứng dụng.
