# KeyboardEvent, key, code và phím bổ trợ

> **Trọng tâm bài học:** Đọc đúng key, code và trạng thái modifier để chuyển một lượt bàn phím hợp lệ thành lệnh của thành phần. **Nguyên tắc cốt lõi:** Chỉ nhận lệnh trong phạm vi đã được giao; không dùng lịch phím để khôi phục văn bản và không giành thao tác của bộ gõ, điều khiển con hay trình duyệt.

## Mục tiêu học tập

- Phân biệt ý nghĩa của key, vị trí theo code và khu vực theo location bằng record xác định.
- Chọn điều kiện modifier đủ chặt, không nhầm Shift, Caps Lock và AltGraph.
- Thiết kế chính sách repeat và nhường composition theo hành vi cần kiểm chứng.
- Ánh xạ lệnh trong vùng có focus mà vẫn giữ Tab và nút HTML tương đương.
- Kiểm tra riêng quyền sở hữu lượt, khả năng hủy mặc định và giới hạn vị trí.
- Kết thúc listener và lịch sử của phiên, đồng thời phân biệt kiểm thử logic với kiểm thử bàn phím thật.

Một bảng chọn vị trí cần hiểu “sang trái”, trong khi một bàn điều khiển mô phỏng có thể cần hiểu “phím ở vị trí này”. Hai yêu cầu đó không đồng nghĩa với “ký tự vừa được nhập”. Chọn sai dữ kiện khiến mã chạy đúng trên bàn phím của người viết nhưng khó dùng khi đổi bố cục, bật bộ gõ hoặc chuyển focus.

Bài này xây dựng mô hình đọc `KeyboardEvent` và một phòng thử nhỏ chỉ nhận các phím điều hướng trong vùng người dùng chủ động chọn. Ví dụ không theo dõi việc gõ trên toàn trang, không thu thập ký tự văn bản, không lưu lịch sử ra thiết bị và không gửi dữ liệu ra mạng. Người học cần biết cách chọn phần tử DOM, đăng ký/gỡ listener và cập nhật văn bản bằng `textContent`.

## 1. Chọn dữ kiện theo câu hỏi của ứng dụng

`KeyboardEvent` kế thừa từ `UIEvent` và `Event`. Các sự kiện thường dùng là `keydown` khi nhấn và `keyup` khi nhả. Không phải mọi sự kiện bàn phím đều nhập ký tự. Đích nhận thường là phần tử đang có focus; sự kiện có thể nổi bọt lên tổ tiên. Nhấn Tab có thể làm đích của `keydown` và `keyup` khác nhau vì focus đã chuyển. [MDN: keydown](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event).

Trước khi viết điều kiện, đặt một câu hỏi cụ thể:

| Câu hỏi | Dữ kiện nên xem trước | Không nên suy ra |
| --- | --- | --- |
| Người dùng yêu cầu lùi hay tiến trong thành phần? | `key` với giá trị như `ArrowLeft`, `ArrowRight` | Vị trí CSS của nút đang nhận focus |
| Điều khiển cần bám theo vị trí bàn phím? | `code` và cấu hình điều khiển đã công bố | Ký tự in trên phím của mọi bố cục |
| Shift/Ctrl/Alt/Meta có đang tham gia lượt này? | Các cờ modifier của chính event | Một biến toàn cục được cập nhật từ lần nhấn cũ |
| Đây có phải lượt lặp do giữ phím? | `repeat` | Khoảng thời gian chính xác giữa hai lượt |
| Một phím có bản trái/phải hoặc ở cụm số? | `location`, có thể kết hợp `code` | Tọa độ vật lý của bàn phím |
| Giá trị ô nhập đã đổi thành gì? | `input` và giá trị hiện tại của điều khiển | Nối tất cả `event.key` đã nhìn thấy |

Bảng là cách phân chia trách nhiệm của bài học, không phải yêu cầu mọi handler phải đọc tất cả thuộc tính. Một handler chọn ô bằng mũi tên không cần biết nội dung văn bản người dùng đang nhập ở chỗ khác.

### Một event không phải toàn bộ thao tác nhập

Đừng xây dựng giá trị biểu mẫu bằng phép nối `keydown.key`. Người dùng có thể dán, xóa vùng chọn, dùng bộ gõ, sửa bằng công cụ hỗ trợ hoặc thay đổi giá trị qua giao diện khác. `input` báo các thay đổi do tương tác người dùng; việc gán `value` bằng JavaScript không tự phát sự kiện này. Với ứng dụng biểu mẫu, quản lý dữ liệu từ giá trị điều khiển hoặc model, không khôi phục nó từ lịch phím. [MDN: input](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event).

Một ứng dụng có thể dùng cả hai tầng: `keydown` để nhận lệnh điều hướng trong một widget, `input` để nhận nội dung của một trình soạn. Không dùng tầng thứ nhất thay thế tầng thứ hai chỉ vì cả hai có thể xảy ra trong một lượt gõ.

## 2. key mô tả ý nghĩa; code mô tả vị trí phím

### Đọc key theo bố cục đang dùng

`key` là một chuỗi. Ký tự có thể chịu ảnh hưởng của bố cục và modifier; phím chức năng có tên chuẩn. Chẳng hạn, trên cấu hình US thông thường, một lần nhấn có thể cho `"b"` hoặc `"B"` khi có Shift. Space có giá trị `" "`, không phải `"Space"`. Phím dead key có thể báo `"Dead"`; khi không xác định được, giá trị là `"Unidentified"`. [MDN: key](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/key).

Các tên cần dùng đúng hoa/thường:

| Ý định/phím | Giá trị key thường dùng trong mã mới |
| --- | --- |
| Di chuyển trái, phải | `"ArrowLeft"`, `"ArrowRight"` |
| Về đầu, về cuối | `"Home"`, `"End"` |
| Xác nhận | `"Enter"` |
| Thoát | `"Escape"` |
| Chuyển focus | `"Tab"` |
| Khoảng trắng | `" "` |
| Phím Shift | `"Shift"` |

