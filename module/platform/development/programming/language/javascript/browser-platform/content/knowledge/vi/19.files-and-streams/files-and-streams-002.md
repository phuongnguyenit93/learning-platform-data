# Đọc File, Blob và kiểm tra kích thước trước khi xử lý

> **Trọng tâm:** Đọc một tập File hoặc Blob nhỏ theo từng lớp: metadata, ngân sách byte, thao tác đọc, giải mã UTF-8 và công bố kết quả đúng lượt. **Nguyên tắc:** Chặn vượt cận trước khi tạo reader, chỉ đọc dữ liệu được chủ động cung cấp và không nhầm “đọc được” với “nội dung hợp lệ hoặc an toàn”.

Một trình duyệt có thể nhận đối tượng `File` từ lựa chọn chủ động của người dùng, hoặc tạo dữ liệu nhị phân nhỏ bằng `Blob`. Có đối tượng không có nghĩa là đã đọc nội dung, và đọc được nội dung cũng chưa có nghĩa là nó phù hợp với ứng dụng.

Bài này xây dựng một phòng đọc văn bản cục bộ. Người học xem metadata, kiểm tra ngân sách byte, đọc dữ liệu có thể dừng, giải mã UTF-8 và chỉ công bố kết quả thuộc lượt hiện tại. Phòng thử có sẵn dữ kiện tổng hợp; không cần chọn bất kỳ tệp cá nhân nào để học.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `File`, `Blob`, `ArrayBuffer`, view byte và chuỗi JavaScript bằng một đường đọc cụ thể.
- Kiểm tra số lượng, kích thước từng mục và tổng kích thước trước khi tạo tác vụ đọc.
- Giải thích vì sao tên, MIME và `accept` chưa xác nhận nội dung.
- Chọn giữa phương thức Promise của `Blob` với `FileReader` theo nhu cầu điều phối.
- Nhận diện lỗi đọc, lỗi giải mã và lỗi hợp đồng kết quả mà không gọi chung là “tệp hỏng”.
- Dừng tác vụ, thu hồi quyền công bố và dọn listener mà không để kết quả cũ thay lựa chọn mới.

## 1. Kiến thức cần có và phạm vi

Bạn cần biết `async`/`await`, `try`/`catch`/`finally`, mảng, DOM, sự kiện và `AbortController`. Ví dụ dùng HTML và JavaScript thuần, không dùng thư viện hoặc dịch vụ ngoài.

### Phạm vi dữ liệu

Mọi dữ kiện mặc định là tệp nhỏ do mã tạo trong bộ nhớ. Nếu muốn thử tệp riêng, chỉ dùng một tệp văn bản thử nghiệm không nhạy cảm mà bạn tự tạo. Chọn tệp là cho trang đang mở quyền đọc nội dung đã chọn; “không tải lên” không có nghĩa là JavaScript trong trang không nhìn thấy nội dung.

Bản HTML dưới đây không gửi mạng, không ghi tệp xuống ổ đĩa, không ghi bộ nhớ bền vững và không thực thi nội dung được đọc. Nó không phải trình quét an toàn tệp, trình nhận dạng mọi định dạng hay công cụ xử lý tệp lớn.

## 2. Đặt đúng tên cho từng lớp dữ liệu

### 2.1. Blob là dữ liệu byte; File có thêm metadata về tệp

`Blob` biểu diễn dữ liệu nhị phân bất biến. `File` kế thừa `Blob`, có thêm tên và thời điểm sửa cuối. Vì vậy một hàm nhận `Blob` thường cũng đọc được một `File`; không cần sao chép `File` thành `Blob` chỉ để gọi phương thức đọc.

Ví dụ nhỏ, độc lập với phòng thử:

```javascript
const note = new File(["Chào bạn\n"], "ghi-chu.txt", {
  type: "text/plain;charset=utf-8",
  lastModified: 0
});

console.log(note instanceof Blob); // true trong cùng realm
console.log(note.name);            // ghi-chu.txt
console.log(note.size);            // số byte, không phải số ký tự
console.log(note.lastModified);    // 0 do ví dụ chủ động đặt

const onlyBytes = new Blob([note]);
console.log(onlyBytes.size === note.size); // true
console.log("name" in onlyBytes);          // false
```

Tên ở đây do constructor đặt, không phải bằng chứng về một tệp đang tồn tại trên ổ đĩa. `lastModified: 0` cũng là dữ kiện của ví dụ, không phải thời điểm thực tế của máy. `instanceof` có giới hạn khi trao đổi đối tượng giữa các realm; phòng thử chỉ xử lý đối tượng của cùng trang, không đặt mục tiêu xác thực đối tượng xuyên iframe.

