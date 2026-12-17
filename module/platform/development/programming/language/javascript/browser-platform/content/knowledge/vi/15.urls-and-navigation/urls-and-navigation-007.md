# Xây dựng bộ định tuyến phía trình duyệt và xử lý liên kết nội bộ

> **Trọng tâm bài học:** Xây dựng một router trong cùng tài liệu, giữ URL, view, lịch sử và tiêu điểm nhất quán bằng một registry hữu hạn. **Nguyên tắc cốt lõi:** chỉ tiếp quản liên kết sau khi chứng minh nó thuộc hợp đồng của router; mọi thao tác ngoài hợp đồng vẫn do trình duyệt xử lý, còn phục hồi chỉ đọc URL chứ không ghi lịch sử.

## Mục tiêu học tập

- Thiết kế bảng bốn tuyến cố định và xác định rõ chủ sở hữu của anchor, view, title.
- Viết cổng tiếp quản phân biệt click chính với modifier, target, download và URL khác document.
- Tách luồng ghi lịch sử của ý định mới khỏi luồng đồng bộ khi Back/Forward hoặc fragment thay đổi.
- Áp dụng chính sách focus, title và `aria-current` cho từng nguồn chuyển trạng thái.
- Kiểm chứng dedup, lỗi push và teardown bằng các số đếm quan sát được trong fixture.
- Lập ma trận kiểm thử trình duyệt, bàn phím và công nghệ hỗ trợ mà không đánh đồng chúng với mock.

Một người học đang xem danh sách bài, mở phần DOM, rồi dùng nút Quay lại. Nếu URL nói “Danh sách” nhưng màn hình vẫn hiện bài DOM, bộ định tuyến đã làm hỏng hành trình, dù không có lỗi cú pháp nào. Nếu mọi cú nhấp đều bị chặn, thao tác mở liên kết trong thẻ mới cũng mất đi. Nếu chỉ thay nội dung mà không định hướng lại tiêu điểm, người dùng bàn phím có thể tiếp tục đứng ở nơi vừa bị ẩn.

Bài này xây dựng một router nhỏ cho một tài liệu học ngoại tuyến. Ta dùng bốn fragment cố định, các liên kết HTML thật, nội dung đã có sẵn và một điểm đồng bộ từ URL. Mục tiêu là nhìn rõ hợp đồng giữa liên kết, lịch sử, giao diện và tiêu điểm trước khi dùng thư viện. Không có tải dữ liệu, tài khoản, gửi biểu mẫu hoặc yêu cầu mạng trong lab.

## 1. Kiến thức chuẩn bị và phạm vi

Bạn nên biết cách đọc thuộc tính của phần tử, lắng nghe sự kiện, tạo `URL`, dùng `Map` và phân biệt `pushState()` với việc thay `location`. Không cần framework hay công cụ dựng ứng dụng.

Phạm vi cố ý nhỏ: một document, bốn view có sẵn, fragment làm địa chỉ. Không có tham số động, lazy loading hoặc chuyển document. Những phần đó chỉ nên thêm sau khi các bất biến của bản nhỏ đã được kiểm tra.

## 2. Router là hợp đồng điều hướng, không phải chỉ một hàm render

Trong lab, router nhận các ý định như “đến danh sách” hoặc “trở về tổng quan”. Nó cần trả lời bốn câu hỏi:

| Câu hỏi | Nguồn quyết định trong lab | Điều không được suy ra |
| --- | --- | --- |
| Đây có phải liên kết của router? | Dấu `data-route`, URL cùng document và khóa có trong registry | Mọi thẻ `a` trong trang đều thuộc router |
| Màn hình nào phù hợp? | Fragment hiện tại và bảng tuyến cố định | Nhãn đang hiện trên nút hay state JavaScript cũ |
| Có ghi lịch sử không? | Một kích hoạt mới được tiếp quản | Mỗi lần render hoặc mỗi sự kiện phục hồi đều cần push |
| Focus sẽ ở đâu? | Chính sách kích hoạt mới và việc view cũ bị ẩn | Đổi title hoặc `aria-current` đã tự chuyển focus |

Bốn phần này có thể được triển khai bằng nhiều công cụ. Với một ứng dụng lớn, thư viện thường cung cấp cơ chế khớp tuyến, tải module và phục hồi. Tuy nhiên, việc giữ liên kết gốc, chọn điểm focus và không ghi lịch sử trong lúc phục hồi vẫn cần quyết định của bên làm ứng dụng.

Sơ đồ sau phân biệt hai nguồn thay đổi. Nhánh “để native” nghĩa là router không hủy sự kiện, không hứa rằng mọi nền tảng đều mở cùng loại thẻ/cửa sổ.

```mermaid
flowchart TD
  A["Kích hoạt liên kết"] --> B{"Click chính, có thể hủy và chưa bị hủy?"}
  B -->|Không| N["Giữ hành vi liên kết gốc"]
  B -->|Có| C{"Anchor trong vùng sở hữu và có data-route?"}
  C -->|Không| N
  C -->|Có| D{"Không modifier; target và metadata nằm trong hợp đồng?"}
  D -->|Không| N
  D -->|Có| E{"Cùng document; href khớp khóa registry?"}
  E -->|Không| N
  E -->|Có| F{"Khác URL hiện tại?"}
  F -->|Có| G["Thử pushState"]
  G --> H{"Ghi thành công?"}
  H -->|Không| N
  H -->|Có| I["Hủy hành vi mặc định"]
  F -->|Không| I
  I --> J["Đọc URL và đồng bộ bắt buộc; yêu cầu focus heading"]
  R["popstate hoặc hashchange"] --> S{"Href đã được áp dụng?"}
  S -->|Có| T["Bỏ lượt áp dụng trùng; không push"]
  S -->|Không| U["Đọc URL; không push; chỉ dời focus nếu sắp bị ẩn"]
  P["pageshow"] --> U
  J --> V["Cập nhật view, title và aria-current"]
  U --> V
  V --> W{"Fragment thuộc registry?"}
  W -->|Có| X["Hiện view đích và áp dụng chính sách focus"]
  W -->|Không| Y["Hiện toàn bộ nội dung; bỏ dấu hiện tại"]
```

Sơ đồ lược bỏ nhánh thử cuộn tới ID ngoài registry của `hashchange`; nhánh ấy được giải thích ở mục 4.2 và không ghi lịch sử. `pageshow` đọc lại có chủ đích nên đi vòng qua cổng dedup. Đây là mô hình quyết định của lab, không phải sơ đồ thứ tự event native.

### 2.1. Bảng tuyến phải hữu hạn và có chủ sở hữu

Registry của lab chỉ có:

| Fragment | Khóa | Nội dung | Tiêu đề document sau đồng bộ |
| --- | --- | --- | --- |
| Không có fragment hoặc `#overview` | `overview` | Tổng quan | Tổng quan · Sổ học ngoại tuyến |
| `#lessons` | `lessons` | Danh sách | Danh sách bài · Sổ học ngoại tuyến |
| `#dom` | `dom` | Bài DOM | Đọc cây DOM · Sổ học ngoại tuyến |
| `#about` | `about` | Giới thiệu | Giới thiệu · Sổ học ngoại tuyến |

Khóa là chuỗi do tác giả công bố, không phải selector tùy ý. Ta không biến fragment thành tên hàm, đường dẫn tệp hoặc chuỗi HTML. Nhờ đó, người học có thể đối chiếu đủ mọi tuyến bằng một bảng ngắn.

Fragment khác bốn khóa không bị âm thầm coi là Tổng quan. Router chuyển sang chế độ hiện toàn bộ nội dung và bỏ đánh dấu vị trí hiện tại. Đây là đường lui của tài liệu, không phải phản hồi HTTP 404 và không phải bộ khớp mọi fragment của website.

