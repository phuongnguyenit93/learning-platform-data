# Tìm và thao tác phần tử Compose qua semantics

> **Chương:** Kiểm thử giao diện  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình qua ViewModel và luồng dữ liệu, lưu trữ Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Bạn đang viết kiểm thử cho ứng dụng ghi chú **NotePocket**. Màn danh sách được xây bằng `LazyColumn`, mỗi hàng có tiêu đề ghi chú, phần xem trước nội dung, nút đánh dấu yêu thích và hành động mở ghi chú. Người dùng còn có thể tìm kiếm, lưu thay đổi và xem trạng thái đồng bộ Room/WorkManager.

Trong một bài kiểm thử kiểu cũ, ta có thể nghĩ: “nhấn tọa độ x=280, y=490 rồi xem màn có đổi không”. Cách đó dễ hỏng khi thiết bị thay độ phân giải, cỡ chữ, ngôn ngữ, trạng thái thanh điều hướng hoặc khi danh sách cuộn. Với **Jetpack Compose UI Testing**, ta tương tác qua **semantics tree**: một cách diễn tả có cấu trúc về **ý nghĩa và hành động** mà các composable công bố cho hệ thống kiểm thử và hỗ trợ tiếp cận.

Ví dụ ý định kiểm thử được viết trực tiếp:

```kotlin
composeRule
    .onNodeWithTag("note_row_n1")
    .performClick()

composeRule
    .onNodeWithTag("notes_search")
    .performTextInput("Kotlin")

composeRule
    .onNodeWithText("Ôn Kotlin")
    .assertIsDisplayed()
```

Bài học giải thích vì sao những dòng này có thể tìm đúng phần tử; khi nào cần `useUnmergedTree = true`; cách chọn matcher không mơ hồ; cách kiểm thử `LazyColumn` chỉ dựng những hàng đang cần; và cách thử UI thay đổi bởi `StateFlow`, Room hoặc đồng bộ mà không lệ thuộc network/thời gian thực.

> **Phạm vi:** Bài mô tả Compose UI Test API của AndroidX Compose và dùng ví dụ tự chứa bằng Kotlin/JUnit4. Các phiên bản thư viện cụ thể cần được đồng bộ với **Compose BOM** đang dùng trong dự án; không trộn tùy ý version khác nhau. Các tệp Kotlin, Gradle và AndroidManifest được trình bày **bên trong Markdown để học**, không tự tạo hoặc sửa tệp dự án. Ví dụ NotePocket là dữ liệu giả và có thể chạy bằng fake state mà không đăng nhập thật hoặc cần backend.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **composition tree**, **layout tree**, **semantics tree** và view hierarchy truyền thống.
2. Đọc semantics properties như `Text`, `ContentDescription`, `TestTag`, `Role`, `StateDescription`, `ToggleableState` và các action.
3. Tìm phần tử qua `onNodeWithText()`, `onNodeWithTag()`, `onNodeWithContentDescription()` hoặc matcher ghép nhiều điều kiện.
4. Phân biệt **merged** và **unmerged semantics tree**, biết khi nào `useUnmergedTree = true` giải quyết được một node bị gộp.
5. Hiểu rằng `clearAndSetSemantics` có thể **xóa semantics của con**, nên unmerged tree cũng không luôn tìm lại được.
6. Tương tác đúng bằng `performClick()`, `performTextInput()`, `performTextReplacement()`, `performScrollToIndex()` và những semantics actions liên quan.
7. Xác nhận kết quả với `assertExists()`, `assertIsDisplayed()`, `assertDoesNotExist()`, `assertIsEnabled()`, `assertIsOn()` và `assertCountEquals()`.
8. Dùng `testTag` có chủ đích, phân biệt nó với nhãn đọc bởi TalkBack và với ID của Android View.
9. Viết test hoàn chỉnh cho NotePocket: tìm kiếm, mở note đúng ID, chọn/bỏ yêu thích, trạng thái rỗng và cuộn danh sách dài.
10. Dùng `ComposeTestRule`/`createAndroidComposeRule`, hiểu JUnit instrumentation, idling và khi nào cần `waitUntil`.
11. Kiểm thử màn Room/Flow/WorkManager bằng dữ liệu giả và scheduler/clock có thể điều khiển; không dùng `Thread.sleep`.
12. Chẩn đoán lỗi “No node found” và “Multiple nodes found” bằng `printToLog()`, đúng cây semantics và matcher ổn định.
13. Duy trì accessibility cho người thật, không hy sinh `contentDescription`, `Role` hoặc hành động chỉ để test dễ qua.

## 1. Semantics là cầu nối giữa UI và hành vi kiểm thử

Một composable có thể được vẽ lên màn hình nhưng không nhất thiết có một **semantics node riêng**. Ví dụ `Spacer` thường chỉ tạo khoảng trống; một hình vẽ `Canvas` không tự mang nhãn hay hành động; `Text` thường đóng góp thuộc tính text, còn `Button` cung cấp vai trò và click action.

Hãy phân biệt:

| Cấu trúc | Miêu tả | Bài kiểm thử dùng gì? |
| --- | --- | --- |
| **Composition tree** | Các composable đã được gọi và quản lý bởi runtime Compose. | Không được tìm trực tiếp bằng tên hàm `NoteRow()`. |
| **Layout tree** | Node tham gia đo kích thước/vị trí và vẽ. | Dùng gián tiếp cho bounds, click, khả năng hiển thị. |
| **Semantics tree** | Ý nghĩa/hành vi được công bố: text, label, role, selected, click, scroll, test tag... | **Nguồn chính** của `onNode(...)` và `perform...()`. |
| **Android View hierarchy** | `View`/`ViewGroup` của hệ View truyền thống. | Espresso/ViewMatcher; khi trộn Compose, cần kiểm tra hai hệ phù hợp. |

Đường kiểm thử:

```mermaid
flowchart TD
    A["Composable: Text, Button, LazyColumn"] --> B["Modifier semantics + built-in semantics"]
    B --> C{"Semantics tree"}
    C --> D["Matcher: text/tag/role/state + quan hệ"]
    D --> E["SemanticsNodeInteraction"]
    E --> F["Assertion: exists/displayed/enabled"]
    E --> G["Action: click/text/scroll"]
    G --> H["UI state / event / ViewModel"]
    H --> A
```

Không cần truy cập `View.findViewById()` để nhấn `Button` Compose. Thay vào đó, bạn tìm node có semantics mô tả đúng thao tác. Đó cũng là lý do một test có thể vượt qua việc thay đổi kích thước màn hình nếu ý nghĩa và hành vi của phần tử vẫn như cũ.

### 1.1. Các loại semantics property thường gặp

| Property/action | Nơi thường xuất hiện | Cách dùng để kiểm thử |
| --- | --- | --- |
| `Text` | `Text("Ôn Kotlin")` | `onNodeWithText("Ôn Kotlin")`. |
| `EditableText`, `SetText` | `TextField`/`OutlinedTextField` | `performTextInput()`, `performTextReplacement()` và assert text. |
| `ContentDescription` | `Icon(..., contentDescription=...)`, icon-only button | `onNodeWithContentDescription(...)`. |
| `TestTag` | `Modifier.testTag("notes_search")` | `onNodeWithTag("notes_search")`. |
| `Role` | Nút, checkbox, switch, tab... | Dùng matcher `SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Button)` nếu cần. |
| `StateDescription` | Trạng thái đọc cho accessibility | Kiểm tra nhãn trạng thái, không thay logic state. |
| `ToggleableState` | Checkbox/switch | `assertIsOn()`, `assertIsOff()`, `performClick()`. |
| `Selected` | Tab/option đang chọn | `assertIsSelected()` / `assertIsNotSelected()` khi được hỗ trợ. |
| `OnClick` | `Button`, `Modifier.clickable` | `performClick()`; action semantics phải tồn tại. |
| `ScrollBy`, `ScrollToIndex` | Danh sách/vùng cuộn | `performScrollToIndex()` trên `LazyColumn` phù hợp. |
| `ProgressBarRangeInfo` | Progress indicator | Matcher/action phù hợp, không dựa vào màu. |
| `CollectionInfo` / `CollectionItemInfo` | Danh sách/ô lựa chọn | Phục vụ ngữ nghĩa tập hợp và một số hành vi accessibility. |

**Semantics không chỉ phục vụ kiểm thử.** Nhiều thuộc tính và action còn giúp các dịch vụ hỗ trợ tiếp cận, trong đó có TalkBack, hiểu UI. `Modifier.testTag` là móc kỹ thuật phục vụ test, **không phải** tên có ý nghĩa cho người dùng nghe bằng trình đọc màn hình.

### 1.2. Ví dụ: một nút có cả nhãn và hành động

```kotlin
@Composable
fun SaveButton(onSave: () -> Unit) {
    Button(
        onClick = onSave,
        modifier = Modifier.testTag("save_note")
    ) {
        Text("Lưu ghi chú")
    }
}
```

Trong semantics **merged** mặc định, `Button` là một node có thể click, thường tổng hợp text của `Text` con. Test có thể tìm theo nhãn hoặc tag:

```kotlin
composeRule.onNodeWithText("Lưu ghi chú")
    .assertIsEnabled()
    .performClick()

composeRule.onNodeWithTag("save_note")
    .assertHasClickAction()
```

Nếu sau này đổi nhãn sang ngôn ngữ khác, test dựa trên **text tiếng Việt cố định** có thể cần đổi. `testTag` mang định danh kỹ thuật ổn định hơn cho **hành động quan trọng**, trong khi nhãn tiếp tục được dịch cho người dùng.

## 2. Merged và unmerged semantics tree

Một nguyên nhân phổ biến khiến UI test không tìm thấy phần tử là: **node con đã bị gộp vào node cha có hành động**.

Ví dụ:

```kotlin
Row(
    modifier = Modifier
        .testTag("note_row_n1")
        .clickable { onOpenNote("n1") }
) {
    Column {
        Text("Ôn Kotlin")
        Text("Tìm hiểu StateFlow")
    }
}
```

`Modifier.clickable` tạo semantics click và thường gộp semantics của những con không có ranh giới semantics tương tác riêng. Điều này hợp lý cho người dùng TalkBack: cả hàng là một mục có thể kích hoạt với nội dung được đọc cùng nhau.

### 2.1. Hình dung hai cây

```text
Composition/layout (minh họa):
NoteRow
└── Row (clickable)
    └── Column
        ├── Text("Ôn Kotlin")
        └── Text("Tìm hiểu StateFlow")

Merged semantics tree (minh họa):
Node [TestTag=note_row_n1, OnClick,
      Text=["Ôn Kotlin", "Tìm hiểu StateFlow"]]

Unmerged semantics tree (minh họa):
Node [TestTag=note_row_n1, OnClick]
└── Column semantics (nếu có)
    ├── Node [Text="Ôn Kotlin"]
    └── Node [Text="Tìm hiểu StateFlow"]
```

Cấu trúc node chính xác phụ thuộc modifiers và phiên bản Compose; hãy dùng `printToLog` để xác nhận. Không dùng hình minh họa như một cam kết rằng mọi `Column` tự có một node.

### 2.2. Mặc định là merged tree

```kotlin
// Tìm node trên cây đã merge (mặc định).
composeRule.onNodeWithTag(
    "note_row_n1"
).assertExists()

// Chẩn đoán node Text riêng trong cây unmerged.
composeRule.onNodeWithText(
    "Ôn Kotlin",
    useUnmergedTree = true
).assertExists()
```

Lưu ý: `onNodeWithText("Ôn Kotlin")` trên merged tree **vẫn có thể tìm được** vì text được gộp vào cha. Nhưng matcher yêu cầu **quan hệ cha/con**, tag ở node nào, hoặc nhiều action trong cùng nhóm có thể cho kết quả rất khác ở hai cây.

### 2.3. Khi nào bật useUnmergedTree?

- Muốn kiểm tra **semantics của Text con** trước khi nó bị gộp vào hàng.
- Muốn kết hợp matcher `hasAnyAncestor(hasTestTag("note_row_n1"))` để chọn đúng một tiêu đề trong một hàng.
- Debug xem `Icon`/`Text` đã cung cấp semantics gì.
- Tìm phần tử bị gộp nhưng **chưa bị xóa** bởi `clearAndSetSemantics`.

```kotlin
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNode

composeRule.onNode(
    hasText("Ôn Kotlin") and
        hasAnyAncestor(hasTestTag("note_row_n1")),
    useUnmergedTree = true
).assertExists()
```

**Không tự động đặt `useUnmergedTree=true` cho mọi test.** Thử nghiệm theo merged tree phản ánh tương tác người dùng tốt hơn cho các control đã cung cấp semantics click/role hợp lệ. Dùng unmerged khi cần inspect chi tiết hoặc định danh con.

### 2.4. clearAndSetSemantics xóa semantics con

