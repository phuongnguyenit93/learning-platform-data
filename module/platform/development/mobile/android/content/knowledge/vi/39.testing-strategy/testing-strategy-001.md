# Chọn ranh giới unit, tích hợp và luồng đầu cuối

Một ứng dụng sổ tay Android có thể gặp các lỗi rất khác nhau: nhập tiêu đề chỉ có khoảng trắng vẫn được lưu, `ViewModel` hiển thị sai trạng thái sau khi lưu, `Room` trả ghi chú của tài khoản khác, `WorkManager` gửi một ghi chú hai lần khi mất mạng, hay người dùng bấm thông báo nhưng điều hướng tới sai ghi chú. **Không cần và không nên kiểm thử tất cả các lỗi ấy bằng một bài test mở cả ứng dụng.**

Chiến lược kiểm thử tốt bắt đầu bằng một câu hỏi: **“Lỗi có thể xuất hiện ở ranh giới nào, và bằng chứng nhỏ nhất nhưng đáng tin cậy để phát hiện lỗi đó là gì?”** Từ đó chọn kiểm thử đơn vị (**unit**), kiểm thử tích hợp (**integration**), kiểm thử giao diện/thành phần (**UI/component**) hoặc kiểm thử luồng đầu cuối (**end-to-end, E2E**).

Bài thuộc chương **Chiến lược kiểm thử** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình qua ViewModel và luồng dữ liệu; dùng Room cho lưu trữ cục bộ, WorkManager cho đồng bộ/tác vụ nền, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play. Trọng tâm là **chọn ranh giới kiểm thử**, không phải liệt kê công cụ hoặc chạy mọi loại test cho mọi class.

> **Thông điệp chính:** Kiểm thử nhỏ khi lỗi thuộc logic nhỏ; kiểm thử tích hợp khi hợp đồng giữa các phần là rủi ro; kiểm thử E2E khi chính hành trình người dùng hoặc hành vi nền tảng Android là thứ cần chứng minh. **Một test nhanh không chứng minh toàn hệ thống chạy đúng; một test E2E chạy qua nhiều màn hình không thay thế bộ test logic biên đầy đủ.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mức cô lập**, **môi trường chạy**, **đối tượng kiểm thử** và **mục đích** của test.
2. Giải thích khi nào chọn unit, integration, UI component, user-flow hoặc E2E.
3. Nêu rõ một test chứng minh được điều gì và **không chứng minh được điều gì**.
4. Chọn test chạy trong `src/test` hay `src/androidTest` theo phụ thuộc Android framework/thiết bị.
5. Nhận diện logic trong domain, ViewModel, repository, DAO Room, network, Compose, Navigation, WorkManager và permission.
6. Viết ví dụ unit test Kotlin với JUnit, fake, injected clock và test dispatcher.
7. Test `Flow`/`StateFlow` mà không dùng `Thread.sleep()` để chờ tùy tiện.
8. Kiểm thử Room DAO bằng database thật trong môi trường test, không nhầm mock DAO với SQL thật.
9. Kiểm thử repository/offline-first với Room, HTTP fake và conflict/retry theo hợp đồng.
10. Chọn đúng kiểu test cho `WorkManager`: hàm nghiệp vụ, Worker implementation, scheduling hoặc constraints.
11. Dùng Compose testing API để xác nhận UI state, semantics và callback.
12. Phân biệt một screen component test với navigation/user-flow test và E2E xuyên hệ thống.
13. Tạo fixture độc lập, dọn tài nguyên và tránh sử dụng dữ liệu tài khoản thật.
14. Tách clock, UUID generator, dispatcher, network, repository để test có thể lặp lại.
15. Mô hình hóa test cho logout, chuyển account, offline, process death, migration và callback đến muộn.
16. Chọn các test quan trọng cho CI nhanh, device matrix và release candidate.
17. Đánh giá coverage, flaky tests, thời gian chạy và **độ tin cậy bằng chứng**.
18. Viết ma trận test, tự xác định mức thấp nhất đáng tin cho từng hành vi và giải thích khi nào cần test ở nhiều mức.
19. Biết vị trí của accessibility, performance, security, compatibility và exploratory testing trong chiến lược tổng thể.
20. Nộp báo cáo PASS/FAIL/NOT RUN dựa trên test thật, không suy từ mã ví dụ.

## 2. Tình huống xuyên suốt: sổ tay offline-first

Ứng dụng giả định có các luồng:

- Đăng nhập tài khoản A, tạo ghi chú mới, nhập tiêu đề/nội dung và bấm **Lưu**.
- `ViewModel` kiểm tra dữ liệu và gọi repository.
- Repository ghi vào `Room` trước khi thông báo “Đã lưu trên thiết bị”.
- Ghi chú đã lưu xuất hiện trong danh sách qua `Flow`; `pendingSync=true` nếu chưa được server xác nhận.
- `WorkManager` đồng bộ khi mạng có sẵn, có retry/backoff và không được nhân đôi dữ liệu.
- Người dùng tìm ghi chú, mở màn hình chi tiết hoặc từ thông báo.
- Người dùng A đăng xuất; B đăng nhập và **không được nhìn thấy hoặc sửa ghi chú của A**.
- Ứng dụng vẫn đọc, sửa và lưu ghi chú cục bộ khi Internet bị ngắt.
- Ghi chú đã commit phải còn sau khi đóng/mở lại ứng dụng, đúng migration và session policy.

Dữ liệu giả định dùng xuyên bài:

| Dữ kiện | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Account A | `user-a` | Người dùng ban đầu. |
| Account B | `user-b` | Người dùng khác trên cùng thiết bị. |
| Note A1 | `note-a-001` | `Kế hoạch tuần`, owner A. |
| Note A2 | `note-a-002` | `Lịch công tác`, owner A. |
| Note B1 | `note-b-001` | `Sổ tay riêng B`, owner B. |
| Giờ cố định | `2026-01-15T10:00:00Z` | Clock fake, không cần chờ thời gian thật. |
| Server giả | Trả 200, 401, 409, 503 hoặc timeout theo ca | Để test retry/auth/conflict. |
| DB test | Database tách biệt, không chứa dữ liệu người dùng | Đảm bảo isolation. |
| Internet | Bật/tắt theo từng ca | Không ngầm kế thừa giữa các ca. |

Các ID và thời điểm trên là **fixture**, không phải thông tin đã lấy từ server/thiết bị thật. Mỗi kịch bản mặc định **độc lập**; test B không tự thừa hưởng việc test A đã logout/xóa note.

## 3. Bốn trục phân loại kiểm thử

Người mới thường nói “unit test = test trên máy, integration test = emulator, E2E = UI”. Đây là cách phân loại **không đầy đủ**.

### 3.1. Trục phạm vi — bao nhiêu thành phần thật tham gia?

| Phạm vi | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Unit** | Một quyết định/hàm/class có cho ra kết quả đúng không? | `validateDraft("   ", "...")` từ chối tiêu đề trống. |
| **Component/screen** | Một thành phần hoặc màn hình có thực hiện hợp đồng riêng không? | Compose editor hiện lỗi khi `uiState` invalid. |
| **Integration** | Hai hoặc nhiều thành phần thật tương tác đúng không? | Repository ghi Room, DAO `Flow` emit note đúng account. |
| **User flow** | Một hành trình qua nhiều màn hình có đúng không? | Từ danh sách → editor → lưu → Back → thấy note. |
| **E2E** | Hệ thống/app vận hành như người dùng thực trong môi trường mục tiêu không? | Mất mạng → lưu Room → đóng/mở app → có mạng → WorkManager đồng bộ, không mất note. |

Các ranh giới này **không có định nghĩa tuyệt đối** cho mọi đội. Một team có thể gọi “screen test” là component test, team khác gọi là UI integration test. Điều quan trọng là **ghi rõ những dependency nào là thật và dependency nào là fake**.

### 3.2. Trục môi trường chạy

- `app/src/test/...`: kiểm thử trên JVM của máy phát triển/CI. Phù hợp logic thuần và những thành phần không cần Android runtime thật; có thể dùng tooling JVM như Robolectric khi phù hợp.
- `app/src/androidTest/...`: kiểm thử instrumented trên thiết bị Android thật hoặc emulator. Phù hợp Compose/Espresso UI, Room Android integration, lifecycle, permission, Intents, Navigation hoặc hành vi nền tảng.
- Thiết bị/vùng kiểm thử bên ngoài, staging server, Play internal testing: phục vụ E2E/compatibility/release validation có điều kiện môi trường riêng.

**Integration test có thể chạy JVM** (repository + fake HTTP + fake persistence) hoặc trên thiết bị (repository + Room thực). **Unit test cũng có thể chạy instrumented** nếu unit cần Android framework. Không dùng đường dẫn thư mục làm bằng chứng duy nhất cho cấp test.

### 3.3. Trục đối tượng/mục tiêu

Một test có thể là **functional**, **security**, **accessibility**, **performance**, **compatibility** hoặc **regression**. Đây không phải “cấp” unit/integration/E2E.

Ví dụ: rò dữ liệu chéo account là **mục tiêu bảo mật**; có thể có unit test policy, integration test Room query, E2E test chuyển tài khoản — mỗi test chứng minh một tầng.

### 3.4. Trục mức độ giả lập

- **Real implementation:** code thật (ví dụ Room SQL, production mapping, Navigation).
- **Fake:** implementation có kiểm soát thay một nguồn bên ngoài (ví dụ in-memory fake repository).
- **Mock/spy:** xác minh các tương tác được gọi theo hợp đồng.
- **Stub:** trả giá trị cố định cho một call.
- **Test server:** HTTP server cục bộ phát response thật nhưng không phải backend production.

**Càng nhiều fake thì càng dễ cô lập nguyên nhân, nhưng ít bằng chứng về kết nối thật.** Một UI test mock repository cho note thành công không chứng minh Room đã commit; một test Room không chứng minh WorkManager nhận server ACK.

## 4. Sơ đồ chọn ranh giới theo lỗi cần bắt

```mermaid
flowchart TD
    Q["Hành vi có thể sai ở đâu?"] --> A{"Chỉ là quy tắc thuần Kotlin?"}
    A -- Có --> U["Unit: JVM, input/output, fake clock"]
    A -- Không --> B{"Sai tại hợp đồng giữa nhiều lớp?"}
    B -- Có --> I["Integration: real repo/Room/HTTP fake"]
    B -- Không --> C{"Sai tại UI semantics/tương tác?"}
    C -- Có --> S["Screen/component UI test"]
    C -- Không --> D{"Phải chứng minh một hành trình/thành phần Android thực?"}
    D -- Có --> E["User flow/E2E instrumented + môi trường"]
    D -- Không --> F["Xác định lại yêu cầu và nguồn rủi ro"]
    U --> R["Xem có cần thêm 1 test tích hợp/E2E theo rủi ro không"]
    I --> R
    S --> R
    E --> R
```

Sơ đồ không hàm ý mỗi chức năng chỉ có **một** test. “Lưu ghi chú” có thể cần unit test validation, integration test Room commit, Compose UI test bấm Lưu và E2E offline. **Những bằng chứng này bổ sung nhau**, không nhân bản 100 trường hợp giống nhau ở cả bốn tầng.

## 5. Định nghĩa “ranh giới” bằng hợp đồng

Một test có giá trị khi nói rõ:

1. **Đối tượng được kiểm thử (SUT):** class, hàm, repository, screen hay cả app?
2. **Đầu vào:** người dùng nhập gì, trạng thái account/mạng/DB ban đầu là gì?
3. **Dependency thật:** Kotlin code, Room, Android runtime, HTTP parser, WorkManager?
4. **Dependency fake:** server, clock, ID, file system, permission gate?
5. **Đầu ra có thể quan sát:** return value, `StateFlow` emission, DB row, UI semantics, HTTP request, navigation destination?
6. **Khẳng định (assertion):** một điều kiện cụ thể, không chỉ “không crash”.
7. **Những điều test không khẳng định:** ví dụ “không kiểm tra server production” hoặc “không kiểm tra process death”.
8. **Chi phí:** runtime, flakiness, fixture, debug effort và độ phủ rủi ro.

### 5.1. Ví dụ cùng hành vi “Lưu ghi chú”

| Cấp | SUT | Thật | Fake | Assert |
| --- | --- | --- | --- | --- |
| Unit | `validateDraft` | Logic Kotlin | Không cần | Title blank → lỗi; title hợp lệ → pass. |
| Unit ViewModel | `EditorViewModel` | VM/StateFlow | Repository fake, test dispatcher | Save phát Saving rồi Saved hoặc Error. |
| Integration | Repository + Room DAO | Repository/SQL/Flow | HTTP không tham gia | DB có note đúng account, pendingSync=true. |
| UI component | `NoteEditorContent` | Compose layout/semantics | Callback capture | Nhấn Save gửi title/body đã nhập. |
| E2E | App + DB + navigation | UI, ViewModel, Room, Nav | Backend có thể fake | Tạo note rồi thấy trong danh sách sau reopen. |

Test “tôi bấm Save và không crash” **không** chứng minh note bền vững; cần đọc lại Room hoặc đóng/mở app trong một integration/E2E test.

