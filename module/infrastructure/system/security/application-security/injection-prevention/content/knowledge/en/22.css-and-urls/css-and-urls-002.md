# Style attribute: bảo vệ ranh giới dữ liệu khi tạo CSS inline

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `style` attribute là gì, vì sao trình duyệt diễn giải nó như **danh sách khai báo CSS** chứ không phải văn bản hiển thị, và tại sao dữ liệu chưa đáng tin không được quyền chọn toàn bộ CSS.
2. Phân biệt ba ranh giới: **HTML attribute parsing**, **CSS declaration/property/value parsing** và **URL/resource loading** bên trong một số CSS values.
3. Nhận diện lỗi nối `userInput` vào `style="..."`, gọi `setAttribute("style", raw)`, gán `element.style.cssText = raw`, hoặc cho phép client gửi object style tùy ý.
4. Thiết kế giao diện tùy biến bằng **class/variant/enum**, hoặc bằng **property cố định + giá trị được kiểm tra kiểu và miền giá trị** thay vì raw CSS string.
5. Áp dụng chính sách phù hợp với màu sắc, chiều rộng, phần trăm, độ trong suốt, URL hình nền, custom properties, `z-index`, `position` và thuộc tính làm thay đổi giao diện.
6. Hiểu giới hạn của HTML escaping, CSS escaping, sanitizer, framework style bindings, CSP và các quy tắc URL; tránh xem một hàm escape chung là lời giải.
7. Kiểm thử **computed style, DOM structure, network requests và quyền nghiệp vụ**, không chỉ kiểm tra một chuỗi có chứa `<script>` hay không.

Bài thuộc chương **CSS và URL** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung vào injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Đề bài trực tiếp là **Style attribute**: giữ quyền quyết định cấu trúc CSS ở phía ứng dụng, và chỉ đưa dữ liệu đã kiểm tra vào các vị trí giá trị cụ thể.

## 1. Style attribute là gì?

Trong HTML, `style` là một thuộc tính có nội dung CSS áp dụng cho phần tử:

~~~html
<span style="color: #176b87; font-weight: 600">
  Trạng thái đang xử lý
</span>
~~~

Browser không coi giá trị `style` là nội dung text hiển thị. Nó chuyển nội dung sang CSS parser, nhận các **declarations** như `color` và `font-weight`, rồi tham gia hệ thống cascade để tính style cuối cùng.

Một declaration thường có dạng:

~~~css
property-name: value;
~~~

Trong chuỗi CSS đó, dấu `:`, `;`, parentheses, quotes, comments và các token khác có vai trò ngữ pháp. Vì vậy không thể mặc định mọi ký tự từ người dùng trong `style` vẫn là **giá trị dữ liệu**.

### Ranh giới được phép

Giả sử một API cho chọn màu nhãn. Client được phép chọn:

~~~json
{
  "badgeColor": "ocean"
}
~~~

Ứng dụng sẽ ánh xạ `ocean` sang class hoặc màu đã duyệt. Client **không** được gửi:

~~~json
{
  "style": "color: red; position: fixed; inset: 0; z-index: 999999"
}
~~~

Chuỗi thứ hai có thể yêu cầu browser áp dụng nhiều declarations và thay đổi bố cục/UI ngoài phạm vi chọn màu. Mức tác động tùy cấu trúc trang và CSS khác, không mặc định là JavaScript execution; tuy vậy, nó đã vượt quyền chọn style mà sản phẩm dự định cấp.

## 2. Ba bộ phân tích cú pháp trong một giá trị style

~~~mermaid
flowchart TD
    A["Input HTTP / JSON / database / third party"] --> B["Parse, schema validation, authorization"]
    B --> C{"Ứng dụng gán dữ liệu vào đâu?"}
    C -->|HTML string| D["HTML attribute parser"]
    C -->|DOM style APIs| E["CSS property/value parser"]
    D --> E
    E --> F{"CSS property có URL hoặc resource?"}
    F -->|Có| G["URL parser + tải tài nguyên / chính sách mạng"]
    F -->|Không| H["Computed style / layout / paint"]
    G --> H
    H --> I["UI hiển thị, có thể ảnh hưởng nhận thức/hành vi"]
~~~

| Ranh giới | Dữ liệu có thể trở thành gì? | Kiểm soát chính |
|---|---|---|
| HTML attribute | Dấu nháy phá thuộc tính, cấu trúc tag thay đổi | Đừng nối HTML từ dữ liệu; DOM API hoặc template escaping đúng context |
| CSS declaration list | Một value biến thành nhiều property declarations | Không nhận raw `style`; property cố định |
| CSS property value | Giá trị có syntax riêng: dimension, color, function, keyword | Schema, enum, number/range, unit theo property |
| CSS URL/resource | `url(...)` hoặc tính năng tải tài nguyên | Chỉ nguồn ảnh/tài nguyên được phép, chính sách URL, CSP |
| Layout/UI | Che nút, overlay, ẩn nội dung, giả mạo thông báo | Allowlist thuộc tính và thiết kế UX; kiểm tra quyền |

**Điểm cốt lõi:** HTML-escape đúng cách có thể bảo vệ **cấu trúc attribute HTML** nhưng không tự giới hạn những CSS declarations mà browser sẽ hiểu trong giá trị style. CSS escaping cũng không giải quyết authorization hoặc URL policy.

## 3. Lỗi phổ biến: nội suy dữ liệu vào style attribute

Ứng dụng dùng server-side HTML template để hiển thị một thẻ trạng thái:

~~~javascript
// SAI: color có thể là toàn bộ CSS declaration suffix.
function buildBadgeHtml(color, title) {
  return '<span style="color: ' + color + '">' +
    title + '</span>';
}
~~~

Nếu `color` không chỉ là một mã màu đã kiểm tra, người gửi có thể làm phát sinh thêm các declarations ngoài ý định. Đồng thời, `title` được nối vào HTML text mà không có encoding, tạo một **HTML injection sink riêng**.

Vì vậy lỗi có **hai tầng**:

1. `color` có thể điều khiển cú pháp hoặc hành vi CSS.
2. `title` có thể điều khiển HTML markup nếu không được encode.

Sửa bằng DOM APIs:

~~~javascript
const SAFE_COLORS = new Map([
  ["ocean", "#176b87"],
  ["forest", "#1b6f3a"],
  ["slate", "#465569"]
]);

function createBadge(colorKey, rawTitle) {
  if (typeof colorKey !== "string" ||
      !SAFE_COLORS.has(colorKey)) {
    throw new Error("Unsupported badge color");
  }
  if (typeof rawTitle !== "string" ||
      rawTitle.length > 200) {
    throw new Error("Invalid title");
  }

  const span = document.createElement("span");
  span.className = "status-badge";
  span.style.color = SAFE_COLORS.get(colorKey);
  span.textContent = rawTitle;
  return span;
}
~~~

Giải pháp này bảo toàn:

- **Tag name** và tên `color` property do code quyết định.
- **Màu sắc** chọn từ exact allowlist.
- **Title** nằm trong text node, không được phân tích như HTML.
- Không có chỗ để client chèn thêm tên property như `position`, `display` hoặc `background-image`.

Nếu chỉ có vài lựa chọn màu, dùng **CSS class** thay style inline còn dễ quản trị hơn.

## 4. Cách ưu tiên: class hoặc variant thay vì CSS string

~~~css
.status-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.25rem 0.5rem;
  border-radius: 0.375rem;
  font-weight: 600;
}

