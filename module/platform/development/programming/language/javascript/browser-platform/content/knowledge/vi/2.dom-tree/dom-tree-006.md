# Namespace của HTML, SVG và tạo phần tử đúng namespace

> **Trọng tâm:** Chọn bộ từ vựng ngay khi tạo node, rồi kiểm tra riêng danh tính, vị trí và hình học của nội dung. Nguyên tắc cốt lõi là dùng namespace URI cùng tên cục bộ để xác định phần tử, không trông chờ thao tác append hay một attribute xmlns chữa node đã tạo sai.

## Mục tiêu học tập

- Phân loại phần tử HTML, SVG và không-namespace bằng namespaceURI cùng localName.
- Tạo cây SVG bằng createElementNS và giữ đúng chữ hoa trong tên phần tử, thuộc tính.
- Phân biệt namespace của phần tử với namespace của attribute được đặt trên nó.
- Tích hợp HTML bên trong foreignObject mà không tạo nhầm div thuộc SVG.
- Chẩn đoán riêng lỗi tạo node, lỗi vùng hiển thị và lỗi dữ liệu đầu vào bằng bằng chứng DOM.

Một biểu đồ có đủ `svg`, `rect` và `text` trong Elements nhưng không vẽ được hình chưa chắc đang thiếu CSS. Khi JavaScript tạo node, tên hiển thị chỉ là một phần của danh tính phần tử. Cần biết node thuộc **namespace nào**, được tạo bằng giao diện nào và đang được đặt vào vùng nội dung nào.

Trong một trang học JavaScript, HTML phù hợp với biểu mẫu, nút và đoạn văn; SVG phù hợp với hình học và tọa độ. Bài này nối hai loại nội dung trong cùng một cây DOM, không dùng thư viện vẽ, không tải hình từ bên ngoài và không coi chuỗi HTML là dữ liệu cần thực thi. Sản phẩm thử nghiệm ở cuối bài là bảng tiến độ có thanh SVG và ghi chú HTML nằm trong `foreignObject`.

## 1. Danh tính phần tử gồm namespace và tên cục bộ

Namespace là cách phân biệt các bộ từ vựng dùng chung mô hình DOM. Hai phần tử có cùng tên cục bộ chưa chắc có cùng ý nghĩa. `title` của HTML mô tả tiêu đề tài liệu; `title` của SVG cung cấp nội dung mô tả cho đồ họa. Không nên chọn hành vi chỉ bằng phép so sánh chuỗi `nodeName === "title"`.

Các giá trị cần nhận diện khi làm việc với HTML và SVG:

| Bộ từ vựng | Namespace URI chính xác | Ví dụ tên cục bộ |
| --- | --- | --- |
| HTML | `http://www.w3.org/1999/xhtml` | `div`, `button`, `title` |
| SVG | `http://www.w3.org/2000/svg` | `svg`, `rect`, `foreignObject` |
| Không có namespace | `null` trong mô hình DOM | Node XML tạo mà không chọn bộ từ vựng |

