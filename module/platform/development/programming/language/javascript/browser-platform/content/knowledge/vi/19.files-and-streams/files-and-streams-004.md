# Tạo object URL bằng URL.createObjectURL và thu hồi bằng revokeObjectURL

> **Trọng tâm bài học:** tạo object URL cho một `Blob` nhỏ và quản lý trọn vòng đời của địa chỉ khi ảnh tải, được thay, bị xóa hoặc component kết thúc. **Nguyên tắc cốt lõi:** mỗi URL có một chủ sở hữu rõ ràng; chỉ thu hồi khi các consumer thuộc hợp đồng của chủ đó đã kết thúc, đồng thời chặn callback cũ cập nhật lượt mới.

## Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt `Blob`, chuỗi object URL và phần tử đang tiêu thụ URL.
- Tạo một địa chỉ cho dữ liệu nhỏ đã biết mà không chuyển dữ liệu thành chuỗi base64 để làm địa chỉ.
- Thiết kế một chủ sở hữu cho mỗi URL và giải thích thứ tự gỡ consumer rồi thu hồi.
- Thay ảnh, xóa ảnh và kết thúc component mà không bỏ quên URL cũ.
- Ngăn callback của ảnh cũ làm thay đổi trạng thái ảnh mới.
- Nói rõ bộ đếm cấp phát, mô hình giả và kiểm thử trình duyệt chứng minh những điều khác nhau.

## 1. Bối cảnh và phạm vi

Một trang có thể đã giữ một `Blob` trong bộ nhớ nhưng phần tử `<img>` lại cần một địa chỉ trong `src`. Object URL nối hai phía đó. Điều khó không nằm ở việc gọi hàm tạo địa chỉ, mà ở việc xác định ai còn dùng địa chỉ ấy và khi nào quyền sử dụng kết thúc.

Bài này xây dựng một bàn xem ảnh rất nhỏ trong trình duyệt: hai ảnh PNG tự tạo từ dữ liệu cố định, một vùng xem trước, nút xóa và nút kết thúc. Không có tệp cá nhân, máy chủ, tài khoản, thư viện ngoài hay thao tác tải lên. Bộ tự kiểm dùng cổng URL và phần tử ảnh giả để kiểm tra quyền sở hữu; nó không được dùng làm bằng chứng trình duyệt đã giải mã ảnh hoặc đã giải phóng một lượng RAM cụ thể.

Bạn cần biết `Blob`, DOM, sự kiện và closure. Không cần kiến thức mã hóa PNG: hai chuỗi PNG cố định chỉ là dữ kiện thử nghiệm, không phải nội dung cần tự biến đổi.

Phạm vi là JavaScript phía trình duyệt của một ứng dụng học tập. Không áp dụng ví dụ này như bộ xem tệp bất kỳ. Đặc biệt, không thay các mẫu PNG nhỏ bằng HTML, SVG có nội dung chủ động, PDF hoặc một tệp chưa rõ nguồn rồi đặt vào một ngữ cảnh nhúng khác.

## 2. Ba đối tượng, ba vòng đời

### 2.1. Blob là dữ liệu, URL là một tham chiếu

