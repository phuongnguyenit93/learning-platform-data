# Nhập văn bản với beforeinput, input và composition events

> **Trọng tâm bài học:** Phân biệt thời điểm quan sát ý định chỉnh sửa, đọc giá trị sau sửa và theo dõi một phiên composition trong ô văn bản native. **Nguyên tắc cốt lõi:** Lấy toàn bộ bản nháp từ control, không dựng lại bằng phím hay metadata; đọc lại hoặc kết thúc ghép chữ không tự trở thành xác nhận nghiệp vụ.

## Mục tiêu học tập

- Phân biệt vai trò của beforeinput, input và ba composition event bằng trạng thái trước/sau phép sửa.
- Chọn value làm nguồn bản nháp khi gõ, dán, thay vùng chọn hoặc hoàn tác.
- Thiết kế cờ phiên để trì hoãn xác nhận mà không ghi đè nội dung đang ghép.
- Kiểm chứng giới hạn code point và phân biệt nó với UTF-16 code unit, grapheme và số sự kiện.
- Tách cập nhật bằng mã, ảnh chụp đã xác nhận và công việc trễ theo đúng chủ sở hữu.
- Xây dựng ca thử độc lập, ghi rõ giới hạn của harness so với bộ gõ và editor native thật.

## 1. Văn bản được chỉnh sửa không phải chuỗi phím được bấm

Một ô ghi chú có thể nhận cùng dòng “Tiếng Việt” theo nhiều đường: gõ qua bộ gõ tiếng Việt, dán, kéo thả văn bản, chọn gợi ý của bàn phím trên điện thoại hoặc sửa một vùng đang được chọn. Một phím cũng có thể chỉ di chuyển con trỏ, chọn ứng viên của bộ gõ hoặc không thay đổi nội dung nào. Vì vậy, đếm `keydown` hay nối `event.key` không tạo được mô hình giá trị đúng của ô nhập.

Bài này xây dựng một trình thử nhỏ cho nội dung văn bản thuần trong `textarea`. Trình duyệt vẫn sở hữu việc chỉnh sửa, lựa chọn văn bản và bộ gõ. JavaScript chỉ quan sát đúng tầng, trình bày bản nháp và xác nhận một ảnh chụp khi người dùng bấm nút. Đây là nền tảng để làm biểu mẫu, tìm kiếm hoặc trình soạn ghi chú trước khi tích hợp API, lưu trữ hay các tác vụ nền.

Cần tách ba câu hỏi:

| Câu hỏi | Dữ kiện ưu tiên | Không nên thay bằng |
| --- | --- | --- |
| Nội dung ô hiện tại là gì? | `textarea.value` khi xử lý `input` hoặc khi đọc chủ động | Ghép `InputEvent.data` vào chuỗi cũ |
| Có một phiên ghép chữ đang diễn ra không? | Các composition event và thông tin `isComposing` của lượt phù hợp | Suy từ việc vừa nhận Enter, Space hay một ký tự có dấu |
| Người dùng đã chấp nhận bản nào cho ứng dụng? | Hợp đồng rõ, chẳng hạn nút Xác nhận của bản mẫu | Mỗi lần `input` hoặc `compositionend` tự động được coi là lưu thành công |

“Hiện tại” cũng chưa chắc là “đã hoàn tất ghép chữ”. Trong một phiên composition, DOM có thể chứa văn bản đang được thử. Ứng dụng được phép hiển thị bản nháp đó, nhưng không nên tự ý thay nó bằng bản viết hoa, bản cắt dấu hay chuỗi lấy từ một phản hồi cũ.

Với text control, `input` báo thay đổi trong lúc người dùng chỉnh sửa. Gán `.value` bằng mã không tự tạo một `input` như thao tác của người dùng. Bản mẫu sẽ có một đường cập nhật riêng cho lệnh “Nạp mẫu bằng mã”, thay vì phát một sự kiện giả rồi nhầm rằng trình duyệt vừa sửa văn bản. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

## 2. Đặt từng loại sự kiện vào đúng thời điểm

### beforeinput: cơ hội quan sát trước một phép sửa

`beforeinput` mô tả ý định chỉnh sửa trước khi trình duyệt thực hiện phép sửa tương ứng. Nó hữu ích khi một editor thật sự cần thay thế thao tác mặc định hoặc khi muốn hiểu người dùng đang yêu cầu chèn, xóa hay hoàn tác.

Không nên xem nó là một cửa duy nhất mà mọi thay đổi đều phải đi qua. Có môi trường không phát `beforeinput` cho một số nguồn sửa; có lượt phát nhưng không thể hủy. IME, tự điền, sửa chính tả hoặc cơ chế nhập của hệ điều hành là những ca cần kiểm tra trên nền tảng đích. Vì thế, theo dõi trước thao tác không thay thế việc đọc kết quả sau thao tác. [MDN: beforeinput event](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event)

Nếu thực sự phải yêu cầu hủy một phép sửa, thao tác nhỏ nhất có thể viết như sau. Hàm này độc lập, chưa gắn vào editor:

```js
function requestCancellation(event) {
  if (!event.cancelable) return false;
  event.preventDefault();
  return event.defaultPrevented;
}
```

Giá trị trả về chỉ nói yêu cầu hủy đã đặt được cờ trong lượt đó hay chưa. Nó không kiểm tra nội dung, không phục hồi lựa chọn và không chứng minh các nguồn sửa khác đã bị chặn. Gọi hàm sau `await` cũng không quay về quá khứ để chặn phép sửa đã xảy ra.

Trong bài này, `beforeinput` chỉ phục vụ nhật ký metadata. Không chặn dán, không chặn ký tự có dấu, không chặn sửa khi đang composition. Chính sách đơn giản đó giữ thử nghiệm tập trung vào quan sát thay vì biến một ô native thành editor tự quản lý nửa vời.

### input: đọc kết quả hiện có, không tự dựng lại phép sửa

Khi nhận `input` của text control, hãy đọc `event.currentTarget.value` ngay trong callback. Đây là chuỗi đầy đủ tại thời điểm quan sát. `input` không phải nơi hủy một phép sửa bằng `preventDefault()`; phép sửa đã được áp dụng. Nếu yêu cầu sản phẩm cần phục hồi nội dung, phải thiết kế riêng cách giữ trạng thái, lựa chọn và lịch sử hoàn tác, không chỉ thêm một lệnh hủy.

Ví dụ nhỏ sau không biết phím nào được dùng. Nó vẫn phản ánh đúng chuỗi sau khi gõ, dán hoặc xóa bằng giao diện native:

```js
function attachPreview(textarea, preview) {
  function render() {
    preview.textContent = textarea.value;
  }

  textarea.addEventListener("input", render);
  render();

  return function dispose() {
    textarea.removeEventListener("input", render);
  };
}
```

Hàm chỉ đồng bộ bản nháp trực quan, chưa phân biệt phiên composition và chưa áp dụng quy tắc xác nhận. Không dùng kết quả của ví dụ tối thiểu này làm bằng chứng rằng một hệ thống đã lưu dữ liệu.

### compositionstart, compositionupdate, compositionend: biên của một phiên

Ba sự kiện mô tả quá trình ghép văn bản:

- `compositionstart`: phiên bắt đầu; ứng dụng nên ngừng các phép ghi lại ô có thể làm gián đoạn bộ gõ.
- `compositionupdate`: dữ liệu của phiên được cập nhật. Nó không phải phần đuôi để nối vào toàn bộ ghi chú.
- `compositionend`: phiên đã kết thúc hoặc bị hủy. Chuỗi kết quả của phiên có thể rỗng; điều đó không có nghĩa toàn bộ `textarea.value` rỗng.

