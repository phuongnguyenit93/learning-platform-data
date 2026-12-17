# Đánh giá hành vi trên nhiều phiên bản Android và thiết bị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao ứng dụng **cùng một bản APK/AAB** có thể hành xử khác nhau theo Android runtime, **targetSdk**, cấu hình thiết bị, quyền và trạng thái hệ thống.
2. Thiết kế **ma trận kiểm thử Android** theo rủi ro, bao phủ phiên bản OS, điện thoại/máy tính bảng/máy gập, kích cỡ cửa sổ, tài nguyên máy, kết nối và kịch bản vòng đời.
3. Đọc đúng tài liệu **Behavior changes: all apps** và **Behavior changes: apps targeting...**, rồi xác định ca nào cần kiểm chứng khi nâng target SDK.
4. Dùng Android Emulator, thiết bị thật, ADB, Compatibility Framework và kiểm thử tự động để tái hiện sai khác, cô lập nguyên nhân và ghi bằng chứng.
5. Đánh giá hành vi của quyền truy cập, giao diện, lưu trữ ngoại tuyến, tác vụ nền, phần cứng và hiệu năng với tiêu chí chấp nhận có thể đo.
6. Lập kế hoạch kiểm thử trước phát hành, phát hành từng bước và theo dõi sự cố theo **phiên bản Android/thiết bị**; hiểu những gì có thể và không thể kết luận từ kết quả kiểm thử.

**Bối cảnh:** Phát triển ứng dụng di động có thể dùng Android SDK gốc với Kotlin/Java hoặc framework đa nền tảng. Dù dùng công nghệ nào, ứng dụng vẫn phải tuân theo vòng đời, quyền truy cập, chính sách pin, hệ thống cửa sổ và các giới hạn của thiết bị Android. Đánh giá hành vi trên nhiều Android/thiết bị là việc xác nhận **người dùng thực sự thực hiện được nhiệm vụ**, không chỉ xác nhận ứng dụng cài đặt và khởi chạy.

## 1. “Chạy được” không đồng nghĩa “hành xử đúng”

Giả sử ứng dụng biên bản cho nhân viên bảo trì có bốn thao tác: đăng nhập, chụp/chọn ảnh, lưu công việc khi mất mạng và đồng bộ sau đó. Nhóm thử trên một điện thoại mới, có Wi-Fi ổn định, bộ nhớ còn nhiều và luôn mở ứng dụng. Mọi thao tác đều thành công.

Trong thực tế, các trường hợp sau có thể khác:

- Một thiết bị Android cũ **không có API** mà code đã dùng; ứng dụng lỗi lúc thực thi dù build thành công.
- Android mới thay đổi chính sách **thông báo hoặc tác vụ nền**; việc gửi lên máy chủ bị trì hoãn trong khi dữ liệu phải được giữ lại.
- Người dùng rút quyền camera/ảnh trong Settings, quay về màn hình cũ rồi tiếp tục thao tác.
- Điện thoại có ít RAM bị hệ điều hành kết thúc tiến trình; bản nháp chỉ lưu trong ViewModel bị mất.
- Người dùng mở ứng dụng trên máy gập, đổi từ màn hình ngoài sang màn hình lớn, khiến nút Lưu bị che hoặc nội dung bị mất khi cửa sổ đổi kích thước.
- Một thiết bị của nhà sản xuất khác có cách quản lý pin, camera hoặc WebView khác; lỗi chỉ tái hiện trên cấu hình đó.

Vì vậy, mục tiêu kiểm thử là xác nhận **các điều kiện đầu vào và trạng thái thiết bị cụ thể** dẫn tới **kết quả đúng**, và có bằng chứng cho những điều kiện chưa bao phủ.

### 1.1. Mô hình các biến ảnh hưởng

~~~mermaid
flowchart TD
    APP["Bản build ứng dụng<br/>version, targetSdk, dependencies"] --> BEHAVIOR["Hành vi quan sát được"]
    OS["Android runtime / API level<br/>security & behavior changes"] --> BEHAVIOR
    DEVICE["Thiết bị<br/>RAM, CPU, camera, kích cỡ cửa sổ"] --> BEHAVIOR
    CONFIG["Cấu hình người dùng<br/>ngôn ngữ, cỡ chữ, quyền, điều hướng"] --> BEHAVIOR
    STATE["Trạng thái<br/>mạng, pin, tài khoản, bộ nhớ, vòng đời"] --> BEHAVIOR
    OEM["Dịch vụ hệ thống / OEM<br/>cập nhật thành phần, tùy biến"] --> BEHAVIOR
~~~

Một lỗi khó tái hiện thường xuất phát từ **sự kết hợp** nhiều biến. Chẳng hạn việc mất bản nháp khi quay từ trình chọn ảnh có thể liên quan cả vòng đời Activity, dung lượng RAM và cách ứng dụng lưu state.

### 1.2. Ba câu hỏi để đánh giá một khác biệt

1. **Khác biệt có được hệ điều hành hoặc sản phẩm chủ đích cho phép không?** Ví dụ giao diện tablet có hai cột, điện thoại có một cột; đây là khác biệt hợp lệ.
2. **Có vi phạm hành vi nghiệp vụ hoặc kỳ vọng người dùng không?** Ví dụ Lưu báo thành công nhưng bản nháp mất sau khi ứng dụng bị hủy là lỗi.
3. **Điều kiện tái hiện đã được mô tả đủ chưa?** Ghi Android API, targetSdk, app version, loại thiết bị, cỡ cửa sổ, quyền, tài khoản và trạng thái mạng để khoanh vùng.

Không coi **giao diện giống từng pixel** trên mọi thiết bị là mục tiêu phổ quát. Mục tiêu quan trọng hơn là tính đúng đắn, khả năng sử dụng, khả năng tiếp cận và chất lượng trải nghiệm phù hợp cửa sổ/thành phần phần cứng.

## 2. Phân biệt Android runtime, minSdk, compileSdk và targetSdk

Trong một dự án Android thường có các giá trị liên quan nhưng mang vai trò khác nhau:

| Thành phần | Trả lời câu hỏi | Ảnh hưởng chính |
| --- | --- | --- |
| **Android runtime / API level** | Thiết bị đang chạy hệ điều hành Android nào? | API hệ thống thực sự có mặt và các thay đổi áp dụng khi chạy trên OS đó |
| **minSdk** | Mức API thấp nhất ứng dụng tuyên bố hỗ trợ? | Giới hạn khả năng cài đặt và nhu cầu có nhánh tương thích |
| **compileSdk** | Dự án biên dịch với bộ API Android nào? | API compiler nhìn thấy, thông tin kiểu và cảnh báo build |
| **targetSdk** | Ứng dụng tuyên bố đã thích ứng với hành vi của mức Android nào? | Kích hoạt nhiều **behavior changes** được ràng buộc theo target |
| **Phiên bản công cụ/thư viện** | AGP, Kotlin, AndroidX, Compose, WebView, Google Play services đang ở bản nào? | Build, API bổ trợ, tương thích binary/runtime và hành vi của thư viện |

**Không được suy luận:** compileSdk mới ⇒ mọi điện thoại được hỗ trợ có API đó. Ví dụ ứng dụng biên dịch theo API mới nhưng còn hỗ trợ OS cũ phải dùng **API availability check** và fallback khi cần.

**Cũng không được suy luận:** nâng targetSdk ⇒ thiết bị tự nâng Android. targetSdk là cấu hình **của ứng dụng**; Android runtime là môi trường **của thiết bị**.

### 2.1. Hai loại behavior change cần kiểm tra riêng

Trang Android Developers chia thay đổi theo hai nhóm:

- **Changes affecting all apps:** có thể ảnh hưởng mọi ứng dụng chạy trên phiên bản Android mới, **không phụ thuộc targetSdk**.
- **Changes affecting apps targeting a new API level:** thường chỉ bật theo điều kiện targetSdk tương ứng **và** phiên bản runtime được tài liệu mô tả.

Một thay đổi cụ thể còn có thể phụ thuộc điều kiện bổ sung: permission, tính năng thiết bị, kích cỡ cửa sổ, loại Activity, cấu hình bảo mật hoặc việc ứng dụng đã opt-in.

**Ví dụ:** Khi chạy trên Android 16 (API 36), một ứng dụng target API 35 và một ứng dụng target API 36 không nhất thiết có cùng hành vi điều hướng hoặc edge-to-edge. Phải đọc tài liệu theo **cặp runtime + target**, không chỉ hỏi “có chạy trên Android 16 không?”.

