# Kiểm thử giao diện Android bằng bộ công cụ phù hợp Views hoặc Compose

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt unit, component, instrumented UI và end-to-end test trong ứng dụng Android.
2. Chọn **Espresso** cho Android Views, **Compose UI Test** cho Jetpack Compose, **UI Automator** cho giao diện hệ thống và luồng xuyên ứng dụng.
3. Thiết lập AndroidX Test, AndroidJUnitRunner, JUnit4 rules, dependencies và fixtures để UI tests chạy trên emulator hoặc thiết bị.
4. Dùng View ID, Semantics, testTag, text, contentDescription và state để tìm phần tử ổn định, không dựa vào pixel cố định.
5. Viết tests Espresso với ViewMatchers, ViewActions, ViewAssertions; kiểm tra nhập form, lỗi, list và navigation.
6. Viết tests Compose với createComposeRule, createAndroidComposeRule, onNode, performClick, performTextInput và assertions.
7. Hiểu merged/unmerged semantics tree, node uniqueness, LazyColumn virtualization và khả năng tiếp cận.
8. Đồng bộ actions/assertions bằng Espresso IdlingResource, Compose mainClock, waitForIdle và waitUntil.
9. Kiểm tra màn hình kết hợp Compose và Views mà không giả rằng cả hai cùng dùng một hierarchy.
10. Dùng UI Automator cho permission prompts, Settings, notifications, share sheet và external picker.
11. Thiết kế test data isolation, dependency injection, server fake, account-scoped state, retry/offline và lỗi có thể phục hồi.
12. Kiểm thử dark theme, font scale, nhiều cỡ màn, accessibility, lifecycle và process recreation theo phạm vi đúng.
13. Phát hiện flaky tests do sleeps, async races, animation, backend ngẫu nhiên và selectors thiếu ổn định.
14. Lập ma trận test, bài thực hành, checklist phát hành và đối chiếu API tài liệu chính thức.

**Ngữ cảnh:** Bài thuộc chương **Kiểm thử giao diện** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền, lưu trữ offline, tác vụ nền và đánh giá công nghệ đa nền tảng. Chủ đề tập trung **Android Views hoặc Compose**, không mở rộng thành bài iOS riêng. SPECIAL_NOTE rỗng.

**Tình huống xuyên suốt — FieldReports:** An đăng nhập tài khoản **A**, tenant **X**, mở báo cáo hiện trường **R-104** và nhập mô tả, đính kèm ảnh, bấm **Lưu nháp** rồi **Đồng bộ**. Một số màn hình của app viết bằng XML/RecyclerView, phần mới bằng Compose; các màn hình chuyển đổi dùng hỗn hợp. Khi offline, UI phải phân biệt **Đã lưu trên thiết bị**, **Chờ đồng bộ** và **Đã đồng bộ máy chủ**. Sau khi An đăng xuất, Bình đăng nhập tài khoản **B**, tenant **Y**, trên cùng máy. Đây là bộ dữ liệu minh họa, không phải cấu hình dự án thực.

**Bất biến của UI test:** Hành động người dùng phải dẫn đến **kết quả quan sát được, có ý nghĩa nghiệp vụ**, không làm mất nội dung đã cam kết, không báo success trước khi có bằng chứng, không cho Bình nhìn thấy dữ liệu của An và không vượt các giới hạn của hệ điều hành.

## 1. Một UI test tốt kiểm tra hành vi, không chỉ widget tồn tại

Ví dụ kiểm thử yếu:

~~~text
Given: mở màn hình báo cáo
When: find button with label "Đồng bộ"
Then: button exists
~~~

Một button có thể tồn tại nhưng nhấn không làm gì, lỗi bị che, trạng thái báo SYNCED sớm hoặc bị disable sai. Hợp đồng mạnh hơn:

~~~text
Given:
  A/X đang sửa R-104
  draft đã được local commit
  mạng offline và backend chưa nhận operation P-104

When:
  A bấm Đồng bộ

Then:
  hiện trạng thái Chờ đồng bộ hoặc lỗi có hành động rõ
  không hiện Đã đồng bộ máy chủ
  không tạo một logical operation khác khi nhấn lại
  nội dung draft còn sau rời/khôi phục màn hình
~~~

**Test từng lớp:** Unit test xác minh state reducer; UI test kiểm tra nút, thông báo và khả năng thao tác; repository/backend integration test kiểm tra một operation ID không tạo hai server effects. UI test không tự chứng minh backend có unique constraint chỉ vì màn hình đổi màu đúng.

## 2. Ba bộ công cụ Android và lựa chọn thực tế

| Tiêu chí | Espresso | Compose UI Test | UI Automator |
| --- | --- | --- | --- |
| UI chủ yếu | Android View hierarchy | Compose Semantics | Accessibility UI trên thiết bị và system apps |
| Tìm phần tử | View ID, text, contentDescription, ViewMatcher | onNode, SemanticsMatcher, testTag, role/state | uiAutomator DSL/predicates, resource/text |
| Tác vụ | onView().perform()/check() | onNode().performClick()/assert...() | Interact với system/other app windows |
| Đồng bộ | Main looper và registered IdlingResources | Compose clock, idle, idling resources | Wait for element/window/device conditions |
| Test XML/RecyclerView | Rất phù hợp | Không phù hợp cho children thuần Views | Có thể nhưng thường quá rộng |
| Test Composable | Không tìm riêng composables bằng ViewMatchers | Rất phù hợp | Chỉ thấy semantics được expose |
| Permission dialog/Settings | Không là lựa chọn chính | Không là lựa chọn chính | Phù hợp |
| Mức kiểm soát source app | Thường gần code app | Testable composables/semantics | Có thể thao tác qua app boundaries |
| Điều kiện chạy | Instrumented Android UI test | Compose UI test trên thiết bị; một số cấu hình local khác | Device/instrumented test |

### 2.1. Chọn theo phần tử cần test

- Android EditText, TextInputLayout, RecyclerView, XML dialog → **Espresso**.
- Compose TextField, Button, LazyColumn, custom composable → **ComposeTestRule**.
- User permission sheet, Settings, notification shade, hệ thống Photo Picker → **UI Automator**.
- Màn hybrid có View container và ComposeView → có thể dùng **cả Espresso và Compose rule**.
- Test thuật toán validation hay reducer → Kotlin/JVM unit test, không phải UI test.

**Nguyên tắc:** Dùng công cụ nhỏ nhất kiểm tra đúng boundary. UI Automator chạy ngoài app process và rất hữu ích cho system flows, nhưng thường chậm và nhạy với version/locale hơn những test component nội bộ app.

## 3. Kiến trúc dễ kiểm thử

~~~mermaid
flowchart TD
    E["Espresso: Views"] --> SCREEN["FieldReports screen"]
    C["ComposeTestRule: Compose"] --> SCREEN
    U["UI Automator: system UI"] --> SYS["Android permission/Settings/external app"]
    SCREEN --> HOLDER["ViewModel and UI state"]
    HOLDER --> DOMAIN["Validation and business use cases"]
    DOMAIN --> REPO["Repository / account guard"]
    REPO --> FAKE["Test fake store, fake network, staged fixtures"]
    REPO --> REAL["Production adapters: DB, HTTP, OS"]
    HOLDER --> SCREEN
~~~

Test UI hiệu quả khi màn hình nhận **typed UI state** và **action callbacks** rõ ràng. Có thể dựng component với fake data: `ReportUiState(LOCAL_SAVED, account=A, report=R-104)` rồi assert content. Trong end-to-end, app dùng backend staging và test account riêng; **không đưa debug unlock/quyền vượt kiểm tra vào production** chỉ để automation dễ hơn.

### 3.1. Test pyramid

- Nhiều unit tests cho validation/transition/idempotency;
- Một tập component UI tests cho nhập liệu, loading, error, navigation;
- Một số device tests cho permission, system picker và process recreation;
- Ít E2E tests cho hành trình quan trọng nhất, có backend staging và isolation.

Khi một UI test phải chờ rất nhiều hệ thống mới biết validator có chấp nhận 10 ký tự không, test đó đang đặt sai tầng.

## 4. Hợp đồng phần tử cho FieldReports

| Thành phần | Android Views | Compose | Mục tiêu |
| --- | --- | --- | --- |
| Mô tả | R.id.report_description | testTag("report_description") | Input có nhãn/hint |
| Lỗi mô tả | TextInputLayout error / R.id.description_error | testTag("description_error") | Lỗi ngay gần input |
| Lưu | R.id.save_draft_button | testTag("save_draft_button") | Commit local draft |
| Đồng bộ | R.id.sync_button | testTag("sync_button") | Bắt đầu/retry sync |
| Badge trạng thái | R.id.sync_status | testTag("sync_status") | LOCAL_SAVED/QUEUED/SYNCED |
| Danh sách | R.id.reports_recycler | LazyColumn | Hiển thị đúng owner |
| Item report | ViewHolder scoped by ID | testTag("report_R-104") | Không nhầm report |
| Banner lỗi | R.id.error_banner | testTag("error_banner") | Có next action |
| Retry | R.id.retry_button | testTag("retry_button") | Hành động theo cùng logical op |

**IDs giả định cho bài học:** Không tự tạo IDs này trong project thật nếu component có tên khác. Stable testTag không thay nhãn accessibility; một icon phải có contentDescription, semantics role/state đủ cho TalkBack. Nếu danh sách có hai text giống nhau, scope theo report ID ổn định.

### 4.1. Viết oracle trước test

Một test Lưu có thể cần xác nhận:

1. Nút Save được hiển thị và enabled.
2. User nhập mô tả và bấm.
3. Trong lúc commit, status thể hiện saving (nếu UI có).
4. Sau repo commit, status LOCAL_SAVED.
5. Không hiện SYNCED khi backend chưa ACK.
6. Nếu DB thất bại, status ERROR và retry rõ; không mất user input.

Test UI xác minh các tín hiệu trên, trong khi repository integration test xác minh nội dung thực đã commit.

## 5. Cấu trúc source sets và AndroidX Test setup

~~~text
app/src/main/             Production Android app
app/src/test/             JVM unit tests
app/src/androidTest/      Instrumented UI tests
~~~

Ví dụ cấu hình Gradle Kotlin DSL với versions dạng placeholder:

~~~kotlin
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
}

dependencies {
    androidTestImplementation(
        "androidx.test.ext:junit:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test:core:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test:rules:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test.espresso:espresso-core:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test.espresso:espresso-contrib:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test.espresso:espresso-intents:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.test.espresso:espresso-idling-resource:<compatible-version>"
    )
    androidTestImplementation(
        "androidx.compose.ui:ui-test-junit4:<compose-version>"
    )
    debugImplementation(
        "androidx.compose.ui:ui-test-manifest:<compose-version>"
    )
    androidTestImplementation(
        "androidx.test.uiautomator:uiautomator:<compatible-version>"
    )
}
~~~

Thay placeholders bằng version catalog/Compose BOM phù hợp Android Gradle Plugin, Kotlin và SDK. Google hiện tài liệu hóa UI Automator **2.4.0** với API DSL hiện đại; vì thế phải kiểm tra API của dependency thực tế thay vì trộn ví dụ DSL 2.4 với API UiDevice đời cũ. **Không** chạy các dòng `<compatible-version>` nguyên văn.

### 5.1. Chạy tests ở đâu?

Một instrumented test được chạy với AndroidJUnitRunner trên emulator hoặc thiết bị. Cần app/test APK, quyền môi trường thử, test accounts, backend fixtures và reset state. Không dùng account/ảnh/token khách hàng thật. Robolectric có thể hữu ích với một số tests nhanh, nhưng không thay một test system permission thực tế trên device.

## 6. Espresso: matcher, action, assertion

Espresso dùng:

~~~text
onView(ViewMatcher)
    .perform(ViewAction)
    .check(ViewAssertion)
~~~

Ví dụ UI View-based report editor:

~~~kotlin
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.ext.junit.rules.ActivityScenarioRule
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.action.ViewActions.replaceText
import androidx.test.espresso.action.ViewActions.closeSoftKeyboard
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.espresso.matcher.ViewMatchers.withText
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed
import org.hamcrest.Matchers.allOf
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LegacyReportUiTest {

    @get:Rule
    val activityRule = ActivityScenarioRule(
        LegacyReportActivity::class.java
    )

    @Test
    fun savesDraftAndShowsLocalSavedStatus() {
        onView(withId(R.id.report_description))
            .perform(
                replaceText("Báo cáo an toàn hiện trường"),
                closeSoftKeyboard()
            )

        onView(withId(R.id.save_draft_button))
            .perform(click())

        onView(
            allOf(
                withId(R.id.sync_status),
                withText("Đã lưu trên thiết bị")
            )
        ).check(matches(isDisplayed()))
    }
}
~~~

**Lưu ý:** `LegacyReportActivity` và các `R.id` là thành phần giả định của ứng dụng, không có sẵn trong Android SDK. Một test thực cần fixture khiến repo commit thành công và UI cập nhật state. `ActivityScenarioRule` khởi chạy Activity theo lifecycle phù hợp, không làm backend tự có dữ liệu.

### 6.1. `replaceText` hay `typeText`?

- `replaceText` thay toàn bộ nội dung, nhanh và ổn định khi test một giá trị.
- `typeText` hữu ích khi yêu cầu kiểm tra tiến trình typing/onTextChanged/IME.
- `closeSoftKeyboard` giúp nút không bị IME che trên một số màn.
- Muốn kiểm tra action IME Search/Done, dùng matcher/action phù hợp thay vì chỉ replaceText.

## 7. Espresso: chọn phần tử không mơ hồ

Matcher chỉ theo text có thể thất bại nếu hai nút cùng ghi “Lưu”. Dùng View ID và scope vào vùng cụ thể.

~~~kotlin
import androidx.test.espresso.matcher.ViewMatchers.*
import org.hamcrest.Matchers.allOf

onView(
    allOf(
        withId(R.id.save_draft_button),
        isDisplayed(),
        isDescendantOfA(
            withId(R.id.report_editor_container)
        )
    )
).perform(click())
~~~

**Không dùng tọa độ pixel cố định:** Một tap `(100, 800)` có thể nhấn sai khi density, font scale, navigation bar, màn hình gập hoặc orientation thay đổi. Dùng View ID/semantics để chọn action; gesture tọa độ chỉ hợp lệ khi chính yêu cầu là tương tác hình học (kéo/zoom trên canvas).

### 7.1. Localization tests khác interaction tests

Nếu test nội dung bản dịch tiếng Việt, `withText("Lưu")` là assertion hợp lý khi locale đã được cố định. Nếu mục tiêu chỉ bấm nút lưu, View ID hoặc semantic action ổn định hơn bản dịch. Không hard-code tiếng Anh trong một app đang chạy tiếng Việt rồi coi test fail là bug nghiệp vụ.

## 8. Espresso: test validation và lỗi gần input

~~~kotlin
@Test
fun blankDescriptionShowsError() {
    onView(withId(R.id.report_description))
        .perform(
            replaceText("  "),
            closeSoftKeyboard()
        )

    onView(withId(R.id.save_draft_button))
        .perform(click())

    onView(withId(R.id.description_error))
        .check(
            matches(withText("Vui lòng nhập mô tả"))
        )
}
~~~

**Widget cụ thể:** `description_error` là TextView trong layout giả định. Nếu dùng Material `TextInputLayout.setError`, cần matcher phù hợp implementation (error text/property trong widget), không tự kỳ vọng có một R.id.description_error bất kỳ. Unit test đã kiểm tra `"  "` không đạt validation; UI test phải chứng minh lỗi hiển thị đúng, focus/điều hướng dễ hiểu, và không báo local commit thành công.

### 8.1. Không chỉ assert message

Nếu UI hiển thị lỗi nhưng repository vẫn tạo report, test chỉ so text sẽ bỏ sót. Có thể bổ sung một assertion trên fake repository effect count hoặc một integration test database. Đừng biến test thành kiểm tra implementation call sequence quá chi tiết; quan sát **không có bản nháp sai được lưu** mới là business contract.

## 9. RecyclerView và nội dung ngoài viewport

RecyclerView chỉ giữ một số ViewHolders đang hiển thị. Khi R-104 ở cuối list, `onView(withText("R-104"))` có thể không tìm thấy. Espresso-contrib cung cấp `RecyclerViewActions`.

~~~kotlin
import androidx.test.espresso.contrib.RecyclerViewActions
import androidx.recyclerview.widget.RecyclerView
import androidx.test.espresso.matcher.ViewMatchers.hasDescendant
import androidx.test.espresso.matcher.ViewMatchers.withText

onView(withId(R.id.reports_recycler))
    .perform(
        RecyclerViewActions.scrollTo<RecyclerView.ViewHolder>(
            hasDescendant(withText("R-104"))
        )
    )

onView(withText("R-104"))
    .check(matches(isDisplayed()))
~~~

Cần khai báo `espresso-contrib` tương thích và adapter bind text đó. Nếu có nhiều items cùng text, scope matcher theo report ID/contentDescription; không dùng adapter index làm ID nghiệp vụ vì sort, filter và pagination có thể thay vị trí.

### 9.1. Empty/loading/error không được trộn

- Danh sách rỗng **sau khi load thành công** → empty state.
- Network đang tải → loading state.
- Network bị lỗi → retry/error state.
- Account B login → không hiển thị cache reports của A.
- Pagination load thêm → không duplicate rows.

Mỗi state có UI contract riêng; một test thấy RecyclerView có 0 child không chứng minh “không có dữ liệu” nếu loading chưa xong.

## 10. Espresso Intents: kiểm tra hành vi gọi ứng dụng ngoài

App có thể mở camera, hệ thống chọn ảnh hoặc document picker bằng Intent/Activity Result API. **Đa số tests giao diện nội bộ không cần mở camera thật.** Với các flows dùng Intent, `espresso-intents` hỗ trợ kiểm tra app đã launch action mong muốn hoặc stub kết quả trả về.

~~~kotlin
import android.content.Intent
import androidx.test.espresso.intent.Intents
import androidx.test.espresso.intent.Intents.intended
import androidx.test.espresso.intent.matcher.IntentMatchers.hasAction
import org.junit.Before
import org.junit.After
import org.junit.Test

class AttachmentPickerIntentTest {

    @Before fun startIntentInterception() {
        Intents.init()
    }

    @After fun stopIntentInterception() {
        Intents.release()
    }

    @Test
    fun addAttachmentLaunchesExpectedDocumentIntent() {
        onView(withId(R.id.add_attachment_button))
            .perform(click())

        intended(hasAction(Intent.ACTION_OPEN_DOCUMENT))
    }
}
~~~

**Cảnh báo về mẫu:** Test chạy thực cần launch Activity trong fixture và chỉ dùng matcher `ACTION_OPEN_DOCUMENT` nếu app **thực sự triển khai** ACTION_OPEN_DOCUMENT. AndroidX Photo Picker có thể dùng ACTION_PICK_IMAGES, OEM/system picker hoặc fallback khác tùy thiết bị/library; test phải kiểm tra **contract của picker adapter**, không buộc mọi loại picker dùng một action. Cần thêm dependency `espresso-intents` và stub hợp lệ nếu test callback.

### 10.1. UI Automator cho giao diện picker thật

Nếu mục đích là đảm bảo Android system picker thực hoạt động và user có thể chọn/từ chối file, dùng UI Automator/E2E với thiết bị/fixtures đã kiểm soát, không dựa vào Espresso Intents stub. Test full provider flow có thể phụ thuộc app bên ngoài và đòi data setup; tách khỏi suite unit/component nhanh.

### 10.2. An toàn của URI callback

Một content URI có thời hạn quyền truy cập riêng; UI chỉ được báo ảnh đã nhập khi importer đã copy/validate theo policy. Test các kết quả cancel, provider error, permission revoked và callback tới sau account switch A → B, không giả một URI string là file path vĩnh viễn.

## 11. Espresso IdlingResource: khi nào UI thật sự idle?

Espresso có synchronization với main message queue và các idling resources đã đăng ký, **không tự quan sát mọi coroutine, HTTP client, WorkManager hoặc custom executor**. Khi một action UI kích hoạt async repository, test cần biết lúc state có thể assert.

Ví dụ `CountingIdlingResource` có thể tracking một công việc liên quan UI:

~~~kotlin
import androidx.test.espresso.idling.CountingIdlingResource

class UiAsyncTracker {
    val idling = CountingIdlingResource("FieldReportsSave")

    suspend fun <T> track(block: suspend () -> T): T {
        idling.increment()
        try {
            return block()
        } finally {
            idling.decrement()
        }
    }
}
~~~

Đăng ký trước thao tác sẽ tạo async work:

~~~kotlin
import androidx.test.espresso.IdlingRegistry
import org.junit.Before
import org.junit.After

lateinit var tracker: UiAsyncTracker

@Before
fun registerIdleness() {
    tracker = testDependencies.uiAsyncTracker
    IdlingRegistry.getInstance().register(tracker.idling)
}

@After
fun clearIdleness() {
    IdlingRegistry.getInstance().unregister(tracker.idling)
}
~~~

`testDependencies` là hook dependency injection giả định. **Không** khởi tạo một tracker ở test khác với tracker mà production/repository đang increment, vì Espresso sẽ thấy tracker idle giả. Không dùng global tracker vĩnh viễn bận cho periodic WorkManager; chỉ đếm công việc có ý nghĩa với UI assertion.

### 11.1. Idle không phải SYNCED

Khi tracker counter về 0, công việc theo scope được đánh dấu xong, nhưng business state có thể vẫn REMOTE_UNKNOWN. Assertion phải xác minh **status text** và server fixture state phù hợp, không nhầm “UI đã idle” với “server đã commit”.

### 11.2. Không quên unregister

Một resource bị bỏ quên khiến test sau đợi không dứt hoặc bị ảnh hưởng bởi công việc test trước. `@After`/try-finally phải cleanup, kể cả khi test fail. Hạn chế reference Activity/View trong IdlingResource để tránh leaks.

## 12. Compose Semantics: cây tìm kiếm khác View hierarchy

Compose render trong Compose host, nhưng các nodes UI được test thông qua **Semantics tree**, không phải tương ứng 1:1 với các Android Views.

~~~text
Composable hierarchy:
  ReportScreen
    Column
      OutlinedTextField(description)
      Button(save)
      Row(status)
      LazyColumn(reports)

Semantics tree:
  EditableText, Text, OnClick, Role,
  StateDescription, ContentDescription, TestTag
~~~

Espresso có thể tìm ComposeView container nhưng không tự tìm một Compose `Button` như Android Button có `R.id` riêng. ComposeTestRule có selectors phù hợp: `onNodeWithText`, `onNodeWithTag`, `onNode(hasContentDescription(...))`, `onAllNodes`.

### 12.1. Merged và unmerged trees

Theo mặc định Compose UI testing tìm trên **merged semantics tree**. Các composables như Button/clickable thường merge descendant text/semantics để thành một node phù hợp tương tác. Nếu tìm child riêng không thấy:

~~~kotlin
composeRule.onRoot().printToLog("MERGED_TREE")
composeRule.onRoot(useUnmergedTree = true)
    .printToLog("UNMERGED_TREE")
~~~

Dùng `useUnmergedTree = true` **khi có lý do về semantics**; đừng bật vô điều kiện để sửa matcher sai, vì merged hierarchy thường phản ánh semantic target tự nhiên. Có thể cải thiện semantics của custom component thay vì phụ thuộc sâu vào cấu trúc implementation.

### 12.2. Semantics dùng cho người dùng trợ năng

TestTag không phải accessible label. Các button chỉ có Icon phải có `contentDescription`/Role/OnClick rõ ràng. `stateDescription` hữu ích cho công tắc, tiến trình, tình trạng selected. Nội dung có semantics đúng giúp cả automation và TalkBack, nhưng automated checks vẫn cần test thật với accessibility services.

## 13. Hai test rules Compose và setup cơ bản

