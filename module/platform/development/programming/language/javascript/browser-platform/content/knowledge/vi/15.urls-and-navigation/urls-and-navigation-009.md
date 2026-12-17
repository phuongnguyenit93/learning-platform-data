# Khôi phục vị trí cuộn và tiêu điểm khi chuyển trang

> **Trọng tâm bài học:** Điều phối vị trí cuộn và tiêu điểm theo đúng mục lịch sử để người dùng tiếp tục đọc, thao tác sau khi chuyển trang hoặc quay lại. **Nguyên tắc cốt lõi:** Chỉ phục hồi trạng thái ứng dụng sở hữu, phân biệt điều hướng mới với Back/Forward và nhường lại quyền điều khiển khi dữ liệu thiếu hoặc ý định người dùng đã đổi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt cuộn viewport, cuộn panel, tiêu điểm DOM và vị trí đọc của công nghệ hỗ trợ bằng một ví dụ cụ thể.
- Thiết kế bảng chính sách cho điều hướng mới, traversal, thiếu snapshot và đích focus biến mất.
- Lưu và tra snapshot theo khóa từng mục lịch sử, không trộn hai lần truy cập cùng URL.
- Áp dụng thứ tự dựng DOM → focus không tự cuộn → phục hồi cuộn → kiểm tra đích trong vùng nhìn.
- Ngăn kết quả dựng nội dung cũ giành tiêu điểm hoặc ghi đè tuyến mới trong một tình huống bất đồng bộ cục bộ.
- Lập ca kiểm thử bàn phím, giới hạn bộ nhớ và quyền sở hữu, đồng thời phân biệt bằng chứng mã với quan sát trên trình duyệt thật.

## 1. Nhận diện đúng vấn đề

Khi người dùng mở một bài từ giữa danh sách rồi nhấn **Back**, việc trở lại đúng URL chưa đủ. Họ còn cần nhìn thấy vùng danh sách vừa đọc và tiếp tục thao tác ở vị trí hợp lý. Nếu màn hình về đúng chỗ nhưng phím Tab bắt đầu ở thanh điều hướng đầu trang, trải nghiệm vẫn bị đứt đoạn.

Bài này tập trung vào hai trạng thái giao diện của ứng dụng JavaScript trong trình duyệt:

- **Vị trí cuộn**: phần nội dung đang xuất hiện trong một vùng cuộn.
- **Tiêu điểm bàn phím**: phần tử sẽ nhận thao tác bàn phím tiếp theo.

Mục tiêu là xây dựng một chính sách phục hồi có chủ đích, thay vì thêm một lệnh `scrollTo()` vào mọi lần đổi URL. Ví dụ thực hành dùng dữ liệu nhúng trong trang, History API và DOM thuần; không gọi Fetch, không lưu dữ liệu cá nhân và không gửi yêu cầu tới dịch vụ bên ngoài.

Hãy hình dung một danh sách gồm nhiều bài học:

1. Người dùng cuộn tới bài số 12.
2. Dùng Tab để đặt tiêu điểm lên liên kết của bài đó.
3. Nhấn Enter để mở trang chi tiết.
4. Nhấn Back để quay lại danh sách.

Có ít nhất ba cách ứng dụng có thể làm sai:

| Biểu hiện | Trạng thái bị thiếu | Hậu quả |
| --- | --- | --- |
| Danh sách trở lại đầu trang | Không phục hồi cuộn | Người dùng phải tìm lại bài 12 |
| Màn hình ở bài 12 nhưng tiêu điểm ở `body` | Không phục hồi tiêu điểm | Nhấn Tab không tiếp tục từ nơi vừa rời đi |
| Tiêu điểm về bài 12 rồi màn hình nhảy sang chỗ khác | Hai cơ chế cuộn cạnh tranh | Người dùng mất phương hướng dù từng lệnh riêng lẻ có vẻ đúng |

Ngược lại, khi chủ động mở một trang mới, giữ nguyên tọa độ của trang trước cũng có thể sai: vị trí `y = 1600` trong danh sách không mang ý nghĩa gì trong trang chi tiết.

**Nguyên tắc thiết kế của bài:** phân biệt điều hướng mới với quay lại một mục lịch sử; lưu trạng thái theo từng mục; chỉ phục hồi những gì ứng dụng thật sự sở hữu.

## 2. Cuộn, tiêu điểm và vị trí đọc không phải một thứ

### 2.1. Cuộn có thể thuộc nhiều vùng

`window.scrollX` và `window.scrollY` mô tả vị trí cuộn của cửa sổ. Một bảng kết quả có `overflow: auto` lại có `scrollLeft` và `scrollTop` riêng. Chỉ lưu `window.scrollY` sẽ không giữ được vị trí của bảng đó.

Ví dụ cấu trúc giao diện:

```text
cửa sổ tài liệu
├── thanh điều hướng
└── khu vực nội dung
    ├── danh sách có vùng cuộn riêng
    └── trang chi tiết
```

Trước khi viết mã, cần trả lời: **người dùng đang đọc trong vùng cuộn nào?** Không dùng công thức cho cửa sổ để suy ra trạng thái của mọi vùng con.

Ví dụ chính của bài chỉ có một vùng cuộn là cửa sổ. Phần mở rộng ở cuối giải thích cách thêm vùng cuộn con mà không làm rối quyền sở hữu.

### 2.2. Tiêu điểm không được suy ra từ tọa độ

Một liên kết có thể ở trong vùng nhìn nhưng không có tiêu điểm. Một ô nhập có thể có tiêu điểm trong khi đang nằm ngoài vùng nhìn. `document.activeElement` giúp kiểm tra phần tử đang giữ tiêu điểm trong tài liệu; với Shadow DOM, cần xác định thêm phạm vi shadow root thay vì giả định luôn nhận được phần tử sâu nhất.

