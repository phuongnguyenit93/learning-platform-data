# Xử lý error và unhandledrejection trên phạm vi ứng dụng

> **Trọng tâm bài học:** Phân chia xử lý lỗi theo quyền sở hữu tác vụ, rồi dùng error và unhandledrejection làm lớp quan sát cấp ứng dụng có phạm vi rõ. **Nguyên tắc cốt lõi:** một tín hiệu được ghi nhận không chứng minh công việc đã phục hồi; dữ liệu báo cáo, vòng đời listener và đường lui của reporter đều phải hữu hạn.

## Mục tiêu học tập

- Phân loại đường xử lý cục bộ, tín hiệu script/tài nguyên và tín hiệu rejection theo phạm vi của adapter.
- Chỉ ra chủ sở hữu của Promise gốc lẫn Promise mới do hàm async hoặc chuỗi xử lý trả về.
- Thiết kế sổ scalar hữu hạn, mã allowlist và tương quan token mà không sao chép reason hay dữ liệu riêng tư.
- Giữ quyền cập nhật và cleanup đúng phiên khi Hủy rồi khởi chạy lại.
- Kiểm chứng đường lui reporter bằng fixture kiểm soát, không tạo sự cố toàn cục thật để thử.
- Báo riêng kết quả logic, tích hợp Window và thao tác bàn phím/AT, không dùng một kết quả để thay cho lớp khác.

Một giao diện có thể xử lý tốt lỗi của nút đang bấm nhưng vẫn bỏ sót Promise do một nhánh khác tạo ra. Ngược lại, gắn listener toàn cục rồi đưa mọi thứ vào một hộp thông báo không tạo ra cơ chế phục hồi đáng tin cậy. Người dùng cần biết tác vụ nào chưa hoàn tất; người phát triển cần biết có đường lỗi nào không còn chủ sở hữu. Hai nhu cầu đó không nên dùng chung một handler khổng lồ.

Bài này thiết kế một lớp quan sát lỗi cho ứng dụng JavaScript chạy trong `Window`. Phòng thực hành hoàn toàn ngoại tuyến: công việc là một timer hữu hạn, kết quả là dữ liệu hư cấu, sổ sự cố chỉ nằm trong bộ nhớ. Các nút mô phỏng không tạo lỗi không được xử lý thật. Chúng chuyển tín hiệu qua một `EventTarget` riêng để kiểm tra chính sách của ứng dụng, không để giả làm bằng chứng về thuật toán báo lỗi của trình duyệt.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết `try/catch/finally`, `async/await`, Promise và cách tháo listener bằng đúng hàm đã đăng ký. Hữu ích nhất là khả năng chỉ ra ai đang sở hữu một Promise và đoạn nào được quyền cập nhật giao diện sau khi tác vụ kết thúc.

Phạm vi không gồm gửi telemetry, tích hợp dịch vụ giám sát, phân tích lỗi khác nguồn hay tự thử lại giao dịch. Đây là nền tảng để bạn xây dựng một hợp đồng xử lý lỗi có thể giải thích và kiểm thử.

## 2. Ba trách nhiệm, ba câu hỏi

Hãy tưởng tượng một trang lập kế hoạch học. Người dùng bấm **Tạo bản tóm tắt**. Dữ liệu có thể chưa hợp lệ, việc tính toán có thể thất bại, và mã của phần hiển thị cũng có thể có lỗi lập trình. Nếu tất cả đều trở thành câu “Đã có lỗi”, người dùng không biết cần làm gì tiếp theo.

Tách thành ba trách nhiệm:

| Trách nhiệm | Câu hỏi cần trả lời | Điều không được tự suy diễn |
| --- | --- | --- |
| Xử lý tại tác vụ | Việc nào thất bại, trạng thái nào phải khôi phục, người dùng có thể thử lại thế nào? | Không biến thất bại thành kết quả rỗng có vẻ thành công. |
| Quan sát cấp ứng dụng | Có tín hiệu lỗi nào đi tới lớp quan sát? Nó thuộc loại nào? | Không đoán rằng tác vụ đã được hoàn tác hoặc đã an toàn để chạy lại. |
| Báo cáo kỹ thuật | Cần bằng chứng tối thiểu nào để điều tra trong phạm vi được phép? | Không tự thu nội dung nhập, token, URL hoặc dữ liệu nghiệp vụ. |

Trong thiết kế của bài, lớp tác vụ (`runJob()` cùng lệnh hủy/kết thúc thuộc lab) sở hữu trạng thái **đang chạy / hoàn tất / thất bại / đã hủy**. Bộ quan sát ghi sổ; nó không mở lại nút cho một tác vụ bất kỳ, không xóa dữ liệu người dùng, không tự tải lại trang.

Đây là một lựa chọn kiến trúc, không phải giới hạn bắt buộc của mọi ứng dụng. Ưu điểm là có thể trả lời rõ: một hàng mới trong sổ sự cố không tự làm thay đổi kết quả của việc đang chạy.

### Lỗi dự kiến và lỗi cần điều tra

Một người dùng chọn một giá trị không hợp lệ thường cần được hướng dẫn sửa ở đúng trường nhập. Một bất biến nội bộ bị phá vỡ thường cần được điều tra. Không nên gửi mọi lần nhập thiếu thành sự cố toàn cục, cũng không nên âm thầm coi mọi lỗi lập trình là tình huống bình thường.

Trong lab, thất bại giả lập có mã cố định `DEMO_JOB_FAILED`. Mã đó được gắn bằng `WeakMap` vào chính đối tượng do lab tạo, chứ không đọc từ thuộc tính `code` của một đối tượng bất kỳ. Một giá trị không được lab nhận diện sẽ được phân loại `UNKNOWN_FAILURE`, bất kể nó là chuỗi, `null`, `Error`, hay một đối tượng khác.

### Sơ đồ quyết định của lớp ứng dụng

Sơ đồ mô tả hợp đồng lab, không mô phỏng lịch thông báo của host:

```mermaid
flowchart TD
  A["Nhận kết quả hoặc tín hiệu"] --> B{"Đường do ai sở hữu?"}
  B -->|"Tác vụ cục bộ"| C["await tại ranh giới tác vụ"]
  C --> D{"Phiên còn quyền cập nhật?"}
  D -->|"Không"| E["Bỏ ghi UI từ phiên cũ"]
  D -->|"Có và thành công"| F["Công bố kết quả tác vụ"]
  D -->|"Có và thất bại"| G["Thông báo chưa hoàn tất và ghi mã cho phép"]
  B -->|"Bus mô phỏng hoặc Window adapter"| H{"Tín hiệu handled?"}
  H -->|"Có"| I{"Token còn hàng trong sổ?"}
  I -->|"Có"| J["Đổi thành handler-added, không đổi kết quả tác vụ"]
  I -->|"Không"| K["Không tạo lại hàng đã bỏ"]
  H -->|"Không"| L["Phân loại mã và ghi tối đa tám hàng"]
  G --> L
  L --> M{"Bộ render sổ hoạt động?"}
  M -->|"Có"| N["Hiển thị scalar, giữ chẩn đoán mặc định"]
  M -->|"Không"| O["Tăng bộ đếm sức khỏe, kết thúc đường lui"]
```

Tác vụ thành công không cần đi qua reporter; reporter gặp lỗi cũng không được tự gọi lại chính đường ghi vô hạn. Nhánh handled chỉ cập nhật bằng chứng tương quan còn giữ được.

## 3. Hiểu các tín hiệu mà không biến chúng thành bộ phục hồi

### error và đối tượng sự kiện

