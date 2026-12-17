# Thiết kế selector ổn định và ngữ nghĩa hỗ trợ kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **selector giao diện** là gì, vì sao selector cần biểu diễn đúng **ý nghĩa của thành phần UI** và ổn định trước thay đổi giao diện không liên quan.
2. Phân biệt **ngữ nghĩa hỗ trợ tiếp cận** (role, label, value, state, hint, action) với **định danh dành cho tự động hóa** (test tag, resource ID, accessibility identifier).
3. Thiết kế hợp đồng selector dựa trên **hành động, đối tượng nghiệp vụ và trạng thái**, không phụ thuộc tọa độ, vị trí item, thứ tự bố cục, màu sắc hoặc chuỗi dịch.
4. Tạo selector ổn định cho **Jetpack Compose** với `Modifier.testTag`, semantics, role, state, tree merged/unmerged và Compose UI Test API.
5. Tạo selector cho **Android View/XML** bằng `android:id`, Espresso `withId`, content description có ý nghĩa và xử lý RecyclerView.
6. Tạo identifier bền vững cho **SwiftUI** bằng `.accessibilityIdentifier(...)`, dùng label/value/hint/traits thích hợp cho VoiceOver và XCUITest.
7. Gắn `accessibilityIdentifier` vào đúng control trong **UIKit**, đặc biệt với reusable table/collection cells và trạng thái bất đồng bộ.
8. Xử lý danh sách lặp/ảo hóa, sắp xếp/lọc, navigation, tab, modal, sheet và giao diện thích ứng mà không viết test kiểu “nút thứ ba”.
9. Kiểm các trạng thái **loading, empty, error, offline, disabled, success** bằng semantics/định danh có hợp đồng rõ.
10. Dùng **wait có điều kiện, idling/synchronization** để giảm flaky tests; không che lỗi bằng sleep dài hoặc retry tap vô hạn.
11. Xây bộ **semantic selectors registry**, quy tắc đặt tên, ổn định qua bản phát hành và quy trình thay đổi có review giữa developer, QA và accessibility.
12. Nhận diện **over-tagging, duplicate identifiers, text-only selectors, test-only rendering, hidden accessibility content, leaking PII vào identifier** và các phản mẫu khác.
13. Thiết kế kiểm thử bảo đảm **TalkBack/VoiceOver dùng được thực sự**, không đồng nhất “test tìm thấy nút” với “người dùng đọc màn hình tiếp cận được”.
14. Thiết kế **test fixtures**, ma trận trường hợp biên, tình huống end-to-end và checklist phát hành cho Android/iOS; biết lúc nào UI test không thay thế được unit/API/DB tests.

Bài thuộc chương **Kiểm thử giao diện** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc lựa chọn đa nền tảng. Trọng tâm ở đây là **mối liên hệ giữa selector và ngữ nghĩa thật của giao diện**: bài kiểm thử phải tìm được đúng thành phần mà người dùng cần tương tác, ngay cả khi UI thay đổi cách sắp xếp hoặc ngôn ngữ.

**Nguyên tắc chính:** *Ngữ nghĩa hỗ trợ tiếp cận mô tả thành phần dành cho người dùng; định danh kiểm thử chọn thành phần ổn định cho automation. Hai thứ phối hợp, nhưng không thay thế nhau.* Một `testTag` không tự tạo nút có nhãn dễ hiểu cho TalkBack; một `accessibilityLabel` được dịch sang tiếng Việt có thể giúp VoiceOver nhưng không nên bị dùng làm khóa duy nhất của test chạy nhiều ngôn ngữ.

## 1. Tình huống xuyên suốt: danh sách biên bản và thao tác gửi

Ứng dụng **FieldInspection Mobile** có màn hình danh sách biên bản hiện trường. Người dùng có thể tìm kiếm, lọc theo trạng thái, mở một biên bản, nhập ghi chú rồi bấm **Gửi biên bản**. Nếu đang offline, UI hiển thị **Đang chờ đồng bộ**; khi backend chấp nhận, trạng thái chuyển thành **Đã gửi**. Ứng dụng có bản Android (Compose/Views) và iOS (SwiftUI/UIKit).

### 1.1. Dữ kiện cho ví dụ

| Thành phần | Giá trị minh họa | Kỳ vọng trong kiểm thử |
| --- | --- | --- |
| Account đang dùng | `INSPECTOR-A` thuộc tenant `TENANT-NORTH` | Không hiển thị dữ liệu tenant khác. |
| Biên bản mục tiêu | `INSP-204`, trạng thái `DRAFT`, revision 7 | Có thể mở và gửi nếu hợp lệ. |
| Biên bản khác | `INSP-205`, trạng thái `SUBMITTED` | Không gửi lần nữa theo policy giả định. |
| Biên bản khác tenant | `INSP-900` thuộc `TENANT-SOUTH` | Không xuất hiện trong danh sách của A. |
| Ô tìm kiếm | `inspection.search.input` | Có tên rõ cho người dùng và tag/ID ổn định cho test. |
| Nút mở INSP-204 | `inspection.open.INSP-204` | Không phụ thuộc thứ tự hàng. |
| Ô ghi chú | `inspection.note.input` | Có label riêng, hỗ trợ keyboard/accessibility. |
| Nút gửi | `inspection.submit` | Là button/action, enabled theo trạng thái. |
| Trạng thái chờ | `inspection.sync.pending` | Người dùng và test đều nhận biết đang chờ. |
| Trạng thái thành công | `inspection.sync.success` | UI có text/announcement phù hợp. |
| Giờ test | `2026-12-10T09:00:00Z` | Fake clock cho dữ liệu dễ tái hiện. |

Các giá trị `INSP-204`/`INSP-205` là **ID tổng hợp của ví dụ**, không phải dữ liệu người dùng thật. Khi chạy với backend chung, test phải dùng ID do fixture seeder trả về, được scope theo `run/worker/test case`. Không đưa mã khách hàng, email, số điện thoại hoặc access token vào test IDs.

### 1.2. UI có thể thay đổi mà hành vi không đổi

Ba lần thiết kế:

1. **Điện thoại Android:** một cột, hàng 204 ở đầu.
2. **Máy tính bảng:** hai cột với danh sách bên trái và chi tiết bên phải; hàng 204 được sort xuống thứ bảy.
3. **iPhone tiếng Anh:** chuỗi “Gửi biên bản” đổi thành “Submit report”; phần ô ghi chú vẫn là action/data field tương đương.

Test chọn **hàng đầu tiên**, **x/y**, **text tiếng Việt** có thể thất bại dù nghiệp vụ không đổi. Test chọn **biên bản theo ID bất biến**, thao tác trên **button có vai trò đúng** và kiểm **trạng thái thực** vẫn hợp lệ.

### 1.3. Ba hợp đồng cần giữ

~~~text
BUSINESS CONTRACT:
  Inspector A may submit DRAFT inspection INSP-204.
  Offline action becomes pending, then submitted after server ACK.

ACCESSIBILITY CONTRACT:
  Search field has a comprehensible label and editing role.
  Submit is exposed as an enabled/disabled button.
  Pending/success/error states are perceivable without color only.

AUTOMATION CONTRACT:
  Stable IDs:
    inspection.search.input
    inspection.open.<opaque-inspection-id>
    inspection.note.input
    inspection.submit
    inspection.sync.pending
    inspection.sync.success
  IDs do not depend on locale, row order or visual layout.
~~~

Test ID có thể thay đổi khi **hợp đồng nghiệp vụ thực sự thay đổi**; ổn định không có nghĩa bất biến mãi mãi. Khi thay đổi hợp đồng, phải version/review/update tests có chủ đích thay vì thay ngẫu nhiên khi refactor UI.

### 1.4. Sơ đồ luồng kiểm thử

~~~mermaid
flowchart TD
    A["Seed synthetic inspection INSP-204"] --> B["Open list screen"]
    B --> C["Find search field by stable ID"]
    C --> D["Find inspection by domain ID"]
    D --> E["Open details; verify heading and state"]
    E --> F["Enter note; verify submit enabled"]
    F --> G["Tap Submit while offline"]
    G --> H["Assert pending UI semantics"]
    H --> I["Switch fake network online"]
    I --> J["Wait for synced semantic state"]
    J --> K["Verify submitted and cleanup"]
~~~

**Phạm vi:** UI test xác minh **trải nghiệm người dùng với trạng thái đã được điều khiển**. Quyền trên server, database transaction và idempotency của outbox cần unit/integration/API tests bổ sung; chỉ nhìn thấy nhãn “Đã gửi” không chứng minh backend đã commit thật.

## 2. Selector là hợp đồng lựa chọn phần tử, không phải tọa độ

### 2.1. Selector mô tả cách test tìm đúng thành phần

Trong UI automation, selector là tiêu chí truy vấn **một node/control có ý nghĩa**:

| Loại selector | Ví dụ | Độ bền | Lưu ý |
| --- | --- | --- | --- |
| Test tag/ID ổn định | `inspection.submit` | Cao khi quản lý hợp đồng | Không tự cung cấp accessibility label. |
| Native resource ID | Android `R.id.submitInspection` | Cao với View UI | Phải gắn đúng control, tránh trùng ID scope. |
| Accessibility identifier | iOS `inspection.submit` | Cao khi quản lý đúng | Không tự cung cấp VoiceOver label. |
| Role + accessible name | Button + “Gửi biên bản” | Tốt cho kiểm semantic/UX | Name dịch theo locale và có thể đổi wording. |
| Text chính xác | `"Gửi biên bản"` | Thấp khi i18n/copy đổi | Dùng khi mục tiêu thực sự kiểm nội dung. |
| Vị trí phần tử | Hàng thứ 3, child thứ 2 | Rất thấp | Vỡ khi sort/filter/adaptive UI. |
| Tọa độ pixel | Tap (182, 703) | Rất thấp | Vỡ theo kích thước, keyboard, font, safe area. |
| Hierarchy path | Root/LinearLayout[2]/Button[3] | Thấp | Ràng buộc cấu trúc nội bộ. |

Không có một selector “tối ưu tuyệt đối” cho mọi tình huống. **Test business flow** thường ưu tiên stable ID + scope; **test accessibility** cần role/name/value/state và đôi khi phải kiểm label hiển thị; **test nội dung** cần xác minh đúng text hoặc accessible announcement trong locale được thiết lập.

### 2.2. Một tag có thể đúng nhưng đặt sai control

Phản mẫu:

~~~text
Button container (clickable)
  Text("Gửi biên bản") [tag=inspection.submit]
~~~

Test query tag trên `Text` rồi tap có thể dựa vào việc click action được merge từ cha hoặc thất bại ở unmerged tree. Đúng hơn, gắn selector lên **node thực hiện hành động** (button) và để text/label mang nội dung người dùng.

### 2.3. Selector ổn định là đủ ba thuộc tính

1. **Có ý nghĩa:** `inspection.submit` nói rõ action và màn hình/domain.
2. **Duy nhất trong scope:** trên màn hình chi tiết chỉ có một submit button đang hoạt động. Nếu có nhiều forms, cần prefix theo form/instance.
3. **Không phụ thuộc presentation:** không chứa chỉ số hàng, màu sắc, text được dịch, giá trị thời gian, PII hoặc token.

Một selector trùng giữa hai scenes/windows có thể vẫn hợp lệ **nếu truy vấn được scope theo scene/window**; nếu UI test toàn app chưa scope, cần phân biệt instance hoặc container trước khi query.

## 3. Accessibility semantics: ý nghĩa với người dùng và automation

### 3.1. Semantics cần trả lời những gì?

Một control có thể diễn tả:

| Thuộc tính | Câu hỏi của người dùng/công cụ | Ví dụ |
| --- | --- | --- |
| **Role/trait** | Đây là nút, trường nhập, checkbox, switch hay heading? | `Button` cho “Gửi biên bản”. |
| **Label/name** | Tôi đang tương tác với cái gì? | “Gửi biên bản”. |
| **Value** | Giá trị hiện tại là gì? | Ghi chú “Đã chụp ảnh”; tiến độ “2 trên 5”. |
| **State** | Đã chọn, bị vô hiệu hóa, đang tải, mở rộng? | Submit disabled khi note không hợp lệ. |
| **Hint** | Hành động sẽ làm gì nếu không hiển nhiên? | “Gửi biên bản khi có kết nối”. |
| **Action** | Có thể bấm, chỉnh, cuộn hoặc chọn? | Submit click/tap action. |
| **Grouping/heading** | Các thành phần liên quan tới đâu? | Heading “Chi tiết biên bản”. |
| **Announcement** | Thay đổi không do focus gây ra có được thông báo? | “Biên bản đang chờ đồng bộ”. |

Một label chính xác không thể thay việc **role/action phải đúng**. Ví dụ một `Text` trông giống nút nhưng không khai báo click/role có thể không dùng được với keyboard, Switch Control hoặc một số automation queries.

### 3.2. Các thuộc tính có vai trò khác nhau

**Android Jetpack Compose**

- `Modifier.testTag`: dấu chọn ổn định trong Compose test semantics; **không phải label được TalkBack đọc thay cho nội dung**.
- `contentDescription`, text semantics: mô tả **người dùng nghe/đọc**; cần localize.
- `role`, `stateDescription`, `selected`, `toggleableState`: hỗ trợ xác định ý nghĩa/trạng thái.
- `mergeDescendants`/`clearAndSetSemantics`: thay đổi cây semantics, cần hiểu ảnh hưởng đến cả người dùng accessibility và test.

**iOS SwiftUI/UIKit**

- `accessibilityIdentifier`: ID chọn ổn định cho UI testing.
- `accessibilityLabel`: tên đọc bởi VoiceOver, có thể localize.
- `accessibilityValue`, `accessibilityHint`, `accessibilityAddTraits`: thông tin/trạng thái/hướng dẫn bổ sung.
- Container/children grouping quyết định thứ tự và phạm vi focus.

Đừng dùng text “inspection.submit” làm nhãn hiển thị/đọc cho người dùng chỉ để test dễ chọn. Đó là một ID kỹ thuật, không phải ngôn ngữ giao tiếp.

### 3.3. Test có selector ổn định chưa chắc tiếp cận được

Ví dụ nút chỉ có biểu tượng máy bay giấy:

~~~text
Test identifier: inspection.submit      (automation finds it)
Accessible label: missing                (VoiceOver cannot name it)
Enabled state: not exposed correctly     (user does not know disabled)
Visible status: color changed only       (status not perceivable)
~~~

UI test vẫn có thể nhấn nút bằng ID và pass, trong khi người dùng đọc màn hình không hiểu. Do đó cần **một nhánh kiểm accessibility semantics** chứ không chỉ tăng số lượng test tags.

## 4. Đặt tên selector: hệ thống đủ ổn định để review và bảo trì

### 4.1. Mẫu tên khuyến nghị

~~~text
<feature>.<screen-or-area>.<element-or-action>[.<stable-entity-key>]
~~~

Áp dụng:

~~~text
inspection.list
inspection.search.input
inspection.filter.status
inspection.open.INSP-204
inspection.detail.heading
inspection.note.input
inspection.submit
inspection.sync.pending
inspection.sync.success
inspection.sync.error
inspection.retry
~~~

Mẫu là **quy ước nhóm**, không phải cú pháp bắt buộc của Android/iOS. Dấu chấm trong ID không có tác động đến semantics; hãy chọn quy ước nhất quán, kiểm trùng và tránh dùng thông tin người dùng nhạy cảm làm suffix.

### 4.2. Định danh entity phải có tính ổn định

Danh sách có thể đổi thứ tự vì:

- Người dùng search/filter/sort.
- Backend trả phân trang.
- Có item mới từ đồng bộ offline.
- Giao diện chuyển từ List sang Grid hoặc 2-pane.

ID phải dựa trên **identity nghiệp vụ ổn định** (synthetic ID trong test, opaque record ID trong production), không dựa index:

~~~text
GOOD:
  inspection.open.<stable-inspection-id>

BRITTLE:
  inspection.row.0.open
  secondRowSubmitButton
  greenButtonBottomRight
~~~

Với ID user-generated nhạy cảm, có thể gán **opaque test-safe key/ID nội bộ**, không đưa email/phone/địa chỉ vào accessibility tree. Đừng tự biến hash ID thành một secret; identifier thường có thể được introspect qua accessibility/test tooling.

