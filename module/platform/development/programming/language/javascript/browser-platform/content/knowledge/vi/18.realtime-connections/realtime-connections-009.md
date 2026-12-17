# Giải phóng kết nối theo vòng đời trang và component

> **Trọng tâm bài học:** Thu hồi nguồn, listener, timer và quyền công bố theo đúng lượt sở hữu khi component hoặc trang thay đổi vòng đời. **Nguyên tắc cốt lõi:** Mất nhu cầu thì thu hồi quyền trước khi yêu cầu đóng tài nguyên; chỉ tạo lượt mới khi toàn bộ điều kiện còn cho phép, không hồi sinh controller đã dispose.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập bảng chủ sở hữu cho nguồn, listener, timer và công việc đang chờ.
- Tách tháo component, tạm ngưng trang, ẩn tab và hủy hẳn một controller.
- Viết cleanup gọi lặp lại mà không đóng nhầm tài nguyên mới.
- Ngăn kết quả đã bắt đầu giải mã trước cleanup công bố sau cleanup.
- Khởi động lại bằng lượt mới thay vì cố tái sử dụng nguồn đã đóng.
- Báo cáo riêng kết quả kiểm tra mô hình và hành vi chưa thử trên trình duyệt thật.

Một bảng thông báo lớp học không còn xuất hiện trên màn hình, nhưng listener cũ vẫn giữ tham chiếu đến bảng. Một lượt giải mã đã bắt đầu trước khi rời trang tiếp tục hoàn tất sau khi bảng mới được gắn. Chỉ gọi `close()` ở một chỗ không giải quyết được cả hai vấn đề.

Bài này tổ chức trách nhiệm theo **chủ sở hữu của tài nguyên**. Khi chủ sở hữu không còn cần luồng cập nhật, nó phải ngừng tạo việc mới, thu hồi quyền công bố của việc cũ, bỏ listener và yêu cầu đóng nguồn. Nếu được gắn lại hoặc được hiển thị lại, một lượt sở hữu mới bắt đầu với dữ liệu được đánh dấu đúng mức tin cậy.

Phòng thực hành là một tệp HTML ngoại tuyến. Nguồn, đồng hồ và hộp giải mã đều là mô hình hữu hạn do bài tạo ra. Không có WebSocket, EventSource, URL dịch vụ, tài khoản, cookie, bộ nhớ bền vững hoặc lời gọi mạng. Mục tiêu là quan sát việc tài nguyên có còn thuộc về đúng lượt hay không, không phải thử handshake hay đo hiệu năng trình duyệt.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết hàm đóng kín, Promise, `async`/`await`, `EventTarget`, thao tác DOM và cách đọc các thuộc tính trạng thái. Không cần máy chủ hay thư viện. Các số giới hạn trong ví dụ là hợp đồng của phòng thực hành, không phải giới hạn của nền tảng.

## 2. Bốn câu hỏi trước khi viết cleanup

### 2.1. Ai tạo thì ai chịu trách nhiệm kết thúc?

Xét một bảng cập nhật chỉ tồn tại khi màn hình lớp học đang được gắn:

| Tài nguyên | Chủ sở hữu trong bài | Kết thúc khi nào? |
| --- | --- | --- |
| Một nguồn cập nhật giả | Lượt kết nối hiện tại | Bảng tháo, cổng hoạt động đóng, nguồn kết thúc hoặc toàn bộ controller bị hủy |
| Ba listener của nguồn | Cùng lượt kết nối | Cùng lúc thu hồi lượt |
| Một timer làm mới nhãn giả lập | Cùng lượt kết nối | Được xóa khi thu hồi lượt; tự hết sau tối đa bốn nhịp |
| Promise giải mã đã nhận | Một công việc của lượt | Có thể vẫn hoàn tất, nhưng không còn quyền công bố sau thu hồi |
| Listener `pagehide`/`pageshow`/`visibilitychange` | Cầu nối cấp tài liệu | Tồn tại trong khi ứng dụng còn dùng; bỏ khi `dispose` hoặc đặt lại demo |
| Listener các nút điều khiển demo | Vỏ trang thực hành | Không tạo lại theo từng lượt kết nối |

Nếu component dùng một nguồn dùng chung cho nhiều panel, component thường chỉ sở hữu **đăng ký của nó**, không sở hữu toàn bộ nguồn. Khi đó việc tháo một panel phải hủy đăng ký của panel; việc đóng nguồn thuộc service dùng chung. Ví dụ này cố ý chọn một bảng, một chủ sở hữu để chưa phải thêm bộ đếm subscriber.

### 2.2. Điều gì phải chấm dứt ngay trong logic?

Lời yêu cầu đóng tài nguyên và quyền cập nhật giao diện là hai hợp đồng khác nhau. Thiết kế cần thu hồi quyền cập nhật ngay, kể cả khi lớp bên dưới chưa dừng vật lý.

Giả sử lượt A đã nhận một thông điệp, bắt đầu giải mã rồi trả về Promise đang chờ. Sau đó bảng bị tháo, A được đóng và lượt B được tạo. Khi Promise của A hoàn tất, handler phải nhận ra A không còn là lượt hiện tại. Gỡ listener chỉ ngăn lần gọi mới qua listener ấy; nó không quay ngược một hàm bất đồng bộ đã chạy.

Vì vậy ví dụ dùng cả:

1. `AbortController` để nhóm listener của một lượt.
2. `close()` rõ ràng cho nguồn.
3. `clear()` rõ ràng cho timer giả lập.
4. So sánh chính đối tượng lượt trước và sau `await`.

Tùy chọn `signal` của `addEventListener` giúp bỏ listener khi signal bị abort; nó không tự đóng một nguồn WebSocket hoặc EventSource chỉ vì bạn dùng cùng signal cho listener. [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget)

### 2.3. Có thể quay lại không?

`unmount()` trong bài chỉ nói bảng không còn được gắn. Controller vẫn sống và có thể `mount()` lại. Ngược lại, `dispose()` là trạng thái cuối: mọi cổng sau đó đều bị bỏ qua, không tự tạo nguồn mới.

Đặt lại demo tạo **một thế giới mới**, không reset đối tượng đã dispose. Phân biệt này giúp tránh việc cleanup cuối cùng vô tình trở thành một nút tạm dừng.

### 2.4. Dữ liệu cũ sẽ được trình bày như thế nào?

Bài giữ ảnh chụp cuối sau khi đóng lượt nhưng đặt `stale: true`. Khi mở lượt mới, ảnh cũ bị xóa; dữ liệu chỉ xuất hiện lại sau khi một snapshot mới qua giải mã và kiểm tra.

Đó là chính sách giao diện của bài. Sản phẩm khác có thể giữ ảnh cũ trong lúc chờ, nhưng cần nhãn rõ. Không nên dùng việc đối tượng nguồn còn tồn tại hoặc trạng thái kết nối là mở để khẳng định dữ liệu trên màn hình đã được xác nhận mới.

## 3. Các tín hiệu vòng đời không có cùng ý nghĩa

### 3.1. Gắn và tháo component

Một router có thể bỏ một panel mà tài liệu vẫn còn mở. Panel không nên đợi sự kiện rời toàn bộ trang mới bỏ nguồn của riêng nó. Trong demo, hai nút Gắn bảng và Tháo bảng gọi trực tiếp hai phương thức tương ứng.

Nếu viết custom element, nơi nối gọi phải theo trách nhiệm tương tự: callback gắn gọi `mount`, callback tháo gọi `unmount`; việc hủy controller vĩnh viễn là quyết định riêng của lớp quản lý phần tử. Cùng một phần tử có thể rời rồi vào cây lại, nên không được mặc định lần tháo nào cũng là kết thúc không thể quay lại. Callback lifecycle và thời điểm thực thi được định nghĩa trong [WHATWG HTML: custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions).

Bài không cài custom element. Điều cần học là hợp đồng mà wrapper phải gọi, thay vì phụ thuộc vào một framework cụ thể.

### 3.2. `pagehide` và `pageshow`

Cầu nối của demo đóng cổng tài liệu khi nhận `pagehide`, mở lại khi nhận `pageshow`. Với `pagehide`, `persisted: true` nói tài liệu có khả năng được dùng lại; không hứa chắc lần quay lại sẽ phục hồi từ bộ nhớ đệm. Với `pageshow`, giá trị true phân biệt việc hiển thị lại tài liệu được giữ với lần tải mới. [WHATWG HTML: PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface)

Việc xử lý hai sự kiện tạo đường quay lại cho ứng dụng; nó không chứng minh trang đã đủ điều kiện vào back/forward cache. Cần một phép thử điều hướng thật trên engine mục tiêu để kết luận điều đó.

Demo có hai nút Đóng cổng trang mô phỏng và Mở cổng trang mô phỏng. Chúng chỉ gọi model, không phát sự kiện giả lên `window`, không thay history và không kiểm thử back/forward cache.

