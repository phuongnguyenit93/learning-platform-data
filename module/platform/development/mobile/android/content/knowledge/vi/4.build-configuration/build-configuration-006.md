# Tạo product flavor dùng máy chủ giả cho sổ tay thử nghiệm

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **product flavor**, **build type** và **build variant** trong Android Gradle Plugin (AGP).
2. Tạo hai flavor `mock` và `prod` cho ứng dụng sổ tay bằng **Gradle Kotlin DSL**; cấu hình địa chỉ API thông qua `BuildConfig`.
3. Chạy một **máy chủ giả (mock server)** trên máy phát triển và kết nối từ Android Emulator tới máy chủ đó.
4. Cấu hình quyền truy cập Internet và chỉ cho phép HTTP không mã hóa trong **`mockDebug`**.
5. Chọn đúng build variant, xác minh ứng dụng gọi máy chủ giả, loại bỏ biến thể `mockRelease` và phân tích lỗi cấu hình thường gặp.
6. Giải thích tác động của flavor đối với **ViewModel, Room, WorkManager**, trải nghiệm ngoại tuyến và quá trình phát hành qua Google Play.

## 1. Bài toán của sổ tay thử nghiệm

Một nhóm đang phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**. Ứng dụng có màn hình danh sách ghi chú, chi tiết ghi chú và trạng thái đồng bộ:

- **ViewModel** nhận dữ liệu từ Repository và cung cấp trạng thái cho Compose.
- **Room** lưu ghi chú tại máy, giúp người dùng vẫn đọc và chỉnh sửa khi mất mạng.
- **WorkManager** lên lịch gửi những thay đổi chưa đồng bộ khi có kết nối thích hợp.
- Một API từ xa, giả sử có đường dẫn `GET /notes` và `POST /notes/sync`, phục vụ tải và đồng bộ ghi chú.

Trong khi API thật chưa sẵn sàng hoặc không nên bị ghi dữ liệu thử nghiệm, người phát triển muốn cho ứng dụng gọi **máy chủ giả** trả về dữ liệu kiểm soát được. Họ vẫn cần một cấu hình riêng để kiểm tra ứng dụng với API thật.

Ta sẽ tạo:

| Biến thể | Điểm kết nối | Mục đích |
| --- | --- | --- |
| `mockDebug` | `http://10.0.2.2:8080/` | Kiểm tra giao diện, tích hợp API giả trên Android Emulator. |
| `prodDebug` | `https://api.example.com/` | Gỡ lỗi với API thật khi đã thay bằng địa chỉ hợp lệ. |
| `prodRelease` | `https://api.example.com/` | Bản có thể chuẩn bị để phát hành sau khi hoàn tất kiểm thử, ký và cấu hình phân phối. |
| `mockRelease` | **Không được tạo** | Chặn đường đóng gói một bản release trỏ vào máy chủ giả. |

**Giả định của ví dụ:** module Android ứng dụng tên `app`, đang dùng tệp `app/build.gradle.kts`, các build type chuẩn `debug` và `release`, và có `namespace = "com.example.notebook"`. Tên namespace, application ID, tên module và địa chỉ sản xuất là giá trị minh họa: thay cho phù hợp với dự án của bạn. `https://api.example.com/` là địa chỉ mẫu, không có nghĩa đã tồn tại API làm việc tại đó.

### Luồng kiến trúc mong muốn

```mermaid
flowchart LR
    A["Compose UI"] --> B["ViewModel"]
    B --> C["NotesRepository"]
    C --> D["Room: nguồn dữ liệu offline"]
    C --> E["Network client"]
    W["WorkManager: đồng bộ nền"] --> C
    F["BuildConfig.API_BASE_URL"] --> E
    E --> M{"Flavor đã biên dịch"}
    M -->|"mockDebug"| G["Mock server trên máy phát triển"]
    M -->|"prodDebug / prodRelease"| H["API thực"]
```

Ứng dụng **không cần thêm nút chuyển mock/prod cho người dùng**. Địa chỉ máy chủ được chọn khi Gradle tạo build variant; Repository và ViewModel dùng cùng một giao diện mạng.

