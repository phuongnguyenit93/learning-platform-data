# Đổi ngôn ngữ ứng dụng và khôi phục màn đang mở

## 1. Tình huống thực tế: đang học bài mà đổi ngôn ngữ

Bạn đang phát triển một ứng dụng học Android bằng **Kotlin và Jetpack Compose**. Người học mở **Chi tiết bài 42**, gõ vài dòng ghi chú, rồi chọn đổi giao diện từ tiếng Anh sang tiếng Việt. Sau thao tác này, họ mong đợi:

- Tiêu đề, nút bấm và thông báo giao diện được hiển thị bằng **tiếng Việt**.
- Ứng dụng **vẫn ở Chi tiết bài 42**, không bất ngờ trở về danh sách bài học.
- Nếu ghi chú đang nhập thuộc dạng state UI có thể lưu, nó được phục hồi khi Activity được tạo lại.
- **Tiến độ đã học** lưu trong Room không bị mất, dù người dùng đổi ngôn ngữ hoặc ứng dụng được mở lại.
- Công việc đồng bộ offline của WorkManager không bị gắn với một ngôn ngữ giao diện nhất định.

Một cách triển khai chưa đúng là gọi `startActivity(Intent(... MainActivity ...))` hoặc đặt lại `NavHost` về `startDestination` mỗi khi đổi locale. Một cách khác là lưu ngôn ngữ trong biến `remember` rồi tự thay chữ bằng các điều kiện `if (language == "vi")` ở khắp các composable. Những cách đó dễ gây mất navigation back stack, thiếu bản dịch và nhầm lẫn giữa **thay đổi cấu hình hiển thị** với **đổi dữ liệu nghiệp vụ**.

Bài học thuộc chương **Bản địa hóa** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin/Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ mất mạng qua WorkManager, kiểm thử thiết bị, đo hiệu năng và phát hành Google Play.

**Mục tiêu học tập:** Sau bài này, bạn có thể:

1. Dùng **Android string resources** và các thư mục bản dịch đúng cách.
2. Giải thích **ngôn ngữ ứng dụng (app locale)** khác với ngôn ngữ thiết bị.
3. Đổi ngôn ngữ bằng API per-app language phù hợp, tránh tự thay `Locale.setDefault` làm nguồn điều khiển UI.
4. Hiểu vì sao đổi locale có thể gây **Activity recreation** và cách giữ màn đang mở.
5. Kết hợp **Navigation Compose**, `rememberSaveable`, ViewModel, `SavedStateHandle`, Room và StateFlow đúng trách nhiệm.
6. Kiểm thử đổi ngôn ngữ ngay tại màn chi tiết, khi nhập liệu, offline và sau khi tiến trình bị hệ thống kết thúc.

## 2. Phân biệt bốn loại trạng thái

Để giữ đúng màn hình khi đổi ngôn ngữ, trước hết phải phân biệt thứ gì đã thay đổi.

| Loại dữ liệu | Ví dụ | Nơi quản lý phù hợp | Khi đổi locale |
| --- | --- | --- | --- |
| **Cấu hình hiển thị** | `vi`, `en`, dùng ngôn ngữ hệ thống | Android per-app language API / chính sách locale của app | Cập nhật resources và có thể tái tạo Activity |
| **Điều hướng** | Đang ở route `lesson/42`, back stack chứa trang danh sách | Navigation Compose / NavController | Phải trở lại đúng destination và tham số |
| **State UI nhỏ** | Tab “Nội dung”, đoạn tìm kiếm chưa gửi, phần mở rộng | `rememberSaveable`, `SavedStateHandle` khi phù hợp | Có thể phục hồi nếu Android có saved state hợp lệ |
| **Dữ liệu nghiệp vụ** | Bài 42 đã hoàn thành, ghi chú đã lưu, lịch đồng bộ | Repository, Room, WorkManager | Không được bị xóa hoặc đổi khóa chỉ vì locale |

Quy trình mong muốn:

~~~mermaid
flowchart LR
    A["Màn chi tiết bài 42"] --> B["Người dùng chọn Tiếng Việt"]
    B --> C["Per-app locale thay đổi"]
    C --> D["Resources mới / Activity có thể tái tạo"]
    D --> E["NavController phục hồi route lesson/42"]
    E --> F["ViewModel nhận lessonId=42"]
    F --> G["Room / Repository phát tiến độ bài 42"]
    G --> H["Compose hiện bài 42 bằng tiếng Việt"]
~~~

**Nguyên tắc quan trọng:** **Locale quyết định cách thể hiện**, **navigation quyết định đang xem màn nào**, còn **repository quyết định dữ liệu nào là sự thật**. Không dùng một biến locale để thay cả ba trách nhiệm.

## 3. Chuẩn bị tài nguyên bản địa hóa thay vì hard-code chuỗi

Android có hệ thống **resource qualifiers**. Tệp mặc định đặt tại `res/values/strings.xml`; bản dịch tiếng Việt có thể đặt tại `res/values-vi/strings.xml`.

### 3.1. Chuỗi mặc định

Ví dụ dùng tiếng Anh làm bản mặc định:

~~~xml
<!-- app/src/main/res/values/strings.xml -->
<resources>
    <string name="app_name">Learning Path</string>
    <string name="screen_lessons">Lessons</string>
    <string name="open_sample_lesson">Open sample lesson</string>
    <string name="lesson_title">Lesson %1$d</string>
    <string name="study_note">Study note</string>
    <string name="back_to_list">Back to lessons</string>
    <string name="language_en">English</string>
    <string name="language_vi">Vietnamese</string>
    <string name="language_system">System language</string>
    <string name="progress_saved">Progress saved on this device</string>
    <string name="sync_pending">Waiting to sync</string>
</resources>
~~~

### 3.2. Bản dịch tiếng Việt

~~~xml
<!-- app/src/main/res/values-vi/strings.xml -->
<resources>
    <string name="app_name">Lộ trình học tập</string>
    <string name="screen_lessons">Danh sách bài học</string>
    <string name="open_sample_lesson">Mở bài học mẫu</string>
    <string name="lesson_title">Bài học %1$d</string>
    <string name="study_note">Ghi chú học tập</string>
    <string name="back_to_list">Về danh sách bài</string>
    <string name="language_en">Tiếng Anh</string>
    <string name="language_vi">Tiếng Việt</string>
    <string name="language_system">Theo ngôn ngữ thiết bị</string>
    <string name="progress_saved">Tiến độ đã lưu trên thiết bị</string>
    <string name="sync_pending">Đang chờ đồng bộ</string>
</resources>
~~~

Các giá trị XML trong ví dụ được lặp đủ giữa hai locale; khi thêm một key mới hãy theo dõi quy trình dịch. Bản dịch thiếu có thể rơi về resources mặc định, khiến cùng một màn hình xuất hiện nhiều ngôn ngữ.

**Không** dùng một danh sách `if (isVietnamese) "Bài học" else "Lesson"` trong mọi composable. Cách đó bỏ qua cơ chế chọn resources, khó kiểm tra đủ key, khó mở rộng nhiều locale và dễ thiếu phần text dành cho accessibility.

