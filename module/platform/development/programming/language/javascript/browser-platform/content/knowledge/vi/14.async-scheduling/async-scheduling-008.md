# Debounce, throttle và ảnh hưởng đến phản hồi tương tác

> **Trọng tâm bài học:** Chọn đúng snapshot và đường thực thi cho debounce cuối khoảng hoặc throttle đầu/cuối khoảng mà không trì hoãn chữ đang nhập. **Nguyên tắc cốt lõi:** Công bố rõ hợp đồng chờ, hủy và flush, rồi kiểm tra quyền sở hữu timer cùng phản hồi giao diện; ít callback hơn không tự chứng minh người dùng nhận phản hồi tốt hơn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trailing debounce với leading + latest-trailing throttle bằng trace đầu vào/đầu ra.
- Tính trace trên đồng hồ mô hình và chỉ ra lúc flush phá lệ khoảng hạn chế.
- Thiết kế snapshot, ticket, epoch và đường cancel để callback cũ không ghi kết quả mới.
- Kiểm chứng helper bằng runtime điều khiển được, kể cả handle 0 và callback gọi lại wrapper.
- Giữ phản hồi nhập tức thời, nhãn kết quả đúng snapshot và chính sách composition rõ ràng.
- Tách bằng chứng logic khỏi quan sát timer, paint, bộ gõ và công nghệ hỗ trợ thật.

## 1. Bối cảnh và phạm vi

Bạn cần biết cách nghe sự kiện `input`, truyền hàm làm callback, lưu trạng thái trong closure và hủy một timeout bằng handle của nó. Bài này dùng các kiến thức đó để trả lời một câu hỏi thiết kế: khi người dùng tạo nhiều thay đổi liên tiếp, ứng dụng nên xử lý thay đổi nào, vào lúc nào, và cho họ biết điều gì trong khi chờ?

Tình huống xuyên suốt là một bảng lọc **tám bài học hư cấu, hoàn toàn ngoại tuyến**. Người học gõ vào ô tìm kiếm. Chữ họ nhập phải tiếp tục xuất hiện bình thường; phần lọc minh họa mới là công việc được điều tiết. Không gửi yêu cầu mạng, không lưu dữ liệu và không tạo khối lượng công việc lớn để cố làm trình duyệt chậm.

`debounce` và `throttle` trong bài là **mẫu điều phối do tác giả xây dựng**, không phải hai phương thức sẵn có của `Window`. Tên giống nhau giữa các thư viện không bảo đảm hợp đồng giống nhau. Phải đọc rõ tùy chọn đầu/cuối khoảng, `cancel`, `flush`, giá trị trả về và đường lỗi trước khi thay một triển khai bằng triển khai khác.

## 2. Tách phản hồi trực tiếp khỏi công việc được điều tiết

Giả sử người dùng nhập lần lượt `d`, `do`, `dom`. Có ít nhất ba việc khác nhau:

1. Điều khiển nhập giữ văn bản và vị trí con trỏ.
2. Trang cho biết điều kiện hiện tại đã thay đổi.
3. Bộ lọc tính và công bố danh sách phù hợp.

Không cần trì hoãn cả ba chỉ vì muốn giảm số lần lọc. Trong lab, trình duyệt quản lý giá trị ô nhập theo hành vi gốc; handler chỉ cập nhật một dòng văn bản ngắn và lên lịch cho công việc nhỏ. Không đặt một lớp debounce trước việc ghi lại giá trị chính thức của điều khiển, không tạo lại input sau mỗi kết quả, không chuyển focus khi danh sách đổi.

Một danh sách đang hiển thị có thể thuộc điều kiện cũ. Đó chưa phải lỗi nếu trang nói rõ **kết quả của điều kiện nào**. Nó trở thành lỗi trải nghiệm khi dòng tiêu đề dùng chữ mới nhưng các hàng vẫn thuộc chữ cũ, khiến người đọc tưởng hai thứ đã đồng bộ.

Ví dụ thiết kế của bài có ba lớp văn bản:

| Lớp | Cập nhật khi nào | Điều nó khẳng định |
| --- | --- | --- |
| Điều kiện hiện tại | Trong handler nhập ngắn | Giá trị ô nhập lúc này |
| Nhãn từng bảng kết quả | Khi chính bảng đó được xử lý | Điều kiện đã dùng để tạo bảng |
| Vùng thông báo ngắn | Khi có kết quả hoặc hành động rõ ràng | Kết quả của một nhánh, không phải bản đọc lại mọi phím |

Việc tách này hữu ích ngay cả khi bộ lọc chỉ mất ít thời gian. Học cách đặt đúng hợp đồng trước, rồi mới đo xem công việc có cần được điều tiết trong sản phẩm thực hay không.

## 3. Debounce: chọn giá trị sau khoảng yên lặng

**Trailing debounce** trong bài nhận nhiều lời gọi nhưng chỉ giữ lời gọi mới nhất. Mỗi lời gọi đặt lại thời gian chờ. Nếu không có lời gọi mới trong khoảng yêu cầu, callback được phép xử lý snapshot cuối.

Dùng một đồng hồ mô hình với `wait = 400 ms`, giả sử mọi callback đủ điều kiện đều được giao ngay và không có lời gọi nào khác:

| Lời gọi | Thời điểm mô hình | Hạn chờ mới |
| --- | ---: | ---: |
| `D("d")` | 0 | 400 |
| `D("do")` | 100 | 500 |
| `D("dom")` | 220 | 620 |

Trace mô hình là một lần xử lý `dom` tại 620. Không xử lý riêng `d` và `do`. Đây là **bài toán với giả định đồng hồ đã nêu**, không phải lời hứa callback thật sẽ chạy đúng millisecond đó.

Một khoảng nhập không bao giờ có đủ yên lặng có thể liên tục lùi công việc. Đó là hệ quả của hợp đồng trailing thuần, không phải lỗi ngẫu nhiên. Nếu cần cập nhật trung gian trong một luồng thay đổi kéo dài, cân nhắc throttle, một nút áp dụng rõ ràng, hoặc phiên bản debounce có giới hạn chờ tối đa được thiết kế và kiểm thử riêng. Không tự gọi debounce đang dùng là có `maxWait` khi mã chưa triển khai tính chất đó.

Các biến thể thường gặp:

- **Leading debounce:** có thể xử lý ngay đầu đợt rồi khóa trong một khoảng.
- **Trailing debounce:** chờ và lấy giá trị cuối.
- **Leading + trailing:** cần quy định một lời gọi đơn lẻ có bị xử lý lần thứ hai hay không.

Lab chỉ triển khai trailing debounce. Nó không phải một hàm tùy chọn tổng quát cho mọi biến thể.

## 4. Throttle: giữ cập nhật trung gian nhưng không giữ mọi sự kiện

**Leading + latest-trailing throttle** của bài có hợp đồng khác:

- Lời gọi đầu tiên sau khi khởi tạo hoặc `cancel()` được xử lý ngay.
- Trong khoảng hạn chế kế tiếp, chỉ lưu lời gọi mới nhất.
- Nếu còn lời gọi đang chờ, một timer cho phép xử lý giá trị đó sau khoảng còn lại.
- Mốc của khoảng mới tính từ **lần callback thực sự bắt đầu chạy**, không từ một lưới thời gian toàn trang.
- Khi timer bị trễ, không phát lại hàng loạt các khoảng đã bỏ qua.

Vẫn dùng mô hình `wait = 400 ms`, callback giao đúng khi đủ điều kiện:

| Lời gọi | Thời điểm | Hiệu quả |
| --- | ---: | --- |
| `T("d")` | 0 | Xử lý `d` ngay |
| `T("do")` | 100 | Giữ `do`, chờ mốc 400 |
| `T("dom")` | 220 | Thay pending bằng `dom`, không thêm một timer thứ hai |
| Không có lời gọi khác | 400 | Xử lý `dom` |

Chỉ một lời gọi tại 0 tạo một lần xử lý, không tự phát sinh trailing ở 400. Nếu dừng nhập sau 220, giá trị cuối `dom` vẫn có đường được công bố. Một throttle chỉ-leading không có tính chất cuối này.

Có hai điểm cần đọc cẩn thận:

