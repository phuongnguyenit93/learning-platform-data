# Đặt phiên bản dữ liệu, thời hạn sử dụng và xóa dữ liệu cũ

> **Trọng tâm bài học:** Tách hợp đồng schema, điều kiện còn hạn và quyền dọn đúng khóa thành ba quyết định có thể kiểm chứng riêng. **Nguyên tắc cốt lõi:** Đọc không tự sửa dữ liệu, migration không gia hạn và mọi thay đổi phải bảo toàn phiên bản chưa hiểu cùng khóa không thuộc tính năng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phiên bản schema dữ liệu, phiên bản ứng dụng và tuổi thọ bản ghi.
2. Chuyển một schema đã biết sang schema hiện tại bằng ánh xạ xác định, giữ nguyên thời hạn khi chỉ đổi định dạng.
3. Phân loại missing, invalid, unsupported, expired và lỗi kho mà không biến tất cả thành dữ liệu mặc định rồi ghi đè.
4. Kiểm tra thời hạn bằng đồng hồ được tiêm vào, bao gồm đúng mốc hết hạn và đồng hồ lùi.
5. Dọn chính xác khóa đã biết, kiểm tra snapshot trước thao tác và giải thích vì sao kiểm tra đó không phải giao dịch đa tab.
6. Viết kiểm thử hữu hạn cho đường thành công, đường thất bại và việc bảo toàn dữ liệu không được phép thay đổi.

Một tùy chọn được lưu hôm qua có thể vẫn là JSON hợp lệ nhưng không còn phù hợp với mã hôm nay. Một bản ghi chưa hết hạn theo đồng hồ máy có thể đã cũ về nghiệp vụ. Và một lệnh xóa đúng cú pháp vẫn có thể làm mất dữ liệu của tính năng khác nếu ứng dụng không biết mình sở hữu khóa nào. Bài này giải ba câu hỏi riêng: dữ liệu có đọc được theo hợp đồng hiện tại không, dữ liệu có được phép sử dụng ở thời điểm đang xét không, và thao tác dọn dẹp nào thực sự được cho phép.

Trong phạm vi JavaScript chạy ở trình duyệt, bạn sẽ xây một lớp quản lý bản ghi tùy chọn đọc sách giả định. Đây không phải hệ thống xác thực, không phải nơi giữ dữ liệu quan trọng duy nhất và không phải bộ đồng bộ đa tab. Toàn bộ ví dụ thực thi chỉ dùng hai khóa trong một Map ở RAM, đồng hồ cố định được tiêm vào và lỗi do fixture tạo. Không có lời gọi Web Storage thật, mạng, cookie, tệp hay quyền trình duyệt.

## 1. Hợp đồng trước khi chọn thuật toán

### 1.1. Dữ liệu được quản lý

Ứng dụng giả định cần nhớ bố cục danh sách sách và số mục trên một trang. Chỉ có hai bố cục grid/list và hai kích thước 6/12. Giá trị không chứa tên người dùng, mã đăng nhập, lịch sử đọc, vị trí hay nội dung riêng tư. Khóa thuộc lớp quản lý này được khai báo chính xác là lesson:reading-options. Khóa another-demo:keep được đặt cạnh nó chỉ để kiểm tra rằng không có thao tác nào làm ảnh hưởng một tính năng khác.

Chọn một khóa ổn định và đặt schema trong envelope giúp mô phỏng việc một phiên bản mới của mã đọc lại dữ liệu đã có. Đây là một lựa chọn thiết kế, không phải yêu cầu của Web Storage. Dùng khóa riêng theo phiên bản cũng có thể hợp lý, nhưng khi đó phải thiết kế quyền sở hữu và thời điểm chuyển nguồn đọc; việc đổi tên khóa không tự giải quyết migration hoặc cleanup.

### 1.2. Ba điều không hứa

Bài không hứa rằng một giá trị được lưu ở máy khách sẽ tồn tại đến hạn. Người dùng, trình duyệt hoặc chính sách môi trường có thể làm nó không còn truy cập được trước đó. Bài cũng không hứa rằng TTL cục bộ là một mốc thời gian đáng tin cậy cho quyết định bảo mật. Cuối cùng, bài không hứa đọc-kiểm tra-ghi của Web Storage là một giao dịch nhiều bước giữa các tab. Các giới hạn ấy ảnh hưởng trực tiếp đến cách đặt tên trạng thái và thông báo UI.

## 2. Envelope: phần nào là cấu trúc, phần nào là chính sách

### 2.1. Schema 1 và schema 2

Schema 1 của bài lưu view bằng tên cards/rows. Schema 2 đổi thành data.layout bằng grid/list và thêm pageSize. savedAt và expiresAt đều là số mili giây theo trục thời gian epoch; không phải chuỗi ngày theo ngôn ngữ người dùng. Những con số cố định dưới đây là dữ liệu tổng hợp của fixture, không phải lịch hẹn hay thời hạn thực tế.


```json
{
  "schema": 1,
  "savedAt": 1799999995000,
  "expiresAt": 1800000010000,
  "view": "rows"
}
```

Ánh xạ được chấp nhận là rows thành list, cards thành grid và pageSize mới bằng 6. Không suy đoán tên khác, không tự bỏ trường lạ trong schema đã biết và không coi việc JSON.parse thành công là đủ. Kết quả chuyển đổi chỉ được ghi sau một thao tác nâng phiên bản riêng.


```json
{
  "schema": 2,
  "savedAt": 1799999995000,
  "expiresAt": 1800000010000,
  "data": { "layout": "list", "pageSize": 6 }
}
```

### 2.2. Phiên bản schema không phải số phát hành

Một lần sửa màu nút không nhất thiết đổi schema. Ngược lại, đổi ý nghĩa của một field dù tên và kiểu vẫn giữ nguyên có thể đòi schema mới. Số schema chỉ có ích khi mỗi giá trị có hợp đồng rõ: trường bắt buộc, kiểu, miền giá trị và cách chuyển từ những phiên bản được hỗ trợ. Không dùng so sánh chuỗi để quyết định thứ tự phiên bản trong mô hình số nguyên này.

Schema 3 được fixture coi là chưa hỗ trợ. Có thể nó do bản mã mới hơn ghi, hoặc do một hợp đồng khác. Mã hiện tại không hiểu thì không được dùng các trường mang tên quen thuộc của nó để tự xóa. Một trường expiresAt trong schema chưa biết không đảm bảo có cùng đơn vị, ý nghĩa hoặc quy tắc biên. Vì vậy việc nhận diện unsupported phải xảy ra trước phần kiểm tra hạn của những schema đã hiểu.

### 2.3. Ràng buộc cố ý nhỏ

| Thành phần | Quy tắc của bài | Ý nghĩa |
| --- | --- | --- |
| schema | Số nguyên an toàn dương, hiện hiểu 1 và 2 | Không ép chuỗi sang số |
| savedAt, expiresAt | Số nguyên an toàn không âm | Tránh giá trị thời gian không hữu hạn hoặc mất độ chính xác |
| Tuổi thọ | expiresAt lớn hơn savedAt và chênh tối đa 60 giây | Ràng buộc riêng cho fixture ngắn |
| TTL khi lưu mới | 1 đến 60 giây, số nguyên mili giây | Không biến 0 thành mặc định bằng toán tử logic |
| Chuỗi raw | Tối đa 1024 code unit UTF-16 | Giới hạn bài học, không phải quota byte của trình duyệt |
| data | Đúng layout và pageSize, miền giá trị hẹp | Không gộp object tùy ý vào trạng thái UI |
| Trường lạ trong schema 1/2 | Không hợp lệ | Không lặng lẽ bỏ dữ liệu chưa hiểu |

Giới hạn chuỗi được kiểm tra trước khi parse. Nó làm fixture và thời gian kiểm thử hữu hạn; không mô tả quota của Web Storage. Nếu cần ngân sách byte, phải định nghĩa phép đo byte và môi trường lưu trữ riêng. Cũng không mở rộng ví dụ bằng dữ liệu lớn để đo giới hạn thật, vì đó không phải mục tiêu của bài.

## 3. TTL là quyết định sử dụng, không phải bộ hẹn giờ xóa

### 3.1. Quy tắc biên

Với bản ghi hợp lệ đã biết, dữ liệu còn hạn khi savedAt không lớn hơn now và now nhỏ hơn expiresAt. Đúng bằng expiresAt đã là hết hạn. Quy tắc này phải thống nhất giữa màn hình, migration, cleanup và kiểm thử. Không để một nhánh dùng dấu lớn hơn, nhánh khác dùng lớn hơn hoặc bằng.

