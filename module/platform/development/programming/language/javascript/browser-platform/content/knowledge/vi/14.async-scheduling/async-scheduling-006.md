# Tác vụ ưu tiên và Scheduler API khi được hỗ trợ

> **Trọng tâm bài học:** Chọn nguồn ưu tiên đúng cho từng nhóm công việc, đồng thời giữ rõ điều kiện sẵn sàng, giới hạn và quyền hủy của mỗi phiên. **Nguyên tắc cốt lõi:** ưu tiên là một chính sách xếp việc, không thay cho công việc nhỏ hay quyền sở hữu kết quả; đường timer chỉ bảo toàn hợp đồng chức năng tối thiểu, không giả làm scheduler có ưu tiên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại yêu cầu thành ba mức ưu tiên dựa trên tác vụ người dùng đang chờ, không dựa vào kích thước dữ liệu.
- Xác định nguồn ưu tiên thực sự của một lời gọi: tùy chọn cố định, TaskSignal hoặc giá trị mặc định.
- Thiết kế nhóm controller để đổi ưu tiên danh mục mà không ảnh hưởng nhầm yêu cầu tóm tắt.
- Kết hợp hủy thao tác với kiểm tra danh tính phiên trước mọi điểm ghi kết quả sau chờ.
- Giữ ứng dụng hoạt động với đường dự phòng có nhãn trung thực và ngân sách công việc hữu hạn.
- Viết tiêu chí kiểm thử tách logic điều phối khỏi ưu tiên native, thời gian render và trải nghiệm bàn phím/công nghệ hỗ trợ.

## 1. Bài toán: việc nào nên được xếp trước?

Một trang học JavaScript có thể cần làm nhiều việc gần nhau: phản hồi lựa chọn vừa được bấm, dựng nội dung đang nhìn thấy và chuẩn bị danh mục dùng sau. Chúng đều có ích, nhưng không cùng mức khẩn cấp. Nếu mọi callback được đưa vào một hàng việc của ứng dụng mà không có hợp đồng, việc chuẩn bị danh mục có thể tranh thời gian với phản hồi người dùng đang chờ.

Scheduler API cung cấp một bề mặt để khai báo mức ưu tiên khi đăng công việc. Nó không thay việc thiết kế công việc nhỏ, không biến JavaScript trên luồng chính thành xử lý song song và không tự biết kết quả nào đã cũ. Bài này đặt API vào một thiết kế có quyền hủy, có giới hạn và chạy được cả khi trình duyệt không hỗ trợ tính năng ưu tiên.

Bạn cần biết hàm, closure, Promise, `async`/`await`, sự kiện DOM và cách dùng `AbortController`. Các phần thực hành chỉ dùng dữ liệu hư cấu có sẵn trong trang. Không có tải mạng, lưu trữ, gửi biểu mẫu hay xử lý nền kéo dài.

## 2. Phạm vi của API và mức ưu tiên

