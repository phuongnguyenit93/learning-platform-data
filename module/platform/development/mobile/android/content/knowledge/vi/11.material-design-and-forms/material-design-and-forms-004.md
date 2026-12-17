# Điều khiển focus, bàn phím và thao tác nhập nhiều dòng trong Jetpack Compose

## Mục tiêu học tập

Khi xây dựng ứng dụng **Android bằng Kotlin và Jetpack Compose**, biểu mẫu không chỉ là tập hợp các ô nhập liệu. Người dùng cần biết ô nào đang được chọn, chuyển sang trường tiếp theo bằng bàn phím, nhập đoạn văn có xuống dòng, nhìn thấy nội dung khi bàn phím ảo che gần nửa màn hình, nhận thông báo lỗi đúng chỗ và lưu dữ liệu mà không bị mất văn bản.

Trong ứng dụng ghi chú có **ViewModel**, dữ liệu được lưu vào **Room**, đồng bộ ngoại tuyến qua **WorkManager** và được kiểm thử trên thiết bị trước khi phát hành qua Google Play, việc quản lý focus và bàn phím đúng cách tác động trực tiếp đến trải nghiệm nhập liệu và khả năng tiếp cận.

Sau bài này, bạn có thể:

- Phân biệt **focus nhập liệu**, **bàn phím ảo (IME)** và **vị trí con trỏ/chọn văn bản**.
- Sử dụng **FocusRequester**, **LocalFocusManager**, **FocusDirection** và **Modifier.onFocusChanged** có chủ đích.
- Thiết lập **KeyboardOptions**, **ImeAction** và **KeyboardActions** để chuyển trường hoặc hoàn tất thao tác.
- Tạo **OutlinedTextField nhiều dòng** và quyết định khi nào phím Enter phải tạo xuống dòng thay vì gửi biểu mẫu.
- Dùng **imePadding**, nội dung cuộn và, khi cần, **BringIntoViewRequester** để giữ trường đang nhập trong vùng nhìn thấy.
- Tách **state của biểu mẫu** khỏi UI, xác thực dữ liệu ở chủ sở hữu phù hợp và đưa focus đến trường lỗi.
- Kiểm thử thứ tự focus, hành vi IME, nội dung nhiều dòng, khả năng tiếp cận và các tình huống trên thiết bị thực.

> Ví dụ xuyên suốt là biểu mẫu **tạo ghi chú** với hai trường **Tiêu đề** và **Nội dung**, nút **Lưu**, lỗi bắt buộc nhập và một đường dẫn kiến trúc có thể nối với ViewModel/Room. Các đoạn mã minh họa dùng Material 3; cần import thư viện Compose và định nghĩa các lớp ứng dụng tương ứng khi tích hợp vào dự án thật.

## 1. Hiểu ba khái niệm thường bị nhầm

### Focus nhập liệu

**Focus** biểu thị thành phần nào đang nhận tương tác từ bàn phím hoặc các thao tác tập trung liên quan. Khi người dùng chạm vào một **TextField**, thành phần đó thường nhận focus và có thể bắt đầu nhận ký tự.

Một màn hình có hai trường:

~~~text
┌────────────────────────────────────┐
│ Tiêu đề                            │
│ [ Học Jetpack Compose          ]  │ ← trường đang focus
│                                    │
│ Nội dung                           │
│ [ Viết nội dung ghi chú...      ]  │
│ [                              ]  │
│                                    │
│              [ Lưu ghi chú ]       │
└────────────────────────────────────┘
                 ▼
           Bàn phím ảo
~~~

Không nên nhầm focus nhập liệu với **accessibility focus** (focus của trình đọc màn hình như TalkBack). Hai cơ chế có liên quan trong tương tác nhưng không đồng nhất; việc điều khiển FocusRequester không tự bảo đảm trình đọc màn hình sẽ đọc đúng mô tả.

### Bàn phím ảo (IME)

**IME** là thành phần nhập liệu của hệ thống, chẳng hạn Gboard hoặc bàn phím do hãng thiết bị cung cấp. Nó có thể xuất hiện khi trường văn bản nhận focus, nhưng việc **focus thành công không bảo đảm bàn phím luôn hiện**: người dùng có thể đang dùng bàn phím vật lý, IME có chính sách riêng hoặc hệ thống đang trong trạng thái chuyển đổi.

Trong Compose:

- **KeyboardOptions** gửi gợi ý cho IME về loại bàn phím, viết hoa, phím hành động.
- **KeyboardActions** khai báo cách ứng dụng phản hồi khi IME gửi hành động như **Next**, **Done** hoặc **Search**.
- **LocalSoftwareKeyboardController** có thể gửi yêu cầu **show()** hoặc **hide()** đến bàn phím, nhưng đó là **yêu cầu**, không phải lời hứa tuyệt đối hệ thống phải làm theo.

### Con trỏ và vùng chọn

**Cursor/selection** là vị trí chèn ký tự hoặc khoảng văn bản đang được chọn **bên trong một trường**. Yêu cầu một trường focus không đồng nghĩa đưa con trỏ đến cuối chuỗi hay chọn toàn bộ nội dung.

Ví dụ: người dùng có thể focus trường **Nội dung** nhưng con trỏ vẫn nằm giữa câu thứ hai. Nếu liên tục ghi đè trạng thái văn bản hoặc tạo lại đối tượng điều khiển selection không đúng, con trỏ có thể nhảy về đầu/cuối làm nhập liệu khó chịu.

| Khái niệm | Câu hỏi trả lời | API thường gặp |
|---|---|---|
| Focus | Thành phần nào đang nhận nhập liệu? | **FocusRequester**, **LocalFocusManager** |
| Bàn phím ảo | IME đang mở không, phím hành động là gì? | **KeyboardOptions**, **KeyboardActions**, **LocalSoftwareKeyboardController** |
| Con trỏ/chọn | Ký tự mới chèn ở đâu, phần nào đang được bôi chọn? | **TextFieldValue**, **TextRange** hoặc API text field dạng state |
| Vùng nhìn thấy | Khi IME mở, trường có bị che không? | **imePadding**, cuộn, **BringIntoViewRequester** |
| Giá trị văn bản | Dữ liệu nào được lưu hoặc hiển thị? | **value/onValueChange**, **rememberSaveable**, **ViewModel** |

## 2. Nguồn state của TextField: value và onValueChange

Compose TextField thường dùng giao diện **controlled input**: chủ sở hữu cung cấp văn bản hiện tại và nhận sự kiện khi người dùng thay đổi nội dung.

~~~kotlin
@Composable
fun TitleInputDemo() {
    var title by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = title,
        onValueChange = { newText ->
            title = newText
        },
        label = { Text("Tiêu đề") },
        modifier = Modifier.fillMaxWidth()
    )
}
~~~

Dòng dữ liệu:

~~~mermaid
flowchart LR
    STATE["State chủ sở hữu<br/>title"] --> FIELD["OutlinedTextField<br/>value"]
    FIELD --> EVENT["onValueChange(newText)"]
    EVENT --> STATE
~~~

Nếu callback chỉ in log mà không cập nhật **title**, ô nhập thường không phản ánh ký tự mới như người dùng mong đợi, bởi **value** từ bên ngoài vẫn không đổi.

Một thành phần dùng lại tốt hơn tách state ra:

