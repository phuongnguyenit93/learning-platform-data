# Heartbeat, timeout và phát hiện kết nối mất hiệu lực

> **Trọng tâm bài học:** Đánh giá bằng chứng heartbeat theo đúng phiên, nhịp và cửa sổ chờ, đồng thời giữ độ mới của ảnh chụp dữ liệu ở một lớp riêng. **Nguyên tắc cốt lõi:** Timeout chỉ thu hồi lời hứa quan sát cục bộ; không để echo cũ, echo muộn hoặc một nhãn transport mở khẳng định điều chưa được kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái transport, phản hồi heartbeat và độ mới của dữ liệu nghiệp vụ.
- Giải thích vì sao Ping/Pong của giao thức WebSocket không phải một phương thức ping của đối tượng WebSocket trong JavaScript trình duyệt.
- Thiết kế cửa sổ chờ dựa trên mốc thời gian, không dựa trên số lần callback đã chạy.
- Từ chối echo quá hạn, echo sai nhịp và callback thuộc phiên quan sát cũ.
- Tạm ngừng, tiếp tục và kết thúc quan sát mà không để công việc cũ khôi phục nhãn xanh.
- Kiểm thử các bất biến bằng đồng hồ điều khiển được, đồng thời nêu đúng phần chưa được kiểm thử trên trình duyệt và mạng thật.

Một bảng lớp học đang hiển thị “Còn 8 chỗ”. Biểu tượng kết nối vẫn xanh, nhưng con số đó đã được nhận từ trước khi người học gập máy. Khi họ mở máy lại, giao diện cần trả lời hai câu hỏi khác nhau: kênh còn phản hồi theo hợp đồng ứng dụng không, và dữ liệu đang nhìn thấy có thể được coi là hiện hành đến mức nào?

Không thể giải quyết cả hai câu bằng cách đặt một bộ đếm rồi hiện “Máy chủ đã chết” khi bộ đếm hết hạn. Bài này xây dựng một chính sách quan sát nhỏ, có thể tự kiểm chứng: gửi một nhịp ứng dụng có định danh, chỉ nhận phản hồi phù hợp trong cửa sổ chờ, hạ mức tin cậy khi thiếu bằng chứng và giữ nhãn rõ ràng cho ảnh chụp dữ liệu cũ.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết hàm, object, closure, phép so sánh số, DOM cơ bản và sự khác nhau giữa callback với thời điểm callback được gọi. Kiến thức WebSocket giúp hiểu bối cảnh, nhưng ví dụ hoàn chỉnh không mở WebSocket, EventSource hay bất kỳ kết nối nào.

Các con số trong bài là hợp đồng của phòng thử. Chúng không phải cấu hình mặc định của trình duyệt, không phải khuyến nghị dùng nguyên xi cho một sản phẩm.

## 2. Ba lớp trạng thái phải được gọi tên riêng

### 2.1. Transport đang mở không đồng nghĩa dữ liệu hiện hành

Trong API WebSocket, readyState mô tả trạng thái vòng đời của đối tượng kết nối. Một trạng thái OPEN không nói rằng truy vấn nghiệp vụ gần nhất đã hoàn thành, màn hình đang hiển thị phiên bản mới nhất, hay đường đi tới thành phần cung cấp dữ liệu vẫn đáp ứng trong ngân sách mà ứng dụng đặt ra.

Vì vậy, không nên dùng duy nhất một biến connected để vừa quyết định có được gửi, vừa quyết định dữ liệu có mới, vừa quyết định có cần yêu cầu đối chiếu lại.

Trong thiết kế của bài, giao diện luôn trình bày ba dòng độc lập:

| Dòng quan sát | Câu hỏi nó trả lời | Điều nó không chứng minh |
| --- | --- | --- |
| Transport mô phỏng | Phiên cục bộ đang được phép nhận sự kiện hay đã đóng? | Không mô tả một socket thực |
| Nhịp ứng dụng | Nhịp phù hợp gần nhất được xử lý trong cửa sổ chờ nào? | Không xác nhận mọi dịch vụ phụ thuộc đều khỏe |
| Ảnh chụp danh mục | Đã nhận phiên bản nào, vào lúc nào theo đồng hồ cục bộ? | Không biết có thay đổi mới hơn đang nằm ở nguồn |

Ba dòng có thể hợp lệ đồng thời: transport mở, nhịp đang chờ, ảnh chụp phiên bản 2 đã nhận cách đây 4.000 ms. Không có mâu thuẫn để “sửa” bằng cách ép tất cả thành xanh hoặc đỏ.

### 2.2. Heartbeat là thỏa thuận về một loại bằng chứng

Ở tầng ứng dụng, một heartbeat có thể là thông điệp nhỏ được bên nhận trả lời theo hợp đồng. Ví dụ đóng của bài dùng:

```json
{
  "type": "lesson-beat",
  "session": 1,
  "seq": 2
}
```

Echo tương ứng có type là lesson-echo và giữ cùng session, seq. Hai số này dùng để ghép yêu cầu quan sát với phản hồi, không phải thông tin xác thực, khóa truy cập hay chứng cứ phân quyền.

Một echo phù hợp chỉ có ý nghĩa trong phạm vi thỏa thuận đã đặt ra. Nếu thành phần trả echo không đọc kho danh mục, echo không chứng minh kho danh mục còn mới. Nếu echo được tạo ở một lớp trung gian, nó chỉ cho bằng chứng về đường đi tới lớp đó. Đó là câu hỏi kiến trúc cần làm rõ, không phải điều client tự suy từ tên heartbeat.

### 2.3. Ping/Pong giao thức và thông điệp ứng dụng khác nhau

