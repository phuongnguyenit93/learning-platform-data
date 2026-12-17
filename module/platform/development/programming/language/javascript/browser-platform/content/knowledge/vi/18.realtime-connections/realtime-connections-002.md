# Nhận sự kiện máy chủ với EventSource

> **Trọng tâm bài học:** Nhận cập nhật có tên bằng EventSource mà vẫn tách trạng thái nguồn, hợp đồng dữ liệu và quyền công bố của từng phiên. **Nguyên tắc cốt lõi:** Chỉ áp dụng bản hợp lệ thuộc phiên hiện tại, giữ rõ nhãn dữ liệu cũ và thu hồi listener cùng nguồn khi kết thúc sử dụng.

## Mục tiêu học tập

- Phân biệt trạng thái CONNECTING, OPEN, CLOSED với các kết quả parse, schema, giao lặp và version cũ.
- Chọn đúng listener cho message mặc định, course-update và sự kiện kết thúc do ứng dụng định nghĩa.
- Thiết kế đường nhận nguyên tử: kiểm ID/schema, đối chiếu bản lặp và version trước khi thay bảng.
- Kiểm chứng guard quyền sở hữu bằng một callback đã lưu từ phiên bị dừng, không chỉ bằng nguồn đã close.
- Đối chiếu số liệu của ba kịch bản đóng và chính sách ngân sách 24 ID mà không nhầm với giới hạn nền tảng.
- Báo cáo riêng kiểm thử controller/DOM giả với những hành vi native SSE, HTTP và công nghệ hỗ trợ chưa được thử.

Một trang danh mục có thể cần biết số chỗ còn lại của khóa học mà không yêu cầu người đọc tải lại cả trang. Nếu thay đổi chủ yếu đi từ dịch vụ về trình duyệt, Server-Sent Events (SSE) là một lựa chọn để cân nhắc. EventSource là giao diện JavaScript nhận luồng đó.

Điều khó không nằm ở việc đăng ký một callback. Ứng dụng còn phải quyết định ai sở hữu kết nối, dữ liệu nào được chấp nhận, có thể hiện lại dữ liệu cũ hay không và lúc nào phải đóng nguồn. Bài này xây dựng các quyết định ấy bằng một phòng thử **hoàn toàn ngoại tuyến**: không tạo EventSource thật, không mở socket, không gọi dịch vụ, không dùng tài khoản hoặc cookie.

## Bối cảnh và kiến thức cần có

Bài đi từ định dạng SSE tới sự kiện JavaScript, rồi tới quyền áp dụng một bản cập nhật trong controller. Việc nền tảng nối lại chỉ giải quyết một phần cơ chế nhận; hợp đồng dữ liệu và cách đồng bộ khi thiếu bản vẫn cần quyết định riêng.

Bạn cần biết hàm, closure, object, Map, JSON, addEventListener và thao tác DOM cơ bản. Không cần cài thư viện hoặc có máy chủ để chạy bài thực hành.

## 1. Bắt đầu từ một hợp đồng nhận, không phải từ một vòng lặp

SSE phù hợp với các cập nhật một chiều như thông báo thay đổi danh mục. EventSource không có phương thức send cho thông điệp nghiệp vụ chiều ngược lại. Nhu cầu gửi thao tác của người dùng phải có hợp đồng riêng, không được ngầm ghép vào luồng nhận. Đây là khác biệt quan trọng so với mô hình trao đổi hai chiều của WebSocket. [MDN: EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource)

Trong phòng thử này, mọi dữ liệu đều là hư cấu:

- Có hai khóa học cố định: dom và events.
- Tên hiển thị nằm sẵn trong trang, không lấy từ sự kiện.
- Mỗi khóa bắt đầu ở version 0, số chỗ chưa biết.
- Một cập nhật hợp lệ chứa đúng ba trường: courseId, version và seats.
- Luồng có số bước hữu hạn. Nút “Giao bước tiếp” quyết định thời điểm giao sự kiện.
- Việc “mở lại” sau Dừng tạo phiên mô phỏng mới, trở về dữ liệu ban đầu. Đây không phải tiếp tục từ cursor cũ.

Tách hai câu hỏi: **nguồn đang kết nối thế nào** và **dữ liệu mới đã đạt hợp đồng chưa**. Một kết nối OPEN vẫn có thể giao bản ghi không phù hợp; một kết nối tạm gián đoạn vẫn có thể để người dùng đọc dữ liệu đã nhận trước đó, miễn trang ghi rõ đó là dữ liệu giữ lại.

Bài chọn giữ bảng dữ liệu trong lúc nối lại và sau khi dừng. Nhãn trạng thái luôn mô tả việc không còn nhận trực tiếp, tránh tạo cảm giác bảng vẫn đang cập nhật.

## 2. API nền tảng và những điều không nên suy thêm

### 2.1. Ba readyState

| Giá trị | Tên | Cách đọc |
| --- | --- | --- |
| 0 | CONNECTING | Chưa mở được hoặc đang chờ thiết lập lại |
| 1 | OPEN | Kết nối đang mở để nhận sự kiện |
| 2 | CLOSED | Không mở và đối tượng không tiếp tục nối lại |