```kotlin
Row(
    modifier = Modifier
        .clearAndSetSemantics {
            contentDescription = "Ghi chú Ôn Kotlin"
        }
) {
    Text("Ôn Kotlin")
    Text("Tìm hiểu StateFlow")
}
```

`clearAndSetSemantics` thay đổi mạnh semantics của cả subtree. `Text` con có thể **không còn hiển thị trong semantics tree kể cả unmerged**, mặc dù chữ vẫn được vẽ. Đây có thể là chủ ý nếu thay bằng một mô tả có ý nghĩa hơn, nhưng dễ làm hỏng accessibility hoặc UI test khi lạm dụng.

Nếu cần một nhóm semantics cho cả hàng, trước tiên cân nhắc built-in clickable/role hoặc `Modifier.semantics(mergeDescendants = true)`. Không dùng `clearAndSetSemantics` chỉ để “dọn cây cho sạch” khi nó làm mất hành động con như nút yêu thích.

## 3. Tìm đúng node: text, content description, test tag và matcher ghép

Compose Test cung cấp các entrypoint như `onNode(...)`, `onAllNodes(...)`, `onNodeWithText(...)`, `onNodeWithTag(...)` và `onNodeWithContentDescription(...)`. Mỗi lệnh tìm kiếm là **truy vấn semantics**, không phải tìm tên composable.

### 3.1. Ba cách chọn phổ biến

```kotlin
// Có text được công bố trong semantics.
composeRule.onNodeWithText("Lưu ghi chú")
    .assertExists()

// Tag do app gắn chủ động bằng Modifier.testTag.
composeRule.onNodeWithTag("save_note")
    .assertExists()

// Mô tả accessibility, rất hữu ích cho icon-only button.
composeRule.onNodeWithContentDescription(
    "Đánh dấu yêu thích"
).assertExists()
```

Lựa chọn phụ thuộc mục tiêu kiểm thử:

| Locator | Tốt khi | Hạn chế |
| --- | --- | --- |
| `onNodeWithText("...")` | Muốn kiểm tra văn bản người dùng nhìn/đọc. | Dễ đổi khi bản dịch/copy thay, có thể trùng nhiều node. |
| `onNodeWithContentDescription("...")` | Icon không có text nhưng có nhãn cho TalkBack. | Cần nội dung mô tả đúng và có thể bản địa hóa. |
| `onNodeWithTag("...")` | Control có vai trò kỹ thuật ổn định: tìm kiếm, nút lưu, hàng theo ID. | Tag không tự kiểm thử accessibility và có thể bị ẩn bởi semantics merging/clearing. |
| `onNode(hasText(...) and ...)` | Muốn phối hợp text, vai trò, khả năng click, ancestor/descendant. | Cần hiểu merged/unmerged tree để tránh nhầm node. |
| `onAllNodes(...)` | Muốn đếm/tương tác tập node theo đúng quy tắc. | Với `LazyColumn` chỉ có những item đang được composed. |

**Một locator tốt** vừa đủ để chọn **đúng một phần tử**, ổn định khi giao diện thay đổi không liên quan và phản ánh ý định người dùng. Không dùng vị trí `[0]` chỉ để chữa lỗi trùng nếu có thể thêm ngữ cảnh.

### 3.2. Match text linh hoạt

```kotlin
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNode
import androidx.compose.ui.test.onNodeWithText

composeRule.onNodeWithText(
    "Ôn Kotlin",
    substring = false,
    ignoreCase = false
).assertExists()

composeRule.onNodeWithText(
    "Kotlin",
    substring = true,
    ignoreCase = true
).assertExists()

composeRule.onNode(
    hasText("Ôn Kotlin")
).assertExists()
```

`substring=true` có ích khi text thay đổi một phần nhưng làm test **kém chính xác** nếu nhiều ghi chú đều chứa “Kotlin”. `ignoreCase=true` giảm phụ thuộc chữ hoa/thường, nhưng không được tự động chọn cho mọi quy tắc nghiệp vụ khi phân biệt hoa/thường có ý nghĩa.

### 3.3. Ghép matcher bằng and, or, not

```kotlin
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNode

val saveButton = hasTestTag("save_note") and
    hasClickAction() and
    SemanticsMatcher.expectValue(
        SemanticsProperties.Role,
        Role.Button
    )

composeRule.onNode(saveButton)
    .assertIsEnabled()
    .performClick()

composeRule.onNode(
    hasText("Lưu ghi chú") or
        hasText("Save note")
).assertExists()
```

Cũng có thể dùng phép phủ định `!matcher` trong một truy vấn, nhưng nên giữ locator dễ hiểu. Khi test chỉ là “nhấn nút Lưu”, tag `save_note` và `assertHasClickAction()` thường đủ; thêm quá nhiều điều kiện có thể biến một thay đổi accessibility có ích thành test hỏng không cần thiết.

### 3.4. Chọn theo quan hệ cha/con

Hai ghi chú có thể cùng tiêu đề “Cuộc họp”. Thay vì nhấn nút yêu thích đầu tiên trong màn hình, dùng tag từ **ID ổn định**:

```kotlin
composeRule.onNodeWithTag(
    "favorite_n17"
).performClick()
```

Khi cần kiểm tra text thuộc **đúng row**, ta phối hợp điều kiện:

```kotlin
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNode

composeRule.onNode(
    hasText("Cuộc họp") and
        hasAnyAncestor(
            hasTestTag("note_row_n17")
        ),
    useUnmergedTree = true
).assertExists()
```

`hasAnyAncestor` chỉ match khi cả node con và ancestor đó **cùng tồn tại trong cây đang được truy vấn**. Nếu parent dùng `clearAndSetSemantics` xóa node con, bật `useUnmergedTree` không thể gọi lại text đã bị xóa. Nếu matcher không khớp, in cây trước khi đổi logic test.

### 3.5. “Multiple nodes found” là vấn đề định danh

Ví dụ có hai nút `Text("Xóa")`: một ở danh sách và một trong dialog xác nhận. Lệnh:

```kotlin
composeRule.onNodeWithText("Xóa")
    .performClick()
```

có thể không chọn được đúng **một** node. Giải pháp bền vững:

- Đặt `Modifier.testTag("confirm_delete")` cho nút xác nhận trong dialog.
- Hoặc scope theo subtree có tag/semantics riêng của dialog và nhãn nút.
- Kiểm tra `onAllNodesWithText("Xóa").assertCountEquals(...)` nếu mục tiêu là **đếm**.
- Chỉ dùng `onAllNodesWithText("Xóa")[0]` nếu **thứ tự chính là một phần của hợp đồng UI** đã được kiểm soát; tránh coi index là mẹo mặc định.

Nếu bạn thực sự cần chọn theo thứ tự danh sách, tốt nhất dùng ID hoặc thứ tự dữ liệu được fake cố định trước, rồi kiểm tra kết quả nghiệp vụ.

## 4. Các thao tác và assertion quan trọng

Semantics Test API tách **tìm node** và **thao tác/kiểm tra**. `onNodeWithTag(...)` trả một `SemanticsNodeInteraction`; việc click/text/scroll chỉ thành công nếu node có **semantics action phù hợp**, được hiển thị và có thể tương tác theo yêu cầu.

### 4.1. Click và trạng thái enable

```kotlin
composeRule.onNodeWithTag("save_note")
    .assertExists()
    .assertIsEnabled()
    .assertHasClickAction()
    .performClick()
```

`assertExists()` chỉ chứng minh node có trong semantics tree. Nó **không** đồng nghĩa phần tử có thể nhìn thấy hoặc click được. Một node có thể tồn tại ngoài vùng nhìn thấy, bị disable hoặc nằm sau một lớp phủ.

### 4.2. Nhập và thay thế text

```kotlin
composeRule.onNodeWithTag("notes_search")
    .performTextInput("Kotlin")

composeRule.onNodeWithTag("notes_search")
    .assertTextContains("Kotlin")

// Thay toàn bộ chuỗi hiện tại.
composeRule.onNodeWithTag("notes_search")
    .performTextReplacement("Compose")

composeRule.onNodeWithTag("notes_search")
    .assertTextEquals("Compose")
```

`performTextInput()` thường thêm ký tự vào vị trí con trỏ hiện tại; `performTextReplacement()` đặt nội dung mới, phù hợp khi muốn fixture sạch. Chúng đòi semantics text-editing action (ví dụ `SetText`). `Text("Ghi chú")` không phải editor, nên gọi `performTextInput()` lên nó sẽ thất bại hợp lý. Với IME action/nhấn phím, dùng test API dành cho keyboard và kiểm tra focus thay vì click theo tọa độ bàn phím.

Khi mục tiêu là kiểm thử ô nhập liệu, gắn `testTag` trực tiếp lên `OutlinedTextField` hoặc node semantics thực sự có `SetText`, không gắn tag vào một `Column` bọc nó rồi gọi `performTextInput` lên Column.

### 4.3. Checkbox, switch và lựa chọn

```kotlin
composeRule.onNodeWithTag("offline_only")
    .assertIsOff()
    .performClick()

composeRule.onNodeWithTag("offline_only")
    .assertIsOn()
```

`assertIsOn()`/`assertIsOff()` dựa vào semantics toggleable, không dựa vào màu icon. Nếu ứng dụng dùng một hình vẽ `Canvas` tự tạo nút chuyển mà không công bố `ToggleableState`, test cũng như TalkBack sẽ không hiểu đây là công tắc đúng nghĩa; cần dùng `Switch`/`Checkbox` hoặc thêm semantics phù hợp.

### 4.4. Exists, displayed và not exists khác nhau

| Assertion | Điều nó kiểm tra | Ví dụ |
| --- | --- | --- |
| `assertExists()` | Có node phù hợp trong semantics tree. | Tab vẫn nằm trong tree dù chưa được scroll tới. |
| `assertIsDisplayed()` | Có node và phần tử được hiển thị trong điều kiện kiểm tra. | Tiêu đề hàng đang nằm trong viewport. |
| `assertDoesNotExist()` | Không có node phù hợp trong tree được tìm. | Ghi chú đã lọc ra khỏi danh sách. |
| `assertIsNotDisplayed()` | Kiểm tra phần tử không được hiển thị theo điều kiện UI test (có thể tồn tại nhưng nằm ngoài viewport). | Một control không nhìn thấy ở vùng hiện tại. |
| `assertIsEnabled()` / `assertIsNotEnabled()` | Trạng thái enable semantics. | Nút Lưu chỉ bật khi form hợp lệ. |
| `assertHasClickAction()` | Có action click công bố. | Hàng ghi chú có thể mở. |
| `assertTextEquals()` | Giá trị text theo semantics. | Search field sau khi nhập. |
| `onAllNodes(...).assertCountEquals(n)` | Có đúng số node match trong cây hiện tại. | Đếm 3 hàng đang composed. |

**Không viết `assertDoesNotExist()` cho một item `LazyColumn` ở ngoài viewport rồi kết luận nó không có trong dữ liệu.** Lazy list chỉ compose các item gần vùng đang nhìn thấy; phía dưới bài sẽ dùng `performScrollToIndex` trước khi assert.

### 4.5. Thao tác vùng scroll

```kotlin
composeRule.onNodeWithTag("notes_list")
    .performScrollToIndex(28)

composeRule.onNodeWithTag("note_row_n29")
    .assertIsDisplayed()
```

Đoạn trên giả định danh sách có ít nhất 29 item, và index 28 tương ứng ID `n29` theo thứ tự fake đã biết. `performScrollToIndex` yêu cầu node là loại `LazyColumn`/lazy list có `ScrollToIndex` action. Nó không tự hoạt động với một `Column` thường hay một hàng bất kỳ.

Với item đã được composed trong một container có khả năng scroll, `performScrollTo()` có thể cuộn tới node đó. Nhưng **không** thể gọi `performScrollTo()` lên item chưa tồn tại trong cây vì lazy list chưa compose nó; khi ấy cuộn container tới index/key hoặc dùng API scrolling phù hợp.

### 4.6. Action phải kiểm tra **hậu quả**

```kotlin
// Chưa đủ nếu chỉ kiểm tra không ném exception:
composeRule.onNodeWithTag("favorite_n1")
    .performClick()

// Cần kiểm tra một hiệu ứng có ý nghĩa:
composeRule.onNodeWithTag("favorite_n1")
    .assertContentDescriptionEquals("Bỏ yêu thích")
```

Một test chỉ gọi `performClick()` là test tương tác, nhưng không đủ chứng minh trạng thái nghiệp vụ đã thay đổi. Nên assert UI state **sau hành động**, và khi cần kiểm tra repository/fake đã nhận đúng `noteId`.

## 5. Cài đặt Compose UI test và chọn rule

Compose UI tests chạy phổ biến trong `app/src/androidTest` với JUnit4 và `AndroidJUnitRunner`, nhờ đó test có một thiết bị/emulator thật để render, tìm semantics và gửi input.

### 5.1. Gradle dependencies minh họa

