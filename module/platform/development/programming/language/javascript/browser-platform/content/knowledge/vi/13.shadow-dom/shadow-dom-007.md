# Chia sẻ stylesheet với adoptedStyleSheets khi được hỗ trợ

> **Trọng tâm bài học:** Chia sẻ cùng một stylesheet cho các shadow root phù hợp, đồng thời duy trì nhánh `style` có cùng nguồn CSS khi API không dùng được. **Nguyên tắc cốt lõi:** Mỗi tài nguyên phải có chủ sở hữu cập nhật và cleanup rõ ràng; chia sẻ tham chiếu không thay thế kiểm tra cascade, hiển thị và khả năng thao tác.

## Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt chia sẻ một `CSSStyleSheet` với chép cùng chuỗi CSS vào nhiều phần tử `style`.
- Giải thích giới hạn theo tài liệu khi nhận constructed stylesheet.
- Chọn cách chuẩn bị CSS tĩnh và cài stylesheet mà không xóa sheet của chủ khác.
- Giữ nhánh `style` dự phòng theo cùng phiên bản chủ đề với nhánh adopted.
- Tách bằng chứng về luồng JavaScript khỏi bằng chứng về cascade, hiển thị và bàn phím.
- Kiểm chứng cài/tháo idempotent và bảo toàn stylesheet của chủ khác bằng đúng loại bằng chứng.

## 1. Bối cảnh và kiến thức chuẩn bị

Một trang có nhiều khung bài học giống nhau. Mỗi khung có shadow root riêng, nhưng phần lớn CSS của chúng giống nhau. Nếu tạo một chuỗi CSS rồi gắn một phần tử `style` cho từng khung, ta đã tái sử dụng mã nguồn, chưa chắc đã chia sẻ cùng một đối tượng stylesheet. Nếu tạo một constructed stylesheet và cho nhiều root cùng nhận nó, thay đổi trên đối tượng dùng chung có thể tác động đến cả nhóm.

Bài này đặt quyết định chia sẻ trong một hợp đồng nhỏ: ai tạo sheet, root nào nhận sheet, ai được thay đổi nó, khi nào phải dùng nhánh dự phòng và ai tháo tài nguyên. Mục tiêu không phải thay mọi `style` bằng một API mới.

Bạn cần biết `attachShadow`, `ownerDocument`, DOM API cơ bản, phạm vi CSS của shadow tree, closure, `Map` và `WeakMap`. Không cần thư viện, máy chủ hay dữ liệu tài khoản.


## 2. Bắt đầu bằng đối tượng được chia sẻ

Constructed stylesheet được tạo bằng `new CSSStyleSheet()`. Một đối tượng như vậy có thể được nhiều shadow root nhận qua `adoptedStyleSheets`. Các root không nhận những bản sao độc lập của đối tượng đó. [MDN: ShadowRoot.adoptedStyleSheets](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/adoptedStyleSheets)

Trong thiết kế của bài, có ba mức khác nhau:

| Mức | Đối tượng trong lab | Ai sở hữu | Thay đổi một nơi có nghĩa gì? |
| --- | --- | --- | --- |
| Mã nguồn CSS | Hàm `cssFor` và các palette cố định | Người viết component | Chỉ thay tệp nguồn thì trang đã mở chưa tự cập nhật |
| Sheet dùng chung | Một sheet được manager tạo cho một tài liệu | Style manager | Manager thay nội dung sheet cho các root đang nhận nó |
| Bản dự phòng | Một phần tử `style` riêng trong một root | Một lần cài đặt | Manager phải chủ động cập nhật từng bản này |

Bảng trên là hợp đồng của lab, không phải yêu cầu rằng mọi thư viện phải có cùng kiến trúc. Với một component đơn giản, một `style` cục bộ có thể dễ bảo trì hơn một manager.

**Câu hỏi thiết kế quan trọng:** muốn đổi diện mạo của cả họ component hay chỉ một instance? Nếu chỉ đổi viền của một thẻ, đừng vì có tham chiếu sheet dùng chung mà viết lại CSS cho mọi thẻ. Giữ phần dùng chung ở manager; cấu hình riêng có thể là một thuộc tính host hoặc CSS custom property được API component công bố.

## 3. Cùng origin chưa đủ: sheet gắn với một Document

