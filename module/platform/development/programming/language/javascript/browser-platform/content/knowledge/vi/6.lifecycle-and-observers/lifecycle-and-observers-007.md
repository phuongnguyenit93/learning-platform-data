# Xử lý pagehide, pageshow và khôi phục từ back-forward cache

> **Trọng tâm bài học:** Phân biệt tài liệu mới với tài liệu được khôi phục, rồi xử lý đúng hai chiều `pagehide` và `pageshow`. **Nguyên tắc cốt lõi:** Khởi tạo bộ nghe một lần trong đời tài liệu; việc tạm dừng và tiếp tục phải gọi lặp an toàn, giữ bản nháp và không để tài nguyên hay kết quả cũ nhân đôi công việc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bfcache với bộ đệm HTTP và bản nháp trong `sessionStorage`.
- Giải thích `persisted` theo đúng chiều `pagehide` hoặc `pageshow`, không suy ra một lần khôi phục từ ý định giữ trang.
- Thiết kế hàm start/stop có quyền sở hữu tài nguyên rõ ràng, không tạo timer hay bộ nghe trùng.
- Kết hợp trạng thái vòng đời tài liệu với `visibilityState` để quyết định công việc giao diện được phép chạy.
- Xử lý lỗi lưu trữ và phản hồi bất đồng bộ đến muộn mà không làm mất phần người dùng đang sửa.
- Kiểm chứng cả đường Back có khôi phục và đường tạo tài liệu mới bằng các dấu hiệu quan sát độc lập.

Người dùng đang viết một ghi chú, mở một trang tham khảo rồi bấm **Back**. Trang ghi chú có thể xuất hiện gần như ngay lập tức, với nội dung ô nhập và các biến JavaScript vẫn còn. Nhưng đồng hồ đã dừng, một kết nối đã đóng hoặc dữ liệu hiển thị đã cũ. Đó không nhất thiết là lỗi tải trang: tài liệu có thể vừa được khôi phục từ **back-forward cache**, thường viết là **bfcache**.

Bài này xây dựng cách xử lý vòng đời của một tài liệu JavaScript trong trình duyệt: chuẩn bị khi tài liệu rời khỏi trang đang hoạt động, tiếp tục công việc khi nó quay lại và phân biệt khôi phục với tải mới. Ví dụ dùng DOM và sự kiện thuần, không cần framework, không gọi dịch vụ bên ngoài.

## 1. Hai kiểu quay lại trông giống nhau nhưng chạy khác nhau

### 1.1. Tạo tài liệu mới

Trình duyệt tải hoặc lấy tài nguyên từ bộ đệm HTTP, tạo tài liệu và chạy mã khởi tạo cho tài liệu mới. Mã thường gắn bộ nghe sự kiện, đọc bản nháp đã lưu và tạo trạng thái ban đầu.

### 1.2. Giữ lại tài liệu cũ