~~~kotlin
@Composable
fun TitleInput(
    title: String,
    onTitleChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = title,
        onValueChange = onTitleChange,
        label = { Text("Tiêu đề") },
        modifier = modifier
    )
}
~~~

**TitleInput** không cần biết giá trị được giữ bằng rememberSaveable, ViewModel hay SavedStateHandle. Cách tổ chức này gọi là **state hoisting**; nó giúp test focus và nhập liệu mà không cần kết nối Room thật.

**Lưu ý với mỗi lần gõ:** tránh làm nhiều phép biến đổi phá hủy nội dung trong **onValueChange**, ví dụ luôn **trim()** ngay khi người dùng đang gõ khoảng trắng hoặc tự động ghép toàn bộ câu; điều này có thể gây nhảy con trỏ và mất khả năng nhập câu bình thường. Chuẩn hóa tiêu đề khi xác nhận lưu có thể thích hợp hơn, tùy đặc tả nghiệp vụ.

## 3. FocusRequester: chuyển chủ động sang trường cần nhập

Khi màn hình có nhiều trường, có lúc muốn chuyển focus từ **Tiêu đề** sang **Nội dung** sau khi người dùng nhấn **Next**. Compose cung cấp **FocusRequester** để gửi yêu cầu focus đến node đã gắn với nó.

~~~kotlin
@Composable
fun TwoFieldsDemo() {
    var title by rememberSaveable { mutableStateOf("") }
    var body by rememberSaveable { mutableStateOf("") }

    val bodyFocusRequester = remember { FocusRequester() }

    Column {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = {
                    bodyFocusRequester.requestFocus()
                }
            )
        )

        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Nội dung") },
            modifier = Modifier.focusRequester(
                bodyFocusRequester
            ),
            singleLine = false,
            minLines = 4
        )
    }
}
~~~

Ở ví dụ này, **FocusRequester** được nhớ bằng **remember** để không tạo đối tượng mới trên mỗi lần recomposition. Modifier **focusRequester(...)** liên kết nó với trường nội dung. Trong **KeyboardActions(onNext = ...)** của tiêu đề, yêu cầu focus chuyển đến trường nội dung.

**Cần tránh:**

~~~kotlin
@Composable
fun BadAutoFocus() {
    val requester = remember { FocusRequester() }

    // Không gọi requester.requestFocus() trực tiếp ở thân
    // composable khi nó chưa được gắn vào trường.
    requester.requestFocus()
}
~~~

Thân Composable có thể chạy lại nhiều lần; gọi requestFocus ở đó vừa có thể quá sớm (requester chưa được gắn), vừa tạo tác dụng phụ lặp. Gửi yêu cầu trong **callback người dùng** hoặc một **side-effect** đã được quản lý khi node đã tồn tại.

### Focus tự động khi màn hình xuất hiện

Nếu sản phẩm thật sự muốn tự chọn ô tiêu đề khi vào màn hình, có thể dùng:

~~~kotlin
@Composable
fun AutoFocusTitle() {
    val titleRequester = remember { FocusRequester() }
    var title by rememberSaveable { mutableStateOf("") }

    LaunchedEffect(Unit) {
        titleRequester.requestFocus()
    }

    OutlinedTextField(
        value = title,
        onValueChange = { title = it },
        label = { Text("Tiêu đề") },
        modifier = Modifier.focusRequester(titleRequester)
    )
}
~~~

**LaunchedEffect** chạy sau khi composable được tham gia composition theo cơ chế side effect của Compose; nó giúp tránh gọi lại focus từ thân hàm trên mỗi recomposition. Tuy nhiên, không nên tự mở bàn phím trong mọi màn hình: tự focus có thể gây khó chịu khi người dùng chỉ muốn xem nội dung, nhất là với TalkBack hoặc màn hình nhỏ.

Trong dialog, bottom sheet hoặc điều hướng phức tạp, thời điểm đối tượng có thể nhận focus phụ thuộc thành phần hiển thị và vòng đời; hãy kiểm tra hành vi trên giao diện thật, không mặc định thêm **delay()** cố định để “chữa” một lỗi focus.

## 4. LocalFocusManager: di chuyển hoặc bỏ focus

Khi không cần một trường đích có tên riêng, **LocalFocusManager** có thể chuyển focus theo hướng điều hướng:

~~~kotlin
@Composable
fun MoveFocusExample() {
    val focusManager = LocalFocusManager.current

    OutlinedTextField(
        value = "",
        onValueChange = {},
        keyboardOptions = KeyboardOptions(
            imeAction = ImeAction.Next
        ),
        keyboardActions = KeyboardActions(
            onNext = {
                focusManager.moveFocus(FocusDirection.Next)
            }
        )
    )
}
~~~

Đoạn trên chỉ minh họa **API moveFocus**, không phải một ô nhập đầy đủ: giá trị cố định **""** và callback rỗng khiến người dùng không thể sửa được nội dung. Trong sản phẩm thật phải nối với state như mục 2.

**moveFocus(FocusDirection.Next)** tìm ứng viên theo thứ tự focus của giao diện. Phương thức trả kết quả Boolean cho biết có thể chuyển focus theo yêu cầu hay không. Thứ tự thường phụ thuộc cây UI và tính chất focus của thành phần, nhưng không nên phụ thuộc hoàn toàn vào vị trí ngẫu nhiên của các trường khi form có bố cục phức tạp.

Khi muốn bỏ focus:

~~~kotlin
val focusManager = LocalFocusManager.current

Button(onClick = {
    focusManager.clearFocus()
}) {
    Text("Bỏ focus")
}
~~~

**clearFocus()** không có nghĩa tự động xác nhận hay lưu biểu mẫu. Nó chỉ thay đổi trạng thái focus. Việc bàn phím ảo ẩn theo sau có thể phụ thuộc vào IME và cách tổ chức ứng dụng.

### Khi nào dùng FocusRequester, khi nào dùng FocusManager?

| Nhu cầu | Giải pháp |
|---|---|
| Chuyển thẳng đến trường **Nội dung** | **bodyFocusRequester.requestFocus()** |
| Chuyển theo thứ tự thành phần | **focusManager.moveFocus(FocusDirection.Next)** |
| Rời chế độ sửa sau khi hoàn tất thành công | **focusManager.clearFocus()** và có thể yêu cầu ẩn IME |
| Tập trung trường bị lỗi sau khi xác thực | **FocusRequester** tương ứng với trường lỗi |
| Quan sát trạng thái đang focus để đổi viền/thông báo | **Modifier.onFocusChanged { ... }** |
| Tự đặt focus khi màn hình vừa vào composition | **LaunchedEffect** khi có lý do UX và node đã hiện |

## 5. KeyboardOptions và KeyboardActions: hướng dẫn IME

**KeyboardOptions** mô tả kiểu nhập và hành động mong muốn, còn **KeyboardActions** cung cấp callback khi người dùng bấm hành động tương ứng trên bàn phím ảo.

Ví dụ một ô **Tìm kiếm** một dòng:

~~~kotlin
@Composable
fun SearchBar(
    query: String,
    onQueryChange: (String) -> Unit,
    onSearch: () -> Unit
) {
    OutlinedTextField(
        value = query,
        onValueChange = onQueryChange,
        singleLine = true,
        label = { Text("Tìm ghi chú") },
        keyboardOptions = KeyboardOptions(
            keyboardType = KeyboardType.Text,
            imeAction = ImeAction.Search
        ),
        keyboardActions = KeyboardActions(
            onSearch = onSearch
        )
    )
}
~~~

