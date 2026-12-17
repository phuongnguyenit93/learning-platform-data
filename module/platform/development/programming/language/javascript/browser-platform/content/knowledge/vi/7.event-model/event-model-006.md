# Kiểm soát lan truyền với stopPropagation và stopImmediatePropagation

> **Trọng tâm bài học:** Dự đoán chính xác listener nào còn được gọi khi dùng hai mức dừng trong một lần phân phối sự kiện. **Nguyên tắc cốt lõi:** Dừng đường đi không hoàn tác mã đã chạy, không hủy hành vi mặc định và không thay thế hợp đồng kết thúc công việc của thành phần.

## Mục tiêu học tập

- Phân biệt dừng lan truyền, hủy mặc định, kết thúc callback và cleanup bằng đầu ra quan sát được.
- Lập thứ tự listener cho cây DOM thường khi dừng ở tổ tiên hoặc tại target.
- Giải thích khác biệt giữa nhóm capture và nhóm không capture tại cùng target.
- Kiểm chứng riêng ảnh hưởng của bubbles, cancelable và lệnh hủy trong một phép thử.
- Thiết kế nhánh ủy quyền để không cần các listener cạnh tranh chặn nhau.
- Chọn thời điểm dừng đồng bộ và tách quyền sở hữu của công việc bất đồng bộ.

## Bối cảnh và phạm vi

Một nút “Đánh dấu đã học” nằm trong một thẻ khóa học có thể làm hai việc ngoài ý muốn: nút đổi trạng thái, rồi listener của thẻ cũng mở phần chi tiết. Cách sửa không phải lúc nào cũng là “chặn mọi sự kiện”. Trước hết cần xác định listener nào chịu trách nhiệm cho thao tác đó, listener nào còn cần được thông báo, và có hành vi mặc định nào của trình duyệt cần giữ lại.

Bài này xét sự kiện DOM trong JavaScript chạy ở trình duyệt. Bạn sẽ theo dõi một lần phân phối, so sánh hai mức dừng và chọn cách phối hợp listener ít gây tác động phụ. Các ví dụ dùng dữ liệu học tập tĩnh, không gọi mạng, không ghi dữ liệu người dùng.

## 1. Phân biệt ba quyết định trước khi sửa listener

Có ba câu hỏi độc lập:

1. **Callback hiện tại có tiếp tục chạy những dòng còn lại không?** Đây là luồng điều khiển JavaScript, thường xử lý bằng `return`, điều kiện hoặc cấu trúc hàm.
2. **Những listener nào còn được gọi trong lần phân phối này?** Đây là phạm vi của `stopPropagation()` và `stopImmediatePropagation()`.
3. **Hành vi mặc định gắn với sự kiện có bị hủy không?** Đây là phạm vi của `preventDefault()`, khi sự kiện và listener cho phép hủy.

Đừng dùng kết quả của một câu hỏi làm bằng chứng cho hai câu còn lại. Liên kết vẫn có thể điều hướng sau khi bạn dừng lan truyền. Một sự kiện bị hủy hành vi mặc định vẫn có thể tới listener ở tổ tiên. Một callback gọi hàm dừng vẫn chạy tiếp nếu không có nhánh kết thúc riêng. Hai phương thức dừng không tự hủy hành vi mặc định. [MDN: stopPropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation)

```js
function onAction(event) {
  event.stopPropagation();
  console.log("Dòng này vẫn chạy");
  return; // Kết thúc callback bằng luồng điều khiển JavaScript.
}
```

Trong ví dụ trên, `return` không làm phần việc của `stopPropagation()`; hai dòng có hai mục đích khác nhau. Tương tự, `return false` trong callback của `addEventListener()` không phải giao thức dừng sự kiện DOM. Không chuyển thói quen từ một thư viện hay thuộc tính xử lý sự kiện sang API chuẩn mà chưa kiểm tra hợp đồng tương ứng.

| Mục đích của mã ứng dụng | Công cụ cần xét |
| --- | --- |
| Bỏ qua một nhánh nghiệp vụ trong callback | Kiểm tra điều kiện rồi `return` |
| Không cho lần phân phối đi tới các lượt gọi sau trên đường sự kiện | `stopPropagation()` |
| Đồng thời bỏ các listener còn lại trong lượt gọi hiện tại | `stopImmediatePropagation()` |
| Đề nghị hủy hành vi mặc định có thể hủy | `preventDefault()` |
| Không cho một chức năng hoạt động ở các lần tương tác sau | Trạng thái ứng dụng, `disabled`, gỡ listener hoặc cleanup thích hợp |

Hàng cuối đặc biệt quan trọng: dừng **một sự kiện** không phải khóa một tính năng vĩnh viễn.

## 2. Đường đi của sự kiện và hai mức dừng

Xét cây DOM thông thường, không có Shadow DOM:

```text
stage
└── card
    └── button
```

Khi phát một sự kiện có `bubbles: true` tại `button`, những listener đã đăng ký có thể được gọi theo hai chiều:

- Listener capture của tổ tiên: từ bên ngoài vào gần đích.
- Listener tại đích: nhóm capture trước, nhóm không capture sau.
- Listener không capture của tổ tiên: từ gần đích ra bên ngoài.

Giá trị `eventPhase` tại chính đích là `Event.AT_TARGET` cho cả hai nhóm. Không gọi listener tại đích là “đang bubble” chỉ vì nó được đăng ký với `capture: false`. [MDN: eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase)

### stopPropagation: dừng đường đi còn lại, không cắt vòng listener hiện tại

Giả sử có hai listener không capture A rồi B trên nút và một listener C trên thẻ. Nếu A gọi `stopPropagation()`, B vẫn có thể chạy trong cùng lượt gọi hiện tại, còn C không được nhận sự kiện khi đường đi tiếp lên thẻ. Những listener đã chạy trước A không bị hoàn tác.

Điều này phù hợp khi A muốn giữ tương tác trong một vùng nhưng vẫn cho các listener cùng lượt của vùng đó hoạt động. Tuy nhiên, không nên biến câu “cùng phần tử vẫn chạy” thành quy tắc không có điều kiện. Capture và không capture có thể thuộc **hai lượt gọi khác nhau**, kể cả trên chính target; phần 3 giải thích trường hợp này.

### stopImmediatePropagation: thêm việc cắt các listener còn lại

Nếu A gọi `stopImmediatePropagation()`, B không còn được gọi cho lần sự kiện đó; C cũng không được nhận sự kiện. Lệnh này không thể xóa tác dụng đã xảy ra ở listener trước A. Cũng như phương thức thứ nhất, nó không tự kết thúc thân hàm A. [MDN: stopImmediatePropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopImmediatePropagation)

Vì vậy, thứ tự đăng ký có ý nghĩa đối với các listener phù hợp trong cùng lượt gọi. Một listener “chặn ngay” được đăng ký sau listener ghi nhận không thể làm listener ghi nhận chưa từng chạy. Đừng dùng việc tranh đăng ký sớm nhất làm giao thức phối hợp giữa các thành phần không cùng chủ sở hữu.

