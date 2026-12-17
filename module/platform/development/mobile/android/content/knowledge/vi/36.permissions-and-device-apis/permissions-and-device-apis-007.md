# Gắn vị trí ghi chú với lựa chọn độ chính xác phù hợp

## Mục tiêu học tập

Một ứng dụng ghi chú **Android xây dựng bằng Kotlin và Jetpack Compose** giúp người dùng lưu nhật ký chuyến đi, địa điểm hẹn hoặc nơi thực hiện một công việc. Nhưng ghi chú “Tổng kết bài Kotlin” không cần vị trí; nhật ký “Ghé thăm công viên” có thể chỉ cần **khu vực gần đúng**, còn ghi chú “Cổng số 3” có thể cần **điểm chính xác**. Xin vị trí chính xác cho mọi ghi chú vừa làm phiền vừa tạo thêm rủi ro riêng tư.

Bài thuộc chương **Quyền và tích hợp thiết bị**, có chủ đề **“Gắn vị trí ghi chú với lựa chọn độ chính xác phù hợp”**. Nội dung kết hợp quyền Android, Fused Location Provider, Compose, ViewModel/StateFlow, Room và WorkManager trong một ứng dụng ghi chú offline-first.

Sau bài, bạn có thể:

1. Phân biệt **không gắn vị trí**, **vị trí gần đúng**, **vị trí chính xác** và **địa điểm nhập thủ công**.
2. Phân biệt **ý định người dùng**, **runtime permission**, **granularity của API vị trí** và **sai số thực tế của location fix**.
3. Xin **ACCESS_COARSE_LOCATION** khi chỉ cần khu vực, hoặc **ACCESS_FINE_LOCATION cùng ACCESS_COARSE_LOCATION** khi có nhu cầu điểm chính xác.
4. Xử lý Android 12+ khi người dùng chọn **Approximate** mặc dù app đề nghị **Precise**.
5. Sử dụng **getCurrentLocation(...)** cho một lần tương tác, không mở location tracking nền không cần thiết.
6. Đưa thao tác lấy vị trí qua repository/use case, quản lý state và callbacks với ViewModel/Compose.
7. Lưu tọa độ kèm độ chi tiết, sai số đo và thời điểm; không hiển thị hoặc lưu độ chính xác giả.
8. Gắn, cập nhật, xóa vị trí trong Room theo **accountId/workspaceId/noteId**.
9. Đồng bộ snapshot đã được người dùng xác nhận qua WorkManager mà không tự lấy location mới khi offline/online.
10. Test đầy đủ grant, deny, only-this-time, downgrade, revoke, null/stale location, provider tắt và chuyển tài khoản.

> **Ngữ cảnh:** Ví dụ một ứng dụng ghi chú offline-first có note-42 của tài khoản A. Code là các đoạn minh họa; để build cần AndroidX, Google Play services Location, Kotlin Coroutines, các imports, dependency injection, entity và màn hình thực tế. Không có quyền nào bảo đảm cảm biến sẽ trả tọa độ chính xác tuyệt đối.

## 1. Quyền vị trí chỉ được sử dụng khi tính năng cần

Xem ba tình huống độc lập:

| Ghi chú | Nhu cầu | Lựa chọn hợp lý |
|---|---|---|
| Ôn tập Jetpack Compose | Lưu nội dung học | **Không vị trí** |
| Nhật ký chuyến đi | Nhớ khu vực đã ghé | **Gần đúng** hoặc nhãn địa điểm |
| Điểm hẹn trước một cổng cụ thể | Chia sẻ điểm đến | **Chính xác**, khi người dùng yêu cầu |

Một giao diện có thể cho chọn:

~~~text
Gắn vị trí vào ghi chú này?

(*) Không gắn vị trí        (Mặc định)
( ) Khu vực gần đúng        (Ít chi tiết hơn)
( ) Điểm chính xác          (Khi thật sự cần)
( ) Nhập tên địa điểm       (Không dùng định vị)

Bạn có thể xem trước, sửa hoặc xóa vị trí
trước khi lưu hay chia sẻ ghi chú.
~~~

**Không tự động lấy vị trí khi người dùng bấm Tạo ghi chú.** Cũng không lấy một lần rồi âm thầm gắn vào mọi ghi chú tiếp theo. Android đã cấp quyền location là **khả năng kỹ thuật**, chưa phải **đồng ý gắn tọa độ vào một bản ghi cụ thể**.

Bốn câu hỏi thiết kế:

- **Dữ liệu nào?** Một khu vực, một điểm tọa độ hay chỉ nhãn địa điểm?
- **Mục đích gì?** Nhật ký, bản đồ, hay tìm đường chính xác?
- **Lấy khi nào?** Một lần khi user bấm Gắn, hay cần tính năng tracking thật sự?
- **Đi đâu?** Chỉ Room của tài khoản, server khi sync, hay ghi chú được chia sẻ?

Ứng dụng ghi chú thông thường chỉ cần **foreground one-shot location**, không phải vị trí nền theo thời gian thực.

## 2. Bốn lớp của “độ chính xác”

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Lựa chọn người dùng** | Muốn gắn vị trí ở mức nào? | NONE, APPROXIMATE, PRECISE |
| **Quyền hệ điều hành** | Android cấp quyền tối đa nào? | COARSE, FINE |
| **Yêu cầu tới provider** | Ứng dụng yêu cầu granularity/priority nào? | GRANULARITY_COARSE, HIGH_ACCURACY |
| **Fix trả về** | Dữ liệu thực tế tốt đến đâu? | accuracyMeters=75 |

**FINE permission không bảo đảm fix chính xác**. Ở trong tòa nhà, tắt dịch vụ vị trí, không đủ tín hiệu hoặc chưa có location mới, fix vẫn có thể null hoặc sai số lớn.

Ngược lại, **app có FINE từ lần trước không có nghĩa phải dùng FINE**. Nếu user chọn gần đúng, ứng dụng nên yêu cầu **GRANULARITY_COARSE**, xử lý và lưu dữ liệu ở phạm vi gần đúng, thay vì giữ tọa độ chi tiết chỉ vì kỹ thuật cho phép.

### Số chữ số tọa độ không bằng độ chính xác

~~~text
latitude  = 10.123456
longitude = 106.123456
accuracy  = 120 m
~~~

Sáu chữ số thập phân **không chứng minh độ chính xác đến vài centimet**. **Location.accuracy** là ước lượng bán kính sai số ngang do provider cung cấp, không phải lời hứa tọa độ đúng tuyệt đối. Việc chỉ làm tròn số thập phân cũng không bảo đảm ẩn danh, vì nhiều tọa độ hoặc thời điểm kết hợp vẫn có thể tiết lộ vị trí sinh hoạt.

Muốn giảm thu thập, nên ưu tiên **không lưu**, **chỉ lưu tên khu vực**, hoặc **lấy coarse ngay từ provider**, thay vì thu fine rồi tự cắt số chữ số mà không có threat model.

## 3. Model hóa lựa chọn và dữ liệu

Định nghĩa lựa chọn của người dùng tách khỏi kết quả GPS:

~~~kotlin
enum class NoteLocationChoice {
    NONE,
    APPROXIMATE,
    PRECISE
}

enum class NoteLocationPrecision {
    APPROXIMATE,
    PRECISE
}

data class NoteLocationDraft(
    val latitude: Double,
    val longitude: Double,
    val precision: NoteLocationPrecision,
    val accuracyMeters: Float?,
    val capturedAtMillis: Long,
    val source: String = "DEVICE_ONE_SHOT"
)
~~~

**NONE** không cần NoteLocationDraft: giá trị null là không có vị trí. Đừng dùng **(0.0, 0.0)** làm placeholder: đây là một tọa độ có thật trên Trái Đất.

| Trường | Mục đích |
|---|---|
| latitude/longitude | Dữ liệu tọa độ đã được user đồng ý gắn |
| precision | Người dùng chọn mức gần đúng hay chính xác |
| accuracyMeters | Sai số đo được, có thể không có |
| capturedAtMillis | Lúc provider đo vị trí, không phải lúc note được lưu |
| source | Thiết bị một lần, địa điểm nhập tay hoặc loại nguồn riêng |
| accountId/workspaceId/noteId | Ranh giới sở hữu và phân quyền |

Nếu nhu cầu chỉ là **tên thành phố/quận**, chọn một model **PlaceLabel** riêng không cần lưu lat/lon. Người dùng có thể nhập thủ công “Công viên gần nhà” mà app không cần bất kỳ location permission nào.

### Một snapshot không phải hành trình

Location gắn vào ghi chú là một snapshot; nó không yêu cầu phát stream vị trí hoặc liên tục cập nhật khi thiết bị di chuyển. Nếu user muốn đổi, thực hiện **một thao tác thay thế** có preview và xác nhận rõ ràng.

## 4. Android Manifest: chỉ khai báo quyền tính năng dùng

Nếu app hỗ trợ cả hai lựa chọn gần đúng và chính xác, có thể khai báo:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application
        android:name=".NotesApplication">
        <!-- Components cần thiết -->
    </application>
</manifest>
~~~

**Đây là fragment minh họa**, không phải Manifest hoàn chỉnh. Nếu sản phẩm chỉ cung cấp “Gắn khu vực gần đúng”, **không cần khai ACCESS_FINE_LOCATION**. Nếu người dùng chỉ gõ địa điểm, có thể không cần cả hai.

**Không thêm ACCESS_BACKGROUND_LOCATION** chỉ vì app có WorkManager upload. WorkManager có thể đồng bộ tọa độ **đã được user gắn trước**, không cần quyền truy cập location sensor khi app không ở foreground.

### Quyền tối thiểu theo tính năng

| Hành động | Quyền cần | Nếu thiếu quyền |
|---|---|---|
| Không gắn | Không | Lưu note bình thường |
| Nhập nhãn thủ công | Không | Tiếp tục nhập |
| Gần đúng | ACCESS_COARSE_LOCATION | Nhập tay hoặc bỏ qua |
| Chính xác | ACCESS_FINE_LOCATION **và** ACCESS_COARSE_LOCATION | Nếu chỉ có coarse, xin user chấp nhận fallback |
| Theo dõi vị trí nền liên tục | Không thuộc bài này | Cần đánh giá use case/quyền/chính sách riêng |

Đối với một thao tác chủ động trên màn hình ghi chú, nên hỏi đúng lúc nhấn **Gắn vị trí**, không yêu cầu toàn bộ permission khi người dùng mở app lần đầu.

## 5. Android 12+ cho phép chỉ cấp Approximate

**Android 12 / API 31+** cho phép người dùng chọn **Approximate** ngay cả khi ứng dụng yêu cầu vị trí **Precise**. Vì thế khi muốn FINE phải **request FINE và COARSE trong cùng một runtime request**. Trên một số bản Android 12, xin **FINE riêng** có thể bị hệ thống bỏ qua.

| User chọn trong system dialog | FINE | COARSE | App nên làm |
|---|---|---|---|
| Precise | Được cấp | Được cấp | Có thể lấy precise một lần |
| Approximate | Không | Được cấp | Thông báo và xin đồng ý dùng gần đúng |
| Deny | Không | Không | Lưu không vị trí/nhập tay |
| Only this time | Theo mức Precise/Approximate | Theo kết quả | Không giả định grant tồn tại mãi |

**Không tự động dùng approximate nếu user chọn chính xác trong app mà system chỉ cấp coarse.** Trước khi gắn, giải thích và cho user quyết định: dùng gần đúng, thử lại hoặc bỏ qua.

