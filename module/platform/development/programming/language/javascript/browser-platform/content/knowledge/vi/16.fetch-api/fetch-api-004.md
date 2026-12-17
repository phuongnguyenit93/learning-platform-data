# Đọc JSON, text, Blob và ArrayBuffer từ phản hồi

> **Trọng tâm bài học:** Chọn `json()`, `text()`, `blob()` hoặc `arrayBuffer()` theo giá trị ứng dụng cần sử dụng, không theo phép thử mò trên cùng một phản hồi. **Nguyên tắc cốt lõi:** Giao quyền đọc body cho một nơi, tách HTTP khỏi cú pháp và hợp đồng dữ liệu, rồi chia sẻ giá trị đã đọc thay vì tranh chấp luồng.

## Mục tiêu học tập

- Chọn đúng một trong bốn phương thức cho danh mục JSON, thông báo văn bản và dữ liệu byte nhỏ đã biết.
- Phân biệt giá trị trả về, Promise đang chờ và các lỗi ở lớp HTTP, đọc body, parse hoặc schema.
- Kiểm chứng sự khác nhau giữa body đang khóa, body đã tiêu thụ, body null và stream rỗng.
- Dùng `Uint8Array` hoặc `DataView` để kiểm tra byte mà không chuyển vòng qua text gây mất dữ liệu.
- Thiết kế giao diện ngoại tuyến có giới hạn dữ liệu, hiển thị text và không nhận kết quả cũ sau khi đặt lại.
- Lập ca kiểm thử cho bốn đường đọc và ghi đúng phạm vi bằng chứng, không coi runtime hay DOM giả là trình duyệt thật.


Một màn hình danh mục cần dữ liệu sản phẩm để dựng DOM, một thông báo cần hiện nguyên văn, còn một bộ kiểm tra định dạng cần vài byte mẫu. Cả ba đều có thể được chứa trong `Response`, nhưng cách sử dụng kết quả khác nhau. Sai lầm thường gặp là xem phản hồi như object JSON đã có sẵn, hoặc thử lần lượt nhiều cách đọc trên cùng một body.

Bài này thuộc chương **Fetch API**, trong phạm vi xây dựng và kiểm thử ứng dụng JavaScript trong trình duyệt. Ta tập trung vào đoạn **phản hồi → dữ liệu → kiểm tra → hiển thị an toàn**. Các ví dụ tạo phản hồi nhỏ ngay trong bộ nhớ bằng `new Response()`: không gọi mạng, không nhận URL tùy ý, không tải tệp xuống, không ghi lưu trữ và không thực thi nội dung nhận được.

## 1. Chọn cách đọc từ nhu cầu của ứng dụng

Hãy hỏi “sau khi đọc xong, tôi cần làm gì?” trước khi chọn phương thức:

| Nhu cầu | Phương thức | Giá trị nhận sau await | Cách dùng tiếp |
| --- | --- | --- | --- |
| Duyệt danh sách sản phẩm | `response.json()` | Giá trị JavaScript phân tích từ JSON | Kiểm tra cấu trúc rồi dựng DOM |
| Hiện thông báo nguyên văn | `response.text()` | Chuỗi | Gán bằng textContent |
| Giữ khối dữ liệu cùng metadata kiểu nội dung | `response.blob()` | Blob | Xem size, type; chuyển đổi khi cần |
| Kiểm tra trực tiếp từng byte | `response.arrayBuffer()` | ArrayBuffer | Tạo Uint8Array hoặc DataView |