### 2.2. Bảng kết hợp giả định để thiết kế test

| Android chạy trên máy | targetSdk của bản build | Điều cần hỏi |
| --- | --- | --- |
| API 33 | 33 | Các hành vi đã có tại Android 13; permission thông báo được ứng dụng xử lý đúng chưa? |
| API 35 | 34 | Những thay đổi ảnh hưởng **mọi app** trên Android 15 có tác động không? |
| API 35 | 35 | Các thay đổi target Android 15, ví dụ giao diện edge-to-edge, có được xử lý? |
| API 36 | 35 | Các thay đổi **mọi app** của Android 16 và hành vi target cũ được kiểm chứng chưa? |
| API 36 | 36 | Nhánh thay đổi dành cho target API 36 và giới hạn mới có được kiểm chứng? |
| API 37 | 36 | Các thay đổi áp dụng **mọi app** trên Android 17 có ảnh hưởng gì? |
| API 37 | 37 | Các yêu cầu dành cho target API 37 có áp dụng cho tính năng đang dùng? |

Đây là **ma trận ví dụ**, không phải đề xuất ứng dụng phải hỗ trợ toàn bộ API 33–37. Các phiên bản cần thử phải xuất phát từ **minSdk thực tế, nhóm người dùng, thời điểm phát hành và rủi ro sản phẩm**. Khi dự án thay đổi targetSdk, phải tạo build tương ứng để so sánh chứ không thể đổi target của ứng dụng đã cài bằng cài đặt hệ thống.

## 3. Một số thay đổi phiên bản Android minh họa cách đọc tài liệu

Phần này cho thấy **cách chọn ca thử theo thay đổi cụ thể**. Đây không phải danh sách toàn bộ thay đổi của từng phiên bản, và các ví dụ phải được đối chiếu lại với tài liệu Android Developers khi nâng SDK.

| Phiên bản | Ví dụ thay đổi đáng kiểm tra | Điều kiện cần đọc kỹ | Ca kiểm thử liên quan |
| --- | --- | --- | --- |
| **Android 13 (API 33)** | Quyền thông báo runtime **POST_NOTIFICATIONS** | Phiên bản OS, target và thời điểm ứng dụng yêu cầu quyền | Cấp/từ chối quyền; nhắc việc còn hoạt động đúng khi thông báo bị chặn? |
| **Android 14 (API 34)** | Yêu cầu khai báo loại foreground service và các quyền tương ứng khi target Android 14 | Chỉ áp dụng cho loại service/trường hợp theo tài liệu | Service khởi chạy hợp lệ, thông báo cần thiết, lỗi khi thiếu loại/permission |
| **Android 15 (API 35)** | Chính sách **edge-to-edge** đối với app target API 35 | Kích cỡ/insets thanh hệ thống và loại cửa sổ | Nút dưới màn hình không bị navigation bar che; form đủ chỗ cho bàn phím |
| **Android 16 (API 36)** | Giới hạn cách opt-out edge-to-edge và cập nhật **predictive back** cho app target API 36 | Cặp **runtime + target**, cách app xử lý Back | Back gesture/back button đúng, không bỏ qua nhánh kiểm tra dữ liệu chưa lưu |
| **Android 16 (API 36)** | Thay đổi khả năng giới hạn hướng/resize trên màn hình lớn khi target phù hợp | Cửa sổ đủ lớn và điều kiện ngoại lệ theo docs | Tablet/foldable đổi hướng, chia cửa sổ, không mất form |
| **Android 17 (API 37)** | Các thay đổi tiếp theo liên quan màn hình lớn, quyền mạng cục bộ hoặc giới hạn runtime theo phạm vi ghi trong docs | Phân biệt **all apps** với **target 37** và điều kiện tính năng | Nếu dùng LAN/màn hình lớn, test cả cấp quyền, fallback và resize |

**Ghi nhớ khi sử dụng bảng:** Một hàng không chứng minh mọi app đều chịu thay đổi đó. Ví dụ ứng dụng không dùng local network discovery sẽ không tự nhiên phải xin quyền mạng cục bộ chỉ vì chạy Android 17. Muốn đưa một thay đổi vào test plan, cần xác nhận **tính năng đang dùng và điều kiện kích hoạt**.

### 3.1. Ví dụ Android 13: thông báo

Android 13 giới thiệu quyền runtime **POST_NOTIFICATIONS** đối với nhiều thông báo không được miễn trừ. Vì có khác biệt theo target và trạng thái cài đặt, không chỉ kiểm thử “nhận thông báo” trên máy đã từng cấp quyền.

Bộ ca tối thiểu:

1. Người dùng cài mới, chưa đồng ý và chưa từ chối quyền.
2. Người dùng từ chối khi ứng dụng đề nghị theo ngữ cảnh.
3. Người dùng đồng ý, sau đó tắt thông báo trong Settings.
4. Ứng dụng được nâng từ bản trước, giữ hoặc thay đổi trạng thái quyền theo điều kiện hệ thống.
5. Người dùng vẫn tạo công việc được khi không có quyền thông báo; trạng thái nhắc việc được giải thích trung thực.

Nếu tính năng nhắc việc thực sự cần quyền, UI phải hướng người dùng đến hành động phù hợp. Không ghi “đã bật nhắc” chỉ vì bản ghi nhắc đã lưu trong database.

### 3.2. Ví dụ Android 14: foreground service

Đối với ứng dụng target Android 14, tài liệu yêu cầu khai báo **loại foreground service phù hợp** và permission tương ứng cho trường hợp sử dụng thuộc phạm vi yêu cầu.

Thử những gì:

- Service có loại và permission phù hợp trong manifest không?
- Công việc thuộc loại nào; có thật sự nên dùng foreground service, hay phù hợp hơn với WorkManager?
- Lúc service bắt đầu, ứng dụng có đủ điều kiện theo quy định OS không?
- Service có xử lý trường hợp người dùng rút quyền, app xuống nền hoặc bị OS dừng không?

Tránh sửa lỗi bằng cách khai báo mọi loại foreground service hoặc lạm dụng một loại không đúng mục đích.

### 3.3. Ví dụ Android 15/16: edge-to-edge và Back

Với thay đổi **edge-to-edge**, vấn đề không chỉ là nền ảnh tràn đến mép màn hình. Những điểm cần xem:

- Thanh trạng thái/navigation bar có che nội dung hoặc nút xác nhận?
- Cửa sổ có xử lý **WindowInsets** đúng cho bàn phím và bàn phím nổi?
- Dialog, bottom sheet, màn hình camera, form và bộ chọn có thể thao tác không?
- Hỗ trợ điều hướng bằng **gesture** và **3 nút** có kết quả nhất quán về nghiệp vụ không?

Với **predictive back**, app không nên chặn mọi Back bằng xử lý key cũ. Cần dùng API điều hướng được nền tảng/AndroidX hỗ trợ và kiểm tra ca dữ liệu chưa lưu: Back phải quay về đúng nơi hoặc hỏi xác nhận theo chính sách sản phẩm.

### 3.4. Ví dụ Android 16/17: màn hình lớn

Ở các phiên bản mới, hệ thống có xu hướng yêu cầu ứng dụng **thích ứng với kích thước cửa sổ thật** thay vì dựa vào hạn chế hướng màn hình. Với một số điều kiện target và màn hình lớn, các hạn chế orientation/resizability có thể không được tôn trọng như trước.

Bởi vậy, một ứng dụng khóa dọc nhưng chỉ chạy thử trên điện thoại nhỏ **chưa đủ**. Mở trên tablet, gập/mở máy, kéo chia cửa sổ và đổi chiều: nội dung phải sắp xếp lại, không mất trạng thái và không để các thao tác quan trọng bị che. Đọc trang behavior changes của bản Android tương ứng để biết **ngoại lệ, phạm vi hiển thị và điều kiện target**.

## 4. Thiết bị Android khác nhau ở nhiều chiều, không chỉ OS

Hai điện thoại cùng API level có thể khác nhau đủ để phát sinh lỗi:

| Chiều khác biệt | Ví dụ | Rủi ro đối với ứng dụng |
| --- | --- | --- |
| **RAM/bộ nhớ** | Máy ít RAM, dung lượng gần đầy | Process death, lỗi lưu local, OOM, app khởi động chậm |
| **CPU/GPU/kiến trúc** | Cấu hình xử lý, driver, ABI khác nhau | Hiệu năng, ảnh/video, SDK native, binary hỗ trợ |
| **Màn hình/cửa sổ** | Nhỏ, dài, tablet, foldable, multi-window | Nội dung bị cắt, không thích ứng khi resize, touch target khó dùng |
| **Hệ thống điều hướng** | Gesture hoặc 3-button navigation | Back không đúng, nút Lưu bị che bởi system bar |
| **Bàn phím/cỡ chữ** | Gboard, bàn phím khác, font scale lớn | Form bị che, nội dung tràn, trạng thái nhập mất khi đổi cấu hình |
| **Camera/cảm biến** | Số ống kính, độ phân giải, tính năng camera khác | Chụp ảnh lỗi, tệp quá lớn, luồng permission khác |
| **Lưu trữ/tệp** | Scoped storage, URI do ứng dụng khác cung cấp | Quyền đọc URI hết hiệu lực, upload nền không tìm thấy tệp |
| **Mạng** | Wi-Fi, di động, roaming, metered, captive portal | Timeout, retry, gửi trùng, đồng bộ không đúng trạng thái |
| **Pin/chính sách nền** | Doze, App Standby, cài đặt tiết kiệm pin, OEM | Tác vụ bị trì hoãn, tiến trình bị dừng, không có lịch chính xác |
| **Dịch vụ cập nhật độc lập** | WebView, Google Play services, một số thành phần hệ thống | Khác biệt đăng nhập, web content, khả năng API ngoài mức OS thuần |
| **OEM và cấu hình bảo mật** | Giao diện/cài đặt của từng hãng | Kết quả cấp quyền và thao tác với hệ thống có thể khác |
| **Phụ kiện** | Bàn phím vật lý, bút, thiết bị Bluetooth | Focus, phím Back/Esc, input và kết nối thiết bị |

Không cần mua một máy cho **mọi** tổ hợp; phải chọn **thiết bị đại diện cho rủi ro quan trọng** của sản phẩm.

### 4.1. Đánh giá theo kích thước *cửa sổ ứng dụng*

Trên tablet hoặc foldable, kích thước **cửa sổ app** có thể thay đổi ngay khi thiết bị không thay đổi. Môi trường split-screen/multi-window có thể tạo ra một cửa sổ hẹp trên màn hình lớn. Do đó, bố cục thích ứng nên dựa trên **window size**, thay vì chỉ dựa vào nhãn “tablet” hoặc kích cỡ màn hình vật lý.

Các nhóm kích thước như compact, medium và expanded có ích để thiết kế các bố cục một/hai cột hoặc điều hướng phù hợp; nhưng chính nội dung và ràng buộc sử dụng mới quyết định ngưỡng bố cục của sản phẩm.

~~~mermaid
flowchart TD
    W["Cửa sổ ứng dụng hiện tại"] --> C{"Không gian khả dụng"}
    C -- "Hẹp" --> ONE["Bố cục một cột<br/>ưu tiên tác vụ chính"]
    C -- "Trung bình" --> FLEX["Bố cục thích ứng<br/>cho phép thêm ngữ cảnh"]
    C -- "Rộng" --> TWO["Bố cục nhiều vùng<br/>danh sách + chi tiết"]
    ONE --> STATE["Giữ state nghiệp vụ<br/>qua resize/fold/unfold"]
    FLEX --> STATE
    TWO --> STATE
~~~

Cùng một công việc đang soạn phải còn nội dung sau khi cửa sổ thu hẹp hoặc mở rộng; chỉ đổi cách bố trí.

## 5. Vòng đời Android và khả năng giữ trạng thái

Đánh giá theo nhiều thiết bị đòi phân biệt **configuration change**, **tác vụ rời nền**, **process death** và **người dùng chủ động đóng màn hình**.

| Cơ chế | Sống qua cấu hình thay đổi? | Sống qua system-initiated process death? | Dùng cho |
| --- | --- | --- | --- |
| State chỉ nằm trong biến của Activity/Composable | Không bảo đảm | Không | Hiệu ứng/biến tạm, có thể khởi tạo lại |
| **ViewModel** có scope thích hợp | Thường có | **Không** | State và tác vụ theo màn hình trong tiến trình |
| **rememberSaveable / SavedStateHandle** | Có, với dữ liệu hỗ trợ lưu | Có thể khôi phục trong điều kiện saved state còn hợp lệ | State UI nhỏ, ID, trường nhập cần phục hồi |
| **Database/tệp local** đã commit | Có | Có | Bản nháp, dữ liệu nghiệp vụ cần tồn tại lâu |
| **Backend** đã xác nhận | Không phụ thuộc vòng đời app | Không phụ thuộc vòng đời app | Dữ liệu cần đồng bộ nhiều thiết bị theo quyền truy cập |

**Giới hạn quan trọng:** SavedStateHandle/rememberSaveable không phải giải pháp sao lưu vĩnh viễn. Saved state phụ thuộc task stack và cơ chế khôi phục của hệ thống; người dùng chủ động xóa task, force-stop hoặc gỡ ứng dụng có ngữ nghĩa khác. Dữ liệu nghiệp vụ quan trọng phải được **lưu bền vững** đúng thiết kế.

### 5.1. Bốn thử nghiệm khác nhau, không gộp làm một

1. **Xoay màn hình/đổi cửa sổ:** kiểm tra tạo lại Activity/Compose UI và giữ state.
2. **Đổi ứng dụng rồi quay lại:** kiểm tra lifecycle pause/stop/resume, permission và network.
3. **Tiến trình bị OS kết thúc khi ở nền:** kiểm tra phục hồi state có thể lưu và dữ liệu đã commit.
4. **Người dùng chủ động bỏ task/gỡ app:** kiểm tra UX theo chính sách sản phẩm, không mặc định có thể phục hồi mọi thứ.

Chỉ dùng nút Back hoặc lệnh **force-stop** không phải là phép mô phỏng đầy đủ cho *system-initiated process death*. Cần chọn phương pháp kiểm thử có thể tái hiện đúng loại trạng thái mà ca nghiệm thu yêu cầu.

### 5.2. Ví dụ bản nháp quan trọng

**Given** nhân viên nhập ghi chú dài và bấm Lưu; **When** dữ liệu đã commit vào database local rồi tiến trình bị OS kết thúc; **Then** khi mở lại, bản ghi vẫn tồn tại và có trạng thái **PENDING** nếu chưa được máy chủ xác nhận.

**Given** nhân viên chỉ vừa gõ nội dung chưa bấm Lưu; **When** hệ thống tạo lại Activity; **Then** form phục hồi nội dung theo hợp đồng UX đã chọn. Nếu yêu cầu không mất dữ liệu chưa lưu, ứng dụng cần thiết kế auto-save hoặc state persistence rõ ràng, không trông cậy ngẫu nhiên vào ViewModel.

## 6. Quyền truy cập và bảo mật: luôn kiểm tra trạng thái thực

Khả năng sử dụng camera, ảnh, vị trí, Bluetooth, thông báo hoặc mạng cục bộ phụ thuộc Android API level, targetSdk, loại thao tác, trạng thái quyền hiện tại và đôi khi quyền riêng của người dùng.

### 6.1. Quy trình đánh giá quyền

1. Người dùng có đang thực hiện tác vụ **cần quyền** hay không?
2. Quyền có áp dụng trên **Android runtime** đang chạy không?
3. Đã khai báo phù hợp trong manifest chưa?
4. Có thể dùng **API hệ thống ít yêu cầu quyền hơn** (ví dụ photo picker) không?
5. Nếu cần runtime permission, tình huống chưa hỏi/cấp/từ chối/rút quyền được xử lý thế nào?
6. Khi quay lại app từ Settings hoặc ứng dụng khác, kiểm tra lại quyền ở thời điểm sử dụng.
7. Nếu không được cấp quyền, có cách thực hiện phần nghiệp vụ còn lại không?

**Một lần được cấp quyền không phải cam kết vĩnh viễn.** Tình trạng truy cập có thể thay đổi khi người dùng đổi Settings, khi hệ thống tự điều chỉnh quyền hoặc khi nguồn URI không còn hợp lệ.

### 6.2. Ví dụ Kotlin: kiểm tra quyền thông báo theo phiên bản

Mẫu minh họa dùng **Activity Result API** và AndroidX. Chỉ gọi **requestNotificationIfNeeded()** khi người dùng chủ động bật tính năng thông báo; cần khai báo POST_NOTIFICATIONS trong manifest cho trường hợp phù hợp.

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