**Thứ nhất, mốc biên không phải giao dịch nguyên tử giữa input và timer.** Nếu lời gọi mới đã được xử lý trước một callback timer cũ đang đến hạn, mã của bài ưu tiên snapshot mới và bỏ pending cũ. Nếu timer chạy trước thì nó đã xử lý snapshot trước khi input mới tồn tại. Phải lý giải theo thứ tự thực thi thật, không theo hai nhãn thời gian đã làm tròn.

**Thứ hai, `flush()` là lệnh phá lệ có chủ đích.** Nó xử lý pending ngay, nên hai lần gọi callback có thể gần nhau hơn `wait`. Vì vậy không thể phát biểu “mọi lần gọi luôn cách nhau ít nhất 400 ms” nếu giao diện còn cho phép flush. Trong hợp đồng này, khoảng hạn chế áp dụng cho đường điều tiết thông thường; lệnh thực thi ngay là một đường riêng có tên rõ ràng.

### Sơ đồ chọn snapshot và quyền công bố

Sơ đồ mô tả chính sách của lab, không mô phỏng thứ tự sự kiện do mọi bộ gõ phát ra. Nhánh hủy bao gồm bắt đầu composition, reset và kết thúc quyền sở hữu; lệnh submit là đường lấy dữ liệu hiện tại riêng với flush.

```mermaid
flowchart TD
  A["Nhận input và cập nhật chữ phản hồi"] --> B{"Đang nhập tổ hợp?"}
  B -->|"Có"| C["Không xếp trạng thái trung gian"]
  B -->|"Không"| D["Chụp text, epoch và sequence"]
  D --> E["Debounce thay pending và đặt lại timer"]
  D --> F{"Throttle đủ điều kiện leading?"}
  F -->|"Có"| G["Chạy snapshot ngay"]
  F -->|"Chưa"| H["Giữ snapshot cuối và tối đa một ticket"]
  E --> I["Timer hoặc flush chọn pending"]
  H --> I
  I --> J["Gỡ trạng thái cũ trước callback"]
  G --> K{"Epoch còn quyền cập nhật?"}
  J --> K
  K -->|"Không"| L["Bỏ kết quả thuộc phiên cũ"]
  K -->|"Có"| M["Render danh sách và nhãn từ cùng snapshot"]
  N["Cancel, reset hoặc compositionstart"] --> O["Tăng epoch và hủy pending"]
  O --> L
  P["Submit khi đã hoàn tất nhập"] --> Q["Hủy lịch, lấy giá trị hiện tại cho cả hai nhánh"]
  Q --> M
```

## 5. Chốt hợp đồng cancel, flush và dữ liệu trước khi viết mã

Hai helper bên dưới dùng chung những quyết định sau:

| Thành phần | Hợp đồng của bài |
| --- | --- |
| `wait` | Số hữu hạn lớn hơn 0, tối đa 60.000 ms theo giới hạn tự chọn của helper |
| Đối số | Giữ mảng đối số cuối; không tự deep-clone đối tượng bên trong |
| `this` | Giữ ngữ cảnh của lời gọi đã được chọn và gọi callback bằng `apply` |
| Giá trị trả về của wrapper | Không đại diện cho kết quả công việc; wrapper trả `undefined` |
| `cancel()` | Xóa pending, hủy timer; throttle còn đưa mốc leading về trạng thái mới |
| `flush()` | Nếu có pending, lấy ra và gọi đồng bộ một lần, trả `true`; nếu không, trả `false` |
| Lỗi callback | Không nuốt lỗi; lỗi đồng bộ từ leading/flush truyền về bên gọi, lỗi trong timer đi theo đường lỗi của callback timer |
| Promise từ callback | Không chờ, không hủy và không quản lý Promise đó |
| Gọi lại từ callback | Trạng thái của lần cũ được tháo trước khi gọi hàm; lời gọi mới có thể tạo lịch riêng |

Đừng giữ nguyên một `Event` rồi đến lúc chạy mới đọc `event.target.value`. Lúc đó ô nhập có thể mang một giá trị khác. Lab lấy chuỗi, số phiên và số thứ tự ngay trong handler, rồi tạo snapshot nhỏ không đổi. Các helper không chịu trách nhiệm làm mọi đối tượng đầu vào trở nên bất biến.

Một timer handle được kiểm tra bằng `!== null`, không bằng `if (handle)`. Đó là lựa chọn làm trạng thái dễ kiểm tra với runtime mô phỏng có thể trả handle 0; không dựa vào tính truthy của một mã tài nguyên.

Ngoài hủy handle, mỗi lần hẹn có một đối tượng ticket. Callback cũ chỉ tiếp tục nếu ticket của nó vẫn là ticket đang được sở hữu. Đây là phòng vệ của mã ứng dụng khi bị gọi muộn hoặc được kiểm thử bằng callback đã giữ lại; không phải tuyên bố rằng `clearTimeout` không có hợp đồng hủy.

Theo [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers), timer là cơ chế hẹn callback, có thao tác hủy nhưng không bảo đảm lịch chạy chính xác. Đừng dùng `wait` làm đồng hồ đếm số sự kiện hoặc hạn thời gian nghiệp vụ. Phần quy tắc chọn snapshot và các lệnh bổ sung trong bảng trên là hợp đồng riêng của hai helper, không phải API do HTML chuẩn hóa.

## 6. Ví dụ hoàn chỉnh: so sánh hai chính sách trên cùng một ô nhập

### Dữ kiện, đầu ra và lý do chọn thiết kế

Đầu vào của sản phẩm mẫu là mảng tám tiêu đề cố định, ô tìm kiếm tối đa 80 code unit và hai helper cùng `wait=400`. Đầu ra là hai danh sách riêng, nhãn truy vấn đã xử lý, bộ đếm mỗi nhánh và trace bị chặn ở 12 dòng. Ba quyết định cần giữ khi mở rộng:

1. **Không dựng lại input.** Trình duyệt giữ văn bản/con trỏ; handler chỉ chụp chuỗi cho phần dẫn xuất. Điều tiết phần lọc không được biến thành điều tiết việc tiếp nhận chữ.
2. **Một snapshot cho nội dung và nhãn.** `runLane` không đọc lại input để đặt nhãn; vì vậy bảng cũ không bị gắn nhãn truy vấn mới khi nhánh kia còn chờ.
3. **Hai cấp quyền sở hữu.** Ticket thuộc helper ngăn lịch đã bị thay tiếp tục; epoch thuộc controller ngăn snapshot của phiên hủy/reset/composition cũ công bố. Hai lớp không thay thế nhau và không hủy Promise của một công việc tương lai.

| Dữ kiện / nhánh | Đầu ra cần đối chiếu |
| --- | --- |
| Mở trang rồi submit điều kiện rỗng | Mỗi nhánh có tám tiêu đề, bộ đếm mỗi nhánh bằng 1; không cần có pending trước |
| Áp dụng ngay `DOM` | Mỗi nhánh có đúng hai tiêu đề DOM và nhãn từ cùng snapshot |
| Áp dụng ngay `biểu mẫu` | Mỗi nhánh có hai tiêu đề Biểu mẫu; không tự bỏ dấu để tìm gần đúng |
| Áp dụng ngay `không-trùng` | Danh sách rỗng, số lượng 0 và không còn hàng từ truy vấn trước |
| Hủy pending rồi test gọi callback đã giữ lại | Kết quả đã có giữ nguyên; callback hết ticket/epoch không tăng bộ đếm |
| Bắt đầu composition khi còn pending | Bỏ lịch cũ, giữ kết quả cũ, chờ nhận giá trị cuối theo chính sách nhập |
| Flush khi không có pending | Không sinh thêm lượt lọc; chỉ phản hồi lệnh đã kiểm tra hai nhánh |
| Reset sau nhiều lần thao tác hữu hạn | Input, bộ đếm và danh sách về trạng thái ban đầu; trace không hồi sinh từ callback cũ |

Đây là đầu ra chấp nhận và các nhánh cần kiểm chứng. Bảng không phải tuyên bố đã chạy trình duyệt, IME hoặc AT; các trace theo millisecond ở phần lý thuyết chỉ thuộc mô hình đã giả định.