### 3.3. Đọc resources trong Compose

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource

@Composable
fun LessonHeader(lessonId: Long) {
    Text(
        text = stringResource(
            R.string.lesson_title,
            lessonId
        )
    )
}
~~~

`R.string.lesson_title` chứa mẫu `%1$d`; tham số `lessonId` là số nguyên phù hợp với định dạng này. Khi locale của ứng dụng thay đổi và cấu hình/resources được cập nhật, Compose đọc chuỗi đúng locale ở lần composition mới.

**Không** viết `remember { context.getString(R.string.lesson_title) }` để lưu chuỗi đã dịch vô thời hạn. Nếu không gắn key cấu hình hợp lý, giá trị cache có thể cũ sau khi đổi locale. Ưu tiên `stringResource()` bên trong composable hoặc đọc resources theo cấu hình hiện hành tại đúng thời điểm sử dụng.

### 3.4. Số lượng và định dạng

Một bản dịch tốt không chỉ thay chữ. Quy tắc **số nhiều**, thứ tự tham số, dấu phân cách và định dạng ngày giờ cũng có thể khác theo ngôn ngữ.

Ví dụ resources cho số lượng bài:

~~~xml
<!-- res/values/strings.xml -->
<plurals name="completed_lesson_count">
    <item quantity="one">%d lesson completed</item>
    <item quantity="other">%d lessons completed</item>
</plurals>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<plurals name="completed_lesson_count">
    <item quantity="other">Đã hoàn thành %d bài học</item>
</plurals>
~~~

Dùng trong Compose:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.pluralStringResource

@Composable
fun CompletedCount(completed: Int) {
    Text(
        text = pluralStringResource(
            R.plurals.completed_lesson_count,
            completed,
            completed
        )
    )
}
~~~

Tham số `completed` đầu chọn quy tắc số lượng; tham số tiếp theo điền vào `%d`. Không suy luận quy tắc số nhiều của một ngôn ngữ từ tiếng Anh. Hãy dựa vào resources và hệ thống locale.

Dữ liệu ngày giờ, số thập phân, tiền tệ và tên địa phương cần định dạng bằng API **locale-aware**. Tránh nối nhiều chuỗi đã dịch bằng thứ tự cố định nếu ngữ pháp của các ngôn ngữ có thể khác nhau.

## 4. Ngôn ngữ hệ thống và ngôn ngữ riêng của ứng dụng

Trên Android hiện đại, người dùng có thể muốn thiết bị ở tiếng Anh nhưng riêng ứng dụng học tập ở tiếng Việt.

| Lựa chọn | Ý nghĩa |
| --- | --- |
| **Theo hệ thống** | Ứng dụng theo danh sách ngôn ngữ ưu tiên của thiết bị khi không có lựa chọn app riêng |
| **Tiếng Việt** | App yêu cầu locale tiếng Việt, ngay cả khi hệ thống ưu tiên tiếng Anh |
| **English** | App yêu cầu locale tiếng Anh, ngay cả khi hệ thống ưu tiên tiếng Việt |

**Locale** không chỉ là một biến Boolean `isVietnamese`. Định danh ngôn ngữ tuân theo các **language tag** như `vi`, `en`, `vi-VN`, `en-US`. Tag có thể bao gồm vùng hoặc biến thể; nếu nội dung ứng dụng chỉ có bản dịch cấp ngôn ngữ, thường có thể khai báo `vi` và `en`.

Khi người dùng chọn **Theo hệ thống**, ứng dụng cần **xóa lựa chọn locale riêng**, thay vì ép thành `en` hoặc `vi` tùy suy đoán. Khi system locale đổi, app có thể được cập nhật theo cấu hình hệ thống.

### Android 13 trở lên và Android cũ hơn

- **Android 13 (API 33) trở lên:** hệ thống hỗ trợ **per-app language preferences**; ứng dụng hỗ trợ các locale được khai báo có thể xuất hiện trong phần chọn ngôn ngữ cho từng app trong Settings.
- **Android 12 và cũ hơn:** có thể hỗ trợ lựa chọn ngôn ngữ trong app qua thư viện **AndroidX AppCompat**, nếu ứng dụng tích hợp vòng đời và resources tương ứng.
- Nếu dùng **AppCompatDelegate** làm một API thống nhất, không nên cùng lúc quản lý một bản sao locale không đồng bộ bằng cách sửa cấu hình resource thủ công tại nhiều nơi.

Với dự án Kotlin/Compose, hãy quyết định **một đường quản lý locale** nhất quán. Ví dụ trong bài dùng **AppCompat** để minh họa đường tương thích nhiều phiên bản; không mặc định một Activity chỉ kế thừa `ComponentActivity` đã có toàn bộ tích hợp AppCompat cần thiết ở các phiên bản Android cũ.

## 5. Khai báo ngôn ngữ được hỗ trợ

Để Android nhận biết các locale được app hỗ trợ, bạn có thể dùng **tệp locale config** (đặc biệt hữu ích cho per-app languages trên Android 13+).

~~~xml
<!-- app/src/main/res/xml/locales_config.xml -->
<?xml version="1.0" encoding="utf-8"?>
<locale-config xmlns:android="http://schemas.android.com/apk/res/android">
    <locale android:name="en" />
    <locale android:name="vi" />
</locale-config>
~~~

Trong manifest của ứng dụng, phần `application` có thể khai báo:

~~~xml
<!-- Một phần của app/src/main/AndroidManifest.xml -->
<application
    android:theme="@style/Theme.LearningHost"
    android:localeConfig="@xml/locales_config">
    <!-- Khai báo MainActivity/những thành phần khác tại đây. -->
</application>
~~~

Đây là **đoạn minh họa**, không phải manifest standalone hoàn chỉnh. `android:localeConfig` yêu cầu môi trường build hỗ trợ thuộc tính API tương ứng, thường dùng `compileSdk >= 33`.

Các phiên bản **Android Gradle Plugin mới** còn có chức năng **tự sinh locale config** khi cấu hình hỗ trợ. Bạn nên chọn **một cơ chế cấu hình locale nhất quán**, tránh giữ đồng thời một tệp thủ công khác với cấu hình được sinh tự động. Hãy đối chiếu tài liệu AGP của phiên bản dự án.

### Theme của Activity dùng AppCompat

Vì ví dụ phía dưới kế thừa `AppCompatActivity`, Android theme của Activity cần tương thích với AppCompat, chẳng hạn:

~~~xml
<!-- Một phần của res/values/styles.xml -->
<resources>
    <style
        name="Theme.LearningHost"
        parent="Theme.AppCompat.DayNight.NoActionBar" />
</resources>
~~~

Trong Compose, bạn vẫn có thể bọc nội dung bằng **MaterialTheme của Compose**. Android host theme và Compose theme là hai tầng liên quan nhưng không phải một thứ.

### Tự lưu lựa chọn trên Android 12 trở xuống