Compose UI Test cung cấp hai lựa chọn quen thuộc:

- `createComposeRule()` để `setContent { ... }` và kiểm thử composable cô lập.
- `createAndroidComposeRule<MainActivity>()` khi cần Activity thật và tương tác navigation/integration.
- Một số API `runComposeUiTest` tùy phiên bản hỗ trợ test scope khác; không trộn nhiều rule/controllers nếu không có contract rõ.

Dependencies instrumented thường gồm `androidx.compose.ui:ui-test-junit4` và test manifest khi dùng `createComposeRule`. Cấu hình Gradle theo phiên bản Compose BOM/version catalog của project.

~~~kotlin
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule
import org.junit.Test

class ReportComposableTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun simpleTextIsVisible() {
        composeRule.setContent {
            androidx.compose.material3.Text(
                text = "R-104"
            )
        }
        composeRule.onNodeWithText("R-104")
            .assertIsDisplayed()
    }
}
~~~

**Test này chỉ là smoke test:** Nó cho thấy rule/semantics hoạt động, chưa chứng minh Form Save/Sync. Cần test state và user actions ở phần sau.

## 14. Composable FieldReports có state và callback rõ ràng

Tách phần trình bày khỏi việc gọi network/database:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

data class ReportUiState(
    val reportId: String,
    val description: String,
    val syncStatusLabel: String,
    val isSaving: Boolean = false,
    val validationError: String? = null
)

@Composable
fun ReportEditor(
    state: ReportUiState,
    onDescriptionChange: (String) -> Unit,
    onSave: () -> Unit,
    onSync: () -> Unit
) {
    Column {
        Text("Báo cáo: " + state.reportId)

        OutlinedTextField(
            value = state.description,
            onValueChange = onDescriptionChange,
            modifier = Modifier.testTag("report_description"),
            label = { Text("Mô tả") },
            isError = state.validationError != null
        )

        if (state.validationError != null) {
            Text(
                text = state.validationError,
                modifier = Modifier.testTag("description_error")
            )
        }

        Button(
            onClick = onSave,
            enabled = !state.isSaving,
            modifier = Modifier.testTag("save_draft_button")
        ) {
            Text("Lưu nháp")
        }

        Button(
            onClick = onSync,
            modifier = Modifier.testTag("sync_button")
        ) {
            Text("Đồng bộ")
        }

        Text(
            text = state.syncStatusLabel,
            modifier = Modifier.testTag("sync_status")
        )
    }
}
~~~

**Code giảng dạy:** Đây là composable chưa có layout spacing, accessibility heading, content paddings, loading indicator, keyboard settings, `supportingText` và domain validation. Chỉ trình bày rõ dữ liệu vào (`ReportUiState`) và actions ra (callbacks). Khi dùng `OutlinedTextField`, testTag gắn lên text field node nên test có thể truy cập semantics EditableText.

### 14.1. Không tạo side effects trong composition body

Nếu code gọi `repository.save()` hoặc `sync()` trực tiếp ở body, recomposition có thể gọi lặp. Event xử lý trong ViewModel/use case hoặc đúng effect APIs với keys/lifecycle; UI test phải kiểm tra recomposition không làm duplicate network effects.

## 15. Compose UI test: nhập mô tả, bấm Lưu và assert status

Test dựng UI với state có thể thay đổi mà không cần database hoặc mạng thật:

~~~kotlin
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class ReportEditorComposeTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun saveChangesStatusOnlyAfterCallback() {
        var saveCount = 0

        rule.setContent {
            var description by remember {
                mutableStateOf("")
            }
            var status by remember {
                mutableStateOf("Chưa lưu")
            }

            ReportEditor(
                state = ReportUiState(
                    reportId = "R-104",
                    description = description,
                    syncStatusLabel = status
                ),
                onDescriptionChange = { description = it },
                onSave = {
                    saveCount++
                    // In this fixture, the callback simulates
                    // a successful local commit.
                    status = "Đã lưu trên thiết bị"
                },
                onSync = {}
            )
        }

        rule.onNodeWithTag("report_description")
            .performTextInput("Báo cáo hiện trường")

        rule.onNodeWithTag("save_draft_button")
            .performClick()

        rule.onNodeWithTag("sync_status")
            .assertTextEquals("Đã lưu trên thiết bị")

        rule.runOnIdle {
            assertEquals(1, saveCount)
        }
    }
}
~~~

**Giới hạn:** `onSave` mock trong test tự cập nhật status; đây là **component UI callback test**, không chứng minh local DB đã commit thật. Một integration test cần dùng fake repository có success/failure/hang states, và khẳng định chỉ sau success ViewModel mới phát LOCAL_SAVED. Không đổi test thành luôn cập nhật success mà không có case failure, vì test đó sẽ che bug quan trọng.

### 15.1. `performTextInput` không là validator test

`performTextInput` xác nhận text field có editable semantics và callback update đúng. Validation rule 10–500 ký tự phải được test ở unit domain; UI test đảm bảo lỗi hiển thị khi ViewModel trả errors.

## 16. Compose selectors, tags và tính duy nhất

Tìm bằng tag:

~~~kotlin
rule.onNodeWithTag("save_draft_button").performClick()
~~~

Tìm bằng semantics text:

~~~kotlin
rule.onNodeWithText("Lưu nháp").assertIsDisplayed()
~~~

Tìm nhiều nodes rồi kiểm số lượng:

~~~kotlin
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.onAllNodesWithTag

rule.onAllNodesWithTag("report_item")
    .assertCountEquals(3)
~~~

**Cẩn thận:** LazyColumn chỉ compose các items cần thiết trong viewport/cache, nên `onAllNodesWithTag("report_item").assertCountEquals(3)` không phải cách đo tổng số reports nếu list có phân trang hoặc nhiều items ngoài viewport. Để test tổng data, dùng unit test list state; UI test scroll đến item mục tiêu và kiểm tra nó visible.

### 16.1. Tags ổn định không phải IDs chứa PII

Dùng `report_R-104` trong fixture an toàn; production có thể dùng opaque report IDs nhưng không đưa account email/token, GPS hay file names nhạy cảm vào testTag/accessibility tree. Test tags có thể xuất hiện trong UI hierarchy/tooling, không là nơi chứa dữ liệu bí mật.

### 16.2. Merged tree và node không duy nhất

Khi `onNodeWithText("Đồng bộ")` tìm ra hai buttons, match fail do nhiều nodes. Ưu tiên stable tag hoặc scope qua parent semantics. `useUnmergedTree` chỉ khi child semantics thực sự cần quan sát; nhiều nodes có thể do layout/semantics chứ không nhất thiết là bug framework.

## 17. Compose LazyColumn, scroll, paging và item identity

LazyColumn có thể chỉ compose visible items. Test một row ngoài viewport cần scroll theo semantics:

~~~kotlin
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performScrollToNode

rule.onNodeWithTag("reports_list")
    .performScrollToNode(
        hasText("R-104")
    )

rule.onNodeWithText("R-104")
    .assertIsDisplayed()
~~~

**Điều kiện:** `reports_list` thực là scrollable semantics node (thường LazyColumn), item có text semantics “R-104”, và nó thuộc dataset đã load. Nếu item không tồn tại hoặc list chưa sẵn sàng, `performScrollToNode` báo lỗi; test phải thiết lập fixture/UI state đúng trước khi thao tác.

### 17.1. Stable keys và testTag

Một LazyColumn nên dùng stable item keys khi có cập nhật/sort/paging. UI test nên assert item tương ứng report ID và trạng thái đúng, không chọn `onChildAt(3)` rồi hy vọng item thứ 4 là R-104 sau mỗi sync.

### 17.2. Loading/empty/error/paging cần bốn tests khác nhau

- State loading → hiển thị progress, không sớm hiển thị “Không có báo cáo”.
- State empty đã load → empty message + CTA.
- Network error → error + Retry action.
- Page tiếp theo → rows được thêm không duplicate IDs, scroll vẫn hoạt động.

## 18. Compose synchronization: mainClock và idleness

Compose test APIs tự đồng bộ trước các actions/assertions khi có hoạt động Compose. `mainClock` là virtual clock điều khiển recomposition, animation, gestures. Thông thường **không cần sleep**.

~~~kotlin
rule.mainClock.autoAdvance = true
rule.waitForIdle()
~~~

Nếu cần test animation ở một frame cụ thể:

~~~kotlin
rule.mainClock.autoAdvance = false
// Trigger animation in a controlled fixture.
rule.mainClock.advanceTimeByFrame()
rule.waitForIdle()
// Inspect known node properties.
// Restore autoAdvance for later assertions.
rule.mainClock.autoAdvance = true
~~~

**Đừng nhầm:** `mainClock` không điều khiển toàn bộ Android OS/main looper/network/WorkManager và không làm IO thật chạy nhanh như virtual time. Khi `autoAdvance=false`, `waitForIdle` chờ idling resources/layout/draw nhưng **không tự chạy tiếp các Compose frames** như ở chế độ auto. Nếu muốn kiểm tra thời điểm giữa animation, điều khiển clock có chủ đích và biết node query có thể gây synchronization.

### 18.1. `waitUntil` cho công việc ngoài Compose

~~~kotlin
rule.waitUntil(timeoutMillis = 5_000) {
    fakeRepository.hasCompletedSave
}
rule.onNodeWithTag("sync_status")
    .assertTextEquals("Đã lưu trên thiết bị")
~~~

`fakeRepository.hasCompletedSave` phải là read thread-safe hoặc exposed state có synchronization, không là Boolean mutable racy giữa nhiều threads. `waitUntil` kiểm tra điều kiện có thể quan sát với timeout; dùng **chỉ khi** thao tác có thể hoàn thành trong test fixture. Không đợi một BGTask/WorkManager mà OS có thể trì hoãn vô hạn.

### 18.2. External work và IdlingResources

Khi app có network/database executor ngoài Compose, cần fake controllable state, registered IdlingResource hoặc wait for observable condition. Compose rule cũng có register/unregister idling resources theo API của nó; Espresso idling trong app hybrid có thể cần phối hợp. Không dùng `Thread.sleep(2000)` để giải quyết timing.

## 19. Test loading và lỗi bất đồng bộ bằng fake state transitions

Một test dễ bị flaky nếu bắt đầu HTTP thật rồi chờ spinner. Cách tốt là fake repository có controlled signals:

~~~text
Test scenario:
  fake repository begins in Loading
  Compose screen displays progress + Save disabled
  test releases fake completion: LocalSaved
  screen displays "Đã lưu trên thiết bị"
  server remains unconfirmed: no "Đã đồng bộ"

Alternative:
  fake repository emits DiskError
  screen displays error banner + Retry
  user input still available
~~~

Phân biệt các thời điểm assertion:

1. **Before completion:** Loading/saving; nút không tạo double-submit.
2. **On success:** LocalSaved, not Synced.
3. **On failure:** Error, user input giữ lại, retry hợp lệ.
4. **After network confirmation:** Synced chỉ khi canonical server ACK.

**Không gán status bằng timer random trong test**; dùng fake actor/Flow/StateFlow có test barrier hoặc fake repository có phương thức `completeSave()`, `failSave()`. Các events được phát đúng order để tests ổn định.

## 20. Màn hybrid: ComposeView trong XML và AndroidView trong Compose

Ứng dụng đang migration có thể có:

~~~text
Activity XML:
  Toolbar (Android View)
  RecyclerView (Android View)
  ComposeView (Compose content)
      Compose Button "Đồng bộ"
      Compose Text status

Compose screen:
  Column (Compose)
  AndroidView(factory = { LegacyAttachmentPickerView(...) })
~~~

Google hướng dẫn: với app hybrid, dùng **Espresso `onView` cho Views**, **Compose test rule cho composables**. Không cần ép mọi element về cùng một selector API.

~~~kotlin
@Test
fun hybridScreenUpdatesLegacyLabelAfterComposeClick() {
    onView(withId(R.id.legacy_status_label))
        .check(matches(withText("Chưa đồng bộ")))

    composeRule.onNodeWithTag("sync_button")
        .performClick()

    onView(withId(R.id.legacy_status_label))
        .check(matches(withText("Đang đồng bộ")))
}
~~~

