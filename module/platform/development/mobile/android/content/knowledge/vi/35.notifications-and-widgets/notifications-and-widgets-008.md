# Chọn cơ chế cập nhật widget phù hợp giới hạn hệ thống

## 1. Bài toán: widget “Tiến độ học tập” cần mới, nhưng không được đánh thức máy liên tục

Bạn phát triển một ứng dụng học tập Android bằng **Kotlin và Jetpack Compose**. Người học xem khóa học, hoàn thành bài, lưu ghi chú khi offline; dữ liệu được lưu trong **Room**, giao diện chính dùng **ViewModel + Flow/StateFlow**, còn đồng bộ với server dùng **WorkManager**. Ứng dụng dự kiến được thử trên thiết bị thật và phát hành qua Google Play.

Nhóm sản phẩm muốn có widget trên màn hình chính, hiển thị:

- **Bài đang học:** “Coroutine và Flow”.
- **Tiến độ:** đã hoàn thành 7/10 bài.
- **Ghi chú chờ đồng bộ:** 2 ghi chú lưu trong Room nhưng server chưa ACK.
- Nút **“Làm mới”** và vùng chạm để **mở đúng khóa học** trong app.

Một đề xuất ban đầu là: “Đặt timer cho widget chạy mỗi 60 giây để luôn mới”. Cách đó nghe đơn giản nhưng gặp nhiều vấn đề:

1. `AppWidgetProviderInfo.updatePeriodMillis` **không hỗ trợ lịch cập nhật thường xuyên hơn 30 phút**.
2. `PeriodicWorkRequest` có chu kỳ tối thiểu **15 phút**, và cũng **không chạy chính xác tại thời điểm yêu cầu**.
3. Khi thiết bị vào Doze, pin yếu, hạn chế dữ liệu hoặc App Standby, các tác vụ nền có thể bị trì hoãn.
4. Widget chạy trong **host/launcher**, không có recomposition trực tiếp mỗi khi Room Flow của app phát giá trị mới.
5. Nếu gửi network request từ `AppWidgetProvider.onUpdate()`, bạn đang thực hiện việc nặng trong callback của **BroadcastReceiver**, dễ quá thời hạn hoặc bị hệ thống dừng.
6. Việc một widget trông “tĩnh” vài phút **không nhất thiết** là bug nếu dữ liệu được thiết kế theo tính chất eventual freshness và UI hiển thị thời điểm cập nhật.

Bài **“Chọn cơ chế cập nhật widget phù hợp giới hạn hệ thống”** thuộc chương **Thông báo và widget** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Phạm vi mô-đun là xây dựng Android với Kotlin/Jetpack Compose, ViewModel/luồng dữ liệu, Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play. Trong bài này, trọng tâm là **lựa chọn trigger và chi phí cập nhật home-screen widget**, không phải cách lên lịch một notification hay dựng toàn bộ ứng dụng.

### Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Nói rõ khác biệt giữa **app widget**, **notification** và **UI Compose trong Activity**.
2. Phân biệt **cập nhật do dữ liệu đổi**, **do người dùng bấm**, **do widget host/system yêu cầu**, và **cập nhật định kỳ**.
3. Giải thích giới hạn **30 phút** của `updatePeriodMillis` và **15 phút** của WorkManager periodic.
4. Thiết lập `AppWidgetProvider`, metadata XML và `RemoteViews` tối giản.
5. Gọi `AppWidgetManager.updateAppWidget(...)` đúng lúc thay vì kỳ vọng Room Flow tự cập nhật widget.
6. Chuyển network/Room I/O khỏi callback `BroadcastReceiver` sang Worker hoặc thành phần phù hợp.
7. Kết hợp **event-driven local render** với **periodic reconciliation** và **refresh theo thao tác người dùng**.
8. Phân biệt cơ chế cập nhật RemoteViews truyền thống với **Jetpack Glance**.
9. Tránh đánh mất lượt làm mới vì unique work `KEEP` khi đang có một Worker khác chạy.
10. Quản lý nhiều widget instances, cấu hình riêng, restoration, account/logout và thông tin nhạy cảm.
11. Thiết kế kiểm thử theo **phiên bản dữ liệu cuối cùng** thay vì đếm giây chờ.
12. Trình bày phương án chọn cho một tình huống kèm trade-off pin, dữ liệu mạng và độ trễ.

> **Giả định xuyên suốt:** App có Room local source of truth. Widget được phép hiển thị **bản cục bộ mới nhất đã commit**, kể cả khi server chưa ACK, nhưng phải ghi nhãn “Chờ đồng bộ” cho dữ liệu chưa xác nhận. Không dùng widget để hiển thị token hoặc nội dung ghi chú nhạy cảm. Các API/host có thể khác nhau theo Android version và launcher; thời gian cập nhật là kỳ vọng, **không phải cam kết cứng**.

## 2. Widget không phải một Composable đang chạy trên launcher

### 2.1. Ba bề mặt thông tin dễ nhầm

| Bề mặt | Ai hiển thị? | Cách cập nhật | Mục đích chính |
| --- | --- | --- | --- |
| **Màn Compose trong Activity** | Process/Activity của app | State/Flow mới → recomposition khi UI có lifecycle phù hợp | Tương tác khi app đang mở |
| **Home-screen app widget** | **App widget host**, thường là launcher; provider cung cấp RemoteViews | App yêu cầu update, host áp dụng phiên bản giao diện mới | Thông tin nhìn nhanh và hành động ngắn |
| **Notification** | Notification system/host | App gửi/cập nhật/hủy notification qua notification APIs | Thông báo, cảnh báo, trạng thái do sản phẩm cần đẩy tới người dùng |

**Lưu ý:** Widget không đòi quyền `POST_NOTIFICATIONS` chỉ vì xuất hiện trên home screen; quyền thông báo trên Android 13+ là một chủ đề khác. Widget cũng không “được thông báo ngay” từ Room chỉ vì Activity đang collect một `Flow`.

### 2.2. Cơ chế truyền giao diện

Với widgets truyền thống, app tạo `RemoteViews` mô tả một tập View/operations được Android hỗ trợ rồi gửi qua `AppWidgetManager` tới host. Host hiển thị nội dung; code Activity/Composable của bạn **không** chạy liên tục trong launcher để recomposition.

Với **Jetpack Glance**, bạn viết UI theo phong cách declarative của Glance. Nhưng Glance cũng tạo và gửi **RemoteViews** cho launcher; nó không phải “toàn bộ Jetpack Compose UI có thể chạy trong widget”.

~~~mermaid
flowchart LR
    UI["Activity Compose"] --> VM["ViewModel"]
    VM --> Repo["Repository"]
    Repo --> Room["Room: tiến độ, pending notes"]
    Room --> Trigger["Sự kiện data đã commit"]
    Trigger --> Scheduler["Điều phối cập nhật widget"]
    Scheduler --> Render["Worker / Widget renderer"]
    Render --> RV["RemoteViews / Glance update"]
    RV --> Host["Launcher / AppWidgetHost"]
    Host --> User["Người học xem widget"]
    User --> Action["Tap refresh hoặc open course"]
    Action --> Scheduler
~~~

### 2.3. Dữ liệu và hình thức biểu diễn phải có nguồn sự thật rõ

- **Room:** tiến độ bài học, note pending, ID khóa học—dữ liệu nghiệp vụ bền vững.
- **DataStore hoặc bảng cấu hình widget:** widget instance `appWidgetId=101` đang ghim khóa học nào, tùy chọn hiển thị ra sao.
- **RemoteViews/Glance state:** biểu diễn giao diện mà host có thể áp dụng, **không phải database nghiệp vụ**.
- **WorkManager:** chạy việc nền cần trì hoãn/constraints/retry, **không phải nơi lưu dữ liệu nguồn**.
- **AppWidgetProvider:** xử lý event widget lifecycle và yêu cầu cập nhật; không giữ coroutine hay cache network vĩnh viễn trong field của receiver.

Một tiến độ 7/10 được ghi vào Room chưa đồng nghĩa widget đã nhận layout 7/10. **Ứng dụng phải có một trigger gửi bản cập nhật tới widget host.**

## 3. Giới hạn hệ thống: chính xác điều nào bị giới hạn?

### 3.1. `updatePeriodMillis` không cho lịch dưới 30 phút

Trong XML `<appwidget-provider>`, thuộc tính `android:updatePeriodMillis` mô tả mong muốn cập nhật định kỳ. Android giới hạn yêu cầu này **không được phân phối thường xuyên hơn một lần mỗi 30 phút**. Nếu đặt 60.000 ms (1 phút), bạn **không nhận được** callback mỗi phút theo cách này.

- `1800000` ms = **30 phút**.
- `3600000` ms = **60 phút**.
- `0` = **tắt cập nhật định kỳ tự động bằng cơ chế này**.

Việc đặt 30 hoặc 60 phút chỉ tạo **yêu cầu lập lịch**; không có bảo đảm rằng `onUpdate()` được gọi đúng 10:30, 11:00... trên mọi launcher và trạng thái nguồn điện.

### 3.2. WorkManager periodic có mức tối thiểu 15 phút

`PeriodicWorkRequest` chấp nhận repeat interval từ **15 phút trở lên**. Bạn có thể dùng 15, 30, 60 phút hoặc dài hơn tùy giá trị sản phẩm. Nhưng:

- **15 phút** là mức tối thiểu của repeat interval, **không phải lời hứa cứ đúng 15 phút chạy một lần**.
- Flex interval giúp gộp chạy vào một phần chu kỳ, không tạo thời gian thực thi chính xác.
- Constraints mạng, pin, charging, Doze và App Standby có thể hoãn hoặc bỏ qua một lần thực thi.
- Periodic work không chuyển sang trạng thái terminal `SUCCEEDED` sau mỗi chu kỳ; nó tiếp tục được lên lịch.
- Dùng một periodic Worker chỉ để cập nhật đồng hồ từng phút là thiết kế không hợp với pin/hệ thống.

### 3.3. Cập nhật theo sự kiện không bị ràng buộc bởi chu kỳ 30 phút

Khi **app đang hoạt động**, người dùng bấm một nút, dữ liệu Room vừa đổi, Worker sync đã commit dữ liệu hoặc app nhận sự kiện đã được hệ thống giao, bạn có thể **chủ động yêu cầu cập nhật widget** qua `AppWidgetManager` hoặc API Glance.

Điều đó không có nghĩa:

- Có thể đánh thức app ở background **mỗi giây** mà không chịu giới hạn.
- RemoteViews gửi đi luôn lập tức hiển thị trên mọi launcher.
- Có thể chạy network blocking trong `onUpdate()`.
- Cập nhật liên tục là không tốn pin/CPU/IPC.

**Cơ chế “trigger ngay khi đã có sự kiện hợp lệ” khác cơ chế “cố tạo sự kiện mỗi giây”.**

### 3.4. Không có callback visibility chuẩn trên mọi launcher

Widget host có thể hiển thị widget trên màn hình chính, trong ngăn widget hoặc trên các launcher khác nhau. Không được mặc định rằng provider sẽ nhận một callback “widget đang nhìn thấy/không nhìn thấy” ổn định trên mọi host để bật/tắt polling theo giây.

`onAppWidgetOptionsChanged()` phản ánh kích thước/options thay đổi, **không phải một visibility oracle tổng quát**. Khi cần UX “dữ liệu vừa đủ mới”, hãy thiết kế theo nguồn dữ liệu/điều kiện thực tế và hiển thị `lastUpdatedAt`, không suy ra người dùng đang nhìn widget liên tục.

## 4. Ma trận chọn cơ chế theo yêu cầu

| Yêu cầu | Cơ chế ưu tiên | Lý do |
| --- | --- | --- |
| Tiến độ 7/10 vừa được lưu trong Room khi app đang mở | **Event-driven render** sau commit | Đã có dữ liệu local mới, không đợi kỳ 30 phút |
| WorkManager vừa ACK một note pending | **Render widget sau Room ACK** | Đếm pending đổi do trạng thái nghiệp vụ |
| Người dùng bấm **Làm mới** trên widget | **One-time WorkManager** nếu cần network; render cache ngay khi có thể | Lượt yêu cầu chủ động, có retry/constraints |
| Widget chỉ hiển thị thông tin ít đổi (lịch học ngày) | `updatePeriodMillis` 30–60 phút hoặc refresh theo sự kiện phù hợp | Cấu hình đơn giản, không cần work chain phức tạp |
| Cần reconciliation dữ liệu server thỉnh thoảng khi app không mở | **Periodic WorkManager** theo constraints | Dữ liệu mạng/tác vụ bền vững, linh hoạt timing |
| Cần quét queue và cập nhật widget sau sync | **Worker domain sync → Room → widget render** | Tách dữ liệu và presentation |
| Widget hiển thị nội dung hầu như tĩnh, chỉ đổi lúc cấu hình | `updatePeriodMillis=0` + manual/event update | Ít thức máy nhất |
| Product yêu cầu chính xác **mỗi 5 phút** khi app nền | **Không có bảo đảm qua các cơ chế này** | Cần điều chỉnh yêu cầu sản phẩm/API đặc thù được phép |
| Widget hiển thị “thời gian”/countdown | Dùng View hỗ trợ clock/chronometer trong khả năng host và loại widget, hoặc coarse updates | Tránh đánh thức toàn app theo từng giây |
| Danh sách nhiều bài học trong widget | RemoteViews collection/Glance LazyColumn phù hợp, quản lý dữ liệu riêng | Không dựng quá nhiều full updates vô ích |
| Widget nhiều instances chọn các khóa học khác nhau | Update đúng `appWidgetId`/GlanceId theo nguồn dữ liệu | Không ghi nhầm cấu hình của widget khác |
| Không còn widget nào được đặt | Hủy **widget-specific periodic work** | Không tiêu hao tài nguyên chỉ để làm mới UI không tồn tại |

