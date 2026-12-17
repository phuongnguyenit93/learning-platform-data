# Chọn dữ liệu được lưu cục bộ và thời điểm khôi phục bản nháp của từng bước biểu mẫu

> **Trọng tâm bài học:** Chọn đúng các field được lưu trên thiết bị và thời điểm bản nháp từng bước được phép thay control. **Nguyên tắc cốt lõi:** Lưu, xem trước, áp dụng, đặt mặc định và xóa là những ý định riêng; dữ liệu đọc được chỉ trở thành lựa chọn hiện tại sau khi người học đồng ý và mọi điều kiện còn đúng.

## Mục tiêu học tập

- Phân biệt lựa chọn hiện tại, bản nháp lưu theo bước và kết quả nghiệp vụ đã được tiếp nhận.
- Chọn sessionStorage hoặc localStorage theo tuổi thọ và quan hệ tab, không nhầm namespace với cách ly dữ liệu.
- Thiết kế projection và decoder kiểm tra version, bước, enum, mốc thời gian và thời hạn.
- Kiểm chứng quyền áp dụng bằng revision, chữ ký, raw đã đọc và thời điểm sử dụng.
- Xử lý đọc, ghi hoặc xóa thất bại mà không mất lựa chọn hiện tại hay khẳng định rollback không có bằng chứng.
- Thiết kế phép thử độc lập cho quyền ghi, bước khác, hết hạn và cleanup; phân biệt fixture với kiểm thử storage thật.

Một biểu mẫu chia bước có ít nhất ba thứ dễ bị gọi chung là “trạng thái”: các lựa chọn đang hiển thị, bản nháp từng được ghi trên thiết bị và kết quả nghiệp vụ đã được hệ thống tiếp nhận. Bài này chỉ xử lý hai thứ đầu. Khôi phục một lựa chọn không chứng minh biểu mẫu đã gửi, người học đã hoàn thành bước hay dữ liệu còn được máy chủ chấp nhận.

Ta xây một phòng thử hai bước chọn kế hoạch học JavaScript trong trình duyệt. Dữ liệu chỉ là mã chủ đề, mã nhịp học và hai lựa chọn học liệu có sẵn. Không có ô văn bản tự do, tài khoản, tệp, thông tin cá nhân hay yêu cầu mạng. Chính giới hạn nhỏ này giúp nhìn rõ câu hỏi quan trọng: **bản nháp nào được phép thay thế phần giao diện nào, vào thời điểm nào?**

Kiến thức nền cần có là đọc `select.value`, `checkbox.checked`, gắn listener và phân biệt dữ liệu JavaScript với DOM. Không cần framework hay dịch vụ ngoài.

## 1. Quyết định hợp đồng lưu trước khi chọn nơi lưu

Đừng bắt đầu bằng một listener ghi mọi thứ sau mỗi phím. Hãy viết bảng chính sách trước. Với phòng thử này, hợp đồng được chọn như sau:

| Câu hỏi | Chính sách của phòng thử |
| --- | --- |
| Lưu gì? | Chỉ các mã cố định được liệt kê trong schema của từng bước |
| Không lưu gì? | DOM, Event, trạng thái focus, cờ cho phép lưu, cờ giả lập lỗi và mọi dữ liệu ngoài danh sách |
| Ai yêu cầu ghi? | Người học bật quyền ghi rồi bấm “Lưu bản nháp bước này” |
| Khi nào đọc bản nháp? | Chỉ khi người học bấm “Tìm bản nháp bước này” |
| Khi nào thay control? | Sau khi xem trước và bấm nút thay lựa chọn rõ ràng |
| Phạm vi một lần khôi phục? | Chỉ bước hiện tại; không chuyển bước và không sửa bước còn lại |
| Bản nháp tồn tại bao lâu theo ứng dụng? | Tối đa 30 phút tính từ lần ghi đó; đọc lại không gia hạn |
| Khi lưu trữ lỗi? | Giữ các lựa chọn đang có, báo đúng rằng chưa xác nhận được thao tác |
| Khi muốn xóa? | Xóa đúng khóa của bước hiện tại bằng nút riêng |
| Tải lại trang? | Không tự đọc kho và không tự chép bản nháp vào control |

Đây là các quyết định thiết kế của ví dụ, không phải quy tắc bắt buộc của Web Storage. Một sản phẩm có thể chọn tự lưu hoặc phục hồi sớm, nhưng phải xây lại hợp đồng về quyền ghi, dữ liệu nhạy cảm, xung đột và thông báo tương ứng. Không thay một dòng API rồi giữ nguyên mọi lời hứa.

### Tách lựa chọn hiện tại khỏi bản nháp

Giả sử người học đã lưu chủ đề `dom`, sau đó đổi sang `events` nhưng chưa lưu. Màn hình phải tiếp tục hiển thị `events`. Đọc được `dom` không khiến `dom` trở thành “sự thật mới hơn”.

Bản nháp là một ứng viên để người học cân nhắc, không phải lệnh. Vì vậy có hai thao tác khác nhau:

1. **Tìm:** đọc, giải mã và trình bày ứng viên, không thay giá trị.
2. **Áp dụng:** kiểm tra ứng viên còn dùng được rồi mới thay control của đúng bước.

Khoảng giữa hai thao tác chính là nơi một bản xem trước có thể trở nên cũ. Ta sẽ giữ một số phiên bản thay đổi trong bộ nhớ để không dùng bản xem trước ấy đè lên lựa chọn mới hơn.

### Không đồng nhất “bước đã xem” với “bước đã hoàn thành”

Một mã chủ đề hợp lệ chỉ đủ để phục hồi lựa chọn chủ đề. Nó không đủ chứng minh người học đã đọc nội dung, đồng ý điều khoản, thanh toán hay hoàn thành yêu cầu nào khác. Ví dụ không có field `completed` và không biến số bước đang mở thành dữ liệu xác nhận.

Nếu ứng dụng thật có một bước sau phụ thuộc bước trước, phải kiểm tra lại quan hệ đó sau phục hồi. Không đánh dấu mọi bước hợp lệ chỉ vì JSON đọc thành công.

## 2. Chọn sessionStorage theo phạm vi mong muốn

Phòng thử chọn `sessionStorage`, không chọn `localStorage`. Theo mô hình nền tảng, session storage gắn với origin và phiên của tab/ngữ cảnh duyệt cấp cao; dữ liệu có thể còn qua tải lại và phục hồi phiên trang. Một trang được mở với `opener` có thể nhận bản sao ban đầu, sau đó hai vùng riêng biệt không cập nhật lẫn nhau. Vì vậy không mô tả nó thành “không bao giờ có bản sao ở tab khác”. [MDN: sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage)

`localStorage` phù hợp một yêu cầu khác: dữ liệu có thể còn sau khi đóng rồi mở trình duyệt và được chia sẻ trong phạm vi origin. Nó không có thời hạn hết hạn tự động cho từng item. Đổi sang nó sẽ làm thay đổi cả thời gian lưu lẫn bài toán nhiều cửa sổ, không chỉ tên thuộc tính. [MDN: localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage)

| Nơi giữ | Mục đích có thể phù hợp | Điều không nên hứa |
| --- | --- | --- |
| Biến JavaScript | Lựa chọn của lần chạy hiện tại | Không hứa sống qua tải lại |
| `sessionStorage` | Bản nháp nhỏ phục vụ một phiên tab | Không hứa sao lưu bền vững hay cách ly theo đường dẫn |
| `localStorage` | Tùy chọn nhỏ cần sống lâu hơn phiên | Không hứa hết hạn theo nghiệp vụ hoặc khóa giao dịch nhiều tab |
| Kho phía máy chủ | Bản nháp liên thiết bị được thiết kế riêng | Không suy ra đã có chỉ vì frontend ghi thành công |

Chọn nơi lưu không thay thế chính sách chọn field. Dữ liệu lưu cục bộ cũng có thể nhạy cảm. Namespace trong tên khóa là quy ước tổ chức của ứng dụng; nó không phải ranh giới bảo mật giữa các đường dẫn cùng origin. Trong ví dụ, ta tránh vấn đề bằng việc chỉ cho phép mã mẫu không nhạy cảm, chứ không tuyên bố mã hóa hay che giấu được thông tin. [WHATWG HTML: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html)

### Một khóa cho một bước của đúng phòng thử

Ta dùng chính xác hai khóa:

- `bp:forms011:demo1:topic`
- `bp:forms011:demo1:pace`

Không lấy tên khóa từ nội dung người dùng. Không lặp qua mọi item cùng origin. Nút xóa chỉ biết khóa của bước đang mở. Việc nhiều bước dùng hai item cũng có hệ quả: không có giao dịch chung bảo đảm cả hai bước được ghi cùng lúc. Phòng thử cố ý coi mỗi bước là một bản nháp độc lập, không công bố một snapshot toàn bộ wizard.

