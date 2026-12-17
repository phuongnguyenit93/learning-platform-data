# Identity, cập nhật view và tác động đến việc giữ trạng thái

## 1. Vì sao identity quan trọng trong giao diện khai báo?

Trong lập trình giao diện khai báo (*declarative UI*), người phát triển mô tả **giao diện cần trông thế nào từ trạng thái hiện tại**, còn framework quyết định phần nào cần cập nhật. SwiftUI trên iOS và Jetpack Compose trên Android đều làm việc với sự thay đổi dữ liệu qua nhiều lần dựng giao diện. Nhưng để giữ đúng hành vi, framework phải trả lời câu hỏi: **phần tử ở lần dựng này có phải cùng phần tử ở lần dựng trước hay không?**

Thông tin dùng để trả lời câu hỏi ấy là **identity (danh tính của thành phần UI)**. Khi được coi là cùng thành phần, một số trạng thái cục bộ như hàng đang mở rộng, trạng thái chọn hoặc hiệu ứng có thể tiếp tục theo phạm vi của framework. Khi bị xem là thành phần mới, state có thể khởi tạo lại, focus mất, animation hoặc tác vụ bất đồng bộ chạy lại.

Ví dụ xuyên suốt là **FieldNotes**, ứng dụng báo cáo kiểm tra thiết bị trên Android và iOS. Một danh sách bản nháp có ba mục A, B, C. Kỹ thuật viên mở rộng B, sau đó danh sách đổi thứ tự thành C, A, B. UI đúng phải giữ trạng thái mở rộng cho **B**, không chuyển nhầm sang mục ở vị trí cũ của B. Nếu đang nhập ghi chú, lỗi identity còn có thể làm người dùng tưởng nội dung đã mất hoặc áp nhầm nội dung sang báo cáo khác.

Bài thuộc chương **Giao diện khai báo** của chương trình phát triển ứng dụng di động Android/iOS. Nó kết nối cơ chế UI gốc với vòng đời, lưu trữ ngoại tuyến, tác vụ nền, kiểm thử và việc lựa chọn công nghệ đa nền tảng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **model identity**, **UI identity**, **state giao diện** và **dữ liệu nghiệp vụ bền vững**.
2. Giải thích identity theo **cấu trúc và định danh tường minh của SwiftUI**.
3. Giải thích identity theo **call site, vị trí và key của Jetpack Compose**.
4. Sử dụng **ForEach/Identifiable/.id** và **key/LazyColumn items(key)** khi danh sách thay đổi.
5. Chọn **@State, @StateObject, remember, rememberSaveable, state hoisting** theo đúng lifetime.
6. Phân biệt cập nhật body/recomposition với mất identity hoặc process death.
7. Kiểm soát side effect, điều hướng, focus và dữ liệu đến muộn theo ID.
8. Thiết kế test cho reorder, thêm/xóa bản ghi, đổi bố cục, vòng đời và offline.

**Phạm vi phiên bản:** mẫu mã dựa trên các cơ chế phổ biến của SwiftUI và AndroidX Compose. Trước khi áp dụng vào sản phẩm, đối chiếu API availability, deployment target, minSdk, thư viện và cấu hình build của dự án. Các ví dụ rút gọn tập trung vào nguyên lý, không phải một project hoàn chỉnh.

## 2. Bốn khái niệm cần tách bạch

| Khái niệm | Câu hỏi nó giải quyết | Ví dụ |
|---|---|---|
| **Model identity** | Đây là bản ghi nghiệp vụ nào? | Biên bản có ID ổn định **draft-B** trong database. |
| **UI identity** | Node UI hiện tại có nối tiếp node trước không? | Hàng B vẫn được nhận diện là B sau sắp xếp. |
| **UI state** | Người dùng đang tương tác thế nào? | Hàng B mở rộng, trường nhập đang có focus. |
| **Persistent domain data** | Nội dung nào phải sống qua process death? | Ghi chú, ảnh, hàng đợi đồng bộ đã lưu. |

Hai object có nội dung giống nhau không nhất thiết là cùng identity. Ngược lại, một model có cùng ID có thể được trình bày bởi **hai UI node độc lập**, ví dụ xuất hiện ở danh sách “Gần đây” và “Tất cả”. Identity của model giúp đối chiếu bản ghi; identity của node thuộc phạm vi cây giao diện và framework.

### 2.1. State không có một thời hạn sống duy nhất

| State | Nơi thường sở hữu | Không được giả định |
|---|---|---|
| Hàng mở rộng/thu gọn | State tại row hoặc parent danh sách | Tự nhớ mãi khi row bị xóa khỏi UI. |
| Tab đang chọn, bộ lọc | Owner của màn hình/navigation | Tự khôi phục trong mọi cold launch. |
| Ghi chú đang gõ | Editor model hoặc Binding/state được quản lý rõ | Đã được ghi bền vững chỉ vì còn trên màn hình. |
| Danh sách đang tải/lỗi | ViewModel/observable model | Object còn sống khi owner bị loại và tiến trình chết. |
| Bản nháp đã lưu | Repository/database | Được backend xác nhận đồng bộ. |
| Trạng thái server | Backend, qua đồng bộ và cache có quy tắc | Có thể suy ra từ hiệu ứng animation hoặc snackbar. |

**Nguyên tắc:** giữ **đúng state, ở đúng owner, trong đúng lifetime**. Không phải giữ mọi state vô hạn.

## 3. Cập nhật view, giữ identity và làm mới state

~~~mermaid
flowchart TD
    A["State đầu vào đổi"] --> B["Framework đánh giá lại phần UI cần thiết"]
    B --> C{"Node mới có cùng identity với node trước?"}
    C -- "Có" --> D["Tiếp nối storage/effect theo hợp đồng của framework"]
    C -- "Không" --> E["Node mới: khởi tạo state và effect tương ứng"]
    D --> F["Cập nhật giao diện"]
    E --> F
    F --> G{"Có dữ liệu cần sống qua process death?"}
    G -- "Có" --> H["Repository / lưu trữ bền vững"]
    G -- "Không" --> I["UI state tạm trong lifetime phù hợp"]
~~~

Sơ đồ là mô hình khái niệm: SwiftUI và Compose không có thuật toán nội bộ giống hệt nhau.