Bốn phương thức đều bất đồng bộ và đọc toàn bộ body. Chúng không phải bốn “tab xem” có thể bật qua lại trên cùng một luồng. Với body thông thường có dữ liệu, hãy chọn một đường đọc. Các kiểu kết quả và thuật toán đọc được định nghĩa trong [Fetch Standard, Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

Phân biệt ba thứ thường bị trộn lẫn:

- **Header** mô tả phản hồi, chẳng hạn Content-Type: application/json.
- **Byte thực tế** có thể đúng hoặc sai với mô tả.
- **Hợp đồng ứng dụng** quy định dữ liệu cần trường nào, giá trị nào và giới hạn nào.

Trong phòng thực hành, ta cố ý chọn phương thức để quan sát. Trong sản phẩm, điểm gọi API nên biết trước hợp đồng; không đoán bằng cách “thử JSON, lỗi thì đọc text lại”.


### Luồng quyết định cho một phản hồi nhỏ

Sơ đồ mô tả chính sách của trạm đọc bên dưới: lỗi HTTP dừng trước bước đọc; schema chỉ được áp dụng khi chọn JSON danh mục. Nhánh thành công ở mức byte hoặc text chưa có nghĩa dữ liệu đã đạt hợp đồng danh mục.

```mermaid
flowchart TD
  A["Tạo Response mới từ fixture có giới hạn"] --> B{"HTTP đáp ứng chính sách?"}
  B -->|Không| C["Báo HTTP, không tiêu thụ body"]
  B -->|Có| D{"Ứng dụng cần giá trị gì?"}
  D -->|Giá trị JSON| E["Đọc json một lần"]
  D -->|Văn bản| F["Đọc text một lần"]
  D -->|Khối byte có kiểu| G["Đọc blob một lần"]
  D -->|Byte để diễn giải| H["Đọc arrayBuffer một lần"]
  E --> I{"Đọc và parse thành công?"}
  I -->|Không| J["Phân loại lỗi parse hoặc đọc body"]
  I -->|Có| K{"Cần hợp đồng danh mục?"}
  K -->|Có| L{"Schema đạt?"}
  L -->|Không| M["Báo SCHEMA, không tạo danh mục giả"]
  L -->|Có| N["Giữ các trường hợp lệ"]
  K -->|Không| O["Giữ giá trị JSON"]
  F --> P["Giữ chuỗi, không diễn giải markup"]
  G --> Q["Xem size, type và byte của Blob"]
  H --> R["Dùng view để xem byte"]
  N --> S{"Phiên hiển thị còn hiện hành?"}
  O --> S
  P --> S
  Q --> S
  R --> S
  S -->|Có| T["Hiển thị bằng textContent"]
  S -->|Không| U["Bỏ kết quả cũ, không đổi màn hình"]
```

## 2. Có Response chưa có nghĩa đã có dữ liệu

Phản hồi và việc đọc body là hai công việc khác nhau. Với phản hồi tạo trong bộ nhớ, công việc thứ nhất đã hoàn thành:

```js
async function readNotice() {
  const response = new Response("Danh mục đã sẵn sàng.", {
    headers: { "Content-Type": "text/plain; charset=utf-8" }
  });
  const pendingText = response.text(); // Promise, chưa phải chuỗi.
  const message = await pendingText;
  console.log(message);
}

readNotice().catch(console.error);
```

Với phản hồi từ một yêu cầu thực tế, có đối tượng Response chưa có nghĩa toàn bộ body đã đọc xong; lỗi vẫn có thể xảy ra trong lúc đọc. Khối xử lý lỗi phải bao phủ cả bước đọc dữ liệu. Bài này không thực hiện yêu cầu mạng và không mô phỏng thời gian nhận header hay tốc độ truyền.

Đừng dùng Promise như dữ liệu:

```js
async function readCatalogValue(response) {
  return response.json(); // Trả Promise hợp lệ; người gọi vẫn cần await.
}

async function showExample() {
  const response = new Response('{"items":[]}');
  const value = await readCatalogValue(response);
  console.log(value.items.length); // 0
}

showExample().catch(console.error);
```

## 3. JSON: phân tích cú pháp chưa phải xác nhận dữ liệu

### 3.1. json() không đồng nghĩa “trả object”

JSON có thể biểu diễn object, array, string, number, boolean và null. Không gọi ngay `value.items.map(...)` chỉ vì bước đọc JSON đã hoàn tất.

```js
async function inspectJSON() {
  for (const source of ['{"items":[]}', '["Bút","Vở"]', "42", "null"]) {
    const value = await new Response(source).json();
    console.log(value);
  }
}

inspectJSON().catch(console.error);
```

Đây là phân tích **dữ liệu**, không phải chạy mã JavaScript. Không thay bằng eval hay Function. Cú pháp và giá trị JSON được mô tả trong [ECMAScript, JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse).

Hai dữ liệu sau sai theo hai cách khác nhau:

```js
const malformed = '{"items":';        // Không phải JSON hoàn chỉnh.
const wrongShape = '{"items":"Bút"}'; // JSON hợp lệ, items không phải mảng.
```

Với malformed, không có giá trị để kiểm tra tiếp. Với wrongShape, parse thành công nhưng màn hình danh mục không dùng được chuỗi thay cho danh sách.

### 3.2. Hợp đồng nhỏ cho danh mục

Trong bài thực hành:

- Root phải là object khác null, không phải array.
- version bằng 1.
- items là mảng có nhiều nhất bốn phần tử; mảng rỗng hợp lệ.
- Mỗi sản phẩm có id dài 1–12 ký tự theo quy tắc trong mã và không trùng.
- name sau khi trim dài 1–50 đơn vị UTF-16.
- stock là số nguyên từ 0 đến 999, không chấp nhận chuỗi "0".
- Giao diện chỉ sử dụng các trường đã chọn, không dùng trường ngoài hợp đồng.

Giới hạn bốn phần tử là quy tắc học tập, không phải giới hạn của JSON. Hàm kiểm tra phải báo lỗi có ý nghĩa, không âm thầm ép kiểu hay đổi mọi dữ liệu hỏng thành mảng rỗng. “Không có sản phẩm” và “không đọc được dữ liệu” là hai trạng thái khác nhau.

### 3.3. HTTP, cú pháp và hợp đồng là ba lớp độc lập

| Tình huống | HTTP mô phỏng | Parse JSON | Hợp đồng danh mục |
| --- | --- | --- | --- |
| Danh mục hai sản phẩm | 200 | Thành công | Đạt |
| JSON thiếu dấu đóng | 200 | Thất bại | Chưa kiểm tra |
| items là chuỗi | 200 | Thành công | Không đạt |
| Nội dung lỗi nhỏ | 404 | Có thể hợp lệ | Không coi là danh mục thành công |
| Body rỗng | 200 | Không có tài liệu JSON để parse | Chưa kiểm tra |
| JSON null | 200 | Thành công | Không đạt nếu yêu cầu danh mục |

Demo kiểm tra `response.ok` trước khi đọc. Đây là **chính sách ứng dụng**, không phải khả năng tự động của json(): ta vẫn có thể chủ động đọc JSON trên phản hồi HTTP lỗi. Parse thành công không chứng minh nghiệp vụ đã thành công.

## 4. Text: giữ văn bản là văn bản

```js
async function inspectText() {
  const response = new Response("Bút: còn hàng\nVở: tạm hết", {
    headers: { "Content-Type": "text/plain; charset=utf-8" }
  });
  const text = await response.text();
  console.log(typeof text); // string
  console.log(text);
}

inspectText().catch(console.error);
```

Thông báo cần giữ nguyên văn không cần vòng chuyển đổi JSON rồi stringify. Ngược lại, đọc text của JSON không tự tạo object.

### 4.1. UTF-8 và charset

Đường đọc Response.text() dùng giải mã UTF-8; nó không tự chọn bảng mã tùy ý theo tham số charset. Với dữ liệu cũ có bảng mã đã biết theo hợp đồng, đọc byte rồi dùng TextDecoder với nhãn xác định:

```js
async function readKnownLegacyText() {
  // Fixture cố định: 0xe9 là "é" trong windows-1252.
  const response = new Response(new Uint8Array([0x43, 0x61, 0x66, 0xe9]), {
    headers: { "Content-Type": "text/plain; charset=windows-1252" }
  });
  const buffer = await response.arrayBuffer(); // Một lần đọc body.
  const text = new TextDecoder("windows-1252").decode(buffer);
  console.log(text); // Café
}

readKnownLegacyText().catch(console.error);
```

Không đoán bảng mã bằng cách thử nhiều nhãn đến khi nhìn “có vẻ đúng”. UTF-8 mặc định có thể thay byte không hợp lệ bằng ký tự thay thế; đọc được chuỗi chưa chứng minh byte nguồn đúng UTF-8. Nếu hợp đồng đòi hỏi nghiêm ngặt, dùng `new TextDecoder("utf-8", { fatal: true })` trên buffer đã đọc rồi xử lý lỗi. Xem [Encoding Standard, TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder).

Đừng suy số byte từ text.length. JavaScript đếm độ dài chuỗi theo đơn vị UTF-16, khác với số byte UTF-8 và cũng không luôn bằng số ký tự người đọc cảm nhận. Nếu cần kích thước byte nguồn, giữ và kiểm tra byte nguồn.

### 4.2. Không diễn giải text như markup

Một thông báo có thể chứa nguyên chuỗi `<strong>Bút</strong>`. Muốn hiện chữ, hãy dùng:

```js
// Giả sử output là phần tử <pre> đã có trong trang.
output.textContent = text;
```

Không gán vào innerHTML, không dựng script và không dùng chuỗi đó làm URL điều hướng. textContent đặt nội dung văn bản thay vì diễn giải markup, theo [DOM Standard, textContent](https://dom.spec.whatwg.org/#dom-node-textcontent). Nó bảo vệ **điểm hiển thị văn bản này**, không tự bảo vệ các điểm dùng dữ liệu khác như href, style hay câu truy vấn.

## 5. Blob: khối byte có metadata, không phải tệp tự tải xuống

```js
async function inspectBlob() {
  const response = new Response(new Uint8Array([0x10, 0x20, 0x7f]), {
    headers: { "Content-Type": "application/octet-stream" }
  });
  const blob = await response.blob();
  console.log(blob.size); // 3 byte
  console.log(blob.type); // application/octet-stream

  const first = new Uint8Array(await blob.arrayBuffer());
  const second = new Uint8Array(await blob.arrayBuffer());
  console.log([...first], [...second]); // Cùng [16, 32, 127].
}

inspectBlob().catch(console.error);
```

Body được tiêu thụ bởi response.blob(). Hai lần đọc sau là đọc **Blob kết quả**, không phải đọc lại body. Blob đại diện cho dữ liệu byte bất biến; có thể đọc nhiều lần. Blob.text() cũng giải mã UTF-8 và không chạy nội dung. Xem [File API, Blob](https://w3c.github.io/FileAPI/#blob).

Blob không tự thành tệp đã lưu, không tự mở ảnh, không tự tải xuống. type chỉ là metadata: đặt kiểu image/png cho vài byte tùy ý không tạo ảnh PNG hợp lệ. Blob mang kiểu application/json cũng chưa chứng minh nội dung là JSON đúng hay có cấu trúc cần thiết.

Bài thực hành chỉ hiện size, type và bản xem hex. Không cần object URL, iframe, nhúng tài liệu hay nút download để học cách đọc Blob. Vòng đời tài nguyên hiển thị media là chủ đề khác.

## 6. ArrayBuffer: diễn giải byte có chủ đích

ArrayBuffer là vùng chứa byte, không phải mảng có thể gọi map trực tiếp. Dùng view:

```js
async function inspectBytes() {
  const response = new Response(new Uint8Array([0, 16, 127, 128, 255]));
  const buffer = await response.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  console.log(buffer.byteLength); // 5
  console.log([...bytes]);         // [0, 16, 127, 128, 255]
  const hex = [...bytes]
    .map(byte => byte.toString(16).padStart(2, "0"))
    .join(" ");
  console.log(hex);                // 00 10 7f 80 ff
}

inspectBytes().catch(console.error);
```

Không giải mã nhị phân tùy ý thành text rồi encode ngược để “giữ byte”: ký tự thay thế có thể làm mất dữ liệu nguồn. Khi nhiệm vụ là so byte, hãy so byte.

Với số nhiều byte, phải biết vị trí, kích thước và thứ tự byte. Ví dụ độc lập sau tự định nghĩa dữ liệu là một số nguyên 16-bit big-endian:

```js
const buffer = new Uint8Array([0x00, 0x2a]).buffer;
if (buffer.byteLength !== 2) {
  throw new Error("Mẫu phải dài đúng 2 byte.");
}
const value = new DataView(buffer).getUint16(0, false);
console.log(value); // 42; false nghĩa là big-endian.
```

Không suy định dạng từ tên tệp hay MIME. Chính đề bài cung cấp định dạng này. Kiểm tra biên trước khi đọc thay vì thử offset tùy ý rồi bỏ qua mọi lỗi. Tham khảo [ECMAScript, Structured Data](https://tc39.es/ecma262/multipage/structured-data.html) về buffer và view.

## 7. Một body, một đường đọc

### 7.1. Parse lỗi không hoàn tác việc đọc

```js
async function consumedBodyExample() {
  const response = new Response('{"items":');
  try {
    await response.json();
  } catch (error) {
    console.log(error.name); // SyntaxError
  }
  console.log(response.bodyUsed); // true
  try {
    await response.text();
  } catch (error) {
    console.log(error.name); // TypeError: body đã bị tiêu thụ.
  }
}

consumedBodyExample().catch(console.error);
```

Nếu cần vừa phân tích vừa xem văn bản của một phản hồi nhỏ, chọn thiết kế từ đầu:

1. Đọc text một lần, giữ chuỗi rồi JSON.parse(text). Parse lỗi vẫn còn chuỗi, nhưng không ghi log dữ liệu nhạy cảm.
2. Clone phản hồi **trước khi đọc** để mỗi nhánh có chủ sở hữu riêng. Không clone mọi phản hồi cho tiện: nhánh đọc chậm có thể làm tăng bộ đệm.

Với danh mục nhỏ, giữ chuỗi từ lần đọc đầu thường dễ quản lý hơn. Hai cách không làm dữ liệu sai thành đúng và không tạo thêm quyền truy cập.

### 7.2. bodyUsed false chưa chứng minh body đọc được

Một reader khác có thể đang khóa body dù chưa đọc:

```js
async function lockedBodyExample() {
  const response = new Response("Bút");
  const reader = response.body.getReader();
  console.log(response.bodyUsed);    // false
  console.log(response.body.locked); // true
  try {
    await response.text();
  } catch (error) {
    console.log(error.name); // TypeError do đang khóa.
  } finally {
    reader.releaseLock();   // Chưa có reader.read() đang chờ.
  }
  console.log(await response.text()); // Bút
}

lockedBodyExample().catch(console.error);
```

Phân biệt **khóa** với **đã đọc/cancel** để tìm đúng chủ sở hữu. Nhả khóa không tua ngược byte đã đọc. Cách tránh lỗi tốt là một nơi đọc body rồi chuyển giá trị cho phần còn lại. Xem [Streams Standard, Locking](https://streams.spec.whatwg.org/#locking).

### 7.3. Body null khác body chứa chuỗi rỗng

```js
async function emptyBodyExample() {
  const absent = new Response(null, { status: 204 });
  console.log(absent.body);         // null
  console.log(await absent.text()); // ""
  console.log(absent.bodyUsed);     // false: không có stream.

  const empty = new Response("");
  console.log(await empty.text());  // ""
  console.log(empty.bodyUsed);      // true: có stream đã được đọc.
}

emptyBodyExample().catch(console.error);
```

Cả hai đều không chứa tài liệu JSON; gọi json() trên phản hồi mới tương ứng sẽ thất bại khi parse. JSON null lại có bốn ký tự hợp lệ và cho giá trị null. Vì vậy quy tắc “chọn một lần đọc” không nên biến thành phát biểu tuyệt đối sai về body null. Ứng dụng quyết định “không có nội dung” theo hợp đồng điểm gọi, không tự thay body rỗng bằng object thành công.

## 8. Ví dụ hoàn chỉnh: trạm đọc phản hồi ngoại tuyến

### 8.1. Yêu cầu và ranh giới

**Kịch bản đầu-cuối:** Người học chọn fixture “Danh mục hợp lệ” và phương thức JSON rồi bấm Đọc phản hồi mới. Trang tạo phản hồi 200 với hai sản phẩm cố định `pen`/`book`, đọc body đúng một lần, kiểm tra hợp đồng và hiển thị hai sản phẩm có stock 12/0; metadata cuối cho thấy `bodyUsed: true`. Chuyển sang “JSON sai cấu trúc danh mục” phải ra SCHEMA thay vì giữ kết quả thành công cũ; Đặt lại đưa trang về trạng thái chưa có kết quả.

Ví dụ dùng API có sẵn trong trình duyệt hiện đại, không thư viện và không tài nguyên bên ngoài:

- Chín fixture cố định, mỗi fixture không quá 4 KiB byte nguồn.
- Bốn phương thức đọc, có thông tin HTTP mô phỏng, MIME và trạng thái body.
- Phân biệt HTTP, parse, schema và lỗi đọc body.
- Mỗi lần bấm tạo Response mới.
- Đổi lựa chọn hoặc Đặt lại làm kết quả cũ hết hiệu lực.
- Chỉ hiện text và hex; không upload, download, object URL, media, lưu trữ hay điều hướng.

Giới hạn 4 KiB được kiểm tra trên fixture đã biết **trước khi tạo Response**. Nó không giới hạn một body mạng bất kỳ. Kiểm tra blob.size hoặc buffer.byteLength sau khi đọc toàn bộ không bảo đảm tránh cấp phát lớn.

### 8.2. Trang HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trạm đọc phản hồi offline</title>
  <style>
    body { max-width: 54rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #17243a; background: #fff; }
    form { display: grid; gap: .6rem; max-width: 34rem; }
    select, button { font: inherit; padding: .5rem; }
    button { cursor: pointer; }
    :focus-visible { outline: 3px solid #174fbc; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
      border: 1px solid #68778d; background: #f3f6fb; }
    #status { min-height: 1.6em; font-weight: 600; }
  </style>
</head>
<body>
  <h1>Trạm đọc phản hồi offline</h1>
  <p id="help">Dữ liệu nhỏ trong bộ nhớ. Không kết nối mạng hay tải tệp.</p>
  <form id="readerForm" aria-describedby="help">
    <label for="fixture">Dữ liệu mẫu</label>
    <select id="fixture">
      <option value="catalog">Danh mục hợp lệ</option>
      <option value="broken">JSON chưa hoàn chỉnh</option>
      <option value="shape">JSON sai cấu trúc danh mục</option>
      <option value="notice">Thông báo văn bản</option>
      <option value="markup">Văn bản chứa markup</option>
      <option value="binary">Năm byte nhị phân</option>
      <option value="empty">Body chuỗi rỗng</option>
      <option value="nullValue">Giá trị JSON null</option>
      <option value="notFound">Phản hồi 404 mô phỏng</option>
    </select>
    <label for="method">Phương thức đọc</label>
    <select id="method">
      <option value="json">json()</option>
      <option value="text">text()</option>
      <option value="blob">blob()</option>
      <option value="arrayBuffer">arrayBuffer()</option>
    </select>
    <button id="readButton" type="submit">Đọc phản hồi mới</button>
    <button id="resetButton" type="button">Đặt lại kết quả</button>
  </form>
  <p id="status" role="status" aria-live="polite" aria-atomic="true">
    Sẵn sàng. Chưa đọc dữ liệu.
  </p>
  <section id="outputRegion" aria-labelledby="outputTitle" aria-busy="false">
    <h2 id="outputTitle">Kết quả</h2>
    <h3>Thông tin phản hồi</h3>
    <pre id="metadata">Chưa có phản hồi.</pre>
    <h3>Dữ liệu sau khi đọc</h3>
    <pre id="result">Chưa có kết quả.</pre>
  </section>
  <script>
    "use strict";

    const form = document.getElementById("readerForm");
    const fixtureSelect = document.getElementById("fixture");
    const methodSelect = document.getElementById("method");
    const readButton = document.getElementById("readButton");
    const resetButton = document.getElementById("resetButton");
    const statusOutput = document.getElementById("status");
    const metadataOutput = document.getElementById("metadata");
    const resultOutput = document.getElementById("result");
    const outputRegion = document.getElementById("outputRegion");
    const methodNames = new Set(["json", "text", "blob", "arrayBuffer"]);
    const SOURCE_LIMIT = 4096;
    let generation = 0;

    class LessonError extends Error {
      constructor(kind, message) {
        super(message);
        this.name = "LessonError";
        this.kind = kind;
      }
    }

    function setBusy(busy) {
      readButton.disabled = busy;
      outputRegion.setAttribute("aria-busy", String(busy));
    }

    function resetResult() {
      generation += 1;
      setBusy(false);
      statusOutput.textContent = "Sẵn sàng. Kết quả cũ đã được bỏ.";
      metadataOutput.textContent = "Chưa có phản hồi.";
      resultOutput.textContent = "Chưa có kết quả.";
    }

    function makeFixture(key) {
      let source;
      let type = "application/json";
      let status = 200;
      let expectsCatalog = false;
      switch (key) {
        case "catalog":
          source = JSON.stringify({
            version: 1,
            items: [
              { id: "pen", name: "Bút xanh", stock: 12 },
              { id: "book", name: "Vở ô ly", stock: 0 }
            ]
          });
          expectsCatalog = true;
          break;
        case "broken":
          source = '{"version":1,"items":';
          expectsCatalog = true;
          break;
        case "shape":
          source = '{"version":1,"items":"Bút"}';
          expectsCatalog = true;
          break;
        case "notice":
          source = "Danh mục cập nhật.\nVở ô ly: tạm hết.";
          type = "text/plain; charset=utf-8";
          break;
        case "markup":
          source = "<strong>Bút xanh</strong> là văn bản mẫu.";
          type = "text/plain; charset=utf-8";
          break;
        case "binary":
          source = new Uint8Array([0, 16, 127, 128, 255]);
          type = "application/octet-stream";
          break;
        case "empty":
          source = "";
          type = "text/plain; charset=utf-8";
          break;
        case "nullValue":
          source = "null";
          break;
        case "notFound":
          source = '{"message":"Không có danh mục mẫu này."}';
          status = 404;
          break;
        default:
          throw new LessonError("CONFIG", "Mẫu không nằm trong danh sách.");
      }
      const bytes = typeof source === "string"
        ? new TextEncoder().encode(source) : source;
      if (bytes.byteLength > SOURCE_LIMIT) {
        throw new LessonError("LIMIT", "Fixture vượt giới hạn 4096 byte.");
      }
      return {
        response: new Response(bytes, {
          status, headers: { "Content-Type": type }
        }),
        sourceBytes: bytes.byteLength,
        expectsCatalog
      };
    }

    function validateCatalog(value) {
      if (value === null || typeof value !== "object" || Array.isArray(value)
          || value.version !== 1 || !Array.isArray(value.items)
          || value.items.length > 4) {
        throw new LessonError("SCHEMA", "Root hoặc items không đúng hợp đồng.");
      }
      const ids = new Set();
      for (const item of value.items) {
        if (item === null || typeof item !== "object" || Array.isArray(item)
            || typeof item.id !== "string"
            || !/^[a-z][a-z0-9-]{0,11}$/.test(item.id)
            || ids.has(item.id)
            || typeof item.name !== "string"
            || item.name.trim().length < 1 || item.name.trim().length > 50
            || !Number.isInteger(item.stock)
            || item.stock < 0 || item.stock > 999) {
          throw new LessonError("SCHEMA", "Có sản phẩm không đúng hợp đồng.");
        }
        ids.add(item.id);
      }
      return value.items.map(item => ({
        id: item.id, name: item.name.trim(), stock: item.stock
      }));
    }

    function hexPreview(buffer) {
      return [...new Uint8Array(buffer)]
        .map(byte => byte.toString(16).padStart(2, "0")).join(" ");
    }

    async function readAndDescribe(response, method, expectsCatalog) {
      if (!methodNames.has(method)) {
        throw new LessonError("CONFIG", "Phương thức không được hỗ trợ.");
      }
      if (!response.ok) {
        throw new LessonError("HTTP", "HTTP " + response.status
          + ": ứng dụng không đọc body thành dữ liệu thành công.");
      }
      let value;
      try {
        value = await response[method]();
      } catch (error) {
        const syntax = method === "json" && error instanceof SyntaxError;
        throw new LessonError(syntax ? "PARSE" : "BODY",
          syntax ? "Body không phải tài liệu JSON hợp lệ."
            : "Không đọc được body. Kiểm tra quyền sở hữu và lỗi luồng.");
      }
      if (method === "json") {
        if (expectsCatalog) {
          const items = validateCatalog(value);
          return "JSON; danh mục hợp lệ, " + items.length + " sản phẩm.\n"
            + JSON.stringify(items, null, 2);
        }
        return "Giá trị JSON; chưa kiểm tra hợp đồng danh mục.\n"
          + JSON.stringify(value, null, 2);
      }
      if (method === "text") {
        return "Chuỗi; length = " + value.length + " đơn vị UTF-16.\n" + value;
      }
      if (method === "blob") {
        let buffer;
        try {
          buffer = await value.arrayBuffer();
        } catch {
          throw new LessonError("BLOB_READ", "Có Blob nhưng không đọc được Blob.");
        }
        return "Blob; size = " + value.size + " byte; type = "
          + (value.type || "(rỗng)") + "\nHex: " + hexPreview(buffer);
      }
      return "ArrayBuffer; byteLength = " + value.byteLength
        + "\nHex: " + hexPreview(value);
    }

    async function runRead(event) {
      event.preventDefault();
      const ticket = ++generation;
      const key = fixtureSelect.value;
      const method = methodSelect.value;
      let fixture;
      setBusy(true);
      statusOutput.textContent = "Đang đọc fixture trong bộ nhớ…";
      resultOutput.textContent = "Đang xử lý.";
      metadataOutput.textContent = "Đang tạo phản hồi.";
      try {
        fixture = makeFixture(key);
        const response = fixture.response;
        metadataOutput.textContent = "HTTP mô phỏng: " + response.status
          + "\nContent-Type: " + response.headers.get("Content-Type")
          + "\nByte nguồn fixture: " + fixture.sourceBytes
          + "\nbodyUsed trước đọc: " + response.bodyUsed;
        const description = await readAndDescribe(
          response, method, fixture.expectsCatalog
        );
        if (ticket !== generation) return;
        resultOutput.textContent = description;
        statusOutput.textContent = "Đọc xong bằng " + method + "().";
      } catch (error) {
        if (ticket !== generation) return;
        const kind = error instanceof LessonError ? error.kind : "UNEXPECTED";
        resultOutput.textContent = "Không có kết quả dùng được.";
        statusOutput.textContent = "[" + kind + "] "
          + (error instanceof LessonError
            ? error.message : "Có lỗi ngoài các nhánh dự kiến.");
      } finally {
        if (ticket === generation) {
          if (fixture) {
            metadataOutput.textContent += "\nbodyUsed sau xử lý: "
              + fixture.response.bodyUsed;
          }
          setBusy(false);
        }
      }
    }

    const supported = typeof Response === "function"
      && typeof Blob === "function" && typeof TextEncoder === "function"
      && ["json", "text", "blob", "arrayBuffer"]
        .every(name => typeof Response.prototype[name] === "function")
      && typeof Blob.prototype.arrayBuffer === "function";
    if (supported) {
      form.addEventListener("submit", runRead);
      resetButton.addEventListener("click", resetResult);
      fixtureSelect.addEventListener("change", resetResult);
      methodSelect.addEventListener("change", resetResult);
    } else {
      for (const control of form.elements) control.disabled = true;
      statusOutput.textContent =
        "Môi trường thiếu API cần thiết. Hãy dùng trình duyệt hiện đại.";
    }
  </script>
</body>
</html>
```

### 8.3. Cách đọc cấu trúc chương trình

makeFixture chỉ nhận khóa trong danh sách. Nó không biến chuỗi nhập thành URL hay mã thực thi. Mỗi lần gọi tạo một phản hồi mới và đếm byte nguồn trước khi tạo phản hồi.

readAndDescribe giữ ranh giới giữa các lớp:

1. Xác nhận tên phương thức thuộc tập cho phép.
2. Áp dụng chính sách HTTP.
3. Đọc body một lần, phân loại lỗi ở bước đọc.
4. Với JSON danh mục, kiểm tra cấu trúc và chọn trường cần dùng.
5. Chuyển kết quả thành mô tả dạng text.

TypeError khi đọc body không tự chứng minh “mạng hỏng”: body có thể đã bị dùng, đang khóa hoặc luồng có lỗi. Thông báo demo không đoán nguyên nhân vượt quá bằng chứng.

generation là số phiên hiển thị. Nó ngăn một lần đọc cũ ghi đè màn hình sau khi người học đổi lựa chọn hoặc đặt lại. Nó **không hủy việc đọc cũ**, không phải AbortController. Nguồn nhỏ và cố định nên không cần mô phỏng hủy đường truyền.

Các điều khiển có label; thông báo ngắn nằm trong vùng trạng thái, nội dung dài nằm riêng trong pre. Chương trình không ép chuyển focus khi đọc xong. Các thuộc tính trợ năng là thiết kế cần kiểm tra trên trình duyệt và công nghệ hỗ trợ thật, không phải bằng chứng mọi tổ hợp đã hoạt động.

**Bốn quyết định thiết kế cần bảo vệ khi sửa ví dụ:**

1. **Fixture có chủ sở hữu và cận rõ:** danh sách khóa cố định cùng giới hạn 4096 byte kiểm tra trước constructor giúp bài lặp lại được và không đọc nguồn tùy ý. Cận này không được quảng cáo thành giới hạn bộ nhớ cho phản hồi mạng.
2. **Một lần đọc, lỗi đúng lớp:** kiểm tra HTTP trước, lỗi JSON ở bước đọc khác lỗi schema sau đó. Một trạng thái HTTP thành công không được dùng để bỏ qua kiểm tra dữ liệu.
3. **Kết quả có hình thức hiển thị rõ:** JSON đã chọn trường, text nguyên văn, Blob có metadata và hex, ArrayBuffer có view. Tất cả đi vào `textContent`, không có đường mở tệp hay thực thi dữ liệu.
4. **Phiên hiển thị độc lập với luồng:** `generation` làm mất hiệu lực kết quả cũ khi lựa chọn thay đổi. Nhánh `finally` cũng phải kiểm tra cùng ticket để tác vụ cũ không mở khóa hay sửa metadata của tác vụ mới.

**Biên cần đối chiếu:** Chuỗi rỗng đọc text thành công nhưng đọc JSON thất bại; JSON `null` parse thành công nhưng không phải danh mục. Phản hồi 404 của ví dụ dừng trước bước đọc, còn schema sai chỉ bị phát hiện sau khi đã tiêu thụ body. Các nhánh này tạo ra `bodyUsed` khác nhau vì thứ tự xử lý, không phải vì lỗi có màu nào trên giao diện.

### 8.4. Các kết quả cần quan sát

Đây là **kỳ vọng kiểm thử**, không phải nhật ký chạy trên một trình duyệt cụ thể.

| Fixture | Phương thức | Kỳ vọng |
| --- | --- | --- |
| Danh mục hợp lệ | JSON | Hai sản phẩm, stock 12 và 0; bodyUsed cuối true |
| JSON chưa hoàn chỉnh | JSON | PARSE; không tạo danh mục giả rỗng |
| JSON sai cấu trúc | JSON | SCHEMA; parse xong nhưng hợp đồng không đạt |
| Thông báo | Text | Giữ xuống dòng |
| Văn bản chứa markup | Text | Hiện nguyên chuỗi thẻ, không in đậm do dữ liệu |
| Năm byte | ArrayBuffer | 5 byte; hex 00 10 7f 80 ff |
| Năm byte | Blob | size 5, type application/octet-stream, cùng hex |
| Body chuỗi rỗng | Text | Thành công, length 0, bodyUsed true |
| Body chuỗi rỗng | JSON | PARSE, không đồng nghĩa JSON null |
| JSON null | JSON | Hiện giá trị null, không lỗi parse |
| Phản hồi 404 | Bất kỳ | HTTP; không đọc body nên bodyUsed false |
| Đổi lựa chọn khi đang đọc | Bất kỳ | Kết quả cũ không ghi đè trạng thái đã đặt lại |

Chọn Text cho JSON sai cú pháp vẫn có thể đọc thành công: yêu cầu là đọc chuỗi, không phải xác minh JSON. Blob hoặc ArrayBuffer đọc được cũng chỉ cho biết đã có byte, chưa có kết luận về danh mục.

## 9. Kiểm thử từng ranh giới nhỏ

### 9.1. Các phép kiểm tra API độc lập, không dùng mạng

Đoạn dưới tự tạo phản hồi mới cho mỗi phép thử. Có thể chạy trong console môi trường có các Web API tương ứng:

```js
async function checkBodyReaders() {
  function check(condition, message) {
    if (!condition) throw new Error(message);
  }
  async function rejectsWith(work, name) {
    try {
      await work();
    } catch (error) {
      check(error.name === name, "Sai loại lỗi: " + error.name);
      return;
    }
    throw new Error("Lẽ ra phải có lỗi " + name);
  }

  check((await new Response("null").json()) === null, "JSON null");
  await rejectsWith(() => new Response("").json(), "SyntaxError");
  await rejectsWith(() => new Response('{"items":').json(), "SyntaxError");
  const text = await new Response("Vở\nBút").text();
  check(text === "Vở\nBút", "Giữ văn bản và xuống dòng");

  const binary = new Uint8Array([0, 16, 127, 128, 255]);
  const buffer = await new Response(binary).arrayBuffer();
  check(buffer.byteLength === 5, "Độ dài buffer");
  check([...new Uint8Array(buffer)].join(",") === "0,16,127,128,255",
    "Giữ nguyên byte");
  const blob = await new Response(binary, {
    headers: { "Content-Type": "application/octet-stream" }
  }).blob();
  check(blob.size === 5, "Độ dài Blob");
  check(blob.type === "application/octet-stream", "MIME Blob");

  const used = new Response('{"items":[]}');
  await used.json();
  check(used.bodyUsed, "Body đã dùng");
  await rejectsWith(() => used.text(), "TypeError");

  const locked = new Response("Bút");
  const reader = locked.body.getReader();
  check(!locked.bodyUsed && locked.body.locked, "Khóa chưa phải đã đọc");
  try {
    await rejectsWith(() => locked.text(), "TypeError");
  } finally {
    reader.releaseLock();
  }
  check(await locked.text() === "Bút", "Nhả khóa chưa dùng");
  const absent = new Response(null, { status: 204 });
  check(await absent.text() === "" && !absent.bodyUsed, "Body null");
  const empty = new Response("");
  check(await empty.text() === "" && empty.bodyUsed, "Body rỗng có stream");
  console.log("Các kiểm tra body nhỏ đạt trong môi trường đang chạy.");
}

checkBodyReaders().catch(console.error);
```

Chạy bằng runtime ngoài trình duyệt chỉ xác nhận API của runtime đó. DOM giả chỉ xác nhận logic mà test thực sự gọi. Cả hai không kiểm tra tab trình duyệt thật, HTTP, CORS, bàn phím, focus hay trình đọc màn hình.

### 9.2. Kiểm thử giao diện bằng tay

Ghi rõ trình duyệt và phiên bản rồi thực hiện:

1. Dùng Tab qua hai select và hai nút; nhìn thấy focus và tên điều khiển.
2. Chạy ít nhất một ca thành công cho mỗi phương thức.
3. Chạy PARSE, SCHEMA và HTTP; kiểm tra kết quả cũ không bị hiểu nhầm là mới.
4. Chọn Text cho markup; xác nhận thẻ hiện như chữ, không tạo phần tử từ dữ liệu.
5. Đặt lại hoặc đổi lựa chọn; kiểm tra không có kết quả cũ quay lại.
6. Kiểm tra màn hình hẹp, văn bản dài và thông báo với trình đọc màn hình.
7. Nếu cần kiểm chứng offline, xem công cụ mạng: mã trang không gọi fetch và không tham chiếu tài nguyên ngoài. Hoạt động nền khác của trình duyệt không phải do fixture tạo ra.

Không ghi “đã kiểm thử mọi trình duyệt” nếu chỉ đọc mã hoặc chạy kiểm tra độc lập. Ghi môi trường và các bước đã chạy thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng response.json() không await rồi lấy trường | Dùng Promise như dữ liệu | Chờ kết quả hoặc trả Promise với hợp đồng rõ |
| Catch JSON rồi text() trên cùng body | Tiêu thụ lần hai thất bại | Chọn đường đọc từ đầu, giữ kết quả cần dùng |
| HTTP 200 là dùng dữ liệu ngay | Cú pháp/cấu trúc vẫn có thể sai | Kiểm tra riêng từng lớp |
| Parse thành công là gọi map() | Root có thể null hay number | Kiểm tra kiểu và giới hạn |
| Parser dựa vào đuôi tên tệp | Dữ liệu thật có thể khác | Dựa vào hợp đồng, kiểm tra metadata theo chính sách |
| Tin MIME xác nhận nội dung | Dùng byte sai định dạng | Tách metadata khỏi xác thực |
| Text gán innerHTML | Diễn giải dữ liệu như markup | Hiển thị qua textContent |
| Nhị phân qua text rồi encode lại | Có thể mất byte | Giữ buffer/view |
| Log toàn bộ phản hồi | Lộ dữ liệu, log quá lớn | Chẩn đoán giới hạn, không ghi nội dung nhạy cảm |
| Chặn kích thước sau khi đọc hết | Bộ nhớ đã được dùng | Giới hạn từ nguồn/luồng ở lớp phù hợp |
| Nhiều thành phần cùng nhận Response | Tranh chấp body | Một nơi đọc, chia sẻ giá trị đã đọc |
| Reset nhưng không chặn kết quả cũ | Hiện dữ liệu cũ | Quản lý phiên hiển thị/tác vụ |

Các phương thức đọc toàn bộ body thuận tiện cho dữ liệu nhỏ có giới hạn rõ. Không có một kích thước “an toàn trên mọi thiết bị”. Phân trang, giới hạn phía nguồn, đọc luồng và dừng sớm cần thiết kế riêng; không tạo bảo đảm giả bằng một header kích thước.

## Bài thực hành

Năm bài độc lập, tăng từ chọn đường đọc tới thêm kiểm tra hợp đồng. Mỗi bài bắt đầu từ bản sao HTML gốc ở mục 8; không cộng dồn thay đổi từ bài trước, không thêm yêu cầu mạng. Khi đề cần gọi `validateCatalog`, `makeFixture` hoặc `readAndDescribe`, đặt mã thử trong cùng khối script của bản sao, sau các khai báo hàm; không sửa bản gốc đã lưu.

### Bài 1. Chọn đường đọc

**Đầu vào:** Danh mục có chuỗi `{"version":1,"items":[]}`; thông báo là chuỗi `"Bút: còn hàng\nVở: tạm hết"`; mẫu nhị phân gồm năm byte `[0, 16, 127, 128, 255]`.

**Yêu cầu đầu ra:** Lập bảng ba dòng: phương thức, kiểu giá trị sau await, kiểm tra tiếp theo và cách hiển thị. Với mẫu nhị phân, ghi chuỗi hex kỳ vọng. Không tạo yêu cầu mạng.

**Gợi ý:** Nêu cả kiểu giá trị và hợp đồng, không chỉ tên hàm.

### Bài 2. Phân loại ba lỗi

**Đầu vào:** Trên HTML gốc, lần lượt chọn `broken`, `shape` và `notFound` với phương thức JSON; mỗi lần tạo một Response mới.

**Yêu cầu đầu ra:** Ghi bước cuối thành công, bước thất bại, mã lỗi ứng dụng và `bodyUsed` sau xử lý cho từng ca. Giải thích vì sao 404 của demo chưa tiêu thụ body và vì sao không nên tự đổi mọi lỗi thành danh mục rỗng.

**Gợi ý:** Theo đúng thứ tự trong `readAndDescribe`, không suy từ màu thông báo.

### Bài 3. Một lần đọc, hai cách dùng

**Đầu vào:** Hai phản hồi mới lần lượt chứa `{"version":1,"items":[]}` và `{"version":1,"items":`; đều nhỏ, cố định và HTTP 200.

**Yêu cầu đầu ra:** Viết hàm đọc text một lần, giữ chuỗi rồi parse và gọi `validateCatalog`. Trả kết quả có nhãn phân biệt OK, lỗi đọc body, PARSE và SCHEMA. Với JSON chưa hoàn chỉnh, phải báo PARSE nhưng vẫn giữ được chuỗi trong bộ nhớ; với dữ liệu hợp lệ phải nhận mảng rỗng hợp lệ, không phải trạng thái lỗi. Không dựng HTML từ nội dung hay log dữ liệu nhạy cảm.

**Gợi ý:** Tách biến raw, biến value và bước validation; không gọi `json()` sau `text()`. Chuỗi giữ lại là dữ liệu của ứng dụng, không phải bằng chứng còn có thể đọc lại Response.

### Bài 4. Blob khác body thế nào?

**Đầu vào:** Response mới từ năm byte `[0, 16, 127, 128, 255]`, header `Content-Type: application/octet-stream`.

**Yêu cầu đầu ra:** Đọc thành Blob, đọc Blob hai lần thành buffer và so sánh năm byte. Sau đó thử đọc lại Response ban đầu, ghi tên lỗi và `bodyUsed`. Nêu vì sao đọc Blob nhiều lần không hoàn tác lần đọc Response. Chỉ trả số đo và kết quả so sánh, không tải tệp.

**Gợi ý:** Đặt tên theo chủ sở hữu: response, blob, bufferA và bufferB.

### Bài 5. Thêm ca schema sai có giới hạn

**Đầu vào:** Bản sao HTML gốc, thêm hai khóa cố định: `duplicate` chứa hai sản phẩm có cùng id `pen`, tên “Bút xanh”/“Bút đỏ”, stock 1/2; `stockText` chứa một sản phẩm `book`, tên “Vở ô ly”, stock là chuỗi `"0"`. Cả hai có version 1, vẫn dưới 4096 byte và khai báo là danh mục.

**Yêu cầu đầu ra:** Thêm lựa chọn tương ứng và case tạo fixture; kiểm tra JSON hợp lệ nhưng `readAndDescribe(..., "json", true)` từ chối với SCHEMA, `bodyUsed` thành true. Đối chứng cùng sản phẩm `book` nhưng stock là số 0 phải đạt schema. Không ép kiểu để làm test xanh.

**Gợi ý:** Mục tiêu là phát hiện vi phạm hợp đồng; JSON đúng cú pháp không tự sửa id trùng hay sai kiểu.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Dữ liệu | Phương thức và giá trị | Kiểm tra / hiển thị |
| --- | --- | --- |
| Danh mục | `json()` → giá trị JavaScript; ở đây là object | Gọi `validateCatalog`; mảng items rỗng hợp lệ; chỉ dùng trường đã chọn rồi hiển thị như text/DOM được dựng có chủ đích |
| Thông báo | `text()` → string | Gán `textContent` của pre để giữ xuống dòng, không diễn giải markup |
| Năm byte | `arrayBuffer()` → ArrayBuffer | Kiểm tra byteLength bằng 5, dùng Uint8Array để so byte; hex là `00 10 7f 80 ff` |

Phương thức được chọn theo thao tác tiếp theo. Blob cũng giữ được byte, nhưng ArrayBuffer cùng view là đường trực tiếp cho yêu cầu so từng byte; đọc được byte không tự chứng minh định dạng nghiệp vụ.

### Đáp án bài 2

| Ca | Bước cuối thành công | Bước thất bại / lỗi | bodyUsed cuối |
| --- | --- | --- | --- |
| broken | HTTP 200 được chấp nhận, byte đã được đọc | Parse JSON / PARSE | true |
| shape | Đọc và parse JSON thành công | validateCatalog / SCHEMA | true |
| notFound | Tạo Response có status 404 | Kiểm tra response.ok / HTTP | false |

Ở ca 404, chương trình chủ động dừng trước `response[method]()`; bản thân json() không cấm đọc phản hồi 404. Không đổi các lỗi thành items rỗng vì như vậy “không có sản phẩm” bị trộn với “không có dữ liệu đáng tin cậy”.

### Đáp án bài 3

Đặt hàm dưới đây sau `validateCatalog` trong bản sao HTML. Tất cả nhánh chỉ đọc body ở một dòng; không gọi thêm phương thức đọc nào trên Response.

```js
async function readSmallCatalogOnce(response) {
  let raw;
  try {
    raw = await response.text();
  } catch {
    return { kind: "BODY" };
  }
  let value;
  try {
    value = JSON.parse(raw);
  } catch {
    return { kind: "PARSE", raw };
  }
  try {
    const items = validateCatalog(value);
    return { kind: "OK", raw, items };
  } catch (error) {
    if (error instanceof LessonError && error.kind === "SCHEMA") {
      return { kind: "SCHEMA", raw };
    }
    throw error;
  }
}

async function checkReadSmallCatalogOnce() {
  const good = new Response('{"version":1,"items":[]}');
  const broken = new Response('{"version":1,"items":');
  const first = await readSmallCatalogOnce(good);
  const second = await readSmallCatalogOnce(broken);
  if (first.kind !== "OK" || first.items.length !== 0
      || first.raw !== '{"version":1,"items":[]}'
      || second.kind !== "PARSE"
      || second.raw !== '{"version":1,"items":'
      || !good.bodyUsed || !broken.bodyUsed) {
    throw new Error("Đường đọc một lần không đúng hợp đồng.");
  }
  return { passed: 2 };
}
```

Gọi `checkReadSmallCatalogOnce().catch(console.error)` để thực hiện hai ca; hàm trả `{ passed: 2 }` khi đạt. Với hai đầu vào đề bài, chính sách HTTP đã cố định là 200; hàm này minh họa đường đọc chứ không thay mọi kiểm tra HTTP ở điểm gọi thật. Nhánh BODY không có raw vì việc đọc chưa hoàn tất; PARSE vẫn giữ raw đã đọc thành công. Không đưa raw vào log trong ứng dụng có dữ liệu nhạy cảm.

### Đáp án bài 4

Đoạn độc lập sau tạo dữ liệu mới, không cần lấy Response từ một lần bấm trước:

```js
async function proveBlobOwnership() {
  const response = new Response(new Uint8Array([0, 16, 127, 128, 255]), {
    headers: { "Content-Type": "application/octet-stream" }
  });
  const blob = await response.blob();
  const bufferA = await blob.arrayBuffer();
  const bufferB = await blob.arrayBuffer();
  const expected = [0, 16, 127, 128, 255];
  const same = [bufferA, bufferB].every(buffer => {
    const bytes = new Uint8Array(buffer);
    return bytes.length === expected.length
      && expected.every((byte, index) => bytes[index] === byte);
  });
  let secondReadError = null;
  try {
    await response.arrayBuffer();
  } catch (error) {
    secondReadError = error.name;
  }
  if (!same || blob.size !== 5
      || blob.type !== "application/octet-stream"
      || !response.bodyUsed || secondReadError !== "TypeError") {
    throw new Error("Quyền sở hữu body/Blob không đúng kỳ vọng.");
  }
  return {
    size: blob.size,
    same,
    bodyUsed: response.bodyUsed,
    secondReadError
  };
}
```

Gọi `proveBlobOwnership().catch(console.error)`. Kỳ vọng size 5, same true, bodyUsed true và secondReadError “TypeError”. Blob là giá trị byte kết quả có thể đọc nhiều lần, còn stream của Response đã tiêu thụ; hai đối tượng không có chung trạng thái “đã đọc” để hoàn tác lẫn nhau.

### Đáp án bài 5

Thêm hai option vào select `fixture` trong bản sao:

```html
<option value="duplicate">Danh mục trùng id</option>
<option value="stockText">Danh mục stock sai kiểu</option>
```

Thêm hai case sau vào switch của `makeFixture`, trước nhánh default; các bước đếm byte và dựng Response phía sau giữ nguyên:

```js
case "duplicate":
  source = JSON.stringify({
    version: 1,
    items: [
      { id: "pen", name: "Bút xanh", stock: 1 },
      { id: "pen", name: "Bút đỏ", stock: 2 }
    ]
  });
  expectsCatalog = true;
  break;
case "stockText":
  source = JSON.stringify({
    version: 1,
    items: [{ id: "book", name: "Vở ô ly", stock: "0" }]
  });
  expectsCatalog = true;
  break;
```

Chạy phép thử dưới đây trong cùng script đã bổ sung case. Mỗi phép thử tự tạo Response mới, nên việc quan sát schema không dựa vào body đã được đọc từ giao diện.

```js
async function checkExtraSchemaFixtures() {
  for (const key of ["duplicate", "stockText"]) {
    const fixture = makeFixture(key);
    if (fixture.sourceBytes > 4096 || !fixture.expectsCatalog) {
      throw new Error("Fixture thiếu cận hoặc nhãn hợp đồng.");
    }
    let kind = null;
    try {
      await readAndDescribe(fixture.response, "json", true);
    } catch (error) {
      if (!(error instanceof LessonError)) throw error;
      kind = error.kind;
    }
    if (kind !== "SCHEMA" || !fixture.response.bodyUsed) {
      throw new Error("Chưa phát hiện schema sai cho " + key);
    }
  }
  const accepted = validateCatalog({
    version: 1,
    items: [{ id: "book", name: "Vở ô ly", stock: 0 }]
  });
  if (accepted.length !== 1 || accepted[0].stock !== 0) {
    throw new Error("Stock số 0 phải hợp lệ.");
  }
  return { passed: 3 };
}
```

Gọi `checkExtraSchemaFixtures().catch(console.error)`; kỳ vọng `{ passed: 3 }`. Hai chuỗi được tạo bằng JSON.stringify nên đúng cú pháp: id trùng vi phạm tập duy nhất; stock chuỗi vi phạm Number.isInteger. Cận trước Response tiếp tục áp dụng cho cả hai case mới, không có chuyển kiểu tự động.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lấy được đối tượng Response chưa đủ để kết luận đã có giá trị JavaScript dùng được từ body?
2. Header khai báo charset khác UTF-8 có khiến Response.text() tự chọn bảng mã đó không? Nếu hợp đồng biết rõ bảng mã thì nên làm gì?
3. Vì sao Blob có type application/json chưa chứng minh byte bên trong là JSON đúng hoặc đạt schema?
4. Khi bodyUsed false nhưng body.locked true, gọi phương thức đọc toàn bộ có chắc thành công không? Nhả khóa có tua ngược các byte đã đọc không?
5. Vì sao generation ngăn kết quả cũ xuất hiện nhưng không được gọi là cơ chế hủy đọc?
6. Kiểm tra blob.size sau khi đọc toàn bộ bảo đảm điều gì, và không bảo đảm điều gì về bộ nhớ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Response là đối tượng phản hồi; phương thức đọc trả Promise và việc đọc vẫn có thể thất bại. Sau khi đọc xong còn phải kiểm tra cú pháp/kiểu/hợp đồng phù hợp với nhu cầu; không lấy Promise làm dữ liệu.
2. Không. text() theo đường UTF-8; với bảng mã đã biết, đọc arrayBuffer một lần rồi dùng TextDecoder với nhãn được hợp đồng chỉ định. Không thử nhiều nhãn để đoán kết quả nhìn có vẻ đúng.
3. type chỉ mô tả kiểu, không kiểm tra byte theo ngữ pháp JSON hay yêu cầu danh mục. Ứng dụng vẫn phải parse và validate; thay metadata không biến dữ liệu sai thành đúng.
4. Không: body khóa khiến thao tác đọc qua Body mixin không dùng được dù stream chưa disturbed. Nhả khóa chỉ trả quyền sở hữu, không phục hồi byte đã tiêu thụ; ví dụ thành công sau nhả khóa vì reader chưa đọc.
5. generation chỉ quyết định kết quả được phép sửa giao diện hay phải bỏ qua. Promise đọc trước vẫn tiếp tục; muốn hủy tác vụ thật cần cơ chế hủy có hợp đồng riêng và kiểm chứng được, không suy từ việc màn hình không đổi.
6. size cho số byte của Blob đã tạo và có thể dùng để từ chối bước xử lý tiếp theo. Lúc này việc đọc/cấp phát đã xảy ra, nên nó không chứng minh đã tránh cấp phát lớn; cận phải được thiết kế ở nguồn/luồng phù hợp, không chỉ ở đầu ra.

</details>

## Checklist nghiệm thu

- [ ] Chọn phương thức từ kiểu giá trị cần dùng; không thử json rồi đọc text lại trên cùng body.
- [ ] Mọi bước đọc được await hoặc trả Promise có hợp đồng; caller xử lý rejection.
- [ ] HTTP, lỗi đọc, cú pháp JSON và schema có trạng thái tách biệt, không che lỗi bằng danh mục rỗng.
- [ ] JSON root, số phần tử, id duy nhất, name và stock được kiểm tra theo hợp đồng cố định.
- [ ] So byte qua Uint8Array/DataView; không dùng text.length làm kích thước byte.
- [ ] Thử body null, stream rỗng và JSON null riêng; ghi đúng bodyUsed của từng ca.
- [ ] Thử body đang khóa và đã tiêu thụ; xác định một nơi sở hữu việc đọc.
- [ ] Fixture chỉ nhận khóa cho phép, không quá 4096 byte trước Response, không có mạng hay tài nguyên ngoài.
- [ ] Kết quả vào textContent; không có nhánh tự thực thi, nhúng hay tải nội dung.
- [ ] Đặt lại/đổi lựa chọn vô hiệu hóa kết quả cũ và không để finally cũ sửa trạng thái mới.
- [ ] Kiểm tra Blob được đọc nhiều lần nhưng Response không bị hiểu nhầm là được tái sử dụng.
- [ ] Báo rõ môi trường và ca đã chạy; tách kiểm tra runtime/DOM giả khỏi kiểm thử trình duyệt, bàn phím và công nghệ hỗ trợ thật.

## Chốt lại cách suy nghĩ

Một đường xử lý rõ ràng trả lời được:

- Ứng dụng cần giá trị JavaScript, chuỗi, khối Blob hay byte buffer?
- Ai sở hữu việc đọc, body đã dùng hoặc đang khóa chưa?
- Đã tách trạng thái HTTP, parse và schema chưa?
- Dữ liệu được hiện như text hay đi vào điểm dùng cần quy tắc khác?
- Giới hạn bộ nhớ và bằng chứng kiểm thử thực sự đến đâu?

Với body nhỏ, hợp đồng rõ và một nơi đọc duy nhất, bốn phương thức trở thành bốn lựa chọn có mục đích. Không cần thử mò, tải tệp hay thực thi nội dung để biết phản hồi chứa gì.

## Tài liệu tham khảo

- [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin): phương thức đọc, bodyUsed, tiêu thụ body.
- [WHATWG Fetch: Response](https://fetch.spec.whatwg.org/#response-class): đối tượng phản hồi và constructor.
- [WHATWG Encoding: TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder): bảng mã và chế độ fatal.
- [W3C File API: Blob](https://w3c.github.io/FileAPI/#blob): dữ liệu Blob và các phương thức đọc.
- [WHATWG Streams: Locking](https://streams.spec.whatwg.org/#locking): quyền sở hữu reader và khóa luồng.
- [ECMAScript: Structured Data](https://tc39.es/ecma262/multipage/structured-data.html): JSON, ArrayBuffer và DataView.
- [WHATWG DOM: textContent](https://dom.spec.whatwg.org/#dom-node-textcontent): điểm hiển thị văn bản.
