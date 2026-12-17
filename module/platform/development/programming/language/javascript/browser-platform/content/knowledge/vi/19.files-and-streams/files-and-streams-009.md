# Kết nối luồng bằng pipeThrough, pipeTo và xử lý backpressure

> **Trọng tâm bài học:** Kết nối nguồn, phép biến đổi và đích bằng Web Streams; phân biệt readable mà `pipeThrough()` trả về với Promise hoàn tất của `pipeTo()`. **Nguyên tắc cốt lõi:** Trả về đúng Promise của lần ghi, tôn trọng quyền sở hữu stream và thiết kế đường hủy cho công việc đang chờ; backpressure điều tiết nhu cầu chứ không tự giới hạn mọi bộ nhớ hay hoàn tác kết quả đã commit.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kiểu trả về và điểm hoàn tất của `pipeThrough()`, `pipeTo()` và adapter `done` trong demo.
- Giải thích backpressure qua Promise của `write()`, hàng đợi và `highWaterMark` mà không đồng nhất ngưỡng chunk với giới hạn byte toàn ứng dụng.
- Xác định reader/writer nào sở hữu khóa khi pipe chạy và lựa chọn cách quan sát không tranh chấp khóa.
- Dự đoán lan truyền đóng, lỗi, hủy mặc định và nêu trách nhiệm bổ sung khi chọn một tùy chọn `prevent*`.
- Xây dựng pipeline ngoại tuyến bốn nhãn có cổng xác nhận, giới hạn log và đường dừng giải phóng lần ghi đang chờ.
- Kiểm chứng bất biến về thứ tự kết quả, ranh giới commit và cleanup bằng fixture hữu hạn, đồng thời phân biệt bằng chứng Node/shim với trình duyệt thật.

## 1. Bài toán: đích chưa sẵn sàng thì nguồn nên làm gì?

Trong một ứng dụng JavaScript chạy trong trình duyệt, ta thường nhận dữ liệu, biến đổi dữ liệu rồi mới hiển thị hoặc chuyển đến thành phần khác. Ví dụ, một màn hình học tập nhận lần lượt các nhãn bài học, chuẩn hóa nhãn rồi cập nhật bảng xem trước. Nếu bước cập nhật chưa hoàn tất, việc tiếp tục chuẩn bị mọi nhãn phía trước chỉ làm tăng lượng công việc đang chờ.

Bài này thuộc phạm vi **JAVASCRIPT_BROWSER_PLATFORM**, tập trung vào cách kết nối các Web Streams. Đây là phần điều phối dữ liệu trong ứng dụng trình duyệt, không phải hướng dẫn về Node.js stream kiểu `readable.pipe(writable)`. Hai hệ API có liên hệ nhưng không dùng lẫn tên phương thức hay quy tắc sự kiện.

Ta dùng một nguồn tổng hợp **đúng bốn chuỗi ngắn có sẵn trong bộ nhớ**, một phép biến đổi một-vào-một và một đích chỉ ghi vào mảng kết quả. Người học chủ động xác nhận từng lần ghi bằng nút bấm. Không có yêu cầu mạng, không chọn tệp, không lưu tệp, không cần quyền hệ thống, không có dữ liệu tài khoản.

Các câu hỏi cần giải quyết:

- `pipeThrough()` trả về dữ liệu đã xử lý hay một luồng để tiếp tục đọc?
- `pipeTo()` hoàn tất vào lúc bắt đầu nối hay sau khi đích xử lý xong?
- Một Promise chưa hoàn tất trong `write()` ảnh hưởng thế nào đến phía trên?
- Khi người dùng dừng, ai hủy nguồn, ai dọn công việc đang chờ?
- Tùy chọn `preventClose`, `preventAbort`, `preventCancel` chuyển trách nhiệm gì về cho ứng dụng?

Điều quan trọng nhất là phân biệt **dữ liệu đã được tạo**, **dữ liệu đang chờ**, **dữ liệu đã được đích xác nhận** và **toàn bộ thao tác đã kết thúc**. Bốn khái niệm này không đồng nghĩa.

## 2. Đọc một chuỗi kết nối theo ba vai trò

Một pipeline đơn giản có dạng:

```text
ReadableStream       TransformStream              WritableStream
nguồn nhãn     --->  writable -> readable    --->  đích xem trước
    dữ liệu đi từ trái sang phải
    nhu cầu đọc và backpressure ảnh hưởng ngược về phía nguồn
```

- **Nguồn** cung cấp các chunk. Một chunk là một đơn vị mà ứng dụng lựa chọn, không mặc nhiên là một dòng, một gói mạng hay một số byte cố định.
- **Transform** nhận chunk ở phía `writable` và tạo đầu ra ở phía `readable`.
- **Đích** xử lý chunk. Promise trả về từ `write()` biểu diễn việc xử lý chunk đó theo hợp đồng của đích.

Đối với ví dụ của bài, một chunk là một chuỗi như `" dom "`. Transform tạo `"DOM"`. Đích thêm chuỗi vào mảng khi người học xác nhận. Vì vậy, `written = 1` có nghĩa là một hàng đã được xác nhận trong mảng, không phải đã ghi một byte nào xuống đĩa.

### 2.1. Hai phương thức có hai kiểu kết quả khác nhau

| Phương thức | Nhận gì? | Trả về gì? | Dùng khi nào? |
| --- | --- | --- | --- |
| `source.pipeThrough(pair)` | Một cặp `{ writable, readable }`, thường là `TransformStream` | Chính phía `readable` của cặp | Ghép thêm bước xử lý vào chuỗi |
| `source.pipeTo(destination)` | Một `WritableStream` | Promise của thao tác pipe | Kết thúc chuỗi ở một đích và quan sát kết quả |

Với tùy chọn mặc định, mẫu thường dùng là:

```js
async function showTwoLabels() {
  const rows = [];
  const source = new ReadableStream({
    start(controller) {
      controller.enqueue(" dom ");
      controller.enqueue(" forms ");
      controller.close();
    }
  });
  const transform = new TransformStream({
    transform(chunk, controller) {
      controller.enqueue(chunk.trim().toUpperCase());
    }
  });
  const sink = new WritableStream({
    write(chunk) {
      rows.push(chunk);
    }
  });

  const output = source.pipeThrough(transform);
  // output === transform.readable, không phải Promise hoàn tất.
  await output.pipeTo(sink);
  return rows;
}
// await showTwoLabels() cho ["DOM", "FORMS"].
```

Nguồn trong ví dụ mở đầu chỉ có hai phần tử cố định. Phần minh họa chính ở dưới dùng `pull()` để quan sát nhu cầu đọc, thay vì đưa toàn bộ dữ liệu vào hàng đợi ngay trong `start()`.

Không viết `await source.pipeThrough(transform)` rồi coi đó là bằng chứng transform đã xử lý xong. `await` một đối tượng không phải Promise không biến đối tượng ấy thành báo cáo hoàn tất. Hãy kết thúc ở một consumer, thông thường là `await ...pipeTo(sink)`.