Lệnh `element.focus()` thông thường có thể cuộn phần tử vào vùng nhìn. Tùy chọn `focus({ preventScroll: true })` tách việc chuyển tiêu điểm khỏi hành vi cuộn đó. Đây là cơ sở để ứng dụng điều phối hai việc theo một chính sách rõ ràng. [WHATWG HTML: Focus management APIs](https://html.spec.whatwg.org/multipage/interaction.html#focus-management-apis)

```js
target.focus({ preventScroll: true });

// Thực hiện quyết định về vị trí đọc sau khi đã chọn tiêu điểm.
window.scrollTo({
  left: savedX,
  top: savedY,
  behavior: "instant"
});
```

`focus()` không trả về một cờ thành công. Sau khi gọi, có thể đối chiếu `document.activeElement === target` trong ví dụ DOM thông thường. Phần tử đã bị gỡ, bị vô hiệu hóa hoặc không thể nhận tiêu điểm không phải đích phục hồi đáng tin cậy.

Không cố điều khiển “con trỏ đọc” của trình đọc màn hình bằng cách gán tọa độ cuộn. Trạng thái đọc của công nghệ hỗ trợ không đồng nhất với `activeElement`; cần kiểm thử thực tế thay vì suy luận từ một phép so sánh DOM.

### 2.3. Hướng di chuyển phải giữ ý nghĩa

Đưa tiêu điểm tới tiêu đề nội dung mới là một lựa chọn thiết kế thường hữu ích cho chuyển trang toàn phần trong ứng dụng một trang. Nó không phải quy tắc bắt buộc cho mọi thay đổi bộ lọc, mọi tab hoặc mọi cập nhật nhỏ.

Tài liệu giải thích tiêu chí Focus Order nhấn mạnh thứ tự nhận tiêu điểm phải giữ ý nghĩa và khả năng thao tác. Tiêu chí này không quy định mọi trang phải đặt tiêu điểm vào một phần tử duy nhất. Bài học chọn tiêu đề làm điểm bắt đầu cho **điều hướng mới**, không áp dụng máy móc cho mọi sự kiện URL. [WAI: Understanding Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)

## 3. Chọn một chủ sở hữu cho việc phục hồi

### 3.1. Khi để trình duyệt làm

Với website chuyển tài liệu bằng liên kết thông thường, hãy bắt đầu bằng hành vi tự nhiên của trình duyệt. Không thêm bộ phục hồi thủ công chỉ vì ứng dụng có JavaScript.

Các trường hợp cần thận trọng:

- Quay lại một tài liệu được giữ trong back/forward cache.
- Mở URL có fragment trỏ tới một mục trong tài liệu.
- Tải lại trang.
- Điều hướng sang một website khác.
- Một router đã có cơ chế phục hồi riêng.

Nếu cả router, mã ứng dụng và trình duyệt cùng thay đổi cuộn, kết quả có thể là đúng vị trí trong một khung hình rồi nhảy đi ngay sau đó.

### 3.2. Khi ứng dụng chịu trách nhiệm

Ứng dụng một trang có thể thay nội dung mà không tải tài liệu mới. Khi đó, ứng dụng biết thời điểm DOM của tuyến mới sẵn sàng và có thể cần điều khiển phục hồi.

`history.scrollRestoration` có hai chế độ `"auto"` và `"manual"`. Thuộc tính này gắn với mục lịch sử đang hoạt động, không phải một công tắc cho phép ứng dụng sở hữu mọi lịch sử của trình duyệt. Đặc tả cũng lưu ý đặt chế độ sớm nếu muốn các mục được thêm kế tiếp có cùng chính sách. [WHATWG HTML: History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface)

```js
if ("scrollRestoration" in history) {
  history.scrollRestoration = "manual";
}
```

Chỉ đặt `"manual"` khi đã có phương án cho Back, Forward, dữ liệu phục hồi bị thiếu và giới hạn vòng đời. Không bật nó như một “mẹo chống giật” rồi bỏ mặc các lần quay lại.

Trong một ứng dụng lớn, một lớp điều phối duy nhất nên quản lý chính sách này. Thành phần danh sách không tự bật `manual` trong khi router đang bật `auto`; hộp thoại cũng không tự thay đổi chế độ của lịch sử trang.

### 3.3. Không giành quyền trên mục không thuộc ứng dụng

Ứng dụng chỉ xử lý các mục có dấu nhận diện và cấu trúc mà nó tạo ra. Khi gặp mục lạ:

- Không tự tạo thêm mục để kéo người dùng trở lại.
- Không gọi `history.forward()` để chống lại Back.
- Không sửa URL nhằm che việc không nhận diện được trạng thái.
- Không ghi snapshot hiện tại lên mục đích.
- Không đặt lại chế độ cuộn của một mục lạ để “dọn dẹp” mục cũ.

Việc rời khỏi phạm vi ứng dụng là một hành động hợp lệ. Bộ phục hồi không phải công cụ giữ người dùng ở lại trang.

## 4. Lưu theo mục lịch sử, không chỉ theo URL

Cùng một URL có thể xuất hiện nhiều lần trong lịch sử:

```text
entry A: danh sách, đang đọc ở gần đầu
entry B: chi tiết
entry C: danh sách, đang đọc ở gần cuối
entry D: chi tiết
```

Nếu dùng URL danh sách làm khóa duy nhất, snapshot của C sẽ ghi đè snapshot của A. Nhấn Back nhiều lần sẽ trả về một vị trí có thật, nhưng thuộc lần truy cập khác.

Một thiết kế đơn giản gồm hai lớp:

```js
// Dữ liệu nhỏ, có thể sao chép, đặt vào history.state.
const entry = {
  app: "lesson-scroll-focus-v1",
  key: "một-mã-riêng-cho-mục-này",
  route: "list"
};

// Dữ liệu giao diện trong bộ nhớ của tài liệu hiện tại.
const snapshot = {
  x: 0,
  y: 1240,
  focusKey: "open-lesson-12"
};
```

Trong ví dụ:

- `entry.key` định danh lần xuất hiện trong lịch sử.
- `route` quyết định nội dung nào được dựng.
- `focusKey` là mã ngữ nghĩa do ứng dụng đặt, không phải văn bản hiển thị.
- Snapshot không chứa giá trị ô nhập, nội dung riêng tư hay đối tượng DOM.
- Một `Map` lưu snapshot theo `entry.key` và có giới hạn số phần tử.

Không giữ `HTMLElement` cũ qua một lần dựng lại DOM. Đối tượng vẫn có thể tồn tại trong bộ nhớ nhưng không còn thuộc cây giao diện hiện tại. Hãy lưu khóa rồi tìm phần tử mới tương ứng.

### Bẫy quan trọng của `popstate`

Trước một lần `pushState()` do ứng dụng chủ động thực hiện, mục đang hoạt động vẫn là mục sắp rời đi. Đây là lúc thích hợp để chụp trạng thái nguồn.

Khi xử lý `popstate`, mục đích đã trở thành mục đang hoạt động. Vì vậy đoạn sau có thể ghi dữ liệu nguồn lên sai mục:

```js
// Sai về mô hình sở hữu: đừng sao chép mẫu này.
window.addEventListener("popstate", () => {
  history.replaceState(
    { ...history.state, y: window.scrollY },
    ""
  );
});
```

Trong bài thực hành, thay vì ghi lịch sử ở mỗi lần cuộn:

1. Lưu snapshot vào bộ nhớ khi cuộn hoặc thay đổi tiêu điểm.
2. Chụp lại ngay trước lần điều hướng mới do ứng dụng thực hiện.
3. Trong `popstate`, chỉ đọc snapshot của khóa đích.
4. Trước khi chụp, đối chiếu khóa đang theo dõi với `history.state` để tránh ghi nhầm khi trạng thái đã đổi.

Đây là quyết định kiến trúc của ví dụ, không phải yêu cầu mọi router phải dùng cùng một cấu trúc dữ liệu.

## 5. Định nghĩa chính sách trước khi triển khai

Bảng sau là chính sách cụ thể của bài thực hành:

| Tình huống | Cuộn | Tiêu điểm |
| --- | --- | --- |
| Mở tài liệu lần đầu | Không chủ động gọi lệnh cuộn | Không tự lấy tiêu điểm |
| Mở tuyến mới bằng liên kết trong demo | Đầu nội dung | Tiêu đề của tuyến mới nếu tài liệu đang có tiêu điểm |
| Back/Forward có snapshot và đích tiêu điểm còn tồn tại | Tọa độ đã lưu, có thể điều chỉnh để thấy đích | Phần tử theo khóa ngữ nghĩa đã lưu |
| Back/Forward có snapshot nhưng trước đó tiêu điểm ở ngoài vùng nội dung | Tọa độ đã lưu | Không giành tiêu điểm ở thanh công cụ hoặc vùng khác |
| Khóa tiêu điểm không còn tồn tại | Đầu nội dung, thay vì giữ một tọa độ gây hiểu nhầm | Tiêu đề làm phương án thay thế |
| Không có snapshot, chẳng hạn đã bị loại khỏi bộ nhớ | Đầu nội dung | Tiêu đề, nếu được phép chuyển tiêu điểm |
| Tài liệu không ở trạng thái tương tác thích hợp | Không hẹn một lần tự chuyển tiêu điểm sau này | Bỏ qua việc chuyển tiêu điểm |
| Mục lịch sử không thuộc demo | Không can thiệp | Không can thiệp |

Hai quyết định cần ghi rõ với nhóm sản phẩm:

- **Ưu tiên khả năng nhìn thấy tiêu điểm hơn độ chính xác từng pixel.** Nếu bố cục thay đổi khiến đích tiêu điểm nằm ngoài vùng nhìn, ví dụ được phép cuộn nhẹ để đưa nó vào.
- **Không bịa một tiêu điểm đã lưu.** `focusKey: null` có nghĩa lúc chụp không có tiêu điểm thuộc vùng nội dung; nó khác với một khóa từng có nhưng nay đã mất.

Đây không phải cam kết phục hồi cả giá trị biểu mẫu, vùng chọn văn bản, vị trí con trỏ trong ô nhập hay trạng thái mở của một hộp thoại.

### Sơ đồ quyết định phục hồi

Sơ đồ mô tả chính sách, không phải thứ tự các sự kiện nội bộ của mọi trình duyệt. Nhánh "không lấy focus" vẫn có thể phục hồi cuộn nếu mục đó thuộc ứng dụng.

```mermaid
flowchart TD
    A["Yêu cầu chuyển tuyến hoặc popstate"] --> B{"Mục thuộc ứng dụng và URL khớp?"}
    B -->|Không| C["Không sửa lịch sử, cuộn hoặc tiêu điểm"]
    B -->|Có| D["Dựng nội dung đích"]
    D --> E{"Điều hướng mới hay traversal?"}
    E -->|Mới| F["Chọn tiêu đề và tọa độ đầu"]
    E -->|Traversal| G{"Có snapshot theo entry.key?"}
    G -->|Không| F
    G -->|Có| H{"focusKey có giá trị?"}
    H -->|Không| I["Giữ focus ngoài nội dung; lấy tọa độ đã lưu"]
    H -->|Có| J{"Đích mới còn tồn tại?"}
    J -->|Không| F
    J -->|Có| K["Chọn đích theo khóa và tọa độ đã lưu"]
    F --> L{"Có đích và được phép focus lúc này?"}
    K --> L
    L -->|Có| M["Thử focus với preventScroll; thất bại thì dùng tiêu đề"]
    L -->|Không| N["Không xếp hàng focus cho tương lai"]
    M --> O["Phục hồi cuộn một lần"]
    N --> O
    I --> O
    O --> P{"Đích vừa focus nằm ngoài vùng nhìn?"}
    P -->|Có| Q["Cuộn nearest có giới hạn để thấy đích"]
    P -->|Không| R["Kết thúc; tiếp tục ghi snapshot tương tác"]
    Q --> R
```

## 6. Ví dụ hoàn chỉnh: danh sách và trang chi tiết, hoàn toàn dùng dữ liệu nhúng

**Đầu vào cụ thể:** 18 liên kết danh sách, 16 đoạn chi tiết, hai tuyến cùng tài liệu `#list` và `#detail`, tối đa 24 snapshot trong bộ nhớ. Người học cuộn tới liên kết 12, kích hoạt bằng Enter, rồi dùng Back/Forward thật của trình duyệt.

**Sản phẩm đầu ra:** Một tệp HTML tự chứa bên dưới, dựng DOM bằng dữ liệu nhúng và lưu khóa riêng cho từng lần truy cập. Hành trình đạt yêu cầu khi điều hướng mới đưa tiêu điểm tới tiêu đề, còn Back phục hồi liên kết 12 và vùng đọc của đúng mục nguồn; nếu khóa đó biến mất, dùng tiêu đề và đầu nội dung thay vì nút DOM cũ. Đây là tiêu chí cần quan sát, không phải kết quả chạy trình duyệt đã được xác nhận.

### 6.1. Phạm vi và cách chạy

Lưu đoạn sau thành một trang HTML để thử trong một tab riêng. Chỉ dùng Back/Forward giữa các mục do các liên kết trong demo tạo ra. Các tuyến là fragment `#list` và `#detail` của chính tài liệu này.

Ví dụ không dùng thư viện, không có tài nguyên từ CDN, không gọi API mạng và không có bộ định thời tạo lịch sử. Mỗi mục mới chỉ được thêm sau một lần người dùng kích hoạt liên kết phù hợp.

Yêu cầu của bản demo là trình duyệt có `history.scrollRestoration` và `crypto.randomUUID()`. Nếu môi trường không hỗ trợ hoặc từ chối thao tác lịch sử, trang thông báo giới hạn thay vì âm thầm nhận trách nhiệm phục hồi. Mở trang từ một máy chủ tĩnh cục bộ đáng tin cậy nếu chính sách của trình duyệt không cho phép thử History API với tệp cục bộ; không cần dịch vụ từ xa.

Bản demo cố ý dùng nội dung đồng bộ, không có ảnh hoặc font tải sau. Nó minh họa việc điều phối cuộn và tiêu điểm, **không phải router dùng chung để thay thế cơ chế của một framework**.

### 6.2. Mã nguồn đầy đủ

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử phục hồi vị trí đọc</title>
  <style>
    html { scroll-behavior: auto; }
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    header { border-bottom: 1px solid #777; padding-bottom: 1rem; }
    li { margin-block: 1.5rem; }
    article p { margin-block: 2rem; }
    :focus { outline: 3px solid #0757c7; outline-offset: 4px; }
    h1 { scroll-margin-block-start: 1rem; }
    #note { border-left: 4px solid #777; padding-left: 0.75rem; }
  </style>
</head>
<body>
  <header>
    <p>Demo cục bộ: cuộn và tiêu điểm theo mục lịch sử.</p>
    <label>
      Ghi chú tạm ngoài vùng nội dung:
      <input id="outside-note" autocomplete="off">
    </label>
  </header>

  <p id="note" role="status">
    JavaScript sẽ khởi tạo hai tuyến thử nghiệm.
  </p>
  <main id="view">
    <h1>Chưa khởi tạo demo</h1>
  </main>

  <script>
  (() => {
    "use strict";

    const TAG = "lesson-scroll-focus-v1";
    const MAX_SNAPSHOTS = 24;
    const view = document.querySelector("#view");
    const note = document.querySelector("#note");
    const snapshots = new Map();
    const targets = new Map();
    let current = null;
    let applying = false;

    const isRoute = value => value === "list" || value === "detail";

    function routeFromURL() {
      if (location.hash === "" || location.hash === "#list") return "list";
      if (location.hash === "#detail") return "detail";
      return null;
    }

    function readEntry(value) {
      if (!value || typeof value !== "object") return null;
      if (value.app !== TAG || !isRoute(value.route)) return null;
      if (typeof value.key !== "string" || value.key.length > 100) {
        return null;
      }
      return value.key.length > 0 ? value : null;
    }

    function isCurrentOwned() {
      const actual = readEntry(history.state);
      return current !== null
        && actual !== null
        && actual.key === current.key
        && actual.route === routeFromURL();
    }

    function register(element, key) {
      element.dataset.focusKey = key;
      targets.set(key, element);
      return element;
    }

    function makeLink(text, route, focusKey) {
      const link = document.createElement("a");
      link.href = "#" + route;
      link.dataset.route = route;
      link.textContent = text;
      return register(link, focusKey);
    }

    function render(route) {
      targets.clear();
      const fragment = document.createDocumentFragment();
      const heading = register(
        document.createElement("h1"),
        "heading-" + route
      );
      heading.tabIndex = -1;
      heading.textContent = route === "list"
        ? "Danh sách bài học"
        : "Chi tiết bài học";
      fragment.append(heading);

      if (route === "list") {
        const intro = document.createElement("p");
        intro.textContent =
          "Cuộn xuống, đặt tiêu điểm vào một liên kết rồi mở bài.";
        const list = document.createElement("ol");
        for (let i = 1; i <= 18; i += 1) {
          const item = document.createElement("li");
          const link = makeLink(
            "Mở bài minh họa " + i,
            "detail",
            "open-" + i
          );
          const description = document.createElement("p");
          description.textContent =
            "Nội dung cục bộ đủ dài để quan sát vị trí đọc của mục " + i + ".";
          item.append(link, description);
          list.append(item);
        }
        fragment.append(intro, list);
      } else {
        const article = document.createElement("article");
        for (let i = 1; i <= 16; i += 1) {
          const paragraph = document.createElement("p");
          paragraph.textContent =
            "Đoạn " + i + ". Đây là dữ liệu nhúng trong tài liệu. "
            + "Hãy thử cuộn trang, sau đó dùng Back và Forward "
            + "để quan sát trạng thái theo từng lần truy cập.";
          article.append(paragraph);
        }
        fragment.append(
          makeLink("Mở danh sách như một điều hướng mới", "list", "new-list"),
          article
        );
      }

      view.replaceChildren(fragment);
      document.title = heading.textContent + " | Demo phục hồi";
    }

    function remember() {
      if (applying || !isCurrentOwned()) return;
      const active = document.activeElement;
      const focusKey = view.contains(active)
        ? active.dataset.focusKey || null
        : null;
      const value = {
        x: window.scrollX,
        y: window.scrollY,
        focusKey
      };
      // Cập nhật thứ tự để giữ các snapshot được dùng gần đây.
      snapshots.delete(current.key);
      snapshots.set(current.key, value);
      while (snapshots.size > MAX_SNAPSHOTS) {
        const oldestKey = snapshots.keys().next().value;
        snapshots.delete(oldestKey);
      }
    }

    function revealIfOutside(target) {
      const rect = target.getBoundingClientRect();
      const outside = rect.bottom <= 0
        || rect.top >= window.innerHeight
        || rect.right <= 0
        || rect.left >= window.innerWidth;
      if (outside) {
        target.scrollIntoView({
          block: "nearest",
          inline: "nearest",
          behavior: "instant"
        });
      }
    }

    function showEntry(entry, kind) {
      const saved = kind === "traverse"
        ? snapshots.get(entry.key)
        : null;
      applying = true;
      try {
        current = entry;
        render(entry.route);

        const heading = targets.get("heading-" + entry.route);
        let target = null;
        let x = 0;
        let y = 0;

        if (saved) {
          x = saved.x;
          y = saved.y;
          if (saved.focusKey !== null) {
            target = targets.get(saved.focusKey) || null;
            if (!target) {
              target = heading;
              x = 0;
              y = 0;
            }
          }
        } else {
          target = heading;
        }

        const mayFocus = document.hasFocus()
          && document.visibilityState === "visible";

        if (target && mayFocus) {
          target.focus({ preventScroll: true });
          if (document.activeElement !== target) {
            target = heading;
            x = 0;
            y = 0;
            heading.focus({ preventScroll: true });
          }
        }

        window.scrollTo({ left: x, top: y, behavior: "instant" });

        if (target && mayFocus && document.activeElement === target) {
          revealIfOutside(target);
        }
      } finally {
        applying = false;
      }
      remember();
    }

    function onClick(event) {
      if (event.defaultPrevented || event.button !== 0) return;
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
        return;
      }
      const source = event.target instanceof Element ? event.target : null;
      const link = source ? source.closest("a[data-route]") : null;
      if (!link || !view.contains(link)) return;
      if (link.hasAttribute("download")) return;
      if (link.target && link.target !== "_self") return;

      const route = link.dataset.route;
      if (!isRoute(route) || !isCurrentOwned()) return;

      const url = new URL(link.href);
      if (url.origin !== location.origin
          || url.pathname !== location.pathname
          || url.search !== location.search
          || url.hash !== "#" + route) {
        return;
      }

      event.preventDefault();
      if (route === current.route) return;

      remember(); // Vẫn đang ở mục nguồn.
      const next = {
        app: TAG,
        key: crypto.randomUUID(),
        route
      };

      try {
        // URL được dựng từ route thuộc danh sách cho phép.
        history.pushState(next, "", "#" + route);
      } catch {
        note.textContent =
          "Trình duyệt từ chối thêm mục lịch sử; nội dung hiện tại được giữ.";
        return;
      }

      showEntry(next, "push");
      note.textContent = "Dùng Back/Forward của trình duyệt để quay lại.";
    }

    function onPopState(event) {
      const destination = readEntry(event.state);
      if (!destination || destination.route !== routeFromURL()) {
        current = null;
        note.textContent =
          "Mục này ngoài phạm vi demo. Không phục hồi cuộn hoặc tiêu điểm.";
        return;
      }
      // Không replaceState() và không chụp nguồn tại đây.
      showEntry(destination, "traverse");
      note.textContent = "Đã xử lý một mục lịch sử thuộc demo.";
    }

    function start() {
      if (!("scrollRestoration" in history)
          || typeof globalThis.crypto?.randomUUID !== "function") {
        note.textContent =
          "Môi trường thiếu API cần cho demo; chưa bật phục hồi thủ công.";
        return;
      }

      const route = routeFromURL();
      const existing = readEntry(history.state);
      if (!route || (history.state !== null && !existing)
          || (existing && existing.route !== route)) {
        note.textContent =
          "URL hoặc trạng thái ban đầu không thuộc demo; không sửa lịch sử.";
        return;
      }

      const entry = existing || {
        app: TAG,
        key: crypto.randomUUID(),
        route
      };

      try {
        if (!existing) history.replaceState(entry, "");
        history.scrollRestoration = "manual";
      } catch {
        note.textContent =
          "Không thể nhận quyền phục hồi trong môi trường hiện tại.";
        return;
      }

      current = entry;
      render(entry.route);
      // Khởi tạo không gọi focus(), scrollTo() hay pushState().
      remember();

      view.addEventListener("click", onClick);
      window.addEventListener("popstate", onPopState);
      window.addEventListener("scroll", remember, { passive: true });
      document.addEventListener("focusin", remember);
      window.addEventListener("pagehide", remember);
      window.addEventListener("pageshow", event => {
        if (event.persisted) {
          // Không dựng lại DOM hoặc ghi đè trạng thái vừa được giữ lại.
          remember();
        }
      });
      note.textContent =
        "Sẵn sàng. Thử từ giữa danh sách và dùng Back/Forward.";
    }

    start();
  })();
  </script>
</body>
</html>
```

### 6.3. Vì sao mã được tổ chức như vậy?

**Một snapshot thuộc một khóa.** Mỗi lần chuyển tuyến mới tạo `key` mới. Hai mục `#list` có cùng URL vẫn có snapshot độc lập. Danh sách có giới hạn 24 snapshot; mục cũ hơn có thể dùng chính sách dự phòng thay vì tăng bộ nhớ mãi mãi.

**Không lưu nội dung ghi chú.** Ô nhập ở header giúp kiểm tra tiêu điểm ngoài `main`. Mã không đọc `input.value`, không hứa phục hồi dữ liệu nhập và không dùng Web Storage. Ô này tồn tại xuyên suốt các lần dựng lại nội dung.

**Lưu trước khi thêm mục.** `remember()` ở đầu điều hướng chạy khi mục nguồn còn đang hoạt động. Ngược lại, `onPopState()` đọc thẳng mục đích. `isCurrentOwned()` chặn việc ghi snapshot dưới khóa cũ nếu lịch sử đã thay đổi.

Tiêu đề được đặt `tabIndex = -1` để có thể là đích focus theo chương trình mà không thêm một điểm dừng Tab thường trực. Không dùng `tabindex` dương để vá thứ tự điều hướng; các liên kết vẫn đi theo thứ tự DOM. CSS giữ đường viền focus rõ ràng, không xóa outline để che một lần chuyển tiêu điểm sai.

**Tìm phần tử mới bằng khóa ổn định.** `targets` được tạo lại khi render. Khóa `open-12` biểu thị liên kết thứ 12 trong dữ liệu demo, không phải địa chỉ của một nút DOM đã bị loại bỏ. Không nối khóa tùy ý vào CSS selector.

**Dựng DOM đồng bộ.** `render()` hoàn tất trước khi gọi focus và scroll trong cùng lượt xử lý JavaScript. Không có callback trễ có thể quay lại giành tiêu điểm sau một lần người dùng gõ hoặc nhấp tiếp. Đây là lựa chọn để giới hạn bài thực hành, không phải lời khuyên thực hiện tải dữ liệu đồng bộ.

**Tách tiêu điểm khỏi cuộn.** Trước tiên thử đặt tiêu điểm với `preventScroll`, sau đó phục hồi tọa độ. Cuối cùng mới kiểm tra có cần đưa đích vào vùng nhìn hay không. `applying` ngăn các sự kiện phát sinh trong quá trình áp dụng bị coi là snapshot do người dùng tạo.

**Không tạo vòng lặp lịch sử.** Không có `history.back()` hoặc `forward()` trong mã. Back/Forward thật của trình duyệt vẫn quyết định mục đích. Click có phím bổ trợ, đích tab khác và liên kết không thuộc phạm vi được để lại cho hành vi bình thường.

**Không thao tác tiêu điểm của tab nền.** `mayFocus` là điều kiện bảo thủ cho lần chuyển tiêu điểm tại thời điểm xử lý. Nếu điều kiện không thỏa, mã không lưu một lệnh focus để chạy khi người dùng quay lại. Điều kiện này không phải phép đo hoàn hảo về mọi ý định của người dùng.

**Không giả định mọi Back đều dựng lại trang.** Nếu tài liệu được giữ lại và quay về qua back/forward cache, handler `pageshow` trong demo không tự render, focus hoặc scroll. Khả năng được lưu cache và trạng thái thực tế phải quan sát trên trình duyệt được thử.

### 6.4. Tại sao dùng `behavior: "instant"`?

Phục hồi thường nhằm đưa người dùng trở về một vị trí đã biết, không phải trình diễn hành trình cuộn qua cả tài liệu. Ví dụ chọn cuộn tức thời để tránh một chuyển động dài và tránh lấy tọa độ ở giữa một hiệu ứng chưa kết thúc.

CSSOM View mô tả `"auto"`, `"instant"` và `"smooth"` trong lựa chọn hành vi cuộn. `"auto"` có thể chịu ảnh hưởng của CSS `scroll-behavior`; `"instant"` được dùng khi cần yêu cầu cuộn tức thời. Đây là đặc tả đang phát triển, không thay thế kiểm thử hỗ trợ trong các trình duyệt mục tiêu. [CSSWG: CSSOM View, scrolling](https://drafts.csswg.org/cssom-view/#scrolling)

Mã không phụ thuộc vào giá trị trả về của `scrollTo()`. Đừng suy ra một lời hứa về thời điểm hoàn tất cuộn từ ví dụ này hoặc coi `setTimeout(..., 0)` là bằng chứng màn hình đã ổn định.

## 7. Kiểm thử theo hành trình, không chỉ nhìn một ảnh chụp

### 7.1. Ca kiểm thử cơ bản

1. Mở demo trong tab đang hoạt động.
2. Cuộn tới khoảng bài 12.
3. Dùng Tab hoặc Shift+Tab để đưa tiêu điểm lên liên kết “Mở bài minh họa 12”.
4. Nhấn Enter.
5. Kiểm tra trang chi tiết bắt đầu ở đầu và tiêu đề nhận tiêu điểm.
6. Nhấn Back.
7. Kiểm tra liên kết bài 12 nhận lại tiêu điểm và vùng đọc gần vị trí trước đó.
8. Nhấn Tab để xác nhận điểm tiếp tục có nghĩa.
9. Nhấn Forward để kiểm tra trạng thái của mục chi tiết.

Đừng chỉ nhìn đường viền focus. Trong DevTools có thể kiểm tra:

```js
({
  hash: location.hash,
  key: history.state && history.state.key,
  x: window.scrollX,
  y: window.scrollY,
  focusKey: document.activeElement
    ? document.activeElement.dataset.focusKey || null
    : null
});
```

Đây là quan sát cục bộ của trang demo. Không đưa snapshot từ website thật chứa dữ liệu riêng tư vào log chia sẻ.

### 7.2. Ma trận kiểm thử nhỏ nhưng có chủ đích

| Ca | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Bàn phím | Mở bài từ giữa danh sách bằng Enter rồi Back | Tiêu điểm trở lại liên kết nguồn; Tab tiếp tục hợp lý |
| Chuột | Cuộn, nhấp mở bài rồi Back | Vị trí đọc phục hồi; kết quả focus phụ thuộc snapshot thực tế đã có |
| Cùng URL nhiều lần | Danh sách → chi tiết → mở danh sách mới → chi tiết → Back nhiều lần | Hai mục danh sách không dùng nhầm cùng snapshot |
| Focus ngoài nội dung | Ở chi tiết, cuộn rồi focus ô header; Back và Forward | Khi snapshot có `focusKey: null`, không ép focus vào `main` |
| Phím bổ trợ | Ctrl/Cmd+click hoặc Shift+click liên kết | Không bị ép thành điều hướng cùng tab |
| Lịch sử vượt demo | Từ tab thử nghiệm, quay về mục không có dấu nhận diện | Không bị đẩy Forward hay thêm mục bù |
| Không có snapshot | Tải lại rồi thử traversal tới một mục cũ | Có phương án dự phòng; không hứa phục hồi dữ liệu trong Map cũ |
| Giới hạn bộ nhớ | Tạo hơn 24 mục thuộc demo rồi quay lại | Mục bị loại có thể về đầu, không sinh lỗi vô hạn |
| Zoom/bố cục | Thay đổi độ rộng hoặc mức zoom trước khi Back | Focus vẫn dùng khóa ngữ nghĩa; tọa độ pixel có thể lệch |
| Focus bị mất | Trong bản sao bài tập, bỏ một đích focus sau render | Dùng tiêu đề thay thế, không focus nút đã bị gỡ |
| Tab nền | Dùng tình huống trình duyệt không cho tài liệu giữ focus | Không hẹn một lần focus bất ngờ về sau |
| Quay lại tài liệu được giữ | Rời demo rồi Back nếu trình duyệt giữ được tài liệu | Không có lần reset DOM không cần thiết từ `pageshow` |

Với chuột, một số môi trường không đặt tiêu điểm lên liên kết đúng như khi kích hoạt bằng bàn phím. Vì vậy không đặt tiêu chí “mọi nhấp chuột phải lưu cùng focusKey” nếu chính sách chỉ lưu `activeElement` thực tế.

### 7.3. Tọa độ đúng không đồng nghĩa trải nghiệm đúng

Có thể chấp nhận sai số nhỏ do làm tròn hoặc thay đổi bố cục. Không chấp nhận:

- Tiêu điểm ở một phần tử không còn hiển thị và người dùng không biết đang ở đâu.
- Một callback cũ giành lại tiêu điểm sau khi người dùng đã bắt đầu nhập.
- Phím Tab quay lại đầu trang dù người dùng vừa Back về giữa danh sách.
- Back không thoát được vì ứng dụng luôn tạo thêm lịch sử.
- Chỉ kiểm tra một trình duyệt rồi tuyên bố mọi công nghệ hỗ trợ hoạt động giống nhau.

Tiêu chí Focus Not Obscured (Minimum) xem xét việc thành phần có tiêu điểm bàn phím không bị nội dung do tác giả tạo che hoàn toàn. Vì vậy một phép đo tọa độ thành công chưa kiểm tra được ảnh hưởng của thanh sticky, banner hoặc lớp phủ. [WAI: Understanding Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)

Bản demo không có các lớp phủ đó. `revealIfOutside()` chỉ là kiểm tra giao với vùng nhìn cửa sổ, không phải thuật toán xác nhận toàn bộ tiêu chí khả năng tiếp cận.

## 8. Khi nội dung được dựng bất đồng bộ

Trong ứng dụng thật, render có thể chờ dữ liệu cục bộ, kết quả xử lý nền hoặc một thành phần chưa sẵn sàng. Lúc đó “đợi một frame rồi focus” chưa phải chính sách đủ tốt.

Hành trình cần bảo vệ:

```text
bắt đầu chuyển tuyến A
    ↓
chờ nội dung A
    ↓
người dùng đã chuyển sang B hoặc chủ động đặt focus chỗ khác
    ↓
kết quả A đến muộn
    ↓
không được commit/phục hồi A như thể nó vẫn là yêu cầu hiện tại
```

Một bộ điều phối nên có:

1. **Mã thế hệ điều hướng** để kết quả cũ không ghi đè tuyến mới.
2. **Tín hiệu nội dung sẵn sàng** do renderer cung cấp.
3. **Dấu hiệu người dùng đã tiếp tục tương tác** trong thời gian chờ.
4. **Điều kiện đích còn tồn tại** ngay trước khi focus.
5. **Điểm hủy và giải phóng listener** khi công việc kết thúc hoặc bị thay thế.

Đoạn sau là giả mã kiến trúc, không phải một API có sẵn của trình duyệt:

```text
job = tạo công việc điều hướng với mã thế hệ mới
đăng ký việc hủy phục hồi khi có ý định tương tác mới
view = chờ renderer tạo nội dung cục bộ

nếu job không còn là công việc hiện tại:
    bỏ kết quả, không đổi DOM hoặc focus

commit view theo hợp đồng của renderer
chờ view.readyForRestore

nếu job đã lỗi thời hoặc người dùng đã tiếp tục tương tác:
    không phục hồi focus/scroll theo yêu cầu cũ
nếu tab không thích hợp để nhận focus:
    không xếp hàng một lệnh focus cho tương lai
ngược lại:
    tra đích mới từ khóa ngữ nghĩa
    áp dụng chính sách focus và scroll một lần có giới hạn

giải phóng tài nguyên của job
```

Các sự kiện như `pointerdown`, `wheel` và `keydown` có thể là tín hiệu hủy; việc người dùng hoặc một thành phần khác chủ động chuyển focus cũng cần được cân nhắc. Bộ điều phối phải phân biệt thao tác do chính lần phục hồi của nó tạo ra, không tự hủy ngay khi gọi `focus()`.

Không gọi `preventDefault()` để ngăn thao tác mới chỉ vì một lần phục hồi đang chờ. Hủy công việc cũ thay vì cản người dùng.

### 8.1. `requestAnimationFrame` giải quyết điều gì?

Một callback `requestAnimationFrame` giúp phối hợp công việc với chu kỳ dựng hình. Cơ chế callback được mô tả trong [WHATWG HTML: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames). Suy luận triển khai cần giữ riêng: một callback như vậy không thay thế hợp đồng “nội dung đã đủ để phục hồi”:

- Ảnh có thể chưa có kích thước cuối nếu không dành sẵn không gian.
- Font hoặc thành phần mở rộng có thể tiếp tục đổi bố cục.
- Danh sách ảo hóa có thể chưa dựng mục cần focus.
- Vùng nội dung có thể đang `hidden` hoặc chưa được gắn vào tài liệu.

Với ứng dụng của bạn, `readyForRestore` có thể có nghĩa “đã nạp dữ liệu cần thiết, dựng mục đích và dành sẵn kích thước cho media”. Không cần chờ mọi tài nguyên không liên quan trên cả trang.

Nếu cần chờ một mục cụ thể, hãy có thời hạn hoặc số lần thử hữu hạn và có đích thay thế. Không dùng vòng `setInterval` vô hạn để “rồi sẽ focus được”.

### 8.2. Không giành tiêu điểm khi xử lý kết quả lỗi

Nếu tải nội dung thất bại, chính sách lỗi phải có ý nghĩa:

- Giữ nội dung hiện có hoặc dựng màn hình lỗi rõ ràng.
- Cung cấp nút thử lại có thể thao tác bằng bàn phím.
- Chỉ chuyển focus nếu đó vẫn là điều hướng hiện tại và phù hợp với ý định người dùng.
- Không focus một tiêu đề thành công không tồn tại.
- Không tự Back liên tục để che lỗi.

Bản HTML chính ở mục 6 không có yêu cầu mạng hoặc trạng thái tải lỗi, nên không dùng nó làm bằng chứng đã kiểm tra được các ca bất đồng bộ này. Bài thực hành 4 kiểm tra riêng chính sách chờ bằng Promise cục bộ, không thay thế thử renderer và focus thật.

## 9. Bố cục thay đổi: pixel hay mốc ngữ nghĩa?

### 9.1. Tọa độ pixel là một cách gần đúng

Giả sử người dùng rời danh sách ở `y = 1200`. Sau đó chiều rộng cửa sổ giảm làm mỗi thẻ cao thêm. Phục hồi đúng `1200` không đảm bảo vẫn nhìn thấy cùng một thẻ.

Một snapshot nâng cao có thể thêm mốc nội dung:

```js
const snapshot = {
  y: 1200,
  anchorKey: "lesson-12",
  offsetFromAnchor: 18,
  focusKey: "open-lesson-12"
};
```

Chính sách có thể là:

1. Tìm mốc nội dung cùng định danh.
2. Đặt lại khoảng cách tương đối tới mốc.
3. Nếu mốc đã mất, dùng tọa độ pixel đã lưu sau khi giới hạn trong vùng cuộn.
4. Nếu dữ liệu không còn tương thích, dùng điểm bắt đầu an toàn.

`anchorKey` và `focusKey` không nhất thiết giống nhau. Người dùng có thể đọc giữa một đoạn văn nhưng tiêu điểm vẫn nằm trên một liên kết ở khu vực khác.

Đây là phần mở rộng thiết kế; mã demo không triển khai mốc ngữ nghĩa hoặc danh sách ảo hóa.

### 9.2. Tọa độ phải còn hợp lệ

Nếu nội dung đích ngắn hơn, tọa độ cũ có thể vượt vùng cuộn. Trong ứng dụng có vùng cuộn con, có thể tính giới hạn cho từng vùng:

```js
function clampTop(scroller, requestedTop) {
  const maxTop = Math.max(0, scroller.scrollHeight - scroller.clientHeight);
  const finiteTop = Number.isFinite(requestedTop) ? requestedTop : 0;
  return Math.min(maxTop, Math.max(0, finiteTop));
}
```

Hàm này cố ý chỉ mô tả trục dọc của một vùng cuộn thông thường. Không suy ra từ nó rằng `scrollLeft` luôn dương trong mọi chế độ viết, hay mọi trang đều không có overscroll.

Đừng liên tục ép tọa độ cũ trở lại khi người dùng đang cuộn. Phục hồi là một hành động có điểm kết thúc, không phải một ràng buộc khóa màn hình.

### 9.3. Nhiều vùng cuộn cần thứ tự phục hồi rõ ràng

Với giao diện có panel riêng:

```js
const snapshot = {
  viewport: { x: 0, y: 200 },
  panels: {
    "result-list": { top: 640 },
    "preview": { top: 90 }
  },
  focusKey: "result-24-open"
};
```

Không lặp qua mọi phần tử có `overflow` trong tài liệu rồi ghi tọa độ vào một đối tượng khổng lồ. Hãy đăng ký các vùng thuộc ứng dụng bằng khóa ổn định, giống cách đăng ký đích focus.

Một thứ tự thử nghiệm hợp lý là: dựng cấu trúc và kích thước → phục hồi các panel có liên quan → đặt focus không tự cuộn → phục hồi viewport → kiểm tra đích focus có thấy được không. Cần điều chỉnh theo bố cục thật; không có một thứ tự duy nhất đúng cho mọi cây vùng cuộn.

## 10. Tải lại, fragment, cache và vòng đời

### 10.1. Bộ nhớ trong trang không vượt qua mọi lần điều hướng

Trong demo, `Map` sống cùng tài liệu JavaScript. Tải lại hoàn toàn sẽ tạo `Map` mới dù `history.state` có thể còn khóa cũ. Thiếu snapshot vì thế là trường hợp bình thường, không phải lý do để tự đoán tọa độ.

Bản demo không hứa phục hồi qua:

- Đóng rồi mở lại tab.
- Khởi động lại trình duyệt.
- Một lần tải lại đã tạo tài liệu mới.
- Lần truy cập trên thiết bị khác.
- Thay đổi phiên bản hoặc cấu trúc dữ liệu của ứng dụng.

Nếu sản phẩm cần lưu lâu hơn, cần thiết kế riêng dung lượng, phiên bản snapshot, phạm vi tab, thời hạn và dữ liệu được phép lưu. Không tự đưa giá trị biểu mẫu nhạy cảm vào `sessionStorage` chỉ để tiện phục hồi.

### 10.2. Fragment thật khác với fragment dùng làm tuyến

Bài thực hành sử dụng toàn bộ fragment để nhận diện hai tuyến. Nó **không đồng thời hỗ trợ** fragment trỏ tới tiêu đề trong một bài, chẳng hạn `#cach-cai-dat`.

Trong một router thực tế, hãy xác định ưu tiên:

- URL chủ động trỏ tới một mục trong tài liệu có được ưu tiên hơn snapshot cũ không?
- Back tới một mục có fragment sẽ dùng trạng thái đã lưu hay vị trí fragment?
- Có thay đổi tiêu điểm hay chỉ cuộn tới mốc?
- Nếu đích chưa được dựng thì chờ đến lúc nào?

Không vừa để cơ chế fragment cuộn tới mục tiêu vừa chạy một lần phục hồi tọa độ không liên quan. Đừng sửa fragment chỉ để giấu việc hai hệ thống đang cạnh tranh.

### 10.3. Back/forward cache không phải nơi chạy lại khởi tạo

Nếu toàn bộ tài liệu được giữ để quay lại nhanh, mã khởi tạo không nhất thiết chạy như một lần mở mới. `PageTransitionEvent.persisted` cung cấp thông tin về lần hiển thị lại; không phải lời hứa mọi lần Back sẽ có cache. [WHATWG HTML: PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface)

Từ đó, quyết định thiết kế của bài là không reset nội dung ở mọi `pageshow`, vì reset có thể phá trạng thái giao diện đang còn tốt.

Ví dụ chỉ nhận biết `event.persisted` để không áp dụng thêm một lượt phục hồi tự động. Điều đó không chứng minh tất cả trình duyệt sẽ giữ tài liệu hoặc xử lý mọi trạng thái giống nhau. Cần ghi nhận hành vi thực tế trong môi trường được hỗ trợ.

Không thêm listener `unload` chỉ để cố lưu từng pixel. Khi có thể, cập nhật snapshot trong vòng đời tương tác và chụp bổ sung ở `pagehide`, như giới hạn của demo.

### 10.4. Dọn dẹp không có nghĩa sửa mọi mục lịch sử

Nếu thành phần chứa bộ phục hồi bị tháo, hãy gỡ listener và hủy công việc đang chờ. Nhưng đổi `scrollRestoration` về `"auto"` chỉ tác động tới mục đang hoạt động, không sửa ngược tất cả mục trước đó.

Vì vậy quyền sở hữu cần đặt ở vòng đời router hoặc ứng dụng, không ở một widget xuất hiện rồi biến mất. Không tự duyệt Back/Forward qua hàng loạt mục để “trả lại” thiết lập. Không ghi thuộc tính vào mục lạ nếu người dùng đã rời phạm vi ứng dụng.

Trong demo, bộ phục hồi sống cùng tài liệu và không có nút bật/tắt giữa chừng. Khi tích hợp vào ứng dụng có nhiều chủ sở hữu, cần thêm giao thức nhận quyền, nhường quyền và phương án cho các mục cũ; không sao chép nguyên khối mà bỏ qua vấn đề này.

## 11. Giới hạn của bằng chứng và cách báo cáo kết quả

Bài viết dựa trên các cơ chế của HTML, CSSOM View và hướng dẫn WAI đã dẫn tại các phần liên quan. Chính sách đích focus, giới hạn 24 snapshot và hai tuyến demo là thiết kế minh họa của bài, không phải bảo đảm của đặc tả.

**Không coi việc đọc mã hoặc kiểm tra cú pháp là bằng chứng đã chạy thành công trên trình duyệt.** Mã cần được thực thi và quan sát để xác nhận cuộn, focus, Back/Forward, cache và khả năng tiếp cận trong môi trường mục tiêu.

Mẫu ghi nhận một lần thử:

```text
Môi trường: tên + phiên bản trình duyệt, hệ điều hành, mức zoom
Cách thao tác: bàn phím / chuột / công nghệ hỗ trợ cụ thể
Hành trình: các tuyến và khóa mục liên quan
Quan sát: vị trí nhìn thấy, activeElement, hành vi Tab tiếp theo
Kỳ vọng: theo hàng nào của bảng chính sách
Kết quả: đạt / không đạt / chưa kiểm tra
Giới hạn: có thay đổi bố cục, snapshot bị thiếu hoặc cache không được dùng?
```

Chỉ công bố những gì đã kiểm tra. Nếu mới thử bàn phím trên một trình duyệt, hãy ghi đúng như vậy; không đổi thành “đã hỗ trợ đầy đủ mọi trình đọc màn hình”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Back nhiều bước tới cùng URL nhưng sai vùng đọc | URL được dùng làm khóa nên lần truy cập sau ghi đè lần trước | Gán khóa mới cho mỗi entry; tra Map bằng `entry.key` |
| Chụp bằng `replaceState` trong `popstate` | Mục đích đã active, tọa độ nguồn bị gán nhầm cho đích | Chụp trước push; trong traversal chỉ đọc snapshot đích |
| Biến target tồn tại nhưng focus không chuyển sau render | Giữ nút DOM cũ đã bị tháo thay vì đích trong cây mới | Lưu khóa ngữ nghĩa và đăng ký lại target mỗi render |
| Màn hình nhảy lần hai sau khi đã scroll | `focus()` mặc định có thể tự cuộn, cạnh tranh với tọa độ vừa đặt | Focus với `preventScroll: true`, rồi scroll theo một chính sách |
| Mọi Back hoặc cập nhật bộ lọc đều focus tiêu đề | Không phân biệt traversal, điều hướng mới và thay đổi cục bộ | Chỉ dùng tiêu đề cho nhánh đã định; traversal thử khóa đã lưu |
| Khôi phục đúng pixel nhưng đích focus ở ngoài màn hình | Bố cục/zoom đã đổi, tọa độ cũ không còn đồng nghĩa vị trí đọc cũ | Kiểm tra đích; đưa vào vùng nhìn hoặc thiết kế mốc ngữ nghĩa |
| Mọi lần Back đều chạy smooth dài | Lấy snapshot giữa hiệu ứng và bắt người dùng chờ chuyển động không cần thiết | Chọn phục hồi tức thời; đánh giá chuyển động riêng nếu sản phẩm yêu cầu |
| Đợi hai frame rồi xem như nội dung đã sẵn sàng | Ảnh, font hoặc danh sách ảo còn đổi bố cục / chưa dựng đích | Dùng tín hiệu ready của renderer, chờ hữu hạn và có phương án thay thế |
| Người dùng đang nhập thì focus nhảy sang tuyến cũ | Callback cũ không bị vô hiệu khi có tương tác hoặc điều hướng mới | Dùng generation để loại kết quả cũ; hủy phục hồi theo ý định mới |
| Sửa mọi `history.state` kể cả mục không nhận diện | Bộ phục hồi vượt phạm vi, làm hỏng dữ liệu của chủ sở hữu khác | Kiểm tra tag, cấu trúc, route và URL; mục lạ thì không can thiệp |
| Back bị đẩy Forward hoặc luôn thêm mục bù | Dùng phục hồi để giữ người dùng ở lại, làm traversal không thoát được | Bỏ lệnh bù lịch sử; chấp nhận rời phạm vi ứng dụng |
| Tuyên bố hỗ trợ trình đọc màn hình chỉ từ `activeElement` | Focus DOM không đại diện đầy đủ trạng thái đọc của công nghệ hỗ trợ | Ghi "chưa kiểm tra"; thử tổ hợp trình duyệt và công nghệ hỗ trợ thật |

Khi chẩn đoán hiện tượng nhảy hai lần, hãy ghi nhận **ai** đã thay đổi cuộn, **vì sao** và **ở mục nào**. Không giải quyết bằng cách thêm lần `scrollTo` thứ ba có độ trễ dài hơn.

## Bài thực hành

Làm trong **bản sao HTML cục bộ**. Bốn bài độc lập: mỗi bài bắt đầu từ demo gốc, không cộng dồn sửa đổi từ bài trước. Mọi dữ kiện đều nhúng tại chỗ; không gọi dịch vụ ngoài, không thay hành vi Back/Forward thật bằng nút giả.

### Bài 1: Chứng minh snapshot theo từng lần truy cập

**Đầu vào:** Hành trình `list A → detail B → list C → detail D`. Tại A, dùng bàn phím mở liên kết 12; tại B dùng liên kết “Mở danh sách như một điều hướng mới” để tạo C; tại C mở liên kết 4. Ghi khóa và tọa độ thực tế của A, C ngay trước khi rời mỗi mục.

**Yêu cầu đầu ra:** Bảng A/B/C/D gồm route, key, tọa độ quan sát; sau đó bảng quan sát cho Back về C, B, A rồi Forward. Chỉ rõ vì sao cùng `#list` không có nghĩa cùng snapshot. Không yêu cầu một số pixel cố định cho mọi kích thước màn hình.

<details>
<summary>Đáp án gợi ý bài 1</summary>

Một kết quả về cấu trúc phải như sau, trong đó kA/kB/kC/kD là bốn chuỗi khác nhau thực tế do demo sinh, không phải giá trị cần hardcode:

| Mục | Route | Khóa | Đích khi chụp trước lúc rời |
| --- | --- | --- | --- |
| A | list | kA | open-12 |
| B | detail | kB | new-list |
| C | list | kC | open-4 |
| D | detail | kD | heading-detail ngay sau khi mở |

Dùng biểu thức quan sát ở mục 7.1 để ghi `scrollY` và khóa thật. Với viewport đủ nhỏ, vùng đọc A gần liên kết 12 và C gần liên kết 4 thường có tọa độ khác nhau; không bịa số thay cho việc đo.

Back D → C tra kC, focus `open-4`; Back C → B tra kB, focus `new-list`; Back B → A tra kA, focus `open-12`. Forward A → B dùng lại kB chứ không sinh khóa mới. Nếu không có thay đổi bố cục và chưa vượt giới hạn Map, vị trí đọc phải tương ứng với snapshot của từng khóa; nhánh đưa focus vào vùng nhìn có thể điều chỉnh tọa độ.

Lý do: chỉ `pushState` của điều hướng mới sinh entry; handler traversal không push hay replace. Nếu thấy khóa A bằng C hoặc A trở về vùng đọc của C, cần kiểm tra việc dùng URL làm khóa hoặc ghi snapshot nhầm trong `popstate`.

</details>

### Bài 2: Đích tiêu điểm đã biến mất

**Đầu vào:** Snapshot của `list` đang có `focusKey: "open-12"`. Trong bản sao, làm cho liên kết 12 không còn được dựng **chỉ sau khi đã mở trang chi tiết**; không sửa snapshot hay giữ lại nút DOM cũ.

**Yêu cầu đầu ra:** Nêu vị trí sửa mã, cách kích hoạt nhánh và kết quả dự kiến của focus/cuộn khi Back. Kết quả không được lỗi, không được giành Back và không được focus một nút đã bị gỡ.

<details>
<summary>Đáp án gợi ý bài 2</summary>

Thêm biến trong IIFE, cạnh `let applying = false;`:

```js
let omit12OnReturn = false;
```

Trong vòng `for` của nhánh `route === "list"`, ngay trước khi tạo `li`, thêm:

```js
if (i === 12 && omit12OnReturn) continue;
```

Trong `onPopState`, sau khi đã xác thực destination và ngay trước `showEntry(destination, "traverse")`, thêm:

```js
if (destination.route === "list") omit12OnReturn = true;
```

Lần dựng đầu vẫn có liên kết 12. Dùng bàn phím focus liên kết này, mở chi tiết rồi Back. Lần dựng lại không đăng ký `open-12`, nên `targets.get(saved.focusKey)` không tìm được đích. Nhánh có sẵn chọn `heading-list`, đặt x/y về 0 và focus tiêu đề với `preventScroll` nếu tài liệu đang được phép nhận focus.

Trên tab đang hoạt động, quan sát tiêu đề nhận focus và vùng đầu nội dung; không gọi `focus()` trên tham chiếu cũ. Nếu tab không đủ điều kiện focus, mã bỏ qua focus, không hẹn giành lại về sau. Các sửa đổi này chỉ mô phỏng dữ liệu biến mất trong bản sao kiểm thử; không xóa dữ liệu hay tệp thật.

</details>

### Bài 3: Thêm một panel cuộn có quyền sở hữu rõ ràng

**Đầu vào:** Danh sách 18 bài nằm trong panel cao tối đa `18rem`, overflow dọc auto; chi tiết vẫn dùng viewport. Panel có khóa `lesson-list`, snapshot vẫn bị giới hạn 24 mục.

**Yêu cầu đầu ra:** Thêm lưu/phục hồi `panel.scrollTop` độc lập với `window.scrollY`, không phục hồi panel vắng mặt, và kiểm tra đích focus bị panel cắt dù còn nằm trong viewport. Giữ hành trình mở bài 12 → Back có thể thao tác bằng bàn phím.

<details>
<summary>Đáp án gợi ý bài 3</summary>

Áp dụng các thay đổi sau cho demo gốc. Đây là phần mở rộng một panel dọc thông thường, không phải giải pháp cho mọi writing mode hoặc mọi lớp phủ.

**1. Đăng ký panel khi render.** Thêm `let listPanel = null;` cạnh các biến trạng thái. Đặt `listPanel = null;` đầu `render()` ngay sau khi xóa targets. Trong nhánh list, thay `fragment.append(intro, list);` bằng:

```js
listPanel = register(document.createElement("div"), "lesson-list");
listPanel.tabIndex = 0;
listPanel.setAttribute("role", "region");
listPanel.setAttribute("aria-label", "Danh sách bài học có thể cuộn");
listPanel.style.maxHeight = "18rem";
listPanel.style.overflowY = "auto";
listPanel.append(list);
fragment.append(intro, listPanel);
```

**2. Lưu vào snapshot đang có, không tạo Map không giới hạn.** Bổ sung trường sau vào `value` trong `remember()`:

```js
panelTop: listPanel ? listPanel.scrollTop : null
```

Nhớ thêm dấu phẩy sau trường `focusKey` trước đó. Đăng ký listener sau các listener khởi tạo, vì sự kiện scroll của panel không nổi bọt theo cách thông thường:

```js
view.addEventListener("scroll", remember, { capture: true, passive: true });
```

**3. Phục hồi sau khi dựng panel mới.** Thêm hàm `clampTop` hoàn chỉnh ở mục 9.2 vào IIFE. Trong `showEntry()`, sau `render(entry.route);`, thêm:

```js
if (listPanel && saved && Number.isFinite(saved.panelTop)) {
  listPanel.scrollTop = clampTop(listPanel, saved.panelTop);
}
```

`applying` đang bật tại đây để không chụp trạng thái nửa phục hồi. Tuyến detail có `listPanel === null`, nên không truy cập một panel cũ đã bị gỡ.

**4. Đánh giá vùng cắt của panel.** Trong nhánh cuối có điều kiện target đã focus thành công, ngay trước `revealIfOutside(target)`, thêm:

```js
if (listPanel && listPanel.contains(target)) {
  const r = target.getBoundingClientRect();
  const p = listPanel.getBoundingClientRect();
  if (r.top < p.top || r.bottom > p.bottom) {
    target.scrollIntoView({
      block: "nearest",
      inline: "nearest",
      behavior: "instant"
    });
  }
}
```

Hành trình dự kiến: cuộn panel tới bài 12, focus và mở bài; Back dựng panel mới, phục hồi `panelTop`, focus liên kết, rồi phục hồi viewport như mã gốc. Nếu đổi kích thước khiến liên kết bị panel cắt, nhánh nearest có thể điều chỉnh vị trí để thấy đích.

Quan sát cả hai tọa độ và phím Tab tiếp theo. `scrollIntoView` có thể tác động nhiều tổ tiên cuộn, vì thế không kết luận từ phép gán `panelTop` rằng viewport chắc chắn giữ nguyên trên mọi trình duyệt. Phần kiểm tra hình chữ nhật này vẫn không phát hiện mọi lớp phủ, border hoặc sticky header; kiểm thử bố cục thật còn cần thiết.

</details>

### Bài 4: Renderer sẵn sàng muộn và ý định mới

**Đầu vào:** Renderer cục bộ trả Promise có thể chủ động hoàn tất. Ca A: bắt đầu A, người dùng focus ô ghi chú, rồi hoàn tất A. Ca B: bắt đầu Old, bắt đầu B, hoàn tất B rồi Old. Không cần Fetch.

**Yêu cầu đầu ra:** Một coordinator hữu hạn có hủy/dọn listener. Ca A có thể commit nội dung yêu cầu hiện tại nhưng không giành focus/cuộn sau tương tác mới. Ca B chỉ B được commit/phục hồi; Old đến muộn bị bỏ. Phân biệt kết quả kiểm thử logic với trải nghiệm focus native.

<details>
<summary>Đáp án gợi ý bài 4</summary>

Hàm dưới đây là một bài kiểm thử chính sách độc lập, **không thay nguyên router trong HTML**. `prepare` chỉ chuẩn bị dữ liệu/view, không sửa DOM; `commit` mới gắn view sau kiểm tra thế hệ. `restore` là callback điều phối focus/cuộn do ứng dụng cung cấp. Thời hạn ở đây chỉ là giới hạn của bài tập, không phải cam kết render xong trong một giây.

```js
function createRestoreCoordinator({
  intentTarget, prepare, commit, restore, canRestore,
  maxWaitMs = 1000
}) {
  let generation = 0;
  let disposeCurrent = () => {};
  const events = ["pointerdown", "wheel", "keydown", "focusin"];

  async function navigate(route) {
    disposeCurrent();
    const ownGeneration = ++generation;
    let interacted = false;
    let timer;
    let cancel;
    const onIntent = () => { interacted = true; };
    for (const type of events) intentTarget.addEventListener(type, onIntent);
    const cleanup = () => {
      clearTimeout(timer);
      for (const type of events) {
        intentTarget.removeEventListener(type, onIntent);
      }
    };
    const cancelled = new Promise(resolve => {
      cancel = () => resolve({ kind: "cancelled" });
    });
    disposeCurrent = () => { cancel(); cleanup(); };

    try {
      const ready = Promise.resolve()
        .then(() => prepare(route))
        .then(
          view => ({ kind: "ready", view }),
          error => ({ kind: "error", error })
        );
      const timeout = new Promise(resolve => {
        timer = setTimeout(() => resolve({ kind: "timeout" }), maxWaitMs);
      });
      const result = await Promise.race([ready, cancelled, timeout]);

      if (ownGeneration !== generation || result.kind === "cancelled") {
        return "stale";
      }
      if (result.kind !== "ready") return result.kind;
      commit(result.view);
      if (!interacted && canRestore()) {
        restore(result.view);
        return "restored";
      }
      return "without-restore";
    } finally {
      cleanup();
      if (ownGeneration === generation) disposeCurrent = () => {};
    }
  }

  return {
    navigate,
    cancel() {
      generation += 1;
      disposeCurrent();
      disposeCurrent = () => {};
    }
  };
}
```

Ví dụ chạy bằng dữ liệu nhúng, dùng EventTarget làm tín hiệu ý định thay vì giả vờ kiểm tra focus thật:

```js
async function testCoordinator() {
  function deferred() {
    let resolve;
    const promise = new Promise(done => { resolve = done; });
    return { promise, resolve };
  }

  const inputs = new Map(
    ["A", "Old", "B"].map(route => [route, deferred()])
  );
  const intentTarget = new EventTarget();
  const log = [];
  const coordinator = createRestoreCoordinator({
    intentTarget,
    prepare: route => inputs.get(route).promise,
    commit: view => log.push("commit:" + view.route),
    restore: view => log.push("restore:" + view.route),
    canRestore: () => true
  });

  const a = coordinator.navigate("A");
  intentTarget.dispatchEvent(new Event("focusin"));
  inputs.get("A").resolve({ route: "A" });
  const aResult = await a;

  const old = coordinator.navigate("Old");
  const b = coordinator.navigate("B");
  inputs.get("B").resolve({ route: "B" });
  const bResult = await b;
  inputs.get("Old").resolve({ route: "Old" });
  const oldResult = await old;
  coordinator.cancel();

  return { aResult, bResult, oldResult, log };
}
```

Gọi `testCoordinator().then(console.log)`. Kết quả logic mong đợi là `aResult: "without-restore"`, `bResult: "restored"`, `oldResult: "stale"`; log lần lượt `commit:A`, `commit:B`, `restore:B`. Không có `commit:Old`. Một job không hoàn tất trả `timeout`; prepare từ chối trả `error`; cả hai đều dọn listener và không commit.

Khi tích hợp DOM thật, `canRestore` phải kiểm tra điều kiện tài liệu và ý định sản phẩm, không luôn trả true như test. Mã không chặn tương tác; lần focus do chính restore tạo ra không bị dùng để giành lại quyền. Nếu một thành phần chủ động chuyển focus trong commit, cần đưa việc đó vào hợp đồng renderer thay vì để hai bên cùng sở hữu focus. Kết quả EventTarget chỉ chứng minh các nhánh logic, không chứng minh focus, cuộn, Back/Forward hay công nghệ hỗ trợ hoạt động trên trình duyệt thật.

</details>

## Câu hỏi tự kiểm tra

1. Hai mục lịch sử có cùng URL có thể cần hai snapshot khác nhau vì sao?
2. `focus({ preventScroll: true })` có tự khôi phục tọa độ cuộn đã lưu không?
3. Vì sao không nên chụp trạng thái nguồn bằng `replaceState` trong handler `popstate`?
4. `focusKey: null` khác một khóa đã lưu nhưng không còn tìm được ở điểm nào?
5. `requestAnimationFrame` hoặc `document.activeElement === target` chưa chứng minh được những điều gì?
6. Khi Map không còn snapshot hoặc gặp mục lịch sử không thuộc ứng dụng, chính sách an toàn khác nhau thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **URL định danh nội dung, không định danh lần truy cập.** Người dùng có thể đọc A gần đầu và C gần cuối dù A/C cùng URL. Khóa từng entry giữ hai trạng thái riêng, tránh lần sau ghi đè lần trước.
2. **Không.** Tùy chọn này ngăn hành vi tự cuộn đi kèm focus; ứng dụng vẫn cần chọn và áp dụng vị trí cuộn. Sau đó còn phải xem đích có bị ra ngoài vùng nhìn hoặc nội dung tác giả che không.
3. **Mục đích đã là mục đang hoạt động.** Ghi tọa độ màn hình nguồn vào `history.state` lúc này có thể làm sai dữ liệu mục đích. Chụp trước push hoặc trong vòng đời tương tác với kiểm tra khóa; traversal đọc snapshot đích.
4. **Null là không có tiêu điểm thuộc vùng nội dung khi chụp, không phải dữ liệu hỏng.** Demo không ép focus về main cho trường hợp này. Một khóa từng có nhưng mất cho thấy đích không còn dùng được; chính sách dự phòng chọn tiêu đề và đầu nội dung.
5. **Một frame không bảo đảm ảnh/font/virtualized list đã sẵn sàng.** So sánh activeElement chỉ kiểm tra focus DOM trong phạm vi phù hợp, không xác nhận vị trí đọc của trình đọc màn hình, bố cục không bị che hay trải nghiệm Tab tiếp theo. Cần hợp đồng renderer và thử thực tế.
6. **Thiếu snapshot trên mục thuộc ứng dụng:** dùng phương án đã công bố, ở demo là đầu nội dung và tiêu đề khi được phép focus. **Mục không thuộc ứng dụng:** không render/phục hồi thay nó, không sửa state, không push mục bù và không đẩy Forward để chống lại Back.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ ai sở hữu phục hồi; không có router, widget và trình duyệt cùng áp một chính sách thủ công.
- [ ] Chỉ nhận mục có tag, cấu trúc và route/URL đúng; không ghi vào mục lạ.
- [ ] Hai lần truy cập cùng URL có khóa riêng và không ghi đè snapshot của nhau.
- [ ] Lưu nguồn trước push; handler traversal không chụp nhầm nguồn lên mục đích.
- [ ] Tìm đích focus trong DOM mới; kiểm tra nhánh khóa mất, focus thất bại và snapshot thiếu.
- [ ] Phân biệt `focusKey: null` với khóa đã mất; không giành focus ngoài nội dung hoặc xếp hàng focus cho tab nền.
- [ ] Điều phối focus không tự cuộn, phục hồi tọa độ và kiểm tra vùng nhìn theo một thứ tự rõ ràng.
- [ ] Kiểm tra panel riêng, zoom, viewport đổi và nội dung ngắn hơn; ghi nhận giới hạn của thuật toán phát hiện bị che.
- [ ] Có giới hạn bộ nhớ; mục bị loại dùng fallback, không tạo lịch sử bù hoặc khóa Back.
- [ ] Nếu thêm renderer bất đồng bộ: loại kết quả cũ, hủy theo ý định mới, giới hạn thời gian và dọn listener.
- [ ] Ghi ca bàn phím/chuột, reload và cache theo môi trường thật; không reset DOM ở mọi `pageshow`.
- [ ] Tách kết quả kiểm tra cú pháp/logic khỏi thử trình duyệt, focus native và công nghệ hỗ trợ; đánh dấu ca chưa chạy là "chưa kiểm tra".

## Kết luận

Phục hồi tốt không phải “luôn cuộn về tọa độ cũ”. Đó là sự phối hợp giữa **mục lịch sử đúng**, **nội dung đã sẵn sàng**, **đích tiêu điểm còn hợp lệ** và **ý định hiện tại của người dùng**.

Với ứng dụng sở hữu điều hướng cùng tài liệu: lưu snapshot theo entry, chụp nguồn trước khi push, đọc đích khi traversal, dùng khóa focus ổn định và tránh để nhiều cơ chế cùng điều khiển cuộn. Khi không còn đủ dữ liệu hoặc không còn quyền can thiệp, dùng phương án dự phòng rõ ràng hoặc nhường lại hành vi thay vì chống lại Back.

## Tài liệu tham khảo

Các đặc tả dưới đây giải thích cơ chế nền; chính sách hai tuyến, khóa ngữ nghĩa và giới hạn 24 snapshot là thiết kế của bài. Tài liệu WAI Understanding giúp diễn giải tiêu chí, không phải bằng chứng demo đã đạt khả năng tiếp cận.

1. [WHATWG HTML — The History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface)  
   Tra `pushState`, `replaceState`, `state` và phạm vi `scrollRestoration` của mục đang hoạt động.
2. [WHATWG HTML — Focus management APIs](https://html.spec.whatwg.org/multipage/interaction.html#focus-management-apis)  
   Tra `activeElement`, `hasFocus` và tùy chọn `preventScroll` khi chuyển tiêu điểm.
3. [CSSWG — CSSOM View: Scrolling](https://drafts.csswg.org/cssom-view/#scrolling)  
   Tra hành vi auto/instant/smooth và các thuật toán cuộn; đây là Editor’s Draft, cần kiểm thử hỗ trợ thực tế.
4. [WAI — Understanding Focus Order, SC 2.4.3](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)  
   Đối chiếu ý nghĩa và khả năng thao tác của thứ tự focus, không suy ra quy tắc luôn focus tiêu đề.
5. [WAI — Understanding Focus Not Obscured (Minimum), SC 2.4.11](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)  
   Phân biệt có tọa độ đúng với việc thành phần nhận focus không bị nội dung tác giả che hoàn toàn.
6. [WHATWG HTML — Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames)  
   Tra cơ chế callback của `requestAnimationFrame`; không thay nó cho tín hiệu nội dung sẵn sàng của renderer.
7. [WHATWG HTML — PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface)  
   Tra `persisted` để báo cáo vòng đời hiển thị lại; không mặc định mọi lần Back đều dùng cache.
