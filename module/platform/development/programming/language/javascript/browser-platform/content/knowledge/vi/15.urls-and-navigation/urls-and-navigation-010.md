# Navigation API và chiến lược dự phòng theo khả năng hỗ trợ

> **Trọng tâm bài học:** chọn Navigation API theo đúng khả năng cần dùng, đồng thời giữ liên kết HTML và một nhánh dự phòng phù hợp với mô hình URL. **Nguyên tắc cốt lõi:** chỉ quan sát hoặc nhận xử lý phần điều hướng mà ứng dụng thực sự sở hữu; không biến tăng cường giao diện thành việc chiếm Back, tải xuống hay hành vi mở thẻ của người dùng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt việc yêu cầu điều hướng, việc URL được commit và việc xử lý giao diện hoàn tất.
- Chọn nhánh Navigation API theo đúng khả năng cần dùng, không suy đoán từ tên trình duyệt.
- Giữ một đường đi dự phòng đơn giản dựa trên liên kết và fragment có sẵn.
- Giải thích khi nào nên dùng `intercept()`, cùng trách nhiệm về hủy tác vụ, lỗi, focus và cuộn.
- Viết ca kiểm thử tách biệt giữa chính sách của ứng dụng và hành vi thật của trình duyệt.

### Bối cảnh và kiến thức cần có

Trong một trang học JavaScript, người học có thể bấm liên kết, mở bài trong thẻ mới, sửa fragment trên thanh địa chỉ hoặc dùng Back/Forward. Giao diện cần phản ánh đúng URL trong mọi trường hợp đó, chứ không chỉ sau một lần bấm chuột mà ứng dụng bắt được.

Bạn nên biết `URL`, `location`, sự kiện DOM, Promise và ý nghĩa của một mục lịch sử phiên. Ví dụ thực hành chỉ có ba tuyến fragment cố định trong **cùng một tài liệu**. Không có máy chủ API, đăng nhập, chuyển miền, tải nội dung từ mạng hay chặn người dùng rời trang.

## 1. Navigation API bổ sung điều gì?