## 6. Chọn mức thấp nhất **đủ tin cậy**, không chọn mức thấp nhất bằng mọi giá

Quy tắc thường hữu ích: **chạy test sát nguồn lỗi nhất**, nhưng nếu rủi ro thực đến từ integration thì unit giả dependency không đủ.

Ví dụ:

- `title.trim().isBlank()` sai → unit nhanh và đầy đủ các biên.
- DAO quên `WHERE accountId = :accountId` → phải test SQL/Room thật; mock DAO không phát hiện lỗi.
- UI không disable Save khi validation lỗi → Compose screen test.
- Nhấn notification mở nhầm note do `PendingIntent` identity → instrumented/E2E với Android framework.
- Server ACK nhưng Room chưa cập nhật → integration repository/network/Room + WorkManager.
- Process bị kill khiến bản nháp chưa commit mất → lifecycle/E2E với process scenario phù hợp.

**Không nên unit-test hoạt động của Android framework**, ví dụ test xem JUnit có gọi `String.trim()` đúng không. Kiểm thử code của bạn và ranh giới tích hợp mà bạn chịu trách nhiệm.

## 7. Một “tháp kiểm thử” thực dụng

```text
                /------------------\
               / E2E quan trọng      \     Ít hơn, chậm, thật
              /----------------------\
             / Navigation/user flows  \
            /--------------------------\
           / Compose screens/components \
          /------------------------------\
         / Repository + Room + HTTP fake   \
        /----------------------------------\
       / Domain, ViewModel, pure functions   \   Nhiều hơn, nhanh
      /--------------------------------------\
```

Đây là **heuristic chi phí/phản hồi**, không phải tỷ lệ phần trăm bắt buộc. Nếu team có nhiều vấn đề migration/permission, integration/instrumented cần tăng; nếu logic tính toán nhiều, unit cần rộng. Không đặt KPI “70% unit, 20% integration, 10% E2E” rồi mặc định đạt chất lượng.

### 7.1. Không lặp kiểm thử từng trường hợp ở mọi tầng

Với 20 kiểu title invalid:

- Unit kiểm tra nhiều class input/biên chi tiết.
- Compose UI chỉ cần các case đại diện cho UX validation.
- E2E chỉ cần một đường lưu hợp lệ, một đường lỗi quan trọng.

Nếu viết 20 E2E chỉ để kiểm tra `trim()`, suite chậm/flaky mà không tăng nhiều niềm tin vào Android integration.

### 7.2. Thêm test khi đổi ranh giới

Nếu đội thay fake repository bằng Room, logic validation không đổi nhưng có thêm nguy cơ schema/query. Vì vậy cần **integration test SQL**. Nếu thay Navigation library, kiểm tra route/back stack ở user-flow. Nếu nâng target SDK ảnh hưởng notification permission, thêm platform compatibility test.

## 8. Tổ chức thư mục và mã kiểm thử

Ví dụ mô tả cấu trúc trong **project Android thật** (bài học này chỉ ghi tệp Markdown được giao):

```text
app/
  src/
    main/
      java/com/example/notebook/
        domain/ValidateNote.kt
        data/NoteRepository.kt
        data/local/NoteDao.kt
        ui/editor/EditorViewModel.kt
        ui/editor/NoteEditorContent.kt
        work/SyncNotesWorker.kt
    test/
      java/com/example/notebook/
        domain/ValidateNoteTest.kt
        ui/editor/EditorViewModelTest.kt
        data/NoteSyncPolicyTest.kt
    androidTest/
      java/com/example/notebook/
        data/NoteDaoAndroidTest.kt
        ui/editor/NoteEditorContentTest.kt
        navigation/EditorFlowTest.kt
        release/OfflineSaveJourneyTest.kt
```

Tên file là **ví dụ cần tạo trong dự án khác khi thực hành**, không phải yêu cầu sửa bất kỳ file nào ngoài Markdown/YAML của bài đang được giao.

### 8.1. Phụ thuộc thử nghiệm tối thiểu

```kotlin
dependencies {
    // Ví dụ Kotlin DSL, dùng version catalog đang có trong app.
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)

    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.room.testing)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.work.testing)

    // Cần thiết với một số cách tạo UI test manifest.
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}
```

**Những alias `libs.*` chưa được bảo đảm tồn tại.** Khi làm project thật, khai báo dependency/version trong `libs.versions.toml` hoặc dùng tọa độ Maven thống nhất với Gradle/AGP/Kotlin/Compose/Room của project. Đừng copy nguyên snippet rồi coi là đủ cho một build bất kỳ.

### 8.2. Chỉ chạy đúng nhóm cần thiết khi sửa code

Ví dụ lệnh Gradle trong project thật (không thực thi ở STEP 4):

```bash
./gradlew :app:testDebugUnitTest
./gradlew :app:connectedDebugAndroidTest
```

Tên task phụ thuộc module, variant/flavors và plugin. `connectedDebugAndroidTest` yêu cầu thiết bị/emulator được kết nối và cấu hình. Không báo PASS cho task chưa chạy.

## 9. Unit test cho pure domain validation

Bắt đầu từ một quy tắc nhỏ và quan sát rõ. Ứng dụng không cho lưu ghi chú có **tiêu đề trống sau trim**; tiêu đề tối đa **120 ký tự**; body tối đa **10.000 ký tự**. Các ngưỡng là **policy giả định** của bài, không phải hạn chế Android.

### 9.1. Domain model

```kotlin
sealed interface DraftValidation {
    data object Valid : DraftValidation

    data class Invalid(
        val reason: DraftError
    ) : DraftValidation
}

enum class DraftError {
    BLANK_TITLE,
    TITLE_TOO_LONG,
    BODY_TOO_LONG
}

fun validateDraft(
    title: String,
    body: String
): DraftValidation =
    when {
        title.trim().isEmpty() ->
            DraftValidation.Invalid(
                DraftError.BLANK_TITLE
            )

        title.length > 120 ->
            DraftValidation.Invalid(
                DraftError.TITLE_TOO_LONG
            )

        body.length > 10_000 ->
            DraftValidation.Invalid(
                DraftError.BODY_TOO_LONG
            )

        else -> DraftValidation.Valid
    }
```

**Quy tắc xử lý Unicode:** `String.length` đo UTF-16 code units, không đếm grapheme cluster hay UTF-8 bytes. Nếu sản phẩm yêu cầu giới hạn ký tự người dùng nhìn thấy, phải định nghĩa policy khác và test các cụm emoji/combining marks; ví dụ này chỉ dùng ngưỡng Kotlin `length` rõ ràng.

### 9.2. JUnit tests

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ValidateNoteTest {

    @Test
    fun blankTitleIsRejected() {
        assertEquals(
            DraftValidation.Invalid(
                DraftError.BLANK_TITLE
            ),
            validateDraft("   ", "Nội dung hợp lệ")
        )
    }

    @Test
    fun titleAtBoundaryIsAccepted() {
        assertEquals(
            DraftValidation.Valid,
            validateDraft(
                title = "A".repeat(120),
                body = ""
            )
        )
    }

    @Test
    fun titleAboveBoundaryIsRejected() {
        assertEquals(
            DraftValidation.Invalid(
                DraftError.TITLE_TOO_LONG
            ),
            validateDraft(
                title = "A".repeat(121),
                body = ""
            )
        )
    }

    @Test
    fun bodyAboveBoundaryIsRejected() {
        assertEquals(
            DraftValidation.Invalid(
                DraftError.BODY_TOO_LONG
            ),
            validateDraft(
                title = "Ghi chú",
                body = "x".repeat(10_001)
            )
        )
    }
}
```

Đây là **unit test** vì SUT là hàm Kotlin thuần, không dùng Android `Context`, Room, networking hoặc UI. Nếu fail, nguyên nhân được cô lập rất nhỏ.

### 9.3. Những điều test này chưa chứng minh

Nó **không** xác nhận:

- UI hiển thị lỗi đúng nhãn tiếng Việt.
- ViewModel thực sự gọi validation trước repository.
- DAO từ chối ghi chú không hợp lệ nếu bị gọi ngoài UI.
- Room đã lưu note.
- Ghi chú được đồng bộ server.
- Process death giữ lại nội dung đã commit.

Mỗi câu hỏi thuộc ranh giới khác, nên cần test khác phù hợp.

## 10. Unit test cho chính sách đồng bộ

Một ghi chú đã lưu local có thể `pendingSync=true`. App nhận HTTP response rồi quyết định có retry, yêu cầu đăng nhập hay đánh dấu synced.

### 10.1. Pure policy mô hình hóa lỗi

```kotlin
enum class SyncDecision {
    ACK_AND_MARK_SYNCED,
    RETRY_LATER,
    REQUIRE_REAUTH,
    RESOLVE_CONFLICT,
    PERMANENT_FAILURE
}

fun decideSyncResponse(httpStatus: Int?): SyncDecision =
    when {
        httpStatus == null ->
            SyncDecision.RETRY_LATER // Timeout/mất mạng.

        httpStatus in 200..299 ->
            SyncDecision.ACK_AND_MARK_SYNCED

        httpStatus == 401 || httpStatus == 403 ->
            SyncDecision.REQUIRE_REAUTH

        httpStatus == 409 ->
            SyncDecision.RESOLVE_CONFLICT

        httpStatus == 429 || httpStatus >= 500 ->
            SyncDecision.RETRY_LATER

        else ->
            SyncDecision.PERMANENT_FAILURE
    }
```

Đây là **chính sách minh họa**, phụ thuộc hợp đồng API thật. Ví dụ HTTP `204` là thành công nếu server chấp nhận; `403` có thể là thiếu quyền vĩnh viễn thay vì reauth trong API khác. Không áp dụng máy móc mã HTTP mà bỏ qua response schema.

### 10.2. Test bảng quyết định

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SyncDecisionTest {

    @Test
    fun offlineRetriesLater() {
        assertEquals(
            SyncDecision.RETRY_LATER,
            decideSyncResponse(null)
        )
    }

    @Test
    fun serverAckMarksSynced() {
        assertEquals(
            SyncDecision.ACK_AND_MARK_SYNCED,
            decideSyncResponse(200)
        )
    }

    @Test
    fun expiredCredentialsRequireReauth() {
        assertEquals(
            SyncDecision.REQUIRE_REAUTH,
            decideSyncResponse(401)
        )
    }

    @Test
    fun conflictMustBeResolved() {
        assertEquals(
            SyncDecision.RESOLVE_CONFLICT,
            decideSyncResponse(409)
        )
    }

    @Test
    fun transientServerErrorRetries() {
        assertEquals(
            SyncDecision.RETRY_LATER,
            decideSyncResponse(503)
        )
    }
}
```

**Đừng unit-test thứ Android/Retrofit đã bảo đảm:** bài này kiểm tra cách **ứng dụng diễn giải** response. Để chứng minh adapter thực map HTTP response từ server fake thành `httpStatus`, cần integration test riêng.

## 11. Dùng fake thay vì mock tràn lan

Một test double tốt mô phỏng đúng **hợp đồng quan sát được**, không tự động thay mọi class trong hệ thống.

Ví dụ interface được inject:

```kotlin
data class NoteDraft(
    val accountId: String,
    val title: String,
    val body: String
)

sealed interface SaveResult {
    data class SavedLocally(
        val noteId: String
    ) : SaveResult

    data object SessionExpired : SaveResult
    data object StorageError : SaveResult
}

interface NoteWriter {
    suspend fun save(draft: NoteDraft): SaveResult
}
```

Fake cho unit ViewModel:

```kotlin
class FakeNoteWriter : NoteWriter {
    var nextResult: SaveResult =
        SaveResult.SavedLocally("note-a-001")

    val calls = mutableListOf<NoteDraft>()

    override suspend fun save(
        draft: NoteDraft
    ): SaveResult {
        calls += draft
        return nextResult
    }
}
```

Fake cho test quyền điều khiển:

- Input/result/exception có thể thiết lập cụ thể.
- Có thể kiểm tra arguments mà ViewModel truyền.
- Không cần Android runtime/network.
- Không tự giả lập rằng SQL đã hoạt động đúng.

### 11.1. Fake không nên thông minh hơn production

Anti-pattern: fake `save` tự gọi `title.trim()` và từ chối title trống **trong khi repository thật không làm vậy**. Unit test dùng fake “đúng” có thể PASS nhưng app thật lỗi. Chọn fake để mô phỏng ranh giới, rồi có integration test kiểm tra implementation production đúng contract.

### 11.2. Khi nào dùng mock/spy?

- Muốn chứng minh một action quan trọng được gửi **đúng một lần** (ví dụ event tracker hoặc scheduler).
- Muốn chắc repository **không** gọi network trước Room commit.
- Muốn phát hiện repeated request gây duplicate side effect.

Không kiểm tra mọi lời gọi nội bộ theo đúng thứ tự nếu hành vi output đã đủ chứng minh; mock quá nhiều implementation details khiến refactor vô hại làm hỏng tests.


## 12. Unit test ViewModel với `StateFlow`

`ViewModel` là lớp điều phối UI state và các event của người dùng. Nếu logic của nó chỉ phụ thuộc interface `NoteWriter` và Kotlin coroutine, có thể test trong `src/test` mà không khởi chạy Activity.

