# Theo dõi focusin, focusout và di chuyển tiêu điểm

> **Trọng tâm bài học:** Theo dõi focusin/focusout theo vùng sở hữu, tách thông báo chuyển focus khỏi trạng thái hiện tại và khỏi lệnh chủ động điều hướng. **Nguyên tắc cốt lõi:** Chỉ chuyển tiêu điểm theo một yêu cầu có thể giải thích; việc quan sát không được giữ người dùng trong vùng, đọc nội dung nhập hay trao quyền ghi cho callback đã hết vòng đời.

## Mục tiêu học tập

- Phân biệt focus, blur, focusin và focusout theo khả năng bubble và hủy mặc định.
- Phân loại chuyển bên trong, ra ngoài hoặc chưa biết bằng relatedTarget cùng phạm vi DOM cụ thể.
- Tách chuỗi lịch sử chụp trong callback khỏi lần đọc activeElement ở thời điểm đối chiếu.
- Thiết kế đường mở/đóng có điểm đến hợp lệ, trả focus có điều kiện và không cướp vị trí mới.
- Giữ điều hướng Tab tự nhiên, điều khiển native và dấu hiệu focus trong cả trạng thái có hoặc không có JavaScript.
- Kiểm chứng cleanup của listener và microtask bằng đầu ra, đồng thời nêu giới hạn của kiểm thử mô phỏng.

Một bảng học tập có thể chứa ô chọn chế độ, nút mở hướng dẫn và một vùng nội dung xuất hiện sau thao tác. Khi người dùng nhấn Tab từ nút này sang nút khác, giao diện cần biết họ đang ở đâu. Tuy nhiên, “một phần tử mất focus”, “người dùng rời cả bảng” và “được phép chuyển focus sang chỗ mới” là ba quyết định khác nhau.

Bài này xây dựng một phòng thử cục bộ để phân biệt chúng. Ví dụ chỉ hiển thị tên điều khiển do chính trang định nghĩa; không đọc nội dung người dùng gõ, không lưu lịch sử vào bộ nhớ bền vững và không gửi dữ liệu ra ngoài. Việc theo dõi chỉ phục vụ vùng giao diện được giao, không mở rộng thành giám sát toàn trang.

Kiến thức nền cần có: tìm phần tử DOM, đăng ký listener, `target` và `currentTarget`, quan hệ cha–con cùng hàm cleanup. Không cần framework hoặc dịch vụ mạng.

## 1. Focus là trạng thái tương tác, không phải hiệu ứng trang trí

**Tiêu điểm bàn phím** xác định nơi thao tác bàn phím có thể được xử lý. Nó không đồng nghĩa với vị trí con trỏ chuột, vùng chữ đang được bôi chọn hay trạng thái “đang xem” của cả tab. Một nút có thể nhận focus qua Tab mà chưa được kích hoạt. Ngược lại, cách một click chuột làm thay đổi focus còn chịu ảnh hưởng của loại phần tử, trình duyệt và thiết lập nền tảng.

Do đó, không dùng `mouseover`, `click` hoặc màu nền thay cho việc quan sát focus. Cũng không suy ra rằng người dùng đã đọc xong bài chỉ vì một điều khiển nhận focus. Đây là trạng thái của giao diện, không phải bằng chứng về tiến độ học.

Trong một cây DOM thông thường, `document.activeElement` cho biết phần tử đang giữ focus theo góc nhìn của document đó. Nó là dữ liệu **hiện tại**, không phải lịch sử của một sự kiện. Giá trị có thể là `body` hoặc phần tử gốc khi không có điều khiển nội dung nào được chọn; trong cây shadow hoặc tài liệu nhúng, góc nhìn này có những giới hạn riêng. Không lấy biểu thức `activeElement !== null` làm kiểm tra “một ô nhập đang được dùng”. [MDN: Document.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/Document/activeElement)

Trong bài, ba tên được dùng nhất quán:

- **Đích sự kiện:** phần tử `event.target` đang nhận hoặc mất focus trong lượt được báo.
- **Vùng sở hữu:** section gắn listener và chịu trách nhiệm cho các điều khiển bên trong.
- **Đích điều hướng:** phần tử mà ứng dụng chủ động gọi `focus()` sau một yêu cầu rõ ràng.

Giữ ba tên này riêng giúp tránh lỗi gọi `focus()` trên vùng sở hữu chỉ vì nó xuất hiện trong `currentTarget`.

## 2. Chọn đúng sự kiện và đúng nơi đăng ký

Bốn sự kiện thường được đặt cạnh nhau nhưng không phải bốn tên đồng nghĩa:

| Sự kiện | Đích đang trải qua điều gì? | Có bubble? | Có hủy bằng preventDefault? |
| --- | --- | --- | --- |
| `focus` | Nhận focus | Không | Không |
| `blur` | Mất focus | Không | Không |
| `focusin` | Nhận focus | Có | Không |
| `focusout` | Mất focus | Có | Không |

`focusin` và `focusout` thuận tiện cho **ủy quyền sự kiện**: một listener trên section có thể nhận tín hiệu từ các điều khiển con, kể cả điều khiển được thêm sau lúc đăng ký. Listener đó vẫn thuộc section cũ; nếu thay hẳn section bằng node mới thì cần kết thúc lần mount cũ và mount lại.

Với một listener ủy quyền:

```js
const panel = document.querySelector("#panel");

function handleFocusIn(event) {
  const receivingControl = event.target;
  const owningPanel = event.currentTarget;
  // Đọc receivingControl để biết đích nhận focus.
  // owningPanel là nơi đăng ký, không nhất thiết nhận focus.
  console.assert(owningPanel === panel);
  console.assert(receivingControl instanceof Element);
}

panel.addEventListener("focusin", handleFocusIn);

// Khi chủ sở hữu tháo chức năng:
// panel.removeEventListener("focusin", handleFocusIn);
```

Đây là mảnh minh họa, giả định đã có `#panel` trong trang thử. Không chạy đồng thời nó với demo hoàn chỉnh rồi cộng số dòng của hai bộ nghe.

