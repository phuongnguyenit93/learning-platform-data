# Vai trò Activity, Service, BroadcastReceiver và ContentProvider

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích trách nhiệm và vòng đời của bốn **Android application component**: **Activity**, **Service**, **BroadcastReceiver**, **ContentProvider**.
- Phân biệt bốn thành phần với **Intent, Context, process, Fragment, ViewModel, Jetpack Compose và WorkManager**.
- Thiết kế khai báo **AndroidManifest.xml**, lựa chọn **android:exported** và quyền truy cập phù hợp.
- Chọn nơi thực thi logic giao diện, công việc liên tục, xử lý broadcast và trao đổi dữ liệu bằng URI.
- Kết hợp bốn thành phần với lưu trữ ngoại tuyến và đồng bộ nền, xử lý process death, timeout và lỗi quyền.
- Đọc ví dụ Kotlin/XML và kiểm thử trên Android Emulator hoặc thiết bị thật.

## 1. Vì sao Android có bốn thành phần?

Trong phát triển ứng dụng di động **MOBILE_APPLICATION_DEVELOPMENT**, Android SDK quản lý ứng dụng theo mô hình thành phần thay vì coi ứng dụng là một hàm chạy mãi. Hệ thống có thể khởi chạy một màn hình từ launcher, chuyển ứng dụng sang nền, gửi một sự kiện hoặc cho phép hai ứng dụng trao đổi dữ liệu theo hợp đồng.

| Component | Vai trò chính | Nhu cầu tiêu biểu | Không nên dùng để |
| --- | --- | --- | --- |
| **Activity** | Điểm tương tác với người dùng; sở hữu một phần vòng đời UI | Đăng nhập, danh sách phiếu, xem chi tiết, điều hướng | Giữ dữ liệu quan trọng chỉ trong RAM hoặc chạy tác vụ mạng lâu sau khi màn hình biến mất |
| **Service** | Thành phần không có UI trực tiếp, cung cấp một công việc/khả năng theo giới hạn hệ thống | Phát media đang diễn ra, dịch vụ bound, một số công việc liên tục hợp lệ | Mặc định chạy nền vô hạn hoặc thay mọi API request |
| **BroadcastReceiver** | Nhận một broadcast và phản hồi nhanh | Sự kiện hệ thống được phép nhận, thông điệp đích danh | Thực hiện upload nhiều phút trong onReceive |
| **ContentProvider** | Giao diện truy cập dữ liệu dựa trên content URI | Đọc dữ liệu do hệ thống/ứng dụng khác cung cấp, chia sẻ ảnh/tài liệu theo quyền | Thay thế mọi repository hoặc làm dữ liệu tự động công khai |

Ứng dụng **không nhất thiết tự triển khai đủ bốn**. Một ứng dụng Compose có thể chỉ tự khai báo Activity, lưu Room và dùng WorkManager cho hàng đợi đồng bộ. Một số library có thể đóng góp component vào manifest khi được tích hợp.

### 1.1. Component, process và thread không giống nhau

Android có thể tạo hoặc kết thúc **process ứng dụng** để quản lý tài nguyên. Activity và Service mặc định thường hoạt động trong cùng process nếu không có cấu hình khác. Service **không tự động là một process khác**, cũng không tự tạo thread nền. Callback của nhiều component, chẳng hạn Activity, Service và BroadcastReceiver, thường chạy trên **main thread** trừ khi API/thiết kế xử lý khác.

Nếu dữ liệu chỉ sống trong một biến Activity hoặc một singleton, hệ thống kết thúc process có thể làm mất nó. Phiếu ngoại tuyến, hàng đợi gửi và ảnh đã lưu cần kho **bền vững** như database hoặc tệp được ứng dụng quản lý.

### 1.2. Các thành phần phối hợp như thế nào?

~~~mermaid
flowchart TD
    USER["Người dùng"] --> ACT["Activity / UI"]
    EVENT["Hệ thống hoặc ứng dụng gửi sự kiện"] --> REC["BroadcastReceiver"]
    ACT --> USE["Use case / Repository"]
    REC --> USE
    USE --> DB["Kho dữ liệu cục bộ"]
    USE --> WM["WorkManager khi thích hợp"]
    WM --> API["Máy chủ"]
    ACT --> SVC["Service khi có yêu cầu phù hợp"]
    CLIENT["App khác: ContentResolver"] --> PROV["ContentProvider có kiểm soát quyền"]
    PROV --> DB
~~~

Đây là mô hình vai trò, không có nghĩa Activity **luôn** phải dùng Service hoặc ứng dụng **luôn** cần provider. Mục tiêu là phân đúng trách nhiệm theo nhu cầu thật.

## 2. AndroidManifest.xml khai báo component

Manifest là nơi Android và công cụ build nhận thông tin về một số component, quyền và cấu hình của ứng dụng. Ví dụ một ứng dụng kiểm tra hiện trường:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.CAMERA" />

    <application
        android:label="@string/app_name"
        android:theme="@style/Theme.FieldInspection">

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <service
            android:name=".status.StatusService"
            android:exported="false" />

        <receiver
            android:name=".events.InspectionEventReceiver"
            android:exported="false" />

        <provider
            android:name=".data.InspectionProvider"
            android:authorities="com.example.fieldinspection.data"
            android:exported="false" />
    </application>
</manifest>
~~~

**Đây là ví dụ giải thích cấu trúc**, không phải manifest có thể sử dụng nguyên xi khi chưa tạo các lớp, theme và resource. Chỉ khai báo component thật sự cần. Quyền CAMERA trong manifest không đồng nghĩa người dùng đã cấp quyền khi chạy; một số luồng chọn ảnh hệ thống còn có thể không cần quyền toàn bộ thư viện.

### 2.1. exported là quyết định bảo mật