Trong sản phẩm có nhiều lần điền song song, `demo1` phải được thay bằng một định danh luồng phù hợp do ứng dụng quản lý. Không dùng tên, email hoặc số điện thoại làm namespace. Cũng không coi một chuỗi ID trong storage là bằng chứng người dùng có quyền.

## 3. Chọn field và kiểm tra dữ liệu theo hai lớp

Đọc cả form rồi `JSON.stringify` mọi thuộc tính có vẻ tiện, nhưng khiến phạm vi lưu phụ thuộc markup. Người khác thêm một field vào giao diện là có thể vô tình mở rộng dữ liệu được giữ lại. Cách của bài này là chiếu giá trị sang một object mới theo schema nhỏ.

Hai schema dữ liệu là:

```js
// Bước topic:
const topicDataExample = { topic: "dom" }; // dom, events hoặc forms

// Bước pace:
const paceDataExample = { pace: "steady", aids: ["notes", "quiz"] };
// pace chỉ steady hoặc focused;
// aids là một mảng con không trùng của notes, quiz.
```

Một lựa chọn trong `select` đọc bằng `value` hiện tại, không đọc từ nhãn hay thứ tự option. Với checkbox, `checked` là Boolean của lựa chọn hiện tại; thuộc tính `checked` trong HTML và `defaultChecked` phục vụ mốc mặc định khác. [MDN: select.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/value), [MDN: input.checked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked)

Ta kiểm tra ở hai ranh giới:

1. **Trước khi lưu:** giá trị control được ánh xạ thành dữ liệu chỉ có field được phép.
2. **Sau khi đọc:** chuỗi JSON được giải mã, kiểm tra envelope rồi kiểm tra schema của đúng bước.

Kiểm tra lần hai vẫn cần dù ứng dụng là bên từng ghi. Bản cũ, phiên bản khác, dữ liệu bị xóa một phần hay thao tác của công cụ phát triển đều có thể làm dữ liệu không còn phù hợp. Không dùng thử–sai gán vào DOM để phát hiện lỗi.

### Envelope mô tả ý nghĩa của bản lưu

Bản lưu của bước chủ đề có hình dạng:

```json
{
  "version": 1,
  "step": "topic",
  "savedAt": 1900000000000,
  "expiresAt": 1900001800000,
  "data": { "topic": "dom" }
}
```

Các con số trên là dữ kiện minh họa cho quan hệ thời gian, không phải một bản nháp cần dùng trực tiếp hôm nay. Decoder của demo yêu cầu:

- Đúng năm field của envelope và đúng phiên bản `1`.
- `step` trùng bước đang được yêu cầu đọc.
- Hai mốc là số nguyên an toàn, không âm.
- `expiresAt - savedAt` đúng thời hạn 30 phút của ví dụ.
- `savedAt` không ở tương lai so với đồng hồ được truyền vào.
- `now < expiresAt`; bằng thời điểm hết hạn cũng bị từ chối.
- `data` có đúng field, đúng enum, không có học liệu lặp.

`JSON.parse` chỉ biến JSON hợp lệ thành một giá trị JavaScript; giá trị đó có thể là object, mảng, số hoặc `null`. Parse không thay cho các điều kiện nghiệp vụ trên và có thể ném `SyntaxError` nếu chuỗi sai cú pháp. [MDN: JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse)

Với schema này, hết hạn là **không còn được áp dụng**. Nó không đồng nghĩa item đã được xóa vật lý. Demo không có timer quét kho và không tự xóa khi đọc. Muốn xóa, người học bấm nút xóa đúng bước. Đồng hồ thiết bị cũng không phải đồng hồ đáng tin cho kiểm soát truy cập hay nghiệp vụ có giá trị cao; thời hạn ở đây chỉ là chính sách tiện ích cho bản nháp mẫu.

## 4. Chọn thời điểm khôi phục và quyền ghi vào giao diện

Một trình tự dễ làm mất dữ liệu là:

1. Bắt đầu đọc bản nháp.
2. Người dùng sửa control.
3. Kết quả đọc cũ về rồi gán ngược vào control.

Web Storage hiện dùng các phương thức đồng bộ. [MDN: Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API) Tuy vậy, màn hình “xem trước rồi áp dụng” vẫn có khoảng chờ do người dùng quyết định. Nếu sau này đổi kho sang một API bất đồng bộ, khoảng chờ còn rõ hơn. Hợp đồng quyền ghi nên có ngay từ đầu.

### Giữ revision của từng bước

Demo duy trì một chữ ký JSON của lựa chọn hiện tại và một số `revision` cho từng bước. Chỉ khi lựa chọn thực sự khác chữ ký cũ mới tăng revision. Một checkbox phát cả `input` rồi `change` không tự làm số tăng hai lần nếu dữ liệu không đổi.

Khi tìm ứng viên, ta chụp các trường dưới đây. Chuỗi `raw` được rút gọn trong đoạn minh họa hình dạng, không dùng đoạn này làm fixture phục hồi:

```js
const candidateExample = {
  step: "topic",
  revision: 2,
  signature: "{\"topic\":\"events\"}",
  raw: "...chuỗi bản nháp vừa đọc...",
  record: {
    version: 1, step: "topic",
    savedAt: 1900000000000, expiresAt: 1900001800000,
    data: { topic: "dom" }
  }
};
```

Ứng viên chỉ có quyền thay control khi:

- Instance chưa bị gỡ.
- Vẫn đang ở bước đã tìm.
- Revision và chữ ký hiện tại chưa đổi kể từ khi tìm.
- Đọc lại đúng khóa vẫn cho cùng chuỗi `raw`.
- Decoder vẫn chấp nhận thời hạn và schema ở thời điểm áp dụng.

Chữ ký không phải hàm băm bảo mật. Nó chỉ là phép so sánh ổn định của object nhỏ do chính code dựng theo thứ tự cố định. Revision cũng chỉ thuộc lần mount hiện tại, không phải số phiên bản máy chủ.

### “Không đè lựa chọn mới” không có nghĩa cấm người dùng thay ý định

Nếu người học sửa rồi mới chủ động bấm Tìm, màn hình cho xem cả lựa chọn đang có và bản lưu. Sau đó nút “Thay lựa chọn…” là một ý định thay thế rõ ràng. Điều bị chặn là dùng **ứng viên đã tìm trước lần sửa mới**, không phải mọi hành động phục hồi có chủ đích.

Bấm đổi bước phải hủy ứng viên cũ. Bấm áp dụng không tự chuyển bước, không tự lưu lại và không làm thời hạn mới bắt đầu. Việc điều hướng, ghi kho và thay control là ba lệnh khác nhau.

### Luồng quyền áp dụng của một ứng viên

Sơ đồ mô tả nhánh Tìm–Thay lựa chọn. Lưu là lệnh riêng; render và đổi bước không tự rẽ sang ghi kho.

```mermaid
flowchart TD
    A["Người học bấm Tìm ở bước hiện tại"] --> B["Đồng bộ chữ ký và thu hồi ứng viên cũ"]
    B --> C["Thử đọc đúng khóa trong phần bắt lỗi"]
    C --> D{"Đọc thành công?"}
    D -->|Không| X["Báo lý do, giữ control và không tự xóa kho"]
    D -->|Có| E{"Envelope, bước, data và thời hạn hợp lệ?"}
    E -->|Không| X
    E -->|Có| F["Giữ raw, revision, chữ ký và record để xem trước"]
    F --> G["Người học bấm Thay lựa chọn"]
    G --> H["Đọc lại lựa chọn hiện tại trước khi xét ứng viên"]
    H --> I{"Đúng bước, revision và chữ ký chưa đổi?"}
    I -->|Không| X
    I -->|Có| J["Đọc lại khóa và giải mã tại thời điểm áp dụng"]
    J --> K{"Cùng raw và vẫn hợp lệ?"}
    K -->|Không| X
    K -->|Có| L["Đặt toàn bộ control của đúng bước từ data"]
    L --> M["Đồng bộ bộ nhớ, bỏ ứng viên và render"]
    M --> N["Không chuyển bước, không ghi lại, không gia hạn"]
    O["Sửa lựa chọn hoặc đổi bước"] --> P["Thu hồi ứng viên không còn quyền ghi"]
    Q["Chủ sở hữu gỡ bộ điều khiển"] --> R["Đặt disposed và abort mười listener"]
    P --> X
    R --> S["Callback cũ không được đọc kho hay thay UI"]
```

Nhánh lỗi không ra lệnh khôi phục mặc định. Dữ liệu đang sửa và item lưu là hai tài nguyên được giữ theo hợp đồng riêng.

## 5. Ví dụ hoàn chỉnh: hai bước, lưu chủ động và phục hồi có xem trước