- **SwiftUI** có thể đánh giá lại thuộc tính **body** của View. Một bản sao mới của value-type View không có nghĩa storage **@State** bị reset nếu identity còn được giữ.
- **Jetpack Compose** có thể **recompose** các Composable liên quan khi state mà chúng đọc thay đổi. **remember** có thể tiếp tục giữ giá trị nếu vị trí/key trong composition được nhận diện như trước.
- Cả hai đều có thể tối ưu bằng cách bỏ qua một số tính toán; **không đặt lệnh lưu/gửi dữ liệu trực tiếp trong code render vì số lần render không được bảo đảm**.
- Khi node bị loại khỏi cây UI và xuất hiện lại, việc phục hồi state phụ thuộc cơ chế ownership/saved state, không chỉ tên hàm hay tên View.

Identity là vấn đề **đúng dữ liệu và hành vi**, không chỉ là tối ưu tốc độ render.

## 4. SwiftUI: structural identity

SwiftUI có thể nhận diện View theo **cấu trúc của cây view**: vị trí và nhánh mã mà View nằm trong đó. Hai nhánh điều kiện trông giống nhau vẫn có thể là hai vị trí cấu trúc khác nhau.

~~~swift
import SwiftUI

struct StatusCard: View {
    let compact: Bool

    var body: some View {
        if compact {
            Text("Chờ đồng bộ")
                .font(.caption)
        } else {
            Text("Chờ đồng bộ")
                .font(.headline)
        }
    }
}
~~~

Với Text đơn giản, hậu quả có thể không dễ nhìn thấy. Nhưng nếu mỗi nhánh chứa một editor có **@State**, việc chuyển nhánh có thể tạo identity mới và reset trạng thái cục bộ.

Khi chỉ đổi **cách trình bày**, có thể giữ một cấu trúc ổn định:

~~~swift
struct StatusCardStable: View {
    let compact: Bool

    var body: some View {
        Text("Chờ đồng bộ")
            .font(compact ? .caption : .headline)
    }
}
~~~

Không có nghĩa mọi modifier đều có semantics identity như nhau; bài học là **đừng vô tình tạo hai editor stateful riêng chỉ để thay kích thước, màu hoặc padding**. Nếu thiết kế thật sự có hai layout khác nhau, hoist state cần giữ lên owner chung.

## 5. SwiftUI: explicit identity với Identifiable và ForEach

Khi hiển thị collection có thể thêm, xóa hoặc thay đổi thứ tự, cung cấp **ID ổn định cho từng phần tử**. Ví dụ:

~~~swift
import SwiftUI

struct Draft: Identifiable, Hashable {
    let id: String
    let title: String
}

struct DraftRow: View {
    let draft: Draft
    @State private var expanded = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button(draft.title) {
                expanded.toggle()
            }
            if expanded {
                Text("Thông tin bản nháp")
            }
        }
    }
}

struct DraftList: View {
    let drafts: [Draft]

    var body: some View {
        List {
            ForEach(drafts) { draft in
                DraftRow(draft: draft)
            }
        }
    }
}
~~~

**ForEach** sử dụng **draft.id** để đối chiếu item. Nếu người dùng mở rộng B rồi danh sách đổi từ A/B/C sang C/A/B, state gắn với hàng có ID B có thể tiếp tục, thay vì chuyển theo vị trí chỉ số. Trường hợp B bị **loại khỏi cây UI hoàn toàn**, row-local **expanded** có thể mất; nếu cần giữ sau khi lọc/ẩn lâu, phải có owner khác.

### 5.1. Phản ví dụ: ID ngẫu nhiên mỗi lần truy cập

~~~swift
struct WrongDraft: Identifiable {
    var id: UUID { UUID() } // Sai: mỗi lần truy cập lại là ID khác.
    let title: String
}
~~~

ID bất ổn khiến một bản ghi trông như item mới, có thể reset state, animation hoặc hiệu ứng. Tạo ID **một lần** và giữ cùng dữ liệu:

~~~swift
struct CorrectDraft: Identifiable {
    let id: UUID
    let title: String
}
~~~

Không dùng **tiêu đề** làm ID nếu có thể trùng hoặc được sửa. Nếu server chưa cấp ID cho bản nháp offline, dùng **localDraftID** ổn định thay vì thay đổi key tùy theo việc đồng bộ.

## 6. SwiftUI: @State theo identity, không theo từng lần body

**@State** là storage do SwiftUI quản lý theo **view identity và lifetime**. Một View struct có thể được dựng lại nhiều lần nhưng state có thể vẫn còn nếu hệ thống xác định là cùng View.

| Tình huống | Điều nên kỳ vọng và kiểm thử |
|---|---|
| Một thuộc tính input thay đổi, identity giữ nguyên | @State có thể tiếp tục. |
| Body tính lại khi theme/locale thay đổi | Không mặc định reset state. |
| Row ForEach reorder với ID ổn định | State nên đi cùng ID row đúng. |
| Row có ID thay đổi vô cớ | Có thể bị xem như row mới và reset state. |
| View bị loại khỏi cây UI | Storage của nó có thể bị hủy. |
| Parent đổi .id, thay identity của subtree | Descendant state có thể khởi tạo lại. |
| Process chết, app được khởi động mới | Không dựa vào @State để giữ bản nháp đã lưu. |

### 6.1. @State initialValue không tự theo mọi thay đổi model

~~~swift
struct NoteEditor: View {
    let initialNote: String
    @State private var note: String

    init(initialNote: String) {
        self.initialNote = initialNote
        _note = State(initialValue: initialNote)
    }

    var body: some View {
        TextField("Ghi chú", text: $note)
    }
}
~~~

Giá trị ban đầu của state được thiết lập cho **lifetime của view identity**, không phải một Binding theo dõi mãi thuộc tính initialNote. Nếu cùng editor identity được parent cấp một ghi chú mới, đừng mặc định @State sẽ cập nhật thành giá trị mới. Với form gắn model, dùng **Binding**, state hoisting hoặc một editor model có quy tắc chuyển bản ghi rõ ràng.

## 7. SwiftUI: .id có thể reset có chủ đích

Modifier **.id(value)** gán định danh tường minh cho nhánh View. Nếu value thay đổi, SwiftUI có thể xem subtree đó là một thực thể mới và khởi tạo lại state.

~~~swift
struct EditorHost: View {
    let selectedDraftID: String

    var body: some View {
        DraftEditor(draftID: selectedDraftID)
            .id(selectedDraftID)
    }
}
~~~

