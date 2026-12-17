# Tải script với classic script, defer, async và module

> **Trọng tâm:** Chọn cách nạp script theo điều kiện DOM và quan hệ phụ thuộc, không theo thứ tự phản hồi mạng của một lần tải. Tách việc mã bắt đầu chạy khỏi việc tính năng đã sẵn sàng, rồi nối các bước bất đồng bộ bằng hợp đồng rõ ràng thay vì thời gian chờ cố định.

## Mục tiêu học tập

- Dự đoán thời điểm truy cập DOM của classic script, classic `defer`, `async` và module trong HTML ban đầu.
- Chọn cách khai báo phụ thuộc giữa hai tệp mà không dựa vào tốc độ mạng.
- Thiết kế module điểm vào và tính năng `import()` tùy chọn với trạng thái tải, thành công và lỗi riêng.
- Kiểm chứng thành phần được nạp sớm hoặc muộn mà không bỏ lỡ khởi tạo hoặc gắn listener trùng.
- Chẩn đoán lỗi đường dẫn, MIME, export và vòng đời bằng Network cùng Console.

Một lỗi nạp JavaScript thường bị hiểu nhầm là lỗi chọn phần tử DOM: mã tìm `#start`, nhận `null`, rồi được sửa bằng một khoảng chờ cố định. Cách sửa đó có thể tình cờ chạy trên máy nhanh nhưng lại hỏng khi tài nguyên được lấy từ cache, mạng chậm hoặc thứ tự tải thay đổi. Cần xác định **mã được thực thi vào lúc nào** và **mã phụ thuộc vào điều gì** trước khi chọn thuộc tính cho thẻ `script`.

Trong nền tảng JavaScript của trình duyệt, HTML là nơi khai báo điểm vào; Web APIs cung cấp DOM và sự kiện; hệ thống module mô tả quan hệ giữa các tệp. Bài học nối ba phần này để chọn một cách khởi tạo có bảo đảm rõ ràng, thay vì dựa vào thời gian tải đo được ở một lần chạy.

## 1. Tách ba thời điểm trước khi suy luận

Đối với một tệp JavaScript ngoài, ít nhất có ba sự kiện khác nhau:

1. Trình duyệt **phát hiện** tài nguyên cần tải, chẳng hạn khi đọc thẻ có `src`.
2. Tệp được **tải** từ mạng hoặc cache; với module, các phụ thuộc còn phải được tìm và tải.
3. Mã được **thực thi** theo loại script và cơ chế lập lịch của trình duyệt.

Tải xong không có nghĩa mã đã chạy. Một file `defer` có thể đã có trong cache nhưng vẫn phải đợi HTML được phân tích xong. Ngược lại, file `async` có thể được thực thi khi parser chưa tạo đến phần tử mà mã cần dùng.

Cũng cần phân biệt hai dạng chặn:

- **Chặn phân tích HTML:** parser không tiếp tục dựng phần DOM ở phía sau cho đến khi script thích hợp được xử lý.
- **Chiếm luồng chính khi thực thi:** mã đồng bộ dài vẫn làm chậm tương tác và công việc khác trên luồng chính, dù tệp được tải bằng `async`, `defer` hay module.

Không có thuộc tính nào trong ba thuộc tính trên tự biến JavaScript thành tác vụ chạy trên Web Worker. Chúng chủ yếu thay đổi lịch nạp và lịch bắt đầu thực thi. Nếu vòng lặp đồng bộ chiếm hàng trăm mili giây, việc đổi `defer` thành `async` không làm vòng lặp ấy trở nên không chặn giao diện.

Có thể đọc một cấu hình script bằng ba câu hỏi: **parser có tiếp tục trong khi tải không, DOM nào chắc chắn đã tồn tại khi chạy, quan hệ phụ thuộc được biểu đạt ở đâu?**

### Sơ đồ chọn cơ chế cho thẻ trong HTML ban đầu

```mermaid
flowchart TD
    A["Xác định loại script và phụ thuộc"] --> B{"Là module?"}
    B -->|Không| C{"Classic có async?"}
    C -->|Có| D["Tải song song; chạy khi sẵn sàng"]
    C -->|Không| E{"Classic ngoài có defer?"}
    E -->|Có| F["Tải song song; đợi parse và thứ tự thẻ"]
    E -->|Không| G["Xử lý classic theo parser"]
    B -->|Có| H{"Module có async?"}
    H -->|Có| I["Tải đồ thị; chạy khi sẵn sàng"]
    H -->|Không| J["Tải đồ thị; đợi parse"]
    D --> K["Kiểm tra điều kiện DOM và phụ thuộc của tính năng"]
    F --> K
    G --> K
    I --> K
    J --> K
```

Sơ đồ không áp nguyên xi cho thẻ tạo bằng JavaScript: xem mục 8 để tách trường hợp đó. Các nhánh nói về cơ chế nạp và bắt đầu thực thi, không hứa rằng Fetch hoặc công việc bất đồng bộ của ứng dụng đã hoàn tất.