CSSOM gắn constructed stylesheet với tài liệu tại nơi constructor chạy. Khi nhận sheet, tài liệu của root phải phù hợp với tài liệu của sheet; sheet không được tạo bằng constructor hoặc sai tài liệu có thể dẫn đến `NotAllowedError`. Hai iframe cùng origin vẫn có thể là hai `Document` khác nhau. [CSSOM: adoptedStyleSheets](https://drafts.csswg.org/cssom/#dom-documentorshadowroot-adoptedstylesheets)

Vì vậy, một biến sheet toàn cục cho toàn bộ ứng dụng nhiều cửa sổ không phải mặc nhiên hợp lệ. Trong lab, `managerFor(doc)` dùng `WeakMap` theo chính đối tượng `Document`, không theo URL. Constructor được lấy từ `doc.defaultView` khi cửa sổ đó tồn tại; tài liệu không có cửa sổ đi vào nhánh `style`.

Cách chia cache này phục vụ phạm vi bài học. Nó không tự giải quyết toàn bộ vòng đời chuyển component sang tài liệu khác, stylesheet của framework, CSP hay giao thức đồng bộ chủ đề giữa nhiều cửa sổ. Lab chỉ thực hành tháo và gắn lại trong **cùng tài liệu**.

### Khả năng hỗ trợ cần kiểm tra theo nơi chạy

Dữ liệu tương thích MDN tại thời điểm đối chiếu cho biết `ShadowRoot.adoptedStyleSheets` được thêm từ Chrome 73, Firefox 101 và Safari 16.4; MDN xếp API này vào nhóm Baseline phổ biến từ tháng 3/2023. Các mốc đó không xác nhận WebView, cấu hình triển khai hoặc thiết bị cụ thể của bạn. [MDN compatibility data](https://github.com/mdn/browser-compat-data/blob/main/api/ShadowRoot.json), [MDN API reference](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/adoptedStyleSheets)

Lab kiểm tra cả đường tạo sheet, `replaceSync` và khả năng gán trên root thực tế. Nếu chỉ kiểm tra tên thuộc tính có tồn tại rồi kết luận giao diện chắc chắn đúng, bạn đã bỏ qua phần quan sát CSS.

## 4. Chuẩn bị nội dung trước, rồi cài vào root

Với CSS ngắn, cố định, `replaceSync` thuận tiện vì thay nội dung sheet đồng bộ. Đây là thay toàn bộ nội dung, không phải nối thêm quy tắc. API không phải bộ xác thực CSS: quy tắc không phân tích được có thể bị bỏ, và `@import` không phải cách tải phụ thuộc ở đây. [MDN: replaceSync](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleSheet/replaceSync)

Lab chỉ dùng hai palette do tác giả viết và không có URL, font từ xa hay CSS nhập từ người dùng. Điều này giúp bài tập tập trung vào quyền sở hữu stylesheet. Việc chọn nhánh dự phòng không thay thế chính sách triển khai của website.

`replace()` là lựa chọn bất đồng bộ và trả Promise. Nếu dùng nó trong ứng dụng, phải xử lý thất bại và điều phối thứ tự cập nhật thay vì cho rằng thao tác cuối cùng được yêu cầu chắc chắn đã hoàn tất cuối cùng. Lab không dùng nó vì không cần tạo thêm bài toán tranh quyền giữa các lượt đổi chủ đề. [MDN: replace](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleSheet/replace)

### Không hứa “sheet adopted luôn thắng”

Sheet adopted có vị trí trong thứ tự stylesheet của root, nhưng vị trí đó không vô hiệu hóa các quy tắc cascade khác. Khi hai cách chạy cho kết quả khác nhau, hãy kiểm tra selector, độ ưu tiên, lớp cascade và giá trị kế thừa thay vì suy từ tên API. Lab cố ý không trộn thêm stylesheet cạnh tranh trong shadow root. [CSS Cascade: sorting order](https://drafts.csswg.org/css-cascade-5/#cascade-sorting)

Nhánh dự phòng tạo một phần tử `style` trong từng root. Đó là cơ chế khác về đối tượng và cập nhật, dù nguồn CSS do lab cung cấp giống nhau. Khi triển khai vào website có CSP, phải kiểm tra nhánh thực tế dưới chính sách thật; không nới chính sách chỉ để một demo hiển thị. [HTML: the style element](https://html.spec.whatwg.org/multipage/semantics.html#the-style-element)

## 5. Hợp đồng của phòng thực hành

Trang có ba khung hư cấu A, B, C:

- A và B ưu tiên nhận sheet dùng chung nếu đường API hoạt động.
- C cố ý dùng `style`, kể cả khi trình duyệt hỗ trợ adopted stylesheet.
- Hai nút ở ngoài khung chọn palette xanh hoặc cát.
- Một nút tháo/gắn B giúp quan sát việc trả quyền sở hữu mà không thay instance.
- Một nút đọc chẩn đoán báo số binding theo nhánh, không tuyên bố đã đo bộ nhớ.
- Mỗi khung có một nút đếm riêng. Đổi CSS không được làm mất số đếm hoặc thay node nút.

Các bất biến do lab đặt ra:

1. Một root chỉ có một binding đang hoạt động với manager này.
2. Chỉ manager viết nội dung sheet và chuỗi CSS hiện tại.
3. Cài hoặc tháo chỉ thêm/bỏ sheet do manager này quản lý, không đặt mù cả danh sách thành một sheet hoặc mảng rỗng.
4. Mọi binding `style` đang hoạt động nhận CSS mới khi đổi palette.
5. Root được gắn lại đọc CSS hiện tại, không dùng chuỗi chụp từ lần đầu.
6. Không nhận root của tài liệu khác vào cùng manager.
7. Cleanup thất bại không được báo như đã tháo thành công.

Ở đây `WeakMap` là cách tìm manager theo tài liệu, không phải lời chứng minh không rò rỉ. Trong mỗi manager, `Map` giữ root đang được cài; gọi hàm trả quyền là một phần của hợp đồng sử dụng.

### Luồng cài đặt và trả quyền của manager

Sơ đồ mô tả quyết định của mã lab, không giả lập CSS parser hoặc bộ máy render. Nhánh dự phòng dùng lại nguồn CSS hiện tại, nhưng vẫn cần được quan sát dưới chính sách triển khai thật.

```mermaid
flowchart TD
  A["Nhận root và lựa chọn nhánh"] --> B{"Root thuộc đúng Document?"}
  B -->|"Không"| C["Từ chối trước khi ghi"]
  B -->|"Có"| D{"Đã có binding hoạt động?"}
  D -->|"Có"| C
  D -->|"Không"| E{"Cho phép thử shared sheet và API dùng được?"}
  E -->|"Có"| F["Thêm đúng sheet vào danh sách hiện tại"]
  F --> G{"Gán thành công?"}
  G -->|"Có"| H["Ghi binding adopted cùng quyền tháo"]
  E -->|"Không"| I["Tạo style riêng từ CSS hiện tại"]
  G -->|"Không"| I
  I --> J["Ghi binding dự phòng"]
  H --> K["Hoạt động: manager điều phối palette"]
  J --> K
  K --> L["Yêu cầu release"]
  L --> M{"Đã gỡ được đúng tài nguyên?"}
  M -->|"Không"| N["Báo chưa hoàn tất và giữ sổ binding"]
  M -->|"Có hoặc đã release"| O["Không còn binding của lượt cài"]
```

Hai thao tác khác nhau được tách ở đây: chọn nhánh thành công chỉ xác nhận đã cài tài nguyên theo hợp đồng JavaScript; nghiệm thu hình thức cần bước kiểm tra native riêng.

## 6. Ví dụ hoàn chỉnh: hai root ưu tiên chia sẻ và một root dự phòng

Lưu toàn bộ đoạn sau thành `shared-sheet-lab.html`, rồi mở trực tiếp trong trình duyệt có Shadow DOM. Không cần mạng. Trang không gửi biểu mẫu, không ghi storage và không có tải CSS ngoài.

Kết quả trình bày trong các phần sau là **kỳ vọng để tự kiểm tra**, không phải biên bản một lượt chạy trình duyệt hay công nghệ hỗ trợ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành chia sẻ stylesheet</title>
  <style>
    body { max-width: 64rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #172033; }
    button { font: inherit; padding: .45rem .75rem; margin: .2rem; }
    button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
    .controls { display: flex; flex-wrap: wrap; gap: .35rem; }
    #stage { display: grid; gap: 1rem; margin-block: 1rem; }
    #diagnostic { white-space: pre-wrap; overflow-wrap: anywhere;
      padding: .75rem; background: #f1f5f9; }
  </style>
</head>
<body>
  <h1>Ba khung, một nguồn CSS</h1>
  <p>A và B ưu tiên sheet dùng chung; C luôn thử nhánh style dự phòng.</p>
  <div class="controls" role="group" aria-label="Điều khiển phòng thực hành">
    <button type="button" id="blue">Chọn palette xanh</button>
    <button type="button" id="sand">Chọn palette cát</button>
    <button type="button" id="toggle-b">Tháo khung B</button>
    <button type="button" id="inspect">Đọc chẩn đoán</button>
  </div>
  <div id="stage"></div>
  <p id="status" role="status">Đang chuẩn bị phòng thực hành.</p>
  <h2>Chẩn đoán binding</h2>
  <pre id="diagnostic"></pre>
  <noscript>Ví dụ tương tác cần JavaScript; nội dung bài học vẫn đọc được.</noscript>
  <script>
    "use strict";

    const PALETTES = Object.freeze({
      blue: Object.freeze({ surface: "#eff6ff", border: "#1d4ed8" }),
      sand: Object.freeze({ surface: "#fff7ed", border: "#9a3412" })
    });

    function cssFor(name) {
      if (!Object.prototype.hasOwnProperty.call(PALETTES, name)) {
        throw new TypeError("Palette không được công bố.");
      }
      const palette = PALETTES[name];
      return `
        :host { display: block; color: #172033; font: inherit; }
        .panel { padding: 1rem; border: 2px solid ${palette.border};
          border-radius: .6rem; background: ${palette.surface}; }
        h2 { margin: 0 0 .5rem; font-size: 1.2rem; }
        p { margin: .45rem 0; }
        button { font: inherit; color: #172033; background: white;
          border: 1px solid #475569; border-radius: .3rem;
          padding: .4rem .65rem; }
        button:focus-visible { outline: 3px solid #7c3aed;
          outline-offset: 3px; }
        .mode { font-size: .9rem; }
      `;
    }

    function createStyleManager(doc) {
      let theme = "blue";
      let css = cssFor(theme);
      let sharedSheet = null;
      const active = new Map();

      try {
        const Sheet = doc.defaultView?.CSSStyleSheet;
        if (typeof Sheet === "function" &&
            typeof Sheet.prototype.replaceSync === "function") {
          const candidate = new Sheet();
          candidate.replaceSync(css);
          sharedSheet = candidate;
        }
      } catch {
        sharedSheet = null;
      }

      function install(root, forceFallback = false) {
        if (root.ownerDocument !== doc) {
          throw new TypeError("Manager chỉ nhận root của chính Document này.");
        }
        if (active.has(root)) {
          throw new Error("Root đã có binding của manager này.");
        }

        let record = null;
        let reason = forceFallback ? "ép dự phòng" : "API chưa sẵn sàng";
        if (!forceFallback && sharedSheet && "adoptedStyleSheets" in root) {
          try {
            const previous = Array.from(root.adoptedStyleSheets);
            const added = !previous.includes(sharedSheet);
            if (added) root.adoptedStyleSheets = [...previous, sharedSheet];
            record = { mode: "adopted", added, style: null, reason: "" };
          } catch {
            reason = "không cài được sheet vào root";
          }
        }

        if (!record) {
          const style = doc.createElement("style");
          style.textContent = css;
          root.prepend(style);
          record = { mode: "style", added: false, style, reason };
        }
        active.set(root, record);

        function release() {
          if (active.get(root) !== record) return true;
          if (record.mode === "adopted" && record.added) {
            try {
              root.adoptedStyleSheets = Array.from(root.adoptedStyleSheets)
                .filter(sheet => sheet !== sharedSheet);
            } catch {
              return false;
            }
          } else if (record.mode === "style") {
            record.style.remove();
          }
          active.delete(root);
          return true;
        }

        return Object.freeze({ mode: record.mode, reason: record.reason, release });
      }

      function setTheme(name) {
        const nextCSS = cssFor(name);
        if (name === theme) return false;
        if (sharedSheet) sharedSheet.replaceSync(nextCSS);
        for (const record of active.values()) {
          if (record.mode === "style") record.style.textContent = nextCSS;
        }
        css = nextCSS;
        theme = name;
        return true;
      }

      function snapshot() {
        let adopted = 0;
        let fallback = 0;
        for (const record of active.values()) {
          if (record.mode === "adopted") adopted += 1;
          else fallback += 1;
        }
        return Object.freeze({
          theme, installed: active.size, adopted, fallback,
          sheetCreated: sharedSheet !== null
        });
      }

      return Object.freeze({ install, setTheme, snapshot });
    }

    const managerCache = new WeakMap();
    function managerFor(doc) {
      if (!managerCache.has(doc)) {
        managerCache.set(doc, createStyleManager(doc));
      }
      return managerCache.get(doc);
    }

    const stage = document.getElementById("stage");
    const status = document.getElementById("status");
    const diagnostic = document.getElementById("diagnostic");
    const toggleB = document.getElementById("toggle-b");

    function announce(message) {
      status.textContent = message;
    }

    function startDemo() {
      if (typeof Element.prototype.attachShadow !== "function") {
        announce("Môi trường này chưa có Shadow DOM; chưa chạy phòng thực hành.");
        return;
      }
      const manager = managerFor(document);

      function createPanel(code, forceFallback = false) {
        const host = document.createElement("div");
        const root = host.attachShadow({ mode: "open" });
        const panel = document.createElement("section");
        panel.className = "panel";
        const heading = document.createElement("h2");
        heading.textContent = `Khung ${code}`;
        const countText = document.createElement("p");
        const modeText = document.createElement("p");
        modeText.className = "mode";
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = `Tăng số lượt của khung ${code}`;
        let count = 0;
        let binding = null;
        countText.textContent = "Số lượt: 0";
        button.addEventListener("click", () => {
          count += 1;
          countText.textContent = `Số lượt: ${count}`;
          announce(`Khung ${code} có ${count} lượt.`);
        });
        panel.append(heading, countText, button, modeText);
        root.append(panel);

        return Object.freeze({
          mount() {
            if (binding) return false;
            binding = manager.install(root, forceFallback);
            modeText.textContent = binding.mode === "adopted"
              ? "Nhánh: stylesheet dùng chung."
              : `Nhánh: style riêng (${binding.reason}).`;
            stage.append(host);
            return true;
          },
          unmount() {
            if (!binding) return false;
            if (!binding.release()) {
              throw new Error("Chưa trả được binding; giữ khung để kiểm tra.");
            }
            binding = null;
            host.remove();
            return true;
          },
          snapshot() { return Object.freeze({ code, count, mounted: !!binding }); }
        });
      }

      const panels = [createPanel("A"), createPanel("B"), createPanel("C", true)];
      panels.forEach(panel => panel.mount());
      const panelB = panels[1];

      function showDiagnostics() {
        diagnostic.textContent = JSON.stringify({
          styles: manager.snapshot(), panels: panels.map(panel => panel.snapshot())
        }, null, 2);
      }

      function chooseTheme(name) {
        try {
          const changed = manager.setTheme(name);
          showDiagnostics();
          announce(changed
            ? `Đã chọn palette ${name === "blue" ? "xanh" : "cát"}.`
            : "Palette này đang được dùng; không cần cập nhật lại.");
        } catch {
          announce("Không hoàn tất đổi palette; kiểm tra trước khi thao tác tiếp.");
        }
      }

      document.getElementById("blue").addEventListener("click", () => chooseTheme("blue"));
      document.getElementById("sand").addEventListener("click", () => chooseTheme("sand"));
      toggleB.addEventListener("click", () => {
        try {
          if (panelB.snapshot().mounted) panelB.unmount();
          else panelB.mount();
          toggleB.textContent = panelB.snapshot().mounted ? "Tháo khung B" : "Gắn lại khung B";
          showDiagnostics();
          announce(panelB.snapshot().mounted ? "Đã gắn lại cùng khung B." : "Đã tháo khung B.");
        } catch {
          announce("Chưa hoàn tất tháo hoặc gắn; kiểm tra chẩn đoán của trang.");
        }
      });
      document.getElementById("inspect").addEventListener("click", () => {
        showDiagnostics();
        announce("Đã cập nhật vùng chẩn đoán bên dưới.");
      });
      showDiagnostics();
      announce("Đã chuẩn bị ba khung. Có thể thử palette và nhánh dự phòng.");
    }

    startDemo();
  </script>
</body>
</html>
```

### Dữ kiện, đầu ra và quyết định thiết kế

**Đầu vào:** ba panel A/B/C, palette ban đầu `blue`, số lượt mỗi panel bằng 0, C được cấu hình `forceFallback=true`. **Sản phẩm đầu ra:** một trang HTML ngoại tuyến với ba nút đếm độc lập, điều khiển palette chung, khả năng tháo/gắn cùng instance B và một sổ chẩn đoán có `theme/installed/adopted/fallback`. Ở mọi nhánh khởi tạo thành công, sổ phải có `installed=3` và `adopted+fallback=3`; số theo từng nhánh phụ thuộc môi trường.

Ba lựa chọn thiết kế dẫn đến đầu ra đó:

1. **Cache theo Document và đóng quyền viết trong manager:** A/B có thể chia sẻ nhận dạng sheet mà không cho từng panel tùy tiện viết lại CSS toàn nhóm.
2. **Giữ cả shared sheet lẫn nguồn CSS hiện tại:** nhánh C và một root gắn lại không bị giữ palette cũ chỉ vì chúng không dùng cùng cơ chế với A/B.
3. **Tách binding khỏi instance nội dung:** tháo CSS không dựng lại nút đếm; cùng B có thể gắn lại với count cũ. Đây là cam kết về cấu trúc ứng dụng, chưa phải kết quả kiểm thử focus hoặc bộ nhớ.

**Biên cần đối chiếu:** nếu constructor hoặc thao tác nhận sheet không dùng được, đường `style` phải còn nội dung; nếu `release` adopted thất bại, `unmount` không xóa host rồi báo thành công. Manager không cung cấp giao dịch rollback cho mọi lỗi nền tảng khi đổi palette: nếu `setTheme` ném lỗi giữa chừng, thông báo chỉ nói chưa hoàn tất và người tích hợp phải kiểm tra trạng thái thực, không mặc nhiên coi mọi root đã đổi đồng bộ.

## 7. Đọc lab theo quyền sở hữu, không chỉ theo màu

### 7.1. Một sheet cho A và B, nhưng không ép mọi root cùng một nhánh

Manager thử tạo một sheet từ CSS hiện tại. Khi cài vào A và B, nó dùng cùng tham chiếu đó; khi cài vào C, nó chủ động tạo một `style`. Nếu tạo sheet không khả dụng, cả ba dùng nhánh dự phòng.

Chẩn đoán có thể là `adopted: 2, fallback: 1`, nhưng đừng ghi con số đó thành điều kiện duy nhất cho mọi môi trường. Trong môi trường không hỗ trợ, kỳ vọng hợp lệ là `adopted: 0, fallback: 3`. Nội dung và nút đếm vẫn phải có mặt.

`sheetCreated: true` chỉ báo manager đã tạo được đối tượng. Nó không khẳng định có root nhận sheet, CSS đã thắng cascade hay người dùng đã nhìn thấy viền.

### 7.2. Vì sao manager giữ cả chuỗi CSS hiện tại?

Bản `style` của C cần được cập nhật, và một root mới gắn cũng cần phiên bản mới nhất. Nếu chỉ sửa shared sheet mà quên biến `css`, trường hợp gắn lại B bằng nhánh dự phòng có thể quay về palette cũ.

Ở lab, setter chủ đề có một đầu vào hữu hạn: `blue` hoặc `sand`. `cssFor` kiểm tra tên trước khi đổi trạng thái. Hàm không ghép CSS từ một hộp nhập tự do. Chuỗi là sản phẩm của dữ liệu cố định trong mã bài học.

### 7.3. Vì sao giữ danh sách adopted cũ?

Một root có thể có sheet do phần khác của ứng dụng quản lý. Lab thêm sheet của mình vào danh sách hiện có, rồi cleanup bằng so sánh đúng tham chiếu. Nó không đọc danh sách một lần để lưu vĩnh viễn rồi khôi phục bản cũ; làm vậy có thể xóa thay đổi của chủ khác xuất hiện sau lúc cài.

Hợp đồng của lab cũng quy định mã bên ngoài không tự tháo hoặc sửa tài nguyên của manager. Giữ sheet của chủ khác không có nghĩa là hỗ trợ mọi thay đổi tùy ý vào binding nội bộ.

### 7.4. Tháo B không phải hủy instance

`unmount` trả binding rồi tháo host khỏi `stage`. Biến `panels` vẫn giữ đối tượng B, cây shadow và bộ đếm của nó. Khi gắn lại, B nhận binding mới nhưng giữ node và số lượt cũ.

Vì vậy, `installed` giảm không chứng minh bộ nhớ của B đã được thu hồi. Đây là thí nghiệm tháo/gắn có chủ đích giữ tham chiếu, không phải thí nghiệm hủy vĩnh viễn.

Một ứng dụng thật có tác vụ bất đồng bộ, observer hoặc subscription cần thêm hợp đồng cleanup của những tài nguyên đó. `adoptedStyleSheets` không quản lý chúng hộ bạn.

### 7.5. Nhánh dự phòng không làm thay đổi nội dung tương tác

Manager chỉ thay CSS; nó không gọi `replaceChildren` trên nội dung, không tạo lại nút đếm khi đổi palette và không gọi `focus`. Như vậy, mã đặt ra bất biến giữ node và số lượt. Việc quan sát focus nhìn thấy được, thứ tự Tab và lời đọc vẫn cần chạy trong trình duyệt và AT phù hợp.

Trang có một vùng `role="status"` ở ngoài ba root để báo kết quả hành động. Đoạn mã gán `textContent` vào vùng đó là ý định thông báo; không phải bằng chứng rằng mọi tổ hợp trình duyệt/trình đọc màn hình sẽ phát đúng câu ở đúng lúc.

## 8. Các nhánh cần tự đối chiếu

| Hành động | Kết quả ứng dụng cần giữ | Quan sát thêm trong trình duyệt |
| --- | --- | --- |
| Mở trang có API hoạt động | Ba binding; C dùng `style` | A/B có adopted sheet; ba khung có kiểu mong đợi |
| Chọn palette cát | Chẩn đoán đổi `theme` thành `sand`; số lượt không đổi | Cùng nhóm được đổi diện mạo, không mất focus của nút vừa bấm |
| Chọn cát lần nữa | Hàm trả nhánh không cần cập nhật lại | Không có cấu trúc mới hoặc thông báo lỗi |
| Tăng B hai lần rồi tháo | Chỉ hai binding hoạt động; B vẫn có count 2 trong snapshot | Host B không còn trong `stage` |
| Đổi xanh khi B đang tháo | Hai binding đang hoạt động nhận chủ đề mới | A và C có kiểu tương ứng |
| Gắn lại B | Ba binding; B giữ count 2 và nhận CSS hiện tại | Nút B vẫn là node của instance cũ, không bị nhân bản |
| Tạo sheet thất bại trong kiểm thử có kiểm soát | Vẫn có ba binding `style` | Cần chạy thật để xác nhận CSS dự phòng không bị chính sách triển khai chặn |
| Nhận root của Document khác | Bị từ chối trước khi manager ghi vào root | Kiểm thử tích hợp phải dùng tài liệu thực, không chỉ object giả |
| Cleanup adopted bị từ chối trong mock | `release` trả false và binding vẫn được ghi nhận | Không tự diễn giải mock này thành lỗi đang có của trình duyệt |

Những dòng cuối là cách kiểm tra logic thất bại của ứng dụng, không phải lời mời sửa prototype trong trang thật hoặc thay chính sách bảo vệ. Dùng dependency giả trong môi trường kiểm thử tách biệt nếu cần mô phỏng nhánh lỗi.

## 9. Khi mở rộng khỏi phạm vi lab

### CSS động không nên có nhiều chủ sở hữu ghi

Nếu nhiều phần của ứng dụng cùng gọi `replaceSync` trên một sheet, mỗi phần có thể xóa quy tắc mà phần khác vừa thêm. Lab không xuất raw sheet qua API công khai: bên dùng chỉ gọi `setTheme` theo hợp đồng.

Nếu phải hỗ trợ cấu hình từng instance, hãy quyết định rõ cấu hình đó nằm ở host, một sheet riêng hay trạng thái render. Không thêm tất cả cấu hình vào sheet dùng chung chỉ vì đường cập nhật đó đang thuận tiện.

### Cài CSS đồng bộ không phải chứng minh không có nhấp nháy

Lab chuẩn bị CSS và cài binding trước khi append host. Đó là thứ tự ứng dụng có thể kiểm tra. Để khẳng định không có frame sai kiểu khi tải trang thật, còn phải quan sát thời điểm tải script, quá trình render, font, CSS khác và thiết bị mục tiêu. Không dùng số lần gọi `replaceSync` để thay cho bằng chứng hình ảnh hoặc hiệu năng.

Tương tự, “ít đối tượng sheet hơn trong thiết kế” không tự suy ra nhanh hơn trong mọi trang. Nếu hiệu năng là lý do chính, so sánh cùng nội dung và số instance trong công cụ đo phù hợp; giữ số liệu thực thay vì một hệ số tăng tốc phỏng đoán.

### Chuyển Document là một hợp đồng khác

Manager của lab từ chối root không thuộc `doc` của nó. Nếu sản phẩm hỗ trợ chuyển host giữa các tài liệu, cần xác định lúc trả binding cũ, cách lấy manager mới, nơi cấp CSS chủ đề hiện tại và cách xử lý tài liệu không có `defaultView`. Không chỉ đưa cùng tham chiếu sheet từ cửa sổ cũ sang cửa sổ mới.

Cache theo tài liệu ngăn một loại dùng sai tham chiếu, nhưng không thay thế kiểm thử native adoption và thứ tự callback. Bài này không tuyên bố đã thực hiện kịch bản đó.

### Dự phòng phải có khả năng được kiểm tra

C là nhánh dự phòng chủ động, vì chờ có thiết bị cũ mới thử thường quá muộn. Tuy nhiên, ép C dùng `style` chỉ xác nhận nhánh này trong cùng môi trường đang chạy. Nó chưa tái tạo mọi giới hạn của trình duyệt cũ.

Trong sản phẩm, nên có một cách cấu hình kiểm thử hoặc kiểm thử dependency để đi qua fallback mà không phải thay code nền tảng của trình duyệt. Không để cờ kiểm thử âm thầm thay đổi chính sách bảo vệ trên website.

## 10. Kiểm thử theo từng lớp bằng chứng

Có thể kiểm tra một phần của manager bằng object giả: danh sách sheet, phần tử `style` có `textContent`, và constructor sheet giả ghi lại tham số. Kiểm thử đó trả lời liệu **mã manager** có bảo toàn danh sách, cập nhật fallback và dọn Map đúng hợp đồng hay không.

Nó không chạy CSS parser, cascade, shadow-tree styling hay bộ máy render. Màu đúng trong một object giả chỉ là chuỗi bạn tự gán vào fixture.

### Kế hoạch kiểm tra native

Ghi phiên bản trình duyệt, hệ điều hành, cách mở trang và nhánh của từng khung trước khi đối chiếu:

1. Kiểm tra nội dung, ba khung, nhánh của C và vùng chẩn đoán ban đầu.
2. Trong DevTools, đối chiếu nhận dạng sheet của A/B khi chúng cùng ở nhánh adopted; không chỉ so chuỗi CSS.
3. Chọn cát rồi xanh, quan sát kiểu tính toán và hình thức của cả ba khung.
4. Bấm nút đếm mỗi khung; xác nhận số lượt của instance khác không đổi.
5. Tăng B, tháo B, đổi palette, gắn lại B; xác nhận count và CSS hiện tại.
6. Lặp tháo/gắn B mười lần có giới hạn; kiểm tra không nhân `style` hay binding.
7. Chạy bằng Tab/Shift+Tab và kích hoạt nút bằng bàn phím; viền focus phải nhìn thấy và tác vụ tiếp tục hợp lý.
8. Kiểm tra zoom và độ rộng nhỏ; chẩn đoán dài không được làm mất đường thao tác.
9. Nếu cần lời đọc trạng thái, chạy riêng với tổ hợp AT đã chọn; ghi câu quan sát thay vì suy từ `role`.
10. Khi tích hợp vào website thật, chạy lại dưới CSP và bundle thực tế, ở cả nhánh adopted lẫn fallback.

Các mục này là **kế hoạch**, không phải kết quả đã chạy. Kiểm tra cú pháp JavaScript, phép so sánh byte hoặc assertion trên mock không đổi nhãn của chúng thành PASS cho trình duyệt hoặc AT.

### Chẩn đoán có giới hạn

`snapshot()` của manager báo sổ binding của chính nó. Nếu ai đó xóa `style` bằng DevTools hoặc sửa danh sách adopted ngoài hợp đồng, snapshot không phải trình giám sát tự phát hiện mọi sai lệch DOM. Khi điều tra, phải quan sát cả sổ và tài nguyên thực tế.

Nếu muốn đo giải phóng bộ nhớ, cần một thí nghiệm hủy thực sự, bỏ tham chiếu có chủ đích và dùng công cụ bộ nhớ. Không dùng `active.size === 0` làm bằng chứng thay thế.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao dễ hiểu sai kết quả | Hướng điều chỉnh |
| --- | --- | --- |
| Tạo sheet mới cho từng root rồi gọi đó là chia sẻ đối tượng | Chuỗi giống nhau nhưng tham chiếu khác nhau | Xác định đơn vị cache và nơi cấp cùng tham chiếu |
| Dùng sheet từ tài liệu khác vì hai trang cùng origin | Đã trộn quyền truy cập origin với điều kiện Document | Quản lý sheet theo đúng tài liệu; kiểm thử riêng việc chuyển tài liệu |
| Gán `[sheet]` mà không xem danh sách đang có | Có thể thay sheet của chủ khác | Thêm phần của mình và công bố quyền sở hữu |
| Cleanup bằng mảng rỗng | Xóa nhiều hơn binding mình cần tháo | Lọc đúng tham chiếu do lần cài quản lý |
| Chỉ sửa shared sheet | C hoặc root dự phòng mới gắn có thể lệch chủ đề | Giữ một phiên bản CSS hiện tại và cập nhật nhánh dự phòng |
| Sửa sheet toàn nhóm để đổi một instance | Những root khác nhận thay đổi ngoài ý muốn | Tách cấu hình instance khỏi nội dung chung |
| Coi `replaceSync` không ném lỗi là CSS hợp lệ hoàn toàn | CSS parser có cơ chế phục hồi, không phải schema validator | Dùng CSS tác giả kiểm soát và kiểm tra native style |
| Chờ `@import` trong constructed sheet như bộ tải phụ thuộc | Đã chọn sai cơ chế cho việc nạp CSS | Chuẩn bị nguồn theo kiến trúc triển khai; lab không có phụ thuộc từ xa |
| Chỉ kiểm tra API bằng tên thuộc tính | Chưa đi qua constructor, phương thức hoặc root thực tế | Kiểm tra đường thao tác cần dùng và có fallback |
| Bắt mọi lỗi rồi luôn báo thành công | Sổ chẩn đoán và giao diện có thể không còn khớp | Báo chưa hoàn tất, giữ trạng thái cần điều tra |
| Đổi chủ đề bằng cách dựng lại toàn bộ DOM nội bộ | Mất state, node hoặc vị trí focus không cần thiết | Tách đổi CSS khỏi cập nhật nội dung |
| Báo “không rò rỉ” vì đã giảm số binding | Instance có thể vẫn được chủ khác giữ | Giới hạn kết luận và đo bộ nhớ bằng phương pháp riêng |

## Bài thực hành

Làm trên bản sao tệp với dữ liệu hư cấu. Năm bài độc lập, tăng dần từ dự đoán trạng thái đến mở rộng và báo cáo bằng chứng; mở lại trang gốc trước bài kế tiếp. Mọi kết quả CSS, bàn phím và AT chưa chạy phải ghi rõ chưa kiểm tra, không thay bằng kết quả mock.

### Bài 1: Bảng trạng thái của hai đường CSS

Đầu vào là trang gốc, B có count 0. Lập bảng các cột `installed/adopted/fallback/theme/count B/mounted B` sau từng bước: mở trang, tăng B hai lần, chọn cát, tháo B, chọn xanh, gắn lại B. Làm hai trường hợp riêng: A/B nhận shared sheet; tất cả dùng `style`.

Đầu ra phải có đủ sáu mốc cho mỗi trường hợp, phân biệt số binding và số instance còn được giữ. Ghi bên cạnh điều nào đọc được bằng snapshot, điều nào cần quan sát native.

### Bài 2: Bảo toàn sheet của chủ khác

Dùng một fixture manager riêng, không thay prototype trình duyệt. Cho root giả có đúng `ownerDocument`, danh sách adopted ban đầu `[ownerA]` và khả năng nhận shared sheet. Cài binding, thêm `ownerB` vào cuối danh sách hiện tại, rồi release hai lần.

Đầu ra: sau cài có ba nhận dạng theo thứ tự phù hợp ở mốc thêm B; sau release còn `[ownerA, ownerB]`, số binding bằng 0, lần release thứ hai không ghi lại danh sách. Giải thích vì sao khôi phục một mảng chụp từ đầu sẽ sai.

### Bài 3: Bổ sung palette hữu hạn

Thêm palette `mint` với `surface: "#ecfdf5"`, `border: "#047857"` vào bảng hằng. Thêm nút native bên ngoài ba khung, nhãn “Chọn palette bạc hà”, gọi lại đường `chooseTheme`. Không thêm ô nhập CSS tự do.

Đầu ra: chẩn đoán có `theme="mint"`, status gọi đúng tên bạc hà thay vì cát; A/B và C cùng nguồn palette; count và nhận dạng nút không đổi. Tháo B, chọn mint, gắn lại B để đối chiếu phiên bản CSS mới. Ghi riêng việc còn phải kiểm tra tương phản, focus và render thật.

### Bài 4: Cài trùng, sai tài liệu và phục hồi

Trong hai fixture độc lập, đếm thao tác ghi vào setter `adoptedStyleSheets` và số lần tạo `style`.

- Fixture A: cài root đúng tài liệu một lần; gọi install lần hai khi binding cũ còn sống.
- Fixture B: manager chưa có binding; nhận root giả có `ownerDocument` khác.

Đầu ra: lỗi cụ thể và số binding/ghi trước-sau ở hai nhánh bị từ chối; sau đó chứng minh một root đúng tài liệu có thể cài lại sau release hợp lệ. Không dùng fixture để kết luận native cùng-origin đã đủ điều kiện.

### Bài 5: Báo cáo nghiệm thu có giới hạn

Giả sử mới chạy kiểm tra cú pháp và unit test manager, chưa mở trang trên trình duyệt mục tiêu. Viết báo cáo ngắn gồm phạm vi đã chạy, loại kết quả ứng dụng có thể xác nhận, phần chưa biết và ba bước tiếp theo. Thêm tiêu chí chặn phát hành nếu native fallback không hiển thị hoặc đường bàn phím không dùng được.

Không viết “đúng trên mọi trình duyệt”, “AT đọc tốt” hoặc “không rò rỉ”. Một lượt native về sau phải là bằng chứng mới kèm môi trường, không sửa lịch sử unit test thành kết quả render.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án 1

Với A/B nhận shared sheet, bảng dự đoán là:

| Mốc | installed | adopted | fallback | theme | count B | mounted B |
| --- | --- | --- | --- | --- | --- | --- |
| Mở trang | 3 | 2 | 1 | blue | 0 | true |
| Tăng B hai lần | 3 | 2 | 1 | blue | 2 | true |
| Chọn cát | 3 | 2 | 1 | sand | 2 | true |
| Tháo B | 2 | 1 | 1 | sand | 2 | false |
| Chọn xanh | 2 | 1 | 1 | blue | 2 | false |
| Gắn lại B | 3 | 2 | 1 | blue | 2 | true |

Với tất cả dùng `style`, giữ nguyên installed/theme/count/mounted theo từng hàng; adopted luôn 0, fallback lần lượt là 3, 3, 3, 2, 2, 3. B không bị tạo lại nên count không về 0. Snapshot cung cấp sổ ứng dụng; bảng không chứng minh viền đã được vẽ, focus được giữ hay AT đã đọc status.

### Đáp án 2

Có thể chạy fixture sau trong Console của **bản sao lab gốc đã tải**, nơi `createStyleManager` và `cssFor` có sẵn. Đây là object giả trong IIFE riêng, không can thiệp prototype hoặc stylesheet của trang:

```js
(() => {
  class SheetFixture {
    replaceSync(text) { this.text = text; }
  }
  const doc = {
    defaultView: { CSSStyleSheet: SheetFixture },
    createElement() { throw new Error("Fixture này không đi nhánh style."); }
  };
  const ownerA = Object.freeze({ owner: "A" });
  const ownerB = Object.freeze({ owner: "B" });
  let sheets = [ownerA];
  let writes = 0;
  const root = {
    ownerDocument: doc,
    get adoptedStyleSheets() { return sheets; },
    set adoptedStyleSheets(value) {
      writes += 1;
      sheets = Array.from(value);
    }
  };
  function check(ok, message) {
    if (!ok) throw new Error(message);
  }
  const manager = createStyleManager(doc);
  const binding = manager.install(root);
  const shared = sheets[1];
  check(binding.mode === "adopted", "Cần đi nhánh adopted.");
  check(shared instanceof SheetFixture, "Thiếu nhận dạng sheet manager.");
  sheets.push(ownerB);
  check(sheets.length === 3 && sheets[0] === ownerA &&
    sheets[2] === ownerB, "Sai thứ tự sau khi thêm chủ B.");
  check(binding.release() === true, "Release đầu phải thành công.");
  check(sheets.length === 2 && sheets[0] === ownerA &&
    sheets[1] === ownerB, "Đã mất sheet của chủ khác.");
  check(manager.snapshot().installed === 0, "Sổ binding chưa được dọn.");
  const afterFirstRelease = writes;
  check(binding.release() === true && writes === afterFirstRelease,
    "Release lần hai không được ghi lại.");
  return { passed: true, installed: manager.snapshot().installed, writes };
})();
```

Lọc theo tham chiếu từ **danh sách hiện tại** giữ được ownerB đến sau. Khôi phục `[ownerA]` đã chụp lúc cài sẽ xóa B. SheetFixture chỉ ghi chuỗi; việc fixture nhận nó không chứng minh một CSSStyleSheet thật hợp lệ hoặc được native root nhận.

### Đáp án 3

Trong khai báo `PALETTES`, thêm entry sau và dấu phẩy phù hợp giữa các entry:

```js
mint: Object.freeze({ surface: "#ecfdf5", border: "#047857" })
```

Thêm nút cùng nhóm control, với ID mới duy nhất:

```html
<button type="button" id="mint">Chọn palette bạc hà</button>
```

Bên trong `startDemo`, gắn listener cạnh hai listener chọn palette hiện có:

```js
document.getElementById("mint").addEventListener("click", () => chooseTheme("mint"));
```

Nhánh status cũ dùng biểu thức “blue thì xanh, còn lại cát”, nên phải sửa riêng phần tên hiển thị. Trong `chooseTheme`, sau khi setTheme trả về, tạo bảng nhãn hữu hạn và dùng nó thay biểu thức hai lựa chọn:

```js
const paletteLabels = { blue: "xanh", sand: "cát", mint: "bạc hà" };
announce(changed
  ? `Đã chọn palette ${paletteLabels[name]}.`
  : "Palette này đang được dùng; không cần cập nhật lại.");
```

Không thêm đường CSS riêng cho C: vòng lặp cập nhật fallback trong manager đã dùng nextCSS từ cùng cssFor. Gọi mint lần hai phải đi nhánh không cập nhật; count vẫn giữ. Chưa thể kết luận tương phản hoặc chất lượng focus từ mã màu và số assertion, dù các token đầu vào đã đúng.

### Đáp án 4

Fixture A, nếu lần cài đầu dùng adopted: sau lần đầu installed=1 và số ghi danh sách=1. Lần cài trùng ném Error với thông điệp root đã có binding; installed vẫn 1, số ghi vẫn 1, không tạo style. Nếu cố ý chạy fixture fallback thì ghi adopted có thể là 0, nhưng số lần tạo style không được tăng ở lần install trùng.

Fixture B ném TypeError về Document trước khi tạo binding hoặc ghi vào root: installed=0, số ghi và số style mới đều 0. Guard ownerDocument của mã ứng dụng được kiểm tra bằng nhận dạng object, không phải URL hoặc origin.

Với fixture A adopted, release thành công lọc sheet manager, installed về 0 và tăng số ghi lên 2. Install lại root đó tạo binding mới, installed=1 và số ghi lên 3. Sau cùng release để fixture không giữ binding. Lỗi bị từ chối không phải trạng thái thất bại vĩnh viễn của root; quyền cài lại phụ thuộc binding cũ đã được trả thật sự.

### Đáp án 5

Một mẫu báo cáo phù hợp:

- **Đã chạy:** cú pháp JavaScript và unit test với constructor sheet, root, style giả; ghi đúng lệnh/môi trường và kết quả quan sát thực.
- **Có thể kết luận:** trong những ca đã chạy, manager bảo toàn sheet của chủ khác, cập nhật chuỗi fallback hiện tại và giữ binding khi release bị từ chối. Không mở rộng sang ca chưa chạy.
- **Chưa xác nhận:** CSS parser/cascade, bố cục, native same-document restriction, focus/Tab, lời đọc AT, chính sách triển khai và giải phóng bộ nhớ.
- **Ba bước tiếp:** chạy lab ở nhánh adopted và forced fallback trên trình duyệt mục tiêu; chạy chuỗi thao tác bằng bàn phím cùng AT nếu nằm trong phạm vi; kiểm tra lại bundle/CSP thực tế và thực hiện phép đo bộ nhớ riêng nếu sản phẩm có yêu cầu.
- **Chặn phát hành:** fallback không có kiểu/nội dung sử dụng được hoặc một tác vụ bàn phím thất bại phải được xử lý và hồi quy trước khi ghi đạt phạm vi đó.

Một số assertion cao không bù được một lớp bằng chứng còn trống. Báo cáo phải nói rõ điều kiện và phạm vi, không đổi tên unit test thành thử nghiệm hiển thị.

</details>

## Câu hỏi tự kiểm tra

1. Hai phần tử style có cùng textContent có chứng minh chúng chia sẻ cùng một CSSStyleSheet không? Phân biệt nguồn CSS và nhận dạng đối tượng có ích gì?
2. Nếu tài liệu không có defaultView hoặc việc nhận sheet thất bại, dùng style dự phòng có tự bảo đảm giao diện hợp lệ dưới mọi CSP không?
3. Vì sao replaceSync không ném lỗi chưa đủ để coi toàn bộ CSS đầu vào hợp lệ?
4. Sheet adopted được xếp trong thứ tự stylesheet của root có đồng nghĩa mọi quy tắc của nó đều thắng không?
5. Vì sao WeakMap theo Document không tự chứng minh manager không giữ root đã tháo?
6. C luôn dùng nhánh style giúp kiểm tra điều gì, và còn thiếu gì để kết luận hỗ trợ một WebView cũ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Cùng chuỗi là cùng nguồn hoặc cùng nội dung, không phải cùng nhận dạng sheet; nhận dạng quyết định một lần manager thay đối tượng chung sẽ tác động nhóm root nào.
2. Không. Nhánh dự phòng là đường cài CSS khác; website vẫn phải cho phép nó theo chính sách thực tế, và kiểu hiển thị còn cần được quan sát. Không nới CSP chỉ để chuyển một demo sang trạng thái trông như đạt.
3. CSS có quy tắc phân tích và phục hồi lỗi; một phần không dùng được có thể bị bỏ mà lời gọi vẫn hoàn tất. Dùng nguồn tác giả kiểm soát và kiểm tra rule/kiểu tính toán trong môi trường native thay vì coi phương thức là validator.
4. Không. Thứ tự stylesheet chỉ là một phần của cascade; origin, độ quan trọng, layer, selector và các điều kiện liên quan vẫn phải được xét trong ngữ cảnh tương ứng.
5. WeakMap không giữ khóa Document theo kiểu Map thông thường, nhưng active Map bên trong manager vẫn giữ root đang có binding. Nếu bên dùng còn giữ manager và không release, sổ tài nguyên có thể vẫn giữ root; số binding cũng chưa phải phép đo bộ nhớ.
6. C buộc đường cập nhật style riêng hoạt động ngay trên môi trường hiện tại, kể cả khi A/B dùng adopted. Nó chưa tái tạo engine cũ, CSP, hỗ trợ Shadow DOM, render, bàn phím hoặc AT của WebView mục tiêu; cần kiểm tra môi trường đó riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Đơn vị cache là Document và constructor sheet lấy từ ngữ cảnh phù hợp, không chỉ so origin/URL.
- [ ] Bảng hỗ trợ được ghi rõ là dữ liệu tham khảo, không thay kiểm thử thiết bị và phiên bản mục tiêu.
- [ ] Quyền viết shared sheet tập trung tại manager; cấu hình riêng không vô tình đổi cả nhóm.
- [ ] Cài binding giữ các sheet có sẵn và từ chối cài trùng trước khi tạo tài nguyên.
- [ ] Cleanup đọc danh sách hiện tại, chỉ tháo tham chiếu mình quản lý và release lặp không phá trạng thái.
- [ ] Khi cleanup thất bại, sổ binding và thông báo không giả vờ đã hoàn tất unmount.
- [ ] Đổi palette cập nhật cả shared sheet và style dự phòng; root gắn lại nhận CSS hiện tại.
- [ ] CSS trong ví dụ là dữ liệu hằng hữu hạn, không tải URL, không nhận chuỗi CSS nhập tự do.
- [ ] Thử chuỗi tăng B, tháo B, đổi palette và gắn lại, giữ nguyên count và node nút.
- [ ] Kiểm tra native CSS/cascade, forced fallback và bundle/CSP thật; không suy từ mock hoặc replaceSync thành công.
- [ ] Kiểm tra Tab/Shift+Tab, focus nhìn thấy và AT theo phạm vi đã chọn; ghi đúng phần chưa chạy.
- [ ] Báo cáo tách sổ binding, thời gian render và phép đo bộ nhớ; không suy ra tăng tốc hay hết rò rỉ từ số đối tượng.

## 11. Điều cần giữ lại

Chọn `adoptedStyleSheets` khi quyền chia sẻ đối tượng, phạm vi tài liệu và chủ sở hữu cập nhật đều rõ. Nhánh `style` có thể giữ hành vi sử dụng được, nhưng phải được cập nhật và kiểm tra như một đường triển khai thật.

Trong lab, cùng nguồn CSS, cùng trạng thái palette và cùng hợp đồng cleanup quan trọng hơn việc buộc mọi root đi qua cùng API. Khi cần chứng minh kiểu hiển thị, cascade, bàn phím hoặc AT, hãy chuyển từ sổ JavaScript sang quan sát đúng lớp bằng chứng.

## Tài liệu tham khảo

- [CSSWG CSSOM — adoptedStyleSheets](https://drafts.csswg.org/cssom/#dom-documentorshadowroot-adoptedstylesheets): nguồn thuật toán nhận sheet và điều kiện tài liệu; đây là Editor’s Draft, cần đối chiếu lại khi triển khai tính năng mới.
- [MDN — ShadowRoot.adoptedStyleSheets](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/adoptedStyleSheets): đối chiếu hình thức API, chia sẻ sheet và bảng tương thích.
- [MDN browser compatibility data — ShadowRoot](https://github.com/mdn/browser-compat-data/blob/main/api/ShadowRoot.json): dữ liệu phiên bản hỗ trợ; không thay kiểm thử thiết bị của sản phẩm.
- [MDN — CSSStyleSheet.replaceSync](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleSheet/replaceSync): cách thay nội dung đồng bộ và giới hạn phân tích CSS.
- [MDN — CSSStyleSheet.replace](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleSheet/replace): đối chiếu biến thể bất đồng bộ trước khi đưa vào coordinator thực tế.
- [WHATWG HTML — the style element](https://html.spec.whatwg.org/multipage/semantics.html#the-style-element): cơ chế nền tảng của nhánh `style` dự phòng.
- [CSSWG CSS Cascade Level 5 — cascade sorting](https://drafts.csswg.org/css-cascade-5/#cascade-sorting): kiểm tra thứ tự ưu tiên khi nhiều quy tắc cạnh tranh, không suy từ vị trí sheet đơn thuần.