```kotlin
// app/build.gradle.kts — chỉ là ví dụ, thay placeholder
// bằng version từ version catalog dự án.
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
}

dependencies {
    val composeBom = platform(
        "androidx.compose:compose-bom:<bom-version>"
    )
    implementation(composeBom)
    androidTestImplementation(composeBom)

    androidTestImplementation(
        "androidx.compose.ui:ui-test-junit4"
    )
    debugImplementation(
        "androidx.compose.ui:ui-test-manifest"
    )
    androidTestImplementation(
        "androidx.test.ext:junit:<junit-ext-version>"
    )
}
```

Đây là **cấu hình mẫu**, không phải file Gradle được bài này tạo/chạy. `<bom-version>` và `<junit-ext-version>` là placeholder cần thay bằng phiên bản đã kiểm tra tương thích. Dự án thực tế còn cần cấu hình Compose/Kotlin/plugin Android phù hợp, test dependencies khác theo các mục tiêu (Room, Hilt, coroutines test). Không gắn một số phiên bản tùy ý nếu dự án dùng version catalog sẵn.

### 5.2. createComposeRule và createAndroidComposeRule

```kotlin
// androidTest — test một Composable độc lập.
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule

class NotesScreenTest {
    @get:Rule
    val composeRule = createComposeRule()
}
```

`createComposeRule()` thích hợp cho kiểm thử UI tự chứa: test gọi `setContent { NotesScreen(...) }` và tự cấp fake state/callback. Không cần khởi động đầy đủ kiến trúc app, network hoặc hệ thống login.

Khi muốn kiểm thử màn thực của `MainActivity`, điều hướng, permission/system UI hoặc phần Activity/Compose tích hợp, có thể dùng:

```kotlin
// androidTest — ví dụ khi app có MainActivity thật.
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Rule

class MainActivityNotesTest {
    @get:Rule
    val composeRule =
        createAndroidComposeRule<MainActivity>()
}
```

Trong trường hợp này Activity thường được rule tự khởi chạy và sở hữu `setContent`. Đừng gọi `setContent` mới chồng lên production UI nếu mục tiêu là kiểm tra navigation thật; thay dependency bằng test DI phù hợp trước khi Activity khởi tạo.

### 5.3. Thư mục và cách chạy

```text
app/
 └── src/
     ├── main/java/.../NotesScreen.kt
     └── androidTest/java/.../NotesScreenTest.kt
```

Trong Android Studio: chạy lớp test instrumentation trên emulator/thiết bị; hoặc dùng Gradle task `connectedDebugAndroidTest` tương ứng khi môi trường đã cấu hình. Với UI test, một emulator có kích thước màn, API và font scale cụ thể giúp fixture dễ tái hiện. Không đưa access token, nội dung ghi chú thật hoặc thông tin tài khoản thật vào test log.

## 6. Xây màn NotePocket có semantics kiểm thử được

Để kiểm thử UI đúng cách, hãy **hoist state**: composable nhận dữ liệu đã có và callback biểu thị hành động người dùng. Nó không tự mở Room/Retrofit hay tạo WorkManager mỗi lần recomposition. Nhờ vậy cùng một UI có thể dùng cho app thật với ViewModel và cho `androidTest` với fake.

### 6.1. Model UI

```kotlin
// ui/NoteUi.kt
data class NoteUi(
    val id: String,
    val title: String,
    val preview: String,
    val isFavorite: Boolean,
    val isAvailableOffline: Boolean
)
```

`id` là định danh ổn định của ghi chú. Hai ghi chú **có thể trùng title** nhưng vẫn có ID khác nhau; test phải chọn đúng ID khi nhấn một hàng hoặc nút yêu thích.

### 6.2. Hàng ghi chú: hàng mở, nút yêu thích riêng

```kotlin
// ui/NoteRow.kt
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun NoteRow(
    note: NoteUi,
    onOpen: (String) -> Unit,
    onToggleFavorite: (String) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .testTag("note_row_${note.id}")
            .clickable { onOpen(note.id) }
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = note.title,
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                text = note.preview,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 1
            )
        }

        IconButton(
            onClick = { onToggleFavorite(note.id) },
            modifier = Modifier.testTag(
                "favorite_${note.id}"
            )
        ) {
            Icon(
                imageVector = Icons.Default.Star,
                contentDescription = if (note.isFavorite) {
                    "Bỏ yêu thích"
                } else {
                    "Đánh dấu yêu thích"
                },
                tint = if (note.isFavorite) {
                    MaterialTheme.colorScheme.primary
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                }
            )
        }
    }
}
```

**Vì sao hai test tag?**

- `note_row_n1` ở Row có action mở ghi chú.
- `favorite_n1` ở IconButton là action đánh dấu riêng.
- Khi dùng test dựa theo title, hai hàng cùng tên dễ gây “Multiple nodes found”; tag từ ID giúp chọn đúng.
- IconButton có **`contentDescription` biến đổi theo state**, cho phép người dùng TalkBack biết hành động hiện thời, không chỉ dựa vào màu.

Hàng clickable có thể gộp semantics của title/preview; IconButton bên trong là một control có click action riêng và không nên bị `clearAndSetSemantics` trên cả hàng xóa mất. Nếu thiết kế yêu cầu một nút duy nhất bao toàn bộ row, cân nhắc accessibility của các hành động lồng nhau.

> **Một giới hạn của mẫu giao diện:** hai trạng thái icon đều vẽ ngôi sao, chỉ khác tint. UI production nên có dấu hiệu thị giác **không chỉ phụ thuộc màu** (ví dụ icon filled/outlined) và localization resources. Mục tiêu ở đây là minh họa test semantics và trạng thái; text/description có thể được thay bằng `stringResource`.

### 6.3. Màn danh sách có tìm kiếm, Switch và empty state

```kotlin
// ui/NotesScreen.kt
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    notes: List<NoteUi>,
    query: String,
    onlyOffline: Boolean,
    onQueryChange: (String) -> Unit,
    onOnlyOfflineChange: (Boolean) -> Unit,
    onOpenNote: (String) -> Unit,
    onToggleFavorite: (String) -> Unit
) {
    // Với SnapshotStateList, phép đọc trong composition
    // được Compose theo dõi. Không cache list bằng
    // remember(notes, query) nếu notes đổi tại chỗ.
    val visibleNotes = notes.filter { note ->
        note.title.contains(
            query,
            ignoreCase = true
        ) && (!onlyOffline || note.isAvailableOffline)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        OutlinedTextField(
            value = query,
            onValueChange = onQueryChange,
            label = { Text("Tìm ghi chú") },
            singleLine = true,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("notes_search")
        )

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text("Chỉ ghi chú offline")
            Switch(
                checked = onlyOffline,
                onCheckedChange = onOnlyOfflineChange,
                modifier = Modifier
                    .testTag("offline_only")
                    .semantics {
                        contentDescription =
                            "Chỉ ghi chú offline"
                    }
            )
        }

        if (visibleNotes.isEmpty()) {
            Text(
                text = "Không có ghi chú phù hợp",
                modifier = Modifier.testTag(
                    "notes_empty"
                )
            )
        } else {
            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .testTag("notes_list"),
                verticalArrangement =
                    Arrangement.spacedBy(4.dp)
            ) {
                items(
                    items = visibleNotes,
                    key = { it.id }
                ) { note ->
                    NoteRow(
                        note = note,
                        onOpen = onOpenNote,
                        onToggleFavorite =
                            onToggleFavorite
                    )
                }
            }
        }
    }
}
```

**Semantics của màn:**

| Tag | Node dự kiến | Hành động/đặc điểm |
| --- | --- | --- |
| `notes_search` | `OutlinedTextField` | Có text-editing semantics/action. |
| `offline_only` | `Switch` | Có `ToggleableState` và click action. |
| `notes_empty` | `Text` | Chỉ tồn tại khi kết quả lọc trống. |
| `notes_list` | `LazyColumn` | Có semantics scroll/lazy list. |
| `note_row_<id>` | Row clickable | Gửi callback mở đúng note ID. |
| `favorite_<id>` | IconButton | Gửi callback thay đổi yêu thích, có contentDescription. |

Việc gắn `Modifier.testTag` chỉ làm node dễ định danh. Nếu một phần tử **không có click action** mà test gọi `performClick`, tag không tự tạo click action. Nếu một `Text` chỉ là label, test không nên giả định nó là nút.

### 6.4. State hoisting làm test đáng tin hơn

Khi app thật sử dụng `Room → Repository → ViewModel → StateFlow`, ViewModel lấy danh sách từ Room và cung cấp `notes`, `query`, `onlyOffline` vào `NotesScreen`. Callback `onToggleFavorite(id)` có thể gọi repository, ghi Room rồi phát danh sách mới.

Trong unit/instrumentation UI test của `NotesScreen`, ta thay tầng đó bằng `mutableStateListOf` và `mutableStateOf`. Test không cần tài khoản, network, DB hoặc đồng hồ thật. Tuy nhiên test UI đơn vị **không chứng minh Room transaction hay sync đã thành công**; các tầng ấy cần test tích hợp riêng.

## 7. Viết test thực sự: tìm kiếm, nhấn hàng và chọn yêu thích

### 7.1. Fixture có hai ghi chú trùng tiêu đề

```kotlin
// androidTest/NotesScreenSemanticsTest.kt
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTextReplacement
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import androidx.test.ext.junit.runners.AndroidJUnit4

@RunWith(AndroidJUnit4::class)
class NotesScreenSemanticsTest {
    @get:Rule
    val composeRule = createComposeRule()

    private fun exampleNotes() = listOf(
        NoteUi(
            id = "n1",
            title = "Ôn Kotlin",
            preview = "StateFlow và Repository",
            isFavorite = false,
            isAvailableOffline = true
        ),
        NoteUi(
            id = "n2",
            title = "Học Compose",
            preview = "Semantics và UI test",
            isFavorite = false,
            isAvailableOffline = false
        ),
        NoteUi(
            id = "n3",
            title = "Ôn Kotlin",
            preview = "RecyclerView và LazyColumn",
            isFavorite = true,
            isAvailableOffline = true
        )
    )

    @Test
    fun searchFiltersByTitle_andEmptyStateAppears() {
        var search by mutableStateOf("")
        var onlyOffline by mutableStateOf(false)
        val fixture = exampleNotes()

        composeRule.setContent {
            MaterialTheme {
                NotesScreen(
                    notes = fixture,
                    query = search,
                    onlyOffline = onlyOffline,
                    onQueryChange = { search = it },
                    onOnlyOfflineChange = {
                        onlyOffline = it
                    },
                    onOpenNote = {},
                    onToggleFavorite = {}
                )
            }
        }

        composeRule.onNodeWithTag("notes_search")
            .performTextInput("Kotlin")

        // n1 và n3 có tiêu đề Kotlin, n2 không có.
        composeRule.onNodeWithTag("note_row_n1")
            .assertIsDisplayed()
        // Cuộn tới n3 để không phụ thuộc chiều cao màn
        // sau khi bàn phím ảo mở.
        composeRule.onNodeWithTag("notes_list")
            .performScrollToIndex(1)
        composeRule.onNodeWithTag("note_row_n3")
            .assertIsDisplayed()
        composeRule.onNodeWithTag("note_row_n2")
            .assertDoesNotExist()

        composeRule.onNodeWithTag("notes_search")
            .performTextReplacement("Không trùng")

        composeRule.onNodeWithTag("notes_empty")
            .assertIsDisplayed()
        composeRule.onNodeWithTag("notes_list")
            .assertDoesNotExist()
    }

    @Test
    fun clickFavoriteChangesCorrectNote_notParentOpenAction() {
        val notes = mutableStateListOf<NoteUi>()
        notes.addAll(exampleNotes())
        var search by mutableStateOf("")
        var onlyOffline by mutableStateOf(false)
        var openedId: String? = null

        composeRule.setContent {
            MaterialTheme {
                NotesScreen(
                    notes = notes,
                    query = search,
                    onlyOffline = onlyOffline,
                    onQueryChange = { search = it },
                    onOnlyOfflineChange = {
                        onlyOffline = it
                    },
                    onOpenNote = { openedId = it },
                    onToggleFavorite = { id ->
                        val index = notes.indexOfFirst {
                            it.id == id
                        }
                        if (index >= 0) {
                            val before = notes[index]
                            notes[index] = before.copy(
                                isFavorite =
                                    !before.isFavorite
                            )
                        }
                    }
                )
            }
        }

        composeRule.onNodeWithTag("favorite_n1")
            .assertContentDescriptionEquals(
                "Đánh dấu yêu thích"
            )
            .performClick()

        composeRule.onNodeWithTag("favorite_n1")
            .assertContentDescriptionEquals(
                "Bỏ yêu thích"
            )

        // Click icon không được vô tình mở note row.
        assertNull(openedId)

        composeRule.onNodeWithTag("note_row_n3")
            .performClick()
        assertEquals("n3", openedId)
    }

    @Test
    fun offlineSwitchFiltersNotes() {
        var search by mutableStateOf("")
        var onlyOffline by mutableStateOf(false)
        val fixture = exampleNotes()

        composeRule.setContent {
            NotesScreen(
                notes = fixture,
                query = search,
                onlyOffline = onlyOffline,
                onQueryChange = { search = it },
                onOnlyOfflineChange = {
                    onlyOffline = it
                },
                onOpenNote = {},
                onToggleFavorite = {}
            )
        }

        composeRule.onNodeWithTag("offline_only")
            .assertIsOff()
            .performClick()

        composeRule.onNodeWithTag("offline_only")
            .assertIsOn()
        composeRule.onNodeWithTag("note_row_n2")
            .assertDoesNotExist()
        composeRule.onNodeWithTag("note_row_n1")
            .assertIsDisplayed()
    }
}
```

