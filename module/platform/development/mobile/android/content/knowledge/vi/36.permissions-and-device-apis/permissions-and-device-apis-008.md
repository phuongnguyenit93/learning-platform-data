# Hiển thị vị trí trên bản đồ và giới hạn khóa dịch vụ theo ứng dụng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **vị trí được lưu trong một ghi chú** với **vị trí hiện tại của thiết bị**; biết trường hợp chỉ hiển thị bản đồ **không phải xin quyền vị trí Android**.
2. Cấu hình **Maps SDK for Android** trong dự án Kotlin/Jetpack Compose bằng thư viện **Maps Compose** và một API key hợp lệ của Google Maps Platform.
3. Hiểu sự khác biệt giữa **application restrictions** (Android app ID/package name + SHA-1 của chứng chỉ ký) và **API restrictions** (chỉ những SDK/API cần sử dụng).
4. Cấp và kiểm thử khóa cho bản **debug, release, Google Play App Signing** mà không vô tình để khóa ở trạng thái unrestricted hoặc làm bản phát hành không tải được bản đồ.
5. Hiển thị điểm ghim từ dữ liệu ghi chú N01, điều khiển camera, xử lý trạng thái loading/lỗi và chọn một tọa độ bằng thao tác chạm bản đồ.
6. Chỉ hỏi `ACCESS_COARSE_LOCATION` hoặc `ACCESS_FINE_LOCATION` **khi người dùng thực sự chọn “Dùng vị trí của tôi”**; tôn trọng quyền approximate/precise, từ chối và thu hồi trong Settings.
7. Lấy một fix vị trí bằng `FusedLocationProviderClient`, xử lý null/timeout/thiết bị tắt location, hủy coroutine và **không tự động theo dõi vị trí liên tục**.
8. Giải thích vì sao API key trong APK **không phải secret không thể trích xuất**, và vì sao các Maps **web service** cần đường bảo vệ riêng, thường ở backend.
9. Giữ thông tin vị trí riêng tư không xuất hiện trong log, notification, WorkManager `Data`, export hoặc phần chia sẻ ghi chú ngoài ý định.
10. Viết ma trận kiểm thử bản đồ, quyền Android, khóa debug/release, sai dấu vân tay SHA-1, tài khoản A/B, sử dụng offline và quota/billing.

## 1. Bài toán: ghi chú sổ tay có địa điểm N01

Trong khóa **ANDROID_APPLICATION_DEVELOPMENT**, ta xây một ứng dụng sổ tay Android bằng Kotlin, Jetpack Compose, ViewModel và StateFlow; Room lưu ghi chú khi offline, WorkManager xử lý đồng bộ nền, backend chịu trách nhiệm xác thực, phân quyền và ghi nhận dữ liệu.

Giả sử tài khoản **A** có ghi chú **N01**:

| Trường | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| `noteId` | `N01` | Định danh ghi chú |
| `title` | “Họp dự án” | Nội dung riêng tư của A |
| `latitude` | `10.7769` | Vĩ độ điểm hẹn đã chọn |
| `longitude` | `106.7009` | Kinh độ điểm hẹn đã chọn |
| `placeLabel` | “Điểm hẹn” | Nhãn hiển thị do người dùng đặt |
| `ownerAccountId` | `A` | Khóa phạm vi tài khoản |
| `locationSource` | `USER_SELECTED` | Điểm được chạm chọn trên bản đồ |
| `syncState` | `PENDING` | Ghi chú chưa được backend ACK |

Các tọa độ trong ví dụ chỉ là **dữ liệu học tập**, không phải vị trí hiện tại của người dùng đang đọc. Người dùng A muốn:

- Mở N01 và **thấy điểm hẹn trên bản đồ**.
- Chạm một điểm khác trên bản đồ để chọn địa điểm mới, sau đó chủ động bấm **Lưu**.
- Có thể bấm **Dùng vị trí của tôi** để đặt ghim gần nơi thiết bị đang ở, nếu tự nguyện cho quyền.
- Khi mất mạng, vẫn đọc được tọa độ đã lưu trong Room, nhưng không được hứa Google Maps tiles luôn hoạt động offline.
- Không làm lộ tọa độ thật của A khi tài khoản B đăng nhập hoặc khi N01 được chia sẻ không bao gồm vị trí.
- Chỉ dùng Maps SDK với một **API key đã giới hạn đúng ứng dụng và đúng API**, tránh bị lạm dụng để phát sinh chi phí.

### Hai bài toán khác nhau

**Bài toán giao diện:** dùng dữ liệu tọa độ có sẵn để vẽ ghim trên Google Map.

**Bài toán truy cập vị trí thiết bị:** hỏi hệ điều hành nơi điện thoại đang ở và dùng kết quả như một gợi ý. Bài toán thứ hai mới cần quyền Android location.

**Bài toán khóa dịch vụ:** Google Maps Platform gắn các lời gọi Maps SDK với project/billing thông qua API key. **Key restriction không thay thế quyền Android, đăng nhập tài khoản hay phân quyền của backend N01.**

## 2. Sơ đồ các biên tin cậy

```mermaid
flowchart TD
    U["Người dùng mở N01"] --> VM["NoteMapViewModel / StateFlow"]
    VM --> ROOM["Room: tọa độ N01 của account A"]
    ROOM --> MAP["GoogleMap Compose + Marker"]
    MAP --> SDK["Maps SDK for Android"]
    SDK --> GP["Google Maps Platform / bản đồ"]
    U --> BUTTON["Bấm 'Dùng vị trí của tôi'"]
    BUTTON --> PERM["Android runtime permission"]
    PERM --> FLP["FusedLocationProviderClient"]
    FLP --> VM
    U --> SAVE["Bấm Lưu vị trí"]
    VM --> SAVE
    SAVE --> REPO["Repository ghi Room + outbox"]
    REPO --> BACKEND["Backend: authz, account + note"]
    KEY["API key Android: package + SHA-1 + Maps SDK"] --> SDK
```

Các ranh giới:

- **Android permission** kiểm ứng dụng có thể truy cập vị trí thiết bị hay không.
- **Google Maps API key** xác định project sử dụng/billing và giới hạn những app/API được chấp nhận.
- **Backend session** quyết định account A/B có quyền đọc/sửa N01.
- **Room account scope** ngăn nội dung A tự động hiển thị khi chuyển sang B.
- **Consent/UI** quyết định có dùng vị trí thiết bị để sửa ghi chú hay không.

Một app có khóa Maps đúng và `ACCESS_FINE_LOCATION` vẫn không được tự mở ghi chú của tài khoản khác. Đây là ba kiểu quyền **độc lập**.

## 3. Khi nào không cần xin quyền vị trí?

Các chức năng sau **không cần** `ACCESS_COARSE_LOCATION` hoặc `ACCESS_FINE_LOCATION` chỉ để vẽ bản đồ:

| Nhu cầu | Quyền vị trí thiết bị? | Giải thích |
| --- | --- | --- |
| Hiển thị bản đồ với camera ở một tọa độ cố định | **Không** | Sử dụng tọa độ do ứng dụng định trước |
| Hiển thị ghim N01 lưu trong Room | **Không** | Đây là dữ liệu đã có |
| Cho người dùng chạm bản đồ để chọn một địa điểm | **Không** | Tọa độ đến từ tương tác chọn điểm |
| Zoom, pan, chuyển kiểu bản đồ | **Không** | Thao tác giao diện |
| Hiển thị danh sách địa điểm được backend trả theo quyền | **Không** chỉ để vẽ | Server data không phải API định vị thiết bị |
| Bật “Dùng vị trí của tôi” | **Có** | Truy cập vị trí thiết bị |
| Bật My Location blue dot/layer | **Có** | Maps SDK truy cập vị trí thiết bị |
| Theo dõi vị trí liên tục/ngoài nền | **Có**, thêm chính sách phức tạp | Không thuộc nhu cầu bài tập |

Một ứng dụng có thể yêu cầu quyền vị trí ngay lúc khởi động để “tối ưu trải nghiệm”, nhưng điều này **không cần thiết** cho tính năng hiển thị ghim N01 và làm tăng rủi ro riêng tư.

### Quy tắc UX