### 4.3. Phân biệt scope màn hình và entity instance

Một màn hình chi tiết chỉ có một nút submit có thể dùng `inspection.submit`; nhưng nếu một tablet hiển thị **hai biên bản song song** trong hai panels, ID này sẽ trùng. Các phương án:

- Đặt selector ở container riêng như `inspection.detail.<record-id>` và query nút con trong container đúng.
- Hoặc đưa ID record vào action: `inspection.submit.<record-id>` nếu nhiều nút cùng tồn tại.
- Với iOS nhiều scenes/windows, scope query theo window/scene nếu framework cho phép và test fixture biết scene nào active.
- Với một sheet/modal, kiểm sheet container đúng trước khi query item cùng tên.

Định danh **chỉ cần duy nhất trong query scope**, không cần mọi instance toàn ứng dụng có string khác nhau, nhưng team phải biết scope đó.

### 4.4. Quản trị thay đổi

Khi đổi tên màn hình, team không nhất thiết phải đổi `inspection.submit`. Khi action đổi nghĩa từ “submit” sang “save draft” thì phải đổi selector/API test kỳ vọng có chủ đích:

1. Review UX/semantics.
2. Chọn ID mới theo business contract.
3. Cập nhật registry và automated tests trong cùng thay đổi.
4. Kiểm i18n/accessibility.
5. Với hệ thống automation phát hành độc lập, có cửa sổ tương thích/versioning hợp lý.

Tránh auto-generate test ID từ tên class, đường dẫn file hoặc auto-assigned indexes: một refactor vô hại có thể làm đứt hàng trăm tests.

## 5. Android Jetpack Compose: ngữ nghĩa, testTag và vai trò

### 5.1. Compose test truy vấn cây semantics

Trong Compose, UI không phải một cây `View` truyền thống cho từng Composable. Compose UI Test chủ yếu truy vấn **semantics tree**; mỗi thành phần có thể cung cấp text, label, action, role, state và test tag. Do đó test **không nên dựa vào thứ tự composable trong source** hoặc một đường đi qua nhiều hàm layout.

Các kỹ thuật chính:

| API | Vai trò | Lưu ý |
| --- | --- | --- |
| `Modifier.testTag("inspection.submit")` | Đặt khóa chọn ổn định trên node semantics | Không tạo accessible label. |
| `Modifier.clickable(role = Role.Button, ... )` | Cung cấp click action và role phù hợp | Dùng khi xây button tùy biến; Button Material đã có semantics tương ứng. |
| `Modifier.semantics { ... }` | Bổ sung state/description/heading/test metadata | Không che mất role/child actions. |
| `onNodeWithTag(...)` | Tìm node có test tag | Kiểm đúng merged/unmerged tree và uniqueness. |
| `onNodeWithText(...)` | Kiểm text được hiển thị/semantics | Phù hợp content tests; phụ thuộc locale. |
| `assertHasClickAction()` | Kiểm node thực sự có click action | ID tồn tại nhưng action thiếu sẽ bị phát hiện. |
| `assertIsEnabled()` | Kiểm trạng thái enabled trong semantics | Cần test cả nhánh disabled. |

Không biến `contentDescription = "inspection.submit"` thành test ID. Người dùng TalkBack sẽ nghe một chuỗi kỹ thuật vô nghĩa. Dùng `testTag` cho automation và label tiếng Việt/tiếng Anh phù hợp cho người dùng.

### 5.2. Ví dụ Compose: ô nhập và nút Submit có selector đúng

Đoạn mã dùng Jetpack Compose Material 3 trong module Android đã cấu hình Compose:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun InspectionEditor(
    onSubmit: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    var note by remember { mutableStateOf("") }
    val canSubmit = note.isNotBlank()

    Column(modifier.padding(16.dp)) {
        OutlinedTextField(
            value = note,
            onValueChange = { note = it },
            label = { Text("Ghi chú") },
            modifier = Modifier.testTag("inspection.note.input")
        )
        Button(
            onClick = { onSubmit(note) },
            enabled = canSubmit,
            modifier = Modifier.testTag("inspection.submit")
        ) {
            Text("Gửi biên bản")
        }
    }
}
~~~

Các chuỗi hiển thị được viết trực tiếp để ví dụ dễ đọc; app production cần chuyển sang **localized string resources**. `OutlinedTextField` có label “Ghi chú” để người dùng hiểu trường nhập; `testTag` đặt trên chính text field. `Button` mang click/disabled semantics, tag đặt trên button **không đặt riêng trên chữ “Gửi biên bản”**.

### 5.3. Unit-like Compose UI test có state thật nhưng không có backend

~~~kotlin
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class InspectionEditorUiTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun submitIsDisabledUntilNoteIsEntered() {
        val submitted = mutableListOf<String>()
        rule.setContent {
            InspectionEditor(onSubmit = { submitted += it })
        }

        rule.onNodeWithTag("inspection.submit")
            .assertIsDisplayed()
            .assertIsNotEnabled()

        rule.onNodeWithTag("inspection.note.input")
            .performTextInput("Đã kiểm tra thiết bị")

        rule.onNodeWithTag("inspection.submit")
            .assertIsEnabled()
            .performClick()

        assertEquals(listOf("Đã kiểm tra thiết bị"), submitted)
    }
}
~~~

**Kết luận hợp lệ:** thao tác nhập liệu làm thay đổi trạng thái enabled, và click gọi callback đúng một lần trong test này. **Chưa thể kết luận** HTTP được gửi, Room đã lưu outbox hay backend đã xác minh quyền. Những hành vi đó cần test ở tầng tương ứng.

### 5.4. Node test tag phải nằm đúng vị trí có action

Một button tự xây từ `Row` và icon/text:

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Text
import androidx.compose.ui.semantics.Role

@Composable
fun CustomSubmitButton(onClick: () -> Unit) {
    Row(
        modifier = Modifier
            .testTag("inspection.submit")
            .clickable(
                role = Role.Button,
                onClick = onClick
            )
    ) {
        Text("Gửi biên bản")
    }
}
~~~

Ví dụ có semantics cho role và click nhưng **chưa có padding, kích thước mục tiêu chạm hoặc disabled handling**. Ở production ưu tiên sử dụng Material `Button` có sẵn để giữ accessibility behavior chuẩn. Test nên xác minh `assertHasClickAction()`, khả năng focus/keyboard và touch target, không chỉ tìm thấy testTag.

### 5.5. Khi cần test trạng thái, hãy biểu diễn trong semantics

Ví dụ trạng thái đồng bộ của biên bản:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun PendingSyncStatus() {
    Text(
        text = "Đang chờ đồng bộ",
        modifier = Modifier
            .testTag("inspection.sync.pending")
            .semantics {
                liveRegion = LiveRegionMode.Polite
            }
    )
}
~~~

`liveRegion` có thể giúp hệ thống accessibility thông báo thay đổi text. Nó không tự đảm bảo TalkBack sẽ đọc đúng một lần trong mọi điều kiện, nên cần manual/accessibility QA ở thiết bị. Nếu UI cập nhật rất nhanh nhiều lần, không nên bắn hàng loạt thông báo gây nhiễu.

### 5.6. Role và state quan trọng hơn icon màu

Một switch “Chỉ hiện bản nháp” cần được triển khai như toggleable/switch có trạng thái `checked` rõ, không chỉ thay màu background khi người dùng bấm. Nếu dùng Compose `Switch`, component đã cung cấp semantics phù hợp; thêm label/grouping nếu cần, không tùy tiện ghi đè toàn bộ semantics bằng `clearAndSetSemantics` khiến control mất action.

## 6. Compose merged/unmerged semantics tree và lỗi selector ẩn

### 6.1. Vì sao có merged semantics?

Compose có thể **gộp** text/icon/children để người dùng accessibility xem như một control, ví dụ button có icon + text. Compose test mặc định thường dùng **merged tree**; test có thể yêu cầu `useUnmergedTree = true` để truy vấn các nodes chi tiết hơn.

~~~text
Visual composition:
  Button (tag=inspection.submit, click action)
    Icon
    Text("Gửi biên bản")

Merged semantics:
  Button node, label/text/action (often combined)

Unmerged semantics:
  Button node
    Icon node (depending on semantics)
    Text node
~~~

Không giả cây chính xác sẽ luôn giống sơ đồ trong mọi phiên bản Compose/Material. Mục tiêu là **truy vấn control ổn định ở node có contract**.

### 6.2. Chẩn đoán tree trước khi sửa test

Nếu test `onNodeWithTag("inspection.submit")` thất bại dù UI trông có nút, kiểm:

- Tag đặt trên parent hay child?
- Node có bị merge hay clear semantics?
- Có nhiều phần tử trùng tag ở các panes/windows không?
- Item chưa được compose vì nằm ngoài viewport LazyColumn?
- Có loading/permission overlay che tương tác?
- Node đã bị dispose do navigation/state change chưa?

Có thể dùng test debug semantics tree:

~~~kotlin
import androidx.compose.ui.test.printToLog

rule.onRoot().printToLog("INSPECTION_SEMANTICS")

// Use sparingly to diagnose an unmerged child:
rule.onNodeWithTag(
    "inspection.submit",
    useUnmergedTree = true
)
~~~

**Chú ý:** `printToLog` có thể ghi accessible text trong tree, bao gồm nội dung nhạy cảm nếu test dùng dữ liệu thật. Chỉ debug với synthetic fixtures, không đổ cả accessibility tree chứa PII/secret vào CI logs. Và việc dùng unmerged tree để “test pass” **không thay thế** kiểm tra rằng screen reader thực sự thấy control ở merged presentation mong muốn.

### 6.3. Không dùng clearAndSetSemantics như bản vá selector

`clearAndSetSemantics` thay semantics của node và descendants theo cách API quy định. Nếu lạm dụng:

- Text label có thể biến mất với TalkBack.
- Switch/action con không được expose đúng.
- Automation chỉ tìm thấy một node parent nhưng không điều khiển được child action.
- Accessibility focus có thể khó đoán.

Chỉ dùng khi muốn **chủ đích xây một semantic unit hoàn chỉnh** và đã cung cấp đủ label/role/state/actions cần thiết; cần test TalkBack/VoiceOver tương ứng, không chỉ test ID.

### 6.4. Dùng custom semantics ở đâu?

Ví dụ một progress indicator tùy biến hiển thị “3/5 phiếu đã gửi” cần progress semantics phù hợp thay vì chỉ `Text("60%")` khó hiểu. Với status chứa timestamp hoặc một badge màu, hãy expose **stateDescription/value** mô tả ngữ nghĩa (“Đang chờ đồng bộ”, “Gửi thất bại”), không biến status thành một button giả để automation dễ tap.

### 6.5. Compose tags đối với UIAutomator

`Modifier.testTag` được Compose testing APIs nhận biết. Khi automation chạy **ngoài Compose test infrastructure** bằng UIAutomator, testTag không phải lúc nào cũng xuất hiện như Android `resource-id` theo mặc định. Compose có tùy chọn semantics `testTagsAsResourceId` trên subtree (tùy phiên bản Compose hỗ trợ) để đưa test tags qua bridge thích hợp.

Không bật/tùy biến bridge mà chưa thử trên đúng bản Compose/UIAutomator của dự án. Nếu dùng **Espresso trên màn hình Compose**, nên chọn Compose test APIs hoặc giải pháp hybrid được framework hỗ trợ, tránh giả mọi composable đều là `android.view.View` riêng.

## 7. Android XML/View: resource IDs, Espresso và RecyclerView

### 7.1. Với View UI, ưu tiên resource ID ổn định

Ví dụ layout XML:

~~~xml
<Button
    android:id="@+id/inspection_submit"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/inspection_submit" />
~~~

Espresso test:

~~~kotlin
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.isEnabled
import androidx.test.espresso.matcher.ViewMatchers.withId
import org.junit.Test

@Test
fun submitButtonIsEnabledWhenFormIsValid() {
    // Precondition: the test Activity is launched with a
    // valid synthetic inspection fixture and completed note.
    onView(withId(R.id.inspection_submit))
        .check(matches(isEnabled()))
        .perform(click())
}
~~~

Đây là snippet đặt trong một Android instrumentation test class **đã cấu hình ActivityScenario/runner và fixture**. Một test đầy đủ cần setup Activity rồi assert kết quả callback/UI/DB; `isEnabled` và `click` đơn thuần không chứng minh server đã nhận biên bản.

### 7.2. Android ID và accessibility label không phải một

- `android:id` là resource identifier dùng để truy vấn View/automation.
- `android:text` là nội dung hiển thị; nên dùng localized string resource.
- `android:contentDescription` dùng khi control như icon button cần accessible name; không gán cùng một mô tả máy móc lên mọi text field.
- `View.setSelected/setEnabled`, accessibility delegate/traits phải thể hiện trạng thái thực.

Với `ImageButton` chỉ có icon, hãy dùng content description dễ hiểu kiểu “Mở bộ lọc”; với một nút đã có text và label mặc định đủ rõ, không thêm content description thừa gây đọc lặp. ID không thay semantics của OS.

### 7.3. RecyclerView: cùng layout resource ID trên nhiều rows

Mọi row trong `RecyclerView` có thể chứa child button `R.id.inspection_open`. Đây là **ID giống nhau ở nhiều item**, nên `onView(withId(...))` toàn màn hình có thể khớp nhiều views. Cần scope theo row mang **stable inspection ID**.

Chiến lược:

1. Adapter nhận item có `inspection.id` bền.
2. Trong `onBindViewHolder`, gắn keyed tag/metadata cho row bằng ID đó, hoặc expose một matcher theo row domain key.
3. Dùng `RecyclerViewActions.actionOnItem` với matcher có scope (hỗ trợ scroll tới item).
4. Tìm đúng nút trong row thay vì chọn child button cùng resource ID trên toàn screen.
5. Khi view holder reuse, **cập nhật identifier/label/state mỗi lần bind**; không để ID của item trước còn lại.

~~~kotlin
// Schematic: the project defines R.id.test_inspection_id
// as a keyed tag resource, and the adapter binds:
holder.itemView.setTag(
    R.id.test_inspection_id,
    inspection.id
)

// RecyclerViewActions uses a custom matcher that checks
// row.getTag(R.id.test_inspection_id) == desiredId.
// Reusing child index or adapter position is not the
// correct selector for identity-based business tests.
~~~

Không dùng `position==0` nếu test thực sự cần “biên bản INSP-204”; vị trí 0 chỉ phù hợp khi **bài test muốn kiểm chính sách sắp xếp**. Nếu test muốn kiểm một item cụ thể, hãy dùng entity ID/adapter stable IDs có hợp đồng.

### 7.4. Espresso và UIAutomator khác phạm vi

| Công cụ Android | Phạm vi phù hợp | Giới hạn |
| --- | --- | --- |
| Compose UI Test | Compose semantics nodes, state/action | Không tự kiểm OS dialog ngoài ứng dụng. |
| Espresso | View hierarchy và app UI instrumentation | Cần integration đúng khi màn hình Compose/hybrid. |
| UIAutomator | Tương tác xuyên app/system UI khi cần | IDs/semantics visibility khác; dễ bị ảnh hưởng OS/version. |
| Screenshot/golden tests | Pixel appearance, typography/layout | Không tự chứng minh role, screen reader labels hay action. |

Một test click bằng tọa độ trên system permission dialog có thể bị vỡ theo OS locale/API level; dùng framework có khả năng truy vấn system UI/permission state phù hợp hoặc setup trạng thái quyền bằng test orchestration, thay vì cố tap cùng tọa độ trên mọi thiết bị.

### 7.5. Hybrid Compose + View

Nếu một màn hình dùng `ComposeView` trong `Fragment`, có thể cần cả Compose test rule và Espresso với synchronization hỗ trợ. Không giả `testTag` của node Compose sẽ được `withId` Espresso tìm như native View ID. Hãy chọn một **chiến lược query theo đúng công nghệ của control**, và kiểm đường navigation qua ranh giới hybrid bằng một số integration tests có chủ đích.

## 8. iOS SwiftUI: accessibilityIdentifier khác accessibilityLabel