RFC 6455 định nghĩa Ping và Pong là control frame của WebSocket. WHATWG WebSockets nói rõ các frame đó không được phơi ra trong API JavaScript này. Vì thế, ứng dụng trình duyệt không được giả định có socket.ping() hoặc sự kiện pong như ở một số thư viện phía máy chủ. [WHATWG: Ping and Pong frames](https://websockets.spec.whatwg.org/#ping-and-pong-frames), [RFC 6455, mục 5.5.2–5.5.3](https://www.rfc-editor.org/rfc/rfc6455.html#section-5.5.2).

Gửi một chuỗi có chữ ping qua send là gửi dữ liệu ứng dụng. Nó không tự biến thành control frame và không tự được đầu kia trả lời theo ý ứng dụng. Trong bài, tên lesson-beat cố ý khác để không đánh tráo hai lớp.

Bài không triển khai frame, handshake hay server. Phần thực hành chỉ kiểm tra quyết định của bộ quan sát khi nhận các object nhỏ tại chỗ.

## 3. Hết thời gian chờ là kết luận cục bộ

### 3.1. Phân biệt điều quan sát được với nguyên nhân phỏng đoán

Khi hết cửa sổ chờ, client có thể nói:

> Chưa xử lý được echo phù hợp trong cửa sổ mà màn hình này cho phép.

Từ đó có thể hạ nhãn tin cậy và mời người dùng đối chiếu lại. Không thể chỉ từ một timeout kết luận chính xác rằng máy chủ đã ngừng hoạt động, Wi-Fi đã mất, hay người dùng cần đổi mạng.

Những lớp có thể góp phần gây chậm gồm đường truyền, hàng đợi xử lý, lịch tác vụ của trang, trạng thái thiết bị và công việc đồng bộ trong JavaScript. Tên ngoại lệ hoặc độ trễ đơn lẻ cũng không tự chỉ ra lớp nguyên nhân.

Thông báo người học nhìn thấy nên hướng tới việc có thể làm: “Chưa xác nhận được kênh cập nhật. Số chỗ dưới đây là ảnh chụp đã nhận; hãy mở phiên quan sát mới nếu cần đối chiếu.” Không dùng nhãn chắc chắn hơn bằng chứng đang có.

### 3.2. Mốc thời gian, không phải số callback

Giả sử cửa sổ chờ là 2.000 ms. Khi bắt đầu chờ ở mốc 3.000, deadline là 5.000. Một lần kiểm tra ở 4.500 vẫn còn chờ; một lần kiểm tra ở 7.000 phải nhìn deadline 5.000 để nhận ra cửa sổ đã qua.

Không dùng cách “mỗi tick trừ 500”. Nếu có ba callback bị chậm, giá trị còn lại sẽ mô tả số callback, không còn mô tả thời gian đã trôi theo đồng hồ được chọn.

HTML không bảo đảm timer chạy chính xác theo lịch đặt trước. Vì thế, trong một triển khai thực, timer có thể giúp đánh thức phép kiểm tra, nhưng phép kiểm tra vẫn phải đọc lại thời gian và so với deadline. [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers).

### 3.3. Đồng hồ cũng có phạm vi

Đo khoảng thời gian trong cùng ngữ cảnh thường cần một đồng hồ đơn điệu, thay vì lấy hai mốc lịch rồi mặc nhiên coi hiệu của chúng không chịu chỉnh giờ hệ thống. performance.now() cung cấp mốc tương đối với time origin; không đem trực tiếp mốc đó so với timestamp của một thiết bị khác. [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/).

Phòng thử không dùng đồng hồ thật. Nó cung cấp now() trả số nguyên và advance() chỉ tiến về phía trước. Việc này giúp bài kiểm thử đi đúng vào biên 1.999 hoặc 2.000 mà không phải đợi ngoài đời, không đo độ chính xác timer và không xác nhận hành vi ngủ/thức của thiết bị.

### 3.4. Chọn quy tắc biên trước khi viết handler

Hợp đồng của bài là:

- Echo được chấp nhận khi được bộ quan sát xử lý tại t nhỏ hơn deadline.
- Tại t bằng deadline, cửa sổ đã đóng.
- Handler luôn xét hết hạn trước khi xét echo.
- Một echo được giao muộn không tự đảo trạng thái suspect thành responsive.
- Nếu callback kiểm tra chạy muộn, ghi nhận mốc phát hiện thực tế; không bịa rằng callback đã chạy đúng deadline.

Đây là chính sách của lab, không phải quy tắc WebSocket chuẩn. Một sản phẩm có thể chọn dung sai khác, nhưng phải làm nó nhất quán giữa callback timeout và callback message.

Cũng cần nhận ra giới hạn: nếu một thông điệp đến tầng mạng trước deadline nhưng JavaScript chỉ xử lý được sau đó, bộ quan sát này vẫn coi là muộn. Nó không có phép đo thời điểm nhận mạng để dùng làm ngoại lệ.

### 3.5. Đường quyết định của một lần quan sát

Sơ đồ dưới mô tả chính sách lab, không phải thuật toán của WebSocket. `echo` và `data` cũng xét hết hạn trước nhánh riêng; vì vậy thứ tự bấm nút Kiểm tra không tạo ra hai quy tắc biên khác nhau.

```mermaid
flowchart TD
  A["Nhận check, echo hoặc snapshot"] --> B["Đọc đồng hồ hợp lệ, không lùi"]
  B --> C{"Đang active và pending đã tới deadline?"}
  C -->|Có| D["Thu hồi pending, chuyển suspect"]
  C -->|Không| E{"Loại thao tác?"}
  D --> F["Không nhận echo hay snapshot để tô xanh"]
  E -->|Echo| G{"Active và khớp session, seq đang chờ?"}
  G -->|Không| H["Bỏ dữ kiện, không gia hạn"]
  G -->|Có| I["Ghi lastAckAt; hẹn nextAt; responsive"]
  E -->|Snapshot| J{"Active, đúng session, revision tăng và schema đạt?"}
  J -->|Không| H
  J -->|Có| K["Ghi ảnh và lastDataAt; không đổi pending"]
  E -->|Check| L{"Active, không pending và đã tới nextAt?"}
  L -->|Không| M["Không phát thêm nhịp"]
  L -->|Có| N{"Còn số nhịp và đủ cửa sổ đồng hồ?"}
  N -->|Không| O["Finished: kết thúc ngân sách lab"]
  N -->|Có| P["Tạo pending mới rồi gọi send giả một lần"]
  P --> Q{"Adapter giả ném lỗi?"}
  Q -->|Có| R["Thu hồi pending, suspect; không tự thử lại"]
  Q -->|Không| S["Checking; chờ thao tác tiếp theo"]
```

Nhánh responsive chỉ ghi bằng chứng vừa quan sát được. Nó không đổi revision, không xác nhận kho dữ liệu nguồn, và không ngăn tuổi bằng chứng tiếp tục tăng khi chưa có lần kiểm tra mới.

## 4. Hợp đồng của phòng thử lớp học

Màn hình có hai ảnh chụp cố định của cùng một lớp:

| Phiên bản | Số chỗ | Ý nghĩa |
| --- | ---: | --- |
| 1 | 8 | Ảnh chụp giả thứ nhất |
| 2 | 7 | Ảnh chụp giả thứ hai |

Người học tự tiến đồng hồ và tự giao echo. Không có tác vụ nền chạy khi họ ngừng thao tác.

Các giới hạn:

- Đồng hồ bắt đầu ở 0, tối đa 20.000 ms trong một thế giới thử.
- Mỗi lần tiến tối đa 5.000 ms; số phải là số nguyên không âm.
- Khoảng từ echo hợp lệ đến lần quan sát tiếp theo là 3.000 ms.
- Cửa sổ đợi một echo là 2.000 ms.
- Chỉ có tối đa một nhịp đang chờ.
- Mỗi phiên phát tối đa bốn nhịp; sau đó lab kết thúc ngân sách trình diễn, không coi đó là lỗi nguồn.
- Không phát nhịp nếu cửa sổ chờ mới vượt mốc 20.000; khi đó phase cũng là finished với lý do hết đồng hồ trình diễn.
- Tối đa ba phiên trong một thế giới; tải lại trang để tạo thế giới mới.
- Nhật ký có tối đa 12 dòng và hộp nhịp có tối đa 12 object.
- Không tự kết nối lại và không tự thử lại sau suspect.

Một phiên mới cấp session mới. Trong cùng phiên, seq tăng dần. Tạm quan sát làm mất hiệu lực pending hiện tại; tiếp tục quan sát tạo một seq mới, vì echo cũ không còn là câu trả lời cho lần chờ mới.

Các trạng thái ứng dụng:

| phase | Cách đọc |
| --- | --- |
| idle | Chưa có phiên |
| checking | Đang chờ echo phù hợp |
| responsive | Đã có echo phù hợp; chờ tới lượt quan sát kế |
| suspect | Thiếu bằng chứng trong cửa sổ, hoặc adapter giả báo lỗi gửi |
| paused | Chủ động tạm quan sát; không được gắn nhãn đang xác nhận |
| finished | Hết số nhịp hoặc không còn đủ khoảng đồng hồ để mở cửa sổ mới |
| closed | Phiên đóng theo sự kiện cục bộ |
| disposed | Bộ điều phối đã kết thúc vĩnh viễn |

“Responsive” được dịch ở giao diện thành “Có echo phù hợp gần đây”, không dịch thành “Máy chủ hoàn toàn khỏe”. Ảnh chụp vẫn có nhãn riêng kể cả khi có echo.

## 5. Ví dụ hoàn chỉnh: đồng hồ tay và hộp echo ngoại tuyến

**Hành trình nghiệm thu đầu-cuối:** từ trang mới, bấm Phiên mới → giao ảnh phiên bản 1 → +500 ms → giao echo mới nhất. Đầu ra phải tách ảnh revision 1/seats 8 nhận lúc 0 khỏi echo nhận lúc 500. Bấm +5.000 ms để phát nhịp hai tại 5.500, rồi +1.500 và +500: phase phải thành suspect tại 7.500, ảnh cũ vẫn còn với tuổi 7.500 ms. Giao echo mới nhất sau đó không được khôi phục responsive. Đây là kết quả của dữ kiện nhúng, không phải phép thử mất kết nối ngoài đời.

**Năm quyết định cần đối chiếu khi đọc mã:** một pending sở hữu một cửa sổ; session/seq thu hồi callback sai đời; view chỉ đọc; echo và snapshot ghi hai loại mốc riêng; ngân sách trình diễn dừng hữu hạn và không phát bù. Các mục 5.1–5.5 giải thích vì sao từng lựa chọn được giữ.

Lưu toàn bộ khối sau vào một tệp HTML của bạn rồi mở tệp. Tệp không nhập thư viện, không có địa chỉ dịch vụ và không gọi API gửi mạng. Nút giao echo chỉ tạo object từ hộp nhịp đã lưu trong bộ nhớ.

Muốn làm lại mọi dữ kiện, tải lại trang. Nút “Phiên mới” không đưa thời gian trở lại 0; nó giúp quan sát việc session cũ bị thu hồi ở cùng một đồng hồ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="connect-src 'none'; object-src 'none'">
  <title>Phòng thử bằng chứng heartbeat</title>
  <style>
    body { font: 16px/1.55 system-ui, sans-serif; margin: 1.5rem auto; max-width: 58rem; padding: 0 1rem; }
    fieldset { margin: 1rem 0; border: 1px solid #888; }
    button { font: inherit; margin: .25rem; padding: .4rem .65rem; }
    button:focus-visible { outline: 3px solid #0756ad; outline-offset: 2px; }
    output, pre { display: block; padding: .8rem; background: #f2f5f8; white-space: pre-wrap; overflow-wrap: anywhere; }
    .note { border-left: 4px solid #526a84; padding-left: .8rem; }
    [disabled] { opacity: .6; }
  </style>
</head>
<body>
  <h1>Heartbeat: mình đang biết điều gì?</h1>
  <p class="note">Mọi nguồn và thời gian đều mô phỏng trong bộ nhớ.
    Không mở WebSocket, không kết nối mạng, không dùng tài khoản.</p>

  <fieldset>
    <legend>1. Vòng đời</legend>
    <button id="start" type="button">Phiên mới</button>
    <button id="pause" type="button">Tạm quan sát</button>
    <button id="resume" type="button">Tiếp tục quan sát</button>
    <button id="close" type="button">Mô phỏng đóng phiên</button>
    <button id="dispose" type="button">Kết thúc bộ điều phối</button>
  </fieldset>

  <fieldset>
    <legend>2. Tiến thời gian mô phỏng</legend>
    <button id="step500" type="button">+500 ms rồi kiểm tra</button>
    <button id="step1500" type="button">+1.500 ms rồi kiểm tra</button>
    <button id="step5000" type="button">+5.000 ms rồi kiểm tra</button>
    <button id="check" type="button">Kiểm tra, không tiến giờ</button>
  </fieldset>

  <fieldset>
    <legend>3. Giao dữ kiện từ hộp giả</legend>
    <button id="echoLatest" type="button">Giao echo nhịp mới nhất</button>
    <button id="echoFirst" type="button">Giao echo nhịp đầu tiên</button>
    <button id="echoWrong" type="button">Giao echo sai seq</button>
    <button id="data1" type="button">Giao ảnh chụp phiên bản 1</button>
    <button id="data2" type="button">Giao ảnh chụp phiên bản 2</button>
  </fieldset>

  <h2>Quan sát hiện tại</h2>
  <output id="status" role="status" aria-live="polite"></output>
  <p id="data"></p>
  <h2>Hộp nhịp ứng dụng giả</h2>
  <pre id="box"></pre>
  <h2>Nhật ký thao tác, tối đa 12 dòng</h2>
  <ol id="log"></ol>
  <button id="tests" type="button">Chạy tự kiểm mô hình độc lập</button>
  <p id="testResult" role="status"></p>

<script>
"use strict";

const CONFIG = Object.freeze({
  every: 3000, wait: 2000, maxProbes: 4,
  maxSessions: 3, maxTime: 20000, maxStep: 5000
});

function createManualClock() {
  let value = 0;
  return Object.freeze({
    now: () => value,
    advance(ms) {
      if (!Number.isInteger(ms) || ms < 0 || ms > CONFIG.maxStep ||
          value + ms > CONFIG.maxTime) {
        throw new RangeError("Bước giờ nằm ngoài hợp đồng lab");
      }
      value += ms;
      return value;
    }
  });
}

function createMonitor({ now, send }) {
  if (typeof now !== "function" || typeof send !== "function") {
    throw new TypeError("Cần hai hàm now và send giả");
  }
  let previousTime = -1;
  let sessions = 0;
  let state = {
    session: 0, transport: "idle", phase: "idle",
    seq: 0, sent: 0, pending: null, nextAt: null,
    lastAckAt: null, roundTrip: null, lastDataAt: null,
    revision: 0, seats: null, ignored: 0, reason: "not-started"
  };

  function time() {
    const t = now();
    if (!Number.isInteger(t) || t < 0 || t > CONFIG.maxTime || t < previousTime) {
      throw new RangeError("Đồng hồ phải hợp lệ và không lùi");
    }
    previousTime = t;
    return t;
  }

  function active() {
    return state.transport === "open" &&
      (state.phase === "checking" || state.phase === "responsive");
  }

  function ignore() {
    state.ignored += 1;
    return false;
  }

  function expire(t) {
    if (active() && state.pending !== null && t >= state.pending.deadline) {
      state.pending = null;
      state.nextAt = null;
      state.phase = "suspect";
      state.reason = "echo-window-expired";
      return true;
    }
    return false;
  }

  function check() {
    const t = time();
    if (!active() || expire(t) || state.pending !== null ||
        state.nextAt === null || t < state.nextAt) {
      return false;
    }
    if (state.sent >= CONFIG.maxProbes || t + CONFIG.wait > CONFIG.maxTime) {
      state.phase = "finished";
      state.nextAt = null;
      state.reason = state.sent >= CONFIG.maxProbes ?
        "demo-budget-finished" : "demo-clock-finished";
      return false;
    }
    const probe = Object.freeze({
      type: "lesson-beat", session: state.session,
      seq: state.seq + 1, sentAt: t, deadline: t + CONFIG.wait
    });
    state.seq = probe.seq;
    state.sent += 1;
    state.pending = probe;
    state.nextAt = null;
    state.phase = "checking";
    state.reason = "waiting-for-matching-echo";
    try {
      send(probe);
    } catch {
      state.pending = null;
      state.phase = "suspect";
      state.reason = "simulated-send-failed";
    }
    return true;
  }

  function start() {
    time();
    if (state.phase === "disposed") return false;
    if (sessions >= CONFIG.maxSessions) return false;
    sessions += 1;
    state = {
      session: sessions, transport: "open", phase: "checking",
      seq: 0, sent: 0, pending: null, nextAt: previousTime,
      lastAckAt: null, roundTrip: null, lastDataAt: null,
      revision: 0, seats: null, ignored: 0, reason: "new-local-session"
    };
    check();
    return true;
  }

  function echo(message) {
    const t = time();
    expire(t);
    if (!active() || state.pending === null ||
        message === null || typeof message !== "object" ||
        message.type !== "lesson-echo" ||
        message.session !== state.session ||
        message.seq !== state.pending.seq) {
      return ignore();
    }
    state.lastAckAt = t;
    state.roundTrip = t - state.pending.sentAt;
    state.pending = null;
    state.nextAt = t + CONFIG.every;
    state.phase = "responsive";
    state.reason = "matching-echo-observed";
    return true;
  }

  function data(message) {
    const t = time();
    expire(t);
    if (!active() || message === null || typeof message !== "object" ||
        message.type !== "class-snapshot" ||
        message.session !== state.session ||
        !Number.isInteger(message.revision) ||
        message.revision < 1 || message.revision > 2 ||
        !Number.isInteger(message.seats) ||
        message.seats < 0 || message.seats > 8 ||
        message.revision <= state.revision) {
      return ignore();
    }
    state.revision = message.revision;
    state.seats = message.seats;
    state.lastDataAt = t;
    return true;
  }

  function pause() {
    time();
    if (!active()) return false;
    state.pending = null;
    state.nextAt = null;
    state.phase = "paused";
    state.reason = "observation-paused-by-user";
    return true;
  }

  function resume() {
    const t = time();
    if (state.transport !== "open" || state.phase !== "paused") return false;
    state.lastAckAt = null;
    state.roundTrip = null;
    state.phase = "checking";
    state.nextAt = t;
    state.reason = "needs-new-evidence";
    check();
    return true;
  }

  function closed(session) {
    time();
    if (state.phase === "disposed" || session !== state.session ||
        state.transport !== "open") return ignore();
    state.transport = "closed";
    state.phase = "closed";
    state.pending = null;
    state.nextAt = null;
    state.reason = "local-close-observed";
    return true;
  }

  function dispose() {
    time();
    if (state.phase === "disposed") return false;
    state.transport = "closed";
    state.phase = "disposed";
    state.pending = null;
    state.nextAt = null;
    state.reason = "monitor-disposed";
    return true;
  }

  function view() {
    const t = time();
    return {
      ...state,
      pending: state.pending === null ? null : { ...state.pending },
      now: t,
      ackAge: state.lastAckAt === null ? null : t - state.lastAckAt,
      dataAge: state.lastDataAt === null ? null : t - state.lastDataAt,
      sessionsLeft: CONFIG.maxSessions - sessions
    };
  }

  return Object.freeze({ start, check, echo, data, pause, resume, closed, dispose, view });
}

function createWorld() {
  const clock = createManualClock();
  const box = [];
  const monitor = createMonitor({
    now: clock.now,
    send(probe) {
      if (box.length >= CONFIG.maxSessions * CONFIG.maxProbes) {
        throw new RangeError("Hộp nhịp đã đầy");
      }
      box.push({ ...probe });
    }
  });
  function echoAt(index) {
    const p = box[index];
    if (!p) return false;
    return monitor.echo({ type: "lesson-echo", session: p.session, seq: p.seq });
  }
  return { clock, box, monitor, echoAt };
}

function runModelChecks() {
  let passed = 0;
  function assert(ok, label) {
    if (!ok) throw new Error("FAIL: " + label);
    passed += 1;
  }
  let w = createWorld();
  assert(w.monitor.view().phase === "idle", "bắt đầu idle");
  assert(w.monitor.start() && w.box.length === 1, "phiên đầu phát một nhịp");
  assert(w.monitor.view().pending.deadline === 2000, "deadline đầu");
  w.clock.advance(500);
  assert(w.echoAt(0), "echo đúng trước deadline");
  assert(w.monitor.view().roundTrip === 500, "khoảng chờ cục bộ 500");
  assert(w.monitor.view().nextAt === 3500, "lượt kế tính từ echo");
  w.clock.advance(1500);
  assert(!w.monitor.check() && w.box.length === 1, "chưa tới lượt");
  w.clock.advance(1500);
  assert(w.monitor.check() && w.box.length === 2, "đến lượt phát nhịp hai");
  assert(!w.echoAt(0), "echo cũ không khớp seq đang chờ");
  assert(w.monitor.view().pending.seq === 2, "pending không bị xóa sai");
  w.clock.advance(500);
  assert(w.echoAt(1) && w.monitor.view().phase === "responsive", "echo mới đạt");

  w = createWorld();
  w.monitor.start();
  w.clock.advance(2000);
  assert(!w.echoAt(0), "echo tại deadline bị từ chối");
  assert(w.monitor.view().phase === "suspect", "echo handler cũng xét hết hạn");
  w.clock.advance(500);
  assert(!w.echoAt(0), "echo muộn không tô xanh");
  assert(!w.monitor.check() && w.box.length === 1, "suspect không tự thử lại");

  w = createWorld();
  w.monitor.start();
  assert(w.monitor.data({
    type: "class-snapshot", session: 1, revision: 1, seats: 8
  }), "nhận ảnh chụp hợp lệ");
  assert(w.monitor.view().pending !== null, "dữ liệu không trả lời heartbeat");
  w.clock.advance(2000);
  w.monitor.check();
  assert(w.monitor.view().phase === "suspect" &&
    w.monitor.view().seats === 8, "giữ ảnh chụp nhưng hạ tin cậy");

  w = createWorld();
  w.monitor.start();
  assert(w.monitor.pause(), "tạm quan sát");
  w.clock.advance(5000);
  assert(!w.monitor.check() && w.box.length === 1, "tạm không phát nhịp");
  assert(!w.echoAt(0), "echo trong lúc tạm bị bỏ");
  assert(w.monitor.resume() && w.box.length === 2, "tiếp tục cần nhịp mới");
  assert(!w.echoAt(0) && w.echoAt(1), "seq mới chống echo trước tạm");

  w = createWorld();
  w.monitor.start();
  w.monitor.start();
  assert(!w.echoAt(0) && w.monitor.view().pending.seq === 1, "session cũ bị bỏ");
  assert(!w.monitor.closed(1) && w.monitor.view().transport === "open", "close phiên cũ bị bỏ");
  assert(w.echoAt(1), "session hiện tại được nhận");

  w = createWorld();
  w.monitor.start();
  w.echoAt(0);
  w.clock.advance(5000);
  assert(w.monitor.check() && w.box.length === 2, "không phát bù nhịp bị lỡ");
  assert(w.box[1].sentAt === 5000 && w.box[1].deadline === 7000, "deadline từ lúc phát thật");

  w = createWorld();
  w.monitor.start();
  for (let i = 0; i < CONFIG.maxProbes; i += 1) {
    assert(w.echoAt(i), "echo ngân sách " + (i + 1));
    w.clock.advance(CONFIG.every);
    w.monitor.check();
  }
  assert(w.box.length === 4 && w.monitor.view().phase === "finished", "hết ngân sách không là suspect");
  assert(w.monitor.dispose() && !w.monitor.start(), "dispose là kết thúc vĩnh viễn");
  return passed;
}

const world = createWorld();
const el = Object.fromEntries([
  "start", "pause", "resume", "close", "dispose", "step500", "step1500",
  "step5000", "check", "echoLatest", "echoFirst", "echoWrong",
  "data1", "data2", "status", "data", "box", "log", "tests", "testResult"
].map(id => [id, document.getElementById(id)]));

const PHASE = Object.freeze({
  idle: "Chưa có phiên",
  checking: "Đang chờ echo phù hợp",
  responsive: "Có echo phù hợp gần đây",
  suspect: "Chưa xác nhận được kênh cập nhật",
  paused: "Đang tạm quan sát",
  finished: "Hết ngân sách trình diễn",
  closed: "Phiên mô phỏng đã đóng",
  disposed: "Bộ điều phối đã kết thúc"
});
const entries = [];
function record(label, result) {
  entries.push("t=" + world.clock.now() + ": " + label + " → " +
    (result ? "đã áp dụng" : "không áp dụng"));
  if (entries.length > 12) entries.shift();
}
function render() {
  const v = world.monitor.view();
  const pendingText = v.pending === null ? "không có" :
    v.pending.seq + ", hạn trước t=" + v.pending.deadline;
  el.status.textContent = [
    "Giờ mô phỏng: " + v.now + " ms",
    "Phiên: " + v.session + "; transport giả: " + v.transport,
    "Quan sát: " + PHASE[v.phase],
    "Nhịp đang chờ: " + pendingText,
    "Echo gần nhất: " + (v.lastAckAt === null ? "chưa có" :
      "t=" + v.lastAckAt + "; tuổi bằng chứng=" + v.ackAge + " ms"),
    "Khoảng chờ echo cục bộ: " + (v.roundTrip === null ? "chưa có" : v.roundTrip + " ms"),
    "Đã phát: " + v.sent + "/" + CONFIG.maxProbes + "; đã bỏ dữ kiện: " + v.ignored,
    "Lý do mô hình: " + v.reason + "; còn " + v.sessionsLeft + " phiên mới"
  ].join("\n");
  el.data.textContent = v.revision === 0 ? "Chưa có ảnh chụp danh mục." :
    "Ảnh chụp phiên bản " + v.revision + ": còn " + v.seats +
    " chỗ; nhận tại t=" + v.lastDataAt + ", cách đây " + v.dataAge +
    " ms. Không khẳng định đây là trạng thái mới nhất của nguồn.";
  el.box.textContent = world.box.length === 0 ? "Hộp rỗng" :
    world.box.map(p => "session=" + p.session + ", seq=" + p.seq +
      ", phát tại=" + p.sentAt + ", deadline=" + p.deadline).join("\n");
  el.log.replaceChildren();
  for (const text of entries) {
    const li = document.createElement("li");
    li.textContent = text;
    el.log.append(li);
  }
  const active = v.transport === "open" &&
    (v.phase === "checking" || v.phase === "responsive");
  const ended = v.phase === "disposed";
  el.start.disabled = ended || v.sessionsLeft === 0;
  el.pause.disabled = !active;
  el.resume.disabled = ended || v.phase !== "paused";
  el.close.disabled = ended || v.transport !== "open";
  el.dispose.disabled = ended;
  el.check.disabled = ended;
  for (const [id, amount] of [["step500", 500], ["step1500", 1500], ["step5000", 5000]]) {
    el[id].disabled = ended || v.now + amount > CONFIG.maxTime;
  }
  for (const id of ["echoLatest", "echoFirst", "echoWrong"]) {
    el[id].disabled = ended || world.box.length === 0;
  }
  el.data1.disabled = !active;
  el.data2.disabled = !active;
}
function act(label, action) {
  try {
    record(label, action());
  } catch {
    entries.push("Thao tác ngoài hợp đồng lab; không suy thành lỗi mạng.");
    if (entries.length > 12) entries.shift();
  }
  render();
}
for (const [id, amount] of [["step500", 500], ["step1500", 1500], ["step5000", 5000]]) {
  el[id].addEventListener("click", () => act("Tiến giờ và kiểm tra", () => {
    world.clock.advance(amount);
    world.monitor.check();
    return true;
  }));
}
el.start.addEventListener("click", () => act("Phiên mới", () => world.monitor.start()));
el.pause.addEventListener("click", () => act("Tạm quan sát", () => world.monitor.pause()));
el.resume.addEventListener("click", () => act("Tiếp tục", () => world.monitor.resume()));
el.close.addEventListener("click", () => act("Đóng phiên", () =>
  world.monitor.closed(world.monitor.view().session)));
el.dispose.addEventListener("click", () => act("Kết thúc", () => world.monitor.dispose()));
el.check.addEventListener("click", () => act("Kiểm tra", () => world.monitor.check()));
el.echoLatest.addEventListener("click", () => act("Echo mới nhất", () => world.echoAt(world.box.length - 1)));
el.echoFirst.addEventListener("click", () => act("Echo đầu tiên", () => world.echoAt(0)));
el.echoWrong.addEventListener("click", () => act("Echo sai seq", () => {
  const p = world.box[world.box.length - 1];
  if (!p) return false;
  return world.monitor.echo({ type: "lesson-echo", session: p.session, seq: p.seq + 1 });
}));
for (const [id, revision, seats] of [["data1", 1, 8], ["data2", 2, 7]]) {
  el[id].addEventListener("click", () => act("Ảnh chụp " + revision, () =>
    world.monitor.data({ type: "class-snapshot",
      session: world.monitor.view().session, revision, seats })));
}
el.tests.addEventListener("click", () => {
  try {
    el.testResult.textContent = "PASS: " + runModelChecks() +
      " điều kiện của mô hình độc lập; không phải kiểm thử browser/mạng.";
  } catch {
    el.testResult.textContent = "FAIL: kiểm tra lại bản sao mã và hợp đồng; không kết luận lỗi mạng.";
  }
});
render();
</script>
</body>
</html>
```

### 5.1. Vì sao view không tự làm hết hạn?

view trả một ảnh chụp quan sát. Nó không thay phase hay gửi nhịp. Chỉ check, echo và data có thể xét expire theo hợp đồng.

Nếu tự tiến đồng hồ ở tầng lõi rồi chỉ gọi view, bạn có thể nhìn thấy phase checking cùng một pending có deadline đã qua. Đó là ảnh chụp chưa qua lần kiểm tra mới, không phải khẳng định cửa sổ vẫn còn. Các nút tiến giờ trong giao diện luôn gọi check trước render để không gây nhập nhằng này cho người học.

Tách đọc với chuyển trạng thái cũng giúp một lần dựng lại DOM không vô tình gửi thêm heartbeat. Tránh ghép side effect vào getter chỉ vì getter tiện được gọi thường xuyên.

### 5.2. Một nhịp đang chờ là một quyền sở hữu

pending chứa đúng session, seq, sentAt và deadline của lần chờ hiện tại. Khi pause, close, dispose hoặc expire thu hồi pending, echo cũ mất đích để ghi nhận thành công.

start cấp session mới và đặt lại snapshot của phiên trước. resume không cấp session mới nhưng không tái sử dụng seq cũ. Vì vậy, hai cách đổi vòng đời đều có lý do rõ ràng để không nhận lại một câu trả lời đã hết vai trò.

Cơ chế này giải quyết quyền công bố của callback, không xác thực danh tính nguồn. Nếu đưa tư duy ra một sản phẩm có kết nối thật, kiểm soát quyền truy cập và hợp đồng server vẫn là vấn đề riêng.

### 5.3. Không phát bù mọi nhịp đã lỡ

Giả sử echo đầu được nhận ở t=0, lượt kế được dự kiến ở t=3.000, nhưng phép kiểm tra tiếp theo chỉ chạy ở t=5.000. Mã phát đúng một nhịp ở t=5.000 và đặt deadline=7.000.

Nó không dựng lại nhịp ở t=3.000 trong quá khứ, không phát hàng loạt để “bắt kịp”. Ngược lại, nếu còn pending từ t=0, kiểm tra ở t=5.000 phải kết luận pending đó hết hạn. Hai tình huống khác nhau ở trạng thái trước khi đồng hồ nhảy.

### 5.4. Dữ liệu không trả lời hộ heartbeat

data chỉ nhận ảnh chụp có phiên bản tăng và đặt lastDataAt. Nó không xóa pending, không đẩy deadline, không thay lastAckAt và không làm suspect hồi phục.

Đây là lựa chọn có chủ ý. Một sản phẩm có thể coi một số thông điệp nghiệp vụ là đủ bằng chứng ứng dụng còn hoạt động và không cần heartbeat riêng. Khi chọn như vậy, phải định nghĩa loại nào được tính, cách xác thực dữ liệu, và phép tính deadline mới. Không được làm ngầm mọi chuỗi nhận được đều gia hạn.

Ngược lại, heartbeat thành công không thay revision hoặc lastDataAt. Nhịp trả lời và phiên bản danh mục tiếp tục được trình bày riêng.

### 5.5. Dừng quan sát không phải dừng mạng

pause chỉ thay trạng thái mô hình và thu hồi pending. Nó không đóng transport giả. close mô phỏng một thông báo đóng và đặt transport=closed. dispose kết thúc bộ điều phối, từ chối mọi start sau đó.

Không có tài nguyên mạng nào để đóng trong lab. Hộp object cũng không phải hệ điều hành, không có hàng đợi socket hay tác vụ gửi nền. Tách ba hành vi này giúp người học không tưởng rằng đổi một cờ JavaScript đã giải phóng mọi tài nguyên của một triển khai khác.

## 6. Thực hiện các hành trình có kết quả đối chiếu

Mỗi hàng bắt đầu từ trang vừa tải lại, trừ khi trong hàng ghi bước nối tiếp. Đừng cộng dồn lịch sử từ các hàng độc lập.

| Hành trình | Thao tác | Kết quả cần thấy |
| --- | --- | --- |
| Nhịp đầu đạt | Phiên mới → +500 → echo mới nhất | responsive, lastAckAt=500, roundTrip=500, nextAt=3.500 |
| Echo sai không gia hạn | Phiên mới → echo sai seq → +1.500 | checking, pending.seq=1, deadline=2.000 |
| Đúng tại biên | Phiên mới → +1.500 → +500 → echo mới nhất | suspect; echo không đảo lại responsive |
| Dữ liệu khác nhịp | Phiên mới → ảnh 1 → +1.500 → +500 | vẫn thấy ảnh phiên bản 1, nhưng phase suspect |
| Tạm rồi tiếp | Phiên mới → tạm → +5.000 → echo đầu → tiếp tục | không nhận echo cũ; pending.seq=2 tại t=5.000, deadline=7.000 |
| Phiên mới thu hồi cũ | Phiên mới → phiên mới → echo đầu tiên | pending của session 2 không bị xóa bởi echo session 1 |
| Không phát bù | Phiên mới → echo mới nhất → +5.000 | chỉ hai object trong hộp; nhịp hai phát t=5.000 |
| Đóng rõ ràng | Phiên mới → mô phỏng đóng → echo mới nhất | transport closed, phase closed; không tô xanh |
| Kết thúc trình diễn | Phiên mới → echo → +1.500 → +1.500; lặp tới bốn echo | sau lượt kiểm tra kế tiếp: finished, hộp có bốn nhịp, không phải suspect |
| Kết thúc bộ điều phối | Phiên mới → kết thúc bộ điều phối | phase disposed; không có nút hoạt động nào khởi tạo phiên tiếp trong thế giới này |

Ở hàng “đúng tại biên”, nút tiến giờ đã gọi check nên phase chuyển suspect trước khi bấm echo. Bộ kiểm thử còn giao trực tiếp echo ở t=2.000 mà chưa gọi check để xác nhận handler echo tự xét biên tương tự.

Ảnh chụp phiên bản 2 tới trước phiên bản 1 là một ca hợp lệ của hợp đồng snapshot: v2 được nhận, v1 sau đó bị bỏ. Bài không nói rằng mọi luồng sự kiện tăng số đều được phép bỏ phiên bản giữa chừng; ở đây mỗi ảnh chụp đủ để thay toàn bộ số chỗ của một lớp nhỏ.

## 7. Khi ghép chính sách vào vòng đời trang thực

Phần này là định hướng thiết kế, không phải mã kết nối được kiểm chứng trong lab.

### 7.1. Chọn chủ sở hữu và điểm dọn dẹp

Một màn hình chỉ nên có một chủ sở hữu cho chính sách quan sát của nó. Nếu mỗi lần component render lại đều tạo thêm bộ theo dõi riêng, nhiều timer có thể cùng tranh quyền gắn nhãn cho một phiên.

Khi màn hình bị tháo, hủy việc đánh thức đã xếp lịch, bỏ listener mà màn hình sở hữu và thu hồi generation. Callback đã xếp vào hàng đợi có thể vẫn cần kiểm tra quyền sở hữu khi thực thi. Chỉ dọn timer không thay thế cho phép kiểm tra session.

Không dùng finally của phiên cũ để đặt lại phase của phiên mới. Việc dọn tài nguyên và quyền sửa trạng thái giao diện là hai trách nhiệm cần được đối chiếu riêng.

### 7.2. Trang bị ẩn không phải bằng chứng nguồn hỏng

visibilitychange cho biết thay đổi trạng thái hiển thị của tài liệu. Nó không phải thông báo server chết hoặc server sống. Có thể dùng trạng thái hiển thị để lựa chọn chính sách quan sát của màn hình, nhưng vẫn phải xem đó là quyết định cục bộ. [WHATWG HTML: Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility).

Ví dụ một ứng dụng có thể tạm hiển thị “Chưa quan sát khi trang bị ẩn”, rồi yêu cầu bằng chứng mới khi trang hiện lại. Ảnh chụp cũ cần giữ nhãn tuổi dữ liệu; không thể chỉ vì resume mà coi dữ liệu đã được làm mới.

Trong lab, hai nút tạm/tiếp giúp kiểm tra sự thu hồi pending và tạo seq mới. Chúng không phát sự kiện visibilitychange, không kiểm tra chế độ nền và không mô phỏng đầy đủ việc trang bị đóng băng.

### 7.3. Không biến heartbeat thành polling nghiệp vụ dày đặc

Nếu nguồn cập nhật vốn đã gửi thông điệp hợp lệ với nhịp bảo đảm phù hợp, chính sách có thể dùng bằng chứng đó thay vì thêm một cơ chế riêng. Nếu cần nhịp ứng dụng, hãy thống nhất rõ bên nào trả lời và bằng chứng nó đại diện.

Khoảng chờ cần cân nhắc trải nghiệm người dùng, độ biến thiên quan sát được và chi phí hệ thống của sản phẩm. Bài không đưa ra một con số chung để áp cho mọi mạng. Các giá trị 3.000/2.000 chỉ làm các nhánh của phòng thử dễ đọc bằng tay.

Không thu hẹp chờ để giao diện “phát hiện nhanh” nếu kết quả là báo suspect liên tục trong điều kiện sử dụng bình thường. Mặt khác, chờ rất lâu chỉ để tránh cảnh báo cũng làm nhãn dữ liệu cũ mất ý nghĩa. Cần đo trong môi trường đích trước khi chốt.

### 7.4. Nhận lại kết nối không có nghĩa đã nhận đủ dữ liệu

Khi có phiên quan sát mới, đặt lại bằng chứng heartbeat và quyết định cách lấy ảnh chụp hiện hành theo hợp đồng của ứng dụng. Một nhịp thành công không tự lấp các sự kiện có thể đã thiếu trước đó.

Lab chọn xóa ảnh phiên cũ khi start để người học không nhầm hai đời quan sát. Một sản phẩm có thể giữ ảnh cũ để tránh nhấp nháy, nhưng phải có nhãn và quy tắc thay thế rõ ràng. Không cần giả định hệ thống khác đang giữ đầy đủ lịch sử chỉ vì một kênh đã mở lại.

## 8. Kiểm thử đúng điều đã xây dựng

### 8.1. Các bất biến đáng kiểm tra

Thay vì chỉ bấm thấy thông báo xanh, hãy đặt các câu khẳng định kiểm được:

1. Không bao giờ có hai pending cùng thuộc một phiên.
2. Echo không khớp không làm tăng lastAckAt.
3. Echo tại hoặc sau deadline không làm phase responsive.
4. Snapshot hợp lệ không xóa pending theo chính sách của bài.
5. close của phiên cũ không đóng phiên mới.
6. pause không phát nhịp; resume không nhận lại pending cũ.
7. Mỗi lần check muộn chỉ phát tối đa một nhịp mới.
8. Hết maxProbes là finished, không được suy thành suspect.
9. dispose không thể được đảo ngược bằng echo hay start.
10. Việc dựng lại DOM không tự gửi nhịp.

runModelChecks kiểm các đường chính bằng nhiều thế giới độc lập. Test không thay đổi hộp của phần thực hành vì mỗi thế giới có clock, box và monitor riêng.

### 8.2. Thử handler trước khi thử giao thức

Kiểm thử deadline bằng đồng hồ thật thường dễ chập chờn: máy bận khiến ca “trước biên” thành “sau biên”, hoặc một lần đợi làm bài chạy rất lâu. Đồng hồ tay giúp xác nhận chính xác các phép so sánh và quyền sở hữu mà mình đang viết.

Điều đó không làm đồng hồ tay thành trình duyệt. Một bộ test dùng DOM shim chỉ kiểm tra code gán textContent, trạng thái disabled hoặc danh sách được xóa theo các lời gọi giả đã định nghĩa. Nó không đo thứ tự tác vụ của engine, hành vi focus, thông báo đọc màn hình hoặc việc thiết bị ngủ.

### 8.3. Điều gì vẫn cần kiểm tra ngoài phòng thử?

| Lớp | Có thể kiểm với mã của bài | Chưa được chứng minh bằng mã này |
| --- | --- | --- |
| Chính sách | Deadline, seq/session, một pending, giới hạn trình diễn | Tính phù hợp của ngưỡng trong một sản phẩm |
| Giao diện logic | Nhãn trạng thái và ảnh chụp không bị gộp | Khả năng dùng bàn phím, đọc màn hình, bố cục thực |
| Vòng đời | Thu hồi pending ở các hàm giả | Trang nền, freeze/resume, điều hướng thật |
| Transport | Không có transport thực trong lab | Handshake, Ping/Pong, mất kết nối, hàng đợi mạng |
| Nguồn dữ liệu | Hai phiên bản cố định | Nguồn thực có phiên bản mới hơn hay không |
| Đo lường | Hiệu các mốc của clock tay | Độ trễ mạng, độ chính xác timer, năng lực chịu tải |

Một báo cáo đúng có thể viết: “Các ca mô hình với đồng hồ tay đạt; chưa thử native browser/HTTP/WebSocket/keyboard/AT.” Không đổi thành “Heartbeat đã hoạt động ổn định trên trình duyệt” chỉ vì mọi assertion trả PASS.

## Lỗi thường gặp và cách sửa

### Một biến connected gánh mọi ý nghĩa

Biểu hiện: vừa nhận open là con số được gắn nhãn hiện hành.

Nguyên nhân: trạng thái transport bị dùng thay cho kết quả quan sát và độ mới dữ liệu.

Hướng sửa: hiển thị riêng phase, lastAckAt và phiên bản/lastDataAt; quyết định hành vi từ đúng lớp.

### Tăng nhịp bằng setInterval nhưng không nhìn pending

Biểu hiện: nhiều lần chờ chồng nhau và một echo bất kỳ xóa tất cả timeout.

Nguyên nhân: không có quyền sở hữu theo nhịp.

Hướng sửa trong bài: chỉ phát khi pending là null; ghép echo theo session và seq. Không dùng một timer chung như một mã yêu cầu.

### Mọi dữ liệu nhận được đều gia hạn

Biểu hiện: dữ liệu cũ lặp lại liên tục giữ màn hình xanh dù nhịp đang chờ không bao giờ hoàn thành.

Nguyên nhân: không định nghĩa loại bằng chứng nào đủ để gia hạn.

Hướng sửa: theo hợp đồng lab, data và echo cập nhật hai phần độc lập; nếu đổi chính sách phải đổi bài kiểm thử tương ứng.

### Callback timeout cũ sửa phiên mới

Biểu hiện: vừa mở phiên mới đã bị callback cũ hạ nhãn.

Nguyên nhân: callback không mang quyền sở hữu của phiên lúc nó được tạo.

Hướng sửa: kiểm tra session/generation ở ranh giới callback; close của phiên cũ trong bài là một phép thử nhỏ cho nguyên tắc đó.

### Nhận echo muộn để “chữa” timeout

Biểu hiện: trạng thái suspect nhấp nháy lại thành responsive khi một thông điệp tồn đọng được xử lý.

Nguyên nhân: echo handler bỏ qua deadline hoặc thu hồi pending.

Hướng sửa: xét expire trước; khi cần hồi phục, tạo lại chu kỳ có bằng chứng mới, không tái sử dụng phản hồi đã hết vai trò.

### Phát bù toàn bộ nhịp sau khi quay lại trang

Biểu hiện: sau một khoảng không được kiểm tra, ứng dụng gửi liên tiếp nhiều nhịp không còn giá trị.

Nguyên nhân: lịch quá khứ bị xem như hàng công việc phải làm đủ.

Hướng sửa: đánh giá trạng thái hiện tại; nếu không còn pending và cần quan sát thì đặt tối đa một nhịp tại mốc hiện tại. Hợp đồng lab làm rõ điều đó trong ca không phát bù.

### Dùng số chỗ không đổi làm bằng chứng nguồn đứng yên

Biểu hiện: vì seats vẫn bằng 8, client kết luận chưa cần làm mới.

Nguyên nhân: giá trị giống nhau bị nhầm với một quan sát mới đã được xác nhận.

Hướng sửa: giữ phiên bản, mốc nhận và ý nghĩa dữ liệu riêng; hai lần đọc có thể có cùng giá trị mà bằng chứng mới khác nhau, hoặc dữ liệu đang giữ chỉ là một ảnh chụp cũ.

### Báo “mất mạng” cho mọi trạng thái không xanh

Biểu hiện: người dùng thấy yêu cầu sửa mạng khi họ chỉ đang tạm quan sát hoặc đã kết thúc ngân sách lab.

Nguyên nhân: gom paused, finished, closed và suspect thành một lỗi.

Hướng sửa: dùng đúng nhãn và hành động tương ứng; đọc reason để đối chiếu logic của fixture, không biến nó thành chẩn đoán hạ tầng.

## Bài thực hành

Mỗi bài bắt đầu từ HTML gốc hoặc một createWorld mới. Không thêm địa chỉ, API gửi mạng hay công việc nền. Viết dự đoán trước rồi mới chạy kiểm tra.

### Bài 1. Hai lịch khác nhau tại cùng một mốc

So sánh:

- A: start ở 0, không echo, tiến thẳng 5.000 rồi check.
- B: start ở 0, echo ở 0, tiến 5.000 rồi check.

Với mỗi lịch, ghi phase, số nhịp trong box, pending và deadline nếu có. Giải thích vì sao cùng t=5.000 nhưng không được cho cùng kết quả.

### Bài 2. Kiểm chứng hai biên liền kề

Dùng hai thế giới độc lập. Giao echo của nhịp đầu tại 1.999 trong thế giới thứ nhất và tại 2.000 trong thế giới thứ hai. Không gọi check trước echo.

Viết một hàm trả số phép kiểm đạt. Hàm phải xác nhận cả giá trị echo trả về và phase sau xử lý, không chỉ xác nhận số thời gian.

### Bài 3. Thông điệp đúng đời nhưng không đủ bằng chứng

start, nhận ảnh chụp revision 2 tại 500, rồi giao revision 1 tại 1.000. Sau đó tiến tới 2.000 và check.

Đối chiếu revision, seats, lastDataAt, lastAckAt và phase. Viết phép thử chứng minh ảnh v1 không ghi đè ảnh v2, và cả hai ảnh không trả lời pending.

### Bài 4. Tiếp tục không nhận nhầm echo trước tạm

Tạo thế giới mới. start, pause, tiến 1.500, resume. Cố giao echo từ box[0], rồi echo từ box[1].

Viết kiểm tra xác nhận seq tăng nhưng session không đổi, echo đầu bị bỏ, echo thứ hai được nhận và hộp chỉ có hai nhịp. Không sửa core để đặt lại seq khi resume.

### Bài 5. Tạo một bản báo cáo không nói quá bằng chứng

Viết hàm describeEvidence(view) trả object chỉ gồm:

- channel: nhãn phase theo chính sách lab, không dùng từ “nguồn chắc chắn hoạt động”.
- echoAgeMs: ackAge hoặc null.
- snapshot: null hoặc object có revision, seats, ageMs.
- needsReview: true khi phase không phải responsive.
- scope: chuỗi cố định “Mô hình ngoại tuyến, chưa kiểm chứng transport”.

Hàm không được thay state, không gửi nhịp và không gọi Date.now. Kiểm tra với responsive nhưng chưa có ảnh chụp, rồi với suspect nhưng còn ảnh phiên bản 1. Vì sao needsReview=false vẫn không cho phép bỏ scope và tuổi ảnh?

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và kết quả đối chiếu của 5 bài thực hành</summary>

### Đối chiếu bài 1

A chuyển suspect khi check xét pending có deadline 2.000. Hộp vẫn có một nhịp; pending bị thu hồi, không có deadline đang chờ mới.

B có echo ở 0 nên pending đầu được xóa, nextAt=3.000. Check ở 5.000 phát một nhịp mới tại 5.000, deadline=7.000; phase checking, hộp có hai nhịp.

Sự khác biệt là bằng chứng và trạng thái trước khoảng nhảy, không phải tên callback hay số lần gọi check.

### Đối chiếu bài 2

Đặt đoạn sau trong cùng script của bản sao để truy cập createWorld:

```javascript
function checkEchoBoundary() {
  let checks = 0;
  function test(ok) {
    if (!ok) throw new Error("Sai biên cửa sổ");
    checks += 1;
  }
  const early = createWorld();
  early.monitor.start();
  early.clock.advance(1999);
  test(early.echoAt(0) === true);
  test(early.monitor.view().phase === "responsive");

  const edge = createWorld();
  edge.monitor.start();
  edge.clock.advance(2000);
  test(edge.echoAt(0) === false);
  test(edge.monitor.view().phase === "suspect");
  return checks;
}
```

Kết quả phải là 4. Nếu chỉ thử ở 500 và 5.000, bạn chưa phân biệt được code dùng lớn hơn với code dùng lớn hơn hoặc bằng tại chính deadline.

### Đối chiếu bài 3

```javascript
function checkSnapshotIndependence() {
  const w = createWorld();
  const check = (ok) => { if (!ok) throw new Error("Sai độc lập dữ liệu/nhịp"); };
  w.monitor.start();
  w.clock.advance(500);
  check(w.monitor.data({ type: "class-snapshot", session: 1, revision: 2, seats: 7 }));
  w.clock.advance(500);
  check(!w.monitor.data({ type: "class-snapshot", session: 1, revision: 1, seats: 8 }));
  let v = w.monitor.view();
  check(v.revision === 2 && v.seats === 7 && v.lastDataAt === 500);
  check(v.lastAckAt === null && v.pending.seq === 1);
  w.clock.advance(1000);
  w.monitor.check();
  v = w.monitor.view();
  check(v.phase === "suspect" && v.revision === 2 && v.lastAckAt === null);
  return 5;
}
```

Ở t=2.000, ảnh giữ revision 2, seats 7, lastDataAt 500, lastAckAt null. Dữ liệu còn được trình bày nhưng phase không còn lời hứa về kênh cập nhật.

### Đối chiếu bài 4

```javascript
function checkResumeOwnership() {
  const w = createWorld();
  let passed = 0;
  const test = (ok) => {
    if (!ok) throw new Error("Sai quyền sau tiếp tục");
    passed += 1;
  };
  w.monitor.start();
  const session = w.monitor.view().session;
  w.monitor.pause();
  w.clock.advance(1500);
  w.monitor.resume();
  test(w.monitor.view().session === session);
  test(w.monitor.view().pending.seq === 2);
  test(w.box.length === 2);
  test(w.echoAt(0) === false);
  test(w.echoAt(1) === true);
  test(w.monitor.view().lastAckAt === 1500);
  return passed;
}
```

Kết quả là 6. Không dùng thứ tự vị trí trong hộp làm hợp đồng ghép thông điệp; vị trí chỉ giúp bài tập lấy dữ kiện, còn bộ quan sát ghép theo session/seq.

### Đối chiếu bài 5

```javascript
function describeEvidence(v) {
  return {
    channel: PHASE[v.phase],
    echoAgeMs: v.ackAge,
    snapshot: v.revision === 0 ? null :
      { revision: v.revision, seats: v.seats, ageMs: v.dataAge },
    needsReview: v.phase !== "responsive",
    scope: "Mô hình ngoại tuyến, chưa kiểm chứng transport"
  };
}
```

Với responsive chưa có ảnh, snapshot là null. Với suspect còn ảnh v1, snapshot giữ revision, seats và tuổi ảnh; needsReview là true.

Ngay cả khi needsReview=false, phản hồi heartbeat vẫn không trả lời câu hỏi nguồn có ảnh mới hơn hay không. scope giữ giới hạn thực nghiệm; ageMs giữ mốc của dữ liệu riêng, tránh đưa cùng một nhãn xanh cho hai bằng chứng khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Một transport OPEN nhưng phase suspect có mâu thuẫn không? Mỗi giá trị cho biết điều gì?
2. Vì sao timer nên đánh thức một phép so sánh deadline, thay vì mỗi callback trừ một lượng thời gian cố định?
3. Nếu chỉ gọi view sau khi đồng hồ vượt deadline, phase checking còn trong ảnh chụp có phải bằng chứng echo vẫn được phép nhận không?
4. Khi pause rồi resume, vì sao seq phải đổi dù session chưa đổi? Hai số này có chứng minh danh tính nguồn không?
5. Vì sao close, pause, finished và dispose không nên có cùng nhãn “mất mạng”?
6. Một echo vừa được nhận có buộc lastDataAt thay đổi không? Có được so trực tiếp performance.now() của trang với timestamp của thiết bị khác không?

<details>
<summary>Mở đáp án của 6 câu hỏi tự kiểm tra</summary>

1. Không mâu thuẫn. OPEN là trạng thái vòng đời transport; suspect nói thiếu bằng chứng phù hợp theo cửa sổ ứng dụng. Trong lab cả hai đều là trạng thái giả, không mô tả một socket thực.
2. Callback có thể chạy muộn. So thời gian đọc lại với deadline giữ đúng quy tắc cửa sổ; đếm callback sẽ bỏ sót khoảng trôi mà trang chưa được chạy. Việc phát hiện muộn phải được ghi ở mốc thực sự quan sát, không ghi ngược thời gian.
3. Không. view không chạy expire và không tạo side effect. echo vẫn đọc lại clock và xét expire trước khi ghép dữ kiện, nên echo tại hoặc sau deadline bị từ chối kể cả chưa gọi check.
4. Pause thu hồi pending cũ; resume tạo lần chờ khác trong cùng đời quan sát. Seq mới ngăn câu trả lời của lần chờ trước bị nhận lại. Session/seq chỉ là quyền sở hữu cục bộ, không xác thực hay phân quyền nguồn.
5. Pause là quyết định tạm quan sát; close là sự kiện đóng mô phỏng; finished là hết ngân sách lab; dispose kết thúc vĩnh viễn bộ điều phối. Gộp chúng vừa mất hành động phù hợp vừa đoán nguyên nhân hạ tầng mà không có bằng chứng.
6. Không: echo chỉ ghi lastAckAt/roundTrip và lịch nhịp kế; ảnh cần quan sát nghiệp vụ riêng. performance.now() có time origin cục bộ, không cùng gốc mặc định với timestamp thiết bị khác; không trừ hai mốc đó để tự nhận đã đo độ trễ mạng.

</details>

## Checklist trước khi xuất bản

- [ ] Hiển thị transport, phase heartbeat và revision/tuổi ảnh thành ba kết luận riêng.
- [ ] Ghi rõ echo được nhận khi t < deadline; ca t = deadline phải bị từ chối trong cả đường check lẫn echo.
- [ ] Mỗi phiên chỉ có một pending; echo sai session hoặc seq không đổi lastAckAt và deadline.
- [ ] Data không xóa pending, echo không đổi revision hoặc lastDataAt theo đúng hợp đồng lab.
- [ ] Check muộn phát tối đa một nhịp ở hiện tại, không tạo nhịp trong quá khứ hoặc phát bù hàng loạt.
- [ ] Pause thu hồi pending; resume tạo seq mới và không giữ nhãn bằng chứng vừa được xác nhận.
- [ ] Close phiên cũ không đóng phiên mới; dispose từ chối start sau đó.
- [ ] Hết bốn nhịp hoặc không đủ cửa sổ đồng hồ cho ra finished, không bị gán lỗi nguồn.
- [ ] View chỉ trả snapshot độc lập; render không tự phát nhịp hoặc chuyển phase.
- [ ] Giữ giới hạn 20.000 ms, ba phiên và hộp/nhật ký hữu hạn; không thêm kết nối hay công việc nền vào lab.
- [ ] Lời giải đủ 5 bài và 6 tự kiểm nằm trong details, code fence đóng đủ, sơ đồ khớp nhánh thực tế.
- [ ] Báo đúng lớp đã thử; browser, WebSocket, timer thật, bàn phím, AT và đo hiệu năng chưa thử phải để NOT_TESTED.

## Kết luận

Heartbeat tốt không phải là một chuỗi ping gửi đều. Nó là một hợp đồng: bằng chứng nào được nhận, thuộc đời quan sát nào, có giá trị trong cửa sổ nào, và trạng thái nào phải hiện khi bằng chứng không còn đủ.

Mẫu của bài ưu tiên một pending, deadline rõ, echo phù hợp, snapshot có tuổi và thu hồi quyền khi vòng đời đổi. Nó chọn dừng ở suspect thay vì tự mở chuỗi hồi phục, để người học kiểm tra trọn quyết định trước khi ghép một chính sách kết nối lại riêng.

## Tài liệu tham khảo

Các nguồn sau mô tả nền tảng; đồng hồ tay, bốn nhịp, ba phiên và chính sách phase là thiết kế của lab:

- [WHATWG WebSockets: Ping and Pong frames](https://websockets.spec.whatwg.org/#ping-and-pong-frames): ranh giới giữa control frame với API ứng dụng trình duyệt.
- [RFC 6455, mục 5.5.2–5.5.3](https://www.rfc-editor.org/rfc/rfc6455.html#section-5.5.2): vai trò Ping/Pong ở giao thức, không phải lời hứa cung cấp socket.ping trong browser.
- [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): timer là cơ chế xếp callback, không bảo đảm chạy đúng lịch tuyệt đối.
- [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/): đồng hồ đơn điệu, time origin và cách diễn giải khoảng thời gian; bản Working Draft đang phát triển, không phải kết quả đo timer hay thiết bị của lab.
- [WHATWG HTML: Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility): trạng thái hiển thị tài liệu là tín hiệu cục bộ, không phải bằng chứng server.