**DraftEditor** ở đây là kiểu do dự án định nghĩa. Khi đổi A sang B, reset có thể giúp tạo editor riêng cho B. Nhưng nếu A còn nội dung chưa lưu, **reset vô điều kiện là nguy hiểm**. Phải lưu hoặc hỏi xác nhận trước khi thay identity.

Tránh dùng **.id(UUID())** để ép refresh mỗi lần render. Hậu quả có thể là mất focus, cuộn về đầu, khởi động lại task và xóa trạng thái form. Nếu cần lấy dữ liệu mới, cập nhật **nguồn state** hoặc kích hoạt refresh có điều kiện.

### 7.1. Khi reset thật sự hợp lý

- Người dùng chuyển sang một bản ghi khác và editor mới cần state riêng.
- Hết phiên, đổi tài khoản và cần loại bỏ UI state nhạy cảm của người cũ.
- Người dùng chọn thao tác **Đặt lại biểu mẫu** sau khi xác nhận.

**Reset state UI không được ngầm xóa dữ liệu trong database**, trừ khi nghiệp vụ có lệnh xóa rõ.

## 8. SwiftUI: quyền sở hữu object model

Với model kiểu tham chiếu, cần hiểu **ai tạo/giữ object**:

| Công cụ | Chức năng thường dùng | Giới hạn |
|---|---|---|
| **@State** | UI state cục bộ; trong các phiên bản mới còn có thể sở hữu model Observation phù hợp | Không phải nơi lưu dữ liệu nghiệp vụ vĩnh viễn. |
| **@StateObject** | View tạo và giữ ObservableObject theo identity của owner | Owner bị loại/đổi identity thì model có thể kết thúc. |
| **@ObservedObject** | View quan sát object được sở hữu ở phạm vi khác | Không tự tạo lifetime bền vững cho object. |
| **@EnvironmentObject** | Truyền observable object qua environment của subtree | Cần phạm vi rõ; tránh một global model chứa mọi dữ liệu. |
| **Observation/@Observable** | Theo dõi thuộc tính observable trên các phiên bản hỗ trợ | Phải chọn cơ chế sở hữu/lifetime tương thích toolchain. |

~~~swift
import SwiftUI

@MainActor
final class DraftEditorModel: ObservableObject {
    @Published var note = ""
}

struct DraftEditorRoot: View {
    @StateObject private var model = DraftEditorModel()

    var body: some View {
        DraftEditorContent(model: model)
    }
}

struct DraftEditorContent: View {
    @ObservedObject var model: DraftEditorModel

    var body: some View {
        TextField("Ghi chú", text: $model.note)
    }
}
~~~

Ở đây root sở hữu model, content chỉ quan sát. **@StateObject** thường giữ object qua việc body của root được tính lại trong cùng identity. Nếu root biến mất hoặc đổi identity, ownership thay đổi. Nếu root vẫn cùng identity nhưng được truyền sang **bản nháp B**, model của A cũng có thể vẫn còn; phải thiết kế logic chọn/nạp bản ghi hoặc reset có chủ đích sau khi bảo vệ dữ liệu A.

## 9. Jetpack Compose: call-site identity

Compose gọi các hàm **@Composable** để mô tả UI. Runtime gắn identity với **vị trí gọi trong composition** và trong một số cấu trúc lặp còn phụ thuộc **thứ tự thực thi** nếu không cung cấp key.

~~~kotlin
@Composable
fun DraftsScreen(drafts: List<Draft>) {
    Column {
        for (draft in drafts) {
            DraftRow(draft)
        }
    }
}
~~~

Nếu danh sách A/B/C được sắp xếp thành C/A/B, giá trị **draft** truyền vào có thể vẫn hiển thị tiêu đề đúng, nhưng state được **remember** ở một vị trí lặp trước đó có thể đi cùng **slot** thay vì đúng bản ghi nghiệp vụ. Khi row có checkbox, focus hoặc effect tải ảnh, lỗi trở nên dễ thấy.

### 9.1. Dùng key trong vòng lặp

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key

@Composable
fun DraftsScreen(drafts: List<Draft>) {
    Column {
        for (draft in drafts) {
            key(draft.id) {
                DraftRow(draft)
            }
        }
    }
}
~~~

**key(draft.id)** giúp Compose đối chiếu các group theo bản ghi thay vì chỉ theo thứ tự. Key nên **ổn định và duy nhất trong phạm vi các sibling cần phân biệt**; không nhất thiết là duy nhất toàn ứng dụng nếu các scope khác nhau.

### 9.2. LazyColumn: dùng items với key

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable

@Composable
fun DraftList(drafts: List<Draft>) {
    LazyColumn {
        items(
            items = drafts,
            key = { draft -> draft.id }
        ) { draft ->
            DraftRow(draft)
        }
    }
}
~~~

**Draft** và **DraftRow** là kiểu/hàm do dự án tự định nghĩa. Không dùng index, thời điểm render hoặc UUID ngẫu nhiên làm key khi dữ liệu có thể chèn/xóa/reorder. Với lazy list, key còn phải phù hợp với yêu cầu khôi phục state của thư viện; trên Android các key được dùng cho saveable item state cần có loại dữ liệu được cơ chế saved state hỗ trợ.

**Lưu ý:** item nằm ngoài viewport có thể rời composition, nên không hứa mọi row-local state sống mãi chỉ vì key ổn định. Nếu yêu cầu nhớ lựa chọn của item đã bị lọc/ẩn lâu, đặt state ở owner đủ sống.

## 10. Compose: remember và rememberSaveable

### 10.1. remember giữ state qua recomposition trong cùng identity

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@Composable
fun ExpandableDraftRow(draft: Draft) {
    var expanded by remember { mutableStateOf(false) }

    TextButton(onClick = { expanded = !expanded }) {
        Text(draft.title)
    }
    if (expanded) {
        Text("Thông tin chi tiết")
    }
}
~~~

**remember** lưu một giá trị trong composition ở vị trí/key phù hợp. Khi Composable recompose, state có thể được giữ; khi nhóm rời composition, giá trị có thể mất. Đừng dùng nó làm cơ sở dữ liệu hoặc nơi xác nhận việc ghi báo cáo.

### 10.2. rememberSaveable bổ sung cơ chế lưu/khôi phục UI state

~~~kotlin
import androidx.compose.runtime.saveable.rememberSaveable

