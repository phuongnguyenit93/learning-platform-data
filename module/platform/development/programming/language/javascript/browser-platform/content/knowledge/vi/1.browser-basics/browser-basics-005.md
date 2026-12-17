# Quá trình tải trang, phân tích HTML và xây dựng DOM

> **Trọng tâm:** Theo dõi đường đi từ byte HTML đến cây DOM để xác định phần tử nào đã tồn tại khi JavaScript chạy. Nguyên tắc cốt lõi là chờ đúng phụ thuộc của tính năng: cây tài liệu, tài nguyên cụ thể và dữ liệu ứng dụng có những tín hiệu sẵn sàng khác nhau.

## Mục tiêu học tập

- Phân biệt điều hướng tạo tài liệu với Fetch lấy dữ liệu cho ứng dụng.
- Mô tả cách giải mã, tokenization và tree construction tạo nên cây DOM.
- Dự đoán kết quả truy vấn phần tử ở script trong `head`, script cuối `body` và script ngoài có `defer`.
- Chọn tín hiệu khởi tạo phù hợp với DOM, tài nguyên và dữ liệu nghiệp vụ.
- Đối chiếu nguồn HTML, DOM thực tế và các mốc Navigation Timing khi chẩn đoán lỗi tải trang.

Một trang web không xuất hiện bằng cách biến toàn bộ tệp HTML thành giao diện trong một bước duy nhất. Trình duyệt nhận dữ liệu, diễn giải tài liệu, tạo các nút DOM, tìm tài nguyên phụ và chạy mã ở những thời điểm khác nhau. Vì vậy, câu hỏi “trang tải xong chưa?” cần được thay bằng câu hỏi cụ thể hơn: **phần tử mình cần đã tồn tại chưa, tài nguyên mình cần đã sẵn sàng chưa và dữ liệu nghiệp vụ đã có chưa?**

Trong chương Nền tảng trình duyệt của JavaScript Browser Platform, bài này giải thích đường đi từ lần điều hướng đến cây DOM mà JavaScript truy vấn. Ta sẽ dùng một trang thử nhỏ để quan sát thay vì dựa vào độ trễ cố định hoặc cảm giác trang đã hiển thị.

## 1. Phân biệt tải tài liệu với tải dữ liệu cho ứng dụng

Khi người dùng mở một URL dẫn đến trang HTML, trình duyệt tiến hành một lần điều hướng. Tùy điều kiện thực tế, phản hồi có thể đến từ mạng, bộ nhớ đệm hoặc cơ chế trung gian như Service Worker. Không phải lần mở trang nào cũng tạo lại mọi kết nối hay tải lại tất cả tài nguyên.

Với một phản hồi HTML thông thường, trình duyệt tạo tài liệu và phân tích nội dung để dựng DOM. Trong khi đó, `fetch()` do mã ứng dụng gọi là một hoạt động khác: nhận một `Response` để mã xử lý. Ví dụ sau nhận dữ liệu khóa học, **không tự điều hướng và không tự đưa dữ liệu vào DOM**:

```javascript
async function readCourseCount() {
  const response = await fetch("/api/courses");
  if (!response.ok) {
    throw new Error(`Không đọc được khóa học: HTTP ${response.status}`);
  }

  const courses = await response.json();
  if (!Array.isArray(courses)) {
    throw new Error("Dữ liệu khóa học phải là một mảng");
  }

  return courses.length;
}
```

Đoạn mã trên chỉ minh họa hợp đồng với API `/api/courses`; nó cần máy chủ cung cấp endpoint tương ứng. Gọi `response.json()` còn là bước đọc và phân tích thân phản hồi, tách khỏi thời điểm nhận được đối tượng `Response`. Sau khi có số lượng, ứng dụng vẫn phải chủ động cập nhật một nút bằng `textContent` hoặc một cơ chế kết xuất phù hợp.

| Hoạt động | Kết quả mà mã quan sát | Điều không được suy ra |
| --- | --- | --- |
| Điều hướng đến một phản hồi HTML | Một tài liệu đang được nạp và phân tích | Mọi API của ứng dụng đã trả dữ liệu |
| Tải một script | Tài nguyên mã được tìm thấy và xử lý theo chế độ nạp | Script luôn chạy ngay khi tải xong |
| Gọi `fetch()` | Promise cho phản hồi, rồi mã đọc thân phản hồi | DOM tự thay đổi hoặc trang tự chuyển địa chỉ |
| Chèn một phần tử bằng DOM API | Cây hiện tại thay đổi do JavaScript | Sự kiện tải tài liệu sẽ phát lại |

Đây là ranh giới quan trọng khi thiết kế màn hình có khung HTML sẵn nhưng danh sách được lấy sau. Bộ tải dữ liệu cần trạng thái riêng như `loading`, `success`, `empty`, `error`; không thể lấy `window.load` làm kết quả thay cho yêu cầu API. Cơ chế yêu cầu và phản hồi được định nghĩa trong [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/).