`Blob` biểu diễn byte. Object URL là chuỗi do nền tảng cấp, tham chiếu tới đối tượng đó. Nó không phải đường dẫn tệp trên máy, không chứa bản sao base64 của nội dung và không phải địa chỉ đã được xuất bản lên một máy chủ. `createObjectURL()` tạo ánh xạ; `revokeObjectURL()` bỏ ánh xạ. Đây là mô hình được định nghĩa trong [W3C File API, mục Blob URL](https://w3c.github.io/FileAPI/#url).

Ví dụ nhỏ sau chỉ minh họa một tài nguyên không có consumer. Vì không ai dùng địa chỉ, chủ sở hữu thu hồi ngay trong cùng khối:

```javascript
const note = new Blob(["Ghi chú mẫu, không có dữ liệu cá nhân."], {
  type: "text/plain;charset=utf-8"
});

const noteURL = URL.createObjectURL(note);
try {
  console.log("Đã tạo một địa chỉ tạm cho", note.size, "byte.");
  // Chưa gắn noteURL cho consumer nào.
  // Không ghi noteURL vào cơ sở dữ liệu hoặc gửi cho người khác.
} finally {
  URL.revokeObjectURL(noteURL);
}
```

Không chép vị trí của `finally` này quanh một lần gán `img.src` rồi cho rằng ảnh chắc chắn đã đọc xong. Trong ví dụ trên không có consumer bất đồng bộ. Khi có consumer, vòng đời của consumer mới là dữ kiện quyết định.

### 2.2. Phần tử ảnh là nơi đang dùng tham chiếu

Một component có thể giữ đồng thời:

| Thành phần | Vai trò trong bài | Khi component không cần nó nữa |
| --- | --- | --- |
| `Blob` PNG | Byte ảnh cố định | Không giữ thêm tham chiếu không cần thiết |
| Chuỗi URL được tạo | Địa chỉ cho phần tử ảnh | Thu hồi bằng đúng chuỗi đã nhận |
| `<img>` | Consumer và nguồn sự kiện | Gỡ listener, bỏ `src`, gỡ khỏi vùng xem |
| Bản ghi owner | Gắn URL, ảnh và callback vào cùng lượt | Đánh dấu đã kết thúc và không cho callback cũ commit |

Nếu chỉ gán biến URL thành `null`, code của bạn mất tên để thu hồi nhưng ánh xạ không vì thế mà được thu hồi. Nếu chỉ xóa `<img>`, phần DOM có thể hết consumer trong ứng dụng nhưng vẫn thiếu bước trả địa chỉ. Đây là hai lỗi khác nhau trong thiết kế của component.

Mỗi lần gọi tạo có thể sinh một URL riêng, kể cả khi truyền cùng một `Blob`. Đừng dựa vào việc Blob giống nhau để suy rằng chỉ cần thu hồi chuỗi mới nhất. [MDN, createObjectURL](https://developer.mozilla.org/en-US/docs/Web/API/URL/createObjectURL_static) mô tả API này và giới hạn môi trường; bộ quản lý bên dưới chủ động tránh tạo thêm địa chỉ khi chỉ cần đổi trạng thái hiển thị.

### 2.3. Thu hồi không phải lệnh xóa dữ liệu ở mọi nơi

Thu hồi ngăn các lần tra cứu mới qua ánh xạ đã bị bỏ. Nó không sửa byte của `Blob`, không xóa tệp gốc và không hứa lập tức xóa bản ảnh đã giải mã khỏi bộ nhớ. Các thao tác đọc đã bắt đầu trước thu hồi không được diễn giải như một cơ chế hủy đồng bộ. [File API, thuật toán thu hồi](https://w3c.github.io/FileAPI/#dfn-revokeObjectURL) là nguồn đối chiếu cho ranh giới này.

Do đó, bài không lấy việc ảnh vẫn đang vẽ trên màn hình sau thu hồi để kết luận URL còn hợp lệ; cũng không lấy việc bộ đếm của ứng dụng về 0 để tuyên bố trình duyệt đã trả ngay một số byte RAM cụ thể.

## 3. Chọn thời điểm thu hồi bằng quyền sử dụng

### 3.1. Không có một mốc thời gian cố định cho mọi consumer

“Sau 100 ms”, “sau một lần `setTimeout`” hoặc “ngay sau gán `src`” không phải hợp đồng đọc dữ liệu. Máy chậm, lịch tác vụ, kiểu consumer và thao tác người dùng đều có thể khác nhau. Bài không đặt timer để đoán.

Với ảnh tương tác còn nằm trên trang, bài giữ URL tới khi ảnh bị thay, bị xóa hoặc component kết thúc. `load` chỉ chuyển nhãn từ đang chờ sang đã tải; nó không thu hồi URL. Chính sách đó còn giữ khả năng người dùng thao tác với ảnh trong lúc ảnh vẫn hiện. Hướng dẫn về vòng đời trên [MDN, blob URLs](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Schemes/blob#memory_management) cũng lưu ý không thu hồi quá sớm khi tài nguyên vẫn cần cho tương tác.

Đó là chính sách của bàn xem này, không phải lời khẳng định mọi ứng dụng phải giữ mọi object URL đến khi người dùng đóng trang. Một tác vụ xử lý kín, không còn consumer sau khi hoàn tất, có thể trả URL sớm hơn. Hãy nêu ai dùng nó trước khi chọn điểm trả.

### 3.2. Một owner cho một địa chỉ

Trong bài:

1. Vùng xem có nhiều nhất một ảnh hiện tại.
2. Bản ghi của ảnh hiện tại sở hữu đúng một URL.
3. Mỗi thay đổi hợp lệ kết thúc owner cũ trước khi tạo owner mới.
4. Callback chỉ được cập nhật UI khi bản ghi của nó vẫn là bản ghi hiện tại.
5. `clear()` có thể gọi lại; `dispose()` là trạng thái cuối cùng.

Bài cố ý chọn chính sách **xóa trước rồi tạo mới**. Khi một mẫu hợp lệ được yêu cầu, ảnh cũ bị tháo và URL cũ được thu hồi. Nếu bước tạo mới thất bại, vùng xem để trống với thông báo lỗi, không âm thầm giữ ảnh cũ và gọi nó là mẫu mới.

Dữ liệu đầu vào không hợp lệ bị từ chối **trước** khi kết thúc owner đang có. Nhờ vậy, lỗi lập trình như truyền `null` vào controller không làm biến mất một ảnh đang dùng được. Phân biệt hai nhánh này giúp kiểm thử có kết quả rõ.

### 3.3. Sơ đồ quyền sở hữu và các nhánh kết thúc

```mermaid
flowchart TD
  A["Yêu cầu show một mẫu"] --> B{"Component đã disposed?"}
  B -->|Có| C["Trả false; không cấp URL"]
  B -->|Chưa| D{"Mẫu đúng hợp đồng?"}
  D -->|Không| E["TypeError; giữ owner hiện tại"]
  D -->|Đúng| F["Bỏ quyền callback của owner cũ"]
  F --> G["Gỡ listener và consumer cũ; revoke URL cũ"]
  G --> H["Tạo ảnh và object URL mới"]
  H -->|Thành công| I["Gắn record hiện tại và src; loading"]
  H -->|Ném lỗi| J["Dọn owner mới nếu đã có; error và vùng trống"]
  I --> K{"Sự kiện thuộc owner hiện tại?"}
  K -->|Không| L["Bỏ qua callback cũ"]
  K -->|load đúng owner| M["ready; tiếp tục giữ URL"]
  K -->|error đúng owner| N["Bỏ quyền; tháo consumer; revoke; error"]
  I --> O["Người dùng clear hoặc dispose"]
  M --> O
  M -->|show mẫu khác| A
  O --> P["Bỏ quyền; tháo consumer; revoke đúng một lần"]
  P --> Q{"Thao tác nào?"}
  Q -->|clear| R["idle; có thể nhận mẫu mới"]
  Q -->|dispose| S["disposed; trạng thái cuối"]
```

Sơ đồ mô tả quyết định ở tầng ứng dụng, không mô tả lịch giải mã ảnh của engine. Nhánh `load` giữ URL vì ảnh còn dùng được; cả lỗi ảnh và thao tác kết thúc đều đi qua việc bỏ quyền trước khi trả địa chỉ. Sau `loading`, một yêu cầu `show` mới cũng quay về đầu luồng giống như từ `ready`.

### 3.4. Hai consumer cần một hợp đồng khác

Nếu ảnh nhỏ và ảnh phóng to cùng dùng một URL, chủ sở hữu không thể thu hồi chỉ vì ảnh nhỏ bị tháo. Có hai lựa chọn thiết kế:

- Mỗi consumer có URL riêng và tự trả URL của mình.
- Một owner chung giữ URL đến khi mọi consumer đã trả quyền sử dụng.

Ví dụ hoàn chỉnh không triển khai đếm tham chiếu để tránh che chủ đề chính. Không tái sử dụng `retire()` của demo cho một URL đã cho nhiều component mượn mà chưa bổ sung hợp đồng chung.

## 4. Chốt dữ kiện và kết quả của phòng thử

### 4.1. Dữ liệu hữu hạn

Hai mẫu là ảnh PNG raster 2 × 2 pixel, mỗi mẫu 75 byte. Một mẫu xanh, một mẫu cam. Chúng được dựng từ chuỗi cố định có sẵn trong code, không phải ảnh lấy từ mạng hoặc tệp người dùng.

Controller chỉ nhận Blob cùng realm của trang, MIME `image/png`, kích thước từ 1 đến 1.024 byte và nhãn ngắn. Giới hạn này là hợp đồng của bài. `type` không chứng minh byte bất kỳ là PNG an toàn; byte của demo đáng tin vì chúng được cố định tại chỗ. Không mở rộng hợp đồng thành một bộ kiểm tra tệp chung chỉ bằng cách so `blob.type`.

### 4.2. Các trạng thái cần phân biệt

| Trạng thái | Điều ứng dụng biết | URL do controller giữ |
| --- | --- | --- |
| `idle` | Chưa có ảnh hoặc người dùng đã xóa | 0 |
| `loading` | Đã tạo URL, chưa nhận kết quả tải ảnh hiện tại | 1 |
| `ready` | Ảnh hiện tại đã phát `load` | 1 |
| `error` | Tạo/gắn URL lỗi hoặc ảnh hiện tại phát `error` | 0 |
| `disposed` | Component đã kết thúc, không nhận mẫu mới | 0 |

Nhãn `ready` không được tạo ngay khi nhận được chuỗi URL. Theo [HTML Standard, phần tử img](https://html.spec.whatwg.org/multipage/embedded-content.html#the-img-element), phần tử có quy trình tải tài nguyên riêng; demo dựa vào sự kiện của phần tử để cập nhật nhãn chứ không đoán bằng độ dài chuỗi URL.

### 4.3. Bộ đếm thuộc về ứng dụng

- `created`: số lần cổng URL trả thành công một chuỗi cho controller.
- `revoked`: số lần controller đã trả chuỗi của một owner còn sống.
- `live`: số owner URL hiện tại, chỉ có thể là 0 hoặc 1.
- `noticeErrors`: số lần callback trình bày ném lỗi, không gộp thành lỗi ảnh.

Bất biến cơ bản của demo là `created - revoked === live`. Đây là kiểm kê quyền sở hữu do code quản lý, không phải phép đo bộ nhớ hay số bản giải mã trong trình duyệt.

## 5. Ví dụ hoàn chỉnh: bàn xem ảnh có điểm kết thúc rõ

Lưu nguyên khối sau thành một tệp HTML mới và mở trong trình duyệt có `Blob`, `URL.createObjectURL` và `URL.revokeObjectURL`. Không cần cài gói hoặc bật Internet. Trang không có ô chọn tệp, URL nhập vào hoặc thao tác gửi dữ liệu.

Hai ảnh nhỏ được phóng bằng CSS nên bạn quan sát được màu. Nút Tự kiểm logic chạy một thế giới giả độc lập, không thay ảnh native đang hiện. Nút Kết thúc là thao tác cuối cùng của controller đang hiển thị; tải lại bản HTML nếu muốn bắt đầu một component mới.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; img-src blob:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
  <title>Bàn xem ảnh và quyền sở hữu object URL</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 58rem;
      margin: 2rem auto; padding: 0 1rem; }
    button { font: inherit; padding: .45rem .75rem; margin: .25rem; }
    button:focus-visible { outline: .2rem solid #7a3e00; outline-offset: .15rem; }
    #preview { min-height: 10rem; border: 2px solid #777; padding: 1rem;
      display: grid; place-items: center; }
    #preview img { width: 8rem; height: 8rem; image-rendering: pixelated; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eee;
      color: #111; padding: 1rem; }
    .help { max-width: 48rem; }
  </style>
</head>
<body>
  <h1>Bàn xem ảnh ngoại tuyến</h1>
  <p class="help">Hai PNG nhỏ được nhúng sẵn. Không có chọn tệp hoặc tải lên.
    Ảnh còn hiện thì URL còn được giữ. Xóa, thay hoặc kết thúc mới trả URL.</p>
  <div aria-label="Điều khiển bàn xem">
    <button id="blue" type="button">Mẫu xanh</button>
    <button id="orange" type="button">Mẫu cam</button>
    <button id="clear" type="button">Xóa ảnh</button>
    <button id="dispose" type="button">Kết thúc component</button>
    <button id="checks" type="button">Tự kiểm logic độc lập</button>
  </div>
  <p id="status" role="status" aria-live="polite">Đang khởi tạo.</p>
  <div id="preview" aria-label="Vùng ảnh xem trước"></div>
  <h2>Kiểm kê owner, không phải số đo RAM</h2>
  <pre id="report"></pre>
  <h2>Kết quả tự kiểm</h2>
  <pre id="testReport">Chưa chạy.</pre>
<script>
"use strict";

const PNG_BYTES = Object.freeze({
  blue: "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEklEQVR4nGOQjFkvGbOeAUIBAB2mBJGGqKUWAAAAAElFTkSuQmCC",
  orange: "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEklEQVR4nGN4Xqf8vE6ZAUIBAC3+BiGh/qRpAAAAAElFTkSuQmCC"
});

function makeSample(key) {
  if (key !== "blue" && key !== "orange") {
    throw new TypeError("Mã mẫu không thuộc bộ dữ kiện.");
  }
  const bytes = Uint8Array.from(atob(PNG_BYTES[key]), ch => ch.charCodeAt(0));
  return Object.freeze({
    blob: new Blob([bytes], { type: "image/png" }),
    label: key === "blue" ? "Ô màu xanh tự tạo, 2 nhân 2 pixel" :
      "Ô màu cam tự tạo, 2 nhân 2 pixel"
  });
}

function validateSample(sample) {
  if (!sample || !(sample.blob instanceof Blob) ||
      sample.blob.type !== "image/png" ||
      sample.blob.size < 1 || sample.blob.size > 1024 ||
      typeof sample.label !== "string" ||
      sample.label.length < 1 || sample.label.length > 80) {
    throw new TypeError("Mẫu phải là PNG nhỏ và nhãn đúng hợp đồng.");
  }
}

function createPreviewController({ host, makeImage, urls, onState = () => {} }) {
  let current = null;
  let phase = "idle";
  let label = "";
  let message = "Chưa có ảnh.";
  let disposed = false;
  let serial = 0;
  let created = 0;
  let revoked = 0;
  let noticeErrors = 0;

  function snapshot() {
    return Object.freeze({
      phase, label, message, disposed, created, revoked,
      live: current === null ? 0 : 1,
      serial, noticeErrors
    });
  }

  function publish() {
    // Hook của UI chỉ trình bày; không được làm thay đổi vòng đời controller.
    // Lỗi trình bày không biến một ảnh đang dùng thành tài nguyên vô chủ.
    try { onState(snapshot()); }
    catch { noticeErrors += 1; }
  }

  function retire(record) {
    if (record === null || record.retired) return;
    record.retired = true;
    record.image.removeEventListener("load", record.loaded);
    record.image.removeEventListener("error", record.failed);
    record.image.removeAttribute("src");
    record.image.remove();
    // Cổng dùng trong bài phải thu hồi không ném lỗi cho chuỗi nó đã cấp.
    urls.revokeObjectURL(record.url);
    revoked += 1;
  }

  function owns(record) {
    return !disposed && current === record && !record.retired;
  }

  function show(sample) {
    if (disposed) return false;
    // Lỗi hợp đồng không kết thúc ảnh hiện tại.
    validateSample(sample);
    serial += 1;

    const previous = current;
    current = null;                 // Thu hồi quyền callback trước khi tháo.
    retire(previous);
    host.replaceChildren();
    phase = "loading";
    label = sample.label;
    message = "Đang chờ ảnh hiện tại tải.";

    try {
      const image = makeImage();
      const url = urls.createObjectURL(sample.blob);
      created += 1;
      const record = {
        image, url, retired: false,
        loaded: null, failed: null
      };
      record.loaded = () => {
        if (!owns(record)) return;
        phase = "ready";
        message = "Ảnh hiện tại đã phát load; URL vẫn được giữ.";
        publish();
      };
      record.failed = () => {
        if (!owns(record)) return;
        current = null;
        retire(record);
        host.replaceChildren();
        phase = "error";
        message = "Ảnh hiện tại không tải được; đã trả URL của nó.";
        publish();
      };
      current = record;
      image.alt = sample.label;
      image.addEventListener("load", record.loaded);
      image.addEventListener("error", record.failed);
      host.replaceChildren(image);
      image.src = url;
    } catch {
      const failed = current;
      current = null;
      retire(failed);
      host.replaceChildren();
      phase = "error";
      message = "Không tạo hoặc gắn được ảnh mới; vùng xem để trống.";
    }
    publish();
    return phase === "loading" || phase === "ready";
  }

  function clear() {
    if (disposed) return false;
    serial += 1;
    const previous = current;
    current = null;
    retire(previous);
    host.replaceChildren();
    phase = "idle";
    label = "";
    message = "Đã xóa ảnh và trả URL do bàn xem sở hữu.";
    publish();
    return true;
  }

  function dispose() {
    if (disposed) return false;
    disposed = true;
    serial += 1;
    const previous = current;
    current = null;
    retire(previous);
    host.replaceChildren();
    phase = "disposed";
    label = "";
    message = "Component đã kết thúc; không tạo thêm URL.";
    publish();
    return true;
  }

  publish();
  return Object.freeze({ show, clear, dispose, snapshot });
}

function createFakeWorld({ throwNotice = false } = {}) {
  // Chỉ là mô hình kiểm kê. Không phải trình giải mã hay blob URL store gốc.
  const alive = new Map();
  const allImages = [];
  const trace = [];
  let next = 0;
  let failCreate = false;
  const host = {
    children: [],
    replaceChildren(...nodes) {
      this.children = nodes;
      trace.push(nodes.length === 0 ? "host:empty" : "host:attach");
    }
  };
  function makeImage() {
    const handlers = new Map();
    const image = {
      alt: "", source: null,
      addEventListener(type, fn) { handlers.set(type, fn); },
      removeEventListener(type, fn) {
        if (handlers.get(type) === fn) handlers.delete(type);
      },
      removeAttribute(name) {
        if (name === "src") { this.source = null; trace.push("image:no-src"); }
      },
      remove() {
        host.children = host.children.filter(node => node !== this);
        trace.push("image:remove");
      },
      set src(value) { this.source = value; trace.push("image:src"); },
      get src() { return this.source; },
      fire(type) { handlers.get(type)?.(); },
      saved(type) { return handlers.get(type); },
      listenerCount() { return handlers.size; }
    };
    allImages.push(image);
    return image;
  }
  const urls = {
    createObjectURL(blob) {
      if (failCreate) { failCreate = false; throw new Error("Lỗi tạo giả."); }
      const url = "mock-object:" + (++next);
      alive.set(url, blob);
      trace.push("url:create");
      return url;
    },
    revokeObjectURL(url) {
      if (!alive.has(url)) throw new Error("Trả lặp hoặc trả nhầm trong mô hình.");
      alive.delete(url);
      trace.push("url:revoke");
    }
  };
  const controller = createPreviewController({
    host, makeImage, urls,
    onState() { if (throwNotice) throw new Error("Lỗi UI giả."); }
  });
  return {
    controller, host, alive, allImages, trace,
    failNextCreate() { failCreate = true; }
  };
}

function runOwnershipChecks() {
  let passed = 0;
  function check(value, name) {
    if (!value) throw new Error("Không đạt: " + name);
    passed += 1;
  }
  function balanced(world) {
    const s = world.controller.snapshot();
    return s.created - s.revoked === s.live && s.live === world.alive.size;
  }
  const w = createFakeWorld();
  const c = w.controller;
  check(c.snapshot().phase === "idle", "ban đầu idle");
  check(balanced(w), "ban đầu cân bằng");
  check(c.show(makeSample("blue")), "nhận mẫu xanh");
  check(c.snapshot().phase === "loading", "tạo URL chưa phải load");
  check(w.alive.size === 1 && balanced(w), "một owner sống");
  const first = w.allImages[0];
  const oldLoad = first.saved("load");
  const oldError = first.saved("error");
  first.fire("load");
  check(c.snapshot().phase === "ready", "load đúng owner");
  check(w.alive.size === 1, "load không trả URL đang dùng");
  let invalid = false;
  try { c.show(null); } catch (error) { invalid = error.name === "TypeError"; }
  check(invalid, "từ chối dữ liệu sai");
  check(w.host.children[0] === first && w.alive.size === 1,
    "dữ liệu sai không thay ảnh cũ");
  c.show(makeSample("orange"));
  const second = w.allImages[1];
  check(first.listenerCount() === 0 && first.src === null,
    "gỡ listener và src cũ");
  check(w.host.children[0] === second, "DOM thuộc ảnh mới");
  check(c.snapshot().created === 2 && c.snapshot().revoked === 1 && balanced(w),
    "thay ảnh trả owner cũ");
  oldLoad();
  oldError();
  check(c.snapshot().phase === "loading" && w.alive.size === 1,
    "callback cũ không commit hoặc trả URL mới");
  second.fire("error");
  check(c.snapshot().phase === "error" && balanced(w), "lỗi ảnh trả đúng URL");
  check(w.host.children.length === 0, "lỗi ảnh để vùng xem trống");
  c.clear();
  c.clear();
  check(c.snapshot().phase === "idle" && c.snapshot().revoked === 2,
    "xóa lặp không trả lặp");
  c.show(makeSample("blue"));
  const third = w.allImages[2];
  const afterDispose = third.saved("load");
  check(c.dispose(), "kết thúc lần đầu");
  check(!c.dispose() && !c.clear(), "kết thúc là terminal");
  check(!c.show(makeSample("orange")), "không tạo sau kết thúc");
  afterDispose();
  check(c.snapshot().phase === "disposed" && balanced(w),
    "callback muộn không mở lại component");
  check(c.snapshot().created === 3 && c.snapshot().revoked === 3,
    "mọi URL của lượt đã kết thúc đều được trả");

  const f = createFakeWorld();
  f.controller.show(makeSample("blue"));
  f.failNextCreate();
  check(!f.controller.show(makeSample("orange")), "mô phỏng lỗi tạo mới");
  check(f.controller.snapshot().phase === "error" && f.alive.size === 0,
    "lỗi tạo không giữ ảnh cũ tráo nhãn");
  check(balanced(f), "lỗi tạo vẫn cân bằng");
  f.controller.clear();
  check(f.controller.show(makeSample("blue")), "thử lại do người dùng yêu cầu");
  f.controller.dispose();
  check(balanced(f) && f.alive.size === 0, "thu hồi sau phục hồi");

  const o = createFakeWorld({ throwNotice: true });
  o.controller.show(makeSample("blue"));
  check(o.controller.snapshot().live === 1 && o.controller.snapshot().noticeErrors > 0,
    "lỗi thông báo không làm mất owner");
  o.controller.dispose();
  check(balanced(o) && o.alive.size === 0, "lỗi thông báo không cản cleanup");

  const events = w.trace;
  const firstRevoke = events.indexOf("url:revoke");
  check(firstRevoke > events.indexOf("image:no-src") &&
    firstRevoke > events.indexOf("image:remove"), "tháo consumer trước revoke");
  return { passed, evidence: "mô hình owner và phần tử giả; không phải browser" };
}

const byId = id => document.getElementById(id);
const blueButton = byId("blue");
const orangeButton = byId("orange");
const clearButton = byId("clear");
const disposeButton = byId("dispose");
const status = byId("status");
const report = byId("report");
const testReport = byId("testReport");

const controller = createPreviewController({
  host: byId("preview"),
  makeImage: () => document.createElement("img"),
  urls: {
    createObjectURL: blob => URL.createObjectURL(blob),
    revokeObjectURL: url => URL.revokeObjectURL(url)
  },
  onState(state) {
    status.textContent = state.message;
    report.textContent = JSON.stringify(state, null, 2);
    blueButton.disabled = state.disposed;
    orangeButton.disabled = state.disposed;
    clearButton.disabled = state.disposed;
    disposeButton.disabled = state.disposed;
  }
});

blueButton.addEventListener("click", () => controller.show(makeSample("blue")));
orangeButton.addEventListener("click", () => controller.show(makeSample("orange")));
clearButton.addEventListener("click", () => controller.clear());
disposeButton.addEventListener("click", () => controller.dispose());
byId("checks").addEventListener("click", () => {
  try { testReport.textContent = JSON.stringify(runOwnershipChecks(), null, 2); }
  catch (error) { testReport.textContent = "Tự kiểm không đạt: " + error.message; }
});
</script>
</body>
</html>
```

### 5.1. Vì sao listener được tạo theo bản ghi?

Callback `loaded` không tra một biến chuỗi chung rồi sửa bất kỳ ảnh nào đang hiện. Nó giữ chính `record` đã tạo cùng nó. `owns(record)` yêu cầu bản ghi ấy vẫn hiện tại, chưa retired và component chưa disposed.

Trong thao tác thay ảnh, code đặt `current = null` trước `retire(previous)`. Từ thời điểm đó, callback cũ mất quyền. Gỡ listener là cleanup; kiểm tra identity là ranh giới commit. Hai việc bổ sung nhau. Bộ kiểm giữ bản sao callback cũ rồi gọi trực tiếp để ép một tình huống công việc cũ còn giữ closure. Đây là phép thử phòng vệ của controller, không phải mô phỏng chính xác cách DOM phát sự kiện sau khi listener đã bị gỡ.

Trong [DOM Standard, quy trình gọi event listener](https://dom.spec.whatwg.org/#concept-event-listener-invoke), listener đã bị đánh dấu removed bị bỏ qua; vì vậy không suy rằng gỡ listener vẫn bắt buộc nhận một sự kiện native đang chờ. Một nơi khác vẫn có thể giữ và gọi hàm JavaScript của lượt cũ, nên bài xây thêm bất biến ở tầng ứng dụng: dù callback cũ còn được gọi trực tiếp, nó không thay đổi owner mới.

### 5.2. Vì sao không thu hồi trong load?

Khi `ready`, ảnh vẫn là consumer đang có trên trang. Chính sách của bàn xem giữ URL cho tới thay/xóa/kết thúc. Bộ kiểm xác nhận sau `load`, `live` vẫn là 1. Nó không coi việc giữ một tài nguyên đang dùng là rò rỉ.

Ngược lại, `error` kết thúc ảnh hiện tại và trả URL. Trang không giữ một ảnh lỗi có quyền mở lại tài nguyên. Nếu sản phẩm muốn cho tải lại, hãy tạo một thao tác mới có owner mới, không âm thầm phục sinh bản ghi đã retired.

### 5.3. Vì sao removeAttribute thay vì src rỗng?

Code muốn bỏ consumer khỏi tài nguyên, không muốn đặt một giá trị địa chỉ rỗng rồi phụ thuộc cách nền tảng xử lý nó. Nó gỡ listener, bỏ thuộc tính, gỡ phần tử và trả URL đúng chuỗi. Thứ tự này còn làm nhật ký mô hình dễ đối chiếu.

Không khẳng định rằng mọi trình duyệt giải phóng decoded pixels ngay tại dòng `remove()`. Quy tắc của bài là trả quyền sở hữu ở tầng ứng dụng; bộ nhớ bên trong engine là một lớp khác cần công cụ và phép đo riêng.

### 5.4. Vì sao publish có ranh giới lỗi riêng?

Nếu hook trình bày ném lỗi sau khi tạo URL, không được coi đó là lý do quên URL hoặc tự động tạo lại ảnh. `publish()` ghi nhận `noticeErrors`; quyền sở hữu vẫn nằm trong controller và `clear`/`dispose` vẫn trả tài nguyên.

Hook trong demo chỉ cập nhật văn bản và trạng thái nút. Nó không được gọi ngược `show`, `clear` hoặc `dispose` bên trong chính thông báo. Nếu một ứng dụng cần cơ chế quan sát có tái nhập, hãy thiết kế hàng đợi/transaction riêng thay vì thêm callback tùy ý vào hợp đồng nhỏ này.

### 5.5. Vì sao không in chuỗi URL vào báo cáo?

Bài cần biết số owner và trạng thái, không cần sao chép địa chỉ tạm. Báo cáo không đưa URL vào log, clipboard hoặc liên kết chia sẻ. Điều này giảm nhầm lẫn rằng địa chỉ có thể dùng như một ID nội dung bền vững.

Một ID nghiệp vụ như `cover-blue` có thể được lưu trong cấu hình. Chuỗi object URL phải được tạo lại từ dữ liệu khi một owner mới thực sự cần nó. Không lưu nó để chờ mở lại ở một phiên trang khác.

## 6. Hành trình thao tác có kết quả đối chiếu

Mỗi hành trình bắt đầu từ một bản HTML mới. Các số dưới đây là số thao tác owner, không phải dự đoán thời gian tải ảnh. Nếu trình duyệt thực phát `error`, ghi lại lỗi quan sát được, không sửa báo cáo để ép khớp nhánh thành công.

### 6.1. Xem một ảnh rồi xóa

1. Bấm Mẫu xanh.
2. Ngay sau tạo, có thể thấy `loading`; sau `load` sẽ là `ready`.
3. Ở `ready`, `created = 1`, `revoked = 0`, `live = 1`.
4. Bấm Xóa ảnh: vùng xem trống, `idle`, `created = 1`, `revoked = 1`, `live = 0`.
5. Bấm Xóa ảnh lần nữa: số revoked vẫn là 1.

Mốc quan trọng là **load không trả URL đang dùng** và **xóa lặp không trả hai lần**. Không cần bấm thật nhanh để kiểm tra hai bất biến này; bộ logic giả có các ca xác định riêng.

### 6.2. Thay ảnh nhiều lần

Bấm Xanh → Cam → Xanh, chờ trạng thái cuối. Khi mọi ảnh được tạo và ảnh cuối tải thành công:

| Sau thao tác | created | revoked | live |
| --- | ---: | ---: | ---: |
| Xanh | 1 | 0 | 1 |
| Cam | 2 | 1 | 1 |
| Xanh | 3 | 2 | 1 |
| Xóa | 3 | 3 | 0 |

Bộ quản lý kết thúc owner trước khi tạo owner mới nên live không vượt 1 theo hợp đồng đồng bộ này. Đây là điểm khác với chiến lược staging hai ảnh rồi hoán đổi, vốn có thể chủ động giữ hai URL trong một đoạn chuyển tiếp. Không so sánh hai chiến lược chỉ bằng một con số mà bỏ qua chính sách UI.

### 6.3. Kết thúc khi ảnh còn chờ

1. Bấm Mẫu cam rồi Kết thúc component.
2. Kết quả cuối phải là `disposed`, live bằng 0, các nút thay/xóa/kết thúc bị khóa.
3. Callback ảnh cũ không được đổi trạng thái thành `ready` sau đó.
4. Nút Tự kiểm logic vẫn chạy được vì nó tạo các controller giả độc lập; nó không mở lại controller đã kết thúc.

Nếu component được mount lại trong sản phẩm, đó là một instance mới. Không biến `dispose` thành `clear` bằng cách tự đặt lại cờ disposed ở một nơi bất kỳ.

### 6.4. Lỗi tạo mới sau một ảnh đang dùng

Ca này được điều khiển bằng cổng giả, không cố ép trình duyệt thật thiếu bộ nhớ. `failNextCreate()` làm lần tạo kế tiếp ném lỗi nhỏ đã biết.

Bộ kiểm trước hết tạo Xanh, sau đó yêu cầu Cam trong ca lỗi. Chính sách xóa-trước-tạo-mới dẫn đến vùng xem trống, error, live bằng 0. Nếu muốn giữ ảnh cũ trong khi thử tạo ảnh mới, phải đổi cả chính sách và ma trận mong đợi, không chỉ bỏ một dòng revoke.

### 6.5. Callback cũ không phải tín hiệu của ảnh mới

Bộ kiểm lưu `oldLoad` và `oldError` của ảnh Xanh, chuyển sang Cam, sau đó gọi hai hàm cũ. Trạng thái Cam vẫn loading và URL Cam vẫn sống.

Đây là kiểm tra identity của owner. Nó không tái hiện bộ tải ảnh, không thực hiện request và không chứng minh quy tắc event loop của một browser engine. Cách gọi trực tiếp được dùng để ép một tình huống muộn mà không phụ thuộc tốc độ máy.

## 7. Tích hợp vào component và vòng đời trang

### 7.1. Tạo ở nơi có thể trả

Đừng gọi tạo URL trong một hàm render chạy lại nhiều lần mà không có owner bền vững. Một render có thể bị thay trước khi consumer được gắn, hoặc có thể lặp với cùng Blob. Thay vào đó, đặt việc cấp và trả trong một đối tượng/component có `show`, `clear`, `dispose` rõ ràng như demo.

Cần phân biệt:

- **Đổi dữ liệu:** kết thúc URL cũ và tạo owner cho dữ liệu mới.
- **Đổi nhãn trạng thái:** không cần tạo URL mới.
- **Ẩn tạm:** chính sách sản phẩm quyết định giữ hay trả; phải ghi rõ.
- **Unmount/kết thúc:** owner không còn consumer, cần cleanup của chính nó.

Nếu một framework có effect/cleanup, hãy ánh xạ các mốc này vào lifecycle thật của framework. Bài không nhận rằng một đoạn pseudocode effect chung sẽ đúng trong mọi chế độ render, chuyển trang hoặc cache component.

### 7.2. Đừng chờ đóng toàn bộ document trong ứng dụng sống lâu

Một SPA có thể thay nhiều màn hình mà document vẫn tồn tại. Vì vậy, cleanup của preview phải theo vòng đời preview, không chỉ vòng đời tab. Nền tảng có quy tắc dọn tài nguyên khi môi trường tạo kết thúc, nhưng đó không thay thế một điểm trả rõ cho component đang bị tháo trong document còn sống.

Ví dụ hoàn chỉnh có nút kết thúc để bạn quan sát mốc này. Nó không tự gắn handler `unload` hoặc dùng timer định kỳ để dọn URL mồ côi. Một thư viện preview nên cung cấp hàm hủy cho chủ sở hữu gọi, thay vì giấu một danh sách URL toàn cục không ai chịu trách nhiệm.

### 7.3. Nếu pagehide được dùng làm mốc dọn

Bạn có thể chọn xóa preview khi trang rời trạng thái hoạt động, nhưng khi trang được khôi phục phải có chính sách dựng lại từ dữ liệu hoặc yêu cầu người dùng xem lại. Không giữ `src` cũ trỏ vào URL đã thu hồi rồi chỉ đổi nhãn thành sẵn sàng.

Bài không thử bfcache hoặc vòng đời thật của trình duyệt. Khi tích hợp, tách ba câu hỏi: component còn mounted không, trang có được khôi phục không và dữ liệu để tạo ảnh còn được giữ không. Một tín hiệu duy nhất không tự trả lời cả ba.

### 7.4. Mượn URL từ bên ngoài

Chỉ revoke địa chỉ do owner của bạn chịu trách nhiệm. Nếu một thư viện trả một URL kèm hợp đồng “chỉ mượn”, consumer không được tự thu hồi khi xóa phần tử của mình. Cần gọi hàm release của thư viện hoặc trả quyền theo hợp đồng đã thống nhất.

Ngược lại, nếu API của bạn tự cấp một URL cho caller, đừng bắt caller đoán liệu URL đó có dùng chung với caller khác. Trả một handle như `{ url, release }` sẽ diễn tả trách nhiệm rõ hơn một chuỗi trần. `release` phải được thiết kế để gọi lặp an toàn nếu nhiều nhánh finally cùng đi tới nó.

## Lỗi thường gặp và cách sửa

### Lỗi 1. URL còn trong ứng dụng sau khi ảnh đã bị thay

Biểu hiện: số created tăng mỗi lần chọn mẫu, revoked không tăng. Nguyên nhân: code chỉ gán `img.src` mới mà không giữ chuỗi cũ. Cách sửa: giữ URL trong record riêng và gọi `retire(previous)` khi thay ảnh; kiểm kê các lần cấp/trả theo owner, không chỉ nhìn số phần tử img còn trong DOM.

Trong demo, chuỗi cũ ở `record.url`, không ở một biến đã bị ghi đè. `retire(previous)` trả đúng chuỗi đó.

### Lỗi 2. Thu hồi ảnh mới bằng biến URL chung

Biểu hiện: ảnh Cam bị lỗi sau callback của Xanh. Nguyên nhân: handler Xanh đọc biến `currentURL` đã được thay thành URL Cam. Hướng sửa: callback giữ record của chính lượt và kiểm tra owner trước khi commit; cleanup nhận record cần kết thúc, không tự tìm “URL mới nhất”.

### Lỗi 3. Cho rằng load là hết mọi nhu cầu

Biểu hiện: ảnh nhìn thấy nhưng thao tác tương tác sau đó không như mong đợi. Nguyên nhân: thu hồi ngay trên load dù ảnh còn được người dùng sử dụng. Hướng sửa của bàn xem là giữ URL cho tới thay/xóa/kết thúc; kiểm thử trình duyệt các tương tác mà sản phẩm hứa hỗ trợ.

Không khẳng định nguyên nhân của mọi ảnh lỗi chỉ là revoke sớm. MIME, byte, chính sách trang và quy trình tải ảnh còn là những lớp cần khoanh vùng khác.

### Lỗi 4. Thu hồi nhưng vẫn giữ Blob trong một kho khác

Biểu hiện: đã trả URL nhưng số liệu bộ nhớ không giảm như dự đoán. Nguyên nhân có thể là ứng dụng vẫn giữ Blob hoặc ảnh đã giải mã ở nơi khác; cũng có thể do lịch thu gom của runtime. Hướng sửa: vẽ toàn bộ chủ sở hữu dữ liệu, kiểm tra bằng công cụ phù hợp và tránh hứa một thời điểm trả RAM từ mỗi lần gọi revoke.

Bộ đếm demo không được đổi tên thành “RAM được trả”. Nó chỉ kiểm tra các lệnh và record do demo quản lý.

### Lỗi 5. Dùng type để khẳng định nội dung bất kỳ an toàn

Biểu hiện: chấp nhận mọi Blob có type image/png rồi mô tả đó là xác minh byte. Nguyên nhân: lẫn metadata với kiểm tra nội dung. Cách sửa: chỉ dùng type và size như guard của fixture; dữ liệu ảnh của bài đã được tác giả cố định. Mở một bộ xem tệp tổng quát là nhiệm vụ khác, cần chính sách định dạng, nguồn và môi trường hiển thị riêng.

Không thêm một “mẫu lỗi” là nội dung chủ động để thử cơ chế nhúng. Các ca lỗi của bài là null, quá giới hạn nhỏ hoặc cổng tạo giả ném lỗi, đủ để kiểm tra hợp đồng đang học.

### Lỗi 6. Dùng URL tạm như ID bền vững

Biểu hiện: lưu chuỗi vào cấu hình rồi ngày sau không mở được ảnh. Nguyên nhân: dùng tham chiếu runtime làm định danh dữ liệu. Hướng sửa: lưu dữ liệu hoặc ID nội dung theo cơ chế của sản phẩm; khi hiển thị thì tạo URL mới trong môi trường hiện tại và chịu trách nhiệm trả nó.

### Lỗi 7. Bỏ qua lỗi trình bày

Biểu hiện: một lần stringify hoặc render lỗi dẫn đến owner không được dọn. Nguyên nhân: đặt cleanup sau một lệnh UI có thể ném lỗi mà không có ranh giới. Hướng sửa: tách quản lý tài nguyên khỏi hook trình bày; kết thúc owner không phụ thuộc vào việc thông báo thành công.

Demo ghi `noticeErrors` để lỗi hook không bị gọi nhầm là lỗi giải mã PNG. Khi dùng code thật, chính sách báo lỗi UI nên được nối vào chẩn đoán an toàn, không in Blob hay URL tạm không cần thiết.

### Lỗi 8. Dọn global nhưng không rõ consumer nào còn dùng

Biểu hiện: một nút “thu hồi tất cả” làm ảnh của component khác hỏng. Nguyên nhân: registry được chia sẻ nhưng quyền sở hữu chưa được định nghĩa. Hướng sửa: mỗi tài nguyên có chủ rõ; nếu chia sẻ thì có hợp đồng mượn/trả, không suy từ việc hai chuỗi có cùng tiền tố blob.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc hoặc một `createFakeWorld()` mới. Không cộng dồn thay đổi và không thay cổng giả bằng dịch vụ hay tệp bên ngoài. Những câu yêu cầu kiểm tra browser chỉ ghi kết quả thực quan sát; phần chưa thử phải để “chưa kiểm thử”.

### Bài 1. Dự đoán bảng kiểm kê

Không chạy trước. Cho chuỗi thao tác:

1. `show(blue)`.
2. Ảnh hiện tại phát load.
3. `show(orange)`.
4. Gọi callback load đã lưu của ảnh blue.
5. `clear()`.
6. `dispose()`.
7. `show(blue)` sau dispose.

Ghi phase, created, revoked, live sau từng bước. Bước nào tạo URL, bước nào chỉ đổi nhãn và bước nào phải bị từ chối?

### Bài 2. Hai địa chỉ cho cùng một Blob

Trong một môi trường có hai phương thức native, tạo một Blob text nhỏ cố định và hai object URL từ cùng Blob. Không tải, điều hướng hoặc gửi chúng. Chỉ kiểm tra hai chuỗi có khác nhau, sau đó thu hồi **cả hai** trong finally.

Hàm kiểm tra trả về `{ distinct: true, ownedCount: 2 }`; `ownedCount` là số địa chỉ đã cấp trong lượt, không phải số URL còn sống sau khi hàm trả về vì `finally` đã thu hồi cả hai. Giải thích vì sao thu hồi URL thứ nhất không thay thế nghĩa vụ thu hồi URL thứ hai. Không dùng kết quả này để khẳng định byte đã được nhân đôi trong bộ nhớ của engine.

### Bài 3. Kiểm tra xóa trong lúc chờ

Viết một hàm test dùng `createFakeWorld()`. Tạo mẫu xanh, lưu callback load/error, clear trước khi phát sự kiện, rồi gọi hai callback đã lưu. Hàm phải kiểm tra:

- phase vẫn idle;
- host trống;
- live bằng 0;
- created và revoked đều bằng 1;
- ảnh không còn listener;
- gọi clear thêm không làm revoked tăng.

Đây là bài kiểm tra quyền callback, không phải mô phỏng thời gian giải mã.

### Bài 4. Từ chối trước khi thu hồi

Từ một world đang ready với ảnh xanh, thử truyền Blob text nhỏ thay PNG, Blob PNG 1.025 byte và nhãn rỗng. Các dữ liệu chỉ là byte vô hại trong bộ nhớ, không nhúng chúng vào phần tử.

Viết assertion chứng minh cả ba bị TypeError và ảnh xanh cùng URL của nó vẫn hiện tại. Kiểm tra số create/revoke không đổi sau ba lần từ chối. Giải thích ranh giới giữa validation thất bại và createObjectURL thất bại sau một ý định hợp lệ.

### Bài 5. Thiết kế một quyền mượn thứ hai

Chưa sửa demo. Vẽ một hợp đồng cho chế độ có ảnh nhỏ và ảnh phóng to, cùng dùng byte của một Blob. Chọn một trong hai phương án:

- Cấp URL độc lập cho từng consumer.
- Một owner cấp hai handle mượn, trả URL khi handle cuối cùng được release.

Viết bảng ba thời điểm: ảnh nhỏ đóng, ảnh lớn vẫn hiện; ảnh lớn đóng; một release bị gọi lần thứ hai. Nêu rõ số URL còn sống, ai được gọi revoke và hành vi callback ảnh đã đóng. Không dùng timeout để đoán consumer nào đã kết thúc.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Lời giải bài 1. Bảng của bài 1

| Bước | phase | created | revoked | live |
| --- | --- | ---: | ---: | ---: |
| show blue | loading | 1 | 0 | 1 |
| load hiện tại | ready | 1 | 0 | 1 |
| show orange | loading | 2 | 1 | 1 |
| callback blue cũ | loading | 2 | 1 | 1 |
| clear | idle | 2 | 2 | 0 |
| dispose | disposed | 2 | 2 | 0 |
| show sau dispose | disposed | 2 | 2 | 0 |

Load chỉ đổi nhãn; callback cũ không có quyền. Clear trả URL Cam; dispose sau clear không còn URL để trả. Show sau dispose trả false mà không cấp gì.

### Lời giải bài 2. Hai địa chỉ độc lập

Đoạn sau không có consumer, nên thu hồi ngay trong finally là đúng hợp đồng của chính bài tập:

```javascript
function checkTwoNativeURLs() {
  const blob = new Blob(["Nội dung text cố định."], { type: "text/plain" });
  const owned = [];
  try {
    owned.push(URL.createObjectURL(blob));
    owned.push(URL.createObjectURL(blob));
    if (owned[0] === owned[1]) throw new Error("Cần hai địa chỉ độc lập.");
    return { distinct: true, ownedCount: owned.length };
  } finally {
    for (const url of owned) URL.revokeObjectURL(url);
  }
}
```

Mảng owned còn đảm bảo URL đầu được trả nếu lần tạo thứ hai ném lỗi. Việc trả từng địa chỉ không chứng minh cách engine chia sẻ vùng lưu byte của Blob.

### Lời giải bài 3. Test clear khi callback còn chờ

Đặt hàm này cùng scope với code demo hoặc chạy trong harness nạp các khai báo tương ứng:

```javascript
function checkClearBeforeLoad() {
  const w = createFakeWorld();
  const c = w.controller;
  c.show(makeSample("blue"));
  const image = w.allImages[0];
  const loaded = image.saved("load");
  const failed = image.saved("error");
  c.clear();
  loaded();
  failed();
  const s = c.snapshot();
  const ok = s.phase === "idle" && s.live === 0 &&
    s.created === 1 && s.revoked === 1 &&
    w.alive.size === 0 && w.host.children.length === 0 &&
    image.listenerCount() === 0;
  if (!ok) throw new Error("Callback cũ thay đổi trạng thái đã xóa.");
  c.clear();
  if (c.snapshot().revoked !== 1) throw new Error("Đã trả lặp.");
  c.dispose();
  return { passed: 7, evidence: "mô hình kiểm soát" };
}
```

Không thay `saved()` bằng fire sau khi clear rồi cho rằng đã kiểm tra công việc cũ còn giữ closure: fire chỉ tìm listener còn trong registry giả, vốn đã bị gỡ. Gọi bản sao đã lưu mới ép ranh giới identity cần kiểm tra.

### Lời giải bài 4. Guard không được tháo ảnh cũ

```javascript
function checkRejectedInputsKeepOwner() {
  const w = createFakeWorld();
  const c = w.controller;
  c.show(makeSample("blue"));
  const image = w.allImages[0];
  image.fire("load");
  const before = c.snapshot();
  const cases = [
    { blob: new Blob(["text"], { type: "text/plain" }), label: "Text nhỏ" },
    { blob: new Blob([new Uint8Array(1025)], { type: "image/png" }), label: "Quá cận" },
    { blob: makeSample("blue").blob, label: "" }
  ];
  let refused = 0;
  for (const sample of cases) {
    try { c.show(sample); }
    catch (error) {
      if (error.name !== "TypeError") throw error;
      refused += 1;
    }
  }
  const after = c.snapshot();
  if (refused !== 3 || after.phase !== "ready" ||
      after.created !== before.created || after.revoked !== before.revoked ||
      after.live !== 1 || w.host.children[0] !== image) {
    throw new Error("Guard đã làm thay đổi owner hợp lệ.");
  }
  c.dispose();
  if (w.alive.size !== 0) throw new Error("Thiếu cleanup cuối bài tập.");
  return { refused, retainedOwner: true };
}
```

Mảng byte 1.025 byte chỉ vượt cận nhỏ của bài, không phải stress test. Vì guard chạy trước current-null/retire, ba ca này không chạm ảnh xanh. Ngược lại, ca failNextCreate trong bộ tự kiểm đi qua validation rồi mới thất bại và tuân thủ chính sách vùng xem trống đã nêu.

### Lời giải bài 5. Hai lời giải thiết kế có thể chấp nhận

Nếu cấp URL độc lập, ảnh nhỏ đóng thì trả URL nhỏ, ảnh lớn vẫn giữ URL lớn. Ảnh lớn đóng thì trả URL lớn. Release lặp của mỗi handle là no-op theo hợp đồng ứng dụng. Hai URL không đồng nghĩa chắc chắn có hai bản byte vật lý; đừng suy ra chi phí engine từ số handle.

Nếu dùng owner chung, ban đầu có một URL và hai handle còn sống. Đóng nhỏ giảm số handle từ 2 xuống 1, chưa revoke. Đóng lớn giảm 1 xuống 0, owner chung revoke đúng một lần. Release nhỏ lần nữa không giảm số xuống âm. Mỗi consumer vẫn có cờ hoặc identity để callback riêng của nó không cập nhật UI đã đóng.

| Mốc trong hành trình của từng phương án | Hai URL riêng | Một URL với hai handle | Quyền callback |
| --- | --- | --- | --- |
| Ban đầu cả hai consumer mở | 2 URL | 1 URL, 2 handle | Cả hai còn quyền của lượt hiện tại |
| Đóng ảnh nhỏ, ảnh lớn còn hiện | 1 URL; owner nhỏ revoke URL nhỏ | 1 URL, 1 handle; owner chung chưa revoke | Callback ảnh nhỏ mất quyền |
| Tiếp tục đóng ảnh lớn | 0 URL; owner lớn revoke URL lớn | 0 URL, 0 handle; owner chung revoke một lần | Callback cả hai mất quyền |
| Release ảnh nhỏ lặp sau đó | Vẫn 0; không revoke thêm | Vẫn 0 handle; không revoke thêm | Không mở lại consumer |

Với mỗi cột, hợp đồng được xét riêng từ trạng thái ban đầu; không cộng dồn URL của hai phương án thành một lượt chạy.

Một lời giải chưa đạt là “cứ đóng bất kỳ ảnh nào thì revoke URL chung”. Nó bỏ qua consumer còn lại. Lời giải dùng setTimeout vài giây cũng chưa diễn tả quyền sử dụng; ảnh lớn có thể còn hiện lâu hơn dự đoán.

</details>

## Câu hỏi tự kiểm tra

1. Chuỗi object URL có chứa toàn bộ byte của Blob như một data URL không? Có thể dùng nó làm ID bền vững qua các phiên trang không?
2. Vì sao `createObjectURL()` thành công chưa đủ để đổi trạng thái ảnh thành `ready`?
3. Thu hồi URL có đồng nghĩa với sửa byte Blob, xóa tệp gốc hoặc hủy đồng bộ mọi thao tác đã bắt đầu không?
4. Gỡ listener và kiểm tra `owns(record)` giải quyết hai trách nhiệm nào khác nhau? Bộ kiểm gọi hàm đã lưu có chứng minh browser sẽ phát listener đã gỡ không?
5. `created - revoked === 0` đủ để khẳng định bao nhiêu byte RAM đã được trả chưa? Cần phân biệt các lớp bằng chứng nào?
6. Một component chỉ mượn URL từ thư viện có nên tự gọi `revokeObjectURL()` khi đóng ảnh của mình không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không cho cả hai.** Object URL là tham chiếu tạm qua ánh xạ do nền tảng quản lý, không phải chuỗi mã hóa toàn bộ byte. Lưu dữ liệu hoặc ID nghiệp vụ rồi tạo URL mới khi cần consumer mới; không lưu địa chỉ runtime làm dữ liệu bền vững.
2. **Cấp địa chỉ và tải ảnh là hai bước riêng.** Một chuỗi hợp lệ không chứng minh ảnh được consumer tải thành công. Controller chỉ chuyển `ready` khi nhận `load` thuộc record còn hiện tại; `error` của record đó đi sang nhánh dọn riêng.
3. **Không.** Revoke bỏ ánh xạ cho những lần tra cứu mới, không thay đổi Blob hay xóa một tệp. Không coi nó như AbortController cho công việc đã bắt đầu và không suy ra thời điểm engine thu gom dữ liệu.
4. **Gỡ listener là cleanup, identity là quyền commit.** DOM không gọi một listener đã bị đánh dấu removed trong bước gọi listener đó. Gọi trực tiếp bản sao JavaScript đã lưu chỉ kiểm tra hàng rào owner trước công việc cũ, không chứng minh hàng đợi native sẽ phát cùng lời gọi.
5. **Chưa đủ.** Hai bộ đếm kiểm kê các lệnh của ứng dụng; mô hình giả kiểm tra invariant có kiểm soát. Native load/decode, accessibility và retention/bộ nhớ là các lớp cần phép thử riêng; Blob hoặc ảnh đã giải mã vẫn có thể được nơi khác giữ.
6. **Không tự thu hồi khi chỉ mượn.** Component gọi `release` theo hợp đồng của thư viện. Owner quyết định mốc revoke dựa trên mọi consumer còn sống; nếu consumer tự revoke URL chung, consumer khác có thể mất tham chiếu còn cần dùng.

</details>

## 8. Kiểm chứng đúng lớp và giới hạn của bài

### 8.1. Những gì bộ tự kiểm có thể đối chiếu

`runOwnershipChecks()` chỉ tạo Blob nhỏ từ hằng số và dùng Map làm registry giả. Các phần tử ảnh giả không thực hiện giải mã. Nhờ đó, ta điều khiển được load/error muộn, lỗi create và lỗi hook mà không dựa vào một điều kiện hạ tầng ngẫu nhiên.

Nó kiểm tra số owner, listener, thứ tự tháo trước revoke, việc không trả lặp và quyền callback. Những test đó hữu ích ngay cả khi chưa có browser. Chúng không thay thế test hợp đồng native.

Bộ test được viết để lỗi có tên điều kiện, không chỉ trả một boolean cuối cùng. Nếu sửa code mà một assertion thất bại, bắt đầu từ trạng thái và quyền sở hữu liên quan. Không bỏ assertion chỉ để bộ đếm passed tăng trở lại.

### 8.2. Những gì cần thử trên trình duyệt thật

Một lần đánh giá tích hợp cần tự ghi các kết quả sau:

- Hai PNG thật có hiện màu mong đợi hay không.
- Load/error native có đưa UI tới đúng nhánh và vùng xem có được tháo đúng không.
- Sau thay/xóa/kết thúc, ảnh cũ không làm trạng thái nhảy lại.
- Các nút dùng được bằng bàn phím, focus nhìn thấy và thông báo trạng thái có ý nghĩa trong công nghệ hỗ trợ mục tiêu.
- Chính sách trang có cho phép ảnh blob và script của môi trường triển khai hay không.
- Nếu sản phẩm hứa hỗ trợ thao tác lưu/mở ảnh, thao tác đó còn dùng được trong lúc ảnh hiện hay không.

Bài không tuyên bố các mục này đã được thử. Kiểm tra cú pháp JS và chạy DOM shim không phải kiểm tra layout, tải ảnh, menu ngữ cảnh hoặc trải nghiệm đọc màn hình.

### 8.3. Không có kết luận bộ nhớ từ số thao tác

Muốn đánh giá rò rỉ trong một ứng dụng thật, cần biết kích thước tài nguyên, số owner, consumer ngoài component và cách công cụ đo theo dõi retention. Bàn xem 75 byte không nhằm tạo số liệu hiệu năng, không gây tải và không mô phỏng cạn tài nguyên.

Kết luận phù hợp của bộ kiểm là: “Với các hành trình hữu hạn đã kiểm tra, controller trả đúng các URL mà nó đã cấp và không cho callback cũ commit.” Kết luận không phù hợp là: “Mọi bộ nhớ trong mọi browser được giải phóng ngay sau revoke.”

## Checklist nghiệm thu

- [ ] Chỉ dùng hai PNG raster cố định 75 byte hoặc Blob text nhỏ không có consumer; không nhận tệp người dùng hay dữ liệu ngoài.
- [ ] Guard kiểm tra Blob cùng realm, MIME, kích thước 1–1.024 byte và nhãn 1–80 ký tự trước khi chạm owner đang có.
- [ ] Mỗi lần cấp URL thành công được gắn với một record; không ghi đè địa chỉ cũ trước khi có thể trả nó.
- [ ] Khi thay/xóa/kết thúc, bỏ quyền callback, gỡ listener, bỏ `src` và consumer rồi mới revoke đúng URL của record.
- [ ] Nhận `load` chỉ đổi trạng thái của record hiện tại sang `ready`; không revoke URL trong khi ảnh của bàn xem còn được sử dụng.
- [ ] Lỗi create/attach sau yêu cầu hợp lệ để vùng xem trống; `error` của ảnh hiện tại kết thúc owner; cả hai không tráo nhãn ảnh cũ.
- [ ] Gọi các bản callback đã lưu sau thay/xóa/dispose không đổi phase, không thu hồi URL mới và không dựng lại vùng xem.
- [ ] `clear()` gọi lặp không trả lặp; `dispose()` kết thúc vĩnh viễn controller và không nhận `show()` mới.
- [ ] Với mọi hành trình hữu hạn đã kiểm, `created - revoked === live`; kết thúc hành trình đưa live và registry giả về 0.
- [ ] URL chỉ mượn không bị consumer tự revoke; nhiều consumer có hợp đồng URL riêng hoặc owner/release chung rõ ràng.
- [ ] Báo cáo không lộ URL tạm hoặc Blob; lỗi hook được ghi riêng và không cản cleanup.
- [ ] Ghi rõ bằng chứng Node/mô hình giả riêng với native image/decode, bàn phím/AT, bfcache và bộ nhớ; không đổi bộ đếm thành số đo RAM.

## 9. Ghi nhớ

Object URL giải quyết nhu cầu đưa dữ liệu vào một consumer cần địa chỉ. Đừng biến chuỗi tạm thành một tài sản không có chủ. Khi thiết kế, ghi ba thứ cùng nhau: nơi tạo, các consumer được mượn và điểm trả cuối cùng. Xóa DOM, bỏ biến, thu hồi URL và thu gom bộ nhớ là những hành động liên quan nhưng không đồng nghĩa.

## Tài liệu tham khảo

Các nguồn để đối chiếu ngữ nghĩa, không phải bằng chứng demo đã chạy trong một engine cụ thể:

- [W3C File API — Blob URL model, creation and revocation](https://w3c.github.io/FileAPI/#url): mô hình ánh xạ, lifetime và thuật toán cấp/thu hồi; bản đặc tả này đang được phát triển.
- [MDN — URL.createObjectURL()](https://developer.mozilla.org/en-US/docs/Web/API/URL/createObjectURL_static): tham số, giá trị trả về và môi trường API.
- [MDN — URL.revokeObjectURL()](https://developer.mozilla.org/en-US/docs/Web/API/URL/revokeObjectURL_static): API thu hồi và ranh giới sử dụng.
- [MDN — blob URLs, memory management](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Schemes/blob#memory_management): lưu ý giữ địa chỉ khi tài nguyên còn cần cho tương tác.
- [WHATWG HTML — img và xử lý ảnh](https://html.spec.whatwg.org/multipage/images.html#updating-the-image-data): quy trình của consumer ảnh, nhánh load/error và sự khác biệt giữa cập nhật phần tử với giải mã thực tế.
- [WHATWG DOM — EventTarget và gọi listener](https://dom.spec.whatwg.org/#concept-event-listener-invoke): đối chiếu việc bỏ qua listener đã removed; tách quy tắc native với phép gọi trực tiếp closure trong harness.