.status-badge--ocean  { color: #176b87; }
.status-badge--forest { color: #1b6f3a; }
.status-badge--slate  { color: #465569; }
~~~

~~~javascript
const BADGE_VARIANTS = Object.freeze({
  ocean: "status-badge--ocean",
  forest: "status-badge--forest",
  slate: "status-badge--slate"
});

function applyBadgeVariant(element, rawVariant) {
  if (
    typeof rawVariant !== "string" ||
    !Object.prototype.hasOwnProperty.call(
      BADGE_VARIANTS, rawVariant
    )
  ) {
    throw new Error("Unsupported variant");
  }

  element.className =
    "status-badge " + BADGE_VARIANTS[rawVariant];
}
~~~

**Ưu điểm của class mapping:**

- API chỉ nhận một **khóa nghiệp vụ** ổn định, không nhận CSS.
- Style được review trong stylesheet và áp dụng nhất quán.
- Không cần inline style và dễ phù hợp với chính sách CSP không cho inline styles.
- Dễ kiểm tra tính tương phản, dark mode, responsive layout và accessibility.
- Thêm một class mới là thay đổi code có thể qua review, không tự mở thêm CSS capability.

### className có luôn an toàn?

`element.className = rawString` không biên dịch chuỗi thành HTML hoặc JavaScript, nhưng vẫn có thể làm element nhận những class đã tồn tại với tác dụng ngoài ý định, ví dụ ẩn nội dung hoặc thay theme. Do đó, nếu quyền của client **chỉ là chọn ba variant**, vẫn phải dùng mapping chính xác. An toàn khỏi HTML parsing không đồng nghĩa đã được ủy quyền chọn mọi class.

## 5. Khi cần giá trị động: property cố định + type/range

Một progress bar có thể cần chiều rộng dựa trên phần trăm từ server:

~~~javascript
function setProgress(progressElement, rawPercent) {
  if (
    typeof rawPercent !== "number" ||
    !Number.isFinite(rawPercent) ||
    rawPercent < 0 ||
    rawPercent > 100
  ) {
    throw new RangeError("Invalid progress percentage");
  }

  progressElement.style.width = rawPercent + "%";
  progressElement.setAttribute(
    "aria-valuenow",
    String(rawPercent)
  );
}
~~~

Điều đáng chú ý:

1. **Property name** `width` là hằng số trong code.
2. Input phải là **number** và **finite**, không phải chuỗi `"20%; position: fixed"`.
3. Miền `0...100` được kiểm trước khi chuyển thành string.
4. Ký tự `%` do ứng dụng thêm, không do client chọn unit tùy ý.
5. `aria-valuenow` được gán trong attribute có tên cố định, phục vụ accessibility; `progressElement` cần role/semantics phù hợp.

Đây là khác biệt giữa **giá trị hợp lệ có kiểu** và **raw CSS tokens**. Browser CSS parser vẫn có thể từ chối một số giá trị không phù hợp, nhưng chính sách nghiệp vụ cần **từ chối ngay ở layer validation**, không trông cậy CSS parser tự bỏ declaration lạ.

### Không biến số thành chuỗi quá sớm

~~~javascript
// Không nên: nhận tùy ý "30px", "30%", "calc(...)" từ client.
bar.style.width = req.body.width;
~~~

Nếu feature chỉ cho phép phần trăm tiến độ, phải nhận number và thêm `%` từ code. Nếu feature cho phép hai đơn vị cụ thể, định nghĩa **enum unit** riêng và range tương ứng; không chuyển raw unit string thành CSS.

## 6. Phân biệt style, setAttribute và cssText

Các API sau không có cùng phạm vi điều khiển:

~~~javascript
const el = document.getElementById("preview");

// Nguy hiểm nếu rawCss do client quyết định:
el.setAttribute("style", rawCss);
el.style.cssText = rawCss;

// Có cấu trúc hơn: tên property cố định.
el.style.color = checkedColor;
el.style.setProperty("color", checkedColor);
~~~

| API | Chức năng | Mức rủi ro nếu nhận raw input |
|---|---|---|
| `setAttribute("style", raw)` | Gán toàn bộ nội dung CSS style attribute | Client có thể chọn danh sách declarations |
| `style.cssText = raw` | Parse lại toàn bộ declaration list | Cùng nguy cơ multi-declaration |
| `style.color = raw` | Gán value của property `color` | Không dễ “thoát” thành property thứ hai, nhưng raw value vẫn cần validation |
| `style.setProperty("color", raw)` | Gán value một property cụ thể | Tách property name và value; vẫn cần value allowlist |
| `style.setProperty(rawName, rawValue)` | Client có thể chọn property name | Không phù hợp nếu không có exact property allowlist |
| `classList.add(serverMappedClass)` | Chọn lớp CSS được code duyệt | Thường tốt nhất cho tập biến thể hữu hạn |

Một số giá trị không hợp lệ được CSSOM bỏ qua hoặc khiến declaration không được áp dụng, nhưng **không xem hành vi từ chối của parser là input validation đầy đủ**. Giá trị hợp lệ cũng có thể gây tác động không mong muốn nếu ngữ nghĩa quá rộng (chẳng hạn hidden, overlay, external URL).

### Nhận định sai: “Gán style.color là chống mọi CSS injection”

Gán value cho property đã cố định giúp tránh chèn **tên property mới qua dấu chấm phẩy** theo cách ghép CSS declaration string. Nhưng nếu raw value chứa các function, CSS variables hoặc values được browser chấp nhận, nó có thể gây tác động trong **phạm vi property đó**. Đặc biệt với `backgroundImage`, `cursor`, `content` hoặc các thuộc tính có URL, phải kiểm tra URL/resource semantics.

## 7. HTML escaping không bảo vệ ngữ nghĩa CSS

Giả sử backend có encoder cho HTML attribute:

~~~html
<div style="color: SERVER_ENCODED_VALUE">Nội dung</div>
~~~

Attribute encoding đúng cách ngăn dữ liệu thoát dấu nháy hoặc tạo attribute HTML mới. Tuy vậy CSS parser **vẫn nhận được nội dung declaration** sau khi HTML parser giải mã attribute.

Ví dụ `red; position: fixed; inset: 0` không cần phá quote của HTML để có ý nghĩa CSS khi được ghép sau `color:`; dấu `;` vốn có nghĩa phân cách declarations trong CSS.

Do đó:

- **HTML attribute encoding** bảo vệ cấu trúc HTML attribute.
- **CSS value validation** bảo vệ cú pháp/ngữ nghĩa property và những giá trị được phép.
- **URL policy** bảo vệ đích tải tài nguyên nếu CSS property có URL.
- **Authorization/UX policy** bảo vệ người nào được phép thay giao diện nào.

Không dùng HTML escape function thay cho một **CSS allowlist**.

## 8. CSS escaping không phải “bộ vệ sinh style” phổ quát

Nhiều developer gặp `CSS.escape()` rồi dùng nó cho mọi nơi liên quan CSS. Nhưng `CSS.escape` được thiết kế để escape **CSS identifiers**, hữu ích khi tạo selectors từ một ID hoặc class name:

~~~javascript
const inputId = "invoice:2026";
const selector = "#" + CSS.escape(inputId);
const element = document.querySelector(selector);
~~~

Nó **không** có mục đích xác minh một CSS color, length, URL hay declaration list an toàn. `CSS.escape("red; position: fixed")` không tương đương một chính sách “chỉ cho phép màu”.

Phân biệt:

| Mục tiêu | Cơ chế |
|---|---|
| Tạo CSS selector từ ID đã kiểm | `CSS.escape` dành cho identifier, hoặc API không cần selector string |
| Chọn màu theme | Exact enum/class mapping hoặc color schema |
| Đặt progress width | Number + range + unit cố định |
| Đặt link URL | URL constructor + allowlist scheme/destination |
| Đặt ảnh nền từ resource | Resource ID đã kiểm quyền + URL đã duyệt, hoặc class mapping |
| Cho user nhập raw rich CSS | Tính năng rủi ro cao; tránh hoặc cô lập với parser/policy chuyên dụng |

**Không tồn tại một hàm escape chung** dùng an toàn cho HTML, JavaScript, CSS declarations, CSS strings, URLs và SQL cùng lúc.

## 9. Bảng phân loại các CSS properties theo rủi ro

| Nhóm | Ví dụ | Cần xem xét |
|---|---|---|
| Màu hiển thị | `color`, `background-color` | Chọn từ palette, contrast, không cho raw declarations |
| Kích thước | `width`, `height`, `font-size` | Number/range/unit, tránh layout phá vỡ |
| Hiển thị | `display`, `visibility`, `opacity` | Có thể ẩn/hiện nội dung, đánh lừa người xem |
| Vị trí/lớp phủ | `position`, `inset`, `z-index`, `transform` | UI redressing, che controls, đánh lừa thao tác |
| Tương tác | `pointer-events`, `cursor`, `user-select` | Thay hành vi click/cảm nhận UI |
| Tài nguyên | `background-image`, `list-style-image`, `cursor` | Có thể chứa `url(...)` và tải tài nguyên |
| Nội dung và custom props | `content`, `--theme-*` | Token có thể được dùng ở ngữ cảnh khác |
| CSS animation | `animation`, `transition` | Tác động UX, hiệu năng, khả năng tiếp cận |

Đây không phải danh sách cấm toàn bộ các properties. Cùng một property có thể hợp lệ trong một theme editor nội bộ nhưng không hợp lệ trong nhãn bình luận. **Chính sách phải dựa vào chức năng được cấp quyền**, không chỉ danh sách ký tự nguy hiểm.

## 10. CSS URL: một value có thể tạo yêu cầu mạng

Một số CSS properties có thể chứa hàm `url(...)`, ví dụ:

~~~css
.banner {
  background-image: url("/static/banner.svg");
}
~~~

Ở đây browser có thể tải ảnh hoặc resource qua mạng khi điều kiện rendering phù hợp. Nếu người dùng được quyền điều khiển `background-image` tùy ý, họ có thể khiến UI tham chiếu tài nguyên nằm ngoài danh sách ứng dụng cho phép.

Những rủi ro cần phân biệt:

- **Tải resource ngoài ý định:** trang gửi network request đến một host do dữ liệu quyết định; khả năng request thực tế phụ thuộc CSP, browser, mixed-content rules, chính sách URL và tài nguyên.
- **Theo dõi/metadata:** một request tới host ngoài có thể tiết lộ IP của client, thông tin mạng hoặc referrer theo cấu hình; không được mặc định browser sẽ gửi cookie của ứng dụng sang mọi host.
- **Giả mạo hình ảnh/giao diện:** ảnh hoặc asset có thể làm UI trông như nội dung hệ thống, tạo nút/phông nền đánh lừa.
- **Nguy cơ tải nội dung đặc biệt:** giao thức, `data:`, SVG, redirect và resource type cần được xem xét theo đúng browser/sink; không kết luận mọi CSS URL đều thực thi JavaScript.

### Không cho user gửi nguyên `url(...)`

~~~javascript
// SAI về thiết kế nếu imageCss do client nhập.
preview.style.backgroundImage = imageCss;
~~~

Giải pháp ưu tiên là nhận **resource ID**:

~~~json
{
  "backgroundId": "pattern-ocean"
}
~~~

và server/client dùng mapping đã duyệt:

~~~javascript
const APPROVED_BACKGROUNDS = Object.freeze({
  "pattern-ocean": "bg-ocean",
  "pattern-slate": "bg-slate",
  "plain": "bg-plain"
});

function setBackgroundVariant(element, rawId) {
  if (
    typeof rawId !== "string" ||
    !Object.prototype.hasOwnProperty.call(
      APPROVED_BACKGROUNDS, rawId
    )
  ) {
    throw new Error("Unsupported background");
  }

  element.classList.remove("bg-ocean", "bg-slate", "bg-plain");
  element.classList.add(APPROVED_BACKGROUNDS[rawId]);
}
~~~

~~~css
.bg-ocean { background-image: url("/assets/ocean.png"); }
.bg-slate { background-image: url("/assets/slate.png"); }
.bg-plain { background-image: none; }
~~~

Client chỉ chọn một variant. Các URL và CSS declarations nằm trong stylesheet của ứng dụng.

### Nếu nghiệp vụ thật sự cho URL tùy biến

Ví dụ người dùng được upload ảnh nền cho profile:

1. Backend tiếp nhận upload, xác thực định dạng/dung lượng, kiểm quyền và phát hành **asset ID**.
2. Ứng dụng gắn asset ID với một URL nội bộ được backend quản lý, thay vì lưu CSS raw string.
3. Resource được phục vụ theo chính sách content type, origin và access control.
4. Frontend chọn `assetId`, backend trả URL phù hợp; policy về host/protocol có thể kiểm bổ sung.
5. Tùy loại resource, ưu tiên dùng `<img>` với `src` được validate thay vì phải xây `background-image: url(...)` từ string.

Nếu bắt buộc xây CSS URL literal, cần dùng **CSS string/URL serialization đúng ngữ pháp và API được hỗ trợ**, đồng thời validate scheme, host, redirect và resource. Đừng cho client gửi raw `url(...)` hoặc tưởng `encodeURIComponent` là bộ bảo vệ CSS declaration đa ngữ cảnh.

## 11. Đừng nhầm CSS URL với JavaScript URL

Trong lịch sử, một số trình duyệt cũ từng có tính năng CSS nguy hiểm như `expression(...)` (CSS expressions của Internet Explorer đời cũ). Các trình duyệt hiện đại không có chung cơ chế thực thi JavaScript qua CSS thông thường.

Vì vậy, mô tả chính xác hơn về CSS injection hiện đại là **thay đổi giao diện, ảnh hưởng tương tác, tải tài nguyên, gây lỗi chính sách hoặc hỗ trợ những chuỗi tấn công khác**, chứ không khẳng định một đoạn CSS bất kỳ là JavaScript execution.

Tuy nhiên, còn hai ranh giới khác có thể tạo XSS thực sự:

- Nếu dữ liệu chèn vào `style="..."` qua **HTML string** và có thể thoát dấu nháy/attribute, nó có thể ảnh hưởng markup/attributes bên ngoài style, bao gồm những HTML sinks nguy hiểm.
- Nếu dữ liệu CSS sau đó được đưa vào **`innerHTML`, `<script>`, một template engine hoặc framework escape bypass**, thì đó là một parser mới có khả năng thực thi khác.

Không nên test an toàn CSS bằng cách chỉ hỏi “`javascript:` có chạy trong `background-image` hay không”. Một browser cụ thể không chạy JavaScript từ CSS URL vẫn có thể cho phép **một URL tài nguyên không được duyệt**, hoặc một style declaration gây UI redressing.

## 12. CSS custom properties: slot dữ liệu có thể đổi nghĩa ở nơi sử dụng

Custom properties như `--theme-color` được định nghĩa với cú pháp:

~~~css
.card {
  --theme-color: #176b87;
  color: var(--theme-color);
}
~~~

Lưu ý: CSS custom properties có thể giữ các **token sequences** rộng hơn nhiều so với một CSS color hợp lệ. Nếu bạn làm:

~~~javascript
// CẦN THẬN TRỌNG nếu rawValue từ client.
card.style.setProperty("--theme-color", rawValue);
~~~

thì việc property name bắt đầu bằng `--` không tự tạo một sandbox. Giá trị có thể được sử dụng ở nhiều nơi khác nhau:

~~~css
.card {
  color: var(--theme-color);
  border-color: var(--theme-color);
}
~~~

Trong trường hợp trên, một value không phù hợp với màu có thể làm declaration trở thành invalid. Nhưng nếu cùng một custom property được sử dụng trong một **ngữ cảnh URL, image, content, transform hoặc layout** do CSS khác định nghĩa, khả năng và tác động sẽ thay đổi.

### Cần bảo vệ nơi khai báo và nơi tiêu thụ

| Vị trí | Câu hỏi |
|---|---|
| `setProperty("--theme-color", value)` | Giá trị có thực sự được kiểm thành một màu hợp lệ được phép không? |
| `color: var(--theme-color)` | CSS var được chèn vào property ngữ nghĩa nào? |
| `background-image: var(--theme-banner)` | Có thể thành image URL ngoài danh sách không? |
| `content: var(--label-token)` | Có làm thay đổi UI hoặc text hiển thị ngoài ý định không? |
| `transform: var(--motion)` | Có phá layout hoặc accessibility không? |

Mô hình an toàn hơn:

~~~javascript
const COLORS = new Set(["#176b87", "#1b6f3a", "#465569"]);

function setApprovedCssVariable(element, rawColor) {
  if (
    typeof rawColor !== "string" ||
    !COLORS.has(rawColor)
  ) {
    throw new Error("Unsupported theme color");
  }
  element.style.setProperty("--theme-color", rawColor);
}
~~~

Hãy kiểm tra **tất cả nơi tiêu thụ custom property** trong CSS. Một biến được duyệt cho `color` không nên được dùng lại ở `background-image` hoặc một property có ngữ nghĩa khác mà không thiết kế lại policy.

## 13. CSS không chỉ gây XSS: UI redressing và quyền điều khiển giao diện

Một nội dung user-controlled được phép hiển thị bên trong trang tài khoản có thể gây ảnh hưởng nghiêm trọng nếu được áp dụng raw `style`:

~~~css
position: fixed;
inset: 0;
z-index: 999999;
opacity: 1;
pointer-events: auto;
~~~

Các declarations này (nếu được áp dụng trong layout phù hợp) có thể khiến phần tử che phủ giao diện khác. Tác động có thể là:

1. Che thông tin cảnh báo, quyền hoặc trạng thái thật.
2. Tạo một lớp phủ giống modal/thông báo hệ thống, làm người dùng thao tác sai.
3. Ẩn hoặc thay đổi khả năng click vào các controls.
4. Làm nội dung trông như đến từ một nguồn đáng tin hơn.
5. Gây giảm khả năng truy cập hoặc làm trang khó sử dụng.

**Đây là UI redressing/HTML-CSS injection impact**, không nhất thiết có JavaScript execution. Không nên gộp mọi vấn đề CSS vào “XSS” rồi chỉ tìm payload có `<script>`.

### Quyền thay theme không phải quyền sửa toàn bộ style

Nếu sản phẩm bán tính năng “chọn màu nhãn”, người dùng chỉ được thay palette. Họ không có quyền chọn `position`, `display`, `z-index`, `pointer-events` hoặc `content`. Dù một property hợp lệ trong CSS, nó vẫn có thể **trái hợp đồng nghiệp vụ**.

Nguyên tắc thiết kế: **quyền UI càng hẹp, CSS surface nên càng hẹp**. Enum/class mapping là phương án rất phù hợp.

## 14. Kiểm tra màu sắc: regex có ích nhưng không phải policy đầy đủ

Một sản phẩm có thể cho người dùng chọn màu lục giác sáu chữ số thay vì chỉ vài màu:

~~~json
{
  "accentColor": "#176b87"
}
~~~

Nếu chức năng thật sự cho phép **mọi màu HEX 6 chữ số**, có thể kiểm kiểu và format chính xác:

~~~javascript
const HEX_6 = /^#[0-9a-fA-F]{6}$/;

function parseHexColor(raw) {
  if (typeof raw !== "string" || !HEX_6.test(raw)) {
    throw new TypeError("Expected #RRGGBB color");
  }
  return raw.toLowerCase();
}

function applyAccent(element, rawColor) {
  element.style.backgroundColor = parseHexColor(rawColor);
}
~~~

Ví dụ chỉ cho phép `#RRGGBB`; không tự chấp nhận `rgb()`, `hsl()`, `color-mix()`, `var()`, `currentColor` hoặc `url(...)` vì chúng không nằm trong hợp đồng.

### Tại sao regex ở đây chấp nhận được?

Regex này **không cố phân tích toàn bộ CSS language**. Nó xác nhận một **định dạng con cực nhỏ và xác định**: dấu `#` theo sau đúng sáu ký tự hex. Đây là schema validation có ngữ nghĩa cụ thể.

Nhưng màu hợp lệ không tự đảm bảo trải nghiệm an toàn: có thể cần kiểm **độ tương phản**, mức độ dễ đọc, trạng thái disabled/warning và các yêu cầu accessibility. Một màu gần trắng trên nền trắng có thể làm chữ khó đọc dù không có injection.

### Hỗ trợ alpha

Nếu nghiệp vụ cần alpha, có thể định nghĩa rõ `#RRGGBBAA` hoặc một số `opacity` hữu hạn trong miền `0..1`. Không nhận một chuỗi CSS tùy ý như `"transparent; ..."` khi chỉ muốn thay alpha.

## 15. Kiểm tra dimensions, ranges và units

Một ứng dụng cho chỉnh chiều rộng thẻ:

~~~javascript
function setCardWidth(element, input) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    typeof input.amount !== "number" ||
    !Number.isFinite(input.amount) ||
    !["px", "%"].includes(input.unit)
  ) {
    throw new TypeError("Invalid width");
  }

  if (input.unit === "px") {
    if (input.amount < 160 || input.amount > 600) {
      throw new RangeError("Width px outside policy");
    }
  } else if (input.amount < 20 || input.amount > 100) {
    throw new RangeError("Width percent outside policy");
  }

  element.style.width = input.amount + input.unit;
}
~~~

Điểm cần kiểm:

- **Number.isFinite** loại NaN và Infinity; không ép string thành number một cách âm thầm.
- Unit được chọn từ **mảng hằng** thay vì user tự nối `"vh; ..."`.
- Khoảng hợp lệ khác nhau giữa `px` và `%`.
- Nếu app cho phép decimal, cần policy về độ chính xác và các giá trị cực nhỏ.
- Một dimension có range hợp lệ vẫn có thể làm layout xấu; cân nhắc responsive rules hoặc CSS classes.

### Không nhận calc() tùy ý

`calc()` là một tính năng CSS hợp pháp, nhưng nếu nhu cầu chỉ là một số phần trăm tiến độ, cho phép một string `calc(...)` từ client là **mở rộng ngôn ngữ không cần thiết**. Nếu nghiệp vụ cần công thức, hãy mô hình hóa dạng dữ liệu có kiểu hoặc các phương án đã duyệt, không coi raw CSS function như một con số.

## 16. CSS priority và !important

CSS có quy tắc cascade và priority. Nếu một API nhận raw declarations, client có thể thêm `!important` (nơi parser chấp nhận) và tác động tới những style khác, tùy cascade/layer/source.

Trong CSSOM, `setProperty` có tham số thứ ba biểu diễn priority:

~~~javascript
const box = document.createElement("div");

// Priority được quyết định bởi ứng dụng.
box.style.setProperty("color", "#176b87", "");

// Một số trường hợp nội bộ có thể dùng priority "important",
// nhưng không cho người dùng tự chọn phần này.
box.style.setProperty("font-weight", "600", "important");
~~~

Tham số `priority` chỉ nên được chọn từ code, không được client gửi raw. Ngoài ra, `style.setProperty` cần **property name cố định** nếu feature không cho phép chọn property; giá trị đã validate vẫn phải tuân theo range/enum.

Trong hệ thống theme, hãy ưu tiên khai báo priority trong stylesheet được review và để CSS cascade xử lý, thay vì tạo một API cho nhập `!important` hoặc tùy ý thay thứ tự/precedence.

## 17. Style attribute trong HTML server-rendered

Nhiều ứng dụng có render trang trên server bằng template:

~~~html
<span style="color: UNTRUSTED_COLOR">...</span>
~~~

Ngay cả khi template engine tự escape attribute theo HTML context, bản thân `UNTRUSTED_COLOR` vẫn cần **CSS value validation**. Ngoài ra, tên tag, attribute và URL phải được giới hạn bởi template đáng tin.

### Phương án ưu tiên: server chỉ trả variant

Server xây view model:

~~~json
{
  "label": "Đang xử lý",
  "variant": "ocean"
}
~~~

Template chọn class từ registry:

~~~text
variant=ocean  -> status-badge--ocean
variant=forest -> status-badge--forest
variant=slate  -> status-badge--slate
~~~

Tên class và style definitions do ứng dụng sở hữu. `label` được HTML text-escape theo framework template hoặc render thành text node ở frontend. Không để API nhận `htmlStyle`, `cssText` hoặc `customDeclaration` chỉ vì template engine hỗ trợ output raw.

### Nếu phải render style attribute

1. Parse/validate thành một kiểu cụ thể ở server trước khi render.
2. Chỉ xây property names cố định từ code.
3. Serialize value với **cú pháp CSS phù hợp** do ứng dụng kiểm soát.
4. Để template engine thực hiện **HTML attribute escaping** của chuỗi cuối cùng theo ngữ cảnh HTML.
5. Không chèn data vào attribute unquoted, không bật raw/unescaped output.
6. Test trên HTML parser thật, kiểm `element.style` sau khi trình duyệt đọc.

Không có “escape one layer” đủ khi chuỗi đi qua **nhiều ngôn ngữ lồng nhau**.

## 18. Nối style string qua dữ liệu đã lưu: second-order injection

Một dịch vụ có thể lưu lựa chọn giao diện vào database:

~~~json
{
  "widgetId": "sales-overview",
  "theme": "forest",
  "widthPercent": 65
}
~~~

Sẽ không an toàn nếu một phiên bản cũ lưu một trường `rawStyle` và trang dashboard mới thực hiện:

~~~javascript
// SAI: dữ liệu trong database vẫn chưa đáng tin.
widget.setAttribute("style", savedWidget.rawStyle);
~~~

Đây có thể là một lỗi **second-order style injection**: dữ liệu được tạo trước, có thể bởi một người khác, rồi sau này trở thành CSS source khi UI render.

Hướng phù hợp:

- Lưu các trường **có kiểu**: `theme`, `widthPercent`, `fontScale` theo schema.
- Khi đọc lại, **revalidate** vì dữ liệu cũ, import hoặc chỉnh sửa từ hệ thống khác có thể không tuân schema mới.
- Map theme sang class; map width sang property cố định với number/range.
- Không fallback sang `cssText = rawStyle` khi alias không nhận ra.
- Từ chối hoặc migrate cấu hình cũ một cách có kiểm soát.
- Kiểm quyền sửa widget và quyền xem dashboard/tenant độc lập với chính sách CSS.

Việc dữ liệu được ghi bằng SQL prepared statement không biến nó thành CSS an toàn. Prepared statement chỉ bảo vệ SQL syntax ở thời điểm ghi/đọc.

## 19. Framework style bindings: giúp tách cấu trúc nhưng không cấp quyền

Các frontend frameworks thường có API dành cho inline styles. Điểm tốt là **tên property và giá trị có thể được biểu diễn riêng**, thay vì ghép thành một HTML attribute string. Nhưng ứng dụng vẫn phải kiểm **các property mà client được quyền chọn**.

### React: style object với property cố định

~~~jsx
const ACCENT_COLORS = {
  ocean: "#176b87",
  forest: "#1b6f3a",
  slate: "#465569"
};

function Badge({ label, variant }) {
  if (!Object.prototype.hasOwnProperty.call(
    ACCENT_COLORS, variant
  )) {
    return null;
  }

  return (
    <span
      className="status-badge"
      style={{ color: ACCENT_COLORS[variant] }}
    >
      {label}
    </span>
  );
}
~~~

`style={{ color: ... }}` biểu diễn property `color` riêng, không phải raw CSS declaration string. React interpolation trong text position cũng giúp hiển thị `label` như dữ liệu.

Không nên biến một object do client gửi thành toàn bộ style:

~~~jsx
// SAI về policy nếu reqStyle từ người dùng có thể chứa mọi CSS property.
<div style={reqStyle}>Nội dung</div>
~~~

React không xem `style` object là mã JavaScript được eval tùy ý, nhưng cho người dùng đặt mọi property vẫn mở **CSS capability** quá rộng. Những properties như `position`, `display` hay `backgroundImage` có thể trái phạm vi tính năng.

### Vue: :style và class binding

~~~html
<!-- Chỉ các properties được app định nghĩa -->
<div :style="{ color: approvedColor, width: widthPercent + '%' }">
  {{ label }}
</div>
~~~

Các giá trị `approvedColor` và `widthPercent` phải là kết quả validation/mapping phù hợp, không lấy trực tiếp raw CSS string mà chưa kiểm.

Với vài variants, chọn class:

~~~html
<div :class="approvedVariantClass">{{ label }}</div>
~~~

Không nên cho một JSON `styleObject` bất kỳ chạy thẳng vào `:style="styleObject"` nếu chức năng chỉ cho phép một màu hoặc kích thước.

### Angular: style property binding

~~~html
<div [style.color]="approvedColor"
     [style.width.%]="widthPercent">
  {{ label }}
</div>
~~~

Ví dụ minh họa Angular template syntax: property names và đơn vị phần trăm được **template quyết định**. Component cần validate `approvedColor` theo enum/format và `widthPercent` là number/range.

Angular có cơ chế security contexts và sanitization theo loại binding. Dù vậy, dùng framework không thay cho **business policy**: một value hợp lệ về CSS vẫn có thể làm UI khó đọc hoặc sai quyền. Không đánh dấu dữ liệu chưa đáng tin thành trusted bằng các escape-bypass APIs.

### Svelte và các framework khác

Khi dùng style directive hoặc style object, cũng cần giữ property name cố định và value được giới hạn. Framework có thể escape nội dung HTML của text interpolation, nhưng **escaping text không tự áp dụng lên CSS value** hoặc URL. Ngoài ra các APIs raw HTML như `{@html ...}` tạo một ranh giới khác.

### Quy tắc xuyên framework

1. Tránh nhận field `style`, `styleObject`, `css` hoặc `customCss` không giới hạn từ người dùng cuối.
2. Chuyển UI choices thành các trường có kiểu, enum và phạm vi.
3. Giữ **tên CSS property** do code quyết định.
4. Kiểm URL/resource khi value có thể chứa URL.
5. Không bỏ bảo vệ HTML text, attribute và URL của các bindings còn lại.

## 20. CSS trong rich HTML và sanitization

Một trình soạn thảo có thể cho nhập HTML:

~~~html
<p style="color: red">Một đoạn văn</p>
~~~

Khi HTML sanitizer cho phép `style` attribute nguyên vẹn, ứng dụng có thể mở đường để người dùng chọn CSS declarations không thuộc rich-text policy, dù đã cấm event attributes.

### Hướng mặc định: không cho raw style attribute trong rich content

Nếu rich text chỉ cần paragraph, bold, italic, danh sách và link, hãy:

- Allowlist tags cần thiết.
- Allowlist attributes cần thiết như `href`, `title` (và kiểm URL riêng).
- **Không cho phép `style`** nếu sản phẩm không có yêu cầu tùy biến CSS.
- Dùng classes do ứng dụng định nghĩa để thể hiện các kiểu định dạng được cho phép.
- Sanitize markup cuối cùng **trước HTML sink**, kiểm lại khi thay sanitizer hoặc rendering pipeline.

Ví dụ DOMPurify minh họa:

~~~javascript
import DOMPurify from "dompurify";

function sanitizeAllowedRichHtml(rawHtml) {
  if (typeof rawHtml !== "string") {
    throw new TypeError("Expected HTML string");
  }

  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em", "ul", "ol", "li", "a"
    ],
    ALLOWED_ATTR: ["href", "title"],
    FORBID_ATTR: ["style"]
  });
}
~~~