Trong form nhiều trường, thường dùng **ImeAction.Next** ở trường chưa phải cuối. Ở trường cuối **một dòng**, có thể dùng **ImeAction.Done** và xử lý bằng **onDone**, nhưng không nhất thiết tự lưu dữ liệu ngay khi IME gửi Done: cần xét validation và nút xác nhận của sản phẩm.

### Các hành động thường gặp

| ImeAction | Ý nghĩa dự kiến | Tình huống |
|---|---|---|
| **Next** | Chuyển sang trường nhập kế tiếp | Tiêu đề → mô tả, email → mật khẩu |
| **Done** | Hoàn tất nhập trong trường hiện tại | Trường một dòng ở cuối form |
| **Search** | Gửi yêu cầu tìm kiếm | Ô tìm nội dung |
| **Send** | Gửi một nội dung | Tin nhắn ngắn theo yêu cầu UX |
| **Go** | Điều hướng đến đích | Địa chỉ URL hoặc mã tra cứu |
| **Default** | Hành động do hệ thống/IME chọn theo ngữ cảnh | Nhập văn bản nhiều dòng cần xuống dòng |

**ImeAction là yêu cầu giao diện**, không bảo đảm tất cả bàn phím Android có cùng biểu tượng hoặc hành vi. Phím Enter của **bàn phím vật lý**, IME của hãng thiết bị, trình gõ tiếng Việt và các phương thức nhập hỗ trợ tiếp cận có thể khác nhau. Không đặt tính đúng đắn của việc lưu dữ liệu chỉ lên một nhãn phím IME.

### KeyboardType không phải là validation

~~~kotlin
KeyboardOptions(
    keyboardType = KeyboardType.Email,
    imeAction = ImeAction.Next
)
~~~

**KeyboardType.Email** chủ yếu yêu cầu một bố cục bàn phím thuận tiện cho địa chỉ email. Nó **không bảo đảm** chuỗi hợp lệ, không ngăn nội dung dán (paste) sai định dạng và không thay thế kiểm tra dữ liệu ở ViewModel/repository hoặc máy chủ.

Tương tự, **KeyboardCapitalization.Sentences** là gợi ý viết hoa đầu câu cho bàn phím. Nó không tự biến mọi ký tự đầu câu thành chữ hoa nếu IME hoặc thiết bị không áp dụng.

## 6. Nhập nhiều dòng: khi Enter là dấu xuống dòng

Với ứng dụng ghi chú, trường **Nội dung** có thể chứa nhiều đoạn và ký tự xuống dòng. Đây là nơi cần phân biệt rõ **Enter** với **Done/Send**.

Ví dụ:

~~~kotlin
@Composable
fun NoteBodyField(
    body: String,
    onBodyChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = body,
        onValueChange = onBodyChange,
        label = { Text("Nội dung") },
        modifier = modifier.fillMaxWidth(),
        singleLine = false,
        minLines = 4,
        maxLines = 8,
        keyboardOptions = KeyboardOptions(
            capitalization = KeyboardCapitalization.Sentences,
            keyboardType = KeyboardType.Text,
            imeAction = ImeAction.Default
        )
    )
}
~~~

**Giải thích chi tiết:**

- **singleLine = false**: trường được phép hiển thị và nhập nhiều dòng.
- **minLines = 4**: dành chỗ tối thiểu cho khoảng bốn dòng văn bản, giúp người dùng nhận ra đây là vùng viết nội dung dài.
- **maxLines = 8**: giới hạn số dòng nhìn thấy trước khi phần nội dung phải cuộn bên trong; **không phải giới hạn số dòng dữ liệu được nhập**.
- **ImeAction.Default**: để hành vi IME phù hợp với trường nhiều dòng; người dùng cần một cách nhập xuống dòng thay vì phím **Done** tự lưu.
- **onValueChange**: nhận nguyên văn chuỗi mới, có thể chứa ký tự **\n** khi người dùng xuống dòng.

Ví dụ giá trị thực:

~~~text
Mục tiêu hôm nay:
- Đọc Kotlin Flow
- Viết UI Jetpack Compose

Ghi nhớ cách hoist state.
~~~

Chuỗi được lưu có thể chứa các ký tự xuống dòng ở giữa. Việc hiển thị ở TextField sẽ xuống dòng tự nhiên; nếu cần hiển thị lại trong một **Text** khác, dữ liệu xuống dòng vẫn là một phần của chuỗi.

**Không ép trường nội dung nhiều dòng thành singleLine** chỉ vì muốn ẩn phím Enter. Làm vậy có thể khiến người dùng không thể nhập đoạn văn và phải dùng workaround không cần thiết.

### Enter và nút lưu là hai thao tác khác nhau

Đối với **ghi chú nhiều dòng**, trải nghiệm rõ ràng thường là:

1. Trường **Tiêu đề** dùng **ImeAction.Next** để chuyển sang **Nội dung**.
2. Trường **Nội dung** cho phép nhấn **Enter** tạo dòng mới.
3. Nút **Lưu** có nhãn riêng, nằm ngoài TextField, dùng để xác thực và ghi dữ liệu.

Nếu sản phẩm là giao diện chat, có thể chọn chính sách **Enter để gửi, Shift+Enter để xuống dòng** trên bàn phím vật lý. Nhưng chính sách này cần đặc tả riêng, kiểm tra hành vi với IME và hỗ trợ tiếp cận; không mặc định áp dụng cho biểu mẫu ghi chú.

### Hạn chế dữ liệu phải rõ ràng

**maxLines** không ngăn người dùng nhập đoạn thứ chín. Nếu yêu cầu sản phẩm cho phép tối đa **2.000 ký tự**, hãy kiểm tra số ký tự ở tầng xử lý dữ liệu và hiển thị bộ đếm phù hợp. Đừng nhầm **giới hạn dòng hiển thị** với **giới hạn nội dung lưu trữ**. Với tiếng Việt và emoji, việc tính “số ký tự” cũng phải có định nghĩa sản phẩm: UTF-16 code units, Unicode code points hay grapheme clusters có thể cho các số đếm khác nhau.

## 7. Ví dụ chính: biểu mẫu ghi chú có điều hướng focus

Ta xây dựng một **NoteEditorForm** có thể dùng lại ở trang **Tạo ghi chú** hoặc **Sửa ghi chú**. Thành phần nhận giá trị và callback; nó không trực tiếp gọi Room hay WorkManager.