**android:exported** chỉ rõ component có thể được gọi từ ứng dụng khác theo cơ chế Android hay không. Activity làm điểm launcher cần cho phép hệ thống khởi chạy theo Intent tương ứng. Service và receiver chỉ dùng nội bộ thường có thể để **exported=false**. Provider chia sẻ cho bên ngoài phải có hợp đồng và quyền đọc/ghi rõ ràng.

Những component có intent-filter phải được khai báo exported rõ ràng trong các trường hợp phiên bản Android/target SDK yêu cầu. **Đừng bật exported=true chỉ để hết lỗi build**, vì có thể mở bề mặt truy cập từ ứng dụng khác.

Trong dự án nhiều module, manifest cuối được **ghép** từ app, source set và library. Hãy kiểm tra **Merged Manifest** của đúng build variant để biết permission hoặc component thực sự được đóng gói.

### 2.2. Fragment và composable không phải component cấp hệ thống

Fragment, composable, ViewModel, Worker hoặc repository không nằm trong nhóm bốn component này. Một Activity có thể chứa nhiều màn hình Navigation Compose; không phải thêm một khai báo Activity vào manifest cho từng màn hình UI.

## 3. Intent và Context: công cụ kết nối

**Intent** là đối tượng mô tả ý định thực hiện một hành động. Có hai dạng thường gặp:

- **Explicit intent** chỉ rõ component đích: mở Activity khác trong app, nhắm đến receiver nội bộ.
- **Implicit intent** nêu hành động/dữ liệu để hệ thống tìm handler: chọn tài liệu, chia sẻ nội dung, mở liên kết.

Ví dụ khởi chạy Activity:

~~~kotlin
val intent = Intent(this, InspectionDetailActivity::class.java).apply {
    putExtra("inspection_id", inspectionId)
}
startActivity(intent)
~~~

Activity là một loại **Context** để truy cập API ứng dụng/hệ thống. Không giữ Activity Context trong singleton hoặc repository sống rất lâu, vì nó có thể giữ tham chiếu đến Activity bị hủy. Các thao tác cần UI hợp lệ phải gắn đúng vòng đời.

**Truyền ID thay vì ảnh hoặc object quá lớn qua Intent extras.** Activity nhận ID rồi nạp từ repository. Intent có giới hạn giao dịch và dữ liệu từ app khác có thể không đáng tin, cần kiểm tra.

| Khái niệm | Cần nhớ |
| --- | --- |
| Context | Điểm truy cập tài nguyên, dịch vụ và API thuộc môi trường Android |
| Intent | Mô tả ý định/hành động và dữ liệu kèm theo |
| Activity/Service/Receiver | Component có thể được khởi chạy hoặc nhận sự kiện theo cơ chế phù hợp |
| ContentResolver | API caller dùng để làm việc với provider có quyền |

Intent chỉ rõ đích **không tự làm đầu vào an toàn**. Activity hoặc Service exported phải kiểm tra dữ liệu, URI và quyền người gọi theo yêu cầu.

## 4. Activity: màn hình và vòng đời tương tác

**Activity** là điểm giao tiếp cấp Android, thường gắn với một cửa sổ. Nó có thể xây UI bằng XML/View hoặc Compose, chuyển thao tác người dùng đến ViewModel/use case và khôi phục trạng thái khi có thay đổi cấu hình.

### 4.1. Callback vòng đời cơ bản

| Callback | Mục đích thường gặp | Lưu ý |
| --- | --- | --- |
| **onCreate** | Thiết lập UI, dependency, khôi phục trạng thái phù hợp | Có thể được gọi lại khi Activity được tạo lại |
| **onStart** | Activity trở nên nhìn thấy | Không đồng nghĩa chắc chắn là màn hình đang có focus |
| **onResume** | Activity vào trạng thái resumed | Multi-window và tương tác có các trường hợp cần xét |
| **onPause** | Activity chuyển khỏi resumed | Không làm I/O dài chặn main thread |
| **onStop** | Activity không còn hiển thị | Giải phóng tài nguyên phụ thuộc khả năng hiển thị |
| **onRestart** | Đi từ stopped sang started | Không xảy ra trong mọi luồng tạo mới |
| **onDestroy** | Dọn tài nguyên khi instance bị hủy theo vòng đời bình thường | Không bảo đảm chạy trước khi process bị hệ thống kết thúc |

~~~mermaid
flowchart TD
    C["onCreate"] --> S["onStart"]
    S --> R["onResume"]
    R --> P["onPause"]
    P --> R
    P --> ST["onStop"]
    ST --> RS["onRestart"]
    RS --> S
    ST --> D["onDestroy nếu được gọi"]
    P --> D
~~~

Sơ đồ đơn giản hóa callback và không bao quát toàn bộ trình tự của multi-window, thay đổi cấu hình và process death. Nó giúp hiểu Activity không phải nơi lưu dữ liệu vĩnh viễn.

### 4.2. Ví dụ Kotlin với ComponentActivity

~~~kotlin
package com.example.fieldinspection

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.Text

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Log.d("MainActivity", "onCreate")

        setContent {
            Text(text = "Danh sách phiếu kiểm tra")
        }
    }

    override fun onStart() {
        super.onStart()
        Log.d("MainActivity", "onStart")
    }

    override fun onStop() {
        super.onStop()
        Log.d("MainActivity", "onStop")
    }
}
~~~

Đoạn code giả định dự án đã cấu hình Jetpack Compose, dependency và theme tương ứng. Bạn có thể quan sát Logcat khi xoay thiết bị, chuyển sang ứng dụng khác và quay lại.

### 4.3. Activity recreation khác process death

Khi xoay màn hình hoặc thay đổi cấu hình, Activity có thể bị tạo lại. **ViewModel** có thể giữ trạng thái qua một số thay đổi cấu hình; **saved state** giúp giữ trạng thái UI nhỏ và có thể lưu, ví dụ tab đang chọn. Tuy nhiên, ViewModel không có bảo đảm tồn tại sau **process death**.

