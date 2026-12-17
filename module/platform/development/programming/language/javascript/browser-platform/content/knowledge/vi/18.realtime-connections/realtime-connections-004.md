# Mở WebSocket và xử lý open, message, error, close

> **Trọng tâm bài học:** Điều phối bốn sự kiện WebSocket để phân biệt đang chờ mở, có dữ liệu dùng được, đã thấy lỗi và đã kết thúc lượt. **Nguyên tắc cốt lõi:** Chỉ cho lượt còn ownership công bố kết quả; kiểm tra trạng thái và hợp đồng dữ liệu trước thao tác, không biến send hoặc yêu cầu close thành bằng chứng nghiệp vụ đã hoàn tất.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt factory trả đối tượng, sự kiện open và một message đã qua schema bằng từng quan sát riêng.
- Chọn điều kiện cho phép send bằng OPEN và trạng thái controller, không bằng truthiness của readyState.
- Phân loại text, JSON, schema, version và lỗi vận chuyển mà không sửa nửa mô hình.
- Thiết kế đường requestClose, close handler, thay lượt và dispose với trách nhiệm cleanup khác nhau.
- Kiểm chứng listener cũ đã gỡ và callback cũ không còn quyền đổi model của lượt mới.
- Báo đúng phạm vi của kiểm thử nguồn giả, tách khỏi handshake, trình duyệt, bàn phím và công nghệ hỗ trợ.

Một bảng thông tin khóa học có thể nhận thay đổi số chỗ mà không cần tải lại trang. Tuy nhiên, “đã tạo đối tượng”, “kết nối đã mở”, “đã nhận được thông điệp hợp lệ” và “kết nối đã đóng” là bốn kết luận khác nhau. Nếu gom chúng thành một biến boolean, giao diện rất dễ báo đang theo dõi trong khi lượt kết nối đã kết thúc, hoặc giữ nút gửi hoạt động trước khi có thể gửi.

Bài này tổ chức vòng đời quanh bốn sự kiện của API WebSocket. Phần thực hành dùng một nguồn sự kiện được tiêm vào, hoàn toàn ngoại tuyến, để tự điều khiển thứ tự quan sát mà không cần máy chủ. Nó **không tạo WebSocket thật**, không kiểm thử handshake và không mô phỏng toàn bộ giao thức.

## 1. Xác định đúng đối tượng và đúng lời hứa

### 1.1. Tạo đối tượng không phải đợi kết nối thành công

Với API trình duyệt, constructor tạo đối tượng và bắt đầu quá trình thiết lập kết nối. Đối tượng ban đầu ở trạng thái CONNECTING. Constructor không trả một Promise chờ kết nối mở. Vì thế, đặt await trước một đối tượng WebSocket không thay thế việc xử lý sự kiện open. [MDN — WebSocket constructor](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/WebSocket)

Dòng sau chỉ minh họa hình dạng lời gọi, được chú thích để **không chạy**:

```js
// Minh họa ngữ nghĩa constructor, không phải lệnh của phòng thực hành:
// const socket = new WebSocket(FIXED_WSS_URL);
```

Trong một ứng dụng thật, URL và hợp đồng subprotocol phải là cấu hình được quyết định trước. Không coi một chuỗi tạo được đối tượng là bằng chứng đích có tồn tại hay dịch vụ hiểu thông điệp. Bài này không yêu cầu mở địa chỉ nào hoặc thay nguồn giả thành nguồn mạng.

Bốn mốc kết quả nên tách ngay:

| Điểm quan sát | Điều đã biết | Điều chưa được phép kết luận |
| --- | --- | --- |
| Factory/constructor trả về | Có đối tượng để gắn listener | Đã mở, đã đăng ký chủ đề hoặc đã có dữ liệu |
| open | API báo kết nối đã thiết lập | Mọi thông điệp sau đó hợp lệ theo ứng dụng |
| Một message qua kiểm tra | Một bản dữ liệu đáp ứng hợp đồng cục bộ | Kết nối sẽ sống mãi hoặc không bỏ sót cập nhật |
| close | Lượt kết nối đã kết thúc | Tác vụ nghiệp vụ đã hoàn thành thành công |

Khả năng hiểu Promise, EventTarget, JSON, hàm tạo và cập nhật DOM bằng textContent là đủ để theo bài. Không cần cài package hoặc có tài khoản trên dịch vụ bên ngoài.

### 1.2. readyState là trạng thái vận chuyển, không phải toàn bộ trạng thái màn hình

API dùng bốn giá trị:

| Hằng | Số | Ý nghĩa nền tảng |
| --- | --- | --- |
| CONNECTING | 0 | Chưa thiết lập xong |
| OPEN | 1 | Có thể trao đổi |
| CLOSING | 2 | Đang kết thúc hoặc đã gọi close |
| CLOSED | 3 | Đã đóng hoặc không mở được |

Đừng dùng truthiness: cả OPEN, CLOSING và CLOSED đều là số khác 0. Điều kiện cho phép gọi send phải so sánh cụ thể với OPEN. Các trạng thái màn hình như “chưa bắt đầu”, “không tạo được đối tượng”, “dữ liệu đã cũ” hoặc “đã bỏ theo dõi” không nằm trong readyState; ứng dụng phải tự quản lý. [MDN — readyState](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/readyState)

Ví dụ, màn hình có thể đang hiển thị hai khóa học từ bản tin trước trong khi readyState đã là CLOSED. Điều đó không nhất thiết sai, miễn dữ liệu được gắn nhãn đã nhận trước đó và nút gửi đã bị khóa. Sai lầm là giữ nguyên nhãn “đang cập nhật trực tiếp”.

## 2. Phân vai cho bốn sự kiện

### 2.1. open: bật hành động phù hợp, không tự nhận đã hoàn tất nghiệp vụ

open báo đã thiết lập kết nối. Listener có thể mở quyền thực hiện các thao tác ứng dụng cho phép sau đó. Dùng addEventListener giúp giữ rõ từng listener để gỡ khi màn hình không còn sở hữu lượt. [MDN — open event](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/open_event)

Trong phòng thực hành:

1. Tạo lượt mới chỉ chuyển màn hình sang “Đang chờ mở”.
2. Nút Phát sự kiện kế tạo open trong nguồn giả.
3. Nút Gọi send đăng ký mới được mở.
4. Lời gọi send chỉ ghi một yêu cầu đăng ký cố định vào mảng trong bộ nhớ.
5. Chưa có xác nhận nghiệp vụ từ máy chủ nào.

Đăng ký chủ đề là quy tắc của ví dụ, **không phải khả năng subscribe có sẵn trong WebSocket**. Chuỗi JSON đăng ký do ứng dụng định nghĩa. Một dịch vụ khác có thể dùng hợp đồng hoàn toàn khác.

Không tự động gọi lại đăng ký trong mọi render. Render có thể chạy nhiều lần cho cùng một trạng thái. Thao tác đăng ký thuộc controller và chỉ được thực hiện một lần trong mỗi lượt của bài.

### 2.2. message: dữ liệu chưa được giải mã theo hợp đồng ứng dụng

message cung cấp MessageEvent. event.data chứa thông điệp, không mặc định là object JSON. Văn bản và dữ liệu nhị phân đi theo những biểu diễn khác nhau; với nhị phân, binaryType liên quan đến Blob hoặc ArrayBuffer. [MDN — message event](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/message_event)

Bảng số chỗ trong bài chỉ nhận **text JSON nhỏ** với hai hình dạng:

```json
{
  "type": "snapshot",
  "version": 1,
  "courses": [
    { "id": "dom", "seats": 8 },
    { "id": "events", "seats": 5 }
  ]
}
```

```json
{
  "type": "availability",
  "version": 2,
  "courseId": "dom",
  "seats": 6
}
```

Bản snapshot thay toàn bộ mô hình hai khóa học. Bản availability thay số chỗ của một khóa học. Tên hiển thị lấy từ danh mục cố định bên ứng dụng; không dùng chuỗi bên ngoài làm markup.

Các giới hạn **do bài tự chọn**, không phải giới hạn WebSocket:

- Chỉ hai ID dom và events.
- Số chỗ là số nguyên từ 0 đến 30; 0 là giá trị hợp lệ.
- version là số nguyên từ 1 đến 9.
- Một thông điệp text không quá 512 byte UTF-8 khi ứng dụng kiểm tra.
- Snapshot có đúng hai mục, không trùng ID.
- Bản thay đổi phải có version kế tiếp; một khoảng trống đòi lại snapshot.
- Mọi log có tối đa 12 nhãn quan sát, không chứa body thô.

Hãy kiểm tra kiểu trước khi JSON.parse. Việc bắt lỗi cú pháp vẫn không đủ: seats là chuỗi “nhiều” có thể nằm trong JSON hợp lệ nhưng sai schema. Bài từ chối cả thông điệp đó, không ép kiểu và không áp dụng nửa bản dữ liệu.

WebSocket truyền thông điệp, không cấp sẵn kiểu “khóa học”, “snapshot”, “phiên bản danh mục” hoặc cơ chế khôi phục sau khoảng trống. Đó là lớp hợp đồng ứng dụng được giải thích và thử riêng ở đây.

### 2.3. error: tín hiệu hạn chế, không phải chẩn đoán mạng chi tiết

error của WebSocket là Event thông thường, không phải một Response HTTP hoặc một Error có cấu trúc chẩn đoán chuẩn. Không đọc event.status, không hứa event.message có nguyên nhân, không gán mọi error thành “sai mật khẩu”, “máy chủ tắt” hoặc “mất Internet”. [MDN — error event](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/error_event)

