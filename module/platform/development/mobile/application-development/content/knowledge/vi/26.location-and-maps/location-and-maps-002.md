# Xin quyền và giải thích mục đích trước khi lấy vị trí

> **Chương:** Vị trí và bản đồ  
> **Phạm vi:** Thiết kế trải nghiệm xin quyền truy cập vị trí theo đúng mục đích, thời điểm và phạm vi dữ liệu; triển khai luồng Android và iOS; xử lý khi người dùng chỉ cấp vị trí gần đúng, từ chối, thu hồi quyền hoặc tắt dịch vụ định vị; kiểm thử trên thiết bị thật và bảo vệ dữ liệu vị trí khi lưu cục bộ/đồng bộ nền. Các ví dụ dùng dữ liệu giả và phải được điều chỉnh theo phiên bản SDK, thiết bị, yêu cầu sản phẩm.

Một ứng dụng cần gắn địa điểm cho biên bản hiện trường. Khi người dùng mở màn hình, ứng dụng có thể lập tức xin quyền truy cập vị trí, hoặc trước tiên giải thích: **“Nếu bạn chọn Tự động lấy vị trí, chúng tôi dùng vị trí hiện tại để điền địa điểm vào biên bản. Bạn vẫn có thể nhập địa chỉ thủ công.”** Hai cách có thể dẫn tới cùng hộp thoại hệ điều hành, nhưng khác nhau căn bản về sự minh bạch và quyền lựa chọn.

**Quyền vị trí không phải quyền thu thập dữ liệu không giới hạn.** Người dùng cho ứng dụng lấy vị trí **khi đang sử dụng** để điền một báo cáo không mặc nhiên cho phép theo dõi suốt ngày, gửi lịch sử di chuyển cho một bên thứ ba, hoặc hiển thị tọa độ chính xác trong một báo cáo công khai. Người dùng cũng có thể chỉ cho **vị trí gần đúng**. Ứng dụng phải đáp ứng đúng điều kiện được cấp, thay vì cố biến một quyết định giới hạn thành quyền đầy đủ.

Đây là bài học về chuỗi hành động **giải thích → xin quyền khi có mục đích → kiểm tra trạng thái → lấy vị trí nếu được phép → xác nhận với người dùng → chỉ lưu/chia sẻ dữ liệu cần thiết**. Nó cũng giải thích tại sao một màn hình vẫn phải làm việc được khi quyền bị từ chối, dịch vụ định vị tắt hoặc API không trả được tọa độ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định **mục đích**, **thời điểm**, **phạm vi quyền** và **độ chính xác cần thiết** trước khi dùng API vị trí.
- Phân biệt **giải thích trong ứng dụng**, **hộp thoại quyền hệ điều hành**, **lựa chọn xử lý/chia sẻ vị trí** và **quyền sửa dữ liệu trên backend**.
- Thiết kế luồng có **rationale đúng lúc**, fallback nhập địa chỉ/chọn điểm trên bản đồ, nút mở Settings và không ép người dùng chấp nhận.
- Nắm các trạng thái Android **chưa cấp, coarse/approximate, fine/precise, one-time, while-in-use, background** cùng khác biệt theo phiên bản OS và target SDK.
- Nắm các trạng thái iOS **notDetermined, authorizedWhenInUse, authorizedAlways, denied, restricted**, và chiều **reduced/full accuracy** của Core Location.
- Thực hiện kiểm tra quyền trước **mỗi thao tác nhạy cảm** và sau Settings, lifecycle resume, app restart hoặc chuyển tài khoản; không tin cờ đã cấp lưu từ trước.
- Phân biệt **thiếu quyền**, **dịch vụ vị trí tắt**, **không tìm được fix**, **tọa độ cũ**, **độ chính xác thấp**, **thiếu mạng** và **mất quyền nghiệp vụ**.
- Viết ví dụ Kotlin/Swift minh họa permission gateway, request flow, xử lý kết quả bất đồng bộ và state cho UI.
- Xây ma trận kiểm thử Android/iOS, bảo vệ dữ liệu vị trí trong log/storage và hiểu vì sao quyền nền là một use case riêng cần xem xét nghiêm ngặt.

## 1. Tại sao phải giải thích trước khi lấy vị trí?

### 1.1. Một quyền nhạy cảm có nhiều mục đích sử dụng

“Dùng vị trí” là mô tả quá chung. Cùng một API có thể phục vụ:

| Tính năng | Mục đích người dùng nhận được | Dữ liệu cần thiết | Quyền/thời điểm phù hợp để đánh giá |
| --- | --- | --- | --- |
| **Điền địa điểm biên bản** | Giảm thao tác nhập một địa chỉ khi lập báo cáo. | Một vị trí tại thời điểm người dùng yêu cầu, có thể cần chỉ khu vực gần đúng. | Xin khi nhấn “Lấy vị trí hiện tại”; ưu tiên while-in-use. |
| **Hiển thị “Tôi đang ở đâu” trên bản đồ** | Định hướng và tìm vị trí hiện tại. | Tọa độ có độ chính xác phù hợp và cập nhật khi màn hình đang sử dụng. | Xin khi bật tính năng, dừng khi không cần. |
| **Tìm dịch vụ quanh đây** | Lọc địa điểm theo khu vực. | Có thể chỉ cần vị trí gần đúng/thành phố đã chọn. | Có fallback tìm theo tên khu vực, không mặc định precise. |
| **Dẫn đường đang hoạt động** | Theo dõi vị trí để hướng dẫn rẽ. | Vị trí cập nhật, thường cần độ chính xác cao hơn. | Xin khi bắt đầu hành trình; hành vi background cần policy/OS riêng. |
| **Geofence nhắc việc** | Nhắc khi đến/rời một khu vực đã chọn. | Quyền và background capabilities có thể cần thiết. | Giải thích riêng, không lấy quyền nền từ một thao tác điền địa chỉ. |
| **Theo dõi đội xe/nhân sự** | Ghi hành trình theo hợp đồng, chính sách minh bạch. | Nhiều thời điểm, dữ liệu rất nhạy cảm. | Review quyền, pháp lý, consent, retention và background platform policy riêng. |

Không nên dùng cùng một lời xin “Ứng dụng cần vị trí để hoạt động tốt hơn” cho mọi tính năng. Người dùng cần biết **vì sao**, **khi nào**, **có nhất thiết phải cấp không** và **dữ liệu sẽ đi đâu**.

### 1.2. Bốn lớp thường bị đánh đồng

1. **Quyền hệ điều hành (OS authorization):** Android/iOS cho phép app gọi một số API vị trí trong điều kiện nhất định.
2. **Dịch vụ/tài nguyên đang hoạt động:** Location Services của thiết bị, nguồn vệ tinh/Wi‑Fi/cell, khả năng thu được fix và chất lượng đo.
3. **Lựa chọn người dùng trong sản phẩm:** Có muốn gắn vị trí vào biên bản này, có muốn gửi vị trí cùng tệp hay không.
4. **Quyền nghiệp vụ/backend:** Người dùng có được phép xem/sửa biên bản, tải lên tọa độ hay truy cập lịch sử của người khác?

**OS đã cấp quyền không đồng nghĩa người dùng đồng ý mọi mục đích xử lý**, và backend vẫn phải xác thực/kiểm tra tài nguyên độc lập. Ngược lại, người dùng có quyền sửa biên bản không bắt buộc phải cấp GPS nếu họ có thể nhập địa điểm thủ công.

### 1.3. Rationale trong app không thay thế system dialog

Một màn hình giải thích do app hiển thị có thể giúp người dùng hiểu:

- “Khi bạn nhấn nút, ứng dụng lấy vị trí **hiện tại** để đề xuất địa điểm.”
- “Chúng tôi không cần theo dõi vị trí liên tục cho tính năng này.”
- “Bạn có thể bỏ qua hoặc nhập địa chỉ thủ công.”
- “Vị trí chỉ được gắn vào biên bản sau khi bạn xác nhận.”

Nhưng nút **Tiếp tục** trên màn hình này **không phải OS grant**. App chỉ gọi API vị trí khi điều kiện quyền phù hợp đã được hệ điều hành xác nhận; không tự ghi **consent=true** rồi vượt prompt. Trên iOS cần purpose string đúng trong Info.plist; trên Android cần Manifest/permission API tương ứng.

### 1.4. Những câu không nên dùng

| Câu thông báo kém | Vấn đề | Cách sửa có cơ sở |
| --- | --- | --- |
| “Bắt buộc bật GPS để dùng ứng dụng.” | Ép quyền dù chức năng chỉ cần địa chỉ. | “Bạn có thể lấy vị trí hiện tại hoặc nhập địa điểm thủ công.” |
| “Chúng tôi không lưu vị trí.” | Có thể sai nếu ghi vào biên bản/upload. | Mô tả chính xác dữ liệu nào được lưu, giữ bao lâu, cho ai. |
| “Chỉ vị trí chính xác mới dùng được.” | Có thể không cần precise. | Cho vị trí gần đúng/nhập tay nếu đủ nghiệp vụ. |
| “Bấm Cho phép để tiếp tục.” | Không giải thích lợi ích hoặc đường từ chối. | Nêu mục đích, quyền lựa chọn và fallback. |
| “Cho phép mọi lúc để điền một địa chỉ.” | Yêu cầu quyền nền không tương xứng. | Chỉ cần khi người dùng chủ động lấy vị trí. |
| “Bạn đã tắt vị trí nên báo cáo bị mất.” | Lẫn quyền OS với lưu dữ liệu. | Giữ nháp và báo thao tác lấy vị trí chưa hoàn tất. |

### 1.5. Những bất biến về sản phẩm

**L1 — Không xin quyền không có mục đích:** Mở trang chủ hay danh sách không tự động xin location nếu chưa liên quan.

**L2 — Không lấy trước khi đủ quyền:** Request API vị trí được kiểm tra tại thời điểm thao tác; một boolean **granted** cũ không đủ.

**L3 — Từ chối có đường làm tiếp:** Cho nhập tay, chọn điểm bản đồ hoặc bỏ trường tùy nghiệp vụ, không tạo prompt loop.

**L4 — Tôn trọng giới hạn:** Approximate/reduced accuracy không được trình bày như GPS chính xác.

**L5 — Grant không đảm bảo fix:** Không có tọa độ, fix cũ hoặc accuracy kém phải có state riêng.

**L6 — Người dùng kiểm soát dữ liệu:** Không gắn/upload vị trí sang báo cáo hay tài khoản khác vì callback đến muộn.

**L7 — Chỉ giữ điều cần:** Quyền OS không phải lý do lưu hành trình, lịch sử vị trí hoặc chia sẻ bên thứ ba.

**L8 — Test nhiều trạng thái:** Một lần Allow trên simulator không chứng minh luồng Deny, one-time, Settings và lifecycle trên thiết bị thật.

## 2. Chọn mức độ dữ liệu trước khi chọn API

### 2.1. Đầu tiên hãy hỏi liệu có cần vị trí thiết bị không

Một số giao diện bản đồ không cần quyền truy cập vị trí:

- Tìm địa chỉ bằng ô tìm kiếm.
- Mở bản đồ ở một thành phố do người dùng chọn.
- Hiển thị vị trí của cửa hàng/địa điểm công khai đã biết.
- Đặt marker theo điểm người dùng nhấn trên bản đồ.
- Hiển thị route giữa hai địa chỉ do người dùng nhập.

**Không hiển thị bản đồ là phải xin location permission.** Chỉ xin vị trí thiết bị khi tính năng thực sự cần biết **đang ở đâu** thay vì người dùng tự cung cấp điểm bắt đầu/kết thúc.

### 2.2. Các mức nhu cầu

| Nhu cầu | Ví dụ | Lựa chọn ít quyền cần xem xét |
| --- | --- | --- |
| Quốc gia/thành phố | Chọn khu vực dịch vụ. | Người dùng chọn từ danh sách; không cần GPS. |
| Khu vực gần đúng | Đề xuất điểm tiếp nhận trong quận. | Coarse/reduced accuracy hoặc khu vực nhập tay. |
| Một vị trí hiện tại | Đính vị trí lúc tạo biên bản. | One-shot location khi foreground và user nhấn. |
| Theo dõi khi người dùng xem map | Cập nhật marker vị trí của mình. | Foreground updates, dừng khi rời màn hình. |
| Navigation ongoing | Theo hành trình đang thực hiện. | Chế độ theo dõi phù hợp nhu cầu, foreground/background review. |
| Background geofence | Nhắc khi đến nơi. | Quyền nền và APIs/hạn chế riêng theo OS, không dùng mặc định. |

**Không cần quyền precise chỉ vì API có thể trả về vị trí chính xác.** Chọn tiêu chí độ chính xác theo nghiệp vụ, và cho phép người dùng từ chối/điều chỉnh nếu không phải yêu cầu bắt buộc có cơ sở.

### 2.3. Vị trí hiện tại không phải địa chỉ đã xác nhận

Một API có thể trả **latitude, longitude, horizontal accuracy, timestamp**. Đó là **ước lượng vị trí thiết bị**, không phải:

- Địa chỉ bưu chính chắc chắn đúng.
- Vị trí thật của tài sản được kiểm tra (thiết bị có thể đang xa vật thể).
- Bằng chứng chống giả mạo.
- Xác nhận người dùng muốn lưu tọa độ vào báo cáo.

Nếu dùng **reverse geocoding**, địa chỉ là **suy luận từ dữ liệu bản đồ** và có thể sai/không đủ chi tiết; cần hiển thị cho user kiểm tra. Việc reverse geocode còn có thể **gửi tọa độ đến nhà cung cấp dịch vụ** nên phải xét mục đích và quyền riêng tư.

### 2.4. Khi nào nên cho nhập tay?

Ngay cả khi nghiệp vụ thường dùng GPS, vẫn nên đánh giá:

- Người dùng đang trong tòa nhà hoặc hầm, tín hiệu yếu.
- Thiết bị không có dịch vụ vị trí hoạt động.
- OS chỉ cho tọa độ gần đúng.
- Người dùng cần ghi địa điểm của **sự kiện xảy ra trước đó**, không phải vị trí hiện tại.
- Biên bản mô tả công trường ở địa điểm khác vị trí người dùng.
- Thiết bị dùng chung hoặc có policy hạn chế location.

Nếu báo cáo bắt buộc có vị trí theo quy định, cần giải thích **điều kiện nghiệp vụ và hỗ trợ thay thế** (nhập tay có gắn nhãn, xác minh từ quản lý...), thay vì tạo tọa độ giả hoặc ép user cấp quyền vô hạn.

## 3. Hợp đồng trạng thái vị trí chung cho Android và iOS

### 3.1. Không dùng một boolean duy nhất

Một ứng dụng thường cần ít nhất ba chiều:

~~~text
Authorization:
  NOT_REQUESTED | REQUESTING | DENIED | RESTRICTED
  | FOREGROUND_ALLOWED | BACKGROUND_ALLOWED

AccuracyAuthorization:
  UNAVAILABLE | APPROXIMATE_OR_REDUCED | PRECISE_OR_FULL

ResourceState:
  LOCATION_SERVICES_OFF | WAITING_FOR_FIX
  | FIX_AVAILABLE | FIX_STALE | TIMEOUT | PROVIDER_ERROR
~~~

**Đây là mô hình miền cho UI**, không phải enum tồn tại nguyên xi trên cả hai OS. Android có thể cấp **ACCESS_COARSE_LOCATION** mà chưa cấp **ACCESS_FINE_LOCATION**; iOS có trạng thái **authorizedWhenInUse** và thêm chiều **accuracyAuthorization**. **RESTRICTED** có thể là enum iOS hoặc kết quả suy từ chính sách/quản trị thiết bị trên Android, không phải permission runtime status đối xứng.

### 3.2. Bốn trường hợp dễ nhầm

| Trạng thái OS | Trạng thái tài nguyên | UI |
| --- | --- | --- |
| **DENIED** | Không được phép truy vấn theo API cần quyền. | Giải thích/fallback hoặc Settings khi phù hợp. |
| **ALLOWED** | Location Services tắt. | “Hãy bật Dịch vụ vị trí nếu muốn dùng định vị; bạn vẫn có thể nhập tay.” |
| **ALLOWED** | Chưa có fix hoặc timeout. | “Chưa xác định được vị trí, thử lại hoặc chọn trên bản đồ.” |
| **APPROXIMATE/REDUCED** | Có tọa độ độ chính xác thấp. | “Vị trí gần đúng”; không gắn nhãn chính xác cao. |

Mã lỗi **PERMISSION_DENIED** không được dùng cho mọi failure. Chẩn đoán đúng nguồn giúp người dùng xử lý mà không bị ép đi bật quyền không liên quan.

### 3.3. Dòng xử lý khuyến nghị

~~~mermaid
flowchart TD
    A["Người dùng mở màn hình biên bản"] --> B["Có thể nhập tay/chọn trên bản đồ"]
    B --> C{"Người dùng chọn Lấy vị trí?"}
    C -->|Không| D["Không gọi Location API"]
    C -->|Có| E["Giải thích mục đích và phạm vi"]
    E --> F{"Kiểm tra quyền OS hiện hành"}
    F -->|Chưa hỏi và có thể request| G["Gọi system permission request"]
    F -->|Đã cấp| H["Kiểm tra services/capability"]
    F -->|Từ chối hoặc policy hạn chế| I["Fallback / Settings nếu phù hợp"]
    G -->|Granted| H
    G -->|Denied| I
    H -->|Không khả dụng| J["Thử lại hoặc nhập tay"]
    H -->|Khả dụng| K["Lấy fix với timeout/cancellation"]
    K -->|Fix hợp lệ| L["Hiển thị địa điểm và độ chính xác"]
    K -->|Timeout, stale, error| J
    L --> M{"Người dùng xác nhận gắn vào báo cáo?"}
    M -->|Có| N["Lưu vị trí tối thiểu cho đúng tài khoản"]
    M -->|Không| O["Không lưu vị trí tự động"]
~~~

