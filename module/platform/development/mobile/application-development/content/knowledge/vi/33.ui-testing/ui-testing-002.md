# Kiểm thử giao diện iOS bằng XCTest và XCUITest theo nhu cầu

## 1. Vấn đề: giao diện nhìn đúng không đồng nghĩa người dùng thao tác được

Một màn hình iOS có thể xuất hiện đầy đủ trên máy của lập trình viên nhưng thất bại trong các tình huống khác: bàn phím che nút **Lưu**, thông báo lỗi không xuất hiện khi tiêu đề trống, người dùng từ chối quyền camera khiến form mất dữ liệu, một callback mạng về muộn ghi đè trạng thái, hoặc ứng dụng đóng rồi mở lại không còn bản nháp đã lưu. Nếu mọi hành vi chỉ được kiểm bằng tay sau mỗi lần chỉnh sửa, nhóm rất khó tái hiện và chống tái phát lỗi.

**Kiểm thử giao diện iOS theo nhu cầu** không có nghĩa tự động hóa mọi điểm chạm bằng XCUITest. Cần chọn **tầng kiểm thử phù hợp với điều muốn chứng minh**: dùng XCTest kiểm thuật toán/validation và phối hợp các thành phần ở mức đơn vị hoặc tích hợp; dùng **XCUITest/XCUIAutomation** để điều khiển ứng dụng như người dùng, quan sát UI/accessibility tree, chuyển màn, gõ và chạm. Một số đặc tính như VoiceOver thực tế, bàn phím của bên thứ ba, camera hay lịch chạy background vẫn cần kiểm tra trên thiết bị và đánh giá thủ công có kịch bản.

Bài thuộc chương **Kiểm thử giao diện** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng native trên Android/iOS, hiểu SDK và vòng đời, quyền truy cập, offline storage, tác vụ nền và giới hạn giải pháp đa nền tảng. Phạm vi bài này tập trung **iOS**, không thay thế một giáo trình Android UI testing. **SPECIAL_NOTE rỗng**; ví dụ FieldNotes trong bài là **dữ liệu tổng hợp độc lập**, không đại diện một ứng dụng hoặc test run đã thực hiện.

### 1.1. Sau bài học có thể làm gì?

Người học sẽ:

1. Phân biệt **XCTest**, **XCUITest/XCUIAutomation**, **Swift Testing** và kiểm thử thủ công; chọn đúng loại theo rủi ro.
2. Tạo test target đúng trong Xcode, liên kết app-under-test và xây một **test plan** với cấu hình môi trường.
3. Gắn **accessibilityIdentifier** ổn định trong SwiftUI/UIKit mà không phá label người dùng/VoiceOver.
4. Viết XCUITest **khởi chạy app → tìm phần tử → tương tác → đợi điều kiện → assert**.
5. Kiểm form, validation, trạng thái loading/empty/error, navigation, offline, process relaunch, permission và accessibility.
6. Tạo **fixture định danh, test data reset, fake API có kiểm soát** để tránh test phụ thuộc mạng hoặc dữ liệu thật.
7. Thu **XCTAttachment, .xcresult, logs, build/device metadata** để lỗi có thể tái hiện.
8. Nhận diện test flaky, chọn thời điểm automation và xây tiêu chí release khi test FAILED/BLOCKED/NOT_RUN.
9. Hoàn thành bài tập từ cùng fixture, tính coverage và chứng minh ranh giới **unit ↔ UI ↔ device**.

## 2. Một công cụ không phù hợp cho mọi câu hỏi kiểm thử

| Câu hỏi cần trả lời | Tầng nên ưu tiên | Vì sao? |
|---|---|---|
| Tiêu đề chỉ có dấu cách có hợp lệ không? | **XCTest unit** | Một hàm validation thuần, nhanh và có nhiều edge cases. |
| Nhấn Lưu khi tiêu đề trống có hiện thông báo lỗi không? | **XCUITest UI** | Cần xác minh wiring, focus và thông báo trên UI. |
| Repository commit bản nháp vào cơ sở dữ liệu đúng không? | **Integration XCTest** | Phải đọc local DB thật thay vì chỉ nhìn Text view. |
| Sau đóng/mở app, bản nháp có trở lại trong danh sách không? | **XCUITest + file-backed persistence** | Kiểm toàn luồng relaunch, repository và UI refresh. |
| VoiceOver phát âm trường nhập thế nào? | **Thiết bị + VoiceOver thủ công**, có automation hỗ trợ | UI identifiers/labels có thể được kiểm, nhưng trải nghiệm thật cần người thử. |
| API retry chỉ tạo một biên bản trên server? | **Backend integration + client contract** | XCUITest nhìn một hàng không chứng minh server không có hai hàng. |
| Nhấn nút camera khi chưa có quyền có crash không? | **XCUITest + OS permission/device test** | Cần kiểm UIKit/SwiftUI ↔ system permission lifecycle. |
| Animation mượt ở 120 Hz? | **Performance/device profiling**, không chỉ XCUITest | Thước đo frame time/memory/thermal cần thiết bị và công cụ profiling. |

### 2.1. XCTest là framework, XCUITest là cách dùng framework cho UI

**XCTest** cung cấp XCTestCase, assertions, expectations, setup/teardown, performance measurements và cơ chế ghi kết quả. **XCUITest** thường được hiểu là bộ **UI test dùng XCTestCase cùng XCUIAutomation**: XCUIApplication, XCUIElement, XCUIElementQuery, các phương thức tap/typeText/swipe và UI test runner bên ngoài ứng dụng được kiểm thử.

**Swift Testing** là framework khác cho unit/integration và có khả năng tích hợp UI automation tùy bộ SDK/Xcode hiện hành. Vì bài yêu cầu **XCTest và XCUITest**, mẫu triển khai chọn **XCTestCase + XCUIAutomation** làm đường chung dễ chuyển giao; không khẳng định XCTest là lựa chọn duy nhất hoặc Swift Testing vĩnh viễn không hỗ trợ UI.

### 2.2. “Theo nhu cầu” là chọn độ đắt tương xứng với bằng chứng

Một test đơn vị có thể chạy nhanh và bao quát hàng chục dữ liệu lỗi; UI test chạy chậm hơn, phụ thuộc app launch, hierarchy, animation và OS. Do đó ưu tiên **nhiều test unit/integration nhỏ, ít UI test theo hành trình trọng yếu và số test thiết bị thật vừa đủ theo risk**. UI test có giá trị nhất ở nơi tương tác của người dùng và kết nối hệ thống có thể sai.

## 3. Test pyramid và ranh giới mà UI automation không nhìn thấy

~~~mermaid
flowchart BT
    A["Nhiều XCTest unit: validation/state/reducer"]
    B["XCTest integration: repository/DB/API contract"]
    C["Ít XCUITest: luồng người dùng, điều hướng, permission UI"]
    D["Device/manual: VoiceOver, bàn phím, OS timing, performance"]
    A --> B --> C --> D
~~~

**Đồ thị không biểu thị số lượng cố định.** Các tỷ lệ phụ thuộc tính năng: app bản đồ cần nhiều device/location tests; app nhập liệu nội bộ cần nhiều validation và offline repository tests; app camera cần thêm quyền truy cập, hardware và background interruptions.

### 3.1. Không dùng XCUITest để kiểm mọi nhánh business

Ví dụ có 30 loại lỗi validation và 4 ngôn ngữ. Viết 120 UI tests gần giống nhau có thể gây chi phí CI cao; nên **unit test 30 tổ hợp**, thêm **một vài XCUITest** chứng minh UI binding/VoiceOver cho các trường quan trọng, rồi kiểm localization bằng test plan và exploratory review.

### 3.2. Không bỏ UI test vì ViewModel unit test đã PASS

ViewModel có thể trả **errorTitle** chính xác, nhưng SwiftUI view không render text, trường input không có accessibilityIdentifier, nút không nhận tap hoặc focus bị kẹt. XCUITest kiểm **app thực sự thể hiện hành vi**; unit test không quan sát được tất cả.

### 3.3. Tách test intent và test environment

Một testcase “Lưu bản nháp offline” phải nói rõ **mất mạng trước lưu hay sau local commit**, tài khoản nào, dữ liệu ban đầu, app build, iOS version, simulator/device, expected local DB và cách reset. Tránh biến một lần test thành phụ thuộc vào trạng thái mạng Wi-Fi bên ngoài.

## 4. Fixture chung: FieldNotes cho kỹ thuật viên hiện trường

Giả định một ứng dụng iOS native **FieldNotes** có màn **Danh sách ghi chú → Tạo ghi chú → Chi tiết**. Người dùng tạo ghi chú trong khi offline, hệ thống lưu local, khi có mạng có thể đồng bộ lên server. Có nút **Đính kèm ảnh** xin quyền camera, thông báo dẫn đến ghi chú đã đóng và hỗ trợ VoiceOver.

| Thuộc tính | Giá trị fixture |
|---|---|
| App/scheme minh họa | **FieldNotes** |
| iOS UI test target | **FieldNotesUITests** |
| Unit test target | **FieldNotesTests** |
| Build đang được thử | **IOS-2.4.0-137** (RC-03) |
| Backend test | **API-STG-2026.12-RC3** |
| iOS profile mặc định | **iOS 18 simulator** (giả định); device thật là tier riêng |
| User A / B | **USER-A**, **USER-B** (không dùng account thật) |
| Draft note | **NOTE-101**, tiêu đề **Kiểm tra van A**, nội dung **Van hoạt động bình thường** |
| Mẫu trống | **NOTE-EMPTY**, tiêu đề là chuỗi trống/khoảng trắng |
| Note của A đã đóng | **NOTE-102**, trạng thái **COMPLETED rev=8** |
| Entry OS cũ | Notification của NOTE-102 mang **ACTIVE rev=5** |
| Tên suite | **UI-SUITE-RC03** |

**Các ca độc lập trừ những bước được nêu trong chính ca.** Nếu một testcase tạo NOTE-101 rồi lưu, testcase khác phải dùng **fixture reset** hoặc ID độc lập; không lấy dữ liệu người trước làm đầu vào. Mọi thời gian ghi nhận ở UTC khi cần đối chiếu; test không dựa vào clock thiết bị để suy business version.

### 4.1. Các trạng thái màn cần hỗ trợ

~~~text
NoteList: Loading | Empty | Content | OfflineCached | Error
NoteEditor: Clean | Dirty | Validating | Saving | Saved | SaveFailed
CameraAttachment: NotRequested | Denied | Granted | Restricted
Session: USER-A | USER-B | LoggedOut
NoteDetail: Active | CompletedReadOnly | NotFound | Forbidden
~~~

**Trạng thái kỹ thuật khác business authority**: màn có thể hiện loading hoặc cache cũ, nhưng lưu thật cần kiểm repository; một notification ACTIVE cũ không cho phép mở editor của NOTE-102 đã COMPLETED ở server.

### 4.2. ID truy vết được dùng xuyên suốt

**UIR-01–UIR-08** là tám yêu cầu; **T01–T16** là 16 test cases minh họa, chia các cặp **unit/integration + XCUITest**; **RUN-RC03-Txx** là lần thực thi theo build. Không nhầm ID test case với tên hàm Swift vì hàm có thể đổi khi refactor.

## 5. Tám yêu cầu giao diện có thể đo được

| ID | Yêu cầu | Oracle tối thiểu | Rủi ro |
|---|---|---|---|
| **UIR-01** | Tạo ghi chú với tiêu đề/nội dung | Lưu NOTE-101 và thấy đúng dữ liệu trong danh sách | Cao |
| **UIR-02** | Chặn tiêu đề rỗng | Save không tạo note; hiện lỗi và focus phù hợp | Cao |
| **UIR-03** | Lưu draft khi offline | Local DB commit và UI hiển thị chờ sync | Cao |
| **UIR-04** | Chuyển account an toàn | USER-B không xem cache/ghi chú riêng của A | **Critical** |
| **UIR-05** | Từ chối quyền camera không làm mất form | Không crash; giữ title/body, cho phép tiếp tục nhập chữ | Cao |
| **UIR-06** | Notification cũ mở trạng thái hiện hành | NOTE-102 COMPLETED mở read-only, không Resume | Cao |
| **UIR-07** | Hỗ trợ accessibility | Nhãn/focus/traits có nghĩa, tác vụ cơ bản khả dụng | Cao |
| **UIR-08** | Khôi phục draft sau app relaunch | Ghi chú đã commit vẫn có đúng một bản | Cao |

### 5.1. Acceptance criteria có thể bác bỏ

**UIR-02:** khi người dùng nhập tiêu đề chỉ gồm khoảng trắng rồi nhấn **Lưu**, app **không gọi repository save**, hiện **“Vui lòng nhập tiêu đề”** và trường tiêu đề có thể được focus để sửa. **UIR-03:** khi offline, nhấn Lưu ghi dữ liệu bền vững, UI hiện **“Đã lưu trên thiết bị”**, sau relaunch còn đúng nội dung. **UIR-04:** B không được xem NOTE-101 của A, kể cả response A đến muộn.

Nếu test chỉ assert màn xuất hiện nhưng không đo không-save, test chưa chứng minh phần phủ định của UIR-02.

### 5.2. Định nghĩa tình huống lỗi của RC-03

Trong fixture RC-03, **T04 FAIL** vì nút Lưu vẫn tạo ghi chú có tiêu đề trống; **T10 FAIL** vì từ chối camera khiến màn editor bị đóng và mất nội dung; **T12 BLOCKED** do lab không phát được notification OS cần thiết; **T16 NOT_RUN** do chưa chạy bài relaunch UI. Đây là **dữ liệu cố ý để học**, không phải lỗi thật của Apple/Xcode.

## 6. Hai loại test targets trong Xcode

Với Xcode, app **FieldNotes** có thể có:

~~~text
FieldNotes (iOS app target)
  App entry, Views, ViewModels, Repository...

FieldNotesTests (Unit Testing Bundle)
  ValidationTests
  DraftRepositoryTests
  RouteResolverTests

FieldNotesUITests (UI Testing Bundle)
  NoteCreationUITests
  PermissionUITests
  NotificationRoutingUITests
  RelaunchUITests
~~~

Vào **File → New → Target** rồi chọn **Unit Testing Bundle** hoặc **UI Testing Bundle**, thiết lập **Target Application** cho UI tests. Có thể cấu hình khi tạo project. Trong Xcode hiện đại, lựa chọn testing system cho unit tests có cả Swift Testing; các ví dụ của bài chọn **XCTest** như đề bài.

### 6.1. Unit target và UI target khác nhau

**Unit/integration test target** thường có thể import module ứng dụng qua **@testable import FieldNotes** nếu access/testability cho phép; nó kiểm mã nguồn trực tiếp. **UI test target** điều khiển app như tiến trình riêng, **không nên import các ViewModel nội bộ để đọc state trực tiếp**. Nó quan sát UI và dùng công cụ fixture/test backend riêng.

### 6.2. Test runner là bên ngoài app

Với XCUITest, **XCUIApplication()** đại diện app-under-test mà test runner khởi động, giám sát và tương tác. Runner dùng **XCUIAutomation** để gửi thao tác qua accessibility/UI hierarchy. Không nhúng một XCTestCase vào app production rồi gọi test bằng một nút.

### 6.3. Một kế hoạch test không nhất thiết chỉ có UI tests

**Test plan** có thể tổ chức unit/integration/UI theo nhóm smoke, release, localization, accessibility, network recovery, simulator/device. Không ép mọi test chạy trên mọi commit; chọn theo risk, nhưng release phải có coverage về luồng quan trọng.

## 7. Cấu trúc dự án minh họa và quy ước tên

~~~text
FieldNotes/
  FieldNotes/
    Views/
      NoteListView.swift
      NoteEditorView.swift
    ViewModels/
    Repositories/
    Services/
    Accessibility/
  FieldNotesTests/
    ValidationTests.swift
    DraftRepositoryTests.swift
  FieldNotesUITests/
    Support/
      FieldNotesAppLauncher.swift
      ScreenObjects.swift
      EvidenceCapture.swift
    NoteCreationUITests.swift
    OfflineDraftUITests.swift
    CameraPermissionUITests.swift
    AccountIsolationUITests.swift
  TestPlans/
    FieldNotesSmoke.xctestplan
    FieldNotesRelease.xctestplan
~~~

**Cây thư mục là gợi ý, chưa tạo file thật.** Test code có thể được chia theo feature thay vì tên framework nếu team muốn. Quan trọng là các helpers dùng chung không che hành vi thực, stable identifiers và setup/cleanup được review.

### 7.1. Test identifiers không được suy từ label bản địa hóa

Ví dụ title hiển thị **“Lưu”** tại locale vi-VN và **“Save”** tại en-US, nhưng identifier luôn **note.save**. Test cần tìm theo identifier, còn label/VoiceOver được xác nhận trong tests nội dung/accessibility riêng. Không ép UI label phải bằng một chuỗi tiếng Anh trong mọi locale.

### 7.2. Tách tên test case và test method

**T02** có thể gắn vào **NoteCreationUITests.testCreateNoteAndSeeItInList()**. Khi đổi tên method, giữ mapping **T02 ↔ automation identifier** trong test registry/CI để không đánh mất lịch sử của RC-03.

## 8. Thiết kế accessibility identifiers như một hợp đồng kiểm thử

XCUITest tìm phần tử qua **accessibility hierarchy**. Cách tìm đáng tin nhất thường là **accessibilityIdentifier cố định** được app chủ động định nghĩa theo ý nghĩa chức năng; không dùng tọa độ màn hình, thứ tự ô thứ ba hoặc label đổi theo bản địa hóa nếu không cần.