### 8.1. SwiftUI cần hai hợp đồng song hành

SwiftUI cung cấp modifier hỗ trợ tiếp cận; điều quan trọng:

- `.accessibilityIdentifier("inspection.submit")` là khóa automation, không phải text cho VoiceOver.
- `Button("Gửi biên bản", action: ...)` thường có accessible name từ label; nếu chỉ là icon, cần label rõ.
- `.accessibilityValue(...)` thể hiện giá trị/trạng thái phù hợp, không nhét dữ liệu debug.
- `.accessibilityHint(...)` giải thích hành động phức tạp, không lặp lại toàn bộ label.
- `.accessibilityElement(children: ...)` điều khiển grouping/focus, ảnh hưởng node mà XCUITest truy vấn.

Không nên gắn cùng identifier `inspection.submit` lên cả button, icon và text label của nó. XCUITest có thể thấy nhiều matches hoặc chọn node không có tap action.

### 8.2. SwiftUI Form với identifier ổn định

~~~swift
import SwiftUI

struct InspectionEditorView: View {
    @State private var note = ""
    let onSubmit: (String) -> Void

    private var canSubmit: Bool {
        !note.trimmingCharacters(
            in: .whitespacesAndNewlines
        ).isEmpty
    }

    var body: some View {
        Form {
            TextField("Ghi chú", text: $note)
                .accessibilityIdentifier(
                    "inspection.note.input"
                )

            Button("Gửi biên bản") {
                onSubmit(note)
            }
            .disabled(!canSubmit)
            .accessibilityIdentifier(
                "inspection.submit"
            )
        }
    }
}
~~~

**Giới hạn:** Strings là ví dụ tiếng Việt; ứng dụng thật dùng `Localizable.strings/String Catalog` phù hợp. `TextField` một dòng được dùng để test API nhập liệu đơn giản; nếu triển khai ghi chú đa dòng bằng `TextEditor`, loại XCUITest element có thể khác (`textViews` thay vì `textFields`). Identifier vẫn giữ ý nghĩa `inspection.note.input`, nhưng test cần query đúng control thực.

### 8.3. Trạng thái đồng bộ có semantics riêng

~~~swift
import SwiftUI

enum InspectionSyncPhase {
    case idle
    case pending
    case submitted
    case failed
}

struct InspectionSyncStatusView: View {
    let phase: InspectionSyncPhase

    var body: some View {
        switch phase {
        case .idle:
            EmptyView()
        case .pending:
            Text("Đang chờ đồng bộ")
                .accessibilityIdentifier(
                    "inspection.sync.pending"
                )
        case .submitted:
            Text("Đã gửi")
                .accessibilityIdentifier(
                    "inspection.sync.success"
                )
        case .failed:
            Text("Không đồng bộ được")
                .accessibilityIdentifier(
                    "inspection.sync.error"
                )
        }
    }
}
~~~

Selector cho **trạng thái được render** tách biệt để test kiểm node đang tồn tại. Với VoiceOver, nếu trạng thái đổi khi focus ở chỗ khác, có thể cần cơ chế announcement phù hợp với framework và thời điểm; **không** gửi announcement mỗi lần SwiftUI body re-render. Hãy kiểm thực tế trên thiết bị/VoiceOver để bảo đảm người dùng biết thay đổi chứ không chỉ XCUITest thấy `staticText`.

### 8.4. Phân biệt value, label và accessibility identifier

Giả sử có một progress bar “3 trong 5 biên bản được đồng bộ”:

~~~text
identifier = inspection.sync.progress
label      = Tiến độ đồng bộ
value      = 3 trong 5 biên bản
role       = progress indicator, where supported by control
~~~

Không ghép `3/5` vào identifier vì value thay đổi sẽ tạo selector mới. Dùng native `ProgressView` khi có thể và cung cấp label/value phù hợp; test accessibility phải kiểm việc giá trị được diễn đạt chứ không kiểm chỉ màu thanh.

### 8.5. SwiftUI grouping có thể ảnh hưởng queries

`.accessibilityElement(children: .combine)` có thể biến nhiều thành phần thành một semantic unit. Đây là điều hữu ích cho một thẻ thông tin chỉ đọc, nhưng nếu thẻ có **hai nút hành động độc lập** (Mở và Xóa), gộp thiếu cân nhắc có thể làm mất đường focus hoặc khiến XCUITest không tìm thấy từng button.

Quy tắc: dùng grouping để cải thiện **trải nghiệm người đọc màn hình**, và giữ action được expose rõ. Khi test “fix” bằng cách chuyển mọi query sang `descendants(matching: .any)`, hãy xem lại cây accessibility thực, không che lỗi ngữ nghĩa.

## 9. XCUITest: query bằng identifier, xác minh semantics và trạng thái

### 9.1. Một UI test iOS có fixture rõ

~~~swift
import XCTest

final class InspectionEditorUITests: XCTestCase {
    func testSubmitButtonEnablesAfterTypingNote() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-ui-testing",
            "-fixture",
            "inspection-draft"
        ]
        app.launch()

        let note = app.textFields[
            "inspection.note.input"
        ]
        XCTAssertTrue(
            note.waitForExistence(timeout: 5)
        )

        let submit = app.buttons[
            "inspection.submit"
        ]
        XCTAssertTrue(
            submit.waitForExistence(timeout: 5)
        )
        XCTAssertFalse(submit.isEnabled)

        note.tap()
        note.typeText("Đã kiểm tra thiết bị")

        XCTAssertTrue(submit.isEnabled)
        submit.tap()

        // Additional assertion: an injected onSubmit callback,
        // local pending status or an appropriate result screen
        // must become observable. Tap alone is not success.
    }
}
~~~

**Điều kiện thực thi:** launch arguments chỉ có tác dụng khi app test harness thật sự xử lý để seed fixture; chúng **không tự tạo dữ liệu** trong iOS. Code trên chưa có assertion sau Submit nên là **mẫu minh họa lựa chọn/điều khiển**, chưa là full E2E; bài hoàn chỉnh phải kiểm `inspection.sync.pending` hoặc state mong đợi bằng test fixture. Khi keyboard che nút, test cần điều chỉnh focus/scroll có mục đích, không lén tap tọa độ.

### 9.2. Một test hoàn chỉnh hơn cho pending state

Nếu test build đưa network adapter vào trạng thái `OFFLINE` và app đã stage outbox:

~~~swift
func assertPendingStatus(in app: XCUIApplication) {
    let pending = app.staticTexts[
        "inspection.sync.pending"
    ]
    XCTAssertTrue(
        pending.waitForExistence(timeout: 5)
    )
    XCTAssertTrue(pending.exists)
}
~~~

Lưu ý `waitForExistence(timeout:)` chỉ chờ **phần tử tồn tại**, chưa đảm bảo nhìn thấy trên màn hình và bấm được. Với action, phải xét `isHittable`, scroll và overlay; với hidden/offscreen status phải dùng assertion phù hợp mục tiêu test.

### 9.3. Role là một phần của truy vấn

~~~swift
let app = XCUIApplication()

// Prefer a button query for an interactive action:
let submit = app.buttons["inspection.submit"]

// For a read-only message, query static text:
let pending = app.staticTexts[
    "inspection.sync.pending"
]
~~~

Nếu một refactor làm button thành `staticText` vẫn mang cùng identifier, query `app.buttons[...]` sẽ thất bại: đây có thể là **tín hiệu có ích** vì role/action đã bị thay. Không luôn dùng `app.descendants(matching: .any)` chỉ để bỏ qua role.

### 9.4. Đừng chọn UI bằng localized string để kiểm logic cơ bản

Phản mẫu:

~~~swift
app.buttons["Gửi biên bản"].tap()
~~~

Khi app chạy tiếng Anh, nhãn đổi thành “Submit report”. Với test business flow nên dùng `app.buttons["inspection.submit"]`. Tuy nhiên **bài test bản địa hóa** vẫn cần kiểm label hiển thị/VoiceOver tiếng Việt và tiếng Anh, chẳng hạn:

~~~swift
XCTAssertEqual(
    app.buttons["inspection.submit"].label,
    "Gửi biên bản"
)
~~~

Assert label này phải chạy trong **fixture đã cấu hình locale tiếng Việt**, không dùng như điều kiện cho test business chạy mọi locale.

### 9.5. Đợi điều kiện, không chờ số giây tùy tiện

~~~swift
let success = app.staticTexts[
    "inspection.sync.success"
]
XCTAssertTrue(
    success.waitForExistence(timeout: 8)
)
~~~

Thời hạn 8 giây là **timeout test minh họa**, không là SLA sản phẩm; với test offline phải có cách điều khiển reconnect/ACK để không phụ thuộc Internet ngẫu nhiên. Nếu điều kiện không thể hoàn tất do backend lỗi, test cần fail kèm dữ liệu chẩn đoán đã giảm PII thay vì retry tap liên tục.

### 9.6. Kiểm cả duy nhất và state

Khi một selector dự kiến duy nhất, có thể kiểm:

~~~swift
let matches = app.buttons.matching(
    identifier: "inspection.submit"
)
XCTAssertEqual(matches.count, 1)

let button = matches.firstMatch
XCTAssertTrue(button.exists)
~~~

Nếu app có nhiều scene hoặc nhiều panel giống nhau, **không được ép count=1 trên toàn app** nếu giao diện thực sự có hai nút Submit. Lúc đó scope query theo container/scene hoặc ID instance như đã thiết kế ở mục 4; sai là **query scope**, không phải sản phẩm nhất thiết có lỗi.

## 10. UIKit: reuse, accessibilityIdentifier và các thành phần lồng nhau

### 10.1. Gắn identifier trên UIView thực sự điều khiển

Trong UIKit:

~~~swift
import UIKit

final class InspectionDetailViewController:
    UIViewController {

    @IBOutlet private weak var submitButton: UIButton!
    @IBOutlet private weak var noteTextField: UITextField!

    override func viewDidLoad() {
        super.viewDidLoad()

        submitButton.accessibilityIdentifier =
            "inspection.submit"
        noteTextField.accessibilityIdentifier =
            "inspection.note.input"

        // Set localized visible title and accessibility label
        // using the app's localization resources.
        submitButton.setTitle(
            "Gửi biên bản",
            for: .normal
        )
        noteTextField.accessibilityLabel = "Ghi chú"
    }
}
~~~

**Điều kiện:** Đây là ví dụ storyboard/IBOutlet nên các outlets cần được kết nối trong dự án; không thể chạy nguyên vẹn nếu controller chưa có storyboard. `UIButton` đã có button traits, không nên thêm các traits tùy tiện chỉ để test tìm được.

### 10.2. UITableView/UICollectionView tái sử dụng cell

Nếu cell cho `INSP-204` được tái sử dụng để render `INSP-205`, identifier phải đổi theo dữ liệu mới:

~~~swift
import UIKit

struct InspectionSummary {
    let id: String
    let title: String
}

final class InspectionCell: UITableViewCell {
    @IBOutlet private weak var openButton: UIButton!

    func configure(
        with item: InspectionSummary
    ) {
        accessibilityIdentifier =
            "inspection.row." + item.id
        openButton.accessibilityIdentifier =
            "inspection.open." + item.id
        openButton.accessibilityLabel =
            "Mở biên bản " + item.title
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        accessibilityIdentifier = nil
        openButton.accessibilityIdentifier = nil
        openButton.accessibilityLabel = nil
    }
}
~~~

Trong production, label “Mở biên bản …” cần localize và tránh đọc nội dung nhạy cảm không được phép. `prepareForReuse()` giúp xóa state cũ, nhưng **trọng tâm là `configure` gán đầy đủ label/ID/state mỗi lần bind**, kể cả khi một code path không gọi prepare theo cách developer dự đoán.

### 10.3. Đừng dùng indexPath làm identity

~~~text
GOOD:
  cell/accessibilityIdentifier = inspection.row.INSP-204
  button/accessibilityIdentifier = inspection.open.INSP-204

FRAGILE:
  inspection.row.section0.item3
  inspection.open.thirdCell
~~~

Khi table được sort hoặc nhận thêm dữ liệu offline, index path thay đổi. Test chọn theo `INSP-204` sẽ tiếp tục mở đúng đối tượng; index-based test chỉ phù hợp khi **thứ tự vị trí chính là hành vi đang được kiểm**.

### 10.4. Nested controls và container accessibility

Một cell có button **Mở**, switch **Đánh dấu** và text trạng thái không nên bị đánh dấu là một accessibility element duy nhất nếu điều đó khiến các control con không focus/tap được. UIKit `isAccessibilityElement`, `accessibilityElements` và thứ tự focus phải được cấu hình theo thiết kế trải nghiệm, không chỉ để automation có một node dễ tìm.

### 10.5. XCUITest đối với cell

Nếu UIKit table expose cell và button như kỳ vọng:

~~~swift
let cell = app.cells[
    "inspection.row.INSP-204"
]
XCTAssertTrue(
    cell.waitForExistence(timeout: 5)
)

let open = cell.buttons[
    "inspection.open.INSP-204"
]
XCTAssertTrue(open.exists)
open.tap()
~~~

Với SwiftUI `List`, cây accessibility và node types có thể khác UIKit table tùy OS/layout, nên không mặc định `app.cells[...]` luôn đúng. Query **nút hành động có identifier** hoặc scope theo container được quan sát thực tế rồi kiểm role/action phù hợp.

## 11. Danh sách ảo hóa, stable keys, lọc và paging

### 11.1. Stable key trong UI data và test ID phải nhất quán

Trong Compose:

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

data class InspectionItem(
    val id: String,
    val title: String
)

@Composable
fun InspectionList(
    items: List<InspectionItem>,
    onOpen: (String) -> Unit
) {
    LazyColumn(
        modifier = Modifier.testTag(
            "inspection.list"
        )
    ) {
        items(
            items = items,
            key = { it.id }
        ) { item ->
            Button(
                onClick = { onOpen(item.id) },
                modifier = Modifier.testTag(
                    "inspection.open." + item.id
                )
            ) {
                Text(item.title)
            }
        }
    }
}
~~~

`key = { it.id }` giúp Compose giữ identity/animation/state khi reorder; `testTag("inspection.open."+id)` giúp test chọn đúng action. Chúng **giải quyết hai vấn đề liên quan nhưng không đồng nhất**: stable UI key không tự trở thành test selector, testTag không tự giải quyết state retention khi list reorder.

### 11.2. Compose: scroll để tìm phần tử chưa compose

Một item nằm ngoài viewport có thể chưa xuất hiện trong semantics tree. Test không nên giả `onNodeWithTag("inspection.open.INSP-204")` sẽ luôn tìm được ngay từ đầu.

~~~kotlin
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performClick

rule.onNodeWithTag("inspection.list")
    .performScrollToNode(
        hasTestTag("inspection.open.INSP-204")
    )

rule.onNodeWithTag("inspection.open.INSP-204")
    .performClick()
~~~

Khả năng `performScrollToNode` phụ thuộc semantics scroll/index hỗ trợ bởi container/version của Compose test. Với một virtualized component khác hoặc nested scrolling, có thể cần scroll API phù hợp. **Không dùng một vòng swipe vô hạn**; đặt giới hạn và ghi rõ nếu item mục tiêu không có trong test fixture/dataset.

### 11.3. iOS SwiftUI List theo ID nghiệp vụ

~~~swift
import SwiftUI

struct InspectionListRow: Identifiable {
    let id: String
    let title: String
}

struct InspectionListScreen: View {
    let inspections: [InspectionListRow]
    let onOpen: (String) -> Void

    var body: some View {
        List(inspections) { item in
            Button {
                onOpen(item.id)
            } label: {
                Text(item.title)
            }
            .accessibilityIdentifier(
                "inspection.open." + item.id
            )
        }
        .accessibilityIdentifier("inspection.list")
    }
}
~~~

`Identifiable.id` giữ identity khi reordering, còn accessibility identifier giúp XCUITest query theo entity. Với danh sách lớn được lazy render, XCUITest có thể cần **scroll có kiểm soát** để item xuất hiện/hittable. Trong UI test, đừng tin `exists` đồng nghĩa đã nằm trong viewport; kiểm `isHittable` cho action.

### 11.4. Pagination và dữ liệu đến muộn