Theo mô hình UI Events, `compositionend` được phát sau khi control đã được cập nhật. Ứng dụng có thể đọc lại giá trị tại biên này, đặc biệt khi những `input` gần nhất bị bỏ qua cho công việc phụ vì đang ghép chữ. Không chép `CompositionEvent.data` đè lên toàn bộ nội dung ô. [W3C UI Events: Composition Events](https://www.w3.org/TR/uievents/#events-compositionevents), [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event)

Có thể hình dung một phiên gồm bắt đầu, một hoặc nhiều cập nhật và kết thúc. Nhưng **không lấy một dãy sự kiện ghi trên một máy làm hợp đồng cho mọi bộ gõ**. Số lượt, metadata và tương quan chi tiết với các sự kiện chỉnh sửa cần được ghi nhận thực tế. Mẫu bên dưới không đếm “một chữ bằng ba input”; nó đọc giá trị, dùng cờ phiên và xử lý lặp không tạo thêm lần xác nhận.

## 3. Đọc InputEvent mà không nhầm metadata với dữ liệu ứng dụng

### inputType mô tả loại ý định, không định danh người dùng

Các giá trị thường gặp gồm `insertText`, `insertCompositionText`, `insertFromPaste`, `deleteContentBackward`, `historyUndo` và `historyRedo`. Chúng giúp phân loại phép sửa khi gỡ lỗi. Không suy ra mỗi `insertText` đều dài một ký tự, hoặc mọi lần dán đều có cùng chuỗi sự kiện trên mọi thiết bị. [MDN: InputEvent.inputType](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/inputType)

Input Events Level 2 mô tả các nhóm ý định và khác biệt giữa editing host. Tài liệu này là bản dự thảo đang phát triển; đọc nó để hiểu hợp đồng mong muốn, rồi kiểm tra hỗ trợ thực tế trước khi phụ thuộc vào một loại thao tác đặc biệt. [W3C: Input Events Level 2](https://www.w3.org/TR/input-events-2/)

Ở một trình soạn văn bản thuần, nếu chỉ cần cập nhật preview, không nhất thiết phải liệt kê toàn bộ `inputType`. Đọc `.value` cho kết quả, còn type được dùng để giải thích lịch sử. Một type chưa biết không phải lý do bỏ mất bản nháp.

### data không phải toàn bộ value

`InputEvent.data` có thể là chuỗi được chèn, chuỗi rỗng hoặc `null` tùy loại sửa. Khi xóa vùng chọn, thay văn bản giữa câu hoặc hoàn tác, phép cộng `oldValue + event.data` không thể mô tả đúng trạng thái. [MDN: InputEvent.data](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/data)

Xét dữ kiện ban đầu:

- Giá trị là `"Học DOM"`.
- Người dùng chọn phần `"DOM"`.
- Dán `"JavaScript"` vào vùng chọn.

Kết quả là `"Học JavaScript"`, không phải `"Học DOMJavaScript"`. Metadata có thể giúp hiểu ý định, nhưng giá trị cuối phải được lấy từ control. Không lấy chuỗi paste, chuỗi composition hay một ký tự bàn phím làm toàn bộ bản ghi chú.

Bản mẫu không ghi nội dung `data` vào nhật ký. Văn bản chỉ xuất hiện ở chính ô và preview của phòng thử. Nhật ký chỉ giữ tên loại sự kiện đã cho phép, nhãn loại thao tác, cờ và độ dài UTF-16 hiện tại; nó có giới hạn và không được gửi hay lưu ở đâu.

### isComposing là thông tin của lượt, không phải quyền sửa giá trị

`InputEvent.isComposing` cho biết lượt sự kiện có nằm trong phiên composition theo mô hình của giao diện này hay không. Mã nên kiểm tra giá trị boolean cụ thể và giữ thêm cờ của phiên mà chính view quan sát; không buộc mọi đối tượng `Event` đều có thuộc tính đó. [MDN: InputEvent.isComposing](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/isComposing)

Trong bản mẫu:

```js
const busyForThisInput =
  sessionComposing || event.isComposing === true;
```

`sessionComposing` được đặt ở start và xóa ở end. Đây là biến của một lần gắn view, không phải biến dùng chung giữa nhiều editor. Nếu một `input` báo đang ghép dù cờ phiên chưa được đặt, view vẫn trì hoãn việc xác nhận cho lượt đó. Ngược lại, một cờ `false` đơn lẻ không được dùng để bỏ qua phiên đang hoạt động.

Cơ chế này không thể sửa mọi lỗi của một tổ hợp trình duyệt–bộ gõ. Nó làm rõ chính sách ứng dụng để có thể kiểm thử. Nếu nền tảng đích không báo đủ tín hiệu mà sản phẩm cần, phải xem lại trải nghiệm xác nhận và kiểm thử trực tiếp, không đoán trạng thái bộ gõ từ một lần Enter.

### Ranh giới textarea và contenteditable

Với `textarea`, nguồn văn bản là `.value` và lựa chọn dùng các offset của text control. Với `contenteditable`, phép sửa tác động cây DOM; cần quyết định cấu trúc tài liệu, selection, định dạng, lịch sử và cách chuyển DOM thành model.

`getTargetRanges()` liên quan vùng mục tiêu của phép sửa, nhưng với `textarea` và text input, nó trả mảng rỗng theo hợp đồng được mô tả, không phải một bộ `Range` để sửa DOM như contenteditable. Không chuyển nguyên thuật toán rich-text editor sang textarea chỉ vì cùng nhận `beforeinput`. [MDN: getTargetRanges()](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/getTargetRanges)

## 4. Chính sách của phòng thử: quan sát sớm, xác nhận rõ ràng

Bản mẫu giữ ba thứ khác nhau:

1. **Draft** là ảnh chụp giá trị hiện tại của ô. Nó có thể chứa chữ đang ghép.
2. **Tính đủ điều kiện** là kết quả kiểm tra bản nháp khi view không đang xử lý composition: có nội dung không chỉ khoảng trắng và không quá 40 Unicode code point.
3. **Confirmed** là chuỗi đã được người dùng bấm Xác nhận. Nó chỉ nằm trong bộ nhớ trang, không tự đổi theo mỗi lượt gõ.

Giới hạn 40 code point là dữ kiện học tập của ví dụ. Nó không phải quy tắc tiếng Việt hay giới hạn của HTML. Bản mẫu cho người dùng tiếp tục sửa khi vượt giới hạn và hiển thị lý do chưa xác nhận được; không cắt chuỗi giữa lúc đang ghép.

Cũng cần nói chính xác đơn vị: `String.length` đếm UTF-16 code unit. `Array.from(text).length` trong ví dụ đếm code point, không phải số ký tự người đọc cảm nhận. Một ký tự hiển thị có thể gồm nhiều code point, chẳng hạn một chữ cùng dấu kết hợp hoặc một chuỗi emoji. Không dùng số hiển thị này như bộ đếm grapheme mà không đổi thuật toán và tên đơn vị. [MDN: String.length](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/length)

Khi composition đang hoạt động, ta vẫn được đọc và hiển thị draft, nhưng:

- Không gán lại `editor.value` theo draft hay theo preview.
- Không làm mất lựa chọn bằng việc thay node editor.
- Không coi draft là một lần người dùng đã xác nhận.
- Không hiển thị lỗi nội dung như thể người dùng đã chốt một ký tự trung gian.
- Không lấy dữ liệu của phiên này đè lên văn bản trước hoặc sau vùng đang sửa.

Việc kết thúc composition chỉ mở lại đường kiểm tra. Nó không bấm nút hộ người dùng. Nếu có `input` kế tiếp cùng giá trị, cùng chuỗi vẫn được đọc và kết quả kiểm tra được tính lại an toàn. Số lần xác nhận chỉ tăng trong handler của nút.

### Luồng dữ liệu và quyền xác nhận của phòng thử

Sơ đồ mô tả các đường xử lý của ứng dụng, không ấn định một thứ tự sự kiện chung cho mọi bộ gõ. Nhánh quan sát trước sửa không tự tạo bản nháp; nhánh xác nhận là một ý định riêng.

```mermaid
flowchart TD
    A["beforeinput tại editor"] --> B["Chỉ chụp metadata; không sửa hoặc hủy"]
    C["input hoặc lệnh thay bằng mã hợp lệ"] --> D["Đọc toàn bộ editor.value"]
    E["compositionstart: đặt cờ phiên"] --> D
    F["compositionend: xóa cờ phiên"] --> D
    D --> G{"Chuỗi khác draft trước?"}
    G -->|Có| H["Thay draft và tăng revision"]
    G -->|Không| I["Giữ revision hiện tại"]
    H --> J{"Đang ghép theo lần đọc?"}
    I --> J
    J -->|Có| K["Hiện bản nháp; khóa xác nhận và lệnh ghi"]
    J -->|Không| L["Đánh giá nội dung và giới hạn code point"]
    M["Người dùng bấm Xác nhận"] --> N{"View còn sống và không bận?"}
    N -->|Có| O["Đọc lại value và kiểm tra quy tắc"]
    O --> P{"Bản hiện tại hợp lệ?"}
    P -->|Có| Q["Chép string sang confirmed; tăng số xác nhận"]
    P -->|Không| R["Báo lý do; giữ confirmed cũ"]
    N -->|Không| S["Không nhận lệnh"]
    T["Chủ sở hữu dispose"] --> U["Gỡ listener; xóa trace; chặn việc của view"]
    U --> S
```

## 5. Ví dụ hoàn chỉnh: bản nháp có preview và nút xác nhận

Tạo một file `text-input-lab.html`, chép toàn bộ mã sau và mở trong trình duyệt hiện đại. Trang không tải thư viện, không gọi mạng, không lưu trữ và không có handler bàn phím ở document. Chỉ nhập **văn bản mẫu**, không dùng mật khẩu hay thông tin riêng tư trong phòng thử.

Đầu vào ban đầu là `"Tiếng Việt"`. Đầu ra ban đầu phải có 10 code point, 10 UTF-16 code unit, revision 0 và chưa có bản xác nhận. Sau khi người dùng sửa, revision chỉ tăng khi chuỗi mà ứng dụng đọc khác chuỗi draft trước đó; nó không đếm số chữ hay số thao tác hoàn tác.

### Hợp đồng đầu vào và đầu ra để nghiệm thu

Các ca trong bảng dùng bản HTML mới, trừ chuỗi thao tác được ghi rõ trong cùng một hàng. Văn bản ở đây là dữ kiện mẫu; không gửi hay lưu ngoài trang.

| Đầu vào / điều kiện | Hành động | Đầu ra quan sát được |
| --- | --- | --- |
| Giá trị mẫu tiền hợp thành “Tiếng Việt” | Khởi tạo | Draft đúng chuỗi, 10 code point, 10 UTF-16 code unit, revision 0; confirmed chưa có |
| Control có “Học DOM”, chọn đúng “DOM” | Dán “JavaScript” bằng giao diện native | Control và preview thành “Học JavaScript”; chưa xác nhận tự động |
| Fixture có phiên composition đang hoạt động | Giá trị trung gian đổi | Preview có thể đổi; nút xác nhận, nạp mẫu và xóa bị khóa; JavaScript không ghi lại editor |
| Đã xác nhận “DOM”, sau đó sửa draft thành “Fetch” | Chỉ nhập, không bấm xác nhận | Preview là “Fetch”; confirmed vẫn “DOM”; số xác nhận không tăng |
| Một lượt input không có beforeinput tương ứng trong fixture | Đọc kết quả đã có trong control | Draft vẫn nhận giá trị mới, không bỏ phép sửa vì thiếu log trước-sửa |
| View đã gỡ | Tiếp tục sửa control bằng hành vi native | Control còn sửa được; preview cũ không được view cập nhật, trace rỗng |

Hai biên cần thử riêng: chuỗi 41 chữ a phải được giữ nguyên trong control nhưng không xác nhận được; kết thúc hoặc hủy composition với data rỗng phải đọc lại toàn control, không tự xóa phần văn bản ngoài vùng ghép. Đường dữ liệu chính vẫn là value, không phải tên inputType hay số callback.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử nhập văn bản</title>
  <style>
    body {
      max-width: 56rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172136;
      background: #f7f9fc;
    }
    section {
      padding: 1.2rem;
      border: 1px solid #9babc4;
      border-radius: .6rem;
      background: white;
    }
    label, textarea {
      display: block;
    }
    textarea {
      box-sizing: border-box;
      width: 100%;
      min-height: 8rem;
      margin: .5rem 0;
      padding: .6rem;
      font: inherit;
      resize: vertical;
    }
    button {
      padding: .45rem .7rem;
      margin: .2rem .4rem .2rem 0;
      font: inherit;
    }
    :focus-visible {
      outline: 3px solid #1b57c5;
      outline-offset: 3px;
    }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: .7rem;
      border: 1px solid #bcc8db;
      min-height: 2rem;
      background: #f4f7fb;
    }
    #trace {
      max-height: 17rem;
      overflow: auto;
      font-size: .9rem;
    }
    .help {
      color: #38445a;
    }
  </style>