Hàm đọc chỉ phân loại. Đọc thấy expired không tự động xóa khóa; UI có thể ngừng áp dụng giá trị và hiển thị lựa chọn mặc định tạm thời mà không thay đổi dữ liệu lưu. Tách hai bước giúp người học quan sát rõ khác biệt giữa không còn được dùng và đã được dọn vật lý trong mock.

### 3.2. Không gia hạn khi đổi định dạng

Migration giữ nguyên savedAt và expiresAt. Nếu một bản ghi còn hai giây, chuyển sang schema 2 không biến nó thành bản ghi sống thêm mười giây. Thao tác Lưu lựa chọn mới là hành động khác: người dùng chủ động chấp nhận một snapshot mới, với savedAt mới và TTL mới. UI phải gọi đúng hành động, không lấy việc đọc thành công làm lý do lưu lại.

Nếu sản phẩm cần sliding expiration, đó là chính sách khác cần mô tả rõ sự kiện nào gia hạn và giới hạn lưu giữ tối đa. Không được vô tình tạo sliding expiration bằng cách mỗi lần load đều ghi now + ttl. Với dữ liệu cá nhân, gia hạn âm thầm có thể đi ngược mục tiêu giảm lưu giữ.

### 3.3. Đồng hồ lùi và dữ liệu quan trọng