Đây là **chính sách ví dụ**, không đảm bảo đầy đủ mọi URL/destination business rules. Cần kiểm version và cấu hình DOMPurify, các HTML/SVG namespaces và bước xử lý sau sanitize. Không dùng `ALLOWED_ATTR` như một thay thế cho scheme/host allowlist nếu ứng dụng cần chính sách chặt hơn.

### Nếu thực sự cho phép màu chữ trong rich text

Không trả lại quyền nhập `style` tùy ý. Hãy thiết kế một định dạng có cấu trúc như:

~~~json
{
  "kind": "text",
  "value": "Nội dung cần nhấn mạnh",
  "tone": "warning"
}
~~~

Renderer chọn class từ `tone` allowlist. Nếu editor chỉ xuất HTML, cần một **CSS declarations parser/sanitizer chuyên dụng**, property allowlist, type/range validation và tests theo browser; không chỉ split chuỗi theo dấu chấm phẩy. CSS strings, functions, comments và escapes làm một parser đơn giản dễ sai.

## 21. Nội dung email và HTML được chia sẻ qua kênh khác

Một số email clients sử dụng inline styles thường xuyên. Điều này làm thiết kế “cấm tất cả style attributes” có thể không phù hợp trong **email template do server sở hữu**, nhưng không có nghĩa cho người dùng tự chèn CSS vào email là an toàn.