@Composable
fun ExpandableDraftRow(draft: Draft) {
    var expanded by rememberSaveable { mutableStateOf(false) }

    TextButton(onClick = { expanded = !expanded }) {
        Text(draft.title)
    }
    if (expanded) {
        Text("Thông tin chi tiết")
    }
}
~~~

**rememberSaveable** có thể lưu và phục hồi state thuộc loại được cơ chế saved instance state hỗ trợ, thường qua Activity/owner tương ứng. Với kiểu phức tạp có thể cần **Saver**. Không nhầm nó với repository, Room hoặc một đảm bảo phục hồi sau mọi dạng đóng ứng dụng.

| Tình huống | remember | rememberSaveable | Repository/database |
|---|---|---|---|
| Recomposition với identity giữ nguyên | Có thể giữ | Có thể giữ | Là nguồn dữ liệu riêng. |
| Item rời composition | Có thể mất | Tùy cơ chế saveable state và owner; không hứa giữ mãi | Có thể khôi phục theo hợp đồng lưu. |
| Activity được tái tạo do cấu hình | Thường mất cùng composition cũ | Có thể phục hồi state nhỏ có hỗ trợ | Dữ liệu đã lưu còn. |
| System process death với saved state hợp lệ | Không | Có thể khôi phục một phần state được lưu | Nguồn tin cậy cho dữ liệu nghiệp vụ. |
| Force stop, gỡ app, xóa dữ liệu | Không có bảo đảm | Không có bảo đảm | Tùy loại thao tác/chính sách dữ liệu. |
| Ảnh, biên bản đã lưu, hàng đợi sync | Không phù hợp | Không phù hợp | **Cần mô hình bền vững.** |

Saved state có giới hạn dung lượng và điều kiện khôi phục. **Không lưu ảnh lớn, token, bản nháp quan trọng hoặc toàn bộ hàng đợi gửi** trong rememberSaveable.

## 11. State hoisting: tách state khỏi row khi cần

Giả sử muốn chỉ mở **một hàng ở một thời điểm**, và vẫn giữ lựa chọn khi row tạm rời khỏi vùng hiển thị. Có thể đưa ID của hàng mở rộng lên owner của màn hình:

~~~kotlin
@Composable
fun DraftsWithSelection(drafts: List<Draft>) {
    var expandedID by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    LazyColumn {
        items(drafts, key = { it.id }) { draft ->
            SelectableDraftRow(
                draft = draft,
                expanded = expandedID == draft.id,
                onToggle = {
                    expandedID =
                        if (expandedID == draft.id) null else draft.id
                }
            )
        }
    }
}
~~~

Đoạn mã là **phác thảo**: SelectableDraftRow cần có chữ ký tham số tương ứng, và những import Compose từ ví dụ trước vẫn cần thiết. Owner chỉ giữ một **ID UI**; nội dung biên bản đã xác nhận lưu vẫn cần repository.

### 11.1. Hoist tới mức nào?

- State chỉ dùng trong một row và được phép reset: giữ ở row.
- State cần chia sẻ giữa list, header, toolbar, filter: đưa lên owner màn hình/ViewModel.
- State cần đi cùng route/destination: gắn vào navigation owner thích hợp.
- State nghiệp vụ phải sống qua process death: lưu trong repository/database.
- State backend có xác nhận: không quyết định từ một biến boolean UI cục bộ.

**State hoisting không có nghĩa biến mọi click, animation và text thành một singleton toàn ứng dụng.** Càng kéo dài lifetime càng cần quản lý đồng bộ, quyền và giải phóng tài nguyên.

## 12. Lỗi kinh điển: dùng vị trí làm identity

Giả sử người dùng mở rộng bản nháp B:

| Vị trí ban đầu | ID | UI state |
|---|---|---|
| 0 | A | Thu gọn |
| 1 | B | **Mở rộng** |
| 2 | C | Thu gọn |

Sau khi chèn bản nháp X lên đầu, danh sách trở thành:

| Vị trí mới | ID | Trạng thái đúng |
|---|---|---|
| 0 | X | Thu gọn |
| 1 | A | Thu gọn |
| 2 | B | **Mở rộng** |
| 3 | C | Thu gọn |

Nếu identity dựa vào vị trí 1, A có thể nhận nhầm state “Mở rộng” của B. Không phải lỗi tất cả dữ liệu render đều sai: tiêu đề A/B/C vẫn có thể hiện đúng, nhưng **state đang gắn với vị trí cũ**.

### 12.1. SwiftUI: ForEach theo index

~~~swift
// Không khuyến nghị cho danh sách có thể thay đổi thứ tự và giữ row state.
ForEach(drafts.indices, id: \.self) { index in
    DraftRow(draft: drafts[index])
}
~~~

Chỉ số có thể đổi khi chèn/xóa/sắp xếp, nên nó không phải định danh bền vững của biên bản. Chọn:

~~~swift
ForEach(drafts) { draft in
    DraftRow(draft: draft)
}
~~~

### 12.2. Compose: LazyColumn theo index

~~~kotlin
// Không khuyến nghị nếu item có state và danh sách thay đổi.
LazyColumn {
    items(drafts.size, key = { index -> index }) { index ->
        DraftRow(drafts[index])
    }
}
~~~

Sửa thành **items(drafts, key = { it.id })**. Nếu danh sách thật sự cố định và item không mang state, dùng vị trí trong phạm vi hẹp đôi khi chấp nhận được; không dùng ngoại lệ đó làm lựa chọn mặc định cho form, item có focus hoặc danh sách lấy từ mạng.

## 13. ID ổn định từ lúc tạo nháp đến khi server xác nhận

Ứng dụng ngoại tuyến thường có hai loại ID:

1. **LocalDraftID** được sinh khi người dùng tạo nháp, tồn tại trong cơ sở dữ liệu trên thiết bị.
2. **ServerReportID** được backend cấp sau khi đồng bộ; có thể chưa tồn tại trong một khoảng thời gian dài.

Đừng đổi UI identity từ LocalDraftID sang ServerReportID khi bản ghi được đồng bộ nếu nghiệp vụ vẫn xem đây là **cùng một bản nháp**. Việc đổi khóa như vậy có thể tái tạo row, reset focus, animation và task, dù chỉ có một thuộc tính đồng bộ thay đổi.