[Date.now trong ECMAScript](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-date.now) cung cấp mốc thời gian hiện tại của môi trường; [High Resolution Time, mục Clocks](https://www.w3.org/TR/hr-time-3/#clocks) phân biệt wall clock có thể điều chỉnh với monotonic clock. Trong fixture, nếu now nhỏ hơn savedAt, trạng thái là clock-before-save. Bài không tự sửa timestamp, không tự đoán một múi giờ và không tự xóa. Người dùng được biết rằng điều kiện thời gian chưa đủ chắc để áp dụng bản ghi.

performance.now có ích cho khoảng thời gian trong một ngữ cảnh chạy phù hợp nhưng không phải thay thế trực tiếp để viết một deadline epoch rồi so sánh sau khi khởi động lại. Đối với quyền truy cập hay giá trị bắt buộc chính xác theo thời gian, phía có thẩm quyền phải xác minh riêng. TTL của tùy chọn giao diện ở đây chỉ là cơ chế vệ sinh dữ liệu cục bộ, không phải hàng rào bảo mật.

## 4. Đọc, chuẩn bị và thay đổi là ba bước khác nhau

Sơ đồ sau diễn tả việc xử lý một raw snapshot. Mỗi nhánh có đầu ra quan sát được và không cần mạng hay dữ liệu ngoài fixture.


```mermaid
flowchart TD
  A[Đọc đúng khóa] --> B{Đọc được?}
  B -- Không --> C[Báo lỗi kho và giữ nguyên]
  B -- Có --> D{Có chuỗi?}
  D -- Không --> E[missing]
  D -- Có --> F[Parse và nhận schema]
  F --> G{Schema đã hiểu?}
  G -- Không --> H[unsupported và giữ nguyên]
  G -- Có --> I[Kiểm tra cấu trúc và miền giá trị]
  I --> J{Hợp lệ và đồng hồ phù hợp?}
  J -- Không --> K[invalid hoặc clock-before-save]
  J -- Có --> L{Đã tới deadline?}
  L -- Có --> M[expired: chờ dọn đúng khóa]
  L -- Chưa --> N{Schema hiện tại?}
  N -- Có --> O[current]
  N -- Không --> P[legacy: tạo candidate trong RAM]
  P --> Q[Người học chọn nâng phiên bản]
  M --> R[Người học chọn dọn]
  Q --> S[So lại raw snapshot rồi ghi đúng khóa]
  R --> T[So lại raw snapshot rồi xóa đúng khóa]
```

### 4.1. Bảng quyết định thay đổi

| Trạng thái vừa đọc | Áp dụng data? | Migration | Cleanup hết hạn | Lưu mới trong demo |
| --- | --- | --- | --- | --- |
| missing | Dùng mặc định tạm ở tầng gọi | Không | Không | Có, sau snapshot null |
| current | Có | Không cần | Không | Có, sau snapshot khớp |
| legacy | Có thể xem data đã chuyển trong RAM | Có nếu còn hạn | Không | Bị chặn, nâng trước |
| expired | Không | Không | Có, đúng khóa | Bị chặn, dọn trước |
| unsupported | Không | Không | Không | Không ghi đè |
| invalid | Không | Không | Không | Không ghi đè |
| clock-before-save | Không | Không | Không | Không ghi đè |
| storage-error/clock-error | Không kết luận từ lần đọc lỗi | Không | Không | Không |

Không có quy tắc chung buộc mọi sản phẩm phải chặn Lưu trên legacy. Ở đây nó làm đường đi dễ kiểm chứng và tránh việc một thao tác vô tình vừa đổi schema, vừa gia hạn, vừa thay dữ liệu. Nếu sản phẩm cho phép thay thế bản ghi hỏng theo yêu cầu, cần một thiết kế phục hồi riêng với ý nghĩa xác nhận rõ. Demo này không cung cấp hành động đó và không khuyến khích xóa bừa để hết lỗi.

### 4.2. Tại sao phải giữ raw snapshot

Một người đọc trạng thái cũ, rồi một writer khác thay chuỗi trước khi người đó bấm Dọn. So sánh raw hiện có với raw đã đọc giúp phát hiện thay đổi rõ ràng trong fixture. Nếu khác, kết quả conflict yêu cầu đọc lại thay vì xóa theo quyết định cũ. So sánh chuỗi chính xác ở đây là một dấu vết snapshot, không phải so sánh ngữ nghĩa JSON: cùng nội dung nhưng khác khoảng trắng vẫn được xem là đã thay đổi.

Quan trọng hơn, kiểm tra lại trước ghi không biến hai lời gọi Web Storage thành compare-and-swap nguyên tử. [HTML Standard](https://html.spec.whatwg.org/multipage/webstorage.html) khuyến cáo tác giả giả định không có cơ chế khóa cho shared state kiểu này. Một agent khác vẫn có thể thay đổi sau phép kiểm tra và trước phép ghi; ABA cũng không được phát hiện nếu chuỗi quay về y hệt. Demo chỉ có một chủ gọi đồng bộ và một nút writer giả để minh họa stale snapshot. Nhu cầu phối hợp thực tế phải có thiết kế đồng bộ và giao dịch thích hợp, không chỉ thêm một lần getItem.

## 5. Ví dụ hoàn chỉnh: hai khóa ở RAM và đồng hồ điều khiển được

Lưu nguyên khối HTML sau vào trang thử riêng nếu muốn xem giao diện. Hai script tách phần core khỏi UI; core không cần DOM. Bạn có thể kiểm thử core bằng Node mà không mở trình duyệt. Không nối một storage provider thật vào demo để suy rộng kết luận từ mock.

Cách thử đầu tiên: chọn v1 còn hạn, nạp fixture, quan sát raw schema 1, bấm Nâng v1 thành v2. Hai timestamp phải giữ nguyên và khóa another-demo:keep phải còn nguyên. Tiến đồng hồ hai lần để chạm đúng deadline rồi bấm Dọn. Trạng thái trở thành missing, không phải saved. Bấm Lưu lựa chọn mới mới tạo deadline mới.


```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phiên bản và thời hạn: phòng thí nghiệm RAM</title>
<style>
body { font: 1rem/1.55 system-ui, sans-serif; max-width: 66rem; margin: 2rem auto; padding: 0 1rem; }
fieldset { margin-block: 1rem; } label { display: inline-block; margin: .3rem; }
button, select { font: inherit; padding: .4rem; margin: .2rem; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f0f2f5; color: #132235; padding: 1rem; }
button:focus-visible, select:focus-visible { outline: 3px solid #005fcc; outline-offset: 2px; }
</style>
</head>
<body>
<h1>Version, TTL và cleanup</h1>
<p><strong>Chỉ mô phỏng RAM.</strong> Không đọc hoặc ghi localStorage/sessionStorage, không mạng,
không dữ liệu người dùng. Tải lại trang sẽ mất fixture.</p>
<fieldset><legend>Chuẩn bị dữ liệu nhỏ</legend>
<label>Ca <select id="fixture">
<option value="current">v2 còn hạn</option><option value="legacy">v1 còn hạn</option>
<option value="expired">v2 hết hạn đúng mốc</option><option value="unknown">v3 chưa hiểu</option>
<option value="broken">JSON hỏng</option><option value="clock">Đồng hồ trước lúc lưu</option>
<option value="missing">Chưa có khóa ứng dụng</option></select></label>
<button id="reset" type="button">Nạp fixture</button>
<label>Lỗi <select id="fault"><option value="none">Không</option>
<option value="provider">Lấy kho</option><option value="get">Đọc</option>
<option value="set">Ghi</option><option value="remove">Xóa đúng khóa</option>
<option value="clock">Đồng hồ</option></select></label>
</fieldset>
<fieldset><legend>Thao tác theo snapshot</legend>
<button id="read" type="button">Đọc lại</button>
<button id="migrate" type="button">Nâng v1 thành v2</button>
<button id="cleanup" type="button">Dọn đúng khóa đã hết hạn</button>
<button id="other-writer" type="button">Writer giả thay chuỗi, giữ snapshot cũ</button>
<p>Đồng hồ: <output id="time"></output></p>
<button id="advance" type="button">Tiến 5 giây</button>
<button id="back" type="button">Lùi 5 giây</button>
<label>Bố cục <select id="layout"><option value="grid">grid</option><option value="list">list</option></select></label>
<label>Số mục <select id="size"><option value="6">6</option><option value="12">12</option></select></label>
<label>TTL <select id="ttl"><option value="10000">10 giây</option><option value="30000">30 giây</option></select></label>
<button id="save" type="button">Lưu lựa chọn mới</button>
</fieldset>
<h2>Kết quả thao tác</h2><pre id="result" role="status" aria-live="polite"></pre>
<h2>Trạng thái vừa đọc</h2><pre id="state"></pre>
<h2>Hai khóa trong RAM, xem cả khi mock đọc lỗi</h2><pre id="values"></pre>
<h2>Tối đa tám kết quả gần nhất</h2><pre id="log"></pre>
<script>
(() => {
  "use strict";
  const KEY = "lesson:reading-options";
  const OTHER = "another-demo:keep";
  const T0 = 1800000000000;
  const MAX_RAW = 1024;
  const MAX_TTL = 60000;
  const isObject = value => value !== null &&
    typeof value === "object" && !Array.isArray(value);
  const exact = (value, keys) => isObject(value) &&
    Object.keys(value).length === keys.length &&
    keys.every(key => Object.hasOwn(value, key));
  const isTime = value => Number.isSafeInteger(value) && value >= 0;
  const validData = data => exact(data, ["layout", "pageSize"]) &&
    ["grid", "list"].includes(data.layout) &&
    [6, 12].includes(data.pageSize);
  const copyData = data => ({ layout: data.layout, pageSize: data.pageSize });
  const errorName = error => typeof error?.name === "string" ? error.name : "Error";

  function inspect(raw, time) {
    if (!isTime(time)) return { kind: "clock-error" };
    if (raw === null) return { kind: "missing" };
    if (typeof raw !== "string" || raw.length > MAX_RAW) {
      return { kind: "invalid", reason: "raw-size-or-type" };
    }
    let record;
    try { record = JSON.parse(raw); }
    catch { return { kind: "invalid", reason: "json" }; }
    if (!isObject(record) || !Number.isSafeInteger(record.schema) || record.schema < 1) {
      return { kind: "invalid", reason: "schema-tag" };
    }
    // Không diễn giải timestamp hoặc data của schema chưa hiểu.
    if (record.schema !== 1 && record.schema !== 2) {
      return { kind: "unsupported", schema: record.schema };
    }
    const fields = record.schema === 1
      ? ["schema", "savedAt", "expiresAt", "view"]
      : ["schema", "savedAt", "expiresAt", "data"];
    const payloadOK = record.schema === 1
      ? ["cards", "rows"].includes(record.view)
      : validData(record.data);
    if (!exact(record, fields) || !payloadOK ||
        !isTime(record.savedAt) || !isTime(record.expiresAt) ||
        record.expiresAt <= record.savedAt ||
        record.expiresAt - record.savedAt > MAX_TTL) {
      return { kind: "invalid", reason: "known-schema" };
    }
    const data = record.schema === 1
      ? { layout: record.view === "cards" ? "grid" : "list", pageSize: 6 }
      : copyData(record.data);
    if (time < record.savedAt) return { kind: "clock-before-save" };
    if (time >= record.expiresAt) return { kind: "expired", record };
    if (record.schema === 2) return { kind: "current", record, data };
    const next = { schema: 2, savedAt: record.savedAt,
      expiresAt: record.expiresAt, data };
    return { kind: "legacy", record, data, candidate: JSON.stringify(next) };
  }

  function createService(provide, now) {
    function open() {
      let store;
      try {
        store = provide();
        if (!store || !["getItem", "setItem", "removeItem"].every(
          key => typeof store[key] === "function")) throw new TypeError("store");
      } catch (error) { return { kind: "storage-error", stage: "provider", name: errorName(error) }; }
      let time;
      try { time = now(); }
      catch { return { kind: "clock-error" }; }
      return isTime(time) ? { kind: "opened", store, time } : { kind: "clock-error" };
    }
    function readAt(store, time) {
      let raw;
      try { raw = store.getItem(KEY); }
      catch (error) { return { kind: "storage-error", stage: "get", name: errorName(error) }; }
      return { ...inspect(raw, time), raw };
    }
    function read() {
      const context = open();
      return context.kind === "opened"
        ? readAt(context.store, context.time) : context;
    }
    function prepare(expectedRaw, allowed) {
      if (expectedRaw !== null && typeof expectedRaw !== "string") {
        return { kind: "no-snapshot" };
      }
      const context = open();
      if (context.kind !== "opened") return context;
      const seen = readAt(context.store, context.time);
      if (!Object.hasOwn(seen, "raw")) return seen;
      if (seen.raw !== expectedRaw) return { kind: "conflict" };
      if (!allowed.includes(seen.kind)) return { kind: "blocked", because: seen.kind };
      // Hữu ích trong fixture một chủ. Đây KHÔNG phải compare-and-swap nguyên tử.
      try {
        if (context.store.getItem(KEY) !== expectedRaw) return { kind: "conflict" };
      } catch (error) { return { kind: "storage-error", stage: "recheck", name: errorName(error) }; }
      return { ...context, seen };
    }
    function migrate(expectedRaw) {
      const context = prepare(expectedRaw, ["legacy"]);
      if (context.kind !== "opened") return context;
      try { context.store.setItem(KEY, context.seen.candidate); }
      catch (error) { return { kind: "write-error", name: errorName(error) }; }
      return { kind: "migrated", raw: context.seen.candidate };
    }
    function cleanup(expectedRaw) {
      const context = prepare(expectedRaw, ["expired"]);
      if (context.kind !== "opened") return context;
      try { context.store.removeItem(KEY); }
      catch (error) { return { kind: "remove-error", name: errorName(error) }; }
      return { kind: "removed" };
    }
    function save(data, ttl, expectedRaw) {
      if (!validData(data) || !Number.isSafeInteger(ttl) || ttl < 1000 || ttl > MAX_TTL) {
        return { kind: "invalid-input" };
      }
      const context = prepare(expectedRaw, ["missing", "current"]);
      if (context.kind !== "opened") return context;
      const expiresAt = context.time + ttl;
      if (!isTime(expiresAt)) return { kind: "invalid-input" };
      const raw = JSON.stringify({ schema: 2, savedAt: context.time,
        expiresAt, data: copyData(data) });
      if (raw.length > MAX_RAW) return { kind: "invalid-input" };
      try { context.store.setItem(KEY, raw); }
      catch (error) { return { kind: "write-error", name: errorName(error) }; }
      return { kind: "saved", raw };
    }
    return Object.freeze({ read, migrate, cleanup, save });
  }

  function memory(entries = [], fault = () => "none") {
    const values = new Map(entries);
    if (values.size > 2 || [...values].some(([key, value]) =>
      ![KEY, OTHER].includes(key) || typeof value !== "string" || value.length > MAX_RAW)) {
      throw new TypeError("fixture nhỏ, chỉ hai khóa cho phép");
    }
    function check(op) {
      if (fault() === op) {
        const error = new Error("lỗi mô phỏng");
        error.name = op === "set" ? "QuotaExceededError" : "SecurityError";
        throw error;
      }
    }
    return Object.freeze({
      getItem(key) { check("get"); return values.has(key) ? values.get(key) : null; },
      setItem(key, value) {
        check("set");
        if (key !== KEY || typeof value !== "string" || value.length > MAX_RAW) {
          throw new TypeError("chỉ ghi đúng khóa fixture");
        }
        values.set(key, value);
      },
      removeItem(key) {
        check("remove");
        if (key !== KEY) throw new TypeError("không xóa khóa khác");
        values.delete(key);
      },
      dump() { return [...values].map(([key, value]) => [key, value]); }
    });
  }

  function fixture(name) {
    const v2 = { schema: 2, savedAt: T0 - 5000, expiresAt: T0 + 10000,
      data: { layout: "grid", pageSize: 6 } };
    const records = {
      current: JSON.stringify(v2),
      legacy: JSON.stringify({ schema: 1, savedAt: T0 - 5000,
        expiresAt: T0 + 10000, view: "rows" }),
      expired: JSON.stringify({ ...v2, expiresAt: T0 }),
      unknown: JSON.stringify({ schema: 3, expiresAt: T0 - 1000, note: "future" }),
      broken: "{not-json",
      clock: JSON.stringify({ ...v2, savedAt: T0 + 1000 })
    };
    if (name === "missing") return [[OTHER, "giữ nguyên"]];
    if (!Object.hasOwn(records, name)) throw new TypeError("fixture name");
    return [[KEY, records[name]], [OTHER, "giữ nguyên"]];
  }
  globalThis.LifecycleLab = Object.freeze({ KEY, OTHER, T0, MAX_RAW,
    MAX_TTL, inspect, createService, memory, fixture });
})();
</script>
<script>
(() => {
  "use strict";
  const lab = globalThis.LifecycleLab;
  const byId = id => document.getElementById(id);
  const choice = byId("fixture"), fault = byId("fault");
  let time = lab.T0, store, service, snapshot;
  let logs = [];
  function render(result) {
    const state = service.read();
    if (Object.hasOwn(state, "raw")) snapshot = state.raw;
    byId("time").textContent = String(time - lab.T0) + " ms so với mốc cố định";
    byId("state").textContent = JSON.stringify(state, null, 2);
    byId("result").textContent = JSON.stringify(result, null, 2);
    // dump là cửa sổ kiểm tra mock, không phải đọc native storage.
    byId("values").textContent = JSON.stringify(store.dump(), null, 2);
    logs = [String(result.kind), ...logs].slice(0, 8);
    byId("log").textContent = logs.join("\n");
  }
  function reset() {
    time = lab.T0; fault.value = "none"; logs = []; snapshot = undefined;
    store = lab.memory(lab.fixture(choice.value), () => fault.value);
    service = lab.createService(() => {
      if (fault.value === "provider") throw new Error("provider mô phỏng");
      return store;
    }, () => {
      if (fault.value === "clock") throw new Error("clock mô phỏng");
      return time;
    });
    render({ kind: "fixture-loaded" });
  }
  byId("reset").addEventListener("click", reset);
  byId("read").addEventListener("click", () => render(service.read()));
  byId("migrate").addEventListener("click", () => render(service.migrate(snapshot)));
  byId("cleanup").addEventListener("click", () => render(service.cleanup(snapshot)));
  byId("save").addEventListener("click", () => render(service.save({
    layout: byId("layout").value, pageSize: Number(byId("size").value)
  }, Number(byId("ttl").value), snapshot)));
  byId("advance").addEventListener("click", () => {
    time = Math.min(lab.T0 + 70000, time + 5000);
    render({ kind: "clock-advanced" });
  });
  byId("back").addEventListener("click", () => {
    time = Math.max(lab.T0 - 5000, time - 5000);
    render({ kind: "clock-moved-back" });
  });
  byId("other-writer").addEventListener("click", () => {
    try {
      store.setItem(lab.KEY, JSON.stringify({ schema: 2, savedAt: time,
        expiresAt: time + 10000, data: { layout: "list", pageSize: 12 } }));
      byId("result").textContent = "Writer giả đã đổi chuỗi. Snapshot UI vẫn cũ; thử Lưu hoặc Dọn.";
      byId("values").textContent = JSON.stringify(store.dump(), null, 2);
    } catch (error) { render({ kind: "fixture-write-failed", name: error.name }); }
  });
  reset();
})();
</script>
</body>
</html>
```

### 5.1. Ba quyết định thiết kế có thể tự đối chiếu

1. **Một khóa ổn định, nhưng không một validator cho mọi phiên bản.** Schema 1 và 2 có tập field xác định; schema 3 chỉ được nhận diện và bảo toàn. Với fixture unknown, đầu ra đúng của cả Nâng, Dọn và Lưu là blocked cùng raw không đổi. Nhờ vậy một bản mã cũ không tự diễn giải hay xóa dữ liệu mà nó chưa hiểu.
2. **Thời gian là đầu vào, thay đổi là lệnh riêng.** Người học điều khiển mốc T0 và từng bước 5 giây; đọc cùng snapshot không ghi dữ liệu. Kịch bản v1 → v2 → expired → missing cho thấy chuyển định dạng, ngừng sử dụng và dọn vật lý có ba điểm xác nhận khác nhau. Muốn có deadline mới phải chọn Lưu lựa chọn mới, không được dựa vào việc đọc hay migration vừa thành công.
3. **Snapshot là điều kiện phát hiện cũ, không phải khóa bảo vệ mọi writer.** Nút Writer giả tạo một chuỗi khác trước lời gọi thay đổi; service trả conflict mà không đụng chuỗi mới. Recheck ngay trước set/remove làm hợp đồng của fixture một chủ rõ hơn, nhưng không loại bỏ khoảng tranh chấp giữa hai lời gọi hay trường hợp ABA. Vì vậy demo không tự quảng cáo một giao thức đa tab đã được chứng minh.

Đầu ra hoàn chỉnh phải gồm cả kết quả thao tác, trạng thái vừa đọc và hai khóa trong RAM. Ca lỗi remove vẫn hiển thị raw hết hạn còn nguyên; ca write-error vẫn giữ bản v1. Nếu chỉ nhìn nhãn schema mới trong đường thành công mà bỏ hai nhánh này, người học chưa kiểm chứng được sản phẩm mẫu.

## 6. Đọc kỹ phần cốt lõi

### 6.1. inspect không có tác dụng phụ

inspect nhận raw và time, trả phân loại. Hàm không biết kho nào đã cung cấp raw, không ghi lại timestamp, không đọc đồng hồ toàn cục. Vì vậy cùng một chuỗi và cùng một thời điểm cho cùng kết quả. candidate của legacy chỉ là chuỗi trong RAM; việc nó tồn tại không có nghĩa bản ghi đã được nâng.

[JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse) giải quyết việc chuyển văn bản JSON hợp lệ thành giá trị, không thực thi schema của ứng dụng. Mảng, null, schema dạng chuỗi, pageSize bằng 7 hoặc lifetime âm vẫn không hợp lệ theo ứng dụng. Ngược lại, schema 3 không bị ép vào validator của schema 2. Phân biệt unknown với malformed là điều bảo vệ dữ liệu khi người dùng mở lại một bản ứng dụng cũ.

### 6.2. open bắt lỗi provider trước cả thao tác

Một provider là hàm trả về giao diện kho. [Việc lấy localStorage](https://html.spec.whatwg.org/multipage/webstorage.html#dom-localstorage) cũng có thể thất bại theo điều kiện môi trường; vì vậy provider nằm trong try/catch, không chỉ setItem. Demo cho chọn lỗi provider, get, set, remove và clock một cách độc lập. Các tên lỗi trong mock là tín hiệu học tập, không phải mô phỏng đầy đủ mọi DOMException hoặc chính sách của trình duyệt.

Mỗi thao tác chụp now đúng một lần để phân loại theo một mốc nhất quán. Không lấy thời điểm A để kiểm tra còn hạn rồi lấy thời điểm B để quyết định migration có được phép hay không trong cùng một thao tác đồng bộ. Điều này không giải quyết đồng hồ ngoài trang thay đổi hay tranh chấp đa agent, nhưng làm hợp đồng đơn thao tác rõ ràng.

### 6.3. Tại sao prepare trả context đã mở

Các thao tác migrate, cleanup và save chia sẻ kiểm tra snapshot, đọc lại và phân loại trước thay đổi. context chứa cùng store và time đã được xác nhận. Kết quả chuẩn bị thành công giữ kind là opened và bổ sung seen. Nhánh gọi chỉ được truy cập store/seen sau kiểm tra kind, thay vì giả định rằng mọi kết quả helper đều chứa tài nguyên. Các kết quả conflict, blocked hoặc storage-error không đi tới thao tác thay đổi.

prepare không xóa invalid và không cố đoán schema tương lai. Nó cũng từ chối undefined: caller phải phân biệt chưa từng đọc với đã đọc thấy thiếu khóa, vốn có snapshot null. Nếu dùng null như mặc định cho cả hai trường hợp, UI có thể lưu khi chưa biết kho hiện tại có dữ liệu gì.

### 6.4. Ghi thành công khác với tồn tại bền vững

migrated/saved trong demo nghĩa là lời gọi setItem của mock đã hoàn tất mà không ném lỗi. removed nghĩa là removeItem của mock đã hoàn tất. Những nhãn đó không chứng nhận dữ liệu đã được ghi vật lý xuống ổ đĩa, tồn tại qua lần khởi động tiếp theo hay được bảo toàn trước quyết định của người dùng. Khi triển khai thật, văn bản giao diện phải phù hợp với mức bảo đảm của môi trường và mức quan trọng của dữ liệu.

Trong mock, lỗi ghi được tạo trước khi Map thay đổi nên có thể kiểm tra exact old bytes còn nguyên. Không dùng kết quả mock để chứng minh mọi storage adapter hoặc chuỗi nhiều thao tác của ứng dụng đều có khả năng rollback. Nếu cần thay nhiều khóa cùng nhau, thiết kế của bài không cung cấp giao dịch cho việc đó.

## 7. Ma trận chạy tay: một quyết định, một quan sát

| Ca | Thao tác | Quan sát cần thấy |
| --- | --- | --- |
| current | Đọc nhiều lần | Timestamp và raw không đổi |
| legacy | Đọc rồi nâng | Chỉ schema/data đổi, deadline không gia hạn |
| expired | Đọc trước rồi dọn | Đọc chưa xóa, dọn mới bỏ đúng khóa |
| unknown | Thử nâng, dọn, lưu | Cả ba bị chặn; chuỗi nguyên vẹn |
| broken | Thử dọn | Không xóa vì JSON hỏng không chứng minh đã hết hạn |
| clock | Đọc rồi lưu | clock-before-save và bị chặn |
| missing | Lưu lựa chọn mới | Tạo v2 mới theo now và TTL được chọn |
| expired + lỗi remove | Dọn | remove-error, dữ liệu mock vẫn còn |
| legacy + lỗi set | Nâng | write-error, raw v1 vẫn còn |
| current + writer giả | Lưu khi snapshot cũ | conflict, dữ liệu writer giả không bị ghi đè |
| current + lỗi provider | Đọc | storage-error ở stage provider |
| bất kỳ + lỗi clock | Đọc | clock-error, không tự sửa dữ liệu |

Nút Tiến hoặc Lùi luôn đọc lại sau khi thay mốc nên snapshot UI được cập nhật. Nút Writer giả thì cố ý không cập nhật snapshot UI, để lần thay đổi tiếp theo gặp conflict. Đây là hai mục đích khác nhau; không được kết luận rằng UI của ví dụ tự phát hiện thay đổi từ các tab thật. Không có storage event native nào được tạo trong demo.

Các nút không bị vô hiệu hóa theo trạng thái để người học có thể thử đường bị chặn. Chính lớp service mới là nơi thực thi hợp đồng, không phải vẻ ngoài của nút. Khi xây sản phẩm, có thể bổ sung disabled và giải thích trạng thái để giảm thao tác thừa, nhưng không thay bỏ kiểm tra ở tầng logic.

## 8. Kiểm thử công bố từ chính core đã lưu

Chạy đoạn sau sau script core, hoặc lấy script core trong HTML và chạy cùng đoạn này bằng Node. Hàm không dùng đồng hồ thật, không timer, không mạng và không Web Storage native. Mỗi ca có fixture riêng; không cộng dồn dữ liệu giữa các bài kiểm tra. Một assertion thất bại sẽ ném lỗi ngay tại nhãn tương ứng.


```javascript
function runChecks() {
  const L = globalThis.LifecycleLab;
  let count = 0;
  const ok = (condition, label) => {
    count++;
    if (!condition) throw new Error("FAIL " + count + ": " + label);
  };
  const rawOf = name => L.fixture(name).find(([key]) => key === L.KEY)?.[1] ?? null;
  const env = name => {
    let time = L.T0, fault = "none";
    const store = L.memory(L.fixture(name), () => fault);
    const service = L.createService(() => {
      if (fault === "provider") throw new Error("provider");
      return store;
    }, () => {
      if (fault === "clock") throw new Error("clock");
      return time;
    });
    return { store, service, setTime(value) { time = value; },
      setFault(value) { fault = value; } };
  };
  const current = rawOf("current");
  ok(L.inspect(current, L.T0).kind === "current", "v2 live");
  ok(L.inspect(current, L.T0 + 9999).kind === "current", "before deadline");
  ok(L.inspect(current, L.T0 + 10000).kind === "expired", "equal deadline");
  ok(L.inspect(current, L.T0 + 10001).kind === "expired", "after deadline");
  ok(L.inspect(current, L.T0 - 5001).kind === "clock-before-save", "clock rollback");
  ok(L.inspect(current, NaN).kind === "clock-error", "invalid clock");
  ok(L.inspect(null, L.T0).kind === "missing", "missing distinct");
  ok(L.inspect("null", L.T0).kind === "invalid", "JSON null not envelope");
  ok(L.inspect("[]", L.T0).kind === "invalid", "array not envelope");
  ok(L.inspect("{", L.T0).reason === "json", "parse error");
  ok(L.inspect("x".repeat(L.MAX_RAW + 1), L.T0).reason === "raw-size-or-type", "size guard");
  const legacy = L.inspect(rawOf("legacy"), L.T0);
  ok(legacy.kind === "legacy", "legacy recognized");
  const next = JSON.parse(legacy.candidate);
  ok(next.schema === 2 && next.data.layout === "list", "explicit mapping");
  ok(next.data.pageSize === 6, "new field default");
  ok(next.savedAt === legacy.record.savedAt, "savedAt preserved");
  ok(next.expiresAt === legacy.record.expiresAt, "deadline preserved");
  ok(L.inspect(rawOf("unknown"), L.T0).kind === "unsupported", "future before TTL");
  const invalid = JSON.parse(current); invalid.data.pageSize = 7;
  ok(L.inspect(JSON.stringify(invalid), L.T0).kind === "invalid", "domain check");
  invalid.data.pageSize = 6; invalid.extra = true;
  ok(L.inspect(JSON.stringify(invalid), L.T0).kind === "invalid", "exact known schema");
  delete invalid.extra; invalid.expiresAt = invalid.savedAt;
  ok(L.inspect(JSON.stringify(invalid), L.T0).kind === "invalid", "positive lifetime");
  invalid.expiresAt = invalid.savedAt + L.MAX_TTL + 1;
  ok(L.inspect(JSON.stringify(invalid), L.T0).kind === "invalid", "bounded lifetime");
  const a = env("legacy"), old = a.service.read().raw;
  ok(a.service.read().kind === "legacy", "read no migration");
  ok(a.store.getItem(L.KEY) === old, "read keeps exact old bytes");
  ok(a.service.migrate(old).kind === "migrated", "explicit migration");
  ok(a.service.read().kind === "current", "migrated readable");
  ok(a.service.migrate(old).kind === "conflict", "stale snapshot");
  ok(a.service.migrate(a.service.read().raw).kind === "blocked", "v2 not migrated again");
  ok(a.store.getItem(L.OTHER) === "giữ nguyên", "migration keeps other key");
  const b = env("expired"), expired = b.service.read().raw;
  ok(b.service.cleanup(expired).kind === "removed", "cleanup expired");
  ok(b.service.read().kind === "missing", "cleanup absent");
  ok(b.store.getItem(L.OTHER) === "giữ nguyên", "cleanup keeps other key");
  ok(b.service.cleanup(null).kind === "blocked", "nothing to clean");
  const c = env("unknown"), unknown = c.service.read().raw;
  ok(c.service.cleanup(unknown).kind === "blocked", "unknown not cleaned");
  ok(c.service.migrate(unknown).kind === "blocked", "unknown not migrated");
  ok(c.service.save({ layout: "grid", pageSize: 6 }, 10000, unknown).kind === "blocked", "unknown not overwritten");
  ok(c.store.getItem(L.KEY) === unknown, "future bytes preserved");
  const d = env("broken"), broken = d.service.read().raw;
  ok(d.service.cleanup(broken).kind === "blocked", "invalid not removed");
  ok(d.store.getItem(L.KEY) === broken, "invalid bytes preserved");
  const e = env("legacy"), eraw = e.service.read().raw;
  e.setFault("set");
  ok(e.service.migrate(eraw).kind === "write-error", "migration write error");
  e.setFault("none");
  ok(e.store.getItem(L.KEY) === eraw, "mock failed write leaves v1");
  const f = env("expired"), fraw = f.service.read().raw;
  f.setFault("remove");
  ok(f.service.cleanup(fraw).kind === "remove-error", "remove failure");
  f.setFault("none");
  ok(f.store.getItem(L.KEY) === fraw, "failed cleanup keeps bytes");
  const g = env("missing"), data = { layout: "list", pageSize: 12 };
  ok(g.service.save(data, 10000, undefined).kind === "no-snapshot", "must read first");
  ok(g.service.save(data, 10000, null).kind === "saved", "explicit new save");
  const saved = g.service.read();
  ok(saved.kind === "current" && saved.record.savedAt === L.T0, "new timestamp");
  ok(saved.record.expiresAt === L.T0 + 10000, "new TTL");
  ok(g.service.save(data, 0, saved.raw).kind === "invalid-input", "reject zero TTL");
  ok(g.service.save(data, 60001, saved.raw).kind === "invalid-input", "reject excessive TTL");
  ok(g.service.cleanup(saved.raw).kind === "blocked", "live not cleaned");
  g.setTime(L.T0 + 10000);
  ok(g.service.read().kind === "expired", "lazy expiry");
  ok(g.store.getItem(L.KEY) === saved.raw, "expiry is not physical cleanup");
  const h = env("current"), hraw = h.service.read().raw;
  h.store.setItem(L.KEY, rawOf("legacy"));
  ok(h.service.save(data, 10000, hraw).kind === "conflict", "other writer snapshot");
  ok(h.store.getItem(L.KEY) === rawOf("legacy"), "conflict preserves new raw");
  h.setFault("provider");
  ok(h.service.read().stage === "provider", "provider failure");
  h.setFault("get");
  ok(h.service.read().stage === "get", "read failure");
  h.setFault("clock");
  ok(h.service.read().kind === "clock-error", "throwing clock");
  h.setFault("none"); h.setTime(-1);
  ok(h.service.read().kind === "clock-error", "negative clock");
  const i = env("clock"), iraw = i.service.read().raw;
  ok(i.service.cleanup(iraw).kind === "blocked", "clock rollback no cleanup");
  ok(i.service.save(data, 10000, iraw).kind === "blocked", "clock rollback no overwrite");
  ok(i.store.getItem(L.KEY) === iraw, "clock rollback preserves bytes");
  return { assertions: count, status: "PASS" };
}
console.log(runChecks());
```

### 8.1. Bằng chứng đã chạy khi soạn

Core và code kiểm thử được trích lại từ chính Markdown đã lưu, chạy bằng Node v24.24.0: bộ công bố báo 60 assertions PASS; cả năm lời giải thực thi PASS. Thêm 91 assertions hữu hạn kiểm kiểu/schema, thời gian, provider, recheck conflict, lifetime/TTL, một lần lấy clock và bảo toàn dữ liệu đều PASS. UI/event shim kiểm 28 assertions PASS, bao gồm snapshot cũ, nhãn lỗi, giới hạn đồng hồ và log. Bộ chặn native storage/network của shim ghi nhận 0 lần truy cập. Bốn đơn vị JS/script biên dịch được, hai JSON mẫu parse được và cả sáu fenced blocks đóng đủ.

Native browser, storage persistence, quota thật, scheduler đa tab, storage event, CSS/rendering, keyboard và AT: **NOT_TESTED**. Bằng chứng ở trên chỉ áp dụng cho fixture và môi trường đã nêu, không phải báo cáo kiểm thử Web Storage thật.

### 8.2. Kết quả được phép kết luận

Bộ kiểm thử chứng minh những quan hệ có trong core và mock: chuyển đổi giữ deadline, đúng mốc là expired, đọc không ghi, unsupported/invalid không bị xóa, lỗi mock không tạo nhãn thành công, snapshot cũ bị chặn trong thứ tự chạy được dựng. Nó không chứng minh quota thật, durability, phân vùng lưu trữ, storage event, thứ tự scheduler đa tab hoặc chính sách xóa dữ liệu của trình duyệt.

Giao diện được kiểm bằng shim chỉ có thể cho bằng chứng về nhánh event, textContent và giá trị snapshot mà shim thể hiện. Khả năng nhìn thấy focus, đọc thông báo của công nghệ hỗ trợ, thao tác bàn phím và render CSS cần môi trường trình duyệt thực. Không lấy HTML có label và aria-live làm bằng chứng rằng đã kiểm thử khả năng tiếp cận.

### 8.3. Những assertion nên có trước khi tin migration

Một migration không chỉ cần assertion cho schema mới. Cần giữ raw cũ để đối chiếu khi write lỗi; kiểm tra expiresAt không đổi; chạy lại trên v2 để bảo đảm không nâng lần nữa; đưa schema tương lai vào để bảo đảm không hạ cấp; và giữ một khóa không thuộc lớp quản lý để phát hiện xóa quá rộng. Một ảnh UI ghi “thành công” không thay thế các assertion này.

Chạy migration hai lần không nhất thiết phải trả cùng nhãn. Trong bài, lần đầu migrated, lần sau blocked vì bản ghi đã current. Tính an toàn nằm ở việc lần sau không tiếp tục biến đổi hoặc gia hạn, không phải việc mọi lần đều báo migrated. Nếu API sản phẩm chọn trả already-current, đó là quyết định đặt tên khác có thể kiểm thử tương tự.

### 8.4. Kiểm chứng độc lập ở Phase 2

Từ chính các khối mã đã lưu, lượt rà soát độc lập trên Node v24.24.0 chạy lại **60 assertions công bố**, toàn bộ năm lời giải và kiểm cú pháp **bốn đơn vị JavaScript/script**, cùng hai mẫu JSON: PASS. Thêm **119 assertions** kiểm schema/thời gian/TTL, snapshot, provider và bảo toàn đúng khóa; **44 assertions DOM/event-shim** kiểm đường thao tác UI, nhãn lỗi, hai biên đồng hồ và giới hạn log: PASS. Các bộ chặn ghi nhận **0 lần** truy cập storage native hoặc primitive mạng.

Kiểm tra giới hạn cũng dựng một thứ tự writer giả thay dữ liệu sau recheck và một thứ tự A → B → A. Kết quả xác nhận điều bài đã cảnh báo: so chuỗi không phải compare-and-swap và không bảo đảm phát hiện mọi thay đổi. Đây là kiểm chứng hợp đồng mô hình, không phải chạy hai tab thật hay mô phỏng scheduler trình duyệt.

Toàn bộ sáu fenced blocks gốc, kể cả HTML/core và lời giải, được giữ byte-exact khi nâng cấu trúc bài. Nguồn HTML/ECMAScript và High Resolution Time được đối chiếu độc lập; các ngưỡng TTL và quy tắc bảo toàn vẫn là chính sách ứng dụng mẫu. Native browser, storage/persistence/quota, storage event, scheduler đa tab, CSS/rendering, keyboard và AT tiếp tục **NOT_TESTED**.

## 9. Những đánh đổi khi đưa ý tưởng vào ứng dụng

### 9.1. Lazy expiry và cleanup chủ động

Kiểm tra hạn khi đọc là lazy expiry: không cần một timer sống mãi nhưng dữ liệu hết hạn có thể còn chiếm chỗ cho đến khi có thao tác dọn. Cleanup theo lịch có thể giảm dữ liệu cũ, nhưng timer trong trang có thể bị trì hoãn khi trang nền hoặc không chạy khi trang đóng. Vì vậy không dùng lịch dọn như điều kiện duy nhất quyết định bản ghi được dùng.

Với một tập khóa đã biết và nhỏ, có thể xây danh mục quyền sở hữu chính xác để dọn từng khóa. Không mở rộng bằng cách quét và xóa toàn bộ origin dựa trên một tiền tố quá chung. Nếu danh mục lớn hoặc cần chỉ mục theo thời hạn, đó là yêu cầu dữ liệu khác; cần chọn cơ chế lưu phù hợp thay vì giả định mọi vấn đề đều nên giải bằng chuỗi Web Storage.

### 9.2. Không tự động biến lỗi thành mặc định đã lưu

Tầng UI có thể hiển thị mặc định tạm nếu dữ liệu missing hoặc không dùng được. Nhưng mặc định hiển thị và mặc định đã ghi là hai việc khác. Nếu lần đọc bị SecurityError mà caller coi như missing rồi set lại, ứng dụng vừa che mất lỗi vừa có nguy cơ thay dữ liệu khi môi trường hoạt động lại. Hãy giữ status riêng với giá trị dùng để render.

Trong bài, invalid/unsupported không có nút xóa phục hồi. Đây là lựa chọn bảo toàn cho bài học, không có nghĩa ứng dụng không bao giờ được giúp người dùng bỏ dữ liệu lỗi. Một quy trình phục hồi hợp lý phải nói rõ phạm vi, dữ liệu nào mất, hành động có thể hoàn tác hay không và sự đồng ý cho chính hành động ấy. Không viết một nhánh “catch thì clear” để thay cho thiết kế đó.

### 9.3. Migration theo chuỗi phiên bản

Nếu hỗ trợ nhiều phiên bản, có thể xây các bước v1 sang v2, v2 sang v3 và kiểm tra đầu ra sau từng bước. Chỉ ghi bản cuối khi toàn bộ chuỗi thành công, và phải có chính sách rõ nếu phiên bản nguồn không nằm trong tập hỗ trợ. Không chạy vòng lặp không giới hạn dựa vào schema nhận được. Với bài này chỉ có một bước hữu hạn; đó là lý do dùng một ánh xạ tường minh dễ xem xét hơn một registry tổng quát.

Cũng cần quyết định migration có giữ lại những trường cũ nào. Không sao chép object toàn bộ rồi phủ vài field nếu điều đó vô tình duy trì dữ liệu thừa. Ở đây output được dựng từ đúng các field đã xác nhận. Trường mới pageSize nhận một giá trị mặc định được giải thích trong hợp đồng, không phải lựa chọn ngẫu nhiên để validator im lỗi.

### 9.4. Cleanup và quyền riêng tư

Xóa raw trong mock chỉ chứng minh Map không còn mục đó. Xóa khóa trong một kho thực cũng không tự chứng minh mọi bản sao, log, bản xuất hay bản sao lưu đã biến mất. Tránh ghi raw vào hệ thống telemetry và tránh giữ bản backup vô hạn khi mục tiêu là giảm lưu giữ. Nhật ký demo chỉ giữ tối đa tám tên kết quả, không sao chép toàn bộ raw vào một lịch sử tăng mãi.

Không lưu token, mật khẩu hay dữ liệu nhạy cảm trong bài tập. Một TTL ngắn không làm vị trí lưu tùy ý trở nên thích hợp cho bí mật. Dữ liệu mà người dùng không muốn lưu không nên được lưu chỉ vì ứng dụng có cơ chế dọn sau đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Cứ tải lại là deadline xa hơn | Read gộp migration hoặc save với now + ttl | Đọc thuần; migration giữ timestamp; save mới được gia hạn |
| Bản ghi còn hiệu lực đúng mốc expiry | Dùng now lớn hơn expiresAt | Thống nhất now lớn hơn hoặc bằng là expired |
| Schema mới bị xóa vì có trường expiresAt cũ | Áp hợp đồng v2 cho dữ liệu chưa hiểu | Nhận schema trước; unsupported được bảo toàn |
| JSON.parse không lỗi nhưng UI sai | Chỉ kiểm ngữ pháp | Kiểm field, kiểu, miền và bất biến thời gian |
| Lỗi đọc được báo như chưa có dữ liệu | Catch trả null cho mọi lỗi | Giữ storage-error, missing là getItem trả null thật |
| Dọn cache làm mất tùy chọn khác | Dùng clear hoặc xóa hàng loạt không có quyền sở hữu | Chỉ removeItem đúng hằng KEY đã được phép |
| Nâng phiên bản hết hạn làm nó sống lại | Migration tạo timestamp mới | Phân loại expired trước legacy; không nâng dữ liệu hết hạn |
| Kho bị ghi đè sau writer giả | UI dùng snapshot cũ mà không so raw | Trả conflict, đọc lại và để caller quyết định tiếp |
| Tự tin rằng recheck giải quyết đa tab | Nhầm hai lời gọi đồng bộ với transaction | Nêu rõ không có CAS, thiết kế phối hợp riêng khi cần |
| Dữ liệu bị đổi khi đồng hồ lùi | Tự ép savedAt về now hoặc xóa theo suy đoán | Báo clock-before-save, giữ nguyên raw |
| Ghi lỗi nhưng UI báo đã lưu | Hiển thị thành công trước setItem hoặc nuốt ngoại lệ | Chỉ saved/migrated sau lời gọi không ném lỗi |
| Mã dùng undefined thay missing | Không phân biệt chưa đọc với không có khóa | Snapshot null chỉ đến từ lần đọc thiếu khóa; undefined bị chặn |

## Bài thực hành

Mỗi bài chỉ dùng core, dữ liệu tổng hợp nhỏ và mock trong trang. Không thay provider bằng kho native, không tăng số khóa hoặc dữ liệu lớn. Làm từng bài trên một fixture mới; đọc đề trước rồi mới mở phần đối chiếu.

### Bài 1. Còn đúng một mili giây

Lấy raw của fixture current. Tại T0 + 9999, T0 + 10000 và T0 + 10001, hãy ghi ba kết quả. Sau đó chứng minh bản thân inspect không sửa raw. Tiêu chí đạt: đúng thứ tự current/expired/expired và chuỗi nguồn giống hệt ban đầu.

### Bài 2. Migration không mua thêm thời gian

Tạo service cho fixture legacy, đặt now là T0 + 9999 rồi migrate theo raw đã đọc. Đọc tại T0 + 10000. Tiêu chí đạt: migration thành công trước deadline, savedAt/expiresAt giữ nguyên, lần đọc tiếp là expired; khóa OTHER không đổi.

### Bài 3. Version tương lai phải sống sót qua cleanup

Dùng fixture unknown có trường expiresAt trông như đã cũ. Thử cleanup và save. Tiêu chí đạt: cả hai blocked, raw byte-exact không đổi; không thay schema hoặc gán expiry mới để làm ca thử vượt validator.

### Bài 4. Lỗi xóa không phải đã xóa

Dùng fixture expired với fault trả remove. Gọi cleanup, tắt lỗi, đọc lại. Tiêu chí đạt: remove-error, vẫn expired và raw còn nguyên. Đừng chỉ kiểm rằng chương trình không crash.

### Bài 5. Snapshot hợp lệ nhưng đã cũ

Đọc raw current, dùng writer giả của mock thay nó bằng raw legacy rồi gọi save với snapshot cũ. Tiêu chí đạt: conflict, raw mới của writer giả được bảo toàn, khóa OTHER giữ nguyên. Giải thích vì sao kết quả này vẫn không chứng minh an toàn với mọi tranh chấp đa tab thật.

<details>
<summary>Mở lời giải và điểm cần giải thích cho Bài 1–5</summary>

Các hàm dưới đây chạy sau core; mỗi lời giải khởi tạo dữ liệu riêng. Chúng trả true khi mọi điều kiện của bài đạt, và ném lỗi nếu một điều kiện sai. Không có tác dụng phụ ra ngoài các Map vừa tạo.


```javascript
function practiceAnswers() {
  const L = globalThis.LifecycleLab;
  const raw = name => L.fixture(name).find(([key]) => key === L.KEY)[1];
  const assert = (condition, name) => { if (!condition) throw new Error(name); };
  const results = [];
  { // Bài 1
    const source = raw("current"), original = source;
    assert(L.inspect(source, L.T0 + 9999).kind === "current", "1a");
    assert(L.inspect(source, L.T0 + 10000).kind === "expired", "1b");
    assert(L.inspect(source, L.T0 + 10001).kind === "expired", "1c");
    assert(source === original, "1d"); results.push(true);
  }
  { // Bài 2
    let time = L.T0 + 9999;
    const store = L.memory(L.fixture("legacy"));
    const service = L.createService(() => store, () => time);
    const before = service.read();
    assert(service.migrate(before.raw).kind === "migrated", "2a");
    const after = service.read();
    assert(after.record.savedAt === before.record.savedAt, "2b");
    assert(after.record.expiresAt === before.record.expiresAt, "2c");
    time++;
    assert(service.read().kind === "expired", "2d");
    assert(store.getItem(L.OTHER) === "giữ nguyên", "2e"); results.push(true);
  }
  { // Bài 3
    const store = L.memory(L.fixture("unknown"));
    const service = L.createService(() => store, () => L.T0);
    const before = service.read().raw;
    assert(service.cleanup(before).kind === "blocked", "3a");
    assert(service.save({ layout: "grid", pageSize: 6 }, 10000, before).kind === "blocked", "3b");
    assert(store.getItem(L.KEY) === before, "3c"); results.push(true);
  }
  { // Bài 4
    let fault = "remove";
    const store = L.memory(L.fixture("expired"), () => fault);
    const service = L.createService(() => store, () => L.T0);
    const before = service.read().raw;
    assert(service.cleanup(before).kind === "remove-error", "4a");
    fault = "none";
    assert(service.read().kind === "expired", "4b");
    assert(store.getItem(L.KEY) === before, "4c"); results.push(true);
  }
  { // Bài 5
    const store = L.memory(L.fixture("current"));
    const service = L.createService(() => store, () => L.T0);
    const oldSnapshot = service.read().raw;
    const replacement = raw("legacy"); store.setItem(L.KEY, replacement);
    assert(service.save({ layout: "list", pageSize: 12 }, 10000, oldSnapshot).kind === "conflict", "5a");
    assert(store.getItem(L.KEY) === replacement, "5b");
    assert(store.getItem(L.OTHER) === "giữ nguyên", "5c"); results.push(true);
  }
  return results;
}
console.log(practiceAnswers());
```

Bài 1 kiểm mốc biên và tính thuần. Bài 2 kiểm ý nghĩa nghiệp vụ của migration chứ không chỉ schema. Bài 3 phân biệt “chưa hiểu” với “được phép xóa”. Bài 4 giữ lại sự thật về thất bại. Bài 5 chỉ dựng một thứ tự thay đổi trước lời gọi save; nó không tạo hai agent cạnh tranh trong khoảng giữa recheck và setItem. Vì vậy không thể suy ra một giao thức đa tab đã được chứng minh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dữ liệu parse được vẫn có thể bị phân loại invalid?
2. Khác nhau giữa đọc ra expired và cleanup trả removed là gì?
3. Khi nâng schema 1 còn hai giây, tại sao không tự cho nó sống thêm TTL mặc định?
4. Vì sao schema 3 có một expiresAt nhỏ vẫn không bị dọn trong bài?
5. Snapshot null khác snapshot undefined thế nào, và xung đột raw có giải quyết toàn bộ đa tab không?
6. Có thể dùng TTL cục bộ để quyết định một quyền quan trọng đã hết hạn hay chưa không?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. Parser xác nhận cú pháp JSON, không xác nhận envelope, kiểu, miền pageSize, trường bắt buộc hay bất biến thời gian. Validator ứng dụng xử lý phần sau.
2. expired là kết quả không còn áp dụng data theo thời điểm xét; raw có thể còn trong kho. removed là thao tác dọn đúng khóa đã hoàn tất trong mock. Không nhầm nhãn sau với chứng nhận xóa mọi bản sao trong môi trường thật.
3. Đổi định dạng không phải hành động mới tạo dữ liệu. Gia hạn khi migration làm thay đổi chính sách lưu giữ mà người gọi không yêu cầu; hãy giữ savedAt/expiresAt.
4. Mã chỉ hiểu hợp đồng schema 1/2. Tên trường quen thuộc trong schema chưa biết không cho phép áp dụng đơn vị và quy tắc biên cũ, nên bảo toàn toàn bộ raw.
5. null đến từ getItem xác nhận chưa có khóa; undefined nghĩa là caller chưa có snapshot hợp lệ. So raw giúp bắt một số stale update, không phải CAS/giao dịch; vẫn có tranh chấp và trường hợp chuỗi đổi rồi quay lại y hệt.
6. Không. Đồng hồ và dữ liệu phía máy khách không phải nguồn có thẩm quyền cho quyết định đó. TTL ở đây phục vụ tùy chọn giao diện và vệ sinh dữ liệu, còn quyền quan trọng cần xác minh từ cơ chế thích hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Đọc được schema 1/2; schema 3 trả unsupported và raw giữ nguyên sau các lệnh bị chặn.
- [ ] Validator kiểm cấu trúc, kiểu, miền giá trị và ràng buộc timestamp sau JSON.parse.
- [ ] Kiểm T0 + 9999 còn hạn, T0 + 10000 hết hạn; inspect không tự xóa ở cả hai mốc.
- [ ] Migration giữ savedAt và expiresAt, không gọi đồng hồ để gia hạn.
- [ ] Read không ghi hoặc xóa; việc thay đổi có kết quả riêng để UI thông báo.
- [ ] Missing, invalid, unsupported, clock lỗi và kho lỗi không bị nhập thành một trạng thái.
- [ ] Cleanup chỉ được phép trên khóa sở hữu chính xác và schema đã hiểu, đang expired.
- [ ] Snapshot null được phân biệt với chưa đọc; stale raw dẫn đến conflict.
- [ ] Có ca stale snapshot trả conflict và giải thích riêng hai giới hạn sau recheck/ABA, không gọi đó là transaction.
- [ ] Lỗi set/remove không tạo nhãn thành công; khóa khác luôn có assertion bảo toàn.
- [ ] Không có secret, tracking, mạng, native storage hoặc dữ liệu người dùng trong fixture.
- [ ] Bằng chứng Node/mock/shim tách khỏi browser, persistence, quota, keyboard và AT chưa kiểm.

## Tổng kết

Đặt phiên bản cho dữ liệu là cam kết hiểu một cấu trúc, không phải chỉ thêm trường schema. Đặt hạn là quyết định có được áp dụng dữ liệu tại một mốc xét, không phải lời hứa kho sẽ tự xóa đúng giờ. Cleanup là một thao tác có quyền sở hữu và điều kiện riêng, không phải cách bắt mọi lỗi cho ứng dụng im tiếng.

Một thiết kế nhỏ nhưng tường minh có thể giữ ba việc ấy độc lập: inspect phân loại, migrate chuyển đổi có giới hạn mà không gia hạn, cleanup chỉ bỏ đúng khóa đã xác nhận hết hạn. Khi chưa hiểu version, thời gian hoặc lỗi kho, lựa chọn an toàn của bài là báo đúng trạng thái và giữ nguyên dữ liệu. Chính khả năng nói “chưa đủ điều kiện thay đổi” làm lớp lưu trữ đáng tin hơn một helper luôn trả mặc định và luôn báo thành công.

## Tài liệu tham khảo

Các nguồn sơ cấp sau được đối chiếu ngày 17-12-2026. Envelope, giới hạn 1024 code unit/60 giây và chính sách giữ raw là thiết kế riêng của bài, không phải quy định của các tiêu chuẩn.

- [HTML Standard: Storage interface](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface): hợp đồng getItem/setItem/removeItem và trường hợp lỗi; bài dùng mock với phạm vi nhỏ hơn.
- [HTML Standard: Web storage introduction](https://html.spec.whatwg.org/multipage/webstorage.html): shared state và giới hạn giả định khóa; cơ sở để không gọi recheck là transaction.
- [HTML Standard: localStorage getter](https://html.spec.whatwg.org/multipage/webstorage.html#dom-localstorage): việc lấy kho cũng có thể thất bại theo điều kiện môi trường.
- [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): parse cú pháp JSON và kết quả giá trị, không thay validator ứng dụng.
- [ECMAScript: JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify): tuần tự hóa record hiện tại được dựng tường minh.
- [ECMAScript: Date.now](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-date.now): mốc thời gian hiện tại; demo tiêm clock để kiểm biên có thể lặp lại.
- [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): kiểm số nguyên có thể biểu diễn an toàn cho timestamp và schema của bài.
- [High Resolution Time: monotonic clock](https://www.w3.org/TR/hr-time-3/#clocks): phân biệt clock đo khoảng thời gian với deadline epoch cần tồn tại qua vòng đời trang.