Một lựa chọn khác là nghe `focus` và `blur` ở giai đoạn capture trên vùng cha. Capture không biến chúng thành sự kiện bubble; nó chỉ cho listener tham gia lượt đi xuống của quá trình phân phối. Chọn một chiến lược chính cho một trách nhiệm, thay vì gắn cả hai chiến lược và vô tình xử lý hai lần. [MDN: focusin](https://developer.mozilla.org/en-US/docs/Web/API/Element/focusin_event), [MDN: focusout](https://developer.mozilla.org/en-US/docs/Web/API/Element/focusout_event), [MDN: blur](https://developer.mozilla.org/en-US/docs/Web/API/Element/blur_event)

Không gọi `preventDefault()` trong `focusout` để cố giữ người dùng trong một ô. Sự kiện này không cung cấp quyền từ chối việc chuyển focus. Một luồng sửa lỗi nên giải thích vấn đề và cho phép điều hướng, thay vì liên tục giành lại tiêu điểm.

### Thứ tự báo sự kiện không phải chính sách nghiệp vụ

Khi A chuyển focus sang B, có thể quan sát các thông báo mất focus ở A và nhận focus ở B. Không xây trạng thái “đã rời bảng” chỉ từ việc một callback chạy trước callback khác. Các tài liệu và triển khai có khác biệt về thứ tự, nhất là khi mã trong handler lại thay đổi focus hoặc cây DOM. Bài thử nên ghi lại dữ kiện thực của môi trường đang kiểm tra, không dùng một chuỗi log duy nhất làm bảo đảm cho mọi trình duyệt. [UI Events: focus event order](https://www.w3.org/TR/uievents/#events-focusevent-event-order)

## 3. Dùng relatedTarget để phân biệt đổi điều khiển với rời vùng

`relatedTarget` là phía còn lại của một lần chuyển focus, nếu trình duyệt cung cấp được:

| Lượt báo | `target` | `relatedTarget` |
| --- | --- | --- |
| `focusin` tại B | B nhận focus | A mất focus |
| `focusout` tại A | A mất focus | B nhận focus |

Vì vậy, khi một section nhận `focusout`, câu hỏi hữu ích thường là:

> Đích tiếp theo có còn nằm trong section của mình không?

Nếu từ nút Mở sang nút Đóng bên trong cùng section, `focusout` của nút Mở vẫn bubble đến section. Đó không phải bằng chứng người dùng đã rời toàn bộ thành phần.

Mặt khác, `relatedTarget` có thể là `null`: thiếu đích có thể báo được, chuyển ra ngoài trang, hoặc giới hạn thông tin của nền tảng. Không đọc ngay `event.relatedTarget.id`, không cố lần tìm điều khiển ở một tài liệu khác, và không diễn dịch `null` thành “đã nhấn nút X”. [MDN: FocusEvent.relatedTarget](https://developer.mozilla.org/en-US/docs/Web/API/FocusEvent/relatedTarget)

Mảnh mã sau chỉ phân loại thông báo theo vùng DOM thường, không di chuyển focus:

```js
function isInside(root, candidate) {
  const NodeClass = root.ownerDocument.defaultView.Node;
  return candidate instanceof NodeClass && root.contains(candidate);
}

function classifyFocusBoundary(root, type, relatedTarget) {
  if (isInside(root, relatedTarget)) {
    return "chuyển bên trong vùng";
  }
  return type === "focusin"
    ? "vào vùng hoặc không biết nơi trước đó"
    : "ra vùng hoặc không biết nơi tiếp theo";
}
```

Hàm cố ý không trả về “đóng”, “lưu” hoặc “hoàn thành”. Đó là tên quyết định nghiệp vụ mà chủ sở hữu cần đưa ra riêng. Một `focusout` có đích chưa biết không nên tự động xóa một bản nháp hoặc đóng mất giao diện đang dùng.

### Khi cần trạng thái sau cả lượt chuyển

Một nhãn “Tiêu điểm hiện tại” không cần giữ dự đoán từ `relatedTarget`. Có thể gom yêu cầu cập nhật bằng một microtask rồi đọc lại `activeElement`. Khi đó:

1. Trong callback, chụp dữ kiện của sự kiện nếu cần lịch sử.
2. Xếp tối đa một lần đối chiếu trạng thái hiện tại.
3. Trong lần đối chiếu, kiểm tra chủ sở hữu còn sống rồi mới ghi nhãn.

Microtask không phải cam kết mọi công việc focus trong tương lai đã kết thúc. Nếu ứng dụng xếp một timer đổi focus ở lượt sau, đó là thay đổi sau và cần được xử lý bởi tín hiệu sau. Cơ chế này chỉ tách một ảnh chụp sự kiện khỏi lần đọc trạng thái hiện tại, không sửa được một thiết kế tự giành focus qua lại.

### Hai đường đi: quan sát và chủ động điều hướng

Sơ đồ mô tả trách nhiệm của demo, không áp đặt thứ tự bốn sự kiện cho mọi trình duyệt. Nhánh quan sát chỉ ghi nhãn và yêu cầu đối chiếu; lệnh mở/đóng mới được xét chuyện chuyển focus.

```mermaid
flowchart TD
    A["focusin hoặc focusout tới root"] --> B{"View còn sống và target trong root?"}
    B -->|Không| X["Bỏ qua, không ghi hoặc điều hướng"]
    B -->|Có| C["Chụp nhãn target, currentTarget và relatedTarget"]
    C --> D["Giữ tối đa 24 dòng lịch sử"]
    D --> E{"Đã có đối chiếu đang chờ?"}
    E -->|Có| G["Không xếp thêm callback"]
    E -->|Chưa| F["Đặt pending và xếp một microtask"]
    F --> H["Đến lượt: bỏ pending"]
    H --> I{"View đã disposed?"}
    I -->|Có| X
    I -->|Chưa| J["Đọc activeElement hiện tại và ghi nhãn"]
    K["Người dùng yêu cầu mở hoặc đóng"] --> L["Hiện hoặc ẩn nội dung, xét đích focus có điều kiện"]
    L --> E
    M["Chủ sở hữu dispose"] --> N["Thu hồi quyền, abort listener và giữ HTML tĩnh"]
    N --> X
```

Một lệnh gọi focus thành công có thể tạo thêm các thông báo ở nhánh quan sát. Không coi các thông báo ấy là các lệnh mở/đóng mới; nếu làm vậy, chính người quan sát sẽ tạo vòng phản hồi.

## 4. Di chuyển focus phải gắn với một ý định có thể giải thích

`HTMLElement.focus()` là yêu cầu đưa focus đến phần tử có thể nhận nó. Phương thức không trả về boolean thành công. Nếu phải kiểm chứng trong demo DOM thường, gọi xong rồi so `ownerDocument.activeElement` với đích; việc một lệnh đã chạy không tự chứng minh đích đang hiển thị hoặc đã trở thành active element.

Trình duyệt có thể cuộn để đưa đích vào tầm nhìn. `focus({ preventScroll: true })` chỉ yêu cầu không cuộn vì lần focus đó; nó không làm đích trở nên nhìn thấy và không ngăn mọi nguồn cuộn khác. Chỉ dùng tùy chọn này khi bố cục đã giữ được vị trí đọc phù hợp. Demo chính dùng `focus()` mặc định để không cố đặt tiêu điểm vào một vùng ngoài tầm nhìn mà bỏ mặc người dùng. [MDN: HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus)

Các ý định dễ giải thích gồm:

- Người dùng kích hoạt nút “Đến ô mẫu”: đưa focus đến chính ô được nêu trong nhãn.
- Người dùng mở nội dung hướng dẫn bằng một lệnh rõ: cho họ bắt đầu đọc ở vùng vừa xuất hiện.
- Người dùng đóng nội dung đang giữ focus: nếu nút mở còn hợp lệ, trả về điểm mở để không mất vị trí.

Các ý định cần tránh gồm tự focus mỗi lần dữ liệu cập nhật, nhảy về ô đầu sau mọi lỗi hoặc đặt lại focus trong tất cả handler `focusout`. Chúng biến điều hướng thành cuộc tranh giành với bàn phím và công nghệ hỗ trợ.

### Focusable không đồng nghĩa được đi tới bằng Tab

Phần tử native như button và select đã có hành vi phù hợp. Với một vùng thông tin không phải điều khiển, `tabindex="-1"` cho phép nó trở thành đích focus theo chương trình mà không thêm một điểm dừng Tab thông thường. `tabindex="0"` đưa một phần tử phù hợp vào thứ tự tuần tự. Tránh các giá trị dương để vá thứ tự markup; chúng tạo thêm một hệ thứ tự khó duy trì. [MDN: tabindex](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex)

Chọn thứ tự nội dung và điểm đến theo ý nghĩa công việc. Không bỏ viền focus vì “đã có màu hover”, không giả định phần tử nằm bên trái màn hình phải được focus trước nếu cây DOM nói khác. Mục tiêu là một đường đi có thể hiểu và thao tác được, không phải khớp một sơ đồ tọa độ cố định. [WAI: Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)

## 5. Ví dụ hoàn chỉnh: phòng thử focus có vùng sở hữu rõ ràng

### Phạm vi và dữ kiện

Tạo một file `focus-lab.html`, chép toàn bộ mã sau rồi mở trong trình duyệt hiện đại có `AbortController`, `queueMicrotask` và Focus Events. Ví dụ không tải thư viện hay tài nguyên bên ngoài. Trình duyệt và hệ điều hành có thể có thiết lập riêng về việc Tab qua button/select; kiểm tra cấu hình điều hướng bàn phím trước khi kết luận mã đã chặn phím.

Bên trong vùng **Bảng học tập mẫu** có:

- Một ô văn bản chỉ đọc, chứa chuỗi mẫu có sẵn.
- Một select và hai nút lệnh.
- Một vùng hướng dẫn không phải modal, mở theo yêu cầu và vẫn cho Tab đi ra ngoài.

Bên ngoài vùng có nút Trước, nút Sau và thanh quản lý phòng thử. Nhật ký chỉ ghi `focusin`/`focusout` xuất phát trong vùng. Tên ghi ra lấy từ một `Map` cố định; không đọc `value`, nội dung lựa chọn hay ký tự người dùng nhập. Tối đa 24 dòng được giữ trong bộ nhớ. Không có listener bàn phím, không lưu trữ và không có lệnh gửi mạng.

### Hợp đồng đầu vào và đầu ra của sản phẩm mẫu

Dùng đúng cây light DOM cùng document của bản HTML dưới đây. Sau mount, hướng dẫn ẩn, `aria-expanded` là `false`, sáu nút lệnh JavaScript được bật; vị trí focus ban đầu do môi trường quyết định. Mỗi hàng thử độc lập bắt đầu bằng lần tải trang mới hoặc fixture được nêu, không cộng dồn số trace giữa các hàng.

| Đầu vào / thao tác | Đầu ra có thể nghiệm thu |
| --- | --- |
| Focus ô mẫu rồi chuyển sang select | target đổi theo điều khiển; currentTarget trong track vẫn là bảng; chuyển nội bộ không bị diễn giải thành đóng view |
| Kích hoạt Mở hướng dẫn | Nội dung hiện, expanded true; nếu focus hợp lệ trong DOM mẫu, activeElement là vùng hướng dẫn; nếu không, thông báo chỉ dẫn dùng Tab thay vì báo thành công giả |
| Đóng khi nút Đóng đang giữ focus | Chụp điều kiện trước khi ẩn; hướng dẫn ẩn, expanded false, điểm trở về là nút Mở còn hợp lệ |
| Fixture đóng khi nút Sau ngoài bảng đang giữ focus | Hướng dẫn vẫn được ẩn nhưng không gọi focus lên nút Mở, nên không kéo người dùng về |
| relatedTarget là null | Nhãn nêu phía còn lại chưa rõ, không truy cập `.id` và không đóng/xóa nội dung |
| Dừng khi microtask đang chờ | Listener bị abort; callback có thể chạy nhưng không ghi đè nhãn đã dừng; hướng dẫn trở thành nội dung tĩnh đọc được |

Ba lựa chọn thiết kế cần giữ khi tích hợp là **ủy quyền trên root ổn định** thay vì gắn theo từng con, **tách chuỗi lịch sử khỏi trạng thái đọc sau**, và **kiểm tra quyền trả focus trước khi ẩn**. Các phần 5.1–5.6 dưới đây giải thích chi tiết thêm về CSS, dữ kiện tối thiểu và cleanup. Hai biên bắt buộc không được bỏ là phía còn lại không biết (`null`) và yêu cầu đóng tới sau khi người dùng đã đi chỗ khác; chúng không phải lý do để cưỡng bức focus.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử focus trong vùng DOM</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 54rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #17212d;
      background: #fff;
    }
    button, input, select { font: inherit; }
    button { padding: .45rem .75rem; margin: .2rem; }
    label { display: block; margin: .9rem 0; }
    input, select { padding: .35rem; max-width: 100%; }
    :focus-visible { outline: 3px solid #6f28ba; outline-offset: 3px; }
    #lab {
      border: 3px solid #74808a;
      border-radius: .5rem;
      padding: 1rem;
      margin: 1rem 0;
    }
    #lab:focus-within { border-color: #005f9e; }
    #help {
      border: 2px dashed #4a5967;
      margin-top: 1rem;
      padding: .8rem;
    }
    #help:focus { outline: 3px solid #6f28ba; outline-offset: 3px; }
    [hidden] { display: none !important; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      max-height: 20rem;
      overflow: auto;
      background: #f0f3f6;
      border: 1px solid #b3bec8;
      padding: .8rem;
    }
    .actions { margin-top: 1rem; }
  </style>
</head>
<body>
  <h1>Focus trong một bảng học tập</h1>
  <p>Thử Tab, Shift+Tab và các nút. Không cần nhập dữ liệu thật.</p>
  <button id="before" type="button">Điểm trước vùng</button>

  <section id="lab" aria-labelledby="lab-title">
    <h2 id="lab-title">Bảng học tập mẫu</h2>
    <p>Viền xanh nghĩa là vùng đang khớp :focus-within.</p>
    <label for="sample">Ô mẫu chỉ đọc</label>
    <input id="sample" value="Bài DOM — dữ liệu mẫu" readonly>
    <label for="mode">Chế độ mẫu</label>
    <select id="mode">
      <option>Đọc lý thuyết</option>
      <option>Xem ví dụ</option>
    </select>
    <div>
      <button id="to-sample" type="button" disabled>Đến ô mẫu</button>
      <button id="open-help" type="button" aria-controls="help"
              aria-expanded="true" disabled>Mở hướng dẫn</button>
    </div>
    <section id="help" tabindex="-1" aria-labelledby="help-title">
      <h3 id="help-title">Cách quan sát phòng thử</h3>
      <p>Đây là nội dung thường, không phải hộp thoại modal.
         Tab được đi ra ngoài. Nút dưới đóng nội dung và có thể trả focus
         về nút mở nếu focus vẫn nằm trong hướng dẫn.</p>
      <button id="close-help" type="button" disabled>Đóng hướng dẫn</button>
    </section>
  </section>

  <button id="after" type="button">Điểm sau vùng</button>
  <div class="actions" aria-label="Quản lý phòng thử">
    <button id="read-current" type="button" disabled>Đọc lại vị trí hiện tại</button>
    <button id="clear" type="button" disabled>Xóa nhật ký</button>
    <button id="stop" type="button" disabled>Dừng hành vi JavaScript</button>
  </div>
  <p id="current">Chưa khởi tạo phần theo dõi.</p>
  <p id="notice" role="status"></p>
  <h2 id="trace-title">24 thông báo gần nhất trong vùng</h2>
  <p>Nhật ký không tự đọc thành tiếng sau mỗi lần Tab.</p>
  <pre id="trace" tabindex="0" aria-labelledby="trace-title">Chưa có thông báo.</pre>
  <noscript>JavaScript tắt: hướng dẫn vẫn hiển thị, điều khiển HTML vẫn dùng được.</noscript>

  <script>
    "use strict";

    function mountFocusLab(root) {
      const doc = root.ownerDocument;
      const NodeClass = doc.defaultView.Node;
      const sample = root.querySelector("#sample");
      const mode = root.querySelector("#mode");
      const toSample = root.querySelector("#to-sample");
      const openHelp = root.querySelector("#open-help");
      const help = root.querySelector("#help");
      const closeHelp = root.querySelector("#close-help");
      const current = doc.querySelector("#current");
      const trace = doc.querySelector("#trace");
      const notice = doc.querySelector("#notice");
      const readCurrent = doc.querySelector("#read-current");
      const clear = doc.querySelector("#clear");
      const stop = doc.querySelector("#stop");
      const controller = new AbortController();
      const signal = controller.signal;
      const names = new Map([
        [root, "bảng"], [sample, "ô mẫu"], [mode, "chọn chế độ"],
        [toSample, "nút đến ô mẫu"], [openHelp, "nút mở"],
        [help, "vùng hướng dẫn"], [closeHelp, "nút đóng"]
      ]);
      const customButtons = [toSample, openHelp, closeHelp, readCurrent, clear, stop];
      let disposed = false;
      let pending = false;
      let sequence = 0;
      let lines = [];

      function inside(candidate) {
        return candidate instanceof NodeClass && root.contains(candidate);
      }

      function describe(candidate) {
        if (candidate === null) return "không được cung cấp";
        if (names.has(candidate)) return names.get(candidate);
        return inside(candidate) ? "phần tử khác trong bảng" : "ngoài bảng";
      }

      function renderCurrent() {
        if (disposed) return;
        current.textContent = "Theo document hiện tại: " + describe(doc.activeElement) + ".";
      }

      function requestCurrent() {
        if (disposed || pending) return;
        pending = true;
        queueMicrotask(() => {
          pending = false;
          if (!disposed) renderCurrent();
        });
      }

      function track(event) {
        if (disposed || !inside(event.target)) return;
        const internal = inside(event.relatedTarget);
        const boundary = internal
          ? "chuyển trong bảng"
          : event.type === "focusin"
            ? "vào bảng / nguồn chưa rõ"
            : "ra bảng / đích chưa rõ";
        sequence += 1;
        const line = sequence + ". " + event.type
          + " | target=" + describe(event.target)
          + " | currentTarget=" + describe(event.currentTarget)
          + " | related=" + describe(event.relatedTarget)
          + " | " + boundary;
        lines.push(line);
        lines = lines.slice(-24);
        trace.textContent = lines.join("\n");
        requestCurrent();
      }

      function showHelp() {
        if (disposed) return;
        help.hidden = false;
        openHelp.setAttribute("aria-expanded", "true");
        help.focus();
        notice.textContent = doc.activeElement === help
          ? "Đã mở hướng dẫn và đưa focus tới vùng hướng dẫn."
          : "Đã mở hướng dẫn; hãy dùng Tab để tới nội dung.";
        requestCurrent();
      }

      function hideHelp() {
        if (disposed) return;
        const shouldReturn = help.contains(doc.activeElement);
        help.hidden = true;
        openHelp.setAttribute("aria-expanded", "false");
        if (shouldReturn && openHelp.isConnected && !openHelp.disabled) {
          openHelp.focus();
        }
        notice.textContent = "Đã đóng hướng dẫn.";
        requestCurrent();
      }

      function dispose() {
        if (disposed) return;
        disposed = true;
        controller.abort();
        // Callback microtask có thể vẫn được gọi, nhưng không còn quyền ghi.
        lines = [];
        trace.textContent = "Đã dừng; nhật ký trong bộ nhớ được bỏ.";
        current.textContent = "Phần theo dõi đã dừng.";
        help.hidden = false;
        openHelp.setAttribute("aria-expanded", "true");
        for (const button of customButtons) button.disabled = true;
        notice.textContent = "Đã dừng JavaScript của phòng thử. HTML và Tab vẫn dùng được.";
      }

      root.addEventListener("focusin", track, { signal });
      root.addEventListener("focusout", track, { signal });
      toSample.addEventListener("click", () => {
        if (disposed) return;
        sample.focus();
        requestCurrent();
      }, { signal });
      openHelp.addEventListener("click", showHelp, { signal });
      closeHelp.addEventListener("click", hideHelp, { signal });
      readCurrent.addEventListener("click", renderCurrent, { signal });
      clear.addEventListener("click", () => {
        if (disposed) return;
        lines = [];
        sequence = 0;
        trace.textContent = "Chưa có thông báo.";
      }, { signal });
      stop.addEventListener("click", dispose, { signal });

      // Nâng cấp sau khi đăng ký xong; bản HTML không có JS vẫn đọc được.
      help.hidden = true;
      openHelp.setAttribute("aria-expanded", "false");
      for (const button of customButtons) button.disabled = false;
      renderCurrent();
      return dispose;
    }

    const disposeFocusLab = mountFocusLab(document.querySelector("#lab"));
    // Host nhúng demo có trách nhiệm gọi disposeFocusLab() khi tháo view.
  </script>
</body>
</html>
```

### 5.1. Một vùng nhận thông báo, nhiều đích khác nhau

Khi ô mẫu nhận focus, `target` của `focusin` là ô mẫu nhưng `currentTarget` trong callback `track` là bảng. Khi focus chuyển sang select, listener trên bảng vẫn là listener cũ; nó không trở thành listener của select. Map chỉ phục vụ chuyển object đã biết thành nhãn cố định cho phòng thử.

Nếu thêm một button con mới sau khi mount, tín hiệu của button vẫn có thể tới root nhờ bubble. Vì Map không có button đó, nhật ký gọi nó là “phần tử khác trong bảng”. Đây là lựa chọn tối thiểu hóa dữ kiện của demo, không phải lỗi ủy quyền.

### 5.2. Lịch sử và trạng thái hiện tại được cố ý tách ra

Dòng trace được dựng thành chuỗi trong callback. Sau đó, không giữ Event để đọc `currentTarget` hoặc `relatedTarget` vào một lúc tùy ý. Còn nhãn “Theo document hiện tại” được đọc sau qua `requestCurrent()`; nó có thể khác đích trong một dòng trace trước đó mà cả hai vẫn đúng.

Ví dụ, một handler khác chuyển từ ô mẫu sang nút Mở ngay trong cùng lượt. Trace vẫn có thể kể rằng ô mẫu từng nhận focus; nhãn hiện tại phải phản ánh đích cuối mà document đang giữ vào lúc nó được đọc. Không viết lại lịch sử chỉ để nó trùng với nhãn trạng thái.

`pending` chỉ gộp yêu cầu đối chiếu. Nó không chặn focus hoặc bỏ callback sự kiện. Nếu có hai thông báo trước microtask, hai dòng trace vẫn được ghi, nhưng nhãn trạng thái không cần render hai lần theo hai dự đoán trung gian.

### 5.3. Mở hướng dẫn là một lệnh, không phải phản xạ của focusin

Nội dung chỉ mở khi kích hoạt nút Mở. Callback `focusin` không tự gọi `showHelp()`, nên việc Tab qua nút Mở không tự đưa người dùng sang nơi khác. Sau khi mở, `help` đã hiện rồi mới được focus. `tabindex="-1"` được dùng cho một điểm bắt đầu đọc, không biến section thành một nút giả.

Hướng dẫn này không phải dialog modal: không `aria-modal`, không khóa Tab và không chặn các vùng khác. Nếu sản phẩm thật cần modal, phải dùng cơ chế dialog và hợp đồng quản lý focus phù hợp riêng; không thêm một vòng lặp Tab vào ví dụ rồi coi như hoàn thành.

### 5.4. Đóng không mặc nhiên được quyền giành lại focus

`hideHelp()` chụp việc focus có còn ở trong hướng dẫn **trước khi** ẩn vùng đó. Nếu có và nút mở còn hợp lệ, nó đưa người dùng về điểm mở. Nếu một điều khiển khác bên ngoài đã nhận focus rồi mã ứng dụng mới yêu cầu đóng, hàm không giành lại focus từ điều khiển đó.

Kiểm tra `isConnected` và `disabled` phù hợp với DOM tĩnh của phòng thử, nơi nút Mở luôn hiện và không nằm trong cây inert. Trong một ứng dụng động, hai kiểm tra đó chưa chứng minh mọi điều kiện focusable: nút có thể nằm trong vùng ẩn, bị thay chủ sở hữu hoặc được thay bằng node mới. Chủ sở hữu phải xác định một đích dự phòng có ý nghĩa, không mặc định focus body.

### 5.5. CSS lo hiển thị phạm vi, JavaScript lo trách nhiệm hành vi

Viền bảng dùng `:focus-within`; nó không phụ thuộc số dòng trace hoặc biến `pending`. Sau khi dừng JavaScript, CSS vẫn có thể phản ánh focus ở điều khiển native. Chọn CSS khi nhu cầu chỉ là làm nổi bật một nhóm, thay vì tạo một cờ `hasFocus` phải đồng bộ thủ công với mọi đường thay đổi. [MDN: :focus-within](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:focus-within)

Màu viền nhóm không thay viền focus của phần tử cụ thể. Người dùng cần biết **đang ở điều khiển nào**, không chỉ “đang ở đâu đó trong section”. Demo giữ dấu hiệu riêng cho `:focus-visible` và cho section hướng dẫn được focus theo chương trình.

### 5.6. Kết thúc lần mount không làm mất HTML

`dispose()` thu hồi quyền ghi trước, abort các listener thuộc lần mount rồi đưa phòng thử về nội dung tĩnh có thể đọc. Một microtask đã xếp không có API hủy trực tiếp trong đoạn này; khi tới lượt, nó gặp `disposed` và không ghi đè thông báo đã dừng.

Nút Dừng nằm ngoài vùng theo dõi. Với thao tác bàn phím thông thường, focus đã rời vùng trước khi lệnh dừng chạy. Nếu host tháo view từ một đường khác trong khi focus vẫn nằm bên trong, host phải chọn điểm điều hướng tiếp theo trước khi gỡ node, tùy ngữ cảnh trang. Cleanup không phải nơi tự quyết rằng người dùng muốn trở về đầu trang.

Không dùng `focusout` làm tín hiệu duy nhất cho việc hủy tài nguyên của cả view. Tháo một node đang focus có hành vi báo blur khác nhau giữa các trình duyệt; kết thúc vòng đời phải được gọi bởi mã sở hữu view. [MDN: blur event và việc tháo phần tử](https://developer.mozilla.org/en-US/docs/Web/API/Element/blur_event)

## 6. Các ca thử độc lập và đầu ra cần quan sát

Mỗi ca sau bắt đầu bằng lần tải mới, trừ khi chỉ rõ tiếp tục một trạng thái trong cùng ca. Các ca là hướng dẫn kiểm tra trên trình duyệt thật, không phải tuyên bố rằng một bộ mô phỏng JavaScript xác nhận được hành vi của thiết bị.

### Ca A. Đi từ ngoài vào rồi chuyển trong bảng

Dùng Tab tới ô mẫu, sau đó tới select. Có thể đặt focus ở nút Trước để xác định điểm bắt đầu. Kết quả cần thấy:

- Thông báo nhận focus ở ô mẫu có target là ô mẫu và currentTarget là bảng.
- Khi đi từ ô mẫu sang select, relatedTarget của thông báo mất focus ở ô mẫu, nếu được cung cấp, là select.
- Callback `focusout` không đóng hướng dẫn hay thay đổi select.
- Viền bảng còn thể hiện `:focus-within` khi focus vẫn ở trong.

Không bắt buộc một số lần nhấn Tab giống nhau trên mọi nền tảng. Nếu hệ điều hành không Tab qua một nhóm điều khiển mặc định, ghi điều kiện đó và thử theo cấu hình hỗ trợ điều hướng đầy đủ.

### Ca B. Đi ra khỏi toàn vùng

Từ một điều khiển trong bảng, Tab tới nút Sau. Nhật ký ghi `focusout` từ đích cũ và phân loại ra bảng nếu đích tiếp theo không thuộc root. Sau lần đối chiếu, nhãn hiện tại là “ngoài bảng”. Không có lệnh tự focus ngược lại. Shift+Tab có thể đưa người dùng trở vào bằng đường bình thường.

Nhật ký không gắn listener lên nút Sau để ghi việc nút đó nhận focus. Một vùng chỉ thấy phần thông tin thuộc phạm vi được giao là hành vi mong đợi, không phải nhật ký bị thiếu một sự kiện toàn cục.

### Ca C. Mở, đọc và đóng hướng dẫn

Kích hoạt nút Mở bằng bàn phím hoặc chuột. Nội dung hiện, `aria-expanded` thành true. Nếu focus được đặt thành công, nhãn hiện tại sau đối chiếu là “vùng hướng dẫn”. Tab tới nút Đóng rồi kích hoạt; vùng ẩn và focus trở về nút Mở trong điều kiện DOM mẫu.

Không cộng số dòng ở phần log thành số thao tác nghiệp vụ. Một yêu cầu mở có thể kéo theo nhiều thông báo focus của các phần tử khác nhau; nghiệp vụ chỉ có một lần đặt trạng thái mở.

### Ca D. relatedTarget không được cung cấp

Một môi trường thử nghiệm có thể không cung cấp phía còn lại khi rời document. Thử chuyển focus ra thanh trình duyệt rồi trở về nếu nền tảng cho phép. Không yêu cầu mọi trình duyệt phải tạo cùng một dãy event cho thao tác đó. Điều cần kiểm tra là mã không lỗi vì `null`, không tự đóng/xóa nội dung và không cố tìm focus ở ngoài phạm vi.

Có thể kiểm tra riêng hàm phân loại bằng `null` trong fixture thuần. Đó chỉ là kiểm tra nhánh logic, không chứng minh một FocusEvent tự tạo đã chuyển tiêu điểm thực tế.

### Ca E. Dừng khi có cập nhật còn chờ

Với fixture điều khiển được microtask, gọi handler để xếp cập nhật, sau đó gọi hàm dispose trước khi chạy hàng đợi. Khi microtask được phép chạy, nhãn vẫn “Phần theo dõi đã dừng.”. Trong trình duyệt thật, dùng nút Dừng để kiểm tra rằng các lần Tab tiếp theo không thêm trace.

HTML, lựa chọn native và đường Tab vẫn tồn tại; hướng dẫn được hiện thành nội dung tĩnh. Tải lại trang để có lần mount mới. Không tái dùng controller đã abort.

### Ca F. Chỉ di chuyển focus, không đọc dữ liệu

Kích hoạt “Đến ô mẫu”. Đích là ô chỉ đọc, không có yêu cầu gửi form, không chọn chế độ thay người dùng. Xem mã và kiểm tra rằng nhật ký không đọc `sample.value`, `mode.value`, vùng chọn văn bản hoặc nội dung phím. Mục đích phép thử là đường đi của focus, không phải nội dung nhập liệu.

## 7. Ranh giới khi đưa mẫu vào ứng dụng thật

### Vùng lồng nhau và Shadow DOM

Demo giả định một cây light DOM cùng document. Trong một ứng dụng có web component, `target` có thể được retarget về host và `document.activeElement` có thể chỉ tới host theo góc nhìn bên ngoài. `contains()` của một phần tử light DOM không phải bộ duyệt mọi node sâu trong một shadow tree. Không tuyên bố thuật toán Map/contains ở đây nhìn được tất cả chi tiết nội bộ của mọi component.

Hãy để component sở hữu focus bên trong và công bố hợp đồng tối thiểu mà bên ngoài cần biết, chẳng hạn “yêu cầu mở trợ giúp” hoặc phương thức focus điểm bắt đầu. Nếu chỉ cần tô viền nhóm, ưu tiên CSS. Không dùng quan sát focus để đi vòng qua ranh giới đóng gói của một thành phần.

### Focus không đồng nghĩa trang đang hoạt động

Một document có thể vẫn nhớ active element dù người dùng đã chuyển sang tab khác hoặc cửa sổ khác. Vì vậy, điều kiện “activeElement nằm trong bảng” chưa đủ để quyết định tiếp tục polling, đo thời gian học hay hiện thông báo quan trọng. Đó là những chính sách cần thêm tín hiệu đúng mục đích, không nên nhồi vào `focusin`/`focusout`.

### Công việc bất đồng bộ không tự giữ quyền điều hướng

Giả sử người dùng bấm mở hướng dẫn, dữ liệu tải mất một lúc và trong lúc chờ họ đã Tab sang công việc khác. Khi dữ liệu xong, không nên tự focus lại vùng cũ chỉ vì promise đã fulfilled. Tách ít nhất hai việc:

1. Dữ liệu có còn thuộc yêu cầu và view hiện hành không?
2. Yêu cầu chuyển focus có còn phù hợp với vị trí và ý định mới nhất không?

Một phiên bản yêu cầu hoặc controller giúp loại kết quả cũ, nhưng không tự biết người dùng muốn bị đưa trở lại. Có thể cập nhật nội dung mà không chuyển focus, thông báo hoàn tất vừa đủ, hoặc để người dùng kích hoạt một nút “Đến kết quả”. Không thay toàn bộ vùng đang giữ focus chỉ để cập nhật một dòng thông báo.

### Chuyển focus trong focus handler dễ tạo vòng lặp

Nếu A nhận focus thì mã gọi B.focus(), còn B nhận focus lại gọi A.focus(), ứng dụng tự tạo luồng chuyển qua lại. Debounce hoặc `setTimeout()` chỉ có thể làm lỗi khó đoán hơn. Cách giải quyết là bỏ việc điều hướng không có chủ đích khỏi handler quan sát và đưa nó vào một lệnh có chủ sở hữu rõ.

Tương tự, việc một handler ngoài ngăn bubble có thể làm listener ủy quyền không nhận được mọi tín hiệu mà bạn mong chờ. Đừng dùng sự vắng mặt của một dòng trace làm bằng chứng không có thay đổi focus. Khi chẩn đoán, kiểm tra cả cây DOM, nơi đăng ký và các lớp can thiệp.

## Lỗi thường gặp và cách sửa

Thay vì thêm focus() tới khi màu viền đúng, lần theo hợp đồng bị sai. Mỗi hàng có triệu chứng, nguyên nhân và một đường sửa có thể kiểm tra riêng:

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Listener cha không nhận việc con nhận focus | Đăng ký focus ở chế độ bubble, hoặc giữ root cũ sau khi thay cây | Dùng focusin/focusout trên root ổn định hoặc focus/blur capture; nếu thay root, dispose lần mount cũ rồi mount node mới |
| Chuyển giữa hai nút mà bảng tự báo rời | Coi mọi focusout là rời toàn bộ thành phần | Kiểm tra relatedTarget có nằm trong root; chuyển nội bộ chỉ là đổi điều khiển, không tự đóng view |
| Đọc relatedTarget.id ném lỗi | Phía còn lại có thể null hoặc không phải Element như dự đoán | Kiểm tra kiểu/phạm vi bằng isInside; ghi nhãn ngoài hoặc chưa biết, không dò dữ liệu ở tài liệu khác |
| Đã gọi focus nhưng activeElement không đổi | Đích có thể hidden, disabled, inert, bị tháo hoặc không focusable; return của focus không phải boolean thành công | Hiện đích trước, kiểm tra hợp đồng đích và đối chiếu activeElement theo đúng góc nhìn; cung cấp thông báo/fallback nếu yêu cầu không đạt |
| Mở đúng nhưng Tab không thoát, hoặc focus nhảy qua lại | Thêm vòng bắt Tab cho nội dung không modal, hay gọi focus từ handler quan sát | Bỏ cưỡng bức khỏi track; giữ lệnh mở/đóng riêng và Tab tự nhiên; nhu cầu modal thật phải có thiết kế riêng |
| Nhãn hiện tại ghi node cũ hoặc ghi sau Dừng | Dùng snapshot làm trạng thái hiện tại, hoặc microtask của lần mount cũ còn quyền ghi | Chụp lịch sử ngay; đọc activeElement trong đối chiếu có gộp; kiểm tra disposed ở callback tới muộn |
| Đóng nội dung khiến người dùng mất vị trí hoặc bị kéo trở lại | Ẩn trước khi chụp focus đang ở đâu, hoặc luôn focus nút Mở dù người dùng đã rời đi | Chụp help.contains(activeElement) trước khi ẩn; chỉ trả về đích còn hợp lệ khi điều kiện đó đúng; xác định fallback riêng cho DOM động |
| Tháo node không có blur như dự đoán nên tài nguyên không dừng | Dựa vào báo sự kiện có khác biệt triển khai để kết thúc tuổi thọ view | Chủ sở hữu gọi dispose khi tháo view; không dùng focusout/blur làm tín hiệu cleanup duy nhất |

Đừng đồng nhất mọi failure của một test với một lỗi API. Bộ giả lập DOM có thể không mô hình đầy đủ điều hướng focus; cấu hình bàn phím của hệ điều hành cũng có thể thay đổi đường Tab. Ghi riêng kết quả logic ứng dụng, kết quả tương tác trình duyệt và điều kiện công nghệ hỗ trợ.

## Bài thực hành

Mỗi bài là một ca độc lập, dùng bản sao demo mới hoặc fixture riêng. Không sửa xong bài trước rồi mặc định mang trạng thái controller, Map hoặc nhật ký sang bài tiếp theo.

### Bài 1. Phân loại ranh giới mà không điều hướng

Dùng root R có hai con A, B và một phần tử C ngoài R. Đưa vào hàm phân loại bốn trường hợp: `focusout(A, B)`, `focusout(B, C)`, `focusin(A, null)` và `focusout(A, null)`.

Đầu ra cần nêu: trường hợp nào chắc chắn có phía còn lại trong root, trường hợp nào chỉ có thể nói “ngoài hoặc chưa biết”, và vì sao không trường hợp nào tự cho phép xóa dữ liệu. Không cần tạo một sự kiện thật hay gọi focus để giải bài này.

### Bài 2. Thêm một điều khiển động

Trong một bản demo mới, sau khi mount hãy thêm một button native vào trước vùng hướng dẫn. Nút không có listener focus riêng, không có tabindex dương và không thêm vào Map nhãn.

Kiểm tra Tab đến nút mới, tiếp tục tới điều khiển kế tiếp rồi đi ra ngoài root. Đầu ra cần có thông báo ủy quyền với nhãn “phần tử khác trong bảng”, currentTarget vẫn là bảng và không có logic cưỡng bức Tab. Giải thích vì sao thay hẳn root bằng bản clone lại là bài toán vòng đời khác.

### Bài 3. Đóng muộn không cướp focus

Trong fixture của `hideHelp`, giả sử hướng dẫn đang hiện nhưng activeElement hiện tại là nút Sau nằm ngoài root. Yêu cầu đóng được gọi từ một bộ điều khiển bên ngoài; không cần thêm một nút đóng thứ hai vào UI.

Đầu ra cần có: hướng dẫn ẩn, expanded false, **không gọi** focus lên nút Mở. Sau đó xét ca độc lập activeElement là nút Đóng bên trong hướng dẫn, nút Mở connected/enabled/hiện theo hợp đồng demo. Trình bày điều gì khác ở quyết định trả focus và vì sao phải chụp điều kiện trước khi ẩn.

### Bài 4. Callback đã xếp không ghi sau cleanup

Fixture có một hàng đợi microtask điều khiển được. Ban đầu disposed false; gọi `requestCurrent()` hai lần liên tiếp, gọi dispose, rồi mới chạy các callback đã xếp.

Đầu ra cần chứng minh: chỉ một microtask được xếp trước cleanup; nó có thể chạy nhưng không ghi lại nhãn hiện tại; listener thuộc controller đã được hủy; gọi dispose lần nữa không tạo thêm công việc. Đừng sửa bài bằng một timer dài tùy ý, vì thời gian chờ không phải quyền sở hữu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

| Ca độc lập | Điều có thể kết luận |
| --- | --- |
| focusout với target A, relatedTarget B | B thuộc R, nên đây là chuyển nội bộ theo dữ kiện đã cho |
| focusout với target B, relatedTarget C | C đã biết ở ngoài R, nên phía nhận focus nằm ngoài vùng |
| focusin với target A, relatedTarget null | A đang được báo nhận focus; không biết nơi trước đó |
| focusout với target A, relatedTarget null | A đang được báo mất focus; phía tiếp theo ngoài vùng hoặc chưa biết, không được gán tên C |

Với chuỗi của helper trong bài, hai ca null đi vào nhãn có chữ “không biết”. Chúng không giống dữ kiện chắc chắn về một nút bên ngoài. Không ca nào cho phép xóa dữ liệu: hàm chỉ phân loại tín hiệu UI, không chứa chính sách lưu/xóa hay yêu cầu của người dùng.

### Đáp án Bài 2

Trong Console của bản demo mới, có thể tạo `const extra = document.createElement("button")`, đặt `extra.type = "button"`, `extra.textContent = "Điều khiển động"`, rồi gọi `document.querySelector("#lab").insertBefore(extra, document.querySelector("#help"))`. Không gắn listener focus lên extra và không sửa Map nhãn trong closure.

Dùng Tab đến extra theo cấu hình điều hướng bàn phím của môi trường. Khi nhận được focusin/focusout của extra, target được mô tả là “phần tử khác trong bảng”, currentTarget là “bảng”. Việc không có extra trong Map không ngăn bubble; Map chỉ quyết định tên log. Không đòi số lần Tab cố định hay thứ tự bốn thông báo giống nhau trên mọi máy.

Clone và thay root là trường hợp khác: đăng ký vẫn thuộc object root cũ, không chuyển theo id hoặc markup. Cần kết thúc lần mount cũ và mount node thay thế, đồng thời bảo đảm các id và điểm xuất kết quả vẫn thuộc đúng instance. Thêm một node con không tạo nghĩa vụ mount lại cả root.

### Đáp án Bài 3

**Ca ngoài vùng:** Khi activeElement là nút Sau, `help.contains(activeElement)` là false. `hideHelp()` đặt hidden true và expanded false nhưng không gọi openHelp.focus(). Đối chiếu sau đó vẫn mô tả focus ngoài bảng trong điều kiện fixture không có tác nhân khác đổi focus.

**Ca bên trong:** Khi activeElement là nút Đóng và nút Mở hợp lệ theo giả định, cờ shouldReturn là true. Sau khi ẩn, một yêu cầu focus được gửi tới nút Mở; trong DOM mẫu focus thành công thì activeElement là nút Mở. Phải chụp cờ trước khi ẩn vì thao tác ẩn có thể tự làm thay đổi focus hiện tại. Việc nút Mở vẫn connected/enabled không đủ cho mọi ứng dụng động: nếu bị ẩn hoặc inert, cần đích dự phòng được chủ sở hữu xác định, không lặp focus vô hạn.

### Đáp án Bài 4

Lần requestCurrent đầu đặt pending true và xếp một callback; lần thứ hai thấy pending nên không xếp thêm. Dispose đặt disposed true trước khi abort listener và ghi nhãn đã dừng. Khi callback được chạy, nó bỏ pending rồi thấy disposed nên không gọi renderCurrent; nhãn đã dừng được giữ nguyên.

Abort thu hồi các đăng ký đã nhận signal nhưng không xóa một microtask đã xếp trong ví dụ này. Vì vậy kiểm tra disposed trong callback vẫn cần thiết. Dispose lần hai trả ngay: không abort thêm, không ghi lại UI, không tạo callback mới. Kết quả cần đo là số callback đã xếp, số lần ghi sau dispose và nhóm đăng ký bị thu hồi, không phải đợi một khoảng thời gian rồi hy vọng công việc cũ đã mất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao focusin/focusout phù hợp ủy quyền, còn thêm listener focus lên cha ở chế độ bubble thường không đáp ứng cùng yêu cầu?
2. currentTarget là bảng có nghĩa chính bảng đang giữ focus không? Cần đọc dữ kiện nào để trả lời câu hỏi về trạng thái hiện tại?
3. relatedTarget null có chứng minh người dùng đã đi tới một điều khiển cụ thể ngoài trang không? Vì sao không nên gọi preventDefault trong focusout để giữ lại?
4. Vì sao tabindex -1 có ích cho vùng hướng dẫn nhưng không biến nó thành button, cũng không tự tạo một modal?
5. Sau khi chuyển sang tab khác, activeElement vẫn trỏ vào bảng có đủ để kết luận người dùng đang hoạt động trong bảng không? Snapshot cũ có thay cho lần đọc hiện tại không?
6. Vì sao một bài test dispatch FocusEvent hoặc mock focus() chưa đủ để xác nhận Tab, viền focus và công nghệ hỗ trợ hoạt động đúng trên trình duyệt thật?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Focusin/focusout bubble từ đích tới vùng cha; focus/blur không có lượt bubble đó. Có thể chọn focus/blur capture thay thế, nhưng không gọi hai cơ chế cho cùng một trách nhiệm rồi đếm thành hai lần xử lý nghiệp vụ.
2. CurrentTarget nói nơi đăng ký đang được gọi; target nói đích của thông báo ở lượt ấy. Trạng thái hiện tại lấy từ activeElement của đúng document/root tại thời điểm cần đối chiếu; nó có thể đã khác target trong một dòng lịch sử.
3. Null chỉ nói phía còn lại không có dữ kiện sử dụng được, không đặt tên cho nơi đó. Focusout không cancelable, nên preventDefault không cấp quyền từ chối chuyển focus. Muốn sửa vấn đề nhập liệu phải có phản hồi và lệnh điều hướng rõ, không giành lại focus trong vòng lặp.
4. Giá trị âm cho phép một điểm đến theo chương trình mà không thêm điểm Tab tuần tự thông thường theo hợp đồng đã mô tả. Nó không cung cấp ngữ nghĩa/kích hoạt của button và không làm phần còn lại của trang inert; hướng dẫn mẫu vẫn là nội dung không modal.
5. Không: document có thể nhớ phần tử focus khi tab không hoạt động. Chính sách công việc nền cần tín hiệu phù hợp khác; snapshot chỉ mô tả lúc đã chụp, không bảo đảm trạng thái hiện tại hoặc ý định tiếp theo của người dùng.
6. Mock/fixture kiểm tra nhánh logic do ứng dụng viết, không tự tái tạo hành vi focus mặc định, cấu hình nền tảng, cách vẽ hay phần mềm hỗ trợ. Cần test thật các đường Tab/Shift+Tab, mở/đóng và hiển thị focus, ghi rõ môi trường và kết quả; không gắn nhãn “đã thử trình duyệt” chỉ vì assertion logic chạy qua.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ phạm vi light DOM/cùng document và không suy rằng contains nhìn xuyên mọi shadow tree.
- [ ] Listener dùng focusin/focusout ủy quyền hoặc focus/blur capture đúng mục đích, không xử lý cùng trách nhiệm hai lần.
- [ ] Đối chiếu target/currentTarget trong một chuyển nội bộ; không báo rời cả vùng chỉ từ focusout.
- [ ] Thử relatedTarget null mà không lỗi và không tự đóng, lưu hoặc xóa dữ liệu.
- [ ] Lịch sử là chuỗi chụp trong callback, nhãn hiện tại đọc activeElement lúc đối chiếu; tối đa 24 dòng trong demo.
- [ ] Chỉ log nhãn cố định; không đọc value, ký tự phím, vùng chọn, không lưu bền vững hoặc gửi ra ngoài.
- [ ] Mở hướng dẫn làm hiện nội dung trước focus; thông báo phân biệt yêu cầu đạt với fallback nếu không đạt.
- [ ] Đóng chụp điều kiện trả focus trước khi ẩn; ca người dùng đã ở ngoài không bị kéo lại.
- [ ] Tab/Shift+Tab đi vào và ra tự nhiên; không thêm tabindex dương hay bẫy Tab cho nội dung không modal.
- [ ] Viền focus phần tử và dấu hiệu nhóm đều còn thấy được; tắt JavaScript vẫn đọc được hướng dẫn.
- [ ] Cleanup abort đủ listener và callback microtask đã xếp không được ghi sau disposed; gọi cleanup hai lần an toàn.
- [ ] Tách bằng chứng fixture/mock khỏi thử trình duyệt thật; ghi lại điều kiện bàn phím và công nghệ hỗ trợ cần kiểm tra.

## Kết luận

Theo dõi focus đúng bắt đầu từ việc chọn phạm vi: sự kiện kể về một đích, listener thuộc một vùng và lệnh chuyển focus phải có một chủ sở hữu riêng. `relatedTarget` giúp hiểu ranh giới khi có dữ kiện; lần đọc hiện tại giúp đối chiếu sau chuyển; không cái nào thay cho chính sách điều hướng và cleanup.

Giữ Tab tự nhiên, dùng điều khiển native, chỉ chuyển focus sau một yêu cầu giải thích được và dừng công việc khi view kết thúc. Một bảng học tập dễ dùng không phải bảng giữ được người dùng bên trong, mà là bảng cho họ biết vị trí và rời đi mà không bị mã kéo trở lại.

## Tài liệu tham khảo

- [WHATWG HTML: Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus): mô hình focus, điều hướng tuần tự và các API quản lý trong HTML; dùng khi thiết kế điểm đến của thành phần.
- [W3C UI Events: Focus Events](https://www.w3.org/TR/uievents/#events-focusevent): hợp đồng FocusEvent và ý nghĩa các loại thông báo; đối chiếu bản đặc tả đang phát triển với triển khai thực tế.
- [MDN: focusin event](https://developer.mozilla.org/en-US/docs/Web/API/Element/focusin_event): nhận focus và bubble, cùng ghi chú về khác biệt thứ tự.
- [MDN: focusout event](https://developer.mozilla.org/en-US/docs/Web/API/Element/focusout_event): mất focus và bubble; không dùng làm cơ chế hủy điều hướng.
- [MDN: FocusEvent.relatedTarget](https://developer.mozilla.org/en-US/docs/Web/API/FocusEvent/relatedTarget): hai phía của chuyển focus và trường hợp thiếu phía còn lại.
- [MDN: HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus): gọi chuyển focus, giá trị trả về và tùy chọn cuộn.
- [MDN: Document.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/Document/activeElement): đọc trạng thái theo góc nhìn document, không dùng thay cho lịch sử.
- [MDN: tabindex](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex): phân biệt đích focus theo chương trình và thứ tự bàn phím.
- [MDN: :focus-within](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:focus-within): hiển thị một nhóm khi bản thân hoặc hậu duệ có focus.
- [MDN: blur event](https://developer.mozilla.org/en-US/docs/Web/API/Element/blur_event): lựa chọn capture/ủy quyền và khác biệt khi phần tử đang focus bị tháo.
- [WAI: Understanding Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html): lý do giữ thứ tự điều hướng có nghĩa và sử dụng được bằng bàn phím.
