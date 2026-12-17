# Đăng ký và gỡ listener bằng addEventListener và removeEventListener

> **Trọng tâm bài học:** Đăng ký và gỡ listener bằng đúng target, tên sự kiện, tham chiếu callback và giá trị capture, kể cả khi thành phần được gắn lại nhiều lần. **Nguyên tắc cốt lõi:** Mỗi lần gắn phải có chủ sở hữu và đường thu hồi rõ ràng; gỡ listener không tự hủy timer hay công việc mà callback đã khởi động.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt callback có cùng phần thân với callback có cùng danh tính khi thêm và gỡ.
- Xác định đúng bộ thông tin dùng để tìm đăng ký, bao gồm giá trị capture đã chọn.
- Chọn once, passive và signal theo hành vi cần có, không coi chúng là cách sửa mọi lỗi vòng đời.
- Thiết kế một hàm mount trả về cleanup gọi lặp an toàn, không gỡ tài nguyên của chủ sở hữu khác.
- Kiểm chứng việc mở lại view không nhân đôi tác dụng và signal đã abort không được tái sử dụng.
- Thu hồi cả công việc phụ, đồng thời ngăn kết quả đến muộn của lần gắn đã kết thúc.

Một nút “Tăng số lượng” chạy đúng lúc mới mở trang, nhưng sau ba lần mở lại cùng một bảng điều khiển, mỗi lần bấm lại tăng ba đơn vị. Vấn đề thường không nằm ở phép cộng. Mã khởi tạo đã tạo thêm callback trong khi callback của lần gắn trước vẫn còn hoạt động.

Đăng ký sự kiện vì thế không chỉ là nối một hàm vào một nút. Đó là tạo một quan hệ có chủ sở hữu, có thời gian tồn tại và có cách kết thúc. Bài này tập trung vào việc thêm đúng listener, giữ đủ thông tin để gỡ đúng listener và tổ chức vòng đời đó trong một thành phần JavaScript chạy trên trình duyệt.

Bạn cần biết cách lấy phần tử DOM, khai báo hàm và dùng biến trong closure. Các ví dụ không dùng thư viện, không gọi API mạng, không yêu cầu máy chủ ứng dụng và không lưu dữ liệu người dùng.

## 1. Hợp đồng nhỏ nhất của một đăng ký

Cú pháp thường dùng:

```js
target.addEventListener(type, listener);
target.addEventListener(type, listener, options);
target.addEventListener(type, listener, useCapture);

target.removeEventListener(type, listener);
target.removeEventListener(type, listener, options);
target.removeEventListener(type, listener, useCapture);
```

Ở đây:

- `target` là đối tượng nhận đăng ký, chẳng hạn một phần tử, `document`, `window` hoặc một `EventTarget` độc lập.
- `type` là tên sự kiện, có phân biệt chữ hoa và chữ thường. Dùng `"click"`, không dùng `"onclick"`.
- `listener` thường là một hàm nhận đối tượng sự kiện; cũng có thể là một object có phương thức `handleEvent()`.
- Đối số thứ ba là object tùy chọn; dạng boolean chỉ biểu thị `capture`, không phải `once` hay `passive`. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

Ví dụ dưới đây giả định trang có `<button id="run" type="button">Chạy</button>`. Đặt script sau phần tử hoặc dùng script module để DOM đã được phân tích trước khi truy vấn:

```js
const button = document.querySelector("#run");

if (!(button instanceof HTMLButtonElement)) {
  throw new Error("Không tìm thấy nút #run.");
}

function onRun(event) {
  console.log("Listener được đăng ký trên:", event.currentTarget);
}

button.addEventListener("click", onRun);

// Khi hành vi này kết thúc:
button.removeEventListener("click", onRun);
```

Truyền `onRun` là truyền tham chiếu hàm. Viết `onRun()` lại gọi hàm ngay rồi truyền giá trị trả về của nó; đó không phải thao tác đăng ký hàm để chạy về sau.

Hai phương thức không trả về một “mã đăng ký” để bạn đem đi hủy. Vì vậy, hãy tự giữ tham chiếu target và callback, hoặc trả về một hàm cleanup từ hàm gắn hành vi. Cleanup trong bài này là hàm thu hồi các đăng ký và công việc mà đúng lần gắn đó đã tạo.

### Đọc đúng phần tử trong callback

Nếu nút có một `span` bên trong, người dùng có thể bấm vào span. `event.target` và phần tử đặt listener không nhất thiết giống nhau. `event.currentTarget` chỉ đối tượng đang được gọi listener trên đó. Giá trị này chỉ hữu ích trong lượt gọi callback; nếu cần dùng sau một khoảng chờ, hãy lấy tham chiếu ra trước. [MDN: Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget)

Ví dụ minh họa nguyên tắc giữ tham chiếu, chưa phải một cơ chế quản lý tác vụ bất đồng bộ đầy đủ:

```js
function onRun(event) {
  const source = event.currentTarget;
  console.log("Nút của đăng ký này:", source);
}
```

Không phải lúc nào cũng cần dựa vào `this` của callback. Dùng tham số `event` và closure thường giúp một hàm gỡ đăng ký dễ đọc hơn khi đổi giữa hàm thường, arrow function và phương thức của object.

## 2. Nhận diện một listener: nội dung hàm chưa đủ