</head>
<body>
  <h1>Nhập văn bản, không dựng lại từ bàn phím</h1>
  <p>
    Dùng văn bản mẫu. Nhật ký chỉ ghi metadata của ô trong phòng thử;
    không lưu hoặc gửi dữ liệu ra ngoài.
  </p>

  <section id="lab" aria-labelledby="lab-title">
    <h2 id="lab-title">Một bản nháp độc lập</h2>
    <label for="editor">Văn bản mẫu</label>
    <p id="editor-help" class="help">
      Có thể gõ, dán, chọn rồi thay hoặc dùng bộ gõ.
      Điều kiện xác nhận của mẫu: có nội dung và tối đa 40 code point.
      Không giới hạn số lần sửa, không tự cắt chữ.
    </p>
    <textarea id="editor" aria-describedby="editor-help eligibility"
      spellcheck="false">Tiếng Việt</textarea>

    <p id="phase"></p>
    <p id="measure"></p>
    <p id="eligibility"></p>

    <div>
      <button id="confirm" type="button">Xác nhận bản hiện tại</button>
      <button id="sample" type="button">Nạp mẫu bằng mã</button>
      <button id="clear" type="button">Xóa bằng mã</button>
      <button id="dispose" type="button">Gỡ trợ giúp</button>
    </div>

    <p id="action-status" role="status">Chưa xác nhận bản nào.</p>

    <h3>Ảnh chụp bản nháp ở lần đối chiếu gần nhất</h3>
    <pre id="draft-preview"></pre>

    <h3>Bản đã bấm xác nhận, chỉ trong bộ nhớ trang</h3>
    <pre id="confirmed-preview">Chưa có bản xác nhận.</pre>

    <details>
      <summary>Metadata của tối đa 12 sự kiện gần nhất</summary>
      <p class="help">
        Không ghi data hay value vào nhật ký.
        length bên dưới có đơn vị UTF-16 code unit.
      </p>
      <pre id="trace"></pre>
    </details>
  </section>

  <script>
    function analyseText(text) {
      const points = Array.from(text).length;
      if (text.trim().length === 0) {
        return {
          points,
          valid: false,
          message: "Chưa có nội dung ngoài khoảng trắng."
        };
      }
      if (points > 40) {
        return {
          points,
          valid: false,
          message: "Bản nháp quá 40 code point; hãy sửa rồi xác nhận."
        };
      }
      return {
        points,
        valid: true,
        message: "Đủ điều kiện của mẫu; chưa đồng nghĩa đã xác nhận."
      };
    }

    function mountTextLab(root) {
      function need(selector) {
        const element = root.querySelector(selector);
        if (!element) throw new Error("Thiếu phần tử: " + selector);
        return element;
      }

      const editor = need("#editor");
      const phase = need("#phase");
      const measure = need("#measure");
      const eligibility = need("#eligibility");
      const draftPreview = need("#draft-preview");
      const confirmedPreview = need("#confirmed-preview");
      const trace = need("#trace");
      const actionStatus = need("#action-status");
      const confirmButton = need("#confirm");
      const sampleButton = need("#sample");
      const clearButton = need("#clear");
      const disposeButton = need("#dispose");

      const removers = [];
      const lines = [];
      const knownInputTypes = new Set([
        "insertText",
        "insertCompositionText",
        "insertFromPaste",
        "insertFromDrop",
        "insertReplacementText",
        "insertLineBreak",
        "deleteContentBackward",
        "deleteContentForward",
        "historyUndo",
        "historyRedo"
      ]);

      let disposed = false;
      let sessionComposing = false;
      let busyAtLastRead = false;
      let draft = editor.value;
      let revision = 0;
      let confirmations = 0;
      let confirmed = null;

      function listen(target, type, handler) {
        target.addEventListener(type, handler);
        removers.push(function () {
          target.removeEventListener(type, handler);
        });
      }

      function record(type, event) {
        if (disposed) return;
        const inputType = event && knownInputTypes.has(event.inputType)
          ? event.inputType
          : "khác/không rõ";
        const composingFlag = event &&
          typeof event.isComposing === "boolean"
          ? String(event.isComposing)
          : "-";
        const cancelable = event
          ? String(event.cancelable === true)
          : "-";
        lines.push(
          type +
          " | inputType=" + inputType +
          " | isComposing=" + composingFlag +
          " | cancelable=" + cancelable +
          " | length=" + editor.value.length
        );
        if (lines.length > 12) lines.shift();
        trace.textContent = lines.join("\n");
      }

      function reconcile(reason, busy) {
        if (disposed) return null;

        const current = editor.value;
        if (current !== draft) {
          draft = current;
          revision += 1;
        }
        busyAtLastRead = busy;

        const result = analyseText(draft);
        draftPreview.textContent = draft;
        measure.textContent =
          result.points + " code point; " +
          draft.length + " UTF-16 code unit; revision " + revision + ".";
        phase.textContent = busy
          ? "Đang ghép chữ; bản nháp có thể còn thay đổi."
          : "Không ở trạng thái ghép đã quan sát; nguồn đọc: " + reason + ".";
        eligibility.textContent = busy
          ? "Chờ kết thúc composition; không xác nhận bản trung gian."
          : result.message;
        editor.setAttribute(
          "aria-invalid",
          String(!busy && !result.valid)
        );
        confirmButton.disabled = busy || !result.valid;
        sampleButton.disabled = busy;
        clearButton.disabled = busy;
        return result;
      }

      function onBeforeInput(event) {
        if (disposed) return;
        record("beforeinput", event);
        // Chỉ quan sát: không hủy, không dự đoán giá trị kế tiếp.
      }

      function onInput(event) {
        if (disposed) return;
        record("input", event);
        reconcile(
          "input",
          sessionComposing || event.isComposing === true
        );
      }

      function onCompositionStart(event) {
        if (disposed) return;
        sessionComposing = true;
        record("compositionstart", event);
        reconcile("compositionstart", true);
      }

      function onCompositionUpdate(event) {
        if (disposed) return;
        record("compositionupdate", event);
        // Không nối event.data, không ghi vào editor.value.
      }

      function onCompositionEnd(event) {
        if (disposed) return;
        sessionComposing = false;
        record("compositionend", event);
        reconcile("compositionend", false);
      }

      function onChange(event) {
        if (disposed) return;
        record("change", event);
        reconcile("change", sessionComposing);
      }

      function replaceByCode(text, reason) {
        if (disposed || sessionComposing || busyAtLastRead) return;
        editor.value = text;
        record(reason);
        reconcile(reason, false);
        actionStatus.textContent =
          "Đã đổi bản nháp bằng mã; bản xác nhận trước vẫn giữ nguyên.";
      }

      function onConfirm() {
        if (disposed || sessionComposing || busyAtLastRead) return;

        // Đọc lại ở biên nghiệp vụ, không tin một preview có thể đã cũ.
        const result = reconcile("nút Xác nhận", false);
        if (!result || !result.valid) {
          actionStatus.textContent = "Chưa xác nhận: bản hiện tại chưa hợp lệ.";
          return;
        }

        confirmed = draft;
        confirmations += 1;
        confirmedPreview.textContent = confirmed;
        actionStatus.textContent =
          "Đã xác nhận bản trong bộ nhớ trang. Số lần: " +
          confirmations + ". Không có thao tác lưu ra ngoài.";
      }

      function onSample() {
        replaceByCode("Tiếng Việt", "mã nạp mẫu");
      }

      function onClear() {
        replaceByCode("", "mã xóa");
      }

      function dispose() {
        if (disposed) return;
        disposed = true;
        for (const remove of removers.splice(0)) remove();
        lines.length = 0;
        trace.textContent = "";
        confirmButton.disabled = true;
        sampleButton.disabled = true;
        clearButton.disabled = true;
        disposeButton.disabled = true;
        editor.removeAttribute("aria-invalid");
        eligibility.textContent =
          "Trợ giúp đã gỡ. Ô vẫn chỉnh sửa được bằng hành vi native.";
        phase.textContent =
          "Đã kết thúc view trợ giúp; các preview còn lại là ảnh chụp cũ.";
        actionStatus.textContent =
          "Đã gỡ listener; không tự lưu hay gửi bản xác nhận.";
      }

      listen(editor, "beforeinput", onBeforeInput);
      listen(editor, "input", onInput);
      listen(editor, "compositionstart", onCompositionStart);
      listen(editor, "compositionupdate", onCompositionUpdate);
      listen(editor, "compositionend", onCompositionEnd);
      listen(editor, "change", onChange);
      listen(confirmButton, "click", onConfirm);
      listen(sampleButton, "click", onSample);
      listen(clearButton, "click", onClear);
      listen(disposeButton, "click", dispose);
      reconcile("khởi tạo", false);
      return dispose;
    }

    const disposeTextLab =
      mountTextLab(document.querySelector("#lab"));
  </script>