Ban đầu hãy hiển thị map và marker N01 từ Room, không mở hộp thoại xin quyền. Chỉ khi người dùng chủ động bấm nút **Dùng vị trí của tôi**, giải thích mục đích, xin quyền cần thiết và xử lý lựa chọn.

## 4. Lựa chọn công nghệ: Maps Compose và Fused Location

| Thành phần | Công dụng | Có tự xin quyền location? |
| --- | --- | --- |
| `com.google.maps.android:maps-compose` | Render GoogleMap trong composable | **Không** nếu chỉ render bản đồ |
| `com.google.android.gms:play-services-maps` | Google Maps SDK Android nền tảng | Không chỉ vì xem bản đồ |
| `com.google.android.gms:play-services-location` | Fused Location Provider | Cần permission cho yêu cầu location |
| `androidx.activity:activity-compose` | Runtime permission launcher Compose | Không tự xin, cần `launch()` |
| `androidx.lifecycle:lifecycle-runtime-compose` | Collect StateFlow an toàn theo lifecycle | Không |
| `androidx.room` | Lưu tọa độ đã được người dùng chọn | Không |
| `androidx.work` | Đồng bộ note/outbox đã lưu | Không nên truy cập location tự động nếu không có mục đích |

**Maps Compose là wrapper UI**, không thay cơ chế Maps SDK và không thay permission của FusedLocationProviderClient.

### Tính năng Google Maps Platform phụ thuộc dịch vụ

- Có thể phải bật **Maps SDK for Android** trong một Google Cloud project có billing phù hợp.
- Google Maps không phải một tập map tiles có thể tái phân phối, lưu vĩnh viễn hoặc sửa tùy ý; cần tuân thủ điều khoản dịch vụ và attribution.
- Các SDK/API khác như Places, Routes, Geocoding hoặc Maps Static có **giới hạn và mô hình khóa riêng**. Không tự thêm tất cả API vào key chỉ để gọi một bản đồ.

## 5. Cấu hình project và dependency theo phiên bản đã kiểm chứng

Ví dụ Gradle Kotlin DSL:

```kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    // Được khai báo phiên bản ở root/pluginManagement dự án.
    id("com.google.android.libraries.mapsplatform.secrets-gradle-plugin")
}

dependencies {
    implementation("com.google.maps.android:maps-compose:<maps-compose-version>")
    implementation(
        "com.google.android.gms:play-services-location:" +
            "<location-version>"
    )
    implementation(
        "org.jetbrains.kotlinx:kotlinx-coroutines-play-services:" +
            "<coroutines-play-services-version>"
    )

    // AndroidX Activity/Compose, Lifecycle, Room, WorkManager
    // dùng version catalog đã được dự án kiểm thử.
}
```

**Chú ý:** các chuỗi `<...-version>` là placeholder để thay bằng phiên bản thích hợp; không copy nguyên vào Gradle rồi nghĩ build sẽ chạy. Phiên bản Compose/Google Play services/Kotlin cần tương thích với compileSdk, minSdk và các dependency khác.

Ở root project, **Secrets Gradle Plugin for Android** có thể được khai báo như:

```kotlin
plugins {
    id(
        "com.google.android.libraries.mapsplatform.secrets-gradle-plugin"
    ) version "<secrets-plugin-version>" apply false
}
```

Phần này là **mẫu cấu trúc**; nếu dự án dùng version catalog, không khai báo plugin trùng ở hai nơi.

### Dự án không dùng Google Play services?

Google Maps SDK/Play services có yêu cầu môi trường riêng. Cần test thiết bị mục tiêu, đặc biệt máy/emulator không có Google Play services tương thích. Khi không đủ điều kiện, thiết kế fallback hiển thị **tọa độ dạng văn bản** hoặc một giải pháp bản đồ khác được cấp phép, không crash hoặc mất dữ liệu ghi chú.

## 6. API key của Google Maps Platform không giống server secret

Một **Google Maps API key** xác định project và quản lý quyền sử dụng API/billing; nó không phải token đăng nhập của người dùng A và **không phải mật khẩu backend**.

### Những đặc điểm cần hiểu

- Với Maps SDK for Android, key cuối cùng được cung cấp trong app/config gửi tới SDK; một bên có khả năng phân tích APK/runtime có thể **trích xuất** nó.
- Dùng `secrets.properties` và không commit lên Git giúp tránh **lộ khóa vô tình trong source code**, nhưng **không biến khóa thành bí mật không thể lấy từ APK**.
- Bảo vệ thực tế của key Android dựa chủ yếu vào **application restrictions** và **API restrictions**, quota, monitoring, billing alerts và rotation khi có sự cố.
- Key restriction **không cấp quyền đọc N01**; quyền ghi chú phải được backend kiểm theo account.
- Không dùng khóa Android (cho Maps SDK) thay cho **khóa server** gọi Maps web services bằng HTTP khi mô hình hạn chế khác nhau.

### Hai lớp hạn chế cần áp dụng

| Lớp | Đặt trong Google Cloud Console | Cho phép gì? |
| --- | --- | --- |
| **Application restrictions** | **Android apps** → application ID/package + **SHA-1** của chứng chỉ ký | Key chỉ chấp nhận lời gọi từ các định danh ứng dụng được phép theo cơ chế của SDK/API |
| **API restrictions** | **Restrict key** → chỉ **Maps SDK for Android** | Key không được dùng tùy tiện với API/SDK khác |
| Quota/budget/alerts | Google Maps Platform/GCP billing & monitoring | Phát hiện hoặc giới hạn lạm dụng/chi phí, không thay auth |
| Backend authorization | API sổ tay do nhóm vận hành | Bảo vệ note/attachment của user A/B, không phải một setting Maps key |

**Cần cả application restriction và API restriction.** Chỉ cấu hình một phía không đạt chính sách sử dụng tối thiểu mong muốn.

## 7. Cấp key riêng theo môi trường và dạng chữ ký

Khuyến nghị dùng các khóa riêng nếu nhu cầu phát triển và vận hành khác nhau:

| Môi trường | Ví dụ application ID | Certificate SHA-1 được dùng | Key phù hợp |
| --- | --- | --- | --- |
| Debug trên máy developer | `com.example.notebook.debug` | SHA-1 của debug signing certificate tương ứng | `MAPS_KEY_DEBUG` |
| CI/instrumentation build | Package/application ID thực của build test | SHA-1 test/debug/release tùy pipeline | Key riêng hoặc entry riêng được quản lý |
| Release ký ngoài Play | `com.example.notebook` | SHA-1 của certificate ký APK phân phối | `MAPS_KEY_RELEASE` |
| Phát hành qua Google Play App Signing | `com.example.notebook` | **SHA-1 app signing certificate** của bản được phân phối tới thiết bị | Key release cho Play |

Những tên/ID trên chỉ là ví dụ, **không phải package của dự án**.

### Phân biệt upload key và app signing key

Với **Google Play App Signing**, key mà nhóm dùng để upload artifact có thể khác **app signing certificate** mà Google Play dùng để ký APK phân phối.

Nếu chỉ allowlist SHA-1 của upload certificate, bản build cài từ Play có thể hiện bản đồ trắng hoặc lỗi `Authorization failure` dù bản local hoạt động.

**Quy trình đúng:**

1. Xác định `applicationId` thực tế của variant phát hành.
2. Trong **Play Console → App integrity** hoặc màn quản lý app signing tương ứng, lấy SHA-1 **App signing key certificate**.
3. Đăng ký đúng cặp `(applicationId, SHA-1)` vào restriction Android apps của key release.
4. Test bản cài từ track thử nghiệm của Play.
5. Khi thay đổi chứng chỉ ký/rotation, cập nhật key restrictions và xác minh toàn bộ variants.

**Không nhầm SHA-1 ở đây với SHA-256 Digital Asset Links** của các tính năng xác minh app/domain. Google Maps Android API key restrictions dùng **SHA-1 certificate fingerprint** theo hướng dẫn Maps Platform; những tích hợp khác có thể dùng fingerprint khác.

## 8. Thiết lập hạn chế trong Google Cloud Console

Các bước khái quát theo tài liệu Google Maps Platform:

1. Tạo/chọn Google Cloud project và bật **billing** theo điều kiện sản phẩm.
2. Bật **Maps SDK for Android** trong API Library.
3. Mở **Google Maps Platform → Keys & Credentials**, tạo API key hoặc chọn key đã có.
4. Chọn **Application restrictions → Android apps**.
5. Thêm **application ID/package name** chính xác và **SHA-1 certificate fingerprint** cho biến thể được phép.
6. Chọn **API restrictions → Restrict key**; chọn **Maps SDK for Android**. Chỉ thêm SDK/API khác khi có nhu cầu có căn cứ và cơ chế restriction tương thích.
7. Lưu, kiểm tình trạng restriction và chờ cấu hình có hiệu lực nếu có độ trễ.
8. Thiết lập quota, budget alert, monitoring và quy trình thu hồi/rotate key.
9. Test bằng bản build và chữ ký **thực sự phân phối** cho người dùng.

### Không nhầm bước enable với restrict

**Enable Maps SDK for Android** có nghĩa project được phép sử dụng SDK theo cấu hình và billing. **API restriction** chỉ nói key được phép gọi SDK/API nào. Một API được liệt kê ở restriction nhưng chưa enable hoặc billing sai vẫn có thể không hoạt động.

### Có được một key cho Maps và Places?

Google Maps Platform có thể cho phép dùng chung key giữa các native SDK tương thích. Tuy vậy với nguyên tắc tối thiểu, nên tách khi team, quota, mục đích, môi trường hoặc quản lý rotation khác nhau. **Không thêm Places/Routes/Geocoding chỉ vì tên đều liên quan bản đồ.**

## 9. Giữ khóa khỏi Git bằng Secrets Gradle Plugin

Tại thư mục project local (ví dụ minh họa, **không phải file cần tạo trong nhiệm vụ này**):

```properties
# secrets.properties — không commit
MAPS_API_KEY=REPLACE_WITH_RESTRICTED_ANDROID_MAPS_KEY
```

Trong `.gitignore`:

```gitignore
secrets.properties
```

Một file mặc định có **placeholder không hoạt động** có thể dùng cho cấu hình ví dụ:

```properties
# local.defaults.properties — có thể commit vì KHÔNG có key thật
MAPS_API_KEY=DEFAULT_API_KEY
```

Ví dụ cấu hình plugin ở `app/build.gradle.kts`:

```kotlin
secrets {
    propertiesFileName = "secrets.properties"
    defaultPropertiesFileName = "local.defaults.properties"
}
```

Manifest:

```xml
<application
    android:label="@string/app_name">
    <meta-data
        android:name="com.google.android.geo.API_KEY"
        android:value="${MAPS_API_KEY}" />
</application>
```

```text
${MAPS_API_KEY} = manifest placeholder do Gradle plugin cung cấp.
Nó KHÔNG phải chuỗi key thật và không được để nguyên ở artifact release.
```

**Giải thích quan trọng:**

- File `secrets.properties` không đưa lên Git; key cuối cùng vẫn đi vào bản build/manifest theo cơ chế SDK.
- Không ghi key vào `AndroidManifest.xml`, test logs hoặc CI output.
- `DEFAULT_API_KEY` chỉ dành cho trường hợp minh họa/không cấu hình; bản phát hành thật phải kiểm có key hợp lệ.
- Cần kiểm **merged manifest của variant** để tránh plugin khác/manifest flavor ghi đè key.
- `com.google.android.geo.API_KEY` là tên metadata được Google khuyến nghị. Không đồng thời thêm metadata key cũ `com.google.android.maps.v2.API_KEY` để tránh xung đột.
- Khi CI cần build, đưa key qua secret store của CI và plugin/config phù hợp; đừng in nguyên biến trong logs.
- Không tạo nhầm `BuildConfig.MAPS_API_KEY` để log/hardcode và gọi nó là “secret bảo vệ tuyệt đối”.

## 10. Bản đồ N01: một model trung gian không cần quyền location

Tách model dùng để render vị trí trong note khỏi vị trí runtime của thiết bị:

```kotlin
data class SavedNotePin(
    val noteId: String,
    val ownerAccountId: String,
    val latitude: Double,
    val longitude: Double,
    val label: String
)

fun validCoordinates(
    latitude: Double,
    longitude: Double
): Boolean =
    latitude.isFinite() &&
        longitude.isFinite() &&
        latitude in -90.0..90.0 &&
        longitude in -180.0..180.0
```

**Không sử dụng `android.location.Location` làm entity business ở mọi tầng**. App cần phân biệt:

- Tọa độ do người dùng chạm chọn (`USER_SELECTED`).
- Tọa độ lấy qua Fused Location (`DEVICE_CURRENT`), có độ chính xác và thời điểm đo.
- Tọa độ chỉ do backend trả (`SHARED_FROM_SERVER`).
- Tọa độ note chưa có (`null`).

Hai điểm có cùng vĩ độ/kinh độ vẫn có nguồn và quyền truy cập khác nhau. Một tọa độ “current location” không được tự ghi vào Room/N01 khi người dùng chỉ xin xem.

### Vì sao cần kiểm `isFinite()`?

NaN/Infinity hoặc tọa độ vượt khoảng có thể làm SDK/marker/camera thất bại. Khi parse dữ liệu từ Room, server hoặc deep link, kiểm trước khi dựng `LatLng`, thay vì để Composable crash.

## 11. GoogleMap trong Jetpack Compose với Marker đã lưu

Ví dụ UI hiển thị điểm N01 trong Room, **chưa dùng một quyền vị trí nào**:

```kotlin
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.compose.ui.Modifier
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.Marker
import com.google.maps.android.compose.rememberCameraPositionState
import com.google.maps.android.compose.rememberUpdatedMarkerState

@Composable
fun SavedNoteMap(
    pin: SavedNotePin,
    modifier: Modifier = Modifier
) {
    if (!validCoordinates(pin.latitude, pin.longitude)) {
        Text("Vị trí ghi chú không hợp lệ.")
        return
    }

    val point = LatLng(pin.latitude, pin.longitude)

    // Chuyển note/account: reset camera về điểm của note mới.
    key(pin.ownerAccountId, pin.noteId) {
        val camera = rememberCameraPositionState {
            position = CameraPosition.fromLatLngZoom(point, 14f)
        }
        val marker = rememberUpdatedMarkerState(
            position = point
        )

        GoogleMap(
            modifier = modifier.fillMaxSize(),
            cameraPositionState = camera
        ) {
            Marker(
                state = marker,
                title = pin.label
            )
        }
    }
}
```

`CameraUpdateFactory` trong import của ví dụ không được dùng; nó dành cho các thao tác camera sau này khi người dùng bấm tìm vị trí. Ở phiên bản thật, bỏ import chưa dùng nếu dự án bật lint. **Marker `title` có thể xuất hiện trong info window** và bản đồ có thể hiện qua screenshot, nên chỉ truyền nhãn được phép hiển thị của note/account hiện hành.

### Cấu trúc dữ liệu và trạng thái thực tế

`SavedNoteMap` là **composable minh họa**: trong app thật, Route lấy `SavedNotePin` từ `NoteMapViewModel` theo `SessionState`, xử lý loading, note không có location và quyền truy cập. Không lấy nguyên `noteId` từ một deep link rồi truy vấn Room không kiểm account.

### Tọa độ của marker khác camera center

Marker có thể nằm tại `LatLng(10.7769, 106.7009)`, nhưng người dùng vẫn có thể pan/zoom bản đồ tới nơi khác. **Không tự ghi điểm camera center vào ghi chú** trừ khi sản phẩm định nghĩa rõ “Lưu vị trí đang ở giữa bản đồ” và người dùng chủ động xác nhận.

## 12. Cho người dùng chọn vị trí bằng chạm bản đồ

Khi người dùng chạm map, `onMapClick` trả tọa độ nơi chạm; không cần quyền location của thiết bị.

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.google.android.gms.maps.model.LatLng
import com.google.android.gms.maps.model.CameraPosition
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.Marker
import com.google.maps.android.compose.rememberCameraPositionState
import com.google.maps.android.compose.rememberUpdatedMarkerState

