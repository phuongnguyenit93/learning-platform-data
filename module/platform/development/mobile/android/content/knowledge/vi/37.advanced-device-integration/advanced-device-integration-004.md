# Thiết kế tích hợp Health Connect theo phạm vi dữ liệu được phép

## 1. Bối cảnh: muốn cá nhân hóa một bài vận động, không phải thu thập mọi dữ liệu sức khỏe

Một ứng dụng học tập Android được viết bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** cho màn hình, **Room** làm nguồn dữ liệu cục bộ, **WorkManager** cho việc cần làm bền vững và đồng bộ khi mất mạng. Nhóm muốn bổ sung một **chuyên đề vận động tự chọn**: trong khóa học về thói quen lành mạnh, người học có thể xem tổng số bước trong ngày bên cạnh mục tiêu đi bộ mà chính họ đặt ra.

Một đề xuất ban đầu:

> “Khi mở ứng dụng, xin quyền bước chân, nhịp tim, giấc ngủ, cân nặng và quyền đọc nền; đồng bộ toàn bộ lịch sử lên server để sau này tiện làm phân tích.”

Đề xuất này sai ngay ở **phạm vi mục đích và quyền truy cập**. Màn hình “Hôm nay đã đi bao nhiêu bước?” chỉ cần **đọc dữ liệu Steps cho khoảng thời gian liên quan**. Không có lý do mặc định xin quyền đọc nhịp tim, giấc ngủ, hồ sơ bệnh án, quyền ghi dữ liệu hoặc lịch sử nhiều năm. Cũng không có lý do mặc định sao chép dữ liệu sức khỏe lên backend học tập.

**Điều kiện sản phẩm quan trọng:** Health Connect dành cho các tính năng sức khỏe và thể chất đủ điều kiện theo chính sách Google Play. Một ứng dụng học tập thông thường **không tự nhiên đủ điều kiện** chỉ vì muốn dùng bước chân để tăng tương tác, chấm điểm học tập hoặc nhắm quảng cáo. Nhóm phải có tính năng sức khỏe mang lợi ích thực sự cho người dùng, trình bày mục đích minh bạch, giải trình từng loại quyền và đáp ứng điều kiện phân phối trước khi tích hợp. Nếu mục tiêu đơn thuần là “nhắc đứng dậy nghỉ sau 45 phút học”, **không cần Health Connect**: có thể dùng lịch/đồng hồ và tùy chọn người dùng.

Bài **“Thiết kế tích hợp Health Connect theo phạm vi dữ liệu được phép”** thuộc chương **Tích hợp mở rộng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play.

### 1.1. Chức năng mẫu được chọn cho toàn bài

Tên tính năng: **“Nhật ký vận động tự chọn”** trong một chuyên đề về thói quen đi bộ.

- Người học **chủ động bật** tính năng trên màn hình giải thích rõ mục đích.
- App chỉ xin `READ_STEPS` để hiển thị **tổng bước trong ngày**.
- Dữ liệu đi vào một giao diện tóm tắt trong app; mặc định **không tải raw steps, không upload lên server**.
- Mục tiêu do người học đặt, ví dụ **6.000 bước/ngày**, là một tham số UI, **không phải chẩn đoán hoặc khuyến nghị y khoa**.
- Nếu Health Connect không có, người dùng từ chối hoặc thu hồi quyền, tính năng vẫn hiển thị được mục tiêu và hướng dẫn vận động **không dựa vào sức khỏe cá nhân**.
- Khi người học tắt kết nối, app ngừng truy cập và xử lý dữ liệu đã cache theo chính sách công khai.
- Toàn bộ kết quả chỉ phản ánh những nguồn đã ghi dữ liệu vào Health Connect; **không** bảo đảm thiết bị có cảm biến hay dữ liệu đầy đủ.

Các giá trị, tên khóa học và tài khoản trong bài đều **giả lập**, không phải thông tin sức khỏe thật của người dùng.

### 1.2. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt Health Connect với cảm biến trực tiếp, Google Fit API, Room và backend của ứng dụng.
2. Kiểm tra khả dụng theo Android/API level, provider và feature flags thay vì mặc định mọi máy đều hỗ trợ.
3. Lập **permission-to-feature matrix** và loại bỏ quyền không cần thiết từ manifest, runtime request và Play Console.
4. Yêu cầu quyền bằng `HealthPermission` và `PermissionController`, kiểm tra quyền đã cấp, hỗ trợ từ chối/thu hồi một phần.
5. Đọc **aggregate** `StepsRecord.COUNT_TOTAL` cho ngày hiện tại theo múi giờ người dùng mà không gom nhầm nhiều nguồn.
6. Phân biệt dữ liệu 0 bước, không có dữ liệu, chưa cấp quyền, lỗi thiết bị/provider và dữ liệu chưa đồng bộ.
7. Chỉ xin `READ_HEALTH_DATA_IN_BACKGROUND` hoặc `READ_HEALTH_DATA_HISTORY` khi tính năng thật sự yêu cầu, hệ điều hành hỗ trợ và người dùng cho phép.
8. Tích hợp ViewModel/Compose, Room và WorkManager nhưng **không biến WorkManager thành cách vượt quyền**.
9. Nhận biết nguồn `DataOrigin`, bản ghi trùng, change token, xóa dữ liệu và tương tác với lịch sử nếu tích hợp mở rộng.
10. Thiết kế privacy policy, retention/deletion, xử lý đăng xuất và checklist phát hành Google Play.
11. Kiểm thử ca thiếu quyền, partial grant, revoke khi đang đọc, app background, thiếu dữ liệu và process recreation.
12. Tự thiết kế phương án an toàn từ các tình huống với dữ kiện và đáp án có thể đối chiếu.

## 2. Health Connect là gì, và ai sở hữu dữ liệu?

**Health Connect** cung cấp một kho dữ liệu sức khỏe/thể chất trên thiết bị Android với các quyền đọc/ghi được **người dùng quản lý**. Ứng dụng muốn đọc hoặc ghi loại dữ liệu nào phải dùng Health Connect APIs, khai báo quyền phù hợp và được người dùng cấp quyền. Health Connect **không phải** cloud backend riêng của app và cũng không bảo đảm lúc nào có dữ liệu.

~~~mermaid
flowchart LR
    Watch["Ứng dụng thiết bị / đồng hồ"] -->|"Dữ liệu đã được cho phép ghi"| HC["Health Connect trên thiết bị"]
    Fitness["Ứng dụng tập luyện khác"] -->|"Ghi dữ liệu"| HC
    User["Người dùng"] -->|"Cấp / thu hồi quyền"| HC
    HC -->|"Chỉ dữ liệu và phạm vi được cấp"| Gateway["HealthConnectClient adapter"]
    Gateway --> Repo["WellnessRepository"]
    Repo --> VM["ViewModel / StateFlow"]
    VM --> UI["Compose: nhật ký vận động"]
    Repo --> Cache["Cache tối thiểu nếu cần"]
    Cache --> Room["Room / DataStore local"]
~~~

### 2.1. Các ranh giới trách nhiệm

| Thành phần | Có trách nhiệm gì? | Không được suy diễn |
| --- | --- | --- |
| **Health Connect** | Quản lý bản ghi sức khỏe/thể chất trên thiết bị, áp quyền theo loại dữ liệu | Không tự cấp quyền cho app, không đảm bảo dữ liệu đầy đủ |
| **Ứng dụng nguồn** | Ghi các record mà nó thực sự thu thập/được người dùng cho phép | Không phải mọi nguồn đều có cùng độ chính xác |
| **Ứng dụng học tập** | Chỉ sử dụng loại dữ liệu đã được cho phép và phục vụ mục đích đã giải thích | Không được dùng dữ liệu cho quảng cáo, phân loại rủi ro người học hoặc chia sẻ ngoài mục đích |
| **HealthConnectClient** | API read/write/aggregate, permissions, metadata | Không phải credential cho backend riêng |
| **Room** | Nguồn dữ liệu học tập và cấu hình cục bộ của app | Không tự hưởng quyền Health Connect; bản sao sức khỏe vẫn nhạy cảm |
| **WorkManager** | Lên lịch tác vụ phù hợp theo constraints và quyền hiện có | Không cho phép đọc nền nếu thiếu quyền riêng |
| **Google Play** | Chính sách và khai báo quyền/loại dữ liệu khi phân phối | Khai báo trong manifest chưa bảo đảm được phê duyệt |

### 2.2. Health Connect không tự lấy bước chân từ cảm biến

`READ_STEPS` cho phép đọc những bản ghi Steps có sẵn trong Health Connect. Nếu người dùng chưa dùng ứng dụng ghi bước chân, thiết bị không đồng bộ, hoặc chưa cấp quyền cho nguồn ghi, tổng có thể **vắng dữ liệu**. Nó **không** phải lời gọi trực tiếp tới step-counter sensor và **không** đồng nghĩa có quyền `ACTIVITY_RECOGNITION` hay `BODY_SENSORS`.

Các APIs cảm biến, Wear OS Health Services, Bluetooth/CompanionDeviceManager và Health Connect phục vụ những bài toán khác nhau; không tự thêm quyền cảm biến khi mục đích chỉ đọc tổng bước từ kho Health Connect.

### 2.3. Khả dụng theo thiết bị

Theo hướng dẫn Android Developers hiện hành:

| Thiết bị/hệ điều hành | Cách Health Connect xuất hiện | Hành vi cần thiết của app |
| --- | --- | --- |
| **Android 14/API 34 trở lên** | Health Connect là **system module**, có thể tìm trong Settings | Vẫn phải kiểm tra SDK/provider và từng feature, không tự giả định quyền đã cấp |
| **Android 9–13/API 28–33** | Health Connect dưới dạng ứng dụng được cài/cập nhật qua Google Play | Kiểm tra provider có sẵn và cần update hay không |
| **Android 8/API 26–27** | Thư viện có thể hỗ trợ minSdk của app, nhưng Health Connect provider **không khả dụng** | Tính năng fallback hoặc ẩn tích hợp, không crash |
| **Thiết bị thiếu Google Play services/provider phù hợp** | Có thể không dùng được | Giải thích khả dụng, không ép sideload hoặc tự đọc dữ liệu hệ thống |
| **Work profile không được hỗ trợ** | Có giới hạn đặc thù về quyền và thực thi | Không hứa tính năng hoạt động trong profile đó |

**Khả dụng API SDK khác với dữ liệu/permission thực tế.** Ngay cả khi `getSdkStatus` là `SDK_AVAILABLE`, còn phải kiểm tra quyền READ_STEPS và trường hợp kho trống. Một API hoạt động trên emulator không chứng minh mọi thiết bị/host sản phẩm đều hỗ trợ cùng phiên bản module.

## 3. Bắt đầu từ mục đích được phép, không bắt đầu từ danh sách quyền

Đây là bài về **thiết kế theo phạm vi dữ liệu được phép**: hãy làm tài liệu **đối chiếu tính năng → dữ liệu → hành động → thời gian → bên nhận → chính sách xóa** trước khi viết Manifest.

### 3.1. Ma trận quyền cho ứng dụng giả lập

| Tính năng | Có được đưa vào bản mẫu? | Loại dữ liệu/quyền tối thiểu | Vì sao? |
| --- | --- | --- | --- |
| Người dùng bật “Xem tổng bước hôm nay” | **Có**, nếu sản phẩm đủ điều kiện chính sách | **`READ_STEPS`** | Cần tổng bước của khoảng ngày hiện tại |
| Hiển thị tiến độ đã đọc lúc app foreground | **Có** | `READ_STEPS`; dùng aggregate | Không cần raw steps hay quyền lịch sử |
| Người dùng tự đặt mục tiêu 6.000 bước | Có | **Không cần Health Connect** | Mục tiêu là preference, lưu local |
| Tự động đọc mỗi giờ khi app background | **Không trong phiên bản cơ bản** | Nếu bổ sung: `READ_STEPS` + `READ_HEALTH_DATA_IN_BACKGROUND` | Phải có lý do, feature support và quyền bổ sung |
| Tải dữ liệu trên 30 ngày trước mốc cấp quyền | Không trong bản cơ bản | Nếu bổ sung: `READ_HEALTH_DATA_HISTORY` và quyền record phù hợp | Quyền lịch sử riêng, phải giải trình |
| Ghi bước chân do chính app đo được | Không; app không đo bước | `WRITE_STEPS` chỉ nếu thực sự có dữ liệu chính chủ | Không viết dữ liệu do app không thu thập |
| Đọc nhịp tim | **Không** | Không khai báo `READ_HEART_RATE` | Màn tổng bước không cần nhịp tim |
| Đọc giấc ngủ, cân nặng, dinh dưỡng | **Không** | Không khai báo các `READ_*` tương ứng | Không có tính năng người dùng yêu cầu |
| Đọc bệnh án/medical records | **Không** | Không yêu cầu quyền medical record | Dữ liệu nhạy cảm hơn, quy tắc và feature riêng |
| Dùng bước chân để xếp hạng năng suất học, quảng cáo | **Không** | **Không xin quyền** | Mục đích không được biện minh bởi tính năng sức khỏe mẫu |

Quyền **read** và **write** là hai phạm vi khác nhau: được đọc bước chân không cho phép app tạo bản ghi Steps, và được ghi loại dữ liệu này không có nghĩa được đọc dữ liệu của các ứng dụng khác.

### 3.2. Quy tắc “bốn tối thiểu”

1. **Tối thiểu loại dữ liệu:** chỉ `StepsRecord`, không “xin tất cả cho tiện”.
2. **Tối thiểu hành động:** `READ` không đi kèm `WRITE` nếu app không ghi.
3. **Tối thiểu thời gian/tần suất:** một khoảng ngày hoặc 7 ngày được giải thích, không tự tải nhiều năm; đọc khi mở màn thay vì mọi phút nếu không có lý do.
4. **Tối thiểu nơi lưu/chia sẻ:** sử dụng aggregate cho UI; mặc định **không** sao chép raw records lên Room/server hoặc SDK analytics.

Nếu mục đích thay đổi, phải **đánh giá lại quyền, disclosure, Play Console và user experience**; không lén dùng quyền đã được cấp cho một tính năng khác.

### 3.3. Người dùng cấp một quyền không có nghĩa cấp mọi mục đích

Health Connect cấp quyền kỹ thuật theo **data type và access mode**; nó không thay thế việc app phải giải thích rõ **mục đích, cách dùng, lưu trữ, chia sẻ, retention**. Sự đồng ý bật tính năng tổng bước **không** tự cho phép tải dữ liệu sức khỏe lên server, gửi cho đối tác hoặc dùng để suy đoán bệnh lý.

Nếu một feature không phù hợp chính sách Google Play, cách giải quyết **không phải** đổi tên permission string hay ẩn nó trong thư viện; hãy **không tích hợp Health Connect** cho feature đó.

## 4. Thiết kế quyền theo một luồng người dùng rõ ràng

### 4.1. Từng bước của luồng “Kết nối dữ liệu bước chân”

~~~mermaid
flowchart TD
    A["User mở trang Nhật ký vận động"] --> B{"Tính năng health đủ điều kiện & HC khả dụng?"}
    B -->|"Không"| F["Fallback: mục tiêu thủ công, không đọc HC"]
    B -->|"Có"| C["Giải thích mục đích + phạm vi READ_STEPS"]
    C --> D{"User chọn Kết nối?"}
    D -->|"Không"| F
    D -->|"Có"| E["Kiểm tra getGrantedPermissions"]
    E --> G{"READ_STEPS đã được cấp?"}
    G -->|"Có"| H["Đọc aggregate trong ngày"]
    G -->|"Không"| I["Launcher Health Connect permission"]
    I --> J{"Được cấp READ_STEPS?"}
    J -->|"Không"| F
    J -->|"Có"| H
    H --> K{"Có aggregate hợp lệ?"}
    K -->|"Có"| L["Hiển thị tổng bước + nguồn + mốc dữ liệu"]
    K -->|"Không"| M["Hiển thị Chưa có dữ liệu"]
    L --> N["Mỗi lượt đọc tiếp theo kiểm tra lại quyền"]
    M --> N