Chính sách của bảng mẫu là:

- ghi nhận đã thấy error;
- khóa gửi;
- giữ dữ liệu cũ nhưng đổi nhãn;
- chờ close để kết thúc lượt và thu dọn listener;
- không tự kết nối lại.

Trong đường thất bại, API nền tảng có thể báo error rồi close mà không hề có open. Tài liệu chuẩn còn quy định các sự kiện này trong tác vụ của trình duyệt; việc nguồn giả cho bấm từng bước **không chứng minh có một khoảng thời gian người dùng thao tác được giữa error và close thật**. [WHATWG WebSockets — feedback](https://websockets.spec.whatwg.org/#feedback-from-the-protocol)

Vì không có kết nối thực, lý do “không mở được” trong fixture chỉ là tên ca kiểm thử, không phải phép đo DNS, TLS, proxy, HTTP hay trạng thái dịch vụ.

### 2.4. close: chốt vòng đời và tách khỏi kết quả dữ liệu

close là thông báo lượt kết nối đã đóng. Trình duyệt dùng CloseEvent với các thuộc tính như code, reason và wasClean. Đọc chúng như metadata của việc đóng, không phải xác nhận rằng dữ liệu ứng dụng đã được xử lý. [MDN — close event](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/close_event)

Hai ca được dùng để quan sát:

| Metadata fixture | Ý nghĩa ca học | Không suy ra |
| --- | --- | --- |
| code 1000, wasClean true | Fixture kết thúc bình thường theo kịch bản | Mọi thao tác nghiệp vụ đã được lưu |
| code 1006, wasClean false | Fixture biểu diễn đóng bất thường | Nguyên nhân mạng cụ thể hoặc mã mà máy chủ đã gửi |

Theo RFC 6455, 1005 và 1006 là các giá trị dành cho biểu diễn cục bộ, không phải mã để đưa vào Close frame. Không dùng close(1006) để “đóng do lỗi”. [RFC 6455 — status codes](https://www.rfc-editor.org/rfc/rfc6455.html#section-7.4.1)

Dữ liệu reason có thể là nội dung không do giao diện quyết định. Demo chỉ giữ cờ hasReason, không in nguyên chuỗi. Ngay cả khi muốn hiện reason trong một sản phẩm, cần chính sách nội dung rõ ràng thay vì đưa vào innerHTML hoặc dùng nó làm câu hướng dẫn cho người dùng.

## 3. Gửi và đóng phải đi qua controller

### 3.1. send không phải Promise xác nhận

API send xếp dữ liệu để gửi; nó không trả Promise cho một kết quả nghiệp vụ. Khi còn CONNECTING, lời gọi ném InvalidStateError. Khi CLOSING hoặc CLOSED, API bỏ dữ liệu thay vì báo lỗi hữu ích cho giao diện. Vì vậy controller chủ động chặn trước. [MDN — send](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/send)

Một kiểm tra ở nút là chưa đủ. Mã khác vẫn có thể gọi controller trực tiếp, hoặc trạng thái nguồn đã đổi kể từ lần render trước. Trong demo, cả renderer lẫn subscribe() đều kiểm tra điều kiện, nhưng chỉ điều kiện trong controller quyết định có gọi source.socket.send hay không.

Cũng đừng đổi chữ “đã gọi send” thành “máy chủ đã đăng ký thành công”. Một acknowledgment có type và ID riêng là một hợp đồng khác, không được giả định trong bài.

### 3.2. close() yêu cầu đóng, sự kiện close chốt việc đóng

close() không trả Promise chờ hoàn tất. Mã đóng do trình duyệt cho phép khi truyền rõ là 1000 hoặc phạm vi 3000–4999; reason bị giới hạn theo byte UTF-8, không theo số ký tự JavaScript. Demo chỉ gọi mã 1000 với reason cố định rất ngắn. [MDN — close()](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/close)

Hai tên hàm khác nhau giúp tránh nhầm:

- requestClose(): ý định của người dùng, chuyển UI sang “Đang đóng”.
- handler close: bằng chứng sự kiện kết thúc, chuyển UI sang “Đã đóng”.

Trong nguồn giả, bấm yêu cầu đóng tạo một chuỗi sự kiện kết thúc hữu hạn. Trường hợp đã mở được mô phỏng bằng một close sạch. Trường hợp còn chờ mở được mô phỏng bằng error rồi close bất thường. Đây là **lựa chọn fixture**, không phải một lời hứa rằng mọi máy chủ sẽ phản hồi reason hoặc code giống hệt tham số client gửi.

Nguồn giả không mô phỏng send buffer, closing handshake hoặc thời gian chờ mạng. bufferedAmount luôn bằng 0 chỉ để hoàn thiện bề mặt nhỏ mà bài quan sát; không được đem con số ấy làm bằng chứng về hàng đợi thật.

## 4. Mỗi lượt có quyền cập nhật riêng

Giả sử lượt A đã nhận snapshot. Người học bấm Tạo lượt mới để mở B. Nếu một callback A còn tồn tại và ghi “Đã đóng”, màn hình B có thể bị đổi trạng thái dù B vẫn đang mở.

Bài dùng hai lớp bảo vệ:

1. **Gỡ listener đúng hàm** của lượt cũ.
2. **Kiểm tra ownership** qua object job hiện tại và generation trước khi cập nhật.

Gỡ listener xử lý nguồn sự kiện còn đăng ký. Kiểm tra ownership xử lý ranh giới logic khi một callback đã được giữ lại hoặc khi sau này handler có bước bất đồng bộ. Hai lớp không thay thế nhau.

Lượt mới xóa dữ liệu cũ thay vì kế thừa âm thầm. Đây là quyết định đơn giản cho bài học, không phải quy tắc chung của sản phẩm. Nếu muốn giữ snapshot cũ trong lúc chờ, phải thêm nhãn dữ liệu thuộc lượt trước và quy tắc bàn giao riêng.

dispose khác với requestClose:

| Thao tác | Còn nhận sự kiện để cập nhật UI? | Có thể dùng lại controller cũ? |
| --- | --- | --- |
| requestClose | Còn chờ close của lượt hiện tại | Có thể tạo lượt khác sau đó |
| close được nhận | Lượt kết thúc, gỡ listener | Có thể tạo lượt khác |
| dispose | Thu hồi ngay ownership, gỡ listener, yêu cầu đóng nguồn còn hoạt động | Không; tạo bảng/controller mới |

dispose là ranh giới màn hình không còn muốn theo dõi. Vì vậy nó không đợi close để gỡ listener. Đừng dùng “đã gỡ listener” để khẳng định transport mạng đã đóng ngay tại thời điểm đó; hai trách nhiệm khác nhau.

### Sơ đồ điều phối của phòng thực hành

Sơ đồ chỉ mô tả controller và fixture hữu hạn của bài. Mỗi handler còn kiểm tra ownership trước khi xử lý; đây không phải sơ đồ lịch task của WebSocket native.

```mermaid
flowchart TD
  A["Tạo lượt mới, thu hồi lượt cũ"] --> B{"Factory trả nguồn?"}
  B -->|Không| C["create-error, không có nguồn để theo dõi"]
  B -->|Có| D["connecting, gắn bốn listener"]
  D --> E{"Sự kiện hoặc ý định tiếp theo?"}
  E -->|open| F["open, cho phép đăng ký một lần"]
  E -->|error| G["error, khóa gửi và không suy nguyên nhân"]
  E -->|Yêu cầu đóng| H["closing, chờ tín hiệu kết thúc"]
  F --> I{"Tác động trong lượt đang sở hữu?"}
  I -->|Gửi đăng ký| J["Gọi send cố định, chưa phải acknowledgment"]
  I -->|message| K{"OPEN và đã gọi đăng ký?"}
  K -->|Không| L["Không áp dụng callback"]
  K -->|Có| M{"Kết quả decode?"}
  M -->|accepted| N["Thay rows nguyên khối và version"]
  M -->|ignored| O["Giữ rows, đếm bản không mới hơn"]
  M -->|rejected| P["Giữ rows, đánh dấu cần snapshot nếu có gap"]
  I -->|error| G
  I -->|Yêu cầu đóng| H
  G -->|Nhận close| Q["closed, gỡ listener và giữ metadata nhỏ"]
  H -->|Nhận close| Q
  I -->|close| Q
  Q --> R["Dữ liệu cũ có nhãn, không hứa cập nhật trực tiếp"]
  D -->|Bỏ theo dõi| S["dispose, thu hồi ownership và dọn nguồn"]
  F -->|Bỏ theo dõi| S
```

## 5. Ví dụ hoàn chỉnh: bàn quan sát vòng đời ngoại tuyến

**Hành trình nghiệm thu đầu-cuối:** từ bảng mới, chọn normal rồi tạo lượt, phát open, gọi đăng ký, phát snapshot và availability, cuối cùng phát close. Đầu ra cần đối chiếu là hai hàng DOM 6 chỗ/Sự kiện 5 chỗ, version 2, accepted 2, rejected/ignored 0, phase closed và listenerCount 0; danh mục còn hiện nhưng mang nhãn đã nhận trước đó. Ca failed-open là nhánh ngoại lệ: đi qua error rồi close, không có open hoặc snapshot và không được suy ra nguyên nhân hạ tầng.

### 5.1. Dữ kiện cố định và cách chạy

Tạo một tệp HTML cục bộ và chép **toàn bộ** khối dưới. Mở tệp trong trình duyệt có EventTarget, MessageEvent, DOMException và TextEncoder. Không cần máy chủ, tài khoản, extension hoặc thư viện ngoài.

Bảng có sáu profile:

| Profile | Chuỗi chính | Mục tiêu |
| --- | --- | --- |
| normal | open → snapshot → availability → close | Theo dõi một lượt thành công ở lớp dữ liệu |
| failed-open | error → close | Không giả định mọi lượt có open |
| interrupted | open → snapshot → error → close | Giữ nhãn dữ liệu đã nhận trước |
| wrong-shape | open → snapshot → sai kiểu → availability → close | Không gộp schema với lỗi vận chuyển |
| binary | open → bản hai byte → snapshot → close | Không parse mọi event.data như text JSON |
| create-error | Factory ném trước khi trả đối tượng | Tách thất bại tạo đối tượng với sự kiện bất đồng bộ |

Nút Phát sự kiện kế chỉ phát tối đa một record của kịch bản. Record message chờ người học gọi send đăng ký. Cơ chế chờ này là hợp đồng của **fixture**, không phải một bộ phân tích WebSocket.

Không có timer tự chạy, reconnect tự động, vòng lặp yêu cầu hoặc dữ liệu nhập từ mạng. Mỗi lần tạo nguồn chỉ có tối đa năm record. Khi thay lượt hoặc đóng, phần chưa phát bị bỏ theo quy tắc fixture.

### 5.2. Mã nguồn một tệp

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
<title>Bàn quan sát vòng đời ngoại tuyến</title>
<style>
body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
  font: 1rem/1.6 system-ui,sans-serif; color: #172436; background: #f8fafc; }
fieldset { margin: 1rem 0; border: 1px solid #52677d; }
button,select { font: inherit; margin: .3rem; padding: .4rem; }
:focus-visible { outline: 3px solid #963e00; outline-offset: 3px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #e9eff6; padding: 1rem; }
#status { min-height: 4rem; }
</style>
</head>
<body>
<main>
<h1>Bàn quan sát vòng đời ngoại tuyến</h1>
<p>Chỉ mô phỏng. Không mở WebSocket, không gọi mạng, không lưu dữ liệu.</p>
<label for="profile">Tình huống cố định</label>
<select id="profile">
  <option value="normal">Mở, nhận hai bản, đóng bình thường</option>
  <option value="failed-open">Không mở được</option>
  <option value="interrupted">Mở rồi gián đoạn</option>
  <option value="wrong-shape">Một bản sai kiểu dữ liệu</option>
  <option value="binary">Một bản nhị phân ngoài hợp đồng</option>
  <option value="create-error">Factory mô phỏng ném lỗi</option>
</select>
<fieldset>
<legend>Hành động của người dùng</legend>
<button id="connect" type="button">Tạo lượt mới</button>
<button id="subscribe" type="button">Gọi send đăng ký</button>
<button id="close" type="button">Yêu cầu đóng</button>
<button id="dispose" type="button">Bỏ bảng theo dõi</button>
<button id="reset" type="button">Tạo bảng mới</button>
</fieldset>
<fieldset>
<legend>Điều khiển nguồn giả</legend>
<button id="next" type="button">Phát sự kiện kế</button>
<p id="sourceState"></p>
</fieldset>
<p id="status" role="status" aria-atomic="true"></p>
<h2>Danh mục được chấp nhận</h2>
<p id="freshness"></p>
<ul id="courses"></ul>
<h2>Quan sát có giới hạn</h2>
<pre id="report"></pre>
<button id="checks" type="button">Chạy tự kiểm logic</button>
<pre id="checkResult">Chưa chạy.</pre>
</main>
<script>
"use strict";

const WS = Object.freeze({ CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3 });
const TITLES = Object.freeze({ dom: "DOM căn bản", events: "Sự kiện" });
const SUBSCRIPTION = JSON.stringify({ type: "subscribe", topic: "course-availability" });
const SNAPSHOT = JSON.stringify({
  type: "snapshot", version: 1,
  courses: [{ id: "dom", seats: 8 }, { id: "events", seats: 5 }]
});
const UPDATE = JSON.stringify({
  type: "availability", version: 2, courseId: "dom", seats: 6
});
const WRONG_SHAPE = JSON.stringify({
  type: "availability", version: 2, courseId: "dom", seats: "nhiều"
});
const TEXT_LIMIT = 512;
const encoder = new TextEncoder();

function fixedSteps(profile) {
  const open = { kind: "open" };
  const snapshot = { kind: "message", data: SNAPSHOT };
  const update = { kind: "message", data: UPDATE };
  const clean = { kind: "close", code: 1000, reason: "fixture-done", wasClean: true };
  const broken = { kind: "close", code: 1006, reason: "", wasClean: false };
  switch (profile) {
    case "normal": return [open, snapshot, update, clean];
    case "failed-open": return [{ kind: "error" }, broken];
    case "interrupted": return [open, snapshot, { kind: "error" }, broken];
    case "wrong-shape":
      return [open, snapshot, { kind: "message", data: WRONG_SHAPE }, update, clean];
    case "binary":
      return [open, { kind: "message", data: new Uint8Array([1, 2]).buffer }, snapshot, clean];
    case "create-error":
      throw new DOMException("Factory ngoại tuyến không tạo được đối tượng.", "SyntaxError");
    default: throw new RangeError("Mã tình huống không thuộc danh sách.");
  }
}

// Đây là nguồn sự kiện có điều khiển, KHÔNG phải WebSocket polyfill.
function createFixture(profile) {
  const steps = fixedSteps(profile);
  const socket = new EventTarget();
  const listeners = new Map(
    ["open", "message", "error", "close"].map(type => [type, new Set()])
  );
  const add = socket.addEventListener.bind(socket);
  const remove = socket.removeEventListener.bind(socket);
  socket.addEventListener = (type, callback) => {
    if (listeners.has(type)) listeners.get(type).add(callback);
    add(type, callback);
  };
  socket.removeEventListener = (type, callback) => {
    if (listeners.has(type)) listeners.get(type).delete(callback);
    remove(type, callback);
  };

  let readyState = WS.CONNECTING;
  let index = 0;
  let pending = [];
  const sent = [];
  Object.defineProperties(socket, {
    readyState: { get: () => readyState },
    bufferedAmount: { get: () => 0 },
    binaryType: { value: "blob", writable: true },
    send: { value(data) {
      if (readyState === WS.CONNECTING) {
        throw new DOMException("Fixture chưa mở.", "InvalidStateError");
      }
      if (readyState !== WS.OPEN) return;
      if (data !== SUBSCRIPTION) throw new TypeError("Fixture chỉ nhận đăng ký cố định.");
      if (sent.length === 0) sent.push(data);
    } },
    close: { value(code = 1000, reason = "") {
      if (code !== 1000) throw new RangeError("Fixture chỉ hỗ trợ close(1000).");
      if (typeof reason !== "string" || encoder.encode(reason).byteLength > 123) {
        throw new TypeError("Lý do đóng không thuộc hợp đồng fixture.");
      }
      if (readyState === WS.CLOSING || readyState === WS.CLOSED) return;
      const wasOpen = readyState === WS.OPEN;
      readyState = WS.CLOSING;
      index = steps.length;
      pending = wasOpen
        ? [{ kind: "close", code: 1000, reason: "fixture-stopped", wasClean: true }]
        : [{ kind: "error" }, {
            kind: "close", code: 1006, reason: "", wasClean: false
          }];
    } }
  });

  function nextRecord() { return pending[0] || steps[index] || null; }
  function info() {
    const record = nextRecord();
    const waiting = record?.kind === "message" && sent.length === 0;
    return Object.freeze({
      readyState, sentCount: sent.length,
      remaining: pending.length + (steps.length - index),
      next: waiting ? "chờ đăng ký cố định" : (record?.kind || "hết kịch bản"),
      canStep: Boolean(record) && !waiting,
      listenerCount: [...listeners.values()].reduce((n, set) => n + set.size, 0)
    });
  }
  function step() {
    if (!info().canStep) return false;
    const record = pending.length ? pending.shift() : steps[index++];
    if (record.kind === "open") {
      readyState = WS.OPEN;
      socket.dispatchEvent(new Event("open"));
    } else if (record.kind === "message") {
      if (readyState !== WS.OPEN) return false;
      socket.dispatchEvent(new MessageEvent("message", { data: record.data }));
    } else if (record.kind === "error") {
      readyState = WS.CLOSED;
      socket.dispatchEvent(new Event("error"));
    } else {
      readyState = WS.CLOSED;
      index = steps.length;
      pending = [];
      const event = new Event("close");
      Object.defineProperties(event, {
        code: { value: record.code }, reason: { value: record.reason },
        wasClean: { value: record.wasClean }
      });
      socket.dispatchEvent(event);
    }
    return true;
  }
  return Object.freeze({ socket, step, info, sent: () => sent.slice() });
}

function record(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function seats(value) {
  return Number.isInteger(value) && value >= 0 && value <= 30;
}
function courseId(value) {
  return typeof value === "string" && Object.hasOwn(TITLES, value);
}
function frozenRows(rows) {
  return Object.freeze(rows.map(row => Object.freeze({ ...row })));
}
function decode(data, model) {
  const bad = code => ({ kind: "rejected", code });
  if (typeof data !== "string") return bad("TEXT_REQUIRED");
  if (encoder.encode(data).byteLength > TEXT_LIMIT) return bad("TEXT_LIMIT");
  let value;
  try { value = JSON.parse(data); } catch { return bad("JSON"); }
  if (!record(value) || !Number.isInteger(value.version) ||
      value.version < 1 || value.version > 9) return bad("ENVELOPE");
  if (value.type !== "snapshot" && value.type !== "availability") return bad("TYPE");

  if (value.type === "snapshot") {
    if (!Array.isArray(value.courses) || value.courses.length !== 2) return bad("SCHEMA");
    const ids = new Set();
    const rows = [];
    for (const item of value.courses) {
      if (!record(item) || !courseId(item.id) || !seats(item.seats) ||
          ids.has(item.id)) return bad("SCHEMA");
      ids.add(item.id);
      rows.push({ id: item.id, title: TITLES[item.id], seats: item.seats });
    }
    if (value.version <= model.version) return { kind: "ignored", code: "NOT_NEWER" };
    return { kind: "accepted", version: value.version, rows: frozenRows(rows) };
  }

  if (!courseId(value.courseId) || !seats(value.seats)) return bad("SCHEMA");
  if (value.version <= model.version) return { kind: "ignored", code: "NOT_NEWER" };
  if (model.rows.length === 0 || model.needsSnapshot) return bad("SNAPSHOT_REQUIRED");
  if (value.version !== model.version + 1) return bad("VERSION_GAP");
  return {
    kind: "accepted", version: value.version,
    rows: frozenRows(model.rows.map(row =>
      row.id === value.courseId ? { ...row, seats: value.seats } : row))
  };
}

function createPanel({ makeSource, render }) {
  let generation = 0;
  let current = null;
  let disposed = false;
  let model = Object.freeze({
    phase: "idle", version: 0, rows: frozenRows([]), subscribed: false,
    accepted: 0, rejected: 0, ignored: 0, needsSnapshot: false,
    errorSeen: false, closeInfo: null, trace: Object.freeze([]),
    note: "Chưa tạo lượt."
  });

  function publish(patch, tag) {
    model = Object.freeze({
      ...model, ...patch,
      trace: Object.freeze([...model.trace, tag].slice(-12))
    });
    render(model);
  }
  function release(job) {
    if (!job) return;
    for (const [type, handler] of Object.entries(job.handlers)) {
      job.source.socket.removeEventListener(type, handler);
    }
    const state = job.source.socket.readyState;
    if (state === WS.CONNECTING || state === WS.OPEN) {
      job.source.socket.close(1000, "lesson-stop");
    }
  }
  function connect(profile) {
    if (disposed) return false;
    const id = ++generation;
    const old = current;
    current = null;
    release(old);
    let source;
    try { source = makeSource(profile); }
    catch {
      publish({
        phase: "create-error", rows: frozenRows([]), version: 0,
        subscribed: false, accepted: 0, rejected: 0, ignored: 0,
        needsSnapshot: false, errorSeen: false, closeInfo: null,
        note: "Không tạo được đối tượng của fixture. Chưa có lần mở thành công."
      }, "factory-error");
      return false;
    }
    const job = { id, source, handlers: null };
    const owns = () => !disposed && current === job && generation === id;
    const handlers = {
      open() {
        if (!owns() || source.socket.readyState !== WS.OPEN) return;
        publish({ phase: "open", note: "Đã mở trong fixture; có thể gọi send đăng ký." }, "open");
      },
      message(event) {
        if (!owns() || model.phase !== "open" ||
            source.socket.readyState !== WS.OPEN || !model.subscribed) return;
        const result = decode(event.data, model);
        if (result.kind === "accepted") {
          publish({
            version: result.version, rows: result.rows,
            accepted: model.accepted + 1, needsSnapshot: false,
            note: "Đã chấp nhận một thông điệp theo hợp đồng danh mục."
          }, "message-accepted");
        } else if (result.kind === "ignored") {
          publish({ ignored: model.ignored + 1, note: "Bỏ bản không mới hơn." }, "message-ignored");
        } else {
          publish({
            rejected: model.rejected + 1,
            needsSnapshot: model.needsSnapshot ||
              result.code === "VERSION_GAP" || result.code === "SNAPSHOT_REQUIRED",
            note: "Không áp dụng thông điệp: " + result.code + ". Giữ dữ liệu đã nhận trước."
          }, "message-rejected");
        }
      },
      error() {
        if (!owns()) return;
        publish({
          phase: "error", errorSeen: true,
          note: "Có error trong fixture; chờ close. Không suy nguyên nhân hạ tầng."
        }, "error");
      },
      close(event) {
        if (!owns()) return;
        const closeInfo = Object.freeze({
          code: Number.isInteger(event.code) ? event.code : null,
          wasClean: event.wasClean === true,
          hasReason: typeof event.reason === "string" && event.reason.length > 0
        });
        current = null;
        release(job);
        publish({
          phase: "closed", closeInfo,
          note: "Đã nhận close trong fixture; lượt này kết thúc."
        }, "close");
      }
    };
    job.handlers = handlers;
    source.socket.binaryType = "arraybuffer";
    current = job;
    for (const [type, handler] of Object.entries(handlers)) {
      source.socket.addEventListener(type, handler);
    }
    publish({
      phase: "connecting", rows: frozenRows([]), version: 0,
      subscribed: false, accepted: 0, rejected: 0, ignored: 0,
      needsSnapshot: false, errorSeen: false, closeInfo: null,
      note: "Đã tạo đối tượng; chưa nhận open."
    }, "connect");
    return true;
  }
  function subscribe() {
    if (disposed || !current || model.phase !== "open" || model.subscribed ||
        current.source.socket.readyState !== WS.OPEN) return false;
    try { current.source.socket.send(SUBSCRIPTION); }
    catch {
      publish({ note: "send không hoàn tất lời gọi; chưa xác nhận đăng ký." }, "send-error");
      return false;
    }
    publish({
      subscribed: true,
      note: "Đã gọi send trong fixture; đây không phải xác nhận nghiệp vụ từ máy chủ."
    }, "send-called");
    return true;
  }
  function requestClose() {
    if (disposed || !current) return false;
    const state = current.source.socket.readyState;
    if (state !== WS.CONNECTING && state !== WS.OPEN) return false;
    current.source.socket.close(1000, "lesson-stop");
    publish({ phase: "closing", note: "Đã yêu cầu đóng; chờ close." }, "close-request");
    return true;
  }
  function dispose() {
    if (disposed) return false;
    disposed = true;
    ++generation;
    const old = current;
    current = null;
    release(old);
    publish({
      phase: "disposed", rows: frozenRows([]), subscribed: false,
      note: "Đã bỏ bảng theo dõi, gỡ listener và thu hồi quyền cập nhật."
    }, "dispose");
    return true;
  }
  render(model);
  return Object.freeze({ connect, subscribe, requestClose, dispose, snapshot: () => model });
}

function runChecks() {
  let passed = 0;
  const check = (condition, label) => {
    if (!condition) throw new Error("FAIL: " + label);
    ++passed;
  };
  function rig(profile) {
    let source = null;
    const controller = createPanel({
      makeSource(key) { source = null; source = createFixture(key); return source; },
      render() {}
    });
    controller.connect(profile);
    return { controller, source: () => source };
  }
  const normal = rig("normal");
  check(normal.controller.snapshot().phase === "connecting", "chưa open");
  check(!normal.controller.subscribe(), "không send sớm");
  check(normal.source().info().listenerCount === 4, "bốn listener");
  normal.source().step();
  check(normal.controller.snapshot().phase === "open", "đã open");
  check(!normal.source().info().canStep, "chờ đăng ký");
  check(normal.controller.subscribe(), "send đúng lúc");
  check(!normal.controller.subscribe() && normal.source().sent().length === 1, "không send lặp");
  normal.source().step();
  check(normal.controller.snapshot().rows.length === 2, "nhận snapshot");
  normal.source().step();
  check(normal.controller.snapshot().rows[0].seats === 6, "áp dụng bản2");
  normal.source().step();
  check(normal.controller.snapshot().phase === "closed", "close kết thúc");
  check(normal.source().info().listenerCount === 0, "gỡ listener sau close");
  check(normal.controller.snapshot().closeInfo.code === 1000, "metadata close");

  const bad = rig("wrong-shape");
  bad.source().step(); bad.controller.subscribe(); bad.source().step();
  const before = bad.controller.snapshot().rows;
  bad.source().step();
  check(bad.controller.snapshot().rejected === 1, "từ chối sai kiểu");
  check(bad.controller.snapshot().rows === before, "không sửa rows khi lỗi");
  bad.source().step();
  check(bad.controller.snapshot().version === 2, "bản hợp lệ sau lỗi");
  bad.controller.dispose();

  const failed = rig("failed-open");
  failed.source().step();
  check(failed.controller.snapshot().phase === "error", "error khác close");
  failed.source().step();
  check(failed.controller.snapshot().closeInfo.code === 1006, "mã quan sát1006");
  check(failed.controller.snapshot().accepted === 0, "không giả dữ liệu");
  const binary = rig("binary");
  binary.source().step(); binary.controller.subscribe(); binary.source().step();
  check(binary.controller.snapshot().rejected === 1, "không parse nhị phân như JSON");
  binary.source().step();
  check(binary.controller.snapshot().accepted === 1, "text sau đó vẫn dùng được");
  binary.controller.dispose();

  const closing = rig("normal");
  check(closing.controller.requestClose(), "đóng khi đang chờ");
  check(closing.controller.snapshot().phase === "closing", "chưa tự nhận đã closed");
  check(!closing.controller.subscribe(), "không send khi closing");
  closing.source().step(); closing.source().step();
  check(closing.controller.snapshot().phase === "closed", "đóng trước open");

  const old = rig("normal");
  const oldSource = old.source();
  oldSource.step(); old.controller.subscribe(); oldSource.step();
  old.controller.connect("normal");
  const fresh = old.controller.snapshot();
  oldSource.socket.dispatchEvent(new MessageEvent("message", { data: UPDATE }));
  check(old.controller.snapshot() === fresh, "lượt cũ không ghi đè");
  check(oldSource.info().listenerCount === 0, "lượt cũ gỡ listener");
  check(old.controller.dispose(), "dispose lần1");
  check(!old.controller.dispose(), "dispose lặp không làm thêm");
  check(!old.controller.connect("normal"), "không tái dùng bảng đã dispose");

  const error = rig("create-error");
  check(error.controller.snapshot().phase === "create-error", "factory error tách riêng");
  check(error.source() === null, "không có nguồn giả khi factory thất bại");
  return Object.freeze({ passed });
}

const $ = id => document.getElementById(id);
let lastSource = null;
let controller;
const phaseLabels = Object.freeze({
  idle: "Chưa bắt đầu", connecting: "Đang chờ mở", open: "Đang mở",
  closing: "Đang đóng", closed: "Đã đóng", error: "Đã thấy error",
  "create-error": "Không tạo được đối tượng", disposed: "Đã bỏ theo dõi"
});
function render(model) {
  $("status").textContent = phaseLabels[model.phase] + ". " + model.note;
  const currentData = model.phase === "open" && !model.needsSnapshot;
  $("freshness").textContent = model.rows.length === 0
    ? "Chưa có danh mục được chấp nhận."
    : (currentData ? "Dữ liệu chấp nhận gần nhất" : "Dữ liệu đã nhận trước đó, không hứa đang được cập nhật") +
      ", phiên bản " + model.version + ".";
  $("courses").replaceChildren(...model.rows.map(row => {
    const li = document.createElement("li");
    li.textContent = row.title + ": " + row.seats + " chỗ.";
    return li;
  }));
  const sourceInfo = lastSource?.info() || null;
  $("sourceState").textContent = sourceInfo
    ? "Nguồn giả: readyState=" + sourceInfo.readyState + "; kế tiếp: " +
      sourceInfo.next + "; còn " + sourceInfo.remaining + " sự kiện."
    : "Chưa có nguồn giả.";
  $("report").textContent = JSON.stringify({
    phase: model.phase, subscribed: model.subscribed,
    accepted: model.accepted, rejected: model.rejected, ignored: model.ignored,
    needsSnapshot: model.needsSnapshot, errorSeen: model.errorSeen,
    closeInfo: model.closeInfo, trace: model.trace, sourceInfo
  }, null, 2);
  $("connect").disabled = model.phase === "disposed";
  $("subscribe").disabled = model.phase !== "open" || model.subscribed;
  $("close").disabled = !["connecting", "open"].includes(model.phase);
  $("dispose").disabled = model.phase === "disposed";
  $("next").disabled = !sourceInfo?.canStep || model.phase === "disposed";
}
function newPanel() {
  return createPanel({
    makeSource(profile) {
      lastSource = null;
      lastSource = createFixture(profile);
      return lastSource;
    },
    render
  });
}
controller = newPanel();
$("connect").addEventListener("click", () => controller.connect($("profile").value));
$("subscribe").addEventListener("click", () => controller.subscribe());
$("close").addEventListener("click", () => controller.requestClose());
$("dispose").addEventListener("click", () => controller.dispose());
$("next").addEventListener("click", () => {
  if (controller.snapshot().phase !== "disposed" && lastSource) {
    lastSource.step();
    render(controller.snapshot());
  }
});
$("reset").addEventListener("click", () => {
  controller.dispose();
  lastSource = null;
  controller = newPanel();
});
$("checks").addEventListener("click", () => {
  try { $("checkResult").textContent = JSON.stringify(runChecks()); }
  catch (error) { $("checkResult").textContent = "Tự kiểm thất bại: " + error.message; }
});
</script>
</body>
</html>
```


### 5.3. Đọc ví dụ theo trách nhiệm

**fixedSteps** chọn dữ kiện, không biết DOM. Dữ liệu đều được khai báo trong trang và bị giới hạn. Mã không nhận một URL từ ô nhập, không gọi constructor WebSocket và không gửi gói mạng.

**createFixture** cung cấp một bề mặt nhỏ: socket kiểu EventTarget, readyState, send, close và nút step. Nó không phải polyfill. Đặc biệt:

- Listener-count chỉ đếm bốn loại listener theo cách demo sử dụng; không mô phỏng đầy đủ capture/options của EventTarget.
- close của fixture chỉ nhận mã 1000; không kiểm thử toàn bộ dải mã hợp lệ của native WebSocket.
- send chỉ nhận một chuỗi đăng ký cố định và giữ tối đa một bản; không kiểm thử chuyển đổi BufferSource/Blob hay bộ đệm của native send.
- Close event của fixture là Event được gắn ba thuộc tính cần quan sát, **không phải một CloseEvent được trình duyệt phát từ mạng**.
- binaryType được gán để minh họa cấu hình bề mặt; record nhị phân của fixture đã được tạo sẵn là ArrayBuffer, không chứng minh phép chuyển đổi native.
- error và close được tách thành hai lần bấm để học từng handler, không mô phỏng lịch task của trình duyệt.
- EventTarget phát đồng bộ khi step chạy. Native WebSocket có thuật toán xếp task riêng.

Những khác biệt này là lý do phải ghi “logic với nguồn giả” khi báo kết quả.

**decode** là ranh giới dữ liệu. Nó trả một kết quả phân loại thay vì tự sửa DOM. Snapshot được kiểm tra trọn rồi mới tạo rows mới; không có chuyện mục đầu được áp dụng còn mục sau thất bại. Khi một bản delta bỏ qua version, needsSnapshot giữ lại yêu cầu khôi phục cho đến lúc có snapshot mới hợp lệ.

Một snapshot mới được phép đưa bảng về trạng thái đồng bộ theo hợp đồng bài. Delta cũ có schema hợp lệ được phân loại ignored, không làm giảm version. Delta sai schema bị rejected; thứ tự kiểm tra schema trước phiên bản là một lựa chọn có chủ đích để không che thông điệp sai cấu trúc chỉ vì nó trông cũ.

**createPanel** giữ quyền sở hữu. Handler chỉ biết source của job mình và không tin rằng mọi callback còn được gọi đều có quyền render. current = null và generation thay đổi trước khi nguồn cũ được dọn. Vì vậy hành vi đóng nguồn cũ không được chen vào cập nhật lượt mới.

Factory được tiêm trong ví dụ có hợp đồng trả nguồn ở CONNECTING và chưa phát sự kiện trước khi trả. Renderer là hàm đồng bộ của trang, không tự gọi lại controller và không ném lỗi. Bài không nhận một plugin nguồn hoặc renderer tùy ý rồi hứa vẫn hoạt động; các nhánh kiểm thử bám đúng hợp đồng nhỏ này.

**render** chỉ biểu diễn model. Nó không đăng ký lại listener hoặc tạo nguồn. Mọi chuỗi danh mục đi qua textContent. report chỉ chứa nhãn, bộ đếm và metadata có giới hạn, không in toàn bộ event hay raw JSON.

Bố trí label, button và role=status là chủ đích thiết kế. Nó chưa phải kết luận rằng trải nghiệm bàn phím và trình đọc màn hình đã đạt yêu cầu. Thông báo trạng thái nên được trình bày mà không tự kéo focus sau mỗi bản tin; vẫn cần thử với công cụ thật. [W3C WAI — status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

### 5.4. Vì sao không có xử lý Blob bất đồng bộ trong handler?

Lab chọn text-only để việc “đã nhận”, “đã giải mã” và “đã commit” không bị lẫn. Nếu một handler phải await thao tác giải mã, thứ tự nhận event và thứ tự bước bất đồng bộ hoàn tất không nên bị coi là cùng một thứ.

Khi mở rộng một hợp đồng thật, cần quyết định cách xếp hàng hữu hạn và kiểm tra ownership **sau await**, không chỉ ở đầu handler. Mã hiện tại không có pipeline nhị phân hoặc kiểm thử năng lực đó. Nhận ArrayBuffer rồi từ chối theo hợp đồng bài không có nghĩa WebSocket không hỗ trợ nhị phân.

### 5.5. Giới hạn kích thước ở consumer không phải giới hạn đường truyền

TEXT_LIMIT kiểm tra một chuỗi đã có trong JavaScript. Nó ngăn decoder và bảng áp dụng thông điệp ngoài hợp đồng nhỏ của bài, nhưng không chứng minh trình duyệt chưa từng nhận hoặc cấp phát dữ liệu lớn hơn ở lớp trước.

Tương tự, trace bị cắt còn 12 nhãn giúp nhật ký của demo không tăng vô hạn. Nó không biến WebSocket native thành một API có backpressure đầy đủ. Bài chỉ có vài sự kiện nhúng, không đo thông lượng hoặc bộ nhớ.

## 6. Chạy theo hành trình có kết quả đối chiếu

Mỗi hành trình bắt đầu bằng Tạo bảng mới, rồi chọn profile đã nêu. Không cộng dồn kết quả từ ca trước.

### 6.1. Một lượt bình thường

1. Chọn normal và bấm Tạo lượt mới.
2. phase phải là connecting, source readyState là 0, bốn listener.
3. Nút đăng ký bị khóa. Chưa có rows.
4. Bấm Phát sự kiện kế một lần: phase open, readyState 1.
5. Phát tiếp bị khóa vì record message đang chờ đăng ký.
6. Bấm Gọi send đăng ký: subscribed true, sentCount 1.
7. Phát snapshot: hai khóa học, DOM 8 chỗ, Sự kiện 5 chỗ, version 1.
8. Phát availability: DOM còn 6 chỗ, Sự kiện vẫn 5, version 2.
9. Phát close: phase closed, code 1000, wasClean true, listenerCount 0.
10. Hai hàng vẫn hiện nhưng được gắn nhãn đã nhận trước đó.

accepted phải là 2, rejected và ignored là 0. “Đã đóng bình thường” không bị dịch thành “đã thực hiện một giao dịch”.

### 6.2. Không mở được

Chọn failed-open, tạo lượt rồi phát hai record:

- Sau record thứ nhất: phase error, errorSeen true; không có danh mục.
- Sau record thứ hai: phase closed, closeInfo có code 1006 và wasClean false.
- Nút gửi chưa từng được phép dùng.
- Bốn listener được gỡ khi nhận close.

Nguồn giả đã chuyển readyState sang CLOSED trước khi phát error. Vì vậy phase của ứng dụng và readyState của nguồn có thể không trùng tên. phase error là ghi nhận “đã thấy error và chưa nhận close”, không phải hằng mới của WebSocket.

Không điền “TLS lỗi” hoặc “401” vào báo cáo ca này. Không có phép đo nào như vậy trong bài.

### 6.3. Gián đoạn sau snapshot

Chọn interrupted. Phát open, gọi đăng ký, phát snapshot, phát error rồi close.

Danh mục hai mục vẫn là bản version 1. Khi có error, nhãn chuyển thành dữ liệu đã nhận trước đó. Không giữ nhãn cập nhật trực tiếp. Đến close, metadata kết thúc được ghi nhưng không sửa seats.

Nếu sản phẩm chọn xóa dữ liệu khi ngắt kết nối, đó là chính sách khác; hãy đổi cả mô hình và tiêu chí kiểm thử. Không nên thay riêng màu trạng thái trong CSS rồi gọi là đã xử lý dữ liệu cũ.

### 6.4. JSON hợp lệ nhưng sai schema

Chọn wrong-shape. Sau snapshot, ghi lại rows. Phát record có seats là chuỗi “nhiều”:

- rejected tăng lên 1;
- accepted vẫn là 1;
- version vẫn là 1;
- rows vẫn là object đã chấp nhận trước đó;
- phase vẫn open vì đây là lỗi hợp đồng dữ liệu, không phải sự kiện error vận chuyển.

Phát tiếp UPDATE hợp lệ: version lên 2, DOM còn 6. Bài không tự đóng kết nối chỉ vì một record bị từ chối. Chính sách đóng khi sai hợp đồng có thể hợp lý trong hệ thống khác, nhưng không được gán ngầm vào fixture này.

### 6.5. Nhị phân ngoài hợp đồng

Chọn binary. Mở và đăng ký, rồi phát bản hai byte:

- decoder trả TEXT_REQUIRED;
- không có rows giả;
- rejected bằng 1;
- không gọi JSON.parse trên ArrayBuffer.

Phát snapshot tiếp theo được chấp nhận. Việc tiếp tục hay chấm dứt sau một loại dữ liệu không hỗ trợ là quyết định ứng dụng. Ca này minh họa tiếp tục với dữ liệu được hiểu, không minh họa phát hiện lỗi giao thức native.

### 6.6. Đóng khi còn chờ mở

Với normal, tạo lượt rồi bấm Yêu cầu đóng trước open:

1. Controller chuyển sang closing.
2. Không cho gọi send.
3. Phần open/snapshot/update ban đầu không còn trong lịch nguồn giả.
4. Hai lần phát tiếp cho error và close.
5. Controller kết thúc, không có dữ liệu được chấp nhận.

Điểm cần kiểm là UI không tự đặt closed ngay sau lời gọi close. Việc fixture chọn 1006 cho ca này không phải bằng chứng chính xác về close code trên mọi trình duyệt khi người dùng hủy trong CONNECTING.

### 6.7. Thay lượt và bỏ theo dõi

Mở normal, đăng ký và nhận snapshot. Bấm Tạo lượt mới:

- rows của lượt mới rỗng;
- version trở lại 0;
- nguồn mới ở CONNECTING;
- nguồn cũ đã gỡ listener;
- sự kiện của nguồn cũ không được phép đổi model mới.

Sau đó bấm Bỏ bảng theo dõi. Controller cũ chuyển disposed, xóa rows và không nhận thêm tác động. Muốn tiếp tục, dùng Tạo bảng mới; đừng cố “reset signal” hay thay số generation từ ngoài.

## 7. Kiểm thử đúng ranh giới

### 7.1. Hàm tự kiểm đang chứng minh điều gì?

Nút Chạy tự kiểm logic tạo các controller và fixture độc lập với bảng đang thao tác. Trên bản nguyên gốc, kết quả mong đợi:

```json
{ "passed": 31 }
```

31 là số điều kiện của runChecks, không phải số trường hợp native WebSocket đã kiểm thử. Các nhóm điều kiện gồm:

| Nhóm | Bằng chứng logic |
| --- | --- |
| Trước open | Không gọi send, có đúng bốn listener của job |
| open/đăng ký | Chỉ đăng ký một lần trong lượt |
| Dữ liệu | Snapshot, delta, schema và binary đi đúng nhánh |
| Kết thúc | close gỡ listener, giữ metadata có giới hạn |
| Không mở được | Có thể kết thúc mà không có open |
| Thay lượt | Nguồn cũ không công bố vào model mới |
| dispose | Gỡ listener, thu hồi quyền và không tái dùng controller |
| Factory lỗi | Tách khỏi luồng sự kiện đã tạo được đối tượng |

Một điều kiện “nút disabled” chỉ kiểm được bằng cách quan sát DOM hoặc harness UI tương ứng; test gọi controller không tự bao phủ renderer.

### 7.2. Thử bằng nguồn giả không thay được browser test

Các kiểm tra có thể thực hiện không cần mạng:

- Biên decoder với object JSON nhỏ, schema đã biết và version.
- Snapshot không bị sửa khi từ chối một record.
- Callback cũ không đổi model sau thay lượt/dispose.
- Đăng ký, close request và cleanup có đúng số lần.
- Handler của các nút gọi đúng controller.
- renderer dùng textContent và gắn nhãn dữ liệu cũ.
- Bộ đếm, danh sách và report khớp model trong DOM shim.

Các việc phải ghi **chưa kiểm thử** nếu chưa chạy thật:

- Constructor WebSocket, opening handshake và subprotocol.
- Đường truyền, TLS, HTTP/proxy và các chính sách trình duyệt.
- Native event task ordering, send buffer, binaryType conversion.
- Closing handshake, thời gian kết thúc hoặc lỗi của peer.
- Bàn phím, focus, hiển thị và trình đọc màn hình.
- Bộ nhớ, tải dài hạn, độ trễ và backpressure.

Node có EventTarget/MessageEvent giúp chạy logic JavaScript, không tạo ra một trình duyệt. Một DOM shim chỉ là các phương thức được test điều khiển, không có layout hoặc cây accessibility thật.

### 7.3. Thay phiên bản có chủ đích và kiểm lại

Để kiểm decoder ngoài UI, đặt khối sau **trong cùng script**, trước phần gắn DOM, hoặc trong một harness cùng scope với decode và frozenRows:

```js
const base = {
  version: 1,
  rows: frozenRows([
    { id: "dom", title: "DOM căn bản", seats: 8 },
    { id: "events", title: "Sự kiện", seats: 5 }
  ]),
  needsSnapshot: false
};
const gap = decode(JSON.stringify({
  type: "availability", version: 3, courseId: "dom", seats: 4
}), base);
console.assert(gap.kind === "rejected" && gap.code === "VERSION_GAP");

const old = decode(JSON.stringify({
  type: "availability", version: 1, courseId: "dom", seats: 4
}), base);
console.assert(old.kind === "ignored");

const zero = decode(JSON.stringify({
  type: "availability", version: 2, courseId: "dom", seats: 0
}), base);
console.assert(zero.kind === "accepted" && zero.rows[0].seats === 0);
console.assert(base.rows[0].seats === 8);
```

Bốn điều kiện này kiểm hợp đồng riêng của danh mục. Không có giả định rằng mọi dịch vụ WebSocket dùng version liên tiếp hoặc snapshot hai mục.

## Lỗi thường gặp và cách sửa

### Một biến connected cho mọi tình huống

**Biểu hiện:** UI không phân biệt đang chờ, đang đóng, tạo đối tượng thất bại và đã bỏ theo dõi.

**Nguyên nhân:** Lấy một boolean thay cho cả vận chuyển lẫn vòng đời màn hình.

**Hướng sửa:** Giữ phase ứng dụng có ý nghĩa, dùng readyState để quyết định thao tác vận chuyển cụ thể. Thử cả failed-open và dispose.

### Gọi send ngay sau factory

**Biểu hiện:** Lời gọi có thể xảy ra trước open hoặc nút hiển thị như đã đăng ký dù chưa gửi được.

**Nguyên nhân:** Coi sự tồn tại của đối tượng là khả năng giao tiếp.

**Hướng sửa:** Chặn trong controller bằng OPEN và phase; tách “đã gọi send” khỏi “đã xác nhận nghiệp vụ”. Đừng chỉ sửa disabled trên nút.

### Gán nhãn lỗi mạng cho mọi lỗi dữ liệu

**Biểu hiện:** Profile wrong-shape hiện “Mất kết nối” mặc dù nguồn vẫn OPEN.

**Nguyên nhân:** Parse, schema, UI và error vận chuyển bị gom chung.

**Hướng sửa:** Decoder trả nhánh rejected; handler error chỉ xử lý sự kiện cùng tên. Không suy nguyên nhân HTTP từ một Event.

### Đánh dấu kết thúc trong requestClose

**Biểu hiện:** Màn hình báo đã đóng nhưng vẫn đang chờ sự kiện kết thúc; kiểm thử không nhìn thấy closing.

**Nguyên nhân:** Đồng nhất yêu cầu với bằng chứng hoàn thành.

**Hướng sửa:** requestClose đặt closing, close handler chốt closed. dispose là đường thu hồi ownership riêng, không giả báo transport đã xác nhận.

### Chỉ quan tâm happy path

**Biểu hiện:** Chưa có open mà close tới thì handler thiếu dữ liệu hoặc UI bị kẹt.

**Nguyên nhân:** Cho rằng mọi lượt có chuỗi open → message → close.

**Hướng sửa:** Thử failed-open, factory lỗi, đóng sớm và gián đoạn sau snapshot. Bộ trạng thái phải chịu được lượt chưa có message hợp lệ.

### Thay nguồn nhưng giữ listener cũ

**Biểu hiện:** Một thông điệp hoặc close của lượt trước thay trạng thái lượt mới.

**Nguyên nhân:** Listener không được gỡ bằng đúng hàm hoặc handler không kiểm tra ownership.

**Hướng sửa:** Lưu bộ handler theo job, remove từng hàm, thu hồi current trước dọn; thêm test giữ tham chiếu callback cũ và gọi sau khi thay lượt.

### In event hoặc reason thô lên trang

**Biểu hiện:** UI có một chuỗi kỹ thuật không ổn định, log tăng mãi hoặc nội dung ngoài hợp đồng bị coi là markup.

**Nguyên nhân:** Dùng dữ kiện chẩn đoán như câu thông báo và không giới hạn log.

**Hướng sửa:** Hiển thị nhãn cố định, giữ metadata cần thiết, dùng textContent và giới hạn trace. Không tạo một kênh thu thập dữ liệu thô chỉ để dễ debug.

### Nhận là đã kiểm thử native vì mock cũng có readyState

**Biểu hiện:** Báo đã kiểm handshake, TLS hoặc công nghệ hỗ trợ chỉ từ runChecks.

**Nguyên nhân:** Tên API tương tự bị nhầm với cơ chế nền tảng.

**Hướng sửa:** Ghi rõ lớp kiểm thử, môi trường, số điều kiện và những việc chưa làm. Các thuộc tính của fixture là dữ kiện mô phỏng, không phải phép đo.

## Bài thực hành

Mỗi bài bắt đầu từ mã HTML gốc hoặc một harness mới cùng scope. Không cộng dồn sửa đổi từ bài trước, không thêm URL, máy chủ, tài khoản hay vận chuyển mạng.

### Bài 1. Phân biệt ý định đóng và kết thúc

Dùng profile normal nhưng yêu cầu đóng ngay sau Tạo lượt mới. Viết bảng phase/readyState trước yêu cầu, sau yêu cầu, sau record error, sau record close. Ghi rõ lúc nào đăng ký bị chặn và lúc nào listenerCount về 0.

Kết quả cần nộp: bốn dòng quan sát, giải thích vì sao không có snapshot, và một câu phân biệt metadata fixture với close code native.

### Bài 2. Chứng minh bản sai không sửa một phần mô hình

Trong harness, tạo controller cho wrong-shape, đi tới snapshot rồi giữ tham chiếu rows. Phát bản sai kiểu, kiểm tra rows vẫn là cùng tham chiếu, version chưa đổi và rejected tăng. Phát bản UPDATE sau đó, kiểm version 2 và DOM 6 chỗ.

Kết quả cần nộp: một hàm chạy độc lập dùng createPanel/createFixture và năm điều kiện có nhãn. Không đổi lỗi schema thành error của nguồn.

### Bài 3. Kiểm khoảng trống và khôi phục snapshot

Dùng decode trực tiếp với base version 1. Thử một delta version 3. Sau đó mô phỏng trạng thái needsSnapshot true:

- Delta version 2 vẫn bị chặn vì cần snapshot.
- Snapshot version 4 hợp lệ được chấp nhận.
- Bộ controller, khi áp dụng một snapshot được nhận, phải bỏ needsSnapshot.

Kết quả cần nộp: phân loại của ba input và giải thích vì sao “bỏ mọi version không phải kế tiếp” không nên áp dụng mù cho snapshot. Không thêm cơ chế kết nối lại.

### Bài 4. Thu hồi quyền của callback đã được giữ

Tạo một makeSource bọc fixture, đồng thời giữ lại các handler đăng ký theo type để kiểm thử. Mở A, đăng ký, nhận snapshot. Tạo B rồi chủ động gọi handler message và close đã giữ của A.

Kết quả cần nộp: model B không thay đổi, source A không còn listener của panel, dispose B không được phục hồi bởi callback cũ. Test này cố ý gọi callback đã giữ trong harness; không khẳng định native WebSocket phát message sau khi đã CLOSED.

### Bài 5. Thêm một ca kết thúc hợp lệ không có dữ liệu

Thêm profile empty-session với kịch bản chỉ open rồi close 1000 sạch, không message. Thêm option và một test riêng. Không sửa normal và không thay runChecks gốc chỉ để cho qua.

Kết quả cần nộp: close kết thúc, accepted 0, rows rỗng, không hiện nhãn “danh mục rỗng đã được máy chủ xác nhận”. Giải thích vì sao chưa nhận snapshot khác với nhận snapshot có danh sách rỗng theo một hợp đồng khác.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và cách kiểm chứng cho năm bài thực hành</summary>


### Bài 1

Bảng đúng theo **fixture của bài**:

| Điểm | phase | readyState | Listener của panel |
| --- | --- | --- | --- |
| Vừa tạo | connecting | 0 | 4 |
| Sau yêu cầu đóng | closing | 2 | 4 |
| Sau error | error | 3 | 4 |
| Sau close | closed | 3 | 0 |

Đăng ký bị chặn ở cả bốn điểm. close của fixture thay lịch chưa phát bằng error/close, nên open và snapshot cũ không được phát. Đây không phải phép thử close code hoặc thời gian đóng của trình duyệt thật.

### Bài 2

Đặt hàm trong cùng scope với các hàm của demo:

```js
function checkSchemaRecovery() {
  let source;
  const panel = createPanel({
    makeSource(profile) { source = createFixture(profile); return source; },
    render() {}
  });
  const require = (ok, label) => { if (!ok) throw new Error(label); };
  panel.connect("wrong-shape");
  source.step();
  panel.subscribe();
  source.step();
  const rows = panel.snapshot().rows;
  source.step();
  require(panel.snapshot().rows === rows, "rows không bị thay sau bản sai");
  require(panel.snapshot().version === 1, "version giữ nguyên");
  require(panel.snapshot().rejected === 1, "đếm lỗi schema");
  source.step();
  require(panel.snapshot().version === 2, "nhận bản kế tiếp hợp lệ");
  require(panel.snapshot().rows[0].seats === 6, "sửa đúng DOM");
  panel.dispose();
  return 5;
}
```

Lỗi của bài không phải “JSON không parse được”. Chuỗi JSON parse được, nhưng giá trị seats sai kiểu. Controller chỉ tạo rows mới khi decoder trả accepted.

### Bài 3

Delta 3 bị VERSION_GAP. Với needsSnapshot true, delta 2 bị SNAPSHOT_REQUIRED. Snapshot 4 có hai mục đúng schema được accepted vì snapshot tự cung cấp toàn bộ hai mục của hợp đồng. Controller đặt needsSnapshot false khi nhận kết quả accepted.

Đây là cách cục bộ duy trì tính nhất quán cho bộ dữ liệu nhỏ. Nó không chứng minh có thể khôi phục một hệ thống bất kỳ chỉ bằng một số version. Tính đầy đủ của snapshot và ý nghĩa version phải do hợp đồng dịch vụ xác định.

Để kiểm cả ranh giới decoder lẫn việc controller bỏ cờ, đặt hàm sau trong cùng script với demo. Các message tổng hợp chỉ dùng đúng dữ kiện nhỏ của bài; không có nguồn mạng hoặc giả định lịch event native.

```js
function checkGapRecovery() {
  let source;
  const panel = createPanel({
    makeSource(profile) { source = createFixture(profile); return source; },
    render() {}
  });
  let passed = 0;
  const require = (ok, label) => {
    if (!ok) throw new Error(label);
    ++passed;
  };
  panel.connect("normal");
  source.step(); panel.subscribe(); source.step();
  const base = panel.snapshot();
  const delta3 = JSON.stringify({
    type: "availability", version: 3, courseId: "dom", seats: 4
  });
  const delta2 = JSON.stringify({
    type: "availability", version: 2, courseId: "dom", seats: 4
  });
  const fresh = JSON.stringify({
    type: "snapshot", version: 4,
    courses: [{ id: "dom", seats: 4 }, { id: "events", seats: 3 }]
  });
  require(decode(delta3, base).code === "VERSION_GAP", "delta3 có khoảng trống");
  source.socket.dispatchEvent(new MessageEvent("message", { data: delta3 }));
  require(panel.snapshot().needsSnapshot, "controller giữ nhu cầu snapshot");
  const blocked = panel.snapshot();
  require(decode(delta2, blocked).code === "SNAPSHOT_REQUIRED", "delta2 vẫn bị chặn");
  source.socket.dispatchEvent(new MessageEvent("message", { data: delta2 }));
  require(panel.snapshot().rows === base.rows, "hai bản lỗi không sửa rows");
  require(decode(fresh, panel.snapshot()).kind === "accepted", "snapshot4 đủ hợp đồng");
  source.socket.dispatchEvent(new MessageEvent("message", { data: fresh }));
  require(panel.snapshot().version === 4 && panel.snapshot().rows[0].seats === 4,
    "công bố toàn bộ snapshot4");
  require(!panel.snapshot().needsSnapshot, "controller bỏ cờ sau snapshot");
  panel.dispose();
  return passed;
}
```

Kết quả là 7 điều kiện. Việc đẩy trực tiếp ba MessageEvent trong harness kiểm nhánh ứng dụng khi nguồn vẫn OPEN và đã đăng ký; không phải kiểm cách WebSocket nhận/giao message từ mạng.


### Bài 4

Giữ callback trong factory test không làm mất callback khi remove; đó là ý đồ để kiểm lớp ownership độc lập với lớp gỡ listener. Một phiên bản kiểm thử đầy đủ:

```js
function checkHeldCallbacks() {
  const created = [];
  let source;
  const panel = createPanel({
    makeSource(profile) {
      const fixture = createFixture(profile);
      const held = new Map();
      const add = fixture.socket.addEventListener.bind(fixture.socket);
      fixture.socket.addEventListener = (type, handler) => {
        held.set(type, handler);
        add(type, handler);
      };
      source = fixture;
      created.push({ fixture, held });
      return fixture;
    },
    render() {}
  });
  const require = (ok, label) => { if (!ok) throw new Error(label); };
  panel.connect("normal");
  source.step(); panel.subscribe(); source.step();
  const old = created[0];
  panel.connect("normal");
  const before = panel.snapshot();
  old.held.get("message")(new MessageEvent("message", { data: UPDATE }));
  old.held.get("close")({ code: 1000, reason: "fixture", wasClean: true });
  require(panel.snapshot() === before, "callback A không đổi B");
  require(old.fixture.info().listenerCount === 0, "gỡ listener A");
  panel.dispose();
  const disposed = panel.snapshot();
  created[1].held.get("open")();
  require(panel.snapshot() === disposed, "dispose thu hồi callback B");
  return 3;
}
```

Nếu chỉ test bằng dispatchEvent sau remove, rất có thể test mới chứng minh listener đã gỡ, chưa chứng minh ownership có ích. Hai kiểu test bổ sung cho nhau.

### Bài 5

Thêm đúng nhánh sau trong switch của fixedSteps:

```js
case "empty-session": return [open, clean];
```

Thêm option bằng cách sửa HTML tĩnh tương ứng. Một test độc lập cùng scope:

```js
function checkEmptySession() {
  let source;
  const panel = createPanel({
    makeSource(profile) { source = createFixture(profile); return source; },
    render() {}
  });
  panel.connect("empty-session");
  source.step();
  source.step();
  const state = panel.snapshot();
  if (state.phase !== "closed" || state.accepted !== 0 ||
      state.rows.length !== 0 || source.info().listenerCount !== 0) {
    throw new Error("Lượt không dữ liệu chưa kết thúc đúng.");
  }
  return 4;
}
```

Không cần gọi subscribe để ca này kết thúc vì không có record message chờ đăng ký. Câu nhãn đúng là “Chưa có danh mục được chấp nhận”, không phải “Máy chủ có 0 khóa học”.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao dùng await trước một đối tượng WebSocket không thay thế được việc xử lý open?
2. readyState bằng 3 và phase bằng error có mâu thuẫn trong fixture không? Chúng mô tả hai điều gì?
3. Vì sao send trả về mà không ném lỗi vẫn chưa cho phép gắn nhãn “máy chủ đã đăng ký thành công”?
4. Một message cũ có schema sai được decoder xử lý ở lớp nào trước: version hay schema? Chính sách đó giúp phân biệt điều gì?
5. Gỡ listener và kiểm tra ownership khác nhau ra sao khi một callback đã được harness giữ tham chiếu?
6. code 1000 và wasClean true có chứng minh snapshot đầy đủ hay việc dùng bàn phím đã đạt yêu cầu không? Cần loại bằng chứng nào khác?

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. Constructor trả đối tượng, không trả Promise mở kết nối. await không có điều kiện chờ open trong hợp đồng ấy; cần listener để chuyển trạng thái và chỉ mở thao tác phù hợp khi sự kiện đến.
2. Không. readyState 3 là trạng thái nguồn; phase error ghi rằng controller đã thấy error nhưng chưa xử lý close. Fixture cố ý tách hai sự kiện thành hai lần bước, không hứa native có khoảng tương tác như vậy.
3. send chỉ yêu cầu xếp dữ liệu để gửi. Demo còn chỉ ghi một chuỗi vào mảng của nguồn giả; acknowledgment nghiệp vụ cần hợp đồng riêng và chưa tồn tại ở đây.
4. Schema của snapshot/delta được kiểm trước phép so version trong nhánh tương ứng. Bản sai cấu trúc phải là rejected thay vì bị che thành ignored chỉ vì version trông cũ; cả hai nhánh đều không sửa rows.
5. removeEventListener dừng đăng ký của panel tại nguồn. Ownership chặn cả lời gọi trực tiếp tới callback đã giữ, nên test callback cũ sau khi thay job bổ sung bằng chứng mà dispatch sau remove chưa cung cấp.
6. Không. Metadata đó chỉ nói về kết thúc trong fixture; dữ liệu cần kiểm schema/version/hành trình, còn bàn phím và công nghệ hỗ trợ cần thao tác trên trình duyệt/công cụ thật. Node hay DOM shim không đủ để xác nhận các lớp đó.

</details>

## Checklist trước khi xuất bản

- [ ] Factory trả đối tượng không được báo là đã open; create-error được tách khỏi failed-open.
- [ ] Controller chặn send trước OPEN, khi closing/closed/error/disposed và khi đã đăng ký trong lượt.
- [ ] Thông báo phân biệt “đã gọi send” với acknowledgment nghiệp vụ chưa có trong bài.
- [ ] Text/JSON/schema/version đi qua các nhánh riêng; bản sai không sửa rows hoặc version đã nhận.
- [ ] Số chỗ 0 vẫn hợp lệ; snapshot hai ID được nhận nguyên khối hoặc bị từ chối nguyên khối.
- [ ] VERSION_GAP giữ needsSnapshot; delta tiếp theo không tự bỏ cờ, snapshot mới hợp lệ mới khôi phục theo hợp đồng.
- [ ] requestClose đặt closing và chờ close; không dùng close(1006) như mã gửi.
- [ ] close handler giữ metadata nhỏ, gỡ đủ bốn listener và không dịch wasClean thành kết quả nghiệp vụ.
- [ ] Thay job/dispose thu hồi ownership trước cleanup; test gọi callback cũ đã giữ không đổi model mới.
- [ ] Dữ liệu sau error/close có nhãn đã nhận trước; reason/raw JSON không được chèn thành markup hay log vô hạn.
- [ ] Các hành trình và năm bài thực hành chạy độc lập, không mở mạng, không thêm endpoint hoặc dữ liệu thật.
- [ ] Báo riêng kiểm thử logic/DOM shim; native handshake, binary conversion, bàn phím, AT và bộ nhớ còn NOT_TESTED nếu chưa có bằng chứng.

## Ranh giới bằng chứng và kết luận

Điều cần giữ lại không phải một câu lệnh constructor mà là cách ra quyết định:

- Tạo đối tượng và nhận open là hai mốc.
- open, message, error và close có trách nhiệm khác nhau.
- Schema của ứng dụng phải được kiểm tra trước khi cập nhật dữ liệu.
- send không tự xác nhận nghiệp vụ; close request không tự xác nhận kết thúc.
- Gỡ listener, thu hồi ownership và đóng nguồn là các trách nhiệm liên quan nhưng không đồng nhất.
- Dữ liệu đã nhận trước vẫn có thể hiển thị, miễn không bị gọi nhầm là đang cập nhật.
- Một nguồn giả hữu hạn giúp kiểm logic, không thay handshake hoặc kiểm thử người dùng.

Mã trong bài đã được kiểm cú pháp và chạy logic trong môi trường Node với API sự kiện có sẵn cùng các shim được điều khiển cho giao diện. Những kết quả đó không bao gồm WebSocket native, HTTP/TLS, bàn phím, công nghệ hỗ trợ hoặc hành vi bộ nhớ. Khi đánh giá một bản chuyển sang sản phẩm, hãy báo riêng bằng chứng cho từng lớp; đừng kế thừa nhãn “đã thử” từ fixture.

## Tài liệu tham khảo

- [WHATWG WebSockets](https://websockets.spec.whatwg.org/): chuẩn API, trạng thái và phản hồi từ giao thức; đọc bản hiện hành để phân biệt hành vi native với bề mặt fixture.
- [WHATWG DOM — EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): tra đăng ký, gỡ listener và dispatch; không đồng nhất lớp sự kiện với vận chuyển WebSocket.
- [RFC 6455, mục 7](https://www.rfc-editor.org/rfc/rfc6455.html#section-7): giao thức kết thúc và ý nghĩa status code; không dùng mã dành riêng như mã gửi từ JavaScript.
- [MDN — open](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/open_event), [message](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/message_event), [error](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/error_event), [close](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/close_event): tra kiểu sự kiện, thuộc tính và cách gắn listener.
- [MDN — send()](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/send) và [close()](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/close): tra hợp đồng phương thức, ngoại lệ và giới hạn; không suy ra application acknowledgment.
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): định hướng thông báo thay đổi mà không tự lấy focus; không phải chứng nhận khả năng tiếp cận của demo.
