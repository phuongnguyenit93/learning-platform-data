# Đọc response body theo luồng và giới hạn đọc body một lần

> **Trọng tâm bài học:** Tổ chức một đường đọc duy nhất từ byte qua bộ giải mã và bộ tách dòng tới danh mục đã kiểm tra. **Nguyên tắc cốt lõi:** Giữ trạng thái qua các chunk, đặt ngân sách rõ ràng và chỉ công bố kết quả sau khi kết thúc, flush và dọn quyền đọc đều hoàn tất.

## Mục tiêu học tập

- Phân biệt body null, stream rỗng, stream đang khóa và body đã bị tiêu thụ bằng các quan sát cụ thể.
- Giải mã UTF-8 qua nhiều chunk mà không làm mất tên tiếng Việt hoặc phần ký tự cuối.
- Tách bản ghi theo LF/CRLF và xử lý dòng cuối không có LF theo hợp đồng đã chọn.
- Kiểm chứng ba giới hạn byte, độ dài dòng và số bản ghi bằng fixture nhỏ có kết quả xác định.
- Thiết kế đường hủy, báo lỗi và nhả khóa mà không công bố dữ liệu dở hoặc che lỗi chính.
- Phân biệt bằng chứng từ constructor/DOM shim với hành vi HTTP, bàn phím và công nghệ hỗ trợ chưa thử.

Một trang danh mục có thể nhận đủ trạng thái và header trước khi dữ liệu nội dung được đọc hết. Với vài sản phẩm nhỏ, đọc toàn bộ rồi phân tích thường dễ hiểu hơn. Khi muốn kiểm soát từng phần dữ liệu, theo dõi số byte đã nhận hoặc dừng sớm theo giới hạn của ứng dụng, ta cần một đường đọc theo luồng có chủ sở hữu rõ ràng.

Bài này dùng một danh mục văn phòng phẩm hoàn toàn ngoại tuyến. Các byte, độ trễ và lỗi đều do trang tạo ra; không có địa chỉ dịch vụ để thay thế, tài khoản, cookie, tải tệp hay lưu dữ liệu. Mục tiêu là nhìn thấy từng ranh giới: byte → văn bản → dòng → đối tượng → danh mục được chấp nhận. Một phép thử chạy được trên mô hình không phải bằng chứng rằng đường truyền HTTP hoặc trải nghiệm bàn phím trong trình duyệt thật đã được kiểm tra.

## 1. Chọn đường đọc từ nhu cầu, không từ thói quen

Giả sử một màn hình chỉ cần ba dòng sản phẩm. Có hai cách tổ chức:

| Nhu cầu của màn hình | Cách tổ chức hợp lý trong tình huống này |
| --- | --- |
| Cần một tài liệu JSON nhỏ và chỉ hiển thị khi đủ dữ liệu | Đọc một lần bằng phương thức tổng hợp rồi kiểm tra dữ liệu |
| Cần đếm byte, giới hạn đầu vào hoặc phân tích định dạng chia bản ghi | Một bộ đọc luồng có ngân sách và quy tắc kết thúc |
| Hai thành phần cùng cần danh mục đã kiểm tra | Chia sẻ giá trị JavaScript, không đưa cùng body cho hai bên |
| Muốn hiện tiến độ nhưng chưa được công bố dữ liệu chưa hoàn chỉnh | Tách số liệu quan sát khỏi danh sách đã chấp nhận |

Một body không phải kho dữ liệu để gọi luân phiên `json()`, `text()` rồi đọc stream từ đầu. Với body khác null, thao tác đọc làm luồng bị “disturbed”; khóa reader cũng khiến các phương thức tiêu thụ body không dùng được dù `bodyUsed` còn false. Ngược lại, `new Response(null)` không có luồng để tiêu thụ: không nên biến câu “đọc một lần” thành khẳng định rằng mọi Response đều chỉ gọi `text()` được một lần. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin)

Trong bài thực hành, một hàm nhận quyền đọc body, tạo ra mảng sản phẩm mới rồi trả mảng đó cho giao diện. Thành phần hiển thị không gọi thêm bất kỳ phương thức đọc body nào. Cách chia trách nhiệm này quan trọng hơn việc chọn tên hàm ngắn hay dài.

### Một bộ dữ liệu, hai người sử dụng

Đây là cách chia sẻ **giá trị sau khi đọc**, không phải nhân bản đường đọc:

```javascript
async function prepareSmallCatalog() {
  const response = new Response(
    '[{"id":"pen","name":"Bút bi","price":5000}]',
    {headers: {"Content-Type": "application/json"}}
  );
  const rows = await response.json();
  // Hai hàm sau chỉ nhận dữ liệu, không nhận Response.
  const names = rows.map(item => item.name);
  const total = rows.reduce((sum, item) => sum + item.price, 0);
  return {names, total, bodyUsed: response.bodyUsed};
}
// prepareSmallCatalog() cho names=["Bút bi"], total=5000, bodyUsed=true.
```

Ví dụ này không có stream parser và không xác minh schema đầy đủ. Nó chỉ minh họa quyết định sở hữu: đọc ở một nơi, tính toán nhiều nơi trên kết quả. Với dữ liệu nghiệp vụ, thêm kiểm tra hợp đồng trước khi trả `rows`.

## 2. Phân biệt khóa, đã đọc, kết thúc và nhả khóa

Hãy coi reader như quyền điều khiển một đường đọc, không phải con trỏ có thể quay về đầu.

Bảng dưới áp dụng cho Response có body nhỏ, mới tạo, chưa có bên nào khác sử dụng:

| Thời điểm quan sát trong ví dụ | bodyUsed | body.locked | Điều có thể kết luận |
| --- | --- | --- | --- |
| Trước khi lấy reader | false | false | Chưa có thao tác đọc trong ví dụ |
| Đã lấy reader, chưa gọi read | false | true | Reader đang giữ quyền truy cập |
| Đã đọc một phần rồi nhả khóa | true | false | Không còn khóa nhưng dữ liệu đầu đã bị tiêu thụ |
| Đã đọc tới hết rồi nhả khóa | true | false | Không thể dùng việc nhả khóa để đọc lại từ đầu |

`releaseLock()` trả quyền truy cập; nó không hủy nguồn và không hoàn tác dữ liệu đã đọc. Khi một lượt không cần đọc tiếp, hãy quyết định việc hủy trước khi nhả khóa, thay vì xem hai hành động là đồng nghĩa. [MDN: ReadableStreamDefaultReader.releaseLock](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStreamDefaultReader/releaseLock)

Thử quan sát trường hợp **lấy rồi nhả khóa mà chưa đọc**, không dùng nó như mẹo phục hồi body đã tiêu thụ:

```javascript
async function observeLockOnly() {
  const response = new Response("Bút bi");
  const before = [response.bodyUsed, response.body.locked];
  const reader = response.body.getReader();
  const during = [response.bodyUsed, response.body.locked];
  reader.releaseLock();
  const released = [response.bodyUsed, response.body.locked];
  const text = await response.text();
  return {before, during, released, text};
}
// before=[false,false], during=[false,true],
// released=[false,false], text="Bút bi".
```

Trong mã ứng dụng, không có bảo đảm kiểu “tôi vừa thấy `bodyUsed === false`, vì thế không ai khác đọc được nữa”. Cách giải quyết của bài là không chia sẻ Response cho nhiều người đọc ngay từ đầu. Kiểm tra trạng thái giúp báo lỗi dễ hiểu, không thay thế thiết kế sở hữu.