Nếu INSP-204 ở trang 3:

- Seed backend/fake paging có **cursor/page rõ**.
- Chờ load state/sentinel page tiếp theo bằng condition thay vì sleep.
- Scroll đến khi item xuất hiện hoặc đạt **max pages/time** theo fixture.
- Test việc tìm đúng ID sau filter/sort, không mặc định vị trí hiện tại.
- Đảm bảo paging error có semantics `inspection.list.load.error` và retry action riêng.

Một test fail vì dataset không bao gồm INSP-204 là **fixture failure**, không nên chữa bằng tăng timeout từ 10 lên 120 giây.

### 11.5. Sort/reorder nhưng vẫn chọn đúng item

~~~text
Before sorting:
  INSP-204, INSP-205, INSP-206
After sorting by status:
  INSP-206, INSP-205, INSP-204

Correct:
  selector inspection.open.INSP-204 opens INSP-204 both times.

Wrong:
  first button always assumed to open INSP-204.
~~~

**Case riêng kiểm sorting** có thể assert thứ tự rows theo ID/state. Nhưng **case mở biên bản** không nên gắn kết quả vào vị trí item. Tách hai mục tiêu để test failures có nguyên nhân rõ.

### 11.6. Duplicate entity ID phải bị phát hiện sớm

Nếu `INSP-204` xuất hiện hai lần vì bug paging duplicate, có thể tồn tại hai `inspection.open.INSP-204`. UI test nên kiểm **uniqueness trong vùng hiển thị theo contract** hoặc component/domain test kiểm dedupe. Đừng dùng `.firstMatch` trên kết quả trùng để che bug dữ liệu; chỉ dùng firstMatch khi lựa chọn đó là chủ đích và có kiểm soát.

## 12. Bản địa hóa, Dynamic Type, TalkBack/VoiceOver và privacy

### 12.1. ID không dịch; label phải dịch

| Thuộc tính | Locale vi_VN | Locale en_US | Có nên giữ nguyên? |
| --- | --- | --- | --- |
| Test ID | `inspection.submit` | `inspection.submit` | **Có**, contract automation. |
| Visible label | “Gửi biên bản” | “Submit report” | **Không**, phải dịch. |
| Accessible name | “Gửi biên bản” | “Submit report” | **Không**, phải theo locale. |
| Status label | “Đang chờ đồng bộ” | “Waiting to sync” | **Không**, phải có nội dung phù hợp. |
| Role | Button | Button | Vai trò ngữ nghĩa tương đương. |
| Enabled state | Enabled/disabled theo rule | Cùng rule | Behavior tương đương. |

Một test business chạy cả tiếng Việt và tiếng Anh nên chọn bằng ID và kiểm outcome. Một test localization riêng có thể assert text/label chính xác trong **locale đã kiểm soát**, không dùng text làm key bất biến của mọi bài test.

### 12.2. Không sao chép ID kỹ thuật làm accessibility label

Phản mẫu:

~~~text
accessibilityIdentifier = "inspection.submit"
accessibilityLabel      = "inspection.submit"
~~~

Khi VoiceOver đọc, người dùng sẽ nghe “inspection dot submit”. Hãy đặt accessible label theo ngữ nghĩa người dùng, có localize, và identifier làm thông tin kỹ thuật không cần đọc.

### 12.3. Trường nhập có tên rõ, không chỉ placeholder

Một ô tìm kiếm có placeholder “Tìm…” có thể tạm gợi ý hành động, nhưng khi đã nhập text, placeholder biến mất. Dùng label semantics tương ứng (“Tìm biên bản”), và test kiểm:

- Node có editable/text-input semantics.
- Người dùng có thể focus và nhập bằng keyboard/IME.
- Clear/search actions có accessible name riêng nếu có.
- Error message “Không tìm thấy biên bản” được expose rõ.
- Không gắn text user nhập vào test ID.

Với Android Compose `OutlinedTextField(label=... )` hoặc SwiftUI `TextField("Tìm biên bản", ...)`, hệ thống hỗ trợ label cơ bản; với custom field cần tự bổ sung semantics phù hợp.

### 12.4. Dynamic Type/font scale có thể thay layout, không thay identity

Khi người dùng phóng chữ:

- Nút Submit có thể xuống dòng, chuyển vị trí hoặc bị scroll ra ngoài viewport.
- iPad list 2-pane có thể đổi width; iPhone keyboard che controls.
- Touch target/focus/reading order phải còn phù hợp.

Test dùng `inspection.submit` vẫn chọn đúng component nhưng có thể cần scroll để nó **hittable**. Nếu control bị cắt hoặc che do layout lỗi thì UI test nên **fail thật**, không “sửa” bằng tap tọa độ ở vị trí khác.

### 12.5. RTL và thứ tự đọc

Với các locale right-to-left, icon/navigation và thứ tự bố cục có thể đảo. Stable IDs không nên chứa `leftButton/rightButton`; đặt theo chức năng như `inspection.navigation.back`. Accessibility reading order phải phù hợp người dùng, test cần xác minh focus order ở các màn hình trọng yếu chứ không chỉ check node exists.

### 12.6. Kiểm VoiceOver/TalkBack thực tế

Một checklist tối thiểu:

1. Focus đến đúng nút/field qua screen reader.
2. Label và role được đọc đúng, không trùng lặp khó hiểu.
3. Disabled/selected/checked/expanded được công bố phù hợp.
4. Điều hướng bằng gesture/keyboard/Switch Control khả thi.
5. Khi pending→success/error, người dùng nhận biết trạng thái mới.
6. Nội dung màn hình không bị ẩn ngoài ý muốn bởi grouping semantics.
7. Không chỉ dùng màu/animation để diễn đạt kết quả.
8. Touch target và contrast theo guideline áp dụng.

Automation có thể kiểm một phần semantics, nhưng **không tự chứng minh toàn bộ trải nghiệm screen reader**; cần kiểm trên thiết bị với hỗ trợ tiếp cận bật.

### 12.7. Selector không phải nơi chứa PII hoặc bí mật

Không đặt identifier:

~~~text
inspection.open.customer@example.com
inspection.open.phone-090...
inspection.submit.authBearerTokenXYZ
user.row.fullAddress-...
~~~

Accessibility tree và test logs có thể bị thu thập bởi automation/debug tools. Dùng opaque IDs/fixture IDs không chứa email/số điện thoại/token. Không dùng trực tiếp `toString()` của model chứa dữ liệu khách để dựng tag. Nếu phải debug, log ID tổng hợp và redacted diagnostics theo policy, không dump toàn bộ UI tree từ tài khoản production.

## 13. Responsive UI, nhiều cửa sổ, navigation và overlay

### 13.1. Định danh theo hành động, không theo vị trí màn hình

Một cùng hành động có thể nằm:

| Thiết bị/bố cục | Biểu diễn UI | Selector/semantics |
| --- | --- | --- |
| Android điện thoại | Floating/action button cuối form | `inspection.submit`, button. |
| Android tablet | Nút trong toolbar detail pane | Vẫn `inspection.submit` trong detail scope. |
| iPhone | Nút trong navigation bar hoặc form | Vẫn action Submit với identifier thích hợp. |
| iPad two-pane | Nút ở pane chi tiết | Scope theo active inspection/pane. |
| Màn hình lớn/desktop-like | Keyboard shortcut + toolbar | Shortcut và button cùng dùng một nghiệp vụ; test được mỗi kênh. |

Nếu hai panels cùng hiển thị Submit, ID cần scope theo **entity/pane instance** như mục 4. Không làm test tùy tiện chọn match đầu tiên.

### 13.2. Điều hướng phải xác minh destination, không chỉ tap Back

Test flow:

~~~text
Given list screen loaded
When tapping inspection.open.INSP-204
Then detail heading/active record key = INSP-204
And submit button belongs to detail scope
~~~

Chỉ `performClick()/tap()` mà không assert màn hình tiếp theo sẽ bỏ sót lỗi button có action nhưng navigation không thực hiện. Với back/deep link, kiểm route/destination semantics ổn định, không match tên class `InspectionDetailScreenImplV2`.

### 13.3. Modal, sheet và bottom sheet có scope riêng

Nếu dialog xác nhận có một nút `inspection.submit` khác, test cần phân biệt:

~~~text
inspection.detail.submit       -> open confirmation dialog
inspection.confirm.submit      -> confirm actual submit
inspection.confirm.cancel      -> close without submit
~~~

Hoặc scope theo dialog container khi có shared action names. **Không** cho hai nút khác nghiệp vụ dùng chung identifier vì test muốn code ngắn.

### 13.4. Overlay và trạng thái bị vô hiệu hóa

Một loading spinner phủ trên nút có thể khiến selector tồn tại nhưng nút không tappable. Test cần kiểm:

- `button disabled` khi đang gửi nếu business rule yêu cầu.
- Loading progress/status được expose cho người dùng.
- Khi success, overlay được đóng và status có thể đọc được.
- Không tap xuyên overlay bằng tọa độ hoặc ép click action trái điều kiện sản phẩm.

Với XCUITest, `exists` khác `isHittable`; với Compose, semantics `assertIsDisplayed` và click action/enable state không thay thế các kiểm tra hit target/keyboard navigation cần thiết.

### 13.5. Android Activity/Fragment và iOS scene khác nhau

Android có thể tạo lại Activity khi xoay màn hình, đổi dark mode hoặc bị system reclaim; iOS có thể có nhiều scenes/windows trên iPad. Nếu test “đã mở chi tiết INSP-204, xoay thiết bị”:

1. Seed app state rõ.
2. Thao tác chọn entity bằng selector ổn định.
3. Trigger lifecycle change qua framework test phù hợp.
4. Query UI **sau recreation**, không giữ reference tới node cũ như luôn hợp lệ.
5. Assert entity/field/status đúng theo restoration policy.

Không giả `View`/`XCUIElement` reference tìm trước navigation/recreation vẫn trỏ tới node sống sau khi hierarchy thay đổi.

### 13.6. Multi-scene và duplicate semantics

Trên iPad nhiều cửa sổ có thể cùng mở FieldInspection:

- Scene A hiển thị INSP-204.
- Scene B hiển thị INSP-205.
- Mỗi scene có `inspection.submit`.

Đây không nhất thiết là lỗi **trùng identifier trên toàn app** nếu test scope theo active scene/window. Nếu test harness không thể scope đáng tin cậy, cần thêm **opaque scene/test instance key** vào container selector và kiểm hiện diện/foreground window trước khi thao tác.

### 13.7. Thiết kế selectors sống cùng navigation thay đổi

Nếu chuyển từ bottom navigation sang navigation rail khi màn hình rộng, `inspection.nav.list` có thể vẫn là ID hành động **đi tới danh sách**. Một test không nên bắt component nhất thiết là `BottomNavigationItem`; accessibility role/tab selection và navigation outcome là hợp đồng đáng kiểm.

## 14. Async UI, idling và condition-based waits

### 14.1. Có selector ổn định nhưng vẫn flaky nếu timing sai

Một lần gửi khi online:

~~~text
T0 user taps Submit
T1 local transaction stages operation
T2 UI shows PENDING_SYNC
T3 sync worker reads outbox
T4 backend ACK
T5 UI shows SUBMITTED
~~~

Nếu test assert success ngay sau tap tại T0, nó có thể fail ngẫu nhiên do T4 chưa xảy ra. **Giải pháp là đồng bộ theo trạng thái/hợp đồng, không đợi một số giây dự đoán**.

### 14.2. Compose idling không bao trùm mọi tác vụ ngoài Compose

Compose test framework có cơ chế chờ UI/Compose idle ở mức hỗ trợ, nhưng không thể giả tự động biết:

- Một WorkManager task đang bị OS trì hoãn.
- HTTP request của service chạy ngoài scheduler/framework được theo dõi.
- Một stream/Flow từ singleton không nằm trong test DI graph.
- Một callback từ SDK bên ngoài chưa kết thúc.

Nên inject fake backend/network hoặc register idling resource/condition theo cơ chế của framework. Không chữa bằng cách tăng `Thread.sleep(5000)` cho mọi ca.

### 14.3. Compose test: chờ semantics xuất hiện có điều kiện

~~~kotlin
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.assertIsDisplayed

rule.waitUntil(timeoutMillis = 5_000) {
    rule.onAllNodesWithTag(
        "inspection.sync.success"
    ).fetchSemanticsNodes().isNotEmpty()
}

rule.onNodeWithTag("inspection.sync.success")
    .assertIsDisplayed()
~~~

Đây là đoạn dùng **trong test đã điều khiển backend/fake sync**. `waitUntil` có timeout cứng và sẽ báo failure nếu trạng thái không tới; cần hiểu test scheduler của app có thể cần kích hoạt bằng `runOnIdle`/advance task/test driver theo framework. Không gọi loop không giới hạn hoặc nuốt lỗi rồi giả success.

### 14.4. XCUITest: waitForExistence và isHittable

~~~swift
let app = XCUIApplication()
let success = app.staticTexts[
    "inspection.sync.success"
]
XCTAssertTrue(success.waitForExistence(timeout: 8))

let submit = app.buttons[
    "inspection.submit"
]
if submit.exists {
    // Whether it must be hittable/enabled depends on
    // the current screen state and product contract.
    XCTAssertFalse(submit.isEnabled)
}
~~~

Chỉ assert `submit.isEnabled == false` khi **nghiệp vụ quy định sau submit thành công không thể gửi lại**; không suy đoán UI phải disable trong mọi sản phẩm. Nếu UI đang ở màn hình khác sau navigation, button không tồn tại cũng có thể hợp lệ theo contract. Viết test dựa trên expected state thay vì làm assertion linh hoạt đến mức không thể fail.

### 14.5. Retry và animation nên được kiểm đúng tầng

- Animations chuyển màn hình: UI automation chờ trạng thái ổn định; không bắt exact frame timing trừ khi đó là requirement.
- Retry network: dùng fake response script, kiểm pending/error/retry states và operation ID bằng domain/API tests.
- Haptic: kiểm use case dispatch ở unit, cảm nhận/OS behavior thủ công hoặc device test đặc thù.
- Scroll physics: khi test tìm item, dùng semantic scroll action/index, không dựa số pixel/độ nhanh swipe.
- Dynamic loading skeleton: kiểm progress state/empty state và destination, không chờ ngẫu nhiên.

### 14.6. Timeout phải tạo chẩn đoán hữu ích

Khi chờ `inspection.sync.success` thất bại, báo:

~~~text
Expected: inspection.sync.success present within 5s
Observed: inspection.sync.pending remained visible
Fixture: INSP-204 rev7, fake network ONLINE
Outbox status: pending (synthetic debug ID)
Locale/theme/device: known test settings
~~~

Không log access token, email, ảnh khách, full note hoặc raw accessibility dump từ tài khoản thật. Với synthetic fixtures, có thể chụp screenshot/semantics tree theo retention policy để xác định UI hay backend đang chậm.

### 14.7. Phân biệt absence và hidden

`exists=false` có thể do node chưa được render, bị lazy virtualization, bị remove, hoặc tree merging. `isDisplayed/isHittable=false` có thể do offscreen/overlay/disabled/một trạng thái khác. Test nên chỉ ra **điều đang kiểm**:

- Empty state phải hiện, list rows không được render.
- Button bị disabled khi form không hợp lệ.
- Modal phải biến mất sau khi Cancel.
- Item ngoài viewport **không** bị coi là không tồn tại trong data.

Một lệnh `assertDoesNotExist` có thể pass nếu node tạm chưa load, dù sau một giây dữ liệu xuất hiện; đảm bảo test đã đạt trạng thái load terminal trước khi kết luận absence.

## 15. Seed test data, environment và đường đi qua các tầng

### 15.1. UI tests phải có trạng thái đầu vào đã biết

Cho ví dụ INSP-204:

~~~text
fixture = {
  account: INSPECTOR-A,
  tenant: TENANT-NORTH,
  inspection: INSP-204 (DRAFT, revision 7),
  otherInspection: INSP-205 (SUBMITTED),
  forbiddenInspection: INSP-900 (TENANT-SOUTH),
  selectedInspection: none,
  note: "",
  outbox: empty,
  locale: vi_VN,
  fakeClock: 2026-12-10T09:00:00Z,
  network: OFFLINE,
  permissions: predefined test state
}
~~~

