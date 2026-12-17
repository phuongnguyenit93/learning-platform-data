# Xem trước, tải xuống và đặt tên tệp từ trình duyệt

> **Trọng tâm bài học:** Tách rõ byte của Blob, nội dung xem trước, tên đề nghị và kết quả lưu ngoài trang để mỗi thông báo có đúng bằng chứng. **Nguyên tắc cốt lõi:** Chỉ tạo liên kết tải sau khi bản mẫu sẵn sàng, để người dùng chủ động kích hoạt và giữ object URL tới khi mọi consumer trong giao diện đã kết thúc dùng nó.

## Mục tiêu học tập

- Phân biệt dữ liệu Blob, nội dung xem trước và tệp được lưu ngoài trang.
- Ghép một loại nội dung cố định với phần mở rộng đúng trong chính hợp đồng xuất tệp.
- Tạo tên đề nghị từ tên gốc ngắn mà không cho người dùng điều khiển đường dẫn hoặc phần mở rộng.
- Giữ object URL còn hiệu lực trong lúc liên kết hoặc ảnh vẫn cần nó.
- Thu hồi đúng URL sau khi gỡ các consumer, kể cả khi kết quả đọc cũ hoàn tất muộn.
- Báo đúng “đã nhận thao tác tải”, không nhận là “đã lưu xong” chỉ từ sự kiện click.

Một màn hình xuất tệp thường chỉ có hai nút: “Xem trước” và “Tải xuống”. Nhưng đằng sau chúng có nhiều kết luận khác nhau: dữ liệu đã tạo xong, hình ảnh đã giải mã, liên kết đã sẵn sàng, người dùng đã yêu cầu tải, và trình duyệt đã lưu được tệp. Gộp các kết luận ấy vào một dòng “Thành công” sẽ tạo ra những lời hứa mà mã trang web chưa có bằng chứng.

Bài này xây dựng một phòng thử chỉ dùng văn bản và PNG nhỏ tự sinh. Người học chuẩn bị một bản mẫu, xem tên và kích thước, rồi tự bấm liên kết tải nếu muốn. Không có tệp người dùng, thư viện ngoài, yêu cầu mạng, upload hay thao tác tải tự động. Phần khó cần học là hợp đồng giữa dữ liệu, cách xem, tên đề nghị và người sở hữu tài nguyên.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết DOM, sự kiện submit/click, Promise và Blob ở mức cơ bản. Không cần máy chủ hoặc tài khoản.

### 1.1. Bốn giá trị không thay thế nhau

| Giá trị | Vai trò trong bài | Không chứng minh điều gì |
| --- | --- | --- |
| Blob | Giữ byte và khai báo kiểu | Chưa tạo một tệp trong thư mục Downloads |
| Object URL | Tham chiếu tạm để phần tử dùng Blob | Không phải đường dẫn ổ đĩa hoặc liên kết chia sẻ lâu dài |
| Thuộc tính download | Nêu ý định tải và tên đề nghị | Không ép được thư mục, tên cuối hay quyết định lưu của trình duyệt |
| Nội dung preview | Giúp kiểm tra thứ trang sắp xuất | Không xác nhận thao tác tải xuống đã hoàn tất |