Phân biệt:

- **Email template đáng tin**: tags/styles được tạo từ hệ thống; biến người dùng được text/attribute encode theo ngữ cảnh.
- **Rich email do user tạo**: HTML và CSS phải được đưa qua policy riêng trước khi preview/gửi.
- **Web preview email**: nội dung HTML từ email không tự an toàn khi hiển thị trong origin của web app; cần sanitizer, iframe/origin isolation và policy thích hợp.
- **Email clients khác nhau**: mỗi client xử lý CSS khác nhau. Kiểm thử chỉ ở một browser không chứng minh hành vi trên mọi email client.

Nếu chỉ cần tên khách hàng trong email, đừng biến nó thành `style` hoặc HTML fragment; nó là **văn bản**.

## 22. Content Security Policy đối với inline styles

**Content Security Policy (CSP)** là một lớp phòng vệ trình duyệt giúp hạn chế nguồn style/script và một số hành vi tải tài nguyên. Với CSS, các directives có thể liên quan:

~~~http
Content-Security-Policy: style-src-elem 'self'; style-src-attr 'none'; img-src 'self'; object-src 'none'
~~~

Đây chỉ là **minh họa cấu trúc policy**, chưa phải header đầy đủ cho mọi ứng dụng. `style-src-elem` quản lý stylesheets/style elements trong các browser hỗ trợ; `style-src-attr` áp dụng cho inline style attributes trong phạm vi chính sách hỗ trợ. `img-src` có thể hạn chế tải ảnh, gồm các ảnh tham chiếu từ CSS.

