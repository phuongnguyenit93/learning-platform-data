# DOMContentLoaded, load và thời điểm khởi tạo ứng dụng

> **Trọng tâm:** Chọn thời điểm khởi tạo bằng điều kiện mà tính năng thực sự cần: DOM đã được phân tích, tài nguyên cụ thể đã tải hoặc dữ liệu đã được kiểm tra. Nguyên tắc cốt lõi là tách các điều kiện ấy và chỉ để một nơi sở hữu việc gắn hành vi, thay vì dùng `load` hay một timer làm dấu hiệu hoàn tất cho mọi công việc.

## Mục tiêu học tập

- Phân biệt readiness của tài liệu với trạng thái tải tài nguyên và dữ liệu ứng dụng.
- Viết nhánh khởi tạo dùng được cả trước và sau `DOMContentLoaded` mà không bỏ lỡ lần chạy.
- Ngăn listener bị gắn lặp khi một entry có nhiều đường gọi khởi tạo.
- Thiết kế luồng tải dữ liệu có trạng thái thành công, lỗi và thử lại độc lập với DOM.
- Đối chiếu log và Navigation Timing để chứng minh tính năng đã sẵn sàng theo đúng hợp đồng.

Một trang học có thể đã hiện tiêu đề nhưng nút chưa có listener, đã bấm được nhưng danh sách khóa học vẫn đang chờ dữ liệu, hoặc đã phát `load` nhưng một tính năng được mở muộn chưa khởi tạo. Các trạng thái ấy không mâu thuẫn: chúng trả lời những câu hỏi khác nhau.

Bài học này thuộc nền tảng JavaScript trong trình duyệt. Ta sẽ chọn điểm bắt đầu cho mã DOM, tách việc dựng giao diện khỏi việc tải dữ liệu và kiểm chứng quyết định bằng một trang thí nghiệm có log. Không dùng “đợi một giây” như điều kiện đúng đắn của ứng dụng.

## 1. Hỏi ứng dụng cần gì trước khi chọn sự kiện

Trước khi gắn listener, viết điều kiện mà thao tác thực sự cần:

| Thao tác của ứng dụng | Điều kiện cần kiểm tra trong thiết kế |
| --- | --- |
| Gắn sự kiện cho nút có sẵn trong HTML | Parser đã tạo nút và mã chọn đúng nút |
| Hiển thị danh sách khóa học từ máy chủ | Yêu cầu dữ liệu thành công, dữ liệu đúng cấu trúc và vùng kết xuất còn tồn tại |
| Hiển thị kích thước tự nhiên của ảnh | Chính ảnh ấy tải thành công và có kích thước hợp lệ |
| Khởi tạo bảng được chèn khi người dùng mở hộp thoại | Bảng vừa được tạo hoặc gắn vào giao diện theo hợp đồng của tính năng |
| Ghi nhận mốc tải tài liệu | Mốc vòng đời tương ứng đã xảy ra và API đo có dữ liệu |

Bảng này là cách phân tích yêu cầu, không phải một sự kiện chung thay thế cho mọi trường hợp. Nếu một tính năng cần cả DOM và dữ liệu thì việc một điều kiện đạt không chứng minh điều kiện kia đã đạt.

Ví dụ, trang có thể cho phép mở bộ lọc ngay, đồng thời giữ nút “Đăng ký” ở trạng thái chưa dùng được cho đến khi nhận danh sách lớp. Chờ toàn bộ trang rồi mới gắn mọi nút thường khiến người dùng phải đợi một phụ thuộc không liên quan.

## 2. Ba giá trị readyState và hai mốc thường dùng

`document.readyState` biểu diễn trạng thái tải của **tài liệu đang đọc**:

- `loading`: tài liệu còn đang được phân tích.
- `interactive`: việc phân tích HTML đã hoàn tất; đây không phải bằng chứng tất cả khởi tạo ứng dụng đã xong.
- `complete`: tài liệu đã đi đến trạng thái hoàn tất tải.