Khi dùng `AppCompatDelegate.setApplicationLocales()`, ứng dụng có thể chọn cơ chế lưu lựa chọn locale của AppCompat cho phiên bản Android cũ. Theo tài liệu AppCompat, có thể bật tính năng auto-storage qua service metadata trong manifest:

~~~xml
<service
    android:name="androidx.appcompat.app.AppLocalesMetadataHolderService"
    android:enabled="false"
    android:exported="false">
    <meta-data
        android:name="autoStoreLocales"
        android:value="true" />
</service>
~~~

Đây là tùy chọn **opt-in**, không phải bắt buộc nếu ứng dụng đã có cơ chế lưu locale của riêng mình. Theo tài liệu Android Developers, auto-storage có thể phát sinh thao tác I/O và chi phí trên main thread; với dự án đặt yêu cầu hiệu năng nghiêm ngặt, cần cân nhắc cách lưu/khôi phục thủ công theo đúng lifecycle, đặc biệt trên Android 12 trở xuống.

Tránh duy trì **hai nguồn lưu riêng cùng lúc** nếu chúng có thể mâu thuẫn; khi dùng DataStore để giữ lựa chọn, cần có chính sách khởi tạo và đồng bộ locale rõ ràng. Đừng gọi `setApplicationLocales()` sau mỗi emission của Room hoặc mỗi lần Compose recomposition.

## 6. Đổi ngôn ngữ bằng AppCompatDelegate

Đoạn sau giả định ứng dụng dùng **AndroidX AppCompat đủ phiên bản hỗ trợ per-app language API** (từ nhánh AppCompat 1.6+), host Activity tương thích và đã có resources cho `vi`/`en`.

~~~kotlin
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.os.LocaleListCompat

fun changeAppLanguageToVietnamese() {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.forLanguageTags("vi")
    )
}

fun changeAppLanguageToEnglish() {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.forLanguageTags("en")
    )
}

fun followSystemLanguage() {
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.getEmptyLocaleList()
    )
}
~~~

**Ý nghĩa:**

- `forLanguageTags("vi")`: đặt danh sách ngôn ngữ ưu tiên riêng cho app thành tiếng Việt.
- `forLanguageTags("en")`: đặt danh sách ngôn ngữ ưu tiên riêng cho app thành tiếng Anh.
- `getEmptyLocaleList()`: không ép locale riêng nữa, để ứng dụng **theo hệ thống**.

AppCompat có thể xử lý cập nhật resources và **tái tạo những Activity liên quan** khi cần. Trên Android 13+, AppCompat tích hợp với API per-app language của hệ thống theo khả năng thư viện/thiết bị; trên các phiên bản cũ, cơ chế AppCompat hỗ trợ app-level locale trong phạm vi Activity được tích hợp đúng.

**Đừng tự gọi `recreate()` lần nữa theo thói quen** nếu AppCompat đã xử lý thay đổi. Hai lần recreation liên tiếp có thể gây chớp màn hình, mất effect đang chạy hoặc khiến việc phục hồi khó chẩn đoán.

### Không nên dùng `Locale.setDefault(...)` làm đường cập nhật UI

Gọi `Locale.setDefault(Locale("vi"))` một mình **không bảo đảm** resources của mọi Activity được chuyển ngay, không thiết lập đúng per-app preference ở Android 13 và dễ khiến một số thành phần vẫn giữ chuỗi cũ. Tương tự, sửa trực tiếp `Resources.Configuration` ở nhiều điểm có thể tạo các context dùng locale không đồng nhất.

Nếu mục tiêu là **ngôn ngữ riêng của ứng dụng**, hãy dùng API per-app language phù hợp thay vì một tập hợp mẹo thay cấu hình thủ công.

### Đặt thay đổi vào sự kiện người dùng

Một sai lầm thường gặp:

~~~kotlin
@Composable
fun WrongLanguageScreen() {
    // SAI: side effect có thể chạy lại sau mỗi recomposition.
    AppCompatDelegate.setApplicationLocales(
        LocaleListCompat.forLanguageTags("vi")
    )

    Text("Language")
}
~~~

Cách đúng là gọi từ event `onClick`, callback lựa chọn hoặc một side effect được điều phối **một lần khi điều kiện thực sự thay đổi**. Đối với nút ngôn ngữ, callback là cách đơn giản nhất.

## 7. Demo Compose: đổi ngôn ngữ ngay trong màn Chi tiết bài 42

Ví dụ sau có hai destination:

- `lessons`: danh sách bài học.
- `lesson/{lessonId}`: chi tiết một bài học, trong đó `lessonId` là route argument.

Người dùng có thể đổi ngôn ngữ ở **bất kỳ destination nào**. Khi Activity được tạo lại do thay đổi locale, **NavController được tạo bằng `rememberNavController()`** có khả năng lưu và phục hồi back stack trong luồng saved state thích hợp. Ta không tự ép `NavHost` quay về màn danh sách.

### 7.1. Activity host

~~~kotlin
package com.example.learning

import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.material3.MaterialTheme

class MainActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            MaterialTheme {
                LearningApp()
            }
        }
    }
}
~~~

Cần có **AndroidX Activity Compose**, **AppCompat**, **Navigation Compose** và dependency Compose phù hợp. AppCompatActivity kế thừa một host AndroidX có thể dùng `setContent` của Compose, với Android theme AppCompat-compatible như mục 5.

### 7.2. NavHost và điều khiển ngôn ngữ

~~~kotlin
import androidx.appcompat.app.AppCompatDelegate
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.os.LocaleListCompat
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument

@Composable
fun LearningApp() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "lessons"
    ) {
        composable("lessons") {
            Column(modifier = Modifier.padding(16.dp)) {
                LanguageControls()

                Text(stringResource(R.string.screen_lessons))

                Button(
                    onClick = {
                        navController.navigate("lesson/42")
                    }
                ) {
                    Text(stringResource(R.string.open_sample_lesson))
                }
            }
        }

        composable(
            route = "lesson/{lessonId}",
            arguments = listOf(
                navArgument("lessonId") {
                    type = NavType.LongType
                }
            )
        ) { entry ->
            val lessonId =
                entry.arguments?.getLong("lessonId")
                    ?: return@composable

            Column(modifier = Modifier.padding(16.dp)) {
                LanguageControls()

                Text(
                    stringResource(
                        R.string.lesson_title,
                        lessonId
                    )
                )

                var draftNote by rememberSaveable(lessonId) {
                    mutableStateOf("")
                }

                OutlinedTextField(
                    value = draftNote,
                    onValueChange = { draftNote = it },
                    label = {
                        Text(stringResource(R.string.study_note))
                    }
                )

                Button(
                    onClick = { navController.popBackStack() }
                ) {
                    Text(stringResource(R.string.back_to_list))
                }
            }
        }
    }
}