File API là nguồn đối chiếu cho mô hình `Blob`, `File` và metadata, không phải lời hứa rằng đọc một tệp sẽ luôn thành công. Quyền truy cập hoặc dữ liệu nền có thể không còn đọc được khi thao tác bất đồng bộ thực sự diễn ra. [W3C File API](https://w3c.github.io/FileAPI/)

### 2.2. ArrayBuffer không tự biết đó là văn bản

Sau `await blob.arrayBuffer()`, kết quả là một vùng byte. `new Uint8Array(buffer)` là một view để quan sát byte đó. Nó không tự giải mã UTF-8, không phân tích JSON, không biết tên tệp và không xác minh định dạng.

Đường đi của bài là:

1. Nhận danh sách `File` hoặc `Blob`.
2. Kiểm tra metadata và ngân sách.
3. Đọc thành `ArrayBuffer`.
4. Kiểm tra hình dạng và kích thước kết quả đọc.
5. Giải mã UTF-8 theo hợp đồng.
6. Tạo phần xem trước có giới hạn.
7. Công bố bằng `textContent` nếu lượt vẫn có quyền.

Không gộp bước 3 với bước 5 chỉ vì một phương thức tiện lợi có thể làm cả hai. Khi có lỗi, việc biết ranh giới nào thất bại sẽ quyết định đúng thông báo và phép thử tiếp theo.

### 2.3. Tên, MIME và byte trả lời ba câu hỏi khác nhau

| Quan sát | Dùng cho việc gì trong bài | Không chứng minh điều gì |
| --- | --- | --- |
| `file.name` | Gắn nhãn mục người dùng đã chọn | Định dạng hoặc nội dung đúng |
| `blob.type` | Hiện nhãn MIME được cung cấp | Bộ giải mã thích hợp hoặc tính an toàn |
| `blob.size` | Đếm byte để áp ngân sách | Số ký tự, số dòng hoặc chi phí CPU chính xác |
| Đọc thành công | Có dữ liệu đầu ra của thao tác đọc | Dữ liệu hợp lệ với nghiệp vụ |
| Giải mã UTF-8 thành công | Chuỗi byte được chấp nhận theo bộ giải mã | Tệp thật sự là tài liệu văn bản mong muốn |

Phòng thử không từ chối chỉ vì MIME rỗng. Ngược lại, MIME `text/plain` cũng không cho phép bỏ qua giải mã nghiêm ngặt. Chúng ta áp một hợp đồng có tên rõ ràng: đọc một lượng byte nhỏ và diễn giải nó như UTF-8. Đây là quyết định của ứng dụng học tập, không phải thuật toán nhận diện mọi loại tệp.

## 3. Ngân sách phải đứng trước thao tác đọc

### 3.1. Chọn đơn vị trước khi viết điều kiện

Trong bài:

- `1 KiB = 1.024 byte`.
- Tối đa 3 mục trong một lượt.
- Mỗi mục tối đa 32 KiB, tức 32.768 byte.
- Cả lượt tối đa 48 KiB, tức 49.152 byte.
- Giới hạn cho phép bằng cận trên; chỉ giá trị lớn hơn mới bị từ chối.

Đừng kiểm tra `size / 1024` sau khi đã làm tròn để hiển thị. Một tệp 32.769 byte vẫn có thể hiện gần 32 KiB, nhưng phải bị từ chối theo hợp đồng trên. So sánh số byte nguyên; định dạng đơn vị chỉ phục vụ đọc báo cáo.

### 3.2. Giới hạn từng tệp chưa đủ

Ba tệp cùng có kích thước 20 KiB đều qua giới hạn từng mục, nhưng tổng là 60 KiB, vượt ngân sách lượt. Nếu đọc hết rồi mới cộng tổng, điều kiện của bạn chỉ là cảnh báo sau khi đã nhận chi phí.

Phòng thử kiểm tra toàn bộ metadata trước khi đọc mục đầu tiên. Một mục vượt cận khiến cả lựa chọn bị từ chối; không có trường hợp hai mục được đọc rồi mới phát hiện mục cuối quá lớn. Cách này làm kết quả dễ giải thích và tránh việc nhận một phần lặng lẽ.

Giới hạn tổng byte đầu vào vẫn không phải trần sử dụng bộ nhớ của tab. Có thể đồng thời tồn tại dữ liệu nền của Blob, một ArrayBuffer, chuỗi đã giải mã, kết quả và DOM. Những bản sao, bộ nhớ thư viện, engine và giao diện không biến mất chỉ vì tổng `size` nhỏ hơn 48 KiB.

### 3.3. Byte và chuỗi JavaScript không cùng độ dài

```javascript
const original = "Việt Nam";
const encoded = new TextEncoder().encode(original);
const blob = new Blob([original]);

console.log(original.length);              // đơn vị mã UTF-16
console.log(encoded.byteLength);           // byte UTF-8
console.log(blob.size === encoded.length); // true với chuỗi này
```

Không dùng `text.length` để dự đoán ngân sách trước khi đọc: lúc đó bạn chưa có chuỗi. Cũng không dùng `.length` để gọi chung là “số ký tự người đọc thấy”; emoji hoặc dấu kết hợp làm cách đếm đó khác trực giác.

Phần xem trước của demo dừng sau tối đa 240 code point và không cố tách cụm ký tự hiển thị. Giới hạn này chỉ giảm lượng nội dung đưa lên DOM, không thay ngân sách byte đầu vào.

### 3.4. Bản đồ quyết định của một lượt đọc

Sơ đồ tách nhánh từ chối trước đọc khỏi lỗi sau đọc. Nhánh đổi lựa chọn hoặc dừng không tự trở thành thành công; chỉ lượt còn quyền công bố mới được đưa báo cáo lên trang.

```mermaid
flowchart TD
  A["Chủ động nạp mẫu hoặc chọn tệp thử"] --> B["Kiểm số lượng trước snapshot"]
  B -->|"Không đạt"| C["Báo COUNT và không tạo reader"]
  B -->|"Đạt"| D["Kiểm Blob cùng realm và size từng mục"]
  D -->|"Không đạt"| E["Báo TYPE hoặc ITEM_SIZE"]
  D -->|"Đạt"| F["Cộng ngân sách toàn lượt"]
  F -->|"Vượt cận"| G["Báo BATCH_SIZE và không đọc"]
  F -->|"Trong cận"| H["Giữ snapshot và chờ bấm đọc"]
  H --> I["Tạo generation và controller của lượt"]
  I --> J["Đọc tuần tự bằng FileReader"]
  J -->|"Lỗi hoặc hủy"| K["Từ chối lượt và bỏ kết quả dở dang"]
  J -->|"load"| L["Kiểm ArrayBuffer và byteLength"]
  L -->|"Sai hợp đồng"| K
  L -->|"Đúng hợp đồng"| M["Giải mã UTF-8 fatal"]
  M -->|"Không giải mã được"| K
  M -->|"Giải mã được"| N["Tạo preview có giới hạn code point"]
  N --> O["Thu báo cáo của mọi mục"]
  O --> P["Kiểm signal và quyền công bố"]
  Q["Đổi lựa chọn hoặc bỏ lựa chọn"] --> R["Tăng generation trước khi abort"]
  R --> P
  S["Bấm dừng"] -->|"abort signal"| K
  P -->|"Không còn quyền"| K
  P -->|"Còn quyền"| T["Công bố bằng textContent rồi dọn trạng thái"]
```

Các cận byte và số lượng là chính sách của phòng thử, không phải giới hạn chuẩn của File API. Tương tự, nguyên lượt và preview 240 code point là lựa chọn sản phẩm; có thể đổi chúng trong một thiết kế khác nhưng phải đổi hợp đồng và phép thử tương ứng.

## 4. Chọn đường đọc và hợp đồng giải mã

### 4.1. Phương thức Promise của Blob

Với một Blob nhỏ đã kiểm tra, đường đọc ngắn có thể là:

```javascript
async function readSmallUTF8(blob) {
  const MAX_BYTES = 32 * 1024;
  if (!(blob instanceof Blob)) throw new TypeError("Cần Blob cùng realm");
  if (blob.size > MAX_BYTES) throw new RangeError("Vượt ngân sách byte");

  const buffer = await blob.arrayBuffer();
  if (buffer.byteLength !== blob.size) {
    throw new Error("Kết quả không khớp hợp đồng đọc");
  }
  return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
}
```

`blob.text()` tiện khi hợp đồng là văn bản UTF-8 và chấp nhận cách thay thế byte không hợp lệ của phương thức đó. Nó không nhận nhãn encoding từ bạn; nhãn `charset` trong MIME không biến thành lựa chọn bộ giải mã tự động cho lời gọi này. Trong bài, yêu cầu từ chối dữ liệu không phải UTF-8 hợp lệ khiến đường `arrayBuffer()` rồi `TextDecoder(..., { fatal: true })` rõ hơn.

Nếu ứng dụng biết dữ liệu có bảng mã khác, hãy ghi đúng hợp đồng và chọn decoder được hỗ trợ cho bảng mã đó. Không thử hàng loạt bảng mã rồi coi chuỗi nhìn “có vẻ đúng” là xác nhận định dạng.

[WHATWG Encoding — TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder) mô tả nhãn encoding và chế độ lỗi. Ở đây, `fatal` chỉ là chính sách giải mã, không phải xác minh nghiệp vụ hay chứng nhận an toàn.

### 4.2. Promise không mặc nhiên có thao tác dừng vật lý

`Blob.text()` và `Blob.arrayBuffer()` không nhận `AbortSignal`. Bọc chúng trong `Promise.race()` có thể làm caller ngừng chờ, nhưng không tạo ra một API hủy thao tác đọc bên dưới.

Nếu chỉ dùng phương thức Promise, bạn vẫn phải thu hồi quyền hiển thị kết quả khi người dùng đổi lựa chọn. Tuy vậy cần nói đúng: kết quả bị bỏ qua khác với thao tác I/O đã bị yêu cầu dừng.

Phòng thử dùng `FileReader.readAsArrayBuffer()` trong một adapter nhỏ để có thể nối `AbortSignal` của controller với `FileReader.abort()`. Không phải vì FileReader là cách duy nhất hay luôn nhanh hơn; đây là lựa chọn để nhìn được ranh giới hủy và dọn sự kiện trong cùng bài.

### 4.3. Không dùng loadend như chứng cứ thành công

FileReader có đường thành công, lỗi và hủy. Hàm adapter dưới đây chỉ resolve ở `load`, reject ở `error` hoặc `abort`, sau đó gỡ listener. Không resolve ở `loadend`, vì sự kiện kết thúc một lượt không đồng nghĩa với dữ liệu đã đọc thành công.

Không tái sử dụng một FileReader đang bận để đọc mục kế tiếp. Mỗi lượt đọc trong demo có một instance riêng; cả batch được xử lý tuần tự. Cách này không chứng minh đọc song song là sai, mà làm quyền sở hữu của ví dụ nhỏ đủ rõ để kiểm thử.

## 5. Ví dụ hoàn chỉnh: phòng đọc văn bản cục bộ

Tình huống xuyên suốt là xem trước tối đa ba ghi chú nhỏ trước khi quyết định có dùng chúng trong ứng dụng hay không. Đầu vào mặc định do mã tạo; người học chọn một kịch bản, kiểm tra metadata, chủ động bấm đọc và đối chiếu báo cáo. Đầu ra chỉ là tên, số byte, đơn vị mã UTF-16 và preview trong trang, không phải thao tác nhập dữ liệu vào hệ thống hay chứng nhận tệp.

### 5.1. Dữ kiện, thao tác và kết quả cần đạt

Lưu toàn bộ khối dưới đây thành một tệp HTML của riêng bạn rồi mở nó. Đừng chọn tài liệu cá nhân để bắt đầu. Giữ “Văn bản hợp lệ”, bấm **Nạp mẫu**, sau đó **Đọc lựa chọn**.

Kết quả cần thấy:

- Một mục tên `lich-hoc.txt`, hiển thị kích thước byte thực tế của mẫu.
- Nội dung xem trước có “Lớp học” và “Số buổi: 3”, trong một chuỗi được escape bằng JSON để nhìn rõ xuống dòng.
- Trạng thái hoàn tất chỉ xuất hiện sau khi đọc và giải mã xong toàn bộ lựa chọn.
- Ca “Vượt từng mục” và “Vượt tổng” bị chặn từ metadata; không bắt đầu đọc.
- Ca “Byte không hợp lệ với UTF-8” qua kiểm tra kích thước nhưng thất bại ở giải mã, không bị gọi là lỗi kích thước.

Demo cần `Blob`, `File`, `FileReader`, `TextDecoder` và `AbortController`. Nó không có nhánh mạng, không có `form action`, không có nút upload và không dùng URL từ tên tệp. Nội dung chỉ đi vào `textContent`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>Phòng đọc File và Blob nhỏ</title>
  <style>
    body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; }
    button, select, input { font: inherit; margin: .25rem; }
    button { padding: .35rem .65rem; }
    :focus-visible { outline: 3px solid #075ca8; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      padding: .75rem; background: #edf2f6; color: #172331; }
    article { border-top: 1px solid #8796a6; margin-top: 1rem; }
    #status { min-height: 3.2em; }
  </style>
</head>
<body>
  <h1>Đọc dữ liệu nhỏ, tại chỗ</h1>
  <p id="policy">Tối đa 3 mục, 32 KiB mỗi mục, 48 KiB cả lượt.
    Dữ liệu chỉ được đọc trong trang này, không tải lên hoặc lưu lại.</p>
  <p>Hãy dùng mẫu có sẵn trước. Nếu chọn tệp riêng, chỉ chọn văn bản
    thử nghiệm không nhạy cảm do bạn chủ động cung cấp.</p>
  <label for="scenario">Dữ kiện tổng hợp</label>
  <select id="scenario">
    <option value="valid">Văn bản hợp lệ</option>
    <option value="empty">Tệp rỗng</option>
    <option value="bad-utf8">Byte không hợp lệ với UTF-8</option>
    <option value="too-large">Vượt từng mục đúng 1 byte</option>
    <option value="total-large">Vượt tổng đúng 3 byte</option>
    <option value="too-many">Bốn mục nhỏ</option>
  </select>
  <button id="sample" type="button">Nạp mẫu</button>
  <p>
    <label for="picker">Hoặc chọn tệp văn bản thử nghiệm</label>
    <input id="picker" type="file" multiple accept="text/plain,.txt"
      aria-describedby="policy">
  </p>
  <button id="read" type="button">Đọc lựa chọn</button>
  <button id="stop" type="button" disabled>Dừng lượt đọc</button>
  <button id="clear" type="button">Bỏ lựa chọn và kết quả</button>
  <button id="test" type="button">Chạy tự kiểm dữ liệu tổng hợp</button>
  <button id="dispose" type="button">Đóng phòng thử</button>
  <p id="status" role="status" aria-live="polite"></p>
  <pre id="metadata" aria-label="Metadata lựa chọn"></pre>
  <section id="results" aria-label="Kết quả đọc"></section>
<script>
"use strict";
(() => {
  const LIMITS = Object.freeze({
    maxFiles: 3,
    maxEach: 32 * 1024,
    maxBatch: 48 * 1024,
    previewPoints: 240
  });
  class ReadFault extends Error {
    constructor(code) {
      super(code);
      this.name = "ReadFault";
      this.code = code;
    }
  }
  const fault = code => new ReadFault(code);
  const messages = Object.freeze({
    COUNT: "Cần từ 1 đến 3 mục; chưa đọc nội dung.",
    TYPE: "Lựa chọn phải gồm File hoặc Blob của trang này.",
    ITEM_SIZE: "Có mục vượt 32.768 byte; chưa đọc nội dung.",
    BATCH_SIZE: "Tổng vượt 49.152 byte; chưa đọc nội dung.",
    READ: "Không đọc được dữ liệu; chưa kết luận nguyên nhân bên ngoài.",
    RESULT: "Kết quả đọc không khớp hợp đồng ArrayBuffer và số byte.",
    UTF8: "Byte đã đọc không giải mã được theo UTF-8 nghiêm ngặt.",
    ABORTED: "Đã dừng lượt đọc; không công bố kết quả dở dang.",
    OTHER: "Không hoàn tất phòng thử; không tự thử lại."
  });
  function describe(error) {
    return messages[error instanceof ReadFault ? error.code : "OTHER"]
      || messages.OTHER;
  }
  function assertLive(signal) {
    if (signal && signal.aborted) throw fault("ABORTED");
  }
  function snapshotList(source) {
    if (!source || !Number.isSafeInteger(source.length)
        || source.length < 1 || source.length > LIMITS.maxFiles) {
      throw fault("COUNT");
    }
    return Array.from(source);
  }
  function inspectBatch(list) {
    if (!Array.isArray(list) || list.length < 1
        || list.length > LIMITS.maxFiles) throw fault("COUNT");
    let total = 0;
    const items = list.map((blob, index) => {
      if (!(blob instanceof Blob)) throw fault("TYPE");
      const size = blob.size;
      if (!Number.isSafeInteger(size) || size < 0
          || size > LIMITS.maxEach) throw fault("ITEM_SIZE");
      total += size;
      if (total > LIMITS.maxBatch) throw fault("BATCH_SIZE");
      return Object.freeze({
        blob,
        name: blob instanceof File ? blob.name : `blob-${index + 1}`,
        mime: blob.type || "(không có nhãn MIME)",
        size
      });
    });
    return Object.freeze({ items: Object.freeze(items), total });
  }
  function readArrayBuffer(blob, signal, Reader = FileReader) {
    // Kiểm tra trước cả constructor của reader và trước readAsArrayBuffer.
    try {
      inspectBatch([blob]);
      assertLive(signal);
    } catch (error) {
      return Promise.reject(error);
    }
    return new Promise((resolve, reject) => {
      let reader;
      let settled = false;
      function cleanup() {
        if (reader) {
          reader.removeEventListener("load", onLoad);
          reader.removeEventListener("error", onError);
          reader.removeEventListener("abort", onAbort);
        }
        if (signal) signal.removeEventListener("abort", onSignalAbort);
      }
      function finish(ok, value) {
        if (settled) return;
        settled = true;
        cleanup();
        if (ok) resolve(value);
        else reject(value);
      }
      function onLoad() {
        const value = reader.result;
        if (!(value instanceof ArrayBuffer) || value.byteLength !== blob.size) {
          finish(false, fault("RESULT"));
          return;
        }
        finish(true, value);
      }
      function onError() { finish(false, fault("READ")); }
      function onAbort() { finish(false, fault("ABORTED")); }
      function onSignalAbort() {
        try {
          if (reader && reader.readyState === 1) reader.abort();
        } finally {
          finish(false, fault("ABORTED"));
        }
      }
      try {
        reader = new Reader();
        reader.addEventListener("load", onLoad);
        reader.addEventListener("error", onError);
        reader.addEventListener("abort", onAbort);
        if (signal) signal.addEventListener("abort", onSignalAbort, { once: true });
        if (signal && signal.aborted) {
          onSignalAbort();
          return;
        }
        reader.readAsArrayBuffer(blob);
      } catch {
        finish(false, fault("READ"));
      }
    });
  }
  function decodeUTF8(buffer) {
    try {
      return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
    } catch {
      throw fault("UTF8");
    }
  }
  function previewText(text) {
    let short = "";
    let points = 0;
    for (const point of text) {
      if (points === LIMITS.previewPoints) break;
      short += point;
      points += 1;
    }
    return JSON.stringify(short) + (short.length < text.length ? " …" : "");
  }
  async function readChecked(blob, signal, readBytes = readArrayBuffer) {
    inspectBatch([blob]);
    assertLive(signal);
    const buffer = await readBytes(blob, signal);
    assertLive(signal);
    if (!(buffer instanceof ArrayBuffer) || buffer.byteLength !== blob.size) {
      throw fault("RESULT");
    }
    const text = decodeUTF8(buffer);
    return Object.freeze({
      bytes: buffer.byteLength,
      utf16Units: text.length,
      preview: previewText(text)
    });
  }
  function smallFile(parts, name, type = "text/plain") {
    return new File(parts, name, { type, lastModified: 0 });
  }
  function makeSamples(kind) {
    switch (kind) {
      case "valid":
        return [smallFile(["Lớp học\nSố buổi: 3\n"], "lich-hoc.txt")];
      case "empty":
        return [smallFile([], "rong.txt", "")];
      case "bad-utf8":
        return [smallFile([new Uint8Array([0xc3, 0x28])], "ma-hoa.txt")];
      case "too-large":
        return [smallFile([new Uint8Array(LIMITS.maxEach + 1)], "vuot-muc.txt")];
      case "total-large":
        return [1, 2, 3].map(n =>
          smallFile([new Uint8Array(16 * 1024 + 1)], `tong-${n}.txt`));
      case "too-many":
        return [1, 2, 3, 4].map(n => smallFile(["a"], `muc-${n}.txt`));
      default:
        throw fault("TYPE");
    }
  }
  async function runSelfChecks() {
    let passed = 0;
    function check(value, label) {
      if (!value) throw new Error(`Tự kiểm thất bại: ${label}`);
      passed += 1;
    }
    function throws(code, fn) {
      try { fn(); } catch (error) {
        check(error instanceof ReadFault && error.code === code, code);
        return;
      }
      throw new Error(`Thiếu lỗi ${code}`);
    }
    async function rejects(code, fn) {
      try { await fn(); } catch (error) {
        check(error instanceof ReadFault && error.code === code, code);
        return;
      }
      throw new Error(`Thiếu rejection ${code}`);
    }
    const plain = new Blob(["Việt Nam"]);
    check(plain.size === new TextEncoder().encode("Việt Nam").length, "byte UTF-8");
    check(plain.size > "Việt Nam".length, "khác đơn vị UTF-16");
    check(makeSamples("valid")[0] instanceof Blob, "File là Blob");
    check(inspectBatch(makeSamples("empty")).total === 0, "rỗng được phép");
    check(inspectBatch([new Blob([new Uint8Array(32768)])]).total === 32768,
      "cận từng mục");
    throws("ITEM_SIZE", () => inspectBatch(makeSamples("too-large")));
    throws("COUNT", () => inspectBatch([]));
    throws("COUNT", () => snapshotList(makeSamples("too-many")));
    throws("TYPE", () => inspectBatch([{ size: 1, name: "khong-phai-blob" }]));
    check(inspectBatch([new Blob([new Uint8Array(24576)]),
      new Blob([new Uint8Array(24576)])]).total === 49152, "cận tổng");
    throws("BATCH_SIZE", () => inspectBatch(makeSamples("total-large")));
    check(inspectBatch([plain]).items[0].mime === "(không có nhãn MIME)",
      "MIME rỗng");
    let calls = 0;
    const localRead = async blob => { calls += 1; return blob.arrayBuffer(); };
    await rejects("ITEM_SIZE", () => readChecked(makeSamples("too-large")[0],
      undefined, localRead));
    check(calls === 0, "chặn trước reader");
    const aborted = new AbortController();
    aborted.abort();
    await rejects("ABORTED", () => readChecked(plain, aborted.signal, localRead));
    check(calls === 0, "signal đã hủy không đọc");
    const good = await readChecked(plain, undefined, localRead);
    check(good.bytes === plain.size && good.preview === '"Việt Nam"', "đọc hợp lệ");
    check(good.utf16Units === "Việt Nam".length, "nhãn UTF-16");
    const empty = await readChecked(new Blob([]), undefined, localRead);
    check(empty.bytes === 0 && empty.preview === '""', "đọc rỗng");
    await rejects("UTF8", () => readChecked(makeSamples("bad-utf8")[0],
      undefined, localRead));
    await rejects("RESULT", () => readChecked(plain, undefined,
      async () => new ArrayBuffer(0)));
    const cut = new Blob(["ệ"]).slice(0, 1);
    throws("UTF8", () => decodeUTF8(new Uint8Array([0xe1]).buffer));
    check(cut.size === 1 && cut.type === "", "slice theo byte và không tự giữ type");
    const points = previewText("😀".repeat(241));
    check(points.endsWith(" …") && !points.includes("\\ud83d"), "preview không cắt surrogate");
    check(Object.isFrozen(inspectBatch([plain]).items), "metadata snapshot");
    return Object.freeze({ passed, scope: "Blob/decoder/guard, không native FileReader/UI" });
  }

  const byId = id => document.getElementById(id);
  const ui = Object.fromEntries(["scenario", "sample", "picker", "read", "stop",
    "clear", "test", "dispose", "status", "metadata", "results"].map(id => [id, byId(id)]));
  let selected = [];
  let generation = 0;
  let active = null;
  let testing = false;
  let disposed = false;
  function controls() {
    ui.read.disabled = disposed || testing || active !== null || selected.length === 0;
    ui.stop.disabled = disposed || active === null || active.controller.signal.aborted;
    for (const key of ["sample", "picker", "scenario", "clear", "test"]) {
      ui[key].disabled = disposed || testing;
    }
    ui.test.disabled = disposed || testing || active !== null;
    ui.dispose.disabled = disposed;
  }
  function owns(job) {
    return !disposed && active === job && generation === job.generation;
  }
  function choose(source, label) {
    if (disposed || testing) return;
    generation += 1;
    if (active) active.controller.abort();
    ui.results.replaceChildren();
    selected = [];
    ui.metadata.textContent = "";
    try {
      const snapshot = snapshotList(source);
      const info = inspectBatch(snapshot);
      selected = snapshot;
      ui.metadata.textContent = [label, `Tổng ${info.total} byte`,
        ...info.items.map(item => `${item.name}: ${item.size} byte; ${item.mime}`)].join("\n");
      ui.status.textContent = active
        ? "Lựa chọn mới đã kiểm tra; đợi lượt cũ dừng trước khi đọc."
        : "Lựa chọn đã qua ngân sách metadata; chưa đọc nội dung.";
    } catch (error) {
      ui.status.textContent = describe(error);
    }
    controls();
  }
  function showResults(info, reports) {
    const nodes = reports.map((report, index) => {
      const article = document.createElement("article");
      const heading = document.createElement("h2");
      heading.textContent = info.items[index].name;
      const meta = document.createElement("p");
      meta.textContent = `${report.bytes} byte; ${report.utf16Units} đơn vị mã UTF-16.`;
      const pre = document.createElement("pre");
      pre.textContent = report.preview;
      article.append(heading, meta, pre);
      return article;
    });
    ui.results.replaceChildren(...nodes);
  }
  async function start() {
    if (disposed || testing || active) return;
    let info;
    try { info = inspectBatch(selected); }
    catch (error) { ui.status.textContent = describe(error); return; }
    const job = { generation, controller: new AbortController() };
    active = job;
    ui.results.replaceChildren();
    ui.status.textContent = "Đang đọc tuần tự; chưa công bố kết quả.";
    controls();
    try {
      const reports = [];
      for (const item of info.items) {
        reports.push(await readChecked(item.blob, job.controller.signal));
      }
      assertLive(job.controller.signal);
      if (!owns(job)) return;
      showResults(info, reports);
      ui.status.textContent = `Hoàn tất ${reports.length} mục, ${info.total} byte; không gửi dữ liệu.`;
    } catch (error) {
      if (owns(job)) {
        ui.results.replaceChildren();
        ui.status.textContent = describe(error);
      }
    } finally {
      if (active === job) active = null;
      controls();
    }
  }
  function stop() {
    if (disposed || !active) return;
    active.controller.abort();
    ui.status.textContent = "Đã yêu cầu dừng; đợi tác vụ hoàn tất dọn dẹp.";
    controls();
  }
  function clear() {
    if (disposed || testing) return;
    generation += 1;
    if (active) active.controller.abort();
    selected = [];
    ui.picker.value = "";
    ui.results.replaceChildren();
    ui.metadata.textContent = "";
    ui.status.textContent = "Đã bỏ tham chiếu lựa chọn và xóa kết quả trên trang.";
    controls();
  }
  async function test() {
    if (disposed || testing || active) return;
    testing = true;
    ui.status.textContent = "Đang tự kiểm dữ kiện tổng hợp, không đọc tệp đã chọn.";
    controls();
    try {
      const report = await runSelfChecks();
      if (!disposed) ui.status.textContent = `Đạt ${report.passed} điều kiện. ${report.scope}.`;
    } catch {
      if (!disposed) ui.status.textContent = "Tự kiểm chưa đạt; không nhận là đã thử trình duyệt.";
    } finally {
      testing = false;
      controls();
    }
  }
  function dispose() {
    if (disposed) return;
    disposed = true;
    generation += 1;
    if (active) active.controller.abort();
    selected = [];
    ui.picker.value = "";
    ui.results.replaceChildren();
    ui.metadata.textContent = "";
    ui.sample.removeEventListener("click", onSample);
    ui.picker.removeEventListener("change", onPick);
    ui.read.removeEventListener("click", start);
    ui.stop.removeEventListener("click", stop);
    ui.clear.removeEventListener("click", clear);
    ui.test.removeEventListener("click", test);
    ui.dispose.removeEventListener("click", dispose);
    ui.status.textContent = "Phòng thử đã đóng. Tải lại trang để bắt đầu phiên mới.";
    controls();
  }
  function onSample() {
    if (disposed || testing) return;
    try { choose(makeSamples(ui.scenario.value), "Dữ kiện tổng hợp"); }
    catch (error) { ui.status.textContent = describe(error); }
  }
  function onPick() {
    if (disposed || testing) return;
    if (ui.picker.files.length === 0) {
      clear();
      return;
    }
    choose(ui.picker.files, "Tệp do người học chủ động chọn");
  }
  ui.sample.addEventListener("click", onSample);
  ui.picker.addEventListener("change", onPick);
  ui.read.addEventListener("click", start);
  ui.stop.addEventListener("click", stop);
  ui.clear.addEventListener("click", clear);
  ui.test.addEventListener("click", test);
  ui.dispose.addEventListener("click", dispose);
  Object.defineProperty(window, "fileReadingLab", { configurable: true,
    value: Object.freeze({ LIMITS, ReadFault, snapshotList, inspectBatch,
      readArrayBuffer, decodeUTF8, previewText, readChecked, makeSamples, runSelfChecks }) });
  onSample();
})();
</script>
</body>
</html>
```

### 5.2. Vì sao có hai lần kiểm tra kích thước?

Lần thứ nhất ở `choose()` giúp báo sớm, trước khi người dùng bấm đọc. Lần thứ hai ở `start()` và `readChecked()` bảo vệ ranh giới thực thi: một hàm không nên tin rằng mọi caller đã đi qua đúng giao diện.

Đây không phải đọc metadata từ ổ đĩa nhiều lần theo một API riêng. Ta đang hỏi thuộc tính của đối tượng Blob đã được cung cấp. Hai lớp kiểm tra làm hợp đồng của từng hàm rõ hơn; chúng không chứng minh nội dung sẽ đọc thành công.

`readArrayBuffer()` còn tự kiểm tra trước `new Reader()`. Nhờ đó có thể kiểm thử rằng mục quá lớn không chỉ bị chặn trước `readAsArrayBuffer`, mà còn chưa khởi tạo reader. Không cần tạo một tệp thật lớn để chứng minh điều này: ca tổng hợp chỉ vượt cận 32 KiB đúng một byte.

### 5.3. Vì sao không công bố từng mục ngay khi đọc xong?

Phòng thử chọn chính sách nguyên lượt: tất cả metadata hợp lệ, tất cả dữ liệu đọc được, tất cả giải mã được thì mới hiện báo cáo. Nếu mục thứ hai không phải UTF-8, giao diện không giữ mục đầu thành công bên cạnh thông báo “không hoàn tất” thiếu ngữ cảnh.

Một ứng dụng nhập nhiều tài liệu có thể chọn thành công từng mục, nhưng phải thiết kế hình dạng kết quả khác: mỗi mục có trạng thái riêng, tổng kết thành công/thất bại và cách thử lại rõ ràng. Không âm thầm đổi chính sách nguyên lượt bằng cách thêm `catch` trả chuỗi rỗng trong vòng lặp.

### 5.4. Vì sao vẫn cần generation khi đã abort reader?

`abort()` là yêu cầu tới tác vụ đọc; `generation` là quyền sửa giao diện. Nếu người dùng nạp lựa chọn mới, controller tăng generation trước khi yêu cầu dừng lượt cũ. Dù một adapter kiểm thử không hợp tác hoặc Promise đã sắp hoàn tất, lượt cũ không còn quyền công bố.

Trong bản native, mỗi đọc có giới hạn byte nhỏ. Controller cũng giữ `active` tới `finally`; không mở một lượt đọc thứ hai chỉ vì vừa gửi lệnh hủy. Thứ tự này giới hạn việc chồng tác vụ trong chính trang, nhưng không phải phép đo mức dùng bộ nhớ thực.

### 5.5. Vì sao báo cáo không in error.message gốc?

Lỗi FileReader của môi trường và lỗi giải mã được ánh xạ sang mã nhỏ có chủ ý. Phòng thử không đưa đường dẫn, nội dung thô, stack hay ngoại lệ bất kỳ lên trang. Mã `READ` chỉ nói thao tác không hoàn tất, không phỏng đoán thiết bị hỏng hoặc quyền bị thu hồi.

Tên tệp và phần xem trước vẫn là thông tin mà trang nhìn thấy. Bạn phải tự quyết định mức hiển thị phù hợp nếu ứng dụng thực tế liên quan đến dữ liệu riêng tư. Trong bài, chỉ nên chọn tài liệu thử không nhạy cảm; các dữ kiện mặc định đủ để học mà không cần truy cập tệp người dùng.

### 5.6. Nút “Bỏ lựa chọn” không phải xóa an toàn dữ liệu

Nút này bỏ tham chiếu do ứng dụng giữ và xóa nội dung khỏi DOM. Nó không xóa tệp gốc, không hứa ghi đè bộ nhớ và không chứng minh engine đã thu gom mọi bản sao ngay lập tức.

`dispose()` là kết thúc phòng thử bằng thao tác chủ động. Sau đó các nút bị vô hiệu hóa và listener ứng dụng bị gỡ; muốn dùng lại phải tải lại trang. Bài không dùng nút này để chứng minh hành vi đóng tab, điều hướng, bfcache hoặc vòng đời component ngoài demo.

## 6. Slice và xem trước: hai ngân sách khác nhau

Một nhu cầu khác là đọc vài byte đầu của Blob lớn để làm phần xem trước. `slice(start, end)` chọn khoảng byte với cận cuối không lấy; nó không hiểu ký tự, dòng hay bản ghi.

```javascript
const whole = new Blob(["ệ"], { type: "text/plain" });
const firstByte = whole.slice(0, 1);

console.log(firstByte.size); // 1
console.log(firstByte.type); // "" vì không truyền contentType mới

const bytes = await firstByte.arrayBuffer();
try {
  console.log(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
} catch {
  console.log("Đã cắt giữa ký tự UTF-8; đây không phải toàn bộ tài liệu.");
}
```

Đây là ví dụ byte nhỏ, không phải khuyến nghị đọc mọi tệp lớn bằng `slice` rồi tuyên bố tệp đã được kiểm tra. Cắt 1 KiB đầu và không thấy lỗi không xác nhận phần còn lại. Với định dạng có cấu trúc, cả header, body, checksum hoặc quan hệ nhiều phần còn cần hợp đồng riêng.

Có hai bài toán khác nhau:

- **Nhận cả tài liệu nhỏ:** kiểm tra kích thước toàn bộ, đọc toàn bộ rồi xác minh kết quả; phòng thử chọn cách này.
- **Xem trước một phần:** giới hạn khoảng byte, báo rõ là một phần, giải mã có trạng thái nếu cần và không gọi kết quả là toàn bộ tài liệu.

Không tăng giới hạn từ 32 KiB lên vài GiB chỉ vì mã vẫn dùng `await`. Bất đồng bộ không làm biến mất ArrayBuffer, chuỗi và công việc phân tích đồng bộ sau khi đọc. Xử lý tệp lớn cần thiết kế theo luồng, giới hạn đầu ra, hủy và có thể chuyển công việc nặng sang worker; đó là một hợp đồng khác.

## 7. Hành trình kiểm tra có thể tự đối chiếu

Mỗi hàng bắt đầu từ một bản HTML mới hoặc bấm **Bỏ lựa chọn** rồi nạp lại dữ kiện được chỉ định. Không cộng dồn các ca.

| Dữ kiện / thao tác | Ranh giới cần quan sát | Kết quả theo hợp đồng |
| --- | --- | --- |
| Nạp văn bản hợp lệ rồi đọc | Metadata → bytes → UTF-8 → UI | Một báo cáo có tên và xem trước đúng |
| Nạp tệp rỗng rồi đọc | Rỗng có phải lỗi không? | Hoàn tất 0 byte, xem trước `""` |
| Nạp byte không hợp lệ UTF-8 | Metadata hợp lệ, decoder từ chối | Thông báo UTF8, không có báo cáo thành công |
| Nạp mục 32.769 byte | Chặn từng mục trước reader | ITEM_SIZE; chưa đọc nội dung |
| Nạp ba mục 16.385 byte | Mỗi mục hợp lệ, tổng vượt | BATCH_SIZE; chưa đọc nội dung |
| Nạp bốn mục 1 byte | Kiểm tra số lượng trước snapshot | COUNT; không nhận ba mục đầu lặng lẽ |
| Đọc rồi đổi mẫu | Thu hồi quyền công bố | Lượt cũ không hiện dưới metadata mới |
| Đọc rồi bấm dừng | Signal và finally | Không hiện kết quả dở dang; điều khiển được phục hồi |
| Bấm đóng phòng thử hai lần | Cleanup idempotent | Không đọc mới; không phát sinh hành vi thêm |
| Chạy tự kiểm | Phân biệt lớp bằng chứng | 25 điều kiện của Blob/decoder/guard, không tuyên bố native FileReader/UI |

Với tệp rất nhỏ, thao tác đọc có thể hoàn tất trước khi bạn kịp bấm Dừng. Việc không bắt được đúng thời điểm bằng tay không chứng minh đường hủy đúng hoặc sai. Để kiểm tra cuộc đua, dùng một reader giả có quyền điều khiển lúc hoàn tất trong harness; sau đó thử native FileReader riêng trên trình duyệt mục tiêu nếu cần kết luận về nền tảng.

### Tự kiểm không phải chứng nhận tất cả hành vi

Nút tự kiểm cố ý tiêm một hàm đọc bằng `blob.arrayBuffer()` cho dữ kiện tổng hợp. Nó kiểm tra ngân sách, giải mã và hợp đồng kết quả, không kiểm tra FileReader native. Bản kiểm thử sâu hơn có thể tiêm lớp reader giả vào `readArrayBuffer(blob, signal, Reader)` để kiểm tra listener và đường hủy.

Nếu một test dùng Node-native Blob nhưng FileReader giả và DOM giả, hãy ghi đúng cả ba. Gọi toàn bộ là “đã test trên browser” sẽ làm người đọc hiểu sai điều đã được chứng minh.

## Lỗi thường gặp và cách sửa

### Lỗi 1. Đọc xong rồi mới xem size

Biểu hiện: mục quá lớn vẫn làm trang chờ, rồi mới hiện “vượt giới hạn”. Nguyên nhân: lời gọi `arrayBuffer()` hoặc FileReader xảy ra trước điều kiện ngân sách. Cách sửa: preflight ở ranh giới đọc, kiểm thử bằng spy rằng reader không được tạo/gọi cho mục bị từ chối.

### Lỗi 2. Gọi 32 KB nhưng dùng hai cách tính

Biểu hiện: tệp đúng cận bị nhận ở màn hình này nhưng bị từ chối ở màn hình khác. Nguyên nhân: nơi dùng 32.000 byte, nơi dùng `32 * 1024`, hoặc nơi làm tròn trước khi so sánh. Cách sửa: một hằng byte nguyên, ghi KiB cho bội 1.024 và định nghĩa rõ cận bằng được phép.

### Lỗi 3. Dùng tên hoặc MIME để bỏ qua kiểm tra nội dung

Biểu hiện: mục `.txt` hoặc `text/plain` được xem là tài liệu hợp lệ ngay sau chọn. Nguyên nhân: metadata bị dùng thay hợp đồng đọc và giải mã. Cách sửa: dùng metadata làm nhãn/hướng dẫn; giữ các lớp size, read, decoder và nghiệp vụ riêng.

### Lỗi 4. Coi accept là rào kiểm tra bắt buộc

Biểu hiện: code không kiểm tra dữ kiện vì picker đã có `accept`. Nguyên nhân: gợi ý chọn tệp của HTML bị nhầm thành xác minh. Cách sửa: luôn kiểm tra ở ranh giới xử lý và không giả định cùng một giao diện chọn tệp trên mọi môi trường. [WHATWG HTML — File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file))

### Lỗi 5. Dùng text.length làm kích thước tệp

Biểu hiện: văn bản có dấu được tính nhỏ hơn số byte thật. Nguyên nhân: code unit UTF-16 và byte bị nhập làm một. Cách sửa: dùng `Blob.size` trước đọc; khi báo cáo chuỗi, gắn tên đơn vị chính xác.

### Lỗi 6. Đổi lựa chọn nhưng chỉ đổi nhãn

Biểu hiện: metadata ghi tệp mới, xem trước lại là nội dung lượt cũ. Nguyên nhân: callback bất đồng bộ không kiểm tra generation/identity. Cách sửa: thu hồi quyền trước khi abort và kiểm tra quyền sau `await`, trước công bố.

### Lỗi 7. Resolve ở loadend

Biểu hiện: thao tác hủy vẫn đi qua nhánh “thành công” hoặc báo cáo dùng `result: null`. Nguyên nhân: sự kiện kết thúc được coi là sự kiện đọc thành công. Cách sửa: chọn `load` cho resolve, `error`/`abort` cho reject và cleanup dùng một đường idempotent.

### Lỗi 8. Đặt nhãn hủy cho Promise.race

Biểu hiện: UI nói “đã hủy đọc” nhưng tác vụ gốc vẫn đang hoàn tất. Nguyên nhân: race chỉ đổi Promise mà caller đang chờ. Cách sửa: nếu cần hủy FileReader, nối signal vào `abort()`; nếu chỉ bỏ kết quả, nói đúng điều đó.

### Lỗi 9. Đọc một prefix rồi công bố như toàn bộ

Biểu hiện: tài liệu dài chỉ hiện phần đầu nhưng báo “đã kiểm tra tệp”. Nguyên nhân: khoảng slice bị quên trong hình dạng báo cáo. Cách sửa: lưu riêng cờ `truncated` hoặc phạm vi byte đã đọc và không khẳng định phần chưa đọc.

### Lỗi 10. Hiện nội dung bằng innerHTML

Biểu hiện: nội dung văn bản bị hiểu là markup, không còn là bản xem trước nguyên nghĩa. Nguyên nhân: lớp hiển thị chọn sai cách đưa chuỗi vào DOM. Cách sửa: dùng `textContent`; bài không cần hiển thị HTML do tệp cung cấp hoặc chạy nội dung đó.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc, không cộng dồn thay đổi. Chỉ dùng dữ kiện tổng hợp nhỏ. Không tăng giới hạn để thử mức chịu tải hoặc chọn tài liệu nhạy cảm.

### Bài 1. Viết bảng ngân sách trước khi chạy

Với đúng giới hạn 3 mục, 32.768 byte mỗi mục và 49.152 byte cả lượt, dự đoán kết quả của:

1. Một Blob 32.768 byte.
2. Một Blob 32.769 byte.
3. Hai Blob, mỗi Blob 24.576 byte.
4. Ba Blob, mỗi Blob 16.385 byte.
5. Bốn Blob, mỗi Blob 1 byte.
6. Một Blob rỗng có MIME rỗng.

Ghi rõ mục nào bị chặn trước tác vụ đọc và mục nào mới chỉ “qua metadata”, chưa có kết luận giải mã.

### Bài 2. Chứng minh ngân sách bảo vệ ranh giới đọc

Dùng `fileReadingLab.readChecked` và một hàm đọc tiêm có bộ đếm. Chứng minh hai điều:

- Mục 32.769 byte bị từ chối mà bộ đếm bằng 0.
- Mục `new Blob(["abc"])` làm bộ đếm tăng đúng một lần, kết quả báo 3 byte.

Không dùng hàm đọc để sửa Blob hoặc đọc tệp thật. Đáp án phải bắt lỗi đúng mã, không chỉ kiểm tra “có lỗi”.

### Bài 3. Tách “đã đọc byte” khỏi “đã hiểu văn bản”

Tạo một Blob từ `Uint8Array([0xc3, 0x28])` và một Blob từ chuỗi `"á"`. Với cùng một hàm đọc cục bộ, dự đoán:

- Mỗi Blob có qua ngân sách không?
- Trường hợp nào bị `UTF8`?
- Trường hợp hợp lệ có bao nhiêu byte, bao nhiêu đơn vị mã UTF-16?

Sau đó giải thích vì sao gắn MIME `text/plain` cho Blob đầu không đổi kết quả của bộ giải mã.

### Bài 4. Kiểm tra hủy trước khi tạo reader

Viết một lớp reader giả mà constructor chỉ tăng biến `made`; không cần cài phương thức đọc vì nó không được tạo trong ca này. Abort controller trước, sau đó gọi `fileReadingLab.readArrayBuffer(new Blob(["a"]), signal, FakeReader)`.

Kết quả bắt buộc: mã `ABORTED`, `made === 0`. Lặp với Blob vượt giới hạn và signal chưa hủy: mã `ITEM_SIZE`, `made` vẫn bằng 0. Đây là kiểm thử guard, không phải kiểm thử native FileReader.

### Bài 5. Thiết kế báo cáo cho một phần dữ liệu

Một yêu cầu mới chỉ muốn xem tối đa 8 byte đầu của Blob. Không sửa giới hạn nhập toàn tài liệu của demo gốc. Trên giấy hoặc trong một hàm độc lập, thiết kế kết quả gồm:

- `sourceBytes`: kích thước Blob gốc.
- `readBytes`: số byte thực sự đọc ở prefix.
- `complete`: đã đọc hết nguồn hay chưa.
- `textStatus`: giải mã UTF-8 nghiêm ngặt thành công hoặc không hoàn chỉnh/không hợp lệ.

Đối chiếu ba nguồn: `new Blob(["abc"])`, `new Blob(["123456789"])` và `new Blob(["1234567ệ"])`. Không tự nối ký tự thay thế rồi coi prefix là văn bản nguyên vẹn. Nêu rõ vì sao phép thử này không xác nhận toàn bộ tệp 9 byte hoặc dài hơn.

### Đáp án và cách tự đối chiếu

<details>
<summary>Đáp án Bài 1</summary>

Một mục 32.768 byte qua metadata; một mục 32.769 byte bị `ITEM_SIZE`. Hai mục 24.576 byte có tổng đúng 49.152 byte nên qua metadata. Ba mục 16.385 byte có tổng 49.155 byte nên bị `BATCH_SIZE`. Bốn mục 1 byte bị `COUNT`. Blob rỗng qua metadata và trong hợp đồng của bài cũng giải mã thành chuỗi rỗng.

Các Blob chứa byte 0 do bạn tạo để tính cận có thể là UTF-8 hợp lệ nhưng không tự trở thành tài liệu nghiệp vụ phù hợp. Mục tiêu bảng là ngân sách, không phải phê duyệt mọi nội dung qua cận.

</details>

<details>
<summary>Đáp án Bài 2</summary>

Chạy trong Console của chính bản HTML thử nghiệm, không chứa dữ liệu người dùng:

```javascript
async function checkBudgetBeforeRead() {
  const lab = window.fileReadingLab;
  let calls = 0;
  const read = async blob => {
    calls += 1;
    return blob.arrayBuffer();
  };
  try {
    await lab.readChecked(new Blob([new Uint8Array(32769)]), undefined, read);
    throw new Error("Thiếu lỗi ITEM_SIZE");
  } catch (error) {
    if (error.code !== "ITEM_SIZE") throw error;
  }
  if (calls !== 0) throw new Error("Đã gọi reader trước guard");
  const result = await lab.readChecked(new Blob(["abc"]), undefined, read);
  if (calls !== 1 || result.bytes !== 3) throw new Error("Sai ca hợp lệ");
  return { calls, bytes: result.bytes };
}
```

Giá trị cần đối chiếu là `{ calls: 1, bytes: 3 }`. Phép thử này chứng minh ranh giới của `readChecked` với hàm đọc đã tiêm, không đo số lệnh đọc ổ đĩa của engine.

</details>

<details>
<summary>Đáp án Bài 3</summary>

Cả hai Blob qua ngân sách. Blob hai byte `c3 28` không giải mã được bằng UTF-8 nghiêm ngặt trong bài; nhãn MIME không sửa byte. Chuỗi `"á"` được Blob mã hóa thành 2 byte UTF-8 và có `.length === 1` ở JavaScript. Kết quả không nói rằng tất cả chữ có dấu đều 2 byte; ví dụ `"ệ"` cần số byte khác.

</details>

<details>
<summary>Đáp án Bài 4</summary>

```javascript
async function checkNoReaderBeforeGuard() {
  const lab = window.fileReadingLab;
  let made = 0;
  class FakeReader { constructor() { made += 1; } }
  const cancelled = new AbortController();
  cancelled.abort();
  for (const [blob, signal, code] of [
    [new Blob(["a"]), cancelled.signal, "ABORTED"],
    [new Blob([new Uint8Array(32769)]), undefined, "ITEM_SIZE"]
  ]) {
    try {
      await lab.readArrayBuffer(blob, signal, FakeReader);
      throw new Error(`Thiếu ${code}`);
    } catch (error) {
      if (error.code !== code) throw error;
    }
  }
  if (made !== 0) throw new Error("Reader đã bị tạo");
  return { made };
}
```

Không gọi kết quả này là “đã thử hủy FileReader trong lúc đang đọc”: không instance nào được tạo. Muốn kiểm tra đường đang bận, cần reader điều khiển được trạng thái/sự kiện và kiểm tra cleanup riêng, rồi kiểm thử native trình duyệt khi phạm vi yêu cầu điều đó.

</details>

<details>
<summary>Đáp án Bài 5</summary>

Đọc prefix 8 byte là một hợp đồng riêng, không thay quy tắc nhận toàn bộ của demo:

| Nguồn | sourceBytes | readBytes | complete | textStatus |
| --- | ---: | ---: | --- | --- |
| `"abc"` | 3 | 3 | true | Giải mã được |
| `"123456789"` | 9 | 8 | false | Prefix giải mã được, nguồn chưa được đọc hết |
| `"1234567ệ"` | 10 | 8 | false | Prefix kết thúc giữa UTF-8, không công bố như văn bản hoàn chỉnh |

Ngay cả dòng thứ hai có prefix hợp lệ, byte thứ chín vẫn chưa được đọc hoặc kiểm tra. Với dòng thứ ba, không thể phân biệt “prefix bị cắt” với mọi nguyên nhân byte không hợp lệ chỉ từ một thông báo decoder; ta biết lý do trong fixture vì tự tạo toàn bộ nguồn. Báo cáo thực tế cần giữ sự khác biệt giữa dữ kiện đã biết và nguyên nhân suy đoán.

Nếu muốn xem trước theo số ký tự mà không cắt encoding, cần một bộ giải mã có trạng thái và đọc thêm có giới hạn để hoàn tất ký tự, hoặc chấp nhận hiển thị báo cáo byte. Đừng tự động bỏ một số byte cuối tùy ý rồi tuyên bố chúng không cần thiết.

</details>

## Câu hỏi tự kiểm tra

Trả lời trước khi mở đáp án. Các câu độc lập và đều xét hợp đồng nhỏ, cục bộ của bài.

### Câu 1. Tệp có đuôi .txt và MIME text/plain đã đủ để nhận làm tài liệu chưa?

<details>
<summary>Đáp án Câu 1</summary>

Chưa. Tên, MIME và gợi ý `accept` không thay thế ngân sách, thao tác đọc, hợp đồng UTF-8 hoặc quy tắc nghiệp vụ. Một Blob có nhãn `text/plain` vẫn có thể chứa byte không giải mã được; dữ liệu giải mã được cũng chưa tự đáp ứng định dạng của ứng dụng.

</details>

### Câu 2. Vì sao kiểm cả từng mục lẫn tổng trước khi đọc mục đầu?

<details>
<summary>Đáp án Câu 2</summary>

Ba mục 16.385 byte đều dưới cận từng mục nhưng tổng 49.155 byte vượt cận cả lượt. Kiểm toàn bộ trước giúp từ chối nguyên lượt mà chưa tạo reader hoặc giữ kết quả dở dang. Tổng byte đầu vào không phải phép đo hay trần tuyệt đối cho bộ nhớ tab vì còn ArrayBuffer, chuỗi, DOM và chi phí engine.

</details>

### Câu 3. Khác nhau giữa Blob.text và arrayBuffer rồi TextDecoder fatal trong bài là gì?

<details>
<summary>Đáp án Câu 3</summary>

`Blob.text()` đọc và giải mã UTF-8 theo chính sách thay thế lỗi của đường đó; nó không cho tùy chọn `fatal`. Đường `arrayBuffer()` cung cấp byte để ứng dụng kiểm tra hình dạng, số byte và gọi `new TextDecoder("utf-8", { fatal: true })`; byte không hợp lệ khiến giải mã thất bại. Cả hai phương thức Blob này không nhận AbortSignal; demo dùng adapter FileReader riêng để tích hợp hủy.

</details>

### Câu 4. loadend có chứng minh thành công không, và generation có thay abort không?

<details>
<summary>Đáp án Câu 4</summary>

Không cho cả hai. `loadend` không phân biệt hoàn tất thành công với lỗi hoặc hủy, nên adapter resolve ở `load` và reject ở `error`/`abort`. `generation` chỉ thu hồi quyền sửa UI của lượt cũ; `abort()` yêu cầu dừng reader. Hai cơ chế xử lý hai trách nhiệm, kèm cleanup listener và giữ `active` đến `finally`.

</details>

### Câu 5. Đọc được 8 byte đầu và giải mã thành công có xác nhận cả nguồn không?

<details>
<summary>Đáp án Câu 5</summary>

Chỉ khi đã đọc hết nguồn và những điều kiện khác của hợp đồng cũng đạt mới có thể kết luận trong phạm vi đó. Với nguồn dài hơn 8 byte, kết quả cần `sourceBytes`, `readBytes` và `complete: false`. Prefix hợp lệ không cung cấp bằng chứng về byte chưa đọc; prefix bị cắt giữa một chuỗi byte UTF-8 cũng không nên được công bố như văn bản hoàn chỉnh.

</details>

### Câu 6. Nút tự kiểm đạt 25 có chứng minh FileReader và giao diện native đã đúng không?

<details>
<summary>Đáp án Câu 6</summary>

Không. Nó dùng Blob và hàm đọc được tiêm để kiểm guard, decoder và kết quả trên dữ kiện tổng hợp. Reader giả có thể kiểm thêm event, hủy và dọn listener theo mô hình; DOM giả có thể kiểm quyền công bố và cập nhật node. Picker native, I/O lỗi thật, bàn phím, tiêu điểm, công nghệ hỗ trợ, bộ nhớ và tốc độ cần kiểm riêng trên môi trường đích. Nút bỏ lựa chọn cũng không xóa tệp gốc hay chứng minh xóa an toàn bộ nhớ.

</details>

## Checklist nghiệm thu

- [ ] Nguồn dữ liệu là mẫu tổng hợp nhỏ hoặc tệp thử không nhạy cảm được chủ động chọn.
- [ ] Nêu rõ trang đọc được nội dung đã chọn; không nhầm không tải lên với không nhìn thấy dữ liệu.
- [ ] Kiểm số lượng trước snapshot và dùng cùng một đơn vị byte nguyên ở mọi ranh giới.
- [ ] Kiểm size từng mục và tổng cả lượt trước khi tạo reader đầu tiên; định nghĩa cận bằng được phép.
- [ ] Giữ riêng tên/MIME/accept, khả năng đọc, giải mã và tính hợp lệ nghiệp vụ.
- [ ] Kiểm ArrayBuffer cùng realm và byteLength, không chỉ tin nhánh Promise hoàn tất.
- [ ] Giải mã UTF-8 fatal theo hợp đồng; không tự đoán encoding hoặc che lỗi bằng chuỗi rỗng.
- [ ] Chỉ dùng load cho thành công, ánh xạ error/abort riêng và dọn listener một lần.
- [ ] Thu hồi generation trước khi hủy; kiểm signal và quyền công bố sau await, trước cập nhật UI.
- [ ] Hạn chế preview, dùng textContent và phân biệt code point với grapheme, byte hoặc UTF-16.
- [ ] Nếu đọc prefix, báo phạm vi và complete; không xác nhận phần nguồn chưa đọc.
- [ ] Tách bằng chứng Node/reader giả/DOM giả khỏi browser native, I/O, bàn phím, AT và hiệu năng.

## 8. Giới hạn bằng chứng và cách áp dụng

Các điều kiện có thể kiểm chứng trực tiếp bằng dữ kiện nhỏ gồm: ngân sách từng mục/tổng/số lượng; reader không được gọi trước guard; giải mã UTF-8 nghiêm ngặt; định dạng kết quả; prefix/surrogate; signal đã hủy; callback cũ không còn quyền công bố nếu dùng harness điều khiển được lúc hoàn tất.

Một harness DOM giả chỉ kiểm tra logic gán trạng thái, tạo node và gọi handler mà nó mô phỏng. Nó không chứng minh File Upload picker hoạt động giống nhau, nút hủy bắt đúng thời điểm I/O, ứng dụng dùng được bằng bàn phím hay trình đọc màn hình đọc thông báo phù hợp.

Những phần chưa được bài khẳng định đã kiểm thử gồm: native FileReader và picker trên từng browser, hệ thống tệp bị đổi trong lúc đọc, lỗi thiết bị thật, quyền truy cập nền, hành vi trên điện thoại, dùng bộ nhớ thực tế, tốc độ đọc, trải nghiệm bàn phím/tiêu điểm và công nghệ hỗ trợ. Việc có `role="status"` hoặc focus style không tự chứng minh khả năng tiếp cận.

Khi đưa tư duy sang một sản phẩm, hãy viết lại hợp đồng theo định dạng thật, ngân sách thật và mục tiêu quyền riêng tư thật. Nếu có gửi tệp tới dịch vụ, đó là một chức năng và ranh giới dữ liệu khác; demo này không triển khai hoặc ngầm cho phép nó.

Điều nên mang theo là thứ tự: **xác định quyền đọc và phạm vi dữ liệu, kiểm tra ngân sách byte, thực hiện một đường đọc có chủ sở hữu, giải mã theo hợp đồng, rồi chỉ công bố kết quả đã xác nhận**.

## Tài liệu tham khảo

- [W3C File API — Blob](https://w3c.github.io/FileAPI/#blob-section): cấu trúc dữ liệu, `size`, `type` và các phương thức đọc; xem thêm phần File và FileReader trong cùng tài liệu.
- [W3C File API — FileReader](https://w3c.github.io/FileAPI/#APIASynch): trạng thái, sự kiện, kết quả và `abort()`; không dùng sự kiện kết thúc thay cho thành công.
- [WHATWG Encoding — TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder): lựa chọn encoding và chính sách lỗi.
- [WHATWG HTML — File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)): điều khiển chọn tệp và ý nghĩa gợi ý của `accept`.
- [WHATWG DOM — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): controller/signal là cơ chế phối hợp; adapter phải chủ động tích hợp cơ chế dừng.
