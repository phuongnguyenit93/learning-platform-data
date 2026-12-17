# So sánh MVC, MVP, MVVM và kiến trúc luồng dữ liệu một chiều

## 1. Mục tiêu và bối cảnh

Trong phát triển ứng dụng di động, kiến trúc quyết định **thành phần nào chịu trách nhiệm nhận thao tác, xử lý nghiệp vụ, truy cập dữ liệu và cập nhật giao diện**. Cùng một ứng dụng Android hoặc iOS có thể được xây dựng theo MVC, MVP, MVVM hoặc luồng dữ liệu một chiều (Unidirectional Data Flow, viết tắt là UDF). Việc chọn mô hình ảnh hưởng trực tiếp đến khả năng kiểm thử, bảo trì, xử lý vòng đời ứng dụng và kiểm soát trạng thái khi có nhiều tác vụ bất đồng bộ.

Ví dụ xuyên suốt bài: ứng dụng **Ghi chú ngoại tuyến** cho phép người dùng nhập nội dung, lưu vào cơ sở dữ liệu trên thiết bị và đồng bộ lên máy chủ khi có mạng. Ứng dụng còn có thể cần xin quyền cho một số tính năng, xử lý thay đổi vòng đời và phục hồi dữ liệu sau khi tiến trình bị hệ điều hành kết thúc. Bài học so sánh cách tổ chức cùng những hành vi này bằng bốn mô hình.

Sau bài học, bạn cần có khả năng:

- Xác định trách nhiệm của Model, View, Controller, Presenter, ViewModel và bộ xử lý action/state.
- Mô tả chiều đi của dữ liệu, sự kiện và cập nhật giao diện trong từng mô hình.
- Phân biệt **MVVM** với **UDF**: hai cách tổ chức có thể kết hợp, không nhất thiết loại trừ nhau.
- Chọn kiến trúc phù hợp với độ phức tạp của ứng dụng Android/iOS, mức độ bất đồng bộ, dữ liệu ngoại tuyến và nhu cầu kiểm thử.
- Nhận diện rủi ro vòng đời, đồng bộ trạng thái, xử lý quyền truy cập và tác vụ nền khi hiện thực kiến trúc.

## 2. Các khái niệm nền tảng cần thống nhất

| Khái niệm | Ý nghĩa trong ứng dụng di động | Ví dụ trong ứng dụng ghi chú |
|---|---|---|
| **Model / miền nghiệp vụ** | Dữ liệu và quy tắc nghiệp vụ; có thể bao gồm entity, use case và repository. | Ghi chú, quy tắc lưu hợp lệ, truy vấn ghi chú. |
| **View** | Hiển thị dữ liệu, nhận tương tác người dùng. | Màn hình soạn ghi chú, nút Lưu, chỉ báo trạng thái. |
| **UI state** | Ảnh chụp trạng thái đủ để dựng giao diện ở một thời điểm. | Văn bản đang nhập, đang lưu, đã lưu trên máy, thông báo lỗi. |
| **Sự kiện (event/action/intent)** | Một điều vừa xảy ra hoặc một yêu cầu cần xử lý. | Người dùng bấm Lưu; cơ sở dữ liệu trả kết quả. |
| **Side effect / tác động phụ** | Thao tác với môi trường bên ngoài phép biến đổi trạng thái thuần túy. | Ghi database, gọi API, yêu cầu quyền, điều hướng. |
| **Nguồn dữ liệu có thẩm quyền (source of truth)** | Nơi xác định giá trị hiện tại của một loại dữ liệu để tránh nhiều bản sao mâu thuẫn. | Cơ sở dữ liệu cục bộ cho ghi chú đã lưu; state holder cho dữ liệu nhập chưa lưu. |

**Model không nhất thiết là một class duy nhất**, và **View không có nghĩa là chỉ chứa XML/layout**. Một kiến trúc thực tế còn có tầng dữ liệu, tầng nghiệp vụ tùy nhu cầu, cơ chế dependency injection và dịch vụ nền. MVC/MVP/MVVM tập trung vào cách **phân chia trách nhiệm**, còn UDF nhấn mạnh **hướng truyền sự kiện và trạng thái**.

## 3. MVC — Model, View, Controller

### 3.1. Thành phần và luồng xử lý

- **Model:** lưu dữ liệu, thực thi quy tắc nghiệp vụ hoặc điều phối truy cập repository.
- **View:** biểu diễn kết quả và phát sinh tương tác.
- **Controller:** tiếp nhận tương tác, yêu cầu Model xử lý và phối hợp cập nhật View.