Theo bản dự thảo [Prioritized Task Scheduling của WICG](https://wicg.github.io/scheduling-apis/), `scheduler.postTask()` đăng callback dưới dạng task; `scheduler.yield()` tạo điểm tiếp tục sau khi nhường quyền. Ba tên mức ưu tiên là `user-blocking`, `user-visible` và `background`. Mặc định khi không có nguồn ưu tiên khác là `user-visible`. Tài liệu WICG đang được tham chiếu là Draft Community Group Report, không nên giới thiệu nó như một W3C Recommendation đã hoàn tất.

Chọn ưu tiên theo **ngữ cảnh tác vụ**, không theo độ lớn của dữ liệu hay tên hàm:

| Mức | Câu hỏi thiết kế | Ví dụ trong một trang học |
| --- | --- | --- |
| `user-blocking` | Người dùng đang chờ mẩu kết quả này để tiếp tục thao tác nào? | Tạo câu tóm tắt ngắn ngay sau một lần yêu cầu rõ ràng |
| `user-visible` | Kết quả cần sớm xuất hiện trong nội dung đang xem nhưng không phải mọi việc đều khẩn nhất? | Chuẩn bị phần nội dung của khung đang mở |
| `background` | Có thể lùi việc này để nhường cho nhu cầu gần hơn không? | Chuẩn bị trước một danh mục cục bộ chưa cần ngay |

Bảng là chính sách minh họa của ứng dụng, không phải thuật toán tự động phân loại mọi chức năng. Một nút “Chuẩn bị danh mục” do người dùng bấm vẫn có thể khởi động công việc `background` nếu giao diện đã báo nhận yêu cầu và kết quả không chặn bước tiếp theo. Ngược lại, không nên nâng toàn bộ danh mục lên `user-blocking` chỉ vì muốn nó kết thúc nhanh hơn.

### 2.1. Ưu tiên không phải quyền ngắt ngang

Một callback JavaScript đồng bộ đã chạy trên luồng chính vẫn phải tự kết thúc. Đăng thêm công việc ưu tiên cao hơn không chèn mã vào giữa vòng tính toán hiện tại. Vì thế, đơn vị callback phải đủ nhỏ ngay từ đầu. Lab bên dưới chỉ biến đổi ba bản ghi mỗi lượt, không tạo tải nặng để “thấy trình duyệt chậm”.

Ưu tiên cũng không phải hợp đồng thời gian thực. Đừng biến nhãn `user-blocking` thành câu hứa “xong trong một khung hình” hoặc “chạy trước mọi sự kiện bàn phím”. Thiết kế việc nhỏ, cập nhật tối thiểu và kiểm tra thực tế vẫn là các công việc riêng.

### 2.2. Sẵn sàng trước, chọn ưu tiên sau

Nếu đặt `delay`, bạn đang yêu cầu một khoảng chờ tối thiểu trước khi tác vụ được thêm vào hàng đợi của scheduler. Mức ưu tiên cao không làm khoảng chờ đó biến mất. Giá trị thời gian thực tế có thể dài hơn yêu cầu. Hợp đồng tham số và Promise được mô tả trong [tài liệu `postTask()`](https://developer.mozilla.org/en-US/docs/Web/API/Scheduler/postTask).

Trong ứng dụng, một bản ghi còn thiếu dữ liệu cũng chưa trở thành công việc xử lý được chỉ nhờ nâng ưu tiên. Hãy tách điều kiện “có đủ đầu vào” khỏi quyết định “xếp trước việc nào”.

## 3. Đọc đúng kết quả trả về và nguồn ưu tiên

`postTask()` trả về Promise. Kết quả callback là đầu vào để hoàn tất Promise đó; lỗi callback đi vào đường rejection. Nếu callback trả Promise khác, việc theo dõi kết quả không có nghĩa luồng chính bị giữ riêng cho toàn bộ hàm bất đồng bộ. Phần trước và sau một lần chờ cần được phân tích riêng.

Trong bài, callback công việc luôn đồng bộ và ngắn. Hàm điều phối chờ từng kết quả ở bên ngoài callback. Cách chọn này làm rõ ai đang sở hữu dữ liệu, ai đăng lượt kế tiếp và khi nào được hủy.

### 3.1. Ưu tiên cố định

Khi truyền `options.priority`, bạn chọn ưu tiên cố định cho tác vụ đó. Có thể dùng một `AbortSignal` thường để quản lý hủy mà không cần ưu tiên thay đổi được.

Ví dụ sau là một hàm minh họa độc lập, chưa tự chạy. Chỉ gọi với scheduler thật đã kiểm tra hỗ trợ:

```js
async function readShortSummary(nativeScheduler, signal) {
  const result = await nativeScheduler.postTask(
    () => ({ title: "Sự kiện DOM", minutes: 12 }),
    { priority: "user-blocking", signal }
  );
  return `${result.title}: ${result.minutes} phút luyện tập.`;
}
```

Việc truyền callback không tự tạo mối quan hệ phụ thuộc với một lần đăng tác vụ khác. Nếu B cần giá trị từ A, mã của bạn phải chờ A hoặc truyền dữ liệu đã sẵn sàng cho B. Không dùng “A có ưu tiên cao hơn B” để thay cho phụ thuộc dữ liệu.

### 3.2. Ưu tiên thay đổi được

`TaskController` mở rộng cơ chế của `AbortController` và có `setPriority()`. Khi tác vụ lấy ưu tiên từ `controller.signal`, thay đổi controller có thể thay đổi ưu tiên các tác vụ đang chờ dùng tín hiệu đó. Nếu đã truyền `options.priority`, ưu tiên của tín hiệu không ghi đè lựa chọn cố định. Đây là điểm cần đối chiếu trong [hợp đồng `setPriority()`](https://developer.mozilla.org/en-US/docs/Web/API/TaskController/setPriority).

Trong lab, cả chuỗi chuẩn bị danh mục dùng chung một `TaskController`, nhưng mỗi lần chỉ có nhiều nhất một callback danh mục được đăng mà chưa hoàn tất. Các yêu cầu tóm tắt có controller riêng, không vô tình bị đổi ưu tiên theo danh mục.

Đừng gắn nhiều công việc không cùng vòng đời vào một controller chỉ để giảm một biến. Một lần hủy nhóm nên tương ứng với một ý định rõ ràng như “bỏ phiên chuẩn bị này”, không phải “hủy tất cả mọi thứ trang có thể làm”.

### 3.3. Không lấy thứ tự toàn trang từ một ảnh log

Trong các scheduler task cùng sẵn sàng, mô hình dự thảo có quy tắc chọn theo ưu tiên hiệu lực và tuổi đăng. Phạm vi đó không cung cấp một thứ tự tuyệt đối giữa mọi timer, render, I/O và sự kiện của trang. Đối chiếu [thuật toán chọn scheduler task](https://wicg.github.io/scheduling-apis/), nhưng không mở rộng kết luận ra các nguồn công việc khác.

Nhật ký trong lab chủ yếu chứng minh **ứng dụng đã đi qua nhánh nào**. Nếu cần nghiên cứu thứ tự chọn hàng đợi của engine, hãy dùng ca cô lập, nêu rõ việc nào đã đủ điều kiện và giữ nguyên môi trường thử. Đừng dùng một con số mili giây từ lab làm kiểm thử đạt/trượt.

## 4. Hỗ trợ phải được kiểm tra theo từng khả năng

Kiểm tra đúng phương thức cần dùng:

```js
const hasPostTask =
  typeof globalThis.scheduler?.postTask === "function";
const hasMutablePriority =
  typeof globalThis.TaskController === "function" &&
  typeof globalThis.TaskController.prototype.setPriority === "function";
const hasYield =
  typeof globalThis.scheduler?.yield === "function";
```

`postTask`, `TaskController` và `yield` là các khả năng cần xem riêng. Có đối tượng `scheduler` không chứng minh mọi phương thức cần cho thiết kế đều hiện diện. Bài này không phụ thuộc `yield()`; chuỗi danh mục tự đăng callback nhỏ kế tiếp sau mỗi lần hoàn tất.

Tại lần đối chiếu ngày 17/12/2026, dữ liệu trực tiếp của MDN Browser Compatibility Data ghi `postTask` từ Chrome 94, Firefox 142 và chưa hỗ trợ Safari; `TaskController` và `setPriority` có các mốc tương ứng. `yield` có mốc Chrome khác. Xem [dữ liệu Scheduler](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/Scheduler.json) và [dữ liệu TaskController](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/TaskController.json). Đây là ảnh dữ liệu tương thích tại thời điểm đối chiếu, không thay kiểm tra môi trường người học thực sự đang dùng.

Lab có ba đường thực thi:

| Đường | Cách đăng công việc | Thay ưu tiên trong phiên | Điều giao diện phải nói |
| --- | --- | --- | --- |
| Native và có `TaskController` | `postTask` cùng `TaskSignal` cho danh mục | Có, cho nhóm danh mục | Ưu tiên lấy từ tín hiệu |
| Native nhưng không có khả năng đổi ưu tiên | `postTask` cùng `AbortSignal` và ưu tiên cố định | Không trong phiên này | Ưu tiên cố định từ lúc bắt đầu |
| Dự phòng hoặc người học ép dự phòng | Callback qua timer có hủy | Không | Không mô phỏng ưu tiên |

Không bắt lỗi bất kỳ rồi âm thầm chạy lại callback bằng timer. Một callback native có thể đã thay đổi dữ liệu trước khi lỗi; chạy lại có thể làm lặp kết quả. Quyết định đường thực thi ở đầu phiên, còn lỗi trong đường đã chọn phải được báo đúng.

## 5. Hủy và quyền ghi kết quả là hai lớp bảo vệ

Cơ chế [AbortController/AbortSignal của DOM](https://dom.spec.whatwg.org/#aborting-ongoing-activities) truyền tín hiệu và lý do hủy cho các thao tác có hỗ trợ. Nó không phải lệnh hoàn tác mọi tác dụng phụ hay cơ chế ngắt một đoạn JavaScript đồng bộ đang thực hiện.

Ứng dụng cần hai câu hỏi khác nhau:

1. Có thể gỡ công việc chưa bắt đầu hoặc thông báo hủy cho thao tác đang chờ không?
2. Dù một continuation đã được xếp, nó còn quyền thay đổi giao diện hiện tại không?

Lab dùng controller cho câu đầu và danh tính đối tượng phiên cho câu sau. Bấm “Bắt đầu phiên mới” làm phiên cũ mất quyền trước khi phát tín hiệu hủy. Một `catch` hoặc `finally` muộn từ phiên cũ không được viết thông báo của nó lên phiên mới.

### 5.1. Vì sao không chỉ so tên lỗi?

Lý do hủy không bắt buộc luôn là một `DOMException` có tên `AbortError`; caller có thể truyền lý do riêng. Trong lab, hủy có chủ ý đã làm phiên mất quyền, nên đường xử lý cũ thoát bằng `current(session)`, không đoán ý định chỉ từ `error.name`.

Một lỗi khi phiên vẫn hiện hành được coi là lỗi của phiên và hiển thị thông báo ổn định. Chi tiết được ghi dưới dạng văn bản, không chèn HTML và không dùng nội dung lỗi làm mã thực thi.

### 5.2. Giới hạn của hủy trong lab

Dữ liệu danh mục được thêm theo từng mẩu. Hủy giữ lại những mẩu đã hiện, dừng phần chưa hoàn tất và ghi rõ trạng thái. Phiên mới mới xóa kết quả cũ để làm lại. Đây là hợp đồng “dừng phần còn lại”, không phải giao dịch hoàn tác.

Các bản ghi đều nhỏ và cố định; lab không cố tạo cửa sổ ngắt bên trong callback. Một lượt đã chạy xong không bị hủy ngược lại. Nếu mở rộng thành công việc nhiều bước có `await`, phải có điểm kiểm tra hợp lệ trước mỗi lần ghi sau chờ, không tự động suy từ ví dụ đồng bộ này.

### 5.3. Luồng quyền sở hữu của một phiên

Sơ đồ mô tả điều phối **của ứng dụng**, không phải ảnh hàng đợi bên trong engine. Nhánh chọn đường chỉ chạy lúc bắt đầu; đổi ưu tiên chỉ áp dụng cho nhóm danh mục native động. Tóm tắt được nhận tối đa ba lần và cùng tham gia điều kiện hoàn tất.

```mermaid
flowchart TD
  A["Nhận yêu cầu bắt đầu"] --> B["Thu hồi và hủy phiên cũ"]
  B --> C{"Có postTask và không ép timer?"}
  C -->|"Không"| D["Chọn timer không ưu tiên"]
  C -->|"Có"| E{"Có TaskController đổi ưu tiên?"}
  E -->|"Có"| F["Danh mục dùng TaskSignal"]
  E -->|"Không"| G["Danh mục dùng priority cố định"]
  D --> H["Chụp dữ liệu và tạo phiên mới"]
  F --> H
  G --> H
  H --> I["Đăng mẩu danh mục tối đa ba bản ghi"]
  I --> J{"Phiên còn quyền ghi?"}
  J -->|"Không"| K["Bỏ kết quả và continuation cũ"]
  J -->|"Có"| L["Thêm mẩu và cập nhật tiến độ"]
  L --> M{"Còn bản ghi?"}
  M -->|"Có"| I
  M -->|"Không"| N{"Danh mục và tóm tắt đã nhận đều xong?"}
  N -->|"Chưa"| O["Giữ phiên để chờ phần việc còn lại"]
  O --> N
  N -->|"Rồi"| P["Kết thúc phiên đúng một lần"]
  H --> Q["Nhận tối đa ba tóm tắt có bản chụp riêng"]
  Q --> T{"Tóm tắt còn quyền ghi?"}
  T -->|"Không"| K
  T -->|"Có"| U["Ghi tóm tắt và giảm yêu cầu chờ khi settle"]
  U --> N
  H --> R["Dừng, thay phiên hoặc gặp lỗi"]
  R --> S["Thu hồi quyền rồi hủy hai nhóm"]
  S --> K
```

Nhánh tóm tắt ghi kết quả riêng, không thêm bản ghi vào danh mục. Bộ đếm yêu cầu được giảm trong finally; nhánh lỗi của phiên còn hiện hành chuyển sang dừng, còn callback hoặc continuation của phiên cũ mất quyền ghi. Bước hoàn tất chung luôn kiểm tra cả indexDone và pendingSummary.

## 6. Ví dụ hoàn chỉnh: danh mục chậm vừa đủ để quan sát, tóm tắt ngắn khi cần

### 6.1. Dữ kiện và hợp đồng

Trang có 12 bài học giả. Mỗi lượt danh mục biến đổi tối đa 3 bản ghi, tức 4 callback danh mục cho một phiên thành công. Có thêm tối đa 3 yêu cầu tóm tắt ngắn trong cùng phiên. Không có vòng lặp vô hạn và không nhận danh sách tùy ý từ bên ngoài.

Mỗi callback danh mục có khoảng chờ minh họa 180 ms để người học dễ bấm đổi ưu tiên hoặc dừng. Khoảng này **không mô phỏng CPU bận**, không tạo ưu tiên và không phải thời hạn hoàn tất. Callback tóm tắt không yêu cầu khoảng chờ này.

- Đầu vào danh mục là bản sao của 12 bản ghi cố định.
- Đầu vào tóm tắt là ID được chọn tại lúc bấm, không đọc lại select khi callback muộn bắt đầu.
- Kết quả danh mục là tối đa 12 dòng và một bộ đếm tiến độ.
- Kết quả tóm tắt là văn bản của đúng bản ghi đã chụp.
- Bộ chọn ưu tiên chỉ tác động trực tiếp tới danh mục native có `TaskController`.
- Phiên tự kết thúc khi danh mục và các yêu cầu tóm tắt đã nhận đều xong.
- Dừng hoặc mở phiên mới thu hồi quyền ghi của phiên cũ trước khi hủy.
- Đường timer giữ phép biến đổi, giới hạn và quyền hủy, không giữ ngữ nghĩa ưu tiên.

Lưu toàn bộ khối sau thành `scheduler-priority-lab.html`, mở bằng trình duyệt hiện đại. Không cần máy chủ hay thư viện. Đây là mã mẫu để tự chạy và quan sát; bảng kiểm phía sau là kế hoạch kiểm thử, không phải báo cáo rằng bàn phím, engine hay công nghệ hỗ trợ đã được thử thật.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ưu tiên công việc cục bộ</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #17223b; }
    button, select { font: inherit; margin: .3rem; padding: .35rem; }
    button:focus-visible, select:focus-visible, input:focus-visible {
      outline: 3px solid #174caa; outline-offset: 3px;
    }
    fieldset, section { border: 1px solid #79869e; padding: 1rem; margin: 1rem 0; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef2f7;
      padding: .75rem; max-height: 18rem; overflow: auto; }
    progress { width: min(100%, 28rem); }
  </style>
</head>
<body>
  <h1>Danh mục và tóm tắt cục bộ</h1>
  <p>Mỗi phiên có 12 bản ghi nhỏ. Ưu tiên không phải cam kết thời gian chạy.</p>
  <p id="capability"></p>
  <fieldset>
    <legend>Cấu hình phiên</legend>
    <label><input id="force-timer" type="checkbox"> Ép dùng timer không ưu tiên</label>
    <label for="priority">Ưu tiên danh mục</label>
    <select id="priority">
      <option value="background">background</option>
      <option value="user-visible">user-visible</option>
    </select>
    <p id="policy">Chọn đường thực thi trước khi bắt đầu.</p>
  </fieldset>
  <div>
    <button id="start" type="button">Bắt đầu phiên mới</button>
    <button id="stop" type="button" disabled>Dừng phiên</button>
  </div>
  <section aria-labelledby="summary-title">
    <h2 id="summary-title">Yêu cầu ngắn khi phiên đang chạy</h2>
    <label for="lesson">Bài cần tóm tắt</label>
    <select id="lesson"></select>
    <button id="summary" type="button" disabled>Tạo tóm tắt ngắn</button>
    <p id="summary-result">Chưa có tóm tắt.</p>
  </section>
  <section aria-labelledby="catalog-title">
    <h2 id="catalog-title">Danh mục đã chuẩn bị</h2>
    <label for="progress">Số bản ghi đã thêm</label>
    <progress id="progress" max="12" value="0"></progress>
    <p id="count">0/12 bản ghi.</p>
    <ol id="catalog"></ol>
  </section>
  <p id="status" role="status">Sẵn sàng.</p>
  <h2>Nhật ký ứng dụng, không phải đồng hồ của engine</h2>
  <pre id="trace">Chưa có phiên.</pre>
  <script>
    "use strict";
    const items = Object.freeze([
      { id: "dom", title: "Tìm phần tử DOM", minutes: 8 },
      { id: "events", title: "Sự kiện nút bấm", minutes: 12 },
      { id: "form", title: "Đọc dữ liệu biểu mẫu", minutes: 10 },
      { id: "labels", title: "Nhãn cho trường nhập", minutes: 9 },
      { id: "focus", title: "Tiêu điểm theo tác vụ", minutes: 11 },
      { id: "template", title: "Tái dùng template", minutes: 10 },
      { id: "slot", title: "Nội dung qua slot", minutes: 14 },
      { id: "state", title: "Đồng bộ trạng thái", minutes: 12 },
      { id: "promise", title: "Kết quả bất đồng bộ", minutes: 13 },
      { id: "timer", title: "Dừng timer đúng lúc", minutes: 9 },
      { id: "frame", title: "Cập nhật theo khung hình", minutes: 15 },
      { id: "cleanup", title: "Dọn tài nguyên", minutes: 10 }
    ].map(item => Object.freeze(item)));
    const byId = id => document.getElementById(id);
    const ui = {
      capability: byId("capability"), force: byId("force-timer"),
      priority: byId("priority"), policy: byId("policy"), start: byId("start"),
      stop: byId("stop"), lesson: byId("lesson"), summary: byId("summary"),
      result: byId("summary-result"), progress: byId("progress"),
      count: byId("count"), catalog: byId("catalog"),
      status: byId("status"), trace: byId("trace")
    };
    const hasPostTask = typeof globalThis.scheduler?.postTask === "function";
    const hasTaskController =
      typeof globalThis.TaskController === "function" &&
      typeof globalThis.TaskController.prototype.setPriority === "function";
    const hasAbort = typeof globalThis.AbortController === "function";
    const allowedPriorities = new Set(["background", "user-visible"]);
    let active = null;
    let nextId = 0;

    for (const item of items) {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = item.title;
      ui.lesson.append(option);
    }
    ui.capability.textContent =
      `postTask: ${hasPostTask ? "có" : "không"}; ` +
      `TaskController/setPriority: ${hasTaskController ? "có" : "không"}.`;
    ui.start.disabled = !hasAbort;
    if (!hasAbort) ui.status.textContent = "Lab cần AbortController để quản lý hủy.";

    function current(session) {
      return active === session && session.live;
    }

    function note(session, message) {
      if (!current(session)) return;
      session.lines.push(message);
      if (session.lines.length > 40) session.lines.shift();
      ui.trace.textContent = session.lines.join("\n");
    }

    function controls() {
      const session = active;
      const running = Boolean(session?.live);
      ui.stop.disabled = !running;
      ui.force.disabled = running;
      ui.priority.disabled = running && (!session.dynamic || session.indexDone);
      ui.summary.disabled = !running || session.summaryCount >= 3;
    }

    function timerPost(callback, { signal, delay }) {
      return new Promise((resolve, reject) => {
        if (signal.aborted) {
          reject(signal.reason);
          return;
        }
        let waiting = true;
        let timer = null;
        const cleanup = () => signal.removeEventListener("abort", onAbort);
        function onAbort() {
          if (!waiting) return;
          waiting = false;
          if (timer !== null) clearTimeout(timer);
          cleanup();
          reject(signal.reason);
        }
        signal.addEventListener("abort", onAbort, { once: true });
        try {
          timer = setTimeout(() => {
            if (!waiting) return;
            waiting = false;
            timer = null;
            cleanup();
            if (signal.aborted) {
              reject(signal.reason);
              return;
            }
            try { resolve(callback()); }
            catch (error) { reject(error); }
          }, delay);
        } catch (error) {
          waiting = false;
          cleanup();
          reject(error);
        }
      });
    }

    function postUnit(session, callback, options) {
      if (session.native) {
        const nativeOptions = { signal: options.signal, delay: options.delay };
        if (!options.dynamic) nativeOptions.priority = options.priority;
        return session.scheduler.postTask(callback, nativeOptions);
      }
      // Không sắp xếp theo options.priority trong đường timer.
      return timerPost(callback, options);
    }

    function stopSession(announce = true) {
      const session = active;
      if (!session) return;
      // Thu hồi quyền ghi trước khi phát bất kỳ tín hiệu hủy nào.
      active = null;
      session.live = false;
      session.indexController.abort();
      session.summaryController.abort();
      controls();
      if (announce) ui.status.textContent =
        `Đã dừng phiên ${session.id}; giữ ${session.cursor}/12 dòng đã thêm.`;
    }

    function fail(session, error) {
      if (!current(session)) return;
      note(session, `Lỗi phiên: ${String(error?.name ?? "Error")}.`);
      stopSession(false);
      ui.status.textContent = "Phiên gặp lỗi và đã dừng. Có thể mở một phiên mới.";
    }

    function maybeFinish(session) {
      if (!current(session) || !session.indexDone || session.pendingSummary !== 0) return;
      note(session, "Danh mục và các yêu cầu đã nhận đều hoàn tất.");
      stopSession(false);
      ui.status.textContent =
        `Phiên ${session.id} hoàn tất 12 dòng và ${session.summaryCount} tóm tắt.`;
    }

    async function buildCatalog(session) {
      try {
        while (current(session) && session.cursor < session.records.length) {
          await postUnit(session, () => {
            if (!current(session)) return;
            const end = Math.min(session.cursor + 3, session.records.length);
            const fragment = document.createDocumentFragment();
            for (let i = session.cursor; i < end; i += 1) {
              const item = session.records[i];
              const row = document.createElement("li");
              row.textContent = `${item.title} — ${item.minutes} phút`;
              fragment.append(row);
            }
            ui.catalog.append(fragment);
            session.cursor = end;
            ui.progress.value = end;
            ui.count.textContent = `${end}/12 bản ghi.`;
            note(session, `Danh mục: ${end}/12; chính sách ${session.priority}.`);
          }, {
            signal: session.indexController.signal,
            priority: session.priority,
            dynamic: session.dynamic,
            delay: 180
          });
        }
        if (!current(session)) return;
        session.indexDone = true;
        controls();
        maybeFinish(session);
      } catch (error) {
        if (current(session)) fail(session, error);
      }
    }

    function startSession() {
      if (!hasAbort) return;
      const priority = ui.priority.value;
      if (!allowedPriorities.has(priority)) {
        ui.status.textContent = "Mức ưu tiên danh mục không hợp lệ.";
        return;
      }
      stopSession(false);
      try {
        const native = hasPostTask && !ui.force.checked;
        const dynamic = native && hasTaskController;
        const session = {
          id: ++nextId, live: true, native, dynamic,
          scheduler: native ? globalThis.scheduler : null,
          priority, cursor: 0, indexDone: false,
          pendingSummary: 0, summaryCount: 0, lines: [],
          records: items.map(item => ({ ...item })),
          indexController: dynamic
            ? new globalThis.TaskController({ priority })
            : new globalThis.AbortController(),
          summaryController: new globalThis.AbortController()
        };
        active = session;
        ui.catalog.replaceChildren();
        ui.progress.value = 0;
        ui.count.textContent = "0/12 bản ghi.";
        ui.result.textContent = "Chưa có tóm tắt trong phiên này.";
        ui.policy.textContent = !native
          ? "Đường timer: không có ưu tiên, chỉ giữ công việc nhỏ và quyền hủy."
          : dynamic
            ? "Native: danh mục lấy ưu tiên từ TaskSignal; có thể đổi khi còn việc."
            : "Native: danh mục dùng ưu tiên cố định; đổi ở phiên kế tiếp.";
        controls();
        note(session, `Bắt đầu phiên ${session.id}; ${native ? "native" : "timer"}.`);
        ui.status.textContent = `Đã nhận phiên ${session.id}.`;
        void buildCatalog(session);
      } catch (error) {
        if (active) fail(active, error);
        else {
          controls();
          ui.status.textContent = "Không khởi tạo được phiên; chưa chạy công việc.";
        }
      }
    }

    async function createSummary() {
      const session = active;
      if (!session || !current(session) || session.summaryCount >= 3) return;
      const selected = session.records.find(item => item.id === ui.lesson.value);
      if (!selected) {
        ui.status.textContent = "Không tìm thấy bài đã chọn trong phiên này.";
        return;
      }
      const snapshot = { ...selected };
      session.summaryCount += 1;
      const requestNumber = session.summaryCount;
      session.pendingSummary += 1;
      controls();
      try {
        const text = await postUnit(session, () => {
          if (!current(session)) return null;
          const result = `${snapshot.title}: ${snapshot.minutes} phút luyện tập.`;
          ui.result.textContent = result;
          note(session, `Tóm tắt ${snapshot.id}; yêu cầu ${requestNumber}/3.`);
          return result;
        }, {
          signal: session.summaryController.signal,
          priority: "user-blocking", dynamic: false, delay: 0
        });
        if (current(session) && text !== null) {
          ui.status.textContent = "Đã tạo tóm tắt của bài chọn lúc bấm.";
        }
      } catch (error) {
        if (current(session)) fail(session, error);
      } finally {
        session.pendingSummary -= 1;
        if (current(session)) {
          controls();
          maybeFinish(session);
        }
      }
    }

    function changePriority() {
      const session = active;
      if (!session || !current(session) || !session.dynamic || session.indexDone) return;
      const next = ui.priority.value;
      if (!allowedPriorities.has(next)) {
        ui.priority.value = session.priority;
        ui.status.textContent = "Không nhận mức ưu tiên ngoài hợp đồng.";
        return;
      }
      try {
        session.indexController.setPriority(next);
        session.priority = next;
        note(session, `Đổi ưu tiên danh mục thành ${next}.`);
        ui.status.textContent = "Đã đổi ưu tiên nhóm danh mục, không đổi tóm tắt.";
      } catch (error) {
        ui.priority.value = session.priority;
        fail(session, error);
      }
    }

    ui.start.addEventListener("click", startSession);
    ui.stop.addEventListener("click", () => stopSession(true));
    ui.summary.addEventListener("click", () => { void createSummary(); });
    ui.priority.addEventListener("change", changePriority);
    window.addEventListener("pagehide", () => stopSession(false));
    controls();
  </script>
</body>
</html>
```

### 6.2. Vì sao chọn cấu trúc này?

**Một phiên là một chủ sở hữu kết quả.** Dữ liệu, số lượng yêu cầu, controller và nhật ký thuộc đối tượng `session`, thay vì những biến toàn cục có thể trộn giữa hai lần bắt đầu. `active === session` là điều kiện nhận quyền. `live` nêu rõ vòng đời đã kết thúc, không dùng “controller còn tồn tại trong bộ nhớ” để suy ra phiên vẫn hoạt động.

**Hai controller tách hai nhóm việc.** Danh mục có thể đổi ưu tiên nhưng tóm tắt vẫn là yêu cầu ngắn riêng. Dừng phiên hủy cả hai nhóm. Bộ chọn ưu tiên không nâng những kết quả tóm tắt cũ hay một phiên trước. Trong đường native động, `postUnit` cố ý không đặt `nativeOptions.priority`; nếu thêm field đó, nút đổi ưu tiên sẽ không còn ý nghĩa với callback đã đăng theo cách ấy.

**Hủy không phải chứng cứ duy nhất chống ghi muộn.** Callback và phần sau `await` đều kiểm tra `current`. Kể cả khi một continuation đã sẵn sàng nhưng không còn phiên hiện hành, nó không được xóa nhật ký, đổi `status` hoặc bật/tắt nút của phiên mới. Việc giảm `pendingSummary` cũ chỉ sửa đối tượng cũ, không tự chiếm lại quyền UI.

**Giới hạn đến từ cấu trúc, không từ tốc độ máy.** Danh sách có đúng 12 bản ghi, mẩu có tối đa 3, tóm tắt tối đa 3. Không tăng dữ liệu để tạo “cạnh tranh ưu tiên” giả. Nhật ký có tối đa 40 dòng. Mục tiêu là quan sát chính sách và trạng thái, không đo năng lực CPU.

**Đường timer có cùng phép biến đổi nhưng hợp đồng thấp hơn.** Nó nhận cùng callback và tín hiệu, gỡ timer cùng listener khi kết thúc chờ, nhưng không đọc `options.priority` để xếp lại hàng đợi. Câu “vẫn dùng được” chỉ nói về kết quả, khả năng dừng và giới hạn ứng dụng. [HTML Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers) là cơ sở cho callback timer, không biến timer thành Scheduler API.

### 6.3. Các nhánh biên đã được quyết định trước

| Tình huống | Hành vi của mẫu | Không được suy diễn thêm |
| --- | --- | --- |
| Không có `postTask` | Dùng timer và ghi nhãn không ưu tiên | Không phải bản sao ngữ nghĩa scheduler |
| Có `postTask`, thiếu `TaskController` | Dùng ưu tiên cố định cùng `AbortController` | Không hứa đổi hàng đợi cũ qua select |
| Người học ép timer | Chốt đường timer cho cả phiên | Không đổi đường giữa chừng |
| Chọn một bài rồi đổi select trước lúc callback chạy | Dùng bản chụp lúc bấm | Không đọc lại đầu vào mới cho yêu cầu cũ |
| Bấm tóm tắt lần thứ tư | Handler từ chối và nút đã bị vô hiệu | Không đăng thêm callback ngoài ngân sách |
| Bấm bắt đầu khi phiên trước đang chờ | Thu hồi phiên trước, hủy rồi tạo phiên mới | `catch` cũ không được làm UI mới báo lỗi |
| Bấm dừng khi đã có một phần danh mục | Giữ các dòng đã thêm, dừng phần còn lại | Không hoàn tác những callback đã hoàn tất |
| Danh mục xong nhưng tóm tắt còn chờ | Chờ các yêu cầu đã nhận rồi kết thúc | Không kết thúc phiên sớm rồi làm mất kết quả hợp lệ |
| Callback phát sinh lỗi | Dừng phiên, hiển thị câu lỗi, không chạy lại bằng đường khác | Không coi mọi rejection là “trình duyệt không hỗ trợ” |
| Trang đi qua `pagehide` | Phiên hiện hành bị dừng | Không hứa browser sẽ cho chạy mọi cleanup khi tiến trình bị kết thúc |

Một giới hạn cố ý khác: mã script được nạp một lần cho trang tĩnh. Nếu nhúng lab vào ứng dụng có mount/unmount riêng, cần thêm quyền sở hữu cho các listener cấp trang; không gọi lại cả script để đăng chồng handler. Việc đổi trang của framework không nhất thiết đồng nghĩa với `pagehide`.

## 7. Cách quan sát mà không tự tạo bảo đảm giả

### 7.1. Lượt cơ sở

1. Để ưu tiên `background`, không ép timer rồi bắt đầu.
2. Đọc dòng chính sách để biết đường nào thực sự được chọn.
3. Chờ danh mục đạt 12/12. Xác nhận đúng 12 dòng, không thêm dòng trùng.
4. Mở phiên khác, chọn “Sự kiện nút bấm”, bấm tạo tóm tắt rồi đổi select sang bài khác.
5. Đối chiếu kết quả tóm tắt với bài đã chọn lúc bấm.

Không dùng một thứ tự dòng log cụ thể làm điều kiện duy nhất. Callback danh mục có khoảng chờ 180 ms còn callback tóm tắt không có, nên việc tóm tắt xuất hiện trước danh mục **không riêng nó chứng minh** bộ lập lịch ưu tiên đã quyết định thứ tự ấy.

### 7.2. Đổi ưu tiên

Trên đường native động, đổi `background` sang `user-visible` khi còn mẩu danh mục. Nhật ký xác nhận handler đã gọi thay đổi và chính sách ứng dụng đã cập nhật. Có thể đọc thêm `session.indexController.signal.priority` trong một bộ kiểm thử có quyền giữ đối tượng phiên, nhưng đó cũng chỉ là trạng thái tín hiệu, không phải ảnh của mọi hàng đợi nội bộ engine.

Trên đường native cố định hoặc timer, bộ chọn bị khóa trong phiên. Mở phiên mới để chọn chính sách khác. Không gỡ `disabled` bằng công cụ rồi coi hành vi ngoài hợp đồng là một tính năng được hỗ trợ; handler vẫn có điều kiện bảo vệ tương ứng.

### 7.3. Dừng và bắt đầu lại

Bấm dừng trước mẩu đầu, sau một mẩu và gần lúc hoàn tất. Sau đó bắt đầu ngay phiên mới. Quan sát danh mục mới chỉ chứa dữ liệu của phiên mới, nhật ký không bị dòng lỗi cũ ghi đè và các nút khớp với phiên hiện hành.

Không thể bảo đảm mọi lần bấm đều rơi vào đúng cửa sổ chờ trên mọi máy. Trong kiểm thử tự động của controller, dùng hàng đợi có điều khiển để đặt đúng trạng thái biên; ghi rõ đó là mock, không gắn tên “đã kiểm chứng scheduler native” cho kết quả này.

### 7.4. Bàn phím và phản hồi hỗ trợ

Đi từ cấu hình tới bắt đầu, chọn bài, yêu cầu tóm tắt và dừng bằng bàn phím. Mẫu dùng button/select/checkbox HTML gốc, có nhãn, không chặn Tab và không tự di chuyển focus khi callback đến. Nhật ký không phải live region; `role="status"` chỉ dành cho thông báo ngắn của tác vụ. Phải tự kiểm tra tên điều khiển, viền focus, đường tab và thông báo thực tế với tổ hợp browser/công nghệ hỗ trợ phù hợp. Cấu trúc markup không tự chứng minh trải nghiệm nghe hay thao tác đã đạt yêu cầu.

## 8. Khi nào dùng postTask, khi nào cần một công cụ khác?

Nếu việc đã nằm trong hàm bất đồng bộ và chỉ cần tạo điểm nhường phù hợp, có thể xem `scheduler.yield()`. Nó có cách xử lý continuation riêng, không chỉ là một tên khác của timer. Tham khảo [hợp đồng `yield()`](https://developer.mozilla.org/en-US/docs/Web/API/Scheduler/yield), nhưng đừng mặc định mọi chuỗi bất đồng bộ đều giữ ưu tiên qua bất kỳ API nào. Bài hiện tại chọn đăng từng mẩu mới với nguồn ưu tiên tường minh để giảm phạm vi suy luận.

`requestAnimationFrame` phù hợp khi công việc gắn với cập nhật hình ảnh trước một lần render thích hợp; nó không thay `background`. `requestIdleCallback` phục vụ cơ hội rảnh theo hợp đồng riêng, không tương đương “mọi công việc ưu tiên thấp”. Web Worker có thể phù hợp cho tính toán có thể tách khỏi DOM. Những lựa chọn này cần xem quyền truy cập dữ liệu và vòng đời, không chỉ so tên mức ưu tiên.

Đối với tác vụ thực tế, hãy viết trước một bảng ngắn:

| Quyết định | Câu trả lời mẫu |
| --- | --- |
| Đầu vào đã ổn định chưa? | Chụp 12 bản ghi và ID yêu cầu lúc nhận |
| Một đơn vị công việc là gì? | Biến đổi tối đa 3 bản ghi nhỏ |
| Ai được giữ kết quả? | Chỉ phiên còn hiện hành |
| Phần nào có thể lùi? | Danh mục chuẩn bị trước |
| Phần nào là yêu cầu ngắn trực tiếp? | Câu tóm tắt một bài |
| Khi thiếu API, điều gì vẫn đúng? | Kết quả, giới hạn, dừng và chống ghi cũ |
| Điều gì không còn cam kết? | Ưu tiên và việc đổi ưu tiên |
| Khi nào hoàn tất? | Danh mục xong và không còn yêu cầu đã nhận đang chờ |

Nếu không trả lời được các câu trên, thêm `priority` thường chỉ che một thiết kế vòng đời chưa rõ.

## 9. Kế hoạch kiểm thử theo lớp bằng chứng

Bảng sau là kế hoạch để tự thực hiện. Trạng thái “chưa chạy” phải được giữ nguyên cho mọi phần chưa có quan sát thật; không thay bằng “đạt” chỉ vì mã parse được.

| Ca | Cách thiết lập | Điều cần đối chiếu |
| --- | --- | --- |
| 1. Hoàn tất native | API hiện diện, không ép timer | 12 dòng, 4 mẩu danh mục, phiên tự kết thúc |
| 2. Ép dự phòng | Chọn ép timer trước khi bắt đầu | Chính sách ghi không ưu tiên; vẫn đủ 12 dòng |
| 3. Native cố định | Môi trường thử không cấp `TaskController` | `options.priority` có mặt, selector khóa trong phiên |
| 4. Native động | Có `TaskController`, đổi mức lúc đang chờ | Danh mục không truyền priority cố định; tóm tắt vẫn cố định riêng |
| 5. Hủy trước callback | Hàng đợi điều khiển hoặc bấm trong khoảng chờ | Không có dòng mới của phiên đã dừng |
| 6. Dừng sau một mẩu | Cho một callback danh mục hoàn tất | Giữ 3 dòng đã thêm, không hoàn tất giả 12 dòng |
| 7. Phiên thay thế | Khởi động lại khi còn promise phiên cũ | Continuation cũ không thay UI mới |
| 8. Chụp lựa chọn | Bấm tóm tắt rồi đổi select | Kết quả của ID được chụp, không phải ID mới |
| 9. Ngân sách tóm tắt | Gọi handler hơn 3 lần trong một phiên | Chỉ 3 yêu cầu được nhận |
| 10. Lỗi callback | Stub callback ném lỗi có kiểm soát | Dừng đúng phiên, không chạy lại qua timer |
| 11. Hoàn tất lệch thứ tự | Giữ tóm tắt tới sau mẩu danh mục cuối | Phiên đợi yêu cầu đã nhận, kết thúc đúng một lần |
| 12. Trạng thái hỗ trợ tối thiểu | Không có AbortController | Nút bắt đầu khóa và có giải thích |
| 13. Bàn phím | Browser thật, chỉ dùng bàn phím | Nhãn, Tab, kích hoạt nút, focus không bị giật |
| 14. Công nghệ hỗ trợ | Ghi rõ browser, hệ điều hành, AT và phiên bản | Tên/role/trạng thái/thông báo theo hành trình |

Tách kết quả thành các lớp:

- **Tĩnh:** JavaScript hợp cú pháp, ID không trùng, nhãn trỏ đúng, code fence không bị cắt.
- **Logic có điều khiển:** callback, timer, tín hiệu và Promise do harness điều khiển; kiểm tra bất biến, lỗi và phiên cũ.
- **Native scheduler:** quan sát API thật, khả năng nhận tùy chọn, đổi ưu tiên và hủy trong môi trường ghi nhận cụ thể.
- **Trải nghiệm:** quan sát render, phản hồi bàn phím và công nghệ hỗ trợ. Đây không phải kết luận tự suy từ lớp trước.

Không có thử nghiệm nào trong bài yêu cầu tạo công việc nặng, chạy liên tục, gửi mạng hoặc cố làm trang mất phản hồi. Bộ kiểm thử nên điều khiển hàng chờ thay vì dùng tải giả để ép thứ tự.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Mọi callback đều mang user-blocking | Không còn phân biệt việc chặn thao tác với chuẩn bị trước | Viết chính sách theo tác vụ; giữ danh mục background khi nó không chặn bước tiếp theo |
| Chờ ưu tiên cao ngắt callback hiện hành | Đoạn JavaScript đồng bộ vẫn giữ luồng tới khi kết thúc | Chia thành mẩu nhỏ như ba bản ghi của lab; không chỉ đổi nhãn cho một khối lớn |
| Đặt priority rồi trông đợi setPriority đổi tác vụ ấy | Nguồn cố định đã được chọn thay vì nguồn TaskSignal | Với nhóm động, chỉ truyền signal và delay; kiểm tra đối tượng tùy chọn thực sự gửi đi |
| Chỉ kiểm tra đối tượng scheduler | Phương thức hoặc TaskController cần cho nhánh đó có thể thiếu | Kiểm tra postTask, yield và setPriority riêng; không gọi yield trong lab không cần nó |
| Gọi timer dự phòng là ưu tiên tương đương | Callback chạy được không chứng minh thứ tự ưu tiên | Ghi rõ nhánh timer không ưu tiên; kiểm tra kết quả, giới hạn và hủy riêng |
| Retry callback bằng timer sau mọi rejection native | Callback có thể đã tạo tác dụng trước khi lỗi, gây kết quả lặp | Chốt đường ở đầu phiên; dừng/báo lỗi đúng phiên thay vì tự chạy lại |
| Chỉ abort mà không kiểm tra phiên | Continuation đã sẵn sàng vẫn có thể đến sau khi UI được thay thế | Thu hồi active trước abort và kiểm tra current ngay trước mỗi điểm ghi |
| Chỉ kiểm tra trước await | Phiên có thể bị thay thế trong lúc chờ | Kiểm tra lại sau await, trong catch/finally có chạm UI; chỉ sửa bộ đếm của đúng đối tượng cũ |
| Một controller quản lý mọi loại công việc | Hủy hoặc đổi ưu tiên lan sang nhóm không cùng ý định | Tách danh mục và tóm tắt; chỉ hủy cả hai tại điểm kết thúc toàn phiên |
| Dùng delay như deadline hoặc bằng chứng ưu tiên | Tóm tắt delay 0 và danh mục delay 180 có điều kiện sẵn sàng khác nhau | Báo delay minh họa là khoảng chờ tối thiểu, không dùng thứ tự log ấy để kết luận engine ưu tiên |
| Kết thúc ngay khi danh mục đủ 12 dòng | Một tóm tắt đã được nhận có thể vẫn chờ | Chỉ hoàn tất khi indexDone và pendingSummary bằng 0; không bỏ kết quả hợp lệ |
| Dán nhãn native PASS cho mock log | Hàng đợi có điều khiển chỉ chứng minh logic của ứng dụng | Ghi rõ lớp bằng chứng và phần chưa chạy; kiểm thử API thật/bàn phím/AT bằng lượt riêng |

## Bài thực hành

Năm nhiệm vụ độc lập sau dùng dữ liệu hư cấu và ngân sách hữu hạn của lab. Mỗi nhiệm vụ bắt đầu từ bản sao nguyên gốc, trừ khi đề nói rõ thay đổi. Không tạo tải nặng để ép thứ tự; nếu cần đặt callback đúng trạng thái, dùng hàng đợi kiểm thử có điều khiển và gọi đúng tên lớp bằng chứng đó.

### Bài 1. Theo dấu nguồn ưu tiên

**Đầu vào:** phiên chọn background; xét lần lượt nhánh native động, native cố định và yêu cầu tóm tắt native của mã gốc. **Đầu ra:** bảng ba hàng ghi signal thuộc controller nào, priority có được truyền không, delay bao nhiêu và thao tác đổi danh mục sang user-visible ảnh hưởng hàng nào. Giải thích vì sao chuỗi ưu tiên trong log không đủ để trả lời.

### Bài 2. Hủy không cần dựa vào tên lỗi

**Đầu vào:** harness giữ Promise của một tóm tắt phiên A; trước khi Promise hoàn tất, bắt đầu B. Dùng lý do hủy là object giả định `{ code: "REPLACED" }`. **Đầu ra:** lịch thao tác và ít nhất bốn assertion về kết quả, status, nút và active của B sau khi reject A. Tiếp theo gây một lỗi có kiểm soát khi B còn hiện hành và nêu trạng thái khác cần quan sát. Không khẳng định mock đã thử hủy native.

### Bài 3. Giảm ngân sách tóm tắt còn hai

**Đầu vào:** vẫn 12 bản ghi và tối đa ba bản ghi mỗi mẩu, nhưng chỉ nhận hai yêu cầu tóm tắt trong phiên. **Đầu ra:** một hằng số ngân sách dùng cho handler, trạng thái nút và dòng log; handler từ chối cả lời gọi trực tiếp lần thứ ba; danh mục vẫn đúng bốn mẩu. Mô tả ca danh mục xong trước tóm tắt thứ hai và điều kiện kết thúc cần giữ.

### Bài 4. Mô tả đường dự phòng đúng hợp đồng

**Đầu vào:** người học bật ép timer, bắt đầu rồi dừng sau một mẩu. **Đầu ra:** ba câu thông báo: chức năng còn làm được, giới hạn ưu tiên, hành vi dừng. Thêm hai tiêu chí đạt/trượt chứng minh giới hạn công việc và kết quả dừng. Không dùng các cụm “ưu tiên tương đương”, “chạy ngay” hay “đúng 180 ms”.

### Bài 5. Viết báo cáo kiểm thử có ranh giới

**Đầu vào:** chọn ca 7 (phiên thay thế) và ca 13 (bàn phím) của ma trận. **Đầu ra:** hai phiếu kiểm thử, mỗi phiếu có môi trường, bước, kỳ vọng, quan sát, trạng thái và giới hạn kết luận. Với ca 7, chỉ rõ khi nào giải phóng Promise cũ; với ca 13, ghi hành trình nút/select/focus. Nếu chưa dùng browser thật, phần quan sát và trạng thái phải nói chưa chạy, không tự điền đạt.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Đường native | Signal | Field priority | Delay | Đổi ưu tiên danh mục |
| --- | --- | --- | --- | --- |
| Danh mục động | indexController.signal từ TaskController | Không truyền | 180 | Nguồn TaskSignal thay đổi; các tác vụ cùng tín hiệu còn chờ chịu chính sách mới |
| Danh mục cố định | indexController.signal từ AbortController | background ở phiên đầu vào | 180 | Không nhận đổi trong phiên; select bị khóa và handler có guard |
| Tóm tắt | summaryController.signal riêng | user-blocking | 0 | Không bị đổi theo nhóm danh mục |

Có thể kiểm tra recorder của harness đối với đối tượng nativeOptions. Log session.priority chỉ cho biết biến của ứng dụng; nếu lập trình viên vô tình thêm priority cố định trong nhánh động thì log vẫn có thể đổi trong khi nguồn ưu tiên thực sự của lời gọi khác với ý định. Bảng cũng cho thấy hai delay khác nhau, nên tóm tắt xuất hiện trước chưa đủ để gán nguyên nhân cho mức ưu tiên.

### Đáp án bài 2

1. Bắt đầu A, nhận một tóm tắt và giữ Promise của nó ở trạng thái pending trong stub. Ghi lại tham chiếu active A và các tùy chọn đã nhận.
2. Bắt đầu B: active phải trỏ B, A.live phải false, hai signal của A đã aborted. Đọc snapshot UI sau khi B khởi tạo, không dùng snapshot của A làm mốc.
3. Cho Promise A reject bằng object đã nêu, rồi để catch/finally của A được xử lý. Khẳng định active vẫn B; status không biến thành lỗi A; catalog/count của B không bị A thêm/xóa; stop/summary/priority khớp chính sách B. pendingSummary của A được giảm trên đối tượng A, không giảm B.
4. Trong một callback của B còn hiện hành, cho stub ném lỗi kiểm soát trước khi thay đổi DOM. Kỳ vọng active bị thu hồi, nút dừng và tóm tắt khóa, status ghi phiên gặp lỗi. Nhánh này không bị bỏ qua chỉ vì cùng kiểu object hoặc cùng tên lỗi với A.

Điểm quyết định là current(session), không phải tên lỗi. Recorder và Promise do harness điều khiển chứng minh quyền ghi và cách dừng của ứng dụng; chúng không chứng minh engine đã loại bỏ scheduler task thật.

### Đáp án bài 3

Đặt một lần `const SUMMARY_LIMIT = 2;` cùng các hằng số của script. Trong bản sao lab, thay **hai** điều kiện `session.summaryCount >= 3` ở controls và createSummary bằng điều kiện dùng SUMMARY_LIMIT; thay mẫu log `/3` thành nội suy hằng số. Không đổi kích thước mẩu hoặc danh sách. Ba vị trí kết quả có dạng:

```js
// Các dòng thay thế ở đúng hàm tương ứng, không phải một script tự chạy.
const SUMMARY_LIMIT = 2;
// Trong controls:
ui.summary.disabled = !running || session.summaryCount >= SUMMARY_LIMIT;
// Trong createSummary:
if (!session || !current(session) || session.summaryCount >= SUMMARY_LIMIT) return;
// Trong callback ghi nhận tóm tắt:
note(session, `Tóm tắt ${snapshot.id}; yêu cầu ${requestNumber}/${SUMMARY_LIMIT}.`);
```

Rà cả mô tả giao diện và ngân sách trong bản sao bài để không còn câu hứa ba yêu cầu. Một kiểm tra logic nên gọi createSummary ba lần khi hai Promise đầu đang chờ: chỉ hai lời gọi postUnit cho tóm tắt, summaryCount bằng 2, pendingSummary bằng 2; lời gọi thứ ba không tăng bộ đếm. Cho bốn mẩu danh mục xong trước, indexDone trở thành true nhưng phiên vẫn sống. Hoàn tất tóm tắt thứ nhất chưa kết thúc; hoàn tất thứ hai làm pendingSummary về 0 và maybeFinish mới kết thúc. Hằng số thống nhất chống lệch giữa UI và guard, còn điều kiện hoàn tất vẫn phải giữ nguyên.

### Đáp án bài 4

Ba câu có thể dùng:

1. “Phiên dùng timer để chuẩn bị tối đa 12 bản ghi nhỏ và tạo tóm tắt từ bài đã chọn.”
2. “Đường này không hỗ trợ xếp hoặc đổi ưu tiên công việc.”
3. “Dừng sẽ giữ các dòng đã thêm, hủy phần đang chờ và không cho phiên cũ ghi tiếp.”

Tiêu chí thứ nhất: hoàn tất bình thường tạo đúng 12 dòng trong bốn callback danh mục, không vượt ba tóm tắt của bản gốc; callback timer không được gọi thêm chỉ vì cấu hình priority đổi. Tiêu chí thứ hai: sau mẩu đầu có ba dòng, bấm dừng và giải phóng những callback cũ mà harness vẫn giữ; count/catalog/status không nhận dữ liệu mới từ phiên đã mất quyền. Chỉ kiểm tra số phần tử và trạng thái, không lấy chênh lệch mili giây làm đạt/trượt.

### Đáp án bài 5

**Phiếu 7 — logic có điều khiển.** Môi trường: VM/harness cùng phiên bản mã bài, hàng đợi postTask giả ghi tùy chọn và cho giữ Promise. Bước: cho A chạy một mẩu, giữ một tóm tắt A, mở B, sau đó mới settle Promise A, rồi cho B hoàn tất. Kỳ vọng: B giữ quyền ghi, không xuất hiện dòng/câu lỗi A, kết thúc B đúng một lần. Quan sát: điền số callback được giải phóng, snapshot trước/sau và assertion thực sự đã chạy. Trạng thái: PASS chỉ nếu đã chạy và lưu kết quả; nếu mới thiết kế thì NOT_RUN. Giới hạn: không xác nhận ưu tiên native, render hay công nghệ hỗ trợ.

**Phiếu 13 — bàn phím thật.** Môi trường: ghi hệ điều hành, tên/phiên bản browser, mã bài và trạng thái API/ép timer. Bước: dùng Tab tới checkbox/select, Space đổi checkbox nếu muốn, phím mũi tên chọn ưu tiên, kích hoạt Bắt đầu bằng bàn phím, tới select bài và Tạo tóm tắt, rồi Dừng ở lượt còn chạy. Kỳ vọng: tên điều khiển rõ, viền focus nhìn thấy, không chặn Tab, callback không cướp focus; khi một nút bị disabled cần ghi vị trí focus thực tế và đường tiếp tục. Quan sát: nếu chưa chạy, ghi “chưa chạy browser; chưa có quan sát focus”. Trạng thái NOT_RUN, không PASS. Nếu có dùng AT, tạo lượt/ghi môi trường riêng; kiểm tra bàn phím không thay cho bằng chứng thông báo nghe.

Hai phiếu có thể cùng dùng một mã nguồn nhưng không được trộn tên lớp bằng chứng. Quan sát thật khác kỳ vọng thì ghi sai khác, không sửa nhật ký để vừa kết quả dự đoán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao user-blocking không sửa được một callback đồng bộ quá lớn đã bắt đầu chạy?
2. Một postTask nhận cả TaskSignal và options.priority. Nguồn nào quyết định ưu tiên, và signal còn có tác dụng gì?
3. Vì sao timer fallback giữ kết quả đúng nhưng không được gọi là polyfill ưu tiên tương đương?
4. Nếu danh mục đã đủ 12 dòng nhưng một tóm tắt đã nhận vẫn pending, phiên nên kết thúc chưa? Tại sao?
5. Có thể bỏ qua mọi lỗi có tên AbortError mà không xét phiên hiện hành không? Điều gì quan trọng hơn trong lab?
6. Vì sao thiếu scheduler.yield không làm hỏng nhánh postTask của lab, và tại sao một log “tóm tắt trước danh mục” chưa chứng minh engine ưu tiên?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nhãn ưu tiên được dùng khi chọn công việc sẵn sàng, không chèn JavaScript vào giữa callback đồng bộ đang thực hiện. Cần giảm đơn vị công việc và trả quyền cho nền tảng, không chỉ đổi nhãn của khối hiện tại.
2. options.priority chọn nguồn ưu tiên cố định. Signal vẫn là nguồn hủy cho tác vụ hỗ trợ hủy; việc nó là TaskSignal không làm setPriority ghi đè lựa chọn cố định của lời gọi ấy. Nhánh động của lab vì vậy cố ý không truyền field priority.
3. Fallback chạy cùng phép biến đổi, có giới hạn và hủy/guard của ứng dụng, nhưng không cấp ngữ nghĩa hàng đợi TaskSignal hay mức ưu tiên native. Đúng kết quả và đúng ngữ nghĩa lập lịch là hai tiêu chí khác nhau.
4. Chưa. Cần indexDone và pendingSummary bằng 0 để không loại bỏ một kết quả hợp lệ mà phiên đã nhận; sau đó mới thu hồi phiên chung. Một callback danh mục xong không phải toàn bộ ý định người dùng đã xong.
5. Không. Lỗi cùng tên có thể có ý nghĩa khác, còn lý do hủy có thể là giá trị tùy ý. Trong lab, current quyết định quyền ghi; lỗi của phiên còn hiện hành đi vào fail, lỗi/continuation phiên cũ không được chạm UI mới.
6. Lab tự đăng từng mẩu postTask, không gọi yield, nên kiểm tra mỗi khả năng riêng. Danh mục còn có delay 180 trong khi tóm tắt delay 0; khác thời điểm sẵn sàng đã là một lời giải thích khác cho thứ tự log, ngoài ưu tiên hoặc lịch nguồn task khác.

</details>

## Checklist trước khi xuất bản

- [ ] Bảng chính sách giải thích vì sao danh mục và tóm tắt có mức ưu tiên khác nhau.
- [ ] Tách rõ postTask, TaskController/setPriority, yield và AbortController trong kiểm tra hỗ trợ.
- [ ] Lời gọi danh mục động không truyền priority cố định; lời gọi tóm tắt dùng controller riêng.
- [ ] Chốt native/fallback khi bắt đầu phiên; không retry callback có thể đã chạy bằng một đường khác.
- [ ] Dữ liệu đầu vào và ID tóm tắt được chụp tại lúc nhận, không bị select đổi muộn làm lệch.
- [ ] Mỗi mẩu tối đa ba bản ghi; danh mục tối đa 12; tóm tắt tối đa ngân sách đã công bố.
- [ ] Thu hồi quyền phiên trước khi abort và kiểm tra current ở callback, catch/finally có ghi UI.
- [ ] Dừng giữ kết quả đã thêm nhưng không nhận dòng, thông báo hoặc thay đổi nút từ phiên cũ.
- [ ] Điều kiện hoàn tất bao gồm danh mục xong và không còn tóm tắt đã nhận đang chờ.
- [ ] Fallback được ghi rõ không ưu tiên; không dùng delay/log như cam kết deadline hoặc paint.
- [ ] Chạy riêng lượt bàn phím/AT phù hợp hoặc ghi NOT_RUN, không thay bằng kết quả mock.
- [ ] Kiểm tra UTF-8, fence/details/bảng, đáp án 1–1 và nguồn tương thích theo ngày trước khi xuất bản.

## 10. Điều cần mang theo

Scheduler API hữu ích khi ứng dụng đã biết các nhóm công việc cần được phân biệt. Mức ưu tiên không thay phụ thuộc dữ liệu, không ngắt JavaScript đồng bộ và không tự thu hồi kết quả cũ. Một thiết kế có thể kiểm tra được nên bắt đầu từ đơn vị công việc nhỏ, chủ sở hữu phiên, quyền hủy và điều kiện hoàn tất.

Khi hỗ trợ khác nhau giữa browser, giữ rõ hợp đồng tối thiểu: kết quả đúng, công việc hữu hạn, dừng được và không ghi đè phiên mới. Đường không có ưu tiên cần được gọi đúng tên. Khi đo hoặc kiểm thử, chỉ kết luận điều lớp bằng chứng thực sự cho phép.

## Tài liệu tham khảo

- [WICG — Prioritized Task Scheduling](https://wicg.github.io/scheduling-apis/): bề mặt API, mức ưu tiên, TaskSignal và thuật toán lập lịch; lưu ý trạng thái dự thảo.
- [MDN — Scheduler.postTask](https://developer.mozilla.org/en-US/docs/Web/API/Scheduler/postTask): tham số, Promise, ưu tiên cố định và tín hiệu.
- [MDN — TaskController.setPriority](https://developer.mozilla.org/en-US/docs/Web/API/TaskController/setPriority): thay ưu tiên qua controller và giới hạn tác vụ đã cố định ưu tiên.
- [WHATWG DOM — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): tín hiệu, lý do hủy và trách nhiệm của API tích hợp.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): cơ sở của đường dự phòng timer, không phải hợp đồng ưu tiên.
- [MDN — Scheduler.yield](https://developer.mozilla.org/en-US/docs/Web/API/Scheduler/yield): tiếp tục sau điểm nhường; không phải phụ thuộc bắt buộc của lab.
- [MDN Browser Compatibility Data — Scheduler](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/Scheduler.json) và [TaskController](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/TaskController.json): dữ liệu tương thích cần đối chiếu lại theo ngày và môi trường mục tiêu.