## 2. Phân biệt flavor, build type và variant

**Product flavor** là nhóm cấu hình mô tả một phiên bản sản phẩm, chẳng hạn `mock` (máy chủ giả) hoặc `prod` (máy chủ thật).

**Build type** mô tả cách xây dựng, kiểm thử hoặc phân phối bản đó. Android thường có `debug` và `release`; ví dụ debug có khả năng gỡ lỗi, còn release dùng cấu hình thích hợp cho phát hành.

**Build variant** là tổ hợp của các flavor (mỗi flavor dimension chọn một flavor) với build type.

Cụ thể:

```text
flavor dimension "backend"
    ├─ mock ──┬─ debug   → mockDebug
    │         └─ release → mockRelease (sẽ vô hiệu hóa)
    └─ prod ──┬─ debug   → prodDebug
              └─ release → prodRelease
```

Hai flavor của cùng dimension là hai lựa chọn thay thế; Gradle không ghép `mock` và `prod` thành một biến thể. Khi có nhiều dimension, số tổ hợp có thể tăng nhanh, vì vậy chỉ tạo dimension cần thiết cho bài toán.

## 3. Thêm product flavor bằng Gradle Kotlin DSL

Trong **tệp `app/build.gradle.kts`** của một dự án Android đang hoạt động, giữ các plugin, `compileSdk`, `defaultConfig`, dependencies và cấu hình Compose hiện có; bổ sung các khối sau vào cấu hình tương ứng. Đoạn mã này là **phần cần ghép vào tệp hiện có**, không phải toàn bộ nội dung tệp build.

```kotlin
android {
    // Các cấu hình hiện có của dự án:
    // namespace = "com.example.notebook"
    // defaultConfig { applicationId = "com.example.notebook" ... }
    // buildTypes { ... }

    buildFeatures {
        buildConfig = true
        // Giữ cấu hình Compose hiện có của dự án.
    }

    flavorDimensions += "backend"

    productFlavors {
        create("mock") {
            dimension = "backend"
            applicationIdSuffix = ".mock"
            versionNameSuffix = "-mock"

            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"http://10.0.2.2:8080/\""
            )
            buildConfigField("boolean", "IS_MOCK_BACKEND", "true")
        }

        create("prod") {
            dimension = "backend"

            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"https://api.example.com/\""
            )
            buildConfigField("boolean", "IS_MOCK_BACKEND", "false")
        }
    }
}

// Nằm ngoài khối android { ... } ở cấp cấu hình module.
androidComponents {
    beforeVariants(
        selector()
            .withFlavor("backend" to "mock")
            .withBuildType("release")
    ) { variantBuilder ->
        variantBuilder.enable = false
    }
}
```

### Giải thích các dòng quan trọng

| Khai báo | Vai trò |
| --- | --- |
| `flavorDimensions += "backend"` | Đặt tên dimension để phân biệt mục đích chọn server. |
| `create("mock")` / `create("prod")` | Tạo hai flavor thuộc dimension `backend`. |
| `applicationIdSuffix = ".mock"` | Cho phép bản mock có application ID khác bản prod, nhờ đó có thể cài song song và dùng sandbox dữ liệu ứng dụng riêng. |
| `versionNameSuffix = "-mock"` | Giúp nhận diện bản mock qua tên phiên bản hiển thị; không quyết định server. |
| `buildFeatures { buildConfig = true }` | Bật sinh lớp `BuildConfig` để dùng các hằng cấu hình tùy chỉnh; thiết lập cần được khai báo rõ với AGP hiện đại. |
| `buildConfigField("String", ...)` | Sinh hằng `API_BASE_URL` kiểu `String` cho từng flavor. |
| `buildConfigField("boolean", ...)` | Sinh hằng `IS_MOCK_BACKEND` kiểu `boolean`. |
| `androidComponents.beforeVariants(...).enable = false` | Ngăn AGP tạo `mockRelease` ngay từ giai đoạn lựa chọn variant. |

