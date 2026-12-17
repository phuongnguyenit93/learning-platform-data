# Quản lý định dạng sự kiện, định danh và kết nối lại SSE

> **Trọng tâm bài học:** Đọc đúng định dạng SSE và tách mốc nhận của nguồn khỏi dữ liệu đã được ứng dụng áp dụng. **Nguyên tắc cốt lõi:** Chỉ tiếp tục từ một mốc có hợp đồng rõ, chịu được dữ liệu giao lại và dừng để đối chiếu snapshot khi không còn đủ căn cứ về tính đầy đủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc một khối văn bản SSE nhỏ và dự đoán loại sự kiện, chuỗi dữ liệu, giá trị định danh.
- Phân biệt định danh trên luồng với phiên bản của một thực thể nghiệp vụ.
- Thiết kế một hợp đồng tiếp tục có quy tắc rõ cho sự kiện giao lại và con trỏ hết hạn.
- Chỉ cập nhật danh mục sau khi JSON và cấu trúc dữ liệu đều được chấp nhận.
- Giải thích vì sao lớp nhận đã tiến con trỏ không có nghĩa ứng dụng đã áp dụng dữ liệu.
- Ghi đúng phạm vi bằng chứng của một mô hình ngoại tuyến, không coi nó là kiểm thử HTTP hoặc SSE gốc.

## 1. Bối cảnh và kiến thức cần có

Một bảng khóa học nhận thông báo “số chỗ còn lại đã đổi”. Khi đường truyền ngắt rồi hoạt động lại, trang có thể nhận lại thông báo vừa xử lý. Một thông báo khác đã được lớp nhận ghi nhận nhưng bị ứng dụng từ chối vì dữ liệu không đúng hợp đồng. Cả hai trường hợp đều không giải được bằng câu “cứ kết nối lại”.

Bài này tách ba trách nhiệm:

- **Định dạng:** chuỗi trên luồng biến thành loại sự kiện, dữ liệu và định danh như thế nào.
- **Điểm tiếp tục của nguồn:** phía phát hiểu vị trí nào cần gửi tiếp.
- **Trạng thái ứng dụng:** dữ liệu nào đã thực sự được kiểm tra và đưa lên giao diện.

Bạn sẽ dùng một phòng thử HTML hoàn toàn ngoại tuyến. Các nút điều khiển những khối văn bản cố định trong bộ nhớ, không tạo `EventSource`, không gọi `fetch`, không kết nối tới dịch vụ. Tên trạng thái trong phòng thử là nhãn của mô hình, không phải phép đo kết nối trình duyệt.

Cần biết hàm, mảng, `Map`, `JSON.parse`, xử lý sự kiện DOM và cách dùng `textContent`. Không cần dựng máy chủ hoặc cài gói. Các khái niệm promise, timeout và hủy hữu ích khi áp dụng sau này, nhưng phòng thử chính không dùng bộ hẹn giờ.

## 2. Đọc đúng lớp định dạng trước khi đọc nghiệp vụ

### 2.1. Bản ghi trên luồng không phải một object JavaScript

Ví dụ do bài tự đặt cho danh mục khóa học:

```text
id: course-feed/a1
event: course.changed
data: {"course":"dom","version":1,"seats":3}

```

Khối trên kết thúc bằng **một dòng trống** sau dòng dữ liệu. Nó mô tả một thông báo tên `course.changed`; nội dung vẫn là chuỗi. JSON là lựa chọn của hợp đồng danh mục, không phải bản chất bắt buộc của mọi sự kiện.

Tóm tắt quy tắc định dạng cần tra trong chuẩn: SSE dùng UTF-8; dấu hai chấm đầu tiên tách tên trường và giá trị, bỏ tối đa một dấu cách ngay sau nó. Nhiều dòng `data` được ghép bằng LF. Dòng trống chốt khối; dữ liệu dở ở cuối luồng không tự được giao. Tên trường phân biệt hoa thường; dòng chú thích bắt đầu bằng `:` và trường lạ bị bỏ qua. `event` chọn tên sự kiện, mặc định `message`. `id` rỗng xóa định danh; giá trị chứa NULL không được nhận. `retry` chỉ nhận chuỗi chữ số ASCII, theo mili giây. [WHATWG: phân tích và diễn giải event stream](https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream).

Đây là bản tóm tắt để đọc ví dụ, không phải mô tả toàn bộ máy trạng thái HTTP, bộ giải mã byte, hàng đợi tác vụ hay thuật toán mạng.

### 2.2. Quan sát chuỗi trước khi phân tích JSON

Các khối dưới là **dữ kiện đọc hiểu độc lập**, không ghép vào một luồng đang chạy:

| Dữ kiện khối | Điều nên quan sát trong phòng thử |
| --- | --- |
| Hai dòng `data` cùng tạo một tài liệu JSON có xuống dòng | Ghép xong mới phân tích JSON |
| `data:  thông báo` | Còn một dấu cách đầu nội dung |
| Chỉ có `id: course-feed/a1` và dòng trống | Có thay đổi mốc nhận nhưng không có dữ liệu nghiệp vụ |
| Có dòng `data:` rồi dòng trống | Có một thông báo dữ liệu rỗng, khác với không có trường dữ liệu |
| Có dữ liệu nhưng thiếu dòng trống cuối | Không công bố bản ghi đang dở |
| `retry: 1500` | Thay giá trị chờ của mô hình, không hẹn đồng hồ thật |
| `retry: 1.5` | Không được dùng làm giá trị chờ |

Nếu đầu vào JSON được viết trải trên nhiều dòng `data`, dấu LF được chèn phải nằm ở vị trí JSON cho phép. Đừng tùy tiện cắt một chuỗi JSON đang ở giữa dấu nháy rồi mong việc ghép dòng sửa được cú pháp. Trong bài, fixture nhiều dòng chỉ xuống dòng giữa các thuộc tính của object.

Một trường tên `event` không phải khóa `event` bên trong JSON. Tương tự, `id` ở lớp định dạng không tự trở thành trường `id` của khóa học.

### 2.3. Bộ quan sát trong bài chỉ làm một lát cắt nhỏ

Phòng thử dùng hàm `interpretFixture`. Nó nhận một chuỗi nhỏ đã nằm trong bộ nhớ và trả plain object mô tả các bản ghi. Hàm hỗ trợ các dấu kết dòng thông dụng, nhưng **không nhận các chunk byte đang đến dần**, không giả làm `EventSource`, không kiểm chứng trình duyệt.

Giới hạn chủ động:

- Tối đa 2.048 code unit cho một lần quan sát.
- Tối đa 64 dòng đã kết thúc.
- Các khối dùng cho danh mục đều hoàn chỉnh.
- Không có ô nhập văn bản hoặc địa chỉ tùy ý.
- Dữ liệu thừa ở cuối lần quan sát bị bỏ, thay vì giữ để ghép với lần gọi sau.
- Chỉ giữ ngữ cảnh định danh giữa **các khối đã hoàn chỉnh của cùng lượt mô phỏng**.

Giới hạn này giúp người học thấy ranh giới, không biến ví dụ thành một bộ phân tích giao thức dành cho sản phẩm.

## 3. Hai loại mốc không được nhập làm một

### 3.1. Định danh sự kiện là chuỗi theo hợp đồng phía phát