~~~

### 4.2. Nên hỏi quyền lúc nào?

**Nên:** Khi người học bấm “Kết nối bước chân” trong tính năng có giải thích mục đích và lợi ích. Trước đó kiểm tra khả dụng và nếu đã có quyền thì không hỏi lại.

**Không nên:** Xin Health Connect permissions ngay splash screen chỉ vì thư viện đã được thêm vào Gradle, hoặc tự khởi dialog mỗi lần người dùng mở màn sau khi từ chối. Với từ chối, đưa lựa chọn **Tiếp tục không kết nối** và một đường để thử lại do người dùng khởi xướng.

**Không nên:** Ở màn “Lưu ghi chú”, xin quyền nhịp tim hoặc giấc ngủ vì đó là luồng học tập không liên quan.

### 4.3. Ma trận trạng thái UI không được gộp làm một

| Trạng thái thực | UI nên nói gì? | API được phép gọi? |
| --- | --- | --- |
| Health Connect không khả dụng | “Thiết bị chưa hỗ trợ kết nối dữ liệu vận động” | **Không** gọi read |
| Provider cần update/install | “Cần cài/cập nhật Health Connect” nếu có đường hợp lệ | **Không** gọi read trước khi ready |
| User chưa quyết định | Giải thích mục đích; nút Kết nối | Chỉ kiểm tra availability/permission |
| User từ chối | “Bạn vẫn có thể đặt mục tiêu thủ công” | **Không** đọc Steps |
| User cấp `READ_STEPS` | “Đang tổng hợp bước chân…” | Đọc đúng loại dữ liệu/thời gian |
| User đã cấp nhưng kho trống | “Chưa có dữ liệu bước chân” | Không gán thành bệnh lý hoặc lỗi |
| Kết quả hợp lệ bằng 0 | “0 bước đã được ghi nhận trong khoảng này” | Khác trường hợp không có dữ liệu |
| User thu hồi quyền khi đang chạy | “Kết nối đã tắt, cần cấp lại nếu muốn” | Dừng truy cập; không tự mở lại quyền |
| Lỗi tạm provider | “Không thể tải dữ liệu lúc này” | Retry có giới hạn nếu quyền vẫn hợp lệ |

**Không được** hiển thị “Bạn đi 0 bước” khi app thực ra **không có quyền**, provider không khả dụng hoặc record chưa được thiết bị ghi nhận. Đó là kết luận sai về dữ liệu người dùng.

## 5. Chuẩn bị SDK và cấu hình theo phiên bản thật

### 5.1. Dependency Kotlin DSL

Trong `app/build.gradle.kts`, ví dụ cấu trúc:

~~~kotlin
android {
    // Với connect-client 1.1.0+,
    // kiểm tra yêu cầu compileSdk và AGP của phiên bản chọn.
    compileSdk = 36
}

dependencies {
    implementation(
        "androidx.health.connect:connect-client:<chosen-compatible-version>"
    )
}
~~~

`<chosen-compatible-version>` là **placeholder**: phải dùng một release đã xác minh tương thích với Gradle/AGP/minSdk của dự án. Tài liệu Android Developers vào thời điểm biên soạn có ví dụ `1.2.0-alpha06` và lưu ý `connect-client 1.1.0+` cần `compileSdk 36`, AGP `8.9.1+`. Không copy placeholder vào production hoặc tự suy mọi phiên bản mới luôn tương thích.

**Chú ý:** Một module có thể đặt `minSdk` thấp để phần học tập thông thường vẫn hoạt động; tích hợp Health Connect cần **feature gating** cho thiết bị thực hỗ trợ provider (thường Android 9/API 28+), không nâng minSdk cho toàn app nếu không có lý do sản phẩm.

### 5.2. AndroidManifest: đúng một quyền cho bản mẫu

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Quyền đọc Steps, không tự thêm WRITE_STEPS hay READ_HEART_RATE. -->
    <uses-permission
        android:name="android.permission.health.READ_STEPS" />

    <!-- Cần để kiểm tra provider trên một số phiên bản Android. -->
    <queries>
        <package android:name="com.google.android.apps.healthdata" />
    </queries>

    <application
        android:label="@string/app_name">

        <!-- Màn giải thích chính sách, định nghĩa ở phần sau. -->
        <activity
            android:name=".PermissionsRationaleActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="androidx.health.ACTION_SHOW_PERMISSIONS_RATIONALE" />
            </intent-filter>
        </activity>

        <activity-alias
            android:name="ViewPermissionUsageActivity"
            android:exported="true"
            android:targetActivity=".PermissionsRationaleActivity"
            android:permission="android.permission.START_VIEW_PERMISSION_USAGE">
            <intent-filter>
                <action android:name="android.intent.action.VIEW_PERMISSION_USAGE" />
                <category
                    android:name="android.intent.category.HEALTH_PERMISSIONS" />
            </intent-filter>
        </activity-alias>

    </application>
</manifest>
~~~

Đây là **manifest rút gọn để học**, không phải manifest đầy đủ cho app thật. Bên trong application còn có Activity chính, theme, provider, WorkManager config và khai báo khác. Khi tích hợp, **merge** khai báo cần thiết vào manifest hiện hữu và kiểm tra kết quả merged manifest.

- `READ_STEPS` được khai báo ở **cấp `<manifest>`**, không bên trong `<application>`.
- `queries` cho phép kiểm tra gói Health Connect provider trên phiên bản liên quan.
- `PermissionsRationaleActivity` cần thực sự tồn tại và hiển thị chính sách riêng tư phù hợp **đúng những data types và mục đích được xin**; link/chính sách phải thống nhất với Google Play Console.
- Activity alias hỗ trợ tuyến mở rationale/privacy từ cơ chế hệ thống trên Android 14+.
- Hướng dẫn Android có thêm **onboarding activity** khi khởi đầu từ app Health Connect và tích hợp yêu cầu thao tác sau permission grant; chỉ khai báo nếu app thật sự cần và phải kiểm tra contract/version.
- Thay `android:label`/package/classes theo dự án. Không thêm attribute `android:exported=true` cho component nhạy cảm ngoài mục đích nhận intent đã định nghĩa.

### 5.3. Đừng nhầm manifest declaration với permission được cấp

Khai báo:

~~~xml
<uses-permission
    android:name="android.permission.health.READ_STEPS" />
~~~

chỉ nói “ứng dụng có thể yêu cầu quyền này”. **Không** cấp quyền tự động. Quyền runtime do người dùng quản lý trong Health Connect; user có thể cấp, từ chối hoặc thu hồi **bất cứ lúc nào**. Bên cạnh đó, Play Console phải khai báo và phê duyệt quyền/loại dữ liệu theo chính sách phát hành—hai tầng này không thay nhau.

### 5.4. Rationale/Privacy screen phải có nội dung thật

Màn `PermissionsRationaleActivity` cần giải thích rõ ràng:

~~~text
Tính năng: Nhật ký vận động tự chọn.
Dữ liệu đọc: Tổng số bước từ Health Connect trong ngày.
Mục đích: Hiển thị tiến độ đi bộ so với mục tiêu tự đặt.
Dữ liệu ghi vào Health Connect: Không.
Chia sẻ tới backend/đối tác: Không trong phiên bản này.
Lưu trữ: Chỉ hiển thị trong phiên làm việc; không lưu raw records.
Cách ngắt kết nối: Health Connect > Quyền ứng dụng > [Ứng dụng].
Cách yêu cầu xóa dữ liệu cache nếu có: Trong phần quản lý dữ liệu của app.
Tính năng vẫn có thể dùng thủ công khi không cấp quyền.
~~~

Đây là **bản mẫu nội dung**, không tự thay thế privacy policy pháp lý/Play Console. Khi kiến trúc thực có lưu aggregate lâu hơn hoặc đồng bộ lên server, phải cập nhật minh bạch—và xem việc đó có đủ điều kiện chính sách hay không.

## 6. Kiểm tra provider trước khi khởi tạo client

### 6.1. Biểu diễn trạng thái khả dụng

~~~kotlin
import android.content.Context
import androidx.health.connect.client.HealthConnectClient

sealed interface HealthConnectAvailability {
    data object Ready : HealthConnectAvailability
    data object ProviderUpdateRequired : HealthConnectAvailability
    data object Unavailable : HealthConnectAvailability
}

fun getHealthConnectAvailability(
    context: Context
): HealthConnectAvailability {
    return when (HealthConnectClient.getSdkStatus(context)) {
        HealthConnectClient.SDK_AVAILABLE ->
            HealthConnectAvailability.Ready

        HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED ->
            HealthConnectAvailability.ProviderUpdateRequired

        else -> HealthConnectAvailability.Unavailable
    }
}
~~~

**Không** gọi `HealthConnectClient.getOrCreate(context)` trước khi xác nhận trạng thái `SDK_AVAILABLE`. Với `SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED`, có thể hướng dẫn người dùng cài/cập nhật provider theo cách Android Developers chỉ dẫn, không tự động mở Play Store liên tục. Với `SDK_UNAVAILABLE`, cung cấp nhánh hoạt động không dùng Health Connect.

### 6.2. Tạo client sau khi xác minh

~~~kotlin
fun createClientIfReady(
    context: Context
): HealthConnectClient? {
    return if (
        HealthConnectClient.getSdkStatus(context) ==
        HealthConnectClient.SDK_AVAILABLE
    ) {
        HealthConnectClient.getOrCreate(context)
    } else {
        null
    }
}
~~~

Trong app thật, đặt việc tạo client trong **data/integration module** hoặc DI ở điểm phù hợp; ViewModel không cần biết provider package name, còn Composable không nên tự tạo client mới mọi recomposition.

### 6.3. Health Connect availability không phải một Boolean duy nhất

Một tính năng advanced như background read cần:

~~~text
Provider SDK_AVAILABLE
  + feature flag FEATURE_READ_HEALTH_DATA_IN_BACKGROUND AVAILABLE
  + quyền READ_STEPS granted
  + quyền READ_HEALTH_DATA_IN_BACKGROUND granted
  + request đúng thời gian / scope
  = có thể thử đọc bước chân trong background
~~~

Bất cứ điều kiện nào thiếu đều khiến app phải bỏ qua/hoãn việc đọc và cung cấp đường thao tác phù hợp. Không đánh đồng “đã cài Health Connect” với “được phép xem toàn bộ record”.


## 7. Khai báo permission contract: không xin quyền thay người dùng

### 7.1. Chỉ một quyền cho tính năng mẫu

~~~kotlin
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.StepsRecord

object WellnessHealthPermissions {
    val readSteps: String =
        HealthPermission.getReadPermission(
            StepsRecord::class
        )

    val forDailySteps: Set<String> = setOf(readSteps)
}
~~~

Với bản mẫu:

- **`forDailySteps` chỉ chứa `READ_STEPS`**, không `WRITE_STEPS`.
- Không thêm quyền nhịp tim, giấc ngủ, cân nặng chỉ vì thư viện có hỗ trợ.
- Không thêm `READ_HEALTH_DATA_IN_BACKGROUND` hoặc `READ_HEALTH_DATA_HISTORY` khi chưa có màn riêng giải thích nhu cầu và feature support.
- Không dùng quyền Health Connect đã có để upload sức khỏe sang endpoint của ứng dụng nếu chưa có mục đích, disclosure và quy trình pháp lý/phân phối thích hợp.

### 7.2. Đọc quyền thực tế ngay trước khi truy cập

~~~kotlin
import androidx.health.connect.client.HealthConnectClient

class StepsPermissionChecker(
    private val client: HealthConnectClient
) {
    suspend fun hasReadSteps(): Boolean {
        val granted =
            client.permissionController.getGrantedPermissions()

        return WellnessHealthPermissions.readSteps in granted
    }
}
~~~

Hàm này đọc trạng thái **hiện tại** từ Health Connect, không dựa vào Boolean `wasGranted=true` lưu trong Room/DataStore từ phiên trước. Người dùng có thể cấp rồi thu hồi trong Settings khi app đang chạy.

**Không dùng:**

~~~kotlin
// SAI: lưu cờ vĩnh viễn từ kết quả xin quyền lần trước.
if (preferences.healthPermissionGranted) {
    readAllHealthRecords()
}
~~~

Cờ local không có thẩm quyền quyết định quyền đọc; `getGrantedPermissions()` là nguồn kiểm tra quyền. Ngay cả khi check thành công, quyền có thể bị thu hồi **giữa check và read** nên API vẫn phải xử lý lỗi permission.

### 7.3. Contract yêu cầu quyền qua Activity Result API

Trong một màn Compose, có thể đăng ký launcher:

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.health.connect.client.PermissionController

@Composable
fun DailyStepsPermissionPanel(
    available: Boolean,
    onPermissionResult: (Boolean) -> Unit,
    onUseWithoutHealthData: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract =
            PermissionController.createRequestPermissionResultContract()
    ) { granted: Set<String> ->
        onPermissionResult(
            WellnessHealthPermissions.readSteps in granted
        )
    }

    Column {
        Text(
            "Tùy chọn kết nối tổng bước chân từ Health Connect " +
                "để xem tiến độ so với mục tiêu tự đặt."
        )
        Button(
            enabled = available,
            onClick = {
                // Chỉ kích hoạt vì thao tác rõ ràng của user.
                launcher.launch(WellnessHealthPermissions.forDailySteps)
            }
        ) {
            Text("Kết nối số bước")
        }

        Button(onClick = onUseWithoutHealthData) {
            Text("Tiếp tục không kết nối")
        }
    }
}
~~~

**Ý nghĩa giới hạn của snippet:**

- `available` do owner/ViewModel cung cấp **sau** khi kiểm tra `HealthConnectClient.getSdkStatus`. Không launch khi provider chưa có.
- Đây là mẫu cho nhánh **chưa có READ_STEPS**. Nếu quyền đã có, UI nên cho đọc trực tiếp mà **không mở prompt**; xem mục 7.4.
- `onPermissionResult(true)` là sự kiện UI để ViewModel **kiểm tra lại quyền và đọc dữ liệu**, không thay chính lệnh `getGrantedPermissions()`.
- Người dùng từ chối phải tiếp tục dùng app được; không spam popup permission trong `LaunchedEffect`/recomposition.
- Màn này không tự khởi request permission từ Worker, Receiver hoặc service trong background.
- Các chuỗi UI thực tế nên nằm trong `strings.xml`, có TalkBack và mô tả cách tắt quyền.

### 7.4. Luồng đúng khi bấm “Kết nối”

~~~text
User tap Kết nối số bước
  -> Nếu provider không available: show fallback
  -> Gọi permissionController.getGrantedPermissions()
      |-- READ_STEPS đã có -> không hiện dialog -> loadDailySteps()
      |-- READ_STEPS chưa có -> launcher.launch({READ_STEPS})
                              |-- grant -> kiểm tra lại -> loadDailySteps()
                              |-- deny -> fallback
~~~

Ở ví dụ Compose mục 7.3, button minh họa **phần launch của trường hợp chưa được cấp**; thành phần Activity/ViewModel có thể làm bước `getGrantedPermissions` trước và chỉ render panel khi cần. Không đọc dữ liệu Health Connect ngay trong callback Compose khi chưa kiểm tra quyền và không ghi side effects trong thân composable.

### 7.5. Partial grant và nhiều quyền độc lập