## 2. Từ byte HTML đến ký tự và token

Trình duyệt nhận các byte của phản hồi. Muốn hiểu tên thẻ, thuộc tính và tiếng Việt, nó phải xác định cách giải mã các byte thành ký tự. Một tài liệu HTML mới nên được máy chủ gửi với charset phù hợp và khai báo sớm trong tài liệu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Quan sát tải trang</title>
</head>
<body>
  <h1>Lớp học JavaScript</h1>
</body>
</html>
```

Tệp cần thực sự được lưu bằng UTF-8. Ghi `charset="utf-8"` không biến một tệp đã lưu sai encoding thành đúng. Khi chữ bị lỗi, hãy kiểm tra cả byte tệp, header phản hồi và khai báo trong HTML thay vì sửa chuỗi hiển thị bằng các phép thay ký tự.

Sau giải mã là quá trình phân tích HTML. Có thể dùng mô hình hai công việc để suy luận:

- **Tokenization:** nhận diện các thành phần như thẻ mở, thẻ đóng, ký tự văn bản và chú thích.
- **Tree construction:** dựa vào token và ngữ cảnh hiện tại để tạo, chèn hoặc sắp xếp các nút trong cây tài liệu.

Một đoạn `<p>Học <strong>DOM</strong></p>` không trở thành một chuỗi duy nhất trong cây. JavaScript có thể nhìn thấy phần tử `p`, một nút văn bản và phần tử `strong` chứa nút văn bản khác. Trong khi luồng HTML vẫn đến, một phần cây có thể đã tồn tại và được mã truy cập. Không nên hình dung parser phải đợi tải hết phản hồi rồi mới bắt đầu tạo mọi nút.

Mô hình khái quát:

```mermaid
flowchart TD
    A["Byte phản hồi HTML"] --> B["Giải mã thành ký tự"]
    B --> C["Nhận diện token HTML"]
    C --> D["Dựng và điều chỉnh cây DOM"]
    D --> E{"Còn đầu vào?"}
    E -->|Có| C
    D --> F["Phát hiện tài nguyên phụ"]
    F --> G["Tải CSS, script và ảnh theo điều kiện"]
    E -->|Không| H["Hoàn tất phân tích tài liệu"]
    H --> I["Tiếp tục các bước sẵn sàng của tài liệu"]
```

Sơ đồ này là mô hình học tập, không phải mô tả mọi hàng đợi và tối ưu nội bộ của một engine. Việc phát hiện, tải tài nguyên và dựng cây có thể xen kẽ; cơ chế tìm trước tài nguyên không cấp thêm bảo đảm rằng phần tử ở cuối tài liệu đã tồn tại cho script đang chạy ở đầu. Có thể đối chiếu thuật ngữ trong [HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html).

## 3. DOM là cây hiện tại, không phải bản chép nguyên xi của HTML nguồn

Tệp nguồn biểu diễn cấu trúc dự kiến; cây DOM là cấu trúc đã được parser tạo và có thể đã bị script thay đổi. Một phép truy vấn như `document.querySelector()` tìm trong cây tại thời điểm gọi, không tìm chuỗi trong tệp HTML gốc.

### Ví dụ cây của một danh sách

```html
<ul id="courses">
  <li>DOM</li>
  <li>Sự kiện</li>
</ul>
```

Quan hệ phần tử là `ul` chứa hai phần tử `li`. Tuy nhiên, xuống dòng và khoảng trắng trong nguồn có thể tạo các nút văn bản giữa chúng. Vì thế:

```javascript
const list = document.querySelector("#courses");

if (list) {
  console.log(list.children.length);   // 2 phần tử li
  console.log(list.childNodes.length); // Có thể gồm cả nút văn bản
}
```

Không gán một con số chung cho `childNodes.length` mà không biết đúng chuỗi HTML đã được phân tích. Khi một bài thử chủ ý thay khoảng trắng, số nút văn bản cũng có thể thay đổi; quan hệ phần tử `children` vẫn phù hợp hơn nếu yêu cầu chỉ quan tâm các mục danh sách. Mô hình nút và quan hệ cây nằm trong [WHATWG DOM Standard](https://dom.spec.whatwg.org/).

### Parser có thể tạo phần tử mà nguồn không viết rõ

Với tài liệu được phân tích từ đoạn sau:

```html
<table id="scoreboard">
  <tr><td>Nhóm A</td><td>8</td></tr>