Hợp đồng trả về của hai phương thức và hành vi khóa khi piping được định nghĩa tại [WHATWG Streams, ReadableStream methods](https://streams.spec.whatwg.org/#rs-pipe-through).

### 2.2. Kết nối không sao chép lại nguồn

Một luồng đã được đọc một phần không trở thành nguồn mới chỉ vì gắn thêm transform. Sau khi đã tiêu thụ xong, việc bỏ khóa cũng không khôi phục dữ liệu. Muốn chạy lại bộ dữ liệu mẫu, hãy tạo **bộ stream mới** từ bốn chuỗi đầu vào cố định.

`locked === false` chỉ cho biết không có reader hoặc writer đang giữ khóa tương ứng. Nó không chứng minh stream còn dữ liệu, chưa lỗi, có thể phát lại hay có thể dùng lại sau khi đã đóng.

### Sơ đồ hai chiều: dữ liệu và nhu cầu

```mermaid
flowchart LR
  A["Run mới và bốn nhãn cố định"] --> B["Nguồn cấp một chunk theo nhu cầu"]
  B --> C["Transform chuẩn hóa nhãn"]
  C --> D{"Nhãn hợp lệ?"}
  D -->|Có| E["Đích trả Promise đang chờ"]
  E --> F["Người học xác nhận nhãn hiện tại"]
  F --> G["Commit vào mảng kết quả"]
  G --> H["Các lần ghi và đóng đích hoàn tất"]
  H --> I["Promise pipe cuối fulfill"]
  D -->|Không| J["Transform lỗi và pipe reject"]
  K["Ý định dừng của run"] --> L["Signal giải phóng cổng đang chờ"]
  L --> M["Pipe shutdown và adapter báo đã dừng"]
  E -.-> B
```

Mũi tên nét đứt biểu diễn ảnh hưởng của nhu cầu phía nhận về phía nguồn, không phải một chunk đi ngược. Nhánh xác nhận lặp lại với từng nhãn trong chương trình; sơ đồ chỉ nhóm các bước theo trách nhiệm, không ấn định thứ tự microtask, số chunk đọc trước hay thời điểm cleanup của mọi cạnh. Nút hoàn tất chỉ áp dụng cho đường thành công sau tất cả lần ghi, không phải ngay sau một lần commit.

## 3. Backpressure: tín hiệu điều tiết, không phải nút giảm tốc

**Backpressure** xuất hiện khi phía nhận chưa sẵn sàng nhận thêm theo chiến lược hàng đợi. Các bước kết nối sẽ điều tiết việc đọc từ phía trên. Nó khác với việc cố tình thêm `setTimeout()` vào mọi vòng lặp. Độ trễ nhân tạo có thể tạo cảm giác chậm, nhưng không tự thiết lập một hợp đồng về công việc đang chờ.

Trong ví dụ này, Promise của `write("DOM")` chỉ hoàn tất khi người học bấm **Xác nhận một lần ghi**. Khi chưa bấm, đó là một công việc ghi đang diễn ra. Pipeline có thể có một lượng chuẩn bị trước ở các hàng đợi khác; không nên suy ra rằng mọi hoạt động ở nguồn phải dừng ngay ở cùng một dòng log.

### 3.1. Đếm riêng từng thứ

| Chỉ số mẫu | Ý nghĩa | Không chứng minh điều gì? |
| --- | --- | --- |
| `pulled` | Số nhãn nguồn đã đưa ra | Chưa chứng minh đích đã nhận xong |
| `transformed` | Số nhãn đã được chuẩn hóa thành công | Chưa chứng minh kết quả đã được xác nhận |
| `waiting` | Nhãn đang đợi xác nhận tại đích, hoặc `null` | Không phải toàn bộ hàng đợi nội bộ |
| `written` | Số nhãn đã thêm vào kết quả | Chưa chứng minh pipeline đã đóng |
| `status` | Trạng thái do ứng dụng quản lý | Không thay thế các trạng thái nội bộ của Web Streams |

Ví dụ, `pulled = 3`, `transformed = 2`, `written = 0` có thể hoàn toàn hợp lý: một nhãn đang ghi, một nhãn đã đi qua phép biến đổi hoặc đang được chuẩn bị, và chưa nhãn nào được xác nhận. Không dùng bảng này để dự đoán thứ tự microtask chung cho mọi trình duyệt.

### 3.2. High-water mark là ngưỡng hàng đợi

Với chiến lược đếm chunk, mỗi chunk có kích thước logic bằng một. Khi tổng kích thước hàng đợi đến ngưỡng `highWaterMark`, tín hiệu nhu cầu thay đổi. Đối với default controller, `desiredSize` liên hệ ngưỡng này với tổng kích thước đang xếp hàng. Trạng thái đóng hoặc lỗi cần được xem riêng, không diễn giải mọi giá trị như số ô trống của một mảng JavaScript.

Trong minh họa, ta chọn:

| Vị trí | `highWaterMark` | Ý định thiết kế |
| --- | --- | --- |
| Nguồn | `0` | Không chủ động tích trữ nhãn khi chưa có nhu cầu đọc |
| Phía writable của transform | `1` | Cho phép một đơn vị đệm nhỏ theo chiến lược đếm |
| Phía readable của transform | `0` | Không tạo một kho đầu ra chỉ để làm đầy trước |
| Đích | `1` | Dùng một ngưỡng nhỏ để quan sát công việc ghi chưa hoàn tất |

Đây là lựa chọn cho fixture hữu hạn của bài, không phải công thức tối ưu cho mọi ứng dụng. Đặc biệt, không lấy `0` ở nguồn rồi áp dụng máy móc cho đích: một writable có ngưỡng bằng không có thể làm `pipeTo()` không có tín hiệu cho phép đọc tiếp để ghi.

### 3.3. Vì sao không được gọi đây là giới hạn bộ nhớ tuyệt đối?

Ngay trong một pipeline ngắn, dữ liệu có thể nằm ở:

1. Hàng đợi của nguồn.
2. Một thao tác đọc hoặc ghi đang diễn ra.
3. Hai phía hàng đợi của transform.
4. Biến cục bộ hoặc trạng thái tích lũy do transform giữ.
5. Mảng kết quả và log do ứng dụng giữ.
6. Bản sao trong giao diện hoặc lớp tài nguyên khác.

Một chuỗi rất dài vẫn là một chunk theo chiến lược đếm. Một transform cũng có thể tạo nhiều đầu ra từ một đầu vào. Vì vậy, đặt `highWaterMark: 1` không có nghĩa toàn ứng dụng chỉ giữ một chuỗi, càng không có nghĩa toàn bộ tab chỉ dùng một lượng byte cố định.

Fixture của bài có giới hạn riêng cho **số phần tử, độ dài chuỗi, số hàng kết quả và số sự kiện log**. Các giới hạn ấy làm bài tập nhỏ và dễ kiểm tra; backpressure giúp điều phối, không thay thế các giới hạn nghiệp vụ. Mô hình chuỗi pipe và chiến lược hàng đợi được trình bày tại [WHATWG Streams, pipe chains](https://streams.spec.whatwg.org/#pipe-chains) và [queuing strategies](https://streams.spec.whatwg.org/#queuing-strategies).

## 4. Quyền sở hữu: khi nối stream, ai được thao tác?

Trong lúc pipe, stream liên quan bị khóa bởi reader hoặc writer mà thao tác pipe sử dụng. Không đồng thời gọi `source.getReader()` để xem thử dữ liệu hoặc `sink.getWriter()` để ghi chen một hàng. Cách quan sát trong bài là ghi số liệu ở chính các callback của nguồn, transform và đích.

Với một chuỗi có một transform:

```text
source ---- pipe thứ nhất ----> transform.writable
transform.readable ---- pipe cuối ----> sink
```

`pipeThrough()` thiết lập pipe thứ nhất và trả về `transform.readable`. `pipeTo()` cuối cùng quan sát đoạn đi từ đầu ra transform đến đích. Với `TransformStream` thông thường và tùy chọn mặc định, lỗi được truyền qua chuỗi. Tuy nhiên, không biến Promise cuối thành lời hứa rằng **mọi tài nguyên phụ do ứng dụng tự tạo** cũng đã dọn xong.

Nếu dùng một cặp `{ writable, readable }` tùy biến mà hai phía không truyền lỗi cho nhau, hoặc chủ động chặn lan truyền bằng `prevent*`, ứng dụng phải theo dõi thêm các công việc đó. Khi thực sự cần Promise riêng cho từng đoạn pipe, có thể sử dụng `pipeTo()` tường minh ở từng đoạn và quan sát cả hai. Phần 9 có ví dụ.

Đừng tháo khóa từ bên ngoài một thao tác pipe đang chạy. Cũng đừng dùng tình trạng khóa làm trạng thái nút bấm duy nhất: UI cần biết run nào đang là run hiện tại và run đó đang chạy, đã hoàn tất, thất bại hay đã dừng.

## 5. Đóng, lỗi, hủy: những đường đi cần phân biệt

Trong đường thành công, nguồn hết dữ liệu, các lần ghi hoàn tất rồi đích đóng. `close()` thể hiện kết thúc bình thường. Ngược lại, `cancel()` thuộc phía đọc và `abort()` thuộc phía ghi, thường gắn với việc không tiếp tục sử dụng tài nguyên.

### 5.1. Bảng lan truyền mặc định

| Sự kiện bắt đầu | Hành vi mặc định của pipe liên quan | Kết quả cần quan sát |
| --- | --- | --- |
| Nguồn đóng bình thường | Đóng đích sau công việc ghi cần thiết | Promise pipe fulfill nếu không có lỗi khi đóng |
| Nguồn lỗi | Abort đích nếu đích còn ở trạng thái phù hợp | Promise pipe reject |
| Đích lỗi | Cancel nguồn nếu nguồn còn ở trạng thái phù hợp | Promise pipe reject |
| `signal` bị abort | Yêu cầu dừng pipe, với cancel/abort theo tùy chọn | Promise pipe reject |
| Cleanup như `abort()` hoặc `cancel()` lại lỗi | Lỗi cleanup có thể ảnh hưởng lý do reject | Không mặc định mọi lỗi luôn giữ nguyên lý do đầu tiên |

Đây là bảng định hướng cho từng cạnh pipe. Callback `abort()` của một underlying sink **không nhất thiết chạy** nếu chính `write()` đã reject và writable đã lỗi. Tương tự, nguồn đã đóng hoặc đã lỗi không cần được diễn giải như nguồn còn sống bắt buộc phải gọi callback `cancel()` một lần nữa.

Các quy tắc này và các tùy chọn liên quan được quy định tại [WHATWG Streams, pipeTo](https://streams.spec.whatwg.org/#rs-pipe-to).

### 5.2. Ba tùy chọn `prevent*` không có nghĩa là bỏ qua lỗi

| Tùy chọn đặt `true` | Chặn hành động nào trên cạnh pipe đó? | Trách nhiệm ứng dụng phải nhận |
| --- | --- | --- |
| `preventClose` | Không tự đóng đích khi nguồn đóng | Quyết định khi nào đóng đích, không bỏ quên đích còn mở |
| `preventAbort` | Không tự abort đích khi nguồn lỗi hoặc signal yêu cầu dừng theo đường tương ứng | Quản lý đích còn lại và quan sát lỗi pipe |
| `preventCancel` | Không tự cancel nguồn khi đích lỗi hoặc signal yêu cầu dừng theo đường tương ứng | Tiếp tục tiêu thụ hoặc tự cancel nguồn theo quyền sở hữu |

Những tùy chọn này tác động đến một liên kết cụ thể, không phải công tắc toàn cục cho mọi stream trong ứng dụng. Đặt `preventClose: true` lên đoạn vào transform có thể giữ writable của transform mở; khi đó đầu ra có thể chưa kết thúc và pipe cuối chưa settle. Đừng thêm cả ba tùy chọn chỉ để làm biến mất lỗi hiển thị.

### 5.3. Abort không tự giải quyết một Promise tùy ý

Nếu underlying sink trả về một Promise do ứng dụng tự giữ, stream không thể tự biết cách hoàn tất công việc đó. Đường shutdown của pipe có thể phải đợi lần ghi đang diễn ra. Nếu lần ghi chỉ đợi người dùng bấm nút mà nút đã bị vô hiệu hóa, thao tác dừng có thể mắc kẹt.

Cách xử lý trong demo:

- Cùng một `AbortController` thể hiện ý định dừng của run.
- Cạnh vào transform nhận `signal` của controller; pipe cuối dùng lan truyền mặc định của TransformStream.
- Cổng chờ tại đích cũng lắng nghe **chính signal của run** và reject khi dừng.
- Listener của cổng được tháo khi cổng settle.
- Mỗi run có stream, controller, mảng kết quả và Promise riêng.

Đây là hợp đồng dừng của sink tự viết, không phải một tính năng tự động của mọi tác vụ bất đồng bộ. Bấm dừng cũng không hoàn tác những hàng đã được xác nhận trước đó. Mô hình signal và lý do hủy nằm trong [WHATWG DOM, aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

## 6. Ví dụ hoàn chỉnh: xác nhận từng lần ghi

Lưu đoạn HTML dưới đây thành một trang thử riêng hoặc dùng trong môi trường chạy HTML mà bạn quản lý. Trang không tải thư viện ngoài. Hai thẻ script được tách để có thể kiểm tra lõi độc lập với DOM.

- **Bắt đầu** tạo một run mới gồm đúng bốn nhãn.
- **Xác nhận một lần ghi** chỉ xác nhận nhãn đang chờ, không xác nhận trước cho nhãn tương lai.
- **Dừng** làm run kết thúc theo đường hủy.
- Chế độ **Nhãn thứ hai rỗng** tạo lỗi dữ liệu có kiểm soát ở transform.
- Trong khi đang chạy, không thể bắt đầu thêm run bằng các nút của trang.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Pipe và backpressure: bốn nhãn ngoại tuyến</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 54rem;
      margin: 2rem auto; padding: 0 1rem; }
    button, select { font: inherit; margin: .25rem; }
    button:focus-visible, select:focus-visible {
      outline: 3px solid #1859a9; outline-offset: 3px;
    }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f1f4f8; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Pipe và backpressure</h1>
  <p>Nguồn chỉ có bốn nhãn trong bộ nhớ. Không đọc hay ghi tệp.</p>
  <label for="mode">Bộ dữ liệu:</label>
  <select id="mode">
    <option value="ok">Bốn nhãn hợp lệ</option>
    <option value="invalid">Nhãn thứ hai rỗng</option>
  </select>
  <div>
    <button id="start" type="button">Bắt đầu</button>
    <button id="step" type="button" disabled>Xác nhận một lần ghi</button>
    <button id="stop" type="button" disabled>Dừng</button>
  </div>
  <p id="status" role="status">Chưa chạy.</p>
  <h2>Kết quả đã xác nhận</h2>
  <ol id="rows"></ol>
  <h2>Số liệu và sự kiện</h2>
  <pre id="trace"></pre>

  <script id="stream-core">
  "use strict";
  const StreamLesson = (() => {
    const LIMIT = Object.freeze({ count: 4, width: 32, events: 60 });

    function createRun({ mode = "ok", onChange = () => {} } = {}) {
      if (mode !== "ok" && mode !== "invalid") {
        throw new TypeError("Chế độ không hợp lệ");
      }
      const input = [" dom ", " events ", " forms ", " streams "];
      if (mode === "invalid") input[1] = "   ";
      if (input.length !== LIMIT.count || input.some(
        value => typeof value !== "string" || value.length > LIMIT.width
      )) throw new RangeError("Fixture vượt hợp đồng nhỏ của bài");

      const controller = new AbortController();
      const rows = [];
      const events = [];
      const state = {
        status: "running", pulled: 0, transformed: 0,
        closed: false, sourceCancelled: false, observerErrors: 0
      };
      let waiting = null;
      let source;
      let transform;
      let sink;

      function snapshot() {
        return {
          ...state,
          written: rows.length,
          waiting: waiting ? waiting.value : null,
          rows: rows.slice(),
          events: events.slice(),
          locked: {
            source: source ? source.locked : false,
            transformIn: transform ? transform.writable.locked : false,
            transformOut: transform ? transform.readable.locked : false,
            sink: sink ? sink.locked : false
          }
        };
      }

      function notify() {
        // Observer giao diện không phải thao tác ghi của pipeline.
        try { onChange(snapshot()); }
        catch { state.observerErrors += 1; }
      }

      function record(message) {
        if (events.length < LIMIT.events) events.push(message);
        notify();
      }

      source = new ReadableStream({
        pull(streamController) {
          if (state.pulled === input.length) {
            streamController.close();
            record("source:close");
            return;
          }
          const index = state.pulled;
          state.pulled += 1;
          streamController.enqueue(input[index]);
          record("source:emit:" + (index + 1));
        },
        cancel() {
          state.sourceCancelled = true;
          record("source:cancel");
        }
      }, { highWaterMark: 0 });

      transform = new TransformStream({
        transform(chunk, streamController) {
          const value = chunk.trim().toUpperCase();
          if (value.length === 0) {
            throw new TypeError("Nhãn không được rỗng");
          }
          state.transformed += 1;
          streamController.enqueue(value);
          record("transform:" + value);
        }
      }, { highWaterMark: 1 }, { highWaterMark: 0 });

      sink = new WritableStream({
        write(value) {
          if (waiting !== null || rows.length >= LIMIT.count) {
            throw new Error("Vi phạm hợp đồng của đích mẫu");
          }
          return new Promise((resolve, reject) => {
            const entry = { value, finish: null };
            let settled = false;
            const onAbort = () => finish(false, controller.signal.reason);
            const finish = (accepted, reason) => {
              if (settled) return;
              settled = true;
              controller.signal.removeEventListener("abort", onAbort);
              if (waiting === entry) waiting = null;
              if (accepted) {
                rows.push(value);
                resolve();
                record("sink:commit:" + value);
              } else {
                reject(reason);
                record("sink:discard-pending");
              }
            };
            entry.finish = finish;
            waiting = entry;
            controller.signal.addEventListener("abort", onAbort, { once: true });
            record("sink:wait:" + value);
            // Bao phủ cả trường hợp signal đã abort trước khi listener được gắn.
            if (controller.signal.aborted) onAbort();
          });
        },
        close() {
          state.closed = true;
          record("sink:close");
        },
        abort() {
          // Không giả định callback này chạy nếu write() đã tự reject.
          record("sink:abort");
        }
      }, { highWaterMark: 1 });

      const terminal = source.pipeThrough(transform, {
        signal: controller.signal
      }).pipeTo(sink);
      // Quan sát reject ngay, không để lại một Promise pipe bị bỏ quên.
      // done là kết quả của adapter ứng dụng; terminal vẫn là Promise pipe.
      const done = terminal.then(
        () => {
          state.status = "completed";
          record("run:completed");
          return { ok: true, rows: rows.slice() };
        },
        reason => {
          state.status = controller.signal.aborted ? "cancelled" : "failed";
          record("run:" + state.status);
          return { ok: false, reason, rows: rows.slice() };
        }
      );

      return Object.freeze({
        snapshot,
        done,
        step() {
          if (state.status !== "running" || !waiting || controller.signal.aborted) {
            return false;
          }
          waiting.finish(true);
          return true;
        },
        stop() {
          if (state.status !== "running" || controller.signal.aborted) return false;
          controller.abort(new DOMException("Dừng mô phỏng", "AbortError"));
          return true;
        }
      });
    }

    return Object.freeze({ createRun });
  })();
  </script>

  <script id="stream-ui">
  "use strict";
  const ui = {
    mode: document.querySelector("#mode"),
    start: document.querySelector("#start"),
    step: document.querySelector("#step"),
    stop: document.querySelector("#stop"),
    status: document.querySelector("#status"),
    rows: document.querySelector("#rows"),
    trace: document.querySelector("#trace")
  };
  let current = null;
  const supported = ["ReadableStream", "TransformStream", "WritableStream",
    "AbortController", "DOMException"].every(name => typeof globalThis[name] === "function");

  function render(run) {
    if (current !== run) return;
    const view = run.snapshot();
    const busy = view.status === "running";
    ui.start.disabled = busy;
    ui.mode.disabled = busy;
    ui.step.disabled = !busy || view.waiting === null;
    ui.stop.disabled = !busy;
    ui.status.textContent = {
      running: "Đang chạy, đã xác nhận " + view.written + "/4 nhãn.",
      completed: "Hoàn tất: đích đã đóng.",
      cancelled: "Đã dừng. Giữ lại những hàng đã xác nhận.",
      failed: "Thất bại: nhãn rỗng không đi qua bước chuẩn hóa."
    }[view.status];
    const items = view.rows.map(value => {
      const item = document.createElement("li");
      item.textContent = value;
      return item;
    });
    ui.rows.replaceChildren(...items);
    ui.trace.textContent = JSON.stringify({
      status: view.status, pulled: view.pulled,
      transformed: view.transformed, written: view.written,
      waiting: view.waiting, closed: view.closed,
      sourceCancelled: view.sourceCancelled,
      observerErrors: view.observerErrors, locked: view.locked
    }, null, 2) + "\n\n" + view.events.join("\n");
  }

  ui.start.addEventListener("click", () => {
    if (!supported || (current && current.snapshot().status === "running")) return;
    let run;
    run = StreamLesson.createRun({
      mode: ui.mode.value,
      onChange() { if (run) render(run); }
    });
    current = run;
    render(run);
    void run.done.then(() => render(run));
  });
  ui.step.addEventListener("click", () => { if (current) current.step(); });
  ui.stop.addEventListener("click", () => { if (current) current.stop(); });
  if (!supported) {
    ui.start.disabled = true;
    ui.mode.disabled = true;
    ui.status.textContent = "Môi trường này thiếu API cần cho minh họa.";
  }
  </script>
</body>
</html>
```

### Dữ kiện nghiệm thu và quyết định thiết kế

**Kịch bản đầu-cuối:** Trang xem trước nhãn bài học nhận `[" dom ", " events ", " forms ", " streams "]`. Người học bắt đầu một run rồi xác nhận từng nhãn đang chờ. Sản phẩm đầu ra là danh sách `["DOM", "EVENTS", "FORMS", "STREAMS"]`, `written = 4`, `closed = true`, trạng thái `completed` và không còn cổng chờ. Đoạn HTML trên chứa cả lõi lẫn nối UI, không phụ thuộc dịch vụ ngoài.

| Tình huống cụ thể | Đầu ra được chấp nhận | Điều không được báo |
| --- | --- | --- |
| Bốn nhãn hợp lệ, xác nhận cả bốn | Bốn hàng đúng thứ tự; đích đóng bình thường | Không báo hoàn tất chỉ vì nguồn đã phát hết |
| Đã commit `DOM`, nhãn tiếp theo đang chờ rồi dừng | Giữ `["DOM"]`; `waiting = null`, `closed = false`, `cancelled` | Không hứa rollback hàng đã commit |
| Chế độ nhãn thứ hai rỗng | `failed`, `TypeError`, không có hàng rỗng; chỉ có thể giữ hàng hợp lệ đã commit trước lỗi | Không cam kết luôn giữ `DOM`, vì phát hiện lỗi và xác nhận có thể xen kẽ khác nhau |
| Nhấn xác nhận trước khi có cổng | `step()` trả `false`, chưa thêm hàng | Không tích lượt xác nhận cho tương lai |

Bốn lựa chọn thiết kế cần giải thích, thay vì chỉ sao chép mã:

1. **Tách run khỏi UI:** Mỗi lần bắt đầu có stream, controller và mảng riêng; kiểm tra `current !== run` chặn callback cũ sửa giao diện mới. Đây là chống cập nhật nhầm, không thay cho việc dừng run cũ.
2. **Promise ghi là cổng commit:** Chỉ `finish(true)` thêm hàng rồi resolve; nhánh dừng reject và không thêm nhãn đang chờ. Nhờ vậy bảng kết quả thể hiện công việc đã xác nhận chứ không phải dữ liệu mới được transform.
3. **Cùng signal cho cạnh vào transform và cổng chờ:** Sink không chờ callback `abort()` của chính nó mới giải phóng Promise đang ghi. Cạnh cuối quan sát lan truyền mặc định; listener của cổng được tháo khi settle. Kiểm thử thêm checkpoint nhả khóa, thay vì coi Promise cuối là phép join mọi cạnh.
4. **Giới hạn nghiệp vụ tách khỏi backpressure:** Bốn nhãn, chiều rộng chuỗi và log tối đa được quy định riêng. Ngưỡng hàng đợi nhỏ giúp quan sát nhu cầu; nó không chứng minh mức byte bộ nhớ hay thời gian phản hồi của trình duyệt.

### 6.1. Vì sao source dùng `pull()` và chỉ đưa ra một nhãn?

Callback `pull()` thể hiện nhu cầu của hệ thống đọc. Mỗi lượt trong fixture chỉ enqueue một nhãn hoặc báo hết dữ liệu. Không có vòng lặp tự đẩy toàn bộ bốn nhãn trong một lượt, không có bộ phát chạy bằng timer ngoài hợp đồng stream.

Bộ đếm `pulled` tăng khi nguồn thực sự enqueue. Khi đã enqueue đủ bốn nhãn, lượt yêu cầu tiếp theo đóng nguồn. Ta không gọi `cancel()` để báo hết bình thường. Chính sự khác nhau giữa hết dữ liệu và bỏ dữ liệu giúp log có ý nghĩa.

### 6.2. Vì sao Promise của `write()` phải được trả về?

`write(value)` trả lại Promise do cổng xác nhận điều khiển. Đó là cách thông báo rằng đích chưa xử lý xong nhãn này. Nếu tạo Promise bên trong mà không trả về nó, callback `write()` sẽ kết thúc với `undefined`; stream không còn chờ công việc của cổng theo cách ta dự định.

Không sửa thành `async write(value) { void waitForClick(); }`. Hàm `async` ấy chỉ hoàn tất sau phần thân của chính nó, còn lời gọi đã bị `void` vẫn là công việc bị tách ra. Từ khóa `async` không tự theo dõi mọi Promise được tạo bên trong hàm.

### 6.3. Vì sao `done` không reject trong demo?

`terminal` là Promise thật do `pipeTo()` trả về. Demo gắn cả nhánh thành công và thất bại ngay lập tức rồi tạo adapter `done`. Adapter trả `{ ok: true }` hoặc `{ ok: false, reason }` để tầng giao diện có một hợp đồng kết quả thống nhất.

Adapter phân loại `cancelled` theo ý định dừng đã ghi trên controller của run. Nếu thao tác dừng và lỗi khác xảy ra gần nhau, nhãn UI này không phải bằng chứng xác định lỗi nào phát sinh đầu tiên; vẫn phải giữ `reason` thật để chẩn đoán.

Vì vậy, `await run.done` **không đồng nghĩa thành công**. Phải kiểm tra `result.ok`. Không đem đặc tính của adapter này gán cho `pipeTo()` nói chung: một Promise `pipeTo()` thất bại vẫn reject.

`onChange` chỉ phục vụ quan sát UI. Lỗi trong observer tăng `observerErrors`, không biến thành lỗi dữ liệu. Đây là quyết định riêng của demo để tránh callback hiển thị làm thay đổi bài tập stream. Khi xây ứng dụng thật, vẫn cần kênh báo lỗi giao diện thích hợp; không dùng cách đếm lỗi này để che lỗi phần mềm.

### 6.4. Vì sao không lắng nghe riêng `sinkController.signal` để giải phóng cổng?

Trong ví dụ này, ý định dừng thuộc về run. Cổng chờ phải phản ứng ngay với ý định đó, thay vì đợi đến lúc một đường shutdown của pipe gọi abort lên writable. Nếu pipe đang đợi lần ghi settle trước khi thực hiện hành động tiếp theo, hai bên có thể chờ nhau.

Vì vậy, cổng nghe signal của **run**, độc lập với trạng thái callback `abort()` của sink. Cả việc không còn chờ cổng, việc pipe dừng và việc callback cleanup của tài nguyên được gọi là các sự kiện liên quan nhưng khác nhau.

Trong demo, signal được truyền vào cạnh vào transform, còn cổng ở sink cũng nghe trực tiếp signal đó. Pipe cuối không đăng ký riêng signal đó; nó quan sát đóng/lỗi theo lan truyền mặc định của TransformStream và lần ghi. Đây là lựa chọn điều phối cụ thể cho run hữu hạn này, không phải yêu cầu tiêu chuẩn rằng mọi pipeline chỉ được gắn signal một chỗ. Kiểm thử hồi quy kiểm tra các khóa được nhả ở checkpoint cleanup của fixture; không ép callback `source.cancel()` phải chạy nếu nguồn đã chuyển trạng thái. Promise cuối vẫn không phải phép join mọi cạnh; nếu ứng dụng cần Promise chứng nhận toàn bộ cleanup, dùng hai `pipeTo()` tường minh rồi quan sát cả hai như phần 9.

### 6.5. Vì sao kết quả cũ không bị xóa khi dừng?

Mảng `rows` chỉ nhận thêm giá trị trong nhánh `finish(true)`. Nhãn đang chờ chưa được xác nhận sẽ bị bỏ khi dừng. Những nhãn trước đã commit vẫn ở đó. Không có cơ chế transaction hay rollback trong pipeline này.

UI hiển thị thông điệp giữ kết quả đã xác nhận. Khi bắt đầu run mới, chương trình tạo mảng kết quả mới. Đây là thay một lần mô phỏng bằng lần khác, không phải phục hồi một stream đã bị hủy.

## 7. Chạy tay và giải thích kết quả

### 7.1. Đường thành công

1. Chọn **Bốn nhãn hợp lệ**, bấm **Bắt đầu**.
2. Chờ nút xác nhận bật. Trạng thái đang chạy và `written` vẫn bằng không.
3. Xem `waiting`. Khi nhãn đầu tiên là `DOM`, bấm xác nhận một lần.
4. Chờ nút bật lại rồi tiếp tục, tổng cộng bốn lần xác nhận.
5. Kết quả cuối là `DOM`, `EVENTS`, `FORMS`, `STREAMS`, đúng thứ tự.
6. `status` thành `completed`, `closed` là `true`, nút bắt đầu bật lại.

Không bấm bốn lần thật nhanh rồi yêu cầu nó phải ghi đủ bốn hàng. Khi `step()` chạy mà chưa có nhãn đang chờ, hàm trả `false` và không tích một phiếu xác nhận cho tương lai. Đây là thiết kế để mỗi lần bấm có đối tượng rõ ràng.

Dòng `source:close` có thể xuất hiện trước `sink:close`, vì nguồn có thể hết đầu vào trong khi đích còn xử lý các phần tử đã đi vào chuỗi. Chỉ số `written` và sự kiện đóng đích mới nói về phía kết quả.

### 7.2. Quan sát backpressure mà không đoán lịch chạy

Sau khi nhãn đầu chờ ở đích, chưa xác nhận ngay. Quan sát rằng `written` không đổi và chỉ có một `waiting`. Một số phần tử có thể đã được nguồn đưa ra trước. Ghi lại snapshot sau khi chuỗi tạm ổn định, rồi tiếp tục chờ mà không thao tác.

Điều cần tìm là **không xuất hiện các lần commit tự phát**, và tiến trình sản xuất không tiếp tục một cách độc lập với nhu cầu. Với fixture hữu hạn, lượng dữ liệu luôn nhỏ dù thứ tự log khác nhau. Không dùng demo để kết luận con số chính xác về số chunk được đọc trước của mọi runtime.

Cũng không thể dùng việc “chỉ có bốn nhãn nên chương trình không hết bộ nhớ” làm bằng chứng rằng một pipeline khác có giới hạn bộ nhớ. Các thuộc tính cần kiểm tra trong ứng dụng thật bao gồm hợp đồng kích thước chunk, các buffer riêng và khả năng dừng của nguồn thực tế.

### 7.3. Dừng khi nhãn đầu chưa được xác nhận

1. Bắt đầu một run hợp lệ.
2. Đợi nhãn đầu đang chờ.
3. Bấm **Dừng**, không bấm xác nhận.
4. Nhãn đang chờ bị bỏ, `written` vẫn bằng không.
5. `done` cho `ok: false`; `status` là `cancelled`.
6. Bấm dừng lần nữa không tạo lần hủy mới có ý nghĩa.

Ta chủ động dừng bằng `DOMException` mang tên `AbortError`. Đây là lý do do ứng dụng tạo, không phải quy tắc rằng mọi lỗi pipe luôn là `AbortError`. Nếu gọi `abort(reason)` với lý do khác, lý do dừng cũng có thể khác.

Khi có nhiều cạnh pipe, việc nhả khóa phía trên có thể diễn ra qua các bước cleanup tiếp theo. Snapshot ngay tại callback đổi trạng thái không phải một phép join mọi cạnh. Fixture không nắm tệp hay kết nối thật cần dọn ngoài những phần đã nêu.

### 7.4. Dừng sau một lần ghi

Xác nhận `DOM`, đợi nhãn tiếp theo rồi dừng. Kết quả giữ lại `DOM`; nhãn đang đợi không được thêm. Bài thử này kiểm tra ranh giới commit tốt hơn việc chỉ kiểm tra trạng thái cuối.

Nếu ứng dụng của bạn cần “hoặc tất cả hoặc không có gì”, phải thiết kế một vùng staging hữu hạn và quy tắc commit riêng. Đừng ghi “đã rollback” chỉ vì `pipeTo()` reject.

### 7.5. Dữ liệu không hợp lệ

Chọn **Nhãn thứ hai rỗng**. Xác nhận nhãn đầu nếu nó đang chờ. Khi nhãn rỗng được xử lý, transform ném `TypeError`; run chuyển sang `failed`, không thành `completed`. Kết quả có thể giữ hàng hợp lệ đã xác nhận, nhưng không bao giờ có hàng rỗng.

Thời điểm transform phát hiện lỗi có thể phụ thuộc vào lượng chuẩn bị trước. Vì vậy, không viết kiểm thử bắt buộc lỗi phải chờ đến lần bấm thứ hai. Hãy kiểm tra bất biến: lỗi được báo, nhãn rỗng không được commit, không tiếp tục chạy mãi, và không hiển thị thông điệp thành công.

## 8. Kiểm thử lõi với dữ liệu hữu hạn

Đoạn dưới dùng `StreamLesson` từ script `stream-core`. Có thể chạy sau khi trang đã định nghĩa script đó trong một môi trường kiểm thử có Web Streams. Để chạy ở Node có Web Streams toàn cục, lấy **nguyên nội dung script lõi** ở trên làm phần đầu, rồi thêm đoạn kiểm thử này trong cùng phạm vi JavaScript. Không cần tải HTML, không cần DOM và không cần mạng cho các ca lõi.

Hàm `until()` chỉ cho phép tối đa 200 lượt nhường microtask. Đây là hàng rào để bài thử không chờ vô hạn trong fixture đồng bộ này, **không phải** một đảm bảo tiêu chuẩn về lịch xử lý của trình duyệt hoặc phép đo hiệu năng. Khi mở rộng sang I/O thật, phải thay bằng tín hiệu hoàn tất của tài nguyên và watchdog kiểm thử phù hợp.

```js
async function testStreamLesson() {
  let assertions = 0;
  const assert = (condition, label) => {
    assertions += 1;
    if (!condition) throw new Error("FAIL: " + label);
  };
  const equal = (actual, expected, label) => {
    assert(JSON.stringify(actual) === JSON.stringify(expected), label);
  };
  const until = async predicate => {
    for (let turn = 0; turn < 200; turn += 1) {
      if (predicate()) return;
      await Promise.resolve();
    }
    throw new Error("Fixture không đạt checkpoint trong giới hạn thử");
  };
  const reachEnd = async run => {
    await until(() => run.snapshot().status !== "running");
    return run.done;
  };
  const drive = async run => {
    // Có đúng bốn đầu vào; không cần bộ lái vô hạn.
    for (let turn = 0; turn < 5; turn += 1) {
      await until(() => run.snapshot().waiting !== null ||
        run.snapshot().status !== "running");
      if (run.snapshot().status !== "running") break;
      assert(run.step(), "xác nhận cổng đang chờ");
    }
    return reachEnd(run);
  };

  const normal = StreamLesson.createRun();
  assert(normal.step() === false, "không tích trước một lần xác nhận");
  await until(() => normal.snapshot().waiting !== null);
  const paused = normal.snapshot();
  assert(paused.locked.source, "nguồn đang bị pipe giữ khóa");
  assert(paused.locked.sink, "đích đang bị pipe giữ khóa");
  equal(paused.rows, [], "chưa xác nhận thì chưa commit");
  for (let turn = 0; turn < 80; turn += 1) await Promise.resolve();
  const stillPaused = normal.snapshot();
  assert(stillPaused.written === 0, "đích không tự commit");
  assert(stillPaused.waiting === "DOM", "chỉ một nhãn chờ tại đích");
  assert(stillPaused.pulled <= 4, "không vượt số phần tử fixture");
  assert(stillPaused.transformed <= 4, "không biến đổi quá fixture");
  const normalResult = await drive(normal);
  assert(normalResult.ok, "đường thành công");
  equal(normalResult.rows, ["DOM", "EVENTS", "FORMS", "STREAMS"], "đúng thứ tự");
  assert(normal.snapshot().closed, "close đích đã xảy ra");
  assert(normal.snapshot().waiting === null, "không còn cổng chờ");
  assert(!normal.snapshot().locked.sink, "pipe cuối đã nhả đích");
  assert(!normal.stop(), "không dừng lại một run đã hoàn tất");
  const detached = normal.snapshot();
  detached.rows.push("CHỈ SỬA BẢN CHỤP");
  assert(normal.snapshot().written === 4, "snapshot không cho sửa mảng gốc");

  const early = StreamLesson.createRun();
  await until(() => early.snapshot().waiting !== null);
  assert(early.stop(), "chấp nhận dừng run đang chạy");
  const earlyResult = await reachEnd(early);
  assert(!earlyResult.ok, "adapter báo thất bại khi dừng");
  assert(earlyResult.reason.name === "AbortError", "lý do dừng của fixture");
  equal(earlyResult.rows, [], "không commit nhãn đang chờ");
  assert(early.snapshot().status === "cancelled", "phân loại đã dừng");
  assert(early.snapshot().waiting === null, "dừng giải phóng cổng");
  assert(!early.step(), "không xác nhận sau dừng");
  assert(!early.stop(), "dừng lặp không có hiệu lực mới");
  await until(() => !early.snapshot().locked.source &&
    !early.snapshot().locked.transformIn);
  const cleaned = early.snapshot().locked;
  assert(Object.values(cleaned).every(value => !value), "các khóa đã nhả tại checkpoint");

  const partial = StreamLesson.createRun();
  await until(() => partial.snapshot().waiting !== null);
  assert(partial.step(), "commit một hàng trước dừng");
  await until(() => partial.snapshot().waiting !== null);
  partial.stop();
  const partialResult = await reachEnd(partial);
  equal(partialResult.rows, ["DOM"], "giữ hàng đã commit, bỏ hàng đang chờ");
  assert(!partial.snapshot().closed, "dừng không phải close thành công");

  const invalid = StreamLesson.createRun({ mode: "invalid" });
  const invalidResult = await drive(invalid);
  assert(!invalidResult.ok, "nhãn rỗng làm thất bại");
  assert(invalidResult.reason instanceof TypeError, "lỗi dữ liệu từ transform");
  assert(invalid.snapshot().status === "failed", "không nhầm với đã dừng");
  assert(!invalidResult.rows.includes(""), "không commit chuỗi rỗng");
  assert(!invalid.snapshot().closed, "không báo đóng thành công khi transform lỗi");

  const instant = StreamLesson.createRun();
  instant.stop();
  const instantResult = await reachEnd(instant);
  assert(!instantResult.ok, "dừng ngay sau khi tạo run cũng được quan sát");
  equal(instantResult.rows, [], "dừng ngay không tạo kết quả");

  let threw = false;
  try { StreamLesson.createRun({ mode: "khác" }); }
  catch (error) { threw = error instanceof TypeError; }
  assert(threw, "từ chối mode ngoài hợp đồng");
  const observer = StreamLesson.createRun({ onChange() { throw new Error("UI thử"); } });
  const observerResult = await drive(observer);
  assert(observerResult.ok, "lỗi observer không làm lỗi dữ liệu");
  assert(observer.snapshot().observerErrors > 0, "observer lỗi vẫn có dấu vết");
  assert(observer.snapshot().events.length <= 60, "log có giới hạn");
  return { assertions, result: "PASS" };
}
// Chạy có quan sát cả hai nhánh:
// testStreamLesson().then(console.log, console.error);
```

Các assertion về `locked` ở đây kiểm tra những điểm cụ thể của fixture. Không có kiểm thử nào yêu cầu chính xác bao nhiêu microtask sau `pipeThrough()` thì tất cả khóa của mọi cạnh phải được nhả trong mọi trường hợp.

Để đánh giá riêng backpressure, ngoài bất biến `written = 0`, hãy chụp bộ đếm sau khi các bước chuẩn bị trước đã tạm dừng, tiếp tục nhường microtask rồi xác nhận bộ đếm không tăng. Đừng khẳng định `pulled` phải bằng một ngay tại lần gọi `write()` đầu. Kiểm tra cơ chế điều tiết khác với kiểm tra một lịch log cố định.

## 9. Khi nào nên quan sát từng Promise pipe?

Cú pháp chuỗi rất phù hợp khi transform thông thường nối liền hai phía và dùng lan truyền mặc định. Nhưng nếu mỗi đoạn pipe có trách nhiệm dọn dẹp hoặc số liệu riêng, viết tường minh có thể dễ kiểm tra hơn.

Ví dụ độc lập sau vẫn chỉ dùng hai chuỗi và một mảng. Đoạn vào transform được khởi chạy trước, đoạn ra được nối ngay sau đó, và cả hai Promise được quan sát trong cùng lượt đồng bộ. Không `await` đoạn vào trước khi tạo consumer của đoạn ra, vì transform có thể đang chờ có người đọc.

```js
async function observeBothPipes() {
  const rows = [];
  let index = 0;
  const input = [" dom ", " forms "];
  const source = new ReadableStream({
    pull(controller) {
      if (index === input.length) controller.close();
      else controller.enqueue(input[index++]);
    }
  }, { highWaterMark: 0 });
  const transform = new TransformStream({
    transform(chunk, controller) {
      controller.enqueue(chunk.trim().toUpperCase());
    }
  });
  const sink = new WritableStream({ write(chunk) { rows.push(chunk); } });

  const inputDone = source.pipeTo(transform.writable);
  const outputDone = transform.readable.pipeTo(sink);
  const results = await Promise.allSettled([inputDone, outputDone]);
  const failure = results.find(result => result.status === "rejected");
  if (failure) throw failure.reason;
  return { rows, segments: results.map(result => result.status) };
}
// Kết quả: rows = ["DOM", "FORMS"], segments = ["fulfilled", "fulfilled"].
```

`Promise.allSettled()` ở đây giúp đợi hai cạnh đã biết, không phải công cụ chữa mọi deadlock. Nếu tự đặt một cổng chờ mà không có người mở hoặc hủy cổng, Promise vẫn có thể không settle. Nếu thêm `preventAbort` hoặc `preventCancel`, phải thiết kế rõ việc dọn phía còn lại rồi mới dùng cấu trúc tương tự.

Không dùng `Promise.race()` rồi bỏ mặc pipe thua cuộc. Race chỉ chọn kết quả xuất hiện trước; nó không tự dừng thao tác còn đang chạy.

## 10. Giữ đích mở để nối hai nguồn hữu hạn

Một trường hợp có lý do rõ ràng để dùng `preventClose` là ghi hai nguồn nhỏ liên tiếp vào **một đích do chính hàm hiện tại sở hữu**. Nguồn đầu hoàn tất nhưng chưa được đóng đích; sau nguồn cuối, ứng dụng tự đóng đích đúng một lần.

```js
async function joinTwoSources() {
  const rows = [];
  let closeCount = 0;
  const sink = new WritableStream({
    write(value) { rows.push(value); },
    close() { closeCount += 1; }
  });
  const from = values => {
    let index = 0;
    return new ReadableStream({
      pull(controller) {
        if (index === values.length) controller.close();
        else controller.enqueue(values[index++]);
      }
    }, { highWaterMark: 0 });
  };

  await from(["DOM"]).pipeTo(sink, { preventClose: true });
  const afterFirst = { rows: rows.slice(), closeCount, locked: sink.locked };
  await from(["FORMS"]).pipeTo(sink, { preventClose: true });
  await sink.close();
  return { afterFirst, rows, closeCount };
}
// afterFirst: { rows: ["DOM"], closeCount: 0, locked: false }
// cuối cùng: rows = ["DOM", "FORMS"], closeCount = 1.
```

Đích được nhả khóa khi một pipe hoàn tất nhưng vẫn mở vì đã đặt `preventClose`. “Không khóa” và “đã đóng” không phải cùng một trạng thái.

Ví dụ này chỉ có đường thành công với dữ liệu cố định. Nếu thêm một nguồn có thể lỗi, không tiếp tục nguồn thứ hai một cách mù quáng. Với mặc định `preventAbort: false`, lỗi nguồn có thể đã làm đích abort; khi ấy đích không phải tài nguyên dùng lại được. Nếu chọn giữ đích qua lỗi bằng một tùy chọn khác, phải nêu rõ ai sở hữu việc abort/close cuối cùng và kiểm thử nhánh đó.

Không dùng ví dụ này để ghép dữ liệu mạng hay tệp thật mà bỏ qua xác thực, hợp đồng chunk và cleanup của các nguồn thực tế.

## 11. Khi cần viết thủ công với writer

`pipeTo()` phù hợp khi đã có một readable và writable. Có trường hợp ứng dụng chỉ có một danh sách cố định cần đưa vào writable; khi đó có thể dùng writer trực tiếp. Hãy đặt việc sở hữu writer trong một vùng rõ ràng, không lấy writer khi pipe đang giữ đích.

```js
async function writeTwoManually() {
  const rows = [];
  const sink = new WritableStream({
    write(value) { rows.push(value); }
  });
  const writer = sink.getWriter();
  try {
    for (const label of ["DOM", "FORMS"]) {
      await writer.ready;
      await writer.write(label);
    }
    await writer.close();
    return rows;
  } catch (error) {
    // Nỗ lực cleanup không che mất lỗi chính trong ví dụ này.
    try { await writer.abort(error); } catch { /* giữ lỗi ban đầu */ }
    throw error;
  } finally {
    writer.releaseLock();
  }
}
```

`writer.ready` nói về tín hiệu backpressure của writable, không phải lời xác nhận rằng mọi dữ liệu trước đó đã được lưu bền vững. `writer.write(value)` biểu diễn lần ghi theo hợp đồng của underlying sink. Trong ví dụ, hợp đồng chỉ là thêm vào mảng; không có cam kết lưu đĩa.

Vòng lặp trên cố tình tuần tự để dễ đọc và vì chỉ có hai giá trị. Nó không phải bản sao thuật toán `pipeTo()` và không phải tối ưu thông lượng. `pipeTo()` có thể tận dụng hàng đợi theo tín hiệu nhu cầu thay vì buộc ứng dụng viết một reader/writer loop tùy ý. Hợp đồng của writer có tại [WHATWG Streams, default writer](https://streams.spec.whatwg.org/#ws-default-writer-ready).

Đừng tạo một mảng Promise `write()` rồi gọi `Promise.all()` với ý định “tôn trọng backpressure”. Gom Promise sau khi đã xếp công việc không tự đặt giới hạn số lần ghi đã enqueue. Trong bài này ta chỉ dùng danh sách cố định rất nhỏ và vòng lặp tuần tự, không thực hiện thử nghiệm tải.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa theo quyền sở hữu |
| --- | --- | --- |
| UI báo xong ngay sau khi gắn transform | Nhầm readable trả về từ `pipeThrough()` với Promise | Quan sát pipe cuối hoặc Promise riêng của từng cạnh |
| Ghi kết quả khi chưa xác nhận | Không trả Promise từ `write()` | Trả đúng Promise biểu diễn công việc của sink |
| Bấm dừng nhưng thao tác không kết thúc | Cổng tự viết không có đường settle khi dừng | Nối ý định hủy vào cổng, tháo listener sau settle |
| `TypeError` khi lấy reader/writer | Pipe đang nắm khóa | Không đọc/ghi cạnh tranh; quan sát qua callback thuộc pipeline |
| Nguồn hết nhưng đích không đóng | Đã đặt `preventClose` mà không có chủ sở hữu đóng cuối | Ghi rõ ai close và tại điểm nào |
| Lỗi biến mất trên UI nhưng tài nguyên còn mở | Dùng `prevent*` để né triệu chứng | Vẫn quan sát reject và quản lý phía đã được giữ lại |
| Dừng mà kết quả cũ còn trong mảng | Đã hiểu hủy như rollback | Nêu đúng ranh giới commit; không tự hứa hoàn tác |
| Kiểm thử thỉnh thoảng sai thứ tự log | Dựa vào số microtask hoặc số chunk chuẩn bị trước | Kiểm tra bất biến và checkpoint của fixture |
| Giới hạn queue nhỏ nhưng log cứ tăng | Chỉ giới hạn hàng đợi stream | Đặt giới hạn riêng cho kết quả, log và trạng thái biến đổi |
| Run cũ thay nội dung run mới | Callback UI không kiểm tra run hiện tại | Tách trạng thái theo run và kiểm tra danh tính trước render |

Trong demo, `current !== run` là rào chắn của UI. Nó không cancel stream; `stop()` mới là đường yêu cầu dừng. Một ứng dụng cho phép thay run ngay trong khi run cũ còn hoạt động phải làm cả hai: chặn cập nhật cũ và dừng/quan sát công việc cũ theo hợp đồng.

## Bài thực hành

Mỗi bài dưới đây chỉ dùng dữ liệu ngoại tuyến rất nhỏ. Không thêm yêu cầu mạng hoặc ghi tệp thật để chứng minh cơ chế.

### Bài 1. Dự đoán đúng kiểu kết quả

Cho `const output = source.pipeThrough(transform);` và `const finished = output.pipeTo(sink);`.

1. Biến nào là readable? Biến nào là Promise?
2. Sau khi hai dòng này chạy đồng bộ xong, có thể kết luận `rows` đã đủ không?
3. Muốn hiện “Hoàn tất”, cần chờ điều gì và xử lý nhánh nào?

**Yêu cầu đầu ra:** Ba câu trả lời ngắn và một đoạn `try/catch` kết thúc pipe đúng cách.

### Bài 2. Một transform bổ sung

Với nguồn `[" dom ", " forms "]`, thêm bước đánh số sau khi chuẩn hóa. Đầu ra phải là `["1. DOM", "2. FORMS"]`.

- Mỗi bước nhận một chunk và tạo đúng một chunk.
- Tạo transform đánh số mới cho mỗi run.
- Không đọc toàn bộ đầu vào thành một mảng trung gian để xử lý lại.

**Yêu cầu kiểm tra:** Kết quả đúng thứ tự và lần chạy thứ hai lại bắt đầu từ số một.

### Bài 3. Chứng minh hủy không hoàn tác

Dùng lõi demo, xác nhận một hàng rồi dừng khi hàng tiếp theo đang chờ. Ghi lại `rows`, `written`, `status`, `waiting`, `closed`.

**Yêu cầu kiểm tra:** Chỉ `DOM` còn trong kết quả, trạng thái là `cancelled`, không còn cổng chờ và không báo close thành công. Không khẳng định `sourceCancelled` phải luôn đổi ở cùng một microtask với trạng thái cuối.

### Bài 4. Sở hữu việc đóng đích

Tự viết một hàm nối hai nguồn hữu hạn `["DOM"]` rồi `["FORMS"]` vào cùng một đích đếm lần đóng. Chụp trạng thái ngay sau nguồn thứ nhất, rồi đóng đích sau nguồn cuối; có thể đối chiếu `joinTwoSources()` sau khi tự giải. Giải thích:

1. Vì sao `closeCount` bằng không sau nguồn thứ nhất?
2. Vì sao `sink.locked` bằng `false` ở snapshot đó vẫn không có nghĩa đích đã đóng?
3. Chuyện gì bị thiếu nếu xóa `await sink.close()` ở cuối?

**Yêu cầu kiểm tra:** `closeCount` cuối bằng một và thứ tự hàng đúng.

### Bài 5. Lỗi nguồn và quyền giữ đích

Tạo một nguồn chỉ phát sinh lỗi `new Error("fixture-source")` và một đích đếm lần `abort`. Không có dữ liệu cần ghi.

- Chạy với tùy chọn mặc định, quan sát pipe reject và `abortCount`.
- Chạy lại bằng nguồn và đích mới, đặt `preventAbort: true`.
- Trong lượt thứ hai, sau khi quan sát pipe reject, chủ sở hữu tự abort đích để cleanup.

**Yêu cầu kiểm tra:** Trước cleanup của lượt thứ hai, `abortCount` bằng không; sau cleanup bằng một. Cả hai lượt pipe đều thất bại, không được báo thành công vì đã chặn abort.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở lời giải Bài 1–5 sau khi tự làm</summary>

### Bài 1

`output` là readable của transform. `finished` là Promise từ pipe cuối. Hai dòng đồng bộ chỉ khởi tạo kết nối; không chứng minh mọi dữ liệu đã đến đích.

```js
async function finishWithMessage(source, transform, sink) {
  try {
    await source.pipeThrough(transform).pipeTo(sink);
    return "Hoàn tất";
  } catch (error) {
    return "Thất bại: " + String(error && error.name || "Error");
  }
}
```

Hàm này trả chuỗi báo cáo, không ném lại lỗi. Đó là hợp đồng của ví dụ. Nếu tầng gọi cần lỗi thật, hãy để lỗi được ném lại thay vì âm thầm đổi thành thông điệp thành công.

### Bài 2

```js
async function numberedLabels() {
  const rows = [];
  let sourceIndex = 0;
  let number = 0;
  const input = [" dom ", " forms "];
  const source = new ReadableStream({
    pull(controller) {
      if (sourceIndex === input.length) controller.close();
      else controller.enqueue(input[sourceIndex++]);
    }
  }, { highWaterMark: 0 });
  const normalize = new TransformStream({
    transform(chunk, controller) {
      controller.enqueue(chunk.trim().toUpperCase());
    }
  });
  const numbering = new TransformStream({
    transform(chunk, controller) {
      number += 1;
      controller.enqueue(number + ". " + chunk);
    }
  });
  const sink = new WritableStream({ write(chunk) { rows.push(chunk); } });
  await source.pipeThrough(normalize).pipeThrough(numbering).pipeTo(sink);
  return rows;
}
// Mỗi lần gọi numberedLabels() đều cho ["1. DOM", "2. FORMS"].
```

Biến `number` nằm bên trong hàm tạo run. Đưa nó ra biến toàn cục sẽ làm thứ tự của lần chạy sau phụ thuộc lịch sử chạy trước.

### Bài 3

Có thể dùng phần kiểm thử `partial` trong `testStreamLesson()`. Snapshot cuối dự kiến có:

```json
{
  "rows": ["DOM"],
  "written": 1,
  "status": "cancelled",
  "waiting": null,
  "closed": false
}
```

Nhãn đã được xác nhận đi vào mảng kết quả trước khi dừng. Signal không xóa lại mảng đó. Không có bước nào trong lõi được gọi là transaction hoặc rollback.

### Bài 4

Nguồn thứ nhất được pipe bằng `preventClose: true`, nên thao tác pipe không đóng đích khi nguồn đó kết thúc. Promise pipe settle sẽ nhả khóa của đoạn đó; đích vẫn mở để nguồn thứ hai sử dụng. Nếu bỏ thao tác `sink.close()` cuối, ứng dụng bỏ quên trách nhiệm đã nhận khi dùng `preventClose`.

### Bài 5

```js
async function sourceFailureCase(preventAbort) {
  const reason = new Error("fixture-source");
  let abortCount = 0;
  let observed;
  const source = new ReadableStream({
    start(controller) { controller.error(reason); }
  });
  const sink = new WritableStream({
    abort() { abortCount += 1; }
  });
  try {
    await source.pipeTo(sink, { preventAbort });
  } catch (error) {
    observed = error;
  }
  const beforeCleanup = abortCount;
  if (preventAbort) await sink.abort(new Error("owner-cleanup"));
  return { sameReason: observed === reason, beforeCleanup, abortCount };
}
// await sourceFailureCase(false): true, 1, 1 theo thứ tự field.
// await sourceFailureCase(true):  true, 0, 1 theo thứ tự field.
```

Lý do reject giữ nguyên trong fixture này vì callback cleanup không ném và không reject. Không mở rộng kết quả ấy thành tuyên bố rằng mọi cleanup lỗi ở ứng dụng khác cũng giữ nguyên lỗi đầu tiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `locked === false` sau khi pipe kết thúc không chứng minh có thể phát lại nguồn cũ?
2. Một writable dùng chiến lược đếm có `highWaterMark: 1`. Có được kết luận toàn bộ pipeline chỉ giữ tối đa một chunk hoặc một số byte cố định không? Vì sao?
3. `writer.ready` đã fulfill có chứng minh lần ghi trước đã hoàn tất và dữ liệu được lưu bền vững không?
4. Vì sao một cặp `{ readable, writable }` tùy biến hoặc các tùy chọn `prevent*` có thể khiến ứng dụng cần quan sát từng Promise pipe, thay vì chỉ nhìn Promise cuối?
5. Tại sao callback `abort()` của underlying sink không phải nơi duy nhất đáng tin để mở cổng chờ do chính ứng dụng tạo?
6. Vì sao adapter `done` fulfill với `{ ok: false }` không mâu thuẫn với việc `pipeTo()` reject, và cần giữ lại thông tin gì khi UI phân loại `cancelled`?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Khóa chỉ biểu diễn quyền truy cập hiện tại.** Reader đã được nhả không làm dữ liệu đã tiêu thụ xuất hiện lại, cũng không xóa trạng thái closed/errored. Muốn chạy lại fixture phải tạo bộ stream mới.
2. **Không.** Ngưỡng áp dụng cho hàng đợi theo đơn vị kích thước đã chọn; còn chunk đang xử lý, queue ở cạnh khác, buffer của transform và mảng/log của ứng dụng. Một chunk được đếm là một vẫn có thể chứa chuỗi dài; giới hạn byte cần hợp đồng riêng.
3. **Không.** `ready` phản ánh việc writable không còn áp dụng backpressure theo ngưỡng liên quan. Promise của `write()` theo dõi lần ghi theo hợp đồng sink; ngay cả khi nó fulfill, sink chỉ thêm vào mảng trong bài, không hề hứa lưu bền vững.
4. **Hai phía tùy biến không bắt buộc truyền lỗi cho nhau như TransformStream thông thường.** Chặn lan truyền trên một cạnh cũng chuyển trách nhiệm cleanup về chủ sở hữu. Khi cần đợi các cạnh đã biết, quan sát cả hai Promise ngay và chỉ join sau khi đã tạo consumer; join không chữa công việc không có đường settle.
5. **Pipe có thể phải chờ lần ghi hiện tại settle trước hành động shutdown tiếp theo.** Nếu cổng chỉ đợi chính callback abort ấy thì hai bên có thể chờ nhau; nếu write đã reject thì callback abort cũng không nhất thiết chạy. Cổng trong demo nghe trực tiếp signal của run, xử lý signal đã abort và tháo listener khi kết thúc.
6. **Đó là hai hợp đồng khác nhau.** Handler reject của `terminal` chuyển lỗi thành đối tượng kết quả cho UI, nên người gọi `done` phải kiểm tra `ok`. Giữ `reason` thật để chẩn đoán; nhãn `cancelled` chỉ phản ánh controller đã ghi ý định dừng, không chứng minh lỗi nào thắng cuộc đua trước.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt readable trả về từ `pipeThrough()` và Promise trả về từ `pipeTo()` ở từng chỗ gọi.
- [ ] Mọi Promise pipe có handler thành công/thất bại; mọi adapter kết quả được kiểm tra `ok`.
- [ ] Không lấy thêm reader/writer để quan sát trong lúc pipe đang giữ khóa.
- [ ] `write()` trả về đúng Promise đại diện cho công việc mà sink cam kết xử lý.
- [ ] Cổng chờ có nhánh settle khi signal đã abort hoặc abort trong lúc đang chờ; listener được dọn sau settle.
- [ ] Run mới sở hữu stream/controller riêng và callback cũ không cập nhật UI của run mới.
- [ ] Số chunk, độ dài đầu vào, số hàng kết quả và log đều có giới hạn riêng, không suy từ high-water mark.
- [ ] Đường thành công cho bốn nhãn đúng thứ tự, đích đã đóng và không còn cổng chờ.
- [ ] Đường dừng giữ đúng hàng đã commit, bỏ hàng chờ và không báo đóng thành công.
- [ ] Lỗi nhãn rỗng được quan sát, không commit hàng rỗng và không khẳng định lịch microtask cố định.
- [ ] Mỗi tùy chọn `prevent*` nếu dùng có chủ sở hữu và kiểm thử cleanup tương ứng; nhả khóa không được hiểu là tái tạo dữ liệu.
- [ ] Báo cáo tách Node/shim khỏi trình duyệt, bàn phím, AT, mạng, tệp và hiệu năng chưa kiểm tra; demo không thêm tài nguyên thật.

## 12. Ranh giới bằng chứng và cách kiểm tra tiếp

Bài tách ba lớp kiểm tra:

| Lớp | Có thể kiểm tra bằng gì? | Không được suy ra |
| --- | --- | --- |
| Logic lõi | Web Streams có sẵn trong runtime, các fixture hữu hạn và assertion ở phần 8 | Không chứng minh giao diện thật đã hoạt động |
| Nối UI | Trang HTML, nút bấm, nội dung bằng `textContent`, trạng thái disabled | DOM shim không chứng minh bố cục, focus hoặc bàn phím thật |
| Tài nguyên ngoài | Hợp đồng của nguồn/đích thật trong một bài thử khác | Demo không chứng minh HTTP, CORS, ghi tệp hoặc lưu bền vững |

Kiểm tra cú pháp JavaScript không phải kiểm tra hành vi. Kiểm tra lõi bằng Node có Web Streams cũng không phải chạy trang trong trình duyệt. Khi ghi báo cáo, cần nêu đúng môi trường, đúng ca đã chạy, và giữ riêng các mục **chưa kiểm tra** như trình duyệt gốc, bàn phím, trình đọc màn hình, CSS/rendering, mạng, tệp và hiệu năng/bộ nhớ.

Ở lượt kiểm tra bản viết này, lõi và các ví dụ đã được chạy bằng **Node v24.24.0 với Web Streams gốc của Node**: bộ kiểm thử công bố ở phần 8 có **47 assertion PASS**, cùng **70 assertion độc lập bổ sung PASS** cho plateau của fixture, lan truyền lỗi/hủy, cleanup, khóa và nối UI bằng DOM/event shim. Tám khối JavaScript, hai script trong HTML và một khối JSON đều qua kiểm tra cú pháp tương ứng. Không gọi mạng hay ghi tệp từ mã minh họa.

**Chưa kiểm tra:** trang trong trình duyệt gốc, thao tác bàn phím thật, trình đọc màn hình, CSS/rendering, mạng/HTTP/CORS, tệp thật và hiệu năng/bộ nhớ. Các kết quả Node và shim không thay thế những mục này.

Không có phép đo thông lượng hay bộ nhớ trong bài này. Không dùng số log, số microtask hoặc cảm giác nút bấm phản hồi nhanh để công bố một con số hiệu năng. Mục tiêu fixture là làm rõ trạng thái và quyền sở hữu, không đánh giá năng lực chịu tải.

## 13. Kết luận

Hãy đọc một pipeline từ trái sang phải để hiểu dữ liệu, rồi đọc ngược lại để hiểu nhu cầu và quyền dừng. `pipeThrough()` cho một readable để nối tiếp; `pipeTo()` cho Promise để quan sát một đoạn kết nối. Backpressure chỉ có ích khi nguồn và công việc tại đích tham gia đúng hợp đồng.

Một thiết kế dễ kiểm tra cần có dữ liệu nhỏ và hữu hạn, chunk có hợp đồng, Promise ghi được trả về, đường hủy giải phóng công việc đang chờ, log có giới hạn và chủ sở hữu rõ ràng cho từng stream. Các tùy chọn `prevent*` chỉ phù hợp khi ứng dụng thật sự nhận lại trách nhiệm cleanup. Hủy không tự hoàn tác và nhả khóa không làm stream phát lại.

## Tài liệu tham khảo

- [WHATWG Streams: ReadableStream.pipeThrough](https://streams.spec.whatwg.org/#rs-pipe-through) — hợp đồng kết nối qua một cặp readable/writable.
- [WHATWG Streams: ReadableStream.pipeTo](https://streams.spec.whatwg.org/#rs-pipe-to) — Promise hoàn tất, lỗi và tùy chọn lan truyền.
- [WHATWG Streams: pipe chains and backpressure](https://streams.spec.whatwg.org/#pipe-chains) — mô hình điều tiết qua chuỗi.
- [WHATWG Streams: queuing strategies](https://streams.spec.whatwg.org/#queuing-strategies) — đơn vị kích thước hàng đợi và ngưỡng.
- [WHATWG Streams: locking](https://streams.spec.whatwg.org/#locking) — reader/writer và quyền truy cập độc quyền.
- [WHATWG Streams: ReadableStreamPipeTo](https://streams.spec.whatwg.org/#readable-stream-pipe-to) — thuật toán shutdown, chờ lần ghi và nhả khóa.
- [WHATWG Streams: WritableStreamDefaultWriter.ready](https://streams.spec.whatwg.org/#ws-default-writer-ready) — phân biệt tín hiệu backpressure và Promise ghi.
- [WHATWG DOM: aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities) — signal, lý do hủy và trách nhiệm của API quan sát signal.