Khi giá trị đổi, tài liệu phát `readystatechange`. Chuyển sang `interactive` diễn ra trước khi xử lý xong nhóm script phải chạy sau phân tích; vì vậy không đồng nhất `interactive` với “listener `DOMContentLoaded` đã chạy”. Quy tắc của trạng thái được định nghĩa trong [HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#current-document-readiness).

`DOMContentLoaded` được phát tại `document` trong quy trình kết thúc phân tích. Mốc ấy nằm sau việc xử lý nhóm script được trì hoãn đến sau phân tích; không phải tín hiệu mọi ảnh đã tải. Script classic ngoài có `defer` và module không `async` là những trường hợp quan trọng cần xét. Một đoạn mã đang chạy đồng bộ lâu cũng có thể làm mốc này đến muộn. Xem [HTML Standard: The end](https://html.spec.whatwg.org/multipage/parsing.html#the-end).

`load` của trang được nghe trên `window`. Nó liên quan đến việc hoàn tất tải tài liệu và các tài nguyên tham gia điều kiện tải, không phải mọi yêu cầu mà ứng dụng có thể tạo trong tương lai. Tài nguyên lazy-loading không tạo ra bảo đảm “đã tải hết” tại mốc này. Một ảnh lỗi cũng cần được xử lý riêng, không suy thành công từ `window.load`.

Mô hình đơn giản để đọc một lần điều hướng thông thường:

```mermaid
flowchart TD
    A["HTML đang được phân tích"] --> B["Readiness chuyển sang interactive"]
    B --> C["Xử lý nhóm script sau phân tích"]
    C --> D["Phát DOMContentLoaded"]
    D --> E["Giải quyết các điều kiện tải tài liệu còn lại"]
    E --> F["Readiness complete; tiếp đến phát window load"]
    C -. "Mã ứng dụng có thể khởi động yêu cầu" .-> G["Dữ liệu ứng dụng đang chờ"]
    G --> H{"Kết quả hợp lệ?"}
    H -->|Có| I["Kết xuất và đánh dấu tính năng sẵn sàng"]
    H -->|Không| J["Báo lỗi và cung cấp đường thử lại"]
```

Đây là sơ đồ định hướng, không phải bảng thời gian tính bằng mili giây. Trình duyệt không hứa chênh lệch cố định giữa các mốc. Không dùng sơ đồ này để suy rằng mọi Promise của module hoặc mọi công việc bất đồng bộ được khởi động trong script đều đã hoàn tất.

## 3. Mẫu khởi tạo không bỏ lỡ mã nạp muộn

Đoạn mã sau thường bị lỗi khi được nạp sau mốc cần nghe:

```js
document.addEventListener("DOMContentLoaded", () => {
  mountCourseFilters();
});
```

Nếu `DOMContentLoaded` đã đi qua, listener mới không được gọi lại cho lịch sử ấy. Với một thao tác chỉ phụ thuộc DOM ban đầu, kiểm tra trạng thái trước:

```js
function startWhenDomIsParsed(start) {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else {
    start();
  }
}
```

Hàm này có nghĩa **“chạy khi DOM đã được phân tích”**, không có nghĩa **“luôn chạy đúng sau toàn bộ listener DOMContentLoaded khác”**. Ở nhánh `interactive`, nó có thể gọi ngay trước khi sự kiện đó được phát. Nếu `start` cần cấu hình của một module khác thì truyền cấu hình hoặc chờ Promise do module ấy cung cấp; không lấy trạng thái tài liệu làm bằng chứng thay thế.

Cặp kiểm tra `loading` và đăng ký listener đồng bộ không có khoảng trống để một tác vụ tải tài liệu khác chen ngang giữa hai câu lệnh trên. Tuy nhiên, nếu tự chèn `await`, bộ hẹn giờ hoặc một công việc bất đồng bộ vào giữa chúng thì đã thay đổi mẫu và phải phân tích lại. Ví dụ và giải thích về mã nạp muộn có trong [MDN: DOMContentLoaded](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event).

`{ once: true }` chỉ giới hạn số lần **listener đó** được gọi. Nó không bảo đảm `mountCourseFilters()` chỉ có một người gọi. Hai nơi đăng ký hai callback khác nhau vẫn có thể gắn hai bộ listener vào cùng nút. Vì vậy, ứng dụng còn cần ownership khởi tạo rõ ràng hoặc hàm khởi tạo có chốt chống lặp. Tùy chọn listener được quy định trong [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget).

## 4. Chọn cách nạp script phù hợp với phụ thuộc

Đối với script trong HTML, các lựa chọn có ý nghĩa khác nhau:

| Kiểu khai báo | Cách nghĩ khi chọn cho mã khởi tạo |
| --- | --- |
| Classic script không `async`/`defer` trong `head` | Có thể chạy trước khi parser tạo phần tử trong `body` |
| Classic script ngoài có `defer` | Tải song song với phân tích, chạy sau khi HTML được phân tích |
| `type="module"` không `async` | Biểu đạt phụ thuộc bằng `import`; được xử lý sau phân tích |
| Script `async` | Không dựa vào việc nó đợi DOM ban đầu; dùng kiểm tra readiness nếu cần |
| Script được tính năng nạp về sau | Không giả định sự kiện tải tài liệu còn ở phía trước |

`defer` không có tác dụng với module. Cách nạp các nhóm script được mô tả trong [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element).

Có thể chọn `defer` làm quy ước cho entry classic của một trang đơn giản, rồi truy vấn các phần tử HTML ban đầu ngay trong entry. Mẫu kiểm tra readiness hữu ích khi cùng đoạn khởi tạo cần dùng ở nhiều đường nạp: đặt sớm, đặt muộn, hoặc được tiện ích gọi lại.

Không cần gói mọi hàm vào cả hai listener `DOMContentLoaded` và `load`. Đó thường chỉ là nhân đôi đường gọi. Hãy chọn một nơi sở hữu việc gắn DOM; tách công việc chờ ảnh hoặc dữ liệu thành thao tác khác.

## 5. Ví dụ hoàn chỉnh: bảng khóa học khởi tạo sớm, tải dữ liệu riêng

### Dữ kiện và đầu ra

Trang thử nghiệm có ba tệp đặt cùng thư mục, được phục vụ qua HTTP bằng máy chủ phát file tĩnh của môi trường học tập:

```text
index.html
boot.js
courses.json
```

Đầu vào ban đầu là hai khóa học trong JSON. Trang cần:

- Ghi các mốc tài liệu vào log để đối chiếu.
- Gắn nút tăng bộ đếm ngay khi DOM dùng được.
- Tải danh sách khóa học độc lập với trạng thái của tài liệu.
- Cho thử gọi lại hàm khởi tạo mà không tăng số listener của nút.
- Hiển thị lỗi dữ liệu và cho phép thử lại, thay vì mắc kẹt ở “Đang tải”.

Không cần ảnh, thư viện hay endpoint bên ngoài. Thí nghiệm không phải benchmark và các thời gian đo được không được coi là hằng số của nền tảng.

### Tệp index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thí nghiệm khởi tạo trang học</title>
  <script>
    (() => {
      const lines = [];

      window.startupLabLog = (label) => {
        const line = `${performance.now().toFixed(1)} ms | ` +
          `${document.readyState} | ${label}`;
        lines.push(line);
        console.log(line);

        const output = document.querySelector("#trace");
        if (output) output.textContent = lines.join("\n");
      };

      document.addEventListener("readystatechange", () => {
        window.startupLabLog("readystatechange");
      });
      document.addEventListener("DOMContentLoaded", () => {
        window.startupLabLog("DOMContentLoaded");
      }, { once: true });
      window.addEventListener("load", () => {
        window.startupLabLog("window load");
      }, { once: true });

      window.startupLabLog("mã quan sát trong head");
    })();
  </script>
  <script defer src="./boot.js"></script>
</head>
<body>
  <main>
    <h1>Khóa học trong trình duyệt</h1>
    <p id="status" role="status">Chưa khởi tạo danh sách.</p>
    <button id="reload" type="button">Tải lại danh sách</button>
    <button id="count" type="button">Đếm lượt bấm</button>
    <button id="mount-again" type="button">Thử khởi tạo lần nữa</button>
    <p>Số lượt bấm: <output id="count-value">0</output></p>
    <ul id="courses"></ul>
    <h2>Dấu vết chạy</h2>
    <pre id="trace"></pre>
  </main>
</body>
</html>
```

Hàm log được tạo sớm để không bỏ lỡ mốc cần quan sát. Một tên trên `window` được dùng có chủ ý làm điểm nối cho đúng bài thí nghiệm này; mã sản phẩm lớn nên tổ chức qua module thay vì thêm các biến toàn cục tùy tiện.

### Tệp boot.js

```js
(() => {
  "use strict";

  let mounted = false;
  let busy = false;
  const log = window.startupLabLog;

  function mount() {
    if (mounted) {
      log("bỏ qua lần mount lặp");
      return;
    }

    const status = document.querySelector("#status");
    const reloadButton = document.querySelector("#reload");
    const countButton = document.querySelector("#count");
    const mountAgainButton = document.querySelector("#mount-again");
    const countOutput = document.querySelector("#count-value");
    const list = document.querySelector("#courses");

    if (!status || !reloadButton || !countButton ||
        !mountAgainButton || !countOutput || !list) {
      console.error("Không thể khởi tạo: thiếu phần tử bắt buộc.");
      return;
    }

    mounted = true;
    let clicks = 0;

    async function loadCourses() {
      if (busy) return;
      busy = true;
      reloadButton.disabled = true;
      status.textContent = "Đang tải dữ liệu khóa học...";
      log("bắt đầu yêu cầu courses.json");

      try {
        const response = await fetch("./courses.json");
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();
        if (!Array.isArray(data) || !data.every((course) =>
          course !== null && typeof course === "object" &&
          typeof course.title === "string" &&
          course.title.trim().length > 0)) {
          throw new Error("JSON phải là danh sách khóa học có title.");
        }

        const items = data.map((course) => {
          const item = document.createElement("li");
          item.textContent = course.title;
          return item;
        });
        list.replaceChildren(...items);
        status.textContent = `Đã nhận ${data.length} khóa học.`;
        log("dữ liệu hợp lệ và danh sách đã kết xuất");
      } catch (error) {
        list.replaceChildren();
        status.textContent = "Không tải được danh sách. Hãy thử lại.";
        console.error("Tải khóa học thất bại:", error);
        log("yêu cầu hoặc dữ liệu thất bại");
      } finally {
        busy = false;
        reloadButton.disabled = false;
      }
    }

    countButton.addEventListener("click", () => {
      clicks += 1;
      countOutput.textContent = String(clicks);
    });
    reloadButton.addEventListener("click", () => {
      void loadCourses();
    });
    mountAgainButton.addEventListener("click", mount);

    log("mount: listener đã gắn");
    void loadCourses();
  }

  log("boot.js bắt đầu chạy");
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount, { once: true });
  } else {
    mount();
  }
})();
```

### Tệp courses.json

```json
[
  { "title": "DOM và truy vấn phần tử" },
  { "title": "Sự kiện và biểu mẫu" }
]
```

### Thử nghiệm và điều kiện quan sát

1. Mở trang qua HTTP, mở Console và Network, rồi tải lại toàn bộ tài liệu.
2. Kiểm tra log trong `head`, log bắt đầu `boot.js`, `DOMContentLoaded` và `window load`.
3. Xác nhận danh sách xuất hiện và trạng thái ghi nhận hai khóa học. Network phải có phản hồi `courses.json` như cấu hình máy chủ.
4. Bấm “Thử khởi tạo lần nữa” ba lần; log phải có các lần bỏ qua. Sau đó bấm nút đếm một lần: số đếm chỉ tăng một.
5. Dùng mô phỏng mạng chậm để quan sát một lần yêu cầu dữ liệu còn đang chờ. Nút đếm không phụ thuộc dữ liệu và phải tiếp tục hoạt động.
6. Trong **bản sao thí nghiệm**, đổi JSON thành `{ "courses": [] }`, tải lại danh sách và kiểm tra nhánh dữ liệu sai. Trạng thái phải báo lỗi, nút tải lại được bật lại.
7. Đổi JSON về dạng đúng rồi thử lại. Một lỗi tải không được buộc người dùng phải tải lại toàn bộ tài liệu để có cơ hội phục hồi.

Không đặt yêu cầu rằng log “dữ liệu hợp lệ” luôn nằm trước hoặc luôn nằm sau `window load`. Đó không phải quan hệ mà ứng dụng này dựa vào. Hợp đồng đúng là: khi danh sách được thông báo sẵn sàng, dữ liệu đã được kiểm tra và đã có các phần tử kết xuất.

### Vì sao tách như vậy?

- **Một nơi gắn DOM.** `mount()` sở hữu các listener; chốt `mounted` giữ lần gọi lại không gắn thêm chúng. Chốt được đặt sau kiểm tra phần tử, tránh coi một lần khởi tạo thiếu DOM là thành công.
- **Một trạng thái cho yêu cầu.** `busy` và nút bị vô hiệu hóa chặn hai lần tải chồng lên nhau trong thiết kế nhỏ này. Nó không làm trang “chờ load”; chỉ giới hạn thao tác tải danh sách.
- **Không coi dữ liệu là HTML.** Mỗi nhãn được ghi bằng `textContent`, nên tiêu đề khóa học được hiển thị như văn bản.
- **Một nhánh lỗi hữu hình.** Mạng lỗi, HTTP lỗi, JSON không đọc được và cấu trúc không đúng đều dẫn về trạng thái người dùng có thể thử lại.
- **Quan sát tách khỏi phụ thuộc.** Logger ghi các mốc để kiểm chứng, nhưng không điều khiển dữ liệu hay quyết định listener của giao diện có được gắn hay chưa.

**Nhánh biên về cấu trúc:** Trong bản sao, xóa `#courses` khỏi HTML. Console phải báo thiếu phần tử, không phát sinh lỗi gọi `replaceChildren` trên `null`, và `mount()` không đặt chốt hoàn tất. Đây là lỗi hợp đồng giữa HTML với entry, không phải lý do tăng thời gian chờ.