### Những giới hạn cần biết

1. Browser support và fallback của các CSP directives khác nhau theo trình duyệt/phiên bản. Phải thử trên target browsers.
2. Nonce được dùng phổ biến cho **style elements** được phép, không coi nó tự cấp quyền cho mọi `style` attribute do user tạo.
3. Tác động của CSP đối với **CSSOM property setters** có chi tiết khác với HTML inline style attributes trong các môi trường thực tế; không dựa vào CSP để “vô hiệu hóa” mọi gán `element.style.color`.
4. CSP có thể giảm khả năng tải resource ngoài, nhưng không phải lớp kiểm quyền chọn theme/color, hoặc biện pháp ngăn mọi UI redressing.
5. `Content-Security-Policy-Report-Only` dùng để quan sát, **không chặn** theo cách enforcement header làm.
6. Nếu ứng dụng có thể dùng classes/stylesheets thay inline attributes, chính sách `style-src-attr 'none'` thường dễ áp dụng hơn.

Về nguyên tắc, **CSP là phòng vệ chiều sâu**, còn nguyên nhân style injection phải được xử lý ở data model và CSS sink.

## 23. Kiểm soát URL và tài nguyên sau CSS

Ngay cả khi `background-image` nhận một URL từ backend, nên xác định những câu hỏi:

| Câu hỏi | Ý nghĩa |
|---|---|
| URL có scheme gì? | `https:`, relative path, `data:` hay scheme khác? |
| Host có được cho phép? | Tài nguyên nội bộ, CDN đáng tin hoặc user upload origin cô lập? |
| URL có chứa credentials không? | Không muốn nhúng thông tin xác thực vào URL hoặc log |
| Resource có quyền truy cập không? | Một ID/URL tồn tại không chứng minh caller được đọc |
| Có redirect không? | Redirect có thể thay đổi đích; khi backend fetch phải kiểm tiếp |
| Content type và file format là gì? | PNG/JPEG/WebP, SVG hoặc định dạng đặc biệt |
| Request có thể gửi metadata gì? | Network origin, referrer, cookies tùy policy |
| Có giới hạn tài nguyên không? | Kích thước, số request, cache, ảnh động và chi phí rendering |

**Lưu ý ngữ cảnh:** SSRF là khi **server** thực hiện request tới một đích do nguồn không tin cậy ảnh hưởng; CSS `url(...)` thông thường làm **browser** tải tài nguyên. Hai rủi ro có liên quan đến URL nhưng khác origin/quyền mạng và cách phòng vệ. Không nhầm một CSS image request với server-side SSRF.

Khi backend resize ảnh hoặc proxy tài nguyên cho UI, lúc đó URL cũng có thể trở thành **server-side fetch input**, cần thêm chính sách SSRF đầy đủ.

## 24. Bảo vệ tài nguyên và dữ liệu trên nhiều tenant

Một dashboard cho người dùng tùy biến theme:

~~~json
{
  "dashboardId": "dash-42",
  "theme": "ocean",
  "widthPercent": 70
}
~~~

Các trường hợp cần phân biệt:

1. User được phép xem dashboard nhưng không được phép sửa giao diện.
2. User được sửa dashboard của mình nhưng không được sửa dashboard tenant khác.
3. User chỉ được chọn ba theme do sản phẩm duyệt, không được upload raw CSS.
4. Một dashboard công khai có thể hiển thị cho người khác; style do người tạo chọn có thể ảnh hưởng UI của người xem.
5. Người có quyền cao có thể bật plugin/theme mới, nhưng người dùng cuối không mặc nhiên được chọn CSS/code ngoài allowlist.

Backend phải kiểm **dashboard ownership/tenant/role/capability** trước khi lưu tùy chọn. Frontend cần validate khi áp dụng để bảo vệ sink; backend validation và authorization mới là biện pháp ngăn việc lưu/sửa tài nguyên trái quyền. Một enum theme đúng định dạng không tự chứng minh user có quyền sửa dashboard.

## 25. Chuẩn hóa và xử lý nhiều tầng

Một request có thể đến từ JSON, form hoặc URL query. Các giá trị có thể bị decode/canonicalize:

~~~json
{
  "accentColor": "#176b87",
  "widthPercent": 65
}
~~~

Quy trình hợp lý:

1. **Parse giao thức** một cách nhất quán ở backend/frontend.
2. Kiểm kiểu cuối cùng (`string` vs `number` vs object/array/null).
3. Kiểm enum, length, range và unit đã được chỉ định rõ.
4. Không tự decode hay nối thêm một raw CSS string **sau validation**.
5. Chọn property/class từ code.
6. Áp dụng CSS value được tạo từ giá trị đã kiểm.
7. Khi tải dữ liệu từ database hoặc queue, revalidate theo schema hiện hành.

Một số dạng text có thể được HTML entity-encode, URL-encode hoặc CSS-escape theo các bước khác nhau. Đừng xây chuỗi CSS bằng cách nghĩ rằng “đã decode/escape ở tầng trước nên có thể tin”. Quan trọng là **giá trị sau tất cả bước parse** và **ngữ pháp của parser kế tiếp**.

### Lỗi kiểu dữ liệu trong JavaScript

~~~javascript
// Không tốt: object hoặc string bất kỳ có thể bị ép kiểu.
element.style.opacity = request.opacity;
~~~

Hướng đúng:

~~~javascript
function parseOpacity(raw) {
  if (
    typeof raw !== "number" ||
    !Number.isFinite(raw) ||
    raw < 0.25 ||
    raw > 1
  ) {
    throw new RangeError("Opacity outside policy");
  }
  return raw;
}

element.style.opacity = String(parseOpacity(request.opacity));
~~~

Miền `0.25..1` là **chính sách minh họa** giúp tránh ẩn nội dung hoàn toàn; một ứng dụng khác có thể chọn range khác hoặc không cho chỉnh opacity. Ngay cả opacity hợp lệ vẫn cần cân nhắc accessibility và việc ẩn những cảnh báo bắt buộc.

## 26. Kiến trúc end-to-end cho widget có giao diện tùy biến

Ví dụ một trang báo cáo cho phép chủ sở hữu widget chọn theme và chiều rộng. UI hiển thị cho nhiều người trong cùng tổ chức.

~~~mermaid
flowchart TD
    A["Client gửi widgetId, theme, widthPercent"] --> B["Backend parse schema + unknown fields policy"]
    B --> C["Authorize: user được sửa widget / tenant?"]
    C --> D["Lưu giá trị typed, không lưu CSS"]
    D --> E[("Database")]
    E --> F["API đọc: kiểm quyền + projection"]
    F --> G["Frontend revalidate response shape"]
    G --> H["theme → exact class mapping"]
    G --> I["widthPercent → finite number + %"]
    H --> J["DOM / stylesheet do ứng dụng kiểm soát"]
    I --> J
    J --> K["Computed style theo policy"]
~~~

### Hợp đồng request

~~~json
{
  "widgetId": "widget-sales-42",
  "theme": "ocean",
  "widthPercent": 70
}
~~~

Không chấp nhận những trường như `style`, `cssText`, `html`, `propertyName`, `backgroundUrl`, `priority`, `selector` hoặc `extraCss` khi tính năng chỉ cần theme và width.

### Phía frontend

~~~javascript
const THEME_CLASSES = Object.freeze({
  ocean: "widget-theme-ocean",
  forest: "widget-theme-forest",
  slate: "widget-theme-slate"
});

function applyWidgetSettings(widget, config) {
  if (
    config === null ||
    typeof config !== "object" ||
    Array.isArray(config) ||
    typeof config.theme !== "string" ||
    !Object.prototype.hasOwnProperty.call(
      THEME_CLASSES, config.theme
    ) ||
    typeof config.widthPercent !== "number" ||
    !Number.isFinite(config.widthPercent) ||
    config.widthPercent < 30 ||
    config.widthPercent > 100
  ) {
    throw new Error("Invalid widget settings");
  }

  widget.classList.remove(
    "widget-theme-ocean",
    "widget-theme-forest",
    "widget-theme-slate"
  );
  widget.classList.add(THEME_CLASSES[config.theme]);
  widget.style.width = config.widthPercent + "%";
}
~~~

Không dùng `widget.style.cssText = config.style`. Mục tiêu là để code định nghĩa **hai khả năng cụ thể**: chọn một class trong ba class và thay `width` trong miền được phép. Không tự nạp ảnh, đặt vị trí hay thay event handlers.

