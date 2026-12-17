# Theo dõi bufferedAmount và kiểm soát tốc độ gửi WebSocket

> **Trọng tâm bài học:** Kiểm soát lượng trạng thái còn chờ và điều kiện giao vào cổng bằng số byte, tuổi dữ liệu và nhịp có giới hạn. **Nguyên tắc cốt lõi:** Đo đúng biểu diễn sẽ giao, tách hàng ứng dụng khỏi buffer cục bộ và không gọi bất kỳ quan sát nào là xác nhận từ người nhận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao số byte chờ khác số thông điệp và khác xác nhận nghiệp vụ.
- Phân biệt giới hạn của hàng ứng dụng với quan sát buffer của cổng.
- Dự đoán nhánh gửi, chờ nhịp, tạm dừng theo mốc cao/thấp và hết hạn.
- Chọn thay thế trạng thái cùng chủ đề thay vì tích lũy mọi ảnh chụp.
- Dọn mục chờ khi dừng, đóng hoặc gặp lỗi mà không tự phát lại một ý định.
- Viết kiểm tra có số liệu cụ thể cho một bộ điều phối mà không nhận là đã đo mạng.

## 1. Bối cảnh và kiến thức cần có

Một màn hình theo dõi lớp học có thể tạo trạng thái mới nhanh hơn đường gửi đang xử lý: người học chuyển từ “sẵn sàng” sang “đang đọc”, rồi “đã đọc”. Gọi hàm gửi nhiều lần không có nghĩa người nhận đã dùng được từng trạng thái. Nếu cứ giữ mọi ảnh chụp trung gian, giao diện có thể tiếp tục tạo dữ liệu đã cũ trong khi hàng chờ chưa vơi.

Bài này đặt một bộ điều phối nhỏ giữa nơi tạo trạng thái và cổng gửi. Ta quan sát hai lớp hàng chờ, tính byte trước khi giao, giảm nhịp khi có áp lực và loại bỏ trạng thái không còn giá trị. Phần thực hành dùng cổng giả hoàn toàn ngoại tuyến, không tạo kết nối WebSocket, không có tài khoản và không gửi dữ liệu ra ngoài.

Bạn nên quen với object, Map, JSON, TextEncoder và bốn trạng thái kết nối WebSocket. Không cần một máy chủ để chạy bài. Nếu chưa viết vòng đời WebSocket, chỉ cần hiểu “cổng chưa mở”, “đang mở” và “đã kết thúc” là ba điều kiện khác nhau đối với ứng dụng.

**Phạm vi quan trọng:** ví dụ chỉ mang các ảnh chụp trạng thái lớp học nhỏ, có thể thay thế khi chưa giao. Nó không mang tin nhắn hội thoại cần lưu đủ, lệnh thay đổi dữ liệu hay nội dung cần bảo đảm tác động đúng một lần. Không thay cổng giả bằng một địa chỉ thật để thử bài.

## 2. Quan sát đúng hai lớp, đừng đặt tên “đã gửi” quá sớm

### 2.1. Ba nơi dữ liệu có thể đang nằm

Hãy tách đường đi thành ba ranh giới:

1. Trạng thái còn trong bộ nhớ của bộ điều phối, chưa gọi cổng gửi.
2. Dữ liệu đã được giao cho cổng gửi cục bộ.
3. Ứng dụng bên nhận đã xử lý theo hợp đồng riêng.

Bộ điều phối trong bài chỉ quản lý mục 1 và quan sát một con số ở mục 2. Nó không có dữ kiện về mục 3. Vì vậy, nhật ký ghi “đã giao cho cổng giả”, không ghi “dịch vụ đã lưu” hay “người nhận đã thấy”.