@Composable
private fun LanguageControls() {
    Row {
        Button(
            onClick = {
                AppCompatDelegate.setApplicationLocales(
                    LocaleListCompat.forLanguageTags("vi")
                )
            }
        ) {
            Text(stringResource(R.string.language_vi))
        }

        Button(
            onClick = {
                AppCompatDelegate.setApplicationLocales(
                    LocaleListCompat.forLanguageTags("en")
                )
            }
        ) {
            Text(stringResource(R.string.language_en))
        }

        Button(
            onClick = {
                AppCompatDelegate.setApplicationLocales(
                    LocaleListCompat.getEmptyLocaleList()
                )
            }
        ) {
            Text(stringResource(R.string.language_system))
        }
    }
}
~~~

**Giới hạn của demo:** `Row` chứa ba nút có thể chật trên cửa sổ hẹp, cỡ chữ lớn hoặc tiếng dịch dài. Đây là mã để quan sát chức năng locale/back stack, không phải bố cục production cuối cùng. Trong app thật, hãy dùng menu hoặc layout thích ứng có khả năng cuộn/wrap, đồng thời kiểm tra TalkBack. Mọi key `R.string.*` trong đoạn code đã được khai báo ở mục 3.

### 7.3. Chạy thử từng bước

1. Mở ứng dụng trong tiếng Anh, vào màn `lessons`.
2. Nhấn **Open sample lesson**, xác nhận tiêu đề là **Lesson 42**.
3. Gõ `Flow state` vào ô **Study note**.
4. Tại **chính màn chi tiết**, nhấn **Vietnamese**.
5. Xác nhận UI chuyển sang **Bài học 42**, nhãn ô đổi thành **Ghi chú học tập**.
6. Kiểm tra ô ghi chú vẫn giữ **Flow state** nếu Activity được tạo lại trong trường hợp saved state có hiệu lực.
7. Nhấn **Về danh sách bài** hoặc Back để trở lại `lessons`; danh sách phải hiện bằng locale mới.
8. Chọn **Theo ngôn ngữ thiết bị** để xóa app override, rồi đối chiếu ngôn ngữ thiết bị.

Ở ví dụ này, `rememberSaveable(lessonId)` giữ một chuỗi nhập **nhỏ** gắn với ID bài trong scope của destination. Nó có thể phục hồi qua thay đổi cấu hình khi saved state hợp lệ; đây **không phải** cơ chế lưu ghi chú học tập bền vững. Nếu ghi chú đã được người học nhấn **Lưu**, dữ liệu cần nằm ở repository/Room.

### Vì sao demo giữ được route?

- `rememberNavController()` tích hợp với Compose Navigation để lưu và phục hồi trạng thái navigation khi Activity/Composition được tạo lại trong cơ chế saved state bình thường.
- `lessonId` là **tham số của route**, không phải một object tạm chỉ tồn tại trong lambda callback.
- UI đọc chuỗi qua `stringResource` theo cấu hình locale hiện tại.
- `NavHost` không có một `key(locale)` khiến toàn bộ navigation bị hủy/tạo mới theo ngôn ngữ.
- `change app locale` là sự kiện cập nhật cấu hình, không phải lệnh điều hướng về start destination.

**Không bảo đảm tuyệt đối:** nếu người dùng chủ động xóa task, force-stop, xóa dữ liệu, hoặc hệ thống không có saved state để phục hồi, việc trở lại màn cũ có thể không xảy ra. Khi sản phẩm yêu cầu khôi phục bài đang học **qua mọi lần mở lại**, hãy có chính sách lưu “bài đang học gần nhất” riêng trong dữ liệu bền vững, không chỉ dựa vào saved state của Activity.

## 8. Hiểu Activity recreation và thứ gì sống sót

Khi ngôn ngữ ứng dụng thay đổi, Android có thể phát sinh **configuration change**. Activity có thể bị hủy và tạo lại để nạp resources mới.

Chuỗi thường thấy ở một trường hợp recreation:

~~~text
MainActivity instance A:
    onPause
    onStop
    onDestroy (changingConfigurations có thể true)

MainActivity instance B:
    onCreate(savedInstanceState có thể khác null)
    onStart
    onResume
~~~

Đây là **một chuỗi minh họa**, không phải lời hứa thứ tự đầy đủ hoặc đầy đủ mọi callback trên mọi phiên bản Android. Khi cần chẩn đoán, hãy log `onCreate`, `onSaveInstanceState`, `onDestroy`, `isChangingConfigurations` và ID của instance.

### Phân biệt ba trường hợp

| Trường hợp | Activity | ViewModel | `rememberSaveable` / `SavedStateHandle` | Room |
| --- | --- | --- | --- | --- |
| **Chỉ recomposition** | Cùng instance | Còn | Còn nếu composable/state vẫn có chủ sở hữu phù hợp | Không bị ảnh hưởng |
| **Thay đổi locale gây Activity recreation** | Có thể thành instance mới | Thường được giữ qua configuration change | Có thể phục hồi saved state hợp lệ | Dữ liệu ghi thành công không đổi |
| **Hệ thống kill process trong nền rồi khôi phục task** | Instance mới, process mới | ViewModel mới | Có thể phục hồi nếu hệ thống giữ saved state | Dữ liệu bền vững vẫn còn |
| **Force-stop / xóa task / xóa dữ liệu / uninstall** | Hành vi khởi động lại khác nhau | Không giữ object cũ | Không được bảo đảm phục hồi | Phụ thuộc hành động; xóa dữ liệu/uninstall thường làm mất dữ liệu riêng |

**Thay đổi ngôn ngữ không phải process death.** Một ViewModel có thể được giữ qua configuration change, nhưng nếu process chết thì ViewModel trong bộ nhớ không tồn tại nữa. Không dùng sự kiện `onDestroy` làm điểm cuối duy nhất để lưu tiến độ hoặc note quan trọng.

### Vì sao tránh `android:configChanges="locale|layoutDirection"` chỉ để né recreation?

Có thể tự nhận trách nhiệm xử lý một số configuration changes bằng manifest, nhưng lúc đó **bạn phải cập nhật resources và UI đúng cách**. Đặt `configChanges` để chặn recreation mà không xử lý `onConfigurationChanged` đầy đủ có thể giữ context, string hoặc màn hình cũ và tạo lỗi khó tìm.

Với dự án mới, thường nên **để Android/AppCompat xử lý configuration change**, đồng thời thiết kế navigation/state đủ tốt để phục hồi thay vì cố ngăn mọi recreation. Chỉ can thiệp cấu hình thủ công khi có lý do kiến trúc cụ thể và bộ kiểm thử đầy đủ.

## 9. Giữ route và trạng thái màn hình với Navigation Compose

Một lỗi điển hình:

~~~kotlin
@Composable
fun BrokenRoot(language: String) {
    // SAI về ý tưởng: thay toàn bộ cây navigation dựa vào locale.
    key(language) {
        val navController = rememberNavController()
        NavHost(
            navController = navController,
            startDestination = "lessons"
        ) {
            // Các destination...
        }
    }
}
~~~

Khi `language` thay đổi, `key(language)` có thể làm cây navigation bị coi là một nhánh mới, khiến state cũ mất vị trí hoặc back stack bị thay thế. Đây là **rủi ro thiết kế**, không phải cách chuẩn để “ép đổi chuỗi”.

