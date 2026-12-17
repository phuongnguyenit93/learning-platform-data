# Lựa chọn polling, long polling, Server-Sent Events hoặc WebSocket

> **Trọng tâm bài học:** Chọn cách nhận cập nhật từ yêu cầu về ảnh chụp, từng sự kiện, hướng truyền và độ cũ được chấp nhận. **Nguyên tắc cốt lõi:** Tách khả năng của kênh khỏi hợp đồng dữ liệu và chỉ diễn giải bộ đếm, độ trễ trong đúng lớp bằng chứng đã có.

## Mục tiêu học tập

- Phân biệt một ảnh chụp trạng thái với một chuỗi sự kiện phải giữ đủ.
- Diễn giải polling và long polling bằng thời điểm bắt đầu, trả lời và gửi lượt kế.
- Chọn SSE cho luồng thông báo một chiều khi hợp đồng và hạ tầng phù hợp.
- Nhận diện khi giao tiếp hai chiều liên tục mới tạo lý do rõ ràng để cân nhắc WebSocket.
- Đọc số liệu của mô hình mà không đổi “số lượt logic” thành “số kết nối TCP” hay “chi phí byte”.
- Nêu được trách nhiệm phục hồi và vòng đời còn thiếu trước khi đưa một thiết kế ra môi trường thực.


Một trang danh mục đang mở không tự biết dữ liệu ở nguồn đã đổi. Câu hỏi thiết kế không chỉ là “API nào nhanh hơn?”, mà là người học cần biết điều gì, chậm bao lâu thì còn dùng được, và sau một khoảng mất liên lạc sẽ đối chiếu lại bằng cách nào.

Bài này dùng tình huống **theo dõi số chỗ còn lại của một lớp DOM**, chỉ để đọc thông tin. Nó không đặt chỗ, không nhận thanh toán và không hứa rằng số chỗ trên màn hình là một cam kết nghiệp vụ. Bốn lựa chọn được đặt vào cùng một mô hình ngoại tuyến hữu hạn để người học thấy tác động của cách chờ, không phải để đo hiệu năng mạng.

## 1. Chốt yêu cầu trước khi chọn kênh

Bạn cần biết object, mảng, hàm, sự kiện DOM và ý nghĩa cơ bản của yêu cầu/phản hồi HTTP. Phòng thử bên dưới không đòi hỏi máy chủ, tài khoản, thư viện hay kết nối Internet.

### 1.1. Ba yêu cầu trông giống nhau nhưng dẫn tới lựa chọn khác nhau

**Bảng số chỗ còn lại:** điều người học cần chủ yếu là trạng thái mới nhất. Nếu số chỗ lần lượt 11, 10, 9 trong lúc giao diện chưa đọc, hiển thị thẳng 9 có thể hoàn toàn đúng.

**Nhật ký thay đổi đã xác nhận:** người đọc cần từng bản ghi cùng định danh. Thay một nhóm bản ghi bằng ảnh chụp cuối không còn đáp ứng yêu cầu, dù con số cuối vẫn đúng.

**Không gian cộng tác hai chiều:** mỗi bên có thể phát các cập nhật thường xuyên. Khi đó cần xét hướng truyền, xác nhận nghiệp vụ, thứ tự, xung đột và khả năng xử lý khi một bên đọc chậm. Chỉ “có thông báo mới” chưa mô tả hết bài toán này.

Với bài số chỗ, hãy viết hợp đồng trước:

> Trang hiển thị ảnh chụp đã đọc gần nhất, có nhãn phiên bản. Khi không còn cập nhật được, trang không tự nhận là đang hiện số liệu mới. Mọi quyết định ghi nghiệp vụ, nếu có ở sản phẩm thật, phải được dịch vụ xác nhận riêng.

Đó là quyết định sản phẩm của ví dụ, không phải một bảo đảm sẵn có của bất kỳ kênh truyền nào.

## 2. Bốn cơ chế khác nhau ở đâu?

### 2.1. Polling: chủ động hỏi lại theo chính sách

Client gửi một yêu cầu đọc, nhận kết quả, rồi sau một khoảng chờ mới đọc tiếp. Trong bài, mỗi lần đọc lấy **ảnh chụp hiện tại**, không lấy danh sách mọi thay đổi từ lần trước.

Vòng lặp có thể tổ chức theo lịch cố định hoặc đợi lượt trước hoàn tất mới chờ thêm. Hai cách có hệ quả khác nhau khi một lượt kéo dài. Bài chọn cách thứ hai để không có hai yêu cầu polling cùng chồng lên nhau.