~~~mermaid
flowchart LR
    U[Người dùng] --> V[View]
    V -->|Thao tác| C[Controller]
    C -->|Yêu cầu nghiệp vụ| M[Model / Repository]
    M -->|Kết quả| C
    C -->|Điều phối hiển thị| V
~~~

Sơ đồ là một **biến thể MVC để minh họa**; trong thực tế, MVC có nhiều cách cài đặt và View đôi khi quan sát thay đổi Model trực tiếp. Không nên suy ra MVC luôn bắt buộc dữ liệu đi đúng một con đường như sơ đồ.

Ở ứng dụng ghi chú, khi bấm Lưu, Controller có thể đọc nội dung từ View, gọi repository lưu xuống thiết bị, rồi yêu cầu View hiện trạng thái “Đã lưu ngoại tuyến”.

### 3.2. Ưu điểm và hạn chế

MVC có ưu điểm là dễ hình dung, ít thành phần và thích hợp cho giao diện nhỏ hoặc các luồng tương tác đơn giản. Tuy nhiên, nếu Controller vừa quản lý widget, vừa gọi mạng, viết SQL, giữ trạng thái, điều hướng và xử lý lỗi thì nó trở thành **Controller quá tải**. Khi đó, nhiều logic phụ thuộc trực tiếp đối tượng giao diện, gây khó khăn cho unit test và tái sử dụng.

Trên iOS sử dụng UIKit, **UIViewController** thường điều phối màn hình nhưng không phải bản thân mọi UIViewController đều tạo ra kiến trúc MVC tốt. Tương tự, trên Android, Activity hoặc Fragment có thể giữ vai trò điều phối, song nếu dồn toàn bộ nghiệp vụ vào chúng thì dễ phát sinh vấn đề khi màn hình xoay, Activity được tái tạo hoặc ứng dụng bị đưa vào nền.

**MVC phù hợp khi:** phạm vi màn hình nhỏ, logic ít trạng thái, cách tổ chức của nhóm đơn giản và trách nhiệm Controller vẫn được kiểm soát. Không nên loại MVC chỉ vì nó đã xuất hiện lâu; điều quan trọng là cách phân chia trách nhiệm trong mã thực tế.

## 4. MVP — Model, View, Presenter

### 4.1. Thành phần và luồng xử lý

- **Model:** dữ liệu và thao tác nghiệp vụ, thường thông qua repository/use case.
- **View:** giao diện “mỏng”, thường được Presenter giao tiếp thông qua một **interface** có các phương thức như hiển thị danh sách, trạng thái chờ và lỗi.
- **Presenter:** tiếp nhận sự kiện từ View, xử lý logic trình bày, gọi Model và **chủ động yêu cầu View cập nhật**.

~~~mermaid
flowchart LR
    V[View triển khai interface] -->|onSaveClick| P[Presenter]
    P -->|saveNote| M[Model / Repository]
    M -->|Kết quả| P
    P -->|showSaving / showSaved / showError| V
~~~

Đối với màn hình ghi chú, interface View có thể khai báo ba thao tác: hiển thị tiến trình lưu, hiển thị thành công và hiển thị lỗi. Presenter không cần biết các nút hoặc nhãn được hiện thực bằng Android View, Compose, UIKit hay cách khác. Unit test có thể thay View bằng đối tượng giả để kiểm tra Presenter gọi đúng phương thức sau mỗi kết quả.

### 4.2. Ưu điểm và hạn chế

MVP tách tương đối rõ logic trình bày khỏi đối tượng giao diện, giúp kiểm thử Presenter mà không phải dựng đầy đủ màn hình. Cách cập nhật View trực tiếp cũng dễ hiểu trong những dự án xây dựng bằng widget và callback truyền thống.

Đổi lại, với màn hình nhiều trạng thái, interface View có thể phình to thành hàng chục phương thức. Các lệnh hiển thị rời rạc như “ẩn loading”, “hiện lỗi”, “bật nút” dễ tạo ra **trạng thái giao diện không nhất quán** khi callback về sai thứ tự. Nếu Presenter giữ tham chiếu tới Activity, Fragment hoặc UIViewController quá lâu, nó còn có nguy cơ giữ lại đối tượng đã bị hủy.

Trên Android, cần có cơ chế gắn/hủy gắn View đúng vòng đời, hoặc thiết kế Presenter không giữ tham chiếu mạnh tới màn hình. Trên iOS cũng cần cân nhắc vòng đời đối tượng và tránh retain cycle khi callback giữ tham chiếu lẫn nhau.

**MVP phù hợp khi:** dự án có giao diện theo kiểu imperative, yêu cầu dễ mock UI bằng interface và nhóm đã có quy ước quản lý vòng đời Presenter.

## 5. MVVM — Model, View, ViewModel