Trong `buildConfigField("String", ...)`, chuỗi giá trị **phải có dấu ngoặc kép của Java/Kotlin bên trong chuỗi Gradle**: `"\"http://.../\""`. Bỏ cặp dấu nháy bên trong sẽ làm mã `BuildConfig` sinh ra không hợp lệ.

Các URL đều kết thúc bằng dấu `/` để tương thích với cách ghép đường dẫn trong ví dụ và các thư viện HTTP như Retrofit. **Không đặt mật khẩu, token bí mật hoặc khóa riêng trong `BuildConfig`**: hằng này được đóng gói trong ứng dụng và có thể bị trích xuất.

### Vì sao vô hiệu hóa `mockRelease`?

Nếu chỉ tạo hai flavor và hai build type, AGP sẽ mặc định cung cấp cả `mockRelease`. Việc vô hiệu hóa bằng `androidComponents.beforeVariants` loại biến thể đó khỏi quá trình cấu hình bình thường, giúp giảm rủi ro tạo nhầm APK/AAB release trỏ tới máy chủ giả.

Quy tắc này là **một lớp bảo vệ của quy trình build**, không tự kiểm chứng rằng `prodRelease` trỏ đúng API hay đã sẵn sàng xuất bản. Pipeline phát hành vẫn cần kiểm tra cấu hình, chữ ký, dữ liệu, quyền và các bước thử nghiệm tương ứng.

## 4. Xác định địa chỉ mock server và kiểm tra từng môi trường

Ở đây, mock server chạy trên **máy phát triển**, còn ứng dụng chạy trong **Android Emulator**:

```text
Máy phát triển:
    http://127.0.0.1:8080/notes
                 ↑
                 | Android Emulator ánh xạ 10.0.2.2
                 |
Android Emulator:
    http://10.0.2.2:8080/notes
```

`10.0.2.2` là địa chỉ đặc biệt của **Android Emulator** để truy cập loopback `127.0.0.1` trên máy phát triển. Nếu trong ứng dụng emulator bạn dùng `http://localhost:8080/`, `localhost` sẽ chỉ **bản thân thiết bị ảo**, thường gây `Connection refused`.

| Nơi chạy ứng dụng | Địa chỉ cần cân nhắc |
| --- | --- |
| Android Emulator, server trên máy phát triển | `http://10.0.2.2:8080/` |
| Trình duyệt hoặc terminal ngay trên máy phát triển | `http://127.0.0.1:8080/` |
| Điện thoại Android vật lý | Không dùng `10.0.2.2`; dùng một địa chỉ máy chủ thực sự thiết bị truy cập được, hoặc thiết lập `adb reverse` và đổi endpoint cho phù hợp. |
| Bản sản xuất | Dùng URL **HTTPS** hợp lệ của API thực. |

Nếu firewall, VPN hoặc quy tắc mạng của máy phát triển chặn kết nối, `10.0.2.2` có thể vẫn không truy cập được. Hãy xác minh server hoạt động độc lập trước khi tìm lỗi ở code Kotlin.

## 5. Tạo máy chủ giả có phản hồi xác định

Để bài thực hành có thể kiểm tra được từ đầu đến cuối, ta sử dụng một máy chủ HTTP tối giản bằng **Node.js** (chỉ dùng module `node:http` đi kèm Node, không yêu cầu gói npm). Đây là **công cụ hỗ trợ thử API**, không phải thành phần phải đóng gói vào ứng dụng Android.

Tạo tệp `mock-server.mjs` trên **máy phát triển** với nội dung:

```javascript
import { createServer } from "node:http";

const notes = [
  {
    id: "n-101",
    title: "Ghi chú ngoại tuyến",
    body: "Dữ liệu demo trả về từ máy chủ giả"
  },
  {
    id: "n-102",
    title: "Kiểm tra Compose",
    body: "Kiểm tra trạng thái danh sách trong ViewModel"
  }
];

const server = createServer((request, response) => {
  response.setHeader("Content-Type", "application/json; charset=utf-8");

  if (request.method === "GET" && request.url === "/notes") {
    response.writeHead(200);
    response.end(JSON.stringify({ notes }));
    return;
  }

  if (request.method === "POST" && request.url === "/notes/sync") {
    response.writeHead(200);
    response.end(JSON.stringify({ accepted: true }));
    return;
  }

  response.writeHead(404);
  response.end(JSON.stringify({ error: "Not found" }));
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Mock API: http://127.0.0.1:8080");
});
```