| Giá trị | Ví dụ | Cách dùng |
|---|---|---|
| Stable local key | draft-61a | Khóa UI/database bền vững qua thêm/xóa/sort/sync. |
| Server ID | report-9001 | Liên kết tới bản ghi ở backend khi đã được cấp. |
| List index | 4 | Vị trí hiển thị, thường không ổn định. |
| Title | “Máy bơm tầng 2” | Nội dung người dùng có thể sửa hoặc trùng. |
| Expanded state | true/false | Trạng thái UI, không phải identity. |

### 13.1. Mẫu dữ liệu miền

~~~kotlin
data class DraftRecord(
    val localID: String,
    val serverID: String?,
    val title: String,
    val note: String,
    val syncStatus: SyncStatus
)
~~~

**SyncStatus** là kiểu do dự án định nghĩa. Mục đích là giữ localID nhất quán, còn serverID được bổ sung khi có xác nhận. Một request gửi phải có cách chống tạo bản ghi trùng (ví dụ idempotency key hợp lệ với hợp đồng backend), không chỉ dựa vào một boolean “đã gửi”.

**Quyền truy cập là vấn đề khác identity.** Route chứa ID của báo cáo không chứng minh người dùng được quyền đọc. Khi dùng deep link hoặc thông báo, vẫn phải kiểm tra phiên và quyền thực tế trước khi nạp nội dung nhạy cảm.

## 14. Identity khi đổi bố cục, theme, ngôn ngữ

Giao diện di động phải thích ứng màn hình nhỏ/lớn, dark mode, Dynamic Type hoặc font scaling. Có thay đổi chỉ liên quan **cách vẽ**, có thay đổi thật sự khiến một nhánh bị gỡ khỏi cây UI.

### 14.1. SwiftUI: giữ một editor khi chỉ thay padding

~~~swift
struct NoteCard: View {
    let compact: Bool
    @State private var note = ""

    var body: some View {
        TextField("Ghi chú", text: $note)
            .padding(compact ? 8 : 20)
    }
}
~~~

Thay compact không cần làm xuất hiện hai NoteCard riêng. Nếu chuyển từ layout một cột sang hai cột thực sự dùng hai editor khác nhau, đưa dữ liệu cần giữ vào **Binding/observable model** bên ngoài những nhánh thay đổi.

### 14.2. Compose: hai nhánh editor có thể mất state cục bộ

~~~kotlin
@Composable
fun AdaptiveEditor(isWide: Boolean) {
    if (isWide) {
        WideEditor()
    } else {
        CompactEditor()
    }
}
~~~

Khi isWide đổi, nhánh cũ có thể rời composition. Nếu text quan trọng được remember bên trong mỗi editor, có thể mất hoặc trở về state khởi tạo. Cách an toàn hơn:

~~~kotlin
@Composable
fun AdaptiveEditor(
    isWide: Boolean,
    note: String,
    onNoteChanged: (String) -> Unit
) {
    if (isWide) {
        WideEditor(note, onNoteChanged)
    } else {
        CompactEditor(note, onNoteChanged)
    }
}
~~~

**WideEditor** và **CompactEditor** chỉ là các thành phần phác thảo. Owner chung có trách nhiệm giữ note; nếu note đã được báo **Đã lưu**, owner còn phải làm việc với repository bền vững, không chỉ lưu trong RAM.

### 14.3. Animation/transition

Có lúc việc thay identity là **có chủ đích** để tạo transition hoặc khởi động một màn hình mới. Điều đó hợp lý khi sản phẩm xác định rõ ranh giới state. Tuy nhiên, thay key ngẫu nhiên chỉ để tạo animation có thể làm editor bị reset. Tách **view cần giữ state** khỏi **phần animation cần chuyển cảnh**, dùng API animation của framework phù hợp.

## 15. Side effect theo identity: tải dữ liệu đúng bản ghi

Code render của SwiftUI/Compose có thể được đánh giá nhiều lần. Nếu gọi mạng, lưu hoặc gửi báo cáo trực tiếp mỗi lần render, ứng dụng có thể thực hiện lại các thao tác ngoài ý muốn.

### 15.1. Compose: LaunchedEffect với key

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect

@Composable
fun DraftDetails(
    draftID: String,
    onLoad: suspend (String) -> Unit
) {
    LaunchedEffect(draftID) {
        onLoad(draftID)
    }
}
~~~

**LaunchedEffect(draftID)** chạy effect theo lifetime của Composable; khi draftID đổi, effect cũ bị hủy và effect mới bắt đầu. Recomposition không liên quan đến ID không nên tự tạo request mới. **Không dùng effect này cho thao tác gửi giao dịch** chỉ vì màn hình xuất hiện: lệnh nghiệp vụ phải có cơ chế thực thi, retry và idempotency riêng.

Với listener/sensor, Compose có **DisposableEffect(key)** và **onDispose** để giải phóng khi key thay đổi hoặc phần tử rời composition; không giữ callback vô hạn chỉ vì nó được đăng ký từ giao diện.

### 15.2. SwiftUI: task(id:)

~~~swift
import SwiftUI

struct DraftDetails: View {
    let draftID: String
    let load: (String) async -> Void

    var body: some View {
        Text("Chi tiết bản nháp")
            .task(id: draftID) {
                await load(draftID)
            }
    }
}
~~~

SwiftUI có thể hủy task cũ và bắt đầu task mới khi ID đổi; code bất đồng bộ phải **hợp tác với cancellation**. Không suy ra mọi request đã hoàn toàn dừng chỉ từ việc UI yêu cầu cancel.

### 15.3. Phản hồi đến muộn: A không được ghi lên B

Trình tự nguy hiểm:

1. Người dùng mở A; request A bắt đầu.
2. Chuyển nhanh sang B; request B bắt đầu.
3. B trả về trước và được hiển thị.
4. Request A hoàn tất muộn vì phần xử lý mạng không dừng ngay.

Nếu ViewModel nhận mọi kết quả rồi ghi thẳng vào **currentDraft**, màn hình B có thể chứa dữ liệu A. Khi nhận response, cần so sánh **ID yêu cầu với ID hiện đang được chọn** hoặc generation token thích hợp, đồng thời bỏ kết quả không còn hợp lệ. Identity đúng là tiền đề; **kiểm soát concurrency vẫn phải được thiết kế riêng**.

## 16. Navigation, ViewModel và owner của state

Một View hoặc Composable có thể biến mất trong khi repository còn sống; một destination có thể nằm trong navigation back stack nhưng không còn đang hiển thị. Cách giữ state phụ thuộc vào **owner**, không chỉ một ID truyền vào màn hình.