### 5.1. Thành phần và luồng xử lý

- **Model:** dữ liệu và logic nghiệp vụ, thường cung cấp qua repository/use case.
- **View:** quan sát dữ liệu/trạng thái do ViewModel công bố, chuyển thao tác người dùng về ViewModel và hiển thị theo trạng thái.
- **ViewModel:** quản lý trạng thái phục vụ màn hình, xử lý sự kiện, gọi nghiệp vụ và đưa ra thông tin có thể quan sát (observable state). ViewModel lý tưởng không phải nắm giữ tham chiếu trực tiếp đến View cụ thể.

~~~mermaid
flowchart LR
    V[View] -->|onSaveClicked| VM[ViewModel]
    VM -->|Thao tác| M[Model / Repository]
    M -->|Kết quả / dữ liệu| VM
    VM -->|UI state có thể quan sát| V
~~~

Ở ứng dụng ghi chú, ViewModel có thể công bố trạng thái gồm **nội dung đang soạn, trạng thái lưu cục bộ, thông báo lỗi**. View quan sát trạng thái và dựng lại vùng giao diện cần thiết khi dữ liệu thay đổi. Khi người dùng bấm Lưu, View gọi hàm của ViewModel; ViewModel thực hiện lưu qua repository, rồi cập nhật trạng thái cho View.

### 5.2. MVVM trên Android và iOS

Trên Android, **Jetpack ViewModel** là thành phần hỗ trợ lưu giữ trạng thái trình bày qua một số thay đổi cấu hình như xoay màn hình. Ứng dụng thường kết hợp nó với **StateFlow**, LiveData hoặc state tương thích UI toolkit; với Jetpack Compose, giao diện có thể đọc state và render lại khi state thay đổi. Jetpack ViewModel **không tự làm dữ liệu bền vững qua mọi trường hợp tiến trình bị hệ điều hành kết thúc**: dữ liệu cần khôi phục phải được lưu bằng cơ chế phù hợp như SavedStateHandle cho trạng thái nhỏ, database hoặc lưu trữ lâu dài cho nghiệp vụ.

Trên iOS, **SwiftUI** cung cấp cơ chế quan sát model/state và cập nhật giao diện theo dữ liệu; một đối tượng đóng vai trò ViewModel có thể được hiện thực theo mẫu quan sát phù hợp với phiên bản hệ điều hành mục tiêu. Không nên nhầm tên “ViewModel” trong mô hình thiết kế với một API bắt buộc giống hệt Jetpack ViewModel trên mọi nền tảng.

### 5.3. Ưu điểm và hạn chế

MVVM phù hợp với UI khai báo và giao diện có trạng thái thay đổi thường xuyên. Vì View chỉ cần phản ánh state, logic trình bày có thể được kiểm thử độc lập. Việc chia sẻ cùng một cách diễn đạt state và event cũng giúp nhóm Android/iOS hoặc nhóm đa nền tảng phối hợp.

Rủi ro thường gặp là **ViewModel quá lớn**, vừa làm nghiệp vụ, vừa gọi API, vừa quyết định cách lưu trữ. Nếu ViewModel tạo nhiều luồng dữ liệu cập nhật đồng thời mà không xác định nguồn có thẩm quyền, các trường có thể mâu thuẫn. Ngoài ra, hai chiều binding nếu dùng thiếu kỷ luật có thể khiến khó biết thay đổi xuất phát từ đâu.

**MVVM phù hợp khi:** giao diện cần theo dõi trạng thái liên tục, xử lý nhiều thao tác bất đồng bộ, có yêu cầu unit test cho logic trình bày và đội ngũ sử dụng các cơ chế state/observable của Android, SwiftUI hoặc framework đa nền tảng.

## 6. UDF — kiến trúc luồng dữ liệu một chiều

### 6.1. Nguyên tắc vận hành

UDF nhấn mạnh chu trình có thể truy vết:

1. Người dùng hoặc hệ thống phát sinh **action/event**.
2. **State holder / store** tiếp nhận action và tính trạng thái mới.
3. View **nhận state và render**; View không tự ý sửa nhiều bản sao state ở các nơi khác nhau.
4. Công việc cần tương tác bên ngoài (database, mạng, quyền, đồng bộ) được xử lý qua **effect handler / repository**. Kết quả quay về bằng action hoặc cập nhật dữ liệu có thẩm quyền, làm phát sinh state mới.

~~~mermaid
flowchart TD
    U[Người dùng] --> V[View]
    V -->|Action| S[State holder / Store]
    S -->|State mới| V
    S -->|Effect / command| E[Effect handler]
    E -->|Gọi nghiệp vụ| R[Repository / SDK / OS]
    R -->|Kết quả| E
    E -->|Action kết quả| S