## 2. Classic script mặc định: thứ tự rõ nhưng có thể giữ parser lại

Khi không khai báo `type="module"`, một thẻ JavaScript thông thường là classic script:

```html
<script src="./settings.js"></script>
<script src="./screen.js"></script>
```

Với các thẻ do parser đọc trong HTML ban đầu và không có `async` hoặc `defer`, parser xử lý script trước khi đi tiếp. Đây là lý do đặt một script truy vấn DOM trong `head` có thể gặp `null`:

```html
<head>
  <script>
    const saveButton = document.querySelector("#save");
    console.log(saveButton); // Nút ở body phía dưới chưa được parser tạo.
  </script>
</head>
<body>
  <button id="save" type="button">Lưu</button>
</body>
```

Không nên giải thích hiện tượng này bằng câu “trình duyệt chưa tải xong trang” quá chung chung. Chính xác hơn: **tại lúc đoạn mã thực thi, cây DOM chưa có nút ở vị trí phía sau nó trong luồng HTML**.

Một lựa chọn đơn giản cho trang nhỏ là đặt script sau các phần tử nó sử dụng:

```html
<body>
  <button id="save" type="button">Lưu</button>
  <p id="notice" role="status"></p>
  <script src="./screen.js"></script>
</body>
```

Khi script này chạy, các phần tử đứng trước nó trong HTML bình thường đã được dựng. Tuy nhiên, tài nguyên script được khai báo muộn hơn trong tài liệu; đây không phải bằng chứng rằng trang sẽ đạt hiệu năng tốt hơn một cách khác. Hãy đo trong điều kiện thực tế nếu mục tiêu là tối ưu tốc độ.

Đừng lấy quy tắc thứ tự của hai script classic mặc định rồi áp sang mọi cách nạp khác. Khi thay cả hai thẻ thành `async`, bảo đảm về thứ tự giữa hai tệp không còn như cũ.

## 3. `defer`: thích hợp cho classic script cần DOM ban đầu

Với classic script ngoài, `defer` cho phép quá trình tải diễn ra trong lúc HTML tiếp tục được phân tích, còn việc chạy được hoãn đến sau khi parser hoàn tất tài liệu:

```html
<head>
  <script defer src="./settings.js"></script>
  <script defer src="./screen.js"></script>
</head>
```

Hai classic script `defer` được đặt theo thứ tự trên sẽ được thực thi theo thứ tự khai báo. Nếu `screen.js` sử dụng một API đồng bộ do `settings.js` thiết lập, đây là một cách tổ chức cũ nhưng dễ đọc. Việc tệp thứ hai tải xong trước không cho nó quyền chạy trước tệp thứ nhất.

Một thiết kế tốt vẫn phải làm rõ đâu là API dùng chung. Đừng rải biến toàn cục và hy vọng mọi file nhận đúng trạng thái. Với mã mới, quan hệ `import` thường bền vững hơn việc duy trì một danh sách thẻ phụ thuộc nhau bằng tay.

Các điều không nên suy ra từ `defer`:

- Nó không đợi mọi yêu cầu Fetch của ứng dụng hoàn tất.
- Nó không bảo đảm ảnh, font hoặc phần tử được một component tạo về sau đã sẵn sàng.
- Nó không làm tác vụ đồng bộ nặng trở thành tác vụ nền.
- Nó không tự xử lý lỗi tải, lỗi cú pháp hoặc lỗi runtime.

`defer` chỉ có ý nghĩa nạp hoãn đối với **classic script có `src`**. Thêm `defer` vào một classic script inline không biến đoạn mã đó thành callback sau parse:

```html
<script defer>
  console.log("Đây vẫn là classic script inline, không được hoãn nhờ defer.");
</script>
```

Muốn hoãn đoạn inline theo vòng đời DOM, chọn module inline hoặc tự đăng ký logic khởi tạo phù hợp. Không dùng một thuộc tính bị bỏ qua làm nền tảng cho tính đúng đắn.

## 4. `async`: chọn khi script thật sự độc lập

Một classic script ngoài có `async` được chạy khi nó sẵn sàng theo cơ chế của trình duyệt, không đợi parser hoàn tất và không nhận bảo đảm thứ tự theo vị trí của các thẻ:

```html
<script async src="./independent-widget.js"></script>
```

Một widget phù hợp cần tự quản lý phụ thuộc và vòng đời của mình. “Tệp nhỏ” không đồng nghĩa “độc lập”. Nếu nó cần một thư viện trước đó, cần phần tử cuối trang hoặc phải khởi tạo trước ứng dụng khác, các ràng buộc đó phải được giải quyết bằng thiết kế, không phải bằng hy vọng mạng tải theo thứ tự.

Ví dụ không có bảo đảm đúng:

```html
<script async src="./chart-library.js"></script>
<script async src="./draw-chart.js"></script>
```