### 2.2. Cùng origin chưa đủ để gọi là cùng document

Hai URL có thể cùng origin nhưng khác đường dẫn hoặc query. Lab chỉ nhận một địa chỉ nếu bản tuần tự hóa của hai URL giống nhau sau khi bỏ fragment. Điều này cũng giữ việc so sánh chặt với tệp đang mở, thay vì chỉ so hostname.

```js
function withoutFragment(url) {
  const copy = new URL(url.href);
  copy.hash = "";
  return copy.href;
}
```

Hàm trên tạo bản sao; nó không sửa đối tượng của bên gọi. Trong demo đầy đủ, constructor được lấy từ Window của lab. `URL` giúp phân tích địa chỉ; việc được phép tiếp quản vẫn do registry và hợp đồng của ứng dụng quyết định. [WHATWG URL](https://url.spec.whatwg.org/#api)

## 3. Bắt đầu từ liên kết HTML thật

Dùng một liên kết có `href` khi hành động là đến một vị trí khác. Dùng nút khi hành động là dừng router hoặc thay một tùy chọn tại chỗ. Đừng biến một `div` có handler click thành liên kết rồi tự dựng lại mọi hành vi bàn phím.

```html
<nav aria-label="Các phần của sổ học">
  <ul>
    <li><a href="#overview" data-route="overview">Tổng quan</a></li>
    <li><a href="#lessons" data-route="lessons">Danh sách bài</a></li>
  </ul>
</nav>
```

Các section mang ID tương ứng vẫn tồn tại trong HTML nguồn. Nếu JavaScript không chạy, cả bốn phần vẫn nhìn thấy và liên kết fragment vẫn có ý nghĩa. Đây là lý do demo không ẩn view ngay trong HTML bằng một class phụ thuộc script.

Không gắn `role="menu"` cho danh sách điều hướng website này. Nó không triển khai tương tác menu kiểu ứng dụng. Một `nav` có tên và danh sách liên kết thể hiện cấu trúc phù hợp hơn. Trong một document nhiều view, lab dùng `aria-current="location"` để chỉ vị trí hiện tại; đây là thông tin định hướng, không làm thay việc hiện nội dung hoặc chuyển focus. [WAI: Menu Structure](https://www.w3.org/WAI/tutorials/menus/structure/)

### 3.1. Chỉ chặn thao tác sau khi biết mình xử lý được

Một click chỉ được router nhận khi tất cả điều kiện sau đúng:

1. Chưa bị handler trước hủy và sự kiện có thể hủy.
2. Là nút chính, không có Ctrl, Meta, Shift hoặc Alt.
3. Đường sự kiện có một anchor mang `data-route` nằm trong vùng router sở hữu.
4. Không có yêu cầu tải xuống, theo dõi liên kết hoặc chú thích ngoài hợp đồng demo.
5. Đích hiệu lực là chính browsing context hiện tại, không phải thẻ/cửa sổ khác.
6. URL chỉ khác document hiện tại ở fragment.
7. Fragment hợp lệ và trùng với khóa `data-route` của anchor.

Đây là cổng của lab, không phải công thức đầy đủ cho mọi loại liên kết trên nền tảng. Một ứng dụng dùng thêm thuộc tính có ngữ nghĩa điều hướng khác phải mở rộng chính sách hoặc để trình duyệt xử lý chúng.

Trình duyệt vốn xử lý `target`, `download` và hành vi theo liên kết. Router tiếp quản quá rộng sẽ nhận trách nhiệm mà nó chưa thực hiện. Demo vì vậy thận trọng bỏ qua anchor có `rel` không rỗng, `ping` hoặc `attributionsrc`; nó cũng đọc `base[target]` nếu có. HTML mẫu không có base, nhưng cổng không giả định rằng target hiệu lực luôn nằm trực tiếp trên anchor. [WHATWG HTML: Links](https://html.spec.whatwg.org/multipage/links.html#following-hyperlinks)

### 3.2. Không cần một handler keydown để giả làm click

Enter trên liên kết gốc có thể đi qua đường kích hoạt click của trình duyệt. Lab không tự xử lý Enter, Space, Tab hoặc các tổ hợp mở thẻ mới. Nó không dùng `isTrusted` như một cổng phân quyền.

Một sự kiện tổng hợp trong bài kiểm tra chỉ chứng minh điều kiện trong handler. Nó không chứng minh chuột giữa đã mở thẻ mới hay trình đọc màn hình đã kích hoạt liên kết như mong muốn. Hai loại kết luận phải được ghi riêng.

## 4. Tách ghi lịch sử khỏi đồng bộ giao diện

Lab có hai đường vào chung một hàm đồng bộ:

- **Ý định mới qua liên kết được nhận:** nếu khác URL hiện tại, thử `history.pushState()`; sau đó tự gọi đồng bộ.
- **URL đã đổi do trình duyệt:** đọc URL từ `popstate`, `hashchange` hoặc `pageshow`; không push thêm entry.

`pushState()` không tải nội dung cho ta. Demo đã có sẵn các view nên chỉ cần chọn phần phù hợp. Việc gọi nó cũng không thay thế bước cập nhật title, điều hướng hay focus. [WHATWG HTML: History](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface)

### 4.1. URL là nguồn phục hồi, history.state chỉ là dấu chẩn đoán

Ta có thể lưu một object nhỏ như `{ lab: "mini-router", version: 1, route: "dom" }` vào entry mới. Nhưng khi Quay lại, demo không tin rằng `event.state` luôn có object ấy. Entry có thể được tạo bởi điều hướng fragment gốc hoặc đã tồn tại trước khi router chạy.

Cách đơn giản là luôn phân tích URL hiện tại, rồi dùng cùng registry. Nhờ đó, mở tệp trực tiếp ở `#dom` và quay về `#dom` đều chọn cùng view.

Không có lệnh `replaceState()` ở lúc khởi tạo trong lab này. URL đã đủ để chọn view; không cần ghi lại entry ban đầu chỉ để “đánh dấu đã vào SPA”.

### 4.2. Một lượt phục hồi có thể đi qua hơn một tín hiệu

Trong hành trình có fragment, hãy chuẩn bị cho việc các tín hiệu lịch sử/fragment cùng làm UI cần đồng bộ. Không thiết kế theo giả định “mỗi lần Back chắc chắn chỉ gọi một listener”.

Demo nhớ `lastHref` đã áp dụng. Nếu callback thứ hai đọc đúng URL đó, nó không render/focus lần nữa. Cờ `force` chỉ dùng khi tác giả chủ động muốn đọc lại trạng thái, chẳng hạn `pageshow` hoặc kích hoạt lại tuyến hiện tại.

Riêng việc thử cuộn tới một ID ngoài registry được đặt trong nhánh `hashchange`, sau đồng bộ và ngoài cổng dedup. Vì vậy, một `popstate` đã đọc cùng URL không làm mất bước thử cuộn này. Nó chỉ thử ID có thật trong vùng sở hữu, không lấy fragment làm selector và không tự chuyển focus.

Điểm quan trọng là hàm phục hồi **không ghi lịch sử**. Nếu callback thứ hai bị gọi, nó không thể tự tạo một entry mới và làm nút Quay lại chạy vòng.

## 5. Đặt chính sách focus và title trước khi viết demo

Một màn hình mới có thể có title đúng nhưng người dùng vẫn không biết đang ở đâu. Lab công bố chính sách sau:

| Nguồn chuyển trạng thái | Chính sách focus |
| --- | --- |
| Khởi tạo từ URL | Không giành focus, trừ khi cần rời một view sắp bị ẩn |
| Click/Enter vào liên kết được router nhận | Focus heading của view đích, kể cả khi chọn lại cùng tuyến |
| Back/Forward hoặc hashchange | Giữ focus nếu vị trí đó còn nhìn thấy |
| Phục hồi làm view chứa focus bị ẩn | Focus heading view đích để tránh bỏ người dùng trong vùng bị ẩn |
| Fragment ngoài registry | Hiện mọi view; không chuyển focus |
| Dừng router | Hiện mọi view; không giành focus |

Heading có `tabindex="-1"` để làm đích `focus()` có chủ đích, không để chen thêm vào thứ tự Tab thông thường. Không có `tabindex` dương và không có bẫy Tab. [WHATWG HTML: Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus)

Đây là chính sách của lab, không phải yêu cầu mọi router phải dời focus theo đúng một cách. Khi ứng dụng có form chưa lưu, modal đang mở hoặc phục hồi cuộn phức tạp, cần một hợp đồng khác và kiểm thử bằng hành trình thật. Đường focus phải giữ được ý nghĩa và khả năng thao tác. [WAI: Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)

Title được lấy từ registry, không lấy nguyên fragment. Một title diễn đạt nội dung giúp phân biệt vị trí khi chuyển view; tuy vậy thay title không tự chứng minh người dùng công nghệ hỗ trợ đã được thông báo. [WAI: Page Titled](https://www.w3.org/WAI/WCAG22/Understanding/page-titled.html)

## 6. Ví dụ hoàn chỉnh: sổ học bốn view chạy ngoại tuyến

Lưu toàn bộ khối sau thành `mini-router.html`, rồi mở bằng trình duyệt. Các địa chỉ đều là fragment của chính tệp. Không phải cài thư viện, chạy server hay gửi request. Thử trên một thẻ riêng vì các lần chuyển view có thể thêm entry vào lịch sử của thẻ đó.

**Dữ kiện của lab:**

- Bốn route cố định là `overview`, `lessons`, `dom` và `about`.
- Không có dữ liệu từ người khác hoặc mã HTML động.
- View DOM có ô ghi chú để quan sát việc ẩn/hiện giữ nguyên node và giá trị nhập.
- Một liên kết trong phần Giới thiệu có `target="_blank"` để người học tự kiểm tra đường không bị tiếp quản.
- Nút dừng tháo listener và hiện lại toàn bộ nội dung. Nó không xóa hoặc viết lại lịch sử trình duyệt.

**Sản phẩm đầu ra và điều kiện nghiệm thu:** một tệp HTML tự chứa có nav, bốn section, ô ghi chú và nút dừng. Mở trực tiếp `#dom` phải chọn DOM; kích hoạt một liên kết được nhận phải đồng bộ URL/view/title/dấu hiện tại; Quay lại chỉ phục hồi, không tạo entry bởi router. Tắt script hoặc dừng router phải vẫn đọc được nội dung. Các điều kiện này là đích kiểm thử, không phải kết quả native đã quan sát.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sổ học ngoại tuyến</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172238;
      background: #fff;
    }
    nav ul {
      display: flex;
      flex-wrap: wrap;
      gap: .7rem 1.3rem;
      padding-left: 1.2rem;
    }
    a { color: #064e9b; }
    a[aria-current="location"] {
      font-weight: 750;
      text-decoration-thickness: .2em;
    }
    :focus-visible, h2:focus {
      outline: .2rem solid #8b3600;
      outline-offset: .2rem;
    }
    section {
      border: 1px solid #aab5c5;
      border-radius: .5rem;
      padding: 1rem;
      margin: 1rem 0;
    }
    [hidden] { display: none !important; }
    label { display: block; }
    input { font: inherit; max-width: 100%; }
    button { font: inherit; padding: .4rem .7rem; }
    #route-report { overflow-wrap: anywhere; }
    .note { color: #37445b; }
  </style>
</head>
<body>
  <h1>Sổ học ngoại tuyến</h1>
  <p class="note">
    Bốn phần ở trong cùng một tài liệu. Dùng liên kết hoặc nút
    Quay lại/Tiến tới của trình duyệt.
  </p>

  <div id="router-app">
    <nav aria-label="Các phần của sổ học">
      <ul>
        <li><a href="#overview" data-route="overview">Tổng quan</a></li>
        <li><a href="#lessons" data-route="lessons">Danh sách bài</a></li>
        <li><a href="#dom" data-route="dom">Đọc cây DOM</a></li>
        <li><a href="#about" data-route="about">Giới thiệu</a></li>
      </ul>
    </nav>

    <main>
      <section id="overview" data-route-view>
        <h2 tabindex="-1">Tổng quan</h2>
        <p>Một sổ học nhỏ gồm các nội dung đã có sẵn trong tệp.</p>
        <p>
          <a href="#lessons" data-route="lessons">Mở danh sách bài</a>
        </p>
      </section>

      <section id="lessons" data-route-view>
        <h2 tabindex="-1">Danh sách bài</h2>
        <ul>
          <li><a href="#dom" data-route="dom">Đọc cây DOM</a></li>
        </ul>
        <p>Danh sách này là dữ liệu tĩnh của lab, không được tải từ API.</p>
      </section>

      <section id="dom" data-route-view>
        <h2 tabindex="-1">Đọc cây DOM</h2>
        <p>
          Phân biệt phần tử, thuộc tính và node văn bản khi đọc một cây DOM.
        </p>
        <label for="study-note">Ghi chú thử, chỉ giữ trong trang hiện tại</label>
        <input id="study-note" maxlength="80" autocomplete="off">
        <p>
          <a href="#lessons" data-route="lessons">Về danh sách bài</a>
        </p>
      </section>

      <section id="about" data-route-view>
        <h2 tabindex="-1">Giới thiệu</h2>
        <p>Lab không lưu dữ liệu và không thực hiện yêu cầu mạng.</p>
        <p>
          <a href="#dom" data-route="dom" target="_blank"
             rel="noopener">Mở phần DOM trong thẻ khác</a>
        </p>
      </section>
    </main>

    <p id="router-message" role="status"></p>
    <p id="route-report">
      Chưa tăng cường bằng JavaScript: toàn bộ nội dung đang hiện.
    </p>
    <p>
      <button id="stop-router" type="button" hidden>
        Dừng router và hiện toàn bộ nội dung
      </button>
    </p>
  </div>

  <script>
  "use strict";

  function mountRouter(doc, win) {
    const root = doc.getElementById("router-app");
    const report = doc.getElementById("route-report");
    const message = doc.getElementById("router-message");
    const stopButton = doc.getElementById("stop-router");
    const originalTitle = doc.title;

    if (!root || !report || !message || !stopButton) {
      return null;
    }

    if (typeof win.URL !== "function" ||
        typeof win.history?.pushState !== "function") {
      report.textContent =
        "Không tăng cường router: liên kết fragment gốc vẫn được dùng.";
      return null;
    }

    const definitions = [
      ["overview", "Tổng quan"],
      ["lessons", "Danh sách bài"],
      ["dom", "Đọc cây DOM"],
      ["about", "Giới thiệu"]
    ];

    const routes = new Map();
    for (const [key, title] of definitions) {
      const view = doc.getElementById(key);
      const heading = view && view.querySelector("h2");
      if (!view || !root.contains(view) || !heading) {
        report.textContent =
          "Cấu trúc lab không đủ: giữ nguyên toàn bộ nội dung.";
        return null;
      }
      routes.set(key, Object.freeze({ key, title, view, heading }));
    }

    const navLinks = Array.from(
      root.querySelectorAll("nav a[data-route]")
    );

    let alive = true;
    let lastHref = null;
    let appliedCount = 0;

    function readURL(value, base) {
      try {
        return new win.URL(value, base);
      } catch {
        return null;
      }
    }

    function documentPart(url) {
      const copy = new win.URL(url.href);
      copy.hash = "";
      return copy.href;
    }

    function routeFor(url) {
      const key = url.hash === "" ? "overview" : url.hash.slice(1);
      return routes.get(key) || null;
    }

    function setCurrent(route) {
      for (const link of navLinks) {
        if (route && link.getAttribute("data-route") === route.key) {
          link.setAttribute("aria-current", "location");
        } else {
          link.removeAttribute("aria-current");
        }
      }
    }

    function syncFromURL(options = {}) {
      if (!alive) return;
      const url = readURL(win.location.href);
      if (!url) return;
      if (!options.force && url.href === lastHref) return;

      const route = routeFor(url);
      const activeBefore = doc.activeElement;
      const willHideActive = route && Array.from(routes.values()).some(
        item => item !== route && item.view.contains(activeBefore)
      );

      for (const item of routes.values()) {
        item.view.hidden = route ? item !== route : false;
      }
      setCurrent(route);
      doc.title = route
        ? route.title + " · Sổ học ngoại tuyến"
        : "Toàn bộ nội dung · Sổ học ngoại tuyến";

      lastHref = url.href;
      appliedCount += 1;
      message.textContent = "";

      if (route && (options.focus || willHideActive)) {
        route.heading.focus();
        if (doc.activeElement !== route.heading) {
          message.textContent =
            "Đã đổi phần nhưng chưa đưa được tiêu điểm tới tiêu đề.";
        }
      }

      report.textContent = route
        ? "Đã đồng bộ view " + route.key +
          ". Số lượt áp dụng: " + appliedCount + "."
        : "Fragment ngoài registry: đã hiện toàn bộ nội dung. " +
          "Router không tạo thêm lịch sử.";

    }

    function eligibleLink(event) {
      if (!alive || event.defaultPrevented || !event.cancelable) return null;
      if (event.button !== 0 ||
          event.metaKey || event.ctrlKey ||
          event.shiftKey || event.altKey) return null;

      const path = event.composedPath();
      const link = path.find(node =>
        node instanceof win.HTMLAnchorElement &&
        node.hasAttribute("data-route") &&
        root.contains(node)
      );
      if (!link || !link.hasAttribute("href")) return null;

      if (link.hasAttribute("download") ||
          link.hasAttribute("ping") ||
          link.hasAttribute("attributionsrc") ||
          (link.getAttribute("rel") || "").trim() !== "") return null;

      const baseElement = doc.querySelector("base[target]");
      const target = link.getAttribute("target") ??
        (baseElement && baseElement.getAttribute("target")) ?? "";
      if (target !== "" && target.toLowerCase() !== "_self") return null;

      const current = readURL(win.location.href);
      const candidate = readURL(link.getAttribute("href"), doc.baseURI);
      if (!current || !candidate ||
          documentPart(current) !== documentPart(candidate)) return null;

      const route = routeFor(candidate);
      if (!route ||
          link.getAttribute("data-route") !== route.key) return null;
      return { candidate, current };
    }

    function onClick(event) {
      const match = eligibleLink(event);
      if (!match) return;

      if (match.candidate.href !== match.current.href) {
        try {
          win.history.pushState(
            { lab: "mini-router", version: 1,
              route: routeFor(match.candidate).key },
            "",
            match.candidate.href
          );
        } catch {
          // Chưa hủy click: để liên kết fragment gốc xử lý.
          return;
        }
      }

      event.preventDefault();
      // pushState không tự gọi render của ứng dụng.
      syncFromURL({ force: true, focus: true });
    }

    function onRestore() {
      syncFromURL();
    }

    function onHashChange() {
      syncFromURL();
      // Tách cuộn khỏi dedup: popstate có thể đã đồng bộ cùng URL.
      const url = readURL(win.location.href);
      if (!alive || !url || routeFor(url) || url.hash === "") return;
      let id;
      try {
        id = decodeURIComponent(url.hash.slice(1));
      } catch {
        return;
      }
      const target = doc.getElementById(id);
      if (target && root.contains(target)) target.scrollIntoView();
    }

    function onPageShow() {
      syncFromURL({ force: true });
    }

    function destroy() {
      if (!alive) return;
      alive = false;
      root.removeEventListener("click", onClick);
      win.removeEventListener("popstate", onRestore);
      win.removeEventListener("hashchange", onHashChange);
      win.removeEventListener("pageshow", onPageShow);
      stopButton.removeEventListener("click", destroy);
      for (const route of routes.values()) route.view.hidden = false;
      setCurrent(null);
      doc.title = originalTitle;
      message.textContent = "";
      report.textContent =
        "Router đã dừng; toàn bộ nội dung hiện và liên kết gốc tiếp tục dùng được.";
      stopButton.disabled = true;
    }

    root.addEventListener("click", onClick);
    win.addEventListener("popstate", onRestore);
    win.addEventListener("hashchange", onHashChange);
    win.addEventListener("pageshow", onPageShow);
    stopButton.addEventListener("click", destroy);
    stopButton.hidden = false;
    syncFromURL({ force: true });

    return Object.freeze({ destroy });
  }

  mountRouter(document, window);
  </script>
</body>
</html>
```

### 6.1. Một hành trình đối chiếu cụ thể

1. Mở tệp không có fragment. Tổng quan hiện, title có chữ Tổng quan và menu đánh dấu Tổng quan. Khởi tạo không chủ động focus heading.
2. Kích hoạt Danh sách bài bằng Enter. URL thành `#lessons`, view Danh sách hiện và heading nhận focus.
3. Kích hoạt Đọc cây DOM. Gõ “đọc chậm từng node” vào ô ghi chú.
4. Kích hoạt Về danh sách bài. Giá trị input không bị xóa vì node chỉ bị ẩn, không bị dựng lại.
5. Dùng Quay lại của trình duyệt để về DOM. Không có lệnh push từ đường phục hồi. Nếu focus đang ở menu vẫn nhìn thấy, lab giữ vị trí ấy; nếu nó nằm trong một view sắp bị ẩn, lab đưa về heading đích.
6. Kích hoạt lại liên kết đang trỏ đúng URL hiện tại. Không thêm entry bằng code router; heading vẫn được chọn làm điểm tiếp tục.
7. Mở Giới thiệu và dùng liên kết thẻ khác. Router không gọi `preventDefault()` cho liên kết ấy.
8. Dừng router. Các view hiện đồng thời; chọn fragment tiếp tục là hành vi liên kết gốc.

Những bước trên là **kỳ vọng kiểm thử**, không phải báo cáo rằng bài đã được chạy bằng bàn phím hay trình đọc màn hình thật.

### 6.2. Vì sao giữ nguyên các node view?

Lab không có dữ liệu tải muộn nên ẩn/hiện là đủ. Cách này giúp quan sát ghi chú còn nguyên sau một lượt đi-về. Nó cũng tránh đưa việc khôi phục form vào cùng bài.

Đổi lại, giữ node nghĩa là giữ cả state và listener của component bên trong. Trong ứng dụng thực, ẩn một vùng không tự hủy timer, worker hay request của vùng đó. Một router có lazy view cần hợp đồng mount/unmount riêng; không nên coi `hidden` là tín hiệu giải phóng tài nguyên.

### 6.3. Vì sao ghi lịch sử trước khi hủy click?

`pushState()` có thể không thực hiện được. Lab chưa hủy click ở thời điểm gọi nó nên nhánh thất bại có thể để anchor fragment gốc tiếp tục. Router không báo thành công rồi giữ URL cũ.

Sau khi ghi thành công, ta hủy hành vi liên kết mặc định và gọi đồng bộ ngay. Nếu không hủy, một lần kích hoạt có thể vừa đi đường router vừa đi đường gốc. Nếu chỉ hủy mà quên đồng bộ, URL và màn hình tách nhau. `preventDefault()` chỉ hủy hành động mặc định khi sự kiện cho phép; nó không tự render hoặc ngăn mọi listener khác. [WHATWG DOM: preventDefault](https://dom.spec.whatwg.org/#dom-event-preventdefault)

### 6.4. Vì sao không dùng document-wide click interception?

Vùng `router-app` là ranh giới sở hữu. Một liên kết ngoài vùng, một anchor không đánh dấu hoặc một URL khác document không được nhận. Quyết định này làm lab dễ kiểm tra: thành phần khác không bị router “giúp” ngoài ý muốn.

Trong ứng dụng có Shadow DOM, việc lấy anchor bằng `composedPath()` cũng không đồng nghĩa router có quyền điều khiển mọi anchor nó quan sát được. Demo còn đòi anchor thuộc vùng sở hữu và có dấu rõ ràng. Thành phần đóng gói có thể công bố sự kiện điều hướng có nghĩa thay vì cho trang đoán cấu trúc bên trong.

### 6.5. Những nhánh đường lui có chủ đích

| Nhánh | Kết quả của lab | Điều chưa được hứa |
| --- | --- | --- |
| Không có API cần cho tăng cường | Không ẩn view, giữ liên kết gốc | Một router thay thế với đầy đủ chức năng |
| Registry thiếu heading/view | Không mount router | Tự suy cấu trúc từ tên bất kỳ |
| pushState ném lỗi | Không hủy click | Đã ghi entry hoặc đã đi đến nơi |
| Fragment không thuộc registry | Hiện toàn bộ nội dung, không push | HTTP 404 hoặc một route mới |
| Focus không tới heading | Nội dung vẫn đúng, báo giới hạn tại status | Trình đọc màn hình đã thông báo |
| Hai tín hiệu đọc cùng href | Không áp dụng lần hai ở đường thường | Mọi event luôn chỉ có một listener |
| Dừng hai lần | Lần sau không làm gì thêm | Lịch sử cũ bị xóa |
| pageshow | Đọc lại URL mà không push | Đã kiểm thử toàn bộ tình huống bfcache |

## 7. Ranh giới cần mở rộng khi sang ứng dụng thật

### 7.1. Hash router và path router có yêu cầu triển khai khác nhau

Lab dùng fragment để tệp đơn tự chứa có liên kết thật. Một ứng dụng dùng các đường dẫn như `/courses/dom` phải thống nhất với server về mở trực tiếp, refresh, đường cơ sở và trang không tìm thấy. `pushState()` không tự cấu hình server trả ứng dụng cho deep link.

Không lấy demo này, đổi mỗi fragment thành pathname rồi kết luận refresh đã được xử lý. Hãy viết ca “dán URL vào thẻ mới” và “refresh tại route con” riêng cho môi trường triển khai đó.

### 7.2. Router không tự giải quyết dữ liệu tải chậm

Nếu view cần request, xác định ai giữ quyền công bố kết quả sau mỗi ý định mới. Hủy tác vụ cũ và kiểm tra danh tính lượt trước khi ghi UI là hai trách nhiệm khác nhau.

Trong bài này không có tác vụ chờ nên không cần thêm Promise hoặc loading giả. Khi mở rộng, thử ca kết quả cũ đến sau route mới bằng một fixture hữu hạn. Đừng làm lỗi route mới bị ghi đè chỉ vì callback cũ đã chạy đến `finally`.

### 7.3. Scroll và focus không phải một biến

Demo không đặt `history.scrollRestoration = "manual"` và không tuyên bố phục hồi chính xác mọi vị trí cuộn. Nó chỉ chọn điểm focus cho kích hoạt được nhận; trình duyệt vẫn có phần việc lịch sử/fragment của nó.

Khi tài liệu dài hoặc người dùng mong quay về đúng vị trí, cần lưu/chọn chính sách cuộn rồi kiểm tra trên các trình duyệt mục tiêu. `focus()` có thể gây cuộn; `scrollIntoView()` không tự chứng minh focus hoặc vị trí đọc của công nghệ hỗ trợ đã thay đổi.

### 7.4. Một router không nên tự ngăn người dùng rời trang

Đừng thêm push trong `popstate` để giữ người dùng ở một view. Nếu có dữ liệu chưa lưu, hãy thiết kế luồng xác nhận phù hợp, phân biệt điều hướng trong ứng dụng với rời document và tôn trọng lựa chọn của họ.

Lab không có dữ liệu quan trọng và không thêm xác nhận rời trang. Ô ghi chú chỉ là dữ liệu thử trong node; refresh có thể làm mất nó.

### 7.5. Nhiều router cần phân vùng và hợp đồng phối hợp

Demo giả định độc quyền quản lý bốn section, các dấu `aria-current` trong nav của nó và title document. Hai instance cùng sửa title hoặc cùng nhận một anchor là xung đột sở hữu.

Nếu cần router lồng, hãy chia route prefix, phạm vi event và ai được commit lịch sử. Không giải quyết bằng cách cho mọi tầng gọi `stopPropagation()` rồi hy vọng thứ tự listener đúng mãi.

## 8. Kiểm thử: tách logic được chứng minh và hành vi cần quan sát

### 8.1. Kiểm tra tĩnh và fixture có kiểm soát

Có thể kiểm tra không cần điều hướng thật:

- Mỗi khóa registry có đúng một view và heading tương ứng.
- ID là duy nhất; nhãn ô ghi chú trỏ tới input tồn tại.
- Điều kiện modifier, target, download, metadata và same-document trả đúng quyết định.
- Một cặp event đọc cùng href không tăng số lần áp dụng.
- Đường restore không gọi pushState.
- Lỗi push không gọi preventDefault.
- Dừng tháo mọi listener do instance đăng ký và gọi lại không gây tác dụng phụ.
- Focus chỉ được yêu cầu theo bảng chính sách, không theo mọi render.

Nếu fixture `focus()` chỉ gán một biến, kết quả PASS chỉ cho thấy router gọi đúng đích trong mô hình đó. Nếu fixture `pushState()` chỉ đổi một chuỗi, nó không chứng minh lịch sử trình duyệt hoặc nút Back thật.

### 8.2. Ma trận chạy trên trình duyệt thật

Dùng một bản sao mới và ghi tên/version trình duyệt, hệ điều hành, URL lúc bắt đầu. Không chạy toàn bộ trong tab đang dùng cho việc quan trọng.

| Ca | Thao tác | Kỳ vọng cần quan sát |
| --- | --- | --- |
| 1 | Mở trực tiếp `#dom` | View DOM và title đúng; không tự focus nếu không cần |
| 2 | Tab đến link rồi Enter | Một lần đổi URL, heading đích có dấu focus |
| 3 | Ctrl/Meta-click link | Router không chặn lựa chọn thẻ mới |
| 4 | Chuột giữa hoặc Shift-click | Hành vi gốc được giữ; đối chiếu nền tảng đang dùng |
| 5 | Link có target khác _self | Tab hiện tại không bị router ép đổi view |
| 6 | Thêm download trên bản sao link | Cổng không tiếp quản, không đánh giá từ hàm click giả |
| 7 | Click cùng URL hiện tại | Không tạo thêm entry bằng code router; focus heading |
| 8 | Đi Tổng quan → Danh sách → DOM → Back | URL, view, title và dấu hiện tại cùng khớp |
| 9 | Forward sau Back | Không có entry “tự mọc” từ restore |
| 10 | Đổi sang fragment ngoài registry | Hiện toàn bộ nội dung; không giả gọi đây là HTTP 404 |
| 11 | Gõ ghi chú rồi đi-về | Node/input vẫn giữ dữ liệu trong document |
| 12 | Dừng router rồi dùng các link | Toàn bộ nội dung còn dùng được, không còn interception |
| 13 | Tắt JavaScript và mở lại | Các phần vẫn đọc được, anchor fragment vẫn có đích |
| 14 | Quay lại trang sau rời đi trong môi trường thử | Ghi riêng pageshow/bfcache đã quan sát; không suy từ fixture |
| 15 | Kiểm tra với AT mục tiêu | Tên nav, link hiện tại, heading và đường Tab có nghĩa |

Không dùng số lần handler chạy để suy ra số entry native tuyệt đối. Lịch sử của tab có thể chứa entry trước lab. Quan sát chuỗi URL khi Back/Forward và phạm vi các lần ghi của router đáng tin hơn việc yêu cầu `history.length` bằng một hằng số.

### 8.3. Một bản ghi lỗi có ích

Thay vì “Back bị lỗi”, ghi:

- Trạng thái đầu: mở `#overview`, chưa dừng router.
- Chuỗi thao tác: Danh sách → DOM → Back.
- URL quan sát: `#lessons`.
- UI sai: DOM vẫn hiện; Danh sách còn hidden.
- Focus quan sát: ghi riêng phần tử đang active và dấu focus nhìn thấy.
- Môi trường: phiên bản trình duyệt/hệ điều hành; AT nếu có dùng.
- Kỳ vọng: áp dụng URL hiện tại, không push thêm entry.

Bản ghi như vậy giúp tìm đúng ranh giới restore/render, thay vì sửa link bằng cách chặn nhiều sự kiện hơn.

## Lỗi thường gặp và cách sửa

| Lỗi hoặc giả định | Hệ quả trong hành trình | Cách sửa theo hợp đồng lab |
| --- | --- | --- |
| Chặn mọi click document | Link ngoài router bị mất hành vi gốc | Chia vùng sở hữu và đòi dấu data-route |
| preventDefault ngay đầu handler | Đường lỗi không còn anchor gốc để dựa vào | Kiểm tra đủ và chỉ hủy sau nhánh commit phù hợp |
| Dùng div cho điều hướng | Phải tự dựng lại semantics/kích hoạt bàn phím | Giữ a có href thật |
| Bỏ qua modifier, button, target | Mở thẻ mới hoặc chuột giữa bị can thiệp | Cổng thận trọng, thử thao tác thật |
| Chỉ so origin | URL khác tài liệu bị nhận nhầm | So phần URL ngoài fragment và registry |
| Tin data-route nhưng không đối chiếu href | Nhãn route và địa chỉ có thể khác ý nghĩa | Đòi hai nguồn cùng khóa |
| Push trong popstate/hashchange | Back tạo entry thay vì phục hồi | Restore chỉ đọc URL và áp dụng UI |
| Chờ pushState tự render | URL đổi nhưng view/title cũ | Gọi điểm đồng bộ sau ghi thành công |
| Dựa duy nhất vào event.state | Entry gốc không có marker làm ứng dụng hỏng | URL-led restore với registry cố định |
| Render lại mọi node mỗi lượt | Mất ghi chú, focus hoặc state con ngoài ý muốn | Giữ node trong lab; nếu remount cần chính sách riêng |
| Focus mọi lần có tín hiệu | Event trùng hoặc pageshow làm giật focus | Dedup href và bảng chính sách rõ |
| Xem mock là kiểm thử trình duyệt | Tuyên bố sai về Back, focus hoặc AT | Gắn nhãn đúng loại bằng chứng và phần chưa chạy |

Một lỗi cổng không nên được “sửa” bằng cách thêm bắt click ở capture phase khắp document. Trước tiên hãy tìm ai sở hữu anchor, khi nào URL được ghi và callback nào được quyền áp dụng view.

## Bài thực hành

Làm trên bản sao lab với dữ liệu hư cấu. Năm bài sau độc lập; khôi phục bản gốc trước mỗi bài. Không cần thêm mạng hoặc triển khai server. Ghi rõ kết quả nào lấy từ fixture và kết quả nào đã quan sát trên trình duyệt.

### Bài 1. Lập bảng quyết định cho tám kích hoạt

Lấy liên kết `href="#dom" data-route="dom"` trong vùng router, bắt đầu tại `#overview`. Mỗi ca đặt lại các điều kiện khác về hợp lệ. Xét độc lập: click chính; Ctrl-click; Shift-click; chuột giữa; `target="_blank"`; `download` có mặt; href khác query của tài liệu hiện tại; `data-route="about"` nhưng `href="#dom"`.

**Đầu ra:** bảng tám dòng có “tiếp quản/để native”, lý do, số lần push và việc có gọi `preventDefault()` hay không theo handler. Tách riêng các kết luận cần thao tác trình duyệt thật.

### Bài 2. Thêm một view “Kế hoạch”

Thêm section `plan`, heading, liên kết thật và một dòng registry. Dữ liệu là ba việc học tĩnh: “Đọc DOM”, “Thử sự kiện”, “Ghi kết quả”.

**Đầu ra:** nêu đủ ba chỗ sửa; có thể mở trực tiếp `#plan`, chuyển đến nó bằng Enter và Back về view trước mà không push từ callback restore. Tắt JavaScript vẫn đọc được phần Kế hoạch. Nêu kết quả nếu thiếu registry hoặc thiếu section.

### Bài 3. Kiểm chứng tính idempotent của restore

Dùng adapter kiểm thử giữ URL trong bộ nhớ và giữ các callback đăng ký bởi `addEventListener`. Bắt đầu tại `#overview`, focus đang ở nav nhìn thấy; reset bộ đếm push sau mount. Adapter `focus()` phải ghi số lần gọi. Đổi URL trong bộ nhớ sang `#dom` mà không gọi push, rồi phát lần lượt `popstate` và `hashchange` cùng href. Cuối cùng phát `pageshow`.

**Đầu ra:** bảng sau từng bước gồm href, view hiện, `Số lượt áp dụng` trong report, số push và số yêu cầu focus. Giải thích vì sao bảng không chứng minh thứ tự sự kiện hoặc bfcache native.

### Bài 4. Đổi chính sách chọn lại route hiện tại

Yêu cầu mới: khi chọn lại link cùng URL, giữ focus tại link thay vì focus heading, vẫn không ghi entry mới. Các chuyển route thực sự vẫn theo bảng cũ. Giả định link cùng tuyến đang ở nav nhìn thấy và UI đã đồng bộ.

**Đầu ra:** thay thế trọn hàm `onClick`; giữ nguyên cổng `eligibleLink` và đường restore. Lập ít nhất ba ca kiểm tra: khác URL; cùng URL; push lỗi, ghi rõ hủy click, ghi lịch sử và yêu cầu focus.

### Bài 5. Viết tiêu chí chọn hash router hoặc path router

Bối cảnh A là tệp HTML ngoại tuyến. Bối cảnh B là website có server do nhóm kiểm soát, cần URL đường dẫn có thể refresh trực tiếp.

**Đầu ra:** mỗi bối cảnh có quyết định, một đánh đổi và ba ca kiểm thử triển khai với kết quả đạt rõ ràng. Không tạo server hoặc dùng framework; chỉ thiết kế quyết định và tiêu chí kiểm chứng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1. Bảng quyết định**

| Ca độc lập | Quyết định của router | Push / preventDefault | Lý do |
| --- | --- | --- | --- |
| Click chính, không modifier | Tiếp quản nếu push thành công | 1 / Có | Anchor, metadata, URL và registry đều hợp lệ |
| Ctrl-click | Để native | 0 / Không | Có phím bổ trợ; router không chọn thay browsing context |
| Shift-click | Để native | 0 / Không | Có phím bổ trợ, dù href là tuyến hợp lệ |
| Chuột giữa | Để native | 0 / Không | Không phải nút chính; không nhận thao tác này |
| target=_blank | Để native | 0 / Không | Đích hiệu lực không phải _self |
| download có mặt | Để native | 0 / Không | Thuộc tính hiện diện đã đủ để cổng bỏ qua |
| Khác query | Để native | 0 / Không | Phần URL ngoài fragment không còn bằng nhau |
| data-route=about, href=#dom | Để native | 0 / Không | Khóa đánh dấu không khớp khóa đọc từ href |

Dòng đầu giả định `pushState()` thành công và URL đích khác hiện tại. Nếu push ném lỗi thì cũng là 0 lần ghi thành công và không hủy click. Fixture có thể chứng minh handler không gọi API; việc thẻ mới/cửa sổ/tải xuống thực sự xuất hiện, hoặc Enter và chuột giữa phát sinh sự kiện gì trên nền tảng mục tiêu, cần kiểm thử native riêng. Không dùng sự kiện tổng hợp để tuyên bố đã giữ mọi affordance.

**Bài 2. Ba chỗ sửa phối hợp**

Thêm một mục vào danh sách của nav:

```html
<li><a href="#plan" data-route="plan">Kế hoạch</a></li>
```

Thêm section sau các section hiện có, bên trong main và vùng `router-app`:

```html
<section id="plan" data-route-view>
  <h2 tabindex="-1">Kế hoạch</h2>
  <ul>
    <li>Đọc DOM</li>
    <li>Thử sự kiện</li>
    <li>Ghi kết quả</li>
  </ul>
</section>
```

Thay mảng `definitions` trong `mountRouter` bằng mảng sau; không đổi cổng tiếp quản:

```js
const definitions = [
  ["overview", "Tổng quan"],
  ["lessons", "Danh sách bài"],
  ["dom", "Đọc cây DOM"],
  ["about", "Giới thiệu"],
  ["plan", "Kế hoạch"]
];
```

Registry đã cung cấp title và reference đến view/heading nên các vòng lặp hiện có áp dụng được cho tuyến thứ năm. Mở `#plan` chọn section này và title “Kế hoạch · Sổ học ngoại tuyến”; Enter từ nav phải theo đường click được nhận, còn Back đọc URL cũ. Cần quan sát Enter/Back trên trình duyệt thật, không gắn nhãn PASS chỉ từ việc thêm HTML.

Thiếu registry: link không được tiếp quản; nếu fragment đổi tới `#plan`, router hiện toàn bộ nội dung theo nhánh ngoài registry và anchor vẫn có đích. Có registry nhưng thiếu section/heading: mount trả `null` trước khi ẩn view hoặc đăng ký listener, report báo cấu trúc thiếu. Tắt script: section mới không có `hidden` trong nguồn nên vẫn đọc được. Cả ba lớp dữ liệu phải nhất quán trước khi chấp nhận sản phẩm.

**Bài 3. Trace mong đợi trong adapter**

Với focus ở nav và `focus()` của adapter được đếm từ đầu:

| Bước | Href cuối bước | View hiện | Lượt áp dụng | Push từ router | Yêu cầu focus |
| --- | --- | --- | --- | --- | --- |
| Mount | #overview | overview | 1 | 0 | 0 |
| Adapter đổi href, chưa phát event | #dom | overview | 1 | 0 | 0 |
| Phát popstate | #dom | dom | 2 | 0 | 0 |
| Phát hashchange cùng href | #dom | dom | 2 | 0 | 0 |
| Phát pageshow | #dom | dom | 3 | 0 | 0 |

Adapter phải thực sự gọi callback đã đăng ký trên window giả, không gọi `onClick` để mô phỏng restore. Đọc report sau mỗi bước và đếm lời gọi `history.pushState`; nếu chỉ nhìn view cuối thì không phát hiện hai lượt áp dụng trùng. `lastHref` chặn lần `hashchange` thứ hai, trong khi `pageshow` truyền `force: true` để đọc lại. Không phát sinh yêu cầu focus vì nav không bị ẩn và restore không truyền `focus: true`.

Lặp một ca riêng bắt đầu ở `#dom`, với `doc.activeElement` là ô ghi chú trong view DOM trước khi chuyển URL sang `#lessons`: lượt restore mới phải yêu cầu focus heading Danh sách một lần vì view cũ sắp bị ẩn. Adapter có thể cho `focus()` gán `activeElement` để kiểm tra lựa chọn của controller; đó vẫn không phải phép đo focus thực. Trace không xác nhận event native xuất hiện theo thứ tự này, entry lịch sử có thật, hay trang đã vào/ra bfcache.

**Bài 4. Thay đúng onClick**

```js
function onClick(event) {
  const match = eligibleLink(event);
  if (!match) return;
  const changed = match.candidate.href !== match.current.href;

  if (changed) {
    try {
      win.history.pushState(
        { lab: "mini-router", version: 1,
          route: routeFor(match.candidate).key },
        "",
        match.candidate.href
      );
    } catch {
      return;
    }
  }

  event.preventDefault();
  syncFromURL({ force: true, focus: changed });
}
```

`force: true` vẫn đồng bộ view/title khi nhận kích hoạt; `focus: changed` chỉ chủ động chọn heading cho URL mới. Nhánh bảo vệ `willHideActive` trong hàm đồng bộ vẫn giữ nguyên, không hi sinh việc rời vùng sắp bị ẩn chỉ để áp dụng một quy tắc cho nav đã nhìn thấy.

| Ca | Ghi lịch sử | Hủy click | Yêu cầu focus và lý do |
| --- | --- | --- | --- |
| overview → dom, push thành công | 1 lần | Có | Heading DOM, vì changed=true |
| Chọn lại link #dom ở nav, URL/UI đang ở dom | 0 lần | Có | Không gọi focus từ sync; link đang active được giữ |
| overview → dom, push ném lỗi | 0 lần ghi thành công | Không | Không sync/focus bởi router; để liên kết gốc xử lý |
| Ca bổ sung: modifier hoặc target không hợp lệ | 0 lần | Không | Trả về từ cổng, không áp dụng chính sách mới |

Đánh giá focus native bằng Tab/Enter và dấu focus thật sau khi sửa; fixture chỉ xác nhận tham số/quyết định. Không sửa `onRestore`, vì yêu cầu mới chỉ liên quan chọn lại liên kết chứ không phải Back/Forward.

**Bài 5. Quyết định và tiêu chí triển khai**

| Bối cảnh | Chọn và đánh đổi | Ba ca nghiệm thu độc lập |
| --- | --- | --- |
| A: tệp HTML ngoại tuyến | Chọn fragment và nội dung có sẵn. Tự chứa, có đường lui không script; đổi lại phải chia sẻ không gian fragment giữa route và các mốc nội dung. | (1) Mở thẳng #dom chọn đúng DOM; (2) Đi overview → lessons → dom rồi Back/Forward khớp URL/view và không push trong restore; (3) Tắt script, mở lại và theo link tới section có thật, toàn bộ nội dung vẫn đọc được. |
| B: website có server kiểm soát | Có thể chọn path router nếu nhóm cam kết deep link/refresh và đường cơ sở. Địa chỉ phù hợp cấu trúc website nhưng cần cấu hình triển khai, chính sách không tìm thấy và khả năng đọc nội dung khi script lỗi. | (1) Dán URL đường dẫn bài vào tab mới nhận đúng tài liệu/vỏ ứng dụng và view; (2) Refresh ngay URL đó vẫn đạt cùng kết quả, không gặp lỗi phân giải đường dẫn; (3) Mở một đường dẫn không tồn tại trả phản hồi/trang không tìm thấy theo chính sách đã công bố, không báo nhầm route hợp lệ. |

Ba ca của B là tiêu chí để nhóm triển khai sau này, chưa được chạy trong lab fragment. Chọn thư viện không thay thế hợp đồng server; cả A và B còn phải qua cổng liên kết, chính sách focus và ma trận kiểm thử khả năng tiếp cận của môi trường thực.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao hai URL cùng origin vẫn có thể không cùng document theo hợp đồng lab?
2. Vì sao callback restore không lấy `event.state.route` làm nguồn quyết định duy nhất?
3. Sau `pushState()`, router có thể đợi `popstate` để cập nhật view ngay không? Vì sao?
4. `aria-current="location"`, document title và focus giải quyết ba việc gì khác nhau?
5. Nếu hai tín hiệu restore đọc cùng href rồi đến `pageshow`, vì sao số lượt áp dụng có thể chỉ tăng ở tín hiệu đầu và pageshow?
6. Dừng router có xóa lịch sử đã tạo hoặc tự giải phóng timer của nội dung view không? Giới hạn của fixture ở đây là gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cùng origin chỉ nói về scheme/host/port trong các URL có origin tương ứng, không xác nhận pathname và query bằng nhau. Lab so bản tuần tự hóa sau khi bỏ fragment; khác query/đường dẫn thì trả lại cho native. Đây là hợp đồng tiếp quản hẹp, không phải định nghĩa mọi loại điều hướng cùng document của nền tảng.
2. Entry ban đầu hoặc entry do liên kết fragment gốc tạo có thể không có marker do router viết. Đọc URL hiện tại rồi tra registry giúp mở trực tiếp và phục hồi chọn cùng view; state chỉ là dữ liệu chẩn đoán nhỏ, không thay địa chỉ.
3. Không. Lời gọi `pushState()` không tự gọi hàm render của ứng dụng hoặc tự phát một lượt `popstate` cho chính thao tác ấy. Sau khi ghi thành công, handler phải đồng bộ ngay; `popstate` phục vụ các thay đổi entry lịch sử liên quan khi chúng thực sự xảy ra. Nó cũng không tự phát `hashchange` chỉ vì URL truyền vào khác fragment.
4. `aria-current` đánh dấu vị trí hiện tại trong một tập liên kết; title đặt tên nội dung/vị trí của document; focus chọn điểm thao tác tiếp theo. Một thuộc tính không thay hai việc còn lại. Việc AT thông báo thế nào còn cần quan sát với trình duyệt và AT mục tiêu.
5. `lastHref` khiến callback thường thứ hai không áp dụng trùng; `pageshow` cố ý gọi với `force: true` nên đọc lại. Các đường này không push. Nếu thấy tăng ở cả hai callback thường cho cùng href, kiểm tra dedup; không sửa bằng cách bỏ toàn bộ listener phục hồi.
6. `destroy()` tháo đúng listener router đã đăng ký, hiện view, bỏ dấu hiện tại và khôi phục title; không xóa các entry cũ hay dọn timer/request riêng của component. Fixture kiểm tra số listener và lời gọi lặp không tạo tác dụng mới, nhưng không chứng minh tương tác lịch sử, khôi phục bfcache hoặc hành trình bàn phím sau teardown native.

</details>

## Checklist trước khi xuất bản

- [ ] Bốn khóa registry khớp ID view, heading tồn tại và mọi ID trong HTML là duy nhất.
- [ ] Tắt script trên bản thử: cả bốn section đọc được và các href fragment có đích thật.
- [ ] Click hợp lệ khác URL chỉ ghi một entry bởi router rồi đồng bộ đúng view/title.
- [ ] Link cùng URL không ghi thêm entry; focus theo chính sách đã công bố cho phiên bản đang thử.
- [ ] Modifier, chuột giữa, target khác _self và download không bị handler hủy; kiểm chứng affordance bằng thao tác native riêng.
- [ ] Anchor ngoài vùng sở hữu, thiếu data-route hoặc lệch khóa/href không bị tiếp quản.
- [ ] URL khác query/path và fragment ngoài registry được xử lý đúng hai nhánh riêng; không âm thầm biến thành Tổng quan.
- [ ] Back/Forward và hashchange đồng bộ từ URL, không push; fixture đếm được dedup cho hai tín hiệu cùng href.
- [ ] Lỗi push trên adapter không gọi preventDefault hoặc báo đã commit; không giả tạo lỗi trong tab làm việc thật.
- [ ] Heading có tabindex âm; focus không nằm trong view bị ẩn; title và aria-current được kiểm tra tách biệt với thông báo AT.
- [ ] Dừng router hai lần an toàn, tháo đủ listener, hiện mọi view và không hứa xóa lịch sử.
- [ ] Bản ghi nghiệm thu tách Node/fixture, trình duyệt, bàn phím và AT; ghi môi trường và để “chưa kiểm thử” nếu chưa quan sát, không thay bằng suy đoán.

## 9. Điều cần giữ lại

Một router nhỏ làm đúng không phải vì nó có nhiều handler. Nó làm rõ được URL nào thuộc mình, lúc nào được ghi lịch sử, cách phục hồi và ai có quyền chuyển focus.

Giữ một điểm đồng bộ từ URL; chỉ tiếp quản liên kết đủ hợp đồng; giữ hành vi native cho các thao tác khác. Kiểm tra đường Back/Forward, mở trực tiếp, tắt JavaScript và dừng router như các hành trình độc lập. Chỉ kết luận về trình duyệt hoặc AT từ những lượt thực sự đã chạy.

## Tài liệu tham khảo

- [WHATWG HTML: Links và following hyperlinks](https://html.spec.whatwg.org/multipage/links.html#following-hyperlinks): ngữ nghĩa anchor, target và các thuộc tính có ảnh hưởng đến hành vi liên kết.
- [WHATWG HTML: History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface): pushState/replaceState và state của session history; đọc thêm các mục PopStateEvent và HashChangeEvent trên cùng trang.
- [WHATWG URL: API](https://url.spec.whatwg.org/#api): phân tích và tuần tự hóa địa chỉ; cơ sở cho phép so sánh phần URL ngoài fragment của lab.
- [WHATWG DOM: preventDefault](https://dom.spec.whatwg.org/#dom-event-preventdefault): ý nghĩa hủy hành động mặc định và giới hạn của canceled flag.
- [WHATWG HTML: Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus): focusable area, tabindex và các API focus; không thay cho kiểm thử bàn phím/AT.
- [WAI-ARIA 1.2: aria-current](https://www.w3.org/TR/wai-aria-1.2/#aria-current): tra ngữ nghĩa các giá trị, trong đó location biểu thị vị trí hiện tại; thuộc tính không tự thực hiện điều hướng hoặc chuyển focus.
- [WAI: Menu Structure](https://www.w3.org/WAI/tutorials/menus/structure/), [Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html) và [Page Titled](https://www.w3.org/WAI/WCAG22/Understanding/page-titled.html): cấu trúc điều hướng và lý do của các lựa chọn định hướng trong bài. Đây là tài liệu hướng dẫn để áp dụng và kiểm tra, không phải chứng nhận rằng lab đạt toàn bộ WCAG.