class ReminderActivity : ComponentActivity() {

    private val notificationPermissionLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            onNotificationPermissionResolved(granted)
        }

    fun requestNotificationIfNeeded() {
        val notificationsEnabled =
            NotificationManagerCompat.from(this)
                .areNotificationsEnabled()

        if (notificationsEnabled) {
            onNotificationPermissionResolved(true)
            return
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val permission = Manifest.permission.POST_NOTIFICATIONS
            val granted = ContextCompat.checkSelfPermission(
                this,
                permission
            ) == PackageManager.PERMISSION_GRANTED

            if (granted) {
                // App-level settings có thể chặn thông báo;
                // xử lý trạng thái theo API kiểm tra thực tế.
                onNotificationPermissionResolved(false)
            } else {
                notificationPermissionLauncher.launch(permission)
            }
        } else {
            // Trên OS cũ, app không xin POST_NOTIFICATIONS
            // qua prompt runtime này; hướng dẫn kiểm tra Settings.
            onNotificationPermissionResolved(false)
        }
    }

    private fun onNotificationPermissionResolved(granted: Boolean) {
        // Cập nhật UI state; nếu cần hãy kiểm tra lại channel
        // và NotificationManagerCompat trước khi tuyên bố đã bật.
    }
}
~~~

**Giới hạn của ví dụ:** Chỉ minh họa nhánh theo API level, không phải implementation thông báo đầy đủ. Trong ứng dụng thật, phải xử lý **notification channel**, trường hợp người dùng đã từ chối nhiều lần, lời giải thích theo ngữ cảnh và trạng thái bị chặn ở cấp hệ thống/ứng dụng. Kết quả cấp quyền runtime không đủ để bảo đảm một thông báo cụ thể sẽ được hiển thị hoặc đúng giờ.

### 6.3. Bảo mật phiên và dữ liệu theo thiết bị

Kiểm tra trên thiết bị cũ/mới không chỉ là “đăng nhập được”. Hãy thử:

- Đổi tài khoản A → B trên cùng thiết bị: cache, local DB, file ảnh và outbox của A có bị B thấy hoặc gửi bằng token B không?
- Token hết hạn khi app ở nền: ứng dụng có lưu bản nháp và chuyển người dùng sang luồng xác thực phù hợp không?
- Thiết bị không có dịch vụ đăng nhập tùy chọn: có đường thay thế hợp lệ không?
- Ứng dụng yêu cầu xác thực sinh trắc học: có phương án dự phòng tương ứng với mức bảo mật không?
- Dữ liệu riêng tư trong log, crash report, ảnh preview hoặc backup có vượt chính sách không?

API Keystore và các thành phần bảo mật phải được dùng theo **phiên bản/hợp đồng hỗ trợ**; chỉ có một thiết bị Android mới không chứng minh mọi thiết bị còn hỗ trợ được cùng cách xử lý.

## 7. Lưu trữ ngoại tuyến và đồng bộ nền theo điều kiện thật

### 7.1. Nêu rõ ba trạng thái dữ liệu

~~~text
CHƯA LƯU
  Người dùng mới nhập, chưa có local commit.

ĐÃ LƯU TRÊN THIẾT BỊ / PENDING
  Transaction local thành công, chưa có xác nhận server.

ĐÃ ĐỒNG BỘ / SYNCED
  Backend đã xử lý và client ghi nhận xác nhận hợp lệ.
~~~

Nếu thiết bị mất mạng nhưng database local hoạt động, ứng dụng vẫn có thể hoàn thành **bước lưu cục bộ**. Ngược lại, nếu database hết dung lượng thì không được báo **“Đã lưu”** chỉ vì UI hiện bản ghi trong bộ nhớ.

### 7.2. Tác vụ nền bị trì hoãn là tình huống bình thường

WorkManager hỗ trợ công việc bền vững, điều kiện mạng/pin và retry. Tuy nhiên:

- Tác vụ định kỳ bằng **PeriodicWorkRequest** có **khoảng lặp tối thiểu 15 phút** và thời gian chạy thực tế còn phụ thuộc điều kiện hệ thống; nó **không phải bộ hẹn giờ chính xác**.
- **Doze/App Standby** và các hạn chế hệ thống có thể trì hoãn công việc.
- Expedited work cũng có điều kiện/quota; không biến mọi đồng bộ thành expedited chỉ để chạy nhanh.
- Foreground service có hạn chế riêng theo phiên bản Android; không dùng service kéo dài để né chính sách.
- OEM và cấu hình pin có thể tác động đến trải nghiệm; cần kiểm chứng và tránh khẳng định một lần thử đủ đại diện mọi máy.

Nếu chủ sản phẩm yêu cầu **“đồng bộ chính xác 5 phút một lần dù ứng dụng đóng”**, đó chưa phải một tiêu chí có thể cam kết bằng periodic WorkManager. Nên chuyển thành yêu cầu có thể quan sát: **“không mất bản ghi đã lưu; thử đồng bộ khi đang dùng app và khi có điều kiện hệ thống; hiển thị trạng thái chờ/lỗi; có nút thử lại phù hợp”**. Nếu nghiệp vụ thật sự cần thời gian chặt, phải đánh giá lại kiến trúc và API dành cho loại tác vụ đó.

### 7.3. Ma trận thử đồng bộ

| Trạng thái | Hành vi cần xác nhận |
| --- | --- |
| Online, app foreground | Lưu local và gửi được; trạng thái chỉ đổi sau xác nhận |
| Offline, app foreground | Lưu local; outbox PENDING; không xoá nội dung |
| Offline, rời app | Outbox vẫn bền vững; không cần app hiển thị spinner vô hạn |
| Mạng trở lại, OS cho phép chạy | Công việc thử lại theo policy; server không tạo trùng |
| OS trì hoãn background job | Không báo SYNCED sai; khi mở lại còn thấy bản nháp |
| Server đã ghi nhưng response mất | Retry cùng request ID/idempotency; không tạo bản ghi mới |
| Đổi tài khoản | Không gửi outbox A bằng token B |
| Thay phiên bản ứng dụng | Migration không làm mất outbox, request ID và trạng thái |

Các ca này cần được kiểm tra trên nhiều phiên bản Android nếu chính sách background/permission có thể ảnh hưởng luồng.

## 8. Hiệu năng và khả năng tiếp cận thay đổi theo thiết bị

Ứng dụng có thể đúng về nghiệp vụ nhưng không dùng được trên máy yếu hoặc cửa sổ nhỏ.

### 8.1. Nhóm chỉ số cần đo

| Chỉ số | Cách ghi nhận | Phạm vi cần so sánh |
| --- | --- | --- |
| Khởi động | Thời gian từ mở app đến màn hình tương tác được, theo phương pháp đo nhất quán | Máy yếu/mạnh, cold/warm start, OS |
| Render/UI | Frame giật, thao tác cuộn, latency nhập | Màn hình kích cỡ khác, dữ liệu dài |
| Bộ nhớ | Đỉnh sử dụng, tăng theo phiên, OOM/crash | Máy ít RAM, ảnh lớn, đa nhiệm |
| Dữ liệu | Thời gian local commit, dung lượng lưu, tốc độ đọc | Dữ liệu lớn, gần hết dung lượng |
| Năng lượng | Mức tiêu hao trong kịch bản thực tế, thời gian nền | Điện thoại và cấu hình pin khác nhau |
| Camera/file | Thời gian xử lý ảnh và tỷ lệ lỗi | Độ phân giải, nhà sản xuất, kích cỡ ảnh |
| Khả năng tiếp cận | Focus, nhãn, cỡ chữ, điều hướng thay thế | Font scale lớn, TalkBack, bàn phím ngoài |

Không đặt một ngưỡng hiệu năng cho toàn bộ thiết bị khi chưa có dữ liệu thực tế. **Đặt ngưỡng theo phân khúc thiết bị được hỗ trợ** và nêu công cụ/phương pháp đo.

### 8.2. Kiểm thử nội dung linh hoạt

- Đặt **font scale lớn** và xác nhận biểu mẫu/nút không bị che; nội dung không bị cắt mất ý nghĩa.
- Bật **TalkBack** để thử thứ tự đọc, tên nút, thông báo lỗi và chuyển focus.
- Đổi **ngôn ngữ**, kể cả chuỗi dài; nếu sản phẩm hỗ trợ ngôn ngữ viết từ phải sang trái, kiểm tra RTL.
- Dùng **điều hướng 3 nút và gesture**, kể cả màn hình có bottom navigation hoặc sheet.
- Dùng **bàn phím vật lý**, split-screen hoặc tablet; không để hành động chỉ dùng được bằng thao tác chạm một vị trí cố định.