Nếu tệp thứ hai gọi API do tệp thứ nhất cung cấp, một lần chạy thành công chỉ cho biết lần đó thư viện đã sẵn sàng. Nó không chứng minh thứ tự hợp lệ cho lần tải sau. Với classic script, có thể dùng hai thẻ `defer` đúng thứ tự; với hệ thống module, khai báo thư viện bằng `import`.

Khi một script có cả `async` lẫn `defer`, không được hiểu là “vừa chạy sớm vừa đợi DOM”. Trong trình duyệt có hỗ trợ `async`, hành vi `async` được ưu tiên. Hãy chọn chủ ý một mô hình thay vì ghép thuộc tính để cầu an toàn.

### Khởi tạo một thành phần có thể được nạp sớm hoặc muộn

Nếu thời điểm nạp không do thành phần kiểm soát, dùng trạng thái tài liệu để quyết định cách tiếp cận DOM:

```js
function mountWidget() {
  const host = document.querySelector("#widget");
  if (!host) {
    console.warn("Không có vùng #widget cho thành phần này.");
    return;
  }
  if (host.dataset.mounted === "true") return;

  host.dataset.mounted = "true";
  host.textContent = "Thành phần đã khởi tạo";
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", mountWidget, { once: true });
} else {
  mountWidget();
}
```

Nhánh này giải quyết việc **DOM ban đầu đã được parse hay chưa** và tránh chờ lại một sự kiện đã phát. Cờ trên `host` giúp chống gọi mount hai lần cho cùng một phần tử. Nó không thay thế cơ chế quản lý component đầy đủ và không có nghĩa mọi tài nguyên hoặc mọi script khác của trang đã xong.

Đặc biệt, `readyState === "interactive"` có thể xuất hiện trước `DOMContentLoaded`; nếu mount còn phụ thuộc vào một ứng dụng khác khởi tạo bất đồng bộ, cần chờ hợp đồng riêng của ứng dụng đó, chẳng hạn một Promise được trả về từ hàm khởi tạo.

## 5. Module: biểu đạt sự phụ thuộc thay vì đoán thứ tự tệp

Điểm vào module được khai báo trong HTML:

```html
<script type="module" src="./main.js"></script>
```

Trong `main.js`, một static import mô tả phần mã cần dùng:

```js
import { formatLessonCount } from "./format.js";

const output = document.querySelector("#summary");
if (output) {
  output.textContent = formatLessonCount(3);
}
```

Với module được khai báo trong HTML ban đầu và không có `async`, trình duyệt tải điểm vào cùng đồ thị phụ thuộc, rồi bắt đầu thực thi theo cơ chế module sau khi phân tích HTML xong. Không cần thêm `defer` để nhận hành vi mặc định đó; thuộc tính `defer` không đổi cách xử lý module.

Điểm khác biệt quan trọng với classic script:

| Vấn đề thiết kế | Classic script | JavaScript module |
| --- | --- | --- |
| Khai báo quan hệ giữa file | Thường qua thứ tự thẻ hoặc API toàn cục | Dùng `import` và `export` |
| Phạm vi ở mức file | Có thể tương tác với môi trường toàn cục theo quy tắc classic | Có phạm vi module riêng |
| Chế độ ngôn ngữ | Không mặc định strict mode cho mọi tệp | Module chạy trong strict mode |
| Đường dẫn phụ thuộc | Không có static import ở mức script | Specifier được hệ thống module giải quyết |
| Tải khác origin | Phải phân biệt chính sách của loại script | Fetch module khác origin cần đáp ứng CORS |

Khai báo `const` trong module không tự tạo `window.tenBien`. Chuyển một file classic sang `type="module"` vì muốn hoãn chạy có thể làm hỏng mã khác đang dựa vào biến toàn cục. Hãy chuyển quan hệ sử dụng sang `export`/`import` một cách rõ ràng.

Ví dụ dưới đây không yêu cầu `window.formatLessonCount`:

```js
// format.js
export function formatLessonCount(value) {
  if (!Number.isInteger(value) || value < 0) {
    throw new TypeError("Số bài phải là số nguyên không âm.");
  }
  return `${value} bài đã chọn`;
}
```

Một module thông thường có thể được nhiều nơi import mà không lặp lại việc đánh giá cùng một module đã được giải quyết trong cùng môi trường module. Tuy nhiên, đừng dựa vào chuỗi URL khác nhau để “tạo một module mới” một cách tùy tiện. Tách hàm và dữ liệu để gọi lại công việc cần thiết dễ kiểm soát hơn dùng lại side effect của quá trình nạp.

### Module không đồng nghĩa với Web Worker

`type="module"` trên thẻ `script` của trang vẫn đưa mã vào môi trường trang. Một phép tính đồng bộ dài trong module vẫn có thể gây giật giao diện. `Worker` là một cơ chế khác, có ngữ cảnh và mô hình trao đổi thông điệp riêng.

### Module có `async` và công việc sau `await`

`<script type="module" async>` bỏ bảo đảm chờ HTML parse xong của điểm vào mặc định. Đồ thị phụ thuộc vẫn phải được xử lý đúng theo ngữ nghĩa module, nhưng entry không nên tự giả định các nút DOM phía sau đã tồn tại.