## 27. Backend schema và authorization: chặn sai từ nguồn

Frontend validation hữu ích để bảo vệ DOM sink, nhưng người dùng có thể gọi API trực tiếp. Backend cần kiểm **dữ liệu và quyền** trước khi lưu.

Ví dụ JavaScript phía server:

~~~javascript
const THEMES = new Set(["ocean", "forest", "slate"]);
const SETTINGS_FIELDS = new Set([
  "theme",
  "widthPercent"
]);

function validateSettingsPayload(raw) {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new Error("Invalid settings body");
  }

  for (const key of Object.keys(raw)) {
    if (!SETTINGS_FIELDS.has(key)) {
      throw new Error("Unknown settings field");
    }
  }

  if (typeof raw.theme !== "string" ||
      !THEMES.has(raw.theme)) {
    throw new Error("Unsupported theme");
  }

  if (
    typeof raw.widthPercent !== "number" ||
    !Number.isFinite(raw.widthPercent) ||
    raw.widthPercent < 30 ||
    raw.widthPercent > 100
  ) {
    throw new Error("Width out of range");
  }

  // Chỉ trả các field đã được cho phép, không truyền nguyên raw object.
  return {
    theme: raw.theme,
    widthPercent: raw.widthPercent
  };
}

async function updateWidgetSettings(
    request,
    auth,
    widgetRepository,
    authorization
) {
  if (typeof request.widgetId !== "string") {
    throw new Error("Invalid widget ID");
  }

  const settings = validateSettingsPayload(request.settings);

  // Phải kiểm quyền trên resource và tenant thực tế.
  await authorization.requireCanEditWidget(
    auth,
    request.widgetId
  );

  return widgetRepository.updateSettings(
    request.widgetId,
    settings
  );
}
~~~

`widgetRepository` và `authorization` là những interface **giả định** do ứng dụng triển khai. Trong hệ thống đa tenant, việc cập nhật phải được ràng buộc đúng widget/tenant tại database operation (chẳng hạn kiểm ownership trong điều kiện update) để tránh kiểm quyền trên một đối tượng nhưng ghi nhầm đối tượng khác. Với concurrency hoặc resource ownership có thể thay đổi, cần thiết kế atomicity phù hợp.

### Vì sao không dùng Object.assign(style, rawObject)?

~~~javascript
// SAI: người dùng được quyết định tập CSS properties.
Object.assign(widget.style, request.settings.styles);
~~~

Mẫu trên cho phép input ảnh hưởng trực tiếp tới tên properties. Chỉ validate object “là object” không đủ. Ngay cả một object có key `color`, `position`, `display`, `backgroundImage` hợp lệ theo JavaScript vẫn có thể vượt phạm vi tính năng.

Đừng dùng object spread với `styles` chưa được duyệt khi chỉ cần hai field nghiệp vụ. Tạo object mới **chỉ chứa các field đã xác nhận** như hàm `validateSettingsPayload`.

## 28. Ma trận kiểm thử Style attribute injection

| Kịch bản | Đầu vào/điều kiện | Kỳ vọng |
|---|---|---|
| Theme hợp lệ | `"ocean"` | Chọn class được duyệt |
| Theme không hỗ trợ | `"debug"` | Bị từ chối; không tạo class mới |
| Input giống declaration | `"red; position: fixed"` | Không thể làm màu hoặc raw style |
| Property injection | Body chứa `style` hoặc `cssText` | Backend từ chối unknown fields |
| Client chọn tên property | `propertyName="z-index"` | Không được phép |
| Client chọn priority | `priority="important"` | Không được phép |
| HTML attribute quote | Chuỗi chứa dấu `"` | Không thoát HTML attribute; không tạo attribute mới |
| HTML tag | Chuỗi chứa `<img>` | Text vẫn qua text API; không sinh tag |
| CSS comment/semicolon | Chuỗi `"red;/*...*/"` | Không parse như multi-declaration |
| Giá trị HEX đúng | `#176b87` | Được chấp nhận nếu schema màu cho phép |
| Giá trị HEX sai | `#12345`, `#zzzzzz` | Từ chối |
| HSL/function tùy ý | `color-mix(...)` | Từ chối nếu schema chỉ là HEX |
| CSS variable | `var(--something)` | Từ chối nếu policy chỉ nhận màu literal |
| Width hợp lệ | `70` (number) | Tạo `width: 70%` |
| Width là string | `"70%"` | Từ chối nếu schema yêu cầu number |
| Width có dấu chấm phẩy | `"70%; position:fixed"` | Từ chối kiểu |
| Width NaN/Infinity | Giá trị JS không hữu hạn | Từ chối |
| Width âm/quá 100 | `-1`, `101` | Từ chối |
| Unit ngoài danh mục | `"vh"`, `"calc(...)"` | Từ chối |
| CSS URL | `url(https://unapproved.invalid/a)` | Không có đường tải tài nguyên ngoài policy |
| Data/SVG resource | `data:` hoặc SVG ngoài hợp đồng | Từ chối nếu không cho phép |
| CSS overlay | `position:fixed;inset:0` | Không thể tạo từ input chỉ chọn theme |
| Dữ liệu đã lưu | Record có `rawStyle` từ phiên bản cũ | Revalidate/migrate; không gán cssText |
| Theme bị thu hồi | Alias không còn trong registry | Fail closed, không fallback |
| Tenant khác | ID widget đúng format nhưng sai quyền | Không lưu cấu hình |
| Admin preview | Theme từ người dùng hiện trên dashboard admin | Không tạo inline declarations ngoài policy |
| CSP | Inline styles bị chính sách chặn ở browser hỗ trợ | Không dựa vào CSP để thay schema |
| Framework `style` object | Raw object chứa properties ngoài schema | Chỉ ánh xạ đúng keys đã duyệt |
| Custom property | Value được dùng ở `url()` consumer | Kiểm đúng ngữ cảnh tiêu thụ |
| Script-looking input | Chuỗi trông như JavaScript | Không biến thành HTML/JS; vẫn kiểm style semantics |

### Điều nên kiểm ở DOM/computed style

1. Số lượng **declarations** trong `element.style` không vượt những properties đã được code chủ động đặt.
2. Không xuất hiện `position: fixed`, `z-index` cao, `background-image` ngoài policy, `display:none` hoặc những properties bị cấm do input tạo ra.
3. Giá trị `width` và màu/theme sau khi CSS cascade được tính là kết quả mong đợi.
4. Không có HTML attributes/elements ngoài dự kiến do server string interpolation.
5. Không có network request tới hosts do input tùy ý quyết định.
6. Test trên các đường tạo mới, tải lại, preview và export sử dụng cùng dữ liệu.

Không chỉ assert rằng request trả HTTP `400` hoặc `200`. Một ứng dụng có thể từ chối payload nhưng đã render preview không an toàn trước khi response được xử lý; hoặc một route khác tải dữ liệu từ database rồi áp dụng raw CSS.

## 29. Unit tests: giá trị có kiểu và allowlist

Ví dụ với Node.js `node:test`; giả định hàm `validateSettingsPayload` được export từ module ứng dụng:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import { validateSettingsPayload } from "./widget-settings.js";

test("accepts an approved theme and numeric width", () => {
  const parsed = validateSettingsPayload({
    theme: "ocean",
    widthPercent: 70
  });

  assert.deepEqual(parsed, {
    theme: "ocean",
    widthPercent: 70
  });
});

test("rejects an extra style property", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean",
      widthPercent: 70,
      style: "position: fixed"
    }),
    /Unknown settings field/
  );
});

test("rejects a declaration string as a theme", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean; position: fixed",
      widthPercent: 70
    }),
    /Unsupported theme/
  );
});

test("rejects a string for numeric width", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean",
      widthPercent: "70%; z-index: 9999"
    }),
    /Width out of range/
  );
});

test("rejects unsupported keys and array payloads", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean",
      widthPercent: 70,
      extraCss: "display:none"
    }),
    /Unknown settings field/
  );
  assert.throws(
    () => validateSettingsPayload([]),
    /Invalid settings body/
  );
});

test("rejects out-of-range and non-finite values", () => {
  for (const width of [-1, 0, 101, NaN, Infinity]) {
    assert.throws(
      () => validateSettingsPayload({
        theme: "forest",
        widthPercent: width
      }),
      /Width out of range/
    );
  }
});

test("does not accept inherited object property names", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "constructor",
      widthPercent: 70
    }),
    /Unsupported theme/
  );
});
~~~

Những test này kiểm **data model và policy**. Chúng không thực thi browser CSS parser. Phải kết hợp browser tests để xác minh code render áp dụng đúng policy và không có đường `cssText` ẩn trong một component khác.

### Test giá trị màu

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import { parseHexColor } from "./theme-policy.js";

test("accepts exact six-digit color only", () => {
  assert.equal(parseHexColor("#176B87"), "#176b87");
  assert.throws(
    () => parseHexColor("#12345"),
    /Expected #RRGGBB color/
  );
  assert.throws(
    () => parseHexColor("red; position: fixed"),
    /Expected #RRGGBB color/
  );
  assert.throws(
    () => parseHexColor("var(--theme-color)"),
    /Expected #RRGGBB color/
  );
});
~~~

Trường hợp màu `#RRGGBB` được chấp nhận vì **nghiệp vụ cụ thể** cho phép đúng format đó, không phải bởi regex có thể sanitize mọi CSS.

## 30. Browser integration test: xác minh DOM và CSSOM

Các unit tests chưa kiểm được cách trình duyệt parse style. Một browser test nên xác nhận **sau khi tải lại dữ liệu đã lưu**, ứng dụng vẫn chỉ áp dụng những kiểu được phép.

Ví dụ Playwright **minh họa**, giả định có endpoint lưu settings và trang dashboard dùng component ở mục 26:

~~~javascript
import { test, expect } from "@playwright/test";