Chỉ chụp screenshot để so pixel không phát hiện được việc TalkBack đọc sai nhãn hoặc Back đóng nhầm màn hình.

## 9. Thiết kế ma trận kiểm thử theo rủi ro

Không thể kiểm thử tất cả tổ hợp:

~~~text
OS × targetSdk × OEM × RAM × kích cỡ cửa sổ
   × quyền × mạng × pin × trạng thái phiên × phiên bản app
~~~

Nếu mỗi chiều có ba giá trị, 10 chiều sẽ tạo **3^10 = 59.049** tổ hợp, chưa tính dữ liệu nghiệp vụ. Vì vậy dùng **ma trận đại diện** kết hợp kịch bản trọng yếu, coverage theo cặp và dữ liệu sử dụng thực tế.

### 9.1. Chọn các chiều tối thiểu

1. **Android API runtime:** mức thấp nhất còn hỗ trợ, một mức phổ biến theo dữ liệu người dùng, một mức mới cần xác nhận.
2. **Cặp runtime–target:** bản ứng dụng hiện hành và bản target mới nếu đang nâng.
3. **Thiết bị:** máy cấu hình thấp, máy điển hình, màn hình lớn/foldable nếu thuộc phạm vi hỗ trợ.
4. **Cửa sổ:** portrait, landscape, multi-window, gập/mở nếu thiết bị hỗ trợ.
5. **Quyền:** chưa hỏi, đã cấp, bị từ chối, bị thu hồi.
6. **Kết nối:** bình thường, chậm, mất mạng, mạng trở lại sau một request không rõ kết quả.
7. **Vòng đời:** đang mở, đi nền, Activity bị tái tạo, system process death.
8. **Dữ liệu/phiên:** mới cài, nâng từ bản cũ, tài khoản A/B, local queue có dữ liệu.

### 9.2. Ví dụ ma trận thiết bị đại diện

Bảng này **là kế hoạch minh họa**, không phải thông số người dùng thật. Dự án cần thay API level và mẫu máy bằng dải đang hỗ trợ.

| Nhóm thử | OS/API minh họa | Thiết bị / cửa sổ | Ưu tiên chức năng |
| --- | --- | --- | --- |
| **M1 — tối thiểu** | Mức Android thấp nhất dự án còn hỗ trợ | Điện thoại nhỏ, RAM thấp | Cài/mở app, API availability, lưu local, ảnh, crash |
| **M2 — phổ biến** | Một API chiếm tỷ trọng cao trong thống kê của sản phẩm | Điện thoại phổ thông | Toàn bộ smoke test và luồng nghiệp vụ cốt lõi |
| **M3 — hệ mới** | API mới đang cần xác nhận hoặc nâng target | Điện thoại tiêu chuẩn | Permission, navigation, behavior changes, background |
| **M4 — cùng OS, OEM khác** | Trùng hoặc gần M2 | Thiết bị hãng khác | Camera, quyền, battery settings, notifications |
| **M5 — tablet** | Một API được hỗ trợ | Cửa sổ lớn, multi-window | Bố cục, insets, focus, quay lại |
| **M6 — foldable** | Một API được hỗ trợ | Gập/mở, cửa sổ thay đổi | State qua resize, bố cục, camera/file picker |
| **M7 — thiết bị dịch vụ tùy chọn thiếu** | Một API được hỗ trợ | Thiết bị không có một dịch vụ bên thứ ba | Login/SDK có fallback và thông báo phù hợp |
| **M8 — phiên bản nâng cấp** | API đã hỗ trợ | Cài bản cũ, có dữ liệu, nâng sang bản mới | Migration database, session và outbox |

**Không nhất thiết mọi chức năng chạy trên cả M1–M8.** Lỗi nghiệp vụ chung có thể kiểm tra sâu ở M2; ca quyền/OS chạy trọng điểm M1/M3; layout chạy sâu ở M5/M6; dữ liệu nâng cấp chạy M8. Tuy nhiên, luồng cốt lõi phải có mức bao phủ đại diện trong toàn dải hỗ trợ.

### 9.3. Ưu tiên theo rủi ro

Có thể dùng công thức ước lượng đơn giản:

~~~text
Ưu tiên kiểm thử =
  Mức ảnh hưởng nếu lỗi
  × Khả năng lỗi xảy ra
  × Mức thiếu bằng chứng hiện tại
~~~

Đây là **heuristic để sắp xếp**, không phải thước đo khoa học tự động; thang điểm và trọng số do nhóm xác định. Ví dụ:

- **Mất dữ liệu/offline, lộ tài khoản, lỗi thanh toán, lỗi bảo mật:** ưu tiên cao dù ít thiết bị bị ảnh hưởng.
- **Lỗi permission sau nâng target:** ưu tiên cao vì dễ phát sinh ở nhiều người dùng cùng lúc.
- **Lỗi cắt chữ ở một kích cỡ cửa sổ hiếm gặp:** mức ưu tiên tùy ảnh hưởng truy cập/tính năng.
- **Màu nền hơi khác do OEM:** có thể ít cấp bách nếu không ảnh hưởng nhận diện hoặc khả năng tiếp cận.

## 10. Quy trình kiểm thử theo vòng đời phát triển

### 10.1. Trước khi thay targetSdk hoặc nâng SDK

- Ghi baseline phiên bản ứng dụng, minSdk, compileSdk, targetSdk, dependency và build tools.
- Liệt kê thay đổi **all apps** của Android runtime đang nhắm đến và thay đổi **target-specific**.
- Xác định tính năng nào bị ảnh hưởng; tạo ca kiểm thử trước khi sửa code.
- Chụp kết quả hiện tại trên thiết bị đại diện, bao gồm điều kiện mạng, quyền và dữ liệu.
- Chọn bộ thử smoke và regression; phân công người chịu trách nhiệm Android/QA/Backend.

### 10.2. Trong quá trình đổi mã

- Thay đổi theo nhóm chức năng có giới hạn, ví dụ permission hoặc điều hướng.
- Dùng API tương thích và kiểm tra runtime availability nếu ứng dụng hỗ trợ OS cũ.
- Chạy unit tests cho quy tắc nghiệp vụ, integration tests cho lưu dữ liệu và instrumented/UI tests cho hành vi hệ thống.
- Ghi lỗi kèm môi trường tái hiện, tránh kết luận chỉ từ log trên một emulator.
- Kiểm tra fallback và đường hủy; ứng dụng vẫn phải sử dụng được khi người dùng từ chối quyền.

### 10.3. Trước phát hành

- Chạy smoke test trên **minSdk**, nhóm OS phổ biến và OS mới nhất **trong phạm vi hỗ trợ đã chốt**.
- Chạy ma trận quyền, vòng đời, mất mạng, đổi tài khoản, migration dữ liệu và cửa sổ khác kích thước.
- Xác nhận release build, signing, cấu hình permission, manifest, thư viện native và ABI hỗ trợ.
- Ghi **những tổ hợp không thử** và mức rủi ro còn lại.
- Lập kế hoạch theo dõi crash/ANR và khả năng chặn/khắc phục tính năng nếu phát hành có sự cố.

~~~mermaid
flowchart TB
    REQ["Yêu cầu và mức OS hỗ trợ"] --> CHG["Đọc behavior changes / dependency notes"]
    CHG --> RISK["Chấm rủi ro và chọn ma trận thiết bị"]
    RISK --> AUTO["Unit + integration + UI automation"]
    AUTO --> REAL["Emulator + thiết bị thật theo ca"]
    REAL --> GATE{"Tiêu chí nghiệm thu đạt?"}
    GATE -- "Chưa" --> FIX["Khoanh vùng OS/target/device<br/>sửa và thử lại ca liên quan"]
    FIX --> AUTO
    GATE -- "Đạt" --> RELEASE["Phát hành từng bước + telemetry"]
    RELEASE --> OBSERVE["Theo dõi theo phiên bản OS/thiết bị"]
~~~

## 11. Dùng công cụ Android để tìm nguyên nhân khác biệt

### 11.1. Android Emulator và cấu hình AVD

Android Emulator thích hợp để tái hiện có kiểm soát:

- Chọn nhiều **system image** theo API level.
- Thử màn hình nhỏ, tablet, foldable và các tư thế gập (nếu image/device profile hỗ trợ).
- Giới hạn hoặc thay đổi mạng, cấu hình, orientation, ngôn ngữ.
- Tạo môi trường sạch để kiểm thử onboarding/quyền lần đầu.
- Lặp lại ca hồi quy trên cùng cấu hình để so before/after.

Tuy nhiên, emulator **không thay thế thiết bị thật** cho camera, GPU/driver, cảm biến, quyền OEM, pin, độ trễ I/O và một số tương tác với thành phần hệ thống.

### 11.2. Thiết bị thật và device farm

Dùng thiết bị thật cho:

- Máy RAM thấp và storage gần đầy.
- Các OEM/phiên bản ảnh hưởng đáng kể tới người dùng.
- Camera, lựa chọn ảnh, vị trí/Bluetooth, WebView, thông báo.
- Thử gập/mở, bàn phím và màn hình lớn.
- Đo hiệu năng, ANR, hành vi pin và nền trên thiết bị mục tiêu.

Khi đội không có đủ phần cứng, có thể cân nhắc **Firebase Test Lab hoặc dịch vụ device farm tương đương**. Cần đọc điều kiện hỗ trợ của nhà cung cấp; một thiết bị từ xa vẫn không thay thế mọi trường hợp ngoại vi/phụ kiện cụ thể.

### 11.3. ADB để ghi môi trường và hỗ trợ tái hiện

Các lệnh minh họa chạy trên thiết bị debug đã được phép kết nối:

~~~bash
# Xem Android API và tên phiên bản trên thiết bị.
adb shell getprop ro.build.version.sdk
adb shell getprop ro.build.version.release

# Liệt kê thiết bị đang kết nối.
adb devices

# Theo dõi log để khoanh vùng thời điểm phát sinh lỗi.
adb logcat

# Xem trạng thái Activity/task theo nhu cầu điều tra.
adb shell dumpsys activity activities
~~~

**Chú ý:** Kết quả logcat/dumpsys có thể rất dài và chứa dữ liệu nhạy cảm. Khi chia sẻ báo cáo lỗi, chỉ giữ đoạn cần thiết và loại bỏ token, email, nội dung người dùng hoặc ID nhạy cảm.

### 11.4. Android Compatibility Framework

Android có **App Compatibility Changes** cho phép bật/tắt có điều kiện **một số thay đổi hành vi** nhằm kiểm tra nguồn gốc lỗi. Tính năng này phụ thuộc OS, chế độ debug và giới hạn bảo mật; không phải thay đổi nào cũng có thể toggle.

Ví dụ cú pháp tài liệu chính thức:

~~~bash
# Chỉ dùng với change và package đã xác định.
adb shell am compat enable CHANGE_ID com.example.fieldreport

# Tắt để đối chiếu, khi môi trường cho phép.
adb shell am compat disable CHANGE_ID com.example.fieldreport

# Gỡ override sau khi thử nghiệm.
adb shell am compat reset CHANGE_ID com.example.fieldreport
~~~

Các lệnh trên là **ví dụ**, không có CHANGE_ID có thật và không nhằm chạy nguyên văn. Bật/tắt compat change có thể khiến app bị kill để áp dụng override. Khi kiểm thử xong cần reset rồi thử ở **trạng thái mặc định của hệ thống**; không được coi compat toggle là cách sửa lỗi production hoặc là cơ chế bảo đảm thay đổi sẽ luôn bật/tắt được.

### 11.5. Log, debugger, profiler và test report

Kết hợp các nguồn bằng chứng:

- **Logcat:** stack trace, event, lỗi quyền, thời điểm lifecycle/worker.
- **Android Studio Debugger:** state, call stack, điều kiện lỗi.
- **Profiler và traces:** CPU, memory, frame/jank, I/O.
- **Database Inspector** khi hỗ trợ: xác minh bản ghi local/outbox và trạng thái.
- **Test report:** test case, thiết bị/emulator, API level, phiên bản app, kết quả.
- **Telemetry sau release:** crash/ANR và lỗi nghiệp vụ theo OS/thiết bị, tránh chỉ xem số tổng.

Không log toàn bộ access token, URI nhạy cảm hoặc nội dung ảnh chỉ để debug.

## 12. Kiểm thử tự động và kiểm thử thủ công nên bổ trợ nhau

| Cấp kiểm thử | Cái gì nên tự động? | Giới hạn |
| --- | --- | --- |
| **Unit** | Validation, ánh xạ lỗi, chọn chính sách sync, logic trạng thái | Không chứng minh behavior của Android runtime |
| **Integration** | DB transaction, repository, idempotency contract, migration schema | Có thể cần backend giả/test server và storage thật |
| **Instrumented UI** | Quyền, điều hướng, vòng đời màn hình, nhập liệu, ảnh trong môi trường phù hợp | Dễ nhiễu bởi thời gian, animation, trạng thái thiết bị |
| **Screenshot/layout** | Cắt tràn, bố cục theo cửa sổ và theme | Không chứng minh TalkBack hoặc thao tác thực sự sử dụng được |
| **Thiết bị thật/manual** | Cảm giác thao tác, camera, OEM, phụ kiện, pin | Chi phí cao và cần quy trình lặp |
| **Beta/staged rollout** | Lỗi trên tập người dùng/thiết bị rộng hơn trong điều kiện thật | Không được dùng làm thay thế cho test dữ liệu và bảo mật trước release |

### 12.1. Làm cho UI tests có thể lặp lại

- Cấp/thu hồi quyền bằng **cơ chế được hỗ trợ trong môi trường test**; không phụ thuộc trạng thái từ lần thử trước.
- Dùng account và dữ liệu test riêng; có bước setup/teardown rõ.
- Kiểm soát thời gian và mạng bằng test doubles hoặc công cụ test phù hợp khi muốn kiểm thử logic retry.
- Không dùng **sleep cố định** rồi giả định worker đã chạy; chờ trạng thái/sự kiện có thể quan sát.
- Khi test phụ thuộc OS, ghi cặp API level và targetSdk.
- Với thử nghiệm background, không biến kiểm thử “worker có chạy trong 5 giây” thành tiêu chí đúng/sai về bản chất scheduler.

Một test thất bại ngẫu nhiên không nên được “sửa” bằng việc tăng delay vô hạn. Tìm nguyên nhân race condition, dữ liệu test chưa sạch hoặc phụ thuộc thời gian hệ thống.

## 13. Trường hợp xuyên suốt: ứng dụng biên bản tại hiện trường

**Tình huống minh họa:** Một đội phát triển ứng dụng Android cho nhân viên kiểm tra thiết bị. Tính năng chính gồm chụp/chọn ảnh, nhập nhận xét, lưu offline, đồng bộ và nhận thông báo khi có công việc mới. Ứng dụng hỗ trợ nhiều phiên bản Android và có cả điện thoại phổ thông lẫn tablet.

### 13.1. Tiêu chí nghiệp vụ trước khi xét thiết bị

1. Biên bản được báo **“Đã lưu trên thiết bị”** chỉ khi local transaction thành công.
2. Ảnh đã gắn vào biên bản phải còn truy cập được khi upload về sau, theo chính sách quyền/tệp phù hợp.
3. Mất mạng không làm mất bản ghi đã lưu; trạng thái đồng bộ **PENDING** phải rõ.
4. Retry sau timeout không tạo bản ghi trùng nếu backend đã xử lý; cần request ID ổn định và hợp đồng idempotency.
5. Người dùng không cấp quyền thông báo vẫn xem/tạo biên bản; chỉ tính năng thông báo bị ảnh hưởng.
6. Cửa sổ tablet/điện thoại đều có thể nhập, xem ảnh và lưu dữ liệu.
7. Đổi tài khoản không làm người B thấy dữ liệu riêng của người A.

### 13.2. Bộ test tình huống