Một app có thể kết hợp lời giải thích với UI ở ngay màn hình tính năng thay vì hiện thêm dialog riêng. **Không tạo hai ba hộp thoại liên tiếp chỉ để chứng minh đã giải thích**, nhất là khi người dùng đã biết mục đích và đã cấp quyền. Mục tiêu là **rõ ràng, đúng lúc, không gây áp lực**.

### 3.4. Phân biệt “lần đầu” và “đã từ chối”

Trên Android, **shouldShowRequestPermissionRationale()** có ích để quyết định có nên giải thích thêm trước request, nhưng **không xác định chắc chắn** đã từ chối vĩnh viễn: nó có thể false cả ở lần đầu hoặc khi OS không cho hiện prompt. Trên iOS, **notDetermined/denied/restricted** được cung cấp theo Core Location; khi đã denied, việc request lại không nhất thiết tạo prompt mới.

Ứng dụng nên điều khiển theo **trạng thái thực và lịch sử tương tác cần thiết**, không suy “false nghĩa là người dùng đã cấm vĩnh viễn”, cũng không tự ghi một bộ cờ để ép request cho đến khi hệ điều hành cho phép.

## 4. Android: các quyền vị trí và điều kiện hệ điều hành

### 4.1. Hai quyền foreground thường gặp

Trên Android có:

- **ACCESS_COARSE_LOCATION:** quyền truy cập vị trí ở mức gần đúng/coarse theo những điều kiện được hệ thống cho phép.
- **ACCESS_FINE_LOCATION:** quyền cho vị trí chính xác hơn khi được user cấp, song vẫn không bảo đảm fix có độ chính xác cụ thể.

Android 12 trở lên đưa ra lựa chọn **Precise** và **Approximate** trong luồng quyền vị trí tương ứng. Nếu ứng dụng cần fine và coarse, nên **khai báo cả hai và request cùng nhau** theo hướng dẫn OS, thay vì yêu cầu chỉ fine rồi giả định hệ thống sẽ luôn cấp. Người dùng vẫn có thể chọn Approximate ngay cả khi ứng dụng yêu cầu Precise.

| Người dùng/OS cấp | Có thể làm | Không được suy |
| --- | --- | --- |
| **Không có coarse/fine** | Fallback nhập địa điểm; xin quyền khi user thao tác. | Không được gọi API protected như đã được cấp. |
| **Chỉ coarse** | Xin/lấy kết quả location gần đúng theo API/hạn chế OS. | Không giả location chính xác hoặc dữ liệu ở độ phân giải mét. |
| **Fine được cấp** | Có thể dùng chế độ chính xác cao hơn nếu API/device hỗ trợ. | Không bảo đảm GPS fix luôn nhanh, đúng hoặc đủ chính xác. |
| **Services OFF** dù quyền đã cấp | Cho bật Location Services hoặc nhập tay. | Không phân loại thành user “đã từ chối app permission”. |

**Permission mức fine** và **horizontal accuracy thực tế** là hai khái niệm khác nhau. Có quyền precise nhưng thiết bị không có tín hiệu tốt vẫn có thể trả vị trí không đủ chính xác cho nghiệp vụ.

### 4.2. AndroidManifest có khai báo phù hợp

Ví dụ cho tính năng **lấy vị trí hiện tại khi người dùng mở màn hình**:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application
        android:label="@string/app_name">
        <!-- Activity và thành phần ứng dụng -->
    </application>
</manifest>
~~~

**Không thêm ACCESS_BACKGROUND_LOCATION** vào ví dụ chỉ điền địa điểm biên bản. Nếu sản phẩm thật sự cần background location, đó là một yêu cầu nghiệp vụ và luồng cấp quyền **khác** (phân tích ở mục 9).

Một bản Android chỉ cần coarse có thể khai báo/xin đúng quyền coarse nếu app không cần fine. Permission nào không dùng phải được đánh giá loại khỏi build. **Khai báo Manifest không tự cấp runtime permission.**

### 4.3. Android 6+ và target SDK

Các quyền vị trí thuộc nhóm runtime/dangerous theo mô hình OS tương ứng. Khi phát triển cần xem xét **minSdk, targetSdk, OS version**, permission request API và cách người dùng thay đổi quyền trong Settings.

Một nguyên tắc phù hợp với các app hiện đại:

1. Người dùng thao tác “Dùng vị trí hiện tại”.
2. App kiểm tra permission hiện tại.
3. Nếu chưa đủ, hiển thị rationale phù hợp và request qua **Activity Result API**.
4. Nhận kết quả, xác định **coarse hay fine** thật sự có hiệu lực.
5. Chỉ lấy vị trí khi tài nguyên sẵn sàng và continuation của thao tác vẫn còn giá trị.
6. Khi người dùng từ chối, giữ trạng thái form và cho nhập/chọn tay.

**Không cache quyền OS vào DataStore/SharedPreferences như sự thật vĩnh viễn.** OS có thể tự thu hồi quyền, user thay đổi Settings hoặc one-time grant hết hiệu lực.

### 4.4. One-time location permission

Ở các bản Android hỗ trợ, người dùng có thể chọn **Only this time** cho một số quyền nhạy cảm, bao gồm vị trí trong điều kiện phù hợp. Quyền này không mang nghĩa “đã cấp mãi mãi cho ứng dụng”, cũng không có một hằng số thời gian sống chính xác bất biến trên mọi OS.

Test cần bao gồm:

- Cấp Only this time và thực hiện một lần lấy vị trí hợp lệ.
- Đưa app nền/đóng app, theo dõi hành vi lifecycle do OS quyết định.
- Khi user quay lại, **đọc lại checkSelfPermission**.
- Nếu quyền không còn, không tiếp tục truy vấn vì một flag granted cũ.
- Không cho worker/background task dùng quyền tạm để tự theo dõi vị trí sau khi user rời tính năng.

**Không dùng một timer tự đặt như “30 giây chắc chắn hết quyền”**. Trạng thái cấp quyền một lần được OS quản lý và có khác biệt theo phiên bản/tình huống.

### 4.5. Approximate vẫn có giá trị sản phẩm

Nếu app chỉ hiển thị **các dịch vụ trong cùng thành phố/khu vực**, vị trí gần đúng có thể đủ. Nếu cần đánh dấu điểm kiểm tra cụ thể trong một công trường, UX có thể:

1. Nhận approximate và hiển thị “Đề xuất khu vực gần đúng”.
2. Cho user **di chuyển pin** tới vị trí họ muốn ghi.
3. Yêu cầu xác nhận trước khi lưu.
4. Giải thích chính xác hơn chỉ khi nghiệp vụ thực sự cần.

Không gọi **request fine** nhiều lần một cách cưỡng ép khi user đã chọn approximate. Việc user quyết định giới hạn độ chính xác là một lựa chọn quyền riêng tư.

### 4.6. Settings, auto-reset và đổi độ chính xác

Người dùng có thể:

- Tắt quyền vị trí riêng cho app.
- Đổi Precise ↔ Approximate khi OS hỗ trợ.
- Tắt Location Services của cả thiết bị.
- Thay quyết định one-time/while-in-use.
- Không dùng app lâu khiến OS auto-reset/revoke quyền theo chính sách.
- Dùng thiết bị có work profile/MDM hạn chế vị trí.

Mỗi khi app quay về foreground hoặc chuẩn bị lấy vị trí, **kiểm tra lại permission và services**. Không tự khởi động định vị chính xác ngay khi user từ Settings trở lại nếu user chưa yêu cầu tiếp tục.

### 4.7. Không nhầm permission với provider failure

Trong Android, vị trí có thể đến từ nhiều provider hoặc qua **Fused Location Provider** (dịch vụ Google Play trên thiết bị phù hợp). Kể cả khi app có quyền:

- Thiết bị có thể không có GPS hoặc không hỗ trợ Google Play services.
- Người dùng có thể tắt Location Services.
- Thiết bị ở tầng hầm, tín hiệu yếu hoặc không có fix mới.
- API có thể trả **null**, timeout hoặc vị trí đã cache với timestamp cũ.
- Quyền có thể bị thu hồi giữa một lời gọi bất đồng bộ.

UI phải phân biệt **PermissionRequired, ServicesDisabled, Waiting, Timeout, Unavailable, StaleFix**; không cố hiện vị trí (0,0) để biểu thị “không có”.

### 4.8. Android 13/14/15+ và policy phát hành

Các phiên bản Android hiện đại còn giới hạn việc start một số **foreground services**, truy cập location khi không foreground, yêu cầu khai báo **foreground service type** và quyền bổ sung theo type/target SDK. **ACCESS_FINE_LOCATION không tự cho phép background location hay khởi chạy service vào bất kỳ thời điểm nào**.

Nếu tính năng chỉ là “nhấn lấy vị trí”, **không cần bắt đầu một location tracking service chạy nền**. Khi thêm geofence/navigation background, phải review hướng dẫn chính thức hiện hành và chính sách Play, không sao chép quyền từ một app khác.

## 5. Kotlin: luồng giải thích, request và fallback

### 5.1. Quyền được đọc lại khi người dùng nhấn nút

Đặt UI state và permission callback ở owner có lifecycle rõ. Sơ đồ:

~~~text
User presses "Lấy vị trí hiện tại"
  -> verify active editor/report
  -> check current coarse/fine grant
  -> if already available: request ONE location
  -> if not: show explanation or system permission prompt
  -> result callback: inspect actual coarse/fine grants
  -> check report/account still active
  -> continue only with valid user intent
  -> on denied: show manual alternative
~~~

**Không request permission trong mọi lần Compose recomposition** hoặc mỗi lần màn hình quay lại. Một lần bấm nút không nên khiến nhiều dialog hệ thống xuất hiện.

### 5.2. Kotlin Activity Result API — minh họa foreground flow

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

enum class GrantedLocationScope {
    NONE, APPROXIMATE, PRECISE
}

class LocationEntryActivity : ComponentActivity() {

    // UI/repository methods trong ví dụ là placeholders của dự án.
    private val requestLocationPermission =
        registerForActivityResult(
            ActivityResultContracts.RequestMultiplePermissions()
        ) {
            val scope = currentGrantedScope()
            if (scope == GrantedLocationScope.NONE) {
                showManualLocationChoice()
            } else {
                // Chỉ tiếp tục nếu thao tác user còn hiệu lực.
                continueLocationRequestIfStillRelevant(scope)
            }
        }

    private fun currentGrantedScope(): GrantedLocationScope {
        val fine = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        val coarse = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        return when {
            fine -> GrantedLocationScope.PRECISE
            coarse -> GrantedLocationScope.APPROXIMATE
            else -> GrantedLocationScope.NONE
        }
    }

    fun onUseMyLocationClicked() {
        val scope = currentGrantedScope()
        if (scope != GrantedLocationScope.NONE) {
            continueLocationRequestIfStillRelevant(scope)
            return
        }

        showLocationPurpose(
            onContinue = {
                requestLocationPermission.launch(
                    arrayOf(
                        Manifest.permission.ACCESS_COARSE_LOCATION,
                        Manifest.permission.ACCESS_FINE_LOCATION
                    )
                )
            },
            onManual = { showManualLocationChoice() }
        )
    }

    private fun continueLocationRequestIfStillRelevant(
        scope: GrantedLocationScope
    ) {
        // Kiểm tra editor/account/request ID hiện tại,
        // Location Services và gọi repository lấy ONE fix.
    }

    private fun showLocationPurpose(
        onContinue: () -> Unit,
        onManual: () -> Unit
    ) {
        // UI giải thích, không giả làm dialog hệ điều hành.
    }

    private fun showManualLocationChoice() {
        // Cho nhập địa điểm hoặc chọn marker, giữ draft.
    }
}
~~~

**Code minh họa các bước xử lý**, không phải Activity chạy độc lập: cần imports/framework version, giao diện cụ thể, ViewModel, event owner và state restoration của app. Trong production, không dùng một biến in-memory **pending=true** đơn giản để bảo vệ callback khi đã chuyển tài khoản/biên bản; phải có **request ID + session generation + editor owner**.

Khi nhận kết quả từ **RequestMultiplePermissions**, code **đọc lại permission hệ điều hành** chứ không suy “user nhấn Allow nên chắc đã precise”. Ngay cả khi callback result có hai giá trị, chỉ scope thật được cấp mới quyết định có thể dùng. Nếu app chỉ cần coarse, có thể xin coarse thay vì yêu cầu cả fine/coarse.

### 5.3. Rationale của Android không phải màn hình ép người dùng

Khi **shouldShowRequestPermissionRationale()** trả true cho quyền cần xin, app có thể hiển thị:

> “Để đề xuất nơi lập biên bản, ứng dụng cần truy cập vị trí khi bạn đang sử dụng tính năng này. Bạn có thể chọn vị trí gần đúng hoặc nhập địa điểm thủ công.”

Nếu user chọn **Nhập tay**, kết thúc luồng xin quyền. Nếu user chọn **Tiếp tục**, app mới gọi OS request. Lời giải thích **không tự biến** status denied thành granted và không được làm giả UI hệ thống.

### 5.4. Sau khi từ chối nhiều lần

Không dùng mã giả:

~~~kotlin
while (!hasLocationPermission()) {
    requestPermission() // SAI: ép user, không đúng bất đồng bộ.
}
~~~

Thay vào đó:

~~~text
User taps location
  -> OS denies / request can't show
  -> UI: "Bạn có thể nhập vị trí thủ công."
  -> option: "Mở cài đặt quyền" (nếu phù hợp)
  -> user quay lại
  -> recheck OS state
  -> chỉ lấy vị trí sau hành động user còn hiệu lực
~~~

**shouldShowRequestPermissionRationale() == false** không tự chứng minh “permanently denied”; lần đầu và một số tình huống policy cũng có thể false. Điều hướng tới Settings có thể là một cách hỗ trợ, không phải yêu cầu bắt buộc để dùng mọi chức năng.

### 5.5. Mở App Settings khi cần

~~~kotlin
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openLocationAppSettings(activity: Activity) {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.parse("package:" + activity.packageName)
    )
    activity.startActivity(intent)
}
~~~

Khi app resume, đọc lại **coarse/fine permission** và **Location Services**. Nếu granted, **không tự ghi tọa độ vào biên bản** chỉ vì user từ Settings quay về: trước tiên xác định action còn hiệu lực và người dùng có muốn điền vị trí hay không.

### 5.6. Lấy một vị trí và dừng

Với tính năng biên bản, nên chọn **one-shot location** thay vì đăng ký cập nhật liên tục. Với Google Play services trên thiết bị phù hợp, có thể dùng **FusedLocationProviderClient.getCurrentLocation()** và cancellation token, nhưng phải kiểm tra permission/Location Services, null/error, độ mới và accuracy.

Nếu dùng native **LocationManager** hoặc các nhà cung cấp khác, adapter cần giữ cùng hợp đồng nghiệp vụ. **Không buộc tính năng tương thích Android hoàn toàn phụ thuộc Google Play services** nếu thiết bị đích không có thành phần này; cung cấp kế hoạch tương thích/fallback đúng môi trường.

### 5.7. Kiểm thử phạm vi được cấp

| Ca Android | Người dùng chọn | State mong đợi |
| --- | --- | --- |
| A-01 | Chưa hỏi, chọn “Lấy vị trí” | Rationale thích hợp và OS prompt khi cần. |
| A-02 | Chỉ Approximate | App báo near-approximate và vẫn cho sửa pin/địa chỉ. |
| A-03 | Precise | Có thể yêu cầu fix chính xác hơn; kiểm tra actual accuracy/timestamp. |
| A-04 | Deny | Không gọi API cần grant, giữ form và fallback. |
| A-05 | Only this time | Recheck sau lifecycle; không coi luôn granted. |
| A-06 | Revoke trong Settings | UI không dùng trạng thái cũ. |
| A-07 | Location Services OFF | Báo services disabled, không nhầm denied. |
| A-08 | Có quyền nhưng không fix | Timeout/Unavailable và retry nhập tay. |

## 6. Android: lấy tọa độ có kiểm tra độ mới và độ chính xác

### 6.1. Những thuộc tính cần lấy cùng tọa độ

Không chỉ lấy **latitude/longitude**. Một kết quả hợp lệ tối thiểu cần xem:

| Trường | Ý nghĩa | Cần làm |
| --- | --- | --- |
| **latitude/longitude** | Tọa độ ước lượng. | Kiểm tra range, hữu hạn, không dùng (0,0) làm giá trị null. |
| **accuracy** | Sai số ngang ước lượng theo API. | Hiển thị độ chính xác ước tính, không gọi là độ chính xác tuyệt đối. |
| **timestamp/elapsed realtime** | Thời điểm fix được tạo. | Phát hiện vị trí cache quá cũ theo nhu cầu sản phẩm. |
| **provider/source** | Nguồn hoặc cơ chế ước lượng. | Không suy mặc định là GPS thật. |
| **mock indicator** (nếu có) | Một tín hiệu vị trí mô phỏng/test. | Dùng như yếu tố chẩn đoán; không là bằng chứng chống gian lận tuyệt đối. |
| **scope of permission** | Coarse/fine theo OS. | Không hiển thị coarse như precise. |

**Accuracy không bảo đảm tuyệt đối** vị trí thật nằm trong một bán kính cố định trong mọi điều kiện. Đây là số ước lượng của provider với ngữ nghĩa hệ thống, có thể không phản ánh mọi dạng nhiễu/lỗi đo.

### 6.2. Ví dụ Android adapter lấy vị trí một lần

~~~kotlin
import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

sealed interface LocationReadResult {
    data class Available(
        val latitude: Double,
        val longitude: Double,
        val accuracyMeters: Float?,
        val fixTimestampMillis: Long
    ) : LocationReadResult

    data object PermissionMissing : LocationReadResult
    data object Unavailable : LocationReadResult
    data class Failure(val kind: String) : LocationReadResult
}