test("approved theme stays within the style policy", async ({ page }) => {
  // Đăng nhập/fixture test được cấu hình riêng trong dự án.
  const save = await page.request.put(
    "/api/widgets/widget-sales-42/settings",
    {
      data: { theme: "ocean", widthPercent: 70 }
    }
  );
  expect(save.ok()).toBeTruthy();

  await page.goto("/dashboards/test-dashboard");
  const widget = page.locator(
    '[data-widget-id="widget-sales-42"]'
  );

  await expect(widget).toHaveClass(/widget-theme-ocean/);
  const applied = await widget.evaluate((el) => ({
    width: el.style.width,
    position: el.style.position,
    zIndex: el.style.zIndex,
    backgroundImage: el.style.backgroundImage
  }));

  expect(applied.width).toBe("70%");
  expect(applied.position).toBe("");
  expect(applied.zIndex).toBe("");
  expect(applied.backgroundImage).toBe("");
});

test("cannot persist arbitrary inline declarations", async ({ page }) => {
  const response = await page.request.put(
    "/api/widgets/widget-sales-42/settings",
    {
      data: {
        theme: "ocean",
        widthPercent: 70,
        cssText: "position: fixed; inset: 0"
      }
    }
  );

  expect(response.status()).toBe(400);
});
~~~

Test trên cần điều chỉnh **response codes, data attributes, authentication và CSS contract** theo ứng dụng thật. Nếu component có những inline properties được duyệt khác, đừng assert chúng luôn rỗng; thay bằng exact allowlist dành cho component đó. Browser test này không thay cho authorization test trên tenant/owner hoặc resource.

### Kiểm tra external resource requests

Nếu một tính năng có images/backgrounds, nên có test quan sát network để bảo đảm input không tạo URL ngoài danh mục. Để tránh liên hệ host ngoài trong môi trường test, dùng **route interception**:

~~~javascript
import { test, expect } from "@playwright/test";

test("untrusted style URL never triggers external fetch", async ({ page }) => {
  const unexpectedRequests = [];

  // Chặn request trước khi nó đi ra mạng nếu ứng dụng có lỗi.
  await page.route("https://css-probe.invalid/**", async (route) => {
    unexpectedRequests.push(route.request().url());
    await route.abort();
  });

  const rejected = await page.request.put(
    "/api/widgets/widget-sales-42/settings",
    {
      data: {
        theme: "ocean",
        widthPercent: 70,
        backgroundUrl: "https://css-probe.invalid/probe.png"
      }
    }
  );
  expect(rejected.status()).toBe(400);

  await page.goto("/dashboards/test-dashboard");
  expect(unexpectedRequests).toHaveLength(0);
});
~~~

Đây vẫn là **test template**: route fixture phải thực sự tải record của test, không được bị cache khiến bạn tưởng dữ liệu mới đã được xử lý. Một ứng dụng chỉ áp dụng background khi widget xuất hiện trong viewport có thể cần cuộn vào vùng hiển thị để quan sát. Không sử dụng host thật hoặc account production để thử requests này.

### Kiểm tra computed style

`element.style` phản ánh các **inline declarations**, còn `getComputedStyle(element)` phản ánh style cuối cùng do cascade. Cả hai đều hữu ích:

~~~javascript
const state = await widget.evaluate((el) => ({
  inlineWidth: el.style.width,
  computedWidth: getComputedStyle(el).width,
  computedPosition: getComputedStyle(el).position
}));
~~~

Nếu policy là `position: static` hoặc theme không làm thay đổi position, computed position giúp phát hiện style khác (stylesheet, selector, inherited/cascade) đang ảnh hưởng UI. Nhưng computed width thường tính ra **pixels** chứ không phải `70%`; so sánh cần hiểu layout fixture và viewport, không assert hai chuỗi phải bằng nhau.

## 31. Đánh giá một vùng style qua code review

Một code review tốt theo **dòng dữ liệu từ source tới sink**, không chỉ tìm một từ khóa:

~~~text
Source:
  request.theme, request.width, savedWidget.rawStyle,
  import.css, webhook.description, AI-generated style suggestion

Transformation:
  JSON parse, string concat, template literal,
  object spread, CSS value conversion, URL construction

Sink:
  style attribute trong HTML template
  element.setAttribute("style", ...)
  element.style.cssText
  element.style.property
  element.style.setProperty
  framework style object / property binding
  rich HTML sanitizer + innerHTML

Outcome:
  CSS declarations, computed layout,
  browser resource requests, UI changes
~~~

### Dấu hiệu cần tìm trong source