| UI control/state | Identifier ổn định | Loại query gợi ý |
|---|---|---|
| Trường tiêu đề | **note.title** | textFields |
| Trường nội dung | **note.body** | textViews |
| Nút lưu | **note.save** | buttons |
| Thông báo lỗi tiêu đề | **note.validation.title** | staticTexts |
| Trạng thái sau lưu | **note.saved** | staticTexts |
| Banner offline | **note.offline** | staticTexts |
| Nút thêm ảnh | **note.attach.camera** | buttons |
| Hướng dẫn sau từ chối camera | **note.camera.denied** | staticTexts |
| Danh sách ghi chú | **note.list** | collectionViews/tables, theo view thật |
| Dòng NOTE-101 | **note.cell.NOTE-101** | cells/otherElements theo hierarchy thật |
| Nút đăng xuất | **account.logout** | buttons |
| Màn đã hoàn tất | **note.completed** | staticTexts |
| Nút Resume nếu hợp lệ | **note.resume** | buttons |

### 8.1. SwiftUI: identifier, label và hint là các thuộc tính khác nhau

~~~swift
import SwiftUI

struct NoteEditorView: View {
    @State private var title = ""
    @State private var bodyText = ""
    @State private var showTitleError = false
    @State private var saved = false

    // Demo view contract; production cần repository/save state thật.
    let onSave: (String, String) -> Void

    var body: some View {
        Form {
            TextField("Tiêu đề", text: $title)
                .accessibilityIdentifier("note.title")
                .accessibilityHint("Nhập tên bản ghi")

            TextEditor(text: $bodyText)
                .accessibilityIdentifier("note.body")
                .accessibilityLabel("Nội dung ghi chú")

            if showTitleError {
                Text("Vui lòng nhập tiêu đề")
                    .foregroundStyle(.red)
                    .accessibilityIdentifier(
                        "note.validation.title"
                    )
            }

            Button("Lưu") {
                let normalized = title.trimmingCharacters(
                    in: .whitespacesAndNewlines
                )
                guard !normalized.isEmpty else {
                    showTitleError = true
                    saved = false
                    return
                }
                showTitleError = false
                // Ví dụ đơn giản: callback cần báo kết quả commit
                // trước khi app production có thể xác nhận Saved.
                onSave(normalized, bodyText)
                saved = true
            }
            .accessibilityIdentifier("note.save")

            if saved {
                Text("Đã nhận yêu cầu lưu")
                    .accessibilityIdentifier("note.saved")
            }
        }
    }
}
~~~

**Mã chỉ minh họa giao diện kiểm thử được, không phải lưu trữ hoàn chỉnh.** Callback **onSave** trong ví dụ không trả kết quả nên **note.saved chỉ chứng minh UI gọi callback**, **không chứng minh repository đã COMMIT**. Trong app production, thay bằng async save state có kết quả thành công rồi mới thông báo **“Đã lưu trên thiết bị”**; test UIR-03/08 cần DB-backed oracle riêng.

### 8.2. UIKit: identifier trên UIView và accessibility semantics

~~~swift
import UIKit

func configureTestableEditor(
    titleField: UITextField,
    bodyView: UITextView,
    saveButton: UIButton
) {
    titleField.accessibilityIdentifier = "note.title"
    titleField.accessibilityLabel = "Tiêu đề"

    bodyView.accessibilityIdentifier = "note.body"
    bodyView.accessibilityLabel = "Nội dung ghi chú"

    saveButton.accessibilityIdentifier = "note.save"
    saveButton.accessibilityLabel = "Lưu ghi chú"
}
~~~

**accessibilityIdentifier** phục vụ tìm phần tử, trong khi **accessibilityLabel/Hint/Traits** phục vụ công nghệ hỗ trợ và thông tin mà người dùng nghe được. Gắn identifier không làm giao diện tự trở nên dễ tiếp cận; phải review cả label, trạng thái nút và thứ tự focus.

### 8.3. Cách đặt ID cho hàng động

Với ghi chú có ID ổn định **NOTE-101**, có thể gắn **note.cell.NOTE-101**. Không dùng **note.cell.0** vì sort/filter/pagination làm đổi vị trí; không dùng title làm ID nếu tiêu đề trùng hoặc chứa dữ liệu nhạy cảm. Đặt ID ở phần tử mà XCUIAutomation thực sự nhìn thấy và có thể query; SwiftUI container semantics đôi khi khác UIKit cells.

### 8.4. Mẫu lỗi hay gặp khi chọn locator

| Locator dễ vỡ | Lý do | Thay thế |
|---|---|---|
| app.buttons["Lưu"] | Dịch thành “Save”, có nhiều nút Lưu | app.buttons["note.save"] |
| app.buttons.element(boundBy: 3) | Thứ tự đổi khi UI thêm nút | Identifier theo hành vi |
| Coordinate(x: 100, y: 700) | Safe area, Dynamic Type, bàn phím khác | XCUIElement.tap() trên phần tử |
| Chờ 2 giây rồi tap | Thiết bị chậm/mạng giả đổi độ trễ | waitForExistence / predicate |
| Dùng UUID random làm ID UI | Mỗi launch đổi locator | Stable resource identity khi có |
| Suy label=identifier | Accessibility label không còn thân thiện | Tách identifier khỏi label |

## 9. Fixture và chế độ thử nghiệm: không đưa “cửa hậu” vào production

UI test phải bắt đầu từ **trạng thái biết trước**. Nếu mỗi lần chạy đều dùng một database và user thật đang có ghi chú, test không xác định. Một cách là **launch arguments/environment** chỉ được app nhận trong **bản debug/test đã kiểm soát** để chọn test profile, reset local database, bật fake repository hoặc định tuyến tới trang đầu.

~~~swift
import Foundation

enum UITestScenario: String {
    case cleanAccount = "clean-account"
    case offlineDraft = "offline-draft"
    case cameraDenied = "camera-denied"
    case userB = "user-b"
    case completedNote = "completed-note"
}

struct UITestLaunchConfiguration {
    let scenario: UITestScenario
    let shouldResetLocalFixture: Bool

    static func fromProcess() -> UITestLaunchConfiguration? {
        #if DEBUG
        let args = ProcessInfo.processInfo.arguments
        guard args.contains("-ui-testing") else {
            return nil
        }
        let raw = ProcessInfo.processInfo.environment[
            "FIELDNOTES_UI_SCENARIO"
        ] ?? ""
        guard let scenario = UITestScenario(rawValue: raw) else {
            return nil
        }
        return UITestLaunchConfiguration(
            scenario: scenario,
            shouldResetLocalFixture:
                args.contains("-reset-local-fixture")
        )
        #else
        return nil
        #endif
    }
}
~~~

**Chưa phải cơ chế bảo mật:** DEBUG không đủ để bảo vệ API nếu bạn vô tình phát hành debug build hoặc lộ môi trường test. Chỉ bật fixture trên binary test được ký/định danh và backend staging, allowlist option values, không có secret production. Các cờ như **camera-denied** chỉ mock đường xử lý UI; muốn chứng minh OS permission thật phải test với trạng thái quyền của simulator/device.

### 9.1. UI test truyền tham số khởi động

~~~swift
import XCTest

@MainActor
func launchForScenario(
    _ scenario: String,
    reset: Bool = true
) -> XCUIApplication {
    let app = XCUIApplication()
    app.launchArguments = ["-ui-testing"]
    if reset {
        app.launchArguments.append("-reset-local-fixture")
    }
    app.launchEnvironment[
        "FIELDNOTES_UI_SCENARIO"
    ] = scenario
    app.launch()
    return app
}
~~~

**Cần app tự đọc flags qua UITestLaunchConfiguration.fromProcess()** và chờ hoàn tất reset trước khi render trạng thái sẵn sàng, ví dụ bằng một marker test-only **fixture.ready**. Nếu app không hỗ trợ injection, đoạn helper chỉ khởi động app bình thường và các test có thể thất bại vì fixture không khớp.

### 9.2. Đừng reset local fixture trong lần relaunch cần đo persistence

Ví dụ test UIR-08: **lần launch đầu** có thể reset, tạo NOTE-101 và COMMIT; **lần launch thứ hai** phải bỏ **-reset-local-fixture**, nếu không chính harness xóa dữ liệu rồi kết luận nhầm app mất draft. Tương tự không reset **server rows** giữa lần gửi đầu và retry nếu muốn kiểm idempotency.

### 9.3. Nhận dạng user và data isolation

Account A/B trong test là **synthetic accounts**. Mỗi parallel UI test worker nên có **tenant/test namespace riêng hoặc dữ liệu reset biệt lập**, tránh hai simulator cùng tạo NOTE-101 khiến count/cached list của nhau thay đổi. Nếu một test yêu cầu USER-A logout rồi USER-B login, toàn bộ chuỗi ở trong **một ca**; những ca khác khởi tạo dữ liệu riêng.

### 9.4. Điều không nên giả bằng launch arguments

Không dùng **-isPremium**, **-skipAuth**, **-assumePermissionGranted** như lệnh cấp quyền thực trong production. Nếu mock dùng cho UI wiring, gắn nhãn **fake-only**; các yêu cầu authorization và store verification vẫn cần integration/device tests thực. UI test không được có thể truy cập data production chỉ vì biết một argument.

## 10. XCUITest đầu tiên: khởi động, nhập, lưu và assert

Đây là skeleton **UI test thực sự điều khiển các phần tử** theo identifiers đã công bố. Màn app production cần cung cấp **note.saved** sau khi repository báo thành công, và hàng **note.cell.NOTE-101** sau khi vào danh sách.

~~~swift
import XCTest

final class NoteCreationUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    @MainActor
    func testCreateNoteFromForm() throws {
        let app = launchForScenario("clean-account")

        let titleField = app.textFields["note.title"]
        let bodyField = app.textViews["note.body"]
        let saveButton = app.buttons["note.save"]

        XCTAssertTrue(titleField.waitForExistence(timeout: 8))
        XCTAssertTrue(bodyField.exists)
        XCTAssertTrue(saveButton.exists)

        titleField.tap()
        titleField.typeText("Kiểm tra van A")
        bodyField.tap()
        bodyField.typeText("Van hoạt động bình thường")

        saveButton.tap()

        let saved = app.staticTexts["note.saved"]
        XCTAssertTrue(
            saved.waitForExistence(timeout: 8),
            "Không nhận được trạng thái lưu từ màn hình"
        )
    }
}
~~~

**Giới hạn demo:** code chỉ kiểm người dùng nhập được và UI có marker lưu. **T02 muốn xác minh UIR-01 đầy đủ** phải kiểm **repository/DB và danh sách** sau khi save; ví dụ thêm **app.buttons["note.go.to.list"].tap()** rồi assert hàng NOTE-101 nếu dự án có navigation tương ứng. Không thay đổi yêu cầu chỉ vì đoạn demo mới dừng ở marker.

### 10.1. Ý nghĩa từng XCUIAutomation API

- **XCUIApplication()**: proxy của app target.
- **app.launch()**: khởi chạy ứng dụng, không tự reset dữ liệu bền vững nếu app không được cấu hình.
- **app.textFields["note.title"]**: query theo loại phần tử và identifier.
- **waitForExistence(timeout:)**: đợi phần tử xuất hiện trong hierarchy; **không bảo đảm có thể tap**.
- **tap()**, **typeText()**: tương tác qua hệ thống UI; khác gọi trực tiếp ViewModel method.
- **XCTAssertTrue**: oracle của test; false làm test FAIL và lưu context trong result bundle.

### 10.2. Element tồn tại nhưng không tappable

Một element có thể **exists == true** nhưng **isHittable == false** do nằm ngoài màn, bị overlay, keyboard che hoặc không có hit point hợp lệ. Nên xác định nguyên nhân bằng hierarchy và screenshot, kiểm layout/focus. Không dùng force-tap coordinate ngay lập tức để che lỗi thật; có thể cần scroll tới phần tử theo trải nghiệm user.

### 10.3. Tiếng Việt trong typeText

Trong fixture dùng các chuỗi tiếng Việt cụ thể để kiểm Unicode; một số cấu hình simulator/keyboard có thể nhập khác kỳ vọng. Thực tế nên lưu locale/keyboard configuration, dùng identifiers ổn định và test cả dữ liệu Unicode lẫn ASCII nếu app phục vụ đa ngôn ngữ. Nếu typeText không chèn được theo môi trường, xử lý harness phù hợp thay vì đổi oracle nghiệp vụ.

## 11. XCTest unit: kiểm validation nhanh và có nhiều biên

Logic validation không cần mở simulator UI cho mọi trường hợp:

~~~swift
import Foundation

enum NoteTitleValidator {
    static func normalized(_ raw: String) -> String? {
        let title = raw.trimmingCharacters(
            in: .whitespacesAndNewlines
        )
        return title.isEmpty ? nil : title
    }
}
~~~

~~~swift
import XCTest
@testable import FieldNotes

final class NoteTitleValidationTests: XCTestCase {
    func testEmptyTitleIsRejected() {
        XCTAssertNil(NoteTitleValidator.normalized(""))
    }

    func testWhitespaceOnlyTitleIsRejected() {
        XCTAssertNil(
            NoteTitleValidator.normalized("   \n  ")
        )
    }

    func testUsefulTitleKeepsUnicode() {
        XCTAssertEqual(
            NoteTitleValidator.normalized("  Kiểm tra van A  "),
            "Kiểm tra van A"
        )
    }
}
~~~

**Chú ý code:** dòng test whitespace trong tài liệu là một Swift string chứa chuỗi escape **\n** thể hiện ký tự xuống dòng khi Swift parse; test unit nằm trong target có @testable import hợp lệ. Nếu project đặt validator ở module khác, thay import/module name đúng. Không tự khẳng định các test đã được build trong bước biên soạn.

### 11.1. Validation unit test không chứng minh UI có thông báo lỗi

Mặc dù validator trả nil với chuỗi trống, code view vẫn có thể **quên gọi validator**, hoặc label lỗi bị ẩn. Vì vậy cần một XCUITest **T04** kiểm người dùng bấm Lưu và thấy **note.validation.title**, đồng thời không tạo note.

### 11.2. Nếu test chỉ kiểm không crash

Một function có thể trả kết quả sai nhưng không crash. Unit assertion cần xác nhận **normalized value, error type, length rules, Unicode** theo acceptance criteria; UI assertion cần xác nhận **phản hồi và khả năng sửa**. “App vẫn mở” quá yếu cho yêu cầu validation.

## 12. XCUITest validation: kiểm cả lỗi hiển thị và không lưu

~~~swift
import XCTest

final class NoteValidationUITests: XCTestCase {
    @MainActor
    func testEmptyTitleShowsErrorWithoutSaving() {
        let app = launchForScenario("clean-account")
        let title = app.textFields["note.title"]
        XCTAssertTrue(title.waitForExistence(timeout: 8))

        // Không nhập title, nhấn Lưu.
        app.buttons["note.save"].tap()

        let error = app.staticTexts["note.validation.title"]
        XCTAssertTrue(
            error.waitForExistence(timeout: 5),
            "Tiêu đề trống phải tạo lỗi dễ thấy"
        )
        XCTAssertFalse(
            app.staticTexts["note.saved"].exists,
            "Không được thông báo lưu thành công"
        )
        XCTAssertTrue(title.exists)
    }
}
~~~

**Test này cần mở rộng negative assertion:** nếu UI chỉ không hiển thị **note.saved** nhưng repository vẫn âm thầm insert bản rỗng, yêu cầu UIR-02 chưa đạt. Một **spy repository qua fixture test-only** hoặc server/local DB test API phải xác nhận **saveCallCount=0 / row count=0**. Không chỉ đổi marker Saved thành hidden để test xanh.

### 12.1. Focus, keyboard và accessibility lỗi validation

Khi submit invalid, app có thể focus lại trường title, scroll để lỗi nhìn thấy và cung cấp VoiceOver announcement phù hợp. Test automation có thể assert **keyboard focus/hittable** với API/test environment hỗ trợ; trải nghiệm VoiceOver cần thử bằng người. Không đặt text thông báo chỉ có màu đỏ, vì user không nhìn màu có thể bỏ lỡ.

### 12.2. Biến thể validation nên nằm phần lớn ở unit level

Các trường hợp **empty, only whitespace, Unicode, emoji, độ dài lớn, ký tự xuống dòng, copy/paste, Dynamic Type** không nhất thiết mỗi trường hợp đều cần UI E2E. Lấy một nhóm đại diện cho UI binding và phần còn lại cho unit validation, trừ khi lỗi đặc thù keyboard/render cần UI test.

## 13. Chờ điều kiện thay vì chờ giây cố định

**waitForExistence(timeout:)** là công cụ cơ bản, nhưng một element đã có mặt có thể thay đổi label/value sau yêu cầu async. Dùng **XCTNSPredicateExpectation hoặc API wait trên thuộc tính** để chờ đúng trạng thái.

~~~swift
import XCTest

final class StatusChangeUITests: XCTestCase {
    @MainActor
    func testSavingEventuallyShowsLocalSavedState() {
        let app = launchForScenario("offline-draft")
        let status = app.staticTexts["note.status"]
        XCTAssertTrue(status.waitForExistence(timeout: 8))

        app.buttons["note.save"].tap()

        // Predicate theo trạng thái có ý nghĩa, không sleep 2s.
        let expected = NSPredicate(
            format: "label == %@",
            "Đã lưu trên thiết bị"
        )
        let ready = XCTNSPredicateExpectation(
            predicate: expected,
            object: status
        )
        let outcome = XCTWaiter.wait(
            for: [ready], timeout: 8
        )
        XCTAssertEqual(outcome, .completed)
    }
}
~~~