Thuộc tính `MessageEvent.lastEventId` là chuỗi metadata của sự kiện. Nó không phải xác nhận đã ghi cơ sở dữ liệu hoặc đã dựng DOM. Khi đọc mã thật, hãy lấy nó từ sự kiện được giao, không giả định đối tượng nguồn có thuộc tính công khai `lastEventId`. [MDN: MessageEvent.lastEventId](https://developer.mozilla.org/en-US/docs/Web/API/MessageEvent/lastEventId).

Trong bài, các chuỗi `course-feed/a1`, `course-feed/b4`, `course-feed/c2` là **mã opaque**: phía nhận chỉ so khớp. Không tách đuôi rồi cộng một; không sắp xếp từ điển để đoán thông báo mới hơn.

Nguồn giả lưu một bảng có thứ tự. Nó biết vị trí của một mã vì mã nằm trong bảng đó. Trang không có quyền suy ra mọi mã khác trên đời cũng theo quy luật này.

### 3.2. Phiên bản khóa học là hợp đồng khác

Payload hợp lệ của bài có đúng ba trường:

```json
{
  "course": "dom",
  "version": 2,
  "seats": 2
}
```

Hợp đồng do bài định nghĩa:

| Trường | Miền giá trị |
| --- | --- |
| `course` | Một trong `dom`, `events` |
| `version` | Số nguyên từ 1 tới 9, tăng theo từng khóa học |
| `seats` | Số nguyên từ 0 tới 9 |
| Trường khác | Không được nhận trong phòng thử |

Hai thông báo có thể thuộc hai khóa học khác nhau và đều mang `version: 1`. Không dùng một số phiên bản toàn cục để bỏ bản cập nhật hợp lệ của khóa học thứ hai.

Bộ áp dụng của bài nhận giá trị đã kiểm tra. Nếu phiên bản mới lớn hơn phiên bản đang giữ của **cùng khóa học**, nó thay hàng đó. Nếu phiên bản bằng hoặc nhỏ hơn, nó không thay hàng. Đây là chính sách gán trạng thái, không phải cộng dồn. Nó không thích hợp để cộng điểm, trừ tiền hoặc xử lý một tác động không thể lặp lại.

**Giả định bắt buộc:** cùng khóa học và cùng phiên bản phải diễn tả cùng trạng thái. Bài không xử lý nguồn gửi hai nội dung mâu thuẫn cùng phiên bản. Khi thiết kế hệ thống thật, sự mâu thuẫn ấy cần được phát hiện và hòa giải theo hợp đồng của hệ thống, không âm thầm chọn bản đến sau.

### 3.3. Mốc nhận và mốc áp dụng

Phòng thử hiện hai giá trị:

- `wireCursor`: mốc mà mô hình lớp nhận đang giữ.
- `appliedCursor`: mã của cập nhật nghiệp vụ gần nhất thực sự được mô hình áp dụng.

Tên thứ hai chỉ phục vụ chẩn đoán. Nó **không** được tự động gửi thay header của trình duyệt, không chứng minh đã lưu bền vững và cũng không đại diện cho mọi phiên bản của tất cả hàng.

Giả sử khối thứ hai có `id: course-feed/b4`, nhưng payload thiếu `seats`:

1. Lớp đọc khối có thể đã chốt mốc nhận `course-feed/b4`.
2. Bộ kiểm tra cấu trúc từ chối payload.
3. Danh mục vẫn giữ kết quả của khối trước.
4. Ứng dụng chuyển sang cần đối chiếu snapshot, không tiếp tục như thể đã áp dụng mọi thứ.

Không “sửa” bằng cách bịa con trỏ trước đó rồi tự động lùi nguồn. Muốn tiếp tục có ý nghĩa, hai phía phải có hợp đồng đủ rõ về lịch sử, thời hạn lưu và snapshot.

## 4. Kết nối lại là một hợp đồng hợp tác

Trong SSE gốc, trình duyệt có thể dùng mốc nhận qua `Last-Event-ID` khi tái lập kết nối; mốc này không phải ACK nghiệp vụ. Trình duyệt cũng có thể chờ thêm ngoài thời gian nối lại cơ sở. Vì thế đừng biến `retry` thành cam kết “chắc chắn nhận dữ liệu đúng sau N mili giây”. [WHATWG: processing model và Last-Event-ID](https://html.spec.whatwg.org/multipage/server-sent-events.html#the-last-event-id-header).

### 4.1. Hợp đồng của nguồn giả trong bài

Nguồn danh mục nhúng có đúng ba khối:

| Vị trí | Mã trên luồng | Dữ kiện cập nhật |
| --- | --- | --- |
| 0 | `course-feed/a1` | `dom`, phiên bản 1, còn 3 chỗ |
| 1 | `course-feed/b4` | `events`, phiên bản 1, còn 6 chỗ |
| 2 | `course-feed/c2` | `dom`, phiên bản 2, còn 2 chỗ |

Khi nối lại với mốc đã biết, nguồn giả trả từ **chính vị trí mốc đó**, tức có thể giao lại khối ranh giới một lần. Đây là lựa chọn cố ý của fixture để thử tính chịu lặp, không phải lời hứa mọi máy chủ SSE đều giao lặp hoặc đều giao đúng một lần.

Khi không nhận ra mốc, nguồn giả trả `snapshot-required`. Nó không tự gửi từ đầu rồi tuyên bố không mất dữ liệu.

### 4.2. Snapshot thay cho đoán

Snapshot nhúng của bài nói rõ trạng thái sau cả ba cập nhật:

- `dom`: phiên bản 2, còn 2 chỗ.
- `events`: phiên bản 1, còn 6 chỗ.
- Mốc đi kèm: `course-feed/c2`.

Đây là dữ liệu được bài đặt sẵn, không phải kết quả một lời gọi HTTP. Nút snapshot chỉ chép đúng bộ dữ kiện này vào mô hình rồi dừng. Nó không tự mở lại nguồn. Các bộ đếm accepted/repeated vẫn chỉ đếm xử lý sự kiện; việc thay toàn bộ snapshot không được cộng như ba sự kiện mới.

Trong sản phẩm, snapshot và mốc tiếp tục phải phù hợp với nhau. Nếu hai thứ được lấy ở hai thời điểm không có quan hệ, chỉ “lấy lại danh sách” vẫn có thể bỏ một khoảng cập nhật. Phòng thử không đưa ra thuật toán snapshot phân tán; nó dạy cách nhận diện cần một hợp đồng như vậy.

### 4.3. Đừng tạo hai chủ sở hữu việc nối lại

Nếu dùng `EventSource` gốc sau này, hãy phân biệt cơ chế tái lập của nền tảng với việc ứng dụng tạo một đối tượng mới. Đặt vòng lặp tạo nguồn mới trong mọi callback lỗi dễ làm chính sách vòng đời khó kiểm soát. Phòng thử tránh điều này bằng một nút nối lại thủ công, tối đa ba lần mở, không có lịch chạy nền.

Lệnh `close()` trên nguồn gốc đóng kết nối và đưa trạng thái về CLOSED; gọi khi đã đóng không làm gì thêm. Nó không tự tạo nguồn thay thế. [MDN: EventSource.close](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/close).

### 4.4. Sơ đồ ra quyết định trong phòng thử

Sơ đồ nối các quyết định của mô hình đóng, không thay máy trạng thái EventSource của trình duyệt. Nhánh ngắt chỉ mở lại theo nút và vẫn chịu ngân sách ba lần; nhánh đóng có chủ ý không tự quay về mở.

```mermaid
flowchart TD
  A["Bắt đầu hành trình hoặc nối lại thủ công"] --> B{"Còn ngân sách mở?"}
  B -->|Không| C["Đóng; chỉ restart tạo hành trình mới"]
  B -->|Có| D{"Nguồn giả nhận ra wireCursor?"}
  D -->|Không| E["Đánh dấu cần snapshot; không đoán vị trí"]
  D -->|Có| F["Chọn hàng đợi gồm khối ranh giới có thể giao lại"]
  F --> G["Đọc một khối hoàn chỉnh; nhận metadata"]
  G --> H{"Đúng loại sự kiện danh mục?"}
  H -->|Không| I["Không cập nhật nghiệp vụ"]
  H -->|Có| J{"JSON và schema hợp lệ?"}
  J -->|Không| E
  J -->|Có| K{"Version mới hơn của cùng course?"}
  K -->|Không| L["Tăng repeated; không sửa hàng"]
  K -->|Có| M["Thay hàng; ghi appliedCursor và accepted"]
  I --> N{"Hành động tiếp theo?"}
  L --> N
  M --> N
  N -->|Đọc tiếp| G
  N -->|Ngắt giả| O["Bỏ queue; giữ wireCursor đã chốt"]
  O --> A
  N -->|Đóng| C
  E --> P["Nạp snapshot nhúng khớp mốc"]
  P --> Q["Thay toàn bộ mô hình rồi dừng"]
```

## 5. Ví dụ hoàn chỉnh: bàn đọc và tiếp tục ngoại tuyến

### 5.1. Dữ kiện và kết quả cần đạt

**Hành trình nghiệm thu đầu-cuối:** từ một bản HTML mới, chọn replay và Bắt đầu lại; Mở → Đọc một khối → Ngắt → Mở → Đọc ba khối. Kết quả cuối phải có `accepted=3`, `repeated=1`, DOM v2 còn 2 chỗ và Sự kiện v1 còn 6 chỗ, mốc nhận cùng mốc áp dụng là `course-feed/c2`. Làm một lượt độc lập với invalid để kiểm chứng nhánh lỗi: sau hai khối, mốc nhận là `course-feed/b4`, mốc áp dụng vẫn là `course-feed/a1`, chỉ một hàng được giữ và cần snapshot. Hai lượt không cộng dồn.

Lưu toàn bộ HTML dưới thành một tệp riêng rồi mở. Không cần máy chủ, tài khoản hoặc kết nối Internet.

Có ba hành trình danh mục:

1. **Giao lại ranh giới:** mở, đọc khối đầu, ngắt giả, nối lại. Khối đầu được giao lại nhưng không tạo thêm hàng hoặc giảm số chỗ lần nữa.
2. **Payload thiếu trường:** đọc khối đầu rồi khối thứ hai. Mốc nhận tiến tới `b4`, danh mục không nhận payload thiếu `seats`; mô hình yêu cầu snapshot.
3. **Mốc hết hạn:** khi mở, nguồn giả không nhận ra mốc `old-checkpoint`; mô hình yêu cầu snapshot ngay.

Một khu vực độc lập cho phép chọn tám đoạn wire fixture để quan sát. Chọn wire fixture **không thay** danh mục và các con trỏ của hành trình chính.

### 5.2. Mã HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'">
  <title>Phòng thử định dạng và tiếp tục SSE ngoại tuyến</title>
  <style>
    body { font: 1rem/1.5 system-ui, sans-serif; max-width: 70rem;
      margin: 2rem auto; padding: 0 1rem; color: #182437; }
    fieldset { margin: 1rem 0; border: 1px solid #8b99ad; }
    label { display: block; margin-bottom: .4rem; }
    button, select { font: inherit; margin: .25rem; padding: .45rem; }
    button:focus-visible, select:focus-visible {
      outline: 3px solid #075fca; outline-offset: 3px;
    }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #edf2f8; padding: 1rem; }
    .note { border-left: .3rem solid #075fca; padding-left: .8rem; }
  </style>
</head>
<body>
  <h1>Định dạng, định danh và tiếp tục</h1>
  <p class="note">Mọi dữ kiện ở trong tệp này. Không có EventSource,
    fetch, socket, cookie hoặc lưu trữ bền vững. Đây không phải parser
    SSE sản xuất và không phải phép đo mạng.</p>

  <fieldset>
    <legend>Hành trình danh mục</legend>
    <label for="scenario">Chọn hành trình rồi bấm Bắt đầu lại</label>
    <select id="scenario">
      <option value="replay">Giao lại ranh giới</option>
      <option value="invalid">Payload thiếu trường</option>
      <option value="expired">Mốc hết hạn</option>
    </select>
    <button id="restart" type="button">Bắt đầu lại</button>
    <button id="connect" type="button">Mở / nối lại giả</button>
    <button id="next" type="button">Đọc khối tiếp</button>
    <button id="drop" type="button">Ngắt giả</button>
    <button id="close" type="button">Đóng có chủ ý</button>
    <button id="snapshot" type="button">Nạp snapshot nhúng rồi dừng</button>
  </fieldset>

  <p id="status" role="status" aria-live="polite"></p>
  <h2>Danh mục đã chấp nhận</h2>
  <ul id="catalog"></ul>
  <h2>Snapshot mô hình</h2>
  <pre id="state"></pre>
  <h2>Nhật ký hữu hạn</h2>
  <pre id="history"></pre>

  <fieldset>
    <legend>Quan sát wire fixture độc lập</legend>
    <label for="wireChoice">Đoạn văn bản cố định</label>
    <select id="wireChoice">
      <option value="named">Có tên và định danh</option>
      <option value="multiline">JSON nhiều dòng data</option>
      <option value="inherited">Hai dữ liệu dùng mốc kế thừa</option>
      <option value="idOnly">Khối chỉ có định danh</option>
      <option value="reset">Xóa định danh</option>
      <option value="empty">Dữ liệu rỗng</option>
      <option value="tail">Thiếu dòng trống cuối</option>
      <option value="retry">Chờ nối lại là metadata</option>
    </select>
    <button id="inspect" type="button">Quan sát đoạn</button>
    <pre id="wireInput"></pre>
    <pre id="wireOutput"></pre>
  </fieldset>

  <button id="checks" type="button">Chạy tự kiểm logic</button>
  <pre id="checkResult"></pre>

  <script>
  "use strict";

  const COURSE_NAMES = Object.freeze({
    dom: "DOM căn bản",
    events: "Sự kiện trong trình duyệt"
  });
  const IDS = Object.freeze([
    "course-feed/a1", "course-feed/b4", "course-feed/c2"
  ]);

  function makeBlock(id, value) {
    return "id: " + id + "\nevent: course.changed\ndata: " +
      JSON.stringify(value) + "\n\n";
  }

  const GOOD = Object.freeze([
    makeBlock(IDS[0], { course: "dom", version: 1, seats: 3 }),
    makeBlock(IDS[1], { course: "events", version: 1, seats: 6 }),
    makeBlock(IDS[2], { course: "dom", version: 2, seats: 2 })
  ]);
  const INVALID = Object.freeze([
    GOOD[0],
    makeBlock(IDS[1], { course: "events", version: 1 }),
    GOOD[2]
  ]);

  const WIRE = Object.freeze({
    named: GOOD[0],
    multiline: 'id: sample/m1\nevent: course.changed\n' +
      'data: {"course":"dom",\n' +
      'data: "version":1,"seats":3}\n\n',
    inherited: "id: sample/shared\ndata: ghi chú một\n\n" +
      "data: ghi chú hai\n\n",
    idOnly: "id: sample/bookmark\n\n",
    reset: "id: sample/old\ndata: trước\n\nid:\ndata: sau\n\n",
    empty: "data:\n\n",
    tail: "id: sample/tail\ndata: chưa hoàn tất\n",
    retry: "retry: 1500\n: chú thích\n\nretry: 1.5\n\n"
  });

  // Lát cắt theo dòng trên văn bản đóng, không phải parser byte streaming.
  function interpretFixture(text, previous = {}) {
    if (typeof text !== "string" || text.length > 2048) {
      throw new TypeError("FIXTURE_SIZE");
    }
    const normalized = text.replace(/^\uFEFF/, "")
      .replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    const parts = normalized.split("\n");
    // Phần tử cuối chưa có ký tự kết dòng; không được tự xử lý nó.
    const terminated = parts.slice(0, -1);
    if (terminated.length > 64) throw new RangeError("FIXTURE_LINES");

    let idBuffer = previous.idBuffer ?? "";
    let wireCursor = previous.wireCursor ?? "";
    let retryMs = previous.retryMs ?? 3000;
    let data = "";
    let type = "";
    const records = [];

    for (const line of terminated) {
      if (line === "") {
        wireCursor = idBuffer;
        if (data !== "") {
          records.push(Object.freeze({
            type: type || "message",
            data: data.slice(0, -1),
            lastEventId: wireCursor
          }));
        }
        data = "";
        type = "";
        continue;
      }
      if (line.startsWith(":")) continue;
      const colon = line.indexOf(":");
      const field = colon < 0 ? line : line.slice(0, colon);
      let value = colon < 0 ? "" : line.slice(colon + 1);
      if (value.startsWith(" ")) value = value.slice(1);

      if (field === "data") data += value + "\n";
      else if (field === "event") type = value;
      else if (field === "id" && !value.includes("\u0000")) {
        idBuffer = value;
      } else if (field === "retry" && /^[0-9]+$/.test(value)) {
        const n = Number(value);
        // Giới hạn số học của mô hình, không phải giới hạn chuẩn SSE.
        if (Number.isSafeInteger(n)) retryMs = n;
      }
    }

    return Object.freeze({
      context: Object.freeze({ idBuffer, wireCursor, retryMs }),
      records: Object.freeze(records),
      discardedTail: data !== "" || type !== "" ||
        parts[parts.length - 1] !== ""
    });
  }

  function validateCourse(value) {
    if (value === null || typeof value !== "object" ||
        Array.isArray(value)) throw new TypeError("SCHEMA_OBJECT");
    const keys = Object.keys(value).sort().join(",");
    if (keys !== "course,seats,version") throw new TypeError("SCHEMA_KEYS");
    if (typeof value.course !== "string" ||
        !Object.hasOwn(COURSE_NAMES, value.course)) {
      throw new TypeError("SCHEMA_COURSE");
    }
    if (!Number.isInteger(value.version) ||
        value.version < 1 || value.version > 9) {
      throw new TypeError("SCHEMA_VERSION");
    }
    if (!Number.isInteger(value.seats) ||
        value.seats < 0 || value.seats > 9) {
      throw new TypeError("SCHEMA_SEATS");
    }
    return Object.freeze({
      course: value.course, version: value.version, seats: value.seats
    });
  }

  function selectFrames(kind, cursor) {
    const blocks = kind === "invalid" ? INVALID : GOOD;
    if (cursor === "") return Object.freeze({ ok: true, blocks: blocks.slice() });
    const index = IDS.indexOf(cursor);
    if (index < 0) return Object.freeze({ ok: false, blocks: [] });
    // Chủ ý giao lại khối ranh giới, không phải quy tắc của mọi máy chủ.
    return Object.freeze({ ok: true, blocks: blocks.slice(index) });
  }

  function createLab() {
    let kind = "replay";
    let state = "idle";
    let context;
    let appliedCursor;
    let rows;
    let queue;
    let opens;
    let accepted;
    let repeated;
    let needsSnapshot;
    let hint;
    let history;

    function note(message) {
      history.push(message);
      if (history.length > 18) history.shift();
    }

    function restart(nextKind) {
      if (!["replay", "invalid", "expired"].includes(nextKind)) {
        throw new TypeError("SCENARIO");
      }
      kind = nextKind;
      state = "idle";
      context = {
        idBuffer: "",
        wireCursor: kind === "expired" ? "old-checkpoint" : "",
        retryMs: 3000
      };
      appliedCursor = "";
      rows = new Map();
      queue = [];
      opens = 0;
      accepted = 0;
      repeated = 0;
      needsSnapshot = false;
      hint = "Chưa mở nguồn giả.";
      history = [];
      note("Bắt đầu hành trình " + kind);
    }

    function connect() {
      if (!["idle", "reconnecting"].includes(state)) return false;
      if (opens >= 3) {
        state = "closed";
        hint = "Đã dùng đủ ba lần mở; bắt đầu lại để thử tiếp.";
        note("Dừng tại giới hạn mở của phòng thử");
        return false;
      }
      opens += 1;
      const selected = selectFrames(kind, context.wireCursor);
      // Mỗi lượt nguồn mới có bộ đệm parser mới; mốc đối tượng còn giữ.
      context = { ...context, idBuffer: "" };
      if (!selected.ok) {
        state = "resync";
        needsSnapshot = true;
        queue = [];
        hint = "Nguồn giả không biết mốc; cần snapshot nhúng.";
        note("snapshot-required; không đoán vị trí");
        return false;
      }
      state = "open";
      queue = selected.blocks.slice();
      hint = "Đã mở nguồn giả; đọc từng khối bằng nút.";
      note("Mở " + opens + "; mốc gửi giả=" +
        (context.wireCursor || "(không có)"));
      return true;
    }

    function next() {
      if (state !== "open" || queue.length === 0) return false;
      const text = queue.shift();
      const parsed = interpretFixture(text, context);
      context = { ...parsed.context };
      for (const record of parsed.records) {
        if (record.type !== "course.changed") {
          note("Loại không thuộc hợp đồng danh mục");
          continue;
        }
        let value;
        try {
          value = validateCourse(JSON.parse(record.data));
        } catch {
          state = "resync";
          needsSnapshot = true;
          queue = [];
          hint = "Dữ liệu không đạt hợp đồng; cần snapshot, không nối tiếp mù.";
          note("Từ chối nghiệp vụ; wire=" + context.wireCursor +
            "; applied=" + (appliedCursor || "(rỗng)"));
          return true;
        }
        const old = rows.get(value.course);
        if (old && value.version <= old.version) {
          repeated += 1;
          note("Không áp dụng lại " + value.course +
            " v" + value.version);
          continue;
        }
        rows.set(value.course, value);
        appliedCursor = record.lastEventId;
        accepted += 1;
        note("Áp dụng " + value.course + " v" + value.version +
          "; mốc=" + appliedCursor);
      }
      hint = queue.length > 0
        ? "Còn " + queue.length + " khối nhúng."
        : "Hết dữ kiện nhúng; nguồn giả vẫn ở open, không có lịch chạy nền.";
      return true;
    }

    function drop() {
      if (state !== "open") return false;
      state = "reconnecting";
      queue = [];
      hint = "Ngắt giả; bấm Mở / nối lại giả. Không có timer thật.";
      note("Ngắt giả tại " + (context.wireCursor || "(rỗng)"));
      return true;
    }

    function close() {
      if (state === "closed") return false;
      state = "closed";
      queue = [];
      hint = needsSnapshot
        ? "Đã đóng; nhu cầu snapshot vẫn còn."
        : "Đã đóng có chủ ý; Bắt đầu lại tạo hành trình mới.";
      note("Đóng có chủ ý");
      return true;
    }

    function snapshot() {
      if (!needsSnapshot) return false;
      rows = new Map([
        ["dom", validateCourse({ course: "dom", version: 2, seats: 2 })],
        ["events", validateCourse({ course: "events", version: 1, seats: 6 })]
      ]);
      context = { idBuffer: "", wireCursor: IDS[2], retryMs: context.retryMs };
      appliedCursor = IDS[2];
      queue = [];
      state = "closed";
      needsSnapshot = false;
      hint = "Đã nạp đúng snapshot nhúng và dừng; không có HTTP.";
      note("Thay toàn bộ mô hình bằng snapshot có mốc " + IDS[2]);
      return true;
    }

    function view() {
      return Object.freeze({
        kind, state, wireCursor: context.wireCursor, appliedCursor,
        retryMs: context.retryMs, opens, queueRemaining: queue.length,
        accepted, repeated, needsSnapshot, hint,
        rows: Object.freeze(Array.from(rows.values()).map(x => ({ ...x }))),
        history: Object.freeze(history.slice())
      });
    }

    restart("replay");
    return Object.freeze({ restart, connect, next, drop, close, snapshot, view });
  }

  function runChecks() {
    let count = 0;
    const check = (condition, label) => {
      if (!condition) throw new Error("FAIL: " + label);
      count += 1;
    };
    let p = interpretFixture(WIRE.named);
    check(p.records.length === 1, "named-count");
    check(p.records[0].type === "course.changed", "named-type");
    check(p.records[0].lastEventId === IDS[0], "named-id");
    p = interpretFixture(WIRE.multiline);
    check(p.records[0].data.includes("\n"), "multiline-LF");
    check(JSON.parse(p.records[0].data).seats === 3, "multiline-JSON");
    p = interpretFixture(WIRE.inherited);
    check(p.records.length === 2, "inherit-count");
    check(p.records[0].lastEventId === p.records[1].lastEventId, "inherit-id");
    p = interpretFixture(WIRE.idOnly);
    check(p.records.length === 0, "id-only-no-event");
    check(p.context.wireCursor === "sample/bookmark", "id-only-cursor");
    p = interpretFixture(WIRE.reset);
    check(p.records[1].lastEventId === "", "empty-id-clears");
    check(interpretFixture(WIRE.empty).records[0].data === "", "empty-data");
    p = interpretFixture(WIRE.tail);
    check(p.records.length === 0 && p.discardedTail, "incomplete-discard");
    check(p.context.wireCursor === "", "incomplete-not-committed");
    check(interpretFixture(WIRE.retry).context.retryMs === 1500, "retry");
    check(interpretFixture("data:  chữ\n\n").records[0].data === " chữ", "one-space");
    check(interpretFixture(": ghi chú\n\n").records.length === 0, "comment");
    check(interpretFixture("Data: chữ\n\n").records.length === 0, "case-sensitive");
    check(interpretFixture("data: x\r\n\r\n").records[0].data === "x", "CRLF");
    check(interpretFixture("data: x\r\r").records[0].data === "x", "CR");
    check(interpretFixture("retry: 1400\n").context.retryMs === 1400, "retry-before-blank");
    let rejected = false;
    try { validateCourse({ course: "dom", version: 1 }); } catch { rejected = true; }
    check(rejected, "missing-seats");
    check(validateCourse({ course: "dom", version: 1, seats: 0 }).seats === 0, "zero");
    check(!selectFrames("replay", "unknown").ok, "expired-cursor");

    const lab = createLab();
    check(lab.connect(), "open");
    lab.next();
    check(lab.view().rows.length === 1, "first-apply");
    lab.drop(); lab.connect(); lab.next();
    check(lab.view().repeated === 1 && lab.view().accepted === 1, "boundary-duplicate");
    lab.next(); lab.next();
    check(lab.view().rows.length === 2 && lab.view().accepted === 3, "final-model");
    check(lab.view().rows.find(x => x.course === "dom").seats === 2, "latest-dom");
    lab.close();
    check(!lab.next() && !lab.connect(), "closed-stays-closed");
    lab.restart("invalid"); lab.connect(); lab.next(); lab.next();
    check(lab.view().needsSnapshot, "invalid-needs-snapshot");
    check(lab.view().wireCursor === IDS[1] &&
      lab.view().appliedCursor === IDS[0], "receive-not-apply");
    check(lab.view().rows.length === 1, "invalid-no-row");
    check(lab.snapshot() && lab.view().state === "closed", "snapshot-stops");
    lab.restart("expired");
    check(!lab.connect() && lab.view().needsSnapshot, "unknown-needs-snapshot");
    return count;
  }

  const lab = createLab();
  const byId = id => document.getElementById(id);

  function render() {
    const s = lab.view();
    byId("status").textContent = s.hint;
    const items = s.rows.map(row => {
      const li = document.createElement("li");
      li.textContent = COURSE_NAMES[row.course] + ": " + row.seats +
        " chỗ, phiên bản " + row.version;
      return li;
    });
    byId("catalog").replaceChildren(...items);
    const { history, rows, ...metadata } = s;
    byId("state").textContent = JSON.stringify(metadata, null, 2);
    byId("history").textContent = history.join("\n");
    byId("connect").disabled = !["idle", "reconnecting"].includes(s.state);
    byId("next").disabled = s.state !== "open" || s.queueRemaining === 0;
    byId("drop").disabled = s.state !== "open";
    byId("close").disabled = s.state === "closed";
    byId("snapshot").disabled = !s.needsSnapshot;
  }

  function inspect() {
    const key = byId("wireChoice").value;
    if (!Object.hasOwn(WIRE, key)) throw new TypeError("WIRE_CHOICE");
    byId("wireInput").textContent = JSON.stringify(WIRE[key]);
    byId("wireOutput").textContent =
      JSON.stringify(interpretFixture(WIRE[key]), null, 2);
  }

  for (const action of ["connect", "next", "drop", "close", "snapshot"]) {
    byId(action).addEventListener("click", () => {
      lab[action]();
      render();
    });
  }
  byId("restart").addEventListener("click", () => {
    lab.restart(byId("scenario").value);
    render();
  });
  byId("inspect").addEventListener("click", inspect);
  byId("checks").addEventListener("click", () => {
    try { byId("checkResult").textContent = "PASS: " + runChecks() + " điều kiện"; }
    catch (error) { byId("checkResult").textContent = error.message; }
  });

  // Điểm truy cập chỉ cho kiểm thử mã trong chính tệp/DOM shim có kiểm soát.
  globalThis.sseLessonLab = Object.freeze({
    interpretFixture, validateCourse, selectFrames, createLab, runChecks,
    lab, render, inspect
  });
  render();
  inspect();
  </script>
</body>
</html>
```

### 5.3. Những lựa chọn thiết kế cần đọc trong mã

**Lựa chọn 1: tách parser nhỏ khỏi danh mục.** `interpretFixture` không biết “khóa học” là gì. Nó chỉ trả chuỗi `data`, tên loại và metadata. `validateCourse` không biết wire format. Có thể thử từng lớp mà không cần giả kết nối mạng.

**Lựa chọn 2: tiến mốc nhận trước khi xác thực nghiệp vụ.** Trong `next()`, `context` được nhận từ kết quả đọc trước khi JSON được parse và kiểm tra. Phòng thử cố ý hiện ra sự lệch mốc nếu ứng dụng từ chối dữ liệu. Đừng đảo thứ tự chỉ để bảng trông như không có vấn đề; làm vậy sẽ che mất điều cần học.

**Lựa chọn 3: không cộng dồn khi giao lại.** Một thông báo nói “còn 3 chỗ”, không phải “giảm 1 chỗ”. Áp dụng phiên bản mới bằng phép thay trạng thái tránh việc nhận lại sự kiện làm giảm số chỗ hai lần. Điều này chỉ đúng trong hợp đồng gán trạng thái đã nêu.

**Lựa chọn 4: dừng có lý do.** Payload không hợp lệ hoặc mốc không được nguồn biết tới đưa mô hình vào `resync`. Hàng đang hiển thị là ảnh chụp được giữ lại, không phải tuyên bố đã đồng bộ. Thông báo yêu cầu snapshot giúp tránh hiểu lầm ấy.

**Lựa chọn 5: mọi tác vụ đều hữu hạn.** Ba khối, tối đa ba lần mở, tối đa 18 dòng nhật ký. Không có timer, polling hoặc lịch tự chạy. Bấm Ngắt chỉ đổi trạng thái của mô hình và xóa hàng đợi fixture; không hủy kết nối hệ điều hành.

**Lựa chọn 6: một mặt phẳng hiển thị văn bản.** Tên khóa học lấy từ danh mục cố định, dữ liệu và nhật ký đi qua `textContent`. Nhãn và vùng trạng thái hỗ trợ việc kiểm tra giao diện, nhưng không tự chứng minh trải nghiệm bàn phím hay trình đọc màn hình.

### 5.4. Đọc `discardedTail` cho đúng

Cờ này báo lần quan sát còn dữ liệu/type hoặc một dòng chưa có dấu kết thúc. Nó không phải mọi khía cạnh của trạng thái parser gốc. Ví dụ `id: sample/tail\n` đã cập nhật bộ đệm ID của lượt quan sát nhưng chưa có dòng trống để chốt mốc nhận. Nối lại mô phỏng tạo bộ đệm lượt mới, không mang phần dữ liệu chưa chốt sang lượt sau.

Với `retry: 1400\n`, giá trị chờ đã được hàm cập nhật dù chưa có dòng trống. Vì không có dữ liệu/type đang đợi, `discardedTail` không cần báo một sự kiện bị bỏ. Đây là lý do không thể dùng cờ “có bản ghi hay chưa” để diễn tả toàn bộ metadata.

## 6. Thử theo hành trình và so sánh kết quả

Chọn hành trình phù hợp rồi bấm Bắt đầu lại ở mỗi hàng. Mỗi hàng là một phép thử độc lập; nếu cần trạng thái đã có, cột thao tác ghi đủ tiền tố tạo trạng thái ấy.

| Hành trình | Thao tác | Kết quả cần thấy |
| --- | --- | --- |
| Giao lại ranh giới | Mở, Đọc một khối, Ngắt, Mở, Đọc một khối | `accepted=1`, `repeated=1`, danh mục chỉ có DOM v1 |
| Đọc hết sau nối lại | Mở, Đọc một khối, Ngắt, Mở, Đọc cả ba khối của lượt nối lại | Hai hàng, DOM v2 còn 2 chỗ; Sự kiện v1 còn 6 |
| Payload thiếu trường | Mở, Đọc hai khối | `wireCursor=b4`, `appliedCursor=a1`, `needsSnapshot=true` |
| Mốc hết hạn | Chọn hành trình rồi Mở | Không có hàng; trạng thái resync, yêu cầu snapshot |
| Snapshot sau lỗi | Chọn invalid, Bắt đầu lại, Mở, Đọc hai khối, Nạp snapshot | Hai hàng đúng dữ kiện, trạng thái closed; không nối lại tự động |
| Đóng có chủ ý | Đóng rồi cố bấm các thao tác đọc/mở | Không có chuyển tiếp; cần Bắt đầu lại |
| Hết fixture | Mở và đọc hết ba khối | Hết dữ kiện, không có công việc chạy nền |
| Đổi select hành trình | Đổi lựa chọn nhưng chưa Bắt đầu lại | Không được đổi mô hình đang chạy |

Bảng dùng đuôi `a1`, `b4` cho gọn; trong snapshot đầy đủ vẫn là chuỗi `course-feed/...`.

### 6.1. Đọc lại điểm ranh giới giao lặp

Sau khi nhận DOM v1 lần đầu:

- Hàng DOM đã có phiên bản 1.
- Nguồn nhận lại mốc `course-feed/a1`.
- Hợp đồng fixture trả lại chính khối ấy.
- Bộ áp dụng so phiên bản trên hàng DOM và bỏ lần nhận lại.
- `repeated` tăng nhưng `accepted` không tăng.

Số lần nhận không bằng số lần áp dụng. Khi viết kiểm thử, phải đối chiếu cả trạng thái lẫn bộ đếm, không chỉ nhìn một hàng cuối.

### 6.2. Một mã không phải một hàng

Trong wire fixture `inherited`, hai bản ghi có cùng `lastEventId`. Đừng đưa fixture này vào danh mục rồi dùng một `Set` ID để kết luận bản ghi thứ hai chắc chắn trùng. Điều được chứng minh là metadata có thể kế thừa, còn tính duy nhất nghiệp vụ phải do hợp đồng phía phát cung cấp.

Trong ba khối danh mục chính, bài chọn gắn mã rõ trên mọi cập nhật. Đó là cách tránh phụ thuộc vào suy luận mơ hồ cho nguồn giả này. Nó không biến metadata thành mã giao dịch phổ quát.

### 6.3. Con trỏ hết hạn không có phép chữa tự động chung

Nếu nguồn chỉ giữ ba khối mà con trỏ nằm ngoài ba khối đó, trang không biết khoảng trống có bao nhiêu bản cập nhật. Bắt đầu từ đầu có thể lặp; bắt đầu từ cuối có thể bỏ sót. Cách phòng thử xử lý là yêu cầu snapshot có mốc đi kèm.

Bạn cần ghi rõ lựa chọn của sản phẩm: cho phép hiển thị dữ liệu cũ có nhãn, tạm dừng thao tác phụ thuộc hoặc thay mô hình từ snapshot. Đừng dùng một spinner chạy vô hạn để che việc chưa biết cách đối chiếu.

## 7. Kiểm thử điều gì và không nhận là đã kiểm thử điều gì

### 7.1. Tự kiểm có thể lặp lại

Nút Chạy tự kiểm logic gọi `runChecks()`. Nó tạo lab riêng nên không thay hành trình đang thấy. Hàm kiểm tra:

- Tách trường và ghép nhiều dòng.
- Dữ liệu rỗng, định danh rỗng, khối chỉ có ID và phần cuối chưa chốt.
- Hai kiểu dấu kết dòng cùng fixture có LF.
- Miền schema, kể cả số chỗ bằng 0.
- Giao lại ranh giới không áp dụng hai lần.
- Mốc nhận khác mốc áp dụng khi schema thất bại.
- Snapshot dừng mô hình và đóng có chủ ý không tự mở lại.

Hãy chạy mã thực tế trong file bạn vừa lưu. Một con số PASS chép sẵn vào bài không xác minh được bản sao đã bị sửa của bạn.

### 7.2. Lớp bằng chứng

| Cách kiểm tra | Có thể kết luận | Không được suy ra |
| --- | --- | --- |
| Parse JavaScript | Các khối mã được kiểm tra hợp cú pháp | Nghiệp vụ đúng |
| Gọi hàm thuần trên fixture | Kết quả đúng với dữ kiện và giả định đó | SSE gốc tuân thủ fixture |
| DOM shim có kiểm soát | Handler, nút và render đi đúng nhánh mô hình | Layout, focus, bàn phím và AT thật |
| Đọc đặc tả | Có cơ sở đối chiếu ngữ nghĩa | Một trình duyệt/đường truyền đã được thử |
| Thử bản HTML trong trình duyệt thật | Kết quả giao diện trong cấu hình đã thử | HTTP SSE thật vì trang không gọi mạng |

Không có kiểm thử live HTTP, MIME của phản hồi thật, proxy, buffering, timing reconnect, header thực tế hoặc bộ giải mã chunk trong demo. Không có phép đo bộ nhớ hay hiệu năng mạng. Kiểm thử những phần đó thuộc một môi trường và hợp đồng tích hợp riêng, không phải bước ngầm của bài này.

### 7.3. Trạng thái lỗi không tiết lộ nguyên nhân hạ tầng

Trong phòng thử, người học biết dữ kiện vì tự chọn hành trình. Ngoài môi trường này, không được nhìn một sự kiện lỗi rồi khẳng định chắc chắn mất mạng, sai quyền hay dịch vụ đã xóa lịch sử. Thông báo giao diện nên nói điều ứng dụng biết, ví dụ “đang chờ kết nối lại” hoặc “cần nạp lại dữ liệu”, còn chẩn đoán phải dựa vào bằng chứng phù hợp.

## Lỗi thường gặp và cách sửa

### Dùng `JSON.parse` cho cả khối wire

**Biểu hiện:** chuỗi chứa `id:`, `event:`, `data:` bị báo lỗi cú pháp JSON.

**Nguyên nhân:** trộn lớp đóng khung với lớp dữ liệu.

**Cách sửa:** chỉ parse chuỗi `data` sau khi đã chốt một bản ghi theo đúng lớp nhận. Trong phòng thử, đó là trường `record.data`.

### Dedupe bằng ID mà chưa có hợp đồng tính duy nhất

**Biểu hiện:** fixture kế thừa chỉ còn ghi chú đầu tiên.

**Nguyên nhân:** coi metadata kế thừa là mã riêng của mọi tác động.

**Cách sửa:** xác định rõ khóa của thao tác hoặc phiên bản thực thể. Với bài này, dedupe danh mục theo `course` và `version`, không theo chuỗi ID đơn lẻ.

### So sánh cursor như số thứ tự

**Biểu hiện:** mã `b4` bị cho là mới hơn `c2` chỉ vì đuôi 4 lớn hơn 2.

**Nguyên nhân:** áp quy tắc không được nguồn công bố.

**Cách sửa:** chỉ nguồn giả biết thứ tự của bảng IDS; client so khớp và xử lý mốc không biết bằng snapshot.

### Dữ liệu lỗi nhưng vẫn tiếp tục nhận như bình thường

**Biểu hiện:** mốc nhận tiến, danh mục thiếu một hàng mà giao diện vẫn báo đồng bộ.

**Nguyên nhân:** lỗi schema bị bỏ qua như một ghi chú không quan trọng.

**Cách sửa:** đặt chính sách lỗi cụ thể. Phòng thử dừng, giữ ảnh chụp có thông báo và yêu cầu snapshot.

### Coi thời gian retry là timeout nghiệp vụ

**Biểu hiện:** spinner tự báo thất bại vì chưa có thông báo đúng tại mốc `retry`.

**Nguyên nhân:** dùng metadata kết nối làm deadline của một nghiệp vụ khác.

**Cách sửa:** định nghĩa freshness hoặc deadline riêng của sản phẩm; không sửa thời gian nền tảng để giả một cam kết chưa tồn tại.

### Hiện dữ liệu cũ nhưng không ghi là cũ

**Biểu hiện:** hàng DOM còn trên trang cạnh thông báo lỗi; người học tưởng hàng vừa được xác nhận.

**Nguyên nhân:** giữ dữ liệu để tránh nhấp nháy nhưng không giữ ngữ nghĩa trạng thái.

**Cách sửa:** hiển thị rõ trạng thái cần snapshot. Nếu chọn xóa danh mục thay vì giữ, kiểm thử và giải thích lựa chọn đó nhất quán.

### Đóng nguồn nhưng vẫn coi là đang nối lại

**Biểu hiện:** giao diện hứa “sắp kết nối” dù người dùng đã dừng.

**Nguyên nhân:** không tách đóng có chủ ý khỏi gián đoạn tạm thời.

**Cách sửa:** một nhãn closed dứt khoát; chỉ hành động tạo phiên/hành trình mới mới bắt đầu lại.

### Mang phần dữ liệu dở sang một nguồn mới

**Biểu hiện:** hai thông báo của hai lượt bị nối thành một tài liệu.

**Nguyên nhân:** giữ bộ đệm parser như dữ liệu nghiệp vụ lâu dài.

**Cách sửa:** tách ngữ cảnh mỗi lượt nhận khỏi checkpoint được giữ; phòng thử chỉ chuyển metadata đã chốt và tạo bộ đệm ID mới khi mở.

## Bài thực hành

Năm bài độc lập đi từ dự đoán định dạng, thay mã opaque và dữ liệu biên tới kiểm thử vòng đời rồi tổng hợp bất biến. Mỗi bài bắt đầu từ bản HTML gốc. Không cộng dồn sửa đổi, không thêm URL, mạng, cookie hoặc nguồn thật.

### Bài 1. Dự đoán trước khi quan sát

Chọn ba wire fixture `idOnly`, `empty`, `tail`. Trước khi bấm Quan sát, ghi số bản ghi, giá trị `wireCursor`, giá trị `discardedTail`.

Giải thích trường hợp nào có một bản ghi với dữ liệu rỗng và trường hợp nào không có bản ghi.

### Bài 2. Tách mã sự kiện khỏi phiên bản

Trong ba cập nhật GOOD, chỉ đổi chuỗi IDS thành `["log/z", "log/a", "log/m"]`. Không đổi thứ tự mảng, payload hoặc cách chọn khối.

Dự đoán danh mục cuối và mã cuối. Thử hành trình ngắt sau khối đầu rồi nối lại. Có cần thay phép so phiên bản không?

### Bài 3. Chỉ nhận trường dữ liệu hợp lệ

Đổi payload khối thứ hai của INVALID thành:

```json
{"course":"events","version":1,"seats":"6"}
```

Không đổi validator. Chạy hành trình invalid. Ghi mốc nhận, mốc áp dụng, số hàng và trạng thái. Sau đó đổi `"6"` thành số `6` và kiểm tra kết quả khác nhau.

### Bài 4. Kiểm thử đóng và giới hạn mở

Dùng `createLab()` từ `sseLessonLab` để tự viết một hàm kiểm tra:

1. Mở rồi ngắt ba lần.
2. Lần mở thứ tư bị từ chối và trạng thái chuyển closed.
3. Sau khi closed, `next()` không đổi mô hình.
4. Một lời gọi `restart("replay")` đưa số lần mở về 0.

Không dùng timeout thật; kiểm tra snapshot trả từ `view()`.

### Bài 5. Thêm một bản cập nhật không mới hơn

Tạo một lab mới chỉ cho bài tập này. Không sửa nguồn hoặc thêm khối vào queue nội bộ; hãy dùng hành trình replay để nhận lại khối đầu, rồi đọc tiếp hết.

Viết hàm assertion so cả `accepted`, `repeated`, hai hàng cuối và việc snapshot trả về không cho caller sửa hàng bên trong lab thông qua `rows[0]`.

Yêu cầu thứ hai quan trọng: `view()` trả bản sao hàng. Nó không đóng băng từng bản sao, nhưng sửa bản sao không được làm đổi dữ liệu nội bộ. Đừng dùng `Object.isFrozen` của hàng để kiểm chứng điều khác với hợp đồng này.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải cho năm bài thực hành</summary>

### Bài 1

- `idOnly`: không có bản ghi, mốc `sample/bookmark`, không còn dữ liệu dở.
- `empty`: một bản ghi có `data === ""`, mốc rỗng, không còn dữ liệu dở.
- `tail`: không có bản ghi; mốc nhận vẫn rỗng; cờ dữ liệu dở đúng.

Ở trường hợp cuối, bộ đệm ID có thể có giá trị tạm nhưng không phải mốc nhận đã chốt.

### Bài 2

Danh mục cuối vẫn là DOM v2 còn 2 chỗ và Sự kiện v1 còn 6 chỗ. Mốc cuối đổi thành `log/m`. So phiên bản vẫn giữ nguyên vì thứ tự các mã opaque không tham gia phép so nghiệp vụ.

Cần đổi IDS trong đúng một chỗ trước khi GOOD và INVALID được tạo. Nếu chỉ sửa văn bản giải thích hoặc sửa IDS sau khi các chuỗi đã được dựng, bạn chưa thay đầu vào của fixture như đề yêu cầu.

### Bài 3

Chuỗi `"6"` bị từ chối vì hợp đồng đòi số nguyên. Mốc nhận là mã khối thứ hai, mốc áp dụng vẫn là mã thứ nhất; chỉ còn hàng DOM v1 và cần snapshot.

Với số `6`, khối thứ hai được nhận, có hai hàng. Đọc khối thứ ba đưa DOM lên v2. Không cần ép chuỗi thành số để “làm nhẹ” lỗi, vì đó là thay hợp đồng chứ không phải sửa validator cho đúng hợp đồng hiện tại. Bộ tự kiểm gốc cố định kỳ vọng hành trình invalid thất bại; nếu bạn đã đổi fixture thành hợp lệ, kiểm tra kết quả mới bằng kỳ vọng của bài tập, không đòi mọi assertion invalid cũ vẫn PASS.

### Bài 4

Đặt hàm sau trong cùng script hoặc dùng API được công bố ở `sseLessonLab`:

```javascript
function checkOpenBudget(createLab) {
  const lab = createLab();
  for (let i = 0; i < 3; i += 1) {
    if (!lab.connect()) throw new Error("Mở trong ngân sách phải được nhận");
    if (!lab.drop()) throw new Error("Nguồn open phải ngắt được");
  }
  if (lab.connect()) throw new Error("Lần mở thứ tư không được chạy");
  const before = JSON.stringify(lab.view());
  if (lab.next()) throw new Error("Không đọc khi closed");
  if (JSON.stringify(lab.view()) !== before) throw new Error("Closed bị sửa");
  lab.restart("replay");
  if (lab.view().opens !== 0 || lab.view().state !== "idle") {
    throw new Error("Restart phải tạo hành trình sạch");
  }
  return true;
}
```

Hàm không kiểm chứng số kết nối HTTP. Nó chỉ kiểm tra hợp đồng ngân sách mở của mô hình.

### Bài 5

```javascript
function checkBoundaryAndCopy(createLab) {
  const lab = createLab();
  lab.connect();
  lab.next();
  lab.drop();
  lab.connect();
  lab.next();
  lab.next();
  lab.next();
  const s = lab.view();
  const dom = s.rows.find(row => row.course === "dom");
  const events = s.rows.find(row => row.course === "events");
  if (s.accepted !== 3 || s.repeated !== 1 ||
      dom.version !== 2 || dom.seats !== 2 ||
      events.version !== 1 || events.seats !== 6) {
    throw new Error("Danh mục hoặc bộ đếm không khớp");
  }
  dom.seats = 9;
  const actual = lab.view().rows.find(row => row.course === "dom");
  if (actual.seats !== 2) throw new Error("Caller đã sửa hàng nội bộ");
  return true;
}
```

Đây là phép kiểm tra bản sao của mô hình, không phải phép thử giao dịch cơ sở dữ liệu hay tính nhất quán nhiều thiết bị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khối chỉ có `id` có thể thay mốc nhận dù ứng dụng không nhận bản ghi dữ liệu?
2. Tên loại sự kiện `course.changed` và khóa `course` trong JSON thuộc hai hợp đồng nào? Nếu loại khác đi nhưng JSON vẫn đúng thì sao?
3. Vì sao hai khóa học đều có version 1 không làm cập nhật thứ hai trở thành cũ? Giả định nào cần giữ khi cùng khóa học có cùng version?
4. Vì sao lấy danh sách mới nhưng giữ một checkpoint không liên quan chưa đủ để tuyên bố đã khôi phục đầy đủ?
5. `retry: 1500` có phải ACK nghiệp vụ, deadline hoặc cam kết kết nối lại đúng 1.500 ms không? Ai sở hữu nối lại trong demo?
6. Vì sao `view()` trả mảng/hàng sao chép vẫn chưa chứng minh checkpoint được lưu bền vững hoặc hệ thống đạt exactly-once?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Khi chốt khối, lớp định dạng có thể cập nhật mốc trước bước xét có dữ liệu để giao hay không. Demo biểu diễn điều đó bằng `wireCursor`; không có `data` thì không có bản ghi nghiệp vụ, nên không được dùng việc tiến mốc làm bằng chứng đã áp dụng hàng.
2. `course.changed` chọn loại ở lớp giao sự kiện, còn `course` chọn thực thể trong payload sau parse/schema. `next()` của lab bỏ loại không thuộc hợp đồng; JSON đúng cú pháp không tự cho phép đi qua bước chọn loại.
3. Phép so được thực hiện theo khóa course, không theo một biến version toàn cục. Với cùng course và cùng version, bài giả định trạng thái giống nhau; nếu nguồn vi phạm giả định ấy, cần hợp đồng phát hiện/hòa giải khác chứ không lén chọn bản đến sau.
4. Snapshot cần mô tả trạng thái gắn với một điểm tiếp tục xác định. Nếu hai dữ kiện không tương ứng, chưa biết khoảng giữa chúng có bị bỏ qua hay giao lại; mô hình chỉ dùng snapshot nhúng được đặt cùng mốc rồi dừng, không chứng minh thuật toán phân tán.
5. Không. Đây là metadata chờ tái lập của lớp nhận, không xác nhận dữ liệu đã dùng hoặc thời hạn nghiệp vụ. Trong demo không có đồng hồ thật; nút điều khiển việc mở lại và giới hạn tối đa ba lần. EventSource gốc có cơ chế nền tảng riêng, không nên vô tình thêm chủ sở hữu thứ hai.
6. Bản sao chỉ bảo vệ dữ liệu trong một lab khỏi sửa qua tham chiếu trả ra. Lab không có lưu trữ bền vững, nhiều thiết bị hay giao dịch; đếm accepted/repeated trong một tiến trình không chứng minh các thuộc tính ấy.

</details>

## Checklist trước khi xuất bản

- [ ] Đọc được các trường phân biệt hoa thường, quy tắc một dấu cách và nhiều dòng data bằng fixture cụ thể.
- [ ] Phân biệt không có trường data, data rỗng và khối chưa được chốt; không tự giao phần cuối dở.
- [ ] Chỉ parse `record.data`, không parse toàn bộ chuỗi wire như JSON.
- [ ] Ghi rõ mã sự kiện là opaque và nguồn giả định nghĩa thứ tự; không so đuôi hoặc thứ tự chữ.
- [ ] So version theo từng course và nêu giả định cùng course/cùng version cùng trạng thái.
- [ ] Kiểm chứng wireCursor tiến nhưng appliedCursor không tiến trong hành trình invalid.
- [ ] Giao lại ranh giới không đổi hàng lần nữa; đối chiếu cả accepted và repeated.
- [ ] Mốc không biết hoặc schema lỗi đều dừng tại cần snapshot, không âm thầm tiếp tục.
- [ ] Snapshot đi cùng mốc, thay toàn bộ mô hình rồi dừng; không tăng bộ đếm sự kiện giả.
- [ ] Đóng có chủ ý không mở lại; lần mở thứ tư bị từ chối; restart tạo hành trình sạch.
- [ ] Bản sao rows từ view không sửa được hàng bên trong lab; output dùng textContent và nhật ký hữu hạn.
- [ ] Báo rõ chưa thử native browser/SSE/HTTP/reconnect timing/keyboard/AT; không dùng số PASS làm bằng chứng mạng hoặc exactly-once.

## Kết luận và giới hạn áp dụng

Một thiết kế SSE dễ giải thích không chỉ biết đăng ký callback. Nó biết đâu là chuỗi dữ liệu đã đóng khung, đâu là mốc lớp nhận, đâu là dữ liệu đã qua hợp đồng và đâu là điểm cần dừng để đối chiếu.

Từ phòng thử này nên giữ lại ba thói quen:

1. Viết hợp đồng định danh và tiếp tục trước khi viết logic “nhận lại”.
2. Tách nhận thông báo khỏi áp dụng mô hình; không gọi hai bước là cùng một xác nhận.
3. Kiểm thử các hành trình lặp, thiếu dữ liệu, đóng có chủ ý và cần snapshot với kết quả hữu hạn.

Bài không cung cấp máy chủ SSE, bộ phân tích chuẩn đầy đủ, cơ chế lưu checkpoint lâu dài hoặc chứng minh exactly-once. Không dùng số assertion của phòng thử thay cho kiểm thử tích hợp của một hệ thống thực.

## Tài liệu tham khảo

- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): định nghĩa nền tảng, trường, parser, mốc và vòng đời. Các chính sách danh mục/snapshot trong bài là thiết kế riêng, không được quy cho chuẩn.
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): đối chiếu nhanh cách lắng nghe và cách trình bày các trường; ưu tiên thuật toán chuẩn khi cần chi tiết chính xác.
- [MDN — MessageEvent.lastEventId](https://developer.mozilla.org/en-US/docs/Web/API/MessageEvent/lastEventId): metadata trên sự kiện.
- [MDN — EventSource.close](https://developer.mozilla.org/en-US/docs/Web/API/EventSource/close): đóng nguồn có chủ ý.
- [WHATWG DOM — EventTarget và dispatching events](https://dom.spec.whatwg.org/#interface-eventtarget): đối chiếu cơ chế listener/giao sự kiện; nó không tự cung cấp hợp đồng lưu checkpoint hay áp dụng dữ liệu.