## 6. Chờ đúng phụ thuộc thay vì chờ “toàn bộ ứng dụng”

Nếu bước tiếp theo cần cấu hình tải về, biểu đạt điều kiện đó trong luồng chương trình:

```js
async function startFeature() {
  const root = document.querySelector("#feature");
  if (!root) throw new Error("Thiếu vùng hiển thị tính năng.");

  root.textContent = "Đang chuẩn bị tính năng...";
  const response = await fetch("./feature-config.json");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);

  const config = await response.json();
  if (config === null || typeof config !== "object" ||
      typeof config.label !== "string") {
    throw new Error("Cấu hình tính năng không hợp lệ.");
  }

  root.textContent = config.label;
}
```

Đây là ví dụ của một thao tác được gọi **sau khi vùng `#feature` đã tồn tại**; caller cần bắt lỗi và quyết định cách hiển thị. `feature-config.json` là tài nguyên do chính dự án cung cấp, không phải endpoint công cộng.

Khi chia khởi tạo thành nhiều module, có thể chọn entry chờ các Promise cần thiết rồi gọi hàm dựng màn hình. Nên truyền kết quả vào hàm thay vì để module đọc ngầm một biến mà ta hy vọng module khác sẽ gán trước. Với top-level `await`, phần tiếp tục sau `await` phải được xem là một phụ thuộc bất đồng bộ thật; không dùng `DOMContentLoaded` làm Promise hoàn tất chung cho các công việc ấy.