Một ứng dụng nâng cao có hai tính năng độc lập:

- “Tổng bước” xin `READ_STEPS`.
- “Xem giấc ngủ” nếu thực sự đủ điều kiện, có màn riêng và xin `READ_SLEEP`.

Nếu user chỉ cấp READ_STEPS, **vẫn cho phép tổng bước hoạt động**, tắt/ẩn phần giấc ngủ thay vì giả định cả set được cấp. Đừng viết:

~~~kotlin
// SAI cho tính năng có thể hoạt động độc lập:
if (!granted.containsAll(allPossibleHealthPermissions)) {
    disableEveryHealthFeature()
}
~~~

Thay bằng khả năng theo từng feature:

~~~kotlin
val canShowSteps =
    WellnessHealthPermissions.readSteps in granted

// canShowSleep phải do permission màn Sleep thực sự khai báo,
// yêu cầu và kiểm tra riêng nếu tính năng đó tồn tại.
~~~

Một permission có thể bị thu hồi riêng; trạng thái UI phải được tính lại khi ứng dụng quay lại foreground và trước truy cập. **Không yêu cầu toàn bộ quyền vào một lần onboarding** chỉ để giảm số màn.

## 8. Đọc tổng bước đúng: aggregate() thay vì cộng toàn bộ raw records

### 8.1. Vì sao Steps là dữ liệu tích lũy dễ đếm trùng?

Health Connect có thể chứa nhiều `StepsRecord` từ nhiều nguồn, thời khoảng chồng lấn. Nếu tải các raw records rồi cộng `count` thủ công, tổng có thể **đếm lặp**. Android Developers khuyến nghị `aggregate()` với `StepsRecord.COUNT_TOTAL` cho tổng tích lũy.

**Sai về nghiệp vụ trong nhiều trường hợp:**

~~~kotlin
// CỐ TÌNH SAI VỀ NGHĨA:
// response.records.sumOf { it.count } khi có nhiều nguồn
// có thể double count các khoảng trùng lặp.
~~~

**Hướng đúng:** Hỏi Health Connect tổng đã aggregate trong **một khoảng thời gian xác định**.

### 8.2. Định nghĩa kết quả rõ ràng

~~~kotlin
sealed interface DailyStepsReadResult {
    data class Success(
        val day: java.time.LocalDate,
        val steps: Long
    ) : DailyStepsReadResult

    data class NoData(
        val day: java.time.LocalDate
    ) : DailyStepsReadResult

    data object PermissionRequired : DailyStepsReadResult
    data object ProviderUnavailable : DailyStepsReadResult
    data object TemporarilyUnavailable : DailyStepsReadResult
}
~~~

Tách `NoData` và `Success(steps=0)`. Với aggregate metric, **null** nghĩa không có giá trị aggregate trong response; nó không được tự động chuyển thành 0 rồi nói người dùng “không đi bộ”. Nếu API trả số 0 như aggregate hợp lệ, `Success(0)` mới có nghĩa số được ghi nhận bằng 0 theo khoảng tính.

### 8.3. Múi giờ: “hôm nay” không phải mọi lúc đều bằng 24 giờ tính lùi

Để lấy một **ngày lịch địa phương**:

~~~kotlin
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

data class DayTimeWindow(
    val start: Instant,
    val endExclusive: Instant
)

fun localCalendarDayWindow(
    day: LocalDate,
    zone: ZoneId
): DayTimeWindow {
    return DayTimeWindow(
        start = day.atStartOfDay(zone).toInstant(),
        endExclusive = day.plusDays(1)
            .atStartOfDay(zone).toInstant()
    )
}
~~~

Sử dụng `LocalDate` và `ZoneId` thay vì viết:

~~~kotlin
// CỐ TÌNH SAI cho mục tiêu "cả ngày hôm nay":
val start = Instant.now().minusSeconds(24 * 60 * 60)
~~~

24 giờ trượt là **24 giờ gần nhất**, không phải **từ 00:00 tới 00:00 ngày sau**. Ở múi giờ có chuyển DST, một ngày lịch có thể không đúng 24 giờ; phép `plusDays(1).atStartOfDay(zone)` mô tả ranh giới ngày chính xác hơn.

### 8.4. Adapter đọc tổng bước từ Health Connect

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.time.TimeRangeFilter
import kotlinx.coroutines.CancellationException
import java.time.LocalDate
import java.time.ZoneId

class HealthConnectDailyStepsReader(
    private val client: HealthConnectClient
) {
    private val readStepsPermission =
        HealthPermission.getReadPermission(StepsRecord::class)

    suspend fun readDay(
        day: LocalDate,
        zone: ZoneId
    ): DailyStepsReadResult {
        try {
            val granted =
                client.permissionController.getGrantedPermissions()
            if (readStepsPermission !in granted) {
                return DailyStepsReadResult.PermissionRequired
            }

            val window = localCalendarDayWindow(day, zone)

            val response = client.aggregate(
                AggregateRequest(
                    metrics = setOf(StepsRecord.COUNT_TOTAL),
                    timeRangeFilter = TimeRangeFilter.between(
                        window.start,
                        window.endExclusive
                    )
                )
            )

            val total: Long? =
                response[StepsRecord.COUNT_TOTAL]

            return if (total == null) {
                DailyStepsReadResult.NoData(day)
            } else {
                DailyStepsReadResult.Success(
                    day = day,
                    steps = total
                )
            }
        } catch (canceled: CancellationException) {
            throw canceled
        } catch (denied: SecurityException) {
            // Có thể bị thu hồi quyền sau lúc check.
            return DailyStepsReadResult.PermissionRequired
        } catch (error: Exception) {
            // Phân loại cụ thể hơn trong app thật:
            // provider/IPC tạm lỗi, unavailable, v.v.
            return DailyStepsReadResult.TemporarilyUnavailable
        }
    }
}
~~~

**Giải thích:**

1. **Trước mỗi lượt đọc**, adapter lấy granted permissions thật.
2. Chỉ truy vấn `StepsRecord.COUNT_TOTAL`, không yêu cầu raw heart-rate/sleep.
3. `TimeRangeFilter.between(start,end)` giới hạn **một ngày** với mốc đầu/cuối `Instant`.
4. Không log response, không gửi dữ liệu sức khỏe vào analytics. Nếu sản phẩm không cần cache, trả trực tiếp kết quả cho UI.
5. `CancellationException` được truyền lên để không biến user navigation/cancellation thành “provider lỗi”.
6. `SecurityException` được coi là **quyền không đủ hoặc đã bị thu hồi**, không retry liên tục bằng Worker.
7. Các lỗi khác được trình bày đơn giản như `TemporarilyUnavailable` trong bài; production nên phân loại `HealthConnectException`/provider unavailable/unsupported/timeouts theo contract và SDK version.
8. Bài chỉ minh họa đường **foreground read**. Không suy đoạn code chạy được từ periodic WorkManager trong background nếu chưa có quyền và feature background read.
9. `NoData` không phải `Success(0)`; UI cần giữ khác biệt.
10. Dữ liệu chỉ đúng theo những records có trong Health Connect và chính sách xử lý nguồn; không nên dùng để kết luận y tế.

### 8.5. Đọc trong ngày khi người dùng mở màn

~~~kotlin
import java.time.LocalDate
import java.time.ZoneId

suspend fun loadTodaySteps(
    reader: HealthConnectDailyStepsReader
): DailyStepsReadResult {
    val zone = ZoneId.systemDefault()
    val today = LocalDate.now(zone)
    return reader.readDay(today, zone)
}
~~~

Đây là hành động khi app **đang foreground** sau người dùng chọn kết nối. Nó không yêu cầu một periodic Worker hay quyền đọc dữ liệu nền.

**Lưu ý múi giờ của dữ liệu:** Nếu app cho phép người dùng chọn múi giờ chuyên đề, lấy zone từ cấu hình đó; nếu người dùng đi qua vùng có thay đổi múi giờ, cần định nghĩa trải nghiệm “ngày hôm nay” theo zone hiện tại hoặc zone cố định của người dùng. Không lẫn timezone hiển thị với **UTC storage** của từng record.

### 8.6. Nếu cần đọc raw records, phải có lý do rõ

`readRecords(ReadRecordsRequest<StepsRecord>(...))` phù hợp khi sản phẩm thật cần danh sách từng interval/source để xử lý một chức năng đã được công bố. Khi đó:

- Chỉ đọc record type/time range thật sự cần.
- Xử lý **`pageToken`/phân trang** tới khi đủ dữ liệu; đừng chỉ lấy trang đầu.
- Bảo quản `metadata.id` và `dataOrigin.packageName` khi cần đồng bộ/dedupe.
- Không tự cộng các khoảng trùng rồi báo “tổng” như một aggregate chuẩn.
- Không giữ raw intervals lâu dài nếu chỉ cần tổng ngày.
- Đối với lịch sử ngoài khoảng mặc định, phải có quyền/feature lịch sử riêng theo API.

Đối với bài tập mẫu, **không dùng raw read** là một quyết định thiết kế có chủ đích để giảm dữ liệu truy cập.

## 9. Compose và ViewModel: dùng StateFlow, không phát permission dialog khi recomposition

### 9.1. Một trạng thái UI có đủ nhánh

~~~kotlin
sealed interface StepsUiState {
    data object Initial : StepsUiState
    data object Loading : StepsUiState
    data object NeedsPermission : StepsUiState
    data object NotSupported : StepsUiState
    data object NoRecords : StepsUiState

    data class Ready(
        val steps: Long,
        val dailyGoal: Long,
        val dateLabel: String
    ) : StepsUiState

    data class Error(
        val message: String
    ) : StepsUiState
}
~~~

### 9.2. ViewModel chỉ quản lý hành động sau khi user consent

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.ZoneId

class DailyStepsViewModel(
    private val reader: HealthConnectDailyStepsReader
) : ViewModel() {

    private val _state =
        MutableStateFlow<StepsUiState>(StepsUiState.Initial)
    val state: StateFlow<StepsUiState> = _state.asStateFlow()

    fun onPermissionResult() {
        refreshFromHealthConnect()
    }

    fun refreshFromHealthConnect() {
        viewModelScope.launch {
            _state.value = StepsUiState.Loading

            val zone = ZoneId.systemDefault()
            val day = LocalDate.now(zone)
            val result = reader.readDay(day, zone)

            _state.value = when (result) {
                is DailyStepsReadResult.Success ->
                    StepsUiState.Ready(
                        steps = result.steps,
                        dailyGoal = 6_000L,
                        dateLabel = day.toString()
                    )

                is DailyStepsReadResult.NoData ->
                    StepsUiState.NoRecords

                DailyStepsReadResult.PermissionRequired ->
                    StepsUiState.NeedsPermission

                DailyStepsReadResult.ProviderUnavailable ->
                    StepsUiState.NotSupported

                DailyStepsReadResult.TemporarilyUnavailable ->
                    StepsUiState.Error(
                        "Không thể đọc dữ liệu lúc này"
                    )
            }
        }
    }
}
~~~

`dailyGoal=6000` ở đây chỉ là **giá trị ví dụ do user tự đặt**; app production nên lấy từ repository/DataStore hoặc form nhập mục tiêu, không áp một ngưỡng y khoa cho mọi người. ViewModel ở ví dụ nhận reader đã được DI cung cấp sau khi provider available; app thật phải có một branch khi reader không tạo được.

### 9.3. Composable render các nhánh riêng biệt

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun DailyStepsSummary(viewModel: DailyStepsViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    when (val current = state) {
        StepsUiState.Initial ->
            Text("Chọn kết nối nếu bạn muốn xem số bước.")

        StepsUiState.Loading ->
            Text("Đang đọc số bước...")

        StepsUiState.NeedsPermission ->
            Text("Bạn chưa cấp quyền đọc bước chân.")

        StepsUiState.NotSupported ->
            Text("Thiết bị chưa hỗ trợ kết nối này.")

        StepsUiState.NoRecords ->
            Text("Chưa có dữ liệu bước chân cho ngày này.")

        is StepsUiState.Ready ->
            Text(
                "Đã ghi nhận " + current.steps +
                    " bước / mục tiêu " + current.dailyGoal
            )

        is StepsUiState.Error ->
            Text(current.message)
    }
}
~~~

Compose chỉ **render** state. Những thao tác xin quyền hoặc đọc Health Connect được kích hoạt ở **event handlers** và owner phù hợp; không gọi `reader.readDay()` trực tiếp trong thân Composable làm nó chạy lại nhiều lần do recomposition.

### 9.4. Phục hồi quyền sau khi user vào Settings

User có thể:

~~~text
T0  App đang hiện Ready(4200 bước).
T1  User ra Settings > Health Connect > App permissions.
T2  User thu hồi READ_STEPS.
T3  User quay lại ứng dụng.
T4  App kiểm tra getGrantedPermissions lại.
T5  UI chuyển NeedsPermission; không hiển thị số cũ
    như kết quả hiện đang được phép truy cập.
~~~

Một `onResume` hoặc lifecycle-aware refresh có thể là nơi kiểm tra lại permission. Nếu người dùng đã ngắt kết nối, không tự gọi permission launcher trong `onResume`; hãy đưa lại nút “Kết nối” để họ tự quyết định.

Nếu đã cache aggregate cũ, cần chính sách rõ: **xóa hoặc không tiếp tục hiển thị** tùy consent/retention đã công bố; không lợi dụng copy trong Room để tiếp tục sử dụng dữ liệu Health Connect sau khi quyền bị thu hồi.

## 10. Kiểm soát mục đích/consent tách biệt với grant kỹ thuật

`PermissionController` cho biết loại dữ liệu Health Connect app **được phép truy cập theo hệ thống**. Sản phẩm vẫn phải có **quy tắc nội bộ** cho mục đích và user opt-in.

Ví dụ:

~~~kotlin
data class WellnessFeaturePolicy(
    val userEnabledFeature: Boolean,
    val allowLocalDailyStepsDisplay: Boolean,
    val allowServerUpload: Boolean
)

fun mayReadStepsForDisplay(
    policy: WellnessFeaturePolicy,
    hasReadStepsPermission: Boolean
): Boolean {
    return policy.userEnabledFeature &&
        policy.allowLocalDailyStepsDisplay &&
        hasReadStepsPermission
}
~~~

Trong bản mẫu:

~~~text
userEnabledFeature       = true/false theo lựa chọn
allowLocalDailyStepsDisplay = true chỉ khi đã được giải thích
allowServerUpload        = false
hasReadStepsPermission   = kết quả getGrantedPermissions hiện tại
~~~

**Không biến một cờ `allowServerUpload=false` thành cấu hình có thể bật âm thầm từ remote config**. Nếu sau này thêm tính năng chia sẻ dữ liệu, nó phải được đánh giá riêng về quyền, Play policy, disclosure/consent, bảo mật truyền tải, retention và backend.

### 10.1. Tách hai hành động trong giao diện

Người học có thể:

1. **Tắt tính năng Nhật ký vận động trong ứng dụng** — ngừng đọc, ẩn UI liên quan, xóa cache theo retention policy. Việc này không nhất thiết tự thu hồi Health Connect grant trong Settings nếu code không gọi API tương ứng.
2. **Thu hồi quyền Health Connect từ Settings** — hệ thống ngăn các lần đọc tiếp theo. App cần nhận diện và xử lý dữ liệu cũ đã sao chép theo policy riêng.

Đừng gộp hai hành động và báo rằng app đã “thu hồi quyền hệ thống” khi bạn chỉ xóa một Boolean trong DataStore.

### 10.2. Phân biệt quyền runtime và việc gửi dữ liệu ra ngoài