Nếu list sort khác dự đoán, ID vẫn chọn đúng. Nhưng nếu test fixture không có INSP-204, tăng timeout sẽ không giúp. Preflight nên kiểm count/IDs và state từ seed API hoặc test dependency injection để phân biệt **fixture lỗi** với **selector lỗi**.

### 15.2. Tầng test và dữ liệu phù hợp

| Tầng | Input | Assertion chính | Không chứng minh |
| --- | --- | --- | --- |
| Compose component test | State/fake callbacks trong RAM | Tag/semantics, enabled, click | Database/backend thật |
| Espresso/View test | Activity/Fragment + injected repository | Resource IDs, View behavior | Server authorization |
| SwiftUI/XCUITest | Launch args/test configuration, seeded app | Identifier/labels/navigation/state | Store backend/payment |
| Backend contract test | Test tenant/accounts/records | Auth, revision, API response | UI role/focus |
| Room/Core Data integration | Local DB fixture | Query/transaction/persistence | Accessibility |
| Full E2E | Device + test backend + controlled network | User journey + durable result | Mọi OS background timing trường hợp |

**Không** biến một test chỉ click button thành bằng chứng outbox được commit; nối các tầng kiểm thử theo rủi ro.

### 15.3. Không cố tình đẩy fixture seeder vào app production

Nếu app test nhận launch arguments như `-fixture inspection-draft`, production release phải **không cho phép** launch flag đó tạo account giả, bỏ qua auth hoặc cấp quyền trái policy. Nên inject qua test target/build configuration và kiểm release build không đóng gói secret/seed admin API. E2E backend fixtures cần namespace và credentials test riêng, không gọi production endpoints.

### 15.4. Reset không chỉ database

Trước mỗi UI test cần kiểm:

- Account/session đã logout hoặc đúng fixture.
- Local DB/Preferences/Keychain/DataStore phù hợp.
- Permission prompts đã được đưa về trạng thái mong muốn.
- Navigation/scene history không dính test trước.
- WorkManager/Tasks/notification events cũ không tiếp tục update UI.
- Network fake/stub script reset và clock xác định.
- File đính kèm/cached images đã tách namespace.

Một selector đúng cũng có thể trả **sai phần tử** nếu test trước để lại modal hoặc người dùng khác; isolation là phần quan trọng của selector reliability.

### 15.5. Bài test offline phải hiểu “pending” khác “submitted”

Nếu người dùng Submit khi offline:

1. UI có thể báo `PENDING_SYNC`.
2. Local outbox chứa operation duy nhất, cần test repository riêng để xác minh.
3. Backend vẫn ở `DRAFT` trước reconnect.
4. Sau reconnect + ACK, UI hiển thị `SUBMITTED`.
5. Nếu request timeout sau server commit, retry phải giữ same operation ID.

UI selector test chỉ kiểm user-visible states; **backend commit/idempotency cần API test**. Nếu fake đồng bộ trả success ngay không có pending interval, test UI pending có thể cần **controllable fake gateway** để giữ state đủ lâu, không tự tạo sleep để nhìn thấy thoáng qua.

### 15.6. Account và tenant scope khi callback đến muộn

~~~text
09:00 account A opens INSP-204
09:01 request for A starts
09:02 user logs out A, logs into B
09:03 response for A arrives
~~~

Yêu cầu: UI của B **không hiển thị INSP-204 hoặc trạng thái A**; navigation/reset và adapter callback được scope theo account/scene generation. Automation tìm selector `inspection.detail.heading` chỉ chứng minh có heading, phải kiểm entity identity và account scope đúng; dùng test fixture với IDs tổng hợp để tránh lộ data.

## 16. Keyboard, permission dialogs, WebView và UI hệ điều hành

### 16.1. Keyboard có thể che control dù selector đúng

Khi nhập note:

- Android IME mở, viewport có thể resize/pan.
- iOS software keyboard che cuối `Form`.
- Focus/scroll đến button cần được ứng dụng hoặc test thực hiện rõ.

Không tap tọa độ gần mép để đóng keyboard rồi hy vọng đúng; dùng action có semantics “Done”, scroll/focus API tương ứng, và kiểm button **hittable/clickable** sau khi điều chỉnh.

### 16.2. Permission dialog thuộc OS

Một dialog camera/location/notification của Android/iOS không phải thành phần trong cây semantics của app như một Composable hay SwiftUI View thông thường. Do đó:

- Unit/UI component test có thể stub permission result để kiểm UX.
- System permission E2E phải dùng framework tương tác **system UI** phù hợp và kiểm API level/iOS version.
- Test khởi động với permission state cố định; các case “first request”, “denied”, “limited access” phải chạy riêng, sạch.
- Không dùng tag `inspection.camera.allow` cho nút do OS quản lý nếu app không thể gắn identifier lên nó.

Một permission test pass trên emulator OS A không bảo đảm dialog y hệt trên máy OS B/locale khác.

### 16.3. System share sheet, file picker và app-to-app

Android `ACTION_OPEN_DOCUMENT`, iOS document picker/share sheet và một số browser dialogs thuộc UI do OS/các ứng dụng khác quản. Automation cần:

1. Phân biệt app-owned button (có identifier do app gắn) với system-owned UI.
2. Có test content/file fixture và URI/bookmark/permission semantics.
3. Tránh hardcode icon vị trí hoặc text của bên thứ ba.
4. Kiểm sau quay lại app: file/callback đã thuộc đúng account/scene chưa.

Không hứa selector app đặt trên button “Chọn ảnh” sẽ giúp query item bên trong photo picker của OS.

### 16.4. WebView/hybrid UI

Nếu một màn hình sử dụng WebView:

- Native root `WebView/WKWebView` có thể có một identifier để tìm container.
- Những DOM elements bên trong có thể cần **web testing selectors** như `data-testid` và accessibility role/name ở web layer.
- Native UI automation không phải lúc nào cũng truy vấn DOM con như native controls, tùy framework/bridge.
- Test browser/web riêng nên kiểm DOM semantics; test native/web integration kiểm navigation và message bridge.

Đừng dùng XPath dài dựa trên class CSS build-generated để test business actions trong WebView. Một `data-testid="inspection.submit"` có chủ đích và role button đúng có thể ổn định hơn nhưng vẫn phải kiểm với tool thực tế.

### 16.5. Screen reader là một thành phần hệ thống

TalkBack/VoiceOver có behavior phụ thuộc OS settings, focus order, rotor/actions và phiên bản. Test tự động kiểm label/value/role chỉ là một phần; cần manual exploratory QA cho flows có rủi ro cao: mua hàng, đăng nhập, xác nhận xóa, gửi biên bản, thông báo lỗi. Không khẳng định “accessible” chỉ vì tất cả IDs đều tồn tại.

### 16.6. Screenshot và semantic assertions bổ sung nhau

Một screenshot test có thể bắt được nút bị cắt, sai khoảng cách hoặc thiếu dark mode contrast, nhưng không thể chứng minh button được screen reader gọi đúng tên. Một semantic test có thể bắt role sai/disabled sai nhưng không thấy icon mất, text clip ở font scale lớn. Nên kết hợp theo màn hình quan trọng; tránh dùng pixel diff để thay toàn bộ UI automation.

## 17. Selector registry và hợp đồng giữa developer, QA, accessibility

### 17.1. Vì sao cần registry?

Khi dự án có hàng trăm màn hình, việc mỗi developer tự nghĩ ra một ID mới khiến:

- Cùng một action có nhiều tên khó đoán.
- ID đổi khi refactor class/layout.
- Test Android dùng `submitButton123` còn iOS dùng `btnGo`.
- Một ID được gắn cho hai control trong cùng query scope.
- QA chỉ phát hiện thay đổi sau khi test hàng loạt fail.
- Accessibility labels được định danh bằng chuỗi tiếng Anh cứng và không có người review.

**Selector registry** là bảng hợp đồng được quản lý như API nội bộ. Nó không nhất thiết là một file YAML/JSON riêng trong mọi dự án; có thể là tài liệu versioned/test contract trong codebase của nhóm, được review cùng UI changes.

### 17.2. Mẫu registry cho FieldInspection

| Canonical selector | Component/ý nghĩa | Android Compose | Android View | iOS | Accessibility contract |
| --- | --- | --- | --- | --- | --- |
| `inspection.search.input` | Ô tìm biên bản | `testTag` | `R.id.inspection_search` | `accessibilityIdentifier` | Editable, label “Tìm biên bản”. |
| `inspection.list` | Container danh sách | `testTag` | `R.id.inspection_list` | List identifier | Scroll/list semantics phù hợp. |
| `inspection.open.<id>` | Mở một biên bản | Tag trên clickable item/button | Row scope + action ID | ID trên button | Button/action với tên dễ hiểu. |
| `inspection.detail.heading` | Tiêu đề chi tiết | Heading semantics | Heading accessibility | Header trait | Cung cấp identity/tiêu đề. |
| `inspection.note.input` | Ô nhập ghi chú | Tag trên TextField | `R.id.inspection_note` | ID trên TextField/TextEditor | Label “Ghi chú”, editable. |
| `inspection.submit` | Gửi biên bản | Tag trên Button | `R.id.inspection_submit` | ID trên Button | Role button; enabled state đúng. |
| `inspection.sync.pending` | Chờ đồng bộ | Tag trên status | `R.id.sync_pending` | ID trên status | Text/value nói rõ pending. |
| `inspection.sync.success` | Đã gửi | Tag trên status | `R.id.sync_success` | ID trên status | Text/value nói rõ success. |
| `inspection.sync.error` | Lỗi đồng bộ | Tag trên status | `R.id.sync_error` | ID trên status | Thông báo lỗi kèm action phù hợp. |
| `inspection.retry` | Thử lại | Tag trên Button | `R.id.inspection_retry` | ID trên Button | Role/action và label localize. |

**Quan trọng:** canonical selector có thể thống nhất giữa các nền tảng, nhưng Android View `resource ID` không bắt buộc là chuỗi giống hệt dotted ID. Registry ghi **mapping**, không ép một View ID thành string có dấu chấm trong tài nguyên Android. Tương tự semantics tree của Compose và accessibility hierarchy của iOS có thể khác; thống nhất **ý nghĩa**, không ép mỗi node có cùng cấu trúc.

### 17.3. Selector constants có lợi, nhưng cần test contract độc lập

Kotlin:

~~~kotlin
object InspectionUiIds {
    const val LIST = "inspection.list"
    const val NOTE_INPUT = "inspection.note.input"
    const val SUBMIT = "inspection.submit"
    const val PENDING = "inspection.sync.pending"

    fun open(id: String): String {
        require(id.isNotBlank())
        return "inspection.open." + id
    }
}
~~~

Swift:

~~~swift
enum InspectionUIIdentifiers {
    static let list = "inspection.list"
    static let noteInput = "inspection.note.input"
    static let submit = "inspection.submit"
    static let pending = "inspection.sync.pending"

    static func open(id: String) -> String {
        precondition(!id.isEmpty)
        return "inspection.open." + id
    }
}
~~~

Constants giảm typo nhưng cũng tạo **nguy cơ tests dùng cùng constant production**: developer vô tình đổi constant từ `inspection.submit` sang `inspection.send`, cả app và test cùng đổi nên test vẫn xanh dù hợp đồng selector cho một hệ thống automation bên ngoài đã vỡ. Nếu selector là **API có người tiêu thụ độc lập**, nên có **contract snapshot/manifest và kiểm breaking changes** ngoài constants. Với bộ tests cùng repo, review thay đổi là yếu tố quan trọng.

### 17.4. Quy ước thay đổi selector

Trong pull request:

1. Nêu component nào thay đổi về **hành vi nghiệp vụ**.
2. Ghi selector cũ/mới và lý do; nếu chỉ đổi layout, ưu tiên giữ ID.
3. Kiểm uniqueness trong query scope (cả 1-pane/2-pane).
4. Xác minh accessibility label/role/value/state vẫn đúng.
5. Cập nhật Compose/Espresso/XCUITest theo contract, không dùng match theo position để “chữa nhanh”.
6. Nếu integration automation phát hành riêng, cân nhắc giai đoạn chuyển tiếp/compatibility.
7. Chạy tests nhiều locale/layout và báo cleanup state.

Đừng đổi identifier chỉ vì biến Kotlin từ `submitButton` thành `actionButton`; test ID gắn với **ý nghĩa hành động**, không gắn với tên biến.

### 17.5. Ownership cho ngữ nghĩa và test IDs

| Vai trò | Trách nhiệm |
| --- | --- |
| Product/UX | Định nghĩa hành động, tên dễ hiểu, trạng thái và luồng người dùng. |
| Android developer | Gắn `testTag/resource ID` đúng node, semantics Compose/View. |
| iOS developer | Gắn accessibilityIdentifier, label/traits/grouping UIKit/SwiftUI. |
| QA automation | Truy vấn theo contract, kiểm uniqueness/state, quản fixtures và waits. |
| Accessibility reviewer | Kiểm screen reader focus, role, state, announcements, Dynamic Type. |
| Backend/test infrastructure | Tạo fixtures, account scope và response scripts đáng tin cậy. |

Chất lượng không thuộc riêng người viết XCUITest: nếu UI không expose một action có semantics rõ, automation phải dùng workaround giòn và accessibility cũng có vấn đề.

### 17.6. Kiểm selector trùng và thiếu trong CI

Có thể xây rule kiểm danh sách selectors ở những màn hình trọng tâm:

~~~text
Expected within active detail scope:
  inspection.note.input    -> exactly 1 editable field
  inspection.submit        -> exactly 1 button
  inspection.sync.pending  -> 0 or 1 status node by phase

Forbidden:
  multiple submit buttons with same ID in same detail scope
  missing accessible name on icon-only button
  test identifier containing email/token
~~~

Không scan toàn app rồi yêu cầu mỗi string chỉ xuất hiện một lần **trên toàn thời gian**, vì một button có thể tồn tại ở nhiều instances/scenes hợp lệ. Kết quả kiểm phải hiểu scope.

## 18. Phản mẫu selector và cách sửa mà không che lỗi

### 18.1. Dùng tọa độ pixel

~~~text
tap(182, 703)
~~~

**Lỗi:** thay đổi kích thước, safe area, keyboard, Dynamic Type, RTL khiến chạm sai. **Sửa:** gắn ID vào đúng control, query theo role/ID và scroll tới khi action hittable.

### 18.2. Chọn nút đầu tiên có text “Mở”

~~~text
findAllButtons(label="Mở").first.tap()
~~~

**Lỗi:** item order thay đổi; có thể mở biên bản khác. **Sửa:** scoped selector theo entity ID như `inspection.open.INSP-204`, test fixture có record ID rõ.

### 18.3. Dùng chuỗi dịch làm duy nhất mọi UI tests

~~~text
find("Gửi biên bản").tap()
~~~

**Lỗi:** khi chuyển locale/copywriting, test business fail không cần thiết. **Sửa:** ID cho business flow; bài test localization riêng kiểm accessible name/text của locale cụ thể.

### 18.4. Đặt testTag trên Text trong Button

~~~text
Button(onClick=submit) {
  Text("Gửi biên bản", modifier=testTag("inspection.submit"))
}
~~~

**Lỗi:** node text có thể không phải actionable node, tree merging có thể làm tag khó truy vấn. **Sửa:** `Button(modifier=Modifier.testTag("inspection.submit"))`; kiểm role/click action.

### 18.5. Ghi contentDescription bằng tên máy móc

~~~text
contentDescription = "submit_button_01"
~~~

**Lỗi:** TalkBack đọc tên kỹ thuật, không giúp người dùng. **Sửa:** `testTag` cho automation; `contentDescription` rõ nghĩa, có localize cho icon-only control.

### 18.6. clearAndSetSemantics để “làm tree sạch”

~~~text
clearAndSetSemantics { testTag = "inspection.card" }
~~~

**Lỗi:** có thể xóa role/labels/actions của controls con. **Sửa:** chỉ thay semantics khi thật sự muốn grouping, bảo toàn thông tin và actions; test TalkBack cùng UI tests.

### 18.7. Dùng index cho LazyColumn/RecyclerView/List