Ngoài ra, **bắt đầu đánh giá module** và **hoàn tất mọi công việc bất đồng bộ bên trong nó** là hai khái niệm khác nhau. Không xem `DOMContentLoaded` là tín hiệu rằng Fetch, timer, dynamic import hoặc phần tiếp tục sau top-level `await` đã hoàn tất. Một module cần dữ liệu trước khi kích hoạt nút phải biểu đạt điều kiện đó bằng trạng thái ứng dụng hoặc Promise riêng.

## 6. Sản phẩm mẫu: trang chọn bài với một module điểm vào

Ta xây một trang nhỏ có hai nhu cầu khác nhau:

- Ngay khi trang có DOM ban đầu: người học bấm để tăng số bài đã chọn.
- Chỉ khi cần xem hướng dẫn: tải module hướng dẫn bằng `import()`.

Ví dụ không cần API, thư viện ngoài hoặc dữ liệu thật. Tạo ba file sau trong một thư mục bài tập và phục vụ chúng bằng máy chủ HTTP của môi trường học tập. Tránh mở trực tiếp bằng `file://`, vì module còn chịu các quy tắc tải tài nguyên và origin.

`index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chọn bài học</title>
  <script type="module" src="./main.js"></script>
</head>
<body>
  <main>
    <h1>Chọn bài học</h1>
    <button id="add" type="button">Thêm một bài</button>
    <p id="count" role="status">0 bài đã chọn</p>

    <button id="help" type="button">Xem hướng dẫn</button>
    <p id="help-status" role="status"></p>
    <section id="help-panel" aria-label="Hướng dẫn" hidden></section>
  </main>
</body>
</html>
```

`main.js`:

```js
const addButton = document.querySelector("#add");
const countOutput = document.querySelector("#count");
const helpButton = document.querySelector("#help");
const helpStatus = document.querySelector("#help-status");
const helpPanel = document.querySelector("#help-panel");

if (!addButton || !countOutput || !helpButton || !helpStatus || !helpPanel) {
  console.error("Không đủ phần tử để khởi tạo trang chọn bài.");
} else {
  let selected = 0;
  let helpRequest = null;

  addButton.addEventListener("click", () => {
    selected += 1;
    countOutput.textContent = `${selected} bài đã chọn`;
  });

  helpButton.addEventListener("click", async () => {
    if (helpRequest !== null) return;

    helpButton.disabled = true;
    helpStatus.textContent = "Đang tải hướng dẫn…";
    const request = import("./help.js");
    helpRequest = request;

    try {
      const { renderHelp } = await request;
      if (typeof renderHelp !== "function") {
        throw new TypeError("Module hướng dẫn không có hàm renderHelp.");
      }
      renderHelp(helpPanel);
      helpStatus.textContent = "Hướng dẫn đã sẵn sàng.";
    } catch (error) {
      helpStatus.textContent = "Chưa mở được hướng dẫn. Hãy kiểm tra tài nguyên và thử lại.";
      console.error("Không tải hoặc hiển thị được hướng dẫn.", error);
    } finally {
      helpRequest = null;
      helpButton.disabled = false;
    }
  });
}
```

`help.js`:

```js
export function renderHelp(panel) {
  const heading = document.createElement("h2");
  heading.textContent = "Cách dùng";

  const description = document.createElement("p");
  description.textContent = "Bấm Thêm một bài để tăng số lượng. Mục hướng dẫn chỉ được yêu cầu khi bạn cần.";

  panel.replaceChildren(heading, description);
  panel.hidden = false;
}
```

### Quan sát để kiểm chứng thiết kế

1. Tải lại trang và mở Network. Điểm vào `main.js` được yêu cầu khi tải trang. Trong ví dụ này, không có static import tới `help.js`, nên trình duyệt chưa cần yêu cầu `help.js` chỉ vì entry chạy.
2. Bấm “Thêm một bài” ba lần. Vùng trạng thái phải báo `3 bài đã chọn` mà không cần mở hướng dẫn.
3. Bấm “Xem hướng dẫn”. Một yêu cầu cho `help.js` xuất hiện nếu module chưa được cung cấp từ cache hoặc môi trường nạp. Sau đó nội dung hướng dẫn được tạo và vùng ẩn được hiển thị.
4. Bấm mở hướng dẫn lần nữa. Không cần một phản hồi mạng mới cho mỗi cú bấm; việc import và cache module khác với việc gọi lại `renderHelp`. Dù hàm chạy lại, `replaceChildren()` tránh nối thêm một bản hướng dẫn trùng lặp.
5. **Nhánh biên: tài nguyên tùy chọn bị thiếu.** Trong bản sao bài tập, đổi tên file `help.js` nhưng giữ đường dẫn trong `main.js`. Tải lại trang, rồi mở hướng dẫn. Bộ đếm vẫn sử dụng được; thông báo hướng dẫn đi vào nhánh lỗi và nút được mở lại.