Với bfcache, trình duyệt có thể giữ một trang cùng trạng thái trong bộ nhớ, tạm dừng thực thi và cho trang hoạt động trở lại khi người dùng điều hướng về nó. Không nên thiết kế theo giả định mọi lần Back đều chạy lại toàn bộ script. Cũng không nên coi bfcache là nơi lưu dữ liệu lâu dài: trình duyệt có thể không giữ trang hoặc loại bỏ nó. Đây là tối ưu hóa do trình duyệt quyết định, không phải một giao dịch lưu bản nháp do ứng dụng xác nhận. [Giải thích bfcache của web.dev](https://web.dev/articles/bfcache).

Trong bài này, ta tách ba loại trạng thái của ứng dụng:

| Loại trạng thái | Ví dụ trong ứng dụng ghi chú | Chính sách do ứng dụng chọn |
| --- | --- | --- |
| Nội dung người dùng đang tạo | Văn bản chưa gửi | Lưu sớm trong quá trình nhập, không chỉ lúc rời trang |
| Tài nguyên phục vụ lúc đang xem | Timer cập nhật đồng hồ | Dừng được và khởi động lại được, không nhân bản |
| Kết quả có thể đã lỗi thời | Giá, tình trạng đơn hàng, quyền truy cập | Đối chiếu lại khi cần, không coi ảnh giao diện cũ là sự thật mới |

Sự phân loại này là một quyết định thiết kế cho ứng dụng, không phải danh sách dữ liệu mà trình duyệt hứa sẽ khôi phục cho mọi trang.

## 2. Đọc đúng pagehide, pageshow và persisted

Hai sự kiện được xử lý trên `window`; đối tượng sự kiện là `PageTransitionEvent`.

```js
window.addEventListener("pagehide", (event) => {
  console.log("Rời tài liệu; persisted =", event.persisted);
});

window.addEventListener("pageshow", (event) => {
  console.log("Tài liệu được kích hoạt; persisted =", event.persisted);
});
```

Theo HTML Standard, ý nghĩa của `persisted` phụ thuộc vào **sự kiện đang xét**, không thể đọc một lần rồi áp dụng cho cả hai chiều:

| Sự kiện | `persisted === false` | `persisted === true` |
| --- | --- | --- |
| `pagehide` | Tài liệu không được giữ lại để tái sử dụng theo ngữ cảnh sự kiện này | Tài liệu **có thể** được tái sử dụng nếu vẫn đủ điều kiện |
| `pageshow` | Tài liệu vừa được tải mới | Tài liệu được cho hoạt động trở lại, thay vì tạo mới theo đường tải thông thường |

`pagehide` với `true` không phải biên nhận bảo đảm lần Back kế tiếp sẽ lấy được trang từ bfcache. Ứng dụng chỉ biết kết quả khôi phục khi quan sát chiều quay về. [HTML Standard: `PageTransitionEvent`](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface).

`pageshow` còn xảy ra ở lần tải đầu, sau `load`. Tên của nó không đồng nghĩa người dùng đang nhìn thấy trang: trang có thể được mở trong tab nền. Vì vậy, điều kiện “được phép chạy công việc chỉ phục vụ giao diện đang nhìn thấy” vẫn phải xét `document.visibilityState`. [MDN: sự kiện `pageshow`](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event).

Đừng thử “bật bfcache” bằng cách tự tạo và phát `PageTransitionEvent`. Sự kiện nhân tạo có thể gọi mã của bạn, nhưng không khiến trình duyệt cất hoặc phục hồi tài liệu. Nó chỉ hữu ích cho kiểm thử logic handler, không chứng minh đường điều hướng thật đã dùng bfcache.

## 3. Khởi tạo một lần, tiếp tục nhiều lần

Với một trang nhỏ, chia công việc thành ba nhóm rõ ràng:

1. **Khởi tạo tài liệu:** lấy tham chiếu DOM, đọc bản nháp dự phòng, gắn bộ nghe sự kiện. Thực hiện một lần trong đời tài liệu.
2. **Tạm dừng:** lưu phần trạng thái nhỏ còn cần lưu, dừng timer hoặc tác vụ của lần đang hoạt động. Gọi lặp không gây lỗi.
3. **Tiếp tục:** kiểm tra điều kiện chạy, tạo lại đúng tài nguyên đã dừng và đối chiếu dữ liệu có thể cũ. Gọi lặp không tạo thêm bản sao.

Một lỗi dễ gặp là gọi lại toàn bộ `initApp()` trong mỗi `pageshow`. Nếu mỗi lần `initApp()` tạo một hàm xử lý mới rồi đăng ký nó cho nút bằng `addEventListener`, một tài liệu được khôi phục nhiều lần có thể tích lũy nhiều handler cho cùng một nút. Đăng ký lặp đúng cùng một hàm, cùng loại sự kiện và cùng capture không tự tạo bản sao; vấn đề ở đây là các hàm mới có danh tính khác nhau. [MDN: danh tính listener trong addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener). Ngược lại, chỉ khởi động timer trong mã tải đầu rồi dừng nó ở `pagehide` sẽ làm timer không chạy khi tài liệu cũ quay lại.

Nguyên tắc cho ví dụ sắp làm là:

```mermaid
flowchart TD
    A["Khởi tạo DOM và bộ nghe đúng một lần"] --> B["Chờ tín hiệu vòng đời"]
    B --> C["pageshow: đặt pageActive thành true"]
    C --> D{"Trang visible và chưa giữ timer?"}
    D -->|Có| E["Render từ deadline rồi tạo một timer"]
    D -->|Không| F["Không tạo timer mới"]
    B --> G["pagehide: đặt pageActive thành false"]
    G --> H["Dừng timer và thử lưu bản nháp"]
    B --> I["visibilitychange: đọc trạng thái tài liệu"]
    I --> J{"Đang hidden?"}
    J -->|Có| H
    J -->|Không| K{"pageActive là true?"}
    K -->|Có| D
    K -->|Không| F
```

Nhánh `visible` không tự đổi `pageActive`: nó chỉ yêu cầu xét lại điều kiện chạy. Sơ đồ mô tả bộ điều phối của ứng dụng, không cam kết thứ tự phát sự kiện của trình duyệt và không mô phỏng cơ chế cất trang.

Không cần phụ thuộc vào một thứ tự tuyệt đối giữa mọi sự kiện trên mọi thiết bị. Các hàm start/stop nên tự bảo vệ điều kiện và gọi lặp an toàn.

## 4. Không dùng sự kiện rời trang làm lần lưu duy nhất

`pagehide` không chắc chắn xuất hiện trong mọi tình huống, đặc biệt khi người dùng chuyển sang ứng dụng khác trên điện thoại rồi hệ điều hành hoặc trình quản lý ứng dụng đóng trình duyệt. Thêm listener `pagehide` không tự làm trang mất khả năng dùng bfcache, nhưng đó không phải lời hứa mọi đường kết thúc đều sẽ chạy handler. [MDN: lưu ý sử dụng `pagehide`](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event).

`visibilitychange` với trạng thái `hidden` là một tín hiệu hữu ích để lưu trạng thái và ngừng cập nhật giao diện nền. Nó cũng xảy ra khi chỉ chuyển tab, nên không được tự động hiểu là “người dùng đã thoát vĩnh viễn”. Đọc trạng thái từ `document.visibilityState`; đối tượng sự kiện không mang một bản sao trạng thái hiển thị riêng cho bạn. [MDN: `visibilitychange`](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event).

Cho bản nháp nhỏ của bài này, chính sách là:

- Lưu ngay khi có `input`.
- Thử lưu thêm khi chuyển sang `hidden` và ở `pagehide`.
- Không xóa bản nháp khi `pagehide.persisted` là `false`.
- Thông báo rõ nếu lưu cục bộ không thành công; văn bản hiện tại vẫn nằm trong ô nhập.

Trong ứng dụng có dữ liệu lớn, không nên đồng bộ ghi toàn bộ tài liệu sau mỗi ký tự. Có thể gom lần lưu trong lúc trang đang hoạt động và đặt giới hạn dữ liệu rõ ràng. Việc dùng timer để gom không được thay bằng lời hứa “timer chắc chắn sẽ chạy xong sau khi đóng trang”.

## 5. Ví dụ hoàn chỉnh: trang ghi chú có đồng hồ đếm ngược

### 5.1. Mục đích và điều kiện chạy

Tạo hai trang tĩnh cùng thư mục trên máy chủ phát triển bạn đang dùng:

- `index.html`: trang ghi chú bên dưới.
- `next.html`: trang tham khảo ngắn ở phần sau.

Mở `index.html` bằng URL HTTP của máy chủ, chẳng hạn URL localhost phù hợp cấu hình hiện có. Không dựa vào hành vi lưu trữ của `file:` để đánh giá ví dụ. Nhấn liên kết theo **cùng tab**, sau đó dùng nút Back của trình duyệt; không dùng Reload để thay cho Back.

Ví dụ có ba dấu hiệu quan sát độc lập:

- **Mã đời tài liệu** chỉ được tạo khi script khởi tạo. Nếu bfcache phục hồi tài liệu này, mã vẫn giữ nguyên.
- **Nhãn `pageshow.persisted`** ghi nhận đường quay lại thật mà trình duyệt báo.
- **Số lần cập nhật** giúp kiểm tra timer không bị tạo chồng; đây không phải bộ đếm thời gian chính xác.

Đồng hồ tính thời gian còn lại bằng một mốc `deadline`, không trừ một đơn vị theo số lần timer đã chạy. Bản nháp chỉ là văn bản học tập, không chứa thông tin nhạy cảm; không có thao tác gửi dữ liệu lên máy chủ.

**Dữ kiện đầu vào của ca mẫu:** Hai file cùng origin, một ô nhập giới hạn 2000 đơn vị mã UTF-16 theo `maxlength`, thời hạn 120 giây kể từ khi tạo tài liệu và một người dùng điều hướng trong cùng tab. Mỗi lần mở tài liệu mới có mốc thời hạn mới; ví dụ không lưu hạn cuối qua các đời tài liệu.

**Đầu ra chấp nhận được:** Giao diện báo rõ đường `pageshow`, giữ hoặc khôi phục bản nháp theo chính sách, hiển thị thời gian không âm và chỉ giữ tối đa một timer của đồng hồ. Nếu không thể lưu, đầu ra là thông báo yêu cầu sao chép chứ không phải lời xác nhận lưu thành công.

### 5.2. Trang index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ghi chú và vòng đời trang</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 48rem;
           margin: 2rem auto; padding: 0 1rem; }
    textarea { display: block; width: 100%; box-sizing: border-box;
               min-height: 9rem; font: inherit; }
    pre { white-space: pre-wrap; background: #f2f4f8; padding: 1rem; }
    dt { font-weight: 700; }
    dd { margin: 0 0 .6rem; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <h1>Ghi chú trước khi rời trang</h1>
  <label for="draft">Bản nháp, tối đa 2000 ký tự</label>
  <textarea id="draft" maxlength="2000"></textarea>
  <p id="save-state" role="status">Chưa có lần lưu mới.</p>
  <dl>
    <dt>Mã đời tài liệu</dt><dd id="boot-id"></dd>
    <dt>Lần pageshow gần nhất</dt><dd id="show-state">Đang chờ</dd>
    <dt>Thời gian còn lại</dt><dd><output id="remaining"></output> giây</dd>
    <dt>Số lần cập nhật đồng hồ</dt><dd id="ticks">0</dd>
  </dl>
  <p><a href="./next.html">Mở trang tham khảo trong cùng tab</a></p>
  <h2>Nhật ký gần nhất của tài liệu này</h2>
  <pre id="events"></pre>

  <script>
    "use strict";
    const draft = document.querySelector("#draft");
    const saveState = document.querySelector("#save-state");
    const showState = document.querySelector("#show-state");
    const remaining = document.querySelector("#remaining");
    const ticksOutput = document.querySelector("#ticks");
    const eventsOutput = document.querySelector("#events");
    const storageKey = "browser-platform:lifecycle-note:v1";

    const bootId = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    const deadline = Date.now() + 120_000;
    document.querySelector("#boot-id").textContent = bootId;

    let pageActive = false;
    let timerId = null;
    let ticks = 0;
    const rows = [];

    function log(message) {
      rows.push(`${new Date().toLocaleTimeString()} ${message}`);
      if (rows.length > 12) rows.shift();
      eventsOutput.textContent = rows.join("\n");
    }

    function saveDraft() {
      try {
        sessionStorage.setItem(storageKey, draft.value);
        saveState.textContent = "Đã lưu bản nháp trong phiên tab này.";
      } catch {
        saveState.textContent =
          "Không lưu được cục bộ. Hãy sao chép bản nháp trước khi rời trang.";
      }
    }

    function restoreDraftOnce() {
      try {
        const saved = sessionStorage.getItem(storageKey);
        if (saved !== null) {
          draft.value = saved.slice(0, 2000);
          saveState.textContent = "Đã đọc bản nháp dự phòng của phiên tab.";
        }
      } catch {
        saveState.textContent =
          "Không đọc được lưu trữ cục bộ. Bạn vẫn có thể nhập tại đây.";
      }
    }

    function renderClock() {
      ticks += 1;
      const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      remaining.textContent = String(seconds);
      ticksOutput.textContent = String(ticks);
    }

    function stopRuntime() {
      if (timerId === null) return;
      clearInterval(timerId);
      timerId = null;
      log("Dừng timer");
    }

    function startRuntime() {
      if (!pageActive || document.visibilityState !== "visible") return;
      if (timerId !== null) return;
      renderClock();
      timerId = setInterval(renderClock, 1000);
      log("Khởi động một timer");
    }

    // Chỉ chạy khi tạo tài liệu, không chạy lại trong pageshow.
    restoreDraftOnce();
    draft.addEventListener("input", saveDraft);

    window.addEventListener("pagehide", (event) => {
      pageActive = false;
      stopRuntime();
      saveDraft();
      log(`pagehide: persisted=${event.persisted}`);
    });

    window.addEventListener("pageshow", (event) => {
      pageActive = true;
      showState.textContent = event.persisted
        ? "persisted=true: khôi phục tài liệu cũ"
        : "persisted=false: tài liệu mới tải";
      log(`pageshow: persisted=${event.persisted}`);
      startRuntime();
    });

    document.addEventListener("visibilitychange", () => {
      log(`visibilitychange: ${document.visibilityState}`);
      if (document.visibilityState === "hidden") {
        saveDraft();
        stopRuntime();
      } else {
        startRuntime();
      }
    });
  </script>
</body>
</html>
```

`sessionStorage` ở đây là **phương án lưu dự phòng của ứng dụng**, không phải bfcache. Nó được phân vùng theo origin và phiên tab; dữ liệu tồn tại qua tải lại trong phiên đó, nhưng không phải nơi lưu bản nháp lâu dài qua mọi phiên sử dụng. Quyền truy cập lưu trữ cũng có thể bị hạn chế, nên cả đọc và ghi đều có nhánh lỗi. [MDN: `sessionStorage`](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage).

### 5.3. Trang next.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trang tham khảo</title>
</head>
<body>
  <h1>Trang tham khảo</h1>
  <p>Đợi khoảng 5 giây, rồi dùng nút Back của trình duyệt.</p>
  <p>Không bấm Reload nếu bạn muốn quan sát đường khôi phục.</p>
</body>
</html>
```

### 5.4. Kịch bản quan sát

1. Mở `index.html`, ghi lại mã đời tài liệu. Lần `pageshow` đầu phải có `persisted=false`.
2. Nhập “Đọc lại phần vòng đời”. Trạng thái lưu phải báo thành công nếu lưu trữ được cho phép.
3. Mở liên kết sang trang tham khảo, đợi vài giây rồi Back.
4. Nếu trình duyệt dùng bfcache, nhãn là `persisted=true`, mã đời tài liệu không đổi và nhật ký của tài liệu cũ còn. Timer được khởi động lại một lần.
5. Nếu nhãn là `persisted=false`, bạn đang quan sát tài liệu mới, không phải một lần bfcache thành công. Bản nháp vẫn có thể còn nhờ lưu dự phòng hoặc cơ chế khôi phục biểu mẫu của trình duyệt; chỉ nhìn ô nhập không đủ kết luận.
6. Sang tab khác rồi quay về. Đây là nhánh `visibilitychange`, không phải một bằng chứng bfcache. Timer dừng và tiếp tục theo điều kiện hiển thị.

Không đặt tiêu chí “phải có bfcache trong mọi lần Back”. Tiêu chí của mã ứng dụng là **cả khi khôi phục và khi tạo tài liệu mới đều có đường xử lý hợp lệ**.

## 6. Vì sao ví dụ không nhân đôi công việc?

Bốn quyết định thiết kế dưới đây gắn trực tiếp với sản phẩm: bộ nghe theo đời tài liệu, một chủ sở hữu timer, hai điều kiện cho phép chạy và thời hạn độc lập với số callback. Chúng giải quyết bốn vấn đề khác nhau, không phải bốn cách viết lại cùng một kiểm tra.

### Bộ nghe không được đăng ký trong hàm tiếp tục

`draft.addEventListener("input", saveDraft)` được gọi đúng một lần khi tài liệu khởi tạo. Handler của `pageshow` không gọi lại đoạn đăng ký này. Văn bản hiện hữu cũng không bị chép đè từ bản lưu cũ mỗi lần quay về.

### Một biến thể hiện quyền sở hữu timer

`timerId === null` nghĩa là ứng dụng hiện không giữ một interval đang chạy. `startRuntime()` kiểm tra điều kiện đó trước khi tạo; `stopRuntime()` hủy rồi đặt lại `null`. Vì vậy, hai lời gọi start liên tiếp không tạo hai interval, và hai lời gọi stop liên tiếp không phải lỗi.

### Hai điều kiện cho phép chạy

`pageActive` được handler `pageshow` bật và `pagehide` tắt. Điều kiện hiển thị được đọc độc lập từ tài liệu. Một thông báo visible đến trước `pageshow` không thể tự khởi động timer của trang chưa được cho hoạt động; một `pageshow` ở tab nền cũng không bắt đầu timer giao diện.

Đây là lựa chọn của ví dụ: timer chỉ phục vụ việc nhìn đồng hồ. Không áp dụng máy móc chính sách “hidden là dừng tất cả” cho mọi ứng dụng, chẳng hạn khi đang có một hoạt động nền được người dùng yêu cầu.

### Mốc thời gian, không phải số nhịp timer

Giả sử đồng hồ còn 90 giây lúc rời trang và quay về sau khoảng 8 giây. Lần render kế tiếp dùng `deadline - Date.now()`, nên kết quả gần 82 giây, không phải 89 chỉ vì callback mới chạy thêm một lần. Mô hình này minh họa hạn cuối theo đồng hồ hệ thống; nếu người dùng chỉnh giờ máy, giá trị có thể thay đổi. Hạn giao dịch quan trọng phải dựa vào dữ kiện và xác nhận của máy chủ, không tin hoàn toàn vào đồng hồ phía khách.

### Hai nhánh biên cần kiểm tra riêng

1. **Trang hiện lại nhưng không được phục hồi:** Nếu Back tạo tài liệu mới, `bootId` và `deadline` được tạo lại, `restoreDraftOnce()` đọc phương án dự phòng. Vì vậy, đồng hồ có thể trở lại gần 120 giây dù bản nháp còn nguyên; đây là chính sách công khai của ca mẫu, không phải lỗi đo thời gian bfcache.
2. **Không được phép ghi lưu trữ:** `saveDraft()` bắt lỗi, đổi trạng thái thông báo nhưng không gán lại `draft.value` và không xóa bản nháp đang nhập. Nếu người dùng vẫn rời trang mà không sao chép, ca mẫu không bảo đảm giữ được dữ liệu qua một tài liệu mới. Không dùng việc DOM còn nguyên trong một lần Back để phủ nhận rủi ro này.

## 7. Với dữ liệu lấy từ API: phục hồi giao diện chưa đồng nghĩa dữ liệu còn mới

Ví dụ phía trên không có máy chủ. Nếu ứng dụng hiển thị tồn kho hoặc trạng thái đơn hàng, nhóm phát triển cần tự xác định chính sách làm mới:

- Nội dung chỉ để tham khảo có thể giữ kết quả cũ, đánh dấu đang kiểm tra và cập nhật khi có kết quả mới.
- Tác vụ có hậu quả như thanh toán vẫn phải được máy chủ kiểm tra điều kiện tại lúc thực hiện.
- Kết quả mới từ máy chủ không được tự ghi đè phần người dùng đang sửa nếu chưa có quy tắc hòa giải.
- Yêu cầu lỗi hoặc bị hủy phải đưa giao diện về một trạng thái được giải thích, không giữ nhãn “đang kiểm tra” vĩnh viễn.

Một handler tiếp tục có thể bắt đầu nhánh đối chiếu khi `event.persisted` là `true`. Tuy nhiên, nó không được dùng việc làm mới như lý do gắn lại toàn bộ DOM và bộ nghe. Tách `refreshData()` khỏi `bindUIOnce()` ngay từ thiết kế sẽ dễ kiểm soát hơn.

### Kết quả bất đồng bộ cũ cũng có chủ sở hữu

Hãy xét hợp đồng giả định: ứng dụng có một hàm `readCurrentStatus(signal)` tự triển khai, chỉ đọc trạng thái và hỗ trợ hủy qua signal. Với mỗi lần cho phép đối chiếu, gắn một số thứ tự. Khi tạm dừng, tăng số thứ tự để mọi phản hồi của lượt cũ mất quyền cập nhật giao diện. Đây là **mã khung thiết kế**, không phải đoạn độc lập có thể chạy khi chưa cung cấp hàm đọc dữ liệu và hàm hiển thị.

```js
let revision = 0;
let pending = null;

function suspendRefresh() {
  revision += 1;
  if (pending !== null) pending.abort();
  pending = null;
}

async function refreshData() {
  // Điều kiện được kiểm tra bởi ứng dụng trước khi bắt đầu lượt này.
  suspendRefresh();
  const mine = revision;
  const controller = new AbortController();
  pending = controller;
  renderChecking();

  try {
    const data = await readCurrentStatus(controller.signal);
    if (mine !== revision || controller.signal.aborted) return;
    renderCurrentStatus(data);
  } catch (error) {
    if (mine !== revision || controller.signal.aborted) return;
    renderRefreshError(error);
  } finally {
    if (pending === controller) pending = null;
  }
}
```

Ở phần tích hợp, `pagehide` gọi `suspendRefresh()`; khi tiếp tục và đáp ứng điều kiện hiển thị, ứng dụng quyết định gọi `refreshData()`. Nếu cũng đối chiếu khi visible, dùng cùng một nơi điều phối để tránh hai handler độc lập cùng bắn yêu cầu. So sánh số thứ tự bảo vệ ngay cả khi thao tác nền không dừng tức thì hoặc đã hoàn tất trước khi gọi hủy. Nó không thay cho quy tắc xác thực hay kiểm tra tính hợp lệ của dữ liệu API.

## 8. Đóng tài nguyên nào thì phải có đường mở lại tài nguyên đó

Một dự án lớn có thể giữ kết nối IndexedDB, WebSocket hoặc tài nguyên dùng chung với trang khác. Khi thiết kế đường tạm dừng, lập danh mục các tài nguyên mà **thành phần này thực sự sở hữu**; cân nhắc đóng kết nối, ngừng polling và giải phóng tài nguyên phù hợp trước khi trang bị đóng băng. Khi tiếp tục, kết nối đã đóng không tự biến thành kết nối mới chỉ vì DOM vẫn còn. Hướng dẫn Page Lifecycle của Chrome trình bày việc giải phóng tài nguyên để không cản các trang khác. [Chrome: khuyến nghị theo trạng thái vòng đời](https://developer.chrome.com/docs/web-platform/page-lifecycle-api#developer-recommendations-for-each-state).

Đối với thiết kế ứng dụng, bảng kiểm kê có thể có dạng:

| Tài nguyên do thành phần giữ | Khi tạm dừng | Khi tiếp tục |
| --- | --- | --- |
| Timer chỉ để cập nhật UI | Hủy và bỏ tham chiếu | Tạo nếu chưa có và UI đang hiển thị |
| Lượt đọc dữ liệu đang chờ | Thu hồi quyền ghi, thử hủy | Bắt đầu lượt phù hợp mới |
| Kết nối dữ liệu của thành phần | Đóng theo chính sách đã chọn | Mở lại, xử lý lỗi mở lại và đối chiếu phiên bản |
| Bộ nghe DOM trong đời tài liệu | Giữ nếu chính DOM vẫn được dùng | Không gắn thêm bản sao |
| Bản nháp của người dùng | Lưu dần và giữ nguyên | Không tự reset chỉ vì dữ liệu khác được làm mới |

Bảng này không phải lệnh đóng mọi kết nối của toàn bộ website. Cần tôn trọng quyền sở hữu: một widget không nên đóng một kết nối chia sẻ mà thành phần khác vẫn cần. Các quy tắc đủ điều kiện bfcache còn phụ thuộc trình duyệt và thay đổi theo phiên bản; kiểm tra trên môi trường mục tiêu thay vì duy trì một danh sách tuyệt đối từ trí nhớ.

## 9. Đo đúng đường quay lại và chẩn đoán khi không được khôi phục

Trong Chrome DevTools, mở bảng **Application**, tìm công cụ **Back/forward cache** trong nhóm Background services và chạy phép thử của công cụ. Nó thực hiện lượt đi rồi quay lại và báo khả năng phục hồi cùng các lý do cản trở nếu có. Có lý do ứng dụng sửa được và có lý do ngoài quyền kiểm soát của trang. Luôn đọc nhãn và kết quả của phiên bản DevTools đang dùng. [Chrome DevTools: kiểm thử bfcache](https://developer.chrome.com/docs/devtools/application/back-forward-cache).

Với ví dụ này, quy trình chẩn đoán do ta đặt ra là:

1. Xác nhận liên kết thực sự chuyển sang **tài liệu khác trong cùng tab**. `pushState()` của một router không phải phép thử tương đương.
2. Ghi nhận `pageshow.persisted`, mã đời tài liệu và quan sát timer. Không lấy cảm giác “rất nhanh” làm dữ kiện duy nhất.
3. Nếu không phục hồi, đọc lý do từ công cụ, kiểm tra lại bằng một phiên trình duyệt phù hợp và lưu cả kết quả không thành công.
4. Thử thêm đường tải mới để bảo đảm bản nháp dự phòng vẫn hoạt động.
5. Thử nhiều chu kỳ đi-về; nhịp timer hoặc số lần phản ứng của một lần nhập không được tăng theo số chu kỳ.

Không thêm `unload` chỉ để ghi nhật ký. Ứng dụng cũng không nên buộc Reload ở mọi `pageshow.persisted=true` chỉ để tránh nghĩ về vòng đời: cách đó bỏ lợi ích khôi phục và có thể làm trải nghiệm bản nháp tệ hơn. Nếu có yêu cầu nghiệp vụ thực sự cần tải mới, hãy giải thích và thiết kế riêng yêu cầu đó, thay vì coi Reload là cơ chế mặc định của bfcache.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tạo interval trong mỗi `pageshow` mà không kiểm tra tham chiếu | Cùng một tài liệu có nhiều interval; số callback tăng theo chu kỳ quay lại | Chỉ tạo trong `startRuntime()`, trả về nếu `timerId !== null`; stop phải đặt null sau khi hủy |
| Chỉ khởi động lúc tải đầu nhưng luôn dừng ở `pagehide` | Script khởi tạo không chạy lại khi phục hồi, nên đồng hồ không có đường tiếp tục | Cho `pageshow` bật `pageActive` rồi gọi start; giữ việc gắn listener ở đường khởi tạo |
| Đọc lại bản lưu rồi reset ô nhập ở mỗi lần quay về | Bản dự phòng có thể cũ hơn trạng thái đang giữ, làm mất phần sửa | Chỉ gọi `restoreDraftOnce()` khi tạo tài liệu; muốn hòa giải mới phải có quy tắc riêng |
| Chỉ lưu trong handler rời trang | Có đường kết thúc không phát handler, nên chưa từng ghi bản dự phòng | Lưu bản nháp nhỏ ở input, thử bổ sung khi hidden/pagehide; catch lỗi và báo yêu cầu sao chép |
| Đếm callback để tính hạn cuối | Timer dừng hoặc trì hoãn làm thời gian hiển thị chậm hơn thời gian đã trôi | Tính `Math.max(0, Math.ceil((deadline - Date.now()) / 1000))` và nêu giả định đồng hồ |
| Coi hidden là Back hoặc coi pageshow luôn visible | Chuyển tab bị nhầm với điều hướng; công việc UI có thể chạy nền | Đọc `visibilityState` cho quyền chạy UI, đọc `persisted` từ sự kiện chuyển trang cho đường khôi phục |
| Coi bản nháp còn nguyên là bằng chứng bfcache | Lưu trữ hoặc khôi phục biểu mẫu cũng có thể giữ nội dung trong tài liệu mới | Ghi `pageshow.persisted` thật, đối chiếu mã đời tài liệu; lưu cả kết quả không phục hồi |
| Để lượt đọc trước khi dừng ghi đè dữ liệu mới | Thử hủy không đủ thu hồi mọi callback cũ; dữ liệu sai phiên xuất hiện | Tăng revision khi dừng/thay lượt, kiểm tra thế hệ và signal trước khi ghi; finally chỉ xóa controller nó còn sở hữu |

## Bài thực hành

Làm bốn bài độc lập bằng một bản sao trang mẫu hoặc một bộ dữ kiện mới. Không cộng dồn kết quả giữa các bài; dữ liệu chỉ là văn bản học tập, không có thông tin nhạy cảm hay thao tác gửi ra ngoài.

### Bài 1. So sánh tải mới và khôi phục

**Đầu vào:** Hai file mẫu cùng origin, lưu trữ hoạt động. Ở lượt A, nhập “Bản A” rồi Reload. Ở lượt B, bắt đầu lại từ một lần tải trang mới, nhập “Bản B”, mở trang tham khảo cùng tab rồi Back sau khoảng 5 giây. Ghi mã đời tài liệu trước và sau từng lượt.

**Yêu cầu đầu ra:** Một bảng hai hàng có thao tác, `pageshow.persisted`, mã đời tài liệu giữ hay đổi, nội dung ô nhập và kết luận “tài liệu mới” hoặc “khôi phục tài liệu cũ”. Lượt B phải ghi kết quả thật, kể cả khi không dùng bfcache; nêu vì sao chỉ bản nháp còn nguyên chưa đủ làm bằng chứng.

### Bài 2. Chứng minh start/stop gọi lặp an toàn

**Đầu vào:** Mô hình ban đầu `pageActive=false`, tài liệu visible, `timerId=null`. Xét lần lượt: gọi start hai lần; đặt `pageActive=true` rồi gọi start hai lần; chuyển hidden và gọi stop hai lần; chuyển visible khi `pageActive` vẫn true rồi gọi start hai lần; đặt `pageActive=false`, gọi stop rồi gọi start.

**Yêu cầu đầu ra:** Bảng số interval do thành phần giữ sau từng nhóm thao tác, và hai điều kiện làm start trở thành no-op. Trong bản sao chạy thử, có thể đặt hai lời gọi liên tiếp vào handler tương ứng để quan sát; không dùng sự kiện nhân tạo làm bằng chứng rằng bfcache đã thật sự được dùng.

### Bài 3. Giữ văn bản khi lưu trữ lỗi

**Đầu vào:** Trong bản sao thực hành, ô nhập đang chứa “Cần giữ lại”. Thay riêng lời gọi ghi `sessionStorage.setItem(storageKey, draft.value)` trong `saveDraft()` bằng `throw new Error("Lỗi lưu mô phỏng")`. Không thay nhánh đọc và không chỉnh chính sách của trình duyệt.

**Yêu cầu đầu ra:** Sau input và sau khi gọi handler lưu bổ sung, ô nhập vẫn chứa đúng văn bản, trạng thái yêu cầu sao chép, không có ngoại lệ thoát khỏi `saveDraft()`. Mô tả thêm kết quả nếu sau đó tạo tài liệu mới mà không có bản dự phòng phù hợp; không hứa rằng bfcache sẽ cứu dữ liệu.

### Bài 4. Thiết kế vòng đời cho bộ thăm dò giả lập

**Đầu vào:** Một thành phần chỉ đọc số đếm học tập từ một hàm giả lập, không gọi mạng. Nó được phép thăm dò mỗi 5 giây chỉ khi `pageActive` và visible; mỗi lần đọc có thể chậm hơn 5 giây. Khi dừng, cần thu hồi quyền cập nhật và thử hủy lần đọc. Khi tiếp tục, chính sách là đọc ngay một lần rồi lên lịch lần kế tiếp sau khi lượt hiện tại hoàn tất; không có hai lượt hợp lệ chạy chồng. Mã khung `revision` ở mục 7 là gợi ý về quyền ghi, không phải một bộ lập lịch hoàn chỉnh.

**Yêu cầu đầu ra:** Bảng ít nhất năm tình huống gồm khởi tạo, bắt đầu, đang đọc, dừng và tiếp tục; chỉ rõ biến giữ timer, biến giữ lượt đọc và điều kiện ghi UI. Viết thuật toán hoặc mã giả đủ để ngăn lời gọi start lặp tạo lượt thứ hai, ngăn `finally` của lượt cũ lên lịch lại sau khi dừng, và ngăn kết quả cũ ghi đè. Nêu ba ca kiểm tra với kết quả mong đợi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Lượt | Quan sát cần ghi | Kết luận |
| --- | --- | --- |
| A: Reload | `persisted=false`; mã đời tài liệu được tạo lại; “Bản A” được đọc dự phòng nếu lưu trữ và điều kiện mẫu hoạt động | Tài liệu mới. Bản nháp không chứng minh khôi phục bfcache |
| B: Back | Nếu `persisted=true`, mã cũ giữ nguyên và “Bản B” còn; nếu `false`, ghi mã mới và nội dung thực tế | Chỉ nhánh true là khôi phục tài liệu cũ theo tín hiệu đang quan sát; nhánh false vẫn phải được ứng dụng xử lý hợp lệ |

Mã được tạo từ thời gian và số ngẫu nhiên chỉ là dấu hiệu hỗ trợ thực nghiệm, không phải định danh bảo mật hoặc chứng minh toán học duy nhất. Nhãn `persisted` của sự kiện thật mới là tín hiệu trực tiếp cho đường quay lại. Biểu mẫu hoặc lưu trữ có thể giữ văn bản cả khi script chạy lại.

### Bài 2

| Nhóm thao tác | Interval đang được giữ | Lý do |
| --- | ---: | --- |
| Start hai lần khi chưa active | 0 | Guard `pageActive` chặn trước khi tạo |
| Active và visible, start hai lần | 1 | Lần đầu tạo, lần sau thấy `timerId !== null` nên không tạo |
| Hidden, stop hai lần | 0 | Lần đầu hủy rồi đặt null; lần sau không có tài nguyên để hủy |
| Visible và vẫn active, start hai lần | 1 | Tạo một interval mới, lần gọi lặp bị guard sở hữu chặn |
| Không active, stop rồi start | 0 | Sau khi dừng, guard hoạt động không cho mở lại |

Có hai nhóm guard trong start: **quyền chạy** (active và visible) và **quyền tạo** (chưa giữ interval). Hai lời gọi liên tiếp không đồng nghĩa hai lần render tức thì: lời gọi thứ hai trả về trước `renderClock()`.

### Bài 3

Giữ `throw` trong khối `try` của `saveDraft()`; khối `catch` hiện có đã đủ cho phép thử. Cả input lẫn lần lưu bổ sung phải dẫn tới thông báo “Không lưu được cục bộ. Hãy sao chép bản nháp trước khi rời trang.”, trong khi giá trị ô nhập vẫn là “Cần giữ lại”. Không thêm thao tác xóa hay gán lại ô nhập trong catch.

Lỗi mô phỏng chỉ chứng minh nhánh lỗi của ứng dụng. Nếu tạo tài liệu mới, kết quả phụ thuộc dữ liệu dự phòng đã có và cơ chế trình duyệt; bài không được báo “đã lưu” hoặc bảo đảm văn bản mới còn. Người dùng phải có cơ hội sao chép trước khi rời trang, không đợi đến khi tài liệu đã bị hủy.

### Bài 4

Một thiết kế hợp lệ dùng `running` cho chu kỳ hiện tại, `generation` để thu hồi quyền của chu kỳ cũ, `timerId` cho một timeout và `pending` cho controller của lần đọc đang có quyền. Mỗi callback giữ thế hệ cục bộ và controller riêng. Các biến này do chính thành phần sở hữu, không phải tài nguyên chung của website.

| Tình huống | Chuyển trạng thái và tài nguyên | Điều kiện ghi hoặc lên lịch |
| --- | --- | --- |
| Khởi tạo tài liệu | Gắn bộ nghe một lần; running=false, timer=null, pending=null | Chưa đọc |
| Start khi active và visible | Nếu đang running thì return; ngược lại bật running, tạo thế hệ mới, gọi một lượt đọc ngay | Lượt thuộc thế hệ mới |
| Đang đọc | Không giữ timeout lên lịch song song; pending chỉ lượt hiện tại | Chỉ ghi nếu running, thế hệ còn khớp, signal chưa bị hủy và điều kiện chạy vẫn đúng |
| Dừng vì hidden hoặc pagehide | Tắt running, tăng generation, hủy timeout rồi đặt null; abort pending rồi bỏ tham chiếu của thành phần | Mọi kết quả và finally cũ đều mất quyền |
| Lượt hiện tại kết thúc | Chỉ chính lượt còn có quyền được bỏ pending và đặt một timeout 5 giây | Kiểm tra lại running, thế hệ, quyền sở hữu và điều kiện chạy; không chỉ kiểm tra thành công/thất bại |
| Tiếp tục hợp lệ | Start tạo chu kỳ mới và đọc ngay một lần | Lượt cũ còn tồn tại vật lý cũng không còn là lượt hợp lệ |

Thuật toán: start chỉ nhận việc khi điều kiện đúng và chưa running; mỗi lượt lưu thế hệ và controller, xử lý lỗi đọc trong cùng guard với kết quả. Dừng luôn tăng thế hệ trước khi hủy, nên việc hủy không kịp cũng không làm dữ liệu cũ trở lại hợp lệ. Trong `finally`, chỉ khi thế hệ còn khớp **và** `pending` vẫn chính controller của lượt này mới xóa pending và lên lịch. Timeout trước khi đọc lại cũng kiểm tra điều kiện; callback không được tự bật running. Như vậy lịch theo thời gian hoàn tất, không theo một interval độc lập bắn dù lượt trước còn chờ.

Ba ca kiểm tra cần có:

1. Start hai lần lúc visible: chỉ một lượt đọc và một chủ sở hữu pending; không sinh hai chuỗi timeout.
2. Dừng trước khi promise hoàn tất rồi cho promise cũ trả kết quả: không ghi UI và không tạo timeout mới, kể cả hàm đọc không tuân hủy ngay.
3. Dừng rồi start mới, sau đó cho lượt cũ hoàn tất: pending của lượt mới không bị xóa; chỉ kết quả thế hệ mới có quyền ghi và lên lịch. Số chu kỳ hợp lệ vẫn bằng một.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bộ đệm HTTP và bfcache dẫn tới những vòng đời JavaScript khác nhau?
2. `pagehide.persisted=true` có phải xác nhận trang sẽ được phục hồi ở lần Back kế tiếp không? Khi nào biết đường quay lại thực tế?
3. Vì sao `pageshow` không đủ để quyết định chạy một timer chỉ phục vụ UI đang được nhìn thấy?
4. Khi trang cũ được khôi phục, có nên gắn lại listener input và đọc lại bản nháp từ lưu trữ để “khởi động sạch” không?
5. Điều gì xảy ra với cách tính hạn cuối bằng số callback nếu tài liệu tạm dừng lâu? Vì sao dùng deadline vẫn cần nêu giả định đồng hồ?
6. Vì sao chỉ gọi `abort()` chưa thay được kiểm tra thế hệ hoặc quyền sở hữu của phản hồi bất đồng bộ?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. HTTP cache lưu phản hồi tài nguyên để có thể tái sử dụng khi tải; tài liệu mới vẫn có đường tạo và khởi tạo JavaScript. Bfcache có thể giữ chính tài liệu với trạng thái của nó, nên không được giả định mã khởi tạo sẽ chạy lại khi quay về.
2. Không. Ở chiều rời đi đó là khả năng tái sử dụng, còn trình duyệt có thể không giữ hoặc loại bỏ tài liệu. Quan sát `pageshow.persisted` của lượt quay về thật để phân biệt khôi phục với tải mới; không dùng một sự kiện tự phát làm bằng chứng.
3. Trang có thể nhận pageshow khi ở tab nền. Trong chính sách mẫu, start phải thỏa cả `pageActive` lẫn `document.visibilityState === "visible"`; việc có thể tiếp tục tài liệu khác với việc người dùng đang nhìn UI.
4. Không theo mặc định. DOM và listener của tài liệu cũ vẫn là phần của lần khởi tạo; gắn thêm có thể nhân đôi phản ứng, còn đọc lại bản nháp cũ có thể chép đè nội dung hiện tại. Chỉ hòa giải dữ liệu bằng một chính sách riêng, không reset toàn bộ ứng dụng.
5. Số callback không đại diện cho thời gian thực đã trôi khi timer bị dừng hay trì hoãn. Tính lại từ deadline tránh tích lũy sai số theo nhịp đếm, nhưng `Date.now()` theo đồng hồ hệ thống; việc chỉnh giờ vẫn ảnh hưởng và không thể làm căn cứ duy nhất cho hạn giao dịch quan trọng.
6. Hủy là yêu cầu đối với công việc nền, không phải cách thu hồi mọi callback đã sẵn sàng hay mọi tác vụ không hỗ trợ hủy. Guard thế hệ/chủ sở hữu kiểm tra quyền ghi tại lúc xử lý kết quả, nên lượt cũ không thể cập nhật hoặc xóa tham chiếu của lượt mới.

</details>

## Checklist trước khi xuất bản

- [ ] Phép thử thực sự chuyển sang tài liệu khác trong cùng tab, không chỉ thay URL bằng router.
- [ ] Lần tải đầu được xử lý qua pageshow và không đòi persisted phải là true.
- [ ] Lần Back ghi nhận persisted thật; kết quả false vẫn có đường khởi tạo và khôi phục dự phòng hợp lệ.
- [ ] Bộ nghe DOM chỉ được gắn một lần trong đời tài liệu, không gắn lại ở mỗi pageshow.
- [ ] Gọi start hai lần không tạo hai timer; gọi stop hai lần không lỗi và không tự mở lại tài nguyên.
- [ ] Timer phục vụ UI không chạy khi hidden hoặc khi pageActive chưa được bật.
- [ ] Bản nháp được lưu trong quá trình sửa; lỗi đọc/ghi có thông báo, không xóa văn bản hiện tại.
- [ ] Lần khôi phục không tự chép bản lưu cũ đè lên nội dung đang có trong tài liệu.
- [ ] Hạn cuối được tính lại từ mốc phù hợp, không lấy số callback làm thời gian thực đã trôi.
- [ ] Kết quả async và finally của lượt đã bị thu hồi không ghi UI, xóa pending mới hoặc lên lịch tiếp.
- [ ] Công cụ kiểm thử lưu cả đường phục hồi và không phục hồi; không kết luận chỉ từ tốc độ hoặc ô nhập còn nguyên.

## 10. Điều cần giữ lại

Với ứng dụng của bài này, một lần quay lại không phải mệnh lệnh “chạy init từ đầu”. Nó là cơ hội xác định: tài liệu mới hay cũ, công việc nào đang được phép chạy, dữ liệu nào cần kiểm tra và bản nháp nào phải giữ nguyên. Bản thiết kế tốt vẫn dùng được khi bfcache không được chọn, đồng thời tận dụng được tài liệu cũ khi trình duyệt thực sự phục hồi nó.

## Tài liệu tham khảo

- [HTML Standard — PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface): đối chiếu nghĩa của `persisted` theo chiều sự kiện.
- [MDN — Window: pageshow event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event): các tình huống phát sự kiện, quan hệ với lần tải đầu và trạng thái hiển thị.
- [MDN — Window: pagehide event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event): cách đăng ký handler và giới hạn độ tin cậy trên thiết bị di động.
- [MDN — Document: visibilitychange event](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event): tín hiệu hidden/visible để quản lý công việc và lưu trạng thái.
- [MDN — Window: sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage): phạm vi phiên tab, origin và lỗi truy cập lưu trữ.
- [web.dev — Back/forward cache](https://web.dev/articles/bfcache): mô hình phục hồi tài liệu và các lưu ý thiết kế bfcache.
- [Chrome for Developers — Page Lifecycle API](https://developer.chrome.com/docs/web-platform/page-lifecycle-api): chuẩn bị tài nguyên khi trang tạm dừng và hoạt động lại.
- [Chrome DevTools — Test back/forward cache](https://developer.chrome.com/docs/devtools/application/back-forward-cache): kiểm tra trên trình duyệt và xem lý do không được phục hồi.
