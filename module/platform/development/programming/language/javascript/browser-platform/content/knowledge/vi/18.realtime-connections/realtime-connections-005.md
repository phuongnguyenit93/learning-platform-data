# Thiết kế thông điệp, phiên bản giao thức và xác thực kết nối

> **Trọng tâm bài học:** Thiết kế thông điệp có phiên bản và mốc dữ liệu rõ ràng, rồi tách việc hiểu thông điệp khỏi quyết định được dùng dữ liệu. **Nguyên tắc cốt lõi:** Chỉ công bố snapshot hoặc update sau khi hợp đồng và trạng thái lượt đều cho phép; danh tính, quyền và việc thu hồi phải do dịch vụ sở hữu, không suy ra từ `open` hay JSON hợp lệ.

Một kết nối đã mở chỉ cho biết có thể trao đổi dữ liệu ở tầng vận chuyển. Nó chưa trả lời ba câu hỏi của ứng dụng: hai đầu có hiểu cùng một hợp đồng thông điệp không, danh tính nào đã được dịch vụ chấp nhận, và danh tính đó có quyền nhận tập dữ liệu đang yêu cầu không.

Bài này thiết kế một luồng cập nhật danh mục khóa học trong JavaScript phía trình duyệt. Phần thực hành là một **mô hình ngoại tuyến đóng**, chạy bằng từng bước bấm tay. Không có máy chủ, yêu cầu HTTP, WebSocket thật, cookie, token, tài khoản hoặc thao tác đăng nhập. Các nhãn quyền trong mô hình là dữ kiện do bộ thử cung cấp, không phải cách triển khai xác thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vận chuyển, hợp đồng thông điệp, danh tính và quyền bằng bốn câu hỏi kiểm tra riêng.
- Thiết kế envelope với schema, type, stream, seq và revision, nêu đúng vai trò từng trường.
- Đối chiếu phiên bản WebSocket, subprotocol, phiên bản schema và revision dữ liệu mà không dùng chúng thay cho nhau.
- Xác định trách nhiệm dịch vụ và giới hạn của cổng authority giả lập, không coi cờ giao diện là bằng chứng quyền.
- Kiểm chứng việc nhận nguyên snapshot, áp dụng update và dừng khi lệch schema, thứ tự hoặc revision.
- Viết phép đối chiếu cho thu hồi quyền, dispose và callback cũ bằng fixture hữu hạn, đồng thời ghi rõ phần chưa thử trên trình duyệt.

## 1. Bối cảnh và kiến thức cần có

Bạn nên biết object, mảng, JSON, callback và các sự kiện vòng đời cơ bản của WebSocket. Các mục sau đi từ ranh giới trách nhiệm tới hợp đồng dữ liệu, rồi kiểm chứng từng chuyển trạng thái bằng danh mục ngoại tuyến.

Trong bài, từ **giao thức ứng dụng** chỉ thỏa thuận của luồng danh mục. Nó không có nghĩa là tự viết lại WebSocket, cơ chế bắt tay hay lớp bảo mật của trình duyệt.

## 2. Tách bốn ranh giới trước khi thiết kế JSON

### 2.1. Vận chuyển, hợp đồng, danh tính và quyền

Bảng sau là cách đặt câu hỏi của thiết kế này, không phải bốn giá trị có sẵn trên đối tượng WebSocket:

| Ranh giới | Câu hỏi cần trả lời | Điều không thể suy ra chỉ từ nó |
| --- | --- | --- |
| Vận chuyển | Kênh đã mở hay đã đóng? | Không chứng minh dữ liệu đúng schema |
| Hợp đồng | Hai đầu đang nói phiên bản nào? | Không chứng minh người dùng đã đăng nhập |
| Danh tính | Dịch vụ đã xác nhận chủ thể nào? | Không mặc nhiên cho phép mọi danh mục |
| Quyền | Chủ thể đó được đọc tài nguyên nào, còn hiệu lực không? | Không chứng minh mọi thông điệp sau đều hợp lệ |