### 12.1. ViewModel mã mẫu

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface EditorSaveState {
    data object Idle : EditorSaveState
    data object Saving : EditorSaveState

    data class Saved(
        val noteId: String
    ) : EditorSaveState

    data class ValidationFailed(
        val error: DraftError
    ) : EditorSaveState

    data object NeedsLogin : EditorSaveState
    data object StorageFailed : EditorSaveState
}

class EditorViewModel(
    private val writer: NoteWriter,
    private val activeAccountId: String
) : ViewModel() {

    private val _saveState =
        MutableStateFlow<EditorSaveState>(
            EditorSaveState.Idle
        )
    val saveState = _saveState.asStateFlow()

    fun save(title: String, body: String) {
        // Kiểm tra trước khi bắt đầu I/O.
        when (val result = validateDraft(title, body)) {
            DraftValidation.Valid -> Unit
            is DraftValidation.Invalid -> {
                _saveState.value =
                    EditorSaveState.ValidationFailed(
                        result.reason
                    )
                return
            }
        }

        // Không bấm Save nhiều lần khi request đang xử lý.
        if (_saveState.value == EditorSaveState.Saving) return

        _saveState.value = EditorSaveState.Saving

        viewModelScope.launch {
            try {
                val result = writer.save(
                    NoteDraft(
                        accountId = activeAccountId,
                        title = title.trim(),
                        body = body
                    )
                )

                _saveState.value = when (result) {
                    is SaveResult.SavedLocally ->
                        EditorSaveState.Saved(result.noteId)

                    SaveResult.SessionExpired ->
                        EditorSaveState.NeedsLogin

                    SaveResult.StorageError ->
                        EditorSaveState.StorageFailed
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _saveState.value =
                    EditorSaveState.StorageFailed
            }
        }
    }
}
```

**Giới hạn thiết kế:** Ví dụ đơn giản nhận `activeAccountId` tại lúc tạo ViewModel. Trong app có thể chuyển tài khoản, repository **phải xác minh phiên/owner tại thời điểm commit**, không chỉ tin ID cũ do ViewModel cung cấp. Không xem guard ở ViewModel là quyền truy cập dữ liệu duy nhất.

### 12.2. Vì sao cần dispatcher có thể điều khiển?

`viewModelScope` thông thường dùng Main dispatcher. Unit test JVM cần một Main dispatcher dành cho test để có thể chạy coroutine theo **virtual time**, không cần thiết bị/Looper và không gọi `Thread.sleep`.

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {

    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
```

Các phiên bản `kotlinx-coroutines-test` phải tương thích với Kotlin/coroutines của dự án. Không có thiết lập Main dispatcher phù hợp, JVM unit test dùng `viewModelScope` có thể lỗi “Main dispatcher is missing”.

### 12.3. Test validation không gọi repository

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class EditorViewModelTest {

    @get:Rule
    val mainRule = MainDispatcherRule()

    @Test
    fun blankTitleDoesNotCallWriter() = runTest {
        val fake = FakeNoteWriter()
        val vm = EditorViewModel(
            writer = fake,
            activeAccountId = "user-a"
        )

        vm.save(title = "  ", body = "Body")

        assertEquals(
            EditorSaveState.ValidationFailed(
                DraftError.BLANK_TITLE
            ),
            vm.saveState.value
        )
        assertTrue(fake.calls.isEmpty())
    }
}
```

Đây là test **unit của ViewModel**, kiểm tra rằng VM không gọi dependency khi validation fail. Unit test `validateDraft` ở mục 9 kiểm tra nhiều biên; ViewModel test chỉ xác nhận integration **bên trong ranh giới ViewModel/validation**, không cần lặp hết mọi biên.

### 12.4. Test lưu hợp lệ và caller input

```kotlin
import kotlinx.coroutines.test.advanceUntilIdle

@Test
fun validDraftCallsWriterAndEmitsSaved() = runTest {
    val fake = FakeNoteWriter().apply {
        nextResult =
            SaveResult.SavedLocally("note-a-001")
    }
    val vm = EditorViewModel(fake, "user-a")

    vm.save("  Kế hoạch tuần  ", "Nội dung")
    advanceUntilIdle()

    assertEquals(
        EditorSaveState.Saved("note-a-001"),
        vm.saveState.value
    )
    assertEquals(
        NoteDraft(
            accountId = "user-a",
            title = "Kế hoạch tuần",
            body = "Nội dung"
        ),
        fake.calls.single()
    )
}
```

Đây là một **phương thức đặt trong class test nói trên**. Nó không có nghĩa `NoteWriter` thật đã ghi Room; fake chỉ ghi lịch sử calls và trả result giả.

### 12.5. Để kiểm tra trạng thái Saving, hãy giữ coroutine ở điểm chờ

Nếu fake trả thành công ngay, `advanceUntilIdle()` có thể khiến state chuyển từ `Saving` sang `Saved` trước khi assert. Dùng `CompletableDeferred` thay vì chờ một số mili-giây:

```kotlin
import kotlinx.coroutines.CompletableDeferred

class PausedNoteWriter : NoteWriter {
    val reply = CompletableDeferred<SaveResult>()

    override suspend fun save(
        draft: NoteDraft
    ): SaveResult = reply.await()
}
```

Test:

```kotlin
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent

@Test
fun savingStaysVisibleUntilWriterCompletes() = runTest {
    val writer = PausedNoteWriter()
    val vm = EditorViewModel(writer, "user-a")

    vm.save("Kế hoạch tuần", "Nội dung")
    runCurrent()

    assertEquals(
        EditorSaveState.Saving,
        vm.saveState.value
    )

    writer.reply.complete(
        SaveResult.SavedLocally("note-a-001")
    )
    advanceUntilIdle()

    assertEquals(
        EditorSaveState.Saved("note-a-001"),
        vm.saveState.value
    )
}
```

**Không cần `Thread.sleep`.** Test điều khiển chính xác lúc dependency phản hồi. Kiểm thử double-tap: gọi `vm.save` hai lần khi state Saving và xác nhận fake writer chỉ nhận **một** lệnh; nếu test double cần quan sát calls trong lúc chờ thì thêm lịch sử calls cho `PausedNoteWriter`.

## 13. Unit test `Flow` và thời gian ảo

Với `Flow`, dễ mắc lỗi “test chạy quá nhanh, chưa collect được” hoặc “sleep 100 ms rồi hy vọng event tới”. Giải pháp là dùng `runTest`, `TestDispatcher` và một stream do test điều khiển.

### 13.1. Test state stream

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun stateFlowProvidesLatestValues() = runTest {
    val source = MutableStateFlow("Idle")
    val observed = mutableListOf<String>()

    backgroundScope.launch(
        UnconfinedTestDispatcher(testScheduler)
    ) {
        source.take(3).toList(observed)
    }

    source.value = "Saving"
    source.value = "Saved"

    assertEquals(
        listOf("Idle", "Saving", "Saved"),
        observed
    )
}
```

**Điểm tinh tế:** `StateFlow` là loại stream có thể **conflate** giá trị khi collector chậm; test dùng `UnconfinedTestDispatcher` để collector xử lý cập nhật tức thời trong fixture cụ thể. Không suy rằng trong sản phẩm người dùng chắc chắn nhìn thấy mọi trạng thái trung gian nếu state thay đổi quá nhanh. Nếu yêu cầu là xử lý **mọi event**, dùng `Channel`/SharedFlow với hợp đồng buffer tương ứng, không dùng `StateFlow` như event log.

### 13.2. Với `debounce`, test bằng virtual time

Ví dụ:

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest

@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun searchWaitsForQuietInput() = runTest {
    val queries = MutableSharedFlow<String>(
        extraBufferCapacity = 4
    )
    val calls = mutableListOf<String>()

    backgroundScope.launch {
        queries.debounce(300).collect { query ->
            calls += query
        }
    }
    runCurrent() // Collector đã đăng ký.

    queries.tryEmit("an")
    advanceTimeBy(150)
    queries.tryEmit("android")
    advanceTimeBy(299)
    runCurrent()

    assertEquals(emptyList<String>(), calls)

    advanceTimeBy(1)
    runCurrent()
    assertEquals(listOf("android"), calls)
}
```

Tự xác định chính sách khi chuỗi rỗng, thay tài khoản, màn hình bị hủy hoặc người dùng ấn tìm ngay; unit test những biên đó. **Đừng làm E2E chờ đồng hồ thật 300ms hàng chục lần** nếu logic debounce có thể được xác minh bằng virtual time.

## 14. Inject clock, ID và dispatcher để test deterministic

Một test tạo ID ngẫu nhiên và dựa vào `System.currentTimeMillis()` rất dễ khó tái lập.

### 14.1. Các interface nhỏ

```kotlin
interface TimeSource {
    fun nowMillis(): Long
}

interface NoteIdSource {
    fun nextId(): String
}

class FixedTimeSource(
    private val value: Long
) : TimeSource {
    override fun nowMillis(): Long = value
}

class SequenceNoteIdSource(
    private val ids: Iterator<String>
) : NoteIdSource {
    override fun nextId(): String = ids.next()
}
```

Một test có thể dùng:

```kotlin
val clock = FixedTimeSource(
    value = 1_768_471_200_000L
)

val ids = SequenceNoteIdSource(
    listOf("note-a-001", "note-a-002").iterator()
)
```

Dùng những giá trị cố định từ fixture, kiểm tra ID và timestamp rõ ràng. Khi mã sản phẩm dùng UUID/công cụ clock thực, inject implementation production tương ứng.

### 14.2. Không mock mọi chi tiết

Không cần fake `String.trim`, `listOf` hoặc `Result.success` của Kotlin. Chỉ trừu tượng hóa những đầu vào **không ổn định hoặc vượt ranh giới**: thời gian, ID, mạng, persistence, permission, scheduler, background job.

### 14.3. Một quy tắc về race

Nếu production phụ thuộc clock hoặc account generation trong nghiệp vụ, test phải định nghĩa rõ **khi nào dữ liệu được đọc**. Có thể dùng fake clock và deferred writer để tái hiện logout giữa request; test nên assert repository từ chối thao tác chéo account chứ không chỉ kiểm tra UI bị ẩn.

## 15. Integration test thật cho Room DAO

Lỗi SQL/filter/index/transaction **không xuất hiện** nếu test chỉ dùng fake DAO. Một test tích hợp Room nên tạo database **chỉ dành cho test**, ghi rows thật và truy vấn qua DAO thật.

### 15.1. Entity và DAO mẫu

```kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"],
    indices = [Index(value = ["accountId", "updatedAtMillis"])]
)
data class NoteEntity(
    val accountId: String,
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtMillis DESC, id DESC
        """
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND id = :noteId
        LIMIT 1
        """
    )
    suspend fun getByAccountAndId(
        accountId: String,
        noteId: String
    ): NoteEntity?
}

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

**Ví dụ mới hoàn toàn:** `version=1` chỉ đúng cho database mẫu, không phải hướng dẫn ghi đè schema ứng dụng đã phát hành. Sản phẩm thật cần migration và kiểm thử schema khi nâng phiên bản.

### 15.2. Room instrumented test

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NoteDaoAndroidTest {

    @Test
    fun accountAQueryCannotSeeAccountB() = runBlocking {
        val context =
            ApplicationProvider
                .getApplicationContext<Context>()

        val db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()

        try {
            val dao = db.noteDao()

            dao.upsert(
                NoteEntity(
                    accountId = "user-a",
                    id = "note-a-001",
                    title = "Kế hoạch tuần",
                    body = "Body A",
                    updatedAtMillis = 300L,
                    pendingSync = true
                )
            )
            dao.upsert(
                NoteEntity(
                    accountId = "user-b",
                    id = "note-b-001",
                    title = "Sổ tay riêng B",
                    body = "Body B",
                    updatedAtMillis = 400L,
                    pendingSync = false
                )
            )

            val notesA =
                dao.observeForAccount("user-a").first()

            assertEquals(
                listOf("note-a-001"),
                notesA.map { it.id }
            )
            assertEquals(
                true, notesA.single().pendingSync
            )
            assertNull(
                dao.getByAccountAndId(
                    "user-a",
                    "note-b-001"
                )
            )
        } finally {
            db.close()
        }
    }
}
```

Đây là **integration test trên Android**: Room thật, DAO SQL thật và Flow thật, nhưng **không** có app UI, WorkManager hay backend. Nó cho bằng chứng mạnh về lọc theo account, thứ tự dữ liệu và read/write.

### 15.3. Những trường hợp Room cần kiểm chứng riêng

- Insert, update, delete và transaction rollback.
- Query `WHERE accountId`, sort và limit.
- `Flow` emit dữ liệu mới khi Room table invalidated.
- `pendingSync` chỉ được hạ sau ACK hợp lệ.
- Foreign key, uniqueness và conflict policy.
- Migration từ schema cũ giữ nguyên note quan trọng.
- File-backed DB còn dữ liệu sau đóng/mở.
- Không dùng destructively reset database production để test.

Không nên kiểm thử logic SQLite bằng mock `NoteDao` vì nó chỉ xác nhận mock làm điều mà bạn đã lập trình mock trả về.

## 16. Room in-memory không bằng persistence và migration test

### 16.1. In-memory chứng minh gì?

- DAO query/Room mapping chạy thực trong test.
- Unique constraints/foreign key/transaction có thể quan sát.
- Dữ liệu tồn tại trong đời DB instance của test.
- Test chạy tương đối nhanh và độc lập.

### 16.2. In-memory không chứng minh gì?

- Đóng/mở ứng dụng vẫn còn dữ liệu trên đĩa.
- Nâng từ schema version 1 lên version 2 không mất ghi chú.
- Restore từ backup hoặc process death theo Android lifecycle.
- Encryption/SQLite journal/SQLite driver có tính chất giống production trên mọi OS.

### 16.3. Test đóng/mở database file

Một test riêng:

1. Tạo database file với tên **riêng test** như `notes-persistence-test.db`.
2. Ghi note A1 và commit.
3. Đóng `RoomDatabase` instance đầu.
4. Mở lại **cùng tên file** bằng DB class.
5. Truy vấn note A1 theo account A.
6. Assert title/body/pendingSync đúng.
7. Dọn **chỉ database test** sau khi mọi connection đóng.

Không xóa `notebook.db` thực của người dùng để tạo fixture.

### 16.4. Migration contract test

Sử dụng `MigrationTestHelper` từ artifact Room testing tương thích **dòng Room mà project đang dùng**. Quy trình:

```text
Tạo DB schema cũ bằng exported schema
  → Seed dữ liệu đại diện, gồm note chưa sync
  → Đóng DB cũ
  → Chạy migration path tới version mới
  → Validate schema
  → Truy vấn dữ liệu đã migrate
  → Assert note ID, owner, body, pendingSync còn nguyên
  → Kiểm tra cả đường nâng liên tiếp nhiều phiên bản