Đừng dùng kết quả bước 5 để suy ra mọi lỗi sẽ tự khỏi khi bấm lại. Các loại lỗi module và cache không có cùng hành vi thử lại. Sau khi sửa đường dẫn hoặc mã nguồn trong bài tập, tải lại trang để có lần kiểm thử sạch. Lệnh `import()` trả Promise nhưng không cung cấp một tham số `AbortSignal` chuẩn như Fetch.

### Ba quyết định thiết kế và nhánh biên

1. **Điểm vào có hợp đồng DOM.** `main.js` cần các phần tử trong `body` và được khai báo ngay trong HTML ban đầu. Module mặc định đáp ứng điều kiện parse trước khi chạy, nên một entry không `async` diễn đạt chủ đích rõ hơn. Không có lý do để bỏ bảo đảm này rồi bù lại bằng `setTimeout()`.

2. **Tách chức năng chính khỏi phần tùy chọn.** Module hướng dẫn là khả năng tùy chọn, không phải điều kiện cho bộ đếm. `import()` làm ranh giới đó hiện rõ: chỉ chức năng hướng dẫn quản lý trạng thái đang tải và lỗi của phần hướng dẫn. Toàn trang không cần giả vờ rằng `window.load` là tín hiệu tải xong của thao tác người dùng phát sinh sau này.

3. **Một lượt yêu cầu có trạng thái và đường thoát.** Cờ `helpRequest` và trạng thái `disabled` giải quyết hai mặt của cùng một lượt thao tác: không tạo nhiều yêu cầu logic khi người dùng bấm nhanh và cho họ biết nút đang bận. Khối `finally` phục hồi khả năng tương tác ở cả đường thành công lẫn đường lỗi. Ứng dụng lớn có thể cần thêm vòng đời tháo component; ví dụ này giả định các phần tử tồn tại suốt vòng đời trang.

## 7. `DOMContentLoaded`, `load` và “ứng dụng đã sẵn sàng”

Ba mốc này không nên bị trộn thành một:

| Mốc | Nên dùng để suy luận điều gì? | Không đủ để kết luận điều gì? |
| --- | --- | --- |
| `DOMContentLoaded` | HTML ban đầu đã được phân tích; các script hoãn thuộc quy trình tải đã được xử lý theo cơ chế của trình duyệt | Dữ liệu nghiệp vụ, mọi ảnh và mọi tác vụ bất đồng bộ đều hoàn tất |
| `window.load` | Quy trình tải tài liệu cùng những tài nguyên tham gia điều kiện tải đã tới mốc load | Tính năng được mở về sau đã tải; mọi Fetch của ứng dụng đã xong |
| Trạng thái sẵn sàng do ứng dụng quản lý | Những điều kiện mà ứng dụng kiểm soát đã đạt | Bất kỳ điều kiện nào chưa được hợp đồng trạng thái bao phủ |

Khi mục tiêu chỉ là gắn sự kiện vào một nút đã có, chờ `load` thường làm chậm khởi tạo không cần thiết. Khi mục tiêu là hiển thị dữ liệu từ API, `DOMContentLoaded` lại không thay cho việc kiểm tra kết quả API.

Trong ví dụ, bộ đếm sẵn sàng sau khi entry gắn listener thành công. Hướng dẫn sẵn sàng sau khi import trả về và `renderHelp()` hoàn tất. Hai trạng thái đó khác nhau dù chúng thuộc cùng một trang.

Không mặc định một Promise do hàm khởi tạo trả về sẽ được trình duyệt chờ chỉ vì hàm được gọi trong một script `defer`. Nếu bước sau cần kết quả bất đồng bộ của bước trước, hãy kết nối chúng bằng `await`, `.then()` hoặc một API trạng thái được thiết kế rõ.

## 8. Script tạo bằng JavaScript là trường hợp riêng

Các bảo đảm của script parser-inserted không tự chuyển sang mọi thẻ được thêm về sau:

```js
const script = document.createElement("script");
script.src = "./optional-classic-widget.js";
script.addEventListener("load", () => {
  console.log("Đã xử lý tài nguyên classic được chèn.");
});
script.addEventListener("error", () => {
  console.error("Không nạp được tài nguyên classic.");
});
document.head.append(script);
```

Classic script ngoài được tạo như trên thường có hành vi nạp bất đồng bộ. Chỉ đặt `defer` không khiến nó quay lại thành script do parser đọc và chờ DOM theo cùng cơ chế ban đầu.

Nếu hệ thống cũ bắt buộc chèn nhiều classic script có phụ thuộc thứ tự, thiết lập `script.async = false` **trước khi chèn** từng thẻ là một cơ chế cần xem xét; vẫn phải quản lý lỗi, thứ tự thêm và điều kiện DOM riêng. Với mã ứng dụng mới, một hàm `import()` có ranh giới Promise thường giúp biểu đạt nhu cầu rõ hơn.