HTML định nghĩa đường báo exception và giao diện `ErrorEvent`; `unhandledrejection` và `rejectionhandled` là đường theo dõi Promise riêng. Những sự kiện này là thông tin quan sát ở cấp global, không phải lệnh tiếp tục câu lệnh đã bị gián đoạn. Việc có đủ dữ liệu lỗi hay không còn phụ thuộc môi trường và chính sách bảo vệ của trình duyệt. Không thiết kế hệ thống dựa trên giả định mọi tín hiệu đều có stack đầy đủ. [WHATWG HTML: lỗi script và Promise](https://html.spec.whatwg.org/multipage/webappapis.html#runtime-script-errors).

Tên `error` còn xuất hiện ở tài nguyên. Lab dùng listener capture trên `window`: khi nhận `ErrorEvent` có đích `window`, adapter đi vào nhánh lỗi script; tín hiệu `error` khác đích được ghi bằng mã `RESOURCE_SIGNAL`. Nó không đọc đường dẫn ảnh, script hoặc nội dung của phần tử đích. Đây là phân loại thực dụng cho trang lab, không phải taxonomy đủ cho mọi API có sự kiện `error`.

Nếu một thư viện có `EventTarget` riêng phát tên `error` nhưng không nằm trên đường sự kiện tới `window`, listener của trang không tự nhận được. Với Worker, iframe và realm khác, phải thiết kế đường tích hợp riêng; “toàn cục” trong bài nghĩa là global `Window` hiện tại.

### Promise bị reject chưa đồng nghĩa với sự cố toàn cục

ECMAScript phân biệt Promise bị reject và việc Promise đã có handler. Host nhận hook để theo dõi thay đổi đó. Trình duyệt cung cấp các sự kiện tương ứng theo mô hình HTML; không có quy tắc “cứ reject là lập tức phát unhandledrejection ngay tại dòng reject”. [ECMAScript: HostPromiseRejectionTracker](https://tc39.es/ecma262/#sec-hostpromiserejectiontracker).

Bạn thường đã có đủ ngữ cảnh để xử lý ngay:

```js
async function createSummary() {
  try {
    const summary = await buildOwnedSummary();
    showSummary(summary);
  } catch (reason) {
    showTaskFailure();
    recordKnownTaskFailure(reason);
  } finally {
    releaseTaskControls();
  }
}
```

Đây là đoạn giải thích trách nhiệm, không phải chương trình độc lập; các hàm tên miền phải do ứng dụng cung cấp. Nếu `showTaskFailure()` hoặc `releaseTaskControls()` cũng có thể ném, Promise trả về từ `createSummary()` vẫn cần chủ sở hữu ở ngoài. Chữ `async` không tự cung cấp tầng bảo vệ đó.

### rejectionhandled không phải nút “đã sửa xong”

Khi một Promise từng được thông báo rồi mới có handler, ứng dụng có thể nhận tín hiệu `rejectionhandled`. Lab đổi trạng thái hàng đã biết từ `observed` sang `handler-added`. Nó không đổi thành `recovered`, không cộng vào số tác vụ thành công và không xóa bằng chứng ban đầu. [MDN: rejectionhandled](https://developer.mozilla.org/en-US/docs/Web/API/Window/rejectionhandled_event). Handler mới có thể chỉ ghi log, hoặc bản thân chuỗi Promise tiếp theo còn có thể thất bại. [WHATWG HTML: theo dõi rejection](https://html.spec.whatwg.org/multipage/webappapis.html#unhandled-promise-rejections).

### Không thay hành vi mặc định để “bảng điều khiển sạch hơn”

Code của bài không gọi `preventDefault()` trên tín hiệu trình duyệt và không trả `true` từ một `window.onerror`. Listener toàn cục không gắn `catch` vào mọi Promise nó thấy. Việc ghi thêm một hàng vào sổ không phải lý do để che thông tin mặc định của môi trường phát triển.

Đặc biệt, quy ước trả về của thuộc tính `onerror` không giống listener đăng ký bằng `addEventListener`. Không chuyển một mẫu từ API này sang API kia chỉ vì tên hàm giống nhau. Lab dùng duy nhất `addEventListener` để tránh chiếm một ô handler dùng chung. [MDN: hợp đồng của sự kiện Window error](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event).

## 4. Ranh giới try/catch và quyền sở hữu Promise

### Ranh giới đồng bộ

`try/catch` làm rõ nơi bạn quyết định xử lý một exception. Nhưng một callback được hẹn chạy sau có lượt gọi riêng. Đừng đặt `try` quanh lời đăng ký timer rồi kết luận nó sẽ bắt mọi exception của callback.

Với event listener, exception do listener ném được báo theo đường mà nền tảng định nghĩa, không tự trở thành giá trị trả về của `dispatchEvent()`. Vì vậy, bắt exception quanh việc phát sự kiện không thay cho thiết kế listener đáng tin cậy. [WHATWG DOM: gọi listener](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke).

Với Promise, cần theo cả nhánh bạn đang tạo. Một `then` có thể trả Promise mới; `finally` cũng không phải nơi chuyển thất bại thành thành công. Sơ đồ trách nhiệm hữu ích hơn khẩu hiệu “thêm catch ở cuối”:

- Hàm tạo công việc trả một Promise có hợp đồng rõ.
- Hàm tác vụ `await` Promise đó và xử lý thất bại có ngữ cảnh.
- Điểm khởi chạy tác vụ sở hữu Promise do chính hàm tác vụ trả về.
- Bộ quan sát toàn cục là lưới nhận biết phần chưa được xử lý đúng, không là đường chạy thành công thông thường.

Không dùng `void someAsyncFunction()` như bằng chứng đã xử lý rejection. `void` bỏ giá trị biểu thức; nó không thêm handler.

### Đừng báo trùng bằng cách bắt, báo rồi ném lại vô điều kiện

Một lỗi đã có thông báo tác vụ có thể được ghi một lần ở ranh giới sở hữu. Nếu bắt nó để thêm ngữ cảnh rồi ném lại, hãy thống nhất tầng nào chịu trách nhiệm ghi. Nếu mọi tầng đều ghi rồi ném, ba hàng không nhất thiết là ba sự cố độc lập.

Lab không giải quyết dedup của toàn hệ thống. Nó chỉ gộp tín hiệu rejection có cùng token trong phiên quan sát, và dùng id tăng dần cho các hàng còn lại. Không dùng `message` làm khóa, vì hai tác vụ khác nhau có thể có cùng lời nhắn. Cũng không coi hai đối tượng `Error` khác nhau là cùng lỗi chỉ vì tên giống nhau.

## 5. Hợp đồng dữ liệu của sổ sự cố

Trước khi viết handler, chốt những gì được giữ lại. Sổ lab chứa tối đa 8 hàng, mỗi hàng chỉ có các giá trị sau:

| Field | Miền giá trị | Ý nghĩa |
| --- | --- | --- |
| `id` | Số nguyên tăng dần trong lần mở lab | Định danh hiển thị, không phải mã toàn cục. |
| `source` | `task`, `fixture`, `browser` | Bằng chứng đến từ xử lý cục bộ, mô phỏng riêng hay listener trình duyệt. |
| `kind` | `task`, `script`, `resource`, `rejection` | Nhánh adapter của bài. |
| `code` | Một trong ba mã cố định | Không chứa nội dung nguyên gốc của exception. |
| `state` | `recorded`, `observed`, `handler-added` | Trạng thái quan sát, không phải trạng thái phục hồi. |
| `count` | 1 đến 99 | Số tín hiệu cùng token được gộp trong hàng. |

Không lưu `event`, Promise, `reason`, `Error`, stack, filename, số dòng, thời gian thực, nội dung DOM hay giá trị select. Promise/token chỉ là khóa của `WeakMap` để liên hệ một tín hiệu đến sau; nó không được chép vào hàng và không được serialize.

Giới hạn 8 hàng không chứng minh đã giải quyết mọi vấn đề bộ nhớ của ứng dụng. Nó chỉ là bất biến dung lượng của mảng sổ. Sau khi một hàng bị đẩy ra, tín hiệu handled của nó không được tạo lại thành hàng mới. **Xóa sổ** cũng tạo chỉ mục `WeakMap` mới; một tín hiệu handled cũ không khôi phục dữ liệu đã xóa.

### Bộ báo cáo cũng có thể hỏng

Nếu render sổ ném exception, việc ném tiếp ngay trong handler toàn cục dễ tạo đường lỗi lặp. Lab dùng chốt tái nhập và bộ đếm lỗi bộ ghi. Khi bộ ghi gặp lỗi, nó chỉ cố cập nhật một dòng sức khỏe bằng số, không ghi lại chính exception ấy vào sổ.

Đây là đường lui nhỏ có chủ ý: giữ nguyên chẩn đoán mặc định của trình duyệt, không thêm mạng, không tạo Promise bị reject và không thử lại vô hạn. Một hệ thống thật cần thiết kế, thử nghiệm và xin phép riêng cho nơi nhận báo cáo.

## 6. Ví dụ hoàn chỉnh: phòng thực hành lỗi có chủ sở hữu

### Dữ kiện và tiêu chí đầu ra của sản phẩm mẫu

Mở một phiên mới: sổ rỗng, Window observer tắt, không có job. Ba mục là kết quả cố định của job thành công; tám là trần số hàng và 99 là trần count của một token. Đây là số liệu cấu hình lab, không phải số liệu hiệu năng hay thống kê sự cố thật.

| Ca độc lập từ trạng thái sạch | Đầu ra phải đối chiếu | Vì sao thiết kế như vậy |
| --- | --- | --- |
| Chạy với lựa chọn thất bại | Một hàng task/task/DEMO_JOB_FAILED/recorded; UI nói chưa hoàn tất và cho thử lại. | Ranh giới tác vụ còn ngữ cảnh để trả lại quyền điều khiển. |
| Mô phỏng script khi observer tắt | Một hàng fixture/script; kết quả job không bị thay đổi. | Bus riêng kiểm tra chính sách mà không cần sự cố native. |
| Rejection fixture rồi handled | Cùng id chuyển observed sang handler-added, count không tăng chỉ vì handled. | Thêm handler là mốc quan sát, không là lần thực thi thành công mới. |
| Xóa sổ rồi handled token cũ | Sổ vẫn rỗng; fixture báo không còn hàng khớp. | Xóa chỉ mục phải có hiệu lực, không khôi phục dữ liệu đã bỏ. |
| Hủy rồi Chạy lại trước continuation cũ | Current mới vẫn giữ nút Hủy; UI không bị finally cũ mở lại. | Danh tính job quyết định quyền ghi, không phải thứ tự callback đến. |

Ba quyết định cần giữ khi thay đổi sản phẩm là **task owns outcome**, **observer owns only evidence** và **reporter owns a small permitted record**. Ngoại lệ reporter hỏng có đường sức khỏe riêng; nó không đổi nhãn job thành thành công và không chứng minh hàng đã render. Các bước thử chi tiết còn ở ma trận phần 8.

Lưu toàn bộ khối sau thành `app-error-observation.html`, rồi mở tệp trong trình duyệt. Không cần thư viện hoặc máy chủ. Mọi nhãn, mã lỗi và dữ liệu đều do lab định nghĩa. Trang không gửi mạng và không dùng storage.

**Các điều khiển chính:**

- Công việc cục bộ có hai kết quả giả định: thành công hoặc thất bại. Nó luôn có handler.
- Nút mô phỏng script chỉ phát một tín hiệu ứng dụng trên bus riêng.
- Hai nút rejection/handled mô phỏng hai lần quan sát của cùng một token. Token là đối tượng thường, không phải một Promise đang bị bỏ quên.
- Nút quan sát trình duyệt chỉ gắn/tháo listener thật; lab không cố tạo sự cố không được xử lý trên `window`.
- **Kết thúc lab** là thao tác cuối, tháo listener và hủy việc thuộc lab. Muốn chạy lại sau đó, nạp lại trang.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát lỗi ứng dụng ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui; max-width: 64rem; margin: 2rem auto;
      padding: 0 1rem; color: #183047; background: #fff; }
    fieldset { margin-block: 1rem; border: 1px solid #526b81; }
    button, select { font: inherit; margin: .3rem; padding: .4rem .65rem; }
    :focus-visible { outline: 3px solid #7b2d00; outline-offset: 3px; }
    li { border-block-end: 1px solid #c7d1d9; padding-block: .4rem; }
    code { overflow-wrap: anywhere; }
    .note { padding: .7rem; border-inline-start: .3rem solid #235f8e; }
  </style>
</head>
<body>
  <h1>Quan sát lỗi, không đoán phục hồi</h1>
  <p class="note">Dữ liệu hư cấu, chỉ trong bộ nhớ. Các nút mô phỏng dùng
    bus riêng, không tạo lỗi toàn cục thật và không chứng minh lịch báo lỗi native.</p>

  <fieldset>
    <legend>Tác vụ có chủ sở hữu</legend>
    <label for="outcome">Kết quả giả định</label>
    <select id="outcome">
      <option value="ok">Thành công</option>
      <option value="fail">Thất bại có mã đã biết</option>
    </select>
    <button id="start" type="button">Chạy công việc cục bộ</button>
    <button id="cancel" type="button" disabled>Hủy công việc cục bộ</button>
    <p id="task-state">Chưa chạy.</p>
  </fieldset>

  <fieldset>
    <legend>Tín hiệu mô phỏng, không phải sự kiện báo lỗi native</legend>
    <button id="script-fixture" type="button">Mô phỏng lỗi script</button>
    <button id="reject-fixture" type="button">Mô phỏng rejection chưa xử lý</button>
    <button id="handled-fixture" type="button" disabled>Mô phỏng thêm handler muộn</button>
    <p id="fixture-state">Chưa có token mô phỏng.</p>
  </fieldset>

  <fieldset>
    <legend>Vòng đời bộ quan sát</legend>
    <button id="monitor" type="button">Bật quan sát Window</button>
    <button id="clear" type="button">Xóa sổ sự cố</button>
    <button id="destroy" type="button">Kết thúc lab</button>
    <p id="monitor-state">Bộ quan sát Window đang tắt.</p>
    <p id="health">Bộ ghi chưa gặp lỗi nội bộ.</p>
  </fieldset>

  <p id="announcement" role="status" aria-atomic="true"></p>
  <h2>Sổ tối đa 8 hàng</h2>
  <p>handler-added chỉ nghĩa là nhận tín hiệu có handler đến sau, không nghĩa là tác vụ thành công.</p>
  <ol id="issues"></ol>

  <script>
    (() => {
      "use strict";
      const $ = (id) => document.getElementById(id);
      const ui = {
        outcome: $("outcome"), start: $("start"), cancel: $("cancel"),
        task: $("task-state"), script: $("script-fixture"),
        reject: $("reject-fixture"), handled: $("handled-fixture"),
        fixture: $("fixture-state"), monitor: $("monitor"),
        monitorState: $("monitor-state"), clear: $("clear"),
        destroy: $("destroy"), health: $("health"),
        announcement: $("announcement"), issues: $("issues")
      };
      const bus = new EventTarget();
      const disposers = [];
      const allowedCodes = new Set([
        "DEMO_JOB_FAILED", "RESOURCE_SIGNAL", "UNKNOWN_FAILURE"
      ]);
      const reasonCodes = new WeakMap();
      let byToken = new WeakMap();
      let rows = [];
      let nextId = 1;
      let current = null;
      let fixtureToken = null;
      let observing = false;
      let disposed = false;
      let recording = false;
      let recorderFailures = 0;

      function isObject(value) {
        return (typeof value === "object" && value !== null) ||
          typeof value === "function";
      }
      function knownFailure() {
        const error = new Error("Lỗi công việc hư cấu của lab");
        reasonCodes.set(error, "DEMO_JOB_FAILED");
        return error;
      }
      function classify(reason) {
        return isObject(reason)
          ? reasonCodes.get(reason) ?? "UNKNOWN_FAILURE"
          : "UNKNOWN_FAILURE";
      }
      function announce(text) {
        ui.announcement.textContent = text;
      }
      function noteRecorderFailure() {
        recorderFailures = Math.min(recorderFailures + 1, 999);
        try {
          ui.health.textContent = `Số lần bộ ghi gặp lỗi nội bộ: ${recorderFailures}.`;
        } catch {
          // Không tạo báo cáo đệ quy nếu đường lui tối thiểu cũng hỏng.
        }
      }
      function renderRows() {
        const nodes = rows.map((row) => {
          const li = document.createElement("li");
          li.textContent = `#${row.id} | ${row.source} | ${row.kind} | ` +
            `${row.code} | ${row.state} | số tín hiệu ${row.count}`;
          return li;
        });
        ui.issues.replaceChildren(...nodes);
      }
      function record(source, kind, code, token = null) {
        if (disposed) return null;
        if (recording) {
          noteRecorderFailure();
          return null;
        }
        recording = true;
        try {
          const key = isObject(token) ? token : null;
          let row = kind === "rejection" && key ? byToken.get(key) : null;
          if (row && rows.includes(row)) {
            row.count = Math.min(row.count + 1, 99);
          } else {
            row = {
              id: nextId++, source, kind,
              code: allowedCodes.has(code) ? code : "UNKNOWN_FAILURE",
              state: kind === "rejection" ? "observed" : "recorded",
              count: 1
            };
            rows.push(row);
            if (rows.length > 8) rows.shift();
            if (kind === "rejection" && key) byToken.set(key, row);
          }
          renderRows();
          return row;
        } catch {
          noteRecorderFailure();
          return null;
        } finally {
          recording = false;
        }
      }
      function markHandled(token) {
        if (disposed || !isObject(token)) return false;
        try {
          const row = byToken.get(token);
          if (!row || !rows.includes(row)) return false;
          row.state = "handler-added";
          renderRows();
          return true;
        } catch {
          noteRecorderFailure();
          return false;
        }
      }
      function onWindowError(event) {
        if (!observing || disposed) return;
        try {
          if (event.target === window && event instanceof ErrorEvent) {
            record("browser", "script", classify(event.error));
          } else if (event.target !== window) {
            record("browser", "resource", "RESOURCE_SIGNAL");
          }
        } catch {
          noteRecorderFailure();
        }
        // Không preventDefault, không trả quy ước onerror, không đọc URL/stack.
      }
      function onUnhandled(event) {
        if (!observing || disposed) return;
        try {
          record("browser", "rejection", classify(event.reason), event.promise);
        } catch {
          noteRecorderFailure();
        }
        // Không gắn catch vào Promise của nơi khác.
      }
      function onHandled(event) {
        if (!observing || disposed) return;
        try {
          markHandled(event.promise);
        } catch {
          noteRecorderFailure();
        }
      }
      function setObserving(next) {
        if (next === observing || (disposed && next)) return;
        if (next) {
          window.addEventListener("error", onWindowError, true);
          window.addEventListener("unhandledrejection", onUnhandled);
          window.addEventListener("rejectionhandled", onHandled);
        } else {
          window.removeEventListener("error", onWindowError, true);
          window.removeEventListener("unhandledrejection", onUnhandled);
          window.removeEventListener("rejectionhandled", onHandled);
        }
        observing = next;
        ui.monitor.textContent = next ? "Tắt quan sát Window" : "Bật quan sát Window";
        ui.monitorState.textContent = next
          ? "Bộ quan sát Window đang bật; lab không tự tạo sự cố native."
          : "Bộ quan sát Window đang tắt.";
      }
      function onFixture(event) {
        if (disposed) return;
        const detail = event.detail; // Chỉ bus riêng do lab sở hữu phát tín hiệu này.
        if (detail.kind === "script") {
          record("fixture", "script", classify(detail.reason));
        } else if (detail.kind === "rejection") {
          record("fixture", "rejection", classify(detail.reason), detail.token);
        } else if (detail.kind === "handled") {
          const matched = markHandled(detail.token);
          ui.fixture.textContent = matched
            ? "Đã đổi hàng mô phỏng thành handler-added, không phải recovered."
            : "Không còn hàng khớp: có thể đã xóa hoặc bị đẩy khỏi sổ.";
        }
      }
      function emitFixture(detail) {
        bus.dispatchEvent(new CustomEvent("lab-signal", {
          detail: Object.freeze(detail)
        }));
      }
      function makeOwnedJob(mode) {
        let settled = false;
        let timer = null;
        let resolveJob;
        const promise = new Promise((resolve, reject) => {
          resolveJob = resolve;
          timer = setTimeout(() => {
            timer = null;
            if (settled) return;
            settled = true;
            if (mode === "fail") reject(knownFailure());
            else resolve({ kind: "ok", total: 3 });
          }, 250);
        });
        return {
          promise,
          cancel() {
            if (settled) return;
            settled = true;
            if (timer !== null) clearTimeout(timer);
            timer = null;
            resolveJob({ kind: "cancelled" });
          }
        };
      }
      function renderControls() {
        ui.start.disabled = disposed || current !== null;
        ui.cancel.disabled = disposed || current === null;
      }
      async function runJob() {
        if (disposed || current !== null) return;
        const mode = ui.outcome.value;
        if (mode !== "ok" && mode !== "fail") {
          ui.task.textContent = "Chọn lại một kết quả giả định hợp lệ.";
          return;
        }
        const job = makeOwnedJob(mode);
        current = job;
        renderControls();
        ui.task.textContent = "Đang chạy công việc cục bộ hữu hạn.";
        try {
          const result = await job.promise;
          if (disposed || current !== job) return;
          if (result.kind === "ok") {
            ui.task.textContent = `Hoàn tất bản tóm tắt hư cấu: ${result.total} mục.`;
            announce("Công việc cục bộ hoàn tất với 3 mục hư cấu.");
          }
        } catch (reason) {
          if (disposed || current !== job) return;
          record("task", "task", classify(reason));
          ui.task.textContent = "Công việc chưa hoàn tất. Có thể chọn lại và thử lại.";
          announce("Công việc cục bộ chưa hoàn tất; dữ liệu chưa được gửi đi đâu.");
        } finally {
          if (current === job) {
            current = null;
            renderControls();
          }
        }
      }
      function cancelJob() {
        const old = current;
        current = null; // Thu hồi quyền cập nhật trước khi giải quyết Promise cũ.
        if (old) old.cancel();
        renderControls();
        return old !== null;
      }
      function startOwnedTask() {
        // Điểm khởi chạy còn sở hữu Promise do chính runJob trả về.
        runJob().catch(() => {
          const old = current;
          current = null;
          try { if (old) old.cancel(); } catch { /* Không ném từ đường lui. */ }
          noteRecorderFailure();
          try { renderControls(); } catch { /* Giữ đường lui hữu hạn. */ }
          // Không thu reason không rõ nguồn hoặc cố gọi lại reporter đã hỏng.
        });
      }
      function listen(target, type, handler, options) {
        target.addEventListener(type, handler, options);
        disposers.push(() => target.removeEventListener(type, handler, options));
      }
      function destroy() {
        if (disposed) return;
        setObserving(false);
        cancelJob();
        disposed = true;
        fixtureToken = null;
        byToken = new WeakMap();
        for (const remove of disposers.splice(0).reverse()) remove();
        for (const control of [ui.start, ui.cancel, ui.outcome, ui.script,
          ui.reject, ui.handled, ui.monitor, ui.clear, ui.destroy]) {
          control.disabled = true;
        }
        ui.task.textContent = "Lab đã kết thúc. Nạp lại trang để tạo phiên mới.";
        announce("Đã kết thúc lab và tháo các listener thuộc lab.");
      }

      listen(bus, "lab-signal", onFixture);
      listen(ui.start, "click", startOwnedTask);
      listen(ui.cancel, "click", () => {
        if (cancelJob()) {
          ui.task.textContent = "Đã hủy công việc cục bộ.";
          announce("Đã hủy công việc cục bộ.");
        }
      });
      listen(ui.script, "click", () => {
        emitFixture({ kind: "script", reason: knownFailure() });
        ui.fixture.textContent = "Đã ghi tín hiệu script mô phỏng trên bus riêng.";
      });
      listen(ui.reject, "click", () => {
        fixtureToken = {}; // Token tương quan; không phải Promise bị reject.
        emitFixture({ kind: "rejection", token: fixtureToken, reason: knownFailure() });
        ui.handled.disabled = false;
        ui.fixture.textContent = "Đã tạo token mô phỏng mới. Có thể mô phỏng handler đến sau.";
      });
      listen(ui.handled, "click", () => {
        if (fixtureToken) emitFixture({ kind: "handled", token: fixtureToken });
      });
      listen(ui.monitor, "click", () => {
        setObserving(!observing);
        announce(observing ? "Đã bật quan sát Window." : "Đã tắt quan sát Window.");
      });
      listen(ui.clear, "click", () => {
        rows = [];
        byToken = new WeakMap();
        try { renderRows(); } catch { noteRecorderFailure(); }
        announce("Đã xóa các hàng trong sổ; không thay đổi kết quả công việc.");
      });
      listen(ui.destroy, "click", destroy);
      listen(window, "pagehide", destroy, { once: true });
      renderControls();
    })();
  </script>
</body>
</html>
```

## 7. Đọc lab theo các bất biến

### 7.1. Thất bại cục bộ có chủ sở hữu

`makeOwnedJob()` chỉ làm một việc hữu hạn. Nhánh thành công trả ba mục hư cấu; nhánh thất bại reject bằng đối tượng do lab tạo. `runJob()` nhận Promise đó ngay và có `catch`. Khi chọn thất bại, điều cần đối chiếu là một hàng nguồn `task`, trạng thái tác vụ chưa hoàn tất và nút Chạy được dùng lại. Không chờ `unhandledrejection` để hoàn thành nhánh này.

`startOwnedTask()` còn nhận Promise do `runJob()` trả về. Terminal catch ở đây là đường lui cho lỗi của chính phần điều phối, không phải nơi áp dụng lại nghiệp vụ. Nó không gửi `reason`, không tự thử lại và không gọi lại bộ báo cáo phức tạp.

### 7.2. Hủy phải giải quyết cả việc chờ và quyền cập nhật

`cancelJob()` đặt `current = null` trước khi gọi `old.cancel()`. Hàm cancel của job clear timer khi còn chờ và resolve bằng kết quả `cancelled`. Vì thế continuation của `await` có thể kết thúc, nhưng điều kiện `current !== job` ngăn nó ghi trạng thái đè lên phiên mới.

Chỉ clear timer mà để Promise chờ mãi sẽ làm luồng `await` không có đường kết thúc. Chỉ thêm token mà để timer chạy cũng chưa dọn công việc thuộc lab. Hai lớp phục vụ hai câu hỏi khác nhau.

Nhánh `finally` chỉ mở lại điều khiển nếu phiên đó vẫn là `current`. Bạn có thể Hủy rồi bấm Chạy ngay; finally cũ không được tháo trạng thái bận của job mới.

### 7.3. Bộ quan sát không sửa kết quả tác vụ

`onWindowError`, `onUnhandled` và `onHandled` không động tới `current`. Hàng lỗi từ một vùng khác không thể tự xác định job của nút Chạy đang an toàn hay thất bại. Ngược lại, Xóa sổ không giải quyết công việc đang chạy và không đổi số mục đã hoàn tất.

Đây cũng là lý do không nên mặc định tự tải lại trang khi nhận bất kỳ lỗi toàn cục nào. Trong một ứng dụng thật, tải lại có thể làm mất thao tác chưa được lưu hoặc lặp một hành động. Lab không có dữ kiện để quyết định thay người dùng.

### 7.4. Chỉ lấy mã đã biết, không diễn giải đối tượng lạ

`classify()` không gọi `String(reason)`, `JSON.stringify(reason)`, không đọc `message`, `name`, `stack` hoặc `cause`. Nó không duyệt object, nên không cần tin rằng getter của object đó vô hại. Theo hợp đồng lab, chỉ object/function được truyền làm khóa vào `WeakMap`; các giá trị khác đi thẳng tới `UNKNOWN_FAILURE`. Đây là chính sách phân loại của lab, không phải mô tả toàn bộ miền khóa mà mọi phiên bản ECMAScript hỗ trợ.

Đổi cách tạo một lỗi hư cấu không được làm tăng lượng dữ liệu thu thập. Nếu muốn thêm mã miền khác, hãy tạo một factory thuộc ứng dụng, thêm mã vào allowlist và viết ca đối chiếu cho factory đó. Không thêm một nhánh “nếu không biết thì gửi nguyên reason”.

Cách này cố ý đánh đổi chiều sâu chẩn đoán lấy phạm vi dữ liệu rất nhỏ. Nó phù hợp với lab; một sản phẩm muốn giữ stack đã khử nhạy cảm phải có hợp đồng và kiểm thử riêng, không lấy ví dụ này làm sự chấp thuận thu thập tự động.

### 7.5. Token không xuất hiện trong hàng hiển thị

`byToken` nối token với hàng cho trường hợp rejection. Hàng chỉ có scalar thuộc miền nội bộ. Khi gộp cùng token, `count` có trần 99. Khi vượt 8 hàng, hàng cũ bị bỏ. Một token còn trỏ tới hàng đã bỏ không đủ để `markHandled` khôi phục nó, vì hàm kiểm tra `rows.includes(row)`.

Xóa sổ thay `WeakMap`, nhưng không đặt lại `nextId`. Hàng mới không tái dùng số vừa xóa, giúp đối chiếu bằng mắt trong phiên lab. Đây không phải định danh bền vững sau khi nạp lại trang.

### 7.6. Chính sách vòng đời phải được công bố

Gắn Window listener là hành động riêng; bật nhiều lần không được nhân đôi callback. Tháo capture listener `error` phải dùng cùng giá trị capture. `destroy()` idempotent: gọi lại không làm thêm việc.

Lab chọn kết thúc khi nhận `pagehide`. Điều đó làm phiên lab trở thành terminal cả khi trình duyệt có thể lưu trang trong back/forward cache. Nếu quay lại mà thấy lab đã kết thúc, nạp lại để mở phiên mới. Một ứng dụng thực muốn tiếp tục sau `pageshow` cần thiết kế resume riêng. Không áp dụng nguyên xi chính sách terminal của phòng thực hành cho mọi trang.

## 8. Các tình huống biên cần quyết định trước

| Đầu vào hoặc hành động | Kết quả theo hợp đồng lab | Điều không được kết luận |
| --- | --- | --- |
| Chọn thành công rồi Chạy | Một kết quả ba mục; không thêm hàng sự cố. | Không chứng minh mọi tác vụ đều không lỗi. |
| Chọn thất bại rồi Chạy | Một hàng nguồn task, công việc chưa hoàn tất, có thể thử lại. | Không cần phát unhandledrejection. |
| Hủy trước khi timer hoàn tất | Timer thuộc job được clear, Promise được settle, UI báo đã hủy. | Không đồng nghĩa hủy được tác vụ tùy ý ở nơi khác. |
| Hủy rồi lập tức Chạy mới | Kết quả/cleanup cũ không chiếm quyền phiên mới. | Không chứng minh lịch timer native cụ thể. |
| Mô phỏng script khi Window observer tắt | Vẫn có hàng fixture, vì bus riêng vẫn hoạt động. | Không phải window error listener đã chạy. |
| Mô phỏng rejection rồi handled | Cùng hàng đổi sang handler-added. | Không phải Promise thật đã phục hồi. |
| Xóa sổ giữa rejection fixture và handled | Handled không tìm thấy hàng và không khôi phục nó. | Không phải đã ngăn mọi sự cố tương lai. |
| Tạo hơn 8 hàng | Chỉ giữ 8 hàng mới nhất. | Không phải máy đo toàn bộ bộ nhớ. |
| Tín hiệu Window có reason lạ | Mã UNKNOWN_FAILURE, không thu nội dung lạ. | Không đoán tên lỗi từ chuỗi. |
| Bộ render sổ gặp lỗi | Tăng bộ đếm sức khỏe và kết thúc đường báo cáo đó. | Không báo cáo lặp vô hạn chính lỗi reporter. |
| Tắt/bật Window nhiều lần | Mỗi sự kiện thật phù hợp đi qua một bộ listener của lab. | Không bao phủ iframe/Worker. |
| Kết thúc lab trong khi job đang chờ | Hủy việc thuộc lab, tháo listener, khóa các điều khiển. | Không thể tiếp tục bằng nút Chạy mà không mở phiên mới. |

Bảng này là các kỳ vọng để kiểm tra. Nó không phải bản ghi đã chạy trên một trình duyệt cụ thể.

## 9. Từ quan sát đến báo cáo có ích

### Không dùng một nhãn PASS cho mọi tầng

Một kiểm thử hàm `classify()` có thể xác nhận object không được biết đi vào mã mặc định. Nó không xác nhận trình duyệt sẽ phát `ErrorEvent` trong mọi tình huống. Một kiểm thử bus riêng có thể xác nhận hàng đổi trạng thái khi gọi `markHandled`. Nó không xác nhận thời điểm native `rejectionhandled`. Nhãn nguồn `browser` chỉ nói tín hiệu đi qua adapter Window; nó không kiểm định tính xác thực của sự kiện. Mã cùng trang vẫn có thể phát sự kiện tổng hợp. Lab không dùng nhãn này như một chứng nhận `isTrusted`.

Tách ít nhất ba lớp:

1. **Logic ứng dụng:** mã allowlist, giới hạn số hàng, token matching, không ghi lại hàng đã xóa, cancel/finally ownership.
2. **Tích hợp trình duyệt:** gắn/tháo listener, kiểu/đích sự kiện thật trong phạm vi kiểm tra, lịch quan sát có ghi môi trường.
3. **Trải nghiệm thao tác:** Tab/Shift+Tab, nhãn nút, focus, nội dung status và công nghệ hỗ trợ trong tổ hợp cụ thể.

Trong bài này, code và ma trận là tài liệu thực hành. Không có tuyên bố đã chạy trình duyệt thật, đã quan sát cơ chế báo lỗi native hoặc đã thử trình đọc màn hình. Việc bộ mock cung cấp một đối tượng có `reason`/`promise` không làm nó trở thành sự kiện native.

### Một phiếu ghi nhận đủ để người khác kiểm tra

Khi có điều kiện chạy tích hợp, ghi những thông tin không nhạy cảm:

- Phiên bản tệp lab và trình duyệt/hệ điều hành đã dùng.
- Trạng thái đầu: sổ đã xóa hay còn hàng, observer bật/tắt, có job đang chạy không.
- Chuỗi hành động bằng nhãn nút và giá trị hư cấu.
- Kết quả dự kiến của lab và kết quả thực tế nhìn thấy.
- Loại bằng chứng: fixture, listener trình duyệt, DOM, bàn phím hay AT.
- Phần chưa thử và giới hạn không được suy diễn.

Không dán nguyên log có dữ liệu riêng tư vào phiếu. Với lab, mã hàng và nhãn nguồn đủ cho nhiều phép đối chiếu. Một ảnh chụp hàng `fixture` không được mô tả thành ảnh lỗi native.

### Đừng biến lớp global thành một thùng chứa tác dụng phụ

Lớp quan sát càng nhỏ, càng dễ kiểm tra lúc ứng dụng đang bất thường. Không thêm vào handler một chuỗi việc như gọi API, đọc storage, render cả trang, truy vấn toàn DOM và tự xác thực lại tài khoản. Những việc đó cần ranh giới và quyền riêng.

Nếu tương lai có gửi báo cáo, phải thiết kế độc lập: dữ liệu được phép, nơi nhận, cơ chế đồng ý, giới hạn số lượng, hàng đợi hữu hạn, xử lý mất mạng và điều kiện ngừng. Không suy từ một bản ghi nội bộ rằng đã được phép truyền nó đi. Lab hiện không có đường gửi.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hệ quả | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Dùng global handler để mở lại mọi nút đang disabled | Không biết nút thuộc tác vụ nào; có thể phá phiên mới. | Để ranh giới tác vụ và current identity quản lý điều khiển. |
| Thêm `void` rồi coi Promise đã được xử lý | Rejection vẫn có thể không có chủ sở hữu. | Theo Promise trả về và có terminal path rõ ràng. |
| Bắt lỗi quanh setTimeout rồi bỏ trống callback | Ranh giới try không bao lượt chạy sau. | Xử lý tại callback hoặc chuyển công việc thành Promise có chủ sở hữu. |
| Dùng cùng một nhánh cho mọi sự kiện error | Nhầm lỗi tài nguyên với exception script. | Adapter phân loại có phạm vi và không đọc URL tùy tiện. |
| Trả true từ listener addEventListener theo mẫu onerror | Áp sai hợp đồng API. | Dùng API nhất quán, không thay hành vi mặc định trong lab. |
| Gọi preventDefault để console trông sạch | Che tín hiệu phát triển mà không khôi phục công việc. | Giữ hành vi mặc định và sửa đường sở hữu lỗi. |
| JSON.stringify reason không rõ nguồn | Có thể lộ dữ liệu, gặp chu kỳ hoặc chạy logic chuyển đổi không mong muốn. | Mã cố định từ allowlist; unknown là unknown. |
| Báo lỗi ở mọi catch rồi rethrow | Nhiều bản ghi cho cùng một đường thất bại. | Chỉ định tầng báo cáo và khóa tương quan có ý nghĩa. |
| Coi rejectionhandled là thành công | Đo sai tỷ lệ hoàn tất và xóa bằng chứng sớm. | Chỉ đổi trạng thái quan sát sang handler-added. |
| Giữ mọi Promise/event trong mảng báo cáo | Mảng thành kho object khó giới hạn. | Hàng scalar hữu hạn; liên hệ bằng WeakMap và chính sách loại bỏ. |
| Reporter ném rồi tự ghi lại lỗi reporter | Tạo đường báo cáo lặp khi hệ thống đã bất thường. | Reentrancy guard, đường lui tối thiểu, không đệ quy. |
| Dùng fixture dispatch để xác nhận báo lỗi native | Test chỉ kiểm tra adapter, nhưng báo cáo vượt bằng chứng. | Ghi rõ nguồn và chạy tích hợp riêng khi cần. |

## Bài thực hành

Làm các bài độc lập trên bản sao lab và dữ liệu hư cấu. Kết quả kiểm thử nội bộ phải được ghi là fixture/controller test; không mở rộng phạm vi sang lỗi native hoặc AT.

### Bài 1: Phân loại một đường lỗi trước khi sửa code

Bắt đầu mỗi ca từ phiên sạch, observer tắt, chưa chạy job. Lập bảng cho: (a) Chạy với lựa chọn thất bại; (b) bấm Mô phỏng lỗi script; (c) bấm Mô phỏng rejection rồi thêm handler muộn. Ghi source, kind, code, state cuối, count và trạng thái tác vụ. Nêu rõ ca nào có Promise thật do lab sở hữu và ca nào chỉ có token thường.

### Bài 2: Thêm mã miền mà không đọc object lạ

Trong bản sao riêng, thêm factory cho mã DEMO_INPUT_UNAVAILABLE, allowlist và một nút mô phỏng riêng. Không đọc code/message của reason hay ép reason thành chuỗi. Yêu cầu ba phép phân loại: object factory có mã mới, object thường chứa code giống hệt vẫn UNKNOWN_FAILURE, primitive vẫn UNKNOWN_FAILURE. Nút mới phải được tháo hoặc vô hiệu hóa khi Kết thúc lab; hàng sổ vẫn chỉ có sáu field cũ.

### Bài 3: Kiểm tra xóa và đẩy hàng khỏi sổ

Ca A: tạo một token rejection A, thêm đúng tám hàng script không token, rồi handled A. Ca B độc lập: tạo token B trong sổ sạch, Xóa sổ rồi handled B. Chụp trước/sau bằng bản sao field scalar. Đầu ra cần có số hàng, dãy id, state và boolean kết quả tìm token; không giữ object token trong ảnh chụp.

### Bài 4: Hủy rồi khởi chạy lại có kiểm soát

Thiết kế clock giả giữ callback do test chủ động gọi, kể cả một bản callback cũ đã bị clear. Ca thứ nhất: giữ callback job A, Hủy A, Chạy B, gọi lại callback A rồi giải quyết B. Ca thứ hai: resolve A trước, nhưng Hủy và Chạy B ngay trong cùng lượt đồng bộ trước khi continuation A chạy. Đầu ra phải chỉ ra current, task-state, trạng thái start/cancel trước và sau khi nhường microtask; không dùng delay rất ngắn để hy vọng đúng thứ tự.

### Bài 5: Thiết kế đường lui khi reporter hỏng

Trong fixture dùng riêng, thay issues.replaceChildren bằng hàm ném đồng bộ có chủ ý; chỉ gọi nó qua record trong đường được bảo vệ. Kiểm tra giá trị trả về, số lần thử render, chốt recording, bộ đếm sức khỏe và khả năng ghi lại sau khi khôi phục hàm gốc. Không phát lỗi không được xử lý trên Window, không gửi mạng và không giữ mock trong tệp lab thực tế.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

| Ca | source/kind/code/state cuối/count | Tác vụ và loại bằng chứng |
| --- | --- | --- |
| 1a | task / task / DEMO_JOB_FAILED / recorded / 1 | Job là Promise thật có handler; chưa hoàn tất, Chạy bật lại, Hủy tắt. |
| 1b | fixture / script / DEMO_JOB_FAILED / recorded / 1 | Không có job chạy; chỉ bus riêng nhận tín hiệu, observer vẫn tắt. |
| 1c | fixture / rejection / DEMO_JOB_FAILED / handler-added / 1 | Không có Promise bị bỏ quên; token thường nối hai tín hiệu tới cùng hàng. |

Ba ca độc lập không cộng số hàng với nhau. Ở ca 1c, handled không gọi record nên count vẫn 1; không có ba mục thành công được tạo ra. Nếu chạy thêm job trong khi mô phỏng, phải ghi trạng thái đầu khác và giữ nguyên kết quả job, không suy từ sổ.

### Đáp án Bài 2

Đặt phần sau **bên trong IIFE của bản sao lab**, sau khi các hàm được khai báo và trước phần đăng ký listener chính. Nó sử dụng đúng allowedCodes, reasonCodes, listen và disposers của lab, không tạo bộ báo cáo thứ hai:

```js
allowedCodes.add("DEMO_INPUT_UNAVAILABLE");

function inputUnavailable() {
  const error = new Error("Tình huống đầu vào hư cấu");
  reasonCodes.set(error, "DEMO_INPUT_UNAVAILABLE");
  return error;
}

const domainButton = document.createElement("button");
domainButton.type = "button";
domainButton.textContent = "Mô phỏng đầu vào chưa sẵn sàng";
ui.script.after(domainButton);

listen(domainButton, "click", () => {
  emitFixture({ kind: "script", reason: inputUnavailable() });
  ui.fixture.textContent = "Đã ghi tín hiệu miền hư cấu, không phải lỗi native.";
});
disposers.push(() => {
  domainButton.disabled = true;
  domainButton.remove();
});
```

Factory đăng ký identity trước khi trả object, nên classify nhận mã mới mà không đọc thuộc tính. Một object thường như { code: "DEMO_INPUT_UNAVAILABLE" } và chuỗi cùng tên đều trả UNKNOWN_FAILURE. Bấm nút tạo hàng fixture/script với mã mới, state recorded, count 1; không thêm reason vào row. Khi destroy chạy, disposer xóa nút và listen có disposer tháo callback; không cần thêm nút này vào mảng điều khiển cố định sau khi nó đã bị xóa. Nên kiểm tra mỗi nhóm bằng bản sao lab mới để không nhầm số id tăng dần.

### Đáp án Bài 3

- **Ca A:** ngay trước handled, tám hàng script có id 2–9; id 1 của A đã bị đẩy ra. markHandled(A) trả false, tám hàng giữ nguyên state recorded và không xuất hiện id 10 chỉ vì handled.
- **Ca B từ phiên mới:** B có id 1/observed. Sau Xóa sổ, rows rỗng và byToken là WeakMap mới. markHandled(B) trả false; rows vẫn rỗng. Nếu tạo hàng mới sau đó, id là 2 vì Xóa sổ không đặt lại nextId.
- Ảnh chụp dùng rows.map(row => ({ ...row })) ở trong fixture, chỉ xuất sáu field scalar. Không dùng chính rows làm ảnh trước vì record sẽ đổi dữ liệu đang giữ. Không chép A/B vào ảnh; test có thể giữ chúng như khóa tạm riêng cho đúng ca.

Lý do hai ca khác nhau cùng cho false: ca A còn ánh xạ tới object row cũ nhưng row không còn trong mảng; ca B không còn ánh xạ trong chỉ mục mới. Vì vậy cần cả kiểm tra identity lẫn chính sách loại bỏ, không chỉ nhìn số hàng.

### Đáp án Bài 4

Clock dưới đây chỉ là bộ điều khiển callback cho fixture. Nó không giả lập elapsed time hay thuật toán timer:

```js
function createManualClock() {
  let next = 0;
  const pending = new Map();
  return {
    setTimeout(callback) {
      const id = next++;
      pending.set(id, callback);
      return id;
    },
    clearTimeout(id) { pending.delete(id); },
    capture(id) { return pending.get(id); },
    deliver(id) {
      const callback = pending.get(id);
      pending.delete(id);
      if (callback) callback();
    },
    ids() { return [...pending.keys()]; }
  };
}
```

Trong harness riêng, cấp hai method đã bind từ clock cho biến setTimeout/clearTimeout của script lab, cùng document/window mock. Không thay timer toàn cục của trang người dùng. Ở bản sao chạy trong harness, thêm return trước runJob().catch trong startOwnedTask để giữ Promise terminal khi gọi trực tiếp handler đã đăng ký; DOM thật bỏ qua giá trị return của listener. Đây chỉ là seam để chờ kết thúc trong test, không đổi thuật toán lab. Gọi đúng handler nút của script; lấy id từ ids(), và capture callback A trước Hủy.

1. **Callback cũ đến sau clear:** Chạy A, giữ callback; Hủy A làm current null và settle bằng cancelled. Chạy B ngay, ghi lại nội dung đang chạy và identity B. Gọi callback A đã capture; settled của A khiến nó return. Sau khi chờ Promise do runJob A trả về kết thúc, current vẫn B, start.disabled=true, cancel.disabled=false, task-state vẫn đang chạy. Deliver B, chờ Promise B: chỉ B được công bố ba mục, current=null, Chạy bật/Hủy tắt.
2. **Resolve đã xếp continuation:** deliver A trước, nhưng chưa await; Hủy thu hồi current rồi Chạy B trong cùng lượt test. Khi continuation A chạy, disposed/current guard ngăn success và finally guard không mở nút của B. Chờ Promise A kết thúc rồi kiểm tra cùng snapshot B như trên; sau đó mới deliver B.
3. Lặp lại trong fixture mới với A ở chế độ fail, gắn handler ngay qua đường khởi chạy của lab: rejection cũ không thêm hàng task và không đè UI của B. Không thả Promise bị reject ra khỏi harness.

Hai lớp bảo vệ khác nhau được kiểm tra: settled chặn callback đã hủy, còn current identity chặn continuation đã được xếp. Clock bắt đầu bằng handle 0 cũng kiểm tra code không nhầm 0 với “không có timer”. Kết quả chỉ xác nhận hợp đồng controller với lịch đã chọn, không xác nhận lịch browser.

### Đáp án Bài 5

Đoạn sau đặt bên trong IIFE của **bản sao kiểm thử**, nơi có các binding của lab. Hàm ném được gọi duy nhất qua record có catch, không được gắn vào sự kiện Window. Kết quả được trả như scalar để harness assert:

```js
function checkReporterFallback() {
  const original = ui.issues.replaceChildren;
  const before = recorderFailures;
  let attempts = 0;
  let result;
  try {
    ui.issues.replaceChildren = function () {
      attempts += 1;
      throw new Error("Lỗi render có kiểm soát trong fixture");
    };
    const returned = record("fixture", "script", "UNKNOWN_FAILURE");
    result = {
      returnedNull: returned === null,
      attempts,
      failureDelta: recorderFailures - before,
      unlocked: recording === false
    };
  } finally {
    ui.issues.replaceChildren = original;
  }
  const recoveredWrite = record("fixture", "script", "UNKNOWN_FAILURE");
  return {
    ...result,
    nextWriteReturnedRow: recoveredWrite !== null,
    finalUnlocked: recording === false
  };
}
```

Trong fixture khỏe, recorderFailures chưa bão hòa 999, kỳ vọng lần lượt là true, 1, 1, true, true, true. Không có record gọi lại chính nó: lần render lỗi thoát bằng catch/finally, chỉ cập nhật health tối thiểu. Lần ghi sau thành công chứng minh chốt được trả về; nó không chứng minh hệ thống reporter đã phục hồi mọi tình huống.

Một hàng có thể đã được đưa vào rows trước khi render ném. Vì vậy returnedNull nghĩa là lượt ghi/render không hoàn tất hợp đồng hiển thị, **không** hứa rollback mảng. Giữ nhận định này trong test, đừng assert rằng sổ phải rỗng. Chạy thêm ca health setter cũng ném trong fixture mới: đường lui vẫn phải kết thúc, chỉ không còn hứa hiển thị được bộ đếm. Khôi phục phương thức trong finally rồi hủy fixture.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao Promise đã reject nhưng có handler tại tác vụ không tự đồng nghĩa với một hàng unhandledrejection?
2. Vì sao một finally hoặc catch đã chạy vẫn chưa chứng minh Promise trả về từ cả chuỗi đã có chủ sở hữu?
3. Listener addEventListener trả true có cùng ý nghĩa với thuộc tính window.onerror trả true không?
4. Nếu handled đến sau khi hàng bị đẩy khỏi sổ, vì sao lab không tạo hàng mới để “ghi nhận đã sửa”?
5. WeakMap cho token có đủ để tuyên bố không rò bộ nhớ không? Cần quan sát phần nào nữa?
6. Một snapshot row nguồn browser và một kiểm thử bus riêng cho phép kết luận gì về native reporting, phục hồi tác vụ và AT?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Reject là kết quả Promise; thông báo host còn phụ thuộc trạng thái handler và đường theo dõi của môi trường. Trong lab, runJob await/catch công việc có ngữ cảnh nên ghi hàng task theo chính sách; không đợi sự kiện global để phục hồi UI.
2. Handler có thể ném hoặc trả Promise bị reject; finally cũng tạo Promise kết quả trong chuỗi. Theo giá trị trả về tới ranh giới sở hữu cuối, không chỉ kiểm tra có chữ catch trong mã. Terminal catch của lab phải có đường lui không ném tiếp.
3. Không. Hợp đồng onerror là trường hợp đặc biệt; giá trị trả về thông thường của listener không tự hủy báo lỗi. Lab không dùng cả hai cách ấy để che chẩn đoán mặc định, và ghi sổ không có nghĩa exception được tiếp tục.
4. Handled chỉ tương quan tới bằng chứng còn giữ được. Tạo lại hàng vừa xóa/loại bỏ phá hợp đồng dung lượng và ý định Xóa sổ; hơn nữa handler-added không phải nhãn đã phục hồi hay thành công.
5. Không. WeakMap chỉ tránh biến token thành khóa giữ mạnh theo cách mảng thường làm. Còn listener, timer, closure, DOM và nơi giữ row khác cần chính sách vòng đời và phép đo phù hợp. Trần tám hàng cũng không thay phép đo bộ nhớ.
6. Row browser chỉ nói đi qua adapter Window, không tự chứng thực sự kiện native hay isTrusted; bus kiểm tra chính sách controller với tín hiệu cho trước. Cả hai không chứng minh tác vụ đã thành công, lịch báo lỗi thật, đường Tab hoặc phát âm của AT. Ghi riêng môi trường/kịch bản/kết quả từng lớp.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi Promise của tác vụ và Promise do hàm async/chuỗi xử lý tạo ra đều có ranh giới sở hữu rõ.
- [ ] Lỗi dự kiến có UI tại tác vụ; global observer không tự reset điều khiển của tác vụ bất kỳ.
- [ ] Phân loại script/resource/rejection được ghi đúng phạm vi Window hiện tại, không hứa bao phủ mọi realm.
- [ ] Bật/tắt observer lặp lại không nhân listener; tháo error listener với capture khớp.
- [ ] Không gọi preventDefault hoặc đổi onerror chỉ để che chẩn đoán mặc định.
- [ ] Chỉ mã allowlist vào row; unknown không bị stringify hay đọc message/stack/code.
- [ ] Sổ tối đa tám hàng scalar, count tối đa 99; không chứa reason, Promise, event hay dữ liệu người dùng.
- [ ] Handled dùng đúng token và không khôi phục hàng đã xóa/đẩy ra; handler-added không mang nghĩa recovered.
- [ ] Hủy settle việc chờ, thu hồi current trước; success/catch/finally cũ không ghi đè phiên mới.
- [ ] Reporter hỏng kết thúc hữu hạn, chốt được trả lại, không báo đệ quy hay tạo rejection không có chủ sở hữu.
- [ ] Destroy/pagehide có chính sách terminal công bố rõ, tháo listener/hủy timer; không hứa tự resume bfcache.
- [ ] Báo kết quả fixture, Window integration, bàn phím và AT riêng; phần chưa chạy được ghi rõ, không suy conformance.

## 10. Điều cần giữ lại

Một ứng dụng đáng tin cậy không chỉ “bắt được nhiều lỗi”. Nó phân biệt nơi quyết định kết quả tác vụ với nơi quan sát tín hiệu còn sót, giữ dữ liệu báo cáo trong phạm vi được phép và không che điều chưa biết bằng nhãn thành công.

Hãy bắt đầu từ công việc có chủ sở hữu: ai await, ai catch, ai cleanup, và ai được quyền cập nhật sau khi hủy hoặc thay phiên. Sau đó thêm lớp quan sát global nhỏ, hữu hạn, có đường dừng. Khi cần tương quan rejection và handled, theo đúng đối tượng Promise trong phạm vi quan sát; không dùng thông điệp lỗi như định danh và không coi handler đến sau là bằng chứng nghiệp vụ đã phục hồi.

Cuối cùng, luôn gọi đúng tên bằng chứng. Tín hiệu mô phỏng kiểm tra chính sách của bạn; trình duyệt thật kiểm tra đường tích hợp; bàn phím và AT kiểm tra trải nghiệm trong môi trường cụ thể. Không lớp nào tự thay thế hai lớp còn lại.

## Tài liệu tham khảo

- [WHATWG HTML: Runtime script errors, ErrorEvent và report an exception](https://html.spec.whatwg.org/multipage/webappapis.html#runtime-script-errors). Tra hợp đồng báo exception và giới hạn dữ liệu lỗi; không suy handler là cơ chế tiếp tục câu lệnh bị gián đoạn.
- [WHATWG HTML: Unhandled promise rejections](https://html.spec.whatwg.org/multipage/webappapis.html#unhandled-promise-rejections) và [HostPromiseRejectionTracker của host trình duyệt](https://html.spec.whatwg.org/multipage/webappapis.html). Tra đường thông báo và thay đổi trạng thái được theo dõi.
- [ECMAScript: HostPromiseRejectionTracker](https://tc39.es/ecma262/#sec-hostpromiserejectiontracker), [Promise.prototype.then](https://tc39.es/ecma262/#sec-promise.prototype.then) và [Promise.prototype.finally](https://tc39.es/ecma262/#sec-promise.prototype.finally). Tra quan hệ giữa rejection, handler và Promise mới trong chuỗi.
- [WHATWG DOM: EventTarget và event listeners](https://dom.spec.whatwg.org/#interface-eventtarget), [inner invoke](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke) và [dispatchEvent](https://dom.spec.whatwg.org/#dom-eventtarget-dispatchevent). Tra đăng ký/tháo listener và đường báo exception của callback.
- [WHATWG HTML: Event handlers](https://html.spec.whatwg.org/multipage/webappapis.html#event-handlers). Tra quy ước riêng của onerror; không áp dụng máy móc cho addEventListener.
- [WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html). Tra cách cân nhắc phản hồi trạng thái; một role status không thay cho kiểm thử AT trên tổ hợp thực tế.

- [MDN: Window error](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event), [unhandledrejection](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event) và [rejectionhandled](https://developer.mozilla.org/en-US/docs/Web/API/Window/rejectionhandled_event). Đối chiếu giao diện sự kiện, kiểu dữ liệu và các lưu ý sử dụng; không dùng chúng để suy rằng một fixture là native.