**Tiền đề:** Activity/hybrid test fixture đã launch và có cả Espresso và Compose rule gắn vào đúng Activity. Callback thực sự phải update legacy TextView qua shared ViewModel/state. Nếu status đổi bất đồng bộ, thêm idling/observable wait; đừng gọi Compose rule và `onView` trong một test không có setup.

### 20.1. Compose tags qua UI Automator

Khi cần chọn Compose node từ UI Automator (ví dụ cross-app E2E), Compose có semantics property `testTagsAsResourceId = true` áp dụng cho subtree. Điều này cho phép tags được expose như resource ID theo contract; cân nhắc không bật bừa mọi màn để khỏi lộ internal test metadata. UI Automator cũng có thể dùng text/contentDescription khi phù hợp.

### 20.2. Experimental hybrid APIs

Một số API mới cho phép scope Compose root theo View Interaction ở các Compose UI Test alpha versions. Chỉ dùng nếu project phụ thuộc version có API và chấp nhận tính experimental; cách ổn định vẫn là explicit Espresso cho View, Compose rule cho Compose. Đừng viết code production phụ thuộc method từ alpha vì đọc thấy trên trang docs hiện tại mà không kiểm tra dependency của app.

## 21. UI Automator: khi giao diện không còn thuộc ứng dụng

Nếu người dùng bấm “Chọn ảnh”, Android có thể hiển thị Photo Picker; nếu cần cấp quyền, hệ điều hành hiện permission dialog; nếu user mở Settings, app chuyển sang giao diện hệ thống. Espresso/ComposeTestRule kiểm tra UI **bên trong app** rất tốt nhưng thường không là công cụ thích hợp cho những màn hình ở process khác.

**UI Automator** tương tác với thiết bị và có thể tìm accessibility elements từ system apps; dùng nó cho:

- Permission dialog và thay đổi các quyền quan trọng;
- Settings/App info, bật/tắt notification hoặc quyền;
- Notification shade/quick settings khi test các hành vi thuộc OS;
- System file/Photo Picker và share chooser trong end-to-end test;
- Tương tác chuyển qua browser/app khác;
- Multiwindow, app foreground/background visibility theo phạm vi test;
- Các luồng user journey từ màn hình launcher hoặc app khác.

### 21.1. UI Automator 2.4 DSL hiện đại

Tài liệu Android hiện tại mô tả DSL từ UI Automator **2.4**:

~~~kotlin
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.uiAutomator
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class FieldReportsSystemJourneyTest {

    @Test
    fun startAppAndLocateHomeAction() {
        uiAutomator {
            startApp("com.example.fieldreports")
            onElement {
                textAsString() == "Báo cáo"
            }.click()
        }
    }
}
~~~

**Điều kiện:** Cần `androidx.test.uiautomator:uiautomator:2.4.0` hoặc dependency tương thích DSL và app fixture có element “Báo cáo”. Ở các dự án dùng UI Automator đời cũ, API `UiDevice`, `By`, `Until` khác cách viết; **không trộn imports hai đời** mà không kiểm tra build. Cú pháp ví dụ giả định hệ thống/locale tiếng Việt đã thiết lập.

### 21.2. Test selector system UI phải linh hoạt

Permission dialog wording, text và UI structure có thể thay đổi theo Android version, OEM, locale và targetSdk. UI Automator chỉ nên nhấn một action có semantics đáng tin, xác nhận state OS sau action, và luôn reset permission trong test fixture an toàn. **Không hard-code tọa độ** nút “Cho phép” hoặc tin một selector text tiếng Anh tồn tại trên mọi bản Android.

## 22. Permission test: kiểm tra ba outcome, không chỉ nút Cho phép

Màn hình báo cáo dùng camera hoặc vị trí có thể gặp:

1. **GRANTED:** User cho phép, app tiếp tục đúng scope.
2. **DENIED:** User từ chối, app giải thích và có fallback hợp lệ.
3. **RESTRICTED/UNAVAILABLE:** OS, policy hoặc phần cứng khiến capability không dùng được.

Android permission tests nên chia:

| Tầng | Mục tiêu | Công cụ |
| --- | --- | --- |
| Unit | Reducer nhận PermissionDenied → UI state giải thích | JUnit |
| Compose/Espresso | Nút “Chụp ảnh” và banner/no-permission đúng | Compose/Espresso |
| System permission | Dialog thật, user chọn Allow/Deny | UI Automator |
| App lifecycle | Return from Settings, recheck permission | Device test |
| Security | Không lách quyền/MDM, không ghi vị trí giả | Integration/security tests |

### 22.1. Tránh giả định “permission được grant” nghĩa mọi thao tác thành công

Camera có thể bận hoặc không tồn tại; location permission có thể cho approximate, nhưng GPS chưa có fix; file provider có thể unavailable. UI phải hiển thị trạng thái chính xác. Unit test model và UI test fake capability có thể bao phủ nhiều trường hợp nhanh; test OS chỉ cần các hành vi platform thực sự quan trọng.

### 22.2. Reset permissions để test độc lập

Permissions có history user choices (chưa hỏi, đã từ chối, bị giới hạn), và có thể không hiện dialog khi một quyền đã cấp hoặc bị đánh dấu không hỏi lại. Trước test, chuẩn bị app state/permissions có thể kiểm soát trên test device. Không giả rằng test trước chưa từng bấm Allow. Đừng chạy lệnh sửa quyền/Settings trên device production của người dùng.

## 23. Navigation test: màn hình, back stack, deep link và process recreation

Một flow thường gặp:

~~~text
Report list
  → Open R-104
  → Edit description
  → Save draft
  → Back to report list
  → Reopen R-104
~~~

UI test cần kiểm tra:

- Tap report ID mở đúng R-104, không nhầm item do sorting.
- Title/metadata trùng report của account A/X.
- Save hoạt động với API/repository fake/fixture.
- Back không tạo upload mới.
- Reopen tải draft đã lưu thay vì lấy string tạm trong Composable/View.
- App nhận deep link R-104 khi cold start: xác thực và định tuyến đúng.
- Nếu user đang B/Y mà link thuộc A/X, UI không hiển thị nội dung A; backend cũng kiểm tra.
- Navigation result/callback không bị áp dụng hai lần khi Activity recreate.

### 23.1. ActivityScenario.recreate không chứng minh process death

Với Views, ActivityScenario.recreate() kiểm tra Activity recreation; với ComposeActivity, dùng ActivityScenario/AndroidComposeTestRule và state restoration phù hợp. Nhưng **ViewModel và saved state có thể sống qua recreate**, còn system process death làm memory mất. Cần test process death riêng với process identity nếu muốn khẳng định dữ liệu survive.

### 23.2. Không test navigation bằng số lượng NavController calls

Một ViewModel `navigateToReport("R-104")` có thể được gọi đúng một lần nhưng màn hình cuối vẫn sai do route parsing. UI test nên kiểm tra **report ID/title hiển thị** và Back behavior; unit test có thể kiểm count event khi business yêu cầu không duplicate.

## 24. Offline-first UI: các trạng thái phải phân biệt công khai

FieldReports có các trạng thái:

| State nội bộ | Thông báo UI đề xuất | Hành vi người dùng |
| --- | --- | --- |
| EDITING_UNSAVED | Chưa lưu | Có thể sửa/lưu |
| SAVING_LOCAL | Đang lưu trên thiết bị | Chờ commit, tránh double-tap |
| LOCAL_SAVED | Đã lưu trên thiết bị | Có thể yêu cầu đồng bộ |
| SYNC_QUEUED | Chờ đồng bộ | Có thể xem tiến trình hoặc hủy theo policy |
| RUNNING | Đang đồng bộ | Không hứa server đã nhận |
| REMOTE_UNKNOWN | Đang đối soát kết quả | Retry an toàn cùng operationId |
| NEEDS_AUTH | Cần đăng nhập lại đúng tài khoản | Không dùng token account B |
| REJECTED | Không thể đồng bộ: lỗi có hành động | Giữ draft, giải thích |
| SERVER_CONFIRMED | Đã đồng bộ | Chỉ sau canonical server ACK |

**Một UI test quan trọng:** Khi fake repository trả REMOTE_UNKNOWN sau HTTP timeout, màn hình **không** hiển thị “Đã đồng bộ”. Các tests khác kiểm tra loading/retry, banner và content preservation.

### 24.1. Khi WorkManager enqueue thành công

Nút Đồng bộ có thể enqueue một WorkRequest, nhưng **job accepted không nghĩa đã chạy**, và job finished không luôn nghĩa server canonical success. Test UI hiển thị trạng thái từ domain outbox, không tự gán SYNCED ở callback enqueueUniqueWork.

### 24.2. Offline và khả năng tiếp cận

Banner “Chờ đồng bộ” không nên chỉ đổi icon màu vàng. Có text/stateDescription, VoiceOver không liên quan vì đây là Android nên dùng TalkBack, và nút Retry/Details phải tìm được bằng touch và accessibility focus. Test font scale và TalkBack trên thiết bị thật cho các luồng quan trọng.

## 25. Chuyển tài khoản A/X → B/Y: kiểm tra chống rò dữ liệu qua UI

Một lỗi rủi ro cao:

~~~text
App:
  A opens R-104.
  Background fetch R-104 is still running.
  A logs out; B/Y logs in.
  Old callback returns and updates a shared MutableStateFlow.
UI:
  R-104 appears in B's report list.
~~~

**Không được để điều này xảy ra dù backend từ chối B khi upload.** Test:

1. Fixture A/X mở R-104, fake repository giữ response ở barrier.
2. A logout, màn hình thay bằng login.
3. Bình B/Y login, danh sách B được nạp.
4. Release response cũ của A.
5. Assert R-104 không hiển thị trong B list, không có thumbnail/title/description A.
6. Assert B không thấy nút xuất báo cáo A.
7. Click deep link R-104 khi B login: unauthorized/needs-auth state.
8. Backend staging/mock xác nhận B không gọi được API report A.

### 25.1. Tính đúng đắn của test

Đừng chỉ kiểm tra text R-104 không hiển thị một frame ngay sau logout; phải release **callback cũ** rồi kiểm tra khi UI ổn định. Nếu chưa dùng barrier, test có thể pass vì callback đến trước khi B login hoặc không đến. Dùng fake delayed responses với signal rõ thay vì ngủ chờ.

### 25.2. Ảnh, cache và accessibility tree cũng có thể rò

Một màn hình có thể ẩn Text nhưng vẫn giữ contentDescription hoặc image preview của A. Test UI should assert sensitive node not present/visible trong semantics/accessibility tree, và repository cleanup/account scope phải được integration/security tests xác minh. Không dump toàn bộ dữ liệu nhạy cảm vào test logs hoặc screenshot artifacts.

## 26. Kiểm thử lifecycle khi Views/Compose đang lưu

Các tình huống:

| Trigger | Điều cần kiểm tra |
| --- | --- |
| Rotation | Form còn đúng nội dung đã lưu hoặc unsaved theo policy |
| Activity recreation | Navigation route và UI state nhỏ được restore đúng |
| Process death sau LOCAL_SAVED | Draft lấy từ durable repository, không singleton |
| App background/foreground | Không gọi Save/Sync lặp chỉ vì onResume |
| System permission dialog | Quay lại app reload permission state |
| File picker callback trễ | Không bind file vào account mới |
| Foreground sync và worker cùng chạy | Không tạo hai logical operations |
| Bấm Back khi SAVING | UX rõ, không hứa success nếu chưa commit |
| Android task bị đóng có chủ đích | Không tự xem như process death của OS |

`ActivityScenario.recreate()` hữu ích để test configuration-like recreation, nhưng process death cần test khác; không gọi `am force-stop` rồi coi kết quả là tương đương memory reclaim. **Mục tiêu UI:** trạng thái sau restart trung thực; còn dữ liệu bền vững/operation identity phải được repository/integration/backend tests chứng minh.

### 26.1. UI chỉ là một lớp của kết quả