~~~

Mô hình reducer trong một số biến thể UDF thường được diễn đạt bằng công thức:

**State mới = reduce(State trước, Action)**.

Reducer lý tưởng là hàm thuần (pure function): cùng state và action thì luôn có cùng kết quả, không trực tiếp truy cập mạng hay database. Công việc bất đồng bộ được tách khỏi reducer. Một số cách hiện thực UDF không có reducer tách biệt, nhưng vẫn giữ nguyên tắc View nhận state và gửi sự kiện theo một hướng.

Các tên như **Redux**, **MVI (Model–View–Intent)** hay **Elm Architecture** thường được liên hệ với UDF, nhưng định nghĩa chi tiết và cách quản lý effect có thể khác nhau giữa thư viện. Vì vậy không nên coi UDF là một framework cụ thể.

### 6.2. MVVM và UDF có thể kết hợp

**MVC/MVP/MVVM** chủ yếu trả lời câu hỏi *“Thành phần nào chịu trách nhiệm việc gì?”*. **UDF** trả lời thêm câu hỏi *“State và event được phép di chuyển theo chiều nào?”*. Vì vậy **ViewModel hoàn toàn có thể làm state holder trong hệ thống UDF**:

- View gửi action tới ViewModel.
- ViewModel gọi reducer hoặc xử lý sự kiện theo cách xác định.
- ViewModel công bố một trạng thái UI thống nhất.
- View render state; kết quả bất đồng bộ quay về qua luồng đã quy định.

Ngược lại, một ứng dụng gọi tên kiến trúc là MVVM nhưng để View trực tiếp sửa database, sửa nhiều biến state độc lập và đồng thời ra lệnh cho ViewModel sẽ khó đảm bảo luồng dữ liệu một chiều.

UDF đặc biệt có ích khi **nhiều sự kiện có thể đến gần như đồng thời**: người dùng sửa ghi chú, công việc lưu cục bộ hoàn tất, đồng bộ nền báo lỗi và hệ điều hành thay đổi trạng thái mạng.

### 6.3. Ví dụ mã: reducer thuần cho một màn hình ghi chú

Đoạn Kotlin sau minh họa **logic trạng thái**, có thể kiểm thử mà không cần khởi chạy Android. Việc ghi database chưa được đặt trong reducer.

~~~kotlin
enum class SaveStatus { EDITING, SAVING, SAVED_LOCALLY, FAILED }

data class NoteUiState(
    val text: String = "",
    val saveStatus: SaveStatus = SaveStatus.EDITING,
    val error: String? = null
)

sealed interface NoteAction {
    data class TextChanged(val value: String) : NoteAction
    object SaveClicked : NoteAction
    object SavedLocally : NoteAction
    data class SaveFailed(val reason: String) : NoteAction
}

fun reduce(state: NoteUiState, action: NoteAction): NoteUiState =
    when (action) {
        is NoteAction.TextChanged -> state.copy(
            text = action.value,
            saveStatus = SaveStatus.EDITING,
            error = null
        )
        NoteAction.SaveClicked ->
            if (state.text.isBlank() || state.saveStatus == SaveStatus.SAVING) state
            else state.copy(saveStatus = SaveStatus.SAVING, error = null)
        NoteAction.SavedLocally ->
            state.copy(saveStatus = SaveStatus.SAVED_LOCALLY)
        is NoteAction.SaveFailed ->
            state.copy(saveStatus = SaveStatus.FAILED, error = action.reason)
    }
~~~

Khi action **SaveClicked** được chấp nhận, một thành phần điều phối bên ngoài reducer nhận nội dung tại thời điểm đó và gọi repository để lưu. Thành công gửi action **SavedLocally**, thất bại gửi **SaveFailed**. Lúc này View hiển thị trạng thái theo state mới. **SavedLocally chỉ có nghĩa đã lưu trên thiết bị, không có nghĩa đã đồng bộ tới server**; phần đồng bộ cần state riêng, chẳng hạn WAITING_TO_SYNC, SYNCING, SYNCED hoặc SYNC_FAILED.

Ví dụ kiểm thử reducer:

~~~kotlin
val initial = NoteUiState(text = "Ghi nhớ mua sữa")
val saving = reduce(initial, NoteAction.SaveClicked)
check(saving.saveStatus == SaveStatus.SAVING)

val saved = reduce(saving, NoteAction.SavedLocally)
check(saved.saveStatus == SaveStatus.SAVED_LOCALLY)

val invalid = reduce(NoteUiState(), NoteAction.SaveClicked)
check(invalid.saveStatus == SaveStatus.EDITING)
~~~

