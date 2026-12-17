# Hủy observer và tránh vòng lặp cập nhật

> **Trọng tâm bài học:** Thiết kế thao tác hủy đúng cho MutationObserver, ResizeObserver và IntersectionObserver, đồng thời ngăn callback tự duy trì vòng phản hồi. **Nguyên tắc cốt lõi:** Mỗi lần gắn hành vi có một chủ sở hữu và một điểm kết thúc rõ ràng; cập nhật phải hội tụ, còn cleanup phải chặn cả công việc phụ lẫn kết quả đến muộn.

## Mục tiêu học tập

- Phân biệt phạm vi tác động của `unobserve()`, `disconnect()` và `takeRecords()` trên ba loại observer.
- Thiết kế hàm cleanup gọi được nhiều lần mà không tái đăng ký hoặc cập nhật UI đã đóng.
- Lựa chọn và kiểm chứng chính sách bỏ hoặc giữ dữ liệu đang chờ khi kết thúc quan sát.
- Phân tích cạnh đọc/ghi để tìm vòng phản hồi và chứng minh phép cập nhật có trạng thái ổn định.
- Hủy frame, listener và tài nguyên phụ thuộc đúng lần gắn hành vi thay vì chỉ ngừng observer.
- Xây dựng ca kiểm thử cho cập nhật dồn, dừng sớm và gắn lại mà không dựa vào một khoảng chờ tùy ý.

Observer giúp một vùng giao diện phản ứng khi DOM, kích thước hoặc vị trí giao nhau thay đổi. Nhưng một observer hoạt động đúng lúc khởi tạo chưa chắc đã đúng trong suốt vòng đời ứng dụng: trang có thể đổi route, hộp thoại đóng, Web Component bị tháo rồi gắn lại, trong khi công việc do callback lên lịch vẫn còn chờ.

Bài này tập trung vào hai câu hỏi: **ai chịu trách nhiệm dừng observer** và **làm sao một cập nhật không tự sinh ra chuỗi cập nhật vô hạn**. Các ví dụ dùng JavaScript chạy trong trình duyệt, không cần framework hay thư viện ngoài.

## 1. Xác định ranh giới sống trước khi gọi `observe()`

Trước mỗi observer, hãy trả lời:

- Ai sở hữu nó: một thẻ, một danh sách, một màn hình hay cả ứng dụng?
- Khi nào chủ sở hữu kết thúc: đóng hộp thoại, chuyển route hay gọi `dispose()`?
- Kết quả còn chờ sẽ được bỏ qua hay xử lý nốt?
- Callback có tạo thêm frame, timer, yêu cầu mạng hoặc đăng ký sự kiện không?

Mô hình dễ kiểm soát là một hàm gắn hành vi trả về một hàm dọn dẹp:

```js
function attachBehavior(element) {
  let disposed = false;

  const observer = new MutationObserver(() => {
    if (disposed) return;
    // Đọc thay đổi và thực hiện công việc của vùng này.
  });

  observer.observe(element, { childList: true });

  return function dispose() {
    if (disposed) return;
    disposed = true;
    observer.disconnect();
  };
}
```

`dispose()` có tính **idempotent**: gọi nhiều lần không tạo thêm tác dụng phụ. Cờ `disposed` là hợp đồng của ứng dụng; `disconnect()` là thao tác với API trình duyệt. Hai việc này bổ sung cho nhau, không thay thế nhau.