**Yêu cầu phối hợp fixture:** app cần render **note.status** với label đúng trong locale test, còn UI state xuất phát từ kết quả local save. Nếu app có localization khác, dùng expected label theo test locale hoặc state identifier riêng và kiểm localization độc lập. Đừng dùng predicate label rỗng/tùy ý khiến test luôn pass.

### 13.1. Tránh sleep và polling không giới hạn

~~~swift
// Không nên:
// sleep(5)
// XCTAssertTrue(app.staticTexts["note.saved"].exists)

// Nên:
// XCTAssertTrue(
//     app.staticTexts["note.saved"].waitForExistence(timeout: 8)
// )
~~~

Chờ **điều kiện cụ thể** giúp test hoàn thành sớm khi app đáp ứng và thất bại rõ khi không đáp ứng. Timeout vẫn cần hữu hạn; không tăng đến 120 giây để che một deadlock. Nếu retry network/animations vốn nondeterministic, cố định input và dùng **fake event/barrier** rồi chờ output, không phụ thuộc internet thật.

### 13.2. Exists, isHittable và isEnabled khác nhau

**exists** trả có trong hierarchy; **isHittable** cho biết XCTest xác định được hit point; **isEnabled** phản ánh trạng thái enabled. Một nút có thể tồn tại, enabled nhưng bị modal che; không assert chỉ một thuộc tính rồi kết luận có thể tap. Chọn thuộc tính phù hợp acceptance criterion.

### 13.3. Alert hệ điều hành có thể là interruption

Nếu system alert xuất hiện ngoài dự kiến và **chặn luồng chính**, có thể đăng ký **UI interruption monitor**. Tuy nhiên theo Apple, monitor thường chỉ được thử khi một interaction đang bị interruption chặn; **không dùng monitor cho alert chính là bước expected của testcase**. Với camera permission test chủ đích, cần điều khiển alert theo test plan và trạng thái quyền xác định.

## 14. Page object giúp giảm lặp nhưng không che assertions

Page object nên gom **locators và hành động theo ý nghĩa người dùng**, không chứa backend logic hoặc tự silently retry trên lỗi.

~~~swift
import XCTest

@MainActor
struct NoteEditorScreen {
    let app: XCUIApplication

    var title: XCUIElement {
        app.textFields["note.title"]
    }
    var body: XCUIElement {
        app.textViews["note.body"]
    }
    var save: XCUIElement {
        app.buttons["note.save"]
    }
    var titleError: XCUIElement {
        app.staticTexts["note.validation.title"]
    }

    func enterTitle(_ value: String) {
        title.tap()
        title.typeText(value)
    }

    func enterBody(_ value: String) {
        body.tap()
        body.typeText(value)
    }

    func tapSave() {
        save.tap()
    }
}
~~~

Sử dụng:

~~~swift
import XCTest

final class NoteFormPageObjectTests: XCTestCase {
    @MainActor
    func testValidationUsingScreenObject() {
        let app = launchForScenario("clean-account")
        let editor = NoteEditorScreen(app: app)

        XCTAssertTrue(editor.title.waitForExistence(timeout: 8))
        editor.tapSave()
        XCTAssertTrue(editor.titleError.waitForExistence(timeout: 5))
    }
}
~~~

### 14.1. Page object không được “sửa app giúp test”

Tránh helper kiểu **tapSaveUntilSuccess()** âm thầm bấm 10 lần, đổi user hoặc reset DB giữa chừng. Nó khiến bug double-submit bị che. Test phải nhìn thấy nếu lần tap đầu thất bại, và helper nên chỉ làm **một hành động rõ ràng**.

### 14.2. Không đặt snapshot toàn hierarchy làm locator chính

XCUITest có **debugDescription** hữu ích để chẩn đoán khi truy vấn sai. Nhưng string debugDescription không phải API contract ổn định; đừng parse position và parent levels để tìm nút thứ hai. Review identifier trong app source và kiểm view hierarchy ở test runner.

## 15. Kiểm bàn phím, focus và thao tác nhập liệu

iOS có keyboard/autofill/IME và layout thay đổi theo thiết bị, orientation và Dynamic Type. Một form chạy đúng ở font thường có thể bị keyboard che nút Lưu ở cỡ chữ lớn. XCUITest cần kiểm **hành động user thực hiện được**: trường có thể được focus, nhập Unicode, đi tới nút chính, lỗi được giải thích và có đường sửa.

### 15.1. Bốn trường hợp đại diện

| Trường hợp | Hành động | Oracle |
|---|---|---|
| Tiêu đề bình thường | Gõ “Kiểm tra van A” | Field chứa đúng chuỗi, không mất dấu. |
| Tiêu đề rỗng | Không gõ gì, nhấn Lưu | Thông báo lỗi, không persist. |
| Dán nội dung dài | Nhập multiline trong TextEditor | Không vỡ layout; save/reopen giữ nội dung. |
| Bàn phím che hành động | Focus body, thử đưa nút Lưu vào vùng tương tác | Có đường scroll/dismiss keyboard để nhấn. |

### 15.2. Tránh phụ thuộc một mô hình bàn phím cố định

**tap()** trên save button có thể tự scroll hoặc bị chặn tùy layout; nếu nút không hittable, điều tra UI scroll behavior và keyboard avoidance thật. Đừng giải quyết bằng coordinate hoặc bằng cách tắt keyboard trong test để che lỗi sản phẩm. Với cả SwiftUI và UIKit, test nên xác nhận flow dùng được khi cỡ chữ/locale thay đổi.

### 15.3. Accessibility focus khác keyboard focus

TextField đang có bàn phím không đồng nghĩa VoiceOver focus đang ở field đó. **Focus order** của screen reader phải được đánh giá riêng, nhất là sau khi validation error xuất hiện. Một label lỗi màu đỏ không tự được VoiceOver thông báo.

## 16. Permission camera: test logic fallback và test OS dialog riêng

UIR-05 yêu cầu: người dùng đã nhập title/body, nhấn **Đính kèm ảnh**, chọn từ chối quyền camera, app **không crash, không mất draft và vẫn cho nhập chữ**. Có **hai cấp bằng chứng khác nhau**:

1. **Fixture-level UI test:** fake permission service trả **Denied** để kiểm view/controller/SwiftUI state trên mọi CI run.
2. **System permission test:** quyền camera chưa được quyết định, user thấy **hộp thoại do iOS quản lý**, chọn từ chối và quan sát app thật trên simulator/device.

### 16.1. Test fixture-level deterministic

~~~swift
import XCTest

final class CameraFallbackUITests: XCTestCase {
    @MainActor
    func testDeniedCameraKeepsTextDraft() {
        let app = launchForScenario("camera-denied")

        let title = app.textFields["note.title"]
        XCTAssertTrue(title.waitForExistence(timeout: 8))
        title.tap()
        title.typeText("Kiểm tra van A")

        app.buttons["note.attach.camera"].tap()

        XCTAssertTrue(
            app.staticTexts["note.camera.denied"]
                .waitForExistence(timeout: 5)
        )
        XCTAssertTrue(title.exists)
        XCTAssertEqual(
            title.value as? String,
            "Kiểm tra van A",
            "Từ chối camera không được xóa form"
        )
        XCTAssertTrue(app.buttons["note.save"].exists)
    }
}
~~~

**Code là test cho nhánh fake permission**. Để hoàn tất UIR-05, phải bổ sung test **system grant/deny** hoặc ghi manual/device evidence, kiểm body còn nguyên và app không crash. Việc test fake PASS **không chứng minh** app yêu cầu đúng quyền camera hoặc xử lý chính xác callback của AVFoundation/UIImagePickerController.

### 16.2. Kiểm hộp thoại quyền iOS thật

Quy trình kiểm có kiểm soát:

1. Reset permission state của **bundle ID test** trên simulator/thiết bị thử theo công cụ Xcode/simctl hoặc reset fixture test device, ghi rõ cách làm.
2. Khởi chạy app mới và nhập dữ liệu trước khi nhấn Camera.
3. Nhấn **note.attach.camera** và chờ system authorization UI có thể quan sát.
4. Chọn **Don't Allow/Từ chối** tùy locale, không tự động nhấn Approve.
5. Assert app vẫn hoạt động, dữ liệu còn và có lối hướng dẫn bật quyền trong Settings nếu cần.
6. Chạy nhánh **Allowed** độc lập, không dùng cùng simulator state chưa reset.

### 16.3. Không giả mọi alert đều thuộc app

System permission dialog có thể thuộc **SpringBoard/system process**, không phải một SwiftUI Alert do app tạo. XCUITest có thể dùng proxy **XCUIApplication(bundleIdentifier: "com.apple.springboard")** và query alert nếu cần, nhưng **hierarchy và label phụ thuộc iOS version/locale**. Cần quan sát thật trong test environment, không hardcode “Allow” mà không cố định ngôn ngữ và kiểm dialog xuất hiện.

### 16.4. UI interruption monitor chỉ cho alert ngoài luồng

Apple khuyến nghị **addUIInterruptionMonitor(withDescription:handler:)** khi một modal **không mong đợi** chặn các interactions cần thiết. Khi **chủ đích kiểm màn permission**, alert là **đối tượng test**, không nên dùng monitor tự dismiss khiến kết quả mất ý nghĩa. Monitor cũng không nhất thiết được gọi ngay lúc alert xuất hiện; XCTest kiểm monitor khi một interaction bị chặn.

~~~swift
import XCTest

final class UnrelatedInterruptionUITests: XCTestCase {
    @MainActor
    func testWorkflowWhenUnrelatedAlertAppears() {
        let app = launchForScenario("clean-account")
        let token = addUIInterruptionMonitor(
            withDescription: "Unexpected system notice"
        ) { alert in
            // Chỉ xử lý alert được test policy cho phép.
            let dismiss = alert.buttons["Dismiss"]
            guard dismiss.exists else { return false }
            dismiss.tap()
            return true
        }
        defer { removeUIInterruptionMonitor(token) }

        // Khi interaction bị alert ngăn, XCTest mới có thể
        // thử interruption monitor. Đoạn dưới chỉ là điểm gọi.
        XCTAssertTrue(
            app.textFields["note.title"]
                .waitForExistence(timeout: 8)
        )
    }
}
~~~

**Đây chỉ là skeleton minh họa monitor**, không cố ý kích hoạt alert; một lần PASS của nó **không chứng minh monitor được gọi**. Muốn test handling phải dựng/nhận được interruption và assert nó được xử lý. Xác định button “Dismiss” theo locale/environment test, và tránh đóng bất kỳ modal quan trọng nào một cách mù quáng.

## 17. Offline UI: phân biệt nội dung local với network refresh

Trong FieldNotes, **UIR-03** nói bản nháp phải lưu ở local DB khi offline. XCUITest có thể dùng một **NetworkTransport fake** để tạo điều kiện offline xác định, nhưng cần **file-backed database thật** hoặc integration assertion để chứng minh dữ liệu đã ghi.

~~~mermaid
sequenceDiagram
    participant Test as XCUITest
    participant UI as NoteEditor UI
    participant Repo as NoteRepository
    participant DB as Local persistent DB
    participant API as Fake/real test API
    Test->>UI: Nhập NOTE-101, bấm Lưu
    UI->>Repo: save draft
    Repo->>DB: COMMIT NOTE-101
    DB-->>Repo: Success
    Repo-->>UI: Saved locally
    UI-->>Test: note.status = "Đã lưu trên thiết bị"
    Note over API: Offline / unavailable
    Test->>UI: Chuyển màn, mở lại note
    UI->>Repo: Observe local note
    Repo->>DB: Read NOTE-101
    DB-->>UI: Title/body vẫn nguyên
~~~

### 17.1. Hai assertions phải tách

**UI assertion:** có status **“Đã lưu trên thiết bị”**, list/chi tiết hiển thị nội dung. **Persistence assertion:** sau COMMIT, truy vấn local DB thấy một bản NOTE-101 với title/body đúng. Một fake repo trong RAM có thể cho UI PASS nhưng dữ liệu sẽ mất khi process chết; điều này vi phạm UIR-08.

### 17.2. Mạng mất có nhiều kiểu

| Failure mode | Ví dụ | Cách mô phỏng |
|---|---|---|
| Không có kết nối | Offline trước khi mở form | Test transport trả Offline có kiểm soát. |
| DNS failure | Host lookup fail | Fake DNS/network layer test. |
| Timeout trước server COMMIT | Không chắc API nhận request | Inject failure trước server transaction. |
| HTTP response mất sau COMMIT | Server đã tạo resource, client chưa nhận ACK | Integration fault barrier sau COMMIT. |
| 503 có response | Backend tạm không sẵn sàng | Mock HTTP 503 với Retry-After policy. |
| Kết nối đổi Wi-Fi/cellular | Network path changes | Device/system test riêng. |

**Đừng gộp tất cả thành một cờ offline** trong báo cáo nếu yêu cầu thực sự phân biệt retry và idempotency. XCUITest kiểm phản hồi người dùng; backend integration kiểm transaction và side effects.

## 18. Process relaunch và kiểm dữ liệu qua app lifecycle

UIR-08 cần test **đã COMMIT local draft → terminate process → launch lại mà không reset dữ liệu → đọc cùng NOTE-101**.

~~~swift
import XCTest

final class DraftRelaunchUITests: XCTestCase {
    @MainActor
    func testCommittedDraftSurvivesRelaunch() {
        let app = launchForScenario(
            "offline-draft", reset: true
        )

        // Fixture setup phải có NOTE-101 vừa được save thật,
        // hoặc test tự nhập/lưu rồi đợi DB commit.
        XCTAssertTrue(
            app.staticTexts["note.saved"]
                .waitForExistence(timeout: 8)
        )
        app.terminate()

        // Tuyệt đối không reset local DB trong lần launch thứ hai.
        app.launchArguments = ["-ui-testing"]
        app.launch()

        let note = app.cells["note.cell.NOTE-101"]
        XCTAssertTrue(
            note.waitForExistence(timeout: 10),
            "Draft đã commit phải còn sau relaunch"
        )
    }
}
~~~

**Ví dụ cần gắn fixture chuẩn:** nếu kịch bản offline-draft chỉ tạo note trong RAM hoặc chỉ đặt marker Saved, test có thể không đo thật. Setup nên **kiểm DB đã commit trước terminate** bằng test-aware query/seed chính thức, và app list phải gắn identifier cho NOTE-101. Đây là smoke **terminate/relaunch do test runner**, không tự chứng minh mọi kiểu kill OS hoặc backup/restore.

### 18.1. Terminate do UI test khác force quit/swipe và OS kill

**XCUIApplication.terminate()** yêu cầu kết thúc app dưới kiểm soát test runner. **Force quit bằng người dùng, memory pressure, suspend và background task expiration** có semantics khác nhau. Khi UIR-08 chủ yếu kiểm file persistence, terminate/relaunch là một phép hợp lý; nếu requirement nhắc background delivery sau OS kill, phải có device scenario riêng.

### 18.2. Một ứng dụng iOS có nhiều scene

Trên iPadOS hoặc môi trường multiwindow, người dùng có thể mở nhiều scene. XCUITest cần biết màn/scene nào thuộc app state đang test, tránh giả process state là một view duy nhất. Nếu app có scene restoration, kiểm **tài nguyên và quyền hiện hành** khi scene hồi phục, không chỉ gọi app.launch rồi so một label cũ.

### 18.3. Dữ liệu sau relaunch phải thuộc đúng user

Một draft đã commit của USER-A không được tự xuất hiện khi USER-B login sau relaunch. Test persistence không đồng nghĩa test owner isolation; UIR-04 và UIR-08 bổ sung cho nhau. Không để helper relaunch tự đăng nhập A nếu testcase đang kiểm hành trình A→B.

## 19. Điều hướng và back stack theo trạng thái thật

Một UI test giao diện không chỉ kiểm “button đã nhấn” mà cần kiểm **màn đúng** và **Back behavior**. Với NOTE-102 đã COMPLETED:

~~~text
Notification (displayed ACTIVE rev=5)
    → app launched / route parsed
    → auth USER-A
    → backend/local verified current state = COMPLETED rev=8
    → Completed read-only detail
    → Back to note list
~~~

### 19.1. Hai tầng bảo vệ của notification route

**XCTest unit** kiểm route resolver phân biệt ACTIVE/COMPLETED/Forbidden/NotFound. **XCUITest** kiểm màn read-only và không có Resume cho fixture completed. **Device integration** kiểm notification thực đến qua UNUserNotificationCenterDelegate/cold launch/scene restoration. Test dùng launch argument để đi thẳng màn Completed chỉ chứng minh route/UI, **không chứng minh OS đã giao tap event thật**.

### 19.2. Nút Resume không hiện vẫn chưa đủ cho server

Một UI có thể ẩn nút nhưng một background callback cũ vẫn gọi mutation. Với UIR-06, backend cần **conditional mutation state/version/permission**; UI test assert không thể thao tác qua màn, unit/integration assert **số POST Resume=0** trong luồng mở cũ. Không cho test injection tự sửa server thành ACTIVE để “đi được màn”.

### 19.3. Back trong SwiftUI NavigationStack và UIKit