~~~text
Bạn chọn: Điểm chính xác
Android cho phép: Vị trí gần đúng

Bạn muốn gắn một khu vực gần đúng thay thế?
[ Dùng gần đúng ] [ Thử lại ] [ Không gắn ]
~~~

Nếu user hạ quyền từ Precise xuống Approximate trong **Android Settings**, Android 12+ có thể **restart process**. Bản nháp note phải được phục hồi theo cách không tự đính tọa độ fine từng được lấy nhưng chưa xác nhận. Quyền có thể được cấp một lần, hết hạn hoặc bị auto-reset; luôn kiểm lại khi dùng.

### Rationale không phải cơ chế tự động ép quyền

**shouldShowRequestPermissionRationale(false)** chưa có nghĩa là từ chối vĩnh viễn; ở lần đầu chưa xin cũng có thể false. Không dùng giá trị này làm lý do tự mở App Settings liên tục. Nếu user từ chối, cho họ sử dụng tính năng ghi chú không cần vị trí.

## 6. Luồng quyết định với ba phạm vi

~~~mermaid
flowchart TD
    START["User bấm Gắn vị trí"] --> CHOICE{"Chọn mức"}
    CHOICE -->|Không| NONE["Không lưu tọa độ"]
    CHOICE -->|Nhập tay| MANUAL["Nhập tên địa điểm"]
    CHOICE -->|Gần đúng| COARSE["Kiểm/xin COARSE"]
    CHOICE -->|Chính xác| BOTH["Kiểm/xin FINE + COARSE"]
    BOTH --> GRANT{"Được cấp quyền nào?"}
    GRANT -->|FINE| PRECISE["Lấy fix precise một lần"]
    GRANT -->|Chỉ COARSE| ASK["Hỏi đồng ý dùng gần đúng"]
    GRANT -->|Không có| NONE
    ASK -->|Đồng ý| APPROX["Lấy fix coarse một lần"]
    ASK -->|Từ chối| NONE
    COARSE --> APPROX
    PRECISE --> PREVIEW["Xem trước + sai số"]
    APPROX --> PREVIEW
    PREVIEW --> SAVE{"User xác nhận Lưu?"}
    SAVE -->|Có| ROOM["Lưu Room + outbox theo account"]
    SAVE -->|Không| NONE
~~~

**Quy tắc:** ứng dụng đề nghị mức lấy dữ liệu, Android quyết định mức cấp tối đa, **người dùng quyết định có gắn dữ liệu vào từng ghi chú hay không**.

| Nhãn | Giải thích |
|---|---|
| Không gắn | Không thu/lưu tọa độ cho note |
| Gần đúng | Chỉ cần khu vực, ít chi tiết hơn |
| Chính xác | Cố gắng có fix chi tiết hơn, không hứa sai số |
| Nhập tay | Nhãn địa điểm, không dùng vị trí thiết bị |
| Đổi vị trí | Thay snapshot sau preview |
| Xóa vị trí | Xóa metadata vị trí và đồng bộ thao tác xóa |

**Không gọi “chính xác tuyệt đối”** hoặc hứa độ chính xác đến 1 m. Độ chính xác có thể phụ thuộc quyền được cấp, vị trí thiết bị, tín hiệu và provider.

## 7. Jetpack Compose xin quyền đúng với lựa chọn của user

Khi người dùng chọn **Gần đúng**, chỉ yêu cầu **ACCESS_COARSE_LOCATION**. Khi chọn **Chính xác**, cần **FINE và COARSE trong cùng một request**, nhất là Android 12+. Không gọi permission launcher từ thân Composable lúc recomposition.

~~~kotlin
fun hasCoarseLocation(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

fun hasFineLocation(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
~~~

Một Composable định tuyến kết quả quyền theo trạng thái **được cấp thực tế**:

~~~kotlin
@Composable
fun NoteLocationPermissionActions(
    onApproximateAllowed: () -> Unit,
    onPreciseAllowed: () -> Unit,
    onPreciseFellBackToApproximate: () -> Unit,
    onDenied: () -> Unit
) {
    val context = LocalContext.current

    val coarseLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted || hasCoarseLocation(context)) {
                onApproximateAllowed()
            } else {
                onDenied()
            }
        }

    val preciseLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestMultiplePermissions()
        ) { grants ->
            val fineGranted =
                grants[Manifest.permission.ACCESS_FINE_LOCATION] ==
                    true || hasFineLocation(context)

            val coarseGranted =
                grants[Manifest.permission.ACCESS_COARSE_LOCATION] ==
                    true || hasCoarseLocation(context)

            when {
                fineGranted -> onPreciseAllowed()
                coarseGranted ->
                    onPreciseFellBackToApproximate()
                else -> onDenied()
            }
        }

    Column {
        Button(
            onClick = {
                if (
                    hasCoarseLocation(context) ||
                    hasFineLocation(context)
                ) {
                    onApproximateAllowed()
                } else {
                    coarseLauncher.launch(
                        Manifest.permission.ACCESS_COARSE_LOCATION
                    )
                }
            }
        ) {
            Text("Gắn khu vực gần đúng")
        }

        Button(
            onClick = {
                if (hasFineLocation(context)) {
                    onPreciseAllowed()
                } else {
                    preciseLauncher.launch(
                        arrayOf(
                            Manifest.permission.ACCESS_FINE_LOCATION,
                            Manifest.permission.ACCESS_COARSE_LOCATION
                        )
                    )
                }
            }
        ) {
            Text("Gắn điểm chính xác")
        }
    }
}
~~~

**Các callback không đồng nghĩa tự gắn vị trí**. Nếu system chỉ cấp coarse khi user chọn precise, **onPreciseFellBackToApproximate** phải hiện hộp xác nhận: dùng gần đúng, thử lại hoặc không gắn. Nếu FINE đã được cấp nhưng user chọn gần đúng, **onApproximateAllowed** phải khiến provider trả coarse chứ không được lưu một fix fine.

**Imports:** Android Manifest, ContextCompat, PackageManager, rememberLauncherForActivityResult, ActivityResultContracts, Compose Foundation/Material3, LocalContext. Snippet chỉ xử lý quyền; lấy location và ghi note sẽ qua repository/ViewModel.

### Không dùng một Boolean granted đã cache lâu dài

Permission có thể bị thu hồi trong Settings, auto-reset hoặc hết hiệu lực nếu được cấp **Only this time**. Ngay trước khi gọi provider, tầng location source phải kiểm quyền lại. Nếu có race giữa check và call, xử lý **SecurityException** an toàn.

### Không có vị trí hoặc nhập tay

~~~kotlin
@Composable
fun NoLocationActions(
    onClear: () -> Unit,
    onManualPlace: () -> Unit
) {
    Row {
        TextButton(onClick = onClear) {
            Text("Không gắn")
        }
        TextButton(onClick = onManualPlace) {
            Text("Nhập địa điểm")
        }
    }
}
~~~

Hai hành động này không xin location permission. Nếu note đã có một tọa độ, onClear phải xóa dữ liệu đúng phạm vi, không chỉ ẩn nhãn ngoài UI trong khi Room/outbox còn giữ metadata.

## 8. Lấy một vị trí bằng Fused Location Provider

**FusedLocationProviderClient** từ Google Play services kết hợp nhiều nguồn tín hiệu, cho phép yêu cầu cân bằng **độ chi tiết, mức tiêu thụ pin và tuổi fix**. Với nút **Gắn vị trí ngay**, ưu tiên **getCurrentLocation(CurrentLocationRequest, CancellationToken)** thay vì bắt đầu stream requestLocationUpdates không cần thiết.

Những import chính:

~~~kotlin
import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import androidx.core.content.ContextCompat
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.tasks.await
~~~

Interface giúp có thể thay provider hoặc dùng fake khi kiểm thử:

~~~kotlin
interface OneShotLocationSource {
    suspend fun current(
        precision: NoteLocationPrecision
    ): Location?
}
~~~

Implementation:

~~~kotlin
class FusedOneShotLocationSource(
    private val appContext: Context,
    private val client: FusedLocationProviderClient
) : OneShotLocationSource {

    @OptIn(ExperimentalCoroutinesApi::class)
    @SuppressLint("MissingPermission")
    override suspend fun current(
        precision: NoteLocationPrecision
    ): Location? {
        val fine = hasFineLocation(appContext)
        val coarse = hasCoarseLocation(appContext)

        when (precision) {
            NoteLocationPrecision.PRECISE ->
                check(fine) {
                    "Không có quyền precise location"
                }

            NoteLocationPrecision.APPROXIMATE ->
                check(coarse || fine) {
                    "Không có quyền coarse location"
                }
        }

        val request =
            CurrentLocationRequest.Builder()
                .setGranularity(
                    if (
                        precision ==
                            NoteLocationPrecision.APPROXIMATE
                    ) {
                        Granularity.GRANULARITY_COARSE
                    } else {
                        Granularity.GRANULARITY_FINE
                    }
                )
                .setPriority(
                    if (
                        precision ==
                            NoteLocationPrecision.APPROXIMATE
                    ) {
                        Priority.PRIORITY_BALANCED_POWER_ACCURACY
                    } else {
                        Priority.PRIORITY_HIGH_ACCURACY
                    }
                )
                .setMaxUpdateAgeMillis(0L)
                .setDurationMillis(15_000L)
                .build()

        val cancellation = CancellationTokenSource()
        val task = client.getCurrentLocation(
            request,
            cancellation.token
        )

        return task.await(cancellation)
    }
}
~~~

**Lưu ý về dependency:** cần **play-services-location** và **kotlinx-coroutines-play-services** (đúng phiên bản dự án). Overload **Task.await(CancellationTokenSource)** kết nối cancellation hai chiều khi source là **chính source** đã đưa cho Task; ở một số phiên bản cần opt-in ExperimentalCoroutinesApi.

**GRANULARITY_COARSE** yêu cầu vị trí gần đúng kể cả khi app có FINE; **GRANULARITY_FINE** chỉ dùng sau khi kiểm FINE và khi user chọn điểm chính xác. **PRIORITY_HIGH_ACCURACY** chỉ yêu cầu provider ưu tiên chất lượng, không cam kết sai số vài mét.

**setMaxUpdateAgeMillis(0)** không nhận một fix cũ từ cache; nó có thể khiến request khó có kết quả khi tín hiệu yếu. **setDurationMillis(15_000)** là giá trị minh họa, không phải thời gian bảo đảm; kết quả có thể null. Đừng gọi liên tục khi thất bại mà không có tác động của người dùng.

### Không có Google Play services?

API trên phụ thuộc Google Play services. Nếu sản phẩm hỗ trợ thiết bị không có GMS, adapter dùng **LocationManager/LocationManagerCompat** là phương án thay thế. Compose và ViewModel phụ thuộc interface OneShotLocationSource, không phụ thuộc một implementation cụ thể.

## 9. getCurrentLocation và lastLocation

| API | Lợi thế | Rủi ro |
|---|---|---|
| **lastLocation** | Nhanh, ít pin vì dùng cache | Có thể null, cũ hoặc ở vị trí khác |
| **getCurrentLocation** | Cố lấy fix mới theo age/priority/granularity | Chờ, null hoặc tốn pin hơn |
| **requestLocationUpdates** | Thích hợp theo dõi liên tục thật sự cần | Dễ quên unregister, tốn pin, vượt mục đích |

