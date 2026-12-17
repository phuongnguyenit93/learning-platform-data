# Phân phối nội dung qua slot và named slot

> **Trọng tâm bài học:** Thiết kế default slot và named slot như một hợp đồng giữa khung tái sử dụng với nội dung do trang sở hữu. **Nguyên tắc cốt lõi:** Đối chiếu tên, con trực tiếp và danh sách node được gán trước khi kết luận về fallback; phân phối không sao chép node và không thay cha DOM.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại Element, Text và Comment khi dự đoán đầu vào của slot mặc định.
- Đối chiếu tên vị trí ở hai phía để xác định node được gán, không được gán và vị trí khớp đầu tiên.
- Giải thích và kiểm chứng fallback trong các ca không có đầu vào, Text khoảng trắng và Element ẩn.
- Thay đổi vị trí của cùng một node mà vẫn giữ quyền sở hữu, tham chiếu và listener.
- Thiết kế hợp đồng slot có ngữ nghĩa, giới hạn số lượng mong muốn và cách xử lý tên không hỗ trợ.
- Tách kiểm tra logic, dữ liệu chẩn đoán, quan sát trình duyệt và kiểm tra bàn phím/công nghệ hỗ trợ.

## 1. Bài toán và phạm vi

Một nền tảng học tập có nhiều khung bài học cùng bố cục: tiêu đề ở trên, mô tả ngắn ở giữa, nội dung chính bên dưới và hành động bổ sung ở cuối. Phần khung nên được tái sử dụng, nhưng trang đang dùng khung vẫn cần quyết định nội dung, cấp heading và hành vi của nút. Sao chép chuỗi HTML vào bên trong từng component sẽ làm mờ quyền sở hữu đó.

Slot cung cấp một cách ghép hai phần việc: component chuẩn bị vị trí trong shadow tree; phía sử dụng cung cấp node trong light DOM. Bài này dùng **phân phối theo tên** thông thường, tức shadow root được tạo bằng `attachShadow({ mode: "open" })` mà không chọn `slotAssignment: "manual"`. Không dùng `slot.assign()` và không xây dựng một thư viện component.

Trước khi thực hành, bạn cần biết cách tạo phần tử, gắn listener với `addEventListener()`, đọc `childNodes` và tạo custom element đơn giản.

Ví dụ trong bài chỉ dùng dữ liệu hư cấu, xử lý ngoại tuyến, không gửi biểu mẫu, không gọi mạng và không lưu dữ liệu. Các bước thử trình duyệt và công nghệ hỗ trợ ở cuối là **kế hoạch kiểm tra**, không phải biên bản đã chạy.

## 2. Tách cấu trúc khung khỏi nội dung được truyền vào

### 2.1. Hai phía của một hợp đồng

Có thể đọc hợp đồng khung bài học như sau:

| Phía component | Phía sử dụng |
| --- | --- |
| Tạo shadow root và bản sao template của khung | Tạo các node con của host |
| Công bố tên vị trí: title, summary, actions | Gán tên phù hợp qua thuộc tính slot |
| Đặt bố cục và nội dung dự phòng | Chọn văn bản, heading và nút thực tế |
| Không giành quyền sở hữu các node truyền vào | Gắn hành vi cho nút do mình tạo |
| Tài liệu hóa điều kiện rỗng và giới hạn | Tuân thủ hợp đồng, không dựa vào chi tiết shadow tree |

Khung không cần biết mã bài học, tài khoản hay quy tắc ghi nhận tiến độ. Trang không cần chọc vào từng `div` nội bộ để đặt tiêu đề. Tên slot chính là một phần API công khai cần giữ ổn định.

Một slot có thể nhận nhiều node. Nếu hợp đồng yêu cầu đúng một tiêu đề, đó là quy ước thiết kế của component và phía sử dụng, không phải bộ máy slot tự giới hạn thành một node.

### 2.2. Gán vị trí không phải di chuyển DOM

Giả sử một `h2` là con trực tiếp của `study-slot-panel` và mang `slot="title"`. Khi được phân phối, nó có thể được trình bày ở vùng title trong shadow tree, nhưng `h2.parentNode` vẫn là host. Trình duyệt không clone nó và không biến nó thành con DOM của phần tử `slot`.

Điều này dẫn đến ba quy tắc thực hành:

1. Listener gắn lên chính node vẫn thuộc node đó; không cần clone và gắn lại chỉ để đổi tên slot.
2. Trang vẫn có thể tìm nội dung mình tạo bằng selector ở light DOM.
3. Thứ tự DOM, cây được dùng để trình bày và đường đi sự kiện là các góc nhìn khác nhau; không suy góc nhìn này từ ảnh chụp của góc nhìn kia.