```

Tài liệu Android hiện có các ví dụ Room 2 và Room 3 với namespaces/driver khác nhau; **chọn API MigrationTestHelper theo thư viện đang dùng**, không copy một helper từ Room 3 vào dự án Room 2 rồi khẳng định test sai. Migration schema validation **không thay thế** assert dữ liệu còn đúng.

## 17. Integration test repository + Room + HTTP fake

Ứng dụng offline-first có hai nguồn:

- Room là **nguồn sự thật hiển thị**.
- Server là một nguồn đồng bộ có thể mất mạng/trả lỗi/ACK/conflict.

Test repository tích hợp nên giữ **Room thật**, và thay backend production bằng một HTTP server test có response script. Có thể dùng `MockWebServer` hoặc một tương đương với phiên bản OkHttp/Retrofit của dự án.

### 17.1. Chọn mức fake đúng

| Bài toán | Nên giữ thật | Có thể fake |
| --- | --- | --- |
| Save local | Repository + Room/DAO | Clock, ID, network adapter. |
| API serialization | JSON adapter + HTTP client | MockWebServer endpoint. |
| Retry policy | Sync use case + persistence | Clock, retry scheduler, HTTP error response. |
| Domain response mapping | Domain logic | Toàn HTTP stack. |
| Server protocol production | App client + staging backend | Ghi chú chỉ có dữ liệu test; không dùng production account. |

Một HTTP fake trả `200` cho mọi request **không chứng minh** app xử lý `401/409/503`. Thiết lập response theo ca và assert cả request body/headers, idempotency key, account scope; không log tokens.

### 17.2. Ví dụ test contract HTTP ở mức khái niệm

```kotlin
// Pseudocode - tên client/DTO tùy ứng dụng.
//
// mockServer.enqueueResponse(
//     status = 503,
//     body = """{"error":"temporarily_unavailable"}"""
// )
//
// repository.syncPending(accountId = "user-a")
//
// val row = roomDao.getByAccountAndId(
//     "user-a", "note-a-001"
// )
// assertTrue(row!!.pendingSync)
// assertEquals(1, mockServer.requestCount)
```

Đoạn trên là **pseudocode**, không phải test biên dịch; chọn API `MockWebServer` thực và adapter production của project để hoàn thiện. **Điểm chính:** Khi server lỗi 503, note đã lưu Room vẫn pending; không tự đánh dấu synced hoặc xóa bản nháp.

### 17.3. Khi server ACK nhưng Room update lỗi

Cần test phân biệt:

- Server đã chấp nhận request, nhưng local transaction cập nhật `pendingSync=false` thất bại.
- WorkManager sau đó retry.
- Server có **idempotency key** hoặc cơ chế chấp nhận retry không tạo note trùng.
- Local note không được mất dữ liệu vì ACK chưa được ghi thành công.

Một unit test `decideSyncResponse(200)` không chứng minh đường transaction và network này. Đây là lỗi **tích hợp** quan trọng.

### 17.4. Race: người dùng A logout khi sync chưa xong

Fixture:

1. A có note pending.
2. Worker A gửi request, test HTTP server giữ response chưa trả.
3. A logout, B login.
4. Server trả ACK cho A.
5. Worker chỉ được cập nhật đúng note/revision/account A theo chính sách, **không** dùng credentials B, không tiết lộ dữ liệu A cho B.
6. Test query Room theo cả A/B và kiểm tra không side effect chéo.

Đây là integration test với nguồn dữ liệu thật và một server fake có kiểm soát thời điểm. E2E liên tài khoản vẫn cần ít nhất một ca để xác nhận UI session/Navigation không lộ note cũ.

## 18. WorkManager: ba cấp test khác nhau

WorkManager có hai phần đáng kiểm tra: **logic thực thi** của Worker và **cách work được lập lịch/điều kiện chạy**.

| Ranh giới | Cái gì thật? | Công cụ/hướng dẫn |
| --- | --- | --- |
| Unit sync use case | Chọn note pending, ACK/retry/conflict policy | JVM + fake repository/server/clock. |
| Worker implementation | `CoroutineWorker.doWork` và mapping `Result` | `TestListenableWorkerBuilder`, worker factory test. |
| WorkManager scheduling integration | Enqueue unique work, constraints, delay, retry state | `WorkManagerTestInitHelper` và `TestDriver`. |
| E2E background behavior | OS scheduler/network/device/process state | Thiết bị/emulator với môi trường kiểm soát. |

### 18.1. Test Worker logic

Giả sử production Worker gọi một `SyncPendingNotes` use case được inject. Ở test, đưa fake use case trả kết quả xác định; assert Worker trả `Result.retry()` khi server tạm lỗi, `Result.success()` sau ACK và `Result.failure()` khi dữ liệu đầu vào vĩnh viễn sai theo contract.

**Đừng viết một `CoroutineWorker` quá lớn với Room/network/UI string logic lẫn nhau** khiến mọi test phải khởi chạy WorkManager. Tách use case để test phần lớn trên JVM.

### 18.2. Test constraints bằng `TestDriver`

Khung kiểm tra (đặt trong instrumented test có WorkManager test init):

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper

// setup test:
// WorkManagerTestInitHelper.initializeTestWorkManager(
//     context, testConfiguration
// )
//
// val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
//     .setConstraints(
//         Constraints.Builder()
//             .setRequiredNetworkType(
//                 NetworkType.CONNECTED
//             )
//             .build()
//     )
//     .build()
//
// val manager = WorkManager.getInstance(context)
// manager.enqueue(request).result.get()
//
// val driver = checkNotNull(
//     WorkManagerTestInitHelper.getTestDriver(context)
// )
// driver.setAllConstraintsMet(request.id)
//
// // Đợi work đến trạng thái xác định rồi assert
// // WorkInfo + Room contents/HTTP fake requests.
```

**Đây là khung minh họa, không chạy độc lập** nếu thiếu `SyncNotesWorker`, test initialization phù hợp, `Configuration`, test driver, dependency và synchronization cho worker hoàn tất. `TestDriver` đánh dấu điều kiện đã thỏa **trong môi trường WorkManager test**, không chứng minh Android Doze/OS scheduler sẽ chạy chính xác cùng thời điểm trên máy người dùng.

### 18.3. Test Worker không phải test OS scheduler

Một `Result.success()` unit test không chứng minh:

- Work thật đã được enqueue khi Room commit.
- `ExistingWorkPolicy.KEEP/REPLACE/APPEND` phù hợp để tránh work trùng.
- Constraints mạng đã được áp dụng.
- Kết nối mạng trở lại sau offline khiến job được scheduling.
- Process death/reboot behavior đúng trên mọi Android API.
- Work cancel khi logout khiến request đang bay trên mạng thực sự dừng ngay.

Mỗi câu thuộc tầng scheduling integration hoặc E2E/compatibility.

## 19. Compose UI component test: chỉ kiểm tra màn hình

Một composable nên nhận **state + callbacks**, không tự tạo repository hoặc `NavController` trong body. Khi đó UI có thể test độc lập.

### 19.1. Composable dùng trong bài

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun NoteEditorContent(
    title: String,
    body: String,
    saving: Boolean,
    errorMessage: String?,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier.testTag("note_title")
        )

        OutlinedTextField(
            value = body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") },
            modifier = Modifier.testTag("note_body")
        )

        errorMessage?.let {
            Text(
                text = it,
                modifier = Modifier.testTag("editor_error")
            )
        }

        Button(
            enabled = !saving,
            onClick = onSave,
            modifier = Modifier.testTag("save_note")
        ) {
            Text(if (saving) "Đang lưu" else "Lưu")
        }
    }
}
```

**Lưu ý:** Trong ví dụ này nút Save chỉ disable khi saving, không tự validate; việc validation nằm trong ViewModel. Nếu UX yêu cầu disable khi tiêu đề rỗng, cần nêu đó là **hợp đồng UI riêng** rồi sửa cả composable lẫn test, không mặc định code mẫu đã làm.

### 19.2. Compose UI test với callback capture

```kotlin
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteEditorContentTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun typingAndSaveSendsCurrentInputs() {
        var savedTitle = ""
        var savedBody = ""

        composeRule.setContent {
            var title by remember {
                mutableStateOf("")
            }
            var body by remember {
                mutableStateOf("")
            }

            NoteEditorContent(
                title = title,
                body = body,
                saving = false,
                errorMessage = null,
                onTitleChange = { title = it },
                onBodyChange = { body = it },
                onSave = {
                    savedTitle = title
                    savedBody = body
                }
            )
        }

        composeRule.onNodeWithTag("note_title")
            .performTextInput("Kế hoạch tuần")

        composeRule.onNodeWithTag("note_body")
            .performTextInput("Nội dung đã nhập")

        composeRule.onNodeWithTag("save_note")
            .performClick()

        composeRule.runOnIdle {
            assertEquals(
                "Kế hoạch tuần",
                savedTitle
            )
            assertEquals(
                "Nội dung đã nhập",
                savedBody
            )
        }
    }
}
```

**Mức bằng chứng:** Đây là **screen/component UI test** có Compose thật và callbacks capture, nhưng không chạy `EditorViewModel`, Room hoặc Navigation. Nó xác nhận text nhập đi qua callback chính xác — không chứng minh nút Lưu đã lưu dữ liệu bền vững.

### 19.3. Test trạng thái lỗi

```kotlin
@Test
fun errorMessageAppears() {
    composeRule.setContent {
        NoteEditorContent(
            title = "",
            body = "",
            saving = false,
            errorMessage = "Vui lòng nhập tiêu đề",
            onTitleChange = {},
            onBodyChange = {},
            onSave = {}
        )
    }

    composeRule.onNodeWithTag("editor_error")
        .assertIsDisplayed()
}
```

Đặt phương thức trong `NoteEditorContentTest`. Nếu error state được sinh bởi ViewModel, test này **không** chứng minh ViewModel phát lỗi; dùng unit ViewModel ở phần trên để xác minh điều đó.

### 19.4. Semantics thay vì phụ thuộc pixel cố định

Compose test tìm node qua semantics: text, contentDescription, role, state, testTag. Không tìm vị trí nút bằng tọa độ tuyệt đối trừ khi thật sự kiểm thử drag/gesture. Với TalkBack/accessibility, kiểm tra nhãn ý nghĩa; đừng dùng `testTag` để thay thế mọi nhãn truy cập của người dùng.

### 19.5. Chú ý Compose testing v2

Tài liệu Android cập nhật năm 2026 có hướng dẫn chuyển sang **Compose testing environment APIs v2**, trong đó phiên bản mới dùng `StandardTestDispatcher` mặc định cho composition thay cho một số hành vi cũ của v1. **Tên hàm `createComposeRule` có thể tồn tại ở nhiều dòng API**. Khi code của project dùng Compose mới, chọn dependency/import/đường chạy test đúng với tài liệu migration của phiên bản đang sử dụng; đừng trộn setup v1/v2 rồi dựa vào giả định scheduler không còn đúng. Mẫu test trong bài minh họa pattern semantics phổ biến, không cố pin version testing cụ thể.

## 20. Navigation và user-flow test

Một màn hình đơn lẻ được kiểm tra tốt **không** bảo đảm người dùng chuyển màn hình đúng.

### 20.1. Ranh giới Navigation

Với Compose Navigation, nên để composable nhận callback điều hướng:

```kotlin
@Composable
fun NotesListContent(
    notes: List<NoteSummary>,
    onOpenNote: (String) -> Unit
) {
    // Danh sách thực tế render item;
    // mỗi item gọi onOpenNote(note.id).
}
```

Đây là **API skeleton**, cần định nghĩa `NoteSummary` và list UI trong project. Một screen test có thể truyền fake callback để xác minh đúng ID; một **navigation integration test** nên dùng `TestNavHostController` hoặc API test tương đương của thư viện Navigation thực.

### 20.2. Những hợp đồng cần assert

- Chạm note A1 → route có `noteId=note-a-001`.
- Back quay về danh sách, không tạo hai editor trùng.
- Chạm notification deep link → đúng Activity/đích trong back stack.
- Logout → không cho quay Back tới màn hình dữ liệu A.
- Process/activity recreation → không mất dữ liệu đã commit và route xử lý Missing nếu note bị xóa.

Chỉ assert “có một composable hiện chữ Kế hoạch tuần” có thể là chưa đủ; cần xác nhận route/back stack và owner khi lỗi liên quan điều hướng.

### 20.3. Navigation 2, Navigation 3 không nên trộn test API

Ứng dụng có thể dùng Navigation Compose đời trước (`NavHostController`) hoặc Navigation 3 (`NavDisplay`/back stack state), hoặc Fragment Navigation khi đang di chuyển sang Compose. **Chọn test theo navigation library thật đang dùng**. Không áp một `TestNavHostController` vào app đã chuyển sang Navigation 3 và coi lỗi compile là lỗi sản phẩm.

## 21. E2E: hành trình người dùng với các dependency thật

Một E2E có giá trị không chỉ “mở app và thấy nút Lưu”. Nó phải hoàn tất hành vi người dùng mà team muốn bảo đảm, qua đúng ranh giới thực tế.

### 21.1. Luồng offline save và reopen

```text
Thiết bị có Room DB test, account A đã đăng nhập
  → Tắt Internet bằng môi trường thử nghiệm kiểm soát
  → Mở Compose editor
  → Nhập "Kế hoạch tuần" và body
  → Bấm Lưu
  → UI báo "Đã lưu trên thiết bị"
  → Đọc Room: note A1 tồn tại, pendingSync=true
  → Điều hướng về danh sách
  → Thấy title A1
  → Đóng/mở ứng dụng hoặc khởi tạo lại process phù hợp
  → Mở A1, body vẫn đúng
  → Mạng trở lại
  → WorkManager được kích hoạt theo constraints
  → HTTP test server ACK
  → Room đổi pendingSync=false đúng note/revision
