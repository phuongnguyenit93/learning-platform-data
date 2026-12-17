# Phối hợp Cache API với IndexedDB cho metadata và chính sách hết hạn

> **Trọng tâm bài học:** Tách nơi giữ nội dung khỏi nơi giữ quyết định được phép dùng nội dung, rồi thiết kế cho tình huống hai nơi không còn khớp nhau. **Nguyên tắc cốt lõi:** Một body tồn tại chưa đủ để phục vụ; một metadata được ghi xong chưa tạo ra giao dịch chung với Cache API, nên đường đọc và phục hồi phải tự bảo vệ hợp đồng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân chia trách nhiệm giữa cặp Request–Response trong Cache API và metadata có cấu trúc trong IndexedDB.
2. Thiết kế khóa body theo phiên bản bất biến cùng metadata trỏ đến đúng phiên bản đó.
3. Giải thích các trạng thái lệch giữa hai kho, không gọi `Promise.all()` là giao dịch nguyên tử.
4. Kiểm tra schema, danh tính, thời gian và phiên bản ở điểm phục vụ, kể cả sau một lần chờ bất đồng bộ.
5. Viết kế hoạch dọn bản mồ côi có phạm vi, có xác nhận và có kết quả từng mục, bảo toàn dữ liệu không thuộc tính năng.
6. Đọc kết quả kiểm thử đúng mức: mô hình RAM chứng minh chính sách ứng dụng, không chứng minh IndexedDB, CacheStorage hay lưu trữ bền vững của trình duyệt.

## 1. Bài toán: có nội dung, nhưng có được dùng không?

Một trang giới thiệu bài học muốn cho người đọc xem một thẻ nội dung công khai khi không cần tải lại. Nội dung của thẻ là phần có thể biểu diễn thành Response. Quyết định nó còn phù hợp lại cần thêm dữ kiện: schema nào, bản nội dung nào, được ghi lúc nào và hết hạn ở mốc nào.

Chỉ giữ Response có thể khiến ứng dụng thiếu một nơi thuận tiện để tìm theo thời hạn hoặc quản lý trạng thái của nhiều mục. Chỉ giữ metadata cũng không giúp tái tạo byte của nội dung khi body đã mất. Hai kho giải quyết hai phần khác nhau của cùng một lời hứa trên giao diện.

Ở bài này, lời hứa được cố ý viết hẹp:

- Chỉ thẻ tổng hợp, công khai, có đúng một định danh `card`.
- Chỉ hai nội dung A/B do bài cung cấp; không có tài khoản, token xác thực hoặc dữ liệu người dùng.
- Body và metadata phải cùng chỉ đến một revision trước khi trả HIT.
- Đến đúng `expiresAt` là không được dùng theo chính sách của lab.
- Hết hạn không đồng nghĩa đã bị xóa; không tìm thấy không đồng nghĩa lỗi đọc.
- Thất bại ở một kho không được che bằng câu “đã lưu thành công cả hai”.

Đây là một thiết kế chính sách học tập, không phải một bộ thư viện cache dùng chung. Các số 5, 10, 20 là nhịp đồng hồ giả, không phải khuyến nghị TTL cho tài nguyên thực.

### 1.1. Đầu ra cần nhìn thấy

Sau một lần cập nhật A thành B, metadata trỏ sang body mới, còn body A có thể vẫn tồn tại. Bản A khi đó là một bản **mồ côi** đối với con trỏ hiện tại, chứ không tự trở thành lỗi bảo mật hoặc dữ liệu có quyền xóa ngay.

Nếu ghi body B thành công nhưng commit metadata thất bại, giao diện phải thấy:

1. Con trỏ cũ còn nguyên trong mô hình.
2. Bản B đã tồn tại nhưng chưa được công bố.
3. Đường đọc vẫn dựa vào con trỏ đã chốt, không tự chọn body có số lớn nhất.
4. Bản chưa được trỏ đến có thể được xem xét dọn nếu đạt tuổi body tối thiểu và có xác nhận riêng.

Nếu body đang được metadata trỏ đến không còn, đường đọc trả MISS_BODY. Nó không dùng một body khác chỉ vì cùng có tiền tố tên.

### 1.2. Vì sao không cần bật mạng để học bài này?

Điểm khó nằm ở thứ tự, trạng thái và quyền sở hữu. Có thể tạo chính xác các kết cục đó bằng hai cổng RAM độc lập: một cổng giữ body, một cổng giữ metadata. Mô hình có cổng dừng bằng tay để quan sát trạng thái ở giữa, không dùng timer hoặc tệp lớn.

Không cần gửi yêu cầu, mở cơ sở dữ liệu hay xem cache của một website thật. Nếu thay adapter mô phỏng bằng API native, phạm vi kiểm chứng thay đổi hoàn toàn và cần một bộ kiểm thử tích hợp riêng.

## 2. Bản đồ từ nền tảng sang kiến trúc

### 2.1. Cache API giữ gì, IndexedDB giữ gì?