Cũng không dùng `setTimeout(mount, 1000)` để “đợi DOM”. Timer có thể hữu ích cho bản thử mô phỏng độ trễ, nhưng sau một giây, máy chậm vẫn có thể chưa đạt điều kiện, còn máy nhanh đã chờ thừa. Điều kiện trạng thái và kết quả thao tác mới là bằng chứng.

## 7. Đo mốc tải mà không nhầm với thời gian ứng dụng sẵn sàng

Navigation Timing cung cấp các mốc như `domInteractive`, `domContentLoadedEventStart`, `domContentLoadedEventEnd`, `loadEventStart` và `loadEventEnd`. Các giá trị của một navigation entry dùng cùng gốc thời gian. Không trộn trực tiếp chúng với số mili giây từ `Date.now()`.

Đọc sau lần tải tài liệu trong Console:

```js
const navigation = performance.getEntriesByType("navigation")[0];

if (navigation) {
  console.table({
    domInteractive: navigation.domInteractive,
    domContentLoadedStart: navigation.domContentLoadedEventStart,
    domContentLoadedEnd: navigation.domContentLoadedEventEnd,
    loadStart: navigation.loadEventStart,
    loadEnd: navigation.loadEventEnd
  });
}
```

`loadEventEnd` đo sau khi xử lý sự kiện `load` kết thúc. Nếu đọc ngay trong một handler `load`, thời điểm kết thúc ấy có thể chưa được ghi; đừng kết luận số 0 là tải cực nhanh. Ý nghĩa các mốc nằm trong [W3C Navigation Timing Level 2](https://www.w3.org/TR/navigation-timing-2/).

Nếu mục tiêu là đo “danh sách khóa học đã dùng được”, hãy tự xác định điểm bắt đầu, điểm kết thúc và điều kiện thành công của tính năng. Ví dụ, trong thí nghiệm, điểm hoàn tất là ngay sau `replaceChildren(...items)` và cập nhật trạng thái thành công, không phải một mốc mặc định của trình duyệt. Lỗi mạng phải được ghi như kết quả lỗi, không nhập chung thành một thời gian hoàn tất thành công.

Khi so hai lần chạy, ghi rõ cache, chế độ mạng và cách điều hướng. Một lần tải nhanh hơn chưa chứng minh kiến trúc khởi tạo đúng hơn; hãy kiểm tra cả đầu ra và quan hệ phụ thuộc.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Selector trong `head` trả `null` rồi mã gọi `addEventListener` ngay. | Parser chưa tạo nút, hoặc selector không khớp; lỗi làm phần khởi tạo tiếp theo dừng. | Đặt entry phù hợp hoặc dùng nhánh readiness, rồi kiểm tra phần tử bắt buộc. Xác nhận selector trong Elements; không mặc định mọi `null` đều do tải sớm. |
| Script nạp muộn chỉ nghe `DOMContentLoaded` và không chạy. | Sự kiện đã phát không được phát lại cho listener mới; tính năng không có đường khởi tạo. | Kiểm tra `readyState` đồng bộ: chờ khi `loading`, còn lại gọi ngay nếu chỉ cần DOM ban đầu. Thử cả đường nạp sớm và nạp muộn. |
| Nút tăng hai lần sau một cú bấm dù dùng `{ once: true }` ở sự kiện tải. | Hai callback khởi tạo khác nhau đều gắn listener; `once` chỉ giới hạn từng listener tải, không quản lý ownership. | Cho một hàm sở hữu việc gắn và đặt chốt sau khi kiểm tra DOM. Gọi hàm ba lần, xác nhận một cú bấm chỉ tăng một. |
| Trang đã phát `load` nên mã bỏ thông báo chờ dù danh sách chưa có. | Readiness tài liệu không mô tả kết quả Fetch của ứng dụng; người dùng thấy trạng thái thành công giả. | Đổi trạng thái thành công sau khi đọc, kiểm tra và kết xuất dữ liệu. Kiểm thử yêu cầu còn chờ sau `load`. |
| Lỗi tải dữ liệu khiến nút bị khóa mãi. | Nhánh lỗi không giải phóng `busy` và `disabled`; người dùng không thử lại được. | Khôi phục khóa trong `finally`, còn thông báo và danh sách trong nhánh thành công/lỗi. Gây HTTP lỗi rồi sửa dữ liệu và thử lại. |
| Bảng được chèn muộn không có hành vi vì chờ lại sự kiện tải tài liệu. | Tạo giao diện mới không phải lần tải tài liệu mới; listener tải cũ không gắn hành vi cho node mới. | Nối bước gắn vào thao tác tạo bảng; truyền root mới cho hàm khởi tạo. Mở, đóng và mở lại bảng theo hợp đồng vòng đời. |
| Dùng `setTimeout(mount, 1000)` để sửa lỗi tải không ổn định. | Một giây không chứng minh DOM hoặc cấu hình đã sẵn sàng; đổi thiết bị hoặc mạng làm lỗi xuất hiện lại. | Thay timer bằng trạng thái tài liệu và Promise của phụ thuộc thật; kiểm tra cả cấu hình trả chậm lẫn trả lỗi. |

Thứ tự kiểm tra đề xuất: **Network → lỗi cú pháp/thực thi trong Console → phần tử thực tế trong Elements → đường gọi khởi tạo → trạng thái dữ liệu**. Điều chỉnh một phụ thuộc đã có bằng chứng, không thêm nhiều listener hoặc nhiều timer để che triệu chứng.

## Bài thực hành

Làm mỗi bài trong một bản sao thử nghiệm riêng. Các dữ kiện và đầu ra dưới đây đủ để tự đối chiếu, không cần đoán một khoảng chờ cố định.

1. **Khởi tạo ở hai thời điểm.** Trang đã có nút `#save` và vùng `#result`. Hàm `mountSave()` gắn hành vi để mỗi lần bấm ghi “Đã lưu” vào vùng kết quả. Viết hàm `startWhenDomIsParsed(start)` dùng cho hai kịch bản độc lập: A entry chạy lúc `loading`; B entry được nạp động lúc `complete`. Đầu ra cần nộp là mã nhánh readiness và bảng ghi khi nào `mountSave` được gọi trong A, B. Mỗi kịch bản chỉ nạp entry một lần.
2. **Chứng minh chống khởi tạo lặp.** Cho root `#counter` có nút `#add` và output `#value`, giá trị ban đầu là 0. Hàm `mountCounter(root)` có thể được gọi từ ba nơi nhưng vẫn phải giữ đúng một listener cho root ấy. Viết phần khởi tạo có chốt, kiểm tra các phần tử bắt buộc trước khi chốt. Nộp giá trị sau ba lần gọi hàm rồi một cú bấm; thử thêm một root thiếu output và mô tả điều gì không được đánh dấu thành công.
3. **Lỗi rồi phục hồi mà không tải lại trang.** Dùng sản phẩm mẫu: lần đầu `courses.json` trả HTTP 503, lần sau trả JSON `[{ "title": "Biểu mẫu" }]`. Người dùng bấm tải lại sau khi lần lỗi đã kết thúc. Lập bảng đầu ra của hai lần: thông báo, số phần tử trong danh sách, trạng thái `disabled` của nút lúc đang chờ và sau khi kết thúc. Thêm ca thứ ba trả `{ "courses": [] }`; giải thích phải đi vào nhánh nào dù HTTP thành công.
4. **Hợp đồng khởi động có hai phụ thuộc.** Entry có `loadConfig()` trả Promise cho `{ label: "Khóa học" }` sau khi nhận và kiểm tra cấu hình. `mountPanel(config)` cần cả DOM ban đầu lẫn cấu hình đó. Entry có thể đến trước hoặc sau `DOMContentLoaded`. Nộp một hàm `bootPanel()` chờ đúng hai điều kiện, truyền cấu hình trực tiếp cho `mountPanel`, và có đường xử lý lỗi cấu hình. Không dùng biến cấu hình toàn cục hoặc timer; không đánh dấu panel sẵn sàng khi cấu hình thất bại.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Dùng nhánh đồng bộ sau; không có `await` giữa đọc trạng thái và đăng ký listener:

   ```js
   function startWhenDomIsParsed(start) {
     if (document.readyState === "loading") {
       document.addEventListener("DOMContentLoaded", start, { once: true });
     } else {
       start();
     }
   }

   startWhenDomIsParsed(mountSave);
   ```

   A đăng ký một listener và gọi khi sự kiện tới; B gọi ngay trong lần chạy entry. `complete` không có nghĩa mã cần chờ một `DOMContentLoaded` mới. Với đề chỉ nạp một entry, nhánh này không tự tạo đường gọi thứ hai; nếu nhiều entry cùng gọi thì cần thêm ownership như bài 2.
2. Một `WeakSet` ở phạm vi module của hàm giữ dấu đã gắn theo từng root. Đoạn mã kiểm tra hợp đồng trước khi thêm dấu:

   ```js
   const mountedCounters = new WeakSet();

   function mountCounter(root) {
     if (!root || mountedCounters.has(root)) return;
     const button = root.querySelector("#add");
     const value = root.querySelector("#value");
     if (!button || !value) {
       console.error("Thiếu nút hoặc output của bộ đếm.");
       return;
     }

     let count = 0;
     value.textContent = "0";
     button.addEventListener("click", () => {
       count += 1;
       value.textContent = String(count);
     });
     mountedCounters.add(root);
   }
   ```

   Với một root hợp lệ, ba lần gọi rồi một cú bấm cho giá trị **1**, không phải 3. Root thiếu output chỉ báo lỗi, không gắn listener và không vào `WeakSet`; có thể bổ sung phần tử rồi gọi lại. Chốt chỉ hiệu lực nếu ba nơi dùng cùng hàm và cùng bộ trạng thái này; tạo ba bản sao module riêng không cho cùng bảo đảm. Đây là chốt khởi tạo, chưa phải cơ chế tháo listener khi thay cả root.
3. Trong cả hai lần, khi yêu cầu đang chờ thì nút tải lại bị khóa; nút đếm không cần bị khóa. Sau HTTP 503: danh sách rỗng, thông báo “Không tải được danh sách. Hãy thử lại.”, nút tải lại được bật nhờ `finally`. Sau lần JSON hợp lệ: một `li` có văn bản “Biểu mẫu”, thông báo “Đã nhận 1 khóa học.”, nút được bật. Ca `{ "courses": [] }` phải vào lỗi cấu trúc, dù `response.ok` là true, vì hợp đồng yêu cầu **một mảng**; HTTP thành công không chứng minh dữ liệu đúng.
4. Tạo Promise cho DOM và chờ cùng Promise cấu hình. Hai công việc có thể tiến triển song song nhưng chỉ đường thành công chung được gọi `mountPanel`:

   ```js
   function whenDomParsed() {
     return new Promise((resolve) => {
       if (document.readyState === "loading") {
         document.addEventListener("DOMContentLoaded", () => resolve(), {
           once: true
         });
       } else {
         resolve();
       }
     });
   }

   async function bootPanel() {
     const domReady = whenDomParsed();
     try {
       const [, config] = await Promise.all([domReady, loadConfig()]);
       mountPanel(config);
     } catch (error) {
       await domReady;
       const status = document.querySelector("#panel-status");
       if (status) status.textContent = "Không khởi tạo được panel.";
       console.error("Khởi động panel thất bại:", error);
     }
   }
   ```

   Đề cung cấp `loadConfig` và `mountPanel`; thêm `#panel-status` vào HTML nếu cần thông báo trực quan. Nếu cấu hình từ chối sớm, nhánh lỗi vẫn chờ DOM trước khi tìm vùng báo lỗi, nhưng không gọi `mountPanel`. Nếu entry đến muộn, Promise DOM được giải quyết ngay. Một tính năng có nhiều đường gọi `bootPanel` cần chốt hoặc owner riêng; `Promise.all` không phải chốt chống khởi tạo lặp.

</details>

## Câu hỏi tự kiểm tra

1. Ở `readyState === "interactive"`, có thể kết luận mọi listener `DOMContentLoaded` khác đã chạy chưa? Vì sao điều này quan trọng khi dùng cấu hình của module khác?
2. Vì sao `{ once: true }` trên listener tải tài liệu không ngăn hai hàm khởi tạo khác nhau gắn hai listener click?
3. Một trang đã phát `load`, rồi người dùng mới mở bảng điều khiển được chèn bằng JavaScript. Bảng nên nối bước gắn hành vi vào đâu?
4. Một ảnh lazy-loading chưa được tải dù trang đã phát `load`. Có thể coi đây là lỗi tải tài liệu không, và nên chờ gì nếu tính năng thực sự cần ảnh ấy?
5. Vì sao `loadEventEnd` có thể chưa mang thời điểm kết thúc mong đợi khi đọc ngay trong một handler `load`?
6. Đổi mọi bước khởi tạo sang `setTimeout(..., 1000)` có tạo ra bằng chứng rằng cấu hình và DOM đều sẵn sàng không? Phụ thuộc nào phải được biểu đạt riêng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Không. `interactive` báo HTML đã được phân tích, còn `DOMContentLoaded` có thể chưa phát. Nếu cần cấu hình từ module khác, dùng giá trị hoặc Promise mà module đó cung cấp; đừng lấy readiness tài liệu làm bằng chứng cấu hình đã có.
2. `once` chỉ gỡ listener tải tương ứng sau lần gọi đầu của chính nó. Hai callback vẫn có thể được gọi một lần mỗi callback và đều gắn click; cần một owner khởi tạo, chốt dùng chung hoặc cơ chế dọn listener rõ ràng.
3. Nối vào thao tác dựng/gắn bảng và truyền root của bảng cho hàm khởi tạo. Đây là vòng đời của một tính năng trong tài liệu hiện tại, không phải một lần tải tài liệu mới để chờ lại sự kiện cũ.
4. Không thể kết luận như vậy. Lazy-loading không tạo bảo đảm đã tải mọi ảnh tại `window.load`; tính năng cần chờ kết quả của chính ảnh, xử lý cả thành công lẫn lỗi và kiểm tra kích thước theo yêu cầu.
5. Handler đang chạy thì việc xử lý sự kiện tải chưa kết thúc. Đọc số đo sau đó theo đúng vòng đời của navigation entry; không diễn giải giá trị chưa hoàn tất là thời gian tải bằng 0.
6. Không. Thời gian trôi qua không chứng minh điều kiện đạt. DOM dùng readiness hoặc vòng đời tạo node; cấu hình dùng kết quả Promise đã kiểm tra; một tài nguyên cụ thể dùng kết quả tải của nó. Lỗi từng phụ thuộc phải có đầu ra riêng, không bị timer đổi thành thành công giả.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bước khởi tạo đã ghi rõ cần DOM ban đầu, tài nguyên cụ thể hay dữ liệu nào.
- [ ] Entry được thử cả trước `DOMContentLoaded` và khi `readyState` đã là `complete`.
- [ ] Nhánh kiểm tra readiness không có `await` hoặc timer chen giữa kiểm tra và đăng ký listener.
- [ ] Phần tử bắt buộc được kiểm tra trước khi đặt chốt khởi tạo thành công.
- [ ] Gọi hàm khởi tạo ba lần rồi bấm một lần chỉ tạo đúng một lượt xử lý.
- [ ] Danh sách chỉ báo sẵn sàng sau khi JSON hợp lệ và DOM đã được cập nhật.
- [ ] HTTP lỗi và JSON sai cấu trúc đều kết thúc có thông báo, giải phóng khóa và cho phép thử lại.
- [ ] Bảng được tạo muộn có đường gắn hành vi riêng, không chờ phát lại sự kiện tải tài liệu.
- [ ] Đã thử yêu cầu dữ liệu còn chờ sau `load` mà thao tác DOM độc lập vẫn dùng được.
- [ ] Báo cáo thời gian ghi rõ mốc, cache, mạng và điều kiện thành công; không trộn `Date.now()` với mốc navigation.

## Ghi nhớ

Chọn mốc theo **điều kiện thao tác**, không theo tên gọi nghe có vẻ hoàn tất hơn. DOM dùng được, tài nguyên tải xong và dữ liệu ứng dụng sẵn sàng là ba loại bằng chứng khác nhau. Entry cần một chủ sở hữu khởi tạo rõ ràng; công việc bất đồng bộ cần luồng thành công và lỗi riêng.

## Tài liệu tham khảo

- [HTML Standard: Reporting document loading status](https://html.spec.whatwg.org/multipage/dom.html#current-document-readiness) — định nghĩa readiness của tài liệu và `readystatechange`.
- [HTML Standard: The end](https://html.spec.whatwg.org/multipage/parsing.html#the-end) — theo dõi quy trình cuối phân tích và mốc `DOMContentLoaded`.
- [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) — đối chiếu lựa chọn classic, `defer`, `async` và module.
- [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) — tra đăng ký listener và tùy chọn `once`.
- [W3C Navigation Timing Level 2](https://www.w3.org/TR/navigation-timing-2/) — tra nghĩa các mốc đo của một lần điều hướng tài liệu.