@Composable
fun PickPointMap(
    initial: LatLng,
    onConfirm: (LatLng) -> Unit
) {
    var selected by remember(initial) {
        mutableStateOf(initial)
    }

    val markerState = rememberUpdatedMarkerState(selected)
    val camera = rememberCameraPositionState {
        position = CameraPosition.fromLatLngZoom(initial, 14f)
    }

    Column {
        GoogleMap(
            modifier = Modifier.weight(1f),
            cameraPositionState = camera,
            onMapClick = { tapped ->
                selected = tapped
            }
        ) {
            Marker(state = markerState)
        }

        Button(
            onClick = { onConfirm(selected) }
        ) {
            Text("Lưu vị trí đã chọn")
        }
    }
}
```

Đây là mẫu luồng **chọn điểm**, không phải save Room tự động. Caller của `onConfirm` phải:

1. Kiểm `validCoordinates()`.
2. Kiểm account hiện hành/owner và quyền chỉnh note.
3. Ghi cập nhật vào Room + outbox transaction, với command ID và base revision thích hợp.
4. Cho UI biết đã lưu **local** hay đã được **server ACK**, không nhầm hai mốc.
5. Không tự động đưa tọa độ vào notification, analytics hoặc chia sẻ nếu người dùng chưa chọn.

**Nếu một note được chia sẻ READ cho B**, B có thể nhìn thấy marker theo phạm vi grant nhưng không có quyền đổi N01 nếu backend không cấp EDIT.

### Camera ban đầu trong picker

Snippet đặt camera ban đầu tại `initial`. Trong ứng dụng thật, khi đổi note/account hoặc `initial` thay đổi, cần reset camera phù hợp (chẳng hạn đặt `key(accountId, noteId)` hoặc gọi camera update theo event), tránh giữ màn của tài khoản cũ. Mục tiêu chính là phân biệt **chạm chọn điểm với lấy current device location**.


## 13. Quyền truy cập vị trí thiết bị trong AndroidManifest

Tính năng hiển thị tọa độ N01 đã lưu không cần permission vị trí. Chỉ khi ứng dụng cung cấp tùy chọn **“Dùng vị trí của tôi”**, ta mới xem xét các quyền:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application>
        <!-- Cấu hình Maps API key ở mục 9. -->
    </application>
</manifest>
```

Đây là **mẫu cho app có tùy chọn lấy vị trí chính xác**. Nếu chỉ cần approximate, hãy khai báo và xin riêng `ACCESS_COARSE_LOCATION`. Không yêu cầu `ACCESS_BACKGROUND_LOCATION` hoặc location foreground service chỉ để vẽ bản đồ, chạm chọn điểm hay lấy một fix lúc Activity đang foreground.

| Nhu cầu | Permission |
| --- | --- |
| Map + marker N01 trong Room | Không |
| Pan/zoom/chạm chọn điểm trên map | Không |
| Nút “Dùng vị trí của tôi” gần đúng | COARSE |
| Nút đó cần vị trí chính xác theo nghiệp vụ | FINE và COARSE khi runtime request trên Android 12+ |
| Tracking ngoài nền | Luồng permission/policy khác, **không thuộc bài** |

Android runtime permission không phải API key của Maps Platform. Có key đúng chưa có nghĩa người dùng đã cấp quyền location.

## 14. Android 12+: Approximate được lựa chọn ngay cả khi xin Precise

Trên Android 12 (API 31) trở lên, người dùng có quyền chỉ cấp **Approximate**. App không được lấy một Boolean “Location permission granted” rồi mặc định tính toán địa điểm chính xác đến vài mét.

```kotlin
enum class LocationAccess {
    NONE, APPROXIMATE, PRECISE
}
```

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun currentLocationAccess(context: Context): LocationAccess {
    val fine = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    val coarse = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return when {
        fine -> LocationAccess.PRECISE
        coarse -> LocationAccess.APPROXIMATE
        else -> LocationAccess.NONE
    }
}
```

**Quy tắc quan trọng:** Nếu thực sự yêu cầu FINE trên Android 12+, xin **FINE và COARSE trong cùng request**. Một số release Android 12 bỏ qua request FINE đơn lẻ. Nếu chỉ cần gần đúng, chỉ xin COARSE.

Sau khi user hạ precise xuống approximate trong Settings, Android có thể khởi động lại process. Đừng lưu `isFineGranted=true` trong DataStore rồi tin mãi; kiểm lại runtime permission trước mỗi lần cần location.

### Không đòi chính xác hơn mục đích

Một lịch hẹn có địa điểm được người dùng chạm chọn trên map **không cần** biết vị trí GPS hiện tại. Nếu đề xuất “Dùng vị trí của tôi”, approximate có thể đủ cho việc căn map gần khu vực người dùng. Khi chỉ có coarse, không thông báo “Đã tìm chính xác địa chỉ nhà của bạn”.

## 15. Xin quyền khi có thao tác rõ ràng từ người dùng

Ví dụ một button Compose dùng `ActivityResultContracts.RequestMultiplePermissions`:

```kotlin
import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun RequestDeviceLocationButton(
    preferPrecise: Boolean,
    onGranted: () -> Unit,
    onDenied: () -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { permissions ->
        val allowed =
            permissions[Manifest.permission.ACCESS_COARSE_LOCATION] == true ||
            permissions[Manifest.permission.ACCESS_FINE_LOCATION] == true

        if (allowed) onGranted() else onDenied()
    }

    Button(
        onClick = {
            val requested = if (preferPrecise) {
                arrayOf(
                    Manifest.permission.ACCESS_COARSE_LOCATION,
                    Manifest.permission.ACCESS_FINE_LOCATION
                )
            } else {
                arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION)
            }
            launcher.launch(requested)
        }
    ) {
        Text("Dùng vị trí của tôi")
    }
}
```

Đây là ví dụ **request launcher** để minh họa. Để hoàn thiện:

1. Trước khi `launcher.launch()`, kiểm `currentLocationAccess()` để không hỏi lại khi quyền đã đủ.
2. `onGranted` phải kiểm quyền thực tế trước khi gọi Fused Location; COARSE có thể được cấp thay vì FINE.
3. Khi user từ chối, không chạy request vòng lặp hoặc khóa tính năng map: **chọn điểm thủ công vẫn hoạt động**.
4. Khi cần giải thích vì sao xin precise, hiển thị rationale trước prompt, không giả định `shouldShowRequestPermissionRationale=false` luôn nghĩa “từ chối vĩnh viễn”.
5. Giữ state permission trong ViewModel/UI phù hợp lifecycle; không mở dialog từ thân Composable ở mỗi recomposition.
6. Dùng string resources cho bản phát hành.

**Không tự xin background location** từ màn này: WorkManager đồng bộ note đã chọn không cần tự theo dõi điện thoại trong nền.

## 16. FusedLocationProviderClient: lấy một vị trí có chủ đích

Để đề xuất điểm hiện tại, dùng `FusedLocationProviderClient.getCurrentLocation()` thay vì đăng ký tracking liên tục:

```kotlin
import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import com.google.android.gms.tasks.CancellationTokenSource
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.tasks.await

