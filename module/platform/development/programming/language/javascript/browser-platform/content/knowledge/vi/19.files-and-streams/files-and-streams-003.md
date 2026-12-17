# Đọc văn bản, dữ liệu nhị phân và sử dụng FileReader khi cần

> **Trọng tâm bài học:** Chọn đường đọc theo giá trị cần nhận: chuỗi UTF-8, byte nguyên vẹn hoặc kết quả sự kiện của FileReader. **Nguyên tắc cốt lõi:** Đọc xong không đồng nghĩa giải mã đúng hay còn quyền công bố; hãy kiểm tra ngân sách byte trước đọc, quyết định hợp đồng bảng mã và chỉ cho lượt hiện tại cập nhật giao diện.

## Mục tiêu học tập

- Chọn giữa đọc chuỗi, đọc `ArrayBuffer` và dùng `FileReader` theo yêu cầu cụ thể.
- Giải thích vì sao số byte, số code unit và số điểm mã không phải một đại lượng.
- Giữ nguyên byte cho tới khi có hợp đồng bảng mã và định dạng.
- Bọc một lượt `FileReader` thành Promise, với các đường `load`, `error`, `abort` và dọn listener.
- Ngăn một kết quả đã cũ hoặc đã bị hủy ghi đè lựa chọn hiện tại.
- Báo cáo đúng phần đã kiểm tra bằng API gốc của Node, phần mô phỏng và phần chưa thử trong trình duyệt.

## 1. Bắt đầu từ giá trị ứng dụng cần dùng

Một phòng học JavaScript có thể cho người học xem trước ghi chú cục bộ trước khi nhập vào trình soạn thảo. Yêu cầu đầu tiên nghe đơn giản: “đọc tệp”. Nhưng ba màn hình sau không cần cùng một giá trị:

- Khung ghi chú cần một chuỗi đã giải mã đúng bảng mã.
- Bảng kiểm tra byte cần các số từ 0 tới 255, không cần đoán đó là chữ.
- Giao diện cho phép dừng một lượt đọc cần biết công việc nào đang được đọc và kết quả nào còn quyền xuất hiện.

Chọn API theo ba nhu cầu ấy, thay vì chọn `FileReader` chỉ vì đối tượng đầu vào có tên `File`. Bài này đi từ một `Blob` nhỏ đến văn bản, từ byte đến cách diễn giải, rồi tổ chức đường đọc sự kiện của `FileReader` mà không làm lẫn thành công, lỗi và hủy.

### Kiến thức cần có

Bạn cần biết `Promise`, `async`/`await`, `try`/`catch`/`finally`, `addEventListener`, `AbortController` và cách gán `textContent`.

Toàn bộ phòng thử dùng dữ liệu nhúng hoặc một tệp rất nhỏ do người học chủ động chọn. Không gửi tệp đi, không ghi vào đĩa, không mở đường dẫn hệ thống, không tải thư viện và không dùng dịch vụ ngoài.

## 2. Một tập byte có nhiều cách đọc, không có một cách hiểu mặc định cho mọi tệp

### 2.1. Tách đầu vào, phép đọc và kết quả