fun requestOneFix(
    context: Context,
    client: FusedLocationProviderClient,
    callback: (LocationReadResult) -> Unit
): CancellationTokenSource? {
    val coarse = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    val fine = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    if (!coarse && !fine) {
        callback(LocationReadResult.PermissionMissing)
        return null
    }

    // Location Services check thuộc gateway/owner thực.
    val cancellation = CancellationTokenSource()
    try {
        @SuppressLint("MissingPermission")
        val task = client.getCurrentLocation(
            if (fine) Priority.PRIORITY_HIGH_ACCURACY
            else Priority.PRIORITY_BALANCED_POWER_ACCURACY,
            cancellation.token
        )

        task.addOnSuccessListener { fix ->
            if (fix == null) {
                callback(LocationReadResult.Unavailable)
            } else {
                callback(
                    LocationReadResult.Available(
                        fix.latitude,
                        fix.longitude,
                        if (fix.hasAccuracy()) fix.accuracy else null,
                        fix.time
                    )
                )
            }
        }.addOnFailureListener { error ->
            callback(
                LocationReadResult.Failure(
                    error::class.java.simpleName
                )
            )
        }
    } catch (denied: SecurityException) {
        callback(LocationReadResult.PermissionMissing)
    }
    return cancellation
}
~~~

**Đây là khung minh họa**, chưa là production-grade implementation. Code sử dụng **Google Play services Location**, nên cần dependency/cấu hình tương ứng và thiết bị hỗ trợ. Ở owner thật, cần **kiểm tra Location Services trước**, kiểm tra cả timeout/cancellation, xử lý callback main thread, vòng đời owner và việc user đổi tài khoản/route khi task đang chạy. Kết quả **getCurrentLocation** có thể null; không trả (0,0).

**Không hiểu @SuppressLint("MissingPermission") là bỏ qua permission check:** mẫu đã đọc coarse/fine trước lời gọi; tuy vậy OS có thể revoke giữa check và call. Bắt SecurityException giúp tránh crash, còn ở thời điểm callback phải **kiểm tra session/permission và dữ liệu** trước khi commit.

### 6.3. Vị trí cũ có thể sai ngữ cảnh

Giả sử app nhận fix được tạo 45 phút trước khi người dùng nhấn “Lấy vị trí hiện tại”. Với báo cáo cần vị trí đang đứng, fix đó **không đạt tiêu chí hiện tại** ngay cả khi latitude/longitude hợp lệ. Thiết kế cần định nghĩa:

- Tuổi tối đa của fix cho tính năng.
- Mức accuracy tối thiểu/chấp nhận được.
- Có thể chấp nhận approximate hay bắt người dùng xác nhận pin?
- Cách thử lại nếu chưa có fix mới.
- Khi nào cho nhập tay và vẫn lưu báo cáo?

Ngưỡng cụ thể phải xuất phát từ sản phẩm. **Không có một số giây hoặc mét tối đa đúng cho mọi app**; ví dụ ghi nhật ký hành trình và ghi một địa chỉ cửa hàng có yêu cầu khác nhau.

### 6.4. Không hiển thị “đang lấy vị trí” vô hạn

Luồng lấy fix phải có **timeout hợp lý**, cancellation khi user rời màn hình, và UI rõ:

~~~text
Đang xác định vị trí…
  [Hủy] [Nhập địa điểm thủ công]

Nếu timeout:
  "Chưa xác định được vị trí hiện tại."
  [Thử lại] [Chọn trên bản đồ] [Nhập tay]
~~~

Nếu user hủy, callback đến muộn không được tự điền kết quả vào bản ghi khác. Một task cancellation **không có nghĩa callback cũ tuyệt đối không chạy**, nên cần kiểm tra **request generation/owner** ở tầng state.

### 6.5. Tọa độ là gợi ý, không phải tuyên bố bảo đảm

Với báo cáo hiện trường, nên lưu **source/method**:

~~~text
locationMethod = DEVICE_ESTIMATE | MAP_SELECTION | MANUAL_TEXT
accuracyMeters = optional
capturedAt = timestamp
confirmedByUser = true/false
~~~

Nếu user kéo pin đi nơi khác, **locationMethod nên chuyển sang MAP_SELECTION** thay vì tiếp tục ghi “GPS device precise”, dù một tọa độ ban đầu đến từ sensor. Phần dữ liệu gửi backend phải đúng ý nghĩa thực, không chỉ đúng định dạng số.

## 7. iOS và iPadOS: Core Location, purpose strings và quyền truy cập

### 7.1. Trạng thái authorization của CLLocationManager

Các trạng thái quan trọng của Core Location gồm:

| Trạng thái | Ý nghĩa theo ngữ cảnh | UI hợp lý |
| --- | --- | --- |
| **notDetermined** | Chưa có quyết định authorization phù hợp. | Giải thích mục đích, request khi user muốn lấy vị trí. |
| **authorizedWhenInUse** | Có thể sử dụng vị trí khi đang dùng ứng dụng trong điều kiện OS cho phép. | Lấy một fix cho tính năng đang foreground. |
| **authorizedAlways** | Được cấp phạm vi rộng hơn cho một số use case cần background. | Chỉ thu thập trong phạm vi purpose và lifecycle hợp lệ, không tự tracking. |
| **denied** | Người dùng đã từ chối hoặc việc truy cập không được cho phép. | Fallback, Settings theo lựa chọn. |
| **restricted** | Bị giới hạn bởi hệ thống/chính sách (ví dụ Screen Time/thiết bị quản lý). | Giải thích giới hạn, không hứa Settings luôn sửa được. |

**Authorization là một chiều.** Trên các phiên bản iOS hỗ trợ, Core Location có thêm **accuracyAuthorization** cho biết **fullAccuracy** hay **reducedAccuracy**. Một ứng dụng có **authorizedWhenInUse + reducedAccuracy** vẫn có thể đọc vị trí gần đúng trong phạm vi được phép, không được coi như hoàn toàn denied.

**authorizationStatus** không chứng minh dịch vụ Location Services đang bật hoặc có fix hợp lệ. Cần kiểm tra/catch lỗi từ hệ thống khi sử dụng.

### 7.2. Info.plist phải giải thích đúng mục đích

Với một feature chỉ lấy vị trí khi người dùng đang dùng app, ví dụ:

~~~xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>Cho phép ứng dụng đề xuất vị trí hiện tại
khi bạn chọn thêm địa điểm vào biên bản. Bạn có thể nhập tay.</string>
~~~

**Chuỗi là ví dụ**, cần bản dịch và cấu hình phù hợp tài nguyên dự án. Usage description xuất hiện trong UI do OS kiểm soát khi cần, nên không được ghi mục đích giả hoặc quá mơ hồ như “Để ứng dụng hoạt động”.

Nếu sản phẩm thật sự yêu cầu **Always/background location**, các purpose strings (ví dụ **NSLocationAlwaysAndWhenInUseUsageDescription** trên SDK/OS áp dụng) và background modes phải được cấu hình đúng và giải thích purpose riêng. **Không thêm các khóa Always chỉ vì app có bản đồ**.

### 7.3. “Allow Once” không phải quyền dài hạn

Trên iOS hỗ trợ, người dùng có thể chọn **Allow Once** trong một số lời nhắc When In Use. App không được ghi nhớ “đã đồng ý vĩnh viễn” chỉ từ một lần được phép. Kiểm tra lại authorization khi trở lại app, sau Settings, sau khi tiến trình/lifecycle thay đổi và **ngay trước thao tác**.

Không quy định một thời gian sống cố định bằng code cho Allow Once: OS quyết định phạm vi/lifetime theo tình huống. Một lượt test phải ghi **quyết định thực, app lifecycle và trạng thái sau đó**.

### 7.4. Full Accuracy và Reduced Accuracy

Trên iOS 14+ và các OS hỗ trợ tính năng, người dùng có thể chọn **Precise Location** trong Settings hoặc prompt. **Reduced Accuracy** có thể trả một vị trí gần đúng và bị giới hạn thêm về ngữ nghĩa/thời gian cập nhật. Khi user chỉ muốn gắn **khu vực** vào báo cáo, đây có thể là lựa chọn đủ tốt.

Với nhu cầu thực sự cần full accuracy, ứng dụng có thể cân nhắc **requestTemporaryFullAccuracyAuthorization** theo API/policy iOS tương ứng, nhưng:

- Cần chỉ rõ **lý do tạm thời cho thao tác cụ thể**.
- Cần **purpose key và mô tả** trong Info.plist theo yêu cầu SDK.
- Người dùng có quyền từ chối; không tạo vòng lặp request.
- Sau callback, phải **đọc lại accuracyAuthorization**; không suy rằng callback không lỗi nghĩa là đã được cấp full.
- Khi không đủ độ chính xác, nên có **manual/map pin fallback**.

### 7.5. Mô tả Temporary Full Accuracy đúng mục đích

Ví dụ nếu tính năng kiểm tra công trường thật sự cần vị trí chính xác cao:

~~~xml
<key>NSLocationTemporaryUsageDescriptionDictionary</key>
<dict>
    <key>ConfirmInspectionSite</key>
    <string>Dùng vị trí chính xác trong thao tác xác nhận
    điểm kiểm tra hiện tại; bạn vẫn có thể chọn điểm trên bản đồ.</string>
</dict>
~~~

**Đây là cấu hình minh họa**, chỉ dùng khi app thực sự gọi API yêu cầu temporary full accuracy; key **ConfirmInspectionSite** phải thống nhất với key truyền vào API. **Không cần yêu cầu full accuracy** cho một màn hình chỉ đề xuất quận/huyện hoặc khu vực.

### 7.6. Khi người dùng đã Denied

Không viết:

~~~swift
while locationStatus == .denied {
    manager.requestWhenInUseAuthorization() // SAI về thiết kế.
}
~~~

Lần request tiếp theo thường không có cùng dialog sau khi user đã quyết định. Cách phù hợp là:

~~~text
“Bạn chưa cho phép ứng dụng lấy vị trí hiện tại.
Bạn có thể nhập địa điểm hoặc thay đổi quyền trong Cài đặt.”
  [Nhập địa điểm] [Mở Cài đặt] [Hủy]
~~~

**Không chặn đọc biên bản, sửa nội dung văn bản hoặc mở bản đồ ở địa điểm do user chọn** chỉ vì quyền location của thiết bị bị từ chối, trừ khi có lý do nghiệp vụ rõ và được giải thích.

### 7.7. Restricted khác Denied

Khi Core Location báo **restricted**, quyền có thể bị hệ thống, tài khoản thiết bị, Screen Time hoặc chính sách quản trị giới hạn. User có thể không có quyền sửa. Tránh nói “Bạn chỉ cần bấm Allow trong Cài đặt” như thể thao tác đó chắc chắn khả thi.

Một thông điệp phù hợp:

> “Thiết bị đang giới hạn quyền truy cập vị trí. Bạn có thể chọn điểm trên bản đồ hoặc liên hệ người quản lý thiết bị nếu cần tính năng định vị.”

Ứng dụng không được cố đi đường khác (ví dụ suy IP/geocode ngầm) để vượt quyết định bị hạn chế.

### 7.8. Vị trí iOS không mặc nhiên đến từ GPS

Core Location có thể kết hợp nhiều tín hiệu để ước lượng vị trí. **CLLocation.coordinate**, **horizontalAccuracy**, **timestamp** và các thuộc tính liên quan cần được xem cùng nhau. Không gắn nhãn “đo GPS chính xác” chỉ vì kết quả thuộc một đối tượng CLLocation.

Độ chính xác âm hoặc không khả dụng cần được coi là lỗi/chưa đủ điều kiện theo semantics API. Nếu fix quá cũ hoặc sai số ngang vượt ngưỡng nghiệp vụ, app cho người dùng thử lại hoặc chọn điểm thay thế.

## 8. Swift: xin When In Use và lấy một vị trí bằng Core Location

### 8.1. Thiết kế owner lâu sống hơn system prompt

Không tạo **CLLocationManager** như một local variable trong hàm của SwiftUI View rồi để nó bị hủy trước khi delegate có kết quả. Dùng một **coordinator/ObservableObject/scene owner** có lifecycle rõ và cập nhật UI từ **state**, không trực tiếp push một màn hình sau mọi callback.

Một luồng cần phân biệt:

~~~text
User action ID
  -> purpose explanation (custom UI)
  -> requestWhenInUseAuthorization if needed
  -> locationManagerDidChangeAuthorization
  -> requestLocation for one fix
  -> didUpdateLocations / didFailWithError
  -> validate freshness + accuracy + active editor owner
  -> show candidate to user for confirmation
~~~

### 8.2. Ví dụ Swift CLLocationManagerDelegate

~~~swift
import Foundation
import CoreLocation

enum CurrentLocationOutcome {
    case permissionDenied
    case deviceRestricted
    case serviceUnavailable
    case candidate(CLLocation)
    case failure(String)
}

final class OneShotLocationCoordinator:
    NSObject, CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    private var pendingActionID: UUID?
    private var awaitingFix = false
    var onResult: ((UUID, CurrentLocationOutcome) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyHundredMeters
    }

    func userRequestedLocation() {
        // Chỉ gọi sau khi user chọn chức năng và đọc rationale.
        guard pendingActionID == nil else { return }
        pendingActionID = UUID()
        examineAuthorization()
    }

    private func examineAuthorization() {
        guard let action = pendingActionID else { return }

        switch manager.authorizationStatus {
        case .notDetermined:
            manager.requestWhenInUseAuthorization()

        case .authorizedWhenInUse, .authorizedAlways:
            if CLLocationManager.locationServicesEnabled() {
                if !awaitingFix {
                    awaitingFix = true
                    manager.requestLocation()
                }
            } else {
                awaitingFix = false
                pendingActionID = nil
                onResult?(action, .serviceUnavailable)
            }

        case .denied:
            awaitingFix = false
            pendingActionID = nil
            onResult?(action, .permissionDenied)

        case .restricted:
            awaitingFix = false
            pendingActionID = nil
            onResult?(action, .deviceRestricted)

        @unknown default:
            awaitingFix = false
            pendingActionID = nil
            onResult?(action, .failure("Unknown authorization"))
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        guard pendingActionID != nil else { return }
        examineAuthorization()
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard let action = pendingActionID else { return }
        awaitingFix = false
        pendingActionID = nil
        guard let fix = locations.last else {
            onResult?(action, .failure("Empty location result"))
            return
        }
        onResult?(action, .candidate(fix))
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        guard let action = pendingActionID else { return }
        awaitingFix = false
        pendingActionID = nil
        onResult?(action, .failure("Location request failed"))
    }

    func cancelPending() {
        awaitingFix = false
        pendingActionID = nil
        manager.stopUpdatingLocation()
    }
}
~~~

**Code minh họa lifecycle và các callback chính**, không phải triển khai hoàn chỉnh:

- Đặt coordinator ở owner sống đủ lâu và tuân thủ **main thread/actor isolation** của UIKit/SwiftUI, nhất là với Swift Concurrency strict checking của SDK đang dùng.
- Phải tránh request trùng khi **authorization callback xảy ra nhiều lần**, lưu state waiting/active rõ trong production.
- **requestLocation()** là thao tác one-shot; không thay bằng **startUpdatingLocation()** vô hạn cho việc điền một địa điểm.
- Có timeout/cancellation khi màn hình rời đi, app nền hoặc user đổi tài khoản.
- Khi nhận fix, **kiểm tra action ID, owner, session và horizontalAccuracy/timestamp** trước khi commit; ví dụ mới chỉ trả candidate.
- Lỗi trong **didFailWithError** cần được phân loại bằng mã lỗi thực tế ở bản triển khai, không log tọa độ hoặc thông tin nhạy cảm.

### 8.3. Kiểm tra độ chính xác trên iOS

~~~swift
import CoreLocation

func isUsableLocation(
    _ location: CLLocation,
    now: Date,
    maxAge: TimeInterval,
    maxHorizontalError: CLLocationAccuracy
) -> Bool {
    guard location.coordinate.latitude.isFinite,
          location.coordinate.longitude.isFinite,
          (-90.0...90.0).contains(location.coordinate.latitude),
          (-180.0...180.0).contains(location.coordinate.longitude),
          location.horizontalAccuracy >= 0,
          location.horizontalAccuracy <= maxHorizontalError else {
        return false
    }

    let age = now.timeIntervalSince(location.timestamp)
    return age >= 0 && age <= maxAge
}
~~~

**maxAge và maxHorizontalError là tham số nghiệp vụ**, không có một cặp số đúng cho tất cả use cases. Khi lấy vị trí gần đúng và ngưỡng maxHorizontalError quá chặt, app có thể không chấp nhận kết quả dù user đã cho quyền reduced; cần UX giải thích và **nhập tay/chọn marker** thay vì ép người dùng đổi quyền.

### 8.4. Temporary full accuracy chỉ cho thao tác có nhu cầu

~~~swift
func askForTemporaryPrecision(
    manager: CLLocationManager,
    completion: @escaping (Bool) -> Void
) {
    // Chỉ gọi khi user đã hiểu mục đích và chức năng cần precise.
    manager.requestTemporaryFullAccuracyAuthorization(
        withPurposeKey: "ConfirmInspectionSite"
    ) { _ in
        // Callback không tự có nghĩa user cấp full accuracy.
        completion(
            manager.accuracyAuthorization == .fullAccuracy
        )
    }
}
~~~

Đoạn code yêu cầu **API available trên iOS tương ứng**, purpose dictionary Info.plist và xử lý callback/UI theo thread/actor phù hợp. Nếu người dùng vẫn reduced accuracy, **không lặp prompt**; cho phép cách hoàn tất hợp pháp khác. Nếu sản phẩm không cần precise, đừng gọi API này.

### 8.5. Quay về từ Settings

Với SwiftUI, theo dõi **scenePhase** hoặc lifecycle tương đương để refresh authorization/accuracy/availability:

~~~swift
import SwiftUI
import CoreLocation

struct LocationEntryView: View {
    @Environment(\.scenePhase) private var scenePhase
    @State private var statusText = "Chưa kiểm tra quyền"

    var body: some View {
        VStack {
            Text(statusText)
            Text("Bạn cũng có thể nhập địa điểm thủ công.")
        }
        .onAppear {
            refreshStatus()
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active {
                refreshStatus()
            }
        }
    }

    private func refreshStatus() {
        let status = CLLocationManager.authorizationStatus()
        statusText = String(describing: status)
    }
}
~~~