class DeviceLocationSource(
    context: Context
) {
    private val appContext = context.applicationContext
    private val fused = LocationServices
        .getFusedLocationProviderClient(appContext)

    @SuppressLint("MissingPermission")
    suspend fun getOneLocation(): Location? {
        if (currentLocationAccess(appContext) == LocationAccess.NONE) {
            return null
        }

        val tokenSource = CancellationTokenSource()
        return try {
            fused.getCurrentLocation(
                Priority.PRIORITY_BALANCED_POWER_ACCURACY,
                tokenSource.token
            ).await()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (security: SecurityException) {
            // Permission có thể đã bị thu hồi sau check.
            null
        } finally {
            tokenSource.cancel()
        }
    }
}
```

**Đọc đúng ý nghĩa của code:**

- `getCurrentLocation()` trả `Location?`; có thể null khi không có fix phù hợp, dù quyền đã cấp.
- `PRIORITY_BALANCED_POWER_ACCURACY` hướng tới tiêu thụ năng lượng phù hợp một lần gợi ý; yêu cầu high accuracy chỉ khi thật cần.
- `kotlinx-coroutines-play-services` cung cấp `await()`; coroutine cancellation phải được ném lại và hủy token.
- `SecurityException` có thể xảy ra nếu quyền bị thu hồi trong khi xử lý; check trước vẫn không tạo bảo đảm vĩnh viễn.
- Tầng gọi cũng cần xử lý môi trường thiếu Google Play services và lỗi Tasks, trạng thái location services tắt hoặc timeout. Không coi tất cả lỗi là “Sai tọa độ”.
- Code không tự ghi N01 vào Room hoặc backend.

### Vì sao không dùng `lastLocation` vô điều kiện?

`lastLocation` có thể null hoặc **rất cũ**, từ lần đo trước. Nó hữu ích cho UX khi có kiểm tuổi vị trí, nhưng không nên báo “Đây là vị trí hiện tại của bạn” chỉ vì có một đối tượng Location.

## 17. Không có fix, dịch vụ vị trí tắt và độ chính xác

Một map có key đúng vẫn có thể không lấy được device location. Cần phân biệt:

| Trạng thái | Kỳ vọng |
| --- | --- |
| Permission NONE | Hiển thị rationale/nút xin quyền; vẫn chọn điểm thủ công |
| Permission COARSE | Có thể gợi ý approximate; không khẳng định chính xác |
| Permission FINE | Xin fix phù hợp, nhưng còn phụ thuộc GPS/network |
| Location settings tắt | Thông báo cách bật bằng hành động người dùng |
| No fix / timeout | Cho thử lại hoặc chạm map; không dùng (0,0) làm vị trí thật |
| Play services không khả dụng | Fallback map/camera/tọa độ đã lưu |
| User chuyển A → B khi fix đang chạy | Không chèn tọa độ cũ vào N01 của B |
| User đã chọn tay trong khi fix đang chờ | Không ghi đè lựa chọn tay ngoài ý muốn |

Kiểm trạng thái dịch vụ vị trí:

```kotlin
import android.content.Context
import android.location.LocationManager
import android.os.Build

fun isSystemLocationEnabled(context: Context): Boolean {
    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager

    return if (Build.VERSION.SDK_INT >= 28) {
        manager.isLocationEnabled
    } else {
        manager.isProviderEnabled(LocationManager.GPS_PROVIDER) ||
            manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER)
    }
}
```

Kiểm này **không cấp permission**; chỉ giúp quyết định có nên hiển thị hướng dẫn Settings thay vì tự lặp yêu cầu định vị.

### Chuyển Location thành đề xuất đã kiểm

```kotlin
import android.location.Location

data class LocationSuggestion(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float?,
    val fixAtEpochMillis: Long
)

fun Location.toSuggestionOrNull(): LocationSuggestion? {
    if (!validCoordinates(latitude, longitude)) return null

    return LocationSuggestion(
        latitude = latitude,
        longitude = longitude,
        accuracyMeters = if (hasAccuracy()) accuracy else null,
        fixAtEpochMillis = time
    )
}
```

`accuracyMeters` chỉ là ước lượng của provider; không phải cam kết thiết bị ở đúng tọa độ đó. Với approximate, UI nên nói “Vị trí gần đúng” và có zoom hợp lý, không ghim mặc định vào “địa chỉ chính xác” nếu không có căn cứ.

## 18. Tách ba trạng thái: vị trí đã lưu, vị trí thiết bị, điểm được chọn

Trong ViewModel, đừng đồng nhất:

- `savedPin`: dữ liệu N01 đã lưu trong Room.
- `deviceSuggestion`: vị trí tạm lấy từ Fused Location.
- `selectedPin`: điểm người dùng đang xem/chọn, **chưa ghi Room**.

```kotlin
sealed interface MapUiStatus {
    data object Loading : MapUiStatus
    data object Ready : MapUiStatus
    data object PermissionNeeded : MapUiStatus
    data object LocationUnavailable : MapUiStatus
    data object SaveFailed : MapUiStatus
}

data class NoteMapUiState(
    val status: MapUiStatus = MapUiStatus.Loading,
    val saved: SavedNotePin? = null,
    val selectedLatitude: Double? = null,
    val selectedLongitude: Double? = null,
    val locationAccess: LocationAccess = LocationAccess.NONE,
    val locatingDevice: Boolean = false
)
```

### Luồng UI đúng

```text
Mở N01:
  -> NoteMapViewModel đọc Room theo session A
  -> GoogleMap + Marker hiển thị tọa độ N01
  -> KHÔNG xin location permission

Chạm bản đồ:
  -> selectedPin đổi trong state
  -> KHÔNG auto-save

Bấm "Dùng vị trí của tôi":
  -> kiểm và có thể xin COARSE/FINE
  -> lấy một fix từ Fused Location
  -> hiển thị đề xuất + độ chính xác
  -> KHÔNG auto-save

Bấm "Lưu điểm đã chọn":
  -> kiểm account, note permission, validCoordinates
  -> Room transaction note + outbox
  -> UI báo đã lưu cục bộ
  -> WorkManager đồng bộ khi có mạng và auth hợp lệ
```

**Không dùng một response location đến muộn để tự thay bản nháp người dùng vừa sửa.** Có thể lưu `requestGeneration` và so sánh với session generation cùng selection generation trước khi hiển thị đề xuất.

## 19. My Location layer là chức năng có permission riêng

Google Maps SDK có lớp hiển thị vị trí hiện tại (dấu chấm xanh). Trong Maps Compose:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.MapProperties

@Composable
fun OptionalMyLocationLayer(
    access: LocationAccess,
    modifier: Modifier = Modifier
) {
    GoogleMap(
        modifier = modifier,
        properties = MapProperties(
            isMyLocationEnabled =
                access != LocationAccess.NONE
        )
    )
}
```

**Cẩn trọng:** `access` phải phản ánh permission **thực tế và mới nhất**. Khi bị thu hồi giữa các frame, Maps SDK có thể không còn được phép truy cập; ứng dụng cần xử lý lifecycle/permission thay đổi, không coi một state Boolean cũ là chứng nhận.

Đối với bài N01, **không nhất thiết bật layer này**. Nếu chỉ muốn cho người dùng bấm một nút để đề xuất tọa độ, lấy một fix rồi hiển thị marker là đủ và dễ kiểm soát dữ liệu hơn.

## 20. Room lưu vị trí ghi chú theo tài khoản và thao tác xác nhận

Tọa độ có thể được lưu cùng note hoặc tách bảng. Ví dụ bảng riêng có khóa `(accountId, noteId)`:

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "note_locations",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteLocationEntity(
    val accountId: String,
    val noteId: String,
    val latitude: Double,
    val longitude: Double,
    val source: String,
    val editedAtEpochMillis: Long
)
```

DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteLocationDao {
    @Query(
        """
        SELECT * FROM note_locations
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<NoteLocationEntity?>

    @Upsert
    suspend fun upsert(value: NoteLocationEntity)
}
```

**Điểm cần giữ:**

- Caller phải xác minh user hiện hành có quyền **sửa note**. `accountId` trong entity không tự cấp quyền.
- Khi bấm Lưu, Repository ghi note location **cùng outbox command trong một Room transaction**; nếu thất bại không được báo “Đã lưu”.
- Với N01 chia sẻ READ cho B, B không được sửa tọa độ nếu không có quyền EDIT.
- Request backend vẫn phải xác minh owner/recipient/role; không tin `{"accountId":"A"}` do client tự đặt.
- Nếu A logout/B login, ViewModel và DAO Flow phải đổi scope, không render tọa độ N01 của A trong phiên B.

### Source không thể thay quyền truy cập

`source="DEVICE_CURRENT"` chỉ ghi người dùng đã chọn lấy gợi ý từ thiết bị; không phải bằng chứng họ đã cấp quyền chia sẻ tọa độ với người nhận khác.

## 21. Bảo vệ quyền riêng tư của dữ liệu vị trí

Tọa độ và thời gian thu thập có thể tiết lộ lịch trình, nơi ở hoặc nơi làm việc. Tương tự ghi chú N01, hãy giảm thiểu số bản sao:

- Không ghi raw `Location`, `latitude`, `longitude`, accuracy hoặc đường dẫn đến nhà vào Logcat, crash SDK, analytics, notification hoặc WorkManager Data nếu không có lý do hợp lệ.
- Không tự động lấy device location mỗi lần mở map hoặc app.
- Không đồng bộ location lên backend nếu người dùng chỉ muốn xem bản đồ; chờ lựa chọn và hành động Lưu theo sản phẩm.
- Không biến link chia sẻ N01 thành link có lat/lng/token công khai ngoài ý định.
- Nếu user chia sẻ N01 nhưng không chia sẻ địa điểm, API server phải **không trả location fields**; ẩn marker ở Compose thôi **không đủ**.
- Nếu app dùng reverse geocoding, tìm địa điểm, điều hướng hoặc routes của bên thứ ba, đánh giá riêng dữ liệu gửi đi, consent, key và điều khoản lưu trữ.
- Khi export note/location, phải có quyền và thông báo rõ tọa độ nào được đưa vào file.

