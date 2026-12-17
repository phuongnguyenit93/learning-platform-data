# Xử lý `popstate`, `hashchange` và nút quay lại

> **Trọng tâm:** Đồng bộ URL, dữ liệu của mục lịch sử và DOM khi nhận `popstate`, `hashchange` hoặc khi người dùng bấm Back/Forward. **Nguyên tắc cốt lõi:** Chỉ một lệnh mới, có chủ đích mới được ghi lịch sử; khôi phục mục đã có chỉ đọc, kiểm tra và render, không tạo mục mới để giữ người dùng ở lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lệnh ghi lịch sử bằng `pushState()`/`replaceState()` với việc đọc lại mục đang được kích hoạt.
- Dùng `popstate` và `hashchange` làm tín hiệu cần đối chiếu trạng thái, không xem chúng là hai bộ định tuyến độc lập.
- Khởi tạo màn hình khi mở URL trực tiếp, xử lý `history.state === null`, dữ liệu cũ và fragment không hỗ trợ.
- Khôi phục hai mục có cùng URL nhưng khác trạng thái giao diện.
- Tránh vẽ lặp và thông báo trợ năng lặp khi có nhiều tín hiệu cho cùng một kết quả.
- Viết ma trận kiểm thử phân biệt kiểm thử logic, quan sát trên trình duyệt thật và điều còn chưa xác nhận.

Một giao diện đổi đúng nội dung khi bấm liên kết vẫn có thể sai khi người dùng bấm Back. Lỗi thường không nằm ở thao tác vẽ màn hình, mà ở việc chương trình nhầm **đi tới một trạng thái mới** với **khôi phục một mục lịch sử đã có**.

Bài này xây dựng một bộ đồng bộ nhỏ cho JavaScript trong trình duyệt. URL, dữ liệu đi kèm mục lịch sử và DOM được đọc theo cùng một quy tắc; Back/Forward của trình duyệt vẫn thuộc quyền điều khiển của người dùng. Bài thực hành chỉ dùng ba fragment cố định trong cùng tài liệu, không gọi mạng, không mở trang ngoài và không cố giữ người dùng ở lại.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết DOM, `addEventListener()`, đối tượng `URL`, fragment sau dấu `#`, biểu mẫu cơ bản và `try...catch`. Không cần thư viện router. Trong bài, **mục lịch sử** là một entry; **duyệt lịch sử** là việc trình duyệt chuyển tới entry đã có; **đối chiếu** là đọc dữ liệu hiện tại rồi đưa DOM về trạng thái tương ứng.

## 2. Ba lớp dữ liệu, ba trách nhiệm

Hãy hình dung một trang ghi chú có ba phần: DOM, sự kiện và biểu mẫu.

| Lớp | Ví dụ trong bài | Trách nhiệm |
| --- | --- | --- |
| Địa chỉ có thể nhìn thấy | `#dom`, `#events`, `#forms` | Chọn phần đang được đánh dấu |
| Dữ liệu của mục lịch sử | `{ app, version, route, view }` | Bổ sung cách trình bày `normal` hoặc `compact` |
| DOM hiện tại | Liên kết được đánh dấu, dòng tóm tắt | Phản ánh ảnh chụp dữ liệu vừa đọc |

Quy ước thiết kế của bài là: fragment quyết định phần nội dung; `history.state` chỉ bổ sung chế độ trình bày nếu nhận diện đúng ứng dụng, đúng phiên bản và khớp phần nội dung đó. URL lạ không được tự ý diễn giải thành một đích ngoài trang.

Đây là **hợp đồng của ứng dụng mẫu**, không phải cấu trúc bắt buộc của History API. Một hệ thống khác có thể đưa cả bộ lọc vào URL để chia sẻ được. Điều quan trọng là chọn nguồn có thẩm quyền cho từng dữ liệu, rồi dùng cùng một quy tắc cho tải đầu, lệnh điều hướng và khôi phục lịch sử.

### 2.1. Không đồng nhất DOM với lịch sử

DOM có thể đã được sửa trước đó nhưng không còn phù hợp với URL mới. Ngược lại, người dùng có thể trở về một entry cũ trong khi DOM vẫn đang hiển thị lựa chọn vừa rời đi. Không dùng tên nút đã bấm gần nhất làm nguồn sự thật cho Back.

Ảnh chụp đầu vào nên được tạo lại mỗi lần đối chiếu:

```text
location.hash + history.state
            ↓ kiểm tra, chuẩn hóa
      { route, view }
            ↓ so sánh khóa kết quả
       cập nhật DOM nếu cần
```

Không có mũi tên từ “cập nhật DOM khi Back” quay lên “tạo mục lịch sử mới”. Nếu mỗi lần khôi phục lại tạo một entry, thao tác Back của người dùng sẽ bị chương trình bẻ thành một lần tiến mới.

### 2.2. URL không thay thế toàn bộ trạng thái phiên

Trong lab, hai entry có thể cùng là `#events` nhưng một entry ở chế độ đầy đủ, một entry ở chế độ gọn. Sao chép URL sang tab khác chỉ sao chép được `#events`, không bảo đảm mang theo phần dữ liệu bổ sung của entry cũ. Do đó tab mới phải hiển thị được chế độ mặc định, không đòi hỏi `state` luôn tồn tại.

Không dùng `history.state` làm chứng cứ đăng nhập, quyền truy cập, khoản thanh toán hay dữ liệu cần lưu bền vững. Những nội dung ấy có nguồn xác thực và vòng đời riêng; việc gắn một đối tượng vào lịch sử không biến nó thành dữ liệu đáng tin cậy.

## 3. Hiểu đúng các tín hiệu của trình duyệt

Các điểm API nền tảng dưới đây cần tách khỏi chính sách của ứng dụng:

- `pushState()` thêm entry; `replaceState()` thay entry hiện tại. Cả hai cần dữ liệu có thể được tuần tự hóa phù hợp và có thể ném lỗi.
- Gọi hai phương thức đó không tự phát `popstate` hay `hashchange`, kể cả khi URL được ghi có fragment khác. Vì vậy lệnh thành công phải tự yêu cầu render.
- `PopStateEvent.state` là dữ liệu gắn với entry được kích hoạt; nó có thể là `null`. Sự kiện này không có trường chuẩn cho biết “lùi” hay “tiến”.

Đối chiếu định nghĩa chính thức tại [WHATWG HTML: History interface và sự kiện lịch sử](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface).

### 3.1. `popstate` không phải tên khác của nút Back

Tên sự kiện không mô tả ý định của người dùng. Back, Forward hoặc một lần duyệt lịch sử do mã yêu cầu có thể đưa tài liệu tới entry khác. Không viết logic dạng “có `popstate` nghĩa là trừ chỉ số màn hình đi một”.

Ví dụ, chuỗi entry do lab tạo ra có thể là:

```text
A: #dom     + state null
B: #events  + view normal
C: #events  + view compact
```

Từ C về B, URL vẫn là `#events`. Nếu chỉ so `location.href`, chương trình sẽ bỏ lỡ thay đổi `compact → normal`. Cái cần so sánh là **kết quả giao diện sau chuẩn hóa**, không chỉ URL, cũng không phải tham chiếu đối tượng `state`.

Một sự kiện tổng hợp được phát bằng `dispatchEvent()` cũng không thực hiện duyệt lịch sử. Nó chỉ gọi các listener. Hãy dùng loại sự kiện đó để kiểm tra nhánh xử lý thuần túy, không dùng nó làm bằng chứng rằng Back thật đã hoạt động.

### 3.2. `hashchange` là tín hiệu fragment, không phải toàn bộ router

Sự kiện có hai trường `oldURL` và `newURL`, hữu ích cho nhật ký của chính lần thay đổi đó. Đối chiếu giao diện vẫn nên đọc URL **đang có hiệu lực**, thay vì lấy một URL trong nhật ký rồi điều hướng trở lại nó.