| Dữ liệu | Nơi giữ nên cân nhắc | Vì sao |
| --- | --- | --- |
| Vị trí cuộn, ô đang chọn, ID màn hình | Saved state phù hợp, SavedStateHandle hoặc rememberSaveable | Trạng thái UI nhỏ |
| Danh sách đang hiển thị trong một phiên UI | ViewModel kết hợp repository | Quản lý trạng thái trình bày |
| Phiếu được người dùng lưu ngoại tuyến | Room/SQLite hoặc kho bền vững tương ứng | Phải khôi phục sau process death |
| Ảnh mới chụp | Tệp do app quản lý + metadata/ID | Bitmap trong RAM không đủ |
| Trạng thái máy chủ xác nhận | Dữ liệu đã ghi nhận từ API/backend | Không suy đoán qua vòng đời UI |

**Không dồn việc lưu toàn bộ dữ liệu vào onDestroy.** Hệ điều hành có thể kết thúc process mà callback không được gọi. Lưu bản nháp tại mốc nghiệp vụ phù hợp hoặc bằng cơ chế autosave có kiểm thử.

### 4.4. Activity task, back stack và điều hướng

Android quản lý **task/back stack** của các Activity theo Intent, launch mode và cờ tương ứng. Navigation Compose hoặc Fragment navigation còn có back stack nội bộ. Không đồng nhất hai lớp điều hướng này; deep link và notification mở app cần kiểm tra hành vi Back, không tạo màn hình trùng và không làm mất biểu mẫu đang nhập.

Một ứng dụng có thể dùng **một Activity với nhiều destination** hoặc nhiều Activity khi kiến trúc yêu cầu. Số Activity không bắt buộc bằng số màn hình thiết kế.

## 5. Service: công việc không có giao diện trực tiếp

**Service** là component Android cung cấp một công việc hoặc khả năng mà không sở hữu UI trực tiếp. Nó có callback vòng đời, nhưng không phải một thread nền độc lập và vẫn chịu quản lý process.

Hai kiểu tương tác chính:

- **Started Service**: nhận yêu cầu start, thường qua **onStartCommand**; cần chủ động dừng khi hoàn tất và tuân thủ các giới hạn khởi chạy nền.
- **Bound Service**: client dùng **bindService** và làm việc với **IBinder**; cần unbind đúng vòng đời. Service có thể vừa started vừa bound nên phải xét cả hai trạng thái trước khi kết thúc.

### 5.1. Các callback thường gặp

| Callback | Ý nghĩa |
| --- | --- |
| **onCreate** | Khởi tạo instance Service |
| **onStartCommand** | Nhận lệnh start và trả chính sách restart |
| **onBind** | Trả IBinder hoặc null nếu không hỗ trợ binding |
| **onUnbind / onRebind** | Tương tác với vòng đời client binding |
| **onDestroy** | Cơ hội dọn tài nguyên trong luồng hủy bình thường |

Một Service **không có callback onDestroy bảo đảm** khi process bị hủy đột ngột. Công việc cần khôi phục phải lưu trạng thái ở kho bền vững.

### 5.2. Ví dụ Service đơn giản để quan sát vòng đời

~~~kotlin
package com.example.fieldinspection.status

import android.app.Service
import android.content.Intent
import android.os.IBinder
import android.util.Log

class StatusService : Service() {
    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        Log.d("StatusService", "Đã nhận một lệnh ngắn")
        // Demo chỉ ghi log, không làm I/O chặn main thread.
        stopSelf(startId)
        return START_NOT_STICKY
    }
}
~~~

Manifest:

~~~xml
<service
    android:name=".status.StatusService"
    android:exported="false" />
~~~

Đây là ví dụ vòng đời, **không phải mẫu đồng bộ mạng production**. Các lời gọi start Service khi ứng dụng ở nền có thể bị hạn chế theo API/target SDK. Để thực hiện một request ngắn khi người dùng đang ở màn hình, thường gọi use case/coroutine ở scope phù hợp thay vì dựng Service.

### 5.3. Foreground Service có thông báo và điều kiện riêng

**Foreground Service (FGS)** phù hợp với những công việc liên tục được người dùng nhận biết, thuộc loại và điều kiện Android cho phép. FGS cần thông báo (*notification*) phù hợp và có thể chịu yêu cầu **foreground service type, quyền, giới hạn khởi chạy từ nền và thời gian** tùy loại công việc, phiên bản hệ điều hành và target SDK.

Không nên chọn FGS chỉ để “giữ app sống mãi” hoặc né việc đồng bộ bị hoãn. Một phiên phát âm thanh/media hợp lệ có thể cần cơ chế Service/MediaSession; việc gửi một phiếu ngoại tuyến khi có mạng thường phù hợp với scheduler công việc bền vững hơn.

### 5.4. So sánh Service, WorkManager và tác vụ UI

| Công việc | Hướng nên xem xét | Lý do |
| --- | --- | --- |
| Lấy dữ liệu API ngắn khi màn hình mở | ViewModel/use case, coroutine phù hợp | Không cần Service |
| Đồng bộ phiếu chờ khi có mạng, có thể hoãn | **WorkManager** và outbox khi phù hợp | Điều kiện mạng, retry, khôi phục công việc |
| Phát media đang nghe khi chuyển app | Service + cơ chế media/notification phù hợp | Công việc liên tục với người dùng |
| Việc cần chạy đúng thời điểm đặc biệt | Cơ chế lập lịch/alarm hợp lệ theo chính sách | WorkManager không bảo đảm thời điểm chính xác |
| Giao tiếp một dịch vụ có API binding | Bound Service khi thật sự cần | Có giao thức kết nối IBinder |