### Mất quyền vị trí không xóa tọa độ đã lưu

Nếu user thu hồi `ACCESS_COARSE_LOCATION`, app không thể hỏi tọa độ thiết bị mới, nhưng vẫn có thể hiển thị **điểm N01 đã chọn trước đó** nếu session/quyền note cho phép. Đừng xóa `note_locations` chỉ vì Android permission bị thu hồi.

## 22. Offline-first: note trong Room khác tiles của Google Maps

Khi thiết bị offline:

| Dữ liệu | Có thể dùng offline? | Điều kiện |
| --- | --- | --- |
| `NoteLocationEntity` trong Room | **Có** | Dữ liệu đã lưu, đúng account và quyền |
| Title/label N01 trong Room | **Có** | Chính sách privacy/account hợp lệ |
| Google Maps map tiles | **Không được bảo đảm** | Có thể có cache nhưng không hứa hoàn chỉnh |
| Map mới tải hoặc geocoding | Có thể thất bại | Cần Internet/dịch vụ |
| Vị trí thiết bị | Có thể không có fix | Permission/provider/GPS/điều kiện thực tế |
| Outbox địa điểm | Có thể lưu để chờ gửi | Cần Room transaction trước |
| ACK backend | **Không** khi không kết nối | Chờ WorkManager retry theo policy |

Fallback có thể hiển thị: “Địa điểm đã lưu trên thiết bị: vĩ độ ..., kinh độ ...” **bên trong màn ghi chú đã xác thực**, không gửi những tọa độ đó ra notification hoặc log.

**Không tự lưu Google Maps tiles làm bộ bản đồ ngoại tuyến** bằng scraping, cache tùy tiện hoặc tái phân phối ngoài phạm vi điều khoản cấp phép. Nếu sản phẩm bắt buộc offline map, phải đánh giá nguồn dữ liệu và điều khoản phù hợp.

## 23. Đổi tài khoản A → B và request đến muộn

Giả sử A đang mở N01, bấm lấy vị trí thiết bị. Trước khi API trả kết quả, A logout và B login.

Các bất biến cần giữ:

1. Coroutine LocationSource của A có thể bị hủy; mọi kết quả vẫn cần **kiểm session generation** trước khi cập nhật UI.
2. `selectedPin` của A không được copy sang note của B.
3. Map camera/marker của A không được còn trong back stack/StateFlow của B.
4. Room query phải chứa accountId đúng phiên.
5. Worker không dùng token B để gửi lệnh outbox của A.
6. Bản ghi chú được chia sẻ có quyền đọc không đồng nghĩa được sửa location.
7. Nếu user đã chọn điểm bằng tay sau khi request bắt đầu, một response GPS đến muộn không tự ghi đè lựa chọn tay.

Một cách đơn giản là gắn `requestGeneration`, `sessionGeneration` và `noteId` vào tác vụ. Chỉ nhận kết quả khi cả ba còn khớp ngữ cảnh đang hiển thị. **Hủy coroutine là cần nhưng không đủ** nếu response đã hoàn tất ở phạm vi khác.

## 24. Web service API cần loại khóa và ranh giới khác

Một Android key bị giới hạn:

```text
Application restriction: Android apps
  package: com.example.notebook
  SHA-1 : app signing certificate

API restriction:
  Maps SDK for Android
```

không nên được tái dùng để gọi mọi Maps **HTTP web service**.

### Sai về kiến trúc

App gọi `https://maps.googleapis.com/maps/api/geocode/json` bằng cùng key Android rồi gỡ restrictions để sửa lỗi `REQUEST_DENIED`. Điều này mở rộng quyền sử dụng key, có thể tạo rủi ro lạm dụng và hóa đơn.

### Lựa chọn phù hợp

Nếu cần web service không có native Android SDK phù hợp, thường dùng backend:

```mermaid
sequenceDiagram
    participant APP as Android app
    participant API as Backend sổ tay
    participant MAPS as Maps web service

    APP->>API: Yêu cầu geocoding/route có auth
    API->>API: Xác minh quyền + quota
    API->>MAPS: Gọi bằng server key được giới hạn
    MAPS-->>API: Kết quả
    API-->>APP: Chỉ dữ liệu được phép
```

- Khóa server không đóng gói trong APK; dùng secret manager/backend environment.
- Giới hạn key đúng API và nguồn gọi, chẳng hạn IP của server khi dịch vụ hỗ trợ loại restriction đó.
- Xác minh quyền tài khoản A/B và kiểm rate/quota ở backend.
- Không để một client tùy ý gửi 1 triệu yêu cầu bản đồ chỉ bằng cách gọi endpoint proxy.
- Xem xét bản chất nhạy cảm của tọa độ gửi tới dịch vụ thứ ba.

Google Cloud ghi nhận restriction Android app dựa vào package + SHA-1 có những giới hạn trong ngữ cảnh yêu cầu HTTP tự khai header. **Không coi header `X-Android-Package`/`X-Android-Cert` do client tự gửi là chứng thực chống giả mạo hoàn toàn**. Ưu tiên native SDK có hạn chế phù hợp hoặc backend bảo vệ cho dịch vụ HTTP.

## 25. Quota, billing và xoay khóa khi có sự cố

Key restrictions bảo vệ một phần chi phí sử dụng nhưng **không bảo đảm hết mọi hình thức lạm dụng**.

- Bật và hiểu billing của Google Maps Platform cho SDK/API đang dùng.
- Xem usage/quota theo key, service và thời gian; đặt giới hạn khi hỗ trợ.
- Thiết lập **budget alerts**, lưu ý chúng thường là cảnh báo chứ không tự cắt mọi chi phí.
- Dùng key khác cho debug/CI/release nếu cần cô lập môi trường và điều tra.
- Cập nhật key restrictions khi thêm/remove app variant hoặc đổi app signing certificate.
- Khi nghi ngờ key bị lộ/lạm dụng, kiểm usage, giới hạn, rotate/disable theo kế hoạch tránh làm bản cũ lập tức mất map.
- Không ghi key thật trong logs, ticket, ảnh màn hình hoặc source repository.
- Đừng dùng key như bí mật session của người dùng — đó là hai cơ chế khác nhau.


## 26. Kiểm thử key restrictions trên đúng bản build

Một test tạo mock `REQUEST_DENIED` chỉ chứng minh app xử lý lỗi giả lập; nó **không chứng minh Google Cloud thực sự đang chặn key**. Cần cài ứng dụng được ký thật trong môi trường test.

| Ca | Package/certificate | API được thử | Kỳ vọng |
| --- | --- | --- | --- |
| K01 | Debug ID + debug SHA-1 đã allowlist | Maps SDK Android | Map hoạt động khi mạng/billing đúng |
| K02 | Release ID + release SHA-1 hợp lệ | Maps SDK Android | Map hoạt động |
| K03 | Bản tải từ Play internal track + **Play app signing SHA-1** | Maps SDK Android | Map hoạt động |
| K04 | Đúng package, cert SHA-1 không allowlist | Maps SDK Android | Không được dùng key theo restriction |
| K05 | Package khác với ID allowlist | Maps SDK Android | Không được dùng key |
| K06 | Package/cert đúng nhưng key chỉ cho Maps SDK | Một Maps web API ngoài allowlist | Không được sử dụng bằng key đó |
| K07 | Metadata `MAPS_API_KEY` chưa được inject | Maps SDK Android | Lỗi cấu hình; UI fallback |
| K08 | SDK chưa enable/billing không hợp lệ | Maps SDK Android | Không hoạt động, kiểm Cloud thay vì bỏ restriction |
| K09 | Quota cạn | Maps SDK Android | Lỗi dịch vụ theo policy; Room vẫn giữ tọa độ |
| K10 | Android không cấp permission location | Maps SDK Android chỉ vẽ ghim | **Bản đồ vẫn vẽ**, không dùng Fused Location |