Lý do thực dụng: các thao tác liên tiếp có thể tạo nhiều tín hiệu đang chờ xử lý. Một bản ghi sự kiện kể chuyện đã xảy ra; nó không phải mệnh lệnh yêu cầu ứng dụng hồi phục một ảnh chụp cũ.

Một lần thay đổi fragment hoặc duyệt cùng tài liệu có thể liên quan đến cả `popstate` và `hashchange`. Không đặt giả định “mỗi thao tác đúng một sự kiện” hoặc “đổi hash thì chắc chắn không có `popstate`”. Thuật toán áp dụng bước lịch sử có xử lý `popstate`, trạng thái được lưu và việc xếp tác vụ `hashchange` khi fragment đổi. Xem [WHATWG HTML: Updating the document](https://html.spec.whatwg.org/multipage/browsing-the-web.html#updating-the-document).

### 3.3. Bảng dùng để thiết kế, không phải đồng hồ sự kiện

| Nguồn thay đổi | Ứng dụng cần làm | Điều không được suy ra |
| --- | --- | --- |
| Tải trang trực tiếp | Gọi đối chiếu ban đầu | Sẽ luôn có một `popstate` giúp khởi tạo |
| Lệnh `pushState()` thành công | Tự gọi đối chiếu | Trình duyệt sẽ phát sự kiện hộ |
| Lệnh `replaceState()` thành công | Tự gọi đối chiếu | Có thêm một điểm dừng Back |
| Nhận `popstate` | Đọc URL và state hiện tại | Người dùng chắc chắn bấm Back đúng một bước |
| Nhận `hashchange` | Đọc URL và state hiện tại | Chỉ handler này cần chạy hoặc nội dung đã được vẽ |
| Nhận `pageshow` | Đối chiếu lại theo vòng đời | Tài liệu mới luôn được tạo từ đầu |

Bảng nêu phản ứng thiết kế của mẫu, không cam kết số lượng, thứ tự toàn cục hoặc thời điểm vẽ của mọi trình duyệt. Khi cần tìm một lỗi tương thích, hãy ghi lại thao tác, phiên bản trình duyệt, URL/state trước và sau, cùng các sự kiện thực tế.

## 4. Hai đường đi bắt buộc phải tách

### 4.1. Đường lệnh: ý định rõ ràng của người dùng

```text
Người dùng bấm nút trong form
  → kiểm tra lựa chọn thuộc danh sách cho phép
  → tạo URL cùng tài liệu
  → pushState hoặc replaceState trong try...catch
  → nếu thành công: đọc lại trạng thái và render
  → nếu thất bại: báo lỗi, không giả vờ đã điều hướng
```

Thay đổi một ô chọn trong lab chưa tạo lịch sử. Người dùng phải bấm nút có nhãn mô tả rõ thao tác. Cách bố trí này giúp tách “đang soạn lựa chọn” với “đã áp dụng lựa chọn”, đồng thời hạn chế bất ngờ khi thao tác bằng bàn phím. Đây là lựa chọn thiết kế phù hợp với tinh thần giao diện dự đoán được trong [WAI: Understanding On Input](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html).

### 4.2. Đường khôi phục: không ghi lịch sử

```text
Tín hiệu lịch sử hoặc vòng đời
  → đọc trạng thái đang có
  → kiểm tra schema và fragment
  → tính ảnh chụp giao diện
  → render nếu kết quả khác
```

Các handler này không gọi `pushState()`, `replaceState()`, `location.assign()`, `location.replace()`, `history.go()` hoặc `history.back()`. Chúng không hủy Back, không tự tiến lại và không chèn entry “chặn cửa”. Nếu fragment không hỗ trợ, giao diện giải thích rồi để URL nguyên vẹn.

### 4.3. Tính lặp không làm thay đổi kết quả

Một hàm đối chiếu tốt có tính **idempotent**: cùng ảnh chụp đầu vào thì kết quả giao diện không đổi khi gọi lại. Nhật ký có thể ghi hai sự kiện để phục vụ quan sát, nhưng không vì thế mà:

- Thông báo hai lần cùng một nội dung qua vùng trạng thái.
- Dời focus hai lần.
- Khởi chạy hai yêu cầu dữ liệu giống nhau.
- Hủy rồi dựng lại cả cây DOM vốn đang đúng.

Mẫu dùng khóa `route|view` để tránh hiệu ứng DOM trùng. Đây không phải cách xóa sự kiện hay kết luận hai sự kiện là một. Nó chỉ nói rằng **giao diện này không có thêm việc phải làm**.

Nếu ứng dụng có bộ lọc, phân trang, ngôn ngữ hoặc dữ liệu phiên bản khác, khóa phải chứa đủ phần ảnh hưởng kết quả. So sánh thiếu trường tạo ra màn hình cũ; so sánh cả timestamp không liên quan lại khiến mọi lần đều render.

### 4.4. Sơ đồ quyền ghi và đường đối chiếu chung

Sơ đồ mô tả quyền của mã ứng dụng, không khẳng định thứ tự phát sự kiện của trình duyệt. Nhánh khôi phục không có cạnh đi tới phép ghi; hai nhánh chỉ gặp nhau ở bước đọc ảnh chụp.

```mermaid
flowchart TD
  A["Submit có chủ đích"] --> B{"Lựa chọn hợp lệ và còn ngân sách?"}
  B -->|"Không"| C["Báo lý do và giữ nguyên lịch sử"]
  B -->|"Có"| D{"Push trùng kết quả hiện tại?"}
  D -->|"Có"| E["Không thêm mục trùng"]
  D -->|"Không"| F["Ghi pushState hoặc replaceState"]
  F -->|"Ném lỗi"| G["Báo thất bại và không render giả"]
  F -->|"Thành công"| H["Đọc URL và history.state hiện tại"]
  I["Boot, popstate, hashchange hoặc pageshow"] --> H
  H --> J["Kiểm tra fragment và schema; dùng mặc định nếu cần"]
  J --> K{"Khóa route và view khác lần render trước?"}
  K -->|"Không"| L["Chỉ ghi nhật ký; không thông báo lại"]
  K -->|"Có"| M["Cập nhật DOM và status một lần"]
```

Nếu đã gọi `dispose()`, mọi đường thuộc bộ theo dõi dừng trước khi tới đối chiếu; liên kết neo gốc vẫn do trình duyệt xử lý.

## 5. Ví dụ hoàn chỉnh: ba fragment, hai chế độ trình bày

### 5.1. Phạm vi và cách chạy

Lưu đoạn HTML dưới đây thành một tệp thực hành riêng do bạn tạo, chẳng hạn `history-lab.html`, rồi mở trong trình duyệt hiện đại. Bạn cũng có thể dùng máy chủ tĩnh phát triển đã có. Mã không tải thư viện, không gọi API, không lưu cookie hoặc storage và không gửi dữ liệu ra ngoài.

Chỉ ba fragment được ứng dụng nhận diện: `#dom`, `#events`, `#forms`; fragment rỗng chọn DOM mặc định. Các liên kết đều trỏ tới phần tử có thật trong tài liệu. URL không bị làm giả, và phần pathname/query hiện tại được giữ khi nút của lab tạo URL mới.

Dùng tab thử nghiệm riêng. Nút Back/Forward gốc có thể đưa bạn ra khỏi tài liệu nếu lịch sử thực của tab dẫn tới nơi khác; đây là hành vi cần được tôn trọng. Lab không đọc được toàn bộ danh sách lịch sử của tab và không bảo đảm giữ bạn ở trang hiện tại.

Giới hạn tám lần ghi thành công chỉ áp dụng cho các nút `pushState`/`replaceState` của **lần chạy tài liệu này**. Nó không giới hạn lịch sử do liên kết gốc tạo ra, không đếm toàn bộ lịch sử tab và không xóa lịch sử khi tải lại trang.

**Đầu vào của ca mẫu:** mở tệp tại `#dom` với state chưa được lab gắn, sau đó submit Sự kiện + Đầy đủ rồi Sự kiện + Gọn. **Đầu ra:** một trang HTML độc lập có liên kết neo thật, biểu mẫu ghi có giới hạn, tóm tắt, đánh dấu phần hiện hành và nhật ký; khi Back từ mục cuối về mục giữa, tóm tắt phải đổi từ “Sự kiện · gọn” sang cách trình bày đầy đủ dù URL vẫn là `#events`. Chuỗi chi tiết và kỳ vọng từng bước nằm ở mục 6.

### 5.2. Mã HTML, CSS và JavaScript

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lab lịch sử cùng tài liệu</title>
  <style>
    :root { font-family: system-ui, sans-serif; line-height: 1.6; }
    body { max-width: 56rem; margin: 2rem auto; padding: 0 1rem; }
    a, button, select { font: inherit; }
    a { color: #0645ad; }
    :focus-visible { outline: 3px solid #8c3b00; outline-offset: 3px; }
    nav ul { display: flex; flex-wrap: wrap; gap: 1rem; padding-left: 1.25rem; }
    a[aria-current="location"] { font-weight: 750; text-decoration-thickness: 3px; }
    fieldset { display: grid; gap: .75rem; margin: 1rem 0; }
    label { display: grid; gap: .25rem; }
    button { padding: .4rem .7rem; }
    article { border: 1px solid #727272; padding: 1rem; margin: 1rem 0; }
    article[data-current="true"] { border-inline-start: .5rem solid #145a32; }
    #log { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid; padding: 1rem; }
    #summary { padding: .75rem; background: #edf6ee; color: #152c1b; }
  </style>
</head>
<body>
  <h1>Quan sát lịch sử cùng tài liệu</h1>
  <p>Liên kết dùng fragment thật. Các phần nội dung luôn tồn tại bên dưới.</p>
  <nav aria-label="Các phần ghi chú">
    <ul>
      <li><a href="#dom" data-route="dom">DOM</a></li>
      <li><a href="#events" data-route="events">Sự kiện</a></li>
      <li><a href="#forms" data-route="forms">Biểu mẫu</a></li>
    </ul>
  </nav>

  <form id="commands">
    <fieldset>
      <legend>Soạn lựa chọn rồi bấm nút để áp dụng</legend>
      <label for="route-choice">Phần nội dung
        <select id="route-choice">
          <option value="dom">DOM</option>
          <option value="events">Sự kiện</option>
          <option value="forms">Biểu mẫu</option>
        </select>
      </label>
      <label for="view-choice">Cách trình bày tóm tắt
        <select id="view-choice">
          <option value="normal">Đầy đủ</option>
          <option value="compact">Gọn</option>
        </select>
      </label>
      <p>Ô chọn là bản nháp. Back không ghi đè lựa chọn bạn đang soạn.</p>
      <div>
        <button id="push-button" type="submit" value="push">Thêm mục lịch sử</button>
        <button id="replace-button" type="submit" value="replace">Thay mục hiện tại</button>
      </div>
    </fieldset>
  </form>

  <section aria-labelledby="current-heading">
    <h2 id="current-heading">Kết quả đang có hiệu lực</h2>
    <p id="summary">Đang khởi tạo bộ đối chiếu.</p>
    <p id="operation-note">Chưa ghi lịch sử bằng nút của lab.</p>
    <p id="live-status" role="status" aria-atomic="true"></p>
  </section>

  <article id="dom" data-section="dom">
    <h2>DOM</h2>
    <p>DOM mô tả cấu trúc tài liệu để JavaScript đọc và cập nhật.</p>
  </article>
  <article id="events" data-section="events">
    <h2>Sự kiện</h2>
    <p>Listener phản ứng với tín hiệu; không phải tín hiệu nào cũng là ý định mới.</p>
  </article>
  <article id="forms" data-section="forms">
    <h2>Biểu mẫu</h2>
    <p>Tách dữ liệu người dùng đang soạn khỏi kết quả đã áp dụng.</p>
  </article>

  <section aria-labelledby="log-heading">
    <h2 id="log-heading">Nhật ký tối đa 24 dòng</h2>
    <p>Nhật ký không phải vùng thông báo trực tiếp cho trình đọc màn hình.</p>
    <pre id="log"></pre>
    <button id="stop-button" type="button">Dừng bộ theo dõi của lab</button>
  </section>

  <script>
  (() => {
    "use strict";

    const APP = "same-document-history-lab";
    const VERSION = 1;
    const WRITE_LIMIT = 8;
    const LOG_LIMIT = 24;
    const labels = new Map([
      ["dom", "DOM"],
      ["events", "Sự kiện"],
      ["forms", "Biểu mẫu"]
    ]);
    const views = new Set(["normal", "compact"]);
    const form = document.querySelector("#commands");
    const routeChoice = document.querySelector("#route-choice");
    const viewChoice = document.querySelector("#view-choice");
    const pushButton = document.querySelector("#push-button");
    const replaceButton = document.querySelector("#replace-button");
    const stopButton = document.querySelector("#stop-button");
    const summary = document.querySelector("#summary");
    const note = document.querySelector("#operation-note");
    const live = document.querySelector("#live-status");
    const logNode = document.querySelector("#log");
    const links = [...document.querySelectorAll("a[data-route]")];
    const articles = [...document.querySelectorAll("article[data-section]")];

    let active = true;
    let disposed = false;
    let writes = 0;
    let serial = 0;
    let renderedKey = null;
    const lines = [];

    function log(message) {
      lines.push(`${++serial}. ${message}`);
      if (lines.length > LOG_LIMIT) lines.shift();
      logNode.textContent = lines.join("\n");
    }

    function routeFromHash(hash) {
      if (hash === "" || hash === "#") return "dom";
      const candidate = hash.slice(1);
      return labels.has(candidate) ? candidate : null;
    }

    function validState(value, route) {
      return route !== null &&
        value !== null && typeof value === "object" &&
        !Array.isArray(value) &&
        value.app === APP && value.version === VERSION &&
        value.route === route && views.has(value.view);
    }

    function readSnapshot() {
      const hash = location.hash;
      const route = routeFromHash(hash);
      const state = history.state;
      const accepted = validState(state, route);
      return {
        route,
        view: accepted ? state.view : "normal",
        accepted
      };
    }

    function reconcile(source) {
      if (!active || disposed) return;
      const snapshot = readSnapshot();
      const key = `${snapshot.route ?? "unknown"}|${snapshot.view}`;
      if (key === renderedKey) {
        log(`${source}: kết quả không đổi; không thông báo lại`);
        return;
      }

      const label = labels.get(snapshot.route);
      for (const link of links) {
        if (link.dataset.route === snapshot.route) {
          link.setAttribute("aria-current", "location");
        } else {
          link.removeAttribute("aria-current");
        }
      }
      for (const article of articles) {
        article.dataset.current = String(article.dataset.section === snapshot.route);
      }

      if (label === undefined) {
        summary.textContent = "Fragment không được hỗ trợ. Chọn một liên kết có sẵn; URL được giữ nguyên.";
        document.title = "Fragment không hỗ trợ | Lab lịch sử";
        live.textContent = "Chưa có phần nội dung được chọn trong lab.";
      } else {
        const viewLabel = snapshot.view === "compact" ? "gọn" : "đầy đủ";
        summary.textContent = snapshot.view === "compact"
          ? `${label} · gọn`
          : `Đang đánh dấu phần ${label}. Cách trình bày đầy đủ; các phần khác vẫn đọc được.`;
        document.title = `${label} | Lab lịch sử`;
        live.textContent = `Phần ${label}, trình bày ${viewLabel}.`;
      }
      renderedKey = key;
      log(`${source}: render ${key}`);
    }

    function updateButtons() {
      const disabled = disposed || writes >= WRITE_LIMIT;
      pushButton.disabled = disabled;
      replaceButton.disabled = disabled;
    }

    function onCommand(event) {
      event.preventDefault(); // Chỉ chặn submit của form lab, không chặn Back.
      if (!active || disposed) return;
      const mode = event.submitter?.value ?? "push";
      const route = routeChoice.value;
      const view = viewChoice.value;
      if (!new Set(["push", "replace"]).has(mode) ||
          !labels.has(route) || !views.has(view)) {
        note.textContent = "Lựa chọn không hợp lệ; chưa ghi lịch sử.";
        return;
      }
      if (writes >= WRITE_LIMIT) {
        note.textContent = "Đã hết ngân sách ghi của lần chạy này. Liên kết và Back/Forward vẫn thuộc trình duyệt.";
        updateButtons();
        return;
      }

      const current = readSnapshot();
      if (mode === "push" && current.route === route && current.view === view) {
        note.textContent = "Kết quả đã như lựa chọn; không thêm mục trùng.";
        return;
      }
      const target = new URL(location.href);
      target.hash = route; // Chỉ fragment cố định; không nhận URL tùy ý.
      const state = { app: APP, version: VERSION, route, view };
      try {
        if (mode === "push") {
          history.pushState(state, "", target.href);
        } else {
          history.replaceState(state, "", target.href);
        }
      } catch (error) {
        const name = error instanceof Error ? error.name : "UnknownError";
        note.textContent = `Không ghi được lịch sử (${name}). Giao diện chưa được điều hướng bởi lệnh này.`;
        log(`command ${mode}: ghi thất bại`);
        return;
      }
      writes += 1;
      note.textContent = `${mode} thành công; ${writes}/${WRITE_LIMIT} lần ghi của lab. Ô chọn vẫn là bản nháp.`;
      updateButtons();
      reconcile(`command ${mode}`); // push/replace không tự phát hai sự kiện bên dưới.
    }

    function fragmentForLog(url) {
      try {
        const hash = new URL(url).hash;
        return hash.slice(0, 32) || "(rỗng)";
      } catch {
        return "(không đọc được)";
      }
    }

    function onPopState(event) {
      if (!active || disposed) return;
      log(`popstate nhận được; state ${event.state === null ? "null" : typeof event.state}`);
      reconcile("popstate");
    }

    function onHashChange(event) {
      if (!active || disposed) return;
      log(`hashchange ${fragmentForLog(event.oldURL)} → ${fragmentForLog(event.newURL)}`);
      reconcile("hashchange"); // Không dùng newURL như lệnh điều hướng.
    }

    function onPageHide() {
      active = false; // Không tháo pageshow: tài liệu có thể được tái sử dụng.
    }

    function onPageShow(event) {
      if (disposed) return;
      active = true;
      log(`pageshow; persisted=${event.persisted}`);
      reconcile("pageshow");
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      active = false;
      window.removeEventListener("popstate", onPopState);
      window.removeEventListener("hashchange", onHashChange);
      window.removeEventListener("pagehide", onPageHide);
      window.removeEventListener("pageshow", onPageShow);
      form.removeEventListener("submit", onCommand);
      stopButton.removeEventListener("click", dispose);
      stopButton.disabled = true;
      updateButtons();
      note.textContent = "Bộ theo dõi đã dừng. Dấu chọn và tóm tắt không còn được đồng bộ; liên kết fragment gốc vẫn dùng được.";
      log("dispose: đã gỡ listener thuộc lab");
    }

    form.addEventListener("submit", onCommand);
    stopButton.addEventListener("click", dispose);
    window.addEventListener("popstate", onPopState);
    window.addEventListener("hashchange", onHashChange);
    window.addEventListener("pagehide", onPageHide);
    window.addEventListener("pageshow", onPageShow);
    updateButtons();
    reconcile("boot"); // Không chờ popstate để vẽ lần đầu.
  })();
  </script>
</body>
</html>
```

### 5.3. Vì sao mẫu giữ mọi phần nội dung trong DOM?

Đây không phải router thay toàn bộ màn hình. Ba phần ghi chú vẫn đọc được khi JavaScript chưa chạy hoặc đã dừng. Liên kết fragment có đích thật để hành vi neo của trình duyệt còn có ích. JavaScript chỉ đánh dấu phần hiện hành, đổi tóm tắt và quản lý dữ liệu trình bày đi kèm entry.

Nhờ vậy bài có thể tập trung vào hợp đồng lịch sử mà không lẫn lỗi tải dữ liệu, dựng component, hủy DOM hoặc máy chủ xử lý URL. Không nên suy rộng rằng mọi SPA chỉ cần thay `aria-current` là xong.

### 5.4. Các bất biến nên đọc ngay trong mã

1. Chỉ `onCommand()` có quyền ghi lịch sử, và chỉ ghi sau thao tác submit rõ ràng.
2. Mọi URL do nút tạo đều xuất phát từ `location.href`, chỉ thay bằng fragment trong danh sách cố định.
3. Các listener lịch sử và vòng đời chỉ gọi đối chiếu, không tạo entry thay thế cho entry vừa trở về.
4. `renderedKey` có `view`, nên hai entry cùng fragment nhưng khác cách trình bày vẫn tạo kết quả khác.
5. `accepted` chỉ phục vụ kiểm tra nội bộ; việc state hợp lệ hay không không tự tạo một hiệu ứng giao diện riêng trong mẫu.
6. Fragment không hỗ trợ được trình bày bằng thông báo chung. Chuyển từ một fragment lạ sang fragment lạ khác có thể không cần render, vì kết quả hiển thị vẫn giống nhau.
7. Nhật ký chỉ ghi loại state và fragment rút gọn; không ghi toàn bộ URL, nội dung state hoặc dữ liệu riêng tư.
8. Không có lời gọi `.focus()` hay thay `scrollRestoration`. Mẫu không tự tranh quyền focus/cuộn khi khôi phục.

`textContent` được dùng cho các chuỗi hiển thị. Nhật ký không phân tích fragment thành HTML, không tìm selector từ URL và không chạy mã từ URL.

### 5.5. Phân tích thiết kế và nhánh biên của sản phẩm

| Quyết định | Vì sao chọn | Hệ quả cần kiểm tra |
| --- | --- | --- |
| Giữ ba phần nội dung trong DOM và dùng liên kết neo thật | Nội dung vẫn đọc được khi script dừng; không cần mô phỏng một router thay màn hình | Sau Dừng, neo còn dùng được nhưng tóm tắt đã được báo là không đồng bộ |
| Tách ô chọn bản nháp khỏi submit ghi lịch sử | Việc sửa lựa chọn chưa phải lệnh áp dụng; Back không xóa bản nháp đang soạn | Chỉ submit hợp lệ làm tăng bộ đếm ghi; thay select không ghi |
| Dùng khóa route và view đã chuẩn hóa | Cùng URL vẫn có thể thuộc hai entry khác view; nhiều tín hiệu có thể dẫn tới cùng kết quả | Back state-only đổi view; tín hiệu trùng không đổi status lần nữa |
| Không tự sửa URL/state trong nhánh khôi phục | Dữ liệu thiếu hoặc lạ không cho phép thay lịch sử của người dùng | Với `#unknown` và state bất kỳ, hiển thị thông báo chung, không đánh dấu liên kết nào và giữ nguyên địa chỉ |

Nhánh biên cuối không phải lỗi phải “chữa” bằng redirect: nội dung ba phần vẫn có sẵn, người dùng có thể chọn liên kết hợp lệ hoặc tiếp tục Back. Nếu một lệnh ghi ném lỗi, lab giữ kết quả cũ, báo thất bại và không tăng số lần ghi thành công; nó không thử vượt giới hạn của trình duyệt.

## 6. Theo dấu một chuỗi thao tác cụ thể

Bắt đầu bằng cách mở lab với fragment `#dom`, chưa có state do lab gắn vào entry đó. Bảng sau là **kết quả cần đối chiếu**, không phải nhật ký đã quan sát trên một trình duyệt cụ thể.

| Bước | Thao tác chủ động | Entry đang có hiệu lực theo kịch bản | Kết quả giao diện cần có |
| --- | --- | --- | --- |
| 1 | Mở URL `#dom` | A: DOM, state có thể null | DOM, đầy đủ |
| 2 | Chọn Sự kiện + Đầy đủ, bấm Thêm | B: `#events`, normal | Sự kiện, đầy đủ |
| 3 | Giữ Sự kiện, chọn Gọn, bấm Thêm | C: `#events`, compact | Sự kiện, gọn |
| 4 | Bấm Back gốc một lần | B | Sự kiện, đầy đủ dù URL không đổi |
| 5 | Bấm Back gốc một lần | A | DOM, đầy đủ; null không gây lỗi |
| 6 | Bấm Forward gốc một lần | B | Sự kiện, đầy đủ |
| 7 | Chọn Biểu mẫu + Gọn, bấm Thay mục hiện tại | B được thay bằng lựa chọn mới | Biểu mẫu, gọn |
| 8 | Bấm Back gốc một lần | A | DOM, đầy đủ; không có entry riêng cho B trước khi thay |

Không dựa vào số thứ tự nhật ký để suy ra chỉ số entry. Một lần render, một sự kiện và một entry là ba đại lượng khác nhau.

### 6.1. Sau Back rồi thêm mục mới

Trong mô hình lịch sử tuyến tính thông thường của kịch bản, nếu bạn đang ở B rồi tạo entry mới, nhánh Forward cũ không còn là chuỗi tiến trước đó. Vì thế kiểm thử “Forward phải quay lại C” chỉ hợp lệ nếu bạn chưa tạo một lệnh mới làm thay đổi chuỗi đó.

Đừng sửa code chỉ vì một ca thử đã tự phá điều kiện đầu của chính nó. Ghi chuỗi thao tác đầy đủ, hoặc bắt đầu lại trong tab thử nghiệm có ngữ cảnh đã biết.

### 6.2. `replaceState()` không phải công cụ sửa mọi khôi phục

Một ứng dụng có thể chủ động chuẩn hóa entry hiện tại khi người dùng yêu cầu, nhưng không nên âm thầm dùng `replaceState()` trong mọi handler chỉ để né `null`. Lab cho phép `null` bằng giá trị mặc định, do đó không cần ghi lúc boot hoặc Back.

Nút “Thay mục hiện tại” trong mẫu có chủ đích rõ và có thể đổi cả phần nội dung. Trong sản phẩm thật, hãy đặt nhãn phù hợp nghiệp vụ; đừng gọi thao tác thay địa chỉ là “chỉ xem trước” nếu nó thực sự thay entry.

## 7. Các điểm khó khi thiết kế cho Back/Forward

### 7.1. Gọi Back không đồng nghĩa đã tới đích

`history.back()` không trả một Promise cho entry đích; thiếu entry trước thì không có gì để lùi tới. `history.length` cho biết số entry trong phạm vi API mô tả, không cho ứng dụng biết “còn bao nhiêu màn hình của tôi phía sau” hay URL nào sẽ xuất hiện. Định nghĩa phương thức có tại [WHATWG HTML: History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface).

Vì vậy nếu sản phẩm cần nút “Về danh sách”, thường nên cung cấp liên kết rõ tới danh sách thuộc ứng dụng, thay vì gắn nhãn nghiệp vụ cho một lời gọi Back có đích không biết. Nếu thật sự muốn thao tác giống Back trình duyệt, hãy đặt tên và giải thích đúng như vậy; sau lời gọi chỉ chờ tín hiệu và đối chiếu, không lập tức vẽ màn hình mình đoán.

Lab dùng nút Back/Forward gốc để tránh ngụ ý rằng ứng dụng kiểm soát toàn bộ lịch sử tab. Không dùng mẹo tạo entry dự phòng liên tục để Back không thoát trang.

### 7.2. State không có, state lạ và state không khớp

Một ảnh chụp có thể không dùng được vì:

- Entry ban đầu không được gắn state của lab.
- Người dùng mở URL trong tab khác.
- Mã phiên bản trước để lại schema cũ.
- Một phần khác trong cùng ứng dụng dùng cùng History API nhưng khác hợp đồng.
- Fragment và trường `route` trong state không còn khớp nhau.

Mẫu không đoán cách di trú dữ liệu. Nó chỉ chấp nhận phiên bản 1 đúng nhãn ứng dụng, dùng `normal` cho phần bổ sung không hợp lệ và không chỉnh sửa entry khi khôi phục. Trong sản phẩm cần migration thật, hãy định nghĩa các phiên bản được đọc, chuyển dữ liệu trong bộ nhớ và kiểm thử từng nhánh; việc ghi trở lại lịch sử là một quyết định riêng, không phải tác dụng phụ bắt buộc của đọc.

### 7.3. Dữ liệu bất đồng bộ và kết quả đến muộn

Lab cố ý không có Fetch. Khi đưa mô hình này vào ứng dụng có API, khóa chống render lặp chưa đủ để xử lý mọi cuộc đua:

```text
Đang ở DOM → yêu cầu dữ liệu DOM bắt đầu
Đổi sang Sự kiện → yêu cầu dữ liệu Sự kiện bắt đầu
Kết quả DOM về sau → không được vẽ đè Sự kiện
```

Thiết kế bổ sung nên gắn mỗi công việc với mã thế hệ của ảnh chụp hiện hành, hủy công việc cũ nếu API hỗ trợ và kiểm tra lại mã trước khi commit DOM. Khi tài liệu tạm ẩn hoặc component bị hủy, vô hiệu hóa các kết quả chưa hoàn tất. Phần hiển thị lỗi cũng phải tuân cùng kiểm tra, nếu không thông báo lỗi của trang cũ vẫn có thể đè trang mới.

Đây là hướng mở rộng kiến trúc, **không phải khả năng đã được triển khai trong lab**. Không thêm một `setTimeout()` rồi coi là giải quyết xong điều hướng, tải dữ liệu và khôi phục cuộn.

### 7.4. Cuộn và focus có vòng đời riêng

Không suy từ “URL đã đổi” rằng mọi phần việc của trình duyệt về cuộn, lịch sử hoặc hiển thị đều hoàn tất. Một timeout không phải bằng chứng đã có một lần paint; một sự kiện cũng không tự bảo đảm dữ liệu ứng dụng đã sẵn sàng.

Mẫu không chuyển `history.scrollRestoration` sang `manual`. Cách cuộn của liên kết neo gốc và khôi phục vị trí do trình duyệt quản lý cần được quan sát trên môi trường thật. Khi người dùng Back, việc tự focus đầu trang có thể kéo họ khỏi vị trí họ đang mong đợi; mẫu không làm điều đó.

Nếu sản phẩm thật thay cả màn hình, cần một chính sách riêng: khi nào chuyển focus sau lệnh mới, khi nào giữ/khôi phục điểm đọc khi duyệt lịch sử, và fallback khi phần tử cũ không còn. Lưu tham chiếu DOM tùy tiện trong state không giải quyết được việc này.

### 7.5. Khôi phục tài liệu và tránh listener nhân đôi

Đừng thiết kế với giả định “rời trang là toàn bộ JavaScript chắc chắn bị hủy ngay”. Mẫu giữ listener vòng đời để `pageshow` có thể đối chiếu lại. `pagehide` chỉ đánh dấu tạm không xử lý công việc; nó không tháo luôn listener mà mẫu cần khi trở lại.

`pageshow.persisted` là thông tin vòng đời hữu ích khi ghi nhật ký, không phải công tắc cho phép tạo thêm entry. Dù trở lại theo cách nào, đọc URL/state hiện tại rồi render vẫn là hướng xử lý của mẫu. Xem định nghĩa sự kiện tại [WHATWG HTML: PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface).

Trong component có mount/unmount, chỉ đăng ký một bộ listener cho mỗi vòng đời và có hàm dọn dẹp đối xứng. Mã trên là script chạy một lần; nút Dừng gọi `dispose()` để minh họa quyền sở hữu listener. Nó không giả vờ vẫn theo dõi sau khi gỡ bỏ.

## 8. Trợ năng và phản hồi không gây nhiễu

Mẫu giữ các liên kết `<a>` và nút `<button>` thật, có nhãn cho ô chọn, tiêu đề cho vùng nội dung và chỉ báo focus nhìn thấy được. `aria-current="location"` bổ sung ý nghĩa cho liên kết đang được chọn; màu và đường viền không phải tín hiệu duy nhất.

Vùng `role="status"` chứa thông điệp ngắn về kết quả. Nhật ký kỹ thuật không phải live region, nên một cặp sự kiện không tạo chuỗi đọc hàng chục dòng. Khóa kết quả giúp tránh ghi lại cùng thông điệp chỉ vì có thêm tín hiệu. Cách thông báo trạng thái không chuyển focus có cơ sở trong [WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Tuy vậy, sự có mặt của ARIA không chứng minh toàn bộ trải nghiệm đã đạt yêu cầu. Cần thử thực tế:

- Đi qua liên kết, ô chọn và nút bằng bàn phím; thay lựa chọn chưa tự ghi lịch sử.
- Nhận biết được lựa chọn đang có hiệu lực so với bản nháp trong form.
- Dùng Back/Forward mà không bị focus của mã tự kéo đi.
- Nghe thông điệp trạng thái ở mức đủ dùng, không bị nhật ký ngắt lời.
- Phóng to, đổi độ rộng cửa sổ và kiểm tra tương phản/focus.
- Kiểm tra hành vi neo, thứ tự đọc và thông báo trên tổ hợp trình duyệt/trình đọc màn hình mục tiêu.

Không công bố “đã kiểm thử trợ năng” nếu mới chỉ đọc HTML hoặc chạy bộ giả lập DOM. Đây là danh sách việc cần thử trên người dùng và công cụ thật.

## 9. Kế hoạch kiểm thử có thể lặp lại

### 9.1. Tách kiểm thử logic khỏi quan sát nền tảng

| Nhóm | Có thể chứng minh bằng kiểm thử logic/mô phỏng | Cần quan sát trình duyệt thật |
| --- | --- | --- |
| Đọc ảnh chụp | Allowlist fragment, schema, giá trị mặc định | Cách URL hiển thị và fragment được trình duyệt xử lý |
| Lệnh của lab | Payload, số lần ghi, nhánh lỗi | Ràng buộc thực tế của History API trong môi trường chạy |
| Đối chiếu | Hai tín hiệu cùng kết quả không đổi status lần hai | Những sự kiện thực sự phát sinh cho thao tác Back/Forward |
| Vòng đời | Hàm dọn dẹp gỡ đúng listener | Việc tài liệu có được giữ trong bfcache hay không |
| Trải nghiệm | DOM có thuộc tính mong đợi | Cuộn, focus, thông báo qua công nghệ hỗ trợ |

Một history giả do test tự xây dựng không phải bộ máy lịch sử của trình duyệt. Khi test chủ động gọi listener, kết quả chỉ chứng minh listener xử lý đúng đầu vào đó.

### 9.2. Ca kiểm thử cho các hàm đọc

Giả sử không có state khác được chấp nhận:

| Đầu vào | Kết quả cần có |
| --- | --- |
| Fragment rỗng, state null | `dom`, `normal` |
| `#forms`, state null | `forms`, `normal` |
| `#events`, state đúng app/version/route, view compact | `events`, `compact` |
| `#events`, state route dom | `events`, `normal` |
| `#events`, version 999 | `events`, `normal` |
| `#events`, state là mảng | `events`, `normal` |
| `#events`, view ngoài danh sách | `events`, `normal` |
| `#EVENTS` hoặc `#unknown`, kể cả state có vẻ đúng | route không hỗ trợ; không ghi lại URL |

Hợp đồng không tự giải mã hoặc chuẩn hóa alias fragment. Nếu muốn hỗ trợ chữ hoa, ký tự mã hóa hoặc tên tiếng Việt, hãy thiết kế phép ánh xạ minh bạch rồi mở rộng các ca thử; không thêm chuyển đổi tùy tiện trong mỗi handler.

### 9.3. Ca kiểm thử cho lệnh

1. Khi kết quả hiện tại khác lựa chọn, submit `push` ghi đúng một lần rồi cập nhật giao diện.
2. `push` cùng route và view không tạo mục trùng vô ích.
3. `push` cùng route nhưng view khác vẫn được ghi: đây là ca bắt lỗi chỉ so URL.
4. `replace` có thể lưu state hợp lệ vào entry hiện tại ngay cả khi hình thức hiển thị không đổi.
5. Khi lời gọi ghi ném lỗi giả lập, số lần ghi thành công không tăng và không có render giả thành công.
6. Lựa chọn không thuộc allowlist không được biến thành URL.
7. Sau tám lần ghi thành công, các nút ghi bị vô hiệu hóa; liên kết gốc vẫn có chức năng riêng.
8. Khi `pagehide` đã xảy ra trong mô phỏng, handler lệnh không ghi; `pageshow` đối chiếu lại mà không ghi.

Việc ép History API ném lỗi trong mock là một kiểm tra nhánh chương trình, không phải báo cáo rằng trình duyệt thật đã ném lỗi đó.

### 9.4. Ma trận quan sát thủ công

| Ca | Chuẩn bị và thao tác | Tiêu chí quan sát |
| --- | --- | --- |
| Tải trực tiếp | Mở `#forms` | Biểu mẫu được đánh dấu ngay, không chờ Back |
| Hash gốc | Kích hoạt từng liên kết trong nav | Địa chỉ fragment rõ ràng; các đích neo vẫn có thật |
| State-only | Thêm events normal rồi events compact | Back đổi cách trình bày dù fragment giữ nguyên |
| Hai tín hiệu | Ghi nhật ký khi duyệt giữa các fragment | Không lặp thông điệp trạng thái cho cùng kết quả |
| Fragment lạ | Nhập fragment không hỗ trợ rồi xác nhận | Không crash, không tự viết lại URL, không tạo vòng lặp |
| Nút gốc | Duyệt Back/Forward qua chuỗi đã biết | Không bị mã ép quay lại; có thể rời tài liệu nếu lịch sử dẫn ra ngoài |
| Dừng | Bấm Dừng, rồi dùng liên kết fragment | Neo gốc còn hoạt động; tóm tắt được tuyên bố là không còn đồng bộ |
| Trở về tài liệu | Rời và trở lại bằng điều hướng bình thường | Ghi nhận `pageshow`/`persisted` thực tế; không mặc định bfcache đã được dùng |

Khi chạy, ghi ngày kiểm tra, trình duyệt/phiên bản, hệ điều hành, cách phục vụ tệp và công nghệ hỗ trợ nếu có. Chỉ điền cột “đã đạt” sau khi thực hiện thật. Bài này cung cấp mã và kế hoạch; các kết quả trong bảng là **kỳ vọng kiểm thử**, không phải chứng nhận đã chạy trên Chrome, Firefox, Safari hoặc trình đọc màn hình.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Giả thuyết cần kiểm tra | Cách sửa về mặt thiết kế |
| --- | --- | --- |
| Nút của ứng dụng đổi URL nhưng nội dung không đổi | Đang chờ sự kiện do push/replace tự phát | Sau ghi thành công, gọi cùng hàm đối chiếu |
| Back đổi URL nhưng phần đánh dấu cũ | Không nghe tín hiệu phù hợp hoặc đọc biến lựa chọn cũ | Đọc lại URL/state hiện tại |
| Back cùng URL không đổi view | Khóa kết quả chỉ chứa URL | Bao gồm state giao diện đã kiểm tra |
| Một lần Back thông báo hai lần | Mỗi listener tự vẽ toàn bộ | Gom vào reconcile có khóa kết quả |
| Back dường như không thoát được | Đang ghi lịch sử trong nhánh khôi phục | Loại quyền ghi khỏi handler khôi phục; không chặn nút gốc |
| Chỉ tải lần đầu bị trắng | Khởi tạo phụ thuộc popstate | Gọi boot đối chiếu rõ ràng |
| Thỉnh thoảng dữ liệu phần cũ xuất hiện | Kết quả bất đồng bộ về muộn | Ràng buộc commit với ảnh chụp hiện hành |
| Trở lại trang bị nhân đôi listener | Đăng ký lại không dọn bộ cũ | Quản lý ownership và teardown đối xứng |
| Dừng rồi liên kết không được tô lại | Bộ theo dõi đã bị gỡ đúng thiết kế | Không gọi đây là lỗi; nếu cần tiếp tục, thiết kế vòng mount mới |

Không “sửa” bằng cách phát `popstate` thủ công sau mọi lệnh rồi để nhiều nơi cùng render. Cách đó làm mờ nguồn thay đổi và khiến test nhầm sự kiện tổng hợp với hành vi nền tảng. Lệnh và sự kiện đều có thể gọi chung `reconcile()` trực tiếp.

## Bài thực hành

Mỗi bài dùng độc lập hợp đồng và mã lab ở mục 5, không cần hoàn thành bài trước. Nộp đầu ra nêu rõ bên dưới; không tạo điều hướng ngoài trang hoặc đổi quyền điều khiển Back.

### Bài 1 — Chỉ ra nguồn có thẩm quyền

Với URL `#forms` và state `{ app: "same-document-history-lab", version: 1, route: "dom", view: "compact" }`, hãy trả lời:

1. Phần nào được đánh dấu?
2. Cách trình bày nào được dùng?
3. Có lời gọi ghi lịch sử nào trong quá trình khôi phục không?
4. Vì sao không dùng `route` trong state để thay URL?

**Đầu ra:** bốn câu trả lời có lý do, kèm ảnh chụp chuẩn hóa `{ route, view }` và số lần ghi khi khôi phục.

### Bài 2 — Bắt lỗi khóa so sánh

Một bản sửa dùng `const key = location.href` để tránh render lặp. Hãy lập chuỗi ba entry khiến bản sửa sai mà không thay fragment giữa hai entry cuối. Nêu trường dữ liệu tối thiểu phải thêm vào khóa và một trường không nên thêm chỉ vì nó thay đổi theo thời gian.

**Đầu ra:** bảng ba entry gồm fragment/view, trạng thái trước và sau Back, khóa sai và khóa sửa; giải thích vì sao trường thời gian được loại khỏi khóa.

### Bài 3 — Theo dõi quyền ghi

Vẽ sơ đồ gọi hàm của mã mẫu. Tô riêng mọi đường có thể tới `pushState()`/`replaceState()`. Chứng minh bằng sơ đồ rằng `popstate`, `hashchange` và `pageshow` không đi tới các lời gọi đó. Sau đó giải thích vì sao thao tác submit có `preventDefault()` trong khi Back vẫn không bị chặn.

**Đầu ra:** sơ đồ có nhánh submit, ba nhánh tín hiệu và điểm render chung; đánh dấu chính xác hai lời gọi ghi, kèm giải thích phạm vi của `preventDefault()`.

### Bài 4 — Mở rộng có kiểm soát

Đề xuất thêm một chế độ `reading` vào phần trình bày, nhưng chưa cần mở rộng fragment. Liệt kê các nơi cần cập nhật: validator, tạo payload, điều khiển form, render, khóa kết quả và test. Trước khi viết mã, quyết định liệu chế độ đó có cần chia sẻ qua URL hay chỉ gắn với entry.

**Đầu ra:** bảng thay đổi cho sáu vị trí trên, quyết định nơi lưu view và tối thiểu ba ca thử có đầu vào/kết quả kỳ vọng, gồm cùng URL khác view và dữ liệu không được nhận diện.

Không thêm điều hướng ngoài trang, không nhận địa chỉ tùy ý và không thay hành vi nút Back để giữ người dùng trong lab.

### Bài 5 — Viết báo cáo trung thực

Giả sử bạn chỉ chạy kiểm thử mock và chưa mở trình duyệt thật. Viết ba dòng báo cáo phân biệt:

- Điều logic đã kiểm tra được.
- Điều mock không chứng minh được.
- Bước quan sát tiếp theo trên một tổ hợp trình duyệt/công nghệ hỗ trợ cụ thể.

**Đầu ra:** đúng ba dòng báo cáo theo ba nhóm trên; dòng cuối ghi một tổ hợp mục tiêu cụ thể để chạy tiếp, nhưng không nhận đã chạy nếu chưa thực hiện.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Fragment chọn `forms`; state lệch route bị bỏ qua nên dùng `normal`, tức `{ route: "forms", view: "normal" }`. Số lần ghi khi khôi phục bằng 0. Hợp đồng đã quy định URL quyết định phần nội dung, còn state chỉ bổ sung dữ liệu phù hợp; ghi ngược URL sẽ đổi lịch sử thay vì đọc lịch sử.

**Bài 2:** Một chuỗi làm lộ lỗi là:

| Entry | Fragment | View sau chuẩn hóa | Khóa sửa |
| --- | --- | --- | --- |
| A | `#dom` | normal | `dom\|normal` |
| B | `#events` | normal | `events\|normal` |
| C | `#events` | compact | `events\|compact` |

Trước Back đang ở C với summary gọn; sau Back tới B phải là đầy đủ. Khóa sai `location.href` có cùng giá trị ở B và C; khóa sửa phân biệt route và view đã chuẩn hóa. Timestamp ghi nhật ký không ảnh hưởng giao diện và sẽ làm mất ích lợi chống lặp nếu đưa vào khóa.

**Bài 3:** Sơ đồ quyền gọi hàm tối giản:

```text
submit → onCommand → kiểm tra → history.pushState hoặc history.replaceState
                           → chỉ khi ghi thành công: reconcile → đọc → render
popstate   → onPopState  → reconcile → đọc → render nếu khác
hashchange → onHashChange → reconcile → đọc → render nếu khác
pageshow   → onPageShow  → reconcile → đọc → render nếu khác
```

Chỉ nhánh submit hợp lệ có thể tới hai lời gọi ghi; không có đường từ `reconcile()` tới `onCommand()`. Các nhánh tín hiệu gọi `reconcile()`; hàm này chỉ đọc và sửa DOM. `preventDefault()` trong mẫu áp dụng riêng cho submit của form để tránh form thực hiện điều hướng mặc định; nó không can thiệp thao tác duyệt lịch sử của trình duyệt.

**Bài 4:** Một phương án giữ `reading` chỉ trong state, giống hai view hiện có; sao chép URL sang tab mới vẫn về `normal`. Đây là quyết định phạm vi, không phải hạn chế bắt buộc của History API.

| Vị trí | Thay đổi của phương án |
| --- | --- |
| Validator | Thêm `reading` vào tập `views`; vẫn kiểm tra app, version và route |
| Payload | Giữ hình dạng app/version/route/view; phiên bản 1 được mở rộng có chủ đích để bản mới đọc các giá trị cũ; bản cũ không hiểu reading thì fallback normal |
| Form | Thêm option có value reading và nhãn “Chế độ đọc” |
| Render | Dùng nhánh riêng cho reading trong cả summary và live status; không để nhánh “khác compact” coi nó là normal |
| Khóa kết quả | Giữ route/view; xác nhận events/normal và events/reading tạo hai khóa khác nhau |
| Test | Thêm ca đọc state, submit và khôi phục reading; không mở thêm fragment hoặc quyền ghi |

Ba ca tối thiểu: `#events` + state đúng, view reading → reading; hai entry `#events` normal/reading → quay lại normal khi khôi phục entry đầu; `#events` + version 999, view reading → normal và không ghi lịch sử. Có thể thêm null → normal để chắc giá trị mặc định cũ còn đúng. Mã render và kiểm thử phải thay cùng validator, vì chỉ nhận giá trị mới mà không trình bày nó sẽ tạo hợp đồng không nhất quán.

**Bài 5:** Ví dụ báo cáo ba dòng, không khẳng định nhiều hơn bằng chứng:

- Đã kiểm tra bằng mock: schema lạ dùng mặc định và hai lần reconcile cùng kết quả không cập nhật thông điệp lặp.
- Chưa xác nhận bằng mock: sự kiện Back thật, cuộn, bfcache hoặc lời đọc của screen reader.
- Tiếp theo dự kiến chạy chuỗi state-only bằng bàn phím trên Windows với Firefox + NVDA, ghi phiên bản thực tế và quan sát thông báo; bước này chưa được thực hiện.

Dòng đầu mô tả logic đã thử, dòng hai giới hạn bằng chứng, dòng ba nêu môi trường kiểm tra tiếp theo. Không thay dòng đầu bằng “Back đã hoạt động trên mọi trình duyệt”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lệnh `pushState()` thành công vẫn cần gọi đối chiếu trực tiếp, kể cả khi fragment đổi?
2. Khi nhận một `hashchange` đã xếp hàng từ trước, vì sao `event.newURL` hữu ích cho nhật ký nhưng không nên dùng làm lệnh phục hồi địa chỉ?
3. `history.length` có cho biết URL đích của Back hay số màn hình của riêng ứng dụng phía sau không? Vì sao?
4. `pageshow.persisted === true` cho biết điều gì về vòng đời, và có trao quyền tạo thêm entry không?
5. Dùng `textContent` cho fragment trong nhật ký giải quyết vấn đề nào, và có thay thế việc kiểm tra schema của state không?
6. Vì sao vùng `role="status"` và việc không chủ động gọi `.focus()` vẫn chưa đủ để kết luận lab đã đạt kiểm thử trợ năng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Các lệnh ghi classic History API không tự phát `popstate` hay `hashchange`. Vì thế lệnh cần tự gọi cùng đường đọc/render sau khi ghi thành công; nếu ghi thất bại thì không giả vờ đã tới trạng thái mới.
2. Sự kiện ghi nhận một lần thay đổi đã xảy ra; trạng thái hiện hành có thể đã tiến xa hơn khi listener chạy. Dùng dữ liệu ấy để log, còn đối chiếu đọc `location` và `history.state` hiện tại để tránh hiển thị hoặc điều hướng ngược tới kết quả cũ.
3. Không. Độ dài không cung cấp danh sách đích hoặc chỉ số nghiệp vụ của ứng dụng; lịch sử của tab có thể chứa tài liệu khác. Nút Back gốc được phép rời lab, còn nút “Về danh sách” nên mang liên kết nghiệp vụ rõ ràng nếu đó là ý định.
4. Với `pageshow`, giá trị true cho biết tài liệu đang được dùng lại sau trạng thái giữ lại tương ứng. Nó không phải lệnh ghi lịch sử; handler vẫn chỉ bật lại theo dõi và đối chiếu. Cần quan sát môi trường thật, không suy ra bfcache từ test tự truyền true.
5. Nó đưa chuỗi vào DOM như văn bản thay vì diễn giải thành HTML, tránh biến dữ liệu URL thành markup thực thi. Kiểm tra schema là việc khác: chọn dữ liệu ứng dụng được phép dùng. Cả hai cần thiết, và state không được dùng làm bằng chứng quyền truy cập.
6. ARIA mô tả ý nghĩa chứ không bảo đảm mọi thông điệp được phát đúng lúc trên mọi tổ hợp công nghệ hỗ trợ. Cần kiểm tra bàn phím, neo, cuộn, focus, phóng to và thông báo bằng trình duyệt/trình đọc màn hình thật; mock DOM chỉ kiểm tra được thuộc tính và số lần cập nhật.

</details>

## Checklist trước khi xuất bản

- [ ] Mở trực tiếp fragment rỗng và `#forms`: boot tạo đúng kết quả mà không cần chờ sự kiện lịch sử.
- [ ] Kiểm tra null, sai app/version/route, mảng và view lạ: dùng mặc định, không crash và không ghi lại entry.
- [ ] Thử hai entry cùng `#events` nhưng khác view: khôi phục đổi đúng tóm tắt và thuộc tính liên kết.
- [ ] Kiểm tra chỉ submit hợp lệ được tới push/replace; handler popstate/hashchange/pageshow không ghi hoặc điều hướng tiếp.
- [ ] Ghi nhận trên trình duyệt thật rằng Back/Forward không bị chặn, kể cả khi đích nằm ngoài tài liệu.
- [ ] Kiểm tra tín hiệu lặp cùng kết quả không cập nhật live status lần nữa; nhật ký vẫn có thể ghi tín hiệu để chẩn đoán.
- [ ] Thử nhánh ghi ném lỗi trong kiểm thử có kiểm soát: giữ giao diện cũ và không tăng bộ đếm thành công.
- [ ] Xác nhận giới hạn tám lần ghi, dừng/teardown đối xứng và không nhân đôi listener qua vòng đời dự kiến.
- [ ] Kiểm tra bàn phím, nhãn, focus nhìn thấy, neo thật, phóng to và thông điệp trên tổ hợp trình duyệt/công nghệ hỗ trợ mục tiêu.
- [ ] Xác nhận chỉ ba fragment cố định được nút sử dụng, pathname/query được giữ, không gọi mạng hoặc thêm redirect/entry chặn Back.
- [ ] Báo cáo rõ ca nào chạy mock, ca nào quan sát native, môi trường/phiên bản và phần cuộn/bfcache/trợ năng còn chưa xác nhận.

## 10. Tóm tắt mang theo

- **Lệnh mới được phép ghi; khôi phục chỉ đọc và render.**
- URL và state có vai trò được định nghĩa trước, luôn có fallback khi state không dùng được.
- `pushState`/`replaceState` thành công cần render chủ động; boot cũng cần đối chiếu chủ động.
- Một kết quả có thể nhận nhiều tín hiệu; một URL có thể đại diện nhiều view trong các entry khác nhau.
- Không đoán đích Back, không tạo lịch sử để chống Back và không chiếm focus/cuộn ngoài chính sách rõ ràng.
- Test logic, trình duyệt thật và trợ năng là ba lớp bằng chứng khác nhau.

Khi bộ đồng bộ chỉ có một đường đọc, một đường ghi có chủ đích và một hàm render lặp an toàn, việc hỗ trợ Back/Forward trở thành một hợp đồng có thể giải thích và kiểm thử, thay vì chuỗi phản ứng tình cờ giữa các listener.

## Tài liệu tham khảo

- [WHATWG HTML — The History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface): tra hợp đồng state, push/replace và các phương thức duyệt lịch sử cùng điều kiện ghi.
- [WHATWG HTML — Updating the document](https://html.spec.whatwg.org/multipage/browsing-the-web.html#updating-the-document): tra việc cập nhật tài liệu khi áp dụng bước lịch sử, popstate và tác vụ hashchange; không thay thế quan sát trình duyệt mục tiêu.
- [WHATWG HTML — The PageTransitionEvent interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface): tra thuộc tính persisted và ngữ nghĩa sự kiện vòng đời liên quan pageshow/pagehide.
- [WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): tra thông báo kết quả không cần lấy focus và ranh giới của thông điệp trạng thái.
- [WAI — Understanding On Input](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html): tra thay đổi ngữ cảnh có thể dự đoán và lý do tách lựa chọn trong form khỏi nút áp dụng.