Tạo file `step-drafts.html`, chép toàn bộ mã dưới đây và phục vụ qua môi trường phát triển HTTP/HTTPS có origin ổn định. Đừng dùng kết quả của URL `file:` để kết luận về chính sách lưu trữ. Không cần thư viện và mã không gửi yêu cầu mạng.

Có thể thử toàn bộ lựa chọn mà không bật quyền ghi. Phòng thử chỉ đụng hai khóa riêng khi bấm Lưu, Tìm, Áp dụng hoặc Xóa. Ô giả lập lỗi chặn cả thao tác đọc, ghi và xóa của adapter, không đổi cài đặt trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bản nháp riêng cho từng bước</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 58rem;
      margin: 2rem auto; padding: 0 1rem; color: #172d3c; }
    fieldset { margin: 1rem 0; padding: 1rem; border: 1px solid #788b98; }
    label { display: block; margin: .7rem 0; }
    select, button { font: inherit; padding: .45rem; }
    button { margin: .25rem; }
    button:focus-visible, input:focus-visible, select:focus-visible {
      outline: 3px solid #075ca8; outline-offset: 3px;
    }
    [hidden] { display: none !important; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3f6;
      padding: 1rem; border-radius: .3rem; }
    .actions { border-block: 1px solid #c2cdd4; padding: .7rem 0; }
    .notice { border-left: .3rem solid #356b89; padding-left: .8rem; }
  </style>
</head>
<body>
<section id="lab" aria-labelledby="title">
  <h1 id="title">Bản nháp lựa chọn mẫu</h1>
  <p>Hai bước dưới đây chỉ có mã mẫu. Không nhập thông tin cá nhân.
    Không có gửi form, tự lưu, đọc kho khi tải trang hay yêu cầu mạng.</p>
  <p class="notice">Bản nháp dùng sessionStorage của origin trong phiên tab.
    Quy tắc ứng dụng: từ chối áp dụng sau 30 phút. Đây không phải bản sao lưu.</p>

  <h2 id="stepTitle" tabindex="-1">Bước 1/2: Chủ đề</h2>
  <fieldset id="topicStep">
    <legend>Chủ đề muốn học</legend>
    <label for="topic">Chủ đề
      <select id="topic">
        <option value="dom">DOM</option>
        <option value="events">Sự kiện</option>
        <option value="forms">Biểu mẫu</option>
      </select>
    </label>
  </fieldset>

  <fieldset id="paceStep" hidden>
    <legend>Nhịp và học liệu</legend>
    <label for="pace">Nhịp học
      <select id="pace">
        <option value="steady">Đều đặn</option>
        <option value="focused">Tập trung</option>
      </select>
    </label>
    <label><input id="notes" type="checkbox"> Ghi chú mẫu</label>
    <label><input id="quiz" type="checkbox"> Câu hỏi mẫu</label>
  </fieldset>

  <nav aria-label="Chọn bước">
    <button id="previous" type="button">Bước trước</button>
    <button id="next" type="button">Bước tiếp</button>
  </nav>

  <label>
    <input id="allowSave" type="checkbox">
    Cho phép ghi các lựa chọn mẫu khi tôi bấm Lưu
  </label>
  <p>Bỏ chọn chỉ chặn lần ghi tiếp theo, không tự xóa bản cũ.
    Dùng nút Xóa nếu muốn xóa bản nháp của bước hiện tại.</p>
  <label>
    <input id="failStorage" type="checkbox">
    Giả lập adapter lưu trữ từ chối mọi thao tác
  </label>

  <div class="actions">
    <button id="save" type="button">Lưu bản nháp bước này</button>
    <button id="inspect" type="button">Tìm bản nháp bước này</button>
    <button id="apply" type="button" disabled>
      Thay lựa chọn bước này bằng bản xem trước
    </button>
    <button id="forget" type="button">Xóa bản nháp bước này</button>
    <button id="defaults" type="button">Mặc định bước này</button>
    <button id="dispose" type="button">Gỡ bộ điều khiển</button>
  </div>

  <p id="status" role="status" aria-live="polite"></p>
  <h2>Lựa chọn hiện tại</h2>
  <pre id="current"></pre>
  <h2>Bản xem trước chờ quyết định</h2>
  <pre id="preview">Chưa tìm bản nháp.</pre>
</section>

<script type="module">
const VERSION = 1;
const TTL_MS = 30 * 60 * 1000;
const MAX_CHARS = 1200;
const STEP_IDS = ["topic", "pace"];
const TOPICS = ["dom", "events", "forms"];
const PACES = ["steady", "focused"];
const AIDS = ["notes", "quiz"];
const KEYS = {
  topic: "bp:forms011:demo1:topic",
  pace: "bp:forms011:demo1:pace"
};

function hasExactKeys(value, expected) {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) return false;
  const actual = Object.keys(value).sort();
  const wanted = [...expected].sort();
  return actual.length === wanted.length &&
    actual.every((key, index) => key === wanted[index]);
}

function decodeStepData(step, value) {
  if (step === "topic") {
    if (!hasExactKeys(value, ["topic"]) ||
        !TOPICS.includes(value.topic)) return null;
    return { topic: value.topic };
  }
  if (step === "pace") {
    if (!hasExactKeys(value, ["pace", "aids"]) ||
        !PACES.includes(value.pace) ||
        !Array.isArray(value.aids) ||
        value.aids.length > AIDS.length ||
        value.aids.some(item => !AIDS.includes(item)) ||
        new Set(value.aids).size !== value.aids.length) return null;
    return {
      pace: value.pace,
      aids: AIDS.filter(item => value.aids.includes(item))
    };
  }
  return null;
}

function decodeRecord(raw, step, now) {
  const invalid = reason => ({ ok: false, kind: "invalid", reason });
  if (raw === null) return { ok: false, kind: "missing" };
  if (typeof raw !== "string" || raw.length > MAX_CHARS) {
    return invalid("Độ dài hoặc kiểu dữ liệu không đúng.");
  }
  let value;
  try {
    value = JSON.parse(raw);
  } catch {
    return invalid("Chuỗi không phải JSON hợp lệ.");
  }
  if (!hasExactKeys(value,
      ["version", "step", "savedAt", "expiresAt", "data"]) ||
      value.version !== VERSION || value.step !== step) {
    return invalid("Phiên bản, bước hoặc envelope không phù hợp.");
  }
  if (!Number.isSafeInteger(now) || now < 0 ||
      !Number.isSafeInteger(value.savedAt) || value.savedAt < 0 ||
      !Number.isSafeInteger(value.expiresAt) ||
      value.expiresAt - value.savedAt !== TTL_MS ||
      value.savedAt > now) {
    return invalid("Mốc thời gian không phù hợp.");
  }
  const data = decodeStepData(step, value.data);
  if (data === null) return invalid("Lựa chọn không thuộc schema của bước.");
  if (now >= value.expiresAt) {
    return { ok: false, kind: "expired" };
  }
  return {
    ok: true,
    record: {
      version: VERSION,
      step,
      savedAt: value.savedAt,
      expiresAt: value.expiresAt,
      data
    }
  };
}

function mountDraftWizard(root, options = {}) {
  const storageProvider = options.storageProvider ??
    (() => window.sessionStorage);
  const now = options.now ?? (() => Date.now());
  const get = selector => root.querySelector(selector);
  const topic = get("#topic");
  const pace = get("#pace");
  const notes = get("#notes");
  const quiz = get("#quiz");
  const allowSave = get("#allowSave");
  const failStorage = get("#failStorage");
  const stepTitle = get("#stepTitle");
  const topicStep = get("#topicStep");
  const paceStep = get("#paceStep");
  const previous = get("#previous");
  const next = get("#next");
  const saveButton = get("#save");
  const inspectButton = get("#inspect");
  const applyButton = get("#apply");
  const forgetButton = get("#forget");
  const defaultsButton = get("#defaults");
  const disposeButton = get("#dispose");
  const current = get("#current");
  const preview = get("#preview");
  const status = get("#status");

  const scope = new AbortController();
  let disposed = false;
  let index = 0;
  let candidate = null;
  const revisions = { topic: 0, pace: 0 };

  function stepId() {
    return STEP_IDS[index];
  }

  function readStep(step) {
    if (step === "topic") return { topic: topic.value };
    return {
      pace: pace.value,
      aids: AIDS.filter(item => item === "notes" ? notes.checked : quiz.checked)
    };
  }

  // Chỉ mô tả lựa chọn trong DOM, không đọc storage.
  const signatures = {
    topic: JSON.stringify(readStep("topic")),
    pace: JSON.stringify(readStep("pace"))
  };

  function say(message) {
    if (!disposed) status.textContent = message;
  }

  function syncStep(step) {
    const signature = JSON.stringify(readStep(step));
    if (signature === signatures[step]) return false;
    signatures[step] = signature;
    revisions[step] += 1;
    if (candidate?.step === step) candidate = null;
    return true;
  }

  function storageTry(operation) {
    try {
      if (failStorage.checked) {
        throw new Error("Simulated storage refusal");
      }
      // Getter nằm trong try, không chỉ riêng setItem.
      return { ok: true, value: operation(storageProvider()) };
    } catch {
      return { ok: false };
    }
  }

  function render() {
    if (disposed) return;
    const step = stepId();
    topicStep.hidden = step !== "topic";
    paceStep.hidden = step !== "pace";
    stepTitle.textContent = step === "topic" ?
      "Bước 1/2: Chủ đề" : "Bước 2/2: Nhịp và học liệu";
    previous.disabled = index === 0;
    next.disabled = index === STEP_IDS.length - 1;
    saveButton.disabled = !allowSave.checked;
    applyButton.disabled = candidate === null;
    current.textContent = JSON.stringify({
      step,
      revision: revisions[step],
      choices: readStep(step)
    }, null, 2);
    preview.textContent = candidate === null ?
      "Không có bản xem trước còn quyền áp dụng. Bấm Tìm nếu cần." :
      JSON.stringify({
        step: candidate.step,
        savedAt: candidate.record.savedAt,
        expiresAt: candidate.record.expiresAt,
        savedChoices: candidate.record.data,
        currentChoicesAtLookup: JSON.parse(candidate.signature)
      }, null, 2);
  }

  function moveStep(delta) {
    if (disposed) return;
    const destination = index + delta;
    if (destination < 0 || destination >= STEP_IDS.length) return;
    syncStep(stepId());
    index = destination;
    syncStep(stepId());
    candidate = null;
    render();
    stepTitle.focus();
    say("Đã đổi bước. Chưa đọc hoặc ghi kho cho bước này.");
  }

  function saveCurrent() {
    if (disposed) return;
    if (!allowSave.checked) {
      say("Chưa cho phép ghi. Lựa chọn hiện tại vẫn được giữ.");
      return;
    }
    const step = stepId();
    syncStep(step);
    candidate = null;
    const data = decodeStepData(step, readStep(step));
    const savedAt = now();
    if (data === null || !Number.isSafeInteger(savedAt) || savedAt < 0 ||
        !Number.isSafeInteger(savedAt + TTL_MS)) {
      render();
      say("Không tạo bản lưu: lựa chọn hoặc thời gian không phù hợp.");
      return;
    }
    const raw = JSON.stringify({
      version: VERSION, step, savedAt,
      expiresAt: savedAt + TTL_MS, data
    });
    const result = storageTry(area => {
      area.setItem(KEYS[step], raw);
      return area.getItem(KEYS[step]) === raw;
    });
    render();
    say(result.ok && result.value ?
      "Đã ghi và đọc lại đúng bản nháp của bước này." :
      "Không xác nhận được bản lưu. Lựa chọn trên màn hình không đổi; " +
      "nếu ghi đã xảy ra nhưng đọc lại lỗi, kho có thể đã thay đổi.");
  }

  function inspectCurrent() {
    if (disposed) return;
    const step = stepId();
    syncStep(step);
    candidate = null;
    const result = storageTry(area => area.getItem(KEYS[step]));
    if (!result.ok) {
      render();
      say("Không đọc được kho. Giữ nguyên lựa chọn; có thể thử lại sau.");
      return;
    }
    const decoded = decodeRecord(result.value, step, now());
    if (!decoded.ok) {
      render();
      const reason = decoded.kind === "missing" ? "Chưa có bản nháp." :
        decoded.kind === "expired" ? "Bản nháp đã hết hạn áp dụng." :
        "Bản nháp không hợp schema: " + decoded.reason;
      say(reason + " Không thay control và không tự xóa item.");
      return;
    }
    candidate = {
      step,
      revision: revisions[step],
      signature: signatures[step],
      raw: result.value,
      record: decoded.record
    };
    render();
    say("Chỉ xem trước. Bấm Thay lựa chọn nếu muốn dùng đúng bản này.");
  }

  function writeStep(step, data) {
    if (step === "topic") {
      topic.value = data.topic;
    } else {
      pace.value = data.pace;
      notes.checked = data.aids.includes("notes");
      quiz.checked = data.aids.includes("quiz");
    }
  }

  function applyCurrent() {
    if (disposed) return;
    const step = stepId();
    // Nhận cả thay đổi bằng mã chưa phát input/change.
    syncStep(step);
    const selected = candidate;
    if (selected === null || selected.step !== step ||
        selected.revision !== revisions[step] ||
        selected.signature !== signatures[step]) {
      candidate = null;
      render();
      say("Bản xem trước đã cũ hoặc chưa có. Tìm lại trước khi thay lựa chọn.");
      return;
    }
    const result = storageTry(area => area.getItem(KEYS[step]));
    if (!result.ok || result.value !== selected.raw) {
      candidate = null;
      render();
      say("Không xác nhận được cùng bản lưu. Tìm lại; chưa thay lựa chọn.");
      return;
    }
    const decoded = decodeRecord(result.value, step, now());
    if (!decoded.ok) {
      candidate = null;
      render();
      say("Bản lưu không còn dùng được. Chưa thay lựa chọn.");
      return;
    }
    writeStep(step, decoded.record.data);
    syncStep(step);
    candidate = null;
    render();
    say("Đã thay lựa chọn của đúng bước hiện tại. " +
      "Không chuyển bước, không ghi lại và không gia hạn bản nháp.");
  }

  function forgetCurrent() {
    if (disposed) return;
    const step = stepId();
    candidate = null;
    const result = storageTry(area => {
      area.removeItem(KEYS[step]);
      return area.getItem(KEYS[step]) === null;
    });
    render();
    say(result.ok && result.value ?
      "Đã xác nhận khóa bản nháp của bước này không còn. " +
      "Lựa chọn hiện tại và bước khác được giữ." :
      "Không xác nhận được việc xóa. Lựa chọn hiện tại không bị xóa; " +
      "có thể thử lại khi kho cho phép.");
  }

  function useDefaults() {
    if (disposed) return;
    const step = stepId();
    writeStep(step, step === "topic" ?
      { topic: "dom" } : { pace: "steady", aids: [] });
    syncStep(step);
    candidate = null;
    render();
    say("Đã đặt mặc định cho bước này trong bộ nhớ. Không đọc hoặc sửa kho.");
  }

  function onControlChange(event) {
    if (disposed) return;
    const target = event.target;
    let step = null;
    if (target === topic) step = "topic";
    if (target === pace || target === notes || target === quiz) step = "pace";
    if (step !== null) {
      if (syncStep(step)) {
        render();
        say("Lựa chọn đã đổi; không tự lưu. Bản xem trước cũ đã bị thu hồi.");
      }
      return;
    }
    if (event.type !== "change") return;
    if (target === allowSave) {
      render();
      say(allowSave.checked ?
        "Đã cho phép nút Lưu ghi các mã mẫu. Bật quyền không ghi kho." :
        "Đã chặn lần ghi tiếp theo. Bản nháp cũ không tự bị xóa.");
    } else if (target === failStorage) {
      candidate = null;
      render();
      say("Đã đổi chế độ giả lập. Tìm lại nếu cần bản xem trước mới.");
    }
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    candidate = null;
    scope.abort();
    root.querySelectorAll("input, select, button")
      .forEach(control => { control.disabled = true; });
    preview.textContent = "Bộ điều khiển đã gỡ; không còn ứng viên.";
    status.textContent = "Đã gỡ đúng bộ điều khiển này. Không xóa kho.";
  }

  const listen = (target, type, callback) =>
    target.addEventListener(type, callback, { signal: scope.signal });
  listen(root, "input", onControlChange);
  listen(root, "change", onControlChange);
  listen(previous, "click", () => moveStep(-1));
  listen(next, "click", () => moveStep(1));
  listen(saveButton, "click", saveCurrent);
  listen(inspectButton, "click", inspectCurrent);
  listen(applyButton, "click", applyCurrent);
  listen(forgetButton, "click", forgetCurrent);
  listen(defaultsButton, "click", useDefaults);
  listen(disposeButton, "click", dispose);

  render();
  say("Sẵn sàng. Chưa đọc hoặc ghi kho; quyền ghi đang do ô cho phép quyết định.");
  return dispose;
}

mountDraftWizard(document.querySelector("#lab"));
</script>
</body>
</html>
```

### Hợp đồng đầu vào–đầu ra để nghiệm thu

Trong fixture mới, dùng đồng hồ T hợp lệ và Map storage riêng; bắt đầu ở topic=dom, chưa có item, quyền ghi tắt. Trên trình duyệt thật dùng thời điểm hiện tại; không giả định cơ chế phục hồi control của trình duyệt giống fixture.

| Đầu vào / ý định | Kết quả cần thấy | Điều không được phát sinh |
| --- | --- | --- |
| Mount rồi sang pace | Bước hiển thị đổi, lựa chọn từng bước còn ở bộ nhớ | Không lấy provider hoặc đọc/ghi item |
| Về topic, chọn events, cho phép rồi Lưu tại T | Envelope topic hợp lệ; readback đúng mới xác nhận | Không lưu cờ UI hay data của pace |
| Sửa topic thành forms rồi Tìm | Preview events và current forms cùng tồn tại | Không thay control chỉ vì đọc được item |
| Áp dụng khi chưa sửa tiếp và còn trong hạn | Topic thành events; revision đồng bộ theo thay đổi thực | Không chuyển bước, ghi lại hoặc gia hạn |
| Tìm rồi sửa dom trước khi Áp dụng | Ứng viên cũ bị từ chối, current giữ dom | Không đè lựa chọn mới |
| Tìm hợp lệ rồi now đạt expiresAt | Handler Áp dụng từ chối dù nút trước đó enabled | Không tự xóa item hết hạn |
| Adapter đọc/ghi/xóa từ chối | Thông báo đúng mức chắc chắn; control còn nguyên | Không khẳng định rollback sau lỗi readback |

Bảng bổ sung cho chuỗi thử dưới đây. Hai biên cần kiểm riêng là lựa chọn mới làm ứng viên cũ và hết hạn giữa Tìm với Áp dụng; cả hai phải được chặn trong handler, không chỉ bằng disabled.

### Dữ kiện và đầu ra của một lượt thử

Bắt đầu bằng tab mẫu mới hoặc xóa đúng hai bản nháp của phòng thử bằng nút ở từng bước. Không xóa toàn bộ storage của origin.

1. Ở bước 1, chọn `events`. Khi quyền ghi chưa bật, nút Lưu bị vô hiệu hóa.
2. Bật quyền ghi, bấm Lưu. Thông báo xác nhận ghi và đọc lại; bước 1 vẫn là `events`.
3. Chọn `forms`. Không có thao tác ghi mới.
4. Bấm Tìm: bản xem trước có `events`, còn lựa chọn hiện tại là `forms`.
5. Bấm Thay lựa chọn: bước 1 trở lại `events`, không tự sang bước 2.
6. Sang bước 2, chọn `focused` và `quiz`, rồi bấm Lưu.
7. Về bước 1: vẫn là `events`. Tìm ở bước 1 không đọc bản nháp bước 2.
8. Tải lại trang cùng tab: code không tự tìm hoặc áp dụng. Giá trị control ban đầu có thể chịu ảnh hưởng cơ chế phục hồi form của trình duyệt; chỉ quan sát “ô còn giá trị” không chứng minh ứng dụng đã đọc bản nháp.
9. Bấm Tìm ở bước cần dùng rồi quyết định có áp dụng hay không.

Biên quan trọng thứ nhất: sau bước 4, đổi chủ đề một lần nữa. Ứng viên phải biến mất và nút áp dụng bị khóa. Biên thứ hai: bật giả lập lỗi trước khi Tìm/Lưu/Xóa; lựa chọn DOM không được bị đặt về mặc định vì lỗi storage.

### Những lựa chọn thiết kế đáng giữ

**Đường đọc kho có chủ sở hữu.** `render()` chỉ đọc control và biến bộ nhớ. Nó không gọi `getItem()`. Vì vậy một lần đổi checkbox, đổi bước hoặc cập nhật thông báo không vô tình kéo theo thao tác kho.

**Phép lưu tạo dữ liệu mới.** `decodeStepData()` không trả nguyên object đầu vào. Nó dựng object chỉ có field hợp lệ và đưa mảng học liệu về thứ tự cố định. Nhờ đó chữ ký có ý nghĩa so sánh ổn định, còn field lạ không được mang tiếp.

**Áp dụng là một lệnh có hai lần kiểm tra.** Lần Tìm kiểm tra để hiển thị; lần Áp dụng kiểm tra lại để thay control. Không chuyển trách nhiệm sang một nút enabled từ vài phút trước. Nút có thể vẫn trông sẵn sàng khi bản nháp vừa hết hạn, nhưng handler sẽ từ chối.

**Lỗi ghi không làm hỏng lựa chọn đang sửa.** Adapter trả kết quả thất bại, không ném lỗi ra ngoài handler. Một failure sau `setItem` nhưng trong lúc đọc lại không đủ để nói rằng kho hoàn toàn chưa đổi, nên thông báo dùng “không xác nhận được”, không khẳng định rollback.

**Mặc định và xóa là hai việc riêng.** Nút Mặc định ghi vào control của bước hiện tại, không gọi `removeItem`. Nút Xóa sửa đúng item, không đặt lại control. `form.reset()` là thao tác phục hồi mốc mặc định control, không tự có hợp đồng xóa dữ liệu lưu cục bộ. [MDN: form.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset)

**Hủy vòng đời không đồng nghĩa xóa dữ liệu.** Dispose thu hồi listener và quyền thao tác của instance. Dữ liệu trước đó được lưu theo một ý định khác; muốn xóa phải dùng lệnh xóa khi bộ điều khiển còn hoạt động. `AbortSignal` là cơ chế kết thúc đăng ký có hỗ trợ signal, không phải giao dịch hoàn tác thao tác storage đã hoàn tất. [MDN: addEventListener — signal](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

## 6. Đọc kỹ các đường thất bại và xung đột

### Getter cũng có thể không được phép

Không viết `const area = sessionStorage` ở ngoài phần bắt lỗi rồi chỉ bắt `setItem`. Truy cập thuộc tính đã có thể ném lỗi khi origin hay chính sách không cho phép. Trong demo, cả lấy vùng storage và thao tác trên vùng đều nằm trong `storageTry`.

Việc thấy tên API tồn tại cũng không chứng minh lần ghi hiện tại sẽ thành công. Không cần “thử ghi” một khóa ẩn khi mở trang; ví dụ thực hiện chính thao tác đã được người học yêu cầu rồi xử lý kết quả. [MDN: Using the Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API/Using_the_Web_Storage_API)

`setItem` nhận chuỗi và có thể thất bại vì hạn mức. JSON là định dạng tuần tự hóa do ví dụ chọn, không phải loại object được Storage tự giữ. Chỉ báo thành công khi đường code đã thực hiện và đọc lại đúng chuỗi mong đợi. [MDN: Storage.setItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/setItem)

`getItem` trả `null` khi khóa không có; đừng gộp `null` với mọi chuỗi rỗng hoặc JSON không hợp lệ thành cùng một tình huống. “Không có” cho phép bắt đầu mới; “có nhưng không giải mã được” cần thông báo khác và không được âm thầm thay dữ liệu đang sửa. [MDN: Storage.getItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/getItem)

### Xóa phải đúng phạm vi và đúng mức chắc chắn

`removeItem(key)` chỉ xóa item có khóa đó; khóa chưa tồn tại cũng không khiến thao tác lỗi chỉ vì không có item. Demo đọc lại để xác nhận khóa không còn. Không dùng `clear()` cho nút “xóa bản nháp bước này”, vì phạm vi của lệnh ấy không phải một bước. [MDN: Storage.removeItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/removeItem)

Nếu người học bỏ quyền ghi, hệ thống không tự nhận đó là lệnh xóa. Câu chữ trên UI nói rõ điều này. Một sản phẩm có thể chọn “tắt đồng thời xóa”, nhưng tên nút và kết quả phải diễn tả đúng lựa chọn đó.

### So sánh raw không tạo một giao dịch nhiều bên

Demo đọc lại chuỗi ngay trước áp dụng để phát hiện item bị đổi từ lúc xem trước. Nó không tuyên bố khóa được độc quyền. Chính sách của phòng thử là một instance đang điều khiển hai khóa, không có iframe hay bộ ghi nền cùng tham gia. Nếu chuyển sang nhiều tác giả ghi đồng thời, cần thiết kế phối hợp và xử lý xung đột riêng; không đặt một vòng đọc–ghi rồi gọi là atomic transaction.

`storage` event cũng không phải một phản hồi xác nhận cho chính trang vừa ghi. Nó được giao cho tài liệu khác cùng vùng storage thích hợp; với session storage, phạm vi đó không phải mọi tab cùng origin. Do vậy ví dụ cập nhật thông báo trực tiếp từ kết quả thao tác và không chờ một event vốn không dành cho cửa sổ vừa thay đổi. [MDN: storage event](https://developer.mozilla.org/en-US/docs/Web/API/Window/storage_event)

### Ghi bằng code phải đi cùng đồng bộ model

Gán `select.value` hoặc `checkbox.checked` trong hàm khôi phục không phải thao tác người dùng và không nên được xử lý bằng cách phát một loạt sự kiện giả để “nhờ” autosave chạy. Ở đây ta biết chính mình vừa ghi, nên gọi `syncStep` và `render` trực tiếp.

Nhờ tách đó, khôi phục không tự gia hạn bản nháp, không tự bật quyền ghi, không nhân đôi listener và không đánh dấu một lần submit chưa từng xảy ra.

## 7. Mở rộng sang luồng nhiều bước mà không phá hợp đồng

### Bước phụ thuộc dữ liệu của bước trước

Giả sử nhịp `focused` chỉ dùng được với chủ đề `events` theo một quy tắc mới. Lúc đó hai draft độc lập không đủ để chấp nhận một kế hoạch tổng hợp. Một cách thiết kế là:

- Phục hồi riêng từng bước thành lựa chọn đang sửa, chưa xác nhận kết quả chung.
- Sau mỗi thay đổi, tính lại điều kiện bước sau từ model hiện tại.
- Nếu lựa chọn cũ không còn phù hợp, hiển thị lý do và yêu cầu chọn lại.
- Không âm thầm đổi sang một giá trị “gần nhất” rồi nói đã khôi phục đầy đủ.
- Chỉ xác nhận toàn bộ luồng khi schema và quan hệ giữa các bước đều được xét.

Đây là phần mở rộng theo nghiệp vụ giả định, không phải quy tắc của demo chạy được. Đừng thêm một ràng buộc vào lời giải bài tập rồi mong chương trình gốc đã thực hiện nó.

### Phiên bản mới và chính sách chuyển đổi

Version không phải nhãn trang trí. Nếu phiên bản 2 đổi `pace` từ hai mã sang một cấu trúc khác, việc đọc object version 1 như version 2 có thể hợp cú pháp nhưng sai ý nghĩa.

Bài này chọn từ chối version khác. Nếu cần migration, hãy viết hàm chuyển từ một phiên bản được biết rõ sang phiên bản đích, kiểm tra lại đầu ra rồi cho người học xem. Không đoán ý nghĩa của field lạ, không nhập toàn bộ object bằng phép merge tổng quát và không dùng việc parse được làm bằng chứng tương thích.

Key vẫn giữ namespace cố định để demo có thể nhận ra bản không phù hợp và cho người học xóa đúng nó. Chuyển cả version vào tên khóa cũng là một lựa chọn, nhưng khi đó cần thêm kế hoạch dọn khóa cũ có phạm vi rõ ràng; không quét xóa mọi thứ cùng origin.

### Hoàn tất hoặc hủy luồng

Một luồng thật có thể muốn xóa bản nháp sau khi kết quả đã được phía có thẩm quyền xác nhận. Thời điểm ấy khác với lúc người dùng bấm nút gửi và cũng khác với lúc promise frontend bắt đầu chờ.

Với luồng thuần local của bài, không có kết quả máy chủ để làm mốc. Vì vậy không bịa nhãn “đã đồng bộ” hay tự xóa sau một hành động giả. Nút xóa có chủ đích là đường duy nhất làm mất item.

Đối với dữ liệu nhạy cảm trong một ứng dụng khác, có thể phải chọn không hỗ trợ lưu trên thiết bị ngay từ đầu. Một bộ lọc field rõ ràng giúp loại thông tin, nhưng không biến storage thành két an toàn.

### Khi kho trở thành bất đồng bộ

Nếu tương lai dùng IndexedDB hoặc một nguồn khác, chỉ tăng revision chưa đủ. Cần giữ cả định danh yêu cầu tìm để kết quả của lần Tìm thứ nhất không thay preview của lần Tìm thứ hai. Khi dispose, thu hồi quyền nhận mọi kết quả; hủy thao tác nếu API hỗ trợ, nhưng vẫn kiểm tra quyền trước khi ghi UI.

Cách diễn giải vẫn giữ nguyên: kết quả cũ có thể hoàn tất, nhưng không còn quyền thay control mới. Không viết hàm `loadDraft` tự sửa DOM ở sâu trong adapter, vì lúc đó UI khó quyết định kết quả còn thuộc bước nào.

## 8. Kiểm thử theo hợp đồng, không chỉ theo một lần tải lại

Tách hai tầng bằng chứng. Fixture kiểm tra decoder, thời hạn và quyền áp dụng có thể chạy trong môi trường kiểm soát. Trình duyệt thật mới xác nhận chính sách storage của origin, tải lại, phục hồi control, focus và hành vi tab trong môi trường triển khai. Không dùng mock để kết luận phần nền tảng ấy đã hoạt động.

### Ma trận thử giao diện độc lập

| Ca | Dữ kiện bắt đầu | Thao tác | Kết quả cần đối chiếu |
| --- | --- | --- | --- |
| Chưa bật ghi | Tab mẫu, quyền ghi tắt | Đổi lựa chọn | Chỉ DOM/model bộ nhớ đổi; không ghi kho |
| Ghi có chủ ý | Bật quyền ghi, `topic=events` | Lưu | Đọc lại đúng bản bước topic hoặc thông báo chưa xác nhận |
| Chỉ xem trước | Bản lưu events, hiện tại forms | Tìm | Preview events, control vẫn forms |
| Phục hồi chủ động | Ứng viên còn hạn, chưa sửa tiếp | Thay lựa chọn | Chỉ bước hiện tại thành events |
| Bản xem trước cũ | Tìm xong rồi đổi lựa chọn | Thay lựa chọn nếu gọi lại handler trong fixture | Bị từ chối; không đè lựa chọn mới |
| Đổi bước | Có ứng viên topic | Sang pace | Ứng viên bị hủy, pace không bị chép topic |
| Đọc lỗi | Bật giả lập lỗi | Tìm | Không đổi lựa chọn, không tự xóa item |
| Ghi lỗi | Quyền ghi bật, giả lập lỗi bật | Lưu | Không báo đã lưu; lựa chọn còn |
| Xóa lỗi | Có bản lưu, giả lập lỗi bật | Xóa | Không báo chắc chắn đã xóa |
| Xóa đúng bước | Có draft cả hai bước | Xóa tại topic | Chỉ khóa topic mất, pace và DOM còn |
| Mặc định | Có bản lưu khác mặc định | Mặc định bước này | Control đổi, item không đổi |
| Gỡ | Có bản xem trước | Gỡ rồi gọi callback cũ trong fixture | Không đọc/ghi kho hoặc áp dụng thêm |

Các ca không dùng dữ liệu thật. Trước mỗi ca, khởi tạo fixture riêng hoặc thiết lập trạng thái của hai khóa riêng bằng thao tác trong phòng thử. Không cộng dồn revision giữa các ca độc lập.

### Fixture thuần cho decoder

Đoạn sau đặt trong cùng phạm vi với các hàm của script, hoặc đưa riêng các hàm thuần vào bộ kiểm thử của dự án. Các biến ở module scope không tự xuất hiện như thuộc tính `window` để gọi tùy tiện trong Console.

```js
const time = 1900000000000;
const record = {
  version: 1,
  step: "topic",
  savedAt: time,
  expiresAt: time + TTL_MS,
  data: { topic: "events" }
};
const raw = JSON.stringify(record);

console.assert(decodeRecord(raw, "topic", time).ok === true);
console.assert(decodeRecord(raw, "pace", time).ok === false);
console.assert(decodeRecord(raw, "topic", time + TTL_MS).kind === "expired");
console.assert(decodeRecord(null, "topic", time).kind === "missing");
console.assert(decodeRecord("not-json", "topic", time).ok === false);
console.assert(decodeStepData("pace", {
  pace: "steady", aids: ["quiz", "quiz"]
}) === null);
console.assert(decodeStepData("topic", {
  topic: "dom", extra: "not-allowed"
}) === null);
```

Đây là kiểm tra dữ liệu giả, không đọc hoặc ghi storage thật. Để thử hết hạn của UI mà không đợi 30 phút, fixture truyền `now` được kiểm soát vào `mountDraftWizard`. Không đổi đồng hồ máy của người dùng để phục vụ một phép thử.

### Kiểm tra chất lượng thông báo

Một phần nghiệm thu là ngôn ngữ giao diện:

- “Đã lưu” chỉ xuất hiện sau đường ghi và readback thành công.
- “Không có bản nháp” chỉ dùng khi `getItem` trả `null`, không dùng cho mọi lỗi.
- “Hết hạn” có nghĩa không được áp dụng, không ngầm hứa đã xóa.
- “Đã phục hồi” nói rõ bước hiện tại, không nói đã hoàn thành wizard.
- “Gỡ bộ điều khiển” không nói đã xóa bản nháp.
- “Chưa đọc hoặc ghi kho” được giữ đúng ở đường tải trang và đổi bước.

Nếu trạng thái thực và nhãn khác nhau, thêm try/catch chưa đủ sửa lỗi. Phải đổi hợp đồng hoặc đổi câu chữ.

## Lỗi thường gặp và cách sửa

Tám hàng này giữ đủ dấu hiệu, nguyên nhân và cách sửa của phần chẩn đoán, thay vì thêm một helper “đồng bộ mọi thứ”.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Tải lại thấy control có giá trị và kết luận ứng dụng đã đọc draft | Nền tảng có thể phục hồi control; ảnh cuối không chỉ rõ nguồn | Giữ mount không đọc kho, báo kết quả Tìm riêng; đếm lần provider được gọi trong fixture |
| Đổi bước hoặc render ghi cả dữ liệu chưa được phép | Gộp điều hướng, dựng UI và ghi kho vào cùng đường | Tách readStep, projection, storageTry và render; chỉ nút Lưu sau allowSave được gọi setItem |
| Xóa draft đồng thời đưa control về mặc định | Nhầm tuổi thọ item với lựa chọn đang sửa | Forget chỉ removeItem của KEYS[step]; Defaults chỉ writeStep/syncStep; thử riêng hai lệnh |
| Học liệu bị nhân đôi sau nhiều lần phục hồi | Nối mảng/checkbox thay vì đặt một snapshot hoàn chỉnh | Decoder loại trùng, chuẩn hóa thứ tự; writeStep gán lại cả notes.checked và quiz.checked |
| Bỏ quyền ghi nhưng vẫn tự lưu | Listener cũ, timer ngoài hợp đồng hoặc mount trùng còn quyền | Kiểm allowSave ngay trong handler; không thêm autosave; dispose gỡ đủ mười đăng ký |
| Tìm topic rồi pace hoặc lựa chọn mới bị chép đè | Ứng viên bị coi như lệnh thay trạng thái bất kỳ | Mã bước cố định, bỏ candidate khi đổi bước; so revision/chữ ký và syncStep lần nữa khi Áp dụng |
| Nút enabled nên áp dụng bản đã hết hạn | Trạng thái trình bày cũ không chứng minh dữ liệu còn hợp lệ | So lại raw và decodeRecord với now hiện tại trong handler; từ chối mà không tự xóa item |
| Xóa một bước làm mất draft khác hoặc dữ liệu cùng origin | clear hay quét kho vượt phạm vi được giao | removeItem(KEYS[step]), đọc lại đúng khóa đó; xác nhận item pace và current còn sau khi xóa topic |

## Bài thực hành

Các bài độc lập. Mỗi bài dùng bản demo gốc mới hoặc fixture riêng. Chỉ thay đúng phần được yêu cầu, không mang trạng thái kho và revision của bài trước sang bài sau.

### Bài 1. Chứng minh lưu, đặt mặc định và xóa là ba việc khác nhau

Dữ kiện: bước topic đã lưu `forms`, control hiện tại là `events`, bước pace đã lưu `focused` với `quiz`. Quyền ghi đang bật.

Thực hiện tại topic theo thứ tự: Mặc định, Tìm, Thay lựa chọn, Xóa.

Đầu ra cần ghi: giá trị topic sau từng lệnh; item topic còn hay mất; item pace có thay đổi không. Giải thích vì sao một lệnh không được âm thầm làm công việc của hai lệnh còn lại. Không gửi lại bản nháp sau khi phục hồi.

### Bài 2. Thử đúng ranh giới thời hạn

Dùng fixture thuần với `savedAt=T` và `expiresAt=T+TTL_MS`, dữ liệu pace hợp lệ. Đánh giá tại `T-1`, `T`, `T+TTL_MS-1` và `T+TTL_MS`.

Đầu ra phải phân biệt mốc thời gian không phù hợp với bản đã hết hạn. Bổ sung một ca version bằng `2` và một ca aids bị lặp. Không sửa decoder để tự “chữa” các ca không hợp lệ.

### Bài 3. Bản xem trước không còn quyền thay control

Dữ kiện: topic hiện tại `dom` ở revision 0; kho có bản hợp lệ `events`. Bấm Tìm, sau đó người học đổi sang `forms`. Trong một fixture khác, không phát event mà gán control sang `forms` bằng mã trước khi gọi áp dụng.

Cả hai fixture phải giữ `forms`. Nêu cơ chế nào nhận thay đổi đã có event và cơ chế nào bắt lại thay đổi bằng mã không phát event. Bổ sung ca item trong kho đã bị thay chuỗi sau lần Tìm; yêu cầu Tìm lại thay vì áp dụng bản cũ.

### Bài 4. Giả lập một lỗi không thể suy thành rollback

Tạo storage giả có `setItem` ghi thành công vào Map, nhưng lần `getItem` ngay sau đó ném lỗi. Truyền nó qua `storageProvider`, dùng lựa chọn topic hợp lệ và bật quyền ghi trong fixture.

Đầu ra cần có: control không đổi, không có thông báo xác nhận đã lưu, item trong Map có thể đã chứa chuỗi mới. So sánh với ca storage provider ném ngay trước khi trả vùng storage, khi đó chưa có `setItem` nào được gọi.

Viết lời thông báo phù hợp cho cả hai mà không nói quá mức chắc chắn. Không giải quyết bằng cách xóa toàn bộ Map hoặc thử lại vô hạn.

### Bài 5. Thêm một bước mà không mở rộng field lưu ngoài ý định

Thiết kế trên giấy một bước `display` chỉ có `density` nhận `comfortable` hoặc `compact`. Nêu khóa riêng, schema data, envelope version, mặc định và hai ranh giới cần kiểm tra.

Mô tả những vị trí cần mở rộng trong mapping và điều hướng, đồng thời giữ ba nguyên tắc: không đọc kho khi đổi bước, không lưu cờ cho phép ghi và không áp dụng dữ liệu của bước khác. Không dùng object tổng chứa tùy ý mọi control để “đỡ viết mapping”.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

### Bài 1. Ba tài nguyên và ý định riêng

| Sau lệnh | Topic trên control | Item topic | Item pace |
| --- | --- | --- | --- |
| Mặc định | dom | Vẫn forms | Vẫn focused với quiz |
| Tìm | dom | Vẫn forms; có ứng viên xem trước | Không đổi |
| Thay lựa chọn | forms | Vẫn đúng raw đã lưu | Không đổi |
| Xóa | forms | Không còn nếu remove/readback thành công | Không đổi |

Mặc định chỉ sửa control/bộ nhớ; Tìm chỉ tạo ứng viên; Áp dụng nhận ý định thay control; Xóa chỉ sửa item đang sở hữu. Không có Lưu trong chuỗi nên phục hồi không tạo thời hạn mới. Nếu kho từ chối Xóa thì hàng cuối phải là “chưa xác nhận”, không suy item đã mất.

### Bài 2. Khoảng chấp nhận đầu đóng, cuối mở

Giả sử T và các mốc có liên quan đều là số nguyên an toàn không âm, trừ ca T-1 được xét riêng:

| now | Kết quả | Vì sao |
| --- | --- | --- |
| T-1 | invalid | savedAt ở tương lai; nếu T=0 thì now âm cũng invalid |
| T | ok | Bắt đầu khoảng sử dụng, chưa hết hạn |
| T+TTL_MS-1 | ok | Vẫn nhỏ hơn expiresAt |
| T+TTL_MS | expired | Điều kiện hết hạn dùng now >= expiresAt |

Version=2 bị invalid; aids=[quiz, quiz] làm decodeStepData trả null nên invalid. Không tự bỏ trùng để nhận dữ liệu sai. Thứ tự [quiz, notes] lại hợp lệ và được chuẩn hóa thành [notes, quiz] vì hai mã khác nhau, không có phần tử lạ. Mỗi ca dùng record mới để không ảnh hưởng dữ kiện ca sau.

### Bài 3. Hai đường nhận biết thay đổi

Ở fixture input/change, onControlChange gọi syncStep: chữ ký đổi, revision tăng, candidate của topic bị bỏ. Ở fixture gán property không phát event, applyCurrent tự gọi syncStep trước khi lấy selected, vẫn phát hiện forms khác chữ ký dom đã chụp và thu hồi candidate. Cả hai giữ forms, không gọi writeStep để áp dụng events.

Nếu raw trong kho đổi sau Tìm mà control không đổi, revision chưa đủ. getItem trong applyCurrent thấy chuỗi khác selected.raw thì bỏ ứng viên, yêu cầu Tìm lại và giữ control. Raw giống nhau vẫn phải decode lại bằng now hiện tại. Các phép so sánh này không tạo giao dịch atomic với nhiều tác giả ghi.

### Bài 4. Không xác nhận khác với hoàn tác

Storage giả ghi vào Map rồi lỗi lúc đọc lại cần thông báo: “Không xác nhận được bản lưu; lựa chọn trên màn hình còn nguyên; kho có thể đã thay đổi.” Đối chiếu value, thông báo và Map riêng; chỉ thấy lỗi không chứng minh Map không đổi. Không xóa lại để giả rollback: xóa là ý định mới và cũng có thể lỗi.

Ở fixture provider ném ngay khi được gọi, số lần setItem bằng 0. Có thể mô tả riêng phép thử là “không truy cập được vùng lưu, chưa thực hiện ghi”. Tuy nhiên adapter của demo chỉ trả ok:false, không xuất giai đoạn lỗi, nên UI chung cố ý dùng câu “không xác nhận được” cho cả hai. Muốn câu cụ thể phải thêm kết quả có bằng chứng về giai đoạn, không suy từ cùng Boolean. Hai fixture dùng Map riêng, không retry vô hạn.

### Bài 5. Mở rộng bằng projection cụ thể

Một thiết kế hợp lệ dùng khóa bp:forms011:demo1:display, mặc định density=comfortable và data đúng một field density nhận comfortable/compact. Envelope vẫn có version, step, savedAt, expiresAt, data; step=display, thời hạn theo chính sách đã công bố. Nếu đây là mở rộng version=1, decoder display phải được thêm rõ; không đọc version chưa hỗ trợ như một kiểu “gần đúng”.

Cập nhật STEP_IDS, KEYS, DOM/fieldset/nhãn điều hướng; enum density; decodeStepData; readStep/writeStep/defaults; signatures/revisions ban đầu; định tuyến control trong onControlChange; render hiển thị bước mới. Giữ một storageTry và quy tắc Tìm/Áp dụng chung, không thêm đọc kho vào render/moveStep. Kiểm cleanup khi thêm listener; nếu vẫn ủy quyền qua root thì thêm control không tự tăng số đăng ký.

Hai biên tối thiểu: record display chứa data.topic bị từ chối mà không sửa display; ứng viên display tìm trước lần đổi density mới không được áp dụng. Thêm ca version lạ/hết hạn để kiểm envelope. AllowSave và cờ lỗi không nằm trong data; áp dụng display không sửa topic/pace hoặc chuyển bước.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao namespace theo đường dẫn trong tên khóa không tạo ranh giới bảo mật giữa hai trang cùng origin?
2. Đổi sessionStorage thành localStorage có giữ nguyên chính sách khôi phục không? Nêu hai điều phải xét lại.
3. JSON.parse thành công đã đủ gán data vào control chưa? Vì sao dựng object data mới thay vì trả nguyên object đọc được?
4. Nút preview trông còn dùng được, vì sao handler vẫn phải so raw và kiểm now? Các kiểm tra này có khóa nhiều bên ghi không?
5. Bỏ cho phép lưu, đặt mặc định, gỡ bộ điều khiển và xóa draft khác nhau ở tài nguyên nào?
6. Vì sao storage event không phải ACK cho chính trang vừa ghi? Readback thành công có chứng minh draft được sao lưu máy chủ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tên khóa chỉ chọn item trong phạm vi storage của nền tảng; namespace không đổi phạm vi origin. Cần tối thiểu hóa dữ liệu và không dùng tên khóa làm cơ chế cấp quyền hay giữ thông tin nhạy cảm.
2. Tuổi thọ dài hơn phiên và quan hệ chia sẻ cửa sổ/tab phải được xét lại, cùng xử lý xung đột và dọn dữ liệu. TTL ứng dụng và quyền áp dụng vẫn phải kiểm; localStorage không tự thực hiện chúng.
3. Chưa đủ: JSON có thể là null, mảng hoặc object sai version/step/enum/time. Projection chỉ giữ field hợp lệ và chuẩn hóa aids; parse không cung cấp schema hay quyền áp dụng.
4. Item có thể đổi hoặc vừa hết hạn sau khi render. So raw và decode ở thời điểm dùng chặn ứng viên không còn khớp, nhưng không tạo khóa hoặc giao dịch atomic giữa nhiều tác giả. Demo cố ý chỉ có một bên ghi.
5. Bỏ cho phép chặn lần Lưu sau; Mặc định sửa control/bộ nhớ; Dispose kết thúc listener/quyền callback; Xóa sửa item đúng bước. Không lệnh nào tự thay ba lệnh còn lại, nên thông báo phải phản ánh đúng phạm vi.
6. Storage event báo thay đổi từ tài liệu khác chia sẻ vùng thích hợp, không gửi về cửa sổ vừa ghi. Readback chỉ xác nhận chuỗi tại thời điểm đọc; không chứng minh có đồng bộ, sao lưu hay tiếp nhận nghiệp vụ ở hệ thống khác.

</details>

## Checklist trước khi xuất bản

- [ ] Mount, render và đổi bước không gọi provider, getItem, setItem hoặc removeItem.
- [ ] AllowSave không tự được phục hồi từ draft; handler Lưu kiểm quyền ngay khi chạy.
- [ ] Projection chỉ giữ enum topic/pace/aids, không thu DOM, focus, cờ UI hoặc field lạ.
- [ ] Decoder phân biệt missing/invalid/expired; thử version sai, bước sai, mã lạ và aids lặp.
- [ ] Kiểm mốc nguyên an toàn; now=expiresAt từ chối áp dụng, không ngầm xóa item.
- [ ] Tìm chỉ dựng preview; Áp dụng không tự chuyển bước, lưu lại hay gia hạn.
- [ ] Sửa mới sau Tìm, kể cả gán property không phát event, thu hồi ứng viên cũ.
- [ ] Raw đổi sau Tìm hoặc đọc lại lỗi giữ control và yêu cầu tìm lại.
- [ ] Lỗi getter, ghi hoặc readback giữ lựa chọn; thông báo không khẳng định rollback chưa được chứng minh.
- [ ] Xóa chỉ chạm KEYS của bước đang mở; item bước khác và current còn nguyên.
- [ ] Dispose lặp an toàn, gỡ đủ mười listener; callback cũ không được đọc/ghi kho hoặc thay UI.
- [ ] Thử thật riêng trên origin phát triển cho tải lại, phiên tab, focus và storage refusal; không coi fixture là bằng chứng cho các hành vi nền tảng này.

## Kết luận

Chất lượng của bản nháp không nằm ở số lần gọi `setItem`. Nó nằm ở việc chọn đúng dữ liệu, nói đúng mức bền vững và chỉ cho một bản lưu quyền thay đúng phần giao diện khi người dùng còn muốn dùng nó.

Mô hình của bài có các ranh giới cố ý: lựa chọn hiện tại ở bộ nhớ, draft có schema/thời hạn theo bước, xem trước chưa có quyền thay control, áp dụng cần kiểm tra lại và xóa chỉ đụng khóa được sở hữu. Khi ứng dụng lớn lên, giữ những ranh giới đó rõ trước khi thêm tự lưu, kho bất đồng bộ hay nhiều thiết bị.

## Tài liệu tham khảo

- [WHATWG HTML: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): mô hình Storage, getter có thể lỗi và phạm vi tổ chức dữ liệu; phần an toàn dùng để hiểu giới hạn, không thực hiện các ví dụ tấn công.
- [MDN: sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage): phiên tab, origin, tải lại và trường hợp bản sao ban đầu từ opener.
- [MDN: localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): so sánh phạm vi và thời gian tồn tại khi cân nhắc thay lựa chọn lưu.
- [MDN: Using the Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API/Using_the_Web_Storage_API): phân biệt API có mặt với API dùng được trong phiên hiện tại.
- [MDN: Storage.setItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/setItem): chuỗi lưu, cập nhật item và lỗi hạn mức.
- [MDN: Storage.getItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/getItem): phân biệt chuỗi trả về với khóa không tồn tại.
- [MDN: Storage.removeItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/removeItem): xóa đúng một khóa thay vì thao tác toàn kho.
- [MDN: JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse): kết quả có nhiều kiểu và lỗi cú pháp; schema của bài là lớp kiểm tra riêng.
- [MDN: HTMLSelectElement.value](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSelectElement/value) và [HTMLInputElement.checked](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checked): đọc/ghi lựa chọn hiện tại theo loại control.
- [MDN: HTMLFormElement.reset](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset): mốc mặc định control khác với bản nháp của ứng dụng.
- [MDN: storage event](https://developer.mozilla.org/en-US/docs/Web/API/Window/storage_event): thông báo tới tài liệu khác dùng chung vùng storage, không phải ACK cho cửa sổ vừa ghi.
- [MDN: addEventListener — signal](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener) và [AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): vòng đời listener và giới hạn của việc thu hồi quyền xử lý.
- [MDN: Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API): thao tác đồng bộ và lựa chọn phạm vi dữ liệu nhỏ.
