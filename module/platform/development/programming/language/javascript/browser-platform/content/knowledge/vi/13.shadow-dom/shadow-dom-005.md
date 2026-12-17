# Phạm vi CSS với `:host` và `:host-context()` theo khả năng hỗ trợ

> **Trọng tâm bài học:** Chọn đúng phạm vi cho `:host` và `:host(...)`, rồi tách cấu hình trên host khỏi bảng màu truyền bằng token kế thừa. **Nguyên tắc cốt lõi:** Giữ nội dung, thao tác và bảng màu nền độc lập với `:host-context()`; một phép hỏi hỗ trợ không thay cho quan sát cascade, bàn phím và công nghệ hỗ trợ trong môi trường thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định khi nào đang chọn host, khi nào đang chọn phần tử bên trong shadow tree.
- Dùng `:host` và `:host(...)` để đặt mặc định và phản ánh cấu hình công khai.
- Tách việc selector không đi vào shadow tree khỏi việc giá trị có thể được kế thừa.
- Thiết kế bộ token CSS có fallback mà không vô tình chặn token từ trang.
- Đọc một kết quả cascade có nhiều tree context mà không chỉ so specificity.
- Nhận diện giới hạn của `:host-context()`, giữ giao diện nền không phụ thuộc nó và ghi đúng phạm vi kiểm thử.

## 1. Bối cảnh và kiến thức chuẩn bị

Một component không nên chỉ đẹp trên trang mẫu. Khi được đặt vào vùng nền tối, chuyển sang một bố cục khác hoặc dùng trên một trình duyệt khác, nó vẫn cần đọc được, thao tác được và có hợp đồng tùy biến rõ ràng. Shadow DOM giúp tách phạm vi selector, nhưng không tự trả lời component nên nhận màu, khoảng cách và trạng thái trình bày từ đâu.

Bài này thuộc phạm vi JavaScript trong trình duyệt: xây một custom element có shadow root, dùng CSS để mô tả diện mạo, rồi dùng một ít JavaScript thay đổi cấu hình và quan sát kết quả. Không cần framework, máy chủ, bộ đóng gói hay thư viện giao diện.

Bạn cần biết custom element cơ bản, `attachShadow()`, selector thuộc tính, custom property và sự kiện `change`. Nếu chưa quen cascade, chỉ cần giữ một nguyên tắc trong lúc làm lab: hai khai báo chỉ cạnh tranh trực tiếp khi chúng đang đặt cùng thuộc tính trên cùng phần tử; không thể lấy độ ưu tiên của một khai báo trên cha để so trực tiếp với khai báo trên con.

## 2. Phải biết stylesheet đang nhìn từ cây nào

Giả sử trang có host `study-style-card`, bên trong shadow root có một tiêu đề `.title`. Trang cũng có một tiêu đề `.title` của riêng nó. Hai bên dùng cùng một tên lớp không có nghĩa là cùng một selector sẽ chạm tới cả hai.

| Nơi đặt quy tắc | Selector minh họa | Đích dự định |
| --- | --- | --- |
| Stylesheet của trang | `study-style-card` | Host trong cây của trang |
| Stylesheet của trang | `.title` | Những phần tử lớp title trong cây mà stylesheet đó áp dụng, không tự đi sâu vào shadow root |
| Stylesheet của shadow root | `.title` | Tiêu đề nội bộ của component |
| Stylesheet của shadow root | `:host` | Host của chính shadow root đó |
| Stylesheet của shadow root | `:host([data-density="compact"])` | Host đó khi có cấu hình compact |

`:host` không chọn đối tượng `ShadowRoot`, cũng không đại diện cho mọi custom element trên trang. Nó là đường để stylesheet trong shadow tree đặt kiểu cho phần tử mang shadow root ấy. Đặt cùng quy tắc `:host` ở stylesheet trang không phải cách chọn các host từ bên ngoài. [MDN: `:host`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:host)

Ví dụ tối thiểu sau là CSS **bên trong** shadow root:

```css
:host {
  display: block;
  font: inherit;
  border: 2px solid currentColor;
}

.title {
  margin-block: 0 .5rem;
}

:host([data-density="compact"]) .title {
  margin-block-end: .25rem;
}
```

Quy tắc cuối không đi tìm `.title` ở mọi nơi. Trong thiết kế này, nó đặt điều kiện trên host rồi chọn tiêu đề nội bộ trong phạm vi stylesheet đang dùng. Còn `.title` ở trang vẫn do stylesheet trang quản lý.

Điều cần kiểm tra khi một selector không chạy không phải chỉ là “tên lớp có sai không?”. Hãy hỏi thêm: quy tắc được nạp vào document hay shadow root; node muốn chọn thuộc cây nào; selector đang dùng có phải đường công khai mà component hỗ trợ không?

## 3. Đặt điều kiện của host ở đúng chỗ

Dùng `:host(...)` khi lựa chọn trình bày nằm ngay trên host. Ví dụ trang công bố mật độ qua `data-density`, không yêu cầu component đoán vị trí của nó trong một cây tổ tiên dài.

```css
:host {
  padding: 1rem;
}

:host([data-density="compact"]) {
  padding: .65rem;
}

:host([data-tone="warm"]) .description {
  font-weight: 600;
}
```

Trong cú pháp dùng ở bài này, đối số là một compound selector: các điều kiện cùng áp lên một phần tử, không có combinator tổ tiên hoặc con cháu. Chẳng hạn `:host(.featured[data-density="compact"])` nói về chính host vừa có lớp featured vừa có thuộc tính compact. Không viết `:host(.workspace .featured)` để hỏi host có tổ tiên workspace hay không. [MDN: `:host()`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:host_function)

Bảng nhỏ dưới đây giúp tránh một lỗi đọc phổ biến:

| Viết trong shadow stylesheet | Ý định hoặc giới hạn |
| --- | --- |
| `:host` | Mặc định của host |
| `:host([hidden])` | Host đang mang thuộc tính hidden |
| `:host(.featured)` | Host có lớp featured |
| `.featured` | Phần tử nội bộ có lớp featured, không tự thay cho điều kiện trên host |
| `:host([data-tone="warm"]) .description` | Nội dung mô tả bên trong một host có tone warm |

Về specificity, `:host` đóng góp như một pseudo-class; dạng hàm còn cộng specificity của đối số. Tuy nhiên, đây chỉ là một tầng của cascade. Tăng độ dài selector không phải lời giải cho mọi xung đột giữa CSS trang và CSS component. Phần cascade ở dưới sẽ dùng chính host để tách vấn đề này khỏi chuyện chọn vào nội bộ.

Các thuộc tính trình bày trong lab là một API có chủ đích, không phải trạng thái nghiệp vụ bí mật. `data-density="compact"` chọn cách giãn cách; `data-tone="warm"` chọn một biến thể màu. Không dùng chúng như chứng cứ đã lưu dữ liệu hay đã được cấp quyền thực hiện thao tác nào đó.

## 4. Kế thừa là một kênh khác với selector