SwiftUI NavigationStack/NavigationPath hay UIKit UINavigationController có cách điều hướng khác nhau, nhưng yêu cầu UX giống nhau: chạm thông báo cũ vào đúng chi tiết, Back về danh sách/hành trình hợp lý, không bị kẹt tại editor bị khóa. XCUITest dùng accessibility identifiers thay vì kiểm trực tiếp đối tượng NavigationPath (đó là implementation detail).

## 20. Account switch và race response đến muộn

Kịch bản UIR-04:

~~~text
1. USER-A login, NOTE-101 thuộc A.
2. Bắt đầu fetch NOTE-101 dưới session A, giữ response tại test gate.
3. A logout; USER-B login trên cùng thiết bị.
4. Thả response của A khi app đã hiện phiên B.
5. UI/cache B không hiển thị NOTE-101; API B không đọc được note A.
~~~

**Session identity phải gồm owner và generation**, không chỉ userId. Nếu A logout rồi lại login, response từ lần đăng nhập cũ cũng có thể không còn hợp lệ. Test cần kiểm **sau await trước khi commit UI state**, không tin callback có vẻ đến từ mạng đáng tin.

### 20.1. Hai cấp test bổ sung

- **Unit/integration XCTest:** fake HTTP gate trả response A sau khi auth đổi B; repository/view model phải bỏ kết quả stale và không ghi cache B.
- **XCUITest:** UI thực đi qua logout/login, nhìn danh sách/chi tiết và xác nhận NOTE-101 không hiện dưới B; nếu có deep link A, hiển thị Forbidden/Not available.

### 20.2. Không gửi hai account dùng chung một local DB không phân vùng

Khi test setup trùng backend/máy, cần reset đúng **owner-scoped records**, không dùng danh sách global không kiểm user. Nếu test đăng nhập B mà thấy NOTE-101, phân biệt bug UI cache, repository owner filter hay backend authorization bằng **log đã che thông tin nhạy cảm**.

### 20.3. Negative control

Tạm bỏ owner guard trong fake branch: unit test phải FAIL. Cho XCUITest assert **không có dòng note.cell.NOTE-101** và màn không hiển thị nội dung A. Nếu test chỉ nhìn tên USER-B ở header, nó có thể PASS dù dữ liệu A bị lộ ở danh sách.

## 21. Accessibility: XCT assertions hỗ trợ nhưng không thay VoiceOver thật

UIR-07 cần cả **metadata và trải nghiệm**. Dữ liệu accessibility thường gồm **label, value, hint, traits, identifier, focus order**. Một nút icon máy ảnh chỉ có biểu tượng mà không có label thích hợp sẽ khó sử dụng với VoiceOver.

~~~swift
import SwiftUI

struct CameraAttachButton: View {
    let onTap: () -> Void

    var body: some View {
        Button(action: onTap) {
            Image(systemName: "camera")
        }
        .accessibilityIdentifier("note.attach.camera")
        .accessibilityLabel("Đính kèm ảnh")
        .accessibilityHint("Mở chức năng chụp hoặc chọn ảnh")
    }
}
~~~

### 21.1. XCUITest xác minh label và khả năng chạm

~~~swift
import XCTest

final class AccessibilityMetadataUITests: XCTestCase {
    @MainActor
    func testSaveButtonHasUsableAccessibilityLabel() {
        let app = launchForScenario("clean-account")
        let save = app.buttons["note.save"]
        XCTAssertTrue(save.waitForExistence(timeout: 8))
        XCTAssertFalse(save.label.trimmingCharacters(
            in: .whitespacesAndNewlines
        ).isEmpty)
        XCTAssertTrue(save.isEnabled)
    }
}
~~~

**Một label không rỗng có thể vẫn rất kém**, ví dụ “Button 1”. Người review phải đánh giá label theo chức năng và ngữ cảnh. Metadata automation là kiểm tra cơ bản; **VoiceOver walkthrough** trên thiết bị/simulator phù hợp nên kiểm nhịp đọc, focus order, heading grouping, keyboard/gesture và khả năng hoàn thành tác vụ.

### 21.2. AccessibilityIdentifier không dành để hiển thị cho người dùng

**note.save** là tên locator, không nên để VoiceOver đọc chính chuỗi kỹ thuật này nếu app không có label hữu ích. Ngược lại, thay label “Lưu ghi chú” thành “Save” khi locale vi-VN không phải lỗi locator; đó là lỗi localization/accessibility riêng cần test.

### 21.3. Dynamic Type, bold text và Reduce Motion

Test plan có thể kiểm nhiều content sizes và locales, nhưng cần test thiết bị/visual review để thấy truncation, clipping, hit target, màu tương phản và animation không thích nghi. XCUITest có thể assert phần tử chính vẫn hiện/hittable và thao tác hoàn thành, không chỉ so pixel snapshot.

## 22. Bản địa hóa, cỡ chữ và định hướng thiết bị

**FieldNotes** có người dùng tiếng Việt và tiếng Anh. Nếu XCUITest tìm nút **Save** bằng label cố định, test dễ thất bại ở **Lưu** dù app không lỗi. Ngược lại, nếu chỉ tìm bằng identifier, bạn có thể bỏ qua lỗi label sai tiếng hoặc thiếu VoiceOver description.

### 22.1. Hai loại assertion cần tách

| Mục tiêu | Cách kiểm |
|---|---|
| Test thao tác không lệ thuộc ngôn ngữ | Identifier **note.save** ổn định. |
| Kiểm bản địa hóa tiếng Việt | Label hiển thị “Lưu”/“Lưu ghi chú” theo resource đúng. |
| Kiểm English | Label/validation text theo en-US locale. |
| Kiểm bàn phím/hint | Keyboard type/capitalization và accessibility hint phù hợp. |
| Kiểm Dynamic Type | Trường/CTA vẫn sử dụng được, không clipping quan trọng. |
| Kiểm landscape/iPad | Navigation và form hợp kích thước/multiwindow. |

### 22.2. Cấu hình trong Xcode Test Plan

Test plan cho phép cấu hình **App Language, App Region, launch arguments, environment variables và destination** phù hợp. Tạo các cấu hình như **vi-VN-smoke**, **en-US-smoke** và **large-text-accessibility** khi dự án có năng lực test. Không cần chạy mọi test trên toàn bộ ma trận mỗi commit; một vài high-risk workflows chạy ở nhiều cấu hình, còn UI core flow chạy thường xuyên.

### 22.3. Không đánh đồng snapshot pixel với accessibility

Một screenshot diff không bắt được nút chỉ có tên kỹ thuật khi VoiceOver đọc. Một semantic label test cũng không bắt đầy đủ overlap/truncation trên iPhone nhỏ. Kết hợp **visual checks có điều kiện**, **XCUIElement properties** và **VoiceOver manual/device test** theo độ rủi ro.

## 23. Loading, Empty, Error và Retry: những màn dễ bỏ sót

Một luồng người dùng thường có nhiều kết quả, không chỉ **Content**:

~~~mermaid
stateDiagram-v2
    [*] --> Loading
    Loading --> Content: Data available
    Loading --> Empty: Successfully loaded zero records
    Loading --> Error: Request failed; no verified cache
    Loading --> OfflineCached: Local data available
    Error --> Loading: User retries
    OfflineCached --> Content: Refresh committed
    Content --> Error: Action-level error (not delete content)
~~~

### 23.1. Fixture có state điều khiển được

| Scenario | App state mong đợi | Oracle UI |
|---|---|---|
| **loading** | Chờ fake server barrier | Loading indicator đúng, không nhấn double-submit. |
| **empty** | API thành công trả zero notes | Empty message đúng, có action tạo note. |
| **api-503** | API 503 | Error message, nút Thử lại; không báo 0 notes. |
| **offline-cached** | Không mạng, local có NOTE-101 | Content + nhãn offline, không xóa cache. |
| **retry-success** | 503 trước, 200 sau | Từ Error sang Content, không duplicate note. |

### 23.2. Khi kiểm retry, đừng chờ một server thật ngẫu nhiên

Thay vì trông vào staging API có lúc trả 503, tạo **fake transport** được kiểm soát với sequence **first call=503, second call=200** hoặc một **gate** giữ response cho đến khi test kiểm xong Loading. Khi UI test cần chứng minh HTTP contract của backend, dùng integration test với server riêng; không để CI UI tests gửi request ngoài không kiểm soát.

### 23.3. Lỗi và Empty có nghĩa khác nhau

**Empty** là truy vấn thành công nhưng không có nội dung; **Error** là không xác định kết quả do lỗi. Một app trả màn **“Chưa có ghi chú”** khi backend timeout có thể khiến user nghĩ dữ liệu mất. XCUITest cần assert các message/state khác nhau; một unit reducer test nên chứng minh transition.

### 23.4. Cách chờ Loading biến mất

Một số SDK XCUITest có **waitForNonExistence(timeout:)** để đợi spinner biến mất. Nếu deployment/toolchain không có API này, dùng predicate expectation cho exists=false. Nhưng **spinner biến mất không chứng minh data đã được tải thành công**; phải assert Content/Error/Empty target sau đó.

## 24. Thu screenshot và XCTAttachment đúng thời điểm

Khi test FAIL, developer cần biết **đang ở màn nào**, element có tồn tại/hittable không, trạng thái permission/network ra sao và app đã nhận input gì. **XCTAttachment** lưu dữ liệu test trong **result bundle**, có thể kèm screenshot nhưng phải tuân thủ privacy.

~~~swift
import XCTest