~~~kotlin
@Composable
fun NoteEditorForm(
    title: String,
    body: String,
    titleError: String?,
    bodyError: String?,
    validationAttempt: Int,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSaveClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val titleFocusRequester = remember { FocusRequester() }
    val bodyFocusRequester = remember { FocusRequester() }

    LaunchedEffect(validationAttempt) {
        if (validationAttempt > 0) {
            when {
                titleError != null ->
                    titleFocusRequester.requestFocus()
                bodyError != null ->
                    bodyFocusRequester.requestFocus()
            }
        }
    }

    Column(
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier
                .fillMaxWidth()
                .testTag("titleInput")
                .focusRequester(titleFocusRequester),
            singleLine = true,
            isError = titleError != null,
            supportingText = {
                if (titleError != null) Text(titleError)
            },
            keyboardOptions = KeyboardOptions(
                capitalization = KeyboardCapitalization.Sentences,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = { bodyFocusRequester.requestFocus() }
            )
        )

        OutlinedTextField(
            value = body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") },
            modifier = Modifier
                .fillMaxWidth()
                .testTag("bodyInput")
                .focusRequester(bodyFocusRequester),
            singleLine = false,
            minLines = 4,
            maxLines = 8,
            isError = bodyError != null,
            supportingText = {
                if (bodyError != null) Text(bodyError)
            },
            keyboardOptions = KeyboardOptions(
                capitalization = KeyboardCapitalization.Sentences,
                imeAction = ImeAction.Default
            )
        )

        Button(
            onClick = onSaveClick,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Lưu ghi chú")
        }
    }
}
~~~

Để dùng trong dự án, import những API tương ứng: **@Composable**, **remember**, **LaunchedEffect**, **FocusRequester**, **Modifier.focusRequester**, **Modifier.testTag**, **Column**, **verticalScroll**, **rememberScrollState**, **padding**, **Arrangement**, **dp**, **KeyboardOptions**, **KeyboardActions**, **ImeAction**, **KeyboardCapitalization**, cùng các thành phần Material 3.

**Điểm thiết kế:**

- **Title** một dòng, phím **Next** chuyển sang trường nội dung thông qua bodyFocusRequester.
- **Body** nhiều dòng, không dùng Done để mặc định lưu khi nhấn Enter.
- **isError** và **supportingText** thể hiện lỗi bên cạnh trường liên quan; người dùng không phải đoán form sai ở đâu.
- **validationAttempt** chỉ là tín hiệu cho phép form yêu cầu focus trường lỗi khi người dùng đã thử lưu. Khi giá trị này tăng, **LaunchedEffect** chạy lại; nó không gọi requestFocus từ thân Composable.
- **Form stateless về dữ liệu nghiệp vụ**: title, body và các lỗi do chủ sở hữu truyền xuống. Việc nhớ FocusRequester là chi tiết UI nội bộ hợp lý, không biến form thành nguồn sự thật của ghi chú.
- **testTag** giúp UI test chọn đúng trường mà không phụ thuộc nhãn đang ở tiếng Việt hay tiếng Anh.
- **verticalScroll** cho phép cuộn biểu mẫu khi không đủ không gian; việc tránh bàn phím che nội dung được xử lý thêm ở mục 9.

Với sản phẩm thật, nên đưa các chuỗi tiếng Việt hiển thị thành **string resources** để hỗ trợ bản địa hóa. Giá trị **title/body** có thể được lưu qua ViewModel; các thông báo lỗi có thể được biểu diễn bằng mã lỗi để UI chọn chuỗi theo ngôn ngữ hiện tại.

## 8. Chủ sở hữu state và kiểm tra lỗi trước khi lưu

Một wrapper demo giữ state nhỏ bằng **rememberSaveable** và truyền xuống NoteEditorForm:

~~~kotlin
@Composable
fun NoteEditorDemo() {
    var title by rememberSaveable { mutableStateOf("") }
    var body by rememberSaveable { mutableStateOf("") }
    var validationAttempt by rememberSaveable {
        mutableStateOf(0)
    }
    var savedMessage by remember { mutableStateOf(false) }

    val titleError =
        if (validationAttempt > 0 && title.isBlank()) {
            "Vui lòng nhập tiêu đề"
        } else null

    val bodyError =
        if (validationAttempt > 0 && body.isBlank()) {
            "Vui lòng nhập nội dung"
        } else null

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
    ) {
        NoteEditorForm(
            title = title,
            body = body,
            titleError = titleError,
            bodyError = bodyError,
            validationAttempt = validationAttempt,
            onTitleChange = {
                title = it
                savedMessage = false
            },
            onBodyChange = {
                body = it
                savedMessage = false
            },
            onSaveClick = {
                validationAttempt += 1

                if (title.isNotBlank() && body.isNotBlank()) {
                    savedMessage = true
                }
            },
            modifier = Modifier.weight(1f)
        )
        if (savedMessage) {
            Text(
                text = "Biểu mẫu hợp lệ (demo chưa ghi vào Room)",
                modifier = Modifier.padding(16.dp)
            )
        }
    }
}
~~~

**Lưu ý về demo:** giá trị **savedMessage** chỉ điều khiển dòng xác nhận biểu mẫu hợp lệ, không phải lệnh ghi database. **Modifier.weight(1f)** dành phần chiều cao còn lại cho form cuộn; dòng xác nhận nằm bên dưới form khi xuất hiện. Trong một ứng dụng hoàn chỉnh, nên dùng ViewModel để xử lý thao tác **save**, trạng thái loading/success/error và giao tiếp với repository. Phần UI chỉ phát sự kiện và hiển thị kết quả tương ứng.

**Quy tắc validation trong ví dụ:**

| Trường hợp | Kết quả |
|---|---|
| Title và body đều rỗng; nhấn Lưu lần đầu | Title có lỗi, focus quay về Title |
| Title hợp lệ nhưng body rỗng | Body có lỗi, focus chuyển đến Body |
| Cả hai hợp lệ | Trạng thái demo được coi là hợp lệ; không tự lưu Room |
| Body chứa nhiều dấu xuống dòng nhưng không có ký tự nội dung | **isBlank()** vẫn xác định không có nội dung hữu ích |
| Đang nhập tiếp sau lần lưu lỗi | Lỗi tính lại từ state hiện tại, không cần lưu một bản titleError độc lập |

**Vì sao validationAttempt là số đếm thay vì Boolean?** Nếu chỉ lưu **hasTriedSave = true**, mỗi lần nhấn Lưu tiếp theo khi giá trị vẫn true có thể không kích hoạt lại **LaunchedEffect**. Số đếm cho phép mỗi lần thử gửi một tín hiệu focus mới. Các hệ thống lớn hơn có thể dùng sự kiện điều hướng focus riêng trong UI layer; điều quan trọng là không dùng một side effect chạy vô hạn mỗi recomposition.

**Chú ý về vị trí hiển thị:** thông báo demo chỉ là văn bản xác nhận đầu vào hợp lệ; nếu cần phản hồi thao tác lưu thật, hãy đợi repository trả kết quả rồi hiển thị Snackbar, trạng thái hoặc điều hướng phù hợp, thay vì báo thành công trước khi Room ghi xong.

## 9. Bàn phím che nút Lưu: Insets, imePadding và cuộn

Khi IME xuất hiện, nó chiếm một phần vùng hiển thị. Trên điện thoại nhỏ hoặc khi người dùng tăng font scale, trường nội dung và nút Lưu có thể nằm sau bàn phím.

Một cấu hình thường dùng là cho **vùng form cuộn được** và áp **IME insets**:

~~~kotlin
@Composable
fun NoteEditorScaffold(
    title: String,
    body: String,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
    ) {
        NoteEditorForm(
            title = title,
            body = body,
            titleError = null,
            bodyError = null,
            validationAttempt = 0,
            onTitleChange = onTitleChange,
            onBodyChange = onBodyChange,
            onSaveClick = onSave,
            modifier = Modifier.fillMaxSize()
        )
    }
}
~~~

