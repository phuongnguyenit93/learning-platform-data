# Tạo Event, CustomEvent và phát sự kiện bằng dispatchEvent

> **Trọng tâm bài học:** Tạo Event hoặc CustomEvent mới, phát trên đúng đích và kiểm chứng đường đi cùng kết quả hủy của từng lượt. **Nguyên tắc cốt lõi:** Chủ sở hữu tự kiểm tra và đổi trạng thái; thông báo không thay một kết quả Promise, còn `detail` không tự trở thành bản sao độc lập.

## Mục tiêu học tập

- Chọn Event hoặc CustomEvent dựa trên nhu cầu truyền dữ liệu có schema.
- Thiết kế tên, đích, phạm vi và thời điểm của yêu cầu trước thao tác và thông báo sau thao tác.
- Dự đoán boolean của `dispatchEvent()` mà không nhầm với kết quả nghiệp vụ hoặc giá trị callback trả về.
- Kiểm chứng quyền sở hữu `detail`, phân biệt tham chiếu dùng chung và snapshot phẳng bất biến.
- Xử lý yêu cầu trùng, tái nhập và kết thúc thành phần trong lúc dispatch.
- Tách kiểm tra bất đồng bộ thành Promise và ngăn lượt cũ công bố kết quả.

## Bối cảnh và kiến thức nền

Một bộ chọn bài học cần báo cho phần bao quanh rằng người học vừa chọn “DOM”. Nếu bộ chọn tự tìm rồi sửa mọi bảng thống kê của trang, hai phần phụ thuộc chặt vào cấu trúc DOM của nhau. Nếu bộ chọn chỉ phát một thông báo có tên, dữ liệu và thời điểm rõ ràng, phần bao quanh có thể quan sát mà không cần biết nút bên trong được dựng thế nào.

Tuy nhiên, “phát một sự kiện” không đồng nghĩa với “gọi một hàm rồi nhận kết quả nghiệp vụ”. Ta phải quyết định riêng: sự kiện chỉ báo việc đã xảy ra, hay cho bên nhận cơ hội ngăn một việc sắp xảy ra? Dữ liệu đi kèm thuộc về ai? Người phát có đang chờ một kiểm tra bất đồng bộ hay không?

Bài này tập trung vào việc **tạo đúng đối tượng, phát trên đúng đích và đọc đúng kết quả của `dispatchEvent()`** trong JavaScript chạy ở trình duyệt. Các ví dụ chỉ thay đổi dữ liệu học tập trên trang, không gửi mạng, không lưu tài khoản và không thực hiện thao tác bên ngoài. Bạn cần biết hàm, object, `addEventListener()` và cách lấy phần tử DOM.

## 1. Chọn hợp đồng trước khi chọn constructor

Có hai loại thông điệp trông gần nhau nhưng mang ý nghĩa khác:

| Câu hỏi | Yêu cầu trước thao tác | Thông báo sau thao tác |
| --- | --- | --- |
| Ví dụ tên | `learning:before-select` | `learning:selected` |
| Thời điểm | Chưa đổi bài hiện tại | Trạng thái đã đổi |
| Bên nhận làm gì? | Có thể ngăn theo hợp đồng đồng bộ | Quan sát, ghi nhật ký hoặc cập nhật phần phụ |
| Người phát làm gì sau dispatch? | Đọc kết quả hủy rồi mới quyết định | Không coi listener như một giao dịch để hoàn tác |
| `cancelable` trong thiết kế bài này | `true` | `false` |

Đây là **quy ước của ứng dụng mẫu**, không phải ý nghĩa trình duyệt tự suy từ chữ `before` hay `selected`. Đổi tên mà không đổi code không tạo ra cơ chế kiểm tra mới.

Một hợp đồng tối thiểu nên ghi được sáu điều:

1. **Tên chính xác**, bao gồm chữ hoa/chữ thường.
2. **Đích phát**, chẳng hạn nút vừa được chọn hoặc phần tử gốc của bộ chọn.
3. **Người dự kiến nhận**, chẳng hạn listener ở phần bao quanh.
4. **Dữ liệu**, gồm những field nào, kiểu gì và có thể sửa hay không.
5. **Thời điểm**, trước hay sau khi trạng thái chính thay đổi.
6. **Chính sách kết quả**, có được hủy hay chỉ quan sát, có cần Promise riêng hay không.

Trong bài mẫu, dấu hai chấm ở `learning:selected` chỉ là cách nhóm tên để dễ đọc. Nó không tạo namespace có quyền đặc biệt, không tự cô lập sự kiện và không tự kiểm tra dữ liệu. Dùng một hằng số chung trong phạm vi thành phần giúp tránh lệch chính tả.

Không phải chỗ nào cũng cần custom event. Nếu một hàm duy nhất cần một kết quả bắt buộc từ hàm khác, lời gọi hàm trực tiếp thường rõ hơn. Event phù hợp hơn khi có một điểm phát ổn định và các bên quan sát có thể gắn hoặc gỡ độc lập.

Luồng của bộ chọn trong bài, không phải thuật toán cho mọi ứng dụng:

```mermaid
flowchart TD
    A["Nhận mã bài từ nút thuộc bộ chọn"] --> B{"Còn sống, không bận và mã hợp lệ?"}
    B -->|Không| X["Bỏ yêu cầu, không đổi trạng thái"]
    B -->|Có| C{"Mã khác lựa chọn hiện tại?"}
    C -->|Không| X
    C -->|Có| D["Giữ busy, tạo snapshot và CustomEvent yêu cầu mới"]
    D --> E["Dispatch đồng bộ từ nút tới các listener"]
    E --> F{"Còn sống và không bị hủy?"}
    F -->|Không| K["Không commit trong lượt đang sở hữu"]
    F -->|Có| G["Chủ sở hữu đổi trạng thái và render"]
    G --> H["Tạo thông báo kết quả mới từ picker"]
    H --> I["Bên quan sát nhận detail công khai"]
    I --> J["Finally của lượt sở hữu nhả busy"]
    K --> J
```

Sơ đồ tách hai lần dispatch: một lần có thể bị hủy trước commit và một lần chỉ báo kết quả sau commit. Yêu cầu bị bỏ ngay ở đầu không được nhả khóa của một lượt khác đang chạy; chỉ lượt đã chiếm busy mới đi qua finally của nó. Nếu chuyển bước kiểm tra sang bất đồng bộ, cần thiết kế luồng Promise riêng ở phần 7, không kéo dài thời gian sống của boolean đã trả về.

## 2. Event: tạo một tín hiệu không cần dữ liệu riêng

`new Event(type, options)` tạo đối tượng. Việc tạo không tự gọi listener. Các cờ `bubbles`, `cancelable` và `composed` mặc định đều là `false`. Hãy khai báo chúng theo hợp đồng thay vì suy ra từ tên. [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event)

Ví dụ sau độc lập, có thể chạy trong Console của một trang thử nghiệm:

```js
const signalTarget = new EventTarget();
let received = 0;

signalTarget.addEventListener("learning:refresh-view", () => {
  received += 1;
});

const signalEvent = new Event("learning:refresh-view");

console.log(received); // 0: mới tạo object, chưa phát
const notCanceled = signalTarget.dispatchEvent(signalEvent);
console.log(received, notCanceled); // 1, true
```

Ba vai trò không được gộp lại:

- `signalTarget` giữ danh sách listener và là nơi nhận lệnh dispatch.
- `signalEvent` mô tả lần phát.
- `received` là trạng thái do code ứng dụng tự quản lý.

Tên `notCanceled` cố ý không phải `saved`, `loaded` hay `success`. Nó chỉ nói về kết quả hủy của lần phân phối, không xác nhận một tác vụ lưu hoặc tải.

`new EventTarget()` là một đích độc lập. Nó không tự trở thành con của `document` và không tự nhận cây tổ tiên chỉ vì có một biến tham chiếu tới phần tử DOM. Khi muốn tận dụng đường sự kiện của DOM, hãy phát trên phần tử thuộc cây thích hợp. [MDN: EventTarget](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget)

`Event` phù hợp khi bên nhận chỉ cần biết “đã đến lúc cập nhật” và đã có nơi đọc trạng thái chính thức. Đừng thêm dữ liệu tùy tiện vào nhiều thuộc tính tự đặt của Event rồi bắt bên nhận đoán. Khi cần một gói dữ liệu riêng có tên, dùng `CustomEvent`.

## 3. CustomEvent: thêm detail, không thêm một hệ thống vận chuyển dữ liệu

`CustomEvent` kế thừa `Event` và thêm `detail`. Constructor nhận các cờ của Event cùng giá trị `detail`; khi không truyền, `detail` là `null`. Tên sự kiện phân biệt chữ hoa và chữ thường. [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent)

Một thông báo tối thiểu:

```js
const selectionBus = new EventTarget();

function reportSelection(event) {
  const data = event.detail;
  if (
    data === null ||
    typeof data !== "object" ||
    data.version !== 1 ||
    typeof data.lessonId !== "string"
  ) {
    return;
  }
  console.log("Bài được thông báo:", data.lessonId);
}

selectionBus.addEventListener("learning:selected", reportSelection);

selectionBus.dispatchEvent(
  new CustomEvent("learning:selected", {
    detail: Object.freeze({
      version: 1,
      lessonId: "dom"
    })
  })
);

selectionBus.removeEventListener("learning:selected", reportSelection);
```

Giá trị `version` không phải tính năng của CustomEvent. Đây là một field của hợp đồng mẫu, giúp bên nhận từ chối cấu trúc mà nó chưa hiểu. Với một chương trình nhỏ, bạn có thể chưa cần version; với một thành phần tái sử dụng, ghi rõ schema giúp sửa code an toàn hơn.

### detail là giá trị được truyền, không phải bản sao tự động

Trong cùng môi trường JavaScript, truyền object vào `detail` không yêu cầu CustomEvent sao chép sâu object đó. Thuộc tính `detail` chỉ đọc không làm toàn bộ object bên trong bất biến. [MDN: CustomEvent.detail](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/detail)

Tự kiểm tra bằng một ca độc lập:

```js
const sourceData = { lesson: { id: "dom" } };
const message = new CustomEvent("learning:inspect", {
  detail: sourceData
});

console.log(message.detail === sourceData); // true

sourceData.lesson.id = "events";
console.log(message.detail.lesson.id); // "events"
```

Vì vậy, không dùng `detail` như một kênh cho các listener tranh nhau sửa “kết quả trả về” nếu chưa định nghĩa rõ quyền sửa. Listener sau có thể nhìn thấy giá trị listener trước đã thay đổi, làm kết quả phụ thuộc thứ tự đăng ký.

Thiết kế trong bài dùng **một object mới chỉ chứa các giá trị nguyên thủy**, rồi `Object.freeze()` object đó:

```js
const selectionSnapshot = Object.freeze({
  version: 1,
  lessonId: "dom",
  previousLessonId: null
});
```

Freeze là nông. Thiết kế trên tránh object lồng nhau nên không có nhánh dữ liệu con cần đóng băng thêm. Nếu hợp đồng lớn hơn, hãy chọn chính sách sao chép hoặc bất biến có chủ đích; đừng suy ra “đã freeze mọi dữ liệu” chỉ từ một lời gọi. [MDN: Object.freeze()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze)

Bên nhận vẫn cần kiểm tra field cần dùng. CustomEvent không xác nhận mã bài có tồn tại, không xác nhận quyền nghiệp vụ và không thay kiểm tra của máy chủ. Đặc biệt, không đưa bí mật, object điều khiển nội bộ hoặc node DOM vào detail chỉ để tiện cho bên nhận. Truyền một mã bài ổn định thường dễ kiểm tra và ít gắn chặt vào cách dựng giao diện hơn.

## 4. dispatchEvent chạy ngay, boolean không phải kết quả của listener