Ví dụ sử dụng cú pháp **onChange** của một số bản SwiftUI mới; với deployment target cũ phải dùng overload thích hợp. Code chỉ minh họa recheck, **không tự yêu cầu quyền hoặc start location** trong onAppear/onChange. Trong sản phẩm, dùng coordinator để quan sát trạng thái và render thông điệp UX theo quyền/trạng thái, không hiển thị tên enum nội bộ cho người dùng.

### 8.6. Mở Cài đặt ứng dụng từ iOS

~~~swift
import UIKit

func openAppSettingsFromUserAction() {
    guard let url = URL(
        string: UIApplication.openSettingsURLString
    ) else { return }

    UIApplication.shared.open(url)
}
~~~

Chỉ gọi khi người dùng **chọn mở Settings** và từ context app phù hợp (không giả áp dụng trong extension). Khi quay lại, kiểm tra lại status; không hứa sẽ luôn bật được location nếu device bị restricted.

### 8.7. iPad nhiều scene và background callback

Nếu ứng dụng cho mở hai cửa sổ biên bản:

- Một scene có thể đang chỉnh báo cáo R-101, scene kia xem bản đồ khác.
- OS location authorization thường là quyền ở mức app/system; **permission thay đổi tác động các scene**, nhưng UI action của mỗi scene có owner riêng.
- Callback của R-101 không được điền tọa độ vào màn hình R-202 chỉ vì scene khác được active.
- Khi scene bị hủy, hủy hoặc bỏ kết quả tác vụ liên quan; không giữ UIViewController/WindowScene trong singleton location service quá lâu.
- Không tự start location ở mọi scene khi **authorizedWhenInUse** thay đổi.

**Một quyền chung không có nghĩa các tác vụ UI và dữ liệu dùng chung owner.**

## 9. Khi nào thực sự cần quyền vị trí nền?

### 9.1. Một lần điền địa điểm không cần Always

Với nút **“Lấy vị trí hiện tại”** trong form, app có thể thực hiện một lần khi foreground và kết thúc. Những hành vi sau **không hợp lý nếu chỉ phục vụ form này**:

- Xin **ACCESS_BACKGROUND_LOCATION** ngay trong onboarding.
- Xin iOS **Always** khi người dùng chỉ muốn điền một tọa độ.
- Giữ service liên tục đọc vị trí sau khi rời màn hình.
- Ghi lại đường đi của người dùng trong thời gian không liên quan.
- Dùng notification để giấu một tracker chạy nền.

**Background permission làm tăng rủi ro riêng tư và yêu cầu chính sách phát hành**, không phải cách chữa việc API location foreground chạy chậm.

### 9.2. Ví dụ có thể cần background

Một số sản phẩm hợp lệ có nhu cầu:

1. Ứng dụng dẫn đường đang thực hiện một hành trình.
2. Nhắc việc dựa trên **geofencing** người dùng chủ động bật.
3. Theo dõi hoạt động trong khuôn khổ nghiệp vụ đã công bố và được phép.
4. Chức năng an toàn đặc biệt có mục đích/điều kiện rõ và được review theo OS/store/legal.

Không có trường hợp nào tự cho phép “thu thập không giới hạn, vô thời hạn”. Phải xác định **khi nào bắt đầu/dừng**, thông báo, retention, khả năng user tắt và môi trường tài khoản/thiết bị.

### 9.3. Android background permission là một luồng riêng

Trên Android hỗ trợ các yêu cầu hiện đại, **ACCESS_BACKGROUND_LOCATION** có cơ chế yêu cầu/cấp quyền và UI khác với foreground. App phải nhận được **foreground location** phù hợp trước, giải thích nhu cầu background riêng, không mong một lần request đồng thời mọi quyền sẽ tạo grant Always.

Hạn chế **foreground service** và khả năng khởi chạy service từ nền còn phụ thuộc phiên bản/target/type và các điều kiện runtime. Ngay cả khi background location được cấp, OS vẫn có thể hạn chế tần suất updates và lịch chạy.

Một checklist riêng cho use case thật:

| Điều kiện | Cần kiểm chứng |
| --- | --- |
| Mục đích background thật | Người dùng nhìn thấy lợi ích và bật chủ động. |
| Foreground permission | Đã được cấp và app xử lý approximate/precise. |
| Background access | Đã qua luồng OS/phạm vi đúng; không suy từ fine. |
| Foreground service type/notification | Phù hợp target SDK và chính sách hiện hành. |
| User rút quyền | Dừng thu thập mới và xử lý trạng thái đúng. |
| User kết thúc tác vụ | Không tiếp tục tracking vô thời hạn. |
| Data retention/export | Có chính sách rõ và quyền kiểm soát. |

### 9.4. iOS When In Use vs Always

Core Location có các quyền **When In Use** và **Always** cho các chức năng đáp ứng điều kiện OS. Việc gọi API requestAlwaysAuthorization không đảm bảo hệ thống luôn hiển thị ngay một lựa chọn “Always” và cấp ngay lập tức; **lời nhắc nâng quyền có thể diễn ra theo nhiều bước/điều kiện của iOS**. Phải theo dõi status thực, availability, entitlement và background modes.

Khi chỉ có When In Use hoặc permission bị giảm, **không tiếp tục thu thập vị trí nền như thể Always còn hiệu lực**. Nếu nghiệp vụ không thể chạy, UI nên nêu yêu cầu một cách trung lập và cho người dùng quyết định.

### 9.5. Đồng bộ dữ liệu đã thu thập không đòi permission định vị mới

Một lưu ý thường bị hiểu sai:

~~~text
T0: User có quyền, nhấn gắn vị trí; app lưu local draft.
T1: User tắt location permission.
T2: App cần đồng bộ draft đã lưu lên server.
~~~

Nếu dữ liệu vị trí đã được thu thập hợp lệ ở T0 và user cho phép gửi theo workflow, **đồng bộ file/draft đã lưu** không nhất thiết cần tiếp tục mở location API. Nhưng việc gửi có thể cần **session/backend authorization, consent/retention policy và mạng**. Ngược lại, một worker muốn **lấy tọa độ mới ở T2** không được xem grant T0 là đủ.

**Thu hồi OS location permission không tự động xóa mọi dữ liệu vị trí đã lưu trước đó**; chính sách xóa/giữ/chia sẻ có vòng đời và lựa chọn riêng cần thực thi rõ.

### 9.6. Rủi ro pin, hiệu năng và thông báo

Theo dõi location liên tục ảnh hưởng pin, tài nguyên và quyền riêng tư. Nếu tính năng cần cập nhật định kỳ:

- Chọn mức accuracy/update interval phù hợp, không mặc định nhanh nhất.
- Tạm dừng khi user dừng nhiệm vụ hoặc môi trường không đủ quyền.
- Không hứa update mỗi giây khi OS có thể trì hoãn background execution.
- Tránh lưu toàn bộ lịch sử vị trí nếu nghiệp vụ chỉ cần trạng thái mới nhất.
- Giải thích rõ icon/indicator/notification theo OS.

**Xin thêm quyền không giải quyết được mọi giới hạn pin và lịch chạy của hệ điều hành.**

## 10. Android và iOS: thiết kế trải nghiệm rationale có thể kiểm tra được

### 10.1. Một màn hình giải thích tốt phải trả lời bốn câu

Trước khi user chọn lấy vị trí, giao diện nên làm rõ:

1. **Dùng để làm gì?** Điền địa điểm biên bản R-101, hiển thị điểm gần mình, v.v.
2. **Dùng khi nào?** Khi người dùng nhấn nút, hay suốt hành trình đã bật?
3. **Dùng chính xác đến mức nào?** Gần đúng có đủ hay cần giải thích về precise?
4. **Có lựa chọn khác không?** Nhập địa chỉ, chọn marker, bỏ qua hoặc hủy.

Nếu có đồng bộ/chia sẻ:

5. **Dữ liệu sẽ được lưu/gửi tới ai, trong thời gian nào?** Một trường tọa độ trong báo cáo nội bộ khác với lịch sử liên tục trên máy chủ.

### 10.2. Mẫu nội dung UI cho điền địa điểm

> **Thêm địa điểm vào biên bản**  
> Khi bạn chọn “Lấy vị trí hiện tại”, ứng dụng sẽ đề xuất địa điểm dựa trên vị trí thiết bị. Bạn có thể xem và chỉnh lại vị trí trước khi lưu. Bạn cũng có thể nhập địa chỉ hoặc chọn một điểm trên bản đồ mà không cần cấp quyền.
>
> **[Lấy vị trí hiện tại] [Nhập địa điểm] [Hủy]**

Nội dung mẫu **không được khẳng định “không lưu vị trí”** nếu app thật sự ghi tọa độ vào biên bản. Khi tính năng có dữ liệu gửi server hoặc chia sẻ, bổ sung thông tin thực tế về nơi lưu và người được quyền xem.

### 10.3. Khi user chỉ cấp vị trí gần đúng

Một thông điệp:

> “Thiết bị chỉ cung cấp vị trí gần đúng. Bạn có thể dùng khu vực này hoặc kéo điểm ghim tới nơi cần ghi trong biên bản.”

Tránh:

> “Vị trí chính xác: 10.xxxxxx, 106.xxxxxx.”

Việc số tọa độ có nhiều chữ số thập phân **không chứng minh dữ liệu chính xác**. Một tọa độ gần đúng vẫn có thể được biểu diễn bằng nhiều chữ số.

### 10.4. Khi quyền bị từ chối

Một phiên bản không ép buộc:

> “Bạn chưa cho phép lấy vị trí từ thiết bị. Biên bản vẫn có thể được lưu với địa điểm nhập thủ công.”
>
> **[Nhập địa điểm] [Mở Cài đặt] [Để sau]**

Nút mở Settings chỉ phù hợp khi **thiếu permission**, không nhất thiết giải quyết được **không có fix/hardware unavailable**. Với restricted/managed device, cần nói rõ giới hạn thay vì hướng mọi trường hợp tới Settings.

### 10.5. Sau khi permission đã granted

Đừng hiển thị rationale như thể chưa từng cấp quyền mỗi khi user nhấn nút. Một lần nhấn khi app có quyền phù hợp có thể:

~~~text
User chooses "Lấy vị trí"
  -> kiểm tra lại OS permission
  -> lấy một fix
  -> hiển thị marker dự kiến
  -> user xác nhận
~~~

**Không tự động thu thập liên tục** chỉ vì trước đây user đã cho phép dùng trong app.

### 10.6. Rationale và lời nhắc của OS phải thống nhất

Android permission dialog hiển thị lựa chọn do hệ điều hành kiểm soát; iOS đọc purpose string từ Info.plist. Nội dung custom UI, Info.plist, Play/App Store privacy disclosures và hành vi thực phải nhất quán.

Ví dụ, không được ghi **“chỉ lấy một lần”** rồi giữ background location tracker; cũng không được nói **“vị trí chỉ trên máy”** nếu app upload coordinates vào server. Kiểm thử cần đối chiếu **text, API calls, database và network** chứ không chỉ screenshot prompt.

### 10.7. Accessibility và localization

Rationale phải sử dụng ngôn ngữ dễ hiểu, nút có nhãn rõ và hoạt động với:

- TalkBack/VoiceOver và tiêu điểm sau system prompt.
- Dynamic Type/cỡ chữ lớn, màn hình nhỏ.
- Chế độ high contrast, dark mode.
- Dịch ngôn ngữ chính xác, tránh cụm mơ hồ như “GPS bắt buộc”.
- Quyết định từ chối không bị ẩn ở góc khó thao tác.
- Tương tác bằng bàn phím/switch control nếu ứng dụng hỗ trợ.

**Không dùng màu đỏ hoặc overlay che nút Từ chối trên OS dialog.** Ứng dụng cũng không được giả giao diện system permission prompt bằng một màn hình được thiết kế gây nhầm lẫn.

### 10.8. Khi nào không cần rationale riêng?

Nếu người dùng đang trên màn hình “Lấy vị trí của tôi”, nút có mô tả rõ và hệ điều hành sẽ hiển thị một permission prompt có purpose string thích hợp, có thể **không cần thêm custom modal**. Một in-context explanation gần nút có thể đủ. Nguyên tắc: **đúng thông tin, đúng lúc, ít ma sát**; không biến privacy thành một chuỗi modal dài gây mệt mỏi.

## 11. Phân loại lỗi: quyền, dịch vụ, tọa độ và định vị bản đồ

### 11.1. Một kết quả location có nhiều trạng thái hơn success/failure

Với nghiệp vụ lấy một vị trí hiện tại, một model phù hợp:

~~~kotlin
sealed interface CurrentLocationState {
    data object Idle : CurrentLocationState
    data object NeedsExplanation : CurrentLocationState
    data object PermissionRequesting : CurrentLocationState
    data object PermissionDenied : CurrentLocationState
    data object PolicyRestricted : CurrentLocationState
    data object ServicesDisabled : CurrentLocationState
    data object Acquiring : CurrentLocationState
    data object FixUnavailable : CurrentLocationState
    data object FixStale : CurrentLocationState
    data class ProposedFix(
        val latitude: Double,
        val longitude: Double,
        val horizontalErrorMeters: Double?,
        val precision: PrecisionMode
    ) : CurrentLocationState
    data object Cancelled : CurrentLocationState
}

enum class PrecisionMode {
    APPROXIMATE, PRECISE
}
~~~

**Đây là state UI dựa trên một số điều kiện**, không phải API đọc permission chung. Một device có thể vừa có coarse-only permission, vừa tắt Location Services; app cần quyết định state nào hiển thị trước, không làm mất nguyên nhân trong diagnostic.

### 11.2. Bảng phân loại lỗi và cách xử lý

| Hiện tượng | Kiểm tra | Hành vi app |
| --- | --- | --- |
| OS chưa từng hỏi | Check authorization status và lịch sử UI phù hợp. | Giải thích khi user nhấn, request. |
| User Denied | Android coarse/fine denied; iOS denied. | Fallback; Settings do user chọn. |
| Device Restricted | iOS restricted/MDM policy; Android quản trị hạn chế. | Thông báo giới hạn, không request loop. |
| Location Services OFF | Thiết lập vị trí cấp thiết bị tắt. | Cho bật services hoặc nhập tay, không gọi là thiếu app permission. |
| Có grant, getCurrentLocation trả null | Không có fix hợp lệ, provider unavailable. | Retry/cancel/manual, không tạo (0,0). |
| Fix cũ | Timestamp không đáp ứng maxAge của feature. | Hiển thị stale/try again, không tự gắn như “hiện tại”. |
| Accuracy lớn | Fix hợp lệ nhưng độ chính xác thấp. | Hiển thị approximate, cho điều chỉnh pin. |
| Không có Internet | Có thể thiếu tiles/geocoding/routing; location fix cũng có thể bị ảnh hưởng tùy provider. | Tách lỗi mạng/bản đồ khỏi permission, cho offline/manual. |
| Reverse geocoding không có địa chỉ | Dịch vụ geocoding lỗi/không khớp. | Cho giữ tọa độ/marker hoặc nhập địa chỉ. |
| User rời form | UI action owner không còn. | Hủy/bỏ callback, không điền dữ liệu vào form khác. |
| Backend 403 khi lưu | Quyền sửa biên bản không còn. | Không upload/sửa trái quyền; giữ local draft theo policy. |

**Tắt mạng không luôn làm mọi API location không dùng được**, vì một số provider có thể có GPS/cached signals. Ngược lại, có mạng không bảo đảm vị trí hiện tại được cấp quyền hoặc có fix. Tránh hiển thị “Kiểm tra kết nối Internet” cho mọi lỗi định vị.

### 11.3. Vị trí “hiện tại” cần tiêu chí thời gian

Một fix có thể có:

~~~text
fix.timestamp = T0
user.requestedAt = T1
age = T1 - T0
accuracy = 600 meters
~~~

Ứng dụng phải nêu policy, ví dụ chỉ dùng fix mới đủ gần thời điểm yêu cầu hoặc có bước xác nhận khi fix cũ. Không có một ngưỡng **age/accuracy** chung cho định vị cửa hàng, cứu hộ, giao hàng và báo cáo hiện trường. Tính năng nghiêm ngặt hơn cần **validation khác**, không chỉ gọi Priority.PRIORITY_HIGH_ACCURACY rồi coi mọi kết quả là đủ tốt.

### 11.4. Đọc tọa độ không phải thao tác geocoding

Một pipeline có thể có:

~~~mermaid
flowchart LR
    A["Permission + Location Service"] --> B["Latitude / Longitude / Accuracy"]
    B --> C["Marker trên bản đồ"]
    B --> D{"Cần tên địa chỉ?"}
    D -->|Có| E["Reverse geocoding service"]
    D -->|Không| F["User xác nhận tọa độ"]
    E --> G["Địa chỉ gợi ý, có thể không chính xác"]
    G --> H["User kiểm tra/chỉnh địa điểm"]
~~~

Khi reverse geocoding cần gửi tọa độ ra mạng, **đưa thao tác đó vào privacy flow**: xác định nhà cung cấp, phạm vi dữ liệu và retention phù hợp. Một tên đường được trả về không chứng minh user đứng đúng trước số nhà đó.

### 11.5. Camera và bản đồ không phải bằng chứng chống giả mạo vị trí

Nếu ứng dụng cần xác minh một vị trí vì mục đích nghiệp vụ nghiêm ngặt, chỉ dựa vào tọa độ do thiết bị trả về là **chưa đủ**. Thiết bị có thể giả lập/mô phỏng vị trí, GPS drift hoặc bị can thiệp. Android/iOS có những tín hiệu giúp phát hiện một số hình thức mock, nhưng không có API phổ quát đảm bảo tọa độ “không thể giả”.

**Không dùng vị trí thô làm căn cứ quyết định trừng phạt/cấm tài khoản mà không có chính sách xác minh phù hợp.** Đối với công việc ghi chép, ưu tiên ghi nguồn/phương pháp nhập vị trí và cho người dùng xác nhận sự khác biệt.

### 11.6. Số chữ số thập phân không phải độ chính xác