### 4.1. Quy trình ra quyết định 5 câu hỏi

1. **Dữ liệu đổi vì sự kiện có thật không?** Nếu có, ưu tiên render theo sự kiện đó.
2. **Có cần fetch từ server không?** Nếu không, dùng snapshot Room/cached state; không ràng buộc mạng không cần thiết.
3. **Khi app ngủ vẫn cần hội tụ dữ liệu không?** Nếu có, dùng periodic WorkManager hoặc trigger nền hợp lệ, chấp nhận thời gian xấp xỉ.
4. **Người dùng cần tự làm mới không?** Nếu có, tạo PendingIntent/Glance action an toàn và dùng one-time work phù hợp.
5. **Có nhiều widget/khóa học/tài khoản không?** Nếu có, tách per-widget config và identity, không phát tán nhầm nội dung.

## 5. Kiến trúc ưu tiên cho widget học tập: dữ liệu local trước, lịch nền sau

Đường đi khuyến nghị:

~~~mermaid
sequenceDiagram
    actor Student as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant S as WidgetUpdateScheduler
    participant W as WorkManager
    participant R as WidgetRenderer
    participant Host as Launcher

    Student->>UI: Hoàn thành một bài
    UI->>VM: completeLesson(courseId, lessonId)
    VM->>DB: Transaction: set completed / progress 8/10
    DB-->>VM: Commit thành công
    VM->>S: Yêu cầu render widget liên quan
    S->>W: Enqueue one-time render (nếu cần)
    W->>DB: Đọc snapshot tiến độ
    DB-->>W: 8/10, pending notes=2
    W->>R: Render RemoteViews/Glance
    R->>Host: update widget
    Host-->>Student: Hiện 8/10
~~~

**Tách hai việc có chi phí khác nhau:**

- **Render local:** đọc dữ liệu Room đã có, định dạng và cập nhật widget. Thường **không cần network**.
- **Refresh remote:** gọi API HTTPS, xử lý cache/revision, commit Room; **sau đó** trigger render local. Cần WorkManager nếu bị giới hạn bởi mạng và chạy nền.

Nếu gộp chúng thành một Worker **bắt buộc có mạng**, người học offline sẽ không nhìn thấy tiến độ vừa lưu trong Room trên widget. Đó là lỗi thiết kế UX dễ tránh.

### 5.1. Đặt trạng thái dữ liệu vào nguồn bền vững

Dữ liệu bài học ví dụ:

~~~text
accountId          = account-A
courseId           = course-kotlin
completedLessons   = 7
totalLessons       = 10
pendingNotesCount  = 2
localRevision      = 15
lastSyncedRevision = 14
lastLocalCommitAt  = 2026-12-15T10:00:00+07:00
~~~

Lần học tiếp theo ghi tiến độ 8/10 vào Room với revision 16. Widget hiển thị **8/10 (trên thiết bị)** ngay khi renderer đọc Room mới, dù server vẫn xác nhận revision 14. Không được ghi “Đã đồng bộ 8/10” nếu chưa có ACK tương ứng.

### 5.2. Những gì không nên lấy làm nguồn sự thật

- Một Boolean `isUpdated` đặt trong `AppWidgetProvider`.
- Counter chỉ tăng trong một instance `GlanceAppWidget`; class có thể được tạo lại.
- Data trả về bởi `WorkInfo.State.SUCCEEDED` thay thế bản ghi Room.
- Giá trị hard-code trong `RemoteViews` sau lần tạo đầu.
- Số giây kể từ lần `onUpdate()` trước thay thế timestamp được lưu.
- Intent chứa toàn bộ token/nội dung ghi chú để renderer khỏi phải đọc database.

Ứng dụng phải bảo vệ được việc process chết, widget host tạo lại view, hoặc có nhiều widget đặt trên launcher.

## 6. Ước lượng chi phí và độ mới trước khi chọn tần suất

Không có một chu kỳ “tốt nhất” cho mọi widget. Hãy mô tả **freshness budget** theo nhu cầu:

| Thông tin | Độ mới mong muốn | Chiến lược hợp lý |
| --- | --- | --- |
| Số bài đã hoàn thành khi user vừa bấm trong app | Tương đối nhanh, dựa trên commit | Event-driven render |
| Badge pending notes sau Worker ACK | Sau khi Room commit ACK | Event-driven render |
| Lịch học ngày mai | Đổi khi lịch được sửa hoặc sau mỗi vài giờ | Event + periodic coarse |
| Bản tin server/khóa học mới | Không cần chính xác từng phút | Periodic remote refresh, mạng/charging policy phù hợp |
| Trạng thái mạng hiện tại | Không nên poll mỗi vài giây chỉ để tô badge | Hiển thị last sync/last known state có chú thích |
| Timer trong lớp học đang chạy | Thời gian gần thực khi người dùng mở app | UI foreground/clock widget phù hợp; không dựa vào Worker mỗi giây |

Ví dụ ước lượng **không phải số liệu đo**:

~~~text
Nếu có 2 widgets, mỗi widget tự fetch mạng 15 phút/lần:
  4 lượt/giờ x 2 widgets = 8 yêu cầu/giờ (chưa tính retry).

Nếu dùng 1 job remote refresh chung cho account rồi render 2 widgets:
  4 lượt fetch/giờ + 2 lượt render cho mỗi lần có data đổi.
~~~

Ví dụ chỉ minh họa lý do **gom fetch chung theo account**; WorkManager không bảo đảm thực tế có đúng 4 lượt mỗi giờ. Còn cần xét caching headers, dữ liệu thay đổi thật, số widgets, size và CPU/IPC rendering.

**Nguyên tắc:** Đừng dùng periodic fetch trên mỗi `appWidgetId` nếu tất cả cùng dùng **một nguồn server**. Tách **fetch một lần** và **render những instances liên quan**.


## 7. Bộ khung AppWidgetProvider truyền thống: tắt polling XML để điều phối chủ động

Đầu tiên, xây dựng một **RemoteViews widget** tối giản. Phần này dùng `AppWidgetProvider` truyền thống để thấy rõ từng lời gọi; phần Glance ở sau là lựa chọn UI khác, không phải một scheduler chạy song song bắt buộc.

### 7.1. Metadata XML của widget

Đường dẫn `app/src/main/res/xml/study_widget_info.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="110dp"
    android:initialLayout="@layout/study_widget"
    android:updatePeriodMillis="0"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
~~~

**Vì sao chọn `0`?** Bài sẽ chủ động lên lịch periodic WorkManager nếu cần fetch dữ liệu ngoài app, và cập nhật theo sự kiện khi Room đổi. Không cần một lịch thứ hai do `updatePeriodMillis` tạo ra khiến khó biết thứ gì đã kích hoạt update.

Nếu widget chỉ hiển thị lịch học ít đổi và bạn muốn cách đơn giản hơn, có thể chọn `android:updatePeriodMillis="3600000"` (60 phút), đặt toàn bộ logic nặng ở thành phần khác và **không đồng thời lập một periodic Worker tương đương không cần thiết**.

### 7.2. Một layout RemoteViews hợp lệ

Đường dẫn `app/src/main/res/layout/study_widget.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/widget_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="12dp">

    <TextView
        android:id="@+id/widget_course"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Đang tải bài học..."
        android:textSize="16sp" />

    <TextView
        android:id="@+id/widget_progress"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Tiến độ: --"
        android:textSize="14sp" />

    <TextView
        android:id="@+id/widget_pending"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Đang kiểm tra đồng bộ"
        android:textSize="12sp" />

    <TextView
        android:id="@+id/widget_refresh"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:padding="8dp"
        android:text="Làm mới"
        android:contentDescription="Làm mới dữ liệu học tập" />
</LinearLayout>
~~~

Ví dụ là layout ngắn để tập trung vào cập nhật. Sản phẩm thật cần xử lý kích thước khác nhau, contrast, font scaling, TalkBack, dynamic colors, touch target và layout được RemoteViews hỗ trợ. **Không** đưa một Composable Jetpack Compose thông thường trực tiếp vào file RemoteViews XML.

### 7.3. Manifest đăng ký provider

Trong `<application>`:

~~~xml
<receiver
    android:name=".StudyWidgetProvider"
    android:exported="false">
    <intent-filter>
        <action
            android:name="android.appwidget.action.APPWIDGET_UPDATE" />
    </intent-filter>
    <meta-data
        android:name="android.appwidget.provider"
        android:resource="@xml/study_widget_info" />
</receiver>
~~~

Đây là receiver cho widget được host quản lý; ví dụ đặt `exported=false` và dùng explicit intents từ chính app. Kiểm tra merged manifest và behavior ở launcher/OS được hỗ trợ. Không thêm custom action/receiver export công khai nếu không cần.

### 7.4. `AppWidgetProvider` không phải nơi tải toàn bộ API

~~~kotlin
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.Context

class StudyWidgetProvider : AppWidgetProvider() {

    override fun onUpdate(
        context: Context,
        appWidgetManager: AppWidgetManager,
        appWidgetIds: IntArray
    ) {
        super.onUpdate(context, appWidgetManager, appWidgetIds)

        // Dữ liệu có thể phải lấy từ Room. Không query/network
        // đồng bộ trên main thread trong callback của receiver.
        StudyWidgetScheduler.enqueueRender(context)
        StudyWidgetScheduler.ensurePeriodicRefresh(context)
    }

    override fun onEnabled(context: Context) {
        super.onEnabled(context)
        StudyWidgetScheduler.ensurePeriodicRefresh(context)
    }

    override fun onDisabled(context: Context) {
        super.onDisabled(context)
        StudyWidgetScheduler.cancelWidgetOnlyPeriodic(context)
    }
}
~~~

`StudyWidgetScheduler` sẽ được xây dựng ở mục 9. Đây là mô hình một job periodic **dùng chung cho loại widget**, không tạo một periodic Worker riêng cho từng instance.

**Giới hạn lifecycle:**

- `onUpdate()` được gọi khi host yêu cầu (ví dụ widget mới, kỳ theo metadata hoặc phục hồi), không phải bất cứ lúc nào Room phát `Flow`.
- `onEnabled()` thường khi có widget đầu tiên của provider; `onDisabled()` khi widget cuối bị xóa.
- Nếu widget đã được user thêm/xóa/restored trong hoàn cảnh phức tạp, app vẫn nên **reconcile số widget thực** và WorkManager schedule khi app có cơ hội chạy.
- `onUpdate` có thể nhận **chỉ một subset appWidgetIds**. Nếu cần render một instance cụ thể, không mặc định tất cả đều có cùng cấu hình.
- `AppWidgetProvider.onReceive/onUpdate` là BroadcastReceiver callbacks; không chạy HTTP dài hoặc khởi một coroutine không có owner rồi tin nó sống tới khi xong.
- Hãy giữ nguồn dữ liệu trong Room và renderer có thể đọc lại sau process death.

### 7.5. Khi đơn giản hơn, dùng `updatePeriodMillis`

Một widget “Lịch ôn tập hôm nay” không có nhiều network I/O và chỉ cần sửa sau các thao tác ít thường xuyên có thể dùng:

~~~xml
<!-- Thay updatePeriodMillis="0" bằng một khoảng >= 30 phút. -->
android:updatePeriodMillis="3600000"
~~~

Khi host gọi `onUpdate`, provider gửi bản cập nhật hoặc lên lịch công việc ngắn phù hợp. Tuy nhiên, **đừng đồng thời trông vào chính callback onUpdate để giữ một phép upload dài**, và đừng kỳ vọng callback đến đúng phút thứ 60.

## 8. Renderer chỉ đọc dữ liệu local và gửi RemoteViews tới host

Để widget phản ánh **dữ liệu có thật**, tách phần lấy snapshot khỏi `AppWidgetProvider`.

### 8.1. Hợp đồng snapshot theo từng widget instance

~~~kotlin
data class StudyWidgetSnapshot(
    val courseTitle: String,
    val completedLessons: Int,
    val totalLessons: Int,
    val pendingNotes: Int,
    val isSignedIn: Boolean
)

interface StudyWidgetSnapshotReader {
    // Có thể đọc Room + per-widget configuration đã lưu.
    // Trả null nếu widget chưa được cấu hình/chưa có course.
    suspend fun readForWidget(
        appWidgetId: Int
    ): StudyWidgetSnapshot?
}
~~~

**Đọc theo `appWidgetId` quan trọng:** widget ID 101 có thể hiển thị khóa Kotlin, widget ID 202 hiển thị khóa Android; không được lấy tiến độ của 101 áp cho 202. Với nhiều tài khoản, repository còn phải áp chính sách quyền hiển thị khi account đã logout.

### 8.2. Renderer cập nhật đúng ID

~~~kotlin
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews

class StudyWidgetRenderer(
    private val context: Context,
    private val snapshots: StudyWidgetSnapshotReader
) {
    suspend fun updateAllInstalled() {
        val manager = AppWidgetManager.getInstance(context)
        val provider = ComponentName(
            context,
            StudyWidgetProvider::class.java
        )
        val ids = manager.getAppWidgetIds(provider)

        for (appWidgetId in ids) {
            val snapshot = snapshots.readForWidget(appWidgetId)

            val views = RemoteViews(
                context.packageName,
                R.layout.study_widget
            )

            if (snapshot == null || !snapshot.isSignedIn) {
                views.setTextViewText(
                    R.id.widget_course,
                    "Mở ứng dụng để chọn khóa học"
                )
                views.setTextViewText(
                    R.id.widget_progress, "Chưa có dữ liệu"
                )
                views.setTextViewText(
                    R.id.widget_pending, "Không hiển thị ghi chú"
                )
            } else {
                val progress =
                    "1".replace("1",snapshot.completedLessons.toString())
                // Dòng trên chỉ tạo một chuỗi minh hoạ; cách thực tế
                // trong snippet tiếp theo nối số liệu đơn giản.
                views.setTextViewText(
                    R.id.widget_course,
                    snapshot.courseTitle
                )
                views.setTextViewText(
                    R.id.widget_progress,
                    "Tiến độ: " + snapshot.completedLessons +
                        "/" + snapshot.totalLessons
                )
                views.setTextViewText(
                    R.id.widget_pending,
                    if (snapshot.pendingNotes > 0) {
                        "Chờ đồng bộ: " + snapshot.pendingNotes
                    } else {
                        "Đã xử lý bản cục bộ hiện tại"
                    }
                )
            }

            val refreshIntent = Intent(
                context,
                StudyWidgetProvider::class.java
            ).apply {
                action = StudyWidgetProvider.ACTION_REFRESH
                putExtra(
                    AppWidgetManager.EXTRA_APPWIDGET_ID,
                    appWidgetId
                )
            }

            val refresh = PendingIntent.getBroadcast(
                context,
                appWidgetId, // Tạo requestCode riêng cho mỗi instance.
                refreshIntent,
                PendingIntent.FLAG_UPDATE_CURRENT or
                    PendingIntent.FLAG_IMMUTABLE
            )

            views.setOnClickPendingIntent(
                R.id.widget_refresh,
                refresh
            )
            manager.updateAppWidget(appWidgetId, views)
        }
    }
}
~~~

**Giải thích:**

- `AppWidgetManager.getAppWidgetIds` chỉ tìm **instances đang đặt** cho provider; không gửi data cho ID đã bị xóa.
- `updateAppWidget(appWidgetId, views)` thực hiện **full update** của bản RemoteViews cho instance đó.
- `RemoteViews` chứa text/operations cần thiết, không lưu toàn bộ Room entity/token.
- PendingIntent explicit tới provider của app; `requestCode=appWidgetId` tách các nút refresh khi nhiều instances.
- `FLAG_IMMUTABLE` giữ PendingIntent không bị bên nhận tùy ý thay đổi extras; `FLAG_UPDATE_CURRENT` cho phép app tạo cập nhật một token đang tồn tại.
- Nếu snapshot không còn được phép hiển thị vì logout, renderer **phải ghi đè bằng placeholder**; không bỏ qua update khiến dữ liệu của phiên trước vẫn nằm trên launcher.
- Mỗi lần render có thể cần xử lý size-specific views hoặc nội dung khóa học khác nhau theo instance.

Trong dự án production, dùng `context.getString(...)`/resources cho chuỗi đa ngôn ngữ. `StudyWidgetSnapshotReader` phải được inject hoặc khởi tạo theo kiến trúc app; **không** lấy repository từ một Activity đang sống.

### 8.3. Vì sao không viết network fetch trong renderer?

Renderer nên làm:

~~~text
Room snapshot đã có
    -> render text/icons/layout
    -> AppWidgetManager.updateAppWidget
~~~

Không phải:

~~~text
Mỗi widget instance -> tự mở HTTPS -> download -> parse
                    -> ghi Room -> render
~~~

Thiết kế thứ hai dễ gọi network lặp khi có 5 widgets, khó tách timeout/retry, và có nguy cơ render nội dung cũ hơn sau khi một request mới hoàn thành. Server fetch và Room commit cần một luồng nghiệp vụ rõ riêng.

### 8.4. Full update và partial update không giống nhau

Trong RemoteViews:

- **Full update**: `updateAppWidget` gửi lại toàn bộ RemoteViews, thay bản snapshot cached của host; dễ suy luận và phù hợp ví dụ.
- **Partial update**: `partiallyUpdateAppWidget` chỉ mang các thay đổi cần áp dụng; cần hiểu nền tảng/cache và phải có **ít nhất một full update trước đó**. Partial không thay nguồn dữ liệu.
- **Collection data refresh**: danh sách có pipeline riêng; ở Android API mới, cách update collections đang thay đổi, xem mục 14.

Đừng gửi một full RemoteViews lớn cho mọi biến động nhỏ hàng chục lần/giây chỉ vì đã có API cho phép. Hãy cân nhắc payload, bitmap memory, IPC và năng lượng.

## 9. WorkManager: một job render local, một job remote refresh

### 9.1. Điều phối render local ngay sau commit

Đoạn Kotlin minh hoạ một scheduler có **one-time render**:

~~~kotlin
import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

object StudyWidgetScheduler {

    private const val RENDER_WORK =
        "study-widget-render-all"
    private const val REMOTE_PERIODIC =
        "study-widget-remote-hourly"

    fun enqueueRender(context: Context) {
        val request =
            OneTimeWorkRequestBuilder<StudyWidgetRenderWorker>()
                .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            RENDER_WORK,
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            request
        )
    }

    fun ensurePeriodicRefresh(context: Context) {
        // Hàm top-level được triển khai ở mục 9.4.
        ensureWidgetRemoteRefresh(context)
    }

    fun cancelWidgetOnlyPeriodic(context: Context) {
        cancelWidgetRemoteRefresh(context)
    }
}
~~~

**Vì sao dùng `APPEND_OR_REPLACE` ở ví dụ?** Nếu worker đang render snapshot 7 mà người học vừa commit snapshot 8, một trigger mới cần **có cơ hội chạy sau** worker cũ. Với `KEEP`, yêu cầu thứ hai có thể bị bỏ khi work trước chưa xong, dẫn tới “lost wake-up”.

**Đổi lại:** nếu tạo rất nhiều trigger trong thời gian ngắn, `APPEND_OR_REPLACE` có thể tạo chuỗi nhiều WorkRequests. Ứng dụng thực tế nên **debounce/coalesce events**, giới hạn queue, hoặc thiết kế một consumer có cơ chế drain và reconciliation chắc chắn để tránh write amplification. Đây là **một chính sách cụ thể để học race**, không phải tối ưu áp dụng mù cho mọi app.

### 9.2. Worker thực thi render từ Room

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

class StudyWidgetRenderWorker(
    context: Context,
    params: WorkerParameters,
    private val snapshots: StudyWidgetSnapshotReader
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            StudyWidgetRenderer(
                applicationContext,
                snapshots
            ).updateAllInstalled()

            Result.success()
        } catch (canceled: CancellationException) {
            throw canceled
        }
    }
}
~~~

**Quan trọng:** Constructor có `StudyWidgetSnapshotReader` cần **WorkerFactory/DI**; WorkManager mặc định không tự tạo constructor 3 tham số này. Đây là ví dụ ghép theo hợp đồng, không phải file build-ready đứng một mình.

`doWork()` có thể bị hủy khi WorkManager dừng job; hãy giữ cancellation đúng. Không đọc token, không gọi server trong renderer. Với lỗi database/renderer không hồi phục, định nghĩa policy `Result.failure()` hay retry phù hợp để tránh vòng lặp vô hạn. **Chỉ khi render gửi thành công tới AppWidgetManager theo API** mới return success; nó vẫn không chứng minh launcher đã vẽ ngay trong một số mili giây.

### 9.3. Remote refresh chạy riêng, có network constraint

Một periodic request ví dụ:

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import java.util.concurrent.TimeUnit

fun scheduleWidgetRemoteRefresh(context: Context) {
    val request =
        PeriodicWorkRequestBuilder<StudyRemoteRefreshWorker>(
            1, TimeUnit.HOURS
        )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .build()

    WorkManager.getInstance(context).enqueueUniquePeriodicWork(
        "study-widget-remote-hourly",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
~~~

Code này là **mẫu cho hàm `ensurePeriodicRefresh`** của `StudyWidgetScheduler`, không phải một periodic job nữa để chạy song song. Trong dự án thật, di chuyển thân hàm vào `StudyWidgetScheduler.ensurePeriodicRefresh(context)`.

Không cần `NetworkType.CONNECTED` cho render local, nhưng **có ý nghĩa cho remote fetch**. Ngay cả khi constraint network đã thỏa, request HTTPS vẫn có thể timeout hoặc server 503; Worker cần retry/backoff.

### 9.4. WorkManager không tự biết có bao nhiêu widget

Một phiên bản cụ thể của hai hàm quản lý periodic trong scheduler:

~~~kotlin
import android.appwidget.AppWidgetManager
import android.content.ComponentName

fun ensureWidgetRemoteRefresh(context: Context) {
    val manager = AppWidgetManager.getInstance(context)
    val ids = manager.getAppWidgetIds(
        ComponentName(
            context,
            StudyWidgetProvider::class.java
        )
    )

    if (ids.isNotEmpty()) {
        scheduleWidgetRemoteRefresh(context)
    }
}

fun cancelWidgetRemoteRefresh(context: Context) {
    WorkManager.getInstance(context).cancelUniqueWork(
        "study-widget-remote-hourly"
    )
}
~~~

Trong `StudyWidgetScheduler`, hai method `ensurePeriodicRefresh` và `cancelWidgetOnlyPeriodic` đã ủy quyền cho `ensureWidgetRemoteRefresh` / `cancelWidgetRemoteRefresh`. Khi ghép vào dự án, các hàm minh họa phải cùng package hoặc được import hợp lệ; chuẩn hóa cấu hình, tránh lịch periodic trùng nhau.

Không hủy **Worker đồng bộ ghi chú của ứng dụng** khi widget cuối bị xóa. Chỉ hủy **periodic work phục vụ widget**. Domain sync là một nhu cầu độc lập của app.

### 9.5. Remote Worker nên commit Room trước khi yêu cầu render

~~~kotlin
interface StudyRemoteDataSource {
    // HTTPS fetch, xác thực/account check và commit Room thích hợp.
    suspend fun refreshSelectedCourseSnapshots()
}

class StudyRemoteRefreshWorker(
    context: Context,
    params: WorkerParameters,
    private val remote: StudyRemoteDataSource
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            remote.refreshSelectedCourseSnapshots()
            // Chỉ sau khi dữ liệu mới đã được commit.
            StudyWidgetScheduler.enqueueRender(applicationContext)
            Result.success()
        } catch (canceled: CancellationException) {
            throw canceled
        } catch (io: java.io.IOException) {
            Result.retry()
        }
    }
}
~~~

**Mô hình này cần WorkerFactory/DI** và phân loại lỗi auth/HTTP 409/429/5xx theo API thực tế. `IOException` có thể retry có backoff; một lỗi permanent permission/credential phải dừng nóng và chờ xử lý. Nếu server trả dữ liệu cũ hơn local đang dirty, repository không được ghi đè mù Room; **RemoteViews không chữa được lỗi merge dữ liệu**.

### 9.6. Crash window và trigger phục hồi

Nếu Room commit tiến độ 8/10 **thành công** nhưng process crash **trước** khi gọi `enqueueRender()`, widget vẫn có thể hiển thị 7/10. Vì thế, ngoài trigger trực tiếp, cần **reconciliation** khi app mở lại, host gọi `onUpdate`, periodic Worker chạy hoặc một sự kiện nền hợp lệ khác.

Đối với đồng bộ ghi chú, Room outbox/pending là dấu việc bền vững. Đối với render widget, bản đã commit ở Room đủ để renderer đọc lại, không nhất thiết lưu cả một RemoteViews cũ. **Event path để độ trễ thấp; reconciliation path để cuối cùng hội tụ.**


## 10. Nút “Làm mới” là yêu cầu theo sự kiện, không cần timer một phút

Trong layout ở mục 7, vùng `widget_refresh` được gắn một **PendingIntent** tới chính `StudyWidgetProvider`. Khi người học chạm, host gửi broadcast/action cho receiver và app có thể enqueue một work **một lần**.

### 10.1. Nhận action đúng widget instance

Bổ sung vào `StudyWidgetProvider` ở mục 7:

~~~kotlin
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent

// Đặt các thành viên dưới đây BÊN TRONG class StudyWidgetProvider.
override fun onReceive(context: Context, intent: Intent) {
    super.onReceive(context, intent)

    if (intent.action != ACTION_REFRESH) return

    val manager = AppWidgetManager.getInstance(context)
    val appWidgetId = intent.getIntExtra(
        AppWidgetManager.EXTRA_APPWIDGET_ID,
        AppWidgetManager.INVALID_APPWIDGET_ID
    )

    val installed = manager.getAppWidgetIds(
        ComponentName(context, StudyWidgetProvider::class.java)
    )

    if (appWidgetId !in installed) return

    // Không gọi HTTP blocking trong BroadcastReceiver.
    enqueueWidgetManualRefresh(context, appWidgetId)
}

companion object {
    const val ACTION_REFRESH =
        "example.action.REFRESH_STUDY_WIDGET"
}
~~~

Đây là **các thành viên bổ sung**, không phải file Kotlin độc lập (vì `override fun` cần nằm trong class). `ACTION_REFRESH` cần đúng với giá trị được đặt vào `Intent` của `StudyWidgetRenderer`. Kiểm tra ID giúp tránh xử lý một widget ID không còn tồn tại hoặc không thuộc provider.

**Bảo mật của PendingIntent:** Sử dụng **explicit Intent** tới receiver nội bộ, flags mutability đúng. Nếu nút mở Activity, tạo `PendingIntent.getActivity(...)` trỏ trực tiếp tới Activity có routing hợp lệ; không dùng receiver/service làm “trampoline” khởi Activity trên các Android hiện đại. Đừng cấp quyền mở ghi chú cá nhân chỉ vì intent chứa một `noteId`; Activity/Repository phải kiểm tra account/session.