Tại terminal trên máy phát triển:

```bash
node mock-server.mjs
```

Mở một terminal khác để kiểm tra:

```bash
curl http://127.0.0.1:8080/notes
```

Phản hồi kỳ vọng (trình bày xuống dòng cho dễ đọc):

```json
{
  "notes": [
    {
      "id": "n-101",
      "title": "Ghi chú ngoại tuyến",
      "body": "Dữ liệu demo trả về từ máy chủ giả"
    },
    {
      "id": "n-102",
      "title": "Kiểm tra Compose",
      "body": "Kiểm tra trạng thái danh sách trong ViewModel"
    }
  ]
}
```

Với `POST /notes/sync`, máy chủ mẫu chỉ trả `{"accepted":true}`; nó **không lưu request, không xác thực người dùng, không xử lý xung đột và không đồng bộ dữ liệu thật**. Khi muốn kiểm tra các nhánh lỗi hoặc độ trễ, bạn có thể mở rộng mock server để chủ động trả `401`, `409`, `500`, hoặc ngắt kết nối — nhưng nên dùng dữ liệu thử nghiệm, không dùng dữ liệu nhạy cảm.

## 6. Khai báo quyền Internet và cấu hình HTTP chỉ cho mockDebug

### 6.1. Quyền truy cập Internet

Trong `app/src/main/AndroidManifest.xml`, ứng dụng phải có quyền:

```xml
<uses-permission android:name="android.permission.INTERNET" />
```

Thêm khai báo này **ở bên trong thẻ `manifest` nhưng bên ngoài thẻ `application`**. Nếu dự án đã có `INTERNET`, không thêm trùng. Quyền `INTERNET` là quyền thông thường, không hiển thị hộp thoại xin quyền runtime.

### 6.2. Không mở HTTP cho toàn bộ ứng dụng

Android 9 (API 28) trở lên mặc định không cho phép kết nối **cleartext HTTP** đối với các ứng dụng target API 28 trở lên, trừ khi có cấu hình cho phép. Máy chủ giả `http://10.0.2.2:8080/` là HTTP để thực hành cục bộ. Hãy hạn chế ngoại lệ này trong **source set `mockDebug`**.

Tạo `app/src/mockDebug/AndroidManifest.xml`:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:networkSecurityConfig="@xml/mock_network_security_config" />
</manifest>
```

Tạo `app/src/mockDebug/res/xml/mock_network_security_config.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="true" />
</network-security-config>
```

**Ý nghĩa:** chỉ khi đóng gói biến thể `mockDebug`, manifest hợp nhất mới nhận thuộc tính `android:networkSecurityConfig` chỉ tới tài nguyên XML trên. `prodDebug` và `prodRelease` không nhận file từ `src/mockDebug/`. Cấu hình `base-config` trong ví dụ cho phép HTTP đối với **mọi đích** của `mockDebug`, vì vậy chỉ dùng trong thử nghiệm cục bộ và luôn loại mock release khỏi build.

Trong dự án đã có `android:networkSecurityConfig` ở manifest nguồn khác, hãy rà soát **Merged Manifest** và phối hợp các cấu hình để tránh xung đột. Không ghi đè cấu hình mạng sẵn có một cách tùy tiện. Khi cần triển khai bảo mật chi tiết hơn, có thể khai báo ngoại lệ theo domain thay cho `base-config`; XML trên được chọn để bài thực hành về emulator có một cấu hình tối giản, dễ quan sát.

**Lưu ý theo phiên bản:** Android đang ưu tiên **Network Security Configuration** để kiểm soát cleartext traffic; không nên phụ thuộc vào `android:usesCleartextTraffic` như cơ chế duy nhất về lâu dài.

## 7. Sử dụng địa chỉ của flavor trong Kotlin

Trong các mã nguồn thuộc `app/src/main/java/...` hoặc `app/src/main/kotlin/...`, cùng một lớp Kotlin có thể sử dụng giá trị `BuildConfig` khác nhau tùy biến thể được build.

```kotlin
// Thay namespace bằng namespace thực tế của module app.
import com.example.notebook.BuildConfig