Ví dụ tọa độ minh họa được hiển thị tới sáu chữ số sau dấu thập phân, nhưng provider báo sai số ngang 1.000 mét. Việc render nhiều chữ số **không nâng độ chính xác lên cấp centimet**. UI nên ưu tiên **mô tả khu vực/độ chính xác ước tính** theo nghiệp vụ thay vì tạo ấn tượng sai từ precision của kiểu Double.

### 11.7. Người dùng chọn marker thì không cần giả location API thành công

Khi người dùng nhập tay hoặc chọn trên bản đồ:

- UI thể hiện **điểm do người dùng chọn**, không ghi “định vị tự động thành công”.
- Backend có thể lưu **inputMethod=MANUAL/MAP_SELECTION**.
- Không cần xin quyền location thiết bị chỉ để lưu một điểm người dùng cung cấp.
- Nếu cần kiểm tra địa chỉ thật, thực hiện xác minh/validation riêng, không cố request location permission để “chứng thực”.

## 12. Vòng đời ứng dụng và xử lý kết quả permission đến muộn

### 12.1. Callback bất đồng bộ có thể trở về sau khi người dùng đổi ý

Giả sử:

~~~text
T0: User A mở biên bản R-101, nhấn "Lấy vị trí".
T1: App request system permission.
T2: User đổi sang một biên bản khác hoặc logout.
T3: OS trả GRANTED.
T4: App không được tự gắn vị trí vào R-202 hoặc account B.
~~~

**Permission grant là trạng thái OS cho app**, không phải authorization để sửa mọi tài nguyên của account hiện tại. Khi request result đến, kiểm tra **action ID, current report ID, session generation** trước khi tiếp tục.

### 12.2. Một bộ trạng thái tác vụ đủ để chặn race

~~~text
PendingLocationAction
  id: unique event ID
  accountScope: account A
  reportId: R-101
  createdAt: timestamp
  phase: WAITING_FOR_PERMISSION | ACQUIRING | PREVIEW | CONSUMED

On permission callback:
  if currentAccount != accountScope -> CANCEL
  if currentReport != reportId -> CANCEL or keep in dedicated flow
  if actionId != activeActionId -> IGNORE stale result
  if permission != authorized -> FALLBACK
  else -> request ONE fix

On location fix:
  recheck owner/session and result validity
  -> present candidate to user, not direct commit
~~~

Không giữ raw latitude/longitude trong **SavedStateHandle/SceneStorage** chỉ để vượt login/process death nếu ứng dụng không có mục đích/lưu trữ phù hợp. Nếu cần giữ một **draft vị trí đã được user xác nhận**, dùng repository và policy bảo vệ thay vì route argument lộ dữ liệu.

### 12.3. Android Activity recreation

Android Activity có thể recreate do rotation, configuration change hoặc process death. **Activity Result API** giúp liên kết kết quả với lifecycle phù hợp, nhưng vẫn phải:

1. Đăng ký launcher ổn định trong owner phù hợp.
2. Tránh tạo nhiều request vì Compose recomposition.
3. Không dựa vào một tham chiếu View đã bị hủy.
4. Khi process restart, **đọc quyền lại từ OS** và khôi phục form đã lưu bền.
5. Không tự bắt đầu đo vị trí sau restore nếu không còn user action hợp lệ.

**Rotation không đồng nghĩa process death.** Test riêng mỗi trường hợp và nêu điều kiện đã xảy ra thật.

### 12.4. iOS scenePhase và CLLocationManager owner

Trong SwiftUI/iPadOS:

- Khi scene active trở lại sau Settings, **refresh authorizationStatus/accuracyAuthorization**.
- Với nhiều scene, giữ **pending location action** theo owner của scene/form.
- Khi một scene đóng, hủy hoặc bỏ callback của scene đó.
- Không để singleton location manager tự điều hướng UIViewController khi không còn scene owner.
- **Delegate callback** không tự xác nhận user vẫn muốn vị trí đã lấy trước khi chuyển màn hình.

Ở các bản iOS mới, app còn cần xét Swift concurrency/actor isolation khi cập nhật UI từ callback; **không cập nhật state UI từ thread không phù hợp**.

### 12.5. Permission bị thu hồi giữa thao tác

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant App as Ứng dụng
    participant OS as Hệ điều hành
    participant Repo as Repository
    User->>App: Nhấn Lấy vị trí R-101
    App->>OS: Check + request permission nếu cần
    OS-->>App: Cho phép (có thể coarse/reduced)
    App->>OS: Request one fix
    User->>OS: Tắt quyền trong Settings
    OS-->>App: Error / null / callback muộn tùy OS
    App->>App: Recheck permission, action owner, validity
    App-->>User: Fallback hoặc ứng viên có thể xác nhận
    App->>Repo: Chỉ lưu khi user xác nhận và còn đúng account
~~~

OS không bảo đảm **một callback revoke duy nhất theo cùng thứ tự trên mọi phiên bản**. Code phải xử lý ngoại lệ, cancellation, device unavailable và recheck chứ không chỉ dựa một event “quyền đã đổi”.

### 12.6. Hủy thao tác không làm hệ điều hành thu hồi quyền

User nhấn **Hủy** trong app sau khi đã cho phép location:

- App cần **dừng/hủy tác vụ lấy fix**, bỏ kết quả đến muộn và không lưu vị trí.
- OS permission vẫn có thể còn được cấp vì **hủy một tác vụ không đồng nghĩa revoke permission**.
- Lần sau user nhấn lấy vị trí, app có thể dùng permission hiện có nhưng vẫn phải kiểm tra.
- Không yêu cầu user mở Settings để revoke mỗi lần họ hủy một tác vụ trong app.

### 12.7. Một lần lấy vị trí khác với theo dõi hành trình

Khi rời màn hình điền địa điểm, one-shot request nên được kết thúc hoặc huỷ. Một tracker dẫn đường có thể tiếp tục trong phạm vi user/OS cho phép. **Hai tính năng không được chia sẻ mặc định một tác vụ location updates vĩnh viễn**; phải quản lý owner, tần suất và quyền truy cập theo từng use case.

### 12.8. Khi app đang offline

Không có mạng, thiết bị vẫn có thể có location fix tùy provider; nhưng tile map, geocoding hoặc gửi server có thể không sẵn. Thiết kế nên:

~~~text
Permission Granted + Fix Available + Offline
    -> đề xuất marker
    -> user xác nhận
    -> lưu nháp local an toàn
    -> sync sau theo auth/consent

Permission Denied + Offline
    -> nhập địa điểm thủ công
    -> vẫn lưu nháp
~~~

Đừng diễn giải thiếu mạng thành “không có permission”, hoặc gọi **local save** là “server đã nhận tọa độ”.

## 13. Quyền riêng tư, bảo mật và tối thiểu hóa dữ liệu vị trí

### 13.1. Vị trí có thể là dữ liệu rất nhạy cảm

Vị trí chính xác hoặc lịch sử vị trí có thể tiết lộ nơi ở, nơi làm việc, lịch sinh hoạt, các lần ghé thăm và quan hệ cá nhân. Mức nhạy cảm còn phụ thuộc bối cảnh: một tọa độ trong biên bản nội bộ có thể ảnh hưởng nhiều người hơn vị trí trên bản đồ chỉ hiển thị ở máy.

Thiết kế privacy phải xét **thu thập, hiển thị, lưu local, backup, truyền mạng, chia sẻ, retention và xóa**, không kết thúc ở màn hình xin quyền.

### 13.2. Dùng quyền ít nhất, thời gian ngắn nhất

Với “điền địa điểm”:

- Request khi user nhấn **Lấy vị trí hiện tại**.
- Dùng one-shot fix, không giữ tracker liên tục.
- Chấp nhận coarse/reduced accuracy nếu nghiệp vụ cho phép.
- Cho xác nhận trước khi lưu.
- Nếu chỉ cần tên khu vực, xem xét **không lưu tọa độ chính xác** sau khi đã chọn khu vực.
- Không giữ lịch sử nhiều fix để “phân tích sau” nếu không có purpose.

Không thu thập dữ liệu liên tục để bù cho một API chưa hoạt động trong một lần thử. Không gửi raw location vào analytics chỉ để đo tỷ lệ thành công prompt.

### 13.3. Lưu dữ liệu với metadata cần thiết

Nếu feature có lý do lưu một điểm:

~~~text
ReportLocation:
  reportId: R-101
  ownerScope: A / team-1
  latitude: optional
  longitude: optional
  locationLabel: optional
  selectionMethod: DEVICE | MAP | MANUAL
  horizontalAccuracyMeters: optional
  capturedAt: optional
  userConfirmedAt: optional
  disclosureVersion: product-dependent
~~~

Không phải mọi trường đều bắt buộc; ví dụ **manual text** không cần latitude/longitude. Nếu accuracy không sẵn, lưu null thay vì 0 mét. Nếu user di chuyển pin, đánh dấu đúng selectionMethod, không giữ metadata làm người đọc tưởng đó là tọa độ máy đo đã được xác nhận.

### 13.4. Phân vùng theo tài khoản và quyền nghiệp vụ

Nếu account A có biên bản R-101, account B không có quyền:

1. Grant location của OS có thể vẫn tồn tại vì nó cấp ở phạm vi ứng dụng.
2. Nhưng **tọa độ vừa thu thập cho A** không được tự chuyển sang B.
3. Repository lưu/đọc theo owner account/team/report.
4. Backend vẫn cần xác thực/kiểm tra object-level permission khi upload.
5. Callback muộn từ A không được dùng access token B.
6. Image/map caches và recent locations cũng phải xử lý cross-account isolation theo policy.

**OS location permission không thay thế backend authorization**. Việc ẩn nút “Sửa” trên UI không đủ chứng minh API đã chặn request của B.

### 13.5. Đừng lưu vị trí trong URL và analytics không cần thiết

Tránh đưa tọa độ chính xác vào:

- URL chứa query parameters chia sẻ công khai.
- Logcat/OSLog/crash reports.
- Analytics event labels hoặc breadcrumbs.
- Push notification hiện trên màn hình khóa.
- Clipboard không cần thiết hoặc screenshot debug gắn tài khoản thật.
- Third-party map/geocoding requests ngoài mục đích đã công bố.

Ví dụ telemetry giảm rủi ro:

~~~text
event=location_permission_flow
platform=android
feature=report_location
requested_scope=foreground
result=APPROXIMATE

event=location_fix_result
feature=report_location
result=TIMEOUT
elapsed_ms=4200
~~~

Các con số telemetry chỉ là minh họa cấu trúc, **không phải đo thực**. Không ghi **raw latitude/longitude, địa chỉ cá nhân, route, email, session token**. Khi cần chẩn đoán lỗi, dùng **synthetic/test coordinates** và trace ID có kiểm soát.

### 13.6. Dữ liệu thu thập trước khi thu hồi quyền

Giả sử:

~~~text
T0: User A cấp When In Use, lấy vị trí và xác nhận lưu R-101.
T1: User A tắt quyền Location trong Settings.
T2: App mở lại R-101.
~~~

**Tắt quyền Location có nghĩa không được lấy vị trí mới ngoài phạm vi cho phép**. Nó không tự động xóa một điểm đã lưu trong report hoặc server. Nếu app cho xóa/không chia sẻ vị trí đã ghi, phải có **luồng xóa dữ liệu và backend semantics** riêng. Không hứa “tắt location sẽ xóa mọi dấu vết” nếu sản phẩm không thực thi như vậy.

### 13.7. Quyền nền và dữ liệu vị trí cần rà soát chính sách

Background location/Always có thể chịu yêu cầu nghiêm ngặt về purpose, nội dung disclosure và quy định cửa hàng ứng dụng hoặc pháp luật tùy khu vực. Đội phát triển phải xem tài liệu **Play Console/App Store privacy guidelines hiện hành**, chính sách tổ chức và yêu cầu địa phương trước release. Không xem một API gọi thành công là bằng chứng sử dụng hợp pháp cho mọi mục đích.

### 13.8. Kiểm thử riêng tư không phải chỉ kiểm tra prompt

Một test privacy có thể:

~~~text
1. Chỉ mở màn hình danh sách, không nhấn Lấy vị trí.
2. Kiểm tra không có location request/updates không cần thiết.
3. Nhấn Lấy vị trí và cấp Approximate.
4. App chỉ hiển thị near-approximate + lời giải thích.
5. User chọn Hủy thay vì Xác nhận.
6. Repository không tạo ReportLocation mới.
7. Network không upload điểm thử này.
8. Logs không chứa tọa độ.
~~~

**System dialog không thay thế kiểm tra data flow**. Một ứng dụng có thể xin quyền đúng lúc nhưng vẫn vi phạm mục đích nếu tự động upload dữ liệu sau khi user hủy thao tác.

## 14. Tổ chức kiểm thử vị trí trên thiết bị Android/iOS thật

### 14.1. Unit test và device test có mục tiêu khác nhau

| Tầng | Kiểm thử được | Chưa đủ để chứng minh |
| --- | --- | --- |
| **Unit test với fake permission gateway** | Reducer/state chuyển đúng khi Denied/Approximate/Granted. | System prompt thật và quyết định OS. |
| **UI test với fake location provider** | Hiển thị rationale, nút nhập tay, không tự lưu khi hủy. | Location Services/GPS thật, When In Use/Always của thiết bị. |
| **Android instrumentation** | Activity Result callback, giao diện, lifecycle trên OS test. | Mọi OEM hoặc background permission trên mọi API level. |
| **iOS XCUITest** | Luồng UI, scene, app state/system alerts trong môi trường được kiểm soát. | Tất cả iOS versions và policy device quản lý. |
| **Thiết bị thật** | OS settings, permission mode, provider fix, sensor, mạng và lifecycle quan sát được. | Tính chính xác GPS tuyệt đối hoặc tính hợp pháp mọi mục đích. |
| **Backend/API security test** | Account B không thể sửa vị trí R-101. | Người dùng đã hiểu và có quyền OS. |

Một app có thể đạt unit test nhưng thất bại khi user thay permission ngoài app, hoặc đạt system prompt nhưng tự động lưu tọa độ vào account sai. Cần **bằng chứng ở nhiều tầng**.

### 14.2. Ma trận thiết bị tối thiểu theo mục tiêu sản phẩm

Không có một bộ thiết bị cố định đúng cho mọi app. Nhóm có thể chọn:

| Nhóm | Lý do |
| --- | --- |
| **Android hiện đại có Approximate/Precise và one-time** | Kiểm tra lựa chọn giới hạn, lifecycle và Settings. |
| **Android với phiên bản thấp nhất còn hỗ trợ** | Xem tương thích permission API, location provider và request flow. |
| **Android OEM khác nếu có người dùng thực** | Khác biệt UI Settings, tiết kiệm pin và policy nền. |
| **iPhone hỗ trợ Reduced/Full Accuracy** | Kiểm tra When In Use, denied/restricted và temporary full accuracy nếu dùng. |
| **iPhone/iPad ở deployment target cũ hơn** | Kiểm tra availability và UI iOS đời khác. |
| **iPad nhiều scene nếu app hỗ trợ** | Kiểm tra permission dùng chung nhưng pending action theo scene. |
| **Thiết bị MDM/work profile nếu khách hàng doanh nghiệp cần** | Phân biệt restricted/policy với user denied. |

**Không ghi “đã thử Android 12–15 và iOS 17–18” nếu chưa thực sự có evidence cho từng môi trường**. Mỗi test cần ghi OS version/model/build, target SDK hoặc deployment target, chính sách thiết bị và kết quả cụ thể.

### 14.3. Dữ liệu và tài khoản thử

Tạo các tài khoản, báo cáo và vị trí **hoàn toàn giả**:

~~~text
App: FieldNotes Test (ví dụ minh họa)
Account A: technician-A, workspace W-1
Account B: technician-B, workspace W-2
Report: R-101 thuộc A/W-1
R-101 fields: title, text, optional location
Location selected by user: test-map-pin-01
Location provider: fake / real-device mode
Network: online hoặc offline theo từng ca
Permission: reset và xác minh trước khi chạy
~~~

Không dùng vị trí nhà riêng, cơ sở nhạy cảm, tài khoản cá nhân hay tọa độ di chuyển thật làm dữ liệu phát hành trong bug ticket. Nếu test GPS thực, chỉ lưu evidence tối thiểu, không công khai trace đường đi hoặc ảnh chứa địa chỉ thực.

### 14.4. Reset permission và xác minh precondition

Trước mỗi test:

1. Xác minh quyền location của app trong OS Settings và trạng thái qua API.
2. Xác minh **Location Services** đang bật/tắt đúng fixture.
3. Trên Android 12+ (nếu hỗ trợ), kiểm tra Precise vs Approximate.
4. Trên iOS 14+ (nếu hỗ trợ), kiểm tra Precise Location ON/OFF, When In Use/Always.
5. Phân biệt **lần chưa hỏi** và **đã Denied**; không mặc định uninstall có cùng tác dụng reset mọi OS.
6. Reset backend account/report scope nếu ca liên quan authorization.
7. Xác nhận app ở foreground/background/terminated theo precondition.

**Uninstall/reinstall có thể không tạo đúng một trạng thái fresh trên mọi OS do backup/history/policy**. Dùng cơ chế reset privacy phù hợp môi trường QA và quan sát status thực trước khi ghi rằng đó là lần đầu xin quyền.

### 14.5. Chạy ca “trước khi xin quyền”

~~~text
Precondition: user chưa dùng tính năng lấy vị trí.
Steps:
  1. Mở app.
  2. Mở danh sách báo cáo.
  3. Mở R-101 và sửa phần văn bản.
  4. Chưa bấm Lấy vị trí.
Expected:
  - không xuất hiện system location prompt không liên quan;
  - không gọi location updates trong background;
  - không ghi tọa độ vào R-101;
  - có cách nhập địa điểm/chọn marker.
~~~

Đây là một ca quan trọng: **kiểm thử quyền không chỉ về cách app phản ứng sau prompt, mà còn về những lúc app không nên xin quyền**.

### 14.6. Chạy ca Android Approximate/Precise