Đừng coi `element.remove()` là lời gọi dọn dẹp cho mọi tài nguyên liên quan. Cũng đừng coi `observer = null` là lệnh ngừng quan sát. Với `ResizeObserver` và `IntersectionObserver`, đặc tả còn quy định điều kiện sống liên quan cả tham chiếu JavaScript lẫn việc còn quan sát target. Thiết kế nên dừng quan sát một cách chủ động, sau đó bỏ các tham chiếu không còn cần; không dựa vào thời điểm bộ gom rác chạy. Xem [vòng đời ResizeObserver](https://drafts.csswg.org/resize-observer/#lifetime) và [vòng đời IntersectionObserver](https://w3c.github.io/IntersectionObserver/#lifetime).

## 2. Chọn đúng thao tác hủy

Các observer có tên phương thức gần giống nhau nhưng không có hợp đồng hoàn toàn giống nhau.

| API | Dừng một target | Dừng toàn bộ target | Lấy dữ liệu đang xếp hàng |
| --- | --- | --- | --- |
| `MutationObserver` | Không có `unobserve()` | `disconnect()` | `takeRecords()` |
| `ResizeObserver` | `unobserve(target)` | `disconnect()` | Không có `takeRecords()` |
| `IntersectionObserver` | `unobserve(target)` | `disconnect()` | `takeRecords()` |

Bảng trên dựa trên các giao diện trong [DOM Standard](https://dom.spec.whatwg.org/#interface-mutationobserver), [Resize Observer](https://drafts.csswg.org/resize-observer/#resize-observer-interface) và [Intersection Observer](https://w3c.github.io/IntersectionObserver/#intersection-observer-interface).

### Hủy một phần hay hủy cả nhóm

Một `IntersectionObserver` có thể phục vụ nhiều thẻ học tập. Khi một thẻ hoàn tất hiệu ứng xuất hiện, dùng `unobserve(thẻ)` để các thẻ khác tiếp tục hoạt động. Chỉ gọi `disconnect()` khi kết thúc cả nhóm.

Với `MutationObserver`, nếu cần dừng riêng một trong nhiều target, phải tổ chức lại đăng ký: dừng observer rồi đăng ký lại các target còn cần, hoặc thiết kế mỗi chủ sở hữu có observer riêng. Cách đăng ký lại cần chủ động quyết định xử lý record đang chờ, không được âm thầm làm mất dữ liệu nghiệp vụ.

`disconnect()` không phá hủy đối tượng observer. Có thể gọi `observe()` lại khi cần. Tuy nhiên, hàm `dispose()` trong các ví dụ của bài được thiết kế là kết thúc vĩnh viễn một lần gắn hành vi; muốn gắn lại thì tạo lần gắn mới.

### `takeRecords()` không gọi callback giúp bạn

`takeRecords()` trả về dữ liệu đang đợi và làm rỗng hàng đợi tương ứng. Ứng dụng tự quyết định có xử lý mảng trả về hay không.

Đặc biệt:

- `MutationObserver.disconnect()` làm rỗng hàng đợi mutation record. Nếu cần lưu record cuối, phải lấy chúng **trước** khi disconnect.
- `IntersectionObserver.disconnect()` dừng đăng ký target; thuật toán này không xóa hàng đợi entry. Nếu muốn bỏ entry còn chờ, gọi thêm `takeRecords()` và không sử dụng kết quả.
- Không suy từ hai API trên rằng mọi observer đều có hàng đợi công khai hoặc cùng cách flush.

Đây là khác biệt được mô tả trong [thuật toán MutationObserver](https://dom.spec.whatwg.org/#dom-mutationobserver-disconnect) và [các phương thức IntersectionObserver](https://w3c.github.io/IntersectionObserver/#dom-intersectionobserver-disconnect).

## 3. Hai chính sách với dữ liệu còn chờ

### Chính sách A: giao diện đã đóng thì bỏ kết quả

Đây thường là lựa chọn phù hợp khi rời một màn hình. Người dùng không cần bản cập nhật vào một vùng đã bị tháo.

```js
// mutationObserver và intersectionObserver thuộc riêng màn hình này.
function stopScreenObservers() {
  mutationObserver.disconnect();

  intersectionObserver.disconnect();
  intersectionObserver.takeRecords(); // Chủ động bỏ entry chưa giao.
}
```

Trong ứng dụng thực tế, hàm này còn cần cờ vòng đời và dọn công việc phụ. Một entry đã được chuyển vào mảng của callback không biến mất khỏi mảng đó chỉ vì gọi `disconnect()`.

### Chính sách B: giữ record cuối để tổng kết

Ví dụ một công cụ kiểm tra thay đổi DOM cần ghi nhận mutation ngay trước lúc kết thúc phiên. Hãy tách xử lý dữ liệu khỏi cập nhật UI:

```js
function createMutationJournal(target) {
  const journal = [];
  let stopped = false;

  function collect(records) {
    // Chỉ lưu dữ liệu nhỏ, không lưu node hoặc record sống lâu.
    for (const record of records) {
      journal.push({
        type: record.type,
        attribute: record.attributeName,
        added: record.addedNodes.length,
        removed: record.removedNodes.length,
      });
    }
  }

  const observer = new MutationObserver((records) => {
    if (!stopped) collect(records);
  });

  observer.observe(target, {
    childList: true,
    attributes: true,
    attributeFilter: ["data-status"],
  });

  return function finish() {
    if (!stopped) {
      const pending = observer.takeRecords();
      observer.disconnect();
      stopped = true;
      collect(pending); // Không ghi DOM hoặc đăng ký lại observer.
    }
    return journal.slice();
  };
}
```

Đây là nhật ký minh họa có dung lượng tăng theo số thay đổi. Nếu chạy lâu, cần giới hạn số mục hoặc chuyển sang thống kê tổng hợp. Không giữ toàn bộ `MutationRecord` vô thời hạn vì chúng chứa tham chiếu đến các node.

Không áp dụng chính sách flush một cách máy móc. Khi vùng UI đã đóng, việc gọi lại hàm render để “xử lý nốt” có thể chính là lỗi mà cleanup cần ngăn chặn.

## 4. Vì sao callback tự tạo vòng lặp?

Một vòng phản hồi điển hình:

```mermaid
flowchart TD
    A["Đầu vào của target thay đổi"] --> B["Observer giao đợt thông báo"]
    B --> C{"Lần gắn còn hoạt động?"}
    C -->|Không| D["Bỏ kết quả, không ghi UI"]
    C -->|Có| E["Tính trạng thái mong muốn"]
    E --> F{"Hiện trạng đã đúng?"}
    F -->|Có| G["Không ghi, đạt điểm ổn định"]
    F -->|Chưa| H["Chỉ ghi phần khác biệt"]
    H -->|Nếu ghi vào đầu vào được quan sát| A
    I["Chủ sở hữu gọi cleanup"] --> J["Đặt disposed, dừng observer, hủy việc phụ"]
    J --> D
```

Sơ đồ mô tả quyết định của ứng dụng, không khẳng định ba observer có cùng lịch giao callback. Nhánh quay lại chỉ chấp nhận được khi lần đọc tiếp theo đi tới nhánh “đã đúng”; cleanup đóng quyền ghi dù một callback hoặc kết quả phụ đã được tạo trước đó.

Vấn đề không nằm ở việc callback được gọi nhiều lần. Vấn đề là **không có trạng thái ổn định** hoặc tiếp tục ghi dù đã đạt trạng thái đó.

### Cờ `isWriting` ngắn hạn thường không đủ

Giả sử callback đặt `isWriting = true`, sửa thuộc tính rồi đặt lại `false`. Một người đọc có thể nghĩ lần gọi do chính thao tác sửa tạo ra sẽ bị chặn. Nhưng thông báo `MutationObserver` được giao qua microtask, không gọi callback lồng ngay bên trong `setAttribute()`. Khi đợt mới được giao, cờ ngắn hạn có thể đã trở về `false`. Cơ chế giao thông báo được định nghĩa trong [DOM Standard: mutation observers](https://dom.spec.whatwg.org/#mutation-observers).

Đừng sửa bằng cách chỉ chuyển thao tác ghi sang `queueMicrotask()`: nếu mỗi lần chạy lại tạo thay đổi mới, chuỗi microtask vẫn có thể kéo dài và làm giao diện khó phản hồi.

### Ba biện pháp cốt lõi

1. **Giới hạn đầu vào.** Quan sát đúng node, đúng loại thay đổi, dùng `attributeFilter` khi thích hợp. Không mặc định quan sát cả `document` với mọi tùy chọn.
2. **Tách đầu vào và đầu ra.** Nếu quan sát danh sách, đặt nhãn tổng số bên ngoài phạm vi `childList` đang theo dõi. Nếu quan sát kích thước khung, tránh để nhãn kết quả quyết định ngược lại kích thước khung.
3. **Chỉ ghi khi khác.** Tính trạng thái mong muốn, so sánh với hiện trạng, rồi mới ghi. Chạy lại trên trạng thái đã đúng phải không tạo thêm thay đổi.

Đây là các nguyên tắc thiết kế rút ra từ quan hệ đọc/ghi của ứng dụng, không phải những tính năng tự động mà observer cung cấp.

## 5. Ví dụ hoàn chỉnh: chuẩn hóa trạng thái mà vẫn hội tụ

Tình huống: một widget bên ngoài cập nhật `data-status` của thẻ khóa học. Ứng dụng chấp nhận `new`, `learning`, `done`; giá trị khác được chuẩn hóa thành `new`. Nhãn tiếng Việt nằm ngoài target được quan sát.

Dữ kiện và kết quả quan sát được:

| Đầu vào của lần chạy độc lập | Trạng thái thuộc tính sau ổn định | Nhãn đầu ra |
| --- | --- | --- |
| Khởi tạo với `data-status="new"` | `new` | Chưa học |
| Widget ghi `"  LEARNING  "` khi còn theo dõi | `learning` | Đang học |
| Widget ghi `"unknown"` khi còn theo dõi | `new` | Chưa học |
| Đã dừng sau khi nhãn là “Đang học”, widget ghi `"done"` | `done` không bị chuẩn hóa tiếp | Nhãn giữ “Đang học” |

Lưu đoạn dưới thành một file HTML UTF-8 và mở bằng trình duyệt có `MutationObserver`. Đây là sản phẩm chạy độc lập: có DOM đầu vào, nhãn đầu ra, thao tác thay đổi và nút dừng; không cần máy chủ, thư viện hay dịch vụ mạng. Nhánh `unknown` có thể kiểm tra bằng cách đặt thuộc tính trong bảng Elements của DevTools khi nút dừng chưa được bấm.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Dọn observer của thẻ khóa học</title>
<body>
  <article id="course" data-status="new">Khóa JavaScript trình duyệt</article>
  <p id="status-label" role="status"></p>
  <button id="change" type="button">Gửi trạng thái chưa chuẩn</button>
  <button id="stop" type="button">Dừng theo dõi</button>

  <script type="module">
    function attachStatus(card, label) {
      let disposed = false;
      const names = new Map([
        ["new", "Chưa học"],
        ["learning", "Đang học"],
        ["done", "Hoàn thành"],
      ]);

      function synchronize() {
        if (disposed) return;
        const raw = card.getAttribute("data-status") ?? "";
        const candidate = raw.trim().toLowerCase();
        const canonical = names.has(candidate) ? candidate : "new";

        // Lần giao tiếp theo do chính phép ghi này tạo ra sẽ không ghi lại.
        if (raw !== canonical) {
          card.setAttribute("data-status", canonical);
        }

        const text = names.get(canonical);
        if (label.textContent !== text) label.textContent = text;
      }

      const observer = new MutationObserver(synchronize);
      observer.observe(card, {
        attributes: true,
        attributeFilter: ["data-status"],
      });
      synchronize(); // Chủ động đồng bộ trạng thái ban đầu.

      return function dispose() {
        if (disposed) return;
        disposed = true;
        observer.disconnect();
      };
    }

    const card = document.querySelector("#course");
    const label = document.querySelector("#status-label");
    const changeButton = document.querySelector("#change");
    const stopButton = document.querySelector("#stop");
    const disposeStatus = attachStatus(card, label);

    function changeStatus() {
      card.setAttribute("data-status", "  LEARNING  ");
    }

    function stopDemo() {
      disposeStatus();
      changeButton.removeEventListener("click", changeStatus);
      stopButton.removeEventListener("click", stopDemo);
      changeButton.disabled = true;
      stopButton.disabled = true;
    }

    changeButton.addEventListener("click", changeStatus);
    stopButton.addEventListener("click", stopDemo);
  </script>
</body>
</html>
```

Sau khi bấm nút thay đổi:

1. Giá trị thô trở thành `"  LEARNING  "`.
2. Callback chuẩn hóa thành `"learning"`, nhãn thành “Đang học”.
3. Phép ghi chuẩn hóa có thể tạo đợt mutation tiếp theo.
4. Đợt này đọc `"learning"`, thấy đã đúng nên không ghi nữa.

Thuật toán hội tụ vì thao tác chuẩn hóa áp dụng lần hai không làm thay đổi kết quả. Điều đó khác với thuật toán “mỗi lần callback chạy thì nối thêm một dấu chấm”, vốn không có điểm dừng.

Nếu chỉ có mã ứng dụng của bạn cập nhật trạng thái, một hàm `setStatus()` gọi trực tiếp phần cập nhật giao diện thường dễ kiểm soát hơn observer. Observer hữu ích ở đây vì đầu vào đến từ mã khác mà bạn không kiểm soát được điểm ghi.

### Phân tích thiết kế và nhánh biên

1. **Phạm vi quan sát hẹp:** Chỉ thẻ `course` và thuộc tính `data-status` là đầu vào. Nhãn là node riêng bên ngoài target, nên cập nhật văn bản không tự tạo record liên quan đến đăng ký này. Điều đó tránh một cạnh phản hồi không cần thiết.
2. **Chuẩn hóa có điểm cố định:** Sau khi trim, chuyển chữ thường và kiểm tra tập giá trị, kết quả thuộc tập `new/learning/done`. Nếu đọc lại chính kết quả ấy, phép chuẩn hóa không đổi nó. Điều kiện `raw !== canonical` biến tính chất đó thành việc không ghi thêm mutation, chứ không chỉ tính lại cùng một giá trị.
3. **Tách đồng bộ ban đầu khỏi sự kiện thay đổi:** `synchronize()` được gọi ngay sau đăng ký. Nhãn có giá trị đúng ngay từ đầu, không cần đợi widget sửa thuộc tính lần đầu.
4. **Dọn hai loại tài nguyên:** `disposeStatus()` chỉ quản lý observer của thẻ; `stopDemo()` còn tháo hai listener và vô hiệu hóa nút. Ranh giới sở hữu này cho phép dùng lại `attachStatus()` ở một UI có bộ điều khiển khác.

**Biên 1, đầu vào lạ hoặc mất thuộc tính:** Nếu widget ghi `unknown` hoặc xóa `data-status` khi còn theo dõi, nhánh fallback chọn `new`, ghi lại thuộc tính nếu cần và hiển thị “Chưa học”. Đây là chính sách của bài mẫu; hệ thống nghiệp vụ cần báo lỗi thay vì sửa ngầm phải thay chính sách này một cách rõ ràng.

**Biên 2, dừng trước khi thông báo được giao:** Khi ghi thuộc tính rồi gọi `disposeStatus()` ngay trong cùng một lượt script, trước khi trả quyền điều khiển, mutation chưa giao bị bỏ và nhãn không đổi. Có thể chèn hai lệnh này trong cùng `<script type="module">` để kiểm tra; biến ở module scope không phải thuộc tính toàn cục cho console. Sau khi dừng, DOM vẫn sửa được nhưng lần gắn cũ không còn quyền chuẩn hóa. Cleanup lặp lại là no-op; muốn hoạt động trở lại phải tạo một lần `attachStatus()` mới.

## 6. ResizeObserver: tách vấn đề hội tụ khỏi vấn đề lập lịch

Một phép cập nhật kiểu “nhận chiều rộng hiện tại rồi tăng thêm 1 px” không hội tụ. Chuyển phép tăng ấy sang `requestAnimationFrame()` chỉ có thể chuyển vòng lặp thành chuỗi tăng qua các frame; không biến nó thành thuật toán đúng.

Đặc tả có cơ chế giới hạn xử lý thông báo trong chu kỳ render và thông báo lỗi `ResizeObserver loop completed with undelivered notifications.`. Thông báo này không có nghĩa là trình duyệt đã sửa quan hệ phản hồi trong ứng dụng. Một lần xuất hiện cũng chưa đủ chứng minh có vòng lặp vô hạn; cần kiểm tra nó có lặp lại và UI có ổn định hay không. Xem [thuật toán báo lỗi Resize Observer](https://drafts.csswg.org/resize-observer/#deliver-resize-loop-error).

### Đo một vùng, ghi kết quả sang vùng độc lập

Ví dụ dưới cập nhật nhãn chiều rộng. Khung có chiều rộng riêng do CSS và người dùng điều chỉnh; nhãn không nằm bên trong khung và không quyết định chiều rộng khung.

```html
<style>
  #measure-box {
    box-sizing: content-box;
    width: 240px;
    min-width: 120px;
    max-width: 480px;
    height: 100px;
    overflow: auto;
    resize: horizontal;
    border: 1px solid;
  }
</style>
<div id="measure-box">Kéo góc khung để đổi chiều rộng.</div>
<p id="width-label"></p>
```

```js
function attachWidthLabel(box, label) {
  let disposed = false;
  let frameId = null;
  let latestWidth = null;
  let displayedWidth = null;

  const observer = new ResizeObserver((entries) => {
    if (disposed) return;

    for (const entry of entries) {
      if (entry.target === box) {
        // Ví dụ cần chiều rộng vật lý content box, đơn vị CSS pixel.
        latestWidth = Math.round(entry.contentRect.width);
      }
    }

    if (latestWidth === null || frameId !== null) return;
    frameId = requestAnimationFrame(() => {
      frameId = null;
      if (disposed || latestWidth === displayedWidth) return;
      displayedWidth = latestWidth;
      label.textContent = `Chiều rộng nội dung: ${displayedWidth} px`;
    });
  });

  observer.observe(box, { box: "content-box" });

  return function dispose() {
    if (disposed) return;
    disposed = true;
    observer.disconnect();
    if (frameId !== null) {
      cancelAnimationFrame(frameId);
      frameId = null;
    }
    latestWidth = null;
  };
}

const disposeWidth = attachWidthLabel(
  document.querySelector("#measure-box"),
  document.querySelector("#width-label"),
);

// Gọi disposeWidth() khi vùng giao diện này đóng hoặc bị thay thế.
```

`frameId` chỉ cho phép một frame chờ; nhiều entry tới trước frame đó được gộp thành giá trị mới nhất. Đây là lựa chọn hợp lý cho nhãn UI, nhưng không phải cách lưu lịch sử mọi kích thước trung gian. Việc làm tròn chỉ phục vụ nhãn, không phải phép đo chính xác để tính bố cục.

Điểm chống vòng phản hồi chính là **đầu ra không đổi kích thước đầu vào**. `requestAnimationFrame()` ở đây giúp gom thao tác ghi và tách công việc theo frame. Cặp API đặt lịch/hủy frame có hợp đồng riêng trong [HTML Standard](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames); `observer.disconnect()` không hủy frame đó thay bạn.

### Khi bắt buộc thay đổi bố cục theo kích thước

Hãy xác định rõ vùng kích thước nào là đầu vào độc lập. Ví dụ đo khung do parent cấp chiều rộng rồi thay số cột của phần con; đừng dùng chiều rộng nội tại của chính phần con để quyết định số cột của nó nếu hai trạng thái có thể đẩy qua lại.

Với chuyển đổi gần một ngưỡng, có thể dùng **hysteresis**: chỉ chuyển sang chế độ gọn khi dưới 300 px, nhưng chỉ trở lại chế độ rộng khi trên 320 px. Khoảng đệm hạn chế rung qua lại quanh một ngưỡng; nó không sửa được một thiết kế không có trạng thái ổn định ở bất kỳ ngưỡng nào. Nếu yêu cầu chỉ là trình bày đáp ứng, cân nhắc giải pháp CSS trước khi thêm quan hệ phản hồi JavaScript.

## 7. IntersectionObserver: xử lý một lần rồi bỏ target

Một thẻ được đánh dấu “đã xuất hiện” không cần tiếp tục tạo việc. Khi nhiều target dùng chung observer, cần phân biệt target còn hoạt động với entry cũ đã nằm trong đợt được giao.

```js
function revealOnce(elements) {
  let disposed = false;
  const active = new Set(elements);

  const observer = new IntersectionObserver((entries) => {
    if (disposed) return;

    for (const entry of entries) {
      if (!entry.isIntersecting || !active.has(entry.target)) continue;

      // Chốt trạng thái trước khi ghi DOM.
      active.delete(entry.target);
      observer.unobserve(entry.target);
      entry.target.classList.add("has-appeared");
    }
  });

  for (const element of active) observer.observe(element);

  return function dispose() {
    if (disposed) return;
    disposed = true;
    observer.disconnect();
    observer.takeRecords(); // Chính sách: bỏ entry chưa được giao.
    active.clear();
  };
}

const disposeReveal = revealOnce(
  document.querySelectorAll(".course-card"),
);
```

Ví dụ dùng `isIntersecting` như điều kiện bắt đầu hiệu ứng, không như bằng chứng người dùng đã đọc nội dung. `active.delete()` trước thao tác ghi cũng khiến các entry khác của cùng target trong một batch không xử lý lặp. Đây là chính sách “một lần” của ứng dụng, không phải chế độ mặc định của API.

Nếu thay thao tác thêm class bằng tải dữ liệu, hãy thiết kế riêng trạng thái `idle`, `loading`, `loaded`, `failed`. Bỏ quan sát lúc bắt đầu tải nghĩa là lỗi tải sẽ không tự động được thử lại; cần nút thử lại hoặc đăng ký lại theo chính sách rõ ràng. Không tạo lại observer liên tục trong callback để thay thế cho quản lý trạng thái.

## 8. Cleanup phải bao phủ cả công việc do callback tạo ra

Hủy observer chỉ giải quyết phần đăng ký quan sát. Một callback đã chạy có thể để lại tài nguyên khác:

| Công việc phụ | Cách kết thúc tương ứng |
| --- | --- |
| Frame chờ | Lưu ID và gọi `cancelAnimationFrame()` |
| Timer chờ | Lưu ID và gọi `clearTimeout()` hoặc `clearInterval()` |
| Listener do vùng này gắn | `removeEventListener()` với đúng hàm, hoặc cơ chế signal của listener |
| Yêu cầu Fetch do vùng này sở hữu | `AbortController.abort()` và kiểm tra vòng đời trước khi dùng kết quả |
| Tham chiếu trong `Map`, `Set`, bộ nhớ đệm | Xóa mục hoặc giải phóng bộ sưu tập thuộc vùng đó |

Không truyền `{ signal }` vào `observe()` rồi kỳ vọng nó có cùng hành vi như `addEventListener()`. Các giao diện observer được dùng ở bài này không quy định tùy chọn hủy bằng `AbortSignal` như vậy.

Trình tự cleanup thường hữu ích:

1. Đặt trạng thái vùng thành đã kết thúc.
2. Dừng observer; xử lý hoặc bỏ dữ liệu chờ theo chính sách.
3. Hủy frame, timer, yêu cầu mạng thuộc vùng đó.
4. Tháo listener và xóa các bộ sưu tập sở hữu node.
5. Bỏ tham chiếu cleanup trong nơi quản lý vòng đời khi không còn cần gọi lại.

Với công việc `async`, sau mỗi `await` mà phía sau còn ghi UI, phải kiểm tra kết quả còn thuộc lần gắn hiện tại. Một cờ được tạo riêng cho mỗi lần `attach()` là cách đơn giản. Nếu tái sử dụng cùng một chủ sở hữu qua nhiều lần tải, có thể cần mã phiên tăng dần để kết quả cũ không ghi lên phiên mới. Chỉ kiểm tra `node.isConnected` không đủ: node có thể đã được gắn lại cho dữ liệu khác.

Đối với Web Component, `disconnectedCallback()` thường là điểm phù hợp để gọi cleanup của lần kết nối; `connectedCallback()` phải tránh đăng ký trùng và có thể cần tạo lần quan sát mới. Đừng giả định một phần tử chỉ có đúng một vòng gắn và tháo trong suốt đời đối tượng.

## 9. Kiểm tra hành vi dừng và tính ổn định

Không chỉ kiểm tra observer có “chạy được” hay không. Với mỗi ví dụ, cần kiểm tra cả sau khi dừng.

| Tình huống | Điều cần chứng minh |
| --- | --- |
| Gắn lần đầu | Trạng thái ban đầu được xử lý theo thiết kế |
| Một thay đổi hợp lệ | UI đi tới giá trị mong muốn |
| Ghi lại cùng trạng thái | Không tạo chuỗi thao tác ghi tiếp diễn |
| Nhiều thay đổi liên tiếp | Hợp đồng giữ mọi record hay chỉ giá trị mới nhất được tôn trọng |
| Dừng trước khi callback/frame chạy | Không có cập nhật UI sau kết thúc |
| Gọi cleanup hai lần | Không lỗi và không tái đăng ký |
| Gắn, tháo, gắn lại | Mỗi lần chỉ có một nhóm observer hoạt động |
| Dừng một target trong nhóm | Các target khác vẫn hoạt động |

### Thao tác kiểm chứng nhanh

1. Chạy ví dụ chuẩn hóa trạng thái. Sau khi UI ổn định, thay `data-status` thành `"done"`, kiểm tra nhãn thành “Hoàn thành”.
2. Bấm “Dừng theo dõi”, rồi dùng DevTools đặt `data-status` thành `"new"`. Nhãn phải giữ nguyên. Thuộc tính vẫn có thể thay đổi vì cleanup không khóa DOM.
3. Thêm bộ đếm ở đầu `synchronize()` để quan sát số lần gọi. Một lần gọi bổ sung để đạt trạng thái chuẩn là bình thường; số lần tăng mãi khi không có đầu vào mới là dấu hiệu lỗi.
4. Với ví dụ chiều rộng, thay kích thước vài lần, gọi `disposeWidth()`, rồi tiếp tục thay kích thước. Nhãn không được cập nhật nữa.
5. Với ví dụ xuất hiện một lần, quan sát ít nhất hai thẻ. Thẻ đã xử lý không được chạy lại, nhưng thẻ chưa xuất hiện vẫn phải hoạt động cho tới khi cleanup cả nhóm.

Không kiểm thử bằng cách cố tình chạy vòng lặp vô hạn trên tab đang làm việc. Có thể phát hiện quan hệ phản hồi bằng cách ghi nhật ký số lần gọi có giới hạn, quan sát giá trị trước/sau và dừng demo khi vượt ngưỡng chẩn đoán.

Với kiểm thử tự động, tránh giả định mọi observer được flush bằng một lần `await Promise.resolve()` hoặc một khoảng chờ cố định. Mutation delivery, render resize và intersection delivery không có cùng lịch. Hãy chờ điều kiện quan sát được với timeout hữu hạn trong công cụ kiểm thử trình duyệt. Kiểm thử bằng mock hữu ích để xác nhận cleanup có gọi đúng phương thức, nhưng không thay được kiểm thử bố cục thật cho `ResizeObserver` hoặc `IntersectionObserver`.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ gọi `element.remove()` rồi coi vùng đã sạch | Công việc phụ, callback hoặc tham chiếu do ứng dụng giữ có thể còn vượt vòng đời mong muốn | Gọi cleanup của vùng trước khi bỏ tham chiếu quản lý; cleanup dừng observer và hủy việc phụ thuộc vùng đó |
| Gọi `disconnect()` khi chỉ một thẻ hoàn tất | Observer dùng chung bị ngừng cho mọi target, các thẻ còn lại không hoạt động | Với Resize/IntersectionObserver dùng `unobserve(target)`; chỉ disconnect khi kết thúc cả nhóm |
| Gọi `MutationObserver.disconnect()` rồi mới lấy record cuối | Hàng đợi mutation đã bị xóa nên nhật ký thiếu thay đổi cuối | Nếu cần giữ, lấy `pending = takeRecords()` trước, disconnect rồi xử lý `pending` không ghi UI |
| Ghi lại vô điều kiện thuộc tính đang quan sát | Mỗi đợt có thể tạo đợt kế tiếp dù giá trị nghiệp vụ đã đúng | Chuẩn hóa, so sánh giá trị hiện tại và chỉ gọi setter khi khác; kiểm tra lần áp dụng thứ hai không ghi |
| Tạm disconnect rồi observe lại quanh mọi phép ghi | Record đang chờ có thể mất; khoảng `await` tạo khoảng trống không theo dõi | Thiết kế cạnh đọc/ghi hội tụ và phạm vi quan sát hẹp; nếu thật sự cần tạm dừng, định nghĩa chính sách dữ liệu chờ trước |
| Chuyển mọi phép ghi sang rAF/debounce và coi hết vòng lặp | Lập lịch chỉ đổi nhịp, không tạo điểm ổn định; tác vụ mới còn cần được hủy | Sửa quan hệ phụ thuộc trước, rồi mới gộp frame; lưu ID và cancel khi dispose |
| Ẩn toàn bộ thông báo resize loop | Che triệu chứng khiến quan hệ tăng kích thước hoặc dao động không được tìm ra | Ghi log có giới hạn, kiểm tra giá trị trước/sau và tách vùng đo khỏi vùng ghi; không chạy vòng lặp vô hạn để thử |
| Tạo observer ở mỗi lần render nhưng không hủy lần trước | Nhiều nhóm callback cùng ghi một UI, dễ giữ node và tạo kết quả cũ | Một lần attach có một cleanup; gọi cleanup cũ trước khi attach lại và kiểm tra disposed sau mỗi await liên quan |

## Bài thực hành

Bốn bài độc lập, dùng một lần tải trang hoặc một fixture mới cho từng bài. Các câu lệnh kiểm tra dùng biến ở ví dụ cần đặt trong cùng module script; thao tác DOM bên ngoài có thể làm bằng bảng Elements.

### Bài 1. Chứng minh chuẩn hóa hội tụ

**Đầu vào:** Một thẻ mới và bảng tên như ví dụ hoàn chỉnh; xét độc lập ba giá trị `"  DONE "`, `"?"` và `"learning"`. **Yêu cầu đầu ra:** Viết bảng gồm giá trị chuẩn, nhãn tương ứng, phép so sánh quyết định có ghi thuộc tính ở lượt đồng bộ đầu và ở lượt đọc lại kết quả. Giải thích vì sao không cần cờ `isWriting` cho cách sửa này. Không dùng số callback chính xác làm điều kiện đạt.

### Bài 2. Chọn chính sách dữ liệu chờ

**Đầu vào:** Thẻ đã có `data-status="new"` trước khi đăng ký một `MutationObserver` mới chỉ quan sát thuộc tính này. Sau khi observe, trong cùng một lượt script, ghi `"learning"` rồi ghi `"done"`, và kết thúc trước khi callback chạy. Hai record thuộc tính đang chờ; công cụ nhật ký cần giữ cả hai, còn màn hình đã đóng cần bỏ cả hai. **Yêu cầu đầu ra:** Viết thứ tự lời gọi cho hai chính sách riêng, số record được chủ động xử lý trong mỗi nhánh và điều bị mất nếu đảo thứ tự ở nhánh nhật ký. Không suy ra giá trị mới trung gian từ `record.target`, vì đó vẫn là node hiện tại.

### Bài 3. Dừng frame chờ

**Đầu vào:** Một lần `attachWidthLabel()` mới có nhãn ban đầu rỗng. Mock giao hai đợt chiều rộng lần lượt 240.2 và 301.8 CSS px trước khi frame đã đặt được thực thi. Sau đó gọi cleanup hai lần, rồi công cụ kiểm thử cố gọi callback frame đã giữ lại. **Yêu cầu đầu ra:** Nêu số frame đang chờ tối đa trước cleanup, giá trị mới nhất đã làm tròn, nhãn sau cleanup và các chốt phải có để frame cũ không ghi. Phân biệt điều mock chứng minh với điều cần trình duyệt có bố cục thật.

### Bài 4. Thiết kế nhóm xuất hiện một lần

**Đầu vào:** Hai thẻ A, B dùng chung `revealOnce()`. Batch đầu có hai entry giao nhau của A và một entry không giao nhau của B; batch sau có một entry giao nhau của B. Sau đó nhóm được dispose và có kết quả cũ được đưa lại cho callback trong mock. **Yêu cầu đầu ra:** Lập bảng số lần thêm class từng thẻ sau mỗi batch, target nào bị unobserve, thời điểm dùng disconnect và kết quả sau dispose. Đề xuất cách gắn lại nhóm mới mà không làm sống lại closure đã dispose.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Hội tụ:** `"  DONE " → done → Hoàn thành`, cần ghi thuộc tính ở lượt đầu; `"?" → new → Chưa học`, cũng cần ghi; `"learning" → learning → Đang học`, không cần ghi thuộc tính. Trong cả ba ca, đọc lại kết quả chuẩn làm `raw === canonical`, nên không ghi thuộc tính lần nữa; nhãn cũng chỉ ghi khi văn bản khác. Cờ tạm thời không quyết định được đợt microtask kế tiếp, còn điểm cố định cùng guard so sánh trực tiếp loại bỏ phép ghi dư.
2. **Hai chính sách:** Nhật ký dùng `const pending = observer.takeRecords(); observer.disconnect(); collect(pending);`, chủ động xử lý 2 record và không ghi DOM trong `collect`. Màn hình dùng `disposed = true; observer.disconnect();`, chủ động xử lý 0 record; công việc phụ còn phải hủy riêng. Đảo thứ tự ở nhật ký làm `takeRecords()` trả mảng rỗng vì disconnect đã xóa hàng đợi. Nếu cần lịch sử giá trị, phải cấu hình/ghi nhận dữ liệu phù hợp; đọc node hiện tại chỉ thấy trạng thái sau cùng.
3. **Frame chờ:** Tối đa 1 frame; `latestWidth` sau hai đợt là 302. Cleanup đầu đặt disposed, disconnect, cancel ID còn chờ rồi xóa trạng thái tạm; cleanup thứ hai không làm gì thêm. Nhãn vẫn rỗng. Ngay cả khi mock giữ và gọi lại callback cũ, kiểm tra `disposed` chặn ghi. Mock xác nhận logic quản lý ID và chốt vòng đời, không chứng minh được kích thước thực hay lịch ResizeObserver của engine.
4. **Nhóm một lần:** Sau batch đầu A được thêm class 1 lần, B 0 lần; A bị xóa khỏi Set và unobserve ngay trước khi ghi, nên entry A thứ hai bị bỏ. Sau batch hai A vẫn 1, B thành 1 và B bị unobserve. Chỉ cleanup cả nhóm mới gọi disconnect, bỏ queued entries và xóa Set; callback cũ không ghi do disposed. Muốn gắn lại, gọi `revealOnce()` mới để có Set, observer và cleanup mới, không gọi observe trên closure cũ đã kết thúc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao gán biến observer bằng `null` không phải một hợp đồng hủy quan sát?
2. `takeRecords()` có tự gọi callback hay tự dừng đăng ký không?
3. Có thể dùng `unobserve()` và `takeRecords()` giống nhau trên cả ba API trong bài không?
4. Vì sao `requestAnimationFrame()` không chữa được phép cập nhật “mỗi lần đo tăng thêm 1 px”?
5. Nếu gọi disconnect trong lúc đã có mảng `entries` ở callback, mảng đó có tự mất các phần tử còn lại không?
6. Vì sao kiểm tra `node.isConnected` sau await chưa đủ để bảo vệ một lần attach cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Gán null chỉ bỏ một tham chiếu của mã ứng dụng, không thực hiện thao tác dừng đăng ký. Phải chủ động cleanup theo chủ sở hữu rồi mới bỏ tham chiếu; không dựa vào thời điểm bộ gom rác.
2. Không. Nó trả và làm rỗng hàng đợi dữ liệu được API đó công khai; ứng dụng tự xử lý mảng, và đăng ký vẫn còn cho tới khi dùng thao tác dừng thích hợp.
3. Không. MutationObserver không có unobserve; ResizeObserver không có takeRecords. IntersectionObserver có cả hai; ngay cả disconnect cũng khác về cách xử lý hàng đợi so với MutationObserver.
4. Mỗi frame vẫn tạo kích thước khác để lần quan sát sau lại tăng. Chỉ nhịp phản hồi đổi; chưa có điểm cố định hoặc guard dừng ghi khi đã đúng.
5. Không. Dữ liệu đã giao cho JavaScript vẫn là mảng callback đang xử lý. Cần chốt disposed/active target trong logic ứng dụng để bỏ phần không còn quyền xử lý, đặc biệt khi có đường gọi cleanup hoặc công việc async.
6. Node có thể đang kết nối nhưng đã được tái sử dụng cho dữ liệu hoặc lần attach mới. Cần cờ của chính lần gắn hoặc mã phiên cùng chính sách hủy tài nguyên để kết quả cũ không ghi nhầm.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi observer có chủ sở hữu và hàm cleanup được gọi ở điểm kết thúc cụ thể.
- [ ] Gọi cleanup hai lần không lỗi, không đăng ký lại và không ghi UI.
- [ ] Dừng riêng một target dùng đúng API, không làm các target độc lập khác ngừng theo dõi.
- [ ] Chính sách giữ hoặc bỏ dữ liệu chờ được nêu rõ; nhánh giữ mutation lấy record trước disconnect.
- [ ] Cập nhật vào đầu vào đang quan sát chỉ ghi khi khác và có thể chỉ ra điểm ổn định.
- [ ] Nhãn đầu ra không vô tình quyết định lại kích thước hoặc vùng DOM đầu vào đang đo.
- [ ] Frame, timer, listener và yêu cầu phụ thuộc vùng có thao tác hủy riêng tương ứng.
- [ ] Callback hoặc kết quả async đến sau dispose không còn quyền cập nhật UI của lần gắn cũ.
- [ ] Kịch bản ghi dồn, dừng sớm và attach lại được kiểm tra mà không phụ thuộc số callback cố định.
- [ ] Với Resize/IntersectionObserver, kiểm thử bố cục và lịch giao thật được tách rõ khỏi kiểm thử mock.

## Ghi nhớ

Một observer tốt có **chủ sở hữu rõ ràng**, **chính sách dữ liệu chờ rõ ràng** và **phép cập nhật có điểm dừng**. Khi ba điều đó được thiết kế trước, cleanup trở thành một phần của hành vi đúng thay vì một thao tác vá lỗi cuối cùng.

## Tài liệu tham khảo

- [WHATWG DOM Standard: MutationObserver](https://dom.spec.whatwg.org/#interface-mutationobserver): Tra hợp đồng observe, disconnect và takeRecords, đặc biệt việc disconnect xóa hàng đợi mutation. Đây là nguồn chuẩn cho bảng phương thức và thứ tự giữ record cuối.
- [W3C Intersection Observer, Editor’s Draft: giao diện IntersectionObserver](https://w3c.github.io/IntersectionObserver/#intersection-observer-interface): Đối chiếu unobserve theo target, disconnect toàn nhóm và hàng đợi do takeRecords lấy ra; không áp dụng hợp đồng MutationObserver sang API này.
- [CSSWG Resize Observer Module Level 1, Editor’s Draft](https://drafts.csswg.org/resize-observer/): Tra observe/unobserve/disconnect, vòng đời và cơ chế báo resize loop. Dùng để phân biệt việc giới hạn giao thông báo của trình duyệt với yêu cầu hội tụ của ứng dụng.
- [WHATWG HTML Standard: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames): Tra ID frame và thao tác cancelAnimationFrame; làm căn cứ cho việc observer cleanup không tự hủy frame đã lên lịch.