```

Đây là **một E2E dài** hoặc hai hành trình con (offline save; later sync) tùy chi phí/hạ tầng. Test chạy qua UI, session, Room và scheduling; backend production có thể được thay bằng **test server được kiểm soát**, và báo cáo phải gọi rõ đây là “E2E với backend giả/staging”, không giả là production end-to-end.

### 21.2. Không nhất thiết bật/tắt Internet OS trong mọi test

- Unit: fake trả `Offline`.
- Integration: HTTP fake trả timeout/503.
- E2E offline: ít nhất một ca kiểm tra **thiết bị thực** không có kết nối theo điều kiện có thể kiểm soát.

Không sử dụng một fake network boolean rồi tuyên bố đã chứng minh toàn bộ hành vi permission, connectivity callback và WorkManager scheduling ngoài đời.

### 21.3. E2E thường không nên kiểm hết biên nhỏ

Một E2E kiểm một note với title 121 ký tự có thể hữu ích nếu lỗi UX đặc biệt quan trọng. Nhưng không cần 100 bài E2E riêng cho mỗi biến thể dấu trắng khi unit validation đã bao phủ. Giữ ít hành trình cốt lõi nhưng mạnh, dùng unit/integration để phủ rộng các ngõ lỗi.

### 21.4. E2E phải có oracle đáng tin

**Oracle** là dấu hiệu nào chứng minh kết quả đúng:

- Không chỉ toast “Đã lưu” — đọc lại Room sau commit.
- Không chỉ thấy spinner biến mất — kiểm tra trạng thái WorkManager/ACK.
- Không chỉ thấy title — kiểm tra note ID và owner.
- Không chỉ có `Result.success()` — kiểm tra đúng side effect.
- Không chỉ navigation đến màn hình chi tiết — kiểm tra Back stack và quyền sau logout.

Bằng chứng phải gần với yêu cầu thật nhất có thể mà không làm test phụ thuộc implementation details vô ích.


## 22. Ranh giới cho đăng nhập, quyền truy cập và chuyển tài khoản

Một chức năng có thể PASS phần validation, UI và Room cơ bản nhưng vẫn **rò ghi chú của tài khoản A sang B** do cache, truy vấn thiếu owner hoặc callback cũ.

### 22.1. Ba lỗi, ba cấp test ưu tiên

| Lỗi giả định | Ranh giới chính | Vì sao? |
| --- | --- | --- |
| Hàm policy coi `activeAccountId=null` là được xem ghi chú. | Unit | Pure authorization decision sai. |
| SQL query lấy `noteId` nhưng quên `accountId`. | Integration Room | Chỉ SQL thật chứng minh filter đúng. |
| Logout A, login B, bấm Back/notification cũ vẫn thấy body A. | E2E/security flow | Cần session, UI, navigation, back stack/Android token. |

Không chọn **chỉ** unit hoặc **chỉ** E2E. Với dữ liệu riêng tư, cần **phòng thủ nhiều lớp** và bằng chứng ở từng ranh giới.

### 22.2. Unit test policy

```kotlin
enum class NoteAccessDecision {
    ALLOW,
    SIGN_IN,
    WRONG_ACCOUNT,
    NOT_FOUND
}

fun canReadNote(
    activeAccount: String?,
    noteOwner: String?,
    exists: Boolean
): NoteAccessDecision =
    when {
        activeAccount == null ->
            NoteAccessDecision.SIGN_IN

        !exists ->
            NoteAccessDecision.NOT_FOUND

        noteOwner != activeAccount ->
            NoteAccessDecision.WRONG_ACCOUNT

        else ->
            NoteAccessDecision.ALLOW
    }
```

Test:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteAccessPolicyTest {
    @Test
    fun accountBCannotReadAccountANote() {
        assertEquals(
            NoteAccessDecision.WRONG_ACCOUNT,
            canReadNote(
                activeAccount = "user-b",
                noteOwner = "user-a",
                exists = true
            )
        )
    }

    @Test
    fun loggedOutCannotReadCachedNote() {
        assertEquals(
            NoteAccessDecision.SIGN_IN,
            canReadNote(
                activeAccount = null,
                noteOwner = "user-a",
                exists = true
            )
        )
    }
}
```

**Giới hạn:** Trong ứng dụng thật, repository phải đọc/xác minh quyền ở ranh giới dữ liệu và áp dụng vào transaction. Một pure function trả `ALLOW` trước khi user logout không cho phép tiếp tục ghi A nếu phiên đã thay đổi khi I/O hoàn tất.

### 22.3. Integration test quan trọng hơn chỉ mock auth

Test Room DAO với A/B ở cùng DB, dùng **cả ID note trùng giữa hai account** nếu schema dùng composite key. Kiểm tra:

- Query A chỉ thấy A.
- Query B chỉ thấy B.
- Update/delete có `WHERE accountId`, không xóa bản ghi B.
- Transaction ghi lại owner đúng.
- Sau logout, repository không trả bản note từ cache không còn quyền.
- Worker cũ của A không được dùng session B.

Nếu repository test chỉ mock DAO “tự nhiên lọc đúng”, nó không phát hiện SQL thiếu `accountId`.

### 22.4. E2E session/recreation

1. A đăng nhập và mở A1.
2. A logout; màn hình được điều hướng về login.
3. B đăng nhập.
4. Nhấn Back, deep link/notification cũ của A, hoặc mở editor có noteId A1.
5. Không có đường nào hiển thị body A hoặc lưu vào A bằng phiên B.
6. Không hủy/xóa dữ liệu A ngoài chính sách logout đã chọn.
7. Kiểm tra Room và UI sau luồng, không chỉ kiểm tra toast.

## 23. Process death, Activity recreation và state restoration

Các vòng đời Android tạo các bug **khó tái hiện bằng một unit test thuần**.

### 23.1. Cần tách ba khái niệm

| Thao tác | Cái gì thay đổi? | Bằng chứng cần |
| --- | --- | --- |
| Recomposition | Composable chạy lại với state mới. | UI state/callback không gây save lặp. |
| Activity recreation (rotate/window resize) | Activity/View/Compose tree bị tạo lại. | UI state/`rememberSaveable`/SavedStateHandle. |
| Process death rồi app khởi tạo lại | RAM mất, objects mới. | Room/DataStore/file, session restore và navigation. |
| Force-stop hoặc `pm clear` | OS áp policy stopped hoặc xóa app data. | Không được nhầm với process recreation thông thường. |

### 23.2. Một test nhỏ cho `rememberSaveable`

Compose cung cấp `StateRestorationTester` để mô phỏng restoration trong phạm vi composable:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.material3.OutlinedTextField
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun DraftTitleField() {
    var title by rememberSaveable {
        mutableStateOf("")
    }

    OutlinedTextField(
        value = title,
        onValueChange = { title = it },
        modifier = Modifier.testTag("draft_title")
    )
}
```

Trong Compose UI test:

```kotlin
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.junit4.StateRestorationTester

@Test
fun titleSurvivesComposeStateRestoration() {
    val tester = StateRestorationTester(composeRule)

    tester.setContent {
        DraftTitleField()
    }

    composeRule.onNodeWithTag("draft_title")
        .performTextInput("Bản nháp")

    tester.emulateSavedInstanceStateRestore()

    composeRule.onNodeWithTag("draft_title")
        .assertTextContains("Bản nháp")
}
```

**Điều test này không chứng minh:** Nó không khởi động lại cả Android process, không bảo đảm bản nháp chưa commit được lưu bền vững vào Room. Với bản nháp quan trọng, cần test cơ chế autosave/Room riêng.

### 23.3. E2E sau process restart

Một kịch bản khác phải:

- Commit note trong Room.
- Đóng/khởi tạo lại app hoặc process trong môi trường test có kiểm soát.
- Đọc note theo ID từ DB file.
- Xác minh account/session và màn hình cần mở.
- Tách chuyện process death khỏi `pm clear` (xóa dữ liệu) và force-stop (có hạn chế background riêng).

Không dùng `Room.inMemoryDatabaseBuilder` để “chứng minh” dữ liệu tồn tại sau process restart; nó bị mất khi DB instance/process biến mất.

## 24. Test permission, notifications, widgets và thiết bị mở rộng

Một module Android không chỉ có màn hình sổ tay; các phần phụ thuộc hệ điều hành cần các bằng chứng riêng.

### 24.1. Permissions và hành vi nền tảng

| Chức năng | Unit có ích | Integration/platform test cần |
| --- | --- | --- |
| Android 13+ notification permission | Policy chọn UX khi denied. | Request permission, channel và notification hiện/không hiện trên API phù hợp. |
| URI FileProvider chia sẻ attachment | Policy giới hạn file được share. | App nhận đọc `content://` khi có grant; không đọc ngoài grant. |
| PendingIntent mở note | Hàm chọn immutable/mutable theo purpose. | `getActivity` token đúng note ID, chặn click cũ sau logout. |
| Glance widget | Hàm map Room rows → Locked/Ready/Empty. | Widget host hiển thị RemoteViews, click mở đúng note; refresh sau Room commit. |
| BLE scan/connect | Reducer quét/kết nối, timeout/retry. | Permission/`BluetoothGattCallback` trên thiết bị thật/peripheral. |
| WorkManager khi offline | Retry policy. | Constraint/scheduling integration và ít nhất một E2E khi mạng đổi. |

**Cẩn thận:** Một fake radio BLE không chứng minh Bluetooth stack của điện thoại hoạt động; một UI test Glance tree không chứng minh widget host ngoài launcher đã render/resize đúng; một unit test PendingIntent flag không chứng minh Android nhận đúng callback.

### 24.2. Tránh test framework thay vì hành vi app

Ví dụ không cần viết 100 test để chứng minh `android.bluetooth.BluetoothAdapter` trả kết quả theo tài liệu. Cần test:

- App **đòi đúng permission** khi người dùng chọn quét.
- App **dừng quét/đóng kết nối** khi bị từ chối/timeout/rời màn hình.
- App **không dùng callback cũ** để cập nhật phiên mới.
- App ghi payload đã xác thực vào đúng account.
- App không lộ payload/ID nhạy cảm.

Test đó có giá trị vì nó kiểm tra code của chính đội và cách dùng Android API.

## 25. Ranh giới kiểm thử bảo mật và quyền riêng tư

Security không chỉ là một màn hình test “đăng nhập thành công”.

### 25.1. Chọn test theo lớp phòng thủ

- **Unit:** policy cho phép/không cho phép đọc note; validation input; redaction/masking helper.
- **Integration:** DAO scoped theo account, HTTP auth header, token refresh handling, file URI grant, encryption storage adapter.
- **E2E:** logout A → B login → Back/deep link/notification/widget không xem được A.
- **Specialized:** static analysis, dependency scanning, permission audit, threat-model review, penetration tests theo rủi ro và pháp luật.