### 3.3. `visibilitychange`

`document.visibilityState` và sự kiện `visibilitychange` thuộc khả năng hiển thị tài liệu. Chúng không phải tín hiệu component đã bị tháo. [WHATWG HTML: Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility)

Chính sách của phòng học này là không cần tiếp tục luồng trực tiếp khi tab thực bị ẩn. Vì vậy cổng hiển thị thực cũng làm lượt bị thu hồi. Đây là lựa chọn tiết chế hoạt động cho bài đọc, không phải quy tắc bắt buộc cho mọi ứng dụng. Trở lại visible chỉ mở lại nếu bảng vẫn được gắn và các cổng khác đều cho phép.

Không dùng `blur` để thay cho hidden: một cửa sổ mất focus không đồng nghĩa với việc tài liệu không còn được nhìn thấy.

### 3.4. Không giao việc thiết yếu cho một thông báo cuối cùng

Cleanup cục bộ nên diễn ra khi chủ sở hữu biết nó không còn cần nguồn, không đợi một lời chào cuối cùng từ mạng. Không có bước đợi ACK hay gọi máy chủ trong các handler lifecycle của bài. Các bước unload có điều kiện và không phải cam kết rằng mọi lần tiến trình kết thúc đều cho mã ứng dụng hoàn tất công việc. [WHATWG HTML: unloading documents](https://html.spec.whatwg.org/multipage/document-lifecycle.html#unloading-documents)

Nếu cần lưu một bản nháp, hãy thiết kế việc lưu trong chính luồng chỉnh sửa và trạng thái xác nhận của nó. Đó là một bài toán khác, không nên trộn vào việc thu hồi listener và nguồn chỉ đọc.

## 4. Thứ tự kết thúc một lượt

Hãy chú ý thứ tự, không chỉ số hàm được gọi:

1. Tách lượt khỏi biến `active` để mọi callback thấy nó đã mất quyền; đánh dấu ảnh cũ và ghi lý do thu hồi ngay trong trạng thái.
2. Abort nhóm listener của lượt.
3. Xóa timer của lượt nếu còn.
4. Yêu cầu nguồn đóng.
5. Để lớp giao diện công bố trạng thái sau thay đổi; không khôi phục quyền của lượt đã thu hồi.

Fixture cố ý phát `close` đồng bộ bên trong `close()`. Điều đó khắc nghiệt hơn cách phân phối sự kiện mạng thực và giúp phát hiện thiết kế phụ thuộc vào việc callback đóng luôn đến sau. Vì `active` đã bị tách và listener đã bỏ, cleanup không chạy ngược để đóng một nguồn mới.

Trong WebSocket thật, `close()` khởi động hoặc tham gia tiến trình đóng chứ không là Promise chờ đóng xong; không được suy ACK nghiệp vụ từ nó. Bỏ tham chiếu JavaScript cũng không thay việc gọi cleanup. [WHATWG WebSockets: interface và garbage collection](https://websockets.spec.whatwg.org/#the-websocket-interface)

Với EventSource, `close()` dừng các fetch của đối tượng và chuyển nó sang CLOSED. Muốn một vòng nhận mới sau khi đã đóng chủ động, ứng dụng cần một đối tượng mới theo chính sách của nó. [WHATWG HTML: EventSource](https://html.spec.whatwg.org/multipage/server-sent-events.html#the-eventsource-interface)

Hai API không cùng bộ mã trạng thái. Adapter cụ thể cần dịch hợp đồng đúng loại nguồn, không dùng chung số OPEN/CLOSED theo trí nhớ.

### 4.1. Đường đi của quyền sở hữu

Sơ đồ mô tả controller của phòng thử, không phải thuật toán vòng đời của trình duyệt. Nhánh công bố kiểm lại record cụ thể sau bước giải mã; nhánh đóng không nối ngược tới tạo nguồn.

```mermaid
flowchart TD
  A["mount, cổng thay đổi hoặc dispose"] --> B{"Toàn bộ điều kiện cho phép?"}
  B -->|Không| C["Tách active; đánh dấu stale và lý do"]
  C --> D{"Có record cũ?"}
  D -->|Không| E["Kết thúc thu hồi, không tạo nguồn"]
  D -->|Có| F["Abort listener của record"]
  F --> G["Xóa timer thuộc record"]
  G --> H["Yêu cầu nguồn cũ đóng"]
  H --> E
  B -->|Có| I{"Đã có active?"}
  I -->|Có| J["Giữ lượt, không nhân đôi nguồn"]
  I -->|Không| K["Tạo nguồn và record mới; xóa data cũ"]
  K --> L["Đăng ký listener theo signal"]
  L --> M["Nguồn open: tạo timer hữu hạn"]
  L --> N["Nhận message của record"]
  N --> O{"Record còn sở hữu?"}
  O -->|Không| P["Không bắt đầu giải mã mới"]
  O -->|Có| Q["Chờ giải mã snapshot"]
  Q --> R{"Record vẫn sở hữu sau await?"}
  R -->|Không| S["Tăng ignored, không sửa data hay reason"]
  R -->|Có| T{"Revision mới hơn data hiện tại?"}
  T -->|Không| S
  T -->|Có| U["Công bố snapshot; stale false"]
```

Nếu nguồn tự kết thúc, listener close chỉ thu hồi record. Nút Mở lại lượt đi qua cùng điều kiện start; dispose làm điều kiện không bao giờ đạt trên controller cũ.

## 5. Hợp đồng phòng thực hành

Mỗi thế giới demo có giới hạn sau:

| Thành phần | Hợp đồng cố định |
| --- | --- |
| Nguồn | Tối đa 12 nguồn giả; tại một thời điểm controller sở hữu nhiều nhất một |
| Snapshot của mỗi nguồn | Hai chuỗi JSON nhúng cho lớp `A`, revision 1 và 2 |
| Hộp giải mã | Tối đa tám công việc cùng chờ; hoàn tất bằng nút riêng |
| Đồng hồ tay | Từ 0 tới 20.000 ms; chỉ tiến theo bước 1.000 ms |
| Timer của lượt | Tối đa một timer đang chờ; tối đa bốn nhịp mỗi lượt |
| Điều kiện có nguồn | Bảng gắn, cổng trang và hiển thị mô phỏng mở, cổng trang và hiển thị thực mở, chưa dispose |
| Khi nguồn tự kết thúc | Không tự reconnect; có nút Mở lại lượt nếu các cổng cho phép |
| Khi mất quyền | Không tiếp nhận sự kiện mới qua listener cũ; kết quả giải mã cũ chỉ làm tăng bộ đếm bị bỏ qua |
| Khi dispose | Trạng thái cuối; nút Gắn bảng không có tác dụng tới khi Đặt lại |

Mỗi thông điệp là **snapshot đầy đủ** của một lớp giả. Revision chỉ được dùng để tránh áp dụng snapshot lùi trong cùng lượt; không phải cursor SSE hay ACK WebSocket.

Hộp giải mã giữ Promise sau khi đóng nguồn có chủ đích. Đây là dụng cụ để quan sát callback đang chạy, không phải lời khuyên giữ công việc vô hạn trong ứng dụng. Giới hạn tám việc ngăn bài thực hành tự tích lũy không giới hạn.

### 5.1. Kết quả đầu-cuối cần quan sát

Mở bản HTML mới rồi thực hiện:

1. Gắn bảng → nguồn 1 đang connecting, chưa có timer.
2. Mở nguồn giả → trạng thái open, một timer chờ.
3. Nhận snapshot → một công việc giải mã chờ; dữ liệu chưa xuất hiện.
4. Tháo bảng → live source và timer về 0.
5. Hoàn tất giải mã → `ignored` tăng, không có snapshot được công bố.
6. Gắn bảng, mở nguồn giả, nhận và hoàn tất snapshot mới → dữ liệu lớp A xuất hiện, `stale` là false.

Đó là đường thử chính chứng minh tại sao đóng nguồn vẫn cần kiểm quyền sau `await`.

## 6. Ví dụ hoàn chỉnh: bảng lớp học không có kết nối thật

**Dữ kiện của sản phẩm mẫu:** một bảng lớp A, hai snapshot nhúng với revision 1/2 và seats 3/2; một giải mã chỉ hoàn tất khi người học bấm nút. **Đầu ra cần đạt:** sau đường thử gắn A → mở → nhận → tháo → giải mã muộn, live và timer pending bằng 0, accepted bằng 0, ignored bằng 1; gắn lượt B rồi nhận/giải mã mới được hiển thị 3 chỗ với stale false. Nhánh nguồn tự kết thúc không mở lại ngầm; nhánh dispose chặn mọi tạo nguồn tiếp theo.

Lưu toàn bộ khối dưới thành một tệp HTML cục bộ. Mở nó trong trình duyệt có `EventTarget`, `MessageEvent`, `AbortController` và Promise. Các nút mô phỏng không phát `pagehide` hay `pageshow` thật. Cầu nối thực ở cuối script chỉ quan sát sự kiện của trang đang mở và không tạo vận chuyển mạng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
  <title>Phòng thử cleanup lớp học ngoại tuyến</title>
  <style>
    body { font: 1rem/1.5 system-ui, sans-serif; max-width: 70rem; margin: auto; padding: 1rem; }
    fieldset { margin-block: 1rem; border: 1px solid #87929e; }
    button { font: inherit; padding: .5rem .7rem; margin: .2rem; }
    button:focus-visible { outline: 3px solid #075ec2; outline-offset: 2px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f0f3f6; padding: 1rem; }
    .notice { border-left: .3rem solid #806000; padding-left: .7rem; }
    #classroom { padding: 1rem; border: 2px solid #607080; }
    [hidden] { display: none; }
  </style>
</head>
<body>
  <h1>Giải phóng theo chủ sở hữu</h1>
  <p class="notice">Chỉ có nguồn giả, đồng hồ tay và hai snapshot nhúng.
    Không có socket, HTTP, tài khoản, lưu trữ hay mạng.</p>
  <fieldset>
    <legend>Chủ sở hữu bảng</legend>
    <button type="button" id="mount">Gắn bảng</button>
    <button type="button" id="unmount">Tháo bảng</button>
    <button type="button" id="restart">Mở lại lượt</button>
    <button type="button" id="dispose">Dispose toàn bộ</button>
    <button type="button" id="reset">Đặt lại thế giới</button>
  </fieldset>
  <fieldset>
    <legend>Cổng mô phỏng, không phải sự kiện trình duyệt</legend>
    <button type="button" id="pageAway">Đóng cổng trang mô phỏng</button>
    <button type="button" id="pageBack">Mở cổng trang mô phỏng</button>
    <button type="button" id="hide">Ẩn tab mô phỏng</button>
    <button type="button" id="show">Hiện tab mô phỏng</button>
  </fieldset>
  <fieldset>
    <legend>Điều khiển dữ kiện ngoại tuyến</legend>
    <button type="button" id="open">Mở nguồn giả</button>
    <button type="button" id="push">Nhận snapshot kế</button>
    <button type="button" id="decode">Hoàn tất một giải mã</button>
    <button type="button" id="finish">Nguồn tự kết thúc</button>
    <button type="button" id="tick">Tiến đồng hồ 1.000 ms</button>
    <button type="button" id="test">Chạy tự kiểm logic độc lập</button>
  </fieldset>
  <p id="status" role="status" aria-live="polite"></p>
  <section id="classroom" aria-labelledby="boardTitle" hidden>
    <h2 id="boardTitle">Bảng lớp A</h2>
    <p id="snapshot">Chưa có snapshot được chấp nhận.</p>
  </section>
  <h2>Báo cáo trạng thái</h2>
  <p>live và pending dưới đây là bộ đếm của mô hình, không phải số kết nối hệ điều hành.</p>
  <pre id="report"></pre>
<script>
"use strict";

const FIXED_TEXTS = Object.freeze([
  '{"room":"A","revision":1,"seats":3}',
  '{"room":"A","revision":2,"seats":2}'
]);
const GATES = Object.freeze(["page", "visible", "realPage", "realVisible"]);

function createManualClock() {
  let now = 0;
  let serial = 0;
  const tasks = new Map();
  return Object.freeze({
    now: () => now,
    pending: () => tasks.size,
    after(ms, task) {
      if (!Number.isInteger(ms) || ms <= 0 || typeof task !== "function") {
        throw new TypeError("CLOCK_INPUT");
      }
      if (now + ms > 20000) return null;
      if (tasks.size >= 6) throw new RangeError("CLOCK_CAPACITY");
      const id = ++serial;
      tasks.set(id, { at: now + ms, task });
      return id;
    },
    clear(id) { tasks.delete(id); },
    advance(ms) {
      if (!Number.isInteger(ms) || ms < 0 || now + ms > 20000) {
        throw new RangeError("CLOCK_HORIZON");
      }
      const target = now + ms;
      let count = 0;
      while (true) {
        const next = [...tasks.entries()]
          .filter(([, item]) => item.at <= target)
          .sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
        if (!next) break;
        if (++count > 24) throw new RangeError("CLOCK_STEPS");
        tasks.delete(next[0]);
        now = next[1].at;
        next[1].task();
      }
      now = target;
      return count;
    },
    clearAll() { tasks.clear(); }
  });
}

function validateSnapshot(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError("SNAPSHOT_OBJECT");
  }
  const keys = Object.keys(value).sort().join(",");
  if (keys !== "revision,room,seats" || value.room !== "A" ||
      !Number.isInteger(value.revision) || value.revision < 1 || value.revision > 2 ||
      !Number.isInteger(value.seats) || value.seats < 0 || value.seats > 4) {
    throw new TypeError("SNAPSHOT_CONTRACT");
  }
  return Object.freeze({ room: value.room, revision: value.revision, seats: value.seats });
}

function createDecoder() {
  const jobs = [];
  return Object.freeze({
    pending: () => jobs.length,
    read(raw) {
      if (jobs.length >= 8) return Promise.reject(new RangeError("DECODE_CAPACITY"));
      if (typeof raw !== "string" || !FIXED_TEXTS.includes(raw)) {
        return Promise.reject(new TypeError("FIXTURE_TEXT"));
      }
      return new Promise((resolve, reject) => jobs.push({ raw, resolve, reject }));
    },
    completeOne() {
      const job = jobs.shift();
      if (!job) return false;
      try { job.resolve(validateSnapshot(JSON.parse(job.raw))); }
      catch (error) { job.reject(error); }
      return true;
    },
    finishAll() {
      let count = 0;
      while (jobs.length) { this.completeOne(); count++; }
      return count;
    }
  });
}

function createSourceFactory() {
  const instances = [];
  function create() {
    if (instances.length >= 12) throw new RangeError("SOURCE_BUDGET");
    const target = new EventTarget();
    let readyState = 0;
    let index = 0;
    let closes = 0;
    const source = Object.freeze({
      id: instances.length + 1,
      get readyState() { return readyState; },
      get closeCalls() { return closes; },
      addEventListener: target.addEventListener.bind(target),
      open() {
        if (readyState !== 0) return false;
        readyState = 1;
        target.dispatchEvent(new Event("open"));
        return true;
      },
      push() {
        if (readyState !== 1 || index >= FIXED_TEXTS.length) return false;
        const data = FIXED_TEXTS[index++];
        target.dispatchEvent(new MessageEvent("message", { data }));
        return true;
      },
      finish() {
        if (readyState === 3) return false;
        readyState = 3;
        target.dispatchEvent(new Event("close"));
        return true;
      },
      close() {
        if (readyState === 3) return;
        closes++;
        readyState = 3;
        // Cố ý đồng bộ để kiểm tra thứ tự thu hồi quyền.
        target.dispatchEvent(new Event("close"));
      }
    });
    instances.push(source);
    return source;
  }
  return Object.freeze({
    create,
    latest: () => instances.at(-1) ?? null,
    stats: () => Object.freeze({
      created: instances.length,
      live: instances.filter(item => item.readyState !== 3).length,
      requestedClose: instances.reduce((sum, item) => sum + item.closeCalls, 0)
    })
  });
}

function createLifecycleOwner({ factory, decoder, clock }) {
  let mounted = false;
  let disposed = false;
  const gates = { page: true, visible: true, realPage: true, realVisible: true };
  let active = null;
  let data = null;
  let stale = true;
  let reason = "initial";
  let started = 0;
  let accepted = 0;
  let ignored = 0;
  let decodeErrors = 0;
  let cleanupFaults = 0;
  let ticks = 0;

  const eligible = () => !disposed && mounted && Object.values(gates).every(Boolean);
  const owns = record => active === record && !record.scope.signal.aborted && eligible();

  function retire(nextReason) {
    const old = active;
    active = null; // Thu hồi quyền trước mọi thao tác có thể gọi ngược.
    stale = true;
    reason = nextReason;
    if (!old) return;
    old.scope.abort();
    if (old.timer !== null) {
      clock.clear(old.timer);
      old.timer = null;
    }
    try { old.source.close(); }
    catch { cleanupFaults++; }
  }

  function armLabelTick(record) {
    if (!owns(record) || record.timer !== null || record.tickCount >= 4) return;
    record.timer = clock.after(1000, () => {
      record.timer = null;
      if (!owns(record)) return;
      record.tickCount++;
      ticks++;
      armLabelTick(record);
    });
  }

  async function receive(record, raw) {
    if (!owns(record)) return;
    try {
      const next = await decoder.read(raw);
      if (!owns(record)) { ignored++; return; }
      if (data && next.revision <= data.revision) { ignored++; return; }
      data = next;
      stale = false;
      accepted++;
    } catch {
      if (!owns(record)) { ignored++; return; }
      decodeErrors++;
      reason = "decode-rejected";
    }
  }

  function start() {
    if (!eligible() || active) return false;
    let source;
    try { source = factory.create(); }
    catch { reason = "fixture-source-budget"; return false; }
    const record = {
      source, scope: new AbortController(), timer: null, tickCount: 0, phase: "connecting"
    };
    active = record;
    data = null;
    stale = true;
    reason = "new-session";
    started++;
    const options = { signal: record.scope.signal };
    source.addEventListener("open", () => {
      if (!owns(record) || record.phase === "open") return;
      record.phase = "open";
      reason = "opened";
      armLabelTick(record);
    }, options);
    source.addEventListener("message", event => {
      void receive(record, event.data);
    }, options);
    source.addEventListener("close", () => {
      if (active !== record) return;
      retire("source-ended");
      // Không tự gọi start trong close.
    }, options);
    return true;
  }

  function reconcile(nextReason) {
    if (!eligible()) retire(nextReason);
    else if (!active) start();
  }

  return Object.freeze({
    mount() {
      if (disposed || mounted) return false;
      mounted = true;
      reconcile("mounted");
      return true;
    },
    unmount() {
      if (disposed || !mounted) return false;
      mounted = false;
      reconcile("unmounted");
      return true;
    },
    setGate(name, value) {
      if (!GATES.includes(name) || typeof value !== "boolean") throw new TypeError("GATE");
      if (disposed || gates[name] === value) return false;
      gates[name] = value;
      reconcile("gate-" + name + "-" + value);
      return true;
    },
    restart() { return start(); },
    dispose() {
      if (disposed) return false;
      disposed = true;
      mounted = false;
      retire("disposed");
      return true;
    },
    snapshot() {
      return Object.freeze({
        mounted, disposed,
        gates: Object.freeze({ ...gates }),
        phase: disposed ? "disposed" : active ? active.phase : "inactive",
        reason, sessionId: active ? active.source.id : null,
        data: data ? Object.freeze({ ...data }) : null,
        stale, started, accepted, ignored, decodeErrors, cleanupFaults, ticks
      });
    }
  });
}

function createWorld() {
  const factory = createSourceFactory();
  const decoder = createDecoder();
  const clock = createManualClock();
  const app = createLifecycleOwner({ factory, decoder, clock });
  return Object.freeze({
    factory, decoder, clock, app,
    report: () => ({
      owner: app.snapshot(), sourceModel: factory.stats(),
      clockModel: { now: clock.now(), pending: clock.pending() },
      decodeModel: { pending: decoder.pending() }
    })
  });
}

function attachPageBridge({ win, doc, app, changed }) {
  const scope = new AbortController();
  app.setGate("realVisible", doc.visibilityState === "visible");
  win.addEventListener("pagehide", event => {
    app.setGate("realPage", false);
    changed("pagehide thực; persisted=" + Boolean(event.persisted));
  }, { signal: scope.signal });
  win.addEventListener("pageshow", event => {
    // Đồng bộ visibility trước khi cho phép mở lại.
    app.setGate("realVisible", doc.visibilityState === "visible");
    app.setGate("realPage", true);
    changed("pageshow thực; persisted=" + Boolean(event.persisted));
  }, { signal: scope.signal });
  doc.addEventListener("visibilitychange", () => {
    app.setGate("realVisible", doc.visibilityState === "visible");
    changed("visibilitychange thực: " + doc.visibilityState);
  }, { signal: scope.signal });
  let ended = false;
  return Object.freeze({
    dispose() {
      if (ended) return;
      ended = true;
      scope.abort();
      app.dispose();
    }
  });
}

async function flushJobs() {
  await Promise.resolve();
  await Promise.resolve();
}

async function runChecks() {
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("CHECK: " + label);
    passed++;
  }
  const w = createWorld();
  const a = w.app;
  check(a.mount(), "mount lần đầu");
  check(!a.mount(), "mount lặp không mở nguồn nữa");
  const first = w.factory.latest();
  check(w.factory.stats().live === 1 && w.factory.stats().created === 1, "một chủ nguồn");
  check(w.clock.pending() === 0, "chưa open chưa có timer");
  first.open();
  check(w.clock.pending() === 1, "open có một timer");
  first.push();
  check(w.decoder.pending() === 1 && a.snapshot().data === null, "decode đang chờ");
  a.unmount();
  check(w.factory.stats().live === 0 && w.clock.pending() === 0, "tháo dọn nguồn/timer");
  check(!a.unmount() && first.closeCalls === 1, "cleanup lặp không đóng lại");
  w.decoder.completeOne();
  await flushJobs();
  check(a.snapshot().accepted === 0 && a.snapshot().ignored === 1, "kết quả cũ mất quyền");
  a.mount();
  const second = w.factory.latest();
  second.open(); second.push(); w.decoder.completeOne();
  await flushJobs();
  check(second !== first && a.snapshot().data.seats === 3, "remount nguồn mới");
  check(!a.snapshot().stale && a.snapshot().accepted === 1, "snapshot được xác nhận");
  w.clock.advance(1000);
  check(a.snapshot().ticks === 1 && w.clock.pending() === 1, "timer có chủ sở hữu");
  a.setGate("visible", false);
  check(w.factory.stats().live === 0 && a.snapshot().stale, "ẩn mô phỏng thu hồi");
  a.setGate("page", false);
  a.setGate("visible", true);
  check(w.factory.stats().created === 2, "một cổng khác đóng thì chưa mở");
  a.setGate("page", true);
  check(w.factory.stats().created === 3, "mọi cổng mở mới tạo lượt");
  const third = w.factory.latest();
  third.finish();
  check(w.factory.stats().created === 3 && w.factory.stats().live === 0, "close không reconnect ngầm");
  a.setGate("page", true);
  check(w.factory.stats().created === 3, "tín hiệu cùng giá trị là no-op");
  check(a.restart() && w.factory.stats().created === 4, "restart có chủ ý");
  const fourth = w.factory.latest();
  fourth.open(); fourth.push();
  a.dispose(); a.dispose();
  check(w.clock.pending() === 0 && w.factory.stats().live === 0, "dispose dọn ngay");
  w.decoder.completeOne(); await flushJobs();
  check(a.snapshot().ignored === 2 && a.snapshot().disposed, "dispose chặn continuation");
  check(!a.mount() && !a.restart(), "dispose là cuối");
  const e = createWorld();
  e.app.setGate("realVisible", false);
  e.app.mount();
  check(e.factory.stats().created === 0, "cổng thực ẩn chặn tạo nguồn");
  e.app.setGate("realVisible", true);
  e.factory.latest().open();
  e.clock.advance(4000);
  check(e.app.snapshot().ticks === 4 && e.clock.pending() === 0, "timer hữu hạn bốn nhịp");
  e.app.dispose();
  check(e.factory.stats().live === 0 && e.decoder.pending() === 0, "thế giới test sạch");
  return { passed, evidence: "logic + EventTarget/AbortController, không phải browser/network" };
}

const byId = id => document.getElementById(id);
let world;
let bridge;
let note = "Chưa gắn bảng.";
let uiBusy = false;

function render() {
  const state = world.app.snapshot();
  byId("classroom").hidden = !state.mounted;
  byId("snapshot").textContent = state.data
    ? "Lớp " + state.data.room + ": " + state.data.seats + " chỗ; revision " +
      state.data.revision + (state.stale ? " — ảnh cũ, chưa xác nhận lại." : " — đã nhận trong lượt này.")
    : "Chưa có snapshot được chấp nhận trong lượt này.";
  byId("status").textContent = note;
  byId("report").textContent = JSON.stringify(world.report(), null, 2);
}

function resetWorld() {
  if (bridge) bridge.dispose();
  if (world) {
    world.clock.clearAll();
    world.decoder.finishAll();
  }
  world = createWorld();
  bridge = attachPageBridge({
    win: window, doc: document, app: world.app,
    changed(message) { note = message; render(); }
  });
  note = "Thế giới mới; cổng thực lấy từ tài liệu hiện tại. Chưa gắn bảng.";
  render();
}

function bind(id, action) {
  byId(id).addEventListener("click", async () => {
    if (uiBusy) return;
    uiBusy = true;
    try {
      note = await action();
      await flushJobs();
    } catch (error) {
      note = "Thao tác mô hình không hoàn tất: " + String(error.message);
    } finally {
      uiBusy = false;
      render();
    }
  });
}

bind("mount", () => world.app.mount() ? "Đã gắn bảng." : "Không đổi: đã gắn hoặc đã dispose.");
bind("unmount", () => world.app.unmount() ? "Đã tháo bảng và thu hồi lượt." : "Không đổi.");
bind("restart", () => world.app.restart() ? "Đã tạo lượt mới." : "Không đủ điều kiện hoặc đã có lượt.");
bind("dispose", () => { bridge.dispose(); return "Đã dispose; chỉ Đặt lại tạo thế giới mới."; });
bind("reset", () => { resetWorld(); return "Đã đặt lại; chưa gắn bảng."; });
bind("pageAway", () => { world.app.setGate("page", false); return "Cổng trang mô phỏng đóng; không phát pagehide."; });
bind("pageBack", () => { world.app.setGate("page", true); return "Cổng trang mô phỏng mở; không phát pageshow."; });
bind("hide", () => { world.app.setGate("visible", false); return "Cổng hiển thị mô phỏng đóng."; });
bind("show", () => { world.app.setGate("visible", true); return "Cổng hiển thị mô phỏng mở."; });
bind("open", () => world.factory.latest()?.open() ? "Nguồn giả đã mở." : "Không có nguồn connecting để mở.");
bind("push", () => world.factory.latest()?.push() ? "Đã xếp một giải mã; chưa công bố." : "Nguồn chưa mở hoặc đã hết hai snapshot.");
bind("decode", () => world.decoder.completeOne() ? "Đã hoàn tất một giải mã; xem quyền công bố." : "Không có giải mã chờ.");
bind("finish", () => world.factory.latest()?.finish() ? "Nguồn giả kết thúc; không reconnect ngầm." : "Không có nguồn sống.");
bind("tick", () => { const count = world.clock.advance(1000); return "Đã tiến đồng hồ tay; chạy " + count + " callback mô hình."; });
bind("test", async () => "Tự kiểm độc lập: " + JSON.stringify(await runChecks()));
resetWorld();
</script>
</body>
</html>
```

### 6.1. Vì sao có hai lớp cổng thực và mô phỏng?

Nếu nút Hiện tab mô phỏng có thể mở lại nguồn trong khi tài liệu thực đang hidden, bài đang trộn quyền của hai tầng. Cổng hoạt động ở đây là phép AND của bốn cổng cộng với trạng thái gắn bảng. Một cổng mô phỏng không thể ghi đè cổng thực.

`pageshow` đồng bộ lại visibility trước khi mở cổng tài liệu. Khi quay lại mà tài liệu vẫn hidden, bước mở cổng trang không tạo nguồn. Listener của cầu nối cấp tài liệu không bị bỏ chỉ vì component tạm tháo; nếu bỏ chúng khi `pagehide`, ứng dụng không còn nhận `pageshow` để quay lại.

Việc luôn mở lại khi mọi cổng vừa cho phép là chính sách của bài. Mô hình không suy tài khoản còn hợp lệ, không tiếp tục tác vụ ghi và không có cơ chế chạy kín sau khi người dùng rời màn hình.

### 6.2. Vì sao nhận snapshot có hai điểm kiểm quyền?

Kiểm trước `await` tránh bắt đầu thêm việc của lượt đã hết hạn. Kiểm sau `await` ngăn công bố từ việc đã bắt đầu đúng lúc nhưng hoàn tất quá muộn. Chỉ kiểm một trong hai không thể hiện đủ hợp đồng.

Trong `catch`, bài cũng kiểm quyền: một lỗi giải mã cũ không được thay `reason` của lượt mới. Nó chỉ được ghi vào bộ đếm `ignored` tổng hợp của model. Đây là số liệu học tập không chứa dữ liệu thông điệp, tài khoản hoặc lỗi dịch vụ thô.

Nếu sau giải mã bạn còn có một bước bất đồng bộ khác, hãy kiểm lại ngay trước lần commit cuối cùng. `AbortController` không tự thu hồi các tham chiếu mà mã ứng dụng đã giữ trong closure.

### 6.3. Vì sao `retire` không gọi `start`?

Gộp đóng và mở lại vào cùng hàm tạo nguy cơ cleanup sau cùng biến thành reconnect. `retire` chỉ giải phóng. `reconcile` diễn giải thay đổi vòng đời. `restart` là ý định rõ ràng khi nguồn tự kết thúc.

Một sự kiện close không được tự coi là sự đồng ý mở vòng mới. Khi học reconnect, cần một chính sách hữu hạn với điều kiện dừng riêng. Trong bài này, bấm lại cổng vốn đã true không được dùng làm nút reconnect gián tiếp; phương thức trả về không đổi.

### 6.4. Vì sao không đợi close event để bỏ listener?

Lượt không còn được phép sửa màn hình ngay khi chủ sở hữu mất nhu cầu. Đợi close event mới bỏ listener khiến quyền này phụ thuộc vào tốc độ kết thúc bên dưới. Bài bỏ listener và thu hồi trước, rồi mới yêu cầu đóng nguồn.

Một sản phẩm có thể cần quan sát kết quả đóng để chẩn đoán. Khi đó bộ quan sát ấy cần một chủ sở hữu và thời hạn riêng, không giữ nguyên listener cập nhật component đã tháo. Không trộn việc thu thập chẩn đoán hữu hạn với việc giữ màn hình sống.

### 6.5. Vì sao giới hạn decoder vẫn cần dù không có mạng?

Người học có thể gắn, nhận rồi tháo nhiều lần mà chưa hoàn tất các giải mã cũ. Nếu mỗi lần cứ tạo một Promise chờ mới vô hạn, demo sẽ dạy cleanup bằng một dụng cụ tự tích lũy.

Giới hạn tám việc làm bài thực hành có điểm dừng. Khi đầy, bộ đọc từ chối; nếu lượt còn hợp lệ, `decodeErrors` tăng. Điều này không là benchmark về bộ nhớ hoặc số Promise an toàn trong trình duyệt, chỉ là hợp đồng nhỏ để dễ đối chiếu.

Đặt lại kết thúc toàn bộ công việc của thế giới cũ sau khi controller cũ đã mất quyền. Continuation cũ không tham chiếu biến `world` mới; nó giữ owner cũ và không thể công bố vào owner mới.

## 7. Những hành trình nên chạy độc lập

Bắt đầu mỗi hàng bằng Đặt lại thế giới. Không cộng dồn bộ đếm của một hàng sang hàng khác.

| Hành trình | Các bước chính | Kết quả cần đối chiếu |
| --- | --- | --- |
| Gắn lặp | Gắn bảng hai lần | created 1, live 1, started 1 |
| Thu hồi trước open | Gắn rồi tháo | live 0, requestedClose 1, timer pending 0 |
| Giải mã muộn | Gắn, mở, nhận, tháo, hoàn tất giải mã | accepted 0, ignored 1, data null |
| Snapshot hợp lệ | Gắn, mở, nhận, hoàn tất giải mã | seats 3, revision 1, stale false |
| Hai snapshot | Chạy snapshot hợp lệ rồi nhận/hoàn tất lần nữa | seats 2, revision 2, accepted 2 |
| Ẩn mô phỏng | Có snapshot rồi Ẩn tab mô phỏng | live 0, stale true; bảng còn gắn |
| Kết hợp hai cổng | Gắn, ẩn mô phỏng, đóng cổng trang, hiện mô phỏng | Chưa tạo nguồn mới vì cổng trang còn false |
| Mở cổng cuối | Tiếp hàng trước, mở cổng trang | Lượt mới connecting; snapshot cũ đã xóa |
| Nguồn tự kết thúc | Gắn, mở, nguồn tự kết thúc | live 0, created không tự tăng; Mở lại lượt tạo nguồn mới |
| Dispose cuối | Gắn, mở, nhận, dispose, gắn, hoàn tất giải mã | disposed true; không tạo nguồn mới; ignored tăng |
| Timer hữu hạn | Gắn, mở, tiến đồng hồ bốn lần | ticks 4, clock pending 0 |
| Dọn timer | Gắn, mở, tiến một lần, tháo, tiến tiếp | ticks không tăng thêm sau tháo |

Khi kiểm tra tab thật, quay lại có thể khiến cầu nối mở một lượt mới nếu các cổng còn lại cho phép. Hãy đọc `realVisible`, `realPage`, `created` và `sessionId`, không so một bộ đếm cũ với hàng test đã bị gián đoạn bởi một sự kiện thật.

Nút Chạy tự kiểm dùng các thế giới riêng không gắn cầu nối vào `window`. Nó không làm thay dữ liệu đang thao tác bằng nút. Thành công của nó chỉ là bằng chứng cho các điều kiện trong hàm `runChecks`.

## 8. Đưa hợp đồng vào một component hoặc service

### 8.1. Wrapper cần nhỏ

Đặt việc khởi tạo controller ở nơi biết dependencies, rồi nối vòng đời component tới `mount` và `unmount`. Không cần lặp lại toàn bộ listener của nguồn trong mỗi callback vòng đời. Controller là nơi quyết định một lượt được tạo hay không.

Một wrapper tối thiểu theo ý tưởng sau, không phụ thuộc framework:

```js
function createPanelLifecycle(app) {
  let destroyed = false;
  return Object.freeze({
    attached() {
      if (destroyed) throw new Error("PANEL_DESTROYED");
      app.mount();
    },
    detached() {
      if (!destroyed) app.unmount();
    },
    destroy() {
      if (destroyed) return;
      destroyed = true;
      app.dispose();
    }
  });
}
```

Đây là wrapper của hợp đồng `app` đã có trong demo, không phải phần cài đặt component cụ thể. Trong router hoặc thư viện giao diện, dùng các callback thực sự tương ứng và kiểm thử thứ tự gắn/tháo của chính thư viện. Không gọi `destroy` cho một bước chỉ tạm rời cây nếu sau đó cùng controller còn được dùng lại.

### 8.2. Khi nguồn là dùng chung

Nếu hai panel cùng xem lớp A qua một service, bảng sở hữu nên đổi thành:

- Service sở hữu kết nối và chính sách dừng cuối.
- Mỗi panel sở hữu một subscriber và quyền commit vào DOM của nó.
- Tháo panel chỉ gọi unsubscribe tương ứng.
- Service không giữ DOM node hoặc callback của panel đã unsubscribe.
- Khi subscriber cuối rời đi, service có thể đóng theo chính sách hữu hạn đã định trước.

Không biến một biến toàn cục “đã mở” thành quyền sở hữu ngầm. Nó không trả lời ai sẽ đóng, ai còn đăng ký hoặc liệu callback đang chờ có còn được phép dùng dữ liệu.

Ví dụ hiện tại không triển khai dùng chung, vì `unmount` được phép đóng nguồn độc quyền. Không chép nguyên controller này vào hai panel rồi cùng truyền một nguồn duy nhất cho chúng.

### 8.3. Không sửa DOM là chưa đủ để chứng minh sạch

Một callback có thể không đổi màn hình nhưng vẫn giữ timer, đăng ký hoặc closure. Hãy kiểm tra từng nhóm tài nguyên bằng một công cụ có khả năng quan sát nó. Trong mô hình ta có các bộ đếm; trong trình duyệt thật cần theo dõi listener, heap, trạng thái vận chuyển và lifecycle tương ứng.

Ngược lại, một ảnh heap tại một thời điểm có đối tượng cũ không tự chứng minh leak dài hạn. Cần một quy trình lặp có ranh giới, chờ công việc hữu hạn kết thúc, loại trừ tham chiếu chủ ý của công cụ và đo đúng đối tượng. Bài này không thực hiện phép đo đó.

## 9. Kiểm thử đúng lớp

### 9.1. Logic owner

Những bất biến quan trọng có thể thử không cần giao diện:

- `mount` lặp không tạo hai nguồn.
- `unmount` lặp không đóng thêm nguồn.
- Mọi cổng không cho phép đều khiến active về null.
- Đóng một cổng sau khi đã chụp dữ liệu đánh dấu stale.
- Một công việc giải mã từ lượt cũ không ghi data hoặc reason của lượt mới.
- Close của lượt cũ không đóng lượt mới.
- Không có nguồn mới sau dispose.
- Timer của lượt được xóa khi thu hồi, không phụ thuộc vào giải mã có hoàn tất hay chưa.

Hàm `runChecks` chứa ví dụ các điều kiện này. Có thể trích toàn bộ nhóm hàm trước phần nối DOM vào một harness JavaScript riêng để kiểm logic. Nếu harness dùng `EventTarget` của Node và một DOM giả, báo đúng như vậy, không gọi đó là kiểm thử native browser.

### 9.2. Cầu nối lifecycle

Có thể tiêm `EventTarget` cho `win`/`doc` và một thuộc tính `visibilityState` do test điều khiển để kiểm việc callback gọi đúng cổng. Test này chỉ kiểm mã nối của ta. Nó không tái tạo trình duyệt đóng ứng dụng, đóng băng tài liệu hoặc quyết định giữ một trang trong bfcache.

Sau khi `bridge.dispose()`, phát sự kiện trên target test không được tạo nguồn nữa. Test thêm trường hợp `pageshow` đến khi visibility còn hidden: cổng tài liệu có thể mở nhưng nguồn vẫn phải chờ visible.

### 9.3. Kiểm thử trình duyệt riêng

Khi thật sự cần nghiệm thu tích hợp, tạo một bản test có phạm vi và môi trường rõ ràng. Ghi từng lớp là PASS, FAIL hoặc NOT_TESTED:

| Lớp bằng chứng | Phải quan sát gì? |
| --- | --- |
| Model | Các bất biến trong hàm kiểm tra logic |
| EventTarget/AbortController | Listener không còn chạy sau abort ở runtime đang thử |
| DOM | Bảng hiển thị/ẩn đúng và không còn kết quả cũ công bố |
| Bàn phím | Thứ tự Tab, tên nút, focus sau tháo/đặt lại |
| Công nghệ hỗ trợ | Thông báo trạng thái có đủ, không đọc lặp báo cáo dài |
| Lifecycle trình duyệt | visibility/pagehide/pageshow thực, thứ tự trên engine mục tiêu |
| Back/forward cache | Điều hướng thật và bằng chứng tài liệu được phục hồi, không chỉ `dispatchEvent` |
| Vận chuyển thật | Yêu cầu đóng nguồn và trạng thái thực của kết nối thử riêng |
| Bộ nhớ | Quy trình đo sau nhiều chu kỳ và sau khi công việc hữu hạn đã kết thúc |

Việc có `role="status"`, nút HTML và focus style không tự chứng minh trải nghiệm bàn phím hoặc trình đọc màn hình. Bản HTML ở bài ưu tiên thông báo ngắn tách khỏi JSON dài, nhưng vẫn cần phép thử thực tương ứng nếu nhận là đã đạt khả năng tiếp cận.

## Lỗi thường gặp và cách sửa

### Chỉ đóng khi rời toàn bộ trang

**Biểu hiện:** Đổi panel trong một trang đơn vẫn giữ nguồn cũ. **Nguyên nhân:** Tài nguyên thuộc component nhưng cleanup chỉ nằm ở tầng tài liệu. **Cách sửa:** Nối việc tháo component với unsubscribe hoặc thu hồi nguồn mà nó thật sự sở hữu.

### Abort listener rồi cho rằng nguồn đã đóng

**Biểu hiện:** Giao diện im lặng nhưng lớp vận chuyển vẫn hoạt động. **Nguyên nhân:** Signal chỉ được truyền vào đăng ký listener trong thiết kế này, không mang hợp đồng đóng nguồn. **Cách sửa:** Ghi rõ disposer của nguồn và gọi nó độc lập; không suy hợp đồng của một API từ việc API khác hiểu signal.

### Chỉ close nguồn rồi quên timer

**Biểu hiện:** Bộ đếm nhịp hoặc công việc định kỳ còn tăng sau tháo. **Nguyên nhân:** Timer là tài nguyên riêng nhưng handle không được dọn cùng record. **Cách sửa:** Lưu handle vào record của lượt, xóa trước khi đóng và kiểm ownership ở callback.

### Ghi `active = null` sau `close()`

**Biểu hiện:** Callback close gọi ngược vào logic khi record cũ vẫn bị coi là hiện tại. **Nguyên nhân:** Mã yêu cầu đóng trước khi thu hồi active. **Cách sửa:** Thu hồi tham chiếu trước. Fixture close đồng bộ là ca nhỏ để làm lỗi thứ tự này dễ quan sát.

### Chỉ kiểm `mounted` sau `await`

**Biểu hiện:** A tháo, B gắn, rồi A hoàn tất và thấy mounted true. **Nguyên nhân:** Cờ này chỉ nói có bảng đang gắn, không nói bảng đó thuộc lượt nào. **Cách sửa:** So sánh record cụ thể hoặc một identity không tái sử dụng.

### Xóa cầu nối tài liệu trong lần `pagehide`

**Biểu hiện:** Tài liệu được giữ lại nhưng không mở lại khi nhận pageshow. **Nguyên nhân:** Listener để biết lúc quay lại thuộc tầng tài liệu bị dọn nhầm cùng listener nhận dữ liệu của lượt đã đóng. **Cách sửa:** Bỏ cầu nối khi toàn bộ ứng dụng dispose, không khi chỉ thu hồi một lượt.

### Hiện tab đồng nghĩa với reconnect bất chấp các cổng khác

**Biểu hiện:** Bảng đã tháo hoặc cổng trang còn đóng vẫn tạo nguồn. **Nguyên nhân:** Handler visible tự mở nguồn, bỏ qua điều kiện của các cổng khác. **Cách sửa:** Dùng một hàm reconcile kiểm toàn bộ điều kiện thay vì mỗi event handler tự mở nguồn theo cách riêng.

### Giữ ảnh cũ nhưng bỏ nhãn stale

**Biểu hiện:** Sau khi đóng nguồn, con số cũ trông như vừa được xác nhận. **Nguyên nhân:** Dữ liệu được giữ lại nhưng trạng thái mất xác nhận không được trình bày. **Cách sửa:** Quyết định rõ giữ/xóa; nếu giữ, nhãn tuổi hoặc mức tin cậy phải đi cùng dữ liệu.

### Tự reconnect từ mọi close, kể cả cleanup chủ động

**Biểu hiện:** Bấm Tháo bảng làm created tăng liên tục. **Nguyên nhân:** Cleanup và reconnect bị trộn cùng đường. **Cách sửa:** Đóng phải có lý do và quyền sở hữu; không tự khởi động lại từ close trong bài này.

### Đánh dấu bfcache PASS chỉ vì nút mô phỏng chạy

**Biểu hiện:** Báo cáo không có engine, điều hướng hoặc `pageshow` thực nhưng vẫn nhận “khôi phục bfcache”. **Nguyên nhân:** Kết quả của mô hình cờ bị diễn giải thành bằng chứng engine. **Cách sửa:** Ghi NOT_TESTED cho lớp trình duyệt chưa quan sát.

## Bài thực hành

Năm bài độc lập đi từ dự đoán quyền, kiểm tài nguyên và wrapper đến cầu nối rồi thay chính sách. Mỗi bài bắt đầu từ một bản HTML gốc mới hoặc một thế giới test mới, không cộng dồn thay đổi và không thay fixture bằng nguồn mạng.

### Bài 1. Viết bảng quyền của hai lượt

Thao tác: gắn A, mở A, nhận một snapshot nhưng chưa giải mã; tháo A; gắn B, mở B; hoàn tất giải mã của A; nhận và hoàn tất snapshot đầu của B.

Viết trước giá trị cuối của `created`, `live`, `accepted`, `ignored`, `sessionId`, `data.seats`, `stale`. Giải thích vì sao kiểm riêng mounted không đủ.

### Bài 2. Chứng minh cleanup không phụ thuộc timer chạy

Tạo world, mount, open, advance 1.000 ms, unmount, ghi số ticks rồi advance thêm 4.000 ms. Thêm kiểm tra ticks không tăng, pending bằng 0 và closeCalls của nguồn chỉ bằng 1 sau một lần unmount lặp.

Không bỏ kiểm timer chỉ vì nguồn fake đã ở CLOSED.

### Bài 3. Thêm wrapper component

Cài `createPanelLifecycle` ở mục 8 vào cùng scope với core. Dùng world riêng để kiểm chuỗi attached, detached, attached, destroy, attached. Lần gọi cuối phải ném `PANEL_DESTROYED` mà không tạo nguồn mới. Gọi destroy lặp không làm requestedClose tăng thêm.

Wrapper không được tự bỏ listener cấp tài liệu của một chủ sở hữu khác.

### Bài 4. Kiểm cầu nối với target giả

Tạo hai EventTarget cho win/doc; doc có visibilityState điều khiển được. Gắn bridge, mount app rồi lần lượt:

1. pagehide → live 0.
2. Đặt visibilityState thành hidden rồi pageshow → vẫn live 0.
3. Đặt visible rồi visibilitychange → live 1.
4. Dispose bridge; phát lại cả hai loại event → created không tăng.

Test trên đây có đủ để kết luận bfcache hoặc WebSocket thực đã đóng không? Viết câu trả lời cùng tên lớp bằng chứng.

### Bài 5. Đổi chính sách ẩn tab, không đổi chính sách rời trang

Trong một bản sao core, đổi `eligible` để cổng `visible` và `realVisible` không quyết định nguồn được giữ. Vẫn giữ mounted, page, realPage và disposed. Không sửa bridge thành việc phát sự kiện giả.

Viết test cho ba trường hợp: ẩn mô phỏng giữ nguồn; đóng cổng trang đóng nguồn; sau dispose vẫn không mount lại. Nêu một điều bản test không chứng minh về ứng dụng khi chạy nền.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho năm bài thực hành</summary>

Các hàm đáp án dùng cùng scope với core đã trích ở mục 9. Sau khi khai báo, gọi `checkTimerCleanup()`, `checkPanelLifecycle()` và `checkBridgeCleanup()` trên bản gốc để nhận lần lượt 5, 7 và 7 điều kiện đạt. Bài 5 dùng một bản core riêng đã đổi eligible; gọi `checkHiddenPolicy()` trên bản đó để nhận 7. Không gọi hàm bài 5 như một kiểm tra thành công của chính sách gốc.

### Bài 1

Cuối hành trình có created 2, live 1, accepted 1, ignored 1, sessionId 2, seats 3 và stale false. Lượt A chờ giải mã không còn quyền dù B đã mounted. Tham chiếu record ở continuation của A khác record active của B.

### Bài 2

Đặt đoạn sau vào cùng script/scope có các hàm core; không gọi vào world UI đang thao tác:

```js
function checkTimerCleanup() {
  const w = createWorld();
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  w.app.mount();
  const source = w.factory.latest();
  source.open();
  w.clock.advance(1000);
  const ticks = w.app.snapshot().ticks;
  w.app.unmount();
  w.app.unmount();
  w.clock.advance(4000);
  check(ticks === 1, "cần một nhịp trước tháo");
  check(w.app.snapshot().ticks === ticks, "timer cũ không chạy tiếp");
  check(w.clock.pending() === 0, "không còn timer");
  check(source.closeCalls === 1, "chỉ một lần yêu cầu đóng");
  check(w.factory.stats().live === 0, "không còn nguồn sống");
  return 5;
}
```

### Bài 3

Wrapper có ở mục 8. Gắn lần một tạo nguồn 1; tháo đóng nguồn 1; gắn lần hai tạo nguồn 2; destroy đóng nguồn 2. Sau đó attached ném lỗi trước khi gọi app.mount. created dừng ở 2, live 0, requestedClose 2. Destroy lần hai không đổi các số đó.

Đây là một kiểm tra wrapper của ta, không kiểm tra native custom-element reaction queue hoặc vòng đời framework.

Đoạn kiểm tra sau dùng lại chính wrapper ở mục 8, không cài lại bản tương tự trong test:

```js
function checkPanelLifecycle() {
  const w = createWorld();
  const panel = createPanelLifecycle(w.app);
  const check = (ok, label) => { if (!ok) throw new Error(label); };
  panel.attached();
  check(w.factory.stats().created === 1, "gắn lần đầu");
  panel.detached();
  check(w.factory.stats().live === 0, "tháo trả nguồn");
  panel.attached();
  check(w.factory.stats().created === 2, "gắn lại tạo lượt mới");
  panel.destroy();
  check(w.factory.stats().live === 0, "destroy đóng nguồn hiện tại");
  const closes = w.factory.stats().requestedClose;
  panel.destroy();
  check(closes === 2 && w.factory.stats().requestedClose === closes, "destroy lặp an toàn");
  let code = "";
  try { panel.attached(); } catch (error) { code = error.message; }
  check(code === "PANEL_DESTROYED", "wrapper từ chối hồi sinh");
  check(w.factory.stats().created === 2, "không tạo nguồn sau destroy");
  return 7;
}
```

### Bài 4

Một lời giải hoàn chỉnh dùng trong cùng scope core:

```js
function checkBridgeCleanup() {
  const w = createWorld();
  const win = new EventTarget();
  const doc = new EventTarget();
  doc.visibilityState = "visible";
  let notices = 0;
  const bridge = attachPageBridge({ win, doc, app: w.app, changed() { notices++; } });
  const check = (ok, label) => { if (!ok) throw new Error(label); };
  w.app.mount();
  check(w.factory.stats().created === 1, "nguồn đầu");
  win.dispatchEvent(new Event("pagehide"));
  check(w.factory.stats().live === 0, "pagehide đóng cổng");
  doc.visibilityState = "hidden";
  win.dispatchEvent(new Event("pageshow"));
  check(w.factory.stats().live === 0, "pageshow khi hidden chưa mở");
  doc.visibilityState = "visible";
  doc.dispatchEvent(new Event("visibilitychange"));
  check(w.factory.stats().created === 2 && w.factory.stats().live === 1, "visible mở lại");
  const beforeNotices = notices;
  bridge.dispose();
  bridge.dispose();
  win.dispatchEvent(new Event("pageshow"));
  doc.dispatchEvent(new Event("visibilitychange"));
  check(w.factory.stats().created === 2 && w.factory.stats().live === 0, "dispose chặn mở");
  check(notices === beforeNotices, "cầu nối đã bỏ listener");
  check(w.app.snapshot().disposed, "owner kết thúc");
  return 7;
}
```

Đây là kiểm tra callback cầu nối trên EventTarget và controller của bài. Nó không điều hướng, không dùng EventSource/WebSocket native và không đo tài nguyên hệ điều hành. Bfcache, handshake, kết nối thật, focus và công nghệ hỗ trợ vẫn là NOT_TESTED cho tới khi có phép thử riêng.

### Bài 5

Thay đúng biểu thức eligible thành:

```js
const eligible = () => !disposed && mounted && gates.page && gates.realPage;
```

Cả các điểm kiểm owns đều dùng lại eligible nên chính sách nhất quán. Với world riêng, mount → setGate visible false vẫn created 1/live 1; setGate page false làm live 0. Sau dispose, mount và restart trả false. Giữ nguồn khi hidden không chứng minh callback tiếp tục được lập lịch đều, không chứng minh quyền chạy nền và không là thiết kế phù hợp cho mọi sản phẩm.

Không xóa cổng khỏi snapshot: ta vẫn muốn quan sát nó, chỉ đổi vai trò của nó trong chính sách.

Đặt hàm sau trong cùng scope của **bản đã thay eligible**, chạy độc lập với các thế giới khác. Bản gốc phải không đạt điều kiện giữ nguồn khi ẩn, nhờ đó test phân biệt được chính sách thực sự đã đổi hay chưa.

```js
function checkHiddenPolicy() {
  const w = createWorld();
  const check = (ok, label) => { if (!ok) throw new Error(label); };
  w.app.mount();
  w.app.setGate("visible", false);
  check(w.factory.stats().created === 1 && w.factory.stats().live === 1,
    "ẩn mô phỏng vẫn giữ đúng một nguồn");
  w.app.setGate("realVisible", false);
  check(w.factory.stats().live === 1, "chính sách mới không dùng cổng hiển thị thực");
  w.app.setGate("page", false);
  check(w.factory.stats().live === 0, "rời trang vẫn thu hồi");
  w.app.setGate("realPage", false);
  w.app.setGate("page", true);
  check(w.factory.stats().created === 1, "realPage còn đóng thì không tạo lượt mới");
  w.app.setGate("realPage", true);
  check(w.factory.stats().created === 2 && w.factory.stats().live === 1,
    "chỉ mở khi cả hai cổng trang cho phép");
  w.app.dispose();
  check(!w.app.mount() && !w.app.restart() && w.factory.stats().live === 0,
    "dispose vẫn là trạng thái cuối");
  check(w.clock.pending() === 0, "không còn timer mô hình");
  return 7;
}
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao abort signal dùng khi đăng ký listener không đủ để kết luận nguồn đã đóng hoặc Promise giải mã đã bị hủy?
2. Một bảng đang mounted trở lại có cho phép continuation của lượt trước công bố không? Cần so sánh điều gì?
3. Vì sao cầu nối cấp tài liệu vẫn cần lắng nghe pageshow sau khi một lượt đã bị thu hồi ở pagehide?
4. Khi nào nên dùng unmount và khi nào nên dùng dispose? Gọi mount sau dispose có đặt lại controller không?
5. Sau khi mất nguồn, ảnh chụp còn trong data với stale true cho phép khẳng định điều gì và không cho phép khẳng định điều gì?
6. Vì sao bộ đếm live bằng 0 và test EventTarget PASS chưa đủ để xác nhận bfcache, kết nối hệ điều hành hoặc không rò rỉ bộ nhớ?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Signal trong đăng ký listener chỉ gắn cơ chế bỏ listener với lần abort. Đóng nguồn và thu hồi quyền của công việc đã bắt đầu là trách nhiệm khác; core gọi close riêng và kiểm owns sau await.
2. Không. Mounted chỉ phản ánh có chủ hiển thị ở hiện tại; continuation giữ record A phải so với active cụ thể của lượt B. Trùng trạng thái gắn không tạo lại cùng quyền sở hữu.
3. pagehide đóng cổng của lượt nhận dữ liệu, không kết thúc mặc định mọi khả năng quay lại của tài liệu. Nếu bỏ chính cầu nối ở đó thì mã không còn nhận pageshow để mở lại đúng điều kiện. Dispose cuối mới bỏ cầu nối.
4. Unmount dành cho việc chủ sở hữu tạm không gắn nhưng controller có thể được dùng lại; dispose kết thúc hẳn controller. Mount sau dispose trả false, còn Đặt lại trong demo tạo một thế giới và controller khác.
5. Chỉ cho biết ảnh từng được chấp nhận trước lúc thu hồi. Stale true báo ảnh chưa được xác nhận lại; không đủ để nói chỗ ngồi hiện tại, nguồn còn sống hay phiên mới đã nhận dữ liệu.
6. Các con số ấy thuộc hợp đồng fixture và runtime đang thử. Quyết định giữ tài liệu, trạng thái vận chuyển vật lý và tuổi thọ đối tượng cần quan sát riêng; dispatchEvent và một ảnh trạng thái không tái tạo các lớp đó.

</details>

## Checklist trước khi xuất bản

- [ ] Lập bảng riêng cho nguồn, listener lượt, timer, decoder và cầu nối tài liệu; không giao cleanup ngầm cho garbage collection.
- [ ] Mount lặp chỉ tạo một nguồn; unmount lặp không tăng requestedClose.
- [ ] Thu hồi active trước abort/clear/close; close đồng bộ của nguồn cũ không nhận quyền của lượt mới.
- [ ] Kiểm record cả trước và sau await; lỗi giải mã cũ không thay reason của lượt hiện tại.
- [ ] Timer của lượt được xóa khi tháo hoặc dispose, không chờ Promise giải mã kết thúc.
- [ ] Định nghĩa các cổng page/visibility và tôn trọng cổng thực; nút mô phỏng không ghi đè điều kiện tài liệu.
- [ ] Phân biệt unmount có thể gắn lại với dispose cuối; không reset controller bằng cách xóa một cờ.
- [ ] Nguồn tự close không reconnect ngầm; tín hiệu cổng cùng giá trị là no-op.
- [ ] Giữ ảnh cũ thì đi kèm stale; lượt mới xóa data cho tới khi snapshot mới được kiểm tra.
- [ ] Dispose cầu nối bỏ listener của nó; không đóng nguồn dùng chung từ một subscriber không sở hữu nguồn.
- [ ] Duy trì giới hạn 12 nguồn, tám giải mã, bốn nhịp và đồng hồ tay 20.000 ms; không thêm nguồn mạng.
- [ ] Ghi đúng lớp bằng chứng; bfcache, native transport, bàn phím, AT và bộ nhớ để NOT_TESTED nếu chưa có phép thử thực.

## Kết luận và giới hạn áp dụng

Một cleanup đúng không chỉ làm giao diện im lặng. Nó phải trả lời được nguồn nào đã nhận yêu cầu đóng, listener nào đã bỏ, timer nào đã hủy, công việc nào vẫn có thể hoàn tất và vì sao công việc đó không còn quyền công bố.

Điểm neo của ví dụ là một record cho một lượt sở hữu. Thu hồi record trước, kết thúc tài nguyên sau, rồi chỉ tạo record mới khi chính sách đầy đủ cho phép. Từ đó `mount`/`unmount`, page transition, visibility và dispose có thể cùng dùng một hợp đồng mà không giả vờ chúng là một loại sự kiện.

Mô hình cố ý nhỏ: một component độc quyền, snapshot đầy đủ, không nguồn dùng chung, không reconnect tự động, không giao thức resume, không ghi dữ liệu và không xác thực. Khi mở rộng, hãy bổ sung hợp đồng còn thiếu cùng kiểm thử mới; đừng diễn giải bộ đếm của phòng thử thành cam kết của trình duyệt hoặc mạng.

## Tài liệu tham khảo

Các nguồn mô tả cơ chế nền. Chính sách bốn cổng, snapshot lớp A và giới hạn fixture là thiết kế của bài, không phải yêu cầu của trình duyệt.

- [WHATWG DOM — EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): tra listener, tùy chọn signal và việc gỡ đăng ký khi abort; không suy ra việc đóng nguồn từ thao tác này.
- [WHATWG HTML — PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface): tra pageshow/pagehide và ý nghĩa persisted ở hai thời điểm, không dùng nó làm lời hứa trang luôn được giữ.
- [WHATWG HTML — Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility): tra visibilityState và visibilitychange, tách khả năng hiển thị khỏi trạng thái gắn component.
- [WHATWG HTML — Custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions): tra các callback gắn/tháo và cách nối vòng đời phần tử; wrapper của bài không phải cài đặt custom element.
- [WHATWG WebSockets](https://websockets.spec.whatwg.org/): tra close và vòng đời đối tượng; phân biệt yêu cầu đóng với hoàn tất đóng và bằng chứng giao nhận nghiệp vụ.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html#the-eventsource-interface): tra EventSource.close, trạng thái CLOSED và trách nhiệm của đối tượng nhận sự kiện.