**Đọc kết quả của ba test:**

- Test tìm kiếm khẳng định `notes_search` nhận input, danh sách lọc đúng **ID**, rồi hiện empty state khi không khớp.
- Test yêu thích kiểm tra cả callback **không mở note** lẫn nhãn icon đổi sau state update. Nó minh họa tại sao phải chọn `favorite_n1` thay vì chọn nút “Đánh dấu yêu thích” đầu tiên.
- Test Switch dựa trên `ToggleableState` (`assertIsOn/Off`), không dựa vào tọa độ hoặc màu.

### 7.2. Một lỗi dễ bỏ sót trong fixture

Nếu viết:

```kotlin
val notes = mutableListOf<NoteUi>()
// ... render NotesScreen(notes)
// ... notes[0] = notes[0].copy(isFavorite=true)
```

`mutableListOf` thường **không** phải state được Compose theo dõi; việc sửa nó không tự phát recomposition, test có thể thấy semantics cũ. Với dữ liệu giả cập nhật trực tiếp trong UI test, dùng `mutableStateListOf` hoặc gán một `State<List<NoteUi>>` mới khi callback chạy. App production dùng `Flow/StateFlow` phát state mới.

### 7.3. Kiểm tra sự kiện không bị nhấn hai lần

Một test chỉ kiểm tra icon thay description chưa chứng minh callback đúng **một lần**. Có thể thêm counter:

```kotlin
var favoriteTaps = 0

// Khi cung cấp onToggleFavorite ở setContent:
onToggleFavorite = { noteId ->
    if (noteId == "n1") favoriteTaps++
}

// Sau performClick và khi UI idle:
composeRule.runOnIdle {
    assertEquals(1, favoriteTaps)
}
```

Đây là **mảnh ghép minh họa** thay callback của một fixture, không phải test thứ tư có thể copy đứng độc lập. `runOnIdle` giúp đọc một biến test từ sau khi Compose xử lý trạng thái, đặc biệt khi callback sửa state trong UI thread.

## 8. Chẩn đoán khi không tìm được node: đọc semantics tree trước

Hai thông báo lỗi thường gặp:

```text
java.lang.AssertionError:
Failed to assert the following:
(Semantics) No node found that satisfies: Text = 'Ôn Kotlin'

java.lang.AssertionError:
Multiple nodes found that satisfy:
Text = 'Ôn Kotlin'
```

Đây chỉ là thông báo minh họa; chuỗi đầy đủ tùy phiên bản thư viện. Thay vì thêm `Thread.sleep` hoặc click tọa độ, hãy **in semantics tree**, sau đó xác định node đang nằm ở cây nào và có bao nhiêu node match.

### 8.1. In merged và unmerged tree

```kotlin
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.printToLog

// Trong một @Test đã setContent...
composeRule.onRoot()
    .printToLog("MERGED_SEMANTICS")

composeRule.onRoot(useUnmergedTree = true)
    .printToLog("UNMERGED_SEMANTICS")
```

Xem Logcat/test output với hai tag tương ứng. Bản ghi có thể cho biết:

```text
Node #1 at (left, top, right, bottom)
  TestTag = 'note_row_n1'
  Text = '[Ôn Kotlin, StateFlow và Repository]'
  Actions = [OnClick]

Node #2 ...
  TestTag = 'favorite_n1'
  ContentDescription = '[Đánh dấu yêu thích]'
  Actions = [OnClick]
```

Đây là **ví dụ cấu trúc**, không phải output literal bảo đảm của Compose. Tùy `mergeDescendants` và modifier, text có thể nằm trong node cha hoặc node con; có thể có node `Role.Button` cho IconButton.

Khi debug, kiểm tra lần lượt:

1. **Node có nằm trong tree không?** Nếu không, UI state có dựng nó chưa, `LazyColumn` đã compose hàng chưa, popup/dialog đang mở chưa?
2. **Đang tìm cây nào?** Mặc định merged; thử unmerged và so sánh.
3. **Tên tag đúng không?** Tag được gắn vào node có semantics cần tương tác hay chỉ một wrapper?
4. **Text đã thay bởi localization/copy không?** `Ôn Kotlin` khác `ôn kotlin` khi `ignoreCase=false`.
5. **Có nhiều node trùng không?** Đếm bằng `onAllNodes`, scope theo ID/ancestor.
6. **Node có action không?** Nếu `performClick` thất bại, kiểm tra `OnClick`, disabled state, focus hoặc overlay.
7. **UI chưa idle hay đang chờ external task?** Dùng rule clock/idling/await signal có kiểm soát, không sleep.
8. **Vấn đề chỉ xảy ra với màn thật?** Kiểm tra navigation, account session, Room Flow, fake dependency và worker state.

### 8.2. Tại sao text nhìn thấy trên ảnh màn hình nhưng không có semantics?

Có nhiều khả năng:

- Text được vẽ thủ công bằng `Canvas`, không phải `Text` composable.
- Cha dùng `clearAndSetSemantics` xóa semantics con.
- Text nằm trong `AndroidView` truyền thống; UI test Compose không nhìn nó như một Compose Text node thông thường.
- `LazyColumn` chưa compose item đó vì đang ngoài viewport.
- Text được tạo trong popup/dialog chưa mở hoặc animation/state đang ở nhánh khác.
- Có semantics property khác (như `ContentDescription` hoặc `EditableText`) thay vì `Text` như test dự đoán.

Đọc **semantics thực tế** rồi chọn locator phù hợp. Đừng “sửa” bằng cách gắn `testTag` vào mọi composable, vì tag không làm text do Canvas vẽ có semantics cho TalkBack.

### 8.3. Khi nào nên viết custom semantics?

Giả sử NotePocket có một vùng đồ họa tự vẽ hiển thị tiến độ đồng bộ. Nếu người dùng và test không thể hiểu trạng thái chỉ từ màu, hãy công bố một mô tả **có ý nghĩa**:

```kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.platform.testTag

val syncStatusModifier = Modifier
    .testTag("sync_status")
    .semantics {
        stateDescription = "Đang đồng bộ 2 ghi chú"
    }
```

Gắn modifier này vào composable có vùng hiển thị tiến độ thích hợp; sau đó test:

```kotlin
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.onNodeWithTag

composeRule.onNodeWithTag("sync_status")
    .assert(
        SemanticsMatcher.expectValue(
            SemanticsProperties.StateDescription,
            "Đang đồng bộ 2 ghi chú"
        )
    )
```

Dùng `stateDescription` cho trạng thái hỗ trợ tiếp cận chứ không lưu log kỹ thuật, token, exception body vào semantics. Semantics có thể được đọc bởi công cụ bên ngoài app theo quyền của hệ thống; đừng đặt dữ liệu nhạy cảm vào nhãn chỉ để test.

## 9. LazyColumn: phần tử không được compose thì chưa thể tìm

`LazyColumn` chỉ compose những item cần cho vùng nhìn thấy (và một phạm vi gần đó), không phải toàn bộ 10.000 ghi chú ngay từ đầu. Nếu bạn gọi:

```kotlin
// Có thể thất bại dù dữ liệu chắc chắn chứa n41!
composeRule.onNodeWithTag("note_row_n41")
    .assertExists()
```

khi n41 chưa được compose, truy vấn không tìm thấy node. **Đây không phải bằng chứng note n41 không có trong Room/repository.**

### 9.1. Cuộn đúng container rồi assert

```kotlin
// androidTest/LazyNotesTest.kt
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performScrollToIndex
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LazyNotesTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun canFindItemAtIndex40AfterScroll() {
        val notes = (1..60).map { i ->
            NoteUi(
                id = "n$i",
                title = "Ghi chú số $i",
                preview = "Nội dung mẫu",
                isFavorite = false,
                isAvailableOffline = true
            )
        }

        composeRule.setContent {
            NotesScreen(
                notes = notes,
                query = "",
                onlyOffline = false,
                onQueryChange = {},
                onOnlyOfflineChange = {},
                onOpenNote = {},
                onToggleFavorite = {}
            )
        }

        // index 40 (zero-based) tương ứng n41.
        composeRule.onNodeWithTag("notes_list")
            .performScrollToIndex(40)

        composeRule.onNodeWithTag("note_row_n41")
            .assertIsDisplayed()
    }
}
```

Dữ liệu giả và thứ tự cố định giúp index 40 có ý nghĩa. Trong app thật, danh sách có thể đổi vì search, sort, filter, pin hoặc Room Flow; **không** viết test giả định n41 luôn ở index 40 nếu người dùng có thể thay dữ liệu. Khi cần kiểm thử logic danh sách, điều khiển nguồn dữ liệu/sort trước.

### 9.2. Key của LazyColumn khác test tag

```kotlin
items(
    items = visibleNotes,
    key = { it.id }
) { note ->
    NoteRow(note, onOpen, onToggleFavorite)
}
```

- `key = { it.id }` giúp Compose nhận diện item ổn định khi danh sách thay đổi.
- `Modifier.testTag("note_row_${note.id}")` giúp **test tìm node** theo định danh.
- Hai thứ phục vụ mục đích khác nhau: **key không tự tạo TestTag**, và testTag không thay key.
- ID không nên sinh mới từ `Random.nextInt()` mỗi recomposition, nếu không test và trạng thái item đều có thể chập chờn.

### 9.3. Với danh sách trống hoặc bị lọc

Để assert “n2 không phải kết quả của tìm kiếm Kotlin”, dùng fixture chỉ vài item để tất cả nằm trong vùng được compose, rồi:

```kotlin
composeRule.onNodeWithTag("note_row_n2")
    .assertDoesNotExist()
```

Đừng dùng `assertDoesNotExist()` trên một danh sách 100.000 item chưa cuộn để chứng minh dữ liệu không tồn tại. Với tập lớn, nên assert vào empty-state/filter result hoặc query fake repository, không nhầm semantics tree với toàn bộ database.

### 9.4. Cuộn và nhập liệu có thể ảnh hưởng viewport

Khi bàn phím ảo mở sau `performTextInput`, chiều cao danh sách giảm; một item vốn đang hiển thị có thể ra khỏi viewport. Vì vậy:

- Chỉ `assertExists` nếu mục tiêu là kiểm tra node đã được compose, không có yêu cầu nó đang nằm trong vùng hiển thị.
- `assertIsDisplayed` khi yêu cầu là **người dùng nhìn thấy được**, và cần set thiết bị/keyboard state phù hợp.
- Cuộn tới item trước khi nhấn; không dựa vào tọa độ từ một screenshot cũ.
- Xem xét font scale, thiết bị nhỏ và accessibility settings trong test matrix.

## 10. Đồng bộ test với recomposition, Flow và tác vụ bất đồng bộ

Compose test runner hiểu **recomposition, frame và idleness** của Compose; nó không tự biết mọi API bên ngoài như HTTP request, database callback tùy tiện, Worker thật hoặc WebSocket đã hoàn thành.

### 10.1. Điều ComposeTestRule tự hỗ trợ

Phổ biến, rule tự chờ UI Compose ổn định giữa các thao tác/assert. Các công cụ:

| API | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `waitForIdle()` | Chờ Compose/idling resources về trạng thái idle. | Sau callback làm recomposition. |
| `runOnIdle { ... }` | Chạy đoạn kiểm tra/sửa state khi Compose idle. | Đọc biến callback, thay fake state. |
| `runOnUiThread { ... }` | Chạy logic có yêu cầu UI thread. | Cập nhật object gắn Activity trong test đặc biệt. |
| `mainClock.advanceTimeBy(ms)` | Điều khiển thời gian frame của Compose test clock. | Hoạt ảnh/timer dựa trên Compose clock. |
| `mainClock.autoAdvance` | Bật/tắt tự động tiến frame. | Kiểm tra animation ở mốc cụ thể. |
| `waitUntil(timeoutMillis) { condition }` | Chờ điều kiện ngoài Compose idleness khi thật cần. | External fake callback có tín hiệu hoàn tất. |
| `registerIdlingResource` | Khai báo nguồn bất đồng bộ do test kiểm soát cho rule. | Fake repository/network dispatcher có trạng thái busy. |

