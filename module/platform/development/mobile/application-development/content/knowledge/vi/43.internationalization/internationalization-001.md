# Tách chuỗi hiển thị khỏi mã nguồn và thiết kế khóa tài nguyên

## 1. Vì sao một dòng chữ trong giao diện là vấn đề kiến trúc?

Một ứng dụng ghi chú dành cho Android và iOS có thể bắt đầu bằng những dòng mã như **Text("Save")**, **Button("Delete")** hay một thông báo ghép từ chữ tiếng Anh và tên người dùng. Khi sản phẩm cần hỗ trợ tiếng Việt, tiếng Anh, tiếng Ả Rập hoặc nhiều vùng thị trường, việc tìm rồi thay từng chuỗi trong UI gây ra hàng loạt lỗi: màn hình còn sót tiếng Anh, cùng một chữ **“Save”** mang hai nghĩa khác nhau, bản dịch làm vỡ nút nhỏ, số lượng bị ghép sai ngữ pháp, thông báo TalkBack/VoiceOver không khớp với nhãn nhìn thấy, hoặc thông điệp server bị dịch theo locale của người khác.

**Quốc tế hóa (internationalization, i18n)** là thiết kế phần mềm để có thể thích ứng nhiều ngôn ngữ/vùng mà không phải sửa logic mỗi khi thêm bản dịch. **Bản địa hóa (localization, l10n)** là cung cấp nội dung/định dạng/ảnh và kiểm thử cụ thể cho một locale. Bước nền tảng của cả hai là **tách chuỗi hiển thị ra khỏi luồng điều khiển và gắn chúng với những khóa tài nguyên có ý nghĩa ổn định**.

Bài thuộc chương **Quốc tế hóa** trong học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền, offline storage và background work, đồng thời cân nhắc giải pháp đa nền tảng. Bài tập minh họa **FieldNotes** là ứng dụng ghi chú offline-first, có bản Android Kotlin/Jetpack Compose và iOS Swift/SwiftUI. **SPECIAL_NOTE được giao rỗng; không có PRACTICE_CONTEXT riêng**. Tên dữ liệu, khóa, mã note, thời điểm và các kết quả kiểm thử ở đây là **giả định để học**, không phải bằng chứng đã chạy dự án thật.

### 1.1. Kết quả học tập

Sau khi học, bạn có thể:

1. Chỉ ra **chuỗi hiển thị** trong UI, accessibility, notifications, validation và share actions; phân biệt chúng với **mã máy, ID, giao thức và dữ liệu người dùng**.
2. Đặt khóa **theo miền chức năng + ngữ nghĩa + vai trò**, tránh phụ thuộc ngôn ngữ hay vị trí tạm thời.
3. Thiết kế **resource contract** gồm key, source text, mô tả ngữ cảnh, loại placeholder, plural/variant, audience và ownership.
4. Sử dụng **Android resources (strings.xml, plurals, stringResource, getString)** với XML và Compose đúng cơ chế.
5. Sử dụng **iOS String Catalog (.xcstrings), String(localized:), SwiftUI Text** và bình luận cung cấp ngữ cảnh người dịch.
6. Di chuyển hardcoded strings theo từng feature mà không làm đổi **business-state enums, API payloads, analytics events**.
7. Xử lý **số nhiều, tham số, ngôn ngữ RTL, text expansion, accessibility và cập nhật locale** bằng phép kiểm thay vì tự nối câu.
8. Phát hiện key thiếu/trùng, placeholder sai kiểu, fallback bất ngờ, bản dịch cũ và cấu trúc danh mục khó bảo trì.
9. Thiết kế **test matrix, acceptance cases, Gherkin và bài thực hành có đáp án** cho cả hai nền tảng.
10. Lập **migration checklist/release gate** để localization thành công có thể lặp lại khi mở rộng sản phẩm.

## 2. Phân biệt các loại chuỗi trước khi trích xuất

Không phải mọi chuỗi trong source đều nên đi vào catalog dịch. **User-facing text** cần l10n; **mã định danh/hợp đồng máy** cần ổn định cho network, persistence và analytics.

| Chuỗi trong FieldNotes | Có localize? | Lý do |
|---|---|---|
| **Lưu ghi chú** trên nút | **Có** | Người dùng đọc và tương tác. |
| **Không thể đồng bộ lúc này** trong snackbar | **Có** | Giải thích trạng thái cho người dùng. |
| **Lưu ghi chú hiện tại** trong accessibilityLabel | **Có** | Người dùng VoiceOver/TalkBack nghe. |
| **3 ghi chú chưa đồng bộ** trong thông báo | **Có, gồm plural/format** | Phụ thuộc ngữ pháp và số được định dạng. |
| **notes.editor.save** (key ID) | **Không dịch** | Định danh tài nguyên ổn định. |
| **SYNC_PENDING**, **COMPLETED**, **403** | **Không** | Machine enums/status/protocol, ánh xạ sang UI riêng. |
| **op-001**, **USER-A** dùng làm ID test | **Không** | Định danh, không phải văn bản giao diện. |
| **https://api.example.test/v1/notes** | **Không** | Protocol endpoint; không nằm trong catalog UI. |
| **fieldnotes.sync.retry** (analytics event) | **Không** | Event contract cho analytics; tên hiển thị có key riêng nếu cần. |
| Note body do người dùng nhập | **Không tự dịch** | Là nội dung sở hữu của người dùng; phải giữ nguyên khi đổi app language. |
| Tên file người dùng chọn | **Không tự dịch** | Identifier/content từ người dùng hoặc hệ thống. |
| Ngày/giờ trong nhãn **Đã lưu lúc …** | **Có phần template; format theo locale** | Nội dung thông điệp và biểu diễn ngày là hai lớp khác nhau. |

### 2.1. Phân loại ba tầng

**Tầng domain** giữ mã trạng thái ổn định, ví dụ **SyncError.NetworkUnavailable**. **Tầng presentation** ánh xạ trạng thái thành **resource key + typed arguments**, ví dụ **notes.sync.error.offline**. **Tầng platform** tìm bản dịch/định dạng theo locale và hiển thị bằng Compose, SwiftUI hoặc notification APIs.

### 2.2. Tránh chuyển business data thành display label lưu trữ

Nếu database lưu **“Đã hoàn tất”** làm sync state, sau khi đổi locale sang tiếng Anh bạn không còn so sánh trạng thái ổn định. Lưu **COMPLETED** ở database/server; UI dùng localized key **notes.sync.status.completed**. Không dùng bản dịch làm primary key cho lookup business state.

### 2.3. Không tự dịch dữ liệu riêng tư

Một note tiếng Việt được người dùng soạn cần giữ nguyên qua locale **en-US**; chỉ thay text của app như **Lưu**, **Đồng bộ**, **Chưa có ghi chú**. Tự dịch note body không những sai sản phẩm mà còn có thể gây chi phí xử lý, rủi ro riêng tư, mất ngữ nghĩa và khó đồng bộ.

## 3. Bản đồ luồng hiển thị và resource

~~~mermaid
flowchart TD
    DOMAIN["Business state + typed arguments"] --> MAPPER["Presentation mapping: resource key + args"]
    MAPPER --> LOCALE["Platform locale and resource resolver"]
    CATALOG["Android strings.xml / iOS String Catalog"] --> LOCALE
    LOCALE --> OUTPUT["Rendered UI / accessibility / notification text"]
    LOCALE --> TEST["Locale and formatting tests"]
    DOMAIN --> STORE["Persist stable status code, not localized label"]
    STORE --> MAPPER
~~~

**Nguyên tắc:** catalog chứa **nội dung hiển thị**; mapper quyết định **thông điệp nào tương ứng trạng thái nào**; UI không tự xây câu bằng phép cộng chuỗi. Nếu locale thay đổi, business-state không thay, chỉ **resolution và formatting** được làm lại với tài nguyên mới.

## 4. Thiết kế khóa tài nguyên: ổn định về ý nghĩa

Một khóa tốt mô tả **ngữ nghĩa và mục đích sử dụng**, không lấy từ tiếng Anh hiện tại hoặc thứ tự màn hình. Ví dụ canonical key **notes.editor.action.save**, Android adapter **notes_editor_action_save**, iOS catalog có thể dùng trực tiếp **notes.editor.action.save**.

### 4.1. Quy ước gợi ý

**Cấu trúc:** **feature.section.element.intentOrState**. Chẳng hạn:

| Canonical key | Android resource | Source text vi | Vai trò |
|---|---|---|---|
| **notes.editor.action.save** | **notes_editor_action_save** | **Lưu ghi chú** | CTA trong editor. |
| **notes.editor.action.save_a11y** | **notes_editor_action_save_a11y** | **Lưu ghi chú hiện tại** | Nút chỉ có biểu tượng. |
| **notes.list.empty.title** | **notes_list_empty_title** | **Chưa có ghi chú** | Empty state heading. |
| **notes.list.empty.body** | **notes_list_empty_body** | **Tạo ghi chú đầu tiên để bắt đầu.** | Empty state body. |
| **notes.sync.state.pending** | **notes_sync_state_pending** | **Đang chờ đồng bộ** | Status label. |
| **notes.sync.error.offline** | **notes_sync_error_offline** | **Không có kết nối mạng.** | User-facing error. |
| **notes.delete.confirm.title** | **notes_delete_confirm_title** | **Xóa ghi chú này?** | Destructive dialog title. |
| **notes.delete.confirm.action** | **notes_delete_confirm_action** | **Xóa ghi chú** | Destructive CTA. |
| **notes.delete.confirm.cancel** | **notes_delete_confirm_cancel** | **Giữ lại** | Dialog cancel CTA. |
| **notes.list.count** | **notes_list_count** | **%d ghi chú** | Plural/format message. |

Tên khóa trong bảng là **quy ước của bài**, không phải cú pháp Android/iOS bắt buộc giống nhau. Android resource entry names thường dùng **snake_case**; iOS String Catalog có thể dùng **dotted semantic identifiers**. Để đối chiếu hai nền tảng, duy trì **mapping contract** thay vì ép iOS/Android dùng một file chung không hỗ trợ native tooling.

### 4.2. Không dùng source text làm ID nếu cần ổn định lâu dài

**key = "Save"** dễ bắt đầu nhưng có thể xung đột: **lưu ghi chú**, **lưu bản nháp**, **tiết kiệm tiền**. Khi source text đổi từ **“Save”** sang **“Save note”**, hệ thống source-text-as-key có thể phát sinh key mới và làm rơi bản dịch cũ. iOS cho phép kiểu khóa là source literal, nhưng với sản phẩm nhiều năm và nhiều ngữ cảnh, dùng **explicit stable semantic keys** khi thích hợp. Không nói Apple bắt buộc mọi dự án phải dùng semantic IDs; đây là **lựa chọn governance**.

### 4.3. Không đặt theo vị trí code tạm thời

**main_screen_button_2**, **dialog_text_3**, **txt_001** không cho translator biết mục đích, dễ hỏng khi UI refactor. **notes.editor.action.save** vẫn hợp lý khi chuyển từ màn hình editor sang bottom sheet có cùng ý nghĩa.

### 4.4. Cùng chữ chưa chắc cùng khóa

Một chữ **“Open”** có thể là **mở ghi chú**, **đang mở cửa hàng**, **mở tệp**. Mỗi câu có ngữ pháp/ngữ cảnh khác; đừng **tái sử dụng khóa theo nội dung giống nhau** chỉ để giảm 3 dòng JSON.

### 4.5. Một khóa không nên đổi ngữ nghĩa âm thầm

Nếu **notes.delete.confirm.action** đang là xóa vĩnh viễn rồi sản phẩm chuyển sang **Lưu vào thùng rác**, cần đánh giá đổi **semantic key** thành **notes.trash.move.action** để translator/reviewer hiểu thay đổi. Khi chỉ sửa câu văn cùng ý nghĩa, giữ key và đánh dấu bản dịch cần review, không xóa/đổi tên tùy tiện.

## 5. Resource contract: thêm context ngoài key

Người dịch thường **không thấy màn hình đang chứa text**, nên chỉ một key và source text là thiếu. **Resource contract** nên có metadata đủ để đặt câu đúng và kiểm tự động.

| Trường | Ví dụ | Giá trị |
|---|---|---|
| **canonicalKey** | notes.delete.confirm.action | ID do product sở hữu. |
| **sourceLocale** | vi | Ngôn ngữ nguồn do dự án chọn. |
| **sourceText** | Xóa ghi chú | Nội dung gốc, có version/review date. |
| **description** | Destructive button in delete confirmation dialog | Cho người dịch biết vị trí và mức nguy hiểm. |
| **screenshotRef** | REDACTED_UI_SHOT_ID | Context có ảnh không chứa dữ liệu thật. |
| **arguments** | none | Nếu có: tên, kiểu, ý nghĩa và ví dụ. |
| **variantRule** | none | Plural, device, formality hoặc width nếu cần. |
| **maxSpaceHint** | 1–2 lines, button can expand | Ràng buộc UI, không ép dịch ngắn làm sai. |
| **owner** | Notes feature team | Người review nội dung kỹ thuật. |
| **lifecycle** | active/review-needed/deprecated | Quản trị thay đổi. |
| **securityFlag** | destructive action | Cần dịch rõ, tránh nhầm Save/Delete. |

### 5.1. Placeholder schema cần là hợp đồng

Ví dụ **notes.sync.completed_count** nhận **count: Int**, source vi **“Đã đồng bộ %1$d ghi chú”**. Người dịch cần biết **count là số ghi chú đã đồng bộ, không phải tổng còn lại**, để chọn đúng ngữ pháp. Nếu sau này thêm tên người dùng, phải cập nhật schema và kiểm toàn bộ locales.

### 5.2. Key và screenshot phải giữ quyền riêng tư

Screenshot cho translator dùng **USER-TEST/N01**, không chứa email thật, địa chỉ, token hay note cá nhân. Resource file là code asset được version control; không được đưa **API secrets, thông báo chứa mật khẩu cụ thể** vào đó.

### 5.3. Catalog lớn cần tổ chức nhưng không phân mảnh vô ích

Một app nhỏ có thể bắt đầu với **Localizable.xcstrings** và vài **Android strings.xml**. Khi tăng, chia iOS **Notes.xcstrings, Account.xcstrings** bằng table names, Android **notes_strings.xml, account_strings.xml** trong **res/values** (entry namespace vẫn là compiled resource names). Không tạo hàng trăm catalogs chỉ vì một màn hình.

## 6. Quy tắc kiểm tên khóa

1. **Unique** trong phạm vi namespace/table/platform; không đặt hai giá trị cho cùng key không chủ đích.
2. **Semantic**: phản ánh hành vi/trạng thái, tránh vị trí màn hình ngẫu nhiên.
3. **Stable**: sửa copy không nhất thiết đổi key; đổi nghĩa phải re-review.
4. **Discoverable**: search key → biết feature và ai sở hữu.
5. **Portable contract**: có mapping sang Android/iOS, không xóa dấu phân biệt ngữ cảnh.
6. **Predictable pattern**: thống nhất segment names như **action**, **title**, **body**, **error**, **a11y**, **count**, **state**.
7. **Type safe**: metadata arguments phải khớp specifier ở mọi bản dịch.
8. **No secrets/PII**: key/value không dùng thông tin cá nhân hoặc credentials.
9. **Testable**: CI có thể detect thiếu key/format mismatch/unused key.
10. **Owned**: có process review và deprecation thay vì xóa giữa chu kỳ phát hành.

### 6.1. Vì sao một khóa **btn_save** thường chưa đủ?

Trong feature đơn giản, **btn_save** có thể hoạt động. Nhưng khi có editor, account, export, offline queue, **save** mang ý nghĩa khác nhau. Khóa **notes.editor.action.save** vẫn gọn, phân biệt context và hỗ trợ dịch theo vai trò.

### 6.2. Không nhét toàn bộ câu vào tên khóa

**notes_delete_are_you_sure_you_want_to_delete_this_note_question** khiến đổi phrasing khó quản trị. Dùng **notes.delete.confirm.title** và source text nằm trong resource catalog.

## 7. Chống “string concatenation” và UI ghép câu

### 7.1. Ví dụ sai

~~~kotlin
// Tránh: ngữ pháp sai ở nhiều ngôn ngữ, hardcoded UI text.
val message = "Synced " + count + " notes"
val error = "Hello " + displayName + ", cannot sync"
~~~