Navigation API cung cấp một điểm quan sát và điều phối điều hướng qua `window.navigation`. Nó có sự kiện `navigate`, mục hiện tại `currentEntry` và các phương thức như `navigate()`, `back()`, `forward()`. Có API không có nghĩa là phải thay mọi liên kết bằng JavaScript. Với trang có liên kết fragment đã đáp ứng yêu cầu, chỉ quan sát thay đổi đã commit thường đủ. [Tổng quan Navigation API](https://developer.mozilla.org/en-US/docs/Web/API/Navigation_API)

Hãy tách ba câu hỏi:

| Câu hỏi | Ví dụ trong trang học |
|---|---|
| Người dùng yêu cầu đi đâu? | Bấm liên kết `#dom` |
| Trình duyệt đã đổi mục hiện tại chưa? | URL hiện tại đã mang fragment `#dom` |
| Công việc mà ứng dụng nhận xử lý đã xong chưa? | Nội dung, thông báo và tác vụ phụ thuộc đã hoàn tất |

Hai loại điều hướng cần phân biệt:

- **Same-document**: vẫn là tài liệu đang chạy, chẳng hạn chuyển giữa những fragment của nó.
- **Cross-document**: tài liệu khác thay thế tài liệu hiện tại. Không được giả định biến JavaScript, DOM hoặc listener của trang cũ tiếp tục tồn tại.

Trong bài này, URL của tài liệu luôn giữ nguyên phần trước dấu `#`. Đổi path thành `/bai/dom` là một thiết kế khác: nếu tải trực tiếp URL đó, máy chủ phải phục vụ được tài liệu thích hợp. Một router phía client không tự giải quyết cấu hình máy chủ hay khả năng ngoại tuyến.

### Những mục lịch sử nào được nhìn thấy?

`navigation.currentEntry` đại diện cho mục hiện tại; `navigation.entries()` không phải toàn bộ lịch sử duyệt web của người dùng. Phạm vi nhìn thấy bị giới hạn theo ngữ cảnh duyệt và origin. `key` dùng nhận diện vị trí mục khi traverse; không nên coi nó là URL hay tự sinh một `key` thay trình duyệt. Bài thực hành không liệt kê, lưu hoặc gửi các mục lịch sử đi nơi khác. [NavigationHistoryEntry](https://developer.mozilla.org/en-US/docs/Web/API/NavigationHistoryEntry)

## 2. Dự phòng theo tính năng, không theo user-agent

Một chiến lược tăng cường dần gồm ba tầng:

1. **HTML gốc**: liên kết `<a href="#dom">` và nội dung có `id="dom"`. Tắt JavaScript vẫn đọc được.
2. **Quan sát URL**: ưu tiên `currententrychange` nếu khả dụng; nếu không, dùng `hashchange` cho chính mô hình fragment này.
3. **Nhận xử lý điều hướng**: chỉ dùng `intercept()` khi có nhu cầu thực sự và từng sự kiện cho phép. Đây không phải điều kiện bắt buộc để tầng 1 và 2 hoạt động.

### Sơ đồ chọn driver và cập nhật giao diện

```mermaid
flowchart TD
  A["Liên kết fragment và section HTML luôn có sẵn"] --> B{"JavaScript được khởi tạo?"}
  B -->|"Không"| C["Trình duyệt xử lý liên kết; nội dung vẫn đọc được"]
  B -->|"Có"| D{"Đủ khả năng quan sát commit?"}
  D -->|"Có và không ép dự phòng"| E["Cài một driver currententrychange"]
  D -->|"Không hoặc ép dự phòng"| F["Cài một driver hashchange"]
  E --> G["Khi URL đã đổi: đọc location hiện tại"]
  F --> G
  G --> H{"Đúng tài liệu và fragment trong danh sách?"}
  H -->|"Có"| I["Đánh dấu tuyến; đổi tiêu đề và thông báo"]
  H -->|"Không"| J["Bỏ đánh dấu; giữ toàn bộ nội dung"]
```

Sơ đồ mô tả việc chọn **một** driver khi khởi tạo và phản ứng với URL đã đổi; không phải trình tự tự gọi điều hướng. Cả hai driver đều để trình duyệt thực hiện liên kết, Back/Forward và cuộn fragment theo hành vi gốc. Nếu JavaScript không chạy, nhánh HTML không cần giả lập một router.

Kiểm tra khả năng đúng mức đang dùng:

```js
function supportsCommitObserver(win) {
  const nav = win.navigation;
  return Boolean(
    nav &&
    nav.currentEntry &&
    typeof nav.addEventListener === "function" &&
    typeof nav.removeEventListener === "function" &&
    "oncurrententrychange" in nav
  );
}
```

Hàm này chỉ quyết định có dùng **bộ quan sát commit** hay không. Nó không chứng minh rằng `intercept()`, tùy chọn mới của `intercept()` hay mọi phương thức khác đều có mặt.

### Ảnh chụp tương thích, không phải cam kết vĩnh viễn

Đối chiếu ngày **17-12-2026** từ dữ liệu tương thích do MDN duy trì:

| Khả năng | Chrome | Firefox | Safari |
|---|---:|---:|---:|
| `Navigation`, `currententrychange`, `navigate()` | 102 | 147 | 26.2 |
| Tên hiện tại `NavigateEvent.intercept()` và `canIntercept` | 105 | 147 | 26.2 |
| Tùy chọn `precommitHandler` | 141 | 147 | Chưa ghi nhận hỗ trợ |

Chrome 102 có các tên cũ cho một số phần, nên chỉ thấy `window.navigation` không đủ để dùng ngay cú pháp hiện tại. Bảng là mốc do dữ liệu ghi nhận, không chứng minh trình duyệt nhúng hay thiết bị của người học đã cập nhật. Không dùng user-agent để rẽ nhánh. [Dữ liệu Navigation](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/Navigation.json), [dữ liệu NavigateEvent và từng tùy chọn](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/NavigateEvent.json)

Bài chính không dùng `precommitHandler`. Khả năng tồn tại một hàm cũng không xác nhận mọi tùy chọn dạng dictionary của hàm đều được thực thi. Khi cần tính năng phụ mới, phải kiểm tra riêng dữ liệu hỗ trợ và hành vi trên môi trường đích.

## 3. Đọc sự kiện đúng thời điểm

`currententrychange` phát sau khi mục hiện tại được cập nhật. Nó còn có thể phát khi state của mục đổi mà URL không đổi. Vì vậy renderer nên có tính **idempotent**: gọi lại với cùng URL không sinh thêm mục lịch sử, không tăng bộ đếm nghiệp vụ và không gửi lại yêu cầu. [Sự kiện currententrychange](https://developer.mozilla.org/en-US/docs/Web/API/Navigation/currententrychange_event)

`navigate` ở phía yêu cầu điều hướng. Các trường quan trọng cho một bộ nhận xử lý là:

| Trường | Cách dùng trong chính sách |
|---|---|
| `destination.url` | Parse URL rồi đối chiếu phạm vi tuyến mà ứng dụng thực sự sở hữu |
| `destination.sameDocument` | Phân biệt đích cùng tài liệu theo thông tin sự kiện |
| `navigationType` | Phân biệt `push`, `replace`, `reload` và `traverse` |
| `canIntercept` | Chỉ gọi `intercept()` khi giá trị này cho phép |
| `signal` | Dừng công việc thuộc điều hướng đã bị hủy |

`canIntercept` và `cancelable` không đồng nghĩa. Bài này không gọi `preventDefault()` để ngăn điều hướng và không chặn Back. `intercept({ handler })` là nhận xử lý trong cùng tài liệu; handler thông thường chạy sau commit, không phải cơ chế hoàn tác URL khi công việc thất bại. [HTML Standard: Navigation API](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-navigation-api)

Kiểm tra thêm yêu cầu tải xuống: `downloadRequest` có thể là chuỗi rỗng nếu liên kết dùng `download` không kèm tên. Do đó kiểm tra `!== null`, không kiểm tra truthy. Nó thể hiện **yêu cầu** tải xuống, không bảo đảm chính sách trình duyệt cuối cùng sẽ cho tải. [NavigateEvent.downloadRequest](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/downloadRequest)

`canIntercept: true` cũng không có nghĩa URL đó thuộc router của bạn. Chính sách ứng dụng vẫn cần allowlist tuyến; origin giống nhau chỉ là một điều kiện, không phải toàn bộ quyết định. [NavigateEvent.canIntercept](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/canIntercept)

## 4. Sản phẩm mẫu: trang ba bài học, ưu tiên điều hướng gốc

### Hợp đồng của ví dụ

Lưu khối dưới thành `navigation-demo.html` rồi mở bằng trình duyệt. Có thể mở tệp trực tiếp; để so sánh các engine trong điều kiện nhất quán hơn, cũng có thể dùng máy chủ tĩnh cục bộ đang có sẵn. Ví dụ không yêu cầu cài thư viện, không có `fetch` và không tải tài nguyên ngoài.

- Chỉ nhận diện chính xác `#tong-quan`, `#dom` và `#fetch` của tài liệu hiện tại.
- URL không khớp không được “sửa” hay tự chuyển hướng; trang chỉ bỏ đánh dấu tuyến đang chọn.
- Tất cả phần nội dung luôn tồn tại và nhìn thấy. JavaScript chỉ đánh dấu, đổi tiêu đề và thông báo tuyến hiện tại.
- Liên kết thường, modifier click, mở thẻ mới, tải xuống và Back/Forward vẫn do trình duyệt xử lý.
- Tại mỗi thời điểm chỉ cài **một** driver quan sát: Navigation API **hoặc** `hashchange`. `pageshow` chỉ giúp đồng bộ lại khi tài liệu được hiển thị, không ghi lịch sử.
- Không có lời gọi `pushState()`, `replaceState()`, `history.go()` hay vòng lặp tự điều hướng.

Đây là ví dụ **quan sát trước**, không phải SPA tải trang động. Không cần intercept những fragment vốn đã hoạt động tốt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ba bài học trình duyệt</title>
  <style>
    body { max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; }
    nav { display: flex; gap: 1rem; flex-wrap: wrap; }
    a:focus-visible, button:focus-visible { outline: 3px solid #174eb6; }
    [aria-current="location"] { font-weight: bold; }
    section { border: 2px solid transparent; padding: 1rem;
      margin-block: 1rem; scroll-margin-top: 1rem; }
    section.selected { border-color: #174eb6; }
    #status { min-height: 2em; }
  </style>
</head>
<body>
  <h1>Ba bài học trình duyệt</h1>
  <nav aria-label="Bài học">
    <a data-route href="#tong-quan">Tổng quan</a>
    <a data-route href="#dom">DOM</a>
    <a data-route href="#fetch">Fetch</a>
  </nav>
  <p id="mode">Chế độ HTML gốc.</p>
  <p id="status" role="status">Chọn một bài học.</p>
  <button id="open-dom" type="button" hidden>Mở DOM bằng chương trình</button>
  <p>
    <a href="#dom" target="_blank" rel="noopener">Mở DOM ở thẻ mới</a>
    ·
    <a href="./navigation-demo.html" download="navigation-demo.html">
      Tải bản HTML này
    </a>
  </p>

  <main>
    <section id="tong-quan" data-panel>
      <h2>Tổng quan</h2>
      <p>DOM mô tả tài liệu; sự kiện kết nối thao tác với mã ứng dụng.</p>
    </section>
    <section id="dom" data-panel>
      <h2>DOM</h2>
      <p>Dùng textContent để đưa văn bản vào một phần tử.</p>
    </section>
    <section id="fetch" data-panel>
      <h2>Fetch</h2>
      <p>Đây chỉ là nội dung tĩnh. Bài mẫu không gửi yêu cầu mạng.</p>
    </section>
  </main>

  <script>
    "use strict";

    const ROUTES = Object.freeze({
      "#tong-quan": "Tổng quan",
      "#dom": "DOM",
      "#fetch": "Fetch"
    });

    // Chỉ chấp nhận đúng cùng tài liệu, kể cả query đang có.
    // Không giải mã hash để mở rộng ngầm danh sách tuyến.
    function routeFor(rawUrl, baseHref) {
      const base = new URL(baseHref);
      const target = new URL(rawUrl, base);
      const hash = target.hash;
      base.hash = "";
      target.hash = "";
      if (target.href !== base.href) return null;
      return Object.prototype.hasOwnProperty.call(ROUTES, hash)
        ? { hash: hash, title: ROUTES[hash] }
        : null;
    }

    function supportsCommitObserver(win) {
      const nav = win.navigation;
      return Boolean(
        nav &&
        nav.currentEntry &&
        typeof nav.addEventListener === "function" &&
        typeof nav.removeEventListener === "function" &&
        "oncurrententrychange" in nav
      );
    }

    function installRoutes(win, doc, options = {}) {
      const nav = win.navigation;
      const useNavigation = !options.forceFallback &&
        supportsCommitObserver(win);
      const eventTarget = useNavigation ? nav : win;
      const eventName = useNavigation ? "currententrychange" : "hashchange";
      const mode = doc.getElementById("mode");
      const status = doc.getElementById("status");
      const button = doc.getElementById("open-dom");
      const links = Array.from(doc.querySelectorAll("a[data-route]"));
      const panels = Array.from(doc.querySelectorAll("[data-panel]"));
      let lastHref = null;
      let stopped = false;

      function sync() {
        if (stopped || lastHref === win.location.href) return;
        lastHref = win.location.href;
        const route = routeFor(lastHref, lastHref);
        for (const link of links) {
          if (route && link.getAttribute("href") === route.hash) {
            link.setAttribute("aria-current", "location");
          } else {
            link.removeAttribute("aria-current");
          }
        }
        for (const panel of panels) {
          panel.classList.toggle(
            "selected", Boolean(route && "#" + panel.id === route.hash)
          );
        }
        status.textContent = route
          ? "Bài hiện tại: " + route.title
          : "Không có tuyến được chọn; mọi bài vẫn đọc được.";
        doc.title = route
          ? route.title + " | Ba bài học trình duyệt"
          : "Ba bài học trình duyệt";
      }

      async function go(hash) {
        if (stopped) return;
        if (!Object.prototype.hasOwnProperty.call(ROUTES, hash)) {
          throw new RangeError("Tuyến không thuộc ví dụ.");
        }
        const target = new URL(win.location.href);
        target.hash = hash;
        if (target.href === win.location.href) return;
        if (useNavigation && typeof nav.navigate === "function") {
          try {
            const result = nav.navigate(target.href);
            // Gắn bộ xử lý cho cả hai Promise, không bỏ quên committed.
            await Promise.all([result.committed, result.finished]);
          } catch (error) {
            if (!stopped && error.name !== "AbortError") {
              status.textContent = "Yêu cầu điều hướng chưa hoàn tất.";
            }
            // Không tự thử lại bằng location: có thể gây điều hướng lần hai.
          }
        } else {
          win.location.hash = hash;
        }
      }

      function openDOM() { void go("#dom"); }

      eventTarget.addEventListener(eventName, sync);
      win.addEventListener("pageshow", sync);
      button.addEventListener("click", openDOM);
      mode.textContent = useNavigation
        ? "Driver: Navigation API, không intercept."
        : options.forceFallback
          ? "Driver: hashchange, dự phòng cưỡng bức để kiểm thử."
          : "Driver: hashchange, dự phòng theo khả năng.";
      button.hidden = false;
      sync();

      return {
        go: go,
        stop() {
          if (stopped) return;
          stopped = true;
          eventTarget.removeEventListener(eventName, sync);
          win.removeEventListener("pageshow", sync);
          button.removeEventListener("click", openDOM);
          button.hidden = true;
        }
      };
    }

    // Chỉ đổi thành true trong bản sao dùng kiểm thử nhánh dự phòng.
    const FORCE_FALLBACK = false;
    const app = installRoutes(window, document, {
      forceFallback: FORCE_FALLBACK
    });
  </script>
</body>
</html>
```

### Dữ kiện và đầu ra cần đối chiếu

Sản phẩm là một tệp duy nhất tên `navigation-demo.html`, có ba mục Tổng quan, DOM và Fetch. Bắt đầu bằng URL của chính tệp đó kèm `#tong-quan`; không cần dữ liệu từ nơi khác. Theo thứ tự chọn DOM, Fetch, rồi quay lại DOM, giao diện phải phản ánh **URL hiện tại** thay vì ghi nhớ “liên kết vừa bấm”.

| Đầu vào sau khi URL đã thay đổi | Đầu ra do mã ứng dụng chịu trách nhiệm |
|---|---|
| `#tong-quan` | Một anchor có `aria-current="location"`; tiêu đề `Tổng quan \| Ba bài học trình duyệt` |
| `#dom` | Anchor DOM được đánh dấu, section DOM có lớp `selected`, thông báo `Bài hiện tại: DOM` |
| `#fetch` rồi Back về `#dom` | Giao diện trở lại DOM; renderer không tự sinh entry khác |
| `#khac` hoặc `#d%6Fm` | Không chọn tuyến; ba section vẫn đọc được; không sửa URL |
| JavaScript không khởi tạo | Anchor và đích fragment vẫn tồn tại; không đòi hỏi nhãn driver hay đánh dấu động |

Đây là **tiêu chí nghiệm thu**, không phải tuyên bố đã chạy trình duyệt thật. Trường hợp fragment lạ là nhánh biên có chủ đích: ứng dụng không đoán, không giải mã để mở rộng danh sách, không chuyển hướng về một tuyến khác. Hành vi mở thẻ, tải xuống, focus và cuộn phải được thử riêng theo ma trận ở mục 7.

### Giải thích các lựa chọn

**Không bắt `click` trên toàn tài liệu.** Liên kết có `href` thật, nên người dùng vẫn có thể sao chép địa chỉ, dùng bàn phím hoặc chọn mở thẻ mới. Nút chương trình là tiện ích thêm, không thay thế ba liên kết chính. Ví dụ không tự tải tệp: chỉ liên kết tải xuống do người dùng chủ động chọn.

**Không ẩn các section.** Đây là lựa chọn có chủ ý để vẫn đọc và cuộn đến nội dung khi JavaScript tắt, bị lỗi hay chưa khởi tạo. Đổi sang ứng dụng chỉ hiển thị một panel là bài toán khác: phải bảo đảm đích được mở trước khi cuộn, cùng chính sách focus, live region và Back/Forward phù hợp.

**Renderer không ghi URL.** Hàm `sync()` chỉ đọc URL đã commit rồi sửa DOM bằng dữ liệu cố định. Do đó việc gọi lại không tạo vòng lặp. Đổi state của entry mà URL giữ nguyên không cần cập nhật giao diện của ví dụ này, nên `lastHref` bỏ qua lần gọi đó.

**Dự phòng phù hợp với mô hình URL.** `hashchange` dùng được vì ví dụ chỉ thay fragment bằng liên kết gốc hoặc `location.hash`. Sự kiện này không phát chỉ vì `pushState()` hay `replaceState()` thay hash. Đừng thêm một trong hai phương thức đó rồi cho rằng nhánh dự phòng vẫn tự biết. [Window.hashchange](https://developer.mozilla.org/en-US/docs/Web/API/Window/hashchange_event)

**Focus và cuộn không bị chiếm quyền.** Mã không gọi `focus()` hay `scrollTo()` sau mọi thay đổi URL. Liên kết fragment và hành vi lịch sử vẫn là hành vi gốc; cần kiểm tra trên trình duyệt thật, không suy ra từ bộ kiểm thử giả.

**Phạm vi dữ liệu nhỏ.** Không hiển thị nguyên URL, query, state hay dữ liệu lịch sử trong log. Nội dung `textContent` lấy từ ba tiêu đề cố định. So sánh URL sau khi bỏ hash cũng tránh nhầm một tệp khác có cùng fragment là tuyến của tài liệu này.

## 5. Gọi điều hướng bằng chương trình: hai Promise khác nhau

`navigation.navigate(url)` trả về **một object chứa Promise**, không phải một Promise “chờ mọi thứ”. Trong đường đi same-document:

- `committed` cho biết điều hướng đã commit.
- `finished` mô tả việc hoàn tất xử lý điều hướng, bao gồm các Promise của handler nhận xử lý.

Gắn xử lý lỗi cho cả hai ngay từ đầu, như `Promise.all` trong ví dụ. Không gán ý nghĩa “tải mạng thành công” cho `finished` khi ứng dụng chẳng thực hiện tải mạng. [Navigation.navigate()](https://developer.mozilla.org/en-US/docs/Web/API/Navigation/navigate)

Với cross-document, không dùng hai Promise này như tín hiệu xác nhận rằng tài liệu đích đã tải xong trong trang cũ; các Promise của trường hợp đó có thể không settle. Handler thất bại sau commit cũng không tự phục hồi URL trước đó. [HTML Standard: initiating navigations](https://html.spec.whatwg.org/multipage/nav-history-apis.html#initiating-navigations)

Bài chính chỉ truyền URL được dựng từ fragment trong allowlist. Không có trường nhập URL tùy ý, query kiểu “đi tiếp đến đâu”, tự động redirect hay thử lại điều hướng sau lỗi.

Nếu thêm `state` sau này, giữ dữ liệu nhỏ và structured-cloneable; đó là dữ liệu gắn với entry. `info` dùng truyền thông tin cho lần điều hướng, không phải bản sao lưu bền vững của giao diện. Không lưu khóa bí mật hoặc coi state phía client là bằng chứng đã được cấp quyền. [Các tùy chọn state và info](https://developer.mozilla.org/en-US/docs/Web/API/Navigation/navigate)

## 6. Khi nào mới dùng intercept()?

Cân nhắc intercept khi ứng dụng thực sự sở hữu tuyến và cần thay xử lý mặc định bằng cập nhật cùng tài liệu. Không dùng chỉ để “có SPA”, sửa URL không liên quan, hoặc giữ người dùng ở lại.

Một hợp đồng tối thiểu:

1. Có đúng phương thức cần dùng.
2. Sự kiện cho phép intercept, chưa bị hủy và chưa được bộ khác nhận trách nhiệm theo kiến trúc của ứng dụng.
3. Đích thuộc đúng tập tuyến mà ứng dụng nhận xử lý.
4. Không chiếm tải xuống, form hoặc điều hướng ngoài phạm vi.
5. Công việc bất đồng bộ có đường hủy, không ghi kết quả cũ lên lượt điều hướng mới.
6. Có chính sách focus, cuộn, thông báo lỗi và phục hồi nội dung.

`intercept()` phải được gọi trong quá trình xử lý sự kiện phù hợp, không đợi tải dữ liệu xong mới gọi. `handler` có thể trả về Promise. Các tùy chọn `focusReset` và `scroll` ảnh hưởng việc trình duyệt xử lý focus/cuộn sau đó; chọn `manual` nghĩa là ứng dụng phải nhận trách nhiệm tương ứng, không phải một “tối ưu” miễn phí. Bài chính không cần những tùy chọn này. [NavigateEvent.intercept()](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/intercept)

### Vi-fixture chính sách, không phải router thay thế

Hàm sau là **fixture học tập độc lập**, không được cài vào trang chính mặc định. Nó chỉ nhận hai tuyến fragment cố định, không nhận traverse/reload, không thực hiện mạng và không tự điều hướng. Hàm `apply` được truyền từ ngoài để kiểm thử chính sách, không phải API trình duyệt.

```js
function makeFixedInterceptor(baseHref, apply) {
  const allowed = new Set(["#dom", "#fetch"]);
  const base = new URL(baseHref);
  base.hash = "";

  return function onNavigate(event) {
    if (typeof event.intercept !== "function") return;
    if (!event.canIntercept || event.defaultPrevented) return;
    if (event.downloadRequest !== null || event.formData !== null) return;
    if (!event.destination.sameDocument) return;
    if (!["push", "replace"].includes(event.navigationType)) return;
    if (event.signal.aborted) return;

    const url = new URL(event.destination.url);
    const hash = url.hash;
    url.hash = "";
    if (url.href !== base.href || !allowed.has(hash)) return;

    event.intercept({
      async handler() {
        // Ranh giới async được mô phỏng, không có tải dữ liệu thật.
        await Promise.resolve();
        if (event.signal.aborted) return;
        apply(hash);
      }
    });
  };
}
```

Trước `apply` cần kiểm tra lại `signal` vì điều hướng khác có thể đã thay thế điều hướng này trong lúc chờ. Nếu công việc thật có hỗ trợ hủy, truyền chính `event.signal` vào nó; chỉ kiểm tra cờ sau `await` không hủy được tài nguyên đang chạy. Dừng một điều hướng cũ là trường hợp bình thường, không nên báo một lỗi gây hoang mang cho người dùng. [NavigateEvent.signal](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/signal)

**Giới hạn quan trọng:** fixture trên chỉ kiểm tra quyết định nhận việc và bỏ kết quả đã cũ. Nó không triển khai đồng bộ UI khi Back, khi URL ngoài allowlist hay khi tài liệu được phục hồi. Đừng dùng nó thay `installRoutes`, đừng cài hai bộ cùng tranh quyền render, và đừng gọi nó là router hoàn chỉnh. Trong ứng dụng thật, chỉ định rõ bộ nào sở hữu cập nhật view ở từng đường đi.

Fixture cũng không tự ép `focusReset: "manual"` hoặc `scroll: "manual"`. Nếu thử intercept thật trong một trang thử riêng, quan sát việc cuộn, focus và hoàn tất handler ở đó. Không suy ra hành vi của người dùng từ mock.

Trong ứng dụng có tác vụ tải nội dung thật, việc hủy qua signal giúp bỏ công việc không còn cần thiết, nhưng kết quả vẫn cần kiểm tra trước khi ghi DOM. Không bắt lỗi rồi hiển thị phản hồi cũ như thể đó là trang mới. [Chrome for Developers: abort signals trong Navigation API](https://developer.chrome.com/docs/web-platform/navigation-api#abort-signals)

## 7. Kiểm thử được điều gì, và chưa kiểm thử được điều gì?

### 7.1. Kiểm tra thuần cho chính sách URL

Sau khi mở trang chính, có thể chạy trong DevTools. Đây chỉ là kiểm tra hàm parse/allowlist:

```js
const fixtureBase = "https://example.test/navigation-demo.html?course=js";
console.assert(routeFor("#dom", fixtureBase).title === "DOM");
console.assert(routeFor("#khac", fixtureBase) === null);
console.assert(routeFor("other.html#dom", fixtureBase) === null);
console.assert(routeFor("?course=other#dom", fixtureBase) === null);
console.assert(routeFor("https://other.test/#dom", fixtureBase) === null);
console.assert(routeFor("#d%6Fm", fixtureBase) === null);
```

Các địa chỉ `example.test` là chuỗi dữ liệu của test; mã không mở chúng và không gửi request.

### 7.2. Kiểm tra fixture intercept bằng đối tượng giả

Chạy cùng phần định nghĩa `makeFixedInterceptor` trong môi trường JavaScript có `URL` và `AbortController`:

```js
(async () => {
  const applied = [];
  const queued = [];
  const controller = new AbortController();
  const onNavigate = makeFixedInterceptor(
    "https://example.test/navigation-demo.html",
    hash => applied.push(hash)
  );
  const makeEvent = overrides => Object.assign({
    canIntercept: true,
    defaultPrevented: false,
    downloadRequest: null,
    formData: null,
    destination: {
      url: "https://example.test/navigation-demo.html#dom",
      sameDocument: true
    },
    navigationType: "push",
    signal: controller.signal,
    intercept(options) { queued.push(options.handler); }
  }, overrides);

  onNavigate(makeEvent({ downloadRequest: "" }));
  onNavigate(makeEvent({ navigationType: "traverse" }));
  onNavigate(makeEvent({ canIntercept: false }));
  console.assert(queued.length === 0);

  onNavigate(makeEvent({}));
  console.assert(queued.length === 1);
  await queued.shift()();
  console.assert(applied.join(",") === "#dom");

  onNavigate(makeEvent({}));
  const work = queued.shift()();
  controller.abort();
  await work;
  console.assert(applied.length === 1);
  console.log("Đã kiểm tra fixture chính sách, không phải điều hướng native.");
})();
```

`intercept` ở đây là **hàm giả chỉ lưu callback**. Không có URL trình duyệt nào được thay đổi. Tự tạo `NavigateEvent` rồi `dispatchEvent()` cũng không biến nó thành một điều hướng thật có thể intercept; không dùng cách đó làm bằng chứng tương thích. [Điều kiện và ngoại lệ của intercept()](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/intercept#exceptions)

### 7.3. Ma trận phải thử trên trình duyệt thật

| Ca thử | Kết quả cần quan sát |
|---|---|
| Tắt JavaScript, tải lại trang | Ba bài và các liên kết fragment vẫn dùng được |
| Bật JS, mở trực tiếp `#dom` | DOM được đánh dấu, URL không bị mã đổi thêm lần nữa |
| Bấm Tổng quan → DOM → Fetch; Back hai lần; Forward một lần | Đánh dấu và tiêu đề khớp URL hiện tại; không bị đẩy ngược về Fetch |
| Ctrl/Cmd-click hoặc mở liên kết bằng menu ngữ cảnh | Trình duyệt giữ hành vi mở thẻ theo lựa chọn của người dùng |
| Liên kết “Tải bản HTML này” | Hành vi tải do trình duyệt quyết định; ứng dụng không render như tuyến học |
| Sửa hash thành `#khac` | Không tự chuyển hướng; nội dung vẫn đọc được, bỏ đánh dấu tuyến |
| Đổi `FORCE_FALLBACK` thành `true` trong bản sao rồi tải lại | Nhãn xác nhận hashchange cưỡng bức; các ca fragment/Back vẫn đúng |
| Chạy trong trình duyệt thực sự không có Navigation API | Nhánh dự phòng tự được chọn; không lỗi truy cập phương thức thiếu |
| Dùng Tab, Enter và trình đọc màn hình | Liên kết có tên rõ; thông báo không đọc lặp vô hạn; focus không bị giật |
| Rời trang rồi quay lại, gồm đường đi dùng bfcache nếu có | UI phản ánh URL; không nhân đôi listener và không tự sinh history |

Không ghi “PASS trình duyệt A” chỉ vì đã thấy bảng hỗ trợ, đổi cờ cưỡng bức hay chạy fixture trong Node. Những cách đó kiểm tra các lớp khác nhau. Khi ghi kết quả, lưu phiên bản engine, cách mở tệp, nhánh được chọn và ca đã thực hiện; phần chưa chạy ghi `NOT_TESTED`.

Nếu chưa thử tải xuống trong môi trường `file:`, đừng khẳng định trình duyệt sẽ tải thành công. Thực hành chỉ bảo đảm mã ứng dụng không can thiệp hành vi tải xuống, không thay thế chính sách của trình duyệt.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Chỉ kiểm tra `"navigation" in window` rồi gọi mọi API | Hỏng ở môi trường hỗ trợ một phần | Kiểm tra đúng observer, phương thức hoặc tùy chọn đang cần |
| Bắt mọi click rồi `preventDefault()` | Mất hành vi liên kết và các thao tác mở thẻ | Giữ anchor thật; đừng chặn khi không cần |
| Chạy đồng thời hai router với hai bộ listener | Render lặp hoặc tranh quyền điều hướng | Một owner rõ ràng; chọn một nhánh dự phòng |
| Render rồi `pushState` trong listener Back | Tạo bẫy lịch sử, người dùng khó rời trang | Renderer chỉ đọc URL đã commit |
| Thấy same-origin là nhận mọi path | Router chiếm tuyến mà nó không phục vụ | Đối chiếu tuyến chính xác và khả năng phục vụ trực tiếp |
| Lỗi handler rồi tự `location.assign` cùng URL | Có thể phát sinh một lần điều hướng khác | Thông báo lỗi thích hợp, không tự thử lại mù quáng |
| Bỏ qua hủy khi chờ tác vụ | Kết quả cũ ghi đè nội dung mới | Truyền signal và kiểm tra trước khi apply |
| Dùng mock như bằng chứng native | Bỏ sót cuộn, focus, lịch sử và tương thích | Tách test ứng dụng khỏi ma trận trình duyệt thật |

Bài học không đưa ra cách vượt giới hạn origin, sandbox, chặn tải xuống hoặc quyền điều hướng của trình duyệt. Nếu `canIntercept` không cho phép, bỏ qua và để trình duyệt xử lý; không tìm một API khác để lách cùng giới hạn.

## Bài thực hành

Các bài dưới đây dùng dữ liệu tĩnh và môi trường thử của chính bạn. Không mở các URL `example.test`; chúng chỉ là chuỗi đầu vào cho hàm `URL`. Ghi đúng lớp kiểm thử và để `NOT_TESTED` cho mọi thao tác trình duyệt chưa thực hiện.

### Bài 1 — Thêm một tuyến mà không làm mất HTML gốc

**Đầu vào:** sản phẩm ba bài học ở mục 4. Bổ sung bài “Sự kiện” tại fragment cố định `#events`, nội dung “Sự kiện kết nối thao tác với hàm xử lý.”.

**Đầu ra:** phần thay đổi của `ROUTES`, anchor và section hoàn chỉnh; một kiểm tra thuần chứng minh `#events` được nhận, còn `#event` không được nhận. Giữ ba tuyến ban đầu, không thêm trường nhập URL và không thay mô hình fragment. Nêu kết quả cần thấy khi tắt JavaScript.

### Bài 2 — Lập bảng chọn khả năng, không giả làm trình duyệt

**Đầu vào:** bốn cấu hình ứng dụng sau; ở B và C, cả hai phương thức listener và `oncurrententrychange` đều có mặt:

| Cấu hình | `navigation` | `currentEntry` | `navigate` | `forceFallback` |
|---|---|---|---|---|
| A | Không có | Không có | Không có | `false` |
| B | Có | Object khác null | Không có | `false` |
| C | Có | Object khác null | Hàm | `false` |
| D | Như C | Như C | Như C | `true` |

**Đầu ra:** mỗi dòng ghi driver, tên sự kiện quan sát và cơ chế nút DOM dùng để yêu cầu điều hướng. Giải thích vì sao B không bị loại khỏi nhánh observer chỉ vì thiếu `navigate`, và vì sao D không phải bằng chứng một engine cũ đã được kiểm thử. Không sửa `window.navigation` của trang đang dùng để tạo bằng chứng native giả.

### Bài 3 — Bổ sung các ca bị từ chối của fixture

**Đầu vào:** `makeFixedInterceptor` ở mục 6 và base `https://example.test/navigation-demo.html`. Dùng đối tượng sự kiện giả mặc định có `push`, `sameDocument: true` và đích `#dom`.

**Đầu ra:** kiểm thử thuần cho sáu ca phải bị bỏ qua: yêu cầu tải với tên rỗng, form có `FormData` (đại diện dữ liệu POST form trong fixture), đích khác tài liệu, fragment `#khac`, loại `traverse` và signal đã hủy. Thêm một ca hợp lệ để chứng minh không vô tình từ chối tất cả. Kết quả là 0 lần nhận ở sáu ca đầu và đúng 1 lần nhận/apply ở ca cuối. Mock không chứng minh thuộc tính của một sự kiện form native.

### Bài 4 — Sửa đề xuất làm nhánh dự phòng bị câm

**Đầu vào:** sản phẩm đang chạy với `forceFallback: true`. Một đề xuất muốn thay lệnh gán `location.hash` ở nút DOM bằng `replaceState` nhưng giữ nguyên listener `hashchange`. Người thử ghi rằng URL đổi mà đánh dấu tuyến không cập nhật.

**Đầu ra:** bản sửa thiết kế ngắn gồm: nguyên nhân trực tiếp; lựa chọn khôi phục nhỏ nhất phù hợp bài này; quy tắc renderer không ghi lịch sử; và ít nhất ba ca trình duyệt cần thử lại. Không triển khai việc chặn Back hoặc một driver History API nửa vời. Nếu chưa chạy các ca, ghi rõ là kế hoạch, không ghi PASS.

### Bài 5 — Chặn kết quả cũ bằng tín hiệu riêng từng lượt

**Đầu vào:** fixture `makeFixedInterceptor` với hai sự kiện giả hợp lệ: A đi `#dom`, B đi `#fetch`. Mỗi sự kiện có `AbortController` riêng. Bắt đầu handler A, hủy A trước microtask tiếp theo, rồi bắt đầu handler B.

**Đầu ra:** một kiểm thử thuần không dùng timer hoặc mạng, chứng minh mảng kết quả chỉ có `["#fetch"]`. Giải thích vị trí kiểm tra signal và phân biệt “không apply kết quả cũ” với “đã hủy tài nguyên của tác vụ thật”.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Giữ các phần còn lại của tệp; thay khai báo dữ liệu bằng bốn tuyến:

```js
const ROUTES = Object.freeze({
  "#tong-quan": "Tổng quan",
  "#dom": "DOM",
  "#fetch": "Fetch",
  "#events": "Sự kiện"
});
```

Thêm anchor trong `nav` và section trong `main`:

```html
<a data-route href="#events">Sự kiện</a>
<section id="events" data-panel>
  <h2>Sự kiện</h2>
  <p>Sự kiện kết nối thao tác với hàm xử lý.</p>
</section>
```

Kiểm tra sau khi dùng dữ liệu mới cùng hàm `routeFor`:

```js
const exerciseBase = "https://example.test/navigation-demo.html";
console.assert(routeFor("#events", exerciseBase).title === "Sự kiện");
console.assert(routeFor("#event", exerciseBase) === null);
```

Dữ liệu, anchor và `id` phải cùng một giá trị để cả renderer lẫn đích HTML hoạt động. Khi tắt JavaScript, liên kết vẫn trỏ tới section Sự kiện; việc có thể cuộn và trải nghiệm bàn phím vẫn cần quan sát trên trình duyệt thật, không được suy ra từ hai assertion thuần.

### Đáp án bài 2

| Cấu hình | Driver | Sự kiện | Nút DOM |
|---|---|---|---|
| A | Dự phòng | `hashchange` trên window | Gán `location.hash` |
| B | Navigation observer | `currententrychange` trên navigation | Gán `location.hash` |
| C | Navigation observer | `currententrychange` trên navigation | Gọi `navigate` và xử lý cả hai Promise |
| D | Dự phòng cưỡng bức | `hashchange` trên window | Gán `location.hash` |

B đủ năng lực **quan sát**; mã kiểm tra `navigate` riêng lúc thực hiện nút. Gán fragment gốc trong B vẫn là một điều hướng cùng tài liệu mà bộ quan sát commit có thể nhận trên một nền tảng thực sự hỗ trợ nó. D chỉ chứng minh đường rẽ nhánh do cấu hình được chọn; nó không thay đổi engine, chính sách điều hướng hay các bug của trình duyệt thiếu API. Nếu B chỉ là mock, kết luận cũng chỉ thuộc logic chọn nhánh, không phải mức hỗ trợ của một trình duyệt có thật.

### Đáp án bài 3

Chạy khối sau cùng định nghĩa `makeFixedInterceptor`. Mỗi ca dùng signal mới để tránh một ca hủy làm nhiễm những ca sau.

```js
(async () => {
  const received = [];
  const applied = [];
  const handle = makeFixedInterceptor(
    "https://example.test/navigation-demo.html",
    hash => applied.push(hash)
  );
  const makeEvent = overrides => Object.assign({
    canIntercept: true,
    defaultPrevented: false,
    downloadRequest: null,
    formData: null,
    navigationType: "push",
    destination: {
      url: "https://example.test/navigation-demo.html#dom",
      sameDocument: true
    },
    signal: new AbortController().signal,
    intercept(options) { received.push(options.handler); }
  }, overrides);
  const aborted = new AbortController();
  aborted.abort();
  const rejected = [
    { downloadRequest: "" },
    { formData: new FormData() },
    { destination: {
      url: "https://example.test/other.html#dom",
      sameDocument: false
    } },
    { destination: {
      url: "https://example.test/navigation-demo.html#khac",
      sameDocument: true
    } },
    { navigationType: "traverse" },
    { signal: aborted.signal }
  ];
  for (const overrides of rejected) {
    handle(makeEvent(overrides));
    console.assert(received.length === 0);
  }
  handle(makeEvent({}));
  console.assert(received.length === 1);
  await received.shift()();
  console.assert(applied.length === 1 && applied[0] === "#dom");
})();
```

Giá trị `downloadRequest: ""` vẫn là yêu cầu tải; kiểm tra truthy sẽ bỏ sót nó. `formData` khác null đủ để fixture không nhận việc, không cần suy luận thêm phương thức HTTP. Ca dương cuối cùng kiểm tra rằng kết quả 0 trước đó không chỉ do một fixture hỏng luôn từ chối mọi đầu vào.

### Đáp án bài 4

Nguyên nhân trực tiếp là `replaceState` không tự phát `hashchange`, ngay cả khi chuỗi fragment đổi. Chọn sửa nhỏ nhất: giữ lệnh gán `location.hash` như sản phẩm và không thay mô hình URL của driver. Renderer chỉ đọc URL đã commit rồi cập nhật lớp/thuộc tính/tiêu đề, không tự gọi `pushState` hay `replaceState` để “sửa” Back.

Kế hoạch thử lại tối thiểu gồm nút DOM từ Tổng quan, chuỗi DOM → Fetch → Back → Forward, và liên kết khi tắt JavaScript. Thêm mở thẻ mới và hash lạ để kiểm tra không chiếm hành vi gốc. Các ca này phải có kết quả quan sát, engine và nhánh driver riêng; chưa chạy thì `NOT_TESTED`. Một mô hình route dựa vào History API có thể là thiết kế khác, nhưng cần hợp đồng, listener và vòng đời riêng chứ không phải đổi một lệnh đơn lẻ.

### Đáp án bài 5

Chạy cùng định nghĩa fixture, không cài vào trang chính:

```js
(async () => {
  const applied = [];
  const handlers = [];
  const a = new AbortController();
  const b = new AbortController();
  const handle = makeFixedInterceptor(
    "https://example.test/navigation-demo.html",
    hash => applied.push(hash)
  );
  function makeEvent(hash, signal) {
    return {
      canIntercept: true,
      defaultPrevented: false,
      downloadRequest: null,
      formData: null,
      navigationType: "push",
      destination: {
        url: "https://example.test/navigation-demo.html" + hash,
        sameDocument: true
      },
      signal,
      intercept(options) { handlers.push(options.handler); }
    };
  }
  handle(makeEvent("#dom", a.signal));
  const first = handlers.shift()();
  a.abort();
  handle(makeEvent("#fetch", b.signal));
  const second = handlers.shift()();
  await Promise.all([first, second]);
  console.assert(applied.length === 1 && applied[0] === "#fetch");
})();
```

Handler A đã vào trước `await Promise.resolve()` nhưng signal bị hủy trước lúc tiếp tục. Việc kiểm tra **sau await, trước apply** loại kết quả A; B có signal độc lập nên vẫn apply. Fixture không tạo tài nguyên ngoài nên không chứng minh đã hủy request, stream hoặc timer nào. Với một tác vụ thật có hỗ trợ signal, cần truyền signal khi bắt đầu công việc và vẫn kiểm tra quyền ghi kết quả ở điểm phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. `navigate` và `currententrychange` nằm ở hai thời điểm nào của điều hướng? Tại sao bài này dùng sự kiện sau cho đánh dấu tuyến?
2. Một URL cùng origin có tự động là tuyến của ứng dụng trong bài này không? Những phần nào của URL còn được đối chiếu?
3. Trong điều hướng được intercept, `committed` đã fulfill nhưng handler sau đó reject: có thể coi URL đã tự quay lại trước đó không?
4. Vì sao `canIntercept` không thay thế cho `cancelable` và cũng không thay thế quyết định về phạm vi của ứng dụng?
5. `state`, `info` và danh sách `entries()` có nên được coi là một bản lịch sử toàn cục hoặc nơi lưu quyền truy cập không?
6. Tại sao tùy chọn mới như `precommitHandler` cần kiểm tra riêng, dù đã phát hiện một hàm `intercept`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `navigate` báo yêu cầu có thể được ứng dụng nhận xử lý; `currententrychange` báo mục hiện tại đã đổi, bao gồm cả thay đổi state. Bài này đánh dấu từ URL đã commit để không mô tả một yêu cầu còn có thể thất bại như trạng thái đã xảy ra; listener vẫn phải idempotent.
2. Không. `routeFor` loại hash rồi so sánh toàn bộ địa chỉ tài liệu, gồm path và query, sau đó chỉ nhận fragment cố định. Cùng origin nhưng khác tệp hoặc khác query không phải tuyến của fixture này; giới hạn đó là hợp đồng của sản phẩm, không phải giới hạn tổng quát của Navigation API.
3. Không. Commit và hoàn tất handler là hai mốc khác nhau; lỗi sau commit không là lệnh hoàn tác URL. Ứng dụng cần trạng thái lỗi và chính sách phục hồi được thiết kế rõ, không tự điều hướng thử lại mù quáng.
4. `canIntercept` nói về khả năng nhận xử lý qua `intercept`; `cancelable` liên quan khả năng hủy mặc định của sự kiện. Ngay khi có thể intercept, ứng dụng còn phải xét đúng tuyến, form, tải xuống, loại điều hướng và quyền sở hữu cập nhật view; bài này không dùng chúng để giữ người dùng ở lại.
5. Không. `state` gắn với entry và phải phù hợp cơ chế sao chép/lưu trữ; `info` là thông tin cho lần điều hướng. `entries()` chỉ nhìn thấy phạm vi mà API cho phép, không phải toàn bộ lịch sử duyệt; cả ba không phải nơi lưu bí mật hay bằng chứng cấp quyền.
6. Phát hiện phương thức chỉ chứng minh phương thức tồn tại, không chứng minh mọi tùy chọn dictionary mới đã được triển khai. Tra riêng dữ liệu hỗ trợ rồi kiểm thử hành vi cần dùng trên môi trường đích; sản phẩm này không phụ thuộc `precommitHandler` nên không cần buộc tất cả người học dùng nó.

</details>

## Checklist trước khi xuất bản

- [ ] Tệp có anchor với `href` thật và section `id` tương ứng cho mọi tuyến cố định; khi JavaScript không chạy vẫn có nội dung.
- [ ] Phát hiện đúng khả năng observer và kiểm tra `navigate` riêng ở điểm gọi; không rẽ nhánh theo user-agent.
- [ ] Tại một thời điểm chỉ có một driver `currententrychange` hoặc `hashchange`; listener `pageshow` không ghi lịch sử.
- [ ] Mọi cập nhật view đọc URL hiện tại, không tự thêm entry trong listener Back và không lặp tác vụ khi URL giữ nguyên.
- [ ] Fragment lạ, khác query và khác tài liệu có kết quả đối chiếu rõ; mã không tự đoán tuyến hay tự redirect.
- [ ] Cả `committed` và `finished` đều có xử lý lỗi ngay khi yêu cầu điều hướng bằng chương trình.
- [ ] Nếu dùng fixture intercept, nó đứng riêng, không cài chung như router hoàn chỉnh; ca form, tải xuống, traverse và signal hủy đều được xét.
- [ ] Mỗi lượt bất đồng bộ có signal riêng; kết quả cũ bị loại trước khi ghi giao diện, không báo hủy bình thường như lỗi nghiêm trọng.
- [ ] Có kết quả thực tế hoặc nhãn `NOT_TESTED` cho Back/Forward, mở thẻ mới, tải xuống, focus, cuộn và công nghệ hỗ trợ.
- [ ] Nhánh cưỡng bức fallback, mock và dữ liệu tương thích được ghi đúng loại bằng chứng; không đổi nhãn thành native PASS.
- [ ] `stop()` gỡ đúng listener đã cài; kiểm tra rời trang/quay lại và không làm nhân đôi bộ xử lý.
- [ ] Tài liệu hỗ trợ có ngày đối chiếu, tên tính năng cụ thể và liên kết chính thống; các URL thử không được gửi ra mạng.

## Kết luận

Navigation API giúp cấu trúc việc quan sát và xử lý điều hướng, nhưng nền tảng vẫn là URL đúng, liên kết thật và quyền kiểm soát của người dùng. Hãy chọn ít can thiệp nhất đáp ứng yêu cầu: với ba tuyến fragment tĩnh, bộ quan sát commit cùng `hashchange` dự phòng là đủ. Chỉ nhận xử lý bằng `intercept()` khi có nhu cầu rõ ràng và đã thiết kế cả những đường đi bị hủy, thất bại, Back/Forward và không hỗ trợ.

## Tài liệu tham khảo

1. [WHATWG HTML — Navigation API](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-navigation-api)  
   Tra ngữ nghĩa entry, điều hướng, hai Promise và trách nhiệm của handler; đây là đặc tả chuẩn, không phải báo cáo tương thích của một engine.
2. [MDN — currententrychange](https://developer.mozilla.org/en-US/docs/Web/API/Navigation/currententrychange_event)  
   Tra thời điểm sự kiện sau commit và trường hợp đổi state mà URL giữ nguyên.
3. [MDN — NavigateEvent.intercept()](https://developer.mozilla.org/en-US/docs/Web/API/NavigateEvent/intercept)  
   Tra điều kiện nhận xử lý, handler, ngoại lệ và các tùy chọn ảnh hưởng focus/cuộn.
4. [MDN — Navigation.navigate()](https://developer.mozilla.org/en-US/docs/Web/API/Navigation/navigate)  
   Tra object kết quả, `committed`/`finished`, tùy chọn `state` và `info`.
5. [MDN Browser Compat Data — Navigation](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/Navigation.json) và [NavigateEvent](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/NavigateEvent.json)  
   Tra riêng hỗ trợ phương thức, sự kiện và tùy chọn; mốc đối chiếu trong bài là 17-12-2026, dữ liệu main có thể tiếp tục thay đổi.
6. [MDN — Window.hashchange](https://developer.mozilla.org/en-US/docs/Web/API/Window/hashchange_event)  
   Tra phạm vi sự kiện fragment và lý do `pushState`/`replaceState` không tự phát sự kiện này.