Ngay cả khi người dùng cấp `READ_STEPS`, **mặc định mẫu này không upload tổng bước lên server**. WorkManager sync bài học/ghi chú của app là một luồng khác, không được vô tình serialize thêm `DailyStepsReadResult` vào payload.

Kiểm tra cả logging/interceptors/telemetry: không ghi raw health records hoặc tổng bước gắn định danh người dùng vào crash report/analytics không cần thiết. Bảo vệ dữ liệu khi lưu local và khi truyền HTTPS là cần thiết nếu có lưu/chia sẻ theo use case hợp lệ, nhưng **mã hóa không thay sự đồng ý và giới hạn mục đích**.

## 11. Các “mức quyền” mở rộng không được tự động xin cùng READ_STEPS

### 11.1. Đọc dữ liệu nền cần thêm permission riêng

Nếu ứng dụng có nhu cầu thực sự và được phép đọc sức khỏe khi không có UI foreground, trên các nền tảng hỗ trợ phải kiểm tra:

- `HealthConnectFeatures.FEATURE_READ_HEALTH_DATA_IN_BACKGROUND` khả dụng.
- Người dùng đã cấp `READ_STEPS`.
- Người dùng **cũng** cấp `HealthPermission.PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND`.
- Manifest/Play Console khai báo đúng tính năng/quyền bổ sung.
- WorkManager/Worker kiểm tra lại cả hai quyền ở **mỗi lượt chạy**.

**Không có điều kiện nào cho phép bỏ qua các bước chỉ vì WorkManager đã được enqueue trước lúc user thu hồi quyền.**

~~~kotlin
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.HealthConnectFeatures
import androidx.health.connect.client.permission.HealthPermission

suspend fun canReadStepsInBackground(
    client: HealthConnectClient
): Boolean {
    val featureSupported =
        client.features.getFeatureStatus(
            HealthConnectFeatures.FEATURE_READ_HEALTH_DATA_IN_BACKGROUND
        ) == HealthConnectFeatures.FEATURE_STATUS_AVAILABLE

    if (!featureSupported) return false

    val permissions =
        client.permissionController.getGrantedPermissions()

    return (
        WellnessHealthPermissions.readSteps in permissions &&
        HealthPermission.PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND
            in permissions
    )
}
~~~

### 11.2. Manifest bổ sung chỉ khi phiên bản sản phẩm thực sự cần

~~~xml
<!-- CHỈ thêm cho một use case đọc nền đủ điều kiện. -->
<uses-permission
    android:name="android.permission.health.READ_HEALTH_DATA_IN_BACKGROUND" />
~~~

Đoạn này là **một tùy chọn mở rộng**, **không** thuộc manifest bản mẫu chỉ đọc ngày hiện tại. Khi product team bỏ tính năng đọc nền, cũng phải xóa quyền khỏi merged manifest, runtime permission sets và Play Console declarations.

### 11.3. Quyền lịch sử không giống quyền nền

Health Connect thường giới hạn dữ liệu lịch sử app có thể đọc theo cửa sổ khoảng **30 ngày trước thời điểm quyền lần đầu được cấp** (có khác biệt theo Android version và dữ liệu do chính app ghi). Muốn đọc xa hơn trên nền tảng hỗ trợ, cần thêm:

- `HealthPermission.PERMISSION_READ_HEALTH_DATA_HISTORY`.
- Feature `FEATURE_READ_HEALTH_DATA_HISTORY` khả dụng.
- Mục đích sản phẩm cụ thể, user permission grant, manifest và khai báo Play.
- Range thực sự cần, không mặc định “mọi năm”.

**Ví dụ:** mục tiêu chỉ là tổng bước **ngày hôm nay** — không xin history. Nếu thêm màn phân tích quá trình tập luyện **12 tháng**, phải giải trình tại sao không đủ dữ liệu 30 ngày, bảo đảm hệ điều hành hỗ trợ và trình bày lựa chọn riêng.

### 11.4. Bảng phân biệt ba quyền

| Phạm vi | Vai trò | Không tự cấp kèm |
| --- | --- | --- |
| **`READ_STEPS`** | Đọc loại dữ liệu Steps mà user cho phép | Không mặc định đọc background/lịch sử xa |
| **`READ_HEALTH_DATA_IN_BACKGROUND`** | Mở khả năng **đọc nền** khi feature và permission cho phép | Không cấp quyền đọc Steps nếu thiếu READ_STEPS |
| **`READ_HEALTH_DATA_HISTORY`** | Mở rộng quyền đọc ngoài cửa sổ lịch sử mặc định khi hỗ trợ | Không đồng nghĩa được đọc nền |
| **`WRITE_STEPS`** | Ghi StepsRecord nếu app có nguồn và mục đích phù hợp | Không đồng nghĩa READ_STEPS |
| **Các `READ_*` khác** | Phạm vi data types riêng | Không được suy từ quyền Steps |

### 11.5. Tại sao không “hợp thức hóa” bằng foreground service?

Tự khởi một foreground service chỉ để né permission background mà không có use case FGS hợp lệ là thiết kế không đáng tin và có thể vi phạm chính sách nền tảng. Android Developers có lưu ý khả năng foreground reads khi app đang foreground, nhưng **không** có nghĩa một Worker hoặc FGS tùy ý sẽ luôn chạy hoặc tự có quyền đọc sức khỏe nền trên mọi Android version.

Bài mẫu dùng đọc trực tiếp **khi người dùng đang ở màn tính năng**, không triển khai background read. Nếu thật sự cần background, hãy kiểm tra yêu cầu FGS/WorkManager và các API/version cụ thể, thông báo cho người dùng và có phương án fallback.


## 12. WorkManager: chỉ chạy với phạm vi đã được cấp, không âm thầm thu thập

Nhóm có thể đã dùng WorkManager để upload ghi chú offline và đồng bộ nội dung khóa học. **Không vì thế mà có quyền tự động đọc Health Connect trong background.** Đây là hai đường dữ liệu độc lập với mục đích và quyền khác nhau.

### 12.1. Trường hợp bản mẫu: không cần background read

~~~mermaid
sequenceDiagram
    actor Learner as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant HC as Health Connect
    participant Room as Room (dữ liệu học)

    Learner->>UI: Mở Nhật ký vận động
    UI->>VM: Yêu cầu hiển thị bước hôm nay
    VM->>HC: Kiểm tra READ_STEPS
    HC-->>VM: Đã cấp
    VM->>HC: aggregate(StepsRecord.COUNT_TOTAL, ngày hiện tại)
    HC-->>VM: Kết quả / NoData
    VM-->>UI: StepsUiState
    Note over Room: Không phải đích lưu raw Steps trong phiên bản này
~~~

Đây là đường **đơn giản và ít quyền** nhất cho một màn chỉ xem tổng bước khi người dùng đang mở app. Người dùng không cần đồng ý đọc sức khỏe trong background để tính năng này hữu ích.

### 12.2. Một bản mở rộng có yêu cầu đọc nền thực sự

Nếu một sản phẩm sức khỏe **đủ điều kiện** thực sự cần làm mới dữ liệu trong background (ví dụ tổng bước hiển thị trong phần báo cáo đã được người dùng bật), Worker chỉ có thể đọc khi:

1. `HealthConnectClient.getSdkStatus(context) == SDK_AVAILABLE`.
2. Feature `FEATURE_READ_HEALTH_DATA_IN_BACKGROUND` available.
3. `READ_STEPS` **và** `READ_HEALTH_DATA_IN_BACKGROUND` đều đang granted.
4. User đã bật đúng tính năng và không thu hồi consent nội bộ.
5. App không vi phạm giới hạn cửa sổ lịch sử, account scope và chính sách dữ liệu.

Một **Worker minh họa**, không thuộc bản tối thiểu:

~~~kotlin
import android.content.Context
import androidx.health.connect.client.HealthConnectClient
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.time.LocalDate
import java.time.ZoneId

class AllowedBackgroundStepsWorker(
    context: Context,
    params: WorkerParameters,
    private val optIn: WellnessOptInStore,
    private val summarySink: LocalStepsSummarySink
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        // Không tạo client/đọc trước khi có opt-in thật.
        if (!optIn.isEnabled()) return Result.success()

        if (
            HealthConnectClient.getSdkStatus(
                applicationContext
            ) != HealthConnectClient.SDK_AVAILABLE
        ) {
            return Result.success()
        }

        val client =
            HealthConnectClient.getOrCreate(applicationContext)

        if (!canReadStepsInBackground(client)) {
            // Không retry vô hạn khi bị từ chối/thu hồi quyền.
            return Result.success()
        }

        return try {
            val zone = ZoneId.systemDefault()
            val result = HealthConnectDailyStepsReader(
                client
            ).readDay(LocalDate.now(zone), zone)

            when (result) {
                is DailyStepsReadResult.Success -> {
                    summarySink.saveAllowedSummary(
                        day = result.day,
                        stepTotal = result.steps
                    )
                    Result.success()
                }
                is DailyStepsReadResult.NoData -> {
                    summarySink.markNoData(result.day)
                    Result.success()
                }
                DailyStepsReadResult.PermissionRequired -> {
                    Result.success()
                }
                DailyStepsReadResult.ProviderUnavailable -> {
                    Result.success()
                }
                DailyStepsReadResult.TemporarilyUnavailable -> {
                    // Production: phân loại lỗi trước khi retry.
                    Result.retry()
                }
            }
        } catch (canceled: CancellationException) {
            throw canceled
        }
    }
}
~~~

`WellnessOptInStore` và `LocalStepsSummarySink` là **interfaces của ứng dụng**, không phải API Health Connect. Chúng cần được triển khai với policy thật, lưu tối thiểu, tách account và có cấu hình retention/deletion. Constructor có dependencies tùy biến cần **WorkerFactory/DI**, WorkManager mặc định không tạo constructor 4 tham số. Đoạn code không phải bản build-ready độc lập.

**Quan trọng về retry:** Khi quyền không còn hoặc người dùng tắt tính năng, Worker trả `success` theo nghĩa “không có việc được phép làm”, **không ghi dữ liệu sức khỏe và không retry**. Khi lỗi provider tạm thời, có thể retry với backoff nếu quyền còn hợp lệ; nhưng `TemporarilyUnavailable` trong snippet chưa tách permanent/temporary nên bản thật **phải phân loại**, tránh loop lỗi cấu hình. `Result.success()` ở đây **không chứng minh đã đọc thành công Health Connect**, chỉ là request xử lý xong theo policy.

### 12.3. Một periodic schedule không cho giờ đọc chính xác

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun scheduleAllowedStepsSummary(context: Context) {
    val request =
        PeriodicWorkRequestBuilder<AllowedBackgroundStepsWorker>(
            1, TimeUnit.HOURS
        )
            .setConstraints(
                Constraints.Builder()
                    // Không mặc nhiên yêu cầu mạng:
                    // Health Connect là datastore on-device.
                    .build()
            )
            .build()

    WorkManager.getInstance(context)
        .enqueueUniquePeriodicWork(
            "allowed-steps-summary",
            ExistingPeriodicWorkPolicy.KEEP,
            request
        )
}
~~~

- Health Connect là kho **trên thiết bị**, nên bản thân `aggregate` không đòi Internet tới backend của app. `NetworkType.CONNECTED` chỉ cần nếu một use case hợp lệ còn thực sự cần kết nối khác.
- Periodic WorkManager có **chu kỳ tối thiểu 15 phút** nhưng bị constraints/Doze/standby hoãn; một giờ trong ví dụ **không** hứa đúng mỗi giờ.
- **Đừng gọi hàm schedule chỉ vì app startup**. Nó chỉ được dùng nếu feature background read đã được phê duyệt, user opt-in và permissions/feature support đã được xác nhận ở foreground.
- Worker tự **recheck** trước mọi lượt, vì việc schedule được tạo khi có quyền không bảo đảm quyền còn hợp lệ lúc chạy.
- `WorkInfo` của periodic work không vào terminal `SUCCEEDED` sau một chu kỳ. Phải kiểm tra domain outcome và policy.
- Nên **cancel unique periodic work** khi user tắt kết nối/tắt tính năng; không hủy WorkManager sync ghi chú vì đó là workflow độc lập.

### 12.4. Không lấy quyền trong Worker

Đây là hành vi sai:

~~~kotlin
// SAI: permission launcher là UI activity contract,
// không khởi dialog từ background CoroutineWorker.
override suspend fun doWork(): Result {
    permissionLauncher.launch(
        setOf(HealthPermission.PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND)
    )
    // ...
}
~~~

**Đúng hơn:** User chủ động yêu cầu trên UI và nhận lựa chọn rõ ràng khi app foreground; Worker chỉ làm công việc **sau khi đủ scope**. Nếu thiếu, không đọc; có thể trình bày lại tùy chọn khi user vào màn đúng tính năng.

### 12.5. Không trộn dữ liệu sức khỏe vào work input/output

`WorkManager.Data` không phù hợp để cất raw health records, bearer token hoặc lượng dữ liệu lớn. Nó có giới hạn kích thước và tồn tại trong database WorkManager; WorkInfo có thể được quan sát. Thay vì `workDataOf("heartRates" to ...)`, Worker nên đọc đúng nguồn đã được phép và chỉ lưu summary tối thiểu nếu policy yêu cầu.

**Mặc định bài mẫu không có Worker sức khỏe.** Code `AllowedBackgroundStepsWorker` nằm ở đây **để minh họa điều kiện cần nếu sản phẩm được mở rộng đúng quy định**, không phải yêu cầu người học bật quyền nền trong bài tập cơ bản.

## 13. Nguồn dữ liệu, đếm trùng và “không có dữ liệu”

### 13.1. Cùng một giờ có thể có nhiều nguồn Steps

Ví dụ giả lập:

| Nguồn | Khoảng | Số bước ghi nhận |
| --- | --- | ---: |
| Đồng hồ A | 09:00–09:30 | 1.200 |
| Điện thoại B | 09:00–09:30 | 950 |
| Điện thoại B | 09:30–10:00 | 600 |

Cộng thẳng tất cả được **2.750**, nhưng hai nguồn đầu **chồng lấn khoảng thời gian**. Con số đó **không tự động là tổng bước thực**. Với tổng bước, nên dùng `StepsRecord.COUNT_TOTAL` qua `aggregate()` để Health Connect áp dụng cơ chế tổng hợp/dedupe phù hợp theo nguồn và chính sách nền tảng.

**Không cố tự chọn “nguồn đáng tin nhất” bằng cách nhìn package name rồi âm thầm bỏ nguồn còn lại** nếu sản phẩm chưa định nghĩa chính sách và cách giải thích. User có thể thay thứ tự ưu tiên nguồn Activity/Sleep trong Health Connect và nguồn dữ liệu có thể đổi sau khi cấp quyền.

### 13.2. Metadata giúp giải thích nguồn, không phải profile người dùng

Một `Record` có thể chứa:

- `metadata.id`: ID record phía Health Connect.
- `metadata.dataOrigin.packageName`: package của app nguồn.
- `metadata.lastModifiedTime`: thời điểm record được cập nhật.
- `metadata.clientRecordId/clientRecordVersion`: định danh/version khi app nguồn cung cấp.
- `startTime/endTime` và zone offset theo loại record.

Đọc metadata để **đối chiếu record và chống trùng** trong use case thật sự cần raw records. Không dùng danh sách ứng dụng đã ghi dữ liệu sức khỏe làm dấu fingerprint, tiếp thị hay suy luận hoạt động đời sống riêng tư.

### 13.3. Cần có “unknown” trong domain model

Trong màn UI:

~~~text
Provider unsupported          -> Không hỗ trợ kết nối
Permission denied/revoked     -> Chưa kết nối / Quyền bị thu hồi
Permission granted, no data   -> Chưa có bản ghi trong khoảng này
Aggregate Success(0)          -> 0 bước được ghi nhận trong khoảng này
Aggregate Success(2450)       -> 2450 bước được ghi nhận
Provider transient error      -> Chưa thể tải dữ liệu lúc này
Cached result stale           -> Số liệu đã lưu lúc ... (không nói hiện tại)
~~~

Không coi `0` là kết luận về tình trạng sức khỏe, và không chia sẻ cho giáo viên/đồng nghiệp những trạng thái “không vận động” khi dữ liệu chưa có hoặc quyền bị từ chối. Với một ứng dụng học tập, dữ liệu này đặc biệt dễ bị dùng sai làm thước đo sự chuyên cần—**đó không phải mục đích của ví dụ**.

### 13.4. Khi có nhiều tài khoản ứng dụng

Health Connect là nguồn dữ liệu tại thiết bị/người dùng, không tự liên kết với tài khoản backend của app học tập. Nếu app có `account-A` và `account-B`:

- Không tự sao chép aggregate đã đọc khi A đăng nhập sang B.
- Không để Room cache của A hiện trên màn của B hoặc widget của B.
- Khi switch account, phải hủy những jobs/collectors liên quan và xử lý cache có account scope.
- Trước khi đọc lại, kiểm tra feature enabled/permission state theo **người đang sử dụng app**.
- Nếu sản phẩm không có cơ chế tách dữ liệu đáng tin trên thiết bị dùng chung, **không cache Health Connect data** là mặc định đơn giản hơn.

## 14. Đồng bộ hai chiều là một dự án riêng, không phải một quyền đã có sẵn

Bài mẫu chỉ đọc aggregate bước, nên **không cần `insertRecords`, `updateRecords`, `deleteRecords` hoặc change tokens**. Khi app thực sự **tạo dữ liệu sức khỏe** (ví dụ một tính năng tập luyện tự ghi buổi tập do người dùng bắt đầu), một thiết kế hai chiều có trách nhiệm cần quyền và contract riêng.

### 14.1. Ghi chỉ dữ liệu do app có trách nhiệm tạo

Nếu sản phẩm có một feature ghi tập luyện:

- Định nghĩa record type phù hợp, chẳng hạn `ExerciseSessionRecord` nếu thực sự có buổi tập đúng loại.
- Xin quyền `WRITE_EXERCISE` **tại feature ghi này** theo mục đích rõ, không vì bản đọc Steps.
- Chỉ ghi các sự kiện được app thực sự đo/ghi nhận hoặc do người dùng xác nhận.
- Gắn `Metadata.clientRecordId` ổn định và `clientRecordVersion` tăng hợp lệ để idempotent/update.
- Không ghi dữ liệu phỏng đoán, không giả mạo nguồn thiết bị khác, không thay đổi record của ứng dụng nguồn không có quyền.

Một khung định danh (không phải implementation ghi Exercise hoàn chỉnh):

~~~kotlin
data class AppWorkoutIdentity(
    val appWorkoutId: String,   // ID nội bộ bền vững
    val localVersion: Long      // Tăng khi dữ liệu workout đổi
)

fun shouldPublishToHealthConnect(
    userEnabledWriting: Boolean,
    grantedWriteExercise: Boolean,
    hasWorkoutDataToPublish: Boolean
): Boolean {
    return userEnabledWriting &&
        grantedWriteExercise &&
        hasWorkoutDataToPublish
}
~~~

`write permission granted` chỉ là một điều kiện kỹ thuật. Điều kiện nội bộ `userEnabledWriting` và bản ghi hợp lệ không được bỏ qua. Trước khi tạo record thật, dùng đúng API/metadata và xử lý timezone/duration của `ExerciseSessionRecord`.

### 14.2. Upsert bằng clientRecordId/version

Health Connect hỗ trợ `insertRecords` có hành vi upsert khi app gửi `clientRecordId` trùng, và xét `clientRecordVersion` để tránh một bản cũ ghi đè bản mới. **Không** tạo một clientRecordId mới ngẫu nhiên mỗi lần retry cho cùng một workout—làm thế có thể sinh bản ghi trùng.

~~~text
App workout ID: workout-47
Version 1 -> publish với clientRecordId=workout-47, version=1
Network/IPC retry -> vẫn dùng đúng identity/version 1
User sửa workout -> version=2, cùng clientRecordId
Không được tạo workout-47-copy-2 chỉ vì retry.
~~~

Điều này tương tự nguyên tắc mutation ID của đồng bộ Room, nhưng lưu ý **Health Connect và server backend có contract/version riêng**. Không tự coi `metadata.id` do Health Connect tạo và `clientRecordId` của app là cùng một giá trị.

### 14.3. Kéo thay đổi theo Changes token nếu thật sự cần mirror

Một feature đã được người dùng cho phép đồng bộ dữ liệu Health Connect vào datastore của app có thể dùng:

~~~kotlin
import androidx.health.connect.client.changes.UpsertionChange
import androidx.health.connect.client.changes.DeletionChange
import androidx.health.connect.client.request.ChangesTokenRequest
import androidx.health.connect.client.records.ExerciseSessionRecord

suspend fun initialWorkoutChangesToken(
    client: HealthConnectClient
): String {
    return client.getChangesToken(
        ChangesTokenRequest(
            recordTypes = setOf(ExerciseSessionRecord::class)
        )
    )
}
~~~

**Luồng xử lý concept:**

~~~text
Permission/feature hợp lệ
  -> getChangesToken(recordTypes được phép)
  -> Lưu token liên kết loại record/account
  -> getChanges(token)
  -> UpsertionChange: kiểm tra data origin/ID/lastModifiedTime
  -> DeletionChange: dùng record ID đã lưu để xóa bản sao phù hợp
  -> Lặp tới khi hasMore=false
  -> Commit thay đổi local và nextChangesToken an toàn
  -> Lần sau sử dụng token mới
~~~

Những điểm phải giữ:

- Token cần được **lưu bền vững cùng trạng thái áp dụng dữ liệu**, tránh crash làm mất sự kiện hoặc nhảy token khi chưa commit.
- `DeletionChange` chỉ mang **record ID**, không chứa record type vì lý do riêng tư; cần mapping record ID→type trong datastore, hoặc dùng token riêng cho từng type.
- Không import lại `UpsertionChange` do **chính package app** ghi nếu hợp đồng sync không cần vòng phản hồi.
- Changes token **có thể hết hạn nếu không dùng khoảng 30 ngày**; cần chiến lược re-read/dedupe trong **phạm vi còn được phép**, không xin toàn bộ dữ liệu ngoài phạm vi để chữa token hết hạn.
- Nếu user thu hồi một loại quyền trong set nhiều loại, token tổng có thể lỗi; Android khuyến nghị tách token theo data type khi phù hợp.
- Không lưu biến `nextChangesToken` vào Room trước khi các changes tương ứng được xử lý bền vững.
- Xử lý record xóa từ Health Connect mà không hồi sinh dữ liệu cũ từ cache của app, nếu quyền và chính sách sản phẩm yêu cầu đồng bộ xóa.

### 14.4. Không sao chép dữ liệu Health Connect chỉ vì “dễ sync”

Đối với màn tổng bước hôm nay, thiết kế đơn giản nhất vẫn là **aggregate trực tiếp khi foreground**. Một pipeline mirror hàng trăm nghìn bản ghi tăng:

- Dữ liệu nhạy cảm nằm ở nhiều nơi.
- Rủi ro double counting và xóa không nhất quán.
- Khối lượng permissions/retention/backup.
- Phức tạp trên Android 13–14 migration, thay đổi nguồn, account switching.
- Gánh nặng kiểm thử/giải trình trước Google Play.

**Không** kéo cả hệ thống sync vào tính năng chỉ cần một con số tổng hợp.

## 15. Bảo mật, retention, revocation và quyền xóa dữ liệu

### 15.1. Nguyên tắc riêng tư cho từng lớp

| Nơi dữ liệu xuất hiện | Rủi ro | Quyết định mặc định của bài |
| --- | --- | --- |
| Health Connect datastore | Dữ liệu sức khỏe do nhiều app ghi | Không thay đổi; chỉ đọc tổng được cấp |
| RAM của app | Snapshot tổng bước còn sau khi UI rời đi | Không giữ lâu hơn nhu cầu hiển thị |
| Room/DataStore của app | Bản sao sức khỏe có thể tồn tại sau logout/revoke | **Không cache raw records**; cache summary chỉ nếu có mục đích/retention rõ |
| WorkManager database | Input/output có thể lưu và bị quan sát | Không đưa health payload vào `Data` |
| Logcat/crash/analytics | Vô tình ghi số bước gắn account ID | Chỉ log metadata kỹ thuật an toàn, không giá trị sức khỏe |
| Backend API | Dữ liệu rời thiết bị, thêm bên xử lý | **Không upload** trong ví dụ |
| Widget/notification | Lộ dữ liệu khi màn khóa/home screen | Không hiển thị sức khỏe cá nhân nếu không có opt-in và kiểm soát bề mặt |
| Backup | Cache đi sang thiết bị/cloud khác | Đánh giá chính sách Android backup/restore và loại dữ liệu nhạy cảm |

### 15.2. Thu hồi quyền không tự xóa những bản sao app đã tạo

Đây là lỗi thiết kế đáng chú ý:

~~~text
T0  User đã cấp READ_STEPS.
T1  App đọc aggregate và lưu vào Room.
T2  User thu hồi READ_STEPS trong Health Connect Settings.
T3  Health Connect chặn những lượt đọc mới.
T4  Room của app vẫn có dữ liệu cũ từ T1 nếu app không xóa.
~~~

Không được quảng cáo “Bạn đã tắt Health Connect, toàn bộ dữ liệu đã xóa” nếu app **chưa xử lý cache/backend/backup** tương ứng.

Trong bài mẫu tránh lưu raw data, nên rủi ro nhỏ hơn. Nếu app có cache:

1. Có cột/source tag xác định bản nào được tạo từ Health Connect.
2. Khi user tắt tính năng, **xóa hoặc xử lý dữ liệu cache theo mục đích/retention đã công bố**.
3. Khi runtime phát hiện quyền bị thu hồi, không tiếp tục dùng bản đã cache cho một mục đích không còn hợp lệ.
4. Xóa WorkManager jobs riêng của tính năng nếu không còn được phép.
5. Với dữ liệu đã gửi lên server theo một use case được cho phép, cần cơ chế xóa backend và quản lý backup/retention đúng chính sách.
6. Sau đăng xuất, không để user khác trên thiết bị thấy các giá trị của account trước.

### 15.3. Gợi ý mô hình cache tối thiểu nếu sản phẩm thật cần offline display

~~~kotlin
data class DailyHealthSummaryCache(
    val accountScope: String,
    val calendarDay: java.time.LocalDate,
    val zoneId: String,
    val stepsTotal: Long,
    val readAtMillis: Long,
    val source: String // Ví dụ "health_connect"
)
~~~

**Cần giải trình cho chính cache này**: vì sao màn cần dữ liệu offline, ai có quyền xem, giữ bao lâu, có được backup không, xóa lúc nào. `source` không phải cơ chế mã hóa. Nếu không có lý do rõ ràng, **đừng tạo bảng này** và dùng kết quả aggregate trong RAM khi màn hiện ra.

### 15.4. Không có permission không có nghĩa tự động đủ điều kiện dùng dữ liệu theo cách khác

Một server từng nhận dữ liệu sức khỏe không trở nên được phép tiếp tục xử lý nó cho quảng cáo chỉ vì user đã thu hồi quyền Health Connect. **Permission system, dữ liệu đã thu thập, consent cho mục đích, yêu cầu xóa và chính sách pháp luật là các lớp khác nhau.**

Bài này không đưa ra tư vấn pháp lý cá nhân; khi product thực sự xử lý sức khỏe nhạy cảm, nhóm cần review quy định áp dụng theo khu vực triển khai, chính sách Google Play và hợp đồng data sharing.

### 15.5. Không dùng dữ liệu để đưa ra quyết định y tế

Tổng bước không phải dữ liệu đủ để chẩn đoán, điều trị hoặc kết luận một người có bệnh. Một tính năng vận động trong nền tảng học tập nên hiển thị “số bước được ghi nhận theo nguồn có sẵn”, cho phép người học tự điều chỉnh mục tiêu; tránh câu như “Bạn không đạt 6.000 bước nên sức khỏe đang nguy hiểm”. Với ứng dụng y tế thật, yêu cầu an toàn và pháp lý cao hơn nhiều.


## 16. Kiểm thử permission-first bằng fake trước, thiết bị thật sau

Một kết nối Health Connect có thể thành công trong tình huống “đã cấp mọi quyền” nhưng thất bại ở những tình huống quan trọng hơn: **provider không có, người dùng từ chối, permission bị thu hồi khi app vào Settings, partial grant, khoảng dữ liệu rỗng hoặc SDK bị cập nhật**.

### 16.1. Tách logic quyết định để kiểm thử bằng Kotlin thuần

~~~kotlin
data class WellnessAccessSnapshot(
    val userOptedIn: Boolean,
    val sdkReady: Boolean,
    val readStepsGranted: Boolean,
    val backgroundFeatureAvailable: Boolean,
    val backgroundReadGranted: Boolean,
    val historyFeatureAvailable: Boolean,
    val historyReadGranted: Boolean
)

object WellnessAccessDecisions {

    fun canReadForeground(
        value: WellnessAccessSnapshot
    ): Boolean {
        return value.userOptedIn &&
            value.sdkReady &&
            value.readStepsGranted
    }

    fun canReadBackground(
        value: WellnessAccessSnapshot
    ): Boolean {
        return canReadForeground(value) &&
            value.backgroundFeatureAvailable &&
            value.backgroundReadGranted
    }

    fun canReadOldHistory(
        value: WellnessAccessSnapshot
    ): Boolean {
        return canReadForeground(value) &&
            value.historyFeatureAvailable &&
            value.historyReadGranted
    }
}
~~~

**Bản mẫu chỉ dùng `canReadForeground`.** Hai quyết định sau chỉ minh họa quyền bổ sung cho những tính năng được duyệt riêng, không tự tạo chúng vào bản phát hành.

### 16.2. Unit test: read permission không tự thành background/history

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class WellnessAccessDecisionsTest {

    private val readOnlySteps = WellnessAccessSnapshot(
        userOptedIn = true,
        sdkReady = true,
        readStepsGranted = true,
        backgroundFeatureAvailable = true,
        backgroundReadGranted = false,
        historyFeatureAvailable = true,
        historyReadGranted = false
    )

    @Test
    fun foregroundReadDoesNotGrantBackgroundOrHistory() {
        assertTrue(
            WellnessAccessDecisions.canReadForeground(readOnlySteps)
        )
        assertFalse(
            WellnessAccessDecisions.canReadBackground(readOnlySteps)
        )
        assertFalse(
            WellnessAccessDecisions.canReadOldHistory(readOnlySteps)
        )
    }

    @Test
    fun revocationStopsEveryReadPath() {
        val revoked = readOnlySteps.copy(
            readStepsGranted = false
        )

        assertFalse(
            WellnessAccessDecisions.canReadForeground(revoked)
        )
        assertFalse(
            WellnessAccessDecisions.canReadBackground(revoked)
        )
        assertFalse(
            WellnessAccessDecisions.canReadOldHistory(revoked)
        )
    }

    @Test
    fun disabledFeatureStopsEveryReadPath() {
        val off = readOnlySteps.copy(
            userOptedIn = false,
            backgroundReadGranted = true,
            historyReadGranted = true
        )

        assertFalse(
            WellnessAccessDecisions.canReadForeground(off)
        )
        assertFalse(
            WellnessAccessDecisions.canReadBackground(off)
        )
    }
}
~~~