Không đồng nhất `waitForIdle()` với “server đã lưu xong”. Ví dụ Room/WorkManager có thể đang chờ network: UI đã idle nhưng WorkRequest vẫn `ENQUEUED`. Test UI nên giả lập hoặc chủ động điều khiển nguồn tạo state.

### 10.2. Dùng fake StateFlow để kích hoạt màn

Khi cần kiểm tra luồng **Room → ViewModel → Compose**, nên thiết kế UI nhận state quan sát được:

```kotlin
// Test fixture minh họa StateFlow, không tạo DB thật.
import kotlinx.coroutines.flow.MutableStateFlow

data class NotesUiState(
    val notes: List<NoteUi> = emptyList(),
    val query: String = "",
    val onlyOffline: Boolean = false,
    val isLoading: Boolean = true
)

class FakeNotesStateSource {
    val state = MutableStateFlow(NotesUiState())

    fun publish(value: NotesUiState) {
        state.value = value
    }
}
```

Trong route:

```kotlin
// @Composable route — khung tích hợp.
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesStateRoute(
    source: FakeNotesStateSource,
    onOpenNote: (String) -> Unit
) {
    val ui by source.state.collectAsStateWithLifecycle()

    if (ui.isLoading) {
        Text(
            "Đang tải ghi chú",
            modifier = Modifier.testTag("notes_loading")
        )
    } else {
        NotesScreen(
            notes = ui.notes,
            query = ui.query,
            onlyOffline = ui.onlyOffline,
            onQueryChange = { query ->
                source.publish(
                    source.state.value.copy(query = query)
                )
            },
            onOnlyOfflineChange = { offline ->
                source.publish(
                    source.state.value.copy(
                        onlyOffline = offline
                    )
                )
            },
            onOpenNote = onOpenNote,
            onToggleFavorite = { id ->
                source.publish(
                    source.state.value.copy(
                        notes = source.state.value.notes.map {
                            if (it.id == id) {
                                it.copy(isFavorite = !it.isFavorite)
                            } else it
                        }
                    )
                )
            }
        )
    }
}
```

Ví dụ này dùng fake source trực tiếp trong route **để học kiểm thử**, không khuyên app production để Composable tự sửa StateFlow của repository. App thật dùng ViewModel nhận event rồi gọi repository. `collectAsStateWithLifecycle` từ AndroidX Lifecycle bảo đảm Flow được thu thập phù hợp lifecycle của màn.

### 10.3. Test kiểm tra chuyển Loading → Loaded

```kotlin
// androidTest/NotesLoadingTest.kt
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesLoadingTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun loadingDisappearsAfterStateFlowUpdate() {
        val fake = FakeNotesStateSource()

        composeRule.setContent {
            NotesStateRoute(
                source = fake,
                onOpenNote = {}
            )
        }

        composeRule.onNodeWithTag("notes_loading")
            .assertIsDisplayed()

        composeRule.runOnIdle {
            fake.publish(
                NotesUiState(
                    notes = listOf(
                        NoteUi(
                            "n1",
                            "Ôn Kotlin",
                            "Room Flow",
                            false,
                            true
                        )
                    ),
                    isLoading = false
                )
            )
        }

        composeRule.onNodeWithTag("notes_loading")
            .assertDoesNotExist()
        composeRule.onNodeWithTag("note_row_n1")
            .assertIsDisplayed()
    }
}
```

Dùng `runOnIdle` để thay **fake state** thay vì gọi `Thread.sleep(2000)` rồi mong UI đã tải. Nếu một nguồn bên ngoài Compose cung cấp state chậm, test có thể dùng `waitUntil` có timeout cụ thể và thông điệp lỗi hữu ích, nhưng hãy ưu tiên **fake deterministic** trước.

### 10.4. Chờ tín hiệu ngoài Compose bằng waitUntil

Trong test tích hợp khi callback từ fake service thực sự hoàn tất bất đồng bộ:

```kotlin
// Minh họa khi đã khởi động một fake async process.
composeRule.waitUntil(timeoutMillis = 5_000L) {
    composeRule.onAllNodesWithTag(
        "status_saved"
    ).fetchSemanticsNodes().isNotEmpty()
}

composeRule.onNodeWithTag("status_saved")
    .assertIsDisplayed()
```

Điều kiện này chỉ tìm **node trạng thái đã lưu**; nó không chứng minh dữ liệu backend thật đã commit nếu UI hiển thị sai. Ngoài ra, `waitUntil` dùng thời gian chờ thực và chỉ nên dùng khi có nhu cầu, không thay mọi assert bằng một polling loop mơ hồ. Tránh timeout quá dài che lỗi thiết kế.

### 10.5. Kiểm soát animation clock thay vì sleep

```kotlin
// Khung minh họa test animation Compose:
composeRule.mainClock.autoAdvance = false

// Kích hoạt animation ở màn đang test,
// rồi tiến clock theo mốc mong muốn.
composeRule.mainClock.advanceTimeBy(300L)

// Đọc UI/semantics ở thời điểm tương ứng.
// Sau test nên khôi phục autoAdvance nếu
// các bước tiếp theo cần tự chạy đến idle.
composeRule.mainClock.autoAdvance = true
```

Khi có coroutine delay, WorkManager, mạng hoặc animation do **hệ thống ngoài Compose clock** điều khiển, việc advance clock có thể không làm chúng hoàn tất. Phải kiểm soát scheduler/clock riêng của dependency đó. Không coi `advanceTimeBy(300)` là “giả lập mạng đã chạy 300 ms”.

## 11. Dialog, snackbar, popup và những hành động ngoài một hàng

Một UI test tốt phải tìm được **đúng thành phần trong ngữ cảnh**. Một nút “Xóa” có thể xuất hiện ở hàng ghi chú, trong dialog xác nhận và ở một thanh công cụ. Với một tên text duy nhất, `onNodeWithText("Xóa")` có thể mơ hồ.

### 11.1. Dialog xóa ghi chú có tag cho hành động xác nhận

```kotlin
// ui/DeleteNoteDialog.kt
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun DeleteNoteDialog(
    title: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag("delete_dialog"),
        title = { Text("Xóa ghi chú?") },
        text = {
            Text(
                "Bạn có chắc muốn xóa ghi chú $title?"
            )
        },
        confirmButton = {
            TextButton(
                onClick = onConfirm,
                modifier = Modifier.testTag(
                    "confirm_delete"
                )
            ) {
                Text("Xóa")
            }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                modifier = Modifier.testTag(
                    "cancel_delete"
                )
            ) {
                Text("Hủy")
            }
        }
    )
}
```

Khi test “nhấn Xóa trong dialog”, dùng `confirm_delete` thay vì text “Xóa” mơ hồ:

```kotlin
// androidTest/DeleteNoteDialogTest.kt
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class DeleteNoteDialogTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun confirmDeleteCallsCallbackAndClosesDialog() {
        var isDialogOpen by mutableStateOf(true)
        var confirmed = false

        composeRule.setContent {
            if (isDialogOpen) {
                DeleteNoteDialog(
                    title = "Ôn Kotlin",
                    onConfirm = {
                        confirmed = true
                        isDialogOpen = false
                    },
                    onDismiss = {
                        isDialogOpen = false
                    }
                )
            }
        }

        composeRule.onNodeWithText("Xóa ghi chú?")
            .assertIsDisplayed()
        composeRule.onNodeWithTag("confirm_delete")
            .performClick()

        composeRule.runOnIdle {
            assertTrue(confirmed)
        }
        composeRule.onNodeWithTag("confirm_delete")
            .assertDoesNotExist()
    }
}
```

Test này chứng minh **callback UI được gọi đúng** và dialog đóng. Nó chưa chứng minh DAO đã xóa bản ghi; hành vi đó thuộc test repository/Room hoặc một test tích hợp rộng hơn.

Dialog có thể được render trong **một window riêng** so với nội dung màn chính. Nếu node không tìm thấy, hãy in semantics tree sau khi dialog được mở; đừng giả định một parent matcher của màn danh sách luôn là ancestor của dialog.

### 11.2. Snackbar: xác minh nội dung trước hay sau hành động?

Với thông điệp “Đã lưu ghi chú trên thiết bị”, test nên điều khiển kết quả của fake repository để snackbar hiển thị **sau khi local transaction thành công**. Không hiện “Đã đồng bộ” chỉ vì callback nút Lưu chạy.

```kotlin
// Mảnh test giả định UI có tag snackbar_message:
composeRule.onNodeWithTag("save_note")
    .performClick()

composeRule.onNodeWithTag("snackbar_message")
    .assertTextContains("Đã lưu")
```

Trong ứng dụng thật, snackbar có thể biến mất sau một khoảng thời gian hoặc dùng animated host. Để test ổn định, dùng `SnackbarHostState`/fake clock/semantics và tách phần xác nhận DB khỏi nội dung UI, không tăng thời gian snackbar chỉ vì test đòi tìm một text ngắn.

### 11.3. Vuốt, nhấn giữ và thao tác tọa độ tương đối

Một vài control tùy biến chỉ hỗ trợ gesture (ví dụ “vuốt hàng để hiện nút Xóa”). Compose Test có `performTouchInput` cho các hành động chạm/drag/swipe khi semantics action dạng Click/Scroll không đủ:

```kotlin
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeLeft

// Chỉ có ý nghĩa nếu NoteRow của sản phẩm
// THỰC SỰ triển khai swipe-to-reveal.
composeRule.onNodeWithTag("note_row_n1")
    .performTouchInput {
        swipeLeft()
    }

// Sau đó kiểm tra action Xóa đã xuất hiện,
// KHÔNG chỉ kiểm tra swipe không ném lỗi.
composeRule.onNodeWithTag("delete_n1")
    .assertIsDisplayed()
```

Đoạn trên là **giả định mở rộng UI khác mẫu NoteRow mục 6**, vì NoteRow ở mục 6 chỉ có click/favorite, **chưa** triển khai swipe-to-delete. Không copy test này rồi kỳ vọng màn demo tự tạo nút `delete_n1`.

Ưu tiên action semantics (`performClick`, `performScrollToIndex`) khi có; dùng touch/gesture khi thực sự kiểm thử một gesture tương tác. Không click tọa độ tuyệt đối `(280,490)` trên màn hình; nếu cần chạm vị trí, tính theo bounds của node có định danh và assert hành động sau đó.

### 11.4. Kiểm tra việc đóng dialog không xóa nhầm ghi chú

Một test tích hợp tốt nên có cả nhánh:

- **Hủy:** nhấn `cancel_delete` hoặc dismiss đúng cách, không gọi repository delete.
- **Xác nhận:** nhấn `confirm_delete`, gọi delete đúng ID, hiển thị trạng thái cập nhật từ Room.
- **Lỗi local delete:** repository trả lỗi, dialog/snackbar mô tả lỗi, không giả định note đã xóa.
- **Offline:** xóa local/tombstone theo policy, không yêu cầu mạng tức thời để đóng dialog; WorkManager xử lý sync sau.

Mỗi nhánh nên có fixture rõ, tránh dùng cùng một database thật chia sẻ giữa các test khiến kết quả phụ thuộc thứ tự chạy.

## 12. Accessibility và semantics: test dễ không được làm UI khó dùng

Compose semantics là giao diện cho cả **automation** và nhiều **công cụ trợ năng**. Một test tốt không nên “lách” bằng cách làm mất text/role của các control.

### 12.1. Test tag không thay contentDescription

```kotlin
// SAI nếu đây là nút chỉ có icon:
// Tag không phải lời mô tả cho người dùng TalkBack.
IconButton(
    onClick = onDelete,
    modifier = Modifier.testTag("delete_note")
) {
    Icon(
        imageVector = Icons.Default.Delete,
        contentDescription = null
    )
}
```

Thay bằng một tên hành động dễ hiểu:

```kotlin
IconButton(
    onClick = onDelete,
    modifier = Modifier.testTag("delete_note")
) {
    Icon(
        imageVector = Icons.Default.Delete,
        contentDescription = "Xóa ghi chú"
    )
}
```

`Icons.Default.Delete` ở đây dùng icon Compose Material phù hợp; app thật nên đưa nhãn vào `strings.xml` qua `stringResource` để hỗ trợ đa ngôn ngữ. `contentDescription=null` phù hợp cho icon **thuần trang trí** cạnh Text đã mô tả cùng ý nghĩa, chứ không phù hợp cho hành động chỉ có icon.

### 12.2. Trạng thái phải công bố ra semantics

Với một `Switch` hoặc `Checkbox`:

- `checked` là state thật do ViewModel/State quản lý.
- UI cung cấp `ToggleableState`/role và action qua composable chuẩn.
- Text hoặc `contentDescription` giải thích **nó điều khiển điều gì**.
- Test dùng `assertIsOn/Off` và nhấn toggle, không đo màu nền.