**WorkManager là thư viện quản lý công việc, không phải component cấp hệ thống thứ năm.** WorkManager có thể sử dụng các cơ chế Android bên dưới, nhưng ứng dụng thường làm việc qua Worker/WorkRequest thay vì viết Service tùy tiện.

Một WorkRequest được chấp nhận **chưa có nghĩa dữ liệu đã được server xác nhận**. Trạng thái “Đã đồng bộ” phải dựa trên kết quả thực từ máy chủ.

## 6. BroadcastReceiver: nhận sự kiện và xử lý nhanh

**BroadcastReceiver** là component dùng để nhận broadcast. Callback quan trọng là **onReceive(Context, Intent)**; hệ thống có thể tạo receiver khi một sự kiện phù hợp được phát đến nó và chính sách cho phép.

### 6.1. Hai kiểu đăng ký

| Cách | Đặc điểm | Ràng buộc |
| --- | --- | --- |
| **Manifest-declared receiver** | Được khai báo trong manifest, có thể được hệ thống tạo khi broadcast phù hợp | Nhiều broadcast ngầm bị hạn chế đăng ký qua manifest trên các phiên bản Android hiện đại; cần kiểm tra riêng |
| **Context-registered receiver** | Đăng ký khi một context/component hoạt động | Phải unregister đúng vòng đời; không tự nhận khi process không tồn tại |

Không phải mọi action hệ thống đều nhận được bằng cả hai cách. Tùy phiên bản Android, chính sách broadcast, quyền và exported có thể thay đổi.

### 6.2. Ví dụ receiver nhận broadcast đích danh trong app

~~~kotlin
package com.example.fieldinspection.events

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log

class InspectionEventReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != "com.example.fieldinspection.INSPECTION_SAVED") {
            return
        }

        val id = intent.getStringExtra("inspection_id") ?: return
        Log.d("InspectionEvent", "Đã lưu phiếu: $id")
        // Xử lý ngắn; không upload file ngay trong onReceive.
    }
}
~~~

Khai báo:

~~~xml
<receiver
    android:name=".events.InspectionEventReceiver"
    android:exported="false" />
~~~

Gửi explicit broadcast từ một Context trong app:

~~~kotlin
val event = Intent(this, InspectionEventReceiver::class.java).apply {
    action = "com.example.fieldinspection.INSPECTION_SAVED"
    putExtra("inspection_id", inspectionId)
}
sendBroadcast(event)
~~~

Ví dụ giúp học cơ chế broadcast, **không có nghĩa mọi thông điệp nội bộ nên dùng BroadcastReceiver**. Cùng process, StateFlow, callback hoặc quan sát repository thường đơn giản và dễ kiểm thử hơn.

### 6.3. Vì sao onReceive không phải nơi thực thi công việc dài?

Receiver thường được gọi trên main thread và Android giới hạn thời gian xử lý broadcast. Nếu tải nhiều ảnh, chờ API chậm hoặc thực hiện I/O lớn ngay trong onReceive, ứng dụng có thể bị treo, ANR hoặc quá giới hạn nhận sự kiện.

Cách phù hợp hơn:

1. Xác minh action, dữ liệu và nguồn nếu cần.
2. Lưu hoặc chuyển ý định nghiệp vụ đến kho/scheduler phù hợp.
3. Kết thúc onReceive nhanh.

**goAsync()** giúp sử dụng PendingResult trong giới hạn thời gian của broadcast, **không** biến receiver thành một worker nền vô hạn. Công việc cần sống qua process death nên được tổ chức bằng lưu trữ bền vững và WorkManager/cơ chế thích hợp.

### 6.4. Ví dụ các sự kiện thường bị hiểu sai

**BOOT_COMPLETED:** một số app cần khôi phục cấu hình hoặc lịch sau khi thiết bị khởi động. Điều đó phải xét quyền nhận sự kiện, trạng thái tài khoản, direct boot và giới hạn nền. Không thêm receiver boot chỉ vì mong “mọi công việc sẽ chạy” nếu cơ chế quản lý công việc đã xử lý nhu cầu đó.

**CONNECTIVITY_ACTION:** không nên xem manifest receiver cho broadcast này là giải pháp chung đáng tin trên Android hiện đại. Nếu cần công việc mạng có thể hoãn, ưu tiên network constraints của WorkManager. Nếu UI cần theo dõi mạng khi đang chạy, đánh giá ConnectivityManager/NetworkCallback đúng phạm vi và vòng đời.

Mạng báo khả dụng **không** có nghĩa server đã nhận dữ liệu. Chỉ cập nhật trạng thái đồng bộ sau phản hồi phù hợp.

## 7. ContentProvider: giao diện dữ liệu qua content URI

**ContentProvider** cung cấp cách truy cập dữ liệu thông qua URI và phương thức thao tác được chuẩn hóa. Ứng dụng gọi thường dùng **ContentResolver** để truy vấn provider có quyền, kể cả provider của hệ thống hoặc app khác.

Ví dụ URI minh họa:

~~~text
content://com.example.fieldinspection.data/inspections
content://com.example.fieldinspection.data/inspections/42
~~~

- **content://** là scheme cho tài nguyên do provider cung cấp.
- **com.example.fieldinspection.data** là **authority**, nhận diện provider.
- **inspections** là đường dẫn nhóm bản ghi.
- **42** có thể là ID bản ghi theo hợp đồng của provider.

Một content URI **không tự bảo đảm dữ liệu được công khai**: exported, permission và URI grant vẫn phải được xét.

### 7.1. Provider khác Room và repository

| Thành phần | Mục đích |
| --- | --- |
| **Room/SQLite** | Lưu và truy vấn dữ liệu cục bộ |
| **Repository** | Giao diện dữ liệu theo nhu cầu nghiệp vụ |
| **ContentProvider** | Hợp đồng truy cập dữ liệu qua URI/ContentResolver, thường hữu ích khi cần tích hợp bên ngoài |
| **ContentResolver** | Client-side API truy cập provider phù hợp |
| **FileProvider** | AndroidX provider hỗ trợ chia sẻ tệp bằng content URI có quyền giới hạn |

