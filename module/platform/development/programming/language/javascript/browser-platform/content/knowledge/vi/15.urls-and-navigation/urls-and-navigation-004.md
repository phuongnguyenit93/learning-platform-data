# Lưu trạng thái điều hướng bằng history.pushState và replaceState

> **Trọng tâm bài học:** Thiết kế mốc điều hướng cho danh mục có bộ lọc, tách route chia sẻ được, bản nháp và cách trình bày theo từng mốc. **Nguyên tắc cốt lõi:** Chỉ ghi history khi chấp nhận một ý định rõ ràng; khi Back/Forward phục hồi một mốc, chỉ đọc URL/state rồi render, không ghi ngược vào lịch sử.

## Mục tiêu học tập

- Phân loại route, bản nháp, dữ liệu dẫn xuất và gợi ý trình bày theo đúng nơi sở hữu.
- Chọn `pushState`, `replaceState` hoặc không ghi cho từng hành động và giải thích tác động lên mốc hiện tại.
- Thiết kế packet nhỏ có phiên bản, kiểm tra route với URL và xử lý state thiếu hoặc không tương thích.
- Áp dụng luồng ghi–đọc lại–render riêng với luồng phục hồi chỉ đọc sau `popstate`.
- Kiểm chứng trường hợp no-op, giữ bản nháp khi sửa cách xem và dừng ghi sau lỗi mà không tự chuyển trang.
- Tách bằng chứng kiểm thử parser/controller khỏi traversal native, focus và thông báo của công nghệ hỗ trợ.

Một danh mục bài học có thể đổi bộ lọc mà không tải tài liệu mới. Tuy nhiên, đổi danh sách đang thấy và tạo một mốc để nút Quay lại hoạt động là hai quyết định khác nhau. Nếu mỗi lần gõ đều thêm một mốc, người học phải bấm Quay lại nhiều lần chỉ để thoát khỏi một ô nhập. Nếu chỉ thay giao diện trong bộ nhớ, tải lại trang hoặc mở địa chỉ đó trong tab khác lại mất bộ lọc.

Bài này thiết kế một danh mục JavaScript nhỏ có ba ranh giới rõ ràng: trạng thái lúc mở trang, bản nháp đang chỉnh và lựa chọn đã chấp nhận. Ta dùng `replaceState()` để ghi lại mốc hiện tại, dùng `pushState()` cho một lựa chọn điều hướng mới, rồi dựng lại giao diện từ URL khi người dùng duyệt lịch sử.

Phạm vi là ứng dụng trong trình duyệt với dữ liệu giả lập cố định. Ví dụ không gửi biểu mẫu, không gọi API, không chuyển sang website khác và không dùng history làm kho dữ liệu lâu dài.

## 1. Kiến thức chuẩn bị và phạm vi

Bạn cần biết DOM, sự kiện `submit`/`change`, đối tượng JavaScript, `URL` và `URLSearchParams`. Để quan sát lịch sử thật, hãy dùng một tab riêng chỉ mở tệp thực hành này. Không dán mã vào Console của một ứng dụng đang làm việc.

Không cần xây một router tổng quát. Mục tiêu là một hợp đồng nhỏ có thể kiểm tra và giữ đúng khi bổ sung chức năng.

## 2. Một giao diện, ba nơi chứa trạng thái

Đừng bắt đầu bằng câu hỏi “đưa cả object nào vào pushState?”. Hãy lập bảng quyền sở hữu trước.

| Loại dữ liệu của danh mục | Nơi giữ trong bài | Khi nào cập nhật |
| --- | --- | --- |
| Chủ đề đang áp dụng: tất cả, DOM hoặc sự kiện | URL của mốc | Khi người dùng áp dụng bộ lọc |
| Thứ tự: theo tên hoặc thời lượng | URL của mốc | Khi người dùng áp dụng bộ lọc |
| Cách trình bày gọn cho riêng mốc hiện tại | Bản ghi `history.state` | Khi áp dụng hoặc chủ động cập nhật cách xem |
| Giá trị vừa chọn nhưng chưa áp dụng | Các control của form | Trong lúc chỉnh, không ghi history |
| Danh sách bài và tổng thời lượng | Dẫn xuất từ dữ liệu cố định cùng route | Mỗi lần render trạng thái đã chấp nhận |
| Thông báo “đã lưu”, lỗi ghi hoặc có bản nháp | DOM của phiên đang chạy | Sau hành động liên quan |

Trong bài, **route** chỉ là cặp `{ topic, order }`. Một route không chứa node DOM, callback, Promise hay toàn bộ danh mục.

Địa chỉ mẫu dùng phần fragment:

`#history-lab?topic=dom&order=minutes`

Đây là quy ước riêng của lab, không phải cú pháp router bắt buộc của History API. Hai tham số có miền giá trị hữu hạn. Phần đường dẫn và query có sẵn của tệp được giữ nguyên; mã chỉ sở hữu fragment bắt đầu bằng `history-lab?`.

Chọn fragment giúp lab tập trung vào tài liệu hiện tại và không đòi máy chủ có tuyến đường mới. Nó cũng làm giới hạn dễ thấy: trang có router fragment hoặc liên kết neo riêng không thể gắn lab này vào mà không thống nhất lại quyền sở hữu URL.

### 2.1. Tại sao không lưu cả kết quả trong state?

Danh sách có thể tính lại từ route và nguồn dữ liệu. Nếu vừa lưu route, vừa lưu một bản danh sách độc lập, bạn tạo thêm câu hỏi: khi chúng khác nhau thì tin bên nào?

Trong ứng dụng thật, state có thể chứa gợi ý phục hồi giao diện, nhưng không nên trở thành bản sao không giới hạn của cache. Để mở một URL từ tab mới, ứng dụng vẫn cần con đường dựng giao diện mà không dựa vào state của tab cũ.

### 2.2. Trạng thái riêng theo mốc không phải bí mật

Cách xem gọn trong ví dụ không nằm trong URL. Điều đó chỉ nói rằng người nhận đường dẫn không được hứa sẽ thấy cùng cách trình bày. Nó không biến `history.state` thành nơi lưu bí mật.

Chỉ ghi dữ liệu giả định nhỏ và đủ dùng. Không đưa token, mật khẩu, bản ghi cá nhân hoặc nội dung biểu mẫu nhạy cảm vào URL hay state để “tiện khôi phục”.

## 3. Đọc đúng hợp đồng push và replace

Cú pháp thường dùng là:

```javascript
history.pushState(data, "", url);
history.replaceState(data, "", url);
```

`pushState` thêm một mốc; `replaceState` thay dữ liệu/URL của mốc hiện tại. Tham số thứ hai vẫn phải truyền, và chuỗi rỗng là lựa chọn thông thường. Cả hai không tự dựng nội dung DOM. Việc gọi chúng không tự phát `popstate`; đổi fragment thông qua hai phương thức này cũng không phải luồng `hashchange` thông thường. Các giới hạn URL và điều kiện hoạt động được quy định trong [WHATWG History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface).

Bảng dưới là **chính sách của danh mục**, không phải quy tắc bắt buộc cho mọi sản phẩm:

| Hành động | Quyết định của lab | Điều người dùng mong đợi |
| --- | --- | --- |
| Vừa mở trang | replace một snapshot ban đầu | Có dữ kiện phục hồi cho mốc đang đứng |
| Đổi select nhưng chưa bấm áp dụng | Không ghi | Quay lại không duyệt qua các bản nháp |
| Áp dụng route khác | push | Có thể trở về route trước |
| Áp dụng lại cùng route, cùng cách xem | Không ghi | Không tạo mốc trùng vô ích |
| Cùng route nhưng đổi cách xem gọn | replace | Sửa cách nhìn của mốc này |
| Chỉ bấm cập nhật cách xem | replace, không áp dụng route đang nháp | Không vô tình chấp nhận bộ lọc chưa lưu |
| Trở lại một mốc qua Back/Forward | Đọc và render, không ghi | Không tạo vòng lặp lịch sử |

**Replace không phải quay lại.** Nó sửa mốc hiện hành, không chọn mốc phía trước hay xóa sạch cả phiên duyệt.

**Push không phải lưu tài liệu.** Việc ghi state không thay cho lưu bài học, gửi dữ liệu lên máy chủ hoặc ghi file. Tên nút của lab nói “mốc bộ lọc” để không gây nhầm lẫn này.

### 3.1. Tránh một mốc cho mỗi thay đổi nhỏ

Bạn có thể gặp hai cách thiết kế hợp lý:

1. Người dùng chỉnh bản nháp rồi bấm Áp dụng. Chỉ lúc đó mới push.
2. Giao diện lọc ngay, nhưng có chính sách replace trong cùng một lượt tương tác rồi chốt mốc theo một ranh giới rõ ràng.

