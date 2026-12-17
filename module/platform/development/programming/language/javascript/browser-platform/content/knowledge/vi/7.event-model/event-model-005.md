# Ngăn hành vi mặc định với preventDefault

> **Trọng tâm bài học:** Nhận diện hành vi mặc định cần thay thế và dùng `preventDefault()` tại đúng sự kiện, đúng thời điểm. **Nguyên tắc cốt lõi:** Cờ hủy chỉ giải quyết hợp đồng của lượt sự kiện; tác vụ thay thế, dữ liệu nhập, phản hồi cho người dùng và cleanup vẫn cần một bên chịu trách nhiệm riêng.

## Mục tiêu học tập

- Phân biệt khả năng hủy, trạng thái đã hủy và giá trị trả về của phương thức.
- Dự đoán `defaultPrevented` trong listener thường, listener passive và các giai đoạn truyền.
- Chọn `submit` để xử lý ý định gửi form qua chuột, bàn phím và `requestSubmit()`.
- Thiết kế đường xử lý thay thế hủy đồng bộ trước khi chờ, chụp đúng dữ liệu của lượt gửi.
- Kiểm chứng riêng việc không điều hướng, listener quan sát còn chạy và kết quả nghiệp vụ đúng.
- Xử lý trạng thái bận, dữ liệu toàn khoảng trắng và kết thúc thành phần mà không để tác vụ cũ cập nhật UI.

Một biểu mẫu có thể gửi dữ liệu và chuyển trang mà không cần JavaScript. Một liên kết có thể mở địa chỉ đích. Khi ứng dụng muốn thay một hành vi sẵn có bằng cách xử lý riêng, việc đăng ký listener chưa đủ: listener chạy và hành vi của trình duyệt vẫn có thể tiếp tục.

`event.preventDefault()` là lời yêu cầu hủy phần hành vi mà hợp đồng của sự kiện cho phép hủy. Nó không có nghĩa “dừng mọi thứ xảy ra sau cú bấm”. Viết đúng đòi hỏi xác định **đang hủy hành vi nào, tại sự kiện nào và ứng dụng sẽ làm gì thay thế**.

Bài này tập trung vào JavaScript trong trình duyệt, đặc biệt là biểu mẫu, liên kết và cách phối hợp các listener. Bạn cần biết `addEventListener()`, đối tượng `Event`, capture/bubble và cú pháp hàm. Ví dụ không gọi API, không gửi thông điệp ra ngoài và chỉ sử dụng dữ liệu học tập giả.

## 1. Một sự kiện, nhiều loại công việc khác nhau

Xét một form tìm bài học. Một lần kích hoạt gửi có thể liên quan đến:

- Mã JavaScript trong listener của ứng dụng.
- Các listener khác phục vụ nhật ký hoặc thành phần bao ngoài.
- Thuật toán gửi biểu mẫu của trình duyệt.
- Tác vụ do ứng dụng tự tạo, chẳng hạn một timer hoặc một yêu cầu Fetch.

Những việc này không dùng chung một nút “hủy”. `preventDefault()` không gỡ listener, không hủy timer, không làm một Promise dừng và không thu hồi yêu cầu mạng đã được ứng dụng gửi.

| Bạn muốn thay đổi điều gì? | Cơ chế nên xem xét |
| --- | --- |
| Không cho lượt submit hiện tại tiếp tục cách gửi mặc định | Hủy sự kiện `submit` bằng `preventDefault()` |
| Không truyền sự kiện tới các đối tượng tiếp theo trên đường phân phối | `stopPropagation()` theo đúng thiết kế thành phần |
| Không gọi các listener tiếp theo của cùng lượt phân phối tại vị trí hiện tại | `stopImmediatePropagation()` |
| Kết thúc yêu cầu Fetch do ứng dụng sở hữu | `AbortController` và kiểm tra quyền nhận kết quả |
| Không cho người dùng dùng một nút đang không khả dụng | Thuộc tính `disabled`, kèm lý do trên giao diện |
| Không cho sửa một ô nhưng vẫn cho đọc/chọn nội dung khi loại ô hỗ trợ | Thuộc tính `readonly` |
| Chặn một form có giá trị không thỏa điều kiện HTML | Ràng buộc như `required`, `min`, `max` và loại input phù hợp |

Đừng dùng hủy sự kiện để vá một cấu trúc HTML sai. Chẳng hạn, nút “Xem gợi ý” đặt trong form nhưng không nhằm gửi nên có `type="button"`, thay vì để nó thành nút gửi rồi tìm cách hủy cú bấm. [MDN: phần tử button](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button)

Một nguyên tắc thiết kế hữu ích là bắt đầu từ hành vi vốn có. Chỉ thay nó khi bạn có một đường xử lý khác hoàn chỉnh, quan sát được và sử dụng được bằng bàn phím.

## 2. Đọc đúng hợp đồng hủy

### cancelable là khả năng, không phải kết quả

