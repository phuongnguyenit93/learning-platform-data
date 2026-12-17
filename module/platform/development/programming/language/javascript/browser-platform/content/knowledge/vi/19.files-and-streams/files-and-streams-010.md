# Giải mã văn bản theo luồng với TextDecoderStream

> **Trọng tâm bài học:** Giữ đúng văn bản UTF-8 khi một ký tự bị chia qua nhiều chunk byte bằng một phiên giải mã có trạng thái. **Nguyên tắc cốt lõi:** Ranh giới chunk không phải ranh giới ký tự hay bản ghi; chỉ công bố kết quả cuối sau khi phiên đã kết thúc thành công theo chính sách lỗi đã chọn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt byte UTF-8, UTF-16 code unit, code point và ranh giới bản ghi qua mẫu 11 byte.
2. Xây dựng pipeline nguồn byte → TextDecoderStream → reader, với một chủ sở hữu reader và cleanup rõ ràng.
3. Kiểm chứng hai chính sách fatal/thay thế, bao gồm lỗi chỉ xuất hiện khi flush cuối luồng.
4. Chọn và kiểm tra ignoreBOM bằng kỳ vọng chuỗi cho BOM đầu phiên và U+FEFF giữa chuỗi.
5. Ngăn commit kết quả khi nguồn, callback hoặc thao tác hủy làm phiên thất bại.
6. Tách trách nhiệm giải mã khỏi tách dòng, đồng thời kiểm tra nội dung qua nhiều cách chia chunk mà không phụ thuộc số chunk đầu ra.

## Phạm vi và bối cảnh

Một tệp văn bản là dãy byte. Giao diện của ứng dụng lại cần chuỗi JavaScript. Khi xử lý theo luồng, hai thế giới ấy không được nối bằng giả định “mỗi chunk là một chuỗi hoàn chỉnh”. Một ký tự có dấu có thể bắt đầu ở chunk này và kết thúc ở chunk tiếp theo.

Trong chương **Tệp và luồng dữ liệu**, bài này tập trung vào đoạn đường từ `ReadableStream` chứa byte đến `ReadableStream` chứa chuỗi. Tình huống xuyên suốt là xem trước một mẫu ghi chú UTF-8 rất nhỏ, hoàn toàn trong bộ nhớ. Ta sẽ giữ nguyên chữ có dấu khi ranh giới byte thay đổi, chủ động chọn chính sách lỗi, và chỉ công bố kết quả sau khi luồng kết thúc thành công.

Đây là kiến thức dùng cho ứng dụng JavaScript trong trình duyệt: một pipeline giải mã có thể đứng trước bộ tách dòng, bộ kiểm tra bản ghi và phần cập nhật DOM. Tuy nhiên, bài không thực hiện tải mạng, tải lên, đọc tệp người dùng hay phân tích định dạng phức tạp. Nguồn dữ liệu của mọi ví dụ đều được viết cố định ngay trong mã.

## 1. Bài toán thật sự nằm ở ranh giới nào?

Hãy xét chuỗi `Café 🌱\n`. Ký hiệu `\n` ở đây biểu diễn một ký tự xuống dòng, không phải hai ký tự gạch chéo và `n` trong dữ liệu.

| Thành phần | Byte UTF-8, viết theo hệ 16 | Số byte | Số code unit trong chuỗi JavaScript |
|---|---|---:|---:|
| `Caf` | `43 61 66` | 3 | 3 |
| `é` | `C3 A9` | 2 | 1 |
| Khoảng trắng | `20` | 1 | 1 |
| `🌱` | `F0 9F 8C B1` | 4 | 2 |
| Xuống dòng | `0A` | 1 | 1 |
| Tổng | `43 61 66 C3 A9 20 F0 9F 8C B1 0A` | 11 | 8 |

Cùng dãy 11 byte ấy có thể đến dưới ba chunk:

```text
Chunk 1: 43 61 66 C3
Chunk 2: A9 20 F0 9F
Chunk 3: 8C B1 0A
```

Chunk đầu chưa có đủ hai byte của `é`. Chunk thứ hai hoàn tất `é`, nhưng mới cung cấp một nửa số byte của `🌱`. Việc chia như vậy không làm dữ liệu UTF-8 tổng thể trở thành sai.

Có bốn ranh giới khác nhau cần phân biệt:

1. **Ranh giới chunk byte:** do nguồn và pipeline quyết định.
2. **Ranh giới mã hóa:** một ký tự Unicode có thể cần nhiều byte.
3. **Ranh giới chuỗi đầu ra:** do bộ giải mã phát ra khi có nội dung giải mã được.
4. **Ranh giới nghiệp vụ:** một dòng ghi chú, một bản ghi hoặc một thông điệp.

Sai lầm thường gặp là dùng ranh giới thứ nhất thay thế cho cả ba ranh giới còn lại. Bộ giải mã xử lý ranh giới mã hóa; nó không tự suy ra bản ghi của ứng dụng.

### 1.1. Vì sao giải mã độc lập từng chunk làm mất thông tin?

Ví dụ nhỏ sau chạy trong môi trường có `TextDecoder`. Kết quả được đổi sang ký pháp `\uFFFD` trước khi in để nhìn rõ vị trí thay thế.

```js
// Ví dụ độc lập: so sánh giải mã riêng lẻ và giải mã liên tục.
const fragments = [
  Uint8Array.of(0x43, 0x61, 0x66, 0xc3),
  Uint8Array.of(0xa9, 0x20, 0xf0, 0x9f),
  Uint8Array.of(0x8c, 0xb1, 0x0a),
];
const show = (s) => JSON.stringify(s).replace(/\uFFFD/g, "\\uFFFD");

const separate = fragments
  .map((bytes) => new TextDecoder("utf-8").decode(bytes))
  .join("");

const decoder = new TextDecoder("utf-8");
let continuous = "";
for (const bytes of fragments) {
  continuous += decoder.decode(bytes, { stream: true });
}
continuous += decoder.decode();

console.log(show(separate));
console.log(show(continuous));
console.assert(separate !== "Café 🌱\n");
console.assert(continuous === "Café 🌱\n");
```

Lần giải mã độc lập đầu tiên coi byte `C3` ở cuối chunk là phần kết thúc bị thiếu. Dù chunk sau có `A9`, kết quả cũ không được sửa ngược lại. Ngược lại, cùng một `TextDecoder` với `stream: true` giữ trạng thái giữa các lần gọi; lần `decode()` cuối cùng báo rằng không còn byte tiếp theo. [Tài liệu `TextDecoder.decode()`](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoder/decode) mô tả hợp đồng của cờ `stream`.

Trong bài, **U+FFFD** là tên mã Unicode của ký tự thay thế. Các chuỗi mã nguồn dùng escape `\uFFFD`, không nhúng trực tiếp hình hiển thị của ký tự đó.

## 2. TextDecoderStream đứng ở đâu trong pipeline?