Cũng không dùng `innerHTML` chứa chuỗi thẻ `script` như một trình nạp tài nguyên cho ứng dụng. Việc tạo DOM và việc thực thi script có các quy tắc riêng. Chọn API nạp mã rõ ràng và chỉ nạp các URL tin cậy do ứng dụng kiểm soát.

## 9. Chẩn đoán theo từng lớp thay vì đổi thuộc tính ngẫu nhiên

Bắt đầu từ lỗi đầu tiên có thể quan sát được, không bắt đầu bằng việc thêm `async` hoặc `defer`:

1. **Thẻ có đúng loại không?** File có static import cần được xử lý như module; một classic script không hiểu cú pháp module chỉ vì tên file là `.mjs`.
2. **URL thực tế là gì?** Kiểm tra Request URL trong Network. Đường dẫn trên thẻ và đường dẫn import trong module không nhất thiết được giải theo cùng tệp cơ sở. Với `import "./help.js"` trong module ngoài, điểm tham chiếu là URL của module đó.
3. **Nội dung phản hồi có phải JavaScript không?** Một máy chủ trả trang HTML lỗi với mã trạng thái thành công vẫn có thể gây lỗi MIME hoặc cú pháp khi tải module. Mở Response thay vì chỉ nhìn cột status.
4. **Tải thành công nhưng mã có lỗi khi chạy không?** Xem Console để tách lỗi import/export, lỗi cú pháp và lỗi runtime. Một yêu cầu HTTP thành công không chứng minh tính năng được mount.
5. **DOM hoặc phụ thuộc đã sẵn sàng chưa?** Kiểm tra `document.readyState`, selector và quan hệ phụ thuộc. Không suy ra thứ tự thực thi từ thứ tự kết thúc của các hàng Network.
6. **Cùng điều kiện kiểm thử không?** Ghi lại cache, throttling và lần tải lại. Nếu thay đổi thuộc tính cùng lúc với cấu hình cache, kết quả rất khó dùng để kết luận nguyên nhân.

Khi mã chạy khác giữa máy phát triển và môi trường triển khai, kiểm tra thêm đường dẫn phân biệt chữ hoa/thường và việc máy chủ phục vụ đúng kiểu nội dung. Không khắc phục lỗi CORS bằng cách nới quyền toàn cục; hãy điều chỉnh chính sách của tài nguyên đúng phạm vi hoặc phục vụ module cùng origin theo thiết kế.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả thực tế | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đổi cả thư viện và mã sử dụng nó sang `async`, rồi gặp hàm chưa tồn tại | Hai file không có bảo đảm thứ tự theo thẻ; lỗi có thể chỉ xuất hiện khi thay mạng hoặc cache | Dùng classic ngoài `defer` đúng thứ tự hoặc `import` phụ thuộc; thử lại với tài nguyên tải theo thứ tự ngược. |
| Thêm `defer` vào classic inline rồi vẫn nhận `null` | Thuộc tính không hoãn classic inline; phần tử phía sau chưa được parser tạo | Đưa mã ra tệp ngoài `defer`, dùng module inline hoặc nhánh kiểm tra DOM; xác nhận nút tồn tại trước khi gắn listener. |
| Dùng timer 500 ms để đợi thư viện | Đồng hồ không biểu đạt kết quả tải; mạng chậm gây lỗi còn mạng nhanh phải chờ thừa | Chờ `import()`, Promise do thư viện cung cấp hoặc thứ tự classic `defer` phù hợp; bỏ timer rồi kiểm thử cả thành công và thất bại. |
| Gọi hàm khởi tạo bất đồng bộ trong `defer` rồi coi `DOMContentLoaded` là tín hiệu dữ liệu xong | Sự kiện tài liệu không chờ mọi Promise do ứng dụng tự tạo; giao diện có thể dùng dữ liệu chưa tồn tại | Trả về và chờ Promise của hàm, quản lý trạng thái tải/lỗi của tính năng; chỉ bật thao tác sau đúng điều kiện. |
| Đổi sang module rồi mã khác không thấy `window.config` | Binding module không tự thành thuộc tính Window; hợp đồng toàn cục ngầm bị đứt | `export` cấu hình và `import` nơi sử dụng, hoặc giữ API chuyển tiếp rõ ràng khi di trú; kiểm tra từng điểm gọi. |
| Chỉ nhìn HTTP 200 khi module không chạy | Máy chủ có thể trả HTML hoặc MIME sai; tải HTTP thành công không chứng minh nạp và đánh giá JavaScript thành công | Đối chiếu Request URL, Response, Content-Type và lỗi Console; sửa tuyến phục vụ đúng tài nguyên thay vì nới quyền toàn cục. |

Không có một lựa chọn tốt nhất cho mọi tệp. Chọn cách nạp theo quan hệ phụ thuộc thực sự rồi đo hiệu năng sau khi tính đúng đắn đã rõ.

## Bài thực hành