Cache API có mô hình lưu cặp yêu cầu và phản hồi. Cache do script quản lý khác HTTP cache của trình duyệt; chính sách hết hạn theo ứng dụng phải được thiết kế rõ. Không nên suy rằng đổi script hoặc thêm một timestamp sẽ tự làm mục cũ biến mất. Đây là phần hành vi nền tảng cần phân biệt với TTL riêng của lab. [W3C Service Workers: Cache lifetimes](https://w3c.github.io/ServiceWorker/#cache-lifetimes).

IndexedDB phù hợp cho metadata có cấu trúc và chỉ mục. Một transaction có phạm vi object store trong database; thành công của một request chưa đủ để xác nhận transaction đã hoàn tất. Adapter metadata cần giao kết quả tại `complete`, đồng thời xử lý `abort`. [W3C IndexedDB: transactions](https://w3c.github.io/IndexedDB/#transaction-concept), [transaction lifecycle và complete](https://w3c.github.io/IndexedDB/#transaction-lifecycle).

Từ hai hợp đồng riêng này, bài **suy ra quyết định kiến trúc**: không có transaction của IndexedDB nào nhận thêm một thao tác Cache API vào phạm vi của nó. Thiết kế phải chấp nhận khoảng lệch giữa hai thao tác, thay vì gắn nhãn “atomic” cho toàn bộ chuỗi.

| Thành phần | Câu hỏi nó trả lời trong thiết kế | Không chứng minh |
| --- | --- | --- |
| Body store | Có đúng nội dung của phiên bản được hỏi không? | Còn hạn hoặc đã được công bố |
| Metadata store | Phiên bản nào được chọn, theo schema và deadline nào? | Body còn tồn tại ở thời điểm đọc |
| Repository | Hai phần có đủ điều kiện để giao cho view không? | Không có mất dữ liệu trong mọi sự cố |
| Controller | Kết quả này còn thuộc lần thao tác đang hiển thị không? | Công việc cũ đã được hủy ở tầng lưu trữ |

### 2.2. Metadata không chỉ là `cachedAt`

Một bản ghi mẫu có tám field:

```json
{
  "schema": 1,
  "owner": "metadata-lab",
  "id": "card",
  "key": "body:1",
  "revision": 1,
  "storedAt": 1000,
  "expiresAt": 1010,
  "public": true
}
```

`schema` là phiên bản hợp đồng metadata. `revision` là phiên bản nội dung trong lab. Hai giá trị này không thay thế nhau: có thể đổi nội dung nhiều lần mà schema vẫn là 1.

`key` không phải tên cache. Nó là khóa cụ thể của body trong cổng body. Trong một adapter native, một khóa như vậy phải được ánh xạ có kiểm soát thành Request phù hợp. Bài không cung cấp adapter gọi mạng hoặc ánh xạ đầu vào tùy ý thành URL.

`owner` là nhãn trách nhiệm trong mô hình, không phải cơ chế xác thực. Một chuỗi ghi owner không biến nội dung không tin cậy thành đáng tin hoặc tạo quyền truy cập mới.

`public` là điều kiện tiếp nhận của fixture. Trong sản phẩm thật, việc nội dung được phép lưu phải xuất phát từ hợp đồng đáng tin của tính năng, không do một trường tự khai báo từ nguồn bất kỳ quyết định.

### 2.3. Hạn dùng của ứng dụng khác tuổi HTTP

Lab dùng `now < expiresAt`. Đây là một luật cố định dễ kiểm thử. Nó không tính Age, freshness lifetime hoặc revalidation của HTTP. RFC 9111 có mô hình riêng cho các câu hỏi đó; không đổi nhãn “TTL” rồi xem phép trừ hai timestamp là bản sao đầy đủ của HTTP cache. [RFC 9111: freshness](https://www.rfc-editor.org/rfc/rfc9111.html#name-freshness).

Một đồng hồ có thể lùi, metadata có thể đến từ phiên bản ứng dụng khác, dữ liệu cục bộ có thể thiếu. Vì thế, đường đọc cần một kết quả rõ khi dữ kiện thời gian không dùng được. Lab từ chối khi `now < storedAt`, không tự sửa timestamp thành thời điểm hiện tại.

### 2.4. Cùng origin không có nghĩa cùng giao dịch

Việc cả hai API cùng thuộc hệ thống lưu trữ của nền tảng không tạo ra lời hứa cập nhật chung. Storage Standard mô tả các endpoint và ranh giới lưu trữ; khả năng truy cập, quota và việc dữ liệu còn hay mất vẫn cần được coi là điều kiện có thể thay đổi. [WHATWG Storage: model](https://storage.spec.whatwg.org/#model).

Không dùng một kết quả `estimate()` để hứa lần ghi sau sẽ thành công. Không gọi persistence để thay cho backup. Bài không yêu cầu hoặc dò quyền lưu trữ, không suy đoán chế độ duyệt từ lỗi.

## 3. Chọn chiến lược công bố trước khi chọn thứ tự `await`

### 3.1. Khóa body bất biến, con trỏ metadata thay đổi

Nếu mỗi lần cập nhật đều ghi đè cùng body key rồi mới sửa metadata, người đọc có thể gặp body mới đi cùng metadata cũ. Lab chọn một cách dễ phân tích hơn:

1. Dựng snapshot đầu vào đã hợp lệ.
2. Cấp một body key mới, chỉ dùng một lần trong vòng đời lab.
3. Ghi body mới, không ghi đè body cũ.
4. Commit metadata trỏ đến body mới, với điều kiện metadata trước đó chưa đổi.
5. Không dọn body cũ trong đường lưu.

Bước 4 là điểm công bố theo chính sách. Nó không làm các bước trước trở thành transaction chung. Nếu bước 4 thất bại thì body mới có thể thành mồ côi, còn con trỏ cũ vẫn là điểm bắt đầu cho đường đọc.

Số revision trong demo bị giới hạn 1–8 để fixture hữu hạn. Việc một số bị bỏ qua sau ghi thất bại là bình thường: revision không phải số lượng bản ghi còn sống. Giới hạn này là chính sách RAM, không phải giới hạn Cache API.

### 3.2. Vì sao không dùng `Promise.all()` để “lưu đồng thời”?

`Promise.all()` tổng hợp kết quả Promise, không cung cấp rollback cho các tác dụng phụ đã xảy ra. Nếu một nhánh reject, nhánh còn lại không được tự hoàn tác chỉ vì Promise tổng hợp đã reject.

Khi body phải tồn tại trước lúc metadata công bố con trỏ, chạy hai thao tác đồng thời còn phá thứ tự cần thiết. Tiết kiệm một lần chờ không đáng để làm mất điểm công bố.

### 3.3. So sánh lại metadata có tác dụng đến đâu?

Một lượt đọc làm ba bước: đọc metadata M1, đọc body được M1 chỉ đến, đọc metadata M2. Chỉ khi hai metadata khớp, body đúng revision và deadline còn hợp lệ ở cuối, lab mới trả HIT.

Cách này phát hiện một số thay đổi giữa các bước. Nó **không** tạo snapshot nguyên tử qua hai API, không loại bỏ mọi lịch nhiều tab và không chứng minh body không thể mất ngay sau đó. Khi có nhiều nơi ghi thật, cần quy ước phối hợp writer và bất biến khóa bất biến; không lấy hai lần đọc bằng nhau làm bằng chứng khóa toàn hệ thống.

### 3.4. Thiếu dữ liệu là một đầu ra bình thường

| Mã lab | Ý nghĩa | View được phép làm |
| --- | --- | --- |
| HIT | Cặp hợp lệ tại checkpoint trả kết quả | Hiện nội dung tổng hợp |
| MISS_META | Không có con trỏ | Hiện chưa có bản dùng được |
| MISS_BODY | Có metadata nhưng thiếu body tương ứng | Giải thích cần tạo lại bản công khai |
| INVALID_META | Không hiểu metadata hoặc nó sai hợp đồng | Không phục vụ, không tự ghi đè |
| INCONSISTENT | Body không phù hợp con trỏ | Không dùng body gần giống |
| EXPIRED | Đã tới deadline | Không phục vụ theo luật lab |
| CLOCK_RANGE | Đồng hồ đang trước storedAt | Không tự gia hạn |
| CHANGED | Metadata đổi giữa lượt đọc | Cho người học thử lại chủ động |
| READ_FAILED | Cổng đọc lỗi | Không gọi là cache miss |

Không mã nào khẳng định dữ liệu trên thiết bị thật đã được xóa vật lý. Demo chỉ có Map trong RAM.

## 4. Ví dụ hoàn chỉnh: hai kho RAM, một quyết định phục vụ

### 4.1. Cách chạy và phạm vi

Lưu toàn bộ HTML sau vào một trang học tập riêng. Không dán mã vào DevTools của website có dữ liệu thật. Trang không tải thư viện, không đăng ký service worker, không gọi `fetch`, `caches`, `indexedDB`, cookie hoặc Web Storage.

- **Đọc** chạy chính sách M1 → body → M2.
- **Lưu B** ghi một body mới rồi công bố metadata.
- **+5 nhịp** chỉ đổi đồng hồ giả; có thể bấm trong lúc một cổng đang chờ.
- **Giữ cổng kế tiếp** đặt checkpoint; **Xem snapshot** cập nhật quan sát sau khi các Promise đã nhường lượt; **Cho cổng tiếp tục** giải phóng checkpoint.
- **Lập kế hoạch dọn** chỉ đưa ra các body hợp lệ không được trỏ tới và có tuổi từ createdAt ít nhất 5 nhịp.
- **Xác nhận dọn kế hoạch** chỉ xóa các khóa đã liệt kê trong kế hoạch RAM đó.
- **Tạo lab mới** bỏ view cũ và tạo các Map mới, không xóa kho trình duyệt.

Mỗi preset bắt đầu từ một thế giới riêng. Không cộng dồn dữ liệu giữa các preset để suy ra hành vi nền tảng.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Body và metadata: lab RAM</title>
<style>
  body { font: 16px/1.5 system-ui; max-width: 66rem; margin: 2rem auto; padding: 0 1rem; }
  button, select { font: inherit; margin: .25rem; padding: .4rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f3f5f7; padding: 1rem; }
  .notice { border-left: .3rem solid #356; padding: .6rem; }
</style>
<h1>Hai kho độc lập, không có transaction chung</h1>
<p class="notice">Mô phỏng RAM. Không đọc hoặc ghi storage, cache, database hay mạng thật.</p>
<label>Preset <select id="preset">
  <option value="fresh">Cặp còn hạn</option>
  <option value="expired">Cặp hết hạn</option>
  <option value="missing-body">Mất body</option>
  <option value="no-meta">Mất metadata</option>
  <option value="bad-meta">Schema metadata chưa hiểu</option>
  <option value="bad-body">Body không khớp hợp đồng</option>
  <option value="orphan">Có thêm bản mồ côi</option>
  <option value="clock-back">Đồng hồ lùi</option>
</select></label>
<button id="reset">Tạo lab mới</button>
<div>
  <button id="read">Đọc</button><button id="save">Lưu B, TTL 10</button>
  <button id="tick">+5 nhịp</button><button id="plan">Lập kế hoạch dọn</button>
  <button id="clean">Xác nhận dọn kế hoạch</button>
</div>
<label>Cổng <select id="stage">
  <option>body.put</option><option>meta.commit</option>
  <option>body.get</option><option>meta.get</option>
  <option>body.list</option><option>body.delete:1</option>
  <option>body.delete:2</option>
</select></label>
<button id="hold">Giữ cổng kế tiếp</button>
<button id="release">Cho cổng tiếp tục</button>
<button id="fail">Cho cổng lỗi lần tới</button>
<button id="peek">Xem snapshot</button>
<p id="status" role="status" aria-live="polite">Sẵn sàng.</p>
<pre id="result" aria-label="Kết quả thao tác"></pre>
<pre id="state" aria-label="Snapshot hai kho RAM"></pre>
<script>
"use strict";
globalThis.metadataLab = (() => {
  const OWNER = "metadata-lab";
  const TEXT = Object.freeze({ A: "The cong khai A", B: "The cong khai B" });
  const PRESETS = new Set([
    "fresh", "expired", "missing-body", "no-meta", "bad-meta",
    "bad-body", "orphan", "clock-back"
  ]);
  const copy = value => value == null ? null : { ...value };
  const stamp = value => JSON.stringify(value ?? null);
  const integer = n => Number.isSafeInteger(n) && n >= 0;
  const ownedKey = key => typeof key === "string" && /^body:[1-8]$/.test(key);
  const fields = (o, count) => o !== null && typeof o === "object" &&
    !Array.isArray(o) && Object.keys(o).length === count;
  function validMeta(m) {
    return fields(m, 8) && m.schema === 1 && m.owner === OWNER &&
      m.id === "card" && m.public === true && ownedKey(m.key) &&
      Number.isInteger(m.revision) && m.revision >= 1 && m.revision <= 8 &&
      m.key === "body:" + m.revision && integer(m.storedAt) &&
      integer(m.expiresAt) && m.expiresAt > m.storedAt &&
      m.expiresAt - m.storedAt <= 20;
  }
  function validBody(b) {
    return fields(b, 7) && b.owner === OWNER && b.public === true &&
      ownedKey(b.key) && Number.isInteger(b.revision) && b.key === "body:" + b.revision &&
      Object.hasOwn(TEXT, b.code) && b.text === TEXT[b.code] &&
      integer(b.createdAt);
  }
  function timeCode(m, now) {
    if (!integer(now) || now < m.storedAt) return "CLOCK_RANGE";
    return now >= m.expiresAt ? "EXPIRED" : "FRESH";
  }
  function makeLab(preset = "fresh") {
    if (!PRESETS.has(preset)) throw new TypeError("Preset khong hop le");
    let now = 1000, serial = 1, busy = false, fault = null;
    let holdStage = null, gate = null, savedPlan = null, planSerial = 0;
    const calls = [];
    const body = new Map();
    const metadata = new Map();
    function bodyRecord(revision, code, at) {
      return { owner: OWNER, key: "body:" + revision, revision,
        code, text: TEXT[code], createdAt: at, public: true };
    }
    function metaRecord(revision, at, ttl) {
      return { schema: 1, owner: OWNER, id: "card", key: "body:" + revision,
        revision, storedAt: at, expiresAt: at + ttl, public: true };
    }
    body.set("body:1", bodyRecord(1, "A", 1000));
    metadata.set("card", metaRecord(1, 1000, 10));
    body.set("other:asset", { owner: "other-feature", text: "Giu nguyen" });
    metadata.set("other:record", { owner: "other-feature", value: "Giu nguyen" });
    if (preset === "expired") now = 1010;
    if (preset === "missing-body") body.delete("body:1");
    if (preset === "no-meta") metadata.delete("card");
    if (preset === "bad-meta") metadata.set("card", { ...metadata.get("card"), schema: 9 });
    if (preset === "bad-body") body.set("body:1", { ...body.get("body:1"), text: "Khong khop" });
    if (preset === "orphan") { body.set("body:2", bodyRecord(2, "B", 990)); serial = 2; }
    if (preset === "clock-back") now = 999;
    function stageAllowed(s) {
      return ["meta.get", "body.get", "body.put", "meta.commit", "body.list"].includes(s) ||
        /^body.delete:[1-8]$/.test(s);
    }
    async function io(stage, action) {
      calls.push(stage);
      if (holdStage === stage) {
        holdStage = null;
        await new Promise(resolve => { gate = { stage, resolve }; });
        gate = null;
      }
      if (fault === stage) { fault = null; throw new Error(stage); }
      return action();
    }
    const metaGet = () => io("meta.get", () => copy(metadata.get("card")));
    async function perform(work) {
      if (busy) return { code: "BUSY" };
      busy = true;
      try { return await work(); }
      finally { busy = false; }
    }
    async function read() {
      return perform(async () => {
        try {
          const first = await metaGet();
          if (first === null) return { code: "MISS_META" };
          if (!validMeta(first)) return { code: "INVALID_META" };
          const initialTime = timeCode(first, now);
          if (initialTime !== "FRESH") return { code: initialTime };
          const value = await io("body.get", () => copy(body.get(first.key)));
          if (value === null) return { code: "MISS_BODY", key: first.key };
          if (!validBody(value) || value.key !== first.key ||
              value.revision !== first.revision || value.createdAt !== first.storedAt) {
            return { code: "INCONSISTENT" };
          }
          const last = await metaGet();
          if (stamp(first) !== stamp(last)) return { code: "CHANGED" };
          const finalTime = timeCode(first, now);
          if (finalTime !== "FRESH") return { code: finalTime };
          return { code: "HIT", text: value.text, revision: first.revision,
            expiresAt: first.expiresAt, observedAt: now };
        } catch (error) {
          return { code: "READ_FAILED", stage: error.message };
        }
      });
    }
    async function save(code = "B", ttl = 10) {
      return perform(async () => {
        if (!Object.hasOwn(TEXT, code) || ![5, 10, 20].includes(ttl)) {
          return { code: "INVALID_INPUT" };
        }
        let stage = "meta.get", key = null;
        try {
          const before = await metaGet();
          if (before !== null && !validMeta(before)) return { code: "INVALID_META" };
          if (!integer(now)) return { code: "CLOCK_RANGE" };
          if (before && now < before.storedAt) return { code: "CLOCK_RANGE" };
          if (serial >= 8) return { code: "LAB_LIMIT" };
          const revision = ++serial;
          const at = now;
          const candidate = bodyRecord(revision, code, at);
          const next = metaRecord(revision, at, ttl);
          key = candidate.key;
          stage = "body.put";
          await io(stage, () => {
            if (body.has(key)) throw new Error("IMMUTABLE_KEY_EXISTS");
            body.set(key, copy(candidate));
          });
          const beforePublishTime = timeCode(next, now);
          if (beforePublishTime !== "FRESH") {
            return { code: "UNPUBLISHED_TIME", reason: beforePublishTime, orphanKey: key };
          }
          stage = "meta.commit";
          const committed = await io(stage, () => {
            if (stamp(metadata.get("card")) !== stamp(before)) return false;
            metadata.set("card", copy(next));
            return true;
          });
          if (!committed) return { code: "CONFLICT", orphanKey: key };
          const finalTime = timeCode(next, now);
          return { code: finalTime === "FRESH" ? "PUBLISHED" : "PUBLISHED_NOT_FRESH",
            revision, key, persistedInMock: true, time: finalTime };
        } catch (error) {
          return { code: stage === "meta.get" ? "META_READ_FAILED" :
            stage === "body.put" ? "BODY_FAILED" : "META_FAILED",
            stage: error.message, possibleOrphan: stage === "meta.commit" ? key : null };
        }
      });
    }
    async function plan() {
      return perform(async () => {
        savedPlan = null;
        try {
          const m = await metaGet();
          if (m !== null && !validMeta(m)) return { code: "INVALID_META" };
          const rows = await io("body.list", () => [...body].map(([key, b]) => [key, copy(b)]));
          const candidates = rows.filter(([key, b]) => validBody(b) && key === b.key &&
            key !== m?.key && now >= b.createdAt && now - b.createdAt >= 5);
          savedPlan = { token: ++planSerial, at: now, metaStamp: stamp(m),
            entries: new Map(candidates.map(([key, b]) => [key, stamp(b)])) };
          return { code: "PLAN", token: savedPlan.token, at: now,
            validThrough: now + 3, keys: [...savedPlan.entries.keys()] };
        } catch (error) { return { code: "PLAN_FAILED", stage: error.message }; }
      });
    }
    async function clean(token, selected, confirmed = false) {
      return perform(async () => {
        const p = savedPlan;
        if (!p || token !== p.token) return { code: "NO_PLAN" };
        if (confirmed !== true) return { code: "NEED_CONFIRM" };
        if (!Array.isArray(selected) || selected.length === 0 || selected.length > 8 ||
            new Set(selected).size !== selected.length ||
            selected.some(key => !p.entries.has(key))) return { code: "INVALID_SELECTION" };
        savedPlan = null;
        if (now < p.at || now > p.at + 3) return { code: "STALE_PLAN" };
        const removed = [], failed = [], skipped = [];
        for (const key of selected) {
          try {
            const current = await metaGet();
            if (stamp(current) !== p.metaStamp || current?.key === key) {
              return { code: "CLEANUP_STOPPED", removed, failed, skipped, next: key };
            }
            const decision = await io("body.delete:" + key.slice(5), () => {
              if (now < p.at || now > p.at + 3) return "STALE_PLAN";
              const value = body.get(key);
              if (!validBody(value) || stamp(value) !== p.entries.get(key)) return "SKIPPED";
              return body.delete(key) ? "REMOVED" : "SKIPPED";
            });
            if (decision === "STALE_PLAN") {
              return { code: "CLEANUP_STOPPED", reason: decision, removed, failed, skipped, next: key };
            }
            (decision === "REMOVED" ? removed : skipped).push(key);
          } catch (error) { failed.push({ key, stage: error.message }); }
        }
        return { code: failed.length || skipped.length ? "CLEANUP_PARTIAL" : "CLEANED",
          removed, failed, skipped };
      });
    }
    function inspect() {
      return { now, busy, pending: gate?.stage ?? null, armed: holdStage, fault,
        body: [...body].map(([key, value]) => [key, copy(value)]),
        metadata: [...metadata].map(([key, value]) => [key, copy(value)]),
        calls: [...calls], planToken: savedPlan?.token ?? null };
    }
    function tick(delta = 5) {
      if (!Number.isInteger(delta) || Math.abs(delta) > 30 || now + delta < 0 || now + delta > 2000) {
        throw new RangeError("Buoc dong ho ngoai lab");
      }
      now += delta;
      return now;
    }
    function hold(stage) {
      if (!stageAllowed(stage) || gate || holdStage) return false;
      holdStage = stage;
      return true;
    }
    function failNext(stage) {
      if (!stageAllowed(stage) || fault) return false;
      fault = stage;
      return true;
    }
    function release() {
      if (!gate) return false;
      gate.resolve();
      return true;
    }
    // Chỉ phục vụ fixture/kiểm thử, không phải API dữ liệu của sản phẩm.
    function fixture(action) {
      if (action === "drop-current-body") body.delete(metadata.get("card")?.key);
      else if (action === "remove-meta") metadata.delete("card");
      else if (action === "corrupt-meta") metadata.set("card", { schema: 9 });
      else if (action === "repoint") {
        const revision = ++serial;
        if (revision > 8) throw new RangeError("Het revision lab");
        body.set("body:" + revision, bodyRecord(revision, "B", now));
        metadata.set("card", metaRecord(revision, now, 10));
      } else if (action === "alter-orphan") {
        const b = body.get("body:2");
        if (b) body.set("body:2", { ...b, createdAt: b.createdAt + 1 });
      } else throw new TypeError("Fixture khong hop le");
    }
    return Object.freeze({ read, save, plan, clean, inspect, tick, hold,
      release, failNext, fixture });
  }
  return Object.freeze({ makeLab, TEXT, validMeta, validBody, timeCode });
})();
</script>
<script>
"use strict";
(() => {
  const $ = id => document.getElementById(id);
  let lab, generation = 0, activePlan = null;
  function paint() { $("state").textContent = JSON.stringify(lab.inspect(), null, 2); }
  function note(text) { $("status").textContent = text; paint(); }
  async function act(work) {
    const owner = lab, mine = generation;
    note("Đang chạy trên RAM. Có thể xem trạng thái cổng hoặc tạo lab mới.");
    const pending = work(owner);
    paint();
    try {
      const result = await pending;
      if (mine !== generation || owner !== lab) return;
      if (result.code === "PLAN") activePlan = result;
      else if (result.code !== "BUSY" && result.code !== "NEED_CONFIRM") activePlan = null;
      $("result").textContent = JSON.stringify(result, null, 2);
      note("Kết quả: " + result.code + ". Đây không phải biên nhận storage native.");
    } catch (error) {
      if (mine !== generation || owner !== lab) return;
      note("Lỗi của lab: " + error.message);
    }
  }
  function reset() {
    generation += 1;
    if (lab) lab.release();
    lab = metadataLab.makeLab($("preset").value);
    activePlan = null;
    $("result").textContent = "";
    note("Lab RAM mới. Không có tác động đến dữ liệu trình duyệt.");
  }
  $("reset").addEventListener("click", reset);
  $("read").addEventListener("click", () => act(x => x.read()));
  $("save").addEventListener("click", () => act(x => x.save("B", 10)));
  $("plan").addEventListener("click", () => act(x => x.plan()));
  $("clean").addEventListener("click", () => {
    if (!activePlan || activePlan.keys.length === 0) { note("Chưa có kế hoạch RAM có mục được chọn."); return; }
    const p = activePlan;
    act(x => x.clean(p.token, p.keys, true));
  });
  $("peek").addEventListener("click", () => note("Snapshot hiện tại của lab RAM."));
  $("tick").addEventListener("click", () => { lab.tick(5); note("Đồng hồ giả đã tăng 5 nhịp."); });
  $("hold").addEventListener("click", () => note(lab.hold($("stage").value) ?
    "Đã đặt checkpoint; bấm thao tác dùng cổng đó." : "Không đặt thêm checkpoint được."));
  $("release").addEventListener("click", () => note(lab.release() ?
    "Đã cho cổng tiếp tục." : "Chưa có cổng đang chờ."));
  $("fail").addEventListener("click", () => note(lab.failNext($("stage").value) ?
    "Đã đặt lỗi cho lần gọi cổng tới." : "Chưa đặt được lỗi mới."));
  reset();
})();
</script>
</html>
```

### 4.2. Ba quyết định thiết kế của case

**Một con trỏ có quyền công bố.** Danh mục body không được dùng như nguồn chọn “bản mới nhất”. Metadata hợp lệ là điểm bắt đầu; body không được trỏ tới chưa có quyền xuất hiện trên view. Nhờ vậy, lỗi commit metadata không vô tình công bố dữ liệu vừa ghi.

**Khóa mới cho mỗi snapshot, không ghi đè tại chỗ.** Body cũ tiếp tục tồn tại trong giai đoạn cập nhật. Cái giá là cần phát hiện và dọn bản mồ côi sau này; đổi lại, một reader cũ không tự đọc nhầm byte mới dưới cùng tên. Điều này chỉ đúng nếu mọi writer cùng tôn trọng bất biến khóa bất biến.

**Dọn là một lệnh riêng, có kế hoạch dùng một lần.** `plan()` không xóa. `clean()` kiểm token, tập khóa, xác nhận và tuổi kế hoạch trước thao tác. Mọi mục không thuộc kế hoạch, không hợp lệ hoặc không thuộc owner đều được giữ lại. Đây là chính sách hẹp của tính năng, không phải quyền kiểm soát mọi cache cùng origin.

### 4.3. Một vòng chạy đầu-cuối

Ở preset fresh:

1. Bấm Đọc: nhận HIT, revision 1, A, observedAt 1000, expiresAt 1010.
2. Bấm Lưu B: nhận PUBLISHED, revision 2. Metadata trỏ body:2; body:1 còn lại.
3. Bấm Đọc: nhận B, không phải A.
4. Bấm +5 nhịp rồi Lập kế hoạch dọn: body:1 đủ tuổi và không còn được trỏ tới.
5. Bấm Xác nhận dọn kế hoạch: chỉ body:1 được bỏ khỏi Map; body:2 và hai mục other còn nguyên.
6. Bấm +5 nhịp, rồi Đọc: nhận EXPIRED ở đúng mốc 1010. Body B vẫn có thể còn trong Map.

Kết quả EXPIRED ở bước 6 không phủ định thành công của lần ghi trước. Nó trả lời câu hỏi khác: tại thời điểm đọc mới, chính sách còn cho phép sử dụng hay không.

### 4.4. Quan sát điểm lệch giữa hai kho

Tạo lab fresh mới. Chọn cổng `meta.commit`, bấm Giữ cổng kế tiếp rồi Lưu B. Bấm Xem snapshot khi lượt lưu đang chờ. Khi pending hiện `meta.commit`, body:2 đã tồn tại nhưng metadata vẫn trỏ body:1.

Một lần Đọc khác trên cùng repository trả BUSY vì lab single-flight. Đó là cách lab hạn chế số lịch phải xét; nó không mô phỏng mọi context ngoài repository. Snapshot vẫn đủ để thấy hai kho lệch nhau trước công bố.

Bấm Cho cổng tiếp tục. Metadata mới được commit. Nếu muốn xem lỗi ở điểm này, đặt lỗi `meta.commit` trước khi cho cổng tiếp tục: kết quả META_FAILED, body:2 còn, metadata cũ còn. Lỗi được fixture phát trước mutation của chính cổng, không mô phỏng mọi dạng “đã commit nhưng không nhận được biên nhận” của I/O thực.

### 4.5. Sơ đồ quyền phục vụ và dọn

```mermaid
flowchart TD
  A[Nhận thao tác công khai tổng hợp] --> B{Đọc hay lưu?}
  B -->|Lưu| C[Snapshot và body key mới]
  C --> D[Ghi body bất biến]
  D --> E{Commit metadata khớp bản trước?}
  E -->|Có| F[Công bố con trỏ mới]
  E -->|Không hoặc lỗi| G[Giữ con trỏ cũ, có thể có orphan]
  B -->|Đọc| H[Đọc metadata M1]
  H --> I{Schema và hạn hợp lệ?}
  I -->|Không| J[Không phục vụ]
  I -->|Có| K[Đọc body đúng key và revision]
  K --> L[Đọc lại metadata M2]
  L --> M{M1 bằng M2 và còn hạn lúc cuối?}
  M -->|Có| N[HIT tại checkpoint]
  M -->|Không| J
  G --> O[Lập kế hoạch body mồ côi đạt tuổi tối thiểu]
  F --> O
  O --> P[Xác nhận đúng token và khóa]
  P --> Q[Kiểm lại rồi dọn từng mục]
  Q --> R[Báo removed, failed, skipped riêng]
```

## 5. Đọc core theo các ranh giới quan trọng

### 5.1. Snapshot đầu vào và bản ghi chỉ có field cần thiết

`save()` nhận code A/B và TTL thuộc enum. Nó không nhận một object tùy ý rồi lưu toàn bộ object đó. Các DTO được dựng mới từ field được phép, không chứa listener, view, quyền trong RAM hoặc lịch sử thao tác.

Metadata và body của lab đều phẳng nên `copy()` bằng spread đủ cho fixture. Không suy ra rằng spread là cách clone đúng cho mọi dữ liệu IndexedDB. Khi đưa object lồng, Blob hoặc graph vào thiết kế thật, phải xét cơ chế structured serialization và hợp đồng riêng của chúng.

Việc chọn dữ liệu tối thiểu làm giảm cả dữ liệu cần giữ lẫn số trường phải giải thích khi dọn. Đó là quyết định sản phẩm bên cạnh quyết định kỹ thuật. [W3C Privacy Principles: data minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

### 5.2. Body thành công, metadata thất bại

`body.put` và `meta.commit` có hai nhãn cổng độc lập. Khi cổng metadata lỗi, `possibleOrphan` chỉ ra khóa vừa tạo trong lab. Nó không tự chạy một thao tác bù không được quan sát, vì thao tác bù cũng có thể thất bại.

Không rollback metadata về bản cũ sau khi không chắc kết quả. Trong mô hình, commit failure được định nghĩa xảy ra trước mutation, nên biết rõ con trỏ cũ còn. Với một adapter thực có kết quả không xác định, repository cần phân loại riêng và đọc lại trạng thái; không được kế thừa sự chắc chắn từ fake.

Nếu cần vận hành có nhiều nguồn ghi, quy tắc cấp key không được chỉ là counter RAM. Bài dùng counter vì các thế giới mới tách rời hoàn toàn. Một counter reset khi mở trang mà tái dùng tên đang có sẽ phá bất biến, nên không được chép phần này thành bộ cấp khóa production.

### 5.3. Điều kiện so sánh và cập nhật ở metadata

Fake kiểm `stamp(current) === stamp(before)` ngay trong action của `meta.commit`. Trong một adapter IndexedDB, thao tác tương đương về ý định phải đọc, kiểm điều kiện và ghi trong cùng một transaction `readwrite` có scope phù hợp, rồi chờ kết cục transaction. Không tách thành một lần get xong, chờ công việc ngoài rồi mở transaction khác mà vẫn gọi đó là compare-and-set nguyên tử.

`stamp()` dùng JSON để so sánh DTO phẳng do lab dựng. Nó không phải hàm so sánh mọi giá trị JavaScript, không phải hash xác thực và không phát hiện mọi dạng sửa rồi khôi phục như cũ. Hợp đồng field cố định làm phạm vi của phép so sánh này có thể kiểm tra được.

### 5.4. Hết hạn trong lúc chờ là một ca riêng

Đọc metadata ở nhịp 1000 không cấp quyền dùng vô hạn cho kết quả sẽ đến sau. Core kiểm thời gian hai lần: trước đọc body và sau đọc lại metadata.

Thử giữ cổng body.get, bấm Đọc, tăng đồng hồ hai lần tới 1010, rồi giải phóng cổng. Kết quả phải là EXPIRED. Không dùng timestamp đầu lượt để trả HIT.

Lưu cũng có hai checkpoint thời gian. Nếu hết hạn trước khi gọi commit metadata, core trả UNPUBLISHED_TIME và để lại body chưa được công bố. Nếu hết hạn trong chính lúc commit đang chờ, con trỏ có thể đã được công bố nhưng bản đó không còn fresh khi nhận kết quả; mã PUBLISHED_NOT_FRESH nói rõ hai dữ kiện này.

Không có việc tự đặt `expiresAt = now + ttl` ở lần đọc lại. Làm vậy sẽ biến đọc thành gia hạn và khiến một bản cũ có thể sống mãi chỉ vì được xem thường xuyên.

### 5.5. HIT là bằng chứng tại checkpoint

Metadata M1 và M2 bằng nhau cùng body đúng revision cho phép lab trả HIT tại `observedAt`. Nó không cam kết dữ liệu đã được sao lưu, sẽ sống qua restart, hoặc có thể mở lại sau khi người dùng xóa dữ liệu.

Một adapter Cache API thật phải xét quyền sở hữu Response body. Đọc body có thể làm nó không dùng lại được; nếu cần vừa trả cho caller vừa ghi, cần xử lý clone theo đúng hợp đồng và giới hạn dữ liệu. Lab giữ chuỗi nhỏ nên không có body stream; không được dùng kết quả này để kết luận đã kiểm `bodyUsed`, lock hoặc clone native. [WHATWG Fetch: Body](https://fetch.spec.whatwg.org/#body-mixin).

### 5.6. Giao diện không sở hữu công việc cũ mãi mãi

`generation` và `owner` ở controller ngăn kết quả từ lab cũ vẽ vào lab mới. Khi tạo lại thế giới, cổng cũ được giải phóng để công việc cũ không bị treo trong fixture; các Map cũ vẫn riêng, không chạm Map mới.

Đây là bỏ quyền công bố UI, không phải API hủy ghi. Trong một ứng dụng thật, đóng view không tự chứng minh write đã bị hủy. Nếu thao tác đã commit, thông báo cuối đến muộn không làm dữ liệu quay về trước commit.

### 5.7. Vì sao BUSY không giải quyết nhiều tab?

`busy` nằm trong closure của đúng một repository. Nó chặn thao tác chồng trong lab đó. Tab khác, worker khác hoặc repository khác có thể có `busy` riêng.

Vì thế, lời giải “thêm cờ busy” chỉ phù hợp khi phạm vi một chủ đã được xác lập. Để có nhiều writer thật, thiết kế cần một giao thức phối hợp và cách xử lý kết nối/tab không còn đáp ứng. Bài không tuyên bố Map hay flag RAM thay thế transaction hoặc cơ chế phối hợp native.

## 6. Phục hồi và dọn dữ liệu theo bất biến

### 6.1. Phục hồi trước hết là không phục vụ sai

Một cơ chế phục hồi tốt không nhất thiết phải tự sửa mọi thứ. Ở lab:

- Metadata schema lạ: giữ nguyên, trả INVALID_META.
- Metadata thiếu: không tự chọn một body từ danh mục.
- Body thiếu: báo MISS_BODY; một lần Lưu B chủ động có thể tạo cặp mới.
- Body sai hợp đồng: không dùng, không âm thầm ghi đè.
- Metadata đổi giữa lượt đọc: trả CHANGED, không vòng lặp thử lại vô hạn.

Việc bỏ qua bản chưa hiểu bảo toàn cơ hội cho phiên bản ứng dụng phù hợp xử lý sau. Tự “chữa” bằng mặc định có thể làm mất dữ kiện cần điều tra hoặc ghi đè dữ liệu của phiên bản mới hơn.

### 6.2. Mồ côi không có nghĩa xóa theo tiền tố

`plan()` chỉ xem dữ liệu trong fixture và chỉ nhận body có hợp đồng hợp lệ, owner đúng, key khớp chính record, không được metadata đã đọc trỏ đến và có tuổi tính từ createdAt ít nhất 5 nhịp.

Mục `other:asset` không vào kế hoạch. Metadata `other:record` không bị chạm trong bất kỳ thao tác nào. Cả hai hiện trong snapshot để người học tự kiểm chứng việc bảo toàn, không phải để minh họa liệt kê kho thật.

Một body hỏng hoặc metadata không hiểu không được dọn tự động ở bài này. Từ chối dọn có thể để lại dung lượng chưa thu hồi, nhưng đó là đánh đổi rõ ràng tốt hơn xóa rộng khi không biết mình sở hữu gì.

### 6.3. Kế hoạch dọn có hạn dùng và dùng một lần

Kế hoạch công khai đưa token, danh sách khóa và các mốc thời gian, không đưa dấu vết nội bộ. Bản dấu vết của metadata cùng các body nằm trong closure, không tin bản stamp do caller gửi lên.

`clean()` từ chối:

- Token không còn đúng.
- Chưa xác nhận.
- Tập chọn rỗng, trùng, quá giới hạn hoặc chứa khóa ngoài kế hoạch.
- Đồng hồ lùi hoặc kế hoạch quá 3 nhịp.

Sau khi nhận một lệnh hợp lệ để thực hiện, kế hoạch bị tiêu thụ trước I/O. Một lỗi giữa chừng không làm token cũ trở thành quyền dọn lại vô thời hạn. Muốn thử tiếp phải xem trạng thái mới và lập kế hoạch mới.

### 6.4. Dọn từng mục không phải một transaction chung

Trong vòng dọn, lab đọc lại metadata trước mỗi khóa. Tại action xóa của fake, lab kiểm lại hạn kế hoạch sau chờ và chỉ xóa body khi dấu vết còn khớp. Nếu thời gian qua hạn trong cổng đang giữ, kết quả là CLEANUP_STOPPED với reason STALE_PLAN. Nếu một mục lỗi, kết quả giữ rõ `removed`, `failed`, `skipped`.

Một số mục đã xóa không tự quay lại vì mục sau lỗi. Đây là chủ ý: không ghi nhãn “rollback toàn bộ” khi hệ thống không có khả năng đó.

Các lần recheck giúp mô hình phát hiện một số thay đổi. Với API thật, khoảng giữa recheck metadata và xóa body vẫn cần phối hợp writer/reader nếu muốn điều kiện mạnh hơn. Ngưỡng tuổi body 5 nhịp không phải thời gian được quan sát từ lúc thành mồ côi: một body rất cũ có thể đủ điều kiện ngay sau khi đổi con trỏ. Nó không chứng minh reader cũ đã rời đi; triển khai thật cần cơ chế phối hợp hoặc theo dõi thời điểm ngừng tham chiếu nếu muốn một khoảng ân hạn như vậy.

### 6.5. Không tự khôi phục sau lựa chọn xóa của người dùng

Trong sản phẩm thật, nếu người dùng chủ động xóa dữ liệu hoặc rút lựa chọn lưu, không được dùng bản sao ở kho còn lại để lén dựng lại trạng thái đã bị yêu cầu bỏ. Hai kho không phải cái cớ giữ dữ liệu ngoài mong đợi.

Demo không có tài khoản hoặc cơ chế đồng bộ. Nút Tạo lab mới chỉ tạo thế giới RAM mới; nó không đại diện cho thao tác xóa tài khoản, đăng xuất hoặc dọn vật lý trên thiết bị.

## 7. Ma trận kiểm chứng hữu hạn

### 7.1. Các checkpoint cần thử

| Thiết lập | Hành động | Kết quả cần thấy |
| --- | --- | --- |
| fresh | read | HIT A, revision 1 |
| expired | read | EXPIRED, không gọi body.get |
| missing-body | read | MISS_BODY, không chọn body khác |
| no-meta | read | MISS_META |
| bad-meta | read/save/plan | INVALID_META; không tự xóa |
| bad-body | read | INCONSISTENT |
| clock-back | read/save | CLOCK_RANGE |
| fresh + fail body.put | save B | BODY_FAILED, metadata cũ |
| fresh + fail meta.commit | save B | META_FAILED, body mới có thể mồ côi |
| fresh + hold body.get | read, tick tới deadline, release | EXPIRED |
| fresh + hold meta.commit | save, tick tới deadline, release | PUBLISHED_NOT_FRESH |
| orphan | plan, clean chưa xác nhận | NEED_CONFIRM, body còn |
| orphan | plan, đổi metadata bằng fixture, clean | CLEANUP_STOPPED |
| orphan | plan, sửa body orphan bằng fixture, clean | CLEANUP_PARTIAL/skipped |
| orphan | plan, tick4, clean | STALE_PLAN |

Các phương thức `fixture()` chỉ để tạo lịch kiểm thử tổng hợp. Chúng không phải đường sửa dữ liệu của UI hoặc adapter sản phẩm.

### 7.2. Bộ kiểm thử công bố

Khối sau chạy sau script core của HTML. Nó không cần UI. Mỗi ca tạo một lab mới; kiểm thử không mở storage hoặc mạng.

```javascript
(async () => {
  const { makeLab, TEXT } = globalThis.metadataLab;
  let count = 0;
  function check(condition, label) {
    count += 1;
    if (!condition) throw new Error("FAIL " + count + ": " + label);
  }
  const meta = x => x.inspect().metadata.find(([key]) => key === "card")?.[1] ?? null;
  const has = (x, key) => x.inspect().body.some(([k]) => k === key);
  async function pending(x, stage) {
    for (let i = 0; i < 12 && x.inspect().pending !== stage; i += 1) await Promise.resolve();
    check(x.inspect().pending === stage, "toi checkpoint " + stage);
  }
  {
    const x = makeLab();
    const r = await x.read();
    check(r.code === "HIT", "fresh hit");
    check(r.text === TEXT.A && r.revision === 1, "dung noi dung va revision");
    check(r.observedAt === 1000 && r.expiresAt === 1010, "dung moc");
    const out = await x.save("B", 10);
    check(out.code === "PUBLISHED" && out.revision === 2, "con tro moi");
    check(has(x, "body:1") && has(x, "body:2"), "giu hai body sau publish");
    check(meta(x).key === "body:2", "metadata chon body moi");
    check((await x.read()).text === TEXT.B, "doc theo con tro");
    x.tick(5);
    const p = await x.plan();
    check(p.keys.join() === "body:1", "chi ban cu vao ke hoach");
    const done = await x.clean(p.token, p.keys, true);
    check(done.code === "CLEANED" && done.removed.join() === "body:1", "don dung khoa");
    check(!has(x, "body:1") && has(x, "body:2"), "giu ban dang duoc tro");
    check(has(x, "other:asset"), "giu body feature khac");
    check(x.inspect().metadata.some(([key]) => key === "other:record"), "giu metadata khac");
    check((await x.clean(p.token, p.keys, true)).code === "NO_PLAN", "token dung mot lan");
  }
  for (const [preset, code] of [
    ["expired", "EXPIRED"], ["missing-body", "MISS_BODY"],
    ["no-meta", "MISS_META"], ["bad-meta", "INVALID_META"],
    ["bad-body", "INCONSISTENT"], ["clock-back", "CLOCK_RANGE"]
  ]) check((await makeLab(preset).read()).code === code, "doc " + preset);
  {
    const x = makeLab("expired");
    await x.read();
    check(!x.inspect().calls.includes("body.get"), "het han khong doc body");
  }
  {
    const x = makeLab("bad-meta"), before = JSON.stringify(x.inspect().metadata);
    check((await x.save()).code === "INVALID_META", "khong ghi de schema la");
    check((await x.plan()).code === "INVALID_META", "khong don theo schema la");
    check(JSON.stringify(x.inspect().metadata) === before, "giu schema la nguyen ven");
  }
  {
    const x = makeLab();
    x.failNext("body.put");
    check((await x.save()).code === "BODY_FAILED", "loi body");
    check(meta(x).revision === 1 && !has(x, "body:2"), "khong publish khi body loi");
    check((await x.read()).text === TEXT.A, "ban cu van doc duoc");
  }
  {
    const x = makeLab();
    x.failNext("meta.commit");
    check((await x.save()).code === "META_FAILED", "loi metadata");
    check(meta(x).revision === 1 && has(x, "body:2"), "orphan khong thanh con tro");
    check((await x.read()).text === TEXT.A, "khong chon body co so lon hon");
  }
  {
    const x = makeLab();
    x.hold("body.get");
    const job = x.read(); await pending(x, "body.get");
    check((await x.save()).code === "BUSY", "single flight");
    x.tick(10); x.release();
    check((await job).code === "EXPIRED", "kiem han sau await");
  }
  {
    const x = makeLab();
    x.hold("body.get");
    const job = x.read(); await pending(x, "body.get");
    x.fixture("repoint"); x.release();
    check((await job).code === "CHANGED", "metadata doi giua doc");
  }
  {
    const x = makeLab();
    x.hold("body.put");
    const job = x.save("B", 5); await pending(x, "body.put");
    x.tick(5); x.release();
    check((await job).code === "UNPUBLISHED_TIME", "het han truoc publish");
    check(meta(x).revision === 1 && has(x, "body:2"), "giu con tro cu, co orphan");
  }
  {
    const x = makeLab();
    x.hold("meta.commit");
    const job = x.save("B", 5); await pending(x, "meta.commit");
    x.tick(5); x.release();
    const r = await job;
    check(r.code === "PUBLISHED_NOT_FRESH" && r.persistedInMock, "commit khac fresh");
    check((await x.read()).code === "EXPIRED", "khong phuc vu ban vua commit het han");
  }
  {
    const x = makeLab("orphan"), p = await x.plan();
    check(p.keys.join() === "body:2", "orphan cu du tuoi");
    check((await x.clean(p.token, p.keys, false)).code === "NEED_CONFIRM", "doi xac nhan");
    check((await x.clean(p.token, ["other:asset"], true)).code === "INVALID_SELECTION", "ngoai scope");
    check(has(x, "body:2"), "chua xac nhan khong xoa");
    x.tick(4);
    check((await x.clean(p.token, p.keys, true)).code === "STALE_PLAN", "ke hoach qua han");
    check(has(x, "body:2"), "qua han giu body");
  }
  {
    const x = makeLab("orphan"), p = await x.plan();
    x.fixture("repoint");
    check((await x.clean(p.token, p.keys, true)).code === "CLEANUP_STOPPED", "con tro doi thi dung");
    check(has(x, "body:2"), "khong don sau doi metadata");
  }
  {
    const x = makeLab("orphan"), p = await x.plan();
    x.fixture("alter-orphan");
    const r = await x.clean(p.token, p.keys, true);
    check(r.code === "CLEANUP_PARTIAL" && r.skipped.join() === "body:2", "body doi thi skip");
    check(has(x, "body:2"), "giu body da doi");
  }
  {
    const x = makeLab("orphan"), p = await x.plan();
    x.failNext("body.delete:2");
    const r = await x.clean(p.token, p.keys, true);
    check(r.code === "CLEANUP_PARTIAL" && r.failed.length === 1, "loi don duoc bao");
    check(has(x, "body:2") && has(x, "other:asset"), "loi khong xoa rong hon");
  }
  {
    const x = makeLab();
    x.failNext("meta.get");
    check((await x.read()).code === "READ_FAILED", "loi doc khac miss");
    check((await x.save("X", 10)).code === "INVALID_INPUT", "reject code la");
    check((await x.save("A", 0)).code === "INVALID_INPUT", "reject ttl la");
    check(meta(x).revision === 1, "input sai khong doi con tro");
  }
  {
    const x = makeLab("orphan"), p = await x.plan();
    x.hold("body.delete:2");
    const job = x.clean(p.token, p.keys, true); await pending(x, "body.delete:2");
    x.tick(4); x.release();
    const r = await job;
    check(r.code === "CLEANUP_STOPPED" && r.reason === "STALE_PLAN", "het han trong cong don");
    check(has(x, "body:2"), "kiem lai han sau cho truoc xoa RAM");
  }
  console.log("PASS", count, "assertions; khong mo kho hay mang native");
})();
```

Một assertion về metadata sau lỗi không đủ nếu bỏ mất body. Bộ test xem cả con trỏ, sự tồn tại body và khả năng đọc bản cũ. Tương tự, test dọn kiểm cả khóa mục tiêu và dữ liệu feature khác.

### 7.3. Giới hạn của bằng chứng

Bản mã đã lưu được kiểm bằng **Node v24.24.0**: bộ công bố **59 assertions PASS**, thêm **142 assertions logic/biên PASS**, **13 assertions trong cả năm lời giải PASS**, và **39 assertions DOM/event-shim PASS**. Tám đơn vị JavaScript/script compile; JSON parse PASS. Các bẫy truy cập cache, IndexedDB, Web Storage, cookie và primitive mạng đều không bị gọi. Đây là bằng chứng cho fixture và controller đã lưu, không phải một lần chạy trình duyệt native.

Các assertion trên kiểm chính sách với Promise và Map của lab. Chúng không kiểm:

- Event loop và transaction scheduling của IndexedDB native.
- Request matching, header guard, Response clone hoặc body stream trong Cache API native.
- Quota, eviction, restart, crash, ghi xuống đĩa hoặc tính bền vững.
- Nhiều tab/worker thực sự cùng ghi hoặc cùng dọn.
- Render CSS, bàn phím, screen reader và assistive technology.
- HTTP cache, CORS, revalidation, offline network hoặc service worker lifecycle.

Các vòng lặp của bộ test có giới hạn cố định; không lặp tới khi đầy quota, không tăng dữ liệu để đo áp lực tài nguyên. `pending()` chỉ chờ vài microtask của fixture, không dùng để suy đoán thời gian hoàn tất của nền tảng.

**Kiểm duyệt Phase 2 độc lập:** Mã trích từ chính Markdown được chạy lại trên Node v24.24.0: **59 assertions công bố PASS**, thêm **164 assertions logic/biên PASS**, **18 assertions UI/event-shim PASS** và **13 assertions của cả năm lời giải PASS**. Tám đơn vị JavaScript/script compile, JSON parse PASS; các bẫy truy cập API lưu trữ và primitive mạng đều có số lần gọi bằng 0. Các ca bổ sung kiểm riêng deadline trước/sau cổng chờ, metadata đổi giữa lượt đọc hoặc trước công bố, token bị thay thế, lựa chọn ngoài kế hoạch, dọn từng phần và bảo toàn khóa khác. Không cần sửa core; chín fenced blocks của bản trước được giữ nguyên byte.

Phần đối chiếu nguồn sơ cấp xác nhận phạm vi object store và mốc `complete` của IndexedDB, vòng đời cache do script quản lý, ranh giới endpoint của Storage, Body của Fetch và mô hình freshness của RFC 9111. Kết luận không có transaction chung giữa hai API là suy luận kiến trúc từ các phạm vi riêng này, không phải một phép thử native. UI shim chỉ kiểm thông điệp, trạng thái và việc bỏ kết quả thế hệ cũ; không kiểm render, bàn phím hoặc assistive technology.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| UI báo đã lưu khi chỉ body.put xong | Nhầm lưu nội dung với công bố con trỏ | Chờ kết cục metadata rồi đặt nhãn PUBLISHED |
| Metadata mới trỏ đến body chưa có | Chạy hai kho đồng thời không tôn trọng thứ tự | Ghi body mới trước, commit pointer sau |
| Promise tổng reject nên nghĩ mọi thứ đã rollback | Gán khả năng transaction cho Promise.all | Ghi rõ trạng thái từng kho và đường phục hồi |
| Reader thấy nội dung mới nhưng TTL cũ | Ghi đè body dưới key đang được trỏ tới | Dùng key bất biến mới cho snapshot mới |
| Có body số lớn nhất nên tự phục vụ nó | Danh mục body bị dùng thay metadata | Bắt đầu từ metadata hợp lệ, không đoán revision |
| Dữ liệu hết hạn trong lúc chờ vẫn hiện | Chỉ kiểm now ở đầu lượt | Kiểm hạn tại checkpoint giao dữ liệu |
| Mỗi lần đọc lại làm TTL tăng | Trộn kiểm hạn với gia hạn | Read không đổi storedAt/expiresAt |
| Cache read lỗi bị báo là không có dữ liệu | Gộp rejection với undefined/null | Phân loại READ_FAILED khác MISS_* |
| Schema lạ bị thay bằng mặc định | Fallback UI thành mutation ngầm | Giữ raw, từ chối sử dụng và ghi đè |
| Dọn theo tiền tố làm mất feature khác | Nhầm tên gần giống với quyền sở hữu | Kế hoạch exact-key và recheck DTO/owner |
| Mục đầu đã dọn nhưng mục sau lỗi, UI báo chưa làm gì | Chỉ giữ Boolean tổng | Trả removed/failed/skipped, không giả rollback |
| Reset view rồi kết quả cũ ghi vào view mới | Không có ownership UI | Generation guard, không diễn giải guard là hủy I/O |

## Bài thực hành

Mỗi bài dùng một `makeLab()` mới với fixture tổng hợp. Không nối các cổng vào CacheStorage hoặc IndexedDB thật, không đổi key thành URL của tài nguyên thật, không thêm dữ liệu riêng tư hoặc vòng lặp tải lớn. Làm đề trước, mở lời giải khi đã ghi dự đoán.

### Bài 1. Đã ghi body nhưng chưa công bố

Tạo lab fresh. Cho cổng meta.commit lỗi lần tới, lưu B rồi đọc lại. Viết một hàm trả ba thông tin: mã lưu, revision con trỏ và nội dung đọc. Thêm một assertion chứng minh body:2 tồn tại nhưng không được chọn.

**Tiêu chí:** không dùng “revision lớn nhất” làm thuật toán đọc, không xóa orphan trong lời giải.

### Bài 2. Kiểm đúng biên deadline sau chờ

Viết hàm thử đọc khi body.get đang được giữ. Một ca tăng 9 nhịp trước release, ca độc lập tăng 10 nhịp. Dự đoán hai mã trước khi chạy.

**Tiêu chí:** ca đầu HIT; ca sau EXPIRED. Không đổi expiresAt và không dùng sleep.

### Bài 3. Kế hoạch không cấp quyền cho khóa ngoài danh sách

Dùng preset orphan. Lập kế hoạch, thử dọn mảng gồm body:2 và other:asset, có xác nhận. Sau đó đối chiếu toàn bộ body snapshot.

**Tiêu chí:** INVALID_SELECTION, không có mục nào bị xóa; token vẫn có thể được dùng với tập đúng vì lệnh sai chưa bắt đầu I/O dọn.

### Bài 4. Dọn một phần có kết quả kiểm chứng được

Tạo lab orphan, lưu B để có thêm body cũ không còn được trỏ tới, tăng 5 nhịp rồi lập kế hoạch. Đặt lỗi body.delete:2 và dọn đúng danh sách.

**Tiêu chí:** body:1 được dọn, body:2 lỗi và còn, body:3 đang được trỏ tới còn, dữ liệu other còn. Kết quả không được gọi là rollback toàn bộ.

### Bài 5. Snapshot xem được không phải quyền sửa kho

Lấy `inspect()`, sửa các field của bản metadata và body trong snapshot, rồi đọc lại lab. Giải thích tại sao copy phẳng đủ ở đây và tại sao không đủ cho DTO lồng trong một bài toán khác.

**Tiêu chí:** đọc vẫn A/revision1; snapshot không làm thay đổi Map nội bộ. Không tự thêm object lồng vào core rồi cho rằng cùng bộ test đã bao phủ.

<details>
<summary>Mở lời giải tham khảo Bài 1–5</summary>

Các hàm sau chạy sau core. Chúng là một cách kiểm kết quả, không phải cách duy nhất. Tất cả đều dùng dữ liệu RAM mới.

```javascript
async function exercise1() {
  const x = metadataLab.makeLab();
  x.failNext("meta.commit");
  const saved = await x.save("B", 10);
  const pointer = x.inspect().metadata.find(([key]) => key === "card")[1];
  const read = await x.read();
  const orphanPresent = x.inspect().body.some(([key]) => key === "body:2");
  console.assert(saved.code === "META_FAILED");
  console.assert(pointer.revision === 1 && read.text === metadataLab.TEXT.A);
  console.assert(orphanPresent && read.revision !== 2);
  return { saveCode: saved.code, revision: pointer.revision, text: read.text };
}
```

Metadata là quyền chọn phiên bản; body:2 tồn tại không đủ thay đổi quyền đó. `META_FAILED` trong fixture biết commit chưa mutation, không suy rộng thành mọi lỗi I/O native.

```javascript
async function exercise2() {
  async function at(delta) {
    const x = metadataLab.makeLab();
    x.hold("body.get");
    const result = x.read();
    for (let i = 0; i < 12 && x.inspect().pending !== "body.get"; i += 1) {
      await Promise.resolve();
    }
    if (x.inspect().pending !== "body.get") throw new Error("Chua toi gate");
    x.tick(delta);
    x.release();
    return (await result).code;
  }
  const codes = [await at(9), await at(10)];
  console.assert(codes[0] === "HIT" && codes[1] === "EXPIRED");
  return codes;
}
```

Điều kiện là nhỏ hơn, không phải nhỏ hơn hoặc bằng. Kiểm sau chờ bảo vệ điểm công bố; kiểm ở đầu chỉ giúp tránh công việc không cần thiết.

```javascript
async function exercise3() {
  const x = metadataLab.makeLab("orphan");
  const p = await x.plan();
  const before = JSON.stringify(x.inspect().body);
  const invalid = await x.clean(p.token, ["body:2", "other:asset"], true);
  console.assert(invalid.code === "INVALID_SELECTION");
  console.assert(JSON.stringify(x.inspect().body) === before);
  const valid = await x.clean(p.token, ["body:2"], true);
  console.assert(valid.code === "CLEANED" && valid.removed.join() === "body:2");
  return [invalid.code, valid.code];
}
```

Lọc mảng đầu vào rồi tiếp tục dọn sẽ che lỗi phạm vi. Lab từ chối cả lệnh chọn sai trước khi có mutation.

```javascript
async function exercise4() {
  const x = metadataLab.makeLab("orphan");
  await x.save("B", 10);
  x.tick(5);
  const p = await x.plan();
  x.failNext("body.delete:2");
  const result = await x.clean(p.token, p.keys, true);
  const keys = x.inspect().body.map(([key]) => key);
  console.assert(result.code === "CLEANUP_PARTIAL");
  console.assert(result.removed.join() === "body:1" && result.failed[0].key === "body:2");
  console.assert(!keys.includes("body:1") && keys.includes("body:2"));
  console.assert(keys.includes("body:3") && keys.includes("other:asset"));
  return result;
}
```

Từng mục có kết cục riêng. Một lần dọn mới phải lập kế hoạch mới, không phát lại token cũ để giấu trạng thái dở.

```javascript
async function exercise5() {
  const x = metadataLab.makeLab();
  const view = x.inspect();
  view.metadata.find(([key]) => key === "card")[1].revision = 8;
  view.body.find(([key]) => key === "body:1")[1].text = "Da sua snapshot";
  const result = await x.read();
  console.assert(result.code === "HIT" && result.revision === 1);
  console.assert(result.text === metadataLab.TEXT.A);
  return result;
}
```

Các record fixture chỉ có primitive nên spread tách field đủ. Nếu field chứa object con, spread vẫn chia sẻ object con; cần hợp đồng snapshot khác. `inspect()` là cổng quan sát lab, không phải transaction hoặc handle native.

</details>

## Câu hỏi tự kiểm tra

1. Khi metadata commit lỗi sau body.put thành công, vì sao không tự đọc body có revision lớn nhất?
2. `Promise.all([cacheWrite, metadataWrite])` có thể chứng minh điều gì và không cung cấp điều gì?
3. Nếu bản ghi còn hạn lúc M1 nhưng hết hạn lúc đọc xong body, view được nhận mã nào?
4. Vì sao đọc M1 và M2 bằng nhau không phải một transaction qua hai API?
5. Một token kế hoạch còn đúng nhưng tập chọn chứa khóa other có đủ điều kiện dọn không?
6. Kết quả CLEANUP_PARTIAL nên giữ những dữ kiện nào để không biến lỗi thành lời hứa rollback?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Body chưa được metadata công bố có thể là kết quả dở hoặc không còn phù hợp. Chọn số lớn nhất bỏ qua điểm công bố và thời hạn của chính sách.
2. Nó cho biết các Promise đã fulfill nếu cả hai fulfill, hoặc có rejection theo hợp đồng Promise. Nó không hủy hay hoàn tác tự động các tác dụng phụ đã xảy ra và không tạo transaction chung.
3. EXPIRED theo luật lab. Hạn được kiểm lại ở checkpoint cuối; đọc không gia hạn.
4. Chúng là hai quan sát rời. Có thể có thay đổi giữa các bước hoặc sau checkpoint; cần bất biến khóa và phối hợp phù hợp nếu có nhiều writer.
5. Không. Lab trả INVALID_SELECTION trước mutation vì lựa chọn phải là tập con không trùng của danh sách đã xem.
6. Danh sách removed, failed và skipped, cùng trạng thái cần lập kế hoạch mới. Không tuyên bố các mục đã xóa đã quay lại hoặc byte đĩa đã được thu hồi.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ dữ liệu công khai tổng hợp được phép vào fixture; không có bí mật hoặc định danh người dùng.
- [ ] Phân biệt tên cache, body key, id tài nguyên, revision nội dung và schema metadata.
- [ ] Không có lời hứa transaction chung giữa Cache API với IndexedDB.
- [ ] Body key mới không ghi đè snapshot đang được metadata cũ tham chiếu.
- [ ] Adapter metadata chỉ báo thành công ở kết cục transaction phù hợp, không ở request success đơn lẻ.
- [ ] Đọc phân biệt missing, lỗi cổng, schema lạ, body sai, hết hạn và thay đổi giữa lượt.
- [ ] Hạn dùng được kiểm lại sau chờ; đọc không tự sửa storedAt hoặc expiresAt.
- [ ] Lỗi metadata sau ghi body có đầu ra orphan rõ, không tự chọn bản chưa công bố.
- [ ] Kế hoạch dọn chỉ chứa khóa hợp lệ thuộc owner, không được trỏ tới, đủ tuổi từ createdAt theo luật lab.
- [ ] Xác nhận, token, tập chọn và hạn kế hoạch đều được kiểm trước mutation.
- [ ] Dọn dở trả removed/failed/skipped; dữ liệu feature khác và schema chưa hiểu được bảo toàn.
- [ ] Bằng chứng Node/RAM/shim được tách khỏi mọi tuyên bố về browser, I/O, nhiều tab, HTTP hoặc assistive technology.

## Tổng kết

Phối hợp hai API không khó vì có hai tên hàm. Nó khó vì có hai phạm vi hoàn tất độc lập. Thiết kế cần một điểm công bố rõ, một đường đọc bảo thủ và một đường phục hồi không tự tạo thêm lời hứa.

Khóa body bất biến và metadata pointer giúp phân tích các khoảng lệch. TTL được kiểm lúc sử dụng giúp tránh công bố một bản đã cũ trong lúc chờ. Kế hoạch dọn hẹp giúp công việc vệ sinh dữ liệu không biến thành lệnh xóa mọi thứ khi có lỗi.

Những lựa chọn đó là hợp đồng của lab, không phải polyfill hoặc chứng nhận native. Khi triển khai thật, giữ nguyên câu hỏi về quyền sở hữu và điểm hoàn tất, nhưng phải kiểm lại adapter, nhiều context, lifecycle, quota và khả năng mất dữ liệu bằng bằng chứng tương ứng.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu ngày **17/12/2026**. Living Standard và Editor’s Draft có thể thay đổi; ngày của tài liệu không phải chứng nhận mọi trình duyệt đã triển khai toàn bộ chi tiết. Thuật toán, fixture, giới hạn và tên mã lab trong bài là thiết kế minh họa riêng.

1. [W3C Service Workers: Cache và thời gian sống](https://w3c.github.io/ServiceWorker/#cache-objects): mô hình cặp yêu cầu/phản hồi, các thao tác cache và trách nhiệm quản lý mục của script.
2. [W3C IndexedDB: transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle): phạm vi và kết cục giao dịch; không nhầm request với transaction.
3. [WHATWG Storage Standard](https://storage.spec.whatwg.org/): ranh giới endpoint, khả năng lưu trữ, quota và việc dữ liệu có thể không còn.
4. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin): vòng đời body cần xét khi adapter thật dùng Response, khác chuỗi trong RAM.
5. [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness và revalidation của HTTP, không đánh đồng với đồng hồ giả của ứng dụng.
6. [W3C Privacy Principles: Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization): lý do giới hạn mục đích, field và thời gian lưu thay vì giữ mọi dữ liệu có thể đọc được.