~~~text
Fixture A: user chỉ cho Approximate.
  -> App nhận scope coarse/approximate.
  -> UI nêu vị trí gần đúng.
  -> Nếu report cần precise, có giải thích/fallback phù hợp.

Fixture B: user cho Precise.
  -> App có thể yêu cầu high-accuracy fix.
  -> Kiểm tra horizontal accuracy/timestamp.
  -> Không suy mọi fix đều chính xác.

Fixture C: user đổi Precise -> Approximate trong Settings.
  -> App recheck khi trở lại và trước thao tác mới.
  -> Không dùng scope/stored fix cũ như precise.
~~~

Ba fixture độc lập, không coi “đã bật location” là đủ để đánh dấu cả ba PASS.

### 14.7. Chạy ca iOS Reduced/Full

~~~text
Fixture I1: user chọn When In Use, Precise Location OFF.
  -> app đọc authorization + reducedAccuracy.
  -> UI near-approximate, không yêu cầu full vô cớ.

Fixture I2: user chọn When In Use, Precise Location ON.
  -> app kiểm tra fullAccuracy, location fix quality.

Fixture I3: user Denied hoặc Restricted.
  -> fallback hoặc policy messaging, không request loop.

Fixture I4: temporary full accuracy nếu sản phẩm thật sự có.
  -> purpose key đúng; user có thể từ chối;
  -> app recheck accuracyAuthorization sau callback.
~~~

Với iPhone không hỗ trợ một API/permission mode, ghi **NOT APPLICABLE/NOT RUN** theo hệ thống báo cáo, không giả lập grant mà OS không có.

### 14.8. Chạy ca revoke trong Settings

~~~text
T0: A mở R-101, location permission granted.
T1: App vào nền.
T2: User mở OS Settings, thu hồi location cho app.
T3: Quay về app, nhấn Lấy vị trí.
Expected:
  - app đọc lại quyền;
  - không dùng callback/fix cũ làm vị trí hiện tại;
  - không crash hoặc request loop;
  - R-101 text draft được giữ;
  - có nhập tay/chọn trên bản đồ.
~~~

Chạy lại biến thể **Location Services OFF nhưng app permission vẫn granted**. Hai trường hợp không giống nhau và yêu cầu UI khác nhau.

### 14.9. Chạy ca no fix/low accuracy

**Không cần chủ động làm hỏng thiết bị hoặc đi tới khu vực nguy hiểm** để tạo lỗi. Ở tầng integration có thể dùng fake provider trả null/timeout/stale fix; trên thiết bị thật kiểm tra lỗi thực trong điều kiện an toàn. Kết luận test cần phân biệt:

- “Provider không có fix” và “OS permission denied”.
- “Fix trả về nhưng quá cũ” và “fix mới, accuracy lớn”.
- “Không có map tiles vì offline” và “tọa độ không thể được lấy”.

### 14.10. Mẫu báo cáo kết quả

~~~text
Test ID: Lxx
Platform/OS/device:
App build, min/target SDK or iOS deployment:
Location framework:
Permission state BEFORE:
Location Services state:
Accuracy mode:
Account/report scope:
User actions:
Expected permission + provider + UI + storage behavior:
Actual observed:
Evidence (redacted screenshots, logs, provider status):
Result: PASS / FAIL / NOT RUN
Known limitations:
~~~

Một screenshot popup “Allow” chỉ là evidence rằng prompt đã xuất hiện. **Nó chưa chứng minh app xử lý Deny/Settings/reduced accuracy, không thu thập ngoài ý muốn hoặc đã lưu dữ liệu đúng tài khoản.**

## 15. Kiến trúc permission và location repository có thể kiểm thử

### 15.1. Tách quyền OS khỏi location provider

Đề xuất:

~~~text
UI: Report Location Entry
  ├─ Explanation/Rationale UI
  ├─ Permission state + retry/manual choice
  └─ ProposedLocation + Confirm
              |
              v
LocationCoordinator (request owner, cancellation)
  ├─ LocationPermissionGateway
  │    Android: runtime permissions
  │    iOS: Core Location authorization
  ├─ LocationServicesGateway
  │    device services/capability
  └─ OneShotLocationProvider
       Android: fused/native
       iOS: CLLocationManager
              |
              v
ReportRepository
  ├─ local draft (owner/account scoped)
  └─ backend API (object authorization + optional sync)
~~~

**PermissionGateway** chỉ trả quyền/capability; không tự ghi tọa độ vào ReportRepository. **OneShotLocationProvider** chỉ trả location candidate; không quyết định được quyền sửa báo cáo. **ReportRepository** chỉ lưu khi người dùng xác nhận và owner hợp lệ.

### 15.2. Một permission snapshot là dữ liệu có tuổi thọ ngắn

Ví dụ:

~~~text
PermissionSnapshot:
  scope: FOREGROUND
  precision: APPROXIMATE
  servicesEnabled: true
  observedAt: timestamp
~~~

Snapshot này hữu ích để render UI, nhưng **không nên được persist rồi sử dụng để bypass OS check** sau khi app restart hoặc user thay Settings. Nguồn sự thật cho quyền OS là API/thiết lập OS tại thời điểm thao tác; snapshot chỉ để phát hiện UI cần refresh.

### 15.3. Kết quả domain có loại rõ

~~~kotlin
sealed interface GetCurrentLocation {
    data object MissingPermission : GetCurrentLocation
    data object Restricted : GetCurrentLocation
    data object ServicesOff : GetCurrentLocation
    data object Unavailable : GetCurrentLocation
    data object TimedOut : GetCurrentLocation
    data object Cancelled : GetCurrentLocation

    data class Candidate(
        val latitude: Double,
        val longitude: Double,
        val timestampMillis: Long,
        val accuracyMeters: Float?,
        val precision: PrecisionMode,
        val actionId: String
    ) : GetCurrentLocation
}
~~~

**Candidate không có nghĩa đã commit vào báo cáo**. UI còn cần xác nhận user, kiểm tra owner và save transaction. Nếu vị trí chỉ là **chọn marker trên bản đồ**, có thể dùng một loại input riêng mà không phụ thuộc permission.

### 15.4. Render state, không gọi request từ render

Một anti-pattern trong Compose/SwiftUI là:

~~~text
render:
  if permission missing:
    requestPermission()
~~~

Khi UI recomposition/scene reappear, nó có thể request nhiều lần, tạo prompt loop hoặc gọi API khi người dùng chưa chọn tính năng. Thay vào đó:

~~~text
render(state): chỉ vẽ UI
onUseLocationTap(): quyết định request
onPermissionResult(): cập nhật state, kiểm tra owner
onFixResult(): hiển thị candidate có độ chính xác
onConfirmTap(): lưu local đúng account
~~~

**Bên trong lifecycle callback có thể refresh quyền để hiển thị**, nhưng refresh không đồng nghĩa request prompt hay tự lấy fix.

### 15.5. Sự kiện và state khi user đổi account

Một nguồn lỗi:

~~~text
T0: account A, report R-101, requestId=52
T1: permission prompt/app location request pending
T2: account B đăng nhập, generation=8
T3: callback cũ requestId=52 trả fix
T4: app phải bỏ dữ liệu A cho B, không gọi save R-101 bằng token B
~~~

Tại **repository commit**, kiểm tra **account, report ownership, session generation và action ID**; cancellation chỉ hỗ trợ, **không thay thế validation** vì callback có thể đã hoàn thành. Backend vẫn xác minh quyền truy cập tài nguyên.

### 15.6. Cơ chế lưu nháp và đồng bộ

Nếu user xác nhận location khi offline:

1. Ghi thay đổi vào local draft/transaction đúng owner.
2. UI hiển thị **“Đã lưu trên thiết bị — chờ đồng bộ”**.
3. Outbox event giữ report ID/account/scope và idempotency key nghiệp vụ.
4. Khi mạng có, worker gửi API theo credential của đúng account.
5. Chỉ khi server ACK mới hiển thị **“Đã đồng bộ”**.
6. Nếu quyền sửa bị thu hồi, báo conflict/permission và không retry 403 vô hạn.

**Không cần location permission mới để đồng bộ một tọa độ đã thu thập hợp lệ**, nhưng cần xét consent/retention và quyền backend. Nếu user yêu cầu xóa dữ liệu đã thu thập, đó là nghiệp vụ riêng và phải được xử lý theo toàn bộ các bản sao liên quan.

### 15.7. Kết quả có thể sửa bằng tay

Repository nên lưu rõ một địa điểm do:

- **DEVICE_ESTIMATE:** API location trả về, có timestamp/accuracy nếu phù hợp.
- **MAP_SELECTION:** user chọn marker trên bản đồ.
- **MANUAL_TEXT:** user điền tên địa điểm.

Không ép mọi cách nhập có latitude/longitude, không giả “GPS VERIFIED” khi user kéo marker. UI chọn loại tương ứng giúp downstream audit biết địa điểm là **ước lượng từ thiết bị** hay **lựa chọn của con người**.

### 15.8. Chọn giải pháp native hay đa nền tảng

Nếu chuyển sang Flutter, React Native hoặc Kotlin Multiplatform, có thể dùng chung:

- **Purpose/rationale** và hợp đồng state màn hình.
- **Permission decision logic** ở lớp miền, nếu map đúng platform semantics.
- **ReportLocation domain**, input method, owner validation, repository và test cases.

Nhưng các tương tác với **Android Activity Result/Manifest/coarse-fine/background restrictions**, và **iOS Core Location/Info.plist/scene lifecycle/reduced accuracy** vẫn cần bridge hoặc plugin theo platform.

**Một plugin trả bool isGranted không đủ** nếu sản phẩm phải phân biệt approximate vs precise, while-in-use vs Always, restricted vs denied và services off vs location API timeout. Kiểm thử trên thiết bị thật vẫn bắt buộc cho đường permission OS.

## 16. Ma trận 48 tình huống kiểm thử permission và dữ liệu vị trí

**Đây là thiết kế test, không phải danh sách các ca đã chạy.** Một case PASS phải ghi OS version, app build, target SDK/deployment target, quyền ban đầu, thao tác, kết quả thực và bằng chứng. Nếu một chế độ chỉ có ở một số OS/thiết bị, **NOT RUN/NOT APPLICABLE** phải được ghi trung thực; không dựng một permission mode không tồn tại để làm đủ ma trận.

### 16.1. L01–L12: mục đích, request và Android foreground

| Mã | Precondition và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **L01** | Fresh install; chỉ mở danh sách/đọc biên bản, chưa nhấn lấy vị trí. | Không request location hoặc bắt đầu tracking vô cớ. |
| **L02** | User chọn “Lấy vị trí hiện tại” lần đầu, quyền chưa cấp. | Giải thích mục đích đúng lúc và OS request khi phù hợp. |
| **L03** | User chọn Nhập địa điểm ở rationale. | Không gọi OS location request; lưu địa điểm nếu user xác nhận. |
| **L04** | Android Deny khi prompt vị trí. | Không gọi location API trái quyền; vẫn nhập tay/chọn marker được. |
| **L05** | Android user từ chối lặp lại, OS không hiện prompt như trước. | Không loop request; cho Settings/fallback hợp lý. |
| **L06** | Android 12+ chỉ cấp Approximate. | App dùng coarse, hiển thị gần đúng, không giả precise. |
| **L07** | Android cho Precise nhưng fix accuracy kém. | Không gọi fix là “độ chính xác cao” chỉ vì permission fine. |
| **L08** | Android granted, user đổi Precise→Approximate từ Settings. | Recheck và UI cập nhật độ chính xác. |
| **L09** | Android granted, user revoke tất cả location permission từ Settings. | Không dùng bool cũ, tránh crash, giữ form và fallback. |
| **L10** | Android Only this time theo OS hỗ trợ, sau lifecycle thay đổi. | Recheck grant; không coi quyền còn mãi. |
| **L11** | Android permission granted nhưng Location Services OFF. | Báo services disabled, không nhầm user denied. |
| **L12** | Android permission đã cấp, provider trả null/timeout. | UI báo tạm không lấy được vị trí, không lưu (0,0). |

### 16.2. L13–L24: Android background, dữ liệu và API errors

| Mã | Precondition và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **L13** | Android fix có timestamp cũ hơn ngưỡng feature. | Không auto-commit như “vị trí hiện tại”; cho retry/manual. |
| **L14** | Android lấy fix với coarse; user kéo pin sang điểm khác. | Lưu MAP_SELECTION, không dán nhãn GPS precise. |
| **L15** | Android Activity recreate trong lúc permission dialog đang mở. | Không request lặp; form giữ trạng thái, callback owner hợp lệ. |
| **L16** | Android process death trong khi có draft nhưng chưa xác nhận location. | Restore draft đã commit; đọc quyền lại, không auto-save fix cũ. |
| **L17** | Android app vào nền trong lúc one-shot đang chờ; user hủy. | Hủy/bỏ callback, không tiếp tục tracking trái mục đích. |
| **L18** | Android chỉ có foreground grant nhưng feature thử theo dõi nền. | Không lấy vị trí nền ngoài phạm vi; báo need separate permission. |
| **L19** | Use case background được user bật; background location bị revoke. | Dừng lấy vị trí mới, tuân thủ OS và UI báo đúng. |
| **L20** | WorkManager sync tọa độ đã được user xác nhận, location permission sau đó bị revoke. | Sync theo backend auth/consent policy, không tự mở location API mới. |
| **L21** | Thiết bị Android không có Google Play services/fused provider. | Có adapter/fallback phù hợp hoặc Unavailable, không crash. |
| **L22** | Device policy/MDM chặn vị trí. | UI restricted/policy, không request vô hạn. |
| **L23** | Ngoại lệ SecurityException do revoke giữa permission check và provider call. | Controlled error, không crash hoặc save fix giả. |
| **L24** | Reverse geocoding lỗi nhưng đã có tọa độ ứng viên. | Có thể chọn marker hoặc nhập địa chỉ, không coi location permission denied. |

### 16.3. L25–L36: iOS/iPadOS authorization và accuracy

| Mã | Precondition và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **L25** | iOS notDetermined, user nhấn lấy vị trí. | Purpose string đúng nhu cầu; requestWhenInUseAuthorization khi cần. |
| **L26** | iOS Denied, user nhấn thử lại. | Không ép prompt loop; Settings hoặc nhập tay. |
| **L27** | iOS Restricted bởi policy được dựng trong môi trường thử. | Thông báo restricted, không hứa user tự bật được. |
| **L28** | iOS authorizedWhenInUse + reducedAccuracy. | Vị trí được coi gần đúng, không từ chối tính năng không cần precise. |
| **L29** | iOS authorizedWhenInUse + fullAccuracy; fix vẫn không đủ chính xác. | Kiểm tra actual horizontalAccuracy/timestamp trước khi đề xuất. |
| **L30** | User tắt Precise Location trong iOS Settings rồi quay về. | Recheck accuracyAuthorization, không giữ full cũ. |
| **L31** | iOS Allow Once trong điều kiện OS hỗ trợ. | Không lưu grant như vĩnh viễn; kiểm tra lại qua lifecycle. |
| **L32** | iOS Denied rồi user cấp lại trong Settings. | Scene active refresh; chỉ lấy fix khi thao tác user hợp lệ. |
| **L33** | iOS Location Services tắt nhưng When In Use vẫn còn. | Báo device services OFF, không đổi trạng thái thành Denied. |
| **L34** | iOS temporary full accuracy được request bằng purpose key đúng khi thực sự cần. | User có thể từ chối; recheck mode sau callback. |
| **L35** | iOS Always không được cấp cho chức năng cần background. | Không theo dõi nền trái quyền, có UX giới hạn. |
| **L36** | iPad hai scenes nhận callback location của một scene. | Không tự điền report của scene khác, không duplicate request. |

### 16.4. L37–L48: hành vi xuyên nền tảng và riêng tư

| Mã | Precondition và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **L37** | User chọn Hủy sau khi được cấp quyền và có fix candidate. | Không lưu hoặc upload vị trí chưa xác nhận. |
| **L38** | User chỉ nhập địa điểm bằng chữ/chọn map pin. | Tính năng hoàn tất mà không cần OS location grant. |
| **L39** | User A gửi request vị trí R-101, đổi sang B trước callback. | Không ghi dữ liệu A vào report B; kiểm tra session/action owner. |
| **L40** | OS location permission granted nhưng backend revoke EDIT R-101. | API từ chối sửa; không bypass quyền nghiệp vụ. |
| **L41** | User có quyền OS, app offline; fix hợp lệ, draft chưa sync. | Lưu local đúng owner, không báo “server đã nhận”. |
| **L42** | User thay đổi location permission trong Settings khi app đang nền. | Permission recheck; không dùng grant cache. |
| **L43** | App nhận callback fix sau khi user rời editor. | Bỏ callback/cancel, không điều hướng hoặc điền tự động. |
| **L44** | Người dùng từ chối vị trí nhưng mở bản đồ/tìm địa chỉ thủ công. | Bản đồ/tìm kiếm hoạt động trong phạm vi không cần location của thiết bị. |
| **L45** | Địa chỉ reverse geocoding sai/khoảng không xác định. | UI cho user xác nhận/chỉnh địa chỉ, không coi kết quả là bằng chứng tuyệt đối. |
| **L46** | Chỉ mở app, log/network analytics được quan sát. | Không thu thập hoặc upload tọa độ khi chưa có purpose/action. |
| **L47** | Tắt OS location sau khi một tọa độ đã được lưu trước đó. | Không lấy fix mới; dữ liệu cũ được giữ/xóa theo policy rõ, không tuyên bố xóa tự động. |
| **L48** | Synthetic sensitive coordinates, account/token trong test. | Crash/log/analytics không chứa raw location/secret vượt phạm vi cho phép. |

### 16.5. Không đánh dấu tất cả test bằng một screenshot

**Một permission screenshot** không chứng minh **rationale rõ**, **fix hợp lệ**, **tắt tracking sau rời màn hình**, hoặc **lưu đúng account**. Ví dụ:

