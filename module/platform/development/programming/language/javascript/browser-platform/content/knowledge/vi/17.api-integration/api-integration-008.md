# Phân biệt yêu cầu có thể thử lại và tác vụ cần khóa chống trùng

> **Trọng tâm bài học:** Phân biệt việc điều phối một lượt gửi ở giao diện với việc giữ nguyên ý định qua nhiều lượt khi kết quả chưa rõ. **Nguyên tắc cốt lõi:** Chỉ thử lại khi hợp đồng cho phép, giữ khóa cùng snapshot và không biến hết ngân sách hay mất phản hồi thành bằng chứng rằng thao tác chưa được áp dụng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân loại một lần thử lại theo ý nghĩa nghiệp vụ, không chỉ theo phương thức HTTP hoặc một ngoại lệ.
- Tách khóa giao diện, nhận diện ý định và bảo đảm phía xử lý.
- Biểu diễn trạng thái “chưa xác định” mà không thông báo sai rằng thao tác chưa được thực hiện.
- Giữ nguyên khóa và bản chụp dữ liệu khi gửi lại cùng ý định.
- Kiểm tra rằng hai lần nhận cùng lệnh chỉ tạo một bản nháp trong mô hình có hợp đồng chống trùng.
- Nêu đúng giới hạn của bảo đảm khi bản ghi chống trùng hết hạn, bị mất hoặc không được ghi nguyên tử.

Một nút “Lưu bản nháp” bị bấm hai lần và một lần lưu bị mất phản hồi trông có vẻ giống nhau: giao diện không biết nên tiếp tục thế nào. Nhưng hai vấn đề cần hai lớp giải pháp khác nhau. Khóa nút giúp điều phối thao tác trong một giao diện; hợp đồng chống thực hiện trùng giúp xử lý lại cùng một ý định khi kết quả trước đó chưa rõ.

Bài học dùng một sổ bản nháp hư cấu nằm hoàn toàn trong bộ nhớ của trang. Không có máy chủ, tài khoản, cookie, lưu trữ bền vững hay lời gọi mạng. `Request` và `Response` chỉ làm hình dạng thông điệp; một hàm mô phỏng nhận chúng để làm rõ ranh giới trách nhiệm. Không đổi địa chỉ nhãn trong mã thành dịch vụ thật.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết Promise, `async`/`await`, sự kiện `submit` và cách đọc JSON từ `Response`. Bài không triển khai backoff; chính sách thử lại đọc chỉ có tối đa hai lượt để tập trung vào câu hỏi **có được lặp thao tác hay không**.

## 2. Ba câu hỏi độc lập

Trước khi thêm vòng lặp retry, hãy viết ra:

1. **Tác động mong muốn là gì?** Đọc danh sách, thay nội dung một tài nguyên, hay tạo thêm một bản nháp?
2. **Bằng chứng hiện có là gì?** Có phản hồi hợp lệ xác nhận, phản hồi từ chối theo hợp đồng, hay chỉ biết rằng client không nhận đủ kết quả?
3. **Lớp nào ngăn trùng?** Một biến `busy`, một khóa ổn định theo ý định, hay bộ xử lý có cơ chế ghi nhận kết quả một cách nguyên tử?

Ví dụ: “Chờ quá lâu” trả lời câu hỏi về quan sát của client. Nó chưa trả lời câu hỏi bản nháp đã được tạo hay chưa. Việc đặt thêm một khóa ở header cũng chưa tạo ra bảo đảm nếu bên nhận không hiểu và không thực thi hợp đồng đó.

### 2.1. Thuật ngữ nên dùng nhất quán

| Từ | Nghĩa trong bài | Không đồng nghĩa với |
| --- | --- | --- |
| Ý định | Một lần người dùng muốn tạo một bản nháp cụ thể | Một cú click hoặc một lần mở kết nối |
| Lượt thử | Một lần chuyển thông điệp của ý định tới adapter | Một ý định mới |
| Khóa giao diện | Quy tắc không cho hai lượt do cùng controller khởi động đồng thời | Khóa phân tán trên máy chủ |
| Khóa ý định | Mã ổn định dùng lại qua các lượt của cùng ý định | Mật khẩu, quyền truy cập hoặc bằng chứng thành công |
| Chống thực hiện trùng | Bên xử lý nhận ra cùng khóa và dữ liệu để trả lại kết quả thay vì tạo thêm | “Chính xác một lần” trong mọi điều kiện |
| Kết quả chưa xác định | Client chưa đủ bằng chứng để chốt đã áp dụng hay chưa | Chắc chắn thất bại, chắc chắn chưa áp dụng |

Nếu hai bản nháp có cùng tiêu đề nhưng được tạo bởi hai ý định riêng, đó có thể là dữ liệu hợp lệ. Không nên tự gộp chúng chỉ vì nội dung giống nhau.

## 3. Ý nghĩa HTTP là điểm bắt đầu, không phải toàn bộ chính sách