Cách nên làm: một `NavHost` ổn định, dùng **resource locale-aware** cho từng label:

~~~kotlin
@Composable
fun LearningRoot() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "lessons"
    ) {
        // Destinations đọc stringResource(...) theo locale hiện tại.
        // Không đưa locale thành key hủy toàn bộ NavHost.
    }
}
~~~

Mỗi destination cần mang **tham số tối thiểu đủ phục hồi màn hình**. Ví dụ `lesson/42` cho phép ViewModel tải đúng bài số 42 sau khi Activity được tái tạo hoặc khi process được khôi phục với saved navigation state.

### Không truyền một object lớn hoặc một chuỗi đã dịch qua route

Không nên nhét cả object bài học (tiêu đề, nội dung HTML, ghi chú, trạng thái đồng bộ...) vào route. Nó làm URL/Bundle phình to, dễ lỗi serialization và giữ dữ liệu cũ khi dịch lại.

Thay vào đó:

~~~text
Route: lesson/42
          |
          v
ViewModel nhận lessonId=42
          |
          v
Repository/Room đọc dữ liệu của bài 42
          |
          v
Compose chọn stringResource theo locale và render dữ liệu
~~~

Nếu tiêu đề bài học đến từ backend bằng ngôn ngữ khác nhau, cần thêm chiến lược localization cho **nội dung backend**, không chỉ đổi các chuỗi `R.string`. Nhưng **ID bài học vẫn nên ổn định**: thay đổi ngôn ngữ không được biến `lessonId = 42` thành một record tùy tiện khác.

### `SavedStateHandle` cho màn chi tiết

Trong ViewModel được scoped vào destination, AndroidX Navigation có thể đưa các navigation arguments vào `SavedStateHandle` của ViewModel khi sử dụng cơ chế khởi tạo tương ứng.

Mẫu minh họa:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

class LessonDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: LessonRepository
) : ViewModel() {

    val lessonId: Long =
        checkNotNull(savedStateHandle["lessonId"])

    // Repository có thể dựa vào lessonId để tải dữ liệu hiện tại.
    // Không lưu cả object bài học đã dịch vào SavedStateHandle.
}
~~~

`LessonRepository` là giao diện/data layer của ứng dụng; snippet minh họa giả định nó đã được định nghĩa. Khi tích hợp thực, hãy tạo ViewModel bằng **factory hoặc dependency injection** gắn với `NavBackStackEntry` phù hợp để `SavedStateHandle` nhận đúng argument; không gọi constructor trực tiếp từ composable mỗi recomposition.

**Ghi nhớ:** `SavedStateHandle` hữu ích cho ID, filter hoặc text state nhỏ. Nó không thay cho Room. Nếu người dùng đã hoàn thành bài và việc ghi thành công, trạng thái hoàn thành phải đọc lại được từ kho dữ liệu bền vững dù không có saved state.

## 10. Compose state: giữ giá trị nào khi locale đổi?

Có bốn lựa chọn quen thuộc:

| Cơ chế | Khi nào dùng | Giới hạn |
| --- | --- | --- |
| `remember` | State thuần UI chỉ cần trong composition hiện tại | Có thể mất khi Activity/composition tạo lại |
| `rememberSaveable` | Text nhỏ, tab, phần đang mở, lựa chọn UI cần phục hồi qua saved state | Không phải storage bền vững cho dữ liệu quan trọng |
| `ViewModel` | State cấp màn hình, logic tải/cập nhật từ repository | Sống qua nhiều configuration change thông thường, không sống qua process death |
| `SavedStateHandle` | Khôi phục thông tin nhỏ cần thiết để ViewModel tái dựng màn | Bị giới hạn bởi cơ chế saved state, không dành cho object lớn |

Ví dụ:

~~~kotlin
@Composable
fun LessonNotesEditor() {
    var text by rememberSaveable {
        mutableStateOf("")
    }

    OutlinedTextField(
        value = text,
        onValueChange = { text = it }
    )
}
~~~

State này được lưu theo cơ chế `rememberSaveable` khi có saved state và lifecycle phù hợp. Nếu người học dành nhiều thời gian viết ghi chú có giá trị, cần có hành động **Lưu** hoặc autosave có chính sách rõ vào Room. Không nên coi saved state là cơ chế thay thế database.

### Không để ngôn ngữ vào ID lưu dữ liệu một cách vô ý

Nếu tiến độ bài học được lưu bằng khóa `("lesson/42", "en")` nhưng `("lesson/42", "vi")` lại bị coi như hai bài khác nhau, người học có thể mất dấu tiến độ khi đổi locale. Chỉ đưa locale vào khóa dữ liệu khi **thực sự có ý nghĩa nghiệp vụ**, ví dụ tiến độ học **mỗi bản dịch riêng** là yêu cầu sản phẩm đã được quyết định.

Với ứng dụng học nội dung tương đương ở nhiều ngôn ngữ, thường muốn dùng `lessonId` ổn định cho tiến độ; chuỗi hiển thị được chuyển ngôn ngữ mà không làm mất dữ liệu.

## 11. ViewModel, Flow, Room và WorkManager khi chuyển ngôn ngữ

Một kiến trúc dễ bảo trì cho màn hình tiến độ:

~~~mermaid
flowchart TD
    A["Người học chọn locale mới"] --> B["Android/AppCompat cập nhật resources"]
    B --> C["Compose mới / Activity recreation nếu cần"]
    D["Navigation route lesson/42"] --> E["LessonDetailViewModel"]
    E --> F["Repository"]
    F --> G["Room DAO Flow"]
    G --> E
    E --> C
    H["WorkManager đồng bộ khi có mạng"] --> F
~~~

Trách nhiệm của từng tầng:

- **Compose:** đọc chuỗi UI bằng `stringResource`/`pluralStringResource`, thu thập state từ `StateFlow` và hiển thị dữ liệu.
- **ViewModel:** quản lý trạng thái màn chi tiết theo `lessonId`, nhận event, thực hiện coroutine; không đặt tên ngôn ngữ vào key instance trừ khi thật sự là một yêu cầu dữ liệu mới.
- **Room:** lưu tiến độ, bài học offline, ghi chú đã commit và trạng thái đồng bộ. Hoạt động dựa vào schema và khóa dữ liệu chứ không phải string UI.
- **WorkManager:** thực hiện công việc đồng bộ có ràng buộc mạng; hoạt động độc lập với việc người dùng đang ở tiếng Việt hay tiếng Anh.
- **Repository/network:** nếu nội dung backend được bản địa hóa, xác định locale cho request theo hợp đồng API và chiến lược cache phù hợp.

### Một StateFlow không tự làm mất trạng thái khi Activity tái tạo

Một `Room DAO` phát `Flow<List<LessonEntity>>` có thể được ViewModel chuyển thành `StateFlow`:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class LessonsViewModel(
    repository: LessonsRepository
) : ViewModel() {

    val lessons: StateFlow<List<LessonEntity>> =
        repository.observeLessons()
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )
}
~~~