Lưu toàn bộ khối dưới đây thành một tệp HTML rồi mở bằng trình duyệt hỗ trợ JavaScript. Trang không cần thư viện, máy chủ hoặc dữ liệu bên ngoài. `400 ms` là tham số để quan sát bằng tay, không phải khuyến nghị mặc định cho mọi giao diện.

Giới hạn có chủ đích:

- Chỉ có tám tiêu đề hư cấu; mỗi lần lọc và render đều nhỏ, hữu hạn.
- Không mạng, không lưu trữ, không giả lập tải lớn.
- Bộ lọc không phân biệt hoa/thường nhưng không bỏ dấu tiếng Việt.
- Helper chỉ thích hợp với callback đồng bộ ngắn trong lab; nếu callback sau này bất đồng bộ, cần thêm hợp đồng quyền công bố kết quả.
- Trang không đo thời gian phản hồi đầu vào đến điểm ảnh và không đưa ra kết luận đạt chuẩn khả năng tiếp cận.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>So sánh debounce và throttle ngoại tuyến</title>
  <style>
    body { max-width: 64rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif; color: #17233b; background: #fff; }
    input, button { font: inherit; }
    input { width: min(100%, 30rem); box-sizing: border-box; padding: .6rem; }
    button { margin: .4rem .35rem .4rem 0; padding: .5rem .75rem; }
    :focus-visible { outline: 3px solid #1359b5; outline-offset: 3px; }
    .columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
      gap: 1rem; }
    section { border: 1px solid #68778c; border-radius: .5rem; padding: 1rem; }
    .meta { overflow-wrap: anywhere; }
    #trace { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3fa;
      padding: 1rem; max-height: 18rem; overflow: auto; }
    #notice { min-height: 3em; }
  </style>
</head>
<body>
  <h1>Chọn lần xử lý, không trì hoãn chữ đang nhập</h1>
  <p id="help">Lọc tám tiêu đề hư cấu. Hai nhánh dùng cùng khoảng 400 ms.
    Nhập liên tiếp rồi dừng, hoặc dùng các nút để điều khiển phần đang chờ.</p>
  <form id="filter-form">
    <label for="query">Từ trong tiêu đề bài học</label><br>
    <input id="query" name="query" type="search" maxlength="80"
      autocomplete="off" aria-describedby="help">
    <div>
      <button type="submit">Áp dụng ngay</button>
      <button id="flush" type="button">Chạy phần đang chờ</button>
      <button id="cancel" type="button">Hủy phần đang chờ</button>
      <button id="reset" type="button">Đặt lại ví dụ</button>
    </div>
  </form>
  <p id="current" class="meta">Điều kiện hiện tại: rỗng.</p>
  <p id="notice" role="status" aria-atomic="true">Sẵn sàng. Chưa lọc.</p>
  <div class="columns">
    <section aria-labelledby="deb-title">
      <h2 id="deb-title">Debounce cuối khoảng</h2>
      <p id="deb-meta" class="meta">Chưa xử lý.</p>
      <ul id="deb-results"></ul>
    </section>
    <section aria-labelledby="thr-title">
      <h2 id="thr-title">Throttle đầu và cuối khoảng</h2>
      <p id="thr-meta" class="meta">Chưa xử lý.</p>
      <ul id="thr-results"></ul>
    </section>
  </div>
  <h2>Trace giới hạn 12 dòng</h2>
  <p>Chỉ ghi lúc nhánh xử lý. Dấu thời gian không phải thời điểm paint.</p>
  <pre id="trace">Chưa có lượt xử lý.</pre>
  <noscript>Ví dụ tương tác cần JavaScript. Không có dữ liệu được gửi đi.</noscript>
  <script>
    "use strict";

    const timerRuntime = {
      now: () => performance.now(),
      set: (callback, delay) => window.setTimeout(callback, delay),
      clear: (handle) => window.clearTimeout(handle)
    };

    function validateRateArguments(fn, wait) {
      if (typeof fn !== "function") throw new TypeError("Cần callback dạng hàm.");
      if (!Number.isFinite(wait) || wait <= 0 || wait > 60000) {
        throw new RangeError("wait phải thuộc khoảng (0, 60000].");
      }
    }

    function createDebounce(fn, wait, runtime = timerRuntime) {
      validateRateArguments(fn, wait);
      let ticket = null;
      let pending = null;

      function clearWake() {
        if (ticket !== null) {
          runtime.clear(ticket.handle);
          ticket = null;
        }
      }
      function takePending() {
        const job = pending;
        pending = null;
        return job;
      }
      function invoke(job) {
        fn.apply(job.context, job.args);
      }
      function wrapped(...args) {
        clearWake();
        pending = { context: this, args };
        const own = { handle: null };
        ticket = own;
        own.handle = runtime.set(() => {
          if (ticket !== own) return;
          ticket = null;
          const job = takePending();
          if (job !== null) invoke(job);
        }, wait);
      }
      wrapped.cancel = () => {
        clearWake();
        pending = null;
      };
      wrapped.flush = () => {
        if (pending === null) return false;
        clearWake();
        const job = takePending();
        invoke(job);
        return true;
      };
      return wrapped;
    }

    function createThrottle(fn, wait, runtime = timerRuntime) {
      validateRateArguments(fn, wait);
      let lastStarted = null;
      let ticket = null;
      let pending = null;

      function clearWake() {
        if (ticket !== null) {
          runtime.clear(ticket.handle);
          ticket = null;
        }
      }
      function invoke(job) {
        lastStarted = runtime.now();
        fn.apply(job.context, job.args);
      }
      function takePending() {
        const job = pending;
        pending = null;
        return job;
      }
      function wrapped(...args) {
        const job = { context: this, args };
        const now = runtime.now();
        if (lastStarted === null || now - lastStarted >= wait) {
          clearWake();
          pending = null;
          invoke(job);
          return;
        }
        pending = job;
        if (ticket !== null) return;
        const own = { handle: null };
        ticket = own;
        own.handle = runtime.set(() => {
          if (ticket !== own) return;
          ticket = null;
          const selected = takePending();
          if (selected !== null) invoke(selected);
        }, Math.ceil(wait - (now - lastStarted)));
      }
      wrapped.cancel = () => {
        clearWake();
        pending = null;
        lastStarted = null;
      };
      wrapped.flush = () => {
        if (pending === null) return false;
        clearWake();
        const job = takePending();
        invoke(job);
        return true;
      };
      return wrapped;
    }

    const lessons = Object.freeze([
      "DOM và cây phần tử",
      "DOM và nội dung văn bản",
      "Sự kiện bàn phím",
      "Biểu mẫu cơ bản",
      "Biểu mẫu và thông báo lỗi",
      "Bộ hẹn giờ trong trình duyệt",
      "Quản lý tiêu điểm",
      "Lưu trạng thái giao diện"
    ]);
    const get = (id) => document.getElementById(id);
    const form = get("filter-form");
    const input = get("query");
    const current = get("current");
    const notice = get("notice");
    const trace = get("trace");
    const lanes = {
      deb: { name: "Debounce", meta: get("deb-meta"), list: get("deb-results"), count: 0 },
      thr: { name: "Throttle", meta: get("thr-meta"), list: get("thr-results"), count: 0 }
    };
    let epoch = 0;
    let sequence = 0;
    let composing = false;
    let lastQueuedText = null;
    let lines = [];
    let origin = performance.now();

    function readText() {
      return input.value.slice(0, 80);
    }
    function describe(text) {
      return text === "" ? "rỗng" : JSON.stringify(text);
    }
    function showCurrent() {
      const suffix = composing ? " Đang nhập tổ hợp; chưa nhận điều kiện mới." : "";
      current.textContent = "Điều kiện hiện tại: " + describe(readText()) + "." + suffix;
    }
    function snapshot() {
      sequence += 1;
      return Object.freeze({ epoch, sequence, text: readText() });
    }
    function filterTitles(text) {
      const key = text.trim().toLocaleLowerCase("vi");
      return lessons.filter((title) => title.toLocaleLowerCase("vi").includes(key));
    }
    function runLane(key, job) {
      if (job.epoch !== epoch) return;
      const lane = lanes[key];
      const matches = filterTitles(job.text);
      const fragment = document.createDocumentFragment();
      for (const title of matches) {
        const item = document.createElement("li");
        item.textContent = title;
        fragment.append(item);
      }
      lane.list.replaceChildren(fragment);
      lane.count += 1;
      lane.meta.textContent = "Lần " + lane.count + "; điều kiện " + describe(job.text) +
        "; " + matches.length + " bài; snapshot #" + job.sequence + ".";
      const elapsed = (performance.now() - origin).toFixed(1);
      lines.push(elapsed + " ms | " + lane.name + " | #" + job.sequence +
        " | " + describe(job.text) + " | " + matches.length + " bài");
      lines = lines.slice(-12);
      trace.textContent = lines.join("\n");
      notice.textContent = lane.name + ": " + matches.length +
        " bài cho điều kiện " + describe(job.text) + ".";
    }

    const debounced = createDebounce((job) => runLane("deb", job), 400);
    const throttled = createThrottle((job) => runLane("thr", job), 400);

    function cancelPending() {
      debounced.cancel();
      throttled.cancel();
    }
    function queueCurrent() {
      const text = readText();
      if (text === lastQueuedText) return;
      lastQueuedText = text;
      const job = snapshot();
      debounced(job);
      throttled(job);
    }
    input.addEventListener("input", (event) => {
      showCurrent();
      if (composing || event.isComposing) return;
      queueCurrent();
    });
    input.addEventListener("compositionstart", () => {
      composing = true;
      epoch += 1;
      cancelPending();
      lastQueuedText = null;
      showCurrent();
      notice.textContent = "Đang nhập tổ hợp. Đã hủy phần đang chờ; kết quả cũ được giữ.";
    });
    input.addEventListener("compositionend", () => {
      composing = false;
      showCurrent();
      queueCurrent();
    });
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (composing) {
        notice.textContent = "Hoàn tất nhập tổ hợp rồi áp dụng điều kiện.";
        return;
      }
      epoch += 1;
      cancelPending();
      lastQueuedText = readText();
      const job = snapshot();
      runLane("deb", job);
      runLane("thr", job);
      notice.textContent = "Đã áp dụng ngay cho cả hai nhánh: " + describe(job.text) + ".";
    });
    get("flush").addEventListener("click", () => {
      const didDebounce = debounced.flush();
      const didThrottle = throttled.flush();
      notice.textContent = "Đã chạy phần chờ: debounce " + (didDebounce ? "có" : "không") +
        ", throttle " + (didThrottle ? "có" : "không") + ".";
    });
    get("cancel").addEventListener("click", () => {
      epoch += 1;
      cancelPending();
      lastQueuedText = null;
      notice.textContent = "Đã hủy phần đang chờ; văn bản và kết quả đã có được giữ nguyên.";
    });
    get("reset").addEventListener("click", () => {
      epoch += 1;
      cancelPending();
      input.value = "";
      composing = false;
      lastQueuedText = null;
      sequence = 0;
      lines = [];
      origin = performance.now();
      for (const lane of Object.values(lanes)) {
        lane.count = 0;
        lane.list.replaceChildren();
        lane.meta.textContent = "Chưa xử lý.";
      }
      trace.textContent = "Chưa có lượt xử lý.";
      showCurrent();
      notice.textContent = "Đã đặt lại ví dụ. Chưa lọc.";
    });
    window.addEventListener("pagehide", () => {
      epoch += 1;
      cancelPending();
      lastQueuedText = null;
      composing = false;
      showCurrent();
    });
    showCurrent();
  </script>