### 10.2. Enqueue one-time remote refresh

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun enqueueWidgetManualRefresh(
    context: Context,
    appWidgetId: Int
) {
    val request =
        OneTimeWorkRequestBuilder<StudyRemoteRefreshWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setInputData(
                workDataOf("triggerWidgetId" to appWidgetId)
            )
            .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "study-widget-manual-refresh-" + appWidgetId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Vì sao `KEEP` hợp lý cho một lượt refresh trùng khi đang chạy?** Người dùng có thể bấm liên tiếp năm lần; ví dụ gộp năm ý định “hãy thử tải lại snapshot hiện có” thành một request đang hoạt động để tránh spam mạng. Khác với sự kiện **Room revision mới đã commit**, refresh thủ công ở đây không mang một mutation mới bắt buộc phải gửi đủ lần.

Nếu sản phẩm muốn mỗi lượt tap khởi động lại một request khác, cần chính sách hủy/retry rõ; đừng dùng `REPLACE` tự động mà không cân nhắc HTTP request cũ có thể đã gửi. Với dữ liệu có side effect, dùng idempotency/correlation ID và nguồn sự thật bền vững.

### 10.3. Khi offline người dùng bấm Làm mới

Nếu chỉ enqueue work yêu cầu `NetworkType.CONNECTED`:

- Work có thể ở trạng thái **ENQUEUED** cho tới khi có mạng.
- Widget nên **tiếp tục hiển thị dữ liệu Room cũ** với nhãn “Dữ liệu trên thiết bị” hoặc lần cập nhật cuối.
- Không hiện “Đã cập nhật từ server” khi network request chưa hoàn tất.
- Tránh đổi nhãn thành “Đang làm mới” vô thời hạn. Nếu muốn có progress, đọc một trạng thái retry/queued bền vững hoặc trạng thái WorkInfo có vòng đời rõ.
- Sau khi có mạng, remote Worker commit Room rồi trigger render; state mới xuất hiện khi host nhận update.

**Điểm quan trọng:** một lượt bấm “Làm mới” không buộc widget phải lập tức có dữ liệu server. Nó **thể hiện yêu cầu người dùng**, còn hệ thống vẫn áp constraints/điều kiện thực tế.

### 10.4. Khi người dùng mở khóa học từ widget

Giả sử cần mở `CourseActivity` thay vì chạy mã trong receiver để start Activity:

~~~kotlin
val openCourseIntent = Intent(
    context,
    CourseActivity::class.java
).apply {
    putExtra("courseId", selectedCourseId)
}

val openCourse = PendingIntent.getActivity(
    context,
    appWidgetId,
    openCourseIntent,
    PendingIntent.FLAG_UPDATE_CURRENT or
        PendingIntent.FLAG_IMMUTABLE
)
views.setOnClickPendingIntent(
    R.id.widget_course,
    openCourse
)
~~~

`CourseActivity` và `selectedCourseId` là các thành phần của app thực; đoạn này là ví dụ lắp vào renderer sau khi đọc cấu hình instance. Destination phải kiểm tra quyền truy cập khóa học. Nếu dùng Navigation Compose, Activity có thể nhận ID rồi điều hướng vào destination tương ứng qua quy tắc route/deep link được kiểm tra.

## 11. Jetpack Glance: UI declarative không thay thế trigger cập nhật

Nếu dự án đã dùng Jetpack Compose, **Glance** giúp dựng widget theo phong cách Kotlin declarative, nhưng **Glance UI là tập API riêng**, không phải nơi bạn nhét một màn `@Composable` Material3 vào launcher.

### 11.1. Sơ đồ Glance

~~~mermaid
flowchart LR
    DB["Room/Repository"] --> U["Ứng dụng quyết định cập nhật"]
    U --> W["WorkManager/event handler"]
    W --> GS["Cập nhật Glance state nếu cần"]
    GS --> UP["GlanceAppWidget.update/updateAll"]
    UP --> RV["Glance tạo RemoteViews"]
    RV --> H["AppWidgetHost"]
~~~

State dùng cho UI Glance có thể là Preferences/DataStore quản lý theo widget, trong khi dữ liệu nghiệp vụ vẫn ở Room. Widget **không tự cập nhật mãi mãi** chỉ vì một Flow đổi ở process ứng dụng.

### 11.2. Một Glance widget tối giản

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.glance.GlanceModifier
import androidx.glance.currentState
import androidx.glance.layout.Column
import androidx.glance.text.Text
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.state.PreferencesGlanceStateDefinition

private val LESSON_TITLE = stringPreferencesKey("lesson_title")

class StudyGlanceWidget : GlanceAppWidget() {
    override val stateDefinition = PreferencesGlanceStateDefinition

    @Composable
    override fun Content() {
        val state = currentState<Preferences>()
        val title = state[LESSON_TITLE] ?: "Chưa chọn bài học"

        Column(modifier = GlanceModifier) {
            Text(text = title)
            Text(text = "Mở ứng dụng để tiếp tục học")
        }
    }
}

class StudyGlanceWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget =
        StudyGlanceWidget()
}
~~~

**Ý nghĩa:**

- `StudyGlanceWidgetReceiver` nhận các sự kiện hệ thống của widget và hướng chúng cho Glance.
- `Content()` chỉ hiển thị **Glance state**, không tải server trong thân composable.
- `LESSON_TITLE` ở đây là snapshot hiển thị, **không phải thay thế Room**. Domain vẫn quyết định courseId/progress/authorization.
- Các API/classes cần versions `androidx.glance:glance-appwidget` và DataStore tương thích; code là ví dụ tối giản, chưa có manifest/metadata riêng và DI.

### 11.3. Đổi state rồi phải gọi update

~~~kotlin
import android.content.Context
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.state.updateAppWidgetState

suspend fun updateGlanceTitles(
    context: Context,
    titleForWidget: suspend (glanceId: androidx.glance.GlanceId) -> String
) {
    val widget = StudyGlanceWidget()
    val manager = GlanceAppWidgetManager(context)

    val glanceIds = manager.getGlanceIds(
        StudyGlanceWidget::class.java
    )

    for (glanceId in glanceIds) {
        val newTitle = titleForWidget(glanceId)

        updateAppWidgetState(context, glanceId) { prefs ->
            prefs[LESSON_TITLE] = newTitle
        }

        // BẮT BUỘC đẩy UI mới sang host.
        widget.update(context, glanceId)
    }
}
~~~

Nếu chỉ gọi `updateAppWidgetState(...)` mà **không** gọi `update(...)` hoặc `updateAll(...)`, việc ghi Preferences **không tự khiến host cập nhật RemoteViews**. Đây là nguyên tắc được Android Developers nhấn mạnh trong hướng dẫn Glance hiện hành.

`titleForWidget` đại diện mapping từ **GlanceId → cấu hình instance/Room snapshot**; nếu tất cả instances hiển thị cùng một khóa học thì có thể dùng chung title, nhưng bài này chủ động không suy rằng luôn giống nhau.

### 11.4. Cập nhật tất cả widget Glance instances

Khi mọi instance cùng phụ thuộc vào một nguồn dữ liệu account, có thể gọi:

~~~kotlin
import androidx.glance.appwidget.updateAll

suspend fun pushAllStudyGlanceWidgets(context: Context) {
    StudyGlanceWidget().updateAll(context)
}
~~~

Cách này **tạo và gửi lại UI cho tất cả instances**, phù hợp khi cùng nguồn dữ liệu đã đổi. Với nhiều instances tùy chỉnh khác nhau, cân nhắc `GlanceAppWidgetManager.getGlanceIds(...)` rồi update đúng từng `GlanceId`, hoặc `updateIf` với state/predicate phù hợp.

### 11.5. Khi nên chọn Glance thay vì RemoteViews trực tiếp

| Tiêu chí | RemoteViews truyền thống | Jetpack Glance |
| --- | --- | --- |
| UI | XML layout và operations trên View được hỗ trợ | Kotlin declarative Glance APIs |
| Kết quả gửi host | `RemoteViews` | **Vẫn là RemoteViews** do Glance tạo |
| Trigger | `AppWidgetManager.updateAppWidget` | `GlanceAppWidget.update/updateAll` |
| Dữ liệu | Room/DataStore + renderer | Room/DataStore + Glance state/update |
| Periodic constraints | Giới hạn hệ thống | **Giống các giới hạn cơ bản**, không có scheduler thần kỳ |
| Tính tương thích với toàn bộ Compose Material3 | Không | **Không hoàn toàn**; Glance có composables riêng |
| Khi dùng | App đã có XML/RemoteViews hoặc cần kiểm soát View operations | App Kotlin/Compose muốn code UI widget gọn, được Glance hỗ trợ |

**Không xây song song cả hai renderer cho cùng một widget thật** trừ khi bạn đang làm migration. Chọn một con đường presentation, nhưng giữ **data/scheduling policy** giống nhau.

## 12. Widget có nhiều dòng: cẩn thận collection update và API mới

Một widget danh sách bài học có thể dùng `ListView`, `GridView` hoặc collection component tương thích. Khi dữ liệu danh sách thay đổi, cách cập nhật **khác** một widget chỉ có ba TextViews.

### 12.1. Cơ chế legacy: RemoteViewsFactory

Trên nhiều API cũ, widget collection có thể dùng:

~~~text
ListView trong RemoteViews
    -> RemoteViewsService
    -> RemoteViewsFactory
    -> onDataSetChanged()/getViewAt(...)
~~~

Trước đây có thể gọi:

~~~kotlin
// LEGACY: bị deprecated từ API 35, không dùng cho thiết kế mới
// nếu API/compatibility library cho phép lựa chọn mới.
AppWidgetManager.getInstance(context)
    .notifyAppWidgetViewDataChanged(
        appWidgetId,
        R.id.widget_list
    )
~~~

Lời gọi này kích hoạt adapter/factory refresh trong pipeline cũ. Nó **không** yêu cầu server phải fetch; adapter đọc nguồn đã có hoặc tự định nghĩa quá trình data refresh.

### 12.2. Android 12/API 31+: RemoteCollectionItems

Từ API 31, `RemoteViews.setRemoteAdapter(viewId, RemoteCollectionItems)` cho phép gửi dữ liệu collection trực tiếp, không cần `RemoteViewsFactory` trong trường hợp phù hợp. Android 15/API 35 đã **deprecated** `notifyAppWidgetViewDataChanged` và `setRemoteAdapter(viewId, Intent)` legacy, khuyến nghị pipeline `RemoteCollectionItems` và full/partial update.

Ví dụ **khung mã** (giả sử đã khai báo `R.id.widget_list` ở một layout collection phù hợp):

~~~kotlin
import android.os.Build
import android.widget.RemoteViews

fun setLessonsForCollection(
    views: RemoteViews,
    rows: List<Pair<Long, RemoteViews>>
) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        val builder =
            RemoteViews.RemoteCollectionItems.Builder()

        for ((stableId, rowViews) in rows) {
            builder.addItem(stableId, rowViews)
        }

        builder.setHasStableIds(true)
        views.setRemoteAdapter(
            R.id.widget_list,
            builder.build()
        )
    } else {
        // Sơ đồ minh họa: setup RemoteViewsService/
        // RemoteViewsFactory cho API cũ, hoặc dùng
        // RemoteViewsCompat nếu dependency hỗ trợ.
    }
}
~~~

Với minSdk thấp, cần implementation fallback/compatibility library thực sự; snippet trên **chưa hoàn chỉnh** cho mọi API. Nếu dùng AndroidX RemoteViewsCompat, kiểm tra artifact và API trong version thực tế. Cần giới hạn số hàng/bitmap để payload RemoteViews không quá lớn và phải test với host launcher.

### 12.3. Không cập nhật full collection khi chưa có dữ liệu đổi

Nếu một danh sách 30 khóa học không đổi từ lần fetch trước, việc gửi 30 RemoteViews chứa ảnh lớn vào launcher sau mỗi 60 giây là lãng phí. Chỉ update khi:

- Room data revision thay đổi.
- User thay khóa học/filter trong cấu hình widget.
- Manual refresh trả dữ liệu mới.
- Periodic refresh phát hiện nội dung mới.
- Host yêu cầu render lại sau restore/resize.

Một API có thể được phép cập nhật thường xuyên, nhưng **nguyên tắc tiết kiệm tài nguyên** vẫn áp dụng.

## 13. Nhiều widget instances: ID và tài khoản quan trọng hơn tên widget

### 13.1. Một provider có thể có nhiều instances

Ví dụ:

~~~text
appWidgetId 101 -> account-A / course-kotlin
appWidgetId 202 -> account-A / course-android
appWidgetId 303 -> account-B / course-compose
~~~

Nếu user hoàn thành bài ở `course-kotlin`, bạn chỉ nên cập nhật widget **101** hoặc những widget khác cũng phụ thuộc vào dữ liệu liên quan; không gán progress 8/10 cho 202, 303.

Trong ví dụ renderer mục 8, `readForWidget(appWidgetId)` là ranh giới để lookup đúng khóa học và account. WorkManager periodic fetch có thể gom theo account nhưng phải xử lý session/authorization riêng cho từng account.

### 13.2. Lưu cấu hình ở Room/DataStore

Một mapping có thể là:

~~~kotlin
data class WidgetAssignment(
    val appWidgetId: Int,
    val accountId: String,
    val courseId: String,
    val showPendingNotes: Boolean
)
~~~