Với các trạng thái ngoài chuẩn như “Ghi chú đang chờ đồng bộ”, dùng `Text`/`stateDescription` có ý nghĩa; không chỉ hiện icon đám mây màu vàng. Trạng thái “Đã lưu trên thiết bị” khác “Đã đồng bộ lên server”; test nên phân biệt để tránh trải nghiệm gây hiểu lầm.

### 12.3. mergeDescendants và clearAndSetSemantics cần có chủ đích

- `Modifier.semantics(mergeDescendants = true)` có thể gom text/semantics đơn giản của các con vào một mục dễ đọc. Nhưng tương tác lồng nhau như `IconButton` riêng có thể giữ node riêng; xác nhận bằng tree.
- `Modifier.clearAndSetSemantics { ... }` **thay semantics của descendants**. Dùng khi một nhóm thông tin thực sự nên đọc như một mô tả duy nhất, và đã đảm bảo không làm mất hành động quan trọng.
- Không xóa semantics con chỉ để `onNodeWithText` trả đúng một kết quả. Hãy sửa locator/testTag/matcher thay vì phá accessibility.
- Text/description phụ thuộc ngôn ngữ có thể đổi; test localization nên xác minh resource thực tế, còn test nghiệp vụ ổn định có thể dùng tag kết hợp role/action.

### 12.4. Font scale, kích thước vùng chạm và TalkBack

Semantics tree có thể “đúng” nhưng UI thật vẫn khó sử dụng. Ví dụ một `IconButton` có nhãn “Xóa” nhưng vùng chạm quá nhỏ, chồng lên nút cạnh hoặc text bị cắt ở font scale lớn. Kiểm thử semantics **không thay**:

- Kiểm tra thực tế trên thiết bị với TalkBack/screen reader.
- Accessibility Scanner và kiểm tra kích thước vùng chạm.
- Kiểm tra font scaling, localization, layout responsive, screen rotation.
- Kiểm tra focus order, tiêu đề, thông báo lỗi và trạng thái theo keyboard/switch access.

Compose UI test giúp phát hiện **thiếu semantics** hoặc state sai, nhưng không chứng minh mọi người dùng đều tiếp cận được giao diện. Một đích test nên là **hợp đồng hành vi và trải nghiệm**, không chỉ “tìm đủ tag”.

### 12.5. Semantics là bề mặt dữ liệu có thể quan sát

Đừng đặt access token, chuỗi bí mật, giá trị password hoặc nội dung ghi chú nhạy cảm vào `testTag`, `contentDescription` hay `stateDescription`. UI có thể phải vẽ nội dung ghi chú mà người dùng cho phép xem, nhưng **không thêm toàn bộ nội dung đó vào các nhãn accessibility/analytics chỉ để debug**.

Trong test, sử dụng ghi chú giả như “Ôn Kotlin”, “Học Compose”, tránh lấy nội dung thật từ người dùng. Khi in semantics tree vào Logcat/CI logs, cân nhắc nó có thể bao gồm text người dùng đang hiển thị.

## 13. Ghép test Compose với ViewModel, Room và WorkManager đúng tầng

Vì NotePocket sử dụng ViewModel/StateFlow, Room và WorkManager, nhiều lỗi UI có nguồn từ bên dưới: danh sách chưa được query, phiên tài khoản đổi, lưu local chưa commit, hoặc Worker chưa đồng bộ. Không nên chữa tất cả bằng một UI test lớn chứa network và thời gian chờ tùy ý.

### 13.1. Chia test theo hợp đồng của mỗi tầng

| Tầng | Hợp đồng cần chứng minh | Công cụ phù hợp |
| --- | --- | --- |
| **Kotlin thuần** | Search/filter/query mapping, format trạng thái đồng bộ. | JUnit unit tests. |
| **Repository + Room** | `saveLocal()` commit, Flow phát note mới, transaction và phân vùng owner. | Room integration tests, fake clock/data; in-memory DB hoặc file DB tùy mục tiêu. |
| **ViewModel** | User event tạo đúng state, `StateFlow` update, lỗi/cancel được xử lý. | Coroutine test dispatcher, fake repository. |
| **Compose UI semantics** | Người dùng thấy đúng text, tìm được control, click/nhập/scroll tạo callback đúng. | `createComposeRule` + fake UI state. |
| **Navigation/Activity** | Nhấn row n3 điều hướng tới đúng note ID, màn back stack đúng. | `createAndroidComposeRule` + test NavHost/activity. |
| **WorkManager** | Outbox retry, network constraint, ACK đúng note. | WorkManager testing helper, fake backend; test DB. |
| **End-to-end trên thiết bị** | Mở app → sửa note → lưu Room → UI phản ánh → sync theo điều kiện. | Instrumented test được cô lập môi trường, test device matrix. |

**Một test không cần chứng minh mọi tầng cùng lúc.** Test `NoteRow` click được không cần server hoạt động; test HTTP idempotency không cần render Compose. Sau khi từng tầng đúng, thêm một số integration test đại diện nối các tầng lại.

### 13.2. Test tình huống lưu offline không đợi WorkManager

Trong NotePocket, nút “Lưu” phải ghi vào Room ngay cả khi mạng mất. Màn có thể có hai nhãn:

```kotlin
// Khung UI ở một màn note editor.
Text(
    if (localSaved) {
        "Đã lưu trên thiết bị"
    } else {
        "Có thay đổi chưa lưu"
    },
    modifier = Modifier.testTag("local_save_status")
)

Text(
    when (syncPhase) {
        SyncPhase.PENDING -> "Chờ đồng bộ"
        SyncPhase.SENDING -> "Đang đồng bộ"
        SyncPhase.SYNCED -> "Đã đồng bộ"
        SyncPhase.RETRY_WAIT -> "Sẽ thử lại"
        SyncPhase.NEEDS_ACTION -> "Cần xử lý đồng bộ"
    },
    modifier = Modifier.testTag("sync_status")
)
```

`SyncPhase` là **enum nghiệp vụ của màn editor**, cần định nghĩa trong dự án; đoạn trên là phần UI minh họa riêng, không phải file được tự động thêm bởi bài.

Một test UI có fake state sau khi bấm Lưu:

```kotlin
// Mảnh test khi fake repository báo commit thành công:
composeRule.onNodeWithTag("save_note")
    .performClick()

composeRule.onNodeWithTag("local_save_status")
    .assertTextEquals("Đã lưu trên thiết bị")

composeRule.onNodeWithTag("sync_status")
    .assertTextEquals("Chờ đồng bộ")
```

Đừng viết `assertTextEquals("Đã đồng bộ")` nếu mới chỉ lưu local. Một test tầng repository mới chứng minh Room transaction commit và outbox được ghi đúng; một test WorkManager/backend khác mới chứng minh ACK server.

### 13.3. Test thay tài khoản A → B tránh stale UI

Nếu cùng thiết bị có hai app account:

```text
account A: ghi chú n1 có tiêu đề "Bí mật A".
account B: ghi chú n2 có tiêu đề "Lịch học B".
A logout → B login.
```

Kiểm thử Compose phải khẳng định **màn của B không còn text A**, nhưng test cần fake ViewModel/repository theo đúng session:

```kotlin
// Khung assert sau khi fake session đổi sang B:
composeRule.onNodeWithText("Bí mật A")
    .assertDoesNotExist()
composeRule.onNodeWithText("Lịch học B")
    .assertIsDisplayed()
```

Trên danh sách dài, `assertDoesNotExist` chỉ chứng minh node A không ở cây hiện tại; test repository phải kiểm tra query thật có `WHERE ownerAccountId = B`, tránh ngộ nhận dữ liệu A chỉ đang ngoài viewport. Ở mức ViewModel, kiểm tra `flatMapLatest`/session epoch đảm bảo response cũ của A không phát sang B khi callback đến muộn.

### 13.4. Không dùng WorkManager thật trong mọi UI test

Với một test chỉ cần xác nhận UI thay đổi từ `PENDING` sang `SYNCED`, có thể cung cấp fake `SyncUiState` để Compose render hai trạng thái. Trường hợp kiểm thử WorkManager thật cần điều khiển constraints bằng `work-testing` và fake DAO/backend. Nếu để Worker thật chạy giữa các UI test, kết quả dễ phụ thuộc mạng, pin, quota, account và thời điểm scheduler.

Một hướng ghép đáng tin:

```text
Compose UI test:
  fake notes + fake sync status
  assert semantics/hành động → PASS nhanh

Room test:
  in-memory/file DB theo mục tiêu
  assert note + outbox atomic → PASS

WorkManager test:
  fake HTTP + controlled constraints
  assert retry/ACK state → PASS

Một vài end-to-end device tests:
  data cô lập + app thật + kiểm soát môi trường
  assert UI/Room/sync → PASS
```

Đặc biệt, **Room in-memory database** giúp test transaction/Flow nhưng **không chứng minh dữ liệu sống qua process death**. Để kiểm tra khôi phục qua đóng/mở DB hoặc app restart, dùng database file-backed riêng có cleanup và test crash-point phù hợp.

### 13.5. Compose UI test và Android Views có thể cần hai bộ công cụ

Ứng dụng có thể chứa `AndroidView` để hiển thị WebView, CameraX `PreviewView` hoặc một View legacy. Test Compose semantics không tự động biến mọi View con thành một `Text` Compose. Khi cần nhấn một View truyền thống, có thể dùng **Espresso** cùng instrumentation test; khi cần thao tác với system dialogs hoặc ứng dụng khác, có thể dùng **UI Automator**. Hãy chọn công cụ theo ranh giới thật.

Một số dự án bật `testTagsAsResourceId` để UI Automator có thể tra cứu test tag Compose dưới dạng resource ID:

```kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId

val automationRootModifier = Modifier.semantics {
    testTagsAsResourceId = true
}
```

Đây là **tùy chọn interoperability** cho subtree phù hợp; bản thân `Modifier.testTag` vẫn hoạt động với Compose UI Test mà **không cần** bật cờ này. Đừng coi tag đó là `R.id.*` thật của Android View hoặc kỳ vọng mọi công cụ Espresso đều truy cập nó qua `withId(...)`.

## 14. Ma trận kiểm thử semantics của NotePocket

Một test suite tốt không chỉ có “nhấn một nút thành công”. Nó cần kiểm tra đúng **node**, **action**, **state** và **kết quả nghiệp vụ hiển thị**.

| ID | Tình huống | Locator/action | Kết quả mong đợi |
| --- | --- | --- | --- |
| `U01` | Tìm kiếm “Kotlin”. | `notes_search.performTextInput("Kotlin")` | Chỉ những row có title khớp (theo fixture) hiện. |
| `U02` | Hai note cùng title. | `note_row_n1` và `note_row_n3` | Chọn đúng row bằng ID, không nhấn hàng đầu tiên ngẫu nhiên. |
| `U03` | Nhấn row n3. | `note_row_n3.performClick()` | Callback mở `n3` đúng một lần. |
| `U04` | Nhấn yêu thích ở n1. | `favorite_n1.performClick()` | State/description đổi; không mở row. |
| `U05` | Bỏ yêu thích n3. | `favorite_n3.performClick()` | Nhãn chuyển “Đánh dấu yêu thích”. |
| `U06` | Chỉ hiển thị offline. | `offline_only.performClick()` | Switch On, note chưa local bị lọc. |
| `U07` | Chuyển Switch về Off. | `offline_only.performClick()` | Note online xuất hiện lại nếu query khớp. |
| `U08` | Không có kết quả. | Search text lạ. | `notes_empty` xuất hiện, `notes_list` không còn. |
| `U09` | Search text bị thay hoàn toàn. | `performTextReplacement` | Không nối thêm text cũ. |
| `U10` | Kiểm tra label icon. | `onNodeWithContentDescription` | Icon có mô tả hành động rõ. |
| `U11` | Hàng clickable merge text. | Default và `useUnmergedTree=true`. | Test hiểu node cha/con đúng. |
| `U12` | Parent `clearAndSetSemantics`. | Inspect tree. | Con bị xóa semantics không tìm lại được; phát hiện thiết kế sai nếu mất nút. |
| `U13` | Lazy list 60 note. | `notes_list.performScrollToIndex(40)` | `note_row_n41` hiển thị. |
| `U14` | Node ngoài viewport. | `assertExists` vs `assertIsDisplayed` | Không suy DB thiếu note chỉ vì lazy list chưa compose. |
| `U15` | Dialog xóa. | `confirm_delete.performClick()` | Callback delete đúng ID; dialog đóng. |
| `U16` | Dialog hủy. | `cancel_delete.performClick()` | Không có delete callback. |
| `U17` | Từ loading sang loaded. | Fake StateFlow + `runOnIdle`. | Loading mất, row xuất hiện. |
| `U18` | Mất mạng khi lưu. | Fake local save và sync PENDING. | “Đã lưu trên thiết bị”, không nói “Đã đồng bộ”. |
| `U19` | Worker retry. | Fake sync state RETRY_WAIT. | UI “Sẽ thử lại”, vẫn cho sửa note. |
| `U20` | B logout, A login. | StateFlow session. | Không còn node của account trước. |
| `U21` | Font scale lớn. | Device/Compose test config. | Nội dung/action quan trọng vẫn hiển thị hoặc cuộn được. |
| `U22` | Bản dịch thay text. | Locator tag + a11y text/resource checks. | Business test không hỏng vô ích, nhãn TalkBack đúng ngôn ngữ. |
| `U23` | Input bị disable. | `assertIsNotEnabled`. | Test không cố nhập vào disabled field. |
| `U24` | Semantics role sai. | Matcher Role/Button hoặc Switch. | Phát hiện control mất action/role. |
| `U25` | Animation đang chạy. | Compose main clock. | State được assert theo mốc xác định, không sleep. |
| `U26` | Dialog xuất hiện ở window khác. | Print semantics root. | Tìm đúng node của dialog sau khi mở. |
| `U27` | Có nhiều nút “Xóa”. | Tag cho confirm; count matched. | Không có lỗi Multiple nodes/không click nhầm. |
| `U28` | Cần mở note khác nhau ở danh sách reordering. | Key+tag theo note ID. | Test không nhầm theo vị trí index. |
| `U29` | UI save callback nhưng DB lỗi. | Fake repository trả failure. | Không hiện “Đã lưu” sai; draft còn. |
| `U30` | State từ backend đến trễ. | Fake version/session guarded. | Không để response cũ ghi đè màn user mới. |