Test chứng minh cách **ra quyết định** dựa trên snapshot quyền. Nó chưa chứng minh Health Connect SDK trả đúng permission set ở thiết bị thực, và không thay test xử lý `SecurityException` trong lúc đọc.

### 16.3. Health Connect Testing library

AndroidX cung cấp artifact `androidx.health.connect:connect-testing` với:

- `FakeHealthConnectClient` để thử đọc/ghi/aggregate/changelog trong memory.
- `FakePermissionController` để grant/revoke permission sets.
- Overrides/stubs để mô phỏng lỗi IPC, SecurityException, thiếu data và các responses không thường gặp.
- API giả để test paging/changes tokens trong những feature phức tạp.

Dependency Kotlin DSL minh họa:

~~~kotlin
dependencies {
    testImplementation(
        "androidx.health.connect:connect-testing:<compatible-version>"
    )
}
~~~

Artifact `connect-testing` là nhánh **alpha** theo tài liệu Android hiện hành, có thể thay đổi APIs. Ví dụ trong tài liệu năm 2026 đã dùng `1.0.0-alpha04`; hãy khóa phiên bản tương thích với `connect-client` của dự án, không copy placeholder. Có thể cần thêm `kotlinx-coroutines-test` và JUnit tương ứng.

### 16.4. Test kiểm tra lại quyền trước mỗi aggregate

Một ví dụ sử dụng fake client + fake permission controller:

~~~kotlin
import androidx.health.connect.client.testing.FakeHealthConnectClient
import androidx.health.connect.client.testing.FakePermissionController
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId

class DailyStepsPermissionTest {

    @Test
    fun missingPermissionReturnsRequiredWithoutReading() =
        runTest {
            val fakePermissions = FakePermissionController(
                grantAll = false
            )
            val fake = FakeHealthConnectClient(
                permissionController = fakePermissions
            )

            val reader = HealthConnectDailyStepsReader(fake)

            val result = reader.readDay(
                LocalDate.of(2026, 12, 15),
                ZoneId.of("Asia/Ho_Chi_Minh")
            )

            assertEquals(
                DailyStepsReadResult.PermissionRequired,
                result
            )
        }

    @Test
    fun grantedThenRevokedReturnsRequiredAgain() =
        runTest {
            val fakePermissions = FakePermissionController(
                grantAll = false
            )
            fakePermissions.grantPermission(
                WellnessHealthPermissions.readSteps
            )

            val fake = FakeHealthConnectClient(
                permissionController = fakePermissions
            )
            val reader = HealthConnectDailyStepsReader(fake)

            // Trước ca này không cần mock aggregate thật:
            // test quan trọng nhất là lần đọc SAU khi revoke.
            fakePermissions.revokePermission(
                WellnessHealthPermissions.readSteps
            )

            val result = reader.readDay(
                LocalDate.of(2026, 12, 15),
                ZoneId.of("Asia/Ho_Chi_Minh")
            )

            assertEquals(
                DailyStepsReadResult.PermissionRequired,
                result
            )
        }
}
~~~

**Điểm phải nắm:** `FakeHealthConnectClient` **không tự kiểm tra permissions** ở mọi thao tác như hệ thống thật. Vì vậy test trên bảo vệ bằng **permission guard do chính app viết**. Để test thu hồi quyền **giữa check và aggregate**, dùng overrides/stubs của fake tạo `SecurityException` ở thao tác aggregate rồi assert adapter trả `PermissionRequired`; không chỉ kiểm tra việc giả lập `getGrantedPermissions` trả set rỗng.

Các ca mà test fixture đã được cấp quyền cũng cần stub aggregate response phù hợp. Không giả định fake tự tổng hợp Steps từ records chính xác như platform mà không thiết lập/stub theo contract của testing library.

### 16.5. Test múi giờ và tính “ngày”

Không cần Health Connect provider để test `localCalendarDayWindow`. Ví dụ:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.Duration
import java.time.LocalDate
import java.time.ZoneId

class LocalDayWindowTest {

    @Test
    fun fixedOffsetZoneHas24HourDayForThisDate() {
        val window = localCalendarDayWindow(
            LocalDate.of(2026, 12, 15),
            ZoneId.of("Asia/Ho_Chi_Minh")
        )

        assertEquals(
            24L,
            Duration.between(
                window.start,
                window.endExclusive
            ).toHours()
        )
    }

    @Test
    fun dstTransitionMayHave23HourCalendarDay() {
        val window = localCalendarDayWindow(
            LocalDate.of(2026, 3, 8),
            ZoneId.of("America/New_York")
        )

        assertEquals(
            23L,
            Duration.between(
                window.start,
                window.endExclusive
            ).toHours()
        )
    }
}
~~~

Mục đích của test thứ hai là chứng minh **“một ngày lịch” không luôn bằng 24 giờ**. Nếu dùng `Instant.now().minusSeconds(86400)`, app có thể đọc trùng hoặc bỏ khoảng thời gian gần DST transition.

### 16.6. Instrumentation/device test với Health Connect Toolbox

Android Developers cung cấp **Health Connect Toolbox** để tạo bản ghi **giả lập phục vụ kiểm thử** trên thiết bị/emulator phù hợp. Quy trình:

1. Kiểm tra provider availability trên thiết bị thử.
2. Cài Toolbox theo tài liệu chính thức và grant **quyền ghi Steps cho Toolbox**.
3. Dùng Toolbox chèn record Steps với ngày/khoảng/số bước test đã định.
4. Từ app đang thử, giải thích và yêu cầu **chỉ READ_STEPS**.
5. Đọc aggregate cho ngày/zone mục tiêu, đối chiếu kết quả và no-data cases.
6. Thu hồi quyền READ_STEPS từ Health Connect Settings.
7. Quay lại app, xác nhận không crash, không đọc tiếp và UI không báo số cũ là dữ liệu hợp lệ hiện tại.
8. Test provider unavailable/update required trên một cấu hình thiết bị khác.
9. Nếu có multi-source data, thêm record chồng lấn từ sources phù hợp rồi so sánh aggregate với quy tắc nền tảng.
10. Xóa dữ liệu test và bảo đảm **không bao giờ dùng thông tin sức khỏe thật của người dùng trong CI**.

### 16.7. Ma trận kiểm thử cốt lõi

| Test | Setup | Hành động | Expected |
| --- | --- | --- | --- |
| **P01** | HC unavailable | Mở màn | Fallback; không crash/read |
| **P02** | Provider cần update | Bấm kết nối | Hướng dẫn update; không gọi client sớm |
| **P03** | Chưa cấp READ_STEPS | Bấm kết nối | Chỉ xin READ_STEPS, có lý do rõ |
| **P04** | User từ chối | Quay lại màn | Tiếp tục thủ công, không ép xin lại |
| **P05** | READ_STEPS đã granted | Mở màn | Không hiện prompt thừa, đọc aggregate |
| **P06** | Kho Steps trống | Read ngày | NoData, không báo 0 bước kết luận |
| **P07** | Aggregate 0 hợp lệ | Read ngày | Success(0), không nhầm NoData |
| **P08** | Aggregate 2.450 | Read ngày | Hiển thị 2.450/goal, không upload |
| **P09** | Cấp rồi thu hồi trong Settings | onResume/đọc tiếp | NeedsPermission, không dùng quyền cũ |
| **P10** | Thu hồi giữa check/read | API ném SecurityException | Không crash/retry nóng, PermissionRequired |
| **P11** | Only READ_STEPS | Background Worker | Không đọc Health Connect |
| **P12** | Có feature nền nhưng thiếu permission nền | Worker | Không đọc, không prompt |
| **P13** | User đã tắt tính năng | Worker còn scheduled | Không truy cập, cancel work nếu có |
| **P14** | Chưa có history permission | Đọc ngoài khoảng mặc định | Không cố bypass, giải thích giới hạn |
| **P15** | Hai nguồn Steps trùng khoảng | Tổng ngày | Dùng aggregate, không raw sum |
| **P16** | Chuyển account A→B | Mở lại màn | Không lộ cached summary của A |
| **P17** | LocalDate DST | Tính ngày | Đúng 23h/25h khi có chuyển DST |
| **P18** | App process recreation | Mở lại màn | Kiểm tra grant thật, không tin Boolean lưu |
| **P19** | User chọn disconnect | Ngắt kết nối | Dừng truy cập, thu hồi quyền theo contract, xóa cache |
| **P20** | HC có dữ liệu, app không đủ use case Play | Review thiết kế | Không yêu cầu Health Connect permission |

### 16.8. Kiểm thử âm tính quan trọng hơn happy path

Một bài test chỉ đảm bảo màn hiển thị “2450 bước” sau khi grant **chưa đủ**. Cần chứng minh:

- Không đọc Health Connect khi quyền bị thu hồi.
- Không yêu cầu quyền khác ngoài mục đích.
- Không để app crash khi provider không có hoặc bị cập nhật.
- Không lấy dữ liệu của account cũ để render cho account mới.
- Không đọc background nếu thiếu scope riêng.
- Không upload/ghi log bước chân chỉ vì interceptor chạy.
- Không chẩn đoán khi dữ liệu rỗng/0.
- Dữ liệu được đọc **đúng ngày và không đếm trùng** trong test nhiều nguồn.


## 17. Ngắt kết nối thực sự: tắt tính năng không đủ nếu nút nói “Thu hồi quyền”

Android Developers có hướng dẫn UX riêng cho **“Sync with Health Connect”** và **“Manage access”** trong Settings của app.

### 17.1. Ba nút có semantics khác nhau

| Nút trong app | Điều được làm | Không được báo sai |
| --- | --- | --- |
| **Tạm dừng kết nối** | Đặt user opt-in false; dừng các read/write/background jobs | Không báo đã thu hồi quyền hệ thống nếu chưa gọi API |
| **Quản lý quyền Health Connect** | Mở Health Connect Settings cho user tự chọn data types | Không tự thay quyền khi user chưa đồng ý |
| **Ngắt kết nối Health Connect** | Gọi `revokeAllPermissions()` theo contract, ngừng jobs và xử lý local cache | Không báo toàn bộ backend đã xóa nếu chưa xử lý data ở đó |

### 17.2. Lời gọi thu hồi quyền

~~~kotlin
import androidx.health.connect.client.HealthConnectClient

suspend fun disconnectHealthConnect(
    client: HealthConnectClient,
    disableFeatureAndStopJobs: suspend () -> Unit,
    clearLocalHealthCache: suspend () -> Unit
) {
    // Cấu hình nội bộ tắt trước để tránh race enqueue đọc mới.
    disableFeatureAndStopJobs()

    // Thu hồi toàn bộ Health Connect permissions của app.
    client.permissionController.revokeAllPermissions()

    // Xóa dữ liệu đã sao chép theo retention policy.
    clearLocalHealthCache()
}
~~~

Đây là **khung flow ngắt kết nối**, chưa có giao thức transaction giữa Health Connect và Room/WorkManager. Ứng dụng thật cần:

- Đặt `featureEnabled=false` **bền vững trước** khi cancel jobs; mọi Worker đọc lại opt-in.
- Xử lý exception từ revoke IPC và cache clear, không hiển thị success giả nếu bước nào thất bại.
- Nếu `clearLocalHealthCache` thất bại, đánh dấu pending local deletion và có đường hoàn thành khi app có cơ hội chạy.
- Cung cấp đường mở **Health Connect Settings** để user tự xem/cắt quyền. Hướng dẫn Android ghi nhận việc phản ánh trạng thái sau `revokeAllPermissions()` đôi khi **không hiển thị ngay trong Health Connect cho tới khi app restart**.
- Không dùng `revokeAllPermissions()` như “thu hồi riêng READ_STEPS” nếu app còn một feature Health Connect khác được user dùng; đây là **thu hồi toàn bộ permissions của app**.
- Không xóa records **do ứng dụng khác ghi** trong Health Connect khi user chỉ muốn ngắt kết nối app của bạn.
- Xóa dữ liệu app đã gửi backend (nếu có) đòi một quy trình tách riêng và báo trạng thái trung thực.

### 17.3. Nếu chỉ một feature tắt còn feature khác tiếp tục

Khi sản phẩm có cả “Steps” và “Workout log”:

- **Tắt Steps feature:** ngừng đọc Steps và xóa cache Steps theo policy, nhưng không mặc nhiên `revokeAllPermissions()` nếu cần giữ quyền ghi của Workout feature khác.
- **Ngắt toàn bộ Health Connect:** giải thích và gọi `revokeAllPermissions()`, dừng mọi Health Connect flows.
- Quyền hệ thống của từng loại có thể được user quản lý trong Health Connect Settings. Không tự giả định Kotlin có API revoke **từng permission** nếu contract hiện tại chỉ hỗ trợ `revokeAllPermissions()`.

### 17.4. Tránh xin quyền lặp khi user đã từ chối

Hướng dẫn Health Connect nêu trạng thái **người dùng chọn Cancel nhiều lần**: app cần tôn trọng từ chối và chỉ đường tới màn Settings khi cần, không mở popup xin quyền vô hạn. Với tính năng tùy chọn trong app học tập, cách tốt là giữ **“Tiếp tục không kết nối”** luôn khả dụng và để người học chủ động thử lại từ Settings/tính năng đó.

## 18. Google Play và phát hành: permission được user cấp chưa đủ

Chính sách phân phối là một **cổng quyết định**, không chỉ giấy tờ đính kèm.

### 18.1. Use case có được phép không?

Chính sách Health Connect yêu cầu tính năng liên quan tới **sức khỏe/thể chất có lợi ích rõ cho người dùng**, thuộc use cases được phép, không dùng cho mục đích ngoài phạm vi công bố. Một ứng dụng đào tạo thông thường **không tự động đạt điều kiện**.

**Phương án thay thế không cần Health Connect** phải luôn được xem xét nếu tính năng chỉ là:

- Đếm thời gian học và nhắc giải lao.
- Cho phép người học tự đánh dấu đã đi bộ.
- Gamification điểm thưởng không thực sự vì sức khỏe.
- Phân loại năng suất học, đánh giá nhân viên/sinh viên hoặc cá nhân hóa quảng cáo bằng dữ liệu sức khỏe.

Với tính năng Nhật ký vận động tự chọn, đội sản phẩm vẫn phải **chứng minh mục tiêu sức khỏe hợp lệ và được phê duyệt**, không coi mô tả ví dụ trong bài là phán quyết của Google Play.

### 18.2. Cần khớp ba nơi

~~~text
AndroidManifest.xml
  READ_STEPS

Màn UI/Privacy rationale
  Chỉ tổng bước hiện tại -> tính năng vận động tự chọn
  Không write, không background, không server upload

Google Play Console
  Health apps declaration
  Health Connect data type justification: Steps READ
  Data safety + privacy policy phù hợp
~~~

Một lỗi điển hình:

~~~text
Manifest: READ_STEPS, READ_HEART_RATE, READ_SLEEP
UI: "Chỉ cần tổng bước"
Play Console: "Chỉ xin Steps"
~~~

Đây là **mâu thuẫn phải sửa**. Xóa các quyền dư khỏi merged manifest và loại mọi đường code đọc dư trước khi đăng ký/đệ trình.

### 18.3. Checklist khi gửi bản phát hành