Poll là một yêu cầu HTTP ở mức ứng dụng; không được đếm mỗi poll thành một kết nối TCP mới. RFC 6202 phân biệt short polling, long polling và việc tái sử dụng kết nối HTTP. Tài liệu này mang tính Informational, không phải tiêu chuẩn bắt buộc chọn một kiến trúc. [RFC 6202, mục 2 và 5](https://www.rfc-editor.org/rfc/rfc6202.html#section-2)

### 2.2. Long polling: hỏi trước, giữ câu trả lời lại

Client gửi một yêu cầu. Nguồn có thể chờ tới khi có thông tin mới hoặc hết thời hạn giữ, rồi hoàn tất phản hồi. Client tiếp tục bằng yêu cầu kế tiếp.

Không nhầm “phản hồi chưa hoàn tất” với “một phản hồi đã hoàn tất nhưng client chưa đọc”. Thiết kế long polling vẫn có ranh giới giữa các lượt. Cần hợp đồng cursor hoặc đối chiếu ảnh chụp để xử lý thay đổi xuất hiện quanh ranh giới ấy.

Trong mô hình bài này, cursor là phiên bản đã nhận; khi lượt mới tới nguồn, nếu đã có phiên bản mới hơn, nguồn trả ảnh chụp mới nhất ngay. Đây là hợp đồng do bài đặt ra, không phải chức năng tự có của HTTP. [RFC 6202, mô tả long polling](https://www.rfc-editor.org/rfc/rfc6202.html#section-2.1)

### 2.3. Server-Sent Events: nguồn gửi chuỗi sự kiện về client

SSE dùng luồng sự kiện văn bản; API trình duyệt tương ứng là `EventSource`. Định dạng chuẩn là `text/event-stream`, giải mã UTF-8; nó có trường dữ liệu, tên sự kiện và ID. API có quy tắc tái lập kết nối, nhưng có cả những trường hợp dừng hoặc thất bại. Không nên diễn giải thành “mọi lỗi đều tự phục hồi mãi mãi”. [WHATWG HTML, Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)

Đây là chiều thông báo từ nguồn về trang. Trang vẫn có thể thực hiện các thao tác HTTP riêng khi sản phẩm cần gửi ý định lên; điều đó không biến bản thân luồng SSE thành kênh hai chiều.

`Last-Event-ID` giúp nguồn biết ID mà client đã ghi nhận khi tái kết nối. Nguồn vẫn phải có khả năng và chính sách phát tiếp, hoặc yêu cầu đồng bộ lại ảnh chụp. ID không tự tạo ra kho lưu sự kiện và cũng không tự bảo đảm nghiệp vụ “đúng một lần”.

### 2.4. WebSocket: phiên trao đổi thông điệp hai chiều

WebSocket cung cấp giao tiếp hai chiều qua một phiên sau bước thiết lập. Nó hỗ trợ thông điệp văn bản và nhị phân. Đây là khả năng của kênh, không phải hợp đồng cho đối tượng JSON, thứ tự giữa nhiều phiên hay xác nhận một thao tác đã ghi thành công. [RFC 6455, tổng quan](https://www.rfc-editor.org/rfc/rfc6455.html#section-1)

API trình duyệt có trạng thái kết nối, thông báo mở/đóng/lỗi, nhận thông điệp và `bufferedAmount` cho lượng dữ liệu gửi đang xếp hàng. Đừng coi `send()` đã trả về hoặc hàng đợi gửi đã nhỏ là xác nhận nghiệp vụ của phía nhận. Thiết kế tái kết nối, đồng bộ trạng thái và giới hạn hàng đợi vẫn cần được định nghĩa. [WHATWG WebSockets](https://websockets.spec.whatwg.org/)

Trong ví dụ danh mục chỉ đọc, SSE và WebSocket được mô hình hóa với cùng lịch giao dữ liệu. Kết quả bằng nhau là chủ ý: yêu cầu này chưa sử dụng lợi ích hai chiều của WebSocket.

### 2.5. Bảng so sánh dùng để đặt câu hỏi

| Phương án | Ai khởi động lượt dữ liệu? | Hình dạng điển hình | Điều phải chốt trong sản phẩm |
| --- | --- | --- | --- |
| Polling | Trang khởi động các lần đọc | Một kết quả cho mỗi yêu cầu | Khoảng chờ, không chồng lượt, độ cũ chấp nhận được |
| Long polling | Trang mở yêu cầu; nguồn chọn lúc trả | Nhiều phản hồi hữu hạn nối tiếp | Thời hạn giữ, cursor, ranh giới giữa hai yêu cầu |
| SSE | Trang mở luồng; nguồn phát sự kiện về | Luồng sự kiện văn bản | ID, đồng bộ lại, vòng đời một chiều |
| WebSocket | Trang thiết lập phiên; hai bên có thể gửi | Thông điệp theo hợp đồng ứng dụng | Giao thức ứng dụng, phục hồi phiên, hàng đợi và xác nhận |

Bảng mô tả cách suy nghĩ, không xếp hạng tốc độ hay giá thành. Không có số đo payload, tài nguyên máy chủ hoặc chất lượng đường truyền nào trong bảng.

## 3. Quyết định bằng nhu cầu cụ thể

Với lớp DOM chỉ đổi số chỗ vài lần và chấp nhận chậm nhiều giây, tôi sẽ bắt đầu đánh giá **polling tuần tự**: ít trạng thái kênh cần vận hành và dễ đối chiếu ảnh chụp. Khi nhu cầu chuyển thành thông báo kịp thời một chiều cho nhiều lần thay đổi, **SSE** là ứng viên rõ ràng để thử trong hạ tầng được phép.

Long polling có thể phù hợp khi dịch vụ đã có hợp đồng giữ phản hồi hữu hạn và cơ chế tiếp nối rõ ràng. WebSocket đáng cân nhắc khi có trao đổi hai chiều liên tục thật sự, không chỉ vì tên “thời gian thực” xuất hiện trong yêu cầu.

Đây là lựa chọn thiết kế từ các giả định của bài, không phải lời khuyên rằng một kênh luôn rẻ hơn. Trước quyết định sản phẩm, cần số liệu của chính dịch vụ và môi trường mục tiêu.

### Bộ câu hỏi để loại lựa chọn không cần thiết

1. Cần trạng thái mới nhất hay cần giữ từng sự kiện?
2. Chậm thêm một khoảng cụ thể có làm người dùng hiểu sai hoặc ra quyết định sai không?
3. Có ý định gửi lên thường xuyên, độc lập với thông báo xuống không?
4. Hạ tầng có hỗ trợ giữ phản hồi/phiên dài và quan sát vòng đời của nó không?
5. Khi tiếp nối thất bại hoặc cursor hết hiệu lực, có một ảnh chụp để đối chiếu lại không?
6. Có chủ sở hữu chịu trách nhiệm dừng, hủy và nhường quyền cập nhật khi trang không còn cần dữ liệu không?

Không dùng “WebSocket hai chiều” để trả lời câu hỏi về chất lượng dữ liệu. Cũng không dùng “SSE tự reconnect” để bỏ qua câu hỏi dữ liệu nào có thể đã thiếu.

### Sơ đồ chọn ứng viên và kiểm tra lại hợp đồng

Sơ đồ là cách thu hẹp ứng viên, không phải thuật toán chọn công nghệ tự động. Mỗi lá vẫn phải quay về bằng chứng hạ tầng và cách phục hồi dữ liệu.

```mermaid
flowchart TD
  A["Ghi yêu cầu của màn hình"] --> B{"Cần giữ từng sự kiện?"}
  B -->|Có| C["Chốt ID, phạm vi giữ và cách nhận khoảng thiếu"]
  B -->|Không| D["Chốt ảnh chụp, phiên bản và độ cũ chấp nhận"]
  C --> E{"Có trao đổi hai chiều liên tục?"}
  D --> E
  E -->|Có| F["Đánh giá WebSocket và hợp đồng thông điệp"]
  E -->|Không| G{"Chấp nhận chờ giữa các lần đọc?"}
  G -->|Có| H["Đánh giá polling tuần tự"]
  G -->|Không| I{"Nguồn và hạ tầng phù hợp luồng một chiều?"}
  I -->|Có| J["Đánh giá SSE"]
  I -->|Chưa| K["Đánh giá long polling có tiếp nối hữu hạn"]
  F --> L["Kiểm chứng vòng đời, giới hạn và phục hồi"]
  H --> L
  J --> L
  K --> L
  L --> M{"Có dữ kiện đủ để vận hành?"}
  M -->|Chưa| N["Ghi phần chưa kiểm chứng và điều chỉnh thiết kế"]
  N --> A
  M -->|Có| O["Theo dõi dữ liệu và kênh bằng trạng thái riêng"]
```

## 4. Hợp đồng của phòng thử ngoại tuyến

### 4.1. Dữ liệu và đồng hồ

Nguồn giả lập chỉ có một lớp `dom-101` và năm ảnh chụp:

| Phiên bản | Thời điểm đổi trong mô hình | Số chỗ |
| --- | ---: | ---: |
| 0 | 0 ms | 12 |
| 1 | 900 ms | 11 |
| 2 | 2.400 ms | 10 |
| 3 | 2.500 ms | 9 |
| 4 | 6.100 ms | 8 |

Cửa sổ quan sát kết thúc ở 8.000 ms. Một chiều đi hoặc về tốn đúng 100 ms giả lập, không có lỗi và không có xử lý bổ sung.

- **Polling:** bắt đầu ở 0 ms; mẫu được chụp khi yêu cầu tới nguồn, trả sau một chiều về. Sau mỗi phản hồi chờ thêm 2.000 ms mới gửi tiếp.
- **Long polling:** bắt đầu ở 0 ms; nếu nguồn có phiên bản mới hơn cursor thì trả ngay; nếu không thì giữ tối đa 3.000 ms tính từ lúc yêu cầu tới nguồn. Hết giữ mà chưa đổi thì trả phản hồi không có trạng thái mới. Lượt tiếp được gửi ngay khi phản hồi trước tới client.
- **SSE/WebSocket mô hình:** một lần thiết lập từ 0 tới 200 ms, kèm ảnh chụp ban đầu được lấy ở 100 ms; mỗi thay đổi sau đó tới client sau 100 ms.
- Không mô hình hóa lỗi, tái kết nối, xác nhận nghiệp vụ, truyền lên hay buffer giao thức.

Hai thay đổi phiên bản 2 và 3 gần nhau có dụng ý. Polling có thể đi thẳng từ 1 lên 3 mà vẫn làm đúng hợp đồng ảnh chụp. Long polling trong dữ kiện này nhận được cả hai; nếu thay lịch khác, **nó cũng có thể gộp phiên bản** vì phản hồi của nó vẫn là ảnh chụp mới nhất chứ không phải nhật ký.

### 4.2. Định nghĩa chỉ số

- `starts`: số lần bắt đầu yêu cầu logic ở polling/long polling, hoặc số lần bắt đầu phiên mô hình ở SSE/WebSocket.
- `receipts`: số phong bì dữ liệu/phản hồi đã tới client, không phải số frame hay packet.
- `emptyReplies`: phản hồi long polling kết thúc vì hết giữ, không có trạng thái mới.
- `observed`: phiên bản đã từng được giao diện nhận, gồm phiên bản ban đầu 0.
- `unseen`: những phiên bản đã xuất hiện ở nguồn nhưng chưa từng được hiển thị.
- `latencies`: độ trễ của **các phiên bản thực sự nhận được**, không đưa một phiên bản bị gộp vào số trung bình với độ trễ 0.

Không cộng các chỉ số khác đơn vị thành một điểm “hiệu năng”. Đặc biệt, `starts = 1` của một phiên dài không nói rằng tài nguyên phía nguồn bằng một lần đọc ngắn.

## 5. Ví dụ hoàn chỉnh: cùng dữ kiện, bốn đường nhận

**Kịch bản đầu-cuối để đối chiếu:** chọn Polling, bấm Tới 8.000 ms và nhận ảnh chụp `dom-101` v4 với 8 chỗ, bốn lượt logic, các phiên bản `0,1,3,4` và `unseenRevisionsSoFar: [2]`. Đổi sang Long polling phải xóa kết quả cũ ngay; chạy tới cuối nhận cùng v4 nhưng bảy lượt bắt đầu, sáu phản hồi và một lượt còn chờ. Không bước nào gửi dữ liệu hay thực hiện đặt chỗ.

**Trường hợp biên cần quan sát:** trước phản hồi đầu tiên, `current` là `null`, không phải số chỗ 0. Hết cửa sổ của Long polling vẫn có một lượt mô hình chưa trả lời; nhãn kết thúc chỉ nói về cửa sổ quan sát, không hứa rằng vòng đời nguồn đã được dọn. Hai trạng thái này phải được trình bày khác nhau.

Lưu nguyên khối thành `realtime-choice.html` rồi mở. Tệp không tải tài nguyên ngoài, không khởi tạo `EventSource`/`WebSocket`, không gọi `fetch` và không dùng timer thật. Nút Tiến đi tới **mốc mô hình kế tiếp**, không đợi thời gian thực.

`connect-src 'none'` thể hiện ý định không kết nối. Không nên xem riêng dòng CSP là bằng chứng kiểm thử chính sách của mọi trình duyệt; quan trọng ở đây là mã mẫu không chứa thao tác gửi mạng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="connect-src 'none'; object-src 'none'; base-uri 'none'">
  <title>Bàn chọn cách nhận cập nhật — ngoại tuyến</title>
  <style>
    body { max-width: 68rem; margin: auto; padding: 1rem; font: 1rem/1.55 system-ui, sans-serif; }
    button, select { font: inherit; padding: .45rem; margin: .2rem; }
    :focus-visible { outline: 3px solid #1557b0; outline-offset: 3px; }
    table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
    th, td { border: 1px solid #888; padding: .45rem; text-align: left; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: .75rem; background: #eee; color: #111; }
    .hint { border-left: .3rem solid #1557b0; padding-left: .75rem; }
  </style>
</head>
<body>
  <h1>Chọn cách nhận cập nhật</h1>
  <p class="hint">Mô hình đóng, không có yêu cầu mạng.
    Mỗi mốc là thời gian mô phỏng, không phải đo thời gian thực.</p>
  <label for="mode">Cơ chế</label>
  <select id="mode">
    <option value="poll">Polling tuần tự</option>
    <option value="long">Long polling</option>
    <option value="sse">SSE — mô hình</option>
    <option value="ws">WebSocket — mô hình</option>
  </select>
  <div>
    <button id="reset" type="button">Tạo lại</button>
    <button id="next" type="button">Tiến một mốc</button>
    <button id="all" type="button">Tới 8.000 ms</button>
    <button id="test" type="button">Tự kiểm logic</button>
  </div>
  <p id="status" role="status" aria-atomic="true"></p>
  <h2>Ảnh chụp client đang biết</h2>
  <p id="client"></p>
  <h2>Chỉ số theo hợp đồng của mô hình</h2>
  <pre id="metrics"></pre>
  <h2>Các phiên bản từng được nhận</h2>
  <table>
    <thead><tr><th>Phiên bản</th><th>Nguồn đổi lúc</th><th>Client nhận lúc</th><th>Độ trễ mô hình</th></tr></thead>
    <tbody id="observed"></tbody>
  </table>
  <h2>Nhật ký hữu hạn</h2>
  <pre id="log"></pre>
  <p id="test-result"></p>
<script>
"use strict";
(() => {
  const HORIZON = 8000;
  const LEG = 100;
  const POLL_GAP = 2000;
  const HOLD = 3000;
  const MODES = Object.freeze(["poll", "long", "sse", "ws"]);
  const SOURCE = Object.freeze([
    Object.freeze({ at: 0, rev: 0, courseId: "dom-101", seats: 12 }),
    Object.freeze({ at: 900, rev: 1, courseId: "dom-101", seats: 11 }),
    Object.freeze({ at: 2400, rev: 2, courseId: "dom-101", seats: 10 }),
    Object.freeze({ at: 2500, rev: 3, courseId: "dom-101", seats: 9 }),
    Object.freeze({ at: 6100, rev: 4, courseId: "dom-101", seats: 8 })
  ]);

  function checkMode(mode) {
    if (!MODES.includes(mode)) throw new TypeError("Cơ chế ngoài tập cố định");
  }

  function sourceAt(at) {
    if (!Number.isFinite(at) || at < 0) throw new TypeError("Mốc không hợp lệ");
    let result = SOURCE[0];
    for (const entry of SOURCE) {
      if (entry.at > at) break;
      result = entry;
    }
    return result;
  }

  function makePlan(mode) {
    checkMode(mode);
    const actions = [];
    let order = 0;
    function add(at, kind, data = {}) {
      if (!Number.isInteger(at) || at < 0) throw new TypeError("Mốc không nguyên");
      if (at <= HORIZON) actions.push({ at, kind, order: order++, ...data });
    }

    for (const entry of SOURCE.slice(1)) add(entry.at, "source", { rev: entry.rev });
    if (mode === "poll") {
      let begin = 0;
      while (begin <= HORIZON) {
        add(begin, "start");
        const sampledAt = begin + LEG;
        const receivedAt = sampledAt + LEG;
        add(receivedAt, "receive", { entry: sourceAt(sampledAt), sampledAt });
        begin = receivedAt + POLL_GAP;
      }
    } else if (mode === "long") {
      let begin = 0;
      let cursor = -1;
      let guard = 0;
      while (begin <= HORIZON) {
        if (++guard > 100) throw new Error("Vượt giới hạn kế hoạch");
        add(begin, "start");
        const arrivedAt = begin + LEG;
        let chosen = sourceAt(arrivedAt);
        let releasedAt = arrivedAt;
        if (chosen.rev <= cursor) {
          const next = SOURCE.find(entry =>
            entry.rev > cursor && entry.at > arrivedAt && entry.at <= arrivedAt + HOLD);
          if (next) {
            chosen = next;
            releasedAt = next.at;
          } else {
            chosen = null;
            releasedAt = arrivedAt + HOLD;
          }
        }
        const receivedAt = releasedAt + LEG;
        if (receivedAt > HORIZON) break;
        add(receivedAt, "receive", { entry: chosen, sampledAt: releasedAt });
        if (chosen !== null) cursor = chosen.rev;
        begin = receivedAt;
      }
    } else {
      add(0, "start");
      add(2 * LEG, "open");
      add(2 * LEG, "receive", { entry: sourceAt(LEG), sampledAt: LEG });
      for (const entry of SOURCE.slice(1)) {
        add(entry.at + LEG, "receive", { entry, sampledAt: entry.at });
      }
    }
    add(HORIZON, "end");
    const priority = { source: 0, open: 1, receive: 2, start: 3, end: 4 };
    actions.sort((a, b) =>
      a.at - b.at || priority[a.kind] - priority[b.kind] || a.order - b.order);
    return actions;
  }

  function validEntry(value) {
    return value !== null && typeof value === "object" &&
      value.courseId === "dom-101" && Number.isInteger(value.rev) &&
      value.rev >= 0 && value.rev <= 4 && Number.isInteger(value.seats) &&
      value.seats >= 8 && value.seats <= 12 &&
      SOURCE[value.rev].seats === value.seats &&
      SOURCE[value.rev].at === value.at;
  }

  function createSimulation(mode) {
    checkMode(mode);
    const plan = makePlan(mode);
    let index = 0;
    let now = 0;
    let done = false;
    let starts = 0;
    let receipts = 0;
    let emptyReplies = 0;
    let stateMessages = 0;
    let current = null;
    const observed = [];
    const log = [];

    function apply(action) {
      if (action.kind === "source") {
        log.push(now + " ms: nguồn đổi sang v" + action.rev);
      } else if (action.kind === "start") {
        starts++;
        log.push(now + " ms: bắt đầu lượt logic " + starts);
      } else if (action.kind === "open") {
        log.push(now + " ms: phiên mô hình đã mở");
      } else if (action.kind === "receive") {
        receipts++;
        if (action.entry === null) {
          emptyReplies++;
          log.push(now + " ms: hết thời hạn giữ, không có trạng thái mới");
          return;
        }
        if (!validEntry(action.entry)) throw new TypeError("Ảnh chụp ngoài hợp đồng");
        stateMessages++;
        const entry = action.entry;
        if (current && entry.rev <= current.rev) {
          log.push(now + " ms: bỏ ảnh chụp không mới v" + entry.rev);
          return;
        }
        current = { ...entry };
        observed.push({
          rev: entry.rev,
          changedAt: entry.at,
          receivedAt: now,
          lag: now - entry.at
        });
        log.push(now + " ms: nhận v" + entry.rev + ", còn " + entry.seats + " chỗ");
      } else if (action.kind === "end") {
        done = true;
        log.push(now + " ms: hết cửa sổ quan sát; không suy ra nguồn đã đóng");
      } else {
        throw new TypeError("Loại hành động không hợp lệ");
      }
    }

    function snapshot() {
      const seen = new Set(observed.map(row => row.rev));
      const latencies = observed.filter(row => row.rev > 0).map(row => row.lag);
      return {
        mode, now, done, starts, receipts, emptyReplies, stateMessages,
        current: current === null ? null : { ...current },
        observed: observed.map(row => ({ ...row })),
        unseen: SOURCE.filter(entry => entry.rev > 0 && entry.at <= now && !seen.has(entry.rev))
          .map(entry => entry.rev),
        maxObservedLag: latencies.length ? Math.max(...latencies) : null,
        pendingRequests: mode === "poll" || mode === "long" ? starts - receipts : null,
        log: log.slice()
      };
    }

    function step() {
      if (done) return snapshot();
      if (index >= plan.length) throw new Error("Kế hoạch thiếu mốc kết thúc");
      now = plan[index].at;
      while (index < plan.length && plan[index].at === now) apply(plan[index++]);
      return snapshot();
    }

    return Object.freeze({ step, snapshot });
  }

  function runAll(mode) {
    const simulation = createSimulation(mode);
    let value = simulation.snapshot();
    let guard = 0;
    while (!value.done) {
      if (++guard > 100) throw new Error("Vượt số mốc cho phép");
      value = simulation.step();
    }
    return value;
  }

  function runChecks() {
    let passed = 0;
    function check(condition, label) {
      if (!condition) throw new Error(label);
      passed++;
    }
    const poll = runAll("poll");
    const long = runAll("long");
    const sse = runAll("sse");
    const ws = runAll("ws");
    check(poll.starts === 4 && poll.receipts === 4, "Polling có 4 lượt");
    check(poll.observed.map(row => row.rev).join() === "0,1,3,4", "Polling gộp v2");
    check(poll.unseen.join() === "2", "v2 chưa từng hiển thị");
    check(poll.maxObservedLag === 2100, "Độ trễ lớn nhất đã quan sát");
    check(long.starts === 7 && long.receipts === 6, "Long polling có lượt còn chờ");
    check(long.emptyReplies === 1 && long.pendingRequests === 1, "Timeout giữ và pending");
    check(long.observed.map(row => row.rev).join() === "0,1,2,3,4", "Long nhận các ảnh chụp");
    check(long.maxObservedLag === 200, "v3 tới sau khoảng giữa hai lượt");
    check(sse.starts === 1 && sse.stateMessages === 5, "SSE mô hình");
    check(ws.starts === 1 && ws.stateMessages === 5, "WebSocket mô hình");
    check(sse.maxObservedLag === 100 && ws.maxObservedLag === 100, "Lịch push giống nhau");
    check(sse.unseen.length === 0 && ws.unseen.length === 0, "Không bỏ bản trong fixture");
    for (const mode of MODES) {
      const final = runAll(mode);
      check(final.now === HORIZON && final.current.rev === 4, mode + " kết thúc v4");
      const sim = createSimulation(mode);
      const before = sim.snapshot();
      check(before.current === null && !before.done, mode + " chưa có dữ liệu không phải empty");
      const after = sim.step();
      after.log.push("không được sửa nội bộ");
      check(!sim.snapshot().log.includes("không được sửa nội bộ"), mode + " snapshot độc lập");
    }
    let rejected = false;
    try { createSimulation("other"); } catch (error) { rejected = error instanceof TypeError; }
    check(rejected, "Từ chối cơ chế ngoài tập");
    return { passed };
  }

  const el = id => document.getElementById(id);
  const mode = el("mode");
  const status = el("status");
  const client = el("client");
  const metrics = el("metrics");
  const body = el("observed");
  const log = el("log");
  const next = el("next");
  const all = el("all");
  const testResult = el("test-result");
  let simulation;

  function render(value) {
    status.textContent = value.done
      ? "Đã tới 8.000 ms mô phỏng. Không có phép đo mạng."
      : "Đang ở " + value.now + " ms mô phỏng. Bấm Tiến để đi tới mốc tiếp.";
    client.textContent = value.current === null
      ? "Chưa nhận được ảnh chụp nào; chưa kết luận số chỗ."
      : "DOM — v" + value.current.rev + ": " + value.current.seats +
        " chỗ theo ảnh chụp đã nhận, không phải bảo đảm đặt chỗ.";
    metrics.textContent = JSON.stringify({
      starts: value.starts,
      receipts: value.receipts,
      stateMessages: value.stateMessages,
      emptyReplies: value.emptyReplies,
      pendingRequests: value.pendingRequests,
      unseenRevisionsSoFar: value.unseen,
      maxObservedLagMs: value.maxObservedLag
    }, null, 2);
    const rows = value.observed.map(row => {
      const tr = document.createElement("tr");
      for (const text of [
        "v" + row.rev,
        row.changedAt + " ms",
        row.receivedAt + " ms",
        row.rev === 0 ? "Ảnh chụp ban đầu" : row.lag + " ms"
      ]) {
        const td = document.createElement("td");
        td.textContent = text;
        tr.append(td);
      }
      return tr;
    });
    body.replaceChildren(...rows);
    log.textContent = value.log.join("\n");
    next.disabled = value.done;
    all.disabled = value.done;
  }

  function begin() {
    simulation = createSimulation(mode.value);
    testResult.textContent = "";
    render(simulation.snapshot());
  }

  mode.addEventListener("change", begin);
  el("reset").addEventListener("click", begin);
  next.addEventListener("click", () => render(simulation.step()));
  all.addEventListener("click", () => {
    let value = simulation.snapshot();
    let guard = 0;
    while (!value.done) {
      if (++guard > 100) throw new Error("Vượt số mốc giao diện");
      value = simulation.step();
    }
    render(value);
  });
  el("test").addEventListener("click", () => {
    try {
      testResult.textContent = runChecks().passed + " điều kiện mô hình đạt; không phải test trình duyệt.";
    } catch (error) {
      testResult.textContent = "Tự kiểm thất bại: " + error.message;
    }
  });

  globalThis.RealtimeChoiceLab = Object.freeze({ createSimulation, runAll, runChecks });
  begin();
})();
</script>
</body>
</html>
```

### 5.1. Đi từ khởi tạo tới kết quả cuối

Lúc tạo lại, chưa có ảnh chụp ở client. Đây không phải là trạng thái “0 chỗ”. Lần Tiến đầu tiên xử lý mốc 0: bắt đầu một lượt logic. Ảnh chụp đầu tiên chỉ được nhận ở 200 ms.

Những hành động cùng mốc được xử lý chung. Trong mô hình, thay đổi nguồn ở một mốc được ghi trước khi in các hành động nhận cùng mốc. Bản thân snapshot phản hồi đã được chọn theo thời điểm nguồn tương ứng, không phải đọc lại trạng thái “hiện tại” vào lúc render.

Các hàm `sourceAt` và `makePlan` cố ý biết toàn bộ lịch nguồn hữu hạn. Đó là đặc quyền của bộ tạo dữ kiện, không phải tri thức client thật có thể có về tương lai. Không đưa cách dựng plan này vào adapter gọi dịch vụ.

### 5.2. Vì sao tách kế hoạch, consumer và DOM?

- `makePlan` định nghĩa giả định thời gian của mỗi cơ chế.
- `createSimulation` tiêu thụ hành động, đếm chỉ số và nhận ảnh chụp mới hơn.
- `render` chỉ trình bày snapshot độc lập.

Nhờ vậy có thể hỏi “long polling có một yêu cầu chưa trả lời không?” mà không phải nhìn spinner. Cũng có thể kiểm tra giao diện không nhầm `null` thành 0 chỗ mà không cần giả vờ đã mở một socket.

Trả bản sao ở `snapshot()` ngăn mã hiển thị vô tình sửa nhật ký hay con số bên trong. Đây là sự tách quyền sở hữu dữ liệu trong chương trình mẫu, không phải hàng rào bảo mật cho mã tùy ý cùng trang.

### 5.3. Những giới hạn cố ý

Mô hình không có mất gói, mất kết nối, HTTP cache, proxy buffering, backpressure, trình duyệt nền, tải CPU hoặc nguồn có nhiều bản ghi. Nó cũng không kiểm thử parser SSE, WebSocket handshake hay thuật toán Fetch.

`validEntry` chỉ bảo vệ hợp đồng nhỏ của fixture. Việc hàm này nhận một bản ghi không chứng minh một dịch vụ thật đã xác thực quyền, giữ độ mới hay có cùng tập dữ liệu.

Các nút có nhãn, vùng trạng thái và focus style giúp thiết kế dễ thao tác. Chúng chưa phải bằng chứng đã thử bàn phím hay công nghệ hỗ trợ trong trình duyệt thật.

## 6. Đọc kết quả theo hành trình

Chạy Tự kiểm logic trước. Với bản gốc, hàm trả **25 điều kiện**. Sau đó chọn từng cơ chế và bấm Tới 8.000 ms.

| Chế độ | starts | receipts | stateMessages | emptyReplies | Pending cuối cửa sổ | Phiên bản từng nhận |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Polling | 4 | 4 | 4 | 0 | 0 | 0, 1, 3, 4 |
| Long polling | 7 | 6 | 5 | 1 | 1 | 0, 1, 2, 3, 4 |
| SSE mô hình | 1 | 5 | 5 | 0 | Không dùng chỉ số request này | 0, 1, 2, 3, 4 |
| WebSocket mô hình | 1 | 5 | 5 | 0 | Không dùng chỉ số request này | 0, 1, 2, 3, 4 |

**Đừng so 4 và 1 như số kết nối TCP.** Cột starts đếm hai loại đối tượng logic khác nhau đã được định nghĩa. Bảng chỉ giúp giải thích lịch nhận của ví dụ.

### 6.1. Polling nhận chậm nhưng không nhất thiết làm sai

Các phản hồi tới ở 200, 2.400, 4.600, 6.800 ms. Chúng mang v0, v1, v3, v4.

Ở 2.400 ms, nguồn vừa chuyển v2, nhưng phản hồi đang tới đã lấy mẫu ở 2.300 ms, nên nó vẫn là v1. Không được “sửa cho kịp” bằng cách thay nội dung phản hồi theo nguồn ở lúc render.

v2 chưa từng được hiển thị. Độ trễ đã quan sát của v1 là 1.500 ms, v3 là 2.100 ms, v4 là 700 ms. **2.100 ms không phải cận trên cho mọi trường hợp polling**; nó là số lớn nhất trong ba phiên bản có mặt ở fixture này.

Nếu mục tiêu là nhật ký đầy đủ thì hợp đồng ảnh chụp đã không phù hợp ngay từ đầu. Đổi kênh mà giữ hợp đồng dữ liệu mơ hồ chưa sửa được vấn đề ấy.

### 6.2. Long polling có khoảng giữa hai yêu cầu

v2 được nhận ở 2.500 ms. Lượt tiếp bắt đầu ngay, tới nguồn ở 2.600 ms; khi ấy v3 đã xuất hiện từ 2.500 ms. Nguồn trả v3 và client nhận ở 2.700 ms.

Đó là lý do v3 có độ trễ 200 ms, không phải 100 ms như các thay đổi khác của chế độ này.

Lượt tới nguồn ở 2.800 ms hết giữ ở 5.800 ms, phản hồi không đổi tới ở 5.900 ms. Đây là **kết quả hết thời hạn giữ do hợp đồng mô hình**, không phải bằng chứng lỗi mạng. Lượt bắt đầu ở 6.200 ms vẫn chờ khi hết cửa sổ 8.000 ms. Cửa sổ quan sát dừng không có nghĩa là nguồn đã tự đóng yêu cầu.

### 6.3. SSE và WebSocket bằng nhau trong bài

Cả hai nhận v1 ở 1.000, v2 ở 2.500, v3 ở 2.600 và v4 ở 6.200 ms. Không có thao tác gửi lên, payload nhị phân hay mất phiên trong mô hình để phân biệt chi phí/khả năng của chúng.

Kết luận đúng là **cùng giả định đường giao thì cùng lịch nhận**, không phải hai giao thức luôn có hiệu năng như nhau.

### 6.4. Đổi lựa chọn không để số liệu cũ giả làm kết quả mới

Chạy Polling tới cuối rồi chọn Long polling. Giao diện phải lập tức trở về “Chưa nhận được ảnh chụp nào”, chỉ số 0 và nhật ký trống.

Ở đây không cần hủy tác vụ nền vì không có tác vụ nào tự chạy. Nếu chuyển sang kênh thật, thay cơ chế hoặc tháo trang phải có chủ sở hữu dừng/hủy và ngăn callback cũ công bố kết quả vào màn hình mới.

## 7. Từ mô hình tới một thiết kế có thể vận hành

Phần này là danh sách quyết định cần làm, không phải tuyên bố rằng demo đã triển khai chúng.

### 7.1. Chốt tài nguyên hiện tại trước khi áp dụng cập nhật

Một ảnh chụp có thể trả về sau khi người dùng đã chuyển lớp. Một phiên bản dữ liệu mới hơn không tự có quyền cập nhật lớp khác. Cần gắn nguồn dữ liệu với ý định đang hiển thị, và chỉ commit khi quyền sở hữu ấy còn đúng.

Điều này áp dụng cho cả bốn lựa chọn. Một callback từ phiên WebSocket cũ không tự trở nên hợp lệ chỉ vì thông điệp có ID lớn.

### 7.2. Tách trạng thái kênh khỏi trạng thái dữ liệu

Giao diện có thể đồng thời có “ảnh chụp v4 đã nhận” và “kênh đang ngắt”. Nếu chỉ có boolean `connected`, renderer không biết nên ghi “chưa có dữ liệu”, “đang dùng dữ liệu cũ” hay “không thể tiếp tục”.

Một mô hình sản phẩm nên định nghĩa tối thiểu:

- Chưa có ảnh chụp.
- Đang đọc/đang thiết lập.
- Có ảnh chụp đã xác nhận.
- Đang cần đối chiếu lại.
- Đã dừng vì người dùng hoặc vì trang không còn sở hữu tác vụ.

Không dùng màu xanh của biểu tượng kết nối làm bằng chứng số chỗ vẫn còn đúng ở thời điểm người dùng quyết định.

### 7.3. Phục hồi là hợp đồng dữ liệu, không chỉ mở lại kênh

Sau một khoảng không nhận được dữ liệu, sản phẩm phải biết có thể tiếp nối từ cursor hay cần đọc lại ảnh chụp. Nếu chỉ giữ trạng thái cuối cùng, giao diện không nên tự dựng lịch sử các thay đổi mà nó không có.

Với feed giữ từng sự kiện, cần nói rõ phạm vi giữ, cách nhận ra khoảng thiếu và cách xử lý bản lặp. Với bảng số chỗ, đọc lại một ảnh chụp mới có thể đủ. Cả hai đều là quyết định hợp đồng; demo không cài đặt bộ khôi phục.

### 7.4. Đừng mở nhiều vòng nhận cho cùng một mục đích

Một thành phần có thể được tạo, hủy rồi tạo lại. Trước khi nối kênh thật, cần kiểm tra:

- Một chủ sở hữu có tạo đồng thời nhiều vòng polling không?
- Có dọn tác vụ/handler khi rời trang không?
- Lượt tái lập có giới hạn và tôn trọng tín hiệu dừng không?
- Có ghi số liệu ở đúng lớp: lần thử, phiên mở, sự kiện nhận, lần commit?

Không suy bộ đếm từ tên hàm. Chỉ số “messages = 5” trong demo không phải số byte hoặc số lần hệ điều hành thức dậy.

## Lỗi thường gặp và cách sửa

### Chọn WebSocket vì “thời gian thực thì phải dùng”

**Biểu hiện:** bài toán chỉ cần số chỗ mới nhất nhưng thiết kế phải quản lý thêm giao thức gửi lên, trạng thái phiên và xác nhận.

**Nguyên nhân / hệ quả:** suy khả năng hai chiều từ nhãn sản phẩm, làm tăng trách nhiệm vận hành mà chưa có nhu cầu sử dụng.

**Cách sửa:** liệt kê luồng dữ liệu thật sự cần hai chiều liên tục. Nếu danh sách rỗng, đặt SSE hoặc polling cạnh nó để so bằng yêu cầu cụ thể.

### Coi long polling là SSE đổi tên

**Biểu hiện:** không có kế hoạch gửi yêu cầu kế tiếp hoặc không biết ý nghĩa timeout giữ.

**Nguyên nhân / hệ quả:** coi phản hồi hữu hạn là một luồng liên tục nên bỏ sót khoảng tiếp nối và phiên bản xuất hiện giữa hai lượt.

**Cách sửa:** vẽ từng cặp bắt đầu–trả lời và đánh dấu khoảng giữa hai lượt. Long polling kết thúc một phản hồi rồi mới tiếp tục lượt khác.

### Gộp “không có cập nhật” với “0 chỗ”

**Biểu hiện:** timeout giữ hoặc trạng thái trước phản hồi đầu tiên xóa con số thành 0.

**Nguyên nhân / hệ quả:** dùng cùng một giá trị số cho việc chưa biết dữ liệu và giá trị nghiệp vụ, khiến người đọc tưởng lớp đã hết chỗ.

**Cách sửa:** giữ các trạng thái riêng: chưa biết, có ảnh chụp và không có thay đổi. Chỉ dữ liệu hợp lệ mới được diễn giải thành số chỗ.

### Đếm mỗi poll thành một TCP handshake

**Biểu hiện:** bảng chi phí được tính từ số `starts` mà không đo hạ tầng.

**Nguyên nhân / hệ quả:** đồng nhất đơn vị ứng dụng với đơn vị vận chuyển; ước tính chi phí từ đó không có số đo hỗ trợ.

**Cách sửa:** ghi rõ lớp của từng bộ đếm. HTTP request, stream, phiên ứng dụng và kết nối vận chuyển không phải cùng đơn vị.

### Dùng khoảng polling làm lời hứa độ mới tuyệt đối

**Biểu hiện:** đặt khoảng chờ 2 giây rồi viết “dữ liệu luôn trễ tối đa 2 giây”.

**Nguyên nhân / hệ quả:** bỏ qua thời gian lấy mẫu và đường đi/về; giao diện có thể trễ hơn nhãn độ mới đã hứa.

**Cách sửa:** tính cả thời gian lượt trước, chờ và phản hồi; xác định vị trí lấy mẫu. Demo đã có v3 trễ 2.100 ms dù khoảng chờ là 2.000 ms.

### Tưởng có cursor là tự giữ đủ lịch sử

**Biểu hiện:** client reconnect và hiển thị đã đồng bộ mà không biết nguồn có còn dữ liệu tiếp nối hay không.

**Nguyên nhân / hệ quả:** coi định danh tiếp nối là kho lịch sử; kết nối lại có thể thành công trong khi dữ liệu ứng dụng vẫn thiếu.

**Cách sửa:** chốt hợp đồng replay/ảnh chụp và cách biểu diễn khoảng thiếu. Một giá trị ID chỉ có ích khi hai bên hiểu cùng ý nghĩa.

### Báo “SSE nhanh hơn” từ mô hình của chính mình

**Biểu hiện:** dùng số 100 ms gán sẵn để kết luận về sản phẩm thực.

**Nguyên nhân / hệ quả:** dùng đầu vào mình gán để chứng minh kết luận về hệ thống khác, biến mô hình giải thích thành benchmark không tồn tại.

**Cách sửa:** nói đúng đó là giả định mô phỏng. Đo độc lập trên môi trường được phép trước một quyết định hiệu năng.

### Gọi Tới cuối rồi cho rằng đã kiểm thử vòng đời nền

**Biểu hiện:** báo rằng hủy timer, mất kết nối, reconnect hoặc bfcache đã đạt.

**Nguyên nhân / hệ quả:** nút chỉ tiêu thụ một kế hoạch dựng sẵn; nó không đi qua các cơ chế nền đang được tuyên bố là đã thử.

**Cách sửa:** nhớ demo không có timer và kết nối thật. Muốn đánh giá các phần đó phải có thiết kế kiểm thử riêng với bằng chứng tương ứng.

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao HTML gốc. Không nối mạng, không thay dữ liệu giả bằng endpoint hoặc tài khoản thật. Phân biệt kết quả dự đoán trên giấy với phép kiểm đã chạy.

### Bài 1. Đọc một mốc, không nhìn trước kết quả cuối

Chọn Polling, tiến tới mốc 2.400 ms. Ghi:

1. Phiên bản ở nguồn tại mốc đó.
2. Phiên bản client đang hiển thị.
3. Thời điểm phản hồi đang nhận đã lấy mẫu.
4. Có thể kết luận “nguồn vừa trả sai” không?

Đầu ra là bốn dòng giải thích có thời điểm, không chỉ là hai số phiên bản.

### Bài 2. Giảm khoảng chờ polling

Trong bản sao riêng, đổi `POLL_GAP` từ 2.000 thành 1.000. Không đổi hằng khác. Tính trước số lượt bắt đầu và các phiên bản từng nhận khi tới 8.000 ms.

Viết một kiểm tra dùng `RealtimeChoiceLab.runAll("poll")`. Không giữ nguyên kỳ vọng “4 lượt” của bộ tự kiểm gốc rồi coi việc nó báo lỗi là lỗi của mô hình. Bộ gốc đang kiểm dữ kiện gốc.

### Bài 3. Xác nhận snapshot không bị sửa từ bên ngoài

Tạo một simulation, tiến đủ để có ảnh chụp đầu. Lấy snapshot, sửa `current.seats`, thêm hàng vào `observed` và xóa `log` trong object trả ra.

Lấy snapshot mới; chứng minh ba thay đổi ngoài ấy không đi ngược vào trạng thái nội bộ. Bài này kiểm quyền sở hữu object, không kiểm giao thức.

### Bài 4. Phân biệt ảnh chụp cuối với lịch sử ở giữa

Trong bản sao riêng, không sửa danh sách SOURCE. Viết một hàm đọc kết quả Polling gốc, trả báo cáo:

```json
{
  "finalRevision": 4,
  "observedRevisions": [0, 1, 3, 4],
  "neverDisplayedRevisions": [2],
  "completeEventLog": false,
  "validLatestSnapshotAtEnd": true
}
```

Giải thích vì sao hai boolean cuối có thể khác nhau. Giới hạn “ở cuối” là ở 8.000 ms của fixture, không phải mọi thời điểm tương lai.

### Bài 5. Viết quyết định cho ba màn hình

Không sửa code. Với mỗi màn hình, viết một lựa chọn đầu tiên, một giả định làm lựa chọn đó hợp lý và một điều phải kiểm chứng trước khi vận hành:

- A: trang tổng hợp số lớp, chấp nhận trễ hàng chục giây, chỉ cần ảnh chụp.
- B: thông báo trạng thái khóa học một chiều, người học đang ngồi chờ, cần phản ánh thay đổi sớm.
- C: phiên làm việc có trao đổi thông điệp hai chiều liên tục.

Không trả lời bằng bảng xếp hạng “nhanh nhất”. Chỉ ra nếu yêu cầu giữ từng sự kiện sẽ buộc thay đổi cả hợp đồng dữ liệu.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải cho cả năm bài thực hành</summary>

### Bài 1

Nguồn đã là v2 ở 2.400 ms. Client nhận v1, được lấy mẫu ở 2.300 ms, khi yêu cầu tới nguồn. Một chiều về mất 100 ms theo giả định. Không có bằng chứng nguồn trả sai: phản hồi phù hợp snapshot lúc lấy mẫu.

### Bài 2

Các lượt bắt đầu ở 0, 1.200, 2.400, 3.600, 4.800, 6.000 và 7.200 ms: **7 lượt**. Phản hồi tương ứng tới sau 200 ms. Các phiên bản từng nhận vẫn là 0, 1, 3, 4; v2 vẫn bị gộp trong dữ kiện này.

Yêu cầu bắt đầu 2.400 ms lấy mẫu 2.500 ms và nhận 2.600 ms nên đã thấy v3. Giảm khoảng chờ không tự biến ảnh chụp thành nhật ký.

```javascript
const result = RealtimeChoiceLab.runAll("poll"); // Bản sao có POLL_GAP = 1000.
console.assert(result.starts === 7, "Có 7 lượt bắt đầu");
console.assert(result.observed.map(row => row.rev).join() === "0,1,3,4",
  "Ảnh chụp vẫn gộp v2");
console.assert(result.current.rev === 4 && result.current.seats === 8,
  "Kết quả cuối vẫn là v4");
```

### Bài 3

Có thể đặt đoạn sau sau script demo hoặc chạy trong ngữ cảnh cùng trang, nơi `RealtimeChoiceLab` đã được gắn lên `globalThis`:

```javascript
const sim = RealtimeChoiceLab.createSimulation("poll");
sim.step(); // 0 ms: bắt đầu.
sim.step(); // 200 ms: nhận v0.
const outside = sim.snapshot();
outside.current.seats = 999;
outside.observed.push({ rev: 99 });
outside.log.length = 0;
const internal = sim.snapshot();
console.assert(internal.current.seats === 12, "Ảnh chụp nội bộ còn đúng");
console.assert(internal.observed.length === 1, "Không thêm được quan sát giả");
console.assert(internal.log.length > 0, "Nhật ký nội bộ không bị xóa");
```

Mảng `observed` cũng trả từng row mới; nếu chỉ sao chép mảng mà giữ chung row, sửa row vẫn có thể làm rò quyền sở hữu.

### Bài 4

```javascript
const final = RealtimeChoiceLab.runAll("poll");
const report = {
  finalRevision: final.current.rev,
  observedRevisions: final.observed.map(row => row.rev),
  neverDisplayedRevisions: final.unseen,
  completeEventLog: final.unseen.length === 0,
  validLatestSnapshotAtEnd: final.done && final.current.rev === 4
};
console.assert(JSON.stringify(report) === JSON.stringify({
  finalRevision: 4,
  observedRevisions: [0, 1, 3, 4],
  neverDisplayedRevisions: [2],
  completeEventLog: false,
  validLatestSnapshotAtEnd: true
}), "Phân biệt ảnh chụp cuối với nhật ký đầy đủ");
```

Để trả đúng báo cáo từ một hàm, có thể dùng biến thể đầy đủ sau. Hàm chỉ nhận snapshot cuối của fixture, không gọi kênh hoặc đọc dữ liệu ngoài:

```javascript
function buildSnapshotReport(final) {
  return {
    finalRevision: final.current === null ? null : final.current.rev,
    observedRevisions: final.observed.map(row => row.rev),
    neverDisplayedRevisions: final.unseen.slice(),
    completeEventLog: final.unseen.length === 0,
    validLatestSnapshotAtEnd: final.done && final.now === 8000 &&
      final.current !== null && final.current.rev === 4
  };
}
const snapshotReport = buildSnapshotReport(RealtimeChoiceLab.runAll("poll"));
console.assert(snapshotReport.completeEventLog === false &&
  snapshotReport.validLatestSnapshotAtEnd === true &&
  snapshotReport.neverDisplayedRevisions.join() === "2",
  "Ảnh chụp cuối không thay thế lịch sử");
```

Boolean về ảnh chụp dùng tri thức cố định “nguồn cuối là v4” của fixture. Client thật cần bằng chứng phiên bản/độ mới theo hợp đồng của nguồn, không thể đoán giá trị ấy.

### Bài 5

Một bộ lựa chọn hợp lý là A bắt đầu từ polling tuần tự, B thử SSE, C đánh giá WebSocket. A dựa vào độ cũ cho phép; B dựa vào thông báo xuống một chiều; C dựa vào nhu cầu hai chiều thường xuyên.

Điều phải kiểm chứng có thể là chính sách cache/độ cũ ở A, buffering và tiếp nối ở B, hợp đồng thông điệp và giới hạn hàng đợi ở C. Nếu hạ tầng đã có long polling được vận hành tốt, đó cũng là ứng viên đáng đánh giá chứ không phải lựa chọn “sai thời đại”.

Không có một lựa chọn độc nhất khi thiếu số liệu. Điểm quan trọng là lý do có thể kiểm chứng và kế hoạch đối chiếu lại khi giả định thay đổi.

</details>

## Câu hỏi tự kiểm tra

1. Một kết nối đang mở có đủ để gắn nhãn “dữ liệu mới nhất” cho con số đang hiển thị không? Vì sao?
2. `Last-Event-ID` có bảo đảm nguồn còn giữ đủ dữ liệu để phát tiếp và ứng dụng đã áp dụng thành công từng sự kiện không?
3. Một phản hồi long polling hết thời hạn giữ mà không có cập nhật có cùng nghĩa với lỗi vận chuyển không?
4. Vì sao cần tách `starts`, `receipts` và lần commit thay vì chỉ có một bộ đếm “số kết nối”?
5. Nếu ứng dụng chỉ cần ảnh chụp mới nhất, việc không hiển thị một phiên bản trung gian có tự động là lỗi không? Yêu cầu nào làm kết luận đổi khác?
6. `bufferedAmount` đã giảm hoặc `send()` đã trả về có chứng minh bên nhận đã chấp thuận một thay đổi nghiệp vụ không?

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. **Không.** Trạng thái kênh không ghi thay điều kiện độ mới, phiên bản và quyền sở hữu của dữ liệu. Trang có thể giữ ảnh chụp cũ khi kênh vừa mở lại; cần hợp đồng đối chiếu trước khi gắn nhãn.
2. **Không.** ID tiếp nối ở lớp luồng không tự tạo kho lưu của nguồn và không phải xác nhận commit nghiệp vụ của consumer. Nguồn phải có chính sách phát tiếp hoặc snapshot; consumer vẫn cần kiểm tra và áp dụng dữ liệu.
3. **Không.** Trong hợp đồng bài, đó là phản hồi hợp lệ không có trạng thái mới; nó tăng `emptyReplies` nhưng không thay số chỗ. Lỗi vận chuyển là một nhánh khác mà mô hình này không cài.
4. Vì chúng mô tả các bước khác nhau: khởi động, nhận và công bố dữ liệu có thể không cùng số lượng. Hơn nữa `starts` của một phiên dài và của yêu cầu ngắn không cùng đối tượng đếm, nên ghép thành số kết nối vận chuyển sẽ làm mất ý nghĩa.
5. **Không tự động.** Một ảnh chụp đúng tại thời điểm hợp đồng yêu cầu có thể bỏ trạng thái trung gian. Nếu cần nhật ký đủ từng sự kiện, phải đổi hợp đồng dữ liệu và phục hồi, không chỉ đổi tên kênh.
6. **Không.** Đây là quan sát việc gửi/xếp hàng ở API, không phải biên nhận nghiệp vụ. Ứng dụng cần một hợp đồng phản hồi xác nhận riêng nếu muốn đưa ra kết luận ấy.

</details>

## Kiểm chứng đúng lớp

Hàm `runChecks` là kiểm thử logic mô hình. Nó kiểm kế hoạch, bộ đếm, nhận ảnh chụp và bản sao trạng thái. Khi chạy trong Node với DOM shim, kết quả chỉ bổ sung bằng chứng cho logic/render đã được mô phỏng.

Nó không chứng minh:

- Có HTTP request hoặc phiên SSE/WebSocket thực sự được mở.
- Proxy, trình duyệt hay máy chủ giữ/chuyển dữ liệu đúng giả định.
- Mọi phím, focus, vùng thông báo và công nghệ hỗ trợ hoạt động phù hợp.
- Bộ nhớ, pin hoặc độ trễ của một hệ thống thực đã được đo.
- Kênh tự phục hồi sau lỗi mà không thiếu hoặc lặp dữ liệu.

Nếu chỉ đọc mã hoặc chạy harness, ghi đúng là kiểm tra cấu trúc/logic. Nếu cần chứng minh một hành vi native, phải lưu kịch bản, môi trường, quan sát và giới hạn của phép thử ấy. Không điền “đạt” cho phần chưa thực hiện.

## Checklist trước khi xuất bản

- [ ] Ghi rõ màn hình cần ảnh chụp mới nhất hay từng sự kiện và độ cũ cho phép.
- [ ] Nêu được luồng lên cần hai chiều liên tục, hoặc ghi không có thay vì mặc định chọn WebSocket.
- [ ] Phân biệt phản hồi long polling hữu hạn với luồng sự kiện SSE.
- [ ] Giữ đúng năm ảnh chụp, cửa sổ 8.000 ms và thời điểm lấy mẫu của fixture.
- [ ] Polling gốc nhận `0,1,3,4`; không âm thầm chèn v2 vào dữ liệu client.
- [ ] Trước dữ liệu đầu, UI ghi chưa biết và không thay bằng 0 chỗ.
- [ ] Long polling cuối cửa sổ có một lượt pending; không mô tả thành nguồn đã đóng.
- [ ] Bộ đếm ghi đúng lớp; không đổi `starts` thành TCP handshake hay chi phí byte.
- [ ] Đổi chế độ hoặc tạo lại xóa ảnh chụp, bộ đếm và nhật ký cũ trong UI.
- [ ] Nêu riêng yêu cầu ID/tiếp nối/snapshot và chủ sở hữu dừng nhận trước khi nối kênh thực.
- [ ] Giữ demo không có thao tác gửi mạng/timer thật và không thay dữ kiện bằng tài khoản hay địa chỉ thật.
- [ ] Báo riêng logic/harness đã thử và native browser/HTTP/SSE/WebSocket/keyboard/AT/performance chưa thử.

## Chốt lại cách chọn

Trước hết chọn điều cần giữ: ảnh chụp hay từng sự kiện, một chiều hay hai chiều, độ cũ bao nhiêu là chấp nhận được. Sau đó mới chọn cơ chế và xác định ai sở hữu vòng nhận.

Trong phòng thử, polling có ít lượt ngắn hơn long polling nhưng nhận chậm và gộp v2; SSE và WebSocket có lịch giống nhau vì mô hình chỉ dùng chiều xuống. Những kết quả này giải thích giả định đã cài, không xếp hạng công nghệ.

Đường truyền chỉ là một phần. Hợp đồng dữ liệu, đối chiếu sau gián đoạn, giới hạn tài nguyên và cách giao diện nói thật về điều đang biết mới quyết định một ứng dụng thời gian thực có đáng tin hay không.

## Tài liệu tham khảo

- [RFC 6202 — Long Polling and Streaming](https://www.rfc-editor.org/rfc/rfc6202.html): mô hình polling/long polling, vấn đề thời hạn và kết nối; tài liệu Informational.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): `EventSource`, định dạng sự kiện, ID và vòng đời.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): giao thức thông điệp hai chiều và ranh giới với giao thức ứng dụng.
- [WHATWG WebSockets](https://websockets.spec.whatwg.org/): API trình duyệt, trạng thái phiên và hàng đợi gửi.