1. **Sửa thứ tự cấu hình.** Trang có `settings.js` gán `window.courseConfig = { title: "DOM" }`; `screen.js` đọc cấu hình để cập nhật `#summary` ở cuối `body`. Cả hai đang là classic ngoài `async` trong `head`. Nộp hai thiết kế sửa: một chỉ đổi HTML và một dùng module. Mỗi thiết kế phải ghi điều kiện DOM và quan hệ dữ liệu được bảo đảm, không dùng timer.
2. **Đối chiếu entry có và không có async.** HTML ban đầu khai báo `<script type="module" src="./entry.js">` trong `head`; cuối `body` có `<button id="run">Chạy</button>`. Entry truy vấn nút và gắn listener ngay. Lập bảng cho bản gốc và bản thêm `async`: nút có chắc tồn tại khi entry bắt đầu không, cách làm an toàn là gì, và cần ghi bằng chứng nào khi kiểm thử với mạng/cache khác nhau?
3. **Giữ chức năng chính khi module tùy chọn lỗi.** Một trang đã gắn bộ đếm riêng, giá trị hiện tại là 3. Nút trợ giúp dùng cơ chế `helpRequest`, kiểm tra `renderHelp`, `catch` và `finally` như sản phẩm mẫu. Module tải thành công nhưng chỉ export `version = 1`. Nộp bảng trạng thái trước bấm, trong lúc chờ và sau khi xử lý lỗi: số đếm, vùng trợ giúp, cờ yêu cầu, nút. Giải thích tác động lên cú bấm tăng số đếm tiếp theo.
4. **Mount sớm, muộn và lặp.** Trang có một host `#widget`. Hàm `mountWidget()` phải đặt nội dung và gắn đúng một listener cho host này. Mã có thể được gọi hai lần: lần A khi `readyState = "loading"`, lần B sau `DOMContentLoaded`. Nộp mã khởi tạo dùng trạng thái tài liệu và một dấu hiệu chống mount trùng, cùng ba điều kiện kiểm thử cho nạp sớm, nạp muộn và gọi lặp. Không giả định dữ liệu API đã sẵn sàng.
5. **Đọc dấu vết tải mà không đoán thứ tự.** Cho hai file A và B: B tải xong ở 50 ms, A ở 200 ms; HTML parse xong ở 100 ms. B cần API đồng bộ của A, không có top-level `await`. Xét ba cấu hình độc lập: hai classic `defer` theo thứ tự A–B; hai classic `async`; một module B có `import` từ A. Nộp bảng chỉ ra thứ tự đánh giá nào được bảo đảm, cấu hình nào có thể lỗi và điều gì phải kiểm tra thêm nếu API của A thực tế trả Promise.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Cách HTML là hai classic ngoài `defer`, settings trước screen: parser tiếp tục trong lúc tải, mã chạy sau parse và theo thứ tự thẻ. Cách module là settings export `courseConfig`, screen import nó và HTML chỉ khai báo screen bằng `type="module"` không `async`. DOM ban đầu có trước khi entry bắt đầu; quan hệ dữ liệu nằm trong import thay vì chỉ trong một thuộc tính toàn cục.
2. Bản module không async có bảo đảm đợi parse của HTML ban đầu, nên nút phía sau đã được dựng. Bản async không có bảo đảm đó; giữ entry không async hoặc dùng logic sẵn sàng DOM nếu thành phần cần chạy ở thời điểm không kiểm soát. Ghi cấu hình thẻ, `readyState`, kết quả selector và lỗi Console; một lần không lỗi không chứng minh mọi lần đều an toàn.
3. Trước bấm: số đếm 3, không có yêu cầu và nút dùng được. Khi chờ: số đếm vẫn 3, cờ giữ Promise, nút bị vô hiệu hóa và có thông báo tải. Sau import, kiểm tra export phát hiện thiếu hàm nên vào `catch`; không gọi render, hiển thị lỗi; `finally` đặt cờ về `null` và bật lại nút. Listener bộ đếm độc lập nên cú bấm tăng tiếp theo cho 4. Không gọi nhánh lỗi của trợ giúp là lỗi khởi tạo toàn trang.
4. Một cách triển khai: 
   ```js
   function mountWidget() {
     const host = document.querySelector("#widget");
     if (!host || host.dataset.mounted === "true") return;
     host.dataset.mounted = "true";
     host.textContent = "Widget sẵn sàng";
     host.addEventListener("click", () => console.log("Widget được chọn"));
   }

   if (document.readyState === "loading") {
     document.addEventListener("DOMContentLoaded", mountWidget, { once: true });
   } else {
     mountWidget();
   }
   ```
   Nạp sớm không truy cập host trước khi được dựng; nạp muộn mount ngay thay vì chờ sự kiện đã qua; hai lượt gọi chỉ tạo một listener cho cùng host. Đây là idempotence trong vòng đời host cố định; nếu ứng dụng thay host hoặc tháo component, cần hợp đồng quản lý vòng đời riêng.
