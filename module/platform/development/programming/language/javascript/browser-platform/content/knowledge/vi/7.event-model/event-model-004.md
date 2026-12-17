# Phân biệt target, currentTarget và đường dẫn sự kiện

> **Trọng tâm bài học:** Phân biệt đích sự kiện, đối tượng đang chạy listener và đường phân phối nhìn thấy từ vị trí quan sát. **Nguyên tắc cốt lõi:** Chọn phần tử theo trách nhiệm và phạm vi sở hữu; lấy dữ liệu cần giữ ngay trong callback, không coi Event là ảnh chụp bất biến của giao diện.

## Mục tiêu học tập

- Lập bảng `target`, `currentTarget` và phase cho các listener trong cùng một lượt.
- Chọn nút nghiệp vụ từ nhãn con mà không phụ thuộc số tầng trang trí.
- Kiểm chứng vùng chứa và vùng sở hữu khi xử lý sự kiện dùng chung.
- Chụp tham chiếu, chuỗi dữ liệu và đường sự kiện đúng thời điểm cho công việc đến muộn.
- Giải thích khác biệt quan sát bên trong và bên ngoài shadow root open hoặc closed.
- Thiết kế nhật ký và hợp đồng giao tiếp thành phần mà không phụ thuộc DOM riêng của thành phần.

Một nút “Đánh dấu đã học” có thể chứa biểu tượng và nhãn. Khi bấm đúng vào nhãn, listener của nút vẫn chạy, listener của vùng danh sách cũng có thể chạy, nhưng hai listener không đứng ở cùng một vị trí. Nếu đọc nhầm phần tử, ứng dụng có thể tìm sai mã bài, vô hiệu hóa nhãn thay vì nút, hoặc bỏ qua thao tác bàn phím.

Bài này xây dựng cách đọc một sự kiện theo ba câu hỏi: **đích được quan sát là gì, bộ nghe đang chạy thuộc về ai, và sự kiện có đường phân phối nào nhìn thấy từ vị trí hiện tại?** Kiến thức nền cần có là chọn phần tử DOM, hàm callback và `addEventListener()`. Các ví dụ chỉ xử lý dữ liệu học tập trong trang, không gọi mạng hoặc lưu thông tin người dùng.

## 1. Ba thông tin trả lời ba câu hỏi khác nhau

| Cần biết | API | Dùng vào việc gì trong giao diện |
| --- | --- | --- |
| Đích của sự kiện nhìn từ listener hiện tại | `event.target` | Xác định nơi bắt đầu tìm phần tử có ý nghĩa nghiệp vụ |
| Đối tượng có listener đang được gọi | `event.currentTarget` | Lấy vùng quản lý hoặc điều khiển đã đăng ký callback |
| Các đối tượng trên đường phân phối được phép quan sát tại đây | `event.composedPath()` | Chẩn đoán đường sự kiện, nhất là khi có Shadow DOM |

Hai thuộc tính đầu là tham chiếu, còn phương thức cuối trả về một mảng. Trong bài, “đích” không đồng nghĩa với “nút nghiệp vụ”, còn “đường dẫn” không đồng nghĩa với danh sách CSS selector.