Bên trong NoteEditorForm đã có **verticalScroll(rememberScrollState())**. **Modifier.imePadding()** áp phần đệm dựa trên insets của bàn phím mà Compose nhận được, giúp bố cục tránh vùng bàn phím khi window được cấu hình phù hợp.

**Để kiểm tra đúng trên Android:**

1. Xác nhận Activity và cách bật **edge-to-edge** đang xử lý **WindowInsets** thống nhất.
2. Với kiến trúc window phù hợp, cân nhắc **windowSoftInputMode="adjustResize"** để hệ thống có thể báo vùng hiển thị khi IME xuất hiện. Việc hoạt động chính xác còn tùy cấu hình edge-to-edge và phiên bản Android.
3. Đừng áp **imePadding** lặp lại không có chủ đích ở nhiều tầng cho cùng một vùng; modifier inset có cơ chế tiêu thụ/khấu trừ phần đã xử lý, nên cần quan sát layout thật.
4. Kiểm tra trường đang focus vẫn có thể cuộn đến vùng nhìn thấy và nút Lưu có thể thao tác.
5. Thử cả **portrait**, **landscape**, bàn phím lớn, bàn phím có hàng gợi ý, font scale và chế độ chia đôi cửa sổ.

Một ví dụ cấu hình trong **AndroidManifest.xml**:

~~~xml
<activity
    android:name=".MainActivity"
    android:windowSoftInputMode="adjustResize"
    android:exported="true">
    <!-- Các intent-filter khác được cấu hình ở dự án thật. -->
</activity>
~~~

Đây là **đoạn minh họa thuộc tính Activity**, không phải toàn bộ Manifest để phát hành. **adjustResize** không thay thế hoàn toàn việc dùng insets trong Compose và không bảo đảm mọi thiết bị sẽ xử lý như nhau khi edge-to-edge đang hoạt động.

### Khi cuộn tự động chưa đủ: BringIntoViewRequester

Trong một màn hình có nhiều thành phần lồng nhau hoặc custom scroll container, bạn có thể muốn yêu cầu đưa trường focus vào vùng nhìn thấy:

~~~kotlin
@Composable
fun BringFocusedFieldIntoView(
    value: String,
    onValueChange: (String) -> Unit
) {
    val requester = remember { BringIntoViewRequester() }
    val scope = rememberCoroutineScope()

    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Ghi chú dài") },
        modifier = Modifier
            .fillMaxWidth()
            .bringIntoViewRequester(requester)
            .onFocusChanged { state ->
                if (state.isFocused) {
                    scope.launch {
                        requester.bringIntoView()
                    }
                }
            },
        minLines = 4,
        maxLines = 8
    )
}
~~~

**BringIntoViewRequester.bringIntoView()** yêu cầu các scrollable parent thích hợp điều chỉnh vị trí để vùng thành phần được nhìn thấy. Nó không tự tạo vùng cuộn nếu bố cục cha không thể cuộn. Khi IME đang mở/đang chuyển động, thời điểm insets được cập nhật có thể ảnh hưởng kết quả; nên kiểm tra trên thiết bị, tránh thêm delay cố định theo cảm tính.

**Không phải mọi TextField đều cần BringIntoViewRequester.** Với Column cuộn và imePadding đúng, nhiều form thông thường đã hoạt động tốt. Chỉ bổ sung nếu xác định có trường hợp bị che thực sự.

## 10. Yêu cầu hiện/ẩn bàn phím đúng hoàn cảnh

Compose cung cấp **LocalSoftwareKeyboardController.current**. Nó có thể bằng null trong môi trường không có bàn phím phần mềm.

~~~kotlin
@Composable
fun KeyboardControlExample() {
    val focusManager = LocalFocusManager.current
    val keyboardController =
        LocalSoftwareKeyboardController.current

    Button(onClick = {
        keyboardController?.hide()
        focusManager.clearFocus()
    }) {
        Text("Đóng bàn phím")
    }
}
~~~

Tách bạch hai thao tác:

- **keyboardController?.hide()**: yêu cầu IME ẩn, nhưng không nhất thiết thay đổi focus của TextField.
- **focusManager.clearFocus()**: bỏ focus trong Compose; thường làm IME không còn lý do hiển thị, nhưng cách hệ thống phản hồi có thể khác giữa thiết bị.
- **keyboardController?.show()**: yêu cầu IME hiện; thông thường nên đảm bảo một TextField có focus trước, và cũng không nên coi đây là cách ép bàn phím phải xuất hiện.

Nếu biểu mẫu **không hợp lệ**, không nên lập tức xóa focus và ẩn bàn phím, vì người dùng cần sửa nội dung. Khi **lưu thành công**, có thể:

1. Cập nhật trạng thái thành công từ ViewModel/repository.
2. Theo chính sách UX, yêu cầu ẩn IME và bỏ focus ở **route hoặc event UI**.
3. Đóng màn hình, hiển thị snackbar hoặc điều hướng theo yêu cầu sản phẩm.

Không tự động ẩn bàn phím ở mọi lần người dùng chạm ngoài TextField nếu điều đó gây mất ngữ cảnh nhập hoặc ảnh hưởng hỗ trợ tiếp cận.

## 11. Vị trí con trỏ và chọn văn bản khi chỉnh sửa

Nếu chỉ cần nội dung chuỗi, API **value: String/onValueChange(String)** thường đủ để xây dựng biểu mẫu. Khi cần điều khiển **selection** cụ thể, có thể dùng **TextFieldValue**:

~~~kotlin
@Composable
fun SelectTitleExample() {
    var state by remember {
        mutableStateOf(
            TextFieldValue(
                text = "Ghi chú Kotlin",
                selection = TextRange(0, 7)
            )
        )
    }

    OutlinedTextField(
        value = state,
        onValueChange = { state = it },
        label = { Text("Tiêu đề") },
        singleLine = true
    )
}
~~~

**TextRange(0, 7)** minh họa vùng chọn từ vị trí bắt đầu đến vị trí sau ký tự thứ bảy của chuỗi. **TextFieldValue** còn mang thông tin composition phục vụ IME. Khi dùng TextFieldValue, đừng liên tục tạo lại đối tượng với selection mặc định mỗi recomposition, vì có thể làm gián đoạn việc nhập dấu tiếng Việt, di chuyển cursor hoặc chọn văn bản.

**Lưu ý về API:** thư viện Compose cũng có các TextField **dạng state-based** với đối tượng quản lý text/selection ở một số phiên bản. Hãy chọn một mô hình nhất quán với phiên bản Material 3 đang sử dụng và với nhu cầu xử lý nhập liệu; bài học dùng value-based TextField vì cơ chế **state hoisting** và **FocusRequester** dễ quan sát.

### Tiếng Việt, emoji và bàn phím gợi ý

Trong quá trình IME đang ghép dấu hoặc đề xuất từ, có thể có giai đoạn văn bản còn ở trạng thái composition. Những hàm biến đổi chuỗi quá mạnh ngay trong mỗi **onValueChange** có thể làm IME hoạt động khó đoán. Đặc biệt:

- Tránh đổi toàn bộ chuỗi sang Title Case trên mỗi ký tự.
- Tránh xóa mọi dấu cách, tab hoặc xuống dòng trong một trường nhập nội dung tự do.
- Kiểm tra thực tế với các bộ gõ tiếng Việt, dấu kết hợp và emoji.
- Nếu cần giới hạn nhập, xác định rõ quy tắc ký tự và phản hồi hợp lý; không vô tình cắt giữa một cụm emoji hoặc ký tự đang được IME ghép.