### 25.2. Thử dữ liệu nhạy cảm bằng fixture giả

Không đưa access token thật, email người dùng thật, mật khẩu, body ghi chú thực hoặc khóa bí mật vào:

- Log test/CI.
- Screenshot test artifacts.
- Mock server request logs.
- Test report công khai.
- Golden images.
- Replay fixtures.

Dùng giá trị giả rõ ràng như `token-test-only`, note `Kế hoạch tuần` và owner `user-a`. Với staging server, dùng tài khoản QA được cấp quyền và dọn sau test.

### 25.3. Mutation kiểm thử

Một câu hỏi đáng giá: **Nếu cố ý bỏ `WHERE accountId = :accountId` hoặc thay `pendingSync=false` trước server ACK, test nào phải FAIL?**

Nếu không có test nào phát hiện, chiến lược có blind spot, dù code coverage cao. Mutation testing tự động có thể hữu ích, nhưng trước hết đặt các “thay đổi sai giả định” rồi chứng minh suite có assertion tương ứng.

## 26. Accessibility, screenshot và visual regression

**Bài kiểm thử hiển thị chữ** không tự chứng minh người dùng dùng TalkBack/bàn phím được.

### 26.1. Nên test gì?

- Nút có content description/role/label đúng.
- Thứ tự focus hợp lý cho thao tác lưu/đăng nhập.
- Trạng thái lỗi có ngữ nghĩa và thông tin hữu ích, không chỉ dựa vào màu đỏ.
- Kích thước target, cỡ chữ lớn và cửa sổ nhỏ.
- Compose semantics với merged/unmerged trees phù hợp.
- RTL/language/độ dài tiếng Việt nếu app hỗ trợ.
- Navigation bằng keyboard/switch access khi rủi ro sản phẩm yêu cầu.

### 26.2. Visual/screenshot tests

Screenshot test kiểm tra bố cục/diện mạo theo ảnh chuẩn (“golden”). Nó hữu ích để bắt regressions spacing/theme/icon sau đổi Compose/Material, nhưng:

- Không chứng minh Room save hoặc auth.
- Dễ bị thay đổi do font, density, OS, thiết bị.
- Cần fixture theme/fontScale/density ổn định.
- Không đưa ảnh có nội dung riêng tư vào test artifacts.
- Có thể cần baseline riêng cho light/dark, font scale và adaptive width.

### 26.3. Accessibility phải có test thực hành

Semantics test giúp tự động hóa, nhưng vẫn cần dùng TalkBack/keyboard/thiết bị hỗ trợ ở môi trường phù hợp cho những hành trình quan trọng. Một screenshot đẹp không bảo đảm TalkBack đọc đúng thứ tự.

## 27. Performance test khác functional test

Một unit test `assertEquals(3, list.size)` không thể kết luận màn hình Compose render dưới 16ms/frame hay app khởi động nhanh.

### 27.1. Chọn phép đo đúng

| Mục tiêu | Công cụ/hướng | Mức test |
| --- | --- | --- |
| Quy tắc tính toán quá nặng | JVM microbenchmark có môi trường ổn định. | Unit/performance nhỏ. |
| Room query top 100 note | SQL explain/benchmark test với dataset đại diện. | Integration/performance. |
| Khởi động app, mở màn hình, scroll | Jetpack Macrobenchmark, frame/startup metrics. | Device/performance. |
| WorkManager dùng pin quá mức | Background trace/battery profiling theo scenario. | Device/system. |
| Adaptive Compose recomposition bất thường | Profiling/benchmark với tracing thực. | UI/performance. |
| APK/AAB/target compatibility | Build/release verification. | Release pipeline. |

Macrobenchmark đo trên thiết bị Android với build/compilation/startup conditions rõ; không dựa vào thời gian chạy của một JVM test trong CI để tuyên bố hiệu năng trên máy người dùng.

### 27.2. Chất lượng không chỉ là “test xanh”

Performance regression có thể xảy ra dù mọi functional test PASS. Vì vậy trong CI/release phải có một tuyến riêng cho hiệu năng, accessibility, security và compatibility theo rủi ro.

## 28. Chọn test theo mức rủi ro và chi phí

Một cách lập kế hoạch đơn giản là chấm điểm:

- **Tác động nếu lỗi** `I`: từ 1 (nhỏ) đến 5 (mất dữ liệu/lộ quyền).
- **Khả năng lỗi** `L`: từ 1 (hiếm) đến 5 (thường).
- **Khó phát hiện trước khi tới người dùng** `D`: từ 1 (rất dễ) đến 5 (khó).

Điểm ưu tiên minh họa:

\[
R = I \times L \times D
\]

Đây là **thang tự xây dựng phục vụ bài thực hành**, không phải chuẩn ngành buộc dùng. Có thể bổ sung số người bị ảnh hưởng, độ phức tạp tích hợp, độ tin cậy của fake và chi phí vận hành.

### 28.1. Ví dụ sắp ưu tiên

| Tình huống | I | L | D | R | Hướng kiểm thử |
| --- | ---: | ---: | ---: | ---: | --- |
| Note A xuất hiện trong phiên B | 5 | 3 | 5 | **75** | Unit auth + Room integration + E2E logout. |
| Offline save bị mất sau restart | 5 | 3 | 4 | **60** | Room persistence + E2E offline. |
| WorkManager upload trùng khi retry | 5 | 3 | 4 | **60** | Sync policy + HTTP/Room integration + work scheduling. |
| Button Save spacing lệch vài dp | 1 | 3 | 1 | **3** | Visual test chọn lọc. |
| Search debounce gọi API quá nhiều | 3 | 4 | 2 | **24** | Unit virtual time + one screen UI test. |
| Notification permission bị từ chối làm crash | 4 | 3 | 4 | **48** | Unit policy + instrumented version matrix. |

**Kiểm tra phép nhân:** 5×3×5=75; 5×3×4=60; 1×3×1=3; 3×4×2=24; 4×3×4=48. Đây là dữ liệu giả định; không dùng điểm này thay review thực tế hay chấp nhận lỗi privacy chỉ vì “xác suất thấp”.

### 28.2. Nguyên tắc ưu tiên

- Lỗi mất dữ liệu/authorization → test nhiều tầng, không chỉ unit.
- Logic nhiều nhánh/biên → unit rộng.
- Hợp đồng Room/network/WorkManager → integration bắt buộc ở nhánh quan trọng.
- Hành trình kiếm tiền/sử dụng cốt lõi → ít E2E ổn định, test thật.
- UI trang trí ít rủi ro → có thể dùng screenshot/regression chọn lọc.
- Thời gian chạy tăng → cải thiện phân tầng, không xóa test bắt lỗi quan trọng.

## 29. Chống test flaky và test phụ thuộc lẫn nhau

Một test chỉ PASS khi chạy một mình nhưng FAIL khi chạy cả suite không phải bằng chứng đáng tin. Cần điều tra **shared state, timing, network, DB, device và concurrency**.

### 29.1. Các nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Test VM đôi khi chưa có state Saved. | Dùng `delay/sleep` để chờ coroutine. | `runTest`/`advanceUntilIdle`/deferred fake. |
| Test Room B thấy note của A. | DB dùng chung không dọn. | DB test riêng, close trong `finally`. |
| E2E đầu tiên PASS, test thứ hai FAIL. | Session/login từ ca trước còn. | Fixture reset mỗi test; không phụ thuộc thứ tự. |
| MockWebServer đôi khi trả nhầm response. | Queue dùng chung giữa tests. | Server riêng, reset enqueue và assert request. |
| Test WorkManager chạy trùng. | Work DB/test init tồn tại qua suite. | Setup/teardown theo docs, isolate unique work. |
| Compose test không tìm được node. | Semantics merge/recomposition hoặc matcher không ổn định. | Chọn matcher semantic và test idle đúng. |
| Emulator bật keyboard che nút. | Điều kiện input method/device khác nhau. | Setup IME, keyboard action, test ở kích thước chuẩn. |
| Kết quả API lúc test luôn timeout. | Network production không ổn định. | HTTP test server/hạ tầng staging theo mục tiêu. |
| Test phụ thuộc `System.currentTimeMillis`. | Clock/zone biến đổi. | Inject `TimeSource` cố định. |
| Screenshot lệch font. | Khác OS/density/theme/font scale. | Cố định môi trường baseline. |
| Test process death dùng `pm clear`. | App data bị xóa. | Tách reopen/process kill khỏi clear data. |
| Retry hứa chạy sau đúng 30 giây. | OS scheduler/Doze không chính xác. | Test policy với fake timer; E2E chỉ assert eventual bounded. |

### 29.2. Ba nguyên tắc về isolation

1. **Arrange:** Tạo DB/HTTP/session/clock theo test; không trông đợi state của test khác.
2. **Act:** Chỉ một kịch bản rõ; không chạy các thao tác production nguy hiểm trong test.
3. **Assert + Cleanup:** Đo đầu ra thực và đóng resources trong `finally`/rule; không bỏ qua lỗi hay dọn sai database người dùng.

### 29.3. Không làm “retry test tới khi xanh” thành giải pháp

Một test flaky bị retry trong CI có thể giúp giảm blocking tạm thời khi điều tra, nhưng không phải sửa nguyên nhân. Báo cáo cần phân biệt **PASS lần đầu**, **PASS sau retry** và **FAIL**; nếu flakiness cao phải có owner và công việc khắc phục. Một test đã bị bỏ qua/quarantine không được tính là bằng chứng bảo đảm chất lượng.

## 30. Android Test Orchestrator và cô lập môi trường

Android Test Orchestrator có thể chạy mỗi instrumented test trong một invocation riêng và tùy chọn clear package data giữa các test để giảm shared state. Đây là **công cụ hỗ trợ isolation**, không biến test kém thiết kế thành deterministic.

### 30.1. Khi hữu ích

- Test UI/instrumentation để lại static globals, process state hoặc database.
- Một test làm chết process khiến test kế tiếp chịu ảnh hưởng.
- Suite có các fixture auth/DB khác nhau cần isolation rõ.
- CI device tests khó debug do phụ thuộc thứ tự.

### 30.2. Cần cẩn thận

- `clearPackageData=true` chạy giữa **các ca test** nhằm cô lập; nó **xóa app data trong test app**, không phải mô phỏng process death giữ dữ liệu.
- Không chạy công cụ xóa dữ liệu lên **app người dùng thật** hoặc thiết bị đang chứa note không được phép xóa.
- Chi phí khởi tạo mỗi test tăng.
- Nếu test cần kiểm chứng dữ liệu tồn tại qua reopen/process death, không clear package data **giữa các bước của cùng một ca**.
- Orchestrator không chứng minh backend production hoạt động.

## 31. Thiết kế pipeline CI nhiều tầng

Một pipeline thực dụng tách **phản hồi nhanh** khỏi **kiểm tra tích hợp/thiết bị** và **release candidate**:

```mermaid
flowchart TD
    C["Commit / Pull Request"] --> L["Lint / static checks"]
    L --> U["JVM Unit tests"]
    U --> B["Build test APK + app"]
    B --> I["Room/Repository integration"]
    I --> S["Compose screen + Navigation smoke"]
    S --> P{"PR gate đạt?"}
    P -- Có --> M["Merge / Nightly device matrix"]
    P -- Không --> R["Sửa và chạy lại"]
    M --> E["Offline/Auth/WorkManager E2E"]
    E --> X["Performance + a11y + security checks"]
    X --> RC["Release candidate / Play internal track"]
```

### 31.1. PR gate — nhanh, ổn định, bắt lỗi sớm

Có thể chạy:

- Build và static analysis.
- Domain unit tests (validation, auth, sync policies).
- ViewModel tests với fake/test scheduler.
- Repository integration nhanh được hỗ trợ.
- Một số Compose screen tests hoặc navigation smoke khi hạ tầng device CI đủ tin cậy.

Không đợi toàn bộ device farm E2E mấy chục phút để phản hồi một lỗi `trim` đơn giản.

### 31.2. Nightly/merge gate — tích hợp và thiết bị

- Room DAO/instrumented và migration.
- HTTP/Room/WorkManager integration.
- Compose UI và navigation trên phiên bản Android đại diện.
- Permission, notifications/widgets/BLE khi có thiết bị/harness.
- Offline, logout, process restart.
- Chẩn đoán flaky/race theo lịch.

### 31.3. Release candidate — bối cảnh gần production hơn

- E2E một số user journeys quan trọng trên Android API/device sizes đại diện.
- Macrobenchmark startup/scroll, Baseline Profiles nếu có.
- Accessibility/screenshot/performance/compatibility.
- Kiểm tra release signing, versionCode, manifest permission, target policy và Play pre-launch reports nếu quy trình có sử dụng.
- Manual exploratory testing cho tình huống khó tự động hóa (Bluetooth hardware, quyền hệ thống, OEM launchers).
- Quan sát crash/ANR và rollback/monitoring plan sau khi phát hành.

Không cho rằng app “đã phát hành Google Play” chỉ vì suite local PASS; publishing là quy trình riêng.


## 32. Coverage, test confidence và báo cáo kết quả

**Code coverage** đo đoạn mã được thực thi bởi test theo công cụ đo. Nó **không** chứng minh assertions đủ mạnh, data leak không tồn tại hoặc một E2E đã chạy thành công.

