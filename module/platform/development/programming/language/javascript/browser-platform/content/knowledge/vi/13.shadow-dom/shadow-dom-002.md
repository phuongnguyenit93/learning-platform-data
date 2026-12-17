# Phân biệt light DOM, shadow tree và composed tree

> **Trọng tâm bài học:** Phân biệt quyền sở hữu node trong light DOM và shadow tree với cách ghép nội dung qua slot, rồi chọn đúng phép quan sát cho từng câu hỏi. **Nguyên tắc cốt lõi:** Không dùng một hình “composed tree” để thay thế đồng thời cha DOM, flat tree CSS, đường đi sự kiện và cây tiếp cận; mỗi kết luận cần bằng chứng của đúng lớp.

## Mục tiêu học tập

- Xác định node do trang cung cấp và node do component tạo trong shadow root.
- Dùng `getRootNode()`, `host`, `assignedSlot` và các phương thức của slot để trả lời những câu hỏi khác nhau.
- Giải thích vì sao việc phân phối vào slot không đổi `parentNode` và không nhân bản node.
- Đọc một hình ghép nội dung mà không coi nó là kết quả của `querySelector`.
- Tách flat tree phục vụ CSS khỏi đường đi sự kiện và cây tiếp cận.
- Lập kiểm thử có quan sát cụ thể, không dùng kết quả mô phỏng để khẳng định hành vi trình duyệt hoặc trình đọc màn hình.

Khi một thẻ hiển thị nội dung qua `slot`, có ba câu hỏi rất dễ bị nhập làm một: node đang thuộc cây DOM nào, nội dung được ghép để hiển thị ở đâu, và sự kiện đi qua những đối tượng nào. Cùng một dòng chữ có thể nằm trong light DOM, xuất hiện ở giữa khung của shadow tree và được nhắc tới trong đường đi sự kiện. Nó không vì thế trở thành ba node.

Bài này dùng một khung bài học ngoại tuyến để quan sát từng quan hệ bằng đúng API. Đích đến không phải là thuộc một hình vẽ duy nhất, mà là chọn được mô hình phù hợp trước khi viết truy vấn, CSS, xử lý sự kiện hay kiểm tra khả năng tiếp cận.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết cách tạo phần tử, đọc `parentNode`, dùng `querySelector`, đăng ký listener và phân biệt phần tử với text node. Bạn không cần framework, máy chủ, tài khoản hoặc dữ liệu thật.

Phạm vi của lab là một shadow root `open`, cơ chế slot theo tên mặc định, không có shadow root lồng nhau và không dùng `slotAssignment: "manual"`. Việc giới hạn như vậy giúp từng quan hệ có thể đối chiếu được. Đây không phải bộ duyệt mọi biến thể của Shadow DOM.

## 2. Ba mô hình trả lời ba loại câu hỏi

### Light DOM: nội dung do bên sử dụng đặt dưới host

Trong cách nói khi viết component, light DOM thường chỉ những node mà trang đặt làm con của host. Ví dụ trang cung cấp tên và mô tả cho một khung bài học. Host là phần tử được gắn shadow root, không nhất thiết là custom element.