Trong WebSocket của trình duyệt, bufferedAmount là lượng byte dữ liệu ứng dụng đã xếp bằng send nhưng chưa truyền ra mạng theo thời điểm quan sát do đặc tả quy định; không tính phần đóng khung, buffer hệ điều hành hay phần cứng. Chuỗi được tính theo UTF-8. Getter còn có chi tiết theo lượt event loop, nên không dùng một vòng lặp đồng bộ để chờ nó giảm. [WHATWG WebSockets: bufferedAmount và send](https://websockets.spec.whatwg.org/#dom-websocket-bufferedamount).

Con số về 0 không chứng minh người nhận đã xử lý. Xác nhận nghiệp vụ cần thông điệp và trạng thái riêng. Đóng kết nối cũng không phải phép “đặt lại buffer về 0”. [MDN: bufferedAmount](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/bufferedAmount).

### 2.2. Hai đồng hồ không được đánh tráo

Ta thường thấy các tên “nhanh”, “chậm”, “250 ms” rồi vô thức coi chúng là kết quả đo. Trong phòng thử của bài:

- Thời gian là số nguyên do nút bấm tăng.
- Xả 32 byte là thao tác trên một biến của cổng giả.
- Không có bộ lập lịch trình duyệt thật cho đường gửi.
- Không có gói tin, băng thông hay người nhận.

Mốc 250 ms giúp kiểm tra phép so sánh now với nextAllowedAt. Nó không nói mạng đạt bốn thông điệp mỗi giây. Một lần bấm “Bơm” không tăng thời gian; một lần bấm “Tiến” tăng đúng một bước và chỉ thử giao tối đa một mục.

Nếu bạn giữ được cách gọi này, bản báo cáo sẽ không biến kết quả logic thành kết luận về hạ tầng. Ví dụ “sau bước thứ hai, hàm trả rate-wait” là dữ kiện. “Mạng bị nghẽn” là một nguyên nhân chưa được mô hình đo.

### 2.3. Số ký tự không thay số byte

Đo chuỗi trước khi xếp hàng bằng cùng biểu diễn sẽ giao cho cổng:

```javascript
const text = "Đã đọc";
console.log(text.length);                              // 6 code unit UTF-16
console.log(new TextEncoder().encode(text).byteLength); // 11 byte UTF-8
```

Không tính mỗi trường riêng rồi quên dấu ngoặc, tên field, dấu phẩy của JSON. Ta serialize một lần, lưu nguyên text đó và đo đúng text đó. Khi đến lượt giao, không dựng lại JSON từ object đang bị người tạo thay đổi.

TextEncoder là API mã hóa UTF-8; dùng byteLength của kết quả, không dùng length của chuỗi như số byte. [WHATWG Encoding: TextEncoder](https://encoding.spec.whatwg.org/#interface-textencoder).

Với dữ liệu nhị phân, cần xác định phần byte thực sự được dùng, không nhầm một view với toàn bộ buffer nền. Phòng thử chỉ nhận chuỗi JSON để giữ một hợp đồng nhỏ và có thể đối chiếu.

## 3. Quyết định chính sách trước khi viết vòng bơm

### 3.1. Không có một chữ “backpressure” giải quyết mọi việc

Có ba quyết định độc lập:

| Câu hỏi | Dữ kiện trong bài | Chính sách |
| --- | --- | --- |
| Có chỗ cho trạng thái chưa giao không? | Số mục và tổng byte hàng ứng dụng | Từ chối mẫu mới nếu vượt một trong hai giới hạn |
| Có nên giao thêm vào cổng lúc này không? | bufferedAmount giả cộng số byte mục đầu | Tạm dừng trước khi tổng dự kiến vượt mốc cao |
| Có nên giao ngay trong lần gọi hiện tại không? | Giờ mô hình so với nextAllowedAt | Chờ khoảng cách tối thiểu, mỗi lần bơm tối đa một mục |

Chỉ đặt giới hạn byte ở cổng mà không giới hạn hàng ứng dụng vẫn bỏ sót nơi tạo dữ liệu. Chỉ làm chậm bằng thời gian mà không quan sát áp lực vẫn có thể tiếp tục giao khi cổng không vơi. Chỉ chặn số lượng mà không tính kích thước làm ba mục ngắn và ba mục dài bị đối xử như nhau.

Mô hình lựa chọn số nhỏ, công khai để dễ tính. Đây là giới hạn sư phạm của bài, không phải một ngưỡng WebSocket tiêu chuẩn hoặc cấu hình khuyến nghị cho mọi sản phẩm.

### 3.2. Dùng tổng dự kiến thay vì đợi vượt rồi mới dừng

Giả sử buffer hiện tại là B, mục đầu dài N byte và mốc cao là H. Chỉ giao khi:

```text
B + N <= H
```

Trong bài, H = 256. Nếu B = 207 và N = 65 thì tổng dự kiến là 272. Bộ điều phối dừng trước lời gọi send; buffer giả vẫn bằng 207. Không cần giao thử rồi xem con số có vượt hay không.

Điều này chỉ đúng với phạm vi sở hữu đã nêu: một bộ điều phối là nơi duy nhất gọi cổng giả. Nếu một widget khác tự gọi cổng, tổng dự kiến được tính từ một quan sát có thể không còn đại diện cho toàn bộ chính sách. Tách cổng khỏi các nơi tạo dữ liệu là điều kiện thiết kế, không phải một phép so sánh bổ sung có thể sửa việc nhiều nơi cùng gửi.

### 3.3. Mốc thấp tạo vùng đệm cho quyết định tiếp tục

Nếu vừa dừng ở 256 rồi vừa xuống 255 đã tiếp tục, một dao động nhỏ khiến trạng thái bật/tắt liên tục. Bài dùng:

- Mốc cao H = 256 byte.
- Mốc thấp L = 64 byte.
- Sau khi bị chặn theo mốc cao, tiếp tục chờ cho tới khi quan sát B <= L.
- Khi được tiếp tục vẫn kiểm tra lại B + N <= H.

Ví dụ B = 207, bị chặn; xả 128 còn 79 thì chưa tiếp tục. Xả thêm 15 còn 64 thì được thử lại. Nếu mục đầu là 65 byte, sau khi giao buffer giả thành 129.

Vùng giữa L và H có ý nghĩa phụ thuộc lịch sử: khi chưa tạm dừng, một mục nhỏ có thể được nhận; khi đã tạm dừng, cần đợi mốc thấp. Đó là lý do một biến paused có thể hữu ích thay vì suy nó trực tiếp từ B ở mọi lần gọi.

Bài còn yêu cầu maxMessageBytes <= H − L. Sau khi về mốc thấp, một mục hợp lệ lớn nhất vẫn có chỗ theo ngân sách này. Đây là bất biến của thiết kế bài. Nó không biến getter thành khóa đồng bộ cho những nơi khác.

### 3.4. Nhịp giao không được “bù” bằng một đợt dồn

Bộ điều phối đặt nextAllowedAt = now + gap sau một lần giao. Nếu đồng hồ nhảy từ 0 tới 2000, nó không cố giao tám lần để bù các khoảng 250 ms đã qua. Một lần pump vẫn chỉ giao một mục. Người gọi có thể quyết định lịch gọi tiếp theo, còn hàm không tự tạo vòng lặp bù.

Trong ứng dụng thật, một callback timer chạy muộn không có nghĩa được quyền phát mọi dữ liệu đã tích lại. Quy tắc xử lý khi trở lại cần được thiết kế theo giá trị dữ liệu còn lại, vòng đời trang và hợp đồng dịch vụ. Phòng thử không cài timer, nên cũng không có cam kết độ chính xác của timer.

### 3.5. Chọn giữ mới nhất hay giữ đủ trước khi coalesce

Trong hàng ứng dụng, hai trạng thái cùng topic có thể được gộp:

- dom/revision1/reading còn chờ.
- dom/revision2/done tới sau.
- Thay mục còn chờ bằng revision2, không giữ cả hai.

Ta không thu hồi revision1 nếu nó đã giao cho cổng. Hàng ứng dụng không sở hữu buffer của cổng. Nếu cần cho bên nhận biết thứ tự, revision là một phần hợp đồng dữ liệu; không suy thứ tự từ số byte.

Map giữ thứ tự vị trí đã có khi cập nhật một khóa trong thiết kế này: thay dom không đẩy dom xuống cuối. Điều đó cho phép quan sát hàng theo vị trí topic được nhận. Thời điểm queuedAt của bản mới được thay bằng giờ mới, vì nó là một ảnh chụp mới, không phải bản cũ vừa được “gia hạn”.

Không áp dụng quy tắc này cho mọi thông điệp. Một chuỗi ghi chép cần giữ đủ và một ảnh chụp thay thế được là hai loại nghiệp vụ khác nhau. Nếu xóa trạng thái trung gian làm mất ý nghĩa, phải chọn hợp đồng khác, không đổi tên “bỏ mất” thành “tối ưu”.

### 3.6. Đường quyết định của một lần bơm

Sơ đồ mô tả pump của mô hình, không mô tả stack mạng. offer là đường nhận riêng và không tự đi vào send. Mọi nhánh chờ trả quyền điều khiển cho caller; không có vòng lặp chạy cho đến khi buffer vơi.

```mermaid
flowchart TD
  A["Gọi pump với giờ mô hình hợp lệ"] --> B{"Sender đã dừng?"}
  B -->|Có| C["Trả stopped, không phát lại"]
  B -->|Không| D["Loại snapshot hết tuổi"]
  D --> E{"Cổng CLOSING hoặc CLOSED?"}
  E -->|Có| F["Dừng và bỏ pending"]
  E -->|Không| G{"Cổng OPEN?"}
  G -->|Không| H["Trả not-open"]
  G -->|Có| I{"Hàng ứng dụng rỗng?"}
  I -->|Có| J["Trả idle"]
  I -->|Không| K["Đọc bufferedAmount cục bộ"]
  K --> L{"Quan sát là số byte hợp lệ?"}
  L -->|Không| F
  L -->|Có| M{"Đang paused và còn trên mốc thấp?"}
  M -->|Có| N["Trả paused, giữ mục còn tuổi"]
  M -->|Không| O{"Buffer cộng byte đầu vượt mốc cao?"}
  O -->|Có| P["Đặt paused, trả high-water"]
  O -->|Không| Q{"Chưa tới nhịp giao?"}
  Q -->|Có| R["Trả rate-wait"]
  Q -->|Không| S{"Còn ngân sách handoff?"}
  S -->|Không| F
  S -->|Có| T["Thử một lời gọi send"]
  T -->|Ném lỗi| F
  T -->|Trở lại| U["Xóa đúng mục, tăng handed, đặt nhịp mới"]
```

Ngoại lệ do một getter của adapter tự viết ném ra khác giá trị byte âm/NaN: getter được đọc ngoài try của send nên ngoại lệ ấy đi ra caller. Trong trang mẫu, act bắt lỗi cục bộ rồi stop; caller gọi trực tiếp phải có ranh giới xử lý tương ứng. Đây là hợp đồng adapter của bài, không phải tuyên bố getter WebSocket gốc sẽ ném theo các ca giả.

## 4. Hợp đồng của phòng thử lớp học ngoại tuyến

### 4.1. Dữ kiện hữu hạn và quan sát được

Trang có bốn topic cố định: dom, events, forms, components. Phase chỉ nhận ready, reading, done. Revision là số nguyên từ 1 đến 3. Người học không nhập endpoint hoặc nội dung tùy ý.

Mười mẫu được đề nghị theo thứ tự:

| Mẫu | Topic | Revision | Phase | Byte JSON |
| --- | --- | ---: | --- | ---: |
| 1 | dom | 1 | reading | 68 |
| 2 | events | 1 | reading | 71 |
| 3 | forms | 1 | ready | 68 |
| 4 | dom | 2 | done | 65 |
| 5 | components | 1 | ready | 73 |
| 6 | events | 2 | done | 68 |
| 7 | forms | 2 | reading | 70 |
| 8 | components | 2 | reading | 75 |
| 9 | forms | 3 | done | 67 |
| 10 | components | 3 | done | 72 |

Các con số do JSON trong code tạo ra, không gồm tên tiếng Việt để hiển thị. Nhãn tiếng Việt nằm trong LABELS, không được đưa vào thông điệp. Nếu sửa cấu trúc JSON, bảng byte và các phép tính đối chiếu phải thay theo.

Các giới hạn mặc định:

- Tối đa 3 topic còn chờ và 256 byte JSON còn chờ.
- Một thông điệp tối đa 128 byte.
- Mốc cao/thấp 256/64 byte.
- Khoảng cách giữa hai lần giao ít nhất 250 ms mô hình.
- Hết hạn ở tuổi >= 2000 ms mô hình.
- Tối đa 16 đề nghị trong lõi; giao diện chỉ có 10 mẫu.
- Tối đa 16 lần giao; transcript của cổng giả cũng hữu hạn.
- Đồng hồ dừng ở 12000 ms mô hình; nhật ký chỉ giữ 12 dòng.

Giới hạn byte là tổng biểu diễn JSON trong hàng, không phải phép đo toàn bộ bộ nhớ JavaScript. Object, Map và chuỗi còn có chi phí quản lý. Việc giới hạn số mục đồng thời giúp giữ rõ cả hai khía cạnh thay vì gọi một con số là “tổng RAM”.

### 4.2. Trạng thái nào được coi là terminal?

Bộ điều phối không nhận lại công việc sau stop. Đóng cổng, quan sát buffer không hợp lệ hoặc lỗi send đều dừng hàng ứng dụng và bỏ các mục chưa giao. Không tự mở lại cổng, không tự phát lại các mục vừa bỏ và không tự nối một phiên mới.

Phần mô phỏng chỉ ném MODEL_SEND_FAILURE trước khi nhận dữ liệu. Bài không suy từ đặc điểm đó rằng mọi ngoại lệ gửi ở một hệ thống thật đều chứng minh không có hiệu ứng. Kết quả thực cần hợp đồng nhận/xác nhận riêng; bộ điều phối tại đây chọn dừng, không quyết định thử lại.

Với API gốc, send khi CONNECTING ném InvalidStateError; send không trả một Promise xác nhận nhận. Bài chủ động chỉ gọi cổng ở OPEN và dừng ở CLOSING/CLOSED, không dùng “không ném” làm bằng chứng thành công nghiệp vụ. [WHATWG WebSockets: send](https://websockets.spec.whatwg.org/#dom-websocket-send).

### 4.3. Những điều cổng giả cố ý không làm

createModelSocket không phải bản cài đặt giao thức WebSocket. Nó:

- Không thực hiện handshake, mã hóa, kết nối hay nén.
- Không tạo event lifecycle gốc.
- Không mô phỏng mọi quy tắc send khi đóng.
- Không đo việc byte đi qua hệ điều hành.
- Không tạo phản hồi xác nhận hoặc hành vi dịch vụ.
- Chỉ lưu text đã giao và giảm một biến bằng drainModel khi bấm nút.

Một số tương đồng giúp kiểm tra chính sách, nhưng không được đánh tráo thành kiểm chứng nền tảng. Ví dụ fake đặt buffered tăng ngay sau send để phép tính dễ nhìn. Thời điểm quan sát getter gốc theo event loop phải đọc trong đặc tả, không suy từ fake.

## 5. Ví dụ hoàn chỉnh: hai hàng chờ, một cổng giả

**Hành trình nghiệm thu đầu-cuối:** dùng đúng mười mẫu của bảng, đề nghị 1–4 lúc chưa OPEN, xác nhận hàng 3 topic/204 byte với dom2 ở đầu; đề nghị 5 bị từ chối. Mở rồi Bơm tại 0, nhận transcript chỉ có dom2, buffer cục bộ 65 và hàng còn 139 byte. Bơm ngay lần nữa phải chờ nhịp; nếu đóng, chỉ hai mục còn chờ bị bỏ, không khẳng định đã hoàn tác mục đã giao.

**Năm quyết định thiết kế cần đối chiếu:** snapshot text bất biến giữ byte và payload nhất quán; hai giới hạn nhận bao phủ cả số mục lẫn cỡ hàng; hysteresis tránh tiếp tục quá sớm sau áp lực; gap không tích lũy quyền giao; stop chỉ xử lý phần mà hàng ứng dụng còn sở hữu. Nhánh biên expiry hoặc lỗi send được chạy trên thế giới mới ở mục hành trình, không trộn vào lịch cơ bản rồi ép giữ kết quả 204 byte.

Tạo tệp HTML của riêng bạn, chép nguyên khối dưới rồi mở bằng trình duyệt có TextEncoder, Map và các API DOM thông thường. Không cần chạy server, cài package hay bật mạng. Không thêm một WebSocket thật vào mã.

Một lượt thử cơ bản: đề nghị ba mẫu đầu lúc chưa mở cổng, quan sát 3 mục/207 byte; đề nghị mẫu thứ tư để thay dom còn chờ thành revision2/65 byte. Khi mở cổng, nó chưa tự giao. Bấm Bơm để giao một mục, rồi bấm Bơm ngay lần nữa để thấy rate-wait. Tiến một bước mới có thể giao tiếp.

Nút Xả chỉ điều khiển biến drainOn; nó không tự xả ngay. Nút Tiến tăng đồng hồ, có thể xả 32 byte giả, rồi gọi pump đúng một lần. Không có vòng lặp chạy nền hoặc timer thật trong demo.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
<title>Bàn quan sát hàng gửi offline</title>
<style>
  body { font: 1rem/1.5 system-ui, sans-serif; max-width: 68rem; margin: auto; padding: 1.2rem; }
  button { font: inherit; padding: .45rem .7rem; margin: .2rem; }
  button:focus-visible { outline: 3px solid #0755a6; outline-offset: 2px; }
  pre { overflow: auto; background: #f0f3f7; padding: 1rem; white-space: pre-wrap; }
  .notice { padding: .8rem; border: 2px solid #375e8b; }
</style>
</head>
<body>
<h1>Bàn quan sát hàng gửi offline</h1>
<p class="notice">Không có WebSocket thật. Các byte và mốc giờ ở dưới thuộc mô hình
do nút bấm điều khiển, không đo mạng và không có ACK từ dịch vụ.</p>
<div role="group" aria-label="Điều khiển mô hình">
  <button id="open" type="button">Mở cổng giả</button>
  <button id="offer" type="button">Đề nghị mẫu kế tiếp</button>
  <button id="pump" type="button">Bơm, không tăng giờ</button>
  <button id="step" type="button">Tiến 250 ms mô hình</button>
  <button id="toggle" type="button"></button>
  <button id="fail" type="button">Gài lỗi send giả kế tiếp</button>
  <button id="close" type="button">Đóng cổng giả</button>
  <button id="stop" type="button">Dừng và bỏ mục còn chờ</button>
  <button id="reset" type="button">Đặt lại thế giới</button>
  <button id="test" type="button">Tự kiểm mô hình</button>
</div>
<p id="status" role="status" aria-live="polite"></p>
<h2>Hai lớp hàng chờ</h2>
<pre id="summary"></pre>
<h2>Mục còn trong hàng ứng dụng</h2>
<ul id="pending"></ul>
<h2>Lịch giao cho cổng giả, không phải lịch nhận tại dịch vụ</h2>
<pre id="handed"></pre>
<h2>Nhật ký gần nhất</h2>
<pre id="log"></pre>
<script>
"use strict";
const OPEN = 1;
const CONNECTING = 0;
const CLOSING = 2;
const CLOSED = 3;
const encoder = new TextEncoder();

const SAMPLES = Object.freeze([
  ["dom", 1, "reading"],
  ["events", 1, "reading"],
  ["forms", 1, "ready"],
  ["dom", 2, "done"],
  ["components", 1, "ready"],
  ["events", 2, "done"],
  ["forms", 2, "reading"],
  ["components", 2, "reading"],
  ["forms", 3, "done"],
  ["components", 3, "done"]
].map(row => Object.freeze(row)));

const LABELS = Object.freeze({
  dom: "Cấu trúc DOM",
  events: "Sự kiện",
  forms: "Biểu mẫu",
  components: "Thành phần"
});

function encodeStatus(input) {
  if (!Array.isArray(input) || input.length !== 3) {
    throw new TypeError("Cần bộ ba topic, revision, phase");
  }
  const [topic, revision, phase] = input;
  if (!Object.hasOwn(LABELS, topic) ||
      !Number.isInteger(revision) || revision < 1 || revision > 3 ||
      !["ready", "reading", "done"].includes(phase)) {
    throw new TypeError("Ngoài hợp đồng trạng thái lớp học");
  }
  const text = JSON.stringify({ v: 1, type: "status", topic, revision, phase });
  return Object.freeze({
    topic, revision, phase, text,
    bytes: encoder.encode(text).byteLength
  });
}

function createModelSocket() {
  let state = CONNECTING;
  let buffered = 0;
  let failNext = false;
  const handed = [];

  return Object.freeze({
    get readyState() { return state; },
    get bufferedAmount() { return buffered; },
    openModel() {
      if (state !== CONNECTING) return false;
      state = OPEN;
      return true;
    },
    send(text) {
      if (state !== OPEN) throw new Error("MODEL_NOT_OPEN");
      if (failNext) {
        failNext = false;
        throw new Error("MODEL_SEND_FAILURE");
      }
      if (typeof text !== "string") throw new TypeError("MODEL_TEXT_ONLY");
      const bytes = encoder.encode(text).byteLength;
      if (bytes > 128 || handed.length >= 16 || buffered + bytes > 512) {
        throw new Error("MODEL_LIMIT");
      }
      handed.push(text);
      buffered += bytes;
    },
    drainModel(bytes) {
      if (!Number.isSafeInteger(bytes) || bytes < 0 || bytes > 128) {
        throw new RangeError("Chỉ xả từ 0 đến 128 byte mỗi bước");
      }
      if (state !== OPEN) return 0;
      const removed = Math.min(bytes, buffered);
      buffered -= removed;
      return removed;
    },
    closeModel() {
      if (state === CLOSED) return;
      state = CLOSED;
      // Cố ý không đặt buffered về 0; đây cũng không phải ACK.
    },
    failNextModel() {
      if (state !== OPEN) return false;
      failNext = true;
      return true;
    },
    inspectModel() {
      return Object.freeze({
        readyState: state,
        bufferedAmount: buffered,
        handed: Object.freeze(handed.slice())
      });
    }
  });
}

function createSender(port, options = {}) {
  const limits = Object.freeze({
    high: 256, low: 64,
    gap: 250, maxAge: 2000,
    maxPending: 3, maxQueueBytes: 256, maxMessageBytes: 128,
    ...options
  });
  for (const name of Object.keys(limits)) {
    if (!["high", "low", "gap", "maxAge", "maxPending",
          "maxQueueBytes", "maxMessageBytes"].includes(name)) {
      throw new TypeError("Tùy chọn không được hỗ trợ");
    }
    if (!Number.isSafeInteger(limits[name])) {
      throw new TypeError("Giới hạn phải là số nguyên an toàn");
    }
  }
  if (limits.low < 0 || limits.high <= limits.low || limits.high > 512 ||
      limits.maxMessageBytes < 1 ||
      limits.maxMessageBytes > limits.high - limits.low ||
      limits.maxMessageBytes > 128 ||
      limits.maxPending < 1 || limits.maxPending > 4 ||
      limits.maxQueueBytes < limits.maxMessageBytes ||
      limits.maxQueueBytes > 512 ||
      limits.gap < 250 || limits.gap > 1000 ||
      limits.maxAge < 500 || limits.maxAge > 4000) {
    throw new RangeError("Bộ giới hạn không hợp lệ");
  }

  const pending = new Map();
  let queuedBytes = 0;
  let lastClock = 0;
  let nextAllowedAt = 0;
  let paused = false;
  let stopped = false;
  let stopReason = null;
  const stats = {
    offers: 0, queued: 0, replaced: 0, refused: 0,
    expired: 0, handed: 0, discarded: 0
  };

  function timeAt(now) {
    if (!Number.isSafeInteger(now) || now < lastClock || now > 12000) {
      throw new RangeError("Đồng hồ phải tăng, tối đa 12000 ms");
    }
    lastClock = now;
    return now;
  }

  function remove(topic) {
    const row = pending.get(topic);
    if (!row) return;
    queuedBytes -= row.bytes;
    pending.delete(topic);
  }

  function expire(now) {
    for (const [topic, row] of pending) {
      if (now - row.queuedAt >= limits.maxAge) {
        remove(topic);
        stats.expired++;
      }
    }
  }

  function stop(reason = "user") {
    if (!stopped) {
      stats.discarded += pending.size;
      pending.clear();
      queuedBytes = 0;
      paused = false;
      stopped = true;
      stopReason = reason;
    }
    return Object.freeze({ kind: "stopped", reason: stopReason });
  }

  function offer(input, now) {
    timeAt(now);
    if (stopped) return Object.freeze({ kind: "stopped", reason: stopReason });
    if (stats.offers >= 16) return Object.freeze({ kind: "offer-budget" });
    stats.offers++;
    expire(now);
    const item = encodeStatus(input);
    if (item.bytes > limits.maxMessageBytes) {
      stats.refused++;
      return Object.freeze({ kind: "message-too-large" });
    }
    const previous = pending.get(item.topic);
    if (previous && item.revision <= previous.revision) {
      stats.refused++;
      return Object.freeze({ kind: "not-newer" });
    }
    const projectedBytes = queuedBytes - (previous?.bytes ?? 0) + item.bytes;
    const projectedCount = pending.size + (previous ? 0 : 1);
    if (projectedCount > limits.maxPending ||
        projectedBytes > limits.maxQueueBytes) {
      stats.refused++;
      return Object.freeze({ kind: "queue-full" });
    }

    const row = Object.freeze({ ...item, queuedAt: now });
    pending.set(item.topic, row);
    queuedBytes = projectedBytes;
    if (previous) stats.replaced++;
    else stats.queued++;
    return Object.freeze({ kind: previous ? "replaced" : "queued" });
  }

  function pump(now) {
    timeAt(now);
    if (stopped) return Object.freeze({ kind: "stopped", reason: stopReason });
    expire(now);
    const state = port.readyState;
    if (state === CLOSING || state === CLOSED) {
      return stop("connection-ended");
    }
    if (state !== OPEN) return Object.freeze({ kind: "not-open" });
    if (pending.size === 0) return Object.freeze({ kind: "idle" });

    const buffered = port.bufferedAmount;
    if (!Number.isSafeInteger(buffered) || buffered < 0) {
      return stop("invalid-buffer-observation");
    }
    if (paused) {
      if (buffered > limits.low) return Object.freeze({ kind: "paused" });
      paused = false;
    }
    const row = pending.values().next().value;
    if (buffered + row.bytes > limits.high) {
      paused = true;
      return Object.freeze({ kind: "high-water" });
    }
    if (now < nextAllowedAt) return Object.freeze({ kind: "rate-wait" });
    if (stats.handed >= 16) return stop("handoff-budget");

    try {
      port.send(row.text);
    } catch {
      return stop("send-failed");
    }
    remove(row.topic);
    stats.handed++;
    nextAllowedAt = now + limits.gap;
    return Object.freeze({
      kind: "handed-to-port",
      topic: row.topic, revision: row.revision, bytes: row.bytes
    });
  }

  function inspect() {
    return Object.freeze({
      limits, stopped, stopReason, paused, queuedBytes, nextAllowedAt,
      pending: Object.freeze(Array.from(pending.values(), row =>
        Object.freeze({
          topic: row.topic, revision: row.revision, phase: row.phase,
          bytes: row.bytes, queuedAt: row.queuedAt
        })
      )),
      stats: Object.freeze({ ...stats })
    });
  }

  return Object.freeze({ offer, pump, stop, inspect });
}

function runModelChecks() {
  let count = 0;
  const check = (yes, label) => {
    if (!yes) throw new Error("CHECK: " + label);
    count++;
  };
  const world = (options) => {
    const port = createModelSocket();
    return { port, sender: createSender(port, options) };
  };
  const put = (w, sample, t = 0) => w.sender.offer(SAMPLES[sample], t);
  const step = (w, t) => w.sender.pump(t);

  check(encoder.encode("Đã đọc").byteLength === 11, "UTF-8 bytes");
  check("Đã đọc".length === 6, "UTF-16 length");
  {
    const w = world();
    check(put(w, 0).kind === "queued", "queue before open");
    check(step(w, 0).kind === "not-open", "no send while connecting");
    check(w.port.inspectModel().handed.length === 0, "nothing handed");
    w.port.openModel();
    check(step(w, 0).kind === "handed-to-port", "first handoff");
    check(w.port.bufferedAmount === 68, "68 byte dom message");
    check(w.sender.inspect().pending.length === 0, "pending removed");
    put(w, 1);
    check(step(w, 0).kind === "rate-wait", "same-time blocked");
    check(step(w, 249).kind === "rate-wait", "before gap");
    check(step(w, 250).kind === "handed-to-port", "gap boundary");
  }
  {
    const w = world();
    put(w, 0);
    check(put(w, 3).kind === "replaced", "coalesce same topic");
    const view = w.sender.inspect();
    check(view.pending.length === 1, "one pending topic");
    check(view.pending[0].revision === 2, "new revision");
    check(view.queuedBytes === 65, "replace byte accounting");
    check(put(w, 0).kind === "not-newer", "older pending refused");
  }
  {
    const w = world();
    put(w, 0); put(w, 1); put(w, 2);
    check(put(w, 4).kind === "queue-full", "fourth topic refused");
    check(w.sender.inspect().pending.length === 3, "count cap");
    check(w.sender.inspect().queuedBytes === 207, "exact queue bytes");
  }
  {
    const w = world({ maxQueueBytes: 128 });
    put(w, 0);
    check(put(w, 1).kind === "queue-full", "byte cap before count");
  }
  {
    const w = world();
    w.port.openModel();
    // Các lượt đều cách nhau 250 ms; không xả buffer giả.
    put(w, 0); step(w, 0);       // 68
    put(w, 1, 250); step(w, 250); // 139
    put(w, 2, 500); step(w, 500); // 207
    put(w, 3, 750);
    check(step(w, 750).kind === "high-water", "projected 272 > 256");
    check(w.port.bufferedAmount === 207, "no overshoot");
    w.port.drainModel(128);      // 79
    check(step(w, 1000).kind === "paused", "79 remains above low");
    w.port.drainModel(15);       // 64
    check(step(w, 1250).kind === "handed-to-port", "resume at low");
    check(w.port.bufferedAmount === 129, "64 + 65");
    w.port.drainModel(128);
    w.port.drainModel(1);
    check(w.port.bufferedAmount === 0, "drained, not ACK");
    check(w.sender.inspect().stats.handed === 4, "handoff count only");
  }
  {
    const w = world();
    put(w, 0);
    w.port.openModel();
    check(step(w, 2000).kind === "idle", "expires at maxAge");
    check(w.sender.inspect().stats.expired === 1, "expiry count");
  }
  {
    const w = world();
    w.port.openModel(); put(w, 0);
    w.port.failNextModel();
    check(step(w, 0).reason === "send-failed", "send failure is terminal");
    check(w.sender.inspect().queuedBytes === 0, "terminal cleanup");
    check(put(w, 1).kind === "stopped", "no automatic replay");
  }
  {
    const w = world();
    w.port.openModel(); put(w, 0); step(w, 0); put(w, 1);
    w.port.closeModel();
    check(step(w, 250).reason === "connection-ended", "closed is terminal");
    check(w.port.bufferedAmount === 68, "close not reset model buffer");
    check(w.sender.inspect().stats.discarded === 1, "pending discarded");
  }
  return Object.freeze({ passed: count });
}

const names = {
  queued: "Đã vào hàng ứng dụng",
  replaced: "Đã thay trạng thái cùng topic còn chờ",
  "not-newer": "Từ chối revision không mới hơn mục còn chờ",
  "queue-full": "Từ chối vì hàng ứng dụng đầy",
  "message-too-large": "Từ chối vì vượt cỡ một thông điệp",
  "not-open": "Chưa OPEN, chưa giao",
  idle: "Không có mục còn chờ",
  "rate-wait": "Chờ khoảng cách tối thiểu",
  "high-water": "Tạm dừng: tổng dự kiến vượt mốc cao",
  paused: "Còn trên mốc thấp, tiếp tục tạm dừng",
  "handed-to-port": "Đã giao cho cổng giả, KHÔNG phải ACK",
  stopped: "Đã dừng",
  "offer-budget": "Hết ngân sách đề nghị"
};

const byId = id => document.getElementById(id);
let port;
let sender;
let now;
let nextSample;
let drainOn;
let logs;

function describe(result) {
  if (typeof result === "string") return result;
  const base = names[result.kind] ?? result.kind;
  const extra = result.reason ? " (" + result.reason + ")" : "";
  return base + extra;
}

function addLog(result) {
  logs.push(now + " ms: " + describe(result));
  if (logs.length > 12) logs.shift();
  byId("status").textContent = logs[logs.length - 1];
}

function render() {
  const app = sender.inspect();
  const wire = port.inspectModel();
  const stateName = ["CONNECTING", "OPEN", "CLOSING", "CLOSED"][wire.readyState];
  byId("summary").textContent = JSON.stringify({
    modelTimeMs: now,
    modelPort: stateName,
    modelBufferedBytes: wire.bufferedAmount,
    pendingAppBytes: app.queuedBytes,
    pendingAppCount: app.pending.length,
    pausedForBuffer: app.paused,
    nextAllowedAt: app.nextAllowedAt,
    stopped: app.stopped,
    stopReason: app.stopReason,
    remainingFixedSamples: SAMPLES.length - nextSample,
    counters: app.stats
  }, null, 2);
  byId("pending").replaceChildren();
  for (const item of app.pending) {
    const li = document.createElement("li");
    li.textContent = LABELS[item.topic] + " | rev " + item.revision +
      " | " + item.phase + " | " + item.bytes + " byte" +
      " | tuổi " + (now - item.queuedAt) + " ms";
    byId("pending").append(li);
  }
  const transcript = wire.handed.map(text => {
    const item = JSON.parse(text);
    return item.topic + "/rev" + item.revision + "/" + item.phase;
  });
  byId("handed").textContent = transcript.length
    ? transcript.join("\n")
    : "Chưa giao thông điệp nào cho cổng giả.";
  byId("log").textContent = logs.join("\n");
  byId("open").disabled = app.stopped || wire.readyState !== CONNECTING;
  byId("offer").disabled = app.stopped || nextSample >= SAMPLES.length;
  byId("pump").disabled = app.stopped;
  byId("step").disabled = app.stopped || now >= 12000;
  byId("toggle").disabled = app.stopped;
  byId("toggle").textContent = drainOn
    ? "Xả giả 32 byte/bước: đang bật"
    : "Xả giả 32 byte/bước: đang tắt";
  byId("fail").disabled = app.stopped || wire.readyState !== OPEN;
  byId("close").disabled = app.stopped || wire.readyState === CLOSED;
  byId("stop").disabled = app.stopped;
}

function act(work) {
  try {
    addLog(work());
  } catch {
    sender.stop("unexpected-local-error");
    addLog("Lỗi cục bộ: đã dừng; đặt lại để thử lại từ đầu.");
  }
  render();
}

function resetWorld() {
  if (sender) sender.stop("reset");
  if (port) port.closeModel();
  port = createModelSocket();
  sender = createSender(port);
  now = 0;
  nextSample = 0;
  drainOn = true;
  logs = [];
  addLog("Thế giới offline mới; chưa mở cổng giả.");
  render();
}

byId("open").addEventListener("click", () => act(() => {
  const changed = port.openModel();
  return changed ? "Cổng giả chuyển OPEN; chưa tự bơm hàng." : "Không đổi trạng thái.";
}));
byId("offer").addEventListener("click", () => act(() => {
  if (nextSample >= SAMPLES.length) return "Hết 10 mẫu cố định.";
  const sample = SAMPLES[nextSample++];
  return sender.offer(sample, now);
}));
byId("pump").addEventListener("click", () => act(() => sender.pump(now)));
byId("step").addEventListener("click", () => act(() => {
  if (now >= 12000) return "Đã đạt giới hạn đồng hồ mô hình.";
  now += 250;
  if (drainOn) port.drainModel(32);
  return sender.pump(now);
}));
byId("toggle").addEventListener("click", () => act(() => {
  drainOn = !drainOn;
  return drainOn ? "Bật xả giả ở bước kế tiếp." : "Tắt xả giả; không đổi buffer ngay.";
}));
byId("fail").addEventListener("click", () => act(() => {
  port.failNextModel();
  return "Lần send giả kế tiếp sẽ ném lỗi trước khi nhận dữ liệu.";
}));
byId("close").addEventListener("click", () => act(() => {
  port.closeModel();
  return sender.pump(now);
}));
byId("stop").addEventListener("click", () => act(() => {
  const result = sender.stop("user");
  port.closeModel();
  return result;
}));
byId("reset").addEventListener("click", resetWorld);
byId("test").addEventListener("click", () => act(() => {
  const result = runModelChecks();
  return "Tự kiểm mô hình PASS: " + result.passed + " điều kiện.";
}));
window.addEventListener("pagehide", () => {
  sender.stop("pagehide");
  port.closeModel();
});
resetWorld();
</script>
</body>
</html>
```

## 6. Đọc thiết kế theo quyền sở hữu

### 6.1. offer không âm thầm gọi send

offer có trách nhiệm xác nhận đồng hồ, kiểm tra vòng đời, loại mục hết tuổi, dựng snapshot text, đo byte và tính kích thước dự kiến. Nó chỉ nhận hoặc từ chối, không bơm ngay.

Đặt hai trách nhiệm cạnh nhau thường che mất lý do một mẫu được nhận nhưng chưa giao. Ở đây, khi queued xuất hiện, ta biết đúng ranh giới: hàng ứng dụng vừa nhận một mục. Khi replaced xuất hiện, một bản cùng topic còn chờ đã bị thay. Không có hứa hẹn về cổng hoặc bên nhận.

Sau queue-full, mẫu đã được tiêu thụ khỏi danh sách 10 mẫu của giao diện. Nó không nằm trong một hàng “chờ ngầm” khác. Muốn chính sách đề nghị lại phải thiết kế riêng và nói rõ trạng thái nào còn giá trị; demo không có chính sách đó.

Nếu input sai hình dạng, encodeStatus ném lỗi lập trình thay vì nhận một object không rõ nghĩa. Mẫu trên UI đã cố định nên đây không phải nhánh thông thường của người học. Bộ kiểm thử có thể gọi trực tiếp để xác định ranh giới. Không dùng lỗi encode như một tín hiệu “chờ mạng rồi thử lại”.

### 6.2. pump chỉ làm một lượng công việc nhỏ

Một lần bơm đi qua:

1. Hết hạn các mục cũ.
2. Trạng thái cổng và mục còn chờ.
3. Số byte quan sát được.
4. Mốc thấp nếu đang paused.
5. Tổng byte dự kiến của mục đầu.
6. Khoảng cách thời gian.
7. Một lời gọi cổng.
8. Xóa đúng mục vừa giao, tăng bộ đếm và đặt mốc tiếp theo.

Không có await, vòng chờ hoặc tự gọi lại. Không có callback hoàn tất của mạng. Mọi thay đổi trong một lần pump đồng bộ với fake này.

Thứ tự kiểm tra ảnh hưởng nhãn cuối. Ví dụ một mục vừa quá tuổi bị loại trước khi hàm nhìn thấy cổng CLOSED. inspect cho thấy expired và discarded là hai nguyên nhân khác nhau. Muốn cách thống kê khác phải đổi hợp đồng, không chỉ sửa câu thông báo.

### 6.3. “Đã bỏ” và “đã giao” cần bộ đếm riêng

- queued: số lần thêm topic mới vào hàng.
- replaced: số lần thay bản còn chờ cùng topic.
- refused: số đề nghị đúng hình dạng nhưng bị chính sách từ chối.
- expired: số mục bị loại do tuổi.
- handed: số lời gọi send trở lại không ném trong mô hình.
- discarded: số mục còn chờ bị bỏ khi chuyển sang terminal.
- offers: số đề nghị lõi đã xét, trước một số kiểm tra chi tiết.

queued không phải số mục hiện còn chờ. Nếu một topic được xếp, giao đi rồi được xếp ở revision mới, queued tăng hai lần. pending.length mới đếm mục hiện thuộc hàng ứng dụng.

Handed không phải delivered. Tên handed-to-port được cố ý giữ dài để ranh giới hiện rõ. Một giao diện sản phẩm có thể dùng câu ngắn hơn, nhưng không được bỏ điều kiện “cục bộ” nếu điều đó làm thay đổi nghĩa.

### 6.4. Tuổi thuộc về snapshot mới

Bơm liên tiếp tại cùng now không làm mục già đi trong mô hình. Chỉ nút Tiến thay now. Mục hết hạn tại đúng biên maxAge.

Khi thay dom/revision1 bằng dom/revision2 tại 1500, queuedAt của revision2 bằng 1500. Tại 2000, nó mới 500 ms tuổi, không phải 2000 ms. Revision2 là một ảnh chụp mới, không phải bản cũ vừa được giấu tuổi.

Ngược lại, gặp revision thấp hơn hoặc bằng bản còn chờ sẽ bị not-newer. Lõi chỉ so với pending cùng topic. Nó **không** giữ sổ revision đã giao, nên không tự ngăn mọi bản cũ do một producer khác đề nghị sau handoff. Tập mẫu đóng của bài có thứ tự rõ; một hệ thống mở cần hợp đồng version ở nơi tạo/nhận riêng.

### 6.5. inspect không cho sửa hàng nội bộ

inspect tạo array và object mới cho các mục; các giá trị của mục đều là primitive rồi được đóng băng. Caller không nhận Map hoặc hàm remove. Cổng giả cũng trả bản sao transcript.

Đây là cách tránh một trang thống kê vô tình sửa hàng gửi, không phải cơ chế phân quyền giữa các bên không tin cậy. Tất cả code bài vẫn chạy cùng trang.

View gán textContent, không ghép dữ liệu thành HTML. Nhãn, focus style và role status hỗ trợ thiết kế, nhưng nhìn code không chứng minh trải nghiệm bàn phím hay đọc màn hình. Muốn kết luận phần đó phải thử với công cụ thật.

### 6.6. Ngoại lệ gửi dừng, không tự đổi đường vận chuyển

send nằm trong một khối try nhỏ. Nếu ném, hàng bị dừng. Không có retry, cổng thay thế hoặc mở lại phiên ngầm.

Lõi chỉ tăng handed khi send trở lại bình thường. Trong fake, lỗi được gài trước khi cổng nhận text. Với cổng khác, chi tiết lỗi phải hiểu theo hợp đồng của cổng ấy; đừng gán mọi failure thành “người nhận chắc chắn chưa thấy gì”.

stop bỏ pending, không lấy lại byte đã rời hàng ứng dụng. Phòng thử giữ buffer giả sau close để người đọc thấy rõ hai thao tác khác nhau. Reset tạo thế giới mới, không hoàn tác một tác động ngoài trang.

### 6.7. Vì sao chưa thêm timer?

Một timer sẽ thêm câu hỏi: ai hủy khi trang mất hiệu lực; callback muộn lấy mốc nào; ai có quyền bơm; khi hàng rỗng lịch còn để làm gì; nơi nào khác đang gọi cổng?

Bài chọn manual stepping để kiểm tra chính sách trước. Nó tách tính đúng của quyết định khỏi tính đúng của lịch. Không có một tham số timer nào tự giải quyết quyền sở hữu.

Bản tích hợp thực cần một chủ sở hữu lịch, điểm dừng rõ, kiểm thử vòng đời và giới hạn dịch vụ. Nó không được cố tiếp tục khi phiên đóng hoặc bên nhận không cho phép.

## 7. Các hành trình thao tác và kết quả đối chiếu

Mỗi hành trình bắt đầu bằng Đặt lại thế giới, không cộng dồn kết quả.

### 7.1. Đầy topic nhưng thay cùng topic vẫn được

1. Chưa mở cổng, đề nghị mẫu 1, 2, 3.
2. Hàng có dom, events, forms; tổng 207 byte.
3. Đề nghị mẫu 4.
4. dom vẫn ở đầu, revision2/done, 65 byte; tổng còn 204.
5. Đề nghị mẫu 5, topic components.
6. queue-full, hàng vẫn 3 mục/204 byte; refused tăng 1.
7. Mở cổng rồi Bơm.

Bước 7 giao dom/revision2/done, buffer giả 65. Hàng còn events/forms tổng 139 byte. Không có dom/revision1 trong transcript: nó bị thay khi còn pending, không bị thu hồi sau gửi.

Nếu tổng còn 207 sau thay, kiểm tra phép trừ byte previous. Nếu có bốn mục, kiểm tra projectedCount trước khi sửa Map.

### 7.2. Cổng có chỗ nhưng vẫn phải chờ nhịp

1. Đặt lại, mở cổng.
2. Đề nghị mẫu 1, Bơm tại 0: handed, buffer 68.
3. Đề nghị mẫu 2, Bơm tại 0: rate-wait.
4. Bơm thêm: vẫn rate-wait.
5. Tiến tới 250, xả giả mặc định 32 rồi bơm.

Bước 5 làm buffer từ 68 xuống 36, rồi nhận thêm 71 thành 107. Mẫu 2 không được giao ở các lần Bơm lặp tại 0.

“Buffer có chỗ” và “tới lượt theo nhịp” là hai điều kiện độc lập. rate-wait không phải ngoại lệ, không cần catch để thử lại tự động.

### 7.3. Mốc cao/thấp có nhớ lịch sử

Tắt xả giả ngay sau mở cổng:

1. Đề nghị mẫu 1, Bơm tại 0: buffer 68.
2. Đề nghị mẫu 2, Tiến tới 250: buffer 139.
3. Đề nghị mẫu 3, Tiến tới 500: buffer 207.
4. Đề nghị mẫu 4, Tiến tới 750: high-water, vẫn 207.
5. Bật xả; Tiến tới 1000, 1250, 1500, 1750.
6. Buffer lần lượt 175, 143, 111, 79; vẫn paused.
7. Tiến tới 2000: xả còn 47, được tiếp tục; giao dom2 dài 65, thành 112.

dom2 được đề nghị tại 500, tới 2000 có tuổi 1500, chưa hết hạn. Nếu đợi quá xa trước khi bật xả, expiry có thể loại mục trước; đọc bộ đếm thay vì ép mọi lượt phải cho một nhãn.

Không bước nào vượt mốc 256 trong lịch này. Đó là bằng chứng chính sách với fake độc quyền, không là phép đo buffer native.

### 7.4. Hết hạn trước khi từng OPEN

1. Đặt lại, đề nghị mẫu 1.
2. Không mở cổng, Tiến tám bước tới 2000.
3. expired bằng 1, pending rỗng, handed bằng 0.
4. Mở cổng và Bơm tại 2000: idle.

Lần gọi cuối khi còn CONNECTING có thể báo not-open sau khi đã dọn expiry. Nhãn cuối không diễn tả mọi tác động; inspect còn thể hiện mục bị loại.

“Đợi mở rồi gửi hết” không phải lúc nào cũng hợp lý. Một trạng thái quá tuổi có thể nên được thay bằng ảnh chụp mới, theo hợp đồng riêng của producer.

### 7.5. Đóng không biến thành ACK

1. Đặt lại, mở cổng.
2. Đề nghị mẫu 1, Bơm: buffer 68.
3. Đề nghị mẫu 2, chưa tiến giờ.
4. Đóng cổng giả.

Sender dừng với connection-ended, discarded 1, pending rỗng; buffer vẫn 68. Transcript chỉ có mẫu 1. Cả transcript lẫn buffer không chứng minh người nhận đã thấy gì.

Đặt lại tạo transcript mới cho thế giới mới, không phải rollback dịch vụ.

### 7.6. Lỗi send không có phát lại ngầm

Đặt lại, mở cổng, đề nghị mẫu 1, gài lỗi rồi Bơm tại 0. Sender dừng với send-failed; discarded 1, handed 0, pending và buffer đều 0. Các nút gửi không còn khả dụng, reset vẫn dùng được.

Chỉ trong fake ta biết lỗi ném trước khi nhận text, vì failNextModel được định nghĩa như vậy. Không mở rộng kết luận sang tác động nghiệp vụ thật.

## 8. Kiểm thử theo bất biến

### 8.1. Hàm tự kiểm kiểm tra gì?

Nút Tự kiểm mô hình tạo thế giới độc lập, không đổi hàng đang hiển thị. runModelChecks trả passed: 35 nếu mọi điều kiện đạt.

Nó kiểm byte UTF-8; xếp trước OPEN nhưng không gửi; biên 249/250; thay cùng topic và sổ byte; hai giới hạn hàng; tổng dự kiến vượt cao; paused ở 79 và tiếp tục tại 64; expiry đúng tuổi; lỗi gửi terminal; không phát lại; close không reset biến buffer.

35 không phải điểm chứng nhận hoặc số trình duyệt đã thử. Nếu sửa chính sách, chạy lại các nhánh bị ảnh hưởng, không chỉ sửa con số kết quả.

### 8.2. Các kiểm tra ranh giới bổ sung

| Bất biến | Đầu vào nhỏ | Kết quả cần đối chiếu |
| --- | --- | --- |
| Đồng hồ không lùi | pump 500 rồi 250 | RangeError, không thêm handoff |
| Quan sát byte hợp lệ | Cổng trả âm hoặc NaN | invalid-buffer-observation |
| Giao có chủ sở hữu | Cổng đếm lời gọi | offer không gửi, mỗi pump tối đa một |
| Stop lặp an toàn | stop hai lần rồi pump | Không tăng discarded lần nữa |
| Tuổi của bản mới | Thay ở 1500, kiểm ở 2000 | Chưa hết tuổi |
| Cổng CLOSING | Một mục pending | Dừng, không giao |
| Snapshot độc lập | Đọc inspect nhiều lần | Không lộ Map nội bộ |
| Cả phiên hữu hạn | Dùng tập mẫu đã khai báo | Hàng, transcript, log không tăng vô hạn |

Không cần một dịch vụ thật hoặc dữ liệu lớn để chứng minh các bất biến này.

### 8.3. Ghi đúng loại bằng chứng

Báo cáo phù hợp:

“Với tập mẫu đóng và cổng giả, phép kiểm cho thấy tổng byte dự kiến được xét trước send, khoảng cách tối thiểu được tôn trọng và stop xóa pending. Chưa thử native WebSocket, đường truyền, bàn phím hoặc công nghệ hỗ trợ.”

Không viết “đã kiểm thử mạng nghẽn thành công” chỉ vì tắt drainOn. Nó sửa biến fake, không đo nguyên nhân hoặc stack mạng.

Nếu quan sát trình duyệt thật ở một công việc được phép khác, vẫn phải ghi môi trường, loại dữ liệu, nơi sở hữu gửi, thời điểm quan sát và dữ kiện thực nhận từ bên kia. Bài này không yêu cầu bước mạng đó và không chứa mã mở kết nối.

## Lỗi thường gặp và cách sửa

### Lấy hàng ứng dụng làm buffer WebSocket

Biểu hiện: báo 0 byte sau pump rồi khẳng định đã nhận. Nguyên nhân: queuedBytes chỉ đếm text chưa giao. Hướng sửa: hai nhãn tách biệt; không dùng chúng suy ra mọi lớp hệ thống.

### Dùng length để tính byte

Biểu hiện: tên tiếng Việt lệch ngân sách. Nguyên nhân: code unit khác UTF-8. Hướng sửa: serialize một lần, đo đúng text và giữ cùng text đến handoff.

### Chỉ kiểm tra B < H

Biểu hiện: dưới mốc trước gửi nhưng vượt ngay sau đó. Nguyên nhân: bỏ qua N của mục tới. Hướng sửa: kiểm B + N và chỉ một chủ sở hữu cổng.

### Tiếp tục ngay dưới mốc cao

Biểu hiện: paused bật/tắt liên tục. Nguyên nhân: không có vùng tiếp tục. Hướng sửa: nhớ paused, chờ mốc thấp, rồi vẫn xét tổng dự kiến.

### Chờ bằng vòng lặp đồng bộ

Biểu hiện: trang không phản hồi trong khi đợi buffer. Nguyên nhân: chặn JavaScript. Hướng sửa: pump kết thúc nhanh; lịch là trách nhiệm riêng có điểm dừng.

### Coalesce mọi thông điệp

Biểu hiện: chuỗi thao tác quan trọng chỉ còn mục cuối. Nguyên nhân: lẫn ảnh chụp thay thế được với nhật ký cần đủ. Hướng sửa: giới hạn chính sách này cho đúng loại trạng thái còn pending.

### Quên trừ byte bản bị thay

Biểu hiện: Map một dom nhưng số byte tăng theo mỗi revision. Nguyên nhân: chỉ cộng. Hướng sửa: projectedBytes trừ previous trước; kiểm thử 68 chuyển thành 65, không thành 133.

### Chuyển queue-full sang hàng phụ không giới hạn

Biểu hiện: hàng chính đúng giới hạn nhưng nơi khác vẫn tích dữ liệu. Nguyên nhân: không thống kê toàn bộ chính sách nhận. Hướng sửa: từ chối hoặc thay theo hợp đồng rõ; demo không có hàng ngầm.

### Gọi close rồi báo đã hủy phần đã giao

Biểu hiện: UI hứa “hoàn tác gửi”. Nguyên nhân: suy quyền sở hữu qua ranh giới. Hướng sửa: chỉ nói bỏ mục chưa giao; xác nhận nghiệp vụ là hợp đồng khác.

### Không thể hiện terminal trên UI

Biểu hiện: người dùng vẫn tạo mẫu sau khi đã dừng nhưng không biết nó đi đâu. Nguyên nhân: view không bám state. Hướng sửa: chặn trong lõi và cập nhật điều khiển, giữ reset riêng.

## Bài thực hành

Mỗi bài dùng HTML gốc hoặc thế giới hàm mới trong cùng script; không cộng dồn sửa đổi, không thêm cổng mạng. Hàm đáp án có tên nội bộ phải đặt trong cùng scope với createSender và createModelSocket.

### Bài 1. Lập bảng trước khi bấm

Chưa OPEN, đề nghị bốn mẫu đầu rồi mẫu 5. Ghi topic/revision, tổng byte, replaced và refused từng bước. Mở rồi Bơm một lần; ghi buffer, queuedBytes và giải thích vì sao không có dom1 trong transcript.

### Bài 2. Báo cáo đúng ranh giới

Viết makeLocalReport(sender, port) trả object mới với pendingCount, pendingBytes, localBufferedBytes, handedCount và meaning cố định “local-observation-only”. Không trả Map, không pump. Kiểm trước và sau handoff đầu tiên; không gọi field là confirmedCount.

### Bài 3. Đổi nhịp nhưng không đổi byte

Tạo gap: 500. Giao dom tại 0, đề nghị events cùng 0; pump ở 250, 499, 500. Ghi các nhãn và tổng handoff. Chạy cùng kiểm tra với cấu hình mặc định để chứng minh kỳ vọng 500 không luôn đúng.

### Bài 4. Tuổi khi thay snapshot

Hai thế giới OPEN độc lập đều đề nghị dom1 tại 0, thay dom2 tại 1500. A bơm tại 2000; B lần đầu bơm tại 3500. Viết kiểm handed, expired, queuedBytes và giải thích tuổi khóa khác tuổi snapshot.

### Bài 5. Hàng byte thấp và kết thúc phiên

Đặt maxQueueBytes: 128, giữ maxPending: 3. Đề nghị dom1 rồi events1 tại 0; thay dom bằng revision2. Mở và Bơm. Đề nghị events tại 250 nhưng đóng trước khi bơm lại.

Kiểm: byte có thể chặn trước số topic; thay không cộng dồn byte; chỉ dom2 được giao; events còn chờ bị bỏ; pump/stop lặp không phát lại hoặc tăng discarded lần nữa. Không kết luận về dịch vụ vì không có dịch vụ.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án năm bài thực hành</summary>

### Bài 1

Ba mẫu đầu là dom1/events1/forms1, 207 byte. Mẫu 4 thay dom1 thành dom2: 65 + 71 + 68 = 204; replaced 1. Mẫu 5 là topic thứ tư nên queue-full; refused 1 và tổng không đổi.

Sau mở/Bơm, buffer 65; hàng còn events/forms, 139 byte. dom1 bị thay trước handoff, không có thu hồi từ cổng.

### Bài 2

```javascript
function makeLocalReport(sender, port) {
  const snapshot = sender.inspect();
  return Object.freeze({
    pendingCount: snapshot.pending.length,
    pendingBytes: snapshot.queuedBytes,
    localBufferedBytes: port.bufferedAmount,
    handedCount: snapshot.stats.handed,
    meaning: "local-observation-only"
  });
}

function checkLocalReport() {
  const port = createModelSocket();
  const sender = createSender(port);
  sender.offer(SAMPLES[0], 0);
  const before = makeLocalReport(sender, port);
  if (before.pendingCount !== 1 || before.pendingBytes !== 68 ||
      before.localBufferedBytes !== 0 || before.handedCount !== 0) {
    throw new Error("Báo cáo trước giao không đúng");
  }
  port.openModel();
  sender.pump(0);
  const after = makeLocalReport(sender, port);
  if (after.pendingCount !== 0 || after.pendingBytes !== 0 ||
      after.localBufferedBytes !== 68 || after.handedCount !== 1 ||
      after.meaning !== "local-observation-only") {
    throw new Error("Báo cáo sau giao không đúng");
  }
  return { passed: 2 };
}
```

Báo cáo chỉ đọc snapshot/getter. Hai object cho thấy dữ liệu chuyển ranh giới, không thêm thông tin bên nhận.

### Bài 3

```javascript
function checkGap500(options = { gap: 500 }) {
  const port = createModelSocket();
  const sender = createSender(port, options);
  port.openModel();
  sender.offer(SAMPLES[0], 0);
  sender.pump(0);
  sender.offer(SAMPLES[1], 0);
  const kinds = [250, 499, 500].map(now => sender.pump(now).kind);
  const expected = ["rate-wait", "rate-wait", "handed-to-port"];
  if (JSON.stringify(kinds) !== JSON.stringify(expected)) {
    throw new Error("Không khớp hợp đồng gap 500");
  }
  if (sender.inspect().stats.handed !== 2) {
    throw new Error("Sai số lần giao");
  }
  return { passed: 2 };
}
```

checkGap500() PASS. checkGap500({}) phải thất bại với kỳ vọng này: gap mặc định đã cho giao tại 250. Đây là kiểm tra âm, không phải lỗi của mặc định.

### Bài 4

```javascript
function checkReplacementAge() {
  const make = () => {
    const port = createModelSocket();
    const sender = createSender(port);
    port.openModel();
    sender.offer(SAMPLES[0], 0);
    sender.offer(SAMPLES[3], 1500);
    return { port, sender };
  };
  const a = make();
  if (a.sender.pump(2000).kind !== "handed-to-port" ||
      a.sender.inspect().stats.expired !== 0 ||
      a.port.bufferedAmount !== 65) {
    throw new Error("Bản mới ở tuổi 500 phải còn hiệu lực");
  }
  const b = make();
  if (b.sender.pump(3500).kind !== "idle" ||
      b.sender.inspect().stats.expired !== 1 ||
      b.sender.inspect().queuedBytes !== 0 ||
      b.port.bufferedAmount !== 0) {
    throw new Error("Bản mới ở tuổi 2000 phải hết hạn");
  }
  return { passed: 2 };
}
```

A có bản mới tuổi 500, giao được, queuedBytes về 0. B có bản mới tuổi đúng 2000, expired 1, handed 0. Revision1 bị thay từ trước, không trở lại sau expiry.

### Bài 5

```javascript
function checkSmallQueueAndClose() {
  let passed = 0;
  const check = value => {
    if (!value) throw new Error("Sai hợp đồng hàng nhỏ");
    passed++;
  };
  const port = createModelSocket();
  const sender = createSender(port, { maxQueueBytes: 128 });
  check(sender.offer(SAMPLES[0], 0).kind === "queued");
  check(sender.offer(SAMPLES[1], 0).kind === "queue-full");
  check(sender.offer(SAMPLES[3], 0).kind === "replaced");
  check(sender.inspect().queuedBytes === 65);
  port.openModel();
  check(sender.pump(0).kind === "handed-to-port");
  sender.offer(SAMPLES[1], 250);
  port.closeModel();
  check(sender.pump(250).reason === "connection-ended");
  const snapshot = sender.inspect();
  check(snapshot.pending.length === 0 && snapshot.stats.discarded === 1);
  sender.pump(500);
  sender.stop("again");
  check(sender.inspect().stats.discarded === 1);
  const texts = port.inspectModel().handed;
  check(texts.length === 1 && JSON.parse(texts[0]).revision === 2);
  check(port.bufferedAmount === 65);
  return { passed };
}
```

Kết quả passed: 10. Buffer 65 sau close không có nghĩa “65 byte chắc chắn chưa tới bên kia”, vì thế giới này không định nghĩa bên kia.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bufferedAmount bằng 0 không thay thế được xác nhận nghiệp vụ, ngay cả khi vừa gọi send mà không có ngoại lệ?
2. Vì sao cùng B = 79 có thể dẫn đến hai quyết định khác nhau khi paused khác nhau?
3. Nếu đồng hồ nhảy xa hơn tám khoảng gap, vì sao một lần pump vẫn không giao tám mục?
4. Một revision cũ được đề nghị sau khi topic trước đã rời pending có chắc bị not-newer từ chối không? Cơ chế nào còn thiếu?
5. Nếu chỉ thay maxPending mà không xem maxQueueBytes và maxMessageBytes, cấu hình có giải quyết đầy đủ quyền nhận dữ liệu không?
6. Một getter của adapter thử nghiệm ném ngoại lệ và một getter trả NaN có cùng đường xử lý trong createSender không? Trang mẫu bảo vệ phía UI bằng cách nào?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Getter và việc send trở lại chỉ cung cấp dữ kiện cục bộ của API; chúng không chứa quyết định bên nhận. Muốn khẳng định đã xử lý phải có giao thức xác nhận riêng, không đổi tên handed thành confirmed.
2. Khi chưa paused, bộ điều phối còn xét tổng B + N. Khi đã paused, B = 79 vẫn lớn hơn L = 64 nên phải tiếp tục chờ, dù tổng dự kiến của một mục nhỏ có thể chưa vượt H; đó là vùng hysteresis có nhớ lịch sử.
3. gap là điều kiện tối thiểu cho lần giao kế tiếp, không phải tín dụng được tích lũy. Hàm không lặp bù; mỗi lời gọi chỉ có một nhánh send và đặt nextAllowedAt từ now mới.
4. Không. Lõi chỉ đối chiếu previous trong Map pending; sau handoff khóa đó đã bị xóa. Hệ thống mở cần hợp đồng revision ở producer/consumer hoặc sổ đã giao được thiết kế riêng; tập mẫu đóng không chứng minh bài toán ấy đã giải.
5. Không. Số mục, byte toàn hàng và cỡ một mục kiểm soát ba ranh giới khác nhau. Cấu hình còn phải giữ bất biến maxMessageBytes không lớn hơn high − low; nới một giới hạn không hứa mọi mẫu đều được nhận.
6. NaN đi vào nhánh invalid-buffer-observation và stop của lõi. Getter ném sẽ thoát ra caller vì phép đọc đứng ngoài try của send; act của trang mẫu bắt rồi dừng bằng unexpected-local-error. Kiểm thử adapter và UI guard phải nêu đúng hai đường này.

</details>

## Checklist trước khi xuất bản

- [ ] Tên hiển thị tách pendingAppBytes, localBufferedBytes và handed, không gắn nhãn ACK.
- [ ] Chuỗi JSON được tạo và đo UTF-8 một lần; đúng text đó được giao, không tính bằng string.length.
- [ ] Chỉ createSender sở hữu lời gọi cổng; offer không gửi và mỗi pump tối đa một handoff.
- [ ] Kiểm tổng dự kiến B + N trước send; lịch 207 + 65 bị chặn trước khi vượt 256.
- [ ] Paused vẫn chờ ở 79 và chỉ thử tiếp tại hoặc dưới mốc thấp; sau đó vẫn xét tổng dự kiến.
- [ ] Gap chặn ở 249 và cho thử tại 250; không có vòng lặp giao bù sau giờ nhảy.
- [ ] Giới hạn đồng thời số topic, tổng byte, cỡ một mục, số đề nghị và số handoff.
- [ ] Chỉ coalesce snapshot cùng topic còn pending; trừ byte bản cũ và thay queuedAt bằng giờ bản mới.
- [ ] Kiểm expiry ở đúng biên tuổi và phân biệt expired với discarded khi terminal.
- [ ] Stop/close/lỗi send bỏ pending đúng một lần, không tự nối lại hoặc phát lại phần đã bỏ.
- [ ] Các lời giải được kiểm trên thế giới mới; báo cáo chỉ đọc không lộ Map hay sửa hàng.
- [ ] Giữ fixture offline, báo rõ phần native WebSocket/browser/keyboard/AT và bộ nhớ chưa thử.

## 9. Giới hạn bằng chứng và điều cần giữ

Có thể kiểm cú pháp, TextEncoder và logic bằng Node; có thể kiểm view bằng DOM shim có kiểm soát. Những phép thử ấy không là bằng chứng về native WebSocket, đường mạng, bộ nhớ thực, bàn phím hay công nghệ hỗ trợ.

Các mốc 256/64 byte, 250 ms và 2000 ms chỉ phục vụ tập dữ kiện học tập. Chọn giới hạn thật cần hợp đồng dữ liệu, giới hạn dịch vụ, thiết kế giao diện và bằng chứng môi trường. Không sao chép tham số làm cấu hình sản xuất chỉ vì demo qua kiểm tra.

Điểm cần giữ là ranh giới:

- Byte cục bộ không thay ACK nghiệp vụ.
- Giới hạn cả hàng ứng dụng lẫn phần giao vào cổng.
- Đo đúng text, xét tổng dự kiến.
- Chỉ thay thế loại trạng thái được phép.
- Tách nhịp, áp lực, hết tuổi và terminal.
- Khi dừng, nói đúng phần đã bỏ, không hứa thu hồi phần đã giao.

Bộ điều phối tốt không phải bộ luôn tìm cách gửi tiếp. Nó biết dữ liệu nào còn giá trị, lúc nào cần chờ, từ chối hoặc dừng.

## Tài liệu tham khảo

Các nguồn quy định API hoặc thuật toán nền. Giới hạn byte, bộ mẫu và quyết định coalesce của bài là thiết kế cục bộ, không phải cấu hình chuẩn cho mọi ứng dụng.

- [WHATWG WebSockets — bufferedAmount](https://websockets.spec.whatwg.org/#dom-websocket-bufferedamount): tra phạm vi số byte được quan sát và quan hệ với event loop, không coi đó là ACK.
- [WHATWG WebSockets — send](https://websockets.spec.whatwg.org/#dom-websocket-send): tra điều kiện trạng thái, kiểu dữ liệu và cách tính byte khi gọi API.
- [WHATWG Encoding — TextEncoder](https://encoding.spec.whatwg.org/#interface-textencoder): tra mã hóa chuỗi sang byte UTF-8 để đo đúng biểu diễn.
- [ECMAScript — Map.prototype.set](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map.prototype.set): tra thay giá trị khóa đã có so với thêm entry mới, phục vụ giải thích thứ tự topic.
- [MDN — WebSocket.bufferedAmount](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/bufferedAmount): đối chiếu mô tả API và lưu ý giá trị khi đóng kết nối.