- [ ] Tính năng Health Connect có **mục đích sức khỏe đủ điều kiện** và mô tả rõ ràng cho user.
- [ ] Mỗi data type permission có **user-facing feature tương ứng**, không xin “dự phòng”.
- [ ] READ/WRITE/BACKGROUND/HISTORY được phân tích **riêng**, không gom một lời đồng ý.
- [ ] UI request xuất hiện sau giải thích mục đích và hành động chủ động.
- [ ] Có luồng **từ chối, thu hồi, ngắt kết nối, quản lý quyền**.
- [ ] `PermissionsRationaleActivity` hiển thị policy đúng với Google Play Store.
- [ ] Bản khai **Health apps declaration**, **Data safety** và privacy policy đã điền theo chính sách hiện hành.
- [ ] Privacy policy công khai, truy cập được, mô tả dữ liệu đọc/lưu/chia sẻ/xóa.
- [ ] App không upload/analytics/log dữ liệu Health Connect ngoài mục đích.
- [ ] Đã kiểm thử Android 13 APK và Android 14+ system module, thiết bị có/không có provider.
- [ ] Không có background/history permission trong release nếu feature chưa thực sự dùng.
- [ ] WorkManager/Room vẫn hoạt động đúng cho **dữ liệu học tập** khi Health Connect bị tắt.
- [ ] Bản release-like đã được kiểm tra **merged manifest**.
- [ ] Nếu sau này thêm data type, cập nhật **Play Console declarations**, UI, privacy và test.
- [ ] Với medical records, phải xét điều kiện nghiêm ngặt hơn; bản mẫu **không** yêu cầu phạm vi đó.

### 18.4. Không lẫn chính sách với API behavior

Một APK debug có thể chạy `aggregate` trên thiết bị thử khi user cấp permission. Điều đó **không** bảo đảm tính năng được Google Play cho phép phát hành. Ngược lại, Play declaration không tự cấp `READ_STEPS` trên thiết bị; user vẫn quyết định.

**Ba điều kiện độc lập:**

1. **Eligible product use** được xác định theo chính sách và mục đích.
2. **Manifest/Play declarations** đủ chính xác cho package phát hành.
3. **Runtime consent/permission** được cấp **trên thiết bị của user**.

Thiếu một trong ba thì không được thực hiện hoạt động truy cập đó theo cách đã định.


## 19. Bài thực hành tổng hợp: chỉ đọc khi có quyền và đúng mục đích

### Dữ kiện chung

Một tính năng sức khỏe (giả định đã được xác nhận phù hợp chính sách) tên **“Nhật ký vận động tự chọn”** được tích hợp vào ứng dụng học tập Android. Đội sản phẩm công bố:

~~~text
Tính năng:
  User tự bật để xem tổng số bước trong ngày.
  Mục tiêu giả lập tự đặt: 6.000 bước/ngày.

Đọc từ Health Connect:
  StepsRecord.COUNT_TOTAL, chỉ ngày hiện tại.
  Foreground only trong phiên bản đầu.

Không làm:
  Không đọc HeartRate, Sleep, Weight, Medical Records.
  Không ghi Steps/Workout.
  Không đọc lịch sử ngoài phạm vi mặc định.
  Không đọc nền.
  Không upload dữ liệu sức khỏe lên backend.
  Không dùng làm điểm học tập, quảng cáo, chẩn đoán.

Dữ liệu học tập:
  Room có ghi chú và pending sync riêng.
  WorkManager đồng bộ ghi chú qua HTTPS, không mang steps.
~~~

**Mỗi phần dưới đây là một ca/tình huống độc lập** trừ khi tự có timeline. Không cộng kết quả của các ca khác nhau thành một phiên permission hoặc account duy nhất.

### Phần A — chọn dữ liệu và quyền

Cho sáu đề xuất:

1. **A1:** User mở màn tổng bước hôm nay và tự chọn kết nối.
2. **A2:** Product thêm yêu cầu “đọc nhịp tim ngay vì có thể sau này cần”.
3. **A3:** User muốn đặt mục tiêu 6.000 bước nhưng không kết nối Health Connect.
4. **A4:** Team backend muốn upload raw records để “phân tích hành vi học”.
5. **A5:** Product có tính năng ghi một buổi tập do user trực tiếp tạo và xác nhận (giả sử đủ điều kiện chính sách).
6. **A6:** Product chỉ cần đếm thời gian ngồi học 45 phút và nhắc giải lao.

Hãy trả lời cho mỗi đề xuất: có cần Health Connect hay không, loại READ/WRITE tối thiểu, có cần quyền nền/lịch sử không, dữ liệu có được gửi backend theo mặc định không?

### Phần B — tổng bước ngày 15/12/2026

Giả lập **Android 14+, SDK_AVAILABLE, READ_STEPS granted, user opted in**, app foreground.

~~~text
Múi giờ user:      Asia/Ho_Chi_Minh (UTC+07)
Ngày cần đọc:      2026-12-15
Mục tiêu tự đặt:   6.000 bước

Raw records giả lập:
  Phone A: 09:00–10:00, count=1.600
  Watch B: 09:00–10:00, count=1.800

Health Connect aggregate API trong test trả:
  StepsRecord.COUNT_TOTAL = 2.450 bước

Lưu ý: 2.450 là fixture của giả lập, KHÔNG
phải số suy ra bằng phép cộng hai raw records chồng lấn.
~~~

Hãy giải:

1. `localCalendarDayWindow` bắt đầu và kết thúc tại những `Instant` UTC nào?
2. Nếu tự cộng 1.600 + 1.800 ra bao nhiêu, vì sao không dùng làm tổng?
3. `readDay` trả kiểu `DailyStepsReadResult` nào và số bước nào?
4. Tỉ lệ đạt mục tiêu theo phần trăm, làm tròn **một chữ số thập phân**, là bao nhiêu? Có được suy ra chẩn đoán y khoa hoặc mức độ chuyên cần không?
5. Nếu user revoke quyền sau check, rồi API ném `SecurityException`, adapter trả gì?
6. Trong **ca độc lập khác**, aggregate trả `null`; UI phải nói gì? Nếu trả `0L` thì khác thế nào?

### Phần C — quyền foreground, background và history

Mỗi dòng là một **permission snapshot độc lập**:

| Ca | User opt-in | SDK ready | READ_STEPS | Feature BG | Permission BG | Feature history | Permission history |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | true | true | true | true | false | true | false |
| C2 | true | true | true | false | true | true | true |
| C3 | true | true | true | true | true | false | true |
| C4 | false | true | true | true | true | true | true |
| C5 | true | false | true | true | true | true | true |
| C6 | true | true | false | true | true | true | true |

Điền kết quả của `canReadForeground`, `canReadBackground`, `canReadOldHistory`. Sau đó giải thích: READ_STEPS có tự cấp quyền nền không? HISTORY có tự cấp quyền nền không? Worker đang queued trước khi user revoke có được đọc không? Periodic WorkManager có hứa chạy đúng đầu mỗi giờ không?

### Phần D — tạm dừng, logout và ngắt quyền

Đây là **một timeline độc lập**:

~~~text
T0  User account-A bật tính năng và grant READ_STEPS.
T1  Một phiên bản cũ lưu dailySteps=2450
    của account-A vào Room local cache.
T2  User chọn "Tạm dừng kết nối" trong app.
T3  User đăng xuất account-A; account-B đăng nhập.
T4  User chọn "Ngắt toàn bộ Health Connect".
T5  Một periodic Worker cũ cố chạy.
~~~

Trả lời:

1. Sau T2, có thể nói “quyền Health Connect đã bị thu hồi” không nếu chỉ đổi `featureEnabled=false`?
2. Sau T3, UI của B có được hiển thị Steps cache của A không?
3. T4 cần gọi API nào để thu hồi **toàn bộ permissions**? Cần hành động phụ nào?
4. T5 Worker có được đọc vì đã được enqueue từ trước không?
5. Xóa cache Room của app có xóa record của Watch/Phone trong Health Connect không?
6. Revoke có tự xóa dữ liệu server nếu app phiên bản cũ từng upload không?

### Phần E — trường hợp ghi buổi tập riêng, không ghép với Steps read-only

Giả sử một sản phẩm thể chất được phép có tính năng **ghi buổi tập do chính app tạo** và user đã cấp write permission.

~~~text
Workout ID nội bộ: workout-47
Version ban đầu:  1
Version sau sửa:  2
Health Connect ID: Health Connect cấp sau insert

Có thể retry do IPC không rõ kết quả ghi.
~~~

1. Muốn upsert idempotent, `clientRecordId` nào ổn định qua retry?
2. `clientRecordVersion` phải đổi thế nào sau user chỉnh sửa?
3. Vì sao không tạo ID ngẫu nhiên mới mỗi lần retry?
4. Vì sao cần lưu `getChangesToken` gắn với dữ liệu đã xử lý và theo dõi deletions?
5. Token hết hạn có cho phép đọc dữ liệu vượt quá quyền lịch sử đang được cấp không?
6. Có được xóa record do ứng dụng nguồn khác ghi chỉ vì user tắt app bạn không?

### Phần F — soát phạm vi trước khi phát hành

Bản release-like được phát hiện:

~~~text
Manifest:
  READ_STEPS
  READ_HEART_RATE
  READ_HEALTH_DATA_IN_BACKGROUND

UI:
  "Kết nối bước chân hôm nay."
  Không có màn nhịp tim/không có tính năng đọc nền.

Play Console:
  Chỉ khai Steps READ.

Privacy policy:
  Không nói về background reads.
~~~

Hãy liệt kê **ít nhất sáu sửa đổi/kiểm tra** trước khi gửi Google Play, gồm: tính hợp lệ use case, manifest, UI, khai báo Play, bảo vệ cache, kiểm thử, xóa dữ liệu.

Không xem việc permission dialog xuất hiện ở debug là bằng chứng app đã đủ điều kiện Google Play.


## 20. Lời giải và tự đối chiếu

### Đáp án A — quyền theo chức năng

| Ca | Quyết định | Phạm vi tối thiểu |
| --- | --- | --- |
| **A1** | Health Connect chỉ nếu use case sức khỏe hợp lệ | `READ_STEPS`, foreground, tổng ngày; không WRITE/BG/HISTORY |
| **A2** | **Từ chối mở rộng** | Không `READ_HEART_RATE` nếu chưa có tính năng thực |
| **A3** | **Không cần Health Connect** | Mục tiêu do user nhập, lưu local |
| **A4** | **Không chấp nhận như mô tả** | Upload raw data để phân tích học tập ngoài mục đích feature đã công bố |
| **A5** | Chỉ nếu feature ghi workout thực sự phù hợp | Permission `WRITE_EXERCISE` và record thật, không tự động READ_STEPS |
| **A6** | **Không cần Health Connect** | Timer theo vòng đời, reminder theo chính sách OS |

Không dòng nào tự đủ lý do xin lịch sử hoặc quyền đọc nền. Nếu product đề xuất quyền mở rộng, phải thiết kế feature, lý do, consent và data policy riêng.

### Đáp án B — tính từ dữ kiện độc lập

**B1.** Ngày 15/12/2026 ở `Asia/Ho_Chi_Minh` bắt đầu **2026-12-15 00:00 +07:00** = **2026-12-14T17:00:00Z**; kết thúc-exclusive **2026-12-16 00:00 +07:00** = **2026-12-15T17:00:00Z**.

**B2.** Cộng thô 1.600 + 1.800 = **3.400**. Hai nguồn ghi **cùng khoảng 09:00–10:00**, cộng thô có thể đếm trùng; không thay thế aggregate API.

**B3.** Fixture cho `COUNT_TOTAL=2.450L`, reader trả `DailyStepsReadResult.Success(day=2026-12-15, steps=2450)`. Không dùng 3.400 từ phép cộng raw.

**B4.** `2450 / 6000 × 100 = 40,8333...%`, làm tròn **40,8%**. Đây là tỉ lệ với mục tiêu user đặt, **không** suy ra bệnh lý, năng suất hoặc chuyên cần học tập.

**B5.** Nếu API ném `SecurityException` sau permission check, adapter xử lý thành `DailyStepsReadResult.PermissionRequired`; UI không duy trì nhãn “Đã cấp quyền” theo snapshot cũ.

**B6.** `null` → `NoData(day)` → “Chưa có dữ liệu bước chân”. `0L` hợp lệ → `Success(0)` → “0 bước được ghi nhận trong khoảng này”. Hai trạng thái **không đồng nghĩa**.

### Đáp án C — bảng kết quả ba điều kiện

| Ca | Foreground | Background | Old history | Giải thích |
| --- | --- | --- | --- | --- |
| C1 | **true** | **false** | **false** | Chỉ READ_STEPS |
| C2 | **true** | **false** | **true** | Feature BG không hỗ trợ, history đủ |
| C3 | **true** | **true** | **false** | Background đủ feature/permission; history unavailable |
| C4 | **false** | **false** | **false** | User tắt feature |
| C5 | **false** | **false** | **false** | SDK không ready |
| C6 | **false** | **false** | **false** | Thiếu READ_STEPS |

- `READ_STEPS` **không** tự cho phép đọc nền; cần feature và permission nền riêng.
- `READ_HEALTH_DATA_HISTORY` **không** tự cho quyền đọc background; hai quyền độc lập.
- Worker bắt đầu sau khi user revoke phải **recheck** opt-in và permissions, không gọi aggregate và không tự mở prompt/retry nóng.
- Periodic WorkManager có interval mong muốn nhưng hệ thống có thể hoãn vì constraints/Doze; **không hứa** chạy đúng đầu giờ.

### Đáp án D — revocation và data isolation

**D1.** Không. `featureEnabled=false` chỉ tạm dừng hành vi nội bộ; quyền hệ thống có thể vẫn còn.

**D2.** Không. Cache `account-A` không được hiển thị cho `account-B`. Phải xóa hoặc ẩn dữ liệu cũ, scope cache theo account và không phụ thuộc biến RAM cũ.

**D3.** `permissionController.revokeAllPermissions()` dành cho **ngắt toàn bộ Health Connect**, cùng với tắt feature, cancel jobs, xóa cache, xử lý failure và hướng dẫn quản lý quyền trong Settings.

**D4.** Không. Worker phải đọc lại opt-in/permissions tại T5; enqueue trước đó không phải permission vĩnh viễn.

**D5.** Không. Xóa cache của **ứng dụng** không có nghĩa xóa dữ liệu của các nguồn Health Connect. Không gọi `deleteRecords` mù cho records do app khác tạo.

**D6.** Không. Thu hồi quyền Health Connect **không tự xóa những bản sao trên server**; app cần xử lý data lifecycle/retention đúng disclosure đã công bố.

### Đáp án E — writer/sync độc lập

**E1.** Dùng `clientRecordId="workout-47"` ổn định qua mọi retry của cùng workout.

**E2.** Version đầu 1, sau user sửa tăng 2; `clientRecordVersion` phản ánh version nguồn, tránh bản cũ ghi đè bản mới.

**E3.** Nếu retry với ID mới, Health Connect có thể xem là record khác và tạo duplication.

**E4.** Token phải đi kèm changes đã apply bền vững; `DeletionChange` chỉ mang record ID, cần mapping ID/type để xóa đúng bản mirror. Không lưu token mới trước khi dữ liệu tương ứng commit.

**E5.** Không. Token hết hạn đòi re-read/dedupe **trong phạm vi quyền còn hiệu lực**, không tự đọc dữ liệu ngoài cửa sổ history.

**E6.** Không. Tắt app feature không phải quyền xóa records do nguồn khác ghi; chỉ quản lý records thuộc sở hữu và đúng quyền/hợp đồng xóa.

### Đáp án F — sửa release scope