data class ApiEnvironment(
    val baseUrl: String,
    val usesMockServer: Boolean
)

fun currentApiEnvironment(): ApiEnvironment =
    ApiEnvironment(
        baseUrl = BuildConfig.API_BASE_URL,
        usesMockServer = BuildConfig.IS_MOCK_BACKEND
    )
```

Nếu đang chạy `mockDebug`, `currentApiEnvironment()` trả về:

```text
baseUrl = "http://10.0.2.2:8080/"
usesMockServer = true
```

Nếu đang chạy `prodDebug` hoặc `prodRelease`, hàm trả URL HTTPS minh họa và `usesMockServer = false`.

**Quan trọng:** `BuildConfig` được sinh theo **namespace của module**, không được chọn tên import chỉ bằng `applicationIdSuffix`. Do đó, nếu ứng dụng chạy với ID `com.example.notebook.mock`, import lớp `com.example.notebook.BuildConfig` vẫn phù hợp với giả định namespace trong bài.

### Ví dụ gửi yêu cầu GET trên luồng I/O

Để tránh buộc người học cài Retrofit hoặc thư viện JSON mới chỉ để xác nhận endpoint, ví dụ này dùng API `HttpURLConnection` có sẵn trong nền tảng và chỉ trả lại **chuỗi JSON**. Trong ứng dụng thực tế, Repository có thể dùng Retrofit/OkHttp hoặc client khác và giải mã JSON thành các mô hình dữ liệu cụ thể.

```kotlin
import com.example.notebook.BuildConfig
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun fetchNotesJson(): String = withContext(Dispatchers.IO) {
    val url = URL(BuildConfig.API_BASE_URL + "notes")
    val connection = url.openConnection() as HttpURLConnection

    try {
        connection.requestMethod = "GET"
        connection.connectTimeout = 5_000
        connection.readTimeout = 5_000

        val code = connection.responseCode
        check(code in 200..299) {
            "GET /notes thất bại: HTTP $code"
        }

        connection.inputStream.bufferedReader().use { reader ->
            reader.readText()
        }
    } finally {
        connection.disconnect()
    }
}
```

Những điểm cần đọc kỹ:

- `BuildConfig.API_BASE_URL` quyết định đích mạng **tại thời điểm build**; không cần `if (BuildConfig.DEBUG)` để tự suy đoán server.
- `withContext(Dispatchers.IO)` chuyển công việc I/O chặn luồng ra khỏi main thread. Ví dụ giả định dự án đã có Kotlin Coroutines.
- `connectTimeout` và `readTimeout` tránh treo chờ vô hạn khi máy chủ không phản hồi.
- `finally { connection.disconnect() }` thu dọn kết nối kể cả khi request lỗi.
- Hàm chỉ nhận JSON để kiểm tra tích hợp; muốn hiển thị danh sách ghi chú, cần giải mã response `{"notes":[...]}` thành lớp dữ liệu tương ứng rồi cập nhật Repository/Room.

**Không gọi trực tiếp `fetchNotesJson()` trong phần thân composable**: composable có thể được thực thi lại nhiều lần khi recomposition. Hãy để ViewModel/Repository quản lý tác vụ tải dữ liệu, trạng thái tải, lỗi và vòng đời.

## 8. Đưa cấu hình flavor vào ViewModel, Room và WorkManager

Một cách tổ chức dễ bảo trì là **cấu hình URL tại nơi tạo network client**, sau đó các tầng còn lại chỉ biết một giao diện trừu tượng:

```kotlin
interface NotesRemoteDataSource {
    suspend fun fetchNotes(): List<RemoteNote>
    suspend fun syncPendingChanges(changes: List<PendingNoteChange>)
}

// Mô hình minh họa; ánh xạ JSON ↔ các kiểu này nằm ở network layer.
data class RemoteNote(
    val id: String,
    val title: String,
    val body: String
)