Với nút **Gắn vị trí hiện tại**, getCurrentLocation thường tốt hơn đọc cache mù. Nếu UX có lựa chọn **“Dùng vị trí được biết gần đây”**, cần giới hạn tuổi fix và cho user xác nhận rằng đó không hẳn là vị trí hiện tại.

### Kiểm tuổi fix bằng đồng hồ monotonic

~~~kotlin
fun locationAgeMillis(
    location: Location,
    nowElapsedRealtimeNanos: Long
): Long {
    val elapsed =
        nowElapsedRealtimeNanos -
            location.elapsedRealtimeNanos

    return (elapsed / 1_000_000L)
        .coerceAtLeast(0L)
}
~~~

Đầu vào **nowElapsedRealtimeNanos** có thể lấy bằng **SystemClock.elapsedRealtimeNanos()**. Đây là một đồng hồ monotonic trên thiết bị; không lệ thuộc hoàn toàn vào ngày giờ thiết bị do user chỉnh. **Độ tuổi phù hợp không bảo đảm sai số nhỏ**; đánh giá cả tuổi và accuracy.

## 10. Kết quả location phải qua kiểm tra chất lượng

~~~kotlin
sealed interface LocationCaptureResult {
    data class Ready(
        val draft: NoteLocationDraft
    ) : LocationCaptureResult

    data object PermissionMissing : LocationCaptureResult
    data object NoFix : LocationCaptureResult
    data object PoorAccuracy : LocationCaptureResult
    data object ProviderUnavailable : LocationCaptureResult

    data class Failed(
        val reasonCode: String
    ) : LocationCaptureResult
}
~~~

Một hàm validate cơ bản:

~~~kotlin
fun isUsableLocation(
    location: Location,
    maxAccuracyMeters: Float
): Boolean {
    val lat = location.latitude
    val lon = location.longitude

    if (!lat.isFinite() || !lon.isFinite()) {
        return false
    }

    if (lat !in -90.0..90.0) return false
    if (lon !in -180.0..180.0) return false
    if (!location.hasAccuracy()) return false

    val accuracy = location.accuracy
    if (!accuracy.isFinite() || accuracy < 0f) {
        return false
    }

    return accuracy <= maxAccuracyMeters
}
~~~

**Ngưỡng là chính sách sản phẩm**. Điểm hẹn có thể đặt ngưỡng sai số theo nhu cầu, còn địa điểm tham quan chỉ cần một khu vực. **Không khẳng định độ chính xác trên từng mét vì có sáu chữ số tọa độ**. Khi Location.hasAccuracy=false, không biến sai số thành 0.

### Khi fix không đạt

Hiển thị **“Không xác định được vị trí phù hợp”**, sai số nếu có, và các nút **Thử lại / Dùng gần đúng / Nhập tay / Không gắn**. Đừng tự lấy vị trí cũ để ghi note khi user đang muốn “hiện tại”.

## 11. Xử lý permission revoke, null fix và location services bị tắt

| Trường hợp | Hành vi |
|---|---|
| Deny COARSE | Không gọi provider; lưu note không vị trí |
| User chọn precise, Android chỉ cấp coarse | Hỏi dùng approximate, không auto-attach |
| Thiết bị tắt Location services | Hiện hướng dẫn tùy chọn; không tự bật |
| getCurrentLocation null | Có lỗi lấy fix; thử lại khi user muốn |
| Fix cũ/accuracy lớn | Hiện thông tin và lựa chọn khác |
| Coroutine bị hủy | Không ghi draft từ callback về muộn |
| SecurityException sau revoke | Báo thiếu quyền, giữ note |
| Không có GMS | Adapter khác hoặc nhập địa điểm |
| User chọn NONE khi request đang chạy | Hủy/từ chối kết quả, không commit |
| App chuyển background | Không biến hành động one-shot thành location tracking nền |

**Không mở Settings liên tục** chỉ vì provider tắt. Có thể hiển thị nút do user chủ động nhấn hoặc dùng **SettingsClient** để đề nghị bật location services khi thật sự cần theo contract của Google Play services.

**Không được diễn giải permission còn được cấp như một lệnh tiếp tục lấy location**. Khi user bỏ chọn gắn vị trí, ViewModel cần invalidation/cancellation cho request đang chờ để kết quả muộn không làm ghi chú có vị trí trở lại.

## 12. Từ location fix sang dữ liệu gắn vào ghi chú

Một kết quả **Location** của Android chứa thông tin do provider trả; **NoteLocationDraft** là dữ liệu ứng dụng quyết định giữ theo lựa chọn của user. Chuyển đổi ở một tầng rõ ràng:

~~~kotlin
fun Location.toNoteLocationDraft(
    precision: NoteLocationPrecision
): NoteLocationDraft {
    return NoteLocationDraft(
        latitude = latitude,
        longitude = longitude,
        precision = precision,
        accuracyMeters =
            if (hasAccuracy()) accuracy else null,
        capturedAtMillis = time,
        source = "DEVICE_ONE_SHOT"
    )
}
~~~

Đoạn này giả định **đã kiểm quyền, request đúng granularity và fix đạt quy tắc chất lượng**. Không chỉ gọi hàm chuyển đổi để suy ra dữ liệu thực sự gần đúng: nếu nguồn bất ngờ trả dữ liệu chi tiết hơn lựa chọn, phải đảm bảo privacy ở location source và khi chuyển đổi. Với user chọn Approximate, **không lưu một precise fix ở cache** rồi chỉ đổi enum thành APPROXIMATE.

### Phạm vi vùng quan trọng hơn số thập phân

Một tọa độ coarse có thể đủ để gắn khu vực. Tọa độ fine cho phép suy đoán địa điểm đến chi tiết hơn, và khi nhiều note có timestamp có thể tạo một lịch sử chuyển động. **accuracyMeters** diễn đạt sai số đo, nhưng không thể biến một dữ liệu nhạy cảm thành không nhạy cảm. Nếu use case chỉ muốn nhãn khu vực, hãy cân nhắc **lưu địa danh thay vì lat/lon**, đặc biệt khi note sẽ được chia sẻ.

### Thời gian nào cần lưu?

- **Location.time** thể hiện thời gian fix theo đồng hồ UTC thiết bị/provider.
- **Note.updatedAt** là thời gian nội dung ghi chú được sửa.
- **SyncAttempt.startedAt** là lúc Worker bắt đầu gửi outbox.
- **Server.acknowledgedAt** là lúc server xác nhận.

Không nhập nhằng bốn mốc này. Một note được đồng bộ sáng hôm sau **không có nghĩa vị trí được đo sáng hôm sau**. Nếu user cập nhật vị trí, đó là một fix mới với thời gian đo mới.

## 13. ViewModel quản lý trạng thái mà không tự xin permission

Một ViewModel theo dõi quá trình:

~~~kotlin
sealed interface NoteLocationUiState {
    data object NoLocation : NoteLocationUiState
    data object RequestingPermission : NoteLocationUiState

    data class Loading(
        val precision: NoteLocationPrecision
    ) : NoteLocationUiState

    data class Preview(
        val draft: NoteLocationDraft
    ) : NoteLocationUiState

    data object NeedsApproximateConfirmation :
        NoteLocationUiState

    data class Problem(
        val messageCode: String
    ) : NoteLocationUiState

    data object Saving : NoteLocationUiState
    data object Saved : NoteLocationUiState
}
~~~

**UI không cần biết FusedLocationProviderClient hay WorkManager**. Một use case dùng interface **OneShotLocationSource**, repository theo scope và một policy kiểm chất lượng.

~~~kotlin
data class NoteKey(
    val accountId: String,
    val workspaceId: String,
    val noteId: String
)

interface ActiveNoteScope {
    suspend fun isStillCurrent(key: NoteKey): Boolean
}

interface NoteLocationWriter {
    suspend fun saveLocation(
        key: NoteKey,
        draft: NoteLocationDraft
    )

    suspend fun removeLocation(
        key: NoteKey
    )
}
~~~

Mẫu ViewModel minh họa vòng đời request:

~~~kotlin
class NoteLocationViewModel(
    private val capture: OneShotLocationSource,
    private val scope: ActiveNoteScope,
    private val writer: NoteLocationWriter,
    private val key: NoteKey
) : ViewModel() {

    private val _state =
        MutableStateFlow<NoteLocationUiState>(
            NoteLocationUiState.NoLocation
        )

    val state: StateFlow<NoteLocationUiState> =
        _state.asStateFlow()

    private var activeRequest: Job? = null
    private var generation = 0L

    fun captureAfterPermission(
        precision: NoteLocationPrecision
    ) {
        activeRequest?.cancel()
        val currentGeneration = ++generation

        activeRequest = viewModelScope.launch {
            _state.value =
                NoteLocationUiState.Loading(precision)

            val location = try {
                capture.current(precision)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: SecurityException) {
                _state.value =
                    NoteLocationUiState.Problem(
                        "PERMISSION_REVOKED"
                    )
                return@launch
            } catch (_: Exception) {
                _state.value =
                    NoteLocationUiState.Problem(
                        "LOCATION_ERROR"
                    )
                return@launch
            }

            if (currentGeneration != generation) {
                return@launch
            }

            if (!scope.isStillCurrent(key)) {
                return@launch
            }

            if (location == null) {
                _state.value =
                    NoteLocationUiState.Problem("NO_FIX")
                return@launch
            }

            _state.value =
                NoteLocationUiState.Preview(
                    location.toNoteLocationDraft(
                        precision
                    )
                )
        }
    }

    fun chooseNoLocation() {
        generation++
        activeRequest?.cancel()
        _state.value = NoteLocationUiState.NoLocation
    }

    fun onPreciseOnlyCoarseGranted() {
        generation++
        activeRequest?.cancel()
        _state.value =
            NoteLocationUiState
                .NeedsApproximateConfirmation
    }
}
~~~

**Đây là mẫu quản lý request cơ bản**, chưa phải ViewModel hoàn chỉnh: phần kiểm accuracy/age, retry, save/delete, session-generation và exception cần được xử lý trong một use case. Chỉ có **Preview** nghĩa dữ liệu **chưa lưu**. Người dùng phải nhấn Xác nhận để writer chạy. Trong ví dụ, màn hình sửa note hiện hữu cần phân biệt **chưa gắn vị trí** và **yêu cầu xóa vị trí đã có**; nút chooseNoLocation chưa tự gọi writer.removeLocation.

**Bảo vệ kết quả về muộn:** generation + Job cancellation là một lớp. Trong thực tế, coroutine có thể trả kết quả ở thời điểm cạnh tranh với user logout/đổi note; repository phải check scope ngay trước commit nữa. Không cho một response cũ vượt qua account boundary chỉ vì UI đã dispose.

### StateFlow và lifecycle

ViewModel nên công bố StateFlow; Compose thu thập bằng **collectAsStateWithLifecycle()**. Nếu Activity/Composable không còn active, việc collect UI dừng không đồng nghĩa mọi I/O đã hủy, nên thao tác lấy vị trí có vòng đời/cancellation rõ để không tự tiếp tục định vị khi user bỏ màn hình.

### Permission launcher nên nằm ở UI boundary

Một ViewModel không nên giữ Activity hay tự gọi **requestPermissions()**. UI dùng ActivityResult launcher ở mục 7, sau khi được cấp thì gọi **captureAfterPermission(...)**. Khi system chỉ cấp coarse trong yêu cầu precise, UI gọi **onPreciseOnlyCoarseGranted()** và hỏi user xác nhận fallback.

## 14. Compose hiển thị preview và cho quyết định Lưu

Một màn hình có thể mô tả trạng thái vị trí:

~~~kotlin
@Composable
fun NoteLocationPanel(
    state: NoteLocationUiState,
    onConfirm: (NoteLocationDraft) -> Unit,
    onClear: () -> Unit,
    onRetry: () -> Unit,
    onAcceptApproximate: () -> Unit
) {
    Column {
        when (state) {
            NoteLocationUiState.NoLocation -> {
                Text("Ghi chú không có vị trí")
            }

            NoteLocationUiState.RequestingPermission -> {
                Text("Đang chờ quyền vị trí")
            }

            is NoteLocationUiState.Loading -> {
                CircularProgressIndicator()
                Text("Đang lấy vị trí một lần")
            }

            is NoteLocationUiState.Preview -> {
                Text(
                    if (
                        state.draft.precision ==
                            NoteLocationPrecision.APPROXIMATE
                    ) {
                        "Vị trí gần đúng"
                    } else {
                        "Vị trí chính xác"
                    }
                )

                Text("Xem trước vị trí trước khi lưu")

                val error = state.draft.accuracyMeters
                if (error != null) {
                    Text(
                        "Sai số ước tính: " +
                            error.toInt() + " m"
                    )
                }

                Button(
                    onClick = {
                        onConfirm(state.draft)
                    }
                ) {
                    Text("Gắn vào ghi chú")
                }

                TextButton(onClick = onClear) {
                    Text("Không gắn")
                }
            }

            NoteLocationUiState.NeedsApproximateConfirmation -> {
                Text(
                    "Android chỉ cho vị trí gần đúng. " +
                        "Bạn muốn dùng khu vực này?"
                )

                Button(onClick = onAcceptApproximate) {
                    Text("Dùng gần đúng")
                }

                TextButton(onClick = onClear) {
                    Text("Không gắn")
                }
            }

            is NoteLocationUiState.Problem -> {
                Text("Không xác định được vị trí phù hợp")
                Button(onClick = onRetry) {
                    Text("Thử lại")
                }
                TextButton(onClick = onClear) {
                    Text("Bỏ qua")
                }
            }

            NoteLocationUiState.Saving ->
                CircularProgressIndicator()

            NoteLocationUiState.Saved ->
                Text("Đã gắn vị trí vào ghi chú")
        }
    }
}
~~~

**Chuỗi trực tiếp nhằm minh họa luồng**; bản production phải dùng stringResource/plurals, format sai số theo locale, có accessibility labels và nút xóa khi mở note đã gắn sẵn. UI **không tự gọi location API khi recomposition**.

### Xem trước bằng bản đồ có bắt buộc không?

Không. Preview có thể là:

- **Bản đồ với marker và vùng sai số** khi app có thư viện map và user đồng ý cách hiển thị dữ liệu.
- **Tên khu vực do user chọn**, không cần gửi tọa độ cho dịch vụ bên thứ ba.
- **Nhãn “Khu vực gần đúng / Sai số ước tính...”** và nút đổi/xóa.

Dịch vụ map/geocoding có thể nhận tọa độ từ thiết bị; nếu dùng bên thứ ba, cần xem xét privacy/network/retention và báo người dùng phù hợp. **Không ép tải bản đồ online để người dùng lưu note offline**.

### Không hiển thị tọa độ thô khi không cần

Hiển thị sáu chữ số kinh/vĩ độ có thể gây hiểu nhầm về độ chính xác và làm lộ dữ liệu nhạy cảm. Với nhu cầu “Nhật ký ở quận nào”, một nhãn địa điểm rõ ràng có thể hữu ích hơn. Nếu người dùng cần chia sẻ chính xác, có thể cho preview tọa độ cụ thể bằng thao tác riêng.

## 15. Room lưu vị trí theo account và workspace

Một entity tương ứng:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = [
        "accountId",
        "workspaceId",
        "noteId"
    ]
)
data class NoteEntity(
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val locationLatitude: Double?,
    val locationLongitude: Double?,
    val locationPrecision: String?,
    val locationAccuracyMeters: Float?,
    val locationCapturedAtMillis: Long?,
    val locationSource: String?
)
~~~

Các trường location nullable cho ghi chú không gắn tọa độ. Trong database thật, nên dùng converter cho enum hoặc định nghĩa schema ổn định, đồng thời có migration khi thêm cột vào bảng notes đã tồn tại. Không chỉ thay data class rồi tự tin dữ liệu người dùng cũ sẽ được giữ; Room migration/schema export cần kiểm thử.

Một DAO cập nhật đúng scope:

~~~kotlin
@Dao
interface NoteLocationDao {
    @Query(
        """
        UPDATE notes
        SET locationLatitude = :lat,
            locationLongitude = :lon,
            locationPrecision = :precision,
            locationAccuracyMeters = :accuracy,
            locationCapturedAtMillis = :capturedAt,
            locationSource = :source
        WHERE accountId = :accountId
          AND workspaceId = :workspaceId
          AND noteId = :noteId
        """
    )
    suspend fun updateLocation(
        accountId: String,
        workspaceId: String,
        noteId: String,
        lat: Double?,
        lon: Double?,
        precision: String?,
        accuracy: Float?,
        capturedAt: Long?,
        source: String?
    ): Int
}
~~~

**Int là số hàng được cập nhật**; khi 0, có thể note không tồn tại hoặc không thuộc scope. Repository phải xác thực phiên đăng nhập và quyền WRITE để tránh một Intent ngoài app tự khai accountId rồi đổi vị trí note người khác.

### Xóa vị trí phải thực sự xóa dữ liệu

Không chỉ đặt **locationPrecision=null** nhưng giữ lat/lon:

~~~sql
UPDATE notes
SET locationLatitude = NULL,
    locationLongitude = NULL,
    locationPrecision = NULL,
    locationAccuracyMeters = NULL,
    locationCapturedAtMillis = NULL,
    locationSource = NULL
WHERE accountId = :accountId
  AND workspaceId = :workspaceId
  AND noteId = :noteId;
~~~

SQL là ý tưởng cho method DAO tương ứng; trong Room @Query cần tham số đầy đủ. Sau xóa, **không còn các trường location cũ** trong entity hoặc outbox mới. Nếu dữ liệu đã upload lên server/đã chia sẻ, xóa local **không thể bảo đảm mọi bản sao ngoài thiết bị cũng biến mất**: backend cần API cập nhật/xóa metadata, retention policy và UI phải truyền đạt giới hạn ấy.

## 16. Gắn vị trí là thao tác ghi dữ liệu có kiểm soát

Luồng chuẩn:

~~~text
User chọn mức trong UI
→ Android cấp quyền phù hợp
→ LocationSource lấy một fix
→ Use case kiểm fix, quyền và session
→ Compose preview
→ User nhấn Gắn vào ghi chú
→ Repository xác minh WRITE / owner
→ Room transaction cập nhật note + outbox
→ UI báo Đã lưu trên thiết bị
→ WorkManager đồng bộ khi có mạng
~~~

**Đừng coi việc user nhấn “Gắn vị trí” là được phép upload ngay lúc đó**: cần phân biệt lấy dữ liệu để preview với hành động lưu/xuất/chia sẻ. Nếu sản phẩm định lưu ngay khi nhấn Gắn, lời nhắc và UI phải thể hiện rõ đó là quyết định lưu, không để người dùng tưởng còn bước xác nhận khác.

### Transaction Room với outbox

Một repository có thể thực hiện:

~~~kotlin
class RoomNoteLocationWriter(
    private val database: NotesDatabase,
    private val noteDao: NoteLocationDao,
    private val outboxDao: NotesOutboxDao,
    private val session: ActiveNoteScope
) : NoteLocationWriter {

    override suspend fun saveLocation(
        key: NoteKey,
        draft: NoteLocationDraft
    ) {
        require(session.isStillCurrent(key)) {
            "Phiên tài khoản đã thay đổi"
        }

        database.withTransaction {
            val count = noteDao.updateLocation(
                accountId = key.accountId,
                workspaceId = key.workspaceId,
                noteId = key.noteId,
                lat = draft.latitude,
                lon = draft.longitude,
                precision = draft.precision.name,
                accuracy = draft.accuracyMeters,
                capturedAt = draft.capturedAtMillis,
                source = draft.source
            )

            check(count == 1) {
                "Không tìm thấy note thuộc phạm vi"
            }

            outboxDao.enqueueLocationUpdate(
                accountId = key.accountId,
                workspaceId = key.workspaceId,
                noteId = key.noteId
            )
        }
    }

    override suspend fun removeLocation(
        key: NoteKey
    ) {
        // Cùng pattern: verify session + transaction
        // xóa 6 cột location và enqueue operation.
    }
}
~~~

**NotesDatabase, NotesOutboxDao và enqueueLocationUpdate là contract minh họa**, không phải API Room có sẵn. Production cần kiểm quyền WRITE từ session/backend, policy offline, version/revision, operation ID idempotent và xử lý lỗi. Không gửi payload location tới WorkManager Data; để Worker đọc operation theo account từ Room.

**Ranh giới session:** nếu user-A logout rồi user-B login ngay khi tác vụ lưu đang chờ, repository không được lấy mutable currentAccount B để ghi vị trí A vào B. NoteKey phải gắn owner bất biến; commit phải check quyền/scope ở điểm thích hợp. Với đồng bộ remote, backend kiểm lại account/workspace/note ownership và quyền WRITE trên từng mutation.

## 17. WorkManager chỉ đồng bộ snapshot đã được người dùng lưu

**Không tự lấy lại vị trí khi mạng trở lại.** Đây là một nguyên tắc quan trọng của ứng dụng offline-first: khi user gắn vị trí cho note ở thời điểm T1, Room lưu snapshot với capturedAt=T1. WorkManager có thể upload vào T2, nhưng dữ liệu vẫn là **vị trí ở T1**.

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Compose
    participant Source as Location Provider
    participant Room as Room/Outbox
    participant WM as WorkManager
    participant API as Server
    User->>UI: Chọn vị trí gần đúng
    UI->>Source: Xin một fix coarse
    Source-->>UI: lat/lon + accuracy + capturedAt
    UI-->>User: Preview, hỏi xác nhận
    User->>UI: Lưu ghi chú
    UI->>Room: Transaction note + outbox
    Room-->>UI: Đã lưu trên thiết bị
    Note over WM: Mạng có thể chưa sẵn
    WM->>Room: Đọc operation đã xác nhận
    WM->>API: Upload snapshot đúng account/note
    API-->>WM: ACK / conflict / denied
    WM->>Room: Commit ACK/conflict
~~~

**WorkManager không cần ACCESS_BACKGROUND_LOCATION** để đọc tọa độ đã lưu trong Room. App đã không còn truy cập GPS mới ở giai đoạn upload. Nếu thiết kế đang gọi **getCurrentLocation** trong doWork của một sync worker để “cập nhật cho mới”, nó đã đổi ý nghĩa một snapshot thành tracking ở nền và cần bị loại bỏ hoặc thiết kế thành tính năng khác được đồng ý riêng.

### Mẫu Worker chỉ xử lý outbox

~~~kotlin
interface LocationSyncRepository {
    suspend fun pendingLocationOperations():
        List<String>

    suspend fun uploadOne(
        operationId: String
    )
}

class LocationSyncWorker(
    context: Context,
    parameters: WorkerParameters,
    private val repository: LocationSyncRepository
) : CoroutineWorker(context, parameters) {

    override suspend fun doWork(): Result {
        return try {
            val ids =
                repository.pendingLocationOperations()

            for (id in ids) {
                currentCoroutineContext().ensureActive()
                repository.uploadOne(id)
            }

            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            Result.retry()
        }
    }
}
~~~