~~~text
row.0.open
item.atPosition(3)
~~~

**Lỗi:** sort/filter/pagination phá identity. **Sửa:** stable domain ID, có scroll theo ID. Index chỉ dùng khi test **thứ tự**.

### 18.8. Gắn identifier chứa PII

~~~text
inspection.row.customer-email@example.com
~~~

**Lỗi:** accessibility/testing tree có thể lộ dữ liệu. **Sửa:** opaque identifier hoặc synthetic test fixture key; không nhúng email/location/token.

### 18.9. Dùng firstMatch để che duplicate IDs

~~~text
app.buttons.matching(identifier: "inspection.submit")
    .firstMatch.tap()
~~~

**Lỗi:** có hai submit buttons cùng scope nhưng test luôn chọn một tùy thứ tự. **Sửa:** assert uniqueness hoặc scope theo đúng panel/inspection ID. `firstMatch` chỉ phù hợp khi thứ tự đó thực sự được xác định bởi hợp đồng.

### 18.10. Test thấy element tồn tại rồi coi như success

~~~text
assert exists(inspection.submit)
tap
PASS
~~~

**Lỗi:** button có thể disabled, overlay che, navigation không đổi hoặc backend trả lỗi. **Sửa:** kiểm `enabled/clickable/hittable` theo state và **đích quan sát được sau click**.

### 18.11. Coi sleep là synchronization

~~~text
tap Submit
sleep(10 seconds)
assert success
~~~

**Lỗi:** vừa chậm vừa không chắc response sẽ đến trước 10 giây. **Sửa:** condition-based wait, idling, fake clock/network, có timeout và trạng thái chẩn đoán.

### 18.12. Giả mọi action trong OS dialog có ID của app

**Lỗi:** iOS permission prompt/Android Photo Picker không nằm hoàn toàn trong app semantics tree. **Sửa:** framework tương tác system UI/phép cấp quyền cho test runner thích hợp; tách app-owned và system-owned selectors.

### 18.13. Dùng screenshot diff để thay semantics test

**Lỗi:** screenshot có thể đẹp khi nút không focus được với VoiceOver/TalkBack. **Sửa:** kết hợp screenshot/golden với semantic role/label/value/action tests và manual screen reader verification.

### 18.14. Gắn cùng ID cho mọi row vì dùng cùng component

~~~text
every row -> inspection.open
~~~

**Lỗi:** test không biết mở item nào; query trùng và khó scope khi scroll. **Sửa:** `inspection.open.<stable-id>` hoặc query con trong row container có ID. Chỉ dùng một ID chung nếu query scope đã xác định chính xác entity.

### 18.15. Cho QA tự sửa ID để test pass mà không cập nhật UX contract

**Lỗi:** selector tồn tại nhưng role/name/state có thể bị hỏng. **Sửa:** review qua developer/QA/accessibility; tránh “tăng độ ổn định” bằng việc giấu content hoặc tắt semantics quan trọng.

### 18.16. Đặt test tag lên nội dung không thuộc quyền của app

Nếu UI chứa third-party WebView/SDK widget/system dialog, test không thể giả tự gắn tag vào mọi control nội bộ. **Sửa:** xác định boundary, dùng test hook/API có hỗ trợ hoặc integration framework ở đúng layer; tránh XPath hoặc tọa độ mong manh nếu có thể.

## 19. Ma trận 64 ca kiểm thử selector, semantics và độ bền UI

### 19.1. Nguyên tắc dùng ma trận

Các ca `SEL-01` đến `SEL-64` được chia giữa **selector contract, Android, iOS và hệ thống tích hợp**. Mỗi case cần ghi: màn hình, locale, form factor, fixture, network state, selector scope, expected role/state/action và kết quả cleanup. Một case nên có điểm khởi đầu có thể tái tạo, không dựa vào màn hình test trước để lại.

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| SEL-01 | Nút Submit có identifier ổn định. | Tìm đúng `inspection.submit` trong detail scope. | Contract |
| SEL-02 | Label tiếng Việt được hiển thị. | Accessible name “Gửi biên bản” theo locale vi_VN. | Accessibility |
| SEL-03 | Chuyển sang locale en_US. | ID không đổi, label chuyển “Submit report”. | Localization |
| SEL-04 | UI đổi màu button. | Selector/action không thay đổi. | Regression |
| SEL-05 | Text button đổi theo wording được phê duyệt. | Business selector vẫn hợp lệ; content test cập nhật có chủ đích. | Contract |
| SEL-06 | Button có identifier nhưng mất click action. | Test role/action **fail**, không chỉ assert exists. | Accessibility |
| SEL-07 | Icon-only filter thiếu accessible label. | Accessibility test phát hiện thiếu name. | Accessibility |
| SEL-08 | Submit disabled khi note rỗng. | Disabled state được expose và không kích hoạt action. | Component |
| SEL-09 | Note có giá trị hợp lệ. | Submit enabled, click dẫn đến action đúng. | Component |
| SEL-10 | Status pending chỉ đổi màu badge. | Fail nếu không có text/state semantics tương đương. | Accessibility |
| SEL-11 | Status success có tag riêng. | Query node đúng status sau ACK, không cần nhìn màu. | Component |
| SEL-12 | Hai buttons trùng ID cùng detail scope. | Test phát hiện non-unique selector. | Contract |
| SEL-13 | Hai iPad scenes có cùng local ID. | Query scope xác định đúng scene/pane. | Multiwindow |
| SEL-14 | Selector chứa email/phone/token. | Review/privacy lint reject, không xuất vào logs. | Security |
| SEL-15 | Dynamic Type kích thước chữ lớn. | Button vẫn focus/hittable, label không bị mất. | Accessibility |
| SEL-16 | RTL layout khi locale tương ứng. | ID giữ ý nghĩa, reading order/actions thích hợp. | Localization |
| SEL-17 | Compose tag đặt trên Button. | `onNodeWithTag` khớp button clickable. | Android Compose |
| SEL-18 | Compose tag chỉ trên Text con. | Test phát hiện node/action lệch, yêu cầu đặt lại đúng control. | Android Compose |
| SEL-19 | Compose custom Row clickable khai báo role. | Expose Button role/action, test tap được. | Android Compose |
| SEL-20 | Compose `mergeDescendants` thay hierarchy. | Truy vấn theo semantic unit đúng; không mất child actions. | Android Compose |
| SEL-21 | Compose `clearAndSetSemantics` xóa role. | Accessibility regression test fail. | Android Compose |
| SEL-22 | Compose test cần unmerged child. | Chỉ dùng `useUnmergedTree` có lý do, kiểm merged UX riêng. | Android Compose |
| SEL-23 | Compose OutlinedTextField label “Ghi chú”. | Editable node, test nhập dữ liệu qua stable tag. | Android Compose |
| SEL-24 | Compose `Button.enabled=false`. | `assertIsNotEnabled`, no action. | Android Compose |
| SEL-25 | LazyColumn có stable item keys. | Reorder không đổi entity/action mapping. | Android Compose |
| SEL-26 | INSP-204 ngoài viewport LazyColumn. | Scroll theo semantics/container, tìm đúng ID. | Android Compose |
| SEL-27 | Paging thêm item lên đầu. | Query `inspection.open.INSP-204` vẫn mở đúng item. | Android Compose |
| SEL-28 | Compose + UIAutomator khác query API. | Dùng bridge/testTagsAsResourceId khi cần và được hỗ trợ; không giả View IDs. | Android hybrid |
| SEL-29 | Android XML Button có resource ID. | Espresso `withId` tìm đúng control. | Android View |
| SEL-30 | RecyclerView nhiều child IDs giống nhau. | Query theo row domain ID/scope, không ambiguity. | Android View |
| SEL-31 | RecyclerView holder được reuse. | Tag, label, state đổi theo item mới, không còn data cũ. | Android View |
| SEL-32 | Permission dialog do OS sở hữu. | Test dùng OS automation/fixture phù hợp, không query app tag giả. | Android platform |
| SEL-33 | SwiftUI Button identifier ổn định. | `app.buttons["inspection.submit"]` khớp đúng control. | iOS SwiftUI |
| SEL-34 | SwiftUI TextField có label và ID khác nhau. | VoiceOver đọc label, XCUITest dùng ID. | iOS SwiftUI |
| SEL-35 | iOS app chạy ngôn ngữ khác. | ID giữ nguyên, label localize. | iOS localization |
| SEL-36 | Button chỉ có symbol thiếu label. | VoiceOver/accessibility test phát hiện. | iOS accessibility |
| SEL-37 | Button disabled khi note rỗng. | XCUITest `isEnabled=false`. | iOS UI |
| SEL-38 | Button bật sau nhập note. | `isEnabled=true`; action tạo trạng thái mong đợi. | iOS UI |
| SEL-39 | SwiftUI List reorder. | Mở đúng ID, không phải `cells.element(boundBy:0)`. | iOS list |
| SEL-40 | SwiftUI List lazy item chưa hiển thị. | Có scroll có giới hạn, kiểm `isHittable` trước tap. | iOS list |
| SEL-41 | UIKit table cell reuse. | ID/label được gán lại mỗi bind, không lộ item trước. | iOS UIKit |
| SEL-42 | UIKit UIButton có đúng identifier/traits. | XCUITest query button + action. | iOS UIKit |
| SEL-43 | SwiftUI `.accessibilityElement(children: .combine)`. | Grouping hợp lý, không giấu nút độc lập. | iOS accessibility |
| SEL-44 | XCUITest chỉ có `exists=true`, button bị overlay che. | Test phát hiện không hittable và UI lỗi thực. | iOS UI |
| SEL-45 | XCUITest `waitForExistence` chờ pending status. | Điều kiện có timeout, không sleep cố định. | iOS async |
| SEL-46 | iPad 2 panes cùng có Submit. | Query scope theo detail/entity, không chọn firstMatch tùy tiện. | iOS multiwindow |
| SEL-47 | UIKit keyboard che submit. | Scroll/focus đúng, không tap pixel. | iOS keyboard |
| SEL-48 | VoiceOver sau pending→success. | Trạng thái mới được nhận biết theo UI accessibility policy. | iOS accessibility |
| SEL-49 | Search nhập INSP-204. | Đúng trường tìm kiếm, không chọn ô đầu tiên bất kỳ. | E2E |
| SEL-50 | Filter DRAFT thay đổi sort order. | Query theo entity ID vẫn mở INSP-204. | E2E |
| SEL-51 | Backend trả INSP-900 khác tenant. | UI/API kiểm isolation, không hiển thị dữ liệu trái quyền. | Security E2E |
| SEL-52 | UI chuyển từ một cột sang hai cột. | Selector/role giữ ý nghĩa, đúng detail scope. | Adaptive E2E |
| SEL-53 | Rotate/recreate Activity hoặc scene. | Re-query node, đúng entity restored theo policy. | Lifecycle |
| SEL-54 | App mở confirmation sheet. | Confirm/cancel có identifiers riêng, không trùng submit ở detail. | Modal E2E |
| SEL-55 | Submit offline. | UI thể hiện `inspection.sync.pending` rõ. | Offline UI |
| SEL-56 | Network reconnect, server ACK. | Wait for success semantic state, không fixed sleep. | Offline E2E |
| SEL-57 | Backend 503. | Error/retry state có tên và action rõ, không báo success. | Error E2E |
| SEL-58 | Backend 401/403. | Auth/forbidden UX khác nhau, không dùng data tenant khác. | Security E2E |
| SEL-59 | Server commit rồi mất HTTP response. | UI giữ pending đến khi retry/ACK, backend không duplicate operation. | Offline E2E |
| SEL-60 | Account A logout/B login, callback A tới muộn. | B không thấy INSP-204 của A. | Account E2E |
| SEL-61 | Progress/status bị update nhiều lần rất nhanh. | Không announcement spam; test có sync condition rõ. | Accessibility |
| SEL-62 | Test chạy đảo thứ tự/parallel. | Selector/fixtures/scene scope không va, cleanup đúng. | CI |
| SEL-63 | CI screenshot/semantics debug. | Không log PII, raw tokens hoặc dữ liệu production. | Privacy |
| SEL-64 | Release trên Android/iOS nhiều API/OS versions. | UI selector, accessibility, adaptive layout và key flows có coverage thực. | Release |

### 19.2. Bảng ranh giới giữa selector test và các tầng khác

| Câu hỏi | UI selector test trả lời được? | Cần gì thêm |
| --- | --- | --- |
| Nút Submit có đúng action và enabled state? | **Có** với semantics + click. | Unit validator nếu logic phức tạp. |
| Screen reader đọc được trạng thái? | **Một phần** bằng label/value/role tests. | Manual TalkBack/VoiceOver/device QA. |
| Biên bản không mất sau process death? | Có thể kiểm UI sau restart. | Local DB persistence/process death test. |
| API đã kiểm tenant ownership? | Không, nếu chỉ dùng fake backend. | Authenticated backend contract tests. |
| Backend không ghi trùng khi retry? | Không chỉ bằng nhãn UI success. | Idempotency/API integration test. |
| WorkManager/BGTaskScheduler chắc chắn chạy lúc dự kiến? | Không. | OS scheduler/lifecycle tests với giới hạn platform. |
| Payload HTTP đúng schema? | Không chỉ từ tap. | HTTP adapter/contract tests. |
| Layout không bị clip ở font scale 200%? | Có thể kiểm qua UI/screenshot/layout tests. | Device matrix + accessibility review. |

### 19.3. Bốn phép thử giúp phát hiện selector giòn

1. **Đảo thứ tự list:** INSP-204 chuyển từ đầu tới cuối; test mở đúng record.
2. **Đổi locale:** ID giữ nguyên, label đúng ngôn ngữ; test business không đổi script chỉ vì copy.
3. **Thay form factor:** một cột → hai cột; selector vẫn chọn pane/entity đúng.
4. **Tạo loading bất đồng bộ:** chậm 3 giây theo fake response script; test chờ condition, không timeout ngẫu nhiên.

Nếu một test fail khi chỉ đổi màu, font hoặc vị trí item (không đổi business contract), hãy ưu tiên **cải thiện selector/synchronization**. Nếu fail vì label/action/permission/role thực sự bị mất, **không** che lỗi bằng selector linh hoạt hơn.

### 19.4. Ưu tiên test theo rủi ro

Một ứng dụng có hàng trăm nút không nhất thiết cần một E2E cho **mỗi** nút. Ưu tiên:

- Đăng nhập/đổi tài khoản và phân quyền tenant.
- Biểu mẫu nhập dữ liệu có validation.
- Submit/confirm/delete quan trọng và trạng thái chờ khi offline.
- Màn hình danh sách ảo hóa, filter/sort và navigation thích ứng.
- Permissions/OS picker, accessibility labels và status announcements.
- Các màn hình thay đổi nhiều phiên bản ngôn ngữ hoặc device sizes.

Các static labels đơn giản có thể được kiểm trong component/UI tests nhanh; backend/OS-specific cases ít hơn nhưng phải đại diện cho rủi ro đáng kể.

## 20. Tình huống nghiệm thu: một selector, nhiều bố cục và trạng thái

### 20.1. Hợp đồng và dữ liệu của case study

Vẫn là **FieldInspection Mobile**. Ta muốn chứng minh cùng một luồng mở/gửi biên bản hoạt động khi:

- Android điện thoại, danh sách một cột, tiếng Việt.
- Android tablet, danh sách/detail hai cột, reorder.
- iPhone, tiếng Anh, keyboard xuất hiện khi nhập note.
- iPad, hai-pane; có thể có nhiều scenes, test phải scope đúng active detail.

Tất cả các lần chạy dùng **fixtures synthetic tương đương**, nhưng mỗi CI worker/test run tạo namespace và backend resource IDs riêng. Các ID trong bảng là **nhãn logic minh họa**:

| Trường | Giá trị | Điều kiện trước chạy |
| --- | --- | --- |
| Account | `INSPECTOR-A`, tenant `TENANT-NORTH` | Đăng nhập đúng scope. |
| Biên bản mục tiêu | `INSP-204`, DRAFT, revision 7 | Có thể gửi. |
| Biên bản còn lại | `INSP-205`, SUBMITTED | Không được gửi lại. |
| Biên bản khác tenant | `INSP-900`, TENANT-SOUTH | A không thấy. |
| Giờ giả | `2026-12-10T09:00:00Z` | Clock injected. |
| Mạng ban đầu | OFFLINE | Không có HTTP thực. |
| ID tìm kiếm | `inspection.search.input` | Editable, accessible label. |
| ID mở mục tiêu | `inspection.open.INSP-204` | Đúng domain identity. |
| ID nhập ghi chú | `inspection.note.input` | Editable, accessibility label. |
| ID gửi | `inspection.submit` | Button, disabled trước khi note hợp lệ. |
| ID trạng thái pending | `inspection.sync.pending` | Text/status dành cho người dùng. |
| ID trạng thái success | `inspection.sync.success` | Hiển thị sau ACK phù hợp. |
| Backend canonical state | SUBMITTED revision **8** | Chỉ sau server chấp nhận. |

Để test hai cột với hai biên bản, app phải biết **detail scope đang là INSP-204**, không chỉ kiểm có một button `inspection.submit` xuất hiện ở bất kỳ nơi nào.

### 20.2. Sơ đồ hai tầng kiểm thử

~~~mermaid
flowchart TD
    SEED["Seed UI + domain fixture INSP-204 rev7"] --> UI["Android Compose / iOS XCUITest"]
    UI --> SEARCH["Select search.input by ID"]
    SEARCH --> ROW["Open INSP-204 by stable domain ID"]
    ROW --> EDIT["Type note and tap submit"]
    EDIT --> PEND["Assert pending semantics in OFFLINE mode"]
    PEND --> NET["Trigger fake network reconnect / scripted ACK"]
    NET --> SUC["Wait success semantics; verify correct detail"]
    SEED --> CONTRACT["Separate DB + HTTP + backend tests"]
    CONTRACT --> TX["Atomic outbox and request schema"]
    TX --> AUTH["Tenant authorization and idempotent revision8"]
    SUC --> CLEAN["Reset UI, data, async tasks"]
    AUTH --> CLEAN
~~~

**Chứng minh theo tầng:** UI test dùng scripted success chỉ chứng minh UI render đúng theo response; backend test dùng store thật/test server mới chứng minh transaction và idempotency. Đừng viết báo cáo “server nhận đơn thành công” chỉ vì fake đã chuyển status component.

### 20.3. Dòng thời gian điều khiển

| Thời điểm giả UTC | Sự kiện | UI kỳ vọng | Dữ liệu liên quan |
| --- | --- | --- | --- |
| **09:00:00** | Seed list, note rỗng, mạng OFFLINE. | List loaded, search field có label. | INSP-204 DRAFT rev7. |
| **09:00:10** | Search INSP-204. | Chỉ biên bản phù hợp; ID ổn định. | Không đổi server. |
| **09:00:20** | Mở INSP-204. | Detail heading đúng identity, submit disabled. | Outbox 0. |
| **09:00:30** | Nhập ghi chú synthetic. | Submit enabled và hittable. | Chưa gửi. |
| **09:00:40** | Bấm Submit khi OFFLINE. | Hiện pending status, accessible name rõ. | Local outbox 1, server vẫn DRAFT. |
| **09:01:00** | Fake network chuyển ONLINE. | Pending còn đến ACK; không báo success sớm. | Sync được kích hoạt theo test scheduler. |
| **09:01:05** | Response được chấp nhận. | Success text/semantics xuất hiện. | Canonical revision8 trong integration. |
| **09:01:10** | Kiểm và dọn. | Không còn fixture cũ hoặc overlay. | Local/server test data cleanup. |

**Giới hạn:** timeline là kịch bản test có thể điều khiển, không phải SLA OS. Nếu test tích hợp mô phỏng **backend COMMIT rồi mất HTTP response**, UI phải giữ pending cho tới retry và ACK; selector success chỉ xuất hiện sau kết quả canonical. Cần một nhánh contract test riêng cho điều này.

### 20.4. Thiết kế selector không phụ thuộc viewport

~~~text
UI component/contract:
  inspection.list
  inspection.search.input
  inspection.open.INSP-204
  inspection.detail.heading
  inspection.note.input
  inspection.submit
  inspection.sync.pending
  inspection.sync.success

Android:
  Compose onNodeWithTag + semantic role/state
  or View withId + scoped RecyclerView matcher

iOS:
  XCUITest app.buttons / app.textFields / app.staticTexts
  + stable accessibilityIdentifier and appropriate scope
~~~

Ở một màn hình list có paging, test phải **scroll đến record mục tiêu**; ở iPad hai pane, scope theo detail ID; với iPhone tiếng Anh, query identifier vẫn như cũ trong khi accessible label đã được dịch.

### 20.5. Trường hợp chờ đồng bộ phải có ý nghĩa cho người dùng

Nếu người dùng đã bấm Submit offline:

- Button có thể bị disable hoặc chuyển thành action phù hợp để không tạo double operation.
- Text/status có thể nói **“Đang chờ đồng bộ”**, không chỉ một chấm vàng.
- UI không được hiển thị **“Đã gửi”** khi chưa có ACK theo giả định sản phẩm.
- Khi lỗi mạng, người dùng thấy hướng thử lại và dữ liệu local còn.
- Với screen reader, thay đổi state được diễn đạt, không dùng tag kỹ thuật làm label.

Nếu app có policy “lưu cục bộ thành công” và “đồng bộ lên server” là hai sự kiện khác nhau, hãy có **hai tên/selector trạng thái phân biệt**. Không gộp chúng thành một `inspection.success` mơ hồ.

### 20.6. Ma trận 16 tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng đạt |
| --- | --- | --- |
| UIT-01 | Test fixture độc lập và có ownership. | Run/worker/case namespace, đúng account/tenant, DRAFT rev7. |
| UIT-02 | Selector search tồn tại đúng một field trong list scope. | `inspection.search.input` có editable semantics, label phù hợp. |
| UIT-03 | Tìm theo ID nghiệp vụ khi reorder. | INSP-204 được mở dù không là hàng đầu. |
| UIT-04 | Không hiện record khác tenant. | INSP-900 không có trong kết quả A; server auth test cũng chặn. |
| UIT-05 | Detail tương ứng entity đã chọn. | Heading/active inspection là INSP-204, không phải INSP-205. |
| UIT-06 | Submit trước khi note hợp lệ bị disable. | Button role có enabled=false; no action xảy ra. |
| UIT-07 | Nhập ghi chú làm Submit enabled. | Test input và click action đúng, không tap pixel. |
| UIT-08 | Submit offline có trạng thái pending. | `inspection.sync.pending` visible/accessible; outbox test count=1. |
| UIT-09 | Không báo success trước canonical ACK. | Success selector chưa xuất hiện khi vẫn pending/unknown. |
| UIT-10 | Reconnect, ACK làm UI chuyển success. | Wait theo state, `inspection.sync.success` xuất hiện. |
| UIT-11 | Android Compose/View có semantics chính xác. | Tag/ID trên action, role, clickability, disabled state. |
| UIT-12 | iOS SwiftUI/UIKit có identifier và VoiceOver hợp lệ. | Button/text field có accessible name và action. |
| UIT-13 | Locale vi_VN và en_US đều hoạt động. | ID giống nhau, labels được dịch phù hợp. |
| UIT-14 | Phone/tablet/iPad 2-pane không chọn nhầm panel. | Entity/detail scope đúng; no duplicate ambiguity. |
| UIT-15 | Font lớn, keyboard và loading không phá thao tác. | Scroll/focus, hittable/action, condition wait đều đúng. |
| UIT-16 | Cleanup và rerun không lệ thuộc test cũ. | Fixtures/tasks/state được reset, parallel không va ID. |

### 20.7. Thay đổi bố cục nhưng không đổi hợp đồng

Nếu một PR chuyển hàng biên bản từ `ListItem` sang `Card`, team giữ:

~~~text
inspection.open.INSP-204
inspection.note.input
inspection.submit
inspection.sync.pending
inspection.sync.success
~~~

Thử nghiệm nên **không vỡ vì tag vẫn trên action**. Nếu PR làm biến mất accessible button role hoặc một control không còn hittable ở font lớn, test **nên fail** vì đó là regression người dùng cảm nhận được.

### 20.8. Chẩn đoán ba kết quả thất bại khác nhau

| Lỗi test | Nguyên nhân khả dĩ | Hướng điều tra |
| --- | --- | --- |
| Không tìm thấy `inspection.open.INSP-204` | Chưa load trang, tag sai, item bị filter, fixture thiếu | Kiểm fixture, scroll/semantics tree, query scope. |
| Tìm thấy Submit nhưng tap không được | Disabled thật, keyboard/overlay che, role/action mất | Kiểm validation, hittability, layout và accessibility. |
| Submit đã tap nhưng không thấy success | Backend chưa ACK, fake script chưa release, UI state reducer lỗi | Kiểm pending, outbox, network/test clock và retry contract. |

Đừng xử lý cả ba bằng tăng timeout/sleep. **Mỗi lỗi thuộc một lớp khác nhau**: tìm phần tử, tương tác và hệ thống sau tương tác.

**Kết luận case study:** selector tốt phải giữ **danh tính hành động và entity** qua đổi layout/locale, nhưng cũng phải cho test phát hiện **nghĩa bị sai** (role, label, state, khả năng thao tác) và **kết quả chưa xảy ra**. Nó là hợp đồng kết nối UX, accessibility và automation; không phải mẹo truy vấn cây giao diện ngắn hơn.

## 21. Bài tập thực hành độc lập: màn hình kiểm kê kho

### 21.1. Đề bài

Thiết kế selectors và accessibility semantics cho ứng dụng **StockCount Mobile**, hỗ trợ Android (Compose và một màn hình View legacy) cùng iOS (SwiftUI, một component UIKit). Đây là **bài tập độc lập với FieldInspection**, không dùng chung IDs, tenants, revision hoặc timestamps của mục 20.

**Dữ kiện bắt buộc:**

| Dữ liệu | Giá trị của bài tập | Ý nghĩa |
| --- | --- | --- |
| Account hiện tại | `COUNTER-C`, tenant `DEPOT-EAST` | Có quyền xác nhận kiểm kê. |
| Account khác | `COUNTER-D`, tenant `DEPOT-WEST` | Không được xem/sửa phiếu EAST. |
| Phiếu mục tiêu | `CNT-330`, status `OPEN`, revision **4** | Có thể nhập số lượng và xác nhận. |
| Phiếu không thể sửa | `CNT-331`, status `LOCKED`, revision **2** | Không được xác nhận. |
| Số lượng nhập | **12** đơn vị | Dữ liệu synthetic, được phép submit. |
| Network ban đầu | `OFFLINE` | Chỉ stage local outbox. |
| Đồng hồ giả | `2026-12-12T14:00:00Z` | Dùng cho deterministic fixtures. |
| Operation ID | `OP-CONFIRM-330-1` | Không đổi khi retry. |
| Kết quả server | `CONFIRMED`, revision **5** | Sau ACK, không trước đó. |
| Màn hình hẹp | Android phone/iPhone, list một cột | Item CNT-330 đứng thứ nhất ban đầu. |
| Màn hình rộng | Android tablet/iPad, list/detail hai cột | CNT-330 đứng thứ năm sau sort. |
| Locale | `vi_VN` và `en_US` | Text dịch, IDs giữ ổn định. |

Giả định backend test có fixture API riêng, không dùng production data. Khi chạy parallel CI, mỗi worker được namespace riêng và backend trả **record IDs thực** gắn với fixture; các mã CNT-330/CNT-331 ở trên là **logical test labels**. Khi iOS có hai scenes, test chỉ thao tác trên scene đã chọn. Khi nút Submit bị disabled, user không thể gửi phiếu đã khóa; test **không dùng force tap** để vượt điều kiện này.

### 21.2. Nhiệm vụ

1. Thiết kế registry selectors cho **list, search, filter, row, open, detail heading, quantity input, confirm button, pending, success, error và retry**.
2. Đặt tên ổn định theo mẫu `stock.<area>.<action>[.<id>]` hoặc một quy ước nhất quán do nhóm chọn.
3. Chỉ ra selector nào phải có domain ID, selector nào chỉ cần ID cố định trong một detail scope.
4. Thiết kế **accessible role, label, value, state, hint** cho ô nhập số lượng, nút Xác nhận và ba trạng thái sync.
5. Phân biệt tên **đọc bởi TalkBack/VoiceOver** với ID kỹ thuật dùng bởi Compose/XCUITest.
6. Viết Composable cho số lượng và nút xác nhận, dùng `Modifier.testTag` đúng node và semantics phù hợp.
7. Viết Compose UI test: phiếu OPEN, quantity rỗng thì Confirm disabled; nhập `12` thì enabled; click gọi callback đúng record.
8. Viết `LazyColumn` dùng `items(key = { it.id })` và tag `stock.open.<id>`; test scroll đến CNT-330 dù nó đứng thứ năm.
9. Viết test View legacy với `R.id.stock_confirm`, Espresso `withId`; giải thích cách scope RecyclerView child có ID trùng.
10. Viết SwiftUI `TextField` số lượng và Button Confirm có `accessibilityIdentifier`, label dịch và state disabled đúng.
11. Viết XCUITest chọn button bằng ID, không chọn chuỗi “Xác nhận”; kiểm role, enabled và kết quả sau tap.
12. Viết UIKit reusable cell `configure` đặt lại identifier theo item ID và reset trong `prepareForReuse`.
13. Thử thay thứ tự list, filter và phân trang; chứng minh automation vẫn mở đúng CNT-330.
14. Thiết kế test font lớn/keyboard, kiểm nút vẫn hittable hoặc có thể scroll tới; không dùng tọa độ.
15. Thiết kế test locale vi_VN/en_US: ID không đổi, accessible label đổi theo ngôn ngữ.
16. Thiết kế test iPad hai scene/panes, không chọn nhầm CNT-331 khi selectors trùng scope.
17. Thiết kế fake network từ OFFLINE sang ONLINE, assert pending status trước ACK và success sau ACK.
18. Với test riêng, backend trả 403 khi COUNTER-D cố sửa phiếu EAST; giải thích vì sao UI test fake 403 **không chứng minh** server authorization.
19. Tạo một ca response đến muộn sau account switch, chứng minh scene của D không hiển thị dữ liệu C.
20. Viết **ít nhất 24 ca test** chia selector contract, Compose/View, SwiftUI/UIKit, accessibility, async và integration.
21. Nêu cách seed/cleanup dữ liệu, reset permission/keyboard/navigation, dừng callbacks/Tasks và tránh log PII.
22. Viết một ADR ngắn giải thích vì sao team giữ **semantic ID ổn định** khi đổi từ list một cột sang hai cột, và khi nào cần thêm scope theo scene/entity.

### 21.3. Gợi ý registry đề xuất

Đây là **một lời giải tham khảo**, không phải đáp án duy nhất:

| ID ổn định | Control/state | Accessibility |
| --- | --- | --- |
| `stock.list` | Danh sách phiếu kiểm kê | Scroll/list. |
| `stock.search.input` | Ô tìm phiếu | Editable, label “Tìm phiếu kiểm kê”. |
| `stock.filter.status` | Bộ lọc trạng thái | Button/menu, selected state. |
| `stock.open.CNT-330` | Mở đúng phiếu CNT-330 | Button, label “Mở phiếu CNT-330”. |
| `stock.detail.heading` | Tiêu đề detail | Heading có identity đúng. |
| `stock.quantity.input` | Số lượng | Editable, label “Số lượng”, giá trị 12. |
| `stock.confirm` | Xác nhận kiểm kê | Button, enabled theo validation/status. |
| `stock.sync.pending` | Chờ đồng bộ | Status text/value rõ. |
| `stock.sync.success` | Đã xác nhận | Status text/value rõ sau ACK. |
| `stock.sync.error` | Có lỗi | Error status, không chỉ icon màu đỏ. |
| `stock.retry` | Thử lại | Button, hành động cụ thể. |

Nếu UI rộng có hai detail panes, thay vì để hai `stock.confirm` trong một query scope, có thể dùng `stock.detail.CNT-330` làm container và query con, hoặc dùng `stock.confirm.CNT-330` theo rule áp dụng chung. Không đổi ID chỉ vì font lớn hoặc button chuyển từ bottom bar lên toolbar.