data class PendingNoteChange(
    val id: String,
    val title: String,
    val body: String
)
```

Cả hai flavor có thể dùng **cùng một implementation** `NotesRemoteDataSource` và chỉ thay base URL trong bước khởi tạo HTTP client. Nếu mock và prod có hợp đồng API giống nhau, phần còn lại của ứng dụng không phải biết đang kết nối ở đâu.

### Room và dữ liệu ngoại tuyến

- **Room** vẫn là nguồn dữ liệu cục bộ cho màn hình; Compose quan sát trạng thái do ViewModel phát ra.
- Khi request tới mock server thành công, Repository có thể chuyển dữ liệu trả về thành entity và lưu vào Room; UI cập nhật nhờ luồng dữ liệu từ DAO.
- Khi tắt mạng hoặc mock server bị dừng, ứng dụng nên tiếp tục cho đọc dữ liệu đã lưu; ghi chú mới có thể được đánh dấu “chưa đồng bộ”.
- Vì `applicationIdSuffix = ".mock"`, bản mock và bản prod là hai gói ứng dụng riêng, nên cơ sở dữ liệu Room theo sandbox ứng dụng cũng riêng. Đừng dùng flavor như cách di chuyển dữ liệu người dùng giữa hai bản.

### WorkManager và tính đúng đắn của đồng bộ

WorkManager có thể chạy một `CoroutineWorker` để đồng bộ ghi chú chưa gửi khi có mạng. Worker cần phụ thuộc Repository/Network client đã cấu hình theo flavor **giống phần còn lại của ứng dụng**.

Các lưu ý khi thực hành:

1. WorkManager **không tự đổi server theo thời điểm mạng trở lại**. URL đến từ cấu hình của bản ứng dụng đang chạy.
2. Một mock server trả HTTP 200 không chứng minh dữ liệu đã được lưu ở máy chủ thực: server mẫu ở mục 5 chỉ phản hồi giả.
3. Kiểm tra nhánh retry khi mất kết nối, 5xx và trường hợp 4xx cần xử lý riêng theo hợp đồng API; không nên coi mọi lỗi là thành công.
4. Kiểm tra giao diện Compose đang hiển thị dữ liệu Room đúng trong lúc offline và sau khi có dữ liệu đồng bộ mới.

Nhờ hợp đồng API thống nhất, dữ liệu mock có thể dùng để kiểm tra trạng thái màn hình (đang tải, rỗng, lỗi, có dữ liệu), kể cả khi API sản xuất chưa triển khai hoàn chỉnh.

## 9. Build và xác minh biến thể

### 9.1. Đồng bộ Gradle

Sau khi bổ sung cấu hình flavor:

1. Trong Android Studio, chọn thao tác **Sync Project with Gradle Files**.
2. Mở **Build Variants** và chọn `mockDebug` cho module ứng dụng.
3. Chạy server `node mock-server.mjs` trên máy phát triển.
4. Chạy ứng dụng trên **Android Emulator** và kích hoạt thao tác gọi `GET /notes` (chẳng hạn làm mới danh sách ghi chú).
5. Kiểm tra phần mạng, Logcat hoặc trạng thái UI: response phải có hai bản ghi `n-101` và `n-102`.

Có thể dùng Gradle Wrapper trên Windows từ thư mục gốc của một dự án có module `app`:

```powershell
.\gradlew.bat :app:assembleMockDebug
.\gradlew.bat :app:assembleProdDebug
.\gradlew.bat :app:assembleProdRelease
```

Trên macOS/Linux:

```bash
./gradlew :app:assembleMockDebug
./gradlew :app:assembleProdDebug
./gradlew :app:assembleProdRelease
```

Đây là các **lệnh hướng dẫn để người học chạy trong dự án Android của họ**; kết quả còn phụ thuộc phiên bản AGP/Gradle, Android SDK, dependency, chữ ký và cấu hình hiện có. Bản `prodRelease` xây dựng thành công cũng **chưa đồng nghĩa đã sẵn sàng phát hành qua Google Play**.

### 9.2. Điều gì cần xác nhận?

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Build `mockDebug` | Có thể tạo APK debug nếu dự án cấu hình đúng. |
| Build `prodDebug` | Có thể tạo APK debug riêng, có URL sản xuất. |
| Build `prodRelease` | Có thể tạo artifact release theo cấu hình dự án, sau khi đáp ứng các yêu cầu build. |
| Tìm biến thể `mockRelease` | Không xuất hiện trong danh sách variant được AGP tạo. |
| Giá trị `BuildConfig.API_BASE_URL` của `mockDebug` | `http://10.0.2.2:8080/`. |
| Request từ emulator | `GET /notes` nhận JSON của mock server, khi server đang chạy và mạng cho phép. |
| Dừng mock server | Request bị lỗi kết nối; ứng dụng báo lỗi phù hợp và vẫn đọc được dữ liệu Room đã lưu. |
| Cài `mockDebug` và `prodDebug` | Có thể cài song song nếu application ID cuối cùng khác nhau. |