### Capture có thể chặn sự kiện trước khi tới đích

Nếu một listener capture trên `card` dừng sự kiện, nút bên trong chưa được gọi listener của nó. Khi chỉ muốn tránh mở thẻ sau khi xử lý nút, đặt lệnh dừng ở capture của thẻ có thể chặn luôn chức năng nút.

Ngược lại, dừng ở nút không làm mất các listener capture của tổ tiên đã chạy. “Không có listener bubble ở document” không có nghĩa là không thành phần nào bên ngoài từng thấy sự kiện.

Phạm vi dừng là lần phân phối hiện tại. Nó không tự ngăn sự kiện loại khác do trình duyệt tạo, không gỡ listener và không hủy tác vụ bất đồng bộ đã bắt đầu.

## 3. Ca dễ hiểu sai: dừng trong capture tại chính target

Mô hình “cùng phần tử thì listener khác luôn chạy” bỏ qua ranh giới giữa các lượt gọi. Trong DOM Standard, kiểm tra cờ dừng được thực hiện khi chuẩn bị gọi trên từng mục của đường sự kiện; vòng duyệt listener hiện tại chỉ bị cắt ngay bởi cờ immediate. Tại target, nhóm capture và nhóm không capture được xét ở hai lượt khác nhau. [WHATWG DOM: Dispatching events](https://dom.spec.whatwg.org/#concept-event-dispatch)

Từ thuật toán đó, suy ra kết quả sau cho cây DOM đơn giản của bài:

- Target có hai listener capture C1, C2 và hai listener không capture B1, B2.
- C1 gọi `stopPropagation()`.
- C2 vẫn chạy trong lượt capture hiện tại.
- Lượt không capture sau đó bị bỏ, nên B1 và B2 không chạy.
- Nếu C1 dùng `stopImmediatePropagation()`, C2 cũng không chạy.

Đây là suy luận trực tiếp từ ranh giới lượt gọi, không phải quy tắc về tên C1 hay B1. Dù cả C1 và B1 đều nằm trên cùng một phần tử và đều mang `eventPhase === Event.AT_TARGET`, chúng không ở cùng lượt duyệt listener.

So sánh với việc gọi `stopPropagation()` **trong B1 tại target**: B2 vẫn được gọi vì thuộc lượt không capture đang chạy; chỉ những lượt tiếp theo ở tổ tiên bị chặn.

Trong một dự án thật, đừng dựa vào chi tiết này để xây hệ thống “listener nào triệt tiêu listener nào”. Nó chủ yếu giúp đọc đúng nhật ký và tìm nguyên nhân khi chuyển một listener sang `capture: true` làm hành vi thay đổi. Nếu hai hành động cần thứ tự nghiệp vụ rõ ràng, gọi chúng từ một bộ điều phối do bạn sở hữu sẽ dễ bảo trì hơn.

### Sơ đồ quyết định trong một lượt gọi

Sơ đồ sau là mô hình rút gọn cho DOM thường, không mô tả retargeting. “Lượt” ở đây là một lần duyệt nhóm listener capture hoặc không capture tại một vị trí, không phải một lần người dùng click. Nhánh dừng thường vẫn đi qua các callback còn lại phù hợp trong lượt hiện hành; khi chuẩn bị lượt tiếp theo, cờ dừng làm lượt ấy bị bỏ. Đây là cách đọc thuật toán invoke/inner invoke của [DOM Standard](https://dom.spec.whatwg.org/#concept-event-dispatch), không phải cơ chế ưu tiên nghiệp vụ.

```mermaid
flowchart TD
    A["Chuẩn bị một lượt gọi tại một vị trí"] --> B{"Cờ dừng từ lượt trước đã đặt?"}
    B -->|Có| X["Bỏ lượt này, không gọi callback"]
    B -->|Không| C["Gọi callback phù hợp tiếp theo"]
    C --> D["Chạy phần đồng bộ của callback"]
    D --> E{"Callback gọi mức dừng nào?"}
    E -->|Immediate| F["Đặt hai cờ và cắt listener còn lại"]
    E -->|Thường| I["Đặt cờ chặn lượt sau"]
    E -->|Không| G{"Còn listener phù hợp trong lượt?"}
    I --> G
    G -->|Có| C
    G -->|Không| H["Trở về thuật toán phân phối"]
    F --> H
    X --> H
    H --> J["Lượt tiếp theo kiểm tra cờ trước khi gọi"]
```

Khi kết thúc phân phối, mã phát đọc kết quả hủy rồi tự quyết định công việc của nó. Không lấy việc một listener vắng mặt trong log làm bằng chứng một tác vụ đã được hủy.

## 4. Ví dụ hoàn chỉnh: quan sát chính xác nơi đường đi bị cắt

Ví dụ sau sử dụng sự kiện tự đặt tên `lesson:probe`, không dùng `click` làm tín hiệu cần dừng. Click vào nút chỉ là cách yêu cầu phát một probe mới. Nhờ vậy, kết quả không bị trộn với hành vi mặc định của nút hay các listener click khác trên trang.

Mỗi lần thử tạo một `Event` mới. Không tái sử dụng object sự kiện giữa các ca.

### Đầu vào, đầu ra và phạm vi của phép thử

Có ba phần tử lồng nhau: `stage > card > fire`. Mã đăng ký:

- Một capture và một không capture tại `stage`.
- Hai capture C1, C2 và hai không capture B1, B2 tại `card`.
- Hai capture C1, C2 và hai không capture B1, B2 tại `fire`.

Tên C/B trong nhật ký mô tả **cách đăng ký**, không thay cho `eventPhase`. Cấu hình thử cho phép chọn nơi dừng, cách dừng, cờ bubbles/cancelable và một lệnh `preventDefault()` độc lập tại `fire B1`.

Đầu ra gồm thứ tự listener, target/currentTarget, phase, kết quả `dispatchEvent()` và quyết định của mã phát. Dòng “tiếp tục tác vụ mô phỏng” do chính demo viết; sự kiện tùy biến này không có hành vi mặc định của trình duyệt cần hủy.

Tạo một file HTML, chép nguyên nội dung sau và mở bằng trình duyệt hiện đại. Không cần thư viện, máy chủ API hay tài khoản.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử dừng lan truyền</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }
    fieldset { margin-block: 1rem; }
    label { display: block; margin-block: .5rem; }
    button, select { font: inherit; }
    button { padding: .4rem .8rem; }
    #stage, #card { border: 2px solid #737373; padding: 1rem; }
    #card { margin-top: .5rem; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #f3f3f3;
      padding: 1rem;
      min-height: 10rem;
    }
  </style>