HTML coi giá trị của thuộc tính download là tên mặc định được tác giả đề nghị. Trình duyệt còn có thể điều chỉnh theo nền tảng và lựa chọn của người dùng. Vì vậy trang mẫu luôn ghi “Tên đề nghị”, không ghi “Đã lưu tại”. [WHATWG HTML: liên kết và download](https://html.spec.whatwg.org/multipage/links.html#attr-hyperlink-download)

## 2. Chọn cách xem theo hợp đồng, không theo đuôi tên

Phòng thử chỉ có hai loại:

| Mã | Dữ liệu | MIME do ứng dụng đặt | Tên cuối do ứng dụng đề nghị | Cách xem trong trang |
| --- | --- | --- | --- | --- |
| text | Ba dòng ghi chú mẫu | text/plain;charset=utf-8 | Tên gốc + .txt | Đọc Blob rồi gán textContent |
| png | PNG RGBA 1 × 1, 70 byte | image/png | Tên gốc + .png | Gán object URL vào img |

Tệp PNG chỉ là một ô màu xanh. Nó không mô tả hình ảnh người dùng cung cấp, không cần quyền truy cập máy ảnh và không có nội dung chủ động. Văn bản cũng là dữ kiện cố định của bài, không lấy từ clipboard, tệp cục bộ hoặc lịch sử học thật.

### 2.1. Tên và MIME không chuyển đổi byte

Đặt type của Blob thành image/png không mã hóa một chuỗi văn bản thành PNG. Đặt download thành “anh.png” cũng không biến nội dung bên trong thành ảnh. Trong phòng thử, quan hệ này đúng vì từng nhánh tạo đúng byte đã biết, đặt MIME và phần mở rộng từ cùng một bảng cấu hình.

Chính sách “chỉ nhận text hoặc png” thuộc ứng dụng mẫu, không phải một bộ kiểm định mọi tệp Internet. Nếu sau này nhận tệp từ người dùng, không được dùng đuôi tên hoặc type làm bằng chứng nội dung an toàn. Bài hiện tại cố ý không mở đầu vào đó.

### 2.2. Preview văn bản không cần điều hướng tới Blob

Văn bản đọc ra được gán vào textContent của pre. Không đưa nó qua innerHTML, iframe hoặc cửa sổ mới. Đây là lựa chọn hiển thị văn bản, không phải bộ lọc HTML.

Một tên tệp như “Ghi chú lớp học” chứa tiếng Việt vẫn là chuỗi tên. Trong nội dung xuất, số byte UTF-8 có thể lớn hơn số code unit của chuỗi JavaScript. Blob.size cho biết số byte của Blob; nó phù hợp với ngân sách của phòng thử hơn phép đo string.length. [File API: Blob](https://w3c.github.io/FileAPI/#blob-section), [WHATWG Encoding: TextEncoder](https://encoding.spec.whatwg.org/#interface-textencoder)

## 3. Đặt tên là một hợp đồng giao diện

Ở đây người dùng nhập **tên gốc, không gồm đuôi**. Ứng dụng chọn phần mở rộng sau khi biết loại dữ liệu. Mục đích là tránh chuyện một ô nhập tự quyết định cả đường dẫn, nội dung và cách mở.

Chính sách tên của phòng thử:

1. Đầu vào là chuỗi tối đa 80 code point.
2. Chuẩn hóa Unicode về NFC.
3. Chỉ giữ chữ, dấu kết hợp, số, khoảng trắng, gạch dưới và gạch ngang.
4. Nhóm ký tự khác được thay bằng một gạch ngang.
5. Bỏ khoảng trắng/gạch dưới/gạch ngang ở hai đầu; gộp khoảng trắng bên trong.
6. Rút tên gốc xuống tối đa 40 code point.
7. Tên rỗng dùng “tai-lieu”.
8. Một số tên thiết bị Windows quen thuộc được thêm tiền tố “tep-”.
9. Phần mở rộng chỉ lấy từ bảng text/png.

Đây là quy ước bảo thủ để bài dễ đối chiếu, không phải thuật toán tạo tên tối ưu cho mọi hệ điều hành. Trình duyệt vẫn có quyền điều chỉnh tên khi lưu. Tài liệu Windows cũng cho thấy quy tắc tên phụ thuộc nền tảng, gồm ký tự không hợp lệ và tên dành riêng. [Microsoft: quy tắc đặt tên tệp](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)

| Loại và tên gốc nhập | Tên đề nghị của ứng dụng | Lý do |
| --- | --- | --- |
| text, Ghi chú lớp học | Ghi chú lớp học.txt | Giữ chữ và dấu |
| png, Ảnh: lớp 1 | Ảnh- lớp 1.png | Dấu hai chấm không nằm trong tập cho phép |
| text, báo cáo.txt | báo cáo-txt.txt | Ô nhập không nhận phần mở rộng; dấu chấm được chuẩn hóa |
| text, CON | tep-CON.txt | Tránh tên thiết bị phổ biến theo chính sách bài |
| png, chuỗi chỉ có khoảng trắng | tai-lieu.png | Dùng tên gốc dự phòng |

Không có ô “thư mục đích” vì thuộc tính download không cấp cho trang quyền chọn một đường dẫn tùy ý trên máy. Bài cũng không gọi API ghi filesystem hoặc tự mở hộp thoại lưu.

### 3.1. Vì sao đếm code point thay vì cắt mù code unit?

Array.from hỗ trợ cắt chuỗi theo code point, nên không chẻ đôi một cặp surrogate. Tuy vậy một ký tự người dùng nhìn thấy có thể gồm nhiều code point. Giới hạn 40 ở đây là **40 code point**, không hứa 40 ký tự hiển thị hoặc 40 byte.

Nếu sản phẩm cần giữ nguyên cụm grapheme hoặc tuân thủ giới hạn byte cụ thể của hệ thống đích, hãy đặt hợp đồng khác và kiểm tra riêng. Không đặt nhãn “tương thích mọi filesystem” lên hàm của bài này.

## 4. Quyền sở hữu: một bản mẫu, một lease URL

Mỗi bản mẫu đang hoạt động có đúng một object URL. PNG dùng URL ấy cho cả img và liên kết tải; text dùng URL cho liên kết, còn preview là chuỗi đã đọc. Hai consumer không được tự thu hồi một tài nguyên chung.

File API mô tả createObjectURL như việc thêm tham chiếu vào kho Blob URL và revokeObjectURL như việc loại bỏ tham chiếu đó. Sau thu hồi, lần phân giải URL mới không còn hoạt động; yêu cầu đã bắt đầu trước đó được đặc tả là tiếp tục thành công. Không dùng revocation làm cơ chế xóa tệp đã tải hoặc chứng minh bộ nhớ đã được giải phóng ngay. [File API: tạo và thu hồi Blob URL](https://w3c.github.io/FileAPI/#creating-revoking)

Thứ tự kết thúc bản mẫu trong bài là:

1. Thu hồi quyền công bố của lượt đọc đang chờ.
2. Tách record khỏi active; chỉ giữ biến cục bộ để cleanup bản cũ.
3. Gỡ callback ảnh.
4. Gỡ src, href, download và nội dung preview.
5. Thu hồi URL một lần; biến cục bộ hết phạm vi khi hàm trả về.
6. Trả điều khiển về trạng thái cho phép chuẩn bị bản mới.

Sơ đồ dưới nối trạng thái điều phối với quyền sở hữu tài nguyên. Nhánh “kết quả cũ” kết thúc trước bước tạo URL, còn thao tác tải được chấp nhận vẫn không đi tới một trạng thái “đã lưu” trong trang.

```mermaid
flowchart TD
  S["Người dùng chuẩn bị bản mẫu"] --> G{"Còn lượt và không active, pending, disposed?"}
  G -->|Không| R["Từ chối, không tạo tài nguyên"]
  G -->|Có| P["Nhận job, kiểm tên và tạo Blob nhỏ"]
  P --> T{"Loại text?"}
  T -->|Có| W["Chờ Blob.text"]
  T -->|PNG| J{"Job còn quyền công bố?"}
  W --> J
  J -->|Không| X["Bỏ kết quả cũ, không tạo URL"]
  J -->|Có| C["Tạo một lease object URL"]
  C --> A["Công bố record active và liên kết"]
  A --> I["Preview text; ảnh dùng URL"]
  A --> D{"Người dùng kích hoạt liên kết?"}
  D -->|Có| N{"Chưa hết hạn mức handler?"}
  N -->|Có| H["Tăng bộ đếm, chưa biết đã lưu"]
  N -->|Không| B["Ngăn hành vi mặc định, giữ lease"]
  A --> F["Kết thúc được chấp nhận hoặc dispose"]
  W -.->|Kết thúc khi chờ| F
  F --> U["Bỏ pending và quyền active"]
  U --> V["Gỡ callback, src, href và preview"]
  V --> Q["Release lease đúng một lần"]
  Q --> Z["Cho lượt mới nếu còn ngân sách; dispose thì dừng"]
```

Điều kiện từ chối ở đầu chỉ là quy tắc của phòng thử, không phải giới hạn Blob của nền tảng. Nhánh kết thúc sau thao tác tải còn hỏi người dùng xác nhận; sơ đồ biểu diễn bước **đã được chấp nhận**, không giả định hộp thoại luôn được đồng ý.

Không thu hồi URL trong onload của img: ảnh vừa xem được chưa có nghĩa liên kết tải bên cạnh đã hết nhu cầu. Không thu hồi ngay trong click của liên kết: trang chưa biết trình duyệt đã lấy tham chiếu phục vụ thao tác lưu hay chưa.

### 4.1. Tại sao không dùng setTimeout để đoán “đã tải xong”?

Chờ 0 ms, 1 giây hay 10 giây không biến một suy đoán thành bằng chứng lưu tệp. Một hộp thoại có thể vẫn mở; người dùng có thể hủy hoặc trình duyệt áp dụng chính sách riêng.

Phòng thử giữ liên kết cho tới khi người học bấm **Kết thúc dùng bản mẫu** hoặc trang kết thúc. Nếu đã có thao tác tải, nút kết thúc hỏi trước khi bỏ liên kết. Thông báo này nhắc người dùng kiểm tra nhu cầu còn lại, không nhận là phát hiện được download đang chạy.

HTML mô tả quy trình tải và các tín hiệu cho công cụ tự động hóa trình duyệt. Những tín hiệu đó không phải sự kiện hoàn tất được bài này nhận từ anchor trong JavaScript của trang. [WHATWG HTML: downloading resources](https://html.spec.whatwg.org/multipage/links.html#downloading-resources)

## 5. Ví dụ hoàn chỉnh: phòng xuất bản mẫu ngoại tuyến

### 5.1. Hợp đồng và ranh giới

Lưu **toàn bộ** khối dưới thành một tệp HTML riêng rồi mở trong trình duyệt hỗ trợ Blob, URL.createObjectURL, TextEncoder, async/await, Object.hasOwn và biểu thức chính quy Unicode property escapes.

- Tối đa sáu lượt chuẩn bị trong một lần mở trang, kể cả lượt bị bỏ trước khi hoàn tất.
- Mỗi lượt có một Blob tối đa 2.048 byte.
- Chỉ một bản mẫu hoạt động; phải kết thúc trước khi chuẩn bị bản khác.
- Tối đa ba thao tác tải được tiếp nhận cho mỗi bản mẫu.
- Không có lời gọi click bằng mã; liên kết hiển thị để người dùng tự kích hoạt.
- Không có input file, request mạng, lưu trữ bền vững hoặc tệp tải ngầm.
- Dừng phòng thử hoặc pagehide sẽ dispose terminal. Nếu trang được giữ rồi khôi phục, không tự tạo lại Blob hoặc bắt đầu tải; mở lại/tải lại trang nếu muốn phiên thử mới.

Hai giới hạn sáu và ba là chính sách giữ phòng thử nhỏ, không phải giới hạn của nền tảng.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; script-src 'unsafe-inline';
               style-src 'unsafe-inline'; img-src blob:;
               connect-src 'none'; object-src 'none'; base-uri 'none';
               form-action 'none'">
<title>Phòng xem và tải bản mẫu</title>
<style>
  body { font: 1rem/1.55 system-ui; max-width: 54rem; margin: 2rem auto; padding: 0 1rem; }
  label { display: block; margin-top: .8rem; }
  input, select, button { font: inherit; padding: .45rem; }
  input { max-width: 100%; box-sizing: border-box; }
  button, a { margin: .5rem .4rem .5rem 0; }
  :focus-visible { outline: 3px solid #805600; outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3f7; padding: 1rem; }
  img { width: 96px; height: 96px; image-rendering: pixelated; border: 1px solid #333; }
  [hidden] { display: none !important; }
  #status { min-height: 3rem; }
</style>
<h1>Xem trước, rồi tự chọn tải xuống</h1>
<p>Chỉ có ghi chú mẫu và PNG một điểm ảnh tự sinh. Không chọn hoặc gửi tệp của bạn.
   Tên nhập chỉ là tên gốc đề nghị; đừng nhập thông tin riêng tư.</p>
<form id="prepare-form">
  <label for="kind">Loại bản mẫu</label>
  <select id="kind">
    <option value="text">Ghi chú văn bản</option>
    <option value="png">Ô màu PNG</option>
  </select>
  <label for="stem">Tên gốc, không gồm phần mở rộng</label>
  <input id="stem" value="Ghi chú lớp học" maxlength="160" size="36">
  <p>Ứng dụng nhận tối đa 80 code point đầu vào, đề nghị tối đa 40 cho tên gốc.</p>
  <button id="prepare" type="submit">Chuẩn bị bản mẫu</button>
</form>
<button id="finish" type="button" disabled>Kết thúc dùng bản mẫu</button>
<button id="dispose" type="button">Dừng phòng thử</button>
<p id="status" role="status" aria-live="polite">Chưa chuẩn bị bản mẫu.</p>
<section aria-labelledby="preview-title">
  <h2 id="preview-title">Xem trước</h2>
  <p id="meta">Chưa có dữ liệu.</p>
  <pre id="text-preview" hidden></pre>
  <img id="image-preview" alt="Ô màu PNG mẫu 1 × 1 điểm ảnh" hidden>
  <p><a id="download" hidden>Tải bản mẫu đã chuẩn bị</a></p>
  <p>Liên kết chỉ đề nghị tải khi bạn kích hoạt nó. Trang không xác nhận việc lưu hoàn tất.</p>
</section>
<button id="self-test" type="button">Chạy tự kiểm hợp đồng, không tải tệp</button>
<pre id="test-output">Chưa chạy tự kiểm.</pre>
<script>
"use strict";

const TYPE_INFO = Object.freeze({
  text: Object.freeze({ mime: "text/plain;charset=utf-8", ext: ".txt" }),
  png: Object.freeze({ mime: "image/png", ext: ".png" })
});
const MAX_STARTS = 6;
const MAX_BYTES = 2048;
const MAX_DOWNLOAD_REQUESTS = 3;
const TEXT_SAMPLE =
  "Ghi chú lớp học\n" +
  "Chủ đề: Blob và liên kết tải xuống\n" +
  "Mẫu ngoại tuyến, không có dữ liệu cá nhân.\n";
const PNG_BASE64 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ" +
  "AAAADUlEQVR4nGPQyLvzHwAEpgJyrM1uQgAAAABJRU5ErkJggg==";

function typeInfo(kind) {
  if (!Object.hasOwn(TYPE_INFO, kind)) throw new TypeError("KIND");
  return TYPE_INFO[kind];
}

function suggestedName(raw, kind) {
  const info = typeInfo(kind);
  if (typeof raw !== "string" || Array.from(raw).length > 80) {
    throw new TypeError("NAME_INPUT");
  }
  let stem = raw.normalize("NFC").trim();
  stem = stem.replace(/[^\p{L}\p{M}\p{N} _-]+/gu, "-");
  stem = stem.replace(/\s+/gu, " ").replace(/^[ _-]+|[ _-]+$/gu, "");
  stem = Array.from(stem).slice(0, 40).join("")
    .replace(/[ _-]+$/gu, "");
  if (!stem) stem = "tai-lieu";
  if (/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$/iu.test(stem)) {
    stem = "tep-" + stem;
  }
  stem = Array.from(stem).slice(0, 40).join("");
  return stem + info.ext;
}

function makeSample(kind) {
  const info = typeInfo(kind);
  let blob;
  if (kind === "text") {
    blob = new Blob([TEXT_SAMPLE], { type: info.mime });
  } else {
    const bytes = Uint8Array.from(atob(PNG_BASE64), c => c.charCodeAt(0));
    blob = new Blob([bytes], { type: info.mime });
  }
  if (blob.size > MAX_BYTES) throw new RangeError("BYTE_BUDGET");
  return Object.freeze({ kind, blob });
}

function createLease(blob, urlAPI = URL) {
  const url = urlAPI.createObjectURL(blob);
  let released = false;
  return Object.freeze({
    url,
    release() {
      if (released) return false;
      urlAPI.revokeObjectURL(url);
      released = true;
      return true;
    },
    isReleased() { return released; }
  });
}

function createApp({ doc, urlAPI = URL, confirmRelease }) {
  const el = id => doc.getElementById(id);
  const form = el("prepare-form");
  const kind = el("kind");
  const stem = el("stem");
  const prepareButton = el("prepare");
  const finishButton = el("finish");
  const disposeButton = el("dispose");
  const link = el("download");
  const image = el("image-preview");
  const text = el("text-preview");
  const meta = el("meta");
  const status = el("status");
  let pending = null;
  let active = null;
  let starts = 0;
  let nextJob = 0;
  let disposed = false;

  function controls() {
    const locked = disposed || pending !== null || active !== null;
    kind.disabled = locked;
    stem.disabled = locked;
    prepareButton.disabled = locked || starts >= MAX_STARTS;
    finishButton.disabled = disposed || (pending === null && active === null);
    disposeButton.disabled = disposed;
  }

  function detachConsumers() {
    image.onload = null;
    image.onerror = null;
    image.removeAttribute("src");
    image.hidden = true;
    link.removeAttribute("href");
    link.removeAttribute("download");
    link.hidden = true;
    text.textContent = "";
    text.hidden = true;
    meta.textContent = "Chưa có dữ liệu.";
  }

  function describe(record) {
    if (disposed || active !== record) return;
    let previewLabel = "Văn bản mẫu đã đọc.";
    if (record.kind === "png") {
      previewLabel = record.preview === "loaded"
        ? "Ảnh mẫu phát sự kiện load."
        : record.preview === "error"
          ? "Xem ảnh báo lỗi; đây không phải kết quả tải xuống."
          : "Đang chờ kết quả xem ảnh.";
    }
    const requestLabel = record.requests === 0
      ? "Chưa có thao tác tải."
      : "Đã nhận " + record.requests + " thao tác tải; chưa biết lưu hoàn tất.";
    status.textContent = previewLabel + " " + requestLabel;
  }

  function render(record, previewText) {
    meta.textContent = "Tên đề nghị: " + record.name +
      "; MIME: " + record.blob.type + "; kích thước: " +
      record.blob.size + " byte. Lượt chuẩn bị " + starts + "/" + MAX_STARTS + ".";
    link.download = record.name;
    link.href = record.lease.url;
    link.textContent = "Tải bản mẫu " + record.name;
    link.hidden = false;
    if (record.kind === "text") {
      text.textContent = previewText;
      text.hidden = false;
    } else {
      image.onload = () => {
        if (active !== record || disposed) return;
        record.preview = "loaded";
        describe(record);
      };
      image.onerror = () => {
        if (active !== record || disposed) return;
        record.preview = "error";
        describe(record);
      };
      image.hidden = false;
      image.src = record.lease.url;
    }
    describe(record);
  }

  async function prepare(kindValue, rawStem) {
    if (disposed || pending || active || starts >= MAX_STARTS) return false;
    const job = Object.freeze({ id: ++nextJob });
    pending = job;
    starts += 1;
    let provisionalLease = null;
    status.textContent = "Đang chuẩn bị bản mẫu, chưa có liên kết tải.";
    controls();
    try {
      const name = suggestedName(rawStem, kindValue);
      const sample = makeSample(kindValue);
      const previewText = kindValue === "text" ? await sample.blob.text() : null;
      if (disposed || pending !== job) return false;
      provisionalLease = createLease(sample.blob, urlAPI);
      const record = {
        job, name, kind: kindValue, blob: sample.blob,
        lease: provisionalLease, preview: "waiting", requests: 0
      };
      active = record;
      pending = null;
      render(record, previewText);
      provisionalLease = null;
      return true;
    } catch (error) {
      if (!disposed && (pending === job || (active && active.job === job))) {
        pending = null;
        active = null;
        detachConsumers();
        status.textContent = "Không chuẩn bị được bản mẫu. Kiểm tra loại và tên đầu vào.";
      }
      if (provisionalLease) provisionalLease.release();
      return false;
    } finally {
      if (pending === job) pending = null;
      controls();
    }
  }

  function finish({ ask = true } = {}) {
    if (disposed) return false;
    if (active && active.requests > 0 && ask && !confirmRelease()) return false;
    pending = null;
    const previous = active;
    active = null;
    detachConsumers();
    if (previous) previous.lease.release();
    status.textContent = starts >= MAX_STARTS
      ? "Đã kết thúc bản mẫu; hết ngân sách sáu lượt. Tải lại trang nếu cần phiên thử mới."
      : "Đã kết thúc bản mẫu. Liên kết cũ không dùng cho lần truy cập mới.";
    controls();
    return true;
  }

  function onSubmit(event) {
    event.preventDefault();
    void prepare(kind.value, stem.value);
  }

  function onDownload(event) {
    if (disposed || !active || pending) {
      event.preventDefault();
      return;
    }
    if (active.requests >= MAX_DOWNLOAD_REQUESTS) {
      event.preventDefault();
      status.textContent = "Đã tiếp nhận đủ ba thao tác tải cho bản mẫu này.";
      return;
    }
    active.requests += 1;
    describe(active);
    // Không gọi click(), không revoke, không nhận là đã lưu xong.
  }

  function onFinish() { finish(); }

  function dispose() {
    if (disposed) return false;
    finish({ ask: false });
    disposed = true;
    form.removeEventListener("submit", onSubmit);
    link.removeEventListener("click", onDownload);
    finishButton.removeEventListener("click", onFinish);
    disposeButton.removeEventListener("click", dispose);
    status.textContent = "Phòng thử đã dừng. Không tự tạo lại hay tải bản mẫu.";
    controls();
    return true;
  }

  form.addEventListener("submit", onSubmit);
  link.addEventListener("click", onDownload);
  finishButton.addEventListener("click", onFinish);
  disposeButton.addEventListener("click", dispose);
  controls();

  return Object.freeze({
    prepare, finish, dispose,
    inspect() {
      return Object.freeze({
        disposed, starts, pending: pending !== null,
        active: active !== null,
        name: active ? active.name : null,
        requests: active ? active.requests : 0
      });
    }
  });
}

async function runPureChecks() {
  let passed = 0;
  function check(condition) {
    if (!condition) throw new Error("Kiểm tra " + (passed + 1) + " không đạt");
    passed += 1;
  }
  function rejectsName(value, kind) {
    try { suggestedName(value, kind); return false; } catch { return true; }
  }
  check(suggestedName("Ghi chú lớp học", "text") === "Ghi chú lớp học.txt");
  check(suggestedName("Ảnh: lớp 1", "png") === "Ảnh- lớp 1.png");
  check(suggestedName("báo cáo.txt", "text") === "báo cáo-txt.txt");
  check(suggestedName("CON", "text") === "tep-CON.txt");
  check(suggestedName("lpt1", "png") === "tep-lpt1.png");
  check(suggestedName("   ", "png") === "tai-lieu.png");
  check(suggestedName("  a   b  ", "text") === "a b.txt");
  check(suggestedName("lo\u0301p", "text") === "lóp.txt");
  check(Array.from(suggestedName("a".repeat(80), "text")).length === 44);
  check(rejectsName("a".repeat(81), "text"));
  check(rejectsName(5, "text"));
  check(rejectsName("lop", "pdf"));
  check(!suggestedName("a/b", "text").includes("/"));
  check(!suggestedName("a\\b", "text").includes("\\"));
  check(!suggestedName("a.b", "text").slice(0, -4).includes("."));
  const note = makeSample("text");
  const picture = makeSample("png");
  check(note.blob.size > 0 && note.blob.size <= MAX_BYTES);
  check(note.blob.type === "text/plain;charset=utf-8");
  check(await note.blob.text() === TEXT_SAMPLE);
  check(note.blob.size === new TextEncoder().encode(TEXT_SAMPLE).byteLength);
  check(picture.blob.size === 70);
  check(picture.blob.type === "image/png");
  const png = new Uint8Array(await picture.blob.arrayBuffer());
  check(png[0] === 137 && png[1] === 80 && png[2] === 78 && png[3] === 71);
  const calls = [];
  const fakeURL = {
    createObjectURL(blob) { calls.push(["create", blob]); return "blob:fixture/1"; },
    revokeObjectURL(url) { calls.push(["revoke", url]); }
  };
  const lease = createLease(note.blob, fakeURL);
  check(lease.url === "blob:fixture/1");
  check(!lease.isReleased());
  check(lease.release() === true);
  check(lease.isReleased());
  check(lease.release() === false);
  check(calls.length === 2);
  check(calls[0][1] === note.blob);
  check(calls[1][1] === lease.url);
  return passed;
}

const app = createApp({
  doc: document,
  confirmRelease: () => window.confirm(
    "Liên kết sẽ hết hiệu lực cho lần truy cập sau. " +
    "Nếu vẫn cần thao tác lưu, chọn Hủy. Kết thúc bản mẫu này?"
  )
});
const testButton = document.getElementById("self-test");
const testOutput = document.getElementById("test-output");
let testing = false;
testButton.addEventListener("click", async () => {
  if (testing) return;
  testing = true;
  testButton.disabled = true;
  testOutput.textContent = "Đang kiểm tra hợp đồng; không kích hoạt tải.";
  try {
    const passed = await runPureChecks();
    testOutput.textContent = "PASS " + passed +
      " điều kiện thuần/API dữ liệu. Không kiểm thử lưu tệp hoặc trình duyệt.";
  } catch {
    testOutput.textContent = "Có điều kiện chưa đạt. Không đánh dấu đã tải tệp.";
  } finally {
    testing = false;
    testButton.disabled = false;
  }
});
window.addEventListener("pagehide", () => app.dispose(), { once: true });
</script>
</html>
```

### 5.2. Các quyết định thiết kế cần quan sát

**Chuẩn bị không có nghĩa tải.** Submit chỉ tạo Blob, đọc preview cần thiết và gán một liên kết hiện rõ. Không có anchor ẩn hoặc lời gọi click bằng JavaScript. Bộ tự kiểm tạo URL giả trong bộ nhớ, không bấm liên kết thật.

**Một bảng chọn loại quyết định cả MIME lẫn đuôi.** Người dùng không nhập MIME hoặc URL. Hàm typeInfo dùng khóa sở hữu của bảng cố định, không nhận nhánh ngoài hợp đồng. Việc tên bị điều chỉnh được hiện trước khi tải, không che giấu bằng một nhãn “Tải ngay” không có dữ kiện.

**Một lease phục vụ mọi consumer của bản mẫu.** record giữ Blob, URL, tên và số thao tác. Ảnh và liên kết cùng tồn tại trong phạm vi ấy; cả hai được gỡ trước khi release. Một lần kết thúc lặp lại không thu hồi URL lần thứ hai, vì active đã được đặt về null.

**Quyền công bố được kiểm tra trước khi tạo URL.** Blob.text trả Promise. Nếu người học kết thúc hoặc dừng phòng thử trong lúc đợi, pending không còn là job ban đầu và phần tiếp diễn cũ không tạo URL. Không hứa đã hủy I/O của Blob.text: mã chỉ ngăn nó công bố kết quả cũ. Tổng số lượt bắt đầu vẫn tăng, nên việc bỏ lượt không làm ngân sách thành vô hạn.

**Callback ảnh nhận đúng record.** Một onload cũ được giữ ở nơi khác rồi gọi muộn không được sửa nhãn của bản mới. Việc gỡ handler trong DOM giảm công việc không cần thiết; phép kiểm tra active === record là điều kiện sở hữu riêng.

**Thông báo không đi quá bằng chứng.** Trạng thái ảnh dùng “phát sự kiện load”, trạng thái liên kết dùng “đã nhận thao tác tải”. Trang không kiểm tra thư mục Downloads và không có nhãn hoàn tất giả. role=status là lựa chọn giúp thông báo thay đổi mà không bắt focus, nhưng phải thử thật với bàn phím và công nghệ hỗ trợ trước khi kết luận trải nghiệm đã tốt. [W3C WAI: status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

### 5.3. Hai giới hạn triển khai phải giữ nguyên

Các thao tác URL/DOM ở phòng thử dùng API nền tảng hoặc adapter trung thực. Mã không xây lớp phục hồi nếu chính revokeObjectURL hoặc thao tác gỡ DOM của một adapter tự viết ném ngoại lệ. Khi thay adapter, phải chốt hợp đồng mới và thử đường lỗi; không suy rằng mọi lỗi cleanup đều được nuốt an toàn.

Bộ tự kiểm chạy trên vùng dữ liệu riêng, không dùng active của giao diện. Vì vậy người học có thể tự kiểm mà không làm biến mất liên kết đang xem. Nó vẫn không biết một thao tác lưu bên ngoài trang đã xong hay chưa.

## 6. Chạy theo hành trình và đối chiếu kết quả

Các hành trình độc lập bắt đầu bằng tải lại bản HTML, trừ khi đề nói tiếp từ bản đang hoạt động. Nếu không muốn tạo tệp trên máy, bỏ qua việc bấm liên kết; vẫn có thể học đầy đủ hợp đồng dữ liệu và vòng đời.

| Hành trình | Đầu vào và thao tác | Quan sát cần có |
| --- | --- | --- |
| Chuẩn bị text | Giữ “Ghi chú lớp học”, bấm Chuẩn bị | Ba dòng văn bản; tên Ghi chú lớp học.txt; kích thước tính bằng byte; chưa có thao tác tải |
| Tên khác tập cho phép | Chọn PNG, nhập “Ảnh: lớp 1”, chuẩn bị | Tên Ảnh- lớp 1.png; PNG 70 byte; ô màu xanh khi ảnh load |
| Không tải ngầm | Chỉ chuẩn bị một bản, không bấm liên kết | Không có yêu cầu tải do mã bài tự phát |
| Tải chủ động | Trên bản text đang hoạt động, tự bấm liên kết | Nhãn đã nhận một thao tác tải; kết quả lưu do người học kiểm tra trong trình duyệt |
| Hủy kết thúc | Sau thao tác tải, bấm Kết thúc rồi Hủy trong confirm | Preview và liên kết vẫn còn; không tạo Blob mới |
| Kết thúc thực sự | Bấm lại Kết thúc rồi đồng ý | Gỡ preview/link; URL cũ không dành cho lần truy cập mới; được chuẩn bị lại nếu còn ngân sách |
| Quá số thao tác | Bấm liên kết bốn lần trên cùng bản | Ba lần đầu được handler chấp nhận; lần bốn preventDefault và thông báo giới hạn |
| Dừng terminal | Đang có bản PNG, bấm Dừng phòng thử | Bản hiện tại được gỡ, URL thu hồi, điều khiển chuẩn bị tắt; không tự khởi động lại |
| Ngân sách lượt | Chuẩn bị rồi kết thúc sáu lần | Nút chuẩn bị không cho lượt bảy; cần mở phiên thử mới bằng tải lại |
| Tự kiểm riêng | Bấm Chạy tự kiểm | PASS 30 điều kiện nếu API dữ liệu đúng; không mở thao tác tải |

Một click được handler chấp nhận vẫn có thể không dẫn tới tệp được lưu: người dùng có thể hủy, trình duyệt có thể đổi cách xử lý hoặc chính sách có thể chặn. Khi ghi kết quả, tách cột “handler chấp nhận” và “đã thấy tệp ngoài trang”.

### 6.1. Ca kết thúc trong lúc đọc

Để thấy rõ quyền công bố, không cần sửa Blob thật cho chậm hoặc đọc tệp lớn. Trong harness, cho phần đọc trả một Promise điều khiển được. Gọi prepare, gọi finish trước khi giải quyết Promise, rồi mới hoàn tất phần đọc. Kết quả cần là không có active và không có URL mới.

Đó là thử thứ tự hoàn tất của mã điều phối. Nó không đo tốc độ đĩa hoặc chứng minh hủy đọc filesystem. Không dùng tệp lớn để “tạo đủ chậm” rồi lấy thời gian ngẫu nhiên làm kiểm thử race.

### 6.2. Ảnh báo lỗi không phải tải báo lỗi

Có thể dùng DOM shim gọi onerror đã đăng ký mà không thay byte PNG. Phòng thử phải hiện trạng thái lỗi xem ảnh, vẫn không được nói download thất bại. Nếu kiểm thử trình duyệt thật có ảnh không hiện, kiểm tra cả CSP, Blob URL, môi trường và decoder; không tự kết luận byte đã bị đổi.

Tương tự, có ô màu hiện trong trang không chứng minh tên tệp tải cuối cùng là tên đề nghị. Đây là hai consumer khác nhau với hai loại bằng chứng.

## 7. Kiểm thử tách theo lớp

### 7.1. Lớp tên và byte

runPureChecks kiểm tra 15 điều kiện tên, bảy điều kiện Blob/PNG và tám điều kiện lease. Nó không gọi URL.createObjectURL thật vì lease được tiêm registry giả; việc tạo Blob, đọc Blob và TextEncoder dùng API môi trường chạy.

Không dùng kết quả “PASS 30” làm chứng nhận mọi Unicode hoặc filesystem. Bộ dữ kiện là những trường hợp bài đã nêu, không phải bằng chứng bao phủ tất cả tên trên thế giới.

Có thể kiểm tra riêng tên và byte trong cùng script:

```javascript
const sample = makeSample("text");
console.assert(sample.blob.size <= MAX_BYTES);
console.assert(await sample.blob.text() === TEXT_SAMPLE);
console.assert(suggestedName("Ghi chú lớp học", "text").endsWith(".txt"));
```

Đoạn này cần môi trường hỗ trợ top-level await, hoặc đặt vào một hàm async. Không chép top-level await vào script cổ điển của HTML mà không bọc; demo chính đã dùng hàm async.

### 7.2. Lớp lease và giao diện giả

Tiêm urlAPI với createObjectURL/revokeObjectURL chỉ ghi mảng sự kiện. DOM shim ghi src/href, handler và trạng thái disabled/hidden. Kiểm tra ít nhất:

- Chuẩn bị text tạo một URL sau khi previewText đã sẵn sàng.
- Chuẩn bị mới trong lúc active không tăng starts, không tạo thêm lease.
- finish gỡ href và src trước khi revoke.
- finish lặp không tạo thêm lần revoke.
- confirm bị hủy giữ nguyên liên kết và URL.
- Handler tải thứ tư gọi preventDefault.
- Callback ảnh cũ không sửa thông báo bản text mới.
- dispose làm prepare tiếp theo trả false và không tạo tài nguyên.
- Lượt text bị bỏ trước khi hoàn tất không tạo URL.
- Tổng lượt bắt đầu vẫn bị giới hạn dù một số lượt bị bỏ.

Nếu DOM shim không thực hiện hành vi mặc định của anchor thì “không có tải” chỉ là đặc tính của shim. Muốn kiểm chứng trình duyệt không tải khi chuẩn bị và có thể đề nghị tải khi người dùng bấm, cần thử riêng trên browser thật.

### 7.3. Lớp trình duyệt cần người kiểm tra

Dùng bản HTML tự tạo, không dùng tệp cá nhân:

1. Thử điều hướng bằng Tab tới form, nút kết thúc và liên kết.
2. Chuẩn bị text rồi PNG; kiểm tra preview hiển thị.
3. Chủ động kích hoạt một lần tải bằng phím Enter hoặc chuột.
4. Quan sát tên đề nghị trong UI lưu của trình duyệt và tên tệp thực tế nếu đồng ý lưu.
5. Hủy lưu một lần, bảo đảm trang không nói đã lưu xong.
6. Kiểm tra thông báo thay đổi bằng công nghệ hỗ trợ mục tiêu.
7. Nếu thử Back/Forward có bfcache, ghi rõ trạng thái phòng thử sau pagehide; không suy từ Event giả.

Mỗi dòng ghi PASS, FAIL hoặc NOT_TESTED kèm browser/OS. Mã đúng trên Node hay shim không thay thế những quan sát này.

## Lỗi thường gặp và cách sửa

### Đánh dấu hoàn tất từ click

Biểu hiện: người học bấm tải rồi hủy hộp thoại, trang vẫn báo “Đã lưu thành công”.

Nguyên nhân: sự kiện trong trang bị hiểu thành kết quả ngoài trang.

Hướng sửa: ghi “đã nhận thao tác tải” và để kết quả lưu được xác nhận từ UI trình duyệt hoặc công cụ kiểm thử phù hợp, không bịa sự kiện download-complete trên anchor.

### Thu hồi URL khi ảnh vừa load

Biểu hiện: ảnh còn thấy nhưng liên kết tải hoặc thao tác dùng lại tài nguyên không ổn định.

Nguyên nhân: img tự quyết định kết thúc tài nguyên dùng chung.

Hướng sửa: giao lease cho chủ sở hữu toàn bản mẫu; không kết thúc lease chỉ vì một consumer báo load.

### Giữ mọi object URL đã từng tạo

Biểu hiện: thay bản mẫu nhiều lần nhưng không có đường release tương ứng.

Nguyên nhân: xem chuỗi URL như một chuỗi không có vòng đời.

Hướng sửa: xác định consumer và điểm kết thúc. Đối chiếu create/revoke trong registry giả thay vì đoán bằng một lần nhìn bộ nhớ.

### Lấy tên người dùng làm đường dẫn

Biểu hiện: giao diện hứa lưu vào thư mục do ô tên chỉ định.

Nguyên nhân: lẫn tên đề nghị của download với quyền ghi filesystem.

Hướng sửa: chỉ nhận tên gốc ngắn, tự thêm đuôi theo loại cố định; nói rõ trình duyệt và người dùng quyết định vị trí thực tế.

### Đặt đuôi PNG lên văn bản

Biểu hiện: tệp được gợi ý .png nhưng nội dung không phải PNG.

Nguyên nhân: tên/MIME bị dùng như phép chuyển đổi dữ liệu.

Hướng sửa: từ một nhánh loại đã biết, tạo byte đúng rồi đồng thời chọn MIME và đuôi. Không nối một đuôi bất kỳ vào Blob bất kỳ.

### Đếm string.length để đặt ngân sách byte

Biểu hiện: văn bản có dấu vượt dự tính dù số code unit ít.

Nguyên nhân: đơn vị đo không trùng đơn vị giới hạn.

Hướng sửa: dùng Blob.size cho đầu ra và ghi rõ giới hạn tên tính bằng code point. Nếu cần giới hạn byte của tên, phải định nghĩa thêm.

### Để kết quả cũ dựng lại liên kết

Biểu hiện: bấm kết thúc nhưng preview text quay lại khi Promise cũ hoàn tất.

Nguyên nhân: cleanup tài nguyên đã có mà quên quyền công bố của công việc đang chờ.

Hướng sửa: thu hồi pending trước; đoạn sau await phải kiểm tra job còn là chủ sở hữu, trước khi tạo object URL.

### Dùng cùng một nhãn “lỗi tệp” cho mọi lớp

Biểu hiện: ảnh báo error bị diễn giải thành tệp tải hỏng hoặc tên sai.

Nguyên nhân: đường xem ảnh, xử lý tên và hành vi lưu bị gộp chung.

Hướng sửa: tách tên hợp lệ theo ứng dụng, tạo dữ liệu, preview và thao tác tải. Giữ mô tả lỗi đủ đúng để biết cần kiểm tra lớp nào.

## Bài thực hành

Mỗi bài bắt đầu từ HTML gốc hoặc hàm gốc, không cộng dồn thay đổi. Chỉ dùng dữ kiện nhỏ đã có. Không thêm network, file input, download tự động hoặc nội dung chủ động.

### Bài 1. Dự đoán tên và ranh giới độ dài

Viết trước kết quả của năm ca:

1. text với “  Ghi chú  ”.
2. png với “NUL”.
3. text với “báo cáo.txt”.
4. text với 80 chữ a.
5. text với 81 chữ a.

Với ca 4, ghi riêng độ dài tên gốc và tên có đuôi. Không dùng số byte UTF-8 để trả lời câu hỏi code point này.

### Bài 2. Đối chiếu số byte của văn bản mẫu

Không thay nội dung TEXT_SAMPLE. Viết một hàm trả về object gồm số code unit, số code point, số byte UTF-8, Blob.size và kết quả text đọc lại có bằng chuỗi gốc hay không.

Điều kiện cần: bytes === blobBytes và equal === true. Không tự yêu cầu ba độ dài chuỗi/byte đều bằng nhau.

### Bài 3. Giới hạn hai thao tác tải

Đổi chính sách MAX_DOWNLOAD_REQUESTS từ 3 thành 2. Dùng bản PNG trên trang, kích hoạt handler ba lần trong shim.

Hai lần đầu được tiếp nhận; lần ba phải preventDefault, requests vẫn là 2, URL không bị thu hồi. Cập nhật thông báo giới hạn để không còn ghi “ba”.

Không cần tải thật ba tệp để kiểm thử điều kiện này. Nếu chủ động kiểm trên browser, từng lần tải vẫn thuộc quyết định của người học.

### Bài 4. Cấm PNG mà không động vào nhánh text

Trong bản sao, ứng dụng chỉ cho xuất text. Loại bỏ lựa chọn PNG khỏi giao diện và chặn kind png ở lớp typeInfo, không chỉ ẩn option. Sau sửa:

- suggestedName với text vẫn đúng.
- makeSample với text vẫn đúng.
- suggestedName với png phải ném.
- makeSample với png phải ném.
- Không thay nhánh text thành ảnh hoặc đổi đuôi của dữ liệu PNG thành .txt.

Bộ runPureChecks gốc chứa các khẳng định PNG được hỗ trợ, nên phải cập nhật bộ kiểm theo hợp đồng mới. Không coi fail dự kiến ấy là lý do bỏ gate PNG.

### Bài 5. Báo cáo lease độc lập

Viết một registry giả có createObjectURL/revokeObjectURL và snapshot thống kê số đã tạo, số đã thu hồi và số còn sống. Nó chỉ nhận Blob, tự tạo ID tăng dần, không tải hay đọc URL.

Tạo hai lease từ cùng Blob mẫu, release lease đầu hai lần và lease sau một lần. Kết quả cần created 2, revoked 2, live 0. Thử riêng khi mới release lease đầu: live phải là 1, dù cả hai lease trỏ cùng Blob nguồn.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho Bài 1–5 sau khi tự làm</summary>

### Bài 1

1. Ghi chú.txt.
2. tep-NUL.png.
3. báo cáo-txt.txt.
4. Tên gốc 40 chữ a, tên có .txt là 44 code point.
5. Ném TypeError với mã NAME_INPUT; không rút im lặng đầu vào 81 về 80.

Giới hạn đầu vào được kiểm trước chuẩn hóa. Vì thế một chuỗi có nhiều code point kết hợp vẫn có thể bị từ chối ở đầu vào dù NFC sau đó ngắn hơn. Đây là lựa chọn hợp đồng phải giải thích được, không phải lỗi trình duyệt.

### Bài 2

Đặt trong cùng script sau các khai báo, hoặc chạy hàm trong harness cùng scope:

```javascript
async function reportTextSample() {
  const sample = makeSample("text");
  const data = await sample.blob.text();
  return Object.freeze({
    codeUnits: TEXT_SAMPLE.length,
    codePoints: Array.from(TEXT_SAMPLE).length,
    bytes: new TextEncoder().encode(TEXT_SAMPLE).byteLength,
    blobBytes: sample.blob.size,
    equal: data === TEXT_SAMPLE
  });
}
```

Với nguyên văn TEXT_SAMPLE trong bài, kết quả là codeUnits 94, codePoints 94, bytes 126, blobBytes 126 và equal true. Kiểm tra object thực trả về thay vì chỉ nhìn số dự đoán. Không thay TEXT_SAMPLE bằng chuỗi ASCII để làm ba độ dài vô tình bằng nhau rồi tuyên bố đã kiểm tiếng Việt.

### Bài 3

Đổi hằng thành 2 và đổi thông báo trong onDownload sang giá trị của hằng:

```javascript
status.textContent = "Đã tiếp nhận đủ " + MAX_DOWNLOAD_REQUESTS +
  " thao tác tải cho bản mẫu này.";
```

Điều kiện chặn vẫn nằm **trước** phép tăng requests. Không đổi thành lớn hơn sau khi tăng vì sẽ làm số lượt quan sát vượt giới hạn. Không release URL khi đạt hạn mức: ảnh còn có thể đang hiển thị, và nút Kết thúc vẫn là đường cleanup.

### Bài 4

Điểm chặn dữ liệu có thể được viết ngay trong typeInfo:

```javascript
function typeInfo(kind) {
  if (kind !== "text") throw new TypeError("KIND");
  return TYPE_INFO.text;
}
```

Đồng thời chỉ giữ option text ở HTML. Bảng TYPE_INFO có thể được rút về một khóa để giảm cấu hình thừa; điều quan trọng là cả suggestedName và makeSample đều đi qua cùng gate. Hàm makeSample không được tự bỏ qua gate rồi tạo PNG khi được gọi trực tiếp.

Bộ kiểm mới nên có khẳng định hai lời gọi PNG bị từ chối, thay cho các khẳng định tên/size PNG thành công. Không dùng bài sửa này để nhận định browser không hỗ trợ PNG.

### Bài 5

Registry chỉ phục vụ kiểm thử của bài:

```javascript
function createCountingRegistry() {
  let next = 0;
  let created = 0;
  let revoked = 0;
  const live = new Set();
  return Object.freeze({
    createObjectURL(blob) {
      if (!(blob instanceof Blob)) throw new TypeError("BLOB");
      const url = "blob:controlled/" + (++next);
      live.add(url);
      created += 1;
      return url;
    },
    revokeObjectURL(url) {
      if (!live.delete(url)) throw new Error("URL_NOT_OWNED");
      revoked += 1;
    },
    snapshot() {
      return Object.freeze({ created, revoked, live: live.size });
    }
  });
}

function checkLeaseAccounting() {
  const registry = createCountingRegistry();
  const blob = makeSample("text").blob;
  const first = createLease(blob, registry);
  const second = createLease(blob, registry);
  first.release();
  first.release();
  const middle = registry.snapshot();
  if (middle.created !== 2 || middle.revoked !== 1 || middle.live !== 1) {
    throw new Error("MIDDLE");
  }
  second.release();
  const end = registry.snapshot();
  if (end.created !== 2 || end.revoked !== 2 || end.live !== 0) {
    throw new Error("END");
  }
  return end;
}
```

Hai lời gọi tạo URL có hai định danh trong registry này, dù cùng Blob. first.release lặp không gọi revoke lần hai vì lease tự giữ cờ. Registry không mô phỏng kho URL native, storage partition, decoder hoặc thời điểm thu gom bộ nhớ; không đem số live 0 của Set làm bằng chứng browser đã trả bộ nhớ về hệ điều hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một Blob có type image/png và tên có đuôi .png vẫn chưa đủ để kết luận byte là PNG?
2. Preview văn bản đã hiện nhưng người học chưa bấm liên kết. Trang có bằng chứng nào cho thấy tệp đã nằm trong thư mục Downloads không?
3. Ảnh đã phát load; vì sao record vẫn phải giữ lease nếu liên kết tải còn hiện?
4. Trong lúc Blob.text đang chờ, người học bấm Kết thúc. Phép kiểm tra pending sau await bảo vệ điều gì, và có thực sự hủy việc đọc byte không?
5. Vì sao tên đề nghị được giới hạn theo code point, còn kích thước bản mẫu được giới hạn theo byte? Có thể đổi cả hai sang string.length không?
6. Bộ kiểm bằng DOM shim thấy preventDefault ở lần bấm thứ tư. Có được báo đã tải ba tệp, hoặc browser đã thu hồi bộ nhớ sau release không?

<details>
<summary>Mở đáp án và giải thích cho Câu hỏi 1–6</summary>

1. **MIME và đuôi là nhãn, không phải bộ mã hóa hay trình kiểm định nội dung.** Bài tạo byte PNG cố định từ nhánh cấu hình đã biết; quan hệ byte–MIME–đuôi đúng nhờ producer ấy, không nhờ đổi chuỗi tên.
2. **Không.** Preview chỉ cho thấy dữ liệu đã được đọc hoặc đưa vào một consumer của trang. Chưa có thao tác tải, càng chưa có bằng chứng lưu ngoài trang; ngay cả click được chấp nhận cũng không chứng minh lưu hoàn tất.
3. **Hai consumer dùng chung một tài nguyên.** Load chỉ là kết quả của consumer ảnh; liên kết còn có thể cần phân giải URL về sau. Chủ sở hữu record phải gỡ cả hai rồi mới release, không để ảnh tự kết thúc lease chung.
4. **Nó thu hồi quyền công bố của job cũ.** Nếu pending không còn đúng job hoặc ứng dụng đã dispose thì phần tiếp diễn thoát trước khi tạo URL. Blob.text không nhận AbortSignal trong mã này; đọc có thể vẫn hoàn tất, chỉ kết quả cũ không được dựng lại giao diện.
5. **Đơn vị đo theo hợp đồng khác nhau.** Code point giúp việc cắt không chia đôi cặp surrogate nhưng không bảo đảm giữ cả grapheme. Byte mới là kích thước Blob; string.length đếm code unit nên không thay được một trong hai hợp đồng mà vẫn giữ nguyên ý nghĩa.
6. **Không được suy cả hai điều đó.** Shim chỉ ghi handler chấp nhận ba sự kiện và chặn sự kiện sau, không thực hiện hành vi tải. Release trong registry giả chỉ chứng minh sổ theo dõi không còn lease sống; browser, bộ nhớ native và kết quả lưu vẫn cần bằng chứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ hai loại text/PNG cố định được nhận ở typeInfo; không thêm tệp người dùng hoặc dữ liệu cá nhân.
- [ ] Byte thực, MIME và phần mở rộng cùng xuất phát từ một nhánh loại đã biết; đổi tên không được coi là chuyển đổi định dạng.
- [ ] Ô tên ghi rõ “tên gốc, không gồm đuôi”; kiểm đầu vào 80 code point và tên gốc tối đa 40 theo hợp đồng đã công bố.
- [ ] Tên rỗng và tên dành riêng trong tập chính sách có kết quả dự phòng đã thử; không quảng bá tương thích mọi filesystem.
- [ ] Kích thước được đo bằng Blob.size theo byte và chặn trên 2.048; bản text đọc lại khớp chính xác chuỗi mẫu.
- [ ] Văn bản chỉ qua textContent; PNG nhỏ qua img; không điều hướng nội dung mẫu tới iframe hoặc mở nội dung chủ động.
- [ ] Chỉ có liên kết hiện rõ cho người dùng tự kích hoạt; không có lời gọi click tự động hoặc tải khi chuẩn bị.
- [ ] Bộ đếm giới hạn handler trước khi tăng; trạng thái chỉ nói đã nhận thao tác, không nhận đã lưu xong.
- [ ] Ảnh và link dùng chung lease; finish gỡ callback/src/href trước revoke và không revoke lặp.
- [ ] Job text bị kết thúc hoặc dispose không công bố muộn và không tạo URL mới; sáu lượt vẫn tính cả lượt bị bỏ.
- [ ] dispose là terminal và lặp an toàn theo hợp đồng adapter; pagehide không tự tái tạo tài nguyên khi khôi phục trang.
- [ ] Báo cáo tách Node/shim với browser thật; UI lưu, decoder, bàn phím, AT, bfcache và bộ nhớ còn NOT_TESTED khi chưa thử riêng.

## 8. Ranh giới bằng chứng và kết luận

Để nghiệm thu một triển khai theo bài, ghi từng lớp riêng:

| Lớp | Có thể xác minh từ logic/harness | Không được suy thêm |
| --- | --- | --- |
| Tên | Quy tắc chuẩn hóa và đuôi đề nghị cho ca đã nêu | Tên cuối trên mọi filesystem |
| Blob | Byte văn bản/PNG cố định, kích thước, MIME đặt bởi mã | Tệp ngoài trang đã tồn tại |
| Lease | Cặp create/revoke và thứ tự gỡ consumer trong adapter | Native bộ nhớ đã được thu hồi ngay |
| Preview | Text đi qua textContent; handler ảnh tôn trọng owner | Decoder, CSS hoặc AT đã hoạt động trên browser |
| Tải | Handler cho phép/chặn theo hạn mức, không gọi click tự động | Hộp thoại đã hiện hoặc tệp đã lưu hoàn tất |
| Vòng đời | dispose idempotent, pending cũ không công bố | bfcache và hành vi nền trên mọi browser |

Ở lượt soạn đầu, báo cáo Node v24.24.0 ghi nhận sáu đơn vị JavaScript phân tích cú pháp đạt, bộ công bố 30 điều kiện, 125 điều kiện điều phối/DOM shim và 16 điều kiện lời giải. Lượt rà soát độc lập chạy lại cả sáu đơn vị mã đã lưu: phân tích cú pháp đạt, bộ công bố vẫn đạt 30 và harness mới đạt 121 khẳng định bổ sung. Harness mới dùng Blob/TextEncoder native của Node, registry URL và DOM giả có kiểm soát; thử thứ tự cleanup, kết quả đọc muộn, callback ảnh cũ, hạn mức, lời giải, byte văn bản 126 và PNG 70 byte với ba CRC chunk đúng cùng scanline RGBA giải nén khớp. Số đếm của hai lượt thuộc hai bộ kiểm riêng, không cộng thành số ca độc lập hoặc độ bao phủ. Cả lượt rà soát không gọi mạng, không gọi click tự động và không thực thi hành vi tải của trình duyệt. Đây là bằng chứng logic/API dữ liệu, không phải bằng chứng giải mã ảnh native hoặc lưu tệp.

Bài không dùng một kết quả thử giả để thay thế một lớp khác. Phần native browser, UI lưu, bàn phím, công nghệ hỗ trợ, bfcache thật và bộ nhớ vẫn là NOT_TESTED.

Tư duy cần giữ lại là: dữ liệu quyết định cách xuất; tên là đề nghị có hợp đồng; preview và lưu tệp có bằng chứng khác nhau; tài nguyên có chủ sở hữu tới khi hết consumer. Khi bốn phần ấy tách rõ, một nút “Tải xuống” nhỏ cũng có thể được giải thích và kiểm thử mà không phải đoán.

## Tài liệu tham khảo

- [WHATWG HTML — Hyperlink download](https://html.spec.whatwg.org/multipage/links.html#attr-hyperlink-download): ý nghĩa tên đề nghị.
- [WHATWG HTML — Downloading resources](https://html.spec.whatwg.org/multipage/links.html#downloading-resources): quy trình do trình duyệt kiểm soát; không phải callback hoàn tất dành cho anchor của bài.
- [W3C File API — Blob](https://w3c.github.io/FileAPI/#blob-section) và [tạo/thu hồi Blob URL](https://w3c.github.io/FileAPI/#creating-revoking): byte, type và vòng đời URL. Editor's Draft có thể thay đổi.
- [WHATWG Encoding — TextEncoder](https://encoding.spec.whatwg.org/#interface-textencoder): mô hình mã hóa UTF-8.
- [Microsoft — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file): lý do không coi một tên chuỗi là tương thích mọi filesystem.
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): mục đích thông báo trạng thái không chiếm focus; là tài liệu giải thích, không chứng nhận mẫu đã đạt WCAG.