Đây là trạng thái của nguồn, không phải enum nghiệp vụ. “Đã đủ chỗ”, “danh mục cũ” hay “cần đăng nhập” không suy ra trực tiếp từ một số readyState. Đặc tả cũng phân biệt thiết lập lại với thất bại kết nối cuối cùng. [WHATWG HTML: EventSource](https://html.spec.whatwg.org/multipage/server-sent-events.html#the-eventsource-interface)

Một callback error không cung cấp cho ứng dụng một Response để đọc status, headers hoặc body. Không nên hiển thị “HTTP 401” hay “máy chủ hỏng” chỉ vì error chạy. Nhãn trung thực có thể là “Nguồn đang nối lại” khi trạng thái là CONNECTING, hoặc “Nguồn đã đóng” khi trạng thái là CLOSED.

### 2.2. Ghi nhớ hình dạng mà không chạy mạng

Đoạn dưới chỉ là ghi chú chữ về giao diện, **không phải phần mã phải thực thi**:

```text
EventSource(url, { withCredentials: boolean })
source.addEventListener("open", handler)
source.addEventListener("message", handler)
source.addEventListener("course-update", handler)
source.addEventListener("error", handler)
source.readyState
source.close()
```

Constructor của EventSource thật bắt đầu cơ chế nhận từ URL. Trong demo, một factory không nhận URL trả về nguồn giả có cùng nhóm phương thức mà controller cần. Nhờ vậy có thể kiểm tra quyền cập nhật mà không tạo kết nối.

Tùy chọn withCredentials không phải chỗ truyền tên đăng nhập hoặc header tùy ý. EventSource chuẩn không có options method, body hoặc headers như fetch. Giá trị withCredentials false cũng **không** có nghĩa là mọi loại thông tin xác thực luôn bị bỏ trên mọi yêu cầu: quan hệ origin và cơ chế nền vẫn quan trọng. Bài không dùng credentials ở bất kỳ bước nào. Không chèn bí mật vào URL để bù cho một tùy chọn không tồn tại. Khi tích hợp thật, cần thiết kế cùng phía dịch vụ, không đổi cấu hình trình duyệt để né chính sách truy cập. [MDN: Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)

### 2.3. Đóng là một thao tác chủ động

close dừng cơ chế nhận của đối tượng và đặt trạng thái CLOSED; gọi lại trên nguồn đã đóng không tạo một lần nối mới. Muốn mở một đối tượng mới phải có quyết định mới của ứng dụng. Cũng đừng đợi close phát một sự kiện đóng riêng để cập nhật giao diện. Controller của bài tự công bố trạng thái Dừng sau khi đóng nguồn. [MDN: close](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/close)

Khi một màn hình không còn dùng nguồn, hãy thu hồi quyền xử lý, gỡ listener và close. Chỉ làm mất một biến tham chiếu không diễn đạt đầy đủ ý định ngừng nhận.

## 3. Định dạng trên dây và dữ liệu của MessageEvent

Phần này mô tả hợp đồng chuẩn, không xây bộ phân tích SSE trong JavaScript.

Một bản ghi SSE minh họa có dạng văn bản:

```text
id: course-dom-1
event: course-update
data: {"courseId":"dom","version":1,"seats":12}

```

Dòng trống kết thúc khối. Dữ liệu được mã hóa UTF-8, dịch vụ khai báo text/event-stream. Trường event chọn tên sự kiện; không có tên riêng thì sự kiện thuộc loại message. Nhiều dòng data được nối bằng ký tự xuống dòng, vì vậy không thể coi một chunk mạng hoặc một dòng byte bất kỳ là một sự kiện hoàn chỉnh. Trình duyệt xử lý lớp định dạng trước khi giao MessageEvent. [WHATWG HTML: parsing and interpreting](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream)

Tại callback course-update, ứng dụng quan tâm:

| Trường | Vai trò trong bài |
| --- | --- |
| data | Chuỗi cần JSON.parse rồi kiểm tra cấu trúc |
| lastEventId | Định danh sự kiện từ nguồn, không phải version của khóa học |
| type | Phân luồng handler: message khác course-update |
| origin | Metadata nguồn của sự kiện thật, không thay cho xác thực nội dung |

Một listener message không nhận thay mọi sự kiện có tên. Nếu nguồn dùng event: course-update, phải đăng ký đúng tên đó. Ngược lại, không nên coi mọi message mặc định là một bản cập nhật khóa học.

SSE id là chuỗi, không phải số thứ tự tăng dần bắt buộc. Không so sánh hai id bằng lớn hơn/nhỏ hơn để suy ra độ mới. Trường version trong JSON của bài là **quy ước ứng dụng**: số nguyên tăng theo từng khóa, không phải khả năng do SSE cung cấp.

Bài dùng các ID dễ đọc cho việc đối chiếu. Quy tắc chỉ nhận chữ thường/số/gạch nối và độ dài 1–40 là giới hạn fixture, không phải toàn bộ miền giá trị id mà SSE chuẩn cho phép.

## 4. Kết nối lại, trùng lặp và giới hạn lời hứa

Đối với đối tượng thật, cơ chế nối lại thuộc nền tảng. Chương trình không nên cứ thấy error lại tạo thêm một EventSource rồi bỏ nguồn cũ. Làm vậy có thể tạo nhiều chủ sở hữu cùng giao dữ liệu.

Trình duyệt có cơ chế mang Last-Event-ID khi thiết lập lại từ cùng đối tượng. Nhưng việc dịch vụ lưu lịch sử đủ lâu, hiểu cursor ra sao và phát lại khoảng nào vẫn là hợp đồng của hệ thống. Một đối tượng mới không tự thừa hưởng vị trí từ đối tượng cũ. HTTP 204 là một cách phía dịch vụ yêu cầu ngừng nối lại; callback error không cho mã HTTP ấy để ứng dụng tự đọc. [WHATWG HTML: processing model và Last-Event-ID](https://html.spec.whatwg.org/multipage/server-sent-events.html#processing-model-9)

Vị trí của transport và lastAppliedId trong giao diện là hai thứ khác nhau. Trình duyệt có thể cập nhật ID theo luồng trước khi ứng dụng chấp nhận JSON; việc decoder bỏ một bản không tự yêu cầu dịch vụ giao lại bản ấy. lastAppliedId ở đây chỉ ghi nhận ID của bản cuối đã áp dụng, không phải acknowledgement gửi đi và không được dùng để tuyên bố đã xử lý mọi sự kiện trước cursor.

Nếu một sự kiện không khai báo id mới, lastEventId có thể kế thừa giá trị trước đó; id rỗng cũng có ý nghĩa riêng ở lớp SSE. Vì vậy cơ chế chống trùng của bài đòi hỏi hợp đồng dịch vụ cấp ID riêng, không rỗng, ổn định cho từng bản cập nhật. Không áp dụng nguyên xi quy tắc ấy cho mọi luồng SSE bất kỳ. Fixture phát ID tường minh để kiểm tra đúng hợp đồng này, không mô phỏng bộ đệm ID của parser.

Vì thế, bài áp dụng hai lớp tại nơi công bố dữ liệu:

1. ID giống nhau và nội dung giống nhau trong phiên: coi là bản giao lặp, không áp lần hai.
2. ID mới nhưng version không cao hơn phiên bản đang giữ của khóa đó: coi là bản cũ, không hạ dữ liệu.

Map nhận tối đa 24 ID đã áp dụng. Tới giới hạn thì nguồn dừng có giải thích, không tăng bộ nhớ không giới hạn hoặc âm thầm bỏ lịch sử rồi nhận lặp trở lại. Đây là chính sách học tập cho tập dữ liệu nhỏ. Sản phẩm có luồng dài cần chiến lược snapshot/cursor và đồng bộ lại được thiết kế riêng.

Cùng ID nhưng khác nội dung là mâu thuẫn của hợp đồng. Bài dừng nguồn, giữ dữ liệu đã xác nhận và không chọn một trong hai bản bằng may rủi. Không dùng cơ chế chống trùng cục bộ này để tuyên bố exactly-once, không mất sự kiện hoặc đồng bộ nhiều tab.

### Sơ đồ quyết định của controller

Sơ đồ mô tả chính sách của phòng thử, không thay cho thuật toán SSE. Mỗi callback kiểm phiên trước khi đọc loại sự kiện; ý định Dừng dùng đường thu hồi chủ động riêng.

```mermaid
flowchart TD
  A["Bắt đầu khi chưa có phiên"] --> B["Tạo một nguồn và gắn listener theo job"]
  B --> C["Callback từ nguồn"]
  C --> D{"Job còn quyền công bố?"}
  D -->|Không| E["Bỏ callback cũ"]
  D -->|Có| F{"Loại sự kiện?"}
  F -->|open| G["Ghi trạng thái mở"]
  F -->|message| H["Tăng notices, không đổi bảng"]
  F -->|error| I{"readyState là CONNECTING?"}
  I -->|Có| J["Giữ nguồn và dữ liệu, ghi nối lại"]
  I -->|Không| K["Thu hồi job, gỡ listener và close"]
  F -->|course-complete| K
  F -->|course-update| L{"ID và schema hợp lệ?"}
  L -->|Không| M["Tăng rejected, giữ bảng"]
  L -->|Có| N{"ID đã áp dụng?"}
  N -->|Có| O{"Fingerprint giống nhau?"}
  O -->|Có| P["Tăng duplicates, giữ bảng"]
  O -->|Không| Q["Tăng rejected vì ID mâu thuẫn"]
  Q --> K
  N -->|Chưa| R{"Version mới hơn của đúng khóa?"}
  R -->|Không| S["Tăng stale, giữ bảng"]
  R -->|Có| T{"Còn ngân sách ID?"}
  T -->|Không| K
  T -->|Có| U["Ghi ID và cập nhật một hàng nguyên tử"]
  V["Dừng, dispose hoặc pagehide"] --> K
  G --> C
  H --> C
  J --> C
  M --> C
  P --> C
  S --> C
  U --> C
```

## 5. Ví dụ hoàn chỉnh: bàn nhận cập nhật khóa học ngoại tuyến

**Hành trình nghiệm thu đầu-cuối:** mở bản HTML gốc, chọn recover, Bắt đầu rồi giao đủ 11 bước. Hai khóa ban đầu chưa biết số chỗ; cuối phiên DOM ở version 2, 9 chỗ, applied 2, duplicates 2, stale 1, rejected 1, notices 1 và trạng thái closed. Trạng thái nối lại ở bước 5 phải giữ bản 12 chỗ; không mở nguồn thứ hai, còn bản sai schema ở bước 9 không thay bảng. Đó là kết quả của fixture, không phải số đo mạng.

### 5.1. Các tình huống có thể giao

Kịch bản “Nối lại và giao lặp” có 11 bước:

| Bước | Sự kiện/quan sát | Kết quả dự kiến |
| --- | --- | --- |
| 1 | open | Trạng thái mở |
| 2 | message mặc định | Đếm ghi chú; chưa có số chỗ |
| 3 | dom version 1, seats 12, ID course-dom-1 | Áp dụng một bản |
| 4 | Cùng ID và nội dung của bước 3 | Đếm một bản lặp |
| 5 | error với readyState 0 | Nối lại; vẫn 12 chỗ |
| 6 | open trên cùng nguồn | Mở lại; không tạo nguồn thứ hai |
| 7 | Giao lặp bản bước 3 | Tổng hai bản lặp |
| 8 | ID mới nhưng dom version 1 | Đếm một bản cũ |
| 9 | JSON hợp cú pháp nhưng seats là chuỗi | Đếm một bản sai hợp đồng |
| 10 | dom version 2, seats 9 | Áp dụng bản thứ hai |
| 11 | Sự kiện nghiệp vụ course-complete | Controller đóng nguồn |

Kịch bản “Nguồn đóng” gồm open, một cập nhật events rồi error với readyState 2. Kịch bản “ID mâu thuẫn” gồm open, cập nhật dom rồi cùng ID với nội dung khác. Tất cả đều là dữ kiện trong mã, không phải lỗi được gây ra ở một dịch vụ thật.

course-complete là tên do ứng dụng của bài định nghĩa. Nó **không** đại diện cho EOF của SSE. EOF của một kết nối thật có thể dẫn tới nối lại; sự kiện nghiệp vụ này yêu cầu controller gọi close một cách chủ động.

### 5.2. Mã HTML tự chứa

Lưu nguyên khối thành một tệp HTML mới của bạn rồi mở bằng trình duyệt có EventTarget và MessageEvent. Không sửa factory sang EventSource thật. Trang không có tài nguyên ngoài, không gửi dữ liệu và không lưu bền vững.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'; object-src 'none'; base-uri 'none'">
<title>Bàn nhận cập nhật ngoại tuyến</title>
<style>
body { font: 1rem/1.55 system-ui; max-width: 62rem; margin: auto; padding: 1rem; color: #182131; }
button, select { font: inherit; margin: .3rem; padding: .5rem; }
button:focus-visible, select:focus-visible { outline: 3px solid #195dc7; outline-offset: 2px; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #9ba6b6; text-align: left; padding: .5rem; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef2f8; padding: 1rem; }
.hint { border-left: .3rem solid #195dc7; padding-left: .8rem; }
</style>
<h1>Bàn nhận cập nhật ngoại tuyến</h1>
<p class="hint">Nguồn giả có số bước hữu hạn. Không có kết nối máy chủ thật.</p>
<label for="scenario">Kịch bản:</label>
<select id="scenario">
  <option value="recover">Nối lại và giao lặp</option>
  <option value="fatal">Nguồn đóng</option>
  <option value="conflict">ID mâu thuẫn</option>
</select>
<div>
  <button id="start" type="button">Bắt đầu phiên mới</button>
  <button id="next" type="button" disabled>Giao bước tiếp</button>
  <button id="stop" type="button" disabled>Dừng nhận</button>
  <button id="test" type="button">Chạy tự kiểm mô hình</button>
</div>
<p id="status" role="status" aria-live="polite">Chưa bắt đầu.</p>
<p id="step">Chưa có nguồn.</p>
<table>
  <caption>Dữ liệu của phiên đang hiển thị</caption>
  <thead><tr><th scope="col">Khóa học</th><th scope="col">Phiên bản</th><th scope="col">Chỗ còn</th></tr></thead>
  <tbody id="courses"></tbody>
</table>
<h2>Số liệu mô hình</h2>
<pre id="metrics"></pre>
<h2>Kết quả tự kiểm</h2>
<pre id="result">Chưa chạy.</pre>
<script>
"use strict";
const CONNECTING = 0, OPEN = 1, CLOSED = 2;
const TITLES = Object.freeze({ dom: "DOM căn bản", events: "Sự kiện trình duyệt" });
const update = (id, courseId, version, seats) => Object.freeze({
  kind: "update", id, data: JSON.stringify({ courseId, version, seats })
});
const FIRST = update("course-dom-1", "dom", 1, 12);
const SCRIPTS = Object.freeze({
  recover: Object.freeze([
    { kind: "open" },
    { kind: "notice" },
    FIRST,
    FIRST,
    { kind: "error", state: CONNECTING },
    { kind: "open" },
    FIRST,
    update("course-dom-old", "dom", 1, 11),
    update("course-dom-shape", "dom", 2, "9"),
    update("course-dom-2", "dom", 2, 9),
    { kind: "complete" }
  ]),
  fatal: Object.freeze([
    { kind: "open" },
    update("course-events-1", "events", 1, 5),
    { kind: "error", state: CLOSED }
  ]),
  conflict: Object.freeze([
    { kind: "open" },
    FIRST,
    update("course-dom-1", "dom", 2, 8)
  ])
});

function createFixtureSource(name) {
  if (!Object.hasOwn(SCRIPTS, name)) throw new RangeError("Kịch bản ngoài tập đóng");
  const target = new EventTarget();
  const steps = SCRIPTS[name];
  let state = CONNECTING, cursor = 0, closeCalls = 0;
  const source = Object.freeze({
    get readyState() { return state; },
    addEventListener(type, listener) { target.addEventListener(type, listener); },
    removeEventListener(type, listener) { target.removeEventListener(type, listener); },
    close() {
      if (state !== CLOSED) closeCalls++;
      state = CLOSED;
    }
  });
  return Object.freeze({
    source,
    get cursor() { return cursor; },
    get total() { return steps.length; },
    get closeCalls() { return closeCalls; },
    advance() {
      if (state === CLOSED || cursor === steps.length) return false;
      const step = steps[cursor++];
      if (step.kind === "open") {
        state = OPEN;
        target.dispatchEvent(new Event("open"));
      } else if (step.kind === "error") {
        state = step.state;
        target.dispatchEvent(new Event("error"));
      } else {
        if (state !== OPEN) throw new Error("Fixture chỉ giao dữ liệu lúc OPEN");
        if (step.kind === "notice") {
          target.dispatchEvent(new MessageEvent("message", {
            data: "Ghi chú mô phỏng", lastEventId: ""
          }));
        } else if (step.kind === "complete") {
          target.dispatchEvent(new MessageEvent("course-complete", {
            data: "done", lastEventId: ""
          }));
        } else {
          target.dispatchEvent(new MessageEvent("course-update", {
            data: step.data, lastEventId: step.id
          }));
        }
      }
      return true;
    }
  });
}

function decodeUpdate(event) {
  const id = event.lastEventId;
  if (typeof id !== "string" || !/^[a-z0-9-]{1,40}$/.test(id)) {
    throw new TypeError("Định danh không đúng hợp đồng của bài");
  }
  if (typeof event.data !== "string" || event.data.length > 3000) {
    throw new TypeError("Dữ liệu vượt hợp đồng nhỏ của bài");
  }
  const value = JSON.parse(event.data);
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError("Cần object cập nhật");
  }
  const fields = Object.keys(value).sort().join(",");
  if (fields !== "courseId,seats,version" ||
      typeof value.courseId !== "string" || !Object.hasOwn(TITLES, value.courseId) ||
      !Number.isInteger(value.version) || value.version < 1 || value.version > 99 ||
      !Number.isInteger(value.seats) || value.seats < 0 || value.seats > 30) {
    throw new TypeError("Cấu trúc cập nhật không đạt");
  }
  return Object.freeze({
    id, courseId: value.courseId, version: value.version, seats: value.seats,
    fingerprint: [value.courseId, value.version, value.seats].join("|")
  });
}

function createController({ createSource, render }) {
  let current = null, serial = 0, disposed = false;
  let model;
  function initial() {
    return {
      status: "idle", note: "Chưa bắt đầu.",
      rows: Object.keys(TITLES).map(id => ({
        id, title: TITLES[id], version: 0, seats: null
      })),
      applied: 0, duplicates: 0, stale: 0, rejected: 0, notices: 0,
      lastAppliedId: ""
    };
  }
  model = initial();
  function snapshot() {
    return Object.freeze({
      ...model,
      rows: Object.freeze(model.rows.map(row => Object.freeze({ ...row })))
    });
  }
  function publish() { render(snapshot()); }
  function owns(job) { return !disposed && current === job && job.serial === serial; }
  function release(job) {
    for (const [type, handler] of job.listeners) {
      job.source.removeEventListener(type, handler);
    }
    job.source.close();
  }
  function finish(job, status, note) {
    if (!owns(job)) return;
    current = null;
    serial++;
    release(job);
    model = { ...model, status, note };
    publish();
  }
  function start() {
    if (disposed || current !== null) return false;
    const source = createSource();
    const job = { serial: ++serial, source, seen: new Map(), listeners: [] };
    current = job;
    model = { ...initial(), status: "connecting", note: "Đang chờ mở nguồn mô phỏng." };
    const listen = (type, callback) => {
      const guarded = event => { if (owns(job)) callback(event); };
      job.listeners.push([type, guarded]);
      source.addEventListener(type, guarded);
    };
    listen("open", () => {
      model = { ...model, status: "open", note: "Nguồn mô phỏng đang mở." };
      publish();
    });
    listen("message", () => {
      model = { ...model, notices: model.notices + 1,
        note: "Đã nhận ghi chú mặc định; bảng khóa học không đổi." };
      publish();
    });
    listen("error", () => {
      if (source.readyState === CONNECTING) {
        model = { ...model, status: "reconnecting",
          note: "Nguồn mô phỏng đang nối lại; giữ dữ liệu đã nhận." };
        publish();
      } else {
        finish(job, "closed", "Nguồn đã đóng; dữ liệu giữ lại không còn cập nhật trực tiếp.");
      }
    });
    listen("course-update", event => {
      let value;
      try {
        value = decodeUpdate(event);
      } catch {
        model = { ...model, rejected: model.rejected + 1,
          note: "Bỏ một bản không đúng hợp đồng; không đổi bảng." };
        publish();
        return;
      }
      const previous = job.seen.get(value.id);
      if (previous !== undefined) {
        if (previous !== value.fingerprint) {
          model = { ...model, rejected: model.rejected + 1 };
          finish(job, "closed", "ID mâu thuẫn; dừng nguồn và giữ dữ liệu đã xác nhận.");
        } else {
          model = { ...model, duplicates: model.duplicates + 1,
            note: "Bỏ bản giao lặp đã nhận trong phiên." };
          publish();
        }
        return;
      }
      const row = model.rows.find(item => item.id === value.courseId);
      if (value.version <= row.version) {
        model = { ...model, stale: model.stale + 1,
          note: "Bỏ version không mới hơn; không hạ dữ liệu." };
        publish();
        return;
      }
      if (job.seen.size === 24) {
        finish(job, "closed", "Hết ngân sách 24 ID; cần phiên đồng bộ được thiết kế riêng.");
        return;
      }
      job.seen.set(value.id, value.fingerprint);
      model = {
        ...model,
        rows: model.rows.map(item => item.id === value.courseId
          ? { ...item, version: value.version, seats: value.seats } : item),
        applied: model.applied + 1,
        lastAppliedId: value.id,
        note: "Đã nhận bản hợp lệ cho " + TITLES[value.courseId] + "."
      };
      publish();
    });
    listen("course-complete", () => {
      finish(job, "closed", "Kết thúc kịch bản nghiệp vụ; controller đã đóng nguồn.");
    });
    publish();
    return true;
  }
  function stop() {
    if (current !== null) {
      finish(current, "stopped", "Đã dừng nhận; bảng là dữ liệu giữ lại của phiên.");
      return true;
    }
    return false;
  }
  function dispose() {
    if (disposed) return;
    stop();
    disposed = true;
  }
  publish();
  return Object.freeze({ start, stop, dispose, snapshot });
}

function runModelChecks() {
  let passed = 0;
  const check = (value, label) => {
    if (!value) throw new Error("FAIL: " + label);
    passed++;
  };
  let fixture, creations = 0;
  const views = [];
  const c = createController({
    createSource() { creations++; fixture = createFixtureSource("recover"); return fixture.source; },
    render(view) { views.push(view); }
  });
  check(c.snapshot().status === "idle", "idle");
  check(c.start(), "start");
  check(!c.start() && creations === 1, "không mở đôi");
  check(c.snapshot().status === "connecting", "connecting");
  fixture.advance();
  check(c.snapshot().status === "open", "open");
  fixture.advance();
  check(c.snapshot().notices === 1 && c.snapshot().applied === 0, "message khác update");
  fixture.advance();
  check(c.snapshot().applied === 1 && c.snapshot().rows[0].seats === 12, "áp bản đầu");
  const firstView = c.snapshot();
  fixture.advance();
  check(c.snapshot().duplicates === 1, "bỏ lặp");
  fixture.advance();
  check(c.snapshot().status === "reconnecting" && creations === 1, "error không mở nguồn mới");
  check(c.snapshot().rows[0].seats === 12, "giữ dữ liệu khi nối lại");
  fixture.advance();
  check(c.snapshot().status === "open", "mở lại cùng nguồn");
  fixture.advance();
  check(c.snapshot().duplicates === 2, "lặp sau nối lại");
  fixture.advance();
  check(c.snapshot().stale === 1 && c.snapshot().rows[0].seats === 12, "không hạ version");
  fixture.advance();
  check(c.snapshot().rejected === 1, "sai schema");
  fixture.advance();
  check(c.snapshot().applied === 2 && c.snapshot().rows[0].seats === 9, "bản mới");
  check(firstView.rows[0].seats === 12, "snapshot cũ độc lập");
  fixture.advance();
  check(c.snapshot().status === "closed" && fixture.source.readyState === CLOSED, "complete đóng");
  check(!fixture.advance(), "không giao sau đóng");
  check(!c.stop(), "dừng lặp không tác động");
  check(c.start() && creations === 2 && c.snapshot().applied === 0, "phiên mới reset");
  const second = fixture;
  check(c.stop() && second.source.readyState === CLOSED, "dừng trước open");
  c.dispose();
  check(!c.start(), "dispose chặn start");

  for (const name of ["fatal", "conflict"]) {
    const f = createFixtureSource(name);
    const d = createController({ createSource: () => f.source, render() {} });
    d.start();
    while (f.advance()) {}
    check(d.snapshot().status === "closed", name + " đóng");
    check(d.snapshot().applied === 1, name + " không áp lần hai");
    if (name === "conflict") check(d.snapshot().rejected === 1, "xung đột bị báo");
    d.dispose();
  }
  check(Object.isFrozen(views[0]) && Object.isFrozen(views[0].rows[0]), "snapshot đóng băng");
  return { passed };
}

const elements = Object.fromEntries(
  ["scenario", "start", "next", "stop", "test", "status", "step", "courses", "metrics", "result"]
    .map(id => [id, document.getElementById(id)])
);
let fixture = null;
function render(view) {
  const active = ["connecting", "open", "reconnecting"].includes(view.status);
  elements.start.disabled = active;
  elements.next.disabled = !active;
  elements.stop.disabled = !active;
  elements.scenario.disabled = active;
  elements.status.textContent = view.note;
  const rows = view.rows.map(row => {
    const tr = document.createElement("tr");
    for (const value of [row.title, row.version, row.seats === null ? "Chưa biết" : row.seats]) {
      const td = document.createElement("td");
      td.textContent = String(value);
      tr.append(td);
    }
    return tr;
  });
  elements.courses.replaceChildren(...rows);
  elements.metrics.textContent = JSON.stringify({
    status: view.status, applied: view.applied, duplicates: view.duplicates,
    stale: view.stale, rejected: view.rejected, notices: view.notices,
    lastAppliedId: view.lastAppliedId
  }, null, 2);
}
const controller = createController({
  createSource() {
    fixture = createFixtureSource(elements.scenario.value);
    return fixture.source;
  },
  render
});
function showStep() {
  elements.step.textContent = fixture
    ? "Đã giao " + fixture.cursor + "/" + fixture.total + " bước mô phỏng."
    : "Chưa có nguồn.";
}
elements.start.addEventListener("click", () => { controller.start(); showStep(); });
elements.next.addEventListener("click", () => { if (fixture) fixture.advance(); showStep(); });
elements.stop.addEventListener("click", () => { controller.stop(); showStep(); });
elements.test.addEventListener("click", () => {
  try { elements.result.textContent = JSON.stringify(runModelChecks()); }
  catch (error) { elements.result.textContent = "Tự kiểm thất bại: " + error.message; }
});
window.addEventListener("pagehide", () => controller.stop());
</script>
</html>
```

### 5.3. Vì sao inject nguồn thay vì giả vờ có máy chủ?

Factory tách cơ chế giao sự kiện khỏi controller. Phần đầu tiên tạo EventTarget, phát Event/MessageEvent theo nút bấm; phần thứ hai đăng ký listener và quyết định dữ liệu. Không có constructor EventSource trong khối HTML.

Mô hình **không** phân tích text/event-stream, không thực thi CORS, không gửi Last-Event-ID, không đo thời gian chờ nối lại và không xác nhận cách trình duyệt xử lý HTTP. Một lệnh advance phát sự kiện đồng bộ, khác với task mạng của EventSource thật. Điều đang được thử là hợp đồng cập nhật dữ liệu khi các sự kiện ấy tới controller.

Mọi bước đều nhúng, số lượng tối đa là 11. CSP connect-src none chỉ là lớp giới hạn bổ sung; không dùng sự hiện diện của meta để thay cho việc kiểm tra mã hoặc suy ra môi trường bên ngoài đã bị khóa hoàn toàn.

### 5.4. Quyền sở hữu có giá trị ở đâu?

Mỗi start thành công tạo một job mới. Listener đóng trên đúng job ấy, còn owns so sánh identity với current và serial. finish thu hồi current trước khi gỡ listener và close. Nếu một adapter khác có callback đã xếp hàng, callback của phiên cũ cũng không được công bố.

Đây là phòng vệ ở lớp ứng dụng. Fixture hiện tại không cố phát trái hợp đồng sau close. Muốn kiểm tra callback đã lưu, có thể dùng một nguồn thử giữ tham chiếu handler và gọi nó thủ công trong bộ kiểm thử; không cần sửa nguồn thật hoặc tạo race bằng mạng.

start được chặn khi có current, kể cả nguồn đang CONNECTING. Mỗi error tạm thời chỉ cập nhật nhãn; không đổi factory, không reset Map. Chính điều đó làm bản phát lại sau bước mở lại vẫn được nhận diện.

### 5.5. Dữ liệu được nhận nguyên tử

decodeUpdate kiểm tra toàn bộ bản ghi trước khi job.seen hoặc model.rows thay đổi. Bản seats dạng chuỗi không được tự đổi thành số. Nó tăng rejected nhưng không tăng applied và không ghi ID vào Map.

Nếu JSON hợp lệ, ID chưa thấy nhưng version cũ, bản ghi bị bỏ trước bước thêm ID. Vì vậy “bản cũ” và “bản lặp của bản đã áp dụng” được đếm khác nhau. Đó là cách định nghĩa số liệu của bài, không phải một thuộc tính của EventSource.

fingerprint được dựng từ ba giá trị đã chuẩn hóa nên thứ tự các field trong JSON không ảnh hưởng phép nhận trùng. Chuỗi này không phải chữ ký, không chứng minh nguồn đáng tin và không được dùng thay cơ chế toàn vẹn/xác thực của hệ thống.

### 5.6. Lỗi dữ liệu khác lỗi trình bày

try/catch chỉ bao decodeUpdate. render nằm ngoài ranh giới đó: nếu renderer bị lỗi lập trình, không gán lỗi ấy thành một bản JSON hỏng. Bộ mã nhỏ giả định factory trả về nguồn có giao diện đúng và renderer không ném lỗi; đây là hợp đồng composition root cần giữ.

Lỗi nguồn được biểu diễn qua error và readyState, không qua việc catch mọi ngoại lệ toàn trang. Đừng biến một dòng “mọi lỗi đều reconnect” thành nơi che lỗi DOM.

### 5.7. Lưu ý giao diện và vòng đời trang

Trang dùng textContent để hiện tên, số liệu và thông báo. Không đưa data thô vào innerHTML. Mỗi trạng thái có câu diễn giải; số chỗ cũ vẫn còn nhưng nhãn Dừng/Đóng/Nối lại phân biệt rõ độ trực tiếp.

Trong ví dụ, pagehide dừng nguồn nhưng không dispose controller. Nếu một trang được phục hồi từ bộ nhớ lịch sử và script không chạy lại, người dùng vẫn có thể chủ động Bắt đầu phiên mới. Bài không tự mở lại khi pageshow và không tự nhận là duy trì kết nối qua bfcache. Cần kiểm thử trình duyệt thật cho hành trình ấy.

role=status không phải giấy chứng nhận khả năng tiếp cận. Việc cập nhật bảng có thể tạo nhiều thông báo hoặc làm người đọc khó theo dõi. Cần thử bàn phím, công nghệ hỗ trợ và nhịp cập nhật thật trước khi dùng thiết kế trong sản phẩm; không tự chuyển focus về vùng kết quả sau mỗi sự kiện.

## 6. Chạy theo hành trình để biết kết quả nào đúng

### Hành trình A: phân biệt message và sự kiện có tên

Mở tệp, giữ kịch bản Nối lại và giao lặp, chọn Bắt đầu. Trạng thái là connecting, số chỗ cả hai khóa vẫn “Chưa biết”.

Giao hai bước: nguồn open rồi message. notices là 1 nhưng applied là 0. Giao bước ba mới thấy DOM căn bản version 1, 12 chỗ. Đó là bằng chứng trong mô hình rằng handler message không đi nhầm vào đường cập nhật.

### Hành trình B: cùng nguồn, không cùng kết quả dữ liệu

Tiếp tục tới bước năm. Nhãn Nối lại không xóa 12 chỗ. Bước sáu mở lại cùng fixture; bước bảy nhận bản lặp nhưng không tăng applied. Không có phiên mới được tạo tự động.

Tới bước mười, kết quả phải là applied 2, duplicates 2, stale 1, rejected 1, notices 1; lastAppliedId là course-dom-2. Các số này không đo số gói TCP, số request HTTP hoặc số lần EventSource native đã nối lại.

Bước mười một đóng nguồn. Giao tiếp bị khóa trên giao diện. Nếu gọi advance trực tiếp trong phạm vi mã kiểm thử, hàm trả false.

### Hành trình C: dừng trước khi mở

Tải lại bản HTML hoặc Bắt đầu phiên mới sau khi đã đóng. Bấm Dừng trước Giao bước tiếp: bảng vẫn chưa biết số chỗ, trạng thái stopped. Không cần đợi một error hoặc một callback khác mới ghi nhận ý định người dùng.

### Hành trình D: ID mâu thuẫn

Khi không còn phiên hoạt động, chọn ID mâu thuẫn rồi Bắt đầu. Giao ba bước. Bản đầu 12 chỗ được giữ; bản cùng ID với seats 8 không ghi đè. Trạng thái closed và rejected 1. Bài không mở lại tự động sau một mâu thuẫn mà chưa có chính sách đồng bộ lại.

### Hành trình E: nguồn tự đóng

Chọn Nguồn đóng, mở phiên và giao hết ba bước. Khóa Sự kiện trình duyệt giữ version 1, 5 chỗ; nhãn nói nguồn đã đóng. Không suy ra mã HTTP nào từ event error của fixture.

## 7. Kiểm thử một controller EventSource mà không đánh tráo bằng chứng

Nút tự kiểm gọi runModelChecks, dùng chính controller và fixture. Mỗi lần chạy tạo tập đối tượng riêng, không chạm fixture đang được thao tác trên giao diện. Hàm ném lỗi tại điều kiện đầu tiên sai và trả số điều kiện đạt nếu đi hết.

Ba lớp cần ghi riêng trong báo cáo:

| Lớp | Có thể kiểm bằng phòng thử | Không thể kết luận từ đó |
| --- | --- | --- |
| Dữ liệu | Kiểu/range, trùng, version, snapshot | Dịch vụ thật phát đúng hợp đồng |
| Điều phối | Start đôi, stop, dispose, nối lại không tạo thêm nguồn | HTTP native, scheduling mạng, Last-Event-ID |
| Trình bày | Renderer dùng giá trị đúng, trạng thái điều khiển trong DOM giả | Bố cục, Tab, đọc màn hình hoặc bfcache |

Một kiểm tra bổ sung nhỏ có thể chạy cạnh khối script, không đổi nguồn:

```javascript
const a = decodeUpdate({
  lastEventId: "course-dom-1",
  data: '{"seats":12,"version":1,"courseId":"dom"}'
});
const b = decodeUpdate({
  lastEventId: "course-dom-1",
  data: '{"courseId":"dom","version":1,"seats":12}'
});
console.assert(a.fingerprint === b.fingerprint);
```

Phép này kiểm tra việc thứ tự key JSON không làm đổi fingerprint. Nó không kiểm tra tính duy nhất toàn cục của ID.

Trong một dự án thực, còn cần kiểm tra hợp đồng dịch vụ và native browser: khai báo media type, giao sự kiện có tên, mở lại sau gián đoạn được kiểm soát, đóng khi rời màn hình, cùng chính sách phát lại/dữ liệu thiếu. Chỉ làm trên môi trường thử do dự án quản lý. Bài không cung cấp công cụ gây lỗi mạng hay endpoint thử.

Không viết “đã kiểm thử SSE đầu-cuối” nếu mới chạy Node EventTarget hoặc một DOM shim. Node có thể giúp kiểm logic, nhưng không biến fixture thành EventSource trình duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng sửa trong bài |
| --- | --- | --- |
| Nguồn mở mà bảng không đổi | Chỉ nghe message, nguồn dùng course-update | Đăng ký đúng tên; giữ notice tách update |
| Bảng tăng applied khi nhận lại cùng sự kiện | Không có quy tắc giao lặp | Tra ID và fingerprint của phiên |
| Số chỗ quay về giá trị cũ | Gán mọi bản mà không so version | Chỉ chấp nhận version cao hơn của đúng khóa |
| Mọi error đều tạo nguồn mới | Trộn ứng dụng với cơ chế nối lại | Kiểm readyState, giữ current trong CONNECTING |
| Dừng rồi dữ liệu vẫn đổi | Callback cũ còn quyền ghi | Thu hồi job, gỡ listener và close |
| Bản seats là chuỗi được nhận | Ép kiểu trước khi kiểm hợp đồng | Giữ kiểm tra Number.isInteger, bỏ bản không đạt |
| Khẳng định HTTP 401 từ callback error | Suy nguyên nhân không có trong dữ kiện | Chỉ ghi trạng thái quan sát được |
| ID giống nhau nhưng nội dung khác vẫn bị coi là lặp lành tính | Chỉ dùng Set không đối chiếu nghĩa | Dừng vì mâu thuẫn, cần chính sách đồng bộ riêng |
| Bảng vẫn trông trực tiếp sau Dừng | Thiếu nhãn độ mới/trạng thái nguồn | Ghi rõ dữ liệu giữ lại và trạng thái không nhận |
| Mở phiên mới mà tưởng tự resume | Nhầm đối tượng mới với lần nối lại của đối tượng cũ | Nêu rõ reset của fixture; không hứa resume |
| Map tăng mãi | Chống trùng không có giới hạn | Dừng ở ngân sách 24 ID của bài |
| Lỗi DOM bị ghi thành JSON hỏng | Catch ôm cả validate lẫn render | Giới hạn catch tại bước parse/schema |

Các hướng sửa ở đây nhằm làm rõ trách nhiệm. Không dùng “tăng thời gian chờ”, “đổi CORS” hoặc “bỏ kiểm tra dữ liệu” như câu trả lời chung cho mọi lỗi tích hợp.

## Bài thực hành

Năm bài độc lập tăng từ quan sát, kiểm biên, kiểm quyền callback tới thay chính sách và tổng hợp nhiều khóa. Mỗi bài bắt đầu từ bản HTML gốc; chỉ làm trên dữ liệu nhúng hoặc test controller, không thay factory bằng nguồn mạng. Các lời giải có tên nội bộ phải đặt trong cùng phạm vi script hoặc cùng harness với controller gốc.

### Bài 1. Viết bảng trước khi bấm

Với kịch bản recover, dự đoán status, applied, duplicates, stale, rejected sau các bước 3, 5, 7, 9, 10 và 11. Giải thích vì sao một ghi chú message không phải bản dữ liệu.

### Bài 2. Chấp nhận số chỗ bằng không

Tạo một kiểm tra decodeUpdate với ID course-dom-zero, courseId dom, version 3 và seats 0. Thêm kiểm tra seats -1 và 31 bị từ chối. Không đổi range của bài và không viết if (!seats) để phân loại.

Tiêu chí đạt: 0 được giữ đúng là số, hai ca ngoài miền bị ném lỗi, không biến undefined thành 0.

### Bài 3. Dừng rồi callback cũ tới

Thay factory chỉ trong bộ kiểm thử bằng một nguồn thu thập listener vào Map. Lưu handler course-update của phiên đầu, gọi stop, rồi gọi handler đã lưu bằng một bản đúng hợp đồng. Bảng phải không đổi. Gọi start phiên mới rồi thử lại handler cũ; phiên mới vẫn chưa áp dụng bản nào.

Tiêu chí đạt: không chỉ dựa vào việc fixture.advance trả false; thực sự kiểm guard owns bằng tham chiếu callback cũ.

### Bài 4. Giới hạn ID nhỏ hơn để nhìn thấy chính sách

Tạo một bản sao riêng, đổi ngân sách Map từ 24 thành 1. Chạy recover tới bản version 2 ở bước 10. Bản đầu vẫn là 12 chỗ; bản thứ hai không áp dụng vì hết ngân sách. Controller phải đóng nguồn với lời giải thích, không âm thầm xóa Map.

So sánh với bản gốc: bản gốc tới bước 10 còn open và là 9 chỗ. Đây là bài thay đổi hợp đồng cục bộ, không phải khẳng định giới hạn EventSource.

### Bài 5. Hai khóa độc lập

Dùng nguồn thử giữ listener để giao lần lượt: open; dom v1 seats 12; events v1 seats 5; dom v2 seats 9; events v1 với ID mới. Tất cả dùng ID khác nhau và JSON hợp lệ.

Tiêu chí đạt: applied 3, stale 1; DOM v2/9; Sự kiện v1/5. Version của khóa này không được dùng để loại bản mới của khóa kia. Dừng cuối test và kiểm tra source được close.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đối chiếu bài 1

| Bước | status | applied | duplicates | stale | rejected |
| --- | --- | --- | --- | --- | --- |
| 3 | open | 1 | 0 | 0 | 0 |
| 5 | reconnecting | 1 | 1 | 0 | 0 |
| 7 | open | 1 | 2 | 0 | 0 |
| 9 | open | 1 | 2 | 1 | 1 |
| 10 | open | 2 | 2 | 1 | 1 |
| 11 | closed | 2 | 2 | 1 | 1 |

notices là 1 từ bước 2. open và message là thông tin vòng đời/ghi chú; chỉ course-update đi qua decoder và quyền áp dụng.

### Đối chiếu bài 2

Đặt đoạn sau cùng phạm vi với decodeUpdate:

```javascript
function checkSeatBoundaries() {
  let passed = 0;
  const decode = seats => decodeUpdate({
    lastEventId: "course-dom-zero",
    data: JSON.stringify({ courseId: "dom", version: 3, seats })
  });
  if (decode(0).seats !== 0) throw new Error("Phải giữ số 0");
  passed++;
  for (const value of [-1, 31, undefined]) {
    let rejected = false;
    try { decode(value); } catch { rejected = true; }
    if (!rejected) throw new Error("Phải từ chối giá trị ngoài hợp đồng");
    passed++;
  }
  return passed;
}
```

JSON.stringify bỏ field seats có giá trị undefined; decoder từ chối vì thiếu field, không đổi nó thành 0. Hàm trả 4 khi đạt.

### Đối chiếu bài 3

Nguồn dưới chỉ là double cho bộ kiểm thử. Việc gọi một listener đã gỡ được làm có chủ ý để kiểm guard; đây không phải mô tả rằng close của EventSource thật cố tình giao sự kiện mới.

```javascript
function createManualProbe() {
  let state = CONNECTING, closed = false;
  const listeners = new Map();
  const source = {
    get readyState() { return state; },
    addEventListener(type, handler) { listeners.set(type, handler); },
    removeEventListener(type, handler) {
      if (listeners.get(type) === handler) listeners.delete(type);
    },
    close() { state = CLOSED; closed = true; }
  };
  return {
    source, listeners,
    get closed() { return closed; },
    open() {
      state = OPEN;
      listeners.get("open")?.(new Event("open"));
    },
    update(id, courseId, version, seats) {
      listeners.get("course-update")?.(new MessageEvent("course-update", {
        lastEventId: id,
        data: JSON.stringify({ courseId, version, seats })
      }));
    }
  };
}
function checkRetiredCallback() {
  const probes = [];
  const c = createController({
    createSource() {
      const probe = createManualProbe();
      probes.push(probe);
      return probe.source;
    },
    render() {}
  });
  c.start();
  const oldHandler = probes[0].listeners.get("course-update");
  c.stop();
  const event = new MessageEvent("course-update", {
    lastEventId: "old-dom", data: '{"courseId":"dom","version":1,"seats":12}'
  });
  oldHandler(event);
  if (c.snapshot().applied !== 0 || !probes[0].closed) throw new Error("Phiên cũ chưa dừng");
  c.start();
  oldHandler(event);
  if (c.snapshot().applied !== 0) throw new Error("Callback cũ sửa phiên mới");
  c.dispose();
  return 2;
}
```

Identity và serial cùng bảo vệ phiên hiện tại. Nếu muốn kiểm tra hồi quy, chỉ trong bản sao test hãy thay toàn bộ owns bằng hàm luôn trả true rồi xác nhận phép thử trên thất bại; sau đó khôi phục guard gốc. Chỉ bỏ một điều kiện có thể vẫn còn điều kiện kia bảo vệ, nên không được dùng việc test còn đạt để kết luận guard thừa.

### Đối chiếu bài 4

Điểm thay đổi duy nhất của controller là điều kiện job.seen.size bằng 1 thay vì 24. Không đổi thứ tự xử lý trùng và version cũ. Đến trước bước 10, Map vẫn có một ID: bản lặp, bản cũ và bản sai schema không thêm mục.

Ở bước 10, ID mới và version mới qua các lớp trước nhưng gặp giới hạn. finish đóng nguồn, applied vẫn 1, duplicates 2, stale 1, rejected 1; DOM giữ version 1 và 12 chỗ. Sự kiện kết thúc ở bước 11 không còn được giao. So sánh đúng chính sách cần có cả lý do dừng, không chỉ nhìn số hàng.

Có thể kiểm bản biến thể bằng hàm dưới trong cùng phạm vi với controller đã đổi giới hạn thành 1. Bản gốc giới hạn 24 phải thất bại ở điều kiện đóng, vì nếu cả hai cùng đạt thì phép thử chưa phân biệt được chính sách.

```javascript
function checkOneIdBudget() {
  const fixture = createFixtureSource("recover");
  const c = createController({ createSource: () => fixture.source, render() {} });
  try {
    if (!c.start()) throw new Error("Không bắt đầu được phiên thử");
    for (let i = 0; i < 10; i++) {
      if (!fixture.advance()) throw new Error("Đóng sớm hơn bước 10");
    }
    const view = c.snapshot();
    const dom = view.rows.find(row => row.id === "dom");
    if (view.status !== "closed" || view.applied !== 1 ||
        view.duplicates !== 2 || view.stale !== 1 || view.rejected !== 1 ||
        dom.version !== 1 || dom.seats !== 12 ||
        fixture.source.readyState !== CLOSED || fixture.advance() !== false) {
      throw new Error("Chính sách một ID chưa được giữ");
    }
    return { status: view.status, applied: view.applied, seats: dom.seats };
  } finally {
    c.dispose();
  }
}
```

Hàm trả status closed, applied 1 và seats 12. Bản thứ hai không qua ngân sách nên không làm hạ hay nâng dữ liệu; chính sách dừng thay vì giải phóng Map để tiếp tục nhận.

### Đối chiếu bài 5

Dùng createManualProbe từ bài 3:

```javascript
function checkIndependentCourses() {
  const probe = createManualProbe();
  const c = createController({ createSource: () => probe.source, render() {} });
  c.start();
  probe.open();
  probe.update("dom-a", "dom", 1, 12);
  probe.update("events-a", "events", 1, 5);
  probe.update("dom-b", "dom", 2, 9);
  probe.update("events-old", "events", 1, 4);
  const view = c.snapshot();
  const dom = view.rows.find(row => row.id === "dom");
  const events = view.rows.find(row => row.id === "events");
  const correct = view.applied === 3 && view.stale === 1 &&
    dom.version === 2 && dom.seats === 9 &&
    events.version === 1 && events.seats === 5;
  c.stop();
  if (!correct || !probe.closed) throw new Error("Lẫn version giữa hai khóa");
  return { applied: view.applied, stale: view.stale };
}
```

Mỗi khóa có bản chuẩn riêng. lastAppliedId cuối là dom-b, không phải events-old vì bản sau bị loại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nguồn ở OPEN chưa đủ để kết luận bản cập nhật tiếp theo dùng được cho bảng?
2. Một error đi kèm CONNECTING cho phép nói điều gì, và vì sao chưa thể ghi một mã HTTP cụ thể?
3. Nếu decoder từ chối JSON của một sự kiện, lastAppliedId có trở thành cursor yêu cầu trình duyệt phát lại hay không?
4. Vì sao hợp đồng ID riêng không rỗng của demo không áp dụng nguyên xi cho mọi luồng SSE?
5. Gọi close có phải chờ một sự kiện close của EventSource mới được ghi nhãn Dừng không? Việc mở đối tượng mới có tự resume dữ liệu cũ không?
6. Vì sao published28 đạt trong Node vẫn chưa đủ để xác nhận reconnect, bàn phím hoặc đọc màn hình trên trình duyệt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. OPEN chỉ mô tả nguồn. JSON, kiểu dữ liệu, ID, version và quyền của phiên vẫn có thể không đạt; chỉ sau các kiểm tra đó controller mới áp dụng hàng.
2. Có thể ghi đang chờ nối lại và giữ nhãn dữ liệu đã nhận. Event error không giao Response để đọc status; gán 401 hoặc 503 sẽ vượt bằng chứng đang có.
3. Không. lastAppliedId là sổ cục bộ của bản đã áp dụng, không phải acknowledgement gửi đi; lớp transport có vị trí riêng, còn phát lại cần hợp đồng dịch vụ.
4. lastEventId có thể kế thừa ID trước; field id rỗng cũng có ý nghĩa chuẩn. Quy tắc demo chỉ đúng với dịch vụ đã cam kết mỗi cập nhật có ID riêng, ổn định và không rỗng.
5. Không cần chờ sự kiện close riêng: controller ghi trạng thái khi chủ động đóng. Đối tượng mới không tự kế thừa vị trí đối tượng cũ; fixture còn reset toàn bộ phiên theo hợp đồng của bài.
6. Bộ thử chỉ kiểm code ứng dụng với EventTarget/MessageEvent và DOM giả. Nó không chạy EventSource native, HTTP hay công nghệ hỗ trợ; phải ghi NOT_TESTED cho các lớp đó.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt CONNECTING, OPEN, CLOSED với trạng thái hợp lệ của dữ liệu và độ mới của bảng.
- [ ] Đăng ký riêng message, course-update và course-complete; ghi rõ tên cuối là quy ước nghiệp vụ.
- [ ] Chỉ dùng ba kịch bản hữu hạn của fixture; HTML không tạo EventSource, socket hoặc yêu cầu mạng.
- [ ] Dữ liệu phải qua parse/schema trước mọi thay đổi hàng hoặc Map; seats 0 hợp lệ, chuỗi số bị từ chối.
- [ ] ID lặp cùng fingerprint không tăng applied; ID mâu thuẫn đóng nguồn và giữ hàng đã xác nhận.
- [ ] Version được so theo từng khóa; bản cũ không hạ dữ liệu và không chiếm ngân sách ID đã áp dụng.
- [ ] Ngân sách 24 ID có đường dừng rõ; không gọi nó là giới hạn của EventSource hoặc bảo đảm exactly-once.
- [ ] Bản cũ vẫn có nhãn khi reconnect/stopped/closed; không giả làm dữ liệu đang cập nhật trực tiếp.
- [ ] Start đôi bị chặn cả trong CONNECTING; error tạm thời không tạo thêm nguồn.
- [ ] Stop/dispose thu hồi quyền trước gỡ listener/close; kiểm callback đã lưu sau dừng và sau phiên mới.
- [ ] Tách lastAppliedId khỏi cursor transport và ghi rõ đối tượng mới không tự resume phiên cũ.
- [ ] Ghi riêng bằng chứng model/DOM giả; native SSE/HTTP/Last-Event-ID/bfcache/bàn phím/AT còn NOT_TESTED nếu chưa chạy.

## Giới hạn bằng chứng và kết luận

Bài cung cấp một controller có thể quan sát theo từng bước, một nguồn sự kiện giả hữu hạn và các kiểm tra có kết quả đối chiếu. Chúng giúp tách parse/schema, chống giao lặp, thứ tự dữ liệu, quyền công bố và vòng đời nguồn.

Phần này không phải server SSE, không phải client thay thế EventSource chuẩn và không phải thư viện dùng nguyên trạng cho mọi luồng sản xuất. Không có xác nhận native HTTP, reconnect delay, Last-Event-ID, CORS, proxy buffering, hành vi nền/bfcache, hiệu năng, bộ nhớ, bàn phím hoặc công nghệ hỗ trợ. Cần ghi NOT_TESTED cho lớp chưa thực sự chạy, kể cả khi toàn bộ test logic đã đạt.

Điểm mang sang dự án là cách đặt câu hỏi: ai mở nguồn, ai đóng, bản dữ liệu nào được quyền công bố, khi nào dữ liệu giữ lại không còn mới, và hệ thống sẽ làm gì khi cursor thiếu hoặc ID mâu thuẫn. EventSource giải quyết cơ chế nhận, còn các câu trả lời ấy vẫn là trách nhiệm của ứng dụng.

## Tài liệu tham khảo

- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): API, trạng thái, định dạng và thiết lập lại.
- [WHATWG DOM — EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): đăng ký, gỡ và phát sự kiện; cơ sở của test double.
- [MDN — EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource): đối chiếu giao diện và loại sự kiện.
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): cách đọc các field và sự kiện có tên.
- [MDN — EventSource.close](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/close): ý nghĩa đóng đối tượng.