</head>
<body>
  <h1>Dừng ở đâu, listener nào còn chạy?</h1>
  <p>Thay một lựa chọn rồi bấm nút phát. Nhật ký được thay mới mỗi lần.</p>
  <fieldset>
    <legend>Cấu hình probe</legend>
    <label>Nơi gọi lệnh dừng
      <select id="stop-at" data-control>
        <option value="none">Không dừng</option>
        <option value="card C1">card C1</option>
        <option value="fire C1">fire C1</option>
        <option value="fire B1">fire B1</option>
        <option value="card B1">card B1</option>
      </select>
    </label>
    <label>Cách dừng
      <select id="stop-kind" data-control>
        <option value="stop">stopPropagation()</option>
        <option value="immediate">stopImmediatePropagation()</option>
      </select>
    </label>
    <label><input id="bubbles" type="checkbox" checked data-control>
      bubbles
    </label>
    <label><input id="cancelable" type="checkbox" checked data-control>
      cancelable
    </label>
    <label><input id="cancel" type="checkbox" data-control>
      Gọi preventDefault() tại fire B1 nếu listener đó được chạy
    </label>
  </fieldset>

  <section id="stage" aria-label="Vùng ngoài">
    stage
    <article id="card">
      card
      <button id="fire" type="button" data-control>Phát một probe</button>
    </article>
  </section>
  <p><button id="dispose" type="button" data-control>Gỡ toàn bộ demo</button></p>
  <p id="state" role="status">Demo đang hoạt động.</p>
  <h2>Nhật ký lần thử</h2>
  <pre id="log" tabindex="0"></pre>

  <script>
    "use strict";
    {
      const stage = document.querySelector("#stage");
      const card = document.querySelector("#card");
      const fire = document.querySelector("#fire");
      const stopAt = document.querySelector("#stop-at");
      const stopKind = document.querySelector("#stop-kind");
      const bubbles = document.querySelector("#bubbles");
      const cancelable = document.querySelector("#cancelable");
      const cancel = document.querySelector("#cancel");
      const dispose = document.querySelector("#dispose");
      const state = document.querySelector("#state");
      const output = document.querySelector("#log");
      const controller = new AbortController();
      const type = "lesson:probe";
      const phaseNames = {
        0: "NONE",
        1: "CAPTURING_PHASE",
        2: "AT_TARGET",
        3: "BUBBLING_PHASE"
      };
      let activeConfig = null;
      let disposed = false;

      function write(text) {
        output.textContent += text + "\n";
      }

      function register(node, label, capture) {
        node.addEventListener(type, function (event) {
          const config = activeConfig;
          if (!config || disposed) return;

          write(
            label + " | phase=" + phaseNames[event.eventPhase] +
            " | target=" + event.target.id +
            " | currentTarget=" + event.currentTarget.id
          );

          if (config.stopAt === label) {
            if (config.stopKind === "immediate") {
              event.stopImmediatePropagation();
              write("  gọi stopImmediatePropagation()");
            } else {
              event.stopPropagation();
              write("  gọi stopPropagation()");
            }
            write("  callback hiện tại vẫn chạy đến dòng này");
          }

          if (label === "fire B1" && config.cancel) {
            event.preventDefault();
            write("  đã thử preventDefault(); defaultPrevented=" +
              event.defaultPrevented);
          }
        }, { capture: capture, signal: controller.signal });
      }

      register(stage, "stage C", true);
      register(card, "card C1", true);
      register(card, "card C2", true);
      register(fire, "fire C1", true);
      register(fire, "fire C2", true);
      register(fire, "fire B1", false);
      register(fire, "fire B2", false);
      register(card, "card B1", false);
      register(card, "card B2", false);
      register(stage, "stage B", false);

      function run() {
        if (disposed) return;
        output.textContent = "";
        const config = Object.freeze({
          stopAt: stopAt.value,
          stopKind: stopKind.value,
          bubbles: bubbles.checked,
          cancelable: cancelable.checked,
          cancel: cancel.checked
        });
        const probe = new Event(type, {
          bubbles: config.bubbles,
          cancelable: config.cancelable
        });

        activeConfig = config;
        try {
          const accepted = fire.dispatchEvent(probe);
          write("dispatchEvent trả về " + accepted +
            "; defaultPrevented=" + probe.defaultPrevented);
          write(accepted
            ? "mã phát: tiếp tục tác vụ mô phỏng"
            : "mã phát: bỏ tác vụ mô phỏng");
        } finally {
          activeConfig = null;
        }
      }

      function destroy() {
        if (disposed) return;
        disposed = true;
        controller.abort();
        for (const control of document.querySelectorAll("[data-control]")) {
          control.disabled = true;
        }
        state.textContent = "Đã gỡ listener; tải lại trang để thử từ đầu.";
        write("Demo đã được gỡ.");
      }

      fire.addEventListener("click", run, { signal: controller.signal });
      dispose.addEventListener("click", destroy, { signal: controller.signal });
    }
  </script>