</body>
</html>
```

### Đọc kết quả theo hợp đồng, không theo số dòng sự kiện

Sau mỗi ca, nhìn riêng ô nhập, preview hiện tại, bản đã xác nhận và metadata:

| Ca độc lập | Thao tác | Kết quả phải có |
| --- | --- | --- |
| Khởi tạo | Mở bản HTML mới | Draft là “Tiếng Việt”; revision 0; chưa có bản xác nhận |
| Sửa văn bản thuần | Thay toàn bộ nội dung bằng “DOM” qua giao diện ô | Preview là “DOM”; xác nhận được; chưa tự tạo bản confirmed |
| Dán | Chọn toàn bộ rồi dán “Tiếng Việt” | Preview lấy đúng giá trị trong ô, không ghép vào chuỗi cũ |
| Trong composition | Bắt đầu một phiên bằng bộ gõ có phát composition event | Nút xác nhận và hai nút thay bằng mã tạm khóa; ô không bị JavaScript ghi đè |
| Kết thúc hoặc hủy phiên | Hoàn tất hoặc hủy bằng cách của bộ gõ đang dùng | Đọc lại toàn ô; không dùng data rỗng để tự xóa nội dung trước phiên |
| Bản rỗng | Bấm Xóa bằng mã | Draft và preview rỗng; thông báo chưa đủ nội dung; confirmed cũ giữ nguyên |
| Quá giới hạn mẫu | Dán chuỗi “a” lặp 41 lần | Giữ đủ 41 code point trong ô; báo quá giới hạn; không cho xác nhận |
| Nạp bằng mã | Bấm Nạp mẫu bằng mã | Draft đổi về mẫu qua reconcile trực tiếp; nhật ký có nhãn của mã, không phải native input giả |
| Gỡ trợ giúp | Bấm Gỡ trợ giúp rồi sửa ô | Ô native vẫn sửa được; các preview cũ và số lần xác nhận không đổi; trace đã xóa |

Nếu bộ gõ của bạn không phát một phiên composition cho cách nhập đang dùng, đừng ghi “ca trong composition PASS” chỉ vì đã gõ một chữ có dấu. Ghi rõ hệ điều hành, trình duyệt, bộ gõ, cách bật chế độ và quan sát thực tế; kiểm thử lại bằng một đường có phiên composition nếu đó là yêu cầu hỗ trợ.

### Những quyết định làm cho mẫu nhỏ nhưng kiểm chứng được

**Giá trị có một nguồn đọc.** Mọi đường nhận bản nháp đều đi qua `reconcile()` và đọc `editor.value`. `beforeinput` không dự đoán chuỗi, composition update không chép data, nút nạp mẫu không tự phát giả sự kiện người dùng.

**Nhận sự kiện khác với xác nhận nghiệp vụ.** `confirmed` chỉ đổi trong `onConfirm()`. Phép đọc ở composition end hoặc change không tự làm tăng `confirmations`. Cùng một chuỗi được đọc nhiều lần có thể làm render lại, nhưng không phát sinh nhiều bản xác nhận.

**Không biến “chưa hợp lệ” thành mất dữ liệu.** Khi vượt 40 code point, bản nháp vẫn ở ô. Người dùng có thể xóa, chọn lại, hoàn tác hoặc tiếp tục sửa. Bài này không có nghiệp vụ nào cần cắt ngay ký tự và vì vậy không can thiệp lịch sử native.

**Snapshot riêng, nhãn riêng.** `confirmed` là string, không phải tham chiếu tới Event hay textarea. Gõ thêm sau khi xác nhận chỉ thay draft; bản cũ vẫn là bản người dùng đã chọn. Giao diện nói rõ nó chỉ ở bộ nhớ trang, không dùng nhãn “đã lưu” cho một việc chưa xảy ra.

**Quyền sở hữu khép kín trong root.** Mẫu không nghe document và không ghi ký tự bàn phím. Registry giữ chính các callback đã thêm; dispose gỡ đúng chúng. Việc ô còn trong DOM sau dispose không cho phép các callback của view tiếp tục cập nhật preview.

**Native vẫn làm editor.** Mẫu không đổi focus khi input, không tạo lại textarea, không đưa nội dung vào `innerHTML` và không thay selection sau từng chữ. JavaScript chỉ trang trí bên ngoài control bằng văn bản.

## 6. Dán, hoàn tác và sửa bằng mã phải cùng tôn trọng bản nháp

### Dán là một đường sửa bình thường của control

Trong bản mẫu, người học dán qua giao diện trình duyệt vào textarea. Không cần đọc clipboard bằng API riêng, không cần chặn phím Ctrl+V hoặc Command+V. Sau khi trình duyệt áp dụng thay đổi, `input` đưa view tới lần đọc giá trị mới.

Một trình soạn rich text có thể có yêu cầu xử lý nội dung dán khác; khi đó phải thiết kế theo model tài liệu của nó. Với phòng thử plain text này, thêm handler clipboard chỉ để lấy được cùng một chuỗi là mở rộng trách nhiệm không cần thiết.

Nếu nhật ký có `insertFromPaste`, đó là dữ kiện giải thích ca đó. Nếu một môi trường cho metadata khác, tiêu chí nền tảng vẫn là: nội dung thực của ô và draft sau đối chiếu phải bằng nhau. Không làm mất văn bản vì tên thao tác không nằm trong danh sách logger.

### Hoàn tác không phải “trừ ký tự cuối”

Chọn vùng rồi thay, di chuyển con trỏ, dùng bộ gõ hoặc dán đều có thể làm lịch sử native chứa các phép sửa không tương ứng một ký tự. Đừng tự làm nút undo bằng cách cắt một ký tự từ chuỗi cũ mỗi khi thấy tên `historyUndo`. Với editor native, hãy để nó thực hiện hoàn tác rồi đọc trạng thái mới.

Đặc biệt, snapshot đã xác nhận của mẫu không nằm trong lịch sử chỉnh sửa textarea. Nếu người dùng xác nhận `"DOM"` rồi đổi draft thành `"Fetch"` và hoàn tác lại `"DOM"`, bản confirmed vẫn là bản trước đó. Ứng dụng không suy “undo đồng nghĩa hủy lần xác nhận”. Muốn có nghĩa đó phải thiết kế một lịch sử nghiệp vụ riêng và đặt nhãn rõ.

### Sửa bằng mã cần đi qua hợp đồng của ứng dụng

`replaceByCode()` làm hai việc tách bạch: gán giá trị rồi gọi cùng đường đối chiếu. Tên nguồn “mã nạp mẫu” giúp không nhầm nó với một thao tác nhập thực. Nó cũng từ chối nếu view đang giữ trạng thái composition, thay vì giành quyền ghi với bộ gõ.

Sự kiện tổng hợp không tự thực hiện chỉnh sửa văn bản như một IME. Ví dụ tạo một `InputEvent` với `data: "A"` rồi dispatch lên textarea chỉ cho chạy listener theo hợp đồng sự kiện; nó không có nghĩa native editor đã chèn chữ A và không thay thế việc gán fixture cho bài kiểm thử.

Nếu một framework điều khiển giá trị, hãy bảo đảm state và DOM có cùng chủ sở hữu. Tránh render một giá trị cũ đè vào control ngay sau một `input` đang composition. “Mỗi render đều gán value” không phải yêu cầu bắt buộc của DOM; đó là lựa chọn của lớp ứng dụng và cần được kiểm tra với bộ gõ được hỗ trợ.

Đối với thay một vùng cụ thể bằng mã, text control có các API lựa chọn và `setRangeText()`. Tuy nhiên, phải hiểu offset, hướng lựa chọn và chính sách hoàn tác của môi trường trước khi thay editor native bằng một tập phép sửa tùy biến. Ví dụ này cố ý chỉ thay toàn bộ bằng lệnh rõ ràng; không mô phỏng một công cụ chỉnh sửa định dạng. [WHATWG HTML: Text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection), [MDN: setRangeText()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/setRangeText)

## 7. Khi bản nháp kéo theo công việc chậm

Preview trong HTML là đồng bộ và nhỏ. Trong ứng dụng thật, một bản nháp có thể dẫn đến gợi ý, phân tích nội dung hoặc tìm kiếm. Ba chính sách khác nhau cần được mô tả riêng:

- **Khi nào đọc?** `input` đọc sự thay đổi, composition end đọc biên kết thúc của phiên.
- **Khi nào bắt đầu công việc?** Chẳng hạn chỉ sau khi người dùng ngừng sửa một khoảng và không ở composition.
- **Ai được nhận kết quả?** Chỉ view/lượt còn sở hữu bản nháp phù hợp, chưa bị thay hay gỡ.

Debounce là chính sách giảm số lượt, không phải phép xác nhận người dùng đã gõ xong. Một khoảng im lặng 250 ms không chứng minh composition kết thúc, nội dung hợp lệ hay người dùng muốn gửi. Tương tự, hủy timer không hủy được Promise mà timer đã tạo ra.

Helper độc lập dưới đây chỉ lên lịch một phép đọc trễ cục bộ. Nó không được dùng trong HTML chính và không gọi mạng. Bên tích hợp cung cấp hàm đọc, hàm kiểm tra trạng thái và hàm nhận snapshot:

```js
function makeTextScheduler(options) {
  const readText = options.readText;
  const isBusy = options.isBusy;
  const onSnapshot = options.onSnapshot;
  const delay = options.delay === undefined ? 250 : options.delay;

  let timer = null;
  let generation = 0;
  let disposed = false;

  function cancel() {
    generation += 1;
    if (timer !== null) clearTimeout(timer);
    timer = null;
  }

  function schedule() {
    if (disposed) return;
    cancel();
    if (isBusy()) return;

    const owner = generation;
    const snapshot = readText();

    timer = setTimeout(function () {
      timer = null;
      if (disposed || owner !== generation || isBusy()) return;
      if (readText() !== snapshot) return;
      onSnapshot(snapshot);
    }, delay);
  }

  return {
    schedule,
    cancel,
    dispose() {
      if (disposed) return;
      disposed = true;
      cancel();
    }
  };
}
```

Khi dùng helper trong một view, đầu phiên composition phải hủy lịch cũ; `input` phù hợp hoặc composition end có thể lên lịch lại theo chính sách. Khi gỡ view, gọi dispose. Đừng chỉ gỡ `input` rồi để timer cũ tiếp tục render vào DOM không còn thuộc view.

Hai lớp kiểm tra trong timer có mục đích khác nhau. Generation xác định lượt lên lịch còn được sở hữu. So sánh chuỗi xác định dữ kiện đọc có còn khớp. Nếu người dùng đổi A thành B rồi quay lại A, generation vẫn có thể loại lượt A cũ đã bị hủy; chỉ so sánh chuỗi sẽ không thể hiện đầy đủ tuổi thọ của lượt.

Nếu `onSnapshot` bắt đầu một tác vụ bất đồng bộ, helper trên **chưa đủ** để quản lý kết quả của tác vụ đó. Cần giữ token/phiên cho cả đoạn sau `await`, và nếu nguồn hỗ trợ hủy thì phối hợp signal. Kết quả về muộn không được ghi đè bản mới, dù việc đọc đã được xếp lịch từ một input hợp lệ.

Không thêm tự gửi nội dung hay tự lưu vào phòng thử để “kiểm tra thực tế hơn”. Phép thử về nhập liệu có thể làm bằng dữ liệu mẫu và một hàm giả lập. Khi sản phẩm thực sự cần xử lý ngoài trang, quyền truy cập, dữ liệu gửi đi và thông báo cho người dùng là trách nhiệm riêng, không nằm trong hợp đồng của `input`.

## 8. Kiểm thử đúng điều đang muốn kết luận

### Ca chuẩn với tiếng Việt và dán

Dùng một bản HTML mới cho từng nhánh:

1. Bật bộ gõ và nhập `"Tiếng Việt"` bằng phương thức cần hỗ trợ.
2. Quan sát giá trị ô và preview sau khi hoàn thành phiên, không kết luận từ số dòng log.
3. Bấm Xác nhận; confirmed phải đúng chuỗi đang thấy.
4. Với bản thử mới, dán cùng chuỗi bằng giao diện bình thường.
5. So sánh kết quả cuối của hai nhánh. Cả hai phải giữ đúng văn bản, dù số và loại event có thể khác.

Với mẫu tiền hợp thành đúng như literal `"Tiếng Việt"` trong file, bộ đếm là 10 code point. Nếu bộ gõ trả một dạng Unicode tương đương gồm dấu kết hợp, hình dạng hiển thị giống nhau không buộc số code point giống nhau. Không vội gọi khác biệt số đếm là lỗi nhập liệu; trước hết xác định đơn vị và biểu diễn chuỗi.

Không sửa `.value` sau từng input chỉ để ép mọi cách nhập về cùng dạng. Nếu nghiệp vụ cần chuẩn hóa Unicode khi so sánh hoặc khi xác nhận, hãy thêm nó ở biên rõ ràng và kiểm tra cả dữ liệu trước/sau, không giành quyền sửa giữa phiên bộ gõ.

### Kiểm tra thay vùng chọn, không chỉ thêm cuối

Đặt `"Học DOM"` trong ô, chọn `"DOM"` và dán `"JavaScript"`. Preview sau đó phải là `"Học JavaScript"`. Tiếp tục chọn `"JavaScript"` và xóa; khoảng trắng trước vùng chọn vẫn là một phần của giá trị nếu trình duyệt không được yêu cầu xóa nó.

Ca này bắt được lỗi nối `data` mà nhiều ca “gõ thêm cuối chuỗi” không bắt được. Lặp lại bằng một đoạn có dấu giúp phát hiện cả việc ứng dụng đang viết lại toàn bộ ô hoặc làm lệch selection.

### Kiểm tra composition mà không giả làm đã chạy IME

Để kiểm tra handler trong một harness, có thể dựng chuỗi fixture và sự kiện tổng hợp với các cờ phù hợp. Điều đó kiểm tra chính sách ứng dụng: trong start khóa xác nhận, trong input đọc draft, trong end mở lại kiểm tra.

Nhưng gọi `dispatchEvent(new CompositionEvent(...))` không mở cửa sổ ứng viên của hệ điều hành, không làm bộ gõ ghép chữ thật và không chứng minh lựa chọn native hay phím chốt hoạt động đúng. Dùng hai loại bằng chứng riêng:

| Mức kiểm tra | Có thể chứng minh | Không chứng minh được |
| --- | --- | --- |
| Hàm thuần analyseText | Quy tắc rỗng, giới hạn, code point với string fixture | Thứ tự sự kiện của bộ gõ |
| Harness handler với DOM giả | Cờ phiên, snapshot, xác nhận không tự tăng, cleanup | IME thật, paste native, selection hay lịch sử undo |
| Trình duyệt thật với bộ gõ thật | Hành vi quan sát của tổ hợp đã thử | Mọi hệ điều hành, trình duyệt hay phiên bản khác |
| Kiểm tra sản phẩm có trợ năng | Khả năng thao tác và thông báo trong cấu hình đã thử | Một đảm bảo chung chỉ từ việc có aria-label |

Không cần đo thời gian từng phím. Cần ghi điều kiện và đầu ra có ý nghĩa: văn bản không bị mất, không bị nhân đôi, nút xác nhận không nhận bản trung gian, và bản confirmed không tự đổi khi người dùng chỉ tiếp tục chỉnh sửa.

### Trạng thái trước/sau một lượt cũng là dữ kiện thử

`beforeinput` của ca gõ thêm thường cho thấy độ dài trước thay đổi, còn `input` cho thấy độ dài sau thay đổi. Đó là lý do logger đọc giá trị trực tiếp trong từng callback. Không giữ object Event rồi vài giây sau mới hỏi `currentTarget` và coi nó như ảnh chụp lịch sử.

Các trường loại thao tác, cancelable và cờ composition là thông tin hỗ trợ. Không viết bộ kiểm thử “mọi trước-sửa đều cancelable true” rồi báo trình duyệt lỗi khi gặp đường không hủy được. Tiêu chí của ứng dụng phải bao gồm phương án đọc kết quả mà không phụ thuộc vào khả năng chặn trước.

## Lỗi thường gặp và cách sửa

Bảng giữ riêng lỗi quyền sở hữu dữ liệu, thời điểm và vòng đời. Trước khi thay một handler, chọn một ca nhỏ tương ứng rồi ghi đầu ra thực tế.

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Preview nhân đôi đoạn vừa ghép | Vừa lấy value vừa nối compositionend.data hoặc input.data; một phép sửa bị diễn giải hai lần | Dựng draft đầy đủ chỉ từ editor.value trong reconcile; metadata chỉ giải thích lượt sửa |
| Mất dấu, nhảy con trỏ hoặc đóng ứng viên | Handler gán lại value, tạo lại textarea hoặc đổi focus giữa phiên; ứng dụng giành quyền với bộ gõ | Không ghi editor trong các callback nhập; thử bỏ phép ghi và giữ nguyên node để tách lỗi ownership khỏi lỗi hiển thị |
| Gõ thêm cuối được nhưng dán/thay giữa câu sai | Model lấy dữ liệu từ key hoặc cộng data, không biết vùng nào đã bị thay | Đọc value sau input; kiểm tra ca “Học DOM” thành “Học JavaScript”, rồi xóa vùng giữa |
| Bấm nạp mẫu mà preview không đổi | Gán thuộc tính bằng mã không tự phát native input; state của ứng dụng bị bỏ lại | Trong chính lệnh hợp lệ, gán value rồi gọi reconcile; dùng nhãn nguồn của mã, không giả làm người dùng nhập |
| Input sau compositionend làm confirmed đổi hai lần | Xác nhận bị gắn vào nhiều tín hiệu; việc nhận kết quả bị nhầm với ý định chấp nhận | Start/input/end chỉ đồng bộ draft và cờ; nút xác nhận mới chép snapshot và tăng confirmations |
| Không báo lỗi trong lúc ghép rồi quên kiểm tra lại | Trì hoãn validation là hợp lý, nhưng không có đường đánh giá lại khi hết phiên | Trong compositionend xóa cờ rồi đọc lại value; lượt input kế tiếp cùng chuỗi phải an toàn và không xác nhận hộ |
| Bản xác nhận cũ bị gọi là “bản hiện tại” hoặc “đã lưu” | Confirmed là snapshot trong bộ nhớ, không bám theo draft và không có lưu trữ ngoài trang | Giữ nhãn riêng cho draft/confirmed; chỉ thay confirmed ở biên xác nhận, không sửa snapshot theo mỗi input |
| Đã gỡ trợ giúp nhưng callback cũ vẫn cập nhật | Xóa DOM, disabled hoặc cờ disposed có thể che việc quên gỡ đăng ký; timer/Promise có đời riêng | Đối chiếu đủ registry và remove; dispose lịch phụ, thu hồi token của kết quả sau await; thử callback cũ không đổi UI |

## Bài thực hành

Các bài độc lập. Mỗi bài dùng một lần tải trang hoặc một fixture mới, không cộng revision, số lần xác nhận hay chuỗi của bài trước.

### Bài 1. Chọn kết quả thay vì dựng chuỗi từ data

Dữ kiện ban đầu là `"Học DOM"`. Người dùng thay đúng vùng `"DOM"` bằng `"JavaScript"` rồi xóa toàn bộ giá trị. Viết bảng cho hai trạng thái sau phép sửa: value, draft, trạng thái đủ điều kiện xác nhận.

Đầu ra cần thể hiện chính xác khoảng trắng và bản rỗng, không chỉ ghi số ký tự. Giải thích vì sao thuật toán cộng data vào cuối không đủ, kể cả khi giả định đã biết data của lần dán.

### Bài 2. Kết thúc phiên nhưng chưa xác nhận

Trong fixture mới, draft ban đầu là `"ab"` và chưa có confirmed. Mô phỏng lần lượt:

1. `compositionstart`.
2. Control có value `"aêb"`, nhận input có `isComposing: true`.
3. `compositionend`, control vẫn có value `"aêb"`.
4. Nhận thêm một input không composition với cùng value.
5. Người dùng bấm Xác nhận.

Nêu trạng thái cho phép xác nhận ở từng bước và số lần confirmed thay đổi. Phân biệt đây là dữ kiện điều khiển của bài kiểm thử với lời khẳng định về chuỗi sự kiện của mọi IME.

### Bài 3. Gán bằng mã không giả làm thao tác native

Thêm một nút `"Nạp ghi chú mẫu"` đặt value thành `"Ôn Fetch"`. Nút phải từ chối khi view đang composition hoặc đã dispose, và phải gọi đúng đường đối chiếu sau phép gán hợp lệ.

Yêu cầu đầu ra: draft và preview bằng `"Ôn Fetch"`; confirmed trước đó không đổi; không dispatch một InputEvent chỉ để làm code còn lại tưởng người dùng vừa nhập. Mô tả vị trí thêm/gỡ listener của nút, không để lần mount mới tích lũy listener cũ.

### Bài 4. Hủy lịch phụ và gỡ view

Dùng một fixture riêng cho `makeTextScheduler`, không sửa HTML chính. Ban đầu text là `"A"`, busy false. Gọi schedule, sau đó gọi cancel vì bắt đầu composition, đổi text thành `"B"` rồi kết thúc phiên. Gọi schedule lần mới, sau đó dispose trước khi hết khoảng chờ.

Đầu ra mong muốn: `onSnapshot` không được gọi từ cả hai lượt. Giải thích vai trò của timer, generation, busy và so sánh chuỗi; chỉ ra vì sao helper chưa tự quản lý một Promise do onSnapshot tạo ra.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

| Sau phép sửa | value | draft | Đủ điều kiện xác nhận của mẫu? |
| --- | --- | --- | --- |
| Thay vùng DOM bằng JavaScript | `"Học JavaScript"` | `"Học JavaScript"` | Có, nếu không ở composition; chuỗi không rỗng và nằm trong giới hạn |
| Xóa toàn bộ | `""` | `""` | Không, vì không có nội dung ngoài khoảng trắng |

Khoảng trắng sau “Học” vẫn còn trong trạng thái thứ nhất. Thuật toán cộng data sẽ giữ nhầm “DOM” cũ; ở lần xóa, data còn có thể rỗng/null và không mô tả phần cần bỏ. Control đã áp dụng phép sửa mới là nơi đọc toàn bộ kết quả. Cả hai phép sửa không tự tạo confirmed.

### Đáp án bài 2

| Bước của fixture | Trạng thái xác nhận | confirmed / số lần |
| --- | --- | --- |
| Start | Khóa vì cờ phiên true, không phụ thuộc độ dài hiện tại | Chưa có / 0 |
| Input với value aêb và isComposing true | Preview là aêb nhưng vẫn khóa | Chưa có / 0 |
| End với value không đổi | Mở nếu aêb hợp lệ; cờ phiên false | Chưa có / 0 |
| Input ngoài composition, cùng value | Vẫn mở; không tăng revision vì draft không đổi | Chưa có / 0 |
| Bấm Xác nhận | Đọc lại value, kiểm tra rồi chép snapshot | aêb / 1 |

Ở dữ kiện đã cho, revision tăng một lần từ 0 lên 1 tại input đổi “ab” thành “aêb”; đọc lại ở end và input trùng không tăng thêm. Số lần bản confirmed được thay là một, do nút. Đây là phép thử logic theo một dãy đã định, không phải số event buộc mọi IME phải phát.

### Đáp án bài 3

Đặt nút mới có type button và một id riêng trong root. Bên trong mountTextLab, lấy tham chiếu bằng need trước khi khởi tạo listener; callback gọi `replaceByCode("Ôn Fetch", "mã nạp ghi chú mẫu")`. Không gán rải rác ở một handler ngoài view và không dispatch InputEvent. Helper đã chặn disposed, sessionComposing và busyAtLastRead trước khi ghi; sau phép gán hợp lệ, nó record nhãn mã và reconcile trực tiếp. Vì vậy draft/preview thành “Ôn Fetch”, còn confirmed giữ nguyên.

Đăng ký callback bằng listen của chính lần mount để removers thu hồi đúng tham chiếu. Thêm trạng thái disabled cho nút vào reconcile khi busy và vào dispose khi kết thúc, giống hai nút ghi đang có; guard trong helper vẫn bắt buộc vì disabled không thay cho hợp đồng. Chủ sở hữu gọi dispose cũ trước khi mount lại cùng vùng, tránh hai controller cùng quản lý một editor.

### Đáp án bài 4

Lượt A giữ snapshot “A” và owner của generation hiện hành. Cancel khi bắt đầu composition tăng generation, xóa timer đang chờ và đặt timer về null; vì vậy lượt A không được công bố snapshot. Sau khi đổi text thành “B” và busy false, schedule mới hủy lịch thừa, giữ generation mới và snapshot “B”. Dispose trước hạn đặt disposed rồi gọi cancel, nên lượt B cũng không được công bố. Kết quả chung: số lần onSnapshot bằng 0.

Timer giảm công việc còn chờ; generation loại quyền của lượt đã bị thay, kể cả text có quay về cùng chuỗi. Busy chặn đọc kết quả khi đang ghép, còn phép so sánh chuỗi chặn một snapshot không còn đúng. Nếu harness chủ động chạy callback cũ sau cancel, các guard vẫn phải làm nó không gọi onSnapshot; timer=null một mình không kiểm chứng điều đó. Nếu onSnapshot đã bắt đầu một Promise trước khi bị hủy, helper không tự quản lý continuation của Promise ấy: đoạn sau await phải có token/đời riêng, không được suy quyền chỉ từ việc schedule đã từng hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ theo dõi beforeinput không bảo đảm model nhận được mọi phép sửa, ngay cả khi tính năng đó tồn tại?
2. Khi input.data là null hoặc một chuỗi ngắn, ứng dụng nên đọc gì để lấy toàn bộ nội dung? Vì sao snapshot phải được lấy trong ngữ cảnh callback?
3. Một compositionend có data rỗng cho phép kết luận gì về toàn bộ ô và về xác nhận nghiệp vụ?
4. Code point, UTF-16 code unit và grapheme khác nhau thế nào trong chính sách giới hạn? Đếm event có thể thay một đơn vị nào trong đó không?
5. Vì sao change hoặc phép gán value bằng mã không thay thế cùng một hợp đồng với input của người dùng?
6. Tại sao kết quả mock PASS và việc nút bị disabled chưa đủ để xác nhận hỗ trợ IME native và cleanup đầy đủ?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Có đường sửa không phát beforeinput hoặc phát lượt không hủy được; sự tồn tại của API không bảo đảm mọi nguồn nhập đi qua một cửa. Cần đọc kết quả sau sửa qua input và có đường đối chiếu chủ động ở biên ứng dụng.
2. Đọc value của control để có chuỗi đầy đủ; data chỉ là metadata của phép sửa. Trong handler có thể dùng currentTarget để lấy đúng control rồi giữ string cần thiết; giữ Event và đọc currentTarget muộn không phải ảnh chụp lịch sử.
3. Phiên ghép đã kết thúc hoặc bị hủy, nhưng data rỗng không xác nhận toàn ô trống. Đọc lại value; mẫu chỉ mở lại validation và giữ nút là biên xác nhận, nên không tự tăng confirmations.
4. String.length là UTF-16 code unit; Array.from theo iterator chuỗi đếm code point; một grapheme nhìn như một ký tự có thể cần nhiều code point. Quy tắc 40 của mẫu chọn code point và phải ghi đúng đơn vị. Số callback phụ thuộc đường nhập, không thay được bất kỳ đơn vị chuỗi nào.
5. Với text control, input phục vụ thay đổi trong khi chỉnh sửa; change có thời điểm chấp nhận giá trị theo tương tác native, không phải nút confirmed của ứng dụng. Gán value bằng mã không tự phát input, nên lệnh của ứng dụng cần gọi đường đồng bộ riêng sau khi ghi.
6. Mock kiểm tra fixture và logic trong mô hình, không chạy cửa sổ ứng viên, selection hay undo của hệ điều hành. Disabled chỉ ngăn một số đường thao tác UI, không gỡ registry hay hủy việc phụ; cần xem đường remove/dispose/token và thử callback cũ, rồi kiểm tra trình duyệt thật cho kết luận native.

</details>

## Checklist trước khi xuất bản

- [ ] Textarea giữ nguyên node và native editing; không gán lại value trong input/composition callback.
- [ ] Gõ, dán, thay vùng giữa và xóa cho draft bằng value sau đối chiếu, không nối data/key.
- [ ] beforeinput chỉ ghi metadata và không phải điều kiện bắt buộc để nhận một bản nháp mới.
- [ ] Cờ phiên và isComposing cùng giữ đường xác nhận không nhận bản trung gian trong fixture đã định.
- [ ] End đọc lại control, kể cả data rỗng; input trùng không tự tăng revision hoặc confirmations.
- [ ] Mẫu “Tiếng Việt” tiền hợp thành có đúng 10 code point/10 UTF-16 code unit và revision ban đầu 0.
- [ ] Chuỗi 41 chữ a còn nguyên trong ô nhưng không được xác nhận; chuỗi chỉ khoảng trắng cũng bị từ chối.
- [ ] Confirmed là string riêng: sửa hoặc xóa draft không làm snapshot trước tự đổi và không bị gọi là đã lưu ngoài trang.
- [ ] Lệnh nạp/xóa bằng mã chặn trạng thái bận, gọi reconcile trực tiếp và không giả phát native input.
- [ ] Trace tối đa 12 dòng, không ghi data/value; chỉ các control trong root được view theo dõi, không có mạng/lưu trữ.
- [ ] Dispose gỡ đủ 10 listener, xóa trace và vô hiệu hóa nút lệnh; helper lịch phụ cũng được dispose khi tích hợp.
- [ ] Biên bản thử tách mock khỏi IME/paste/selection/undo thật, ghi môi trường và không đòi một số event cố định.

## Kết luận

Đối với ô văn bản native, hãy để trình duyệt thực hiện chỉnh sửa và đọc kết quả đầy đủ từ control. `beforeinput` giúp hiểu hoặc thay một phép sửa khi điều kiện cho phép; `input` đưa ứng dụng đến giá trị sau sửa; composition events cho biết biên của một quá trình ghép cần được tôn trọng.

Bản nháp, trạng thái đang ghép và lần xác nhận là ba thứ khác nhau. Khi giữ riêng chúng, cùng một thiết kế có thể nhận gõ tiếng Việt, dán, thay vùng chọn và lệnh sửa bằng mã mà không phụ thuộc vào việc đếm phím hay đếm sự kiện.

## Tài liệu tham khảo

- [MDN: beforeinput event](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event): thời điểm quan sát trước sửa và những đường nhập có thể không phát hoặc không hủy được.
- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event): thay đổi giá trị do người dùng, khác biệt với change và với phép gán bằng JavaScript.
- [W3C: Input Events Level 2](https://www.w3.org/TR/input-events-2/): bản dự thảo về ý định sửa, loại input và khác biệt giữa editing host; không thay cho kiểm thử hỗ trợ thực tế.
- [W3C UI Events: Composition Events](https://www.w3.org/TR/uievents/#events-compositionevents): mô hình phiên ghép, dữ liệu kết quả và biên kết thúc.
- [MDN: compositionstart](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionstart_event), [compositionupdate](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionupdate_event), [compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): đối chiếu ý nghĩa từng tín hiệu, đặc biệt kết thúc hoặc hủy phiên.
- [MDN: InputEvent.inputType](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/inputType), [data](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/data), [isComposing](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/isComposing): đọc metadata theo đúng loại, không dùng để tự nối lại toàn bộ giá trị.
- [MDN: HTMLTextAreaElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/value): nguồn đọc/ghi chuỗi hiện tại của textarea trong bản mẫu.
- [MDN: getTargetRanges()](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/getTargetRanges): ranh giới áp dụng vùng mục tiêu khi so sánh text control với rich-text editing host.
- [WHATWG HTML: Text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection), [MDN: setRangeText()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/setRangeText): tham khảo khi thiết kế một lệnh thay vùng chọn bằng mã.
- [MDN: String.length](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/length): phân biệt đơn vị UTF-16 với code point và ký tự người đọc cảm nhận.