Không chọn được `.description` bên trong shadow root từ stylesheet trang không có nghĩa là mọi giá trị đều dừng ở host. Một số thuộc tính có cơ chế kế thừa; custom property không đăng ký bằng `@property` cũng thường được dùng như token kế thừa. Component có thể chủ động tiêu thụ chúng tại điểm cần dùng. [CSS Custom Properties Level 1](https://www.w3.org/TR/css-variables-1/)

Thiết kế dưới đây để trang sở hữu tên công khai `--study-card-bg` và `--study-card-fg`; component có màu nền dự phòng khi chưa được cấu hình:

```css
/* Trong stylesheet của vùng chứa ở trang */
.night {
  --study-card-bg: #14213d;
  --study-card-fg: #f8fafc;
}

/* Trong stylesheet của shadow root */
:host {
  background: var(--study-card-bg, #ffffff);
  color: var(--study-card-fg, #17233b);
}
```

Không cần `:host-context(.night)` để hai token này tới được host và được component dùng. Trang truyền giá trị; component không cần biết tên lớp night, chiều sâu tổ tiên hoặc trang đang dùng cơ chế nào để chọn bảng màu.

### 4.1. Đừng vô tình che token kế thừa

Nếu component tự gán một giá trị cho `--study-card-bg` ngay trên host, đó là khai báo trên chính phần tử, không còn là tình huống host chỉ kế thừa giá trị từ cha. Một khai báo ở cha không thắng khai báo tại con chỉ nhờ selector của cha dài hơn.

Do đó lab không đặt mặc định công khai theo kiểu `:host { --study-card-bg: white; }`. Nó đặt fallback tại nơi dùng và đặt các biến triển khai có tên khác. Cách đặt tên `--_surface`, `--_ink` chỉ là quy ước nội bộ của bài, không phải cơ chế khiến CSS trở nên không thể bị thay đổi.

### 4.2. Fallback của var không phải bộ kiểm tra mọi kiểu dữ liệu

Giá trị dự phòng trong `var(--study-card-bg, #ffffff)` không có nghĩa là mọi token sai đều trở về màu trắng. Chẳng hạn một chuỗi có thể hợp lệ với cú pháp custom property nhưng không dùng được cho thuộc tính màu sau khi thay thế. Khi đó phải xét quy tắc giá trị không hợp lệ tại computed-value time, không giả định fallback được thử như một danh sách màu ứng viên.

Trong lab, token do stylesheet hằng của bài cung cấp, không nhận chuỗi CSS từ người dùng. Khi mở API này cho nhiều nhóm phát triển, hãy ghi rõ kiểu giá trị được chấp nhận, giá trị thiếu, biến thể và trách nhiệm kiểm tra tương phản. Nếu cần token có kiểu với `@property`, đó là một hợp đồng bổ sung cần kiểm tra tương thích riêng, không phải thứ tự nhiên có sẵn chỉ vì tên bắt đầu bằng hai dấu gạch.

### 4.3. Token và biến thể cục bộ có thứ tự ưu tiên thiết kế

Một vùng có thể truyền nền tối, nhưng một thẻ được chọn tone warm vẫn phải có cặp nền/chữ dễ đọc. Lab cho biến thể warm ghi vào biến triển khai `--_surface`, `--_ink`, `--_edge`; nó không sửa token ở vùng cha. Hai thẻ vì vậy có thể dùng hai biến thể mà không làm thay đổi cấu hình lẫn nhau.

Đây là lựa chọn của API mẫu: warm là lựa chọn cục bộ rõ ràng. Không phải mọi component trên thế giới đều phải áp dụng cùng chính sách. Điều bắt buộc là người sử dụng đọc được hợp đồng thay vì phải dò xem selector nào tình cờ được nạp sau.

## 5. Đọc cascade của host mà không chỉ đếm specificity

Host nằm trong cây ngoài và đồng thời là đích mà shadow stylesheet có thể đặt kiểu. Khi các khai báo cùng origin và cùng mức importance từ hai encapsulation context cạnh tranh, quy tắc context phải được xét trước khi đi đến specificity: khai báo thường từ context ngoài được ưu tiên; với khai báo important, chiều ưu tiên context đảo lại. Đây không phải tuyên bố rằng “CSS ngoài luôn thắng mọi thứ”, vì cascade còn xét origin, importance và các bước khác. [CSS Cascade Level 6: cascade sorting order](https://drafts.csswg.org/css-cascade-6/#cascade-sort)

Lab cố ý đặt `border-radius` mặc định của host ở shadow stylesheet và một `border-radius` khác cho `#card-a` ở stylesheet trang. Người học có thể xem computed style của **host A**, không lấy style tiêu đề bên trong để so. Không có animation, transition, inline style hoặc important trong thí nghiệm này.

Ba câu hỏi nên tách riêng:

1. **Selector có chọn cùng phần tử không?** Quy tắc trên host không cạnh tranh với một khai báo riêng trên button ở shadow tree chỉ vì hai bên đều nói về màu.
2. **Giá trị đến từ khai báo hay kế thừa?** Một màu được khai báo trực tiếp trên button khác với màu nó nhận từ host.
3. **Các khai báo thuộc bối cảnh nào?** Nếu khác encapsulation context, chỉ cộng specificity có thể cho cách giải thích sai.

Không rải `!important` để “niêm phong” component. Điều đó làm người tích hợp khó điều chỉnh và có thể cản những nhu cầu hiển thị hợp lệ. Trước hết hãy giới hạn API tùy biến, chọn mặc định rõ ràng và dùng DevTools xác định chính xác khai báo đang thắng.

Ví dụ thường gặp khác là `display: block` trên host. Nó tạo hộp dễ bố trí, nhưng bạn cũng phải quan tâm `[hidden]`. Lab có quy tắc `:host([hidden]) { display: none; }`, và trang không có quy tắc ngoài ép host ẩn thành block. Nếu ứng dụng tích hợp thêm quy tắc display khác, phải kiểm tra lại trạng thái ẩn; một dòng CSS không bảo đảm mọi stylesheet khác sẽ giữ nguyên ý định đó.

## 6. `:host-context()` phải được đặt trong khung tương thích

`:host-context(...)` được biết đến như cách cho quy tắc trong shadow root xét host hoặc chuỗi tổ tiên bao gồm shadow boundary để quyết định có khớp hay không. Đích được chọn vẫn là host; nó không biến selector thành công cụ tùy ý định kiểu phần tử cha. Bản CSS Shadow Editor’s Draft đọc khi biên soạn vẫn có mô tả thuật toán này. Đây là bản đang phát triển, không phải bằng chứng mọi trình duyệt thực thi. [CSS Shadow Module Level 1](https://drafts.csswg.org/css-shadow-1/#host-selector)

### 6.1. Tình trạng đối chiếu ngày 17/12/2026

Dữ liệu Browser Compatibility Data của MDN đánh dấu `:host-context()` là deprecated; bản dữ liệu được đối chiếu ghi có hỗ trợ ở Chrome và các mục phản chiếu tương ứng, còn Firefox và Safari ghi chưa hỗ trợ. Vì vậy bài không chọn nó làm đường mặc định cho một component mới phải chạy đa trình duyệt. Đây là thông tin tương thích được tra cứu, không phải kết quả chạy lab trên các trình duyệt đó. [BCD: host-context](https://github.com/mdn/browser-compat-data/blob/main/css/selectors/host-context.json)

Có một khác biệt nguồn đáng ghi rõ: trang tham chiếu MDN mô tả tính năng đã bị loại khỏi đặc tả, trong khi bản CSS Shadow Editor’s Draft truy cập trong lần đối chiếu vẫn còn phần mô tả. Bài không suy ra một mốc loại bỏ thống nhất hoặc tuyên bố mọi engine đã gỡ tính năng. Kết luận thực dụng ở đây hẹp hơn: MDN/BCD đánh dấu không nên dùng mới, độ phủ không đồng đều, nên giao diện nền không được phụ thuộc nó. [MDN: `:host-context()`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:host-context)

Khi tiếp quản mã cũ, kiểm tra lại nguồn và các bản trình duyệt mục tiêu tại thời điểm sửa. Một dòng “Chrome có hỗ trợ” không cho biết WebView trên thiết bị cụ thể đang ở bản nào; một phép phát hiện thành công cũng không thay cho kiểm tra giao diện thực.

### 6.2. Tách nhánh tùy chọn khỏi nền hoạt động

Lab chỉ giữ `:host-context()` trong một nhánh minh họa có thể tắt. Nhánh này vẽ đường viền nét đứt khi thẻ nằm dưới vùng night; nó không đặt màu chữ, che nội dung hay cung cấp chức năng bắt buộc.

```css
/* Đặt riêng trong shadow stylesheet; nền thẻ đã hoạt động ở phía trên. */
@supports selector(:host-context(.night)) {
  :host([data-context-demo]):host-context(.night) {
    outline: 3px dashed currentColor;
    outline-offset: .3rem;
  }
}
```

`@supports selector(...)` là phép hỏi trình xử lý về khả năng hỗ trợ selector được đưa vào, không hỏi hiện tại selector có đang khớp phần tử nào. Cần phân biệt “có khả năng dùng” với “thẻ A đang ở vùng night và đã bật minh họa”. [CSS Conditional Rules Level 4](https://drafts.csswg.org/css-conditional-4/#at-supports-ext)

Một lỗi làm fallback hỏng là ghép selector chưa được hỗ trợ vào cùng danh sách selector nền thông thường, rồi mong trình duyệt luôn chỉ bỏ riêng nhánh lạ. Đừng dựa vào điều đó. Ở đây quy tắc nhạy tương thích nằm riêng trong khối supports; các quy tắc `:host`, token và nút đã được khai báo độc lập.

Không dùng phép dò để suy ra danh tính người dùng, loại thiết bị hoặc sự đồng ý của họ. Trang mẫu chỉ hiển thị kết quả kiểm tra tại chỗ, không gửi hoặc lưu phép dò đi đâu.

### Luồng chọn đường tùy biến

```mermaid
flowchart TD
  A["Cần thay diện mạo component"] --> B{"Đích là host hay nội dung nội bộ?"}
  B -->|"Host"| C{"Cấu hình hữu hạn nằm ngay trên host?"}
  C -->|"Có"| D["Dùng thuộc tính công khai và host có điều kiện"]
  C -->|"Không, là bảng màu của vùng"| E["Trang truyền token kế thừa"]
  B -->|"Nội bộ"| F["Shadow stylesheet tiêu thụ token hoặc cấu hình"]
  D --> G["Giữ đường nền không phụ thuộc host-context"]
  E --> F
  F --> G
  G --> H{"Đang tiếp quản nhánh host-context cũ?"}
  H -->|"Không"| I["Kiểm tra trạng thái và màu hiệu lực"]
  H -->|"Có"| J["Đối chiếu nguồn và trình duyệt mục tiêu"]
  J --> K["Tách decoration tùy chọn khỏi quy tắc nền"]
  K --> L{"Nhánh tùy chọn được hỗ trợ và đang khớp?"}
  L -->|"Có"| M["Chỉ thêm decoration"]
  L -->|"Không"| I
  M --> I
  I --> N["Kiểm tra nhìn thấy, bàn phím và AT riêng"]
```

Luồng này phân biệt quyết định API với kết quả engine. Nhánh `supports` thất bại không được quay lại dựng một bộ dò tổ tiên bằng JavaScript; nền vẫn nhận cấu hình đã công bố.

## 7. Ví dụ hoàn chỉnh: hai thẻ nhận cấu hình theo hai đường độc lập

### 7.1. Bối cảnh và hợp đồng

Một trang học ngoại tuyến có hai thẻ A và B. Thẻ có tiêu đề, mô tả, trạng thái lưu trong bộ nhớ và một nút HTML gốc. Vùng thứ nhất có thể bật bảng màu night bằng các token kế thừa. Vùng thứ hai không cung cấp token. Người học có thể chuyển A giữa hai vùng mà không tạo lại instance.

Dữ kiện của bài:

- A có tiêu đề DOM cơ bản, B có tiêu đề Sự kiện.
- Chỉ cấu hình mật độ và tone của A được điều khiển từ bảng chọn; B luôn compact và theo token vùng.
- Hai thẻ lưu trạng thái riêng bằng sự có mặt của thuộc tính `saved`; dữ liệu không ra khỏi trang và mất khi tải lại.
- `--study-card-bg`, `--study-card-fg`, `--study-card-border` là token công khai; biến thể warm có ba token warm riêng, có fallback tại component.
- Giao diện chính dùng `:host`, `:host(...)` và custom property, không cần `:host-context()`.
- Minh họa context chỉ thêm outline khi cả tính năng được hỗ trợ, lựa chọn được bật và host ở đúng bối cảnh.
- CSS `.title` của trang không tự chọn tiêu đề cùng lớp trong shadow tree.

Lưu toàn bộ đoạn sau thành một tệp HTML mới và mở trong trình duyệt có Custom Elements cùng Shadow DOM. Không nhúng vào document đang có sẵn định nghĩa cùng tên. Nếu cần chạy lại, tải lại trang. JavaScript không tải script khác, không dùng Fetch, không gửi form và không ghi storage.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phạm vi CSS của thẻ bài học</title>
  <style>
    body {
      margin: 0 auto;
      max-width: 70rem;
      padding: 1.25rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #17233b;
      background: #f4f7fc;
    }
    .controls {
      display: grid;
      gap: .75rem;
      padding: 1rem;
      border: 1px solid #62718a;
    }
    .controls label { display: block; }
    .controls select, .controls button { font: inherit; }
    .controls button { padding: .45rem .75rem; }
    .controls :focus-visible { outline: 3px solid #1649af; }
    .regions {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));
      gap: 1rem;
      margin-block: 1.5rem;
    }
    .region {
      min-inline-size: 0;
      padding: 1rem;
      border: 1px solid #62718a;
      border-radius: .5rem;
    }
    .region h2 { margin-block-start: 0; }
    .cards { display: grid; gap: 1rem; }
    .night {
      --study-card-bg: #14213d;
      --study-card-fg: #f8fafc;
      --study-card-border: #b6c6e5;
    }
    .title { color: #9b1c1c; }
    #card-a { border-radius: 1.25rem; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: 1rem;
      border: 1px solid #62718a;
      background: #ffffff;
    }
  </style>
</head>
<body>
<main id="lab">
  <h1>Thẻ bài học có hợp đồng CSS</h1>
  <p class="title">Dòng này dùng lớp title của trang, không phải tiêu đề nội bộ.</p>
  <p>Trạng thái chỉ ở bộ nhớ của trang. Tải lại sẽ trở về ban đầu.</p>

  <fieldset class="controls">
    <legend>Cấu hình và quan sát</legend>
    <label><input id="night" type="checkbox"> Bật token night ở vùng thứ nhất</label>
    <label for="density">Mật độ riêng của thẻ A</label>
    <select id="density">
      <option value="comfortable">Thoáng</option>
      <option value="compact">Gọn</option>
    </select>
    <label for="tone">Tone riêng của thẻ A</label>
    <select id="tone">
      <option value="inherit">Theo token của vùng</option>
      <option value="warm">Warm cục bộ</option>
    </select>
    <label><input id="context-demo" type="checkbox"> Bật minh họa host-context tùy hỗ trợ</label>
    <label><input id="hide-a" type="checkbox"> Ẩn thẻ A</label>
    <button id="move-a" type="button">Chuyển A sang vùng còn lại</button>
    <button id="inspect" type="button">Đọc lại computed style của A</button>
  </fieldset>

  <div class="regions">
    <section id="themed" class="region" aria-labelledby="themed-title">
      <h2 id="themed-title">Vùng thứ nhất: có công tắc token</h2>
      <div class="cards">
        <div id="home-a">
          <study-style-card id="card-a" lesson-title="DOM cơ bản">
            DOM cơ bản: nội dung dự phòng nếu component chưa được nâng cấp.
          </study-style-card>
        </div>
        <study-style-card id="card-b" lesson-title="Sự kiện" data-density="compact">
          Sự kiện: nội dung dự phòng nếu component chưa được nâng cấp.
        </study-style-card>
      </div>
    </section>
    <section class="region" aria-labelledby="plain-title">
      <h2 id="plain-title">Vùng thứ hai: không cung cấp token</h2>
      <p>Thẻ A chuyển tới đây sẽ dùng fallback nếu không chọn warm.</p>
      <div id="away-a"></div>
    </section>
  </div>

  <p id="status" role="status">Chưa có thao tác.</p>
  <h2>Quan sát ở host A</h2>
  <pre id="report">JavaScript chưa khởi tạo.</pre>
</main>
<script>
  "use strict";

  class StudyStyleCard extends HTMLElement {
    static observedAttributes = ["lesson-title", "saved"];
    #title;
    #button;
    #summary;

    constructor() {
      super();
      const root = this.attachShadow({ mode: "open" });
      // Chuỗi cấu trúc/CSS hằng; không chèn giá trị người dùng vào innerHTML.
      root.innerHTML = `
        <style>
          :host {
            --_surface: var(--study-card-bg, #ffffff);
            --_ink: var(--study-card-fg, #17233b);
            --_edge: var(--study-card-border, #526581);
            display: block;
            box-sizing: border-box;
            padding: 1rem;
            border: 2px solid var(--_edge);
            border-radius: .75rem;
            background: var(--_surface);
            color: var(--_ink);
            font: inherit;
          }
          :host([data-density="compact"]) { padding: .65rem; }
          :host([data-tone="warm"]) {
            --_surface: var(--study-card-warm-bg, #fff3dc);
            --_ink: var(--study-card-warm-fg, #4b2800);
            --_edge: var(--study-card-warm-border, #805314);
          }
          :host([hidden]) { display: none; }
          .title {
            margin: 0 0 .5rem;
            color: inherit;
            font-size: 1.15rem;
          }
          .description { margin: 0 0 .75rem; }
          :host([data-density="compact"]) .description {
            margin-block-end: .4rem;
          }
          button {
            padding: .45rem .75rem;
            border: 2px solid currentColor;
            border-radius: .35rem;
            background: transparent;
            color: inherit;
            font: inherit;
          }
          button:focus-visible {
            outline: 3px solid currentColor;
            outline-offset: .2rem;
          }
          .summary { margin: .65rem 0 0; }
          @supports selector(:host-context(.night)) {
            :host([data-context-demo]):host-context(.night) {
              outline: 3px dashed currentColor;
              outline-offset: .3rem;
            }
          }
        </style>
        <h3 class="title"></h3>
        <p class="description">Ghi chú học tập của riêng thẻ này.</p>
        <button type="button" aria-pressed="false">Lưu bài</button>
        <p class="summary"></p>
      `;
      this.#title = root.querySelector(".title");
      this.#button = root.querySelector("button");
      this.#summary = root.querySelector(".summary");
      this.#button.addEventListener("click", () => {
        this.toggleAttribute("saved");
        this.dispatchEvent(new CustomEvent("study-saved-change", {
          bubbles: true,
          composed: true,
          detail: Object.freeze({
            title: this.#title.textContent,
            saved: this.hasAttribute("saved")
          })
        }));
      });
    }

    connectedCallback() {
      this.#render();
    }

    attributeChangedCallback() {
      this.#render();
    }

    #render() {
      const title = this.getAttribute("lesson-title")?.trim() || "Bài chưa đặt tên";
      const saved = this.hasAttribute("saved");
      this.#title.textContent = title;
      this.#button.textContent = "Lưu bài";
      this.#button.setAttribute("aria-label", `Lưu ${title}`);
      this.#button.setAttribute("aria-pressed", String(saved));
      this.#summary.textContent = saved ? "Đang lưu trong bộ nhớ trang." : "Chưa lưu.";
    }
  }

  function selectorSupport(selector) {
    if (typeof CSS === "undefined" || typeof CSS.supports !== "function") {
      return "không có API để hỏi";
    }
    try {
      return String(CSS.supports(`selector(${selector})`));
    } catch {
      return "không kiểm tra được";
    }
  }

  function main() {
    const lab = document.querySelector("#lab");
    const themed = document.querySelector("#themed");
    const home = document.querySelector("#home-a");
    const away = document.querySelector("#away-a");
    const a = document.querySelector("#card-a");
    const b = document.querySelector("#card-b");
    const night = document.querySelector("#night");
    const density = document.querySelector("#density");
    const tone = document.querySelector("#tone");
    const contextDemo = document.querySelector("#context-demo");
    const hideA = document.querySelector("#hide-a");
    const report = document.querySelector("#report");
    const status = document.querySelector("#status");

    if (!("customElements" in window) || !Element.prototype.attachShadow) {
      status.textContent = "Môi trường này thiếu API cần cho lab; giữ nội dung dự phòng.";
      return;
    }
    customElements.define("study-style-card", StudyStyleCard);

    function inspect(reason) {
      const style = getComputedStyle(a);
      report.textContent = [
        `Lý do đọc: ${reason}`,
        `A ở: ${a.parentElement === home ? "vùng thứ nhất" : "vùng thứ hai"}`,
        `Token night của vùng thứ nhất: ${night.checked}`,
        `A density: ${a.getAttribute("data-density")}`,
        `A tone: ${a.getAttribute("data-tone")}`,
        `A hidden: ${a.hidden}`,
        `A saved: ${a.hasAttribute("saved")}`,
        `B saved: ${b.hasAttribute("saved")}`,
        `supports :host = ${selectorSupport(":host")}`,
        `supports :host-context = ${selectorSupport(":host-context(.night)")}`,
        `A display: ${style.display}`,
        `A background-color: ${style.backgroundColor}`,
        `A color: ${style.color}`,
        `A padding-top: ${style.paddingTop}`,
        `A border-radius: ${style.borderTopLeftRadius}`,
        `A outline-style: ${style.outlineStyle}`,
        "Computed style không tự chứng minh hiển thị, tương phản hay hỗ trợ AT."
      ].join("\n");
      status.textContent = reason;
    }

    function apply() {
      themed.classList.toggle("night", night.checked);
      a.setAttribute("data-density", density.value);
      a.setAttribute("data-tone", tone.value);
      a.hidden = hideA.checked;
      for (const card of [a, b]) {
        card.toggleAttribute("data-context-demo", contextDemo.checked);
      }
      inspect("Đã áp dụng cấu hình hiển thị.");
    }

    for (const control of [night, density, tone, contextDemo, hideA]) {
      control.addEventListener("change", apply);
    }
    document.querySelector("#move-a").addEventListener("click", () => {
      const target = a.parentElement === home ? away : home;
      target.append(a);
      inspect("Đã chuyển cùng instance A sang vùng còn lại.");
    });
    document.querySelector("#inspect").addEventListener("click", () => {
      inspect("Đã đọc lại computed style của A.");
    });
    lab.addEventListener("study-saved-change", event => {
      if (!(event.target instanceof StudyStyleCard)) return;
      inspect("Một thẻ vừa thay đổi trạng thái lưu trong bộ nhớ trang.");
    });
    apply();
  }

  main();
</script>
</body>
</html>
```

### 7.2. Vì sao cấu trúc như vậy?

**Quyết định thứ nhất: truyền bảng màu qua token, không dò tổ tiên trong component.** Công tắc chỉ thay lớp ở vùng themed; component không đăng ký một observer để tìm class night. Nếu A chuyển vùng và không mang tone warm, màu hiệu lực được CSS tính lại theo môi trường mới. B không bị chuyển, nên vẫn ở môi trường của nó.

**Quyết định thứ hai: đặt biến thể cục bộ ngay trên host.** Mật độ và tone là cấu hình mà trang có thể đọc, sửa và kiểm thử bằng thuộc tính. Component không cần biết một trang khác đặt thẻ trong section, dialog hay một shell khác. Trong lab, thay các thuộc tính này chỉ thay CSS; tiêu đề và trạng thái lưu không bị dựng lại.

**Quyết định thứ ba: giữ nhánh nhạy tương thích hoàn toàn trang trí.** Tắt hoặc bỏ toàn bộ khối supports không làm mất chữ, nút, trạng thái hay bảng màu. Đây là bài tập đọc mã có điều kiện và chuẩn bị di chuyển khỏi phụ thuộc cũ, không phải lời khuyên thêm host-context vào dự án mới.

**Quyết định thứ tư: mỗi instance tự giữ nút nội bộ.** Listener được gắn một lần vào button được tạo trong constructor, không gắn lại vào document mỗi lần connected. Reparent cùng host không thay button hoặc thuộc tính saved. Lab không có timer, observer hay tác vụ mạng cần hủy khi ngắt kết nối. Đây là ranh giới cụ thể của mẫu nhỏ này, không phải quy tắc rằng mọi custom element đều không cần disconnectedCallback. [WHATWG: yêu cầu constructor và reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

### 7.3. Những nhánh biên cố ý có kết quả rõ ràng

| Tình huống | Kết quả thiết kế cần đối chiếu |
| --- | --- |
| Trình duyệt không hỗ trợ host-context | Nhánh outline không hoạt động; giao diện nền vẫn dùng được |
| API CSS.supports không có hoặc phép hỏi lỗi | Báo không kiểm tra được; không dựng tên trình duyệt từ kết quả |
| A ra khỏi vùng night, tone theo vùng | A dùng fallback; B vẫn theo token vùng thứ nhất |
| A ra khỏi vùng night, tone warm | A giữ biến thể warm do cấu hình cục bộ |
| Chuyển A nhiều lần sau khi đã lưu | Thuộc tính saved và cùng instance được giữ; không tạo listener mới trong connectedCallback |
| Bấm ẩn A | Host có hidden, không phải nút chỉ đổi màu hoặc một trạng thái ARIA giả |
| Bỏ thuộc tính lesson-title | Component dùng tên dự phòng, không chèn chuỗi rỗng vào tên nút |
| Dữ liệu tiêu đề chứa dấu tiếng Việt | Dùng textContent và thuộc tính tên, không diễn giải tiêu đề thành markup |

Nếu trang mẫu không nâng cấp được custom element, nội dung light DOM dự phòng vẫn cho biết đó là bài nào. Nó không hứa có nút lưu hoặc giao diện shadow tương đương khi thiếu API; dòng trạng thái báo phần chưa thực hiện.

## 8. Hành trình quan sát có thể lặp lại

Đầu tiên tải mới trang, không sửa CSS và chưa bật context. Quan sát dự kiến dưới đây là tiêu chí của bài tập, **không phải biên bản một lượt chạy sẵn**:

1. Cả A và B có nội dung, nút Lưu và dòng Chưa lưu. Tiêu đề nội bộ không tự nhận màu đỏ từ `.title` ở stylesheet trang.
2. Bật night. A theo token và B theo token đều đổi sang bộ nền/chữ được vùng cung cấp. Dòng chữ của section ngoài không tự đổi thành màu của token vì section không tiêu thụ các token đó cho chính nó.
3. Chọn warm cho A. A dùng cặp màu warm; B tiếp tục theo vùng. Điều này chứng minh hai kênh cấu hình trong hợp đồng, không phải chứng minh hỗ trợ host-context.
4. Đổi density A thành compact. Khoảng đệm host A và khoảng cách mô tả thay đổi; B vốn compact giữ nguyên.
5. Bấm Lưu tại A. B vẫn Chưa lưu. Di chuyển A sang vùng thứ hai rồi đọc lại chẩn đoán. Trạng thái lưu của A không mất; tone warm cũng không bị xóa.
6. Đưa tone A về theo vùng khi A ở vùng thứ hai. A dùng fallback; vùng thứ nhất vẫn có token cho B.
7. Bật minh họa context và đưa A trở lại vùng night. Chỉ mong outline tùy chọn khi phép hỏi hỗ trợ và hành vi thực của trình duyệt đều phù hợp. Không có outline trên engine không hỗ trợ không phải thất bại của đường nền.
8. Tắt night. Outline theo night phải thôi khớp khi không còn điều kiện; cặp màu chính vẫn được chọn độc lập.
9. Tích ẩn A rồi bỏ tích bằng bàn phím. A không được trở thành một vùng ẩn nhưng còn nút đi Tab vào được. Kiểm tra này cần đường bàn phím thực trong trình duyệt.
10. Đọc border-radius của host A bằng DevTools và báo cáo. Trong các điều kiện đơn giản của lab, khai báo trang cho `#card-a` thay mặc định shadow. Sau đó xóa tạm quy tắc trang trên bản sao để so sánh, không sửa component nhằm “thắng” trang.

Đừng dùng việc giá trị trong pre thay đổi làm bằng chứng selector màu đã chạy đúng. Ví dụ checkbox night có thể đã được đọc đúng nhưng stylesheet bị thiếu. Bằng chứng cần có cả trạng thái đầu vào, computed style tại đích và kết quả hiển thị tương ứng.

Nếu muốn đối chiếu nội bộ, root của demo là open để có thể xem trong DevTools. Đó là quyết định phục vụ học tập, không phải điều kiện để selector CSS hoạt động: mode open/closed không phải công tắc bật tắt cơ chế styling của shadow tree. Không dùng closed để hứa rằng bên ngoài không thể tác động tới tất cả diện mạo.

## 9. Kiểm thử theo đúng lớp bằng chứng

### 9.1. Kiểm tra mã và điều khiển của ứng dụng

Có thể kiểm tra script parse, đọc giá trị checkbox, nhánh chuyển mount point, tên sự kiện, trạng thái saved của từng instance và cách dựng báo cáo. Một mock có thể cung cấp getComputedStyle giả để kiểm tra hàm inspect gọi đúng đích, nhưng các giá trị đó không trở thành chứng cứ cascade hay layout.

Nếu mock `CSS.supports` trả false, điều duy nhất kiểm tra được là ứng dụng trình bày kết quả false và không có nhánh JavaScript bắt buộc dựa vào true. Quy tắc trong style vẫn cần CSS engine thực để đánh giá. Không tự viết một hàm thay thế selector matching rồi gọi kết quả là “đã kiểm chứng trình duyệt”.

### 9.2. Kiểm tra trong trình duyệt thực

Khi chạy, ghi ít nhất tên và bản trình duyệt, hệ điều hành, mức zoom, kích thước vùng xem, trạng thái bảng chọn và nơi A đang nằm. Với từng ca, lưu giá trị đọc được và một quan sát nhìn thấy, không chỉ ảnh chụp bảng hỗ trợ.

| Ca | Thiết lập | Điều cần quan sát |
| --- | --- | --- |
| Nền tối thiểu | night tắt, tone theo vùng, context tắt | Cả hai thẻ đọc được, không thiếu nút |
| Token kế thừa | night bật | Màu hiệu lực của thẻ nhận token, không cần context |
| Biến thể cục bộ | night bật, A warm | Warm không làm B đổi cấu hình |
| Thiếu token | A ở vùng thứ hai, tone theo vùng | Fallback có hiệu lực |
| Context không hỗ trợ | Engine hoặc môi trường mục tiêu tương ứng | Không có lỗi nền do selector tùy chọn |
| Context có hỗ trợ | night và context cùng bật | Chỉ decoration theo điều kiện, không thêm chức năng |
| Reparent | Lưu A rồi chuyển đi/về | Cùng instance và dữ liệu trong bộ nhớ |
| Cascade host | Quy tắc border-radius ngoài còn/bị bỏ | Đích đo là host A, giải thích theo context |
| Ẩn/hiện | Thay hidden bằng checkbox | Không có hộp hay điểm Tab lạc trong vùng ẩn |
| Zoom và chiều rộng hẹp | Zoom lớn, cửa sổ hẹp | Nhãn/nút không mất, báo cáo không ép tràn ngang |
| Theme tùy chỉnh | Đổi token trên bản sao | Kiểm tra cặp chữ/nền và viền, không chỉ nền |
| Quy tắc xung đột | Bản sao có khai báo display ngoài | Nhận ra vì sao hidden không còn đúng, sửa hợp đồng tích hợp |

### 9.3. Bàn phím, tương phản và công nghệ hỗ trợ

Các nút vẫn là button gốc, nhãn tùy chọn là label/select hoặc label/checkbox. Nút lưu dùng tên ổn định trong lúc aria-pressed thay đổi; dòng tóm tắt cho biết trạng thái bằng chữ. Styling không thay thế cơ chế tương tác. Đi Tab qua các điều khiển, bấm Space/Enter ở đúng điều khiển và kiểm tra focus còn nhận biết được trong cả tone mặc định, night và warm.

Outline tùy chọn của host không phải viền focus của button. Tắt hoàn toàn nhánh context không được làm biến mất dấu focus bên trong. Màu chữ đúng tên trong computed style cũng không chứng minh đã đạt tương phản: cần đo trên cặp màu thực tế, xét các trạng thái và nền kề liên quan. [WAI: Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)

Với trình đọc màn hình, đối chiếu tên/trạng thái của nút lưu và thông báo ở status của trang. Đây là kế hoạch kiểm tra riêng, không được suy từ việc aria-pressed đã có chuỗi true trong DOM. Báo rõ tổ hợp trình duyệt/công nghệ hỗ trợ và kết quả thực đã quan sát; một tổ hợp thành công không bảo đảm mọi tổ hợp khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần tìm | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Viết host tag trong shadow stylesheet rồi mong chọn host | Nhầm vị trí host với phần tử nội bộ | Dùng :host hoặc :host với điều kiện công khai |
| Đặt :host trong stylesheet trang | Nhầm context của selector | Từ trang dùng tên phần tử, lớp hoặc thuộc tính của host |
| Tiêu đề nội bộ không nhận quy tắc .title của trang | Selector không đi vào shadow tree như descendant thông thường | Đặt CSS nội bộ hoặc dùng API tùy biến được công bố |
| Gọi mọi ảnh hưởng từ ngoài là rò rỉ CSS | Trộn selector với kế thừa và token | Ghi rõ giá trị nào nhận từ host, giá trị nào khai báo trực tiếp |
| Token của vùng không đổi nền thẻ | Component khai báo token công khai ngay trên host, hoặc không tiêu thụ token | Kiểm tra giá trị trên host và đặt fallback tại chỗ dùng |
| Tưởng var fallback sẽ sửa mọi giá trị sai kiểu | Nhầm token stream với giá trị hợp lệ của thuộc tính cuối | Quy định miền giá trị, kiểm tra computed style và tình huống sai |
| Nền tối mà chữ vẫn tối | Chỉ truyền một nửa hợp đồng màu | Cấu hình và kiểm thử cả nền, chữ, viền, focus |
| Chỉ nhìn specificity để kết luận host rule thắng | Bỏ qua origin/importance/context | Xem đầy đủ cascade và cùng đích được đo |
| Host hidden vẫn hiện | Một khai báo display khác thắng quy tắc ẩn | Tìm khai báo thắng và sửa hợp đồng, không chỉ đổi aria-hidden |
| Giao diện hỏng trên engine thiếu host-context | Lấy selector tùy chọn làm đường duy nhất | Chuyển bảng màu sang token hoặc cấu hình host tường minh |
| supports true nhưng không thấy outline | Có hỗ trợ không đồng nghĩa điều kiện đang khớp | Đối chiếu công tắc, tổ tiên và computed style hiện tại |
| Chuyển thẻ xong trạng thái lưu mất | Tạo instance mới thay vì chuyển node cũ | Giữ cùng host khi mục tiêu là reparent cùng instance |

Khi chẩn đoán, thay một biến mỗi lần. Nếu vừa đổi token, đổi tone, thêm important và di chuyển host, một ảnh chụp cuối khó chỉ ra nguyên nhân. Lab có nút đọc lại để tách thao tác thay đổi khỏi thao tác quan sát; hãy ghi cả hai vào báo cáo lỗi.

## Bài thực hành

Làm trên bản sao của trang ngoại tuyến, không sửa dữ liệu hoặc stylesheet của ứng dụng đang dùng. Những kết quả dưới đây là đầu ra cần tự đối chiếu, không phải giấy chứng nhận tương thích sẵn.

### Bài 1 — Đọc đúng đích và nguồn giá trị

Giữ A ở vùng thứ nhất, bật night, tone A theo vùng và context tắt. Liệt kê ba quy tắc hoặc nguồn giá trị liên quan đến màu host A, màu tiêu đề nội bộ và màu dòng `.title` của trang. Nêu vì sao cùng tên lớp title không làm hai dòng chữ nhận cùng quy tắc.

Tự đối chiếu: bài làm phải phân biệt selector ở document với selector ở shadow root, và phải nhắc đến giá trị nội bộ nhận từ host thay vì nói trang đã chọn xuyên vào `.title`.

### Bài 2 — Thêm bảng màu ở một vùng mới

Tạo vùng thứ ba có ba token công khai nền/chữ/viền khác, rồi thêm một nút chuyển A tới vùng này. Không sửa class component và không thêm host-context. Giữ tone A theo vùng khi so sánh.

Đầu ra cần có: cùng A đổi diện mạo theo token vùng mới; trạng thái lưu không đổi; B không di chuyển. Tự giải thích vì sao thêm vùng không đòi component biết tên lớp mới. Ghi cặp màu được chọn và cách bạn kiểm tra khả năng đọc, không chỉ ghi “màu đẹp”.

### Bài 3 — Tìm nguyên nhân token bị che

Trên bản sao, thêm tạm một khai báo mặc định cho token công khai ngay trên `:host`. So sánh giá trị token trên cha và trên host khi night bật. Sau đó bỏ khai báo thử và quay lại fallback tại nơi sử dụng.

Đầu ra cần có: giải thích được khác nhau giữa inherited value và specified value trên host. Không được kết luận rằng phải tăng specificity của `.night` tới khi thắng; hai khai báo ở hai phần tử khác nhau không phải cuộc thi specificity trực tiếp.

### Bài 4 — Loại bỏ phụ thuộc context mà vẫn giữ ý nghĩa

Giả sử một component cũ chỉ đổi diện mạo khi host-context nhận ra `.night`. Thiết kế bản sửa dùng token cho bộ màu và, nếu thật sự cần một trạng thái hữu hạn khác, dùng thuộc tính host được trang đồng bộ tường minh.

Nộp bảng trước/sau gồm đường dữ liệu, nơi sở hữu lựa chọn và điều xảy ra khi engine không hỗ trợ selector cũ. Đầu ra của bài không cần giữ outline minh họa. Phải giữ nội dung và chức năng ở nền, và không xây một bộ dò tổ tiên bằng JavaScript chỉ để tái tạo mọi phụ thuộc ngầm của mã cũ.

### Bài 5 — Viết báo cáo có giới hạn chứng cứ

Chọn ba ca: token night, hidden và nhánh context. Với mỗi ca, ghi đầu vào, kết quả mong đợi, môi trường, phần thực sự đã chạy, phần chưa chạy và một dữ kiện quan sát cụ thể.

Một báo cáo chỉ có script parse hoặc mock không được ghi “CSS đa trình duyệt PASS”. Nếu không có trình đọc màn hình, ghi phần đó chưa thử; nếu chưa chạy engine thiếu selector, không mượn hàng dữ liệu BCD để giả làm một lượt chạy của bạn. Kết quả tra cứu nguồn và kết quả thực nghiệm là hai loại bằng chứng đều hữu ích nhưng không thay thế nhau.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Đích | Đường giá trị trong cấu hình đã cho | Điều cần đọc |
| --- | --- | --- |
| Host A | `.night` cung cấp token ở vùng; `:host` đặt nền/chữ qua biến triển khai và `var` | Token hiệu lực và màu cuối trên A |
| Tiêu đề shadow của A | `.title { color: inherit; }` trong shadow stylesheet nhận màu host | Đúng h3 trong root |
| Dòng title của trang | `.title { color: #9b1c1c; }` trong document stylesheet | Node p của trang, không phải h3 nội bộ |

Hai selector cùng tên lớp được đánh giá trong hai context khác nhau. Trang không trực tiếp chọn h3 nội bộ; màu đi từ host xuống h3 qua kế thừa. Nếu chưa chạy browser, bảng trên là dự đoán theo hợp đồng, không phải kết quả đo.

### Đáp án bài 2

Trên bản sao mới, dùng bộ màu cố định `#eaf7ed`, `#143b22`, `#376b45` lần lượt cho nền, chữ và viền. Thêm section thứ ba sau section thứ hai, vẫn bên trong `.regions`:

```html
<section class="region third" aria-labelledby="third-title">
  <h2 id="third-title">Vùng thứ ba: bảng màu lá</h2>
  <div id="third-a"></div>
</section>
```

Đặt quy tắc sau trong style của **trang**, không phải component:

```css
.third {
  --study-card-bg: #eaf7ed;
  --study-card-fg: #143b22;
  --study-card-border: #376b45;
}
```

Thêm nút `<button id="move-third" type="button">Chuyển A tới bảng màu lá</button>` vào fieldset controls. Trong `main()`, sau dòng `customElements.define(...)`, thêm:

```js
const third = document.querySelector("#third-a");
const moveThird = document.querySelector("#move-third");
moveThird.addEventListener("click", () => {
  tone.value = "inherit";
  a.setAttribute("data-tone", "inherit");
  third.append(a);
  inspect("Đã chuyển cùng instance A tới bảng màu lá.");
});
```

Khai báo hàm `inspect` được hoist trong cùng `main`, nên listener gọi được hàm đó. Đồng thời sửa dòng chẩn đoán vị trí của mẫu gốc: ternary cũ chỉ phân biệt hai vùng. Thay đúng **một phần tử** trong mảng báo cáo bằng:

```js
"A ở: " + (a.parentElement === home ? "vùng thứ nhất" :
  a.parentElement === away ? "vùng thứ hai" : "vùng thứ ba"),
```

Đoạn cuối là một phần tử mảng, không phải script độc lập; giữ dấu phẩy khi ghép vào mảng. Bài mở rộng chỉ có ba mount point đã nêu. Nút chuyển hai vùng cũ vẫn có hợp đồng riêng: nếu A ở vùng ba thì lần bấm tiếp theo đưa A về home.

Lưu A trước, giữ B chưa lưu rồi chuyển A tới vùng ba. Cùng một object A phải giữ `saved`; B giữ nguyên node, vị trí và cấu hình. Đối chiếu màu hiệu lực trên host với bộ màu mới; kiểm tra chữ, viền và dấu focus tại zoom/chiều rộng mục tiêu. Bộ màu trên là đầu vào của bài, chưa đo tương phản thì không tuyên bố đạt WCAG.

### Đáp án bài 3

Với phép gán thử `:host { --study-card-bg: white; }`, host có một khai báo trực tiếp cho token công khai. Giá trị kế thừa từ cha không tự ghi đè khai báo ấy chỉ vì selector cha dài hơn. Bỏ phép gán thử, giữ fallback tại nơi tiêu thụ. Trong demo, đó là `--_surface: var(--study-card-bg, #ffffff)` cùng `background: var(--_surface)`; không thay toàn bộ block host hoặc xóa các biến triển khai.

Đọc token trên vùng cha và host trước/sau sửa, giữ tone A theo vùng. Tone warm là kênh khác có thể làm phép so nền bị nhiễu. Đầu ra đúng gồm hai lần quan sát và lý do khai báo trên host khác kế thừa, không phải một cuộc thi specificity giữa hai phần tử.

### Đáp án bài 4

| Mặt hợp đồng | Trước | Sau |
| --- | --- | --- |
| Đường bảng màu | Phụ thuộc tên lớp tổ tiên qua selector cũ | Trang công bố token; component tiêu thụ với fallback |
| Lựa chọn hữu hạn trên từng thẻ | Suy ngầm từ chỗ đặt node | Trang đặt data-tone/data-density có miền rõ ràng |
| Nơi giữ ý nghĩa theme | Rải giữa component và cấu trúc trang | Trang sở hữu lựa chọn theme; component sở hữu API diện mạo |
| Engine thiếu selector cũ | Có thể mất bảng màu duy nhất | Nền/chữ/nút vẫn hoạt động; decoration có thể bỏ |
| Di chuyển node | Đổi nhánh ngầm không có hợp đồng | Token theo vùng mới; lựa chọn cục bộ theo host được giữ |

Không cần giữ outline tùy chọn để tương đương chức năng của mẫu, vì nó không mang thông tin bắt buộc. Với sản phẩm thật, phải kiểm tra decoration cũ có là dấu hiệu trạng thái duy nhất không; nếu có, cung cấp chữ/ngữ nghĩa tương đương thay vì chỉ xóa. Không viết observer dò mọi tổ tiên để giữ lại phụ thuộc ngầm vừa muốn loại bỏ.

### Đáp án bài 5

Mẫu báo cáo trung thực **khi chưa có lượt chạy trình duyệt**:

| Ca | Đầu vào và kỳ vọng | Bằng chứng hiện có | Phần còn thiếu |
| --- | --- | --- | --- |
| Token night | A ở home, tone inherit; bật night phải đổi bộ màu hiệu lực | Đọc mã: apply đổi class, host tiêu thụ token | Browser/computed style/quan sát: NOT_RUN |
| Hidden | Tích hide-a; A không có hộp hay điểm Tab vào nút ẩn | Đọc mã: gán hidden và có quy tắc host hidden | Bàn phím/layout/AT: NOT_RUN |
| Context | Bật context và night; chỉ decoration khi engine hỗ trợ | BCD là tra cứu; nhánh nền nằm riêng | Selector matching/outline trên engine mục tiêu: NOT_RUN |

Khi có lượt chạy thật, ghi tên/bản trình duyệt, hệ điều hành, zoom và viewport thực tế; không điền cấu hình giả. Chưa chạy thì cột quan sát thực ghi “chưa có”, không sao chép màu dự kiến vào đó. Sau khi chạy ca night, chỉ đổi trạng thái ca ấy cùng số đo/quan sát; hidden và context có trạng thái riêng. Mock `getComputedStyle` kiểm tra đường báo cáo, không biến cả bảng thành CSS PASS.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao `:host` trong stylesheet document không thay cho selector tên custom element ở trang?
2. Trong shadow stylesheet, `:host(.featured)` và `.featured` có chọn cùng loại đích không? Vì sao?
3. Vì sao `var(--study-card-bg, white)` không sửa mọi giá trị màu không hợp lệ?
4. Hai quy tắc thường cùng author origin đặt border-radius trên host từ hai tree context: vì sao chưa nên bắt đầu bằng so specificity?
5. `CSS.supports("selector(:host-context(.night))")` trả true có chứng minh A đang có outline hoặc trình duyệt đã đạt mọi ca lab không?
6. Khi chuyển cùng host giữa hai vùng, những gì thuộc instance có thể giữ và những gì do môi trường CSS có thể đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `:host` chỉ khớp host trong context của shadow tree. Document stylesheet chọn host bằng tên phần tử/lớp/thuộc tính phù hợp; từ khóa ở sai context không tạo đường chọn xuyên cây.
2. Không. `:host(.featured)` kiểm tra chính host; `.featured` thông thường trong shadow stylesheet chọn phần tử nội bộ có lớp ấy. Khác đích thì không thể xem hai cách viết là tương đương.
3. Custom property giữ token stream; sau thay thế, giá trị có thể không hợp lệ với thuộc tính cuối. Fallback của `var` giải quyết điều kiện fallback của biến, không thử lại mọi màu ứng viên; API vẫn cần miền giá trị và ca kiểm tra.
4. Xác nhận cùng đích, origin/importance và encapsulation context trước. Với điều kiện đơn giản của lab, quy tắc thường từ context ngoài thắng mặc định host bên trong; specificity không được dùng để bỏ qua bước context.
5. Không. Nó là tín hiệu hỗ trợ selector, không xác nhận selector đang khớp host, công tắc đã bật, stylesheet đã nạp hoặc outline được vẽ. Nó cũng không chứng minh bàn phím, tương phản hay AT; phải báo riêng các lớp bằng chứng.
6. Cùng object A giữ thuộc tính saved và button/listener nội bộ trong thiết kế này. Token kế thừa, nhánh context và màu hiệu lực có thể đổi theo vùng mới; tone warm trên host vẫn giữ tới khi trang đổi nó. Không áp dụng máy móc cho component có tài nguyên theo document/session khác.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định mỗi quy tắc nằm ở document hay shadow stylesheet và đúng đích host/nội bộ.
- [ ] Dùng `:host(...)` cho điều kiện ngay trên host, không nhét combinator tổ tiên vào đối số.
- [ ] Công bố đủ bộ token nền/chữ/viền và miền giá trị của chúng.
- [ ] Không che token kế thừa bằng mặc định công khai trên host ngoài ý định API.
- [ ] Giữ fallback tại nơi tiêu thụ, có ca giá trị thiếu/sai kiểu cần đối chiếu.
- [ ] Tách tone/mật độ cục bộ khỏi theme vùng; hai instance không đổi lẫn nhau.
- [ ] Giữ nội dung, nút và bảng màu nền dùng được khi bỏ toàn bộ nhánh host-context.
- [ ] Ghi ngày/nguồn tương thích, không gộp BCD thành kết quả chạy của lab.
- [ ] Đo cascade trên đúng host, xét origin/importance/context trước specificity.
- [ ] Kiểm tra hidden và đường Tab thực, không thay ẩn bằng aria-hidden đơn thuần.
- [ ] Kiểm tra chữ/nền/viền/dấu focus ở các tone, zoom và chiều rộng mục tiêu; ghi phần chưa chạy.
- [ ] Tách script parse/mock, CSS engine, bàn phím và AT trong báo cáo nghiệm thu.

## 10. Điều cần mang theo

Một hợp đồng CSS tốt tách ba việc: component tự đặt mặc định nội bộ, trang cung cấp cấu hình công khai, trình duyệt quyết định kết quả theo cơ chế cascade/kế thừa. `:host` giúp đặt kiểu cho host từ bên trong; `:host(...)` gắn biến thể với điều kiện ngay trên host. Token kế thừa cho phép truyền bảng màu mà không buộc component đoán cấu trúc trang.

Với `:host-context()`, điều quan trọng không phải tìm cách ép mọi engine có cùng kết quả bằng bất cứ giá nào. Hãy nhận diện mã phụ thuộc cũ, xác minh nguồn tương thích, giữ đường nền độc lập và chọn API tường minh hơn khi viết mới. Một tính năng được mô tả trong bản nháp, một mục trong BCD và một kết quả getComputedStyle là ba mảnh thông tin khác nhau; chỉ kết hợp đúng phạm vi mới thành một kết luận đáng tin.

## Tài liệu tham khảo

- [CSS Shadow Module Level 1 — Editor’s Draft](https://drafts.csswg.org/css-shadow-1/#host-selector): mô hình host selector và các giới hạn phạm vi; là tài liệu đang phát triển, cần đọc cùng tình trạng triển khai.
- [MDN — :host](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:host) và [MDN — :host()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:host_function): tra cứu cách chọn host và điều kiện đặt ngay trên host.
- [CSS Custom Properties for Cascading Variables Level 1](https://www.w3.org/TR/css-variables-1/): cơ chế token, kế thừa, var và giá trị không hợp lệ sau thay thế.
- [CSS Cascading and Inheritance Level 6 — Cascade Sorting Order](https://drafts.csswg.org/css-cascade-6/#cascade-sort): phân biệt origin, importance, encapsulation context và specificity khi đọc xung đột trên host.
- [CSS Conditional Rules Level 4](https://drafts.csswg.org/css-conditional-4/#at-supports-ext): ý nghĩa của supports selector, không nhầm với kết quả khớp hiện tại.
- [MDN — :host-context()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:host-context) và [BCD — host-context.json](https://github.com/mdn/browser-compat-data/blob/main/css/selectors/host-context.json): tình trạng deprecated và độ phủ được đối chiếu ngày 17/12/2026; không thay cho kiểm thử trên môi trường mục tiêu.
- [WHATWG HTML — Custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): tách tạo instance, phản ứng thuộc tính và kết nối khi đọc phần JavaScript.
- [WAI — Understanding Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html): đối chiếu yêu cầu thị giác của dấu hiệu điều khiển/trạng thái, không suy ra khả năng tiếp cận chỉ từ màu trong DOM.