Một lần `read()` có thể kết thúc bằng một chunk, kết thúc luồng hoặc một lỗi. Kích thước chunk do đường đọc cung cấp, không phải ranh giới bản ghi của ứng dụng. Đọc tuần tự bằng `await` giúp bộ xử lý của bài chỉ có một lần đọc đang chờ; hàng đợi và nguồn vẫn có chính sách riêng. [WHATWG Streams: readable streams](https://streams.spec.whatwg.org/index.html#rs-class)

## 3. Chunk byte không phải ký tự và cũng không phải dòng

Danh mục chứa tên “Bút bi”. Một ký tự có dấu có thể chiếm nhiều byte UTF-8; fixture thứ hai cố ý chia **mỗi chunk một byte**. Không được tạo một decoder mới cho từng chunk rồi nối kết quả, vì trạng thái giải mã đang dở sẽ bị bỏ.

Một `TextDecoder` được giữ suốt lượt đọc, dùng `{stream: true}` cho các phần và được flush bằng `decode()` khi hết nguồn. Tùy chọn `fatal: true` trong demo làm dữ liệu UTF-8 sai hoặc bị cắt thành lỗi, thay vì chấp nhận ký tự thay thế. Đây là chính sách của bài, không phải giá trị mặc định của decoder. [WHATWG Encoding: TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder)

```javascript
function decodeSplitWord() {
  const bytes = new TextEncoder().encode("Bút bi");
  const decoder = new TextDecoder("utf-8", {fatal: true});
  let text = "";
  for (const oneByte of bytes) {
    text += decoder.decode(new Uint8Array([oneByte]), {stream: true});
  }
  text += decoder.decode();
  return text;
}
// decodeSplitWord() === "Bút bi".
```

Sau giải mã, vẫn chưa có lý do để gọi `JSON.parse()` trên mọi đoạn text. Một chunk có thể dừng ở giữa dấu nháy hoặc chứa nhiều dòng. Vì vậy bộ đọc trong phòng thực hành giữ một phần dòng đang chờ, chỉ phân tích những dòng đã có dấu xuống dòng; lúc nguồn kết thúc mới xét phần cuối không có LF.

Đó là **hai vùng đệm khác nhau**:

- Decoder giữ phần byte chưa đủ thành ký tự.
- Bộ tách dòng giữ phần văn bản chưa đủ thành bản ghi.

Xóa vùng đệm thứ hai sau mỗi chunk làm mất bản ghi dài. Giữ toàn bộ văn bản đã đọc trong vùng đệm thì lại làm mất ý nghĩa của việc xử lý từng phần. Demo loại bỏ từng dòng đã xử lý và chỉ giữ phần chưa hoàn tất.

## 4. Chốt hợp đồng dòng trước khi viết parser

Phòng thực hành không nhận một mảng JSON lớn. Nó nhận định dạng theo thỏa thuận của bài: mỗi dòng chứa đúng một đối tượng JSON, phân cách bằng LF hoặc CRLF; dòng cuối có thể không có ký tự xuống dòng. Nhãn `application/x-ndjson` là lựa chọn hợp đồng của fixture, không phải lời hứa rằng mọi dịch vụ dùng tên này đều có cùng chính sách.

Ba bản ghi gốc là:

```text
{"id":"pen","name":"Bút bi","price":5000}
{"id":"book","name":"Vở ô ly","price":12000}
{"id":"ruler","name":"Thước kẻ","price":8000}
```

Các quy tắc bổ sung đều được ghi rõ để người học có kết quả đối chiếu:

| Thuộc tính | Quy tắc của danh mục trong bài |
| --- | --- |
| id | Chuỗi 1–16 ký tự, chữ thường đầu tiên, sau đó chữ thường/số/gạch nối; không lặp |
| name | Chuỗi có nội dung sau trim; không quá 40 UTF-16 code unit |
| price | Số nguyên an toàn, từ 0 tới 1.000.000 đồng |
| Trường khác | Không được đưa sang kết quả; hàm kiểm tra tạo đối tượng mới với ba field |
| Dòng trống | Bị từ chối, không tự bỏ qua |
| Dòng cuối thiếu LF | Được nhận nếu bản ghi hoàn chỉnh |
| Luồng rỗng có tồn tại | Danh mục rỗng được phép theo hợp đồng bài |
| body null | Không có nguồn cho phòng thực hành, báo NO_BODY |

Không dùng số ký tự của chuỗi để báo số byte. `name.length` trong quy tắc trên dùng đơn vị UTF-16 của JavaScript, không phải số ký tự người dùng cảm nhận. Ngân sách byte của body lại tính bằng `Uint8Array.byteLength`.

Nếu một dịch vụ thật trả toàn bộ mảng JSON, đừng áp dụng máy tách dòng này lên mảng đó. Chọn phương thức đọc phù hợp hoặc một parser tăng dần đúng định dạng và được đánh giá riêng. Việc thấy dấu xuống dòng trong JSON được trình bày đẹp không biến nó thành định dạng một bản ghi mỗi dòng.

## 5. Đặt ngân sách và quy tắc dừng cho chính ứng dụng

Demo dùng ba giới hạn nhỏ có chủ đích:

- **2.048 byte** trên tổng chunk đã nhận.
- **256 UTF-16 code unit** cho một dòng, không tính CR cuối dòng.
- **3 bản ghi** hợp lệ, không lặp mã.

Đây không phải giới hạn do Fetch bắt buộc. Nó làm các nhánh kiểm tra có thể nhìn thấy trong một phòng thực hành ngắn. Nếu thay số lượng hoặc tên dữ liệu, người học phải xét lại cả ba ngân sách, không chỉ đổi số dòng ở giao diện.

Thứ tự xử lý được chọn là: nhận chunk → cộng byte và kiểm tra ngân sách → giải mã → tách dòng → kiểm tra độ dài/dữ liệu → cập nhật số liệu tiến độ. Vì vậy chunk vượt ngân sách chưa được đưa vào decoder. Nguồn đã tạo chunk trước lúc consumer nhận nó; hàm không tuyên bố ngăn được mọi cấp phát bộ nhớ trước thời điểm kiểm tra.

Khi ứng dụng chủ động dừng, `reader.cancel()` thể hiện không cần dữ liệu còn lại. Nó là thao tác khác với việc đợi nguồn tự đóng và cũng khác lỗi do nguồn báo. Promise hủy có thể không thành công; trong demo, lỗi dọn dẹp không được che mất lỗi đọc chính. [MDN: ReadableStreamDefaultReader.cancel](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStreamDefaultReader/cancel)

### Quyền sở hữu của hàm readCatalog

Hàm trong phần tiếp theo từ chối body null, body đã dùng hoặc đang bị khóa mà không giành lấy reader. Sau khi lấy reader, nó chịu trách nhiệm cho phần còn lại:

1. Kiểm tra HTTP và loại nội dung trong phạm vi reader đã sở hữu.
2. Đọc tới hết hoặc hủy đường đọc khi không tiếp tục.
3. Bỏ listener hủy của lượt đó.
4. Nhả khóa trong `finally`.
5. Chỉ trả mảng hoàn chỉnh nếu mọi bước cần thiết đều đạt.

Giới hạn này không bao gồm hủy công việc ở một dịch vụ ngoài, vì bài không có dịch vụ ngoài. Hàm cũng không đặt thời hạn cứng cho một nguồn tùy ý có `cancel()` không bao giờ hoàn tất. Fixture có việc dọn dẹp hữu hạn: xóa timer đang chờ và giải quyết Promise chờ của chính nó.

### Sơ đồ quyền đọc và điểm công bố

Sơ đồ diễn tả bộ đọc có ngân sách của bài, không thay thuật toán Fetch. Mọi lỗi sau khi lấy reader đều đi qua dọn dẹp; riêng body không sẵn sàng bị từ chối trước khi chiếm quyền. Kết quả thành công cũng phải đi qua `finally` trước khi Promise trả tới giao diện.

```mermaid
flowchart TD
    A["Response mới và cấu hình giới hạn"] --> B{"Body tồn tại, chưa dùng, không khóa?"}
    B -->|Không| C["Từ chối; không lấy reader"]
    B -->|Có| D["Lấy reader; tạo decoder và bộ đệm dòng"]
    D --> E{"Signal và metadata đạt?"}
    E -->|Không| M["Giữ lỗi chính; không trả danh mục"]
    E -->|Có| F["Chờ read; kiểm tra hủy sau await"]
    F --> G{"Có lỗi hoặc yêu cầu hủy?"}
    G -->|Có| M
    G -->|Không| H{"Đã hết nguồn?"}
    H -->|Chưa| I["Kiểm tra kiểu chunk và ngân sách byte"]
    I --> J["Giải mã liên tục; tách và kiểm tra dòng"]
    J --> K{"Dòng, schema và số bản ghi đạt?"}
    K -->|Có| L["Báo tiến độ tạm"]
    L --> F
    K -->|Không| M
    I -->|Chunk hoặc byte không đạt| M
    H -->|Rồi| N["Flush decoder; xử lý phần dòng cuối"]
    N --> O{"Dữ liệu cuối và signal đạt?"}
    O -->|Không| M
    O -->|Có| P["Chuẩn bị giá trị hoàn chỉnh"]
    M --> Q["Finally: bỏ listener; hủy nếu chưa hết nguồn"]
    P --> Q
    Q --> R["Chờ dọn dẹp hữu hạn; nhả khóa"]
    R --> S{"Lượt đọc thành công?"}
    S -->|Không| T["Reject; giao diện giữ danh sách trống"]
    S -->|Có| U["Trả danh mục; giao diện mới công bố"]
```

## 6. Ví dụ hoàn chỉnh: phòng đọc danh mục ngoại tuyến

Tạo một tệp HTML của riêng bạn, chép nguyên khối dưới đây rồi mở bằng trình duyệt có `Response`, `ReadableStream`, `TextEncoder`, `TextDecoder` và `AbortController`. Không cần cài thư viện hay chạy máy chủ để tạo dữ kiện.

Trang không có lệnh `fetch`, ô URL, tài nguyên ngoài hay bộ nhớ bền vững. Mỗi lượt tạo Response mới. Nút Dừng chỉ hủy lượt đọc đang chạy trong bộ nhớ. Chính sách CSP ghi ý định không kết nối như một lớp giới hạn bổ sung; kết luận “không có lời gọi mạng trong mã” đến từ đường mã của demo, không chỉ từ việc nhìn thấy meta CSP.

**Hành trình chính:** chọn 01, bấm Bắt đầu đọc, theo dõi bộ đếm rồi nhận ba sản phẩm. Chọn 02 để thấy cùng dữ liệu dù mỗi chunk chỉ một byte. Chọn 02 lần nữa và bấm Dừng khi còn đang đọc: danh sách phải trống, thông báo ABORT, các điều khiển được mở lại.

**Đầu vào và điều kiện nghiệm thu:** ba bản ghi `pen`, `book`, `ruler` có giá 5.000, 12.000 và 8.000 đồng; giới hạn mặc định 2.048 byte, 256 code unit mỗi dòng và 3 bản ghi. Với 01/02, đầu ra phải giữ đúng thứ tự và đủ tên có dấu, không còn reader giữ khóa. Với 05, một dòng đầu tốt không được làm xuất hiện danh mục thành công; phải thấy JSON và danh sách trống. Sau lỗi hoặc Dừng, chạy lại 01 phải tiếp tục nhận đủ ba sản phẩm. Đây là các kết quả cần kiểm riêng, không phải tuyên bố chúng đã được thao tác trong trình duyệt thật.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>Phòng đọc danh mục theo luồng</title>
<style>
  body {max-width: 54rem; margin: 2rem auto; padding: 0 1rem;
        font: 1rem/1.55 system-ui, sans-serif; color: #172033;
        background: #fff;}
  label, select {display: block;}
  select {max-width: 100%; margin: .5rem 0 1rem; padding: .5rem;}
  button {padding: .55rem .9rem; margin: 0 .5rem .5rem 0;}
  :focus-visible {outline: 3px solid #294cce; outline-offset: 3px;}
  #state {overflow-wrap: anywhere; font-family: ui-monospace, monospace;}
  .panel {padding: 1rem; border: 1px solid #b5c0d0; border-radius: .5rem;}
</style>
</head>
<body>
<main>
<h1>Phòng đọc danh mục theo luồng</h1>
<p>Mọi byte được tạo trong trang. Không gọi mạng, không lưu dữ liệu.
Tiến độ đọc không đồng nghĩa danh mục đã được chấp nhận.</p>
<form id="lab">
  <label for="fixture">Chọn dữ kiện ngoại tuyến</label>
  <select id="fixture" name="fixture">
    <option value="normal">01 — Ba sản phẩm, LF</option>
    <option value="tiny">02 — Mỗi chunk một byte</option>
    <option value="no-final">03 — Không có LF cuối</option>
    <option value="crlf">04 — Phân cách CRLF</option>
    <option value="bad-json">05 — Dòng JSON bị cắt</option>
    <option value="bad-utf8">06 — Byte UTF-8 sai</option>
    <option value="long-line">07 — Dòng quá dài</option>
    <option value="too-many">08 — Bốn sản phẩm</option>
    <option value="read-error">09 — Nguồn lỗi giữa đường</option>
    <option value="no-body">10 — 204, body null</option>
  </select>
  <button id="start" type="submit">Bắt đầu đọc</button>
  <button id="stop" type="button" disabled>Dừng</button>
</form>
<section class="panel" aria-labelledby="result-title">
  <h2 id="result-title">Kết quả đã chấp nhận</h2>
  <p id="status" role="status">Chưa đọc.</p>
  <p id="progress">Đã đọc 0 byte; tạm phân tích 0 bản ghi.</p>
  <ul id="items"></ul>
  <p id="state">Chưa có Response.</p>
</section>
</main>
<script>
"use strict";
const PRODUCTS = [
  {id: "pen", name: "Bút bi", price: 5000},
  {id: "book", name: "Vở ô ly", price: 12000},
  {id: "ruler", name: "Thước kẻ", price: 8000}
];
class ReadFailure extends Error {
  constructor(code, message, cause) {
    super(message);
    this.name = "ReadFailure";
    this.code = code;
    if (cause !== undefined) this.cause = cause;
  }
}
const fail = (code, message, cause) =>
  new ReadFailure(code, message, cause);

function validateItem(item) {
  if (!item || typeof item !== "object" || Array.isArray(item) ||
      typeof item.id !== "string" || !/^[a-z][a-z0-9-]{0,15}$/.test(item.id) ||
      typeof item.name !== "string" || !item.name.trim() ||
      item.name.length > 40 ||
      !Number.isSafeInteger(item.price) ||
      item.price < 0 || item.price > 1000000) {
    throw fail("SCHEMA", "Bản ghi không đúng hợp đồng.");
  }
  return {id: item.id, name: item.name, price: item.price};
}

async function readCatalog(response, {
  signal,
  maxBytes = 2048,
  maxLineChars = 256,
  maxRows = 3,
  onProgress = () => {}
} = {}) {
  for (const n of [maxBytes, maxLineChars, maxRows]) {
    if (!Number.isSafeInteger(n) || n < 1) {
      throw fail("CONFIG", "Giới hạn phải là số nguyên dương.");
    }
  }
  const body = response.body;
  if (body === null) throw fail("NO_BODY", "Phản hồi không có body.");
  if (response.bodyUsed || body.locked) {
    throw fail("BODY_UNAVAILABLE", "Body đã dùng hoặc đang bị khóa.");
  }

  // Từ đây hàm là chủ sở hữu duy nhất của body.
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8", {fatal: true});
  const rows = [];
  const seen = new Set();
  let pending = "";
  let received = 0;
  let reachedEnd = false;
  let cancelPromise = null;

  function cancelOnce(reason) {
    if (cancelPromise === null) {
      cancelPromise = reader.cancel(reason).catch(() => undefined);
    }
    return cancelPromise;
  }
  function onAbort() {
    void cancelOnce(signal.reason);
  }
  function checkAbort() {
    if (signal && signal.aborted) {
      throw fail("ABORT", "Đã dừng theo yêu cầu.", signal.reason);
    }
  }
  function decode(bytes, streaming) {
    try {
      return streaming
        ? decoder.decode(bytes, {stream: true})
        : decoder.decode();
    } catch (cause) {
      throw fail("UTF8", "Dữ liệu UTF-8 không hợp lệ hoặc bị cắt.", cause);
    }
  }
  function takeLine(raw) {
    const line = raw.endsWith("\r") ? raw.slice(0, -1) : raw;
    if (line.length > maxLineChars) {
      throw fail("LINE_LIMIT", "Một dòng vượt giới hạn.");
    }
    if (line.length === 0) throw fail("LINE", "Không nhận dòng trống.");
    if (rows.length >= maxRows) {
      throw fail("ROW_LIMIT", "Danh mục vượt số bản ghi cho phép.");
    }
    let value;
    try { value = JSON.parse(line); }
    catch (cause) {
      throw fail("JSON", "Một dòng không phải JSON hoàn chỉnh.", cause);
    }
    const item = validateItem(value);
    if (seen.has(item.id)) throw fail("SCHEMA", "Mã sản phẩm bị lặp.");
    seen.add(item.id);
    rows.push(item);
  }
  function acceptText(text, final) {
    pending += text;
    let at;
    while ((at = pending.indexOf("\n")) !== -1) {
      takeLine(pending.slice(0, at));
      pending = pending.slice(at + 1);
    }
    // Cho phép thêm một CR đang đợi LF, nhưng không giữ dòng vô hạn.
    if (pending.length > maxLineChars + 1) {
      throw fail("LINE_LIMIT", "Phần dòng đang chờ quá dài.");
    }
    if (final && pending.length > 0) {
      takeLine(pending);
      pending = "";
    }
  }
  function report() {
    try { onProgress({bytes: received, records: rows.length}); }
    catch (cause) {
      throw fail("OBSERVER", "Hàm quan sát tiến độ gặp lỗi.", cause);
    }
  }

  try {
    if (signal) {
      signal.addEventListener("abort", onAbort, {once: true});
      if (signal.aborted) onAbort();
    }
    checkAbort();
    if (!response.ok) throw fail("HTTP", "HTTP không đạt hợp đồng.");
    const type = (response.headers.get("content-type") || "")
      .split(";")[0].trim().toLowerCase();
    if (type !== "application/x-ndjson") {
      throw fail("TYPE", "Demo chỉ nhận application/x-ndjson.");
    }
    while (true) {
      checkAbort();
      let part;
      try { part = await reader.read(); }
      catch (cause) {
        checkAbort();
        throw fail("STREAM", "Nguồn báo lỗi khi đang đọc.", cause);
      }
      checkAbort();
      if (part.done) {
        reachedEnd = true;
        break;
      }
      if (!(part.value instanceof Uint8Array)) {
        throw fail("CHUNK", "Demo cần chunk byte Uint8Array.");
      }
      received += part.value.byteLength;
      if (received > maxBytes) {
        throw fail("BYTE_LIMIT", "Body vượt ngân sách byte.");
      }
      acceptText(decode(part.value, true), false);
      report();
    }
    acceptText(decode(undefined, false), true);
    checkAbort();
    report();
    checkAbort();
    return {rows, bytes: received};
  } finally {
    if (signal) signal.removeEventListener("abort", onAbort);
    if (!reachedEnd) await cancelOnce("Dừng đường đọc của demo.");
    if (cancelPromise !== null) await cancelPromise;
    reader.releaseLock();
  }
}

function makeFixture(name, {delayMs = 20} = {}) {
  const known = new Set([
    "normal", "tiny", "no-final", "crlf", "bad-json",
    "bad-utf8", "long-line", "too-many", "read-error", "no-body"
  ]);
  if (!known.has(name)) throw new Error("Fixture không tồn tại.");
  const metrics = {pulls: 0, cancelled: 0, closed: 0};
  if (name === "no-body") {
    return {response: new Response(null, {status: 204}), metrics};
  }
  const encoder = new TextEncoder();
  let text = PRODUCTS.map(item => JSON.stringify(item)).join("\n");
  if (name === "bad-json") {
    text = JSON.stringify(PRODUCTS[0]) + "\n" + "{";
  } else if (name === "long-line") {
    text = JSON.stringify({
      id: "pen", name: "x".repeat(300), price: 5000
    });
  } else if (name === "too-many") {
    text += "\n" + JSON.stringify({
      id: "eraser", name: "Tẩy", price: 3000
    });
  }
  if (name === "crlf") text = text.replaceAll("\n", "\r\n") + "\r\n";
  else if (name !== "no-final") text += "\n";
  let bytes = encoder.encode(text);
  if (name === "bad-utf8") bytes = new Uint8Array([0xff]);
  const widths = name === "tiny" ? [1] : [1, 2, 7, 3, 11, 5];
  let offset = 0;
  let index = 0;
  let stopped = false;
  let timer = null;
  let wake = null;

  const stream = new ReadableStream({
    async pull(controller) {
      metrics.pulls++;
      await new Promise(resolve => {
        wake = resolve;
        timer = setTimeout(() => {
          timer = null;
          wake = null;
          resolve();
        }, delayMs);
      });
      if (stopped) return;
      if (name === "read-error" && index === 2) {
        stopped = true;
        controller.error(new Error("Lỗi nguồn giả định."));
        return;
      }
      if (offset >= bytes.length) {
        stopped = true;
        metrics.closed++;
        controller.close();
        return;
      }
      const width = widths[index % widths.length];
      const end = Math.min(offset + width, bytes.length);
      controller.enqueue(bytes.slice(offset, end));
      offset = end;
      index++;
    },
    cancel() {
      metrics.cancelled++;
      stopped = true;
      if (timer !== null) clearTimeout(timer);
      timer = null;
      const resolve = wake;
      wake = null;
      if (resolve) resolve();
    }
  }, {highWaterMark: 0});

  return {
    response: new Response(stream, {
      status: 200,
      headers: {"Content-Type": "application/x-ndjson; charset=utf-8"}
    }),
    metrics
  };
}

const form = document.querySelector("#lab");
const startButton = document.querySelector("#start");
const stopButton = document.querySelector("#stop");
const choice = document.querySelector("#fixture");
const progress = document.querySelector("#progress");
const statusText = document.querySelector("#status");
const list = document.querySelector("#items");
const stateText = document.querySelector("#state");
let active = null;

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (active !== null) return;
  const controller = new AbortController();
  active = controller;
  startButton.disabled = true;
  stopButton.disabled = false;
  choice.disabled = true;
  list.replaceChildren();
  progress.textContent = "Đã đọc 0 byte; tạm phân tích 0 bản ghi.";
  statusText.textContent = "Đang đọc nguồn ngoại tuyến.";
  let response;
  let metrics;
  try {
    const fixture = makeFixture(choice.value);
    response = fixture.response;
    metrics = fixture.metrics;
    const result = await readCatalog(response, {
      signal: controller.signal,
      onProgress(info) {
        progress.textContent = "Đã đọc " + info.bytes +
          " byte; tạm phân tích " + info.records + " bản ghi.";
      }
    });
    const nodes = result.rows.map(item => {
      const li = document.createElement("li");
      li.textContent = item.name + " — " + item.price + " đồng";
      return li;
    });
    list.replaceChildren(...nodes);
    statusText.textContent = "Hoàn tất: " + result.rows.length +
      " sản phẩm. Chỉ công bố sau khi hết luồng và kiểm tra đạt.";
  } catch (error) {
    list.replaceChildren();
    const code = error instanceof ReadFailure ? error.code : "APP";
    statusText.textContent = code + ": chưa công bố danh mục.";
  } finally {
    if (response) {
      stateText.textContent = "bodyUsed=" + response.bodyUsed +
        "; locked=" + (response.body ? response.body.locked : "không có body") +
        "; cancel nguồn=" + metrics.cancelled +
        "; close nguồn=" + metrics.closed;
    }
    active = null;
    startButton.disabled = false;
    stopButton.disabled = true;
    choice.disabled = false;
  }
});
stopButton.addEventListener("click", () => {
  if (active) active.abort(new DOMException("Người học chọn Dừng.", "AbortError"));
});
</script>
</body>
</html>
```

### 6.1. Tại sao nguồn dùng highWaterMark bằng 0?

Trong fixture này, mỗi yêu cầu đọc kích hoạt một lượt `pull`; nguồn chờ timer rồi phát tối đa một đoạn byte. Cách chọn hàng đợi giúp người học gắn một bước consumer với một bước nguồn mà không có đọc trước do hàng đợi của fixture. Nó không mô phỏng đầy đủ máy chủ, bộ đệm mạng, giải nén hay lịch trình trình duyệt.

Độ trễ 20 ms chỉ để tạo cơ hội quan sát. Không dùng thời gian đồng hồ để khẳng định một dòng đã xuất hiện đúng hạn. Có máy hiển thị cập nhật chậm hơn hoặc timer bị trì hoãn; điều kiện nghiệm thu là dữ liệu cuối, khả năng dừng và trạng thái phục hồi, không phải một biểu đồ tốc độ giả định.

### 6.2. Vì sao chưa đưa sản phẩm ra danh sách ngay?

Sau khi dòng đầu hợp lệ, bộ đếm có thể nói “tạm phân tích 1 bản ghi”. Nhưng dòng thứ hai vẫn có thể sai, hoặc byte cuối vẫn có thể bị cắt. Danh sách chính chỉ được dựng khi `readCatalog` trả thành công.

Đây là lựa chọn **công bố nguyên lượt** của ứng dụng mẫu, không phải yêu cầu mọi giao diện stream phải làm như vậy. Nếu muốn hiện kết quả tạm, cần nhãn tạm rõ ràng cùng chính sách thu hồi khi phần sau lỗi. Không nên để người dùng tưởng dữ liệu đã được xác nhận chỉ vì nó vừa xuất hiện.

Trong demo, mảng `rows` nội bộ có thể chứa bản ghi đã parse, nhưng caller không nhận nó khi Promise bị reject. `catch` của giao diện xóa danh sách; tiến độ được giữ như dấu vết đã đọc, không làm bằng chứng thành công.

### 6.3. Vì sao kiểm tra hủy cả trước và sau await?

Nút Dừng gọi `AbortController.abort()`; listener yêu cầu hủy reader. Một lần đọc đang chờ có thể kết thúc sau hành động đó. Nếu chỉ kiểm tra trước khi gọi `read()`, mã có thể nhầm kết quả kết thúc do hủy là hết nguồn bình thường.

`checkAbort()` sau `await` biến ý định hủy thành nhánh ABORT của ứng dụng. Mã không suy mọi lỗi có tên giống nhau thành hủy; nó dựa trên signal của chính lượt đang sở hữu. Với lý do hủy tùy biến, `cause` được giữ trong lỗi của bộ đọc để kiểm thử nội bộ, không tự in chi tiết đó ra giao diện.

### 6.4. Vì sao progress chỉ có số byte và số bản ghi?

Không có tổng kích thước đáng tin cậy được đưa vào hàm đọc. Demo không giả vờ biết “đã tải 60%”. Số byte là lượng `Uint8Array` được giao cho consumer, không phải số byte truyền trên đường dây mạng hoặc kết luận về tốc độ HTTP.

Callback chỉ nhận một object số liệu mới, không nhận `rows` nội bộ hay reader. Nếu callback ném lỗi, bộ đọc dừng bằng OBSERVER và dọn dẹp đường đọc. Lỗi cập nhật giao diện không bị che bằng thông báo “nguồn hỏng”.

### 6.5. Vì sao có một bộ hủy nhưng không có các lượt chồng nhau?

Trong khi đọc, select và nút bắt đầu bị khóa; biến `active` còn chặn submit được gửi lặp bằng mã. Nút Dừng vẫn dùng được. Vì chỉ cho một lượt hoạt động, bài không cần thuật toán lựa chọn kết quả mới nhất giữa nhiều lượt.

Khi kết thúc, `finally` luôn trả điều khiển về trạng thái sẵn sàng. Mỗi lần bắt đầu xóa kết quả cũ, tránh việc dữ liệu của lượt trước nằm cạnh lỗi của lượt sau. Đó là quyết định giao diện có thể kiểm tra bằng các tình huống cụ thể ở phần sau.

## 7. Chạy các tình huống và đối chiếu đúng lớp kết quả

Thực hiện từng hàng độc lập. Chờ lượt trước kết thúc hoặc dừng xong trước khi chọn dữ kiện mới.

| Fixture/thao tác | Kết quả cần đối chiếu | Điều không nên suy ra |
| --- | --- | --- |
| 01 — LF | Ba sản phẩm, đúng tên có dấu và giá | Không chứng minh một dịch vụ HTTP gửi theo cùng chunk |
| 02 — Mỗi chunk một byte | Cùng mảng như 01; tiến độ đi qua nhiều bước hơn | Chunk một byte không phải chế độ cấu hình của mạng thật |
| 03 — Thiếu LF cuối | Thước kẻ vẫn được nhận | Không được bỏ bước flush decoder hay xử lý phần dòng cuối |
| 04 — CRLF | Không xuất hiện CR trong tên; vẫn ba sản phẩm | Không có nghĩa mọi định dạng newline đều được nhận |
| 05 — Dòng JSON bị cắt | JSON; không công bố danh sách | Một dòng đầu hợp lệ chưa làm toàn bộ lượt thành công |
| 06 — Byte sai | UTF8; không công bố danh sách | Không được đổi tên lỗi này thành lỗi HTTP |
| 07 — Dòng quá dài | LINE_LIMIT | Không chờ đến schema để bảo vệ phần dòng đang đệm |
| 08 — Bốn sản phẩm | ROW_LIMIT | Ba dòng đầu chưa được công bố riêng |
| 09 — Nguồn báo lỗi | STREAM; không công bố danh sách | HTTP 200 của Response mô phỏng không bảo đảm body đọc xong |
| 10 — Body null | NO_BODY, bodyUsed vẫn false | Không lẫn với một stream tồn tại nhưng có 0 byte |
| 02 rồi Dừng khi đang chờ | ABORT, nút/selection được mở lại | Dừng không có nghĩa đã đọc đủ danh mục |

Ở kết quả cuối của những lượt có reader, `locked` phải là false. `bodyUsed` thường là true sau đường đọc hoặc hủy đã chạm body; riêng fixture không có body giữ false. Trường `cancel nguồn` và `close nguồn` là bộ đếm của nguồn do ta tự viết, không phải số liệu của trình duyệt cho mọi Response.

Một nguồn đã tự báo lỗi không nhất thiết gọi callback `cancel` của underlying source. Vì thế đừng đặt tiêu chí “mọi lỗi đều phải làm counter cancel tăng”. Tiêu chí đúng trong bài là lỗi được phân loại, reader không còn giữ khóa, giao diện không công bố dữ liệu dở và lượt tiếp theo còn hoạt động.

### Thử một giới hạn nhỏ mà không thay dữ kiện

Trong bản sao HTML, tìm object option của lời gọi `readCatalog` trong handler submit. Giữ nguyên `signal` và toàn bộ callback `onProgress`, chỉ thêm field `maxBytes: 10` sau dòng `signal: controller.signal,`. Không thay các field còn lại hoặc gọi thêm một bộ đọc.

Chạy fixture 01. Kết quả cần có BYTE_LIMIT, danh sách trống và điều khiển phục hồi. Khi thử xong, trả giới hạn về mặc định rồi chạy 01 để xác nhận trường hợp hợp lệ vẫn đạt. Không đưa đích thật vào bài chỉ để tạo lỗi byte lớn hơn.

## 8. Kiểm thử hàm đọc, không gán nhãn browser cho mọi phép thử

Có thể thêm hàm sau vào **cùng script** của bản sao HTML, sau các khai báo trước đó. Nó dùng nguồn byte giả định của bài, không tương tác mạng và không cần đọc các biến giao diện.

```javascript
async function runStreamChecks() {
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("Không đạt: " + label);
    passed++;
  }
  for (const name of ["normal", "tiny", "no-final", "crlf"]) {
    const f = makeFixture(name, {delayMs: 0});
    const result = await readCatalog(f.response);
    check(result.rows.length === 3 &&
      result.rows[0].name === "Bút bi", name + ": dữ liệu");
    check(f.response.bodyUsed && !f.response.body.locked,
      name + ": đã đọc, đã nhả khóa");
  }
  for (const [name, code] of [
    ["bad-json", "JSON"], ["bad-utf8", "UTF8"],
    ["long-line", "LINE_LIMIT"], ["too-many", "ROW_LIMIT"],
    ["read-error", "STREAM"], ["no-body", "NO_BODY"]
  ]) {
    const f = makeFixture(name, {delayMs: 0});
    let observed = "";
    try { await readCatalog(f.response); }
    catch (error) { observed = error.code; }
    check(observed === code, name + ": mã lỗi");
  }
  return {passed};
}
// Trong cùng script của bản sao HTML: await runStreamChecks()
// hoặc runStreamChecks().then(console.log, console.error).
```

Kết quả mong đợi là `{passed: 14}`: tám điều kiện cho bốn đường hợp lệ và sáu điều kiện mã lỗi. Nó chưa kiểm tra nút Dừng, dọn listener bằng một công cụ theo dõi độc lập, hỗ trợ công nghệ trợ giúp, khả năng hiển thị hay độ đúng của HTTP transport.

### Mở rộng ma trận bằng ranh giới nhỏ

Những phép thử dưới đây dùng **bản sao mới** cho mỗi trường hợp:

- Lấy reader nhưng chưa đọc: bộ đọc phải từ chối vì khóa, không chiếm quyền của reader ban đầu.
- Đọc một phần rồi nhả khóa: bộ đọc không được coi đó là body mới.
- Giới hạn byte thấp hơn fixture: lỗi BYTE_LIMIT, không trả mảng một phần.
- Hủy trước khi gọi hàm: ABORT; không đọc danh mục như trường hợp thành công.
- Hủy trong lúc `read()` đang chờ: ABORT; không nhầm kết thúc do hủy với EOF.
- Hai dòng có cùng id: SCHEMA, không giữ cả hai để giao diện tự giải quyết.
- Một chuỗi UTF-8 thiếu byte cuối: UTF8 ở bước flush, không im lặng làm mất phần cuối.
- Callback tiến độ ném lỗi: OBSERVER; đó không phải lỗi nguồn.
- Stream tồn tại nhưng rỗng: trả mảng rỗng theo hợp đồng bài.
- HTTP không đạt hoặc media type không khớp: từ chối trước khi parse bản ghi.

Những nhánh này được thiết kế để kiểm thử bằng constructor nền tảng và fixture đóng. Khi chạy bằng Node, ghi “Node-native Response/streams/decoder” thay vì “đã thử trình duyệt”. Khi thay DOM bằng một object có `textContent` và `replaceChildren`, ghi “DOM shim” thay vì coi đó là layout, focus hoặc bộ đọc màn hình thật.

### Mẫu phiếu ghi bằng chứng

| Mục | Ví dụ cách ghi trung thực |
| --- | --- |
| Môi trường | Tên runtime/trình duyệt và phiên bản thực tế đã chạy |
| Dữ kiện | Fixture 02, mỗi chunk một byte, danh mục cố định |
| Điều kiện | Trả đủ 3 tên tiếng Việt; reader đã nhả khóa |
| Kết quả | Đạt/không đạt, kèm giá trị quan sát |
| Giới hạn | Không có HTTP transport; chưa kiểm tra bàn phím/AT nếu chưa thao tác thật |

Ở lần chuẩn bị tài liệu này, mã được kiểm tra bằng Node-native constructor và các shim có kiểm soát; không thực hiện phép thử vận chuyển HTTP hoặc trải nghiệm trình duyệt thật. Người học cần thực hiện riêng các thao tác bàn phím và quan sát thông báo nếu muốn báo cáo phần trải nghiệm đó. Việc có `label`, style focus và `role="status"` trong mã chưa phải bằng chứng đã đạt yêu cầu tiếp cận.

## 9. Khi nào cần clone, và khi nào chỉ cần chia sẻ dữ liệu?

Với body nhỏ, đã biết giới hạn, `clone()` trước khi đọc có thể tạo hai đường tiêu thụ. Nhưng nó không phải máy quay lại đầu sau khi body đã dùng. Hai nhánh có thể tiêu thụ khác tốc độ; phần chậm có thể gây tích lũy dữ liệu, nên không dùng clone như chiến lược bộ nhớ mặc định cho luồng lớn. [MDN: Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone)

Trong bài, không cần clone cho việc vừa cập nhật số liệu vừa dựng danh sách: callback tiến độ không đọc body, còn danh sách dùng kết quả của một bộ đọc. Nếu muốn kiểm toán dữ liệu, hãy trước hết hỏi điều gì thực sự cần lưu: số bản ghi, tổng byte hay mảng đã kiểm tra. Không nhân đôi stream chỉ để đếm một con số đang có sẵn.

Ví dụ clone nhỏ dưới đây là thí nghiệm độc lập, không gắn thêm vào đường đọc đang chạy:

```javascript
async function compareTwoSmallViews() {
  const first = new Response('{"count":3}', {
    headers: {"Content-Type": "application/json"}
  });
  const second = first.clone(); // Trước mọi lần đọc.
  const [object, text] = await Promise.all([
    first.json(),
    second.text()
  ]);
  return {object, text};
}
// object={count:3}, text='{"count":3}'.
```

Nếu chỉ muốn hai phần của ứng dụng dùng cùng một object, đọc một lần rồi chia sẻ object đó. Nếu cần tránh bên này sửa dữ liệu của bên kia, giải quyết quyền sửa của **giá trị JavaScript** bằng hợp đồng dữ liệu hoặc bản sao phù hợp; không đánh đồng điều đó với clone Response.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân trong thiết kế | Hướng sửa cho phạm vi bài |
| --- | --- | --- |
| Chữ có dấu biến thành ký tự thay thế | Giải mã từng chunk như tài liệu độc lập | Giữ một decoder suốt lượt và flush cuối |
| JSON.parse lỗi dù dữ liệu đủ cuối cùng | Parse theo chunk thay vì theo bản ghi | Tách dòng sau giải mã, giữ phần chờ |
| Mất sản phẩm cuối | Chỉ xử lý khi thấy LF | Ở EOF, xử lý phần cuối còn lại |
| Đọc lại bị TypeError dù bodyUsed từng false | Có reader giữ khóa | Giao body cho một chủ sở hữu, không chỉ kiểm tra cờ |
| Nhả khóa xong vẫn không đọc từ đầu | Đồng nhất release với rewind | Không đọc lại; dùng giá trị đã đọc hoặc nguồn mới |
| Nút Dừng nhưng hiện thông báo hoàn tất | Không kiểm tra signal sau await | Xét hủy cả trước/sau bước đọc |
| Đếm ký tự rồi ghi “byte” | Dùng string.length cho ngân sách truyền vào | Cộng byteLength của chunk |
| Danh mục lỗi vẫn còn ba dòng từ lượt trước | Không xóa kết quả khi bắt đầu/lỗi | Đặt rõ ranh giới kết quả đã công bố |
| Đọc stream nhưng bộ nhớ vẫn tăng mãi | Nối toàn bộ text hoặc giữ mọi snapshot | Xóa phần đã xử lý; đặt giới hạn tổng, dòng, hàng |
| Mỗi lỗi đều bị báo “lỗi mạng” | Catch không phân biệt lớp dữ liệu | Ghi mã quan sát được; không phỏng đoán căn nguyên ngoài fixture |
| clone làm ứng dụng nặng hơn | Hai nhánh chạy khác tốc độ | Chia sẻ dữ liệu sau đọc nếu không cần hai đường byte |
| Test shim đạt rồi ghi “trình duyệt đạt” | Mở rộng phạm vi bằng chứng | Ghi runtime, lớp mô phỏng và phần chưa thử |

Đối với bài này, một cách sửa được coi là đủ khi có dữ kiện tái hiện nhỏ, điều kiện đầu ra và cách kiểm lại đường hợp lệ. Chẳng hạn, sửa lỗi ký tự phải chạy lại cả fixture 01 lẫn 02; sửa nhánh hủy phải chạy lại một lượt thành công sau ABORT để xác nhận trạng thái giao diện đã phục hồi.

## Bài thực hành

Mỗi bài bắt đầu từ bản sao gốc, độc lập với bài khác. Không thay fixture bằng dịch vụ ngoài và không thêm cơ chế gửi dữ liệu.

### Bài 1. Dự đoán trạng thái body trước khi chạy

Cho Response `new Response("abc")`. Viết bộ ba quan sát:

1. Trước khi lấy reader.
2. Sau `getReader()`, chưa `read()`.
3. Sau `releaseLock()`, vẫn chưa `read()`.

Mỗi quan sát gồm `bodyUsed` và `body.locked`. Sau đó chạy `text()` một lần và giải thích tại sao trường hợp này khác việc đã đọc một chunk rồi mới nhả khóa.

**Tiêu chí:** phân biệt khóa và tiêu thụ; không nói nhả khóa làm dữ liệu quay về đầu.

### Bài 2. Thử ngân sách bản ghi mà không thay parser

Giữ fixture 01, gọi hàm đọc với `maxRows: 2`. Dự đoán mã lỗi, số dòng tối đa mà bộ đếm có thể đã báo trước lỗi và việc danh sách chính có được hiện hai sản phẩm hay không.

**Tiêu chí:** mã ROW_LIMIT; danh sách chính trống; giá trị tiến độ không được coi là danh mục được chấp nhận.

### Bài 3. Thêm phép tổng hợp mà không thêm người đọc

Không đổi nguồn và parser. Sau khi `readCatalog` thành công, tính tổng giá từ `result.rows` rồi đưa vào thông báo hoàn tất. Không gọi `response.text()`, `response.json()` hoặc `getReader()` lần nữa.

**Dữ kiện:** ba giá là 5.000, 12.000 và 8.000 đồng. **Đầu ra:** tổng 25.000 đồng; trường hợp lỗi vẫn không công bố tổng của một phần danh mục.

### Bài 4. Chứng minh lỗi UTF-8 có thể xuất hiện ở EOF

Tạo một Response riêng với hai byte `0xe1, 0xbb`, media type đúng của phòng thực hành. Không nối byte cuối. Đưa Response đó cho `readCatalog`.

**Tiêu chí:** UTF8, không phải JSON; reader được nhả khóa; giải thích tại sao kiểm tra từng chunk chưa thay được flush cuối. Chỉ dùng hai byte đã cho, không tạo dữ liệu lớn.

### Bài 5. Ghi phiếu kiểm thử cho hành trình dừng

Dùng fixture 02. Bắt đầu, dừng trong khi đang đọc, rồi chạy fixture 01 đến hết. Ghi hai hàng bằng chứng với: môi trường đã thử, thông báo, số sản phẩm được công bố, trạng thái nút và giới hạn phép thử.

Nếu chỉ có runtime không có trình duyệt, thay bằng thử `AbortController` với fixture và ghi đúng rằng phần bàn phím/DOM thật chưa thử. Không biến một thử nghiệm logic thành bằng chứng trải nghiệm người dùng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

Mở phần này sau khi đã ghi dự đoán. Các hàm lời giải cần tên nội bộ phải đặt trong cùng script của bản sao HTML, sau các khai báo; không gọi chúng song song trên cùng một Response.

### Đối chiếu bài 1

Ba cặp lần lượt là `[false, false]`, `[false, true]`, `[false, false]`. Sau đó `text()` đọc được “abc” vì trước đó chưa tiêu thụ dữ liệu. Nếu `read()` đã được gọi và tiêu thụ đường đọc, nhả khóa không khôi phục phần đã đi qua.

### Đối chiếu bài 2

Ở đường đọc mới, truyền option như sau trong cùng script để tách thử nghiệm khỏi giao diện:

```javascript
async function checkTwoRowBudget() {
  const fixture = makeFixture("normal", {delayMs: 0});
  try {
    await readCatalog(fixture.response, {maxRows: 2});
    throw new Error("Sai: đáng lẽ phải từ chối.");
  } catch (error) {
    if (!(error instanceof ReadFailure) || error.code !== "ROW_LIMIT") {
      throw error;
    }
    return {
      code: error.code,
      locked: fixture.response.body.locked,
      bodyUsed: fixture.response.bodyUsed
    };
  }
}
// {code:"ROW_LIMIT", locked:false, bodyUsed:true}.
```

Callback chỉ được gọi sau khi chunk đã được xử lý thành công; với ngân sách 2, số bản ghi đã báo không thể vượt 2. Vì một chunk có thể chứa ranh giới dòng thứ ba, số liệu cuối **đã báo** không nhất thiết bằng số dòng nội bộ đã parse ngay trước lỗi. Điều chắc chắn của hợp đồng hiện tại là không trả mảng hai dòng cho caller và giao diện không công bố danh sách hai sản phẩm.

### Đối chiếu bài 3

Trong nhánh thành công, sau dòng `const result = await readCatalog(...)`, tính:

```javascript
function summarizeAcceptedRows(result) {
  const total = result.rows.reduce((sum, item) => sum + item.price, 0);
  return "Hoàn tất: " + result.rows.length +
    " sản phẩm, tổng " + total + " đồng.";
}
// Chỉ gọi sau Promise readCatalog fulfilled:
// summarizeAcceptedRows({rows: PRODUCTS}) chứa "25000 đồng".
```

Giới hạn 3 bản ghi và giá tối đa 1.000.000 của bài giúp tổng này nhỏ. Nếu nới hợp đồng dữ liệu, phải xem lại tính đúng của phép tổng; không xem mọi tổng từ các số nguyên là tự động an toàn cho mọi kích thước danh mục.

### Đối chiếu bài 4

```javascript
async function checkTruncatedUTF8() {
  const response = new Response(new Uint8Array([0xe1, 0xbb]), {
    headers: {"Content-Type": "application/x-ndjson"}
  });
  try {
    await readCatalog(response);
    throw new Error("Sai: dữ liệu UTF-8 chưa hoàn chỉnh.");
  } catch (error) {
    if (!(error instanceof ReadFailure) || error.code !== "UTF8") throw error;
    return {code: error.code, locked: response.body.locked};
  }
}
// {code:"UTF8", locked:false}.
```

Decoder đang giữ phần đầu của một ký tự khi chưa EOF. Đến flush, không còn byte nào được phép chờ nên chế độ fatal từ chối. Parser dòng không được nhận một tài liệu đã bị im lặng làm rơi byte.

### Đối chiếu bài 5

Một phiếu hợp lệ có thể ghi: “Đã thử logic hủy bằng Node-native AbortController/Response và nguồn timer giả định; nhận ABORT, không có result.rows; sau đó nguồn mới đọc đủ ba sản phẩm. Chưa kiểm tra nút bằng bàn phím, focus, layout hay AT.”

Nếu thực sự thao tác trình duyệt, ghi đúng phiên bản và quan sát của mình, không chép mẫu “đạt” khi chưa kiểm tra. Hành trình đạt phải bao gồm lượt thành công sau hủy: chỉ nhìn thấy thông báo ABORT không đủ chứng minh trạng thái ứng dụng đã phục hồi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `bodyUsed === false` chưa bảo đảm `response.text()` có thể bắt đầu đọc ngay?
2. Một Response có body null và một Response có stream 0 byte khác nhau thế nào theo hợp đồng phòng thực hành?
3. Vì sao một chunk chứa đủ byte UTF-8 vẫn có thể chưa chứa một bản ghi JSON hoàn chỉnh?
4. `highWaterMark: 0` của nguồn tự tạo có bảo đảm không có bộ đệm mạng hoặc cấp phát trước trong một ứng dụng thật không?
5. Vì sao không đặt điều kiện “counter cancel phải tăng” cho mọi lỗi của nguồn?
6. Nếu chỉ cần tổng số bản ghi cho một phần giao diện khác, có cần clone Response không? Nên chia sẻ gì và lúc nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một reader có thể đang giữ khóa mà chưa đọc, nên `bodyUsed` vẫn false nhưng phương thức tiêu thụ bị từ chối. Phải tổ chức quyền sở hữu thay vì coi một cờ quan sát là quyền đọc độc quyền.
2. Body null không có stream nên hàm báo NO_BODY trước khi lấy reader. Stream tồn tại nhưng rỗng có thể tới EOF bình thường và trả danh mục rỗng; hai cách xử lý là hợp đồng của lab, không phải kết luận chung cho mọi API.
3. Decoder giải quyết ranh giới ký tự, còn bản ghi cần ranh giới dòng và cú pháp đầy đủ. Phải giữ phần văn bản chưa đủ dòng, rồi parse và kiểm tra schema riêng; giải mã đúng không làm JSON tự hoàn chỉnh.
4. Không. Nó chỉ điều khiển chiến lược hàng đợi của nguồn fixture này. HTTP transport, giải nén, nguồn khác và thời điểm cấp phát chunk không được chứng minh bởi tùy chọn đó hoặc bởi test mô hình.
5. Khi nguồn đã tự báo lỗi, callback hủy của underlying source không nhất thiết được gọi thêm. Tiêu chí hữu ích là mã lỗi đúng, reader đã nhả khóa, dữ liệu dở không được công bố và lượt sau chạy được; bộ đếm là quan sát riêng của fixture.
6. Không cần đường byte thứ hai chỉ để đếm. Sau khi bộ đọc hoàn tất và dữ liệu đạt hợp đồng, chia sẻ `result.rows.length` hoặc giá trị đã tính. Nếu cần số liệu tạm thì dùng callback tiến độ và ghi rõ tính tạm, không gọi lại một phương thức tiêu thụ body.

</details>

## Checklist trước khi xuất bản

- [ ] Chọn đường đọc theo đúng định dạng; không áp dụng parser từng dòng lên một mảng JSON trình bày nhiều dòng.
- [ ] Một hàm sở hữu body; kiểm tra null, locked và disturbed mà không chiếm quyền reader đang thuộc nơi khác.
- [ ] Fixture 01 và 02 trả cùng ba sản phẩm, thứ tự, tên tiếng Việt và giá.
- [ ] Giữ một decoder mỗi lượt, dùng stream khi còn chunk và flush khi EOF; hai byte thiếu cuối phải cho UTF8.
- [ ] Nhận LF/CRLF và dòng cuối thiếu LF đúng hợp đồng; không tự bỏ dòng trống hoặc mã trùng.
- [ ] Ngân sách tổng tính bằng byteLength; độ dài dòng tính bằng code unit; kiểm riêng giới hạn 2.048/256/3.
- [ ] JSON, SCHEMA, BYTE_LIMIT, LINE_LIMIT, ROW_LIMIT và lỗi nguồn không bị gom thành “lỗi mạng”.
- [ ] Sau Dừng khi đang chờ, kết quả là ABORT chứ không phải hoàn tất; danh sách chính không chứa dữ liệu dở.
- [ ] `finally` bỏ listener của lượt, chờ dọn dẹp hữu hạn và nhả khóa; không hứa timeout cứng cho mọi nguồn tùy ý.
- [ ] Lượt bắt đầu hoặc lỗi xóa danh mục cũ; lượt thành công sau lỗi/hủy vẫn trả đủ ba sản phẩm và mở lại điều khiển.
- [ ] Thành phần thống kê dùng số liệu/kết quả đã đọc, không thêm consumer hoặc clone body chỉ để đếm.
- [ ] Ghi đúng runtime, constructor và shim đã thử; để NOT_TESTED cho browser/HTTP/bàn phím/AT chưa kiểm chứng.

## Chốt lại đường đi của dữ liệu

Trong phòng thực hành này, “đọc theo luồng” không chỉ là thay `json()` bằng một vòng lặp. Nó là hợp đồng của cả chuỗi:

- Một nơi sở hữu body và dọn reader.
- Byte được đếm trước khi giải mã.
- Decoder giữ trạng thái qua chunk.
- Bộ tách dòng giữ phần chưa hoàn chỉnh, không giữ mọi thứ mãi mãi.
- Từng đối tượng được kiểm tra trước khi vào danh mục.
- Tiến độ tạm không được giả làm dữ liệu hoàn tất.
- Hủy, EOF và lỗi là ba kết quả cần phân biệt.
- Bằng chứng kiểm thử phải mang đúng tên của môi trường đã chạy.

Nếu chưa cần các quyền kiểm soát đó, một đường đọc toàn bộ cho dữ liệu nhỏ có thể đơn giản hơn. Nếu đã chọn stream, hãy viết rõ ranh giới và điều kiện dừng trước, rồi mới nối nó với giao diện.

## Tài liệu tham khảo

- [WHATWG Fetch — Body mixin](https://fetch.spec.whatwg.org/#body-mixin): body, bodyUsed và điều kiện không thể tiêu thụ.
- [WHATWG Streams — Readable streams](https://streams.spec.whatwg.org/index.html#rs-class): reader, các bước đọc và quyền sở hữu stream.
- [WHATWG Encoding — TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder): giải mã phân mảnh, flush và chế độ fatal.
- [MDN — releaseLock](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStreamDefaultReader/releaseLock): phân biệt trả khóa với hủy dữ liệu còn lại.
- [MDN — cancel](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStreamDefaultReader/cancel): hủy reader và kết quả bất đồng bộ.
- [MDN — Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone): hai đường tiêu thụ và lưu ý tốc độ/bộ đệm.

Các nguồn giải thích API nền tảng; danh mục, ngân sách, chính sách công bố nguyên lượt và định dạng dòng cụ thể là thiết kế học tập của bài, không phải quy định áp dụng cho mọi ứng dụng.