### 21.4. Dòng thời gian và câu hỏi tính trạng thái

| Mốc giả UTC | Sự kiện | Kỳ vọng UI |
| --- | --- | --- |
| **14:00:00** | Open CNT-330 rev4, quantity rỗng, OFFLINE. | Confirm disabled. |
| **14:00:10** | User nhập 12. | Confirm enabled. |
| **14:00:20** | User bấm Confirm. | Pending status hiển thị, local operation được stage. |
| **14:00:30** | Backend vẫn chưa kết nối. | Không báo success. |
| **14:01:00** | Kết nối ONLINE; backend chấp nhận. | Success status; canonical revision5. |
| **14:01:10** | UI xoay/đổi sang tablet hai cột. | Vẫn hiển thị đúng CNT-330 và status. |
| **14:01:30** | Teardown. | Không còn test-owned state. |

Câu hỏi:

- Tại 14:00:30, selector `stock.sync.success` có được tồn tại không, theo contract đã nêu?
- Nếu user sort CNT-330 từ vị trí 1 xuống vị trí 5, `stock.open.CNT-330` có thay đổi không?
- Nếu COUNTER-D đăng nhập trong lúc callback cũ của C đang chờ, state nào được phép xuất hiện trên màn hình D?
- Khi service trả HTTP 503, nên hiển thị pending/error/retry gì theo policy thay vì ép test “đã xác nhận”?
- Khi số lượng nhập không hợp lệ (âm, trống, vượt giới hạn), role/state của Confirm có thể phản ánh ra sao?

### 21.5. Gợi ý tự đối chiếu

**Tại 14:00:00:** Confirm phải disabled; test kiểm role/button và disabled state, không chỉ màu xám. **Tại 14:00:10:** quantity 12 được parser/validation chấp nhận, button enabled. **Tại 14:00:20–14:00:30:** pending status xuất hiện, success **chưa** xuất hiện nếu server chưa ACK; outbox có operation ID ổn định.

**Sau reconnect:** khi backend trả canonical rev5, UI mới có success status. Nếu request đầu được backend commit nhưng HTTP response mất, client vẫn pending/unknown tới khi retry/ACK, không tự tuyên bố success. Cần một API/idempotency test riêng để chứng minh server không tạo rev6 từ duplicate.

**Khi sort:** mở đúng CNT-330 qua stable entity ID, không chọn row thứ năm bằng index cứng. **Khi đổi account:** callback thuộc C không render vào D; backend kiểm tenant thật, không tin mock 403. **Khi 503:** hiển thị thông báo chưa đồng bộ/thử lại phù hợp, giữ dữ liệu, không che lỗi bằng status success.

**Accessibility:** label/role phải mang ý nghĩa đối với người dùng (“Số lượng”, “Xác nhận kiểm kê”), test ID là technical key. Nếu font lớn làm button bị clip, đó là bug UX; test không được coi “ID tồn tại” là đã đạt.

### 21.6. Câu hỏi tự kiểm tra

1. Selector ổn định khác ngữ nghĩa accessibility như thế nào?
2. Khi đổi từ tiếng Việt sang tiếng Anh, thuộc tính nào nên thay và thuộc tính nào nên giữ?
3. Vì sao `testTag` không tự cung cấp contentDescription cho TalkBack?
4. Vì sao `accessibilityIdentifier` không thể thay `accessibilityLabel`?
5. Khi một nút chỉ có icon, cần khai báo thông tin gì?
6. `role` và `isEnabled` giúp phát hiện lỗi nào mà `exists` không phát hiện?
7. Vì sao đặt tag lên Text con thay vì Button có thể khiến test lệch với cây semantics?
8. Khi nào nên dùng Compose `useUnmergedTree`? Có nên dùng chỉ để che lỗi label/role không?
9. Vì sao `clearAndSetSemantics` có thể nguy hiểm với interactive children?
10. Một LazyColumn chưa compose item ngoài viewport; test nên làm gì thay vì báo item không có?
11. Vì sao stable `items(key=id)` và `testTag(id)` không đồng nghĩa?
12. Một RecyclerView dùng cùng `R.id.open` trong mọi row; làm sao chọn đúng CNT-330?
13. Khi cell UIKit reuse, những trường accessibility nào phải được cập nhật?
14. Vì sao `firstMatch` có thể che lỗi duplicate identifiers?
15. Khi XCUITest element tồn tại nhưng `isHittable=false`, nguyên nhân có thể là gì?
16. Khi có hai iPad scenes, có nhất thiết mọi selector toàn app phải khác nhau không?
17. Vì sao text-only selector dễ vỡ khi localization?
18. Khi nào text selector vẫn là lựa chọn đúng?
19. Tại sao UI test không được tuyên bố backend idempotency chỉ từ status success?
20. Vì sao một test delay 5 giây bằng sleep có thể vẫn flaky?
21. Permission dialog OS có nằm trong cùng cây app semantics như một button Compose không?
22. Vì sao screenshot test không thay thế được VoiceOver/TalkBack test?
23. Những loại thông tin nào tuyệt đối không nên xuất hiện trong identifier hay semantic tree debug?
24. Một PR đổi layout nhưng giữ behavior có nên tự động đổi mọi selector không?

## 22. Checklist triển khai, phát hành và tài liệu tra cứu

### 22.1. Selector contract

- [ ] Mỗi control quan trọng có **selector gắn với chức năng**, không gắn với tọa độ/vị trí hoặc tên class.
- [ ] Định danh dùng chung có quy ước `feature.area.action[.stable-id]` hoặc quy ước tương đương được nhóm thống nhất.
- [ ] Với list item, ID dựa **stable domain identity**, không dựa index, text hiển thị, thứ tự sort.
- [ ] Không nhúng email, số điện thoại, địa chỉ, access token hoặc raw dữ liệu nhạy cảm vào selector.
- [ ] Mọi ID cần duy nhất trong **query scope** được xác định; multiple panes/scenes có cách scope hoặc instance key.
- [ ] Test không dùng `firstMatch` để che duplicate IDs không mong muốn.
- [ ] ID được gắn trên **node thực hiện action**, không chỉ text/icon con.
- [ ] ID không đổi khi chỉ sửa màu, bố cục, wording hoặc locale mà hành vi nghiệp vụ không đổi.
- [ ] Khi hành vi đổi nghĩa, registry, selector và automation được cập nhật có review.
- [ ] Selector constants có **independent contract check** khi được dùng bởi automation consumer ngoài repo.
- [ ] Có người sở hữu registry và quy trình review thay đổi trong PR.

### 22.2. Accessibility semantics và UX

- [ ] Button, checkbox, switch, text input, progress, heading, list có role/action/state đúng.
- [ ] Icon-only controls có label dễ hiểu, đã localize.
- [ ] Visible label và accessible name phù hợp với người dùng, không dùng technical test ID làm label.
- [ ] Trạng thái disabled/checked/selected/expanded được expose rõ.
- [ ] Status pending/success/error không chỉ biểu thị bằng màu hoặc icon.
- [ ] Live announcement hoặc cách đọc trạng thái được thiết kế có mục đích, không spam.
- [ ] Grouping/merged semantics không làm mất child actions.
- [ ] Touch target, text scale, contrast và keyboard/focus navigation được kiểm trên form factors mục tiêu.
- [ ] Test tự động kiểm roles/labels/values/states khi áp dụng; có manual TalkBack/VoiceOver QA ở các flow quan trọng.
- [ ] Screen reader tree/debug logs chỉ dùng dữ liệu synthetic; không lộ PII/secret.
- [ ] RTL/localized labels không làm selector business flow bị đổi.

### 22.3. Jetpack Compose

- [ ] `Modifier.testTag` đặt trên clickable/form node có ý nghĩa; không giả nó là contentDescription.
- [ ] Dùng Material components khi phù hợp để giữ role/action/disabled semantics chuẩn.
- [ ] Custom `Modifier.clickable` có role và accessible name hợp lệ.
- [ ] Test `onNodeWithTag` kết hợp `assertIsDisplayed/assertIsEnabled/assertHasClickAction` theo contract.
- [ ] Với disabled state, có test `assertIsNotEnabled` và không cho business side effect.
- [ ] `mergeDescendants` và `clearAndSetSemantics` đã review ảnh hưởng accessibility.
- [ ] `useUnmergedTree` chỉ dùng có lý do, không để che merged-tree regression.
- [ ] LazyColumn `items(key = { it.id })` và tag theo domain ID; test scroll item ngoài viewport.
- [ ] Paging/filter/sort không khiến test chọn sai item.
- [ ] TestTagsAsResourceId/UIAutomator bridge được xác minh theo Compose version nếu thật sự cần.
- [ ] Compose test rule có fixture/DI rõ; network/WorkManager bên ngoài framework idling được điều khiển.

### 22.4. Android Views, Espresso và system UI

- [ ] Android View controls có `android:id` ổn định, đúng resource scope.
- [ ] Labels/contentDescription dùng string resources phù hợp, không nhúng ID máy móc.
- [ ] Espresso `withId` được kết hợp scope khi có repeated child views.
- [ ] RecyclerView test dùng entity matcher/scroll action; không hardcode vị trí cho business flow.
- [ ] View holder `onBind` và reuse luôn cập nhật ID, label, selected/disabled state.
- [ ] Hybrid Compose/View được test với công cụ đúng tầng, không giả Composable là một native View riêng.
- [ ] UIAutomator/system automation chỉ dùng khi cần thao tác OS UI, với OS/version/locale đã kiểm soát.
- [ ] Camera/location/notification permission states được setup và reset có chủ đích.
- [ ] Activity recreation/rotation/back navigation không làm test dùng stale View reference.
- [ ] Screenshot tests bổ sung cho layout nhưng không thay semantic/accessibility tests.

### 22.5. SwiftUI, UIKit và XCUITest

- [ ] `.accessibilityIdentifier` gắn lên đúng Button/TextField/TextEditor/list action.
- [ ] `.accessibilityLabel/.accessibilityValue/.accessibilityHint` diễn đạt ngữ nghĩa thật, đã localize.
- [ ] `.accessibilityElement(children: ...)` không che interactive children.
- [ ] XCUITest chọn đúng element type như `buttons/textFields/staticTexts`, tránh query `any` che role sai.
- [ ] Khi test một control được kỳ vọng duy nhất, kiểm uniqueness trong scope.
- [ ] `waitForExistence` được dùng với timeout; kiểm `isHittable/isEnabled` khi tương tác.
- [ ] Scroll item chưa nằm trong viewport có giới hạn và chẩn đoán khi không tìm được.
- [ ] UIKit `UITableView/UICollectionView` cells gắn identifier theo entity và reset/rebind khi reuse.
- [ ] iOS `TextField` với `TextEditor` được truy vấn theo element type tương ứng.
- [ ] XCUITest launch fixture có test target/setup thật, không tự tin rằng launch args tự tạo state.
- [ ] iPad multi-scene/two-pane được scope theo active window/entity.
- [ ] Keyboard, sheet, navigation và process/scene lifecycle được test với semantic actions, không tap pixel.
- [ ] VoiceOver review kiểm focus order, role, state announcements, Dynamic Type và layout.

### 22.6. Bất đồng bộ, offline và dữ liệu kiểm thử

- [ ] Fixture seed account/tenant/record/revision/locale/time/network rõ, có preflight invariants.
- [ ] Test có fake backend/response script deterministic khi mục tiêu là UI state.
- [ ] Không dùng `Thread.sleep`/`sleep` làm biện pháp đồng bộ mặc định.
- [ ] Có condition wait/idling/virtual-time phù hợp với nguồn async trong ứng dụng.
- [ ] Timeout thất bại có diagnostics: selector, expected state, current state, fixture ID, không có PII.
- [ ] Pending state và success state có **selectors khác nhau và semantics có ý nghĩa**.
- [ ] Success chỉ được hiển thị sau canonical ACK theo business contract.
- [ ] UI test không bị xem là bằng chứng backend authorization, transaction atomicity hay idempotency nếu chỉ có fake service.
- [ ] Có tests API/DB riêng cho request schema, tenant permission, outbox và retry cùng operation ID.
- [ ] Late callbacks sau account switch không làm render dữ liệu account trước.
- [ ] Test teardown hủy Tasks/Flows/WorkManager test-owned work, dọn DB/cache/files/server fixtures.
- [ ] Backend test resources có run/worker/case namespace, cleanup idempotent và TTL janitor nếu cần.

### 22.7. Tiêu chí chất lượng trước release

| Yêu cầu | Bằng chứng chấp nhận |
| --- | --- |
| Selector bền qua refactor giao diện | Chạy cùng business tests trước/sau chuyển List→Grid/2-pane. |
| Bản địa hóa | ID không đổi; labels đúng vi_VN/en_US ở test đã đặt locale. |
| Accessibility | Role/name/value/state đúng; manual TalkBack/VoiceOver trên flow trọng yếu. |
| Responsive | Phone/tablet/iPad, font lớn, keyboard, safe area có thể tương tác đúng. |
| Danh sách dài | Có thể tìm đúng entity theo ID dù paging/sort/filter. |
| Async | Pending/error/success có waits theo condition và timeout có lý do. |
| Đa tài khoản | Query/late callbacks được scope, không rò tenant khác. |
| Tích hợp | HTTP/DB/backend tests xác minh những phần UI fake không thể chứng minh. |
| CI ổn định | Test chạy riêng/đảo thứ tự/parallel và dọn sạch sau failure. |
| Privacy | Không có token/PII trong identifiers, logs, snapshots. |

Một pipeline xanh chỉ nhờ selector quá rộng (ví dụ `anyButton.firstMatch`) chưa đáng tin: **test phải bảo đảm đã tác động đúng entity, đúng role và đúng trạng thái**. Ngược lại một test thất bại vì accessibility role mất sau refactor là tín hiệu có giá trị cần sửa sản phẩm, không nên tắt assertion để đạt xanh.

### 22.8. Tài liệu chính thức cần kiểm theo SDK đang dùng

Các Compose Test APIs, accessibility bridge, XCTest queries và OS permission screens có thể thay đổi theo phiên bản. Khi triển khai trong dự án, kiểm tài liệu cho **AndroidX Compose/Android SDK/iOS/Xcode** đang dùng và chạy test trên thiết bị/CI phù hợp:

- [Android Developers — Test Jetpack Compose apps](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics)
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility)
- [Android Developers — Testing overview](https://developer.android.com/training/testing)
- [Android Developers — Espresso](https://developer.android.com/training/testing/espresso)
- [Android Developers — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator)
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility)
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest)
- [Apple Developer — XCUIElement](https://developer.apple.com/documentation/xctest/xcuielement)
- [Apple Developer — XCUIApplication](https://developer.apple.com/documentation/xctest/xcuiapplication)
- [Apple Developer — SwiftUI accessibility](https://developer.apple.com/documentation/swiftui/accessibility)
- [Apple Developer — UIAccessibility (UIKit)](https://developer.apple.com/documentation/uikit/uiaccessibility)
- [Apple Human Interface Guidelines — Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility)
- [W3C — Web Content Accessibility Guidelines](https://www.w3.org/WAI/standards-guidelines/wcag/)

**Ghi nhớ:** Selector ổn định chọn **đúng hành động, đúng đối tượng và đúng phạm vi**, không dựa vào tọa độ, vị trí, màu hoặc chuỗi dịch. Android Compose dùng `testTag` cùng semantics/role/state; Android View dùng `resource ID` và query có scope; iOS SwiftUI/UIKit dùng `accessibilityIdentifier` tách biệt với label/value/hint cho VoiceOver. **Test tìm thấy một ID chưa đủ**: control còn phải dễ hiểu với người dùng, có trạng thái đúng, tương tác được và tạo ra kết quả mong đợi. Hãy kiểm **list ảo hóa, localization, adaptive UI, async waits, account scope và privacy** trong dữ liệu synthetic; dùng UI tests cùng adapter/API/DB tests để không nhầm một nhãn “thành công” với backend đã xác minh. Bảo trì selector như một **hợp đồng UX–accessibility–automation**, và chỉ đổi nó khi ý nghĩa thực sự thay đổi.