final class EvidenceCaptureUITests: XCTestCase {
    @MainActor
    func testTakeScreenshotAfterStateIsReady() {
        let app = launchForScenario("clean-account")
        XCTAssertTrue(
            app.textFields["note.title"]
                .waitForExistence(timeout: 8)
        )

        let attachment = XCTAttachment(
            screenshot: app.screenshot()
        )
        attachment.name = "T02-editor-ready"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
~~~

### 24.1. Screenshot không có nghĩa là kết quả PASS

Một ảnh chỉ cho thấy nội dung hiển thị. Nếu test UIR-03 yêu cầu **dữ liệu đã commit**, cần thêm file-backed DB assertion hoặc server test API; screenshot **“Đã lưu”** chỉ là một dấu hiệu UI. Nếu test UIR-04 yêu cầu **không lộ dữ liệu A cho B**, ảnh chụp màn danh sách có thể hỗ trợ, nhưng phải kiểm thêm repository/backend scope.

### 24.2. Attachment lifetime

Theo XCTest, attachment có thể bị loại khi test PASS để tiết kiệm dung lượng theo thiết lập scheme. **.keepAlways** giữ artifact ngay cả khi test pass, phù hợp cho các flow cần evidence review; không nên bật cho mọi screenshot/runner logs nếu chi phí quá cao. Policy evidence cần xác định trường hợp **failure-only** và **always-retained**.

### 24.3. Thời điểm chụp phải có ý nghĩa

Chụp **sau khi state cần assert xuất hiện**, không chụp ngay khi app launch rồi tình cờ bắt Loading. Nếu cần phân tích race, thu **ảnh trước thao tác, sau thao tác, trace id và event timeline**; mỗi artifact ghi run/test/build context. Ảnh từ simulator không tự chứng minh cùng hành vi trên thiết bị vật lý.

## 25. Privacy trong evidence và UI test data

XCUITest có thể ghi **màn login, email, ảnh người dùng, note content và notification text**. Không dùng tài khoản thật hoặc dữ liệu khách hàng khi có thể dùng dữ liệu tổng hợp. Nếu fixture được seed từ dữ liệu production, phải xử lý de-identification với quy trình được duyệt, không chỉ thay tên hiển thị.

| Dữ liệu | Nguy cơ | Hướng xử lý |
|---|---|---|
| Access token trong app logs | Rò quyền truy cập API | Không log; mask/redact, rotate theo incident policy. |
| Email/địa chỉ khách thật trên screenshot | Lộ PII trong CI artifacts | Dùng synthetic fixture, redaction trước upload. |
| Tọa độ GPS chính xác | Lộ vị trí | Giảm độ chính xác hoặc dùng test location khi đủ. |
| Ảnh camera thật | Lộ nội dung riêng tư | Test image giả, không dùng ảnh khách. |
| URL chứa query token | Token tồn tại ở log/report | Không đưa token vào deep links; dùng ID mờ. |
| Stack trace kèm request body | Có thể chứa nội dung ghi chú | Structured logging có whitelist, không dump toàn payload. |

### 25.1. Hash phải tính sau redaction

Nếu lưu **EVD-RC03-T10.png** đã che dữ liệu nhạy cảm, tính **SHA-256 của đúng file này** sau khi che. Hash tính trên ảnh thô không xác minh bytes của ảnh redacted; nếu chính sách cho giữ bản gốc hạn chế, hai bản cần metadata/hash và quyền truy cập riêng.

### 25.2. Evidence URI phải thật và kiểm tra được

Một ID **EVD-...** trong registry chưa có nghĩa artifact tồn tại. Uploader/CI cần trả về storage URI có thể truy cập với quyền được cấp, checksum và retention. Khi upload lỗi, đánh dấu **EVIDENCE_MISSING/UPLOAD_FAILED**, không tự sinh đường dẫn để làm dashboard xanh.

## 26. Xcode Test Plan: chạy đúng nhóm thử nghiệm theo rủi ro

Một kế hoạch chia tầng:

| Test plan | Khi chạy | Bao gồm | Chưa thay cho |
|---|---|---|---|
| **UnitFast** | Mỗi commit/PR | Validation, reducers, pure route logic | iOS UI gestures và OS permission. |
| **UISmoke** | PR quan trọng/CI định kỳ | Launch, create, validate, save, logout | Toàn bộ error/restore/device matrix. |
| **UIRelease** | Release candidate | All required T02/T04/.../T16, localization, error/offline | Backend DB verification nếu chỉ UI. |
| **DevicePermissions** | Release và khi đổi SDK/privacy | Camera deny/grant, notifications, Settings transitions | Unit validation. |
| **Accessibility** | Major UI changes/release | Labels, focus, VoiceOver task walkthrough | Tự động hóa visual screenshot thuần. |
| **PersistenceRecovery** | DB migrations/offline changes | Terminate/relaunch, file DB, account switch | Backup/restore mọi thiết bị nếu chưa test. |

### 26.1. Không ép tất cả test chạy song song

Hai UI suites cùng dùng một user/DB/fixture có thể làm bẩn nhau. Có thể chạy trên nhiều simulator **nếu mỗi worker có namespace độc lập**, test account riêng và server stub cục bộ; nếu không, chạy tuần tự cho nhóm tạo/sửa data. Một test fail do môi trường tranh chấp không được chấp nhận như bằng chứng product defect trước triage.

### 26.2. Cấu hình ngôn ngữ và vùng

Nếu cần xác minh text tiếng Việt, đặt App Language/Region trong **test plan**; nếu không, test nên dùng identifiers ổn định. Không hardcode thao tác hộp thoại OS tiếng Anh trong suite vi-VN. Permission dialogs và keyboard UI có thể thay theo OS; ghi locale thiết bị cùng evidence.

### 26.3. Đánh giá rủi ro trước khi bỏ test

Một unit test chậm có thể được tối ưu hoặc tách; một XCUITest bị flaky cần điều tra. **Không quarantine** test duy nhất bảo vệ UIR-04 Critical rồi mặc định cho release PASS. Nếu có waiver, phải ghi owner, lý do, thời hạn và coverage thay thế.

## 27. Chạy Xcode UI tests qua command line trên macOS

**Ví dụ lệnh**, chỉ chạy trên máy Mac có Xcode, project/scheme và Simulator destination phù hợp. Trong bài này **không chạy Xcode** và không giả định môi trường Windows có thể build iOS app.

~~~bash
# Tại thư mục chứa project thật trên macOS:
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  -resultBundlePath './Artifacts/FieldNotes-UI-RC03.xcresult'
~~~

### 27.1. Chạy một testcase đang sửa

~~~bash
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,name=iPhone 16' \
  -only-testing:FieldNotesUITests/NoteValidationUITests/testEmptyTitleShowsErrorWithoutSaving \
  -resultBundlePath './Artifacts/Validation-Rerun-01.xcresult'
~~~

**Đường dẫn bundle phải chưa tồn tại hoặc được xử lý theo quy tắc Xcode trước khi chạy**. Trong CI, tạo một path riêng cho mỗi run/attempt, không ghi đè evidence của RC trước. Lệnh sẽ fail nếu scheme/target/simulator khác dự án, hoặc provisioning/build settings chưa đúng; thay thông số theo máy thực.

### 27.2. Build-for-testing và test-without-building

Khi CI muốn build một lần rồi test trên các destinations tương thích, có thể dùng **xcodebuild build-for-testing** và **test-without-building** với **DerivedData/test products** cùng cấu hình. Không dùng một .xctestrun từ build khác hoặc UI target không khớp app binary; test results phải gắn đúng artifact.

### 27.3. Ghi rõ failure khác test chưa được thực thi

Nếu xcodebuild **không build được** do Xcode scheme/signing, đó là **build/test infrastructure blocker**, không phải FAIL của T04 behavior. Nếu test bắt đầu và một assertion sai, ghi **FAIL**. Nếu test không được chọn do filter/test plan, ghi **NOT_RUN/SKIPPED theo policy**, không tự cộng PASS.

## 28. Đọc .xcresult và bảo toàn lịch sử thử nghiệm

Xcode tạo **Xcode Test Results bundle (.xcresult)** gồm test outcomes, issues và có thể có attachments. Dùng Test navigator/Xcode Organizer hoặc **xcresulttool** thích hợp với phiên bản Xcode để xuất summary/attachments cho CI.

~~~bash
# Ví dụ công cụ của Xcode hiện đại; kiểm help theo phiên bản cài:
xcrun xcresulttool get test-results summary \
  --path './Artifacts/FieldNotes-UI-RC03.xcresult'
~~~

### 28.1. Một result bundle không phải một requirement đã được chứng minh

CI cần map **test method → stable test case ID → UIR requirement** và kiểm **build identity, OS destination, environment/fixture**. Một method tên **testCreateNote** có thể chạy 3 attempts; đó là **3 RUN records**, không phải 3 requirements.

### 28.2. Result bundle và attachments

Với T10 FAIL, nên giữ **crash/issue, screenshot UI trước/sau denial, OS/permission state và app logs đã redacted**. Với T04 FAIL, giữ **error label hiện sai/không xuất hiện** và spy/db assertion cho saveCallCount. Không công bố evidence tồn tại nếu uploader chưa kiểm đường dẫn thật và khả năng truy xuất.

### 28.3. Traceability xuyên các lần chạy

~~~text
UIR-02 "Không lưu tiêu đề rỗng"
  → T03 XCTest validation, PASS
  → T04 XCUITest validation wiring, FAIL
      → RUN-RC03-T04 on IOS-2.4.0-137
      → EVD-RC03-T04 (fixture reference, not real file)
      → DEF-IOS-21 (fixture defect)
  → Fix on RC-04
      → RUN-RC04-T04, new evidence
  → RUN-RC03-T04 remains FAIL
~~~

Test pass trên RC-04 **không làm thay đổi lịch sử RC-03**. Một người release cần truy vấn đúng baseline; không chọn “latest PASS anywhere” để kết luận bản build đang phát hành.

## 29. Kiểm flaky: chờ đúng trạng thái, giữ lịch sử FAIL

| Hiện tượng | Nguyên nhân thường gặp | Khắc phục đúng |
|---|---|---|
| Test thỉnh thoảng không thấy nút | View chưa render, navigation/animation | Wait identifier/state, kiểm hierarchy khi fail. |
| Text field không nhận typeText | Keyboard focus, overlay, input method | Tap/focus đúng, ghi simulator/keyboard state. |
| iOS permission alert chỉ hiện một lần | TCC permission state còn từ test trước | Reset permission/clean destination, test riêng. |
| Network call trả muộn | CI network/staging nondeterministic | Fake transport barrier, không sleep ngẫu nhiên. |
| SQLite có record của run trước | App data không reset | Fixture reset đầu run, namespace rõ. |
| Test chạy riêng PASS, suite FAIL | Shared app state/backend DB | Isolation, cleanup và ordering-independent setup. |
| VoiceOver label thay giữa locale | Hardcode localized label | Stable identifier, localization assertion theo profile. |
| Screenshot diff thay do status bar/keyboard | System chrome/scale/animation | Mask chỗ biến động có kiểm soát; vẫn review UI thật. |

### 29.1. Retry không phải phương án che lỗi

Một lần T04 FAIL, lần thứ hai PASS trên cùng build có thể là **FLAKY**. Giữ hai attempts và điều tra; không cấu hình “retry tới khi xanh” rồi xóa failure log. Với test Critical (owner isolation, thanh toán, dữ liệu), rủi ro cần quyết định release được ghi rõ.

### 29.2. Đừng tăng timeout đến vô hạn

Một test UI mất 2 giây trên máy tốt nhưng 8 giây khi CI tải nặng không nhất thiết sai. Chọn **timeout hữu hạn** theo hành vi được hứa, theo dõi p95 duration, và thiết kế fixture phản hồi có kiểm soát. Timeout 120 giây có thể che UI bị deadlock; test cần báo đúng state chưa tới.

### 29.3. Một false green nguy hiểm

Nếu XCUITest chỉ assert **note.saved** có xuất hiện, một app gọi callback không await DB cũng PASS dù data mất sau kill. Bổ sung **T15 integration file-backed** và **T16 relaunch UI** để phát hiện false green; đảm bảo triage phân biệt UI label và storage authority.

## 30. Danh mục 16 ca kiểm thử: chọn XCTest hay XCUITest theo nhu cầu

Mỗi yêu cầu được gắn với **một ca cấp thấp và một ca UI**. Mục đích không phải “mỗi yêu cầu chỉ cần hai test” mà là cho người học thấy **trách nhiệm khác nhau của hai tầng**.

| Test ID | UIR | Tầng | Mục tiêu | Oracle chính |
|---|---|---|---|---|
| **T01** | UIR-01 | XCTest unit | Chuẩn hóa title và input hợp lệ | Valid title được chấp nhận, không mất Unicode. |
| **T02** | UIR-01 | XCUITest | Tạo NOTE-101 qua form, nhìn thấy trong danh sách | UI tương tác được; note xuất hiện đúng ID/nội dung. |
| **T03** | UIR-02 | XCTest unit | Tiêu đề rỗng/trắng bị reject | Validator trả invalid, save không được gọi. |
| **T04** | UIR-02 | XCUITest | Nhấn Lưu khi title trống | Error label/focus; 0 saved records. |
| **T05** | UIR-03 | XCTest integration | Repository lưu offline | File DB có NOTE-101 và outbox/state đúng. |
| **T06** | UIR-03 | XCUITest | Lưu offline, trở lại danh sách | Hiển thị local saved/pending-sync, nội dung còn. |
| **T07** | UIR-04 | XCTest unit/integration | Owner/session guard A→B | Response A muộn không vào cache B. |
| **T08** | UIR-04 | XCUITest | A logout, B login, vào danh sách | Không thấy note A hoặc nội dung riêng tư A. |
| **T09** | UIR-05 | XCTest unit | PermissionDenied state reducer | Giữ text input và có fallback state. |
| **T10** | UIR-05 | XCUITest | Deny camera và tiếp tục form | Không crash, title/body còn, save được. |
| **T11** | UIR-06 | XCTest unit | Route resolver với COMPLETED rev8 | Read-only, không Resume. |
| **T12** | UIR-06 | XCUITest/device | Tap notification cũ dẫn vào Completed | OS delivery đúng, read-only và no mutation. |
| **T13** | UIR-07 | XCTest unit/component | Accessibility metadata cho controls | Label/hint/traits được định nghĩa ở các view. |
| **T14** | UIR-07 | XCUITest + manual | User thao tác và đánh giá accessibility | Locators/labels đúng, VoiceOver walkthrough bổ sung. |
| **T15** | UIR-08 | XCTest integration | Draft COMMIT file-backed | Database close/reopen vẫn có một NOTE-101. |
| **T16** | UIR-08 | XCUITest | Lưu, terminate app, relaunch | Note còn một bản sau relaunch không reset. |

### 30.1. T13 không “thần kỳ” phát hiện mọi label lỗi

Unit/component test có thể kiểm view model/accessibility descriptor hoặc render hierarchy theo harness, nhưng **SwiftUI accessibility behavior thực có thể khác**. T14 và VoiceOver evaluation vẫn cần. Không tự ghi “100% accessibility đạt” từ một XCTest kiểm chuỗi label.

### 30.2. T12 có nhiều lớp bằng chứng

Route resolver unit test T11 có thể xác minh NOTE-102 **COMPLETED rev8** không mở editor. T12 cần **nhận entry OS thật hoặc device/simulator scenario**. Nếu lab chưa phát notification, T12 là **BLOCKED**, không thể coi PASS vì đã có test unit route.

### 30.3. Gắn stable testcase ID trong CI

Ví dụ map:

~~~yaml
testCaseId: T04
requirementId: UIR-02
automationId: "FieldNotesUITests/NoteValidationUITests/testEmptyTitleShowsErrorWithoutSaving"
testLevel: XCUITest
requiredForRelease: true
expectedOracle:
  errorIdentifier: note.validation.title
  savedRecordDelta: 0
~~~

Đây là **mẫu mapping**, không phải file mới được tạo trong repo. Nếu automation method đổi tên, cập nhật mapping được review. Test bị mất mapping phải xuất hiện trong **UNMAPPED** report, không bị bỏ qua để dashboard luôn xanh.

## 31. Kết quả chạy giả định RC-03 và bằng chứng

Tất cả T01–T16 cùng suite **UI-SUITE-RC03** với build **IOS-2.4.0-137**. **RUN-RC03-Txx** là ID lần chạy và **EVD-RC03-Txx** là tên record minh họa; chưa có screenshot/log thật. Trạng thái được cố ý tạo có lỗi và gap để học cách đọc dashboard.

| Test | Yêu cầu | Tầng | Run ID | Result | Evidence record | Vấn đề |
|---|---|---|---|---|---|---|
| **T01** | UIR-01 | Unit | RUN-RC03-T01 | **PASS** | EVD-RC03-T01 | — |
| **T02** | UIR-01 | UI | RUN-RC03-T02 | **PASS** | EVD-RC03-T02 | — |
| **T03** | UIR-02 | Unit | RUN-RC03-T03 | **PASS** | EVD-RC03-T03 | — |
| **T04** | UIR-02 | UI | RUN-RC03-T04 | **FAIL** | EVD-RC03-T04 | **DEF-IOS-21** |
| **T05** | UIR-03 | Integration | RUN-RC03-T05 | **PASS** | EVD-RC03-T05 | — |
| **T06** | UIR-03 | UI | RUN-RC03-T06 | **PASS** | EVD-RC03-T06 | — |
| **T07** | UIR-04 | Unit | RUN-RC03-T07 | **PASS** | EVD-RC03-T07 | — |
| **T08** | UIR-04 | UI | RUN-RC03-T08 | **PASS** | EVD-RC03-T08 | — |
| **T09** | UIR-05 | Unit | RUN-RC03-T09 | **PASS** | EVD-RC03-T09 | — |
| **T10** | UIR-05 | UI | RUN-RC03-T10 | **FAIL** | EVD-RC03-T10 | **DEF-IOS-22** |
| **T11** | UIR-06 | Unit | RUN-RC03-T11 | **PASS** | EVD-RC03-T11 | — |
| **T12** | UIR-06 | UI/device | RUN-RC03-T12 | **BLOCKED** | EVD-RC03-T12-BLOCK | **LAB-03** |
| **T13** | UIR-07 | Unit | RUN-RC03-T13 | **PASS** | EVD-RC03-T13 | — |
| **T14** | UIR-07 | UI/manual | RUN-RC03-T14 | **PASS** | EVD-RC03-T14 | — |
| **T15** | UIR-08 | Integration | RUN-RC03-T15 | **PASS** | EVD-RC03-T15 | — |
| **T16** | UIR-08 | UI | RUN-RC03-T16 | **NOT_RUN** | **Không có** | **SCHEDULE-04** |

### 31.1. T14 PASS có giới hạn phạm vi

Trong fixture, T14 PASS nghĩa các **labels, interactions và walkthrough** đã được review theo test charter cụ thể; **không chứng minh mọi nhu cầu accessibility và mọi iOS version đạt**. Báo cáo thật phải nêu **ai đã thử, loại screen reader, thiết bị, cỡ chữ, ngôn ngữ, các bước và evidence**.

### 31.2. Bằng chứng của FAIL cần chứa actual/expected

- **DEF-IOS-21 / T04:** **expected save row delta=0**, actual **1**, màn không hiện lỗi chính xác theo contract. Unit validator T03 vẫn PASS, cho thấy wiring hoặc flow UI còn vấn đề.
- **DEF-IOS-22 / T10:** sau deny camera, editor biến mất và dữ liệu mất; expected editor vẫn hoạt động. Cần crash log/transition trace, không chỉ ghi “test đỏ”.
- **LAB-03 / T12:** simulator/lab không giao được notification test theo setup; evidence chỉ chứng minh blocker, không cho kết luận notification behavior PASS hoặc FAIL.
- **SCHEDULE-04 / T16:** chưa chạy, không có execution evidence. Không tự tạo video/ảnh giả để lấp cột evidence.

### 31.3. Tất cả P/FAIL đều ở đúng build

Nếu tester chạy lại T04 trên **IOS-2.4.0-138**, đó phải là **RUN-RC04-T04** có artifact mới; không sửa RUN-RC03-T04 từ FAIL sang PASS. Kết quả RC-03 dùng để đánh giá đúng **RC-03**, không chọn bừa “lần PASS mới nhất” bất kể build/branch.

## 32. Tính coverage và quyết định phát hành của fixture

| Chỉ số | Công thức | Giá trị |
|---|---|---:|
| Planned cases | T01–T16 | **16** |
| Executed cases | PASS + FAIL = 12 + 2 | **14** |
| Execution coverage | 14/16 | **87,5%** |
| Pass rate among executed | 12/14 | **≈85,7%** |
| Pass rate planned | 12/16 | **75%** |
| Pure unit/integration results | T01,03,05,07,09,11,13,15 | **8/8 PASS = 100%** |
| XCUITest/device executed | 4 PASS + 2 FAIL | **6/8 = 75%** |
| XCUITest pass rate executed | 4/6 | **≈66,7%** |
| Fully verified requirements | UIR-01,03,04,07 đạt cả 2 cases | **4/8 = 50%** |
| High/critical UI gaps | UIR-02/05 FAIL, UIR-06 BLOCKED, UIR-08 NOT_RUN | **4/8 chưa fully verified** |

### 32.1. Vì sao 8/8 unit/integration PASS vẫn chưa đủ?

**T03 validator PASS** nhưng **T04 UI FAIL**; **T09 permission reducer PASS** nhưng **T10 UI FAIL**. Tầng thấp chứng minh logic có thể đúng trong isolation, không chứng minh view gọi đúng/giữ state khi OS callback. **T11 route resolver PASS** nhưng **T12 notification OS BLOCKED** nên chưa có bằng chứng đường giao event thật.

### 32.2. Ví dụ release gate đã định trước

Giả sử policy **UI-GATE-V1** yêu cầu:

1. **UIR-04 Critical** owner isolation có cả unit/UI PASS.
2. Không có defect P0/P1 open ảnh hưởng đường chính.
3. Execution coverage của required tests **≥95%**.
4. Pass rate trên executed required tests **≥95%**.
5. Không có essential UI test BLOCKED/NOT_RUN mà không được risk waiver phù hợp.
6. Critical evidence đúng app/backend build, không có lỗi bảo mật artifact.

**RC-03: NO-GO**, mặc dù UIR-04 Critical đã PASS; **DEF-IOS-21 và DEF-IOS-22 là lỗi P1 mở**, execution chỉ 87,5%, pass among executed 85,7%, T12 BLOCKED và T16 NOT_RUN. Những ngưỡng này **là policy ví dụ**, không phải yêu cầu bắt buộc của Apple.

### 32.3. Không “đếm lại” BLOCKED để tăng execution

Nếu ai đó tính **(PASS + FAIL + BLOCKED)/planned = 15/16 = 93,75%**, họ đã gọi một case **không thực thi được** là executed. Tương tự, tính 12 PASS / 16 planned là **75%**, không phải pass rate trên executed 85,7%; cả hai có ích nếu đặt tên đúng.

### 32.4. Khi nào RC-04 có thể được đề xuất GO?

Sau sửa DEF-IOS-21/22, gỡ LAB-03, chạy T12/T16, **tạo run mới trên binary mới**, đối chiếu regression scope và evidence thật. Nếu giả định **16/16 PASS trên RC-04**, không còn P1, mapping/build/evidence hợp lệ, policy có thể cho đề xuất GO; release owner vẫn phải kiểm signing, môi trường, thiết bị và rủi ro phát hành thực tế. Không kết luận GO chỉ từ con số mà bỏ qua integrity/approvals.

## 33. Ma trận 48 tình huống nghiệm thu iOS UI testing

**E01–E48 là acceptance scenarios để thiết kế/kiểm bổ sung, không phải thêm 48 PASS runs cho RC-03.** Mỗi dòng độc lập, có reset fixture trừ khi một dòng mô tả thứ tự sự kiện. Khi đưa vào test suite thật, liên kết với UIR/TC phù hợp hoặc tạo case mới; đừng tự cộng số lượng này vào **planned=16** của fixture.

| Mã | Input/tình huống | Test level ưu tiên | Expected result / oracle |
|---|---|---|---|
| **E01** | App launch sạch USER-A | XCUITest | Màn khởi tạo có identifier đúng, không crash. |
| **E02** | App launch khi user chưa auth | XCUITest | Login route; không lộ note A. |
| **E03** | App launch trên locale vi-VN | XCUITest/localization | Nút Save hiển thị tiếng Việt; ID không đổi. |
| **E04** | App launch trên en-US | XCUITest/localization | English label đúng, test locator vẫn hoạt động. |
| **E05** | App hiển thị Loading do fake gate | XCUITest | Spinner/label loading trước khi response được thả. |
| **E06** | Fake API 503 rồi retry thành công | Unit + XCUITest | Error → Retry → Content; không giả Empty. |
| **E07** | Tiêu đề **Kiểm tra van A** | XCTest unit | Title hợp lệ, Unicode được giữ. |
| **E08** | Tiêu đề chuỗi trống | Unit + UI | Validation error; no save. |
| **E09** | Tiêu đề chỉ khoảng trắng | XCTest unit | Invalid và không tạo note. |
| **E10** | Nhấn Save khi keyboard đang mở | XCUITest | Nút có thể thao tác/scroll, không bị che. |
| **E11** | TextEditor nhiều dòng/Unicode | UI + integration | Nội dung không mất dấu và được commit đúng. |
| **E12** | Error label chỉ màu đỏ không có text | Accessibility/device | Test/review FAIL; cần thông tin không chỉ dựa màu. |
| **E13** | Lưu NOTE-101 offline | Integration + UI | File DB có note; UI hiện local saved. |
| **E14** | Save callback về trước DB COMMIT | Integration fault | UI không được khẳng định durable save trước commit. |
| **E15** | App đổi màn sau save offline | XCUITest | NOTE-101 có trong list đúng ID. |
| **E16** | App terminate/relaunch không reset | UI + DB integration | NOTE-101 còn chính xác một bản. |
| **E17** | Network timeout nhưng local cache có note | UI + repository | Không báo note biến mất; state offline có nghĩa. |
| **E18** | Retry cùng operation ID sau mất HTTP ACK | Backend integration + UI | Server COUNT=1; UI không có bản trùng. |
| **E19** | USER-A có NOTE-101, B login | Unit + XCUITest | B không thấy note A. |
| **E20** | Request A về muộn sau B login | Unit gated response | Cache/UI B không bị ghi A. |
| **E21** | A logout rồi A login lại generation mới | Unit | Response generation cũ không tự commit. |
| **E22** | B mở deep link note A | API integration + UI | Forbidden/NotFound theo policy, không lộ dữ liệu. |
| **E23** | Local DB dùng chung hai owners | Integration | Query phân vùng, không cross-account leak. |
| **E24** | Fixture reset giữa hai users | Test infrastructure | Không xóa dữ liệu user khác ngoài namespace test. |
| **E25** | Fake permission=Denied | Unit + XCUITest | Form giữ title/body và hiển thị hướng dẫn. |
| **E26** | OS camera permission chưa quyết định | Device/UI | Dialog xuất hiện khi yêu cầu camera hợp lệ. |
| **E27** | User chọn Deny trong OS dialog | Device/XCUITest | Không crash, form vẫn dùng được. |
| **E28** | User cho phép camera | Device/XCUITest | Tính năng khả dụng theo quyền; không skip validation. |
| **E29** | User đổi permission trong Settings rồi return app | Device/UI | App refresh authorization state và fallback đúng. |
| **E30** | Test dùng fake cameraDenied nhưng claim OS coverage | QA review | Evidence bị từ chối nếu thiếu device permission run. |
| **E31** | NOTE-102 COMPLETED rev8, notification ACTIVE rev5 | Unit + UI | Read-only, không Resume. |
| **E32** | App cold start từ notification cũ | Device/UI | Parse route, auth và fetch current status. |
| **E33** | App warm start nhận notification tap | Device/UI | Route đúng, không double navigation. |
| **E34** | Notification thuộc USER-A nhưng B login | Integration + UI | Không lộ nội dung A. |
| **E35** | Lab không phát được notification | QA process | BLOCKED + lab evidence, không PASS. |
| **E36** | Deep link malformed / resource ID lạ | Unit + UI | Safe fallback, không crash hoặc mutate. |
| **E37** | Save button thiếu accessibilityLabel | Unit/UI/device | Accessibility issue dù locator còn tìm thấy. |
| **E38** | TextField và TextEditor có identifier ổn định | XCUITest | Tìm đúng phần tử không phụ thuộc locale. |
| **E39** | VoiceOver duyệt form vi-VN | Manual/device | Nhãn/focus có nghĩa, user hoàn thành task. |
| **E40** | Dynamic Type lớn | Device/visual + UI | Nội dung/nút chính không clipping cản trở. |
| **E41** | iPad multiwindow | Device/UI | Route/state đúng scene, không lộ data khác. |
| **E42** | Keyboard covers submit | UI/device | Có scroll/dismiss hợp lý, save vẫn thao tác được. |
| **E43** | XCUITest FAIL có screenshot | XCTest attachment | Artifact gắn đúng run/build, không tự biến thành PASS. |
| **E44** | EVD ID có URI không tồn tại | CI evidence validator | MISSING_EVIDENCE, không công bố đã kiểm chứng. |
| **E45** | Raw token lọt vào screenshot/log | Privacy/security review | Quarantine/redact/incident response theo policy. |
| **E46** | RC-04 T04 PASS sau RC-03 T04 FAIL | Trace registry | Run mới; lịch sử RC-03 FAIL giữ nguyên. |
| **E47** | T12 BLOCKED, T16 NOT_RUN | Release gate | Không tính như executed hoặc PASS. |
| **E48** | 8 lower-level PASS nhưng hai UI FAIL | Release gate | Không kết luận giao diện hoàn chỉnh/GO. |

### 33.1. Chia nghiệm thu theo rủi ro

Ưu tiên E08–E10, E13–E18, E19–E23, E25–E27, E31–E35, E37–E40 và E43–E48. Những ca này bảo vệ **mất dữ liệu, lộ dữ liệu, crash do permission, navigation sai và evidence giả**. Các ca khác giúp tối ưu trải nghiệm và môi trường nhưng không được dùng để bù một Critical/High failure.

### 33.2. Vì sao không gọi E01–E48 là 48 test runs?

Một acceptance idea **chưa chắc đã có testcase đủ setup/oracle**, lại càng chưa chắc có RUN trên một build. Chỉ khi đã được review, gán stable case ID, thực thi và thu evidence, nó mới góp vào metrics thực thi. Không ghi **“48/48 PASS”** từ bảng này.

### 33.3. Negative controls bắt buộc

Một bộ kiểm thử tốt phải **thất bại khi bug được đưa vào có chủ đích trong test branch**:

- Bỏ validator wiring: E08/T04 phải FAIL dù unit validator còn PASS.
- Bỏ DB COMMIT mà vẫn hiện Saved: E14/T15/T16 phải FAIL.
- Bỏ owner guard: E19/E20 phải phát hiện NOTE-101 lộ cho B.
- Dùng notification rev5 để cho Resume sau completed rev8: E31 phải FAIL.
- Tự đóng permission alert nhưng không giữ form: E27 phải FAIL.
- Bỏ evidence checksum/URI: E44 phải cảnh báo.

**Không chạy mutation kiểm thử trên production binary**; các phép thử này thuộc môi trường test có kiểm soát.

## 34. Hai mươi kịch bản Gherkin làm rõ nhu cầu từng tầng

~~~gherkin
Feature: Kiểm thử giao diện iOS FieldNotes bằng XCTest và XCUITest

  Scenario: Unit validator chấp nhận title hợp lệ
    Given T01 kiểm NoteTitleValidator
    When nhập "  Kiểm tra van A  "
    Then kết quả chuẩn hóa là "Kiểm tra van A"
    And không cần khởi chạy giao diện iOS

  Scenario: XCUITest tạo ghi chú qua form
    Given USER-A đăng nhập và fixture sạch
    When người dùng nhập title và body của NOTE-101 rồi bấm Lưu
    Then NOTE-101 xuất hiện trong danh sách
    And nội dung khớp với dữ liệu đã lưu

  Scenario: Unit validator từ chối tiêu đề rỗng
    Given T03 kiểm validation
    When input là chuỗi trống hoặc chỉ khoảng trắng
    Then validation trả invalid
    And không có lệnh lưu hợp lệ được tạo

  Scenario: XCUITest phải phát hiện UI quên dùng validator
    Given validator unit đã PASS
    And app trên RC-03 có wiring bug tại nút Lưu
    When người dùng để title trống và bấm Lưu
    Then UI phải hiện lỗi và không thêm note
    And nếu app thêm note thì T04 FAIL gắn DEF-IOS-21

  Scenario: Unit repository kiểm COMMIT offline
    Given USER-A offline và NOTE-101 chưa có ở DB
    When repository lưu NOTE-101
    Then file-backed DB chứa đúng dữ liệu
    And trạng thái local cho biết chờ đồng bộ

  Scenario: UI hiển thị bản nháp offline
    Given backend đang offline nhưng local save thành công
    When người dùng lưu và mở lại danh sách
    Then NOTE-101 vẫn xuất hiện
    And UI không báo mất dữ liệu

  Scenario: Unit test owner guard với response về muộn
    Given request A đã bắt đầu rồi bị giữ response
    When A logout và B login trước khi response về
    Then response A không được commit vào state B
    And test không cần chờ mạng thật

  Scenario: UI test chuyển account trên cùng thiết bị
    Given NOTE-101 thuộc USER-A
    When A logout và USER-B login
    Then danh sách B không hiển thị NOTE-101
    And deep link của A không lộ nội dung A

  Scenario: Unit permission reducer giữ dữ liệu
    Given editor có title "Kiểm tra van A"
    When permission state chuyển sang Denied
    Then reducer giữ title và body
    And hiển thị hướng dẫn fallback

  Scenario: UI camera denial gây crash là FAIL
    Given T10 thực thi nhánh permission denial trên RC-03
    When user từ chối camera
    Then editor phải giữ dữ liệu và tiếp tục dùng được
    And nếu editor crash thì T10 FAIL gắn DEF-IOS-22

  Scenario: Unit resolver thấy note đã hoàn tất
    Given NOTE-102 đã COMPLETED revision 8
    And notification hiển thị ACTIVE revision 5
    When resolver nhận note ID
    Then trả route CompletedReadOnly
    And không cho mutation Resume

  Scenario: UI test notification chưa thể chạy vì lab
    Given T12 yêu cầu OS notification delivery
    And lab không kích hoạt được điều kiện nhận tap
    When tester chưa thực hiện được ca
    Then kết quả T12 là BLOCKED
    And bằng chứng chỉ chứng minh nguyên nhân LAB-03

  Scenario: Unit accessibility metadata được khai báo
    Given nút camera và nút Lưu có accessibility labels
    When component tests kiểm metadata
    Then labels có nghĩa và không phải locator kỹ thuật
    And vẫn cần kiểm VoiceOver trong UI/device

  Scenario: UI test có thể tìm phần tử qua identifier
    Given locale của app đổi từ vi-VN sang en-US
    When UI test tìm "note.save"
    Then locator vẫn tham chiếu đúng nút
    And text dịch được kiểm bằng expectation riêng

  Scenario: Integration test giữ draft qua DB reopen
    Given NOTE-101 đã COMMIT vào local database file
    When repository đóng rồi mở database lại
    Then NOTE-101 vẫn tồn tại đúng một bản
    And test không dựa vào một biến RAM

  Scenario: Test relaunch chưa chạy không thể được xem là PASS
    Given T16 kiểm terminate và relaunch
    And T16 chưa được thực thi ở RC-03
    When release report được tổng hợp
    Then result của T16 là NOT_RUN
    And UIR-08 chưa fully verified

  Scenario: UI loading phải được chờ theo điều kiện
    Given fake backend giữ response ở trạng thái Loading
    When test thả response có dữ liệu hợp lệ
    Then UI chuyển sang Content theo signal
    And test không dựa vào sleep cố định

  Scenario: Bằng chứng UI phải có nguồn và đúng build
    Given RUN-RC03-T04 có status FAIL
    When Xcode tạo result bundle và screenshot đã redacted
    Then artifact gắn đúng build IOS-2.4.0-137 và testcase
    And evidence URI và checksum được xác minh trước công bố

  Scenario: Retest sau sửa lỗi tạo run mới
    Given RUN-RC03-T04 là FAIL
    And developer sửa lỗi trong build RC-04
    When T04 được chạy lại trên build mới
    Then tạo RUN-RC04-T04 với evidence mới
    And RUN-RC03-T04 vẫn FAIL trong lịch sử

  Scenario: Tám unit tests PASS không đủ cho release
    Given RC-03 có 8 test unit hoặc integration PASS
    And T04 và T10 UI FAIL
    And T12 BLOCKED và T16 NOT_RUN
    When release gate được đánh giá
    Then RC-03 là NO-GO
    And hệ thống báo rõ các gaps và defects
~~~

### 34.1. Gherkin chưa phải bằng chứng chạy test

Một Scenario chỉ là **mô tả Given/When/Then**. Muốn biến thành automation, cần binding step definitions, fixture, app build, test runner, assertions và evidence; nếu không chạy được, ghi NOT_RUN/BLOCKED. Không tự coi “20 Scenario” là “20 test PASS”.

### 34.2. Không sửa expected để làm test xanh

Với T04, expected **save row delta=0** khi title trống. Fixture RC-03 actual **1** nên FAIL; không được đổi Then thành **“thêm một note trống”** để phù hợp app lỗi. Nếu product yêu cầu đổi thật, cần requirement revision và review riêng.

## 35. Thực hành FieldNotes P1–P9: thiết kế đúng tầng và bằng chứng

### 35.1. Quy tắc chung

Sử dụng fixture ở các mục 4–5, danh mục T01–T16 và kết quả RC-03 ở mục 31. **P1–P9 độc lập**, trừ chuỗi sự kiện bên trong từng bài. Không biến dữ liệu dự kiến của RC-04 ở P9 thành kết quả RC-03. Không sử dụng backend hoặc tài khoản thật trong bài; nếu trình bày một URL/path artifact thì ghi rõ **minh họa/chưa xác minh**.

### 35.2. P1 — Chọn loại test theo bằng chứng cần có

**Tình huống:** Product owner yêu cầu kiểm tám hành vi:

1. Tiêu đề chỉ có dấu cách bị từ chối.
2. Khi người dùng nhấn Lưu, thông báo lỗi tiêu đề hiển thị đúng.
3. Repository thực sự commit bản nháp xuống file DB.
4. Sau terminate/relaunch, NOTE-101 vẫn hiện trong danh sách.
5. UI không crash sau khi OS từ chối camera.
6. Backend retry cùng operationId chỉ tạo một record.
7. VoiceOver giúp user hoàn tất form.
8. Người dùng chạm notification cũ và vào đúng màn Completed read-only.

**Yêu cầu:** Với mỗi hành vi, chọn **XCTest unit, XCTest integration, XCUITest, device/manual** hoặc kết hợp; nêu oracle và vì sao không chỉ một loại test đơn giản. Gắn ít nhất một ID Txx hoặc Eyy từ bài.

### 35.3. P2 — Thiết kế identifier contract cho màn Form

**Đầu vào:** SwiftUI form có title, body, save, error, offline banner và attach-camera button. Bản dịch giao diện **vi-VN** có nhãn **“Lưu”**, bản **en-US** có **“Save”**.

**Yêu cầu:**

1. Đề xuất **sáu stable accessibilityIdentifiers**.
2. Giải thích tại sao không dùng **app.buttons["Save"]** làm locator chung.
3. Phân biệt **accessibilityIdentifier** với **accessibilityLabel** và **Hint** cho VoiceOver.
4. Chỉ ra selector phù hợp cho **UITextField/TextField** và **UITextView/TextEditor**.
5. Viết một đoạn SwiftUI gắn ID vào nút Save và một đoạn XCUITest query đúng ID.

### 35.4. P3 — XCUITest phát hiện wiring validation lỗi

**Nhánh độc lập:** UIR-02 yêu cầu title rỗng không tạo note. Unit validator T03 PASS, nhưng app RC-03 **nhấn Save tạo một note trống**. **Expected row delta=0; actual=1** và thông báo lỗi không hiển thị đúng.

**Yêu cầu:**

1. Viết test XCUITest mở fixture sạch, bấm Save khi title rỗng, assert **note.validation.title**.
2. Giải thích vì sao phải thêm **spy repository hoặc integration oracle** đếm saved rows.
3. Nếu test code chỉ assert app không crash, liệu UIR-02 đã được bảo vệ chưa?
4. Kết quả T04 của RC-03 là gì? Liên kết run/evidence/defect tương ứng.
5. Đề xuất một negative control khiến test FAIL khi view bỏ gọi validator.

### 35.5. P4 — Loại bỏ flaky test do sleep và locator

**Nhánh độc lập:** UI test cũ dùng:

~~~swift
let app = XCUIApplication()
app.launch()
sleep(4)
app.buttons.element(boundBy: 2).tap()
XCTAssertTrue(app.staticTexts["Đã lưu"].exists)
~~~

**Yêu cầu:**

1. Liệt kê ít nhất bốn lý do test dễ flaky hoặc false green.
2. Viết lại bằng **note.save**, **waitForExistence**, một trạng thái Saved có điều kiện và test locale rõ.
3. Nêu lúc nào cần kiểm **isHittable** thay vì chỉ exists.
4. Không dùng vòng tap tới khi thành công; giải thích vì sao.
5. Khi CI run đầu FAIL, run thứ hai PASS, có được xóa attempt đầu không?

### 35.6. P5 — Permission camera: fake và hệ điều hành

**Hai nhánh riêng:**

- **P5-A:** fake PermissionService báo Denied ngay khi app chạy, không có OS dialog.
- **P5-B:** permission camera chưa được cấp/lựa chọn trên simulator iOS, app xin quyền thật và user chọn Deny.

**Yêu cầu:** nêu test nào có thể tự động chạy ổn định trên PR và test nào cần quản lý TCC/system dialog/device; trạng thái form phải giữ gì, screenshot/assertion/log nào hữu ích. Phân biệt **addUIInterruptionMonitor** cho modal ngoài luồng với permission dialog **là đối tượng test**. Chỉ ra vì sao T09 PASS không thay T10 FAIL.

### 35.7. P6 — Offline draft và khởi chạy lại ứng dụng

**Fixture độc lập:** NOTE-101 của USER-A với title **Kiểm tra van A**, body **Van hoạt động bình thường**. Mạng offline. Repository đã COMMIT local DB. XCUITest gọi **app.terminate()**, sau đó relaunch.

**Yêu cầu:**

1. Lần launch thứ hai có được kèm **-reset-local-fixture** không?
2. Cần oracle nào trước terminate và sau relaunch?
3. Tại sao UI marker Saved không đủ?
4. Nếu app dùng fake repo RAM, test có thể PASS ở cấp nào và FAIL ở cấp nào?
5. Phân biệt **test terminate/relaunch** với force quit/OS-killed/background scheduling.

### 35.8. P7 — Account switch và notification stale

**Hai nhánh độc lập:**

- **P7-A:** USER-A có NOTE-101, request đọc note của A đang chờ. A logout rồi USER-B login; response A đến muộn.
- **P7-B:** NOTE-102 của A đã **COMPLETED rev8** nhưng notification cũ hiển thị **ACTIVE rev5**. USER-A chạm notification.

**Yêu cầu:** chọn **unit resolver, integration auth, XCUITest/UI, OS device** phù hợp; định nghĩa expected UI và mutations không được có. Nêu những trường hợp XCUITest chỉ điều hướng qua launch arg **không chứng minh** OS notification thực giao event.

### 35.9. P8 — Đọc RC-03, tính coverage và quyết định release

**Đầu vào:** T01–T16 có **12 PASS, 2 FAIL, 1 BLOCKED, 1 NOT_RUN**. T01/T03/T05/T07/T09/T11/T13/T15 đều PASS; trong UI có T04/T10 FAIL, T12 BLOCKED và T16 NOT_RUN. Bốn REQ fully verified là **UIR-01/03/04/07**.

**Yêu cầu:**

1. Tính **executed/planned**, pass trên executed và pass trên planned.
2. Tính **tỷ lệ unit/integration PASS**, XCUITest/UI executed rate và pass rate.
3. Tính requirements fully verified theo hai cases mỗi UIR.
4. Giải thích vì sao **T11 PASS không thay T12 BLOCKED**.
5. Áp dụng UI-GATE-V1 ở mục 32, quyết định **GO/NO-GO**.
6. Nếu đếm BLOCKED là executed, tỷ lệ sai là bao nhiêu?

### 35.10. P9 — Chốt evidence, sửa lỗi và test RC-04

**Nhánh giả định mới:** nhóm đã sửa DEF-IOS-21/22, xử lý LAB-03 và xếp lịch T16. Candidate mới **IOS-2.4.0-138**, backend **API-STG-2026.12-RC4**. Tất cả **T01–T16 được chạy lại trên RC-04, đều PASS**, có evidence thật hợp lệ và không còn P0/P1; requirement/fixture vẫn đúng bản được duyệt.

**Yêu cầu:**

1. RUN mới cho T04 có ID gì?
2. Kết quả RC-03 của T04/T10/T12/T16 có bị sửa không?
3. Tính execution/pass/fully verified ở RC-04.
4. Lập một evidence manifest tối thiểu cho T04 với **testcase, build, OS/device, environment, expected/actual, storage URI, checksum, privacy class**.
5. Mô tả điều kiện để đề xuất GO và những bước xác minh/approvals khác còn cần.
6. Nếu artifact URI chưa tồn tại hoặc screenshot chứa token thật, có được đánh dấu evidence complete không?

### 35.11. Kết quả nộp của P1–P9

Bộ bài làm tối thiểu gồm: **bảng chọn test level, SwiftUI identifiers, XCTest validator/XCUITest snippet, kế hoạch permission OS, offline/relaunch assertions, owner/routing negative tests, bảng coverage, release decision và evidence manifest**. Phải ghi rõ phần nào chỉ là **test giả lập**, phần nào cần **macOS/Xcode/thiết bị thật**. Không chạy build/QA STEP 6 trong bước viết tài liệu.

## 36. Đáp án tự đối chiếu P1–P9

### 36.1. P1 — Chọn tầng đúng

| Hành vi | Tầng chính | Bằng chứng cần |
|---|---|---|
| Title whitespace invalid | **XCTest unit** (T03) | Validator invalid, no save command. |
| Nhấn Lưu hiện error | **XCUITest** (T04) + spy | Error label + saved count delta=0. |
| Local DB commit | **XCTest integration** (T05/T15) | File DB row, transaction commit. |
| UI sau relaunch | **XCUITest** (T16) + DB | NOTE-101 còn, không reset. |
| Camera Denied | **XCUITest/device** (T10), unit T09 | Không crash, form giữ dữ liệu; OS permission run. |
| Server idempotency | **Backend integration** | Remote row count=1, same operationId. |
| VoiceOver usability | **Manual/device**, XCUITest hỗ trợ (T14) | Focus/label/task completion. |
| Notification stale | **Unit route + device/XCUITest** (T11/T12) | Read-only, no Resume, OS event provenance. |

Không dùng screenshot thay row count, hoặc unit test thay permission dialog iOS thật.

### 36.2. P2 — Identifier, label và query

| Control | Identifier |
|---|---|
| Title | **note.title** |
| Body | **note.body** |
| Save | **note.save** |
| Error | **note.validation.title** |
| Offline status | **note.offline** |
| Camera | **note.attach.camera** |

~~~swift
// Trong SwiftUI:
Button("Lưu", action: save)
    .accessibilityIdentifier("note.save")
    .accessibilityLabel("Lưu ghi chú")

// Trong XCUITest:
let saveButton = XCUIApplication().buttons["note.save"]
XCTAssertTrue(saveButton.waitForExistence(timeout: 5))
~~~

**Ghi chú:** đoạn SwiftUI giả định có closure **save**, đoạn XCUITest giả định app đã được launch trong test method. Identifier ổn định xuyên locale; accessibilityLabel là chữ có nghĩa được VoiceOver đọc, có thể dịch; hint bổ sung hướng dẫn. **TextField** thường dùng **app.textFields**, **TextEditor** dùng **app.textViews** nếu hierarchy thực phản ánh vậy.

### 36.3. P3 — Validation UI không chạy chỉ bằng unit test

XCUITest cần launch fixture sạch, bấm **note.save**, đợi **note.validation.title**, khẳng định **không có note.saved**, và qua spy/DB kiểm **saveCallCount=0 hoặc savedRecordDelta=0**. Unit T03 PASS không bảo đảm view dùng validator. RC-03 T04 là **FAIL** với **RUN-RC03-T04 → EVD-RC03-T04 → DEF-IOS-21**. Negative control: bỏ gọi validator trong view để save luôn chạy, test phải FAIL dù validator unit vẫn PASS.

### 36.4. P4 — Sửa flaky test

Lỗi cũ: **sleep(4)** tùy tốc độ CI; **element(boundBy:2)** đổi vị trí; text **“Đã lưu”** phụ thuộc locale và có thể là marker sai; không có fixture reset/DB oracle. Cách sửa:

~~~swift
let app = launchForScenario("clean-account")
let save = app.buttons["note.save"]
XCTAssertTrue(save.waitForExistence(timeout: 8))
XCTAssertTrue(save.isHittable)
save.tap()
XCTAssertTrue(
    app.staticTexts["note.saved"]
        .waitForExistence(timeout: 8)
)
~~~

Nếu màn đang ở form hợp lệ; còn test empty title phải assert error thay vì Saved. **isHittable** giúp nhận diện phần tử có hit point, không đảm bảo backend save thành công. Không tap nhiều lần để “đợi thành công”; hành động duplicate có thể tạo lỗi. Rerun PASS sau FAIL thì **giữ cả hai attempts**, đánh dấu flaky/triage, không xóa lần đầu.

### 36.5. P5 — Permission fake và OS

**P5-A** kiểm deterministic reducer/UI fallback với fake Denied; chạy tốt trên PR, nhưng không chứng minh OS prompt. **P5-B** reset TCC/authorization, nhập title/body, nhấn camera, chọn deny trên **dialog do iOS hiển thị**, kiểm form không crash, title/body còn và có hướng dẫn. Cần device/simulator metadata, screenshot/crash/permission state. **UI interruption monitor** chỉ thích hợp cho modal ngoài luồng; alert permission chủ đích phải được test trực tiếp. T09 chỉ bảo đảm reducer, còn T10 phát hiện lỗi wiring/lifecycle iOS.

### 36.6. P6 — Relaunch bền vững

Không dùng **-reset-local-fixture** ở lần launch thứ hai. Trước terminate: assert **DB COMMIT thành công, NOTE-101 đúng nội dung**; sau relaunch: query file-backed DB/list UI, verify **đúng một NOTE-101, title/body không mất**. UI marker Saved do callback chưa await có thể false green. Fake RAM có thể PASS unit flow nhưng FAIL persistence/relaunch. Terminate() trong runner khác các cơ chế kill/force quit/background restrictions thực; không dùng nó làm bằng chứng background delivery.

### 36.7. P7 — Owner và notification

**P7-A:** dùng gated response ở XCTest, kiểm **session generation**, rồi XCUITest logout A/login B, không có NOTE-101 trong UI/cache B; backend API B trả deny theo policy. **P7-B:** resolver trả **CompletedReadOnly rev8**, XCUITest không hiển thị Resume, integration assert không có mutation, device test xác minh cold/warm notification delivery. App được mở bằng launch arg thẳng vào completed route **không chứng minh** UNUserNotificationCenterDelegate nhận tap.

### 36.8. P8 — Số liệu và NO-GO

| Chỉ số | Công thức | Đáp án |
|---|---|---:|
| Total cases | T01–T16 | **16** |
| Executed | 12 PASS + 2 FAIL | **14** |
| Execution coverage | 14/16 | **87,5%** |
| Pass rate executed | 12/14 | **≈85,7%** |
| Pass of planned | 12/16 | **75%** |
| Unit/integration | 8 PASS / 8 | **100%** |
| UI executed | 6/8 | **75%** |
| UI pass among executed | 4/6 | **≈66,7%** |
| Fully verified requirements | 4/8 | **50%** |
| Sai nếu đếm BLOCKED là executed | 15/16 | **93,75%** |

**UI-GATE-V1: NO-GO** vì còn hai defect P1, execution và pass rate dưới 95%, một UI/device test bị BLOCKED và một UI relaunch test chưa chạy. T11 route resolver PASS không chứng minh T12 OS event delivery; T12 cần test riêng.

### 36.9. P9 — RC-04 và evidence

ID mới **RUN-RC04-T04**, build **IOS-2.4.0-138**, backend **API-STG-2026.12-RC4**. **Không sửa RC-03**: T04/T10 vẫn FAIL, T12 vẫn BLOCKED, T16 vẫn NOT_RUN trong history. RC-04 giả định 16 PASS/16 planned: **execution=100%, pass rate=100%, 8/8 UIR fully verified**.

Một manifest minh họa:

~~~json
{
  "isExample": true,
  "evidenceId": "EVD-RC04-T04",
  "runId": "RUN-RC04-T04",
  "testCaseId": "T04",
  "requirementId": "UIR-02",
  "appBuild": "IOS-2.4.0-138",
  "backendBuild": "API-STG-2026.12-RC4",
  "osProfile": "iOS test device/simulator - fill actual",
  "fixture": "clean-account",
  "expectedSavedRowDelta": 0,
  "actualSavedRowDelta": 0,
  "result": "PASS",
  "artifactUri": "UPLOAD_RESULT_NOT_AVAILABLE_YET",
  "sha256": "COMPUTE_AFTER_REDACTION_AND_UPLOAD",
  "privacyClass": "SYNTHETIC_TEST_DATA"
}
~~~

**URI và SHA là placeholder**, nên manifest này **chưa phải evidence complete**. Trong hệ thống thật, CI upload artifact, tính hash đúng bytes, kiểm retrieval, ghi OS/device thật, thời gian UTC, runner identity và access policy. Nếu lộ token thật, artifact phải quarantine/redact/incident response, không công bố như evidence hợp lệ. Sau khi có dữ liệu thực, **RC-04 có thể được đề xuất GO** theo gate giả định nếu P1 đã xử lý và mọi kiểm tra release/approval khác đáp ứng.

### 36.10. Rubric gợi ý

| Trọng số | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | Chọn đúng tầng | Unit cho logic, UI cho interaction, device cho OS behavior. |
| **20%** | XCTest/XCUITest code | Identifier/wait/assert/fixture isolation rõ ràng. |
| **15%** | Validation, permission, offline | Có negative assertions và DB/OS evidence. |
| **15%** | Coverage và release | Đúng 14/16, 12/14, 4/8; NO-GO RC-03. |
| **10%** | Lifecycle/race | Relaunch không reset, account generation, stale notification. |
| **10%** | Evidence/CI | .xcresult, build, hash, privacy và trace history. |
| **10%** | Khả năng duy trì | Page object, locator ổn định, không sleep/flake-hiding. |

Rubric là hướng dẫn học tập, không phải cấu hình chấm điểm hệ thống.

## 37. Lộ trình đưa XCTest và XCUITest vào một ứng dụng iOS đang phát triển

Không cần đợi app hoàn thành mới viết UI tests, nhưng cũng không nên bắt đầu bằng hàng trăm end-to-end scripts chạy qua mọi màn. Một thứ tự triển khai khả thi:

| Giai đoạn | Công việc | Đầu ra kiểm được |
|---|---|---|
| **1. Làm rõ yêu cầu** | Chọn 5–10 hành trình quan trọng, định nghĩa oracle và risk | Acceptance criteria có thể làm FAIL. |
| **2. Làm testable UI** | Thêm accessibilityIdentifiers, label/hint có nghĩa, state markers | UI queries ổn định trên vi/en. |
| **3. Cô lập dependencies** | DI cho NetworkTransport, repository, permission service | Unit/integration deterministic. |
| **4. Seed/reset fixture** | Test-only config, synthetic users, clean DB, stable IDs | Cases chạy độc lập, không trùng data. |
| **5. Unit/integration** | Validation, owner guard, DB commit/reopen, route resolver | Nhiều lỗi có feedback nhanh. |
| **6. UI smoke** | Tạo note, validation, offline, logout, read-only | Một vài journeys quan trọng được tự động hóa. |
| **7. Native device checks** | Camera, notification tap, VoiceOver, dynamic text | OS behavior được kiểm trong scope ghi rõ. |
| **8. CI + evidence** | Test plan, xcresult, artifacts, run/build metadata | Release owner có thể kiểm lại. |
| **9. Chống flaky** | Điều tra retries/fixtures, không sleep tùy tiện | Tỷ lệ thất bại do infra giảm, history còn. |
| **10. Release gate** | Mandatory tests, defects, coverage, waiver policy | GO/NO-GO giải thích được. |

### 37.1. Chọn test đầu tiên theo nguy cơ, không theo màn dễ nhất

Với FieldNotes, **mất nội dung draft, lộ dữ liệu USER-A cho USER-B, crash sau deny camera và mở nhầm notification terminal** thường nghiêm trọng hơn việc icon lệch vài điểm. Đầu tư **T04/T08/T10/T12/T16** trước, đồng thời có unit/integration tương ứng để triage nhanh.

### 37.2. Test-driven UI không có nghĩa phải phụ thuộc một framework duy nhất

Nếu feature logic có thể kiểm bằng Swift Testing, nó vẫn có thể tồn tại trong codebase; nếu test target/UI automation chọn XCTest/XCUIAutomation thì phải tránh trộn API hai frameworks trong cùng test một cách không được hỗ trợ bởi toolchain. **Hợp đồng cần giữ** là oracle, fixture, platform scope, evidence và khả năng chạy ổn định; tên framework là lựa chọn kỹ thuật.

### 37.3. Cách đo lợi ích của automation

Không chỉ đếm số UI tests. Theo dõi **thời gian phản hồi CI, số regression phát hiện, flaky rate, thời gian điều tra FAIL, device coverage theo rủi ro và bao nhiêu test thiếu evidence**. Một suite 15 tests ổn định bảo vệ 5 journeys quan trọng có thể hữu ích hơn 300 tests click theo tọa độ, thường xuyên bị retry đến xanh.

## 38. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gọi mọi test iOS là XCUITest | Không biết test có chạm UI thực không | Phân biệt XCTest unit/integration và XCUITest. |
| Chỉ viết UI tests, bỏ logic validation unit | Suite chạy chậm, nhiều fixture | Phần lớn edge cases ở unit. |
| Chỉ viết ViewModel unit tests | Wiring/keyboard/navigation lỗi không bị bắt | Chạy UI journeys cốt lõi. |
| Dùng app.buttons["Save"] trong suite vi/en | Test vỡ theo locale | Stable accessibilityIdentifier. |
| Dùng phần tử ở vị trí thứ ba | Sort/layout đổi vị trí | ID theo hành vi/resource. |
| Dùng tọa độ tap cố định | Hỏng trên iPad/Dynamic Type | Query XCUIElement và scroll hợp lý. |
| Dùng UUID random cho identifier UI | Locator đổi mỗi launch | Stable note ID/test contract. |
| Coi identifier giống VoiceOver label | Người dùng nghe tên kỹ thuật | Label/hint/traits đúng ngữ nghĩa. |
| Test chỉ kiểm exists trước tap | Element có thể bị che | Kiểm hittable và UI overlay khi cần. |
| Chờ sleep(5) cho mọi network event | Chậm/flaky | Chờ trạng thái và fake transport barrier. |
| Tăng timeout không giới hạn | Che deadlock và tốn CI | Timeout hữu hạn, log checkpoints. |
| Page object tự tap tới khi PASS | Giấu bug double-submit | Một hành động rõ, test giữ oracle. |
| Test UI gắn trực tiếp ViewModel properties | Bỏ qua kết nối view/user | UI test qua XCUIApplication. |
| Gửi HTTP thật đến production trong UI tests | Dữ liệu giả lẫn production | Mock/staging có quyền và reset. |
| Dùng shared USER-A trên nhiều workers | Test data race | Per-worker namespace/fixtures. |
| Không reset DB trước test | PASS phụ thuộc test order | Transactional fixture/reset policy. |
| Reset DB lần relaunch thứ hai | Xóa dữ liệu cần kiểm | Chỉ reset trước đầu testcase. |
| Coi UI Saved nghĩa DB COMMIT | False green khi process chết | Integration file-backed + relaunch UI. |
| Kiểm process death chỉ bằng View recreation | Không đo persistence | Terminate/relaunch và reopen DB file. |
| Coi terminate giống mọi OS kill | Kết luận lifecycle sai | Test device scenarios riêng. |
| CameraDenied giả là quyền iOS thật | Bỏ lỡ callback permission/lifecycle | OS TCC/device test bổ sung. |
| Monitor tự dismiss alert đang được kiểm | Test không quan sát được user choice | Expected alert test trực tiếp. |
| Không reset permission state | Test pass lần đầu, fail lần sau | Reset xác định và ghi OS/locale. |
| Hardcode nút hệ thống “Don't Allow” cho mọi locale | Test vỡ ở vi-VN | Cố định test locale hoặc query phù hợp. |
| Test notification bằng direct route rồi claim OS | Không kiểm notification delivery | Device test click qua system UI. |
| Tin snapshot ACTIVE của notification | Mở editor của note đã Completed | Auth/state resolver hiện hành. |
| Bỏ account generation guard | Response A đến muộn lộ dữ liệu cho B | Guard trước commit UI/cache. |
| Kiểm B login chỉ bằng header | Note A vẫn có thể hiện trong list | Negative assertion UI/cache/API. |
| Dùng screenshot thay query server rows | Không chứng minh idempotency | Backend transaction oracle. |
| Chụp mọi bước rồi giữ tất cả mãi | Chi phí/PII risk cao | Evidence policy theo rủi ro. |
| Đưa token thật vào XCTAttachment | Rò secret trong xcresult | Synthetic data/redact/rotate khi cần. |
| Tính hash trước khi redaction | Checksum không khớp artifact được lưu | Hash đúng bytes sau redaction. |
| Ghi EVD ID nhưng không upload file | Evidence không thể mở | Kiểm URI/retrieval và hash. |
| Chạy build debug nhưng báo evidence release binary | Test sai artifact | Ghi build hash/config và reuse policy. |
| Chỉ lưu latest PASS, xóa FAIL cũ | Mất root cause và audit | Immutable run history. |
| Retry test tới khi xanh | Che flaky | Giữ attempts và xử lý cause. |
| Quarantine test duy nhất bảo vệ critical risk | Release gate mù | Owner/expiry/replacement coverage. |
| Tính BLOCKED là PASS hoặc executed | Dashboard đẹp giả | Mẫu số được định nghĩa rõ. |
| Tính nhiều screenshots là nhiều runs | Inflated coverage | Một attempt = một run ID. |
| Không phân biệt UI test manual vs automation | Claim sai mức bằng chứng | Test level/method/device metadata. |
| Coi VoiceOver label check là đầy đủ accessibility | Bỏ focus order/gesture | User task walkthrough có chứng cứ. |
| Coi SwiftUI snapshot pixel giống XCUIAutomation | Không đo tap/navigation | Chọn test theo oracle cần chứng minh. |
| Không phân biệt app-generated Alert và OS permission | Test handler sai process | App/ SpringBoard query đúng context. |
| Test trên một simulator rồi tuyên bố mọi iOS phù hợp | Bỏ hardware/version issues | Risk-based device matrix. |
| Đổi FAIL thành SKIPPED để qua release | Phá audit | Fix/risk acceptance chính thức, giữ history. |
| Unit suite 100% PASS nên bỏ UI failures | Lỗi tương tác vẫn tồn tại | UI/device gates độc lập. |
| Sửa code xong đóng defect ngay | Fix chưa có retest | New build RUN + EVD, verify then close. |

### 38.1. Một “test xanh” còn có thể sai bằng chứng

Ví dụ test có screenshot **Đã nhận yêu cầu lưu** trong demo NoteEditorView, nhưng repository save callback chạy async rồi thất bại. UI test có thể PASS trong khi persistence FAIL. Để bảo vệ UIR-03/08, **không chỉnh UI label cho khớp test**; sửa state model để phản ánh DB commit thật và bổ sung integration test.

### 38.2. Khắc phục flaky phải có kiểm soát

Một test FAIL ngẫu nhiên không nên bị xóa không điều tra. Ghi failure category: **locator, timing, permission state, external dependency, shared fixture hoặc product race**. Phân tích screenshots/logs và run metadata trước khi thay timeout. Nếu lỗi thuộc app, giữ defect; nếu lab, ghi infra blocker và retest sau sửa.

## 39. Checklist triển khai XCTest/XCUITest trên dự án thật

### 39.1. Lựa chọn tầng và khả năng kiểm chứng

- [ ] Mỗi yêu cầu có **oracle đo được**, có tình huống làm test FAIL.
- [ ] Validation/state/reducer có XCTest unit tương ứng.
- [ ] Database/network/auth contract có integration test đúng tầng.
- [ ] Hành trình người dùng quan trọng có XCUITest, không chỉ ViewModel tests.
- [ ] Permission/notification/VoiceOver cần OS behavior có device tests riêng.
- [ ] Cases trên Android (nếu sản phẩm có Android) được kiểm riêng, không suy từ iOS PASS.
- [ ] Test case ID ổn định, mapping tới requirement/acceptance criterion được review.
- [ ] Regression selection dựa vào impact/risk, không chỉ số lượng test.

### 39.2. Giao diện testable

- [ ] Trường nhập/nút/label trạng thái có **accessibilityIdentifier ổn định**.
- [ ] accessibilityLabel/hint/traits có nghĩa cho VoiceOver.
- [ ] UI queries dựa identifier và semantic state, không vào vị trí tọa độ.
- [ ] Dynamic Type, bàn phím, rotate/iPad được kiểm theo scope.
- [ ] Button Save ở dưới keyboard vẫn có lối thao tác.
- [ ] Validation error có text và focus hợp lý, không chỉ màu đỏ.
- [ ] Content/Loading/Empty/Error/OfflineCached phân biệt được.

### 39.3. Fixture, network và local storage

- [ ] Test-only flags được allowlist và chặn trong production binary.
- [ ] Test accounts/notes/dữ liệu đều synthetic, không chứa PII.
- [ ] Reset chỉ thực hiện đúng lúc setup, không xóa DB khi test relaunch.
- [ ] Mỗi parallel worker có namespace/dữ liệu riêng.
- [ ] Fake network điều khiển được timeout/503/after-COMMIT response loss.
- [ ] Repository test dùng file-backed persistence khi kiểm durability.
- [ ] Owner/session generation được kiểm trước khi ghi state về UI.
- [ ] Test teardown làm sạch server/local/permission state theo policy.

### 39.4. XCUITest kỹ thuật

- [ ] XCUIApplication launch scenario đã được app hỗ trợ.
- [ ] Test đợi **readiness signal** trước thao tác.
- [ ] Không dùng sleep cố định nếu có điều kiện quan sát được.
- [ ] Assertions kiểm cả positive và negative behavior.
- [ ] Page objects không che retry/double-submit hoặc tự đổi fixture giữa chừng.
- [ ] OS alert chủ đích được test trực tiếp, interruption monitor không tự phá flow.
- [ ] Test terminate/relaunch ghi phương pháp kết thúc process.
- [ ] UI testcase có mapping đến đúng build/OS/device profile.

### 39.5. CI, evidence và release

- [ ] macOS/Xcode scheme, test plan, simulator/physical device được cố định/ghi phiên bản.
- [ ] Mỗi attempt có **run ID mới**, .xcresult được giữ đúng policy.
- [ ] Screenshot/trace cần thiết được gắn đúng testcase và run.
- [ ] Không lưu raw access tokens, ảnh khách thật hoặc secret vào artifacts.
- [ ] Redaction và hash đúng bytes artifact đã được upload.
- [ ] EVD URI được kiểm tồn tại/truy xuất được, không suy từ ID.
- [ ] PASS/FAIL/BLOCKED/NOT_RUN không bị trộn vào một trạng thái chung.
- [ ] Flaky retries giữ failure history và owner remediation.
- [ ] Release gate có ngưỡng/risk/approver được duyệt trước khi chạy.
- [ ] RC mới tạo run mới, không ghi đè RC cũ.

## 40. Tài liệu tham khảo chính thức

Các đường dẫn dưới đây hướng tới **tài liệu Apple và chuẩn kiểm thử/bảo mật**. API có thể thay đổi theo Xcode/Swift/iOS SDK; khi áp dụng hãy kiểm signatures ở bộ SDK của dự án, test plan và deployment target. Bài biên soạn ngày **15/12/2026** không phải báo cáo đã chạy build thật.

### 40.1. Xcode, XCTest và XCUIAutomation

- [Apple — Testing with Xcode](https://developer.apple.com/documentation/xcode/testing): chiến lược kết hợp unit/integration/UI tests, test pyramid, code coverage và performance tests.
- [Apple — Adding tests to your Xcode project](https://developer.apple.com/documentation/xcode/adding-tests-to-your-xcode-project): tạo **Unit Testing Bundle** và **UI Testing Bundle**, cấu hình target/app-under-test và lựa chọn testing system.
- [Apple — XCTest](https://developer.apple.com/documentation/xctest): XCTestCase, assertions, asynchronous expectations, performance measurement và test results.
- [Apple — XCUIAutomation](https://developer.apple.com/documentation/xcuiautomation): điều khiển ứng dụng qua UI test automation APIs.
- [Apple — XCUIApplication](https://developer.apple.com/documentation/xcuiautomation/xcuiapplication): launch/terminate/monitor app, launchArguments, launchEnvironment.
- [Apple — XCUIElement](https://developer.apple.com/documentation/xcuiautomation/xcuielement): truy vấn phần tử và các thao tác tap/typeText/gestures.
- [Apple — waitForExistence(timeout:)](https://developer.apple.com/documentation/xcuiautomation/xcuielement/waitforexistence%28timeout:%29): chờ phần tử vào UI hierarchy.
- [Apple — Handling UI interruptions](https://developer.apple.com/documentation/xctest/handling-ui-interruptions): phân biệt interruption ngoài luồng với alert là đối tượng kiểm thử.
- [Apple — Asynchronous tests and expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations): XCTWaiter, predicate/notification expectations.
- [Apple — Swift Testing](https://developer.apple.com/documentation/testing): framework kiểm thử Swift hiện đại; đối chiếu lựa chọn cùng XCTest theo Xcode hiện hành.

### 40.2. Test plan, bằng chứng và CI

- [Apple — Organizing tests to improve feedback](https://developer.apple.com/documentation/xcode/organizing-tests-to-improve-feedback): cấu hình test plan, launch arguments, environment, app language/region.
- [Apple — Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results): test results trong Xcode và xcodebuild.
- [Apple — Adding attachments to tests, activities and issues](https://developer.apple.com/documentation/xctest/adding-attachments-to-tests-activities-and-issues): XCTAttachment và lifetime.
- [Apple — Automating the test process](https://developer.apple.com/documentation/xcode/automating-the-test-process): lệnh và workflows test automation.
- [Apple — XCUIElement.exists](https://developer.apple.com/documentation/xcuiautomation/xcuielement/exists): phần tử tồn tại chưa chắc hittable.
- [Apple — Xcode Test Plans](https://developer.apple.com/documentation/xcode/customizing-the-build-schemes-for-a-project): chọn test plan/build scheme phù hợp.

### 40.3. iOS platform behavior, accessibility và privacy

- [Apple — Accessibility](https://developer.apple.com/documentation/accessibility): accessibility label/hint, hỗ trợ VoiceOver và hướng dẫn thiết kế bao trùm.
- [Apple — SwiftUI Accessibility](https://developer.apple.com/documentation/swiftui/view-accessibility): accessibility modifiers và semantics của SwiftUI.
- [Apple — User Notifications](https://developer.apple.com/documentation/usernotifications): notification authorization, presentation và response delegate.
- [Apple — AVFoundation](https://developer.apple.com/documentation/avfoundation): camera authorization và media capture.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): OS kiểm soát background scheduling, không hứa thời điểm tùy ý.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): chuẩn tham khảo cho privacy/authentication/storage/network trong ứng dụng mobile.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): phương pháp test mobile security và kiểm chứng bằng chứng thực thi.

### 40.4. Ghi chú về khả năng hỗ trợ Swift Testing ở các bản Xcode mới

Tài liệu Apple có trang mô tả **XCTest + XCUIAutomation** là đường UI test phổ biến, và một số bản tài liệu mới nhắc **Swift Testing có thể phối hợp XCUIAutomation**. Cách viết phù hợp là **kiểm tài liệu SDK thực tế trước khi chọn cách tổ chức**, không tuyên bố một framework vĩnh viễn không có UI automation. Các đoạn code trong bài dùng **XCTestCase** vì đề bài yêu cầu thực hành XCTest/XCUITest.

## 41. Mười lăm câu hỏi tự kiểm

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** Validator chỉ có khoảng trắng nên kiểm bằng gì đầu tiên? | **XCTest unit**, rồi một UI wiring test. |
| **2.** App.buttons["note.save"] ổn định hơn label nào? | **“Lưu”/“Save”** vì không phụ thuộc locale. |
| **3.** accessibilityIdentifier có tự tạo VoiceOver label không? | **Không**, label/hint/traits riêng. |
| **4.** waitForExistence có bảo đảm tappable không? | **Không**, xem isHittable/overlay. |
| **5.** Vì sao không dùng sleep(5)? | Timing/flaky; nên chờ điều kiện có ý nghĩa. |
| **6.** XCUITest có thể import ViewModel app để kiểm trực tiếp không? | **Không nên**, UI runner là bên ngoài app; dùng hành vi UI và fixture/test API. |
| **7.** Tại sao phải bỏ reset flag khi relaunch? | Không tự xóa dữ liệu đang kiểm persistence. |
| **8.** Fake PermissionDenied PASS có chứng minh OS dialog đúng không? | **Không**, cần device/system scenario. |
| **9.** Khi nào dùng UI interruption monitor? | Khi modal **ngoài luồng** chặn interaction, không dùng thay expected alert. |
| **10.** T12 lab BLOCKED có tính executed không? | **Không**, không có execution behavior. |
| **11.** Một screenshot Saved có chứng minh DB COMMIT không? | **Không**, cần DB-backed oracle. |
| **12.** 12 PASS/14 executed là bao nhiêu? | **≈85,7%**. |
| **13.** 4/8 fully verified requirements là bao nhiêu? | **50%**. |
| **14.** RC-04 PASS có sửa RUN-RC03-T04 FAIL được không? | **Không**, new run + history. |
| **15.** 8/8 lower-level PASS có nghĩa RC-03 GO không? | **Không**, UI FAIL/BLOCKED/NOT_RUN → NO-GO. |

### 41.1. Bài kiểm cuối

Hãy lấy một luồng thực của ứng dụng iOS: đăng nhập, tạo đơn, tải ảnh hoặc khôi phục thuê bao. Đặt tên **requirement + oracle**, chọn một **unit/integration test** và một **XCUITest** nếu tương tác có rủi ro, thêm **ID ổn định, fixture reset, test build, result bundle và negative control**. Nếu không giải thích được “điều gì làm test FAIL”, test chưa bảo vệ yêu cầu.

### 41.2. Khi không có Mac để chạy Xcode

Có thể chuẩn bị **test design, acceptance criteria, test source và fixture contract** mà không chạy app. Nhưng iOS XCTest/XCUITest cần **macOS với Xcode hoặc môi trường CI có Xcode và thiết bị/simulator được hỗ trợ** để compile và thực thi. Không tuyên bố PASS/FAIL của SDK thật khi mới chỉ đọc/vẽ test logic.

## 42. Kết luận

**XCTest và XCUITest nên được chọn theo loại bằng chứng cần có, không phải theo mong muốn tự động hóa mọi thứ.** Với FieldNotes, **XCTest unit** thích hợp cho validation, owner guard và route resolver; **XCTest integration** thích hợp cho repository/file-backed DB và server contract; **XCUITest** thích hợp cho việc người dùng thực sự gõ, nhấn, thấy lỗi, chuyển màn và mở lại ứng dụng; các đặc tính **camera permission, notification OS delivery và VoiceOver thật** cần test thiết bị/kiểm thủ công bổ sung.

Một bộ kiểm thử iOS tốt cần **accessibilityIdentifier ổn định, semantic labels có nghĩa, fixture độc lập, launch arguments chỉ dành cho test, waits theo trạng thái, assertions tích cực và phủ định, evidence có build/OS/run identity và lịch sử không bị ghi đè**. Các ví dụ code phải được nối với app repository thật trước khi kết luận data đã commit hay quyền được bảo vệ.

Trong fixture RC-03, **8/8 test unit/integration PASS**, nhưng **T04/T10 XCUITest FAIL**, **T12 BLOCKED** và **T16 NOT_RUN**. Vì vậy overall **14/16 executed = 87,5%**, **12/14 PASS ≈85,7%**, chỉ **4/8 yêu cầu fully verified = 50%** và release **NO-GO** theo chính sách giả định. **Một giao diện iOS đáng tin cậy cần cả logic đúng lẫn hành vi người dùng được chứng minh trên đúng build**, với bằng chứng kiểm được và các hạn chế OS được ghi trung thực.