### 32.1. Đọc coverage đúng

| Tín hiệu | Có ích cho | Không thể suy ra |
| --- | --- | --- |
| Line coverage | Phát hiện code chưa bao giờ được chạy. | Branch biên/SQL query đúng. |
| Branch coverage | Xác định nhánh điều kiện chưa có test. | Integration với Room/server hoạt động. |
| Mutation score | Kiểm tra test phát hiện thay đổi logic sai có chủ đích. | Platform permission/launcher thật hoàn toàn đúng. |
| Unit suite PASS | Logic và fake contract được kiểm tra. | E2E offline/restart có dữ liệu bền vững. |
| Android instrumented suite PASS | Các ranh giới Android đã chọn chạy đúng trên device test. | Mọi OEM/OS hoặc server production đều đúng. |
| E2E suite PASS | Hành trình cụ thể đã quan sát qua nhiều lớp. | Tất cả biến thể edge cases không được thử. |
| Flaky rate | Độ ổn định môi trường và test. | Độ nghiêm trọng của bug bị lọt. |
| Performance benchmark | Độ trễ/khung hình theo điều kiện đo. | Không có lỗi auth hoặc mất dữ liệu. |

### 32.2. Đừng tối ưu con số rồi mất ranh giới quan trọng

Một dự án có coverage 95% nhưng mọi `NoteDao` đều mock có thể **không hề phát hiện SQL quên accountId**. Một dự án có 60% coverage nhưng đã test account isolation/Room migration/offline E2E cốt lõi có thể đem lại nhiều bảo vệ hơn cho một lỗi nghiêm trọng cụ thể. **Cả hai vẫn có khoảng trống**: dùng coverage để chỉ đường bổ sung, không tự đưa ra chứng nhận chất lượng.

### 32.3. Lưu bằng chứng kiểm thử

Một test report nên ghi:

- Build commit/branch/variant.
- Ngày chạy và CI job.
- Android OS/targetSdk/thiết bị/emulator khi liên quan.
- Backend là fake, staging hay production-like.
- Database là fake, Room in-memory hay Room file-backed.
- Test cases PASS, FAIL, SKIPPED/NOT RUN.
- Flaky/retry/quarantine được ghi tách biệt.
- Log redacted, screenshot không có dữ liệu nhạy cảm.
- Danh sách bug hoặc rủi ro còn mở.

“Không thấy crash trong 5 phút” không thay báo cáo ranh giới và assertions.

## 33. Ma trận chọn ranh giới cho 40 tình huống

Bảng dùng **một cấp ưu tiên** cho mỗi trường hợp. Cấp khác có thể bổ sung nếu rủi ro cao; bảng không có nghĩa chỉ được phép một test. Các tình huống **độc lập**, trừ khi mô tả một hành trình nhiều bước ngay trong dòng đó.

| Mã | Tình huống cần bắt lỗi | Mức ưu tiên | Bằng chứng cần |
| --- | --- | --- | --- |
| **TS-01** | Title trống sau trim vẫn được lưu. | **Unit** | `validateDraft("  ")` trả BLANK_TITLE. |
| **TS-02** | Title dài 121 ký tự được chấp nhận sai policy 120. | **Unit** | Test biên 120/121. |
| **TS-03** | Chuỗi Unicode được đếm sai theo chính sách riêng. | **Unit** | Định nghĩa policy codepoint/grapheme rồi test. |
| **TS-04** | ViewModel gọi repository dù validation fail. | **Unit ViewModel** | Fake writer calls rỗng. |
| **TS-05** | Double-tap Save tạo hai lệnh trong state Saving. | **Unit ViewModel** | Deferred fake, calls đúng một lần. |
| **TS-06** | Saving không xuất hiện trước Saved. | **Unit ViewModel** | Test coroutine scheduler/Flow. |
| **TS-07** | Debounce search phát 3 query thay vì query cuối. | **Unit Flow** | Virtual time, assert emissions. |
| **TS-08** | HTTP 503 bị policy coi là success. | **Unit** | `decideSyncResponse(503)` = retry. |
| **TS-09** | HTTP 401 bị policy coi là retry vô hạn. | **Unit** | Reauth theo API contract. |
| **TS-10** | JSON field sai khiến client không parse response. | **Integration HTTP** | Fake server + production parser. |
| **TS-11** | Repository lưu note mà không đánh dấu pending. | **Integration Room** | DB row `pendingSync=true`. |
| **TS-12** | SQL query note bỏ `WHERE accountId`. | **Integration Room** | Account A không thấy B. |
| **TS-13** | Update note A cũng sửa note B cùng ID. | **Integration Room** | Composite key/owner scope đúng. |
| **TS-14** | DAO `Flow` không emit khi record đổi. | **Integration Room Flow** | Collect rồi update Room, assert emission. |
| **TS-15** | Transaction lưu hai bảng bị commit một nửa. | **Integration Room** | Gây lỗi giữa transaction, assert rollback. |
| **TS-16** | Room DB bị mất dữ liệu sau reopen. | **Integration file-backed** | Đóng/mở cùng DB file, note còn. |
| **TS-17** | Migration xóa body/pendingSync cũ. | **Migration integration** | Schema cũ → mới, assert data giữ nguyên. |
| **TS-18** | Server ACK bị map thành failure. | **Integration HTTP** | Fake 2xx, repository state đúng. |
| **TS-19** | Server 503 làm xóa note cục bộ. | **Integration Room + HTTP** | Note còn pending sau 503. |
| **TS-20** | Retry upload tạo note server trùng. | **Integration HTTP/contract** | Idempotency key và request/response assertions. |
| **TS-21** | User A logout, worker cũ dùng token B. | **Integration auth + E2E** | Không request/Room update chéo account. |
| **TS-22** | Worker mapping retry sai. | **Worker implementation** | Result.retry/failure/success đúng. |
| **TS-23** | Work không có network constraint. | **WorkManager integration** | WorkRequest/constraints đúng. |
| **TS-24** | Unique work bị enqueue quá nhiều. | **WorkManager integration** | Số WorkInfo/request theo policy. |
| **TS-25** | UI không hiện lỗi title. | **Compose component** | Semantics error text. |
| **TS-26** | Nút Save còn bấm khi Saving. | **Compose component** | `assertIsNotEnabled` khi saving. |
| **TS-27** | Gõ text nhưng callback nhận chuỗi cũ. | **Compose component** | Capture title/body sau click. |
| **TS-28** | Navigation list → detail mang sai noteId. | **Navigation integration** | Route và destination ID đúng. |
| **TS-29** | Back sau logout quay lại body A. | **E2E security flow** | Không render A sau login B. |
| **TS-30** | Offline save chỉ thành công khi có Wi-Fi. | **E2E offline** | Tắt mạng, Room commit và reopen được. |
| **TS-31** | Process death làm mất note đã commit. | **E2E/persistence** | Restart app, Room file còn. |
| **TS-32** | Recomposition gây gọi Save lặp. | **Compose component** | Không có side effect ngoài event. |
| **TS-33** | `rememberSaveable` không restore title. | **Compose state restoration** | `StateRestorationTester`. |
| **TS-34** | Notification permission denied gây crash. | **Android instrumented** | Runtime dialog/denied path an toàn. |
| **TS-35** | Notification A mở note B vì token collision. | **Android E2E** | Hai notification click đúng ID. |
| **TS-36** | FileProvider share URI ngoài scope. | **Integration permission** | Không cấp grant trái policy. |
| **TS-37** | Glance widget không refresh sau Room commit. | **Widget E2E** | Launcher hiện title mới. |
| **TS-38** | BLE callback cũ làm link mới Ready. | **Unit reducer + device** | Attempt stale bị bỏ; integration trên BLE thật. |
| **TS-39** | TalkBack không đọc được nhãn nút Save. | **Accessibility** | Semantics + kiểm thử công cụ hỗ trợ. |
| **TS-40** | Startup/scroll bị giật sau release. | **Macrobenchmark** | Startup/frame metrics trên device target. |

### 33.1. Cách đọc “mức ưu tiên”

Ví dụ TS-30 chủ yếu là **E2E offline**, nhưng vẫn có unit và Room integration hỗ trợ. Không phải vì “ưu tiên E2E” mà bỏ Unit Validation, hoặc vì E2E xanh mà không kiểm tra retry policy.

### 33.2. Thử đảo câu hỏi

Với mỗi dòng, hãy hỏi:

> “Nếu thay dependency thật bằng fake, lỗi này có còn khả năng được phát hiện không?”

- TS-12: Mock DAO tự lọc theo account → **không phát hiện SQL sai**; phải có Room thật.
- TS-23: Mock `Worker.doWork` thành công → **không phát hiện constraints sai**; cần WorkRequest/WorkManager test.
- TS-27: Pure validation test → **không phát hiện Compose callback giữ state cũ**; cần UI test.
- TS-31: In-memory DB → **không chứng minh dữ liệu còn trên đĩa**; cần file-backed/reopen.
- TS-38: Reducer fake chứng minh race policy, nhưng muốn biết OEM GATT callback thật có cùng thứ tự/cleanup → thêm device integration.

## 34. Bài thực hành: tự chọn 12 ranh giới kiểm thử

Bạn nhận yêu cầu release tính năng **“Tạo và đồng bộ ghi chú khi mất mạng”** của ứng dụng Kotlin/Compose/Room/WorkManager. Team chỉ có một ngày để xây test tự động mới, không thể chạy 100 E2E. Hãy ưu tiên nơi đáng kiểm chứng nhất.

### 34.1. Dữ liệu fixture

| Dữ kiện | Giá trị giả định |
| --- | --- |
| Account A | `user-a`. |
| Account B | `user-b`. |
| Note A1 | `note-a-001`, title `Kế hoạch tuần`, owner A. |
| Note B1 | `note-b-001`, title `Sổ tay riêng B`, owner B. |
| Draft hợp lệ | Title `Kế hoạch tuần`, body `Mục tiêu tuần này`. |
| Draft không hợp lệ | Title ba khoảng trắng `"   "`. |
| Timestamp fake | `2026-01-15T10:00:00Z`. |
| Network | Giả lập Online/Offline riêng từng test. |
| Server ACK | HTTP 200 với note ID đã chấp nhận. |
| Server transient error | HTTP 503. |
| Conflict | HTTP 409. |
| Auth expired | HTTP 401. |
| Data persistence | Room DB test, có riêng in-memory và file-backed. |

Các ca test **độc lập** trừ khi bước nối được ghi trong cùng một ca. Không lấy user B đăng nhập từ case trước làm fixture ẩn của case sau.

### 34.2. Danh sách 12 nhiệm vụ

**A1 — Validation:** Khi title chỉ có khoảng trắng, hệ thống từ chối trước khi gọi writer.

**A2 — ViewModel:** Khi user bấm Save hợp lệ, state chuyển Saving rồi SavedLocally; writer chỉ gọi một lần dù user double-tap.

**A3 — Room:** Lưu note A1 và B1; query account A chỉ trả A1.

**A4 — Persistence:** Sau đóng/mở database file, note A1 còn title/body/pendingSync ban đầu.

**A5 — HTTP:** Server trả 503; app giữ A1 pending và không đánh dấu synced.

**A6 — WorkManager:** Việc đồng bộ được enqueue với network constraint, không tạo duplicate work theo unique work policy.

**A7 — Compose UI:** Khi state Saving, nút Save disable và hiện “Đang lưu”.

**A8 — Navigation:** Chạm note A1 trong danh sách phải mở đúng route/note ID.

**A9 — Offline:** Tắt mạng, nhập và lưu note A1 từ giao diện, đóng/mở ứng dụng vẫn xem được nội dung.

**A10 — Security:** A logout, B login, Back/deep link không xem được note A1.

**A11 — Release:** Một migration từ schema trước sang schema mới giữ note A1 và cờ pendingSync.

**A12 — Quality:** Đo startup performance trên một thiết bị đại diện và kiểm tra TalkBack có đọc nhãn “Lưu” đúng.

### 34.3. Phiếu thiết kế để người học điền

| Case | Ranh giới chính | Dependency thật | Dependency fake | Assertion quyết định | Có cần bổ sung mức khác? |
| --- | --- | --- | --- | --- | --- |
| A1 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A2 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A3 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A4 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A5 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A6 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A7 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A8 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A9 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A10 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A11 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| A12 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |

### 34.4. Phân bổ CI trong một ngày

Giả định team có:

- 1 pipeline JVM local và 1 emulator Android API phù hợp.
- 1 thiết bị Android thật cho kiểm thử E2E quan trọng.
- 1 HTTP fake server, không có staging backend riêng.
- Có Room schema xuất từ phiên bản cũ để test migration.
- Chưa có benchmark baseline và chưa có automation đầy đủ cho TalkBack.

Hãy đề xuất:

1. Các test bắt buộc trong PR gate.
2. Các test chạy nightly/release.
3. Các test chỉ có thể chạy manual hôm nay, ghi NOT RUN/Manual nếu chưa có bằng chứng.
4. Một cách đo flakiness trước khi tin kết quả.
5. Một rủi ro sản phẩm còn chưa được bao phủ.