Một ứng dụng thật cần lưu cấu hình này bền vững và có lifecycle cleanup. Khi widget bị xóa, `AppWidgetProvider.onDeleted(context, appWidgetIds)` cho phép dọn **những row cấu hình cụ thể**. Khi widget được restore từ backup, `onRestored(oldWidgetIds, newWidgetIds)` là cơ hội remap IDs.

Không giữ `appWidgetId` chỉ trong field của provider vì receiver/process có thể bị tạo lại. Và **không dùng appWidgetId làm account identity**; một widget ID được hệ thống gán có thể đổi khi restore, không chứng minh quyền truy cập.

### 13.3. Cấu hình widget khi người dùng ghim lần đầu

Khi widget có `android:configure` Activity để chọn khóa học:

1. Đọc `AppWidgetManager.EXTRA_APPWIDGET_ID` từ intent, kiểm tra khác `INVALID_APPWIDGET_ID`.
2. Đặt result mặc định `RESULT_CANCELED` cho trường hợp user back.
3. Chọn khóa học hợp lệ, lưu mapping `appWidgetId → account/course`.
4. Gọi update (hoặc enqueue render) **trước/sát khi** hoàn thành cấu hình; không giả định host luôn gửi `onUpdate` ngay sau configuration Activity.
5. Trả `RESULT_OK` kèm chính `appWidgetId` rồi finish.
6. Xử lý resize/reconfigure qua `onAppWidgetOptionsChanged` hoặc Glance size configuration khi cần.

Tài liệu Glance lưu ý rõ rằng khi configuration Activity được launch lúc tạo widget, hệ thống **không nhất thiết gửi** `ACTION_APPWIDGET_UPDATE` để cập nhật lần đầu; **configuration Activity chịu trách nhiệm kích hoạt update ban đầu**.

### 13.4. Khi account logout hoặc chuyển tài khoản

Một lỗi riêng tư nghiêm trọng:

~~~text
Widget 101 đang hiển thị:
  "Khóa học nội bộ của account-A"

Người dùng logout A, đăng nhập B.
Provider chỉ "return" vì không có session A.
Launcher tiếp tục hiển thị RemoteViews cũ của A.
~~~

**Cách đúng:** update widget thành **placeholder an toàn** ngay sau logout hoặc account switch, rồi mới cung cấp dữ liệu được phép hiển thị cho account mới. Không chỉ xóa cache trong process và kỳ vọng host tự làm trống RemoteViews đã nhận.

Người dùng có thể chụp màn hình home screen, launcher bên thứ ba có thể host widget; không hiển thị token, email đầy đủ, nội dung ghi chú riêng tư hoặc thông tin tài khoản nhạy cảm khi chưa xét mức độ phơi lộ phù hợp.

## 14. Widget lifecycle và các trạng thái hệ thống không được bỏ qua

| Sự kiện | Callback/cơ chế | Việc nên làm |
| --- | --- | --- |
| Widget đầu tiên được đặt | `onEnabled`, `onUpdate` theo host/platform | Khởi reconcile/periodic nếu cần, render dữ liệu local |
| Host yêu cầu update | `onUpdate(context, manager, ids)` | Render nhanh từ cached/Room thông qua công việc thích hợp |
| Widget đổi kích thước | `onAppWidgetOptionsChanged` | Render layout/size mode thích hợp |
| User chạm “Làm mới” | PendingIntent/action | Validate instance, enqueue one-time refresh |
| Repository commit progress mới | Domain event | Enqueue render cho widget liên quan |
| WorkManager sync ACK từ server | Room commit ACK | Cập nhật pending badge, không cần poll |
| Widget bị xóa | `onDeleted` | Xóa per-widget config, tránh giữ ID cũ |
| Widget cuối bị xóa | `onDisabled` | Hủy widget-specific periodic work |
| Widget được khôi phục từ backup | `onRestored` | Remap old IDs/new IDs, restore config rồi render |
| App process bị kill | Android/host giữ UI snapshot, state RAM mất | Đọc Room khi có trigger tiếp theo; không dựa singleton |
| App mở lại sau force-stop | Scheduler/app lifecycle có semantics riêng | Reconcile khi app có cơ hội chạy, không hứa chạy ngầm ngay |
| Mạng mất | Remote Worker chờ/retry | Render local vẫn có thể chạy |
| OS Doze/Standby | Scheduler có thể hoãn | Hiển thị lần cập nhật cuối, đừng coi chậm là mất dữ liệu |

### 14.1. AppWidgetProvider cũng là BroadcastReceiver

`onUpdate`, `onReceive` và các callbacks liên quan phải kết thúc nhanh. Nếu cần query Room nhiều bảng, fetch HTTPS hoặc tạo ảnh lớn, **schedule work**. Không chạy:

~~~kotlin
// CỐ TÌNH SAI: I/O trên BroadcastReceiver callback.
override fun onUpdate(
    context: Context,
    manager: AppWidgetManager,
    ids: IntArray
) {
    Thread.sleep(12_000)
    val json = fetchEverythingSynchronously()
    // ...
}
~~~

Một số tài liệu mô tả broadcast callbacks có budget chỉ khoảng **10 giây**; con số không phải lời hứa bạn có thể chạy đủ 9,9 giây trên mọi máy. Thiết kế đúng là callback nhanh và công việc dài đi qua cơ chế phù hợp. `goAsync()` chỉ cho kéo dài **có giới hạn** trong cùng broadcast, không thay WorkManager cho network/retry dài.

### 14.2. Không ghép WorkManager widget với notification service không cần thiết

Widget là UI nhỏ trên launcher; nó không buộc bạn tạo **foreground service** hay gửi notification mỗi lần render. Những APIs đó có quyền, notification channel, service type và policy riêng. Nếu chỉ đọc Room và gửi RemoteViews, việc khởi foreground service để cập nhật mỗi phút là không phù hợp.

### 14.3. Last-updated timestamp và trường hợp stale

Hiển thị:

~~~text
Tiến độ 8/10
2 ghi chú chờ đồng bộ
Dữ liệu trên thiết bị • Cập nhật lúc 10:03
~~~

Tách ý nghĩa:

- `lastLocalCommitAt`: thời điểm có dữ liệu mới trong Room.
- `lastRemoteFetchedAt`: thời điểm fetch server thành công.
- `lastWidgetRenderedAt`: thời điểm app gửi RemoteViews (nếu có lưu).
- `pendingSync`: dấu có mutation chưa được server ACK.

Không lấy `lastWidgetRenderedAt` làm bằng chứng đã fetch mạng. Một update widget thành công chỉ có thể **render lại snapshot cũ** nếu server chưa trả dữ liệu mới.

### 14.4. Kích thước, hiệu năng bitmap và IPC

RemoteViews/Glance truyền dữ liệu UI qua IPC tới host. Vì vậy:

- Tránh nhét nhiều ảnh bitmap lớn, không cần thiết vào widget.
- Dùng thumbnail/cached URI có quyền truy cập an toàn, size phù hợp.
- Tối ưu một số “size buckets” thay vì một layout khổng lồ cho mọi form factor.
- Test launcher khác nhau, điện thoại/tablet/foldable, font scaling và dynamic theme.
- Trên Android 17/API 37 trở lên, tài liệu Glance mô tả thêm ràng buộc image memory theo kích thước widget; kiểm tra size/memory budget cụ thể trên những thiết bị đó.
- Nếu host update lỗi, không xóa dữ liệu Room; có thể retry render theo chính sách giới hạn.

**Ghi nhớ:** Widget là nơi “nhìn nhanh”, không phải một cửa sổ thay thế toàn bộ Activity; cố nhồi quá nhiều thông tin và cập nhật dày đặc thường gây kết quả kém hơn.


## 15. Khi nhiều trigger tới gần nhau: freshness, race và lost wake-up

Các nguồn cập nhật có thể xảy ra **đồng thời**:

1. Người học hoàn thành một bài, Room commit revision 16.
2. Periodic Worker vừa bắt đầu đọc server với dữ liệu revision 15.
3. Người học bấm Làm mới trên widget 101.
4. WorkManager sync ACK ghi chú, số pending giảm từ 2 xuống 1.
5. Launcher gửi `onUpdate` vì widget được thêm, restored hoặc size thay đổi.

Nếu mỗi trigger đều fetch và render ngay lập tức mà không có chính sách, widget có thể **nhấp nháy, lùi progress hoặc gửi mạng dư thừa**.

### 15.1. Một timeline “render cũ đến sau”

~~~text
T0  Room: course-kotlin, completed=7/10, revision=15
T1  Render worker W15 đọc snapshot rev15 rồi chờ.
T2  User hoàn thành bài; Room commit 8/10, revision=16.
T3  Enqueue render worker W16 (sau commit rev16).
T4  W15 gửi RemoteViews "7/10".
T5  W16 đọc snapshot rev16 và gửi "8/10".
T6  Widget cuối cùng hiển thị "8/10".
~~~

Với **one-time unique render `APPEND_OR_REPLACE`**, trigger W16 có cơ hội xếp sau W15 thay vì bị `KEEP` bỏ qua. Nhưng nếu dùng **những WorkRequests độc lập chạy song song**, W15 có thể gửi layout cũ **sau** W16, khiến widget lùi lại 7/10.

Để tránh, chọn một hoặc kết hợp các chiến lược:

- **Serialize update per provider/instance** bằng work chain hoặc actor có owner rõ ràng.
- **Đọc snapshot mới nhất ở thời điểm render**, không mang bản Room entity cũ trong WorkManager.Data.
- **Coalesce burst** thành lần render cuối, nếu vẫn bảo đảm còn wake-up sau commit cuối.
- **So version/generation** trước khi gửi để không publish snapshot cũ hơn bản đã công bố.
- **Reconciliation** để phục hồi những lần queue/schedule bị mất khi process chết.

**Quan trọng:** Việc thấy W15 xuất hiện trước W16 trong log **không tự chứng minh** lệnh update thật tới host theo cùng thứ tự nếu có nhiều luồng xuất bản; mỗi nơi phát RemoteViews phải theo cùng ordering policy. Với UI widget, “last writer wins” chỉ an toàn khi last writer dùng **freshest snapshot**, không phải response cũ.

### 15.2. Một sai lầm với ExistingWorkPolicy.KEEP

~~~text
T0 Worker W15 đang RUNNING và đã đọc revision 15.
T1 Room commit revision 16.
T2 enqueueUniqueWork(KEEP, W16) bị bỏ vì W15 chưa xong.
T3 W15 publish revision 15 và return success.
T4 Không còn work render, Room vẫn revision 16.
~~~

Đây là **lost wake-up**: Room đúng nhưng launcher có thể hiển thị giá trị cũ tới lần trigger tiếp theo. Trong mô hình event-driven thuần, lỗi này có thể kéo dài không giới hạn.

**Cách khắc phục trong bài:** dùng `APPEND_OR_REPLACE` để enqueue bản render tiếp theo, hoặc một consumer/drain có cơ chế phát hiện generation mới sau khi render, kết hợp reconciliation. Khi lượng sự kiện lớn, cần tránh chain vô hạn và cân bằng chi phí.

### 15.3. Fetch server và render local không được tranh nhau ghi ngược Room

Ví dụ server trả progress 7/10 trong lúc user đã commit offline progress 8/10. Repository phải áp **merge/concurrency policy** chứ không `@Upsert` toàn bộ entity cũ làm Room lùi về 7/10. Nếu server có revision riêng, không so sánh mù với localRevision của thiết bị khác.

Widget renderer chỉ hiển thị dữ liệu Room đã được repository xác định hợp lệ. Nó **không được tự quyết định conflict** và không nên dùng timestamp hiển thị làm nguồn so revision.

### 15.4. Một “lần làm mới thành công” phải định nghĩa rõ

| Lớp | Bằng chứng | Có bảo đảm widget chứa dữ liệu mới nhất? |
| --- | --- | --- |
| Enqueue render work | WorkManager nhận request | **Không** |
| Worker bắt đầu | WorkInfo RUNNING | **Không** |
| Worker trả Result.success | Code renderer đã kết thúc theo contract | **Chưa đủ** nếu có race hoặc snapshot cũ |
| `AppWidgetManager.updateAppWidget` được gọi | App đã gửi một RemoteViews | Không bảo đảm host vẽ ngay |
| RemoteViews chứa Room revision mục tiêu | Renderer đã đọc đúng snapshot | Có bằng chứng nội dung request, không chứng minh launcher apply tức thời |
| Host hiển thị cuối cùng đúng tiến độ | Kiểm tra UI/instrumentation | Bằng chứng trải nghiệm tại thời điểm quan sát |

**Test correctness** nên tập trung vào snapshot/version cuối và request gửi tới host; **test UI host** kiểm tra hiển thị trên các launcher/thể loại thiết bị có hỗ trợ. Không ép định nghĩa “phải render xong ở giây thứ 3” thành điều kiện logic của mọi test.

## 16. Kiểm thử chiến lược: tách logic, WorkManager và launcher

### 16.1. Ba cấp độ test

| Lớp test | Câu hỏi | Hướng kiểm thử |
| --- | --- | --- |
| **Decision/policy test** | Sự kiện nào chọn render, remote fetch, periodic hoặc không làm gì? | Kotlin unit tests với fake scheduler |
| **Renderer/data test** | Snapshot từ Room đúng course/account và gửi đúng appWidgetId/version? | Fake snapshot reader + fake publisher/instrumentation |
| **Scheduling/integration test** | WorkManager constraints, unique work, retry; widget host nhận RemoteViews? | `work-testing` + TestDriver + AppWidgetHost/device tests |