### Cách điều tra map trắng

Kiểm theo thứ tự: `GoogleMap` có kích thước khác 0 → Internet/Google Play services → merged manifest có metadata đúng → Maps SDK được enable/billing → applicationId thực → SHA-1 của APK đang chạy, đặc biệt Play signing → API restriction có Maps SDK Android → quota và thời gian áp dụng cấu hình.

**Không sửa bằng cách đặt key unrestricted.** Sau khi thay đổi restriction, kiểm lại cả build debug và release; đừng in nguyên key trong log/ticket.

## 27. Ma trận runtime permission và location fix

| Ca | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| P01 | Permission NONE, mở note có pin | Marker vẫn hiển thị |
| P02 | Permission NONE, chạm map và lưu | Không phải xin location; kiểm quyền sửa note |
| P03 | Permission NONE, bấm Dùng vị trí của tôi | Đề nghị quyền theo mục đích |
| P04 | Chỉ COARSE | Vị trí gần đúng, không báo precise |
| P05 | FINE+COARSE và có fix | Hiển thị gợi ý cùng accuracy nếu có |
| P06 | Android 12+, user chọn Approximate | Không crash; không giả định FINE |
| P07 | User từ chối | Vẫn có nút chọn điểm thủ công |
| P08 | Location services tắt | Hiện hướng dẫn Settings, không tự bật |
| P09 | `getCurrentLocation()` trả null | Retry/chọn tay; không dùng (0,0) |
| P10 | Fix cũ | Đánh giá freshness; không gọi là current chính xác |
| P11 | App background/process death khi chờ | Không lưu vị trí chưa xác nhận |
| P12 | A logout, B login trước khi fix trả | Loại response của A, không sửa B |
| P13 | B có READ N01 nhưng không EDIT | Có thể xem pin được chia sẻ, không sửa |
| P14 | Thiết bị mất mạng | Room có pin, tiles không bảo đảm |
| P15 | Không có Google Play services phù hợp | Fallback thân thiện, không xóa N01 |

**Đừng kết luận sai lớp:** map tiles trắng không nhất thiết là lỗi quyền vị trí; lấy GPS null không nhất thiết là lỗi API key; server trả 403 khi lưu note là lỗi quyền nghiệp vụ chứ không phải Google Maps.