</table>
```

DOM thông thường có một phần tử `tbody` bao quanh hàng, dù nguồn không ghi thẻ đó. Khi kiểm tra cấu trúc do parser tạo:

```javascript
console.log(document.querySelectorAll("#scoreboard > tr").length);
console.log(document.querySelectorAll("#scoreboard > tbody > tr").length);
```

Kết quả dự kiến là `0` rồi `1`. Không nên đổi selector liên tục chỉ để có kết quả mà không mở Elements xem hàng thực sự nằm dưới phần tử nào. Cũng không khái quát kết quả này cho mọi cây được tạo bằng các lệnh `createElement()` và `append()`; cách tác giả xây cây bằng DOM API có thể khác nguồn HTML được parser xử lý.

### Nội dung không hợp lệ có thể làm cây khác ý định

Một phần tử `p` không chứa tùy ý mọi phần tử khối. Ví dụ `<p>Mở đầu<div>Khối nội dung</div>Kết thúc</p>` có thể khiến parser đóng đoạn trước `div` và xử lý phần còn lại theo quy tắc sửa cấu trúc. Kết quả không phải một phần tử `p` chứa nguyên tất cả những gì nhìn thấy giữa hai thẻ trong nguồn.

Bài học thực hành là viết HTML hợp lệ, rồi dùng **Elements cho DOM đang sống** và **Network Response hoặc View Source cho nguồn**. Nếu script đã xóa, di chuyển hoặc bổ sung nút, hai góc nhìn tiếp tục khác nhau một cách hợp lý. Quy tắc dựng cây của HTML không phải bộ xác thực sẽ dừng toàn bộ trang tại lỗi đầu tiên; ứng dụng không nên dựa vào sửa lỗi của parser như một thiết kế cấu trúc.

## 4. Script có thể gặp DOM ở giữa quá trình dựng cây

Xét script inline nằm trước phần tử mà nó cần:

```html
<head>
  <script>
    console.log(document.querySelector("#join"));
  </script>
</head>
<body>
  <button id="join" type="button">Tham gia</button>
</body>
```

Khi script thực thi tại vị trí đó trong quá trình phân tích thông thường, parser chưa tạo nút `#join` ở phía sau. Kết quả `null` không chứng minh `id` bị sai, cũng không chứng minh DOM API hỏng. Nếu gọi tiếp `addEventListener` trên `null`, lỗi sẽ xuất hiện trước khi phần khởi tạo còn lại chạy.

Với script **classic ngoài** được parser gặp mà không có `async` hoặc `defer`, trình duyệt có thể phải chờ tải và thực thi script trước khi tiếp tục phân tích. Điều này cho phép script quan sát phần cây đã có nhưng cũng có thể giữ lại việc tạo các phần tử phía sau.

Hai cách sửa phổ biến cho mã cần cây HTML ban đầu:

1. Đặt script sau phần HTML mà nó cần. Với ví dụ nhỏ, việc đặt ngay trước `</body>` có thể là đủ.
2. Dùng classic script ngoài có `defer`, hoặc tổ chức entry bằng module không `async`, rồi quản lý các phụ thuộc rõ ràng.

Ví dụ dùng `defer`:

```html
<head>
  <script src="./app.js" defer></script>
</head>
```

Khi áp dụng cho classic script ngoài được parser xử lý, `defer` cho phép tải trong lúc phân tích và thực thi sau khi HTML được phân tích xong; các script deferred loại này giữ thứ tự khai báo. `async` phù hợp hơn với mã độc lập vì không bảo đảm đợi cây hoàn chỉnh hoặc giữ thứ tự giữa các script. Gắn `defer` vào một classic script inline không tạo ra tác dụng tương tự.

Module không `async` cũng được lên lịch sau bước phân tích, nhưng có mô hình phụ thuộc và đánh giá riêng. Đừng suy rằng mọi tác vụ bất đồng bộ do module khởi chạy đều đã hoàn tất trước `DOMContentLoaded`. Nếu một tính năng cần dữ liệu hay cần chờ một quá trình khởi tạo, hãy dùng Promise hoặc giao thức sẵn sàng cụ thể của tính năng đó. Các chế độ script được mô tả trong [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element).

**Không chữa bằng `setTimeout(init, 1000)`.** Một giây không diễn đạt phụ thuộc “HTML đã có nút”. Nó vừa làm máy nhanh chờ thừa, vừa có thể thất bại trên điều kiện chậm hơn. Nếu bộ phận cần chờ là một yêu cầu mạng hoặc kết quả Worker, sự kiện tải tài liệu lại không phải phụ thuộc đúng.

## 5. Ba mức sẵn sàng cần quản lý riêng

### Cây HTML ban đầu

`document.readyState` là một ảnh chụp trạng thái tải tài liệu:

| Giá trị | Cách hiểu phục vụ khởi tạo |
| --- | --- |
| `loading` | Tài liệu còn đang được phân tích; phần tử phía sau có thể chưa tồn tại |
| `interactive` | Parser đã hoàn tất; tài liệu còn các bước tải và xử lý tiếp |
| `complete` | Tài liệu đã đến mức hoàn tất tải của vòng đời này |