| Nơi quản lý | Có thể giữ trong trường hợp nào? | Không thể mặc định |
|---|---|---|
| SwiftUI @State / Compose remember | Trong cùng view/composition identity | Lưu qua xóa view hoặc process death. |
| SwiftUI @StateObject | Theo lifetime của view identity sở hữu model | Tiếp tục sống khi owner bị gỡ khỏi cây. |
| Android ViewModel của destination | Trong phạm vi ViewModelStoreOwner/navigation owner | Tồn tại sau khi destination bị pop hoặc tiến trình chết. |
| SavedStateHandle / rememberSaveable | Một phần state UI có thể restore theo điều kiện hỗ trợ | Bảo đảm lưu mọi dữ liệu lớn/nghiệp vụ. |
| Repository/database | Dữ liệu đã được ghi bền vững theo hợp đồng | Tự kiểm tra quyền server hoặc tự bảo đảm đồng bộ. |

### 16.1. Đi từ thông báo đến chi tiết

Khi người dùng nhấn notification để mở báo cáo B:

- Xác minh ID, session và quyền truy cập.
- Chọn scene/destination hợp lệ (đặc biệt khi iPad có nhiều cửa sổ).
- Bảo vệ bản nháp A đang chỉnh sửa trước khi chuyển màn hình.
- Tránh push B hai lần nếu người dùng nhấn cùng notification liên tục.
- Khôi phục nội dung B từ repository; không tin một @State/remember thuộc màn hình cũ.

**Stable key không tự giải quyết duplicate navigation.** Route state cần policy riêng về đích đang mở, nguồn khởi phát và việc xử lý thông báo.

## 17. Identity khác stability và performance

**Recomposition** của Compose là việc tính lại những phần Composable liên quan khi state đổi; SwiftUI cũng có thể tính lại body của View. Identity giúp đối chiếu state, nhưng không bảo đảm tuyệt đối rằng framework sẽ bỏ qua mọi lần render.

| Khái niệm | Vai trò |
|---|---|
| **Stable item key** | Nối đúng UI node với bản ghi khi chèn/xóa/sắp xếp. |
| **Stable/immutable parameters trong Compose** | Có thể hỗ trợ runtime/compiler tối ưu việc skipping theo các điều kiện cụ thể. |
| **remember/memoization** | Giữ kết quả tính toán theo identity và key đầu vào phù hợp. |
| **Derived state** | Biểu diễn giá trị tính từ state khác, đôi khi giảm công việc không cần thiết. |
| **SwiftUI identity** | Quyết định continuity của một nhánh UI và state gắn với nó. |

Không chỉ gắn một annotation về stability để che việc state không phát cập nhật; khai báo sai hợp đồng bất biến có thể gây UI lỗi. Đừng giải quyết bài toán ID bằng một “tối ưu recomposition” không liên quan.

### 17.1. Công việc nặng không thuộc body

Tránh giải mã ảnh lớn, lọc hàng nghìn bản ghi hoặc gọi mạng trực tiếp trong body/Composable. Đặt tính toán và dữ liệu ở ViewModel/repository hoặc dùng cache phù hợp, render danh sách lazy, và đo hiệu năng trên thiết bị thật. **Ưu tiên đúng identity và dữ liệu trước khi tối ưu số lần render.**

## 18. Focus, scroll và khả năng tiếp cận

State người dùng quan sát không chỉ là text và boolean. Nó còn có thể là:

- Con trỏ đang ở trường nhập của B.
- VoiceOver/TalkBack focus vào nút “Lưu” của B.
- Danh sách đang cuộn tới bản ghi thứ 40.
- Mục C đang được chọn để thao tác hàng loạt.
- Sheet chọn ảnh đang mở và có kết quả chưa xác nhận.

Nếu identity bị reset vô cớ, focus có thể nhảy, bàn phím đóng, scroll về đầu hoặc selection trỏ nhầm sang mục có cùng index cũ. Hãy kiểm tra:

1. ID của item trước và sau khi chèn/sort/filter.
2. Nếu item được chọn bị xóa, focus phải chuyển đến đích an toàn, dễ hiểu.
3. Khi font scaling hoặc Dynamic Type thay đổi, dữ liệu form không biến mất vì bố cục đổi.
4. Với VoiceOver/TalkBack, nhãn, thứ tự đọc và lối thao tác quan trọng vẫn chính xác.
5. Không dùng một gesture bí mật làm đường duy nhất để khôi phục lựa chọn.

**Không giữ focus bằng cách chặn cập nhật dữ liệu thật.** Thiết kế nên vừa đồng bộ state mới vừa bảo vệ ngữ cảnh thao tác hợp lệ.

## 19. Kiểm thử hành vi bằng biến đổi danh sách

### 19.1. Ma trận test

| Mã | Bước | Kết quả mong đợi |
|---|---|---|
| **I01 — Reorder** | Mở B trong A/B/C, đổi thành C/A/B | B vẫn mở theo policy; A/C không nhận state của B. |
| **I02 — Insert** | Chèn X vào đầu khi B được chọn | Selection vẫn trỏ tới ID B. |
| **I03 — Delete** | Xóa A khi B mở | Trạng thái B không chuyển sang C. |
| **I04 — Duplicate title** | Hai bản nháp cùng tiêu đề | Không va chạm key; mở đúng ID. |
| **I05 — Sync ID** | B nhận server ID sau đồng bộ | UI không reset vô cớ nếu local ID còn ổn định. |
| **I06 — Filter** | Lọc ẩn B rồi bỏ lọc | Nếu cần nhớ selection, owner phù hợp giữ state; không trông chờ row đã bị gỡ. |
| **I07 — Theme** | Đang nhập A, đổi dark mode | State có nghĩa còn; appearance đổi đúng. |
| **I08 — Adaptive layout** | Chuyển một cột sang hai cột | Text editor và ID đang chọn được giữ theo chính sách. |
| **I09 — Android recreation** | Xoay máy khi đang chọn B | State saveable có thể restore; dữ liệu đã lưu luôn từ repository. |
| **I10 — Process death** | Lưu A, app vào nền, OS kết thúc process | Khôi phục A từ lưu trữ bền vững, không dựa vào View cũ. |
| **I11 — Rapid requests** | A tải chậm, mở B, response A đến sau | B không bị ghi đè bởi dữ liệu A. |
| **I12 — Focus** | VoiceOver/TalkBack focus B, reorder | Focus không tự nhảy sang bản ghi sai ID. |
| **I13 — Permissions** | Thu hồi quyền ảnh khi app nền | Nháp còn, UI có fallback, không gọi API bị từ chối. |
| **I14 — Offline** | Worker cập nhật trạng thái B khi UI không hiển thị | B giữ identity; hiển thị trạng thái sync đúng khi quay lại. |