**Ưu tiên các ca có hợp đồng rõ ràng.** `U01–U10` có thể dùng `createComposeRule` và fake state. `U18–U20` thêm fake repository/ViewModel; `U29–U30` cần mô phỏng lỗi/timing ở tầng dưới. Không bắt một UI test chịu trách nhiệm chứng minh cả cơ chế WorkManager, idempotency backend lẫn animation cùng một lúc.

## 15. Bài thực hành: tìm và thao tác chính xác ghi chú qua semantics

**Bối cảnh:** Bạn phụ trách kiểm thử giao diện NotePocket. Màn `NotesScreen` dùng code ở mục 6, test dùng `createComposeRule` với fake state, không kết nối backend/Room thật. Có bốn ghi chú sau:

| ID | Tiêu đề | Preview | `isFavorite` | `isAvailableOffline` |
| --- | --- | --- | --- | --- |
| `n1` | Ôn Kotlin | StateFlow và Repository | `false` | `true` |
| `n2` | Học Compose | Semantics và UI test | `false` | `false` |
| `n3` | Ôn Kotlin | Room và Flow | `true` | `true` |
| `n4` | Kotlin trên cloud | Đồng bộ WorkManager | `false` | `false` |

Giả định:

- Dữ liệu được đưa trực tiếp vào `NotesScreen` qua state có khả năng kích hoạt recomposition.
- `notes_search` là tag của `OutlinedTextField`, `offline_only` của `Switch`, `notes_list` của `LazyColumn`, `notes_empty` của empty-state.
- Mỗi hàng có tag `note_row_<id>` và IconButton riêng `favorite_<id>`.
- `onOpenNote(id)` ghi ID được mở; `onToggleFavorite(id)` cập nhật đúng phần tử trong fake state.
- Tìm kiếm theo `note.title.contains(query, ignoreCase=true)`; khi chỉ offline, giữ những note có `isAvailableOffline=true`.
- Không có pagination hoặc thay đổi sort trong **timeline chính**. Câu có chữ **“ca độc lập”** dùng dữ kiện riêng, không cộng dồn những thay đổi không được nêu.

**Timeline chính:**

```text
t0  Search query="" và onlyOffline=false.
    Danh sách có bốn note n1,n2,n3,n4.

t1  Người dùng nhập "Kotlin" vào notes_search.
    Chỉ note có title chứa "Kotlin" còn hiển thị.

t2  Người dùng nhấn favorite_n1 một lần.
    Fake state đổi isFavorite(n1) false → true.
    Không có yêu cầu mở ghi chú.

t3  Người dùng bật offline_only.
    Chỉ ghi chú vừa khớp query vừa có offline=true.

t4  Người dùng nhấn note_row_n3.
    Callback nhận openedId="n3".

t5  Người dùng thay query bằng "Không trùng".
    Kết quả lọc rỗng.

t6  Người dùng thay query thành "" và tắt offline_only.
    Danh sách có lại n1,n2,n3,n4.
```

### Câu hỏi thực hành

1. **Cơ sở:** Vì sao `NotesScreen()` là một composable function nhưng test **không** thể dùng `onNodeWithText("NotesScreen")` để tìm chính hàm đó? Cây nào cung cấp node cho Compose UI Test?
2. Ở `t0`, lệnh `onNodeWithText("Ôn Kotlin")` có thể gặp lỗi nào? Vì sao chọn node theo title ở đây không ổn định?
3. Hãy viết lệnh tìm và click **riêng hàng n3** bằng `testTag`. Làm thế nào kiểm tra callback đúng `openedId="n3"`?
4. Ở `t1`, ghi chú nào còn trong danh sách? Viết ba assert kiểm tra n1/n3/n4 xuất hiện và n2 không còn.
5. Ở `t2`, lệnh nào nhấn nút yêu thích của **n1**, sau đó kiểm tra `contentDescription` đổi thành “Bỏ yêu thích”? Vì sao nên kiểm tra thêm `openedId` không đổi?
6. Ở `t3`, note nào còn hiển thị? Hãy viết lệnh kiểm tra Switch đang bật mà **không đọc màu UI**.
7. Ở `t4`, nếu title n1 và n3 đều là “Ôn Kotlin”, cách chọn đúng hàng n3 bằng **ID** quan trọng thế nào?
8. Ở `t5`, nêu điều kiện để `notes_empty.assertIsDisplayed()` đúng và `notes_list.assertDoesNotExist()` đúng.
9. Ở `t6`, làm sao thay hoàn toàn nội dung search field thành chuỗi rỗng? Dùng `performTextInput("")` hay `performTextReplacement("")` tốt hơn? Vì sao?
10. **Merged vs unmerged:** Trong `NoteRow`, Text tiêu đề có thể bị gộp vào Row clickable. Viết matcher tìm Text “Ôn Kotlin” là descendant của `note_row_n3` trong cây unmerged.
11. **Ca độc lập:** một lập trình viên đặt `clearAndSetSemantics { contentDescription = "Ôn Kotlin" }` lên toàn bộ Row chứa IconButton yêu thích. Khi UI test không còn thấy `favorite_n3`, liệu `useUnmergedTree=true` chắc chắn giúp lấy lại node không? Nên sửa thế nào?
12. **Ca độc lập:** Màn có 60 ghi chú `n1…n60` theo thứ tự tăng dần, chỉ một phần đang nằm trong viewport. Muốn test `n41`, nên tìm ngay bằng tag hay cuộn `LazyColumn` trước? Viết một lệnh cuộn.
13. **Ca độc lập:** Có hai nút hiển thị chữ “Xóa” — một ở toolbar, một ở dialog. Nêu cách chọn đúng nút xác nhận bằng semantics và lý do không nên mặc định dùng `onAllNodesWithText("Xóa")[0]`.
14. **Ca độc lập:** Màn fake bắt đầu `isLoading=true` rồi phát `StateFlow` mới chứa n2 và `isLoading=false`. Dùng thao tác nào của ComposeTestRule để phát fake state và kiểm tra loading biến mất mà không dùng `Thread.sleep`?
15. **Ca độc lập:** App thật gọi Room save, nhưng fake repository giả lập **thất bại trước transaction commit**. UI nên hiển thị “Đã lưu trên thiết bị” hay giữ trạng thái chưa lưu? Một semantics test có tự chứng minh DB thật đã commit không?
16. **Ca độc lập:** Sau khi account A logout, account B login, request của A trả về muộn. Những kiểm tra UI/session nào ngăn ghi chú A xuất hiện dưới B? Vì sao `assertDoesNotExist` trên lazy list chưa đủ chứng minh query DB đã phân vùng đúng?
17. Một node có `Modifier.testTag("save_note")` nhưng **không có** `Modifier.clickable`, `Button` hay action click. `performClick()` có nhất thiết thành công không? Tag cung cấp gì?
18. Vì sao `ContentDescription` và `testTag` không thay thế nhau cho nút chỉ có icon? Hãy nêu một cách test **cả action lẫn nhãn accessibility**.
19. **Ca độc lập:** một giá trị sync state chuyển từ PENDING sang SYNCED khi backend ACK, nhưng WorkManager có thể trì hoãn vì offline. Có nên dùng `Thread.sleep(10000)` trong Compose test chờ Worker thật không? Đề xuất cách chia tầng test đáng tin.
20. Lập danh sách ít nhất **tám test cases** đại diện, có tìm kiếm, hai title trùng, click icon không click row, empty state, LazyColumn ngoài viewport, dialog, loading và thay account.

### Tự đối chiếu

**1.** Compose UI Test đọc **semantics tree** với text/contentDescription/testTag/role/action, không tìm theo tên hàm composable. Composition tree và layout tree là cấu trúc khác; `NotesScreen()` không tự tạo Text mang tên hàm.

**2.** `onNodeWithText("Ôn Kotlin")` có thể match **n1 và n3** trong merged/unmerged tree (tùy node), dẫn đến “Multiple nodes found”. Nên dùng `note_row_n1` / `note_row_n3` hoặc matcher có ancestor ID.

**3.** Dùng `composeRule.onNodeWithTag("note_row_n3").performClick()`, sau đó kiểm tra biến fake callback bằng `composeRule.runOnIdle { assertEquals("n3", openedId) }`. Không giả định index là ID.

**4.** Search “Kotlin” khớp **n1, n3, n4**; n2 không khớp. Trong fixture nhỏ, có thể assert `note_row_n1`, `note_row_n3`, `note_row_n4` tồn tại và `note_row_n2.assertDoesNotExist()`. Nếu cần các row phải nhìn thấy, scroll trước khi `assertIsDisplayed()` trên thiết bị nhỏ.

**5.** `composeRule.onNodeWithTag("favorite_n1").performClick()`, sau đó `assertContentDescriptionEquals("Bỏ yêu thích")`. Kiểm tra `openedId` vẫn null chứng minh nhấn control con không vô tình kích hoạt action mở row.

**6.** Khi vẫn tìm “Kotlin” và chỉ offline, còn **n1, n3**; n4 bị lọc vì không offline. Dùng `onNodeWithTag("offline_only").assertIsOn()`, không dựa vào màu Switch.

**7.** Hàng n3 được chọn theo `note_row_n3` (ID). Hai title giống nhau không còn là vấn đề, và khi đổi sort hay thêm note mới, ID vẫn đại diện đúng note cần mở.

**8.** Ở t5 không note nào có title chứa “Không trùng”, nên `visibleNotes.isEmpty()`, UI chỉ dựng `notes_empty` chứ không dựng `notes_list`. Assert tương ứng là `onNodeWithTag("notes_empty").assertIsDisplayed()` và `onNodeWithTag("notes_list").assertDoesNotExist()`.

**9.** Dùng `onNodeWithTag("notes_search").performTextReplacement("")` để **thay toàn bộ** giá trị hiện tại bằng rỗng. `performTextInput("")` không phải thao tác xóa chữ cũ.

**10.** 
```kotlin
composeRule.onNode(
    hasText("Ôn Kotlin") and
        hasAnyAncestor(
            hasTestTag("note_row_n3")
        ),
    useUnmergedTree = true
).assertExists()
```

**11.** Không chắc. `clearAndSetSemantics` **xóa semantics descendants** nên unmerged tree không thể phục hồi những semantics đã bị xóa. Sửa thiết kế bằng clickable/built-in semantics, không clear toàn bộ nhóm có action con; giữ icon action riêng và tag ổn định.

**12.** Trước khi `n41` được compose, tìm trực tiếp thường thất bại. Dùng `onNodeWithTag("notes_list").performScrollToIndex(40)` trong danh sách 60 item zero-based, rồi kiểm tra `note_row_n41` hiển thị.

**13.** Nút dialog có `Modifier.testTag("confirm_delete")`; dùng `onNodeWithTag("confirm_delete").performClick()`. `[0]` phụ thuộc thứ tự semantics/nhánh dialog và dễ click nhầm toolbar.

**14.** Tạo fake `MutableStateFlow`, dùng `composeRule.runOnIdle { fake.publish(loadedState) }` rồi assert `notes_loading.assertDoesNotExist()` và `note_row_n2.assertIsDisplayed()`. Không dùng `Thread.sleep` cho state đã kiểm soát được.