</body>
</html>
```

### Đọc kết quả cơ sở trước khi bật lệnh dừng

Giữ các giá trị mặc định: không dừng, bubbles và cancelable bật, không gọi preventDefault. Mười nhãn listener phải xuất hiện theo thứ tự:

```text
stage C
card C1
card C2
fire C1
fire C2
fire B1
fire B2
card B1
card B2
stage B
```

Tại cả `fire C1`, `fire C2`, `fire B1` và `fire B2`, phase phải là `AT_TARGET`. Trong toàn bộ mười dòng, target là `fire`; currentTarget thay đổi theo nơi gắn listener.

Cuối cùng, `dispatchEvent` trả về `true`, `defaultPrevented` là `false`. Đây không phải xác nhận một tác vụ bên ngoài đã thành công. Nó chỉ là kết quả hủy của lần phân phối mà ví dụ đang dùng. Hợp đồng trả về của API và tính đồng bộ của nó được mô tả tại [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent).

### Ma trận các lần thử độc lập

Mỗi hàng bắt đầu lại từ cấu hình cơ sở rồi chỉ đổi các lựa chọn được nêu. Nhật ký được xóa mỗi lần phát; không cộng kết quả các hàng với nhau. Cột kết quả chỉ liệt kê nhãn listener, bỏ qua các dòng giải thích do callback viết thêm.

| Thay đổi so với cơ sở | Các nhãn được gọi, theo thứ tự |
| --- | --- |
| Dừng thường tại fire B1 | stage C → card C1 → card C2 → fire C1 → fire C2 → fire B1 → fire B2 |
| Dừng immediate tại fire B1 | stage C → card C1 → card C2 → fire C1 → fire C2 → fire B1 |
| Dừng thường tại card C1 | stage C → card C1 → card C2 |
| Dừng immediate tại card C1 | stage C → card C1 |
| Dừng thường tại fire C1 | stage C → card C1 → card C2 → fire C1 → fire C2 |
| Dừng immediate tại fire C1 | stage C → card C1 → card C2 → fire C1 |
| Dừng thường tại card B1 | Toàn bộ thứ tự cơ sở trừ stage B |
| Dừng immediate tại card B1 | Thứ tự cơ sở dừng ngay sau card B1; không có card B2 và stage B |
| Tắt bubbles, không dừng | stage C → card C1 → card C2 → fire C1 → fire C2 → fire B1 → fire B2 |

Chín hàng này không gọi `preventDefault()`, nên kết quả trả về vẫn là `true` và `defaultPrevented` vẫn là `false`. Tắt bubbles không loại bỏ chiều capture hay nhóm không capture tại đích. Nó chỉ loại bỏ chiều bubble ở tổ tiên trong cây đang thử.

Tiếp tục bằng các ca hủy độc lập:

| Cấu hình | Kết quả cần giải thích |
| --- | --- |
| Không dừng, gọi preventDefault tại fire B1, cancelable bật | Cả mười listener chạy; kết quả trả về false, mã phát bỏ tác vụ mô phỏng |
| Không dừng, gọi preventDefault tại fire B1, cancelable tắt | Cả mười listener chạy; defaultPrevented vẫn false, kết quả true |
| Dừng thường tại fire B1, đồng thời gọi preventDefault, cancelable bật | fire B2 vẫn chạy, tổ tiên bubble không chạy; kết quả false |
| Dừng thường tại fire C1, đồng thời chọn preventDefault tại fire B1 | fire B1 không được gọi nên không ai thực hiện preventDefault; kết quả true |

Hàng cuối không cho thấy `stopPropagation()` “xóa” việc hủy. Lệnh hủy đơn giản là chưa được chạy. Khi gỡ lỗi, phải xác định đoạn mã đã thực thi, không chỉ nhìn các lựa chọn trên giao diện.

### Hợp đồng đầu ra và nhánh biên cần nghiệm thu

Đây là dữ kiện thử nghiệm của trang mẫu, không phải số liệu hiệu năng trình duyệt:

| Đầu vào độc lập | Đầu ra bắt buộc |
| --- | --- |
| Bản mới, giữ mặc định rồi phát một probe | Mười nhãn đúng thứ tự cơ sở; bốn nhãn fire có phase AT_TARGET; accepted=true |
| Bản mới, dừng thường tại fire C1 | Chỉ năm nhãn, kết thúc ở fire C2; ô hủy ở B1 dù bật cũng không được thực thi |
| Bản mới, không dừng, bật hủy tại fire B1 và giữ cancelable | Mười nhãn vẫn chạy; accepted=false và mã phát bỏ tác vụ mô phỏng |
| Gỡ demo rồi yêu cầu phát trực tiếp bằng script trong phép thử | Không có probe mới hay tác vụ mô phỏng mới; trạng thái đã gỡ được giữ |

**Biên listener chưa được tới:** Chọn dừng tại card C1 rồi bật ô hủy. Cấu hình có yêu cầu hủy nhưng fire B1 chưa chạy, nên kết quả vẫn true. Kiểm tra đường đi thực thi thay vì đồng nhất tùy chọn với tác dụng.

**Biên kết thúc:** Gọi destroy hai lần trong cùng khối script không phát sinh lỗi hoặc đăng ký lại. Để kiểm chứng gỡ listener thay vì chỉ nhìn nút disabled, có thể dùng một bản thử gọi trực tiếp run sau destroy, rồi phát một Event mới lên fire. Cờ disposed bảo vệ đường gọi hàm; controller.abort thu hồi đăng ký. Hai biện pháp này có trách nhiệm khác nhau và cần được đọc cùng nhau.

### Vì sao thiết kế phép thử theo cách này?

**Tách sự kiện thử khỏi sự kiện điều khiển.** Nếu dùng click vừa để khởi động phép thử vừa làm đối tượng bị dừng, bạn phải đọc thêm đường click của nút và các mặc định liên quan. Tên tùy biến làm thí nghiệm nhỏ và dự đoán được hơn.

**Chụp cấu hình cho một lần phát.** `activeConfig` chỉ tồn tại trong thời gian dispatch đồng bộ. Handler không phải đọc lại các ô lựa chọn nhiều lần. Từng hàng của ma trận có cùng bộ dữ kiện trong toàn bộ lượt.

**Giữ nhật ký ngoài vùng đo.** Các lần ghi dùng `textContent`; không có phân phối probe mới do nhật ký tạo ra. Demo cũng không dùng chuỗi nhập vào làm HTML.

**Cleanup theo chủ sở hữu.** Cùng một controller thu hồi listener probe và listener điều khiển. Sau khi gỡ, nút phát bị vô hiệu hóa và trạng thái nói rõ cần tải lại. Cleanup này là việc kết thúc demo; nó khác hoàn toàn việc dừng một probe.

Đây là mô hình học tập cho DOM thường. Không dùng ma trận để suy ra nguyên xi đường sự kiện qua Shadow DOM, slot hay hợp đồng sự kiện của một thư viện.

## 5. Đừng dùng dừng lan truyền để thay cho phân chia trách nhiệm

Trở lại tình huống nút “Đánh dấu đã học” trong thẻ. Có hai hướng thiết kế:

- Nút có listener riêng và dừng click trước listener bubble của thẻ.
- Một listener ủy quyền trên vùng danh sách nhận click rồi chọn đúng nhánh nghiệp vụ.

Hướng thứ hai thường dễ kiểm tra hơn khi toàn bộ vùng nằm dưới quyền quản lý của bạn. Các nhánh được quyết định bằng cấu trúc DOM và dữ liệu, không bằng việc một listener cố làm listener khác không được gọi.

Ví dụ độc lập sau không cần dừng lan truyền. Nút con và vùng thẻ không phải hai phần tử tương tác lồng nhau kiểu button trong button hay button trong liên kết.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chọn nhánh thay vì chặn sự kiện</title>
</head>
<body>
  <h1>Danh sách bài học</h1>
  <p>Bấm nút để đổi trạng thái; bấm phần còn lại của thẻ để xem thông báo chi tiết.</p>
  <section id="lessons" aria-label="Danh sách bài học">
    <article data-lesson-id="dom-events">
      <h2>Hệ thống sự kiện DOM</h2>
      <p>Phân biệt đường sự kiện và hành động của ứng dụng.</p>
      <button type="button" data-action="mark">
        <span>Đánh dấu đã học</span>
      </button>
    </article>
  </section>
  <p id="result" role="status">Chưa có thao tác.</p>
  <p><button id="stop-demo" type="button">Gỡ demo</button></p>

  <script>
    "use strict";
    {
      const list = document.querySelector("#lessons");
      const result = document.querySelector("#result");
      const stop = document.querySelector("#stop-demo");
      const controller = new AbortController();
      const completed = new Set();

      function onListClick(event) {
        if (!(event.target instanceof Element)) return;
        const card = event.target.closest("[data-lesson-id]");
        if (!card || !list.contains(card)) return;

        const action = event.target.closest("button[data-action]");
        if (action && card.contains(action)) {
          if (action.dataset.action !== "mark") return;
          const id = card.dataset.lessonId;
          completed.add(id);
          action.disabled = true;
          result.textContent = "Đã học: " + id + ".";
          return; // Chỉ chọn nhánh; không dừng sự kiện DOM.
        }

        result.textContent = "Xem chi tiết: " + card.dataset.lessonId + ".";
      }

      function destroy() {
        controller.abort();
        for (const button of list.querySelectorAll("button")) {
          button.disabled = true;
        }
        stop.disabled = true;
        result.textContent = "Đã gỡ demo; giữ nguyên nội dung bài.";
      }

      list.addEventListener("click", onListClick, {
        signal: controller.signal
      });
      stop.addEventListener("click", destroy, {
        signal: controller.signal
      });
    }
  </script>
</body>
</html>
```