**Đây là khung minh họa.** WorkManager không tự inject repository vào Worker constructor; cần WorkerFactory/Hilt. Repository thực tế phải scope operation theo account/workspace, giải quyết 401/403/conflict/429, bảo đảm operation ID idempotent, có transaction ACK và phân loại lỗi permanent vs transient. Không catch mọi lỗi rồi retry vô hạn. Một request bị cancel không tự undo việc server đã ACK.

**Nghiêm cấm đưa raw tọa độ/token vào WorkManager Data** chỉ để truyền giữa UI và Worker; WorkManager Data có giới hạn kích thước và được lưu trong database scheduling. Đưa một **opaque operationId** nếu cần, rồi đọc payload với authorization phù hợp từ Room tại thời điểm chạy.

### Khi user xóa vị trí trước khi Worker upload

Ví dụ:

~~~text
T0: User lưu note-42 có vị trí gần đúng.
T1: Outbox tạo operation ADD_LOCATION.
T2: Chưa có mạng; user mở note-42 và chọn Xóa vị trí.
T3: Room cập nhật note không vị trí và outbox mới.
T4: Mạng trở lại; Worker chạy.
~~~

Kết quả cuối trên server phải phản ánh **ý định mới nhất**, tức note-42 **không có vị trí**. Repository có thể **coalesce pending operations**, dùng revision/version và idempotency, hoặc gửi theo thứ tự có kiểm soát. **Không upload thao tác ADD_LOCATION cũ sau thao tác REMOVE_LOCATION mới rồi làm vị trí xuất hiện trở lại**.

Nếu ADD_LOCATION đã được server ACK, thao tác REMOVE_LOCATION vẫn cần API server để xóa metadata đồng bộ. Xóa trên thiết bị **không thể thu hồi ngay những bản sao đã được người khác export/chia sẻ**.

## 18. Hợp đồng API và ownership khi upload vị trí

Một API minh họa:

~~~http
PATCH /v1/workspaces/workspace-1/notes/note-42/location
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "revision-7"
Idempotency-Key: "op-842"

{
  "precision": "APPROXIMATE",
  "latitude": 10.75,
  "longitude": 106.65,
  "accuracyMeters": 1200,
  "capturedAtMillis": 1765600000000
}
~~~

**Các tọa độ và ID ở đây là dữ kiện học tập giả định**, không phải vị trí người dùng hiện tại. API thực tế phải kiểm tra:

- Principal từ token được phép **WRITE** note này trong workspace này.
- Note tồn tại, không bị xóa và thuộc scope được yêu cầu.
- Tọa độ, precision và timestamp hợp lệ, không lạm dụng dữ liệu quá chi tiết.
- Revision/If-Match nếu backend cần tránh ghi đè thay đổi đồng thời.
- Idempotency-Key để retry khi server đã commit nhưng response mất.
- Không chấp nhận accountId do client tự gửi làm bằng chứng sở hữu.

**Precision gửi kèm không tự chứng minh dữ liệu đã được coarsen**. Server không thể chỉ nhìn chuỗi APPROXIMATE rồi mặc nhiên cho rằng lat/lon là dữ liệu gần đúng. Quy ước client phải đảm bảo dữ liệu coarse từ provider và backend phải có schema/retention/validation phù hợp với policy.

### Khi server chỉ còn quyền READ

User có thể có quyền xem ghi chú nhưng không còn WRITE khi WorkManager chạy sau vài giờ. Worker phải **không gửi/sửa location trái quyền**, ghi nhận conflict/permission denied và hướng dẫn người dùng. 403 không phải IOException có thể retry mù. Offline-first không đồng nghĩa được phép bỏ qua authorization server.

### Quyền đổi giữa lúc request bay

~~~text
T0: Worker A bắt đầu gửi location update.
T1: User logout A, login B.
T2: Response của request A về.
T3: Room không được ghi ACK/payload A vào B.
~~~

Giữ **operationId + owner account/workspace bất biến**; commit ACK đúng scope và kiểm session generation khi UI hiển thị. Không dùng biến global currentAccount mutable để xác định chủ một HTTP response cũ.

## 19. Quyền riêng tư sau khi app nhận vị trí

Location là dữ liệu cá nhân có thể nhạy cảm, ngay cả khi chỉ là khu vực gần đúng. Một note chứa vị trí còn có thể được:

- Đồng bộ tới server của tài khoản.
- Đưa vào bản xuất Markdown/JSON/PDF.
- Chia sẻ qua Intent hoặc FileProvider.
- Hiển thị trong widget, notification hoặc trên màn hình khóa.
- Lưu vào backup hoặc bản sao dữ liệu giữa thiết bị.
- Gửi tới SDK phân tích, crash reporting, geocoding hoặc map nếu app không kiểm soát.

**Không cho phép Android location permission đồng nghĩa người dùng đồng ý tất cả các đường dữ liệu này.** Ứng dụng cần disclosure và kiểm soát cho những hành động riêng biệt.

### Đề xuất chính sách “privacy by default”

| Hành động | Giá trị mặc định phù hợp |
|---|---|
| Tạo note mới | **Không vị trí** |
| Lưu một vị trí do user chọn | Chỉ lưu snapshot được xác nhận |
| Chia sẻ note có tọa độ | Cho xem trước, hỏi có kèm location không |
| Xuất nhiều note | Có tùy chọn **loại bỏ vị trí** khỏi export |
| Hiển thị widget | Không hiện tọa độ nhạy cảm khi không cần |
| Notification | Thông báo “Mở ghi chú” thay vì hiển thị vị trí chính xác |
| Log/analytics | Không ghi lat/lon, provider raw result hay location history |
| Sao lưu | Chỉ backup đúng dữ liệu theo policy/tài khoản |
| Xóa vị trí | Room + outbox update, cleanup cache/preview |
| Server retention | Có chính sách xóa và dữ liệu đã chia sẻ |

### Exif của ảnh và geotag ghi chú là hai nguồn khác nhau

Người dùng có thể chọn một ảnh đã chứa **GPS EXIF**. Việc họ chọn **“Không gắn vị trí cho ghi chú”** không tự xóa metadata GPS trong ảnh gốc. Nếu app xuất/chia sẻ cả ảnh, cần đánh giá chính sách **giữ hay loại EXIF location** riêng. Đừng tuyên bố “ghi chú không chứa vị trí” trong khi attachment vẫn giữ metadata vị trí không được kiểm soát.

**Không yêu cầu đọc EXIF từ ảnh riêng tư** chỉ để điền vị trí note tự động nếu user chưa yêu cầu. Việc dùng metadata ảnh cho một mục đích mới phải minh bạch.

### Cần vị trí để hiện bản đồ?

Một app có thể hiển thị marker qua map SDK bên thứ ba, nhưng tải bản đồ có thể liên quan trao đổi tọa độ với nhà cung cấp. Nếu chỉ cần hiển thị địa danh trong note offline, app có thể dùng một nhãn khu vực hoặc hình ảnh map đã được người dùng cho phép theo policy. Không biến **bản xem trước map** thành điều kiện bắt buộc để lưu ghi chú.

### Permission downgrade không tự xóa dữ liệu đã lưu

Nếu user đã từng gắn một **precise location** rồi sau đó tắt quyền Precise trong Settings, Android chặn những lần đọc mới vượt mức quyền, nhưng **không tự xóa location snapshot đã lưu trong Room/server**. App nên cho user xem, **giảm chi tiết hoặc xóa vị trí đã lưu** qua hành động rõ ràng; không khẳng định việc đổi permission đã thu hồi mọi tọa độ lịch sử.

## 20. Battery, tính năng nền và thời gian lấy fix

### Vì sao ưu tiên một lần?

Gắn vị trí cho một note thường chỉ cần một fix. Nếu gọi **requestLocationUpdates** liên tục:

- Có thể tốn pin/GNSS hơn.
- Cần lifecycle start/stop rõ.
- Dễ thu thập những điểm người dùng không mong muốn.
- Dễ tạo location history ngoài ý nghĩa một note.

**getCurrentLocation** thường phù hợp hơn, với giới hạn duration, cancellation và UI đợi một lần. Nếu user không cần điểm thật sự mới, có thể cho họ chọn **“Dùng vị trí gần đây”** với thời gian rõ thay vì luôn ép GPS mới.

### Phân biệt WorkManager và AlarmManager

WorkManager dùng để đồng bộ ghi chú đã lưu, không phải giải pháp để định vị liên tục hoặc cam kết lấy vị trí đúng lúc cụ thể. Nếu ứng dụng có tính năng location-triggered reminders/geofencing hoặc background tracking, đó là **một bài toán khác** có permission/battery/foreground service/policy riêng.

Không tự xin ACCESS_BACKGROUND_LOCATION vì người dùng bật một nhắc lịch ghi chú. **Nhắc giờ** không cần sensor vị trí; **gắn snapshot** cũng không cần vị trí nền.

### Khi màn hình rời foreground

Một yêu cầu getCurrentLocation đang chạy nên gắn với thao tác người dùng và vòng đời phù hợp; nếu user nhấn **Bỏ qua** hoặc rời màn hình, nên cancel/invalid request theo policy. Không để một callback được gửi muộn tới ViewModel mới và tự ghi tọa độ vào note khác.

## 21. Security boundary: vị trí trong Intent/Deep Link không đáng tin

Một deep link có thể yêu cầu mở note-42 hoặc chứa tọa độ:

~~~text
https://notes.example.com/notes/note-42?lat=10.75&lon=106.65
~~~

Không coi lat/lon trong URL là **vị trí thiết bị đã được phép thu thập** hoặc là lệnh tự ghi vào note. URL, Intent extras, Clipboard và nội dung từ app khác là dữ liệu không tin cậy.

Nếu sản phẩm hỗ trợ nhập vị trí từ link:

1. Parse route, action, tọa độ và phạm vi dữ liệu bằng allowlist.
2. Kiểm latitude/longitude hữu hạn và trong khoảng hợp lệ.
3. Xác minh account/workspace và quyền WRITE note.
4. Hiển thị preview **“Vị trí từ liên kết ngoài”**, tách khỏi vị trí cảm biến thiết bị.
5. Người dùng xác nhận **nhập vào note**.
6. Backend vẫn kiểm authorization/revision.
7. Không tự coi dữ liệu gửi từ link là precise fix đã đo bằng sensor hoặc gắn source DEVICE_ONE_SHOT.

**Không tin một deep link có param isAdmin=true hoặc canEdit=true**. App có vị trí tọa độ không có nghĩa app được phép sửa note của user khác.

## 22. Trải nghiệm thân thiện với quyền từ chối và khả năng tiếp cận

Một UI tốt không phạt user vì muốn giữ riêng tư:

- Có thể lưu, sửa và đồng bộ nội dung ghi chú khi **không cấp location permission**.
- Hiển thị rõ nút **Bỏ qua** và **Nhập địa điểm**.
- Không tự bật permission dialog khi tạo note mới.
- Nếu user chỉ cấp Approximate, giải thích đây là quyền hệ thống hợp lệ, không hiển thị như một lỗi.
- Không ép cấp FINE để mở ghi chú đã có tọa độ.
- Nếu fix chính xác kém, thông báo sai số và cho quyết định thay vì báo “Đã xác định chính xác”.
- Vị trí đã gắn có thể được xóa qua một nút rõ, không bắt người dùng đi vào Settings Android để xóa dữ liệu đã lưu.
- Sử dụng stringResource/plurals, format thời gian/số theo locale.
- Có semantics và lời nhắc TalkBack rõ cho “gần đúng/chính xác” mà không chỉ phân biệt bằng màu.