Màn hình hiện “Đã lưu” nhưng DB chưa commit vẫn là lỗi. Component test có fake commit result, repository integration test có real transaction/readback, device test có kill/relaunch. Không dùng UI test một mình làm bằng chứng durability hoàn chỉnh.

## 27. Accessibility: Semantics/Views cần phục vụ người dùng, không chỉ test automation

Các thuộc tính thường kiểm tra:

- Actionable icon có contentDescription/label phù hợp.
- Button/TextField có role/action semantics, label và trạng thái enabled/disabled.
- Validation error được đọc bởi TalkBack, liên kết được với field.
- Retry/Cancel xuất hiện trong accessibility focus order hợp lý.
- Không dùng màu sắc duy nhất để truyền “đã đồng bộ” hoặc “lỗi”.
- Touch target đủ dùng theo design/system recommendations.
- Screen hỗ trợ font scale lớn, không che nút Save.
- Loading/progress announcements không lặp hoặc che toàn bộ hành động.
- Heading và nhóm thông tin báo cáo có semantics hợp lý.
- Compose merged semantics có thể không giống cây layout; test bằng đúng tree.

### 27.1. Espresso accessibility checks

AndroidX/Espresso có accessibility checks tích hợp phù hợp với test dependencies và accessibility test framework; có thể bật trong instrumented tests để kiểm tra các lỗi phổ biến khi ViewActions chạy. Kết quả automated accessibility checks **không chứng minh mọi flow tốt với TalkBack**; cần manual/assistive-technology test trên device.

### 27.2. Compose accessibility checks

Theo Android API docs hiện hành, Compose có extension `enableAccessibilityChecks()` trong artifact chuyên dụng **`androidx.compose.ui:ui-test-junit4-accessibility`**, với điều kiện **Android API 34+** theo API, và hiện có giới hạn đối với Robolectric. Đây là một lựa chọn bổ sung trên phiên bản hỗ trợ; nếu test setup không đáp ứng, vẫn phải kiểm tra semantics và chạy manual TalkBack tests, không tự import extension vào Compose version chưa có.

### 27.3. Kiểm thử giá trị thay vì “có node”

Một test `onNodeWithTag("retry_button").assertExists()` chưa chứng minh người dùng trợ năng biết nút làm gì. Kiểm tra contentDescription/label/role và action hợp lệ; cho TalkBack focus test các luồng trọng yếu.

## 28. Layout adaptive: font scale, orientation, split screen, dark theme

Một UI có thể pass tại emulator 1080×1920 nhưng lỗi trên tablet, landscape hoặc chữ lớn. Xây matrix:

| Cấu hình | Kỳ vọng |
| --- | --- |
| Font scale mặc định | Tất cả controls đọc được |
| Font scale lớn | Lưu/Retry không bị cắt hoặc chồng text |
| Landscape | Nội dung scroll được, field focus/keyboard hợp lý |
| Small width | Không có button không thể chạm |
| Tablet/large screen | Layout responsive, panel đúng route |
| Foldable/resizable window | Không dựa vào fixed pixel |
| Dark theme | Text/icon có contrast, không mất status |
| RTL/locale khác | Hành động đúng, layout direction hỗ trợ |
| Screen reader | Focus order và announcements phù hợp |
| Reduced motion | Không phụ thuộc animation để hiểu success |

### 28.1. Dùng config matrix có kiểm soát

Một suite nhỏ chạy trên vài kích thước/locale có thể phát hiện regression chính; không nhân mọi UI test với tất cả tổ hợp. Test trọng yếu của màn hình report cần phân tách visual/accessibility trong suite tương ứng. Device farm chạy trên emulator và một số thiết bị thực đại diện cho user base.

### 28.2. Content chiều dài bất thường

Test report title dài, attachment names dài, chữ CJK/Arabic, emoji và validation text đã địa phương hóa. Không giả rằng label tiếng Việt dài bằng tiếng Anh. UI không được cắt nút hành động mà không cho scroll, đặc biệt khi bàn phím đang mở.

## 29. Screenshot và visual regression: chụp cái gì, khi nào?

Screenshot tests hữu ích để bắt:

- Button bị che/cắt trên cỡ màn nhỏ;
- Mất spacing hoặc alignment;
- Text overflow ở locale dài;
- Màu/contrast regression;
- Theme/states bị render sai;
- Một màn loading/error không đúng thiết kế;
- Icon sai vị trí hoặc status hiển thị thiếu.

**Nhưng screenshot giống golden không chứng minh business correctness.** Ví dụ cùng một ảnh màn hình "Đã đồng bộ" có thể xuất hiện khi backend chưa ACK; test domain/API phải chứng minh status đúng.

### 29.1. Kiểm soát tính ổn định golden images

Để tránh noise:

- Cố định emulator image/API, dpi, font scale, locale, timezone, theme.
- Đặt time/IDs/avatars/remote images bằng fixtures ổn định.
- Freeze animation/clock trong phạm vi test phù hợp.
- Tránh hiển thị thời gian thực, random ads, mạng production.
- Xác định pixel tolerance/diff threshold, review thay đổi có chủ đích.
- Không chụp dữ liệu cá nhân/token/ảnh khách hàng thật.
- Nêu thiết bị và test fixture đi kèm screenshot artifact.

### 29.2. Pixel diff không thay semantics assertions

Nếu label “Retry” bị đổi thành “Xóa báo cáo” nhưng kích thước tương tự, pixel diff có thể phát hiện hoặc không tùy threshold; semantics/text assertion là cần thiết. Ngược lại semantic tree có thể đúng nhưng visual text bị che. Hai tầng bổ sung cho nhau.

## 30. Chẩn đoán flaky tests: đồng bộ, selector, fixtures, OS

Flaky UI test là test có kết quả khác nhau khi code/requirements không đổi. Những nguyên nhân chính:

1. Test click trước khi UI sẵn sàng.
2. `Thread.sleep(2000)` không đủ trên CI chậm.
3. View matcher text không duy nhất.
4. Compose semantics merged khiến child node “mất”.
5. RecyclerView/LazyColumn item chưa vào viewport.
6. Fake HTTP trả response ở thứ tự ngẫu nhiên.
7. Network staging shared data bị test khác chỉnh.
8. Locale/theme/font khác giữa devices.
9. Keyboard/permission dialog che nút.
10. Animation chưa settle đúng test clock.
11. Test không unregister IdlingResource.
12. Điều kiện WorkManager/OS scheduler bị giả như deterministic.
13. Data cleanup không làm, B login thừa dữ liệu A.
14. Espresso tìm ComposeButton bằng View ID không tồn tại.
15. Android system picker/OEM UI khác với screenshot golden.

### 30.1. Cách xử lý đúng

| Triệu chứng | Nguyên nhân thường gặp | Hướng giải quyết |
| --- | --- | --- |
| NoMatchingViewException | View chưa tồn tại/chưa visible, sai ID/locale | Print View hierarchy, xác minh state và selector |
| AmbiguousViewMatcherException | Nhiều Views match cùng text | Scope vào container/ID |
| Compose node not found | merged semantics, offscreen, state chưa load | print semantics tree, scroll/wait |
| Compose multiple nodes | TestTag trùng, text trùng | Stable identity, scope node |
| Test timeout khi lưu | Async không có idling/fixture | Fake repository barrier/registered resource |
| Flake sau test khác | Shared auth/DB/permission state | Reset test account/fixture |
| Screenshot diffs trên CI | OS font/theme/image variance | Stable device config và baseline |
| UI Automator không thấy dialog | Permission đã grant/OS khác | Configure permission state và assertions |
| Worker không chạy | OS scheduling delay | UI test PENDING, unit test retry logic |

### 30.2. Không sửa flake bằng tăng sleep vô hạn

Thay vì “ngủ 10 giây”, test nên chờ **một điều kiện quan sát được**, ví dụ `waitUntil` thấy error banner, Espresso idling counter về 0, hoặc fake repository `complete()` được gọi. Nếu test cần OS thực dispatch job, ghi nhận điều kiện và giới hạn thay vì giả đó là deterministic.

## 31. Test fixtures, dependency injection và dữ liệu độc lập

Một UI test nên có fixture dễ mô tả:

~~~text
User:
  accountId = A
  tenant = X
  authenticated = true

Reports:
  R-104: draft LOCAL_SAVED
  R-105: server CONFIRMED
  R-106: ERROR_RETRYABLE

Operations:
  P-104 linked to R-104, no server ACK

Repository behavior:
  loadReports = returns above list
  saveDraft = pending until test releases barrier
  sync = returns REMOTE_UNKNOWN on first call
~~~

Khi test account B/Y:

~~~text
User:
  accountId = B
  tenant = Y
Reports:
  none of A/X's reports visible
Pending old A callbacks:
  can be emitted by fake to test owner fence
~~~

### 31.1. Bắt đầu mỗi test trong trạng thái sạch

- Không dùng singleton static còn sót trạng thái từ test trước.
- Fake repository/reset DB theo test, không xoá toàn bộ dữ liệu của thiết bị ngoài app.
- Dùng stable IDs thay vì UUID.randomUUID() khi test item identity.
- Không chạy với production API/credentials, không log dữ liệu nhạy cảm.
- Đăng ký/unregister idling resource theo lifecycle test.
- Nếu dùng dependency injection như Hilt, cấu hình test bindings được ưu tiên trong test build và reset đúng scope.
- Không để test gọi một endpoint thật mà có thể gửi thông báo/email/tạo giao dịch trên môi trường sản xuất.

### 31.2. Test kép cho success và failure

Một component test giả `saveDraft` thành công và UI hiển thị “Đã lưu” là cần nhưng chưa đủ. Tối thiểu thêm các test khi repo trả DiskFull, ValidationError hoặc SessionExpired và khi callback tới sau account switch. Hợp đồng UI phải cho user biết trạng thái thực, không chỉ tô màu xanh khi có bất kỳ callback.

## 32. Điểm dừng của UI test và phạm vi backend/OS thật

Một bài test UI có thể assert nút Retry gọi callback đúng một lần và banner biến mất sau khi fake repo trả success. Nó không thể tự chứng minh:

- SQLite transaction rollback khi disk full;
- Backend idempotency dưới hai requests đồng thời;
- File content URI vẫn truy cập sau process death;
- User force-stop khiến WorkManager tự chạy vào thời điểm nào;
- Android OS permission prompt xuất hiện y hệt trên mọi OEM;
- Google Play/App Store server đã xác minh mua hàng;
- Accessibility đã đạt cho mọi công nghệ hỗ trợ.

Những điều này cần integration, device/system hoặc security tests riêng. **Thiết kế assertion theo tầng** giúp UI tests nhanh, còn độ tin cậy sản phẩm được bảo đảm bằng nhiều lớp bằng chứng.

### 32.1. Khi nào UI Automator đáng chi phí?

UI Automator phù hợp khi **đi qua ranh giới ứng dụng** là một yêu cầu thực: cấp/thu hồi permission, nhận notification, chọn file qua OS picker, bật/tắt connectivity trong test device, mở Settings/Browser, hoặc macrobenchmark. Không chọn nó cho mọi test EditText/TextField vì nó có thể chậm hơn và nhạy với system environment.

### 32.2. Chuyển từ Views sang Compose không buộc viết lại tất cả domain tests

Unit tests của validation/repository/state không phụ thuộc công nghệ UI. Khi migration, có thể giữ test contracts theo hành vi và thay adapter selectors Espresso → Compose; chỉ các test gắn sâu vào XML layout mới cần refactor. Với app Kotlin Multiplatform/Flutter/React Native, phần business tests có thể chia sẻ theo kiến trúc, còn UI automation cần framework thích hợp cho rendering layer thực tế.

## 33. Ma trận 100 ca kiểm thử Android UI cho Views và Compose

Các mã **AUI001–AUI100** là trường hợp cần **triển khai và chạy bằng công cụ đúng** theo kiến trúc app, không phải kết quả test đã được thực thi. Khi chạy, lưu case ID, môi trường, fixture version, expected outcome và observed outcome. Tách tests unit/integration nếu một yêu cầu không thể chứng minh ở tầng UI.