- L06 PASS đòi trạng thái Approximate thực và UI render đúng, không chỉ user bấm Allow.
- L09 PASS đòi Settings revoke thực và app recheck, không chỉ fake enum Denied.
- L17 PASS đòi callback/cancellation không gây commit sau hủy.
- L34 PASS đòi purpose key, authorization/accuracy thực, không coi callback thành công là full.
- L40 PASS đòi backend từ chối request không được phép, không chỉ ẩn nút Sửa.
- L48 PASS đòi đánh giá các sink log/analytics có liên quan theo phạm vi test, không nhìn một dòng log duy nhất.

### 16.6. Test report mẫu cho một quyền bị thu hồi

~~~text
Test ID: L09
App build: FieldNotes test / Android / model / OS / targetSdk
Permission BEFORE: location granted, Precise ON
Location Services: enabled
Account/report: A / R-101, draft SAVED_LOCAL
Steps:
  1. Put app in background.
  2. Revoke location in OS Settings.
  3. Resume app and press "Lấy vị trí".
Expected:
  permission rechecked, no stale grant used;
  no invalid fix committed; manual choice visible;
  R-101 draft unchanged.
Actual: ...
Evidence: sanitized Settings state, UI, local draft state
Status: PASS / FAIL / NOT RUN
~~~

Nếu chưa có thiết bị hoặc permission mode cần test, ghi **NOT RUN**. Không chép Expected sang Actual rồi tuyên bố PASS. Test report cũng không nên chứa tọa độ nhà riêng hay ảnh màn hình có địa chỉ cá nhân.

### 16.7. Tập regression tối thiểu theo rủi ro

Khi thời gian release có hạn, nhóm có thể ưu tiên:

1. Không xin quyền khi feature chưa được gọi (L01).
2. Android/iOS Denied và fallback (L04, L26).
3. Approximate/reduced accuracy và UI trung thực (L06, L28).
4. Settings revoke, không dùng grant cũ (L09, L32).
5. Permission granted nhưng services off/no fix (L11–L12, L33).
6. Lifecycle/callback muộn và account switch (L15–L16, L39, L43).
7. Backend ACL và local/offline draft (L40–L41).
8. Không upload tọa độ khi user hủy và không log data nhạy cảm (L37, L46, L48).

Đây chỉ là **tập ưu tiên**, không thay ma trận đầy đủ nếu sản phẩm có background tracking, iPad multi-scene hoặc chính sách doanh nghiệp đòi coverage rộng hơn.

## 17. Bài thực hành: giải thích và xin vị trí khi lập biên bản

### 17.1. Bối cảnh giả định

**FieldNotes** là ứng dụng minh họa cho kỹ thuật viên tạo biên bản R-101. Người dùng có thể chọn **Lấy vị trí hiện tại**, **Chọn trên bản đồ**, hoặc **Nhập địa chỉ thủ công**. Có hai bản native: Android Kotlin/Compose và iOS SwiftUI. Dữ liệu trong bài hoàn toàn giả, **không phải tình huống người dùng thật**.

| Thành phần | Fixture minh họa |
| --- | --- |
| Người dùng A | technician-A, được sửa R-101 của nhóm W-1. |
| Người dùng B | technician-B, thuộc nhóm W-2, không được sửa R-101. |
| Biên bản | R-101, có mô tả đã lưu local, chưa cần tọa độ để lưu nháp. |
| Feature | Một lần “Lấy vị trí hiện tại”, không theo dõi liên tục. |
| Độ chính xác | Khu vực gần đúng đủ để đề xuất; user có thể chỉnh pin để ghi địa điểm cụ thể. |
| Quyền Android | Có thể Denied, Approximate, Precise, Only this time theo phiên bản. |
| Quyền iOS | Có thể notDetermined, When In Use, Reduced/Full Accuracy, Denied/Restricted. |
| Đồng bộ | Có thể offline; chỉ báo synced sau server ACK. |
| Dữ liệu test | Điểm “Khu vực thử A”, “Khu vực thử B”; không dùng tọa độ riêng tư. |

**Đề bài không yêu cầu Always/background location**. Nếu ai đề xuất xin Always để hoàn thành R-101, phải chỉ ra lý do nghiệp vụ có căn cứ; với fixture này, có thể dùng foreground one-shot hoặc nhập thủ công.

### 17.2. Nhiệm vụ A — Bản đồ không ép xin vị trí

Thiết kế màn hình R-101:

~~~text
BIÊN BẢN R-101
Nội dung: [đã nhập]

Địa điểm (tùy chọn)
  [Lấy vị trí hiện tại]
  [Chọn trên bản đồ]
  [Nhập địa chỉ]

[Lưu nháp]
~~~

Yêu cầu:

1. Khi chỉ mở form, **không request location**.
2. Khi user chọn **Chọn trên bản đồ**, app có thể hiển thị một khu vực khởi tạo an toàn (ví dụ vùng người dùng tìm kiếm), không cần biết vị trí thiết bị.
3. Khi user chọn **Nhập địa chỉ**, lưu văn bản user nhập, không tự geocode và upload vị trí trong nền nếu không có purpose.
4. Khi user chọn **Lấy vị trí hiện tại**, mới bắt đầu giải thích/request.
5. Nhãn nút phải truy cập được với TalkBack/VoiceOver và hỗ trợ cỡ chữ lớn.

**Đầu ra A:** sơ đồ màn hình, ba đường user action và lý do hai đường nhập tay/map pin không bắt buộc quyền thiết bị.

### 17.3. Nhiệm vụ B — Soạn rationale rõ ràng

Viết hai phiên bản thông báo:

**B1 — Foreground một lần:** Nội dung phải cho biết location được dùng để **đề xuất địa điểm biên bản**, chỉ lấy khi user nhấn, user được xác nhận trước lưu, và có thể nhập tay.

**B2 — Khi chỉ có approximate:** Nội dung phải giải thích **khu vực gần đúng**, cho kéo pin hoặc nhập địa chỉ, không ép precise nếu nghiệp vụ chấp nhận approximate.

Đối chiếu:

- Không nói “chúng tôi không lưu vị trí” nếu vị trí đã xác nhận sẽ được gắn vào R-101.
- Không nói “cần quyền mọi lúc” trong bài này.
- Không dùng một modal giả làm system dialog.
- Có **Hủy/Nhập tay** thực sự hoạt động.

**Đầu ra B:** hai đoạn UI copy tiếng Việt, trạng thái/nút tương ứng, thông điệp khi user Denied và khi Location Services OFF.

### 17.4. Nhiệm vụ C — Android quyền coarse/fine

Cho các fixture độc lập:

~~~text
C1: quyền chưa cấp; user bấm Lấy vị trí -> chọn Deny.
C2: Android hỗ trợ Approximate; user chỉ cho coarse.
C3: user cấp Precise, provider trả fix có accuracy kém.
C4: user cấp Only this time, đóng/mở ứng dụng sau đó.
C5: user vào Settings thu hồi location, trở lại app.
~~~

Với mỗi fixture:

1. Ghi **expected permission state** và điều kiện Location Services.
2. Chỉ ra có nên gọi location provider không.
3. Ghi **UI fallback** và trạng thái R-101 text draft.
4. Nếu có fix, nêu **timestamp/accuracy validation**.
5. Kiểm tra recheck khi lifecycle đổi.
6. Mô tả vì sao **C3 có fine grant** vẫn chưa chứng minh điểm lấy được “chính xác”.

**Đầu ra C:** bảng C1–C5, không gộp C2 thành denied và không gộp C5 thành “không có Internet”.

### 17.5. Nhiệm vụ D — iOS quyền và mục đích

Cho các fixture độc lập:

~~~text
D1: authorizationStatus = notDetermined.
D2: authorizedWhenInUse + reducedAccuracy.
D3: authorizedWhenInUse + fullAccuracy.
D4: denied.
D5: restricted vì chính sách thiết bị.
D6: người dùng đổi Precise Location từ Settings.
~~~

Yêu cầu:

- Chỉ requestWhenInUseAuthorization khi user chọn feature và điều kiện status thích hợp.
- Dòng **NSLocationWhenInUseUsageDescription** khớp purpose.
- Reduced Accuracy vẫn có đường dùng gần đúng hoặc nhập tay.
- Denied có Settings/fallback; Restricted không hứa Settings luôn xử lý được.
- Khi scene active sau Settings, kiểm tra status và accuracy mode lại.
- Nếu thêm temporary full accuracy, giải thích **vì sao thật sự cần** và xử lý khi user từ chối.

**Đầu ra D:** state table iOS, ví dụ purpose string, các UI messages và đường không cần quyền.

### 17.6. Nhiệm vụ E — Vị trí và kết quả từ API

Hãy thiết kế các kết quả độc lập của OneShotLocationProvider:

| Trường hợp | Đầu vào giả | Kỳ vọng |
| --- | --- | --- |
| E1 | Provider trả null. | Unavailable, không dùng (0,0). |
| E2 | Provider timeout. | Timeout, nút thử lại và nhập tay. |
| E3 | Có fix nhưng quá cũ. | StaleFix, không auto-commit thành vị trí hiện tại. |
| E4 | Có fix accuracy ước lượng lớn. | Approximate/low quality, user chỉnh pin. |
| E5 | Có fix hợp lệ và user chọn Hủy. | Không lưu tọa độ vào R-101. |
| E6 | Có fix hợp lệ, user kéo pin tới vị trí khác. | Lưu MAP_SELECTION, không dán nhãn DEVICE_PRECISE. |

**Đầu ra E:** reducer state cho các kết quả, logic **Confirm** tách khỏi **Get fix**, và bằng chứng không có commit khi user hủy.

### 17.7. Nhiệm vụ F — Hai race khi callback đến muộn

**F1: User rời màn hình**

~~~text
T0: A đang ở R-101, requestID=10; OS prompt hoặc fix pending.
T1: User quay về danh sách.
T2: Callback trả GRANTED/fix.
Expected: không tự mở lại R-101, không ghi vị trí nếu user đã hủy.
~~~

**F2: User đổi tài khoản**

~~~text
T0: A/W-1 đang ở R-101, sessionGeneration=4, requestID=11.
T1: Request one-shot location đang pending.
T2: A logout, B/W-2 login, generation=5.
T3: Callback requestID=11 trả fix.
Expected: không ghi hoặc hiển thị vị trí của A vào report của B.
~~~

Đây là hai ca **riêng**, không giả định kết quả T2/T3 của F1 được dùng cho F2. **Đầu ra F:** sơ đồ event/owner, fake asynchronous barrier test và cách kiểm tra session tại repository commit.

### 17.8. Nhiệm vụ G — Lưu ngoại tuyến và quyền backend

Cho hai kịch bản:

**G1 — A offline, xác nhận điểm trên bản đồ:** App lưu local draft của R-101 và outbox đúng owner. UI chỉ báo **Đã lưu trên thiết bị**, không báo **Đã đồng bộ**.

**G2 — A có location permission nhưng mất quyền EDIT R-101 trên backend:** Khi gửi PATCH report, backend trả quyền không hợp lệ theo contract (ví dụ 403 nếu đã xác thực nhưng không có quyền). App phải giữ trạng thái conflict/permission, không retry vô hạn hoặc tuyên bố vị trí đã lưu lên server.

**Đầu ra G:** state diagram local-vs-server, cách retry, permission OS vs object-level backend authorization và quyết định lưu/xóa dữ liệu đã thu thập.

### 17.9. Nhiệm vụ H — Kiểm thử privacy

Kiểm tra:

1. App chưa được user yêu cầu định vị thì không gọi API/vị trí nền.
2. User từ chối không khiến app theo dõi bằng một phương pháp ngầm khác.
3. User nhấn Hủy không tạo địa điểm report.
4. Reverse geocoding/network request chỉ dùng thông tin cần thiết theo purpose.
5. Không log lat/long chính xác, tuyến đường hoặc token.
6. Không chuyển dữ liệu A sang B khi session đổi.
7. Sau revoke, không thu thập vị trí mới trái quyền.
8. Có luồng retention/xóa dữ liệu đã lưu theo product policy.

**Đầu ra H:** bảng data flow từ permission → fix candidate → user confirm → local storage → server, cùng test evidence từ tài khoản và tọa độ thử.

### 17.10. Nhiệm vụ I — Báo cáo kết quả

Chọn ít nhất **12 ca L01–L48**, phải có:

- Không xin quyền khi chưa cần.
- Android Denied và Approximate.
- iOS Denied và Reduced Accuracy.
- Permission revoke trong Settings.
- Location Services OFF khi permission còn.
- Provider null/timeout/accuracy quá thấp.
- Callback muộn sau user cancel.
- Callback muộn sau account switch.
- User nhập/chọn điểm không cần permission.
- Offline local draft chưa server ACK.
- Backend từ chối quyền sửa báo cáo.
- Telemetry không lộ tọa độ.

Bảng kết quả nộp:

~~~text
Test ID:
Platform/OS/Device:
App build:
Permission and services BEFORE:
User action:
Expected:
Actual:
Evidence:
PASS / FAIL / NOT RUN:
Unverified risk:
~~~

**Không đánh dấu test thiết bị thật PASS nếu chỉ có fake location provider**. Với OS/thiết bị chưa thử, ghi NOT RUN và nêu lý do.

### 17.11. Tự đối chiếu thiết kế

Một bài nộp đạt cần chứng minh:

1. Xin quyền **đúng thời điểm** sau khi user chọn tính năng cần vị trí.
2. Lời giải thích **đúng mục đích** và nhất quán với dữ liệu được lưu/gửi.
3. Denied/Restricted/Approximate/Reduced có đường UI thích hợp.
4. Permission được **đọc lại sau Settings/lifecycle**, không dựa vào cache.
5. Không có fix, fix cũ/độ chính xác thấp không dẫn đến tọa độ giả.
6. Có lựa chọn **Nhập tay/Chọn trên bản đồ** mà không ép quyền OS.
7. User xác nhận trước khi gắn vị trí vào report.
8. Không có callback cũ ghi sang account/report khác.
9. Backend kiểm tra quyền, sync ACK khác local save.
10. Có evidence thực cho trạng thái OS quan trọng và privacy data flow.

Một sản phẩm **chưa đạt** là vừa mở app đã xin Always, tự động lấy tọa độ, gắn vào báo cáo rồi lưu server dù user chỉ muốn đọc R-101; hoặc ghi “GPS chính xác” khi user đã chọn approximate. **Permission request thành công không chứng minh thiết kế đúng mục đích.**

## 18. Viết unit test và integration test cho luồng quyền

### 18.1. Tách quyết định UI thành một reducer thuần

Trước khi kiểm tra API thật, định nghĩa một hàm nhận state miền và trả hành động:

~~~kotlin
enum class UiPermission {
    NOT_REQUESTED, APPROXIMATE, PRECISE, DENIED, RESTRICTED
}

enum class LocationAction {
    ASK_PERMISSION,
    REQUEST_FIX,
    SHOW_MANUAL_CHOICE,
    EXPLAIN_POLICY
}

fun decideLocationAction(permission: UiPermission): LocationAction =
    when (permission) {
        UiPermission.NOT_REQUESTED ->
            LocationAction.ASK_PERMISSION
        UiPermission.APPROXIMATE, UiPermission.PRECISE ->
            LocationAction.REQUEST_FIX
        UiPermission.DENIED ->
            LocationAction.SHOW_MANUAL_CHOICE
        UiPermission.RESTRICTED ->
            LocationAction.EXPLAIN_POLICY
    }
~~~

**Reducer này là mô hình logic đơn giản**, không chứa state Location Services, user action owner hoặc freshness của fix. Nó không thay thế permission gateway, chỉ giúp test những nhánh UX cơ bản. Trong ứng dụng thật, **NOT_REQUESTED không tự tạo OS prompt khi render**: quyết định chỉ chạy sau user chọn “Lấy vị trí”.

### 18.2. Kotlin JUnit test — Denied không gọi provider

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class LocationDecisionTest {

    @Test
    fun deniedUsesManualAlternative() {
        val decision = decideLocationAction(UiPermission.DENIED)
        assertEquals(
            LocationAction.SHOW_MANUAL_CHOICE,
            decision
        )
    }

    @Test
    fun approximateCanRequestOneFix() {
        val decision = decideLocationAction(
            UiPermission.APPROXIMATE
        )
        assertEquals(
            LocationAction.REQUEST_FIX,
            decision
        )
    }

    @Test
    fun restrictedExplainsPolicy() {
        assertEquals(
            LocationAction.EXPLAIN_POLICY,
            decideLocationAction(UiPermission.RESTRICTED)
        )
    }
}
~~~

**Kết luận của bài test là UNIT PASS** khi assert đạt. Nó không chứng minh Android runtime dialog hoặc Android 12 Approximate diễn ra đúng trên thiết bị. Phải có instrumentation/device tests để xác minh OS.

### 18.3. Test result validation không nhận tọa độ giả

~~~kotlin
data class FixCandidate(
    val latitude: Double,
    val longitude: Double,
    val horizontalErrorMeters: Double,
    val ageSeconds: Long
)

fun candidateValid(
    fix: FixCandidate,
    maxAgeSeconds: Long,
    maxHorizontalErrorMeters: Double
): Boolean {
    return fix.latitude.isFinite() &&
        fix.longitude.isFinite() &&
        fix.latitude in -90.0..90.0 &&
        fix.longitude in -180.0..180.0 &&
        fix.horizontalErrorMeters.isFinite() &&
        fix.horizontalErrorMeters >= 0.0 &&
        fix.horizontalErrorMeters <= maxHorizontalErrorMeters &&
        fix.ageSeconds in 0L..maxAgeSeconds
}
~~~

Chỉ xem latitude/longitude **(0,0)** là invalid nếu **ứng dụng có quy ước riêng dùng nó làm sentinel**, nhưng thực tế (0,0) là một tọa độ địa lý hợp lệ. Tốt hơn: **null hoặc result type** để biểu thị thiếu fix, không dùng magic coordinate. Hàm trên chấp nhận (0,0) nếu nó là tọa độ được provider trả về với các metadata hợp lệ; **không có API result** phải trả Unavailable, không tạo FixCandidate giả.

### 18.4. XCTest cho iOS authorization decision