### App Settings khác Location Settings

Android Settings kiểm quyền sensor cho **ứng dụng**, còn lựa chọn **không gắn vị trí cho note-42** là data preference của **một ghi chú**. User có thể cấp COARSE cho app và không gắn vị trí cho 99 note khác; đó là một trạng thái hợp lệ. Không tự “đồng bộ” hai toggle thành cùng một Boolean.

### Người dùng nhập tay không có quality từ sensor

Một tên địa điểm thủ công không nhất thiết có accuracyMeters. Nếu user chọn chính xác một điểm trên bản đồ bằng tay, phải phân biệt **điểm được user chọn** với **fix do thiết bị đo** trong trường source và UI; không gán tự động accuracyMeters=0 để “trông chính xác”.

## 23. Kiểm thử quyền bằng Kotlin thuần

Nên tách quyết định quyền thành hàm thuần có đầu vào là lựa chọn người dùng và các permission hiện được cấp. Điều này giúp test nhiều tổ hợp mà không phải thao tác trực tiếp hộp thoại hệ thống ở mọi unit test.

~~~kotlin
sealed interface LocationPermissionDecision {
    data object NoLocation : LocationPermissionDecision
    data object RequestCoarse : LocationPermissionDecision
    data object RequestFineAndCoarse :
        LocationPermissionDecision

    data object ConfirmApproximateFallback :
        LocationPermissionDecision

    data class Capture(
        val precision: NoteLocationPrecision
    ) : LocationPermissionDecision
}

fun decideLocationPermission(
    choice: NoteLocationChoice,
    coarseGranted: Boolean,
    fineGranted: Boolean
): LocationPermissionDecision =
    when (choice) {
        NoteLocationChoice.NONE ->
            LocationPermissionDecision.NoLocation

        NoteLocationChoice.APPROXIMATE ->
            if (coarseGranted || fineGranted) {
                LocationPermissionDecision.Capture(
                    NoteLocationPrecision.APPROXIMATE
                )
            } else {
                LocationPermissionDecision.RequestCoarse
            }

        NoteLocationChoice.PRECISE ->
            when {
                fineGranted ->
                    LocationPermissionDecision.Capture(
                        NoteLocationPrecision.PRECISE
                    )

                coarseGranted ->
                    LocationPermissionDecision
                        .ConfirmApproximateFallback

                else ->
                    LocationPermissionDecision
                        .RequestFineAndCoarse
            }
    }
~~~

**Hàm chỉ tính quyết định**. Nhánh RequestCoarse/RequestFineAndCoarse được UI thực hiện **khi user nhấn nút**, không kích hoạt prompt trong một vòng lặp Composable. Nếu user từ chối, UI phải tôn trọng và có fallback; không tự launch lại chỉ vì state chưa thay đổi.

Một số JUnit tests:

~~~kotlin
class LocationPermissionDecisionTest {

    @Test
    fun noneNeverNeedsPermission() {
        assertEquals(
            LocationPermissionDecision.NoLocation,
            decideLocationPermission(
                NoteLocationChoice.NONE,
                coarseGranted = false,
                fineGranted = false
            )
        )
    }

    @Test
    fun approximateStaysCoarseWhenFineExists() {
        assertEquals(
            LocationPermissionDecision.Capture(
                NoteLocationPrecision.APPROXIMATE
            ),
            decideLocationPermission(
                NoteLocationChoice.APPROXIMATE,
                coarseGranted = true,
                fineGranted = true
            )
        )
    }

    @Test
    fun preciseNeedsBothPermissionsAtRequestTime() {
        assertEquals(
            LocationPermissionDecision
                .RequestFineAndCoarse,
            decideLocationPermission(
                NoteLocationChoice.PRECISE,
                coarseGranted = false,
                fineGranted = false
            )
        )
    }

    @Test
    fun coarseOnlyRequiresUserFallbackChoice() {
        assertEquals(
            LocationPermissionDecision
                .ConfirmApproximateFallback,
            decideLocationPermission(
                NoteLocationChoice.PRECISE,
                coarseGranted = true,
                fineGranted = false
            )
        )
    }
}
~~~

**Imports:** JUnit @Test và assertEquals. Test logic này không chứng minh Android đã cấp quyền đúng; nó chỉ kiểm quyết định app. Cần instrumentation/emulator cho system dialog, bản Android và Fused location API.

### Fake OneShotLocationSource để test ViewModel

~~~kotlin
class FakeOneShotLocationSource(
    private val fix: Location?
) : OneShotLocationSource {

    val requests = mutableListOf<NoteLocationPrecision>()

    override suspend fun current(
        precision: NoteLocationPrecision
    ): Location? {
        requests += precision
        return fix
    }
}
~~~

Với fake này, kiểm chứng:

- Chọn APPROXIMATE khi FINE cũng được cấp: source chỉ nhận **APPROXIMATE**.
- User chỉ được cấp COARSE sau yêu cầu PRECISE: **không gọi source** trước khi user chấp nhận fallback.
- User chọn NONE: không gọi source, không tạo outbox location.
- Provider trả null: UI hiển thị lỗi, không tự gán 0,0.
- User bấm Bỏ qua trong lúc request pending: kết quả về muộn không tạo Preview/Saved.
- Session đổi A sang B trước commit: writer không đưa dữ liệu A vào note B.
- Đã ghi local snapshot vào Room: Worker chỉ lấy snapshot, không tự gọi location source.

**Fake không đủ để xác nhận vị trí trả từ provider thực sự là coarse**. Cần emulator/thiết bị và luồng permission đúng API, không chỉ kiểm enum.

## 24. Kiểm thử permission và location trên thiết bị

| Nhóm API | Hành vi cần kiểm |
|---|---|
| API 23–30 nếu app hỗ trợ | Foreground location, grant/deny, provider disabled |
| **API 31–32** | Approximate/Precise dialog, xin FINE+COARSE cùng lần, downgrade |
| **API 33+** | Vẫn kiểm lựa chọn approximate/precise theo target và OS hiện tại |
| Thiết bị không có GMS | LocationManager adapter hoặc nhập tay |
| Emulator có mock location | Fix/accuracy/age/cancel theo user action |

Nếu minSdk sản phẩm cao hơn, chỉ kiểm các API level thực sự được hỗ trợ. Runtime permission trước API 23 có mô hình khác; không áp một test harness hiện đại cho môi trường cũ khi không cần thiết.

### Ca downgrade trong Settings

~~~text
Given:
  Android 12+, app đang được cấp Precise.
  Người dùng mở note nhưng chưa xác nhận lưu vị trí.

When:
  User vào App Settings và tắt Use precise location.
  Android có thể khởi động lại tiến trình app.

Then:
  Nội dung nháp được phục hồi theo policy.
  Location precise chưa xác nhận không bị tự lưu.
  App kiểm lại quyền trước request mới.
  Nếu chỉ còn coarse, cho user chọn fallback rõ.
~~~

### Ca provider trả null

~~~text
Given:
  User chọn precise, FINE đã cấp.
  Dịch vụ định vị tắt hoặc chưa có fix kịp.

When:
  getCurrentLocation trả null / lỗi provider.

Then:
  Không tạo note location (0,0).
  Không khẳng định đã lấy điểm chính xác.
  UI cho Thử lại, Nhập tay hoặc Bỏ qua.
  User vẫn lưu nội dung note bình thường.
~~~

### Ca user hủy khi đang lấy

~~~text
Given:
  User chọn gần đúng, location request đang chờ.

When:
  User chọn Không gắn rồi chuyển sang note khác.
  Provider trả fix cho request cũ sau đó.

Then:
  ViewModel đã hủy Job và tăng generation.
  State không bị chuyển lại thành Preview.
  Không lưu tọa độ vào note cũ/mới.
  Không tự tạo operation location trong outbox.
~~~

### Ca kiểm sai số

Giả định ngưỡng sản phẩm cho một điểm hẹn là **100 m**:

- Fix có accuracy **25 m** và tọa độ hợp lệ: có thể được xem là đáp ứng ngưỡng (vẫn là ước tính, không hứa chính xác tuyệt đối).
- Fix có accuracy **900 m**: không đáp ứng ngưỡng điểm hẹn; UI đề nghị thử lại hoặc dùng gần đúng.
- Fix không có accuracy: không tự coi là 0 m.
- Fix có lat=91 hoặc lon=181: sai phạm vi, reject.
- Fix tuổi 90 phút mà user yêu cầu “hiện tại”: không dùng im lặng.

**Ngưỡng 100 m chỉ là giả định của bài test**, không phải con số Android cam kết hay một quy tắc cho mọi ghi chú.

## 25. Ma trận 38 ca độc lập để nghiệm thu

| Mã | Tình huống riêng | Kết quả kỳ vọng |
|---|---|---|
| G01 | Tạo note Kotlin không chọn vị trí | Không xin location permission |
| G02 | User chọn NONE | Note location null; không gọi sensor |
| G03 | User nhập tên “Công viên gần nhà” | Lưu label thủ công, không cần COARSE/FINE |
| G04 | User chọn APPROXIMATE, chưa có quyền | Chỉ xin COARSE |
| G05 | User chọn APPROXIMATE, đã có FINE | Source vẫn yêu cầu GRANULARITY_COARSE |
| G06 | User chọn PRECISE, chưa có quyền | Xin FINE+COARSE trong một runtime request |
| G07 | Chọn PRECISE, Android cấp FINE+COARSE | Có thể lấy một fix fine |
| G08 | Chọn PRECISE, Android chỉ cấp COARSE | Hỏi chấp nhận fallback, không tự lưu |
| G09 | User từ chối quyền | Lưu note bình thường, nhập tay/bỏ qua |
| G10 | User chọn Only this time | Không cache granted=true vĩnh viễn |
| G11 | User hạ FINE xuống COARSE trong Settings | Xử lý restart/process recreation và recheck |
| G12 | Android auto-reset quyền | Xin lại đúng ngữ cảnh khi user yêu cầu |
| G13 | User từ chối nhiều lần | Không lặp prompt hoặc ép mở Settings |
| G14 | App tạo nhắc giờ không có location | Không xin BACKGROUND_LOCATION |
| G15 | Thiết bị tắt Location services | Có fallback, không tự bật |
| G16 | getCurrentLocation trả null | Không dùng (0,0) làm vị trí giả |
| G17 | Fix latitude=91 | Từ chối vì sai phạm vi |
| G18 | Fix longitude=181 | Từ chối vì sai phạm vi |
| G19 | Fix chứa NaN hoặc infinity | Reject |
| G20 | Location không có accuracy | Không tự coi accuracy=0 |
| G21 | Sai số fix lớn hơn policy điểm hẹn | Không gắn nhãn precise chất lượng cao |
| G22 | lastLocation cũ 90 phút | Không gọi đó là vị trí hiện tại |
| G23 | Request pending, user chọn NONE | Cancel/invalidate, callback muộn không ghi |
| G24 | User lấy precise fix rồi hủy preview | Không đưa tọa độ vào Room/outbox |
| G25 | User xác nhận APPROXIMATE | Room lưu precision, accuracy, capturedAt |
| G26 | Note đã có location, user chọn Xóa | Tất cả metadata location bị xóa, có operation mới |
| G27 | DAO update trả 0 hàng | Không báo đã lưu, không gửi sai note |
| G28 | App offline sau khi user xác nhận | Note/outbox được lưu local, không cần mạng |
| G29 | Mạng có lại, WorkManager upload | Đọc snapshot Room, không truy cập GPS mới |
| G30 | Xóa location trước khi ADD cũ được upload | Server cuối cùng không còn location |
| G31 | Server trả 403 khi upload | Không vượt quyền, không retry mù |
| G32 | Server ACK nhưng response mất | Retry cùng idempotency key |
| G33 | Worker A đang chạy, user login B | Response A không được ghi vào B |
| G34 | User tắt Precise trong Settings sau khi đã lưu FINE | Không tự xóa dữ liệu cũ; có điều khiển xóa/giảm |
| G35 | Export note có vị trí | Có lựa chọn rõ để bỏ location khỏi file |
| G36 | Ảnh đính kèm có GPS EXIF dù note không có location | Kiểm policy ảnh/metadata riêng |
| G37 | Widget/notification hiển thị ghi chú nhạy cảm | Không lộ tọa độ không cần thiết |
| G38 | Device không có Google Play services | Adapter hoặc nhập tay |