Trên cùng một target, bộ ba **tên sự kiện, tham chiếu callback và giá trị capture** quyết định một đăng ký có trùng hay không. Thêm lại cùng bộ ba không tạo bản ghi thứ hai. Đổi `once` hoặc `passive` trong lần gọi thêm trùng cũng không cập nhật cấu hình của bản ghi đã tồn tại. Muốn đổi cấu hình, gỡ trước rồi thêm lại. [WHATWG DOM: thêm listener](https://dom.spec.whatwg.org/#concept-event-listener-add)

Một phép thử độc lập, có thể chạy trong Console của trình duyệt:

```js
const bus = new EventTarget();
let count = 0;

function onTick() {
  count += 1;
}

bus.addEventListener("tick", onTick);
bus.addEventListener("tick", onTick);
bus.dispatchEvent(new Event("tick"));

console.log(count); // 1
bus.removeEventListener("tick", onTick);
```

Ngược lại, hai hàm có cùng phần thân vẫn có thể là hai giá trị khác nhau:

```js
const first = () => console.log("tick");
const second = () => console.log("tick");

console.log(first === second); // false
```

Vì thế, đoạn sau không gỡ được callback đã thêm:

```js
const bus = new EventTarget();

bus.addEventListener("tick", () => console.log("tick"));

// Sai: đây là một object hàm mới.
bus.removeEventListener("tick", () => console.log("tick"));
```

Không có quy tắc “hàm vô danh luôn sai”. Một arrow function được lưu vào biến vẫn có tham chiếu ổn định:

```js
const bus = new EventTarget();
const onTick = () => console.log("tick");

bus.addEventListener("tick", onTick);
bus.removeEventListener("tick", onTick);
```

Điểm quan trọng trong thiết kế là **ai giữ đúng giá trị callback**, không phải hàm có tên viết ngay trong cú pháp hay không.

Cũng cần tránh một suy luận khác: “API chống thêm trùng nên tôi có thể gọi hàm khởi tạo bao nhiêu lần cũng được.” Nếu mỗi lần khởi tạo tạo closure mới, mỗi lần đó có một callback khác. Các callback này có thể cùng giữ một phần trạng thái cũ và cùng phản ứng với một thao tác.

### Sơ đồ vòng đời một đăng ký

```mermaid
flowchart TD
    A["Chủ sở hữu bắt đầu một phiên"] --> B["Giữ target, type, callback và capture"]
    B --> C["Thêm listener của phiên"]
    C --> D["Sự kiện phù hợp tới target"]
    D --> E["Callback cập nhật đồng bộ hoặc tạo công việc phụ"]
    E --> D
    A --> F["Chủ sở hữu yêu cầu kết thúc"]
    F --> G["Đặt disposed để thu hồi quyền cập nhật"]
    G --> H["Remove đúng listener hoặc abort nhóm"]
    H --> I["Hủy timer và chặn kết quả cũ"]
    I --> J["Phiên kết thúc, vỏ giao diện có thể còn"]
    J --> K["Nếu mở lại: tạo callback và controller của phiên mới"]
    K --> B
```

Mũi tên quay về không biểu thị callback tự phát sự kiện; nó biểu thị phiên vẫn có thể nhận các sự kiện tiếp theo. Đường hủy phải tồn tại cả khi sự kiện đầu tiên chưa xảy ra. Đăng ký once chỉ thay đổi số lượt gọi tối đa của một đăng ký, không làm mất trách nhiệm kết thúc phiên.

## 3. Gỡ đúng: target, type, callback và capture

Khi gỡ, phải dùng đúng target, tên sự kiện, callback và cờ `capture` tương ứng. `removeEventListener()` không dùng `once`, `passive` hay danh tính object options để tìm bản ghi. Gỡ một đăng ký không tồn tại không làm gì và không báo thành công hay thất bại qua giá trị trả về. [MDN: khớp listener khi gỡ](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener#matching_event_listeners_for_removal)

Bảng dưới đây xét từng lệnh gỡ **độc lập**, bắt đầu từ một đăng ký mới giống nhau:

```js
button.addEventListener("click", onRun, {
  capture: true,
  passive: true,
});
```

| Lệnh gỡ thử riêng | Kết quả |
| --- | --- |
| `button.removeEventListener("click", onRun)` | Không khớp vì capture mặc định là false |
| `button.removeEventListener("click", onRun, false)` | Không khớp |
| `button.removeEventListener("click", onRun, true)` | Khớp |
| `button.removeEventListener("click", onRun, { capture: true })` | Khớp |
| `button.removeEventListener("click", onRun, { capture: true, passive: false })` | Khớp; passive không tham gia phép tìm |
| `otherButton.removeEventListener("click", onRun, true)` | Không gỡ đăng ký trên button |
| `button.removeEventListener("Click", onRun, true)` | Không khớp tên sự kiện |

Trong bảng, `button`, `otherButton` là hai phần tử khác nhau, còn `onRun` luôn là cùng một hàm đã giữ. Không chạy lần lượt cả bảng để suy ra kết quả; sau lệnh khớp đầu tiên, đăng ký đã biến mất.

Nếu thêm cùng callback cho cả capture true và capture false, đó là hai đăng ký khác nhau. Khi muốn kết thúc cả hai, phải gỡ cả hai. Capture liên quan đến lượt xử lý trên đường đi của sự kiện; nó không có nghĩa “ưu tiên cao” hay “chạy ở một luồng riêng”. Việc phân phối sự kiện đầy đủ là một chủ đề rộng hơn, không cần thay đổi capture chỉ để sửa lỗi đăng ký bị lặp.

### Đừng để options dùng khi gỡ bị đổi ngầm

Đây là một bẫy do chính mã ứng dụng tạo ra:

```js
const options = { capture: false };

button.addEventListener("click", onRun, options);
options.capture = true;

// Đang tìm đăng ký capture true, không phải đăng ký đã thêm.
button.removeEventListener("click", onRun, options);

// Giá trị khớp với đăng ký ban đầu:
button.removeEventListener("click", onRun, false);
```

Giải pháp không nhất thiết là đóng băng mọi object options. Với cleanup, giữ giá trị capture đã chọn tại thời điểm đăng ký là đủ rõ:

```js
const capture = false;

button.addEventListener("click", onRun, { capture });

function disposeRun() {
  button.removeEventListener("click", onRun, capture);
}
```

Hàm cleanup chỉ nên thu hồi đăng ký do thành phần của nó sở hữu. Đừng dùng một callback dùng chung không rõ chủ sở hữu rồi coi mọi lần gọi add là các “gói đăng ký” độc lập: API không đếm số người cùng gọi thêm một bộ ba trùng nhau.

## 4. Chọn options theo hành vi cần có

### capture: lựa chọn lượt xử lý, đồng thời là phần của khóa gỡ

Với một listener thông thường trên nút, không bật capture nếu không có nhu cầu cụ thể. Khi thật sự dùng capture, hãy ghi rõ giá trị đó ở cả chỗ thêm và cleanup.

Một object cấu hình mới nhưng có cùng giá trị capture vẫn gỡ được. Ngược lại, giữ nguyên object options nhưng đã sửa capture có thể khiến thao tác gỡ không còn khớp. Điều cần bảo toàn là **giá trị đã đăng ký**, không phải chiếc object chứa giá trị ấy.

### once: tối đa một lần gọi của đăng ký đó

`once: true` phù hợp với hành vi chỉ cần phản ứng một lần sau khi gắn. Listener được gỡ khi sắp được gọi; nó không tự trở thành một đăng ký lặp lại. [WHATWG DOM: gọi listener](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke)

```js
const bus = new EventTarget();
let calls = 0;

function onReady() {
  calls += 1;
}

bus.addEventListener("ready", onReady, { once: true });
bus.dispatchEvent(new Event("ready"));
bus.dispatchEvent(new Event("ready"));

console.log(calls); // 1
```

Trong ứng dụng, “một lần” cần một ranh giới nghiệp vụ rõ ràng. Một thông báo được gắn lại khi mở một view mới có thể được hiển thị một lần ở **mỗi phiên view**. Nếu yêu cầu là một lần cho cả tài khoản, đó là trạng thái nghiệp vụ khác, không giải quyết chỉ bằng option của listener.

Đừng dùng once thay cho cleanup. Nếu sự kiện mong đợi chưa xảy ra mà view đã đóng, lần đăng ký ấy vẫn cần được kết thúc.

Ví dụ sau chỉ ra việc thêm trùng không phải cập nhật once:

```js
const bus = new EventTarget();
let calls = 0;

function onTick() {
  calls += 1;
}

bus.addEventListener("tick", onTick);
bus.addEventListener("tick", onTick, { once: true });

bus.dispatchEvent(new Event("tick"));
bus.dispatchEvent(new Event("tick"));

console.log(calls); // 2: lần thêm trùng không sửa bản ghi đầu.

// Chuyển sang một đăng ký một lần, một cách tường minh.
bus.removeEventListener("tick", onTick);
bus.addEventListener("tick", onTick, { once: true });
```

Phần cuối tạo đăng ký mới để minh họa thay cấu hình. Trong ứng dụng thực, vẫn phải gỡ nó nếu chủ sở hữu kết thúc trước khi có tick.

### passive: không hủy hành vi mặc định

`passive: true` cho biết listener không hủy hành vi mặc định bằng `preventDefault()`. Nó không đưa callback sang background, không giảm số lần callback chạy và không làm một phép tính nặng trở nên nhẹ. Với các sự kiện cuộn bằng wheel hoặc thao tác chạm, giá trị mặc định có thể phụ thuộc loại sự kiện và target; nên khai báo ý định thay vì suy ra mọi listener có cùng mặc định. [MDN: passive listeners](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener#using_passive_listeners)

Nếu thực sự cần hủy một hành vi mặc định có thể hủy, listener phải không passive; `preventDefault()` không có tác dụng trong listener passive hoặc với sự kiện không cancelable. Gỡ listener và hủy hành vi mặc định cũng là hai việc khác nhau. [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Với nút tăng số trong bài này, không có lý do thêm mã can thiệp cuộn, chặn bàn phím toàn trang hoặc hủy hành vi mặc định. Dùng phần tử button có `type="button"` giúp thể hiện đúng hành vi ngay từ HTML.

### signal: thu hồi một nhóm có cùng vòng đời

Một `AbortController` có thể sở hữu các listener trên nhiều target. Truyền signal của nó khi thêm, rồi gọi `abort()` khi kết thúc nhóm. Listener gắn với signal đã bị abort sẽ không được thêm. [WHATWG DOM: signal trong đăng ký](https://dom.spec.whatwg.org/#concept-event-listener-add)

Cách này không thay đổi tiêu chí chống trùng. Đừng “chuyển quyền sở hữu” bằng cách gọi add lần nữa với callback và capture cũ nhưng signal mới. Muốn thay cấu hình hoặc chủ sở hữu, hãy kết thúc lần đăng ký cũ rồi tạo lần mới rõ ràng.

## 5. Phương thức của object, bind và handleEvent

Một phương thức được truyền riêng lẻ không tự mang theo object đứng trước nó trong biểu thức truy cập. Khi callback cần trạng thái instance, có thể dùng một bound function đã được giữ lại.

`bind()` tạo hàm mới. Hai lần bind cùng phương thức và cùng object không phải là một callback duy nhất. [MDN: Function.prototype.bind()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Function/bind)

Trong ví dụ sau, `button` là một nút đã tồn tại:

```js
class ActionCounter {
  constructor(button) {
    this.button = button;
    this.count = 0;
    this.disposed = false;
    this.onClick = this.onClick.bind(this);

    this.button.addEventListener("click", this.onClick);
  }

  onClick() {
    this.count += 1;
    console.log(this.count);
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;

    this.button.removeEventListener("click", this.onClick);
  }
}
```

Điểm cần tránh là viết một lần `this.onClick.bind(this)` khi thêm và một lần khác khi gỡ. Hãy tạo callback một lần cho instance rồi dùng lại nó. Arrow function lưu vào field cũng có thể phục vụ mục đích ấy; không cần đổi toàn bộ ứng dụng sang class chỉ để có một callback ổn định.

Một lựa chọn khác là đăng ký chính object có `handleEvent()`. Khi gỡ phải đưa lại **object đó**, không phải đưa riêng phương thức:

```js
const bus = new EventTarget();

const counter = {
  calls: 0,
  handleEvent(event) {
    this.calls += 1;
    console.log(event.type, this.calls);
  },
};

bus.addEventListener("tick", counter);
bus.dispatchEvent(new Event("tick")); // tick 1
bus.removeEventListener("tick", counter);
```

Hai mẫu đều có thể đúng. Hãy chọn mẫu làm ranh giới tạo và hủy dễ nhìn thấy. Với một tiện ích nhỏ, hàm cùng closure thường đã đủ.

## 6. Ví dụ hoàn chỉnh: một bộ đếm gắn và gỡ được nhiều phiên

Tình huống là một bảng đếm số lượt thử thao tác trong buổi học. Người dùng có thể gắn hành vi, tăng, đặt lại và gỡ hành vi mà vẫn giữ phần HTML trên trang.

Yêu cầu của bản mẫu:

1. Mỗi phiên có tối đa một bộ listener.
2. Gắn lại trong lúc phiên hiện tại còn sống không tạo callback mới.
3. Một lần bấm tăng chỉ tăng một đơn vị.
4. Gỡ bằng nút ngoài bảng hoặc phím Escape khi phiên đang hoạt động.
5. Gỡ nhiều lần không gây lỗi.
6. Sau khi gỡ, kết quả cuối vẫn nhìn thấy; một phiên mới bắt đầu từ 0.
7. Không gỡ listener của một thành phần khác.

**Đầu vào cố định:** HTML bên dưới có hai nút điều khiển vỏ trang, hai nút trong bộ đếm, một output và target window. Tải mới tự mở phiên 1 từ số 0; một phiên tạo đúng ba đăng ký, tất cả capture false.

**Đầu ra nghiệm thu:** Chuỗi “tăng hai lần → gắn thêm ba lần → tăng một lần → gỡ” phải để lại số 3; hai nút trong bảng bị disabled và listener của phiên đã được thu hồi. Gắn phiên tiếp theo phải đưa số về 0; một lần tăng sau đó cho số 1. Thông báo vòng đời phải phân biệt phiên đang sống với không có phiên.

**Ba quyết định thiết kế:** Rào chắn activeSession ngăn tạo closure mới khi đã có phiên; cleanup đóng trên đúng target/callback/capture thay vì truy vấn lại; listener của vỏ trang có tuổi thọ riêng để còn gắn lại được. Mỗi quyết định đều được thể hiện trong mã đầy đủ, không phải yêu cầu người đọc tự bổ sung.

**Nhánh biên:** Bấm gỡ hai lần liên tiếp phải không lỗi và không sửa số cuối; thiếu phần tử bắt buộc phải dừng bằng lỗi cấu trúc rõ ràng, không tiếp tục đăng ký một phần rồi để người học đoán nguyên nhân. Ví dụ kiểm tra phần tử trước khi thêm listener của phiên.

Tạo một file `index.html` với **toàn bộ** nội dung sau và mở trong trình duyệt hiện đại. Script module nằm cuối body. Không cần cài đặt gói hoặc tải tài nguyên ngoài:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vòng đời listener của bộ đếm</title>
  <style>
    body {
      max-width: 44rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    button {
      margin: 0.25rem;
      padding: 0.5rem 0.8rem;
      font: inherit;
    }

    section {
      margin-top: 1rem;
      padding: 1rem;
      border: 1px solid #777;
      border-radius: 0.5rem;
    }

    output {
      font-weight: 700;
    }

    :focus-visible {
      outline: 3px solid #1663bc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <h1>Bộ đếm có vòng đời rõ ràng</h1>
  <p>
    Có thể gắn và gỡ nhiều lần. Khi đang gắn, nhấn Escape
    để kết thúc phiên. Không có dữ liệu được lưu hoặc gửi đi.
  </p>

  <div aria-label="Điều khiển vòng đời">
    <button id="attach" type="button">Gắn hành vi</button>
    <button id="detach" type="button">Gỡ hành vi</button>
  </div>

  <p id="lifecycle" role="status">Chưa gắn.</p>

  <section id="counter" aria-labelledby="counter-title">
    <h2 id="counter-title">Lượt thử trong phiên</h2>
    <p>Số lượt: <output id="value" aria-live="polite">0</output></p>
    <button id="add" type="button" disabled>Tăng một</button>
    <button id="reset" type="button" disabled>Đặt lại</button>
  </section>

  <script type="module">
    const attachButton = document.querySelector("#attach");
    const detachButton = document.querySelector("#detach");
    const panel = document.querySelector("#counter");
    const lifecycle = document.querySelector("#lifecycle");

    if (
      !(attachButton instanceof HTMLButtonElement) ||
      !(detachButton instanceof HTMLButtonElement) ||
      !(panel instanceof HTMLElement) ||
      !(lifecycle instanceof HTMLElement)
    ) {
      throw new Error("Thiếu phần tử điều khiển trong trang mẫu.");
    }

    let activeSession = null;
    let sessionNumber = 0;

    function mountCounter(root, onEscape) {
      const addButton = root.querySelector("#add");
      const resetButton = root.querySelector("#reset");
      const value = root.querySelector("#value");

      if (
        !(addButton instanceof HTMLButtonElement) ||
        !(resetButton instanceof HTMLButtonElement) ||
        !(value instanceof HTMLOutputElement)
      ) {
        throw new Error("Cấu trúc bộ đếm không hợp lệ.");
      }

      let count = 0;
      let disposed = false;
      const capture = false;

      function render() {
        value.textContent = String(count);
      }

      function onAdd() {
        if (disposed) return;
        count += 1;
        render();
      }

      function onReset() {
        if (disposed) return;
        count = 0;
        render();
      }

      function onKeyDown(event) {
        if (!disposed && event.key === "Escape") {
          onEscape();
        }
      }

      addButton.disabled = false;
      resetButton.disabled = false;
      render();

      addButton.addEventListener("click", onAdd, capture);
      resetButton.addEventListener("click", onReset, capture);
      window.addEventListener("keydown", onKeyDown, capture);

      return function disposeCounter() {
        if (disposed) return;
        disposed = true;

        addButton.removeEventListener("click", onAdd, capture);
        resetButton.removeEventListener("click", onReset, capture);
        window.removeEventListener("keydown", onKeyDown, capture);

        addButton.disabled = true;
        resetButton.disabled = true;
      };
    }

    function startSession() {
      if (activeSession !== null) {
        lifecycle.textContent =
          "Phiên " + sessionNumber + " đang hoạt động; không gắn trùng.";
        return;
      }

      const dispose = mountCounter(panel, stopSession);
      sessionNumber += 1;
      activeSession = { dispose };

      lifecycle.textContent =
        "Đã gắn phiên " + sessionNumber + ". Mỗi lần bấm tăng một đơn vị.";
    }

    function stopSession() {
      if (activeSession === null) {
        lifecycle.textContent = "Không có phiên đang hoạt động để gỡ.";
        return;
      }

      const sessionToStop = activeSession;
      activeSession = null;
      sessionToStop.dispose();

      lifecycle.textContent =
        "Đã gỡ phiên " + sessionNumber + "; giữ lại kết quả cuối.";
    }

    // Hai listener này thuộc vỏ trang, không thuộc phiên bộ đếm.
    attachButton.addEventListener("click", startSession);
    detachButton.addEventListener("click", stopSession);

    startSession();
  </script>
</body>
</html>
```

### 6.1. Đường đi của quyền sở hữu

Vỏ trang giữ một biến `activeSession`. Khi biến này khác null, hàm gắn không tạo thêm phiên. Chính rào chắn này ngăn việc tạo nhiều closure `onAdd` chứ không trông chờ API nhận ra chúng “cùng làm một việc”.

Bên trong `mountCounter()`, ba listener cùng thuộc một phiên. Hàm cleanup giữ sẵn:

- Đúng hai phần tử button đã đăng ký.
- Đúng đối tượng window có listener bàn phím.
- Đúng ba hàm callback.
- Giá trị capture false không thay đổi.

Nhờ đó cleanup không phải truy vấn lại một phần tử có thể đã bị thay thế bằng node khác cùng id. Một node mới có cùng markup vẫn không phải target của đăng ký cũ.

Hai listener của nút gắn/gỡ nằm ngoài phiên. Nếu gỡ chúng cùng với phiên, người dùng sẽ không còn cách gắn lại bằng giao diện. Đây là lý do nên thiết kế các phạm vi sống khác nhau, thay vì thu gom mọi listener trên toàn trang vào cùng một hàm hủy.

Vỏ trang trong mẫu sống đến hết vòng đời tài liệu. Nếu tích hợp chính vỏ này vào một thành phần có thể tháo khỏi ứng dụng, thành phần đó phải có cleanup riêng cho `startSession` và `stopSession`, đồng thời kết thúc phiên đang sống.

### 6.2. Vì sao giữ cả cờ disposed lẫn thao tác gỡ?

Cờ `disposed` khiến cleanup gọi nhiều lần trở thành thao tác an toàn và làm các hàm của phiên biết mình đã kết thúc. Nhưng cờ không thay thế `removeEventListener()`.

Nếu chỉ đặt cờ mà không gỡ, target vẫn có callback không còn giá trị sử dụng. Trong một hệ thống lớn, rất nhiều callback “chạy rồi return” vẫn làm thiết kế khó chẩn đoán, giữ các tham chiếu không cần thiết và tăng công việc khi sự kiện tới.

Ngược lại, thao tác gỡ không thể quay ngược một callback đã chạy. Nếu callback đã tạo timer, request hoặc một công việc khác, công việc ấy cần hợp đồng hủy riêng. Mẫu bộ đếm cố ý chỉ thực hiện cập nhật đồng bộ, để có thể quan sát rõ việc quản lý đăng ký.

### 6.3. Kịch bản kiểm tra thủ công

Thực hiện một chuỗi sau khi tải lại trang:

| Thao tác | Kết quả cần thấy |
| --- | --- |
| Mở trang | Phiên 1 hoạt động, số lượt 0 |
| Bấm Tăng một hai lần | Số lượt 2 |
| Bấm Gắn hành vi ba lần | Vẫn là phiên 1, thông báo không gắn trùng |
| Bấm Tăng một một lần nữa | Số lượt 3, không phải 6 hoặc 7 |
| Bấm Gỡ hành vi | Số lượt giữ 3, hai nút trong bảng bị vô hiệu hóa |
| Bấm Gỡ hành vi lần nữa | Không lỗi, thông báo không có phiên để gỡ |
| Bấm Gắn hành vi | Phiên 2 hoạt động, số lượt 0 |
| Bấm Tăng một | Số lượt 1 |
| Nhấn Escape | Phiên 2 kết thúc, kết quả giữ 1 |

Phím Escape trong mẫu chỉ kết thúc bộ đếm đang sở hữu listener đó; mã không gọi `preventDefault()` và không có ý định thay một hệ thống quản lý dialog của cả ứng dụng. Khi tích hợp, hãy xác định thành phần nào được xử lý Escape để tránh nhiều view cùng đóng ngoài dự kiến.

Nút bị disabled là một lựa chọn trải nghiệm, **không phải bằng chứng tự đủ rằng đã gỡ listener**. Khi kiểm tra cleanup bằng Console, sau khi gỡ có thể phát một sự kiện tổng hợp trực tiếp lên nút:

```js
const addButton = document.querySelector("#add");
const value = document.querySelector("#value");
const before = value.textContent;

addButton.dispatchEvent(new Event("click"));

console.log(value.textContent === before); // true khi phiên đã gỡ.
```

Phép thử này kiểm tra đầu ra không đổi. Cờ disposed cũng có thể che việc quên gỡ ở một phiên cũ, vì vậy cần đối chiếu chính các lệnh remove trong cleanup; đừng chỉ nhìn một lần bấm không có tác dụng rồi kết luận không còn đăng ký.

## 7. Thu hồi cả nhóm bằng AbortController

Khi một view có nhiều đăng ký trên các target khác nhau, có thể dùng một controller cho **một lần mount** thay vì lặp danh sách remove. Một signal có thể được dùng cho nhiều thao tác trong cùng một phạm vi; khi đã abort, không dùng lại signal đó để tạo một phiên mới. [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal)

Ví dụ dưới đây là một trang thử riêng. Nó dùng hai listener, cùng được thu hồi khi bấm Gỡ. Phần tử HTML vẫn còn và vẫn có thể nhận nhập liệu, nhưng thông báo không còn được đồng bộ sau khi gỡ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nhóm listener dùng signal</title>
</head>
<body>
  <h1>Bản xem trước tiêu đề</h1>
  <p>
    <label for="title">Tiêu đề thử:</label>
    <input id="title" value="DOM">
  </p>
  <button id="clear" type="button">Xóa tiêu đề</button>
  <button id="stop" type="button">Gỡ đồng bộ</button>
  <p id="preview" role="status"></p>

  <script type="module">
    const input = document.querySelector("#title");
    const clearButton = document.querySelector("#clear");
    const stopButton = document.querySelector("#stop");
    const preview = document.querySelector("#preview");

    if (
      !(input instanceof HTMLInputElement) ||
      !(clearButton instanceof HTMLButtonElement) ||
      !(stopButton instanceof HTMLButtonElement) ||
      !(preview instanceof HTMLElement)
    ) {
      throw new Error("Thiếu phần tử của bản xem trước.");
    }

    function mountPreview(input, clearButton, preview) {
      const controller = new AbortController();
      let disposed = false;

      function render() {
        const title = input.value.trim();
        preview.textContent = title
          ? "Đang xem trước: " + title
          : "Chưa nhập tiêu đề.";
      }

      function onInput() {
        if (disposed) return;
        render();
      }

      function onClear() {
        if (disposed) return;
        input.value = "";
        render();
        input.focus();
      }

      input.addEventListener("input", onInput, {
        signal: controller.signal,
      });

      clearButton.addEventListener("click", onClear, {
        signal: controller.signal,
      });

      render();

      return function disposePreview() {
        if (disposed) return;
        disposed = true;
        controller.abort();

        preview.textContent =
          "Đã gỡ đồng bộ; thay đổi sau đây không cập nhật bản xem trước.";
      };
    }

    const disposePreview = mountPreview(input, clearButton, preview);

    // Listener này thuộc bộ điều khiển trang, không thuộc nhóm trên.
    stopButton.addEventListener("click", disposePreview, { once: true });
  </script>
</body>
</html>
```

Trong mẫu này, nút Xóa đặt `input.value` rồi gọi render trực tiếp. Không giả định việc gán value bằng JavaScript tự phát ra input như khi người dùng gõ. Sau khi gỡ, gõ vào ô hoặc bấm Xóa không được làm bản xem trước thay đổi.

Nếu muốn có nút Gắn lại, nút đó phải gọi **một lần mountPreview mới**, nhận cleanup mới và kết thúc lần cũ trước. Không kéo controller ra biến dùng vĩnh viễn rồi abort một lần và chờ nó hoạt động lại.

Signal chỉ thu hồi những listener thực sự được gắn với nó. Nó không tự tìm mọi listener trong DOM con, không hủy những handler do thư viện khác tạo và không tự xóa HTML. Đây là một cách tổ chức tài nguyên, không phải lệnh “đóng toàn bộ thành phần” thay cho thiết kế ứng dụng.

### Kiểm tra trường hợp signal đã kết thúc

Một phép thử riêng trong trình duyệt:

```js
const bus = new EventTarget();
const controller = new AbortController();
let calls = 0;

controller.abort();

bus.addEventListener("tick", () => {
  calls += 1;
}, { signal: controller.signal });

bus.dispatchEvent(new Event("tick"));
console.log(calls); // 0
```

Nếu một view mới im lặng dù selector và callback đúng, hãy kiểm tra xem có vô tình tái sử dụng signal đã aborted hay không.

## 8. Thay đổi listener khi sự kiện đang được xử lý

Đôi khi callback tự gỡ mình, hoặc một callback dọn thành phần trong khi đang có các listener khác. Khi listener bị gỡ trước lượt gọi của nó trong quá trình phân phối, nó không được gọi ở lượt ấy. Gỡ không dừng phần lệnh của callback đã bắt đầu chạy. [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener)

Phép thử dùng target độc lập, không có đường lan truyền DOM:

```js
const bus = new EventTarget();
const log = [];

function first() {
  log.push("first");
  bus.removeEventListener("tick", second);
}

function second() {
  log.push("second");
}

bus.addEventListener("tick", first);
bus.addEventListener("tick", second);
bus.dispatchEvent(new Event("tick"));

console.log(log.join(", ")); // first

bus.removeEventListener("tick", first);
```

Đừng mở rộng kết quả này thành quy tắc “một sự kiện không thể thấy listener được thêm trong lúc xử lý”. Với một cây DOM, các target và các lượt capture/bubble là những điểm xử lý khác nhau. Cách an toàn trong mã ứng dụng thường là tránh dùng thứ tự thêm/gỡ giữa chừng như một cơ chế điều phối nghiệp vụ; hãy dùng trạng thái và vòng đời rõ ràng.

Đặc biệt, việc tháo một view không đồng nghĩa mọi hàm của view đang chạy lập tức biến mất khỏi stack. Một callback đã bắt đầu có thể vẫn còn các lệnh sau cleanup. Nếu cleanup có thể xảy ra do gọi sang mã khác, thiết kế callback nên kiểm tra quyền sở hữu trước khi tiếp tục ghi trạng thái.

## 9. Listener bất đồng bộ cần một hợp đồng kết thúc riêng

Một callback có thể bắt đầu xử lý rồi chờ. Gỡ listener chỉ ngăn những lượt gọi về sau; nó không tự hủy công việc đã bắt đầu.

Hãy xét một nút tạo bản xem trước chậm. Yêu cầu bổ sung là kết quả của lần gắn đã đóng không được ghi vào UI. Hàm dưới đây giả định `button` và `output` là các phần tử hợp lệ, do bên gọi sở hữu:

```js
function mountDelayedPreview(button, output) {
  let disposed = false;
  let timer = null;
  let generation = 0;

  function onClick() {
    if (disposed) return;

    generation += 1;
    const ownGeneration = generation;

    if (timer !== null) {
      clearTimeout(timer);
    }

    output.textContent = "Đang tạo bản xem trước...";

    timer = setTimeout(() => {
      timer = null;

      if (disposed || ownGeneration !== generation) {
        return;
      }

      output.textContent = "Bản xem trước của lượt mới nhất đã sẵn sàng.";
    }, 400);
  }

  button.addEventListener("click", onClick);

  return function dispose() {
    if (disposed) return;
    disposed = true;
    generation += 1;

    button.removeEventListener("click", onClick);

    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  };
}
```

Bốn trăm mili giây là độ trễ mô phỏng của bài, không phải cam kết timer luôn chạy chính xác sau khoảng ấy. Điểm cần quan sát là: bấm hai lần nhanh chỉ để lượt mới nhất công bố kết quả; cleanup trước khi timer chạy không để kết quả đến muộn ghi UI.

Ở đây timer là tài nguyên riêng nên cleanup gọi `clearTimeout()`. Nếu thay timer bằng Fetch, phải thiết kế hủy request và xử lý kết quả/lỗi tương ứng, không chỉ gỡ click listener. Không nên suy luận signal truyền cho addEventListener tự động truyền tiếp vào mọi công việc callback tạo ra.

Mẫu này không làm vô hiệu hóa nút sau cleanup vì hàm chỉ sở hữu đăng ký và timer. Việc đổi trạng thái giao diện của nút thuộc hợp đồng tích hợp; hãy quyết định rõ thay vì để nhiều thành phần cùng sửa disabled của cùng một nút.

## 10. Cleanup và bộ nhớ: chẩn đoán bằng đường giữ tham chiếu

Không có quy tắc đơn giản “remove node luôn gỡ mọi tài nguyên”, cũng không có quy tắc “mọi node có listener đều chắc chắn bị rò bộ nhớ”.

Khi cả một cây DOM cùng các closure không còn được bất kỳ đường tham chiếu sống nào giữ lại, việc có listener trên node không tự nó chứng minh một lỗi rò bộ nhớ. Ngược lại, đăng ký trên target sống lâu như window hoặc document có thể khiến callback tiếp tục sống cùng những dữ liệu nó giữ.

Trong mẫu bộ đếm, window là target bàn phím sống lâu hơn phiên. Cleanup chủ động gỡ `onKeyDown` khi kết thúc phiên, chứ không chờ việc thay đổi DOM quyết định giúp mình.

Một quy trình chẩn đoán thực tế:

1. Xác định ai đã gọi hàm mount và khi nào phải kết thúc nó.
2. Liệt kê target sống lâu hơn view: window, document, nguồn sự kiện dùng chung.
3. Kiểm tra cleanup có đúng tham chiếu callback và capture không.
4. Kiểm tra còn công việc phụ nào được callback tạo ra.
5. Mở/gỡ view nhiều lần rồi đo hành vi: một thao tác có tạo đúng một tác dụng không?
6. Nếu nghi rò bộ nhớ, dùng công cụ bộ nhớ của trình duyệt và kiểm tra đường giữ tham chiếu; không kết luận từ một con số tăng ngắn hạn.

Việc browser có thể dọn bộ nhớ không thay thế yêu cầu vòng đời nghiệp vụ. Một listener còn sống và gửi cập nhật vào view đã đóng là lỗi hành vi ngay cả khi bộ nhớ chưa trở thành vấn đề.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gỡ bằng một arrow mới có phần thân giống hệt | Hai object hàm khác nhau; listener cũ vẫn nhận sự kiện | Lưu callback vào biến hoặc closure của phiên rồi dùng chính giá trị đó cho remove |
| Cleanup bỏ capture của đăng ký true | Remove mặc định tìm capture false nên không khớp | Giữ capture đã chọn; dùng `removeEventListener(type, callback, true)` cho đăng ký đó |
| Gọi add lại để chuyển once hoặc signal | Bộ ba trùng bị bỏ qua; cấu hình cũ không được cập nhật | Kết thúc đăng ký cũ rồi thêm lại với cấu hình và chủ sở hữu mới |
| Gắn view nhiều lần và trông chờ chống trùng | Mỗi mount tạo closure mới, một thao tác gây nhiều cập nhật | Kiểm tra phiên đang sống hoặc dispose phiên cũ trước mount mới |
| Thêm và gỡ bằng hai lần bind | Mỗi lần bind trả về hàm mới nên không tìm thấy callback ban đầu | Bind một lần trên instance, lưu và dùng lại; hoặc đăng ký object handleEvent ổn định |
| Mở lại bằng controller đã abort | Signal không quay về trạng thái ban đầu; listener mới không được thêm | Tạo controller trong mỗi lần mount, không tái dùng controller kết thúc |
| Đã gỡ click nhưng timer cũ vẫn đổi output | Remove chỉ ngăn lượt gọi listener sau này; tác vụ đã tạo sống riêng | Hủy timer và kiểm tra disposed/generation trước khi công bố kết quả |
| Dùng passive như cách làm callback nặng chạy nền | Passive không đổi luồng thực thi; preventDefault bên trong không hủy được mặc định | Giảm việc trong callback; chọn passive theo hợp đồng hủy hành vi, không theo tên gọi “nhẹ” |
| Gỡ cả bộ điều khiển trang khi chỉ muốn kết thúc một phiên | Tuổi thọ vỏ trang bị trộn với phiên; không còn nút gắn lại | Tách cleanup từng phạm vi; mỗi phạm vi chỉ thu hồi những đăng ký nó sở hữu |

## Bài thực hành

Mỗi bài dưới đây độc lập; bắt đầu bằng một lần tải trang mới hoặc target thử nghiệm mới.

### Bài 1. Chứng minh danh tính callback

Tạo hai EventTarget độc lập, mỗi target có biến đếm riêng bắt đầu từ 0, rồi so sánh hai cách đăng ký:

- Cách A: gọi add hai lần với cùng một hàm đã giữ.
- Cách B: gọi add hai lần, mỗi lần dùng một arrow function mới cùng làm tăng biến đếm.

Mỗi target có biến đếm riêng bắt đầu bằng 0. Phát một tick ở từng target; đầu ra cần nêu hai số đếm, sau đó gỡ các callback đã giữ và phát thêm một tick để chứng minh số không tăng nữa. Dự đoán trước khi chạy. Giải thích vì sao phần thân giống nhau không giúp gỡ callback của cách B nếu không lưu tham chiếu.

### Bài 2. Sửa cleanup capture

Trong một trang thử, gắn listener click trên nút với capture true nhưng cleanup bỏ đối số thứ ba. Đầu ra cần có lệnh cleanup đã sửa và một phép thử chứng minh callback không được gọi thêm sau khi gỡ. Sửa mà không đổi callback, không thay node và không tải lại trang. Giải thích vì sao thêm passive false vào lệnh gỡ nhưng bỏ capture vẫn chưa sửa đúng lỗi.

### Bài 3. Mở lại view mười lần

Dùng trang bộ đếm ở mục 6:

1. Tải lại trang; phiên 1 đã hoạt động, số đếm bằng 0.
2. Ở mỗi phiên bấm Tăng một đúng một lần; ở chín phiên đầu bấm Gỡ rồi Gắn để sang phiên tiếp.
3. Giữ phiên thứ mười đang sống; đầu ra cần là số 1 và một lần tăng chỉ có một tác dụng.
4. Bấm Gắn ba lần rồi Tăng một lần; đầu ra cần là 2, không tạo phiên mới.

Nêu rõ rào chắn nào ngăn tạo phiên mới và những đăng ký nào vẫn thuộc vỏ trang. Không đổi callback thành biến toàn cục chỉ để khiến add chống trùng.

### Bài 4. Thiết kế nút Gắn lại cho bản xem trước

Từ trang signal ở mục 7, thêm nút Gắn lại. Mỗi lần gắn mới phải có controller mới; cleanup cũ phải được gọi trước. Sau khi gỡ, nhập văn bản không đổi bản xem trước; sau khi gắn lại, bản xem trước phải đọc ngay giá trị hiện có trong ô.

Viết ra chính sách cho thao tác gắn liên tiếp: bỏ qua khi đang sống, hoặc kết thúc cũ rồi tạo mới. Chọn một chính sách và làm cho thông báo giao diện khớp với nó.

### Bài 5. Dừng trước kết quả đến muộn

Tạo hai nút Chạy và Gỡ cùng một output để gọi `mountDelayedPreview()` ở mục 9. Bấm Chạy rồi gỡ trước khi timer được thực thi. Sau khi chờ lâu hơn độ trễ mô phỏng, output không được nhận thông báo hoàn thành từ phiên đã gỡ.

Giải thích vì sao chỉ remove click listener không đáp ứng yêu cầu này và vì sao cờ disposed không phải lý do để bỏ thao tác clearTimeout.


<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Kết quả là A = 1 và B = 2 sau một tick, với biến đếm ban đầu bằng 0 ở mỗi target. Mã sau là một phép thử độc lập; chạy cả khối trong Console, không ghép từng dòng với fixture trước:

```js
(() => {
  const a = new EventTarget();
  const b = new EventTarget();
  let countA = 0;
  let countB = 0;
  const same = () => { countA += 1; };
  const first = () => { countB += 1; };
  const second = () => { countB += 1; };

  a.addEventListener("tick", same);
  a.addEventListener("tick", same);
  b.addEventListener("tick", first);
  b.addEventListener("tick", second);
  a.dispatchEvent(new Event("tick"));
  b.dispatchEvent(new Event("tick"));
  console.log(countA, countB); // 1 2

  a.removeEventListener("tick", same);
  b.removeEventListener("tick", first);
  b.removeEventListener("tick", second);
  a.dispatchEvent(new Event("tick"));
  b.dispatchEvent(new Event("tick"));
  console.log(countA, countB); // vẫn 1 2
})();
```

Lần thêm trùng không tạo “hai vé cần gỡ hai lần”. Cách B có hai object hàm nên tạo hai đăng ký; trong lời giải đã lưu cả hai để gỡ. Nếu viết inline rồi không giữ tham chiếu, một arrow mới không thay thế được danh tính đã mất.

### Đáp án bài 2

Với đúng button và onRun đã thêm ở bài tập, sửa cleanup thành:

```js
button.removeEventListener("click", onRun, true);
```

Hoặc truyền `{ capture: true }`. Không tạo lại onRun và không đổi node. Sau cleanup, phát một click trên nút cũ: số lần gọi của callback đang xét không tăng. `{ passive: false }` mà không có capture vẫn được làm phẳng thành capture false nên chưa khớp; passive không phải khóa tìm kiếm của remove.

### Đáp án bài 3

Tải lại trang mẫu mục 6; phiên 1 đã được mở tự động. Thực hiện đúng mười phiên như sau: ở mỗi phiên bấm Tăng một đúng một lần; ở chín phiên đầu bấm Gỡ rồi Gắn để sang phiên kế. Ở phiên thứ mười, chưa gỡ, output phải là 1. Bấm Gắn ba lần rồi Tăng một: output phải là 2, không tăng thêm theo số lần bấm Gắn.

activeSession khác null khiến startSession return trước mountCounter nên không tạo thêm closure. onAdd, onReset và onKeyDown thuộc phiên; startSession/stopSession gắn vào hai nút ngoài bảng thuộc vỏ trang. Khi gỡ phiên cuối, số 2 được giữ, hai nút của bảng disabled, phím Escape của phiên đã được gỡ. Đây là kiểm tra vòng đời chứ không phải đếm một callback toàn cục dùng chung cho mọi phiên.

### Đáp án bài 4

Chọn chính sách **kết thúc cũ rồi gắn mới** khi bấm Gắn lại. Trong HTML của mục 7, thêm nút sau bên cạnh nút Gỡ:

```html
<button id="remount" type="button">Gắn lại đồng bộ</button>
```

Giữ nguyên mountPreview và phần truy vấn/kiểm tra đầu script. Thay đoạn từ `const disposePreview = mountPreview(input, clearButton, preview);` cùng listener stopButton ở cuối script bằng toàn bộ phần tích hợp sau; không giữ listener once cũ:

```js
const remountButton = document.querySelector("#remount");
if (!(remountButton instanceof HTMLButtonElement)) {
  throw new Error("Thiếu nút gắn lại bản xem trước.");
}

let disposeCurrent = null;

function stopPreview() {
  if (disposeCurrent === null) return;
  const oldDispose = disposeCurrent;
  disposeCurrent = null;
  oldDispose();
}

function restartPreview() {
  stopPreview();
  disposeCurrent = mountPreview(input, clearButton, preview);
}

stopButton.addEventListener("click", stopPreview);
remountButton.addEventListener("click", restartPreview);
restartPreview();
```

Mỗi lần gọi mountPreview tạo controller mới và render ngay giá trị ô hiện tại. Sau Gỡ, nhập văn bản không đổi preview; Gắn lại hiển thị văn bản mới ngay, không phải chờ input tiếp theo. Bấm Gắn lại liên tục vẫn chỉ còn một nhóm, vì nhóm cũ đã abort trước nhóm mới. Hai listener của stop/remount thuộc vỏ trang và sống đến hết tài liệu; nếu vỏ này có thể tháo khỏi ứng dụng, cần cleanup riêng cho chúng và gọi stopPreview.

### Đáp án bài 5

Tạo một trang HTML thử riêng, đặt các phần tử dưới đây trong body. Ngay sau chúng, thêm script module chứa nguyên hàm mountDelayedPreview ở mục 9, tiếp theo là mã tích hợp JavaScript bên dưới. Cách ghép này dùng lại hàm đã học, không thay thân hàm.

```html
<button id="run-preview" type="button">Chạy</button>
<button id="stop-preview" type="button">Gỡ</button>
<output id="result-preview" aria-live="polite"></output>
```

```js
const runButton = document.querySelector("#run-preview");
const stopButton = document.querySelector("#stop-preview");
const output = document.querySelector("#result-preview");
if (
  !(runButton instanceof HTMLButtonElement) ||
  !(stopButton instanceof HTMLButtonElement) ||
  !(output instanceof HTMLOutputElement)
) {
  throw new Error("Thiếu phần tử cho phép thử kết quả muộn.");
}
const dispose = mountDelayedPreview(runButton, output);
stopButton.addEventListener("click", dispose, { once: true });
```

Bấm Chạy rồi Gỡ trước lượt timer: output giữ dòng đang tạo, không chuyển sang sẵn sàng từ phiên cũ. Nếu muốn có dòng “Đã dừng”, vỏ tích hợp có thể ghi sau dispose, nhưng không để timer cũ ghi đè nó. Thử riêng lần khác, bấm Chạy hai lần trước lượt timer: chỉ lượt mới nhất được công bố.

Remove ngăn click mới nhưng không hủy timer có sẵn. disposed là rào chắn quyền cập nhật; clearTimeout chủ động thu hồi tài nguyên còn chờ, tránh để công việc vô ích chạy chỉ để return. Giữ cả hai giúp hợp đồng kết thúc rõ ràng khi thay đổi phần triển khai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai arrow có phần thân giống nhau không phải cùng callback? Một arrow lưu vào const có gỡ được không?
2. Có cần truyền lại chính object options đã dùng lúc add không? Những giá trị nào thực sự phải khớp?
3. Khi thêm trùng một callback đang có với once true, rồi phát hai sự kiện, cấu hình cũ có bị chuyển sang once không? Vì sao?
4. Nếu sự kiện chưa tới nhưng view đã đóng, once có thay thế cleanup được không? Signal đã abort có dùng lại cho view mới được không?
5. Passive có đưa callback ra khỏi luồng chính hoặc giảm số lần được gọi không? Gọi preventDefault trong listener passive có hủy được hành vi mặc định không?
6. Remove một listener có dừng callback đang chạy và mọi timer nó đã tạo không? Vì sao disabled không đủ chứng minh đăng ký đã bị thu hồi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mỗi biểu thức hàm được đánh giá tạo một object hàm riêng; phần thân giống không làm danh tính bằng nhau. Arrow lưu vào const gỡ được nếu dùng đúng tham chiếu đó cùng target, type và capture.
2. Không cần cùng object options. Cần đúng target, tên sự kiện, callback và giá trị capture; once/passive/signal không phải khóa tra của remove.
3. Không. Lần thêm trùng không cập nhật bản ghi đang có. Nếu bản đầu không once, hai lần phát vẫn gọi hai lần; phải gỡ rồi thêm để đổi cấu hình.
4. Không ở cả hai tình huống. Once chỉ thu hồi lúc đăng ký được gọi; chủ sở hữu đóng sớm vẫn cần cleanup. Signal đã abort không trở lại trạng thái chưa abort nên phiên mới phải có controller mới.
5. Không. Passive là cam kết không hủy mặc định, không phải cơ chế chuyển luồng hay giảm tần suất. preventDefault bên trong không hủy được hành vi mặc định.
6. Không. Remove ngăn các lượt gọi sau; callback đã bắt đầu và tác vụ đã tạo có vòng đời riêng. Disabled ảnh hưởng tương tác nút, không chứng minh callback đã bị remove; cần kiểm tra đường cleanup và hành vi khi phát sự kiện phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi lần mount có chủ sở hữu, phạm vi và điểm gọi cleanup xác định.
- [ ] Callback dùng khi remove chính là giá trị đã dùng khi add, kể cả bind/handleEvent.
- [ ] Target được giữ là node cũ đã đăng ký, không chỉ node mới có cùng id.
- [ ] Capture được giữ đúng giá trị lúc add; không bị đổi theo object options dùng chung.
- [ ] Gắn lại khi phiên còn sống tuân thủ chính sách rõ ràng và không nhân đôi tác dụng.
- [ ] Gọi cleanup hai lần không lỗi, không ảnh hưởng phiên hoặc thành phần khác.
- [ ] Once chưa được gọi vẫn được thu hồi nếu view kết thúc sớm.
- [ ] Mỗi phiên dùng controller mới; thử signal đã abort không tạo đăng ký mới.
- [ ] Passive phù hợp hợp đồng hủy mặc định, không được dùng như lời hứa tối ưu callback.
- [ ] Timer/request do callback tạo có đường kết thúc riêng và rào chắn kết quả muộn.
- [ ] Có kiểm tra hành vi sau gỡ; không kết luận chỉ từ nút disabled hay một số đo bộ nhớ.
- [ ] Listener của vỏ giao diện có cleanup riêng nếu vỏ đó cũng có thể bị tháo.

## 11. Điều cần giữ lại

Câu hỏi hữu ích trước mỗi lần viết addEventListener không chỉ là “sự kiện gì?”, mà còn là:

- Target cụ thể nào nhận đăng ký?
- Tôi đang giữ callback nào?
- Capture của đăng ký là gì?
- Đăng ký thuộc phiên nào, kết thúc ở đâu?
- Callback có tạo công việc sống lâu hơn lượt gọi của nó không?

Một thiết kế tốt có đường thêm và đường thu hồi nhìn thấy được cạnh nhau. Dùng removeEventListener khi muốn kiểm soát từng đăng ký; dùng signal khi một nhóm thật sự có chung phạm vi sống. Trong cả hai trường hợp, giữ sự khác biệt giữa **thu hồi listener**, **kết thúc công việc đã bắt đầu** và **cập nhật trạng thái giao diện**.

## Tài liệu tham khảo

- [WHATWG DOM — thêm event listener](https://dom.spec.whatwg.org/#concept-event-listener-add): nguồn chuẩn về bộ ba chống trùng, signal đã aborted và thuật toán thêm.
- [WHATWG DOM — gọi listener](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke): đối chiếu thời điểm xử lý once trong lượt gọi.
- [MDN — addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): cú pháp, dạng callback và lựa chọn options; xem riêng phần passive khi xử lý wheel hoặc thao tác chạm.
- [MDN — removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): tra cách khớp capture và hành vi khi gỡ trong lúc phân phối.
- [MDN — AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): đọc trạng thái kết thúc của signal và cách tổ chức thao tác có thể hủy.
- [MDN — Function.prototype.bind()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Function/bind): hiểu vì sao bind tạo callback mới cần được giữ.
- [MDN — Event.currentTarget](https://developer.mozilla.org/en-US/docs/Web/API/Event/currentTarget): phân biệt target của đăng ký với phần tử phát sinh sự kiện.
- [MDN — Event.preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): phân biệt hủy hành vi mặc định với việc gỡ listener.