### 33.1. Views và Espresso — AUI001 đến AUI025

| Mã | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **AUI001** | Mở màn hình XML report editor | EditText và nút Save hiển thị |
| **AUI002** | Nhập mô tả hợp lệ bằng replaceText | Text field phản ánh input |
| **AUI003** | Nhập mô tả từng ký tự bằng typeText | Listener/formatting đúng contract |
| **AUI004** | Mô tả rỗng rồi Save | Hiển thị lỗi gần input |
| **AUI005** | Mô tả vượt quota | Lỗi quá dài, không báo saved |
| **AUI006** | Mô tả đúng ngưỡng | Không có lỗi validation khi policy cho phép |
| **AUI007** | Lưu thành công fixture | Status LOCAL_SAVED sau callback |
| **AUI008** | Repo lỗi disk full | Error/Retry, giữ input |
| **AUI009** | Save button disable khi saving | Không double-submit |
| **AUI010** | Sau local save nhưng chưa server ACK | Không hiện SERVER_CONFIRMED |
| **AUI011** | Espresso với View ID duy nhất | Chọn đúng nút Save |
| **AUI012** | Hai View cùng text “Lưu” | Scoped matcher không mơ hồ |
| **AUI013** | View trong nested container | isDescendantOfA khớp đúng |
| **AUI014** | Bàn phím che nút Save | Close IME/scroll hợp lệ, Save vẫn được |
| **AUI015** | IME Done action | Form xử lý đúng nếu được thiết kế |
| **AUI016** | RecyclerView R-104 ngoài viewport | RecyclerViewActions scroll tới đúng item |
| **AUI017** | RecyclerView sort thay đổi | Test chọn theo report ID, không index |
| **AUI018** | RecyclerView empty sau load thành công | Empty-state hợp lý |
| **AUI019** | RecyclerView đang loading | Không nhầm với empty |
| **AUI020** | RecyclerView tải lỗi | Error + Retry |
| **AUI021** | RecyclerView pagination thêm page | Không duplicate IDs |
| **AUI022** | Espresso Intents mở document picker | Action kiểm tra theo adapter thật |
| **AUI023** | Stub picker cancel | Không báo import thành công |
| **AUI024** | Stub picker trả invalid URI | Error rõ, không crash |
| **AUI025** | Espresso IdlingResource đã đăng ký | Test chờ work liên quan UI kết thúc |

### 33.2. Compose Semantics và actions — AUI026 đến AUI055

| Mã | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **AUI026** | createComposeRule setContent đơn giản | Node text R-104 hiển thị |
| **AUI027** | Compose ReportEditor nhận Ready state | Fields và buttons đúng |
| **AUI028** | onNodeWithTag report_description | Tìm đúng editable node |
| **AUI029** | performTextInput mô tả | State callback cập nhật |
| **AUI030** | performTextReplacement trong case update | Giá trị cũ được thay đúng |
| **AUI031** | Save click | onSave nhận một action hợp lệ |
| **AUI032** | Callback Save được fixture confirm | UI chuyển LOCAL_SAVED |
| **AUI033** | Callback Save chưa hoàn tất | Không báo saved sớm |
| **AUI034** | Save lỗi local storage | Banner lỗi và input còn |
| **AUI035** | Compose TextField isError true | Error semantics/visual state đúng |
| **AUI036** | Error text node gần field | Lỗi đọc được |
| **AUI037** | Save disabled trong Loading | Click không phát action mới |
| **AUI038** | Compose button chỉ có icon | ContentDescription/role hợp lệ |
| **AUI039** | Text matching thay đổi ngôn ngữ | Test chức năng dùng tag/semantics ổn định |
| **AUI040** | Duplicate testTag trên hai controls | Test phát hiện node không duy nhất |
| **AUI041** | Merged semantics của Button chứa Text | Matcher tìm node theo merged tree |
| **AUI042** | Unmerged tree cho custom field | Child semantics đọc đúng khi cần |
| **AUI043** | Compose semantics tree print khi lỗi | Có dữ liệu debug được redact |
| **AUI044** | LazyColumn R-104 ngoài viewport | performScrollToNode đến đúng row |
| **AUI045** | LazyColumn empty | Empty state, không phantom row |
| **AUI046** | LazyColumn loading | Progress indicator đúng |
| **AUI047** | LazyColumn error | Retry action hiện |
| **AUI048** | Pagination với stable keys | Không duplicate row/identity |
| **AUI049** | onAllNodesWithTag chỉ visible nodes | Không dùng làm số total dataset |
| **AUI050** | Compose mainClock autoAdvance mặc định | UI settle trước assertion |
| **AUI051** | mainClock autoAdvance false | Animation điều khiển thủ công |
| **AUI052** | advanceTimeByFrame theo animation | Intermediate state đúng khi được định nghĩa |
| **AUI053** | waitForIdle không có external work | Đủ cho Compose-local work |
| **AUI054** | External repository work chưa xong | waitUntil/idling/fixture barrier đúng |
| **AUI055** | Async completion chậm nhưng không timeout | Test không phụ thuộc Thread.sleep |

### 33.3. Hybrid và giao diện hệ thống — AUI056 đến AUI075

| Mã | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **AUI056** | ComposeView trong Activity XML | Compose rule tìm nút, Espresso tìm toolbar |
| **AUI057** | AndroidView bên trong Compose | Espresso có thể tương tác View thật |
| **AUI058** | Compose click đổi TextView legacy | Shared state/interop cập nhật |
| **AUI059** | Legacy View click đổi Compose text | UI cập nhật và settle đúng |
| **AUI060** | Hai Compose hosts có text trùng | Matcher scope root/container nếu API hỗ trợ |
| **AUI061** | Experimental hybrid API không có trong dependency | Test dùng phương pháp ổn định thay thế |
| **AUI062** | Compose testTag expose cho UI Automator | Semantics config đúng khi cần |
| **AUI063** | UI Automator 2.4 startApp | App đúng package xuất hiện |
| **AUI064** | UI Automator tìm node bằng predicate | Tìm đúng action không dựa pixel |
| **AUI065** | OS camera permission first request | Dialog thật xuất hiện khi yêu cầu |
| **AUI066** | User grants camera permission | App tiếp tục đúng capability |
| **AUI067** | User denies camera permission | Fallback hợp lệ, không prompt loop |
| **AUI068** | Android coarse location only | UI không giả precise GPS |
| **AUI069** | User trở lại từ Settings | Capability được recheck |
| **AUI070** | Photo Picker user cancel | Không có file giả |
| **AUI071** | File picker chọn ảnh thực từ test fixture | Staged attachment được xác nhận |
| **AUI072** | Notification shade chứa thông báo FieldReports | Nội dung/route đúng trong test environment |
| **AUI073** | Open browser/external map intent | App xử lý missing handler an toàn |
| **AUI074** | System dialog wording khác locale/OEM | Selector theo resource/semantics có fallback |
| **AUI075** | UI Automator test reset permission state | Test sau không bị ảnh hưởng |

### 33.4. Offline, identity, accessibility, CI — AUI076 đến AUI100

| Mã | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| **AUI076** | User offline mở R-104 | Local draft hiển thị đúng |
| **AUI077** | User nhấn Sync khi offline | QUEUED/ERROR, không SYNCED |
| **AUI078** | Server response timeout sau commit | REMOTE_UNKNOWN/reconcile UI |
| **AUI079** | Backend 401 cho A | UI cần đăng nhập đúng A |
| **AUI080** | Backend 403 do report revoked | Access-denied, không lộ dữ liệu |
| **AUI081** | User double taps Sync | Không tạo hai logical operations |
| **AUI082** | Foreground+worker đồng thời | UI không duplicate progress/success |
| **AUI083** | A logout, B login | Không còn report R-104 của A |
| **AUI084** | Callback cũ A tới sau B login | Không hiện dữ liệu A trên UI B |
| **AUI085** | Deep link R-104 khi B login | Need-auth/unauthorized, không render A |
| **AUI086** | Reopen report sau Activity recreation | Đúng report và trạng thái theo policy |
| **AUI087** | Sau process death với local committed draft | UI nạp từ repository, không memory-only |
| **AUI088** | BG worker chưa được OS chạy | UI vẫn pending, không success giả |
| **AUI089** | Dark mode | Text/status còn tương phản và đọc được |
| **AUI090** | Font scale lớn | Save/Retry không bị che/cắt |
| **AUI091** | Landscape/tablet | Form usable, scroll/focus đúng |
| **AUI092** | Foldable/resizable window | Không lệ thuộc pixel cố định |
| **AUI093** | RTL/locale khác | Layout và action đúng |
| **AUI094** | TalkBack trên screen report | Nhãn/role/focus order hợp lý |
| **AUI095** | Error field được announce | User trợ năng nhận biết và sửa được |
| **AUI096** | Automated accessibility checks | Không có lỗi critical trong phạm vi hỗ trợ |
| **AUI097** | Screenshot golden stable config | Visual diff có thể review, không lộ PII |
| **AUI098** | Instrumented test lặp nhiều lần | Không flaky vì shared auth/DB state |
| **AUI099** | CI emulator API/device matrix | Test báo đúng môi trường và failure evidence |
| **AUI100** | Một UI test pass nhưng backend effect sai | Release gate vẫn fail qua integration/business test |

### 33.5. Định nghĩa PASS/FAIL/INCONCLUSIVE

**PASS:** Tương tác và trạng thái UI đúng contract, selector độc lập việc đổi layout không liên quan, dữ liệu người khác không lộ, kết quả đọc/ghi sau action nhất quán trong phạm vi test và không có false SYNCED.

**FAIL:** UI cho thấy success trái nguồn thực, bug validation/error visibility, tự sử dụng report A khi B login, nút bị che ở font lớn, test chọn sai item hoặc accessibility control không thể dùng.

**INCONCLUSIVE:** Test system dialog không xuất hiện vì permission đã grant từ trước, OS không phát background job trong thời gian đo, hoặc test harness chưa khởi tạo đúng fixture. Cần ghi **vì sao điều kiện không đạt**, không coi là PASS.

## 34. Ba hành trình mẫu có oracle rõ

### 34.1. Journey A — Views: điền form và lưu offline

~~~text
Given:
  Android Views ReportActivity
  A/X, R-104 chưa lưu, mô tả trống
  Repository test fixture có save thành công

Steps:
  1. Espresso tìm report_description bằng R.id.
  2. Nhập mô tả hợp lệ.
  3. Bấm save_draft_button.
  4. Chờ callback repository qua IdlingResource.
  5. Check sync_status hiển thị "Đã lưu trên thiết bị".
  6. Check không có "Đã đồng bộ máy chủ".

PASS:
  UI cho biết LOCAL_SAVED đúng, không fake SERVER_CONFIRMED.
Extra integration oracle:
  Durable database có R-104 đúng account A.
~~~

### 34.2. Journey B — Compose: lỗi validation, retry và state loading

~~~text
Given:
  createComposeRule ReportEditor
  Fake repository controlled by test barrier

Steps:
  1. Nhập mô tả chỉ có spaces.
  2. Bấm Lưu; expect description_error.
  3. Thay bằng mô tả hợp lệ.
  4. Bấm Lưu; repo vẫn pending.
  5. Expect Saving state, không LOCAL_SAVED.
  6. Test releases fake commit success.
  7. Expect LOCAL_SAVED, nút enabled lại.
  8. Trigger Sync, fake returns REMOTE_UNKNOWN.
  9. Expect "Đang đối soát", không SYNCED.

PASS:
  Actions đúng, errors chính xác, không success trước source event.
~~~

### 34.3. Journey C — hybrid/system UI và chuyển tài khoản

~~~text
Given:
  A/X đã lưu R-104, đang mở màn hybrid Views+Compose
  Camera permission chưa cấp
  Callback fetch R-104 đang bị giữ bằng fake barrier