`target.dispatchEvent(event)` gọi các listener phù hợp một cách đồng bộ theo mô hình sự kiện. Nó trả về `false` khi sự kiện đã bị hủy hợp lệ; nếu không, trả về `true`. Nó không gom các giá trị mà callback `return`. [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

Ca sau minh họa một kiểm tra trước thao tác:

```js
const guardTarget = new EventTarget();
let changes = 0;

guardTarget.addEventListener("learning:before-change", event => {
  event.preventDefault();
  return false; // giá trị return không phải cơ chế hủy ở addEventListener
});

const request = new Event("learning:before-change", {
  cancelable: true
});

const mayProceed = guardTarget.dispatchEvent(request);
if (mayProceed) {
  changes += 1;
}

console.log(mayProceed, request.defaultPrevented, changes);
// false, true, 0
```

Chính câu `if (mayProceed)` mới quyết định không đổi trạng thái. Trình duyệt không biết `changes` nghĩa là gì để tự hoàn tác nó. Nếu bạn tăng biến trước khi dispatch rồi mới thấy kết quả `false`, lời gọi `preventDefault()` không tự giảm biến trở lại.

Để hủy có tác dụng, sự kiện phải cho phép hủy và listener không ở chế độ passive. Hủy cũng không đồng nghĩa dừng lan truyền: những listener còn lại vẫn có thể nhận sự kiện theo quy tắc phân phối. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Trong thiết kế có veto, dùng listener đồng bộ, không passive. Không thêm `passive: true` theo thói quen vào chính listener được giao quyền hủy.

### Không có listener vẫn có thể nhận true

```js
const quietTarget = new EventTarget();
const requestWithoutGuard = new Event("learning:before-change", {
  cancelable: true
});

console.log(quietTarget.dispatchEvent(requestWithoutGuard)); // true
```

Không ai hủy không đồng nghĩa “mọi điều kiện bắt buộc đã được kiểm tra”. Nếu việc chọn phải tuân thủ một quy tắc cốt lõi, chủ sở hữu vẫn phải tự kiểm tra. Event trước thao tác trong bài là cơ hội cho phần bao quanh **bổ sung** hạn chế, không phải nền tảng duy nhất để tin dữ liệu đầu vào.

### Ngoại lệ và tái sử dụng

Trong trình duyệt, một ngoại lệ do listener ném ra được báo lỗi, không trở thành giá trị trả về nghiệp vụ của `dispatchEvent()` và không truyền về caller như một lời gọi hàm thông thường. Nếu cần biết một công việc bắt buộc thành công hay thất bại, đừng dùng `try/catch` quanh dispatch như giao thức kết quả cho các listener. [MDN: dispatchEvent(), phần Exceptions](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent#exceptions)

Một Event đang được phân phối không được đem dispatch lồng lại chính nó; thao tác đó gặp `InvalidStateError`. Đừng suy ra rằng tạo Event mới là cách hợp lý để làm một vòng phát lại vô hạn: chuỗi listener tự phát lại cùng loại vẫn có thể gây đệ quy hoặc lặp nghiệp vụ.

Sau khi lượt phát đã kết thúc, có trường hợp được phát lại cùng object, nhưng cờ hủy không được dùng như một vùng kết quả trắng cho lượt mới. **Trong code ứng dụng của bài, luôn tạo Event mới cho mỗi lần phát.** Đây là quy tắc thiết kế để tách danh tính, dữ liệu và kết quả từng lượt, không phải khẳng định mọi lần tái sử dụng đều bị API cấm. [WHATWG DOM: dispatchEvent và thuật toán phân phối](https://dom.spec.whatwg.org/#dom-eventtarget-dispatchevent)

## 5. Chọn đích phát, bubbles và composed độc lập

Câu “cha cần nghe” chưa đủ để viết đúng cờ. Trước hết cần biết đích thực nằm ở đâu.

Trong cây DOM thường:

```text
app
└── picker
    └── list
        └── button#dom
```

Nếu phát yêu cầu từ `button#dom` và muốn listener không-capture ở `app` nhận nó, mẫu sẽ bật `bubbles: true`. Nếu phát thông báo từ chính `picker`, `target` của thông báo là picker, không phải nút. Hai lựa chọn biểu đạt hai loại thông tin:

- Yêu cầu bắt đầu ở một nút cụ thể.
- Kết quả thuộc về cả bộ chọn.

`bubbles: false` không có nghĩa “mọi tổ tiên đều tuyệt đối không thể quan sát”; giai đoạn capture là một khía cạnh khác. Không dùng cờ này như một ranh giới bảo mật.

`composed` liên quan tới việc vượt ranh giới shadow root. Nó khác `bubbles`; không chỉ bật một cờ rồi giả định mọi kiểu listener ngoài thành phần đều hoạt động giống nhau. Với custom event phát từ bên trong shadow tree và cần giao tiếp ra ngoài, hãy thiết kế cả phạm vi, cờ và dữ liệu công khai. [MDN: Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed)

Bài mẫu không tạo shadow root, nên để `composed` mặc định `false`. Nếu sau này chuyển bộ chọn thành Web Component, có thể chọn phát thông báo công khai trên chính host. Đừng chỉ thay một giá trị boolean mà bỏ qua việc `target` có thể được điều chỉnh khi nhìn từ ngoài shadow tree.

Một EventTarget riêng có ích cho thông báo nội bộ không cần DOM. Tuy nhiên, custom event không phải cơ chế tự chuyển dữ liệu sang tab khác, Worker hoặc máy chủ. Khi cần vượt các ranh giới đó, chọn API truyền thông phù hợp và một schema dữ liệu rõ ràng, thay vì chờ `bubbles` tìm tới nơi không thuộc cây của nó.

## 6. Ví dụ hoàn chỉnh: bộ chọn bài có yêu cầu và thông báo riêng

### 6.1. Phạm vi và dữ kiện

Tạo một file `index.html` chứa toàn bộ mã dưới đây rồi mở trong trình duyệt hiện đại. Demo không dùng thư viện hay kết nối mạng.

- Có ba bài cố định: `dom`, `events`, `forms`.
- Ban đầu chưa chọn bài nào.
- Checkbox “Tạm chặn đổi bài” ban đầu tắt.
- Chọn một bài khác phát `learning:before-select` từ nút.
- Nếu không bị hủy, chủ sở hữu đổi trạng thái rồi phát `learning:selected` từ picker.
- Chọn lại chính bài hiện tại không phát hai sự kiện đó.
- “Gỡ demo” chỉ gỡ hành vi, giữ nội dung HTML và kết quả cuối.

Hai sự kiện có detail cùng schema:

```text
{
  version: 1,
  lessonId: một trong "dom", "events", "forms",
  previousLessonId: null hoặc mã bài trước đó
}
```

Schema dùng mã bài thay vì truyền tham chiếu nút cho phần bao quanh. Tiêu đề hiển thị được lấy từ danh mục do chủ sở hữu giữ.

Hợp đồng đầu ra để nghiệm thu, bắt đầu từ một trang mới và thực hiện theo thứ tự:

| Đầu vào / thao tác | Lựa chọn chính | Yêu cầu và thông báo |
| --- | --- | --- |
| Vừa tải trang | Chưa chọn bài | Chưa có thông báo selected |
| Checkbox tắt, bấm DOM | DOM; chỉ nút DOM có aria-pressed=true | Một yêu cầu được chấp nhận, rồi một thông báo từ picker |
| Bật chặn, bấm Sự kiện | Vẫn DOM | Yêu cầu bị hủy; không có thông báo selected mới |
| Tắt chặn, bấm lại DOM | Vẫn DOM | Nhánh trùng không phát yêu cầu hoặc thông báo mới |
| Bấm Gỡ demo | Giữ DOM | Listener được gỡ; các nút điều khiển bị vô hiệu hóa |

Đây là dữ kiện của bản mẫu, không phải đo đạc trình duyệt. Lần đổi bài thực sự phải có đúng thứ tự “yêu cầu → quyết định → commit → thông báo”, thay vì để một listener tùy chọn làm thay chủ sở hữu.

### 6.2. Mã chạy đầy đủ

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Yêu cầu và thông báo chọn bài</title>
  <style>
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    section { border: 1px solid #777; padding: 1rem; }
    button { margin: .25rem; padding: .5rem .8rem; font: inherit; }
    button[aria-pressed="true"] { outline: 3px solid #245a9c; }
    label { display: block; margin: 1rem 0; }
    pre {
      min-height: 10rem;
      max-height: 24rem;
      overflow: auto;
      white-space: pre-wrap;
      border: 1px solid #aaa;
      padding: .75rem;
    }
  </style>
</head>
<body>
  <main id="app">
    <h1>Bộ chọn bài học</h1>
    <p>Chỉ thay đổi lựa chọn trên trang, không lưu hoặc gửi dữ liệu.</p>

    <label>
      <input id="blocked" type="checkbox">
      Tạm chặn đổi bài
    </label>

    <section id="picker" aria-labelledby="picker-title">
      <h2 id="picker-title">Chọn một bài</h2>
      <div id="list">
        <button id="lesson-dom" type="button"
                data-lesson="dom" aria-pressed="false">DOM</button>
        <button id="lesson-events" type="button"
                data-lesson="events" aria-pressed="false">Sự kiện</button>
        <button id="lesson-forms" type="button"
                data-lesson="forms" aria-pressed="false">Biểu mẫu</button>
      </div>
      <p id="selection">Chưa chọn bài.</p>
      <p id="feedback" role="status">Demo sẵn sàng.</p>
    </section>

    <p id="notice">Bộ quan sát chưa nhận thông báo.</p>
    <button id="clear" type="button">Xóa nhật ký</button>
    <button id="dispose" type="button">Gỡ demo</button>

    <h2>Nhật ký gần nhất</h2>
    <pre id="trace" aria-label="Nhật ký sự kiện"></pre>
  </main>

  <script type="module">
    const BEFORE = "learning:before-select";
    const SELECTED = "learning:selected";
    const app = document.querySelector("#app");
    const picker = document.querySelector("#picker");
    const list = document.querySelector("#list");
    const blocked = document.querySelector("#blocked");
    const selection = document.querySelector("#selection");
    const feedback = document.querySelector("#feedback");
    const notice = document.querySelector("#notice");
    const trace = document.querySelector("#trace");
    const clearButton = document.querySelector("#clear");
    const disposeButton = document.querySelector("#dispose");
    const buttons = [...list.querySelectorAll("button[data-lesson]")];

    const lessons = new Map([
      ["dom", "DOM"],
      ["events", "Sự kiện"],
      ["forms", "Biểu mẫu"]
    ]);

    const registrations = [];
    const lines = [];
    let selectedId = null;
    let busy = false;
    let disposed = false;

    function writeLine(text) {
      lines.push(String(text));
      if (lines.length > 40) {
        lines.shift();
      }
      trace.textContent = lines.join("\n");
    }

    function listen(target, type, callback, capture = false) {
      target.addEventListener(type, callback, capture);
      registrations.push({ target, type, callback, capture });
    }

    function validDetail(data) {
      return (
        data !== null &&
        typeof data === "object" &&
        data.version === 1 &&
        typeof data.lessonId === "string" &&
        lessons.has(data.lessonId) &&
        (data.previousLessonId === null ||
          (typeof data.previousLessonId === "string" &&
            lessons.has(data.previousLessonId)))
      );
    }

    function renderSelection() {
      selection.textContent = selectedId === null
        ? "Chưa chọn bài."
        : "Đang chọn: " + lessons.get(selectedId) + ".";
      for (const button of buttons) {
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.lesson === selectedId)
        );
      }
    }

    function onBeforeAtPicker(event) {
      writeLine(
        "picker thấy yêu cầu: target=" + event.target.id +
        "; currentTarget=" + event.currentTarget.id +
        "; defaultPrevented=" + event.defaultPrevented
      );
    }

    function onBeforeAtApp(event) {
      if (!validDetail(event.detail)) {
        event.preventDefault();
        writeLine("app: từ chối cấu trúc dữ liệu không hợp lệ");
        return;
      }

      if (blocked.checked) {
        event.preventDefault();
        writeLine("app: hủy yêu cầu vì đang tạm chặn");
        return;
      }

      writeLine("app: không hủy yêu cầu");
    }

    function onSelectedAtApp(event) {
      if (!validDetail(event.detail)) {
        return;
      }
      const title = lessons.get(event.detail.lessonId);
      notice.textContent = "Bộ quan sát đã nhận: " + title + ".";
      writeLine(
        "app nhận selected: target=" + event.target.id +
        "; mã bài=" + event.detail.lessonId
      );
    }

    function requestSelection(id, sourceButton) {
      if (disposed || busy || !lessons.has(id)) {
        return;
      }

      if (id === selectedId) {
        feedback.textContent = "Bài này đã được chọn; không phát lượt mới.";
        writeLine("caller: bỏ thao tác trùng " + id);
        return;
      }

      busy = true;
      try {
        const detail = Object.freeze({
          version: 1,
          lessonId: id,
          previousLessonId: selectedId
        });

        const request = new CustomEvent(BEFORE, {
          detail,
          bubbles: true,
          cancelable: true
        });

        writeLine("caller: trước dispatch yêu cầu " + id);
        const notCanceled = sourceButton.dispatchEvent(request);
        if (disposed) {
          return;
        }
        writeLine("caller: sau dispatch; notCanceled=" + notCanceled);

        if (!notCanceled) {
          feedback.textContent = "Yêu cầu bị hủy; giữ nguyên lựa chọn.";
          return;
        }

        selectedId = id;
        renderSelection();
        feedback.textContent = "Đã chọn " + lessons.get(id) + ".";
        writeLine("owner: đã đổi trạng thái thành " + id);

        picker.dispatchEvent(new CustomEvent(SELECTED, {
          detail: Object.freeze({
            version: 1,
            lessonId: id,
            previousLessonId: detail.previousLessonId
          }),
          bubbles: true,
          cancelable: false
        }));

        if (!disposed) {
          writeLine("caller: đã phát xong thông báo");
        }
      } finally {
        busy = false;
      }
    }

    function onListClick(event) {
      if (!(event.target instanceof Element)) {
        return;
      }
      const button = event.target.closest("button[data-lesson]");
      if (!button || !list.contains(button) || !buttons.includes(button)) {
        return;
      }
      requestSelection(button.dataset.lesson, button);
    }

    function onClear() {
      lines.length = 0;
      trace.textContent = "";
    }

    function dispose() {
      if (disposed) {
        return;
      }
      disposed = true;
      for (const item of registrations) {
        item.target.removeEventListener(
          item.type, item.callback, item.capture
        );
      }
      registrations.length = 0;

      for (const button of buttons) {
        button.disabled = true;
      }
      blocked.disabled = true;
      clearButton.disabled = true;
      disposeButton.disabled = true;
      feedback.textContent = "Đã gỡ hành vi; giữ lựa chọn cuối.";
      writeLine("owner: demo đã được gỡ");
    }

    listen(list, "click", onListClick);
    listen(picker, BEFORE, onBeforeAtPicker);
    listen(app, BEFORE, onBeforeAtApp);
    listen(app, SELECTED, onSelectedAtApp);
    listen(clearButton, "click", onClear);
    listen(disposeButton, "click", dispose);
    renderSelection();
  </script>
</body>
</html>
```

### 6.3. Đọc đường đi thành công

Tải lại trang, giữ checkbox tắt rồi bấm DOM. Lựa chọn chính phải trở thành “Đang chọn: DOM.” và bộ quan sát phải nhận DOM.

Nhật ký có thứ tự:

```text
caller: trước dispatch yêu cầu dom
picker thấy yêu cầu: target=lesson-dom; currentTarget=picker; defaultPrevented=false
app: không hủy yêu cầu
caller: sau dispatch; notCanceled=true
owner: đã đổi trạng thái thành dom
app nhận selected: target=picker; mã bài=dom
caller: đã phát xong thông báo
```

Dòng ở picker vẫn thấy `defaultPrevented=false` vì app chưa chạy listener hủy ở lượt sau. **Không chốt kết quả từ một listener ở giữa đường.** Caller đọc boolean sau khi toàn bộ lượt dispatch đã kết thúc.

Thông báo `selected` được phát từ picker sau `renderSelection()`. Do đó bộ quan sát không phải chịu trách nhiệm tạo ra lựa chọn chính. Nếu chỉ bỏ listener quan sát, trạng thái của bộ chọn vẫn được cập nhật bởi chủ sở hữu.

### 6.4. Nhánh bị hủy và nhánh trùng

Sau khi DOM đã được chọn, bật checkbox rồi bấm Sự kiện:

- Nhật ký cho thấy yêu cầu đi tới picker rồi app.
- App gọi `preventDefault()`.
- Caller nhận `notCanceled=false`.
- Lựa chọn vẫn là DOM.
- Không có thông báo `learning:selected` cho Sự kiện.

Tắt checkbox rồi bấm lại DOM. Đây là thao tác trùng; code không phát yêu cầu cũng không phát thông báo kết quả. Nó chỉ báo “Bài này đã được chọn”.

Chính sách trùng là quyết định của ví dụ, không phải nền tảng tự so sánh hai detail. Với hệ thống cần “chọn lại để làm mới”, nên có lệnh hoặc loại thông điệp riêng thay vì âm thầm gộp hai ý nghĩa.

### 6.5. Những lựa chọn thiết kế đáng giữ

**Chủ sở hữu kiểm tra trước khi hỏi bên ngoài.** `lessons.has(id)` và việc đối chiếu đúng nút gốc xảy ra trước khi phát. Kết quả `true` không được dùng để hợp thức hóa một mã bài chưa biết.

**Yêu cầu và thông báo không dùng chung object Event.** Mỗi lượt có instance mới. Một thông báo sau commit không bị mang cờ hủy của yêu cầu trước đó.

**Khóa tái nhập bao phủ cả trước và sau commit.** Listener của ứng dụng có thể chạy ngay trong dispatch. Nếu mở rộng demo với listener kích hoạt một lựa chọn khác bằng code, `busy` ngăn một yêu cầu lồng chiếm giữa hai bước của lượt đang chạy. Đây không phải hàng đợi; lời gọi bị chặn được bỏ qua. Nếu nghiệp vụ cần ghi nhớ yêu cầu tiếp theo, hãy thiết kế hàng đợi riêng và nêu rõ quy tắc.

**Kiểm tra disposed sau điểm gọi ra ngoài.** Dù demo gốc không gỡ thành phần trong listener trước chọn, một tích hợp sau này có thể làm việc đó. Caller không tiếp tục commit nếu quyền sống của nó đã kết thúc trong lúc phát yêu cầu.

**Nhật ký lưu chuỗi, không lưu Event.** Các trường được đọc tại thời điểm callback. Danh sách giới hạn 40 dòng để nút bấm liên tục không làm lịch sử tăng mãi. Ghi bằng `textContent` vì đây là văn bản, không cần diễn giải dữ liệu thành HTML.

**Gỡ bằng đúng danh tính đăng ký.** Registry giữ target, type, callback và capture. Mỗi lần mount có một bộ đăng ký; chủ sở hữu phải gọi cleanup khi tháo view, không chỉ khi người dùng bấm nút trong bản demo. Các options và danh tính callback cần được hiểu theo hợp đồng của `addEventListener()`. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

Phần bao quanh trong ví dụ là code cùng trang, không phải một ranh giới tin cậy. `onSelectedAtApp` chỉ cập nhật thông tin quan sát, không cấp quyền và không ghi trạng thái nghiệp vụ. Trong hệ thống thật, đừng dùng việc “nghe được một custom event” làm bằng chứng một thay đổi đã được máy chủ xác nhận.

## 7. Khi cần await, dùng một hợp đồng Promise riêng

Một listener khai báo `async` vẫn được gọi, nhưng `dispatchEvent()` không chờ Promise nó trả về. Phần tiếp tục sau `await` chạy sau khi caller đã có cơ hội đọc kết quả dispatch.

Ca độc lập:

```js
const asyncGuardTarget = new EventTarget();

asyncGuardTarget.addEventListener("learning:before-async", async event => {
  await Promise.resolve();
  event.preventDefault();
});

const asyncRequest = new Event("learning:before-async", {
  cancelable: true
});

const returned = asyncGuardTarget.dispatchEvent(asyncRequest);
console.log("Ngay sau dispatch:", returned, asyncRequest.defaultPrevented);
// Ngay sau dispatch: true false

queueMicrotask(() => {
  console.log("Boolean caller đã nhận:", returned);
  // true: kết quả đã trả về không chờ guard và không có hoàn tác tự động
});
```

Đây là minh họa lý do thiết kế, không phải cách viết guard nên dùng. Gọi `await asyncGuardTarget.dispatchEvent(asyncRequest)` cũng không biến boolean thành một kết quả từ listener. Bạn chỉ đang await chính boolean đó.

Nếu một kiểm tra thật sự cần bất đồng bộ, lời gọi chính nên chờ một hàm trả Promise, rồi mới commit. Event sau đó là thông báo. Ca độc lập dưới đây mô phỏng kiểm tra bằng Promise có sẵn, không gọi dịch vụ ngoài:

```js
function createCheckedChooser() {
  const events = new EventTarget();
  const knownIds = new Set(["dom", "events", "forms"]);
  let selectedId = null;
  let generation = 0;
  let disposed = false;

  async function check(id) {
    await Promise.resolve();
    // Chính sách giả lập: chỉ hai bài đầu đang sẵn sàng.
    return id !== "forms";
  }

  async function choose(id) {
    if (disposed || !knownIds.has(id)) {
      return false;
    }

    const mine = ++generation;
    const previousLessonId = selectedId;
    const allowed = await check(id);

    if (disposed || mine !== generation || !allowed) {
      return false;
    }

    if (id === selectedId) {
      return true;
    }

    selectedId = id;
    events.dispatchEvent(new CustomEvent("learning:selected", {
      detail: Object.freeze({
        version: 1,
        lessonId: id,
        previousLessonId
      })
    }));
    return true;
  }

  function dispose() {
    if (disposed) {
      return;
    }
    disposed = true;
    generation += 1;
  }

  return {
    events,
    choose,
    dispose,
    getSelectedId: () => selectedId
  };
}

const checkedChooser = createCheckedChooser();
checkedChooser.events.addEventListener("learning:selected", event => {
  console.log("Đã chọn sau kiểm tra:", event.detail.lessonId);
});

void checkedChooser.choose("dom").then(accepted => {
  console.log("Kết quả Promise:", accepted);
  console.log("Trạng thái chính:", checkedChooser.getSelectedId());
  checkedChooser.dispose();
});
```

Đầu ra của lần gọi duy nhất trên là thông báo DOM trước hai dòng kết quả Promise; mã trạng thái chính là `dom`.

`generation` thể hiện chính sách **lượt yêu cầu hợp lệ mới nhất được ưu tiên**: nếu gọi DOM rồi Sự kiện liên tiếp trước khi kiểm tra hoàn thành, chỉ lượt Sự kiện còn quyền commit. Đây là chính sách của ví dụ; không phải mọi ứng dụng đều cần nó. `dispose()` chặn kết quả đến sau khi thành phần kết thúc.

Nếu thay `check()` bằng Fetch:

- Bắt và biểu đạt lỗi ở đúng hợp đồng Promise; đừng coi lỗi mạng là sự kiện “đã chọn”.
- Hủy yêu cầu khi phù hợp để tiết kiệm công việc; vẫn kiểm tra quyền nhận kết quả.
- Giữ trạng thái đang chờ, bị từ chối và thất bại riêng nếu giao diện cần giải thích.
- Không coi thông báo trên client là xác nhận quyền hoặc trạng thái trên server.

Demo Promise không lặp lại mọi quản lý listener của demo DOM. Bên gắn listener vào `events` phải gỡ đúng callback hoặc dùng vòng đời đăng ký của mình khi không còn cần nhận thông báo. `dispose()` ở đây kết thúc khả năng chọn, không hứa hủy mọi đăng ký do bên ngoài tạo.

## 8. Sự kiện tổng hợp không phải toàn bộ thao tác của người dùng

Những event được tác giả tạo và phát bằng `dispatchEvent()` có `isTrusted=false`. Thuộc tính này nói về nguồn phát theo nền tảng, không xác nhận dữ liệu đúng hay quyền nghiệp vụ. [MDN: isTrusted](https://developer.mozilla.org/en-US/docs/Web/API/Event/isTrusted)

Đừng chỉ tạo một Event tên `"click"` rồi xem đó là bản mô phỏng đầy đủ của chuỗi tương tác bàn phím, con trỏ, focus và hành vi của phần tử. `Event` cơ bản cũng không tự có hợp đồng dữ liệu chuyên biệt của mọi interface sự kiện khác.

Vì thế, bản mẫu dùng các nút HTML thật để người học thao tác, nhưng phát **loại custom event riêng** cho hợp đồng chọn bài. Một click điều khiển và một `learning:before-select` không phải hai tên của cùng một Event.

Khi kiểm thử, tách ba cấp:

1. **Hợp đồng JavaScript:** object mới, schema đúng, boolean hủy được đọc đúng.
2. **Tích hợp DOM:** đích phát và listener trên đường mong muốn thực sự gặp nhau.
3. **Tương tác trình duyệt:** nút dùng được bằng bàn phím, nhãn và feedback hợp lý, cleanup không làm mất trạng thái chính.

Kiểm tra logic bằng EventTarget riêng không chứng minh đường Shadow DOM hoặc hành vi tương tác thật đã được kiểm thử. Ngược lại, nhìn giao diện đổi một lần cũng chưa chứng minh guard, trùng lặp và cleanup đúng.

## 9. Chẩn đoán từ hợp đồng và dữ kiện nhỏ

| Hiện tượng | Câu hỏi nên kiểm tra trước |
| --- | --- |
| Không có listener chạy | Đã dispatch chưa? Tên có khớp chính xác? Đích có đúng object đã đăng ký? |
| Listener ở cha không nhận | Phát từ node nào? Node còn trong cây dự kiến? Listener ở capture hay không-capture? |
| Listener nhận nhưng detail không đúng | Dùng CustomEvent hay Event? Có đặt đúng field detail? Có ai sửa object dùng chung? |
| Hủy nhưng vẫn đổi dữ liệu | Caller có đọc kết quả trước commit? Có nhầm return false với preventDefault? |
| Kết quả true nhưng việc kiểm tra chưa xong | Có async listener không? Có đang nhầm không-bị-hủy với hoàn-thành-nghiệp-vụ? |
| Hai lần chọn lồng nhau tạo trạng thái khó hiểu | Listener có phát hoặc gọi lại cùng chức năng không? Chủ sở hữu có chính sách tái nhập? |
| Đã gỡ nhưng vẫn có cập nhật muộn | Đã thu hồi việc do callback tạo, hay mới chỉ gỡ listener nhận lần tiếp theo? |
| Bên quan sát không chạy làm hỏng trạng thái chính | Thao tác cốt lõi có bị giao ngầm cho một listener tùy chọn không? |

Một cách gỡ lỗi gọn là ghi tên loại, một request id do ứng dụng tạo nếu cần, mã bài và các giá trị nguyên thủy ở đúng thời điểm callback. Đừng chỉ mở một object Event trong Console sau nhiều bước rồi cho rằng mọi trường đang hiển thị chính là dữ liệu lịch sử lúc log.

Nếu thêm thông báo nguồn bên ngoài, hãy kiểm tra dữ liệu theo schema và quyền theo nơi có thẩm quyền. Các cờ `bubbles`, `cancelable`, `composed` điều khiển cơ chế phân phối; không thay một mô hình quyền truy cập.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tạo CustomEvent xong nhưng không ai nhận | Constructor chỉ tạo object; chưa phân phối | Gọi dispatchEvent trên đúng EventTarget sau khi đã đăng ký listener |
| Listener ở phần bao quanh không thấy yêu cầu | Đích nằm ở cây khác hoặc cờ bubbles không khớp listener không-capture | Vẽ cây và đối chiếu đích/capture/bubbles; giữ cấu hình của hợp đồng, không bật mọi cờ theo thói quen |
| Gọi preventDefault mà trạng thái vẫn đổi | Caller đã commit trước dispatch hoặc bỏ qua boolean | Hỏi trước, đọc kết quả sau lượt đồng bộ, chỉ commit trong nhánh được phép |
| Nhận true rồi hiển thị “đã hoàn tất kiểm tra” | Không có ai hủy không chứng minh có listener kiểm tra, cũng không chờ Promise | Giữ kiểm tra cốt lõi ở owner; dùng hàm Promise riêng cho kết quả bắt buộc |
| Dùng return false trong addEventListener để veto | Giá trị callback trả về không phải giao thức hủy của API này | Dùng sự kiện cancelable và gọi preventDefault đồng bộ ở listener không passive |
| Listener sau thấy payload đã đổi ngoài dự kiến | detail giữ tham chiếu; readonly không đóng băng object bên trong | Tạo snapshot mới chỉ gồm dữ liệu công khai, xác định chính sách bất biến và kiểm tra schema |
| Yêu cầu bị hủy ở lượt mới dù không có lý do mới | Tái sử dụng cùng object khiến cờ hủy cũ còn ảnh hưởng | Tạo Event/CustomEvent mới cho mỗi lượt, không dùng Event như ô kết quả tái sử dụng |
| Lựa chọn lồng hoặc kết quả muộn ghi đè view đã đóng | Listener chạy đồng bộ có thể gọi ra ngoài, còn Promise tiếp tục sau vòng đời | Chọn chính sách tái nhập; kiểm tra disposed sau dispatch và generation sau await; cleanup đúng callback |

## Bài thực hành

Bốn bài độc lập, tăng từ đọc luồng tới thiết kế quyền cập nhật. Mỗi ca dùng bản HTML mới hoặc EventTarget/instance mới theo đề. Không cộng dồn listener, số thông báo hay lựa chọn từ bài trước; dữ liệu chỉ là mã bài học trên trang.

### Bài 1. Kiểm tra yêu cầu trước commit

**Đầu vào:** Demo DOM gốc, chưa chọn bài, checkbox tắt. Chọn DOM, bật chặn và thử chọn Sự kiện, rồi tắt chặn và chọn lại DOM.

**Đầu ra cần nộp:** Bảng ba hàng ghi lựa chọn chính, boolean của yêu cầu nếu có và số thông báo selected mới của mỗi thao tác. Giải thích vì sao giá trị defaultPrevented ở picker có thể khác kết quả mà caller dùng cuối lượt. Không tính click điều khiển là một custom event.

### Bài 2. Chẩn đoán phạm vi bị cấu hình sai

**Đầu vào:** Một bản demo riêng chưa chọn bài. Chỉ đổi bubbles của BEFORE thành false, giữ nguyên SELECTED và vị trí listener; bật checkbox rồi bấm DOM. Đây là fixture học tập có cấu hình sai, không phải thay đổi nên triển khai.

**Đầu ra cần nộp:** Nêu listener BEFORE nào chạy, boolean của caller, lựa chọn cuối và số thông báo SELECTED. Chỉ ra một sửa đổi tối thiểu khôi phục đúng đường yêu cầu trong demo. Sau thử nghiệm trả cấu hình về bản gốc; giải thích vì sao chủ sở hữu vẫn cần tự kiểm tra điều kiện cốt lõi dù đường sự kiện đúng.

### Bài 3. Dữ liệu dùng chung và snapshot

**Đầu vào:** Ca sourceData/message ở phần 3 trên một Console mới. Sau khi tạo message, thay sourceData.lesson.id thành events. Một thông báo mới khác cần chỉ mang version=1 và lessonId=dom, không mang node hay object lồng.

**Đầu ra cần nộp:** Ghi kết quả so sánh danh tính và mã bài của message sau thay đổi. Viết payload mới phù hợp yêu cầu, kiểm chứng nó không đổi theo sourceData và giải thích vì sao freeze nông đủ cho cấu trúc mới nhưng không đủ cho mọi object lồng nhau. Không thử ghi vào object frozen như cách kiểm chứng duy nhất vì chế độ strict ảnh hưởng việc ném lỗi.

### Bài 4. Chọn lượt mới nhất và kết thúc vòng đời

**Đầu vào A:** Tạo instance mới từ createCheckedChooser ở phần 7; listener chỉ đếm thông báo. Gọi choose(dom) và choose(events) liên tiếp trong cùng đoạn đồng bộ, rồi chờ cả hai Promise.

**Đầu vào B:** Instance độc lập khác; bắt đầu choose(dom), gọi dispose ngay trong cùng đoạn đồng bộ, rồi chờ Promise. Không tái sử dụng instance A.

**Đầu ra cần nộp:** Với mỗi ca, ghi mảng kết quả Promise, lựa chọn cuối và số thông báo. Nêu vì sao gỡ listener không thay được phép kiểm tra generation/disposed. Phác hợp đồng xử lý lỗi nếu check được thay bằng một hàm có thể reject, giữ riêng bị từ chối và thất bại; không gọi dịch vụ ngoài.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

| Thao tác | Lựa chọn chính sau thao tác | Boolean yêu cầu | Số SELECTED mới |
| --- | --- | --- | --- |
| Chọn DOM khi không chặn | dom | true | 1 |
| Chặn rồi chọn Sự kiện | dom | false | 0 |
| Bỏ chặn, chọn lại DOM | dom | Không có lần dispatch mới | 0 |

Picker nhận yêu cầu trước app theo đường bubble. Nó có thể ghi false trước khi app đặt cờ hủy; caller đọc boolean sau toàn lượt nên thấy quyết định cuối. Nhánh trùng nằm trước việc tạo request, do đó không có một true mới để ghi.

### Bài 2

Hai listener BEFORE không-capture ở picker và app đều không chạy. Với fixture này không có listener khác hủy: caller nhận true, chọn dom, rồi phát một SELECTED từ picker; app vẫn nhận thông báo ấy vì cờ của SELECTED chưa đổi. Kết quả là sai hợp đồng guard của demo, không phải guard đã chạy và chấp thuận.

Sửa tối thiểu là khôi phục bubbles=true riêng cho BEFORE để các listener hiện tại nằm trên đường mong muốn. Đừng chuyển cả ứng dụng sang capture hoặc bật composed khi chưa có yêu cầu thiết kế tương ứng. Owner phải tự xác nhận mã bài, vòng đời và các quy tắc bắt buộc; sự vắng mặt của veto không chứng minh các quy tắc ấy đã được kiểm tra.

### Bài 3

message.detail === sourceData cho true; sau thay đổi, message.detail.lesson.id là events vì vẫn cùng object lồng. Payload mới có thể tạo độc lập như sau:

```js
const publicSnapshot = Object.freeze({
  version: 1,
  lessonId: "dom"
});
const snapshotEvent = new CustomEvent("learning:selected", {
  detail: publicSnapshot
});

console.log(Object.isFrozen(snapshotEvent.detail)); // true
console.log(snapshotEvent.detail.lessonId); // "dom"
```

Object mới không giữ nhánh lesson của sourceData, chỉ có primitive nên thay sourceData không sửa payload. Freeze ngăn thay field cấp này; với object con, nó không tự đóng băng các field bên trong. Bất biến và tách tham chiếu là hai lựa chọn liên quan nhưng không đồng nghĩa.

### Bài 4

Ca A cho [false, true], trạng thái events và một thông báo. Mỗi yêu cầu hợp lệ tăng generation trước khi await; DOM không còn giữ số hiệu hiện hành khi tiếp tục. Ca B cho [false], trạng thái null và không thông báo vì dispose thu hồi quyền commit trước khi check hoàn tất. Đây là kết quả của Promise giả lập trong đề, không phải dự đoán độ trễ mạng.

Gỡ listener chỉ ngăn nhận thông báo về sau, không ngăn owner đang chờ đổi trạng thái hoặc công bố một sự kiện mới. Khi check có thể reject, hợp đồng Promise cần trả một kết quả có loại như selected/denied/superseded/disposed, hoặc reject lỗi theo quy ước rõ ràng; chỉ phát selected sau commit. Nhánh catch phải kiểm tra quyền sở hữu trước khi cập nhật feedback, còn caller phải xử lý rejection. Không biến lỗi thành true hoặc dùng một sự kiện lỗi tùy chọn như cách duy nhất biết lời gọi thất bại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc chọn tên có tiền tố before không tự làm một Event có thể bị hủy?
2. Một EventTarget độc lập bật bubbles có tự truyền tới document không? Điều gì quyết định cây sự kiện?
3. Với detail là object, readonly trên thuộc tính và Object.freeze nông khác nhau ở điểm nào?
4. Vì sao try/catch quanh dispatch không phải giao thức đáng tin để biết mọi listener nghiệp vụ thành công?
5. Lệnh await dispatchEvent(request) có chờ async listener không, và nên đặt hợp đồng chờ ở đâu?
6. Nếu listener của thông báo sau commit muốn hủy, trạng thái đã đổi có tự quay lại không? Vì sao nên tách yêu cầu và thông báo?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Tên chỉ là chuỗi; constructor, cờ cancelable và cách caller đọc boolean mới tạo cơ chế hủy. Với sự kiện không cancelable, preventDefault không đặt cờ hủy theo hợp đồng đó.
2. Không. Một EventTarget do tác giả tạo không tự có đường tổ tiên DOM; biến trỏ tới document không tạo quan hệ cha. Cần phát ở đích thuộc cây thích hợp hoặc đăng ký trực tiếp trên bus đó.
3. Readonly ngăn thay giá trị thuộc tính detail bằng phép gán thông thường, không sao chép object. Freeze nông giới hạn thay đổi trên object được freeze, không tự áp dụng xuống mọi object con. Thiết kế payload phải ghi riêng quyền sở hữu và cấu trúc.
4. Ngoại lệ listener được môi trường báo, không trở thành kết quả nghiệp vụ trả về caller như gọi hàm trực tiếp. dispatch có thể có lỗi sử dụng API riêng, nhưng bắt các lỗi ấy vẫn không chứng minh tác vụ của listener đã thành công. Nếu kết quả là bắt buộc, dùng hợp đồng hàm/Promise có thể kiểm tra.
5. Không; await đang nhận boolean đã trả về. Đặt kiểm tra cần chờ trong hàm Promise do owner gọi; sau khi kết quả và quyền cập nhật hợp lệ mới commit rồi thông báo.
6. Không. Thông báo mẫu không cancelable và được phát sau commit; listener quan sát không có giao thức hoàn tác tự động. Yêu cầu trước commit là điểm veto đồng bộ riêng, còn muốn đảo một hành động đã làm phải thiết kế lệnh mới hoặc cơ chế giao dịch rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Tên type khớp chính xác giữa constructor và listener; không suy tính năng từ tên.
- [ ] Chọn Event hoặc CustomEvent theo dữ liệu, tạo instance mới cho mỗi lượt.
- [ ] Ghi rõ đích phát và đối chiếu cây DOM cùng capture/bubbles/composed cần thiết.
- [ ] Yêu cầu trước commit có điều kiện hủy rõ; listener veto đồng bộ và không passive.
- [ ] Caller đọc boolean sau dispatch, chỉ commit khi còn sống và được phép.
- [ ] Bản mẫu đi qua đủ thành công, bị hủy và trùng; số thông báo khớp bảng nghiệm thu.
- [ ] detail là dữ liệu công khai có schema; không giữ bí mật, node hoặc quyền điều khiển nội bộ.
- [ ] Kiểm tra payload dùng chung và snapshot; không nhầm readonly với sao chép sâu.
- [ ] Công việc cần chờ dùng Promise riêng, phân biệt kết quả bị từ chối, lỗi và lượt hết quyền.
- [ ] Tái nhập và cleanup có chính sách; gỡ đúng callback và chặn kết quả đến muộn.
- [ ] Nhật ký dùng snapshot văn bản có giới hạn; thử nút bằng bàn phím và phản hồi sau gỡ.
- [ ] Kết quả mock không được mô tả như đã kiểm thử tương tác, geometry hoặc Shadow DOM thật.

## 10. Điều cần giữ lại

Một custom event tốt là một hợp đồng nhỏ, không phải một lời gọi hàm có tên khác.

- Tạo object mới cho từng lần phát; tạo không đồng nghĩa đã phát.
- Chọn Event khi chỉ cần tín hiệu; chọn CustomEvent khi cần `detail` có schema.
- Ghi rõ đích và phạm vi; `bubbles` không tạo đường đi sang một môi trường khác.
- Phân biệt yêu cầu có thể bị hủy với thông báo việc đã làm xong.
- Caller sở hữu việc kiểm tra, commit và đọc boolean; callback không trả kết quả nghiệp vụ qua dispatch.
- Chờ công việc bất đồng bộ qua Promise riêng, rồi mới phát thông báo thích hợp.
- Dữ liệu, tái nhập, cleanup và quyền cập nhật phải được thiết kế bên cạnh cơ chế sự kiện.

Khi ba câu hỏi “phát từ đâu?”, “đang báo điều gì?” và “ai quyết định bước tiếp theo?” có câu trả lời rõ, Event/CustomEvent trở thành công cụ tách thành phần thay vì một mạng callback khó lần theo.

## Tài liệu tham khảo

- [MDN: Event()](https://developer.mozilla.org/en-US/docs/Web/API/Event/Event): constructor và giá trị mặc định của các cờ; dùng để đối chiếu cấu hình một tín hiệu mới.
- [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent): cú pháp thêm detail cùng các lựa chọn kế thừa từ Event.
- [MDN: CustomEvent.detail](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/detail): ý nghĩa giá trị detail; đối chiếu khi thiết kế quyền sở hữu payload.
- [MDN: Object.freeze()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): tính bất biến nông, cần phân biệt với object lồng nhau.
- [MDN: EventTarget](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget): hợp đồng đích đăng ký và phát sự kiện.
- [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): thực thi đồng bộ, boolean và cách ngoại lệ trong listener được báo.
- [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): điều kiện hủy và phân biệt với dừng lan truyền.
- [MDN: Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed): phạm vi vượt shadow root, không đồng nhất với bubbles.
- [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): options và đăng ký listener có vòng đời rõ ràng.
- [MDN: Event.isTrusted](https://developer.mozilla.org/en-US/docs/Web/API/Event/isTrusted): nguồn phát của sự kiện, không thay kiểm tra dữ liệu hay quyền.
- [WHATWG DOM Standard: EventTarget.dispatchEvent](https://dom.spec.whatwg.org/#dom-eventtarget-dispatchevent): tra quy tắc Event đang dispatch và thuật toán phân phối.