</body>
</html>
```

## 7. Đọc luồng chạy bằng các bất biến

### 7.1. Hai nhánh giữ hai ý nghĩa của tính mới

Cả hai nhánh nhận cùng một snapshot cho một điều kiện đã chấp nhận, nhưng không buộc cùng lúc công bố snapshot đó. Throttle có thể đã xử lý `d`, debounce vẫn chưa xử lý gì; sau khi dừng nhập, cả hai có thể cùng hiển thị `dom`. Đây là khác biệt được dùng để học, không phải hai bản sao phải luôn giống nhau sau từng phím.

`job.epoch === epoch` nghĩa là snapshot còn thuộc phiên được phép cập nhật. Nó **không** có nghĩa `job.sequence` phải là số mới nhất toàn trang. Throttle được thiết kế để công bố những trạng thái trung gian; nếu loại mọi snapshot không phải mới nhất theo một quy tắc sai chỗ, bạn có thể vô tình xóa tác dụng của throttle.

Khi hủy, reset, bắt đầu composition hoặc rời trang, epoch tăng và lịch chờ được hủy. Kết hợp hai lớp giúp cách viết và kiểm thử rõ ràng: helper bỏ quyền của ticket, controller bỏ quyền của snapshot. Callback cũ của phiên trước không được làm tăng bộ đếm hay viết trace mới.

### 7.2. Vì sao đọc chuỗi ngay thay vì giữ event?

Snapshot chứa một chuỗi đã lấy từ input, không chứa input node hoặc đối tượng event. Ví dụ một pending được chọn cho `do` thì nó vẫn là snapshot `do`, ngay cả khi người dùng tiếp tục nhập trước khi nhánh khác chạy. Nhãn kết quả luôn lấy từ `job.text`, không đọc lại điều khiển sau khi lọc.

Giới hạn 80 code unit UTF-16 trong `readText()` là hợp đồng của lab, bổ sung cho `maxlength` trong giao diện. Nó không phải cách kiểm tra dữ liệu tổng quát và cũng không nhằm đếm ký tự hiển thị theo grapheme. Bộ lọc chỉ tìm chuỗi con sau trim và chuyển chữ thường theo locale tiếng Việt. Nó cố ý không giải quyết tìm kiếm bỏ dấu, xếp hạng hay chuẩn hóa Unicode cho một hệ tìm kiếm hoàn chỉnh.

### 7.3. Vì sao lấy pending ra trước khi gọi callback?

Một callback có thể gọi lại wrapper, gọi `cancel()` hoặc phát sinh mã khác đồng bộ. Nếu sau callback mới viết `pending = null`, trạng thái mới mà callback vừa tạo có thể bị xóa nhầm. Hai helper lấy snapshot được chọn ra khỏi pending và gỡ ticket cũ **trước** khi chuyển quyền cho callback.

Đây cũng là lý do không đặt một khối `finally` ghi trạng thái cũ vô điều kiện sau callback. Với một API nhiều đường vào, “dọn cho sạch” phải có chủ sở hữu, không phải mọi lượt đều được xóa biến dùng chung.

Trong throttle, `lastStarted` được cập nhật trước callback. Nếu callback gọi lại wrapper ngay, lời gọi lồng nhau được coi là nằm trong khoảng hạn chế mới; nó không lập tức vượt qua leading chỉ vì hàm ngoài chưa trả về.

### 7.4. Vì sao submit không chỉ flush?

`flush()` chỉ xử lý những gì **đã pending**. Nếu một input được đổi giá trị bằng chương trình mà không có event, hoặc người dùng chưa gõ gì, có thể không tồn tại pending. Bấm “Áp dụng ngay” trong lab có ý nghĩa mạnh hơn: lấy điều kiện hiện tại rồi xử lý cả hai bảng, bất kể lịch trước.

Submit do đó tăng epoch, hủy hai helper và tạo snapshot mới. Nó không phụ thuộc vào một lần nhập trước đó. Nút “Chạy phần đang chờ” mới là nơi thể hiện đúng ngữ nghĩa `flush()`; bấm nhiều lần sau khi pending đã hết không tự tăng bộ đếm.

Sau submit, throttle được `cancel()` nên lần thay đổi kế tiếp là leading của một đợt mới. Đây là quyết định của lab. Một sản phẩm khác có thể muốn duy trì cửa sổ throttle qua submit, nhưng phải mô tả và kiểm thử chính sách khác ấy.

### 7.5. Vì sao có cả `composing` và `event.isComposing`?

Nhập tiếng Việt, tiếng Nhật hoặc các cách nhập tổ hợp không nên bị coi đơn giản là một chuỗi phím đã hoàn tất. Lab giữ phản hồi văn bản ngắn trong lúc composition, nhưng không nhận từng trạng thái trung gian vào hai bộ lọc. Bắt đầu composition còn hủy pending của đợt trước; kết thúc thì nhận giá trị hiện tại.

`lastQueuedText` tránh xếp lại cùng chuỗi ngay sau khi đã nhận nó ở `compositionend`, chẳng hạn khi một input tiếp theo cũng phản ánh cùng giá trị. Nếu giá trị thật khác thì vẫn nhận snapshot mới. Kiểm tra trên bộ gõ/trình duyệt mục tiêu vẫn cần thiết; gọi thủ công các handler không chứng minh thứ tự sự kiện của IME thật. Mốc sự kiện và thuộc tính được tra trong [W3C UI Events](https://www.w3.org/TR/uievents/#events-compositionevents).

Nút áp dụng không được biến thành lệnh kết thúc composition bằng cách tự ý sửa input. Lab chỉ yêu cầu hoàn tất thao tác nhập trước; không chuyển focus trong callback timer. Chính sách đơn giản này cần được đánh giá bằng nhập liệu thật, không chỉ bằng chuột.

## 8. Đánh giá ảnh hưởng đến phản hồi tương tác

Có thể điều tiết đúng về logic mà trải nghiệm vẫn kém. Một số ví dụ:

- Debounce cho phép nhập liên tục nhưng người dùng chờ mãi mà không biết danh sách thuộc điều kiện nào.
- Throttle giảm số lần gọi nhưng mỗi callback vẫn làm quá nhiều việc trên main thread.
- Kết quả đổi thường xuyên đến mức khó đọc, dù trace cho thấy số lần xử lý đã giảm.
- Một live region lặp lại cả chuỗi dài sau mỗi nhịp làm trải nghiệm nghe trở nên ồn.
- Debounce một hành động xác nhận rõ ràng khiến người dùng bấm lần nữa vì tưởng lần đầu chưa có hiệu lực.

Trong lab, dòng “Điều kiện hiện tại” được cập nhật trong handler đồng bộ ngắn. Điều đó chứng minh DOM đã được sửa tại điểm đó, **không chứng minh điểm ảnh đã được trình bày ngay lúc ấy**. Công việc tính, cập nhật DOM và cơ hội hiển thị thuộc các lớp khác nhau. Không suy ra paint chỉ từ một log hoặc một timer; xem [WHATWG: Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops).

Dấu `performance.now()` dùng để đọc khoảng tương đối trong cùng trang. Đồng hồ này không dùng giờ lịch và không phải cảm biến cho hành động nhìn thấy của người dùng. Độ phân giải có thể bị giới hạn; những số thập phân được in ra không làm phép đo có độ chính xác tương ứng. Mô hình thời gian được mô tả trong [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/#dom-performance-now).

Muốn quyết định có cải thiện hay không, ghi rõ điều cần quan sát:

1. Người dùng có giữ được vị trí nhập, dùng bàn phím và sửa điều kiện bình thường không?
2. Có phản hồi rõ ngay cho thao tác chủ động như áp dụng/hủy không?
3. Danh sách và nhãn truy vấn có nhất quán không?
4. Số lần gọi giảm có đi cùng chi phí callback nhỏ, hay chỉ dồn việc vào một lần dài hơn?
5. Trên thiết bị và dữ liệu mục tiêu, tác vụ có còn dễ hoàn thành không?

Không cần gắn một ngưỡng `wait` duy nhất cho cả tìm kiếm, kéo thanh điều khiển, autosave và gửi biểu mẫu. Bảng lọc là tác vụ đọc có thể bỏ các trạng thái trung gian. Ghi lại lịch sử giao dịch hoặc mọi điểm của một nét vẽ là bài toán khác: bỏ một sự kiện có thể làm mất dữ liệu cần giữ. Debounce/throttle không thay thế hàng đợi bền vững hay chính sách nghiệp vụ.

## 9. Từ timer đang chờ đến công việc bất đồng bộ

Hai helper chỉ chọn **lúc bắt đầu gọi callback**. Nếu thay callback bằng một hàm async, wrapper không tự chờ nó. Một throttle có thể bắt đầu lời gọi mới trong khi Promise từ lần trước vẫn pending. Điều này không mâu thuẫn với hợp đồng helper trong bài.

Trước khi đưa mạng hoặc xử lý nền vào một phiên bản ứng dụng, phải chọn thêm:

- Có cho nhiều công việc chồng nhau không, hay bỏ/lùi lượt khi đang bận?
- Ai giữ token cho quyền công bố kết quả?
- Hủy timer có cần đi cùng API hủy công việc đang chạy không?
- Một kết quả cũ đến sau kết quả mới có bị loại không?
- Thất bại nào được hiển thị, thất bại nào thuộc phiên đã hết quyền?

Không thêm một `async` trước `runLane` rồi coi mọi bài toán này đã được giải quyết. Lab không có I/O, không thử đường mạng và không đưa mã gọi dịch vụ vào ví dụ. Bạn có thể học quyền sở hữu bằng một Promise cục bộ được điều khiển trong kiểm thử, nhưng vẫn phải gọi đúng tên lớp bằng chứng đó.

Với component có thể tháo khỏi trang, `pagehide` ở lab không thay cho phương thức `dispose()` của component. Cần hủy timer khi chủ sở hữu kết thúc và tháo listener bằng đúng tham chiếu/cấu hình tương ứng, hoặc quản lý listener bằng signal phù hợp. Cơ chế listener thuộc [WHATWG DOM: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget); phần vòng đời cụ thể phải do ứng dụng xác định.

## 10. Ma trận tự kiểm tra: tách hợp đồng logic và quan sát trình duyệt

Các ca dưới đây là **kế hoạch kiểm tra**, không phải biên bản đã chạy trên trình duyệt hoặc công nghệ hỗ trợ. Chọn bản sao tệp sạch, ghi trình duyệt/phiên bản, hệ điều hành, bộ gõ, `wait` và cách tạo đầu vào. Không lấy một lần sleep trong test rồi so tuyệt đối số millisecond như tiêu chí duy nhất.

| Ca | Thao tác hoặc dữ kiện | Điều cần đối chiếu |
| --- | --- | --- |
| 1. Một thay đổi | Nhập `DOM` rồi dừng | Throttle xử lý đầu đợt; debounce xử lý sau khoảng yên; mỗi nhánh cuối có hai bài DOM |
| 2. Một đợt ngắn | Tạo chuỗi snapshot `d`, `do`, `dom` trong khoảng mô hình | Debounce lấy cuối; throttle đầu và có trailing mới nhất, không lưu mọi snapshot |
| 3. Khoảng liên tục | Nhiều thay đổi hữu hạn, không đủ yên giữa các lần | Debounce có thể vẫn chờ; throttle công bố trung gian theo hợp đồng; không hứa số lần từ tốc độ gõ bằng tay |
| 4. Flush | Tạo pending rồi bấm Chạy phần đang chờ hai lần | Lần đầu có thể chạy một/hai nhánh; lần sau không gọi lại nếu không có đầu vào mới |
| 5. Cancel | Tạo pending, hủy, tiếp tục chờ | Kết quả đã có giữ nguyên; pending cũ không tăng đếm; nhập mới được nhận lại |
| 6. Submit sạch | Ngay sau mở trang, bấm Áp dụng ngay | Cả hai nhánh xử lý điều kiện rỗng, mỗi nhánh có tám bài |
| 7. Submit khi đang chờ | Nhập rồi áp dụng | Hai bảng dùng cùng snapshot mới; callback phiên cũ không viết đè sau đó |
| 8. Reset | Tạo pending rồi đặt lại | Văn bản rỗng, bộ đếm/trace/danh sách về trạng thái chưa xử lý; không hồi sinh kết quả cũ |
| 9. Composition | Nhập bằng bộ gõ mục tiêu | Không lọc các bước trung gian; giá trị cuối được nhận, không cố thay input/focus để kết thúc nhập |
| 10. Không có kết quả | Áp dụng `không-trùng` | Mỗi danh sách rỗng, nhãn nói 0 bài; không còn hàng cũ |
| 11. Văn bản có dấu | Áp dụng `biểu mẫu` | Hai tiêu đề phù hợp; khác dấu không được tự coi tương đương |
| 12. Vòng đời | Có pending rồi rời trang/quay lại theo khả năng trình duyệt | Không dựa vào callback cũ để khôi phục trang; kiểm tra trang nhận thao tác mới và ghi nhận thực tế bfcache riêng |
| 13. Bàn phím | Tab qua input/nút, dùng submit | Không mất con trỏ do kết quả tự đổi, không có bẫy Tab; input còn sửa được |
| 14. Trình đọc màn hình | Chạy một tác vụ rồi đọc kết quả | Nhãn input, trạng thái ngắn và nhãn từng bảng có nghĩa; không hứa mọi cập nhật đều được đọc nguyên văn |

Ở lớp helper, dùng runtime kiểm soát được với `now`, `set`, `clear`. Đây là chỗ cắm kiểm thử có hợp đồng: `set` hẹn callback cho lượt sau và trả handle; `clear` thu hồi handle; `now` không giảm. Không truyền runtime thực thi callback đồng bộ ngay bên trong `set` vì nó không theo mô hình helper giả định.

Những ca logic nên có:

- Handle 0 vẫn được hủy; một callback cũ giữ lại trong test không có quyền chạy việc mới.
- Debounce chỉ gọi snapshot cuối và giữ đúng `this`.
- Throttle một lời gọi không sinh trailing thừa; pending được thay chứ không nhân timer.
- Flush lấy pending ra trước callback; callback tự xếp một lượt mới không bị lần flush cũ xóa.
- Cancel reset mốc leading của throttle đúng chính sách đã công bố.
- Khi lời gọi mới chạy trước timer cũ tại mốc biên, chỉ snapshot mới của đường đó được gọi.
- Callback ném lỗi không để pending cũ bị phát lại ở lần flush sau.

Kết quả của những test này chỉ xác nhận logic helper/controller dưới lịch đã chọn. Nó không chứng minh lịch timer thật, tần suất màn hình, chuỗi sự kiện bộ gõ, thứ tự focus hay cách một AT thông báo. Đừng tự tạo một “trình duyệt mô phỏng” rồi dùng kết quả đó thay cho lượt quan sát còn thiếu.

Vùng `role="status"` của ví dụ có mục đích phản hồi mà không lấy focus. Danh sách kết quả và câu tóm tắt không phải cùng loại nội dung; cần thử mức ồn trong hành trình thật. Tham khảo [WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html). Một thuộc tính ARIA đúng và một DOM test PASS chưa đủ để kết luận toàn trang đáp ứng WCAG.

## Lỗi thường gặp và cách sửa

| Cách làm có vấn đề | Vì sao sai với mục tiêu | Hướng điều chỉnh |
| --- | --- | --- |
| Tạo helper mới trong mỗi handler input | Mỗi closure có timer riêng, không cùng điều tiết một luồng | Tạo một instance cho một chủ sở hữu, giữ tham chiếu để hủy |
| Debounce cả việc cập nhật mô hình input | Phản hồi và dữ liệu hiện tại có thể bị chậm/không đồng bộ | Lưu giá trị hiện tại ngay; chỉ điều tiết công việc dẫn xuất cần thiết |
| Giữ event rồi đọc target lúc chạy | Đọc giá trị mới thay vì dữ kiện của lời gọi đã chọn | Chụp chuỗi và token trong handler |
| Mọi lời gọi trong throttle đều tạo timeout | Lưu cả đợt thay vì giữ pending cuối | Tối đa một ticket cho nhánh; thay snapshot pending |
| Chỉ có leading nhưng hứa kết quả cuối | Thay đổi cuối có thể nằm trong khoảng bị bỏ | Bổ sung trailing đúng hợp đồng hoặc đổi lời hứa |
| Gọi `flush` như lệnh đọc không tác dụng phụ | Flush chạy callback đồng bộ và có thể vượt nhịp thông thường | Đặt tên/nút rõ ràng, kiểm tra lỗi và đường gọi lại |
| Hủy timer rồi coi Promise cũ đã hủy | Công việc đã bắt đầu có vòng đời khác | Thêm quyền công bố và API hủy phù hợp với công việc |
| Sau callback mới xóa pending vô điều kiện | Xóa luôn lượt mới được callback xếp lại | Tháo trạng thái của lượt cũ trước khi gọi mã bên ngoài |
| Dùng `Date.now()` để đo khoảng của helper | Thời gian giờ lịch có thể điều chỉnh | Dùng cùng một đồng hồ đơn điệu cho khoảng tương đối |
| Chọn `wait` bằng một con số truyền miệng | Đánh đổi phụ thuộc tác vụ/thiết bị và nhu cầu người dùng | Ghi giả thuyết, thử hành trình và đo phạm vi thật sự cần |
| Kết quả mới nhưng nhãn dùng input hiện tại | Nhãn có thể không còn khớp dữ kiện đã tính | Render kết quả và nhãn từ cùng snapshot |
| Live region đọc mọi đầu vào và toàn danh sách | Tạo phản hồi nghe quá dày, dễ lấn tác vụ nhập | Giữ trạng thái ngắn có ngữ cảnh, không tự chuyển focus, kiểm tra bằng AT thật |

Một cảnh báo phụ: `requestAnimationFrame` không phải “throttle 16 ms” có thể thay thẳng cho mọi trường hợp. Nó phù hợp với một số công việc đồng bộ theo cơ hội khung hình, nhưng không tự bảo đảm giá trị cuối, cơ chế hủy nghiệp vụ hay khoảng thời gian cố định. Hãy chọn theo loại công việc trước khi đổi API.

## Bài thực hành

Làm trên bản sao ngoại tuyến, không thay dữ liệu thật. Mỗi bài độc lập với các bài còn lại. Các mốc thời gian dưới đây thuộc đồng hồ mô hình đã giả định; kiểm tra trình duyệt/IME/AT là một lớp bằng chứng riêng.

### Bài 1. Vẽ trace theo đồng hồ mô hình

Cho `wait = 400`, các lời gọi xảy ra tại 0, 120 và 260 với dữ liệu `A`, `B`, `C`; không còn lời gọi khác. Giả sử callback đủ điều kiện được giao ngay. Viết riêng trace trailing debounce và leading+latest-trailing throttle. Sau đó thêm một `flush()` ở 300, nêu vì sao phát biểu về khoảng cách hai lần gọi phải đổi.

**Đầu ra:** hai trace gốc, hai trace có flush và giải thích về pending/timer sau lần chạy cuối.

### Bài 2. Kiểm tra hủy mà không dùng sleep

Thiết kế runtime giả hữu hạn, trả handle đầu tiên bằng 0 và cho test giữ lại callback dù đã clear. Kiểm tra helper debounce: xếp `A`, xếp `B`, hủy, rồi gọi thủ công callback cũ. Tiếp tục xếp `C` và giao callback hợp lệ.

**Đầu ra:** chỉ một lần xử lý `C`, ghi nhận clear đối với handle phù hợp và không còn pending sau flush cuối. Nêu rõ runtime giả không chứng minh timer trình duyệt chạy lúc nào.

### Bài 3. Thay phản hồi mà không phá dữ kiện

Trong lab, thêm một dòng riêng “Đang chờ điều kiện mới” cho từng nhánh. Nó phải hết chờ đúng khi nhánh đó xử lý, khi hủy hoặc reset; không được dùng nhãn đó thay cho truy vấn đã xử lý. Giữ nguyên input node và không thêm focus trong timer.

**Đầu ra:** mỗi dòng phản ánh pending của chính helper, không phản ánh việc throttle đang còn trong khoảng hạn chế. Đối chiếu leading đơn lẻ, trailing, flush, cancel, reset và compositionstart.

### Bài 4. Thử một callback gọi lại wrapper

Với helper độc lập, tạo callback cho dữ liệu `A` sẽ xếp lại dữ liệu `B` đúng một lần. Gọi wrapper với `A`, sau đó flush hoặc giao timer theo từng kịch bản riêng. Chứng minh `B` không bị cleanup của `A` xóa và không tạo đệ quy không giới hạn.

**Đầu ra:** bốn ca độc lập: debounce/timer, debounce/flush, throttle/timer, throttle/flush. Mỗi ca có trace `A, B`, kết thúc không pending. Runtime giả phải có giới hạn số callback để lỗi fixture không thành vòng chạy vô hạn.

### Bài 5. Chọn chính sách cho ba tác vụ

Ba tác vụ hư cấu: lọc danh mục đọc, xem trước vị trí một thanh điều khiển, và xác nhận hoàn tất một biểu mẫu. Chọn làm ngay/debounce/throttle hoặc một phối hợp cho từng tác vụ. Nêu phần phản hồi phải có ngay, trạng thái trung gian có được bỏ không, hành động nào flush hoặc cancel, và bằng chứng cần thu trước khi khẳng định tốt hơn.

**Đầu ra:** một bảng ba hàng và một điều kiện từ chối điều tiết cho mỗi hàng. Không ép mọi tác vụ dùng helper của bài, không dùng ít callback làm kết luận chất lượng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

| Chính sách | Trace theo giả định đồng hồ | Trạng thái sau cùng |
| --- | --- | --- |
| Debounce, không flush | `C@660` | Hạn 400 rồi 520 bị thay; chỉ hạn 660 còn quyền; không pending |
| Throttle, không flush | `A@0, C@400` | B chỉ là pending trung gian, được C thay; không có trailing thứ hai nếu không nhập thêm |
| Debounce, flush ở 300 | `C@300` | Flush lấy C và hủy ticket đến hạn 660, nên không phát lại |
| Throttle, flush ở 300 | `A@0, C@300` | Flush chạy sớm hơn mốc 400 và cập nhật mốc lần bắt đầu thành 300 |

Khoảng 300 giữa hai lần throttle có chủ đích nhỏ hơn 400: flush là đường phá lệ. Không được dùng trace này để kết luận timer thật có sai số bằng 0. Nếu sau 300 xuất hiện lời gọi mới, cửa sổ thông thường được tính từ lần bắt đầu tại 300, không từ lưới 0/400/800 toàn trang.

### Đáp án Bài 2

Dùng hai helper và hàm kiểm tra đối số đã có trong lab. Fixture sau không đợi thời gian thật, chỉ giữ những callback hữu hạn để kiểm tra quyền sở hữu. `advanceTo` giao theo hạn mô hình; `deliverKept` cố gọi callback đã clear để kiểm tra guard, không mô tả cách trình duyệt thực hiện clearTimeout.

```js
function createModelClock() {
  let time = 0;
  let next = 0;
  const queue = new Map();
  const kept = new Map();
  const cleared = [];
  return {
    runtime: {
      now: () => time,
      set(callback, delay) {
        const id = next++;
        queue.set(id, { callback, due: time + delay });
        kept.set(id, callback);
        return id;
      },
      clear(id) {
        cleared.push(id);
        queue.delete(id);
      }
    },
    cleared,
    advanceTo(target) {
      if (!Number.isFinite(target) || target < time) throw new RangeError("Mốc sai.");
      let steps = 0;
      while (queue.size > 0) {
        const first = [...queue.entries()]
          .filter(([, job]) => job.due <= target)
          .sort((a, b) => a[1].due - b[1].due || a[0] - b[0])[0];
        if (!first) break;
        if (++steps > 30) throw new Error("Fixture vượt giới hạn hữu hạn.");
        const [id, job] = first;
        time = job.due;
        queue.delete(id);
        job.callback();
      }
      time = target;
    },
    deliverKept(id) {
      if (!kept.has(id)) throw new RangeError("Không có callback.");
      kept.get(id)();
    },
    pendingCount: () => queue.size
  };
}
```

Trong một phạm vi thử mới, chạy:

```js
const clock = createModelClock();
const calls = [];
const receiver = { tag: "owner" };
const d = createDebounce(function (text) {
  calls.push([text, this.tag]);
}, 400, clock.runtime);
d.call(receiver, "A");
d.call(receiver, "B");
d.cancel();
clock.deliverKept(0);
clock.deliverKept(1);
d.call(receiver, "C");
clock.advanceTo(400);
console.assert(JSON.stringify(calls) === '[["C","owner"]]');
console.assert(clock.cleared.includes(0) && clock.cleared.includes(1));
console.assert(d.flush() === false && clock.pendingCount() === 0);
```

Chỉ C được nhận vì hai ticket cũ đã mất quyền. Kiểm tra cả `this` xác nhận snapshot của lời gọi được chọn, không chỉ xác nhận số lần. Trong một bộ kiểm thử tự động, thay `console.assert` bằng assertion khiến test thất bại khi điều kiện sai; mã ở đây có thể dán vào Console để tự đối chiếu. Không dùng log PASS này thay cho thử trên trình duyệt thật.

### Đáp án Bài 3

Có thể bổ sung một getter chẩn đoán **do tác giả thiết kế**, chỉ đọc pending và không trả đối tượng job. Thêm dòng sau ngay trước `return wrapped;` trong **cả hai** helper:

```js
wrapped.isPending = () => pending !== null;
```

Trong section debounce thêm `<p id="deb-waiting"></p>`; trong section throttle thêm `<p id="thr-waiting"></p>`. Đây là văn bản trạng thái nhìn thấy riêng, không đặt thêm role status trên hai dòng, không thay meta của truy vấn đã xử lý. Thay đúng hai khai báo helper ban đầu bằng khối dưới, đặt sau hàm `runLane` và sau khi DOM đã được tạo:

```js
const waitingNodes = {
  deb: get("deb-waiting"),
  thr: get("thr-waiting")
};
function renderWaiting() {
  waitingNodes.deb.textContent = debounced.isPending()
    ? "Đang chờ điều kiện mới." : "Không có phần đang chờ.";
  waitingNodes.thr.textContent = throttled.isPending()
    ? "Đang chờ điều kiện mới." : "Không có phần đang chờ.";
}
function processAndShow(key, job) {
  runLane(key, job);
  renderWaiting();
}
const debounced = createDebounce((job) => processAndShow("deb", job), 400);
const throttled = createThrottle((job) => processAndShow("thr", job), 400);
```

Tiếp theo thêm `renderWaiting();` vào ba điểm: cuối `cancelPending()`, cuối `queueCurrent()` ngay sau `throttled(job)`, và cuối phần khởi tạo ngay sau `showCurrent();`. Không thêm timer mới. Các callback `processAndShow` chỉ chạy sau khi hai biến helper đã được khởi tạo; không gọi hàm đó trong lúc khai báo hai biến.

Vì helper gỡ pending trước callback, getter báo false ngay khi phần chờ được nhận xử lý. Cuối `queueCurrent` phải đọc lại cả hai nhánh: leading của throttle có thể chạy đồng bộ, trong khi debounce đã pending. Các tiêu chí:

- Sau thay đổi đầu tiên: debounce báo chờ, throttle không chờ; cửa sổ hạn chế không đồng nghĩa pending.
- Sau lời gọi thứ hai trong cửa sổ: cả hai báo chờ; timer/flush nào chạy thì chỉ nhánh đó hết chờ.
- Cancel/reset/compositionstart đều gọi `cancelPending`, nên hai dòng hết chờ nhưng meta cũ không bị đổi sai.
- Submit hủy pending rồi xử lý snapshot mới; hai dòng không chờ dù không có input trước.
- Flush rỗng không sinh công việc; label của truy vấn đã xử lý vẫn là `job.text`.

Nếu sau này callback trở thành async, `isPending` chỉ nói **đang chờ được gọi**, không nói công việc đã bắt đầu còn bận hay không. Khi ấy phải có trạng thái busy riêng, không đổi ý nghĩa getter một cách âm thầm.

### Đáp án Bài 4

Trong một phạm vi mới, dùng hai helper gốc và chép lại đầy đủ `createModelClock` từ đáp án Bài 2. Fixture là tiện ích kiểm thử độc lập, không cần chạy các thao tác A/B/C của Bài 2 trước. Chạy đủ bốn tổ hợp:

```js
for (const make of [createDebounce, createThrottle]) {
  for (const mode of ["timer", "flush"]) {
    const c = createModelClock();
    const out = [];
    let wrapped;
    wrapped = make((text) => {
      out.push(text);
      if (text === "A") wrapped("B");
    }, 400, c.runtime);
    wrapped("A");
    if (mode === "flush") wrapped.flush();
    c.advanceTo(800);
    console.assert(JSON.stringify(out) === '["A","B"]');
    console.assert(wrapped.flush() === false);
    console.assert(c.pendingCount() === 0);
  }
}
```

Với debounce/timer, A chạy ở 400 và xếp B đến 800; với debounce/flush, A chạy ở 0 trong flush, B còn pending tới 400. Throttle gọi A ngay ở 0, lời gọi B lồng nhau vào cửa sổ mới: đường timer giao B ở 400, đường flush giao B ở 0. Trường hợp cuối là phá lệ có tên rõ ràng, không phải throttle đã quên mốc.

Điểm mấu chốt là `takePending`/ticket cũ đã được tháo trước khi gọi A, và throttle cập nhật `lastStarted` trước A. Do callback chỉ xếp B khi nhận A, không có chuỗi gọi vô hạn; giới hạn 30 bước của fixture là lớp bảo vệ thêm. Nếu dọn pending vô điều kiện sau A, ca debounce/flush sẽ mất B và assertion phải thất bại.

### Đáp án Bài 5

| Tác vụ | Lựa chọn và phần phản hồi ngay | Chốt/hủy và điều kiện từ chối |
| --- | --- | --- |
| Lọc danh mục đọc | Giữ input/dòng điều kiện ngay; trailing debounce có thể bỏ truy vấn trung gian; nhãn kết quả gắn snapshot | Nút Áp dụng lấy snapshot mới trực tiếp; Hủy/reset bỏ pending. Không debounce nếu người dùng cần từng bước truy vấn được ghi đầy đủ hoặc thời gian chờ không có phản hồi rõ |
| Xem trước vị trí thanh điều khiển | Giá trị mô hình và giá trị chữ cập nhật ngay; phần dẫn xuất tốn chi phí có thể leading+latest-trailing throttle; hình trang trí có thể cần chính sách khung hình riêng | Kết thúc thao tác phải công bố giá trị cuối theo hợp đồng; hủy chủ sở hữu bỏ lịch. Không bỏ sự kiện nếu đó là dữ liệu mọi điểm của một nét vẽ cần giữ |
| Xác nhận hoàn tất biểu mẫu | Xử lý một hành động rõ ràng ngay, phản hồi kết quả/đang xử lý đúng trạng thái; không debounce việc tiếp nhận lệnh | Chặn trùng theo trạng thái nghiệp vụ nếu cần, không thay bằng timer. Không dùng throttle để cho phép bỏ ngầm một lệnh xác nhận hợp lệ |

Trước khi nói “tốt hơn”, ghi tác vụ, thiết bị/dữ liệu và đường vào, kiểm tra giá trị cuối/nhãn/focus, chi phí callback và trải nghiệm chờ; thử bàn phím và AT theo phạm vi. Trace giảm từ ba lần xuống một lần chỉ xác nhận hợp đồng lựa chọn, chưa đo độ trễ đến hiển thị hay khả năng hoàn thành tác vụ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một lời gọi throttle đơn lẻ không tự tạo trailing trong helper của bài?
2. Debounce có thể chưa chạy khi nhập liên tục hữu hạn nhưng chưa có khoảng yên không? Cần đổi lời hứa nào nếu sản phẩm bắt buộc cập nhật trung gian?
3. Vì sao flush và submit không thể thay thế nhau ở trang vừa mở?
4. Epoch còn hiệu lực có đồng nghĩa snapshot mới nhất toàn trang không? Vì sao sự phân biệt này quan trọng với throttle?
5. Nếu callback trả Promise, cancel/flush của helper quản lý những phần nào và không quản lý phần nào?
6. Vì sao fixture composition và dấu performance.now không đủ để kết luận người dùng nhập tiếng Việt thuận lợi hoặc nhìn thấy kết quả đúng thời điểm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Leading chạy ngay nhưng chưa có lời gọi nào cần giữ. Không pending thì không cần timer trailing; chạy lại cùng snapshot sau wait sẽ thêm việc không có trong hợp đồng.
2. Có. Trailing thuần lùi hạn sau mỗi lời gọi; cần chọn throttle, lệnh áp dụng hoặc thiết kế maxWait riêng nếu yêu cầu cập nhật trung gian. Không đổi tên helper để giả như nó đã có tính chất ấy.
3. Flush chỉ tiêu thụ pending đã tồn tại, còn submit phải đọc giá trị hiện tại kể cả chưa nhập hoặc giá trị được gán bằng chương trình. Vì vậy submit hủy lịch cũ và tạo snapshot mới.
4. Không. Epoch xác định phiên còn quyền, còn sequence xác định thứ tự snapshot trong phiên. Throttle được phép giữ trạng thái trung gian; ép mọi callback phải có sequence mới nhất có thể làm sai chính sách đã chọn.
5. Helper bỏ timer/pending chưa chạy; flush gọi đồng bộ callback được chọn. Nó không chờ, không hủy Promise, không ngăn kết quả async đã bắt đầu công bố; ứng dụng cần cơ chế busy/quyền commit riêng nếu mở rộng theo hướng đó.
6. Fixture chỉ xác nhận handler dưới chuỗi sự kiện đã cung cấp; đồng hồ chỉ đo khoảng trong runtime. IME, focus, paint và AT cần quan sát môi trường thật, ghi rõ phần chưa thử và không suy ra WCAG từ một DOM test.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố đúng biến thể trailing debounce và leading + latest-trailing throttle; không ngầm hứa maxWait.
- [ ] Mỗi chủ sở hữu giữ một instance helper và tối đa một ticket chờ của mỗi nhánh.
- [ ] Chụp text/epoch/sequence trong handler, dùng cùng snapshot cho dữ liệu và nhãn kết quả.
- [ ] Input và phản hồi ngắn không bị debounce; timer không thay input node hoặc gọi focus.
- [ ] Timer handle được so với null; test handle 0 và callback đã mất ticket.
- [ ] Tháo pending trước callback và kiểm tra gọi lại wrapper hữu hạn không mất B.
- [ ] Flush rỗng không sinh lượt mới; submit sạch vẫn xử lý cả hai nhánh.
- [ ] Cancel/reset/compositionstart/pagehide thu hồi lịch và quyền ghi của phiên cũ.
- [ ] Thử composition theo fixture nhưng ghi riêng lượt IME/bàn phím thật còn thiếu.
- [ ] Trace chỉ giữ 12 dòng và dữ liệu tám tiêu đề; không tạo tải lớn để chứng minh giảm số lần gọi.
- [ ] Kiểm tra kết quả cuối, nhãn snapshot và mức ồn status bằng hành trình phù hợp; không suy ra paint/AT từ log.
- [ ] Tách rõ test helper/controller, quan sát trình duyệt và đánh giá khả năng tiếp cận; nguồn liên kết đúng chủ đề.

## 11. Điều cần mang theo

Debounce chọn giá trị sau khoảng yên; throttle giữ những cập nhật trung gian theo hợp đồng nhịp đã chọn. Cả hai đều bỏ một số lời gọi nên chỉ dùng khi điều đó phù hợp với dữ liệu và tác vụ.

Điểm quyết định không nằm ở vài dòng `setTimeout`, mà ở quyền sở hữu timer, snapshot đầu vào, đường hủy/thực thi ngay, trạng thái sau callback và phần phản hồi người dùng nhận trong lúc chờ. Một helper đúng vẫn có thể nằm trong một giao diện khó dùng; hãy kiểm tra cả hai lớp mà không biến mock hoặc trace thành bằng chứng về paint, bàn phím hay công nghệ hỗ trợ.

## Tài liệu tham khảo

- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): cơ chế hẹn/hủy callback và giới hạn lịch chạy; không chuẩn hóa API debounce/throttle của tác giả.
- [WHATWG HTML — Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): phân biệt thực thi task với cơ hội cập nhật hiển thị.
- [W3C High Resolution Time — now()](https://www.w3.org/TR/hr-time-3/#dom-performance-now): đồng hồ tương đối và mô hình thời gian; bản được tra là Working Draft, không phải phép đo paint của lab.
- [W3C UI Events — Composition events](https://www.w3.org/TR/uievents/#events-compositionevents): cơ sở cho việc tách trạng thái nhập tổ hợp và InputEvent.isComposing; tài liệu đang là Working Draft, vẫn cần thử bộ gõ mục tiêu.
- [WHATWG DOM — EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): quản lý listener và quyền sở hữu khi ứng dụng có vòng đời tháo/gắn.
- [WAI — Understanding SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): thiết kế phản hồi trạng thái không lấy focus và phạm vi đánh giá khả năng tiếp cận.