### 19.2. Kịch bản Gherkin

~~~gherkin
Feature: Identity ổn định khi giao diện khai báo cập nhật

  Scenario: Sắp xếp danh sách không chuyển state sang bản nháp khác
    Given danh sách bản nháp A, B, C
    And người dùng đã mở rộng B
    When danh sách được sắp xếp thành C, A, B
    Then B vẫn là hàng đang mở rộng
    And A và C không nhận nhầm state của B

  Scenario: Chèn bản ghi không đổi lựa chọn
    Given người dùng đang chọn bản nháp B
    When bản nháp X được thêm vào đầu danh sách
    Then lựa chọn vẫn trỏ tới ID ổn định của B
    And giao diện không dựa vào index cũ để chọn bản ghi

  Scenario: Thay bố cục khi nhập liệu
    Given người dùng đang nhập biên bản A
    When layout đổi từ một cột sang hai cột
    Then dữ liệu đã được xác nhận lưu của A vẫn tồn tại
    And dữ liệu chưa lưu được xử lý đúng theo chính sách editor

  Scenario: Process death không xóa bản nháp đã lưu
    Given repository đã xác nhận lưu bản nháp A
    When hệ điều hành kết thúc tiến trình khi app ở nền
    And người dùng khởi chạy lại ứng dụng
    Then A được nạp từ nơi lưu bền vững
    And không phụ thuộc vào identity của UI tiến trình cũ

  Scenario: Không lấy response của A để render B
    Given yêu cầu tải bản nháp A đang chờ phản hồi
    When người dùng chuyển sang bản nháp B
    And phản hồi từ A đến muộn
    Then nội dung B không bị ghi đè bằng A
    And ứng dụng chỉ nhận kết quả của ID còn hợp lệ
~~~

### 19.3. Bằng chứng kiểm thử

Không chỉ chụp hình danh sách. Cần ghi nhận bằng dữ liệu thử không nhạy cảm:

- ID model theo từng row trước/sau biến đổi.
- ID đang mở rộng, ID đang chọn và ID của editor.
- Số lần effect theo ID được khởi động và hủy.
- Số lần command lưu hoặc gửi được thực thi.
- Dữ liệu đã ghi trong repository so với UI sau process death.
- Focus/accessibility sau reorder và thay đổi bố cục.

Không log nội dung báo cáo cá nhân, ảnh hoặc token để “dễ kiểm tra” identity.

## 20. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng index làm key của danh sách reorder | State của B bị gắn sang A/C | Dùng ID bản ghi ổn định. |
| Tạo UUID mới mỗi lần render | Item bị nhận diện như mới liên tục | Sinh một lần và lưu cùng model. |
| Dùng title làm ID | Trùng hoặc sửa tên làm sai identity | Dùng khóa không phụ thuộc text hiển thị. |
| .id(UUID()) để ép SwiftUI refresh | Mất focus, state, effect chạy lại | Cập nhật nguồn state hoặc refresh có kiểm soát. |
| @State sao chép giá trị ban đầu rồi chờ model tự đồng bộ | Editor hiển thị dữ liệu cũ | Dùng Binding/observable model hoặc policy reset rõ. |
| @StateObject được giả định sống qua mọi view identity | Model mất khi owner bị thay | Chọn owner với lifetime thích hợp. |
| Compose for-loop không dùng key khi reorder | State theo vị trí thực thi | key(id) hoặc items(key). |
| Dùng remember lưu nháp đã cam kết | Mất qua process death | Ghi repository/database. |
| Coi rememberSaveable là database | Không khôi phục mọi trường hợp, giới hạn dung lượng | Dùng cho UI state nhỏ. |
| Hai nhánh layout giữ hai editor state riêng | Chuyển layout làm mất text | Hoist state ra owner chung. |
| Đặt lệnh upload vào LaunchedEffect/task của màn hình | Gửi lặp khi view được tạo lại | Tách command và idempotency. |
| Không key hiệu ứng theo bản ghi | Request cũ hiển thị trên bản mới | Key theo ID và kiểm tra response đến muộn. |
| Tin stable key nghĩa là không recompose | Tối ưu sai chỗ | Phân biệt identity với stability/performance. |
| Bỏ qua lazy item rời composition | Mất state khi cuộn/lọc | Hoist state cần sống dài hơn. |
| Chia sẻ một route cho mọi scene | Điều hướng nhầm cửa sổ iPad | Chọn owner theo scene/destination. |
| Chỉ test thay tiêu đề | Không phát hiện state theo sai index | Test insert/delete/reorder kèm state/focus. |

## 21. Bài thực hành: bảo toàn state trong FieldNotes

### 21.1. Dữ kiện

Một nhóm làm ứng dụng kiểm tra thiết bị bằng **SwiftUI trên iOS** và **Jetpack Compose trên Android**. Màn hình Bản nháp hỗ trợ thêm, xóa, sắp xếp, lọc và đồng bộ ngoại tuyến. Ban đầu có:

| Local ID | Tiêu đề | Trạng thái đồng bộ |
|---|---|---|
| **draft-A** | Kiểm tra máy bơm | Chờ đồng bộ |
| **draft-B** | Kiểm tra tủ điện | Đã lưu trên thiết bị |
| **draft-C** | Kiểm tra van | Đã đồng bộ |

Người dùng mở rộng B. Một bản nháp mới **draft-X** được chèn vào danh sách, sau đó thứ tự là **X, C, A, B**. Người dùng mở editor B, nhập ghi chú, đổi light/dark, chuyển app, rồi mở lại sau khi iOS/Android kết thúc tiến trình ở nền.

**Cam kết:** khi app thông báo “Đã lưu trên thiết bị”, nội dung phải tồn tại trong nguồn lưu bền vững. Khi server chưa xác nhận, không thông báo “Đã đồng bộ”. Đây là tình huống học tập giả định, không phải dữ liệu của sản phẩm đã phát hành.

### 21.2. Nhiệm vụ