Theo RFC 9110, tính idempotent nói về hiệu ứng mong muốn khi lặp yêu cầu giống nhau. Các phương thức an toàn, PUT và DELETE được định nghĩa có tính đó; POST không có bảo đảm tương đương chỉ từ tên phương thức. Client không nên tự lặp phương thức không idempotent khi chưa biết ngữ nghĩa thực sự cho phép hoặc chưa biết yêu cầu đầu chưa được áp dụng. [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

Đừng kéo dài kết luận trên thành “GET luôn thành công”, “PUT luôn nên thử lại” hoặc “POST tuyệt đối không bao giờ gửi lại”. Chính sách ứng dụng còn cần ngân sách, hợp đồng dữ liệu, điều kiện phiên bản và bằng chứng của lần trước.

Trong sổ mô phỏng:

- `GET /drafts` chỉ đọc danh sách nên một thất bại vận chuyển tổng hợp được phép thử thêm đúng một lượt.
- `POST /drafts` có ý nghĩa thêm một hàng. Không có hợp đồng chống trùng thì lặp lại có thể thêm hàng thứ hai.
- Cùng POST được gửi lại **theo hợp đồng riêng của sổ** với cùng khóa và cùng dữ liệu có thể nhận lại ID cũ.
- POST mang khóa mới là một ý định mới; bên xử lý được phép tạo thêm hàng.

Đây là bốn quyết định của bài, không phải thuật toán retry mặc định của `fetch`.

### 3.1. Kết quả giống nhau không yêu cầu phản hồi giống từng byte

Lượt đầu có thể trả 201 và lượt phát lại trả 200 kèm `replayed: true`. Bản nháp được xác nhận vẫn có cùng ID. Đây là hợp đồng cụ thể của demo, không phải quy tắc phổ quát cho mọi API.

Tương tự, “lặp xóa cùng tài nguyên có cùng hiệu ứng mong muốn” không buộc mọi lượt phải có cùng mã phản hồi. Khi đánh giá chính sách, hãy đối chiếu hiệu ứng và hợp đồng thao tác, không chỉ so sánh hai chuỗi JSON.

### Sơ đồ quyết định: lượt thử không tạo ý định mới

Sơ đồ tóm tắt hợp đồng đóng của demo. Nhánh `unknown` giữ dữ liệu cũ để đối chiếu, không phải một lệnh tự gửi thêm.

```mermaid
flowchart TD
  A["Nhận ý định thao tác"] --> B{"Controller đang bận?"}
  B -->|Có| C["Từ chối khởi động lượt chồng"]
  B -->|Không| D{"Đọc hay ghi?"}
  D -->|Đọc| E["GET chỉ đọc, tối đa hai lượt"]
  E --> F{"Có phản hồi đúng hợp đồng?"}
  F -->|Có| G["Hiện danh sách, không xác nhận ý định ghi"]
  F -->|Không| H["Báo lỗi đọc, giữ ý định hiện tại"]
  D -->|Ghi| I{"Ý định mới hay gửi lại?"}
  I -->|Mới hợp lệ| J["Chụp tiêu đề và khóa mới một lần"]
  I -->|Gửi lại| K{"Unknown và còn ngân sách?"}
  K -->|Không| L["Dừng, không xóa bằng chứng"]
  K -->|Có| M["Lấy lại cùng command đã đóng băng"]
  J --> N["Khóa trước await, gửi đúng một lượt"]
  M --> N
  N --> O{"Nhận bằng chứng gì?"}
  O -->|Phản hồi hợp lệ| P["Confirmed: giữ ID được xác nhận"]
  O -->|TITLE_CLOSED đúng hợp đồng| Q["Rejected: cho kết thúc ý định"]
  O -->|Thiếu hoặc không hiểu| R["Unknown: giữ khóa, snapshot và số lượt"]
  P --> S["Nhả khóa giao diện trong finally"]
  Q --> S
  R --> S
  S --> T["Chờ thao tác có chủ ý tiếp theo"]
```

Ở nhánh ghi mới, controller còn chặn khi ý định trước chưa được kết thúc; sơ đồ không thay các điều kiện đầu vào chi tiết trong mã. Tạo khóa mới chỉ được phép cho ý định mới, không phải để thoát nhánh chưa xác định.

## 4. Vì sao khóa nút là cần nhưng chưa đủ?

Khóa trước `await` chặn hai lời gọi xuất phát từ cùng controller trong lúc đang chờ:

```js
let busy = false;

async function handleSave() {
  if (busy) return;
  busy = true;
  try {
    await saveOneIntent();
  } finally {
    busy = false;
  }
}
```

Đoạn này mô tả vị trí khóa, chưa phải chương trình chạy độc lập; `saveOneIntent` cần được cung cấp bởi ứng dụng.

Khóa không giải quyết:

- Người dùng mở tab khác.
- Trang được nạp lại và mất biến `busy`.
- Bên xử lý đã lưu nhưng phản hồi không tới client.
- Một tác vụ nền gửi lại sau khi controller cũ kết thúc.
- Hai tiến trình dịch vụ cùng kiểm tra “chưa thấy khóa” trước khi ghi.

Vì vậy, `disabled` là tín hiệu giao diện, còn kiểm tra `busy` là chốt trong controller. Chỉ dùng CSS làm nút trông mờ không thay hai việc đó. Xử lý ý định gửi ở `submit` của form giúp gom đường đi từ nút và hành vi gửi biểu mẫu; vẫn cần thử bàn phím thực tế. [WHATWG HTML: Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission).

## 5. Hợp đồng chống trùng của sổ bản nháp

### 5.1. Điều được bảo đảm trong mô hình

Sổ dùng:

- Một kho bản nháp trong bộ nhớ, tối đa tám hàng.
- Một bảng kết quả theo khóa, cùng vòng đời với kho.
- Ba tiêu đề mẫu cố định.
- Khóa `intent-1` đến `intent-8`, chỉ duy nhất trong một phiên trang và một kho.
- Kiểm tra trùng và tạo hàng trong một đoạn mã đồng bộ không có `await` ở giữa.

Quy tắc nhận lệnh:

| Đầu vào | Xử lý của kho | Kết quả mô phỏng |
| --- | --- | --- |
| Khóa chưa thấy, dữ liệu hợp lệ, còn chỗ | Tạo hàng và ghi kết quả dưới khóa đó | 201, ID mới |
| Khóa đã thấy, cùng tiêu đề | Không tạo thêm; trả cùng ID | 200, `replayed: true` |
| Khóa đã thấy, tiêu đề khác | Không ghi gì | 409, `KEY_REUSED` |
| Khóa hợp lệ chưa thấy nhưng tình huống từ chối ý định mới đang bật | Không tạo hàng | 422, `TITLE_CLOSED` |
| Dữ liệu không thuộc hợp đồng | Không ghi gì | 400, `INPUT` |
| Kho đủ tám hàng | Không ghi gì | 409, `CAPACITY` |

Tra kết quả của khóa đã hoàn tất phải đứng trước chính sách từ chối ý định mới. Nếu lượt đầu đã lưu rồi mất phản hồi, chuyển sang mode từ chối vẫn phải trả kết quả cũ cho cùng khóa; không được báo “chưa tạo” trái với tác động đã tồn tại.

Bảng này là thiết kế ứng dụng. Khóa gửi qua `X-Intent-Key` chỉ là header riêng của phòng thực hành, **không phải một triển khai tuân thủ header `Idempotency-Key`**.

Có công việc chuẩn hóa `Idempotency-Key` ở IETF. Tại lần đối chiếu ngày 17-12-2026, tài liệu `draft-ietf-httpapi-idempotency-key-header-09` ngày 21-11-2026 vẫn là Internet-Draft, chưa phải RFC. Nó bàn về vòng đời khóa, dữ liệu nhận diện và xử lý gửi lại; phải đọc như công việc đang phát triển. [IETF Datatracker](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/).

### 5.2. Vì sao dữ liệu cũng phải ổn định?

Giả sử `intent-1` ban đầu có tiêu đề “Ghi chú DOM”. Nếu người dùng đổi ô chọn sang “Ghi chú sự kiện”, nút gửi lại vẫn phải dùng bản chụp “Ghi chú DOM”. Nếu muốn tạo bản nháp khác, cần giải quyết ý định cũ rồi khởi tạo ý định mới.

Hàm `makeCommand` trong demo đóng băng một object nhỏ chỉ chứa chuỗi. Không có object lồng nhiều tầng, mảng hay `Headers` bên trong; vì vậy mức đóng băng này phù hợp với cấu trúc được chọn. Không suy ra `Object.freeze` tự làm bất biến mọi đồ thị dữ liệu.

### 5.3. Vì sao không gọi đây là “exactly once”?

Trong trang mẫu, bảng khóa và kho cùng biến mất khi tải lại. Không có nhiều máy chủ, giao dịch cơ sở dữ liệu, quyền truy cập hay tác động bên ngoài. Một hệ thống thật phải chốt:

- Phạm vi khóa theo người dùng và loại thao tác.
- Thời gian giữ kết quả, cách tra cứu và chính sách sau hết hạn.
- Cách gắn dữ liệu nhận diện vào khóa.
- Cách ghi tác động và kết quả chống trùng một cách nguyên tử, kể cả khi tiến trình dừng.
- Cách xử lý lệnh trùng còn đang thực hiện.
- Cách công bố giới hạn với tác động nằm ngoài giao dịch.

Không thể thay các quyết định ấy bằng một `Map` trong frontend. Chúng được liệt kê để hiểu **giới hạn**, không phải để biến bài này thành hướng dẫn triển khai dịch vụ phân tán.

## 6. Ví dụ hoàn chỉnh: sổ bản nháp ngoại tuyến

Lưu nguyên khối dưới đây thành một tệp HTML của riêng bạn rồi mở bằng trình duyệt có `Request`, `Response` và `async`/`await`. Trang không dùng thư viện ngoài, không gọi `fetch`, không mở URL nhãn và không lưu dữ liệu sau khi đóng hoặc tải lại.

**Dữ kiện cố định:**

- URL nhãn: `https://drafts.example.test/drafts`.
- GET trả danh sách; chế độ “Đọc lỗi lượt đầu” lỗi một lần trong mỗi lần bấm Đọc.
- Bốn chế độ ghi: bình thường, mất phản hồi sau lưu, gián đoạn trước xử lý, từ chối ý định mới.
- Tối đa bốn lượt ghi thủ công cho cùng ý định. Không có tự lặp ghi.
- Tối đa tám ý định mới trong một phiên trang.

**Hành trình đầu-cuối để nghiệm thu:** bắt đầu từ kho mới, giữ tiêu đề “Ghi chú DOM”, chọn “Mất phản hồi sau lưu”, bấm Tạo. Trang báo `unknown`, giữ `intent-1`/tiêu đề cũ và `attempts: 1`; Chuẩn bị ý định mới bị chặn. Chọn “Bình thường”, bấm Gửi lại cùng ý định: trang xác nhận `d1`, `replayed: true`, `attempts: 2`. Đọc danh sách để thấy đúng một hàng `d1: Ghi chú DOM`, không phải hai. Nhánh biên đối chiếu là `before`: client cũng thấy `unknown` nhưng lần gửi lại tạo `d1` lần đầu với `replayed: false`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="connect-src 'none'; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
  <title>Ý định và lượt thử — bản nháp ngoại tuyến</title>
  <style>
    body { max-width: 55rem; margin: 2rem auto; padding: 0 1rem; font: 1rem/1.6 system-ui; }
    label { display: block; margin-top: .8rem; }
    select, button { font: inherit; padding: .4rem; margin: .2rem; max-width: 100%; }
    button:focus-visible, select:focus-visible { outline: 3px solid #175cc4; outline-offset: 3px; }
    button:disabled { opacity: .6; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f4f7; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Ý định không phải lượt thử</h1>
  <p>Chỉ dùng dữ liệu trong bộ nhớ. Không nhập thông tin cá nhân; không có thao tác trên dịch vụ thật.</p>

  <form id="writeForm">
    <label for="title">Tiêu đề cho ý định mới</label>
    <select id="title">
      <option>Ghi chú DOM</option>
      <option>Ghi chú sự kiện</option>
      <option>Ghi chú biểu mẫu</option>
    </select>
    <label for="writeMode">Tình huống mô phỏng của lượt ghi</label>
    <select id="writeMode">
      <option value="ok">Bình thường</option>
      <option value="lost">Mất phản hồi sau lưu</option>
      <option value="before">Gián đoạn trước xử lý</option>
      <option value="reject">Từ chối ý định mới</option>
    </select>
    <p>
      <button id="save" type="submit">Tạo một ý định</button>
      <button id="retry" type="button" disabled>Gửi lại cùng ý định</button>
      <button id="next" type="button" disabled>Chuẩn bị ý định mới</button>
    </p>
  </form>

  <label for="readMode">Tình huống đọc</label>
  <select id="readMode">
    <option value="read-ok">Đọc bình thường</option>
    <option value="read-flaky">Đọc lỗi lượt đầu</option>
  </select>
  <button id="read" type="button">Đọc danh sách</button>
  <p id="status" role="status" aria-live="polite">Sẵn sàng.</p>
  <h2>Ý định hiện tại và bằng chứng client</h2>
  <pre id="commandView">Chưa có ý định.</pre>
  <h2>Danh sách ở lần đọc gần nhất</h2>
  <p>Danh sách không tự xác nhận một ý định chỉ dựa vào tiêu đề giống nhau.</p>
  <ul id="rows"></ul>
  <pre id="readReport">Chưa đọc.</pre>

<script>
(() => {
  "use strict";

  const BASE = "https://drafts.example.test/drafts";
  const TITLES = Object.freeze([
    "Ghi chú DOM", "Ghi chú sự kiện", "Ghi chú biểu mẫu"
  ]);
  const MAX_INTENTS = 8;
  const MAX_WRITE_ATTEMPTS = 4;

  function isRecord(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function validTitle(value) {
    return typeof value === "string" && TITLES.includes(value);
  }

  function json(body, status) {
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" }
    });
  }

  function makeCommand(sequence, title) {
    if (!Number.isInteger(sequence) || sequence < 1 ||
        sequence > MAX_INTENTS || !validTitle(title)) {
      throw new TypeError("Đầu vào ý định ngoài hợp đồng.");
    }
    return Object.freeze({
      key: "intent-" + sequence,
      payload: Object.freeze({ title })
    });
  }

  function makeStore() {
    const rows = [];
    const results = new Map();

    function copyRow(row) {
      return { id: row.id, title: row.title };
    }

    return Object.freeze({
      list() {
        return rows.map(copyRow);
      },
      save(key, payload, rejectNew = false) {
        if (!/^intent-[1-8]$/.test(key) || !isRecord(payload) ||
            Object.keys(payload).length !== 1 ||
            !Object.hasOwn(payload, "title") || !validTitle(payload.title)) {
          return { status: 400, body: { code: "INPUT" } };
        }

        const signature = JSON.stringify({ title: payload.title });
        const old = results.get(key);
        if (old) {
          if (old.signature !== signature) {
            return { status: 409, body: { code: "KEY_REUSED" } };
          }
          return {
            status: 200,
            body: { item: copyRow(old.item), replayed: true }
          };
        }

        if (rejectNew) {
          return { status: 422, body: { code: "TITLE_CLOSED" } };
        }
        if (rows.length >= MAX_INTENTS) {
          return { status: 409, body: { code: "CAPACITY" } };
        }

        // Không có await giữa kiểm tra và hai phép ghi của mô hình một luồng.
        const item = Object.freeze({
          id: "d" + (rows.length + 1),
          title: payload.title
        });
        rows.push(item);
        results.set(key, { signature, item });
        return {
          status: 201,
          body: { item: copyRow(item), replayed: false }
        };
      }
    });
  }

  function makeTransport(store) {
    let failedRead = false;
    let calls = 0;

    async function send(request, mode) {
      calls += 1;
      if (!(request instanceof Request) || request.url !== BASE ||
          request.credentials !== "omit") {
        throw new TypeError("Thông điệp ngoài phòng thực hành.");
      }

      // Một điểm nhường Promise, không phải độ trễ mạng.
      await Promise.resolve();

      if (request.method === "GET") {
        if (!["read-ok", "read-flaky"].includes(mode)) {
          throw new TypeError("Tình huống đọc không hợp lệ.");
        }
        if (mode === "read-flaky" && !failedRead) {
          failedRead = true;
          throw new TypeError("Gián đoạn tổng hợp.");
        }
        return json({ items: store.list() }, 200);
      }

      if (request.method !== "POST" ||
          !["ok", "lost", "before", "reject"].includes(mode)) {
        throw new TypeError("Tình huống ghi không hợp lệ.");
      }
      if (mode === "before") {
        throw new TypeError("Gián đoạn tổng hợp.");
      }
      let payload;
      try {
        payload = await request.json();
      } catch {
        return json({ code: "INPUT" }, 400);
      }

      // Tra khóa đã hoàn tất trước khi xét từ chối một ý định mới.
      const result = store.save(
        request.headers.get("X-Intent-Key"), payload, mode === "reject"
      );
      if (mode === "lost") {
        // Kho có thể đã áp dụng; consumer chỉ quan sát rejection.
        throw new TypeError("Gián đoạn tổng hợp.");
      }
      return json(result.body, result.status);
    }

    return Object.freeze({
      send,
      getCalls() { return calls; }
    });
  }

  function makeReadRequest() {
    return new Request(BASE, {
      method: "GET",
      credentials: "omit",
      headers: { Accept: "application/json" }
    });
  }

  function makeWriteRequest(command) {
    return new Request(BASE, {
      method: "POST",
      credentials: "omit",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "X-Intent-Key": command.key
      },
      body: JSON.stringify(command.payload)
    });
  }

  function validRow(row) {
    return isRecord(row) && /^d[1-8]$/.test(row.id) &&
      validTitle(row.title);
  }

  async function readDrafts(transport, mode) {
    // Chính sách nhỏ: chỉ retry rejection ở ranh giới gửi GET, tối đa hai lượt.
    for (let attempt = 1; attempt <= 2; attempt += 1) {
      let response;
      try {
        response = await transport.send(makeReadRequest(), mode);
      } catch {
        if (attempt === 1) continue;
        return { kind: "error", attempts: attempt, reason: "transport" };
      }

      try {
        if (response.status !== 200 ||
            response.headers.get("Content-Type") !== "application/json") {
          return { kind: "error", attempts: attempt, reason: "http-or-type" };
        }
        const body = await response.json();
        if (!isRecord(body) || !Array.isArray(body.items) ||
            body.items.length > MAX_INTENTS || !body.items.every(validRow) ||
            new Set(body.items.map(row => row.id)).size !== body.items.length) {
          return { kind: "error", attempts: attempt, reason: "schema" };
        }
        return { kind: "success", attempts: attempt, items: body.items };
      } catch {
        return { kind: "error", attempts: attempt, reason: "body-or-json" };
      }
    }
    throw new Error("Nhánh không tới được.");
  }

  async function writeOnce(transport, command, mode) {
    try {
      // Tạo Request mới từ snapshot; không tái dùng body đã đọc.
      const response = await transport.send(makeWriteRequest(command), mode);
      if (response.headers.get("Content-Type") !== "application/json") {
        return { kind: "unknown" };
      }
      const body = await response.json();

      if ((response.status === 200 || response.status === 201) &&
          isRecord(body) && validRow(body.item) &&
          body.item.title === command.payload.title &&
          typeof body.replayed === "boolean" &&
          body.replayed === (response.status === 200)) {
        return {
          kind: "confirmed",
          item: { id: body.item.id, title: body.item.title },
          replayed: body.replayed
        };
      }
      if (response.status === 422 &&
          isRecord(body) && body.code === "TITLE_CLOSED") {
        return { kind: "rejected", code: "TITLE_CLOSED" };
      }
      return { kind: "unknown" };
    } catch {
      return { kind: "unknown" };
    }
  }

  function mount(doc) {
    const ids = [
      "writeForm", "title", "writeMode", "save", "retry", "next",
      "readMode", "read", "status", "commandView", "rows", "readReport"
    ];
    const ui = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
    if (Object.values(ui).some(node => !node)) {
      throw new Error("Thiếu điều khiển của demo.");
    }

    const store = makeStore();
    let busy = false;
    let sequence = 0;
    let current = null;

    function render(message) {
      const unresolved = current !== null && current.outcome.kind === "unknown";
      ui.title.disabled = busy || current !== null;
      ui.writeMode.disabled = busy;
      ui.save.disabled = busy || current !== null || sequence >= MAX_INTENTS;
      ui.retry.disabled = busy || !unresolved ||
        current.attempts >= MAX_WRITE_ATTEMPTS;
      ui.next.disabled = busy || current === null || unresolved;
      ui.read.disabled = busy;
      ui.readMode.disabled = busy;
      ui.commandView.textContent = current
        ? JSON.stringify({
            key: current.command.key,
            title: current.command.payload.title,
            attempts: current.attempts,
            outcome: current.outcome
          }, null, 2)
        : "Chưa có ý định. Số ý định đã tạo: " + sequence;
      if (message) ui.status.textContent = message;
    }

    async function runWrite(isRetry) {
      if (busy) return false;
      const mode = ui.writeMode.value;
      if (!["ok", "lost", "before", "reject"].includes(mode)) {
        render("Tình huống không hợp lệ; không gửi.");
        return false;
      }
      if (isRetry) {
        if (!current || current.outcome.kind !== "unknown" ||
            current.attempts >= MAX_WRITE_ATTEMPTS) return false;
      } else {
        if (current || sequence >= MAX_INTENTS) return false;
        // Kiểm tra tại lớp core ngay cả khi select thông thường đã giới hạn.
        const command = makeCommand(sequence + 1, ui.title.value);
        sequence += 1;
        current = { command, attempts: 0, outcome: { kind: "unknown" } };
      }

      busy = true;
      current.attempts += 1;
      render("Đang xử lý một lượt mô phỏng.");
      try {
        const outcome = await writeOnce(makeTransport(store), current.command, mode);
        current.outcome = outcome;
        if (outcome.kind === "confirmed") {
          render("Đã xác nhận " + outcome.item.id +
            (outcome.replayed ? "; nhận lại kết quả cũ." : "; tạo mới."));
        } else if (outcome.kind === "rejected") {
          render("Bị từ chối theo hợp đồng TITLE_CLOSED; chưa tạo hàng.");
        } else {
          render("Chưa xác định kết quả. Giữ nguyên khóa và dữ liệu; không tạo ý định mới." +
            (current.attempts >= MAX_WRITE_ATTEMPTS
              ? " Đã hết bốn lượt: dừng và giữ thông tin để đối chiếu." : ""));
        }
      } finally {
        busy = false;
        render();
      }
      return true;
    }

    async function runRead() {
      if (busy) return false;
      const mode = ui.readMode.value;
      if (!["read-ok", "read-flaky"].includes(mode)) return false;
      busy = true;
      ui.rows.replaceChildren();
      render("Đang đọc danh sách mô phỏng.");
      try {
        const result = await readDrafts(makeTransport(store), mode);
        ui.readReport.textContent = JSON.stringify(result, null, 2);
        if (result.kind === "success") {
          for (const row of result.items) {
            const li = doc.createElement("li");
            li.textContent = row.id + ": " + row.title;
            ui.rows.append(li);
          }
          render("Đọc xong sau " + result.attempts + " lượt; " +
            result.items.length + " bản nháp.");
        } else {
          render("Không đọc được danh sách; ý định ghi hiện tại vẫn được giữ.");
        }
      } finally {
        busy = false;
        render();
      }
      return true;
    }

    function prepareNext() {
      if (busy || !current || current.outcome.kind === "unknown") return false;
      current = null;
      render(sequence >= MAX_INTENTS
        ? "Đã dùng tám ý định; bài thực hành dừng tại đây."
        : "Đã kết thúc ý định cũ. Lần Tạo tiếp theo là ý định mới.");
      return true;
    }

    ui.writeForm.addEventListener("submit", event => {
      event.preventDefault();
      void runWrite(false).catch(() => render("Đầu vào ngoài hợp đồng; không tự gửi lại."));
    });
    ui.retry.addEventListener("click", () => {
      void runWrite(true).catch(() => render("Lỗi controller; giữ thông tin để đối chiếu."));
    });
    ui.next.addEventListener("click", prepareNext);
    ui.read.addEventListener("click", () => {
      void runRead().catch(() => render("Lỗi controller khi đọc; không tự gửi lại."));
    });
    render("Sẵn sàng; mọi dữ liệu chỉ nằm trong bộ nhớ.");

    // Điểm điều khiển chỉ để kiểm thử bằng doc shim, không lộ kho đang gắn UI.
    return Object.freeze({
      runWrite, runRead, prepareNext,
      snapshot() {
        return current ? {
          key: current.command.key,
          title: current.command.payload.title,
          attempts: current.attempts,
          kind: current.outcome.kind
        } : null;
      }
    });
  }

  globalThis.DraftLab = Object.freeze({
    BASE, TITLES, makeCommand, makeStore, makeTransport,
    makeReadRequest, makeWriteRequest, readDrafts, writeOnce, mount
  });

  if (typeof document !== "undefined") mount(document);
})();
</script>
</body>
</html>
```

### 6.1. Phân tích các ranh giới của ví dụ

**Một ý định có nhiều lượt nhưng chỉ một snapshot.** `current.command` không được dựng lại từ ô chọn khi retry. `makeWriteRequest` tạo thông điệp mới ở mỗi lượt vì một body đã bị adapter đọc không thể cứ được gửi lại bằng cùng đối tượng. Hợp đồng Body và constructor thuộc Fetch Standard; việc gắn khóa vào snapshot là thiết kế ứng dụng. [WHATWG Fetch: Request](https://fetch.spec.whatwg.org/#request-class), [Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

**Khóa lấy trước điểm nhường.** `busy = true` xảy ra trước khi gọi adapter bất đồng bộ. Một lời gọi `runWrite` thứ hai trong cùng lượt xử lý bị chặn cả khi phát sinh bằng mã, không chỉ khi người dùng bấm nút đã disabled. Controller dùng chung khóa cho đọc và ghi để tránh chồng thao tác trong bài. Sản phẩm thật có thể có quy tắc song song khác.

**Phần xử lý có chủ ý được thu nhỏ.** Sau khi adapter đọc JSON, `store.save` chạy đồng bộ. Nó không có lỗi tiến trình, tác động bên ngoài hoặc `await` giữa ghi hàng và ghi bảng kết quả. Do đó đoạn mã cho phép quan sát ý nghĩa chống trùng, nhưng không mô phỏng tính nguyên tử của cơ sở dữ liệu.

**Không rò “sự thật của máy chủ” vào kết quả client.** `writeOnce` không được gọi `store.list` để xem chuyện gì đã xảy ra. Hai ca `before` và `lost` đều trả `unknown` ở client dù mô hình bên trong khác nhau. Chỉ khi người dùng chủ động đọc, danh sách mới được cập nhật. Các bài kiểm thử có quyền xem kho riêng do chính chúng tạo; đó là góc nhìn của người kiểm thử, không phải bằng chứng client tự có.

**Danh sách giống tiêu đề không thay xác nhận ý định.** Hai ý định khác nhau có thể cùng tiêu đề. Không dùng một phép tìm theo tiêu đề rồi kết luận “lượt lưu của tôi đã xong”. Demo xác nhận qua phản hồi hợp lệ cho cùng khóa, nhận lại ID kết quả.

**Thử lại không bao giờ vô hạn.** GET có tối đa hai lượt và không lặp khi lỗi metadata, body hay schema. Ghi chỉ được gửi thêm khi người học bấm rõ nút gửi lại, tổng cộng tối đa bốn lượt. Hết ngân sách không đổi `unknown` thành `rejected`.

**Cùng dữ liệu, khóa mới vẫn là ý định mới.** Sau khi một ý định đã có kết quả cuối, nút Chuẩn bị ý định mới cho phép tạo thêm một bản nháp cùng tiêu đề. Không có quy tắc “mỗi tiêu đề chỉ được một hàng”.

### 6.2. Những giới hạn được cố ý giữ lại

- `Content-Type` được so sánh chính xác vì fixture luôn phát đúng `application/json`. Đây không phải parser MIME tổng quát.
- Tiêu đề là enum ba chuỗi. Không có nội dung cá nhân, tệp tải lên hay chuỗi lớn.
- Không có timeout thật. `before` và `lost` là kịch bản dựng sẵn, không chứng minh nền tảng mạng đã đi qua mốc đó.
- Không có hủy thao tác đang chạy. Nếu bổ sung hủy chờ ở client, vẫn phải giữ nguyên quy tắc không suy ra rollback.
- Không lưu khóa qua reload. Không có cơ chế tiếp tục an toàn sau khi mất phiên trang; tải lại chỉ dùng để bắt đầu một bài thực hành độc lập.
- Thông báo trạng thái có `role="status"` và điều khiển có label. Điều này là thiết kế cần kiểm thử, không phải chứng nhận khả năng tiếp cận.

Fetch mô tả hủy và xử lý Promise, không định nghĩa một giao dịch hoàn tác nghiệp vụ cho ứng dụng. Đừng dùng việc dừng chờ hoặc abort để hứa rằng bản ghi từ xa chắc chắn chưa tồn tại. [WHATWG Fetch: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method).

## 7. Chạy thử theo các hành trình độc lập

Mỗi hành trình dưới đây bắt đầu bằng việc mở lại bản HTML gốc. Việc mở lại xóa **cả kho giả lẫn bảng khóa giả**, không giống việc reload client trong khi máy chủ thật vẫn giữ dữ liệu.

| Hành trình | Thao tác | Bằng chứng ở giao diện |
| --- | --- | --- |
| Đọc có retry | Chọn Đọc lỗi lượt đầu; bấm Đọc | `attempts: 2`; danh sách rỗng hợp lệ |
| Lưu bình thường | Chọn Bình thường; Tạo; Đọc | Xác nhận `d1`, `replayed: false`; một hàng |
| Mất phản hồi sau lưu | Chọn Mất phản hồi sau lưu; Tạo | `unknown`, một lượt; khóa/tiêu đề giữ lại; không được chuẩn bị ý định mới |
| Giải quyết ca mất phản hồi | Sau ca trên, đổi Bình thường; Gửi lại cùng ý định; Đọc | Cùng `intent-1`; `d1`, `replayed: true`; một hàng |
| Gián đoạn trước xử lý | Chọn Gián đoạn trước xử lý; Tạo; đổi Bình thường; Gửi lại | Ban đầu `unknown`; sau đó `d1`, `replayed: false` |
| Từ chối xác định | Chọn Từ chối ý định mới; Tạo; Đọc | `rejected` theo `TITLE_CLOSED`; không hàng |
| Hai ý định cùng tiêu đề | Bình thường; Tạo; Chuẩn bị ý định mới; Tạo; Đọc | `d1` và `d2`, khóa khác nhau; hai hàng hợp lệ |
| Hết ngân sách | Mất phản hồi sau lưu; Tạo; Gửi lại ba lần | Bốn lượt, vẫn `unknown`; retry dừng; không tự phát thêm |

Ở hàng “hết ngân sách”, người học biết mode được chọn vì đây là bài mô phỏng. Một client thật không có menu nói trước giai đoạn thất bại. Không dùng kiến thức của người vận hành fixture để thay nhãn `unknown` bằng “đã lưu”.

Nếu thử Enter trong form, chuyển tiêu điểm bằng Tab hoặc dùng công nghệ hỗ trợ, hãy ghi trình duyệt và kết quả thực tế. Không nhận một kết quả Node hoặc DOM shim là kiểm thử những hành vi ấy.

## 8. Kiểm tra hợp đồng bằng dữ kiện nhỏ

Đoạn kiểm tra dưới dùng API công khai của demo. Có thể chạy sau phần script trong một bản sao HTML hoặc từ Console của chính trang ngoại tuyến. Nó tạo **kho mới**, không tác động vào kho đang gắn giao diện.

```js
async function runContractChecks() {
  const L = globalThis.DraftLab;
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error(label);
    passed += 1;
  }

  const store = L.makeStore();
  const command = L.makeCommand(1, "Ghi chú DOM");
  const firstTransport = L.makeTransport(store);

  const lost = await L.writeOnce(firstTransport, command, "lost");
  check(lost.kind === "unknown", "Client chưa có xác nhận");
  check(firstTransport.getCalls() === 1, "Ghi không tự lặp");
  check(store.list().length === 1, "Góc nhìn kiểm thử: đã có một hàng");

  const replay = await L.writeOnce(L.makeTransport(store), command, "ok");
  check(replay.kind === "confirmed", "Đã nhận xác nhận");
  check(replay.replayed === true, "Nhận lại kết quả cũ");
  check(replay.item.id === "d1", "Cùng ID");
  check(store.list().length === 1, "Không thêm hàng trùng");

  const other = L.makeCommand(2, "Ghi chú DOM");
  const next = await L.writeOnce(L.makeTransport(store), other, "ok");
  check(next.kind === "confirmed", "Ý định mới được nhận");
  check(next.item.id === "d2", "Ý định mới có ID mới");
  check(store.list().length === 2, "Cùng tiêu đề không tự bị gộp");

  const beforeStore = L.makeStore();
  const before = await L.writeOnce(L.makeTransport(beforeStore), command, "before");
  check(before.kind === "unknown", "Gián đoạn trước cũng chưa xác định ở client");
  check(beforeStore.list().length === 0, "Góc nhìn kiểm thử: chưa có hàng");
  const recovered = await L.writeOnce(L.makeTransport(beforeStore), command, "ok");
  check(recovered.kind === "confirmed" && !recovered.replayed,
    "Cùng ý định được áp dụng lần đầu khi kết nối giả phục hồi");

  const readTransport = L.makeTransport(store);
  const read = await L.readDrafts(readTransport, "read-flaky");
  check(read.kind === "success", "Đọc phục hồi được");
  check(read.attempts === 2, "Chỉ một lượt đọc lại");
  check(readTransport.getCalls() === 2, "Tổng hai lượt đọc");
  check(read.items.length === 2, "Đọc không tạo thêm hàng");

  const rejectStore = L.makeStore();
  const rejected = await L.writeOnce(L.makeTransport(rejectStore), command, "reject");
  check(rejected.kind === "rejected", "Chỉ mã theo contract mới là từ chối cuối");
  check(rejectStore.list().length === 0, "Từ chối không tạo hàng");

  check(Object.isFrozen(command), "Command đã đóng băng");
  check(Object.isFrozen(command.payload), "Payload chuỗi đã đóng băng");

  return { passed };
}
runContractChecks().then(console.log).catch(console.error);
```

Kết quả mong đợi: `{ passed: 21 }`. Các phép kiểm tra trực tiếp `store.list` là quan sát từ bên trong mô hình kiểm thử. Chúng xác nhận logic của kho giả, không xác nhận cơ chế truyền, đồng thời hay lưu trữ trên một máy chủ thực.

Có thể kiểm thử controller bằng một `doc` giả: cung cấp các node có `disabled`, `textContent`, `addEventListener`, `replaceChildren` và `append`; gọi `mount(doc)` rồi gọi hai lần `runWrite(false)` trước khi Promise đầu hoàn tất. Kỳ vọng một lần được nhận, lần còn lại trả false. Một shim như vậy kiểm tra **logic điều phối**, không thực hiện thuật toán gửi form, Tab, layout hay vùng live của trình duyệt.

## Lỗi thường gặp và cách sửa

### 1. “Catch là chưa lưu, cứ tạo một mã mới”

**Biểu hiện:** mỗi lần mất phản hồi, giao diện gửi lại cùng dữ liệu dưới khóa mới.

**Vấn đề:** ý định cũ bị biến thành ý định mới; cơ chế nhận diện trùng không còn cơ hội nhận ra.

**Cách sửa:** giữ snapshot và khóa, chuyển trạng thái chưa xác định, gửi lại/tra cứu theo hợp đồng đã công bố thay vì tự tạo ý định khác.

### 2. “Đã disable nút thì không thể trùng”

**Biểu hiện:** chỉ gán `button.disabled` sau khi đã chờ một Promise.

**Vấn đề:** controller chưa khóa ở ranh giới vào; các nguồn gọi khác vẫn có thể khởi tạo tác vụ.

**Cách sửa:** kiểm tra và đặt `busy` trước `await`; dùng trạng thái nghiệp vụ riêng, không coi khóa giao diện là bảo đảm cho nhiều client.

### 3. “Cùng khóa thì dữ liệu nào cũng được”

**Biểu hiện:** nút retry đọc lại các ô hiện tại.

**Vấn đề:** khóa không còn gắn với một lệnh ổn định; phía xử lý có thể từ chối hoặc trả kết quả không khớp kỳ vọng.

**Cách sửa:** dựng command một lần; khi dữ liệu thay đổi, giải quyết trạng thái ý định cũ trước khi tạo ý định mới.

### 4. “POST thì không thể có hợp đồng gửi lại”

**Biểu hiện:** sau mất phản hồi, giao diện chỉ nói lỗi và không cung cấp cách giải quyết.

**Vấn đề:** bỏ qua khả năng API đã công bố cơ chế nhận diện/tra cứu ý định.

**Cách sửa:** đọc hợp đồng thao tác; nếu có, triển khai đúng khóa, dữ liệu và vòng đời. Nếu không có, dừng lặp tự động và không hứa chống trùng.

### 5. “PUT/DELETE thì lúc nào cũng retry”

**Biểu hiện:** thấy tên phương thức nên bỏ qua điều kiện phiên bản và mọi mã phản hồi.

**Vấn đề:** tính chất phương thức không thay thế ngữ nghĩa nghiệp vụ, giới hạn thử hoặc điều kiện đồng thời của tài nguyên.

**Cách sửa:** phân loại lỗi, hiểu hợp đồng, giữ điều kiện liên quan; không tạo vòng lặp vô hạn chỉ dựa trên tên method.

### 6. “Thông báo lỗi HTTP nào cũng chứng minh chưa áp dụng”

**Biểu hiện:** gặp một mã không mong đợi thì bật ngay nút Tạo ý định mới.

**Vấn đề:** có thể đang nhận phản hồi trung gian, sai hợp đồng hoặc không đọc được bằng chứng cần thiết.

**Cách sửa:** chỉ dùng nhánh từ chối cuối khi hợp đồng cụ thể cho phép. Demo chỉ chốt như vậy với `422/TITLE_CLOSED`; các nhánh chưa hiểu được giữ là `unknown`.

### 7. “Ghi một Map là đã có giao dịch”

**Biểu hiện:** lấy mô hình một luồng trong trang làm thiết kế máy chủ nhiều tiến trình.

**Vấn đề:** bỏ qua tính bền vững, ranh giới commit và cạnh tranh giữa các bên xử lý.

**Cách sửa:** mô tả rõ bảo đảm của kho; coi transaction/unique constraint hoặc cơ chế tương đương là trách nhiệm của tầng có thẩm quyền, không phải của nút bấm.

### 8. “Hết lượt thử nghĩa là thất bại nghiệp vụ”

**Biểu hiện:** sau bốn lần không nhận kết quả, nhãn đổi thành “chưa tạo” rồi xóa khóa.

**Vấn đề:** ngân sách chờ chỉ kết thúc việc thử, không tạo thêm bằng chứng về tác động.

**Cách sửa:** giữ thông tin và nhãn chưa xác định; báo cần đối chiếu, không gửi thêm hoặc tự tạo lệnh khác.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc và kho mới. Không cộng dồn sửa đổi, không đổi URL nhãn, không thêm tài khoản hoặc vận chuyển mạng.

### Bài 1. Ghi bảng theo hai góc nhìn

Chạy độc lập hai ca `before` và `lost` với `intent-1`/“Ghi chú DOM”. Trước khi bấm gì thêm, ghi:

- Nhãn ở client.
- Số lượt do client phát.
- Số hàng mà người kiểm thử có thể thấy trong một kho riêng của phép thử.
- Điều mà client **không được suy ra** từ rejection.

Sau đó gửi lại cùng ý định bằng mode `ok`, dự đoán `replayed` và ID.

### Bài 2. Phân biệt ý định mới với gửi lại

Dùng API của demo trên một kho mới:

1. Tạo `intent-1` với “Ghi chú DOM”, gửi mode `ok`.
2. Gửi lại đúng command đó.
3. Tạo `intent-2` với cùng tiêu đề, gửi mode `ok`.

Viết số hàng sau mỗi bước và giải thích vì sao bước 3 không phải lỗi chống trùng.

### Bài 3. Bảo vệ snapshot khi giao diện thay đổi

Trong một `doc` shim hoặc trong bản sao script, sau khi lượt `lost` kết thúc, đặt giá trị ô tiêu đề thành “Ghi chú sự kiện” bằng mã. Sau đó gọi gửi lại cùng ý định ở mode `ok`.

Không sửa `runWrite` để đọc lại ô tiêu đề. Thêm một phép kiểm tra khẳng định snapshot vẫn giữ “Ghi chú DOM”, khóa không đổi và kết quả phát lại vẫn có tiêu đề cũ. Giải thích vì sao nhìn một ô bị disabled chưa đủ để chứng minh điều này.

### Bài 4. Dừng khi hết ngân sách mà không kết luận sai

Đổi giới hạn ghi thủ công từ bốn thành hai, đồng thời cập nhật thông báo tương ứng. Chạy `lost` một lượt đầu và gửi lại một lượt nữa.

Yêu cầu:

- Tổng hai lượt.
- Không tạo ý định mới trong lúc `unknown`.
- Lượt ghi thứ ba (gọi gửi lại sau tổng hai lượt) bị controller trả false.
- Kho riêng trong phép kiểm tra vẫn có một hàng.
- Nhãn không đổi thành “chưa lưu”.

Đây là thay đổi chính sách bài thực hành, không phải khuyến nghị “hai lượt phù hợp mọi tác vụ”.

### Bài 5. Thêm trạng thái đối chiếu mà không giả làm xác nhận

Thêm một thông báo sau khi Đọc danh sách thành công trong khi ý định ghi vẫn `unknown`:

> Đã đọc danh sách hiện tại; chưa có xác nhận gắn với ý định đang giữ.

Không được:

- Đổi `current.outcome` dựa trên tiêu đề.
- Tự tạo khóa mới.
- Tự gửi lại.
- Xóa ý định chưa xác định.

Dùng hành trình `lost` → Đọc → `ok`/Gửi lại để kiểm tra rằng chỉ bước cuối mới chuyển sang `confirmed`.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

### Bài 1

Cả hai ca có nhãn client `unknown` và một lượt gửi. Trong kho riêng của phép kiểm tra, `before` có 0 hàng, `lost` có 1 hàng. Đó là điều khác nhau mà client không thể biết chỉ từ rejection.

Khi gửi lại mode `ok`:

- `before`: tạo lần đầu `d1`, `replayed: false`.
- `lost`: nhận lại `d1`, `replayed: true`.

Không thông báo “đã rollback” ở bất kỳ bước nào.

### Bài 2

Có lần lượt 1, 1, 2 hàng. Lượt thứ hai dùng cùng khóa và dữ liệu nên trả ID cũ. Lượt thứ ba là ý định mới được tạo có chủ ý; việc tiêu đề giống nhau không thay thế định danh ý định.

Mã kiểm tra độc lập, đặt sau script demo:

```js
async function checkTwoIntents() {
  const L = globalThis.DraftLab;
  const store = L.makeStore();
  const one = L.makeCommand(1, "Ghi chú DOM");
  const two = L.makeCommand(2, "Ghi chú DOM");
  const counts = [];
  const a = await L.writeOnce(L.makeTransport(store), one, "ok");
  counts.push(store.list().length);
  const b = await L.writeOnce(L.makeTransport(store), one, "ok");
  counts.push(store.list().length);
  const c = await L.writeOnce(L.makeTransport(store), two, "ok");
  counts.push(store.list().length);
  if (JSON.stringify(counts) !== "[1,1,2]" ||
      a.item.id !== b.item.id || !b.replayed ||
      c.item.id === a.item.id) {
    throw new Error("Hợp đồng ý định không đúng.");
  }
  return { counts };
}
```

### Bộ doc shim dùng chung cho bài 3–5

Đặt hàm sau sau script HTML gốc trong một bản sao. Nó chỉ cung cấp những thuộc tính/phương thức mà `mount` dùng, không mô phỏng thuật toán biểu mẫu, layout, tiêu điểm hay vùng live. Mỗi phép thử gọi hàm để có bộ node và kho mới qua `mount`.

```js
function makeDraftDocShim() {
  function node() {
    return {
      value: "", disabled: false, textContent: "", children: [],
      listeners: Object.create(null),
      addEventListener(type, callback) { this.listeners[type] = callback; },
      replaceChildren() { this.children = []; },
      append(child) { this.children.push(child); }
    };
  }
  const ids = [
    "writeForm", "title", "writeMode", "save", "retry", "next",
    "readMode", "read", "status", "commandView", "rows", "readReport"
  ];
  const nodes = Object.fromEntries(ids.map(id => [id, node()]));
  nodes.title.value = "Ghi chú DOM";
  nodes.writeMode.value = "ok";
  nodes.readMode.value = "read-ok";
  return {
    nodes,
    doc: {
      getElementById(id) { return nodes[id] || null; },
      createElement() { return node(); }
    }
  };
}
```

### Bài 3

`current.command.payload.title` là snapshot, không phải liên kết sống tới `select.value`. Thay ô chọn bằng mã không làm đổi command đã đóng băng.

Nếu `controller` là giá trị trả về từ `mount(docShim)`, các điều kiện sau phải đúng sau khi tạo/lỗi rồi gửi lại:

```js
const snapshot = controller.snapshot();
if (snapshot.key !== "intent-1" ||
    snapshot.title !== "Ghi chú DOM" ||
    snapshot.kind !== "confirmed" ||
    snapshot.attempts !== 2) {
  throw new Error("Retry đã không giữ nguyên ý định.");
}
```

Đoạn điều kiện trên cần controller đã dựng. Đây là một phép thử hoàn chỉnh dùng helper vừa nêu; chạy `checkStableSnapshot()` để nhận `confirmed` với hai lượt, cùng khóa và tiêu đề cũ. Nó còn kiểm tra kết quả hàng nhận lại, không chỉ nhìn ô đã disabled.

```js
async function checkStableSnapshot() {
  const { doc, nodes } = makeDraftDocShim();
  const controller = DraftLab.mount(doc);
  nodes.writeMode.value = "lost";
  await controller.runWrite(false);
  if (controller.snapshot().kind !== "unknown") throw new Error("Thiếu unknown.");
  nodes.title.value = "Ghi chú sự kiện";
  nodes.writeMode.value = "ok";
  await controller.runWrite(true);
  const state = controller.snapshot();
  const view = JSON.parse(nodes.commandView.textContent);
  if (state.key !== "intent-1" || state.title !== "Ghi chú DOM" ||
      state.kind !== "confirmed" || state.attempts !== 2 ||
      view.outcome.item.title !== "Ghi chú DOM" ||
      view.outcome.item.id !== "d1" || view.outcome.replayed !== true) {
    throw new Error("Snapshot hoặc kết quả đã lệch ý định.");
  }
  return state;
}
```

Phép thử chỉ xác nhận đường đọc dữ liệu và trạng thái controller bằng shim.

### Bài 4

Cần thay hằng `MAX_WRITE_ATTEMPTS` và mọi thông báo hard-code liên quan. Giữ điều kiện `current.outcome.kind === "unknown"` và `current.attempts >= MAX_WRITE_ATTEMPTS` ở cả render lẫn controller. Không chỉ disable nút.

Để tránh hằng và thông báo lệch nhau, có thể dựng thông báo từ hằng:

```js
const stoppedMessage = " Đã hết " + MAX_WRITE_ATTEMPTS +
  " lượt: dừng và giữ thông tin để đối chiếu.";