Đây là đoạn minh họa cần có `LessonsRepository` và `LessonEntity` do ứng dụng định nghĩa. Với `initialValue = emptyList()`, lúc UI mới thu thập không nên mặc định hiển thị “Không có bài học” nếu dữ liệu chưa tải; hãy phân biệt loading và empty khi nghiệp vụ yêu cầu.

Trong Compose, dùng `collectAsStateWithLifecycle()` để Flow được thu thập theo vòng đời thích hợp. Khi Activity recreation, collector mới có thể tiếp tục nhận state từ ViewModel hoặc nguồn Room. Điều này tách **dữ liệu của màn hình** khỏi việc resources bị thay đổi.

### Locale có thể ảnh hưởng nội dung từ API, nhưng không được làm hỏng dữ liệu

Nếu backend hỗ trợ `Accept-Language` hoặc tham số locale, việc đổi ngôn ngữ có thể cần tải lại **bản dịch nội dung bài**. Hãy dùng chính sách refresh rõ ràng:

1. Giữ **`lessonId`** và tiến độ đã học.
2. Xác định request mới với locale được chọn.
3. Hủy hoặc bỏ qua response cũ đến muộn khi người dùng đổi ngôn ngữ nhanh.
4. Dùng cache phân biệt **nội dung theo locale** nếu văn bản có bản dịch riêng, trong khi tiến độ có thể chung theo ID.
5. Không chạy API trong thân composable chỉ vì `stringResource` được đọc lại.

Ví dụ: yêu cầu nội dung `lessonId=42, locale=vi` có thể khác bản `locale=en`, nhưng `completedLessonId=42` vẫn có ý nghĩa ổn định nếu sản phẩm không định nghĩa tiến độ theo bản dịch.

## 12. Các lỗi hay gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Đổi tiếng Việt xong app quay về trang chủ | Tạo Activity/đặt lại `NavHost` và mất back stack | Dùng `rememberNavController`, không tự reset navigation khi locale đổi |
| UI hiện lẫn tiếng Anh và tiếng Việt | Thiếu key dịch, hard-code text hoặc cache chuỗi cũ | Dùng resources đúng locale; rà soát tất cả `R.string` và các SDK |
| Chọn tiếng Việt nhưng một màn vẫn tiếng Anh | Activity/context không tích hợp per-app locale đúng hoặc resources không được refresh | Kiểm tra AppCompat host, cấu hình và chu trình Activity |
| Đổi tiếng Việt rồi quay lại lại thành English | Locale chưa được lưu/khôi phục đúng trên Android cũ | Kiểm tra auto-storage AppCompat hoặc cơ chế persistence thống nhất |
| Quay lại sai bài | Chỉ giữ object tạm, không có route argument | Lưu `lessonId` trong route và khôi phục từ repository |
| Ghi chú chưa lưu biến mất | Chỉ dùng `remember` và Activity bị tạo lại | Dùng `rememberSaveable` cho draft nhỏ; Room cho ghi chú cần bền vững |
| Tiến độ học biến mất sau đổi locale | Dữ liệu nghiệp vụ được lưu theo tên chuỗi đã dịch hoặc locale không chủ đích | Dùng khóa dữ liệu ổn định, migration nếu cần |
| App bị chớp nhiều lần sau đổi ngôn ngữ | Vừa gọi `setApplicationLocales` vừa tự gọi `recreate()`, hoặc set locale mỗi recomposition | Gọi từ event một lần, để framework xử lý |
| Ngôn ngữ hệ thống đổi nhưng app vẫn tiếng Anh | App đang có locale override riêng | Cung cấp lựa chọn **Theo hệ thống** và dùng locale list rỗng |
| API trả bản tiếng Anh sau khi vừa chọn tiếng Việt | Response cũ tới muộn hoặc cache không phân biệt bản dịch | Hủy/bỏ qua request cũ; key cache nội dung theo locale |
| Trên Android 13 app không xuất hiện trong mục chọn ngôn ngữ | Locale config không được khai báo/sinh hợp lệ, hoặc hệ thống không nhận danh sách hỗ trợ | Kiểm tra manifest/AGP và danh sách locale thực tế |
| Layout tràn sau dịch | Bản dịch dài hơn nguồn, padding/cỡ chữ cố định | Kiểm thử text wrapping, font scale, màn hẹp và RTL nếu hỗ trợ |
| Nút TalkBack đọc tiếng Anh dù UI là tiếng Việt | Semantics/contentDescription còn hard-code | Đưa cả chuỗi accessibility vào resources |

**Không sửa lỗi mất màn bằng cách lưu toàn bộ `NavController` hoặc object Activity trong Room.** Chỉ lưu **dữ kiện tối thiểu** như route/ID và dựa vào hệ thống navigation; dữ liệu bền vững lưu tại repository.

## 13. Kiểm thử thủ công: đổi ngôn ngữ ngay tại màn đang mở

Một bài kiểm thử locale đúng cần kiểm tra **navigation**, **resources**, **state UI** và **dữ liệu nghiệp vụ** riêng biệt.

### Chuẩn bị

- Emulator hoặc thiết bị thật hỗ trợ Android phiên bản mục tiêu.
- App có ít nhất hai locale: `en` và `vi`.
- Màn danh sách và route chi tiết có ID cụ thể, ví dụ `lesson/42`.
- Một ghi chú chưa lưu để thử saved state, và một ghi chú/tiến độ **đã lưu Room**.
- Công việc đồng bộ có thể trì hoãn khi offline để xác minh WorkManager.
- Logcat và trạng thái Build Variant rõ ràng để tái hiện kết quả.

### Kịch bản A — Đổi locale khi đang đọc bài

1. Đặt app ở English, vào `lesson/42`.
2. Gõ `My draft` trong ô ghi chú chưa lưu.
3. Đánh dấu một bài khác đã hoàn thành và **ghi vào Room** (hoặc chuẩn bị từ trước).
4. Nhấn **Vietnamese** tại chính trang `lesson/42`.
5. Xác nhận tiêu đề đổi thành **Bài học 42**, không trở về `lessons`.
6. Xác nhận ô ghi chú còn `My draft` nếu saved state hợp lệ.
7. Kiểm tra tiến độ đã lưu trong Room giữ nguyên.
8. Nhấn Back; kiểm tra về màn danh sách với nhãn tiếng Việt.
9. Chọn English trở lại; vẫn ở màn danh sách, không tự mở lại route cũ nếu không có điều hướng.

**PASS khi:** đúng route, đúng bản dịch, draft/tiến độ được phục hồi theo cam kết tương ứng, back stack không tự bị reset.

### Kịch bản B — Theo ngôn ngữ hệ thống

1. Thiết lập hệ thống ưu tiên tiếng Anh.
2. Chọn locale riêng **Tiếng Việt** trong app.
3. Xác minh UI ở tiếng Việt.
4. Chọn **Theo ngôn ngữ thiết bị**, xác minh UI chuyển sang tiếng Anh.
5. Nếu được phép đổi system locale trên thiết bị QA, đổi hệ thống sang tiếng Việt và xác minh app không còn override sai.