**Lưu ý về tính đồng thời:** đây là ví dụ giản lược để giải thích reducer. Trong ứng dụng thật, nếu cho phép sửa văn bản trong lúc đang lưu, callback của lần lưu cũ có thể đến sau lần sửa mới. Cần dùng mã yêu cầu hoặc phiên bản nội dung, chặn hành động trùng, hoặc điều phối hàng đợi để kết quả cũ không ghi đè state mới. Tương tự, effect lưu cục bộ cần khả năng xử lý lỗi, hủy hợp lý và không giả định callback luôn quay về theo thứ tự gửi.

### 6.4. Ưu điểm và hạn chế

Luồng sự kiện và trạng thái rõ ràng giúp tái hiện lỗi, viết unit test cho chuyển trạng thái, kiểm soát race condition và giải thích UI hiển thị một thông tin nào đó từ đâu. Khi state bất biến hoặc được cập nhật tập trung, nhóm cũng dễ theo dõi thay đổi hơn.

Đổi lại, một màn hình đơn giản có thể phải tạo thêm action, state, reducer và effect handler. Nếu đưa **mọi state của toàn ứng dụng** vào một store quá lớn, các tính năng bị gắn chặt, update không cần thiết và khó quản lý vòng đời. Nên xác định nguồn có thẩm quyền theo phạm vi hợp lý, chẳng hạn state riêng cho màn hình và repository/database cho dữ liệu bền vững.

**UDF phù hợp khi:** có nhiều trạng thái, nhiều nguồn sự kiện bất đồng bộ, yêu cầu tái hiện lỗi cao hoặc cần kiểm thử chuyển trạng thái một cách có hệ thống.

## 7. So sánh trực tiếp bốn mô hình

| Tiêu chí | MVC | MVP | MVVM | UDF |
|---|---|---|---|---|
| **Trọng tâm** | Phân chia Model, View, Controller. | Presenter điều phối UI thông qua hợp đồng View. | View quan sát trạng thái/dữ liệu do ViewModel công bố. | Sự kiện đi vào, state đi ra theo chu trình có kiểm soát. |
| **Xử lý thao tác người dùng** | Controller thường nhận và điều phối. | Presenter nhận từ View. | View gửi lệnh/sự kiện tới ViewModel. | View phát action; state holder xử lý. |
| **Cập nhật UI** | Tùy biến thể: Controller hoặc View quan sát Model. | Presenter thường gọi phương thức View trực tiếp. | View quan sát state và tự render. | View dựng từ state; reducer/state holder tạo state mới. |
| **Quản lý trạng thái** | Dễ phân tán nếu Controller giữ nhiều biến UI. | Có thể phân tán qua nhiều lệnh tới View. | Thường tập trung state trình bày trong ViewModel. | Khuyến khích state rõ ràng, tập trung theo phạm vi, cập nhật có quy tắc. |
| **Kiểm thử logic trình bày** | Tùy mức gắn kết Controller–View. | Tốt khi Presenter phụ thuộc interface. | Tốt khi ViewModel không phụ thuộc UI cụ thể. | Tốt cho kiểm thử action → state; cần kiểm thử effect riêng. |
| **Chi phí tổ chức ban đầu** | Thấp khi tính năng đơn giản. | Thêm interface và vòng đời Presenter. | Cần cơ chế observable state và quản lý state. | Thêm quy tắc action/state/effect; có thể phức tạp với tính năng nhỏ. |
| **Rủi ro thường gặp** | Controller quá tải. | Presenter quá tải, giữ View quá lâu, lệnh render mâu thuẫn. | ViewModel quá tải, nhiều nguồn state cạnh tranh. | Quá nhiều boilerplate hoặc store quá lớn. |
| **Mức phù hợp điển hình** | Màn hình đơn giản, ứng dụng nhỏ. | UI imperative, cần mock View bằng interface. | UI state-driven, Compose/SwiftUI và luồng bất đồng bộ. | Nghiệp vụ nhiều trạng thái, cần truy vết chuyển trạng thái. |

**Điểm cần ghi nhớ:** cột UDF không loại trừ ba cột trước theo cùng một phép phân loại. **MVVM + UDF** là một tổ hợp thường hợp lý; ngay cả MVP cũng có thể áp dụng một số nguyên tắc state một chiều. Tên mô hình không quyết định chất lượng nếu không có ranh giới trách nhiệm và quy tắc tương tác rõ ràng.

## 8. Cùng một tình huống được triển khai khác nhau

Giả sử người dùng mở màn hình soạn ghi chú, nhập nội dung, bấm Lưu khi mất mạng và rời ứng dụng. Sau đó hệ điều hành cho phép một công việc đồng bộ chạy khi mạng quay lại.