```

Cách sửa tối thiểu, cụ thể trên bản sao HTML: thay `const MAX_WRITE_ATTEMPTS = 4;` bằng `const MAX_WRITE_ATTEMPTS = 2;`, rồi thay chuỗi “Đã hết bốn lượt” bằng “Đã hết hai lượt”. Nếu muốn dùng biểu thức động ở trên, đặt biểu thức ngay trong nhánh thông báo hết lượt; không chỉ khai báo biến mà để thông báo cũ tồn tại. Sau khi sửa bản sao, chạy:

```js
async function checkTwoAttemptBudget() {
  const { doc, nodes } = makeDraftDocShim();
  const controller = DraftLab.mount(doc);
  nodes.writeMode.value = "lost";
  await controller.runWrite(false);
  await controller.runWrite(true);
  const thirdAccepted = await controller.runWrite(true);
  const state = controller.snapshot();
  const stoppedText = nodes.status.textContent;
  if (thirdAccepted !== false || state.attempts !== 2 ||
      state.kind !== "unknown" || !nodes.retry.disabled ||
      !nodes.next.disabled || controller.prepareNext() !== false ||
      !/Đã hết (?:hai|2) lượt/.test(stoppedText) || /chưa lưu/.test(stoppedText)) {
    throw new Error("Ngân sách không được chặn đúng ở controller và UI.");
  }
  await controller.runRead();
  const report = JSON.parse(nodes.readReport.textContent);
  if (report.kind !== "success" || report.items.length !== 1 ||
      controller.snapshot().kind !== "unknown") {
    throw new Error("Đọc không được biến ngân sách thành kết luận nghiệp vụ.");
  }
  return { attempts: state.attempts, kind: state.kind, rows: report.items.length };
}
```

Kết quả mong đợi: hai lượt, `unknown`, một hàng; thử cùng kiểm tra trên mã gốc bốn lượt phải thất bại, giúp phát hiện sửa sót hằng. Phép kiểm tra kho riêng có thể dùng `makeStore` như ở mục 8 để thấy một hàng mà không cấp cho controller quyền đọc trực tiếp kho.

Ở kho riêng, lần `lost` đầu đã tạo một hàng; lần `lost` tiếp theo chỉ lấy kết quả của cùng khóa rồi mất phản hồi mô phỏng lần nữa. Ngân sách chặn lượt thứ ba nhưng không thay đổi sự thật đã biết của client.

### Bài 5

Trong nhánh đọc thành công, chỉ thay thông báo:

```js
const pending = current !== null &&
  current.outcome.kind === "unknown";