Trong DOM thông thường không có Shadow DOM, nếu sự kiện phát tại một `span` nằm trong `button`, listener trên `button` đọc được `target` là `span`, còn `currentTarget` là `button`. Không có thao tác gán lại target cho mỗi phần tử cha chỉ vì sự kiện bubble. [MDN: Event.target](https://developer.mozilla.org/en-US/docs/Web/API/Event/target)

Với cùng sự kiện ấy, callback trên phần tử danh sách có `currentTarget` là danh sách. Điều thay đổi là nơi callback được gọi, không phải ứng dụng đã nhận ba thao tác bấm độc lập. [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

Cách nói “target luôn là phần tử sâu nhất người dùng bấm” quá chặt và sẽ sai khi tổng quát hóa. Event có thể được phát bằng mã, EventTarget không nhất thiết là Element, và ranh giới Shadow DOM có thể điều chỉnh đích mà bên ngoài thấy. Hãy xác định loại sự kiện và vị trí listener trước khi diễn giải.

## 2. Đọc một cây đơn giản theo từng listener

Xét cấu trúc của ví dụ đầu:

```text
section#panel
└── button#mark[data-lesson-id="dom-01"]
    └── span#mark-label
```

Ta đăng ký listener capture tại panel, listener thường tại button, listener thường tại panel. Với một sự kiện click có bubble được phát **chính xác tại span**, ba lần gọi đang quan tâm có dữ liệu sau:

| Listener | target | currentTarget | eventPhase |
| --- | --- | --- | --- |
| panel, capture | span#mark-label | section#panel | 1: capture |
| button, thường | span#mark-label | button#mark | 3: bubble |
| panel, thường | span#mark-label | section#panel | 3: bubble |

Button là cha của span, không phải target trong lượt này. Vì vậy listener thường trên button chạy ở bubble, không phải ở target. Nếu phát sự kiện trực tiếp tại button thì cả target và currentTarget của listener button là button, phase là 2. Không thể suy phase chỉ từ việc trong mã có tên “button”.

Đường nhìn thấy của ví dụ thông thường đi từ span qua button, panel, các tổ tiên còn lại, document và window. Mảng ấy có thể chứa cả đối tượng không cài listener. Một đối tượng xuất hiện trên đường không chứng minh callback của nó đã được gọi: callback còn phụ thuộc loại sự kiện, cách đăng ký và việc dừng lan truyền.

Khi gỡ lỗi, ghi một dòng trong chính callback là bằng chứng về lần gọi thực tế. Đừng dùng độ dài path làm số listener đã chạy.

### Luồng lựa chọn trong một listener dùng chung

Sơ đồ sau mô tả **chính sách của ứng dụng**, không thay thuật toán dispatch của trình duyệt. Nhánh ghi nhật ký chỉ chụp những tên cần quan sát; nhánh hành động còn phải kiểm tra quyền sở hữu.

```mermaid
flowchart TD
    A["Callback được gọi tại vùng quản lý"] --> B["Lấy currentTarget làm root và target làm điểm bắt đầu"]
    B --> C{"Cả hai là Element cùng realm?"}
    C -->|Không| X["Bỏ qua hành động không thuộc hợp đồng"]
    C -->|Có| D["Tìm button nghiệp vụ gần nhất bằng closest"]
    D --> E{"Có nút trong root và được phép xử lý?"}
    E -->|Không| X
    E -->|Có| F["Kiểm tra vùng sở hữu gần nhất nếu có widget lồng"]
    F --> G{"Đúng chủ sở hữu?"}
    G -->|Không| X
    G -->|Có| H["Chụp mã bài và dữ kiện cần dùng"]
    H --> I["Thực hiện hành động hoặc xếp công việc có kiểm tra vòng đời"]
    B --> J["Chụp tên target, currentTarget và composedPath để chẩn đoán"]
    J --> K["Kết thúc dispatch: không đọc lại ngữ cảnh cũ từ Event"]
```

Trong demo tiếp theo chỉ có một vùng sở hữu, nên kiểm tra `contains` là đủ cho phạm vi thiết kế đó. Với widget lồng nhau, thêm bước xác minh vùng gần nhất như phần 4; không mặc nhiên đổi toàn bộ path thành quyền xử lý.

## 3. Ví dụ hoàn chỉnh: nhìn cùng một click từ ba vị trí

Tạo một file `index.html` với toàn bộ mã dưới đây rồi mở bằng trình duyệt hiện đại. Đây là ví dụ tự chứa, không tải thư viện. Nút “Phát click thử vào nhãn” tạo một sự kiện học tập tại span để đầu vào có thể lặp lại; nó không mô phỏng đầy đủ thao tác người thật hoặc cấp quyền cho API đặc biệt.

### Hợp đồng đầu vào và đầu ra

Dữ kiện ban đầu: một panel, một nút có mã `dom-01`, một nhãn span, biến `accepted = 0` và ba listener nêu ở phần 2. Mỗi ca độc lập bắt đầu bằng tải lại trang, trừ khi đang kiểm tra nút xóa log.

| Đầu vào của ca thử | Đầu ra cần kiểm chứng |
| --- | --- |
| Một lần bấm nút phát click tổng hợp vào span | Ba dòng trace, đúng ba bộ giá trị ở phần 2; kết quả là lượt 1 của dom-01 |
| Một lần kích hoạt trực tiếp button thay vì span | Listener button ở phase 2; panel vẫn là currentTarget của hai listener trên panel |
| Một lần bấm nền panel, không nằm trong nút | Không tăng accepted, không truy cập dataset của một nút không tồn tại |
| Xóa log sau khi đã nhận một lượt | Log trống nhưng lượt nhận kế tiếp là 2; đây không phải thao tác đặt lại dữ liệu |
| Đọc lại Event ngay sau dispatch tổng hợp | currentTarget là null và composedPath có độ dài 0 |

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát đích và nơi nghe</title>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 60rem; margin: 2rem auto; padding: 1rem; }
    #panel { border: 2px solid #547; padding: 1.2rem; margin-block: 1rem; }
    button { font: inherit; padding: .7rem; margin: .3rem; }
    #mark-label { display: inline-block; border: 1px dashed #777; padding: .3rem; }
    pre { background: #f2f2f2; padding: 1rem; white-space: pre-wrap; overflow-wrap: anywhere; }
    button:focus-visible { outline: 3px solid #075; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Ba vị trí quan sát một sự kiện</h1>
  <p>Bấm nhãn trong nút, bấm phần đệm của nút, hoặc dùng Tab rồi Enter.</p>
  <section id="panel" aria-labelledby="panel-title">
    <h2 id="panel-title">Bài học DOM</h2>
    <button id="mark" type="button" data-lesson-id="dom-01">
      <span id="mark-label">Đánh dấu đã học</span>
    </button>
  </section>
  <p id="result" role="status">Chưa có lượt đánh dấu.</p>
  <button id="simulate" type="button">Phát click thử vào nhãn</button>
  <button id="clear" type="button">Xóa nhật ký</button>
  <h2>Nhật ký</h2>
  <pre id="log" aria-label="Nhật ký phân phối sự kiện"></pre>
  <script>
    "use strict";
    const panel = document.querySelector("#panel");
    const mark = document.querySelector("#mark");
    const label = document.querySelector("#mark-label");
    const result = document.querySelector("#result");
    const log = document.querySelector("#log");
    const rows = [];
    let accepted = 0;

    function nameOf(value) {
      if (value === null) return "null";
      if (value === window) return "window";
      if (value === document) return "document";
      if (value instanceof ShadowRoot) return "#shadow-root(" + value.mode + ")";
      if (value instanceof Element) {
        return value.localName + (value.id ? "#" + value.id : "");
      }
      if (value instanceof Node) return value.nodeName;
      return "EventTarget";
    }

    function write(text) {
      rows.push(text);
      if (rows.length > 60) rows.shift();
      log.textContent = rows.join("\n");
    }

    function trace(where, event) {
      // Chụp chuỗi ngay trong callback, không giữ object để đọc sau.
      const target = nameOf(event.target);
      const current = nameOf(event.currentTarget);
      const path = event.composedPath().map(nameOf).join(" -> ");
      write(where + ": target=" + target +
        "; currentTarget=" + current + "; phase=" + event.eventPhase);
      write("  path=" + path);
    }

    panel.addEventListener("click", (event) => {
      trace("panel/capture", event);
    }, { capture: true });

    mark.addEventListener("click", (event) => {
      trace("button/thường", event);
    });

    panel.addEventListener("click", (event) => {
      trace("panel/thường", event);
      const root = event.currentTarget;
      const start = event.target;
      if (!(root instanceof Element) || !(start instanceof Element)) return;
      const button = start.closest("button[data-lesson-id]");
      if (!button || !root.contains(button)) return;
      if (button.disabled) return;
      accepted += 1;
      result.textContent = "Lượt " + accepted + ": đã nhận bài " + button.dataset.lessonId;
    });

    document.querySelector("#simulate").addEventListener("click", () => {
      write("--- Click tổng hợp tại span#mark-label ---");
      const event = new MouseEvent("click", { bubbles: true, composed: true });
      label.dispatchEvent(event);
      // dispatchEvent đã trả về: lượt phân phối đồng bộ này kết thúc.
      write("sau dispatch: currentTarget=" + nameOf(event.currentTarget) +
        "; path.length=" + event.composedPath().length);
    });

    document.querySelector("#clear").addEventListener("click", () => {
      rows.length = 0;
      log.textContent = "";
    });
  </script>
</body>
</html>
```

### Cách quan sát có thể đối chiếu

1. Tải lại trang, bấm “Phát click thử vào nhãn”. Có ba dòng trace theo đúng thứ tự bảng ở phần 2; dưới mỗi dòng là path. Kết quả báo “Lượt 1: đã nhận bài dom-01”. Dòng cuối có `currentTarget=null; path.length=0`.
2. Bấm trực tiếp vùng nhãn có viền đứt. Với target là span, các giá trị giống lượt tổng hợp. Nếu bấm vào phần đệm bên ngoài span nhưng vẫn trong button, target là button; listener button khi ấy có phase 2.
3. Bấm tiêu đề hoặc nền panel. Hai listener của panel vẫn có thể ghi trace, nhưng kết quả đánh dấu không tăng vì không tìm được button thích hợp. Nếu bấm đúng panel thì callback capture và callback thường tại panel đều ở target.
4. Dùng Tab đưa focus vào nút đánh dấu và kích hoạt bằng bàn phím. Hành động vẫn được chấp nhận. Logic không yêu cầu target phải là span, nên không phụ thuộc tọa độ trỏ.
5. Bấm “Xóa nhật ký”. Chỉ nhật ký bị xóa; biến đếm không đặt lại. Tải lại trang nếu cần bắt đầu một ca độc lập từ lượt 0.

Phần thử tổng hợp cố định target để học cách đọc dữ liệu; phần tương tác thật kiểm tra lựa chọn phần tử có bền trước cách kích hoạt khác nhau hay không. Không suy kết quả một phép thử tổng hợp thành bảo đảm về hit testing, focus hoặc trợ năng của trình duyệt.

### Vì sao callback danh sách lấy hai đối tượng khác nhau?

`root` lấy từ currentTarget là nơi đặt chính sách quản lý. `start` lấy từ target là điểm bắt đầu tìm nút. `closest()` biến một nhãn con thành nút có `data-lesson-id`, còn `root.contains(button)` giữ lựa chọn bên trong vùng được giao. Đó là hai bước khác nhau; tìm thấy selector không tự chứng minh quyền sở hữu.

Đầu ra dùng `textContent`, vì ứng dụng cần một thông báo văn bản. Không cần tạo HTML từ mã bài. Nút có `type="button"` nên ví dụ không vô tình submit khi được đặt vào một form sau này.

### Các lựa chọn thiết kế và ca biên

1. **Đầu vào lặp lại nhưng không đánh tráo phép thử:** phát tổng hợp chính xác tại span để so sánh trace, rồi thử bàn phím và trỏ riêng. Cách tách này làm rõ lỗi lựa chọn phần tử mà không tự nhận đã kiểm tra mọi hành vi tương tác thật.
2. **Ba vị trí quan sát, một nơi đổi dữ liệu:** các callback trace chỉ ghi tên; riêng callback thường của panel tăng đếm. Nếu mọi callback đều đánh dấu thì một sự kiện có thể làm nghiệp vụ chạy ba lần dù đường phân phối đúng.
3. **Tìm điều khiển rồi kiểm tra phạm vi:** closest xử lý phần trang trí con, contains loại nút ở ngoài vùng được giao. Khi thêm widget độc lập, nâng chính sách lên kiểm tra chủ sở hữu gần nhất, không chỉ kiểm tra có tổ tiên chung.
4. **Log là dữ liệu chụp, không phải kho giữ DOM:** chuyển tham chiếu sang chuỗi trong callback, giới hạn 60 dòng và dùng textContent. Vì vậy xem log muộn không đòi hỏi Event vẫn đang dispatch hoặc phải giữ cả mảng Node.

**Biên không tìm thấy nút:** bấm tiêu đề hoặc nền panel vẫn có thể sinh trace; handler trả về trước khi đọc dataset và không tăng đếm. **Biên công việc đến muộn:** demo đánh dấu đồng bộ; nếu thay bằng tác vụ chờ, phải chụp mã bài và bổ sung quyền cập nhật theo phiên như phần 5. Việc nút còn connected không chứng minh mã bài của nó chưa đổi.

## 4. Từ target đến phần tử có ý nghĩa: tìm gần nhất và kiểm tra phạm vi

`closest(selector)` bắt đầu xét chính Element được gọi, sau đó đi lên các phần tử cha; nó trả về Element phù hợp gần nhất hoặc null. Nó không mặc nhiên dừng ở nơi ta đã đăng ký listener. [MDN: Element.closest()](https://developer.mozilla.org/en-US/docs/Web/API/Element/closest)

Ví dụ một thanh công cụ có thể đặt listener chung để sau này thêm nút mà không gắn lại listener cho từng nút. Thiết kế tối thiểu trong cùng document là:

```js
function findOwnedButton(event) {
  const root = event.currentTarget;
  const start = event.target;
  if (!(root instanceof Element) || !(start instanceof Element)) return null;

  const button = start.closest("button[data-action]");
  if (!button || !root.contains(button)) return null;
  if (button.disabled) return null;
  return button;
}
```

Đoạn này là hàm trợ giúp, phải được gọi **ngay trong callback** đã đăng ký trên một Element. Không gọi nó sau khi lượt phân phối kết thúc rồi mong currentTarget còn là vùng cũ. Trong một trang có iframe cùng origin, đối tượng đến từ realm khác cần chiến lược kiểm tra kiểu tương ứng; ví dụ ở đây chỉ nhận các Element cùng realm của trang.

Nếu vùng con cũng là một widget độc lập, kiểm tra contains chưa đủ để tránh xử lý lẫn. Một nút của widget con vẫn nằm trong widget ngoài. Có thể đặt `data-actions-root` trên mọi vùng quản lý và yêu cầu vùng gần nút nhất phải chính là root:

```js
function onActionsClick(event) {
  const button = findOwnedButton(event);
  if (!button) return;
  const root = event.currentTarget;
  if (button.closest("[data-actions-root]") !== root) return;

  switch (button.dataset.action) {
    case "mark":
      // Gọi hàm nghiệp vụ do ứng dụng định nghĩa, không gọi tên hàm tùy ý từ DOM.
      console.log("Nhận thao tác đánh dấu", button.dataset.lessonId);
      break;
    case "review":
      console.log("Nhận thao tác ôn tập", button.dataset.lessonId);
      break;
    default:
      // Nhãn hành động không thuộc hợp đồng: bỏ qua.
      break;
  }
}
```

Khi áp dụng, gắn `data-actions-root` lên Element đăng ký listener và đặt `data-action` trên button. Ví dụ có chủ đích chỉ chấp nhận hai hành động. Kiểm tra thuộc tính DOM không thay thế xác thực dữ liệu hoặc quyền truy cập ở hệ thống phía máy chủ; ở đây nó chỉ lựa chọn điều khiển giao diện.

Không thay `closest()` bằng một số lần cố định như `event.target.parentElement.parentElement`. Thêm một span trang trí sẽ làm số tầng thay đổi mà ý nghĩa nút không đổi. Cũng không đặt `pointer-events: none` lên mọi phần tử con chỉ để che lỗi target: cách làm đó thay đổi hit testing và không giải quyết mô hình phân phối.

## 5. currentTarget không phải dữ liệu giữ được vô thời hạn

Một callback async vẫn chỉ là một lần gọi listener; trình duyệt không chờ Promise của callback hoàn thành để giữ nguyên ngữ cảnh sự kiện. Sau khi lượt phân phối kết thúc, currentTarget trở về null. Nếu cần dữ liệu về nơi nghe, chụp nó trong phần đồng bộ của callback. [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

Ví dụ sau giả định `saveButton` là một button đã được chọn trong trang. Khoảng chờ chỉ minh họa thời điểm, không gửi dữ liệu:

```js
saveButton.addEventListener("click", async (event) => {
  const button = event.currentTarget;
  if (!(button instanceof HTMLButtonElement)) return;

  const labelAtClick = button.textContent;
  const lessonIdAtClick = button.dataset.lessonId;
  const pathNamesAtClick = event.composedPath().map((item) => {
    if (item instanceof Element) return item.localName;
    if (item === document) return "document";
    if (item === window) return "window";
    return "other";
  });

  await new Promise((resolve) => setTimeout(resolve, 0));
  // Dùng giá trị đã lấy, không đọc event.currentTarget để tìm nút nữa.
  console.log({ lessonIdAtClick, labelAtClick, pathNamesAtClick });
  if (!button.isConnected) return;
  button.dataset.lastObservedLesson = lessonIdAtClick ?? "";
});
```

Có hai dạng “chụp” cần phân biệt:

- `const button = event.currentTarget` giữ tham chiếu đối tượng. Nó không đóng băng DOM, không đảm bảo nút còn gắn trong trang hoặc còn thuộc view ban đầu sau khi chờ.
- `const lessonId = button.dataset.lessonId` lấy chuỗi tại thời điểm đó. Nếu một callback khác đổi thuộc tính sau này, biến chuỗi đã lấy không tự đổi theo.

`isConnected` trong đoạn nhỏ chỉ kiểm tra nút còn nối với document. Trong ứng dụng có tác vụ bất đồng bộ thật, còn phải kiểm tra phiên view và kết quả đến muộn; một nút vẫn connected có thể đã được tái sử dụng cho bài khác. Khi ấy lưu mã bài, mã lượt hoặc signal theo hợp đồng của thành phần, thay vì xem tham chiếu DOM là toàn bộ trạng thái nghiệp vụ.

Không đặt quy tắc “cứ có await là currentTarget nhất định đã null tại mọi thời điểm”. Điều chắc chắn cần dựa vào là vòng đời dispatch, không phải từ khóa trong mã. Giải pháp bền là không trông chờ các trường phân phối còn mang ngữ cảnh cũ sau khi chờ.

Tương tự, khi muốn ghi path, gọi composedPath trong listener rồi chuyển ngay thành dữ liệu cần giữ. Mảng chứa Node vẫn giữ tham chiếu đến các đối tượng; nếu chỉ cần nhật ký, chuỗi tên đã chụp thường đủ, tránh giữ cả một cây giao diện không cần thiết.

## 6. composedPath là đường sự kiện nhìn thấy, không phải parentElement lặp lại

Trong ví dụ đầu, đi ngược qua cha có vẻ cho kết quả gần giống path. Sự giống nhau đó không phải một hợp đồng dùng được cho mọi cây. ShadowRoot, host và slot làm mô hình đường sự kiện khác với chuỗi `parentElement` đơn giản.

`composedPath()` trả về các EventTarget trên đường được quan sát, có thể gồm ShadowRoot, Document và Window. Từ listener bên ngoài một shadow root đóng, các node nội bộ của root đóng không được lộ trong mảng. Vì vậy không dùng `path.map(node => node.matches(selector))` mà thiếu kiểm tra kiểu. [MDN: Event.composedPath()](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath)

Mẫu ghi chẩn đoán phù hợp là chuyển từng loại đối tượng về tên như `nameOf()` của demo, không cố ép toàn bộ thành HTMLElement. Đừng dùng thuộc tính `event.path` không chuẩn hoặc duyệt ngược bằng các thuộc tính cũ để thay phương thức chuẩn.

Cũng đừng xem path là bản sao dữ liệu DOM: các phần tử trong mảng là tham chiếu. Đường phân phối được xây dựng cho lượt sự kiện; còn trạng thái hiện tại của các Node có thể đã thay đổi bởi callback. Nếu một handler tháo target khỏi DOM, việc kiểm tra `contains()` sau đó trả lời quan hệ hiện tại, không phải chứng nhận lịch sử đường đi.

Sau lượt phân phối, path nội bộ được dọn; gọi composedPath lúc đó trả mảng rỗng. Hãy gọi trong listener nếu cần chụp. Đường và đích được thuật toán DOM quản lý, không phải các thuộc tính để ứng dụng tự sửa nhằm “chuyển” sự kiện sang nơi khác. [WHATWG DOM: Dispatching events](https://dom.spec.whatwg.org/#concept-event-dispatch)

Một sự kiện mới được phát tại node khác là một lượt khác, không phải cách sửa target của lượt hiện tại.

## 7. Shadow DOM: cùng một sự kiện có thể lộ đích khác nhau

Giả sử trong một host có shadow root chứa button và span. Listener bên trong thấy đích nội bộ của thao tác; listener bên ngoài có thể thấy host như đích đã được điều chỉnh. Cơ chế này thường được gọi là **retargeting**. Vì vậy khi viết logger dùng chung, phải ghi cả vị trí listener thay vì chỉ ghi một trường target rồi coi đó là nguồn tuyệt đối. [WHATWG DOM: Event dispatch và retargeting](https://dom.spec.whatwg.org/#concept-event-dispatch)

Hai lựa chọn cần tách biệt:

- `bubbles`: có cho giai đoạn bubble lên các tổ tiên hay không.
- `composed`: có cho sự kiện khởi phát trong shadow tree vượt ranh giới shadow hay không.

Một sự kiện có composed không đồng nghĩa là có bubbles. Khi phân tích capture hoặc host, còn có quy tắc riêng; không rút gọn thành “bubbles false thì không ai bên ngoài nhận được”. Với sự kiện tùy chỉnh cần bubble ra vùng chứa ngoài, thường phải chủ động chọn cả hai theo hợp đồng. [MDN: Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed)

Không dùng chế độ `open` hay `closed` của shadow root để dự đoán target phía ngoài sẽ là button nội bộ. Ngay cả open root, listener ở vùng ngoài vẫn có thể đọc target là host. Khác biệt quan trọng để quan sát trong bài là mức chi tiết của composedPath tại vị trí ngoài.

## 8. Ví dụ hoàn chỉnh độc lập: so sánh đường nhìn từ trong và ngoài shadow root

Tạo một file HTML khác bằng mã sau. Hai host có nút giống nhau; một root open, một root closed. Mọi phần tử đều do đoạn mã tạo, không có tài nguyên bên ngoài. Trình duyệt cần hỗ trợ Shadow DOM.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vị trí quan sát và ranh giới shadow</title>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 60rem; margin: 2rem auto; padding: 1rem; }
    #stage > div { padding: 1rem; border: 1px solid #777; margin-block: .7rem; }
    pre { background: #f2f2f2; white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; }
    button { font: inherit; padding: .6rem; }
  </style>
</head>
<body>
  <h1>Quan sát sự kiện qua Shadow DOM</h1>
  <p>Bấm từng nút, đọc dòng “trong” và “ngoài” của cùng lượt.</p>
  <section id="stage" aria-label="Hai thành phần thử nghiệm">
    <div id="open-host"></div>
    <div id="closed-host"></div>
  </section>
  <button id="clear" type="button">Xóa nhật ký</button>
  <pre id="log" aria-label="Nhật ký sự kiện shadow"></pre>
  <script>
    "use strict";
    const stage = document.querySelector("#stage");
    const log = document.querySelector("#log");
    const rows = [];

    function nameOf(value) {
      if (value === window) return "window";
      if (value === document) return "document";
      if (value instanceof ShadowRoot) return "#shadow-root(" + value.mode + ")";
      if (value instanceof Element) {
        return value.localName + (value.id ? "#" + value.id : "");
      }
      return String(value);
    }

    function write(where, event) {
      const row = where +
        " | target=" + nameOf(event.target) +
        " | currentTarget=" + nameOf(event.currentTarget) +
        "\n  path=" + event.composedPath().map(nameOf).join(" -> ");
      rows.push(row);
      if (rows.length > 20) rows.shift();
      log.textContent = rows.join("\n");
    }

    for (const mode of ["open", "closed"]) {
      const host = document.querySelector("#" + mode + "-host");
      const root = host.attachShadow({ mode });
      const style = document.createElement("style");
      style.textContent = "button { font: inherit; padding: .8rem; } span { padding: .2rem; }";
      const button = document.createElement("button");
      button.type = "button";
      button.id = mode + "-button";
      const label = document.createElement("span");
      label.id = mode + "-label";
      label.textContent = "Nút trong root " + mode;
      button.append(label);
      root.append(style, button);
      button.addEventListener("click", (event) => write("trong/" + mode, event));
    }

    stage.addEventListener("click", (event) => write("ngoài/stage", event));
    document.querySelector("#clear").addEventListener("click", () => {
      rows.length = 0;
      log.textContent = "";
    });
  </script>
</body>
</html>
```

Bấm phần chữ của nút open. Dòng trong có currentTarget là `button#open-button`; target có thể là span nhãn. Dòng ngoài có currentTarget là `section#stage`, còn target là `div#open-host`. Path ngoài vẫn cho thấy các node nội bộ của open root trong ví dụ này.

Bấm phần chữ của nút closed. Dòng ngoài đọc target là `div#closed-host`; path ngoài không lộ span, button và ShadowRoot đóng. Dòng trong vẫn ghi được những đối tượng nội bộ thuộc vị trí của mình. Không hiểu nhầm điều này thành “sự kiện không ra ngoài”: việc dòng ngoài xuất hiện đã chứng minh listener ngoài nhận được lượt ấy.

Khi bấm phần đệm của host mà không bấm nút nội bộ, chỉ dòng ngoài được thêm; đây là đầu vào khác. Dùng nhật ký để biết thực tế thay vì luôn mong hai dòng. Nếu kích hoạt nút bằng bàn phím, target nội bộ có thể là button thay vì span nhưng retargeting bên ngoài vẫn có ý nghĩa.

Ví dụ cố ý giữ listener theo vị trí. Nó không dùng `composedPath()[0]` làm hợp đồng truy cập nút riêng của thành phần. Một root đóng cũng không phải một cơ chế bảo mật cho dữ liệu; bài chỉ minh họa mức quan sát đường sự kiện của API.

## 9. Khi cần giao tiếp thành phần, dùng hợp đồng thay vì dò chi tiết nội bộ

Nếu bên ngoài cần biết bài nào được chọn, nên cho thành phần phát sự kiện có ý nghĩa thay vì buộc cha tìm button hoặc span trong shadow tree. Đoạn sau nằm trong mã của một thành phần, nơi đã có `host` là Element đại diện và `lessonId` là mã bài đã được kiểm tra:

```js
host.dispatchEvent(new CustomEvent("lesson-selected", {
  detail: { lessonId },
  bubbles: true,
  composed: true
}));
```

Cha đăng ký nghe tên sự kiện và đọc `detail.lessonId` theo hợp đồng của ứng dụng. Target trong cách phát này là host vì ta chủ động dispatch tại host; không cần đi ngược từ span. Nếu phát bên trong shadow tree thay vì trên host, composed quyết định việc vượt ranh giới. Chọn cấu hình theo nơi phát thực tế, không thêm cờ theo thói quen rồi xem hai trường hợp giống hệt nhau.

Đây chỉ là gợi ý thiết kế ranh giới. Trong một danh sách DOM đơn giản do cùng thành phần sở hữu, closest và kiểm tra phạm vi vẫn là lựa chọn rõ ràng. Đừng đưa Shadow DOM vào mọi ví dụ chỉ để thay một phép tìm nút đơn giản.

Khi dò path thật sự cần thiết, chẳng hạn một trình quan sát tương tác phục vụ gỡ lỗi, hãy xác định ranh giới được phép xét và kiểm tra kiểu từng đối tượng. Không giả định phần tử đầu luôn là Element hay luôn có mặt nội bộ gốc của mọi root đóng.

## 10. Dữ liệu nào nên ghi khi gỡ lỗi?

Một dòng log hữu ích cho bài này gồm loại sự kiện, tên vị trí listener, phase, tên target, tên currentTarget và các tên trong path tại lúc callback chạy. Chỉ ghi object Event vào console rồi mở rộng sau có thể làm người đọc diễn giải trạng thái muộn như trạng thái tại lúc gọi.

Lưu dữ liệu nguyên thủy thay vì phụ thuộc cách DevTools hiển thị:

```js
function describeForLog(event, position) {
  return {
    position,
    type: event.type,
    phase: event.eventPhase,
    targetName: event.target instanceof Element ? event.target.localName : "other",
    currentName: event.currentTarget instanceof Element
      ? event.currentTarget.localName
      : "other",
    visiblePathSize: event.composedPath().length
  };
}
```

Hàm này chỉ là bản tóm tắt; nó không dùng để định tuyến nghiệp vụ vì đã cố ý bỏ id và cấu trúc. Gọi trong listener. Nếu cần lưu trữ chẩn đoán thật, chỉ giữ những dữ liệu cần cho mục đích đó; không sao chép tùy tiện giá trị form hoặc văn bản riêng tư vào nhật ký.

Để đọc kết quả, luôn ghi rõ điều kiện thử: phát tại span hay button, listener trong hay ngoài root, sự kiện có bubble không, và đã gọi trong dispatch hay sau đó. Cùng một dòng `target=div` có thể là kết quả đúng của retargeting, không phải trình duyệt đã nhầm nút.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đọc `event.target.dataset.lessonId` rồi nhận undefined khi bấm chữ | Mã đặt trên button, đích là nhãn span; logic phụ thuộc trang trí | Dùng currentTarget khi nghe trực tiếp trên button; nếu nghe chung thì tìm button bằng closest và kiểm tra phạm vi |
| So sánh target với button rồi bỏ thao tác từ biểu tượng hoặc bàn phím | Đồng nhất đích quan sát với điều khiển nghiệp vụ; các cách kích hoạt không có cùng cấu trúc đích | Chọn phần tử theo vai trò, thử cả nút và con của nút; không chép dataset lên mọi nhãn |
| Đếm số phần tử của path như số callback đã chạy | Path có đối tượng không cài listener; phase và cách dừng còn quyết định việc gọi | Ghi trace ngay trong từng callback cần kiểm chứng, không suy số lượt từ độ dài path |
| Tìm nút từ currentTarget sau timer rồi gặp null | Event đã kết thúc dispatch, không giữ ngữ cảnh listener cho tác vụ đến muộn | Lấy tham chiếu và chuỗi cần dùng trước khi chờ; kiểm tra phiên view khi nhận kết quả |
| Gọi matches trên mọi mục của path rồi gặp TypeError | Mảng có thể chứa Document, Window hoặc ShadowRoot, không chỉ Element | Kiểm tra kiểu từng mục trước API dành cho Element; dùng hàm đặt tên khi chỉ cần log |
| Thấy host từ listener ngoài open root rồi kết luận thiếu composed | Retargeting và mức quan sát của path là hai vấn đề khác nhau | Ghi cả vị trí listener và path ngay trong callback; nếu listener ngoài đã chạy thì không sửa cờ chỉ vì target là host |
| Nút của widget con làm widget cha hành động | contains kiểm tra cấu trúc chứa hiện tại, chưa xác định chủ sở hữu nghiệp vụ | Gắn dấu vùng quản lý và yêu cầu vùng gần nút nhất chính là currentTarget; chỉ nhận hành động được định nghĩa |
| Sau khi tháo nút, path đã chụp và contains cho kết quả khác nhau | Một bên là dữ kiện của lượt phân phối, một bên hỏi cây DOM hiện tại | Phân biệt nhu cầu lịch sử và quyền xử lý hiện tại; dùng contains hiện tại để kiểm tra phạm vi trước khi ghi UI |

Quan hệ chứa ở hàng cuối có thể thay đổi ngay trong callback khác. Không suy từ một đường đã chụp rằng node vẫn còn thuộc view khi công việc muộn hoàn thành. [MDN: Node.contains()](https://developer.mozilla.org/en-US/docs/Web/API/Node/contains)

## Bài thực hành

Năm bài dưới đây độc lập. Mỗi bài dùng một bản demo hoặc fixture mới; các chuỗi và mã bài là dữ kiện học tập, không gọi mạng và không dùng dữ liệu riêng tư.

### Bài 1. So sánh hai đích trong cùng cây

**Đầu vào:** bản mới của demo đầu với ba listener gốc. Ca A phát click tại `label` như mã hiện có. Ca B trên một lần tải mới đổi riêng lệnh phát thành `mark.dispatchEvent(event)`, giữ nguyên cấu hình sự kiện.

**Yêu cầu đầu ra:** lập hai bảng ba hàng với target, currentTarget, phase. Nêu số lần accepted tăng và lý do listener button đổi phase giữa hai ca.

### Bài 2. Thêm tầng trang trí nhưng không đổi nghiệp vụ

**Đầu vào:** bản độc lập của demo đầu; nhãn span nay chứa một `strong#word` mang chữ “Đánh dấu đã học”. Chỉ button có `data-lesson-id="dom-01"`. Giữ listener chung ở panel.

**Yêu cầu đầu ra:** viết phần lựa chọn button trong handler, xử lý được lượt phát tại strong và lượt phát tại nền panel. Ca strong phải nhận dom-01 đúng một lần; ca nền không tăng đếm. Không dùng số lần parentElement cố định hoặc thêm dataset vào strong.

### Bài 3. Giữ dữ kiện trước khi dispatch kết thúc

**Đầu vào:** bản mới của demo đầu. Cần so sánh ngữ cảnh của listener thường trên panel với Event sau `label.dispatchEvent(event)`. Không thêm timer hay listener khác thay đổi DOM.

**Yêu cầu đầu ra:** lưu một record gồm tên target, tên currentTarget, mảng tên path ngay trong callback. Sau khi dispatch trả về, ghi record cùng giá trị currentTarget và path mới lấy từ Event. Giải thích vì sao record có dữ liệu còn lần đọc muộn không có path, không coi đó là lỗi trình duyệt.

### Bài 4. Đọc đúng hai vị trí trong Shadow DOM

**Đầu vào:** bản mới của demo shadow. Ca A bấm chính nhãn trong nút open, ca B bấm chính nhãn trong nút closed. Cả hai đều là click thật; chỉ phân tích ví dụ không có slot của bài này.

**Yêu cầu đầu ra:** lập bảng trong/ngoài cho mỗi ca, ghi target, currentTarget và sự hiện diện của span, button, ShadowRoot nội bộ trong path. Thêm ca bấm phần đệm host: dự đoán có bao nhiêu dòng log được thêm. Cuối cùng nêu một hợp đồng để cha nhận mã bài mà không tìm nút nội bộ.

### Bài 5. Tách quyền sở hữu giữa hai widget

**Đầu vào:** fixture mới trong cùng realm; script chạy sau phần HTML. Hai vùng bên dưới đều đăng ký cùng handler click. `onActionsClick` và `findOwnedButton` ở phần 4 là mã xuất phát, được phép chỉnh để thu thập kết quả thay console.

```html
<section id="outer" data-actions-root>
  <button id="own" type="button" data-action="mark" data-lesson-id="a">
    <span id="own-label">Bài a</span>
  </button>
  <section id="inner" data-actions-root>
    <button id="child" type="button" data-action="mark" data-lesson-id="b">
      <span id="child-label">Bài b</span>
    </button>
  </section>
</section>
```

**Yêu cầu đầu ra:** ghi mỗi hành động được nhận dưới dạng `rootId:lessonId` vào một mảng. Với fixture mới cho từng ca, phát click bubble vào nhãn bài a, nhãn bài b, nền outer, và một nút có action lạ được thêm trong inner. Kết quả phải lần lượt là `["outer:a"]`, `["inner:b"]`, `[]`, `[]`; không dùng stopPropagation để ép widget cha im lặng. Giải thích vì sao contains vẫn true tại outer khi bấm bài b mà outer không được nhận hành động đó.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án 1

| Ca | Listener | target | currentTarget | phase |
| --- | --- | --- | --- | --- |
| A: span | panel capture | span#mark-label | section#panel | 1 |
| A: span | button thường | span#mark-label | button#mark | 3 |
| A: span | panel thường | span#mark-label | section#panel | 3 |
| B: button | panel capture | button#mark | section#panel | 1 |
| B: button | button thường | button#mark | button#mark | 2 |
| B: button | panel thường | button#mark | section#panel | 3 |

Mỗi ca tăng accepted một lần vì chỉ handler thường của panel cập nhật nghiệp vụ. Button là tổ tiên trong A nhưng là đích trong B; currentTarget của panel không đổi vì listener vẫn cài tại panel.

### Đáp án 2

Trong callback thường của panel, giữ lệnh trace rồi thay toàn bộ phần chọn nút và cập nhật nghiệp vụ bằng đoạn sau. Không giữ thêm bản tăng đếm cũ, nếu không sẽ đếm hai lần:

```js
const root = event.currentTarget;
const start = event.target;
if (!(root instanceof Element) || !(start instanceof Element)) return;
const button = start.closest("button[data-lesson-id]");
if (!button || !root.contains(button) || button.disabled) return;
accepted += 1;
result.textContent = "Lượt " + accepted + ": đã nhận bài " + button.dataset.lessonId;
```

Strong bắt đầu tìm từ chính nó rồi đi lên span và button, nên không cần biết có mấy tầng. Tại nền panel, closest không tìm thấy nút phù hợp trong fixture; handler trả về mà không đọc dataset. Đây là chính sách một vùng của demo; widget lồng nhau cần điều kiện ở bài 5.

### Đáp án 3

Trong cùng script của demo, khai báo `let record = null;`. Thêm listener dưới đây trước khi bấm nút thử; trong handler simulate ghi record sau lệnh dispatch. Dùng một lượt phát cho một lần đối chiếu:

```js
panel.addEventListener("click", (event) => {
  record = {
    targetName: nameOf(event.target),
    currentName: nameOf(event.currentTarget),
    pathNames: event.composedPath().map(nameOf)
  };
});
```

Record có targetName là span#mark-label, currentName là section#panel và pathNames chứa các tên đường trong lượt. Sau dispatch, currentTarget trên Event là null, composedPath mới gọi là mảng rỗng. Record giữ chuỗi và mảng chuỗi riêng nên vẫn đọc được; nó không giữ quyền dispatch hoặc ảnh chụp trạng thái DOM đầy đủ. Có thêm listener này cũng không làm accepted tăng thêm vì callback mới không sửa nghiệp vụ.

### Đáp án 4

| Ca / vị trí | target | currentTarget | Chi tiết nội bộ trong path |
| --- | --- | --- | --- |
| Open / trong | span#open-label | button#open-button | Có span, button và ShadowRoot open |
| Open / ngoài | div#open-host | section#stage | Vẫn có ba đối tượng nội bộ trên |
| Closed / trong | span#closed-label | button#closed-button | Có span, button và ShadowRoot closed tại vị trí này |
| Closed / ngoài | div#closed-host | section#stage | Không có ba đối tượng nội bộ đó |

Mỗi click nhãn thêm hai dòng log trong ví dụ. Click vào phần đệm host chỉ thêm một dòng ngoài vì đường không đi qua button. Nếu dùng bàn phím thì đích nội bộ có thể là button; đó là ca khác, không làm bảng dành cho click nhãn trở thành sai.

Để báo mã bài, cho thành phần phát sự kiện lesson-selected với detail đã kiểm tra theo phần 9. Khi phát trên host, cha không cần dò một nút trong root đóng; nếu chọn phát trong shadow tree thì phải quyết định composed và bubbles theo hợp đồng vị trí nhận.

### Đáp án 5

Mã sau dùng cùng fixture và đăng ký sau khi nó đã có trong DOM. Hàm trợ giúp findOwnedButton là phần 4, không đổi selector của nó:

```js
const received = [];

function collectAction(event) {
  const button = findOwnedButton(event);
  if (!button) return;
  const root = event.currentTarget;
  if (button.closest("[data-actions-root]") !== root) return;
  if (button.dataset.action !== "mark" && button.dataset.action !== "review") return;
  received.push(root.id + ":" + button.dataset.lessonId);
}

document.querySelector("#outer").addEventListener("click", collectAction);
document.querySelector("#inner").addEventListener("click", collectAction);
```

Tại nhãn bài a chỉ outer được nhận, nên mảng có outer:a. Tại bài b cả inner lẫn outer có thể chạy callback, nhưng chủ sở hữu gần button là inner: chỉ inner ghi inner:b. Nền không cho button, action lạ bị loại theo hợp đồng. Kiểm tra contains ở outer vẫn true với button b vì cây DOM có chứa nó, nhưng điều đó không biến outer thành chủ nghiệp vụ gần nhất. Không cần chặn propagation và không làm mất tín hiệu quan sát của thành phần khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một click có target giữ nguyên trong cây DOM thường nhưng currentTarget khác nhau giữa các callback?
2. Tại sao đăng ký listener trực tiếp trên button không bảo đảm target cũng là button?
3. Path có Window và Document thì có thể gọi closest hoặc matches trên mọi mục không? Bạn cần phân biệt kiểu gì?
4. Vì sao nhìn thấy target là host ở ngoài một root open không chứng minh sự kiện bị thiếu composed?
5. Sau tác vụ chờ, giữ tham chiếu button khác gì giữ chuỗi lessonId? isConnected đã đủ để nhận kết quả cho một bài chưa?
6. Một handler tháo node trước callback khác: vì sao dữ liệu path đã chụp và contains hiện tại có thể không khớp? Ứng dụng nên hỏi câu nào trước khi chọn phép kiểm tra?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Target là đích được thuật toán cho vị trí quan sát thấy; trong cây thường của ví dụ nó vẫn là node khởi phát. CurrentTarget chỉ đối tượng có listener đang được gọi nên đổi theo vị trí callback. Không xem lời giải này là quy tắc target bất biến qua mọi ranh giới shadow.
2. Bấm vào nhãn con có thể phát tại nhãn rồi đi lên button. CurrentTarget mới xác định button đã cài callback; lựa chọn phần tử nghiệp vụ cần tôn trọng cấu trúc sự kiện đó.
3. Không. Hai đối tượng ấy không phải Element; kiểm tra kiểu trước API của Element. Khi chỉ cần trace, chuyển từng loại thành tên, không dùng path như một mảng HTMLElement thuần nhất.
4. Retargeting có thể cho listener ngoài thấy host kể cả root open. Composed nói về việc vượt ranh giới; open/closed ảnh hưởng chi tiết quan sát, không phải lời hứa target ngoài là button nội bộ.
5. Tham chiếu vẫn trỏ cùng object nhưng nội dung, mã bài và quyền sở hữu của object có thể đã đổi. Chuỗi đã lấy là dữ kiện thời điểm trước; isConnected chỉ nói còn nối cây. Còn phải kiểm tra mã lượt hoặc phiên thích hợp trước khi nhận kết quả đến muộn.
6. Path đã chụp mô tả đường lượt phân phối tại thời điểm quan sát, còn contains hỏi quan hệ cây hiện tại. Trước hết xác định đang cần giải thích lịch sử hay quyết định còn quyền cập nhật view; không dùng bằng chứng lịch sử thay phép kiểm tra vòng đời hiện tại.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ loại sự kiện, nơi phát và vị trí listener trong mỗi ca đối chiếu.
- [ ] Thử click nhãn con và trực tiếp nút; lấy đúng mã bài, không dựa vào số tầng parent.
- [ ] Đối chiếu phase của listener button khi nó là tổ tiên và khi chính nó là target.
- [ ] Callback nghe chung kiểm tra kiểu, nút không tồn tại, trạng thái disabled và phạm vi chứa.
- [ ] Widget lồng nhau kiểm tra chủ sở hữu gần nhất; không nhận hành động của widget con.
- [ ] Chỉ xử lý các nhãn action được định nghĩa, không gọi tên hàm tùy ý lấy từ DOM.
- [ ] Snapshot log được tạo trong callback, không đọc currentTarget hoặc path muộn như ngữ cảnh cũ.
- [ ] Chỉ giữ dữ liệu cần thiết; không ghi giá trị biểu mẫu riêng tư vào trace.
- [ ] Kiểm tra path có đối tượng ngoài Element; hàm ghi tên không ném lỗi vì loại đối tượng đó.
- [ ] So sánh listener trong/ngoài với open và closed root; không đòi path ngoài closed lộ chi tiết nội bộ.
- [ ] Kích hoạt bằng bàn phím vẫn chọn đúng button; phép thử tổng hợp không thay cho phép thử tương tác thật.
- [ ] Tác vụ đến muộn kiểm tra phiên và mã dữ liệu, không chỉ isConnected hoặc Event còn được tham chiếu.

## 11. Kết luận: chọn đối tượng theo trách nhiệm của mã

Khi callback cần điều khiển chính đối tượng đã cài listener, bắt đầu bằng currentTarget. Khi listener dùng chung cần nhận diện điều khiển bên dưới, bắt đầu bằng target, tìm phần tử nghiệp vụ và kiểm tra vùng sở hữu. Khi cần hiểu ranh giới và đường phân phối, đọc composedPath ngay trong listener, theo vị trí quan sát.

Không có một thuộc tính nào trong ba cái thay thế toàn bộ hai cái còn lại. Giữ riêng ba câu hỏi sẽ giúp cùng đoạn xử lý hoạt động đúng với nhãn con, kích hoạt bàn phím, thành phần lồng nhau và vòng đời bất đồng bộ mà không phụ thuộc cấu trúc trang trí tình cờ.

## Tài liệu tham khảo

- [WHATWG DOM: Event](https://dom.spec.whatwg.org/#interface-event) và [Dispatching events](https://dom.spec.whatwg.org/#concept-event-dispatch): đối chiếu thuật toán đường sự kiện, currentTarget, retargeting và dọn trạng thái khi kết thúc phân phối.
- [MDN: Event.target](https://developer.mozilla.org/en-US/docs/Web/API/Event/target): tra kiểu EventTarget và phân biệt đích với vị trí listener.
- [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget): tra đối tượng đang nhận callback và phạm vi thời gian của giá trị.
- [MDN: Event.composedPath()](https://developer.mozilla.org/en-US/docs/Web/API/Event/composedPath): tra mảng đường sự kiện và ví dụ open/closed shadow root.
- [MDN: Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed): tra lựa chọn vượt ranh giới shadow; đọc riêng với bubbles.
- [MDN: Element.closest()](https://developer.mozilla.org/en-US/docs/Web/API/Element/closest): tra việc xét chính phần tử và các cha theo selector.
- [MDN: Node.contains()](https://developer.mozilla.org/en-US/docs/Web/API/Node/contains): tra quan hệ chứa ở cây DOM hiện tại.