5. Classic defer vẫn đánh giá A rồi B sau khi điều kiện tải và parse đáp ứng, dù B tải sớm. Classic async không giữ thứ tự A–B, nên B có thể chạy trước API của A và gặp lỗi. Với B import A, hệ thống module xử lý phụ thuộc trước phần thân B trong trường hợp đồng bộ được nêu. Nếu API chỉ khởi động công việc bất đồng bộ rồi trả Promise, phải chờ chính Promise đó; thứ tự tải hay thứ tự gọi không chứng minh kết quả đã hoàn tất.

</details>

## Câu hỏi tự kiểm tra

1. `defer` có làm một classic script inline đợi HTML parse xong không? Vì sao đây là một bẫy khác với file classic ngoài?
2. Thêm `defer` vào `<script type="module">` có làm module hoãn thêm một giai đoạn không?
3. Một module thực hiện vòng lặp đồng bộ dài có tự chạy trên luồng Worker nhờ `type="module"` không?
4. Trang đã phát `window.load`, rồi người dùng mới bấm mở trợ giúp bằng `import()`. Có thể coi trợ giúp sẵn sàng trước khi Promise import hoàn tất không?
5. Nếu module trợ giúp đã nạp và đánh giá thành công, hai lần import cùng module trong cùng môi trường có buộc mã mức module chạy lại hai lần không? Điều này khác gì với việc gọi `renderHelp()` hai lần?
6. Một yêu cầu `main.js` trả HTTP 200 nhưng Console báo MIME không hợp lệ. Tín hiệu nào cần kiểm tra trước khi thay `async` bằng `defer`?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Không. Cơ chế defer được dùng cho classic có `src`; classic inline vẫn theo cách xử lý của nó tại vị trí được parser gặp. Vì vậy không thể thêm thuộc tính rồi mặc định nút phía sau đã tồn tại.
2. Không. Thuộc tính này không đổi cách nạp module; module trong HTML ban đầu không async đã có cơ chế bắt đầu sau parse.
3. Không. Module là cách tổ chức và nạp mã, không phải cơ chế chuyển luồng. Mã đồng bộ của trang vẫn có thể chiếm luồng chính và làm chậm giao diện.
4. Không. Lượt import mới là công việc của tính năng, không được sự kiện load đã qua bao phủ. Chỉ báo sẵn sàng sau khi import và thao tác hiển thị cần thiết thực sự thành công.
5. Không bắt buộc đánh giá lại cùng module đã thành công. Hàm export vẫn có thể được gọi lại; ở sản phẩm mẫu, `replaceChildren()` giữ một bản nội dung khi `renderHelp()` chạy lần nữa. Không đồng nhất cache module với cache đầu ra hàm.
6. Kiểm tra URL thực, Content-Type và nội dung Response. Máy chủ có thể trả HTML dự phòng thay cho JavaScript; sửa lịch thực thi không sửa được tài nguyên sai loại.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi script được phân loại rõ: classic, module, inline hay ngoài; không dựa vào phần mở rộng file để suy loại.
- [ ] Mã cần DOM ban đầu có bảo đảm parse phù hợp hoặc có nhánh kiểm tra `readyState`.
- [ ] Mã classic phụ thuộc thứ tự không dùng hai thẻ async độc lập.
- [ ] Module entry khai báo quan hệ dữ liệu bằng import/export thay vì thuộc tính Window ngầm.
- [ ] Mục trợ giúp chưa được yêu cầu khi người dùng chỉ dùng bộ đếm.
- [ ] Bấm trợ giúp nhanh trong một lượt chờ không tạo nhiều tác vụ logic.
- [ ] Khi thiếu file hoặc thiếu export trợ giúp, có thông báo lỗi và nút được bật lại.
- [ ] Chức năng chính vẫn hoạt động sau khi trợ giúp thất bại.
- [ ] Kiểm thử nạp muộn không bị treo vì chờ lại DOMContentLoaded đã qua.
- [ ] Network và Console đã được đối chiếu cho đường dẫn, MIME và lỗi thực thi, với cấu hình cache/mạng được ghi rõ.

## Ghi nhớ

Lịch tải không thay cho quan hệ phụ thuộc. Chọn mô hình theo điều kiện tính đúng đắn trước, quản lý trạng thái bất đồng bộ của từng tính năng riêng, rồi mới đo và tối ưu hiệu năng.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element): Tra cứu thuộc tính nạp và sự khác nhau giữa classic script, module script, script inline và script được chèn.
- [WHATWG HTML Living Standard: The end](https://html.spec.whatwg.org/multipage/parsing.html#the-end): Tra cứu quy trình kết thúc phân tích tài liệu và các bước phát sự kiện tải.
- [MDN: JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): Tham khảo môi trường chạy module trong trình duyệt, import/export, MIME và cách phục vụ tệp.
- [MDN: import()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import): Tra cứu giá trị trả về, trường hợp lỗi và cách nạp module theo nhu cầu.
- [MDN: Document DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): Đối chiếu tình huống listener được đăng ký muộn và công việc tiếp tục sau thao tác bất đồng bộ.