Lab chọn cách thứ nhất để thứ tự hành động dễ kiểm tra. Không dùng timer để đoán lúc người dùng “đã nhập xong”. Nếu đổi sang cách thứ hai, cần định nghĩa lại hành vi Quay lại, hủy bản nháp và phục hồi focus, không chỉ thay push bằng replace trong một handler.

### 3.2. Địa chỉ mới phải thuộc đúng tài liệu và hợp đồng

History API không cho phép viết tùy ý một địa chỉ bất kỳ lên thanh địa chỉ. Với tài liệu HTTP(S), cùng origin là điều kiện quan trọng, nhưng không phải lý do bỏ qua kiểm tra tuyến đường của ứng dụng. Với loại URL khác, quy tắc rewrite còn có giới hạn riêng. Bài chỉ tạo fragment từ các enum đã kiểm tra và giữ phần còn lại của URL.

Không xây tính năng “đổi tên đường dẫn cho đẹp” nếu tải lại địa chỉ đó không thể dựng đúng giao diện. Với một ứng dụng dùng path route, máy chủ cần trả đúng ứng dụng/tài liệu cho đường dẫn đó. Lab fragment không chứng minh cấu hình máy chủ này.

## 4. State là snapshot có schema, không phải object sống

History sử dụng quy trình tuần tự hóa cho lưu trữ, không lưu liên kết sống tới object đầu vào. Nó không phải cơ chế JSON tùy ý, và không phải mọi giá trị JavaScript đều phù hợp. Xem [WHATWG structured serialization](https://html.spec.whatwg.org/multipage/structured-data.html#structuredserializeforstorage).

Bản ghi của lab có cấu trúc nhỏ:

```javascript
const packet = {
  app: "history-state-lab",
  version: 1,
  route: { topic: "dom", order: "title" },
  compact: false,
  writeId: 3
};
```

`app` và `version` giúp nhận biết schema mình hiểu. `route` trong state là bản đối chiếu với URL, không giành quyền làm nguồn route chính. `writeId` là số chẩn đoán trong phiên chạy, không phải quyền truy cập, ID người dùng hay bằng chứng rằng trình duyệt đã lưu bền vững.

Nếu URL hợp lệ nhưng state không khớp schema, ví dụ mới mở đường dẫn trong một tab khác, lab dùng route từ URL và cách xem gọn mặc định là `false`. Nó không cố ép một bản ghi lạ vào schema mới.

### 4.1. Không sửa history.state rồi coi như đã lưu

Mã kiểu này không thể hiện một thao tác ghi mốc:

```javascript
const observed = history.state;
// Không lấy việc sửa observed làm giao thức lưu mốc.
// Muốn ghi, tạo packet mới rồi gọi replaceState/pushState theo chính sách.
```

Ở tầng ứng dụng, hãy đọc dữ liệu cần dùng và dựng một bản ghi mới. Đừng dựa vào việc sửa object mà getter trả về có tác dụng với dữ liệu lịch sử đã tuần tự hóa hay với lần traversal sau.

Cũng đừng cho rằng `event.state === history.state` hay so sánh danh tính object qua các lượt phục hồi là giao thức đúng. Lab so giá trị hữu hạn và phiên bản, không dùng danh tính object để nhận diện một mốc trình duyệt.

### 4.2. Schema đúng vẫn phải đối chiếu URL

Giả sử state nói `topic: "dom"` nhưng fragment nói `topic=events`. Dựng danh sách DOM rồi giữ nguyên URL sự kiện khiến người dùng sao chép một địa chỉ không mô tả nội dung.

Lab bỏ phần gợi ý cách xem của state khi route không khớp URL. Đó là một quyết định phục hồi bảo thủ, không phải phát hiện người dùng có ý xấu. Sai lệch cũng có thể đến từ bản ứng dụng cũ hoặc mã khác cùng viết vào history.

## 5. Trạng thái ban đầu, traversal và luồng render

Ngay khi mở trang, hãy thực hiện một lượt đọc có chủ đích:

1. Đọc URL hiện tại theo quy ước route.
2. Đọc state nếu có và chỉ nhận phần schema hợp lệ.
3. Render danh sách từ dữ kiện vừa đọc.
4. Thử replace snapshot ban đầu của chính mốc đang đứng.
5. Nếu không thể ghi/đối chiếu kết quả, dừng đường ghi và báo rõ. Không tự thay bằng push hay chuyển trang.

Không cần đợi một `popstate` khởi đầu để render. Mã bootstrap phải tự làm được việc này.

Khi người dùng duyệt sang một mốc lịch sử, handler nhận `popstate` đọc URL hiện tại và state của sự kiện, rồi cập nhật giao diện. Nó không gọi lại hàm Áp dụng. [Giao diện PopStateEvent của WHATWG](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-popstateevent-interface) mô tả dữ liệu sự kiện; toàn bộ việc traversal còn thuộc mô hình lịch sử của trình duyệt.

### 5.1. Một chiều ghi, một chiều phục hồi

Một cách tách hàm dễ đọc là:

- `writeEntry(...)`: chỉ do hành động ghi rõ ràng hoặc bootstrap gọi.
- `restoreFromTraversal(...)`: chỉ đọc snapshot mốc đích, không ghi.
- `renderCommitted(...)`: dựng DOM từ trạng thái đã chấp nhận, không biết push/replace.
- `showDraft()`: nói bản nháp có khác mốc hay không, không đổi kết quả.

Hàm render không được tự “sửa URL cho chuẩn”. Nếu mỗi lần render đều replace, bạn khó biết thao tác phục hồi có làm thay đổi dữ kiện mình đang chẩn đoán hay không.

### 5.2. Duyệt lịch sử không đồng nghĩa một callback đồng bộ

`history.back()` không trả về snapshot đích để bạn render ngay. Trong lab, hãy dùng nút Back/Forward của trình duyệt và chờ giao diện cập nhật theo sự kiện, không dùng một chuỗi gọi back rồi lập tức đọc để kết luận traversal đã hoàn tất.

Lab không tạo nút Back tự động, vì nó không biết chắc mốc trước có còn thuộc lab hay sẽ rời tài liệu. `history.length` không phải số mốc do riêng đoạn mã này tạo, cũng không cho một chỉ số hiện tại công khai để tùy ý chặn người dùng ở lại.

### 5.3. Hai luồng gặp nhau ở render, không gặp nhau ở writer

Sơ đồ sau mô tả chính sách của lab. Nhánh khởi tạo ghi một snapshot bằng replace; nhánh phục hồi không đi qua writer, kể cả khi state không tương thích và phải dùng cách xem mặc định.

```mermaid
flowchart TD
  UI["Thao tác với control"] --> DRAFT["Chỉ đổi bản nháp"]
  UI --> APPLY["Bấm áp dụng hoặc chỉ cập nhật cách xem"]
  APPLY --> CHECK{"Route và cách xem có đổi không?"}
  CHECK -->|Không| NOOP["Không ghi; thông báo không đổi"]
  CHECK -->|Có| MODE{"Route đã chấp nhận có đổi không?"}
  MODE -->|Có| PUSH["Chọn push"]
  MODE -->|Không| REPLACE["Chọn replace"]
  START["Mở lab hợp lệ"] --> REPLACE
  PUSH --> WRITE["Writer ghi packet mới"]
  REPLACE --> WRITE
  WRITE --> READBACK{"Đọc lại URL và state khớp không?"}
  WRITE -->|Ném lỗi| BLOCK["Báo lỗi; khóa ghi; đọc lại nếu còn hợp lệ"]
  READBACK -->|Không| BLOCK
  READBACK -->|Có| RENDER["Render snapshot đã chấp nhận"]
  BLOCK -->|Đọc được snapshot| RENDER
  BACK["popstate sau traversal"] --> READ["Đọc URL và event.state; không gọi writer"]
  READ --> VALID{"URL thuộc hợp đồng lab không?"}
  VALID -->|Có| RENDER
  VALID -->|Không| INVALID["Dừng ghi; thông báo đích không hợp lệ"]
```

Bản nháp không đổi danh sách đã áp dụng. Với nút chỉ cập nhật cách xem, câu hỏi về route dùng **route đã chấp nhận**, không dùng select đang nháp. Sơ đồ không mô phỏng thuật toán session history của trình duyệt và không hứa rằng mọi traversal đều phát sự kiện trong mọi tình huống.

## 6. Ví dụ hoàn chỉnh: danh mục có mốc bộ lọc và bản nháp

### 6.1. Hợp đồng và cách chạy

Lưu toàn bộ khối sau thành một tệp HTML UTF-8 mới. Mở tệp trong một tab riêng, không dùng khung preview đã có router hay mã điều hướng khác. Mở bằng `file:` là một cách thử; nếu môi trường preview hoặc chính sách trình duyệt không cho ghi history, thông báo sẽ nêu việc dừng ghi. Có thể phục vụ tệp bằng máy chủ phát triển có sẵn của bạn để thử môi trường HTTP(S) cùng tài liệu. Không cần website bên ngoài.

Dữ liệu là sáu bài hư cấu. Mặc định route là tất cả chủ đề, sắp theo tên; cách xem đầy đủ. Lab chỉ tạo fragment `history-lab?`, giới hạn 12 lượt ghi trong một lần chạy, tính cả replace ban đầu. Giới hạn này là lựa chọn của bài thực hành để tránh thử vô hạn, không phải quota của trình duyệt.

Các control là bản nháp. “Áp dụng bộ lọc” chấp nhận cả hai select và checkbox; route khác tạo push, chỉ đổi checkbox thì replace. “Chỉ cập nhật cách xem” chỉ ghi checkbox cho route đã áp dụng, không chấp nhận các select đang nháp.

Tải lại tệp sẽ khởi tạo lại bộ đếm lượt ghi của mã. Nó không xóa các mốc history đã tạo trước đó. “Hủy bản nháp” cũng không làm việc đó.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mốc bộ lọc bài học</title>
  <style>
    body { max-width: 56rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #152435; }
    label { display: block; margin-top: .75rem; }
    select, button { font: inherit; padding: .4rem; }
    button { margin: .7rem .35rem .2rem 0; }
    fieldset { border: 1px solid #7c8b9d; padding: 1rem; }
    :focus-visible { outline: 3px solid #995600; outline-offset: 3px; }
    li { margin: .65rem 0; padding: .4rem; border-bottom: 1px solid #bdc7d1; }
    .compact li { margin: .15rem 0; padding: .1rem; }
    .compact .description { display: none; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      border: 1px solid #bdc7d1; padding: .75rem; }
    .notice { background: #eff5fc; padding: .75rem; }
  </style>
</head>
<body>
  <h1>Danh mục có mốc bộ lọc</h1>
  <p id="rules" class="notice">
    Control bên dưới là bản nháp. Chỉ các nút ghi mốc mới thay history.
    Dùng Back/Forward của trình duyệt để phục hồi; lab không chặn đường rời trang.
    Tối đa 12 lượt ghi mỗi lần chạy, kể cả khởi tạo.
  </p>

  <form id="filters" aria-describedby="rules">
    <fieldset id="controls">
      <legend>Bản nháp của bạn</legend>
      <label for="topic">Chủ đề</label>
      <select id="topic">
        <option value="all">Tất cả</option>
        <option value="dom">DOM</option>
        <option value="events">Sự kiện</option>
      </select>
      <label for="order">Sắp xếp</label>
      <select id="order">
        <option value="title">Theo tên</option>
        <option value="minutes">Thời lượng tăng dần</option>
      </select>
      <label><input type="checkbox" id="compact"> Xem gọn cho mốc này</label>
      <button id="apply" type="submit">Áp dụng bộ lọc</button>
      <button id="view-only" type="button">Chỉ cập nhật cách xem</button>
      <button id="discard" type="button">Hủy bản nháp</button>
    </fieldset>
  </form>
  <p id="draft">Chưa có bản nháp mới.</p>
  <p id="status" role="status" aria-atomic="true">Đang khởi tạo.</p>

  <section aria-labelledby="result-heading">
    <h2 id="result-heading">Kết quả đã áp dụng</h2>
    <p id="summary"></p>
    <ul id="lessons"></ul>
  </section>
  <h2>Quan sát mốc hiện tại</h2>
  <pre id="diagnostics"></pre>
  <button id="stop" type="button">Dừng mã demo trong trang này</button>
  <p>Dừng mã không xóa history và không vô hiệu hóa Back/Forward của trình duyệt.</p>

<script>
(() => {
  "use strict";

  const APP = "history-state-lab";
  const VERSION = 1;
  const PREFIX = "history-lab?";
  const MAX_WRITES = 12;
  const TOPICS = ["all", "dom", "events"];
  const ORDERS = ["title", "minutes"];
  const DATA = Object.freeze([
    Object.freeze({ id: "d1", topic: "dom", title: "A. Chọn node", minutes: 12,
      description: "Thử bộ chọn trên dữ liệu mẫu cố định." }),
    Object.freeze({ id: "d2", topic: "dom", title: "B. Tạo node", minutes: 18,
      description: "Dựng nội dung bằng API DOM." }),
    Object.freeze({ id: "d3", topic: "dom", title: "C. Ghép nội dung", minutes: 9,
      description: "Tách mô hình dữ liệu khỏi node đang hiển thị." }),
    Object.freeze({ id: "e1", topic: "events", title: "D. Đăng ký sự kiện", minutes: 15,
      description: "Đọc target và currentTarget trong ví dụ cục bộ." }),
    Object.freeze({ id: "e2", topic: "events", title: "E. Vòng đời listener", minutes: 10,
      description: "Gắn và tháo listener theo chủ sở hữu." }),
    Object.freeze({ id: "e3", topic: "events", title: "F. Gửi ý định", minutes: 20,
      description: "Đặt hợp đồng sự kiện theo tác vụ." })
  ]);

  const el = Object.fromEntries([
    "filters", "controls", "topic", "order", "compact", "apply",
    "view-only", "discard", "draft", "status", "summary",
    "lessons", "diagnostics", "stop"
  ].map(id => [id, document.getElementById(id)]));

  let current = null;
  let writeCount = 0;
  let writeSerial = 0;
  let writable = true;
  let stopped = false;

  function routeOf(topic, order) {
    if (!TOPICS.includes(topic) || !ORDERS.includes(order)) {
      throw new TypeError("ROUTE_VALUE");
    }
    return Object.freeze({ topic, order });
  }

  function sameRoute(a, b) {
    return a.topic === b.topic && a.order === b.order;
  }

  function routeFromURL(href) {
    const hash = new URL(href).hash.slice(1);
    if (hash === "") return routeOf("all", "title");
    if (!hash.startsWith(PREFIX)) throw new Error("FRAGMENT_NOT_OWNED");
    const params = new URLSearchParams(hash.slice(PREFIX.length));
    for (const key of params.keys()) {
      if (key !== "topic" && key !== "order") throw new Error("ROUTE_KEY");
    }
    if (params.getAll("topic").length > 1 || params.getAll("order").length > 1) {
      throw new Error("ROUTE_DUPLICATE");
    }
    return routeOf(params.get("topic") ?? "all", params.get("order") ?? "title");
  }

  function urlFor(route, baseHref) {
    const url = new URL(baseHref);
    const params = new URLSearchParams([
      ["topic", route.topic], ["order", route.order]
    ]);
    url.hash = PREFIX + params.toString();
    return url.href;
  }

  function decodeState(raw, route) {
    if (raw === null || typeof raw !== "object") return null;
    if (raw.app !== APP || raw.version !== VERSION) return null;
    if (raw.route === null || typeof raw.route !== "object") return null;
    if (!TOPICS.includes(raw.route.topic) || !ORDERS.includes(raw.route.order)) {
      return null;
    }
    if (!sameRoute(raw.route, route) || typeof raw.compact !== "boolean") return null;
    if (!Number.isSafeInteger(raw.writeId) || raw.writeId < 1) return null;
    return Object.freeze({ compact: raw.compact, writeId: raw.writeId });
  }

  function snapshot(href, raw) {
    const route = routeFromURL(href);
    const decoded = decodeState(raw, route);
    return Object.freeze({
      href, route, compact: decoded ? decoded.compact : false,
      stateMatched: decoded !== null
    });
  }

  function say(message) {
    el.status.textContent = message;
  }

  function showDraft() {
    if (!current || stopped) return;
    let route;
    try {
      route = routeOf(el.topic.value, el.order.value);
    } catch {
      el.draft.textContent = "Bản nháp không thuộc miền của lab; chưa được áp dụng.";
      return;
    }
    const routeChanged = !sameRoute(route, current.route);
    const viewChanged = el.compact.checked !== current.compact;
    el.draft.textContent = routeChanged || viewChanged
      ? "Có bản nháp chưa áp dụng. Danh sách và history vẫn là mốc đã chấp nhận."
      : "Bản nháp đang khớp mốc đã chấp nhận.";
  }

  function updateButtons() {
    const cannotWrite = stopped || !writable || writeCount >= MAX_WRITES;
    el.apply.disabled = cannotWrite;
    el["view-only"].disabled = cannotWrite;
    el.controls.disabled = stopped || current === null;
  }

  function renderCommitted(syncDraft) {
    if (!current) return;
    const route = current.route;
    const rows = DATA.filter(row => route.topic === "all" || row.topic === route.topic);
    rows.sort((a, b) => route.order === "minutes"
      ? a.minutes - b.minutes || a.id.localeCompare(b.id)
      : a.title.localeCompare(b.title, "vi"));
    const fragment = document.createDocumentFragment();
    for (const row of rows) {
      const li = document.createElement("li");
      const name = document.createElement("strong");
      const description = document.createElement("span");
      name.textContent = row.title + " (" + row.minutes + " phút)";
      description.className = "description";
      description.textContent = " — " + row.description;
      li.append(name, description);
      fragment.append(li);
    }
    el.lessons.replaceChildren(fragment);
    el.lessons.classList.toggle("compact", current.compact);
    const total = rows.reduce((sum, row) => sum + row.minutes, 0);
    el.summary.textContent = rows.length + " bài; " + total + " phút. Chủ đề "
      + route.topic + ", thứ tự " + route.order + ".";
    if (syncDraft) {
      el.topic.value = route.topic;
      el.order.value = route.order;
      el.compact.checked = current.compact;
    }
    el.diagnostics.textContent = [
      "URL: " + current.href,
      "Route từ URL: " + JSON.stringify(route),
      "Cách xem gọn: " + current.compact,
      "State đúng schema và khớp URL: " + current.stateMatched,
      "Lượt ghi đã đối chiếu trong lần chạy: " + writeCount + "/" + MAX_WRITES,
      "Không dùng history.length để đếm mốc của lab."
    ].join("\n");
    updateButtons();
    showDraft();
  }

  function blockWrites(message) {
    writable = false;
    try {
      current = snapshot(location.href, history.state);
      renderCommitted(true);
    } catch {
      current = null;
      el.summary.textContent = "Không nhận route hiện tại. Kết quả của lab đã được bỏ.";
      el.lessons.replaceChildren();
      el.diagnostics.textContent = "Lab không nhận quyền sở hữu fragment hiện tại.";
      updateButtons();
    }
    say(message);
  }

  function writeEntry(mode, route, compact, syncDraft) {
    if (stopped || !writable || !current || writeCount >= MAX_WRITES) return false;
    if (location.href !== current.href) {
      blockWrites("URL đã đổi ngoài luồng lab; đã dừng ghi. Không tự ghi đè URL mới.");
      return false;
    }
    const href = urlFor(route, current.href);
    const packet = {
      app: APP, version: VERSION,
      route: { topic: route.topic, order: route.order },
      compact, writeId: ++writeSerial
    };
    try {
      if (mode === "push") history.pushState(packet, "", href);
      else if (mode === "replace") history.replaceState(packet, "", href);
      else throw new TypeError("WRITE_MODE");

      const actual = snapshot(location.href, history.state);
      const observed = decodeState(history.state, route);
      if (actual.href !== href || !observed ||
          observed.writeId !== packet.writeId || observed.compact !== compact) {
        blockWrites("URL/state sau lời gọi chưa khớp dự kiến; đã dừng ghi, không tự thử lại.");
        return false;
      }
      current = actual;
      writeCount += 1;
      renderCommitted(syncDraft);
      return true;
    } catch {
      blockWrites("Không ghi được mốc. Đã dừng ghi; không tự chuyển trang hay đổi push thành replace.");
      return false;
    }
  }

  function onSubmit(event) {
    event.preventDefault();
    if (stopped || !current || !writable || writeCount >= MAX_WRITES) return;
    let route;
    try {
      route = routeOf(el.topic.value, el.order.value);
    } catch {
      say("Chưa áp dụng: bộ lọc ngoài miền dữ liệu của lab.");
      return;
    }
    const compact = el.compact.checked;
    const routeChanged = !sameRoute(route, current.route);
    if (!routeChanged && compact === current.compact) {
      say("Không đổi mốc: bộ lọc và cách xem đã khớp.");
      return;
    }
    const mode = routeChanged ? "push" : "replace";
    if (writeEntry(mode, route, compact, true)) {
      say(mode === "push"
        ? "Đã áp dụng route mới và gọi pushState. Có thể thử Back của trình duyệt."
        : "Cùng route: đã cập nhật cách xem bằng replaceState.");
    }
  }

  function onViewOnly() {
    if (stopped || !current || !writable || writeCount >= MAX_WRITES) return;
    if (el.compact.checked === current.compact) {
      say("Cách xem không đổi; các select đang nháp vẫn chưa được áp dụng.");
      return;
    }
    if (writeEntry("replace", current.route, el.compact.checked, false)) {
      say("Đã replace cách xem của route hiện tại; không áp dụng các select đang nháp.");
    }
  }

  function onDiscard() {
    if (!current || stopped) return;
    renderCommitted(true);
    say("Đã hủy bản nháp trong form; không ghi hoặc xóa mốc history.");
  }

  function onPopstate(event) {
    if (stopped) return;
    try {
      current = snapshot(location.href, event.state);
      renderCommitted(true);
      say(current.stateMatched
        ? "Đã phục hồi mốc theo URL và state. Bản nháp cũ đã được thay."
        : "Đã phục hồi route từ URL; state không khớp nên dùng cách xem đầy đủ.");
    } catch {
      blockWrites("Mốc đích không thuộc route của lab; dừng ghi và không sửa URL đó.");
    }
  }

  function stop() {
    if (stopped) return;
    stopped = true;
    el.filters.removeEventListener("submit", onSubmit);
    el.filters.removeEventListener("change", showDraft);
    el["view-only"].removeEventListener("click", onViewOnly);
    el.discard.removeEventListener("click", onDiscard);
    el.stop.removeEventListener("click", stop);
    window.removeEventListener("popstate", onPopstate);
    updateButtons();
    el.stop.disabled = true;
    say("Mã demo đã dừng. History còn nguyên; Back/Forward của trình duyệt không bị chặn.");
  }

  el.filters.addEventListener("submit", onSubmit);
  el.filters.addEventListener("change", showDraft);
  el["view-only"].addEventListener("click", onViewOnly);
  el.discard.addEventListener("click", onDiscard);
  el.stop.addEventListener("click", stop);
  window.addEventListener("popstate", onPopstate);

  try {
    if (typeof history.pushState !== "function" ||
        typeof history.replaceState !== "function") throw new Error("HISTORY_UNAVAILABLE");
    current = snapshot(location.href, history.state);
    const decoded = decodeState(history.state, current.route);
    if (decoded && decoded.writeId < Number.MAX_SAFE_INTEGER - MAX_WRITES) {
      writeSerial = decoded.writeId;
    }
    renderCommitted(true);
    if (writeEntry("replace", current.route, current.compact, true)) {
      say("Đã render và replace snapshot ban đầu. Chọn bản nháp rồi bấm Áp dụng.");
    }
  } catch {
    blockWrites("Không khởi tạo được History lab. Không ghi đè fragment hoặc chuyển trang.");
  }
})();
</script>
</body>
</html>
```

### 6.2. Các quan sát dự kiến

Đây là bảng để người học tự đối chiếu khi chạy, không phải biên bản đã kiểm thử trên trình duyệt.

| Bước độc lập hoặc tiếp nối | Kết quả của lab cần quan sát |
| --- | --- |
| Mở tệp không có fragment | Sáu bài, 84 phút; route mặc định; một lượt replace khởi tạo được đối chiếu |
| Chọn DOM, chưa áp dụng | Danh sách vẫn sáu bài; URL và bộ đếm chưa đổi |
| Áp dụng DOM | Ba bài, 39 phút; fragment có `topic=dom`; thêm một lượt ghi |
| Đổi thứ tự thời lượng rồi áp dụng | Ba bài lần lượt C, A, B; route ghi `order=minutes` |
| Chọn Sự kiện nhưng chưa áp dụng; bật xem gọn; bấm chỉ cập nhật cách xem | Route đang áp dụng vẫn DOM; danh sách gọn; select Sự kiện vẫn là bản nháp |
| Bấm Hủy bản nháp | Select khớp lại DOM; không thêm hoặc replace mốc |
| Duyệt Back sang mốc trước của chính lab | Route/cách xem của mốc đích được phục hồi; không tăng lượt ghi của mã |
| Áp dụng lại cùng dữ kiện | Thông báo không đổi mốc; không tăng lượt ghi |
| Dùng đủ 12 lượt ghi trong một lần chạy | Hai nút ghi bị vô hiệu hóa; không có vòng lặp cố vượt hạn |
| Bấm Dừng mã demo | Control bị vô hiệu hóa, listener được tháo; history trình duyệt không bị xóa |

Tổng thời lượng Sự kiện là 45 phút. Bảng chỉ mô tả dữ liệu cố định; không có phép đo tải trang hoặc tốc độ mạng.

### 6.3. Ba lựa chọn thiết kế quan trọng

**Thứ nhất, route đến từ URL.** State không quyết định một chủ đề khác. Nhờ vậy, đường dẫn được mở trong một tab không có state vẫn tạo được kết quả hữu ích. Phần cách xem gọn là tùy chọn theo mốc, nên có giá trị mặc định rõ ràng.

**Thứ hai, ghi trước rồi mới công bố trạng thái đã chấp nhận.** Handler tạo packet mới và thử ghi. Khi đọc lại URL/state chưa khớp hoặc có lỗi, mã không báo “đã áp dụng thành công” rồi để URL cũ tồn tại bên cạnh kết quả mới. Phần đọc lại không phải phép chứng minh đầy đủ về danh sách entry của trình duyệt; nó là cửa kiểm tra giá trị quan sát được của lab.

**Thứ ba, không tự ghi trong luồng phục hồi.** `onPopstate` thay `current`, render và đặt control về mốc đích. Nó không gọi `onSubmit`. Một bản nháp đang dở bị thay bằng mốc được duyệt tới; giao diện thông báo điều đó thay vì âm thầm trộn hai bộ dữ kiện.

### 6.4. Các nhánh biên không được giấu đi

- **State rỗng hoặc sai phiên bản:** dùng route URL với cách xem đầy đủ. Đây là phục hồi có giới hạn, không hứa khôi phục toàn bộ phiên.
- **Fragment không thuộc lab:** không sửa nó về mặc định. Lab báo không nhận quyền sở hữu và dừng đường ghi.
- **URL đổi ngoài luồng sau khởi tạo:** lượt ghi tiếp theo phát hiện không khớp snapshot và dừng, không ghi đè địa chỉ mới.
- **Ghi bị chặn hoặc không đạt readback mong đợi:** đọc lại để phản ánh được route đang thấy, rồi giữ đường ghi tắt. Không tạo một push dự phòng.
- **Duyệt tới mốc không hợp lệ:** không “sửa hộ” bằng replace trong handler. Việc sửa sẽ che mất tình huống cần chẩn đoán.
- **Hết ngân sách ghi:** ngừng hai hành động ghi, vẫn cho phục hồi những mốc hợp lệ khi mã còn chạy. Đây là hạn mức của lab, không phải cơ chế giữ người dùng lại.
- **Mã đã dừng:** URL có thể tiếp tục thay đổi do thao tác trình duyệt; DOM của lab không còn được hứa sẽ theo dõi. Thông báo Dừng đã nói rõ phạm vi này.

Lab không lắng nghe `hashchange` để làm router fragment thứ hai. Việc gõ tay fragment khi mã đang chạy không nằm trong hành trình chính. Chỉ khi người học thử cố ý ngoài hợp đồng mới dùng nó làm ca dừng ghi; đừng suy từ đó rằng mọi ứng dụng History đều phải bỏ qua `hashchange`.

## 7. Hợp đồng ghi thất bại và quyền sở hữu document

Một ứng dụng thật có thể có framework hoặc Navigation API cùng tham gia điều hướng. Lab này đòi một document riêng, không có router khác can thiệp. Kiểm tra phương thức “có tồn tại” chưa chứng minh rằng mọi lần gọi sẽ đạt kết quả mong muốn trong mọi khung nhúng, trạng thái vòng đời hoặc cấu hình điều hướng.

Khi tích hợp vào sản phẩm, nên chọn **một** tầng làm chủ các quyết định:

- Tầng đó đặt quy ước URL và phiên bản state.
- Tầng đó quyết định có tạo mốc mới hay thay mốc.
- Các view yêu cầu thay đổi bằng dữ liệu có kiểu, không tự ý ghi history từ nhiều nơi.
- Luồng phục hồi từ mốc đích dùng cùng quy tắc giải mã nhưng không tạo thêm mốc.
- Lỗi ghi có kết quả rõ ràng cho caller; không biến lỗi thành một thao tác điều hướng khác.

Không coi thao tác push là giao dịch cơ sở dữ liệu bao trùm mọi render và mọi listener. Đặc biệt, nếu một hàm render của ứng dụng có thể ném lỗi sau khi history đã thay đổi, không được hứa “cả hai tự rollback”. Cần thiết kế render đơn giản, có đường lỗi và kiểm tra giao diện thực tế. Lab dùng dữ liệu cố định, text node và danh sách dẫn xuất để giảm bề mặt lỗi; điều đó không xóa mọi khả năng lỗi của môi trường.

### 7.1. Không chép toàn bộ state của chủ khác rồi ghi lại

Một cách “giữ mọi thứ” bằng spread state lạ có thể giữ cả dữ liệu đã lỗi thời hoặc thay schema người khác đang dùng. Nếu thực sự cần nhiều thành phần chia sẻ entry, hãy có hợp đồng namespace và một bộ điều phối chung. Bài không đưa ra một phép merge tổng quát cho state tùy ý.

Tương tự, không khởi tạo replace snapshot của lab trên một trang khác chỉ vì `history.state === null`. State rỗng không phải giấy phép sở hữu router, URL và trải nghiệm Quay lại của tài liệu đó.

### 7.2. Tần suất và kích thước là trách nhiệm thiết kế

Giữ packet nhỏ và chỉ ghi tại ranh giới tác vụ. Hạn mức triển khai, chính sách môi trường và lỗi tuần tự hóa có thể làm một thao tác không đạt kỳ vọng. Đừng công bố một dung lượng hoặc số lượt cố định là chuẩn chung cho mọi trình duyệt.

Bộ đếm 12 của lab kiểm tra rằng code biết dừng, không đo quota thật. Không dùng việc gọi API liên tục để tìm điểm trình duyệt bắt đầu từ chối.

## 8. Từ bản nháp tới đường dẫn mở lại được

Bộ lọc chưa lưu và route hiện tại có thể khác nhau có chủ ý. Vì vậy, mọi hành động phải nói nó dùng bộ dữ kiện nào.

Ví dụ, người dùng đang xem DOM theo tên, đổi select sang Sự kiện rồi bấm “Chỉ cập nhật cách xem”. Nếu code đọc tất cả control và replace route sang Sự kiện, tên nút đã nói sai. Lab chỉ đọc checkbox trong hành động này, đồng thời giữ select như bản nháp.

Khi người dùng bấm Áp dụng, code đọc một snapshot nhỏ từ các control, kiểm tra miền, rồi chọn push hoặc replace. Nó không giữ một tham chiếu tới select để lát nữa mới tính route, nên dữ liệu của một lần gọi không phụ thuộc thay đổi control sau đó.

### 8.1. Chia sẻ và tải lại

Chép một địa chỉ route của lab sang tab mới phải tạo được đúng chủ đề và thứ tự. Cách xem gọn không được hứa chia sẻ, vì không nằm trong URL. Khi tải lại chính entry trong một trình duyệt, state có thể được giữ/phục hồi theo cơ chế của trình duyệt; ứng dụng vẫn phải xử lý lúc không có nó.

Lịch sử phiên không phải nơi giữ duy nhất dữ liệu quan trọng. Nếu sản phẩm cần lưu tài liệu hoặc lựa chọn lâu dài, hãy có yêu cầu và tầng lưu phù hợp, tách khỏi bài toán mốc điều hướng.

### 8.2. Đường dẫn phải nói thật về nội dung

URL không chỉ phục vụ JavaScript. Nó còn xuất hiện khi sao chép, đánh dấu trang hoặc đọc lại sau này. Không đặt một route nói “DOM” nhưng vẫn hiển thị kết quả Sự kiện vì view chưa nhận cập nhật. Cũng không dùng URL để giả một website, tài khoản hay trạng thái đã được xác nhận.

Trong lab, mọi tên miền/đường dẫn của tài liệu hiện tại được giữ nguyên. Mã không nhận địa chỉ ngoài do người dùng nhập, không gọi `location.assign`, không mở tab và không tải tài nguyên theo route.

## 9. Focus, tiêu đề và thông báo là phần riêng của phục hồi

History API không tự biết sau khi bộ lọc thay đổi thì người dùng nên đọc chỗ nào. Nhưng điều đó không có nghĩa mọi render đều phải gọi `focus()`.

Danh sách của lab chỉ có văn bản; các select và nút không bị thay node. Khi áp dụng một bộ lọc, focus vẫn ở nút người dùng vừa kích hoạt. Một vùng `role="status"` nói việc đã xảy ra; không biến cả danh sách thành live region. Đây là thiết kế cần được kiểm tra với trình duyệt/AT, không phải kết quả đã được chứng nhận. [WAI Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) giải thích mục đích thông báo không chiếm focus.

Nếu một router chuyển hẳn màn hình, cần quyết định thêm tiêu đề document, heading đích, vùng kết quả và đường đi tiếp. Không tái sử dụng nguyên xi chính sách giữ focus của bộ lọc cho một luồng mở trang mới.

Thay đổi control cũng cần dự đoán được. Lab nói trước rằng chỉnh select chỉ tạo bản nháp, và dùng nút rõ ràng để áp dụng. [WAI On Input](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html) giúp phân biệt thay đổi control với thay đổi ngữ cảnh bất ngờ.

### 9.1. Back có thể bỏ bản nháp

Khi người dùng chủ động duyệt về mốc trước, lab bỏ bản nháp hiện tại và đồng bộ control theo mốc đích. Đó là chính sách đã công bố. Nếu sản phẩm muốn giữ bản nháp theo từng mốc, hãy thêm mô hình dữ liệu và yêu cầu khác; đừng vô tình dùng control cũ sau traversal rồi báo đây là phục hồi.

Không chặn Back hoặc chèn mốc giả để ép người dùng ở lại chỉ vì có bản nháp. Nếu tác vụ thật có dữ liệu chưa lưu quan trọng, giải quyết nó bằng thiết kế lưu/khôi phục và cảnh báo đúng phạm vi, không biến danh mục nhỏ thành bẫy điều hướng.

## 10. Kiểm thử theo từng lớp bằng chứng

Có ít nhất ba câu hỏi kiểm thử khác nhau:

1. Hàm giải mã route, so giá trị và schema có đúng với dữ liệu thử không?
2. Controller có chọn đúng push/replace, giữ bản nháp, xử lý lỗi và không ghi khi phục hồi không?
3. Trình duyệt thật có thể ghi/traversal, hiển thị lại địa chỉ và phục vụ trải nghiệm bàn phím/AT như dự kiến không?

Một fixture history trong kiểm thử có thể chứng minh rằng controller **đã yêu cầu** push đúng một lần. Nó không chứng minh trình duyệt đã thêm đúng một session entry, hoạt động bfcache, quota, khả năng tải lại route, chính sách khung nhúng hoặc thông báo của trình đọc màn hình.

Không tạo `PopStateEvent` tổng hợp rồi coi là đã kiểm thử nút Back. Sự kiện tổng hợp không tự chuyển mốc trình duyệt. Nếu dùng nó để thử controller, phải cung cấp URL/state fixture đúng và ghi rõ đây là kiểm thử xử lý sự kiện, không phải traversal native.

### 10.1. Ma trận trình duyệt cần chạy riêng

Bảng sau là **kế hoạch**, không phải các ca đã được thực thi bởi tác giả bài.

| Ca | Đầu vào/hành động | Chấp nhận khi quan sát được |
| --- | --- | --- |
| Khởi tạo | Tệp riêng, fragment rỗng | Danh sách mặc định; snapshot ban đầu replace không tạo một bước Back riêng chỉ để khởi tạo |
| Link mở trực tiếp | Fragment DOM/thời lượng, state không có | Ba bài theo C/A/B; cách xem đầy đủ |
| Bản nháp | Đổi select rồi chờ | URL và kết quả đã áp dụng không đổi |
| Push route | Áp dụng route khác | Địa chỉ và kết quả khớp; Back trở được tới mốc trước thuộc lab |
| Replace cách xem | Giữ route, đổi compact | Không thêm một bước duyệt riêng cho thay đổi cách xem |
| Không đổi | Áp dụng cùng dữ kiện | Không tăng số lời gọi ghi trong chẩn đoán |
| Không áp dụng nhầm | Có draft topic khác, chỉ lưu compact | Route/kết quả cũ còn nguyên, draft topic vẫn thấy |
| Phục hồi | Tạo vài mốc rồi Back/Forward bằng trình duyệt | URL, kết quả và control cùng mốc; không có lời ghi từ handler phục hồi |
| Thiếu state | Mở route trong tab riêng | Không lỗi; áp dụng mặc định phần entry-only |
| Giới hạn lab | Đạt 12 lượt ghi hữu hạn | Nút ghi ngừng, không có retry tự động |
| Dừng | Bấm Dừng mã | Listener không tiếp tục cập nhật; trình duyệt vẫn rời trang được |
| Bàn phím/AT | Tab, select, áp dụng, đọc thông báo | Nhãn/viền và đường thao tác rõ; không nhảy focus ngoài chính sách |

Ghi tên và phiên bản trình duyệt, cách mở tệp hay HTTP(S), URL đầu vào, thao tác đã làm và điều thực sự thấy. Chỉ đánh dấu chạy khi đã chạy; để NOT_RUN hoặc BLOCKED cho phần thiếu môi trường.

### 10.2. Một kịch bản controller tối thiểu

Với một adapter kiểm thử do bạn viết, có thể yêu cầu chuỗi sau:

- Bootstrap yêu cầu replace một lần.
- Đổi control không gọi writer.
- Áp dụng DOM yêu cầu push.
- Giữ route DOM và bật compact yêu cầu replace.
- Phục hồi route cũ gọi render nhưng writer không tăng.
- Writer ném lỗi làm đường ghi tắt, không sinh thêm lời gọi push/replace.

Adapter phải nhận và trả các snapshot độc lập, hoặc ghi rõ nó không kiểm tra clone. Không đặt tên một mock “trình duyệt chuẩn” rồi dùng kết quả của nó để xác nhận thuật toán session history.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Back đi qua rất nhiều bộ lọc nháp | Push trong mỗi `change` tạo ranh giới không tương ứng với ý định đã chấp nhận | Chỉ cập nhật control khi chỉnh; gọi writer ở nút Áp dụng |
| URL đổi nhưng danh sách cũ | Chờ `popstate` sau lời gọi push/replace trực tiếp nên render không chạy | Đọc lại snapshot sau ghi và gọi `renderCommitted()` trong nhánh thành công |
| Back làm phát sinh mốc mới | Handler phục hồi dùng lại hàm submit có writer, làm thay đổi hành trình vừa duyệt | Giữ `onPopstate()` chỉ đọc và render; kiểm tra số writer call không tăng |
| Tab mới mở đúng URL nhưng mất nội dung | Chỉ tin `history.state`, trong khi link không mang packet của tab cũ | Dựng route từ URL và dùng mặc định cho phần entry-only |
| Cách xem gọn sai chủ đề | Chấp nhận state cũ không đối chiếu route nên gợi ý thuộc mốc khác bị dùng nhầm | Kiểm tra app/version/schema và so route với URL trước khi nhận compact |
| Nút chỉ lưu cách xem lại đổi chủ đề | Handler đọc select đang nháp, vô tình chấp nhận thêm một ý định | Truyền `current.route` và `syncDraft=false` cho nhánh view-only |
| Sửa object nhưng traversal phục hồi sai | Mutation object không phải một yêu cầu ghi snapshot vào session entry | Tạo packet mới; gọi đúng push/replace theo chính sách, không dựa vào identity |
| Ghi thất bại nhưng UI nói thành công | Công bố kết quả trước khi biết writer và readback thành công, tạo lệch URL/UI | Chỉ báo thành công sau đối chiếu; khi lỗi, khóa ghi và không tự retry hay điều hướng dự phòng |
| Hủy draft làm mất khả năng Back | Cố sửa history để reset một bản nháp vốn chưa được ghi | Chỉ đồng bộ control từ `current`; không gọi History API khi hủy |
| Route tải lại không mở được | URL được đổi nhưng tài liệu/máy chủ không có đường mở trực tiếp tương ứng | Với lab giữ nguyên path/query và chỉ dùng fragment đã quy định; với router thật kiểm tra tải trực tiếp riêng |
| `history.length` không giống số mốc lab | Nó không phải bộ đếm entry riêng hoặc chỉ số hiện tại của ứng dụng | Dùng bộ đếm lời gọi cục bộ để chẩn đoán và không suy vị trí Back từ nó |
| Mô phỏng PASS nhưng browser khác kết quả | Mock chỉ kiểm tra hợp đồng do người viết dựng, không chứng minh native traversal hay AT | Báo cáo riêng unit/controller và ma trận trình duyệt thật; để NOT_RUN cho phần chưa chạy |

Mỗi lỗi cần được mô tả bằng route đầu vào, hành động, URL/state/kết quả sau đó. “History hỏng” quá rộng để người khác xác định sai ở giải mã, chính sách ghi hay phục hồi view.

## Bài thực hành

Các bài độc lập, dùng bản sao lab và dữ liệu giả. Mỗi bài bắt đầu lại từ điều kiện đã nêu; không cộng dồn mốc giữa các bài và không sửa lịch sử website đang dùng. Trừ khi yêu cầu khác, bộ đếm dưới đây tính **lời gọi writer do hành động**, không tính lượt replace bootstrap và không khẳng định số session entry native.

### Bài 1. Phân loại ranh giới ghi

**Đầu vào:** Sau bootstrap thành công, route đang áp dụng là `all/title`, compact tắt. Lần lượt chọn DOM, chọn thời lượng, bấm Hủy bản nháp, chọn Sự kiện rồi bấm Áp dụng.

**Đầu ra:** Bảng năm hành động với draft `{topic, order}`, route đã áp dụng, số lời gọi writer tăng thêm và phương thức. Nêu kết quả nếu bấm Áp dụng thêm một lần mà không sửa control.

### Bài 2. Mở độc lập một địa chỉ

**Đầu vào:** Mở bản sao tệp trong tab riêng bằng fragment `#history-lab?topic=events&order=minutes`, không có packet của lab trong entry ban đầu.

**Đầu ra:** Ghi thứ tự ba bài, tổng phút, compact mặc định, lời gọi khởi tạo và phần trạng thái không được hứa chia sẻ. Phân biệt dự đoán từ mã với quan sát chỉ có sau khi thực sự mở bằng trình duyệt.

### Bài 3. Giữ bản nháp khi chỉ sửa cách xem

**Đầu vào:** Sau bootstrap thành công trên `dom/title`, compact tắt, chọn Sự kiện nhưng chưa áp dụng; bật compact rồi bấm Chỉ cập nhật cách xem.

**Đầu ra:** Liệt kê route trong URL/packet, giá trị select, danh sách/tổng phút, compact, phương thức ghi và những gì còn là draft. Viết thêm một kiểm tra controller sau khi phục hồi mốc `all/title` với `event.state=null`, và hai quan sát bàn phím/AT cần chạy riêng.

### Bài 4. Không diễn giải nhầm phiên bản tương lai

**Đầu vào:** Bộ giải mã hiện tại chỉ hiểu version 1. URL hiện tại là `#history-lab?topic=dom&order=minutes`; `event.state` có `app` đúng, `version: 2`, route DOM/thời lượng, `compact: true`, `writeId: 7` và một field mới chưa có hợp đồng với bản đọc v1.

**Đầu ra:** Viết kết quả của `decodeState()` và `snapshot()`, ba bài theo thứ tự, tổng phút, và số lời gọi writer khi handler phục hồi chạy. Giải thích vì sao không tự replace để “hạ phiên bản”. Nêu kết quả riêng khi URL có topic ngoài miền giá trị.

### Bài 5. Thêm lựa chọn trình bày mà không tạo hai nguồn route

**Đầu vào:** Thiết kế bản mở rộng có `showMinutes` theo từng mốc, mặc định `true`, chỉ ẩn/hiện phần phút trong từng dòng bài; **tổng phút trong summary không đổi**. Writer mới ghi schema version 2. Reader mới nhận packet v1 hợp lệ bằng cách mặc định `showMinutes=true`, nhận v2 khi field là boolean, từ chối version khác. Giữ nguyên quyền sở hữu route và fragment của lab.

**Đầu ra:** Viết codec đọc/ghi độc lập với DOM và bảng hợp đồng cho bootstrap, áp dụng route mới, chỉ cập nhật cách xem, hủy draft, mở link ở tab khác và phục hồi packet v1/v2 lỗi. Nêu các điểm tích hợp cần sửa ở controller/render cùng ít nhất bốn ca kiểm thử. Bài này nghiệm thu **thiết kế và codec**, không yêu cầu ghép thêm một bản HTML đầy đủ vào sản phẩm mẫu.

<details>
<summary>Đáp án gợi ý Bài thực hành (1–5)</summary>

### Đáp án Bài 1

| Hành động | Draft | Route đã áp dụng sau hành động | Writer tăng thêm | Phương thức |
| --- | --- | --- | --- | --- |
| Chọn DOM | `dom/title` | `all/title` | 0 | Không ghi |
| Chọn thời lượng | `dom/minutes` | `all/title` | 0 | Không ghi |
| Hủy bản nháp | `all/title` | `all/title` | 0 | Không ghi |
| Chọn Sự kiện | `events/title` | `all/title` | 0 | Không ghi |
| Bấm Áp dụng | `events/title` | `events/title` | 1 | push |
| Bấm Áp dụng lần nữa, không sửa | `events/title` | `events/title` | 0 | Không ghi |

Bảng có thêm dòng cuối cho lần áp dụng lặp lại. Tổng writer tăng thêm của cả chuỗi là 1, vì bản nháp và việc hủy không phải mốc điều hướng. Nếu xem bộ đếm chẩn đoán từ lúc mở lab, bootstrap thành công đã góp 1 lượt replace trước chuỗi này.

### Đáp án Bài 2

Thứ tự dự đoán là **E. Vòng đời listener (10 phút)**, **D. Đăng ký sự kiện (15 phút)**, **F. Gửi ý định (20 phút)**, tổng **45 phút**. Compact mặc định `false`; bootstrap yêu cầu replace một packet v1 cho route `events/minutes`, không yêu cầu push thêm mốc chỉ để mở trang.

Đường dẫn chia sẻ được topic/order, không hứa chia sẻ compact, writeId, draft hay toàn bộ lịch sử của tab gửi. Những con số trên suy ra từ DATA và sort trong mã; số bước Back thực tế, việc tải tệp và thông báo AT chỉ có thể báo đã quan sát khi thực sự chạy đúng môi trường.

### Đáp án Bài 3

- URL và `packet.route` vẫn là `dom/title`; danh sách A/B/C theo tên, tổng **39 phút**.
- Packet có `compact=true`, version/app đúng và writeId mới. Yêu cầu writer duy nhất của hành động này là **replace**.
- Select topic vẫn hiển thị `events`; order là `title`; route Sự kiện còn là draft. `syncDraft=false` giữ lựa chọn nháp, không nhận nó làm route đã áp dụng.
- Khi fixture phục hồi `all/title` với state null, cập nhật fixture URL trước khi giao sự kiện: UI có sáu bài, **84 phút**, compact tắt, control về `all/title`. Số yêu cầu writer **không tăng**; draft cũ bị bỏ theo chính sách.
- Trên browser thật, dùng bàn phím kiểm tra focus không bị chuyển ngoài chính sách và tên/nhãn nút vẫn rõ. Với AT thật, kiểm tra status báo cập nhật cách xem mà không tuyên bố đã áp dụng Sự kiện; không suy kết quả này từ mock DOM.

Vì thao tác chỉ lưu cách xem có quyền hẹp hơn submit, nó không được đọc toàn bộ draft như một route mới.

### Đáp án Bài 4

`decodeState()` trả `null`: route khớp chưa đủ, version 2 không thuộc schema mà reader v1 nhận. `snapshot()` vẫn dùng route `dom/minutes` từ URL, `compact=false`, `stateMatched=false`. Kết quả là C. Ghép nội dung 9 phút, A. Chọn node 12 phút, B. Tạo node 18 phút; tổng **39 phút**.

Handler phục hồi có **0 writer call**. Không tự replace để hạ phiên bản vì reader không có hợp đồng diễn giải field mới và traversal không phải ý định ghi. Nếu URL cũng không hợp lệ, ví dụ topic ngoài enum, `routeFromURL()` ném lỗi: nhánh xử lý dừng ghi, không giả nhận `all/title`, không sửa URL và không tự chuyển sang một trang khác.

### Đáp án Bài 5

Một codec đáp ứng hợp đồng là đoạn dưới. Nó là phần độc lập cho **bản mở rộng**, không phải mã cần dán thêm cạnh `VERSION=1` rồi kỳ vọng lab gốc tự thay đổi. Route truyền vào reader đã được parser URL kiểm tra; codec vẫn kiểm tra miền giá trị để dùng độc lập an toàn.

```javascript
const STATE_APP = "history-state-lab";
const VALID_TOPICS = ["all", "dom", "events"];
const VALID_ORDERS = ["title", "minutes"];

function validRoute(route) {
  return route !== null && typeof route === "object" &&
    VALID_TOPICS.includes(route.topic) && VALID_ORDERS.includes(route.order);
}

function readView(raw, route) {
  if (!validRoute(route) || !raw || typeof raw !== "object" ||
      raw.app !== STATE_APP || ![1, 2].includes(raw.version) ||
      !validRoute(raw.route) || raw.route.topic !== route.topic ||
      raw.route.order !== route.order || typeof raw.compact !== "boolean" ||
      !Number.isSafeInteger(raw.writeId) || raw.writeId < 1) return null;
  if (raw.version === 2 && typeof raw.showMinutes !== "boolean") return null;
  return Object.freeze({
    compact: raw.compact,
    showMinutes: raw.version === 1 ? true : raw.showMinutes,
    writeId: raw.writeId
  });
}

function writeView(route, compact, showMinutes, writeId) {
  if (!validRoute(route) || typeof compact !== "boolean" ||
      typeof showMinutes !== "boolean" ||
      !Number.isSafeInteger(writeId) || writeId < 1) {
    throw new TypeError("STATE_VALUE");
  }
  return {
    app: STATE_APP, version: 2,
    route: { topic: route.topic, order: route.order },
    compact, showMinutes, writeId
  };
}
```

| Nhánh của bản mở rộng | Hợp đồng cần triển khai |
| --- | --- |
| Bootstrap | Đọc route URL; nhận view hợp lệ hoặc mặc định `false/true`; replace packet v2 theo ranh giới khởi tạo đã công bố |
| Áp dụng route mới | Lấy route và hai tùy chọn từ draft; push khi route khác, replace khi chỉ view khác; không ghi nếu cả ba cùng giá trị hiện hành |
| Chỉ cập nhật cách xem | Giữ `current.route`; đọc compact/showMinutes từ control; replace nếu view đổi và giữ select đang nháp |
| Hủy draft | Render đồng bộ cả bốn control từ current; không ghi history |
| Tab mới chỉ có URL | Dùng compact tắt, showMinutes bật; không suy view của tab gửi |
| Phục hồi packet v1 | Nhận compact cũ, mặc định showMinutes bật; render mà không ghi nâng cấp |
| Phục hồi packet v2 lỗi / version lạ / route lệch | Bỏ toàn bộ gợi ý view, mặc định `false/true`; vẫn dựng từ URL hợp lệ, không tự sửa entry |

Điểm tích hợp: thêm checkbox có label và id riêng; snapshot có `showMinutes`; `showDraft` và no-op so cả hai cờ; dùng `writeView` tạo packet, `readView` kiểm tra readback cả hai cờ; `renderCommitted(syncDraft)` cập nhật checkbox khi được phép. Khi render từng dòng, chỉ nối phần ` (n phút)` nếu showMinutes bật; tổng phút vẫn cộng DATA không phụ thuộc cờ này. Nhánh popstate vẫn chỉ snapshot/render; dừng mã phải gỡ các listener đã thêm. Không đặt showMinutes trong route hoặc fragment.

Các ca tối thiểu: (1) v1 đúng route → compact cũ, showMinutes bật; (2) v2 `showMinutes=false` → ẩn phút từng dòng, summary giữ tổng; (3) v2 thiếu field hoặc version 3 → reader null, fallback `false/true`; (4) route packet khác URL → reader null; (5) view-only giữ select draft và chỉ replace; (6) traversal các packet trên không ghi. Schema v2 được chọn có chủ đích vì writer mới bắt buộc field; reader hỗ trợ v1 là tương thích do ta viết, không phải khả năng tự động của History API.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tham số thứ hai của pushState thường là chuỗi rỗng, và nó có tự đổi `document.title` không?
2. Nếu đổi fragment bằng pushState, có thể chờ `hashchange` hoặc `popstate` tự phát để render lần đó không?
3. Vì sao writeId và `history.length` không xác định được vị trí hiện tại trong các mốc riêng của lab?
4. Một packet nhỏ có schema hợp lệ có chắc ghi thành công không? Nêu hai lớp điều kiện khác phải tôn trọng.
5. Vì sao `history.state === null` không đủ để kết luận một ứng dụng có quyền thay state của document?
6. Nút Dừng mã có hoàn tác các mốc đã ghi hoặc vô hiệu hóa Back không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra (1–6)</summary>

1. Đó là đối số bắt buộc còn lại của giao diện lịch sử; chuỗi rỗng là cách truyền thông thường. Nó không phải lệnh đổi tiêu đề; nếu ứng dụng cần đổi `document.title` thì phải làm riêng với chính sách phù hợp.
2. Không. Hai lời gọi này không tự phát popstate cho lần ghi trực tiếp và không kích hoạt hashchange như việc đổi hash theo luồng thông thường. Controller phải chủ động render sau khi đọc lại snapshot thành công.
3. writeId là số chẩn đoán do lab tự cấp cho từng lần thử ghi, có thể có khoảng trống hoặc tiếp tục từ packet trước. `history.length` bao gồm lịch sử của ngữ cảnh duyệt chứ không phải mảng entry riêng có chỉ số của lab. Không số nào là giấy phép suy đường Back chắc chắn.
4. Không. Document phải thỏa điều kiện hoạt động và URL phải thuộc phạm vi được phép viết lại; việc tuần tự hóa và các giới hạn/chính sách trình duyệt cũng có thể làm thao tác không thành công. Mã vẫn phải bắt lỗi và đối chiếu readback, không dò quota hay retry liên tục.
5. Giá trị null chỉ nói không có packet state như mong đợi tại điểm đọc, không chứng minh không có router hoặc chủ sở hữu khác. Quyền sở hữu document/fragment là thỏa thuận tích hợp trước khi chạy lab, không được suy từ null.
6. Không. Nó gỡ listener của lab và chặn ghi mới trong phiên mã, không xóa mốc đã ghi. Trình duyệt vẫn có thể Back/Forward hoặc rời trang; UI đã dừng không được hứa tiếp tục đồng bộ với URL.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ quyền sở hữu document và fragment; không nhúng lab vào router khác khi chưa thống nhất.
- [ ] Parser chỉ nhận topic/order thuộc enum; từ chối key lạ, key trùng và fragment ngoài hợp đồng.
- [ ] Kiểm tra mở URL hợp lệ khi không có state vẫn cho đúng danh sách, tổng phút và cách xem mặc định.
- [ ] Xác nhận bootstrap replace, route mới push, cùng route chỉ đổi cách xem replace và no-op không ghi.
- [ ] Chỉnh/hủy bản nháp không gọi writer; view-only giữ route hiện hành và không chấp nhận select đang nháp.
- [ ] Packet chỉ chứa dữ liệu nhỏ, không nhạy cảm; app/version/schema/route đều được đối chiếu trước khi dùng.
- [ ] Sau writer, readback khớp trước khi báo thành công; khi lỗi, chặn ghi và không sinh retry/điều hướng thay thế.
- [ ] Popstate đọc URL cùng event.state, đồng bộ control và không gọi push/replace kể cả khi state bị bỏ.
- [ ] Thử giới hạn 12 lượt ghi của lab và nút Dừng mã; không gọi đó là đo quota hoặc hoàn tác history.
- [ ] Kiểm tra path/query giữ nguyên, nội dung render bằng textContent và không có tải tài nguyên hay địa chỉ ngoài theo route.
- [ ] Tách kết quả parser/controller khỏi Back/Forward thật, tải trực tiếp, bfcache, bàn phím và AT; ghi NOT_RUN nếu chưa thử.
- [ ] Khi thử browser thật, ghi phiên bản/cách mở/đầu vào/kết quả; xác nhận focus và thông báo theo chính sách thay vì tuyên bố đạt chỉ từ markup.

## 11. Điều cần mang theo

Một mốc điều hướng có ích phải tương ứng với ý định mà người dùng nhận ra, không phải với mọi lần DOM thay đổi.

Trong thiết kế của bài:

- URL giữ route mở lại được.
- State chứa gợi ý trình bày nhỏ, có schema và mặc định.
- Form giữ bản nháp chưa áp dụng.
- Push tạo ranh giới route mới; replace sửa mốc hiện tại.
- Traversal chỉ đọc và render, không tự ghi thêm.
- Lỗi ghi, quyền sở hữu document và phần chưa kiểm thử được nói rõ.

Nếu phải chọn một phép thử đầu tiên, hãy mở cùng URL trong một tab không có state, rồi thực hiện một lượt Back/Forward trên các mốc do lab tạo. Hai hành trình đó thường lộ ra việc bạn đang lưu một route thật hay chỉ giữ một ảnh chụp tình cờ của UI.

## Tài liệu tham khảo

- [WHATWG HTML — The History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface): cú pháp, trạng thái và giới hạn của các phương thức lịch sử cổ điển.
- [WHATWG HTML — Shared history push/replace state steps](https://html.spec.whatwg.org/multipage/nav-history-apis.html#shared-history-push/replace-state-steps): kiểm tra tài liệu/URL và luồng ghi; đọc cùng mô hình navigation hiện hành khi tích hợp router.
- [WHATWG HTML — Safe passing of structured data](https://html.spec.whatwg.org/multipage/structured-data.html#safe-passing-of-structured-data): phân biệt snapshot tuần tự hóa với liên kết tới object đang sống.
- [WHATWG URL — URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams): cơ sở để tạo và đọc cặp tham số route của fragment.
- [WHATWG HTML — PopStateEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-popstateevent-interface): dữ liệu sự kiện; không thay cho đọc toàn bộ quy trình traversal.
- [WAI — Understanding On Input](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html) và [Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): cơ sở thiết kế thao tác dự đoán được và phản hồi không chiếm focus. Các trang Understanding là giải thích, không phải biên bản chứng nhận lab đạt WCAG.