Trong phạm vi bài, `File` được dùng ở nơi nhận `Blob`; tên tệp chỉ là metadata để người học nhận ra lựa chọn. Việc có tên `.txt` không chứng minh nội dung đã đúng UTF-8 hay đúng cấu trúc ghi chú. `Blob` giữ dữ liệu byte; ứng dụng quyết định cách biến dữ liệu đó thành giá trị hữu ích. [W3C File API, Blob và File](https://w3c.github.io/FileAPI/#blob-section)

Bảng sau là **quyết định thiết kế của phòng thử**, không phải quy tắc buộc mọi ứng dụng phải dùng cùng một API:

| Nhu cầu của phòng thử | Đường đọc | Giá trị nhận được | Điều còn phải kiểm tra |
| --- | --- | --- | --- |
| Xem ghi chú UTF-8 nhỏ, chấp nhận ký tự thay thế | `blob.text()` | `Promise<string>` | Có đúng ngữ nghĩa ghi chú không |
| Đối chiếu byte chính xác | `blob.arrayBuffer()` | `Promise<ArrayBuffer>` | Định dạng, vị trí trường, thứ tự byte nếu cần |
| Chỉ chấp nhận văn bản UTF-8 hợp lệ | `arrayBuffer()` rồi `TextDecoder` có `fatal: true` | Chuỗi hoặc lỗi giải mã | Cấu trúc nghiệp vụ sau khi giải mã |
| Cần đường sự kiện, tiến độ và lệnh dừng thao tác đọc | `FileReader` mới cho mỗi lượt | Kết quả qua sự kiện | Cả kết quả đọc và quyền công bố của lượt |
| Đọc văn bản cũ đã biết bảng mã | `FileReader.readAsText(blob, label)` | Chuỗi | Label có đúng hợp đồng nguồn không |

### Sơ đồ quyết định một lượt đọc

```mermaid
flowchart TD
  A["Chọn một File hoặc Blob nhỏ"] --> B{"Không quá 512 byte?"}
  B -->|Không| C["Từ chối trước đọc"]
  B -->|Có| D{"Giá trị và vòng đời cần dùng?"}
  D -->|Chuỗi UTF-8| E["Blob.text"]
  D -->|Byte nguyên vẹn| F["Blob.arrayBuffer"]
  D -->|UTF-8 nghiêm ngặt| G["ArrayBuffer rồi TextDecoder fatal"]
  D -->|Sự kiện và dừng reader| H["Tạo FileReader riêng cho lượt"]
  H --> I["Progress chỉ cập nhật dữ kiện đọc"]
  I --> H
  H -->|Load| J["Kiểm tra kiểu reader.result"]
  H -->|Error hoặc abort| K["Dọn listener và kết thúc lỗi"]
  E --> L["Tạo kết quả text hoặc hex"]
  F --> L
  G --> M{"Giải mã hợp lệ?"}
  M -->|Có| L
  M -->|Không| K
  J -->|Đúng kiểu| L
  J -->|Sai kiểu| K
  L --> N{"Lượt còn quyền công bố?"}
  N -->|Có| O["Gán preview bằng textContent"]
  N -->|Không| P["Bỏ kết quả cũ"]
  K --> Q{"Lượt còn là owner?"}
  Q -->|Có| R["Preview rỗng và thông báo lỗi"]
  Q -->|Không| P
  S["Đổi nguồn, mode hoặc bấm Dừng"] --> T["Thu hồi owner trước khi abort"]
  T --> P
  T -->|Nếu reader đang đọc| K
```

Các nhánh hội tụ ở kiểm tra quyền công bố, không hội tụ ở phép suy luận “Promise đã xong nên cập nhật UI”. Nhánh Blob có thể vẫn hoàn tất nền sau khi owner bị thu hồi; nhánh reader còn có adapter nối signal tới lệnh abort.

`Blob.text()` luôn diễn giải theo UTF-8 và trả Promise; nó không chọn bảng mã chỉ vì `type` chứa một nhãn khác. Đây là điểm khác đáng chú ý so với đường `FileReader.readAsText()`. [MDN: Blob.text](https://developer.mozilla.org/en-US/docs/Web/API/Blob/text)

### 2.2. Byte không phải chữ

Đoạn nhỏ sau không đọc bất kỳ tệp nào trên máy. Nó tạo dữ liệu trong bộ nhớ:

```javascript
async function compareRepresentations() {
  const source = new Blob(["Aé🙂"], { type: "text/plain" });
  const text = await source.text();
  const bytes = new Uint8Array(await source.arrayBuffer());
  return {
    bytes: source.size,
    codeUnits: text.length,
    codePoints: Array.from(text).length,
    hex: Array.from(bytes, value => value.toString(16).padStart(2, "0")).join(" ")
  };
}
// Kết quả: bytes 7; codeUnits 4; codePoints 3;
// hex: 41 c3 a9 f0 9f 99 82
```

Ở đây `size` là ngân sách đầu vào theo byte. Giới hạn hiển thị 120 điểm mã trong bài là một quyết định khác, chỉ giới hạn phần chuỗi xuất ra DOM. Nó không làm lượt đọc ban đầu chỉ tiêu thụ 120 ký tự và cũng không phải phép đếm cụm ký tự mà người dùng cảm nhận.

Không dùng `String.fromCharCode(...bytes)` để giải mã UTF-8. Cách đó coi từng số là một code unit riêng, trong khi nhiều byte có thể cùng biểu diễn một điểm mã. Khi phải giữ byte, hãy giữ `Uint8Array`; khi phải giải mã, hãy gọi bộ giải mã với một hợp đồng rõ.

### 2.3. Kết quả đọc toàn bộ không phải xử lý theo luồng

Cả các đường đọc toàn bộ trong demo đều đưa một giá trị đầy đủ về cho ứng dụng. Đổi từ chuỗi sang `ArrayBuffer` không tự biến ứng dụng thành bộ đọc theo luồng. Với một tệp lớn, chỉ cắt phần hiển thị sau khi đọc xong không tránh được chi phí đọc và cấp phát trước đó.

Bài cố ý nhận tối đa **512 byte mỗi lượt**. Con số nhỏ để người học kiểm đếm được và chạy mọi tình huống bằng dữ liệu nhúng. Nó không phải ngưỡng khuyến nghị cho sản phẩm. Một sản phẩm phải đặt ngân sách theo dữ liệu và thiết bị của mình; nếu cần xử lý theo luồng, thiết kế riêng cách tách chunk, giải mã liên tục, hủy reader và giới hạn bộ đệm, không sửa một hằng số rồi gọi demo này là bộ nhập tệp lớn.

## 3. Giải mã là một hợp đồng độc lập với việc đọc thành công

### 3.1. Hai đường xem văn bản có chủ đích khác nhau

Phòng thử có mẫu `cafe.txt` gồm năm byte `43 61 66 e9 0a`. Theo hợp đồng mẫu, đó là chuỗi `Café` và dấu xuống dòng trong Windows-1252. Ba quyết định cho kết quả khác nhau:

- Đọc bằng `Blob.text()` giả định UTF-8: byte `e9` đơn lẻ không tạo chữ `é` mong đợi; đường giải mã thay thế có thể hiện `\uFFFD`.
- Đọc các byte rồi giải mã UTF-8 nghiêm ngặt: bộ giải mã từ chối, không tạo bản xem trước thành công.
- Dùng `FileReader` đọc text với nhãn `windows-1252`: đó là nhãn đã biết từ hợp đồng mẫu, không phải bảng mã được đoán từ tên tệp.

Trong phần mô tả của bài, `\uFFFD` là ký hiệu cho điểm mã U+FFFD; preview thật hiện ký tự thay thế, không phải sáu ký tự của ký hiệu này. Ký hiệu giúp phân biệt rõ dữ liệu được decoder thay thế với văn bản mô tả kết quả.

`TextDecoder` mặc định cho phép thay thế lỗi; với `fatal: true`, lỗi giải mã làm `decode()` ném `TypeError`. Nhãn bảng mã không được hỗ trợ có thể làm constructor ném `RangeError`. Demo chỉ cho chọn hai nhãn cố định, không thử tuần tự nhiều bảng mã rồi lấy kết quả trông “đẹp” nhất. [WHATWG Encoding, TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder)

```javascript
function decodeKnownText(buffer, label = "utf-8") {
  if (!(buffer instanceof ArrayBuffer)) throw new TypeError("Cần ArrayBuffer");
  if (!["utf-8", "windows-1252"].includes(label)) {
    throw new RangeError("Nhãn nằm ngoài hợp đồng bài học");
  }
  return new TextDecoder(label, { fatal: true }).decode(buffer);
}
```

Một chuỗi đã giải mã vẫn có thể không phải JSON hoặc không đúng mô hình ghi chú. Nếu lớp sau yêu cầu JSON, hãy đặt ranh giới parse và schema riêng. Bài chỉ xem text hoặc byte, không giả vờ đã xác thực nội dung nghiệp vụ khi một hàm đọc đã fulfilled.

### 3.2. BOM và tính trung thực của bản xem trước

Mẫu `bom.txt` có ba byte mở đầu UTF-8 `ef bb bf`, sau đó là `DOM`. Phòng thử cho phép xem cả hai bề mặt:

- Chế độ hex vẫn hiện đúng byte nguồn, bao gồm ba byte mở đầu.
- Chế độ text dùng chính sách BOM của đường giải mã đang chọn, không hứa chuỗi nhìn thấy phải có độ dài bằng số byte.

Không tự `trim()` toàn văn chỉ để kết quả trông gọn. Với ghi chú, dấu xuống dòng hoặc khoảng trắng đầu/cuối có thể là dữ liệu. Phần preview dưới đây được đặt trong `<pre>` và dùng `textContent`. Nó thêm nhãn “rỗng” ở ngoài dữ liệu nếu cần, thay vì thay chuỗi rỗng bằng một chuỗi giả rồi gọi đó là nội dung tệp.

### 3.3. Byte view không tự biết định dạng

Năm byte của mẫu `bytes.bin` có thể được trình bày bằng hex mà không cần xác nhận chúng là ảnh, âm thanh hay số thực. Đổi thành `Uint8Array` chỉ tạo cách truy cập byte; nó không suy ra các trường hay endianness.

Nếu một định dạng nhỏ quy định hai byte đầu là số nguyên không dấu theo little-endian, có thể dùng `DataView.getUint16(0, true)` sau khi kiểm tra đủ byte. Nhưng đừng gọi phương thức đó chỉ vì đã có `ArrayBuffer`. Phòng thử chủ động dừng ở hex, không đặt một ý nghĩa nghiệp vụ tùy tiện lên `00 10 7f 80 ff`.

## 4. Dùng FileReader khi đường sự kiện thực sự có ích

### 4.1. Khi nào lựa chọn này hợp lý?

Một adapter cũ đã dùng `FileReader`, một màn hình cần tiến độ đọc cục bộ, hoặc nhu cầu hủy thao tác đọc đang diễn ra có thể làm đường này hữu ích. `readAsText(blob, encoding)` đọc text theo tham số bảng mã; `readAsArrayBuffer(blob)` phục vụ đường byte. Không cần chuyển byte thành “binary string” rồi lại chuyển về mảng số. [MDN: FileReader.readAsText](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/readAsText)

Ba `readyState` cần phân biệt là `EMPTY`, `LOADING`, `DONE`. `DONE` không tự có nghĩa thành công: hãy xử lý `load`, `error` và `abort` riêng. Không gọi lượt đọc khác trên cùng reader khi đang `LOADING`; demo tránh vấn đề này bằng một reader mới cho mỗi thao tác. [W3C File API, FileReader](https://w3c.github.io/FileAPI/#APIASynch)

Đặc biệt, không resolve Promise ngay sau khi gọi `readAsText()`. Giá trị trả về của lời gọi bắt đầu không phải chuỗi tệp; chỉ handler thành công mới nhận và kiểm tra `reader.result`.

### 4.2. Tiến độ là dữ kiện của đọc, không phải dữ kiện nhập thành công

Handler `progress` của demo chỉ xuất số byte đọc được mà sự kiện cung cấp. Khi `lengthComputable` là false, nó không tính phần trăm từ một tổng tự đoán. Với mẫu rất nhỏ, có thể không quan sát được một chuỗi tiến độ trung gian hữu ích. Sự kiện này không biểu diễn tải tệp lên, không chứng minh đã parse xong và không phải số ký tự đã dựng trong DOM. [MDN: FileReader progress](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/progress_event)

Không gọi logic nhập tệp từ handler tiến độ. Thiết kế bài chỉ công bố **một** kết quả sau khi adapter đã nhận thành công và controller vẫn còn sở hữu lượt đó. Nhờ vậy, các nhãn “đang đọc”, “đã đọc x byte” và “đã có bản xem trước” không bị dùng thay nhau.

### 4.3. Hủy thao tác và thu hồi quyền công bố là hai việc

`FileReader.abort()` dùng để dừng một thao tác reader; trường hợp đang đọc có đường sự kiện hủy. Nhưng gọi `AbortController.abort()` không tự nối với một `FileReader` bất kỳ. Adapter phải nghe signal và chủ động gọi phương thức dừng của reader. [MDN: FileReader.abort](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/abort)

Đối với `Blob.text()` và `Blob.arrayBuffer()` trong bài, không có tham số signal để dừng trực tiếp phép đọc đã bắt đầu. Controller vẫn có thể đánh dấu lượt cũ không được công bố, chờ nó kết thúc rồi bỏ kết quả. Đừng mô tả nhánh đó là đã ngắt đọc byte ở tầng nền.

Wrapper phía dưới dọn listener khi Promise đã ngã ngũ, không phụ thuộc handler `loadend` để xác định thành công. Nó cũng không bắt đầu một lượt mới trong handler kết thúc của reader cũ. Chính sách một-reader-một-lượt làm ranh giới dọn dẹp dễ kiểm tra hơn; không cần biến một đối tượng reader thành bộ điều phối cả giao diện.

## 5. Ví dụ hoàn chỉnh: một nguồn nhỏ, năm đường đọc, không gửi dữ liệu

### 5.1. Hợp đồng đầu vào và đầu ra

Tạo một tệp HTML mới của riêng bạn, chép trọn khối ở mục sau rồi mở trong trình duyệt có `Blob`, `File`, `TextEncoder`, `TextDecoder`, `AbortController` và `FileReader`. Không cần máy chủ hay package.

Trang có hai cách chọn nguồn:

1. Chọn một mẫu cố định rồi bấm **Dùng mẫu**. Dữ liệu được tạo trong bộ nhớ.
2. Chủ động chọn đúng một tệp không quá 512 byte bằng input. Trang chỉ giữ đối tượng đã chọn để xem; không gửi hay lưu lại. Nên dùng tệp ghi chú giả do bạn tự tạo, không dùng dữ liệu cá nhân.

Mọi thay đổi nguồn, chế độ hoặc bảng mã đều thu hồi lượt đang chạy và xóa preview cũ. Bạn phải bấm **Đọc** để bắt đầu lượt mới. Chọn lại một mẫu hoặc một tệp không tự thực hiện việc đọc.

| Mã mẫu | Dữ liệu cố định | Kết quả đáng đối chiếu |
| --- | --- | --- |
| `utf8` | `Học DOM\nBài 1: sự kiện.\n` | Các đường UTF-8 cùng nội dung |
| `legacy` | `43 61 66 e9 0a` | Reader text Windows-1252 cho `Café\n`; strict UTF-8 từ chối |
| `bytes` | `00 10 7f 80 ff` | Hai đường byte cùng hex |
| `empty` | 0 byte | Thành công rỗng, không phải lỗi |
| `bom` | BOM UTF-8 rồi `DOM` | Hex có BOM, text theo chính sách bộ giải mã |
| `edge` | 512 chữ ASCII `A` | Được nhận; preview cắt có nhãn |
| `over` | 513 chữ ASCII `A` | Bị chặn trước khi đọc |

Có năm chế độ: Blob text, Blob bytes, UTF-8 nghiêm ngặt, FileReader text và FileReader bytes. Nhãn bảng mã chỉ dùng ở chế độ FileReader text; nó không đổi cách hoạt động của `Blob.text()`.

Một hành trình đầu-cuối cụ thể là chọn mẫu `legacy`, dùng chế độ byte để thấy `43 61 66 e9 0a`, rồi đổi sang UTF-8 nghiêm ngặt và bấm Đọc: preview phải rỗng, trạng thái báo `DECODE`. Đổi sang FileReader text với nhãn Windows-1252 rồi Đọc lại sẽ tạo `Café` và xuống dòng nếu reader gốc hoạt động đúng. Như vậy cùng đầu vào đi qua bước chọn, kiểm tra kích thước, đọc, diễn giải, kiểm tra owner và công bố một đầu ra có ý nghĩa; không có thao tác gửi dữ liệu. Mẫu `over` là nhánh ngoại lệ độc lập: bị từ chối trước cả khi tạo reader.

### 5.2. Mã HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
<title>Phòng đọc text và byte ngoại tuyến</title>
<style>
  body { font: 1rem/1.6 system-ui, sans-serif; max-width: 68rem; margin: 2rem auto; padding: 0 1rem; }
  fieldset { margin-block: 1rem; }
  label { display: block; margin-block: .6rem; }
  button, select, input { font: inherit; max-width: 100%; }
  button { margin: .3rem .3rem .3rem 0; }
  :focus-visible { outline: 3px solid #134e9b; outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid #777; padding: 1rem; min-height: 3rem; }
  .hint { color: #343434; }
</style>
</head>
<body>
<h1>Đọc tệp nhỏ tại chỗ</h1>
<p>Chỉ dữ liệu nhúng hoặc tệp bạn chủ động chọn, tối đa 512 byte. Không gửi dữ liệu đi.</p>
<fieldset id="controls">
  <legend>Nguồn và phép đọc</legend>
  <label for="fixture">Mẫu trong bộ nhớ</label>
  <select id="fixture">
    <option value="utf8">Ghi chú UTF-8</option>
    <option value="legacy">Café theo Windows-1252</option>
    <option value="bytes">Năm byte</option>
    <option value="empty">Rỗng</option>
    <option value="bom">BOM UTF-8 + DOM</option>
    <option value="edge">Đúng 512 byte</option>
    <option value="over">Vượt một byte</option>
  </select>
  <button id="use" type="button">Dùng mẫu</button>
  <label for="local">Hoặc chọn một tệp ghi chú giả, tối đa 512 byte</label>
  <input id="local" type="file">
  <label for="mode">Cách đọc</label>
  <select id="mode">
    <option value="blob-text">Blob.text: UTF-8 thay thế</option>
    <option value="blob-bytes">Blob.arrayBuffer: hex</option>
    <option value="strict-text">Byte → UTF-8 nghiêm ngặt</option>
    <option value="reader-text">FileReader: text</option>
    <option value="reader-bytes">FileReader: ArrayBuffer</option>
  </select>
  <label for="encoding">Bảng mã, chỉ dùng cho FileReader text</label>
  <select id="encoding">
    <option value="utf-8">UTF-8</option>
    <option value="windows-1252">Windows-1252</option>
  </select>
  <div>
    <button id="read" type="button">Đọc</button>
    <button id="stop" type="button" disabled>Dừng lượt đọc</button>
    <button id="clear" type="button">Xóa lựa chọn</button>
    <button id="test" type="button">Tự kiểm logic</button>
  </div>
</fieldset>
<p id="meta" class="hint"></p>
<p id="status" role="status" aria-atomic="true">Chưa đọc.</p>
<p id="progress" class="hint"></p>
<h2>Kết quả</h2>
<pre id="output" tabindex="0" aria-label="Bản xem trước"></pre>
<h2>Tự kiểm</h2>
<pre id="test-result" tabindex="0" aria-label="Kết quả tự kiểm"></pre>
<script>
"use strict";
const MAX_BYTES = 512;
const MAX_POINTS = 120;
const MAX_HEX = 32;
const MODES = Object.freeze([
  "blob-text", "blob-bytes", "strict-text", "reader-text", "reader-bytes"
]);
const LABELS = Object.freeze(["utf-8", "windows-1252"]);
const NOTE = "Học DOM\nBài 1: sự kiện.\n";
class ReadFault extends Error {
  constructor(code) { super(code); this.name = "ReadFault"; this.code = code; }
}
function requireBlob(blob) {
  if (!(blob instanceof Blob)) throw new ReadFault("INPUT");
  if (blob.size > MAX_BYTES) throw new ReadFault("SIZE");
  return blob;
}
function checkpoint(signal) {
  if (signal && signal.aborted) throw new ReadFault("CANCELLED");
}
function fixtureFile(id) {
  const options = { type: "text/plain", lastModified: 0 };
  switch (id) {
    case "utf8": return new File([NOTE], "ghi-chu.txt", options);
    case "legacy": return new File([
      new Uint8Array([0x43, 0x61, 0x66, 0xe9, 0x0a])
    ], "cafe.txt", options);
    case "bytes": return new File([
      new Uint8Array([0, 16, 127, 128, 255])
    ], "bytes.bin", { type: "application/octet-stream", lastModified: 0 });
    case "empty": return new File([], "rong.txt", options);
    case "bom": return new File([
      new Uint8Array([0xef, 0xbb, 0xbf]), "DOM"
    ], "bom.txt", options);
    case "edge": return new File(["A".repeat(MAX_BYTES)], "can.txt", options);
    case "over": return new File(["A".repeat(MAX_BYTES + 1)], "qua-can.txt", options);
    default: throw new ReadFault("FIXTURE");
  }
}
function showText(text) {
  if (typeof text !== "string") throw new ReadFault("RESULT");
  const points = Array.from(text);
  return Object.freeze({
    kind: "text", codeUnits: text.length, codePoints: points.length,
    empty: text.length === 0, truncated: points.length > MAX_POINTS,
    preview: points.slice(0, MAX_POINTS).join("")
  });
}
function showBytes(buffer) {
  if (!(buffer instanceof ArrayBuffer)) throw new ReadFault("RESULT");
  const bytes = new Uint8Array(buffer);
  return Object.freeze({
    kind: "bytes", byteLength: bytes.byteLength, empty: bytes.length === 0,
    truncated: bytes.length > MAX_HEX,
    preview: Array.from(bytes.subarray(0, MAX_HEX),
      byte => byte.toString(16).padStart(2, "0")).join(" ")
  });
}
function decodeStrict(buffer) {
  try { return new TextDecoder("utf-8", { fatal: true }).decode(buffer); }
  catch { throw new ReadFault("DECODE"); }
}
function readWithFileReader(blob, kind, options = {}) {
  const {
    signal, encoding = "utf-8", onProgress = () => {},
    createReader = () => new FileReader()
  } = options;
  return new Promise((resolve, reject) => {
    let reader;
    let settled = false;
    const handlers = {};
    function cleanup() {
      if (reader) {
        for (const [type, handler] of Object.entries(handlers)) {
          reader.removeEventListener(type, handler);
        }
      }
      if (signal) signal.removeEventListener("abort", onSignalAbort);
    }
    function finish(ok, value) {
      if (settled) return;
      settled = true;
      cleanup();
      if (ok) resolve(value); else reject(value);
    }
    function abortReader() {
      if (reader && reader.readyState === 1) {
        try { reader.abort(); } catch { /* Kết quả wrapper đã ngã ngũ. */ }
      }
    }
    function onSignalAbort() {
      finish(false, new ReadFault("CANCELLED"));
      abortReader();
    }
    try {
      requireBlob(blob);
      if (!["text", "bytes"].includes(kind) || !LABELS.includes(encoding)) {
        throw new ReadFault("CONFIG");
      }
      checkpoint(signal);
      reader = createReader();
      handlers.load = () => {
        const result = reader.result;
        const valid = kind === "text"
          ? typeof result === "string" : result instanceof ArrayBuffer;
        finish(valid, valid ? result : new ReadFault("RESULT"));
      };
      handlers.error = () => finish(false, new ReadFault("READ"));
      handlers.abort = () => finish(false, new ReadFault("CANCELLED"));
      handlers.progress = event => {
        if (settled) return;
        const loaded = Number.isFinite(event.loaded) && event.loaded >= 0
          ? event.loaded : 0;
        const known = event.lengthComputable === true
          && Number.isFinite(event.total) && event.total > 0;
        const progress = Object.freeze({
          loaded, total: known ? event.total : null,
          ratio: known ? Math.min(1, loaded / event.total) : null
        });
        try { onProgress(progress); }
        catch {
          finish(false, new ReadFault("OBSERVER"));
          abortReader();
        }
      };
      for (const [type, handler] of Object.entries(handlers)) {
        reader.addEventListener(type, handler);
      }
      if (signal) {
        signal.addEventListener("abort", onSignalAbort, { once: true });
        if (signal.aborted) { onSignalAbort(); return; }
      }
      if (kind === "text") reader.readAsText(blob, encoding);
      else reader.readAsArrayBuffer(blob);
    } catch (error) {
      finish(false, error instanceof ReadFault ? error : new ReadFault("START"));
      abortReader();
    }
  });
}
async function inspect(blob, mode, options = {}) {
  requireBlob(blob);
  if (!MODES.includes(mode)) throw new ReadFault("CONFIG");
  checkpoint(options.signal);
  let result;
  if (mode === "blob-text") {
    const text = await blob.text();
    checkpoint(options.signal);
    result = showText(text);
  } else if (mode === "blob-bytes" || mode === "strict-text") {
    const buffer = await blob.arrayBuffer();
    checkpoint(options.signal);
    result = mode === "blob-bytes" ? showBytes(buffer) : showText(decodeStrict(buffer));
  } else {
    if (!options.createReader && typeof FileReader !== "function") {
      throw new ReadFault("UNSUPPORTED");
    }
    const kind = mode === "reader-text" ? "text" : "bytes";
    const value = await readWithFileReader(blob, kind, options);
    checkpoint(options.signal);
    result = kind === "text" ? showText(value) : showBytes(value);
  }
  return Object.freeze({ sourceBytes: blob.size, mode, ...result });
}
// MiniReader chỉ là bộ phát sự kiện điều khiển được cho test wrapper.
// Nó không đọc tệp và không phải polyfill FileReader.
class MiniReader {
  constructor() {
    this.readyState = 0; this.result = null; this.error = null;
    this.listeners = new Map(); this.aborts = 0; this.started = null;
  }
  addEventListener(type, listener) {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type).add(listener);
  }
  removeEventListener(type, listener) { this.listeners.get(type)?.delete(listener); }
  fire(type, fields = {}) {
    for (const listener of Array.from(this.listeners.get(type) || [])) {
      listener({ type, ...fields });
    }
  }
  begin(blob, kind, encoding) {
    if (this.readyState === 1) throw new DOMException("Đang đọc", "InvalidStateError");
    this.readyState = 1;
    this.started = { blob, kind, encoding };
  }
  readAsText(blob, encoding) { this.begin(blob, "text", encoding); }
  readAsArrayBuffer(blob) { this.begin(blob, "bytes"); }
  complete(value) {
    this.result = value; this.readyState = 2;
    this.fire("load"); this.fire("loadend");
  }
  fail() {
    this.error = new DOMException("Lỗi giả lập", "NotReadableError");
    this.readyState = 2; this.fire("error"); this.fire("loadend");
  }
  abort() {
    this.aborts += 1; this.readyState = 2; this.result = null;
    this.fire("abort"); this.fire("loadend");
  }
  listenerCount() {
    return Array.from(this.listeners.values()).reduce((sum, set) => sum + set.size, 0);
  }
}
async function selfTest() {
  let passed = 0;
  function check(condition) {
    if (!condition) throw new Error("Tự kiểm thất bại tại điều kiện " + (passed + 1));
    passed += 1;
  }
  async function rejects(promise, code) {
    let caught;
    try { await promise; } catch (error) { caught = error; }
    check(caught instanceof ReadFault && caught.code === code);
  }
  const note = fixtureFile("utf8");
  check((await inspect(note, "blob-text")).preview === NOTE);
  const raw = await inspect(note, "blob-bytes");
  check(raw.byteLength === note.size && raw.kind === "bytes");
  check((await inspect(note, "strict-text")).preview === NOTE);
  check((await fixtureFile("legacy").text()) === "Caf\ufffd\n");
  await rejects(inspect(fixtureFile("legacy"), "strict-text"), "DECODE");
  check((await inspect(fixtureFile("bytes"), "blob-bytes")).preview === "00 10 7f 80 ff");
  check((await inspect(fixtureFile("empty"), "blob-text")).empty === true);
  check((await inspect(fixtureFile("empty"), "blob-bytes")).byteLength === 0);
  check((await inspect(fixtureFile("bom"), "blob-text")).preview === "DOM");
  check((await inspect(fixtureFile("edge"), "blob-text")).truncated === true);
  await rejects(inspect(fixtureFile("over"), "blob-text"), "SIZE");
  await rejects(inspect(note, "unknown"), "CONFIG");
  const unicode = new Blob(["Aé🙂"]);
  const string = await unicode.text();
  check(unicode.size === 7 && string.length === 4 && Array.from(string).length === 3);
  check(new TextDecoder("windows-1252").decode(await fixtureFile("legacy").arrayBuffer()) === "Café\n");
  let created = 0;
  const pre = new AbortController(); pre.abort();
  await rejects(readWithFileReader(note, "text", {
    signal: pre.signal, createReader: () => { created += 1; return new MiniReader(); }
  }), "CANCELLED");
  check(created === 0);
  const reader = new MiniReader();
  const progress = [];
  const textRead = readWithFileReader(note, "text", {
    encoding: "windows-1252", createReader: () => reader,
    onProgress: value => progress.push(value)
  });
  check(reader.started.kind === "text" && reader.started.encoding === "windows-1252");
  reader.fire("progress", { loaded: 2, total: 5, lengthComputable: true });
  reader.fire("progress", { loaded: 3, total: 0, lengthComputable: false });
  check(progress[0].ratio === .4 && progress[1].total === null);
  reader.complete("Café\n");
  check((await textRead) === "Café\n");
  check(reader.listenerCount() === 0);
  const bytesReader = new MiniReader();
  const buffer = new Uint8Array([4, 5]).buffer;
  const bytesRead = readWithFileReader(note, "bytes", { createReader: () => bytesReader });
  check(bytesReader.started.kind === "bytes");
  bytesReader.complete(buffer);
  check(await bytesRead === buffer);
  const faulty = new MiniReader();
  const failed = readWithFileReader(note, "text", { createReader: () => faulty });
  faulty.fail(); await rejects(failed, "READ");
  check(faulty.listenerCount() === 0);
  const cancelled = new MiniReader();
  const controller = new AbortController();
  const pending = readWithFileReader(note, "text", {
    signal: controller.signal, createReader: () => cancelled
  });
  controller.abort(); await rejects(pending, "CANCELLED");
  check(cancelled.aborts === 1 && cancelled.listenerCount() === 0);
  const observer = new MiniReader();
  const observed = readWithFileReader(note, "text", {
    createReader: () => observer, onProgress: () => { throw new Error("UI giả"); }
  });
  observer.fire("progress", { loaded: 1, total: 5, lengthComputable: true });
  await rejects(observed, "OBSERVER");
  check(observer.aborts === 1 && observer.listenerCount() === 0);
  const wrong = new MiniReader();
  const wrongRead = readWithFileReader(note, "bytes", { createReader: () => wrong });
  wrong.complete("Không phải buffer"); await rejects(wrongRead, "RESULT");
  const startError = new MiniReader();
  startError.readAsText = () => { throw new DOMException("Giả lập", "InvalidStateError"); };
  await rejects(readWithFileReader(note, "text", { createReader: () => startError }), "START");
  check(startError.listenerCount() === 0);
  const whole = await note.arrayBuffer();
  const partial = note.slice(0, 2);
  check(whole.byteLength === note.size && partial.size === 2);
  return passed;
}
const $ = id => document.getElementById(id);
const ui = Object.fromEntries([
  "fixture", "use", "local", "mode", "encoding", "read", "stop", "clear",
  "test", "meta", "status", "progress", "output", "test-result"
].map(id => [id, $(id)]));
let selected = null;
let generation = 0;
let active = null;
let testing = false;
function buttons() {
  ui.read.disabled = !selected || active !== null;
  ui.stop.disabled = active === null;
  ui.encoding.disabled = ui.mode.value !== "reader-text";
  ui.test.disabled = testing;
}
function forgetActive(message) {
  generation += 1;
  const previous = active;
  active = null;
  if (previous) previous.controller.abort();
  ui.output.textContent = "";
  ui.progress.textContent = "";
  ui.status.textContent = message;
  buttons();
}
function choose(file, label) {
  forgetActive("Nguồn đã đổi; chưa đọc nội dung.");
  selected = file;
  // Nhãn input không dùng đường dẫn hệ thống, chỉ tên trong đối tượng File.
  ui.meta.textContent = file ? label + " — " + file.size + " byte" : "Chưa chọn nguồn.";
  buttons();
}
function describe(result) {
  if (result.kind === "text") {
    const info = result.sourceBytes + " byte; " + result.codeUnits + " code unit; "
      + result.codePoints + " điểm mã.";
    return info + (result.empty ? " Nội dung rỗng." : "")
      + (result.truncated ? " Chỉ hiện " + MAX_POINTS + " điểm mã đầu." : "")
      + "\n\n" + result.preview;
  }
  return result.byteLength + " byte; hex"
    + (result.empty ? " rỗng" : "")
    + (result.truncated ? ", chỉ " + MAX_HEX + " byte đầu" : "")
    + ".\n\n" + result.preview;
}
const messages = Object.freeze({
  INPUT: "Nguồn không phải File hoặc Blob phù hợp.",
  SIZE: "Vượt 512 byte; chưa bắt đầu đọc.",
  CONFIG: "Cấu hình nằm ngoài hợp đồng phòng thử.",
  CANCELLED: "Lượt đọc đã bị hủy.",
  DECODE: "Byte không đáp ứng hợp đồng UTF-8 nghiêm ngặt.",
  READ: "FileReader báo lỗi đọc; không công bố kết quả.",
  START: "Không khởi động được đường FileReader.",
  RESULT: "Kết quả đọc không có kiểu mong đợi.",
  OBSERVER: "Bộ nhận tiến độ lỗi; lượt đã dừng.",
  UNSUPPORTED: "Môi trường này không có FileReader. Thử chế độ Blob."
});
async function startRead() {
  if (active || !selected) return;
  const blob = selected;
  const mode = ui.mode.value;
  const encoding = ui.encoding.value;
  const job = { id: ++generation, controller: new AbortController() };
  active = job;
  ui.output.textContent = ""; ui.progress.textContent = "";
  ui.status.textContent = "Đang đọc; chưa có bản xem trước mới.";
  buttons();
  const owns = () => active === job && generation === job.id && !job.controller.signal.aborted;
  try {
    const result = await inspect(blob, mode, {
      signal: job.controller.signal, encoding,
      onProgress: progress => {
        if (!owns()) return;
        ui.progress.textContent = progress.total === null
          ? "Đã đọc " + progress.loaded + " byte; chưa biết tổng từ sự kiện."
          : "Đã đọc " + progress.loaded + "/" + progress.total + " byte; chưa kết luận thành công.";
      }
    });
    if (!owns()) return;
    ui.output.textContent = describe(result);
    ui.status.textContent = "Đã đọc xong bản xem trước tại chỗ.";
  } catch (error) {
    if (!owns()) return;
    ui.output.textContent = "";
    ui.status.textContent = messages[error.code] || "Lỗi chưa được phân loại; không có preview mới.";
  } finally {
    if (active === job) { active = null; buttons(); }
  }
}
ui.use.addEventListener("click", () => {
  ui.local.value = "";
  try {
    const file = fixtureFile(ui.fixture.value);
    choose(file, "Mẫu " + file.name);
  } catch { choose(null, ""); ui.status.textContent = "Mã mẫu không hợp lệ."; }
});
ui.local.addEventListener("change", () => {
  const files = Array.from(ui.local.files || []);
  if (files.length !== 1) {
    choose(null, ""); ui.status.textContent = "Chọn đúng một tệp hoặc dùng mẫu nhúng."; return;
  }
  choose(files[0], "Đã chọn " + files[0].name);
});
ui.mode.addEventListener("change", () => forgetActive("Cách đọc đã đổi; bấm Đọc để thực hiện lượt mới."));
ui.encoding.addEventListener("change", () => forgetActive("Nhãn bảng mã đã đổi; chưa đọc lại."));
ui.read.addEventListener("click", startRead);
ui.stop.addEventListener("click", () => forgetActive(
  "Đã thu hồi lượt đọc; FileReader đang đọc được yêu cầu abort, phép đọc Blob có thể còn hoàn tất nền."
));
ui.clear.addEventListener("click", () => { ui.local.value = ""; choose(null, ""); });
ui.test.addEventListener("click", async () => {
  if (testing) return;
  testing = true; buttons();
  ui["test-result"].textContent = "Đang tự kiểm API và wrapper với MiniReader điều khiển được...";
  try {
    const count = await selfTest();
    ui["test-result"].textContent = "PASS " + count
      + " điều kiện. Không phải kiểm thử FileReader/keyboard/AT gốc của trình duyệt.";
  } catch (error) { ui["test-result"].textContent = "FAIL: " + error.message; }
  finally { testing = false; buttons(); }
});
window.addEventListener("pagehide", () => forgetActive("Lượt đang xem đã dừng theo pagehide; không tự đọc lại."));
choose(fixtureFile("utf8"), "Mẫu ghi-chu.txt");
</script>
</body>
</html>
```

### 5.3. Vì sao byte budget đứng trước mọi nhánh đọc?

`requireBlob()` chạy trước `text()`, `arrayBuffer()` hoặc tạo reader. Mẫu 513 byte bị từ chối mà không cần đọc 513 byte rồi mới quyết định. Giới hạn DOM preview riêng không thay thế được bước này.

Mẫu 512 byte vẫn có kết quả đầy đủ trong bộ nhớ vì đó là hợp đồng của phòng thử. Phần hiển thị text chỉ hiện tối đa 120 điểm mã; phần hex chỉ hiện tối đa 32 byte. Báo cáo có nhãn cắt để người học không nhầm độ dài preview với độ dài nguồn.

Input không có `accept` vì bài cho phép đối chiếu cả text lẫn byte; đó không phải bộ nhập tài liệu cho sản phẩm. Dù có thêm `accept`, vẫn cần kiểm tra trong handler và tại hàm đọc. Với một ứng dụng chỉ nhận ghi chú UTF-8, quyết định chấp nhận tệp phải nằm trong một hợp đồng hẹp hơn và có xử lý nội dung sau đọc.

### 5.4. Vì sao không tái sử dụng một FileReader toàn cục?

Một reader thuộc về một Promise, một bộ handler và một thao tác. Sau `load`, `error`, `abort` hoặc lỗi khởi động, wrapper chỉ ngã ngũ một lần và gỡ các handler đã đăng ký. Một `loadend` đến sau đó không thể đổi quyết định.

`MiniReader` trong khối tự kiểm chỉ giúp điều khiển thứ tự phát sự kiện. Nó không đọc byte, không mô phỏng quyền hệ thống tệp, không triển khai tác vụ của trình duyệt và không kiểm thử decode của FileReader thật. Ví dụ test `encoding === "windows-1252"` chứng minh wrapper truyền nhãn đúng; kết quả Windows-1252 của FileReader thật còn cần chạy trong trình duyệt.

Trong wrapper, lỗi callback tiến độ được gắn `OBSERVER`. Bài không thử lại phép đọc vì giao diện tiến độ bị lỗi. Cùng nguyên tắc, một kết quả có sai kiểu được gắn `RESULT`, không gán thành “tệp hỏng”. Tên mã là hợp đồng ứng dụng, không phải danh sách tên DOMException do nền tảng cam kết trả về.

### 5.5. Vì sao thu hồi ownership trước khi gọi abort?

`forgetActive()` tăng generation, đặt `active = null`, rồi mới abort controller cũ. Nếu đường hủy khiến Promise cũ bị reject ngay hoặc một callback đã được xếp hàng chạy sau đó, `owns()` không còn cho nó sửa DOM.

Cả `finally` cũng so sánh đối tượng job. Một lượt cũ không được bật lại nút hay xóa `active` của lượt mới. Cờ bận không chỉ là trạng thái thẩm mỹ của nút: `startRead()` tự kiểm `active` để chặn một lời gọi lặp trong cùng lượt.

Thay chế độ đọc trong lúc bận cố ý hủy quyền công bố của lượt hiện tại. Bài không âm thầm giữ mode cũ mà hiển thị nhãn mode mới. Bộ ba `blob`, `mode`, `encoding` được chụp vào biến trước `await`; mọi kết quả thuộc về đúng ảnh chụp đó.

### 5.6. Vì sao không dùng innerHTML, data URL hoặc mở tab từ nội dung?

Phòng thử chỉ cần xem chuỗi và byte. `textContent` giữ nội dung như dữ liệu. Không cần biến nội dung tệp thành tài liệu đang chạy, URL điều hướng hay script. Cũng không tạo object URL nên không có vòng đời object URL phải quản lý ở đây.

`readAsDataURL()` có thể hữu ích trong một nhiệm vụ khác, nhưng đầu ra là biểu diễn URL chứa phần dữ liệu được mã hóa, không phải cách diễn giải văn bản nguồn theo bảng mã tùy chọn. Bài không chọn nó để xem ghi chú. Tương tự, không ép kiểu byte thành “binary string” để dùng `btoa` chỉ để vòng lại một preview hex.

Tên tệp được hiện bằng text, không lấy `input.value` làm đường dẫn thật và không lưu tên hay nội dung vào storage. CSP trong ví dụ là một giới hạn bổ sung của trang mẫu; điều đáng kiểm tra trong mã là không có API gửi dữ liệu. Chỉ nhìn một thẻ CSP không chứng minh toàn bộ môi trường người dùng không thể kết nối ra ngoài.

## 6. Chạy theo hành trình, ghi cả điều chưa kiểm thử

### 6.1. Ma trận thao tác độc lập

Mỗi hàng dưới bắt đầu từ một lần bấm **Dùng mẫu** mới. Nếu mode hoặc encoding thay đổi, bấm **Đọc** lại; không suy kết quả mới từ preview của lượt trước.

| Nguồn và lựa chọn | Kết quả phải quan sát | Kết luận được phép rút ra |
| --- | --- | --- |
| `utf8`, Blob text | Hai dòng ghi chú có dấu | Đường đọc UTF-8 của nguồn nhỏ tạo đúng chuỗi |
| `utf8`, FileReader text, UTF-8 | Cùng nội dung nếu reader môi trường hoạt động | Đường reader thật của phiên thử này trả chuỗi phù hợp |
| `legacy`, Blob text | `Caf\uFFFD` và xuống dòng | Không được lấy fulfilled làm chứng cứ bảng mã đúng |
| `legacy`, strict text | Lỗi `DECODE`, preview rỗng | Hợp đồng UTF-8 nghiêm ngặt đã từ chối |
| `legacy`, FileReader text, Windows-1252 | `Café` và xuống dòng | Nhãn biết trước đáp ứng mẫu này |
| `bytes`, hai mode byte | `00 10 7f 80 ff` | Biểu diễn byte của hai đường trùng nhau cho mẫu |
| `empty`, text | Thành công, có nhãn rỗng | Chuỗi rỗng không bị đổi thành lỗi |
| `edge`, text | 512 byte, chỉ 120 điểm mã đầu | Budget và giới hạn preview là hai quyết định |
| `over`, mode bất kỳ | Vượt 512 byte, không preview | Chặn trước đọc theo hợp đồng |
| Nguồn bất kỳ, bấm Xóa | Mất lựa chọn và preview | UI không giữ dữ liệu cũ như kết quả mới |

Dòng FileReader với dữ liệu rất nhỏ có thể hoàn tất quá nhanh để bạn bấm Dừng. Không tạo tệp lớn để “buộc” một race trong bài. Dùng `MiniReader` hoặc Promise được điều khiển trong test để giữ công việc ở trạng thái chờ và xác minh hủy đúng cách. Một tình huống điều khiển được tốt hơn một phép thử phụ thuộc tốc độ máy.

### 6.2. Hai tình huống stale cần thử bằng harness

**Đổi lựa chọn khi Blob đang chờ:** Cho `Blob.text()` của nguồn A trả một Promise giữ chờ. Bắt đầu A, đổi nguồn sang B, rồi cho A resolve. Khung kết quả phải vẫn rỗng cho tới khi người học bắt đầu và hoàn tất B. Hành vi này không cần vật lý ngắt A; nó cần quyền công bố đúng.

**Tiến độ và lỗi cũ tới sau lựa chọn mới:** Cho reader A phát một `progress` rồi giữ chờ. Đổi mode, tạo B, sau đó thử phát thêm tiến độ, lỗi hay load từ A. Các listener wrapper phải đã gỡ hoặc controller phải từ chối quyền. B không được mất nhãn bận vì `finally` của A.

Hai phép kiểm tra này đo logic điều phối. Chúng không đo thời gian hàng đợi tác vụ gốc, không chứng minh hệ điều hành đã giải phóng file handle tại một thời điểm cụ thể và không xác nhận trình đọc màn hình đã thông báo đúng.

### 6.3. Tự kiểm công bố kiểm tra lớp nào?

Nút **Tự kiểm logic** chạy `selfTest()` trên dữ liệu nhúng, dùng các constructor hiện có của môi trường cho Blob, File, buffer và decoder. Những nhánh FileReader được thử bằng `MiniReader` có thể điều khiển.

Kết quả `PASS` là bằng chứng cho các điều kiện trong hàm, không phải một chứng nhận tương thích trình duyệt. Các việc sau cần thực hiện riêng khi đánh giá triển khai thực:

- Mở trang trong trình duyệt đích, chọn lại một tệp nhỏ cùng tên và xác nhận trải nghiệm mong muốn.
- Đối chiếu readAsText và readAsArrayBuffer thật, bao gồm lỗi đọc có thể quan sát được trong môi trường đó.
- Dùng bàn phím tới các control, tới preview và kết quả tự kiểm mà không bị mất vị trí thao tác.
- Xác nhận thông báo trạng thái có thể tiếp nhận được bằng công nghệ hỗ trợ; thuộc tính `role="status"` không tự chứng minh kết quả này.
- Thử vòng đời trang, kể cả quay lại từ lịch sử, để biết cách `pagehide` và việc tiếp tục trang hoạt động trong trình duyệt được hỗ trợ.

Bài không thực hiện upload, không kiểm thử mạng và không đo bộ nhớ hay hiệu năng. Nếu một báo cáo chỉ chạy Node và DOM shim, ghi đúng như vậy.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Await `readAsText()` rồi nhận `undefined`, hoặc báo xong quá sớm | Lời gọi bắt đầu đọc không trả chuỗi; kết quả đến qua sự kiện | Bọc thành Promise, chỉ resolve từ `load` sau kiểm tra kiểu `reader.result` |
| Dùng `DONE` làm dấu thành công duy nhất, lượt hủy hiện preview rỗng như dữ liệu hợp lệ | DONE chỉ biểu diễn đã kết thúc, không phân biệt thành công, lỗi và hủy | Tách `load`, `error`, `abort`; không coi `loadend` là nhánh thành công |
| Chia tổng bằng 0, hiện phần trăm không phải số hoặc báo 100% quá sớm | Tổng tự đoán không phải dữ kiện sự kiện; tiến độ đọc chưa chứng minh dữ liệu dùng được | Chỉ tính khi `lengthComputable` và tổng hợp lệ; nếu không, hiện loaded mà không phần trăm |
| Dùng lại reader đang bận rồi gặp lỗi khởi động khi đổi nguồn | Reader đang LOADING không nhận lượt đọc mới; đây không tự là lỗi nội dung | Dùng một reader mỗi thao tác, thu hồi owner cũ và dọn listener |
| Hủy signal nhưng callback reader vẫn được xử lý | AbortController không tự nối với reader; UI có thể vẫn nhận kết quả cũ | Adapter nghe signal, gọi `reader.abort()` khi LOADING; controller vẫn kiểm tra owner |
| Promise fulfilled nhưng ghi chú có dấu `\uFFFD` ngoài mong đợi | Đọc byte xong không chứng minh bảng mã đúng; diễn giải thay thế có thể che sai hợp đồng nguồn | Dùng label đã biết hoặc UTF-8 fatal; không tự đoán bảng mã từ kết quả trông đẹp |
| Lấy độ dài chuỗi thay ngân sách byte | Ký tự có thể chiếm nhiều byte; ngân sách đầu vào khác giới hạn trình bày | Kiểm tra `blob.size` trước đọc; đặt tên rõ giới hạn preview theo điểm mã |
| Từ chối 513 byte nhưng vẫn giữ preview cũ bên cạnh lỗi mới | Dữ liệu lượt trước bị hiểu nhầm là đầu ra lượt mới | Xóa preview khi bắt đầu hoặc vô hiệu hóa nguồn; nếu giữ dữ liệu cũ trong sản phẩm phải có nhãn riêng |
| Đọc toàn bộ rồi slice chuỗi và gọi đó là tiết kiệm bộ nhớ | Cắt hiển thị không thu hồi chi phí đọc và cấp phát đã xảy ra | Chặn bằng byte budget trước đọc; nếu cần tệp lớn, thiết kế đường đọc giới hạn riêng |
| Báo FileReader Chrome PASS dù chỉ chạy MiniReader | Bộ phát giả không thực hiện đọc, giải mã hay tác vụ gốc của trình duyệt | Ghi rõ Node-native, shim và phần NOT_TESTED; dùng browser thật cho kết luận browser |

## Bài thực hành

Mỗi bài bắt đầu từ HTML gốc, không cộng dồn thay đổi. Chỉ dùng mẫu nhúng; không thêm endpoint hay đọc các tệp khác trên máy. Khi lời giải dùng tên trong script, đặt nó cùng scope với các khai báo gốc trong bản sao, không gõ các hàm nội bộ vào Console rồi giả định chúng là biến global.

### Bài 1. Viết ma trận trước khi chạy

Với `legacy`, viết kết quả mong đợi cho bốn lựa chọn: Blob text; strict text; FileReader text UTF-8; FileReader text Windows-1252. Ghi rõ lựa chọn nào kiểm chứng bằng bộ giải mã native trong tự kiểm, lựa chọn nào còn cần FileReader thật.

Điều kiện đạt: không dùng từ “tệp lỗi” cho mọi đường có ký tự thay thế hoặc bị decoder nghiêm ngặt từ chối.

### Bài 2. Nhận byte rồi chia sẻ kết quả, không đọc lại để thử

Viết `inspectBoth(blob)` cho mẫu nhỏ: kiểm tra budget; đọc `arrayBuffer()` đúng một lần; trả object có hex preview từ `showBytes` và text UTF-8 nghiêm ngặt nếu giải mã được. Nếu decode không đạt, trường text mang mã `DECODE`, hex vẫn giữ được. Không dùng `blob.text()` sau khi decode thất bại.

Kiểm tra với `utf8`, `legacy` và `empty`. Điều kiện đạt: bộ đếm `arrayBuffer` bằng 1 cho mỗi lời gọi hợp lệ; `legacy` có hex nhưng không có chuỗi giả làm UTF-8 hợp lệ.

### Bài 3. Chứng minh budget chạy trước tạo reader

Tiêm factory reader có bộ đếm vào `readWithFileReader`, rồi đọc `over` bằng kind text. Hàm phải reject `SIZE`, factory chưa được gọi. Sau đó đọc `edge` bằng một MiniReader, chủ động complete 512 chữ `A` và xác nhận trả đúng chuỗi.

Điều kiện đạt: không tạo một tệp lớn, không thử cạn bộ nhớ; chỉ so sánh 512 với 513 byte đã nhúng.

### Bài 4. Tiến độ không rõ tổng và lỗi observer

Dùng MiniReader phát tiến độ `{loaded: 2, total: 0, lengthComputable: false}`. Xác nhận snapshot tiến độ có `total: null` và `ratio: null`.

Tạo lượt độc lập khác có callback tiến độ ném lỗi. Xác nhận Promise reject `OBSERVER`, `aborts === 1`, listener đã gỡ. Thử phát `load` muộn từ reader đó; không có kết quả thành công thứ hai.

Điều kiện đạt: lỗi observer không bị báo là lỗi đọc byte hoặc tự động thử lại.

### Bài 5. Thu hồi kết quả Blob đang chờ

Trong một harness cùng script, cho `text()` của Blob A bị giữ chờ. Bắt đầu A, gọi `choose()` với nguồn B, rồi hoàn tất A. Xác nhận output không có nội dung A và nút đọc phản ánh nguồn B. Tiếp tục đọc B bình thường.

Điều kiện đạt: không khẳng định phép đọc A đã bị ngắt vật lý. Ghi riêng kết luận về quyền công bố và kết luận về hủy thao tác.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án và giải thích cho 5 bài thực hành</summary>

### Bài 1

Blob text và FileReader text UTF-8 của mẫu có thể cho `Caf\uFFFD\n`, vì byte `e9` của mẫu không đáp ứng chuỗi UTF-8 mong muốn. Strict text từ chối `DECODE`. FileReader text với Windows-1252 phải cho `Café\n` khi chạy native reader có hành vi tương ứng.

Tự kiểm trong bài dùng `Blob.text()` và `TextDecoder` của môi trường để đối chiếu hai đường UTF-8 và nhãn Windows-1252; MiniReader chỉ xác nhận nhãn được truyền. Nó không xác nhận decoder nội bộ của FileReader gốc. Một báo cáo tốt giữ nguyên phân biệt này.

### Bài 2

```javascript
async function inspectBoth(blob) {
  requireBlob(blob);
  const buffer = await blob.arrayBuffer();
  const bytes = showBytes(buffer);
  let text;
  try { text = Object.freeze({ ok: true, value: showText(decodeStrict(buffer)) }); }
  catch (error) {
    if (!(error instanceof ReadFault) || error.code !== "DECODE") throw error;
    text = Object.freeze({ ok: false, code: "DECODE" });
  }
  return Object.freeze({ bytes, text });
}
async function testInspectBoth() {
  const file = fixtureFile("legacy");
  let reads = 0;
  const original = file.arrayBuffer.bind(file);
  file.arrayBuffer = () => { reads += 1; return original(); };
  const result = await inspectBoth(file);
  if (reads !== 1 || result.text.ok || result.text.code !== "DECODE"
      || result.bytes.preview !== "43 61 66 e9 0a") {
    throw new Error("Sai hợp đồng đọc một lần");
  }
  const empty = await inspectBoth(fixtureFile("empty"));
  if (!empty.text.ok || empty.text.value.preview !== "" || !empty.bytes.empty) {
    throw new Error("Không giữ được trường hợp rỗng");
  }
  return 2;
}
```

Cả hex và decoder ở đây dùng cùng một buffer, nhưng có hợp đồng kết quả riêng. Bắt lỗi giải mã ở đúng phạm vi không làm mất byte đã có. Đừng mở rộng catch để nuốt cả lỗi lập trình trong `showBytes()` hoặc lỗi đầu vào.

### Bài 3

```javascript
async function testReaderBudget() {
  let factories = 0;
  const factory = () => { factories += 1; return new MiniReader(); };
  let code;
  try { await readWithFileReader(fixtureFile("over"), "text", { createReader: factory }); }
  catch (error) { code = error.code; }
  if (code !== "SIZE" || factories !== 0) throw new Error("Kiểm tra quá muộn");
  const reader = new MiniReader();
  const pending = readWithFileReader(fixtureFile("edge"), "text", {
    createReader: () => reader
  });
  reader.complete("A".repeat(512));
  if ((await pending).length !== 512 || reader.listenerCount() !== 0) {
    throw new Error("Sai trường hợp biên được phép");
  }
  return 2;
}
```

Đây là test biên ứng dụng. Nó không đo peak memory và không chứng minh chi phí native đọc một File bất kỳ là bằng kích thước metadata của nó.

### Bài 4

```javascript
async function testProgressBoundary() {
  const blob = fixtureFile("utf8");
  const first = new MiniReader();
  let snapshot;
  const one = readWithFileReader(blob, "text", {
    createReader: () => first, onProgress: value => { snapshot = value; }
  });
  first.fire("progress", { loaded: 2, total: 0, lengthComputable: false });
  if (snapshot.total !== null || snapshot.ratio !== null) throw new Error("Đoán tổng");
  first.complete(NOTE);
  if (await one !== NOTE) throw new Error("Sai text");
  const second = new MiniReader();
  const two = readWithFileReader(blob, "text", {
    createReader: () => second, onProgress: () => { throw new Error("Observer giả"); }
  });
  second.fire("progress", { loaded: 1, total: 2, lengthComputable: true });
  let code;
  try { await two; } catch (error) { code = error.code; }
  second.complete("Kết quả muộn");
  if (code !== "OBSERVER" || second.aborts !== 1 || second.listenerCount() !== 0) {
    throw new Error("Không đóng được ranh giới observer");
  }
  return 3;
}
```

MiniReader cố tình cho gọi `complete()` muộn để test wrapper không bị một callback cũ đổi kết quả. Không suy rằng FileReader native sẽ phát chính chuỗi sự kiện giả đó sau abort.

### Bài 5

```javascript
async function testStaleBlobUI() {
  let deliver;
  let started;
  const entered = new Promise(resolve => { started = resolve; });
  const a = fixtureFile("utf8");
  a.text = () => { started(); return new Promise(resolve => { deliver = resolve; }); };
  const b = fixtureFile("empty");
  ui.mode.value = "blob-text";
  choose(a, "A giả lập");
  const pending = startRead();
  await entered;
  choose(b, "B giả lập");
  deliver("A không được xuất hiện");
  await pending;
  if (ui.output.textContent !== "" || active !== null || ui.read.disabled) {
    throw new Error("Lượt A còn quyền sửa UI");
  }
  await startRead();
  if (!ui.output.textContent.includes("Nội dung rỗng.")) {
    throw new Error("Nguồn B chưa được đọc độc lập");
  }
  return 2;
}
```

Bài này thao tác trực tiếp controller và DOM của bản sao phòng thử, vì vậy không chạy nó cùng lúc với một lần đọc thủ công khác. Khi chạy trong DOM shim, kết luận chỉ thuộc controller/renderer; khi chạy trong browser thật, vẫn cần ghi rõ bạn đã kiểm tra bằng cách nào, không suy thêm về bàn phím hay công nghệ hỗ trợ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một chuỗi vượt qua UTF-8 fatal vẫn chưa được xem là ghi chú hoặc JSON hợp lệ?
2. Với `Aé🙂`, vì sao số byte, code unit và điểm mã khác nhau? Thước đo nào phù hợp cho budget đầu vào?
3. Đổi nhãn Windows-1252 trên UI có làm thay đổi kết quả của chế độ Blob bytes không? Vì sao?
4. Khi reader ở DONE, có thể kết luận gì và chưa thể kết luận gì về lần đọc?
5. Preview chỉ giữ 120 điểm mã có chứng minh chỉ 120 điểm mã đã được đọc vào bộ nhớ không?
6. Vì sao `finally` của một job cũ không được gán `active = null` vô điều kiện?

<details>
<summary>Mở đáp án và giải thích cho 6 câu tự kiểm tra</summary>

1. **Chưa.** Fatal chỉ kiểm tra byte có giải mã theo UTF-8 được hay không. Parse JSON, schema và quy tắc ghi chú là các hợp đồng riêng, cần bước kiểm tra và lỗi riêng.
2. **7 byte, 4 code unit, 3 điểm mã.** UTF-8 dùng số byte khác nhau cho từng điểm mã; JavaScript dùng UTF-16 nên biểu tượng cuối chiếm hai code unit. Budget đầu vào dùng `blob.size` theo byte, không dùng `text.length`.
3. **Không.** Nhánh Blob bytes lấy nguyên byte trong buffer rồi tạo hex; nhãn chỉ được chuyển cho nhánh FileReader text. Đổi UI vẫn thu hồi preview cũ, nhưng không sửa byte nguồn.
4. **Chỉ biết reader không còn trong EMPTY hoặc LOADING.** Cần phân biệt load, error và abort cùng kiểu kết quả; DONE không phải bằng chứng thành công.
5. **Không.** Demo đọc toàn bộ nguồn nhỏ rồi mới cắt phần trình bày; ngân sách 512 byte được áp dụng trước đọc mới giới hạn đầu vào của phòng thử. Preview cũng không đếm cụm ký tự người dùng cảm nhận.
6. **Vì job mới có thể đã là owner.** Nếu job A kết thúc muộn rồi xóa active của B, trạng thái nút và quyền công bố của B sẽ sai. So sánh danh tính `active === job` trước khi dọn trạng thái chung.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đầu ra cần chuỗi, byte hay mô hình sự kiện trước khi chọn API.
- [ ] Chặn nguồn quá 512 byte trước mọi đường đọc và trước tạo FileReader trong phòng thử.
- [ ] Đối chiếu mẫu rỗng: text rỗng và buffer 0 byte đều là thành công hợp lệ.
- [ ] Phân biệt byte, code unit, điểm mã và giới hạn trình bày trên giao diện.
- [ ] Dùng mẫu legacy để chứng minh fulfilled không bảo đảm bảng mã đúng.
- [ ] Giữ byte nguồn và nhánh lỗi DECODE khi UTF-8 nghiêm ngặt không đáp ứng hợp đồng.
- [ ] Giữ ba nhánh load, error, abort riêng; kiểm tra kiểu kết quả trước resolve.
- [ ] Chỉ hiện tiến độ theo loaded/total hợp lệ, không coi 100% là thành công nhập dữ liệu.
- [ ] Gỡ listener signal và reader ở mọi đường settle, kể cả lỗi khởi động hoặc observer.
- [ ] Thu hồi owner trước abort và kiểm tra job ở cả commit lẫn finally để chặn stale result.
- [ ] Hiện nội dung bằng textContent; chỉ dùng mẫu nhúng hoặc tệp giả nhỏ có chủ ý, không gửi/lưu dữ liệu.
- [ ] Báo riêng kết quả Node-native, MiniReader/DOM shim và browser/keyboard/AT/network còn NOT_TESTED.

## 7. Chốt lại cách chọn

Một đường đọc tốt có đầu vào nhỏ và có chủ ý, giá trị đầu ra rõ, bảng mã được quyết định trước, kết quả được kiểm tra và một chủ sở hữu duy nhất được phép công bố.

Nếu chỉ cần text UTF-8 nhỏ, Promise từ `Blob.text()` thường đủ để mã dễ theo dõi. Nếu cần byte chính xác, dùng buffer rồi diễn giải có hợp đồng. Nếu cần mô hình sự kiện, tiến độ hoặc dừng thao tác reader, dùng `FileReader` với một lượt riêng, dọn listener và ba nhánh kết quả tách biệt. Bất kỳ đường nào cũng còn cần bảo vệ khỏi kết quả đã cũ và tránh biến dữ liệu tệp thành nội dung thực thi.

## Tài liệu tham khảo

Các nguồn chính để tra lại, không phải bằng chứng demo đã chạy native browser:

- [W3C File API](https://w3c.github.io/FileAPI/): Blob, File, phương thức đọc và vòng đời FileReader; bản nháp có thể tiếp tục thay đổi.
- [WHATWG Encoding](https://encoding.spec.whatwg.org/): nhãn bảng mã, decoder, chế độ lỗi và BOM.
- [MDN Blob.text](https://developer.mozilla.org/en-US/docs/Web/API/Blob/text): cách dùng Promise và sự khác nhau với đường FileReader text.
- [MDN FileReader.readAsText](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/readAsText): tham số encoding và kết quả text.
- [MDN FileReader.abort](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/abort): lệnh dừng thao tác đọc.
- [MDN FileReader progress](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/progress_event): dữ kiện của sự kiện tiến độ.
- [WHATWG DOM: AbortController và AbortSignal](https://dom.spec.whatwg.org/#interface-abortcontroller): tra giao thức báo hủy và trách nhiệm API trong việc nối signal với công việc.