## 28. Unit test: tọa độ hợp lệ và không tự lưu khi chọn

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CoordinatesValidationTest {
    @Test
    fun validPointsAreAccepted() {
        assertTrue(validCoordinates(10.7769, 106.7009))
        assertTrue(validCoordinates(-90.0, 180.0))
    }

    @Test
    fun invalidPointsAreRejected() {
        assertFalse(validCoordinates(90.01, 0.0))
        assertFalse(validCoordinates(0.0, -180.01))
        assertFalse(validCoordinates(Double.NaN, 0.0))
        assertFalse(validCoordinates(0.0, Double.POSITIVE_INFINITY))
    }
}
```

Một test ViewModel/Repository bằng fake clock và `kotlinx-coroutines-test` nên kiểm:

1. Mở N01 chỉ quan sát Room, **không gọi** `DeviceLocationSource`.
2. User chạm map: `selectedPin` thay đổi nhưng `savedPin` không đổi.
3. Nhấn “Dùng vị trí của tôi” trả một suggestion: **chưa tạo outbox**.
4. Bấm Lưu khi session A hợp lệ: ghi Room + outbox transaction.
5. User hủy hoặc đổi tài khoản trước response GPS: không commit.
6. Server chưa ACK: chỉ báo “Đã lưu trên thiết bị, chờ đồng bộ”.
7. Khi B READ N01 nhưng không có EDIT: backend từ chối thay location.

**Các unit test thuần không xác minh được API key có hạn chế thực trên Google Cloud.** Phải có test với SDK/provider thật tương ứng.

## 29. Phần UX và lifecycle cần hoàn thiện

Một màn Map production nên có trạng thái `Loading`, `Ready`, `PermissionNeeded`, `LocationUnavailable`, `SavePending` và `SavedLocally`. Không hiển thị raw `Throwable.message` hoặc tọa độ nhạy cảm trong crash logs.

Để tránh race:

- `rememberLauncherForActivityResult()` được dựng trong Compose; chỉ `launch()` khi user bấm.
- `ViewModel` không giữ Activity cũ; tọa độ device là một sự kiện có chủ đích.
- `LaunchedEffect` nếu dùng phải có key đúng, không lấy GPS mỗi lần recomposition.
- Phân biệt `savedPin`, `selectedPin` và `deviceSuggestion`.
- Camera Map không reset liên tục khi recompose, nhưng phải đổi state khi chuyển N01 sang note khác.
- `SessionState/accountId/noteId/requestGeneration` phải khớp trước khi render hoặc lưu.
- Khi rời màn, hủy location request và bỏ kết quả đến muộn.
- Với Android 12+, kiểm lại quyền sau khi user đổi Precise → Approximate; process có thể bị restart.
- Khi chỉ có COARSE, zoom/nội dung UI cần phù hợp độ chính xác; không hứa xác định từng mét.

## 30. Bài thực hành: điểm N01 và khóa Android-restricted

### Dữ kiện đầu vào

| Dữ kiện | Giá trị |
| --- | --- |
| Tài khoản | **A** đã đăng nhập |
| Ghi chú | **N01**, thuộc A |
| Địa điểm đã lưu | **10.7769, 106.7009** |
| `locationSource` | `USER_SELECTED` |
| Room/outbox | Đã lưu trên thiết bị, command **PENDING**, chưa ACK server |
| Debug ID | `com.example.notebook.debug` |
| Release ID | `com.example.notebook` |
| Debug key | Restrict theo debug package + debug SHA-1 |
| Release key | Restrict theo release package + **Play app signing SHA-1** |
| API restriction | Chỉ **Maps SDK for Android** |
| Tài khoản B | Không có quyền xem/sửa N01 |
| Dữ liệu vị trí | Chỉ lưu device suggestion khi A chủ động xác nhận |

Các giá trị **không** phải API key thật hoặc vị trí hiện tại của người học. **Mỗi câu A–L độc lập**, không cộng dồn trạng thái trừ khi câu nói rõ.

### Câu A — xem pin

A mở N01 để xem marker từ Room. App có cần xin location permission không?

### Câu B — chạm chọn điểm

A chạm map tại `(10.78, 106.71)`. Có được tự động ghi vị trí mới vào Room hoặc sync server không?

### Câu C — chỉ cần approximate

Nút “Dùng vị trí của tôi” chỉ dùng căn bản đồ tới khu vực gần thiết bị. Nên xin quyền nào?

### Câu D — user không chọn Precise

Android 12+ cho người dùng chỉ cấp Approximate dù app đã đề nghị FINE. Có được khóa toàn bộ map không?

### Câu E — getCurrentLocation null

Đã cấp COARSE nhưng provider trả null. Có chứng minh Maps API key sai không?

### Câu F — debug hoạt động, Play release không

Cloud cho phép debug/release upload cert, nhưng chưa có **Play app signing SHA-1**. Cần xem lại cấu hình nào?

### Câu G — secrets.properties

Developer nói key nằm ở `secrets.properties` nên sẽ không thể bị trích xuất từ APK. Đúng hay sai?

### Câu H — chỉ hạn chế theo application

Key đã restrict Android package + SHA-1 nhưng API restriction là “Don't restrict key”. Đã đủ nguyên tắc ít quyền chưa?

### Câu I — gọi HTTP Geocoding

App muốn dùng Android key chỉ được phép Maps SDK để gọi REST Geocoding. Developer đề xuất bỏ restrictions. Cách xử lý phù hợp hơn?

### Câu J — không có mạng

Room vẫn có tọa độ N01 nhưng map tiles không tải. Có mất dữ liệu N01 không? Có được hứa Google Maps luôn offline không?

### Câu K — đổi account

A bấm lấy GPS, A logout và B login, response A tới sau. Có được tự hiển thị/lưu tọa độ này dưới phiên B không?

### Câu L — chia sẻ note không gồm location

A chia sẻ note cho B nhưng không cấp quyền biết tọa độ. Backend trả cả `latitude/longitude`, client ẩn marker. Có bảo vệ được thông tin đó không?

## 31. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Không**; marker dùng tọa độ đã có, không truy cập location sensor. |
| **B** | Không tự lưu. Chạm chỉ đổi `selectedPin`, cần bấm Lưu, kiểm quyền và transaction. |
| **C** | Xin **COARSE** là đủ theo mục đích; không đòi FINE. |
| **D** | **Không**; vẫn render map, gợi ý approximate hoặc cho chọn thủ công. |
| **E** | **Không**; null có thể do không có fix, location services tắt, timeout/provider. |
| **F** | Thêm đúng cặp release `applicationId` + **Play app signing certificate SHA-1**; test bản cài từ Play track. |
| **G** | **Sai**; file local tránh commit Git, key vẫn đi vào APK. Cần app/API restrictions, monitoring và quota. |
| **H** | Chưa đủ; giới hạn tiếp **chỉ Maps SDK for Android**, không để API unrestricted. |
| **I** | Không gỡ restriction. Dùng native SDK phù hợp hoặc backend gọi web API với server key bị giới hạn đúng API/nguồn và user authorization. |
| **J** | Không mất tọa độ Room. Tiles không bảo đảm offline; UI fallback tọa độ/nhãn trong app có quyền. |
| **K** | **Không**; kiểm session generation và note scope, bỏ kết quả cũ, không dùng token B cho outbox A. |
| **L** | **Không**; lat/lng đã lộ qua HTTP response. Backend phải bỏ trường location nếu quyền share không bao gồm nó. |

### Bài tập lập trình mở rộng

Viết Map screen Kotlin/Compose với `GoogleMap` + `Marker`, không xin quyền khi mở N01; thêm chọn điểm thủ công, nút Dùng vị trí của tôi xin COARSE, hàm lấy một fix có xử lý null và cancellation, nút Lưu commit Room + outbox, StateFlow theo account và test đổi phiên A/B. Hoàn thiện Cloud key restrictions cho debug/release/Play signing, API allowlist, quota và test package/cert sai. Dùng tài khoản thử và tọa độ giả.

## 32. Lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Sửa |
| --- | --- | --- |
| Xin FINE mỗi khi mở map | Xin quyền không cần thiết | Chỉ xin khi user bấm dùng vị trí |
| Coi saved pin là current GPS | Sai nguồn dữ liệu | Tách saved/selected/device |
| Xin FINE đơn lẻ trên Android 12+ | Lỗi permission flow | Xin FINE+COARSE khi cần |
| User từ chối location nên map trống | UX sai | Vẫn vẽ marker/cho chọn tay |
| Null location thành (0,0) | Ghi tọa độ sai | Unavailable/retry/manual |
| Tự lưu GPS ngay khi lấy | Thu thập ngoài ý định | Đợi xác nhận |
| Không xét tuổi/accuracy fix | Gợi ý vị trí sai | Kiểm freshness/độ chính xác |
| Commit key thật lên Git | Lộ/abuse | Secrets plugin, gitignore |
| Tin key trong secrets.properties không thể lấy từ APK | Bảo mật giả | Cloud restrictions |
| Sai upload SHA-1 và Play SHA-1 | Release map auth failure | Đúng app signing cert |
| Không restrict API | Key dùng quá rộng | Chỉ allowlist API cần |
| Gỡ restrictions khi map trắng | Nguy cơ chi phí | Chẩn đoán theo lớp |
| Dùng Android key làm server key | Rủi ro web service | Native SDK/backend |
| Tin key là quyền đọc N01 | Lộ chéo tài khoản | Backend authorization |
| Tự lưu Google tiles | Vi phạm chính sách/không hoạt động | Provider/giấy phép thích hợp |
| Worker dùng token B gửi A | Lẫn account | Lấy token theo command owner |
| Chỉ giấu location của A ở UI B | HTTP vẫn trả tọa độ | Filter server response |
| Chỉ test debug | Play release có thể hỏng | Test bản ký và phát hành thật |

## 33. Checklist phát hành

- [ ] Bản đồ mở không xin quyền location nếu chỉ hiển thị marker.
- [ ] Tọa độ được validate và scope theo account/note.
- [ ] User có thể chọn điểm thủ công không cấp quyền.
- [ ] COARSE/FINE được đề nghị theo mục đích; Android 12+ approximate được hỗ trợ.
- [ ] Xử lý từ chối, null, location disabled, cancellation, process recreation.
- [ ] Không tracking background nếu tính năng không yêu cầu.
- [ ] Vị trí device chỉ được lưu sau user confirm.
- [ ] Room và outbox commit cùng transaction; đồng bộ khi backend ACK.
- [ ] Đổi account không giữ marker/response của phiên cũ.
- [ ] Không log/upload lat/lng ngoài chủ đích hoặc rò rỉ trong WorkData.
- [ ] Backend áp quyền đọc/sửa và quyền chia sẻ field location.
- [ ] Project Google Cloud đã enable Maps SDK Android/billing.
- [ ] Key restrict theo đúng applicationId/package + signing SHA-1.
- [ ] Có Play app signing SHA-1 cho bản phát hành qua Play.
- [ ] Key restrict chỉ các SDK/API cần dùng.
- [ ] Key thật không nằm trong Git/log, đã kiểm merged manifest.
- [ ] Không coi key trong APK là secret tuyệt đối.
- [ ] Web services không lạm dụng Android native key.
- [ ] Quota, billing alerts, monitoring và rotation có quy trình.
- [ ] Có test map khi debug và cài từ Play internal track.
- [ ] Có negative tests với app ID/certificate/API ngoài restriction.
- [ ] Offline vẫn hiển thị tọa độ Room; tiles có fallback.
- [ ] Đã test Android 12+ permission và thiết bị thiếu Play services nếu cần.
- [ ] Không tuyên bố STEP 4 đồng nghĩa đã chạy build/QA học thuật.

## 34. Ghi nhớ

- **Hiển thị tọa độ có sẵn trên Google Map không cần xin quyền vị trí Android.** Chỉ truy cập device location khi người dùng yêu cầu.
- **COARSE khi đủ dùng; FINE phải có lý do.** Android 12+ có lựa chọn Approximate và cần xin FINE cùng COARSE khi yêu cầu precise.
- **Vị trí device là một gợi ý**, không phải dữ liệu tự động thay N01. User phải chủ động Lưu.
- **Maps Compose vẽ marker/camera**, Room và ViewModel giữ state, WorkManager đồng bộ dữ liệu đã xác nhận.
- **Không hứa Google Maps tiles luôn hoạt động offline**, dù Room còn tọa độ.
- **Google Maps API key client không phải secret tuyệt đối**: giới hạn theo **Android application ID/package + SHA-1 ký app** và **Maps SDK for Android**; giám sát quota/billing.
- **App signing SHA-1 khác upload key SHA-1 có thể xảy ra khi dùng Google Play**; phải kiểm build thực.
- **Android permission, Maps key và backend account authorization là ba hệ thống độc lập**.
- **Không lộ tọa độ khi đổi tài khoản, log, chia sẻ hoặc backend response ngoài quyền.**
- **Test cả trường hợp được phép và bị từ chối**, ở client, Google Cloud restricted build và backend.

### Tài liệu tham khảo

- [Google Maps Platform — Set up Maps SDK and API key restrictions](https://developers.google.com/maps/documentation/android-sdk/get-api-key).
- [Google Maps Platform — API security best practices](https://developers.google.com/maps/api-security-best-practices).
- [Google Maps Platform — Maps SDK Android Quickstart](https://developers.google.com/maps/documentation/android-sdk/start).
- [Google Maps Platform — Maps Compose](https://developers.google.com/maps/documentation/android-sdk/maps-compose).
- [Google Maps Platform — Location data](https://developers.google.com/maps/documentation/android-sdk/location).
- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions).
- [Android Developers — Runtime location request](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime).
- [Android Developers — Retrieve current location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current).
- [Google Play services — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient).
- [Google Play services — CancellationTokenSource](https://developers.google.com/android/reference/kotlin/com/google/android/gms/tasks/CancellationTokenSource).
- [Google Cloud — Manage API keys](https://docs.cloud.google.com/docs/authentication/api-keys).
- [Android Developers — Room](https://developer.android.com/training/data-storage/room).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Security tips](https://developer.android.com/privacy-and-security/security-tips).