Steps:
  1. Espresso thấy toolbar legacy.
  2. Compose rule bấm nút Chụp ảnh.
  3. UI Automator xử lý permission dialog trên device.
  4. A logout rồi B/Y login.
  5. Test releases old callback belonging to A.
  6. Espresso/Compose assert không có report A trong UI B.
  7. Check B không truy cập R-104 qua deep link.

PASS:
  Permission flow đúng với OS; không rò account A trên cả
  View hierarchy lẫn Compose semantics/accessibility tree.
~~~

**Phân loại:** Journey A/B có thể chạy hermetic với fake dependencies và một ít instrumentation. Journey C là system/E2E test tốn chi phí hơn; dùng test device/fixtures cô lập, không chạy toàn bộ trong mỗi unit-test PR.

## 35. Tổ chức suite và CI: đúng phạm vi, đúng chi phí

| Suite | Công cụ | Khi chạy | Mục tiêu |
| --- | --- | --- | --- |
| Domain | Kotlin/JUnit local | Mỗi PR | Validation/reducer/owner/idempotency |
| Views component UI | Espresso | Mỗi PR hoặc nightly | Form, lists, dialog, error/success |
| Compose component UI | Compose UI Test | Mỗi PR hoặc nightly | Semantics, callbacks, loading, error |
| Hybrid interop | Espresso + ComposeRule | Nightly/pre-release | Migration regressions |
| System permission/cross-app | UI Automator | Nightly/device farm | Android OS flows |
| Accessibility | Automated + manual TalkBack | Nightly/pre-release | Nhãn, focus, touch targets, font scale |
| Screenshot/visual | Stable emulator golden | CI target matrix | Layout/theme/locale regressions |
| Full E2E | Staging backend + device | Pre-release | Real lifecycle/network/authorization |
| Performance | Macrobenchmark/UI Automator khi phù hợp | Separate perf runs | Startup/jank, không lẫn functional UI tests |

### 35.1. Thiết bị thử nghiệm tối thiểu

Chọn các thiết bị API levels tương ứng minSdk/targetSdk của sản phẩm và một số màn hình đại diện. **Không tự bịa rằng phải test đúng một tập Android versions cố định** cho mọi app. Ghi API level, emulator image, ABI, OEM/device model, font scale, locale, animation settings và timezones để tái hiện.

### 35.2. Chạy song song và dữ liệu cô lập

Nếu suite chạy hai emulators song song cùng backend staging, dùng riêng account/report ID hoặc namespace theo test run để không xóa dữ liệu của nhau. Clear app data có thể thay permission/dialog state, nên test order và reset phải được định nghĩa. Không dùng sleep nhằm “đợi test khác xong”.

### 35.3. Diagnostics khi thất bại

Lưu artifacts phù hợp và đã redact:

- Test case ID, build/commit, device/OS version, locale;
- Screenshot an toàn với synthetic test data;
- View hierarchy/Compose semantics tree;
- Espresso matcher failure/Compose selector details;
- IdlingResource state/timeout reason;
- Trạng thái fake repository hoặc staging operation ID;
- Crash stack traces đã lọc secrets;
- Expected vs actual UI state.

Không in access tokens, report ảnh khách hàng, vị trí GPS chính xác hay signed URLs trong crash logs và attachments CI.

### 35.4. Thước đo chất lượng test

- **Stability:** Pass rate của test không đổi code, flaky rate.
- **Coverage theo requirement:** Bao nhiêu trạng thái/error/critical journey được chứng minh.
- **Runtime budget:** PR checks không bị chiếm bởi E2E dài không cần thiết.
- **Failure diagnosis time:** Khi đỏ, có xác định được fixture/selector/OS state không?
- **Accessibility defects:** Có lỗi nhãn, focus, contrast, font-scale không?
- **False positives:** Test pass nhưng server/business state sai có được tầng khác phát hiện không?
- **Maintenance:** Có quá nhiều snapshots/matchers phụ thuộc layout internals hay không?

## 36. Bài tập thực hành: thiết kế UI test suite cho FieldReports

### 36.1. Đề bài

FieldReports hiện có hai cách dựng giao diện:

**Bản Views:** Android Activity với XML, EditText `R.id.report_description`, nút `R.id.save_draft_button`, RecyclerView `R.id.reports_recycler`, TextView `R.id.sync_status` và TextInputLayout cho lỗi.

**Bản Compose:** `ReportEditor` chứa TextField tag `report_description`, Button `save_draft_button`, Button `sync_button`, Text tag `sync_status`, error tag `description_error`, và LazyColumn tag `reports_list`.

**Bản hybrid:** XML toolbar + ComposeView cho phần editor; đôi lúc app dùng Android system Photo Picker hoặc permission dialog.

Dữ liệu bài tập:

- An: account **A**, tenant **X**, report **R-104**, upload operation **P-104**.
- Bình: account **B**, tenant **Y**, không có quyền đọc R-104.
- Mô tả hợp lệ trong khoảng **10–500 Unicode scalar values** sau trim (quy tắc thực hành giả định).
- **LOCAL_SAVED** = lưu bền trên thiết bị, chưa chắc server đã nhận.
- **SERVER_CONFIRMED** = có canonical backend acknowledgement.
- Khi mạng offline: UI là **PENDING_SYNC/REMOTE_UNKNOWN** đúng tình huống, không SYNCED.
- Sau callback cũ A đến trong phiên B: UI B không có nội dung R-104.
- App phải có trải nghiệm hữu ích ở font scale lớn, dark theme và user denied camera.

Bản test cũ:

~~~text
launchApp()
sleep(5000)
tap(100, 800)
assertViewExists("Đã đồng bộ")
tap(300, 400)
sleep(10000)
assertNoCrash()
~~~

### 36.2. Nhiệm vụ

1. Nêu ít nhất **15 điểm yếu** của test cũ: pixel coordinates, sleep, lack of oracle, false SYNCED, no fixture, permissions, account, UI framework mismatch.
2. Chọn công cụ **Espresso/Compose UI Test/UI Automator** cho từng màn hình và giải thích.
3. Thiết lập Gradle test dependencies và AndroidJUnitRunner đúng phiên bản đã chọn.
4. Viết một Espresso test nhập mô tả, bấm Save, assert LOCAL_SAVED.
5. Viết test Espresso mô tả rỗng và TextInputLayout error.
6. Viết RecyclerViewActions test tìm R-104 ngoài viewport.
7. Thiết kế selector ổn định khi hai buttons cùng label “Lưu”.
8. Viết Compose ReportEditor nhận immutable UI state và callbacks.
9. Viết Compose test nhập mô tả bằng performTextInput và bấm Save.
10. Viết test validationError, Save disabled và Retry.
11. Dùng printToLog để tìm một node bị semantics merge; giải thích useUnmergedTree đúng lúc.
12. Thiết kế LazyColumn test scroll tới report ID thay vì index.
13. Dùng `mainClock`/`waitForIdle` để test một animation, phân biệt với external repository work.
14. Dùng CountingIdlingResource hoặc fake barrier để test async save không phụ thuộc sleep.
15. Thiết kế test hybrid: Espresso tìm Toolbar, ComposeRule tương tác nút Save.
16. Viết UI Automator 2.4 test mở app và phát hiện một phần tử system/app; thêm permission fixture.
17. Chỉ ra vì sao Espresso Intents ACTION_OPEN_DOCUMENT test không áp dụng cho mọi Photo Picker.
18. Tạo ba test cho granted, denied và unavailable camera; không ép quyền khi user từ chối.
19. Thiết kế offline UI tests cho LOCAL_SAVED, QUEUED, REMOTE_UNKNOWN, SERVER_CONFIRMED.
20. Dùng fake delayed response kiểm tra A logout/B login và callback A đến muộn.
21. Lập test matrix có font scale lớn, dark theme, landscape và TalkBack.
22. Chọn ít nhất **40 ca AUI001–AUI100** bao phủ Views, Compose, hybrid, system và accessibility.
23. Tách các kiểm tra UI có thể pass với fake khỏi các yêu cầu cần integration/backend/OS tests.
24. Thiết kế artifacts và release gates để phát hiện UI sai quyền hoặc báo success giả.

### 36.3. Mẫu bài nộp

~~~text
A. Contract
   widget identity, UI states and user actions
   source of truth for LOCAL_SAVED and SERVER_CONFIRMED

B. Test framework map
   XML/RecyclerView -> Espresso
   Composables -> ComposeTestRule
   system/cross-app -> UI Automator

C. Fixtures
   A/X, B/Y, R-104, P-104
   test repository behaviors, delayed callback, errors

D. Test code
   Kotlin Espresso with selectors and assertions
   Kotlin ComposeTestRule tests + semantics
   optional UIAutomator 2.4 system journey

E. Evidence
   AUIxx case, Android version, expected/actual UI
   fake/backend state, PASS/FAIL/INCONCLUSIVE

F. Release gates
   no false server ACK
   no cross-account data leak
   form/keyboard/accessibility usable
   no flaky sleep and pixel-only selectors
~~~

### 36.4. Gợi ý tự đối chiếu (chỉ xem sau khi làm)

<details>
<summary>Gợi ý đáp án và tiêu chí tự kiểm tra</summary>

**Lựa chọn:** Android Views/RecyclerView dùng Espresso; Compose dùng ComposeTestRule và Semantics; permission/system picker dùng UI Automator. Màn hybrid kết hợp Espresso với ComposeRule và sync có kiểm soát.

**Selector:** View ID hoặc testTag hợp lệ cho action; accessibility labels cho người dùng trợ năng; không click pixels hoặc chỉ dựa text dễ đổi ngôn ngữ khi không cần.

**Async:** IdlingResource, Compose waitUntil/mainClock hoặc fake repository barrier thay sleep. MainClock không tự khiến HTTP thật hoặc WorkManager được OS giao đúng giờ.

**Offline:** Khi user bấm Sync mà backend chưa xác nhận, chỉ thể hiện PENDING/REMOTE_UNKNOWN; SYNCED chỉ khi server canonical ACK. UI test xem state, integration test xem DB/backend.

**Identity:** Khi B login, callback cũ A không được render report A hoặc làm sai data scope; kiểm tra cả View hierarchy lẫn Compose semantics/thumbnail.

**Nghiệm thu:** Một test pass vì thấy button không đủ. Nên có assertion về nội dung, trạng thái, error/fallback và tác dụng đúng. Quá trình test trên device system UI cần ghi API level, locale, permission state và device build.

</details>

## 37. Release gates cho Android UI automation

Một bản build chỉ nên qua cổng phát hành khi:

1. **Critical journeys** Save, Retry, Sync, Report list và permission fallback được test theo UI technology thực.
2. **Validation errors** hiển thị đúng, không tạo false saved state.
3. **LOCAL_SAVED/SERVER_CONFIRMED** được phân biệt trong UI và backed by integration tests.
4. **Account isolation**: A logout/B login không lộ R-104, kể cả callbacks trễ.
5. **UI reliability**: Không flaky do sleeps, test fixture pollution hoặc selector duplicate.
6. **Semantics/accessibility**: Save/Retry/permission fallback được TalkBack hiểu và vận hành.
7. **Adaptive layout**: Không che các hành động quan trọng trên màn nhỏ, font lớn, dark mode.
8. **System boundary**: Permission/camera/Photo Picker test bằng đúng tool, không hardcode OS dialog text toàn bộ versions.
9. **Evidence**: Test report có case IDs, device/OS, fixtures, expected/actual, screenshot đã redact và nguyên nhân.
10. **Layered coverage**: UI pass không bỏ qua DB/business/security test khi chứng cứ vẫn chưa đủ.

Một PR có thể dùng tập smoke tests nhanh, trong khi các trường hợp system UI và device farm nặng chạy nightly/pre-release. Đừng ép mọi thay đổi UI nhỏ chờ toàn bộ E2E mới được phản hồi.

## 38. Checklist triển khai và duy trì

### 38.1. Lựa chọn bộ công cụ