1. **Xác nhận eligibility:** tính năng có lợi ích sức khỏe thật, phù hợp chính sách, không đơn thuần là gamification học tập.
2. **Xóa `READ_HEART_RATE`** khỏi manifest và code vì không có màn/feature tương ứng.
3. **Xóa `READ_HEALTH_DATA_IN_BACKGROUND`** khỏi manifest vì app chỉ đọc foreground.
4. Giữ `READ_STEPS` và chỉ gọi `HealthPermission.getReadPermission(StepsRecord::class)` tại màn đúng tính năng.
5. Kiểm tra **merged manifest của release artifact**, không chỉ `src/main`; flavor/library có thể đưa quyền dư.
6. Privacy policy/rationale và Play Console chỉ khai đúng Steps READ; không còn mô tả thiếu nhất quán.
7. UI có giải thích mục đích, kết nối hoặc bỏ qua, quản lý và ngắt quyền.
8. Công bố **không upload raw health records**, mô tả retention của cache nếu có.
9. Test deny/revoke, provider không có, no data vs zero, múi giờ, background guard.
10. Test account switch, xóa cache, `revokeAllPermissions()`, không chạm record của nguồn khác.
11. Hoàn thành **Health apps declaration**, **Data safety**, privacy policy link và Health Connect data type justification.
12. Nếu không chứng minh được use case đủ điều kiện, **bỏ tích hợp Health Connect**, giữ tính năng mục tiêu vận động nhập thủ công.

**Không coi compile pass, permission dialog xuất hiện hoặc unit test xanh là bằng chứng đã đáp ứng chính sách.**


## 21. Chẩn đoán lỗi và checklist nghiệm thu

### 21.1. Khi tích hợp không hoạt động, xác định đúng lớp lỗi

| Triệu chứng | Có thể do đâu? | Cách xử lý đúng |
| --- | --- | --- |
| `SDK_UNAVAILABLE` | OS/provider không hỗ trợ | Fallback, không gọi `getOrCreate` |
| `SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED` | Thiếu hoặc cũ Health Connect APK/provider | Hướng dẫn cài/cập nhật theo OS hỗ trợ |
| Android 8 app chạy nhưng HC không có | SDK library hoạt động với minSdk thấp hơn provider | Feature gate theo OS/provider, không crash |
| Quyền READ_STEPS đã khai nhưng màn yêu cầu vẫn lỗi | Manifest không tự cấp runtime permission | Kiểm tra `getGrantedPermissions` và xin quyền trên UI |
| User đã cấp hôm qua nhưng hôm nay không đọc | Quyền bị thu hồi, bị đổi profile, app reinstall | Recheck mỗi lượt và xử lý SecurityException |
| Đã grant READ_STEPS nhưng Worker đọc nền thất bại | Thiếu BG feature hoặc permission | Không đọc nền, cần scope riêng nếu use case hợp lệ |
| Query 1 năm lịch sử bị chặn | Default read window 30 ngày/feature giới hạn | Thu hẹp range; history riêng nếu đủ lý do |
| “0 bước” dù không có record | Dùng `?: 0` để thay `null` | Tách NoData và Success(0) |
| Bước bị cộng quá lớn | Nhiều nguồn chồng thời gian | Dùng `aggregate(StepsRecord.COUNT_TOTAL)` |
| Ngày bị lệch khi du lịch/DST | Lùi `Instant.now()` 24h thay vì ngày lịch | `LocalDate` + `ZoneId` + start-of-day |
| Compose mở permission liên tục | Xin quyền ở thân Composable hoặc effect lặp | Chỉ launcher khi user tap, respect denial |
| Màn hiển thị dữ liệu tài khoản trước | Cache không có account scope hoặc logout không clear | Remove/hide cache và cancel collectors |
| Worker vẫn đọc sau user opt-out | Chỉ kiểm tra permission khi enqueue | Recheck opt-in + permissions trong doWork |
| App “Ngắt kết nối” nhưng HC vẫn cấp quyền | Chỉ xóa Boolean DataStore | Dùng `revokeAllPermissions` cho unlink toàn bộ, quản lý lỗi |
| Sau revoke vẫn còn dữ liệu đã cache | Health Connect không xóa bản sao local | Áp retention/deletion của app |
| Changelog báo deletion mà local không biết type | `DeletionChange` chỉ mang ID | Lưu record ID → type hoặc tách tokens |
| Changelog token expired | Không dùng token trong khoảng thời gian dài | Re-read/dedupe trong quyền, tạo token mới |
| Mọi bản release đều bị từ chối Health Connect | Play Console data type declaration chưa được xác nhận/không đủ use case | Kiểm tra eligibility/Health apps declaration/permission |
| App cần dữ liệu y tế để suy bệnh | Mục đích vượt phạm vi ví dụ; cần quy định chuyên sâu | Không dùng demo Steps làm diagnosis |
| Test FakeClient đỗ dù app không check quyền | Fake không enforce permissions tự động | Test permission guard + injected exception |
| Health Connect data ở nhiều nguồn nhưng app chỉ thấy một | Nguồn chưa ghi/cấp quyền hoặc filter source | Kiểm tra data origin/filters và permission với Toolbox |
| Màn đặt mục tiêu 6.000 bước không hoạt động khi không có HC | Feature bị gắn phụ thuộc sai | Cung cấp manual goal mode độc lập |

### 21.2. Checklist về product scope

- [ ] Đã chứng minh feature **đủ điều kiện Health Connect** theo policy; nếu không, chọn phương án không dùng.
- [ ] Có danh sách **mục đích dùng dữ liệu** được người dùng nhìn thấy.
- [ ] Mỗi permission ánh xạ đúng một user-facing feature; không dự trữ quyền cho tương lai.
- [ ] Đã phân biệt READ, WRITE, BACKGROUND, HISTORY và medical data.
- [ ] Nút “Kết nối” là hành động **chủ động**, có từ chối/hủy/tiếp tục thủ công.
- [ ] Không đưa dữ liệu sức khỏe vào thang điểm học tập, quảng cáo hoặc đánh giá chuyên cần.
- [ ] Có chính sách account switching, cache retention, data deletion, backend sharing riêng.
- [ ] Không hiển thị số liệu sức khỏe trên widget/notification khi chưa có thiết kế privacy phù hợp.

### 21.3. Checklist về mã nguồn và quyền

- [ ] Manifest bản mẫu chỉ có **`android.permission.health.READ_STEPS`** trong phạm vi HC.
- [ ] Không xin `WRITE_STEPS` hoặc các quyền nhịp tim/sleep/medical records không dùng.
- [ ] Có `queries` và `PermissionsRationaleActivity`/alias cần thiết theo Android version.
- [ ] Kiểm tra `SDK_AVAILABLE` trước khi tạo HealthConnectClient.
- [ ] `getGrantedPermissions` được dùng trước khi read; xử lý revoke lúc đang read.
- [ ] Có trạng thái ProviderUnavailable / PermissionRequired / NoData / Success(0) / Error.
- [ ] Aggregate Steps bằng `COUNT_TOTAL` và ngày theo `ZoneId`; không sum raw overlap.
- [ ] Không upload, log hoặc lưu raw health data không cần thiết.
- [ ] WorkManager background read **không được thêm** khi chưa có chức năng và quyền riêng.
- [ ] Nếu tính năng ngắt kết nối toàn bộ, có `revokeAllPermissions`, cancel jobs và xóa cache.

### 21.4. Checklist về kiểm thử và phát hành

- [ ] Test provider absent/update required và hệ điều hành không hỗ trợ.
- [ ] Test grant, deny, revoke, partial grant và permission race.
- [ ] Test data nguồn trống, zero, nhiều nguồn chồng lấn, DST/timezone.
- [ ] Test opt-out trước khi WorkManager được chạy, không đọc nền sai phép.
- [ ] Test account logout/switch và xóa dữ liệu cache, UI không lộ dữ liệu cũ.
- [ ] Test bằng FakeHealthConnectClient và Health Connect Toolbox với **dữ liệu giả**.
- [ ] Test trên Android 13 APK/Android 14+ system module khi sản phẩm hỗ trợ.
- [ ] Review merged manifest và runtime permission sets của release artifact.
- [ ] Health apps declaration, Data safety, privacy policy và permission rationale **khớp nhau**.
- [ ] Trước khi phát hành thêm loại dữ liệu, cập nhật Play declarations và kiểm thử lại.

### 21.5. Một log hợp lý trong môi trường thử nghiệm

~~~text
feature:          daily-steps-optional
event:            health_connect_read_attempt
sdk_status:       available
read_permission:  granted
time_range:       local_calendar_day
result:           aggregate_response_received
ui_state:         ready
health_payload:   NOT_LOGGED
account_identity: NOT_LOGGED
~~~

Log chỉ đủ để debug **trạng thái kỹ thuật**. Tránh log `stepsTotal`, record IDs, account IDs, ngày gắn định danh, source packages hoặc raw API responses vào hệ thống telemetry nếu không có mục đích/phê duyệt riêng. Kể cả metadata dùng để phân tích lỗi cũng phải tuân theo thời hạn retention và chính sách riêng tư.

## 22. Tổng kết và nguồn đọc thêm

### 22.1. Sơ đồ quyết định cuối cùng

~~~mermaid
flowchart TD
    A["Ứng dụng muốn dùng Health Connect"] --> B{"Có tính năng sức khỏe đủ điều kiện và lợi ích rõ?"}
    B -->|"Không"| C["Không xin Health Connect permission"]
    B -->|"Có"| D["Ma trận feature -> data type -> READ/WRITE"]
    D --> E["Chỉ xin quyền cần thiết khi user opt-in"]
    E --> F{"Provider + feature + quyền đã sẵn sàng?"}
    F -->|"Không"| G["No-data/permission fallback"]
    F -->|"Có"| H["Chỉ đọc/gửi đúng loại và khoảng được phép"]
    H --> I{"Cần background/history thật?"}
    I -->|"Không"| J["Foreground aggregate + UI state"]
    I -->|"Có, đủ điều kiện"| K["Xin feature-specific extra permission"]
    K --> L["Worker recheck opt-in & permissions"]
    J --> M["Tránh raw cache/upload mặc định"]
    L --> M
    M --> N["Quản lý revoke, retention, logout, deletion"]
    N --> O["Test + Play Console policy gate"]
~~~

### 22.2. Mười nguyên tắc cần nhớ

1. **Tích hợp Health Connect bắt đầu từ tính năng được phép**, không từ việc SDK hỗ trợ bao nhiêu loại dữ liệu. App học tập bình thường **không tự nhiên đủ điều kiện**.
2. **Quyền được người dùng quản lý theo loại dữ liệu và READ/WRITE.** Bản mẫu tổng bước chỉ cần `READ_STEPS`, không tự xin nhịp tim, giấc ngủ, ghi record hay medical records.
3. **Provider availability khác permission availability.** Android 14+ có system module; Android 9–13 thường cần APK; một số thiết bị/profile không hỗ trợ.
4. **Kiểm tra quyền mỗi lần truy cập**, xử lý trường hợp revoke giữa check/read và không xin quyền trong Worker.
5. **Dùng `aggregate(StepsRecord.COUNT_TOTAL)`** cho tổng bước, tránh đếm trùng raw records từ nhiều nguồn.
6. **NoData khác Success(0).** Không suy diễn “không vận động” khi chưa được cấp quyền hoặc không có bản ghi.
7. **Background/history là quyền bổ sung và feature riêng.** WorkManager không tạo quyền; trong bản mẫu không cần background worker.
8. **Phân biệt dữ liệu trong RAM, cache Room và Health Connect.** Thu hồi quyền không tự xóa các bản sao đã lưu; cần xử lý retention và xóa theo policy.
9. **Tính năng có thể hoạt động ở chế độ thủ công.** Người dùng từ chối không được bị ép cấp quyền mới dùng được app học tập.
10. **Google Play declaration, privacy policy và manifest phải nhất quán.** Một dialog cấp quyền xuất hiện trong debug không bảo đảm được phép phát hành.

### 22.3. Tài liệu chính thức

1. [Android Developers — Health Connect overview](https://developer.android.com/health-and-fitness/health-connect) — mục tiêu và luồng tích hợp trên thiết bị.
2. [Android Developers — Check Health Connect availability](https://developer.android.com/health-and-fitness/health-connect/availability) — provider Android 14+, APK Android 9–13 và giới hạn thiết bị.
3. [Android Developers — Get started with Health Connect](https://developer.android.com/health-and-fitness/health-connect/get-started) — SDK, manifest, permission rationale, client và request launcher.
4. [Android Developers — Health and fitness data types](https://developer.android.com/health-and-fitness/health-connect/data-types) — mapping data types, READ/WRITE và các quyền bổ sung.
5. [Android Developers — Steps data type](https://developer.android.com/health-and-fitness/health-connect/features/steps) — `StepsRecord` và `COUNT_TOTAL`.
6. [Android Developers — Read raw data](https://developer.android.com/health-and-fitness/health-connect/read-data) — phạm vi 30 ngày, phân trang và quyền background/history.
7. [Android Developers — Aggregate data](https://developer.android.com/health-and-fitness/health-connect/aggregate-data) — tổng hợp và ràng buộc thời gian/dữ liệu nhiều nguồn.
8. [Android Developers — Feature availability](https://developer.android.com/health-and-fitness/health-connect/features/availability) — feature flags và thiết bị không hỗ trợ.
9. [Android Developers — Permissions and data access UI](https://developer.android.com/health-and-fitness/health-connect/ui/permissions) — tùy chọn kết nối, quản lý quyền và xử lý từ chối.
10. [Android Developers — Write data](https://developer.android.com/health-and-fitness/health-connect/write-data) — `Metadata`, `clientRecordId/clientRecordVersion` và upsert.
11. [Android Developers — Synchronize data](https://developer.android.com/health-and-fitness/health-connect/sync-data) — changes token, upsert/deletion, expiry và đồng bộ data.
12. [Android Developers — Health Connect Testing library](https://developer.android.com/health-and-fitness/health-connect/test/unit-tests) — `FakeHealthConnectClient`, `FakePermissionController` và edge cases.
13. [Android Developers — Health Connect Toolbox](https://developer.android.com/health-and-fitness/health-connect/test/health-connect-toolbox) — dữ liệu giả cho thiết bị thử.
14. [Android Developers — Test top use cases](https://developer.android.com/health-and-fitness/health-connect/test/test-cases) — grant/revoke/unlink and core integration flows.
15. [Android Developers — Publish a health app on Google Play](https://developer.android.com/health-and-fitness/health-connect/publish) — data type declarations, Data safety, health apps form.
16. [Google Play — Permissions and APIs that access sensitive information](https://support.google.com/googleplay/android-developer/answer/18977446) — Health Connect approved uses và dữ liệu nhạy cảm.
17. [Google Play — Health content and services](https://support.google.com/googleplay/android-developer/answer/16679511) — Health apps declaration, privacy policy và disclosure.
18. [Android API — PermissionController](https://developer.android.com/reference/kotlin/androidx/health/connect/client/PermissionController) — `getGrantedPermissions` và `revokeAllPermissions`.
19. [Android Developers — WorkManager persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent) — ràng buộc tác vụ nền, không thay permission.
20. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — phân biệt Room source of truth của app và external data source.

### 22.4. Ghi chú triển khai

Các ví dụ Android/Kotlin trong bài là **mảnh minh họa độc lập** để học cách quyết định scope và gọi API; chúng chưa ghép thành ứng dụng build-ready. Khi triển khai thực tế, cần version tương thích của `connect-client`, `connect-testing`, AGP, compileSdk, dependency injection, Activity/manifest thực, permissions on-device, UX fallback, privacy policy và Play declarations được xác minh trên release artifact. Những bản ghi số bước/danh tính/nguồn trong bài hoàn toàn **giả lập**; không dùng dữ liệu sức khỏe cá nhân thật trong kiểm thử.

Bài thuộc **STEP 4**: chỉ cập nhật đúng Markdown và field `status` của YAML sau khi readback; **chưa chạy Gradle, instrumentation tests hay vòng Content QA chuyên môn STEP 6**.