| Mã | Điều kiện | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| **F01** | Android runtime thấp nhất còn hỗ trợ | Mở app, tạo biên bản | Không gọi API không khả dụng; lưu thành công |
| **F02** | Android 13+, quyền thông báo từ chối | Bật nhắc việc rồi từ chối quyền | UI phản ánh trạng thái; vẫn tạo biên bản được |
| **F03** | Target mới có thay đổi edge-to-edge | Mở form với bàn phím và điều hướng gesture | Nút Lưu/tên trường không bị system bar che |
| **F04** | Tablet/foldable, resize | Đang nhập form rồi đổi kích cỡ cửa sổ | Không mất dữ liệu, không đè hai panel |
| **F05** | Máy ít RAM, app đi nền | Lưu local rồi trở lại sau khi tiến trình bị OS kết thúc | Mở lại thấy bản ghi đã commit |
| **F06** | Chọn ảnh rồi đóng app | Thử upload sau khi mở lại | Tệp bền vững theo chính sách còn đọc được |
| **F07** | Offline → online | Lưu biên bản, đóng/mở app, có mạng lại | Outbox còn; gửi được khi có điều kiện; nhãn đúng |
| **F08** | Server xử lý request nhưng phản hồi timeout | Retry outbox | Không tạo biên bản trùng |
| **F09** | Android 14+ target/FGS áp dụng | Chạy tác vụ thuộc loại service liên quan | Loại/permission phù hợp, không crash do khai báo sai |
| **F10** | Tài khoản A → B | Đăng xuất rồi đăng nhập B | Cache/outbox của A không lộ hoặc gửi bằng token B |
| **F11** | Cỡ chữ lớn, TalkBack | Đi qua form và báo lỗi | Nội dung đọc được, focus đúng, thao tác vẫn hoàn tất |
| **F12** | Storage gần đầy | Thử lưu dữ liệu | Khi commit lỗi, không báo “Đã lưu” |
| **F13** | OS trì hoãn WorkManager | Để app nền lâu, mở lại | Vẫn thấy dữ liệu local PENDING, không hứa chạy đúng giờ |

Đây là **danh sách ứng viên**, không có nghĩa tất cả ca áp dụng cho mọi ứng dụng. Nếu sản phẩm không dùng foreground service, F09 không phải ca bắt buộc; nhưng nhóm vẫn phải kiểm tra tác vụ nền mà sản phẩm thực sự dùng.

### 13.3. Vì sao chỉ kiểm tra bằng emulator là chưa đủ?

Emulator giúp tái hiện OS và màn hình có kiểm soát. Nhưng F05, F06, F09, F11, F13 còn phụ thuộc **RAM, file provider, quyền, cảm giác thao tác và chính sách thiết bị thực**. Ít nhất những luồng rủi ro cao phải được thử trên thiết bị đại diện, ghi rõ số phiên bản và môi trường.

## 14. Phân tích một lỗi có điều kiện: cùng app nhưng tablet bị che nút

**Báo cáo lỗi:** “Bản Android mới vẫn chạy tốt trên điện thoại, nhưng trên tablet nút Lưu bị che sau khi người dùng mở bàn phím”.

Đừng kết luận ngay “Android mới có bug” hoặc “tablet không được hỗ trợ”. Các bước phân tích:

1. **Thu thập thông tin:** app version, targetSdk, Android runtime, model/tablet, kích cỡ cửa sổ, chế độ điều hướng, bàn phím, font scale.
2. **Tái hiện trên cùng phiên bản:** chạy cùng form ở điện thoại và tablet; xác định khác biệt theo window size hay theo runtime.
3. **Thử đổi từng biến:** cùng tablet đổi chế độ đa cửa sổ; cùng runtime đổi target build; cùng target đổi thiết bị/cửa sổ.
4. **Đọc behavior changes:** kiểm tra edge-to-edge, WindowInsets, giới hạn resizability tương ứng.
5. **Quan sát layout:** nút có đang nằm dưới IME/system bar? Scaffold/Compose Views có sử dụng insets đúng không?
6. **Sửa nguyên nhân:** xử lý window insets, khả năng cuộn, bố cục thích ứng và state; tránh thêm padding số cố định chỉ hợp một máy.
7. **Hồi quy:** kiểm tra máy nhỏ + tablet, gesture + 3 nút, bàn phím ẩn/hiện, cỡ chữ lớn, resize.
8. **Ghi kết quả:** so sánh trước/sau và bổ sung test cho ranh giới kích cỡ phát sinh lỗi.

Lỗi chỉ xuất hiện trên một thiết bị không có nghĩa code nên chứa điều kiện theo **tên hãng**. Ưu tiên điều kiện **theo khả năng API, cửa sổ hoặc trạng thái hệ thống thực tế**; chỉ dùng workaround theo thiết bị khi có bằng chứng và phạm vi rõ.

## 15. Đo mức độ bao phủ và theo dõi sau phát hành

### 15.1. Chỉ số kỹ thuật trước release

- **Tỷ lệ ca bắt buộc đạt** theo từng nhóm chức năng và dải OS được hỗ trợ.
- **Các tổ hợp OS/thiết bị quan trọng đã thử** và các tổ hợp chưa có bằng chứng.
- **Số lỗi gây crash/ANR hoặc mất dữ liệu** còn mở ở luồng cốt lõi.
- **Thời gian phục hồi** sau mất mạng, process death và lỗi đăng nhập.
- **Các permission và behavior changes** đã có ca nghiệm thu tương ứng.
- **Khả năng đọc dữ liệu sau nâng phiên bản** và tính an toàn của database migration.

Một số phần trăm pass không chứng minh bản build an toàn nếu ca mất dữ liệu chưa được chạy. Báo cáo nên giữ **danh sách rủi ro còn lại và điều kiện chấp nhận**.

### 15.2. Chỉ số sau release

Phân nhóm crash/ANR, tỷ lệ đăng nhập, thành công lưu dữ liệu, thời gian đồng bộ, quyền bị từ chối và lỗi media theo:

- Phiên bản ứng dụng và cấu hình **target** được phát hành.
- Android API/OS runtime.
- Nhóm model/OEM và cấu hình thiết bị khi dữ liệu đủ đáng tin.
- Kích cỡ cửa sổ hoặc nhóm form factor nếu có đo phù hợp.
- Đường thao tác người dùng và kiểu lỗi, không thu thập dữ liệu bí mật.

Cần cân nhắc **mẫu số**: 50 crash trên 10.000 phiên và 5 crash trên 20 phiên có mức rủi ro khác nhau. Không quyết định ưu tiên chỉ dựa vào số crash tuyệt đối.

### 15.3. Triển khai từng bước và khắc phục

Nếu sử dụng staged rollout/track thử nghiệm:

1. Phát hành cho nhóm kiểm thử phù hợp trước.
2. Theo dõi tác động theo OS/device và nhóm tính năng.
3. Nếu phát hiện lỗi nghiêm trọng, dùng cơ chế phân phối/phát hành để hạn chế phạm vi, sửa hoặc cập nhật theo quy trình.
4. Lưu ý bản app mới có thể đã **migrate database** trên thiết bị; không mặc định việc đưa binary cũ trở lại sẽ đọc được dữ liệu mới.
5. Ghi lại nguyên nhân, điều kiện ảnh hưởng và thêm trường hợp vào ma trận hồi quy.

Với ứng dụng chứa dữ liệu ngoại tuyến quan trọng, **khả năng khôi phục dữ liệu và tương thích schema** phải được thiết kế trước khi tăng phiên bản release.

## 16. Bài tập thực hành và tự đối chiếu

### 16.1. Đề bài

Một đội có ứng dụng kiểm kho Android dùng Kotlin và một số SDK camera/đồng bộ. Ứng dụng:

- Hỗ trợ Android API 29 trở lên (theo giả định của **bài tập**, không phải cấu hình của một dự án thật).
- Đang build bằng compileSdk 35 và targetSdk 34.
- Dự định nâng compileSdk và targetSdk lên 36.
- Người dùng tạo phiếu offline, đính kèm ảnh, đăng nhập qua tài khoản tổ chức; dữ liệu phải tồn tại khi app bị hệ điều hành dừng.
- Chạy chủ yếu trên điện thoại phổ thông, một số tablet và thiết bị cấu hình thấp.
- Chủ sản phẩm yêu cầu “chỉ cần kiểm thử trên máy Android 16 mới nhất; WorkManager sẽ đồng bộ đúng mỗi 5 phút”.

**Các nhiệm vụ:**

1. Giải thích vì sao yêu cầu kiểm thử một máy Android 16 là không đủ; nêu ít nhất **sáu chiều** cần xét trong ma trận.
2. Phân biệt vai trò compileSdk, targetSdk, minSdk và Android runtime trong tình huống này.
3. Chọn ít nhất **bốn cấu hình thiết bị/OS** làm đại diện, giải thích lý do.
4. Nêu **ba thay đổi hành vi** có liên quan khi app chuyển target 34 → 36, chỉ rõ nhóm tài liệu chính thức cần đọc để xác nhận điều kiện.
5. Viết **năm ca kiểm thử có Given/When/Then** gồm: permission, edge-to-edge/back, offline/process death, ảnh và đồng bộ.
6. Chỉ ra vì sao **PeriodicWorkRequest 5 phút** không phù hợp với yêu cầu; đề xuất tiêu chí thay thế.
7. Đề xuất cấu trúc báo cáo lỗi giúp kỹ sư phân biệt lỗi do OS, target, thiết bị hay nghiệp vụ.