**PASS khi:** lựa chọn rỗng thực sự theo hệ thống, không mặc định chọn tiếng Anh bất kể system locale.

### Kịch bản C — Xoay màn hình và khôi phục process

1. Vào `lesson/42`, chọn tiếng Việt, nhập một draft.
2. Xoay thiết bị; kiểm tra route và bản dịch.
3. Chuyển app về nền và thử mô phỏng hệ thống thu hồi process trên emulator phù hợp.
4. Quay lại task; kiểm tra Activity mới có thể phục hồi `lessonId`/saved state hợp lệ, đồng thời dữ liệu Room vẫn còn.
5. Nếu Android không giữ saved state, ghi nhận đó là **giới hạn tình huống**; không khẳng định app luôn phải tự trở lại màn 42 bằng Navigation state sau force-stop.

**PASS khi:** không crash, nguồn dữ liệu bền vững còn và cơ chế khôi phục hoạt động trong những trường hợp Android cung cấp saved state.

### Kịch bản D — Offline, Room, WorkManager

1. Tắt mạng, mở bài 42 đang có sẵn từ Room.
2. Đổi từ English sang Vietnamese.
3. Xác nhận tiến độ cục bộ vẫn đúng, nhãn đồng bộ đổi ngôn ngữ nhưng **trạng thái sync nghiệp vụ không bị reset**.
4. Khôi phục mạng, theo dõi WorkManager chạy theo ràng buộc và cập nhật trạng thái khi công việc thật sự thành công.
5. Đổi ngôn ngữ lại trong khi worker còn đợi; không được enqueue tác vụ trùng chỉ vì một cấu hình UI thay đổi.

### Kịch bản E — Khả năng tiếp cận và layout

- Dùng cỡ chữ lớn, màn hình hẹp, split-screen hoặc foldable nếu có; kiểm tra nhãn dài không bị cắt.
- Bật TalkBack, kiểm tra tên nút **Tiếng Việt**, **English**, **Theo hệ thống**, tên màn và hành động Back.
- Nếu hỗ trợ tiếng Ả Rập/Do Thái, kiểm tra **RTL** và biểu tượng điều hướng; không suy luận mọi locale chỉ thay chuỗi.
- Nếu đang nhập ghi chú, mở bàn phím rồi đổi locale; kiểm tra focus/selection được khôi phục phù hợp.

### Phiếu nghiệm thu

| Ca | Locale trước → sau | Màn trước | Màn sau | State cần còn | Kết quả |
| --- | --- | --- | --- | --- | --- |
| A | en → vi | `lesson/42` | `lesson/42` | draft và progress đúng phạm vi | ... |
| A (đổi lại) | vi → en | `lessons` | `lessons` | back stack hợp lý | ... |
| B | vi override → hệ thống en | `lesson/42` | `lesson/42` | bản dịch en, dữ liệu không đổi | ... |
| C | vi + rotate | `lesson/42` | `lesson/42` | saved state hợp lệ | ... |
| D | en → vi khi offline | `lesson/42` | `lesson/42` | Room, sync status không đổi | ... |
| E | en → vi với TalkBack | `lesson/42` | `lesson/42` | nhãn và focus truy cập được | ... |

Trong báo cáo lỗi cần có: Android version/API, AppCompat/Navigation versions, build variant, locale hệ thống, locale app trước/sau, route + arguments, thao tác, log lifecycle và ảnh chụp màn hình (nếu được phép).

## 14. Kiểm thử tự động: ưu tiên điều kiện có thể kiểm soát

Có hai tầng cần kiểm thử riêng:

**Tầng 1 — logic khôi phục/navigation:** khi Activity tái tạo, NavHost có giữ đúng destination và `lessonId` không? Kiểm tra trên emulator với `ActivityScenario.recreate()` hoặc instrumentation phù hợp.

**Tầng 2 — đổi locale end-to-end:** khi bấm nút `Vietnamese`, tài nguyên chuyển đúng, Activity có thể tái tạo và màn vẫn ở `lesson/42` không? Kiểm tra bằng Espresso/Compose UI Test chạy trên thiết bị thực hoặc emulator.

### Một mẫu Compose UI test cho đổi locale

Ví dụ minh họa cho instrumented test (JUnit 4), giả sử hệ thống test đã được chuẩn bị khởi đầu ở English và các resources tại mục 3 tồn tại:

~~~kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test

class LocaleNavigationTest {

    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun staysOnLessonAfterSwitchingToVietnamese() {
        rule.onNodeWithText("Open sample lesson")
            .performClick()

        rule.onNodeWithText("Lesson 42")
            .assertExists()

        rule.onNodeWithText("Vietnamese")
            .performClick()

        rule.waitForIdle()

        rule.onNodeWithText("Bài học 42")
            .assertExists()
    }
}
~~~

Đây là **mẫu một phần của test suite**: muốn chạy đáng tin, cần thiết lập locale khởi đầu **trước khi Activity test được mở**, rồi **khôi phục locale sau test**. Vì chọn app locale là thiết lập có thể tồn tại giữa các lần chạy, test không nên phụ thuộc ngôn ngữ còn sót từ ca trước. Một số thiết bị cần đợi Activity recreation và synchronization bổ sung; `waitForIdle` không phải bằng chứng duy nhất rằng mọi công việc bất đồng bộ ngoài Compose đã hoàn tất.

Để tránh phụ thuộc text dịch trong locator, app production có thể cung cấp **testTag ổn định** cho màn/nút. Còn bài test end-to-end vẫn nên **assert chính chuỗi đã dịch** để chứng minh resource phù hợp.

### Không chỉ assert chuỗi

Test toàn diện nên kiểm tra:

1. Route hiện hành và ID bài học vẫn là **42**.
2. Người dùng có thể tiếp tục nhập vào ô ghi chú sau recreation.
3. Nhấn Back về đúng trang trước.
4. Chuyển sang **Theo hệ thống** có hành vi đúng.
5. Dữ liệu Room và WorkManager không bị reset hoặc enqueue lại vì đổi locale.
6. Chạy ở ít nhất một bản Android 13+ và một bản cũ hơn nếu sản phẩm hỗ trợ cả hai.

### Kiểm tra log và hiệu năng

Đặt log có kiểm soát trong `onCreate`/`onDestroy` để biết Activity có tái tạo không. Tránh ghi nội dung ghi chú hoặc dữ liệu người dùng nhạy cảm vào Logcat. Có thể dùng Android Studio Profiler hoặc trace khi thấy locale switch gây nhiều recreation, tải lại toàn bộ dữ liệu hoặc jank. Đừng đánh giá hiệu năng từ đúng một lần đổi ngôn ngữ trong debug build.

## 15. Bài thực hành tổng hợp

### Đề bài

Ứng dụng học Android có hai locale `en` và `vi`, hai màn:

~~~text
lessons
lesson/{lessonId}
~~~