**Mỗi hàng là một ca độc lập**, trừ chuỗi thời gian được mô tả *bên trong* chính hàng ấy. Không tự dùng permission của G07 làm dữ kiện G08, không cộng dồn các lần logout giữa G33/G34 và không suy từ G26 rằng bản sao do người khác lưu đã biến mất.

### Các ca cần ưu tiên

**G05** phát hiện lỗi khó thấy: app đã có FINE từ trước nhưng user cố ý chọn approximate; dùng một fix fine rồi đổi nhãn là sai dữ liệu. **G08** phát hiện lỗi tự ép fallback khi Android chỉ cấp COARSE. **G23** phát hiện callback vị trí về muộn sau khi user chọn NONE. **G30** phát hiện outbox ADD cũ vượt qua REMOVE mới. **G33** phát hiện location của A bị ghi nhầm vào tài khoản B. **G34** phát hiện cách giải thích sai rằng thu hồi permission sẽ tự xóa lịch sử location.

### Ma trận kiểm thử theo tầng

| Tầng | Phương pháp | Điều cần chứng minh |
|---|---|---|
| Domain pure Kotlin | JUnit | Mapping lựa chọn/permission/fallback |
| ViewModel | Fake source + Coroutine Test | Cancel, generation, Preview/NoFix |
| DAO/Room | In-memory Room instrumentation | Scope account, lưu/xóa đúng cột |
| Repository/outbox | Fake clock/session/API | Operation ID, WRITE, transaction |
| WorkManager | WorkManager testing + fake repo | Upload snapshot đã lưu, retry và không gọi GPS |
| Compose | ComposeTestRule với UiState | Quyết định user, fallback, lỗi, nút bỏ |
| Android permission | Emulator/device Settings | Approximate, Precise, downgrade/revoke |
| Backend | API authz/integration | Không WRITE trái quyền, If-Match và idempotency |
| Privacy/Export | File metadata test | Không leak location khi user bỏ chọn |

**Chưa được xem việc fake unit test pass là chứng minh accuracy trên thiết bị thật**. Quan sát điều kiện người dùng cấp quyền, provider tắt, môi trường trong nhà, quyền một lần và hệ thống tự khởi động lại app trên Android phù hợp.

## 26. Bài thực hành: gắn vị trí vào ghi chú khi offline

### Đề bài

Ứng dụng Notes có hai tài khoản độc lập:

| Tài khoản | Workspace | Quyền |
|---|---|---|
| **user-A** | workspace-1 | READ/WRITE note-42 của A |
| **user-B** | workspace-2 | READ/WRITE note-42 của B |

**Note-42 của A** có tiêu đề “Nhật ký học Android” và chưa có tọa độ. User có bốn lựa chọn: **không gắn**, **gần đúng**, **chính xác**, **nhập địa điểm bằng tay**.

Hai kết quả provider giả lập được dùng **chỉ trong những ca ghi rõ**:

| Kết quả | Latitude | Longitude | accuracyMeters | capturedAt |
|---|---:|---:|---:|---|
| **F1 — gần đúng** | 10.75 | 106.65 | 1.200 m | 18:00 |
| **F2 — chính xác** | 10.751234 | 106.651234 | 35 m | 19:30 |

**Tất cả tọa độ là dữ kiện giả định cho bài tập**, không phải dữ liệu vị trí người dùng. Quy định sản phẩm minh họa: với **điểm hẹn chính xác**, yêu cầu accuracy **không quá 100 m**; với **khu vực gần đúng**, F1 có accuracy=1.200 m được chấp nhận trong bài. Đây không phải ngưỡng bắt buộc của Android.

**Ca A, B, C, D là những nhánh độc lập**; mỗi nhánh bắt đầu với state/permission như mô tả, không cộng dồn kết quả của các nhánh trước.

### Phần A — Chọn quyền phù hợp

**A1: user-A chọn Không gắn**, note chưa có location.

1. App có cần request COARSE/FINE không?
2. Room lưu location thế nào? Có được dùng (0,0) không?
3. Nếu app đã có FINE từ phiên trước, có được tự lấy F2 khi lưu note không?

**A2: user-A chọn Khu vực gần đúng**, app đã được cấp cả COARSE lẫn FINE.

4. FusedLocationProviderClient nên nhận yêu cầu granularity nào?
5. Có nên lưu F2 có sáu chữ số tọa độ chỉ vì app có quyền FINE không?
6. Nếu F1 được chấp nhận, precision, accuracyMeters và capturedAt trong Room mang giá trị gì?
7. Khi người dùng chưa nhấn Xác nhận ở preview, có nên ghi outbox location không?

**A3: user-A chọn Điểm chính xác** trên Android 12+, chưa cấp bất kỳ location permission nào.

8. RequestPermissions cần yêu cầu những permission nào cùng một lần?
9. Nếu user chọn Approximate trong system dialog, app phải hiển thị lựa chọn gì?
10. Nếu được cấp FINE và provider trả F2, F2 có đạt ngưỡng 100 m không?
11. Nếu provider chỉ trả F1, có được báo đã xác định chính xác điểm hẹn không?

### Phần B — Thời gian, Room và đồng bộ

**B1 độc lập:** User chọn F1 từ provider lúc **18:00**, xem trước và bấm Lưu lúc **18:01**, khi điện thoại offline. WorkManager upload thành công khi mạng xuất hiện lúc **21:00**.

12. capturedAt nên ghi 18:00, 18:01 hay 21:00?
13. note.updatedAt và server.acknowledgedAt có cần giống capturedAt không?
14. Worker có được gọi lại GPS để thay F1 bằng vị trí của 21:00 không?
15. Vì sao lưu note và outbox operation cần transaction?

**B2 độc lập:** User đã lưu F1 offline nhưng chưa upload. Sau đó user chọn **Xóa vị trí** trước khi mạng xuất hiện.

16. Những trường dữ liệu vị trí trong Room phải được xử lý thế nào?
17. Outbox có thể xử lý ADD và REMOVE cũ ra sao để server cuối cùng không còn vị trí?
18. Nếu ADD đã được server ACK trước khi user chọn Xóa, hành động nào còn phải đồng bộ?

### Phần C — Hủy, đổi tài khoản và chia sẻ

**C1 độc lập:** User chọn gần đúng, request GPS đang chờ. User ngay lập tức chọn **Không gắn**; sau đó provider trả F1.

19. ViewModel có được tự chuyển sang Preview/ghi Room không?
20. Hai cơ chế nào ngăn callback muộn?
21. Nếu Activity bị recreate sau khi Android hạ permission, có nên tự gắn vị trí chưa được user xác nhận trước đó không?

**C2 độc lập:** WorkManager của user-A upload F2; user-A logout và user-B login trong lúc HTTP request đang chờ response.

22. Có thể ghi response A vào note-42 của user-B do trùng noteId không?
23. Worker/Repository cần gắn request với các khóa nào?
24. Backend phải kiểm điều gì trước khi chấp nhận PATCH location?

**D độc lập:** User đã lưu F2 chính xác trong note và đính kèm một ảnh có GPS EXIF. Sau đó user tắt quyền FINE trong Settings và muốn chia sẻ note qua email.

25. Tắt FINE có tự xóa F2 khỏi Room/server không?
26. Khi export, sản phẩm nên cho user lựa chọn nào về location?
27. Nếu bỏ location field khỏi note export mà gửi nguyên ảnh, còn rủi ro gì?
28. Nếu user xóa note location sau khi email đã được gửi, có thể xóa mọi bản sao người nhận có được không?

### Tự đối chiếu đáp án

| Câu | Hướng giải |
|---|---|
| **1–3** | Không request; Room location null, không dùng (0,0); FINE có sẵn cũng không cho phép tự gắn |
| **4–7** | **GRANULARITY_COARSE**; không giữ F2 ngoài ý định; F1 lưu APPROXIMATE, accuracy=1.200 m, capturedAt=18:00; preview chưa được xác nhận thì chưa có operation |
| **8–11** | Xin **FINE + COARSE** cùng lần; nếu chỉ COARSE, hỏi đồng ý dùng gần đúng; F2 35 m đạt ngưỡng 100 m trong đề; F1 không được gọi là điểm hẹn chính xác |
| **12–15** | capturedAt=18:00; note update và server ACK là mốc khác; Worker chỉ upload snapshot; transaction bảo đảm local update và outbox cùng bền vững |
| **16–18** | Xóa toàn bộ metadata location, ghi REMOVE/correct last-write-wins theo version; nếu ADD đã ACK cần gửi REMOVE lên server |
| **19–21** | Không; hủy Job/Task và generation check, quyền và session được kiểm lại; process recreation không được tự commit preview chưa xác nhận |
| **22–24** | Không; giữ accountId/workspaceId/noteId/operationId/owner generation; server kiểm principal có quyền WRITE tài nguyên |
| **25–28** | Permission downgrade không xóa dữ liệu cũ; export cho bỏ/kèm location; ảnh có thể còn GPS EXIF; bản sao phía người nhận không thể bị xóa bằng quyền location hay Room local |

### Chấm điểm tự học

Mỗi trong 28 câu trả lời được **1 điểm** nếu nêu đúng hành vi và lý do; tổng tối đa **28 điểm**:

- **24–28:** nắm vững luồng privacy, permission, location data và sync.
- **18–23:** đã hiểu cơ bản; nên luyện các ca downgrade/logout/remove.
- **Dưới 18:** học lại mục 5, 8, 15, 17 và kiểm thử với fake/emulator.

Đây là khung tự đánh giá gợi ý, **không phải tiêu chí đánh giá chất lượng ứng dụng thực tế**. Một bug chia sẻ tọa độ trái ý user vẫn nghiêm trọng dù đa số test pass.

### Câu hỏi mở rộng

1. Nếu note chỉ cần nhãn thành phố, có nên bỏ luôn latitude/longitude khỏi schema thay vì lưu coarse?
2. Có cách nào để app hỗ trợ địa điểm thủ công offline và không gửi địa điểm tới dịch vụ geocoding bên ngoài?
3. Nếu người dùng muốn vị trí **tại thời điểm chụp ảnh** chứ không phải vị trí hiện tại, nguồn nào phải được thỏa thuận và label source ra sao?
4. Khi chỉ quyền coarse được cấp và user đã chọn precise, tại sao tốt hơn là hỏi thay vì tự downgrade?
5. Nếu một note được chia sẻ với người khác, việc xóa location trên thiết bị sở hữu có đủ bảo đảm mọi copy bên ngoài cũng bị xóa không?

