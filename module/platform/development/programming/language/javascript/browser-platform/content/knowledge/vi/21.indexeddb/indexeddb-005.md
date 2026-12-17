# Transaction readonly, readwrite và tính nguyên tử

> **Trọng tâm bài học:** Chọn ranh giới giao dịch theo điều kiện dữ liệu phải cùng đúng, rồi phân biệt kết quả của từng request với kết quả chốt của cả giao dịch. **Nguyên tắc cốt lõi:** Một nhãn “đã lưu” cần bằng chứng hoàn tất ở đúng cấp; các thay đổi có liên hệ không trở thành nguyên tử chỉ vì chúng được đặt gần nhau trong mã.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn `readonly` khi chỉ đọc, `readwrite` khi cần sửa dữ liệu và giải thích vì sao không mở quyền ghi theo thói quen.
2. Xác định tập object store cần chung một giao dịch từ một bất biến cụ thể, không từ số lượng nút trên giao diện.
3. Tách trạng thái request đã thành công khỏi transaction đã commit hoặc đã abort.
4. Giải thích rollback trong phạm vi giao dịch, không gán cho nó khả năng thu hồi thông báo, sửa RAM của ứng dụng hoặc hoàn tác tác động bên ngoài.
5. Dự đoán ảnh hưởng của scope chồng lấn và thứ tự tạo giao dịch qua một lịch mô phỏng hữu hạn.
6. Thiết kế thông báo, xử lý lỗi và phép kiểm thử không đánh đồng mô hình RAM với lịch tác vụ hay độ bền của IndexedDB native.

## 1. Hai dòng thông báo có thể kể hai câu chuyện khác nhau

Một trang học tập có hai phần dữ liệu tổng hợp: thẻ bài học và con số tóm tắt. Khi đánh dấu thẻ `c1` đã hoàn thành, trang cũng muốn đổi tóm tắt từ `0` sang `1`. Nếu chỉ một phần thay đổi, màn hình có thể vừa nói “đã hoàn thành” vừa hiển thị tổng bằng không.

Vấn đề của bài không phải là làm sao gọi hai hàm ghi. Ta cần định nghĩa đơn vị thành công: hoặc **cả thẻ và tóm tắt** cùng được thay, hoặc **không phần nào** trong lần thao tác đó được thay. Đây là bất biến của sản phẩm mẫu, không phải quy tắc chung rằng mọi bộ đếm đều phải được lưu sẵn. Trong ứng dụng nhỏ, tính lại tóm tắt từ thẻ có thể đơn giản hơn; ở đây cố ý có hai store để quan sát ranh giới.

Một request đầu tiên có thể thành công, sau đó request thứ hai lỗi. Ngay cả khi các request đã trả kết quả thuận lợi, bước chốt giao dịch vẫn có thể không hoàn tất. Vì vậy, hai câu sau không tương đương:

- “Request cập nhật thẻ đã trả kết quả thành công.”
- “Giao dịch cập nhật thẻ và tóm tắt đã hoàn tất.”

Sự khác nhau này quyết định thời điểm đổi nhãn, đóng biểu mẫu hoặc bỏ trạng thái đang chờ. Bài dùng các nút bước tay để người học dừng đúng khoảng giữa hai câu, thay vì dựa vào một lỗi đĩa ngẫu nhiên.

### 1.1. Đầu ra cần quan sát

Sau khi chạy demo, bạn cần chỉ ra được bốn vùng thông tin:

| Vùng | Câu hỏi nó trả lời | Không được suy ra |
| --- | --- | --- |
| Committed trong RAM | Bản chính của mô hình hiện chứa gì? | Dữ liệu có sống qua lần đóng trang không |
| Working của từng lượt | Bản làm việc đang thử thay đổi gì? | Thay đổi đó đã được chốt chưa |
| Results | Các tác vụ con đã trả kết quả gì? | Cả giao dịch đã thành công chưa |
| Phase và error | Lượt đã chốt, đã hủy hay vẫn đang chạy? | Cơ chế lưu trữ native đã được kiểm chứng chưa |

Tất cả dữ liệu đều do bài tự tạo. Không có tài khoản, lịch học thật, token, nội dung cá nhân hoặc mã định danh theo dõi. Demo không mở IndexedDB, không đọc Web Storage, không gửi mạng và không ghi tệp.

## 2. Bản đồ nhỏ từ API thật sang câu hỏi thiết kế

### 2.1. Mode quyết định loại việc được phép làm