~~~swift
// Tránh: dịch riêng từng mảnh rồi ghép.
let message = "Synced " + String(count) + " notes"
let status = localized("hello") + userName + localized("sync_failed")
~~~

Ngữ pháp phụ thuộc locale, số nhiều, vị trí động từ, giống/đại từ và dấu câu. Dịch **từng mảnh** làm translator không thể **đảo thứ tự tham số** hoặc chọn biến thể plural phù hợp. Ngay cả tiếng Anh cũng phải phân biệt **1 note** và **2 notes**.

### 7.2. Thiết kế đúng

Tầng presentation truyền **key + typed values** để resolver dựng **nguyên câu** theo locale. Với **notes.sync.completed_count**, dùng Android plurals hoặc iOS String Catalog plural variations, **không** viết ba nhánh hardcoded trong code UI cho từng ngôn ngữ.

### 7.3. Không localize mã trạng thái bằng string manipulation

Tránh **state.name.lowercase().replace('_', ' ')** hoặc **"sync_" + error.code** để tạo lookup keys động; có thể không có resource, trích xuất source không thấy, mất context và làm lộ internal codes. Ánh xạ **explicit enum→key** để review/test coverage.

## 8. Android: khai báo chuỗi trong res/values

Android resource framework đặt chuỗi trong XML resources và tra cứu bằng **R.string.name** hoặc **@string/name**. Tệp có thể tên **strings.xml**, **notes_strings.xml**, nhưng resource entry name mới là định danh được compile. Theo [Android String resources](https://developer.android.com/guide/topics/resources/string-resource), Android hỗ trợ **string, string-array và plurals**, cùng formatting/styling.

### 8.1. Chọn ngôn ngữ nguồn và fallback mặc định

Ví dụ đặt **tiếng Việt là ngôn ngữ nguồn/default** ở **res/values/strings.xml**; English ở **res/values-en/strings.xml**. Một dự án thật phải xác định default locale và đảm bảo fallback có đủ keys. Không chỉ đặt resources trong **values-vi** rồi để **res/values** thiếu chuỗi thiết yếu.

~~~xml
<!-- app/src/main/res/values/strings.xml — default vi -->
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">FieldNotes</string>
    <string name="notes_editor_action_save">Lưu ghi chú</string>
    <string name="notes_editor_action_save_a11y">Lưu ghi chú hiện tại</string>
    <string name="notes_list_empty_title">Chưa có ghi chú</string>
    <string name="notes_list_empty_body">Tạo ghi chú đầu tiên để bắt đầu.</string>
    <string name="notes_sync_state_pending">Đang chờ đồng bộ</string>
    <string name="notes_sync_error_offline">Không có kết nối mạng.</string>
    <string name="notes_delete_confirm_title">Xóa ghi chú này?</string>
    <string name="notes_delete_confirm_action">Xóa ghi chú</string>
    <string name="notes_delete_confirm_cancel">Giữ lại</string>
    <string name="notes_share_invited_by">Được chia sẻ bởi %1$s</string>

    <plurals name="notes_list_count">
        <item quantity="other">%1$d ghi chú</item>
    </plurals>
    <plurals name="notes_sync_completed_count">
        <item quantity="other">Đã đồng bộ %1$d ghi chú</item>
    </plurals>
</resources>
~~~

Với Vietnamese trong fixture, plural **other** được dùng cho số lượng theo quy tắc CLDR phù hợp; English dùng **one/other**. Đừng chỉ vì tiếng Việt dùng một dạng mà bỏ thiết kế plural khỏi resource contract: các ngôn ngữ khác có thể cần nhiều biến thể.

### 8.2. English resource có cùng resource IDs

~~~xml
<!-- app/src/main/res/values-en/strings.xml -->
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">FieldNotes</string>
    <string name="notes_editor_action_save">Save note</string>
    <string name="notes_editor_action_save_a11y">Save the current note</string>
    <string name="notes_list_empty_title">No notes yet</string>
    <string name="notes_list_empty_body">Create your first note to get started.</string>
    <string name="notes_sync_state_pending">Waiting to sync</string>
    <string name="notes_sync_error_offline">No network connection.</string>
    <string name="notes_delete_confirm_title">Delete this note?</string>
    <string name="notes_delete_confirm_action">Delete note</string>
    <string name="notes_delete_confirm_cancel">Keep note</string>
    <string name="notes_share_invited_by">Shared by %1$s</string>

    <plurals name="notes_list_count">
        <item quantity="one">%1$d note</item>
        <item quantity="other">%1$d notes</item>
    </plurals>
    <plurals name="notes_sync_completed_count">
        <item quantity="one">Synced %1$d note</item>
        <item quantity="other">Synced %1$d notes</item>
    </plurals>
</resources>
~~~

**Cặp tệp minh họa là hai file đặt ở hai thư mục locale khác nhau**, không phải hai khai báo cùng resource name trong một **res/values**. Khi count=1, English **one** sẽ thành “Synced 1 note”; khi count=2, **other** thành “Synced 2 notes”.

### 8.3. Ký tự đặc biệt và XML escaping

Trong XML, ký tự **&** được viết thành **&amp;**, dấu **<** cần escape theo quy tắc XML, dấu nháy/whitespace có thêm quy tắc escaping trong Android resource compiler. Khi cần phần trăm literal trong formatted string, cần xử lý dấu phần trăm theo API (ví dụ **%%** trong printf-style). Không chép thẳng HTML markup hoặc input người dùng vào XML rồi tin rằng mọi control sẽ render an toàn.

### 8.4. Trường hợp translatable=false

Android hỗ trợ **translatable="false"** cho resource thật sự không cần dịch như tên thương hiệu cố định. Không đánh dấu **toàn bộ câu có thương hiệu** thành không dịch; **“Chào mừng đến với FieldNotes”** vẫn phải được diễn đạt phù hợp ngôn ngữ.

~~~xml
<resources>
    <string name="brand_name" translatable="false">FieldNotes</string>
    <string name="notes_welcome">Chào mừng đến với %1$s</string>
</resources>
~~~

### 8.5. Resource ID khác text runtime

**R.string.notes_editor_action_save** là ID được biên dịch, không phải String tiếng Việt. Khi cần text, dùng **Context.getString**, **resources.getQuantityString** hoặc trong Compose **stringResource/pluralStringResource**. Không gửi resource ID integer lên server thay cho user-facing message.

## 9. Android Compose, Views, notification và background worker

### 9.1. Trong Jetpack Compose

~~~kotlin
@Composable
fun NotesSummary(noteCount: Int, onSave: () -> Unit) {
    Column {
        Button(onClick = onSave) {
            Text(stringResource(R.string.notes_editor_action_save))
        }
        Text(
            pluralStringResource(
                R.plurals.notes_list_count,
                noteCount, // chọn plural variant
                noteCount  // thay vào %1$d
            )
        )
    }
}
~~~

Compose **stringResource(id, args...)** và **pluralStringResource(id, count, args...)** lấy text từ Android resources. Khi plural có **%1$d**, truyền count hai lần là đúng: lần đầu chọn rule, lần sau thay vào placeholder. Nếu bản dịch không có format placeholder thì không cần đối số format cuối. Tùy phiên bản Compose, **pluralStringResource** có thể được gắn nhãn experimental; kiểm dependencies/opt-in thực tế, không giả snippet đã compile trên mọi phiên bản.

### 9.2. Ngoài Composable

~~~kotlin
// Đã có Context hợp lệ.
val label = context.getString(R.string.notes_editor_action_save)
val quantityText = context.resources.getQuantityString(
    R.plurals.notes_list_count,
    noteCount,
    noteCount
)
~~~

ViewModel thuần domain nên giữ **UI-message model/key** thay vì lưu **Activity Context** lâu dài. Nếu background worker cần tạo notification, resolve text với **locale/config hiệu lực khi hiển thị**; đừng cache sẵn chuỗi tiếng Việt trước khi user đổi ngôn ngữ.

### 9.3. Trong Android XML Views

~~~xml
<TextView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/notes_list_empty_title" />
~~~

Đây là view fragment, không phải layout hoàn chỉnh. Khi tích hợp vào app thật phải có view hierarchy hợp lệ. Trường **android:text** của XML Views hỗ trợ **@string**, nhưng một API network/backend thường cần giá trị String đã xử lý chứ không nhận resource reference.

### 9.4. Notification và locale của người nhận

Tác vụ nền có thể ghi **pendingCount=3** và tạo thông báo **“3 ghi chú chưa đồng bộ”** khi cần. Phần domain lưu **count**; notification renderer tạo chuỗi localized lúc hiển thị. Nếu backend tự gửi push đã render trước, nó phải biết **recipient locale** và có server-side localization/fallback quản trị; không giả locale của process backend là locale của người nhận.

## 10. iOS: Xcode String Catalog và semantic keys

Xcode 15+ khuyến nghị dùng **String Catalog** để quản lý translations, plurals và device variants. File mặc định có thể tên **Localizable.xcstrings**. Theo [Apple — String Catalog](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog), Xcode có thể **trích xuất localizable strings khi build**, theo dõi trạng thái dịch và bình luận người dịch.

### 10.1. Hai chiến lược đều có thể hợp lệ

**Source-text key:** SwiftUI có thể trích xuất **Text("Save note")** bằng literal và sử dụng chính source string làm key. Nhanh khi app nhỏ, nhưng đổi wording hoặc reuse giống chữ khác nghĩa có thể làm lẫn translation context.

**Semantic ID với source defaultValue:** định nghĩa **key ổn định riêng** và **text nguồn**. Đây là cách hợp với mapping từ Android/chu trình nhiều bản dịch của FieldNotes:

~~~swift
import SwiftUI

struct NoteSaveAction: View {
    let onSave: () -> Void

    var body: some View {
        Button(action: onSave) {
            Text(
                String(
                    localized: "notes.editor.action.save",
                    defaultValue: "Lưu ghi chú",
                    comment: "Button that saves the note currently being edited."
                )
            )
        }
    }
}
~~~

**String(localized:defaultValue:comment:)** là API Apple dùng khi key khác giá trị nguồn, theo [Preparing your app’s text for translation](https://developer.apple.com/documentation/xcode/preparing-your-apps-text-for-translation). Xcode cần **literal keys/defaults** để trích xuất đáng tin; quá nhiều wrapper nhận key động có thể khiến entry không xuất hiện, phải thêm catalog entry thủ công hoặc dùng typed generated symbol theo workflow.

### 10.2. Một String Catalog entry minh họa

~~~json
{
  "sourceLanguage": "vi",
  "strings": {
    "notes.editor.action.save": {
      "comment": "Button that saves the note currently being edited.",
      "localizations": {
        "vi": {
          "stringUnit": {
            "state": "translated",
            "value": "Lưu ghi chú"
          }
        },
        "en": {
          "stringUnit": {
            "state": "translated",
            "value": "Save note"
          }
        }
      }
    }
  },
  "version": "1.0"
}
~~~

Đây là **schematic JSON** cho người học hiểu key/locale/value, không phải file được Xcode sinh/kiểm thực tế. Format/metadata/state có thể được Xcode quản lý theo phiên bản. Không tự can thiệp JSON thủ công rồi ghi “Xcode đã extract” khi chưa mở/build project.

### 10.3. Chia table theo feature

~~~swift
let emptyTitle = String(
    localized: "notes.list.empty.title",
    defaultValue: "Chưa có ghi chú",
    table: "Notes",
    comment: "Empty state heading when the user has zero notes."
)
~~~

Table **Notes** ánh xạ tới resources như **Notes.xcstrings**. Xcode hỗ trợ nhiều String Catalog theo table; không cần một catalog cho mỗi màn hình. Tránh key phụ thuộc runtime mà extractor không biết, ví dụ ghép **"notes." + state** rồi mong Xcode tự phát hiện mọi giá trị.

### 10.4. Text literal và Text(runtime String) không như nhau

Trong SwiftUI, **Text("No notes")** với literal có thể mang ý nghĩa **LocalizedStringKey**. Nhưng nếu truyền **String runtime**, cần biết initializer/lookup semantics thay vì tin tất cả String sẽ tự lookup như literal. Dùng **String(localized:)**, **LocalizedStringResource** hoặc initializer rõ ràng khi cần phát hành đa locale.

### 10.5. Legacy localization còn có giá trị

Ứng dụng cũ có thể có **Localizable.strings**, **InfoPlist.strings** và **.stringsdict**. Apple khuyên String Catalog cho Xcode 15+ (kể cả plurals), nhưng **không bắt buộc chuyển tất cả legacy files trong một commit**; cần tránh duplicate keys và mất translations khi migrate.

## 11. Plurals: ngữ pháp khác nhau theo ngôn ngữ

### 11.1. Không hardcode quy tắc “một vs nhiều” toàn cầu

Các plural categories dùng theo Unicode CLDR có thể gồm **zero, one, two, few, many, other**. English thường **one/other**; Vietnamese thông thường chỉ dùng **other** cho các quantity; Arabic/Russian có rules phức tạp. Không viết logic **count == 1** ở domain rồi áp lên toàn bộ locales.

### 11.2. Android quantity resource

Các resource mẫu ở mục 8 đã có **notes_sync_completed_count** dạng plurals. Caller:

~~~kotlin
@Composable
fun SyncSummary(count: Int) {
    Text(
        pluralStringResource(
            R.plurals.notes_sync_completed_count,
            count, // chọn form theo locale
            count  // %1$d hiển thị
        )
    )
}
~~~

**0** có thể đi vào category **other** với English (0 notes) và Vietnamese; không bắt buộc có **zero** để nhận count=0. Nếu product muốn empty state **“Chưa có ghi chú”**, dùng một key **notes.list.empty.title** riêng, vì đó là **trạng thái UI**, không chỉ grammatical category.

### 11.3. iOS String Catalog plurals

~~~swift
import Foundation

func localizedSyncSummary(count: Int) -> String {
    String(
        localized: "notes.sync.completed_count",
        defaultValue: "Đã đồng bộ \(count) ghi chú",
        comment: "Count is number of successfully synchronized notes."
    )
}
~~~

Xcode có thể đưa interpolation vào catalog. Trong editor, dùng **Vary by Plural** để tạo dạng **one/other** cho English và các dạng khác ở locale tương ứng. Không thay chuỗi bằng **String(count) + " notes"**. Với bản Xcode/SDK thật cần build/extract rồi kiểm generated format specifiers và bản dịch đúng ở count=0/1/2/5.

### 11.4. Khi nào nên dùng số-neutral message?

Nếu UX chấp nhận, **“Notes: 2”** có thể giảm phức tạp plural ở một số locale. Nhưng translator vẫn cần xử lý **đảo thứ tự, dấu hai chấm, định dạng số và ngữ pháp**, nên đừng coi quantity-neutral style là miễn toàn bộ i18n.

### 11.5. Số có thể cần định dạng riêng

Khi count=12000, định dạng **12.000 / 12,000 / ١٢٬٠٠٠** có thể phụ thuộc region/script. Giữ **count: Int** trong domain và dùng **NumberFormat/ICU Android**, **FormatStyle/NumberFormatter Apple** phù hợp; không lưu formatted number ở local database hoặc gửi qua API làm value.

## 12. Placeholder có kiểu, thứ tự và ngữ cảnh

### 12.1. Ví dụ thông điệp có hai giá trị

**“Minh đã chia sẻ 3 ghi chú”** có **actorName: String** và **count: Int**. Một ngôn ngữ có thể muốn để count trước tên. Android hỗ trợ format vị trí rõ:

~~~xml
<!-- Default vi: đặt trong res/values -->
<resources>
    <string name="notes_share_summary">%1$s đã chia sẻ %2$d ghi chú</string>
</resources>
~~~

~~~xml
<!-- English: đặt trong res/values-en -->
<resources>
    <string name="notes_share_summary">%2$d notes shared by %1$s</string>
</resources>
~~~

~~~kotlin
val message = context.getString(R.string.notes_share_summary, "Minh", 3)
~~~

**Ví dụ chỉ minh họa reordering**, không đủ plural correctness cho English count=1; bản production nên đưa cả câu thành **plurals** hoặc dùng ICU MessageFormat/formatting tương thích khi có nhiều biến. Bản dịch không được tùy tiện đổi **%1$s (String)** thành **%1$d (Int)**.

### 12.2. Placeholder contract cần ghi rõ

| Argument | Kiểu | Ý nghĩa | Test value |
|---|---|---|---|
| **actorName** | String | Tên hiển thị người chia sẻ, dữ liệu không đáng tin cậy | Minh, A very long name, اسم |
| **count** | Int (không âm) | Số ghi chú vừa được chia sẻ | 0, 1, 2, 11, 101 |
| **updatedAt** | Instant/Date | Thời điểm đồng bộ, locale/time zone khi hiển thị | 2026-12-15T08:00Z |
| **sizeBytes** | Long | Số byte file, cần unit conversion/format | 2048 |

Các test values là giả định. Khi translator biết **count là ghi chú đã chia sẻ**, họ không nhầm với **số người nhận**.

### 12.3. Không dùng placeholders để chèn HTML tùy ý

Tên người dùng có thể chứa dấu ngoặc, emoji, ký tự RTL, chuỗi rất dài hoặc đoạn markup. Renderer phải **escape/sanitize** theo ngữ cảnh UI/HTML, không lắp raw text thành WebView HTML với quyền thực thi. **Bidi isolation** cho phần text trộn ngôn ngữ cần được xử lý theo công cụ nền tảng.

### 12.4. Tên khóa không được tạo bằng join động

Nếu backend trả **SYNC_PENDING**, presentation nên ánh xạ explicit **SYNC_PENDING → notes.sync.state.pending**. Không tạo key từ status bằng **"notes.sync.state." + status.lowercase()** mà không có source extraction/key coverage; khó kiểm và có thể làm lộ mã máy ra UI.

## 13. Localize accessibility và nội dung không nhìn thấy

Văn bản hướng tới người dùng không chỉ nằm ở **TextView, UILabel hay Button**. Trong ứng dụng di động, accessibility labels/hints, toast, snackbar, dialog, notification, form errors, permission rationale và shortcut names cũng phải được xác định ngôn ngữ đúng.

### 13.1. Nút chỉ có biểu tượng

Một icon Save có thể đủ rõ với người nhìn nhưng screen reader cần **“Lưu ghi chú hiện tại”**. Do đó **notes.editor.action.save_a11y** là key có context riêng; đừng ép **notes.editor.action.save** phục vụ cả label và description nếu hai câu cần khác nhau.

~~~swift
Button(action: onSave) {
    Image(systemName: "square.and.arrow.down")
}
.accessibilityLabel(
    String(
        localized: "notes.editor.action.save_a11y",
        defaultValue: "Lưu ghi chú hiện tại",
        comment: "Label for icon-only button that saves the current note."
    )
)
~~~

Đây là snippet trong ngữ cảnh SwiftUI View có biến **onSave**; không phải chương trình tự chạy. Android Compose cần **contentDescription/semantics** phù hợp trên icon-only action, resolve bằng **stringResource**. Có key trong file không chứng minh VoiceOver/TalkBack phát âm/focus đúng; vẫn cần device test.

### 13.2. Accessibility hints không được lấy từ string kỹ thuật

Tránh đọc raw **"SYNC_PENDING"** hoặc **"tap to perform action"** ở mọi control. Sử dụng key dành cho trạng thái rõ như **notes.sync.state.pending_a11y** và kiểm bằng screen reader. Hints khác labels; với destructive action phải diễn đạt rủi ro, không làm người dùng chọn nhầm Save/Delete.

### 13.3. Thông báo đẩy và lock screen

Notification có thể được render khi app **background/terminated** và người dùng đã đổi app language. Nếu payload chứa **localized final text** từ server theo locale cũ, update UI sau khi tap vẫn có locale mới, gây không nhất quán. Quy trình nên xác định **source of truth của locale lúc gửi**, payload machine data, notification templates phù hợp và fallback. Không gửi note body riêng tư ra lock screen chỉ vì dùng placeholder trong template.

### 13.4. Hướng dẫn dịch phải nêu tác động nghiêm trọng

Hai nút **“Xóa vĩnh viễn”** và **“Hủy xóa”** có thể bị đảo nghĩa khi dịch mơ hồ. Contract phải nêu **destructive/cancel** và use case; QA cần xác minh đúng hành vi, không chỉ bản dịch có dấu câu đẹp.

## 14. Số, ngày, đơn vị, tiền tệ: tách ngữ nghĩa khỏi biểu diễn

### 14.1. Những dữ liệu không nên biến thành literal

| Dữ liệu | Cất giữ ở domain | Hiển thị theo locale |
|---|---|---|
| Số ghi chú | **Int = 12345** | 12.345 hoặc 12,345 tùy locale. |
| Thời điểm sync | **Instant UTC** | 15/12/2026 hoặc 12/15/2026 kèm timezone thích hợp. |
| Dung lượng đính kèm | **Long = 2048 bytes** | KB/KiB với quy tắc và đơn vị công khai. |
| Tiền thuê bao (nếu có) | **amount minor units + ISO 4217 currency** | Ký hiệu/vị trí số theo locale & currency, không chỉ đổi dấu. |
| Tỉ lệ sync | **fraction 0.8** | 80%, 80 % hoặc các quy tắc theo locale. |

### 14.2. Không hardcode pattern ngày

Một format **dd/MM/yyyy** có thể phù hợp nhiều người dùng ở Việt Nam nhưng không phải mặc định cho mọi vùng và lịch. Trên Android, dùng **java.time + DateTimeFormatter localized styles** (theo API/desugaring), trên iOS dùng **Date.FormatStyle/DateFormatter** theo locale/calendar/time zone phù hợp. Giữ **Instant** ở storage, không persist “15/12/2026, 08:30” như khóa domain.

### 14.3. Ngôn ngữ và vùng là hai chiều độc lập

Người dùng có thể chọn **tiếng Anh (en)** nhưng region là **Việt Nam**, muốn tiếng Anh với số/đơn vị theo vùng; hoặc dùng tiếng Việt với timezone ở Nhật Bản. App không nên đồng nhất **language = region = currency = time zone**. Khi formatter output được dùng trong một localized template, cần kiểm cả **locale của nội dung và locale/region của dữ liệu** theo product policy.

### 14.4. Không tự nối đơn vị

Tránh **String(size) + " MB"** cho mọi vùng; một số locale dùng khoảng trắng đặc biệt hoặc cách viết đơn vị khác, chuyển đổi SI/binary còn phụ thuộc nghiệp vụ. Có thể dùng **MeasurementFormatter/Foundation FormatStyle** hay Android ICU formatting thích hợp. Nếu app chỉ cần hiển thị một con số thô trong công cụ developer, giải thích đó không phải UI production.

## 15. Đổi ngôn ngữ khi app đang hoạt động

Thay locale là một **state transition** ảnh hưởng UI, navigation, cached text, notifications và định dạng, chứ không chỉ restart rồi trích lại tất cả literals.

### 15.1. Android 13+ hỗ trợ per-app language

Android 13/API33 đưa ngôn ngữ từng ứng dụng vào **Settings**, có **LocaleManager** APIs; AndroidX AppCompat hỗ trợ các đời trước khi cấu hình đúng. Theo [Android — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages), **AppCompatDelegate.setApplicationLocales** sẽ tạo configuration change và thường recreate Activity nếu cần.

~~~kotlin
// Outline dùng AppCompat và AndroidX core, cần imports/dependencies.
fun chooseAppLanguage(tag: String) {
    val locales = LocaleListCompat.forLanguageTags(tag)
    AppCompatDelegate.setApplicationLocales(locales)
}
~~~

Trong app dùng **Compose + AppCompatDelegate**, tài liệu Android lưu ý host Activity cần **kế thừa AppCompatActivity** nếu muốn luồng đó hoạt động. Ghi rõ versions và lifecycle trong dự án thật, không gọi API từ thread bất kỳ rồi bỏ qua Activity recreation. Khi chuyển lại ngôn ngữ hệ thống, dùng **empty locale list** theo API, không hardcode English.

### 15.2. Không lưu translated String trong ViewModel bất biến

Nếu ViewModel giữ một biến **val errorMessage = "Không có kết nối"** được resolve từ lúc app mở, thay locale không làm biến đó đổi. Hãy lưu **error type + args** và resolve ở điểm trình bày; hoặc làm cho UI-state refresh đúng khi configuration thay đổi. Phải test **dialog đang mở, snackbar, form validation, Compose recomposition**.

### 15.3. iOS ngôn ngữ ứng dụng và scene

iOS hỗ trợ **per-app preferred language** thông qua thiết lập hệ thống và localization bundles. SwiftUI có **Locale environment** để preview/test, nhưng việc ép một **environment locale** không tự thay mọi **UIKit/InfoPlist/notification/system alert** ngoài view tree. Nếu sản phẩm cung cấp picker nội bộ, phải xem scope và kiểm một cách nhất quán trên toàn app/extension, thay vì chỉ sửa một màn SwiftUI.

### 15.4. Thử khi có tác vụ background

Fixture: user bật Vietnamese, sync bắt đầu, chuyển sang English trước khi callback xong. Domain nhận **SYNC_COMPLETED + count=3**; UI hiện English **“Synced 3 notes”**, không bị callback khôi phục cache tiếng Việt. Nếu notification server-rendered đã gửi thì bản đó có thể vẫn ở ngôn ngữ cũ theo thời điểm gửi; cần policy rõ, không tự coi là business-state corruption.

### 15.5. Ngôn ngữ không được làm mất draft

Trên Android thay locale có thể recreate Activity, iOS thay app language có thể làm app restart theo cơ chế hệ thống. Draft và offline pending operations phải được **persist/restore** đúng. Đừng để “language test” vô tình làm mất note chưa sync rồi chữa bằng việc xóa DB.

## 16. RTL, bidi và văn bản trộn script

### 16.1. Arabic/Hebrew không chỉ là đảo chuỗi

Right-to-left cần **layout direction, text alignment, icon mirroring thích hợp, focus order, animation/back navigation**. Những biểu tượng như mũi tên quay lại thường cần mirror, nhưng logo, ảnh, mã QR, ký hiệu toán học hoặc media controls có quy ước riêng; không mirror tất cả bitmaps.

### 16.2. Dữ liệu người dùng có thể khác chiều với UI

Ví dụ một UI Arabic hiển thị note title Latin, email **user@example.test**, UUID và số. Cần **bidi isolation theo nền tảng**, không tự chèn RLM/LRM lung tung vào database hoặc server identifiers. Android có **BidiFormatter** trong AndroidX, SwiftUI/UIKit hỗ trợ natural text direction/Unicode bidi theo text view; kiểm lại với screen reader.

### 16.3. Pseudolocalization chưa phải bản dịch thật

Android hỗ trợ pseudo locales **en-XA** (ký tự có dấu + text expansion) và **ar-XB** (mô phỏng RTL) để tìm hardcoded text, clipping và layout direction issues; xem [Android — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales). Xcode có các **pseudolanguages** như **Double-Length, Right-to-Left, Bounded String**; xem [Apple — Preparing your interface for localization](https://developer.apple.com/documentation/xcode/preparing-your-interface-for-localization).

### 16.4. Thử gì ở en-XA và ar-XB?

| Chế độ | Câu hỏi kiểm thử |
|---|---|
| **Android en-XA** | Nút có rộng đủ? Hardcoded “Save” có còn nguyên? Template ghép mảnh có dấu ngoặc lộn xộn? |
| **Android ar-XB** | Icon back/chevron, tab order, image direction và mixed-script output đúng? |
| **Xcode Double-Length** | Dynamic Type, dialogs, buttons và accessibility labels có bị cắt không? |
| **Xcode Right-to-Left** | Layout/focus/gesture back có phù hợp dù chưa dịch tiếng Ả Rập thật? |
| **Xcode Bounded String** | Chuỗi nào còn hardcoded hoặc không được localize? |

### 16.5. Không dùng giả lập RTL để duyệt ngôn ngữ Arabic

Pseudo RTL chỉ kiểm **layout**; không kiểm được toàn bộ **ngữ pháp Arabic, plural forms, font shaping, nội dung culturally appropriate**. Khi phát hành Arabic/Hebrew cần **dịch do người phù hợp review và real-device linguistic QA**.

## 17. Bối cảnh dịch và sự nhập nhằng của từ ngắn

### 17.1. Cùng từ “Draft” nhưng hai ngữ nghĩa

- **notes.editor.status.draft**: “Bản nháp” của ghi chú.
- **payments.invoice.status.draft**: “Hóa đơn nháp” nếu app có payment.
- **messages.compose.action.draft**: động từ lưu nháp.

Nếu chỉ dùng **draft** cho cả ba, translator có thể chọn danh từ trong chỗ cần động từ. **Semantic keys** và **comments** phải chứa role/context, không chỉ hình thức câu tiếng Anh.

### 17.2. Keys cho error theo nguyên nhân, không theo mã HTTP

Không tự dùng **error.500** = “Server is broken”; **HTTP 500** có thể xảy ra ở nhiều operations. Tạo messages theo product action như **notes.sync.error.server_unavailable**, **account.login.error.try_again** và ánh xạ lỗi domain. Một cùng mã HTTP nhưng một luồng có retry, luồng khác phải liên hệ support thì thông điệp khác nhau.

### 17.3. Giữ tham chiếu UI cho translator

Bộ resource contract có thể kèm **redacted screenshot hoặc screenshot ID**, feature owner, độ dài mong muốn và có phải action nguy hiểm không. Người dịch cần hiểu “Save” nghĩa lưu ghi chú, không phải “tiết kiệm”; có thể thay ngữ pháp theo ngôn ngữ chứ không ép dịch từng từ.

### 17.4. Context có thể đổi theo thiết kế sản phẩm

Nếu product đổi nút **“Delete permanently”** thành **“Move to trash”**, đó là **đổi semantics/hành vi**, phải review key. Nếu chỉ đổi **“Save note”** thành **“Save”** nhưng vẫn cùng action, giữ key và đánh dấu translations **review-needed**; không xóa catalog rồi tạo tất cả keys mới.

## 18. Kiểm tra fallback và thiếu bản dịch

### 18.1. Default resource không phải một giấy phép bỏ sót

Android có thể fallback về **res/values** khi locale-specific resource thiếu; iOS có thể hiện source/default/key tùy lookup. App vẫn mở được nhưng người dùng có thể thấy **trộn Vietnamese/English**. Release gate cần kiểm **missing translation coverage** thay vì chỉ đòi không crash.

### 18.2. Cố tình không dịch khác bỏ sót

**brand_name=FieldNotes** có thể là **no-translate** có lý do; **notes.delete.confirm.action** thiếu English là defect về coverage. Contract cần trường **doNotTranslateReason**/owner; đừng lấy việc text bằng nhau ở hai locales làm bằng chứng translator đã review.

### 18.3. Locale fallback là một product requirement

Nếu app hỗ trợ vi/en nhưng thiết bị ưu tiên **fr-CA**, hành vi cụ thể phụ thuộc hệ điều hành, danh sách preferred languages và fallback resources. Thực hiện **test trên Android/iOS** cho cả **fr-CA với English secondary preferred** và **fr-CA không có supported secondary**, không tự áp quy tắc một OS cho OS kia.

### 18.4. Bản dịch thiếu key nhưng UI không crash vẫn là issue

Một nút destructive hiển thị raw key **notes.delete.confirm.action** có thể khiến user không hiểu hành vi, dù app không crash. Severity cao theo user harm. Đối với text trang trí ít quan trọng có thể có **waiver với owner/deadline**, nhưng không đổi tên issue thành “not a bug” chỉ vì fallback.

## 19. Fixture FieldNotes: một inventory 20 khóa có vòng đời rõ

Từ đây đến mục 28 là **tình huống tổng hợp độc lập của bài học này**, không dùng dữ liệu từ bất kỳ bài FieldNotes khác. Product hỗ trợ **vi (source/default)** và **en**; hai ứng dụng Android/iOS cùng triển khai semantic-key contract nhưng **mỗi bên có artifact native riêng**. Inventory chỉ mô phỏng trạng thái và có lỗi được cài cố ý cho người học phát hiện, **không phải file resources thực tế đã được xuất bản**.

### 19.1. Mười sáu khóa active/translatable

| ID | Canonical key | Source Vietnamese | Vai trò / argument |
|---|---|---|---|
| **K01** | **notes.editor.action.save** | Lưu ghi chú | CTA; không argument. |
| **K02** | **notes.editor.action.save_a11y** | Lưu ghi chú hiện tại | Icon-only accessibility label. |
| **K03** | **notes.list.empty.title** | Chưa có ghi chú | Empty state heading. |
| **K04** | **notes.list.empty.body** | Tạo ghi chú đầu tiên để bắt đầu. | Empty state body. |
| **K05** | **notes.sync.state.pending** | Đang chờ đồng bộ | Status. |
| **K06** | **notes.sync.error.offline** | Không có kết nối mạng. | Error. |
| **K07** | **notes.delete.confirm.title** | Xóa ghi chú này? | Destructive dialog title. |
| **K08** | **notes.delete.confirm.cancel** | Giữ lại | Cancel CTA. |
| **K09** | **notes.sync.completed_count** | Đã đồng bộ {count} ghi chú | **count: Int**, plural. |
| **K10** | **notes.list.count** | {count} ghi chú | **count: Int**, plural. |
| **K11** | **notes.share.invited_by** | Được chia sẻ bởi {actorName} | **actorName: String**. |
| **K12** | **notes.search.placeholder** | Tìm ghi chú | Search hint. |
| **K13** | **notes.editor.validation.empty** | Nhập nội dung ghi chú trước khi lưu. | Validation error. |
| **K14** | **notes.delete.confirm.action** | Xóa ghi chú | Destructive CTA, **P0**. |
| **K15** | **notes.share.import.error_a11y** | Không thể nhập ghi chú được chia sẻ | Accessibility error, **P0**. |
| **K16** | **notes.settings.language.helper** | Ngôn ngữ hiển thị của ứng dụng | Settings helper, lower risk. |

**Các dấu {count} và {actorName} trong bảng là ký hiệu schema cấp thiết kế**, không phải literal được đưa nguyên vào Android strings.xml hoặc iOS generated catalog. Ở Android dùng positional printf/plurals phù hợp; iOS dùng typed interpolations/variants. Không đưa cùng một syntax format vào mọi platform mà chưa verify.

### 19.2. Bốn khóa ngoài phạm vi dịch active

| ID | Key | Lifecycle | Vì sao không tính vào coverage bản dịch mới |
|---|---|---|---|
| **K17** | brand.name | **NO_TRANSLATE** | Tên thương hiệu FieldNotes cố ý giữ nguyên. |
| **K18** | protocol.sync.schema_version | **MACHINE_ONLY** | Mã version sync; tốt nhất không nằm UI resource. |
| **K19** | notes.old.dialog.save | **DEPRECATED** | Màn cũ đã bỏ, cần kiểm references trước khi xóa. |
| **K20** | notes.old.list.nothing | **DEPRECATED** | Key cũ đã được K03/K04 thay thế. |

**K18** là ví dụ mã machine contract: nếu vẫn nằm registry nội bộ thì có lifecycle riêng, **không nên xuất qua translation pipeline**. Nó không phải trường **translatable=false** để tự biến mã protocol thành chuỗi UI.

### 19.3. Trạng thái locale trong fixture

- **Vietnamese source:** Có đủ **K01–K16**, schema placeholders hợp lệ.
- **English target:** Có entries **K01–K13**; **K14–K16 bị thiếu**.
- **K09 English:** Entry có mặt nhưng bị **sai loại placeholder**: nhận dạng count thành String thay vì Int trong platform resource mapping; cần sửa cả Android/iOS theo schema tương ứng.
- **K01–K08, K10–K13 English:** Giả định đã dịch và validator không phát hiện lỗi kiểu dữ liệu, chưa chứng minh quality linguistics/real device.
- **K17–K20:** Không tham gia denominator active/translatable.

Đây là **fixture logic ở cấp canonical inventory**. Khi triển khai thật, chạy coverage riêng cho **Android resource set** và **iOS String Catalog/table**, đừng tưởng chỉ kiểm registry là hai binaries chắc chắn đóng gói đúng.

## 20. Tính translation coverage và validity

### 20.1. Đếm đúng mẫu số

Inventory tổng **20 IDs** = **16 active translatable + 1 no-translate + 1 machine-only + 2 deprecated**. Denominator translation coverage của release **=16**; không lấy 20 làm mẫu số rồi chấm 13/20 sai mục đích.

### 20.2. Presence coverage cho English

English có mặt **13/16 =81,25%** keys active; còn **3/16=18,75%** missing. Đây là **entry presence**, không phải chất lượng translation.

### 20.3. Type-valid coverage

K09 có bản English nhưng **placeholder sai**. Chỉ **12/16=75%** entries vừa present vừa type-valid trong fixture. Có **1 invalid-present** và **3 missing**. Không trộn **13 present** với **12 valid** trong báo cáo; đếm type mismatch **một lần**, không vừa coi missing vừa coi invalid.

### 20.4. Gate theo rủi ro

K14 **Delete** và K15 **accessibility error** missing là **release blockers** theo quy định học phần; K09 placeholder type mismatch là **runtime/linguistic blocker**. K16 helper thiếu có thể là medium/low tùy policy nhưng **không biến 75% valid thành PASS**. K17 brand no-translate không phải issue; K19/K20 deprecated chỉ được xóa sau khi reference audit.

### 20.5. Sau khi sửa

Nếu nhóm thêm **K14–K16** và sửa **K09**, English đạt **16/16 present và 16/16 type-valid =100%** trong fixture. Nhưng đó **chưa chứng minh** RTL/text clipping/grammar/VoiceOver đã PASS; phải có screenshot, device and linguistic review cho locale hỗ trợ.

## 21. Tách key khỏi code: ví dụ state machine song song

### 21.1. Android Kotlin: domain khác presentation

~~~kotlin
// Domain module: không biết ngôn ngữ hoặc Android Context.
sealed interface SyncState {
    data object Pending : SyncState
    data class Completed(val count: Int) : SyncState
    data object Offline : SyncState
}

// Presentation layer: chỉ ánh xạ trạng thái sang resource/typed args.
sealed interface UiText {
    data class Simple(val resId: Int) : UiText
    data class Quantity(val resId: Int, val count: Int) : UiText
}

fun SyncState.toUiText(): UiText = when (this) {
    SyncState.Pending -> UiText.Simple(R.string.notes_sync_state_pending)
    is SyncState.Completed ->
        UiText.Quantity(R.plurals.notes_sync_completed_count, count)
    SyncState.Offline -> UiText.Simple(R.string.notes_sync_error_offline)
}

@Composable
fun SyncLabel(value: UiText) {
    val text = when (value) {
        is UiText.Simple -> stringResource(value.resId)
        is UiText.Quantity ->
            pluralStringResource(value.resId, value.count, value.count)
    }
    Text(text)
}
~~~

Code là **outline kiến trúc**, cần imports, Android resource module và kiểm library versions khi build thực; không phải code đã chạy. Quan trọng là **SyncState.Completed(count)** không lưu localized sentence, và **when** explicit giúp compiler/reviewer biết trạng thái nào còn thiếu UI mapping. Nếu muốn domain module không phụ thuộc **R**, đặt mapper trong presentation Android module.

### 21.2. iOS Swift: enum ổn định và lookup lúc render

~~~swift
import Foundation

enum SyncState {
    case pending
    case completed(count: Int)
    case offline
}

func text(for state: SyncState) -> String {
    switch state {
    case .pending:
        return String(
            localized: "notes.sync.state.pending",
            defaultValue: "Đang chờ đồng bộ",
            comment: "Sync operation is pending."
        )
    case .completed(let count):
        return String(
            localized: "notes.sync.completed_count",
            defaultValue: "Đã đồng bộ \(count) ghi chú",
            comment: "Number of notes successfully synchronized."
        )
    case .offline:
        return String(
            localized: "notes.sync.error.offline",
            defaultValue: "Không có kết nối mạng.",
            comment: "Shown when sync cannot start due to missing network."
        )
    }
}
~~~

Trong app SwiftUI, nên đảm bảo **presentation reevaluates** khi locale/scene context thay đổi. Nếu tạo Strings ở init rồi cache vĩnh viễn, việc thay preferred app language sẽ không tự làm các Strings đã render bằng locale cũ biến thành locale mới.

### 21.3. API payload không nhận localized message làm trạng thái

~~~json
{
  "operationId": "op-001",
  "ownerId": "USER-A",
  "syncState": "COMPLETED",
  "syncedCount": 3
}
~~~

Đây là **fixture API payload**. Android/iOS hiển thị vi **“Đã đồng bộ 3 ghi chú”** hoặc en **“Synced 3 notes”** từ cùng machine data. Nếu server gửi error code khác, mapper ánh xạ theo **error type và task context**, không cần server lưu full localized text của user.

## 22. Quản trị resource key theo vòng đời sản phẩm

### 22.1. Các trạng thái nguồn lực

| State | Ý nghĩa | Hành động |
|---|---|---|
| **PROPOSED** | Có request cho UI text mới | Owner định nghĩa meaning/context/arguments. |
| **ACTIVE** | Key được code sử dụng và localize | Required trong default và target locales. |
| **REVIEW_NEEDED** | Source copy/semantics/context thay đổi | Translator/reviewer kiểm lại bản dịch. |
| **DEPRECATED** | Không còn caller trong planned release | Search code, dynamic refs và backward compatibility trước xóa. |
| **RETIRED** | Đã qua release/dependency audit, đủ điều kiện loại | Xóa có changelog, preserve translation memory nếu cần. |
| **NO_TRANSLATE** | Bất biến theo brand/chỉ thị sản phẩm | Giữ lý do, không chấm là missing translation. |

### 22.2. Đổi copy không nhất thiết đổi key

**notes.list.empty.body** đổi Vietnamese từ “Tạo ghi chú đầu tiên để bắt đầu.” thành “Chạm + để viết ghi chú đầu tiên.” vẫn là cùng mục đích UI nhưng cần **review English** và khả năng text overflow. Không tự xóa/rename key mỗi lần product writer đổi dấu câu.

### 22.3. Đổi hành vi thì có thể cần key mới

Nếu **notes.delete.confirm.action** từng xóa vĩnh viễn nhưng nay chỉ chuyển vào Trash, semantic ID **notes.trash.move.action** hợp lý hơn. Key cũ có thể còn dùng ở flow xóa vĩnh viễn; cần quản trị cả hai, tránh một bản dịch “Delete” bị tái sử dụng với hành vi ngược.

### 22.4. Không dọn keys bằng grep duy nhất

Một key có thể được dùng trong **XML menus, notification channel labels, SwiftUI/Storyboard, App Shortcuts, widgets, Share Extension, runtime code**. Trước khi xóa K19/K20 cần kiểm code/artifact references và translation export, không chỉ tìm một literal trong main Activity.

### 22.5. Chuyển sang feature tables không phá IDs

Android có thể tách **res/values/notes_strings.xml** và **account_strings.xml** nhưng resource names giữ. iOS chuyển entries từ **Localizable.xcstrings** sang **Notes.xcstrings** sẽ ảnh hưởng **table lookup** và code calls, phải lên kế hoạch rename/move, không chỉ kéo chuỗi giữa hai catalog rồi báo hoàn thành.

## 23. Quy tắc translation review và ngữ cảnh thuật ngữ

### 23.1. Glossary sản phẩm

| Thuật ngữ miền | Vietnamese UI gợi ý | English UI gợi ý | Ghi chú |
|---|---|---|---|
| **Note** | Ghi chú | Note | User-generated content, không mặc định là message. |
| **Draft** | Bản nháp | Draft | Chưa lưu/đồng bộ theo state cụ thể. |
| **Sync** | Đồng bộ | Sync | Khác Backup; không dùng thay cho upload đơn thuần. |
| **Pending sync** | Chờ đồng bộ | Waiting to sync | Chưa có ACK, không nói “Saved to cloud”. |
| **Saved locally** | Đã lưu trên thiết bị | Saved on device | Khác “Đã đồng bộ”. |
| **Delete** | Xóa | Delete | Phải xác định irreversible/trash. |
| **Move to trash** | Chuyển vào thùng rác | Move to Trash | Không dùng key “Delete permanently”. |
| **Shared by** | Được chia sẻ bởi | Shared by | Actor name là placeholder typed String. |

Glossary là **sản phẩm-specific proposal** cần language review, không phải quy tắc dịch áp dụng mọi ngành. Bản dịch UI phải cân nhắc tone, space và accessibility.

### 23.2. Context cho người dịch

Nên cung cấp **feature, mock screenshot đã redact, character count (guidance), meaning of variables, if destructive, audience, device**, cùng câu ví dụ. Nếu chỉ xuất bảng **key; English; Vietnamese** không có context, nhiều từ ngắn **Open/Close/Draft/Save** khó dịch chính xác.

### 23.3. Reviewer hai chiều

Translator kiểm **linguistic quality**, developer kiểm **placeholders/key IDs/resource build**, QA kiểm **UI behavior/accessibility**, product owner xác nhận **semantics**. Không buộc translator sửa logic enum, cũng không để programmer tự ý rút ngắn bản dịch làm sai ý nghĩa chỉ vì button clipping.

### 23.4. Bảo vệ nguồn và tránh rò rỉ dữ liệu

Không đưa **user note text, API credentials, customer screenshots** vào tệp gửi translation vendor; sử dụng synthetic samples. Nếu dùng dịch máy/AI, kiểm **quyền dữ liệu, confidentiality, proofreading, hallucinated placeholders và thuật ngữ**. Tự động dịch không thay sign-off của người chịu trách nhiệm sản phẩm khi text có ảnh hưởng pháp lý/bảo mật.

## 24. Di trú hardcoded strings theo feature, không thay toàn bộ trong một commit

### 24.1. Các bước refactor nhỏ

1. Chọn **feature Notes Editor**; lập inventory mọi UI strings, accessibility labels, error dialogs, notifications và text trong extension.
2. Xác định **canonical IDs** và metadata, phân loại translatable/brand/machine-only.
3. Tạo source **vi** và target **en** bằng resource files/catalog, có comments.
4. Thay **hardcoded Text/Button/snackbar** bằng resolver native API, giữ domain states.
5. Chuyển các câu có số sang **plurals/typed format**; không nối chuỗi.
6. Test ngôn ngữ **vi/en**, count 0/1/2, fallback **fr-CA**, text expansion và screen reader.
7. Lint **missing/duplicate/placeholder mismatches**, review screenshots và translation status.
8. Release theo feature flag/milestone nếu cần; capture errors từ beta, bổ sung missing keys trước mở rộng.

### 24.2. Không dùng search-and-replace mù

Một literal **“Save”** có thể xuất hiện trong **Save note, Save account settings, Save money**. Phải xác nhận **intent** trước khi trỏ tất cả đến **notes.editor.action.save**. Gộp sai có thể dẫn đến dịch sai dù code build PASS.

### 24.3. Snapshot và rollback

Mỗi feature migration phải giữ **catalog diff, old→new mapping, removed key list và screenshots**. Nếu có lỗi severe, cần biết rollback **source commit + resource catalog** nào tương ứng, không deploy code mới với old translation artifacts sai contract.

### 24.4. Khi dùng nhiều module hoặc ứng dụng đa nền tảng

Android library resources có thể có **name collisions** với app/SDK, nên dùng prefix/feature namespace; iOS app, extensions, frameworks có **bundles** khác nhau, cần trỏ đúng table/bundle. Flutter/React Native cũng phải có **localization key contract**, không mặc định lấy Android resources chạy thẳng trên iOS. Dùng generated mapping/artifact review nếu cần và giữ platform-specific strings cho permission prompts/extension text.

## 25. Checklist tự động hóa: từ inventory tới binary

### 25.1. Key contract registry

Một nhóm có thể duy trì YAML/JSON schema sinh ra từ **canonical inventory** để tạo **Android/iOS resource mapping**, nhưng phải tránh sinh ra hai dạng text rồi lại sửa thủ công ở hai nơi không đồng bộ. Ví dụ sau là **mô hình tài liệu**, không phải file ngoài nhiệm vụ đã được tạo:

~~~yaml
catalogVersion: 1
sourceLocale: vi
supportedLocales: [vi, en]
keys:
  - id: notes.sync.completed_count
    lifecycle: ACTIVE
    translatable: true
    feature: NotesSync
    context: "Result after acknowledged server synchronization"
    arguments:
      - name: count
        type: integer
        min: 0
    pluralBy: count
    androidName: notes_sync_completed_count
    iosTable: Notes
  - id: notes.delete.confirm.action
    lifecycle: ACTIVE
    translatable: true
    feature: NotesDelete
    context: "Destructive confirmation action, deletes current note"
    arguments: []
    androidName: notes_delete_confirm_action
    iosTable: Notes
~~~

**Đây chỉ là schema định hướng**, không có tool đã được thực thi để compile/validate. Quy trình dự án thật cần xác định **source of truth, code generation constraints, change review và translation platform handoff**; không tự ghi “đã kiểm contract” chỉ vì nhìn YAML thấy đẹp.

### 25.2. Static checks hữu ích

| Check ID | Điều kiện | Expected |
|---|---|---|
| **V01** | Key unique/canonical normalized | Không có collision/ngữ nghĩa trùng sai. |
| **V02** | Android XML parse & resource compile | Syntax/escaping hợp lệ. |
| **V03** | iOS String Catalog build/extraction | Typed values/tables đúng, keys có entry. |
| **V04** | Source/target key coverage | Không missing critical active keys. |
| **V05** | Placeholder parity | Tên/kiểu/vị trí/quantity của mỗi locale hợp schema. |
| **V06** | Plural variants | Locale có đủ categories cần cho meaningful numbers. |
| **V07** | Hardcoded UI string scanner | Phát hiện mới, trừ allowlist có owner. |
| **V08** | Deprecated references | Không xóa key còn được main app/widget/extension dùng. |
| **V09** | Pseudo-locale screenshots | Không clipping/missing extraction trên core screens. |
| **V10** | Accessibility locale sweep | Label/hint/destructive actions đúng ngôn ngữ. |

### 25.3. Scanner không được đánh dấu mọi literal là UI

Static scanner gặp **"COMPLETED"**, **"op-001"**, **"notes.editor.action.save"** hoặc URL đều là String literals nhưng **không cần dịch**. Một rule hữu ích chỉ nhắm **UI sinks** như Text/Button/accessibility/snackbar/notification builders, có allowlist/ownership. Ngược lại, không bỏ qua **error message** tạo trong helper chỉ vì nó không nằm trực tiếp trong composable.

### 25.4. Trích xuất keys động là rủi ro thực

Xcode extraction dựa vào localizable APIs/literals; Android R.string có compile-time references. Một generic API nhận **string key từ server** có thể không nằm trong catalog, hoặc server có thể điều khiển UI không kiểm. Nếu business cần dynamic content catalog, dùng **whitelisted key enum + source registry được build kiểm tra**, không nhận tùy ý chuỗi từ network làm resource identifier.

### 25.5. Các lệnh để áp dụng trong dự án thật (không chạy ở STEP 4)

~~~bash
# Gợi ý workflow, không phải lệnh đã thực thi trong bài:
# Android: lint/build resource packaging bằng task phù hợp variant.
./gradlew :app:lintRelease
./gradlew :app:assembleRelease

# iOS: build scheme và xem diagnostics trong Xcode/CI thật.
xcodebuild -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -configuration Release \
  -destination "generic/platform=iOS" \
  build
~~~

Các lệnh phụ thuộc **project thật, Xcode/macOS/Gradle/dependencies/signing**; việc bài học cung cấp syntax không đồng nghĩa commands đã chạy hay pass. Không yêu cầu người học chạy CI trong thư mục chứa những file lesson hiện tại.

## 26. Thiết kế validation oracle thay vì “có bản dịch là đạt”

### 26.1. Phân biệt bốn tầng kiểm thử

1. **Key presence:** English có K14 không?
2. **Placeholder validity:** K09 count: Int có được định dạng đúng trong en không?
3. **Linguistic correctness:** English có số ít/số nhiều/ý nghĩa destructive đúng không?
4. **Rendered behavior:** Trên Android/iOS, text có hiển thị đầy đủ, accessibility đọc đúng, chuyển locale không mất draft không?

Một tầng PASS không suy tầng khác PASS. Nếu resources compile nhưng VoiceOver đọc raw key, tổng thể chưa đạt.

### 26.2. Một bộ oracle count 0/1/2/5

| Locale | count=0 | count=1 | count=2 | count=5 |
|---|---|---|---|---|
| **vi** | Đã đồng bộ 0 ghi chú | Đã đồng bộ 1 ghi chú | Đã đồng bộ 2 ghi chú | Đã đồng bộ 5 ghi chú |
| **en** | Synced 0 notes | Synced 1 note | Synced 2 notes | Synced 5 notes |

Bảng là **expected language output** cho fixture của **K09 sau khi sửa**, không phải giá trị đã được render từ Android/iOS binary. Nếu product yêu cầu UX empty state riêng cho 0, cần định nghĩa key/branch presentation tách biệt.

### 26.3. Đúng type không có nghĩa đúng thứ tự

Thông điệp hai arguments actorName/count phải cho phép **đảo tham số** phù hợp ngữ pháp. Kiểm bản en sau dịch giữ **actorName** đúng người và **count** đúng số ghi chú; nếu hiển thị “3 shared by 2” thì vẫn sai dù String formatter không crash.

### 26.4. Nội dung cần làm an toàn

Một tên user **<script>**, ký tự emoji hoặc Hebrew/Arabic không được làm view crash, chèn HTML thực thi hay phá tính toàn vẹn ID. Test render **plain text, bidi isolation và truncation policy**, không trộn security escaped content vào database gốc.

### 26.5. Có kết quả từ emulator chưa thay device QA

Android emulator pseudo-locale và Xcode previews phát hiện nhiều vấn đề layout, nhưng **TalkBack/VoiceOver, system notifications, permission prompts, Activity/Scene lifecycles, share extensions** nên được kiểm trên thiết bị/OS thực theo audience. Không ghi full production localization PASS chỉ vì snapshot emulator đẹp.

## 27. Release gate quốc tế hóa cho FieldNotes

### 27.1. Đặt điều kiện trước khi xem lỗi

| Gate | Điều kiện mandatory | Lý do |
|---|---|---|
| **G01** | **16/16 active keys có source vi** | Default UI không hiện raw key. |
| **G02** | **16/16 present và type-valid ở en** | Không missing/format crash. |
| **G03** | **K09 plural 0/1/2/5 đúng** trên Android/iOS | Số lượng chính xác, ngữ pháp đúng. |
| **G04** | **K14 destructive action và K15 accessibility error đúng en** | Không đánh đổi an toàn/tiếp cận. |
| **G05** | No severe clipping/RTL regressions ở core UI | Text expansion, back semantics. |
| **G06** | Locale switch không mất draft/owner-state | Data integrity/lifecycle. |
| **G07** | Required localization smoke tests **≥95% executed và ≥95% pass among executed** | Tránh bỏ qua các kiểm thử chưa chạy. |
| **G08** | Catalog/artifact mapping và reviewer sign-off | Không sai Android/iOS bundle/table. |

### 27.2. Release gate thực dụng

Coverage có thể là **một thước đo hỗ trợ**, nhưng G04 là **P0**. Nếu 99/100 strings đã dịch mà nút **Delete account** thiếu/sai, không được GO chỉ bằng **99%**. Mục đích của hard gate là bảo vệ người dùng, không phải tạo KPI ảo.

### 27.3. Staged rollout và telemetry

Sau khi qua unit/device/linguistic QA, có thể phát beta giới hạn và theo dõi **missing key reports, format exceptions, language-specific crashes, task completion, screen reader feedback** mà **không log note body, email hoặc device fingerprint trái phép**. Nếu phát hiện issue trên en, dùng artifact ID và locale state để tái hiện, không suy mọi người dùng English gặp.

### 27.4. Nghiêm cấm “fix bằng cách đổi status QA”

Một test không chạy vì thiếu thiết bị là **BLOCKED**, không phải PASS. Một translation missing là **FAIL**, không phải **NOT_APPLICABLE** nếu locale en nằm trong supported languages. Nếu muốn bỏ hỗ trợ en hoặc một feature, phải qua **formal scope/product change** và thông báo đúng, không sửa denominator sau khi đo để đạt threshold.

## 28. Một lần đánh giá smoke giả định: 16 ca S01–S16

Đây là **kết quả HYPOTHETICAL_RESULT**, phục vụ tính toán, hoàn toàn tách biệt với 60 acceptance test designs ở mục 29. Không có Android/iOS build, Xcode String Catalog output, device tests hay translator review thật đã xảy ra.

| ID | Smoke validation theo fixture | Outcome |
|---|---|---|
| **S01** | Vietnamese source present K01–K16 | **PASS** |
| **S02** | English active translation presence complete | **FAIL**: 13/16 |
| **S03** | K09 English typed placeholder count: Int | **FAIL**: sai kiểu |
| **S04** | K14 Delete + K15 accessibility English both present | **FAIL**: đều thiếu |
| **S05** | K17 brand excluded from translation coverage with reason | **PASS** |
| **S06** | K18 protocol ID unchanged across locales | **PASS** |
| **S07** | Android K10 notes.list.count plural test 0/1/2 | **PASS**: K10 hợp lệ, không suy K09 đã được sửa. |
| **S08** | iOS K10 notes.list.count plural test 0/1/2 | **PASS**: kiểm K10 trên đúng catalog; K09 vẫn phải sửa. |
| **S09** | Android locale switch preserves offline N01 | **PASS** |
| **S10** | Xcode Double-Length pseudo UI has no core clipping | **PASS** |
| **S11** | Android ar-XB test shows correct critical navigation RTL | **PASS** |
| **S12** | Domain SyncState maps explicit resource IDs | **PASS** |
| **S13** | Redacted translation screenshots without user PII | **PASS** |
| **S14** | English VoiceOver K15 error checked on target iPhone | **BLOCKED**: thiết bị chưa có |
| **S15** | Push notification locale after app language switch | **NOT_RUN** |
| **S16** | iOS Share Extension localized error after relaunch | **NOT_RUN** |

**Chú ý S07/S08:** Hai test này kiểm **key K10 có schema hợp lệ** trên Android/iOS trong fixture, **không kiểm K09**. Việc K10 PASS không sửa được finding S03 cho K09; khi kiểm release thật, mọi test phải gắn **đúng artifact ID** và scope, không kết luận key khác đã PASS vì dùng chung subsystem.

### 28.1. Đếm outcome

**Planned 16**; **PASS 10** (S01, S05–S13); **FAIL 3** (S02–S04); **BLOCKED 1** (S14); **NOT_RUN 2** (S15–S16). **Executed=PASS+FAIL=13**.

### 28.2. Tính các tỷ lệ

\[
\mathrm{ExecutionCoverage}=13/16\times100\%=81{,}25\%.
\]

\[
\mathrm{PassAmongExecuted}=10/13\times100\%\approx76{,}92\%.
\]

\[
\mathrm{PassAmongPlanned}=10/16\times100\%=62{,}50\%.
\]

Nếu sai lầm tính **BLOCKED vào executed**, coverage báo sai **14/16=87,50%**, vẫn không đạt nhưng đã **thổi phồng** số ca được thực thi.

### 28.3. Kết luận fixture release

**NO-GO**: G02 thiếu 3 English keys và K09 invalid; G04 P0 K14/K15 missing; G07 coverage 81,25% và pass 76,92% đều dưới 95%; S14 BLOCKED/S15–S16 NOT_RUN thuộc release scope. S07/S08 không thể đổi S03 thành PASS vì không cùng actual catalog artifact.

### 28.4. Nhánh RC02 độc lập

Nếu **RC02** thực sự có **16/16 source/target keys valid, 16/16 smoke tests executed/PASS, Android/iOS pseudo+VoiceOver+extension/notification behavior verified, không P0 và reviewer sign-off**, thì có thể **đề xuất GO** theo policy giả định. Không ghi đè lịch sử RC01 hoặc coi code merge là actual pass; cần run/build IDs và evidence mới.

## 29. Ma trận 60 ca nghiệm thu E01–E60

**E01–E60 là test designs**, chưa có execution run, device screenshots hay binary artifacts. Chúng khác với **16 smoke outcomes giả định** ở mục 28. Khi biến thành CI/manual test, cần thêm **key ID, platform, locale, OS/device, build, setup, actual text, evidence, outcome và reviewer**. Một test negative có thể PASS khi hệ thống **phát hiện và chặn nội dung không hợp lệ**.

| ID | Điều kiện/đối tượng kiểm tra | Expected / oracle |
|---|---|---|
| **E01** | UI có hardcoded **“Lưu ghi chú”** | Scanner báo key cần tách hoặc allowlist có lý do. |
| **E02** | Literal **"COMPLETED"** trong domain enum | Giữ machine code, không tự đưa vào translation. |
| **E03** | Note body user nhập tiếng Việt khi đổi app sang en | Nội dung user không bị tự dịch/thay đổi. |
| **E04** | Kotlin UI label và SwiftUI label cùng chức năng | Trỏ cùng canonical meaning dù platform names khác. |
| **E05** | Hai **“Save”** khác nghĩa | Tách semantic keys theo action context. |
| **E06** | Key **button_3** và **dialog_text_1** | Reject generic positional IDs thiếu meaning. |
| **E07** | Source copy thay đổi nhưng intent giữ nguyên | Giữ semantic ID, đánh dấu translation review-needed. |
| **E08** | Delete chuyển thành Move to Trash | Reevaluate/new semantic key, không reuse destructive meaning sai. |
| **E09** | K01 Android mapping | **notes_editor_action_save** và matching catalog source. |
| **E10** | K01 iOS mapping | **notes.editor.action.save**, đúng table/bundle. |
| **E11** | Android default values thiếu K07 | Static check missing default, không dựa vào values-en. |
| **E12** | English values-en thiếu K14 | Missing translation FAIL, không coi fallback là hoàn tất. |
| **E13** | Android same resource ID ở files của cùng locale | Detect duplicate/overlap theo resource merger. |
| **E14** | XML text chứa raw ampersand trong file | Escape hợp lệ, resource build không lỗi. |
| **E15** | Brand FieldNotes giữ nguyên | K17 no-translate có lý do, không tính missing. |
| **E16** | Protocol key K18 được translator đề nghị dịch | Không dịch machine contract, không vào localization denominator. |
| **E17** | Xóa K19/K20 ngay khi main screen đổi | Audit callers/extensions/notifications trước retire. |
| **E18** | AppCompat per-app language đổi vi→en | Compose UI re-resolves; draft không mất. |
| **E19** | Host Compose không dùng AppCompatActivity nhưng gọi AppCompatDelegate | Flag integration requirement, test đúng AppCompat setup. |
| **E20** | iOS SwiftUI Text literal xuất hiện trong catalog | Xcode localizable extraction khi dùng đúng API. |
| **E21** | iOS String(localized:) có explicit semantic key/defaultValue | Runtime lookup đúng key/source locale. |
| **E22** | SwiftUI Text(String runtime) được nghĩ tự lookup literal | Kiểm initializer/lookup semantics, không giả trích xuất. |
| **E23** | Xcode source code tạo key bằng dynamic concatenation | Extractor không mặc nhiên tìm ra tất cả entries. |
| **E24** | iOS Notes catalog chuyển table nhưng caller vẫn default | Test wrong-table lookup/fallback, sửa reference. |
| **E25** | String Catalog comment thiếu context cho **“Draft”** | Translator review yêu cầu bổ sung role/use case. |
| **E26** | K09 Vietnamese count 0/1/2 | **0/1/2 ghi chú**, có định dạng và message đúng. |
| **E27** | K09 English count=1 | **Synced 1 note**, không “1 notes”. |
| **E28** | K09 English count=2 | **Synced 2 notes**. |
| **E29** | Count=0 muốn empty-state headline | Dùng product empty state key, không ép plural zero. |
| **E30** | K09 translated format nhận String thay vì Int | Placeholder schema validation FAIL. |
| **E31** | notes.share.summary vi name/count theo vị trí 1/2 | Types **String/Int** giữ đúng, format không crash. |
| **E32** | notes.share.summary English đảo count và name | Đúng thứ tự, không ghép từng mảnh dịch. |
| **E33** | Count bị viết như raw **"12,345"** trong backend storage | Từ chối display number as source of truth; giữ numeric. |
| **E34** | Ngày UTC hiển thị theo locale/region/time zone | Format theo settings, không hardcode dd/MM/yyyy cho tất cả. |
| **E35** | Tiền tệ hoặc attachment size được nối đơn vị raw | Dùng formatter/policy phù hợp, không chỉ nối suffix. |
| **E36** | Android Compose pluralStringResource count truyền một lần khi có %1$d | Fix count selector + typed format argument. |
| **E37** | Actor name chứa dấu ngắt dòng, RTL, emoji, markup | Text render an toàn, không execute user-provided markup. |
| **E38** | USER-A logout, USER-B login, callback A về locale en | Owner isolation giữ, locale không làm leak/corrupt state. |
| **E39** | Locale vi→en khi dialog lỗi offline đang mở | UI hiển thị nội dung đúng locale mới theo app behavior. |
| **E40** | Chuỗi tiếng Việt bị cache trong ViewModel sau đổi en | Invalidate/re-resolve presentation, không lưu localized String lâu dài. |
| **E41** | Android en-XA trên nút Save | Text expansion không clipping/block action. |
| **E42** | Android ar-XB trong navigation | Back icons/order và UI direction phù hợp. |
| **E43** | Xcode Double-Length + Dynamic Type lớn | Core controls vẫn đọc được và thao tác được. |
| **E44** | RTL UI chứa email và ID Latin | Bidi isolation, copy/select không đổi underlying data. |
| **E45** | Icon thương hiệu bị mirror khi bật RTL | Không mirror asset không mang directional meaning. |
| **E46** | VoiceOver đọc raw **notes.editor.action.save_a11y** | Missing/wrong lookup FAIL, phải đọc semantic label. |
| **E47** | TalkBack đọc nhãn nút chỉ có icon bằng tiếng English | Đúng English locale và semantics, không đọc resource name. |
| **E48** | K14 destructive Delete missing en | Critical release blocker, không dùng average coverage miễn trừ. |
| **E49** | K15 a11y error missing en | Accessibility/P0 release blocker. |
| **E50** | K16 settings helper missing en | Missing entry issue, severity theo policy. |
| **E51** | K01–K16 Vietnamese present | **16/16=100%** source coverage. |
| **E52** | English has K01–K13 | **13/16=81,25%** presence. |
| **E53** | English K09 wrong type, 3 absent | **12/16=75%** type-valid coverage. |
| **E54** | Exclude K17–K20 from active translatable | Denominator **16**, không 20. |
| **E55** | Fix K09 + add K14/K15/K16 | Validity **16/16** nếu tất cả schema pass. |
| **E56** | S01–S16 smoke fixture execution | Planned16, executed13, PASS10, FAIL3, BLOCKED1, NOT_RUN2. |
| **E57** | Smoke coverage calculation | 13/16=**81,25%**; không cộng BLOCKED. |
| **E58** | Smoke pass among executed | 10/13≈**76,92%**, không 10/16. |
| **E59** | RC02 fixed strings nhưng chưa VoiceOver/device test | Không tự gán release GO, required verification pending. |
| **E60** | Resource migration RC02 sau RC01 FAIL | New run/artifact; giữ lịch sử RC01 immutable. |

### 29.1. Tầng kiểm thử và phân bố

**E01–E17** kiểm ID/tách chuỗi/Android resource governance; **E18–E25** iOS/locale APIs; **E26–E37** plural/placeholder/format; **E38–E50** locale switch/RTL/accessibility/P0; **E51–E60** coverage/release decision. Không bắt một công cụ duy nhất chứng minh tất cả.

### 29.2. Negative test PASS khác release artifact PASS

Nếu E30 xác nhận CI **từ chối bản dịch sai kiểu** thì test checker có thể PASS, nhưng **catalog English K09 vẫn FAIL để phát hành** cho đến khi sửa. Đừng dùng một “đã phát hiện lỗi thành công” để đánh release-ready.

### 29.3. Không bắt số lượng locales làm thước đo duy nhất

Một app hỗ trợ **hai ngôn ngữ với keys/UX đúng** có thể tốt hơn một app quảng bá 20 ngôn ngữ nhưng Delete/VoiceOver thiếu. Đo **supported locale completeness + actual task success**, không chỉ count tags trong resources folder.

### 29.4. Testability cần lưu nguồn bằng chứng

Mỗi case thật nên có **app hash, Android/iOS version, locale/region, user account synthetic, screenshot/semantics logs được redact, expected/actual, reviewer**. Case chưa thực hiện = **DESIGNED/NOT_RUN**, không dùng bản thảo này làm bằng chứng đã chạy CI hay Xcode.

## 30. Hai mươi kịch bản Gherkin cho tài nguyên và bản dịch

Các kịch bản là **specifications**, chưa có step definitions hoặc actual CI/device execution. Kết quả trong **Then** là expected condition, không phải lời khẳng định app FieldNotes thật đã đạt. Khi triển khai cần chọn locale/OS, source/build ID và reviewer; một số scenarios chạy được bằng unit tests, số khác cần Android/iOS device.

~~~gherkin
Feature: Stable localized resources for FieldNotes Android and iOS

  Scenario: A user-facing action is not hardcoded in application logic
    Given the Notes editor has a Save note action
    When the team reviews Android and iOS implementations
    Then both apps resolve a localized resource
    And the domain saving operation contains no display-language literal

  Scenario: Stable identifiers are distinct from visible translations
    Given the backend sync state is COMPLETED
    When the app language changes from Vietnamese to English
    Then the machine state remains COMPLETED
    And the displayed status resolves from the locale resource

  Scenario: Same English word may represent two meanings
    Given Save means saving a note in one screen
    And Save means saving money in another screen
    When the translation keys are designed
    Then separate semantic identifiers are used
    And translators receive the intended context for each identifier

  Scenario: Android default resources cover a fallback locale
    Given the app includes res values and values-en resources
    When a supported language-specific resource is unavailable
    Then a defined fallback resource is used where the platform allows
    And missing active translations remain visible in quality reporting

  Scenario: Android plural lookup uses the count for both roles
    Given the English notes_list_count resource has one and other variants
    When the user has two notes
    Then the text is 2 notes
    And the quantity selects other while the format includes number two

  Scenario: Vietnamese quantity category is not hardcoded as English singular
    Given the Vietnamese notes_sync_completed_count resource is selected
    When the synced count is one
    Then the displayed text is "Đã đồng bộ 1 ghi chú" in the Vietnamese fixture
    And application logic does not implement an English-only plural rule

  Scenario: Xcode extracts explicit semantic keys with source comments
    Given the iOS view uses String localized with a literal semantic key
    When the String Catalog workflow extracts localizable text
    Then the key notes.editor.action.save is represented in the catalog
    And a translator comment explains the Save note context

  Scenario: A dynamic iOS key is not assumed to be extractable
    Given an iOS helper concatenates a prefix and network status into a key
    When Xcode extracts localizable strings
    Then the team does not assume every runtime key was discovered
    And explicit mappings or verified catalog entries are required

  Scenario: A source-copy edit does not silently destroy translation history
    Given notes.list.empty.body has the same user-facing intent
    When the Vietnamese source copy is revised
    Then the stable key is retained where appropriate
    And target translations become review-needed

  Scenario: A destructive action changes meaning
    Given a Delete permanently action is replaced by Move to Trash
    When the team reviews resource keys
    Then a distinct semantic identifier is considered
    And the translation cannot silently describe permanent deletion

  Scenario: The English typed count placeholder is invalid in the fixture
    Given K09 requires count to be an integer
    And the English implementation supplies a string format requirement
    When placeholder validation runs
    Then K09 is rejected as type-invalid
    And its presence alone does not satisfy localization coverage

  Scenario: The English translation presence denominator is active keys
    Given the inventory has sixteen active translatable keys
    And thirteen English translations exist
    When the presence coverage is calculated
    Then coverage is 81.25 percent
    And no-translate or deprecated keys are excluded from denominator

  Scenario: A present but invalid resource reduces valid coverage
    Given thirteen English entries are present
    And one of those has an incompatible placeholder
    When valid coverage is calculated against sixteen required keys
    Then valid coverage is 75 percent
    And three missing keys and one invalid entry remain distinct findings

  Scenario: Deleting action cannot be waived by average coverage
    Given K14 is the destructive Delete note button
    And K14 is missing in English
    When the release gate is evaluated
    Then the English release is blocked
    And a high translation percentage cannot override this hard gate

  Scenario: VoiceOver and TalkBack need translated meaningful labels
    Given K15 is an accessibility error message
    When the user activates the affected feature in English
    Then the screen reader must announce a meaningful English message
    And a raw resource key is a failing result

  Scenario: Changing the app language preserves offline drafts
    Given USER-A is editing unsynced note N01 in Vietnamese
    When the user changes app language to English and the view is recreated
    Then N01 remains present and unchanged
    And UI action labels use the newly effective locale

  Scenario: Pseudolocalization detects hidden hardcoded strings
    Given the app runs Android pseudo-locale en-XA
    When the Notes screen is opened
    Then localized strings expand and remain usable
    And unexpected unchanged English labels are reviewed as possible literals

  Scenario: RTL support preserves underlying identifiers
    Given the app is tested with Android pseudo-locale ar-XB
    And a note includes a Latin email address
    When the UI reverses layout direction
    Then navigation and text ordering remain usable
    And the email bytes and note owner identifier remain unchanged

  Scenario: A blocked test is not counted as executed
    Given sixteen smoke checks are planned
    And ten pass three fail one is blocked and two are not run
    When execution coverage is calculated
    Then thirteen checks are executed
    And execution coverage equals 81.25 percent

  Scenario: A fixed release candidate preserves earlier failed history
    Given RC01 English resources have missing and invalid entries
    And RC02 contains corrected resources with new device tests
    When the release team evaluates RC02
    Then a distinct build and run record is created
    And failed RC01 evidence remains available without being overwritten
~~~

### 30.1. Gherkin có thể tự động đến đâu?

**Key presence và argument type parity** có thể kiểm bằng static/CI validators. **Plural string selection** có thể test unit/instrumented. **Pseudo UI, RTL navigation, VoiceOver/TalkBack, notification, process recreation** cần môi trường device/OS và người review phù hợp. Một bộ step definitions giả lập locale trên JVM không chứng minh iOS resource bundle đóng gói đúng.

### 30.2. Kịch bản tiếng Việt phải kiểm Unicode thật

Gherkin dùng đúng **chuỗi Unicode có dấu** theo resource **“Đã đồng bộ 1 ghi chú”**. Khi thực thi thật cần kiểm thêm normalization/biến thể dấu nếu dữ liệu nguồn yêu cầu; không dùng chuỗi không dấu hay bản dịch machine-generated chưa được review làm oracle UI production.

### 30.3. Có thể PASS test chặn sai nhưng release vẫn FAIL

Nếu checker phát hiện K09 sai kiểu và trả lỗi, **validation test có thể PASS** vì rule hoạt động, nhưng **resource K09 vẫn invalid**, release cần fix. Phân biệt **kết quả kiểm công cụ** với **tình trạng sản phẩm** để không đếm mọi “test expected to reject” thành code ready.

## 31. Bài thực hành độc lập P1–P9

### 31.1. Quy ước dùng chung

Mỗi P1–P9 là **một bài độc lập**, trừ khi đề yêu cầu trực tiếp dùng fixture K01–K20 hoặc S01–S16 ở mục 19/28. Không cộng số lỗi/test/users giữa các tình huống riêng. **Dữ liệu fixture tổng hợp** chỉ dùng để luyện tư duy; khi chưa có build/device/API evidence, kết luận đúng là **NOT_VERIFIED/DESIGNED** thay vì tự ghi PASS. **Làm đề trước, xem mục 32 để đối chiếu**.

### 31.2. P1 — Phân loại text phải dịch và machine codes

FieldNotes có các literal: **"Lưu ghi chú"** ở nút; **"Không có mạng"** ở snackbar; **"SYNC_PENDING"** trong JSON; **"op-001"** trong retry ledger; **"Save"** ở note editor; **"Save"** ở màn quản lý dung lượng; **"3 ghi chú chưa đồng bộ"** trong local notification; một note body do user nhập **"Cuộc hẹn 08:00"**; **"Lưu ghi chú hiện tại"** trong TalkBack; tên thương hiệu **FieldNotes**.

**Yêu cầu:** (1) phân loại localize/no-translate/machine/user content; (2) đề xuất keys cho các phần cần dịch; (3) giải thích vì sao hai chữ “Save” không dùng chung semantic key; (4) giải thích vì sao không lưu localized **SYNC_PENDING** vào DB; (5) nêu cách xử lý nội dung user khi đổi en.

### 31.3. P2 — Thiết kế key và migration từ source literals

Một màn cũ dùng **button_1 = "Save"**, **button_2 = "Delete"**, **text_3 = "No notes"**, **label_4 = "Syncing"**, **btn_5 = "Save"** ở trang account settings. Một developer muốn đổi toàn bộ **Save** thành **common.save**, còn **Delete** sẽ chuyển thành **Move to Trash** trong phiên bản kế tiếp.

**Yêu cầu:**

1. Thiết kế ít nhất **năm canonical keys** với feature/role/semantic intent.
2. Đề xuất mapping Android snake_case và iOS dotted keys.
3. Chỉ ra key nào có thể **giữ khi đổi copy**, key nào cần **review semantic/new key** khi chuyển Delete→Trash.
4. Viết translator comments cho **Save note**, **Save account settings**, **Move to Trash**.
5. Lập trình tự migration không làm mất translations đã review hoặc gây duplicate namespace.

### 31.4. P3 — Android XML, plurals và Compose

Dùng fixture **notes.list.count** (Vietnamese other, English one/other) và **notes.sync.completed_count**. User chọn app language en, có counts **0,1,2,5**. Một đoạn Compose sai chỉ gọi **pluralStringResource(R.plurals.notes_list_count, count)** dù XML item chứa **%1$d**; một developer khác ghép **count + " notes"**.

**Yêu cầu:** (1) viết resource XML vi/en hợp lệ, (2) code Compose đúng khi có format specifier, (3) ghi expected en output cho 0/1/2/5, (4) phân biệt empty state count=0 và plural, (5) nêu lỗi khi hai nhóm làm giải pháp ghép chuỗi hoặc sai đối số.

### 31.5. P4 — iOS String Catalog với khóa ổn định

SwiftUI View hiện có **Text("Save")**, **Text("No notes yet")** và một dynamic error **Text(error.rawValue)**. Người dịch muốn biết “Save” là lưu ghi chú hay lưu thay đổi settings. Dự án dùng **Localizable.xcstrings** nhưng dự kiến tách **Notes.xcstrings**.

**Yêu cầu:** (1) viết ví dụ **String(localized:defaultValue:comment:)** cho Save note, (2) giải thích vì sao literal Text có thể được trích nhưng key động có nguy cơ không có entry, (3) giải thích thay đổi **table** và code callers khi chuyển catalog, (4) đề xuất ánh xạ **domain error enum→localized key**, (5) xử lý plural count trên String Catalog thay vì nối các mảnh.

### 31.6. P5 — Placeholder, format type và dữ liệu không đáng tin cậy

Một message có signature **actorName: String; count: Int** và source vi **“%1$s đã chia sẻ %2$d ghi chú”**. English muốn **“%2$d notes shared by %1$s”**. Một translator viết nhầm **%2$s**, một developer đưa nguyên tên user **"<b>Minh</b>"** vào HTML WebView với parser bật, và một tester dùng tên tiếng Arabic trong UI English.

**Yêu cầu:** (1) chỉ ra argument type/position, (2) phát hiện lỗi translator, (3) đề xuất plural xử lý count=1, (4) xử lý markup/bidi an toàn, (5) bổ sung metadata cho resource contract để người dịch không nhầm count, (6) nêu test values cần chạy.

### 31.7. P6 — Tính coverage từ inventory K01–K20

Sử dụng đúng fixture mục 19: **20 keys total**, **K01–K16 active translatable**, **K17 no-translate**, **K18 machine-only**, **K19–K20 deprecated**; **vi 16 present valid**, **en K01–K13 present**, **K14–K16 missing**, **K09 en sai placeholder type**.

**Yêu cầu:** (1) xác định denominator và vì sao không dùng 20, (2) tính English presence coverage, missing percentage, (3) tính type-valid coverage, (4) liệt kê blockers P0 và những keys không phải blockers, (5) nếu sửa K09 và thêm ba keys thì coverage mới là bao nhiêu, (6) có thể tuyên bố localization production PASS chỉ từ tỷ lệ 100% không?

### 31.8. P7 — Locale switch khi offline và chuyển tài khoản

**Tình huống độc lập:** USER-A đang soạn note N01 offline, UI vi. Người dùng chuyển app language en, Android Activity có thể recreate; trong thời gian này một sync callback từ A về muộn sau khi USER-B login. Domain chứa **SYNC_PENDING/COMPLETED**, app cũ lại persist String **“Đang chờ đồng bộ”** trong DB và giữ nó trong ViewModel.

**Yêu cầu:** (1) tách bug i18n khỏi bug owner isolation; (2) mô tả state cần persist/không persist; (3) hành vi đúng khi locale vi→en; (4) xử lý callback A sau B; (5) thiết kế test app restart/process death/notification locale; (6) vì sao không dùng xóa app data để “fix” kiểm thử.

### 31.9. P8 — Pseudo-localization, RTL, screen reader và privacy

**Tình huống độc lập:** QA đã chạy en-XA trên Android, thấy Save button bị cắt; chạy ar-XB thấy icon quay lại không mirror đúng; Xcode Double-Length làm **Delete** tràn khỏi dialog. Một tester gửi screenshot có email thật và một tên Hebrew được hiển thị đảo byte.

**Yêu cầu:** (1) phân loại các findings, (2) chỉ ra giới hạn của pseudo-RTL, (3) đề xuất sửa layout/assets/bidi mà không đổi user data, (4) hướng dẫn bảo vệ screenshot, (5) xác định tests có thể tự động và tests cần linguistic/assistive review, (6) khi nào cần chặn phát hành.

### 31.10. P9 — Release gate và hồ sơ bàn giao

Sử dụng **S01–S16 ở mục 28**. Policy chốt trước: **G01–G08**, **execution coverage ≥95%**, **pass among executed ≥95%**, các P0 không được FAIL/BLOCKED/NOT_RUN; công khai catalog source/target và có người review.

**Yêu cầu:**

1. Tính planned/PASS/FAIL/BLOCKED/NOT_RUN/executed.
2. Tính **execution coverage, pass among executed, pass among planned**; nếu sai lầm tính BLOCKED executed, tỷ lệ giả là bao nhiêu?
3. Kết luận RC01 **GO/NO-GO**, nêu tối thiểu bốn bằng chứng.
4. Với **RC02 độc lập giả định**: K01–K16 vi/en đều valid, 16/16 smoke executed PASS trên build mới, P0/VoiceOver/RTL/notification/extension đã được xác minh và owner approvals đầy đủ — có thể đề xuất GO không? Có được xóa kết quả RC01 không?
5. Viết mẫu **báo cáo một trang** gồm ID, scope, coverage, blockers, changed keys, screenshots, privacy constraints và rollback plan.

### 31.11. Hồ sơ nộp bài

Gói bài làm gồm **key classification, canonical registry, Android XML resources, iOS catalog mapping, plural/placeholder contract, migration checklist, i18n test matrix, coverage calculations, release-gate verdict và concise ADR/decision record**. Phải nêu **synthetic data vs actual test evidence**, giữ user note data nguyên vẹn và không paste PII/credentials vào translation screenshots.

## 32. Đáp án tự đối chiếu P1–P9

### 32.1. P1 — Phân loại

| Ví dụ | Xử lý |
|---|---|
| “Lưu ghi chú” (button) | Localize, **notes.editor.action.save**. |
| “Không có mạng” (snackbar) | Localize, **notes.sync.error.offline** hoặc error key theo task. |
| SYNC_PENDING (API JSON) | Giữ machine enum, mapper sang **notes.sync.state.pending**. |
| op-001 (operation ID) | Không dịch; giữ nguyên cho idempotency/server. |
| Save ở note editor | **notes.editor.action.save**. |
| Save ở màn tiết kiệm dung lượng | Khác nghĩa; **storage.savings.action.enable** hoặc key theo UX thật. |
| “3 ghi chú chưa đồng bộ” | **notes.notification.pending_count** với **count: Int** và plural. |
| Note “Cuộc hẹn 08:00” | User content, **không tự dịch khi đổi app language**. |
| “Lưu ghi chú hiện tại” (TalkBack) | **notes.editor.action.save_a11y** riêng. |
| FieldNotes (thương hiệu) | Giữ nguyên theo brand policy, có thể **no-translate**; cả câu chứa brand vẫn localize. |

Lưu **SYNC_PENDING** hoặc enum/domain result ở backend/DB, không lưu “Đang chờ đồng bộ”. UI en có thể hiển thị **“Waiting to sync”** từ cùng enum. Dịch note body sẽ phá quyền sở hữu nội dung và có thể gây sai dữ liệu offline.

### 32.2. P2 — Key contract theo ý nghĩa

| UI intent | Canonical ID | Android ID | Chú thích |
|---|---|---|---|
| Save note | **notes.editor.action.save** | notes_editor_action_save | Lưu note đang soạn. |
| Delete note permanently | **notes.delete.confirm.action** | notes_delete_confirm_action | Destructive action. |
| No notes | **notes.list.empty.title** | notes_list_empty_title | Empty-state title. |
| Syncing | **notes.sync.state.in_progress** | notes_sync_state_in_progress | Status khi đang sync, khác pending. |
| Save account settings | **account.settings.action.save** | account_settings_action_save | Lưu preferences/account config. |
| Move to Trash (new action) | **notes.trash.move.action** | notes_trash_move_action | Không phải permanent delete. |

iOS catalog dùng **dotted canonical IDs** với **String(localized:defaultValue:comment:)**, Android dùng **snake_case**. Comments mẫu: “Saves the currently edited note without deleting it”; “Saves account profile settings, not a note”; “Moves current note to a recoverable trash folder, not permanent deletion”. Thay wording cùng nghĩa giữ key và yêu cầu translation review; Delete→Trash đổi behavior nên cần semantic review/new key. Migration theo **feature inventory→stable IDs→resource files/catalog→replace callers→plural tests→screenshots→QA→deprecated cleanup**, không dùng search-and-replace toàn app.

### 32.3. P3 — Android plurals đúng

~~~xml
<!-- res/values/strings.xml: nguồn vi -->
<resources>
    <plurals name="notes_list_count">
        <item quantity="other">%1$d ghi chú</item>
    </plurals>
</resources>
~~~

~~~xml
<!-- res/values-en/strings.xml -->
<resources>
    <plurals name="notes_list_count">
        <item quantity="one">%1$d note</item>
        <item quantity="other">%1$d notes</item>
    </plurals>
</resources>
~~~

~~~kotlin
@Composable
fun LocalizedCount(count: Int) {
    Text(
        text = pluralStringResource(
            R.plurals.notes_list_count,
            count, count
        )
    )
}
~~~

English outputs: **0 notes, 1 note, 2 notes, 5 notes**. UI có thể hiển thị **No notes yet** khi count=0 bằng key **notes.list.empty.title** độc lập, vì đó là product empty-state message, không do plural category bắt buộc. Sai thứ nhất là **thiếu format count argument** trong plural có **%1$d**; sai thứ hai **count + " notes"** chỉ đúng một số trường hợp English, không thể dịch trật tự/ngữ pháp cho ngôn ngữ khác.

### 32.4. P4 — iOS explicit keys

~~~swift
let saveTitle = String(
    localized: "notes.editor.action.save",
    defaultValue: "Lưu ghi chú",
    table: "Notes",
    comment: "Action that saves the current note."
)
~~~

SwiftUI **Text("Save")** với literal có thể được extractor đưa vào String Catalog, nhưng nếu source literal làm ID sẽ khó tách nghĩa. **Text(error.rawValue)** có thể không tìm được translation đúng và làm lộ machine code. Chuyển sang **switch ErrorKind → stable semantic key**, dùng literal **String(localized:)** hoặc typed resource enum có thể extract. Nếu chuyển sang **Notes.xcstrings**, mọi caller cần trỏ **table: "Notes"** đúng, kiểm catalog build và không mất entries. Plurals count nên dùng **interpolation + Vary by Plural** theo String Catalog, kiểm 0/1/2, không ghép **String(count) + " notes"**.

### 32.5. P5 — Placeholder và dữ liệu an toàn

**%1$s = actorName: String**, **%2$d = count: Int**. English có thể đổi thứ tự **%2$d … %1$s**, nhưng translator ghi **%2$s** là **type mismatch**; validator phải chặn. Với count=1, bản en phải có **“1 note shared by Minh”** (plural one) và count=2 **“2 notes shared by Minh”** (other); dùng plurals có hai arguments hoặc ICU template phù hợp, không giữ câu “1 notes”.

Tên người dùng có markup như **<b>Minh</b>** phải hiển thị an toàn theo intent; không bật HTML parser để biến user input thành markup có quyền thực thi. Với tên Arabic/Hebrew và English sentence, sử dụng **bidi isolation/text direction hỗ trợ nền tảng** để không đảo IDs hoặc chữ. Resource contract cần **argument name/type/meaning, ordering rules, pluralBy=count, context/screenshot, privacy classification**. Test tên **Minh**, tên 80 ký tự, emoji, RTL, markup, count **0/1/2/5/101**, và note data owner tương ứng.

### 32.6. P6 — Phép tính coverage

Inventory **20 =16 active translatable +1 no-translate +1 machine-only +2 deprecated**. Denominator **16**, không tính K17–K20 vào active translation.

| Metric | Phép tính | Kết quả |
|---|---|---:|
| **vi source presence/type-valid** | 16/16 | **100%** |
| **en presence** | 13/16 | **81,25%** |
| **en missing** | 3/16 | **18,75%** |
| **en invalid-present** | 1 entry (K09) | **1** |
| **en type-valid** | (13−1)/16 =12/16 | **75,00%** |
| **en type-valid sau sửa + bổ sung** | 16/16 | **100%** |

Blockers: **K09 placeholder schema invalid**, **K14 destructive Delete missing**, **K15 accessibility error missing**. **K16 helper missing** vẫn phải sửa theo coverage gate, có severity thấp hơn; K17 brand no-translate không phải lỗi. K19/K20 deprecated không tự yêu cầu translation mới nhưng vẫn phải audit callers. **100% key/type-valid là cần, chưa đủ:** plural grammar/RTL/VoiceOver/text expansion/locale switch phải được test trên build thật.

### 32.7. P7 — Locale thay đổi và owner isolation

**Bug i18n:** persist/render String tiếng Việt từ DB/ViewModel khiến UI en còn chữ vi. **Bug security/data isolation:** callback USER-A chèn note vào USER-B. Phải tách hai issue, vì sửa locale không chặn cross-account leak.

Lưu **N01 body/local draft ownerId, sync state enum, operationId, serverRevision, sessionGeneration** ở nơi phù hợp. Không lưu localized **“Đang chờ đồng bộ”** làm state. Khi app vi→en, re-resolve resources; N01 vẫn nguyên dữ liệu. Callback A phải kiểm **current account + generation** trước khi cập nhật B/UI, backend cũng phải authorize owner. Test **Activity recreation, process death, late sync callback, pending notification, app relaunched in en**. Không xóa app data để “fix” vì có thể làm mất unsynced N01 và che lỗi thật.

### 32.8. P8 — Pseudo, RTL, accessibility và privacy

**Save bị cắt en-XA:** text expansion/layout constraint issue; cho button wrap/expand, sửa sizing không cắt nghĩa. **Back icon sai ar-XB:** review directional icon mirroring và back semantics, không mirror logo. **Delete tràn dialog Xcode Double-Length:** high-priority layout/accessibility problem, dynamic type/adaptive sizing, không dùng bản dịch sai nghĩa cho ngắn hơn. **Tên Hebrew bị đảo byte:** bidi isolation/renderer bug, không sửa underlying user content bằng đảo ký tự trong database.

Screenshot có email thật phải **restrict original và redact bản chia sẻ**, theo retention/consent policy; không gửi public tracker. Automation có thể kiểm **missing keys, screenshots, UI text bounds**, nhưng **real RTL linguistic correctness, VoiceOver/TalkBack, destructive action meaning** cần reviewer/device testing. Nếu **destructive CTA** không rõ hành động hoặc accessibility core task không dùng được, **NO-GO** dù app không crash.

### 32.9. P9 — Release gate và bàn giao

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| Planned | S01–S16 | **16** |
| PASS | S01, S05–S13 | **10** |
| FAIL | S02, S03, S04 | **3** |
| BLOCKED | S14 | **1** |
| NOT_RUN | S15, S16 | **2** |
| Executed | PASS+FAIL =10+3 | **13** |
| Execution coverage | 13/16 | **81,25%** |
| Pass among executed | 10/13 | **76,92%** |
| Pass among all planned | 10/16 | **62,50%** |
| Sai khi tính BLOCKED executed | 14/16 | **87,50%** |

**RC01 NO-GO:** S02 English missing 3 keys/G02, S03 typed K09 mismatch/G02–G03, S04 P0 K14/K15 missing/G04, coverage và pass rate dưới 95%, S14 BLOCKED và S15/S16 NOT_RUN. **S07/S08 kiểm K10 PASS không làm key K09 trong release catalog trở thành valid**.

**RC02 giả định độc lập:** 16 active keys đầy đủ/valid, 16/16 tests thực thi PASS, iOS/Android semantics/locale switch/notifications/extension đã được verify đúng build, reviewer approvals đủ → có thể **đề xuất GO**, không phải khẳng định Apple/Google Play đã approved hay thực hiện QA thật. **Giữ lịch sử RC01 FAIL**, tạo artifact/run ID mới.

**Một trang báo cáo gợi ý**: title + build hashes/Android/iOS OS/locale matrix; inventory **K01–K20**; coverage vi **16/16**, en **13/16** và valid **12/16**; blockers K09/K14/K15; counts **10PASS/3FAIL/1BLOCKED/2NOT_RUN**; URL/screenshot IDs đã redact; remediation owner và target run; QA sign-off hoặc unresolved risk; rollback map; final **NO-GO**. Không đính kèm user notes/credentials.

### 32.10. Rubric tự chấm

| Trọng số | Tiêu chí |
|---:|---|
| **20%** | Phân loại user-facing vs machine/user content và semantic naming. |
| **15%** | Android XML/Compose/plurals đúng locale và format. |
| **15%** | iOS String Catalog/localized API/translator comments đúng. |
| **15%** | Placeholder types, message variants và privacy/bidi safety. |
| **10%** | Locale switch, offline state preservation và accessibility. |
| **10%** | Coverage arithmetic, denominators và blocked/missing distinction. |
| **10%** | Release gate, remediation, migration audit/history. |
| **5%** | Có điều kiện chưa biết/không bịa kết quả device QA. |

Rubric tổng **100%** và là công cụ học, **không chứng minh bài đã qua Content QA hoặc ứng dụng đã phát hành**.

## 33. Runbook khi một bản dịch làm sản phẩm hoạt động sai

Nếu tester báo **nút xóa mang nghĩa nhầm**, **iOS hiển thị key raw** hoặc **placeholder lỗi khi app đang English**, đội không nên sửa ngay câu chữ trong một file rồi tuyên bố đã giải quyết. Phải xác định **catalog, locale, bundle/table, binary version và loại lỗi**.

~~~mermaid
flowchart TD
    ALERT["Tester report / CI / screenshot issue"] --> RECORD["Capture build, locale, platform, key and redacted evidence"]
    RECORD --> CLASS{"Which layer failed?"}
    CLASS -- "Missing/duplicate key" --> CONTRACT["Audit canonical registry and platform mappings"]
    CLASS -- "Wrong placeholder/plural" --> FORMAT["Check typed args and locale variants"]
    CLASS -- "Wrong meaning/context" --> LING["Translator + product semantics review"]
    CLASS -- "Clipping/RTL/accessibility" --> DEVICE["Device layout and screen-reader review"]
    CONTRACT --> FIX["Fix source resource/catalog with review"]
    FORMAT --> FIX
    LING --> FIX
    DEVICE --> FIX
    FIX --> BUILD["Create a new candidate artifact"]
    BUILD --> TEST["Run static + locale + device regression tests"]
    TEST --> GATE{"Required gates passed?"}
    GATE -- "No" --> FIX
    GATE -- "Yes" --> APPROVE["Owner sign-off and staged distribution"]
~~~

### 33.1. Nhánh missing key

Kiểm **canonical ID → Android resource name / iOS table/key → bundled variants**. Một entry có ở source repo không chứng minh đã vào **release flavor, extension bundle hay Play split resources**. Nếu Xcode extraction bỏ key vì truyền runtime String, sửa cách cung cấp literals/catalog entry rồi build lại; không viết workaround cho key hiển thị raw bằng cách hardcode English tại màn hình.

### 33.2. Nhánh placeholder mismatch

K09 yêu cầu **count: Int**. Kiểm **%1$d** Android và interpolation/format metadata iOS, đảm bảo translator không sửa thành String hay xóa quantity semantics. Bản dịch sai kiểu có thể tạo **crash/format exception** tùy API; cần **type validation trên mọi locales và thiết bị**, không chỉ sửa vi default.

### 33.3. Nhánh nghĩa nguy hiểm

Nếu **Delete note** bị dịch thành “Lưu ghi chú”, coi là **P0 user-harm** nếu thực sự kích hoạt destructive operation. Tạm dừng affected release/feature nếu cần, xác định impacted locale/build, sửa theo owner/product/translator review, test **button semantic, confirmation, undo/trash behavior** trước khi phát lại. Không đổi code chức năng chỉ để khớp bản dịch sai.

### 33.4. Nhánh RTL và accessibility

Nếu Arabic UI đảo mũi tên hoặc screen reader đọc sai, kiểm **text direction, asset direction, focus order, layout constraints, accessibility label key/bundle**. Không lưu chuỗi user đảo ký tự để chữa rendering; cần preserve **note body, email, owner IDs** như dữ liệu gốc.

### 33.5. Nhánh đổi locale giữa pending work

App có thể đang offline và notification còn chờ. Re-create/resume/re-resolve UI đúng; **state code và session owner không đổi**. Nếu lỗi khiến note biến mất, nâng severity thành **data-integrity incident**, không chỉ xếp translation copy defect.

### 33.6. Lịch sử bất biến sau fix

**RC01 S03 FAIL** không trở thành PASS chỉ vì pull request sửa K09 được merge. Phải có **RC02 build ID, resource diff, tests actual và reviewer sign-off** riêng. Nếu chưa có thiết bị VoiceOver hoặc chưa test notification locale, trạng thái vẫn **BLOCKED/NOT_RUN**.

## 34. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đặt mọi text ngay trong View/Composable | Khó tìm và dịch đồng loạt | Dùng localized resources. |
| Đặt key là full English sentence cho mọi trường hợp | Đổi copy tạo key mới, mất translations | Semantic IDs khi cần lifecycle ổn định. |
| Tạo key **button_1** | Không rõ intent/owner | Feature + role + intent. |
| Dùng chung key chỉ vì text là “Save” | Ngữ pháp sai ở một context | Tách Save note/Save settings/Save money. |
| Đổi Delete thành Trash mà giữ key destructive cũ | Người dùng tưởng xóa vĩnh viễn | New semantic intent/key khi cần. |
| Dịch machine enum **COMPLETED** | Lỗi API/state persistence | Persist machine codes; map presentation. |
| Dịch note body của user khi đổi locale | Thay đổi dữ liệu cá nhân | Chỉ dịch app chrome, giữ user content. |
| Ghi localized error vào DB | Đổi locale còn thông điệp cũ | Ghi error type/args, resolve khi render. |
| Nối count + “notes” | Sai one/other và nhiều ngôn ngữ | Plural resources/variants. |
| Cho translator đổi **%1$d** thành **%1$s** | Format mismatch/runtime error | Typed placeholder validation. |
| Dùng count làm String trong business object | Mất numeric semantics | Giữ Int/Long, format tại UI. |
| Bỏ count format argument ở pluralStringResource | Hiển thị literal placeholder/format error | Pass quantity selector + format arg. |
| Dùng 0 là rule “zero” cho mọi ngôn ngữ | Sai CLDR | Dùng locale plural engine; empty state riêng. |
| Hardcode dấu phẩy/chấm trong amount/date | Sai region/calendar | Locale-aware formatter. |
| Nhét user name vào raw HTML | Security/markup injection | Safe text rendering, typed placeholders. |
| Đảo byte RTL text trong DB | Hỏng dữ liệu gốc | Bidi-aware rendering/layout. |
| Mirror mọi image/icon trong RTL | Logo/QR/media sai | Mirror chỉ directional assets. |
| Dùng pseudo-RTL thay review Arabic thật | Bỏ qua grammar/linguistics | Linguistic QA khi phát hành locale. |
| Trích xuất iOS keys động bằng cách ghép chuỗi | Catalog thiếu entries | Literal/whitelisted keys hoặc explicit catalog. |
| Truy cập catalog iOS sai table/bundle | Key raw/fallback bất ngờ | Kiểm table migration/extension bundle. |
| Coi SwiftUI Text(runtime String) tự dịch mọi text | Thiếu localization | Dùng String(localized:)/đúng initializer. |
| Coi một Android app locale đổi chỉ là đổi text | Recreation làm mất draft | Persist state và re-resolve resources. |
| Cache localized String trong ViewModel | Locale mới vẫn hiện text cũ | Cache typed message state, không cache text lâu dài. |
| Chỉ kiểm English/Vietnamese trong một device | Bỏ qua clipping/OS/RTL | Matrix vi/en/pseudo, Android/iOS, Dynamic Type. |
| Chỉ có key trong repository là build đã chứa | Release variants khác | Audit packaged resources/artifacts. |
| Lấy **20 IDs** làm translation denominator | Coverage sai | Exclude no-translate/machine/deprecated theo scope. |
| English **13 present** nghĩa **13 valid** | K09 type mismatch bị bỏ | Presence và type-valid báo riêng. |
| 99% coverage cho phép Delete label thiếu | UX nguy hiểm | Hard-gate P0 semantics trước average score. |
| Đổi FAIL thành BLOCKED để tăng pass rate | Sai thống kê | Executed = PASS + FAIL, giữ histories. |
| Dùng screenshot thật chứa note/email | Lộ dữ liệu | Redact, synthetic fixtures/permissioned storage. |
| Xóa resource không thấy trong grep main app | Extension/widget còn dùng | Full dependency/reference audit. |
| Dịch UI nhưng quên notification/VoiceOver | User trải nghiệm trộn locale | Complete user-facing inventory. |

### 34.1. Một lỗi key có thể có mức ảnh hưởng khác nhau

Thiếu **notes.settings.language.helper** thường ảnh hưởng UX dễ sửa; thiếu **notes.delete.confirm.action** có thể gây hậu quả dữ liệu; thiếu **notes.editor.action.save_a11y** có thể chặn người dùng screen-reader hoàn thành task. Cần **severity theo hành vi**, không chỉ đếm bao nhiêu keys đã dịch.

### 34.2. Không làm ngắn bản dịch bằng cách bỏ thông tin an toàn

Nếu một nút Delete bị tràn, không được tùy tiện thay bằng chữ **“OK”** cho vừa hộp. Sửa **layout/sizing/line wrapping**, hoặc xin một bản dịch ngắn tương đương nghĩa từ người phụ trách ngôn ngữ và product.

## 35. Checklist release quốc tế hóa

### 35.1. Thiết kế và quản trị keys

- [ ] Mọi text hướng người dùng có **canonical key/mapping**, kể cả error, notification, accessibility, extension.
- [ ] Machine states/IDs/URLs/user content không bị đưa nhầm vào translation pipeline.
- [ ] Tên key **semantic, unique, ổn định, có owner**, không chỉ trùng literal.
- [ ] Các trường hợp **Save/Delete/Draft/Open** khác nghĩa có keys/context riêng.
- [ ] Mọi placeholder có **name, type, meaning, examples, locale variants**.
- [ ] Có glossary và screenshot redacted cho translator.
- [ ] Source copy đổi được ghi **review-needed**; semantic change có new key khi cần.
- [ ] Deprecated/no-translate/machine-only được gắn lifecycle và reason.

### 35.2. Android

- [ ] Có **res/values** default resource đủ các keys cần thiết.
- [ ] **values-en** và các locale khác đúng qualifiers, không thiếu critical translation.
- [ ] XML escaping/format markers hợp lệ; **R.string/R.plurals** đúng types.
- [ ] Compose **stringResource/pluralStringResource** nhận đúng format args.
- [ ] Outside Compose dùng **getString/getQuantityString** với Context hợp lệ.
- [ ] Per-app languages Android13+/AppCompat on older OS được cấu hình và test lifecycle.
- [ ] Android **en-XA/ar-XB**, Dynamic Type/font scale, TalkBack và app navigation được kiểm.
- [ ] Main app, widgets/notifications và SDK/localized system UI đều được inventory.

### 35.3. iOS

- [ ] **String Catalog .xcstrings** có đúng source language, languages, translations.
- [ ] **String(localized:defaultValue:comment:)** dùng literal semantic keys khi cần.
- [ ] SwiftUI Text với runtime String được resolve đúng, không giả auto-lookup.
- [ ] Xcode build/extraction và table/bundle migration được review.
- [ ] Plural variants, placeholders và number/date formats theo locale.
- [ ] Xcode pseudolanguages Double-Length/RTL/Bounded, VoiceOver và Dynamic Type được test.
- [ ] iOS Share Extension, notifications, InfoPlist text được audit đúng bundle/locale.
- [ ] Không chỉ xem default app scene mà bỏ qua secondary scenes/system alerts.

### 35.4. Tính đúng và bảo mật

- [ ] Đổi app language không mất unsynced note/draft hoặc làm user owner thay đổi.
- [ ] Backend/API vẫn nhận machine enums, count Int, ISO dates và stable identifiers.
- [ ] Không render raw user input như HTML/unsafe markup.
- [ ] RTL mixed-script hiển thị đúng, không đảo dữ liệu ở database.
- [ ] Screenshots/test notes cho translation vendor dùng dữ liệu giả/redacted.
- [ ] Test 0/1/2/5, long text, emoji/RTL names, locale fallback và region formatting.
- [ ] Security/destructive/accessibility messages có riêng mandatory gate.

### 35.5. Chỉ đánh dấu GO khi có evidence

- [ ] Source/target active key presence và **type validity** đạt theo policy.
- [ ] Static lint/report có artifact/version/owner; không trích con số 100% từ spreadsheet thiếu scope.
- [ ] Android/iOS app actually built/packaged và locale tested.
- [ ] Executed PASS/FAIL tách BLOCKED/NOT_RUN, không đổi mẫu số sau khi thấy kết quả.
- [ ] Không còn P0 missing/ambiguous/destructive/owner-state issue.
- [ ] Có release review, backup/rollback resource diff và monitoring plan.
- [ ] Giữ RC01 history khi RC02 corrected, không tuyên bố source code merge là device test PASS.

## 36. Tài liệu chính thức và tài nguyên kỹ thuật

**Nguồn được đối chiếu theo tài liệu Android/Apple hiện hành tại 15/12/2026.** AndroidX, Xcode, Swift, iOS và các trình quản lý bản dịch có thể cập nhật API, cách tự trích xuất hoặc metadata. Khi làm dự án thật, cần đối chiếu **toolchain version và tài liệu mới nhất** thay vì sao chép code của bài vào môi trường không phù hợp mà không kiểm compile/test.

### 36.1. Android resources và language support

- [Android — String resources](https://developer.android.com/guide/topics/resources/string-resource): string, plurals, positional formatting, escaping và usage trong XML/Kotlin.
- [Android — Resources in Compose](https://developer.android.com/develop/ui/compose/resources): stringResource và pluralStringResource, format arguments trong Composable.
- [Android — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages): Android13 LocaleManager, AppCompatDelegate/backwards compatibility, Activity recreation và app languages.
- [Android — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales): en-XA text expansion và ar-XB pseudo RTL, cách bật cho development/testing.
- [Android — Localize your app](https://developer.android.com/guide/topics/resources/localization): resource qualifiers, fallback và việc chuẩn bị text/assets.
- [Android — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics/content descriptions và UI test context.

### 36.2. Apple String Catalog và localized APIs

- [Apple — Localizing and varying text with a string catalog](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog): .xcstrings, extract on build, plural/device variants, language status và comments.
- [Apple — Preparing your app’s text for translation](https://developer.apple.com/documentation/xcode/preparing-your-apps-text-for-translation): SwiftUI localizable APIs, String(localized:defaultValue:), organizing tables.
- [Apple — Supporting multiple languages](https://developer.apple.com/documentation/xcode/supporting-multiple-languages-in-your-app): internationalize app strings/assets/direction, preferred languages.
- [Apple — Localizing strings with plurals](https://developer.apple.com/documentation/xcode/localizing-strings-that-contain-plurals): plural rule types, legacy .stringsdict và String Catalog recommendation.
- [Apple — Preparing dates, currencies and numbers](https://developer.apple.com/documentation/xcode/preparing-dates-numbers-with-formatters/): Foundation FormatStyle, calendars/regions/numeric formatters.
- [Apple — Preparing your interface for localization](https://developer.apple.com/documentation/xcode/preparing-your-interface-for-localization): pseudolanguages, expansion, RTL và UI layout.
- [Apple — Testing localizations](https://developer.apple.com/documentation/xcode/testing-localizations-when-running-your-app): Xcode scheme App Language/App Region và device validation.
- [Apple — LocalizedStringResource](https://developer.apple.com/documentation/foundation/localizedstringresource): defer localized lookup/typed resource use.
- [Apple — Exporting localizations](https://developer.apple.com/documentation/xcode/exporting-localizations/): XLIFF/translator handoff, comments và screenshots.

### 36.3. Unicode/CLDR và ngôn ngữ

- [Unicode CLDR — Language plural rules](https://cldr.unicode.org/index/cldr-spec/plural-rules): các plural categories và cách rules khác theo locale.
- [Unicode — Bidirectional algorithm](https://www.unicode.org/reports/tr9/): xử lý chuỗi LTR/RTL trộn; không đảo ký tự trong data.
- [ICU — MessageFormat](https://unicode-org.github.io/icu/userguide/format_parse/messages/): message arguments/select/plurals cho trường hợp phức tạp; kiểm ICU/platform API thực trước khi tích hợp.

### 36.4. Dùng tài liệu để kiểm chứng, không thay QA

Một đoạn official documentation nói **có API pluralStringResource** không chứng minh **Android binary của FieldNotes đã dùng đúng count hai lần**. Tương tự Xcode hỗ trợ String Catalog không có nghĩa **extension bundle có K15**. Cần cả **static checks, actual artifacts, screenshots, screen reader tests và product/linguistic review**.

## 37. Kết luận

**Tách chuỗi hiển thị khỏi mã nguồn không đơn thuần là thay Text("Save") bằng một phép lookup.** Đó là xây một hợp đồng rõ: **machine states và user data giữ nguyên**, còn **semantic resource key + typed arguments + plural/locale variants** quyết định câu nào người dùng nhìn hoặc nghe. Khi design keys đúng theo **feature, intent và context**, đội có thể thay lời văn, thêm ngôn ngữ và đổi UI mà không làm vỡ domain/API.

Android cung cấp **res/values, string/plurals resources, stringResource/getString và per-app languages**; iOS cung cấp **String Catalog .xcstrings, String(localized:), LocalizedStringResource và cơ chế preview/test locales**. Cả hai đều cần giải quyết **số nhiều, thông điệp có tham số, câu ngữ pháp hoàn chỉnh, bidirectional text, accessibility, thiếu bản dịch và lifecycle khi đổi ngôn ngữ**. Không bắt bản dịch “1 notes” chỉ vì strings XML compile thành công; không lưu **“Đã hoàn tất”** làm business enum hay biến nội dung ghi chú người dùng thành bản dịch mới.

Trong fixture FieldNotes, **20 IDs** gồm **16 active translatable**, English **13/16 present** nhưng **12/16 type-valid**, với K09 sai placeholder và K14/K15 là các thiếu sót có thể gây hại. Đợt smoke giả định **10 PASS/13 executed** vẫn **NO-GO**, vì có lỗi mandatory và kiểm thử chưa chạy. Bản sửa RC02 chỉ có thể đề xuất GO sau khi đầy đủ **keys, typed formats, translator review, RTL/text expansion, VoiceOver/TalkBack, notifications/extension và data-preserving locale switch** được kiểm trên artifact mới.

Nguyên tắc quan trọng nhất: **khóa tài nguyên phải bền về ý nghĩa, câu dịch phải linh hoạt theo ngôn ngữ, trạng thái nghiệp vụ phải độc lập với câu chữ, và kết luận chất lượng phải có bằng chứng thực**. Khi thêm locale mới, đội nên mở rộng translation catalogs và kiểm thử, **không phải chép thêm các nhánh if/else hardcoded vào business logic**.