`TextDecoderStream` ghép một bộ giải mã có trạng thái với giao diện transform: đầu `writable` nhận dữ liệu nhị phân, đầu `readable` trả về chuỗi. Dùng `pipeThrough()` để nối nguồn byte với transform, sau đó đọc đầu ra. Đây là hợp đồng được mô tả trong [WHATWG Encoding, TextDecoderStream](https://encoding.spec.whatwg.org/#interface-textdecoderstream).

```mermaid
flowchart LR
    A[Fixture byte cố định] --> B[ReadableStream byte]
    B --> C[TextDecoderStream UTF-8]
    C --> D[ReadableStream chuỗi]
    D --> E[Reader duy nhất]
    E --> F[Vùng tạm có giới hạn]
    F --> G{Đã kết thúc thành công?}
    G -->|Có| H[Công bố bằng textContent]
    G -->|Không| I[Thông báo lỗi hoặc hủy]
    C --> J[Trạng thái byte chưa hoàn tất]
```

Sơ đồ có một vùng tạm vì demo của chúng ta muốn kết quả cuối mang nghĩa “toàn bộ mẫu đã được giải mã”. Với giao diện chỉ hiển thị tiến độ, có thể trình bày các phần đã nhận sớm hơn, nhưng phải đặt tên rõ rằng đó là nội dung chưa hoàn tất.

### 2.1. Cú pháp và những điều không được suy diễn

```js
// Ví dụ độc lập: chỉ khởi tạo và quan sát cấu hình.
const textTransform = new TextDecoderStream("utf-8", {
  fatal: true,
  ignoreBOM: false,
});
console.assert(textTransform.encoding === "utf-8");
console.assert(textTransform.fatal === true);
console.assert(textTransform.ignoreBOM === false);
console.assert(textTransform.readable instanceof ReadableStream);
console.assert(textTransform.writable instanceof WritableStream);
```

Đối với bài học này, ta luôn chọn nhãn `utf-8` một cách tường minh. Không có bước “thử nhiều encoding cho đến khi trông có vẻ đúng”. Lựa chọn encoding là một phần hợp đồng đầu vào.

| API hoặc giá trị | Vai trò trong bài | Không có nghĩa là |
|---|---|---|
| `new TextDecoderStream("utf-8")` | Tạo một phiên giải mã mới | Tự xác định encoding từ tên tệp |
| `.writable` | Đầu nhận byte của transform | Nơi ghi trực tiếp chuỗi văn bản |
| `.readable` | Đầu phát chuỗi đã giải mã | Luồng chứa từng dòng hoàn chỉnh |
| `pipeThrough(decoder)` | Trả về đầu đọc sau transform | Promise báo toàn bộ công việc đã xong |
| `reader.read()` | Đọc phần đầu ra tiếp theo | Mỗi lần luôn tương ứng một chunk đầu vào |
| `{ done: true }` | Đầu đọc đã hết dữ liệu bình thường | Mọi dữ liệu có đúng ý nghĩa nghiệp vụ |

Đừng gọi `await source.pipeThrough(decoder)` rồi cho rằng đã đợi giải mã xong. Giá trị ấy là một luồng. Điểm hoàn tất trong demo là khi vòng đọc nhận `done: true` và không có lỗi/hủy xảy ra.

### 2.2. Chunk đầu ra không phải đơn vị để kiểm tra nội dung

Với mẫu bị chia giữa ký tự, một số byte đầu vào chỉ được giữ lại để chờ. Do đó đừng đếm số chunk đầu ra rồi so với số chunk đầu vào như một tiêu chí đúng sai.

Trong kiểm thử, ưu tiên bất biến:

```text
Nối mọi phần đầu ra của cùng một phiên giải mã
=
Văn bản mong đợi của toàn bộ dãy byte
```

Cũng không nên dùng `chunk.length` để tuyên bố “đã nhận N byte” hoặc “đã nhận N ký tự nhìn thấy”. Mẫu đầu bài có 11 byte, 8 UTF-16 code unit và 7 code point. Ngay cả số code point cũng không phải số cụm ký tự mà người đọc luôn cảm nhận là một chữ.

## 3. Chính sách lỗi: chấp nhận thay thế hay từ chối cả kết quả?

Hai đầu vào sau khác nhau về bản chất:

```text
Hợp lệ nhưng bị chia: [C3] rồi [A9]
Kết thúc thiếu byte:  [C3] rồi nguồn đóng
```

Trường hợp đầu vẫn có thể thành `é`. Trường hợp thứ hai không có cơ hội nhận byte cuối sau khi nguồn đã đóng.

- `fatal: false` là mặc định. Dữ liệu mã hóa sai có thể dẫn tới U+FFFD trong đầu ra.
- `fatal: true` làm lỗi giải mã khiến transform lỗi với `TypeError`.
- Việc đóng bình thường kích hoạt xử lý phần còn lại; lỗi có thể chỉ lộ ra ở thời điểm này.

Hành vi trên được quy định trong [các thuật toán decode/flush của Encoding Standard](https://encoding.spec.whatwg.org/#decode-and-enqueue-a-chunk). Constructor và hai tùy chọn cũng có trong [tài liệu khởi tạo TextDecoderStream](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoderStream/TextDecoderStream).

### 3.1. Chọn chính sách theo ý nghĩa của kết quả

**Xem trước ghi chú không quan trọng:** cho phép thay thế có thể hữu ích, miễn giao diện nói rõ khả năng có nội dung thay thế. Nó không phục hồi được byte hoặc chữ ban đầu.

**Nhập dữ liệu cần bảo toàn văn bản:** chọn `fatal: true`, giữ kết quả ở vùng tạm và chỉ chấp nhận khi toàn bộ luồng hoàn tất. Nếu giải mã lỗi, người dùng cần biết mẫu không được công bố, thay vì nhận một thông báo “đã nhập xong”.

**Dữ liệu nghiệp vụ đã giải mã thành công:** vẫn cần kiểm tra cấu trúc sau đó. Ví dụ một dòng rỗng hoặc một mã môn học không tồn tại không phải lỗi UTF-8.

| Mẫu nhỏ | Chế độ thay thế | Chế độ fatal |
|---|---|---|
| `43 61 66 C3` rồi `A9` | `Café` | `Café` |
| `41 C3` rồi `28 42` | `A\uFFFD(B` | Promise đọc bị reject |
| `43 61 C3` rồi đóng | `Ca\uFFFD` khi flush | Reject khi xử lý kết thúc |
| Không có byte nào rồi đóng | Chuỗi rỗng | Chuỗi rỗng |

Bảng chỉ mô tả đúng các fixture đã nêu. Không áp dụng công thức “một byte sai luôn bằng một U+FFFD” cho mọi dãy byte.

### 3.2. Không dùng U+FFFD làm công cụ xác nhận nguồn đúng

Một tài liệu hợp lệ có thể chủ động chứa code point U+FFFD. Ngược lại, giải mã sai encoding có thể vẫn cho ra chuỗi mà không báo lỗi. Vì vậy:

- Không có U+FFFD không chứng minh văn bản đúng encoding mong muốn.
- Có U+FFFD không tự chứng minh nguồn bị hỏng.
- `fatal: true` kiểm tra tính giải mã được theo encoding đã chọn, không xác nhận xuất xứ hay nội dung nghiệp vụ.

Nếu yêu cầu là từ chối mã hóa sai, hãy dùng chính sách fatal ngay từ đầu. Việc quét chuỗi sau giải mã là một quy tắc khác và phải được đặt tên riêng.

## 4. BOM: tùy chọn có tên dễ đọc ngược

Với UTF-8, byte đầu `EF BB BF` biểu diễn BOM. Demo chia ngay ba byte này thành nhiều chunk để tránh ngầm giả định rằng BOM luôn đến nguyên khối.

`ignoreBOM: false` mặc định cho phép xử lý BOM đầu vào, nên BOM đầu phiên không xuất hiện trong kết quả. `ignoreBOM: true` bỏ qua cơ chế xử lý đặc biệt đó, nên code point U+FEFF được giữ trong chuỗi. Xem [giải thích tùy chọn `ignoreBOM`](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoderStream/TextDecoderStream#parameters).

```text
Byte: EF | BB | BF 41 0A
ignoreBOM: false  -> "A\n"
ignoreBOM: true   -> "\uFEFFA\n"
```

Đặt một BOM giữa `A` và `B` không giống BOM ở đầu phiên. Fixture giữa chuỗi trong bộ kiểm thử sẽ giữ U+FEFF ở vị trí đó. Đừng dùng `.replaceAll("\uFEFF", "")` như một cách giải mã: thao tác ấy có thể xóa nội dung bên trong một văn bản đã hợp lệ.

Trong dự án thật, hãy ghi quyết định BOM vào hợp đồng. Nếu cần giữ nguyên văn bản ở mức code point, kiểm thử giá trị chuỗi, không chỉ nhìn màn hình vì U+FEFF có thể không có hình hiển thị rõ ràng.

## 5. Kết thúc, lỗi nguồn và hủy không phải cùng một sự kiện

Một pipeline có thể đi tới bốn kết quả thực dụng:

| Kết quả | Ví dụ | Demo công bố văn bản cuối? |
|---|---|---|
| Hoàn tất bình thường | Mọi byte hợp lệ, nguồn đóng | Có |
| Lỗi giải mã | Mẫu thiếu byte với fatal bật | Không |
| Lỗi nguồn | Nguồn mô phỏng báo lỗi sau `A` | Không |
| Hủy do người dùng | Bấm Hủy hoặc AbortSignal | Không |

Chữ `A` đã đọc trước khi nguồn lỗi không đủ để biến một lần xử lý thất bại thành thành công. Đây là lý do phần xem trước và kết quả đã chấp nhận cần tách nhau.

Theo [Streams Standard về pipe chains](https://streams.spec.whatwg.org/#pipe-chains), chuỗi pipe phối hợp áp lực ngược và truyền lỗi/hủy. Trong demo ta giữ tùy chọn truyền mặc định; không dùng `preventCancel`, `preventAbort` hay `preventClose` để che một nhánh lỗi. `signal` cho phép ngắt pipe đang chạy; vòng đọc cũng kiểm tra signal trước khi chấp nhận kết quả.

### 5.1. Quyền sở hữu reader

Sau `getReader()`, chỉ reader đó thực hiện các lần `read()` của phiên. Đừng vừa lấy reader vừa gọi `source.pipeThrough()` trên chính luồng đang bị khóa. Khi đã đi vào pipeline, muốn dừng thì hủy reader đầu ra hoặc abort qua signal, không tranh quyền đọc ở đầu vào.

`releaseLock()` chỉ trả quyền sở hữu. Nó không đồng nghĩa với yêu cầu hủy nguồn. Khi hàm đọc thoát do lỗi xử lý của chính ứng dụng, demo thử `reader.cancel(error)` trước, sau đó mới nhả khóa trong `finally`. Nếu cancel cũng reject vì luồng đã lỗi, lỗi ban đầu vẫn được giữ lại. Cơ chế khóa được định nghĩa ở [Streams Standard, Locking](https://streams.spec.whatwg.org/#locking).

### 5.2. Áp lực ngược không phải giới hạn toàn bộ bộ nhớ

Pipeline có thể phối hợp tốc độ, nhưng nếu ứng dụng cứ nối mọi chuỗi vào một biến vô hạn thì nó vẫn giữ toàn bộ văn bản. Demo cố ý giới hạn cả nguồn lẫn vùng kết quả để dễ kiểm tra:

- Tối đa 24 chunk đầu vào.
- Tối đa 32 byte trong một chunk.
- Tối đa 128 byte cho toàn bộ fixture.
- Tối đa 256 UTF-16 code unit lưu trong vùng tạm.

Đây là giới hạn thiết kế của **bài thực hành**, không phải giới hạn của API và không phải một cam kết định lượng về bộ nhớ nội bộ của trình duyệt. Mẫu cố định lớn nhất chỉ có 11 byte.

## 6. Ví dụ hoàn chỉnh: byte → chuỗi → kết quả được chấp nhận

Lưu nguyên khối dưới đây thành một tài liệu HTML nếu muốn tự chạy trong trình duyệt hỗ trợ các API cần thiết. Tài liệu không nạp thư viện, phông chữ hay tài nguyên ngoài; không gọi mạng và không có ô chọn tệp.

Các nút cho phép chạy một mẫu, hủy lần đang chạy và chạy bộ kiểm thử. Trong khi chạy, điều khiển chọn mẫu bị khóa để không có hai phiên cùng công bố vào một vùng kết quả. Một khoảng nhường task ngắn trong callback giao diện giúp thao tác Hủy có cơ hội được xử lý; khoảng này không tham gia vào tính đúng của giải mã.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử TextDecoderStream offline</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; margin: 1.25rem auto;
      max-width: 58rem; padding: 0 1rem; color: #18222f; }
    .controls { display: flex; flex-wrap: wrap; gap: .75rem; align-items: center; }
    button, select { font: inherit; padding: .4rem .65rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: .75rem;
      background: #f2f5f8; border: 1px solid #bdc8d4; min-height: 2rem; }
    :focus-visible { outline: 3px solid #075bc2; outline-offset: 3px; }
    label { display: inline-flex; gap: .35rem; align-items: center; }
  </style>
</head>
<body>
  <h1>Giải mã UTF-8 theo luồng</h1>
  <p>Chỉ dùng fixture rất nhỏ trong bộ nhớ. Nhật ký là phần xem trước;
    kết quả cuối chỉ được chấp nhận sau khi đọc hết thành công.</p>
  <div class="controls">
    <label for="fixture">Mẫu
      <select id="fixture">
        <option value="split">Chia giữa é và emoji</option>
        <option value="one-byte">Mỗi chunk một byte</option>
        <option value="bom">BOM bị chia ba phần</option>
        <option value="invalid">Byte không hợp lệ</option>
        <option value="truncated">Thiếu byte ở cuối</option>
        <option value="empty">Nguồn rỗng</option>
        <option value="source-error">Nguồn báo lỗi</option>
      </select>
    </label>
    <label><input id="fatal" type="checkbox" checked>fatal</label>
    <label><input id="bom" type="checkbox">ignoreBOM</label>
    <button id="run" type="button">Chạy mẫu</button>
    <button id="cancel" type="button" disabled>Hủy</button>
    <button id="test" type="button">Chạy kiểm thử</button>
  </div>
  <p id="status" role="status" aria-live="polite">Đang kiểm tra API.</p>
  <h2>Kết quả được chấp nhận</h2>
  <pre id="result">Chưa chạy.</pre>
  <h2>Nhật ký phần xem trước</h2>
  <pre id="log" aria-label="Nhật ký phần xem trước"></pre>
<script>
"use strict";

const SAMPLE = [0x43, 0x61, 0x66, 0xc3, 0xa9, 0x20,
  0xf0, 0x9f, 0x8c, 0xb1, 0x0a];
const FIXTURES = new Map([
  ["split", { rows: [[0x43, 0x61, 0x66, 0xc3],
    [0xa9, 0x20, 0xf0, 0x9f], [0x8c, 0xb1, 0x0a]] }],
  ["one-byte", { rows: SAMPLE.map((byte) => [byte]) }],
  ["bom", { rows: [[0xef], [0xbb], [0xbf, 0x41, 0x0a]] }],
  ["invalid", { rows: [[0x41, 0xc3], [0x28, 0x42]] }],
  ["truncated", { rows: [[0x43, 0x61], [0xc3]] }],
  ["empty", { rows: [] }],
  ["source-error", { rows: [[0x41]], failAtEnd: true }],
]);

// Hợp đồng riêng của fixture: đầu vào phải là mảng các mảng số byte.
// Kiểm tra số trước khi Uint8Array có cơ hội ép kiểu/wrap giá trị.
function checkedChunks(rows) {
  if (!Array.isArray(rows)) throw new TypeError("rows phải là mảng");
  if (rows.length > 24) throw new RangeError("Tối đa 24 chunk");
  let total = 0;
  return Array.from(rows, (row) => {
    if (!Array.isArray(row)) throw new TypeError("chunk phải là mảng");
    if (row.length > 32) throw new RangeError("Tối đa 32 byte/chunk");
    for (const byte of row) {
      if (!Number.isInteger(byte) || byte < 0 || byte > 255) {
        throw new TypeError("Mỗi byte phải là số nguyên từ 0 đến 255");
      }
    }
    total += row.length;
    if (total > 128) throw new RangeError("Tối đa 128 byte/fixture");
    return Uint8Array.from(row);
  });
}

function makeByteSource(chunks, failAtEnd = false) {
  let index = 0;
  let stopped = false;
  return new ReadableStream({
    pull(controller) {
      if (stopped) return;
      if (index < chunks.length) {
        controller.enqueue(chunks[index++]);
        return;
      }
      stopped = true;
      if (failAtEnd) controller.error(new Error("SOURCE_FIXTURE"));
      else controller.close();
    },
    cancel() { stopped = true; },
  }, { highWaterMark: 0 });
}

async function decodeRows(rows, options = {}) {
  const { fatal = false, ignoreBOM = false, signal,
    onPiece = () => {}, failAtEnd = false } = options;
  const chunks = checkedChunks(rows);
  const inputBytes = chunks.reduce((sum, chunk) => sum + chunk.byteLength, 0);
  const transform = new TextDecoderStream("utf-8", { fatal, ignoreBOM });
  const source = makeByteSource(chunks, failAtEnd);
  const reader = source.pipeThrough(transform, { signal }).getReader();
  const pieces = [];
  let codeUnits = 0;
  try {
    while (true) {
      signal?.throwIfAborted();
      const { value, done } = await reader.read();
      if (done) break;
      codeUnits += value.length;
      if (codeUnits > 256) throw new RangeError("Vượt giới hạn vùng tạm");
      pieces.push(value);
      await onPiece(value);
      signal?.throwIfAborted();
    }
    signal?.throwIfAborted();
    const text = pieces.join("");
    return { text, pieces, inputBytes, codeUnits,
      codePoints: Array.from(text).length };
  } catch (error) {
    // Có thể đã lỗi sẵn; không để lỗi cancel thay thế lỗi gốc.
    try { await reader.cancel(error); } catch { /* giữ lỗi ban đầu */ }
    throw error;
  } finally {
    reader.releaseLock();
  }
}

// Đối chiếu thủ công cho cùng fixture hữu hạn; không thay thế quản lý pipe.
function manualDecode(rows, options = {}) {
  const chunks = checkedChunks(rows);
  const decoder = new TextDecoder("utf-8", options);
  const pieces = chunks.map((chunk) => decoder.decode(chunk, { stream: true }));
  pieces.push(decoder.decode());
  return pieces.join("");
}

function visible(text) {
  return JSON.stringify(text)
    .replace(/\uFEFF/g, "\\uFEFF")
    .replace(/\uFFFD/g, "\\uFFFD");
}

async function runTests() {
  let passed = 0;
  function equal(actual, expected, label) {
    if (!Object.is(actual, expected)) {
      throw new Error(label + ": " + visible(String(actual))
        + " khác " + visible(String(expected)));
    }
    passed += 1;
  }
  async function rejects(work, predicate, label) {
    try { await work(); }
    catch (error) {
      if (!predicate(error)) throw new Error(label + ": sai loại lỗi");
      passed += 1;
      return;
    }
    throw new Error(label + ": phải bị từ chối");
  }
  const expected = "Café 🌱\n";
  // Mọi vị trí cắt thành hai chunk, kể cả chunk rỗng ở hai đầu.
  for (let cut = 0; cut <= SAMPLE.length; cut += 1) {
    const rows = [SAMPLE.slice(0, cut), SAMPLE.slice(cut)];
    equal((await decodeRows(rows, { fatal: true })).text,
      expected, "split " + cut);
  }
  const valid = await decodeRows(FIXTURES.get("one-byte").rows, { fatal: true });
  equal(valid.text, expected, "một byte/chunk");
  equal(valid.pieces.join(""), expected, "nối phần đầu ra");
  equal(valid.inputBytes, 11, "byte");
  equal(valid.codeUnits, 8, "UTF-16 code unit");
  equal(valid.codePoints, 7, "code point");
  equal((await decodeRows([])).text, "", "nguồn rỗng");
  equal((await decodeRows([[], [0x41], [], [0x0a]])).text,
    "A\n", "chunk rỗng xen kẽ");
  const bomRows = FIXTURES.get("bom").rows;
  equal((await decodeRows(bomRows)).text, "A\n", "BOM mặc định");
  equal((await decodeRows(bomRows, { ignoreBOM: true })).text,
    "\uFEFFA\n", "giữ BOM");
  equal((await decodeRows([[0x41, 0xef], [0xbb, 0xbf, 0x42]])).text,
    "A\uFEFFB", "U+FEFF giữa chuỗi");
  const invalidRows = FIXTURES.get("invalid").rows;
  equal((await decodeRows(invalidRows)).text, "A\uFFFD(B", "thay thế");
  await rejects(() => decodeRows(invalidRows, { fatal: true }),
    (error) => error instanceof TypeError, "fatal byte sai");
  const endRows = FIXTURES.get("truncated").rows;
  equal((await decodeRows(endRows)).text, "Ca\uFFFD", "flush thay thế");
  await rejects(() => decodeRows(endRows, { fatal: true }),
    (error) => error instanceof TypeError, "fatal khi flush");
  await rejects(() => decodeRows([[0x41]], { failAtEnd: true }),
    (error) => error.message === "SOURCE_FIXTURE", "lỗi nguồn");
  const already = new AbortController();
  already.abort();
  await rejects(() => decodeRows([[0x41]], { signal: already.signal }),
    (error) => error.name === "AbortError", "hủy trước khi đọc");
  const during = new AbortController();
  await rejects(() => decodeRows([[0x41], [0x42]], {
    signal: during.signal,
    onPiece() { during.abort(); },
  }), (error) => error.name === "AbortError", "hủy trong callback");
  const consumerError = new Error("CONSUMER_FIXTURE");
  await rejects(() => decodeRows([[0x41]], {
    onPiece() { throw consumerError; },
  }), (error) => error === consumerError, "giữ lỗi consumer");
  await rejects(() => decodeRows([[256]]),
    (error) => error instanceof TypeError, "byte vượt khoảng");
  await rejects(() => decodeRows([[1.5]]),
    (error) => error instanceof TypeError, "byte không nguyên");
  await rejects(() => decodeRows(Array.from({ length: 25 }, () => [])),
    (error) => error instanceof RangeError, "số chunk");
  await rejects(() => decodeRows([Array(33).fill(0x41)]),
    (error) => error instanceof RangeError, "độ dài chunk");
  await rejects(() => decodeRows(Array.from({ length: 5 },
    () => Array(32).fill(0x41))),
    (error) => error instanceof RangeError, "tổng byte");
  equal(manualDecode(FIXTURES.get("split").rows, { fatal: true }),
    expected, "TextDecoder thủ công");
  equal(manualDecode(endRows), "Ca\uFFFD", "flush thủ công");
  await rejects(() => Promise.resolve(manualDecode(endRows, { fatal: true })),
    (error) => error instanceof TypeError, "flush thủ công fatal");
  await rejects(() => Promise.resolve(new TextDecoderStream("not-an-encoding")),
    (error) => error instanceof RangeError, "nhãn encoding sai");
  return passed;
}

const ui = Object.fromEntries(["fixture", "fatal", "bom", "run", "cancel",
  "test", "status", "result", "log"].map((id) => [id, document.getElementById(id)]));
const supported = ["ReadableStream", "WritableStream", "TextDecoderStream",
  "TextDecoder", "AbortController", "AbortSignal"].every((name) => typeof globalThis[name] === "function")
  && typeof AbortSignal.prototype.throwIfAborted === "function";
let current = null;

function setBusy(busy) {
  for (const id of ["fixture", "fatal", "bom", "run", "test"]) {
    ui[id].disabled = busy || !supported;
  }
  ui.cancel.disabled = !busy || !current;
}
function appendLog(line) { ui.log.textContent += line + "\n"; }
function nextTask() { return new Promise((resolve) => setTimeout(resolve, 16)); }

ui.run.addEventListener("click", async () => {
  if (current || !supported) return;
  const fixture = FIXTURES.get(ui.fixture.value);
  if (!fixture) { ui.status.textContent = "Mẫu không hợp lệ."; return; }
  const controller = new AbortController();
  current = controller;
  setBusy(true);
  ui.log.textContent = "";
  ui.result.textContent = "Chưa chấp nhận kết quả của lần này.";
  ui.status.textContent = "Đang giải mã; nhật ký chỉ là phần xem trước.";
  try {
    const result = await decodeRows(fixture.rows, {
      fatal: ui.fatal.checked,
      ignoreBOM: ui.bom.checked,
      failAtEnd: fixture.failAtEnd === true,
      signal: controller.signal,
      async onPiece(piece) {
        appendLog("Xem trước: " + visible(piece));
        await nextTask();
      },
    });
    ui.result.textContent = visible(result.text);
    ui.status.textContent = "Hoàn tất: " + result.inputBytes + " byte, "
      + result.codeUnits + " UTF-16 code unit, " + result.codePoints + " code point.";
  } catch (error) {
    ui.result.textContent = "Không công bố kết quả cuối của lần này.";
    ui.status.textContent = controller.signal.aborted
      ? "Đã hủy. Phần xem trước không phải kết quả đã chấp nhận."
      : "Thất bại: " + error.name + " / " + error.message;
  } finally {
    current = null;
    setBusy(false);
  }
});
ui.cancel.addEventListener("click", () => {
  if (!current) return;
  current.abort();
  ui.cancel.disabled = true;
  ui.status.textContent = "Đang kết thúc lần đã yêu cầu hủy.";
});
ui.test.addEventListener("click", async () => {
  if (current || !supported) return;
  setBusy(true);
  ui.status.textContent = "Đang kiểm thử các fixture cố định.";
  try { ui.status.textContent = "PASS: " + await runTests() + " kiểm tra."; }
  catch (error) { ui.status.textContent = "FAIL: " + error.message; }
  finally { setBusy(false); }
});
setBusy(false);
ui.status.textContent = supported
  ? "Sẵn sàng. Không có yêu cầu mạng hoặc quyền truy cập tệp."
  : "Môi trường thiếu API cần thiết; các nút chạy đã tắt.";
</script>
</body>
</html>
```

### 6.1. Đọc phần lõi theo thứ tự sở hữu dữ liệu

`checkedChunks()` kiểm tra mảng và giá trị số trước khi chuyển sang `Uint8Array`. Nếu chuyển ngay `256` bằng `Uint8Array.from()`, sự ép kiểu có thể làm biến đổi ý nghĩa đầu vào. Bài không biến lỗi hợp đồng thành một byte hợp lệ một cách im lặng.

Mỗi lần gọi tạo các `Uint8Array` mới, một nguồn mới và một `TextDecoderStream` mới. Sau lỗi fatal, không nối tiếp fixture tiếp theo vào decoder cũ. Một phiên độc lập luôn có điểm bắt đầu rõ ràng, đặc biệt quan trọng với trạng thái BOM và byte chưa hoàn tất.

`makeByteSource()` chỉ phát những mảng nhỏ đã kiểm tra. Nó không biết DOM, không truy cập tệp và không tạo thêm byte ngoài fixture. `highWaterMark: 0` là một lựa chọn của nguồn mô phỏng để hạn chế đọc trước ở hàng đợi nguồn; nó không có nghĩa mọi hàng đợi trong pipeline đều rỗng.

`decodeRows()` sở hữu reader từ lúc lấy khóa đến `finally`. Callback `onPiece` có thể bất đồng bộ; hàm chờ callback trước khi lặp tiếp, thay vì khởi tạo hàng loạt công việc không được theo dõi. Toàn bộ vùng tạm chỉ trở thành `text` được trả về khi đã đọc hết.

Phần UI chỉ chọn một khóa trong `FIXTURES`; nó không diễn giải văn bản nhập tự do thành mã. Kết quả và nhật ký đều đi qua `textContent`, nên dữ liệu được hiển thị như văn bản, không được coi là HTML.

### 6.2. Quan sát có chủ đích

Thử các ca theo thứ tự, giữ nguyên dữ liệu fixture:

1. **Chia giữa é và emoji:** bật fatal, kết quả cuối phải là `"Café 🌱\n"`.
2. **Mỗi chunk một byte:** vẫn cùng văn bản; đừng yêu cầu cùng số dòng nhật ký với ca trước.
3. **BOM bị chia:** so sánh khi bật/tắt ignoreBOM, nhìn `\uFEFF` trong biểu diễn kết quả.
4. **Byte không hợp lệ:** tắt fatal để thấy `\uFFFD`; bật fatal để thấy phiên thất bại.
5. **Thiếu byte ở cuối:** chú ý đây là lỗi khi kết thúc, không nhất thiết lúc nhận byte `C3`.
6. **Nguồn rỗng:** chuỗi `""` vẫn là một kết quả hoàn tất hợp lệ.
7. **Nguồn báo lỗi:** dù nhật ký có thể đã có một phần xem trước, không có kết quả cuối.
8. **Hủy:** chọn mẫu nhiều chunk rồi yêu cầu hủy trong lúc trạng thái đang chạy. Nếu mẫu đã hoàn tất thì nút Hủy đã tắt; không mô tả một lần hoàn tất cũ là vừa được hủy.

Không gán ý nghĩa nghiệp vụ cho thứ tự chi tiết của các task hay số chunk đã đọc trước khi một thao tác hủy được xử lý. Kiểm thử hủy tự động trong demo cố ý gọi abort ngay tại callback để có điều kiện kích hoạt rõ ràng.

### 6.3. Giao diện đang cam kết điều gì?

Vùng “Kết quả được chấp nhận” hiển thị biểu diễn JSON của chuỗi, không phải bản dàn trang của văn bản. Cách này giúp quan sát chuỗi rỗng, xuống dòng và BOM. `visible()` chỉ phục vụ quan sát; nó không tham gia vào byte đầu vào hoặc văn bản được giải mã.

`role="status"` và nhãn điều khiển làm mục đích của giao diện rõ hơn. Tuy vậy, việc có các thuộc tính này không thay cho kiểm thử bàn phím và công nghệ hỗ trợ trên trình duyệt đích. Nhật ký không đặt live region cho mọi chunk để tránh chủ động yêu cầu đọc liên tục từng phần nhỏ.

## 7. Vì sao bộ kiểm thử không khẳng định số chunk đầu ra?

Bộ kiểm thử nhắm vào hợp đồng quan sát được của bài:

| Nhóm | Điều cần chứng minh | Điều không suy ra từ đó |
|---|---|---|
| 12 vị trí cắt | Mọi vị trí cắt hai phần của mẫu 11 byte đều giữ nguyên văn bản | Mọi văn bản Unicode trên mọi trình duyệt đã được kiểm hết |
| Một byte mỗi chunk | Trạng thái giải mã đi qua nhiều ranh giới | Số chunk đầu ra bằng 11 |
| BOM | Hai lựa chọn cho kết quả mong đợi với mẫu UTF-8 này | Decoder tự đoán mọi encoding |
| Byte sai và EOF | Khác biệt thay thế/fatal được quan sát | Mọi `TypeError` đều là lỗi UTF-8 |
| Lỗi nguồn và callback | Không trả kết quả thành công, giữ lỗi gốc | Cơ chế mạng hay hệ thống tệp đã được kiểm thử |
| AbortSignal | Cả hủy trước và hủy trong đọc đều làm phiên bị từ chối | Độ trễ hủy ngoài đời đã được đo |
| Giới hạn fixture | Đầu vào ngoài hợp đồng bị từ chối có chủ đích | Có một hạn mức bộ nhớ trình duyệt chính xác |

Với bộ mã nguyên khối ở trên, `runTests()` có **39 kiểm tra**. Một vòng lặp đóng góp 12 kiểm tra, các phép kiểm tra còn lại bao phủ nội dung, thống kê, BOM, lỗi, hủy và validation. Thông báo PASS chỉ áp dụng cho bộ fixture này trong môi trường thực sự chạy nó.

Có thể chạy phần lõi và bộ kiểm thử bằng một runtime có các Web Streams và Encoding API tương ứng. Kết quả như vậy kiểm tra logic với các API của runtime đó. Nó không tự chứng minh hành vi DOM, lịch task giao diện, hiển thị CSS, bàn phím, công nghệ hỗ trợ hay khả năng tương thích của một trình duyệt cụ thể.

### 7.1. Kiểm tra lỗi theo ngữ cảnh, không theo tên đơn lẻ

`TypeError` trong ca fatal của bộ kiểm thử có ý nghĩa vì nguồn byte đã biết và kỳ vọng đã xác định. Trong ứng dụng tổng quát, `TypeError` còn có thể đến từ đầu vào sai kiểu hoặc cách dùng API sai.

Vì vậy thông báo UI trong demo dùng “Thất bại” kèm tên lỗi, không kết luận mọi lỗi có tên `TypeError` đều chứng minh tệp UTF-8 bị hỏng. Muốn phân loại sâu hơn, cần biết giai đoạn đang chạy và hợp đồng của nguồn.

### 7.2. Tại sao không chỉ so sánh với TextDecoder thủ công?

Hai cách cùng dùng một quy tắc giải mã nên có thể cùng mang một lỗi cấu hình của ứng dụng. Bộ kiểm thử có cả kết quả mong đợi độc lập như `"Café 🌱\n"`, `"Ca\uFFFD"`, `"A\uFEFFB"`, rồi mới bổ sung đối chiếu với cách thủ công.

`manualDecode()` chỉ làm đối chứng trên các mảng hữu hạn đã có sẵn. Nó không cung cấp reader, signal, truyền hủy hay áp lực ngược của một pipeline thật. Khi thay một API bằng cách khác, phải đánh giá cả quản lý vòng đời, không chỉ kết quả nối chuỗi.

## 8. Nối sang tách dòng mà không nhầm chunk với dòng

Giải mã là bước trước tách dòng. Nếu đầu ra hiện là `"Môn A\r"` và phần tiếp theo là `"\nMôn B"`, ứng dụng phải giữ phần dòng chưa đủ. Chia trực tiếp từng chunk theo `"\n"` rồi coi phần cuối của mỗi chunk là một dòng hoàn chỉnh sẽ tạo bản ghi sai.

Đoạn minh họa sau **chỉ nhận chuỗi**, không nhận byte. Nó chấp nhận LF và CRLF, giữ nội dung dòng cuối không có LF và không tạo một dòng rỗng giả sau LF cuối. Giới hạn 80 code unit áp dụng cho nội dung một dòng; CR trước LF là dấu phân cách, không tính vào nội dung. Đây là quy ước minh họa của bài, không phải bộ phân tích CSV hoặc giao thức tổng quát.

```js
// Ví dụ độc lập: mô hình tách dòng sau bước giải mã.
function collectExampleLines(parts) {
  const lines = [];
  let pending = "";
  function accept(line) {
    if (line.length > 80) throw new RangeError("Dòng vượt 80 code unit");
    lines.push(line);
    if (lines.length > 8) throw new RangeError("Tối đa 8 dòng trong mẫu");
  }
  for (const part of parts) {
    if (typeof part !== "string") throw new TypeError("Cần chunk chuỗi");
    pending += part;
    let at;
    while ((at = pending.indexOf("\n")) !== -1) {
      let line = pending.slice(0, at);
      pending = pending.slice(at + 1);
      if (line.endsWith("\r")) line = line.slice(0, -1);
      accept(line);
    }
    // Cho phép một CR đang chờ LF ở ranh giới chunk.
    const lengthWithoutPossibleCR = pending.endsWith("\r")
      ? pending.length - 1 : pending.length;
    if (lengthWithoutPossibleCR > 80) throw new RangeError("Dòng chưa hết quá dài");
  }
  // Nếu không có LF sau cùng thì CR cuối vẫn là nội dung.
  if (pending !== "") accept(pending);
  return lines;
}
console.assert(JSON.stringify(collectExampleLines(["Môn A\r", "\nMôn B"]))
  === JSON.stringify(["Môn A", "Môn B"]));
console.assert(JSON.stringify(collectExampleLines(["A\n"])) === '["A"]');
console.assert(JSON.stringify(collectExampleLines([])) === '[]');
```

Ví dụ này dùng một mảng chuỗi nhỏ có sẵn để làm lộ vấn đề ranh giới. Nó không phải transform sản xuất hoàn chỉnh và không có cam kết bộ nhớ cho dữ liệu bên ngoài: một `part` đã quá lớn vẫn phải tồn tại trước khi hàm kiểm tra. Demo chính không gọi hàm này, nên cần phân biệt hai phạm vi kiểm thử.

Luồng ứng dụng hợp lý có thể là:

```text
byte UTF-8
→ giải mã có trạng thái
→ tách dòng có trạng thái riêng
→ kiểm tra bản ghi theo hợp đồng ứng dụng
→ cập nhật giao diện bằng văn bản
```

Không chuyển trách nhiệm tách dòng, kiểm tra JSON hay xác thực dữ liệu sang `TextDecoderStream`. Thành công ở một bước chỉ cấp đầu vào cho bước tiếp theo.

## Lỗi thường gặp và cách sửa

### Mất dấu khi đổi kích thước chunk

**Dấu hiệu:** mẫu có dấu đúng khi đọc cả khối, sai khi chia nhỏ.

**Nguyên nhân thường cần kiểm tra:** đang tạo `TextDecoder` mới cho từng chunk hoặc quên `stream: true` trong cách thủ công.

**Cách sửa:** dùng một phiên `TextDecoderStream` cho toàn bộ dãy byte; giữ nguyên fixture và chạy mọi vị trí cắt. Đừng “sửa dấu” bằng thay chuỗi sau giải mã.

### Đọc hết nhưng không thấy lỗi phần cuối bị thiếu

**Dấu hiệu:** cách thủ công trả `Ca`, bỏ qua byte `C3` cuối.

**Nguyên nhân cần kiểm tra:** quên lần flush `decoder.decode()` không đối số. Byte chưa hoàn tất vẫn còn trong trạng thái.

**Cách sửa:** báo kết thúc đúng một lần sau các lần `stream: true`; với pipeline, phải đọc tới khi hoàn tất hoặc nhận lỗi, không bỏ vòng đọc giữa chừng rồi ghi “xong”.

### ignoreBOM cho kết quả ngược mong đợi

**Dấu hiệu:** bật `ignoreBOM` rồi chuỗi có thêm U+FEFF đầu tiên.

**Nguyên nhân:** hiểu tên tùy chọn là “xóa BOM” thay vì bỏ qua xử lý đặc biệt BOM.

**Cách sửa:** đặt `ignoreBOM: false` để bỏ BOM đầu phiên, hoặc `true` nếu hợp đồng cần giữ nó. Giữ ca kiểm thử có biểu diễn `\uFEFF`; đừng chỉ so bằng hình hiển thị.

### Pipeline bị khóa

**Dấu hiệu:** một thao tác đọc hoặc pipe ném lỗi trước khi xử lý dữ liệu.

**Nguyên nhân cần kiểm tra:** đã lấy reader/writer khác trên cùng đầu stream, hoặc nguồn vẫn do pipe/reader của phiên trước giữ khóa. Một stream đã đóng nhưng không bị khóa không tự động gây lỗi khóa; nó chỉ không cung cấp lại dữ liệu cũ.

**Cách sửa:** để một hàm sở hữu reader và nhả khóa trong `finally`; mỗi lần chạy tạo nguồn và decoder mới.

### Có phần xem trước nên báo thành công quá sớm

**Dấu hiệu:** nhật ký hiện `A`, sau đó nguồn lỗi nhưng UI vẫn ghi “hoàn tất”.

**Nguyên nhân:** coi callback đầu ra đầu tiên là tín hiệu thành công của toàn bộ công việc.

**Cách sửa:** commit sau EOF thành công; callback chỉ cập nhật vùng xem trước. Khi lỗi/hủy, giữ trạng thái thất bại của lần đó.

### Dùng stream nhưng vẫn giữ văn bản không giới hạn

**Dấu hiệu:** mọi phần đầu ra đều được nối vào một biến hoặc một nhật ký tồn tại mãi.

**Nguyên nhân:** nhầm áp lực ngược với chính sách lưu giữ dữ liệu của ứng dụng.

**Cách sửa:** đặt giới hạn riêng cho đầu vào, phần chờ và phần hiển thị; nếu cần xử lý dài, tiêu thụ từng bản ghi và chỉ giữ dữ liệu cần thiết. Không đoán dung lượng heap từ một ngưỡng code unit.

### Bắt lỗi quá rộng rồi đổi thành chuỗi rỗng

**Dấu hiệu:** nguồn rỗng thành công và nguồn lỗi đều trả cùng `""`.

**Nguyên nhân:** `catch { return ""; }` xóa thông tin kết quả.

**Cách sửa:** để Promise reject hoặc trả một kiểu kết quả có trạng thái phân biệt rõ. Chuỗi rỗng là dữ liệu hợp lệ, không phải mã lỗi.

## Bài thực hành

Các bài độc lập chỉ dùng những fixture rất nhỏ có sẵn. Không cần tải dữ liệu từ mạng, chọn tệp, dán nội dung tùy ý hay tăng kích thước vượt giới hạn của demo. Thực hiện trên bản sao demo khi tự học.

### Bài 1. Bốn byte của emoji qua bốn chunk

Dùng byte `F0 9F 8C B1` của `🌱`. Chia thành bốn mảng một byte và giải mã với fatal bật.

Yêu cầu:

- Văn bản cuối là đúng một code point `🌱`.
- `text.length` là 2 và tổng byte là 4.
- Không khẳng định có bốn chunk chuỗi đầu ra.

### Bài 2. Sửa một cách giải mã quên flush

Với `[[0x43, 0x61], [0xc3]]`, một hàm thủ công chỉ lặp `decode(chunk, { stream: true })` rồi trả kết quả.

Yêu cầu:

- Thêm đúng bước báo kết thúc.
- Khi fatal tắt, kết quả là `Ca\uFFFD`.
- Khi fatal bật, hàm phải ném lỗi thay vì trả chuỗi thành công.

### Bài 3. Hợp đồng BOM cho trang xem trước

Trang muốn bỏ BOM ở đầu nhưng giữ U+FEFF ở giữa văn bản. Kiểm tra hai fixture:

```text
A: [EF] [BB] [BF 41]
B: [41 EF] [BB BF 42]
```

Chọn tùy chọn và viết hai kỳ vọng chuỗi. Không được dùng replace để xóa U+FEFF sau giải mã.

### Bài 4. Consumer không nhận được kết quả thành công khi lỗi

Dùng `decodeRows()` với `[[0x41], [0x42]]`. Tại `onPiece`, ném một đối tượng lỗi riêng do bài tạo ra.

Yêu cầu:

- Promise bị reject bằng đúng đối tượng đó.
- Biến lưu kết quả cuối ở bên gọi không được cập nhật.
- Giải thích vì sao cleanup không được ném đè một lỗi cancel lên lỗi gốc.

### Bài 5. Tách dòng sau giải mã

Tạo một fixture byte UTF-8 cho `A\r\nB` bằng các mảng `[[0x41, 0x0d], [0x0a, 0x42]]`. Dùng decoder của demo rồi đưa `pieces` sang `collectExampleLines()`.

Yêu cầu:

- Kết quả là `["A", "B"]` dù CR và LF nằm ở hai chunk byte.
- Fixture `[[0x41, 0x0a]]` cho `["A"]`, không tự sinh thêm dòng rỗng.
- Giải thích vì sao bộ giải mã không chịu trách nhiệm nhận biết CRLF.

## Đáp án gợi ý cho bài thực hành

Phần dưới dùng các hàm của demo; bài 5 cần thêm hàm tách dòng ở mục 8. Đặt đoạn kiểm tra sau phần định nghĩa các hàm trong một bản sao demo, không chạy trước khi khai báo hàm có sẵn. Các kỳ vọng là giá trị chuỗi, không phải ảnh chụp màn hình.

<details>
<summary>Bài 1: giữ nguyên một code point qua bốn chunk byte</summary>

```js
async function answer1() {
  const result = await decodeRows([[0xf0], [0x9f], [0x8c], [0xb1]],
    { fatal: true });
  if (result.text !== "🌱" || result.inputBytes !== 4
      || result.codeUnits !== 2 || result.codePoints !== 1) {
    throw new Error("Bài 1 chưa đúng");
  }
  return result.text;
}
```

Bốn là số chunk đầu vào của fixture, không phải một lời hứa về số lần callback đầu ra. Một code point ngoài BMP dùng hai UTF-16 code unit trong chuỗi JavaScript.

</details>

<details>
<summary>Bài 2: flush là điểm kiểm tra phần cuối, không phải thao tác trang trí</summary>

```js
function answer2(fatal) {
  const decoder = new TextDecoder("utf-8", { fatal });
  const chunks = [Uint8Array.of(0x43, 0x61), Uint8Array.of(0xc3)];
  let text = "";
  for (const chunk of chunks) text += decoder.decode(chunk, { stream: true });
  text += decoder.decode();
  return text;
}
if (answer2(false) !== "Ca\uFFFD") throw new Error("Bài 2 thay thế sai");
let fatalRejected = false;
try { answer2(true); }
catch (error) { fatalRejected = error instanceof TypeError; }
if (!fatalRejected) throw new Error("Bài 2 phải lỗi khi flush fatal");
```

Không được sửa thành `catch { return text; }`, vì như vậy hàm sẽ biến một lần giải mã thất bại thành kết quả có vẻ hợp lệ.

</details>

<details>
<summary>Bài 3: bỏ BOM đầu phiên, không xóa nội dung giữa chuỗi</summary>

```js
async function answer3() {
  const options = { fatal: true, ignoreBOM: false };
  const a = await decodeRows([[0xef], [0xbb], [0xbf, 0x41]], options);
  const b = await decodeRows([[0x41, 0xef], [0xbb, 0xbf, 0x42]], options);
  if (a.text !== "A" || b.text !== "A\uFEFFB") {
    throw new Error("Bài 3 sai hợp đồng BOM");
  }
  return [a.text, b.text];
}
```

Decoder giữ trạng thái xuyên chunk nên BOM đầu phiên vẫn được nhận diện dù bị chia. U+FEFF xuất hiện sau `A` không phải BOM đầu phiên trong fixture này.

</details>

<details>
<summary>Bài 4: không làm mất lỗi consumer và không commit kết quả dang dở</summary>

```js
async function answer4() {
  const expectedError = new Error("STOP_PREVIEW_FIXTURE");
  let committed = null;
  let caught;
  try {
    const result = await decodeRows([[0x41], [0x42]], {
      onPiece() { throw expectedError; },
    });
    committed = result.text;
  } catch (error) { caught = error; }
  if (caught !== expectedError || committed !== null) {
    throw new Error("Bài 4 không bảo toàn trạng thái lỗi");
  }
  return true;
}
```

Lỗi của thao tác đọc/xử lý là nguyên nhân chính. Cleanup được thử để dừng tài nguyên đang sở hữu; nếu nguồn đã lỗi, lỗi cleanup chỉ là hệ quả. Việc giữ lỗi chính giúp bên gọi hiểu đúng lần xử lý thất bại ở đâu.

</details>

<details>
<summary>Bài 5: ghép hai tầng trạng thái khác nhau</summary>

```js
async function answer5() {
  const a = await decodeRows([[0x41, 0x0d], [0x0a, 0x42]], { fatal: true });
  const b = await decodeRows([[0x41, 0x0a]], { fatal: true });
  const linesA = collectExampleLines(a.pieces);
  const linesB = collectExampleLines(b.pieces);
  if (JSON.stringify(linesA) !== '["A","B"]'
      || JSON.stringify(linesB) !== '["A"]') {
    throw new Error("Bài 5 tách dòng sai");
  }
  return [linesA, linesB];
}
```

Decoder giữ trạng thái byte của UTF-8. Bộ tách dòng giữ phần chuỗi chưa có dấu kết thúc dòng. Đây là hai trách nhiệm riêng; đổi cách chia chunk ở một tầng không được làm đổi văn bản hoặc bản ghi cuối của fixture.

</details>

## Câu hỏi tự kiểm tra

Hãy tự giải thích bằng mẫu nhỏ, thay vì chỉ nhớ tên API. Đây là câu hỏi về hợp đồng và quyết định thiết kế, không yêu cầu viết lại bài thực hành.

1. Vì sao `[C3]` chưa thể bị kết luận sai trước khi biết còn `[A9]` phía sau hay không?
2. Một nguồn đóng bình thường có thể khiến phiên fatal thất bại không? Ca nào trong demo chứng minh?
3. Vì sao `await pipeThrough()` không phải điểm hoàn tất của tác vụ?
4. `releaseLock()` và `cancel()` khác nhau ở ý định nào?
5. Vì sao 11 byte của mẫu không được báo là 11 ký tự người dùng nhìn thấy?
6. Nếu callback đã hiển thị một phần rồi nguồn lỗi, vùng nào có thể giữ nội dung và phải gắn ý nghĩa gì?
7. Vì sao việc nối tất cả chunk vào một mảng vẫn giữ toàn bộ kết quả dù dùng Streams?
8. Khi UTF-8 hợp lệ nhưng dòng có cấu trúc sai, bước nào phải từ chối bản ghi?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ dữ kiện để quyết định.** C3 là byte mở đầu chuỗi hai byte; A9 tiếp theo sẽ hoàn tất é. Decoder giữ trạng thái chờ, còn EOF mới buộc xử lý phần thiếu.
2. **Có: nguồn truncated.** Nguồn đóng sau C3 trong mẫu Ca; flush phát hiện chuỗi chưa đủ và fatal khiến phép đọc reject. Nguồn đóng không đồng nghĩa giải mã thành công.
3. **pipeThrough() trả về ReadableStream, không phải Promise hoàn tất.** await không tiêu thụ đầu ra; demo phải đọc đến done và không có lỗi/hủy trước khi commit.
4. **releaseLock() trả quyền đọc; cancel() yêu cầu ngừng quan tâm tới dữ liệu.** Chỉ nhả khóa không yêu cầu nguồn dừng. Demo thử cancel ở nhánh lỗi rồi luôn nhả khóa trong finally.
5. **Các đại lượng đếm khác nhau.** Mẫu có 11 byte, 8 UTF-16 code unit, 7 code point; xuống dòng cũng có code point. Số cụm ký tự cảm nhận cần quy tắc phân đoạn khác, không suy từ số byte.
6. **Chỉ vùng nhật ký xem trước có thể giữ phần đã nhận.** Nó phải được ghi rõ là chưa hoàn tất; vùng kết quả cuối không được nhận commit của phiên thất bại. Đây là hợp đồng giao diện của demo.
7. **Áp lực ngược điều phối tốc độ, không xóa dữ liệu ứng dụng đang giữ.** Mảng pieces và nhật ký vẫn giữ nội dung cho đến khi ứng dụng bỏ chúng. Bài dùng fixture nhỏ cùng giới hạn riêng, không suy ra hạn mức heap.
8. **Bước kiểm tra cấu trúc/nghiệp vụ sau giải mã phải từ chối.** Bộ tách dòng nhận biết dấu phân cách; bộ kiểm tra bản ghi quyết định dòng có hợp đồng hợp lệ không. Decoder chỉ xử lý mã hóa.

</details>

## Checklist trước khi xuất bản

Dùng các ca cố định để rà soát bản sao demo; chỉ đánh dấu khi có bằng chứng cho đúng môi trường đang chạy.

- [ ] Khai báo utf-8 và chính sách fatal rõ ràng, không tự dò encoding bằng hình hiển thị.
- [ ] Giữ nguyên văn bản Café 🌱 khi kiểm tra cả 12 vị trí cắt mẫu và ca một byte/chunk.
- [ ] Đối chiếu chuỗi nối cuối cùng, không yêu cầu số chunk đầu vào bằng số chunk đầu ra.
- [ ] Phân biệt kết quả chuỗi rỗng thành công với Promise bị reject.
- [ ] Thử byte sai giữa luồng và byte thiếu tại EOF ở cả chế độ fatal lẫn thay thế.
- [ ] Kiểm tra BOM bị chia và U+FEFF giữa chuỗi bằng biểu diễn escape, không xóa U+FEFF hàng loạt.
- [ ] Mỗi lần chạy có nguồn/decoder mới, chỉ một reader và releaseLock trong finally.
- [ ] Thử hủy trước đọc, hủy trong callback và lỗi callback; giữ nguyên lỗi gốc nếu cleanup cũng lỗi.
- [ ] Chỉ cập nhật kết quả cuối sau khi đọc hết thành công; nhãn phần xem trước vẫn rõ khi nguồn lỗi.
- [ ] Giữ các giới hạn 24 chunk, 32 byte/chunk, 128 byte/fixture và 256 code unit vùng tạm của demo; không mở rộng sang đầu vào tùy ý.
- [ ] Khi nối bộ tách dòng, kiểm tra CRLF bị chia, dòng cuối thiếu LF và LF cuối không sinh dòng rỗng giả.
- [ ] Ghi đúng phạm vi kiểm chứng: Node/DOM shim không thay thế chạy trình duyệt đích, bàn phím, công nghệ hỗ trợ, CSS hay đo hiệu năng; không thêm yêu cầu mạng vào fixture offline.

Nếu hoàn thành checklist và giải thích được các đáp án, bạn đã nắm ý chính: **giữ trạng thái giải mã qua ranh giới byte, xử lý kết thúc rõ ràng, và không nhầm phần xem trước với một kết quả đã hoàn tất**.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu kỹ thuật gốc hoặc tài liệu API của nhà phát triển. Hành vi chuẩn nằm ở WHATWG; khả năng chạy thực tế vẫn cần kiểm tra trong môi trường đích.

1. [WHATWG Encoding: giao diện TextDecoderStream](https://encoding.spec.whatwg.org/#interface-textdecoderstream), đầu vào/đầu ra và xử lý lỗi của transform.
2. [WHATWG Encoding: TextDecoder và decode](https://encoding.spec.whatwg.org/#interface-textdecoder), đối chiếu cách dùng `stream: true` và lần flush cuối.
3. [WHATWG Encoding: UTF-8 decoder](https://encoding.spec.whatwg.org/#utf-8-decoder), quy tắc giải mã làm nền cho các fixture byte.
4. [WHATWG Streams: ReadableStream.pipeThrough](https://streams.spec.whatwg.org/#rs-pipe-through), cách nối transform và tùy chọn pipe.
5. [WHATWG Streams: pipe chains và áp lực ngược](https://streams.spec.whatwg.org/#pipe-chains), cơ chế phối hợp các đầu trong pipeline.
6. [WHATWG Streams: locking](https://streams.spec.whatwg.org/#locking), quyền sở hữu reader/writer.
7. [MDN: TextDecoderStream constructor](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoderStream/TextDecoderStream), tra cứu cú pháp và tùy chọn.
8. [MDN: TextDecoder.decode](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoder/decode), tham số `stream` và giá trị trả về.