### 8.1. Với MVC

Controller nhận nút Lưu, gọi Model/repository ghi vào cơ sở dữ liệu và điều phối View hiển thị “Đã lưu trên thiết bị”. Nếu Controller cũng tự quản lý trạng thái mạng, luồng đồng bộ và chuyển màn hình thì nhanh chóng phình to. Cần chuyển các trách nhiệm dữ liệu/bất đồng bộ xuống những dịch vụ chuyên biệt.

### 8.2. Với MVP

View gọi Presenter khi bấm Lưu; Presenter gọi repository rồi ra lệnh View hiển thị trạng thái. Khi màn hình bị hủy, Presenter không nên tiếp tục gọi một instance View đã hết vòng đời. Kết quả lưu thuộc về repository; Presenter mới được gắn vào màn hình có thể đọc lại dữ liệu thực thay vì phụ thuộc callback đã cũ.

### 8.3. Với MVVM

View gửi **onSaveClicked** đến ViewModel. ViewModel xử lý kết quả lưu qua repository, cập nhật state; View tự render. Khi màn hình được tái tạo, View có thể quan sát state mới. Nhưng **nội dung chưa lưu có cần tồn tại sau khi tiến trình chết hay không** vẫn đòi hỏi chiến lược khôi phục phù hợp.

### 8.4. Với MVVM áp dụng UDF

View gửi **SaveClicked**, state holder chuyển trạng thái sang SAVING và effect handler ghi xuống database. Kết quả đưa state sang SAVED_LOCALLY hoặc FAILED. Khi một công việc nền đồng bộ thành công, nguồn dữ liệu bền vững được cập nhật; màn hình đang quan sát có thể phản ánh SYNCED. Các lần đổi trạng thái đều có nguồn sự kiện cụ thể, giúp kiểm thử cả chuỗi.

Trong cả bốn phương án, **không nên để UI hoặc đối tượng điều phối gắn với màn hình chịu trách nhiệm bảo đảm tác vụ nền dài hạn**. Việc đồng bộ bền vững cần được tổ chức ở tầng dữ liệu/công việc nền phù hợp với Android/iOS, chứ không phụ thuộc vào việc Activity, ViewController hoặc ViewModel còn sống.

## 9. Những quyết định triển khai ảnh hưởng đến cả bốn mô hình

### 9.1. Vòng đời và khôi phục trạng thái

Phân biệt ba loại dữ liệu:

- **Trạng thái UI ngắn hạn:** màn hình đang mở, tab đang chọn, loading, nội dung ô nhập chưa lưu. Cần quyết định phần nào nên khôi phục sau thay đổi cấu hình hoặc tiến trình bị kết thúc.
- **Dữ liệu nghiệp vụ bền vững:** ghi chú đã lưu, hàng đợi thao tác ngoại tuyến, thông tin đồng bộ. Nên có nguồn dữ liệu bền vững như database và cơ chế transaction/migration phù hợp.
- **Sự kiện UI tức thời:** hiển thị toast/snackbar, mở một hộp thoại, điều hướng. Cần xác định có lặp lại sau khi màn hình tái tạo hay không; không nên tự động xem mọi sự kiện một lần là state bền vững.

Trên Android, lifecycle của Activity/Fragment và phạm vi coroutine cần được quản lý để tránh quan sát/lưu giữ màn hình không còn tồn tại. Trên iOS, cần xét vòng đời Scene/ViewController và quản lý task, callback theo vòng đời phù hợp. Không framework nào tự giải quyết toàn bộ vấn đề phục hồi nếu dữ liệu chưa được lưu xuống nguồn bền vững.

### 9.2. Công việc nền và đồng bộ ngoại tuyến

Ứng dụng di động có thể bị hạn chế chạy nền. **WorkManager** trên Android và các API tác vụ nền được hệ điều hành iOS hỗ trợ có chính sách, điều kiện kích hoạt và giới hạn riêng; không bảo đảm một công việc tùy ý chạy đúng giờ. Kiến trúc nên để UI gửi **ý định đồng bộ**, tầng dữ liệu lưu trạng thái cần thực hiện và hệ thống công việc nền thực hiện khi phù hợp.

Khi đồng bộ, cần thiết kế retry, xử lý thao tác lặp (idempotency), xung đột và trạng thái đã ghi trên thiết bị so với đã gửi server. **Đã lưu ngoại tuyến ≠ đã đồng bộ**: nếu gộp hai trạng thái, người dùng có thể hiểu nhầm dữ liệu đã an toàn trên nhiều thiết bị.

### 9.3. Quyền truy cập và SDK native