`DOMContentLoaded` là một sự kiện trong vòng đời tài liệu sau bước phân tích và xử lý các script phải thực thi sau phân tích. Nó không phải thông báo “ứng dụng đã có mọi dữ liệu”. Một script đến muộn không nên chỉ đăng ký chờ một sự kiện đã phát.

Mẫu sau dùng được khi `init()` chỉ cần những nút của HTML ban đầu:

```javascript
function init() {
  const button = document.querySelector("#join");
  if (!button) {
    console.error("Không tìm thấy nút #join trong tài liệu hiện tại");
    return;
  }

  button.addEventListener("click", () => {
    button.textContent = "Đã chọn tham gia";
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init, { once: true });
} else {
  init();
}
```

Nhánh kiểm tra và đăng ký listener là mã đồng bộ; sự kiện không chen vào giữa hai câu lệnh ấy theo kiểu hai luồng JavaScript cùng sửa một biến. Tuy nhiên, mẫu này **không bảo đảm một phần tử do mã bất đồng bộ khác sẽ được tạo**. Nó cũng không tự chống việc toàn bộ đoạn khởi tạo được nạp lại hai lần: khi đó cần thiết kế quyền sở hữu listener và vòng đời riêng. Thuộc tính readiness được định nghĩa trong [HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#document-readiness).

### Tài nguyên cụ thể

DOM đã có `img` không đồng nghĩa dữ liệu ảnh đã dùng được cho mọi phép xử lý. `DOMContentLoaded` không đợi mọi ảnh hoàn tất. Nếu tính năng cần ảnh, hãy quản lý trạng thái của chính ảnh đó và tính cả nhánh lỗi. Nếu cần phông chữ hoặc kích thước bố cục cuối cùng theo một điều kiện riêng, cần tín hiệu tương ứng thay vì suy từ việc tìm được phần tử.

`window.load` bao quát các tài nguyên tham gia điều kiện tải tài liệu, nhưng không phải “toàn bộ Internet liên quan trang đã xong”. Ví dụ tài nguyên lazy-loaded hoặc Fetch khởi chạy sau sự kiện này có vòng đời riêng. Một ảnh tải thất bại cũng không có nghĩa tài liệu phải chờ mãi; cần xem lỗi tài nguyên thay vì chỉ nhìn một mốc tổng.

### Dữ liệu và trạng thái nghiệp vụ

Giả sử trang khóa học đã có bộ lọc và vùng kết quả. Lúc DOM sẵn sàng, ta có thể gắn sự kiện bộ lọc. Nhưng danh sách chưa có cho đến khi API được đọc và kiểm tra. Trang nên thể hiện rõ:

```text
Chưa yêu cầu → Đang tải → Có dữ liệu
                       → Không có dữ liệu
                       → Lỗi có thể thử lại
```

Một lỗi parser, một selector sai và một lỗi API có cách xử lý khác nhau. Phân tách ba mức giúp tránh việc báo “không có khóa học” chỉ vì Fetch chưa về, hoặc cố tải lại cả tài liệu để sửa một nút chưa được gắn listener.

## 6. Có DOM chưa đủ để kết luận đã vẽ xong

Cây DOM mô tả cấu trúc, không phải ảnh chụp pixel. Trình duyệt còn kết hợp thông tin kiểu dáng, tính bố cục và vẽ để đưa kết quả lên màn hình. Những cập nhật liên tiếp của JavaScript có thể được trình duyệt gộp trước một lần trình bày; không có quy tắc một lần gán `textContent` tương ứng một lần người dùng nhìn thấy trạng thái trung gian.

Ví dụ:

```javascript
const message = document.querySelector("#message");
if (message) {
  message.textContent = "Bước 1";
  message.textContent = "Bước 2";
  message.textContent = "Hoàn tất";
}
```

Mã này thực hiện ba thay đổi nhưng không yêu cầu trình duyệt phải hiển thị đủ ba trạng thái trong ba khung hình. Khi kiểm thử parser, dùng thứ tự log và cấu trúc DOM làm bằng chứng. Khi kiểm thử trải nghiệm hiển thị, cần quan sát đường kết xuất và thời gian của tác vụ, không lấy `DOMContentLoaded` thay cho kết luận giao diện đã phản hồi tốt.

CSS cũng có thể tác động gián tiếp đến thời điểm chạy script thông qua những điều kiện chặn liên quan. Vì vậy, một mốc `DOMContentLoaded` muộn không tự chứng minh HTML parser tốn toàn bộ khoảng thời gian ấy. Phải xem cả tài nguyên, thời gian chạy mã và các điều kiện chờ. Chủ đề tối ưu layout, forced reflow và lịch kết xuất cần được khảo sát riêng, không được gộp mọi chi phí vào một nhãn “tải DOM”.

## 7. Sản phẩm mẫu: theo dõi lúc nút được tạo

Tạo **hai tệp thử nghiệm** dưới đây trong một thư mục học tập riêng và phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Không cần API, thư viện ngoài hay ảnh từ Internet. Mục đích là so sánh mã ở `head` với mã `defer`, quan sát sự kiện tài liệu và kiểm tra lần bấm đầu tiên.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nhật ký dựng DOM</title>
  <script>
    window.loadTrace = [];
    window.recordLoad = function (label) {
      const entry = {
        label,
        state: document.readyState,
        hasJoinButton: document.querySelector("#join") !== null
      };
      window.loadTrace.push(entry);
      console.log(entry);
    };

    window.recordLoad("Script inline trong head");
  </script>
  <script src="./app.js" defer></script>
</head>
<body>
  <main>
    <h1>Quan sát trình duyệt tạo DOM</h1>
    <button id="join" type="button">Tham gia lớp học</button>
    <p id="message" role="status">Chưa bấm nút.</p>
    <h2>Nhật ký tải tài liệu</h2>
    <pre id="trace"></pre>
    <h2>Các mốc điều hướng (ms)</h2>
    <pre id="timing">Đợi sự kiện load.</pre>
  </main>
</body>
</html>
```

### Tệp `app.js`

```javascript
(() => {
  const button = document.querySelector("#join");
  const message = document.querySelector("#message");
  const trace = document.querySelector("#trace");
  const timing = document.querySelector("#timing");

  if (!button || !message || !trace || !timing) {
    console.error("Thiếu phần tử của trang thử nghiệm; dừng khởi tạo.");
    return;
  }

  function renderTrace() {
    trace.textContent = JSON.stringify(window.loadTrace, null, 2);
  }

  window.recordLoad("app.js defer đang chạy");
  renderTrace();

  button.addEventListener("click", () => {
    message.textContent = "Đã nhận thao tác tham gia.";
  });

  document.addEventListener("DOMContentLoaded", () => {
    window.recordLoad("DOMContentLoaded");
    renderTrace();
  }, { once: true });

  window.addEventListener("load", () => {
    window.recordLoad("window.load");
    renderTrace();

    setTimeout(() => {
      const [navigation] = performance.getEntriesByType("navigation");
      if (!navigation) {
        timing.textContent = "Môi trường không cung cấp entry điều hướng.";
        return;
      }

      timing.textContent = JSON.stringify({
        responseEnd: navigation.responseEnd,
        domInteractive: navigation.domInteractive,
        domContentLoadedEventStart: navigation.domContentLoadedEventStart,
        domContentLoadedEventEnd: navigation.domContentLoadedEventEnd,
        loadEventStart: navigation.loadEventStart,
        loadEventEnd: navigation.loadEventEnd
      }, null, 2);
    }, 0);
  }, { once: true });
})();
```

Timer `0` ở đây **không được dùng để đoán DOM sẵn sàng**. Nó chỉ lùi việc đọc `loadEventEnd` ra khỏi chính callback `load`, vì thời điểm kết thúc sự kiện chưa hoàn tất trong lúc callback ấy đang chạy. Việc gắn listener cho nút đã hoàn tất từ lúc script deferred thực thi.

### Kết quả cần quan sát

1. Dòng “Script inline trong head” có `hasJoinButton: false` vì nút chưa được parser tạo.
2. Dòng “app.js defer đang chạy” có `hasJoinButton: true`. Trong vòng đời thông thường này, trạng thái đã chuyển sang `interactive`.
3. Dòng `DOMContentLoaded` đến sau dòng script deferred. Dòng `window.load` đến sau đó; khoảng thời gian giữa các dòng không được ấn định một con số.
4. Nút phản hồi ngay ở lần bấm đầu vì listener đã được gắn vào đúng phần tử.
5. Các con số trong vùng mốc điều hướng là giá trị của lần chạy hiện tại, không phải số chuẩn mà mọi máy cần khớp.

Khi thực hành, mở Network và xác nhận `app.js` được tải thành công trước. Nếu sửa sai tên tệp, trang HTML vẫn có thể được dựng nhưng không có bản ghi từ app và nút không được gắn listener. Đó là lỗi tài nguyên, không phải bằng chứng `defer` thiếu bảo đảm.

**Biến thể kiểm tra điều kiện biên:** bỏ phần tử `<p id="message">` trong một bản sao. Mã phải ghi lỗi thiếu phần tử và dừng, thay vì ném lỗi khi người dùng bấm. Khôi phục lại phần tử trước khi tiếp tục đo. Nhánh kiểm tra này tách lỗi cấu trúc trang khỏi vấn đề thời điểm.

Ba lựa chọn đáng chú ý trong thí nghiệm:

- Nhật ký được tạo sớm bằng một mảng riêng để lưu cả quan sát trước khi vùng `pre` tồn tại.
- Script nghiệp vụ dùng `defer`, vì phụ thuộc thật của nó là cây HTML ban đầu, không phải ảnh hay dữ liệu từ API.
- Giao diện nhận dữ liệu nhật ký bằng `textContent`; nội dung log được hiển thị như văn bản, không được diễn giải thành HTML.

## 8. Đọc bằng chứng trước khi kết luận trang “tải chậm”

Một báo cáo tốt cần ghi lại điều đã quan sát và điều chưa biết. Có thể kiểm tra theo thứ tự sau:

| Câu hỏi | Nơi xem | Hướng xử lý |
| --- | --- | --- |
| Trình duyệt có nhận đúng HTML không? | Network, mục Response của tài liệu | Kiểm tra phản hồi, đường dẫn, chuyển hướng và encoding |
| Nút có nằm trong cây hiện tại không? | Elements và Console đúng execution context | Kiểm tra thời điểm, selector và cấu trúc thực tế |
| Script có được nhận và chạy không? | Network, Console, breakpoint | Tách lỗi URL hoặc tải tài nguyên với lỗi runtime |
| Đang chờ parser, chờ script hay đang chạy mã lâu? | Dấu vết Performance của lần tải | Đối chiếu khoảng thực thi và các mốc, không chỉ một tổng số |
| DOM có rồi nhưng dữ liệu còn thiếu? | Nhật ký yêu cầu API và trạng thái ứng dụng | Quản lý hoàn tất, dữ liệu rỗng và lỗi của chính yêu cầu |

`PerformanceNavigationTiming` cho phép xem các mốc như `responseEnd`, `domInteractive`, `domContentLoadedEventStart` và `loadEventEnd`. Các giá trị này phục vụ câu hỏi khác nhau: phản hồi tài liệu kết thúc, phân tích đến mốc tương tác, callback của sự kiện bắt đầu hoặc kết thúc. Hiệu hai mốc bao gồm mọi việc hoặc chờ nằm giữa chúng, không tự là phép đo riêng của HTML parser.

Khi so sánh hai lần đo, giữ và ghi rõ các điều kiện: cache bật hay tắt, cấu hình mô phỏng mạng, mã nguồn có thay đổi không và DevTools có đang ghi dấu vết không. Đo nhiều lần khi cần so sánh; không biến một lần `async` tình cờ chạy muộn thành quy tắc thứ tự.

Các entry điều hướng được định nghĩa trong [W3C Navigation Timing Level 2](https://www.w3.org/TR/navigation-timing-2/). Đây là đặc tả đang tiếp tục phát triển; bài chỉ dùng các mốc điều hướng phổ biến, không phụ thuộc những trường thử nghiệm mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Script inline trong `head` gọi `addEventListener` trên nút cuối trang. | Parser chưa tạo nút; selector trả `null` và khởi tạo dừng bởi lỗi. | Đặt script sau nút hoặc dùng script ngoài `defer`; tải lại và xác nhận lần bấm đầu được xử lý. |
| Thêm `setTimeout(init, 1000)` để chữa lỗi DOM chưa có. | Thời gian cố định không mô tả phụ thuộc và vẫn có thể thất bại khi trang chậm. | Với HTML ban đầu, dùng kiểm tra `readyState` và `DOMContentLoaded`; thử cả mã nạp sớm lẫn nạp muộn. |
| Dùng `table > tr` vì thấy `<tr>` ngay dưới `<table>` trong Response. | Parser có thể tạo `tbody`; truy vấn theo cấu trúc nguồn bỏ sót hàng trong DOM. | Mở Elements, xác định cha thực tế rồi dùng `table > tbody > tr` cho cây đã kiểm tra. |
| Dùng `window.load` để bỏ trạng thái “Đang tải” của Fetch phát sinh khi người dùng bấm. | Yêu cầu có vòng đời riêng; giao diện có thể báo xong trước khi dữ liệu về. | Chuyển trạng thái khi đọc và xác thực dữ liệu thành công hoặc gặp lỗi; kiểm tra cả mảng rỗng và phản hồi thất bại. |
| Chỉ đăng ký `DOMContentLoaded` trong tính năng được nạp sau sự kiện ấy. | Sự kiện không phát lại cho listener mới; tính năng không khởi tạo. | Nếu `readyState !== "loading"`, gọi khởi tạo ngay khi chỉ phụ thuộc HTML ban đầu; không chờ một mốc đã qua. |
| Coi `domContentLoadedEventEnd - responseEnd` là thời gian riêng của parser. | Khoảng đo có thể gồm chờ tài nguyên hoặc chạy mã; tối ưu nhầm lớp không cải thiện vấn đề. | Đối chiếu dấu vết Performance và Network cùng lần chạy; ghi điều kiện cache, mạng và đoạn mã đang thực thi. |

## Bài thực hành

Làm từng bài trong một bản sao riêng; dữ liệu dưới đây là dữ liệu thử nghiệm.

1. **Chứng minh thời điểm tạo nút.** Tạo HTML có script inline trong `head`, nút `#join` trong `body`, log ngay sau nút và một script ngoài `defer`. Mỗi log ghi nhãn, `readyState` và `Boolean(document.querySelector("#join"))`. Nộp ba dòng log theo thứ tự và giải thích khác biệt; không dùng timer để trì hoãn khởi tạo.
2. **Đối chiếu nguồn và cây.** Phục vụ HTML chứa `<table id="scores"><tr><td>An</td><td>8</td></tr></table>`. Nộp số kết quả của `#scores > tr`, `#scores > tbody > tr`, tên phần tử cha thực tế của hàng và selector đúng cho cây này. Không sửa cây bằng JavaScript trước khi đo.
3. **Quản lý tải dữ liệu độc lập.** Trang đã phát `load` trước khi người dùng bấm “Xem khóa học”. API thử có ba kết quả độc lập: HTTP 200 với `[{"id":1}]`, HTTP 200 với `[]`, hoặc HTTP 503. Đầu vào hợp lệ phải là mảng. Nộp bảng chuyển trạng thái từ “Đang tải” đến “Có dữ liệu”, “Dữ liệu rỗng” hoặc “Lỗi”, kèm vị trí kiểm tra HTTP và thân phản hồi.
4. **Khởi tạo nạp muộn và xử lý cấu trúc thiếu.** Hàm `mount()` cần nút `#save` và vùng `#notice`, nhưng phải được nạp trong cả hai kịch bản: tài liệu còn `loading`, hoặc đã `complete`. Mỗi kịch bản chỉ nạp đoạn mã một lần. Viết điều kiện khởi tạo không dùng timer và guard cho phần tử thiếu; nộp kết quả mong đợi khi đủ hai nút và khi bỏ `#notice`. Nếu thiếu thì không được gắn listener lên nút còn lại.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Thứ tự là log trong `head`, log sau nút, rồi log từ script ngoài `defer`. Hai log đầu chạy lúc parser đang làm việc nên `readyState` là `loading`; giá trị tìm nút lần lượt là `false`, `true`. Script deferred thấy nút và thông thường quan sát `interactive`, vì chạy sau khi parser đã hoàn tất. Điều kiện phải chứng minh là thứ tự và sự tồn tại nút, không phải số mili giây.
2. Kết quả là `0`, `1`; cha trực tiếp của `tr` là `TBODY`. Selector `#scores > tbody > tr` phản ánh cây HTML parser tạo. Response cho biết đầu vào, còn Elements cho biết quan hệ cha–con được truy vấn ở thời điểm đo.
3. Ngay khi bắt đầu yêu cầu, đặt “Đang tải”. Kiểm tra `response.ok` trước khi đọc JSON và kiểm tra `Array.isArray(data)` sau khi đọc: mảng có một phần tử chuyển sang “Có dữ liệu”, mảng rỗng chuyển sang “Dữ liệu rỗng”, HTTP 503 chuyển sang “Lỗi”. Lỗi đọc JSON, sai kiểu dữ liệu hoặc lỗi mạng cũng phải vào nhánh lỗi. `load` của tài liệu đã qua không quyết định bất kỳ chuyển trạng thái nào của yêu cầu mới này.
4. Có thể triển khai như sau; guard nằm trước `addEventListener` để không khởi tạo một phần khi thiếu giao diện.

```javascript
function mount() {
  const button = document.querySelector("#save");
  const notice = document.querySelector("#notice");
  if (!button || !notice) {
    console.error("Thiếu giao diện lưu; không gắn listener.");
    return;
  }
  button.addEventListener("click", () => {
    notice.textContent = "Đã nhận yêu cầu lưu.";
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", mount, { once: true });
} else {
  mount();
}
```

Khi đủ phần tử, lần bấm đầu cập nhật thông báo ở cả hai kịch bản. Khi thiếu `#notice`, chỉ có log lỗi và không có listener click được gắn. Mẫu này bảo đảm phụ thuộc HTML ban đầu trong phạm vi đề; nếu mã được nạp nhiều lần hoặc phần tử do yêu cầu bất đồng bộ tạo, cần hợp đồng vòng đời khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao parser có thể tạo nút DOM khi phản hồi HTML vẫn chưa nhận hết?
2. Sau khi `fetch()` trả về một đối tượng `Response`, có thể kết luận JSON đã được đọc và DOM đã cập nhật chưa?
3. Nếu gán `textContent` ba lần liên tiếp trong cùng đoạn mã, người dùng có bắt buộc nhìn thấy ba khung hình khác nhau không?
4. Vì sao `DOMContentLoaded` không đủ để kết luận ảnh đã có dữ liệu cho tính năng xử lý ảnh?
5. Cùng một selector đúng nhưng trả `null`: cần phân biệt ít nhất hai nhóm nguyên nhân nào trước khi thêm thời gian chờ?
6. Vì sao ví dụ đọc `loadEventEnd` ở một tác vụ timer sau callback `load`, trong khi việc gắn listener nút không dùng timer?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Bộ phân tích xử lý luồng ký tự dần theo đầu vào và dựng cây từ token đã có. Chưa nhận hết phản hồi không có nghĩa mọi phần của cây đều chưa tồn tại.
2. Chưa. Phải đọc thân bằng phương thức như `response.json()`, kiểm tra dữ liệu, rồi chủ động cập nhật DOM. Nhận phản hồi, đọc dữ liệu và kết xuất là các bước khác nhau.
3. Không. Các thay đổi cây không buộc trình duyệt trình bày một khung hình sau mỗi câu lệnh. Cần phân biệt thứ tự chạy mã với các cơ hội kết xuất.
4. Sự kiện này không chờ mọi ảnh hoàn tất. Tính năng cần theo dõi thành công hoặc lỗi của ảnh liên quan; sự tồn tại phần tử `img` và dữ liệu tài nguyên là hai điều kiện khác nhau.
5. Phần tử có thể chưa được tạo tại thời điểm gọi, hoặc không nằm trong cây tài liệu/ngữ cảnh đang truy vấn. Xem Elements, đúng execution context và cấu trúc thực tế trước; độ trễ không sửa được selector trỏ sai tài liệu.
6. Trong callback `load`, sự kiện vẫn đang được xử lý nên mốc kết thúc của chính nó chưa hoàn tất. Timer ở đây chỉ dời việc đọc mốc sang tác vụ sau; nút đã tồn tại khi script `defer` chạy nên gắn listener không cần đoán bằng thời gian.

</details>

## Checklist trước khi xuất bản

- [ ] Tệp thực sự lưu UTF-8 và khai báo charset phù hợp ở đầu HTML.
- [ ] Đã đối chiếu HTML Response với cây Elements trước khi sửa selector.
- [ ] Mã chỉ truy vấn phần tử bắt buộc sau khi chúng được tạo trong đúng tài liệu.
- [ ] Script có phụ thuộc DOM ban đầu dùng cách nạp hoặc tín hiệu readiness phù hợp, không dùng độ trễ cố định.
- [ ] Mã nạp sau `DOMContentLoaded` không chờ lại sự kiện đã qua.
- [ ] Trường hợp thiếu phần tử bắt buộc được thử và không gắn listener lên giao diện không hoàn chỉnh.
- [ ] Yêu cầu dữ liệu có nhánh thành công, mảng rỗng, HTTP lỗi và dữ liệu không hợp lệ riêng.
- [ ] Mốc Navigation Timing được đọc đúng giai đoạn, không gán toàn bộ khoảng chờ cho parser.
- [ ] Mỗi lần so sánh hiệu năng đều ghi rõ điều kiện cache, mô phỏng mạng và thay đổi mã.

## Ghi nhớ

Hãy giữ riêng ba mô hình: **luồng tài liệu được phân tích**, **cây DOM hiện tại** và **trạng thái của tính năng ứng dụng**. Khi một phép truy vấn trả `null`, kiểm tra cây và thời điểm trước. Khi giao diện thiếu dữ liệu, kiểm tra yêu cầu và hợp đồng dữ liệu. Khi cần đo tải trang, chọn mốc có đúng ý nghĩa thay vì dùng một thời gian chờ cố định cho mọi vấn đề.

## Tài liệu tham khảo

- [WHATWG HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html) — tra cứu luồng đầu vào, tokenization, dựng cây và các bước sau khi parser kết thúc.
- [WHATWG DOM Standard](https://dom.spec.whatwg.org/) — tra cứu cây nút, phần tử, nút văn bản và những khái niệm mà DOM API thao tác.
- [WHATWG HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) — tra cứu cách xử lý script classic, `defer`, `async` và module.
- [WHATWG HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#document-readiness) — tra cứu `readyState` và chuyển trạng thái của tài liệu.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/) — tra cứu yêu cầu, phản hồi và cơ chế lấy tài nguyên, tách khỏi cập nhật DOM của ứng dụng.
- [W3C Navigation Timing Level 2](https://www.w3.org/TR/navigation-timing-2/) — tra cứu ý nghĩa các mốc thời gian của lần điều hướng.