Người học đang ở `lesson/105`, UI tiếng Anh, có:

- Một đoạn **draft chưa lưu** trong ô ghi chú: `Review Flow`.
- Tiến độ bài 105 đã ghi Room: `completed = true`.
- Trạng thái đồng bộ: `Pending` vì chưa có mạng.
- Nút đổi ngôn ngữ sang **Tiếng Việt**.

Nhóm cần bảo đảm các yêu cầu:

1. Đổi sang tiếng Việt mà vẫn ở `lesson/105`.
2. Tiêu đề/nút và mô tả trạng thái đồng bộ đổi ngôn ngữ.
3. Draft `Review Flow` có thể được phục hồi qua Activity recreation bình thường nếu saved state hợp lệ.
4. `completed = true` giữ nguyên trong Room.
5. Công việc WorkManager không chạy lại chỉ vì locale đổi.
6. Sau khi mở lại app do **process death có saved state**, navigation có thể khôi phục `lesson/105`; nếu không có saved state, ít nhất dữ liệu bền vững không mất.

**Câu hỏi tự giải:**

1. Vì sao không nên lưu `"Lesson 105"` làm route thay cho `lesson/105`?
2. API nào phù hợp để đặt locale `vi` trong ví dụ AppCompat?
3. Chọn **Theo hệ thống** phải truyền gì vào API?
4. Khi đổi locale, vì sao Activity có thể được tạo lại?
5. Tầng nào nên giữ `lessonId` và đường điều hướng?
6. Draft chưa lưu và tiến độ đã lưu có nên cùng dùng `rememberSaveable` không?
7. Nếu UI quay về `lessons`, những điểm nào cần kiểm tra đầu tiên?
8. Nếu backend trả nội dung bài bằng tiếng Anh sau khi đã chọn tiếng Việt, có phải chắc chắn do `stringResource` sai không?
9. Trong trường hợp Room đã lưu `completed=true`, WorkManager cần bắt đầu lại công việc nếu locale đổi hay không?
10. Thiết kế một test end-to-end gồm thao tác, kỳ vọng và bằng chứng.

### Tự đối chiếu

1. Route phải là **định danh ổn định**. Chuỗi `"Lesson 105"` là giá trị đã dịch, có thể đổi thành `"Bài học 105"` và không phải khóa dữ liệu đáng tin.
2. `AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags("vi"))`.
3. `LocaleListCompat.getEmptyLocaleList()`, để bỏ override và theo ngôn ngữ thiết bị.
4. Locale là thành phần của **configuration** ảnh hưởng resource selection; Android/AppCompat có thể tái tạo Activity để dùng tài nguyên mới.
5. `NavController` và route argument `lessonId=105` đảm nhiệm navigation; ViewModel/`SavedStateHandle` có thể đọc ID để tải dữ liệu.
6. **Không.** Draft nhỏ có thể dùng `rememberSaveable`; tiến độ thật phải được lưu qua repository/Room. Draft có ý nghĩa nghiệp vụ lâu dài thì cũng cần chính sách lưu bền vững.
7. Kiểm tra có tạo NavController mới theo locale không, có `key(locale)` trên NavHost không, có tự `navigate("lessons")`/khởi động MainActivity mới sau đổi locale không, và NavHost có tích hợp saved state đúng không.
8. **Không chắc.** Chuỗi UI lấy qua `R.string` có thể đúng, nhưng nội dung bài từ backend có thể đang dùng cache/request theo locale cũ; cần kiểm tra hợp đồng API và cache.
9. **Không.** Locale change không phải trigger nghiệp vụ đồng bộ. Worker phải theo yêu cầu đã enqueue và các ràng buộc, không theo số lần Compose recomposition.
10. Mở `lesson/105`, nhập draft, đổi locale en → vi, assert route và nhãn tiếng Việt, kiểm tra draft/Room, nhấn Back; lặp test với saved state và offline. Ghi Android version, AppCompat, Navigation, app/system locales, log recreation.

## 16. Tóm tắt và tài liệu tham khảo

**Sơ đồ ghi nhớ:**

~~~text
Đổi ngôn ngữ:
    onClick chọn vi/en/hệ thống
    -> AppCompatDelegate.setApplicationLocales(...)
    -> Android cập nhật resources / có thể recreate Activity
    -> Navigation Compose phục hồi route + arguments
    -> ViewModel/repository đọc dữ liệu đúng lessonId
    -> Compose dùng stringResource theo locale mới
    -> Room và WorkManager tiếp tục theo nghiệp vụ, không theo chuỗi dịch
~~~

Năm nguyên tắc chính:

1. **Đặt text UI trong Android resources**, không hard-code phiên bản dịch ở khắp composable.
2. **Dùng một API/quy trình locale thống nhất**, bao gồm lựa chọn “Theo hệ thống”.
3. **Không reset navigation để đổi ngôn ngữ**; giữ route có tham số và dùng hệ thống saved state.
4. **Phân biệt state UI với persistence**: `rememberSaveable`/`SavedStateHandle` cho state nhỏ, Room cho dữ liệu cần tồn tại lâu dài.
5. **Kiểm thử ngay ở màn chi tiết** trên nhiều Android versions, cả khi offline, xoay thiết bị và khi Activity được tạo lại.

Nguồn Android Developers:

1. [Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages) — cơ chế ngôn ngữ riêng cho ứng dụng, Android 13 và AppCompat cho Android cũ.
2. [Localize your app](https://developer.android.com/guide/topics/resources/localization) — tài nguyên dịch, fallback, cấu trúc và kiểm tra.
3. [String resources](https://developer.android.com/guide/topics/resources/string-resource) — chuỗi định dạng, plurals và XML.
4. [Provide resources](https://developer.android.com/guide/topics/resources/providing-resources) — resource qualifiers và cấu hình ngôn ngữ.
5. [Navigate with Compose](https://developer.android.com/develop/ui/compose/navigation) — NavHost, route argument, back stack và state.
6. [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — `rememberSaveable`, ViewModel và `SavedStateHandle`.
7. [AndroidX AppCompat release notes](https://developer.android.com/jetpack/androidx/releases/appcompat) — phiên bản thư viện và tính năng app locales.
8. [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — state trong Compose và resource-aware UI.
9. [Room](https://developer.android.com/training/data-storage/room) và [WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — dữ liệu offline và công việc nền không phụ thuộc lựa chọn locale UI.

*Ghi chú triển khai:* Đoạn mã mang tính hướng dẫn; một dự án hoàn chỉnh cần dependency AppCompat, AndroidX Core, Activity Compose, Navigation Compose, Lifecycle, Material 3 và resource/theme phù hợp. Hành vi recreation và cơ chế lưu locale phụ thuộc phiên bản Android, AppCompat, Navigation và cấu hình Activity; phải xác minh trên thiết bị đích. Những yêu cầu “giữ màn đang mở” sau **đổi locale gây configuration change** không đồng nghĩa bảo đảm khôi phục sau mọi kiểu force-stop, xóa dữ liệu hoặc khởi động task mới.