Ứng dụng chỉ cần đọc/ghi database của chính mình **không nhất thiết phải tạo ContentProvider**. Repository có thể dùng Room trực tiếp. Chỉ thêm provider khi cần hợp đồng URI hoặc một SDK/tính năng đòi hỏi.

### 7.2. API của một ContentProvider

| API | Ý nghĩa |
| --- | --- |
| **onCreate** | Khởi tạo provider, tránh việc nặng |
| **query** | Trả kết quả dạng Cursor |
| **getType** | Cung cấp MIME type tương ứng URI |
| **insert** | Thêm dữ liệu nếu hợp đồng cho phép |
| **update** | Cập nhật theo điều kiện |
| **delete** | Xóa theo quyền và hợp đồng |

Provider có thể được hệ thống tạo **trước Application.onCreate** trong process; không giả định các singleton khởi tạo ở Application.onCreate đã sẵn sàng. Lời gọi vào provider có thể từ các thread khác nhau: cần xử lý đồng thời, phân quyền và truy vấn không chặn lâu.

### 7.3. Ví dụ đọc MediaStore qua ContentResolver

~~~kotlin
import android.content.Context
import android.provider.MediaStore

fun listImageIds(context: Context): List<Long> {
    val ids = mutableListOf<Long>()
    val uri = MediaStore.Images.Media.EXTERNAL_CONTENT_URI
    val columns = arrayOf(MediaStore.Images.Media._ID)

    context.contentResolver.query(
        uri,
        columns,
        null,
        null,
        null
    )?.use { cursor ->
        val index = cursor.getColumnIndexOrThrow(
            MediaStore.Images.Media._ID
        )
        while (cursor.moveToNext()) {
            ids += cursor.getLong(index)
        }
    }

    return ids
}
~~~

Đây là ví dụ **cú pháp query/Cursor**, không phải chỉ dẫn quét toàn bộ thư viện ảnh trong mọi ứng dụng. Kết quả phụ thuộc phiên bản Android, quyền truy cập và phạm vi media được phép. Với trường hợp người dùng chỉ chọn một vài ảnh, hãy xem **Android Photo Picker**, có thể giảm nhu cầu quyền thư viện. Tránh truy vấn lớn trên main thread.

### 7.4. FileProvider để chia sẻ ảnh có giới hạn quyền

Khi ứng dụng cần gửi ảnh chứng cứ cho một ứng dụng email, một hướng phổ biến là **AndroidX FileProvider**:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.fieldinspection.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
~~~

Tài nguyên **res/xml/file_paths.xml** có thể giới hạn tệp được chia sẻ:

~~~xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="shared_evidence"
        path="share/evidence/" />
</paths>
~~~

Ứng dụng tạo content URI từ FileProvider cho tệp trong vùng đã cấu hình, rồi cấp quyền phù hợp, ví dụ **FLAG_GRANT_READ_URI_PERMISSION**, qua Intent được dùng để chia sẻ. Trong sản phẩm có nhiều variant/applicationId, authority cần được cấu hình để **duy nhất và khớp với từng bản build**; không chép một authority cố định cho nhiều app.

**Không** xuất file:// URI chứa đường dẫn sandbox hay công bố toàn bộ thư mục dữ liệu riêng khi chỉ cần chia sẻ một ảnh. FileProvider chỉ cấp quyền trong phạm vi URI được cho phép, không biến database nội bộ thành dữ liệu công khai.

## 8. Ví dụ xuyên suốt: ứng dụng kiểm tra thiết bị ngoại tuyến

Xét ứng dụng dành cho kỹ thuật viên. Người dùng mở danh sách thiết bị, chụp ảnh, lưu phiếu khi mất mạng và để ứng dụng thử đồng bộ khi điều kiện cho phép. Phân chia trách nhiệm:

| Việc cần làm | Giải pháp | Giải thích |
| --- | --- | --- |
| Màn hình nhập phiếu và điều hướng | Activity + UI/ViewModel | Tương tác người dùng |
| Kiểm tra phiếu hợp lệ | Domain/use case | Không lệ thuộc callback vòng đời |
| Chụp hoặc chọn ảnh | Camera/Photo Picker API, Activity Result API và adapter phù hợp | Quyền và kết quả thuộc SDK/luồng UI |
| Lưu bản nháp ngoại tuyến | Repository + Room/SQLite/tệp | Bền vững qua process death |
| Gửi phiếu khi có mạng | Outbox + WorkManager nếu đáp ứng yêu cầu | Công việc có thể hoãn, retry, điều kiện mạng |
| Phản hồi broadcast cần thiết | BroadcastReceiver | Chỉ xử lý nhanh sự kiện hệ thống hợp lệ |
| Chia sẻ ảnh ra app khác | FileProvider | Content URI và quyền giới hạn |
| Cho hệ thống doanh nghiệp khác đọc dữ liệu | ContentProvider bảo vệ bằng quyền nếu thật sự cần | Giao diện URI và IPC |
| Phát audio liên tục khi người dùng chuyển app | Service/FGS phù hợp quy định | Một loại công việc liên tục có ý nghĩa người dùng |

### 8.1. Luồng lưu cục bộ và đồng bộ

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant A as Activity / ViewModel
    participant DB as Room + Outbox
    participant W as WorkManager Worker
    participant API as Backend
    U->>A: Hoàn tất phiếu khi offline
    A->>DB: Ghi phiếu và outbox trong giao dịch
    DB-->>A: Commit thành công
    A-->>U: Đã lưu trên thiết bị; chờ đồng bộ
    A->>W: Yêu cầu công việc khi phù hợp
    Note over W: Android quyết định thời điểm chạy
    W->>DB: Đọc thao tác chờ
    W->>API: Gửi kèm mã thao tác ổn định
    alt Có xác nhận
        API-->>W: Đã nhận
        W->>DB: Đánh dấu đã đồng bộ
    else Lỗi tạm hoặc mất phản hồi
        API-->>W: Lỗi hoặc không phản hồi
        W->>DB: Giữ chờ xác minh/thử lại
    end
    DB-->>A: Thông báo dữ liệu thay đổi
    A-->>U: Cập nhật trạng thái đúng thực tế