Controller, Presenter, ViewModel hoặc effect handler có thể **điều phối yêu cầu quyền**, nhưng thao tác xin quyền thực tế phải theo API và vòng đời của nền tảng. Quyết định cấp/từ chối quyền đến bất đồng bộ, nên biến thành trạng thái có thể trình bày: chưa hỏi, đã cấp, bị từ chối, cần hướng dẫn mở cài đặt. Không giữ tham chiếu Activity/ViewController lâu hơn vòng đời cần thiết.

Với Flutter, React Native hay giải pháp đa nền tảng khác, có thể dùng bridge/native module ở tầng hạ tầng. Các thành phần trình bày nên phụ thuộc **hợp đồng tính năng**, tránh gọi SDK thiết bị cụ thể từ mọi màn hình. Điều này cho phép kiểm thử độc lập với máy thật và dễ thay thư viện khi yêu cầu thay đổi.

### 9.4. Độ an toàn của luồng bất đồng bộ

Hai sự kiện có thể đến sai thứ tự: yêu cầu A bắt đầu trước B nhưng kết quả B lại về trước A; người dùng chuyển màn hình khi callback trả về; đồng bộ nền cập nhật bản ghi đúng lúc người dùng đang sửa.

Cần xác định quy tắc chấp nhận kết quả: mã request, phiên bản dữ liệu, hủy công việc cũ, tuần tự hóa thao tác hoặc hợp nhất theo chính sách xung đột. **UDF giúp quan sát chuyển trạng thái rõ hơn nhưng không tự loại bỏ race condition**. MVC, MVP và MVVM cũng có thể xử lý tốt khi thiết kế luồng bất đồng bộ có kỷ luật.

## 10. Cách chọn mô hình cho một dự án thực tế

| Điều kiện dự án | Phương án đáng cân nhắc | Lý do |
|---|---|---|
| Màn hình nhỏ, thao tác tuyến tính, ít xử lý bất đồng bộ. | MVC hoặc phân chia đơn giản có Controller gọn. | Ít lớp trung gian, dễ đọc nếu trách nhiệm được giữ rõ. |
| Ứng dụng UI theo callback/imperative, cần tách logic và mock View. | MVP. | Presenter dễ unit test qua interface nếu quản lý vòng đời tốt. |
| UI khai báo, nhiều state từ repository, cần khôi phục và kiểm thử logic trình bày. | MVVM. | ViewModel làm chỗ quản lý state trình bày, View phản ánh dữ liệu. |
| Nhiều event không đồng bộ, yêu cầu kiểm toán chuyển trạng thái, mạng chập chờn, offline phức tạp. | MVVM kết hợp UDF hoặc một biến thể UDF phù hợp. | Quy tắc action/state/effect giúp truy vết và kiểm thử logic chuyển trạng thái. |
| Cần tích hợp sâu với camera/Bluetooth, tác vụ nền hoặc SDK độc quyền. | Bất kỳ mô hình nào có **tầng hạ tầng/native adapter tách biệt**. | API phần cứng và giới hạn OS không phụ thuộc vào tên kiến trúc UI. |

Tiêu chí cần đặt lên trước tên mô hình: **độ phức tạp thật của trạng thái, khả năng kiểm thử, kinh nghiệm đội ngũ, vòng đời dữ liệu, chi phí bảo trì và đặc điểm từng nền tảng**. Có thể áp dụng UDF trước ở những màn hình nhiều trạng thái thay vì viết lại mọi màn hình đang ổn định.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Gọi toàn bộ code xử lý trong Activity/UIViewController là “MVC chuẩn”. | Controller khó kiểm thử, khó bảo trì, phụ thuộc vòng đời UI. | Chuyển nghiệp vụ và truy cập dữ liệu xuống repository/use case. |
| Presenter giữ View đã bị hủy. | Memory leak hoặc gọi cập nhật trên UI không còn hợp lệ. | Quản lý attach/detach, vòng đời và hủy callback phù hợp. |
| ViewModel trực tiếp thao tác widget hoặc giữ Activity context. | Logic trình bày bị khóa chặt vào UI, khó test và có nguy cơ leak. | Công bố state và event; để View xử lý biểu diễn/nhận quyền theo API thích hợp. |
| Trong UDF, reducer vừa sửa state vừa gọi mạng/SQL. | Không còn tính xác định, khó kiểm thử và khó tái hiện lỗi. | Tách effect handler, đưa kết quả trở lại qua action/state. |
| Dùng nhiều nguồn state cho cùng một dữ liệu. | UI hiển thị giá trị cũ, ghi đè dữ liệu hoặc đua cập nhật. | Xác định source of truth theo phạm vi; suy ra state hiển thị từ nguồn đó. |
| Coi bản lưu cục bộ là đồng bộ xong. | Người dùng hiểu nhầm dữ liệu đã có trên server. | Phân biệt local save, pending sync, syncing, synced, failed. |
| Chọn kiến trúc chỉ vì xu hướng công nghệ. | Phát sinh lớp/boilerplate không đem lại giá trị. | Bắt đầu từ tiêu chí sản phẩm và bằng chứng vận hành. |