Với IndexedDB, `readonly` phục vụ đọc; `readwrite` cho phép đọc và thay đổi dữ liệu trong các store thuộc scope. Chế độ và scope của giao dịch thông thường được chọn lúc tạo. Thay đổi cấu trúc store hoặc index thuộc giao dịch nâng phiên bản, không phải quyền bổ sung tự có của `readwrite`. Đây là phần khái niệm nền tảng được đối chiếu với [W3C IndexedDB, mục Transactions](https://w3c.github.io/IndexedDB/#transaction-concept).

Trong bài, hãy phát biểu nhu cầu trước khi nêu mode:

- “Tôi chỉ cần hiển thị hai thẻ”: chọn đường chỉ đọc.
- “Tôi cần cùng đổi thẻ và tổng”: chọn đường đọc/ghi trên hai store liên quan.
- “Tôi muốn tạo index mới”: đó là bài toán schema, không xử lý bằng cách đổi một lệnh đọc thành `readwrite`.

Không nên mở quyền ghi chỉ vì sau này *có thể* sẽ cần ghi. Một ý định đọc rõ ràng giúp người đọc mã phát hiện tác dụng phụ ngoài dự kiến. Trong demo, bộ lập kế hoạch từ chối một job ghi dưới mode chỉ đọc; đó là lựa chọn kiểm tra sớm của mô hình, không phải bản sao từng thời điểm ném lỗi của API thật.

### 2.2. Scope là tập store, không phải tập record

Một giao dịch cần biết các store được dùng. Khi cần lấy handle store từ transaction native, tên đó phải thuộc phạm vi của transaction; tồn tại trong database chưa đủ. [Tài liệu `IDBTransaction.objectStore()`](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/objectStore) mô tả việc lấy handle và lỗi khi không có store phù hợp.

Trong sản phẩm mẫu, cập nhật một thẻ cùng tổng cần scope `cards` và `summary`; không cần kéo `prefs` vào chỉ vì nó cùng nằm trong database. Ngược lại, không được bỏ `summary` khỏi scope rồi kỳ vọng hai lần ghi ở hai giao dịch tự ghép thành một lần chốt.

Một cách thiết kế hữu ích là viết câu bất biến cạnh tên thao tác: “cờ hoàn thành và tổng hoàn thành đi cùng nhau”. Sau đó mới chọn danh sách store nhỏ nhất thực hiện được câu đó. Tối thiểu hóa scope là giữ đúng nhu cầu, không phải chia vụn điều kiện cần nguyên tử.

### 2.3. Thành công của request không phải thành công của transaction

`success` trên request nói về request đó. Với API thật, dấu mốc để công bố giao dịch đã chốt là `complete` trên transaction, không phải request cuối nhìn có vẻ thuận lợi. Xem [request success](https://developer.mozilla.org/en-US/docs/Web/API/IDBRequest/success_event) và [transaction complete](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event).

Trong UI của bài, `results` giữ lịch sử thành công của tác vụ con kể cả khi cả lượt sau đó bị hủy. Lịch sử này là bằng chứng chẩn đoán, không phải một bộ dữ liệu đã được lưu. Nếu chỉ đếm phần tử `success` trong mảng để quyết định nhãn “đã chốt”, ca lỗi muộn sẽ làm UI nói sai.

### 2.4. Thời gian sống không nằm trong một biến JavaScript

Một biến còn tham chiếu transaction không có nghĩa nó còn nhận request. Native transaction có các cửa sổ active/inactive gắn với việc tạo và xử lý sự kiện request; khi không còn việc thích hợp, nó có thể tự commit. Không giữ một transaction rồi chờ một thao tác không liên quan mới tiếp tục sử dụng nó. Phần này được mô tả trong [tài liệu `IDBTransaction`](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction).

Demo bên dưới **không** mô phỏng các cửa sổ đó. Nó nhận toàn bộ danh sách job trước khi chạy. Đây là giới hạn cố ý để tách câu hỏi ranh giới thành công khỏi độ phức tạp của event loop. Nút “Bước kế” không tương đương một task, một microtask hay một lần browser cấp quyền truy cập store.

## 3. Tính nguyên tử bảo vệ điều gì?

### 3.1. Một ranh giới, một quyết định chốt

Nguyên tử không có nghĩa mỗi lệnh đều thành công, cũng không có nghĩa không bao giờ xảy ra lỗi. Trong cách dùng của sản phẩm mẫu, nguyên tử nghĩa là **bản chính không nhận nửa tập thay đổi của cùng một giao dịch**. Ca duplicate có một job đã sửa bản làm việc, nhưng bản chính vẫn giữ nguyên khi cả lượt bị hủy.

Hãy phân biệt ba câu về ca đó:

1. Job 1 đã chạy và ghi vào bản làm việc: đúng.
2. Lịch sử vẫn cho thấy job 1 từng thành công: đúng.
3. Bản chính giữ thay đổi job 1 sau abort: sai theo hợp đồng mô hình.

Bài không gọi rollback là “xóa kết quả từng request”. Request đã có kết quả và UI có thể đã ghi log. Điều cần kiểm tra là trạng thái cuối của bản chính và cách UI hiểu lịch sử, không phải làm như chưa có bước trung gian nào.

### 3.2. Một transaction không bao trùm cả ứng dụng

Rollback của IndexedDB liên quan tới thay đổi trong giao dịch. Nó không tự đảo ngược một object RAM mà ứng dụng đã sửa, một thông báo đã hiển thị hay một tác động bên ngoài database. Trong bài không có tác động ngoài RAM, nhưng vẫn có hai lớp: working của lab và vùng thông báo của UI.

Do đó, sản phẩm mẫu dùng câu “đang thử”, “job đã trả kết quả” và “đã chốt trong mô hình” ở các thời điểm khác nhau. Không có câu “đã sao lưu”, “đã đồng bộ máy chủ” hay “đã ghi an toàn ra đĩa”, vì không có bằng chứng cho các lời hứa đó.

### 3.3. Abort là đầu ra cần thiết kế, không phải đường phụ

Lỗi request không được xử lý, lỗi khi commit hoặc ý định hủy có thể dẫn tới abort trong nền tảng thật. [Tài liệu abort event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort_event) và [phương thức abort](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort) là hai điểm tra riêng: một cái thông báo kết quả, một cái khởi xướng việc hủy.

Mô hình chọn chính sách đơn giản: lỗi job luôn hủy cả lượt, không có cơ chế tiếp tục sau lỗi. Nhãn `CommitError` là lỗi **do fixture tạo**, không phải tên DOMException mà bạn nên chờ trên mọi engine. Khi hủy, mô hình bỏ working của lượt; những giao dịch đã hoàn tất trước đó không bị sửa.

## 4. Hợp đồng phòng thí nghiệm

### 4.1. Ba store và các giá trị cố định

Dữ liệu ban đầu gồm:

| Store | Record | Giá trị đáng quan sát |
| --- | --- | --- |
| `cards` | `c1`, `c2` | Cả hai có `done: false` |
| `summary` | `s1` | `completed: 0` |
| `prefs` | `p1` | `density: "comfortable"` |

Lab chỉ nhận các record phẳng có schema nhỏ. Tối đa ba thẻ với nhãn nằm trong danh sách cố định; tổng là số nguyên từ 0 đến 3; tùy chọn chỉ có hai enum. Việc giới hạn này nhằm làm bảng trạng thái có thể đọc và dự đoán, không phải mô phỏng giới hạn dung lượng của IndexedDB.

Mỗi world có tối đa sáu transaction; mỗi transaction có từ một đến sáu job. Mỗi lần bấm chỉ thực hiện một bước: bắt đầu một lượt đủ điều kiện, chạy một job, hoặc chốt một lượt đã hết job. Nút reset tạo world mới trong RAM, không xóa dữ liệu nền tảng.

### 4.2. Các tên phase là của mô hình

| Phase của lab | Ý nghĩa |
| --- | --- |
| `queued` | Đã nhận kế hoạch, chưa tạo working |
| `running` | Đã chụp dữ liệu của scope vào working |
| `complete` | Đã chốt hoặc kết thúc đọc thành công |
| `aborted` | Đã bỏ working của lượt, không chốt thay đổi |

Không ánh xạ `running` thành native `active`. Lab không dispatch IDB events, không dùng IDBRequest và không có cửa sổ inactive. Các tên mode quen thuộc được giữ để thảo luận quyền đọc/ghi; API `plan()` và `step()` là API học tập riêng.

### 4.3. Lịch chạy xác định, không phải bộ đo engine

Lịch của lab xét các lượt theo thứ tự tạo. Hai lượt có scope chung xung đột nếu ít nhất một lượt là `readwrite`. Một lượt queued phải chờ các lượt **tạo trước nó** và còn sống mà xung đột. Nếu có lượt đủ điều kiện bắt đầu, lab ưu tiên bắt đầu lượt đó trước khi chạy job tiếp theo của một lượt running.

Vì vậy, hai readonly cùng scope có thể cùng ở running; hai readwrite trên scope rời nhau cũng vậy. Điều này không hứa chúng chạy trên hai luồng CPU, hoàn thành theo thứ tự cụ thể hay nhanh hơn. Nó chỉ cho thấy chính sách xung đột mà mô hình đã khai báo. Các ràng buộc nền tảng về mode và scope có thể tra ở [W3C, Transaction scheduling](https://w3c.github.io/IndexedDB/#transaction-scheduling).

### 4.4. Sơ đồ một lượt sửa hai store

```mermaid
flowchart TD
  A[Chọn ca hữu hạn] --> B[Kiểm tra kế hoạch và scope]
  B -->|Không hợp lệ| C[Không tạo transaction]
  B -->|Hợp lệ| D[Queued theo thứ tự tạo]
  D --> E{Có lượt trước xung đột?}
  E -->|Có| D
  E -->|Không| F[Tạo working của scope]
  F --> G[Chạy một job]
  G --> H{Job thành công?}
  H -->|Không| I[Abort và bỏ working]
  H -->|Có| J[Ghi kết quả job]
  J --> K{Còn job?}
  K -->|Có| G
  K -->|Không| L{Fixture cho phép chốt?}
  L -->|Không| I
  L -->|Có| M[Thay các store bẩn trong một bước]
  M --> N[Complete và công bố kết quả]
  O[Ý định hủy trước khi kết thúc] --> I
  I --> P[Giữ bản chính, báo lý do]
```

## 5. Ví dụ hoàn chỉnh: quan sát giao dịch từng bước trong RAM

### 5.1. Cách chạy

Lưu toàn bộ HTML dưới đây thành một trang học tập riêng. Trang không tải thư viện, không có đường gọi mạng và không gọi `indexedDB`. Chọn **Cùng chốt hai store**, bấm Bước kế bốn lần, quan sát bản chính sau mỗi lần. Đừng bỏ qua khoảng sau hai job nhưng trước khi chốt.

Các nút chỉ điều khiển dữ liệu tổng hợp bên trong trang. Nút **Hủy lượt sớm nhất** không yêu cầu xác nhận vì không có dữ liệu thật và không có tác động bền vững; thông điệp này không phải mẫu cho một nút xóa dữ liệu của sản phẩm thực.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phòng thí nghiệm ranh giới transaction</title>
<style>
  body{font:16px/1.6 system-ui;margin:1.5rem auto;padding:0 1rem;max-width:74rem}
  label,button,select{font:inherit} button,select{margin:.3rem;padding:.45rem}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(19rem,1fr));gap:1rem}
  pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f9;padding:1rem}
  .notice{padding:.8rem;border:2px solid #475569} :focus-visible{outline:3px solid #2456c5}
</style>
</head>
<body>
<h1>Transaction: bản làm việc khác bản đã chốt</h1>
<p class="notice">Mô phỏng RAM, không mở IndexedDB, không lưu qua tải lại, không mạng.</p>
<label for="scenario">Ca độc lập</label>
<select id="scenario">
  <option value="ok">Cùng chốt hai store</option>
  <option value="duplicate">Job sau lỗi trùng khóa</option>
  <option value="commitFail">Tất cả job tốt, chốt thất bại</option>
  <option value="cancel">Tự hủy sau một job</option>
  <option value="readonly">Chỉ đọc và từ chối kế hoạch ghi</option>
  <option value="scope">Từ chối store ngoài scope</option>
  <option value="overlap">Hai lượt đọc/ghi chồng scope</option>
  <option value="readers">Hai lượt chỉ đọc chung scope</option>
  <option value="disjoint">Hai lượt đọc/ghi rời scope</option>
  <option value="split">Phản ví dụ: tách hai giao dịch</option>
</select>
<button id="reset" type="button">Tạo lại ca</button>
<button id="next" type="button">Bước kế</button>
<button id="abort" type="button">Hủy lượt sớm nhất</button>
<button id="test" type="button">Kiểm thử lõi</button>
<p id="status" role="status" aria-live="polite"></p>
<p id="note"></p>
<div class="grid">
<section><h2>Bản chính trong RAM</h2><pre id="committed"></pre></section>
<section><h2>Các lượt và kết quả job</h2><pre id="transactions"></pre></section>
</div>
<h2>Nhật ký của ca hiện tại</h2><pre id="log"></pre>
<p id="testResult"></p>
<script>
"use strict";
(() => {
  const STORES = ["cards", "summary", "prefs"];
  const KEYS = {cards:["c1","c2","c3"],summary:["s1"],prefs:["p1"]};
  const terminal = t => t.phase === "complete" || t.phase === "aborted";
  const copy = value => value && typeof value === "object" ? {...value} : value;
  const error = (name, message) => Object.assign(new Error(message), {name});
  const get = (store, key) => ({op:"get", store, key});
  const put = (store, key, value) => ({op:"put", store, key, value});
  const add = (store, key, value) => ({op:"add", store, key, value});
  const card = done => ({id:"c1", label:"DOM", done});
  const total = n => ({id:"s1", completed:n});
  const plain = x => x !== null && typeof x === "object" &&
    Object.getPrototypeOf(x) === Object.prototype;
  const exact = (x, fields) => plain(x) &&
    Object.keys(x).sort().join(",") === fields.slice().sort().join(",");
  function validateRecord(store, key, value) {
    let valid = false;
    if (store === "cards") {
      valid = exact(value,["id","label","done"]) && value.id === key &&
        ["DOM","Forms","Streams"].includes(value.label) && typeof value.done === "boolean";
    } else if (store === "summary") {
      valid = exact(value,["id","completed"]) && value.id === key &&
        Number.isInteger(value.completed) && value.completed >= 0 && value.completed <= 3;
    } else if (store === "prefs") {
      valid = exact(value,["id","density"]) && value.id === key &&
        ["compact","comfortable"].includes(value.density);
    }
    if (!valid) throw error("DataError", "Record ngoài schema nhỏ của lab");
  }
  function initial() {
    return new Map([
      ["cards",new Map([["c1",card(false)],["c2",{id:"c2",label:"Forms",done:false}]])],
      ["summary",new Map([["s1",total(0)]])],
      ["prefs",new Map([["p1",{id:"p1",density:"comfortable"}]])]
    ]);
  }
  const tableCopy = table => new Map(Array.from(table,([key,value])=>[key,copy(value)]));
  const publicTables = tables => tables === null ? null : Object.fromEntries(
    Array.from(tables,([name,table])=>[name,Array.from(table.values(),copy)])
  );
  function createLab() {
    let committed = initial();
    let revision = 0;
    const transactions = [];
    const events = [];
    function describe(t) {
      return {
        id:t.id,label:t.label,mode:t.mode,scope:t.scope.slice(),phase:t.phase,
        next:t.next,error:t.error,
        results:t.results.map(r=>({...r,value:copy(r.value)})),
        working:publicTables(t.working)
      };
    }
    function plan(label, scope, mode, jobs, options = {}) {
      if (transactions.length >= 6) throw error("RangeError","Tối đa sáu lượt trong lab");
      if (typeof label !== "string" || !/^[A-Za-z0-9-]{1,20}$/.test(label)) {
        throw error("TypeError","Label ngắn bằng chữ/số/gạch nối");
      }
      if (!["readonly","readwrite"].includes(mode)) throw error("TypeError","Mode không hợp lệ");
      if (!Array.isArray(scope) || scope.length < 1 || scope.length > 3 ||
          new Set(scope).size !== scope.length || scope.some(s=>!STORES.includes(s))) {
        throw error("NotFoundError","Scope phải là tập store của lab");
      }
      if (!Array.isArray(jobs) || jobs.length < 1 || jobs.length > 6) {
        throw error("RangeError","Cần một đến sáu job");
      }
      if (!plain(options) || Object.keys(options).some(k=>k !== "failCommit") ||
          (options.failCommit !== undefined && typeof options.failCommit !== "boolean")) {
        throw error("TypeError","Options không hợp lệ");
      }
      const prepared = jobs.map(job=>{
        if (!plain(job) || !["get","put","add"].includes(job.op)) {
          throw error("TypeError","Job không hợp lệ");
        }
        const fields = job.op === "get" ? ["op","store","key"] : ["op","store","key","value"];
        if (!exact(job,fields)) throw error("TypeError","Field job không hợp lệ");
        if (!scope.includes(job.store)) throw error("NotFoundError","Job nằm ngoài scope");
        if (!KEYS[job.store].includes(job.key)) throw error("DataError","Khóa ngoài fixture");
        if (job.op !== "get" && mode !== "readwrite") {
          throw error("ReadOnlyError","Kế hoạch chỉ đọc không nhận job ghi");
        }
        if (job.op !== "get") validateRecord(job.store,job.key,job.value);
        return job.op === "get" ? {...job} : {...job,value:copy(job.value)};
      });
      const t = {
        id:"T" + (transactions.length + 1),label,scope:scope.slice(),mode,
        jobs:prepared,failCommit:options.failCommit === true,
        phase:"queued",working:null,dirty:new Set(),next:0,results:[],error:null
      };
      transactions.push(t);
      events.push(t.id + ":queued:" + label);
      return t.id;
    }
    const overlap = (a,b) => a.scope.some(s=>b.scope.includes(s));
    const conflict = (a,b) => overlap(a,b) && (a.mode === "readwrite" || b.mode === "readwrite");
    function canStart(t, index) {
      return transactions.slice(0,index).every(earlier=>terminal(earlier) || !conflict(earlier,t));
    }
    function abortInternal(t, reason) {
      t.phase = "aborted";
      t.error = reason;
      t.working = null;
      t.dirty.clear();
      events.push(t.id + ":abort:" + reason);
    }
    function step() {
      const startIndex = transactions.findIndex((t,i)=>t.phase === "queued" && canStart(t,i));
      if (startIndex !== -1) {
        const t = transactions[startIndex];
        t.working = new Map(t.scope.map(s=>[s,tableCopy(committed.get(s))]));
        t.phase = "running";
        events.push(t.id + ":start");
        return true;
      }
      const t = transactions.find(t=>t.phase === "running");
      if (!t) return false;
      if (t.next < t.jobs.length) {
        const index = t.next;
        const job = t.jobs[index];
        const table = t.working.get(job.store);
        t.next += 1;
        if (job.op === "add" && table.has(job.key)) {
          t.results.push({index,op:job.op,status:"error",error:"ConstraintError"});
          events.push(t.id + ":job" + index + ":error");
          abortInternal(t,"ConstraintError");
          return true;
        }
        let value;
        let found;
        if (job.op === "get") {
          found = table.has(job.key);
          value = found ? copy(table.get(job.key)) : null;
        } else {
          table.set(job.key,copy(job.value));
          t.dirty.add(job.store);
          value = job.key;
        }
        t.results.push({index,op:job.op,status:"success",value,found});
        events.push(t.id + ":job" + index + ":success");
        return true;
      }
      if (t.failCommit) {
        abortInternal(t,"CommitError");
        return true;
      }
      if (t.mode === "readwrite" && t.dirty.size > 0) {
        const nextCommitted = new Map(committed);
        for (const store of t.dirty) nextCommitted.set(store,tableCopy(t.working.get(store)));
        committed = nextCommitted;
        revision += 1;
      }
      t.phase = "complete";
      t.working = null;
      t.dirty.clear();
      events.push(t.id + ":complete");
      return true;
    }
    function abort(id) {
      const t = transactions.find(t=>t.id === id);
      if (!t || terminal(t)) return false;
      abortInternal(t,"UserAbort");
      return true;
    }
    function view() {
      return {
        revision,committed:publicTables(committed),
        transactions:transactions.map(describe),events:events.slice(),
        pending:transactions.some(t=>!terminal(t))
      };
    }
    return Object.freeze({plan,step,abort,view});
  }
  function scenario(name) {
    const lab = createLab();
    let note = "Mỗi lần bấm làm đúng một bước của mô hình.";
    const pair = [put("cards","c1",card(true)),put("summary","s1",total(1))];
    if (["ok","cancel","commitFail"].includes(name)) {
      lab.plan("pair",["cards","summary"],"readwrite",pair,{failCommit:name === "commitFail"});
      if (name === "cancel") note = "Sau start và job đầu, bấm Hủy; bản chính phải còn nguyên.";
      if (name === "commitFail") note = "Lỗi chốt được fixture ấn định, không phải lỗi đĩa thật.";
    } else if (name === "duplicate") {
      lab.plan("duplicate",["cards","summary"],"readwrite",[
        put("cards","c1",card(true)),add("summary","s1",total(1))
      ]);
    } else if (name === "readonly") {
      lab.plan("reader",["cards"],"readonly",[get("cards","c1")]);
      try { lab.plan("bad-write",["cards"],"readonly",[put("cards","c1",card(true))]); }
      catch (e) { note = "Từ chối trước khi tạo lượt ghi: " + e.name; }
    } else if (name === "scope") {
      try { lab.plan("bad-scope",["cards"],"readwrite",[put("summary","s1",total(1))]); }
      catch (e) { note = "Không tạo lượt vì job ngoài scope: " + e.name; }
    } else if (name === "overlap") {
      lab.plan("writer-a",["cards"],"readwrite",[put("cards","c1",card(true))]);
      lab.plan("reader-b",["cards"],"readonly",[get("cards","c1")]);
    } else if (name === "readers") {
      lab.plan("reader-a",["cards"],"readonly",[get("cards","c1")]);
      lab.plan("reader-b",["cards"],"readonly",[get("cards","c2")]);
    } else if (name === "disjoint") {
      lab.plan("cards-a",["cards"],"readwrite",[put("cards","c1",card(true))]);
      lab.plan("prefs-b",["prefs"],"readwrite",[
        put("prefs","p1",{id:"p1",density:"compact"})
      ]);
    } else if (name === "split") {
      lab.plan("half-a",["cards"],"readwrite",[put("cards","c1",card(true))]);
      lab.plan("half-b",["summary"],"readwrite",[add("summary","s1",total(1))]);
      note = "Phản ví dụ có chủ đích: hai giao dịch, không có một ranh giới chốt chung.";
    } else {
      throw error("TypeError","Tên ca không hợp lệ");
    }
    return {lab,note};
  }
  function drain(lab) {
    let steps = 0;
    while (steps < 64 && lab.step()) steps += 1;
    if (lab.view().pending) throw error("TestError","Vượt trần bước fixture");
    return steps;
  }
  function runTests() {
    let assertions = 0;
    const check = (condition,label) => {
      assertions += 1;
      if (!condition) throw error("TestError",label);
    };
    const expect = (name,fn,label) => {
      let seen = null;
      try { fn(); } catch (e) { seen = e.name; }
      check(seen === name,label);
    };
    const c = lab => lab.view().committed.cards[0].done;
    const n = lab => lab.view().committed.summary[0].completed;
    let lab = scenario("ok").lab;
    check(!c(lab) && n(lab) === 0,"ban đầu");
    check(lab.view().transactions[0].phase === "queued","queued");
    check(lab.step(),"start");
    check(lab.view().transactions[0].phase === "running","running");
    check(lab.step(),"job một");
    check(!c(lab),"job tốt chưa đổi bản chính");
    check(lab.view().transactions[0].working.cards[0].done,"working có đổi");
    check(lab.view().transactions[0].results[0].status === "success","kết quả job");
    check(lab.step() && n(lab) === 0,"job hai vẫn chưa chốt");
    check(lab.view().revision === 0,"chưa có revision");
    check(lab.step() && c(lab) && n(lab) === 1,"cùng chốt");
    check(lab.view().revision === 1,"một revision cho cả cặp");
    check(lab.view().transactions[0].phase === "complete","complete");
    check(lab.view().transactions[0].working === null,"nhả working");
    check(!lab.step() && !lab.view().pending,"không còn bước");
    lab = scenario("duplicate").lab; drain(lab);
    check(!c(lab) && n(lab) === 0,"rollback khi job sau lỗi");
    check(lab.view().transactions[0].error === "ConstraintError","lỗi trùng");
    check(lab.view().transactions[0].results[0].status === "success","lịch sử job vẫn tốt");
    check(lab.view().transactions[0].results[1].status === "error","lịch sử job lỗi");
    check(lab.view().revision === 0,"không revision khi abort");
    lab = scenario("commitFail").lab; drain(lab);
    check(!c(lab) && n(lab) === 0,"chốt lỗi giữ cả cặp");
    check(lab.view().transactions[0].results.every(r=>r.status === "success"),"mọi job đã tốt");
    check(lab.view().transactions[0].error === "CommitError","lỗi fixture chốt");
    lab = scenario("cancel").lab; lab.step(); lab.step();
    check(lab.abort("T1"),"hủy đang chạy");
    check(!c(lab) && n(lab) === 0,"hủy giữ bản chính");
    check(lab.view().transactions[0].error === "UserAbort","lý do chủ động");
    check(!lab.abort("T1") && !lab.abort("T9"),"hủy terminal/không có là no-op của lab");
    check(!lab.step(),"không job sau hủy");
    lab = scenario("readonly").lab; drain(lab);
    check(lab.view().transactions.length === 1,"không tạo kế hoạch ghi sai mode");
    check(lab.view().transactions[0].results[0].value.done === false,"đọc giá trị");
    check(lab.view().revision === 0,"đọc không tạo revision");
    check(scenario("readonly").note.includes("ReadOnlyError"),"nhãn từ chối mode");
    lab = scenario("scope").lab;
    check(lab.view().transactions.length === 0,"scope sai không tạo lượt");
    check(!lab.step() && !lab.view().pending,"scope sai không có việc");
    check(scenario("scope").note.includes("NotFoundError"),"nhãn scope");
    lab = scenario("overlap").lab; lab.step(); lab.step();
    check(lab.view().transactions[1].phase === "queued","lượt sau phải chờ writer");
    check(lab.view().transactions[0].results.length === 1,"writer có thể tiến");
    drain(lab);
    check(lab.view().transactions[1].results[0].value.done === true,"đọc sau chốt");
    check(lab.view().events.indexOf("T1:complete") < lab.view().events.indexOf("T2:start"),"trật tự xung đột");
    lab = scenario("readers").lab; lab.step(); lab.step();
    check(lab.view().transactions.every(t=>t.phase === "running"),"hai readonly cùng running");
    drain(lab);
    check(lab.view().transactions.every(t=>t.phase === "complete"),"hai readonly hoàn tất");
    check(lab.view().revision === 0,"hai readonly không sửa");
    lab = scenario("disjoint").lab; lab.step(); lab.step();
    check(lab.view().transactions.every(t=>t.phase === "running"),"hai writer rời scope");
    drain(lab);
    check(c(lab),"giữ thay đổi cards");
    check(lab.view().committed.prefs[0].density === "compact","giữ thay đổi prefs");
    check(lab.view().revision === 2 && n(lab) === 0,"không ghi đè store không bẩn");
    lab = scenario("split").lab; drain(lab);
    check(c(lab) && n(lab) === 0,"hai giao dịch không thành một nguyên tử");
    check(lab.view().transactions[0].phase === "complete","nửa đầu đã chốt");
    check(lab.view().transactions[1].phase === "aborted","nửa sau đã hủy");
    check(lab.view().revision === 1,"không rollback giao dịch trước");
    lab = createLab();
    expect("ReadOnlyError",()=>lab.plan("bad",["cards"],"readonly",[put("cards","c1",card(true))]),"mode guard");
    expect("NotFoundError",()=>lab.plan("bad",["cards"],"readwrite",[get("prefs","p1")]),"scope guard");
    expect("TypeError",()=>lab.plan("bad",["cards"],"other",[get("cards","c1")]),"mode enum");
    expect("RangeError",()=>lab.plan("bad",["cards"],"readonly",[]),"job rỗng");
    expect("DataError",()=>lab.plan("bad",["cards"],"readwrite",[put("cards","c1",{id:"c1",label:"DOM",done:1})]),"schema");
    check(lab.view().transactions.length === 0,"các guard không nhận lượt dở");
    const value = card(true);
    const jobs = [put("cards","c1",value)];
    lab.plan("copied",["cards"],"readwrite",jobs);
    value.done = false; jobs.length = 0;
    drain(lab);
    check(c(lab),"copy đầu vào");
    const snapshot = lab.view(); snapshot.committed.cards[0].done = false;
    snapshot.transactions[0].scope.push("prefs"); snapshot.events.length = 0;
    check(c(lab),"view không sửa bản chính");
    check(lab.view().transactions[0].scope.length === 1,"scope trả bản sao");
    check(lab.view().events.length > 0,"log trả bản sao");
    return {assertions,scenarios:10};
  }
  globalThis.txLesson = Object.freeze({createLab,scenario,drain,runTests,get,put,add});
})();
</script>
<script>
"use strict";
(() => {
  const ids = ["scenario","reset","next","abort","test","status","note",
    "committed","transactions","log","testResult"];
  const elements = Object.fromEntries(ids.map(id=>[id,document.getElementById(id)]));
  if (ids.some(id=>!elements[id])) return;
  const api = globalThis.txLesson;
  if (!api) {
    elements.status.textContent = "Không có lõi mô phỏng; chưa thực hiện thao tác nào.";
    elements.next.disabled = elements.abort.disabled = true;
    return;
  }
  let current;
  function render(message) {
    const view = current.lab.view();
    elements.committed.textContent = JSON.stringify({revision:view.revision,...view.committed},null,2);
    elements.transactions.textContent = JSON.stringify(view.transactions,null,2);
    elements.log.textContent = view.events.join("\n") || "Chưa có transaction hợp lệ.";
    elements.note.textContent = current.note;
    elements.next.disabled = !view.pending;
    elements.abort.disabled = !view.pending;
    elements.status.textContent = message;
  }
  function reset() {
    current = api.scenario(elements.scenario.value);
    render("World RAM mới. Chưa có thay đổi nào được chốt.");
  }
  elements.reset.addEventListener("click",reset);
  elements.scenario.addEventListener("change",reset);
  elements.next.addEventListener("click",()=>{
    const changed = current.lab.step();
    const view = current.lab.view();
    const last = view.events.at(-1) || "Không có bước";
    render(changed ? "Vừa xử lý " + last + ". Xem phase, không suy từ số job tốt." : "Không còn bước.");
  });
  elements.abort.addEventListener("click",()=>{
    const t = current.lab.view().transactions.find(t=>!["complete","aborted"].includes(t.phase));
    const stopped = t ? current.lab.abort(t.id) : false;
    render(stopped ? "Đã hủy " + t.id + " trong RAM; các lượt đã complete không bị hoàn tác." : "Không có lượt còn sống.");
  });
  elements.test.addEventListener("click",()=>{
    try {
      const result = api.runTests();
      elements.testResult.textContent = "PASS " + result.assertions + " assertions lõi; không kiểm chứng IndexedDB native.";
    } catch (e) {
      elements.testResult.textContent = "FAIL: " + e.message;
    }
  });
  reset();
})();
</script>
</body>
</html>
```

### 5.2. Ba quyết định thiết kế giữ cho kết quả có nghĩa

**Một, chỉ có một điểm thay bản chính.** `put` và `add` trong job không đụng `committed`; chúng sửa working của lượt. Khi hết job và fixture không chặn chốt, core tạo outer Map mới rồi đổi tham chiếu bản chính một lần. Vì không có callback người dùng chen trong bước đó, UI không quan sát được nửa store đã đổi trong mô hình. Đây là tính chất của code RAM này, không phải cách triển khai đĩa mà engine bắt buộc dùng.

**Hai, commit chỉ thay các store bẩn của lượt.** Hai writer rời scope có thể cùng giữ working. Nếu writer thứ hai chốt bằng cách thay toàn bộ database bằng ảnh chụp cũ của mình, nó sẽ làm mất thay đổi của writer thứ nhất. Core thay đúng store nằm trong `dirty`, giữ các store khác từ bản chính mới nhất. Ca disjoint tồn tại để kiểm tra chi tiết dễ bỏ sót đó.

**Ba, mọi lời gọi quan sát trả bản sao.** UI chỉ nhận mảng record và bản mô tả transaction, không nhận Map nội bộ. Sửa một giá trị trong `view()` không thay dữ liệu lõi. Record phẳng có kiểu bị giới hạn nên phép copy nông là đủ cho fixture; đừng mang kết luận này sang object lồng nhau hoặc tất cả kiểu mà nền tảng hỗ trợ.

Ba quyết định kết hợp thành một sản phẩm đầu-cuối: chọn ca, xem kế hoạch, tiến một bước, so working với committed, rồi xác nhận phase terminal. Nếu lỗi xảy ra, cùng màn hình vẫn giải thích được bản nào đang tồn tại và tại sao một job từng tốt không đủ để báo thành công.

## 6. Đọc chậm những nhánh dễ hiểu sai

### 6.1. Ca thành công có bốn bước, không phải hai

Với ca `ok`, trình tự quan sát là:

| Sau số lần bấm | Phase T1 | Results | Bản chính |
| --- | --- | --- | --- |
| 0 | queued | rỗng | c1 false, tổng 0 |
| 1 | running | rỗng | c1 false, tổng 0 |
| 2 | running | job 0 success | c1 false, tổng 0 |
| 3 | running | hai success | c1 false, tổng 0 |
| 4 | complete | hai success | c1 true, tổng 1 |

Bước 3 là phép thử quan trọng nhất cho một UI chỉ nhìn request. Mọi job đã thuận lợi nhưng nhãn transaction vẫn chưa terminal. Trong lab, bấm Hủy ở đây vẫn hủy cả cặp; sau bước 4, nút hủy không còn hoàn tác T1.

Không chuyển số lần bấm thành quy tắc về native IndexedDB. Một browser không chờ bốn cú nhấp để hoàn tất transaction; cách tách bước được bài đặt ra để nhìn thấy các trạng thái mà mã thật thường đi qua rất nhanh.

### 6.2. Job sau lỗi: giữ lịch sử, bỏ bản làm việc

Trong ca `duplicate`, job thứ nhất thay cờ trong working. Job thứ hai dùng `add` với khóa `s1` vốn đã có, nên fixture phát lỗi `ConstraintError`. Core ghi một result error, gọi `abortInternal`, bỏ working và không tăng revision.

Lịch sử còn một success và một error. Điều đó không mâu thuẫn với rollback. Một hệ thống chẩn đoán tốt có thể cần biết đã đi tới đâu; một UI hiển thị trạng thái dữ liệu lại phải nhìn kết quả cuối. Đừng xóa log để làm kết quả trông “nguyên tử hơn”, cũng đừng dùng log như dữ liệu đã chốt.

Ca này không phải mẫu để cố tình gây lỗi trên dữ liệu người dùng. Khóa trùng là hằng số tổng hợp và toàn bộ world có thể bỏ đi. Đối với sản phẩm thực, chính sách tiếp tục hay abort cần thiết kế theo yêu cầu; bài chọn abort toàn bộ để giữ bất biến minh bạch.

### 6.3. Tất cả job tốt nhưng chốt thất bại

Ca `commitFail` chỉ khác `ok` ở cờ fixture. Nó không thay dung lượng, không tạo áp lực tài nguyên và không mô phỏng chính xác một lỗi hệ điều hành. Sau hai success, bước chốt trả trạng thái aborted cùng nhãn `CommitError`.

Mục tiêu của ca là kiểm tra một phép suy luận: “không thấy request error” không đủ để công bố toàn bộ thao tác đã chốt. Nếu bỏ ca này, nhiều bộ test chỉ chạy duplicate sẽ vô tình để UI phụ thuộc vào việc đếm lỗi request, vẫn sai ở một nguồn thất bại khác.

Một thông báo phù hợp trong bối cảnh bài là “lượt chưa được chốt; bản chính còn nguyên”. Không suy ra người dùng đã mất dữ liệu hoặc cần dọn kho, vì fixture không cung cấp các dữ kiện ấy. Lỗi chốt của mô hình không mang thông tin về quota hay độ bền native.

### 6.4. Hủy queued và hủy running đều có nghĩa rõ

`abort(id)` của lab trả true khi nhận hủy một lượt còn sống, false nếu không còn gì để hủy. Với queued, không có working để bỏ. Với running, working bị bỏ. Trong cả hai trường hợp, lượt khác đã complete không bị tác động.

Đây là API tiện ích của phòng thí nghiệm. Native `abort()` có hợp đồng trạng thái và ngoại lệ riêng; không bê cách trả boolean này sang rồi diễn giải thành hành vi chuẩn. [Tài liệu phương thức abort](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort) giúp tách lời gọi khởi xướng khỏi sự kiện báo kết quả.

Ở UI hiện tại, nút hủy chọn lượt chưa terminal sớm nhất. Khi đọc log, hãy chỉ ra đúng id bị hủy; “dừng màn hình” và “hủy tất cả giao dịch của ứng dụng” là hai phạm vi khác nhau. Bài không có thao tác hủy toàn database.

### 6.5. Hai writer rời scope không ghi đè lẫn nhau

Ca `disjoint` bắt đầu writer cards và writer prefs trước khi chạy job của writer đầu. Đến cuối, cờ của c1 là true, mật độ là compact và tổng vẫn 0. Tổng 0 ở đây không phải lỗi của ca: hai tác vụ độc lập chỉ định sửa cards và prefs, không hứa cập nhật bất biến của ca `ok`.

Đây là lý do phải đọc hợp đồng **theo từng ca**, không cộng dồn yêu cầu của mọi ca vào một phép kiểm. Ca `ok` kiểm việc cùng chốt cặp thẻ/tổng. Ca `disjoint` kiểm không mất thay đổi ở scope khác. Cả hai dùng cùng dữ kiện ban đầu nhưng có mục tiêu khác nhau.

Bài không kết luận rằng chia scope luôn nhanh hơn. Trong mô hình không có chi phí đĩa, CPU hay contention thật; việc hai lượt cùng ở phase running chỉ là trạng thái logic. Đo hiệu năng native là một việc riêng và không thực hiện ở đây.

### 6.6. Hai transaction không tạo thành một transaction lớn

Ca `split` cố ý chọn ranh giới sai cho yêu cầu cập nhật cặp. Nửa đầu chốt thẻ; nửa sau lỗi khi thêm summary đã tồn tại. Kết quả cuối là c1 true, tổng 0, một complete và một aborted.

Không có lỗi trong cơ chế rollback của lab: giao dịch thứ hai chỉ chịu trách nhiệm working của nó. Mong rằng abort T2 sẽ hoàn tác T1 chính là kỳ vọng vượt ranh giới. Để đạt bất biến “cùng đúng”, cần thiết kế một giao dịch chung, hoặc chọn một thiết kế dữ liệu không lưu dư bộ đếm.

Nếu một thao tác còn có tác động ngoài database, không gọi tất cả chúng là nguyên tử chỉ vì dùng Promise chờ chung. `Promise.all` là công cụ phối hợp kết quả JavaScript, không ghép các transaction đã tạo riêng thành một ranh giới lưu trữ. Bài không có các tác động ngoài database để “chữa” bằng một cơ chế hoàn tác giả.

## 7. Đưa bài học về cách đọc mã IndexedDB thực tế

Phần này là bản đồ kiểm tra, không phải mã kết nối database. Demo tiếp tục chỉ chạy RAM. Các tên API dùng để người học tìm đúng điểm xem xét khi đọc một adapter đã có.

### 7.1. Đọc từ ngoài vào: mục đích, scope, mode, kết quả

Khi gặp một thao tác lưu, hãy tự hỏi theo thứ tự:

1. Bất biến sản phẩm là gì và cần những store nào cùng thay đổi?
2. Transaction được tạo ở đâu, mode nào và ai giữ quyền sở hữu nó?
3. Các request nào phụ thuộc kết quả đọc trước đó?
4. Cấp nào quyết định nhãn “đã lưu”: request hay transaction?
5. Khi abort hoặc ngoại lệ xảy ra, UI dùng dữ liệu nào để tiếp tục?

Đừng bắt đầu bằng việc thêm một `try/catch` lớn rồi hy vọng nó bao hết hành vi bất đồng bộ. Trong lab, guard của `plan()` là lỗi đồng bộ trước khi nhận kế hoạch; error của một job và lỗi chốt lại xuất hiện trong các bước sau. Hai nguồn thất bại khác thời điểm này cần cùng hiện diện trong cách kiểm thử.

### 7.2. Một Promise của ứng dụng cần biết nó đại diện điều gì

Nếu adapter trả một Promise, tên hoặc tài liệu của nó nên nói rõ Promise chờ **request** hay **transaction**. Một Promise resolve từ result của get không tự mang ý nghĩa “mọi thay đổi cùng lượt đã chốt”. Một Promise bao transaction cũng cần nhánh abort và lỗi tạo transaction trước khi có đối tượng để lắng nghe.

Không có đoạn native adapter được chạy trong bài; do đó không tuyên bố đã kiểm chứng thứ tự handler trên browser, việc giữ transaction active qua Promise hay chi tiết event bubbling. Mô hình công bố dữ liệu terminal bằng phase, không phải bằng Promise, nhằm tránh tạo một lớp hứa giả thay cho việc hiểu ranh giới.

Với ứng dụng thật, nên chuẩn bị dữ liệu không liên quan tới giao dịch trước khi mở transaction. Nếu cần lấy dữ liệu ngoài hoặc chờ quyết định người dùng, hãy thiết kế lại đường thao tác thay vì giữ giao dịch sống bằng các request vô nghĩa. Việc đó cũng khiến lỗi và khả năng thử lại dễ giải thích hơn.

### 7.3. Commit chủ động không biến lỗi thành thành công

`commit()` native khởi xướng việc chốt và không trả một Promise hoàn tất. Nó không phải lời đảm bảo rằng mọi request đang chờ đã thành công hay mọi byte đã ra đĩa. [Tài liệu `IDBTransaction.commit()`](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/commit) cũng mô tả việc chốt tự động và điều kiện trạng thái của phương thức.

Lab không cung cấp một phương thức tên commit. Nó có một bước chốt nội bộ sau jobs, để người học không nhầm nút Bước kế với lời gọi native. Chỉ có test của mô hình xác nhận điểm thay outer Map; không có phép đo hay giả lập flush đĩa.

### 7.4. Nguyên tử và độ bền là hai câu hỏi khác nhau

Một bản cập nhật có thể cùng chốt theo hợp đồng transaction mà vẫn không phải bản sao lưu độc lập. Cấu hình durability native gồm các lựa chọn ưu tiên khác nhau; nó là một hint cho user agent chứ không phải chứng nhận mọi thiết bị chống mất điện. Xem phần options của [`IDBDatabase.transaction()`](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/transaction).

Trong lab, tải lại trang bỏ toàn bộ dữ liệu. Chính vì vậy, kết quả complete chỉ được gọi là “chốt trong RAM”. Không dùng nó để tư vấn chọn strict hay relaxed cho một sản phẩm thực; bài chưa có yêu cầu mất mát, năng lượng hoặc khối lượng I/O để quyết định việc đó.

Hãy ghi hai câu nghiệm thu riêng: “hai store không nhận nửa thay đổi của cùng lượt” và “dữ liệu còn sau một điều kiện khôi phục cụ thể”. Demo chỉ cung cấp bằng chứng cho câu đầu trong mô hình của nó.

## 8. Ma trận kiểm chứng hữu hạn

### 8.1. Dự đoán trước khi chạy

| Ca | Điểm quan sát bắt buộc | Kết quả cuối trong RAM |
| --- | --- | --- |
| ok | Hai success vẫn chưa đủ chốt | c1 true, tổng 1, revision 1 |
| duplicate | Job đầu success, job sau error | Bản chính ban đầu, T1 aborted |
| commitFail | Mọi job success, bước chốt error | Bản chính ban đầu, T1 aborted |
| cancel | Hủy sau start và một job | Bản chính ban đầu, UserAbort |
| readonly | Kế hoạch ghi bị từ chối riêng | Một lượt đọc complete, revision 0 |
| scope | Job chỉ tới summary nhưng scope chỉ cards | Không tạo transaction |
| overlap | Reader B chưa start khi writer A còn sống | Reader sau thấy c1 true |
| readers | Hai readonly cùng running sau hai bước | Cả hai complete, không revision |
| disjoint | Hai writer cùng running | Cards và prefs cùng giữ thay đổi riêng |
| split | T1 complete trước khi kết quả T2 được hiểu | C1 true nhưng tổng 0; ranh giới sai cho cặp |

Không chạy liên tiếp các ca trên cùng world rồi so kết quả với bảng. Mỗi lần chọn ca tạo dữ liệu ban đầu mới; đó là điều kiện để các phép dự đoán độc lập.

### 8.2. Chạy lại bộ kiểm thử công bố

Nút Kiểm thử lõi chạy hàm `txLesson.runTests()`. Hàm tạo world mới cho từng nhánh, không dùng world đang hiển thị. Nếu cần xem trong môi trường JavaScript đã nạp script lõi, biểu thức dưới đây trả tổng assertions thật do bộ kiểm đếm:

```js
const published = globalThis.txLesson.runTests();
console.log(published.assertions, published.scenarios);
```

Mỗi `check` thất bại ném `TestError`; nhờ đó một dòng PASS chỉ xuất hiện sau toàn bộ bộ kiểm. Kiểm thử không chỉ so dữ liệu cuối: nó dừng giữa hai success và commit, kiểm revision, working đã bỏ, thứ tự start/complete, bản sao đầu vào và bản sao quan sát.

Một cách tự đánh giá chất lượng test là thay một dòng trong **bản sao học tập**: nếu cho put sửa thẳng committed, phép “job tốt chưa đổi bản chính” phải thất bại. Nếu thay toàn database từ working của lượt disjoint, phép giữ thay đổi prefs/cards phải bắt được. Không cần chạm native database để thử độ nhạy này.

### 8.3. Bằng chứng và những điều chưa kiểm

Khi soạn bài, mã được trích từ bản Markdown đã lưu và kiểm trên **Node v24.24.0**: **60 assertions công bố**, **100 assertions lõi/biên bổ sung** và **20 assertions dây nối DOM/event shim** đều PASS. Sáu khối JavaScript và hai script trong HTML parse PASS; cả năm lời giải thực thi PASS. Các phép kiểm bổ sung bao gồm writer chờ reader trước, reader không vượt writer đang queued, hai writer khác khóa nhưng chung store vẫn xung đột, giữ bản sao đầu vào/đầu ra, khóa chưa có, guard schema và trần số job/lượt. Bẫy truy cập storage, cookie và primitive mạng ghi nhận **0 lần gọi**.

Ở vòng rà soát độc lập Phase 2, mã được lấy lại từ chính bài: **60 assertions công bố**, **127 assertions lõi/biên độc lập** và **92 assertions DOM/event shim** PASS trên Node v24.24.0. Sáu khối JavaScript và hai script HTML compile; cả năm lời giải chạy PASS. Phép kiểm riêng bao gồm reader trước writer, reader sau không vượt writer đang queued, hai khóa khác trong cùng store vẫn xung đột, hủy queued/running, đọc lại dữ liệu sau abort, copy kế hoạch/kết quả, guard và trần fixture. Shim kiểm cả mười ca, nút test không đổi world hiện tại, trạng thái hủy, thiếu lõi và thiếu phần tử. Bẫy API ghi nhận **0 truy cập IndexedDB/storage và primitive mạng**; đây không phải kiểm thử engine hay giao dịch native.

Đối chiếu sơ cấp P2 dùng [vòng đời transaction](https://w3c.github.io/IndexedDB/#transaction-lifecycle), [ràng buộc scheduling](https://w3c.github.io/IndexedDB/#transaction-scheduling) và [thuật toán commit](https://w3c.github.io/IndexedDB/#commit-transaction) của W3C. Những ràng buộc này không yêu cầu engine chạy các scope rời song song; lịch bước tay là quyết định riêng của lab.

Bộ lõi phù hợp chạy trên Node vì chỉ dùng object, Map, Set và hàm đồng bộ. Một DOM shim có thể kiểm dây nối nút và nội dung `textContent`; nó không phải engine hiển thị hoặc công nghệ hỗ trợ. Test trên Node không chứng minh IndexedDB của browser hoạt động cùng lịch.

Các phần **chưa được kiểm bằng demo** gồm: task/microtask native, transaction active/inactive, request event propagation, locking trong engine, structured clone tổng quát, quota, commit ra đĩa, phục hồi sau sự cố, nhiều tab, phân vùng storage, rendering, bàn phím và screen reader. Các nhãn này phải đi cùng báo cáo kết quả, không nằm trong một chú thích mà UI lại hứa quá mức.

Số bước không là benchmark. Không tăng số record, vòng lặp hay dung lượng để “thấy concurrency rõ hơn”. Hai giao dịch và ba store đã đủ cho các mệnh đề của bài. Bất kỳ phần mở rộng nào cũng cần câu hỏi và bằng chứng riêng, thay vì coi PASS của fixture nhỏ là giấy bảo đảm cho ứng dụng thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hậu quả | Cách sửa có thể kiểm chứng trong bài |
| --- | --- | --- |
| Nhãn “đã lưu” xuất hiện sau job đầu | Dùng request result làm kết quả transaction | Dừng ca ok sau hai lần bấm, nhãn không được là complete |
| Không request nào lỗi nên báo thành công | Bỏ qua đường lỗi lúc chốt | Chạy commitFail, giữ bản chính ban đầu dù results toàn success |
| Thẻ đổi nhưng tổng không đổi | Chia một bất biến thành hai transaction | So split với ok; mô tả ranh giới trước khi viết lệnh |
| Cứ mở readwrite cho mọi lần đọc | Không thể hiện ý định, mở scope xung đột không cần thiết | Ca readers dùng readonly; kiểm revision vẫn 0 |
| Store có trong database nên dùng được ở mọi lượt | Nhầm danh mục schema với scope transaction | Ca scope phải bị từ chối trước khi nhận kế hoạch |
| Writer prefs làm mất thẻ đã chốt | Chép toàn ảnh cũ khi chốt scope rời | Chỉ thay dirty store; ca disjoint giữ được cả hai |
| Hủy T2 được kỳ vọng hoàn tác T1 | Hiểu rollback vượt phạm vi giao dịch | Ca split vẫn giữ complete của T1; không viết thông báo ngược lại |
| Log success bị xóa khi abort | Nhầm lịch sử với dữ liệu đã commit | Giữ kết quả chẩn đoán, xem committed để đánh giá dữ liệu cuối |
| Sửa object từ view làm đổi lab | Lộ tham chiếu nội bộ | Sửa bản snapshot rồi đọc view mới, kết quả lõi không đổi |
| Biến transaction còn tồn tại nên cứ thêm request sau chờ | Nhầm thời gian sống tham chiếu với cửa sổ active | Không suy từ plan/step; tách chuẩn bị dữ liệu khỏi native transaction |
| Complete được gọi là đã backup | Trộn nguyên tử, durability và bản sao độc lập | UI nói rõ “trong RAM”; không có nhãn backup trong kết quả |
| Bước tay được báo như test native | Không ghi ranh giới mô phỏng | Báo rõ scheduler RAM, không IDBRequest/IDB events/đĩa thật |

Các cách sửa ở bảng có quy mô đúng bằng vấn đề đã nêu. Không dùng “xóa database rồi thử lại” để chữa một lỗi logic về ranh giới; thao tác ấy vừa không chứng minh điều cần biết vừa có thể gây mất dữ liệu trong bối cảnh khác.

## Bài thực hành

Các bài độc lập, chỉ dùng API `txLesson` và dữ kiện tổng hợp đã có. Mỗi bài tạo world mới, không ghép dữ liệu của bài trước. Không nối cổng native, không dùng tài khoản thật, không tăng quy mô hoặc thêm mạng để hoàn thành.

### Bài 1. Hai success chưa phải một complete

Viết hàm tạo ca ok, tiến đúng ba bước, rồi trả một object gồm số success, phase, cờ c1 và tổng. Viết assertion cho cả bốn giá trị. Sau đó tiến bước chốt và đối chiếu cả cặp. Kết quả cần chứng minh điểm phân biệt, không chỉ in một ảnh chụp cuối.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
function exerciseOne() {
  const {scenario} = globalThis.txLesson;
  const lab = scenario("ok").lab;
  for (let i = 0; i < 3; i += 1) lab.step();
  const before = lab.view();
  const result = {
    successes:before.transactions[0].results.filter(r=>r.status === "success").length,
    phase:before.transactions[0].phase,
    done:before.committed.cards[0].done,
    completed:before.committed.summary[0].completed
  };
  if (result.successes !== 2 || result.phase !== "running" || result.done !== false || result.completed !== 0) {
    throw new Error("Đã đánh đồng job với lượt chốt");
  }
  lab.step();
  const after = lab.view();
  if (after.transactions[0].phase !== "complete" || !after.committed.cards[0].done || after.committed.summary[0].completed !== 1) {
    throw new Error("Cặp không cùng chốt");
  }
  return result;
}
console.log(exerciseOne());
```

Hai success nằm ở results, còn committed vẫn cũ. Sau bước thứ tư, cùng một lần đổi bản chính chứa cả hai giá trị mới. Đây là bằng chứng của fixture, không phải số event native cần đếm.

</details>

### Bài 2. Hủy queued và hủy sau job

Tạo hai world từ ca cancel. World A hủy ngay khi queued. World B tiến start và một job rồi hủy. So sánh dữ liệu cuối, số result và reason. Yêu cầu: cả hai bản chính giữ nguyên, nhưng lịch sử của B có một success mà A không có.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
function exerciseTwo() {
  const make = () => globalThis.txLesson.scenario("cancel").lab;
  const a = make();
  const b = make();
  a.abort("T1");
  b.step(); b.step(); b.abort("T1");
  const av = a.view();
  const bv = b.view();
  if (JSON.stringify(av.committed) !== JSON.stringify(bv.committed)) throw new Error("Dữ liệu cuối khác");
  if (av.transactions[0].results.length !== 0 || bv.transactions[0].results.length !== 1) throw new Error("Mất khác biệt lịch sử");
  if (av.transactions[0].error !== "UserAbort" || bv.transactions[0].error !== "UserAbort") throw new Error("Lý do hủy sai");
  if (av.pending || bv.pending || a.step() || b.step()) throw new Error("Còn job sau hủy");
  return {queuedResults:0,runningResults:1,sameCommitted:true};
}
console.log(exerciseTwo());
```

Cùng bản chính không có nghĩa cùng đường đi. Bảo toàn lịch sử giúp giải thích vì sao người học đã thấy working thay đổi nhưng kết quả cuối không giữ thay đổi ấy.

</details>

### Bài 3. Phạm vi rời không làm mất thay đổi đã chốt

Tạo ca disjoint. Chứng minh sau hai bước có hai lượt running. Chạy hết bằng drain rồi kiểm cờ thẻ, tùy chọn, summary và revision. Giải thích tại sao không dùng yêu cầu tổng bằng một của ca ok cho bài này.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
function exerciseThree() {
  const {scenario,drain} = globalThis.txLesson;
  const lab = scenario("disjoint").lab;
  lab.step(); lab.step();
  if (!lab.view().transactions.every(t=>t.phase === "running")) throw new Error("Chưa cùng running");
  drain(lab);
  const v = lab.view();
  if (!v.committed.cards[0].done) throw new Error("Mất sửa cards");
  if (v.committed.prefs[0].density !== "compact") throw new Error("Mất sửa prefs");
  if (v.committed.summary[0].completed !== 0 || v.revision !== 2) throw new Error("Phạm vi thay đổi sai");
  return v.committed;
}
console.log(exerciseThree());
```

Mỗi ca có hợp đồng riêng. Hai writer ở đây sửa những store độc lập; summary nằm ngoài cả hai phạm vi. Bài kiểm khả năng giữ thay đổi của scope khác, không thực hiện nghiệp vụ đánh dấu hoàn thành kèm cập nhật tổng.

</details>

### Bài 4. So sánh ranh giới đúng và ranh giới sai

Viết hàm trả trạng thái cuối của ca ok và split. Không chỉ so hai record; kiểm cả danh sách phase và revision. Nêu vì sao `drain()` gọi sau khi tạo cả hai lượt không ghép split thành một giao dịch.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
function exerciseFour() {
  const {scenario,drain} = globalThis.txLesson;
  function end(name) {
    const lab = scenario(name).lab;
    drain(lab);
    const v = lab.view();
    return {done:v.committed.cards[0].done,total:v.committed.summary[0].completed,
      phases:v.transactions.map(t=>t.phase),revision:v.revision};
  }
  const ok = end("ok");
  const split = end("split");
  if (!ok.done || ok.total !== 1 || ok.phases.join() !== "complete" || ok.revision !== 1) throw new Error("Ca chung sai");
  if (!split.done || split.total !== 0 || split.phases.join() !== "complete,aborted" || split.revision !== 1) throw new Error("Ca tách sai");
  return {ok,split};
}
console.log(exerciseFour());
```

Drain chỉ đẩy lịch tới trạng thái không còn việc; nó không thay scope hoặc gộp working của các lượt. Cả hai trường hợp có revision bằng một nhưng ý nghĩa dữ liệu khác nhau, nên revision riêng lẻ không đủ để kiểm bất biến nghiệp vụ.

</details>

### Bài 5. Đọc một khóa chưa có dưới mode chỉ đọc

Tạo lab mới và một lượt readonly trên cards, get khóa `c3` vốn nằm trong tập khóa cho phép nhưng chưa có record. Kiểm `found`, value, phase và revision. Sau đó thử lập kế hoạch put dưới readonly và chứng minh không có lượt thứ hai bị nhận dở.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
function exerciseFive() {
  const {createLab,get,put,drain} = globalThis.txLesson;
  const lab = createLab();
  lab.plan("missing",["cards"],"readonly",[get("cards","c3")]);
  drain(lab);
  const result = lab.view().transactions[0].results[0];
  if (result.found !== false || result.value !== null || result.status !== "success") throw new Error("Nhầm thiếu record với lỗi job");
  let errorName = null;
  try {
    lab.plan("bad",["cards"],"readonly",[
      put("cards","c3",{id:"c3",label:"Streams",done:false})
    ]);
  } catch (e) { errorName = e.name; }
  const v = lab.view();
  if (errorName !== "ReadOnlyError" || v.transactions.length !== 1) throw new Error("Nhận dở kế hoạch sai");
  if (v.transactions[0].phase !== "complete" || v.revision !== 0) throw new Error("Lượt đọc sửa bản chính");
  return {found:result.found,value:result.value,errorName};
}
console.log(exerciseFive());
```

`null` ở đây là **biểu diễn kết quả thiếu của lab**, đi cùng `found: false`. Không gọi nó là giá trị native bắt buộc của `get()`: mô hình dùng envelope riêng để JSON hiển thị rõ trường thiếu. Kiểm cả status ngăn UI biến “không có record” thành “giao dịch bị lỗi”.

</details>

## Câu hỏi tự kiểm tra

1. Hai result success trong ca ok ở bước ba đủ để công bố cả cặp đã chốt chưa? Vì sao?
2. Nếu T2 abort, vì sao T1 complete trước đó không tự bị hoàn tác trong ca split?
3. Hai readonly cùng running có chứng minh browser đang đọc song song trên hai lõi CPU không?
4. Trong ca disjoint, vì sao commit chỉ thay dirty store thay vì cả ảnh chụp database?
5. Một object transaction còn được giữ trong biến có chứng minh native transaction đang active không?
6. Một complete của mô hình có cho phép nói “đã backup ra đĩa” hoặc chọn durability cho sản phẩm thực không?

<details>
<summary>Mở đáp án và giải thích</summary>

1. **Chưa.** Results mô tả tác vụ con. Trước bước chốt, committed vẫn cũ; ca commitFail cho thấy mọi job tốt mà cả lượt vẫn abort. Cần xem phase cuối ở đúng cấp.
2. **Vì ranh giới khác nhau.** Working của T2 không bao gồm thay đổi đã commit của T1. Drain không ghép giao dịch, và abort T2 không có quyền sửa lịch sử thành công của T1.
3. **Không.** Running là trạng thái của scheduler RAM. Nó giúp xem xung đột logic; không đo task, thread, I/O hoặc tốc độ engine. Bằng chứng native phải đến từ phép kiểm khác.
4. **Để giữ thay đổi của scope khác.** Working được chụp lúc bắt đầu. Thay cả ảnh cũ có thể làm mất store mà lượt khác vừa chốt; dirty chỉ ra phần lượt này thực sự sửa trong mô hình.
5. **Không.** Thời gian sống tham chiếu JavaScript khác cửa sổ nhận request của IndexedDB. Không suy từ khả năng giữ object của lab sang API native; cần đọc hợp đồng active/inactive và tránh chờ việc ngoài.
6. **Không.** Lab không có đĩa, cơ chế persistence hay bản sao độc lập. Nó chứng minh các bất biến RAM được test, không chứng minh độ bền hoặc khuyến nghị durability cho một yêu cầu chưa có dữ kiện.

</details>

## Checklist trước khi xuất bản

- [ ] Viết một câu bất biến sản phẩm trước khi chọn scope hoặc mode.
- [ ] Chỉ chọn quyền ghi khi thao tác thật sự cần thay đổi dữ liệu.
- [ ] Đưa các store phải cùng đúng vào cùng ranh giới, không chia chỉ để mỗi hàm ngắn hơn.
- [ ] Tách result của request khỏi kết quả terminal của giao dịch.
- [ ] Có phép kiểm mọi request thuận lợi nhưng commit không hoàn tất.
- [ ] Có phép kiểm hủy trước khi bắt đầu và sau một thay đổi working.
- [ ] Giữ lịch sử chẩn đoán nhưng không dùng nó thay dữ liệu đã chốt.
- [ ] Kiểm scope rời không ghi đè thay đổi ở store khác.
- [ ] Không để view hoặc đầu vào còn giữ tham chiếu mutable tới trạng thái nội bộ của fixture.
- [ ] Không coi biến transaction còn tồn tại là bằng chứng native transaction còn active.
- [ ] Dùng đúng nhãn “mô hình RAM”, không nói đã test IDB scheduler, durability hoặc đĩa.
- [ ] Giữ dữ liệu tổng hợp nhỏ, không thêm mạng, truy cập kho thật hoặc các thao tác xóa rộng.

## 9. Tổng kết

Điểm khó của transaction không nằm ở việc gọi nhiều request mà ở câu hỏi **những thay đổi nào cần có cùng một kết quả cuối**. Chế độ chỉ đọc thể hiện ý định, scope xác định phần dữ liệu có liên quan, còn ranh giới complete/abort quyết định lời hứa UI được phép đưa ra.

Phòng thí nghiệm làm các khoảng giữa đó nhìn thấy được: working đã đổi nhưng committed chưa đổi; results có success nhưng transaction vẫn có thể abort; hai giao dịch riêng không trở thành nguyên tử chung vì ứng dụng chờ cả hai. Từ đây, khi đọc mã native, hãy tìm mốc hoàn tất ở đúng cấp và giữ giới hạn bằng chứng rõ như cách đã làm với fixture.

## Tài liệu tham khảo

Các nguồn được đối chiếu ngày **17-12-2026**. Mã, record, giới hạn, scheduler, nhãn lỗi fixture và bài tập do bài tự thiết kế; không phải thuật toán triển khai IndexedDB hoặc polyfill. Editor’s Draft và tài liệu API có thể thay đổi.

1. [W3C Indexed Database API 3.0, Transactions và scheduling](https://w3c.github.io/IndexedDB/#transaction-concept): đối chiếu khái niệm mode, scope và phạm vi nguyên tử, đọc tiếp mục lịch giao dịch trong cùng đặc tả.
2. [MDN, IDBTransaction](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction): vòng đời active/inactive, lỗi giao dịch và ranh giới giữa task với tham chiếu object.
3. [MDN, IDBDatabase.transaction()](https://developer.mozilla.org/en-US/docs/Web/API/IDBDatabase/transaction): đầu vào scope/mode và các lựa chọn durability.
4. [MDN, IDBTransaction.objectStore()](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/objectStore): lấy handle store thuộc giao dịch, không nhầm schema database với scope.
5. [MDN, IDBRequest success event](https://developer.mozilla.org/en-US/docs/Web/API/IDBRequest/success_event): dấu mốc ở cấp request, dùng để phân biệt với kết quả giao dịch.
6. [MDN, IDBTransaction complete event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event): dấu mốc commit thành công để xem xét thông báo kết quả cuối.
7. [MDN, IDBTransaction.abort()](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort) và [abort event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort_event): tách ý định hủy, ngoại lệ trạng thái và thông báo đã abort.
8. [MDN, IDBTransaction.commit()](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/commit): khởi xướng commit không thay cho việc quan sát hoàn tất và không cần cho mọi giao dịch thông thường.