Dùng **test có điều khiển** thay vì `Thread.sleep(3000)`. Với WorkManager, `WorkManagerTestInitHelper` và `TestDriver` có thể kích hoạt constraints/delay. Với Room, dùng Flow/DAO và Fake Repository. Với UI launcher, nhận diện khác biệt OEM/launcher.

### 16.2. Tách presenter/publisher để unit test dễ hơn

~~~kotlin
data class WidgetDisplay(
    val appWidgetId: Int,
    val courseTitle: String,
    val progressLabel: String,
    val pendingLabel: String,
    val sourceRevision: Long
)

interface WidgetDisplayReader {
    suspend fun readDisplay(appWidgetId: Int): WidgetDisplay?
}

interface WidgetDisplayPublisher {
    suspend fun publish(display: WidgetDisplay)
}

class WidgetUpdateCoordinator(
    private val reader: WidgetDisplayReader,
    private val publisher: WidgetDisplayPublisher
) {
    suspend fun render(appWidgetId: Int) {
        val display = reader.readDisplay(appWidgetId)
            ?: return

        publisher.publish(display)
    }
}
~~~

**Sản phẩm thật** sẽ có implementation `WidgetDisplayReader` đọc Room/per-widget config và `WidgetDisplayPublisher` chuyển `WidgetDisplay` thành RemoteViews hoặc Glance state. Vì vậy test nghiệp vụ không cần launcher thật, còn instrumentation kiểm tra adapter platform.

### 16.3. Test deterministic không dùng thời gian chờ cứng

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class WidgetUpdateCoordinatorTest {

    @Test
    fun nextRenderUsesLatestCommittedRevision() = runTest {
        var current = WidgetDisplay(
            appWidgetId = 101,
            courseTitle = "Kotlin",
            progressLabel = "7/10",
            pendingLabel = "2 ghi chú chờ đồng bộ",
            sourceRevision = 15
        )

        val published = mutableListOf<WidgetDisplay>()

        val reader = object : WidgetDisplayReader {
            override suspend fun readDisplay(
                appWidgetId: Int
            ): WidgetDisplay? {
                return if (appWidgetId == 101) current else null
            }
        }

        val publisher = object : WidgetDisplayPublisher {
            override suspend fun publish(
                display: WidgetDisplay
            ) {
                published += display
            }
        }

        val coordinator = WidgetUpdateCoordinator(
            reader, publisher
        )

        coordinator.render(101)
        current = current.copy(
            progressLabel = "8/10",
            pendingLabel = "1 ghi chú chờ đồng bộ",
            sourceRevision = 16
        )
        coordinator.render(101)

        assertEquals(2, published.size)
        assertEquals(15L, published[0].sourceRevision)
        assertEquals(16L, published[1].sourceRevision)
        assertEquals("8/10", published.last().progressLabel)
        assertEquals(
            "1 ghi chú chờ đồng bộ",
            published.last().pendingLabel
        )
    }
}
~~~

Test chứng minh **coordinator đọc snapshot mới ở mỗi lượt**. Nó **chưa** chứng minh WorkManager tự sắp xếp hai lượt đúng thứ tự vì test gọi trực tiếp. Điều này cần test integration riêng.

### 16.4. Race có điều khiển: W15 chờ, W16 được enqueue

Để chứng minh không có lost wake-up, dùng fake publisher có gate `CompletableDeferred`:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

class PausedWidgetPublisher : WidgetDisplayPublisher {

    val firstPublishEntered = CompletableDeferred<Unit>()
    val releaseFirstPublish = CompletableDeferred<Unit>()

    val displays = mutableListOf<WidgetDisplay>()
    private var first = true

    override suspend fun publish(display: WidgetDisplay) {
        if (first) {
            first = false
            firstPublishEntered.complete(Unit)
            releaseFirstPublish.await()
        }
        displays += display
    }
}
~~~

Kịch bản integration:

~~~text
Seed Room: revision 15, progress 7/10.
Start W15 (đã đọc snapshot rev15).
Await firstPublishEntered (W15 đang giữ).
Commit Room rev16, progress 8/10.
Enqueue W16 theo chính sách thật.
Release W15.
Chờ WorkManager xử lý W16.
Assert last published.sourceRevision=16.
Assert last published.progressLabel="8/10".
~~~

Đây là **kịch bản sư phạm**, chưa phải class WorkManager test đầy đủ. Cần cấu hình thật `StudyWidgetRenderWorker` + `ExistingWorkPolicy` và fake WorkerFactory để tạo gate. Không dùng `Thread.sleep`; kiểm tra **bản cuối**.

**Negative test:** Nếu đổi scheduler sang `ExistingWorkPolicy.KEEP` mà W15 không đọc lại trạng thái cuối, test phải **phát hiện** widget chỉ có revision 15.

### 16.5. WorkManagerTestInitHelper/TestDriver

~~~kotlin
// PSEUDOCODE: các bước scheduling test với WorkManager test mode.
val context = ApplicationProvider
    .getApplicationContext<Context>()

val config = Configuration.Builder()
    .setExecutor(SynchronousExecutor())
    .build()

WorkManagerTestInitHelper.initializeTestWorkManager(
    context,
    config
)

val manager = WorkManager.getInstance(context)

// Enqueue request thử nghiệm có network constraint,
// dùng Fake/MarkerWorker để tránh backend thật.
manager.enqueue(request).result.get()

val driver = checkNotNull(
    WorkManagerTestInitHelper.getTestDriver(context)
)

driver.setAllConstraintsMet(request.id)

// Với periodic request và test chu kỳ tiếp theo:
// driver.setPeriodDelayMet(periodicRequest.id)
~~~

- `setAllConstraintsMet` kích hoạt constraints trong test, không thay network ngoài đời.
- `setPeriodDelayMet` dành cho lượt periodic; **không chờ SUCCEEDED**, vì periodic tiếp tục được lên lịch.
- `SynchronousExecutor` phù hợp trường hợp đơn giản. Worker coroutine/Room bất đồng bộ vẫn cần chờ điều kiện bằng Flow/await.
- Test dùng IDs riêng, cleanup; khi test **render local**, không gắn network constraint không cần thiết.

### 16.6. Kiểm tra PendingIntent, ID và accessibility

1. PendingIntent đúng **component, action và widget ID**.
2. Widget 101 chỉ refresh scope 101 hoặc một remote fetch dùng chung theo account đã xác minh.
3. Nhiều taps liên tiếp được coalesce theo policy.
4. Không yêu cầu `POST_NOTIFICATIONS` chỉ để cập nhật widget.
5. Logout phải render **placeholder**, không để lại account A.
6. Widget ID bị xóa thì action được bỏ qua.
7. Mở khóa học bằng PendingIntent tới Activity **trực tiếp**, Activity kiểm tra quyền.
8. TalkBack đọc được nhãn, vùng chạm phù hợp kích thước.

### 16.7. API/device/host matrix

| Nhóm | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| Android cũ còn hỗ trợ | Widget simple RemoteViews | Render theo API hỗ trợ |
| Android 12/API 31+ | `RemoteCollectionItems` | Collection và click items đúng |
| Android 15/API 35+ | Legacy collection APIs deprecated | Có API mới/compat phù hợp |
| Android 17/API 37+ | Bitmap memory budget | Không vượt payload limit |
| Launcher mặc định/OEM | Resize | Layout không bị cắt chữ nghiêm trọng |
| App offline | Local progress commit | Render cache vẫn hoạt động |
| Doze/Standby | Periodic có thể bị hoãn | Không báo remote success khi chưa fetch |
| Process recreation | Receiver/Worker chạy lại | Đọc Room; không lệ thuộc singleton |
| Thêm/xóa instances | onEnabled/onDeleted/onDisabled | Không leak config/work |


## 17. Chẩn đoán lỗi và đo chất lượng cập nhật

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `updatePeriodMillis=60000` nhưng không chạy hằng phút | Giới hạn 30 phút | Chọn event/WorkManager, không kỳ vọng 1 phút |
| Periodic WorkManager chạy trễ | Doze/constraints/standby | Quan sát WorkInfo; không dùng SLA cứng |
| Room đã 8/10, widget vẫn 7/10 | Chưa enqueue render, lost wake-up, cache cũ | Trace revision commit → work → publisher |
| Worker SUCCEEDED nhưng widget cũ | Sai ID/revision, host chưa apply, thiếu Glance update | Kiểm tra ID và lệnh push UI |
| Glance state đổi, UI không đổi | Quên `update/updateAll` | Gọi update sau ghi state |
| Hai widgets đều hiện course Kotlin | Mất mapping per-widget | Đọc đúng `appWidgetId → courseId` |
| Logout còn lộ course account A | Chưa gửi placeholder | Render trạng thái an toàn ngay |
| Refresh bấm nhanh gây nhiều HTTP | Không coalesce | Unique one-time policy |
| Work mới mất khi work cũ RUNNING | `KEEP` lost wake-up | Chain/drain/reconciliation |
| Local render không chạy khi offline | Gắn network constraint sai | Tách render local khỏi remote fetch |
| Collection không thay đổi | Dùng sai API refresh | Xem `RemoteCollectionItems` vs legacy |
| Host lỗi khi ảnh lớn | RemoteViews/bitmap memory | Thumbnail, URI, giảm kích thước |
| Widget trống sau restore | ID cũ chưa remap | `onRestored(oldIds,newIds)` |
| Widget chỉ hiện sau mở app | Chưa xử lý onUpdate/config | Trigger render khi được tạo |
| Work vẫn chạy khi không còn widget | Không cancel periodic widget-only | `onDisabled` và reconcile |
| UI tự động mở sai bài | PendingIntent dùng extras/ID sai | Tách requestCode, validate account/course |

### 17.1. Log metadata vừa đủ, không in nội dung người dùng

~~~text
event_id              = lesson-completed-201
provider              = study-widget
app_widget_id          = 101
source                 = local_commit
room_revision         = 16
requested_render_work  = render-16
work_state            = SUCCEEDED
published_revision    = 16
pending_notes         = 1
result                = UPDATE_REQUESTED
~~~

Đối với production, account/course IDs có thể cần pseudonymization theo chính sách. Không log token, email đầy đủ, nội dung ghi chú, JSON cá nhân hoặc authorization headers.

**Không suy từ `UPDATE_REQUESTED` rằng launcher đã vẽ đúng ở thời điểm đó.** Để kiểm chứng giao diện thật, cần host UI/instrumentation test.

### 17.2. Phân biệt bốn chỉ tiêu

1. **Correctness:** Widget được yêu cầu hiển thị đúng course, revision, progress, pending badge. Không xuất bản snapshot cũ sau mới nếu hệ thống đòi ordering.
2. **Freshness:** Độ trễ từ Room commit đến host nhận/hiển thị bản mới.
3. **Network freshness:** Dữ liệu trong Room có được server cập nhật gần đây hay chưa? Render lại không tạo một lần remote fetch.
4. **Energy/privacy:** Số lần đánh thức process, request, bitmap IPC và thông tin nhạy cảm bị phơi trên launcher.

Một bài test `WorkInfo.SUCCEEDED` **không thay** tất cả chỉ tiêu này. Hãy xác định điều kiện thành công cho từng loại test, rồi đo độ trễ và pin bằng công cụ phù hợp.

## 18. Bài thực hành: chọn lịch cập nhật widget tiến độ học tập

### Dữ kiện chung của bài

Ứng dụng có **hai widget instances** trên launcher:

~~~text
Widget 101 -> account-A, course-kotlin
Widget 202 -> account-A, course-android

Tại 10:00:
  course-kotlin:  completed=7/10, localRevision=15
  course-android: completed=3/8,  localRevision=4
  account-A:      pendingNotes=2

Room giữ dữ liệu local đã commit.
Backend chỉ truy cập qua HTTPS.

Yêu cầu:
  - Hoàn thành bài trong app -> widget đổi theo sự kiện.
  - App không mở -> refresh server tối đa vài lần/giờ.
  - Nút Làm mới riêng cho từng widget.
  - Không gửi network mỗi 60 giây.
  - Logout không để thông tin account-A còn trên launcher.
~~~

**Thời điểm trong bài là thời điểm sự kiện**, không phải mốc WorkManager được cam kết phải chạy. Các phần A–F là **câu hỏi/ca độc lập** trừ khi đề nêu rõ timeline liên tục.

### Phần A — chọn cơ chế

Đề xuất một cơ chế cho từng yêu cầu:

1. **A1:** App đang mở, user hoàn thành bài Kotlin từ 7/10 lên 8/10 lúc 10:01; Room đã commit revision 16.
2. **A2:** Mỗi giờ thử kiểm tra server có bài mới, kể cả khi app không mở.
3. **A3:** User chạm **Làm mới** trên widget 101 khi có mạng.
4. **A4:** User chạm Làm mới nhưng đang offline.
5. **A5:** Widget chỉ hiển thị lịch học ngày mai và ít thay đổi.
6. **A6:** PM yêu cầu redraw toàn bộ widget **đúng mỗi 60 giây** khi app ở background.
7. **A7:** Một ghi chú vừa được WorkManager ACK, pending count giảm 2→1 trong Room.
8. **A8:** Widget cuối của provider bị xóa.

**Yêu cầu:** Chọn `updatePeriodMillis`, event-driven update, one-time/periodic WorkManager hoặc không cần công việc nền. Giải thích việc nào cần network và phần nào có thể bị hệ thống trì hoãn.

### Phần B — tính và so giới hạn