Các quy tắc gán được định nghĩa trong [DOM Standard: tìm slot và slottable](https://dom.spec.whatwg.org/#finding-slots-and-slotables). Bài dùng chúng để lập hợp đồng, thay vì mô phỏng một bộ phân phối bằng JavaScript.

### 2.3. Ba loại node cần phân biệt

Đối với đầu vào trực tiếp của host:

- Element có thể mang tên slot qua thuộc tính `slot`.
- Text là node có thể được gán, thường về slot mặc định; Text không có thuộc tính HTML để tự đặt một tên slot.
- Comment không phải node đầu vào được phân phối theo cơ chế này.

Do đó, kiểm tra bằng `host.children` không cho cùng thông tin với `host.childNodes`. Danh sách thứ nhất bỏ qua Text; danh sách thứ hai có thể chứa cả khoảng trắng do định dạng mã nguồn.

## 3. Đọc đúng default slot và named slot

### 3.1. Tên nằm ở hai đầu khác nhau

Đoạn sau minh họa phần nằm **bên trong shadow tree**:

```html
<div class="panel">
  <div class="heading">
    <slot name="title"><h2>Góc học tập</h2></slot>
  </div>
  <div class="body">
    <slot><p>Chưa có nội dung chính.</p></slot>
  </div>
</div>
```

Phía sử dụng viết các con của host:

```html
<study-slot-panel>
  <h2 slot="title">Ôn lại DOM</h2>
  <p>Hãy tìm một phần tử rồi thay đổi nội dung bằng textContent.</p>
</study-slot-panel>
```

`name="title"` khai báo vị trí trên phần tử `slot`; `slot="title"` chỉ vị trí mong muốn trên node đầu vào. `name` trên một `h2` không thay thế `slot`, còn `slot` trên phần tử `slot` không thay thế tên vị trí.

Slot không có `name`, hoặc có `name=""`, dùng tên rỗng. Đầu vào không có `slot`, hoặc có `slot=""`, cũng dùng tên rỗng. Đây là cách ghép về slot mặc định trong phạm vi bài.

### 3.2. Chỉ xét con trực tiếp của host ở ranh giới đang ghép

Nếu node title bị bọc thêm trong một `div` không có tên, ranh giới gán ngoài cùng nhìn thấy `div` đó, không tìm sâu mọi hậu duệ để kéo riêng `h2` ra.

Ví dụ `div` nằm trực tiếp dưới host, còn `h2 slot="title"` nằm trong `div`: `div` đi về slot mặc định nếu có; `h2` vẫn nằm trong `div`. Dòng `slot="title"` trên `h2` không có nghĩa “tìm mọi tổ tiên rồi đi tới title xa nhất”.

Muốn truyền cả khối làm title, gán tên lên wrapper trực tiếp. Muốn tiêu đề và thân bài vào hai vị trí độc lập, đặt chúng thành hai con trực tiếp của host. Đó là quyết định cấu trúc nội dung, không phải một selector CSS cần thêm độ mạnh.

### 3.3. Tên không khớp không tự rơi về mặc định

Với khung chỉ công bố title, summary, actions và slot mặc định:

| Node đầu vào trực tiếp | Kết quả trong hợp đồng này |
| --- | --- |
| p không có slot | Thuộc slot mặc định |
| p có slot rỗng | Thuộc slot mặc định |
| h2 có slot="title" | Thuộc vị trí title |
| Hai p cùng có slot="summary" | Cả hai vào summary theo thứ tự con của host |
| p có slot="archive" | Không có vị trí khớp; không tự chuyển về mặc định |
| p có slot="Title" | Không khớp với tên title |
| Text chỉ chứa khoảng trắng | Vẫn có thể được gán vào slot mặc định |

Tên là chuỗi để ghép chính xác, không phải danh sách class. Tránh tự ý thêm khoảng trắng đầu/cuối vào tên. Với API tự đặt, chọn vài tên đơn giản và tài liệu hóa chúng; đừng dựa vào suy đoán rằng trình duyệt sẽ sửa tên gần đúng.

Node không có vị trí khớp vẫn ở light DOM. Không được dùng “không được trình bày qua slot” làm cách bảo vệ dữ liệu. Cơ chế này không phải ranh giới phân quyền hay lọc nội dung.

### 3.4. Một tên lặp không tạo ra hai bản sao

Nếu shadow tree có hai `slot name="title"`, việc gán tự động sẽ chọn slot khớp đầu tiên theo thứ tự cây. Nó không nhân đôi node title cho cả hai. Tương tự, không thêm hai default slot rồi mong cùng một nội dung xuất hiện hai nơi.

Slot thứ hai có thể đang dùng fallback riêng của nó vì không nhận node nào; nhìn vào giao diện có thể khiến người viết tưởng rằng nội dung đã được phân chia khác. Khi kiểm tra lỗi, đọc tên của toàn bộ slot và thứ tự của chúng trước khi viết thêm JavaScript.

Nếu thực sự cần cùng một dữ liệu ở hai vị trí, hãy thiết kế hai biểu diễn có chủ ý từ dữ liệu, hoặc hai node riêng. Đừng biến việc clone node có trạng thái thành tác dụng phụ ngầm của API slot.

### 3.5. Lần theo hai câu hỏi: node đi đâu, slot hiển thị gì?

Sơ đồ mô tả phân phối theo tên của bài. Bước đọc danh sách được thực hiện **cho từng slot có thật**, không tạo một slot mặc định giả để nhận tên không khớp.

```mermaid
flowchart TD
  A["Light DOM hoặc tên vị trí thay đổi"] --> B["Trình duyệt cập nhật phân phối theo tên"]
  B --> C["Xét tên của từng Element hoặc Text con trực tiếp"]
  C --> D{"Có slot khớp tên trong shadow tree?"}
  D -->|"Có"| E["Gán vào slot khớp đầu tiên"]
  D -->|"Không"| F["Giữ node không được gán"]
  E --> G["Giữ nguyên node và cha DOM"]
  F --> G
  G --> H["Đọc danh sách gán của từng slot có thật"]
  H --> I{"Danh sách gán rỗng?"}
  I -->|"Có"| J["Dùng nội dung fallback của slot"]
  I -->|"Không"| K["Dùng đầu vào được gán kể cả Text hoặc Element ẩn"]
  J --> L["Đối chiếu snapshot chẩn đoán với quan sát"]
  K --> L
  L --> M["Thử riêng trình bày, bàn phím và công nghệ hỗ trợ"]
```

Comment không đi vào nhánh slottable của sơ đồ. Việc không nhìn thấy chữ không đủ để chọn nhánh fallback; ví dụ ngoại tuyến dưới đây tách hai câu hỏi đó bằng dữ liệu chẩn đoán và ca thử thực tế.

## 4. Fallback là điều kiện cấu trúc, không phải kiểm tra nội dung nghiệp vụ

Phần con nằm ngay bên trong `slot` là nội dung dự phòng. Theo [HTML Standard: phần tử slot](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element), slot biểu diễn node đã được gán nếu có; nếu không thì dùng phần nội dung của nó.

Điểm dễ sai nằm ở từ **có**: có node được gán, chứ không phải có đoạn chữ người dùng thấy là hữu ích.

### 4.1. Khoảng trắng có thể làm vùng trông rỗng

Trong một host chỉ chứa các phần tử named slot, nếu bạn xuống dòng và thụt đầu dòng giữa chúng, các Text khoảng trắng có thể trở thành đầu vào của default slot. Lúc ấy fallback của default slot không còn là nội dung được trình bày, mặc dù các Text chỉ tạo ra khoảng trống.

Vì vậy, hai cách viết “nhìn giống rỗng” chưa chắc có cùng đầu vào DOM:

- Host thực sự không có node con tên rỗng.
- Host có vài Text chứa dấu cách hoặc xuống dòng.

Không dùng `assignedElements().length === 0` để kết luận default slot sẽ dùng fallback. Cách đọc đó bỏ qua Text. Trong bài, điều kiện fallback được đối chiếu bằng danh sách `assignedNodes()` không flatten của chính slot.

### 4.2. Element rỗng và element ẩn vẫn là đầu vào

Một `span slot="summary"` rỗng vẫn là Element được gán vào summary. Một Element mang `hidden` hoặc bị CSS làm không hiển thị không vì thế mà bị xóa khỏi danh sách gán. Fallback không tự bật lại theo độ dài văn bản hay trạng thái hiển thị.

Nếu quy tắc nghiệp vụ là “mô tả không có chữ thì hiện hướng dẫn”, phía sở hữu dữ liệu cần chuẩn hóa và quyết định có tạo node summary hay không. Đó là tầng ứng dụng khác với cơ chế fallback của slot.

### 4.3. Fallback không bị xóa khi có đầu vào

Node fallback vẫn thuộc cây nội bộ. Khi đầu vào không còn, nó có thể được dùng lại. Không cần tạo lại fallback sau mỗi lần xóa một note trong light DOM.

Ngược lại, đừng clone fallback sang light DOM để làm nó “thành nội dung thật”. Khi đó bạn đang tạo một đầu vào mới và thay đổi điều kiện fallback ban đầu.

### 4.4. Chọn mức fallback có ích

Với khung bài học, fallback nên trả lời một câu hỏi cụ thể:

- Title: khung này là gì khi chưa truyền tiêu đề?
- Summary: có cần lời giải thích ngắn nếu không có mô tả?
- Nội dung chính: hiện trạng thái rỗng thế nào mà không tạo hành động giả?
- Actions: vùng này có thể chỉ chứa thông báo “chưa có hành động bổ sung” thay vì nút không làm gì.

Không đưa một thông báo thành công giả hoặc một nút có vẻ đã được lưu vào fallback. Slot thiếu nội dung không đồng nghĩa tác vụ đã hoàn thành.

## 5. Quyền sở hữu, ngữ nghĩa và cách định kiểu

### 5.1. Trang giữ nội dung của trang

Trong ví dụ sắp viết, component chỉ tạo khung. Nó không chạy `replaceChildren()` trên host và không di chuyển các con của host vào shadow root. Mọi note do trang thêm sẽ được trang giữ tham chiếu và xóa đúng note đó khi đặt lại.

Thiết kế này tránh hai lỗi:

- Một lần dựng lại khung xóa mất listener hoặc tham chiếu của phía sử dụng.
- Component “dọn rác” bằng cách xóa cả Text hay Element mà một bên khác đã tạo.

Nếu component cần đọc đầu vào để tính trạng thái, hãy công bố rõ nó chỉ đọc hay được phép sửa. Với rich content do bên ngoài quản lý, mặc định an toàn về thiết kế là không tự ý sửa cây con.

### 5.2. Heading và nút phải có ý nghĩa thật

`slot name="title"` không tự biến một `span` thành heading. Bài dùng `h2` do trang cung cấp dưới một `h1` chung. Khi đặt khung vào một màn hình khác, trang cần chọn cấp heading phù hợp, không chọn cấp chỉ vì kích thước chữ. Xem [WAI: Headings](https://www.w3.org/WAI/tutorials/page-structure/headings/).

Tương tự, một `div slot="actions"` không tự trở thành nút. Các hành động của ví dụ dùng `button type="button"`, có nhãn bằng chữ và giữ đường đi bàn phím tự nhiên. Không gắn `tabindex="0"` lên toàn bộ host chỉ vì nó chứa các nút.

Bố cục trong khung theo cùng trật tự tác vụ: title, summary, body, actions. Đừng dùng named slot như công cụ xáo trộn thứ tự hiển thị tùy hứng rồi coi kiểm tra bàn phím là việc làm sau.

### 5.3. CSS nội bộ không tự chọn mọi hậu duệ bên ngoài

CSS của trang vẫn có thể định kiểu nội dung light DOM mà trang tạo. Trong shadow stylesheet, `::slotted(...)` dùng để nhắm phần tử được gán phù hợp, không phải một selector xuyên sâu tùy ý qua toàn bộ cây con.

Trong ví dụ, khung chỉ chuẩn hóa margin ở đầu vào trực tiếp. Nội dung sâu bên trong danh sách vẫn có kiểu do trang phụ trách. Nếu `div` được gán chứa nhiều `p`, không giả định `::slotted(p)` sẽ chọn những `p` nằm sâu trong `div`.

Phần này có thể tra trong [CSS Shadow Module Level 1: slotted pseudo-element](https://drafts.csswg.org/css-shadow-1/#slotted-pseudo). Đây là tài liệu đang phát triển; bài không dựa vào các tính năng thử nghiệm như `:has-slotted`.

## 6. Ví dụ hoàn chỉnh: hai khung và một note giữ nguyên danh tính

### 6.1. Dữ kiện, hành vi và giới hạn

Lưu toàn bộ mã dưới đây thành một tệp HTML rồi mở trực tiếp bằng trình duyệt có Custom Elements và Shadow DOM.

Trang có:

- Khung A chứa đủ nội dung, title, summary và một nút do trang sở hữu.
- Khung B có title, summary, actions nhưng ban đầu **không có đầu vào default slot**.
- Một note tùy chọn do trang tạo đúng một lần mỗi lượt thêm.
- Điều khiển đưa cùng note về mặc định, summary hoặc một tên không được hỗ trợ là archive.
- Một nút thêm/bỏ đúng một Text gồm ba dấu cách để quan sát điều kiện fallback.
- Bản chẩn đoán bằng chữ, chỉ cập nhật sau các thao tác đã biết hoặc khi bấm đọc lại.

Dòng markup của khung B cố ý không xuống dòng giữa các node con. Đây là cách giữ đầu vào default slot ban đầu rỗng trong phòng thực hành, **không phải quy tắc bắt mọi dự án viết HTML một dòng**.

Demo không nhận HTML do người dùng nhập. Nội dung động dùng `createElement()`, `createTextNode()` và `textContent`; template là markup hằng trong tệp. Không có mạng, timer hay tác vụ nền.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành slot và named slot</title>
  <style>
    body {
      margin: 0 auto;
      max-width: 66rem;
      padding: 1.25rem;
      color: #182a3a;
      background: #f4f7fa;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    fieldset {
      margin-block: 1rem;
      padding: 1rem;
      border: 1px solid #657b8d;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: .75rem;
      align-items: center;
    }
    button, select {
      font: inherit;
      padding: .45rem .7rem;
    }
    :focus-visible {
      outline: 3px solid #1546ad;
      outline-offset: 3px;
    }
    study-slot-panel {
      display: block;
      margin-block: 1rem;
    }
    study-slot-panel > [slot="title"] {
      font-size: 1.3rem;
    }
    study-slot-panel > .lesson-body p {
      margin-block: .4rem;
    }
    #notice { min-height: 3em; }
    #diagnostics {
      padding: 1rem;
      border: 1px solid #657b8d;
      background: white;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
  </style>
</head>
<body>
  <h1>Phân phối nội dung mà không đổi cha DOM</h1>
  <p>
    Mọi dữ liệu dưới đây chỉ dùng cho phòng thực hành ngoại tuyến.
    Đổi vị trí của note không lưu hay gửi thông tin.
  </p>

  <template id="panel-template">
    <style>
      :host {
        display: block;
        color: inherit;
      }
      .frame {
        padding: 1rem;
        border: 2px solid #52718a;
        border-radius: .6rem;
        background: white;
      }
      .summary { color: #344f64; }
      .body {
        margin-block: .8rem;
        padding-block: .6rem;
        border-block: 1px solid #a6b6c3;
      }
      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: .6rem;
      }
      ::slotted(*) {
        margin-block: .3rem;
      }
      .fallback { color: #4d5b69; }
    </style>
    <div class="frame">
      <div class="heading">
        <slot name="title"><h2>Góc học tập</h2></slot>
      </div>
      <div class="summary">
        <slot name="summary"><p class="fallback">Chưa có mô tả ngắn.</p></slot>
      </div>
      <div class="body">
        <slot><p class="fallback">Chưa có nội dung chính.</p></slot>
      </div>
      <div class="actions">
        <slot name="actions"><p class="fallback">Chưa có hành động bổ sung.</p></slot>
      </div>
    </div>
  </template>

  <study-slot-panel id="panel-a">
    <h2 slot="title">Khung A: ôn lại DOM</h2>
    <p slot="summary">Đọc cây trước khi thay đổi nội dung.</p>
    <div class="lesson-body">
      <p>Mục tiêu: tạo một đoạn ghi chú bằng API DOM.</p>
      <ul>
        <li>Chọn đúng node đầu vào.</li>
        <li>Giữ nội dung động ở dạng văn bản.</li>
      </ul>
    </div>
    <button id="action-a" type="button" slot="actions">Ghi nhận tại khung A</button>
  </study-slot-panel>

  <study-slot-panel id="panel-b"><h2 slot="title">Khung B: thử vị trí phân phối</h2><p slot="summary">Mô tả cố định của khung B.</p><button id="action-b" type="button" slot="actions">Ghi nhận tại khung B</button></study-slot-panel>

  <fieldset id="lab-controls" disabled>
    <legend>Điều khiển nội dung khung B</legend>
    <div class="controls">
      <button id="add-note" type="button">Thêm note</button>
      <button id="remove-note" type="button">Bỏ note</button>
      <label for="placement">Vị trí của note</label>
      <select id="placement">
        <option value="default">Nội dung mặc định</option>
        <option value="summary">Mô tả summary</option>
        <option value="archive">Tên không hỗ trợ: archive</option>
      </select>
      <button id="toggle-space" type="button" aria-pressed="false">Bật/tắt Text khoảng trắng</button>
      <button id="inspect" type="button">Đọc lại phân phối</button>
      <button id="reset" type="button">Đặt lại phòng thực hành</button>
    </div>
  </fieldset>

  <p id="notice" role="status">Đang chuẩn bị phòng thực hành.</p>
  <h2>Dữ liệu chẩn đoán của lượt đọc gần nhất</h2>
  <pre id="diagnostics">Chưa đọc.</pre>
  <noscript>
    <p>JavaScript đang tắt: nội dung light DOM vẫn là dữ liệu gốc, nhưng phòng thực hành không hoạt động.</p>
  </noscript>

  <script>
    (() => {
      const notice = document.getElementById("notice");
      const diagnostics = document.getElementById("diagnostics");
      const controls = document.getElementById("lab-controls");
      const template = document.getElementById("panel-template");

      const supported =
        "customElements" in window &&
        "attachShadow" in HTMLElement.prototype &&
        "HTMLSlotElement" in window &&
        "assignedNodes" in HTMLSlotElement.prototype;

      if (!supported) {
        notice.textContent = "Thiếu API cần thiết. Giữ nội dung gốc và không bật phòng thực hành.";
        return;
      }

      if (customElements.get("study-slot-panel")) {
        notice.textContent = "Tên study-slot-panel đã được dùng. Hãy mở bản tệp độc lập mới.";
        return;
      }

      class StudySlotPanel extends HTMLElement {
        constructor() {
          super();
          const fragment = document.importNode(template.content, true);
          const root = this.attachShadow({ mode: "open" });
          root.append(fragment);
        }
      }

      customElements.define("study-slot-panel", StudySlotPanel);

      const panelA = document.getElementById("panel-a");
      const panelB = document.getElementById("panel-b");
      const placement = document.getElementById("placement");
      const spaceButton = document.getElementById("toggle-space");
      const allowedPlacements = new Set(["default", "summary", "archive"]);

      let note = null;
      let ownedSpace = null;
      let actionsA = 0;
      let actionsB = 0;

      function applyPlacement(node, value) {
        if (!allowedPlacements.has(value)) {
          throw new TypeError("Tên vị trí không thuộc hợp đồng của phòng thực hành.");
        }
        if (value === "default") {
          node.removeAttribute("slot");
        } else {
          node.slot = value;
        }
      }

      function describeNode(node) {
        if (node.nodeType === Node.TEXT_NODE) {
          return "#text " + JSON.stringify(node.data);
        }
        const idPart = node.id ? "#" + node.id : "";
        return node.localName + idPart;
      }

      function readSlots(host) {
        return Array.from(host.shadowRoot.querySelectorAll("slot"), (slot) => {
          const assigned = slot.assignedNodes();
          return {
            name: slot.name || "(mặc định)",
            assigned: assigned.map(describeNode),
            fallbackByAssignment: assigned.length === 0,
            flattened: slot.assignedNodes({ flatten: true }).map(describeNode)
          };
        });
      }

      function renderReport() {
        const assignedSlot = note ? note.assignedSlot : null;
        const noteState = note
          ? {
              exists: true,
              parentIsPanelB: note.parentNode === panelB,
              requested: note.getAttribute("slot") ?? "(mặc định)",
              assigned: assignedSlot ? assignedSlot.name || "(mặc định)" : null
            }
          : { exists: false };

        diagnostics.textContent = JSON.stringify({
          panelA: readSlots(panelA),
          panelB: readSlots(panelB),
          note: noteState,
          ownedWhitespacePresent: ownedSpace !== null,
          actionCounts: { panelA: actionsA, panelB: actionsB }
        }, null, 2);
      }

      function announce(message) {
        notice.textContent = message;
        renderReport();
      }

      document.getElementById("add-note").addEventListener("click", () => {
        if (note !== null) {
          announce("Note đã tồn tại; không thêm bản sao.");
          return;
        }

        const next = document.createElement("p");
        next.id = "movable-note";
        next.textContent = "Ghi chú ngoại tuyến: slot chỉ chọn vị trí trình bày.";
        applyPlacement(next, placement.value);
        panelB.append(next);
        note = next;
        announce("Đã thêm một note vào light DOM của khung B.");
      });

      document.getElementById("remove-note").addEventListener("click", () => {
        if (note === null) {
          announce("Không có note do phòng thực hành tạo để bỏ.");
          return;
        }
        note.remove();
        note = null;
        announce("Đã bỏ đúng note do phòng thực hành tạo.");
      });

      placement.addEventListener("change", () => {
        if (note === null) {
          announce("Đã chọn vị trí cho lần thêm tiếp theo; hiện chưa có note.");
          return;
        }
        applyPlacement(note, placement.value);
        announce("Đã đổi tên slot của cùng note; cha DOM vẫn là khung B.");
      });

      spaceButton.addEventListener("click", () => {
        if (ownedSpace === null) {
          ownedSpace = document.createTextNode("   ");
          panelB.append(ownedSpace);
          spaceButton.setAttribute("aria-pressed", "true");
          announce("Đã thêm đúng một Text gồm ba dấu cách vào khung B.");
        } else {
          ownedSpace.remove();
          ownedSpace = null;
          spaceButton.setAttribute("aria-pressed", "false");
          announce("Đã bỏ Text khoảng trắng do phòng thực hành tạo.");
        }
      });

      document.getElementById("inspect").addEventListener("click", () => {
        announce("Đã đọc lại danh sách gán. Bản chẩn đoán không phải kết luận về khả năng tiếp cận.");
      });

      document.getElementById("reset").addEventListener("click", () => {
        if (note !== null) note.remove();
        if (ownedSpace !== null) ownedSpace.remove();
        note = null;
        ownedSpace = null;
        actionsA = 0;
        actionsB = 0;
        placement.value = "default";
        spaceButton.setAttribute("aria-pressed", "false");
        announce("Đã đặt lại node và bộ đếm do phòng thực hành quản lý; giữ nguyên nội dung cố định.");
      });

      document.getElementById("action-a").addEventListener("click", () => {
        actionsA += 1;
        announce("Khung A đã được ghi nhận " + actionsA + " lần trong bộ nhớ trang.");
      });

      document.getElementById("action-b").addEventListener("click", () => {
        actionsB += 1;
        announce("Khung B đã được ghi nhận " + actionsB + " lần trong bộ nhớ trang.");
      });

      controls.disabled = false;
      announce("Sẵn sàng. Khung B ban đầu không có đầu vào cho slot mặc định.");
    })();
  </script>
</body>
</html>
```

### 6.2. Đọc kết quả theo từng chuyển trạng thái

Bắt đầu lại bằng nút đặt lại trước mỗi ca độc lập:

| Thao tác | Điều cần đối chiếu |
| --- | --- |
| Chưa thêm note và chưa bật Text khoảng trắng | Default slot của B có assigned rỗng; fallback được dùng |
| Thêm note ở vị trí mặc định | Note thuộc default slot và parentIsPanelB là true |
| Bấm Thêm note thêm lần nữa | Không có note thứ hai, không đổi danh tính note |
| Đổi vị trí sang summary | Cùng note nằm sau mô tả cố định trong summary; body trở lại fallback nếu không có Text khoảng trắng |
| Đổi vị trí sang archive | Note vẫn là con B, nhưng assigned là null; không tự về default slot |
| Chuyển từ archive về mặc định | Note lại được gán vào default slot mà không tạo lại |
| Bỏ note rồi bật Text khoảng trắng | Default slot có một Text; fallback không được dùng dù vùng trông rỗng |
| Tắt Text khoảng trắng | Default slot trở lại danh sách rỗng và dùng fallback |
| Bấm nút ghi nhận trong A hoặc B | Listener của trang tiếp tục hoạt động; bộ đếm không phải dữ liệu đã lưu lâu dài |
| Đặt lại sau nhiều lần đổi | Chỉ node do phòng thực hành tạo bị gỡ; title, summary và action cố định vẫn là các node cũ |

Bản chẩn đoán có thể hiện nhiều Text khoảng trắng ở default slot của A vì markup A được trình bày nhiều dòng. Đây là đầu vào thật, không phải log thừa. A vẫn có khối nội dung chính nên các Text đó không gây ngạc nhiên về fallback như ca B rỗng.

### 6.3. Vì sao dùng cùng note thay vì clone?

Một biến `note` biểu diễn đúng một node do trang sở hữu. Thay `note.slot` chỉ thay yêu cầu phân phối. Không thay `note.parentNode`, không thay text và không xóa listener nào trên node.

Trong ứng dụng thật, nội dung truyền vào có thể chứa input đang nhập dở hoặc một nút có trạng thái. Cách giữ nguyên node giúp tránh đánh mất trạng thái vì dựng lại nội dung không cần thiết. Tuy vậy, chuyển một điều khiển đang có focus sang vị trí khác vẫn có thể gây thay đổi trải nghiệm; tính “giữ nguyên object” không tự chứng minh focus vẫn hợp lý.

Lab chỉ tự đổi vị trí một `p` không tương tác. Các nút điều khiển nằm ngoài vùng đang thay đổi, và mã không gọi `focus()`. Đây là quyết định hạn chế phạm vi, không phải bằng chứng rằng mọi kiểu phân phối lại đều không ảnh hưởng bàn phím.

### 6.4. Vì sao để component không biết note?

Phần tử tùy chỉnh không có danh sách note hay bộ đếm. Nó không cần làm việc lại khi note được thêm hoặc tên slot thay đổi. Bộ máy trình duyệt chịu trách nhiệm gán. Trang chịu trách nhiệm dữ liệu, thao tác và chẩn đoán.

Nếu sau này khung cần ẩn một đường viền khi không có actions, mới thêm cơ chế đọc danh sách gán và phản ứng phù hợp. Không thêm observer chỉ vì có slot; một yêu cầu trình bày thuần túy có thể chưa cần JavaScript theo dõi.

### 6.5. Vì sao kiểm tra cả assigned và flattened?

`assignedNodes()` cho biết đầu vào trực tiếp được gán. Với `flatten: true`, API còn giải quyết các slot có liên quan và fallback theo thuật toán flatten; nó không có nghĩa “liệt kê mọi hậu duệ HTML”.

Trong template của lab không có slot lồng nhau. Khi B chưa có đầu vào default, danh sách assigned của slot đó rỗng, nhưng danh sách flattened có node fallback. Nếu nội dung bên trong slot được định dạng thêm bằng khoảng trắng, các Text ở đó cũng có thể xuất hiện trong kết quả flatten. Sự khác nhau giúp người học không nhầm “không có đầu vào” với “không có nội dung nào để trình bày”.

Xem [HTML Standard: assignedNodes và assignedElements](https://html.spec.whatwg.org/multipage/scripting.html#dom-slot-assignednodes) khi cần chọn đúng API. Các danh sách đọc ra là kết quả tại thời điểm gọi; chẩn đoán của lab không tự làm mới khi bạn sửa DOM bên ngoài các handler đã biết.

## 7. Khi nội dung thay đổi ngoài các nút của lab

Nếu chỉnh trực tiếp light DOM bằng DevTools, bấm “Đọc lại phân phối” để lấy bản chẩn đoán mới. Màn hình trình duyệt có thể đã được cập nhật trong khi `pre` vẫn là ảnh chụp dữ liệu của lượt cũ.

Một component cần phản ứng tự động có thể nghe `slotchange` trên slot. Nhưng đó là tín hiệu về sự thay đổi phân phối, không phải thông báo chung cho mọi thay đổi sâu bên trong một node đã được gán. Nếu `div` vẫn là đầu vào cũ và bạn sửa một `p` nằm trong nó, không mặc định coi `slotchange` là một MutationObserver của toàn cây con.

Chỉ quan sát sâu khi có yêu cầu cụ thể, xác định chủ sở hữu observer và cách dọn dẹp. Đừng bắt đầu bằng một observer toàn trang để bù cho việc chưa hiểu direct child. Cơ chế theo dõi chuyên sâu không cần thiết cho lab này.

Khi ghép component lồng nhau, viết rõ ranh giới nào nhận node nào. Một node có thể tham gia cách trình bày qua nhiều tầng slot, nhưng điều đó không biến nó thành hậu duệ DOM của mọi tầng. Hãy đọc API của từng tầng và xác minh từng ranh giới nhỏ thay vì gọi flatten rồi coi kết quả là toàn bộ cây DOM.

## 8. Kiểm tra bằng đúng loại bằng chứng

### 8.1. Điều có thể kiểm tra từ mã

Có thể rà soát hoặc viết kiểm tra logic có kiểm soát để xác nhận:

- Giá trị placement ngoài whitelist bị từ chối trước khi sửa node.
- Thao tác thêm lần hai không sinh thêm node.
- Đặt lại chỉ gỡ note và Text do lab giữ tham chiếu.
- Các handler không đọc hay thay `innerHTML` động.
- Không có handler nào xóa title, summary hoặc action cố định.
- Không có lời gọi `focus()` ngầm hay đánh chặn Tab.
- Tên các vị trí thống nhất giữa bảng hợp đồng và template.
- Hai host nhận hai bản sao độc lập của template.

Một mock có thể giúp kiểm tra gọi hàm, tham chiếu node và quy tắc điều khiển. Nó **không chứng minh** trình duyệt thật đã phân phối slot, trình bày fallback, giữ thứ tự bàn phím hoặc cung cấp ngữ nghĩa cho trình đọc màn hình.

### 8.2. Ma trận thử trình duyệt

Bảng sau là kế hoạch phải chạy trên bản tệp thực tế. Ghi tên trình duyệt, phiên bản, hệ điều hành, biến thể mã và kết quả quan sát; không điền PASS chỉ vì dự đoán phù hợp với chuẩn.

| Ca độc lập | Chuẩn bị | Quan sát cần ghi |
| --- | --- | --- |
| Khởi tạo | Tệp mới, API có sẵn | Hai khung xuất hiện; B có fallback body |
| Khoảng trắng | Đặt lại, bật Text | B trông rỗng ở body; assigned chứa Text; tắt thì fallback trở lại |
| Gán named | Thêm note rồi chọn summary | Cùng note nằm ở summary; cha DOM không đổi |
| Tên không hỗ trợ | Chọn archive khi note tồn tại | Note không được phân phối; vẫn tìm được trong light DOM |
| Xóa tên slot | Đưa note về mặc định | Không còn thuộc tính slot trên note; phân phối về body |
| Nhiều node cùng tên | Thêm một summary thứ hai trên bản sao | Summary nhận cả hai theo thứ tự của host |
| Wrapper trực tiếp | Bọc title trong một div không tên trên bản sao | Không kéo h2 sâu trong wrapper về title của khung ngoài |
| Lặp tên vị trí | Thêm slot title thứ hai trong template của bản sao | Node title chỉ được gán cho vị trí khớp đầu tiên; đọc fallback còn lại |
| Danh tính nút | Giữ tham chiếu action-b, thử note rồi đặt lại | action-b vẫn là node cũ và listener tăng bộ đếm một lần mỗi bấm |
| Bàn phím | Không dùng chuột | Đến và kích hoạt được các nút/select; có viền focus; thao tác note không làm mất vị trí điều khiển |
| Đọc cấu trúc | Dùng tổ hợp browser/AT đã chọn | Heading và nội dung có thứ tự, nhãn nút rõ; báo riêng phần chưa thử |
| Không có JavaScript | Tắt script rồi nạp lại | Không có lab động; đánh giá nội dung light DOM và lời giải thích thay thế thực tế |

Với các ca sửa template, dùng bản sao tệp độc lập và tải lại. Sửa nội dung nguồn template sau khi component đã clone không tự sửa những shadow tree đã tồn tại; đừng trộn lỗi khởi tạo bản thử với lỗi phân phối.

### 8.3. Cách ghi một phát hiện có ích

Một báo cáo “slot bị lỗi” còn thiếu thông tin. Báo cáo tốt hơn có dạng:

> Trên bản thử X, sau Đặt lại rồi Bật Text khoảng trắng, vùng body của khung B không hiện câu fallback. Lượt đọc cho thấy default slot có một Text gồm ba dấu cách; note không tồn tại. Đây phù hợp với điều kiện gán cấu trúc của demo. Nếu sản phẩm muốn coi trường hợp này là rỗng nghiệp vụ thì cần đổi hợp đồng đầu vào, không sửa tên slot.

Mẫu đó tách **quan sát**, **giải thích theo hợp đồng** và **yêu cầu sản phẩm**. Không đưa kết luận WCAG hoặc kết luận “hỗ trợ mọi AT” từ một ảnh chụp hay một assertion JavaScript.

## Lỗi thường gặp và cách sửa

| Triệu chứng hoặc cách làm | Nguyên nhân cần xem | Điều chỉnh |
| --- | --- | --- |
| Named slot không nhận tiêu đề | Đã viết name trên h2 thay vì slot | Kiểm tra đúng thuộc tính ở hai đầu hợp đồng |
| Bọc thêm div làm tiêu đề về sai vùng | Ranh giới gán chỉ xét con trực tiếp | Gán slot lên wrapper hoặc đổi cấu trúc thành các con trực tiếp |
| Nội dung tên lạ biến mất khỏi vùng mong đợi | Không có slot tên tương ứng | Sửa tên hoặc dùng API mặc định có chủ ý; không chờ fallback tự nhận |
| Fallback không hiện dù không có Element mặc định | Có Text khoảng trắng được gán | Đọc assignedNodes và xem đầu vào thực tế |
| Dùng assignedElements rỗng để kết luận fallback | Đã bỏ qua Text | Chọn phép kiểm tra phù hợp với câu hỏi cấu trúc |
| Tạo hai slot cùng tên để nhân đôi nội dung | Nhầm phân phối với clone | Dùng một vị trí hoặc tạo hai biểu diễn có dữ liệu riêng |
| Sửa template mà instance cũ không đổi | Template là nguồn clone, không phải liên kết sống | Tạo bản thử mới hoặc thiết kế cơ chế cập nhật riêng |
| Mất listener sau khi đổi nội dung | Mã đã dựng lại node bằng chuỗi hoặc clone | Giữ nguyên node và thay thuộc tính slot khi đúng nhu cầu |
| CSS trong shadow không chọn p sâu trong div được gán | Hiểu slotted như selector xuyên mọi hậu duệ | Phân chia kiểu giữa wrapper trực tiếp và nội dung do trang sở hữu |
| Gỡ mọi Text trống của host để làm fallback xuất hiện | Component tự ý sửa nội dung không thuộc nó | Đặt hợp đồng đầu vào và chỉ dọn node chính mình tạo |
| Tin rằng không được phân phối là đã bảo vệ dữ liệu | Nhầm trình bày với phân quyền | Không đưa dữ liệu không được phép tới client; slot không là cơ chế bảo vệ |
| Thấy đúng bố cục rồi bỏ thử bàn phím và ngữ nghĩa | Ảnh chụp không thể hiện đầy đủ hành trình | Thử heading, thứ tự đọc, nút và focus trên môi trường thực |

Những lỗi này không cùng một tầng. Lỗi tên và direct child là lỗi ghép cấu trúc; mất listener là lỗi sở hữu node; rào cản bàn phím là vấn đề hành trình. Phân loại trước giúp tránh giải pháp quá lớn, chẳng hạn viết lại component chỉ để sửa một thuộc tính bị sai tên.

## Bài thực hành

Làm từng bài trên **bản sao độc lập** với dữ liệu hư cấu. Ghi dự đoán trước, rồi ghi quan sát và môi trường nếu thực sự chạy bằng trình duyệt; không đổi một kết quả dự kiến thành PASS.

### Bài 1. Lập bảng phân phối có đầu vào xác định

Tạo một host mới dùng template của lab, không thêm Text định dạng. Chỉ thêm bốn `p` con trực tiếp theo thứ tự: `s1` có `slot="summary"`, `s2` có `slot="summary"`, `body1` không có `slot`, `orphan` có `slot="archive"`; mỗi node có chữ khác nhau để nhận diện.

Đầu ra cần nộp: bảng bốn hàng gồm node, vị trí dự kiến và cha DOM; danh sách ID của summary/default; điều kiện fallback của title/actions. Nếu bản thử có thêm Text, ghi riêng nguồn của Text thay vì sửa số lượng để khớp dự đoán.

### Bài 2. Sửa wrapper theo hai ý định khác nhau

Trên bản sao mới của khung B, bọc `h2 slot="title"` trong một `div` không có `slot` trước khi nạp script. Giữ các node cố định khác như cũ.

Đầu ra cần nộp: giải thích vị trí của wrapper và của heading con, rồi đưa ra **hai cấu trúc sửa**: (a) truyền cả wrapper làm title; (b) truyền title và body độc lập. Không dùng handler kéo heading ra khỏi wrapper khi component kết nối.

### Bài 3. Tách rỗng cấu trúc khỏi rỗng nghiệp vụ

Dùng một host thử không có đầu vào mặc định; các named slot không thay đổi. Thử bốn ca độc lập: không thêm gì; thêm Text ba dấu cách; thêm `span` rỗng không tên; thêm `p hidden` không tên. Gỡ đúng node của ca cũ trước ca sau.

Đầu ra cần nộp: bảng `assignedNodes()`, `assignedElements()`, điều kiện fallback và phần nhìn thấy dự kiến cho từng ca. Thêm một quy tắc ứng dụng cho “mô tả toàn khoảng trắng” và chỉ rõ bên nào quyết định tạo/bỏ node.

### Bài 4. Giữ danh tính và hành vi của action

Trên lab mới, trang tạo thêm một `button type="button"` mang `slot="actions"` vào B; chữ ban đầu là “Hành động thêm: 0”. Gắn một listener của trang để tăng bộ đếm riêng và cập nhật chữ nút.

Đầu ra cần nộp: mã cài đặt, tham chiếu đối chiếu danh tính và kết quả sau ba vòng thêm note → đổi sang summary → archive → mặc định → đặt lại. Mỗi vòng kích hoạt action thêm một lần; bộ đếm phải là 3, nút không bị lab xóa, listener không bị nhân đôi. Báo riêng việc dùng `click()` tổng hợp với việc thật sự thao tác bằng bàn phím.

### Bài 5. Viết hợp đồng một khung nhiệm vụ học

Thiết kế khung có title, nội dung chính và actions; phía dùng truyền heading, rich content và nút có hành vi. Component chỉ giữ khung, không giành quyền sửa node đầu vào.

Đầu ra cần nộp: bảng mỗi vị trí gồm tên, chủ sở hữu, số lượng mong muốn, ngữ nghĩa, fallback và chính sách đầu vào không hợp lệ. Viết ít nhất ba ca biên dưới dạng chuẩn bị → hành động → kết quả cần quan sát, cùng lời giải thích khi nào nên dùng property string thay vì slot.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Với đúng bốn node, không có Text phụ:

| Node | Vị trí dự kiến | Cha DOM |
| --- | --- | --- |
| s1 | summary | Host thử |
| s2 | summary, sau s1 | Host thử |
| body1 | Mặc định | Host thử |
| orphan | Không được gán | Host thử |

Summary có danh sách ID `["s1", "s2"]`; default là `["body1"]`. Title và actions có danh sách gán rỗng nên dùng fallback riêng. Hai node summary cùng tên là đầu vào hợp lệ về cơ chế; nếu sản phẩm chỉ muốn một summary, cần thêm hợp đồng ở tầng ứng dụng. Kiểm tra này không đòi hỏi clone node.

**Bài 2.** Wrapper là con trực tiếp tên rỗng nên thuộc default slot; heading bên trong không được kéo riêng về title của khung ngoài. Title vì thế không có đầu vào và dùng fallback. Hai cách sửa phù hợp hai ý định:

```html
<!-- Ý định A: cả khối là đầu vào title. -->
<div slot="title"><h2>Tiêu đề của khối</h2><p>Chú thích đi cùng tiêu đề.</p></div>

<!-- Ý định B: title và body là hai đầu vào trực tiếp độc lập. -->
<h2 slot="title">Tiêu đề của nhiệm vụ</h2>
<div><p>Nội dung chính của nhiệm vụ.</p></div>
```

Đây là hai phương án thay thế, không chép cả hai vào cùng một host rồi kỳ vọng chỉ có một title. Chọn phương án bằng cấu trúc nội dung mong muốn; không thêm JavaScript di chuyển nội dung ngầm.

**Bài 3.** Bảng cho default slot, đọc API không flatten:

| Ca | Số assignedNodes | Số assignedElements | Dùng fallback? | Phần nhìn thấy dự kiến |
| --- | --- | --- | --- | --- |
| Không có đầu vào | 0 | 0 | Có | Câu fallback |
| Text ba dấu cách | 1 | 0 | Không | Có thể trông rỗng |
| span rỗng | 1 | 1 | Không | Không có chữ từ span |
| p hidden | 1 | 1 | Không | p bị ẩn, fallback vẫn không thay thế |

Element ẩn không bị loại khỏi đầu vào chỉ vì không hiển thị. Một chính sách ứng dụng có thể là: trang chuẩn hóa chuỗi mô tả bằng `trim()`; nếu rỗng thì **không tạo** node summary; nếu có chữ thì tạo `p` bằng `textContent` và gán summary. Trang là chủ sở hữu dữ liệu nên ra quyết định đó trước khi cung cấp node. Không xóa Text của bên khác để ép fallback.

**Bài 4.** Chạy mã cài đặt sau **một lần** trên bản lab vừa nạp. Nút thuộc trang, không thuộc biến `note` hoặc `ownedSpace` mà reset của lab quản lý:

```js
const actionHost = document.getElementById("panel-b");
const extraAction = document.createElement("button");
extraAction.type = "button";
extraAction.slot = "actions";
extraAction.id = "exercise-extra-action";
let extraClicks = 0;
extraAction.textContent = "Hành động thêm: 0";

function countExtraAction() {
  extraClicks += 1;
  extraAction.textContent = "Hành động thêm: " + extraClicks;
}

extraAction.addEventListener("click", countExtraAction);
actionHost.append(extraAction);
const retainedAction = extraAction;
```

Sau mỗi vòng thao tác note và reset, kích hoạt nút thêm một lần. Đối chiếu sau vòng thứ ba:

```js
console.assert(extraAction === retainedAction, "Phải giữ cùng object.");
console.assert(extraAction.parentNode === actionHost, "Nút vẫn thuộc B.");
console.assert(extraClicks === 3, "Mỗi lần kích hoạt chỉ tăng một đơn vị.");
console.assert(extraAction.textContent === "Hành động thêm: 3");
```

Không cài listener trong hàm đọc chẩn đoán, vì hàm đó có thể chạy nhiều lần. Mã reset của lab giữ nguyên node cố định và node ngoài hai tham chiếu lab sở hữu. Khi dọn bản thử, gọi `extraAction.removeEventListener("click", countExtraAction)` rồi `extraAction.remove()`. Gọi `click()` có thể đối chiếu logic bộ đếm nhưng không xác nhận thứ tự Tab, viền focus hoặc hành vi AT; các phần đó cần quan sát riêng.

**Bài 5.** Một phương án hợp lệ:

| Vị trí | Chủ sở hữu node | Mong muốn và ngữ nghĩa | Fallback / đầu vào sai |
| --- | --- | --- | --- |
| title | Trang dùng khung | Một heading phù hợp màn hình, có thể kèm khối chú thích nếu hợp đồng cho phép | Heading “Nhiệm vụ học”; tầng tích hợp báo nếu có nhiều title khi chỉ mong một |
| Tên rỗng | Trang dùng khung | Một hoặc nhiều khối nội dung chính có thứ tự | “Chưa có nội dung nhiệm vụ”; Text khoảng trắng vẫn có thể chặn fallback |
| actions | Trang dùng khung | Không hoặc nhiều button/link thật, có nhãn và hành vi do trang quản lý | Câu hướng dẫn hoặc vùng không có hành động; không tự tạo nút thành công giả |

Chính sách chung: tên không công bố không tự về mặc định; cung cấp chẩn đoán trong giai đoạn tích hợp, không âm thầm đổi tên hay kéo node. Số lượng và ngữ nghĩa là yêu cầu ứng dụng, slot không tự ép chúng.

Các ca biên có thể gồm: không có title → dùng fallback; title nằm sâu trong wrapper không tên → wrapper về body, cần sửa cấu trúc; body chỉ có Text trắng → không có fallback, đối chiếu chính sách dữ liệu; hai actions cùng tên → giữ thứ tự đầu vào và thử bàn phím thực tế. Nếu chỉ cần một nhãn thuần văn bản do component tự tạo và kiểm soát, property string rõ kiểu/giá trị mặc định có thể đơn giản hơn. Slot phù hợp khi trang phải giữ rich content, ngữ nghĩa và hành vi của node.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `name="title"` trên heading không tương đương `slot="title"`?
2. Một slot có `assignedElements().length === 0` đã đủ để kết luận dùng fallback chưa? Vì sao?
3. Nếu có hai slot cùng tên summary, node đầu vào có được nhân đôi không? Đọc gì để chẩn đoán?
4. Vì sao đổi `note.slot` không yêu cầu gắn lại listener trên chính note, nhưng vẫn chưa chứng minh trải nghiệm focus đúng?
5. Sửa chữ trong một `p` nằm sâu trong wrapper đã được gán có nhất thiết phát `slotchange` không?
6. JSON cho thấy phân phối đúng và một mock chạy thành công cho phép kết luận gì về bàn phím, thứ tự đọc và AT?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `name` đặt tên vị trí trên phần tử slot; `slot` đặt tên đầu vào muốn ghép trên Element. Heading mang `name` không thay đổi tên slottable theo hợp đồng, nên phải kiểm tra đúng thuộc tính ở đúng phía.
2. Chưa đủ, vì phép đọc đó chỉ giữ Element. Text khoảng trắng có thể nằm trong danh sách `assignedNodes()` và làm fallback không được dùng dù không có Element nào.
3. Không nhân đôi. Với phân phối tự động theo tên, kiểm tra slot khớp đầu tiên theo thứ tự shadow tree và danh sách gán riêng của từng slot; fallback ở slot còn lại không phải bản sao đầu vào.
4. Đổi tên slot không tạo object mới nên listener trực tiếp vẫn gắn trên node cũ. Nhưng đường trình bày/đọc của nội dung có thể đổi; giữ danh tính không thay thế việc thử focus và hành trình thực tế.
5. Không nhất thiết: node wrapper được gán vẫn có thể là cùng đầu vào, chỉ nội dung sâu thay đổi. Nếu sản phẩm cần theo dõi thay đổi đó, xác định yêu cầu và dùng quan sát thích hợp có phạm vi/cleanup, không coi slotchange là observer toàn cây.
6. Chỉ kết luận trong phạm vi dữ liệu và logic đã kiểm tra. Phải chạy bàn phím, trình bày và tổ hợp browser/AT mục tiêu để ghi bằng chứng tương ứng; một mock không thực thi thuật toán phân phối gốc, và JSON không phải chứng nhận WCAG.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố đúng tên title/summary/actions và đầu vào tên rỗng; không dùng tên gần giống.
- [ ] Các node cần phân phối nằm trực tiếp dưới host ở đúng ranh giới ghép.
- [ ] Không lặp tên slot với kỳ vọng nhân đôi nội dung; đã kiểm tra thứ tự khớp nếu bản mẫu có tên lặp.
- [ ] Đối chiếu fallback với danh sách gán gồm cả Text, không chỉ assignedElements hay chữ nhìn thấy.
- [ ] Có ca độc lập cho Text trắng, Element rỗng, Element hidden và tên không hỗ trợ.
- [ ] Trang/component có hợp đồng sở hữu node; không tự ý xóa hoặc clone nội dung bên kia quản lý.
- [ ] Các instance dùng bản sao cấu trúc riêng, không chia sẻ một fragment đã bị chuyển đi.
- [ ] Heading và button/link được chọn theo ngữ nghĩa, không suy từ tên slot hoặc kích thước chữ.
- [ ] Đã tách selector slotted cho đầu vào trực tiếp khỏi kiểu của hậu duệ light DOM.
- [ ] Chẩn đoán ghi rõ thời điểm đọc, phân biệt assigned với flatten và không giả vờ tự cập nhật.
- [ ] Ghi kết quả trình duyệt/bàn phím/AT theo môi trường thực; phần chưa chạy không được ghi PASS.
- [ ] Nội dung động dùng DOM/text APIs như hợp đồng; không xem không được phân phối là cơ chế bảo vệ dữ liệu.

## 9. Điểm cần mang theo

Slot là một hợp đồng ghép nội dung, không phải thao tác sao chép hay di chuyển cây DOM. Named slot làm vị trí có tên; default slot nhận đầu vào tên rỗng, kể cả Text khoảng trắng. Fallback dựa trên sự có mặt của node được gán, không dựa trên cảm giác vùng đó “có dữ liệu hữu ích” hay không.

Một thiết kế dễ bảo trì giữ rõ ba chủ sở hữu: component giữ khung, trang giữ nội dung truyền vào, và trình duyệt thực hiện phân phối. Khi gặp lỗi, lần theo từng ranh giới: tên, direct child, danh sách node, fallback, rồi tới ngữ nghĩa và đường đi người dùng. Đừng lấy thành công của một mock hoặc một bảng JSON thay cho việc quan sát trình duyệt và công nghệ hỗ trợ.

## Tài liệu tham khảo

- [WHATWG HTML: The slot element](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element): định nghĩa phần tử, name và quan hệ giữa nội dung được gán với fallback.
- [WHATWG DOM: Slots, slottables và các thuật toán gán](https://dom.spec.whatwg.org/#shadow-tree-slots): tra tên, Text/Element, con trực tiếp, vị trí khớp đầu tiên và thuật toán flatten.
- [WHATWG HTML: assignedNodes](https://html.spec.whatwg.org/multipage/scripting.html#dom-slot-assignednodes): đối chiếu phép đọc thông thường với flatten; phần kế tiếp mô tả assignedElements.
- [CSSWG: CSS Shadow Module Level 1](https://drafts.csswg.org/css-shadow-1/#slotted-pseudo): phạm vi chọn nội dung được gán và quan hệ với kiểu; đây là Editor’s Draft đang phát triển.
- [W3C WAI: Headings](https://www.w3.org/WAI/tutorials/page-structure/headings/): thiết kế heading theo cấu trúc nội dung, không theo kích thước chữ.
- [MDN: slot](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/slot): tham chiếu cú pháp và ví dụ đi kèm chuẩn HTML.
- [MDN: slotchange](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/slotchange_event): tham khảo giới hạn của tín hiệu thay đổi phân phối, không coi nó là quan sát sâu mọi node con.