1. Vẽ sơ đồ phân biệt **model ID, UI identity, UI state và repository data** cho bản nháp B.
2. Viết SwiftUI **ForEach** dùng **Identifiable** và trạng thái mở rộng; chỉ ra cách B được giữ khi reorder.
3. Viết Compose **LazyColumn items(key)** cùng trạng thái mở rộng phù hợp; giải thích vì sao index gây lỗi.
4. Thiết kế layout compact/wide mà không làm mất ghi chú của editor.
5. So sánh **@State, @StateObject, remember, rememberSaveable, ViewModel, repository** cho nội dung đang nhập.
6. Giải thích ID nào nên ổn định sau khi server cấp ServerReportID.
7. Thiết kế kiểm soát tác vụ tải A/B khi response A đến muộn; sử dụng task(id:) hoặc LaunchedEffect(key) và kiểm tra ID.
8. Viết tối thiểu sáu bài test có **insert, reorder, delete, thay theme, offline và process death**.
9. Đề xuất cách quan sát focus VoiceOver/TalkBack sau khi danh sách đổi.
10. Nêu hai rủi ro nếu dùng framework đa nền tảng nhưng key của component không ổn định.

### 21.3. Tự đối chiếu

- Sau khi reorder, B vẫn mang **draft-B** và không nhận state của vị trí cũ.
- Title và server ID là thuộc tính, không phải khóa identity thay đổi thường xuyên.
- State UI có lifetime phù hợp; bản nháp đã lưu ở repository/database.
- Row đã bị loại khỏi cây không được mặc định tiếp tục giữ local state.
- Side effect gắn đúng ID; upload không chạy lại chỉ vì render.
- Có kiểm thử **process death**, không chỉ thử một lần recomposition.
- Trạng thái sync và quyền truy cập dựa vào nguồn dữ liệu thật, không dựa vào animation hoặc key.

## 22. So sánh với Flutter và React Native

| Framework | Cơ chế identity gần tương đương | Điều cần kiểm thử |
|---|---|---|
| **SwiftUI** | Structural identity, ForEach/Identifiable và .id | State/focus khi đổi nhánh và reorder. |
| **Jetpack Compose** | Call-site identity, key và items(key) | remember/saveable state, side effects và lazy list. |
| **Flutter** | Widget/Element/State và Key, ví dụ ValueKey | Stateful element khi danh sách di chuyển hoặc đổi key. |
| **React Native** | React reconciliation và key của component | Local component state khi thêm, xóa hoặc reorder item. |

Không suy ra các framework có cùng guarantee về lifetime, persistence hoặc quy tắc navigation chỉ vì đều có khái niệm key. Dù dùng UI chung, vẫn phải thử:

- Focus, keyboard, VoiceOver/TalkBack và scroll trên từng hệ điều hành.
- Khôi phục nội dung khi app vào nền hoặc bị hệ thống kết thúc tiến trình.
- Deep link/notification route với quyền và ID hợp lệ.
- Permission, lưu ảnh, đồng bộ và tác vụ nền bằng cơ chế native hoặc plugin phù hợp.

Framework đa nền tảng có thể giảm công sức viết UI, nhưng **không thay thế quyết định về state ownership và dữ liệu bền vững**.

## 23. Câu hỏi tự kiểm tra

1. **Identity và data equality khác nhau thế nào?** Identity xác định node được nối tiếp; hai dữ liệu có giá trị giống nhau không tự là cùng node.
2. **Vì sao @State không tự reset mỗi khi body SwiftUI được tính lại?** Storage theo identity/lifetime, không theo từng bản sao struct.
3. **Tại sao .id(UUID()) nguy hiểm?** Nó có thể tạo ID mới và reset subtree, focus hoặc task.
4. **Tại sao ForEach nên dùng ID ổn định?** Để state/animation gắn đúng model khi thêm/xóa/sắp xếp.
5. **Khi nào Compose cần key?** Khi nhiều lần gọi cùng call site có thể thay đổi thứ tự và mang state/effect riêng.
6. **remember khác rememberSaveable thế nào?** Một bên giữ theo composition; bên kia bổ sung saved UI state được hỗ trợ, không thay persistence.
7. **Stable key có bảo đảm không recompose không?** Không; key và cơ chế skipping/performance khác nhau.
8. **Có nên thay local ID bằng server ID khi sync?** Cân nhắc giữ local stable identity để tránh UI reset vô cớ.
9. **Làm sao tránh kết quả A đến muộn ghi lên màn B?** Hủy task khi được, kiểm tra ID/generation trước cập nhật.
10. **Làm sao giữ bản nháp qua process death?** Repository/database với xác nhận lưu bền vững, không chỉ @State/remember.

## 24. Tài liệu tham khảo và kết luận

Tài liệu nền tảng cần đối chiếu khi triển khai:

- [Apple — State](https://developer.apple.com/documentation/swiftui/state): state trong SwiftUI.
- [Apple — ForEach](https://developer.apple.com/documentation/swiftui/foreach): xây collection theo identity.
- [Apple — StateObject](https://developer.apple.com/documentation/swiftui/stateobject): sở hữu observable object.
- [Apple — View](https://developer.apple.com/documentation/swiftui/view): cấu trúc view và modifier.
- [Android Developers — Lifecycle of composables](https://developer.android.com/develop/ui/compose/lifecycle): identity, key và recomposition.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): remember, rememberSaveable và hoisting.
- [Android Developers — Side effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): LaunchedEffect, DisposableEffect.
- [Android Developers — Lists and grids](https://developer.android.com/develop/ui/compose/lists): key của lazy items.

**Tổng kết:** Identity nối phiên bản giao diện trước và sau mỗi lần cập nhật. SwiftUI dựa vào cấu trúc hoặc định danh tường minh; Jetpack Compose dùng vị trí gọi và key. Với ID ổn định, state có cơ hội gắn đúng bản ghi qua chèn/xóa/sắp xếp; với ID bất ổn, editor có thể mất nội dung, focus nhảy, hiệu ứng chạy lại hoặc ghi chú của A xuất hiện trên B. **Body update/recomposition khác với thay identity và khác process death.** Vì thế, đặt state tạm ở owner thích hợp, đưa dữ liệu nghiệp vụ vào lưu trữ bền vững, gắn async effect theo ID và kiểm tra concurrency/permission trước khi hiển thị dữ liệu. Đây là nền tảng để thiết kế, kiểm thử và bảo trì giao diện khai báo đáng tin cậy trên Android, iOS và các giải pháp đa nền tảng.