## 12. Validation, lỗi và khả năng tiếp cận

**Focus chỉ là một phần của xử lý lỗi.** Form tốt cần giúp người dùng hiểu lỗi nằm ở đâu, phải sửa gì và lỗi còn tồn tại hay đã được xử lý.

Ví dụ Material 3:

~~~kotlin
OutlinedTextField(
    value = title,
    onValueChange = onTitleChange,
    label = { Text("Tiêu đề") },
    isError = titleError != null,
    supportingText = {
        if (titleError != null) {
            Text(text = titleError)
        }
    }
)
~~~

**isError** giúp Material thể hiện trạng thái lỗi bằng kiểu hiển thị phù hợp. **supportingText** cho biết nguyên nhân. Nếu ứng dụng sử dụng thành phần custom, cần quan tâm semantics của lỗi để người dùng TalkBack có thể nhận ra thông báo; có thể dùng **Modifier.semantics { error("...") }** theo thiết kế semantics thực tế.

Để hỗ trợ truy cập:

- Mỗi trường có **label** hoặc mô tả rõ ràng, không dùng placeholder làm cách duy nhất để truyền ý nghĩa.
- Không chỉ đổi màu đỏ để báo lỗi: cần văn bản lỗi dễ hiểu.
- Focus theo thứ tự hợp lý và có thể điều khiển được bằng bàn phím vật lý/thiết bị hỗ trợ.
- Tránh tự cướp focus liên tục khi người dùng đang sửa; chỉ focus trường lỗi tại thời điểm validation cần thiết.
- Nút Lưu có vùng tương tác đủ lớn, không bị IME che và có nhãn rõ.
- Kiểm tra cỡ chữ lớn, các trường nhiều dòng, văn bản tiếng Việt có dấu và trình đọc màn hình.
- Không yêu cầu người dùng phải tìm một phím IME cụ thể để lưu; nút xác nhận vẫn nên truy cập được.

### Khi nào hiển thị lỗi?

Có một số chính sách hợp lý:

| Thời điểm | Lợi ích | Điều cần tránh |
|---|---|---|
| Ngay khi nhập | Phản hồi sớm | Báo đỏ ngay khi người dùng chưa kịp viết |
| Khi rời trường (**onFocusChanged**) | Hợp lý cho trường đã được chỉnh sửa | Mất thông báo khi người dùng chuyển focus |
| Khi nhấn **Lưu** | Rõ ràng, chỉ báo khi người dùng gửi | Cần focus trường lỗi và giữ dữ liệu đã nhập |
| Sau lần Lưu lỗi, tiếp tục cập nhật khi chỉnh sửa | Người dùng thấy lỗi biến mất khi sửa đúng | Tránh re-request focus trên mỗi ký tự |

Ví dụ NoteEditorForm chọn chính sách **sau lần nhấn Lưu**, sau đó lỗi được tính lại khi nội dung thay đổi. Ở ứng dụng thật, validation nên kiểm tra thêm ràng buộc nghiệp vụ của tiêu đề và nội dung, không chỉ **isBlank()**.

## 13. Từ biểu mẫu Compose đến ViewModel, Room và WorkManager

**FocusRequester** và trạng thái IME là chi tiết của UI; **nội dung ghi chú** và thao tác lưu thuộc tầng nghiệp vụ phù hợp. Phân chia hợp lý:

~~~mermaid
flowchart TD
    UI["NoteEditorForm<br/>value, callback, focus, IME"] --> EVENT["onTitleChange / onBodyChange / onSave"]
    EVENT --> VM["NoteEditorViewModel<br/>UiState + validation"]
    VM --> REPO["NotesRepository<br/>quy tắc lưu"]
    REPO --> DB["Room<br/>ghi ghi chú cục bộ"]
    REPO --> SYNC["Đặt lịch WorkManager<br/>đồng bộ khi có mạng"]
    DB --> FLOW["Flow ghi chú"]
    FLOW --> VM
    VM -- "UiState cập nhật" --> UI
~~~

Mẫu UiState:

~~~kotlin
data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val saving: Boolean = false,
    val titleError: Boolean = false,
    val bodyError: Boolean = false
)
~~~

**UiState** có thể giữ mã lỗi hoặc Boolean cho form để UI dùng **stringResource()** hiển thị thông báo dịch theo locale. ViewModel không cần sở hữu **FocusRequester**: FocusRequester là đối tượng gắn với node UI, không thích hợp lưu vào ViewModel, SavedStateHandle hoặc Room.

Ví dụ thao tác xử lý lưu ở mức mô hình:

~~~kotlin
fun onSave() {
    viewModelScope.launch {
        val current = uiState.value

        if (current.title.isBlank() || current.body.isBlank()) {
            // Cập nhật state lỗi; UI focus trường lỗi.
            return@launch
        }

        // Ví dụ nghiệp vụ:
        // repository.saveNote(current.title.trim(), current.body)
        // syncScheduler.scheduleIfNeeded()
        // cập nhật trạng thái lưu thành công
    }
}
~~~

Đoạn này minh họa nơi đặt trách nhiệm, không phải một ViewModel đầy đủ; **uiState**, **repository** và **syncScheduler** phải được khai báo thực tế. Trong ứng dụng thật, **Room** thường dùng **suspend DAO** cho ghi dữ liệu; không chạy truy vấn blocking trên Main. **WorkManager** dùng khi đồng bộ cần được hệ thống lên lịch, có điều kiện mạng và retry. Không tạo một Worker riêng cho mỗi ký tự người dùng gõ.

**Nhập nhiều dòng không đồng nghĩa dữ liệu đã lưu:** khi người dùng nhập xuống dòng, **body** là trạng thái đang sửa; chỉ khi thao tác lưu hợp lệ thành công mới cập nhật bản ghi Room. Nếu sản phẩm cần autosave bản nháp, đó là quy tắc riêng cần debounce, xử lý vòng đời và chính sách xung đột.

### Khôi phục sau thay đổi cấu hình và process death

- **remember** giữ state giữa recomposition, không phải cơ chế lưu bền vững.
- **rememberSaveable** phù hợp với những giá trị UI nhỏ, có thể khôi phục qua saved instance state trong điều kiện thích hợp.
- **ViewModel** duy trì state màn hình qua thay đổi cấu hình khi vòng đời cho phép.
- **SavedStateHandle** có thể giữ query, ID ghi chú hoặc nội dung nhập ngắn cần phục hồi, nhưng không thay thế lưu bản nháp thực sự.
- **Room** là nơi lưu ghi chú bền vững; WorkManager được dùng để đồng bộ dữ liệu đã lưu theo chính sách ứng dụng.

Hãy cẩn thận với **body nhiều dòng rất dài**: đưa văn bản lớn hoặc tệp đính kèm vào SavedStateHandle/rememberSaveable có thể vượt giới hạn saved state. Với yêu cầu không mất dữ liệu, cân nhắc lưu nháp vào Room thay vì phụ thuộc hoàn toàn vào Bundle.

## 14. Kiểm thử Compose UI: focus Next và nội dung nhiều dòng

Với **Compose UI test**, bạn có thể kiểm tra cấu trúc nhập liệu mà không cần kết nối máy chủ hoặc Room thật. Các ví dụ dùng **createComposeRule()** và **testTag** đã đặt ở NoteEditorForm.