Có thể kiểm tra **Merged Manifest** cho `mockDebug` để xác nhận `INTERNET` và `android:networkSecurityConfig` được hợp nhất đúng, đồng thời mở Merged Manifest của `prodRelease` để chắc rằng ngoại lệ HTTP của `mockDebug` không bị đóng gói nhầm.

## 10. Những lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `Unresolved reference: BuildConfig` | Chưa bật sinh `BuildConfig`, import sai namespace hoặc chưa Gradle Sync | Bật `buildFeatures.buildConfig = true`, kiểm tra namespace, Sync. |
| `API_BASE_URL` không tồn tại | Trường chưa được khai báo cho flavor hoặc đang dùng lớp `BuildConfig` khác | Kiểm tra `buildConfigField` và import. |
| Lỗi biên dịch tại URL trong BuildConfig | Giá trị String chưa được bao bằng dấu ngoặc kép trong mã sinh | Dùng `"\"http://10.0.2.2:8080/\""`. |
| `Cleartext HTTP traffic not permitted` | Cấu hình mạng của `mockDebug` chưa được áp dụng | Kiểm tra vị trí `src/mockDebug/`, XML và Merged Manifest. |
| `Connection refused` | Server chưa chạy, sai cổng hoặc dùng `localhost` trong emulator | Kiểm tra server qua `curl`, port `8080` và `10.0.2.2`. |
| Request trả `404` | Sai đường dẫn/HTTP method | Ví dụ server chỉ hỗ trợ `GET /notes` và `POST /notes/sync`. |
| Trên máy thật không truy cập được `10.0.2.2` | Địa chỉ này chỉ dành cho emulator | Cấu hình địa chỉ phù hợp thiết bị thật, hoặc `adb reverse` kèm URL tương ứng. |
| Tất cả flavor đều gửi tới server giả | App đang hardcode URL ở một nơi khác | Đưa URL về nơi khởi tạo client và dùng hằng cấu hình của variant. |
| Có `mockRelease` | Quy tắc `beforeVariants` chưa được áp dụng hoặc tên dimension/flavor sai | Kiểm tra `backend`, `mock` và `release` trong selector. |
| Room không cập nhật sau khi mock API trả 200 | Mã nguồn chỉ nhận JSON mà chưa giải mã/ghi dữ liệu | Thêm bước mapping response và lưu qua DAO/Repository. |

Không khắc phục lỗi HTTP bằng cách cho phép cleartext trong mọi biến thể hoặc tắt toàn bộ kiểm tra mạng. Hãy đối chiếu đúng biến thể, manifest hợp nhất, URL và đường đi request trước.

## 11. Bài thực hành tự kiểm tra

Dùng lại ứng dụng sổ tay với hai flavor `mock` và `prod` đã giới thiệu.

**Bài A — cấu hình:** Giả sử mock server được chuyển sang cổng `9090`. Hãy thay đúng vị trí trong `build.gradle.kts` để `mockDebug` sử dụng `http://10.0.2.2:9090/` mà `prodDebug` không bị ảnh hưởng.

**Bài B — build variant:** Giải thích vì sao một dự án có hai flavor cùng dimension và hai build type thường tạo bốn biến thể trước khi lọc; xác định biến thể nào còn lại sau khi loại `mockRelease`.