## 12. Checklist khi thiết kế một màn hình

- [ ] Mỗi loại dữ liệu đã có nguồn có thẩm quyền rõ ràng.
- [ ] View chỉ đảm nhận những trách nhiệm trình bày và tương tác phù hợp.
- [ ] Logic nghiệp vụ, database, mạng và SDK native không bị rải khắp màn hình.
- [ ] Có đường xử lý loading, thành công, lỗi, retry, mất mạng và thao tác lặp.
- [ ] Callback/coroutine/task được gắn với vòng đời thích hợp và không giữ UI quá lâu.
- [ ] Có phương án khôi phục dữ liệu sau đổi cấu hình hoặc khi tiến trình bị kết thúc.
- [ ] Quyền truy cập và tác vụ nền tuân theo giới hạn thực tế của Android/iOS.
- [ ] Có unit test cho logic điều phối hoặc chuyển state và kiểm thử tích hợp cho repository/SDK khi cần.
- [ ] Cấu trúc đủ đơn giản để nhóm bảo trì; tránh thêm lớp chỉ để khớp tên mô hình.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Ở MVP, ai thường gọi phương thức cập nhật giao diện? Điều gì xảy ra nếu đối tượng này tiếp tục giữ tham chiếu đến màn hình sau khi màn hình bị hủy?

**Câu 2.** Một màn hình dùng Jetpack ViewModel và StateFlow; View gửi action, ViewModel xử lý và công bố một UI state bất biến. Có thể gọi thiết kế này là vừa MVVM vừa UDF không? Vì sao?

**Câu 3.** Người dùng nhấn Lưu, ứng dụng ghi dữ liệu xuống SQLite nhưng chưa có mạng. Hãy nêu ít nhất ba trạng thái cần phân biệt để người dùng không hiểu nhầm tiến trình lưu và đồng bộ.

**Câu 4.** Ứng dụng iOS cần chạy đồng bộ mỗi ngày đúng 02:00, kể cả khi đã bị hệ điều hành đình chỉ. Chuyển từ MVC sang MVVM có giúp bảo đảm yêu cầu này không? Giải thích.

**Câu 5.** Hai yêu cầu tìm kiếm A, B được phát lần lượt nhưng kết quả A đến sau B. Làm sao tránh cập nhật màn hình bằng kết quả cũ trong MVVM hoặc UDF?

### Gợi ý tự đối chiếu

1. Presenter thường ra lệnh cho View; giữ tham chiếu quá lâu có thể gây leak hoặc cập nhật đối tượng UI không còn tồn tại. Cần quản lý vòng đời.
2. Có. MVVM mô tả vai trò của ViewModel; UDF mô tả hướng event vào và state ra. Hai nguyên tắc có thể cùng được áp dụng.
3. Chẳng hạn EDITING, SAVING_LOCAL, SAVED_LOCALLY/PENDING_SYNC, SYNCING, SYNCED, SYNC_FAILED. Cần làm rõ dữ liệu đã ở đâu.
4. Không. Vấn đề là quy tắc thực thi tác vụ nền của iOS. Cần xem lại yêu cầu thời gian, lựa chọn API nền và cách phối hợp server.
5. Gán mã yêu cầu/phiên bản, hủy kết quả cũ hoặc chỉ chấp nhận response trùng yêu cầu hiện hành; kiểm thử thứ tự callback đảo ngược.

## 14. Nguồn tham khảo kỹ thuật

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui)
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit)
- [Kotlin — Coroutines and Flow](https://kotlinlang.org/docs/flow.html)

Những thư viện và API quản lý state có thể thay đổi theo phiên bản SDK. Khi triển khai thực tế, cần đối chiếu tài liệu dành cho phiên bản Android/iOS và framework đang sử dụng.

**Tổng kết:** MVC giúp phân chia vai trò cơ bản; MVP đặt Presenter làm trung gian ra lệnh cho View; MVVM cho View quan sát trạng thái do ViewModel công bố; UDF làm rõ chiều truyền action, state và side effect. Chất lượng kiến trúc đến từ ranh giới trách nhiệm, nguồn dữ liệu có thẩm quyền, cách xử lý vòng đời và khả năng kiểm thử — không chỉ từ tên mẫu thiết kế.