1. `updatePeriodMillis="60000"` có kích hoạt `onUpdate` chính xác mỗi phút không?
2. `updatePeriodMillis="1800000"` tương đương bao nhiêu phút?
3. `updatePeriodMillis="0"` có chặn **mọi** cách cập nhật widget không?
4. `PeriodicWorkRequestBuilder<Worker>(5, MINUTES)` có hợp lệ theo giới hạn repeat không?
5. `PeriodicWorkRequestBuilder<Worker>(15, MINUTES)` có bảo đảm chạy đúng 10:15, 10:30, 10:45 không?
6. Nếu hai widgets fetch riêng mỗi 15 phút, tính **số request lý thuyết**/giờ. Nếu gom một fetch chung theo account, còn bao nhiêu (bỏ qua retry/hoãn)?
7. Khi server chưa truy cập được, có nên chặn render progress vừa commit local tới khi có mạng không?

### Phần C — race cập nhật theo revision

Đây là **một timeline riêng**:

~~~text
T0  Widget 101 hiện Kotlin 7/10, Room revision 15.
T1  W15 bắt đầu render, đọc snapshot rev15, chưa publish.
T2  User hoàn thành bài, Room commit 8/10, revision 16.
T3  Scheduler enqueue render cho revision 16.
T4  W15 được release, publish rev15 và kết thúc.
T5  W16 chạy sau, đọc Room rev16, publish 8/10.
~~~

1. Nếu T3 dùng `ExistingWorkPolicy.KEEP` trong lúc W15 unfinished, điều gì có thể xảy ra?
2. `APPEND_OR_REPLACE` giúp gì trong mô hình unique work?
3. Vì sao phải coalesce nếu user tick liên tiếp 100 mục?
4. Sau T5, test cần assert điều gì? Có cần “đúng 3 giây” không?
5. Nếu W15/W16 chạy **song song độc lập**, làm gì để W15 không publish **sau** W16?

### Phần D — nhiều instances và logout

1. Widget 101 hiển thị `course-kotlin`, widget 202 hiển thị `course-android`. Có được gán 8/10 cho 202 khi Kotlin đổi không?
2. Khi account-A logout, chỉ xóa Room cache trong process mà **không** update RemoteViews có an toàn không?
3. Nếu xóa widget 101 nhưng còn 202, có nên hủy mọi periodic refresh provider?
4. Khi widget cuối bị xóa, cancel loại WorkManager nào? Có hủy WorkManager sync ghi chú độc lập của app không?
5. Widget restore từ backup có thể đổi `appWidgetId` không? Callback nào giúp remap?
6. Có được mở course từ PendingIntent mà không kiểm tra authorization vì courseId xuất phát từ widget không?

### Phần E — Glance và collection

1. Sau `updateAppWidgetState`, gọi API Glance nào để gửi UI mới cho launcher?
2. Có thể nhúng nguyên xi Activity Compose Material3 vào Glance widget không?
3. API nào dùng thay `RemoteViewsFactory` trong nhiều collection widgets từ Android 12/API 31?
4. Hai API legacy nào bị deprecated từ Android 15/API 35?
5. Vì sao nên hạn chế bitmap và full updates đối với widget có 30 dòng?

### Phần F — tự viết test plan

Viết **ít nhất mười** test cases dạng *setup → trigger → observable result*, phải bao gồm:

- Floor 30 phút `updatePeriodMillis`.
- Periodic 15 phút nhưng không exact.
- Room commit local khi offline.
- Manual refresh khi online/offline.
- Hai widget IDs với khóa học khác nhau.
- Glance state write nhưng quên update.
- Race `KEEP` lost wake-up.
- Logout phải xóa nội dung account A trên host.
- Widget xóa/khôi phục.
- Widget cuối bị xóa thì widget-only work bị cancel.
- Receiver không block.
- Collection API mới và fallback tương thích.

Tự lập bảng quyết định/trạng thái trước khi xem đáp án; đừng dùng số liệu từ hai tình huống độc lập như một timeline cộng dồn.


## 19. Tự đối chiếu bài thực hành

### Đáp án A — chọn trigger đúng mục tiêu

| Ca | Lựa chọn | Có fetch network ngay không? | Giải thích |
| --- | --- | --- | --- |
| **A1** | **Event-driven local render** sau Room commit revision 16 | **Không cần** | Widget 101 đọc progress 8/10 đã có trong Room |
| **A2** | **Periodic WorkManager**, ví dụ một giờ/lần, constraints mạng | **Có khi đủ điều kiện** | Lịch chạy xấp xỉ, không hứa đúng đầu mỗi giờ |
| **A3** | **One-time WorkManager** cho manual remote refresh, sau commit Room trigger render | **Có khi network hợp lệ** | User trigger; có thể coalesce taps trùng |
| **A4** | Giữ cached widget, enqueue one-time constrained work, có thể render cache ngay | **Chưa** | Không tự đánh dấu server đã cập nhật khi offline |
| **A5** | `updatePeriodMillis` coarse 30–60 phút, hoặc `0` + event-driven khi sửa lịch | Thường **không cần** mỗi lần | Dữ liệu ít đổi, tránh network dư |
| **A6** | **Không có scheduler bảo đảm redraw mỗi 60 giây** trong trường hợp app nền phổ thông | **Không dùng polling** | Cần đổi yêu cầu sản phẩm hoặc UI/clock API phù hợp |
| **A7** | **Event-driven local render** sau Room ACK commit | **Không cần fetch thêm** | Badge 2→1 đã nằm trong Room |
| **A8** | Hủy **widget-specific periodic work** | Không | Không hủy note sync độc lập của app |

**Giải thích A1:** Room revision 16 là dữ liệu local đã commit; renderer dùng đúng `appWidgetId=101`. Widget 202 vẫn tiến độ Android 3/8. Nếu WorkManager render bị hoãn, App UI chính vẫn hiển thị 8/10 từ Flow; widget sẽ hội tụ khi update được thực thi.

**Giải thích A3/A4:** Nút Làm mới **không phá** constraints. Khi offline, user vẫn có thể nhìn dữ liệu cũ và thời điểm cập nhật trước. One-time WorkManager được enqueue và có thể chạy khi có mạng; không giả định thời điểm chính xác.

**Giải thích A5:** Nếu app đã có event cập nhật lịch học, có thể không cần periodic. Nếu server có thay đổi độc lập và muốn rà mỗi giờ, periodic một giờ có lý hơn một lịch mỗi phút.

### Đáp án B — số liệu và giới hạn

**B1.** **Không.** `60000 ms` = 1 phút nhưng `updatePeriodMillis` có **floor 30 phút**; không hứa `onUpdate` mỗi phút.

**B2.** `1800000 ms / 1000 / 60 = 30 phút`.

**B3.** **Không.** Giá trị `0` chỉ tắt cập nhật **định kỳ tự động qua metadata**. App vẫn có thể update qua `AppWidgetManager`, Glance, user action, host event và WorkManager.

**B4.** **Không hợp lệ** theo repeat interval của WorkManager periodic; phải từ 15 phút trở lên. Nếu cần một tác vụ chạy một lần sau 5 phút, đó là **one-time work có initial delay** nhưng cũng không hứa chạy chính xác đúng phút thứ 5.

**B5.** **Không.** 15 phút là giới hạn tối thiểu, không phải chu kỳ cron chính xác. Doze/standby/constraints có thể làm chậm hoặc bỏ qua một lượt.

**B6.** Tính **lý thuyết** trong điều kiện scheduler thật sự chạy đủ mọi lượt, không retry: 60/15 = 4 lượt/giờ. Hai widgets fetch riêng: 4×2 = **8 requests/giờ**. Gom một remote fetch theo account: **4 requests/giờ**, sau đó render cả hai instances nếu dữ liệu thay đổi. Ngoài đời, con số có thể ít hơn do trì hoãn, hoặc nhiều hơn nếu retry/những trigger khác.

**B7.** **Không.** Render local dùng dữ liệu Room đã commit, không cần network. Fetch remote mới có constraints mạng.

### Đáp án C — race rev15→rev16

**C1.** Nếu dùng `KEEP` trong khi W15 RUNNING, yêu cầu W16 có thể **bị bỏ**. W15 gửi 7/10 rồi kết thúc, Room đã revision 16 nhưng widget còn 7/10. Đó là “lost wake-up”.

**C2.** `APPEND_OR_REPLACE` trong mô hình one-time unique chain cho W16 cơ hội chạy **sau** W15 và đọc Room mới nhất. Khi W16 đọc revision 16, nó xuất 8/10. Đây là trade-off có thể tạo backlog.

**C3.** 100 triggers tức thời không nên tạo 100 network fetch hay 100 full RemoteViews lớn. Dùng coalesce/debounce/generation và khả năng drain/reconcile để giữ **lần cuối có dữ liệu mới nhất**.

**C4.** Assert snapshot/publisher cuối đúng `appWidgetId=101`, `course-kotlin`, `revision=16`, `progressLabel="8/10"`. Nếu ACK note pending đồng thời trong **cùng ca**, kiểm tra count theo dữ liệu đã commit tại thời điểm render. **Không** assert Worker chạy đúng 3 giây; dùng Flow/await với timeout guard khi cần.

**C5.** Serialize publication hoặc kiểm tra generation/sourceRevision ngay trước publish; không để request cũ publish sau bản mới. Có thể dùng một chuỗi unique work per provider/instance hoặc một actor làm owner cho thứ tự update. Cần test race thay vì chỉ nhìn log.

**Bảng trạng thái phần C:**

| Mốc | Room revision | Room progress | Yêu cầu widget gần nhất | Trạng thái mong đợi |
| --- | ---: | --- | --- | --- |
| T0 | 15 | 7/10 | Đang hiển thị 15 | 7/10 |
| T1 | 15 | 7/10 | W15 giữ snapshot 15 | Chưa đổi |
| T2 | **16** | **8/10** | W15 chưa publish | Có dữ liệu local mới |
| T3 | 16 | 8/10 | W16 được enqueue | Phải còn đường cập nhật |
| T4 | 16 | 8/10 | W15 publish 15 | Có thể tạm hiện 7/10 |
| T5 | 16 | 8/10 | W16 publish 16 | **8/10** |

**Không kết luận data loss** nếu T4 tạm thấy 7/10 trong khi Room vẫn 8/10; lỗi trở thành nghiêm trọng khi T5 không còn đường update hoặc snapshot cũ đè lên sau snapshot mới và **không có recovery**.

### Đáp án D — widget IDs và quyền dữ liệu

**D1.** **Không.** Widget 101 ánh xạ Kotlin, 202 ánh xạ Android; phải đọc đúng `appWidgetId → courseId`. 202 giữ 3/8 trong dữ kiện bài.

**D2.** **Không an toàn.** Host có thể giữ `RemoteViews` cũ dù process app đã xóa cache. Phải **gửi placeholder an toàn** cho widget liên quan và ngăn các Worker của session cũ publish lại dữ liệu A.

**D3.** **Không.** Khi widget 202 còn tồn tại, provider vẫn có đối tượng hiển thị; cần giữ periodic refresh nếu sản phẩm yêu cầu. Có thể giảm scope/cancel per-widget state của 101.

**D4.** Khi không còn widget, hủy **periodic refresh chỉ phục vụ widget**. **Không hủy** WorkManager đồng bộ ghi chú offline của domain, vì dữ liệu còn cần server ACK ngay cả khi user không đặt widget.

**D5.** **Có.** Sau restore, widget IDs có thể thay đổi; `onRestored(oldWidgetIds,newWidgetIds)` giúp remap các cấu hình đã lưu theo ID cũ.

**D6.** **Không.** PendingIntent chuyển người dùng vào Activity, nhưng quyền đọc khóa học vẫn phải được kiểm tra bằng session/authorization hợp lệ; widget ID/course ID chỉ là routing hint.

### Đáp án E — Glance/collection

**E1.** Gọi `StudyGlanceWidget().update(context, glanceId)` hoặc `updateAll(context)` sau `updateAppWidgetState`; chỉ ghi Preferences không đủ đẩy UI tới host.

**E2.** **Không.** Glance có bộ composables riêng, dịch thành RemoteViews; không thể nhét nguyên UI Material3 Activity vào widget.

**E3.** `RemoteViews.setRemoteAdapter(viewId, RemoteViews.RemoteCollectionItems)` từ **API 31**. Với minSdk thấp, dùng fallback/compat đúng version.

**E4.** `AppWidgetManager.notifyAppWidgetViewDataChanged` và `RemoteViews.setRemoteAdapter(viewId, Intent)` bị deprecated ở **API 35**. Legacy pipeline vẫn cần cân nhắc cho backward compatibility khi chưa dùng compat/new API.

**E5.** Payload RemoteViews/bitmap qua IPC có giới hạn và chi phí CPU/memory; collection lớn với ảnh làm host nặng, tăng pin, có thể gây lỗi. Chỉ push data khi thay đổi; dùng thumbnails/cached URIs và test size/host cụ thể.

### Đáp án F — ma trận test mẫu