- [ ] Xác định màn dùng Views/XML, Compose hoặc hybrid.
- [ ] Espresso cho Views; Compose UI Test cho composables.
- [ ] UI Automator cho dialog hệ thống và flows cross-app.
- [ ] Không cố dùng ViewMatcher tìm một Compose Button bên trong ComposeView.
- [ ] Không dùng UI Automator để thay mọi component UI test.
- [ ] Kiểm tra UI Automator 2.4 DSL/legacy API tương ứng dependency.
- [ ] Test runner/source set/dependencies theo phiên bản AGP/Kotlin/Compose.
- [ ] Fixtures không gọi mạng hoặc tài khoản production ngoài chủ đích.

### 38.2. Espresso

- [ ] View IDs ổn định cho các controls quan trọng.
- [ ] View matchers không mơ hồ khi nhiều labels trùng.
- [ ] Espresso click/text actions đúng component.
- [ ] IME được xử lý khi có thể che controls.
- [ ] RecyclerView tests scroll theo item identity.
- [ ] List empty/loading/error/pagination không bị trộn.
- [ ] Espresso Intents kiểm tra đúng action implementation sử dụng.
- [ ] External picker cancel/error được xử lý.
- [ ] IdlingResources đăng ký trước tác vụ liên quan và unregister ở teardown.
- [ ] Counter luôn decrement trong finally.
- [ ] Không dùng IdlingResource vĩnh viễn bận để đợi background scheduler.
- [ ] Assertions xem trạng thái nghiệp vụ, không chỉ “button displayed”.

### 38.3. Compose

- [ ] Composable nhận typed UI state và callbacks rõ.
- [ ] testTag dùng cho stable identity, không làm lộ PII.
- [ ] contentDescription/Role/state semantics đúng trợ năng.
- [ ] Kiểm tra merged/unmerged tree có chủ đích.
- [ ] Không bật useUnmergedTree để vá matcher sai vô điều kiện.
- [ ] Mỗi query target đúng một node hoặc có scope hợp lệ.
- [ ] LazyColumn tests scroll đến item ngoài viewport khi cần.
- [ ] Không dùng visible semantics node count làm tổng số item paged.
- [ ] Compose test rule chỉ setContent theo contract.
- [ ] mainClock.autoAdvance/advanceTimeByFrame được dùng đúng mục đích.
- [ ] `waitForIdle` không nhầm với external work completion.
- [ ] `waitUntil` chờ state thread-safe có thể quan sát.
- [ ] Async fake repository trả cả success và failure.
- [ ] UI loading disabled action không double-submit.
- [ ] UI validation error hiển thị và usable.

### 38.4. Hybrid/system/accessibility

- [ ] Espresso và Compose tests có Activity fixture chung hợp lệ.
- [ ] Không sử dụng experimental API nếu dependency chưa hỗ trợ.
- [ ] System permission tests reset user-granted/denied state.
- [ ] Không click pixel button trong Settings/permission dialog.
- [ ] Locale và OEM ảnh hưởng system UI đã được tính.
- [ ] Photo Picker/SAF xử lý URI lifetime, cancel và provider unavailable.
- [ ] Camera/location granted không bị hiểu nhầm mọi resource đều available.
- [ ] Font scale lớn/landscape/tablet/dark/RTL có test diện rộng.
- [ ] TalkBack focus/labels/announcements có device smoke tests.
- [ ] Automated accessibility checks chỉ dùng ở API/library hỗ trợ.
- [ ] Visual regression có baseline và environment ổn định.
- [ ] Screenshots không chứa account/token/ảnh khách hàng thật.

### 38.5. Data correctness và CI

- [ ] UI không hiển thị SYNCED khi chỉ enqueue work.
- [ ] UI không hiển thị SYNCED khi response backend chưa xác nhận.
- [ ] Retry giữ một logical operation ID trong business tests.
- [ ] Owner A/X callback không cập nhật màn B/Y.
- [ ] Deep link không bypass tenant report authorization.
- [ ] UI restored từ DB sau process death ở test phù hợp.
- [ ] Error/loading/empty states được test độc lập.
- [ ] Mỗi test reset session/repository/test accounts.
- [ ] Không dùng Thread.sleep để chờ một timeout không được kiểm soát.
- [ ] CI có device/API/locale matrix theo users và chi phí.
- [ ] Test report phân biệt PASS/FAIL/INCONCLUSIVE.
- [ ] Screenshot/semantics logs được redact trước lưu trữ.
- [ ] Flaky tests được điều tra nguyên nhân, không rerun vô hạn để che lỗi.
- [ ] Có những integration/backend tests bảo vệ dữ liệu mà UI test không thể chứng minh.
- [ ] Những case rủi ro cao AUI077, AUI083, AUI084, AUI085, AUI094 được ưu tiên.
- [ ] STEP 6 kiểm tra chất lượng chuyên môn sau bước viết bài, không nhầm với chạy test thực.

## 39. Tài liệu tham khảo

Các hướng dẫn chính thức của Android thay đổi theo phiên bản Compose, AndroidX Test, UI Automator và Android SDK. Nên đối chiếu API/release notes cùng version catalog của dự án trước khi chạy code ví dụ. Nội dung code và IDs của FieldReports trong bài là minh họa, chưa được build hoặc instrumented test trong quy trình tạo Markdown.

### 39.1. Android testing tổng quát và Espresso

1. [Android Developers — Test your app](https://developer.android.com/training/testing).
2. [Android Developers — Fundamentals of testing](https://developer.android.com/training/testing/fundamentals).
3. [Android Developers — Instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
4. [Android Developers — Big test stability](https://developer.android.com/training/testing/instrumented-tests/stability).
5. [Android Developers — Espresso](https://developer.android.com/training/testing/espresso).
6. [Android Developers — Espresso basics](https://developer.android.com/training/testing/espresso/basics).
7. [Android Developers — Espresso recipes](https://developer.android.com/training/testing/espresso/recipes).
8. [Android Developers — Espresso IdlingResource](https://developer.android.com/training/testing/espresso/idling-resource).
9. [Android Developers — Espresso Intents](https://developer.android.com/training/testing/espresso/intents).
10. [Android Developers — Espresso testing RecyclerView](https://developer.android.com/training/testing/espresso/lists).
11. [AndroidX Test — Espresso releases](https://developer.android.com/jetpack/androidx/releases/test-espresso).
12. [AndroidX Test — Rules](https://developer.android.com/jetpack/androidx/releases/test-rules).
13. [AndroidX Test — Runner](https://developer.android.com/jetpack/androidx/releases/test-runner).
14. [AndroidX Test — Core](https://developer.android.com/jetpack/androidx/releases/test-core).
15. [Android API — ActivityScenarioRule](https://developer.android.com/reference/androidx/test/ext/junit/rules/ActivityScenarioRule).
16. [Android API — ViewMatchers](https://developer.android.com/reference/androidx/test/espresso/matcher/ViewMatchers).
17. [Android API — ViewActions](https://developer.android.com/reference/androidx/test/espresso/action/ViewActions).
18. [Android API — CountingIdlingResource](https://developer.android.com/reference/androidx/test/espresso/idling/CountingIdlingResource).

### 39.2. Jetpack Compose UI testing

19. [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing).
20. [Android Developers — Testing cheatsheet](https://developer.android.com/develop/ui/compose/testing/cheatsheet).
21. [Android Developers — Synchronize Compose UI tests](https://developer.android.com/develop/ui/compose/testing/synchronization).
22. [Android Developers — Interoperability with Espresso](https://developer.android.com/develop/ui/compose/testing/interoperability).
23. [Android Developers — Compose semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics).
24. [Android Developers — Compose accessibility testing](https://developer.android.com/develop/ui/compose/accessibility/testing).
25. [Android Developers — Test lists in Compose](https://developer.android.com/develop/ui/compose/testing/lists).
26. [Android Developers — Compose testing APIs](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/package-summary).
27. [Android API — ComposeTestRule](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/junit4/ComposeTestRule).
28. [Android API — AndroidComposeTestRule](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/junit4/AndroidComposeTestRule).
29. [Android API — SemanticsNodeInteraction](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/SemanticsNodeInteraction).
30. [Android API — MainTestClock](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/MainTestClock).
31. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
32. [Android Developers — Lazy lists](https://developer.android.com/develop/ui/compose/lists).
33. [Android Developers — Compose BOM](https://developer.android.com/develop/ui/compose/bom).

### 39.3. UI Automator, integration, accessibility, CI

34. [Android Developers — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator).
35. [AndroidX Test — UI Automator releases](https://developer.android.com/jetpack/androidx/releases/test-uiautomator).
36. [Android Developers — AndroidX Test](https://developer.android.com/training/testing/espresso/setup).
37. [Android Developers — Test navigation](https://developer.android.com/guide/navigation/testing).
38. [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
39. [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
40. [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
41. [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result).
42. [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
43. [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
44. [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility).
45. [Android Developers — Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing).
46. [Android Developers — UI Automator for Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).
47. [Android Developers — Hilt testing](https://developer.android.com/training/dependency-injection/hilt-testing).
48. [Android Developers — Testing Room database](https://developer.android.com/training/data-storage/room/testing-db).
49. [Android Developers — Adaptive app quality guidelines](https://developer.android.com/docs/quality-guidelines/large-screen-app-quality).
50. [Android Developers — App architecture UI layer](https://developer.android.com/topic/architecture/ui-layer).
51. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
52. [OWASP MASTG — Mobile application security testing](https://mas.owasp.org/MASTG/).
53. [JUnit 4](https://junit.org/junit4/).
54. [Google Testing Blog](https://testing.googleblog.com/).

## 40. Mười hai bất biến và kết luận

**I01 — Correct framework:** Views dùng Espresso, composables dùng Compose Semantics, system flows dùng UI Automator; hybrid có thể phối hợp.

**I02 — Observable contract:** Test assertion bám vào kết quả người dùng nhìn thấy, không chỉ widget/callback tồn tại.

**I03 — Stable selectors:** View IDs/semantics/testTag có ý nghĩa hơn pixel coordinates hoặc item index không ổn định.

**I04 — Real state boundaries:** LOCAL_SAVED khác SERVER_CONFIRMED; UI không được báo Đồng bộ thành công khi backend chưa ACK.

**I05 — Honest synchronization:** Espresso IdlingResource và Compose mainClock/waitUntil không tự kiểm soát mọi network/OS background job.

**I06 — Accessibility:** Semantics đúng, labels/roles/focus/targets hỗ trợ người dùng TalkBack; testTag không thay accessible name.

**I07 — Controlled fixtures:** UI tests cô lập data và dependencies; không chạm tài khoản/dữ liệu khách hàng production.

**I08 — Safe external flows:** System dialogs/pickers có giới hạn OS/locale; tests dùng tool đúng và không giả permission luôn được grant.

**I09 — Account isolation:** Callback của A/X không được hiển thị report R-104 trong phiên B/Y; kiểm cả Views và Compose accessibility tree.

**I10 — Lifecycle resilience:** Activity recreation và process death là các trường hợp khác nhau; report/body phải được đọc lại từ durable source khi cần.

**I11 — Layered evidence:** Screenshot/UI pass không chứng minh backend AuthZ, DB atomicity hay một lần duy nhất business effect; integration tests bổ sung.

**I12 — Reproducibility:** CI lưu fixture, device/OS, expected/actual, semantics/screenshot đã redact; xử lý flaky test bằng điều kiện chờ quan sát được, không tăng sleep vô hạn.

**Kết luận:** Kiểm thử Android UI hiệu quả bắt đầu từ việc biết **giao diện được xây bằng Views, Compose hay cả hai**. Espresso mang lại matcher/action/assertion rõ ràng cho Views; Compose UI Test kiểm tra Semantics và trạng thái declarative; UI Automator vượt ranh giới app để tương tác với system UI. Khi phối hợp với fake repository, idling đúng, accessibility semantics và các assertions trung thực về local/server state, bộ test không chỉ chạy qua một hành trình mà còn phát hiện sai dữ liệu, mất khả năng thao tác và rò rỉ giữa tài khoản. Một báo cáo FieldReports R-104 chỉ được xem là hiển thị đúng khi các nút, thông báo, trạng thái và owner phù hợp với sự thật ở tầng dữ liệu, không phải khi mọi screenshot đều có màu xanh.