Đây là các tên trong bộ giá trị chuẩn, không phải chuỗi dịch sang ngôn ngữ giao diện. Nhãn “Sang trái” có thể là tiếng Việt, nhưng điều kiện vẫn so sánh với `"ArrowLeft"`. [W3C: key values](https://www.w3.org/TR/uievents-key/).

### Đọc code khi thật sự cần vị trí

`code` định danh phím theo vị trí quy ước, không đổi theo Shift hoặc bố cục ký tự. Ví dụ `"KeyQ"` không bảo đảm ký tự người dùng nhận được là `"q"`: vị trí đó có thể mang ký tự khác trên AZERTY hay Dvorak. Thiết bị ảo hoặc thiết bị hỗ trợ có thể được trình duyệt ánh xạ gần với bàn phím vật lý; cần kiểm tra môi trường đích, không giả định luôn có mã hữu ích. [MDN: code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code).

Một số cặp thường gặp để đọc tài liệu:

| code | Điều nó giúp phân biệt |
| --- | --- |
| `"KeyQ"` | Vị trí phím quy ước Q của sơ đồ bàn phím |
| `"Digit1"` | Phím ở hàng số, khác với cụm số |
| `"Numpad1"` | Phím ở cụm số |
| `"ShiftLeft"`, `"ShiftRight"` | Hai phím Shift |
| `"Enter"`, `"NumpadEnter"` | Enter chính và Enter ở cụm số |

Tên mã được định nghĩa trong [W3C: code values](https://www.w3.org/TR/uievents-code/). Đừng cắt phần `"Key"` từ `"KeyQ"` rồi dùng chữ còn lại làm nhãn hướng dẫn cho mọi người.

**Quyết định thiết kế của bài:** bảng năm vị trí ở phần thực hành dùng `key`. “Sang trái” là ý nghĩa mong muốn, không phải một vị trí chữ cái cố định. `code` chỉ được hiển thị theo danh sách cho phép để đối chiếu, không điều khiển kết quả.

Trong một mô phỏng dùng vị trí vật lý, có thể chọn `code`, nhưng nên cho đổi phím và có điều khiển nhìn thấy được. Nếu mã không khả dụng, không âm thầm coi `key` là cùng một hợp đồng. Hai chế độ cần được giải thích và kiểm thử riêng.

## 3. Modifier là trạng thái tại lượt sự kiện, không phải chuỗi tên phím

Bốn cờ thường dùng là `shiftKey`, `ctrlKey`, `altKey` và `metaKey`. Chúng cho phép đọc tổ hợp tại một lượt thay vì ghép lịch nhấn. `getModifierState()` nhận tên modifier và trả boolean, có thể hỏi thêm trạng thái như `"CapsLock"` hoặc `"AltGraph"`. Mức hỗ trợ và cách ánh xạ phụ thuộc nền tảng; không dùng một lần trả false làm bằng chứng rằng thiết bị không có modifier đó. [MDN: getModifierState](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/getModifierState).

Phân biệt:

- `event.key === "Shift"` hỏi **phím của sự kiện này** có phải Shift không.
- `event.shiftKey` hỏi **trạng thái Shift trong sự kiện này**.
- `event.code === "ShiftRight"` hỏi phím ở vị trí Shift phải.
- `event.location` bổ sung thông tin khu vực/trái/phải, không thay thế toàn bộ mã phím.

Các giá trị location hiện hành cần nắm là `0` cho chuẩn/không phân biệt vị trí đặc biệt, `1` cho trái, `2` cho phải, `3` cho cụm số. Hai Enter có thể cùng `key === "Enter"` nhưng khác location. Không buộc người dùng phải có đủ các phím đó để hoàn thành chức năng. [W3C UI Events: KeyboardEvent](https://www.w3.org/TR/uievents/#interface-keyboardevent).

### Chọn tổ hợp đủ chặt nhưng không chiếm bàn phím

Giả sử bảng chỉ nhận mũi tên, cho Shift tăng bước và không sở hữu tổ hợp Ctrl/Alt/Meta. Điều kiện cho phép của bảng là:

```js
function hasForeignModifier(event) {
  return event.ctrlKey ||
    event.altKey ||
    event.metaKey ||
    event.getModifierState("AltGraph");
}
```

Đây là **chính sách bỏ qua**, không phải bộ suy luận bàn phím hoàn chỉnh. Một số cấu hình AltGraph có thể liên quan đến Ctrl/Alt; không nên đặt phím tắt chỉ bằng kiểm tra “có Ctrl” rồi vô tình xử lý thao tác nhập ký tự. Nếu ứng dụng cần shortcut phức tạp, hãy công bố tổ hợp, cho thay đổi và kiểm tra bố cục thực tế.

Không coi `ctrlKey || metaKey` là quy tắc phổ quát cho mọi lệnh. Đó có thể là một lựa chọn sản phẩm cho một số lệnh quen thuộc, nhưng vẫn phải loại modifier dư, tránh xung đột với trình duyệt/hệ điều hành và cung cấp nút tương đương. Bài này không chiếm các tổ hợp ấy.

Caps Lock cũng không có nghĩa “Shift đang giữ”. Nếu yêu cầu là lệnh có Shift, đọc `shiftKey`; nếu yêu cầu là nhận một ký tự, xem đúng chuỗi `key`. Không cần tự mô phỏng bộ chuyển chữ của hệ điều hành.

## 4. repeat, composition và focus làm thay đổi cách xử lý

### Chọn chính sách lặp trước khi chọn listener

`repeat` cho biết sự kiện thuộc quá trình lặp khi giữ phím. Nó không là bộ đếm số lần người dùng muốn thực hiện nghiệp vụ và không cung cấp nhịp thời gian cố định. [MDN: repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat).

Có ít nhất hai chính sách khác nhau:

| Tác vụ mẫu | Chính sách hợp lý để bắt đầu |
| --- | --- |
| Di chuyển qua các vị trí | Chấp nhận các lượt keydown lặp, có giới hạn biên |
| Bật/tắt một chế độ | Bỏ các lượt repeat để tránh đảo trạng thái liên tục |
| Kích hoạt nút HTML | Ưu tiên hành vi native và listener click, tránh làm hai đường |
| Chuyển động liên tục trong mô phỏng | Tách trạng thái đang giữ khỏi vòng cập nhật theo thời gian |

Bảng năm vị trí dùng chính sách thứ nhất. Giữ mũi tên có thể tạo nhiều bước, nhưng không khẳng định “giữ một giây luôn đi đúng N ô”. Nhịp lặp do môi trường cung cấp; đầu ra quan trọng là vị trí luôn nằm trong 1–5.

### Không coi IME là một shortcut còn thiếu

`isComposing` cho biết event ở trong phiên composition, giữa `compositionstart` và `compositionend`. [MDN: isComposing](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/isComposing). Khi người dùng chọn hoặc hoàn tất một ứng viên nhập, các phím có thể đang phục vụ bộ gõ chứ không phải widget.

Ở biên phiên, thứ tự composition và keydown có thể khiến chỉ kiểm tra `isComposing` chưa đủ. MDN mô tả phép kiểm tra tương thích `event.isComposing || event.keyCode === 229` cho trường hợp này. `keyCode` đã lỗi thời; dùng `229` ở đây là nhánh tương thích IME có lý do rõ ràng, không quay lại nhận diện mọi phím bằng mã số. [MDN: keydown với IME](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event#keydown_events_with_ime).

Mẫu phòng thử bỏ qua cả `"Dead"` và `"Process"`. Nó không phải trình soạn văn bản và không cần can thiệp phiên nhập. Một sản phẩm có trường nhập thật vẫn cần thử với bộ gõ, trình duyệt và công nghệ hỗ trợ mục tiêu; một cờ đơn lẻ không bảo đảm tương thích mọi hệ thống.

### Không yêu cầu keyup luôn quay về đúng nơi keydown đã đến

Một thành phần không nên duy trì “phím đang giữ” mãi mãi chỉ vì chưa nhận được `keyup` ở chính nó. Người dùng có thể đổi focus, đổi tab hoặc cửa sổ mất hoạt động. `keyup` là một sự kiện riêng; xử lý của nó không tự hoàn tác mặc định đã xảy ra ở `keydown`. [MDN: keyup](https://developer.mozilla.org/en-US/docs/Web/API/Element/keyup_event).

Bài thực hành không cần trạng thái giữ lâu dài: mỗi keydown hợp lệ là một lệnh nguyên tử; keyup chỉ để quan sát. Nếu sau này đổi thành chuyển động liên tục, phải thêm đường xóa trạng thái khi mất focus, ẩn trang và dispose; không chỉ thêm một Set rồi hy vọng mỗi add đều có một delete tương ứng.

### Luồng nhận một lệnh của phòng thử

Sơ đồ diễn tả chính sách của mẫu, không phải thuật toán chung bắt buộc cho mọi ứng dụng. Keyup là một đường quan sát riêng, không gọi lại bước di chuyển.

```mermaid
flowchart TD
    A["Callback keydown tại board"] --> B{"Phiên còn sống và target đúng board?"}
    B -->|Không| X["Trả về, không ghi lịch sử"]
    B -->|Có| C["Chọn command từ key và modifier"]
    C --> D{"Ngoài IME và thuộc bốn lệnh?"}
    D -->|Không| X
    D -->|Có| E{"Event có thể hủy?"}
    E -->|Không| X
    E -->|Có| F["Gọi preventDefault đồng bộ"]
    F --> G{"Cờ hủy đã được đặt?"}
    G -->|Không| X
    G -->|Có| H["Áp dụng command và chặn miền 0–4"]
    H --> I["Render 1–5 và ghi trace tối đa 12 dòng"]
    U["Keyup phù hợp trong đúng vùng"] --> V["Chỉ ghi quan sát, không áp dụng command"]
    Z["Chủ sở hữu dispose"] --> Y["Đặt disposed, gỡ đăng ký và xóa trace"]
    Y --> X
```

## 5. Ví dụ hoàn chỉnh: bảng năm vị trí có quyền nhận bàn phím rõ ràng

Tạo một file `keyboard-board.html` bằng toàn bộ mã dưới đây, mở trong trình duyệt hiện đại. Ví dụ là trang tự chứa, không cần thư viện, dịch vụ mạng hay tài khoản. Nó không có ô nhập văn bản. Chỉ các phím điều hướng được liệt kê mới tạo dòng quan sát; các ký tự khác không được ghi hoặc hiển thị.

**Hợp đồng của phòng thử:**

- Vị trí ban đầu là 3, trong miền từ 1 đến 5.
- Chỉ khi vùng “Bảng phím thử nghiệm” có focus, ArrowLeft/ArrowRight mới lùi/tiến; có Shift thì bước là 2.
- Home về 1, End về 5; bước Shift không thay đổi ý nghĩa hai lệnh này.
- Ctrl, Alt, Meta, AltGraph hoặc phiên composition làm handler bỏ qua.
- Lượt keydown hợp lệ được hủy mặc định rồi mới đổi vị trí; không hủy được thì không nhận lệnh.
- Keyup không di chuyển. Tab không bị hủy; người dùng có đường rời vùng.
- Có bốn nút HTML thực hiện cùng lệnh mà không cần tổ hợp phím.
- Bảng quan sát chỉ giữ tối đa 12 dòng trong bộ nhớ; bấm gỡ kết thúc listener, xóa bảng quan sát và giữ lại vị trí cuối.

### Dữ kiện và đầu ra để nghiệm thu

Mỗi hàng sau dùng trang mới, trừ chuỗi thao tác được ghi rõ. “Vị trí” là số hiển thị 1–5; chỉ số trong bộ nhớ thấp hơn một đơn vị.

| Đầu vào của ca | Đầu ra cần thấy |
| --- | --- |
| Khởi tạo | Vị trí 3 / 5; chưa có dòng quan sát |
| Focus board, ArrowRight rồi keyup phù hợp | Vị trí 4 / 5; keyup chỉ bổ sung quan sát |
| Focus board, Shift + ArrowLeft một lượt | Vị trí 1 / 5 |
| Home rồi ArrowLeft nhiều lượt | Giữ vị trí 1 / 5, không vượt biên |
| Record hợp lệ nhưng cancelable false trong fixture | Không hủy, không di chuyển, không tạo trace keydown |
| Event có target là điều khiển con trong fixture | Không nhận làm lệnh của board |
| Bấm nút Lùi một ô ở trang mới | Vị trí 2 / 5, không có dòng KeyboardEvent |
| Đã di chuyển rồi gọi dispose hai lần | Giữ vị trí cuối, trace đã xóa, không đăng ký nào của phiên còn lại |

**Biên IME/modifier:** Record có isComposing, mã tương thích 229 hoặc modifier bị loại đều dừng trước bước hủy và render. Không tự tạo dữ liệu bàn phím thật để thử tổ hợp hệ thống; fixture đủ cho nhánh chính sách này.

**Biên không hủy được:** Trong fixture, một event cancelable false hoặc lời gọi preventDefault không đặt được cờ hủy phải giữ vị trí và trace cũ. Nhánh này ngăn mẫu vừa thực hiện hành động tùy biến vừa để một mặc định liên quan chạy ngoài hợp đồng. Không suy từ fixture rằng mọi keyboard event thật đều không thể hủy.


```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử KeyboardEvent có phạm vi</title>
  <style>
    body {
      max-width: 54rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #182235;
      background: #fff;
    }
    button { font: inherit; margin: .3rem; padding: .4rem .7rem; }
    #board { border: 2px solid #64748b; border-radius: .6rem; padding: 1rem; }
    #board:focus-visible { outline: 4px solid #154bd1; outline-offset: 4px; }
    #board[aria-disabled="true"] { border-style: dashed; }
    .track { display: flex; gap: .5rem; margin-block: 1rem; }
    .cell {
      flex: 1;
      text-align: center;
      border: 1px solid #64748b;
      border-radius: .3rem;
      padding-block: .7rem;
    }
    .cell.active { background: #183a8a; color: #fff; font-weight: bold; }
    pre {
      padding: .8rem;
      background: #eef2f7;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      min-height: 6rem;
      max-height: 22rem;
      overflow: auto;
    }
  </style>
</head>
<body>
  <main id="lab">
    <h1>KeyboardEvent trong một vùng chủ động</h1>
    <p id="help">
      Dùng Tab tới bảng. Trong bảng: Trái/Phải đi một ô,
      Shift + Trái/Phải đi hai ô, Home/End tới hai đầu.
      Tab hoặc Shift + Tab rời bảng. Ký tự văn bản không được ghi.
    </p>

    <div id="board" tabindex="0" role="group"
         aria-labelledby="board-title" aria-describedby="help position">
      <h2 id="board-title">Bảng phím thử nghiệm</h2>
      <div class="track" aria-hidden="true">
        <span class="cell">1</span>
        <span class="cell">2</span>
        <span class="cell">3</span>
        <span class="cell">4</span>
        <span class="cell">5</span>
      </div>
      <p>Chỉ vùng này nhận điều khiển phím của bản mẫu.</p>
    </div>

    <p id="position" role="status"></p>
    <div aria-label="Điều khiển tương đương">
      <button type="button" id="left">Lùi một ô</button>
      <button type="button" id="right">Tiến một ô</button>
      <button type="button" id="home">Về đầu</button>
      <button type="button" id="end">Về cuối</button>
    </div>

    <h2>Dữ kiện điều hướng gần nhất</h2>
    <p>Không ghi ký tự; không lưu ra thiết bị; không gửi mạng.</p>
    <pre id="trace">Chưa có sự kiện điều hướng được nhận.</pre>
    <button type="button" id="clear">Xóa bảng quan sát</button>
    <button type="button" id="destroy">Gỡ hành vi của phòng thử</button>
    <p id="lifecycle" role="status">Phòng thử đang hoạt động.</p>
  </main>

  <script>
    "use strict";

    function commandFromKey(event) {
      if (event.defaultPrevented ||
          event.isComposing ||
          event.keyCode === 229 ||
          event.key === "Dead" ||
          event.key === "Process") {
        return null;
      }

      if (event.ctrlKey || event.altKey || event.metaKey ||
          event.getModifierState("AltGraph")) {
        return null;
      }

      const step = event.shiftKey ? 2 : 1;
      switch (event.key) {
        case "ArrowLeft": return { type: "delta", amount: -step };
        case "ArrowRight": return { type: "delta", amount: step };
        case "Home": return { type: "edge", value: 0 };
        case "End": return { type: "edge", value: 4 };
        default: return null;
      }
    }

    function nextPosition(current, command) {
      const candidate = command.type === "edge"
        ? command.value
        : current + command.amount;
      return Math.max(0, Math.min(4, candidate));
    }

    function mountKeyboardBoard(root) {
      const board = root.querySelector("#board");
      const positionText = root.querySelector("#position");
      const trace = root.querySelector("#trace");
      const lifecycle = root.querySelector("#lifecycle");
      const cells = Array.from(root.querySelectorAll(".cell"));
      const left = root.querySelector("#left");
      const right = root.querySelector("#right");
      const home = root.querySelector("#home");
      const end = root.querySelector("#end");
      const clear = root.querySelector("#clear");
      const destroy = root.querySelector("#destroy");

      const knownCodes = new Set([
        "ArrowLeft", "ArrowRight", "Home", "End",
        "Numpad4", "Numpad6", "Numpad7", "Numpad1"
      ]);
      const registry = [];
      const lines = [];
      let position = 2;
      let disposed = false;

      function listen(target, type, callback) {
        target.addEventListener(type, callback, false);
        registry.push({ target, type, callback });
      }

      function render() {
        cells.forEach(function (cell, index) {
          cell.classList.toggle("active", index === position);
        });
        positionText.textContent = "Vị trí " + (position + 1) + " / 5.";
      }

      function apply(command) {
        if (disposed) return;
        position = nextPosition(position, command);
        render();
      }

      function record(event, outcome) {
        // Hàm chỉ được gọi sau khi key thuộc bốn phím điều hướng.
        // Không lưu Event, DOM node hoặc ký tự tự do.
        const code = knownCodes.has(event.code)
          ? event.code
          : "(không có hoặc ngoài danh sách)";
        const location = [0, 1, 2, 3].includes(event.location)
          ? event.location
          : "(khác)";
        const line = event.type +
          " key=" + event.key +
          " code=" + code +
          " location=" + location +
          " shift=" + event.shiftKey +
          " ctrl=" + event.ctrlKey +
          " alt=" + event.altKey +
          " meta=" + event.metaKey +
          " repeat=" + event.repeat +
          " | " + outcome;
        lines.push(line);
        if (lines.length > 12) lines.shift();
        trace.textContent = lines.join("\n");
      }

      function onKeyDown(event) {
        if (disposed || event.target !== board) return;
        const command = commandFromKey(event);
        if (!command || !event.cancelable) return;

        event.preventDefault();
        if (!event.defaultPrevented) return;

        apply(command);
        record(event, "vị trí=" + (position + 1));
      }

      function onKeyUp(event) {
        if (disposed || event.target !== board) return;
        if (!commandFromKey(event)) return;
        record(event, "chỉ quan sát, không di chuyển");
      }

      function clearTrace() {
        if (disposed) return;
        lines.length = 0;
        trace.textContent = "Bảng quan sát đã được xóa.";
      }

      function dispose() {
        if (disposed) return;
        disposed = true;
        for (const item of registry) {
          item.target.removeEventListener(item.type, item.callback, false);
        }
        registry.length = 0;
        lines.length = 0;
        trace.textContent = "Không còn dữ kiện quan sát của phiên.";
        board.removeAttribute("tabindex");
        board.setAttribute("aria-disabled", "true");
        for (const button of [left, right, home, end, clear, destroy]) {
          button.disabled = true;
        }
        lifecycle.textContent =
          "Đã gỡ hành vi. Giữ nguyên vị trí cuối; tải lại trang để thử mới.";
      }

      listen(board, "keydown", onKeyDown);
      listen(board, "keyup", onKeyUp);
      listen(left, "click", function () {
        apply({ type: "delta", amount: -1 });
      });
      listen(right, "click", function () {
        apply({ type: "delta", amount: 1 });
      });
      listen(home, "click", function () {
        apply({ type: "edge", value: 0 });
      });
      listen(end, "click", function () {
        apply({ type: "edge", value: 4 });
      });
      listen(clear, "click", clearTrace);
      listen(destroy, "click", dispose);
      render();

      return dispose;
    }

    const disposeKeyboardBoard =
      mountKeyboardBoard(document.querySelector("#lab"));
  </script>
</body>
</html>
```

### Đọc đường xử lý thay vì chỉ nhìn ô màu

Handler không bắt đầu bằng `preventDefault()`. Nó xác định trước xem vùng có sở hữu lượt đó không, lượt có đang được thành phần khác xử lý hoặc thuộc IME không, modifier có phù hợp không, rồi mới nhận lệnh.

Sau khi đã chọn một trong bốn lệnh, bản mẫu kiểm tra khả năng hủy. Đây là một chính sách tích hợp cụ thể: không vừa thực hiện lệnh tùy biến vừa để mặc định liên quan chạy khi bản mẫu chưa kiểm soát được. Nó không có nghĩa mọi keyboard handler trong mọi ứng dụng phải hủy event.

Biến `position` dùng miền 0–4 cho thuật toán; giao diện dùng 1–5 cho người đọc. Vì vậy ca ban đầu là `position === 2`, nhưng dòng báo là “Vị trí 3 / 5.”. Hai cách đánh số cần được giữ nhất quán khi viết kiểm thử.

`onKeyUp` gọi cùng hàm chọn lệnh chỉ để giới hạn loại dữ kiện được quan sát; nó không gọi `apply()` và không hủy mặc định. Nếu người dùng thả Shift trước mũi tên, trạng thái modifier của keyup có thể khác keydown. Dòng quan sát là dữ kiện của mỗi lượt, không phải bản sao của lượt trước.

### Những lựa chọn giữ bản mẫu có phạm vi

**Một vùng nhận, không phải cả tài liệu.** Listener phím đặt ở `board` và yêu cầu `event.target === board`. Hiện board không có phần tử con có thể focus. Nếu sau này đặt input hoặc button bên trong, sự kiện từ chúng không được nhận làm lệnh của bảng chỉ vì có chung tổ tiên.

**Không biến phím bất kỳ thành lịch sử.** Dòng `record()` chỉ chạy sau bộ chọn bốn tên key cố định. `code` cũng được giới hạn; chuỗi không có trong danh sách không được sao chép vào bảng. Không có listener trên document, không lưu Event, không có localStorage hay Fetch. Khi thử, không cần và không nên nhập dữ liệu cá nhân.

**Nút native vẫn dùng được.** Chọn lệnh được tách khỏi thực hiện lệnh, nên nút và bàn phím dùng chung `apply()`. Không phát một keyboard event giả để “nhờ” handler làm việc. Các nút không có handler Enter/Space riêng: trình duyệt quản lý việc kích hoạt nút, tránh tự nhân đôi một hành động.

**Tình trạng focus có thể nhận biết.** Có đường Tab đến và rời bảng, viền focus rõ, lời hướng dẫn và kết quả bằng chữ. Nhóm này là phòng thử có nút thay thế, không phải một mẫu ARIA đầy đủ cho mọi listbox, slider hay grid. Khi xây dựng widget thật, chọn mẫu tương tác phù hợp và kiểm tra với công nghệ hỗ trợ, không chỉ thêm một role theo hình dạng bên ngoài.

**Gỡ là một hợp đồng thật.** `dispose()` gỡ đúng target, type, callback và capture đã dùng, gọi lặp an toàn, xóa lịch sử trong bộ nhớ và không tự đăng ký lại. Khi một router tháo view, chủ sở hữu cần gọi hàm trả về; nút “Gỡ” chỉ là đường thử trên trang tĩnh. Nếu nhúng lại, chỉ mount một lần cho mỗi vòng đời vùng DOM.

## 6. Tự kiểm thử theo ca độc lập

Mỗi hàng dưới bắt đầu bằng trang mới, trừ khi hàng mô tả rõ chuỗi thao tác. Thử bàn phím thật tại board để kiểm tra focus/mặc định; không dùng dispatch tổng hợp làm bằng chứng cho tất cả hành vi của trình duyệt.

| Ca | Thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| Khởi tạo | Mở trang | Vị trí 3; bảng quan sát chưa có lượt |
| Bước thường | Tab tới board, nhấn rồi nhả ArrowRight | Vị trí 4; keyup không tăng thêm lần nữa |
| Bước Shift | Tab tới board, giữ Shift rồi nhấn ArrowLeft một lần | Vị trí 1 vì 3 − 2; không có giá trị nhỏ hơn 1 |
| Chặn biên | Nhấn Home rồi ArrowLeft vài lần | Vị trí vẫn 1; lệnh có thể được nhận nhưng không vượt biên |
| Đầu cuối | Nhấn End, rồi Home | Lần lượt 5 và 1 |
| Giữ phím | Giữ ArrowRight đủ để môi trường phát repeat | Có thể có nhiều keydown, vị trí không vượt 5; không đòi số lượt cố định |
| Không sở hữu | Khi board có focus, thử một tổ hợp có Ctrl/Alt/Meta nếu môi trường chuyển nó tới trang | Bản mẫu không nhận lệnh hay tạo dòng; hệ thống có thể giữ tổ hợp trước khi trang nhận |
| Rời vùng | Dùng Tab từ board tới nút tiếp theo | Focus rời được, không đòi board nhận keyup của Tab |
| Nút thay thế | Không focus board, bấm “Lùi một ô” | Vị trí 2; không tạo dòng KeyboardEvent |
| Ký tự ngoài hợp đồng | Focus board, bấm một phím chữ thử nghiệm không nhạy cảm | Không ghi key, code hay ký tự vào bảng |
| Gỡ | Bấm gỡ sau một vài lượt | Giữ vị trí cuối; xóa trace, tắt nút, listener kết thúc |

Không chủ động thử các tổ hợp hệ thống có hậu quả ngoài trang chỉ để chứng minh bộ lọc. Nhánh modifier có thể kiểm tra bằng fixture thuần ở phần tiếp theo; kiểm thử tương tác thật chỉ dùng thao tác an toàn đã hiểu.

### Tách phép chọn lệnh khỏi trình duyệt để kiểm tra logic

Đoạn sau độc lập, chạy được trong Console hoặc môi trường JavaScript. Nó không gắn listener, không đọc bàn phím và không sửa DOM. Các record là dữ liệu giả lập do bài đưa ra:

```js
function selectBoardCommand(record) {
  if (record.defaultPrevented || record.composing || record.imeBoundary) {
    return null;
  }
  if (record.ctrl || record.alt || record.meta || record.altGraph) {
    return null;
  }
  const step = record.shift ? 2 : 1;
  if (record.key === "ArrowLeft") return { type: "delta", amount: -step };
  if (record.key === "ArrowRight") return { type: "delta", amount: step };
  if (record.key === "Home") return { type: "edge", value: 0 };
  if (record.key === "End") return { type: "edge", value: 4 };
  return null;
}

const base = {
  key: "ArrowRight",
  shift: false,
  ctrl: false,
  alt: false,
  meta: false,
  altGraph: false,
  composing: false,
  imeBoundary: false,
  defaultPrevented: false
};

console.assert(selectBoardCommand(base).amount === 1);
console.assert(selectBoardCommand({ ...base, shift: true }).amount === 2);
console.assert(selectBoardCommand({ ...base, ctrl: true }) === null);
console.assert(selectBoardCommand({ ...base, altGraph: true }) === null);
console.assert(selectBoardCommand({ ...base, composing: true }) === null);
console.assert(selectBoardCommand({ ...base, imeBoundary: true }) === null);
console.assert(selectBoardCommand({ ...base, key: "Tab" }) === null);
```

Phép thử này chỉ xác nhận chính sách với các record đã cho. Nó không xác nhận giá trị code trên một bàn phím cụ thể, thứ tự IME thực tế, tốc độ repeat, cách focus di chuyển hoặc trình đọc màn hình có chuyển phím tới trang hay không. Các kết luận đó cần kiểm thử tích hợp trên môi trường tương ứng.

Trong mã sản phẩm, tránh duy trì hai bản thuật toán như ví dụ giải thích. Có thể trích hàm thuần dùng chung và một adapter từ event sang record. Khi ấy bộ kiểm thử nên kiểm tra cả adapter, nhất là nhánh `229`, modifier và nguồn dữ kiện.

## 7. Điều chỉnh mẫu cho ứng dụng thật mà không mở rộng quyền nhận bừa bãi

### Khi widget có nội dung nhập bên trong

Không giải quyết bằng cách gắn thêm handler ở document. Xác định rõ con nào là nơi nhập, con nào là điều khiển và root nào sở hữu lệnh. Nếu một trình soạn đang dùng mũi tên để đặt caret, bộ điều khiển bên ngoài không nên âm thầm lấy mũi tên của nó.

Kiểm tra target trực tiếp như demo là một chính sách hẹp, dễ kiểm chứng. Với một widget phức tạp, có thể thiết kế đường ủy quyền, nhưng phải xét vùng nhập, thành phần con độc lập và ranh giới Shadow DOM. Dùng `event.defaultPrevented` làm một tín hiệu phối hợp, không coi nó là sơ đồ quyền sở hữu đầy đủ.

### Khi lệnh khởi tạo công việc bất đồng bộ

Lấy quyết định cần thiết trong phần đồng bộ của handler. Nếu cần hủy mặc định, hủy trước `await`. Sau đó chuyển cho tác vụ một command có dữ liệu nhỏ, không giữ Event để đọc `currentTarget` muộn.

Ví dụ bảng này không có tác vụ chờ, nên không cần generation hoặc AbortController cho mỗi mũi tên. Nếu thay “di chuyển ô” thành “tải bài kế tiếp”, phải bổ sung chính sách thay lượt, hiển thị trạng thái và chặn kết quả từ phiên đã đóng. Gỡ listener chỉ ngăn lần gọi mới; nó không tự thu hồi một Promise đã bắt đầu.

### Khi dùng code cho một điều khiển theo vị trí

Viết riêng bảng ánh xạ `code → command` và công bố cách dùng. Không đổi mọi phép so sánh `key` thành `code` rồi giữ nguyên nhãn UI. Người dùng cần biết họ đang điều khiển theo vị trí, còn người phát triển cần biết đường thay thế khi bố cục/thiết bị không phù hợp.

Đừng suy ra bố cục đầy đủ từ vài sự kiện. Mục tiêu của ứng dụng là thực hiện lệnh người dùng chọn, không nhận diện thiết bị. Phần lớn ứng dụng nội dung học tập có thể bắt đầu bằng nút rõ ràng và điều hướng theo ý nghĩa, như mẫu này, thay vì buộc người học phải có một bàn phím cụ thể.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Điều cần xem lại | Hướng sửa |
| --- | --- | --- |
| Shift làm điều kiện chữ cái không còn khớp | Đang dùng so sánh key mà chưa quyết định phân biệt hoa/thường | Chọn ngữ nghĩa lệnh rồi xử lý chính xác; không chuyển chữ toàn cục cho mọi tên key |
| Nhãn ghi Q nhưng người dùng bấm vị trí ấy ra ký tự khác | Dùng tên code làm ký tự hướng dẫn | Tách nhãn bố cục khỏi mã vị trí hoặc cho cấu hình |
| Một lần giữ phím đảo trạng thái nhiều lần | Handler toggle chưa có chính sách repeat | Bỏ repeat cho lệnh toggle; giữ chính sách lặp riêng cho điều hướng |
| Bảng di chuyển khi người dùng nhập trong con của widget | Handler nhận mọi event nổi bọt | Kiểm tra phạm vi sở hữu, không giành phím từ vùng nhập |
| Gõ có dấu hoặc chọn ứng viên làm widget nhận lệnh | Không xét composition và ca biên IME | Bỏ qua phiên/biên phù hợp, kiểm thử bộ gõ mục tiêu |
| Enter trên nút chạy hai lần | Vừa xử lý keydown vừa nhận click native | Để button xử lý kích hoạt, gọi nghiệp vụ từ click |
| Trang không Tab ra được | Hủy tất cả keyboard event | Chỉ hủy các lệnh thành phần thật sự nhận; giữ đường thoát |
| Chuyển tab rồi trạng thái “đang giữ” còn mãi | Giả định keyup luôn về root cũ | Xóa trạng thái theo vòng đời nếu thiết kế dùng giữ phím |
| Sau tháo view vẫn chạy handler | Cleanup không gỡ đúng đăng ký hoặc chủ sở hữu không gọi | Giữ tham chiếu và nối dispose với điểm tháo thật |
| Test bằng record đều xanh nhưng bố cục thực tế khác | Lẫn kiểm thử logic với kiểm thử thiết bị | Ghi rõ tầng kiểm thử và thử tích hợp cho kết luận về nền tảng |

Bắt đầu điều tra bằng một ca có đầu vào rõ ràng: root nào có focus, loại sự kiện nào, phím nào thuộc hợp đồng, modifier nào được phép, có composition không và ứng dụng có đang hoạt động không. Không cần bật một bộ ghi mọi ký tự của cả trang để trả lời các câu hỏi đó.

## Bài thực hành

Các bài độc lập; mỗi bài bắt đầu từ một bản mới của mẫu hoặc một tập record mới. Không cộng dồn vị trí từ bài trước.

### Bài 1. Phân biệt hai ý nghĩa của cùng vị trí phím

Cho hai record giả lập: `{ key: "q", code: "KeyQ" }` và `{ key: "a", code: "KeyQ" }`. Một lệnh A được mô tả là “nhận ký tự q”; một lệnh B được mô tả là “nhận vị trí KeyQ”.

Viết hai hàm chọn lệnh thuần và lập bảng record nào được nhận. Giải thích vì sao tên lệnh B không nên tự động hiển thị thành “Bấm Q” cho mọi người. Không gắn listener và không cần đổi bàn phím thật.

### Bài 2. Đọc modifier và giới hạn biên

Dùng chính sách của bảng, vị trí ban đầu là 3. Áp dụng riêng từng ca:

1. ArrowLeft, Shift false.
2. ArrowLeft, Shift true.
3. ArrowRight, Shift true.
4. ArrowRight với Ctrl true.
5. End với AltGraph true.
6. Home với mọi modifier false.

Ghi vị trí cuối, lượt được nhận hay bỏ qua và liệu keyup có được phép tạo thêm bước. Kiểm tra cả hai cách đánh số 0–4 và 1–5 để tránh đáp án lệch một đơn vị.

### Bài 3. Thay chính sách repeat mà không phá đường thoát

Trên một bản riêng, thay chính sách để chỉ nhận lượt đầu tiên của mỗi lần giữ mũi tên. Với repeat true của một phím điều hướng thuộc hợp đồng, không di chuyển nhưng vẫn ngăn mặc định liên quan nếu handler đủ điều kiện nhận phím đó.

Xác định vị trí đặt điều kiện repeat. Không đặt ngay đầu handler trước bước nhận diện lệnh, vì khi đó rất dễ bỏ sót chính sách mặc định của những lượt bảng vẫn đang sở hữu. Tab và phím ngoài hợp đồng phải tiếp tục đi theo đường cũ. Viết ca kiểm thử cho lần đầu, repeat, modifier bị loại và Tab.

### Bài 4. Chứng minh đã kết thúc một phiên

Tải mới, nhấn ArrowRight để đến 4, xóa trace rồi gỡ phòng thử. Dùng đọc mã và fixture của bản kiểm thử để xác nhận:

- gọi dispose hai lần không lỗi;
- không còn đăng ký thuộc registry;
- gọi callback cũ theo một fixture không đổi vị trí hay trace vì disposed đã true;
- không có chuỗi ký tự hoặc Event nào được lưu lại;
- việc mount lại, nếu muốn bổ sung, phải là một phiên mới có quyền sở hữu riêng.

Tách “callback được chặn bởi cờ” khỏi “listener đã gỡ”: cần cả hai bằng chứng cho hai trách nhiệm khác nhau. Không dùng việc nút disabled làm bằng chứng duy nhất.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

Hai hàm dưới chỉ đọc record giả lập do đề bài cung cấp, không đăng ký listener:

```js
function acceptsCharacter(record) {
  return record.key === "q";
}

function acceptsPosition(record) {
  return record.code === "KeyQ";
}
```

| Record của đề | Lệnh A theo ký tự | Lệnh B theo vị trí |
| --- | --- | --- |
| key q, code KeyQ | Nhận | Nhận |
| key a, code KeyQ | Bỏ qua | Nhận |

Lệnh A phân biệt đúng chuỗi q viết thường của hợp đồng; nếu sản phẩm muốn không phân biệt hoa/thường thì phải công bố thêm quy tắc ấy. Lệnh B nhận cả hai vì code không nói ký tự của bố cục. Vì vậy nhãn “Bấm Q” không đủ chính xác cho mọi người dùng; dùng mô tả điều khiển theo vị trí cùng khả năng cấu hình hoặc nút thay thế.

### Đáp án bài 2

Mỗi hàng bắt đầu lại ở chỉ số 2, tức vị trí hiển thị 3. Các điều kiện còn lại đều là ca hợp lệ của đề, không có composition và handler nhận được khả năng hủy như trong mẫu.

| Ca | Được nhận? | Chỉ số cuối 0–4 | Vị trí cuối 1–5 |
| --- | --- | --- | --- |
| ArrowLeft, không Shift | Có, bước −1 | 1 | 2 |
| ArrowLeft, có Shift | Có, bước −2 | 0 | 1 |
| ArrowRight, có Shift | Có, bước +2 | 4 | 5 |
| ArrowRight, có Ctrl | Không | 2 | 3 |
| End, có AltGraph | Không | 2 | 3 |
| Home, không modifier | Có, chọn đầu | 0 | 1 |

Cả sáu ca đều không được thêm bước ở keyup. Một keyup hợp lệ chỉ thêm trace, còn modifier bị loại khiến nó không được ghi. Phép chặn miền nằm trong nextPosition, không phải trong giá trị key; cùng một ArrowLeft ở đầu miền có thể là lệnh được nhận nhưng không đổi vị trí.

### Đáp án bài 3

Trong bản riêng, thay toàn bộ onKeyDown bằng bản dưới, không gắn thêm một listener song song:

```js
function onKeyDown(event) {
  if (disposed || event.target !== board) return;
  const command = commandFromKey(event);
  if (!command || !event.cancelable) return;

  event.preventDefault();
  if (!event.defaultPrevented) return;

  if (event.repeat) {
    record(event, "bỏ lặp, giữ vị trí=" + (position + 1));
    return;
  }

  apply(command);
  record(event, "vị trí=" + (position + 1));
}
```

Đây là hàm thay thế bên trong cùng mountKeyboardBoard, dùng các closure đã có, không phải một script độc lập. Điều kiện repeat đặt sau khi xác định quyền nhận lệnh và hủy thành công; lượt lặp được nhận vẫn không cuộn hoặc kích hoạt mặc định ngoài ý muốn, nhưng không đổi vị trí. Bản này áp dụng chính sách bỏ repeat cho cả bốn lệnh của bảng, bao gồm Home/End; nếu chỉ muốn đổi hai mũi tên, thêm điều kiện tên key rõ ràng.

Ca kiểm thử độc lập, đều bắt đầu ở vị trí 3:

| Record của fixture | Vị trí cuối | Cờ hủy do handler | Trace |
| --- | --- | --- | --- |
| ArrowRight, repeat false | 4 | Được đặt | Có, nhận bước |
| ArrowRight, repeat true | 3 | Được đặt | Có, nêu bỏ lặp |
| ArrowRight, repeat true và Ctrl true | 3 | Không bị handler đặt | Không |
| Tab, repeat bất kỳ | 3 | Không bị handler đặt | Không |
| ArrowRight, repeat false, cancelable false | 3 | Không bị handler đặt | Không |

Bảng giả định event chưa bị hủy trước khi vào và fixture thực hiện preventDefault đúng hợp đồng. Với Tab, commandFromKey trả null trước nhánh hủy; đường chuyển focus không bị bản sửa chiếm.

### Đáp án bài 4

Sau ArrowRight ở trang mới, position là 3 trong bộ nhớ, tức hiển thị 4. Xóa trace không đổi position. Lần dispose đầu đặt disposed trước, gỡ tám đăng ký theo đúng target/type/callback/capture, rồi làm rỗng registry và lines. Sáu nút bị vô hiệu hóa và tabindex bị gỡ; vị trí vẫn 4. Lần dispose sau trở về ngay, không gỡ hay đổi UI thêm.

Fixture cần giữ callback và bản ghi đăng ký do chính bản kiểm thử tạo trước khi gỡ. So sánh đủ tám lệnh remove với tám lệnh add; capture của tất cả đều false. Sau đó gọi callback cũ với record giả lập hợp lệ và đối chiếu vị trí/trace không đổi. Điều này kiểm tra cờ chặn độc lập với việc đã gỡ đăng ký, không dựa vào hành vi disabled của trình duyệt.

Sau gỡ, lines rỗng và vùng trace chỉ còn câu thông báo cố định; không có Event hay ký tự tự do được giữ. Những chuỗi nhãn cố định như “Không còn dữ kiện…” không phải lịch sử gõ. Nếu bổ sung mount lại, phải phục hồi trạng thái UI và tạo closure mới trong một lần mount có chủ sở hữu rõ ràng; không gọi lại callback của phiên disposed để “hồi sinh”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng code KeyQ có thể đi với key khác nhau, và khi nào nên chọn key cho điều hướng?
2. event.key là Shift và event.shiftKey trả lời hai câu hỏi nào? Caps Lock có thay thế được điều kiện Shift không?
3. Vì sao bộ đếm từ keydown/keyup không đủ để tái tạo giá trị của một ô nhập?
4. Vì sao bộ lọc IME của mẫu có cả isComposing và nhánh 229 dù keyCode đã lỗi thời?
5. Tại sao keyup của Tab có thể không về cùng board, và trạng thái giữ lâu dài cần thêm đường kết thúc nào?
6. Một fixture cho mọi ca chính sách đều PASS có chứng minh được focus, bàn phím ảo và bộ gõ trên thiết bị đích đều đúng không?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Code theo vị trí quy ước, key theo ý nghĩa/bố cục và modifier. Điều hướng “sang trái” chọn ArrowLeft theo key; điều khiển cố ý theo vị trí mới dùng code và cần nhãn/cấu hình tương ứng.
2. Key hỏi phím của lượt, shiftKey hỏi trạng thái Shift tại lượt. Caps Lock là trạng thái khác; không dùng nó làm bằng chứng Shift đang giữ.
3. Giá trị còn thay đổi qua dán, vùng chọn, bộ gõ và giao diện nhập khác. Nhận văn bản qua tầng input/giá trị điều khiển hoặc model; phím chỉ là một loại tương tác có thể có.
4. Ở một số biên composition, isComposing có thể false dù keydown liên quan bộ gõ; nhánh tương thích 229 xử lý giới hạn đã nêu. Không dùng ngoại lệ này để quay lại ánh xạ toàn bộ phím theo số, và vẫn thử tích hợp với bộ gõ mục tiêu.
5. Tab có thể đổi focus giữa nhấn và nhả. Nếu thiết kế có tập “đang giữ”, phải xóa theo mất focus/ẩn trang và dispose; mẫu lệnh nguyên tử không cần duy trì tập đó.
6. Không. Fixture xác nhận thuật toán với record được cấp, không tái hiện thiết bị, phân phối focus, IME hay cách công nghệ hỗ trợ chuyển phím. Chỉ kết luận về những phần đã thật sự kiểm tra, rồi chạy ca tích hợp phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ từng lệnh chọn theo key hay code; không lấy tên code làm ký tự của mọi bố cục.
- [ ] Modifier được quyết định từ chính lượt; Ctrl/Alt/Meta/AltGraph ngoài hợp đồng không tạo lệnh.
- [ ] Nhánh composition và biên IME được bỏ qua trước thao tác hủy hoặc cập nhật.
- [ ] Listener chỉ nhận vùng được giao; điều khiển con không bị nhận nhầm qua bubbling.
- [ ] Chỉ lệnh hợp lệ được xét cancelable và hủy đồng bộ; nhánh không hủy được không cập nhật.
- [ ] Chính sách repeat được công bố, có ca giữ phím và chặn miền 0–4.
- [ ] Keyup không tạo bước thứ hai và không được giả định luôn quay về root cũ.
- [ ] Tab/Shift + Tab rời vùng được, focus có chỉ dấu và không chiếm tổ hợp trình duyệt.
- [ ] Nút HTML tương đương vẫn thực hiện chức năng, không thêm handler Enter/Space gây lặp.
- [ ] Trace chỉ chứa phím điều hướng trong danh sách, tối đa 12 dòng, không có lưu bền hay gửi mạng.
- [ ] Dispose gỡ đúng tám đăng ký, xóa lịch sử và chặn callback cũ; gọi hai lần không lỗi.
- [ ] Báo cáo kiểm thử tách fixture/logic khỏi các ca bàn phím, focus, IME và công nghệ hỗ trợ thật.

## Kết luận

Một handler bàn phím tốt không phải handler nhận được nhiều phím nhất. Nó biết chính xác lệnh nào thuộc về thành phần, đọc đúng ý nghĩa hoặc vị trí, dùng modifier và repeat theo chính sách, nhường bộ gõ và thao tác native, rồi chấm dứt khi chủ sở hữu kết thúc.

Trong ứng dụng JavaScript ở trình duyệt, hãy giữ các tầng riêng: dữ liệu nhập từ điều khiển, command từ tương tác được nhận, model từ quy tắc ứng dụng và cập nhật DOM từ kết quả hợp lệ. Nhờ vậy cùng một nghiệp vụ có thể phục vụ bàn phím, nút bấm và các cách tương tác khác mà không phải giả lập toàn bộ chuỗi thao tác vật lý.

## Tài liệu tham khảo

- [W3C UI Events: KeyboardEvent](https://www.w3.org/TR/uievents/#interface-keyboardevent): hợp đồng giao diện, location, modifier và thuộc tính cũ; tài liệu UI Events hiện là bản đang phát triển.
- [W3C: KeyboardEvent key Values](https://www.w3.org/TR/uievents-key/): tên phím chuẩn và các giá trị theo nghĩa.
- [W3C: KeyboardEvent code Values](https://www.w3.org/TR/uievents-code/): bảng mã vị trí, không dùng làm phép dịch ký tự.
- [MDN: KeyboardEvent.key](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/key): chuỗi ký tự, Shift, dead key và giá trị không xác định.
- [MDN: KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code): vị trí phím, giới hạn thiết bị và tương thích.
- [MDN: KeyboardEvent.getModifierState()](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/getModifierState): trạng thái modifier và khác biệt nền tảng.
- [MDN: KeyboardEvent.repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat): nhận biết lượt lặp.
- [MDN: KeyboardEvent.isComposing](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/isComposing): quan hệ với phiên composition.
- [MDN: keydown](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event): focus, đích sự kiện và nhánh tương thích IME.
- [MDN: keyup](https://developer.mozilla.org/en-US/docs/Web/API/Element/keyup_event): sự kiện nhả phím và giới hạn mô hình ghép cặp.
- [MDN: input](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event): tầng thay đổi dữ liệu của điều khiển, khác với nhận lệnh phím.