render(pending
  ? "Đã đọc danh sách hiện tại; chưa có xác nhận gắn với ý định đang giữ."
  : "Đọc xong sau " + result.attempts + " lượt; " +
    result.items.length + " bản nháp.");
```

Đặt đoạn này vào nhánh `result.kind === "success"` của `runRead`, thay cho lời gọi `render` cũ tại đó. Đừng thay nhánh xử lý ghi.

Sau Đọc, `snapshot().kind` vẫn là `unknown` và attempts ghi không tăng. Sau mode `ok`/Gửi lại, nó mới là `confirmed`. Việc Đọc dùng hai lượt ở chế độ flaky không được cộng vào bộ đếm thử ghi.

Một phép kiểm tra cho bản sao đã sửa lời nhắn, sử dụng cùng helper:

```js
async function checkReadIsNotConfirmation() {
  const { doc, nodes } = makeDraftDocShim();
  const controller = DraftLab.mount(doc);
  nodes.writeMode.value = "lost";
  await controller.runWrite(false);
  await controller.runRead();
  const afterRead = controller.snapshot();
  if (afterRead.kind !== "unknown" || afterRead.attempts !== 1 ||
      afterRead.key !== "intent-1" ||
      nodes.status.textContent !==
        "Đã đọc danh sách hiện tại; chưa có xác nhận gắn với ý định đang giữ.") {
    throw new Error("Đọc đã bị nhầm thành xác nhận ý định.");
  }
  nodes.writeMode.value = "ok";
  await controller.runWrite(true);
  const afterReplay = controller.snapshot();
  if (afterReplay.kind !== "confirmed" || afterReplay.attempts !== 2 ||
      afterReplay.key !== afterRead.key) {
    throw new Error("Chỉ replay hợp lệ mới được xác nhận.");
  }
  return { afterRead, afterReplay };
}
```

</details>

## Câu hỏi tự kiểm tra

1. “Idempotent” có buộc hai lần thực hiện nhận cùng mã HTTP và cùng JSON không?
2. Vì sao cần cả `disabled` lẫn chốt `busy` trước `await`? Chúng có bảo đảm cho tab khác không?
3. Chỉ biết Promise bị rejected, có thể phân biệt ca `before` với `lost` ở client không?
4. Vì sao mỗi lượt từ cùng command lại tạo một `Request` mới? Tạo đối tượng đó có tự gọi mạng không?
5. Bảng khóa của demo và header `X-Intent-Key` có chứng minh hỗ trợ chuẩn `Idempotency-Key` hoặc giao dịch phân tán không?
6. Khi đủ bốn lượt mà vẫn `unknown`, điều gì được kết thúc và điều gì chưa được kết luận?

<details>
<summary>Đáp án gợi ý sáu câu tự kiểm tra</summary>

1. Không. Tính chất đó nói về hiệu ứng mong muốn; trong hợp đồng demo, lượt đầu 201 còn phát lại 200 nhưng cùng ID. Phản hồi khác không tự chứng minh có tác động mới.
2. `disabled` phản ánh trạng thái điều khiển, còn `busy` chặn ở ranh giới hàm trước điểm nhường. Mỗi controller có biến riêng nên không điều phối tab, tiến trình hoặc client khác.
3. Không. Cả hai đi tới `unknown`; quan sát kho riêng trong test cho biết khác biệt bên trong nhưng không được đưa lén vào lời kết luận của consumer.
4. Adapter có thể đã tiêu thụ body của đối tượng trước. Dựng lại từ snapshot tạo đường đọc mới; constructor chỉ dựng thông điệp, không tự thực hiện vận chuyển.
5. Không. Header là quy ước riêng; draft IETF còn đang phát triển và có hợp đồng riêng. Kho đồng bộ trong một phiên không có tính bền vững, crash recovery hay nguyên tử nhiều tiến trình.
6. Kết thúc quyền phát thêm lượt trong demo, không kết thúc sự chưa rõ về tác động. Giữ khóa/dữ liệu và yêu cầu đối chiếu theo hợp đồng; không đổi thành “chưa tạo”, không tự tạo khóa mới.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt ý định, lượt thử và tác động; hai ý định cùng tiêu đề không bị tự gộp.
- [ ] Ghi chính sách cho từng thao tác; GET fixture tối đa hai lượt, không tự retry ghi.
- [ ] Controller đặt `busy` trước mọi `await` và nhả trong `finally`; gọi chồng bằng mã bị chặn.
- [ ] Retry dùng đúng khóa và snapshot đã chụp, không đọc lại ô tiêu đề.
- [ ] Mỗi lượt dựng Request/body mới từ command, không tái tiêu thụ thông điệp đã dùng.
- [ ] `before` và `lost` đều là `unknown` ở client; chỉ test kho riêng được nhìn số hàng nội bộ.
- [ ] Phát lại cùng khóa và dữ liệu trả cùng ID, kể cả khi chế độ từ chối ý định mới đã bật.
- [ ] Nhánh từ chối cuối chỉ dùng bằng chứng `422/TITLE_CLOSED` đúng hợp đồng, không suy mọi HTTP lỗi là chưa áp dụng.
- [ ] Hết bốn lượt chặn controller và UI nhưng vẫn giữ `unknown`, khóa và tiêu đề.
- [ ] Đọc danh sách không chuyển trạng thái ghi chỉ vì tìm được tiêu đề giống nhau.
- [ ] Ghi rõ vòng đời một phiên, giới hạn tám hàng và việc Map/header riêng không chứng minh chuẩn hay giao dịch phân tán.
- [ ] Demo không có mạng/credential/lưu trữ bền vững; browser, bàn phím và AT chưa thực hiện phải được ghi chưa kiểm thử.

## Cách báo cáo bằng chứng và áp dụng ra ngoài bài

Khi review một giao diện tích hợp API, một báo cáo hữu ích có thể ghi:

- “Controller chặn lần submit chồng trước await” thay vì “không thể trùng”.
- “Cùng ý định giữ khóa và dữ liệu qua hai lượt” thay vì “mỗi request có một UUID là xong”.
- “API công bố cơ chế chống trùng trong phạm vi và thời hạn này” thay vì “POST tự idempotent”.
- “Sau mất phản hồi, trạng thái còn chưa xác định” thay vì “server chưa xử lý”.
- “Test mô hình một kho trong bộ nhớ đạt” thay vì “đã kiểm thử giao dịch phân tán”.
- “Đã thử Enter/Tab trên trình duyệt X” chỉ khi thực sự làm kiểm thử ấy.

Bộ kiểm tra trong bài có thể chạy với constructor API trong Node và một shim DOM có kiểm soát. Điều đó không bao gồm truyền HTTP thật, việc trình duyệt tự thử ở tầng thấp, CORS, điều hướng, hành vi bàn phím, hỗ trợ đọc màn hình, crash hoặc nhiều tiến trình.

Một ứng dụng cần đi xa hơn phải lấy hợp đồng từ dịch vụ có thẩm quyền, không lấy các mã `intent-1` hay `X-Intent-Key` của demo làm thiết kế sản xuất. Khóa chống trùng không cấp quyền; dữ liệu và kết quả vẫn cần được bảo vệ theo cơ chế ứng dụng thực tế.

Điểm chốt: **trước khi hỏi “đợi bao lâu rồi thử lại?”, hãy hỏi “đang lặp cùng một ý định hay đang tạo thêm một tác vụ?”.** Khóa giao diện điều phối ai được khởi động; hợp đồng chống trùng điều phối tác động; bằng chứng quyết định điều gì được phép nói với người dùng.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): tra tính idempotent và điều kiện thử lại phương thức không idempotent; không thay hợp đồng nghiệp vụ cụ thể.
- [WHATWG Fetch — Request class](https://fetch.spec.whatwg.org/#request-class) và [Body mixin](https://fetch.spec.whatwg.org/#body-mixin): tra constructor, quyền tiêu thụ body và lý do dựng thông điệp mới từ snapshot.
- [WHATWG Fetch — Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): tra Promise và hủy xử lý, không suy ra cơ chế hoàn tác nghiệp vụ.
- [WHATWG HTML — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission): tra đường gửi form và sự kiện; kiểm thử shim không thay hành vi trình duyệt.
- [IETF Datatracker — Idempotency-Key draft-09](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/): tại lần kiểm tra 17-12-2026 là Active Internet-Draft cập nhật 21-11-2026, chưa phải RFC; dùng để theo dõi đề xuất, không chứng nhận demo `X-Intent-Key` tuân thủ.