`event.cancelable` cho biết sự kiện được tạo với khả năng hủy hay không. Bạn không biến một sự kiện không thể hủy thành có thể hủy bằng cách gọi phương thức nhiều lần. Với sự kiện tự tạo, giá trị mặc định của `cancelable` là `false`; phải chọn rõ `true` khi thiết kế một tín hiệu cho phép bên nghe phản đối. [MDN: cancelable](https://developer.mozilla.org/en-US/docs/Web/API/Event/cancelable)

Không nên viết một bảng quy tắc chỉ dựa vào tên rồi áp dụng cho mọi event object. Ví dụ `new Event("submit")` là một object do mã tạo, không có cùng tập tùy chọn với sự kiện `submit` mà trình duyệt phát trong thuật toán gửi form.

### defaultPrevented là trạng thái đã được đánh dấu hủy

Sau một lần hủy có hiệu lực, `event.defaultPrevented` trả về `true`. Đây là thuộc tính chỉ đọc. `preventDefault()` trả về `undefined`, không trả về boolean để báo thành công. Khi cần quan sát kết quả, đọc `defaultPrevented`, không kiểm tra giá trị trả về của phương thức. [MDN: defaultPrevented](https://developer.mozilla.org/en-US/docs/Web/API/Event/defaultPrevented), [MDN: preventDefault](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

```js
const signal = new Event("lesson:before-open", { cancelable: true });
console.log(signal.cancelable, signal.defaultPrevented); // true false

const result = signal.preventDefault();
console.log(result); // undefined
console.log(signal.defaultPrevented); // true
```

Đánh dấu hủy trên một object tự tạo không tự mở, đóng hay điều hướng bất cứ thứ gì. Bên phát phải có hợp đồng đọc kết quả đó. Tương tự, một giá trị `defaultPrevented=true` không phải giấy xác nhận rằng ứng dụng đã lưu dữ liệu hoặc đã hoàn thành công việc thay thế.

### Listener passive không được hủy

Trong listener đăng ký với `{ passive: true }`, gọi `preventDefault()` không đặt cờ hủy. Trình duyệt có thể cảnh báo trong console. Kiểm tra `cancelable` thôi chưa đủ để biết listener hiện tại có quyền hủy: event có thể cancelable nhưng callback vẫn là passive.

Passive giúp trình duyệt xử lý các tương tác như cuộn mà không phải chờ khả năng bị callback chặn. Khi thật sự cần hủy một tương tác cuộn, khai báo `{ passive: false }` ở đúng vùng cần xử lý và giữ callback ngắn. Không giả định tùy chọn mặc định luôn giống nhau cho mọi loại sự kiện, target và trình duyệt. Không đặt listener hủy cuộn trên cả trang chỉ để thuận tiện. [MDN: addEventListener, passive listeners](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#using_passive_listeners)

Bảng sau giả sử event ban đầu chưa bị hủy và không có listener khác can thiệp:

| cancelable | Listener gọi phương thức | defaultPrevented sau lời gọi |
| --- | --- | --- |
| `false` | Không passive | `false` |
| `true` | Không passive | `true` |
| `true` | Passive | `false` |

Nếu một listener trước đó đã hủy, giá trị có thể đã là `true` ngay lúc callback của bạn bắt đầu. Lời gọi từ listener passive không “bỏ hủy” kết quả đó. Không có phương thức `allowDefault()` để hoàn tác cờ hủy. Hợp đồng cờ này được quy định trong [WHATWG DOM: preventDefault](https://dom.spec.whatwg.org/#dom-event-preventdefault).

## 3. Hủy hành vi không dừng đường truyền

Giả sử listener `submit` trên form gọi `preventDefault()`. Một listener bubble trên phần tử bao ngoài vẫn có thể nhận cùng sự kiện và thấy `defaultPrevented=true`. Điều này hữu ích: thành phần bao ngoài quan sát được yêu cầu đã được xử lý, không cần ngăn nó nhận tín hiệu.

Ngược lại, một listener chỉ gọi `stopPropagation()` không vì thế hủy hành vi mặc định. Đừng chọn phương thức theo ý nghĩa mơ hồ “chặn event”. Hãy chọn theo phần hợp đồng cần tác động. [MDN: preventDefault](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

`defaultPrevented` cũng có thể phục vụ một quy ước phối hợp:

```js
function handleOwnedAction(event) {
  if (event.defaultPrevented) return;
  if (!event.cancelable) return;

  event.preventDefault();
  // Từ đây, thành phần này thực hiện đường xử lý đã nhận trách nhiệm.
}
```

Đây là **quy ước của các thành phần cùng thiết kế**, không phải khóa sở hữu tự động của nền tảng. Một listener khác vẫn có thể tự chạy công việc bất kể cờ hủy. Nếu hai thành phần đều tạo yêu cầu hoặc cập nhật trạng thái, phải thống nhất nơi điều phối; không trông chờ chỉ một cờ giải quyết xung đột.

Thời điểm đọc cũng quan trọng. Listener capture của phần tử bao ngoài có thể thấy `false`, trong khi listener bubble của cùng phần tử thấy `true` vì listener tại form đã hủy ở giữa. Giá trị là ảnh chụp của **lúc đang đọc**, không phải tiên đoán các listener còn chưa chạy.

## 4. Chọn submit thay vì chỉ chọn click của nút

Một form không chỉ được gửi bằng chuột. Nó có thể đi qua cơ chế gửi ngầm, chẳng hạn Enter trong một trường phù hợp, hoặc qua `requestSubmit()` từ mã. Lắng nghe `submit` tại form thể hiện ý định nghiệp vụ tốt hơn lắng nghe duy nhất `click` của một nút gửi. `SubmitEvent.submitter` giúp biết nút nào khởi phát khi thông tin đó tồn tại; hãy có nhánh cho `null`. [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event), [MDN: submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter)

Luồng khái niệm khi gửi qua đường thông thường là:

1. Trình duyệt xét các ràng buộc nhập liệu nếu không có lựa chọn bỏ qua validation.
2. Nếu không hợp lệ, không đi tới `submit` theo đường này.
3. Nếu hợp lệ, phát `submit` có thể hủy tại form.
4. Nếu bị hủy, không tiếp tục thuật toán gửi mặc định của lượt đó.
5. Nếu không bị hủy, tiếp tục cách gửi được cấu hình cho form và nút gửi.

Vì vậy, `preventDefault()` trong listener `submit` không có nghĩa là “tắt validation HTML”. Việc đó là một lựa chọn khác, qua `novalidate` hoặc `formnovalidate`. Không thêm những thuộc tính này nếu không chủ động thay thế toàn bộ trải nghiệm báo lỗi. [WHATWG HTML: thuật toán gửi form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)

Cũng phân biệt hai API:

| API | Quan hệ với listener submit |
| --- | --- |
| `form.requestSubmit(button)` | Yêu cầu gửi qua đường có kiểm tra hợp lệ và `submit`; button phải là nút gửi thuộc form |
| `form.submit()` | Gửi trực tiếp, không phát `submit` và không chạy constraint validation theo cách trên |

Không dùng `submit()` để “thử xem listener hủy có chạy không”: bạn đã chọn đường không phát sự kiện đó. Nếu cần kiểm thử tương tác gửi có kiểm tra hợp lệ, dùng thao tác người dùng hoặc `requestSubmit()`. [MDN: requestSubmit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit), [MDN: submit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit)

Sơ đồ sau mô tả đường gửi của **form mẫu có JavaScript hoạt động**, không đặt thuộc tính thay thế validation. Nó cố ý tách việc hủy khỏi việc tìm kiếm; các listener quan sát vẫn được gọi theo quy tắc truyền sự kiện:

```mermaid
flowchart TD
    A["Kích hoạt nút gửi, gửi ngầm hoặc requestSubmit"] --> B{"Ràng buộc HTML hợp lệ?"}
    B -->|Không| C["Báo lỗi nhập, không phát submit theo đường này"]
    B -->|Có| D["Phát submit có thể hủy tại form"]
    D --> E["Listener nhận trách nhiệm và hủy đồng bộ"]
    E --> F["Listener ngoài vẫn quan sát cờ hủy"]
    F --> G["Thuật toán gửi mặc định không tiếp tục"]
    E --> H{"Chưa kết thúc, không bận và từ khóa có nghĩa?"}
    H -->|Không| I["Không tạo lượt tìm; giữ hoặc báo trạng thái"]
    H -->|Có| J["Chụp từ khóa rồi xếp công việc riêng"]
    J --> K{"Lượt còn quyền cập nhật khi hoàn tất?"}
    K -->|Có| L["Hiển thị kết quả và mở lại điều khiển"]
    K -->|Không| M["Bỏ cập nhật của lượt đã kết thúc"]
```

## 5. Ví dụ hoàn chỉnh: tìm bài học mà không điều hướng form

### Bài toán và phạm vi

Trang có ô tìm kiếm bắt buộc, nút gửi thật và một nút bên ngoài để gọi `requestSubmit()`. Ứng dụng nhận quyền xử lý khi có submit hợp lệ, hủy cách gửi mặc định và tạo một kết quả mô phỏng sau khoảng chờ. Listener ở vùng bao ngoài vẫn ghi nhận sự kiện.

Dữ liệu là ba bài cố định: DOM, Sự kiện và Biểu mẫu. Không có máy chủ tìm kiếm, không Fetch, không lưu trữ. Chỉ nhập từ khóa học tập, không nhập thông tin cá nhân. Timer `500` ms là độ trễ mô phỏng, không phải cam kết trình duyệt thực thi chính xác ở thời điểm đó.

Lưu toàn bộ mã thành một file HTML, phục vụ bằng máy chủ phát triển tĩnh bạn đang dùng rồi mở trang. Với JavaScript hoạt động bình thường, lượt gửi được chặn và không gửi form qua mạng. Trong HTML, `method="get"` và việc không đặt `action` giữ đường mặc định về chính URL tài liệu; nếu JavaScript không chạy hoặc bạn xóa listener hủy để thí nghiệm, trình duyệt có thể điều hướng tới URL đó với từ khóa trong query string. Demo không phải một form dùng cho dữ liệu nhạy cảm.

**Hợp đồng đầu vào và đầu ra:** Mỗi ca bắt đầu với từ khóa `DOM`, danh sách kết quả rỗng, trạng thái “Sẵn sàng.”, chưa có timer và nhật ký rỗng. Gửi hợp lệ phải hủy cách gửi mặc định ngay, ghi ba dòng capture/form/bubble, chỉ xếp một lượt tìm và sau khi lượt còn quyền hoàn tất thì hiển thị đúng các tên khớp. Kết quả là danh sách văn bản cùng trạng thái quan sát được, không phải lời hứa đã truy vấn một dịch vụ thật.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử preventDefault trên form</title>
  <style>
    body { max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
           font: 1rem/1.6 system-ui, sans-serif; }
    form, aside { padding: 1rem; border: 1px solid #64748b;
                  border-radius: .5rem; margin: 1rem 0; }
    input, button { font: inherit; padding: .4rem; }
    input { max-width: 100%; box-sizing: border-box; }
    button { margin: .3rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid #1d4ed8; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
          background: #f1f5f9; color: #0f172a; padding: .7rem; }
  </style>
</head>
<body>
  <h1>Tìm bài học: ai nhận trách nhiệm gửi?</h1>
  <p>Chỉ dùng từ khóa học tập giả. Kết quả được lọc ngay trong trang.</p>

  <section id="area" aria-label="Vùng thử biểu mẫu">
    <form id="lesson-form" method="get">
      <label for="query">Từ khóa bắt buộc</label><br>
      <input id="query" name="q" required maxlength="40"
             autocomplete="off" value="DOM">
      <button id="send" type="submit">Tìm bài</button>
    </form>
    <button id="request" type="button">Gửi bằng requestSubmit()</button>
    <button id="dispose" type="button">Kết thúc demo</button>
    <p id="status" role="status">Sẵn sàng.</p>
    <ul id="results" aria-label="Kết quả"></ul>
    <aside>
      <h2>Nhật ký submit gần đây</h2>
      <pre id="trace"></pre>
    </aside>
  </section>

  <script>
    "use strict";
    const area = document.querySelector("#area");
    const form = document.querySelector("#lesson-form");
    const query = document.querySelector("#query");
    const send = document.querySelector("#send");
    const request = document.querySelector("#request");
    const disposeButton = document.querySelector("#dispose");
    const status = document.querySelector("#status");
    const results = document.querySelector("#results");
    const trace = document.querySelector("#trace");
    const listeners = new AbortController();
    const entries = ["DOM", "Sự kiện", "Biểu mẫu"];
    const lines = [];
    let timer = null;
    let busy = false;
    let disposed = false;
    let generation = 0;

    function log(message) {
      lines.push(message);
      if (lines.length > 12) lines.shift();
      trace.textContent = lines.join("\n");
    }

    function render(values) {
      results.replaceChildren();
      for (const value of values) {
        const item = document.createElement("li");
        item.textContent = value;
        results.append(item);
      }
    }

    function onSubmit(event) {
      if (event.defaultPrevented) {
        log("form: listener trước đã hủy; không bắt đầu tìm.");
        return;
      }
      if (!event.cancelable) {
        log("form: tín hiệu không thể hủy; không nhận xử lý.");
        return;
      }

      // Quyết định hủy diễn ra ngay, trước timer hay công việc async.
      event.preventDefault();
      log(`form: defaultPrevented=${event.defaultPrevented}`);

      if (disposed || busy) {
        log("form: không tạo thêm lượt tìm.");
        return;
      }

      const term = query.value.trim();
      if (term === "") {
        status.textContent = "Nhập từ khóa khác toàn khoảng trắng.";
        query.focus();
        return;
      }

      // Chụp dữ liệu và submitter khi callback còn đang chạy.
      const source = event.submitter ? event.submitter.id : "không có nút";
      const ownGeneration = ++generation;
      busy = true;
      send.disabled = true;
      request.disabled = true;
      status.textContent = `Đang tìm “${term}” (submitter: ${source})…`;

      timer = setTimeout(() => {
        timer = null;
        if (disposed || ownGeneration !== generation) return;

        const normalized = term.toLocaleLowerCase("vi");
        const found = entries.filter(value =>
          value.toLocaleLowerCase("vi").includes(normalized)
        );
        render(found);
        busy = false;
        send.disabled = false;
        request.disabled = false;
        status.textContent = `Đã tìm “${term}”: ${found.length} kết quả.`;
      }, 500);
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      generation += 1;
      listeners.abort();
      if (timer !== null) clearTimeout(timer);
      timer = null;
      busy = false;
      query.disabled = true;
      send.disabled = true;
      request.disabled = true;
      disposeButton.disabled = true;
      status.textContent = "Đã kết thúc; giữ kết quả đã có, không nhận lượt mới.";
    }

    area.addEventListener("submit", event => {
      log(`area capture: defaultPrevented=${event.defaultPrevented}`);
    }, { capture: true, signal: listeners.signal });

    form.addEventListener("submit", onSubmit, {
      passive: false,
      signal: listeners.signal
    });

    area.addEventListener("submit", event => {
      log(`area bubble: defaultPrevented=${event.defaultPrevented}`);
    }, { signal: listeners.signal });

    request.addEventListener("click", () => {
      if (!disposed && !busy) form.requestSubmit(send);
    }, { signal: listeners.signal });

    disposeButton.addEventListener("click", dispose, {
      signal: listeners.signal
    });
  </script>
</body>
</html>
```

### Đọc ví dụ theo trách nhiệm

`onSubmit()` có hai lớp quyết định. Trước hết, nó nhận hoặc từ chối xử lý sự kiện và hủy lượt gửi mặc định ngay khi đã nhận. Sau đó, nó mới xét trạng thái ứng dụng và dữ liệu. Kể cả lúc đang bận hoặc từ khóa chỉ toàn khoảng trắng, form vẫn không được gửi theo đường mặc định của demo.

Đừng đảo thành “nếu bận thì return, còn rảnh mới preventDefault”. Return khỏi callback không hủy form; khi đó trường hợp cần từ chối nhất lại có thể rơi xuống cách gửi mặc định.

Ba chi tiết thiết kế cần quan sát:

1. **Nhận trách nhiệm ở cấp form.** Nút gửi, cơ chế Enter phù hợp và `requestSubmit(send)` cùng gặp `onSubmit()`. Nút bên ngoài không tự gọi trực tiếp hàm xử lý nên vẫn dùng đúng đường kiểm tra hợp lệ.
2. **Chụp dữ liệu trước khi chờ.** Nếu người dùng sửa ô trong lúc timer đang chờ, kết quả vẫn ghi rõ từ khóa của lượt cũ. Không đọc ô mới rồi gắn nhãn như thể đó là yêu cầu ban đầu. Đối tượng event không được giữ làm kho dữ liệu lâu dài.
3. **Kết thúc công việc riêng của ứng dụng bằng cơ chế riêng.** `listeners.abort()` gỡ các listener đăng ký trong nhóm, `clearTimeout()` dọn timer và generation chặn lượt cũ. Không có bước nào trong số đó được `preventDefault()` tự làm hộ.

`send.disabled` và cờ `busy` có mục đích khác nhau. Thuộc tính disabled thông báo trạng thái của điều khiển với trình duyệt và người dùng; cờ busy bảo vệ bộ điều phối nếu một đường khác tạo submit. Đừng chỉ dựa vào màu nút hoặc CSS `pointer-events` để biểu diễn việc không khả dụng.

Form native không chấp nhận ô trống vì `required`. Tuy nhiên chuỗi toàn khoảng trắng có thể thỏa required của input văn bản; demo thêm một kiểm tra nghiệp vụ sau `trim()`. Đây là lý do cần tách “thỏa ràng buộc HTML” với “đủ nghĩa cho chức năng tìm kiếm”.

Hai nhánh biên phải được nghiệm thu riêng. **Từ khóa ba dấu cách:** không tìm, không tạo timer, báo lỗi có nghĩa và đưa focus về ô nhập; hủy vẫn có hiệu lực vì quyết định đó đã diễn ra trước kiểm tra nghiệp vụ. **Kết thúc lúc đang chờ:** cleanup thu hồi generation, hủy timer và listener, giữ kết quả cũ nếu có; dù một callback cũ bị gọi trong bộ kiểm thử thì cũng không được thêm kết quả hoặc mở lại nút. Nhánh đầu là từ chối đầu vào của một thành phần còn sống, nhánh sau là chấm dứt quyền cập nhật của cả lần gắn, không nên gộp làm một cờ hủy sự kiện.

### Ca thử có đầu ra cụ thể

Làm từng ca từ trang mới hoặc đợi lượt cũ kết thúc. Không cộng dồn các thao tác rồi đoán kết quả.

| Thao tác | Kết quả cần quan sát |
| --- | --- |
| Giữ `DOM`, bấm Tìm bài | Trang không điều hướng; sau khoảng chờ có đúng một dòng `DOM` |
| Nhập `Sự`, bấm nút requestSubmit | Có một dòng `Sự kiện`; submitter là `send` vì mã truyền nút đó |
| Focus ô `DOM`, dùng Enter theo cơ chế gửi của trình duyệt | Nếu lượt submit được phát, đi cùng bộ xử lý và không điều hướng; không viết riêng logic tìm ở keydown |
| Xóa hết rồi bấm gửi | Trình duyệt báo ô bắt buộc; không có dòng submit mới theo đường thông thường |
| Nhập ba dấu cách rồi gửi | Có nhật ký submit và thông báo nhập từ khóa; không bắt đầu timer tìm |
| Bắt đầu tìm rồi lập tức kết thúc demo | Không có kết quả mới sau khi kết thúc; điều khiển bị vô hiệu hóa |
| Sửa `DOM` thành `Biểu` trong lúc timer đang chạy | Lượt đang chạy vẫn báo tìm `DOM`; lượt sau mới dùng `Biểu` |

Với lượt submit đầu tiên hợp lệ, ba dòng cốt lõi là:

```text
area capture: defaultPrevented=false
form: defaultPrevented=true
area bubble: defaultPrevented=true
```

Cả listener capture lẫn bubble đều chạy. Đây là chứng cứ tách biệt cho hai điều: lượt gửi mặc định bị hủy, nhưng đường truyền không bị chặn. Một kết quả tìm xuất hiện là chứng cứ khác, cho tác vụ ứng dụng hoàn thành. Đừng gộp chúng thành một phép thử.

## 6. Hủy trước khi chờ: không dùng async như một cái phanh muộn

Viết callback `async` không biến quá trình phân phối sự kiện thành giao thức chờ Promise. Đặc biệt với một lần `dispatchEvent()` do mã gọi, bên phát nhận kết quả boolean sau phần phân phối đồng bộ; nó không đợi callback async hoàn thành. [MDN: dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

Dạng mã sau **không phải** một cơ chế chờ trước khi quyết định gửi:

```js
// Phản ví dụ về kiến trúc; không dùng để xử lý gửi form.
async function tooLate(event) {
  await new Promise(resolve => setTimeout(resolve, 0));
  event.preventDefault();
}
```

Khi đã nhường sang timer, bên phát hoặc thuật toán nền tảng có thể đã sử dụng kết quả hủy. Đọc `defaultPrevented=true` ở một thời điểm muộn không chứng minh đã chặn một tác động đã được quyết định trước đó. Đừng dựa vào quan sát tình cờ rằng một đoạn chờ rất ngắn vẫn “có vẻ hoạt động”.

Mẫu đáng tin cậy hơn là: **quyết định nhận trách nhiệm và hủy trong callback đồng bộ; công việc được nhận thì tiếp tục bằng luồng riêng**. Nếu bước kiểm tra bất đồng bộ thất bại, giữ người dùng trong giao diện hiện tại và báo cách sửa, không cố “gỡ hủy” object cũ.

Ví dụ dưới là một hàm gắn hành vi cho form có trường tên `q`. `validateAsync` và `accept` là hai hàm do ứng dụng cung cấp: hàm thứ nhất trả về Promise boolean, hàm thứ hai thực hiện tác vụ được phép. Đây là hợp đồng tích hợp, không phải mã thay thế toàn bộ trang demo.

```js
function mountCheckedSubmit(form, validateAsync, accept, showMessage) {
  const controller = new AbortController();
  let disposed = false;
  let busy = false;

  form.addEventListener("submit", event => {
    if (event.defaultPrevented || !event.cancelable) return;
    event.preventDefault(); // Trước khi khởi động bất kỳ Promise nào.
    if (disposed || busy) return;

    const snapshot = String(new FormData(form).get("q") ?? "").trim();
    busy = true;
    showMessage("Đang kiểm tra…");

    void (async () => {
      try {
        const accepted = await validateAsync(snapshot, controller.signal);
        if (disposed) return;
        if (!accepted) {
          showMessage("Từ khóa không được chấp nhận; hãy sửa rồi thử lại.");
          return;
        }
        await accept(snapshot, controller.signal);
        if (!disposed) showMessage("Đã xử lý từ khóa của lượt gửi.");
      } catch (error) {
        if (!disposed) showMessage("Không xử lý được; bạn có thể thử lại.");
      } finally {
        if (!disposed) busy = false;
      }
    })();
  }, { passive: false, signal: controller.signal });

  return () => {
    if (disposed) return;
    disposed = true;
    controller.abort();
  };
}
```

Hàm tích hợp này không gọi lại `requestSubmit()` sau khi xác minh, nên không tạo một vòng lặp “submit → kiểm tra → submit → kiểm tra”. Hai callback công việc phải hiểu `signal` theo hợp đồng của chúng. Abort không có nghĩa một tác động đã hoàn tất được hoàn tác; kiểm tra `disposed` chỉ chặn việc bước tiếp hoặc cập nhật giao diện từ lần gắn đã hết hạn. `showMessage` nên chỉ hiển thị văn bản, không ném lỗi.

Nếu mục tiêu thật sự là gửi bằng cơ chế native sau một bước kiểm tra async, cần thiết kế một trạng thái cho phép một lượt gửi mới và vẫn xét lại dữ liệu, submitter cùng validation. Đó là một luồng khác, không nên chữa bằng cách gọi `form.submit()` bừa để bỏ qua listener. Trong ứng dụng thật, chọn một bên điều phối việc gửi; không để cả native và Fetch cùng thực hiện một thay đổi nghiệp vụ.

## 7. Sự kiện tự tạo: cờ hủy cần một bên phát biết tôn trọng nó

Có thể học phần hợp đồng bằng một EventTarget không gắn với DOM. Chạy khối sau trong console của một trang thử nghiệm. Nó không điều hướng và không tạo request:

```js
const target = new EventTarget();
let acceptedCount = 0;
const reports = [];

target.addEventListener("lesson:before-open", event => {
  event.preventDefault();
});

target.addEventListener("lesson:before-open", event => {
  reports.push(`listener thứ hai thấy ${event.defaultPrevented}`);
});

function attemptOpen(cancelable) {
  const event = new Event("lesson:before-open", { cancelable });
  const shouldContinue = target.dispatchEvent(event);
  if (shouldContinue) acceptedCount += 1;
  return {
    cancelable: event.cancelable,
    defaultPrevented: event.defaultPrevented,
    shouldContinue,
    acceptedCount
  };
}

console.log(attemptOpen(false));
// false, false, true, 1 theo thứ tự các field ở trên
console.log(attemptOpen(true));
// true, true, false, 1
console.log(reports);
// ["listener thứ hai thấy false", "listener thứ hai thấy true"]
```

`acceptedCount` chỉ tăng vì `attemptOpen()` có nhánh cập nhật khi kết quả cho phép tiếp tục. Sự kiện có tên `lesson:before-open` không khiến trình duyệt biết thế nào là mở bài. Nếu bên phát bỏ qua boolean của `dispatchEvent()` rồi vẫn tăng, cờ hủy không tự chặn dòng mã đó.

Mỗi lần thử tạo event mới, tránh mang cờ hủy của lượt cũ sang một lượt mới. Kết quả `dispatchEvent()` không phải số listener, không phải số tác vụ thành công và không phải bằng chứng có một hành vi native được thực hiện. [MDN: dispatchEvent, giá trị trả về](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent#return_value)

Ví dụ này còn tách được một lỗi phổ biến: listener thứ hai vẫn chạy dù listener thứ nhất đã hủy. Không cần một cây DOM để kiểm tra riêng điều đó.

## 8. Liên kết, bàn phím và cuộn: hủy có phạm vi

### Đừng lấy mất các lựa chọn sẵn có của liên kết

Một liên kết thật có `href` có nhiều cách sử dụng: kích hoạt thông thường, mở tab khác, sao chép địa chỉ, dùng menu ngữ cảnh. Việc một router muốn xử lý một cú click chính không có nghĩa nó nên hủy mọi biến thể của người dùng.

Trước khi hủy ở một tầng điều hướng nâng cao, chính sách ứng dụng thường cần trả lời:

- Sự kiện đã bị thành phần khác xử lý chưa?
- Đây có phải cú kích hoạt chính không kèm phím bổ trợ không?
- Liên kết có yêu cầu `download` hoặc một browsing context khác không?
- URL có thuộc những tuyến ứng dụng thực sự triển khai không?
- Đường xử lý thay thế có cập nhật URL, lịch sử, nội dung và focus phù hợp không?

Những câu hỏi này là quyết định thiết kế của ứng dụng, không phải hành vi được tự động thêm bởi `preventDefault()`. Nếu chưa có bộ điều hướng hoàn chỉnh, giữ liên kết native thay vì hủy rồi chỉ đổi một dòng chữ. Với một hành động như mở bảng tùy chọn, dùng button thay vì một thẻ `a` giả với `href="#"` rồi hủy để khỏi nhảy trang.

### Chọn sự kiện theo điều định thay đổi

`keydown`, `click`, `submit` và `input` không phải bốn tên thay thế cho cùng một thời điểm. Nếu đang chặn cách gửi form, `submit` nói đúng mục đích hơn một bộ chặn Enter trên toàn trang. Chặn các phím quá rộng có thể làm hỏng nhập văn bản, điều hướng focus và thao tác của công nghệ hỗ trợ.

Đừng xem `input` như một nút hoàn tác đáng tin cậy cho thay đổi vừa xảy ra. Với trình soạn tùy chỉnh, tìm hiểu hợp đồng của `beforeinput`, composition và loại input cụ thể; không lọc mọi ký tự ở `keydown` rồi cho rằng đã bao phủ dán, bàn phím ảo và bộ gõ tiếng Việt. Cần thử đường nhập thực tế thay vì chỉ phát KeyboardEvent tổng hợp. [W3C UI Events: sự kiện bàn phím và hành vi mặc định](https://w3c.github.io/uievents/#keys-cancelable_keys)

### Không hủy cuộn nếu chỉ cần quan sát

`scroll` là thông báo vị trí đã thay đổi và không phải điểm để gọi `preventDefault()` nhằm ngăn chuyển động vừa có. Một listener thống kê vị trí nên chỉ đọc dữ liệu cần thiết. Nếu chức năng thực sự là một vùng kéo/chạm tùy chỉnh, xem khả năng khai báo `touch-action` trước, giữ vùng tác động nhỏ và không tắt thao tác phóng to trên toàn trang. [MDN: passive listeners](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#using_passive_listeners), [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action)

Một kiểm tra đơn giản là hỏi: “Bỏ listener này đi, người dùng được gì từ trình duyệt?” Nếu câu trả lời là cuộn, mở tab, kiểm tra form hoặc điều khiển bằng bàn phím, phần thay thế của bạn phải có lý do đủ rõ để lấy quyền đó.

## 9. return false, lỗi JavaScript và các phỏng đoán dễ sai

Trong callback đăng ký bằng `addEventListener()`, giá trị trả về bị bỏ qua. Vì thế đoạn sau không hủy sự kiện:

```js
const bus = new EventTarget();
bus.addEventListener("task:before-run", () => false);
const event = new Event("task:before-run", { cancelable: true });
console.log(bus.dispatchEvent(event)); // true
console.log(event.defaultPrevented); // false
```

Đừng chuyển một mẹo `return false` từ cơ chế handler cũ hoặc một thư viện sang listener DOM mà không kiểm tra hợp đồng. Viết rõ `event.preventDefault()` giúp người đọc biết ý định, còn `return` chỉ điều khiển luồng trong hàm đang chạy. [MDN: callback listener và giá trị trả về](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#the_event_listener_callback)

Tương tự, `throw` không phải cách hủy có chủ đích. Nếu lỗi xảy ra trước dòng hủy, đừng kỳ vọng trình duyệt suy ra ý định “không gửi”. Giữ phần nhận trách nhiệm đơn giản, chuẩn bị dependency trước khi gắn handler và có đường báo lỗi cho công việc thay thế.

Một event object cũng không phải kho trạng thái nghiệp vụ. Bạn cần `busy`, snapshot hoặc mã lượt riêng khi có bất đồng bộ, không suy từ cờ hủy rằng công việc đã chạy xong. Hai sự kiện submit khác nhau có hai cờ hủy khác nhau nhưng vẫn có thể cạnh tranh cùng một tài nguyên ứng dụng.

## 10. Chẩn đoán bằng quan sát thay vì thêm lệnh hủy khắp nơi

Khi trang vẫn làm điều ngoài dự kiến, kiểm tra theo thứ tự:

1. **Đúng sự kiện chưa?** Có đang nghe click của một nút trong khi đường thực tế là submit hoặc một listener khác tự gọi công việc không?
2. **Listener có chạy không?** Kiểm tra target đã được chọn đúng và không có lỗi trước lúc đăng ký. Tránh chữa selector sai bằng một listener toàn document.
3. **Có thể hủy không?** Ghi `type`, `cancelable`, `defaultPrevented` ngay trước và sau lời gọi trong đúng callback.
4. **Có passive không?** Đọc tùy chọn đăng ký và cảnh báo console; không chỉ nhìn `cancelable=true`.
5. **Đã nhường quyền trước khi hủy chưa?** Tìm `await`, timer hoặc một callback xác minh được gọi sau lượt phân phối.
6. **Tác động có phải của trình duyệt không?** Một Fetch hoặc `location` do chính mã ứng dụng gọi không bị thu hồi chỉ vì một listener khác hủy event.
7. **Có hai bộ điều phối không?** Tìm nơi gắn lại listener, nơi vừa xử lý click vừa xử lý submit, hoặc nơi gọi trực tiếp tác vụ ngoài handler.
8. **Có thử tương tác thật không?** Event tổng hợp kiểm tra tốt hợp đồng cờ nhưng không chứng minh toàn bộ validation, bàn phím, cuộn hoặc điều hướng thật.

Đo riêng từng yêu cầu. Với demo, “URL không đổi” kiểm tra việc không điều hướng; “nhật ký bubble có mặt” kiểm tra đường truyền; “đúng dòng DOM xuất hiện” kiểm tra tác vụ thay thế; “kết thúc giữa chừng không có kết quả muộn” kiểm tra vòng đời. Một dấu hiệu không thay cho bốn tiêu chí.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ chặn click của nút Tìm nhưng một đường gửi khác vẫn điều hướng | Listener gắn với thiết bị hoặc nút thay vì ý định gửi; không bao phủ quy trình submit | Xử lý tại form, giữ nút submit thật và thử thêm bàn phím cùng `requestSubmit()` |
| `return false` nhưng `defaultPrevented` vẫn false | Callback của `addEventListener()` không dùng giá trị trả về làm cờ hủy | Gọi `event.preventDefault()` rõ ràng; quan sát cờ riêng với giá trị trả về `undefined` |
| Event cancelable nhưng lời gọi trong callback không đặt cờ | Callback là passive, có thể kèm cảnh báo; khả năng hủy của Event chưa đủ | Chỉ nơi thực sự nhận quyền hủy mới đăng ký `passive: false`; nơi chỉ quan sát giữ passive nếu phù hợp |
| Chờ kiểm tra xong mới gọi hủy, form đã chuyển trang | Luồng phân phối không chờ Promise; quyết định mặc định có thể được dùng trước timer hoặc kết quả async | Hủy trong phần đồng bộ khi nhận trách nhiệm, rồi quản lý thành công/thất bại bằng trạng thái ứng dụng |
| Khi bận thì return trước dòng hủy | Chỉ thoát callback, không từ chối cách gửi mặc định của lượt thứ hai | Sau bước kiểm tra hợp đồng, hủy trước nhánh busy; busy chỉ ngăn tạo thêm công việc riêng |
| Gọi nhiều lần nhưng event không cancelable vẫn không đổi | Lời gọi không thể sửa cấu hình khởi tạo của Event | Với tín hiệu tự thiết kế, tạo Event mới với hợp đồng cancelable phù hợp; với nền tảng, chọn đúng sự kiện có khả năng hủy |
| Dùng `stopPropagation()` để thay cho hủy form, hoặc dùng hủy để giấu event khỏi listener ngoài | Đang tác động hai cơ chế khác nhau; kết quả vừa khó đo vừa phá phối hợp thành phần | Hủy cách gửi ở submit; chỉ dừng truyền khi có lý do riêng, kiểm tra cả log bubble và URL |
| Hiển thị “Đã tìm xong” chỉ vì `defaultPrevented` true | Cờ mô tả một quyết định của lượt sự kiện, không mô tả timer, mạng hay dữ liệu | Chỉ báo hoàn tất sau tác vụ của lượt còn quyền thành công; giữ riêng busy, snapshot và kết quả |
| Kết thúc demo rồi timer vẫn thêm kết quả hoặc mở lại nút | Gỡ listener không hủy việc đã được callback tạo; quyền cập nhật chưa bị thu hồi | Cleanup cả timer, nhóm listener và generation; kiểm tra nhánh kết thúc khi đang chờ |

## Bài thực hành

Bốn bài độc lập, tăng từ đọc hợp đồng tới thiết kế thành phần. Mỗi bài bắt đầu bằng target mới hoặc một bản demo vừa tải lại; không mang bộ đếm, listener hay timer của bài trước sang bài sau. Chỉ dùng dữ liệu học tập giả và không thêm dịch vụ ngoài.

### Bài 1. Có listener chưa có nghĩa đã hủy

**Đầu vào:** Hai `EventTarget` độc lập, mỗi target có `acceptedCount=0`. Target A có hai listener `lesson:before-open`: listener đầu ghi “đã nghe”, listener sau ghi cờ `defaultPrevented`; không listener nào gọi hủy. Target B không có listener. Mỗi bên phát đúng một Event mới với `cancelable: true`, tăng bộ đếm nếu `dispatchEvent()` trả true.

**Đầu ra yêu cầu:** Bảng cho A và B gồm cờ sau dispatch, boolean trả về, giá trị bộ đếm và số dòng log. Giải thích vì sao boolean không đo có bao nhiêu người nghe; bổ sung kết quả nếu chỉ listener đầu của A được đổi thành hủy.

### Bài 2. So sánh ranh giới passive bằng hai fixture

**Đầu vào:** Trong một trang thử nghiệm, tạo hai Element mới chưa có listener, không cần gắn vào DOM. Mỗi Element có đúng một listener `lesson:test` gọi `preventDefault()`. Một listener dùng passive true, một dùng passive false. Mỗi ca phát Event mới với `cancelable: true`; không gắn hành vi cuộn hoặc điều hướng.

**Đầu ra yêu cầu:** Ghi `cancelable`, `defaultPrevented`, boolean dispatch và giá trị trả về của `preventDefault()` cho từng ca. Kết luận dựa vào dữ liệu, không dựa vào việc console có hiển thị cảnh báo hay không. Nêu rõ phép thử này chưa kiểm chứng điều gì về cuộn thật.

### Bài 3. Từ chối lượt thứ hai khi đang bận

**Đầu vào:** Một bản demo mới ở mục 5, ô nhập `DOM`, không có kết quả. Trong cùng lượt script sau phần đăng ký, bộ kiểm thử phát hai `SubmitEvent` mới, đều `bubbles: true`, `cancelable: true`, `submitter: send`. Chưa cho timer của lượt đầu được chạy giữa hai lần phát. Thời gian mô phỏng vẫn `500` ms.

**Đầu ra yêu cầu:** Cả hai lần dispatch trả false; chỉ một generation và một timer tìm được tạo. Giải thích log của lượt thứ hai. Với fixture mới khác, phát một lượt rồi gọi `dispose()` trước khi timer hoàn tất: không có kết quả muộn, điều khiển không được mở lại. Tách phép thử logic này khỏi thử gửi thật với ô trống và bàn phím.

### Bài 4. Thiết kế một điểm điều phối cho hai nút gửi

**Đầu vào:** Một form mới có input `name="q"`, `required`, giá trị `DOM`, hai nút submit có value lần lượt `preview` và `find`. Không đặt thuộc tính thay thế validation. Bên ngoài form có nút thường yêu cầu `requestSubmit()` **không truyền button**, nút kết thúc và một vùng trạng thái. Xem trước chỉ hiển thị từ khóa ngay; Tìm chờ một Promise mô phỏng rồi hiển thị `Đã tìm: DOM`. Không gửi dữ liệu ra ngoài.

**Đầu ra yêu cầu:** Bảng quyết định cho ô rỗng, toàn dấu cách, hợp lệ theo từng nút, submitter null, đang bận và kết thúc khi đang chờ. Chọn nhánh `find` khi submitter null; chỉ một listener submit, hủy đồng bộ trước mọi chờ và không tạo lượt mới khi bận. Trình bày hợp đồng cleanup chặn cập nhật muộn. Có thể dùng Promise hoàn tất qua microtask để kiểm tra logic, nhưng không coi nó là mô phỏng độ trễ mạng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Ca độc lập | defaultPrevented | dispatch trả về | acceptedCount | Số dòng log |
| --- | --- | --- | --- | --- |
| A có hai listener chỉ ghi nhận | false | true | 1 | 2 |
| B không listener | false | true | 1 | 0 |
| A mới, listener đầu hủy và vẫn ghi một dòng | true | false | 0 | 2 |

Trong ca cuối, listener sau vẫn chạy và đọc true vì hủy không dừng các listener còn lại. Số log ở đây là quy ước “mỗi listener ghi đúng một dòng”, không phải đầu ra của dispatch. Bên phát quyết định tăng bộ đếm từ boolean; đặt tên một event không tự tạo hành vi mở bài.

### Bài 2

Chạy trên trình duyệt với Element thật, mỗi ca mới hoàn toàn:

```js
function inspectPassive(passive) {
  const element = document.createElement("div");
  let methodResult;
  element.addEventListener("lesson:test", event => {
    methodResult = event.preventDefault();
  }, { passive });
  const event = new Event("lesson:test", { cancelable: true });
  const continued = element.dispatchEvent(event);
  return { passive, cancelable: event.cancelable,
    defaultPrevented: event.defaultPrevented, continued, methodResult };
}
console.log(inspectPassive(true));
console.log(inspectPassive(false));
```

Ca passive true cho `true, false, true, undefined` theo thứ tự bốn trường sau passive. Ca passive false cho `true, true, false, undefined`. Cả hai Event đều có khả năng hủy; chỉ lời gọi trong listener không passive đặt được cờ. Không có hành vi cuộn để đo ở đây, nên không kết luận chất lượng cuộn hoặc khả năng hủy wheel/touch thực từ kết quả này. Không dùng một EventTarget triển khai bởi môi trường khác để xác nhận chính sách passive của trình duyệt.

### Bài 3

Đặt đoạn kiểm tra đồng bộ sau các lệnh đăng ký của **một bản mới** của script demo:

```js
const makeSubmit = () => new SubmitEvent("submit", {
  bubbles: true, cancelable: true, submitter: send
});
const firstResult = form.dispatchEvent(makeSubmit());
const firstTimer = timer;
const firstGeneration = generation;
const secondResult = form.dispatchEvent(makeSubmit());
console.assert(firstResult === false && secondResult === false);
console.assert(firstTimer !== null && timer === firstTimer);
console.assert(firstGeneration === 1 && generation === firstGeneration);
console.assert(busy === true);
```

Lượt thứ hai có capture false, form true, dòng “không tạo thêm lượt tìm”, rồi bubble true. Cờ busy được xét **sau** khi hủy; vì thế cả hai lượt đều không tiếp tục cách gửi mặc định, nhưng chỉ lượt đầu có quyền tạo timer. Sau khi timer hợp lệ hoàn tất, kết quả là một dòng DOM, busy false và hai nút gửi dùng lại được.

Ở fixture kết thúc giữa chừng, gọi dispose ngay sau dispatch đầu; timer bị xóa, generation tăng thành 2, listener bị thu hồi. Đợi qua khoảng mô phỏng không được thêm dòng DOM hay thay thông báo “Đã kết thúc…”. Bộ kiểm thử dùng timer giả còn nên gọi lại callback đã lưu để chứng minh guard disposed/generation chặn ghi ngay cả khi callback được ép chạy. Đây là kiểm tra phòng vệ của ứng dụng, không phải xác nhận rằng một timer đã clear trong trình duyệt sẽ tự được gọi lại.

SubmitEvent tổng hợp không chạy quy trình constraint validation trước sự kiện. Vì vậy ô trống ở phép thử tổng hợp không dùng để kết luận về form native; kiểm tra ô required rỗng và đường bàn phím bằng tương tác thật riêng.

### Bài 4

| Điều kiện / hành động trên fixture mới | Kết quả cần có |
| --- | --- |
| Ô rỗng, kích hoạt gửi thật | Validation báo ô bắt buộc, không bắt đầu nhánh xử lý submit |
| Ba dấu cách, submit thật hợp lệ theo required | Hủy submit, báo “Nhập từ khóa.”, không bắt đầu công việc |
| DOM + nút preview | Hủy submit, báo “Xem trước: DOM” ngay, không bận |
| DOM + nút find | Hủy submit, vào busy rồi báo “Đã tìm: DOM” nếu còn sống |
| DOM + requestSubmit không truyền button | submitter null; dùng chính sách find, không suy từ tên nút đang focus |
| Submit thứ hai khi busy | Hủy nhưng không thêm công việc; kết quả lượt đầu vẫn dùng snapshot ban đầu |
| Kết thúc trước khi Promise tiếp tục | Gỡ listener, không cập nhật thành công hoặc mở lại điều khiển |

Một hiện thực tối thiểu độc lập; lưu HTML này trên máy chủ phát triển như demo chính. Không có request hoặc dữ liệu nhạy cảm:

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hai ý định, một listener submit</title>
<form id="choice" method="get">
  <label>Từ khóa <input name="q" required value="DOM"></label>
  <button type="submit" value="preview">Xem trước</button>
  <button type="submit" value="find">Tìm</button>
</form>
<button id="request-choice" type="button">Gửi không chọn nút</button>
<button id="close-choice" type="button">Kết thúc</button>
<p id="choice-status" role="status">Sẵn sàng.</p>
<script>
  "use strict";
  const form = document.querySelector("#choice");
  const field = form.elements.namedItem("q");
  const status = document.querySelector("#choice-status");
  const request = document.querySelector("#request-choice");
  const close = document.querySelector("#close-choice");
  const controller = new AbortController();
  let busy = false;
  let disposed = false;

  form.addEventListener("submit", event => {
    if (event.defaultPrevented || !event.cancelable) return;
    event.preventDefault();
    if (disposed || busy) return;
    const term = field.value.trim();
    if (!term) {
      status.textContent = "Nhập từ khóa.";
      field.focus();
      return;
    }
    const mode = event.submitter?.value ?? "find";
    if (mode === "preview") {
      status.textContent = `Xem trước: ${term}`;
      return;
    }
    if (mode !== "find") {
      status.textContent = "Không nhận ý định gửi này.";
      return;
    }
    busy = true;
    status.textContent = "Đang tìm…";
    void Promise.resolve(term).then(snapshot => {
      if (!disposed) status.textContent = `Đã tìm: ${snapshot}`;
    }).catch(() => {
      if (!disposed) status.textContent = "Không tìm được; hãy thử lại.";
    }).finally(() => {
      if (!disposed) busy = false;
    });
  }, { passive: false, signal: controller.signal });

  request.addEventListener("click", () => {
    if (!disposed) form.requestSubmit();
  }, { signal: controller.signal });

  close.addEventListener("click", () => {
    if (disposed) return;
    disposed = true;
    controller.abort();
    for (const control of form.elements) control.disabled = true;
    request.disabled = true;
    close.disabled = true;
    status.textContent = "Đã kết thúc.";
  }, { signal: controller.signal });
</script>
</html>
```

Đường preview không chờ; đường find hủy trước khi tạo Promise. Callback chụp term và mode đồng bộ, không giữ Event làm dữ liệu công việc. Promise.resolve chỉ tạo một lượt tiếp tục qua microtask, không giả làm thời gian mạng; để thử close-before-complete có kiểm soát, dùng một Promise do bộ kiểm thử giữ hàm resolve rồi hoàn tất sau close. Guard disposed chặn ghi, nhưng không tuyên bố abort đã hủy Promise thuần hay hoàn tác một tác động ngoài. Sau một lần gắn đã kết thúc, muốn chạy lại phải tạo phiên mới, không tái dùng controller đã abort.

</details>

## Câu hỏi tự kiểm tra

1. `cancelable`, `defaultPrevented` và giá trị trả về của `preventDefault()` trả lời ba câu hỏi khác nhau nào?
2. Vì sao listener passive có thể nhận một event cancelable nhưng không tự đặt được cờ hủy? Nếu cờ đã true trước khi vào nó thì sao?
3. Một listener bao ngoài vẫn chạy sau khi form hủy có phải lỗi không? Tại sao capture và bubble ở cùng vùng ngoài có thể ghi hai cờ khác nhau?
4. Vì sao `submit` thích hợp hơn một bộ chặn Enter trên document cho chức năng tìm kiếm qua form? Ô required rỗng đi theo đường nào?
5. Vì sao boolean false của dispatch không chứng minh một timer, Fetch hoặc việc lưu đã thành công hay đã dừng?
6. Khi một callback đã chờ xong mới gọi hủy, tại sao việc thấy cờ true lúc đó vẫn không đủ bằng chứng đã ngăn hành vi mặc định? Cần thiết kế lại ở đâu?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. cancelable mô tả khả năng theo cấu hình của event; defaultPrevented cho biết cờ hủy đã được đặt; phương thức trả undefined, không trả kết quả tác vụ. Đọc đúng từng thuộc tính tránh biến một lời gọi thành chứng cứ thành công nghiệp vụ.
2. Hợp đồng passive không cho lời gọi đó đặt cờ, dù event có khả năng hủy. Nếu cờ đã true do listener khác, nó vẫn true; passive không tạo cơ chế hoàn tác quyết định đã có.
3. Không phải lỗi: hủy và dừng truyền là hai cơ chế. Capture đọc trước listener form, bubble đọc sau nó, nên hai ảnh chụp có thể là false rồi true mà không mâu thuẫn.
4. submit gom ý định gửi theo thuật toán form, gồm nút gửi, gửi ngầm phù hợp và requestSubmit. Ô required rỗng bị validation từ chối trước submit theo đường thường; bộ chặn Enter dễ bỏ sót các đường gửi khác hoặc phá nhập liệu.
5. false chỉ cho biết event cancelable đã bị hủy trong quá trình phân phối đó. Việc ngoài hợp đồng event thuộc bên tạo nó; muốn xác nhận kết quả phải có trạng thái hoàn tất, lỗi hoặc hủy của chính tác vụ đó.
6. Cờ đọc muộn chỉ mô tả object ở thời điểm đọc; bên phát có thể đã ra quyết định trước phần tiếp tục bất đồng bộ. Nhận trách nhiệm và hủy ở callback đồng bộ, sau đó dùng trạng thái riêng để báo kết quả hoặc cho phép một lần thử mới.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định rõ hành vi mặc định nào đang được thay và đường xử lý nào nhận trách nhiệm thay nó.
- [ ] Form dùng listener submit và nút đúng type; thử thêm đường gửi bàn phím phù hợp cùng requestSubmit.
- [ ] Giữ constraint validation cần thiết; phân biệt lỗi HTML với từ khóa chỉ toàn khoảng trắng.
- [ ] Quyết định hủy diễn ra trong phần đồng bộ, trước timer hoặc Promise của công việc thay thế.
- [ ] Chọn passive đúng phạm vi; không suy quyền hủy của callback chỉ từ cancelable.
- [ ] Quan sát được cờ hủy và log bubble riêng; không dùng stopPropagation để thay nhiệm vụ của preventDefault.
- [ ] Nhánh busy vẫn hủy lượt submit được nhận nhưng không tạo thêm timer hoặc công việc.
- [ ] Chụp từ khóa và submitter trước khi chờ; sửa ô giữa lượt không đổi nhãn của yêu cầu cũ.
- [ ] Cleanup gỡ listener, dọn timer và thu hồi quyền ghi của lượt cũ; kết thúc giữa chừng không mở lại nút.
- [ ] Giữ hành vi native của liên kết, bàn phím, cuộn và phóng to nếu không có phần thay thế hoàn chỉnh.
- [ ] Tách kết quả Event tổng hợp khỏi thử validation, điều hướng, bàn phím và passive bằng tương tác trình duyệt thật.
- [ ] Thông báo lỗi và kết quả dùng văn bản có thể quan sát; không báo thành công chỉ vì cờ hủy true.

## Kết luận

`preventDefault()` có phạm vi nhỏ nhưng quyết định kiến trúc lớn: ứng dụng nhận trách nhiệm cho một hành vi vốn có của nền tảng. Hủy đúng nghĩa là chọn đúng sự kiện, có khả năng hủy, không đứng trong listener passive và quyết định kịp lúc; phần tác vụ, lỗi và cleanup còn lại vẫn thuộc thiết kế của bạn.

Với form, bắt ý định ở `submit`, giữ validation khi phù hợp và chụp dữ liệu trước khi chờ. Với liên kết hoặc cuộn, giữ những khả năng native mà ứng dụng không chủ động thay thế. Không nhầm cờ hủy với dừng truyền, dừng mạng hay xác nhận thành công.

## Tài liệu tham khảo

- [WHATWG DOM: preventDefault và cờ hủy](https://dom.spec.whatwg.org/#dom-event-preventdefault): hợp đồng nền của cancelable, passive và defaultPrevented.
- [MDN: Event.preventDefault](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): cách gọi, giới hạn và phân biệt với truyền sự kiện.
- [MDN: Event.cancelable](https://developer.mozilla.org/en-US/docs/Web/API/Event/cancelable) và [defaultPrevented](https://developer.mozilla.org/en-US/docs/Web/API/Event/defaultPrevented): phân biệt khả năng hủy với trạng thái kết quả.
- [WHATWG HTML: form submission algorithm](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm): vị trí validation và sự kiện submit trong luồng gửi.
- [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event) và [SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter): chọn đúng điểm xử lý và xác định nút khởi phát.
- [MDN: requestSubmit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit) và [submit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit): khác biệt giữa yêu cầu gửi qua quy trình thông thường và gửi trực tiếp.
- [MDN: addEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): callback, giá trị trả về và tùy chọn passive.
- [MDN: dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): phân phối đồng bộ và kết quả boolean cho bên phát.
- [W3C UI Events](https://w3c.github.io/uievents/#keys-cancelable_keys): quan hệ giữa sự kiện bàn phím và hành vi mặc định; là tài liệu đang phát triển.
- [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action): lựa chọn khai báo cho phạm vi tương tác chạm, thay vì hủy rộng trên cả trang.