~~~

**Transactional outbox** giúp ghi thay đổi phiếu và ý định đồng bộ trong cùng giao dịch database để giảm nguy cơ “phiếu đã lưu nhưng không có tác vụ gửi”. Ảnh nằm ở hệ thống tệp cần cách quản lý tệp tạm, metadata, tham chiếu và dọn dữ liệu mồ côi riêng.

**Gửi lại an toàn:** máy chủ có thể đã ghi phiếu nhưng phản hồi bị mất. Client giữ **một mã thao tác ổn định cho cùng ý định** qua các lần thử; server phải nhận diện yêu cầu lặp để không tạo trùng dữ liệu. Không đánh dấu “Đã đồng bộ” chỉ vì WorkManager đã enqueue hoặc thiết bị báo có mạng.

### 8.2. Không nên dùng đủ bốn component cho mọi tính năng

Nếu ứng dụng không cần chia sẻ dữ liệu bằng URI cho bên ngoài, không cần tự tạo ContentProvider. Nếu không nhận broadcast hệ thống phù hợp, không cần receiver. Nếu chỉ đồng bộ hàng đợi có thể trì hoãn, có thể không cần tự viết Service. Học đủ bốn component để **chọn đúng khi có nhu cầu**, không phải để tăng số lượng file trong project.

## 9. Bảng so sánh chi tiết theo vòng đời và bảo mật

| Thuộc tính | Activity | Service | BroadcastReceiver | ContentProvider |
| --- | --- | --- | --- | --- |
| Có UI trực tiếp | Có hoặc chứa UI | Không | Không | Không |
| Điểm gọi chính | Intent, task/launcher, navigation | Start/bind theo điều kiện | Broadcast phù hợp | ContentResolver/URI |
| Callback tiêu biểu | onCreate/onResume/onStop | onCreate/onStartCommand/onBind | onReceive | query/insert/update/delete |
| Thread | UI theo main thread | Callback thường ở main thread | onReceive thường ở main thread | Có thể từ nhiều thread, cần an toàn đồng thời |
| Công việc dài | Không phù hợp nếu gắn với UI sống ngắn | Chỉ khi dùng mô hình Service hợp lệ, vẫn chịu giới hạn | Không | Không dùng làm worker |
| Dữ liệu qua process death | Không tự động | Không tự động | Không tự động | Phụ thuộc kho lưu phía sau |
| Rủi ro chia sẻ | Deep link, exported, Intent extras | Exported, binding, FGS policy | Exported, broadcast giả mạo, permission | Authority, URI grant, quyền đọc/ghi |
| Kết hợp thường gặp | ViewModel, saved state, repository | MediaSession, notification, IPC | WorkManager, repository | Room, ContentResolver, FileProvider |

**Không component nào tự biến dữ liệu trong RAM thành dữ liệu bền vững.** Luôn xét khả năng Android kết thúc process và việc khôi phục sau khởi động lại.

## 10. Bảo mật, permission và dữ liệu qua ranh giới

### 10.1. Quyền tối thiểu

- Chỉ khai báo permission ứng dụng cần, theo API và chính sách Android thực sự áp dụng.
- Xử lý quyền nhạy cảm ở thời điểm sử dụng, gồm từ chối và thu hồi.
- Không gán quyền camera hoặc vị trí chỉ vì chức năng tương lai có thể cần.
- Kiểm tra merged manifest sau khi thêm dependency; thư viện có thể đưa vào component/permission mới.
- Giữ dữ liệu nhạy cảm trong kho bảo vệ thích hợp; không ghi token vào log hay Intent broadcast công khai.

### 10.2. Bảo vệ component được export

**Activity:** kiểm tra deep link, extras, URI và điều hướng trước khi dùng dữ liệu do app khác cung cấp.

**Service:** nếu bound/exported cho client bên ngoài, xác thực quyền hoặc bảo vệ bằng permission phù hợp; không thực hiện thao tác nhạy cảm chỉ từ một chuỗi action do caller gửi.

**Receiver:** kiểm tra action, nguồn/permission khi cần; một broadcast không tự là bằng chứng xác thực. Nếu chỉ dùng nội bộ, không mở exported tùy tiện.

**Provider:** dùng authority rõ, URI path đúng hợp đồng, quyền đọc/ghi và URI grants; không nối trực tiếp chuỗi đầu vào của caller vào SQL khi tự xử lý truy vấn. Dùng câu lệnh có tham số hoặc API an toàn.

Với FileProvider, cấp đúng quyền trên URI được chia sẻ, không xuất cả sandbox.

### 10.3. Lỗi quyền phải có trải nghiệm rõ ràng

Một ứng dụng camera nên mô tả các nhánh:

1. Người dùng chưa cấp quyền hoặc API picker không cần quyền đặc biệt.
2. Được cấp quyền phù hợp và thao tác thành công.
3. Người dùng từ chối; UI giải thích và cho phương án khác nếu có.
4. Quyền bị thu hồi khi app đang ở nền; thao tác tiếp theo phải kiểm tra lại.
5. Thiết bị không có camera hoặc không đủ dung lượng; không hiển thị thông báo đã lưu ảnh.

Đây là trách nhiệm phối hợp UI, permission SDK, repository và lưu file, không phải một Service hay Receiver tự giải quyết.

## 11. Tác động của phiên bản SDK và đa nền tảng