### Test: phím Next chuyển focus đến nội dung

~~~kotlin
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule
import org.junit.Test

class NoteEditorFocusTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun nextFromTitleFocusesBody() {
        composeRule.setContent {
            var title by remember { mutableStateOf("") }
            var body by remember { mutableStateOf("") }

            NoteEditorForm(
                title = title,
                body = body,
                titleError = null,
                bodyError = null,
                validationAttempt = 0,
                onTitleChange = { title = it },
                onBodyChange = { body = it },
                onSaveClick = {}
            )
        }

        composeRule.onNodeWithTag("titleInput")
            .performClick()

        composeRule.onNodeWithTag("titleInput")
            .assertIsFocused()

        composeRule.onNodeWithTag("titleInput")
            .performImeAction()

        composeRule.onNodeWithTag("bodyInput")
            .assertIsFocused()
    }
}
~~~

**Test này** kiểm tra hành động IME trong cây semantics Compose và kết quả focus ở trường đích. Kết quả trên Emulator hoặc thiết bị với bàn phím thật cũng nên được xác minh, vì hình thức hiển thị phím Next thuộc IME.

### Test: văn bản xuống dòng được giữ nguyên

~~~kotlin
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteEditorMultilineTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun bodyAcceptsNewlines() {
        var recordedBody = ""

        composeRule.setContent {
            var title by remember { mutableStateOf("") }
            var body by remember { mutableStateOf("") }

            NoteEditorForm(
                title = title,
                body = body,
                titleError = null,
                bodyError = null,
                validationAttempt = 0,
                onTitleChange = { title = it },
                onBodyChange = { newValue ->
                    body = newValue
                    recordedBody = newValue
                },
                onSaveClick = {}
            )
        }

        val text = "Dòng thứ nhất\nDòng thứ hai"

        composeRule.onNodeWithTag("bodyInput")
            .performTextInput(text)

        composeRule.runOnIdle {
            assertEquals(text, recordedBody)
        }
    }
}
~~~

Bài test này kiểm tra **giá trị chuỗi** nhận qua callback, bao gồm ký tự xuống dòng. Nó không thay thế kiểm tra **phím Enter vật lý/IME** trên thiết bị: IME có thể cấu hình phím hành động, bố cục và quy tắc nhập tiếng Việt khác với cơ chế gửi nội dung của test.

### Các ca kiểm thử nên bổ sung

| Ca | Thao tác | Kỳ vọng |
|---|---|---|
| F01 | Mở form, nhập tiêu đề rồi nhấn Next | Focus chuyển đến Nội dung |
| F02 | Nhập **Dòng 1**, Enter, **Dòng 2** | Body chứa một ký tự xuống dòng giữa hai dòng |
| F03 | Nhấn Lưu khi cả hai trường rỗng | Hiện lỗi Title, focus đến Title |
| F04 | Title hợp lệ, body rỗng, nhấn Lưu | Hiện lỗi Body, focus đến Body |
| F05 | Cả hai trường hợp lệ, nhấn Lưu | Đi vào luồng save; không bị mất văn bản |
| F06 | Bàn phím mở trên màn hình nhỏ | Trường đang nhập và nút Lưu có thể cuộn tới |
| F07 | Bàn phím vật lý, dùng Tab/Next | Thứ tự focus hợp lý |
| F08 | Dán đoạn văn nhiều dòng | Các newline được giữ theo chính sách nội dung |
| F09 | Xoay màn hình hoặc tái tạo Activity | State nhỏ được khôi phục theo cơ chế đã chọn |
| F10 | Chuyển sang TalkBack và tăng font scale | Label, lỗi và nút tương tác vẫn sử dụng được |

Có thể dùng thêm **instrumented tests** trên Emulator/thiết bị để kiểm tra việc IME thật hiển thị, cuộn và thao tác focus khi Android chạy đầy đủ. UI test bằng semantics không xác nhận toàn bộ hành vi của hệ thống bàn phím.

## 15. Những lỗi phổ biến và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi **requestFocus()** trong thân Composable | Có thể gọi quá sớm hoặc lặp trên recomposition | Gọi từ sự kiện hoặc **LaunchedEffect** phù hợp |
| Tạo mới **FocusRequester()** mỗi recomposition | Mất liên kết với focus target | Dùng **remember { FocusRequester() }** |
| Đặt **ImeAction.Done** ở nội dung ghi chú nhiều dòng mà không xét UX | Phím Enter có thể không tạo newline như mong đợi | Dùng **singleLine=false**, IME mặc định và nút Lưu riêng |
| Nghĩ **maxLines=8** là chỉ nhập tối đa tám dòng | Dữ liệu vẫn có thể dài hơn phần hiển thị | Validation độ dài riêng, không dựa vào maxLines |
| Chỉ gọi **keyboardController.hide()** và nghĩ đã clear focus | TextField có thể vẫn giữ focus | Quản lý riêng focus và bàn phím theo nhu cầu |
| Chỉ gọi **clearFocus()** và coi form đã lưu | Nội dung chưa được validate hay persist | Lưu qua ViewModel/repository rồi mới xử lý UI |
| Không có vùng cuộn hoặc không xử lý IME insets | Nút và trường bị bàn phím che | **verticalScroll + imePadding** và kiểm tra layout |
| Bắt người dùng nhấn Done mới lưu được | Không phù hợp bàn phím vật lý/accessibility | Cung cấp nút Lưu rõ ràng |
| Dùng **KeyboardType.Email** thay cho validation | Có thể lưu email không hợp lệ | Kiểm tra dữ liệu theo yêu cầu sản phẩm |
| Ghi đè **TextFieldValue** và selection trên mỗi ký tự | Nhảy con trỏ, lỗi ghép dấu | Giữ state text/selection nhất quán |
| Xóa nội dung trước khi Room lưu thành công | Có nguy cơ mất bản nháp khi lỗi mạng/DB | Giữ UiState, xác nhận kết quả lưu và xử lý lỗi |
| Focus liên tục vào trường lỗi trong mọi recomposition | Cản trở người dùng sửa và chuyển trường | Gửi focus theo **validationAttempt** hoặc sự kiện rõ ràng |

### Phân biệt logic bàn phím với logic dữ liệu

Những giá trị sau thuộc **UI**: trường nào đang focus, IME có mở, vị trí cuộn, cursor selection. Những giá trị sau có thể thuộc **state màn hình/nghiệp vụ**: tiêu đề, nội dung, các lỗi validation, tiến trình ghi Room, kết quả đồng bộ. Không nên đưa đối tượng **FocusRequester** vào Room hoặc dùng **WorkManager** để thay một thao tác chuyển focus.

## 16. Bài thực hành: sửa biểu mẫu nhập ghi chú

**Bối cảnh:** Ứng dụng ghi chú Android dùng **Material 3, Jetpack Compose**, ViewModel giữ state nhập, Room lưu ghi chú khi nhấn Lưu, WorkManager đồng bộ khi có mạng.

Biểu mẫu ban đầu có vấn đề:

~~~kotlin
@Composable
fun BrokenNoteForm() {
    var title by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") }
        )
        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Nội dung") },
            singleLine = true
        )
        Button(onClick = { /* lưu */ }) {
            Text("Lưu")
        }
    }
}
~~~