[Namespaces in XML của W3C](https://www.w3.org/TR/xml-names/) phân biệt tên namespace với prefix dùng trong nguồn XML. Các URI ở đây là **định danh**, không phải địa chỉ mà ứng dụng phải Fetch để node hoạt động. Dùng đúng chuỗi chuẩn, kể cả phần `http`, thay vì đổi thành `https` vì muốn “an toàn hơn”. Hai chuỗi đó không nhận diện cùng namespace.

Khi quan sát một phần tử, dùng bộ ba thuộc tính sau:

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const item = document.createElementNS(SVG_NS, "rect");

console.table({
  namespaceURI: item.namespaceURI,
  localName: item.localName,
  prefix: item.prefix,
});
```

Kết quả mong đợi: namespace SVG, `localName` là `rect`, `prefix` là `null`. Node chưa gắn vào tài liệu vẫn đã có danh tính đó. Tạo node và nối node là hai việc khác nhau.

```mermaid
flowchart TD
    A["Chọn loại nội dung cần tạo"] --> B{"Bộ từ vựng nào?"}
    B -->|HTML| C["Tạo node với namespace HTML"]
    B -->|SVG| D["Tạo node với namespace SVG"]
    C --> E["Kiểm tra namespaceURI và localName"]
    D --> E
    E --> F["Nối vào vùng nội dung thích hợp"]
    F --> G["Đặt attribute đúng tên và namespace"]
    G --> H["Kiểm tra dữ liệu và kích thước"]
    H --> I["Quan sát hiển thị và đối chiếu DOM"]
```

Prefix là phần như `s` trong một qualified name `s:rect`, thường gặp ở XML. Prefix không phải định danh bộ từ vựng và không thay thế namespace URI. Với SVG do JavaScript của trang HTML tạo, thường dùng tên không prefix để mã dễ đọc. Khi kiểm tra danh tính, ưu tiên `namespaceURI` kết hợp `localName`; `tagName` còn chịu ảnh hưởng bởi quy tắc biểu diễn tên của loại tài liệu.

Trong mã sản phẩm, một phép kiểm tra cụ thể hơn “có thẻ rect” là:

```js
function isSvgRect(node) {
  return node?.nodeType === 1 &&
    node.namespaceURI === "http://www.w3.org/2000/svg" &&
    node.localName === "rect";
}
```

Phép kiểm tra này trả lời loại node và bộ từ vựng. Nó không chứng minh hình có kích thước dương, đang hiển thị hoặc có dữ liệu nghiệp vụ đúng.

## 2. Tạo node bằng DOM không chạy lại quy tắc của HTML parser

Trong tài liệu HTML thông thường, `document.createElement("button")` là cách phù hợp để tạo nút HTML. Nhưng đổi đối số thành `"svg"` hoặc `"rect"` không yêu cầu phương thức ấy chuyển sang bộ từ vựng SVG.

```js
const HTML_NS = "http://www.w3.org/1999/xhtml";
const SVG_NS = "http://www.w3.org/2000/svg";

const htmlNamedSvg = document.createElement("svg");
const realSvg = document.createElementNS(SVG_NS, "svg");
const realRect = document.createElementNS(SVG_NS, "rect");

console.assert(htmlNamedSvg.namespaceURI === HTML_NS);
console.assert(realSvg.namespaceURI === SVG_NS);
console.assert(realRect.namespaceURI === SVG_NS);
```

[DOM Standard](https://dom.spec.whatwg.org/#dom-document-createelementns) định nghĩa đầu vào namespace và qualified name của phương thức này. `createElementNS()` nhận namespace URI và qualified name. Nó giải quyết việc **tạo đúng danh tính node**; không phải công cụ tự xác thực mọi quy tắc nội dung của SVG. Tên hoặc tổ hợp namespace/prefix không hợp lệ có thể làm lời gọi ném ngoại lệ. Không lấy tên phần tử từ đầu vào tùy ý nếu ứng dụng chỉ cần một tập hình cố định.

Cũng không truyền `null` với ý định “kế thừa namespace của cha”:

```js
const withoutNamespace = document.createElementNS(null, "rect");
console.assert(withoutNamespace.namespaceURI === null);
```

Ngay khi append node này vào một SVG thật, namespace của nó vẫn là `null`. `append()` thay quan hệ cha–con, không đổi một node không-namespace thành `SVGRectElement`. Tương tự, node HTML tạo nhầm bằng `createElement("rect")` không được chữa bằng cách di chuyển nó dưới `<svg>`.

Có thể gặp một kết quả khác khi viết markup:

```html
<svg viewBox="0 0 120 40">
  <rect x="10" y="10" width="100" height="20" fill="teal"></rect>
</svg>
```

[HTML Standard về parsing](https://html.spec.whatwg.org/multipage/parsing.html) mô tả quy tắc riêng cho foreign content. Trong đầu vào `text/html`, parser nhận ra vùng SVG và áp dụng quy tắc foreign content để tạo node. JavaScript gọi `createElement()` không nhận một đoạn markup và không đi qua đúng quy trình đó. Vì vậy “viết thẻ trực tiếp được, tạo bằng JS không được” là bằng chứng để kiểm tra namespace, chưa phải bằng chứng trình duyệt hỗ trợ SVG không đầy đủ.

Quy tắc tạo mặc định còn liên quan đến loại tài liệu. Đừng khái quát kết quả của `createElement()` trong một trang HTML sang mọi tài liệu XML. Khi công việc yêu cầu rõ HTML hay SVG, dùng `createElementNS()` với URI tương ứng giúp ý định không phụ thuộc vào suy đoán ấy. Bài thử dưới đây luôn chạy trong tài liệu HTML.

## 3. Tên phần tử, tên thuộc tính và namespace của thuộc tính

Sau khi tạo đúng node, vẫn cần giữ đúng tên. Một số tên SVG chứa chữ hoa bên trong, chẳng hạn `foreignObject`, `linearGradient`, `clipPath`. `createElementNS()` không phải công cụ sửa mọi lỗi viết hoa theo cách HTML parser có thể điều chỉnh một số tên SVG trong đầu vào HTML.

Thuộc tính cũng cần đúng tên. Viết `viewBox`, không đổi thành `viewbox` trong mã tạo SVG. Hãy kiểm tra giá trị thật bằng `getAttribute("viewBox")`, đồng thời đọc hình học của đồ họa để xác nhận tác dụng.

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const picture = document.createElementNS(SVG_NS, "svg");
picture.setAttribute("viewBox", "0 0 240 80");
picture.setAttribute("width", "240");
picture.setAttribute("height", "80");

const box = document.createElementNS(SVG_NS, "rect");
box.setAttribute("x", "12");
box.setAttribute("y", "12");
box.setAttribute("width", "216");
box.setAttribute("height", "24");
box.setAttribute("fill", "teal");
picture.append(box);
```

Các thuộc tính quen thuộc như `x`, `fill`, `viewBox` trong ví dụ được đặt **không có namespace thuộc tính**. Namespace SVG của phần tử không có nghĩa mọi thuộc tính trên nó cũng phải được tạo trong namespace SVG.

Để quan sát, kiểm tra một Attr cụ thể:

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const box = document.createElementNS(SVG_NS, "rect");
box.setAttribute("width", "80");
const widthAttribute = box.getAttributeNode("width");

console.assert(box.namespaceURI === SVG_NS);
console.assert(widthAttribute.namespaceURI === null);
```

`setAttributeNS()` dành cho trường hợp thuộc tính thực sự có namespace. Một ví dụ cần nhận diện khi bảo trì SVG cũ là `xlink:href`. Trong mã SVG hiện đại dùng URL reference như `use`, `href` không prefix là lựa chọn theo SVG 2; chỉ xử lý XLink khi yêu cầu tương thích thực tế đã xác định điều đó. Nếu đọc một thuộc tính namespaced bằng `getAttributeNS(namespace, localName)`, đối số tên là tên cục bộ như `href`, không phải chuỗi có prefix `xlink:href`.

Không giải quyết namespace bằng cách gắn thêm `xmlns` vào một node đã tạo sai:

```js
const wrong = document.createElement("rect");
const originalNamespace = wrong.namespaceURI;
wrong.setAttribute("xmlns", "http://www.w3.org/2000/svg");

console.assert(wrong.namespaceURI === originalNamespace);
```

Khai báo namespace trong nguồn XML giúp parser giải tên khi đọc XML. Nó không biến API đặt attribute thành API đổi loại node có sẵn. Muốn sửa node tạo nhầm, tạo node mới bằng namespace đúng rồi chuyển các dữ liệu cần giữ theo một quy tắc rõ ràng. Trong bài nhỏ, sửa ngay factory tạo hình thường đơn giản hơn tìm cách sửa các node sai sau khi vẽ.

Không phải mọi property SVG đều là chuỗi như property thường gặp ở HTML. Ví dụ, nhiều property hình học có các đối tượng phản chiếu giá trị cơ sở và giá trị hoạt họa. Khi đang học cách dựng cây, `setAttribute()` với tên và dữ liệu đã kiểm tra là điểm bắt đầu dễ quan sát; đừng tùy ý gán `rect.width = 80` rồi kết luận phải đổi namespace nếu kết quả không như mong đợi.

## 4. Trộn HTML và SVG có chủ đích qua foreignObject

DOM cho phép xây cây chứa nhiều namespace, nhưng **cây được nối thành công không đồng nghĩa mọi cách đặt node đều tạo ra nội dung hiển thị hợp lệ**. Đưa một `div` thẳng vào vị trí mà SVG chờ nội dung đồ họa không tạo ra một khối HTML có bố cục như trong `body`.

[SVG 2 về embedded content](https://svgwg.org/svg2-draft/embedded.html#ForeignObjectElement) là nguồn tra quy tắc cho vùng nội dung này. `foreignObject` là phần tử SVG để dành một vùng cho nội dung thuộc bộ từ vựng khác. Trong trường hợp của bài này, vùng đó chứa HTML. Cần tạo hai lớp khác nhau:

- `foreignObject` thuộc namespace SVG, có tọa độ và kích thước của vùng nhúng.
- `div` bên trong thuộc namespace HTML, chứa văn bản và nhận bố cục HTML/CSS.

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const HTML_NS = "http://www.w3.org/1999/xhtml";

const embedded = document.createElementNS(SVG_NS, "foreignObject");
embedded.setAttribute("x", "10");
embedded.setAttribute("y", "10");
embedded.setAttribute("width", "220");
embedded.setAttribute("height", "60");

const note = document.createElementNS(HTML_NS, "div");
note.textContent = "HTML có thể xuống dòng bên trong vùng SVG đã chọn.";
embedded.append(note);
```

Ở đây, `createElementNS(HTML_NS, "div")` làm rõ bộ từ vựng ngay tại điểm tạo. Trong tài liệu HTML của bài thử, `document.createElement("div")` cũng có thể tạo node HTML; điều quan trọng là không dùng factory SVG để tạo `div` này.

Vùng có chiều rộng hoặc chiều cao bằng 0 không cho nội dung nhúng hiển thị như một vùng có kích thước dương. Khi thấy namespace đúng mà ghi chú không có trên hình, kiểm tra tiếp `x`, `y`, `width`, `height`, vùng nhìn và CSS. Không sửa `foreignObject` thành một tên bất kỳ để thử vận may.

Nếu dùng cùng ý tưởng trong một tệp SVG đọc theo XML, khai báo namespace trong markup phải phù hợp với node HTML muốn tạo. Còn khi HTML parser đọc markup SVG nhúng trong `text/html`, nó có quy tắc riêng cho các điểm tích hợp như `foreignObject`. Đừng lấy một đoạn serialized markup từ môi trường này làm bằng chứng rằng mọi thao tác tạo node ở môi trường khác có cùng quy tắc.

## 5. Sản phẩm mẫu: bảng tiến độ có hai bộ từ vựng

### Đầu vào và điều kiện thử

Tạo hai tệp dưới đây trong một thư mục học tập riêng, mở qua máy chủ HTTP tĩnh đang dùng cho dự án. Không cần npm package hay dịch vụ bên ngoài. Toàn bộ đồ họa được tạo từ API DOM; giá trị người học nhập chỉ được dùng làm số hoặc văn bản.

Đầu vào gồm tên bài tối đa 60 đơn vị UTF-16 sau khi trim, và phần trăm là số nguyên từ 0 đến 100. Dùng giới hạn độ dài này để phép kiểm tra trong mã và bài thử thống nhất; nó không phải bộ đếm grapheme của mọi chữ viết.

Đầu ra có thanh nền, thanh tiến độ và dòng phần trăm thuộc SVG; ghi chú xuống dòng thuộc HTML bên trong `foreignObject`. Một vùng trạng thái HTML ngoài hình thông báo kết quả cập nhật. Nút “Về mặc định” đưa cả input và hình về “Namespace DOM”, 40%.

### Tệp index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát namespace HTML và SVG</title>
  <style>
    body { font: 16px system-ui, sans-serif; margin: 2rem auto; max-width: 44rem; padding: 0 1rem; }
    label { display: block; margin-top: 1rem; }
    input { font: inherit; padding: .4rem; max-width: 100%; }
    button { font: inherit; margin: 1rem .5rem 0 0; padding: .5rem .8rem; }
    #visual { margin-top: 1rem; border: 1px solid #64748b; }
    #visual > svg { display: block; width: 100%; height: auto; }
    .embedded-note { font: 16px system-ui, sans-serif; color: #0f172a; overflow-wrap: anywhere; }
    #status { min-height: 1.5em; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <h1>Bảng tiến độ namespace</h1>
  <label for="lesson-name">Tên bài</label>
  <input id="lesson-name" value="Namespace DOM" maxlength="60">
  <label for="percent">Tiến độ nguyên từ 0 đến 100</label>
  <input id="percent" type="number" min="0" max="100" step="1" value="40">
  <div>
    <button id="update" type="button">Cập nhật hình</button>
    <button id="reset" type="button">Về mặc định</button>
  </div>
  <p id="status" role="status"></p>
  <div id="visual"></div>
</body>
</html>
```

### Tệp app.js

```js
"use strict";

(() => {
  const HTML_NS = "http://www.w3.org/1999/xhtml";
  const SVG_NS = "http://www.w3.org/2000/svg";
  const nameInput = document.querySelector("#lesson-name");
  const percentInput = document.querySelector("#percent");
  const updateButton = document.querySelector("#update");
  const resetButton = document.querySelector("#reset");
  const status = document.querySelector("#status");
  const host = document.querySelector("#visual");

  if (!nameInput || !percentInput || !updateButton ||
      !resetButton || !status || !host) {
    console.error("Thiếu phần tử bắt buộc của bảng namespace.");
    return;
  }

  function svgElement(localName, attributes = {}) {
    const node = document.createElementNS(SVG_NS, localName);
    for (const [name, value] of Object.entries(attributes)) {
      node.setAttribute(name, String(value));
    }
    return node;
  }

  function readState() {
    const name = nameInput.value.trim();
    const rawPercent = percentInput.value.trim();
    if (!name || name.length > 60) {
      throw new Error("Tên bài cần từ 1 đến 60 đơn vị UTF-16 sau khi bỏ khoảng trắng ngoài.");
    }
    if (rawPercent === "") {
      throw new Error("Hãy nhập phần trăm, không để trống.");
    }
    const percent = Number(rawPercent);
    if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
      throw new Error("Phần trăm phải là số nguyên từ 0 đến 100.");
    }
    return { name, percent };
  }

  const picture = svgElement("svg", {
    viewBox: "0 0 480 180",
    width: 480,
    height: 180,
    role: "img",
    "aria-labelledby": "namespace-progress-title",
    "aria-describedby": "namespace-progress-description",
  });
  const title = svgElement("title", { id: "namespace-progress-title" });
  const description = svgElement("desc", { id: "namespace-progress-description" });
  const track = svgElement("rect", {
    x: 20, y: 24, width: 440, height: 28, rx: 6, fill: "#cbd5e1",
  });
  const fill = svgElement("rect", {
    x: 20, y: 24, width: 0, height: 28, rx: 6, fill: "#0f766e",
  });
  const label = svgElement("text", {
    x: 20, y: 88, fill: "#0f172a", "font-size": 22,
  });
  const embedded = svgElement("foreignObject", {
    x: 20, y: 106, width: 440, height: 60,
  });
  const note = document.createElementNS(HTML_NS, "div");
  note.setAttribute("class", "embedded-note");
  embedded.append(note);
  picture.append(title, description, track, fill, label, embedded);

  function assertVocabulary() {
    const shapes = [picture, title, description, track, fill, label, embedded];
    if (shapes.some((node) => node.namespaceURI !== SVG_NS) ||
        note.namespaceURI !== HTML_NS || embedded.localName !== "foreignObject") {
      throw new Error("Cây đồ họa không đúng namespace hoặc tên phần tử.");
    }
  }

  function render({ name, percent }) {
    fill.setAttribute("width", String(440 * percent / 100));
    label.textContent = `${percent}% hoàn thành`;
    note.textContent = `Bài đang học: ${name}.`;
    title.textContent = `Tiến độ: ${name}`;
    description.textContent = `${percent}% hoàn thành. Thanh đầy tương ứng với 100%.`;
  }

  function update() {
    try {
      const next = readState();
      assertVocabulary();
      render(next);
      status.textContent = `Đã cập nhật ${next.percent}% cho ${next.name}.`;
    } catch (error) {
      status.textContent = error.message;
    }
  }

  assertVocabulary();
  host.replaceChildren(picture);
  updateButton.addEventListener("click", update);
  resetButton.addEventListener("click", () => {
    nameInput.value = "Namespace DOM";
    percentInput.value = "40";
    update();
  });
  update();
})();
```

### Cách đọc kết quả, không chỉ nhìn hình

Sau khi tải, thanh màu có chiều rộng 176 đơn vị trong hệ tọa độ SVG vì `440 × 40 / 100 = 176`. Ghi `100`, bấm cập nhật, thanh tiến độ phải dài bằng thanh nền. Ghi `0`: chiều rộng phần tiến độ là 0, nhưng nền và dòng chữ vẫn cho biết trạng thái. Không coi một hình có chiều rộng 0 là bằng chứng node đó sai namespace.

Trong Console của trang, quan sát đúng hai lớp:

```js
const picture = document.querySelector("#visual > svg");
const embedded = picture.querySelector("foreignObject");
const note = embedded.firstElementChild;

console.table([
  { name: picture.localName, ns: picture.namespaceURI },
  { name: embedded.localName, ns: embedded.namespaceURI },
  { name: note.localName, ns: note.namespaceURI },
]);
console.log(picture.getAttribute("viewBox"));
```

Cả `svg` và `foreignObject` phải thuộc SVG; `div` phải thuộc HTML. Chuỗi `viewBox` là `0 0 480 180`. Có thể dùng Elements để chọn từng node, rồi xem `$0.namespaceURI` trong Console. Không kết luận từ màu tô cú pháp hay cách DevTools viết tên node.

Thiết kế này có bốn quyết định quan trọng:

1. **Factory chỉ tạo bộ từ vựng SVG.** Nó nhận các tên cố định trong mã, không suy từ nơi node sẽ được append. Chỗ tạo `div` HTML được viết riêng để ranh giới hiển nhiên.
2. **Giữ một cây, cập nhật dữ liệu.** Sau mount, mã chỉ thay width và text. Nó không xóa rồi dựng lại toàn bộ hình mỗi lần người học bấm, nên có một tập node để quan sát namespace ổn định.
3. **Dữ liệu vào được kiểm tra trước khi render.** Khi nhập phần trăm sai hoặc tên rỗng, hình cũ giữ nguyên và vùng trạng thái giải thích lỗi. Không có nửa hình đã đổi mà nửa còn lại dùng dữ liệu cũ do đầu vào không hợp lệ.
4. **Cả ghi chú lẫn tên bài đi qua textContent.** Người học đang nhập văn bản, không cấp một đoạn markup để parser tạo node. Tên có ký tự `<` vẫn là nội dung hiển thị, không làm thay đổi namespace của cây.

Ví dụ là một widget duy nhất nên hai id dùng cho mô tả đồ họa là cố định và không trùng trong trang. Nếu tạo nhiều widget, mỗi instance cần các id riêng và các giá trị `aria-labelledby`/`aria-describedby` tương ứng; không nhân bản cả bộ id mà không sửa tham chiếu.

Nhánh biên nên thử trong bản sao: xóa giá trị phần trăm rồi bấm cập nhật. Mã phải báo thiếu số; nó không biến chuỗi rỗng thành 0 một cách ngầm định. Thử `50.5`, `-1`, `101`: đều không đạt hợp đồng số nguyên 0–100. Khôi phục `60`, nhập tên chỉ có khoảng trắng: vẫn phải giữ hình cũ. Sau đó nhập tên hợp lệ để xác nhận widget phục hồi mà không cần tải lại trang.

Có một nhánh lỗi cấu trúc khác: đổi `id="visual"` trong HTML nhưng không đổi selector của mã. Console phải báo thiếu phần tử, không có widget bị mount một nửa. Đây là lỗi hợp đồng giữa HTML và JavaScript, không phải điều kiện cần thêm namespace URI khác.

## 6. Chẩn đoán hình không xuất hiện theo thứ tự kiểm chứng

Đọc lỗi theo lớp để tránh sửa sai phần đã đúng:

| Bằng chứng cần ghi | Câu hỏi thực tế | Hướng xử lý nếu không đạt |
| --- | --- | --- |
| File JS và Console | Mã đã tải và chạy đến mount chưa? | Sửa URL, lỗi cú pháp hoặc phần tử đầu vào bị thiếu trước |
| `namespaceURI`, `localName` | Node hình có đúng bộ từ vựng và đúng tên không? | Sửa factory; tạo lại node đúng thay vì gắn thêm `xmlns` |
| Vị trí trong cây | Hình nằm dưới SVG; HTML nằm trong vùng nhúng thích hợp không? | Sửa cách nối node và ranh giới SVG/HTML |
| Thuộc tính hình học | Width/height dương khi kịch bản yêu cầu; hình nằm trong vùng nhìn không? | Sửa dữ liệu hoặc tọa độ, không đổi namespace đã đúng |
| Thuộc tính/CSS | `fill`, visibility, display, vùng clipping có che mất nội dung không? | Tách lỗi trình bày khỏi lỗi danh tính node |
| Giá trị hiện hành | Mã đã render dữ liệu mới chưa hay đang giữ kết quả cũ vì đầu vào sai? | Đọc vùng trạng thái, kiểm tra quy tắc cập nhật |

Chẳng hạn, `rect.namespaceURI` đúng và width bằng `0` sau khi người học nhập 0 là kết quả mong đợi. Namespace sai nhưng CSS làm node có một hộp nhìn thấy cũng không chứng minh nó đã trở thành hình SVG đúng. Mỗi phép kiểm tra chỉ cung cấp bằng chứng cho lớp mà nó đo.

Khi gói code vẽ thành một hàm dùng lại, truyền một `Document` phù hợp hoặc lấy `host.ownerDocument` nếu hàm được thiết kế để dựng vào tài liệu của host. Cách chọn document tạo node và cách chọn namespace vẫn là hai quyết định riêng. Không cần bài này đọc hay sửa iframe hoặc tài liệu khác để thử được chúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Gọi createElement("rect") rồi nối dưới một svg thật. | Trong tài liệu HTML, node đó thuộc HTML; append không đổi namespace. Không có hợp đồng của hình rect SVG. | Sửa factory thành createElementNS với URI SVG, tạo lại node và kiểm tra cặp namespaceURI/localName trước khi nối. |
| Dùng URI SVG bắt đầu bằng https thay vì http. | URI là định danh chính xác của bộ từ vựng, không phải lựa chọn giao thức tải tài nguyên; chuỗi khác không nhận diện namespace SVG chuẩn. | Dùng hằng `http://www.w3.org/2000/svg`; khẳng định namespaceURI bằng chính hằng đó. Không Fetch URI để thử. |
| Thêm xmlns vào node sai để "đổi" nó thành SVG. | Ghi attribute không chạy lại quá trình tạo Element; danh tính node giữ nguyên. | Tạo node đúng bằng createElementNS rồi chuyển những attribute và dữ liệu cần giữ; đọc lại namespaceURI để xác nhận. |
| Viết foreignobject hoặc viewbox khi gọi API DOM. | API tạo node và đặt attribute không áp dụng toàn bộ bước điều chỉnh tên của HTML parser; tên sai không có cùng ý nghĩa. | Dùng foreignObject và viewBox đúng chữ hoa, đọc localName cùng getAttribute("viewBox"), rồi kiểm tra vùng hình học. |
| Đặt mọi attribute thường của rect vào namespace SVG bằng setAttributeNS. | Namespace của phần tử không tự là namespace của width, x hay fill; tạo attribute khác với loại hợp đồng mong đợi có thể khiến hình học không cập nhật. | Dùng setAttribute cho những tên không-prefix này; getAttributeNode("width").namespaceURI phải là null. Tra chuẩn nếu attribute thực sự có namespace. |
| Tạo div bằng factory SVG hoặc nối div trực tiếp vào vị trí hình học. | Node có danh tính hay vị trí không phù hợp với bố cục HTML; thấy tên div trong Elements không chứng minh vùng HTML hoạt động. | Tạo foreignObject thuộc SVG có vùng dương; tạo div thuộc HTML và nối nó làm con. Kiểm tra cả hai namespace. |
| Thấy hình không xuất hiện rồi đổi namespace dù rect đã đúng và width bằng 0. | Không gian hình học, CSS và dữ liệu là lớp khác danh tính node; 0% trong ví dụ hợp lệ nhưng không có thanh màu dài dương. | Đọc width, viewBox, vùng nhúng và trạng thái dữ liệu trước; thử 100% để đối chiếu với nền mà không sửa factory đúng. |

## Bài thực hành

Làm mỗi bài trên một cây mới trong tài liệu HTML của bản thử nghiệm. Các số và nhãn là dữ liệu học tập, không cần mạng hoặc dữ liệu thật. Ghi kết quả trước khi mở gợi ý.

1. **Bảng danh tính không dựa vào tên.** Tạo a bằng createElement("title"), b bằng createElementNS với URI SVG và "title", c bằng createElementNS(null, "rect"). Cả ba còn tách rời. Nộp bảng namespaceURI, localName, prefix và chọn node thích hợp để mô tả đồ họa SVG. Sau khi nối c vào một svg chuẩn, ghi namespaceURI của c lần nữa và giải thích.
2. **Tạo thanh có hợp đồng số.** Viết hàm createBar(doc, percent) trả về một svg có viewBox "0 0 200 20" và một rect cao 20, rộng 2 × percent. Chỉ chấp nhận số nguyên kiểu number từ 0 đến 100; lỗi đầu vào ném TypeError. Đầu ra cần kiểm chứng: 0 → width "0", 35 → "70", 100 → "200"; chuỗi "35", 35.5 và 101 đều bị từ chối. Nộp hàm và khẳng định namespace của hai phần tử, namespace attribute width.
3. **Vùng chú thích có hai bộ từ vựng.** Tạo svg có viewBox "0 0 240 80"; bên trong có foreignObject ở x=10, y=10, width=220, height=60. Vùng nhúng chứa div HTML mang đúng văn bản "HTML < SVG & DOM". Nộp mã dựng cây, bảng namespace/localName cho ba phần tử và giá trị textContent của div. Sau khi width của vùng nhúng đổi thành "0", ghi điều gì vẫn đúng về danh tính và điều gì cần đối chiếu về hiển thị.
4. **Sửa theo bằng chứng, không đổi mọi dòng.** Một hàm dựng bảng tạo svg bằng URI SVG nhưng đặt viewbox="0 0 240 80", tạo rect bằng createElement("rect"), và tạo foreignObject đúng namespace có width="0", height="60". Trong vùng đó, div cũng được tạo bằng URI SVG. Đầu ra mong đợi là thanh rộng 100 và ghi chú HTML hiện trong vùng 220 × 60. Nộp bảng bốn lỗi → lớp bị sai → thay đổi tối thiểu → phép khẳng định sau sửa. Không coi việc gán thêm xmlns hay đổi màu fill là cách sửa danh tính.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. a có namespace HTML, localName title, prefix null; b có namespace SVG, localName title, prefix null; c có namespace null, localName rect, prefix null. b là phần tử title của SVG. Sau append, c vẫn có namespace null vì nối cây không tạo lại phần tử; muốn có rect SVG phải tạo phần tử thay thế với URI SVG.
2. Có thể dùng triển khai sau. Kiểm tra kiểu và miền trước khi tạo cây tránh biến chuỗi hay số lẻ thành dữ liệu được chấp nhận ngoài ý muốn. Width 0 là trường hợp hợp lệ, không được nhầm với dữ liệu thiếu.

```js
function createBar(doc, percent) {
  if (typeof percent !== "number" || !Number.isInteger(percent) ||
      percent < 0 || percent > 100) {
    throw new TypeError("percent cần là số nguyên từ 0 đến 100.");
  }
  const ns = "http://www.w3.org/2000/svg";
  const svg = doc.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 200 20");
  const rect = doc.createElementNS(ns, "rect");
  rect.setAttribute("height", "20");
  rect.setAttribute("width", String(2 * percent));
  svg.append(rect);
  return svg;
}

const svg = createBar(document, 35);
const rect = svg.firstElementChild;
console.assert(svg.namespaceURI === "http://www.w3.org/2000/svg");
console.assert(rect.namespaceURI === svg.namespaceURI);
console.assert(rect.getAttribute("width") === "70");
console.assert(rect.getAttributeNode("width").namespaceURI === null);
```

3. Ba cặp mong đợi lần lượt là SVG/svg, SVG/foreignObject và HTML/div. Ví dụ dưới đây dùng URI tường minh ở mỗi chỗ tạo; textContent giữ dữ liệu nguyên dạng, không nhờ parser diễn giải dấu < thành thẻ.

```js
const svgNS = "http://www.w3.org/2000/svg";
const htmlNS = "http://www.w3.org/1999/xhtml";
const svg = document.createElementNS(svgNS, "svg");
svg.setAttribute("viewBox", "0 0 240 80");
const embedded = document.createElementNS(svgNS, "foreignObject");
for (const [name, value] of Object.entries({
  x: "10", y: "10", width: "220", height: "60",
})) embedded.setAttribute(name, value);
const note = document.createElementNS(htmlNS, "div");
note.textContent = "HTML < SVG & DOM";
embedded.append(note);
svg.append(embedded);
```

   textContent của div vẫn là đúng chuỗi đã giao. Đổi width thành "0" không đổi namespace hoặc cây con; vùng nhúng và nội dung của nó không được render với chiều rộng 0. Cần nối bản mẫu vào một host thích hợp trước khi quan sát hình, và không dùng mock cây để kết luận bố cục thực.
4. Bốn lỗi độc lập: (a) đổi viewbox thành viewBox để đúng attribute SVG, đọc lại đúng tên; (b) tạo lại rect bằng URI SVG, giữ hoặc đặt width="100", rồi xác nhận namespace và localName; (c) đặt width vùng nhúng từ "0" thành "220" trong khi giữ height="60", kiểm tra số đo hoặc hình sau khi nối; (d) tạo lại div bằng URI HTML, chuyển dữ liệu văn bản rồi nối dưới foreignObject và kiểm tra cặp HTML/div. Sửa từng lỗi gắn với lớp của nó; một width dương không chữa rect sai namespace, và namespace đúng không tự làm vùng 0 rộng ra.

</details>

### Thử nghiệm bổ sung trong bản sao

Thực hiện các phép thử dưới đây trong bản sao, khôi phục sau mỗi lượt để không cộng dồn nhiều nguyên nhân:

- Đổi đúng dòng tạo `fill` sang `document.createElement("rect")`, giữ các attribute. Đối chiếu `namespaceURI` trước và sau; xác định vì sao kiểm tra bộ từ vựng chặn mount. Kỳ vọng node sai mang namespace HTML, nên hàm kiểm tra ném lỗi trước khi host nhận cây.
- Giữ mọi node SVG đúng namespace nhưng đổi width của `foreignObject` thành `0`. So sánh dòng phần trăm SVG và ghi chú HTML. Giải thích vì sao không nên thay factory để chữa lỗi này. Kỳ vọng dòng phần trăm vẫn là SVG; vùng ghi chú rộng 0 không render, nhưng hai namespace vẫn đúng.
- Đổi riêng tên attribute `viewBox` thành `viewbox` trong bản thử, đọc cả hai qua `getAttribute()`. Ghi lại khác biệt giữa việc một attribute tồn tại và việc nó là đúng tên SVG cần dùng. Kỳ vọng `getAttribute("viewbox")` chứa chuỗi đã đặt còn `getAttribute("viewBox")` là null nếu chưa được đặt; không suy ra hình chắc chắn mất vì kích thước ngoài và quy tắc mặc định vẫn là các lớp khác.
- Gán tên bài là `HTML < SVG & DOM`, cập nhật, rồi kiểm tra `note.childNodes`. Đối chiếu vì sao dữ liệu hiển thị không tạo thêm thẻ con. Kỳ vọng ghi chú giữ chuỗi literal trong một Text node, không có Element mới do dấu <.
- Tạo một `title` HTML và một `title` SVG trong Console nhưng chưa nối chúng. Lập bảng `localName`/`namespaceURI`; giải thích vì sao so tên cục bộ thôi không đủ phân loại. Kỳ vọng cả hai có localName title nhưng một namespace HTML, một namespace SVG; prefix đều null.

Sau mỗi lượt, ghi một dự đoán, một giá trị DOM đã đọc và kết quả quan sát. Không dùng nhận xét “trình duyệt tự sửa hết” để thay cho việc xác định parser hay API nào đã tạo node.

## Câu hỏi tự kiểm tra

1. Vì sao URI namespace SVG phải giữ nguyên chuỗi http dù trang được mở qua HTTPS? Trình duyệt có phải tải URI ấy để tạo node không?
2. Một rect HTML được nối vào svg thật. Vì sao đối tượng cha đúng không đủ chứng minh node con là phần tử đồ họa SVG?
3. Vì sao đoạn markup SVG trong text/html có thể tạo đúng node trong khi createElement("rect") ở cùng trang lại tạo bộ từ vựng khác?
4. rect thuộc SVG nhưng attribute width của nó có namespace null. Hai giá trị này có mâu thuẫn không, và khi nào mới cần setAttributeNS?
5. Một foreignObject đúng namespace không hiện ghi chú. Tại sao kiểm tra chiều rộng, chiều cao và vị trí là bước tiếp theo hợp lý hơn đổi URI?
6. Tên bài nhập chứa dấu < và &. Vì sao ghi bằng textContent giữ ranh giới nội dung, nhưng vẫn không tự giải quyết mọi điều kiện về namespace, chiều dài và bố cục?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. URI ở đây là định danh chuẩn được so sánh theo giá trị, không là lựa chọn giao thức cho request. Đổi http thành https tạo định danh khác; tạo node không cần Fetch URI đó.
2. Append chỉ đổi quan hệ cây. Danh tính namespace được thiết lập khi tạo phần tử và không tự được nhận từ cha. Kiểm tra namespaceURI của chính rect và tạo lại nếu đã sai.
3. HTML parser có quy tắc foreign content và những điều chỉnh tên khi đọc markup; createElement là lời gọi API tạo một phần tử trong document, không parse lại vùng markup SVG. Với mã dựng đồ họa, chọn createElementNS tường minh.
4. Không mâu thuẫn. Mỗi Element và mỗi Attr có danh tính namespace riêng; width thông thường của rect không có namespace thuộc tính. Chỉ dùng setAttributeNS nếu hợp đồng attribute yêu cầu namespace, chẳng hạn xử lý thuộc tính XLink trong mã tương thích đã xác định.
5. Namespace chỉ giải thích loại phần tử. Vùng rộng/cao 0 bị tắt render; vùng nằm ngoài viewBox hoặc bị CSS che có thể không thấy dù danh tính đúng. Đối chiếu từng lớp bằng attribute và hiển thị thực tế.
6. textContent đưa chuỗi vào nội dung văn bản chứ không yêu cầu HTML parser tạo thẻ từ đầu vào ấy. Nó không chọn namespace cho node đã tạo, không kiểm tra giới hạn độ dài nghiệp vụ và không bảo đảm vùng SVG/HTML đủ chỗ hiển thị.

</details>

## Checklist nghiệm thu

- [ ] Danh tính từng hình được kiểm chứng bằng namespaceURI cùng localName, không chỉ tagName.
- [ ] Hằng URI SVG và HTML giữ đúng chuỗi định danh chuẩn, không đổi giao thức theo URL trang.
- [ ] Mọi phần tử đồ họa do JavaScript tạo dùng factory SVG tường minh.
- [ ] foreignObject giữ đúng tên có chữ O hoa, div bên trong thuộc namespace HTML.
- [ ] Các attribute hình học không-prefix có namespace null và giữ đúng tên viewBox.
- [ ] Dữ liệu 0%, 100%, số lẻ, ngoài miền và chuỗi rỗng được phân loại theo hợp đồng trước render.
- [ ] Tên người học nhập được gán bằng textContent và đã kiểm tra độ dài theo quy tắc ví dụ.
- [ ] Vùng foreignObject có kích thước dương khi cần hiển thị ghi chú; thử riêng nhánh width 0.
- [ ] Nhiều widget nếu được tạo có id mô tả riêng và tham chiếu ARIA đúng từng instance.
- [ ] Lỗi thiếu host hoặc node đầu vào không để giao diện bị gắn listener một phần; các lượt thử được khôi phục độc lập.

## Ghi nhớ

Chọn namespace tại **điểm tạo node**, kiểm tra tên cục bộ và đặt node vào vùng nội dung đúng với mục đích hiển thị. HTML parser, XML parser và API DOM không phải ba cách viết khác nhau của cùng một thao tác suy namespace. Với đồ họa tạo bằng JavaScript, factory SVG tường minh và một chỗ tạo HTML riêng giúp ranh giới dễ đọc, dễ thử và dễ sửa.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Document và createElementNS](https://dom.spec.whatwg.org/#dom-document-createelementns) — tra cứu cách chọn namespace, tên cục bộ, prefix và điều kiện tạo node; dùng cùng phần Document để đối chiếu `createElement()`.
- [WHATWG HTML Standard: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html) — tra quy tắc foreign content, điều chỉnh tên SVG và các điểm tích hợp khi nguồn được đọc dưới dạng HTML.
- [SVG 2: Embedded Content](https://svgwg.org/svg2-draft/embedded.html#ForeignObjectElement) — tra ý nghĩa của `foreignObject`, vùng hình học và nội dung thuộc bộ từ vựng khác.
- [SVG 2: Basic Data Types and Interfaces](https://svgwg.org/svg2-draft/types.html) — đối chiếu giao diện SVG, quy tắc tên và cách thuộc tính được phản chiếu trong DOM.
- [SVG 2: Linking](https://svgwg.org/svg2-draft/linking.html#XLinkRefAttrs) — tra thuộc tính URL reference và vị trí của XLink trong mã tương thích cũ.
- [W3C Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/) — tra namespace URI, qualified name, prefix và khai báo namespace trong nguồn XML; không dùng để thay thế quy tắc parser HTML.