Các quy tắc chạy nền, quyền, broadcast, foreground service type và exported thay đổi theo **Android API level** và **targetSdk**. Cần phân biệt:

| Cấu hình | Ý nghĩa |
| --- | --- |
| **compileSdk** | API được dùng để biên dịch |
| **minSdk** | Phiên bản Android thấp nhất ứng dụng tuyên bố hỗ trợ |
| **targetSdk** | Phiên bản mà ứng dụng nhắm tới, có thể làm thay đổi chính sách tương thích |
| **API level thiết bị** | Phiên bản Android thật của emulator/điện thoại đang chạy |

Biên dịch với API mới **không** làm API đó tự xuất hiện trên hệ điều hành cũ. Trước khi dùng Service hoặc receiver theo ví dụ cũ, phải kiểm tra tài liệu áp dụng cho các phiên bản và mục tiêu phát hành hiện tại.

Nếu chọn **Flutter, React Native hoặc Kotlin Multiplatform** để dùng chung phần UI/nghiệp vụ với iOS, bản Android vẫn cần manifest, lifecycle, permission, content URI và các giới hạn nền của Android SDK. Plugin/bridge native có thể tự khai báo Service, Receiver hoặc Provider; cần kiểm tra merged manifest và test Android thực.

**iOS không có bộ bốn component tương ứng một-một**. Hệ điều hành Apple có app/scene lifecycle, permission, background task và cơ chế chia sẻ tài liệu riêng. Chỉ chia sẻ logic có ý nghĩa chung; không giả định adapter iOS thực hiện giống Android.

## 12. Kiểm thử trên Android Emulator và thiết bị thật

### 12.1. Ma trận theo component

| Component | Ca thử | Điều cần quan sát |
| --- | --- | --- |
| Activity | Mở, chuyển app, trở lại, xoay, đổi ngôn ngữ | Callback, UI, không mất dữ liệu |
| Activity | Mở từ deep link hoặc notification | Điều hướng và kiểm tra đầu vào đúng |
| Service | Start/stop hoặc bind/unbind theo thiết kế | Không chặn main thread, không rò Activity |
| Service | App vào nền, cơ chế hệ thống hạn chế | Không giả định sống mãi; công việc có dữ liệu bền vững |
| Receiver | Nhận action đúng/lạ, broadcast lặp | Xử lý nhanh, không thực hiện nghiệp vụ trùng |
| Receiver | Process không sống | Kiểu đăng ký đã chọn có đúng khả năng nhận mong đợi không |
| Provider | Query URI hợp lệ hoặc không hợp lệ | Trả dữ liệu/MIME, xử lý lỗi có kiểm soát |
| Provider | Caller không đủ quyền | Không rò dữ liệu qua exported/URI grant |
| Toàn ứng dụng | Process bị hủy rồi mở lại | Bản nháp/outbox và trạng thái được khôi phục |

### 12.2. Công cụ hỗ trợ

- **Android Studio/Logcat** để theo dõi vòng đời, crash và callback.
- **Debugger** để xem trạng thái luồng và biến khi có lỗi.
- **Unit test** cho domain/use case và quy tắc trạng thái.
- **Instrumentation/UI test** trên emulator cho Activity, permission, content URI và tích hợp SDK.
- **Thiết bị thật** để kiểm tra camera, pin, giới hạn nền và các sự kiện phần cứng khó tái hiện trên emulator.

Ví dụ ADB trong môi trường debug:

~~~bash
adb devices -l

# Thay package và Activity bằng cấu hình thực tế:
adb shell am start -n com.example.fieldinspection/.MainActivity

adb logcat
~~~

Nếu có nhiều thiết bị, thêm **-s SERIAL** để nhắm đúng máy. Các thao tác force-stop, process kill, đổi mạng và wipe dữ liệu **không tương đương nhau**; mỗi kịch bản phải ghi rõ điều kiện.

### 12.3. Những thất bại nên chủ động mô phỏng

1. Mạng bị ngắt sau khi bắt đầu gửi phiếu.
2. Server đã lưu nhưng phản hồi không đến client.
3. Camera permission bị thu hồi trong Settings.
4. Database hoặc hệ thống tệp thiếu dung lượng.
5. Receiver nhận cùng một sự kiện nhiều lần.
6. Provider bị gọi bằng URI sai hoặc không đủ quyền.
7. Process bị hệ thống kết thúc sau khi bản nháp đã lưu.
8. Scheduler chưa chạy đúng thời điểm người dùng mong muốn.

Ở mỗi ca, kiểm tra **UI, kho cục bộ và backend**. App không crash là chưa đủ để khẳng định dữ liệu đúng hoặc an toàn.

## 13. Những nhầm lẫn thường gặp

**“Service luôn là thread nền.”** Không đúng: Service là component, nhiều callback mặc định chạy ở main thread. Công việc nặng cần điều phối và vẫn tuân thủ giới hạn OS.

**“Có Service thì process không bao giờ bị hủy.”** Sai: process vẫn bị quản lý và có thể bị kết thúc. Cần lưu công việc bền vững.

**“Receiver có thể upload file lâu trong onReceive.”** Không phù hợp: phải xử lý nhanh, chuyển công việc dài sang scheduler nếu cần.

**“Mọi broadcast hệ thống đều đăng ký từ manifest được.”** Sai: Android hạn chế nhiều broadcast ngầm, tùy API và target SDK.

**“ContentProvider bắt buộc cho mọi database Room.”** Sai: Room có thể được dùng nội bộ qua repository mà không tạo provider.

**“Có content URI thì dữ liệu công khai.”** Sai: phải xét exported, permission, URI grants và kiểm soát caller.

**“Fragment, ViewModel và Worker cũng là bốn Android component.”** Sai: chúng thuộc API/UI/architecture library, không phải bốn component cấp hệ thống đang học.