**15.** Nếu Room transaction chưa commit, UI phải **giữ draft/trạng thái chưa lưu** và báo lỗi có thể thử lại; không hiện “Đã lưu”. Semantics test chỉ kiểm tra UI phản ứng với fake result; test Room/repository phải xác minh transaction thật.

**16.** ViewModel nên có session epoch/scope, `flatMapLatest` theo account, repository query theo owner, guard trước khi render kết quả và backend authorization. Assert UI không hiện text A là một phần; với lazy list, A có thể nằm ngoài viewport, nên cần thêm test repository/DAO về `WHERE ownerAccountId = B`.

**17.** Không. `testTag` chỉ gắn **định danh** để tìm, không tạo `OnClick`. Cần nút/clickable hoặc semantics action thích hợp; `assertHasClickAction()` giúp phát hiện mất hành động.

**18.** `testTag` giúp automation ổn định, còn `ContentDescription` mô tả icon cho TalkBack. Có thể dùng `onNodeWithTag("favorite_n1").assertHasClickAction().assertContentDescriptionEquals("Đánh dấu yêu thích")`, sau đó click và kiểm tra trạng thái/description mới.

**19.** Không nên dùng `Thread.sleep(10000)` chờ WorkManager thật; vừa chậm vừa flaky và không kiểm soát được network/quota. Test Compose bằng fake sync state PENDING/SYNCED; test WorkManager với test driver/fake DAO/network, kiểm tra ACK bằng repository/integration riêng; thêm số ít end-to-end có kiểm soát.

**20.** Ví dụ tám test: search Kotlin n1/n3/n4, title trùng chọn đúng n3, favorite n1 không mở note, Switch offline lọc n4, empty state sau query lạ, LazyColumn scroll tới n41, dialog confirm/cancel đúng, fake Loading→Loaded qua StateFlow, cùng các ca A→B không rò state, button disabled, accessibility content description và animation/clock khi cần.

## 16. Sai lầm thường gặp khi viết Compose UI test

| Sai lầm / triệu chứng | Vì sao test sai hoặc dễ lỗi | Cách khắc phục |
| --- | --- | --- |
| Dùng tên hàm `NotesScreen()` để tìm node | Semantics tree không chứa tên composable như text. | Tìm `Text`, tag, content description hoặc matcher. |
| `onNodeWithText("Ôn Kotlin")` gặp nhiều kết quả | n1 và n3 trùng tiêu đề. | Tag ID hoặc scope theo ancestor. |
| Dùng `onAllNodes(...)[0]` mặc định | Thứ tự có thể đổi vì sort, dialog, refactor. | Chọn ID/role/ancestor bền vững. |
| Gắn `testTag` cho mọi container rồi click container không có action | Tag chỉ là thuộc tính, không tạo `OnClick`. | Gắn tag lên clickable/field thực và assert action. |
| Thấy tag trên cây unmerged nhưng tìm mặc định thất bại | Node bị merge vào cha. | In hai cây, dùng `useUnmergedTree` có mục đích hoặc gắn tag đúng node. |
| `clearAndSetSemantics` ở hàng có nút con | Xóa semantics của IconButton/label, giảm accessibility. | Chỉ clear khi thực sự muốn thay subtree; giữ interactive descendants. |
| Coi `testTag` là lời đọc của TalkBack | TestTag không phải `contentDescription`. | Cung cấp role/label/action meaningful cho UI. |
| Icon chỉ đổi màu sau nhấn | State khó phân biệt bằng accessibility hoặc thị lực yếu. | Kết hợp icon/trạng thái/`contentDescription` đúng. |
| Tìm TextField qua text label rồi `performTextInput` | Label Text không có `SetText` action. | Tag trực tiếp vào `OutlinedTextField`. |
| `performTextInput("")` để xóa text | Chuỗi rỗng không thay nội dung cũ. | `performTextReplacement("")`. |
| `assertExists()` để nói người dùng chắc chắn nhìn thấy | Node có thể ngoài viewport hoặc bị che. | `assertIsDisplayed()` khi mục tiêu là hiển thị; kiểm soát viewport. |
| `assertDoesNotExist()` để chứng minh note không ở database | LazyColumn chưa compose item ngoài màn hình. | Test query data riêng, cuộn list nếu cần. |
| Tìm n41 trước khi cuộn `LazyColumn` | Item chưa có semantics node. | `performScrollToIndex` trên container. |
| `performScrollToIndex` trên một Row thường | Row không cung cấp lazy scroll action. | Gọi trên `LazyColumn` có action phù hợp. |
| Test chỉ click, không có assertion hậu quả | Callback không làm gì test vẫn có thể qua. | Assert state/UI/fake repository nhận đúng ID. |
| `mutableListOf` sửa tại chỗ mà UI không đổi | Compose không quan sát thay đổi thường. | `SnapshotStateList`, `State` hoặc Flow phát state mới. |
| `Thread.sleep(5000)` chờ Compose | Chậm, flaky, không phản ánh idling hay latency thực. | `waitForIdle`, fake state, `waitUntil` và controlled clock khi cần. |
| `waitForIdle()` bị hiểu là WorkManager đã ACK | Compose idle khác backend/network idle. | Tách fake UI test khỏi integration WorkManager. |
| Test network thật cho mỗi lần click | Phụ thuộc server, token, Wi-Fi và quota. | Fake repository/controller; vài E2E có môi trường riêng. |
| Search test dùng text tiếng Việt cố định cho mọi build locale | Localization đổi nhãn. | Test theo ngôn ngữ/resource được thiết lập hoặc tag cho hành động. |
| Test không kiểm tra account sau logout | UI state A có thể xuất hiện ở B khi response muộn. | Guard session + repository owner query và test A→B. |
| Dùng `performTouchInput` theo tọa độ bất kỳ cho mọi Button | Phụ thuộc bounds, animation và màn hình. | Dùng `performClick` semantics khi có. |
| Click vào `Text` label thay vì Button | Text không nhất thiết có click action riêng. | Tìm node Button/tag/role/click. |
| Đặt tag theo title chứa nội dung nhạy cảm | Log và tool test có thể lộ text người dùng. | Tag dựa trên ID giả/ổn định, không token hoặc PII. |
| Tin `printToLog` là đúng y hệt ở mọi version | Cấu trúc merge/matcher có thể thay đổi. | Đọc tree thực của build test khi lỗi, không hardcode Node #. |
| Thử Espresso `withId(R.id...)` cho node Compose bất kỳ | Compose testTag không tự là View ID. | Compose Test API; UiAutomator interop khi cần, có cấu hình. |
| Dùng DB in-memory để chứng minh process death recovery | In-memory DB không tồn tại sau khi process đóng. | Test file-backed DB và restart riêng. |
| StateFlow fake không được collect theo lifecycle | UI có thể không emit khi màn dừng hoặc chưa started. | `collectAsStateWithLifecycle` và test lifecycle phù hợp. |
| Bỏ `key` LazyColumn, dùng index làm identity | Reorder/filter khiến row state/hành động nhầm item. | Stable key theo ID và tag theo ID. |
| Chỉ test semantics, không test TalkBack/font scale | Có semantics chưa chắc layout dễ dùng. | Manual/automated accessibility thêm trên thiết bị. |
| Test crash/ANR bị che vì không đợi coroutine đúng chỗ | Lỗi vẫn xảy ra sau khi test kết thúc. | Quản lý test scope/fake, idling và integration boundaries. |

## 17. Checklist trước khi chốt bài kiểm thử và tài liệu tham khảo

Trước khi đưa một Compose UI test vào CI cho NotePocket, kiểm tra:

- **Mục tiêu rõ:** test đang chứng minh UI semantics, ViewModel, Room, WorkManager hay end-to-end? Không đánh đồng các tầng.
- **Dữ liệu giả cô lập:** mỗi test tự tạo note ID, title, favorite/offline status; test không phụ thuộc note thật hoặc trạng thái test trước.
- **Rule đúng:** `createComposeRule()` khi chỉ test Composable; `createAndroidComposeRule<MainActivity>()` khi cần Activity/navigation thật.
- **Locator ổn định:** dùng text/description khi kiểm thử ngữ nghĩa người dùng; dùng testTag cho action/ID ổn định; tránh `[0]` và tọa độ tuyệt đối.
- **Semantics chính xác:** xác định merged/unmerged, role, click, SetText và state; không xóa con bằng `clearAndSetSemantics` vô ý.
- **Assertion có nghĩa:** sau click phải assert callback/hành vi/visible state, không dừng ở việc gửi sự kiện thành công.
- **Input có kiểm soát:** dùng `performTextInput`/`performTextReplacement` đúng mục đích và kiểm tra giá trị cuối.
- **Lazy list:** kiểm tra item được compose/viewport; cuộn container khi cần, không suy dữ liệu không tồn tại từ node chưa render.
- **Dialog và popup:** có tag cho nút xác nhận/hủy; kiểm tra dismiss và không xóa nhầm.
- **Đồng bộ chờ:** dùng fake Flow/repository, Compose clock hoặc test idling; không `Thread.sleep` và không coi Compose idle = server ACK.
- **Offline-first:** UI phân biệt “đã lưu local” với “đã đồng bộ”; fake ACK/retry state và có test Room/WorkManager riêng.
- **Tài khoản:** test A→B và response cũ; không để semantics/UI từ account trước lộ trên màn mới.
- **Accessibility:** icon-only actions có mô tả rõ, Switch có trạng thái, không phụ thuộc màu; có test TalkBack/font scale riêng.
- **Bảo mật:** log semantics/test fixture không chứa token/PII/note thật; không để screenshot/log CI công khai dữ liệu riêng.
- **Thiết bị:** chạy các cấu hình API, màn hình nhỏ/lớn, font scale, bàn phím, ngôn ngữ và rotation cần được hỗ trợ.
- **Chẩn đoán lỗi:** in `onRoot().printToLog(...)` và so merged/unmerged trước khi thêm retry/timeouts.
- **Duy trì:** cập nhật matcher khi UX/semantics thật đổi; không đổi sản phẩm để chỉ làm test cũ “xanh”.
- **Phát hành:** UI test là một tầng bảo đảm trước Google Play; vẫn cần kiểm thử tính năng, hiệu năng, ANR, quyền và dữ liệu người dùng trên thiết bị.

### Ghi nhớ

**UI test trong Compose tìm “ý nghĩa và hành động”, không tìm vị trí pixel hay tên hàm composable.** Hãy bắt đầu với semantics được cung cấp bởi `Text`, `Button`, `TextField`, `Switch`, `LazyColumn` và `Modifier`. Tìm node bằng text, content description, test tag hoặc matcher ghép; thao tác bằng click, nhập và cuộn; sau đó **assert kết quả**.

Khi node “mất”, phải hỏi **đang dùng merged hay unmerged tree**, có bị `clearAndSetSemantics` xóa, đã được lazy list compose hay chưa, và có đang chờ một state bất đồng bộ hay không. Với NotePocket, một bài kiểm thử tốt không nhầm **giao diện đã lưu local** với **đồng bộ server**, không để tài khoản A lộ trên B và không biến network/Worker không ổn định thành phụ thuộc của mọi UI test.

### Tài liệu tham khảo chính thức

- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): tổng quan UI testing trong Jetpack Compose.
- [Android Developers — Compose testing APIs](https://developer.android.com/develop/ui/compose/testing/apis): finder, assertion, action và semantics test.
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics): semantics tree, merge, `Modifier.semantics` và accessibility.
- [Android Developers — Common testing patterns](https://developer.android.com/develop/ui/compose/testing/common-patterns): cách thiết kế test Compose và kiểm tra UI.
- [Android Developers — Synchronize tests](https://developer.android.com/develop/ui/compose/testing/synchronization): Compose clock, idleness, `waitForIdle`, `waitUntil`.
- [Android Developers — UI test interoperability](https://developer.android.com/develop/ui/compose/testing/interoperability): phối hợp Compose với Espresso/UI Automator.
- [Android Developers — Compose testing cheat sheet](https://developer.android.com/develop/ui/compose/testing-cheatsheet): ví dụ ngắn matcher, action, assertion.
- [Android Developers — Semantics matchers](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/package-summary): `onNode`, `hasText`, `hasTestTag`, `hasAnyAncestor` và các action.
- [Android Developers — Compose test rules](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/junit4/package-summary): `createComposeRule`, `createAndroidComposeRule`, `ComposeTestRule`.
- [Android Developers — Lists and grids in Compose](https://developer.android.com/develop/ui/compose/lists): `LazyColumn`, keys và lazy composition.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state hoisting, `remember` và Flow/`collectAsStateWithLifecycle`.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): role, descriptions, touch targets và hỗ trợ trình đọc màn hình.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): UI state và lifecycle scope.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu note, DAO và Flow cần kiểm thử tích hợp riêng.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): kiểm soát constraints/retry độc lập với Compose UI tests.
- [Android Developers — Android testing overview](https://developer.android.com/training/testing): unit, instrumented và integration testing.