WHATWG định nghĩa WebSocket có trạng thái vận chuyển và thuộc tính subprotocol được dịch vụ chọn. API đó không tự cung cấp trạng thái nghiệp vụ như “được xem khóa học” cho ứng dụng. [WHATWG WebSockets: giao diện](https://websockets.spec.whatwg.org/#the-websocket-interface)

Giả sử trang đang hiển thị “Đã kết nối”. Nếu hệ thống vẫn đang xác định quyền đọc, nhãn đó phải nói rõ **đã mở kênh, chưa có dữ liệu được chấp nhận**. Một biến duy nhất mang tên connected khiến người viết mã dễ dựng danh mục quá sớm.

Ví dụ khác: một người được phép xem danh mục công khai nhưng không được phép xem tiến độ cá nhân. Cùng một kênh không biến hai tài nguyên thành cùng một phạm vi quyền. Bài này chỉ dùng hai khóa học giả và không có tiến độ cá nhân.

### 2.2. Xác thực không phải một thuộc tính của chuỗi JSON

Một thông điệp có trường user hoặc một cờ authorized không tự chứng minh nguồn gửi có quyền. Dịch vụ phải xác định danh tính, kiểm tra quyền trước khi cấp dữ liệu và áp lại chính sách khi cần. Kiểm tra phía trình duyệt chỉ bảo vệ tính nhất quán của giao diện, không thay cho kiểm soát truy cập phía dịch vụ.

RFC 6455 không ấn định một cơ chế xác thực duy nhất cho mọi máy chủ WebSocket. Vì vậy không nên suy ra một công thức đăng nhập chung từ việc API có sự kiện open. [RFC 6455, mục 10.5](https://www.rfc-editor.org/rfc/rfc6455.html#section-10.5)

Trong mô hình phía dưới, sự kiện authority **không nằm trong JSON nhận được**. Nó là một cổng thử riêng được gắn nhãn rõ. Người học không được thêm một nút “tự cấp quyền” rồi coi đó là xác thực. Trong sản phẩm thật, quyết định này phải xuất phát từ phần dịch vụ và cơ chế phiên đã được thiết kế, kiểm tra riêng.

### 2.3. Những trách nhiệm phải được giao về đúng nơi

Thiết kế thực tế cần ghi rõ ít nhất các chủ sở hữu sau:

- Phần dịch vụ: xác thực, kiểm tra quyền theo tài nguyên, chính sách hết hạn và thu hồi.
- Bộ thích nghi vận chuyển: mở/đóng kênh theo cấu hình được ứng dụng quản lý và chuyển sự kiện tới controller.
- Bộ giải mã: kiểm tra loại dữ liệu, phiên bản và cấu trúc, trả lỗi hữu hạn.
- Controller: quyết định lúc nào được công bố, xử lý mất nhất quán và dừng theo vòng đời.
- Renderer: hiển thị mô hình đã được chấp nhận, không nhận chuỗi dữ liệu thô để ghép HTML.

Không cần ép năm trách nhiệm thành năm file. Điều cần kiểm tra là một thay đổi ở nhãn giao diện không vô tình thay đổi quyết định quyền, và một thay đổi schema không làm rải điều kiện khắp các nút.

## 3. Thiết kế envelope có ý nghĩa cụ thể

### 3.1. Một thông điệp của luồng danh mục

Envelope cập nhật trong bài có hình dạng:

```json
{
  "v": 1,
  "type": "course.updated",
  "stream": "catalog-main",
  "seq": 1,
  "payload": {
    "courseId": "dom",
    "revision": 11,
    "title": "DOM thực hành"
  }
}
```

Mỗi trường trả lời đúng một câu hỏi:

| Trường | Hợp đồng của bài | Không dùng thay cho |
| --- | --- | --- |
| v | Schema envelope phiên bản 1 | Quyền hoặc phiên bản khóa học |
| type | snapshot hoặc course.updated | Tên sự kiện DOM tùy ý |
| stream | Chỉ catalog-main | URL, tên tài khoản hay bí mật |
| seq | Số thứ tự trong lần đồng bộ này | Thời gian đồng hồ |
| payload | Dữ liệu có schema theo type | Một object tùy ý để trộn vào state |
| payload.revision | Revision danh mục sau khi áp dụng | Phiên bản giao thức |

Đây là lựa chọn của phòng thử, không phải tên trường chuẩn bắt buộc của WebSocket. Một hệ thống khác có thể dùng cấu trúc khác, nhưng vẫn cần trả lời các câu hỏi tương đương.

### 3.2. JSON hợp lệ chưa đủ

JSON là định dạng trao đổi dữ liệu; nó không tự định nghĩa schema danh mục của ứng dụng. [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) Việc JSON.parse trả về một giá trị chỉ hoàn tất bước giải mã cú pháp. Nó không xác nhận giá trị đó có đúng type, stream, seq hoặc tập khóa học của bài. [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse)

Bài áp dụng thứ tự kiểm tra cục bộ:

1. Dữ liệu đầu vào là chuỗi, tối đa 1.024 UTF-16 code unit.
2. Giải mã JSON một lần.
3. Envelope là object, có đúng các trường đã công bố.
4. v, type, stream và seq thuộc miền giá trị cho phép.
5. payload đúng schema của type.
6. Controller đối chiếu thông điệp với trạng thái hiện tại.
7. Chỉ sau đó mới tạo ảnh chụp state mới và công bố.

Giới hạn code unit ở bước 1 không phải giới hạn byte trên mạng. Nó cũng không hoàn tác chi phí trình duyệt đã nhận thông điệp. Trong sản phẩm thật, dịch vụ và lớp vận chuyển cần ngân sách kích thước riêng; phòng thử chỉ đặt một giới hạn rõ cho dữ liệu mà nó tự tạo.

### 3.3. Snapshot và update không có cùng tiền điều kiện

Hợp đồng đóng của bài bắt đầu bằng snapshot:

- seq bằng 0.
- Có đúng hai khóa học dom và events, mỗi khóa một lần.
- revision là số nguyên an toàn dương.
- Tiêu đề là chuỗi đã bỏ khoảng trắng hai đầu, dài 1–40 code unit.

Sau snapshot, controller nhận update:

- seq mới phải bằng nextSeq.
- revision mới phải bằng revision hiện tại cộng 1.
- courseId phải trỏ tới một trong hai mục đã có.
- Chỉ title của mục đó được thay, không đổi mục còn lại.

Không nhận một snapshot thứ hai trong cùng lượt. Muốn đồng bộ lại, người học bắt đầu lượt mới từ đầu. Đây là cách giới hạn trạng thái của bài; không phải khẳng định mọi hệ thống đều phải dùng quy tắc đó.

### 3.4. Định danh không tự tạo exactly-once

seq nhỏ hơn nextSeq được mô hình xem là bản phát lại đã xử lý và bỏ qua. seq lớn hơn nextSeq cho biết thiếu bước theo hợp đồng, nên controller dừng và yêu cầu đồng bộ mới. Bài không so sánh nội dung hai bản có cùng seq, không có nhật ký bền vững và không xử lý nghiệp vụ ghi.

Vì vậy kết quả chỉ chứng minh quy tắc bỏ qua bản phát lại trong một lượt bộ nhớ này. Không gọi nó là bảo đảm xử lý đúng một lần qua tải lại, nhiều tab hoặc nhiều máy chủ. Nếu giao thức thật cho phép cùng seq nhưng nội dung khác, cần quy tắc phát hiện bất nhất khác được hai đầu thống nhất.

## 4. Quản lý phiên bản mà không nhầm ba con số

### 4.1. Ba lớp phiên bản

| Lớp | Ví dụ tên trong thiết kế | Ai sử dụng |
| --- | --- | --- |
| Giao thức WebSocket | Do nền tảng và phía dịch vụ thỏa thuận | Trình duyệt và máy chủ |
| Subprotocol ứng dụng | course-feed.v1 | Hai đầu kênh |
| Schema envelope | v bằng 1 | Bộ giải mã thông điệp |
| Revision dữ liệu | 10, 11, 12 | Logic danh mục |

Revision được thêm để người học thấy rõ lớp dữ liệu. Nó không phải lớp phiên bản WebSocket thứ tư.

Subprotocol là tên hợp đồng ứng dụng đã chọn, không phải nơi để chứa thông tin đăng nhập. Constructor WebSocket phía trình duyệt nhận URL và tùy chọn subprotocol; không có tham số object header tùy ý như một số thư viện phía máy chủ. Bài không tạo constructor mạng. [MDN: WebSocket constructor](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/WebSocket)

Thuộc tính protocol cho biết subprotocol đã chọn. Việc so sánh giá trị này thuộc bộ thích nghi của ứng dụng nếu ứng dụng yêu cầu một hợp đồng cụ thể. [MDN: WebSocket.protocol](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/protocol)

Trong fixture, open mang một chuỗi protocol tổng hợp để thử nhánh kiểm tra đó. Đây không phải bản cài đặt thuật toán đàm phán thật.

### 4.2. Đổi tương thích và đổi phá vỡ hợp đồng

Hãy viết một bảng quyết định trước khi phát hành thay đổi:

| Thay đổi dự kiến | Câu hỏi cần trả lời trước khi coi là tương thích |
| --- | --- |
| Thêm trường tùy chọn | Consumer cũ có cho phép trường lạ không? Giá trị mặc định là gì? |
| Đổi tên title | Consumer cũ còn đọc được dữ liệu không? |
| Đổi seq từ number sang string | Có bước chuyển đổi được hai đầu định nghĩa hay không? |
| Thêm type mới | Consumer cũ bỏ qua an toàn hay phải dừng? |
| Đổi quy tắc revision | Có còn kiểm tra thiếu bước theo cùng một nghĩa không? |

Bộ giải mã của bài từ chối trường lạ. Do đó “chỉ thêm một trường” vẫn là thay đổi không tương thích với **bộ giải mã này**. Không kết luận tương thích chỉ vì con người thấy dữ liệu cũ vẫn có mặt.

Khi cần v2, một kế hoạch có thể là triển khai consumer mới hiểu cả hai phiên bản trước, đo việc chọn phiên bản theo số liệu không chứa dữ liệu nhạy cảm, rồi mới ngừng hỗ trợ bản cũ. Bài không triển khai cơ chế chuyển đổi và không tự thử lại v1 khi nhận v2. Fallback ngầm có thể che việc hai đầu không còn thống nhất.

### 4.3. Chính sách dừng cần nói rõ với giao diện

Các lỗi của mô hình thuộc ba nhóm:

- Chưa có quyền hoặc quyền hết hiệu lực: xóa dữ liệu phiên, hiện quyết định cố định, không tiếp tục nhận update.
- Hợp đồng không khớp: dừng lượt, nêu mã lỗi hữu hạn, yêu cầu kiểm tra tích hợp trước khi chạy lại.
- Thứ tự/revision không khớp: dừng và cần một snapshot mới, không đoán nội dung bước còn thiếu.

Không lấy close code hoặc một error chung để tự kết luận “sai mật khẩu”. Nếu tầng dưới chỉ báo thất bại chung, báo đúng mức quan sát được. Thiết kế xác thực thật và chẩn đoán phía dịch vụ là một công việc riêng.

## 5. Hợp đồng của phòng thử ngoại tuyến

### 5.1. Dữ kiện cố định

- Chỉ có một stream catalog-main và subprotocol course-feed.v1.
- Snapshot có DOM căn bản và Sự kiện, revision 10.
- Hai update theo thứ tự đổi DOM thành DOM thực hành, rồi Sự kiện thành Sự kiện tương tác; revision lần lượt 11 và 12.
- Không có dữ liệu cá nhân, thao tác ghi hoặc ô nhập địa chỉ.
- Tám kịch bản cố định, tối đa bảy bước mỗi kịch bản.
- Không timer, không tự kết nối lại, không lưu dữ liệu bền vững.
- Nhật ký chỉ giữ 12 nhãn quyết định, không giữ raw message.

Các kịch bản title-number, v2, gap là sai khác hợp đồng thông thường để học xử lý lỗi; chúng không phải dữ liệu khai thác hay ví dụ tấn công.

### 5.2. Các trạng thái ứng dụng

| kind | Ý nghĩa trong bài | Có danh mục không? |
| --- | --- | --- |
| connecting | Đã tạo lượt thử, chưa nhận open tổng hợp | Không |
| verifying | Đúng subprotocol, chờ quyết định authority của fixture | Không |
| syncing | Fixture cho phép đọc, chờ snapshot | Không |
| ready | Đã nhận dữ liệu đúng hợp đồng | Có hai mục |
| ended | Đã dừng vì close, quyền hoặc lỗi hợp đồng | Không |

Trạng thái ended còn có code để phân biệt lý do. Tất cả nhánh ended xóa danh mục. Đây là chính sách giao diện thận trọng của bài, không phải bằng chứng đã xóa dữ liệu khỏi mọi bộ nhớ hệ thống.

### 5.3. Bảng kịch bản cần dự đoán trước

| Kịch bản | Điểm đáng chú ý | Kết quả cần đối chiếu |
| --- | --- | --- |
| happy | Snapshot, hai update và một bản phát lại | Revision 10 → 11 → 11 → 12; close cuối xóa danh mục |
| denied | Cổng thử từ chối | ACCESS_DENIED, chưa có dữ liệu |
| expired | Thu hồi sau snapshot | ACCESS_EXPIRED; update sau đó bị bỏ qua |
| v2 | Envelope không cùng phiên bản | VERSION; không cố đọc như v1 |
| title-number | Tiêu đề là số thường | SCHEMA; không có cập nhật một phần |
| gap | Thiếu seq 1 | NEEDS_SYNC; không nhảy thẳng lên revision 12 |
| subprotocol | Open tổng hợp chọn tên khác | SUBPROTOCOL; không chờ thêm JSON |
| early | Snapshot tới trước quyết định quyền | NOT_READY; không mở khóa theo dữ liệu |

### 5.4. Sơ đồ các quyết định chính

Sơ đồ mô tả nhánh chính của **mô hình đóng**, không phải thuật toán xác thực hoặc triển khai WebSocket. `early`, open lặp và event không đúng vòng đời vẫn bị controller dừng theo mã riêng; không có nhánh dùng dữ liệu để tự cấp quyền.

```mermaid
flowchart TD
  A["Lượt mới: connecting, rows rỗng"] --> B{"Open có đúng subprotocol?"}
  B -->|Không| E["ended: xóa rows và các mốc"]
  B -->|Có| C["verifying: chờ cổng fixture"]
  C --> D{"Quyết định authority?"}
  D -->|Từ chối hoặc hết hiệu lực| E
  D -->|Được đọc| F["syncing: chờ snapshot"]
  F --> G{"Thông điệp qua decode?"}
  G -->|Không| E
  G -->|Có| H{"Là snapshot đầu lượt?"}
  H -->|Không| E
  H -->|Có| I["Commit hai mục và nextSeq bằng 1"]
  I --> J["ready: chờ update"]
  J --> K{"Quyền hết hiệu lực hoặc nguồn đóng?"}
  K -->|Có| E
  K -->|Không| L{"Update qua decode và đúng type?"}
  L -->|Không| E
  L -->|Có| M{"seq nhỏ hơn nextSeq?"}
  M -->|Có| N["Bỏ bản lặp, không tăng revision"]
  N --> J
  M -->|Không| O{"seq và revision là bước kế?"}
  O -->|Không| E
  O -->|Có| P["Tạo rows mới, tăng hai mốc"]
  P --> J
  A --> Q["Người dùng dừng hoặc thay lượt"]
  J --> Q
  Q --> R["Đóng source, tắt active và công bố STOPPED"]
  R --> S["Callback cũ không còn quyền công bố"]
  E --> S
```

## 6. Ví dụ hoàn chỉnh: cổng nhận thông điệp danh mục

**Đầu vào và đầu ra cần đối chiếu:** chọn `happy`, bắt đầu lượt mới rồi giao sáu bước. Trạng thái đi từ `connecting` qua `verifying`, `syncing` đến `ready`; đầu ra có `dom: DOM thực hành`, `events: Sự kiện tương tác`, revision 12 và nextSeq 3. Bước 5 là bản lặp nên không tăng revision; bước 7 là close nên xóa danh mục, không còn `ready`.

**Nhánh ngoại lệ:** ở `expired`, snapshot tại bước 3 cho hai mục, nhưng bước 4 phải xóa chúng và báo `ACCESS_EXPIRED`; nguồn UI không còn giao bước tiếp. Các mục 6.1–6.5 phân tích riêng cổng authority, sở hữu lượt, ranh giới lỗi renderer, commit nguyên snapshot và trình bày có ngân sách.

Lưu nguyên khối sau vào một tệp HTML riêng rồi mở trong trình duyệt có JavaScript hiện đại. Các chức năng kiểm tra trong bài chỉ dùng dữ kiện tại chỗ. Không đổi fixture sang một dịch vụ thật để thực hành xác thực.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'; object-src 'none'; base-uri 'none'">
<title>Cổng nhận danh mục ngoại tuyến</title>
<style>
body {font: 1rem/1.6 system-ui; max-width: 64rem; margin: 2rem auto; padding: 0 1rem;}
label,button,select {font: inherit;}
button,select {padding: .45rem; margin: .3rem;}
:focus-visible {outline: 3px solid #3459c7; outline-offset: 3px;}
pre {white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f3f8; padding: 1rem;}
.note {border-left: .3rem solid #3459c7; padding-left: 1rem;}
</style>
</head>
<body>
<h1>Cổng nhận danh mục ngoại tuyến</h1>
<p class="note">Đây là mô hình kiểm tra hợp đồng, không có kết nối hoặc xác thực thật.</p>
<label for="scenario">Kịch bản cố định</label>
<select id="scenario">
<option value="happy">Đủ dữ kiện và bản phát lại</option>
<option value="denied">Từ chối quyền giả lập</option>
<option value="expired">Quyền giả lập hết hiệu lực</option>
<option value="v2">Phiên bản envelope khác</option>
<option value="title-number">Tiêu đề sai kiểu</option>
<option value="gap">Thiếu bước</option>
<option value="subprotocol">Subprotocol khác</option>
<option value="early">Dữ liệu tới trước quyết định</option>
</select>
<div>
<button id="start" type="button">Bắt đầu lượt mới</button>
<button id="next" type="button" disabled>Giao bước tiếp theo</button>
<button id="stop" type="button" disabled>Dừng lượt</button>
<button id="checks" type="button">Chạy tự kiểm mô hình</button>
</div>
<p id="status" role="status" aria-live="polite">Chưa bắt đầu.</p>
<ul id="courses"></ul>
<pre id="report" aria-label="Ảnh chụp trạng thái"></pre>
<pre id="test-result" aria-label="Kết quả tự kiểm"></pre>
<script>
(() => {
  "use strict";
  const PROTOCOL = "course-feed.v1";
  const STREAM = "catalog-main";
  const IDS = Object.freeze(["dom", "events"]);
  const MAX_UNITS = 1024;
  class ContractFault extends Error {
    constructor(code) { super(code); this.name = "ContractFault"; this.code = code; }
  }
  function fail(code) { throw new ContractFault(code); }
  function record(x) { return x !== null && typeof x === "object" && !Array.isArray(x); }
  function keys(x, expected) {
    if (!record(x)) return false;
    const found = Object.keys(x).sort();
    const wanted = [...expected].sort();
    return found.length === wanted.length && found.every((k, i) => k === wanted[i]);
  }
  function positive(x) { return Number.isSafeInteger(x) && x > 0; }
  function titleOK(x) {
    return typeof x === "string" && x.length >= 1 && x.length <= 40 && x === x.trim();
  }
  function decode(raw) {
    if (typeof raw !== "string" || raw.length > MAX_UNITS) fail("DATA_KIND");
    let m;
    try { m = JSON.parse(raw); } catch { fail("JSON"); }
    if (!keys(m, ["v", "type", "stream", "seq", "payload"])) fail("SCHEMA");
    if (m.v !== 1) fail("VERSION");
    if (m.stream !== STREAM || !Number.isSafeInteger(m.seq) || m.seq < 0) fail("SCHEMA");
    if (m.type === "snapshot") {
      if (m.seq !== 0 || !keys(m.payload, ["revision", "courses"])) fail("SCHEMA");
      const p = m.payload;
      if (!positive(p.revision) || !Array.isArray(p.courses) || p.courses.length !== 2) fail("SCHEMA");
      const seen = new Set();
      const courses = p.courses.map(row => {
        if (!keys(row, ["id", "title"]) || !IDS.includes(row.id) || !titleOK(row.title)) fail("SCHEMA");
        if (seen.has(row.id)) fail("SCHEMA");
        seen.add(row.id);
        return Object.freeze({id: row.id, title: row.title});
      });
      return Object.freeze({...m, payload: Object.freeze({revision: p.revision, courses: Object.freeze(courses)})});
    }
    if (m.type === "course.updated") {
      if (m.seq < 1 || !keys(m.payload, ["courseId", "revision", "title"])) fail("SCHEMA");
      const p = m.payload;
      if (!IDS.includes(p.courseId) || !positive(p.revision) || !titleOK(p.title)) fail("SCHEMA");
      return Object.freeze({...m, payload: Object.freeze({courseId: p.courseId, revision: p.revision, title: p.title})});
    }
    fail("TYPE");
  }
  function envelope(type, seq, payload, v = 1) {
    return JSON.stringify({v, type, stream: STREAM, seq, payload});
  }
  const SNAPSHOT = envelope("snapshot", 0, {
    revision: 10, courses: [{id: "dom", title: "DOM căn bản"}, {id: "events", title: "Sự kiện"}]
  });
  const UPDATE1 = envelope("course.updated", 1, {courseId: "dom", revision: 11, title: "DOM thực hành"});
  const UPDATE2 = envelope("course.updated", 2, {courseId: "events", revision: 12, title: "Sự kiện tương tác"});
  const open = protocol => ({kind: "open", protocol});
  const authority = decision => ({kind: "authority", decision});
  const message = data => ({kind: "message", data});
  // authority is an internal test input, never decoded from message.data.
  const prefix = () => [open(PROTOCOL), authority("granted"), message(SNAPSHOT)];
  function stepsFor(key) {
    switch (key) {
      case "happy": return [...prefix(), message(UPDATE1), message(UPDATE1), message(UPDATE2), {kind: "close"}];
      case "denied": return [open(PROTOCOL), authority("denied")];
      case "expired": return [...prefix(), authority("expired"), message(UPDATE1)];
      case "v2": return [...prefix(), message(envelope("course.updated", 1, {courseId: "dom", revision: 11, title: "DOM mới"}, 2))];
      case "title-number": return [...prefix(), message(envelope("course.updated", 1, {courseId: "dom", revision: 11, title: 21}))];
      case "gap": return [...prefix(), message(UPDATE2)];
      case "subprotocol": return [open("course-feed.v2")];
      case "early": return [open(PROTOCOL), message(SNAPSHOT)];
      default: fail("SCENARIO");
    }
  }
  function freezeState(s) {
    return Object.freeze({
      ...s,
      rows: Object.freeze(s.rows.map(row => Object.freeze({...row}))),
      log: Object.freeze([...s.log])
    });
  }
  function createSession(notify = () => {}) {
    let active = true;
    let state = freezeState({kind: "connecting", code: "WAIT_OPEN", revision: null, nextSeq: null, rows: [], log: []});
    function publish(change, label) {
      state = freezeState({...state, ...change, log: [...state.log, label].slice(-12)});
      notify(state);
    }
    function finish(code) {
      publish({kind: "ended", code, revision: null, nextSeq: null, rows: []}, code);
    }
    function receive(event) {
      if (!active || state.kind === "ended") return;
      if (event.kind === "open") {
        if (state.kind !== "connecting") { finish("LIFECYCLE"); return; }
        if (event.protocol !== PROTOCOL) { finish("SUBPROTOCOL"); return; }
        publish({kind: "verifying", code: "WAIT_AUTHORITY"}, "OPEN_CONTRACT_OK");
        return;
      }
      if (event.kind === "authority") {
        if (event.decision === "expired") { finish("ACCESS_EXPIRED"); return; }
        if (event.decision === "denied") { finish("ACCESS_DENIED"); return; }
        if (event.decision !== "granted" || state.kind !== "verifying") { finish("AUTHORITY_STATE"); return; }
        publish({kind: "syncing", code: "WAIT_SNAPSHOT"}, "READ_ALLOWED_BY_FIXTURE");
        return;
      }
      if (event.kind === "close") { finish("SOURCE_CLOSED"); return; }
      if (event.kind === "error") { finish("SOURCE_ERROR"); return; }
      if (event.kind !== "message") { finish("LIFECYCLE"); return; }
      if (state.kind !== "syncing" && state.kind !== "ready") { finish("NOT_READY"); return; }
      let m;
      try { m = decode(event.data); }
      catch (error) {
        if (!(error instanceof ContractFault)) throw error;
        finish(error.code);
        return;
      }
      if (state.kind === "syncing") {
        if (m.type !== "snapshot") { finish("NEEDS_SNAPSHOT"); return; }
        publish({kind: "ready", code: "ACCEPTED", revision: m.payload.revision, nextSeq: 1, rows: m.payload.courses}, "SNAPSHOT_APPLIED");
        return;
      }
      if (m.type !== "course.updated") { finish("UNEXPECTED_SNAPSHOT"); return; }
      if (m.seq < state.nextSeq) { publish({code: "DUPLICATE_IGNORED"}, "DUPLICATE_IGNORED"); return; }
      if (m.seq !== state.nextSeq || m.payload.revision !== state.revision + 1) { finish("NEEDS_SYNC"); return; }
      const rows = state.rows.map(row => row.id === m.payload.courseId ? {id: row.id, title: m.payload.title} : row);
      publish({code: "ACCEPTED", rows, revision: m.payload.revision, nextSeq: state.nextSeq + 1}, "UPDATE_APPLIED");
    }
    return Object.freeze({
      receive,
      snapshot: () => state,
      dispose() {
        if (!active) return;
        active = false;
        finish("STOPPED");
      }
    });
  }
  function createManualSource(key, emit) {
    const steps = stepsFor(key);
    let index = 0;
    let closed = false;
    return Object.freeze({
      next() {
        if (closed || index >= steps.length) return false;
        const step = steps[index++];
        emit(step);
        return true;
      },
      remaining: () => closed ? 0 : steps.length - index,
      close() { closed = true; }
    });
  }
  function runChecks() {
    let passed = 0;
    function check(test, label) {
      if (!test) throw new Error("CHECK_FAILED:" + label);
      passed++;
    }
    function expectFault(fn, code) {
      let caught;
      try { fn(); } catch (e) { caught = e; }
      check(caught instanceof ContractFault && caught.code === code, code);
    }
    const initial = decode(SNAPSHOT);
    check(initial.payload.courses.length === 2, "snapshot");
    check(Object.isFrozen(initial.payload.courses[0]), "immutable-row");
    check(decode(UPDATE1).seq === 1, "update");
    expectFault(() => decode(null), "DATA_KIND");
    expectFault(() => decode(" ".repeat(MAX_UNITS + 1)), "DATA_KIND");
    expectFault(() => decode(""), "JSON");
    expectFault(() => decode("[]"), "SCHEMA");
    expectFault(() => decode(envelope("notice", 1, {})), "TYPE");
    expectFault(() => decode(envelope("course.updated", 1, {courseId: "dom", revision: 11, title: "DOM"}, 2)), "VERSION");
    expectFault(() => decode(envelope("course.updated", 1, {courseId: "dom", revision: 11, title: 21})), "SCHEMA");
    const session = createSession();
    check(session.snapshot().kind === "connecting", "initial");
    session.receive(open(PROTOCOL));
    check(session.snapshot().kind === "verifying" && session.snapshot().rows.length === 0, "not-ready-at-open");
    session.receive(authority("granted"));
    check(session.snapshot().kind === "syncing", "wait-snapshot");
    session.receive(message(SNAPSHOT));
    check(session.snapshot().revision === 10 && session.snapshot().nextSeq === 1, "seed");
    const old = session.snapshot();
    session.receive(message(UPDATE1));
    check(session.snapshot().rows[0].title === "DOM thực hành", "apply");
    check(old.rows[0].title === "DOM căn bản", "old-snapshot-stable");
    session.receive(message(UPDATE1));
    check(session.snapshot().revision === 11 && session.snapshot().code === "DUPLICATE_IGNORED", "dedupe");
    session.receive(message(UPDATE2));
    check(session.snapshot().revision === 12 && session.snapshot().nextSeq === 3, "second");
    session.receive(authority("expired"));
    check(session.snapshot().rows.length === 0 && session.snapshot().code === "ACCESS_EXPIRED", "revoke");
    const ended = session.snapshot();
    session.receive(message(UPDATE2));
    check(session.snapshot() === ended, "terminal");
    for (const [key, code] of [["denied", "ACCESS_DENIED"], ["v2", "VERSION"], ["title-number", "SCHEMA"], ["gap", "NEEDS_SYNC"], ["subprotocol", "SUBPROTOCOL"], ["early", "NOT_READY"]]) {
      const s = createSession();
      stepsFor(key).forEach(s.receive);
      check(s.snapshot().code === code && s.snapshot().rows.length === 0, key);
    }
    const stopped = createSession();
    const callback = stopped.receive;
    stopped.dispose();
    const saved = stopped.snapshot();
    callback(open(PROTOCOL));
    check(stopped.snapshot() === saved, "stale-callback");
    const seen = [];
    const source = createManualSource("denied", x => seen.push(x.kind));
    check(source.remaining() === 2, "finite-source");
    source.next(); source.close();
    check(source.next() === false && seen.join() === "open", "source-close");
    return {passed};
  }
  const ui = {
    scenario: document.querySelector("#scenario"),
    start: document.querySelector("#start"),
    next: document.querySelector("#next"),
    stop: document.querySelector("#stop"),
    checks: document.querySelector("#checks"),
    status: document.querySelector("#status"),
    courses: document.querySelector("#courses"),
    report: document.querySelector("#report"),
    test: document.querySelector("#test-result")
  };
  let current = null;
  const descriptions = {
    connecting: "Chờ bước mở kênh giả lập.",
    verifying: "Kênh giả lập mở; chưa có quyết định quyền.",
    syncing: "Fixture cho phép đọc; chờ snapshot.",
    ready: "Danh mục đã qua hợp đồng của mô hình.",
    ended: "Lượt đã dừng; không công bố danh mục."
  };
  function render(state) {
    ui.status.textContent = descriptions[state.kind] + " Mã: " + state.code;
    const items = state.rows.map(row => {
      const li = document.createElement("li");
      li.textContent = row.id + ": " + row.title;
      return li;
    });
    ui.courses.replaceChildren(...items);
    ui.report.textContent = JSON.stringify(state, null, 2);
  }
  function buttons() {
    const live = current && current.session.snapshot().kind !== "ended";
    ui.next.disabled = !live || current.source.remaining() === 0;
    ui.stop.disabled = !live;
  }
  function stopCurrent() {
    if (!current) return;
    const old = current;
    current = null;
    old.source.close();
    old.session.dispose();
  }
  ui.start.addEventListener("click", () => {
    stopCurrent();
    const session = createSession(render);
    const source = createManualSource(ui.scenario.value, session.receive);
    current = {session, source};
    render(session.snapshot());
    buttons();
  });
  ui.next.addEventListener("click", () => {
    if (!current || current.session.snapshot().kind === "ended") return;
    current.source.next();
    if (current.session.snapshot().kind === "ended") current.source.close();
    buttons();
  });
  ui.stop.addEventListener("click", () => { stopCurrent(); buttons(); });
  ui.checks.addEventListener("click", () => {
    try { ui.test.textContent = JSON.stringify(runChecks()); }
    catch { ui.test.textContent = "Tự kiểm mô hình thất bại; xem lại bản mã đã chép."; }
  });
})();
</script>
</body>
</html>
```

### 6.1. Vì sao cổng authority không nằm trong decode?

decode chỉ chấp nhận hai type snapshot và course.updated. Không có type đăng nhập, trường bí mật hay nhánh JSON tự cấp quyền. authority là một đầu vào điều khiển chỉ có trong fixture để kiểm tra controller đi từ verifying sang syncing hoặc ended.

Tách đầu vào này giúp người học nhìn thấy trách nhiệm chưa được triển khai: máy chủ thật phải quyết định danh tính và quyền; bộ thích nghi thật phải chuyển kết quả đã được xác định tới lớp ứng dụng theo hợp đồng rõ ràng. Không được lấy chính dữ liệu chưa được tin cậy làm bằng chứng cho quyền nhận dữ liệu đó.

Nếu bấm sửa JavaScript trong trang để thay state, bạn chỉ sửa mô hình hiển thị của mình. Điều đó không chứng minh quyền trên một hệ thống thật và không phải bài thực hành của tài liệu này.

### 6.2. Vì sao kết thúc là trạng thái đóng?

Một lượt đã ended bỏ qua mọi callback sau đó. Thay vì cố chữa tại chỗ khi thiếu seq hoặc khi quyền đổi, bài yêu cầu bắt đầu lượt mới. Lượt mới có state riêng, nguồn riêng và snapshot riêng. Không tái sử dụng nextSeq cũ cho một phiên đồng bộ mới.

Nút Bắt đầu luôn đóng nguồn cũ trước khi tạo nguồn mới. dispose đặt active thành false trước lúc phát state STOPPED. Vì vậy callback cũ đã bị giữ ở nơi khác cũng không thể đưa phiên cũ về ready.

Trong demo đồng bộ, người dùng chủ động giao từng bước. Ngoài đời, callback có thể đã được xếp hàng. Cờ sở hữu vẫn cần được kiểm tra tại nơi công bố, không chỉ trông chờ remove listener hoặc close đã xử lý mọi trường hợp.

### 6.3. Vì sao không gộp lỗi renderer vào lỗi hợp đồng?

Khối try trong receive chỉ bao quanh decode. Nếu notify của renderer ném lỗi lập trình, lỗi đó không bị đổi thành “schema sai” hoặc “xác thực thất bại”. State được tạo trước khi renderer chạy; người điều phối phải biết nếu renderer không thể trình bày nó.

Đây không phải hệ thống giám sát lỗi đầy đủ. Nó chỉ giữ ranh giới chẩn đoán: lỗi vẽ giao diện không chứng minh dịch vụ gửi dữ liệu sai. Khi dùng trong dự án, cần có đường báo lỗi lập trình riêng nhưng không ghi toàn bộ thông điệp hoặc thông tin phiên vào nhật ký.

### 6.4. Vì sao toàn bộ snapshot được kiểm tra trước commit?

courses.map có thể ném lỗi ở mục thứ hai. Khi đó decode chưa trả về; controller chưa gọi publish. Không có tình trạng dòng thứ nhất đã xuất hiện còn dòng thứ hai bị bỏ qua mà giao diện vẫn báo thành công.

Update cũng tạo mảng rows mới trước khi thay state. Ảnh chụp cũ không bị sửa. Điều này hữu ích khi viết test so sánh trước/sau và khi renderer cũ vẫn giữ một tham chiếu.

freezeState đóng băng cả từng row và log của state xuất ra. Đây là bảo vệ khỏi sửa nhầm trong cùng chương trình, không phải cơ chế xác thực hoặc kiểm soát truy cập.

### 6.5. Vì sao chọn textContent và nhật ký hữu hạn?

Renderer chỉ dùng tiêu đề đã qua schema và gán bằng textContent. Nó không diễn giải dữ liệu khóa học thành markup. Nhật ký giữ mã quyết định, tối đa 12 phần tử, không giữ raw message hoặc dữ kiện nhận diện người dùng.

Vùng role=status nhằm cung cấp trạng thái mà không giành focus sau mỗi update. WAI giải thích vai trò của thông báo trạng thái có thể xác định bằng chương trình. [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) Việc đọc mã hoặc chạy DOM giả không đủ xác nhận trải nghiệm bàn phím/công nghệ hỗ trợ. Những phần đó phải được thử riêng trên trình duyệt đích.

## 7. Chạy theo hành trình có kết quả đối chiếu

### 7.1. Luồng bình thường

1. Chọn Đủ dữ kiện và bản phát lại, bấm Bắt đầu lượt mới.
2. Trước khi giao bước, kind là connecting và rows rỗng.
3. Giao bước 1: verifying/WAIT_AUTHORITY, vẫn không có danh mục.
4. Giao bước 2: syncing/WAIT_SNAPSHOT, vẫn không có danh mục.
5. Giao bước 3: ready, revision 10, nextSeq 1, hai mục gốc.
6. Giao bước 4: revision 11, nextSeq 2, DOM thực hành.
7. Giao bước 5: DUPLICATE_IGNORED, revision và tiêu đề không đổi.
8. Giao bước 6: revision 12, nextSeq 3, Sự kiện tương tác.
9. Giao bước 7: SOURCE_CLOSED, danh mục bị xóa theo chính sách của bài.

Nếu muốn nhìn kết quả sau update, hãy dừng quan sát trước bước 7. Trạng thái cuối của happy có close nên không phải ready. Đây là khác biệt quan trọng giữa kiểm tra một mốc và kiểm tra sau toàn bộ kịch bản.

### 7.2. Thu hồi quyền sau khi đã có dữ liệu

Chọn expired, bắt đầu và giao ba bước đầu để có snapshot. Bước 4 phải chuyển ACCESS_EXPIRED và xóa cả hai mục. Nguồn UI được đóng, vì vậy nút bước tiếp bị vô hiệu hóa.

Bộ tự kiểm còn gửi một update tới session đã ended để đối chiếu rằng controller bỏ qua nó. Đây là kiểm tra logic terminal của controller, không phải kiểm thử máy chủ đã ngừng gửi hoặc trình duyệt đã xóa mọi bản sao dữ liệu.

### 7.3. Không khớp schema hoặc phiên bản

Với v2 hoặc title-number, chạy đến bước cuối. Cả hai đều dừng, nhưng code lần lượt là VERSION và SCHEMA. Không đổi v2 về 1 để làm dữ liệu “hợp lệ”, không ép số 21 thành chuỗi rồi coi hai đầu đã có cùng hợp đồng.

Đối chiếu raw fixture trong bản mã để biết dữ kiện nào được tạo, nhưng không hiện raw fixture lên UI như thông báo lỗi cho người dùng. Thông báo nên nói quyết định cần thiết: không dùng dữ liệu này, cần kiểm tra phiên bản tích hợp.

### 7.4. Thiếu bước

Với gap, snapshot revision 10 đặt nextSeq bằng 1. Update tiếp theo có seq 2/revision 12. Controller phải báo NEEDS_SYNC và xóa danh mục, không áp update thứ hai rồi giả định bước thứ nhất không quan trọng.

Trong một sản phẩm có chính sách giữ bản cũ, UI cần ghi rõ đó là snapshot cũ chưa được xác nhận cập nhật. Bài chọn xóa để người học không nhầm dữ liệu cũ với một stream đang còn nhất quán.

### 7.5. Kiểm tra dừng và bắt đầu lại

Bắt đầu happy, giao ba bước, bấm Dừng lượt. Mã phải là STOPPED và không có mục nào. Sau đó đổi kịch bản sang denied rồi bắt đầu lại; không được nhìn thấy DOM hoặc revision từ lượt trước.

Nút tự kiểm chạy một thế giới state riêng, không thay danh mục đang hiển thị. Số passed là số mệnh đề logic của hàm trong bản mã này, không phải số trình duyệt hoặc số kiểm thử xác thực thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| open đã hiện danh mục cũ | Gộp vận chuyển với sẵn sàng; UI dùng bản cũ khi lượt mới chưa có dữ liệu | Chờ cổng thử và snapshot của lượt mới |
| JSON.parse xong là cập nhật | Thiếu schema và tiền điều kiện state; giá trị đọc được chưa chắc áp dụng được | Decode rồi kiểm tra seq/revision trước publish |
| Nhận v2 bằng nhánh v1 | Fallback ngầm thay cho hợp đồng; dữ liệu bị hiểu theo nghĩa chưa thống nhất | Dừng VERSION và có kế hoạch phiên bản riêng |
| Thêm trường là tự động tương thích | Không xét chính sách trường lạ; consumer nghiêm ngặt dừng SCHEMA | Kiểm tra bộ giải mã cũ trước khi phát hành |
| Hai bản update cùng seq làm tăng revision hai lần | Không có quy tắc phát lại; cùng một cập nhật bị công bố thêm | Bỏ qua seq đã áp theo hợp đồng đóng |
| seq 2 tới trước vẫn áp | Suy đoán nội dung bị thiếu; danh mục bị gọi là hiện tại dù bỏ sót bước | Dừng NEEDS_SYNC và lấy snapshot mới bằng lượt mới |
| Một mục snapshot sai nhưng mục khác đã hiện | Commit trong lúc đang validate; có phần dữ liệu sai được trình bày như hoàn chỉnh | Chỉ công bố sau khi toàn bộ snapshot đạt |
| Mất quyền nhưng dữ liệu phiên còn trên UI | Không có bước làm sạch terminal; nhãn trạng thái mới còn đi cùng dữ liệu phiên cũ | Xóa rows/revision/nextSeq khi kết thúc |
| Callback cũ đổi lại màn hình | Chỉ đóng nguồn, không thu hồi quyền công bố; callback giữ lại còn thay state | active của session cũ phải bị tắt trước |
| Renderer lỗi bị gọi là lỗi đăng nhập | catch quá rộng; lỗi lập trình bị báo sai thành lỗi quyền | Giữ ranh giới decode riêng với render |
| Raw message được chép vào nhật ký | Chẩn đoán không có ngân sách/phạm vi; UI lưu dữ liệu không cần cho quyết định | Chỉ mã lỗi hữu hạn, không raw data |
| Coi nút UI là biện pháp phân quyền | Đặt kiểm soát ở sai đầu; thay đổi UI bị hiểu nhầm là quyết định quyền thật | Dịch vụ quyết định quyền; UI chỉ phản ánh mô hình |

Các hướng sửa trong bảng giúp giữ logic trang mẫu đúng với hợp đồng đã định. Chúng không thay một đánh giá bảo mật hoặc thiết kế xác thực hoàn chỉnh cho ứng dụng sản xuất.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc. Chỉ thay dữ kiện hoặc hàm cục bộ được chỉ định, không thêm kết nối, tài khoản hoặc cơ chế cấp quyền thật. Ghi riêng **dự đoán**, **kết quả mô hình** và **phần chưa thử**.

### Bài 1. Vẽ lại ba mốc trước ready

Không sửa code. Với happy, lập bảng cho bốn mốc: ngay sau bắt đầu, sau open, sau granted và sau snapshot. Ghi kind, số rows, revision, nextSeq. Giải thích vì sao hai mốc giữa chưa có danh mục dù đã có thêm thông tin.

### Bài 2. Kiểm tra thay đổi schema thông thường

Trong một bản sao, thêm trường mô tả ngắn description vào payload update của UPDATE1. Không thay decode. Dự đoán code và việc rows có được giữ sau lỗi hay không.

Sau đó quyết định bằng văn bản: nếu muốn trường này là tùy chọn, hợp đồng v1 cũ có chấp nhận nó không? Cần nâng consumer, thay phiên bản hay định nghĩa đường chuyển tiếp thế nào? Không chỉ xóa check trường lạ cho mọi type.

### Bài 3. Tách lỗi thứ tự và lỗi revision

Tạo một biến thể của gap: dùng seq 1 nhưng revision 12, courseId events và title “Sự kiện tương tác”. Giữ snapshot revision 10.

Viết một hàm kiểm tra độc lập trong cùng scope script để chứng minh controller dừng NEEDS_SYNC, rows rỗng và không nhận thêm UPDATE1 sau khi đã dừng. Không sửa quy tắc revision để làm test qua.

### Bài 4. Chứng minh callback cũ không thể công bố

Tạo session với notify đẩy code vào một mảng. Giữ tham chiếu receive, đi tới ready, dispose, rồi gọi callback đã giữ bằng open và snapshot. Đối chiếu số lần notify sau dispose và việc ảnh chụp cuối có thay đổi không.

Câu hỏi bổ sung: vì sao một bộ thích nghi đã close vẫn nên kết hợp guard sở hữu? Trả lời theo mô hình bất đồng bộ, không khẳng định demo đã thử hàng đợi trình duyệt thật.

### Bài 5. Chọn chính sách hiển thị khi nguồn đóng

Bản gốc xóa rows khi SOURCE_CLOSED. Đề xuất một phiên bản chỉ giữ dữ liệu cũ cho **SOURCE_CLOSED**, không giữ cho ACCESS_EXPIRED, ACCESS_DENIED, VERSION hoặc NEEDS_SYNC.

Không cần sửa code sản phẩm. Viết cấu trúc state và một bảng tối thiểu bốn ca, chỉ rõ nhãn dữ liệu cũ và thao tác lấy lại snapshot. Giải thích vì sao giữ dữ liệu cần được đánh giá theo phạm vi dữ liệu của sản phẩm chứ không áp dụng chung cho mọi phiên.

## Đáp án gợi ý bài thực hành

<details>
<summary>Đối chiếu đầy đủ 5 bài thực hành</summary>

### Đối chiếu bài 1

| Mốc | kind | rows | revision | nextSeq |
| --- | --- | --- | --- | --- |
| Bắt đầu | connecting | 0 | null | null |
| Open | verifying | 0 | null | null |
| Granted | syncing | 0 | null | null |
| Snapshot | ready | 2 | 10 | 1 |

Open xác nhận cổng vận chuyển giả đã mở đúng tên hợp đồng. Granted chỉ cho biết fixture đã cho phép đọc; dữ liệu vẫn chưa có. Snapshot mới cho tập dữ liệu ban đầu để các update có mốc áp dụng.

### Đối chiếu bài 2

Payload update hiện có đúng ba khóa courseId, revision, title. Thêm description làm keys trả false nên code là SCHEMA. finish xóa rows và đặt ended; không giữ bản snapshot trên màn hình trong thiết kế gốc.

Consumer cũ nghiêm ngặt không chấp nhận trường mới, dù trường có vẻ tùy chọn với consumer mới. Một đề xuất hợp lý phải nói rõ phạm vi thay đổi: chẳng hạn phát hành consumer mới trước, hỗ trợ hợp đồng mới có danh sách trường được định nghĩa chính xác, rồi chuyển phía phát dữ liệu. Không có câu trả lời đúng kiểu “thêm trường luôn an toàn”.

### Đối chiếu bài 3

Đặt khối sau trong cùng script, sau các khai báo hàm và trước phần tạo ui, để dùng các tên nội bộ. Gọi bằng một harness cùng scope khi thử logic; không cần thêm nút mạng.

```javascript
function checkRevisionGap() {
  const s = createSession();
  prefix().forEach(s.receive);
  s.receive(message(envelope("course.updated", 1, {
    courseId: "events", revision: 12, title: "Sự kiện tương tác"
  })));
  if (s.snapshot().code !== "NEEDS_SYNC" || s.snapshot().rows.length !== 0) {
    throw new Error("Sai quyết định revision");
  }
  const stopped = s.snapshot();
  s.receive(message(UPDATE1));
  if (s.snapshot() !== stopped) throw new Error("Terminal không được giữ");
  return "PASS";
}
```

seq đúng không đủ: revision mới vẫn phải là 11. Điều kiện OR trong controller thể hiện hai bất biến riêng. Test dùng cùng seq nhưng revision lệch nên không thể qua chỉ nhờ nhánh phát hiện seq gap.

### Đối chiếu bài 4

```javascript
function checkDisposedOwner() {
  const codes = [];
  const s = createSession(state => codes.push(state.code));
  const delayedCallback = s.receive;
  prefix().forEach(delayedCallback);
  if (s.snapshot().kind !== "ready") throw new Error("Thiếu tiền điều kiện");
  s.dispose();
  const count = codes.length;
  const stopped = s.snapshot();
  delayedCallback(open(PROTOCOL));
  delayedCallback(message(SNAPSHOT));
  s.dispose();
  if (codes.length !== count || s.snapshot() !== stopped || stopped.code !== "STOPPED") {
    throw new Error("Callback cũ còn quyền");
  }
  return {count, result: "PASS"};
}
```

notify có ba lần trước dispose và thêm một lần STOPPED; count bằng 4. Sau đó hai callback và dispose lặp không công bố gì thêm. Guard sở hữu kiểm tra ngay trong receive nên không phụ thuộc việc nguồn còn giữ tham chiếu callback hay không.

### Đối chiếu bài 5

Một đề xuất state có thể tách kind, code, rows và freshness. Sau close bình thường, dữ liệu cũ còn trong một vùng snapshot riêng nhưng freshness là stale, UI ghi “Dữ liệu từ lần đồng bộ trước, chưa được xác nhận hiện tại”. Trạng thái không được gọi ready và không tiếp tục nhận update trên mốc cũ.

| Ca | Quyết định đề xuất | Lý do |
| --- | --- | --- |
| SOURCE_CLOSED sau revision 12 | Có thể giữ snapshot cũ kèm stale nếu chính sách cho phép | Chỉ biết nguồn đóng, không biết bản mới |
| ACCESS_EXPIRED | Xóa dữ liệu và mốc phiên | Không mang quyền cũ sang thời điểm mới |
| ACCESS_DENIED | Không giữ snapshot thuộc lượt bị từ chối | Không coi bản còn trong bộ nhớ là quyền được dùng |
| VERSION | Xóa snapshot giữ lại, không dùng envelope mới và dừng hợp đồng | Consumer chưa có nghĩa chung với dữ liệu |
| NEEDS_SYNC | Xóa snapshot giữ lại và lấy snapshot mới trong lượt mới | Thiếu một bước nên không thể nối tiếp chắc chắn |

Đây là một **cấu trúc thiết kế đề xuất**, khác state của code gốc; chưa có triển khai hoặc kiểm thử biến thể giữ dữ liệu:

```json
{
  "kind": "ended",
  "code": "SOURCE_CLOSED",
  "freshness": "stale",
  "activeRevision": null,
  "nextSeq": null,
  "retainedSnapshot": {
    "revision": 12,
    "rows": [
      {"id": "dom", "title": "DOM thực hành"},
      {"id": "events", "title": "Sự kiện tương tác"}
    ]
  },
  "requiredAction": "start-new-snapshot"
}
```

`retainedSnapshot` chỉ là bản đã biết trước khi nguồn đóng; `activeRevision: null` và `nextSeq: null` không cho nối update trên mốc cũ. Nếu chưa từng nhận snapshot thì `retainedSnapshot` phải là null, không dựng hai hàng giả. Khi bắt đầu lượt mới, xóa nhãn kết quả cũ hoặc giữ nó trong vùng riêng có nhãn cũ theo chính sách đã chọn; chỉ snapshot mới hợp lệ mới trở lại trạng thái hiện tại.

Đề xuất này cần kiểm tra thêm trường hợp dừng chủ động, đổi người dùng và đóng trang. Với nội dung cần quyền, quyết định giữ snapshot phải tuân theo chính sách sản phẩm, không suy từ việc bộ nhớ còn dữ liệu. Bài chỉ yêu cầu thiết kế, không nhận là đã kiểm thử biến thể giữ dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Subprotocol đã chọn đúng `course-feed.v1` có chứng minh chủ thể được đọc danh mục không? Vì sao?
2. `JSON.parse("21")` thành công có hoàn thành bước xác nhận schema của bài không?
3. Giới hạn 1.024 UTF-16 code unit của `raw.length` có phải giới hạn byte của thông điệp WebSocket hoặc bộ nhớ máy chủ không?
4. Bỏ qua seq đã áp trong một lượt có đủ để tuyên bố exactly-once qua tải lại và nhiều máy chủ không?
5. `freezeState` giúp giữ bất biến nào trong chương trình, và vì sao không thể dùng nó làm cơ chế kiểm soát truy cập?
6. Nếu `notify` ném lỗi trong lúc renderer chạy, có nên đổi lỗi đó thành SCHEMA hoặc ACCESS_DENIED không? State đã được thay trước hay sau lời gọi đó?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. **Không.** Tên hợp đồng cho biết hai đầu đã chọn cách diễn giải nào; quyết định danh tính/quyền là trách nhiệm riêng của dịch vụ. Fixture còn chờ authority rồi snapshot, không suy quyền từ tên subprotocol.
2. **Chưa.** Cú pháp JSON cho phép một giá trị số. Bộ giải mã của bài còn yêu cầu object với đúng trường, giá trị và payload theo type, nên số 21 bị SCHEMA.
3. **Không.** Đây là ngân sách chuỗi JavaScript tại đầu vào decoder. Nó không đo byte trên đường truyền, không giới hạn bộ nhớ phía dịch vụ và không hoàn tác phần chi phí đã nhận dữ liệu.
4. **Không.** Mốc chỉ tồn tại trong một session bộ nhớ, không có nhật ký bền vững hay quy tắc đối chiếu nội dung hai bản cùng seq. Tải lại hoặc thay hệ thống cần hợp đồng riêng; bài chỉ kiểm quy tắc bỏ bản lặp trong lượt.
5. **Nó giữ snapshot, từng row và log không bị sửa nhầm qua tham chiếu đã xuất.** Quyền đọc vẫn do dịch vụ quyết định; đóng băng object không xác nhận danh tính, không cấp hoặc thu hồi quyền trên tài nguyên.
6. **Không đổi nguyên nhân.** `publish` tạo state mới trước rồi gọi `notify`. Lỗi renderer phải đi theo đường lỗi lập trình riêng; catch hẹp quanh decode tránh gán sai lỗi trình bày thành lỗi dữ liệu hoặc quyền.

</details>

## Ghi đúng bằng chứng trước khi nối hệ thống thật

Bộ tự kiểm và fixture chứng minh được các quyết định nhỏ của **mô hình**: kiểm tra cấu trúc, chặn v2, chờ cổng thử, đòi snapshot, phát hiện thiếu bước, bỏ bản phát lại theo hợp đồng, tạo state mới và bỏ callback đã mất quyền công bố.

Các phép thử đó không chứng minh:

- Đàm phán WebSocket/subprotocol thật thành công.
- Máy chủ có chính sách xác thực, cấp quyền hoặc thu hồi đúng.
- Cookie, phiên, origin, TLS hay cơ chế mạng đã được cấu hình đúng.
- Trình duyệt thực sự ngừng nhận dữ liệu đúng thời điểm.
- Giao diện hoạt động tốt bằng bàn phím, đọc màn hình hoặc trên mọi engine.
- Giới hạn code unit trong bài là giới hạn bộ nhớ/byte của dịch vụ thật.

CSP connect-src none là lớp giới hạn bổ sung cho ý định không kết nối của trang mẫu. Nó không biến kiểm tra source code thành kiểm chứng an toàn toàn bộ môi trường. Demo không gọi API gửi dữ liệu ngay cả khi không xét CSP.

Khi chuyển tư duy ra một ứng dụng được phép vận hành, hãy chốt tài liệu hợp đồng trước: tên subprotocol, schema, chính sách trường lạ, cách xác định quyền ở dịch vụ, điều kiện phải dừng, quy tắc đồng bộ lại và thông tin nào được ghi nhật ký. Kiểm thử tích hợp, bảo mật và khả năng tiếp cận phải có dữ kiện, môi trường và tiêu chí riêng. Đừng dùng kết quả tự kiểm offline thay cho những bước đó.

## Checklist trước khi xuất bản

- [ ] Tách vận chuyển, hợp đồng, danh tính và quyền; không hiển thị dữ liệu chỉ vì nhận open.
- [ ] Phân biệt subprotocol, v của envelope và revision; không chứa thông tin phiên trong tên hợp đồng.
- [ ] Giữ authority là cổng fixture riêng, không thêm nhánh JSON hoặc nút UI được coi là tự cấp quyền.
- [ ] Decoder nhận chuỗi có ngân sách rõ, JSON đúng và đúng tập trường; không tự ép kiểu hoặc bỏ qua trường lạ.
- [ ] Chỉ nhận snapshot đầu lượt với đúng hai ID, không trùng; toàn bộ snapshot đạt trước một lần commit.
- [ ] Update phải đúng ID, nextSeq và revision kế; kiểm riêng gap thứ tự với gap revision.
- [ ] Bản lặp không đổi nội dung/revision và không bị gọi là bảo đảm exactly-once bền vững.
- [ ] ACCESS_DENIED, ACCESS_EXPIRED và lỗi hợp đồng làm sạch dữ liệu theo chính sách, không tiếp tục nhận update.
- [ ] Khi dừng hoặc thay lượt, đóng nguồn cũ và tắt active trước khi công bố STOPPED; callback giữ lại không đổi snapshot.
- [ ] Renderer dùng textContent; nhật ký chỉ giữ tối đa 12 mã, không raw message hoặc dữ liệu nhận diện.
- [ ] Đối chiếu happy ở cả bước 6 và bước 7, kiểm expired, v2, title-number, gap, subprotocol và early theo mã riêng.
- [ ] Báo rõ kiểm thử mô hình với phần native WebSocket, xác thực, HTTP/TLS, bàn phím và AT chưa thực hiện; không gọi tự kiểm là đánh giá bảo mật.

## Kết luận

Envelope, phiên bản và quyền không phải ba chi tiết thêm sau khi kết nối đã chạy. Chúng quyết định lúc nào ứng dụng hiểu dữ liệu, lúc nào được dùng dữ liệu và lúc nào phải ngừng công bố.

Cách suy nghĩ có thể mang sang dự án là: tách vận chuyển khỏi sẵn sàng; xác nhận hợp đồng trước khi đọc payload; để dịch vụ sở hữu quyết định danh tính/quyền; chỉ commit dữ liệu đúng schema và đúng mốc; thu hồi quyền công bố của lượt cũ; ghi đúng lớp bằng chứng đã thử. Mô hình danh mục nhỏ cho phép kiểm tra từng quyết định đó mà không cần kết nối hoặc thông tin xác thực thật.

## Tài liệu tham khảo

Các nguồn dưới mô tả cơ chế nền. Các trường v/type/stream/seq, hai ID khóa học, cổng authority và chính sách xóa khi ended là hợp đồng của phòng thử, không phải API chuẩn của WebSocket.

- [WHATWG WebSockets — The WebSocket interface](https://websockets.spec.whatwg.org/#the-websocket-interface): tra constructor, trạng thái vận chuyển và subprotocol đã chọn; phân biệt chúng với trạng thái ứng dụng.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): tra subprotocol và mục 10.5 về phạm vi xác thực; không suy một quy trình đăng nhập chung từ giao thức.
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): tra giá trị và cấu trúc cú pháp JSON; không dùng thành công cú pháp thay cho schema nghiệp vụ.
- [ECMAScript — JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): tra việc chuyển JSON text thành giá trị JavaScript và lỗi cú pháp.
- [MDN — WebSocket constructor](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/WebSocket) và [protocol](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/protocol): tra hình dạng tham số và giá trị subprotocol, không thay kiểm thử kết nối thực tế.
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): tra cách thông báo trạng thái không giành focus; đây là tài liệu giải thích, không phải chứng nhận demo đạt khả năng tiếp cận.