| Test | Setup | Trigger | Kỳ vọng |
| --- | --- | --- | --- |
| **F01** | Widget metadata `updatePeriodMillis=60000` | Chạy ở host thử nghiệm | Không kỳ vọng một callback mỗi phút; kiểm tra floor/đọc metadata |
| **F02** | Periodic WorkManager interval 15m | TestDriver kích hoạt chu kỳ | Worker được chạy khi constraints thỏa; không chờ terminal SUCCEEDED |
| **F03** | Room 7/10, offline | User commit 8/10 | Renderer đọc 8/10, không bị block bởi mạng |
| **F04** | Widget 101, online | Tap refresh | Một one-time work phù hợp, server commit → render |
| **F05** | Widget 101, offline | Tap refresh | Cached UI tồn tại, work chờ network, không báo success giả |
| **F06** | Widget 101 Kotlin, 202 Android | Kotlin thay đổi | 101 được cập nhật đúng; 202 không đổi sai |
| **F07** | Glance Preferences đã ghi title B | Không gọi update | Host không tự được push UI mới; gọi update thì request mới có |
| **F08** | W15 đang RUNNING | Commit rev16 rồi enqueue KEEP | Test phát hiện thiếu W16/không có update rev16 |
| **F09** | AppWidgetHost đang hiện dữ liệu A | Logout A | RemoteViews placeholder ghi đè nội dung A |
| **F10** | Widget 101 bị xóa | Tap action cũ | Provider bỏ qua ID không còn tồn tại |
| **F11** | Old ID 101 sau restore thành ID 505 | Gọi onRestored | Mapping chuyển đúng, renderer đọc đúng course |
| **F12** | Không còn widget nào | onDisabled/reconcile | Cancel widget-only periodic, vẫn giữ domain sync |
| **F13** | Provider.onUpdate được gọi | Room/API chậm | Receiver enqueue work nhanh, không block main |
| **F14** | Widget list API 31+ | Dataset mới | `RemoteCollectionItems` cập nhật list đúng |
| **F15** | Widget list API cũ còn hỗ trợ | Dataset mới | Fallback RemoteViewsFactory/compat hoạt động |
| **F16** | User tap nhanh 5 lần cùng widget | Refresh action | Coalesce request trùng, không gửi 5 fetch vô ích |
| **F17** | Remote Worker sync note ACK | Room pending 2→1 | Event-driven render badge 1 |
| **F18** | Server trả snapshot cũ hơn local dirty | Remote refresh | Repository không ghi lùi Room, widget giữ phiên bản hợp lệ |
| **F19** | Bitmap lớn trên host/API mới | Update | Không vượt memory budget, không crash launcher |
| **F20** | Process bị hệ thống hủy sau commit | App/host có trigger phục hồi | Reconciliation render revision mới nhất |

**Ghi chú nghiệm thu:** Những test F01/F02 đo **lịch/cơ chế**, F03–F20 đo **nội dung/khôi phục/bảo mật**. Không lấy một test scheduling để khẳng định toàn hệ thống đã đồng bộ server chính xác.

## 20. Anti-patterns và cách sửa

| Cách làm sai | Vấn đề | Hướng thay |
| --- | --- | --- |
| `updatePeriodMillis=1000` để refresh mỗi giây | Bị giới hạn không dưới 30 phút | Event-driven/coarse periodic hoặc UI clock |
| Tạo periodic work 1 phút | Vi phạm minimum 15 phút | Tái xét yêu cầu |
| Cho rằng periodic 15 phút là exact alarm | Hệ thống có thể hoãn/skip | Thiết kế eventual freshness |
| Dùng FGS chạy liên tục chỉ để redraw widget | Tốn pin, policy không phù hợp | Event + WorkManager |
| Network trong `onUpdate` | Receiver bị timeout/ANR | Enqueue Worker, callback trả nhanh |
| Chỉ ghi Room rồi mong launcher tự recompose | Widget host không collect Room Flow | Gọi explicit widget update |
| Ghi Glance state nhưng quên `update` | UI host không nhận RemoteViews mới | Gọi update sau state write |
| Fetch một lần cho mỗi widget ID dù chung account | Request trùng, tốn pin | Fetch chung, render theo ID |
| Dùng `KEEP` cho every local revision event | Có thể bỏ render của revision mới | Chain/drain/reconciliation |
| Tạo vô hạn `APPEND_OR_REPLACE` jobs từ nhiều events | Queue lớn, IPC dư | Debounce/coalesce/generation |
| Renderer mang bản Room entity cũ trong WorkData | Publish stale snapshot | Đọc DB latest lúc render |
| Bỏ qua widget update khi user logout | Host giữ nội dung cũ | Gửi placeholder xóa dữ liệu riêng |
| Dùng appWidgetId làm identity của account | Restore/reuse/permission sai | Mapping bền vững + authorization |
| Dùng BroadcastReceiver để start Activity gián tiếp | Background activity trampoline restrictions | PendingIntent.getActivity trực tiếp |
| Gửi bitmap lớn mỗi phút | IPC/memory/pin cao | Thumbnail, URI, giảm tần suất |
| Dùng API collection legacy cho mọi thiết bị mới | API 35 deprecated | RemoteCollectionItems/compat |
| Bỏ kiểm tra `onRestored` khi lưu per-widget config | ID cũ hỏng, widget trống | Remap old→new |
| Hủy WorkManager domain sync khi không còn widget | Mất tiến độ đồng bộ dữ liệu app | Chỉ cancel widget-specific jobs |

## 21. Checklist trước khi nghiệm thu widget

### 21.1. Cơ chế cập nhật

- [ ] Nêu rõ widget phải đổi **vì sự kiện** hay **theo lịch**; không lẫn hai yêu cầu.
- [ ] `updatePeriodMillis` dùng `0` hoặc ít nhất 30 phút, không giả định đúng mốc.
- [ ] Periodic WorkManager dùng repeat interval từ 15 phút và constraints hợp lý.
- [ ] Render local không bị cản bởi network constraints không cần thiết.
- [ ] Remote fetch chung theo account/source khi nhiều widget cùng dùng dữ liệu.
- [ ] User tap refresh dùng one-time work, có coalescing/anti-spam phù hợp.
- [ ] Có cơ chế chống lost wake-up khi work đang RUNNING mà dữ liệu mới commit.
- [ ] Khi quá nhiều events, có debounce/batch để tránh queue update quá lớn.
- [ ] Có reconciliation khi process crash sau commit trước enqueue.
- [ ] Không có foreground service/timer mỗi giây chỉ để vẽ lại widget.

### 21.2. Dữ liệu, UI, account

- [ ] Widget đọc Room/source of truth, không lưu business state chỉ trong receiver.
- [ ] `appWidgetId` hoặc `GlanceId` được map tới course/account đúng.
- [ ] Host được gửi update rõ ràng sau thay đổi, kể cả với Glance state.
- [ ] Khi logout/account switch, nội dung cũ bị ghi đè bằng placeholder an toàn.
- [ ] ID bị xóa/restore được cleanup/remap; không tin PendingIntent cũ.
- [ ] Nội dung riêng tư, token, ghi chú nhạy cảm không hiện trên home screen trái chính sách.
- [ ] Taps dẫn tới Activity được kiểm tra authorization/route.
- [ ] Có nhãn “Trên thiết bị/Chờ đồng bộ” khi server chưa ACK.
- [ ] Widget nhỏ/lớn/font scaling/TalkBack/launcher OEM hiển thị ổn.
- [ ] Bitmap memory và số full updates nằm trong budget phù hợp.

### 21.3. Kiểm thử và phát hành

- [ ] Test chính sách trigger, periodic floor, cancellation và WorkManager constraints.
- [ ] Test race W15→W16 có fake publisher/điểm chờ, không chỉ sleep.
- [ ] Test Android API 31+ collections và fallback trên API cũ.
- [ ] Test API 35+ deprecations không biến thành crash.
- [ ] Test launcher với app offline, Doze, process recreation và restore.
- [ ] Test nhiều widget instances/account switch và widget cuối bị xóa.
- [ ] Quan sát WorkInfo **và** snapshot nghiệp vụ, không dùng một Boolean “đã cập nhật” mơ hồ.
- [ ] Log chỉ metadata an toàn, không ghi token hoặc dữ liệu cá nhân.
- [ ] Đã kiểm tra manifest/provider XML, resource IDs, pending intents trên release-like build.
- [ ] Đã phân biệt độ trễ/độ mới của widget với tính đúng của Room/server.

## 22. Tổng kết và nguồn đọc thêm

### Sơ đồ lựa chọn

~~~mermaid
flowchart TD
    A["Dữ liệu widget cần cập nhật"] --> B{"Đã có sự kiện thay đổi dữ liệu local?"}
    B -->|"Có"| C["Room commit -> render theo event"]
    B -->|"Không"| D{"Người dùng yêu cầu làm mới?"}
    D -->|"Có"| E["One-time WorkManager nếu cần network"]
    D -->|"Không"| F{"Cần rà server khi app không mở?"}
    F -->|"Có"| G["Periodic WorkManager >= 15 phút, không exact"]
    F -->|"Không"| H["Widget ít đổi: metadata coarse hoặc 0"]
    C --> I["Đọc Room snapshot/latest revision"]
    E --> J["Remote fetch/commit Room"]
    G --> J
    J --> I
    H --> I
    I --> K["RemoteViews update / Glance update"]
    K --> L["Launcher nhận UI mới khi host áp dụng"]
~~~

### Mười nguyên tắc phải nhớ

1. **Home-screen widget không phải Activity Compose.** Host nhận `RemoteViews` hoặc nội dung Glance chuyển thành RemoteViews; không tự collect Room Flow vĩnh viễn.
2. **`updatePeriodMillis` không cập nhật thường xuyên hơn 30 phút; `0` tắt lịch metadata**, không tắt các cập nhật theo sự kiện.
3. **WorkManager periodic tối thiểu 15 phút nhưng không exact.** Không dùng để hứa refresh mỗi phút hoặc đúng giờ.
4. **Render local sau Room commit**, không đợi server nếu đã có dữ liệu đủ để hiển thị an toàn.
5. **Remote fetch và render UI là hai việc riêng:** network Worker cập nhật Room rồi yêu cầu render.
6. **Manual refresh là one-time work** khi cần network, có PendingIntent an toàn, validate widget ID và bảo vệ người dùng khỏi spam.
7. **Glance state write chưa phải widget update:** sau `updateAppWidgetState` phải gọi `update/updateAll`.
8. **Có nhiều instances thì dùng per-widget config, đúng course/account.** Logout phải đẩy placeholder xóa nội dung host đang giữ.
9. **Tránh lost wake-up và publish stale snapshot.** Serialize/coalesce có recovery, đọc version mới nhất và test race có điều khiển.
10. **Đo cả correctness, freshness, energy và privacy.** Một lượt WorkInfo SUCCEEDED hoặc update request không chứng minh launcher đã vẽ ngay.

### Tài liệu Android Developers và tham khảo

1. [Android Developers — Create a basic app widget](https://developer.android.com/develop/ui/views/appwidgets) — định nghĩa provider, metadata, RemoteViews và update lifecycle.
2. [Android Developers — Create an advanced app widget](https://developer.android.com/develop/ui/views/appwidgets/advanced) — full/partial/collection updates, `updatePeriodMillis` và nguyên tắc pin/battery.
3. [Android API — AppWidgetProviderInfo.updatePeriodMillis](https://developer.android.com/reference/android/appwidget/AppWidgetProviderInfo#updatePeriodMillis) — giới hạn **30 phút**.
4. [Android API — AppWidgetProvider](https://developer.android.com/reference/android/appwidget/AppWidgetProvider) — `onUpdate`, `onEnabled`, `onDisabled`, `onDeleted`, `onRestored`, resize callbacks.
5. [Android API — AppWidgetManager](https://developer.android.com/reference/android/appwidget/AppWidgetManager) — `updateAppWidget`, `partiallyUpdateAppWidget`, `getAppWidgetIds` và collection API deprecations.
6. [Android Developers — Collection widgets](https://developer.android.com/develop/ui/views/appwidgets/collections) — `RemoteViewsFactory`, `RemoteCollectionItems` và API 31+.
7. [Android Developers — Jetpack Glance](https://developer.android.com/develop/ui/compose/glance) — app widget APIs declarative.
8. [Android Developers — Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget) — `update`, `updateAll`, trigger và resource efficiency.
9. [Android Developers — Create app widget with Glance](https://developer.android.com/develop/ui/compose/glance/create-app-widget) — Glance widget receiver/state và chú ý push sau state write.
10. [Android Developers — Glance configuration](https://developer.android.com/develop/ui/compose/glance/configuration) — config Activity, `appWidgetId`, update đầu tiên, reconfigure.
11. [Android Developers — Glance user interaction](https://developer.android.com/develop/ui/compose/glance/user-interaction) — callbacks, direct activity actions, giới hạn background trampoline.
12. [Android Developers — WorkManager define work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) — periodic interval tối thiểu 15 phút, constraints và flex.
13. [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work) — unique work và policies.
14. [Android Developers — Test persistent work](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — `WorkManagerTestInitHelper`, `TestDriver` và kiểm thử scheduler.
15. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room source of truth và remote sync.
16. [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state) — Flow/Compose trong Activity khác với widget.
17. [Android Developers — PendingIntent reference](https://developer.android.com/reference/android/app/PendingIntent) — flags, explicit intents và identity.
18. [Android Developers — App widgets overview](https://developer.android.com/develop/ui/views/appwidgets/overview) — kích thước, UX và cấu hình widget.

*Ghi chú tích hợp:* Các XML/Kotlin snippets minh họa kiến trúc widget trong Android; chưa phải một ứng dụng standalone có thể build ngay. Cần thống nhất namespace/package, tên file/res IDs, Gradle dependencies, WorkManager WorkerFactory/DI, Room migrations, widget configurations, backend HTTPS và auth, pending intent flags theo minSdk, Kotlin/Glance version cùng chính sách retry/merge. Các phép tính request là **ước lượng giả định**, không phải lịch chạy được WorkManager bảo đảm. Bài thuộc **STEP 4**: chỉ ghi Markdown và cập nhật đúng field YAML status sau readback; **chưa chạy Gradle/instrumentation tests hoặc vòng Content QA chuyên môn ở STEP 6**.