~~~swift
import XCTest

enum AppLocationDecision {
    case promptForWhenInUse
    case getOneFix
    case showManualEntry
    case explainDevicePolicy
}

enum AppLocationAuth {
    case notDetermined
    case whenInUse
    case always
    case denied
    case restricted
}

func decide(_ auth: AppLocationAuth) -> AppLocationDecision {
    switch auth {
    case .notDetermined:
        return .promptForWhenInUse
    case .whenInUse, .always:
        return .getOneFix
    case .denied:
        return .showManualEntry
    case .restricted:
        return .explainDevicePolicy
    }
}

final class LocationDecisionTests: XCTestCase {
    func testDeniedDoesNotRequestLocation() {
        XCTAssertEqual(decide(.denied), .showManualEntry)
    }

    func testWhenInUseCanRequestFix() {
        XCTAssertEqual(decide(.whenInUse), .getOneFix)
    }

    func testRestrictedExplainsPolicy() {
        XCTAssertEqual(
            decide(.restricted),
            .explainDevicePolicy
        )
    }
}
~~~

**Kết quả XCTest không chứng minh iOS đã hiện/không hiện prompt trên iPhone thực**; nó chứng minh decision logic. Accuracy mode phải test riêng vì **whenInUse** không cho biết reduced/full.

### 18.5. Kiểm thử race với fake async barrier

Một test tốt kiểm soát thứ tự:

~~~mermaid
sequenceDiagram
    participant Test as Test Harness
    participant UI as Location Coordinator
    participant Provider as Fake Location Provider
    participant Repo as Report Repository
    Test->>UI: A/R-101 request current location (id=10)
    UI->>Provider: Request fix (hold response)
    Test->>UI: Logout A / login B
    Test->>Provider: Release A fix
    Provider-->>UI: Candidate for request id=10
    UI->>UI: Reject stale account/request owner
    Test->>Repo: Assert no R-101 or B corruption
~~~

Không dùng **sleep ngẫu nhiên** để “hy vọng” callback về đúng lúc. Dùng **CompletableDeferred/TestDispatcher**, Swift continuation/fake async service hoặc một fake provider có barrier. Assert cả **state UI, repository records, account scope và number of save calls**.

### 18.6. Integration test khác system permission test

Một UI test có thể cho **FakePermissionGateway=DENIED**, rồi assert “Nhập địa điểm” còn dùng được. Điều đó rất có ích để phát hiện UX regression, nhưng **không xác minh** OS Settings revoke, Android Only this time hoặc iOS Reduced Accuracy.

Cần có:

| Nhóm | Phạm vi |
| --- | --- |
| **Fake gateway unit test** | Decision/state/cancel. |
| **Repository integration test** | Local draft, backend 403, account scope, no commit when cancel. |
| **Android device test** | Runtime prompt, coarse/fine, one-time, Settings/revoke. |
| **iOS device test** | When In Use, restricted, reduced/full, Settings, scene. |
| **Privacy review** | Network traces, logs, purpose strings và retention. |

### 18.7. Thử không có mạng và provider null

Một test provider có thể mô phỏng:

~~~text
Permission = PRECISE
Location Services = ON
Provider result = null
Network = offline

Expected:
  app không kết luận permission denied;
  không lưu (0,0);
  có retry/manual/map selection;
  form text vẫn được lưu local.
~~~

Nếu map tiles cũng không sẵn offline, app có thể vẫn cho **nhập địa chỉ thủ công**; không lặp request quyền vị trí chỉ để “sửa” map network error.

### 18.8. Những lỗi automation thường gặp

- Reset fake gateway nhưng không reset OS permission thật.
- Đánh dấu UNIT PASS thành DEVICE PASS.
- Test chỉ một permission scope Precise rồi bỏ Approximate.
- Dùng **force-stop** như thể giống OS process death trong mọi trường hợp.
- Khẳng định một delay cố định mô phỏng one-time permission expiry.
- Bỏ qua account/session trong callback location.
- Assert tính năng hoàn tất khi provider trả coordinate, dù user chưa nhấn Confirm.
- Sử dụng vị trí thực hoặc tài khoản người dùng thật trong CI logs.

**Kết luận test phải giới hạn ở những điều đã chứng minh**, đặc biệt với permission và dữ liệu nhạy cảm do OS quản lý.

## 19. Checklist phát hành tính năng lấy vị trí

### 19.1. Mục đích và UX

- [ ] Mỗi feature có **mục đích lấy vị trí** cụ thể, không dùng thông báo chung “ứng dụng cần GPS”.
- [ ] Permission request chỉ xảy ra khi user bắt đầu thao tác cần nó, không ở splash/list screen không liên quan.
- [ ] Có explanation in-context hoặc rationale trước request khi cần, **không giả OS dialog**.
- [ ] User có đường **Nhập địa điểm/Chọn trên bản đồ/Hủy** rõ ràng nếu nghiệp vụ cho phép.
- [ ] Nếu chỉ cần khu vực, UI không ép precise/full accuracy.
- [ ] Người dùng có thể xem và **xác nhận vị trí ứng viên** trước khi gắn vào biên bản.
- [ ] User hủy thì không lưu/upload tọa độ.
- [ ] Denied không khiến app request vô hạn hoặc làm mất dữ liệu văn bản.
- [ ] Restricted/policy state có thông báo khác Denied.
- [ ] Rationale, purpose strings, phần giới thiệu quyền riêng tư và hành vi thực thống nhất.
- [ ] Text dễ hiểu, có hỗ trợ localization/TalkBack/VoiceOver/cỡ chữ lớn.

### 19.2. Android

- [ ] Manifest khai báo đúng **ACCESS_COARSE_LOCATION** và **ACCESS_FINE_LOCATION** theo feature thật.
- [ ] Nếu cần cả coarse/fine trên Android 12+ thì request thích hợp, **không coi một kết quả Allow là chắc chắn Precise**.
- [ ] Activity Result API hoặc permission owner có lifecycle rõ, không request trong Compose recomposition.
- [ ] Permission được kiểm tra khi user thao tác và sau khi app quay về từ Settings.
- [ ] **Only this time** được xử lý như grant có thể hết hiệu lực.
- [ ] Coarse/approximate có UX trung thực, không gắn nhãn GPS high precision.
- [ ] Location Services OFF và permission Denied có trạng thái riêng.
- [ ] One-shot provider có null/error/timeout/cancellation handling.
- [ ] Fix có timestamp/accuracy được kiểm tra theo policy; không dùng (0,0) làm kết quả giả.
- [ ] Nếu thiết bị không có Google Play services, feature có đường native/fallback phù hợp hoặc Unavailable được giải thích.
- [ ] Background location/foreground-service permissions/type chỉ được dùng nếu có use case riêng và đúng phiên bản/target/policy.
- [ ] User revoke quyền trong Settings không làm crash hoặc giữ state Granted stale.
- [ ] Activity recreation/process death không gây request hoặc commit lặp.

### 19.3. iOS/iPadOS

- [ ] **NSLocationWhenInUseUsageDescription** có nội dung đúng mục đích, địa phương hóa khi cần.
- [ ] **notDetermined, authorizedWhenInUse, authorizedAlways, denied, restricted** được phân loại đúng.
- [ ] **accuracyAuthorization** được kiểm tra khi feature cần biết reduced/full trên OS hỗ trợ.
- [ ] **Reduced Accuracy** vẫn có đường tính năng nếu nghiệp vụ cho phép, không bị lẫn Denied.
- [ ] Temporary full accuracy chỉ được request khi cần, có **purpose key** đúng trong Info.plist.
- [ ] Callback temporary full accuracy không bị coi là chắc chắn đã được cấp full.
- [ ] Khi Denied, user có thể nhập tay hoặc chọn mở Settings, không request loop.
- [ ] Restricted không bị tuyên bố “cứ bật lại trong Settings là được”.
- [ ] **Allow Once** không được cache như quyền lâu dài.
- [ ] CLLocationManager có owner/delegate sống đủ lâu, request one-shot không chạy vô hạn.
- [ ] CLLocation timestamp/horizontalAccuracy được kiểm tra, lỗi device/provider có fallback.
- [ ] Scene active sau Settings và iPad multi-scene không làm callback từ scene cũ ghi vào scene khác.
- [ ] **Always/background modes** chỉ thêm nếu sản phẩm có một use case hợp lệ, với privacy review riêng.

### 19.4. Dữ liệu, account và đồng bộ

- [ ] Permission OS, user confirmation, business authorization được xử lý độc lập.
- [ ] Repository lưu location đúng **account/report owner**, không dựa màn hình hiện tại tại lúc callback.
- [ ] Task có **action ID/session generation**, bỏ callback muộn sau cancel/logout/switch report.
- [ ] User nhập tay hoặc kéo pin có **locationMethod** đúng, không giả GPS.
- [ ] Không tự gửi latitude/longitude lên network khi user chỉ xem preview/chọn Hủy.
- [ ] Reverse geocoding có purpose, nhà cung cấp, privacy policy và lỗi riêng.
- [ ] Local draft offline không bị gọi là server ACK.
- [ ] Background worker chỉ sync dữ liệu đã thu thập/lưu đúng policy, không tự lấy vị trí mới.
- [ ] Backend kiểm tra object-level permission trước khi lưu/sửa biên bản.
- [ ] Data minimization/retention/delete/cache isolation được định nghĩa.
- [ ] Logs, crash analytics, support tickets không chứa raw sensitive coordinates, route, account token.
- [ ] Revoke OS permission không bị mô tả là tự động xóa mọi dữ liệu đã lưu nếu thực tế không có luồng xóa.

### 19.5. Kiểm thử

- [ ] Có unit test decision reducer Denied/Approximate/Restricted.
- [ ] Có test provider null, timeout, stale fix và horizontal accuracy kém.
- [ ] Có test user chọn Hủy không commit tọa độ.
- [ ] Có test vị trí nhập tay/chọn bản đồ không đòi location grant.
- [ ] Có Android device test cho Precise/Approximate/Only this time theo OS áp dụng.
- [ ] Có iOS device test cho When In Use/Reduced/Full, Settings revoke và denied/restricted nếu môi trường hỗ trợ.
- [ ] Test Location Services OFF được tách permission Denied.
- [ ] Có test account A→B khi callback muộn và backend resource permission.
- [ ] Có test lifecycle rotation/process death/scene restoration phù hợp app.
- [ ] Có kiểm tra không có tracking ngoài lúc user dùng tính năng.
- [ ] PASS có OS/device/build/precondition/Actual/evidence; chưa chạy thì ghi NOT RUN.

### 19.6. Câu hỏi chặn release

Trước khi phát hành, team nên trả lời được:

1. Tại sao chức năng này **phải** đọc vị trí thiết bị thay vì để người dùng chọn điểm?
2. Nếu chỉ cho **Approximate/Reduced Accuracy**, ứng dụng có đủ thông tin để hoàn thành công việc không?
3. Khi người dùng chọn **Deny**, ứng dụng có lưu được phần văn bản và cho nhập địa điểm không?
4. Nếu user **revoke trong Settings**, app có đọc lại quyền khi quay về không?
5. Khi **location permission vẫn Granted nhưng dịch vụ vị trí tắt hoặc không có fix**, UI có nêu đúng nguyên nhân không?
6. Có kiểm tra **timestamp và độ chính xác thực của fix**, hay chỉ có latitude/longitude?
7. Khi callback đến sau **logout/đổi báo cáo**, dữ liệu có bị gắn sai chủ không?
8. Người dùng nhấn Hủy nhưng tọa độ vẫn được upload/log ở đâu đó không?
9. Backend có thể từ chối lưu vị trí khi account không có quyền sửa báo cáo không?
10. Tất cả lời hứa về **không theo dõi nền, không chia sẻ, thời hạn lưu** có đúng với code/network/DB thực không?
11. Phân biệt được **UNIT PASS** và **OS DEVICE PASS** trong báo cáo chưa?
12. Những ca **NOT RUN** quan trọng còn lại và tác động tới release promise là gì?

Nếu chưa trả lời được các câu hỏi về quyền riêng tư/cross-account hoặc đo vị trí trái phép, **không đủ cơ sở để tuyên bố tính năng an toàn** chỉ vì permission prompt đã hoạt động.

## 20. Tài liệu tham khảo và kết luận

### 20.1. Android: quyền và vị trí

- [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting): thời điểm request, rationale, phản hồi và thiết kế tôn trọng lựa chọn người dùng.
- [Android Developers — Location permissions](https://developer.android.com/training/location/permissions): coarse/fine, foreground/background và các tình huống cấp quyền.
- [Android Developers — Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background): luồng cấp quyền riêng và những hạn chế cần xét.
- [Android Developers — Get current location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current): lựa chọn API khi cần một vị trí hiện tại.
- [Android Developers — Fused Location Provider](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient): provider của Google Play services, cancellation và các kết quả bất đồng bộ.
- [Android Developers — Activity Result API](https://developer.android.com/training/basics/intents/result): nhận permission result/lifecycle.
- [Android Developers — Background location policy](https://support.google.com/googleplay/android-developer/answer/9799150): đánh giá use case và các yêu cầu review đối với vị trí nền theo chính sách Play.
- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture): các lớp UI/data, repository và state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): sync dữ liệu đã có với constraints, không thay background location grant.

### 20.2. Apple: Core Location và quyền riêng tư

- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation): quyền vị trí, các loại location services và metadata.
- [Apple Developer — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager): authorization request, delegate, requestLocation và vòng đời.
- [Apple Developer — CLAuthorizationStatus](https://developer.apple.com/documentation/corelocation/clauthorizationstatus): notDetermined, denied, restricted, When In Use, Always.
- [Apple Developer — CLAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization): reducedAccuracy và fullAccuracy.
- [Apple Developer — Requesting authorization to use location services](https://developer.apple.com/documentation/corelocation/requesting_authorization_to_use_location_services): chọn authorization phù hợp với chức năng.
- [Apple Developer — CLLocation](https://developer.apple.com/documentation/corelocation/cllocation): coordinate, timestamp, horizontal accuracy và kết quả định vị.
- [Apple Developer — SwiftUI Scene](https://developer.apple.com/documentation/swiftui/scene): foreground/background, multi-scene và UI lifecycle.
- [Apple Developer — Protected resources in Info.plist](https://developer.apple.com/documentation/bundleresources/information_property_list/protected_resources): usage descriptions khi dùng tài nguyên nhạy cảm.
- [Apple Developer — App privacy details](https://developer.apple.com/app-store/app-privacy-details/): khai báo dữ liệu/nhu cầu xử lý trên App Store.

### 20.3. Bảo mật dữ liệu và kiểm thử

- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): bảo vệ dữ liệu mobile, quyền riêng tư và xác thực.
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/): kiểm thử Android/iOS, dữ liệu nhạy cảm và storage/network.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): kiểm tra quyền truy cập tài nguyên ở backend.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giới hạn và bảo vệ thông tin nhạy cảm trong log.

**Lưu ý về phiên bản:** Permission flow, UI OS, background service requirements, Store policies và các API Kotlin/Swift có thể khác theo **Android OS/targetSdk, Google Play services, iOS deployment target và SDK được cài**. Các ví dụ trong bài minh họa kiến trúc, **chưa chạy build hoặc kiểm thử trên thiết bị thật**; phải đối chiếu tài liệu/SDK đang dùng trước khi đưa vào production. Tài liệu tham khảo là điểm xuất phát chuyên môn, không phải xác nhận mọi URL/API đã được kiểm thử trong dự án.

### 20.4. Mười điều nên nhớ

1. **Hỏi mục đích trước khi hỏi quyền.** Nếu nhập địa điểm thủ công đã đủ, đừng xin vị trí thiết bị.
2. **Xin khi người dùng cần.** Tránh permission request vô cớ lúc mở app.
3. **Rationale không phải OS grant.** Chỉ hệ điều hành quyết định phạm vi được cấp.
4. **Approximate/Reduced không phải Denied.** Tôn trọng và khai thác đúng phạm vi nếu nghiệp vụ cho phép.
5. **Fine/Full không bảo đảm fix chính xác.** Kiểm tra horizontal accuracy và timestamp.
6. **Permission Granted không đồng nghĩa Location Services ON.** Xử lý unavailable/timeout riêng.
7. **When In Use không tự cho background tracking.** Always/background cần purpose/OS/policy riêng.
8. **Callback muộn có thể sai owner.** Kiểm tra action ID, session/account/report trước khi lưu.
9. **Đã lưu local không phải đã đồng bộ.** Backend authorization và user confirmation vẫn cần thiết.
10. **Không thu thập là một kết quả đúng.** Khi user hủy/từ chối, không tạo tọa độ giả hoặc lén đo vị trí.

### 20.5. Kết luận

**Xin quyền vị trí đúng cách bắt đầu bằng việc giải thích người dùng sẽ được lợi gì và dữ liệu được dùng ra sao, trước khi chạm tới API Location.** Trên Android, ứng dụng phải phân biệt coarse/fine, Approximate/Precise, quyền một lần, phạm vi foreground và giới hạn background. Trên iOS, phải hiểu When In Use/Always, denied/restricted và reduced/full accuracy, cùng purpose strings và lifecycle của Core Location. Ở cả hai nền tảng, cấp quyền không bảo đảm có tọa độ hợp lệ hoặc được phép lưu dữ liệu vào mọi tài nguyên.

Một luồng đáng tin cậy là **người dùng chủ động yêu cầu → ứng dụng giải thích minh bạch → hệ điều hành quyết định quyền → app kiểm tra services và lấy một fix đủ mới/đủ chính xác → người dùng xác nhận → dữ liệu được lưu đúng tài khoản và mục đích**. Khi người dùng từ chối, chọn vị trí gần đúng, thu hồi quyền hoặc thiết bị không thể định vị, ứng dụng vẫn cần có đường thay thế, không báo thành công giả và không làm mất công việc. **Tôn trọng quyền lựa chọn, giới hạn thu thập và kiểm thử đúng trạng thái trên thiết bị thật** là tiêu chuẩn cốt lõi của chức năng vị trí trong ứng dụng native Android và iOS.