### 16.2. Câu hỏi suy luận thêm

Một nhân viên chọn ảnh, bấm Lưu rồi rời ứng dụng. Trên máy cấu hình thấp, tiến trình bị OS kết thúc. Khi mở lại, bản ghi vẫn còn nhưng ảnh mất quyền đọc; upload báo lỗi.

Hãy mô tả:

- Phần nào liên quan **quyền URI/vòng đời tệp**, phần nào liên quan **process death**?
- Vì sao chỉ sửa WorkManager để chạy sớm hơn không đảm bảo khắc phục?
- Có thể thiết kế lưu bản sao ảnh bền vững và outbox như thế nào?
- Cần test lại ở những điều kiện nào trước khi kết luận đã sửa xong?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1–3. Ma trận:** Bao gồm API thấp nhất, API phổ biến, Android 15/16 với target khác nhau, máy RAM thấp, tablet, cửa sổ thay đổi, quyền/mạng/vòng đời và dữ liệu nâng cấp. Build compileSdk 36 không có nghĩa API 36 tồn tại trên máy API 29; cần gate hoặc API tương thích. Nên kiểm thử target 34 và 36 trên môi trường có liên quan để cô lập behavior changes.

**4. Các nhóm thay đổi:** Android 15 có edge-to-edge khi target API 35, Android 16 có những thay đổi hướng tới target API 36 như predictive back và cách xử lý edge-to-edge; thiết bị màn hình lớn cần kiểm chứng khả năng thay đổi kích cỡ/hướng theo điều kiện docs. Tác vụ nền, thông báo và quyền cần đọc thêm tài liệu “all apps” cùng behavior changes target-specific, không suy luận một thay đổi áp dụng cho mọi máy.

**5. Ca test mẫu:**

- **Given** thiết bị Android có runtime permission thông báo chưa cấp, **When** người dùng yêu cầu bật nhắc việc rồi từ chối, **Then** ứng dụng phản ánh việc chưa bật mà vẫn lưu được biên bản.
- **Given** bản build target 36 trên Android 16, **When** người dùng vuốt Back từ form chưa lưu, **Then** luồng điều hướng/nhắc xác nhận thực thi đúng thiết kế.
- **Given** bản nháp đã commit local offline, **When** hệ thống kết thúc tiến trình và app được mở lại, **Then** bản nháp vẫn tồn tại với trạng thái chờ đồng bộ.
- **Given** người dùng chọn ảnh cho biên bản rồi app bị dừng, **When** đồng bộ sau đó thử đọc tệp, **Then** bản sao/URI còn hợp lệ theo chính sách thiết kế.
- **Given** server đã nhận yêu cầu nhưng phản hồi mất, **When** outbox retry, **Then** server không tạo dữ liệu trùng nếu có hợp đồng idempotency đúng.

**6. WorkManager:** PeriodicWorkRequest có khoảng lặp tối thiểu 15 phút và không bảo đảm thời điểm thực thi chính xác; cần lưu bền vững, retry khi OS cho phép, trạng thái chờ rõ, thử lại khi foreground và đánh giá yêu cầu thời gian thực theo loại tác vụ.

**7. Báo cáo lỗi:** app/build/target, Android runtime, model/OEM/RAM, cỡ cửa sổ, quyền, mạng, pin, bước tái hiện, kết quả kỳ vọng/thực tế, log an toàn và ảnh/chứng cứ đã lọc dữ liệu nhạy cảm.

**Tình huống ảnh:** Có thể bản ghi đã commit local nhưng URI tạm từ picker không còn dùng được sau khi app bị kết thúc. Cần lưu tệp hoặc quyền theo API hợp lệ trước khi xác nhận tác vụ có thể upload về sau; ghi metadata và outbox trong quy trình nhất quán. Test máy RAM thấp, mất mạng, app bị dừng, quyền bị rút, đổi tài khoản và retry. Sửa lịch chạy nền mà không đảm bảo truy cập tệp sẽ chỉ làm lỗi xảy ra sớm hơn.

</details>

## 17. Checklist đánh giá Android đa phiên bản và đa thiết bị

- [ ] Có danh sách Android API runtime, **minSdk/compileSdk/targetSdk** và phiên bản app đang thử.
- [ ] Đã đọc **behavior changes cho mọi app** và **theo target** của các Android liên quan.
- [ ] Có ma trận OS/target/thiết bị/cửa sổ/quyền/mạng/vòng đời dựa trên rủi ro.
- [ ] Có thiết bị đại diện **API thấp nhất, nhóm phổ biến và OS mới cần kiểm chứng**.
- [ ] Với tablet/foldable, bố cục dựa trên **kích thước cửa sổ**, giữ state khi resize.
- [ ] Đã thử edge-to-edge, insets, Back gesture/3 nút, bàn phím và cỡ chữ lớn.
- [ ] Permission được kiểm tra lúc dùng; ca từ chối/rút quyền có đường phục hồi.
- [ ] Dữ liệu nghiệp vụ đã commit được đọc lại sau process death, không phụ thuộc ViewModel.
- [ ] Ảnh/URI/file có cơ chế lưu và quyền phù hợp nếu cần upload về sau.
- [ ] WorkManager/foreground service được dùng đúng loại tác vụ và giới hạn OS.
- [ ] Không cam kết đồng bộ nền chính xác mỗi vài phút nếu hệ thống không bảo đảm.
- [ ] Đã thử offline, timeout sau server commit, idempotency và đổi tài khoản.
- [ ] Đã chạy unit/integration/UI test và các ca trọng yếu trên **thiết bị thật**.
- [ ] Báo cáo lỗi có OS, targetSdk, app version, OEM, tài nguyên, quyền và điều kiện tái hiện.
- [ ] Có baseline, tiêu chí phát hành, theo dõi crash/ANR và kế hoạch xử lý khi migration gặp lỗi.

## Tài liệu tham khảo chính thức

Các trang dưới đây nên được đọc lại khi dự án nâng Android SDK hoặc bổ sung thiết bị. Ví dụ phiên bản trong bài chỉ nhằm minh họa, **không phải cam kết một chính sách không bao giờ thay đổi**.

1. [Android Developers — Platform releases and changes](https://developer.android.com/about/versions).
2. [Android 13 — Features and changes](https://developer.android.com/about/versions/13/summary).
3. [Android 14 — Foreground service types are required](https://developer.android.com/about/versions/14/changes/fgs-types-required).
4. [Android 15 — Behavior changes for apps targeting Android 15](https://developer.android.com/about/versions/15/behavior-changes-15).
5. [Android 16 — Behavior changes affecting all apps](https://developer.android.com/about/versions/16/behavior-changes-all).
6. [Android 16 — Behavior changes for apps targeting Android 16](https://developer.android.com/about/versions/16/behavior-changes-16).
7. [Android 17 — Behavior changes affecting all apps](https://developer.android.com/about/versions/17/behavior-changes-all).
8. [Android 17 — Behavior changes for apps targeting Android 17](https://developer.android.com/about/versions/17/behavior-changes-17).
9. [Android Developers — Test and debug compatibility framework changes](https://developer.android.com/guide/app-compatibility/test-debug).
10. [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
11. [Android Developers — Adaptive apps](https://developer.android.com/develop/adaptive-apps/guides/get-started-with-adaptive-apps).
12. [Android Developers — Test different screen sizes](https://developer.android.com/training/testing/different-screens/tools).
13. [Android Developers — Android build-managed devices](https://developer.android.com/studio/test/managed-devices).
14. [Android Developers — WorkManager task scheduling](https://developer.android.com/develop/background-work/background-tasks/persistent).
15. [Android Developers — Periodic work requests and timing](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).
16. [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview).

**Ghi nhớ:** Đánh giá nhiều phiên bản Android và thiết bị là kiểm tra **hành vi đúng trong điều kiện thật**, với ma trận có lý do, tình huống thất bại có thể phục hồi và bằng chứng kiểm chứng. Mã biên dịch trên SDK mới hoặc chạy được trên một máy mới chỉ là điểm bắt đầu.