## 27. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Tạo note là tự hỏi location | Xin quyền không cần cho nhiều note | Chỉ hỏi khi user muốn gắn |
| Mặc định ghi GPS vào mọi note | Thu thập dư và rò dữ liệu | Mặc định NONE |
| Cần khu vực nhưng xin FINE | Quyền rộng hơn mục đích | COARSE hoặc nhập nhãn địa điểm |
| Xin BACKGROUND_LOCATION vì có WorkManager | Sync không cần GPS nền | Đồng bộ snapshot đã lưu trong Room |
| Chỉ xin FINE trên Android 12+ | Có hệ thống bỏ qua request | FINE+COARSE cùng lượt |
| User chọn Precise, system chỉ cấp Coarse, app tự attach | Trái ý định user | Hỏi xác nhận downgrade |
| Đã có FINE nên user chọn gần đúng vẫn lấy fine | Rò tọa độ chi tiết hơn yêu cầu | GRANULARITY_COARSE |
| Đổi precision label nhưng không giảm granularity | Tạo cảm giác bảo vệ giả | Giảm ở request/data model |
| Nhiều chữ số lat/lon = sai số thấp | Dễ khẳng định sai chất lượng fix | Dùng Location.accuracy |
| Dùng (0,0) như null | (0,0) là địa điểm có thật | Trường nullable |
| Dùng lastLocation như current mà không kiểm tuổi | Gắn địa điểm cũ | getCurrentLocation hoặc kiểm age |
| Dùng requestLocationUpdates cho một lần gắn | Hao pin, dễ bỏ quên unregister | One-shot/cancellation |
| Không giới hạn thời gian lấy fix | Spinner vô hạn | Timeout hợp lý, nhập tay/bỏ qua |
| Permission granted đồng nghĩa GPS có kết quả | Provider có thể tắt, null hoặc lỗi | Phân loại lỗi |
| Catch CancellationException rồi save | User bỏ qua nhưng callback vẫn ghi | Cancellation + generation guard |
| User chọn NONE nhưng tọa độ vẫn còn trong Room | UI không khớp dữ liệu | Xóa toàn bộ metadata |
| Ghi preview ngay trước khi user xác nhận | Lưu dữ liệu chưa được đồng ý | Commit sau hành động user |
| Kết quả A về muộn sau login B vẫn update current note | Rò chéo tài khoản | Scoped owner/operation ID |
| Worker tự lấy GPS mới khi mạng trở lại | Biến snapshot thành tracking nền | Chỉ đọc Room |
| ADD cũ upload sau REMOVE mới | Server khôi phục vị trí đã xóa | Ordering/coalescing/revision |
| Đẩy tọa độ qua WorkManager Data | Lưu PII không cần thiết | Opaque ID, payload trong Room |
| Server tin accountId do client gửi | Bypass phân quyền | Token principal + note WRITE |
| Retry đổi operationId mỗi attempt | Có thể tạo side effect lặp | Idempotent operation |
| Hạ permission là xóa vị trí lịch sử | Hiểu sai quyền Android | Xóa/giảm dữ liệu bằng thao tác riêng |
| Export luôn kèm precise location | Vô tình chia sẻ tọa độ | Preview và tùy chọn loại bỏ |
| Ảnh có GPS EXIF không được kiểm | Lộ vị trí dù note không geotag | Policy EXIF riêng |
| Log tọa độ cho analytics | Rò thông tin cá nhân | Log mã lỗi không chứa location |
| Chỉ test thiết bị đã cấp FINE | Bỏ sót Approximate, Deny, Revoke | Test Android 12+ và các trạng thái |
| Không có GMS là app không lưu được note | Khóa tính năng không liên quan | Nhập tay/adapter khác |
| Bắt buộc có bản đồ online trước khi lưu | Không phù hợp offline-first | Text preview và Room offline |

**Ba câu hỏi review:** Người dùng muốn gắn loại vị trí nào vào note này? Có cách nào thu thập ít dữ liệu hơn nhưng vẫn đáp ứng mục đích không? Nếu user thu hồi quyền hoặc xóa note, tọa độ đã được lưu/chia sẻ đi đâu và phải xử lý thế nào?

## 28. Checklist nghiệm thu

### Tính năng và UX

- [ ] Note mới mặc định không vị trí.
- [ ] Có lựa chọn rõ NONE, APPROXIMATE, PRECISE, hoặc nhãn địa điểm nhập tay.
- [ ] Không xin location permission trong màn hình không cần vị trí.
- [ ] Người dùng có quyền từ chối và vẫn lưu/sửa/đồng bộ nội dung note.
- [ ] Khi precise chỉ được coarse, UI hỏi fallback, không tự gắn.
- [ ] Sau fix có preview, sai số/loại vị trí và xác nhận lưu.
- [ ] Có hành động đổi/xóa vị trí đã gắn.
- [ ] UI không tuyên bố sai số tốt hơn provider.
- [ ] Có localization và TalkBack cho các tùy chọn độ chính xác.

### Android permissions và provider

- [ ] Manifest có COARSE khi cần approximate; chỉ thêm FINE khi có tính năng precise thực.
- [ ] Android 12+ xin FINE và COARSE cùng runtime request.
- [ ] Không xin BACKGROUND_LOCATION chỉ để gắn một lần hay đồng bộ snapshot.
- [ ] Kiểm lại quyền tại thời điểm gọi provider, xử lý SecurityException.
- [ ] Không lấy shouldShowRequestPermissionRationale=false làm kết luận từ chối vĩnh viễn.
- [ ] Không request permission trong Composable body/recomposition.
- [ ] Với lựa chọn APPROXIMATE, request GRANULARITY_COARSE kể cả khi đã cấp FINE.
- [ ] Với PRECISE, chỉ request GRANULARITY_FINE khi hiện được cấp FINE.
- [ ] Có cancellation/timeout và trạng thái khi provider null hoặc unavailable.
- [ ] Có chính sách tuổi location, accuracy và kiểm lat/lon hợp lệ.
- [ ] Không dùng (0,0) làm placeholder cho null.

### ViewModel, Room và đồng bộ

- [ ] ViewModel dùng StateFlow, phân biệt Loading/Preview/NoLocation/Problem/Saved.
- [ ] User chọn NONE hoặc rời note thì invalidate request đang chờ.
- [ ] Repository xác minh session/account/workspace và quyền WRITE.
- [ ] Room lưu location fields nullable, precision, accuracy, capturedAt và source.
- [ ] Có migration DB khi thêm cột location vào sản phẩm đang phát hành.
- [ ] Preview chưa xác nhận không ghi outbox location.
- [ ] Lưu note location và operation outbox trong transaction.
- [ ] Xóa location làm null toàn bộ metadata và ghi REMOVE operation.
- [ ] ADD/REMOVE được ordering/coalescing/versioning để không khôi phục dữ liệu cũ.
- [ ] Worker chỉ upload snapshot Room đã được xác nhận, không lấy GPS mới.
- [ ] Backend kiểm principal, quyền note, revision và idempotency.
- [ ] Response worker account A không ghi vào data account B.

### Quyền riêng tư và kiểm thử

- [ ] Khi share/export, có kiểm soát kèm hoặc bỏ vị trí.
- [ ] Đã xem xét GPS EXIF của ảnh độc lập với dữ liệu location của note.
- [ ] Không log raw lat/lon, location history hoặc token.
- [ ] Có retention/backup/cleanup cho metadata location.
- [ ] UI giải thích permission downgrade không xóa location đã lưu trước.
- [ ] Unit tests cho NONE/COARSE/FINE/fallback và fake location provider.
- [ ] Test Android 12+ với Approximate, Precise, deny và revoke.
- [ ] Test fix null, stale, invalid, accuracy kém và location service off.
- [ ] Test kết quả về muộn sau Cancel/NoLocation.
- [ ] Test Room scoped save/remove và WorkManager offline sync.
- [ ] Test đổi tài khoản giữa HTTP request/response và server 403/conflict.
- [ ] Test thiết bị không GMS hoặc đường nhập tay nếu sản phẩm hỗ trợ.

## 29. Tổng kết

**Gắn vị trí ghi chú với độ chính xác phù hợp** là một quyết định về phạm vi dữ liệu người dùng cần và đồng ý lưu, không chỉ là gọi API lấy kinh/vĩ độ. Nhiều ghi chú nên mặc định **không có vị trí**; nếu chỉ cần một khu vực, nên dùng **vị trí gần đúng** hoặc **địa điểm nhập tay**. Chỉ tính năng thực sự cần một điểm cụ thể mới có lý do đề nghị **Precise**.

Trên **Android 12+**, quyền FINE cần được request cùng COARSE trong một lượt, và người dùng vẫn có thể chỉ cấp **Approximate**. Nếu user chọn gần đúng trong app thì nên yêu cầu **GRANULARITY_COARSE ngay từ provider** ngay cả khi đã có FINE từ trước. **FINE permission, HIGH_ACCURACY priority và nhiều chữ số tọa độ không tự bảo đảm location fix chính xác**; phải xử lý null, tuổi, accuracy, provider unavailable và cancellation.

Trong kiến trúc **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, UI xin quyền đúng lúc và hiển thị preview, ViewModel điều phối request/cancel, repository kiểm session và quyết định lưu, Room giữ một snapshot với **precision/accuracy/capturedAt**, còn Worker chỉ **đồng bộ tọa độ đã được user xác nhận**. Không biến đồng bộ nền thành location tracking. Khi user xóa vị trí, outbox/backend phải bảo đảm operation cũ không khôi phục dữ liệu đã xóa.

Ngay cả khi người dùng thu hồi FINE trong Settings, **tọa độ precise từng lưu trong Room, server hoặc file xuất không tự biến mất**. Ứng dụng phải có đường xóa/giảm chi tiết dữ liệu lịch sử, kiểm thông tin vị trí trong ảnh EXIF, widget, thông báo, bản sao lưu và các bản chia sẻ. Câu hỏi thiết kế cuối cùng là: **“Ghi chú này thật sự cần khu vực hay một điểm, và người dùng có muốn giữ/chia sẻ mức thông tin ấy không?”**

### Tài liệu Android/Kotlin chính thức

- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions)
- [Android Developers — Request location access at runtime](https://developer.android.com/develop/sensors-and-location/location/permissions/runtime)
- [Android Developers — Test location workflows](https://developer.android.com/develop/sensors-and-location/location/testing)
- [Android Developers — Retrieve current and last known location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current)
- [Android Developers — Android 12 approximate location behavior](https://developer.android.com/about/versions/12/behavior-changes-all)
- [Google Play services — CurrentLocationRequest](https://developers.google.com/android/reference/com/google/android/gms/location/CurrentLocationRequest)
- [Google Play services — CurrentLocationRequest.Builder](https://developers.google.com/android/reference/com/google/android/gms/location/CurrentLocationRequest.Builder)
- [Google Play services — Granularity](https://developers.google.com/android/reference/com/google/android/gms/location/Granularity)
- [Google Play services — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient)
- [Kotlin — kotlinx-coroutines-play-services Task.await cancellation](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-play-services/kotlinx.coroutines.tasks/await.html)
- [Android Developers — LocationManagerCompat](https://developer.android.com/reference/androidx/core/location/LocationManagerCompat)
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — Minimize permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Lifecycle-aware coroutines and Flow](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Android architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Security and privacy](https://developer.android.com/privacy-and-security/security-tips)