Không nên định nghĩa light DOM là “mọi thứ nằm ngoài mọi shadow root”. Trong cấu trúc lồng nhau, host có thể ở trong shadow tree của component khác. Vì vậy khi nói “nội dung light của component”, hãy chỉ rõ host đang xét. [DOM Standard — Shadow tree](https://dom.spec.whatwg.org/#shadow-trees)

### Shadow tree: cây node riêng có gốc là ShadowRoot

Component có thể tạo cấu trúc khung, nút nội bộ và các slot trong shadow root. Quan hệ host–shadow root không phải một cạnh `parentNode` thông thường. Việc thấy khối `#shadow-root` thụt dưới host trong DevTools không có nghĩa `host.children` chứa một ShadowRoot.

Một shadow root cũng không phải phần tử HTML vô hình có tên `shadow-root`. Nó là đối tượng `ShadowRoot`, là một loại `DocumentFragment`, có liên kết `host` riêng.

### Composed tree: phải nói rõ đang dùng nghĩa nào

Trong bài viết hoặc sơ đồ nhập môn, “composed tree” thường diễn tả nội dung sau khi phối hợp phần khung shadow với nội dung được truyền qua slot. Cụm từ ấy có ích để hình dung, nhưng quá mơ hồ để quyết định API.

Trong tài liệu chuẩn CSS hiện hành, mô hình cần tra cho việc ghép phục vụ CSS là **flattened element tree**, thường gọi **flat tree**. Tài liệu CSS Scoping của bản thảo biên tập đã được đổi tên thành **CSS Shadow Module Level 1**. Khi tra cứu, dùng đúng mục “Flattening the DOM into an Element Tree”, không dựa vào sơ đồ cũ về nhiều shadow root hoặc điểm phân phối đời trước. Đây vẫn là tài liệu bản thảo, không phải lời hứa mọi tính năng mới trong cùng tài liệu đã được triển khai. [CSSWG — CSS Shadow, flat tree](https://drafts.csswg.org/css-shadow-1/#flat-tree)

Bài này dùng “hình ghép nội dung” khi giải thích trực giác; dùng “flat tree” khi nói tới mô hình CSS; và dùng “đường đi sự kiện” khi nói tới `composedPath()`. Không dùng ba tên đó thay thế lẫn nhau.

### Sơ đồ chọn phép quan sát

```mermaid
flowchart TD
  A["Gặp một node hoặc nội dung hiển thị"] --> B{"Cần trả lời điều gì?"}
  B -->|"Quyền sở hữu node"| C["Đọc parentNode và getRootNode"]
  C --> D["Truy vấn từ document, host hoặc root phù hợp"]
  B -->|"Nội dung vào điểm tiếp nhận nào"| E["Đọc assignedSlot và danh sách của slot"]
  E --> F{"Có node được gán trực tiếp?"}
  F -->|"Có"| G["Đối chiếu identity và tên slot"]
  F -->|"Không"| H["Kiểm tra fallback và text node"]
  G --> I["Quan sát ghép và CSS trong trình duyệt"]
  H --> I
  B -->|"Một lần kích hoạt đi qua đâu"| J["Chụp target, currentTarget và path trong listener"]
  B -->|"Tên, vai trò và trải nghiệm hỗ trợ"| K["Kiểm tra Accessibility và hành trình AT"]
  D --> L["Ghi kết luận hẹp theo loại bằng chứng"]
  I --> L
  J --> L
  K --> L
```

Sơ đồ là quy trình chẩn đoán của bài, không phải bản vẽ cây do trình duyệt trả về. Các nhánh có thể cần chạy cùng nhau, nhưng một kết quả ở nhánh DOM không thay cho một quan sát ở nhánh CSS hoặc AT.

| Bạn đang hỏi gì? | Mô hình cần xem | Bằng chứng phù hợp trong lab |
| --- | --- | --- |
| Ai là cha DOM của tiêu đề? | Cây node gốc | `title.parentNode` |
| Tiêu đề đang được phân phối vào đâu? | Quan hệ gán slot | `title.assignedSlot` |
| Cấu trúc khung do component tạo ở đâu? | Shadow tree | Truy vấn từ biến `root` |
| Khi phối hợp khung và nội dung, chữ xuất hiện ở vị trí nào? | Ghép nội dung, rồi kiểm tra CSS/hiển thị | Slot tương ứng và quan sát trang |
| Khi bấm một nút, listener này thấy target nào? | Cơ chế dispatch/retarget của sự kiện cụ thể | `event.target` tại listener đó |
| Những đối tượng nào nằm trong đường đi của lần dispatch? | Đường đi sự kiện | Chụp `event.composedPath()` ngay trong listener |
| Người dùng công nghệ hỗ trợ nhận được tên và vai trò nào? | Cây tiếp cận và hành vi tổ hợp trình duyệt/AT | Accessibility inspector và kiểm thử AT thật |

Một lỗi debug thường gặp là cầm bằng chứng ở cột cuối của một hàng để kết luận cho hàng khác. “Tôi nhìn thấy nút” không chứng minh nút là con DOM của slot. “Có listener chạy” không chứng minh nút được đọc đúng tên.

## 3. Một node, hai kiểu quan hệ không được trộn

Xem cấu trúc rút gọn sau. Ký hiệu `--host-->` là liên kết đặc biệt, không phải cha–con DOM.

```text
Document
└─ div#host
   ├─ span#title [slot="title"]
   ├─ p#summary
   ├─ button#lightAction
   └─ p#unmatched [slot="not-present"]

div#host --host--> ShadowRoot
                  └─ section
                     ├─ h2
                     │  └─ slot[name="title"]
                     │     └─ span#fallbackTitle
                     ├─ div
                     │  └─ slot (mặc định)
                     └─ button#internalAction
```

Khi `title` được gán cho slot tên `title`:

- `title.parentNode` vẫn là `host`.
- `title` vẫn là đối tượng cũ mà trang đã tạo.
- `title.assignedSlot` trỏ tới slot trong shadow root.
- `root.querySelector("#title")` không vì có gán slot mà tìm thấy `title`.
- `host.querySelector("#internalAction")` cũng không tìm được nút nội bộ.

Đó không phải sự bất nhất của trình duyệt. Các phép truy vấn đang làm việc trên những quan hệ khác nhau.

### Phân phối không phải di chuyển hoặc clone

Nếu dùng `append()` để chuyển node sang cha khác, bạn thực sự đổi cây DOM. Nếu dùng `cloneNode()`, bạn tạo node khác. Gán slot không phải hai việc đó. Nó không làm các listener đã gắn vào node trở thành listener của một bản sao.

Điểm này có giá trị thực tế: trang tiếp tục giữ quyền quản lý nội dung light đã cung cấp. Component quản lý khung và các điểm tiếp nhận; không cần rút node của trang khỏi host chỉ để nó xuất hiện trong khung.

### Không phải mọi node có thuộc tính slot đều được phân phối như bạn nghĩ

Với cơ chế gán theo tên của lab, các phần tử được xét để phân phối là con trực tiếp thích hợp của host. Đặt `slot="title"` lên một cháu nằm sâu trong một wrapper không biến cháu đó thành con trực tiếp. Khi một wrapper được gán, phần nội dung trong wrapper đi cùng cấu trúc của chính nó; nó không trở thành các phần tử được gán độc lập.

Text node cũng có thể tham gia phân phối; comment không phải slottable. Vì vậy `assignedNodes()` và `assignedElements()` có thể có độ dài khác nhau. HTML thụt dòng thường tạo các text node khoảng trắng ở slot mặc định. Đừng kết luận “không có nội dung” chỉ vì mảng phần tử rỗng. [HTML Standard — HTMLSlotElement](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element)

## 4. Flat tree giúp đọc việc ghép, không sửa cây DOM

Với dữ kiện phía trên, có thể dùng hình dưới để đọc quan hệ ghép của lab. Hình cố ý bỏ style node và text node khoảng trắng để ngắn. Slot vẫn được giữ trong hình; không suy từ việc nó thường không có hộp hiển thị riêng rằng nó không tồn tại trong mô hình CSS.

```text
div#host
└─ section
   ├─ h2
   │  └─ slot[name="title"]
   │     └─ span#title
   ├─ div
   │  └─ slot (mặc định)
   │     ├─ p#summary
   │     └─ button#lightAction
   └─ button#internalAction

Không nằm trong nhánh ghép hiện tại:
- span#fallbackTitle: đã có nội dung được gán cho slot tiêu đề
- p#unmatched: không có slot mang tên "not-present"
```

Đây không phải cây mà bạn lấy được bằng cách gọi `host.childNodes` rồi đệ quy. Cũng không phải một mảng do API `getComposedTree()` trả về; trình duyệt không cung cấp một phương thức chuẩn phổ quát như vậy để trả về toàn bộ flat tree.

Trong mô hình CSS, cây ghép còn liên quan tới kế thừa và xây dựng hộp. Các selector vẫn có quy tắc phạm vi cây riêng. `display: contents`, `display: none`, pseudo-element và layout là các chủ đề khác; một hình flat tree không phải ảnh chụp tất cả hộp được vẽ. [CSSWG — Shadow trees and the cascade](https://drafts.csswg.org/css-shadow-1/#flat-tree)

Một phép thử tư duy tốt:

1. Nếu chỉ đổi `title.slot` từ `"title"` thành `""`, cạnh `host → title` trong cây DOM vẫn giữ nguyên.
2. Quan hệ `assignedSlot` đổi từ slot tiêu đề sang slot mặc định.
3. Vị trí xuất hiện của chữ trong khung đổi.
4. Fallback của slot tiêu đề có cơ hội được dùng.
5. Không bước nào đòi hỏi tạo lại hoặc chuyển cha của `title`.

Đừng rút gọn bước 4 thành “slot trống khi assignedElements rỗng”. Fallback xét theo nội dung được gán phù hợp, không theo việc có phần tử nhìn thấy hay không. Một text node khoảng trắng được gán có thể là nguyên nhân khiến fallback không xuất hiện như dự tính.

## 5. Bảng API: kết quả phải gắn với câu hỏi

Trong bảng này, `internal` là nút nội bộ, `title` là span light DOM, `root` là shadow root `open`, và host đang được nối vào tài liệu.

| Biểu thức | Kỳ vọng ở trạng thái ban đầu của lab | Điều nó không chứng minh |
| --- | --- | --- |
| `title.parentNode === host` | `true` | Không cho biết title được phân phối vào slot nào |
| `title.getRootNode() === document` | `true` | Không có nghĩa title không được gán vào shadow slot |
| `internal.getRootNode() === root` | `true` | Không cho biết node đang được vẽ hoặc AT đang đọc gì |
| `internal.getRootNode({ composed: true }) === document` | `true` | Không trả về một “composed tree” |
| `root.parentNode === null` | `true` | Không có nghĩa root không gắn với host |
| `root.host === host` | `true` | Không biến host thành `parentNode` của root |
| `host.contains(title)` | `true` | Không cho biết title có nằm trong nội dung ghép hiện tại |
| `host.contains(internal)` | `false` | Không có nghĩa internal không kết nối với trang |
| `root.contains(title)` | `false` | Không phủ nhận quan hệ gán slot |
| `internal.isConnected` | `true` | Không cho biết nó có visible, focusable hay accessible |
| `root.querySelector("#title")` | `null` | Không có nghĩa nội dung title đã mất |
| `document.querySelector("#internalAction")` | `null` | Không phải phép kiểm tra toàn bộ mọi cây của trang |

`getRootNode({ composed: true })` tìm gốc theo quan hệ shadow-including. Nếu tách cả host khỏi tài liệu, kết quả của một node nội bộ có thể là chính host tách rời, không phải `document`. Từ `composed` trong tên tùy chọn không có nghĩa API liệt kê các slot, hộp CSS hoặc đường đi sự kiện. [DOM Standard — Node](https://dom.spec.whatwg.org/#dom-node-getrootnode)

Với root `closed`, một số bề mặt quan sát như `host.shadowRoot` hoặc `assignedSlot` từ bên ngoài có quy tắc khác. Lab không dùng chế độ đó. Đừng lấy bảng cho `open` rồi phát biểu như quy luật của mọi chế độ. `open` và `closed` cũng không phải cơ chế phân quyền cho dữ liệu nhạy cảm.

## 6. Ví dụ hoàn chỉnh: một khung, nhiều cách quan sát

### Dữ kiện và mục tiêu

Trang cung cấp tiêu đề, mô tả, nút light và một đoạn có tên slot không tồn tại. Khung shadow cung cấp một heading có slot tiêu đề, một vùng slot mặc định và một nút nội bộ.

Ta cần trả lời được bốn việc riêng:

- Nội dung light còn thuộc cha DOM nào sau khi được phân phối?
- Nút nội bộ có thể kết nối với tài liệu dù `document.querySelector` không tìm ra nó không?
- Đổi tên slot làm thay đổi vị trí ghép và fallback ra sao?
- Một click thật ở hai nút khác nguồn tạo target và đường đi sự kiện khác nhau như thế nào?

### Đầu ra và các biên cần nghiệm thu

Sản phẩm của lab là **một tệp HTML độc lập** có khung nội dung, năm nút điều khiển, báo cáo JSON và nhật ký tối đa 12 dòng. Báo cáo cấu trúc, status và nhật ký phản ánh đúng loại thay đổi mà mỗi phần phụ trách; mã không tự chuyển focus và không gửi dữ liệu đi nơi khác.

| Dữ kiện / hành động | Đầu ra cần đối chiếu | Giới hạn kết luận |
| --- | --- | --- |
| Tải mới với title và một đoạn có slot không khớp | Title giữ cha host; đoạn không khớp vẫn tìm được từ document | Chưa xác nhận tên truy cập hoặc vị trí focus |
| Chuyển title sang slot mặc định rồi chuyển lại | Identity/cha DOM giữ nguyên; heading chuyển giữa fallback và title | Cần nhìn trang để xác nhận hiển thị thực tế |
| Chỉ sửa chữ bên trong title | Báo cáo vẫn chỉ cùng phần tử title | Không yêu cầu một slotchange cho mọi text mutation |
| Môi trường thiếu API đã kiểm tra | Các nút điều khiển bị disabled và status nêu rõ lab chưa chạy | Không đánh dấu PASS native Shadow DOM |
| Nhật ký vượt 12 mục | Xóa mục cũ nhất, giữ 12 mục mới nhất | Đây là chính sách dữ liệu của lab, không phải giới hạn của browser |

Bốn phần “Vì sao” sau mã là các quyết định thiết kế độc lập: cô lập quan hệ cây bằng host div; giữ điều khiển gốc; thay assignment thay vì chuyển node; tách log chẩn đoán khỏi thông báo ngắn. Khi mở rộng lab, giữ các quyết định ấy hoặc ghi rõ hợp đồng mới.

Chép nguyên khối sau thành một tệp HTML và mở cục bộ. Không có request mạng, storage, dữ liệu cá nhân, thư viện ngoài hay gửi biểu mẫu. Mỗi lần tải mới chỉ tạo một shadow root cho host này; không chạy lại riêng đoạn tạo root trên cùng host trong Console.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát các cây trong Shadow DOM</title>
  <style>
    body {
      max-width: 64rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172033;
      background: #fff;
    }
    button { font: inherit; margin: .2rem; padding: .45rem .7rem; }
    button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
    .tools { margin: 1rem 0; }
    pre { overflow: auto; padding: 1rem; background: #f1f5f9; }
    #host { margin: 1.5rem 0; }
    #lightAction { border: 2px dashed #2563eb; }
    #events { overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <main>
    <h1>Quan sát light DOM và shadow tree</h1>
    <p>
      Đọc báo cáo cấu trúc, rồi bấm hai nút trong khung để so sánh
      nhật ký sự kiện. Nhật ký không tự chuyển tiêu điểm.
    </p>

    <div class="tools" aria-label="Điều khiển thí nghiệm">
      <button id="toggleTitle" type="button">Đưa tiêu đề về slot mặc định</button>
      <button id="renameTitle" type="button">Đổi chữ tiêu đề tại chỗ</button>
      <button id="toggleExtra" type="button">Cho đoạn chưa được gán vào slot mặc định</button>
      <button id="inspect" type="button">Đọc lại cấu trúc</button>
      <button id="clearEvents" type="button">Xóa nhật ký</button>
    </div>

    <div id="host">
      <span id="title" slot="title">Kế hoạch học DOM</span>
      <p id="summary">Mô tả này do trang cung cấp trong light DOM.</p>
      <button id="lightAction" type="button">Nút light DOM</button>
      <p id="unmatched" slot="not-present">Đoạn vẫn có trong DOM nhưng chưa có slot phù hợp.</p>
    </div>

    <p id="status" role="status"></p>
    <h2>Báo cáo cấu trúc</h2>
    <p>Báo cáo là dữ liệu để đọc khi cần, không phải vùng live nhiều dòng.</p>
    <pre id="report"></pre>
    <h2>Nhật ký quan sát click và slotchange</h2>
    <ol id="events"></ol>
    <noscript>Hãy bật JavaScript để chạy thí nghiệm. Nội dung light vẫn có trong trang.</noscript>
  </main>

  <script>
    (() => {
      "use strict";

      const byId = (id) => document.getElementById(id);
      const host = byId("host");
      const title = byId("title");
      const unmatched = byId("unmatched");
      const report = byId("report");
      const status = byId("status");
      const events = byId("events");
      const toggleTitle = byId("toggleTitle");
      const renameTitle = byId("renameTitle");
      const toggleExtra = byId("toggleExtra");
      const inspectButton = byId("inspect");
      const clearEvents = byId("clearEvents");

      const required =
        typeof host.attachShadow === "function" &&
        typeof host.getRootNode === "function" &&
        typeof HTMLSlotElement !== "undefined" &&
        typeof HTMLSlotElement.prototype.assignedElements === "function" &&
        typeof Event.prototype.composedPath === "function";

      if (!required) {
        status.textContent = "Môi trường thiếu API cần thiết; thí nghiệm chưa chạy.";
        for (const button of [
          toggleTitle, renameTitle, toggleExtra, inspectButton, clearEvents
        ]) {
          button.disabled = true;
        }
        return;
      }

      const root = host.attachShadow({ mode: "open" });

      // Markup sau là hằng số do tác giả kiểm soát, không ghép đầu vào bên ngoài.
      root.innerHTML = `
        <style>
          :host { display: block; }
          section { border: 2px solid #64748b; border-radius: .6rem; padding: 1rem; }
          h2 { margin-top: 0; }
          slot[name="title"] { color: #8b1e54; }
          .body { padding: .5rem; background: #f8fafc; }
          button { font: inherit; padding: .45rem .7rem; margin-top: .75rem; }
          button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
        </style>
        <section>
          <h2>
            <slot id="titleSlot" name="title">
              <span id="fallbackTitle">Tiêu đề dự phòng của khung</span>
            </slot>
          </h2>
          <div class="body"><slot id="bodySlot"></slot></div>
          <button id="internalAction" type="button">Nút nội bộ shadow</button>
        </section>
      `;

      const titleSlot = root.getElementById("titleSlot");
      const bodySlot = root.getElementById("bodySlot");
      const internal = root.getElementById("internalAction");
      let titleRevision = 0;

      function describe(node) {
        if (node === null) return null;
        if (node === window) return "Window";
        if (node === document) return "Document";
        if (node === root) return "ShadowRoot(open)";
        if (node.nodeType === Node.TEXT_NODE) {
          return node.textContent.trim() === "" ? "#text(khoảng trắng)" : "#text";
        }
        if (node.nodeType === Node.ELEMENT_NODE) {
          const id = node.id ? `#${node.id}` : "";
          return `${node.localName}${id}`;
        }
        return node.nodeName || "EventTarget";
      }

      function slotName(node) {
        const slot = node.assignedSlot;
        return slot === null ? null : (slot.name || "(mặc định)");
      }

      function snapshot() {
        return {
          title: {
            parent: describe(title.parentNode),
            root: describe(title.getRootNode()),
            assignedSlot: slotName(title),
            foundFromHost: host.querySelector("#title") === title,
            foundFromShadow: root.querySelector("#title") !== null
          },
          internal: {
            parent: describe(internal.parentNode),
            root: describe(internal.getRootNode()),
            composedRoot: describe(internal.getRootNode({ composed: true })),
            isConnected: internal.isConnected,
            foundFromDocument: document.querySelector("#internalAction") !== null,
            foundFromHost: host.querySelector("#internalAction") !== null
          },
          rootLink: {
            parentIsNull: root.parentNode === null,
            hostMatches: root.host === host
          },
          containment: {
            hostContainsTitle: host.contains(title),
            hostContainsInternal: host.contains(internal),
            rootContainsTitle: root.contains(title),
            documentContainsInternal: document.contains(internal)
          },
          slots: {
            namedAssignedNodes: titleSlot.assignedNodes().map(describe),
            namedAssignedElements: titleSlot.assignedElements().map(describe),
            namedFlattenedElements:
              titleSlot.assignedElements({ flatten: true }).map(describe),
            defaultAssignedElements: bodySlot.assignedElements().map(describe),
            defaultAssignedNodeCount: bodySlot.assignedNodes().length,
            defaultAssignedElementCount: bodySlot.assignedElements().length
          },
          unmatched: {
            parent: describe(unmatched.parentNode),
            root: describe(unmatched.getRootNode()),
            assignedSlot: slotName(unmatched),
            foundFromDocument: document.getElementById("unmatched") === unmatched
          }
        };
      }

      function inspect() {
        report.textContent = JSON.stringify(snapshot(), null, 2);
      }

      function log(message) {
        const item = document.createElement("li");
        item.textContent = message;
        events.append(item);
        while (events.children.length > 12) {
          events.firstElementChild.remove();
        }
      }

      function observeClick(place, event) {
        const path = event.composedPath();
        if (!path.includes(internal) && !path.includes(byId("lightAction"))) return;
        log(JSON.stringify({
          listener: place,
          target: describe(event.target),
          currentTarget: describe(event.currentTarget),
          bubbles: event.bubbles,
          composed: event.composed,
          path: path.map(describe)
        }));
      }

      root.addEventListener("click", (event) => observeClick("root", event));
      host.addEventListener("click", (event) => observeClick("host", event));

      for (const slot of [titleSlot, bodySlot]) {
        slot.addEventListener("slotchange", () => {
          log(`slotchange tại ${slot.name || "(mặc định)"}`);
          inspect();
        });
      }

      toggleTitle.addEventListener("click", () => {
        const toDefault = title.getAttribute("slot") === "title";
        title.slot = toDefault ? "" : "title";
        toggleTitle.textContent = toDefault
          ? "Đưa tiêu đề về slot có tên"
          : "Đưa tiêu đề về slot mặc định";
        inspect();
        status.textContent = "Đã đổi quan hệ gán slot của tiêu đề.";
      });

      renameTitle.addEventListener("click", () => {
        titleRevision += 1;
        title.textContent = `Kế hoạch học DOM, bản ${titleRevision}`;
        inspect();
        status.textContent = "Đã đổi chữ trên chính node tiêu đề.";
      });

      toggleExtra.addEventListener("click", () => {
        const show = unmatched.getAttribute("slot") === "not-present";
        unmatched.slot = show ? "" : "not-present";
        toggleExtra.textContent = show
          ? "Đưa đoạn thêm về tên slot không tồn tại"
          : "Cho đoạn chưa được gán vào slot mặc định";
        inspect();
        status.textContent = show
          ? "Đã gán đoạn thêm vào slot mặc định."
          : "Đoạn thêm vẫn ở DOM, hiện không có slot phù hợp.";
      });

      inspectButton.addEventListener("click", () => {
        inspect();
        status.textContent = "Đã cập nhật báo cáo cấu trúc.";
      });

      clearEvents.addEventListener("click", () => {
        events.replaceChildren();
        status.textContent = "Đã xóa nhật ký; cấu trúc không thay đổi.";
      });

      inspect();
      status.textContent = "Thí nghiệm đã khởi tạo. Có thể đọc báo cáo hoặc bấm hai nút.";
    })();
  </script>
</body>
</html>
```

Đây là mã để người học chạy và đối chiếu. Việc cú pháp hợp lệ hoặc kiểm thử helper thành công không tự xác nhận browser đã dựng slot, bố trí hộp, xử lý bàn phím hay cung cấp thông tin đúng cho AT. Khi ghi nhận một lượt chạy, ghi rõ hệ điều hành, trình duyệt, phiên bản và cách thao tác.

### 6.1. Vì sao dùng host div thay vì custom element?

Bài tập cần làm nổi bật quan hệ cây. Dùng một host `div` hợp lệ giúp tránh trộn nó với thời điểm `customElements.define()`, nâng cấp phần tử hoặc lifecycle callback. Shadow DOM và Custom Elements kết hợp được, nhưng không phải cùng một cơ chế.

Trang giữ các tham chiếu `title` và `unmatched` ngay từ đầu. Do đó sau khi thay slot, ta có thể kiểm tra trên chính đối tượng cũ thay vì vô tình tìm một node mới rồi tưởng rằng nội dung đã di chuyển.

### 6.2. Vì sao nút light và nút shadow đều là button gốc?

Lab cần hành vi kích hoạt quen thuộc, không cần mô phỏng `role="button"` trên một `div`. Phần mã không chặn Tab, không gọi `focus()` khi đổi báo cáo và không bắt phím để tự tạo đường điều hướng khác. Tuy nhiên cần tự kiểm tra thứ tự focus nhìn thấy trong trình duyệt; việc không viết handler bàn phím không phải bằng chứng đầy đủ về trải nghiệm.

### 6.3. Vì sao không tự di chuyển node vào slot?

Nếu viết `titleSlot.append(title)`, bài thực hành đã chuyển sang một bài toán khác: sửa cấu trúc DOM. Mã ở trên chỉ đổi giá trị thuộc tính `slot`; đó là tác động chính xác cần cô lập.

Tương tự, fallback là nội dung của slot trong shadow tree. Ta không sao chép fallback vào light DOM khi slot thiếu dữ liệu. Muốn biết phần tử gán hay fallback đang được trả về bởi một phép quan sát, phải ghi rõ có dùng `{ flatten: true }` hay không.

### 6.4. Vì sao nhật ký không phải live region?

Đường đi sự kiện có nhiều đối tượng và có thể sinh hai dòng cho một click vì lab có hai điểm quan sát. Đọc tự động mọi dòng dễ gây nhiễu. `status` chỉ báo thay đổi ngắn do người học yêu cầu, còn nhật ký và báo cáo được đọc theo nhu cầu.

Mảng `path` được chuyển thành các chuỗi ngay trong listener. Không giữ `event` rồi chờ một tác vụ bất đồng bộ mới gọi `composedPath()`; đường đi gắn với quá trình dispatch và không phải kho dữ liệu lâu dài của component. [DOM Standard — Event và dispatch](https://dom.spec.whatwg.org/#dom-event-composedpath)

## 7. Cách đối chiếu kết quả, từng bước một

Các kết quả dưới đây là kỳ vọng của bài để đối chiếu khi chạy, không phải biên bản đã chạy mọi trình duyệt.

### Bước 1: đọc trạng thái ban đầu

Ở báo cáo `title`, `parent` là `div#host`, `root` là `Document`, và `assignedSlot` là `"title"`. `foundFromHost` là `true`, còn `foundFromShadow` là `false`.

Ở báo cáo `internal`, gốc thông thường là `ShadowRoot(open)`, gốc với `composed: true` là `Document`, `isConnected` là `true`; hai phép tìm từ document và host đều là `false`.

Ở `unmatched`, `assignedSlot` là `null`, nhưng `foundFromDocument` vẫn là `true`. Nếu chỉ kiểm tra “tìm thấy trong DOM”, bạn chưa kiểm tra nội dung có được phối hợp vào khung hay không.

### Bước 2: đưa tiêu đề về slot mặc định

Bấm nút đầu. Chữ tiêu đề xuất hiện trong vùng nội dung mặc định; heading trong khung dùng tiêu đề dự phòng. `parent` và `root` của title không đổi. `assignedSlot` đổi thành `"(mặc định)"`.

Trong slot tên `title`:

- `assignedNodes()` trả danh sách gán trực tiếp đang rỗng.
- `assignedElements()` cũng rỗng.
- `assignedElements({ flatten: true })` có thể hiện `span#fallbackTitle` theo đúng cấu trúc fallback của lab.

Ở đây phương thức có `flatten: true` trả fallback không có nghĩa fallback đã trở thành light child. Nó vẫn thuộc shadow tree.

Bấm lần nữa để trả tiêu đề về slot có tên. Kiểm tra các giá trị hồi phục mà không tải lại trang.

### Bước 3: sửa chữ nhưng không sửa gán slot

Bấm “Đổi chữ tiêu đề tại chỗ”. Tiêu đề đổi nội dung nhưng bản thân phần tử title không bị thay. Quan hệ gán của phần tử vẫn như trước.

Đừng dùng `slotchange` làm cơ chế theo dõi mọi ký tự trong nội dung được gán. Thay text bên trong một phần tử đang được gán không đồng nghĩa danh sách node được gán cho slot đã đổi. Nếu ứng dụng cần phản ứng với nội dung sâu thay đổi, hãy thiết kế nguồn dữ liệu hoặc cơ chế quan sát riêng, theo đúng quyền sở hữu; bài này không cài observer sâu.

### Bước 4: cho đoạn chưa khớp tên tham gia slot mặc định

Bấm nút điều khiển đoạn thêm. Đoạn bắt đầu xuất hiện trong khung. Nó không vừa được tạo mới: báo cáo trước đó đã tìm thấy nó trong tài liệu.

Không đặt thông tin bắt buộc chỉ vào một node chưa có slot phù hợp rồi coi đó là “ẩn có kiểm soát”. Vấn đề ở đây là hợp đồng nội dung không khớp. Hãy sửa tên/điểm tiếp nhận hoặc cung cấp đường hiển thị rõ ràng.

### Bước 5: so sánh hai click thật

Xóa nhật ký, bấm “Nút light DOM”, rồi đọc hai dòng listener. Trong lab `open`, target ở listener root và host vẫn là nút light. Đường đi có thể chứa slot dù `parentNode` của nút không phải slot.

Tiếp tục bấm “Nút nội bộ shadow”. Listener trong root thấy nút nội bộ là target; listener trên host thấy target đã được điều chỉnh thành host. Đó là retargeting, không phải browser đổi thuộc tính `parentNode`.

| Nguồn click trong lab | Target tại root listener | Target tại host listener | Điều cần quan sát thêm |
| --- | --- | --- | --- |
| Nút light được gán slot | Nút light | Nút light | Đường đi qua slot nhưng cha DOM không đổi |
| Nút tạo trong shadow root | Nút nội bộ | Host | Đường đi quan sát được của root open chứa các node nội bộ |
| Nút điều khiển ngoài host | Không thuộc hai listener của khung | Không thuộc hai listener của khung | Không trộn nhật ký thao tác ngoài vào ca kiểm tra |

Không áp dụng bảng này cho mọi loại sự kiện. Một sự kiện tự tạo bằng `new Event(...)` không tự có cùng cấu hình với click do trình duyệt phát. `bubbles` và `composed` là hai chiều khác nhau; `composed: true` không có nghĩa “mọi listener đều nhận” hoặc “mọi node đều nhìn thấy”.

Lab cố ý dùng một root open và đọc đường đi khi listener đang chạy. Nó không thử mô phỏng toàn bộ thuật toán dispatch hoặc các quy tắc ẩn đường đi của root closed.

## 8. CSS, textContent và cây tiếp cận là các phép nhìn riêng

### Selector không được đổi nghĩa vì nội dung trông ở gần nhau

Quy tắc CSS ở trang có thể áp dụng cho nút light `#lightAction` vì nó vẫn thuộc cây ngoài. Quy tắc trong shadow root áp dụng cho nút nội bộ theo phạm vi của root. Hai nút có thể xuất hiện cạnh nhau nhưng không vì thế chịu cùng mọi selector.

Đồng thời, cách ly selector không có nghĩa cách ly mọi thuộc tính thừa kế. Lab đặt màu trên slot tiêu đề để người học có thêm dấu hiệu quan sát kế thừa. Muốn kết luận một màu đến từ đâu, dùng computed style và nguồn quy tắc trong DevTools; đừng chỉ nhìn `parentNode` rồi đoán. Bài này không định nghĩa lại toàn bộ cascade hoặc dạy mọi selector `::slotted`/`::part`.

### textContent không phải “mọi chữ người dùng thấy”

`host.textContent` đọc nội dung theo cây node tương ứng; nó không tự ghép mọi chữ nội bộ shadow như một bản xuất giao diện. Ở chiều ngược lại, một node có trong light DOM nhưng không được gán vẫn có thể góp chữ vào phép đọc DOM mà không xuất hiện trong khung.

Đừng viết chức năng xuất bản tóm tắt bằng cách lấy tùy tiện `textContent` của host rồi cho rằng đó là thứ người dùng thấy hoặc AT đọc. Hãy xây chuỗi xuất từ dữ liệu và hợp đồng công khai đã xác định.

### Cây tiếp cận không phải bản chép của flat tree

Trình duyệt tạo thông tin cho accessibility API dựa trên ngữ nghĩa, trạng thái và quy tắc ánh xạ. Vai trò, tên truy cập, trạng thái ẩn và điều khiển gốc đều có thể ảnh hưởng. Không cần và không nên thêm ARIA vào mọi node để làm cây tiếp cận “giống hình DOM”. [W3C — WAI-ARIA, Accessibility Tree](https://www.w3.org/TR/wai-aria-1.2/#dfn-accessibility-tree)

Trong lab, người học cần kiểm tra riêng:

- Heading của khung có nội dung phù hợp khi title được gán và khi fallback được dùng.
- Hai nút có tên rõ ràng, thao tác được và có dấu hiệu focus.
- Việc đổi gán slot không làm mất phần nội dung quan trọng mà người dùng cần.
- Người dùng AT có thể đi qua nội dung theo một hành trình có nghĩa.

Accessibility inspector là một lớp bằng chứng. Hành vi thật với screen reader là lớp khác. Cả hai vẫn không đồng nghĩa một chứng nhận đạt toàn bộ WCAG. [W3C — HTML Accessibility API Mappings](https://www.w3.org/TR/html-aam-1.0/)

## 9. Kiểm thử bằng đúng lớp bằng chứng

### Lớp A: kiểm tra cấu trúc và logic của chính ứng dụng

Có thể kiểm tra cú pháp script, ID trùng trong từng cây, selector dùng trong mã, giới hạn 12 dòng nhật ký và việc ghi chuỗi bằng `textContent`.

Có thể dùng đối tượng giả để kiểm tra hàm định dạng node hoặc logic đổi nhãn nút. Khi làm vậy, ghi rõ “mô phỏng helper của ứng dụng”. Một mock có sẵn `assignedSlot` đúng theo kỳ vọng chỉ chứng minh mã đọc trường đó đúng; nó không chứng minh browser phân phối slot đúng.

### Lớp B: trình duyệt thật

Dùng trang cục bộ trong một trình duyệt hỗ trợ API. Với mỗi ca, lưu thao tác, trạng thái ban đầu, kết quả dự kiến, kết quả quan sát và phiên bản môi trường.

| Ca | Thao tác | Điểm đối chiếu |
| --- | --- | --- |
| T1 | Tải mới trang | Hai cây có các truy vấn/containment đúng bảng của lab |
| T2 | Đổi title sang slot mặc định | Cùng node, cùng cha DOM; quan hệ gán và vị trí ghép đổi |
| T3 | Đổi title về slot có tên | Fallback không còn là nội dung được dùng cho heading |
| T4 | Đổi chữ title | Nội dung mới xuất hiện; không suy số slotchange từ số lần gõ/chỉnh text |
| T5 | Cho đoạn chưa khớp tên vào slot mặc định | Node cũ bắt đầu tham gia nội dung ghép |
| T6 | Trả đoạn đó về tên không tồn tại | Vẫn truy vấn được node nhưng không thấy đoạn trong khung |
| T7 | Bấm nút light | Hai listener thấy target light; đọc path ngay trong callback |
| T8 | Bấm nút nội bộ | Root và host thấy target khác nhau theo ranh giới |
| T9 | Tab/Shift+Tab rồi kích hoạt hai nút | Focus nhìn thấy; hành trình không bị báo cáo hoặc nhật ký giành focus |
| T10 | Dùng DevTools xem style và Accessibility | Tách nguồn CSS, computed style, tên/vai trò khỏi parentNode |

Không ghi “PASS hiển thị” chỉ vì các boolean trong báo cáo đúng. Cũng không ghi “FAIL slot” chỉ vì số text node khoảng trắng khác một ví dụ đã được định dạng khác.

### Lớp C: kiểm thử công nghệ hỗ trợ

Chọn tổ hợp hệ điều hành, trình duyệt và AT có trong mục tiêu hỗ trợ của dự án. Kiểm tra hành trình đọc heading, tìm hai nút, kích hoạt bằng bàn phím và hiểu phản hồi. Ghi điều người kiểm thử thực sự nghe hoặc quan sát; không tự điền kết quả từ tên role trong HTML.

Nếu môi trường thiếu browser hoặc AT, ghi rõ `NOT_TESTED` cho phần ấy. Giữ ma trận như kế hoạch cần chạy, không chuyển một giới hạn môi trường thành lời xác nhận đã kiểm chứng.

## Lỗi thường gặp và cách sửa

| Cách hiểu hoặc cách làm sai | Hệ quả khi debug | Cách điều chỉnh |
| --- | --- | --- |
| Slot là cha DOM mới của node được gán | Truy vấn và phép so sánh cha cho kết quả “lạ” | Xem riêng `parentNode` và `assignedSlot` |
| Component clone nội dung light để hiển thị | Tưởng listener hoặc state bị nhân đôi | Kiểm tra identity; phân biệt clone, move và assignment |
| `document.querySelector` tìm mọi node nhìn thấy | Báo mất nút shadow dù nó đang hoạt động | Truy vấn từ root được sở hữu hoặc dùng API công khai |
| `contains` tự đi qua shadow boundary | Viết kiểm tra quan hệ sai | Nêu rõ containment thường hay quan hệ shadow-including cần hỏi |
| `getRootNode({ composed: true })` trả một cây mới | Thiết kế mã duyệt không tồn tại | Dùng nó để hỏi gốc, không để liệt kê nội dung ghép |
| Hình flat tree là cây hộp layout | Kết luận sai khi có display hoặc pseudo-element | Tách mô hình ghép và quan sát rendering |
| Mảng phần tử gán rỗng nghĩa slot không có node | Bỏ qua text node hoặc fallback | Chọn `assignedNodes`/`assignedElements` và tùy chọn flatten có chủ đích |
| Đặt slot trên cháu sâu là đủ | Nội dung không vào điểm tiếp nhận mong muốn | Kiểm tra con trực tiếp và hợp đồng wrapper |
| Slotchange theo dõi mọi text mutation | Bỏ sót nội dung thay đổi trong phần tử đã gán | Thiết kế nguồn cập nhật hoặc observer đúng phạm vi |
| `event.target` giống nhau ở mọi listener | Delegation nhầm nút nội bộ với host | Ghi vị trí listener; dùng sự kiện ngữ nghĩa cho tích hợp |
| `composedPath()` là cây tiếp cận | Tưởng đã kiểm thử tên và vai trò | Kiểm tra accessibility/AT riêng |
| Root open/closed là cơ chế bảo vệ dữ liệu | Đặt sai kỳ vọng về quyền truy cập | Dùng nó như lựa chọn API đóng gói, không như ranh giới phân quyền |

## Bài thực hành

Các bài dùng dữ liệu giả và trang ngoại tuyến ở trên. Làm từng bài trên một bản sao mới hoặc ghi rõ trạng thái ban đầu, tránh lấy thay đổi của bài trước làm dữ kiện ngầm. Chỉ ghi kết quả quan sát khi đã thực sự chạy môi trường tương ứng.

### Bài 1: viết dự đoán trước khi bấm

Dùng đúng lab ban đầu, host vẫn nối vào document. Lập bảng sáu biểu thức: `title.parentNode`, `title.assignedSlot`, `internal.getRootNode()`, `internal.getRootNode({ composed: true })`, `host.contains(internal)` và `root.contains(title)`. Ghi dự đoán lúc ban đầu và sau khi title sang slot mặc định. Đầu ra là bảng 6 dòng, mỗi dòng có hai giá trị dự đoán và một câu giải thích quan hệ được hỏi; thêm cột quan sát riêng nếu chạy browser thật.

### Bài 2: wrapper có làm cháu được gán riêng không?

Trong một bản sao mới, thay **đúng span `id="title"`** bằng `<span id="title"><span id="nestedTitle" slot="title">Kế hoạch có wrapper</span></span>`. Giữ các ID còn lại; không bấm nút đổi chữ vì nút ấy có chủ đích thay toàn bộ nội dung của `#title`. Dự đoán heading của khung, slot của wrapper và slot của span cháu. Sau đó đặt `slot="title"` lên wrapper, bỏ thuộc tính slot ở cháu và dự đoán lại.

Đầu ra là bảng trước/sau của `wrapper.assignedSlot`, `nestedTitle.assignedSlot`, `nestedTitle.parentNode` và nội dung heading dự kiến. Không giải bằng cách chuyển cháu vào shadow root; cách đó đổi đề.

### Bài 3: chẩn đoán khoảng trắng và fallback

Tạo ba host độc lập, mỗi host có một default slot với fallback `span` mang chữ “Nội dung dự phòng”. Đầu vào lần lượt là không có con, đúng một text node khoảng trắng, và đúng một `p` rỗng; dùng DOM API để không vô tình thêm khoảng trắng từ định dạng HTML.

Đầu ra là bảng ba dòng: loại node gán trực tiếp, số lượng `assignedNodes()`, số lượng `assignedElements()`, kết quả `assignedElements({ flatten: true })` và hình ảnh dự kiến. Nếu chạy browser, đặt quan sát thực bên cạnh, không thay dự đoán bằng một ảnh chụp thiếu cấu trúc.

### Bài 4: công bố kết quả hành động mà không lệ thuộc node nội bộ

Trên bản sao mới của lab, thêm một dòng văn bản ngoài host hiển thị “Light: 0; Shadow: 0”. Mỗi lần kích hoạt nút light hoặc nút nội bộ tăng đúng bộ đếm tương ứng một đơn vị. Component/lab sở hữu hai số; trang nhận sự kiện ngữ nghĩa `lesson-action-count` với `detail` chỉ gồm `source` là `"light"` hoặc `"shadow"` và `count` là số nguyên không âm.

Đầu ra gồm mã cập nhật state, điểm phát, điểm nhận sự kiện và lời giải thích cấu hình lan truyền. Không tìm `#internalAction` trong path ở listener tích hợp; không tăng hai lần chỉ vì một click có hai dòng log. Giới hạn bài là một lần khởi tạo tệp, chưa xây lifecycle component dùng lại.

### Bài 5: lập báo cáo thiếu bằng chứng đúng cách

Giả sử bạn mới kiểm tra cú pháp, helper mô phỏng và các boolean báo cáo bằng một lượt browser, nhưng chưa có trình đọc màn hình. Viết biên bản ngắn với: môi trường thật đã dùng; việc đã chạy; điều chưa chạy; hai ca AT cần làm tiếp; dữ kiện cần lưu và tiêu chí quan sát.

Đầu ra không được ghi “đạt accessibility” hoặc “không có lỗi” cho phần chưa chạy. Nếu bài này chỉ được làm trên giấy, ghi rõ đó là **mẫu biên bản**, không điền tên/phiên bản hay kết quả quan sát bịa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Biểu thức | Ban đầu | Sau khi title về default slot | Vì sao |
| --- | --- | --- | --- |
| `title.parentNode` | Host | Host | Assignment không di chuyển node |
| `title.assignedSlot` | Đối tượng titleSlot | Đối tượng bodySlot | Chỉ điểm tiếp nhận đổi |
| `internal.getRootNode()` | Root open của lab | Cùng root | Nút nội bộ không đổi cây |
| `internal.getRootNode({ composed: true })` | Document | Document | Host vẫn kết nối với tài liệu |
| `host.contains(internal)` | false | false | Containment thường không vượt sang shadow tree |
| `root.contains(title)` | false | false | Node light không trở thành hậu duệ DOM của root |

Trong sáu dòng, chỉ quan hệ gán slot của title đổi. Dòng đúng về gốc không tự trả lời câu hỏi hiển thị, thứ tự Tab hay tên truy cập.

### Đáp án bài 2

Ban đầu wrapper là con trực tiếp của host, không có tên slot nên vào slot mặc định. Span cháu vẫn có cha DOM là wrapper; `nestedTitle.assignedSlot` là null vì không phải con trực tiếp của host mang root này. Heading dùng fallback. Sau thay đổi, wrapper được gán cho slot tên title; span cháu đi cùng nội dung wrapper nên chữ của nó xuất hiện trong vùng heading, nhưng bản thân span vẫn không được gán trực tiếp. Cha DOM của span vẫn là wrapper.

Đối chiếu trên đúng các tham chiếu:

```js
const wrapper = document.getElementById("title");
const nestedTitle = document.getElementById("nestedTitle");
// Lưu dự đoán trước; đây là thao tác của nhánh sau.
nestedTitle.removeAttribute("slot");
wrapper.slot = "title";
console.assert(nestedTitle.parentNode === wrapper);
console.assert(nestedTitle.assignedSlot === null);
console.assert(wrapper.assignedSlot?.name === "title");
```

Đây là mã để chạy trong Console của bản sao đã chỉnh markup. Chỉ một lần chạy thực trong browser mới cung cấp quan sát assignment; các assert không phải mô phỏng chuẩn trình duyệt.

### Đáp án bài 3

| Đầu vào trực tiếp | assignedNodes | assignedElements | Phần tử flatten | Hình ảnh dự kiến |
| --- | --- | --- | --- | --- |
| Không con | 0 | 0 | Span fallback | Có chữ dự phòng |
| Một text node khoảng trắng | 1 text | 0 | Không có | Không có chữ dự phòng; khoảng trắng không tạo chữ hữu ích |
| Một p rỗng | 1 phần tử p | 1 | Chính p đó | Không có chữ dự phòng dù p không có chữ |

Có thể tạo fixture không kèm whitespace ngầm bằng đoạn sau trong một trang trắng:

```js
function makeFallbackCase(kind) {
  const host = document.createElement("div");
  const root = host.attachShadow({ mode: "open" });
  const slot = document.createElement("slot");
  const fallback = document.createElement("span");
  fallback.textContent = "Nội dung dự phòng";
  slot.append(fallback);
  root.append(slot);

  if (kind === "space") {
    host.append(document.createTextNode(" "));
  } else if (kind === "empty-p") {
    host.append(document.createElement("p"));
  } else if (kind !== "none") {
    throw new TypeError("Dùng none, space hoặc empty-p.");
  }

  document.body.append(host);
  return {
    kind,
    assigned: slot.assignedNodes().map((node) => node.nodeName),
    elementCount: slot.assignedElements().length,
    flattenedElements: slot.assignedElements({ flatten: true })
      .map((node) => node.localName)
  };
}
console.table(["none", "space", "empty-p"].map(makeFallbackCase));
```

Fallback được dùng vì thiếu node gán, không phải vì `assignedElements()` rỗng. Các host được giữ trong trang để quan sát; tải lại trang trắng khi muốn chạy lại sạch.

### Đáp án bài 4

Đặt đoạn mở rộng dưới chỗ tạo biến `internal`, vẫn bên trong IIFE của lab. Nó không thay hai listener log sẵn có; listener đếm gắn trực tiếp vào mỗi nút:

```js
const actionCounts = { light: 0, shadow: 0 };
const displayedCounts = { light: 0, shadow: 0 };
const countLine = document.createElement("p");
countLine.textContent = "Light: 0; Shadow: 0";
host.after(countLine);

host.addEventListener("lesson-action-count", (event) => {
  if (event.target !== host) return;
  const detail = event.detail;
  if (!detail ||
      !Object.hasOwn(displayedCounts, detail.source) ||
      !Number.isSafeInteger(detail.count) || detail.count < 0) return;
  displayedCounts[detail.source] = detail.count;
  countLine.textContent =
    `Light: ${displayedCounts.light}; Shadow: ${displayedCounts.shadow}`;
});

function countAction(source) {
  if (!Object.hasOwn(actionCounts, source)) {
    throw new TypeError("Nguồn hành động không hợp lệ.");
  }
  if (actionCounts[source] === Number.MAX_SAFE_INTEGER) return;
  actionCounts[source] += 1;
  host.dispatchEvent(new CustomEvent("lesson-action-count", {
    detail: Object.freeze({ source, count: actionCounts[source] }),
    bubbles: true,
    composed: false
  }));
}
byId("lightAction").addEventListener("click", () => countAction("light"));
internal.addEventListener("click", () => countAction("shadow"));
```

Nguồn state là `actionCounts`; `displayedCounts` chỉ là bản chiếu của trang nhận sự kiện. Payload mới là snapshot đơn giản cho mỗi hành động. Sự kiện xuất phát trên host đang ở cây document nên không cần `composed: true` để đi từ shadow tree ra: nó đã được công bố ở bề mặt ngoài. `bubbles: true` cho phép bên tích hợp nghe ở tổ tiên; ở đây listener gắn trên host cũng nhận trực tiếp. Đây là hợp đồng của bài, không phải quy tắc phải dùng cho mọi component.

Hai lần log click không tạo hai lần gọi countAction. Không coi sự kiện tự tạo là bằng chứng một người thật đã thao tác; kiểm tra ở đây là giao tiếp ứng dụng. Nếu đổi điểm phát vào bên trong shadow tree, cần phân tích lại hợp đồng, không đổi cấu hình theo thói quen.

### Đáp án bài 5

Một mẫu biên bản hợp lệ có thể viết:

- **Phạm vi:** bản HTML lab nào; các ID/nhánh được kiểm tra; ngày chạy.
- **Môi trường:** hệ điều hành và phiên bản browser thực dùng, cách kích hoạt; nếu chưa chạy ghi NOT_RUN, không điền ví dụ như kết quả thật.
- **Đã kiểm tra:** liệt kê riêng cú pháp, ca helper mô phỏng và ca browser đã chạy; lưu kỳ vọng cùng quan sát thật cho từng ca.
- **Chưa kiểm tra:** thông tin Accessibility inspector nếu thiếu, hành trình AT và các tổ hợp hỗ trợ khác; không suy từ boolean sang AT.
- **Ca AT A:** đi theo heading trước/sau khi title chuyển default slot; ghi tên/nội dung heading được tiếp nhận và khả năng tìm nội dung title đã chuyển.
- **Ca AT B:** tìm hai nút theo tên, kích hoạt và đọc phản hồi status; ghi khả năng vận hành, thông tin nghe được, focus còn ở đâu.
- **Kết luận:** chỉ xác nhận các ca đã chạy trong môi trường đã ghi; chưa có kết luận AT hoặc toàn bộ WCAG.

Hướng dẫn ấy giữ ranh giới bằng chứng: một biên bản thiếu browser/AT có thể vẫn hữu ích nếu người tiếp theo biết chính xác cần chạy gì.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao span hiển thị dưới một slot vẫn có thể được tìm bằng host.querySelector nhưng không bằng root.querySelector?
2. Khi host đã tách khỏi document, getRootNode với composed true của nút nội bộ còn chắc chắn trả document không? Vì sao?
3. Vì sao một slot không có phần tử được gán vẫn có thể không dùng fallback?
4. getRootNode với composed true và event.composedPath khác nhau ở loại câu trả lời nào?
5. Nếu một selector từ trang không đi vào shadow root, có thể kết luận mọi giá trị CSS ở trong root đều độc lập với trang không?
6. Một mock trả đúng target/path và một báo cáo DOM toàn true có chứng minh thứ tự đọc của screen reader không? Cần bổ sung gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Span vẫn là hậu duệ DOM của host; assignment chỉ liên kết nó với điểm tiếp nhận. Truy vấn từ root tìm trong shadow tree, không tự duyệt các node light đã gán, vì vậy hai kết quả không mâu thuẫn.
2. Không. Nếu host là node gốc tách rời, gốc shadow-including của nút là host ấy; trong cấu trúc khác phải xét gốc thực tế của host. Từ composed không có nghĩa luôn đi tới biến document.
3. Một text node, kể cả khoảng trắng, có thể được gán mà assignedElements lọc bỏ. Cần xem assignedNodes và hiểu rõ có flatten hay không, thay vì suy từ một mảng phần tử rỗng.
4. Một phương thức hỏi gốc của node; phương thức kia trả danh sách quan sát được trong một lần dispatch tại bối cảnh listener. Không cái nào là phép xuất phổ quát mọi node hiển thị hay mọi node tiếp cận.
5. Không. Phạm vi selector và kế thừa CSS là hai cơ chế khác nhau. Đối chiếu computed style và nguồn quy tắc; một đường query không trả lời đầy đủ nguồn giá trị style.
6. Không. Mock chỉ kiểm logic ứng dụng theo fixture; DOM không tự mô tả toàn bộ ánh xạ tiếp cận hay thao tác thật. Cần kiểm tra Accessibility và hành trình với tổ hợp browser/AT mục tiêu, ghi quan sát và phần chưa thử.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi kết luận ghi rõ đang nói về DOM ancestry, assignment, CSS/flat tree, dispatch hay thông tin tiếp cận.
- [ ] Các node light và node nội bộ có chủ sở hữu và tham chiếu rõ; không tự chuyển node để khớp hình ghép.
- [ ] So sánh parentNode/identity trước và sau khi đổi slot, không chỉ so sánh text.
- [ ] Truy vấn document, host và root có kỳ vọng đúng phạm vi, ID không trùng trong cùng cây.
- [ ] Phân biệt gốc thường với gốc shadow-including và ghi điều kiện host đang kết nối hay tách rời.
- [ ] Kiểm tra tên slot không khớp, wrapper và text node khoảng trắng, không chỉ ca có phần tử bình thường.
- [ ] Các phép assignedNodes/assignedElements ghi rõ có flatten hay không.
- [ ] Phân tích target/currentTarget/path ngay trong listener; tích hợp không phụ thuộc ID nội bộ.
- [ ] Hình ghép không được gắn nhãn là cây hộp, cây tiếp cận hoặc một DOM mới.
- [ ] Báo cáo/nhật ký dùng văn bản an toàn, có giới hạn; thay đổi log không tự giành focus.
- [ ] Ghi kết quả browser, bàn phím và AT riêng, không lấy mock hoặc tên role làm bằng chứng chưa chạy.
- [ ] Tài liệu tham khảo chính thức có mô tả phạm vi; bản thảo CSS/HTML-AAM được nêu đúng trạng thái, phần chưa thử không mang kết luận đạt chuẩn.

## 10. Điểm cần giữ lại

Khi một node xuất hiện ở nơi bất ngờ, bắt đầu bằng câu hỏi “mình đang hỏi quan hệ nào?”. Cha DOM, gốc cây, slot được gán, vị trí ghép CSS, target tại listener và thông tin tiếp cận là các câu trả lời khác nhau.

Đừng sửa cấu trúc cho khớp một hình vẽ trực giác. Hãy kiểm tra identity và quyền sở hữu trước, chọn API đúng câu hỏi rồi quan sát rendering hoặc AT ở lớp riêng. Làm được việc đó, bạn có thể giải thích vì sao một node vẫn ở light DOM trong khi nội dung của nó tham gia khung shadow mà không cần giả định có clone, có cha mới hay có một “cây composed” duy nhất dùng cho tất cả.

## Tài liệu tham khảo

- [WHATWG DOM — Shadow trees](https://dom.spec.whatwg.org/#shadow-trees): thuật ngữ cây, host và các quan hệ nền tảng.
- [WHATWG DOM — Node.getRootNode](https://dom.spec.whatwg.org/#dom-node-getrootnode): phân biệt gốc thường với gốc shadow-including.
- [WHATWG HTML — The slot element](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element): nội dung gán, fallback và các phương thức quan sát slot.
- [CSSWG — CSS Shadow Module Level 1](https://drafts.csswg.org/css-shadow-1/#flat-tree): mô hình flat tree và quan hệ với CSS; dùng đúng trạng thái bản thảo khi tra cứu.
- [WHATWG DOM — Event.composedPath](https://dom.spec.whatwg.org/#dom-event-composedpath): đường đi của một lần dispatch, không phải API xuất toàn bộ cây giao diện.
- [W3C — WAI-ARIA 1.2](https://www.w3.org/TR/wai-aria-1.2/#dfn-accessibility-tree): mô hình thông tin tiếp cận không đồng nhất với cây node.
- [W3C — HTML Accessibility API Mappings](https://www.w3.org/TR/html-aam-1.0/): bản Working Draft để tra ánh xạ ngữ nghĩa HTML sang accessibility API; không thay thế kiểm thử AT thật.