**“onDestroy chắc chắn được gọi để lưu phiếu.”** Sai: process có thể bị kết thúc đột ngột; lưu tại mốc nghiệp vụ và dùng kho bền vững.

**“Khai báo CAMERA trong manifest là đã có quyền.”** Sai: có thể phải xin runtime permission; một số picker có cơ chế truy cập hạn chế hơn.

**“Cho exported=true để hết lỗi build.”** Sai: có thể cho ứng dụng khác gọi component; phải kiểm soát quyền và đầu vào.

**“WorkManager enqueue xong tức là đã đồng bộ.”** Sai: chỉ đánh dấu hoàn tất sau xác nhận backend.

## 14. Bài tập thực hành

### Bài 1 — Phân công component

Ứng dụng kiểm tra thiết bị cần: (a) màn hình nhập phiếu, (b) chụp ảnh lưu ngoại tuyến, (c) đồng bộ khi có mạng, (d) phản hồi broadcast hệ thống phù hợp, (e) chia sẻ ảnh cho ứng dụng email, (f) phát audio hướng dẫn liên tục khi người dùng chuyển app.

Hãy gán mỗi yêu cầu với Activity, Service, BroadcastReceiver, ContentProvider/FileProvider hoặc repository/WorkManager. Giải thích vì sao **không cần tạo đủ bốn component**.

### Bài 2 — Khôi phục Activity

Người dùng đang nhập phiếu, xoay màn hình rồi chuyển ứng dụng. Android kết thúc process khi app ở nền. Hãy phân loại dữ liệu dành cho ViewModel, saved state và database/tệp. Vì sao onDestroy không thể là cơ chế lưu bản nháp duy nhất?

### Bài 3 — Service hay WorkManager?

So sánh hai công việc: (a) gửi hàng đợi phiếu khi có mạng, có thể hoãn; (b) phát audio đang được người dùng nghe khi app ở nền. Chọn cơ chế thích hợp, nêu yêu cầu notification/điều kiện nền khi dùng Service và mốc xác nhận dữ liệu từ server.

### Bài 4 — Receiver và bảo mật

Receiver exported=true nhận action MARK_COMPLETED cùng ID phiếu từ ứng dụng khác và lập tức đánh dấu phiếu hoàn thành. Chỉ ra các rủi ro và đề xuất cách giới hạn caller, kiểm tra dữ liệu, kiểm soát permission. Nếu cùng process cần thông báo thay đổi state, công cụ nào có thể thay broadcast?

### Bài 5 — Provider và tệp

Một app muốn chia sẻ **duy nhất ảnh người dùng chọn** với app khác, không muốn mở quyền đọc database. Bạn sẽ chọn tự xây ContentProvider hay dùng FileProvider? Mô tả authority, path, URI grant và cơ chế giảm quyền.

### Bài 6 — Đồng bộ sau khi mất phản hồi

Người dùng lưu phiếu khi offline. WorkManager được enqueue; server nhận phiếu nhưng phản hồi mất, sau đó app process chết. Vẽ luồng khôi phục, chỉ ra tác dụng của outbox và mã thao tác cố định. Khi nào UI được phép hiển thị “Đã đồng bộ”?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Activity cho UI; camera/Photo Picker qua SDK và adapter; lưu phiếu qua repository; công việc chờ có thể dùng WorkManager; receiver cho sự kiện phù hợp, không để xử lý lâu; FileProvider để chia sẻ tệp; media liên tục có thể cần Service và cơ chế media/FGS hợp lệ. Không cần tự tạo Service hoặc ContentProvider cho mọi yêu cầu.

**Bài 2:** ViewModel có thể giữ UI qua thay đổi cấu hình; saved state dành cho trạng thái nhỏ; database/tệp giữ phiếu và ảnh qua process death. Không dựa vào onDestroy vì Android không bảo đảm callback được gọi khi kết thúc process.

**Bài 3:** Đồng bộ có thể hoãn: WorkManager/outbox. Media đang phát: cơ chế Service/media và notification khi phù hợp với quy tắc Android. Đã enqueue hoặc start Service không đồng nghĩa dữ liệu đã được backend nhận.

**Bài 4:** Bất kỳ caller nào cũng có thể giả sự kiện nếu không kiểm soát; nên dùng exported=false cho nội bộ hoặc permission và xác thực caller khi cần IPC. Kiểm tra action/ID và quyền nghiệp vụ; trong cùng process có thể dùng StateFlow hoặc repository observer.

**Bài 5:** FileProvider thường phù hợp chia sẻ tệp, cấu hình đường dẫn hẹp và cấp FLAG_GRANT_READ_URI_PERMISSION. Không cung cấp file:// hoặc truy cập toàn bộ sandbox.

**Bài 6:** Ghi phiếu và outbox bền vững, giữ cùng mã thao tác qua retry. Server xử lý yêu cầu lặp; sau khi app/worker khôi phục, chỉ đánh dấu Synced khi có xác nhận hợp lệ từ máy chủ.

</details>

## Tổng kết

**Activity, Service, BroadcastReceiver và ContentProvider** giải quyết bốn loại tích hợp khác nhau với Android SDK: **Activity** điều phối tương tác UI; **Service** thực hiện/cung cấp những công việc không có UI trong giới hạn hệ thống; **BroadcastReceiver** phản hồi nhanh sự kiện; **ContentProvider** đưa ra hợp đồng truy cập dữ liệu qua URI/ContentResolver. Thiết kế ứng dụng đáng tin cần kết hợp chúng đúng chỗ với ViewModel, repository, Room/SQLite, WorkManager và API máy chủ. Khi cân nhắc quyền, manifest/exported, vòng đời, dữ liệu bền vững và chạy nền, ứng dụng có thể hoạt động an toàn ngay cả khi mạng gián đoạn hoặc Android kết thúc tiến trình, đồng thời tạo nền tảng để đánh giá giải pháp native hay đa nền tảng với iOS.