Bấm vào `span` trong nút vẫn phải đi vào nhánh đánh dấu nhờ `closest()`, không phải nhánh chi tiết. Điều kiện `list.contains(card)` giới hạn vùng xử lý trong danh sách đang quản lý. Nếu phát triển thành danh sách lồng nhau hoặc nhiều widget, cần thêm kiểm tra chủ sở hữu tương ứng; không chỉ tìm bất kỳ tổ tiên khớp selector.

Ví dụ cố ý dùng thông báo văn bản thay cho việc thật sự mở trang chi tiết. Trong sản phẩm, một hành động điều hướng nên có liên kết hoặc control có tên và hỗ trợ bàn phím phù hợp, không buộc người dùng chỉ click vào một `article`. Đừng dùng việc “chặn đúng bubble” làm lý do bỏ qua cấu trúc tương tác.

### Khi vẫn có lý do dùng stopPropagation

Có thể bạn đang tích hợp một control vào vùng cũ mà listener bubble của tổ tiên chưa thể thay đổi. Một lệnh dừng cục bộ tại control có thể là giải pháp rõ ràng, nếu:

- Có tài liệu nêu listener nào được cố ý loại khỏi tương tác.
- Không cần một listener ngoài vùng nhận cùng sự kiện để thực hiện chức năng khác.
- Phép thử bao gồm đường bàn phím và cấu trúc DOM hiện tại.
- Có cleanup cho lần gắn control, không tạo listener mới mỗi lần render.

Không mặc định thêm `stopImmediatePropagation()` để “chắc chắn hơn”. Mức dừng mạnh hơn có thể làm mất listener hỗ trợ giao diện, ghi nhận trạng thái hoặc tích hợp khác trên cùng đối tượng. Khi không kiểm soát tất cả các bên đó, tác động khó nhìn hơn lỗi click kép ban đầu.

Nếu muốn toàn bộ trang biết một hành động nghiệp vụ đã hoàn tất, có thể thiết kế một sự kiện riêng với hợp đồng dữ liệu rõ ràng. Không cần bắt mọi thành phần bên ngoài phân tích một click nội bộ. Tuy nhiên, sự kiện riêng không tự biến tác vụ bất đồng bộ thành công; chỉ phát thông báo hoàn tất sau khi điều kiện hoàn tất thực sự được đáp ứng.

## 6. Hành vi mặc định, passive và cancelable không phải khóa lan truyền

`preventDefault()` không thực hiện được việc hủy khi sự kiện không cancelable hoặc callback đang passive. Sự kiện vẫn có thể lan truyền nếu không có lệnh dừng riêng. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Ngược lại, hai lệnh dừng không đòi hỏi `cancelable: true`. Chọn cancelable=false trong demo rồi dừng tại `fire B1`: phần đường đi bị cắt vẫn giống trước, trong khi cờ hủy giữ nguyên false. Đây là hai trục độc lập mà phép thử có thể quan sát riêng.

`passive` là cam kết liên quan đến việc hủy mặc định, không phải lời hứa “callback không ảnh hưởng sự kiện”. Không dùng `passive: true` để suy ra các listener ngoài vùng chắc chắn sẽ nhận được tín hiệu. Khi học hoặc sửa mã hiện có, hãy đọc cả callback lẫn options đăng ký. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

Với liên kết hoặc biểu mẫu, lựa chọn dựa trên mục đích:

- Chỉ muốn tránh listener tổ tiên xử lý cùng click: xem xét dừng hoặc thiết kế lại nhánh nghiệp vụ.
- Muốn thay hành vi submit bằng luồng ứng dụng: xem hợp đồng của submit, kiểm tra hủy và xử lý dữ liệu riêng.
- Muốn không cho người dùng kích hoạt control ở trạng thái hiện tại: ưu tiên trạng thái control thích hợp, không để control có vẻ hoạt động rồi chặn mọi sự kiện một cách khó đoán.

Không cần gọi cả ba phương thức như một “bộ ba tiêu chuẩn”. Mỗi lệnh phải tương ứng với một yêu cầu. Đặc biệt, `stopImmediatePropagation()` đã bao gồm việc dừng đường đi tiếp; gọi thêm `stopPropagation()` ngay sau đó không tạo thêm tác dụng cần thiết.

## 7. Dừng phải xảy ra trong thời gian sự kiện còn được phân phối

Cạm bẫy phổ biến là đợi một công việc bất đồng bộ rồi mới dừng:

```js
async function onClickTooLate(event) {
  await Promise.resolve();
  event.stopPropagation();
}
```