**Bài C — mạng:** `curl http://127.0.0.1:8080/notes` trên máy phát triển thành công, nhưng ứng dụng emulator gọi `http://localhost:8080/notes` bị lỗi. Đâu là cách sửa?

**Bài D — dữ liệu ngoại tuyến:** Khi server giả ngừng hoạt động, giao diện vẫn phải hiển thị ghi chú đã lưu. Hãy trình bày vai trò của Room, ViewModel và WorkManager; việc đổi flavor có tự đảm bảo khả năng offline không?

**Bài E — an toàn bản phát hành:** Nếu `prodRelease` build thành công, cần xác minh thêm điều gì trước khi phát hành ứng dụng qua Google Play?

### Gợi ý đối chiếu

- **A:** Đổi `API_BASE_URL` trong flavor `mock` thành `"\"http://10.0.2.2:9090/\""`; đồng thời chạy mock server trên cổng 9090. Không sửa trường trong `prod`.
- **B:** `2 flavor × 2 build type = 4` tổ hợp. Sau khi lọc, còn `mockDebug`, `prodDebug` và `prodRelease`.
- **C:** Với Android Emulator, dùng `10.0.2.2` để kết nối loopback trên máy phát triển; `localhost` trong emulator chỉ chính emulator.
- **D:** Room lưu và phát dữ liệu offline, ViewModel điều phối trạng thái hiển thị, WorkManager yêu cầu thực thi công việc đồng bộ theo điều kiện. Flavor chỉ chọn cấu hình build/server; khả năng offline còn phụ thuộc vào cách Repository ghi/đọc Room, xử lý lỗi và hàng đợi thay đổi.
- **E:** Xác minh base URL là HTTPS API thật, không kèm cấu hình cleartext của mock; kiểm tra artifact, signing, version code, quyền, hành vi sync, kiểm thử chức năng/hiệu năng, dữ liệu người dùng và các yêu cầu phát hành hiện hành.

## 12. Tóm lược kiến thức

- **Product flavor** chọn cấu hình sản phẩm (mock hay prod); **build type** chọn cách build (debug hay release); tổ hợp là **build variant**.
- `BuildConfig.API_BASE_URL` cho phép nhiều biến thể dùng chung mã Kotlin nhưng khác địa chỉ API. Giá trị này là cấu hình đóng gói trong ứng dụng, **không phải nơi lưu bí mật**.
- Trên **Android Emulator**, `10.0.2.2` trỏ tới loopback của máy phát triển; `localhost` trỏ tới chính emulator.
- Dùng **Network Security Configuration trong `src/mockDebug/`** để giới hạn ngoại lệ HTTP cho bài thực hành, và `androidComponents.beforeVariants` để không tạo `mockRelease`.
- **Room + ViewModel + Compose** tiếp tục đảm nhận dữ liệu ngoại tuyến và hiển thị; **WorkManager** tiếp tục điều phối đồng bộ. Flavor thay đổi đích kết nối, nhưng không tự triển khai logic offline hoặc retry.
- Chỉ sử dụng máy chủ giả và dữ liệu giả cho kiểm thử; xác nhận riêng cấu hình `prodRelease` trước khi phát hành.

### Tài liệu tham khảo chính thức

- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants): product flavors, flavor dimensions, variant filtering và source sets.
- [Android Developers — Android Gradle Plugin: BuildConfig](https://developer.android.com/agents/skills/build-system/agp/agp-9-upgrade/references/buildconfig): kích hoạt BuildConfig và cách khai báo giá trị String.
- [Android Developers — VariantSelector API](https://developer.android.com/reference/tools/gradle-api/9.4/com/android/build/api/variant/VariantSelector): chọn variant theo build type/flavor.
- [Android Developers — Emulator network address space](https://developer.android.com/studio/run/emulator-networking-address): ý nghĩa của `10.0.2.2`.
- [Android Developers — Network security configuration](https://developer.android.com/privacy-and-security/security-config): cấu hình cleartext traffic và giới hạn theo môi trường.