**Yêu cầu:**

1. Chuyển trường tiêu đề thành **singleLine = true**, cấu hình **ImeAction.Next**.
2. Tạo **bodyFocusRequester** bằng remember, gắn vào trường nội dung và xử lý **onNext** để focus đi từ tiêu đề sang nội dung.
3. Chuyển nội dung thành **singleLine = false**, tối thiểu bốn dòng, tối đa tám dòng nhìn thấy, cho phép ký tự xuống dòng.
4. Chuyển state title/body lên một chủ sở hữu phù hợp hoặc tạo API stateless để màn hình có thể dùng lại form.
5. Khi nhấn Lưu, kiểm tra cả hai trường **không chỉ chứa khoảng trắng**. Nếu sai, hiển thị lỗi và focus trường sai đầu tiên; không xóa nội dung đã nhập.
6. Bảo đảm biểu mẫu cuộn được và phần nội dung không bị che khi bàn phím mở trên điện thoại nhỏ.
7. Đưa ghi Room và lên lịch WorkManager về đúng tầng nghiệp vụ; form chỉ phát sự kiện Lưu.

### Gợi ý đối chiếu

Đối chiếu **NoteEditorForm** ở mục 7 và **NoteEditorDemo** ở mục 8 để kiểm tra các yêu cầu focus, điều hướng IME, nhập nhiều dòng và validation.

Kết quả mong đợi:

| Thao tác | Hành vi |
|---|---|
| Nhập **"Kotlin"** ở tiêu đề và bấm Next | Focus chuyển sang trường Nội dung |
| Nhập **"Dòng 1\nDòng 2"** vào nội dung | Body giữ ký tự newline và hiển thị hai dòng |
| Để trống cả hai trường, nhấn Lưu | Lỗi được hiển thị, focus quay về Tiêu đề |
| Tiêu đề có nội dung, body chỉ toàn khoảng trắng | Body báo lỗi, không ghi Room |
| Hai trường hợp lệ và tác vụ ghi Room thành công | Cho phép chuyển sang trạng thái đã lưu, đồng bộ theo chính sách |
| Bàn phím mở trên màn hình nhỏ | Có thể cuộn đến ô đang nhập và nút Lưu |

Mỗi tình huống là một lần thử với dữ liệu cụ thể; không cộng dồn trạng thái giữa các ca kiểm tra độc lập.

### Câu hỏi tự kiểm tra

1. Vì sao việc **requestFocus()** trong thân Composable có thể nguy hiểm dù đôi khi chạy được trên một thiết bị?
2. **KeyboardOptions(imeAction=Next)** có tự lưu nội dung vào ViewModel không?
3. **maxLines=8** giới hạn chiều cao hiển thị hay giới hạn dữ liệu được nhập?
4. Khi nhấn Lưu mà body sai, nên ẩn bàn phím ngay hay giúp người dùng sửa lỗi?
5. **imePadding** giúp giải quyết vấn đề gì, và tại sao vẫn cần kiểm tra trên Emulator/máy thật?
6. Sự khác nhau giữa **TextFieldValue.selection** và **FocusRequester** là gì?

**Đáp án ngắn:**

1. Vì composable có thể recomposition và requester có thể chưa gắn node focus; nên dùng callback/side effect phù hợp.
2. Không. Nó chỉ gợi ý hành động IME; **KeyboardActions** và state owner quyết định hành vi, dữ liệu thay đổi qua **onValueChange**.
3. Giới hạn vùng hiển thị trước khi cuộn; không phải validation số dòng dữ liệu.
4. Nên hiển thị lỗi, focus Body, giữ văn bản và để người dùng sửa.
5. Nó thêm phần đệm theo IME insets để tránh vùng bàn phím; kết quả còn phụ thuộc bố cục, insets, thiết bị và cấu hình window.
6. Selection xác định vị trí hoặc vùng văn bản đang chọn trong một trường; FocusRequester xác định trường cần nhận focus.

## 17. Checklist áp dụng trước khi phát hành

- [ ] Title và các trường một dòng có **ImeAction** phù hợp; xử lý hành động ở **KeyboardActions**.
- [ ] Trường nội dung nhiều dòng có **singleLine = false**, minLines/maxLines hợp lý và hỗ trợ Enter xuống dòng.
- [ ] Không dùng **maxLines** thay cho quy tắc giới hạn nội dung.
- [ ] FocusRequester được **remember** và gắn đúng Modifier; không gọi requestFocus trong thân Composable.
- [ ] Người dùng có thể chuyển trường qua IME hoặc bàn phím vật lý theo thứ tự dễ hiểu.
- [ ] Nút xác nhận tồn tại độc lập với phím IME khi nghiệp vụ cần thao tác Lưu rõ ràng.
- [ ] Validation có văn bản lỗi và chọn focus trường sai một cách có chủ đích.
- [ ] Form cuộn được; sử dụng **imePadding** hoặc chiến lược insets tương thích với cấu hình Activity.
- [ ] Ẩn IME và bỏ focus được xử lý riêng, không được xem là đồng nghĩa với lưu dữ liệu.
- [ ] State văn bản nằm ở chủ sở hữu phù hợp; form có API **value + callback** để tái sử dụng.
- [ ] Ký tự xuống dòng, bộ gõ tiếng Việt, clipboard, con trỏ và selection hoạt động đúng.
- [ ] Kiểm tra trên thiết bị/Emulator với màn hình nhỏ, font scale lớn, landscape, TalkBack và bàn phím vật lý.
- [ ] Ghi Room và xử lý WorkManager nằm ngoài composable nhập liệu; có thông báo kết quả lưu và xử lý lỗi.
- [ ] Các chuỗi label, lỗi và nút bấm được đưa vào resources nếu ứng dụng hỗ trợ đa ngôn ngữ.

## 18. Tổng kết

Điều khiển **focus**, **bàn phím ảo** và **nhập nhiều dòng** là ba trách nhiệm liên quan nhưng khác nhau trong Compose. **FocusRequester/LocalFocusManager** quyết định trường đang nhập; **KeyboardOptions/KeyboardActions** phối hợp với IME; **TextField** cùng state và selection quyết định nội dung; **imePadding** và layout cuộn giữ form hữu dụng khi bàn phím xuất hiện.

Với biểu mẫu ghi chú, mô hình dễ hiểu là **Tiêu đề một dòng + Next → Nội dung nhiều dòng với Enter xuống dòng → nút Lưu riêng → validation → ViewModel/repository → Room**, còn WorkManager xử lý đồng bộ theo chính sách. Việc tách UI focus khỏi dữ liệu nghiệp vụ giúp biểu mẫu **dùng lại được, dễ kiểm thử và không mất nội dung khi người dùng tương tác trên nhiều thiết bị Android**.

### Tài liệu chính thức

- [Android Developers — Manage focus behavior in Compose](https://developer.android.com/develop/ui/compose/touch-input/focus/change-focus-behavior)
- [Android Developers — Focus behavior overview](https://developer.android.com/develop/ui/compose/touch-input/focus)
- [Android Developers — User input in Compose](https://developer.android.com/develop/ui/compose/text/user-input)
- [Android Developers — Configure text fields in Compose](https://developer.android.com/develop/ui/compose/text/user-input)
- [Android Developers — Window insets in Compose](https://developer.android.com/develop/ui/compose/system/insets)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)