Không dùng mẫu này để bảo đảm listener phía sau bị chặn. Với lần `dispatchEvent()` đồng bộ của demo, các listener phía sau đã có thể được gọi trước khi phần sau `await` chạy. Việc phát sự kiện không đợi promise callback trả về. Hãy quyết định chặn ngay trong phần đồng bộ nếu đó là yêu cầu của giao thức. [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

Một dạng rõ ràng hơn: listener dưới đây được gắn trên phần tử HTML có thuộc tính `data-lesson-id`, và `runAction(input)` của ứng dụng trả về một Promise.

```js
function onLocalAction(event) {
  // Chỉ dừng nếu vùng này thực sự sở hữu tương tác đó.
  event.stopPropagation();

  // Tách dữ liệu cần giữ khỏi các thuộc tính chỉ có ý nghĩa lúc gọi listener.
  const owner = event.currentTarget;
  const input = { lessonId: owner.dataset.lessonId };

  void runAction(input).catch(function (error) {
    console.error("Không hoàn thành thao tác bài học", error);
  });
}
```

Đoạn trên là mẫu tích hợp, không phải chương trình độc lập; `runAction(input)` do ứng dụng cung cấp. Nếu chỉ cần bỏ qua nhánh trong callback hiện tại, hãy dùng `return` thay vì tự động chặn sự kiện.

Dừng phân phối và hủy công việc đang chạy cũng khác nhau. Nếu listener trước đã bắt đầu Fetch hoặc hẹn timer, một listener sau gọi `stopImmediatePropagation()` không thu hồi công việc đó. Bạn cần cơ chế riêng cho quyền sở hữu, hủy khi được hỗ trợ và bỏ kết quả đến muộn. Cách bảo vệ tài nguyên không nên phụ thuộc vào hy vọng listener trước chưa từng được chạy.

Cũng không nên giữ object Event như kho dữ liệu bất biến. Khi dispatch kết thúc, `currentTarget` không còn là phần tử đang xử lý; trong ví dụ tích hợp, tham chiếu và dữ kiện cần dùng được lấy trước khi chuyển sang công việc async. [MDN: currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

## 8. Những thói quen khiến mã khó tích hợp

### Chặn ở document capture cho một vấn đề cục bộ

Một bản sửa ở điểm quá cao có thể làm control con không được nhận sự kiện. Hãy thu hẹp nơi quyết định nghiệp vụ về thành phần sở hữu tương tác, rồi thử lại cả nhánh không liên quan. Không dùng capture toàn cục như cách mặc định để “sửa mọi click”.

### Dựa vào thứ tự đăng ký giữa các thư viện

Nếu kết quả chỉ đúng khi một script chạy trước script khác, hãy ghi nhận đây là phụ thuộc ẩn. Phương thức immediate không tạo cơ chế ưu tiên ổn định cho nghiệp vụ. Thường nên giảm số listener cạnh tranh hoặc dùng một hợp đồng phối hợp riêng.

### Dùng stopPropagation như chỉ báo “đã xử lý”

Một listener outside bubble không được gọi nên không thể biết điều gì đã xảy ra. Ngược lại, các listener đã chạy ở capture có thể đã ghi nhận từ trước. Nếu một bên cần biết kết quả nghiệp vụ, gửi dữ liệu kết quả qua cơ chế rõ ràng thay vì suy luận từ sự im lặng.

### Cho rằng DOM bị thay là đường sự kiện tự mất

Đừng dùng thao tác ẩn hoặc xóa node thay cho lệnh điều khiển phân phối. Tính đường đi của một sự kiện và vòng đời node không phải cùng vấn đề. Cleanup listener/tác vụ nên được gọi ở điểm kết thúc view, không dựa vào lệnh dừng tạm thời.

### Đo sau dispatch nhưng mong biết toàn bộ lịch sử

`defaultPrevented` cho biết trạng thái hủy, không phải danh sách listener đã bị bỏ. Ghi trace tại từng callback khi cần chẩn đoán. Giữ log nhỏ, tránh đưa dữ liệu biểu mẫu hoặc nội dung riêng tư vào nhật ký gỡ lỗi.

### Dừng mọi click rồi bỏ quên cách kích hoạt khác

Đừng giả định chuỗi sự kiện từ chuột, cảm ứng và bàn phím hoàn toàn giống nhau. Thiết kế dựa trên hành động có nghĩa của control, thử bằng bàn phím và giữ semantics HTML. Dừng một `pointerdown` không phải tuyên bố rằng mọi `click` tương lai đều bị cấm.

## Lỗi thường gặp và cách sửa

Bảng là điểm rà soát nhanh cho chính hai demo; phần 8 giải thích thêm tác động tích hợp. Mỗi lần sửa chỉ đổi một yêu cầu, rồi kiểm tra cả những chức năng phải tiếp tục nhận sự kiện.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi stopPropagation rồi chờ callback tự kết thúc | Lệnh chỉ đặt cờ sự kiện; các dòng dưới vẫn thực thi | Thêm điều kiện và return ở đúng nhánh cần kết thúc; giữ phép thử có dòng log ngay sau lệnh dừng |
| Hai listener cùng target nhưng nhóm B biến mất sau C1 | Đã qua ranh giới lượt capture tại target; câu “cùng phần tử” thiếu điều kiện | Ghi cả phase và nhãn nhóm; đối chiếu fire C1/C2 riêng với fire B1/B2 |
| Đổi sang immediate mà listener trước vẫn có tác dụng | Không phương thức nào hoàn tác callback đã chạy | Ghi thứ tự đăng ký; phối hợp tác vụ trong một bộ điều phối thay vì tranh ưu tiên |
| Dừng tại card capture để ngăn mở chi tiết nhưng nút con không làm việc | Lượt ở target chưa được tới | Nếu cần dừng cục bộ, quyết định tại control sở hữu; nếu quản lý cả vùng, chọn nhánh ủy quyền |
| Dừng rồi cho rằng liên kết hoặc submit chắc chắn đã bị hủy | Đường truyền và hành vi mặc định là hai hợp đồng riêng | Xác định thật sự cần hủy hay không; khi có, dùng preventDefault đúng điều kiện và thử riêng với cancelable |
| Chờ Promise xong mới dừng probe nhưng log vẫn đủ mười nhãn | dispatchEvent đã hoàn tất các listener đồng bộ trước phần sau await | Dừng trong phần đồng bộ nếu cần; chụp input rồi mới bắt đầu công việc chờ |
| Sau một lần dừng, tương tác tiếp theo vẫn gọi listener | Dừng không gỡ đăng ký hay đóng tính năng | Dùng disabled cho trạng thái control và cleanup/remove hoặc signal cho vòng đời; thử bằng Event mới |
| StopImmediate ở listener sau mà timer của listener trước vẫn chạy | Công việc đã được tạo không bị thu hồi bởi cờ phân phối | Thu hồi tài nguyên và kiểm tra quyền cập nhật của phiên riêng; đừng dùng stop làm cơ chế hủy tác vụ |

## Bài thực hành

Bốn bài độc lập theo mức từ dự đoán đến thiết kế. Bài 1–3 dùng một bản mới của demo probe ở phần 4 cho từng bài và cho từng ca con; bài 4 dùng bản mới của demo danh sách ở phần 5. Không ghép các sửa đổi rồi cộng dồn kết quả. Chỉ có dữ liệu học tập tĩnh, không cần tài khoản hoặc mạng.

### Bài 1. Xác định ranh giới lượt tại target

**Đầu vào:** Cấu hình cơ sở có bubbles/cancelable bật, không hủy mặc định. Ca A chọn dừng thường tại fire B1; ca B chọn immediate tại fire B1. Tiếp theo, hai ca mới chuyển nơi dừng sang fire C1, lần lượt dùng hai mức dừng.

**Đầu ra:** Lập bảng bốn hàng ghi đầy đủ nhãn được gọi và số lượng; chỉ rõ nhãn nào ở AT_TARGET. Giải thích vì sao capture của tổ tiên vẫn có trong cả bốn hàng và vì sao không thể nói mọi listener cùng phần tử luôn chạy tiếp.

### Bài 2. Tách cờ nổi bọt khỏi hợp đồng hủy

**Đầu vào:** Ba ca mới. A tắt bubbles, không dừng, không hủy. B bật bubbles, tắt cancelable, dừng thường tại card B1 và bật ô hủy ở fire B1. C giữ bubbles/cancelable bật, dừng thường tại fire C1 và bật ô hủy ở fire B1.

**Đầu ra:** Với từng ca, nêu số nhãn, nhãn cuối, defaultPrevented, accepted và dòng quyết định của mã phát. Giải thích vì sao bật ô hủy chưa chắc có một lời gọi preventDefault được thực thi.

### Bài 3. Chẩn đoán quyết định quá muộn

**Đầu vào:** Bản riêng của demo probe, bubbles/cancelable bật, stopAt là fire B1, kiểu dừng thường và không gọi preventDefault. Trong register, chỉ thay lời gọi trực tiếp event.stopPropagation bằng việc lên lịch Promise.resolve().then để gọi phương thức ấy; không thay các write hoặc listener khác.

**Đầu ra:** Dự đoán trace ngay sau dispatch và kết quả hủy. Nêu vì sao dòng log “gọi stopPropagation” hiện có lúc này có thể gây hiểu lầm. Đề xuất bản sửa dừng đồng bộ, lấy dữ kiện từ currentTarget trước khi chờ và xử lý lỗi của tác vụ ứng dụng. Phép thử này chỉ xét dispatchEvent đồng bộ, không suy rộng mọi điểm chạy microtask của tương tác thật.

### Bài 4. Chọn nhánh thay cho chặn nhau

**Đầu vào:** Demo danh sách có một article data-lesson-id là dom-events, nút mark với nhãn con span, result và nút gỡ. Thêm một nút type=button, data-action=preview có span “Xem thử” bên cạnh mark. Tất cả nằm trong article gốc, không có widget lồng.

**Đầu ra:** Thay đúng onListClick để preview báo “Xem thử: dom-events.”, không thêm Set và không disable mark; mark giữ hành vi cũ; click vùng còn lại của article báo chi tiết. Mỗi click chỉ xử lý một nhánh, không thêm stop vào nút. Trình bày cách thử chữ/khoảng đệm của hai nút và chứng minh sau cleanup không có cập nhật của listener cũ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

| Ca | Chuỗi nhãn | Số lượng |
| --- | --- | --- |
| fire B1 / thường | stage C → card C1 → card C2 → fire C1 → fire C2 → fire B1 → fire B2 | 7 |
| fire B1 / immediate | stage C → card C1 → card C2 → fire C1 → fire C2 → fire B1 | 6 |
| fire C1 / thường | stage C → card C1 → card C2 → fire C1 → fire C2 | 5 |
| fire C1 / immediate | stage C → card C1 → card C2 → fire C1 | 4 |

Mọi nhãn fire được gọi đều ở AT_TARGET, còn stage C và card C1/C2 ở capture của tổ tiên. Các callback tổ tiên ấy đã chạy trước điểm dừng nên vẫn có log. Dừng thường giữ phần còn lại trong lượt hiện tại: ở B1 còn B2, ở C1 còn C2. Lượt không capture tại target là lượt khác, nên dừng tại C1 không giữ B1/B2. Immediate còn cắt C2 hoặc B2 trong lượt đang chạy.

### Đáp án bài 2

| Ca | Số nhãn / nhãn cuối | defaultPrevented | accepted | Quyết định của mã phát |
| --- | --- | --- | --- | --- |
| A | 7 / fire B2 | false | true | Tiếp tục tác vụ mô phỏng |
| B | 9 / card B2 | false | true | Tiếp tục tác vụ mô phỏng |
| C | 5 / fire C2 | false | true | Tiếp tục tác vụ mô phỏng |

A vẫn có capture của tổ tiên và cả hai nhóm tại target; chỉ bỏ bubble tổ tiên. B thực sự tới fire B1 và thử hủy nhưng cancelable=false, sau đó dừng ở card B1 còn card B2 trong cùng lượt. C không tới fire B1 nên không có lệnh hủy nào được chạy. Cờ bubbles không quyết định có được hủy; lệnh dừng không cần cancelable. Các kết quả đều true nhưng đường thực thi khác nhau, vì vậy không thể chỉ kiểm tra accepted để chẩn đoán đường sự kiện.

### Đáp án bài 3

Trong lần phát đồng bộ, không listener nào đặt cờ dừng kịp thời. Trace chứa đủ mười nhãn cơ sở và accepted=true, defaultPrevented=false. Dòng write giữ nguyên trong register chỉ chứng minh nhánh đã lên lịch chạy; sau khi thay mã, nó không còn chứng minh phương thức đã được gọi tại thời điểm dòng đó được ghi. Đổi lời log cho đúng thao tác hoặc đưa lời log vào callback tương ứng khi đang chẩn đoán.

Bản sửa là trả lệnh stopPropagation về phần đồng bộ của register. Trong mã ứng dụng, chụp mã bài hoặc input từ currentTarget ngay khi callback còn chạy, rồi mới khởi động Promise và gắn catch cho lỗi. Nếu thành phần có thể đóng trong lúc chờ, việc nhận kết quả phải được kiểm tra theo phiên còn hoạt động; lệnh dừng không cấp quyền cập nhật vô thời hạn. Không giữ Event để đọc currentTarget muộn. Các thứ tự này là kết quả suy ra và kiểm tra cho probe đồng bộ, không phải mô phỏng đầy đủ trình duyệt.

### Đáp án bài 4

Thêm nút ngay cạnh nút mark trong article của bản gốc:

```html
<button type="button" data-action="preview"><span>Xem thử</span></button>
```

Thay toàn bộ onListClick bằng hàm sau trong cùng khối script, không gắn thêm listener thứ hai. Các biến list, completed và result vẫn là biến của demo:

```js
function onListClick(event) {
  if (!(event.target instanceof Element)) return;
  const card = event.target.closest("[data-lesson-id]");
  if (!card || !list.contains(card)) return;

  const action = event.target.closest("button[data-action]");
  if (action && card.contains(action)) {
    const id = card.dataset.lessonId;
    if (action.dataset.action === "preview") {
      result.textContent = "Xem thử: " + id + ".";
      return;
    }
    if (action.dataset.action === "mark") {
      completed.add(id);
      action.disabled = true;
      result.textContent = "Đã học: " + id + ".";
      return;
    }
    return; // Nút có action chưa hỗ trợ không biến thành mở chi tiết.
  }

  result.textContent = "Xem chi tiết: " + card.dataset.lessonId + ".";
}
```

closest đưa click ở span về đúng button, còn return chỉ chọn một nhánh callback, không chặn sự kiện DOM. Trong fixture không lồng widget của bài, contains giới hạn card thuộc list; khi mở rộng sang danh sách lồng phải thêm kiểm tra chủ sở hữu như phần 5.

Bắt đầu bản mới: bấm chữ preview rồi phần đệm preview, cả hai đều chỉ báo xem thử và mark vẫn bật. Bấm chữ mark trên bản mới khác: báo đã học và chỉ mark bị disabled. Click tiêu đề article: báo chi tiết. Sau khi bấm Gỡ demo, các nút đều disabled và thông báo đã gỡ giữ nguyên. Trong một phép thử script có tham chiếu tới nút cũ, phát click tổng hợp mới sau destroy cũng không được đổi result; đọc thêm controller.abort để xác nhận đăng ký được thu hồi, không chỉ dựa vào trạng thái disabled. Cleanup gốc thu hồi cả listener của list, không cần gỡ riêng preview.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao gọi stopPropagation không kết thúc thân callback, và return false của addEventListener không thay cho lệnh dừng?
2. Vì sao một listener ngoài vùng vẫn có thể đã ghi nhận sự kiện dù bubble ở document không chạy?
3. Dừng immediate có thể thu hồi tác vụ mà listener trước đã tạo không? Nên tìm cơ chế nào thay thế?
4. cancelable=false hoặc passive=true có biến listener thành “không thể dừng lan truyền” không? Hai điều kiện ấy kiểm soát điều gì?
5. defaultPrevented có cho biết listener nào đã bị bỏ không? Cần ghi dữ kiện nào để chẩn đoán chính xác hơn?
6. Khi mọi listener trong một vùng cùng do bạn quản lý, vì sao chọn một nhánh ủy quyền thường bền hơn dùng immediate để giành quyền xử lý?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Phương thức sự kiện chỉ thay cờ của lần phân phối; luồng JavaScript hiện tại vẫn đi tiếp. Dùng điều kiện/return để kết thúc callback. Giá trị trả về của callback addEventListener không phải giao thức hủy hoặc dừng nên return false không thay cho các API này.
2. Capture của tổ tiên diễn ra trước target. Dừng ở target không hoàn tác lượt capture đã chạy; chỉ nhìn bubble vắng mặt sẽ bỏ sót lịch sử đó.
3. Không. Timer, yêu cầu đọc hay thay đổi đồng bộ đã tạo cần hợp đồng riêng: hủy công việc nếu API hỗ trợ, thu hồi phiên và chặn kết quả cũ khi thành phần kết thúc. Dừng listener tiếp theo không làm thời gian quay lại.
4. Không. cancelable và passive liên quan tới việc đặt cờ hủy bởi preventDefault, không phải khóa hai phương thức dừng. Đọc riêng yêu cầu đường truyền và yêu cầu hành vi mặc định.
5. Không; đó là trạng thái hủy, không là nhật ký đường phân phối. Ghi nhãn, thứ tự, phase, target/currentTarget ngay trong callback và cấu hình mỗi lần phát. Giữ log nhỏ và không ghi dữ liệu riêng tư.
6. Một bộ điều phối công khai nhánh mark/preview/chi tiết và điểm kết thúc; ít phụ thuộc thứ tự đăng ký hơn. Immediate có thể loại listener khác cùng lượt mà bạn chưa tính đến, che lỗi phân chia trách nhiệm thay vì sửa nó. Vẫn dùng lệnh dừng cục bộ khi hợp đồng tích hợp thật sự cần và đã thử các nhánh liên quan.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định loại sự kiện, đích phát, cây DOM và những listener thật sự cần nhận nó.
- [ ] Tách câu hỏi kết thúc callback, dừng phân phối, hủy mặc định và cleanup thành bốn yêu cầu riêng.
- [ ] Ca cơ sở của probe cho đúng mười nhãn, đúng target/currentTarget và bốn nhãn AT_TARGET.
- [ ] Đối chiếu dừng thường với immediate tại B1 bằng sự hiện diện hoặc vắng mặt của B2.
- [ ] Thử dừng ở fire C1; phân biệt C2 trong cùng lượt với nhóm B thuộc lượt sau.
- [ ] Tắt bubbles nhưng vẫn giữ capture tổ tiên và hai nhóm tại target trong demo DOM thường.
- [ ] Thử cancelable=false và ca chưa tới fire B1; không coi ô hủy được chọn là bằng chứng lệnh đã chạy.
- [ ] Đặt quyết định dừng cần thiết trong phần đồng bộ; chụp input trước khi chờ và xử lý lỗi Promise.
- [ ] Với công việc đến muộn, có quyền sở hữu/cleanup riêng, không dựa vào lệnh dừng để hủy tài nguyên.
- [ ] Thử nhãn con, phần đệm nút và đường bàn phím của control; không thay semantics bằng chặn mọi sự kiện.
- [ ] Sau destroy, Event mới không làm listener cũ cập nhật UI; cleanup lặp an toàn và không đăng ký lại.
- [ ] Không suy rộng ma trận sang Shadow DOM hoặc mọi tương tác thật; ghi rõ giới hạn phép thử và bảo vệ dữ liệu trong log.

## Kết luận

`stopPropagation()` kiểm soát việc đi tiếp qua các lượt gọi trên đường sự kiện. `stopImmediatePropagation()` còn cắt những listener chưa gọi trong lượt hiện tại. Cả hai đều không hoàn tác mã đã chạy, không tự hủy hành vi mặc định, không kết thúc callback và không thay thế cleanup.

Trước khi chọn mức dừng, hãy viết ra listener nào cần nhận tương tác và ai sở hữu quyết định nghiệp vụ. Nếu toàn bộ vùng do bạn quản lý, một nhánh ủy quyền rõ ràng thường tốt hơn nhiều listener phải triệt tiêu nhau. Khi cần dừng thật sự, dừng ở phạm vi nhỏ, đúng thời điểm và kiểm tra cả đường capture, nhóm tại đích và những chức năng còn cần sự kiện.

## Tài liệu tham khảo

- [MDN: Event.stopPropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopPropagation): tra ý nghĩa dừng lan truyền và điểm khác với hủy hành vi mặc định.
- [MDN: Event.stopImmediatePropagation()](https://developer.mozilla.org/en-US/docs/Web/API/Event/stopImmediatePropagation): đối chiếu việc bỏ listener còn lại và thứ tự đăng ký.
- [WHATWG DOM Standard: Dispatching events](https://dom.spec.whatwg.org/#concept-event-dispatch): tra các lượt capture/không capture, bước invoke và inner invoke để giải thích ca dừng tại target capture.
- [MDN: Event.eventPhase](https://developer.mozilla.org/en-US/docs/Web/API/Event/eventPhase): phân biệt capture ở tổ tiên, AT_TARGET và bubble ở tổ tiên.
- [MDN: Event.preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): tra điều kiện hủy và sự độc lập với lan truyền.
- [MDN: EventTarget.dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): hợp đồng phát đồng bộ và giá trị trả về theo cờ hủy.
- [MDN: EventTarget.addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): tra capture, passive và signal khi gắn hoặc thu hồi listener.
- [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget): tra thời gian thuộc tính có ý nghĩa và cách giữ dữ kiện trước công việc bất đồng bộ.