**Đừng báo “A12 PASS” nếu chưa đo startup hoặc kiểm TalkBack thật.** Nếu chưa có thiết bị/fixture, ghi rõ môi trường còn thiếu.

### 34.5. Checklist nghiệm thu

| Điều kiện | Cần bằng chứng |
| --- | --- |
| Validation và ViewModel state | JVM tests PASS với fake xác định. |
| Room account isolation | DAO SQL test trên DB thật. |
| Local persistence | DB file-backed reopen. |
| HTTP error handling | Mock server + Room pending state. |
| WorkManager constraints | Test driver/WorkRequest assertions. |
| Compose editor | Semantics/callback/saving disabled. |
| Navigation route | Click và route/note ID đúng. |
| Offline save | E2E offline có Room readback. |
| Logout privacy | B không thấy A sau Back/deep link. |
| Migration | Schema cũ → mới, dữ liệu giữ nguyên. |
| Performance | Kết quả benchmark đo thực, không bịa SLA. |
| Accessibility | Semantics + trải nghiệm TalkBack thực tế. |
| Test isolation | Mỗi ca có fixture/cleanup riêng. |
| Report | PASS, FAIL, NOT RUN riêng; không tự nhận đã chạy. |

## 35. Gợi ý lời giải và đối chiếu

Bảng sau là **phương án tham khảo**; nhiều lựa chọn khác vẫn đúng nếu nêu rõ SUT/dependencies/assertions.

| Case | Ranh giới khuyến nghị | Assertion quan trọng | Bổ sung nếu rủi ro cao |
| --- | --- | --- | --- |
| **A1** | Unit `validateDraft`/ViewModel | Blank → ValidationFailed, writer không gọi. | Screen UI test một ca lỗi. |
| **A2** | Unit ViewModel + fake/deferred | Saving → Saved, một writer call. | E2E double-tap trên thiết bị nếu bug xảy ra thực. |
| **A3** | Integration Room DAO | A thấy A1, không thấy B1. | Auth E2E A→B. |
| **A4** | Integration file-backed Room | Note A1 còn sau reopen. | E2E app restart. |
| **A5** | Integration Room + HTTP fake | 503 → pending vẫn true, note không mất. | Sync WorkManager test. |
| **A6** | WorkManager integration | Constraints/unique work đúng. | Device offline/online E2E. |
| **A7** | Compose component UI | Save disabled, “Đang lưu”. | ViewModel test phát Saving. |
| **A8** | Navigation integration | Route mang A1, back stack đúng. | E2E deep link/notification khi có. |
| **A9** | E2E offline | UI lưu Room; reopen vẫn có body. | Room file-backed test. |
| **A10** | E2E security flow | B không đọc được A. | Unit access + Room owner filter. |
| **A11** | Room migration integration | Schema validate, A1/pending giữ nguyên. | Một lần E2E nâng APK nếu app đã phát hành. |
| **A12** | Macrobenchmark + accessibility review | Startup metrics thực; TalkBack đọc nhãn. | Baseline/profile/per-device matrix. |

### 35.1. Cách chọn PR gate hợp lý

Đưa A1, A2 vào JVM unit ngay; A3/A5/A6/A7/A8/A11 vào CI test có điều kiện hạ tầng; A9/A10 là hai E2E cần ưu tiên cho release do mất dữ liệu và quyền riêng tư. A4 có thể ở integration suite nhanh hơn E2E. A12 đòi môi trường đo và accessibility QA riêng.

Nếu device CI không ổn định trong một ngày, có thể tách test instrumented quan trọng sang nightly, nhưng **phải ghi rõ rủi ro trước release**; không nói “đã kiểm chứng” nếu chưa chạy.

### 35.2. Khi mock quá nhiều

Nếu A3 dùng fake dao, A5 dùng fake writer luôn trả đúng pending, A6 gọi trực tiếp `doWork` và A9 chỉ hiển thị một fake note trong Compose, bạn đã làm biến mất **chính những hợp đồng dễ sai**:

- SQL account scope.
- Persistence sau HTTP fail.
- Scheduling constraints.
- Dữ liệu còn qua restart.

Hãy thay fake bằng implementation thật tại đúng ranh giới cần kiểm chứng.

### 35.3. Tại sao một test lớn không đủ?

E2E A9 thành công với một note hợp lệ, nhưng vẫn có thể không phát hiện:

- Title vượt 120 ký tự.
- Query owner sai chỉ khi hai account trùng ID.
- HTTP 503 làm mất pending.
- WorkManager unique work double enqueue.
- Migration từ version cũ có dữ liệu đã archived.

Những nhánh này cần unit/integration được sắp đúng tầng, không mở rộng E2E vô hạn.

## 36. Câu hỏi tự kiểm tra

1. Vì sao đường dẫn `src/test` không tự quyết định test là unit?
2. Integration test có thể chạy JVM không?
3. Unit test có thể cần Android runtime không?
4. SUT là gì?
5. Fake khác implementation thật và mock ở điểm nào?
6. Nếu chỉ kiểm tra fake DAO, có phát hiện được SQL thiếu `accountId` không?
7. Khi nào nên chọn Room in-memory?
8. Khi nào cần Room file-backed?
9. Vì sao migration test không chỉ assert schema?
10. Một unit test `validateDraft` chưa kiểm tra được gì ở UI?
11. Vì sao ViewModel unit test cần Main test dispatcher?
12. Làm cách nào kiểm tra state Saving mà không sleep?
13. `StateFlow` có bảo đảm mọi trạng thái trung gian đều hiển thị không?
14. Virtual time giúp gì cho debounce?
15. Khi server 503, một E2E có cần gọi server production để chứng minh policy không?
16. HTTP fake integration chứng minh điều gì?
17. Vì sao một Worker unit test không chứng minh network constraint?
18. `TestDriver` có bảo đảm OS scheduler production chạy đúng thời điểm không?
19. Compose screen test khác Navigation integration thế nào?
20. Vì sao cần callbacks thay vì đưa `NavController` trực tiếp vào mọi composable?
21. Test `StateRestorationTester` có mô phỏng Android process death đầy đủ không?
22. `Room.inMemoryDatabaseBuilder` có kiểm tra persistence qua reopen không?
23. Vì sao không dùng `pm clear` để kiểm tra process death giữ dữ liệu?
24. Lỗi account A hiện trong phiên B cần test ở mấy tầng?
25. E2E có thể dùng backend test/fake không?
26. Nếu có, cần ghi gì trong báo cáo?
27. Có cần chạy 100 E2E cho 100 input validation không?
28. Vì sao coverage 95% chưa đủ nói app an toàn?
29. Flaky test PASS sau retry có được tính như PASS chắc chắn không?
30. Android Test Orchestrator giải quyết vấn đề gì?
31. Screenshot test có chứng minh Room lưu thành công không?
32. Macrobenchmark thuộc functional unit test không?
33. TalkBack có được chứng minh chỉ bằng screenshot không?
34. Những biến số nào cần cố định khi test logic thời gian?
35. Khi user logout giữa HTTP request, cần assert những gì?
36. Khi có hai note cùng ID thuộc hai account, nên test DAO thế nào?
37. Khi app offline, kiểm tra “đã lưu local” bằng oracle nào?
38. Test WorkManager cho retry có nên đợi đồng hồ thật nhiều phút không?
39. Một ma trận OS/device nên chọn theo điều gì?
40. Báo cáo trung thực phải ghi gì cho ca chưa chạy?

### 36.1. Đáp án gợi ý

1. Đó là môi trường chạy; phạm vi thực của SUT mới xác định loại test.
2. Có, nếu các thành phần được kết hợp chạy trên JVM.
3. Có, unit vẫn có thể chạy instrumented khi cần Android framework.
4. Subject/System Under Test: đối tượng/hành vi đang kiểm chứng.
5. Fake triển khai có kiểm soát; mock thường kiểm tra tương tác; real chạy implementation thật.
6. Không, cần Room SQL thực.
7. Kiểm DAO/constraints/Flow trong một DB tạm.
8. Kiểm dữ liệu còn sau đóng/mở và các yếu tố storage.
9. Schema hợp lệ chưa bảo đảm note ID/body/pending giữ nguyên.
10. UI display, repository call, Room, sync, navigation.
11. Để chạy `viewModelScope` và điều khiển coroutine trong JVM.
12. Deferred fake + test scheduler.
13. Không, có cơ chế conflation và scheduling.
14. Cho phép mô phỏng thời gian mà không sleep thật.
15. Không, có thể dùng pure policy test và HTTP fake; E2E production là một mục tiêu khác.
16. Adapter HTTP/JSON/repository xử lý response giả đúng contract.
17. Scheduling và constraints thuộc WorkManager thực.
18. Không; test mode khác OS scheduler thật.
19. Screen render/callback vs route/back stack qua Navigation.
20. Để composable test riêng và tách tầng điều hướng.
21. Không, chỉ state restoration trong phạm vi Compose.
22. Không, cần DB file.
23. `pm clear` xóa dữ liệu app.
24. Unit auth, Room integration và E2E privacy theo rủi ro.
25. Có, miễn báo rõ thành phần fake/staging.
26. SUT, môi trường, backend giả, assertions và giới hạn.
27. Không, phủ validation bằng unit và một số UX đại diện.
28. Không đo assertion strength/integration/data access thật.
29. Không nên đồng nhất; ghi retry/flaky riêng và sửa nguyên nhân.
30. Cô lập instrumented tests, có thể clear state giữa tests.
31. Không; nó chỉ nhìn UI.
32. Không, là performance đo trên thiết bị.
33. Không; cần semantics và kiểm thử công cụ hỗ trợ.
34. Clock/timezone/ID/test dispatcher và fixtures.
35. Credentials/account/Room/HTTP side effects đúng owner, không leak.
36. Test composite key và WHERE accountId trong query/update/delete.
37. Đọc Room row sau commit và sau reopen nếu yêu cầu.
38. Không, dùng virtual time/TestDriver theo tầng.
39. API, target, OEM, kích thước, permission và rủi ro production.
40. NOT RUN/SKIPPED, lý do và bước cần để chạy.

## 37. Ghi nhớ và tài liệu chính thức

- **Chọn ranh giới theo nguồn lỗi và mức tin cậy cần thiết**, không chỉ theo tên thư mục test.
- **Unit:** logic Kotlin, ViewModel/state, clock/ID/dispatcher fake; nhiều trường hợp biên, nhanh và deterministic.
- **Integration:** giữ implementation thật của ranh giới dễ sai như Room SQL, HTTP parser, repository, WorkManager scheduling hoặc Android permission.
- **Compose UI component:** kiểm tra semantics, state và callbacks của màn hình. Nó không chứng minh dữ liệu đã commit Room.
- **Navigation/user flow:** kiểm tra route/back stack và hành vi qua nhiều màn hình.
- **E2E:** bảo đảm hành trình cốt lõi như offline save → reopen → sync, và logout A → login B → không lộ note A.
- **WorkManager test logic khác test scheduling**, cũng khác OS background behavior thật.
- **Room in-memory khác persistence/migration**; dùng đúng loại test để xác nhận dữ liệu bền vững.
- **Fake phải đúng ranh giới**, không thay thế chính implementation cần kiểm thử.
- **Không dùng `Thread.sleep` để sửa flaky tests**; kiểm soát dispatcher/clock/HTTP/DB fixtures.
- **Bảo mật, accessibility, performance, compatibility** là mục tiêu kiểm thử có thể cần nhiều cấp khác nhau.
- **Coverage là tín hiệu, không phải chứng nhận**. Một test PASS chỉ có giá trị trong đúng phạm vi và môi trường nó đã thực sự chạy.
- **Không tự công bố PASS, không suy từ code hoặc preview**. Ghi rõ FAIL/SKIPPED/NOT RUN và những điều còn chưa được chứng minh.

### Tài liệu tham khảo chính thức

- [Android Developers — Fundamentals of testing Android apps](https://developer.android.com/training/testing/fundamentals).
- [Android Developers — What to test in Android](https://developer.android.com/training/testing/fundamentals/what-to-test).
- [Android Developers — Testing strategies](https://developer.android.com/training/testing/fundamentals/strategies).
- [Android Developers — Build local unit tests](https://developer.android.com/training/testing/local-tests).
- [Android Developers — Build instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing).
- [Android Developers — Compose testing common patterns](https://developer.android.com/develop/ui/compose/testing/common-patterns).
- [Android Developers — Compose testing v2 migration](https://developer.android.com/develop/ui/compose/testing/migrate-v2).
- [Android Developers — Test Compose navigation](https://developer.android.com/guide/navigation/testing/compose).
- [Android Developers — Test and debug Room databases](https://developer.android.com/training/data-storage/room/testing-db).
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- [Android Developers — Android data layer and testing](https://developer.android.com/topic/architecture/data-layer).
- [Android Developers — Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl).
- [Android Developers — WorkManager integration testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- [Android Developers — WorkManager testing API](https://developer.android.com/reference/kotlin/androidx/work/testing/package-summary).
- [Android Developers — Android Test Orchestrator/Runner](https://developer.android.com/training/testing/instrumented-tests/androidx-test-libraries/runner).
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — Jetpack Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility).
- [Kotlin Coroutines — Test guide](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/).