~~~text
style="
setAttribute("style"
style.cssText
style.setProperty
Object.assign(element.style
dangerouslySetInnerHTML
v-html
{@html
th:utext
backgroundImage
url(
--theme-
style-src-attr
~~~

Đây là những **điểm cần xem xét**, không phải tất cả đều là lỗi. Một `style.setProperty("color", APPROVED_HEX)` hợp lệ rất khác một `style.cssText = req.body.css`.

### Câu hỏi dành cho reviewer

1. Tính năng thật sự cần bao nhiêu lựa chọn style? Có thể dùng variant enum/class không?
2. Raw input có điều khiển **tên CSS property** không?
3. Với một property cố định, giá trị được validate theo ngữ nghĩa/range của nó hay chỉ kiểm “không có dấu chấm phẩy”?
4. Giá trị có đi qua CSS `url(...)`, `var(...)`, `calc(...)` hoặc một function khác không?
5. Nếu URL xuất hiện, scheme/host/resource rights có được kiểm không?
6. Dữ liệu có được HTML-attribute encoded khi render server-side không?
7. Sau khi HTML-escape, có CSS parser nào vẫn hiểu raw declarations không?
8. Có một đường hiển thị khác (email/admin/rich text) xử lý cùng dữ liệu không?
9. Cấu hình lưu từ version cũ có được revalidate hoặc migrate không?
10. Có tests sau reload xác minh style ngoài policy không được thêm không?

## 32. Các sai lầm thường gặp

| Nhầm lẫn | Vì sao không đúng | Thay bằng |
|---|---|---|
| “HTML-escape giá trị style là đủ” | CSS vẫn parse declaration list sau HTML parsing | Value schema/property allowlist |
| “Chỉ CSS, không thể nguy hiểm” | Có thể che UI, đổi hành vi, tải resource | Giới hạn CSS capability |
| “Đã dùng DOM API nên không còn injection” | `style.cssText` vẫn parse raw CSS | Property cố định + typed value |
| “`CSS.escape` làm sạch mọi CSS” | Dành cho identifiers/selectors | Validation theo property |
| “Chỉ cần cấm dấu `;`” | Không giới hạn các CSS functions/giá trị có tác động | Enum/range/language subset |
| “Browser bỏ invalid value là đủ” | Value hợp lệ vẫn có thể trái chính sách | Validate ở application boundary |
| “Input có thể chọn mọi style key trong React” | Framework style object không là permission model | Map chỉ keys được duyệt |
| “Lưu qua ORM là CSS an toàn” | Database không đổi mức tin cậy dữ liệu | Revalidate trước khi render |
| “URL đã được CSS escaped thì an toàn” | Còn scheme/host/resource/network policy | URL allowlist + resource ID |
| “`style-src-attr` giải quyết mọi CSS injection” | Browser/CSSOM contexts và UI redressing khác nhau | CSP + source/sink policy |
| “Custom properties không thể gây vấn đề” | Tokens được sử dụng trong properties khác | Kiểm cả consumer contexts |
| “Cho phép mọi `style` trong sanitized HTML” | Vượt rich-text policy | Cấm style hoặc parser/policy chặt |
| “Không chạy JavaScript nghĩa là không có style injection” | UI có thể bị thay đổi ngoài quyền | Test DOM, computed style, network |
| “URL tải bởi CSS chính là SSRF” | CSS thông thường tải ở browser, SSRF là server-side | Phân biệt network context |
| “Regex kiểm FQCN/class names có liên quan” | CSS property/value không phải Java class selector | Dùng đúng CSS schema |

## 33. Checklist an toàn cho style attribute

1. Đã xác định **người dùng được phép thay những khía cạnh giao diện nào** chưa?
2. API có chặn raw `style`, `cssText`, `extraCss`, `propertyName` nếu không cần không?
3. Có thể dùng enum/class mapping thay inline styles không?
4. Nếu phải dùng inline style, **property name có cố định trong code** không?
5. Input number có kiểm finite, range, đơn vị và precision không?
6. Input color có đi qua exact palette/HEX schema thay vì nhận raw CSS expression không?
7. Có ngăn user chọn `position`, `z-index`, `display`, `pointer-events` khi không thuộc tính năng không?
8. Nếu sử dụng CSS custom properties, có xem xét **mọi nơi biến được dùng** không?
9. Các properties chứa URL có nguồn tài nguyên và host được kiểm duyệt không?
10. Có phân biệt browser CSS resource request với server-side SSRF không?
11. Ở server-side HTML templates, có cả HTML attribute escaping lẫn CSS value validation không?
12. Có tránh parse raw CSS bằng `setAttribute("style")`, `cssText` hoặc object spread chưa kiểm không?
13. Ở React/Vue/Angular, style bindings có chỉ chứa **keys do code chọn** không?
14. Với HTML sanitizer, `style` attribute có bị cấm khi rich text không cần CSS không?
15. Có kiểm SVG/MathML/iframe, Markdown plugins và bước tạo HTML sau sanitization không?
16. CSP có đúng với nhu cầu inline style/stylesheet và browser support không?
17. Có authorization trên user/tenant/resource trước khi lưu theme không?
18. Dữ liệu cũ từ database/import/queue có được validate lại không?
19. Unit tests có test chuỗi giống declaration, URL, sai kiểu và values ngoài range không?
20. Browser tests có kiểm **CSSOM/computed styles, DOM và network requests** không?
21. Có kiểm accessibility, contrast, layout overflow và mobile views không?
22. Có bảo đảm khi lỗi validation thì không fallback sang raw CSS không?

Checklist này áp dụng cho **mỗi đường xuất ra HTML hoặc DOM**, không chỉ form cấu hình ban đầu.

## 34. Bài tập tình huống: tùy biến thẻ báo cáo của hệ thống nhiều tenant

Một nền tảng báo cáo có các trang dashboard mà nhiều thành viên cùng xem. Chủ sở hữu được phép:

- Chọn một trong ba theme `ocean`, `forest`, `slate`.
- Chọn độ rộng widget từ 30 đến 100 phần trăm.
- Chọn màu nhấn với định dạng `#RRGGBB`, nhưng màu phải đáp ứng yêu cầu tương phản tối thiểu của thiết kế.
- Chọn ảnh bìa đã upload **qua asset ID**, không nhập CSS URL.
- Nhập tiêu đề widget dưới dạng văn bản thuần, có thể chứa ký tự `<`, `>`, `&`, dấu nháy.

Ứng dụng có trang chỉnh sửa, trang công khai nội bộ, trang quản trị và email preview.

### Ví dụ request hợp lệ

~~~json
{
  "widgetId": "w-2048",
  "theme": "ocean",
  "widthPercent": 65,
  "accentColor": "#176b87",
  "coverAssetId": "asset-ocean-17",
  "title": "Doanh thu <Q4>"
}
~~~

### Yêu cầu triển khai

1. **Schema:** xác định đúng sáu fields; từ chối `style`, `cssText`, `extraCss`, `backgroundUrl`, `selector`, `onClick`, `propertyName` và mọi unknown field.
2. **Authentication/authorization:** chỉ chủ sở hữu hoặc vai trò được ủy quyền mới sửa widget; phải kiểm `widgetId` thuộc tenant tương ứng.
3. **Theme:** dùng class mapping tĩnh; không tạo CSS class name trực tiếp từ raw string nếu chính sách chỉ có ba lựa chọn.
4. **Width:** kiểu number hữu hạn, miền 30–100; unit `%` do code thêm.
5. **Accent color:** đúng HEX 6 chữ số, có thể bổ sung kiểm tương phản với foreground/background phù hợp.
6. **Cover asset:** resource ID được backend tra cứu và kiểm owner/tenant/publication status, rồi map sang URL/asset do ứng dụng sở hữu.
7. **Title:** ghi dữ liệu gốc và render bằng `textContent` hoặc escaped template text; không đi vào CSS style source.
8. **CSP:** giải thích liệu kiến trúc dùng inline property `width` hay classes width variants, tác động tới chính sách `style-src-attr`.
9. **Testing:** viết cả unit tests của schema và browser tests từ lúc lưu đến khi các trang khác render.
10. **Migration:** một phiên bản cũ lưu `rawCss` trong database. Xác định cách chuyển dữ liệu cũ sang các trường có kiểu, xử lý bản ghi không thể mapping và không dùng fallback `style.cssText`.

### Những đầu vào cần thử

~~~json
{
  "widgetId": "w-2048",
  "theme": "ocean",
  "widthPercent": 65,
  "accentColor": "#176b87",
  "coverAssetId": "asset-ocean-17",
  "title": "Báo cáo có dấu < và >",
  "cssText": "position: fixed; inset: 0; z-index: 999999"
}
~~~

Kết quả mong đợi: request bị **từ chối** vì `cssText` là field ngoài schema. Backend không chỉ im lặng lưu field này rồi bỏ qua ở UI hiện tại; lưu dữ liệu không thuộc policy có thể gây second-order injection ở consumer hoặc phiên bản phần mềm sau.

Thử thêm:

~~~text
theme = "constructor"
theme = "ocean; background-image: url(...)"
widthPercent = "65%; position: fixed"
widthPercent = 101
accentColor = "var(--theme-color)"
accentColor = "#12345"
coverAssetId = ID của asset thuộc tenant khác
title = "<strong>Phân tích</strong>"
~~~

Với các giá trị không hợp lệ về schema, yêu cầu phải bị từ chối. Với `title`, giá trị được chấp nhận nếu đúng chính sách văn bản và phải được hiển thị nguyên văn, không tạo thẻ `strong`. Với `coverAssetId`, định dạng hợp lệ chưa chứng minh quyền truy cập.

### Phác thảo renderer an toàn

~~~javascript
function renderWidget(node, data, assetResolver) {
  if (
    !node ||
    !data ||
    typeof data.title !== "string" ||
    typeof data.theme !== "string" ||
    typeof assetResolver !== "function"
  ) {
    throw new Error("Invalid widget inputs");
  }

  // Chính sách theme và width do hàm ở các mục trước xác nhận.
  applyWidgetSettings(node, data);

  const title = document.createElement("h3");
  title.textContent = data.title;

  const image = document.createElement("img");
  image.alt = "";

  // assetResolver chỉ trả URL đã được server/ứng dụng phê duyệt.
  image.src = assetResolver(data.coverAssetId);

  node.replaceChildren(title, image);
}
~~~

Đây là phần **rendering policy**. `assetResolver` phải được triển khai với cơ chế resource authorization và URL policy, không đơn giản trả nguyên `data.coverAssetId` hoặc URL do client tự chọn. Nếu cần `accentColor`, có thể đặt qua `style.setProperty("--widget-accent", parseHexColor(data.accentColor))` khi CSS consumers đều dùng nó ở **vị trí màu** đã kiểm soát.

### Tiêu chí đánh giá bài tập

Một lời giải đạt yêu cầu khi chỉ ra rõ:

- Ranh giới giữa **request JSON**, **schema/authorization**, **CSS class/property value**, **URL resource** và **DOM text**.
- Người dùng được phép chọn **những yếu tố nào** và không thể chọn **những điều khiển nào**.
- Vì sao HTML attribute escaping, CSP và một CSS sanitizer đơn lẻ không thay cho typed CSS policy.
- Unit tests và browser tests xác minh không phát sinh property trái quyền, external requests hoặc markup ngoài dự kiến.
- Cách xử lý an toàn với dữ liệu đã lưu và các consumer khác.

## 35. Câu hỏi tự kiểm tra

1. Vì sao `style` attribute không được coi như một trường văn bản thông thường?
2. Có những parser nào có thể xử lý dữ liệu được chèn vào `style="..."` khi HTML được tạo bằng chuỗi?
3. HTML attribute escaping bảo vệ ranh giới nào? Nó có bảo vệ CSS declaration list không?
4. Khi chỉ cần người dùng chọn ba màu, vì sao mapping sang CSS classes tốt hơn raw CSS?
5. `style.cssText = raw` khác `style.color = checkedColor` ở mức quyền điều khiển gì?
6. `setAttribute("style", raw)` và `style.setProperty("color", value)` có cùng nguy cơ không?
7. `CSS.escape` phù hợp để escape loại chuỗi nào? Vì sao không dùng nó để xác minh CSS color?
8. Vì sao cần `Number.isFinite`, range và unit cố định cho một chiều rộng dạng phần trăm?
9. Một color value đúng `#RRGGBB` có tự bảo đảm contrast/accessibility không?
10. Có những thuộc tính nào có thể làm UI bị che phủ hoặc đánh lừa người xem dù không thực thi JavaScript?
11. Vì sao `background-image` và `cursor` cần xem xét nguồn URL?
12. CSS image URL do browser tải có luôn là SSRF không? Khi nào server-side fetch mới tạo vấn đề SSRF?
13. Custom property `--theme-banner` có thể nguy hiểm ở điểm tiêu thụ nào?
14. CSS `!important` và cascade có liên quan gì tới quyền tùy biến giao diện?
15. Nếu React nhận `style={req.body.styles}`, framework đã kiểm chính sách business properties chưa?
16. Trong Vue/Angular, property bindings có thay thế việc kiểm giá trị/range ở backend không?
17. Vì sao rich HTML sanitizer không nên cho phép `style` mặc định khi sản phẩm chỉ cần bold/italic?
18. CSP `style-src-attr` giúp gì và tại sao không thể thay việc loại bỏ raw CSS input?
19. Vì sao cần phân biệt style attribute, style element và CSSOM property assignment khi đánh giá CSP?
20. Một string từ database đã được ORM lưu an toàn có tự thành CSS an toàn khi render không?
21. Khi schema mới bỏ hỗ trợ `rawCss`, vì sao không fallback `style.cssText` cho bản ghi cũ?
22. Unit test nào chứng minh input không thể thêm `position:fixed`?
23. Browser test nên kiểm `element.style` hay `getComputedStyle`? Hai API khác nhau thế nào?
24. Vì sao cần theo dõi network requests khi UI có CSS values chứa URL?
25. Khi người dùng chọn ảnh nền bằng asset ID, backend còn phải kiểm điều kiện gì?
26. Vì sao `title` nên dùng `textContent`, ngay cả khi sản phẩm có tính năng style tùy biến?
27. Nếu một CSS style hợp lệ nhưng người dùng không có quyền sửa dashboard, bug thuộc lớp nào?
28. Những dấu hiệu nào cho thấy một consumer khác đang render cùng dữ liệu theo đường `style` chưa được kiểm soát?

## Kết luận

**Style attribute** là nơi một chuỗi HTML attribute được trình duyệt diễn giải thành **CSS declarations**, và một số CSS values còn tiếp tục được diễn giải thành **URL/resource requests**. Vì vậy dữ liệu chưa đáng tin không nên được nối vào `style="..."`, gán nguyên vào `style.cssText` hoặc dùng làm một style object với mọi CSS property do người dùng tự chọn. Thiết kế ưu tiên là **enum/variant → CSS class được duyệt**. Khi cần giá trị động, hãy giữ **property name cố định**, validate kiểu, range và unit, giới hạn CSS color/function theo hợp đồng, và kiểm URL/resource riêng nếu property có thể tải tài nguyên. HTML attribute escaping, sanitization, CSP và framework escaping đều có vai trò nhưng **không tự thay thế một CSS capability allowlist**. Cần bảo vệ cả dữ liệu đã lưu, giao diện quản trị, quyền của người chỉnh sửa và mọi nơi cấu hình được sử dụng lại. Bằng chứng mạnh nhất là các test xác minh **CSSOM/computed styles, DOM structure, network requests và authorization** qua toàn bộ đường lưu–đọc–render. Khi cú pháp do ứng dụng quyết định và dữ liệu chỉ được dùng như giá trị thuộc phạm vi đã duyệt, nguy cơ style injection sẽ được thu hẹp một cách bền vững.
