# Vòng đời transaction và lỗi transaction không còn hoạt động

> **Trọng tâm bài học:** Xác định lúc nào còn được gửi request, thay vì xem một biến transaction còn tồn tại là một quyền sử dụng vô thời hạn. **Nguyên tắc cốt lõi:** Chuẩn bị công việc bên ngoài trước, giữ phần giao dịch ngắn và chỉ công bố kết quả ở mốc kết thúc phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `active`, `inactive`, `committing` và `finished` bằng quyền nhận request, không chỉ bằng tên trạng thái.
2. Giải thích vì sao còn request đang chờ vẫn chưa đủ để gửi thêm từ một tác vụ bất kỳ.
3. Đọc lỗi `TransactionInactiveError` cùng vị trí gọi; không sửa nhầm bằng cách đổi mode hoặc giữ thêm tham chiếu.
4. Tách giai đoạn chuẩn bị dữ liệu, gửi request và nhận kết quả cuối; không gắn một transaction với toàn bộ vòng đời màn hình.
5. Thiết kế lại luồng có công việc bên ngoài mà không giả định mọi kiểu `await` đều giống nhau.
6. Dùng một lịch RAM hữu hạn để kiểm tra quyền sở hữu, rollback và handle cũ, đồng thời nêu đúng điều chưa kiểm chứng trên trình duyệt.

## 1. Một biến vẫn còn, nhưng cửa đã đóng

Giả sử một trang học tập có một thẻ minh họa. Người học chọn nhãn trạng thái công khai của thẻ rồi bấm lưu. Trong một cách tổ chức dễ mắc lỗi, ứng dụng tạo transaction ngay khi người dùng mở hộp chỉnh sửa, giữ object store trong một biến, chờ người dùng suy nghĩ và cuối cùng mới gọi thao tác ghi.

Điểm sai của thiết kế không nằm ở việc biến mất tham chiếu. Biến có thể vẫn ở trong closure. Nó chỉ còn trỏ tới một handle thuộc lần làm việc trước, chứ không mang quyền tự mở lại lần đó.

Hãy tách ba thời gian:

- **Thời gian trải nghiệm:** người dùng có thể suy nghĩ hoặc sửa bản nháp khá lâu.
- **Thời gian chuẩn bị:** ứng dụng kiểm tra lựa chọn và dựng dữ liệu đầu vào.
- **Thời gian giao dịch:** một nhóm thao tác kho ngắn, có điểm kết thúc.

Trang có thể sống lâu hơn cả ba. Không vì vậy mà giao dịch phải sống bằng trang.

Bài này thuộc chương IndexedDB của nền tảng JavaScript trong trình duyệt. Trọng tâm là vòng đời và tổ chức mã, không lặp lại toàn bộ thiết kế database hay hệ thống khóa. Ví dụ chỉ có một bản ghi tổng hợp mang khóa giả định `card-1`. Ba giá trị cho phép là `draft`, `ready` và `done`; không có tên người, tài khoản, nội dung học thật hoặc thông tin xác thực.

### 1.1. Đầu ra cần quan sát được

Một câu trả lời “đã sửa lỗi” chưa đủ. Sau khi học, bạn cần chỉ ra được:

- Lời gọi nào tạo request, lời gọi nào ném lỗi đồng bộ trước khi request tồn tại.
- Cửa sổ tiếp nhận nào đã được dùng.
- Kết quả request nào đã có, kết quả transaction nào chưa có.
- Snapshot nào chỉ là tạm, snapshot nào đã được mô hình công bố.
- Vì sao một handle mới khác với việc đặt một tên biến mới cho handle cũ.

Không cần thử làm đầy kho, giữ giao dịch bằng vòng lặp hoặc đọc cơ sở dữ liệu của website đang dùng để trả lời các câu hỏi này.

## 2. Bản đồ ngắn từ nền tảng thật

Bảng sau là bản đồ khái niệm. Đây không phải một thuộc tính `transaction.state` có thể đọc trực tiếp từ API native; thuộc tính `state` xuất hiện trong lab sau là dụng cụ giảng dạy.

| Trạng thái khái niệm | Gửi request mới | Cách đọc trong bài |
| --- | --- | --- |
| `active` | Được, nếu các điều kiện khác cũng hợp lệ | Đang có cửa sổ tiếp nhận |
| `inactive` | Không | Còn sống nhưng không đang tiếp nhận |
| `committing` | Không | Đã bước sang quá trình chốt |
| `finished` | Không | Đã chốt hoặc đã hủy; không hồi sinh bằng handle cũ |

Theo [mô hình vòng đời của W3C IndexedDB](https://w3c.github.io/IndexedDB/#transaction-lifecycle), transaction được tạo ở `active`; khi chưa ở `committing`, việc phát sự kiện request liên quan mở một cửa sổ tiếp nhận, rồi transaction trở lại không tiếp nhận. Khi đủ điều kiện, nó có thể tự bước sang commit và cuối cùng kết thúc.

Điểm thực dụng: **còn sống khác với đang active**. Phân biệt này giải thích được ca khó hơn “đã complete rồi nên không ghi được”: một request khác vẫn đang chờ, nhưng lời gọi từ tác vụ ngoài vẫn không thuộc cửa sổ phù hợp.

### 2.1. Ba loại object không có cùng tuổi thọ sử dụng

- **Connection** là đường làm việc với database.
- **Transaction** gom công việc trong một phạm vi và một vòng đời.
- **Object store handle** gắn với transaction đã tạo ra nó.

Giữ connection để tạo giao dịch mới khác với giữ object store handle để dùng lại. Đổi tên `oldStore` thành `newStore` không tạo transaction mới. Bản thiết kế có thể lưu thông tin cần thao tác, nhưng không nên lưu một handle đã hết vòng đời như một service lâu dài.

### 2.2. Lỗi nào, ở lời gọi nào?

Tài liệu [`IDBObjectStore.put()`](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/put) liệt kê `TransactionInactiveError` khi transaction liên quan không active, bên cạnh những lỗi thuộc mode, khóa hay khả năng clone.

Vì thế cần ghi lại ít nhất:

| Dữ kiện | Ví dụ chẩn đoán có ích |
| --- | --- |
| Tên lỗi | `TransactionInactiveError` |
| Lời gọi đang thực hiện | Tạo request ghi bằng handle cũ |
| Nguồn callback hiện tại | Kết quả request liên quan, hay một nút bấm về sau? |
| Mốc cuối đã quan sát | Mới request success, hay đã complete/abort? |
| Cách xử lý đã làm | Bắt lỗi và giữ draft, hay đã xóa nhầm draft? |

Một lỗi tại `put` không có nghĩa mọi phương thức sẽ ném cùng tên. Chẳng hạn [`commit()` yêu cầu transaction active](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/commit); gọi sai mốc có thể là `InvalidStateError`. Đừng viết một tầng bắt lỗi đổi mọi thất bại thành “JSON hỏng” hoặc “hết dung lượng”.

## 3. Vì sao “cứ có await là hỏng” cũng chưa phải mô hình tốt?

`await` là cú pháp tiếp tục một hàm bất đồng bộ. Nó không phải tên một cửa sổ giao dịch.

Hai đoạn mã cùng có `await` có thể đợi những thứ khác nhau:

| Thứ đang đợi | Câu hỏi phải đặt trước khi gửi thêm request |
| --- | --- |
| Một Promise đã được giải quyết hoặc công việc thuần JavaScript | Continuation chạy ở microtask nào? Mốc cleanup liên quan đã đi qua chưa? |
| Promise do wrapper của request tạo | Wrapper giải quyết ở đâu, có giữ đúng ngữ nghĩa và không che lỗi cuối không? |
| Một công việc bên ngoài như người dùng xác nhận | Vì sao phải tạo transaction trước khi có đầu vào? |
| Một sự kiện độc lập xuất hiện về sau | Có còn một cửa sổ request hợp lệ cho transaction đó không? |

[HTML định nghĩa microtask checkpoint và bước cleanup IndexedDB](https://html.spec.whatwg.org/multipage/webappapis.html#perform-a-microtask-checkpoint). Vì có tích hợp này, suy luận chỉ bằng dòng chữ “sau await” bỏ mất thời điểm thực sự.

Bài này **không** đưa ra lời hứa rằng mọi Promise đều an toàn hoặc mọi microtask đều giữ giao dịch. Nó cũng không dùng scheduler Node để chứng minh lịch IndexedDB của trình duyệt. Quy tắc thiết kế đủ mạnh cho ví dụ là:

1. Chờ đầu vào không thuộc giao dịch trước.
2. Kiểm tra và dựng snapshot nhỏ.
3. Mở giao dịch khi đã sẵn sàng gửi công việc.
4. Nối thao tác phụ thuộc tại điểm xử lý thích hợp của cùng giao dịch.
5. Theo dõi kết quả cuối, rồi bỏ handle của lần đó.

Nếu bắt buộc tách thành hai giao dịch, phải coi dữ liệu đọc trước khoảng chờ là snapshot có thể cũ. Mở giao dịch mới không tự khôi phục tính nguyên tử xuyên qua khoảng chờ. Bài thực hành cuối sẽ dùng một sự thay đổi tuần tự nhỏ để làm rõ đánh đổi này.

### 3.1. Đừng sửa bằng cách giữ sống nhân tạo

Tạo request lặp vô hạn hoặc tăng công việc vô ích để tránh tự kết thúc làm mục tiêu bài toán bị đảo ngược. Người dùng muốn một thao tác lưu rõ kết quả, không muốn một tài nguyên bị giữ chỉ để closure còn dùng được.

Trong lab, tổng số request của một transaction bị giới hạn ở sáu. Không có nút “thêm đến khi còn sống”, không timer, không tải nền và không kiểm tra dung lượng.

### 3.2. Hai dòng thời gian cần vẽ riêng

Dòng thời gian A:

`chuẩn bị xong → begin → nhận request → nhận kết quả → chốt → báo kết quả`

Dòng thời gian B:

`begin → chờ thao tác ngoài → thử dùng lại store → lỗi → vẫn còn draft`

Vẽ cả mốc request lẫn mốc công bố giúp thấy lỗi mà không cần đo thời gian bằng mili giây. Cụm “đợi một chút” dễ khiến ta thử kéo timer; cụm “đã ra ngoài cửa sổ nhận request” dẫn đến sửa tổ chức mã.

## 4. Hợp đồng của lab: một lịch logic, không phải trình duyệt thu nhỏ

Lab dùng một database RAM với một bản ghi:

```json
{ "status": "draft", "revision": 0 }
```

Mỗi ca mới tạo một thế giới riêng. Không có dữ liệu được giữ sau khi tải lại hoặc bắt đầu lại. `revision` chỉ đếm các lần `put` mà mô hình đã xử lý trong transaction đó; nó không phải timestamp, key generator hay chứng nhận độ bền.

### 4.1. Bốn thao tác đặc biệt của mô hình

| Hàm lab | Ý nghĩa chính xác trong hợp đồng mẫu |
| --- | --- |
| `endCreation()` | Kết thúc cửa sổ tạo đã được bài đặt ra |
| `deliver()` | Xử lý tối đa một request và callback đồng bộ của nó |
| `finalize()` | Thực hiện bước chốt RAM riêng khi đã có đủ điều kiện |
| `inspect()` | Trả snapshot chẩn đoán độc lập, gồm trạng thái và lịch sử |

Đây **không phải** các phương thức của `IDBTransaction`. Người dùng bấm nút để điều khiển những mốc logic này. Bấm nút không khiến transaction native active trở lại; trong demo hoàn toàn không có transaction native.

“Chạy tác vụ ngoài” cũng là một nhãn mô phỏng. Callback được chạy đồng bộ khi bấm, nhưng mô hình cố ý không mở cửa sổ tiếp nhận cho nó. Không được dùng số lần bấm để kết luận một trình duyệt sẽ chọn cùng lịch task.

### 4.2. Các bất biến do ví dụ tự đặt

- Chỉ một transaction chưa kết thúc sở hữu database RAM tại một thời điểm.
- Mọi ca bắt đầu từ `draft / revision 0`.
- Một transaction nhận tối đa sáu request; mỗi request dùng một enum nhỏ.
- Request được lab xử lý theo thứ tự đã nhận.
- `staged` chỉ là bản đang làm trong transaction; `saved` chỉ đổi ở chốt thành công.
- Snapshot trả cho UI và callback là bản sao theo hai field cố định.
- Handle store luôn gắn với transaction cũ, kể cả khi có transaction mới.
- Hủy RAM dọn hàng đợi của transaction và giữ bản đã công bố trước đó.
- Lỗi commit là một fixture cố định, không gây lỗi thiết bị hay lỗi kho thật.

Những giới hạn này làm test xác định được. Chúng không biến code thành polyfill và cũng không mô tả đầy đủ khóa, isolation, clone, bubbling/cancel của event lỗi, đa tab hoặc I/O.

### 4.3. Sơ đồ quyền tiếp nhận

```mermaid
flowchart TD
  A[Chuẩn bị và kiểm tra đầu vào] --> B[begin trong mô hình]
  B --> C[active nhận request]
  C --> D[endCreation]
  D --> E{Còn request?}
  E -->|Có| F[inactive giữa hai kết quả]
  F --> G[deliver kết quả của request]
  G --> H{Đã explicit commit?}
  H -->|Chưa| I[active trong callback]
  I --> J{Thêm request phụ thuộc?}
  J -->|Có| K[Đưa vào hàng đợi hữu hạn]
  K --> F
  J -->|Không| L[Kết thúc callback]
  L --> E
  H -->|Rồi| M[Giữ committing không nhận thêm]
  C -->|commit chủ động| M
  E -->|Không| M
  M --> N[finalize khi hết request]
  N --> O{Chốt thành công?}
  O -->|Có| P[finished complete]
  O -->|Không| Q[finished aborted]
  I -->|Lỗi handler trong lab| Q
  F -->|Hủy trước committing| Q
```

Sơ đồ nói về các cạnh có trong lab. Không có cạnh từ `finished` quay lại `active`. Muốn một lần làm việc khác phải tạo transaction khác và lấy handle của chính lần đó.

## 5. Ví dụ hoàn chỉnh: phòng thí nghiệm vòng đời trong RAM

### 5.1. Cách chạy và tiêu chí chấp nhận

Lưu toàn bộ khối HTML sau thành một trang học tập riêng. Trang không có thư viện ngoài, không tài nguyên mạng và không chạm dữ liệu trình duyệt. Dùng một trình duyệt JavaScript hiện đại để xem giao diện; có thể kiểm tra core bằng Node như phần sau.

Thử trước hai ca:

1. Chọn **Tác vụ ngoài khi còn pending**, bấm Bắt đầu lại.
2. Bấm **Giao một kết quả**. Quan sát `pending = 1`, `state = inactive`.
3. Bấm **Chạy tác vụ ngoài**. Nhận tên lỗi, nhưng `total` không tăng.
4. Giao tiếp kết quả còn lại, rồi chốt. `saved` vẫn là `draft`.
5. Chuyển sang **Nối trong handler**, bắt đầu lại, giao hai lần và chốt. `saved` thành `ready`.

Một sản phẩm đạt yêu cầu không chỉ in ra tên lỗi. Nó phải thể hiện được việc từ chối không thêm request, phần đang chờ không tự cấp quyền và kết quả cuối phản ánh những thao tác thực sự được nhận.

### 5.2. Toàn bộ trang

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lab vòng đời transaction: chỉ RAM</title>
<style>
body { font: 1rem/1.5 system-ui, sans-serif; max-width: 68rem; margin: 2rem auto; padding: 0 1rem; }
label, button, select { font: inherit; }
button, select { margin: .3rem; padding: .5rem; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid; padding: 1rem; }
.notice { padding: 1rem; border: 2px solid; }
button:focus-visible, select:focus-visible { outline: 3px solid; outline-offset: 2px; }
</style>
</head>
<body>
<main id="life-lab">
<h1>Cửa sổ nhận request</h1>
<p class="notice">Mô phỏng thuần RAM. Không mở IndexedDB, không đọc kho trình duyệt,
không gửi mạng. Nút bấm chỉ di chuyển lịch logic do bài đặt ra.</p>
<label for="scenario">Ca thử</label>
<select id="scenario" data-id="scenario"></select>
<button type="button" data-id="start">Bắt đầu lại ca đã chọn</button>
<p data-id="hint"></p>
<div aria-label="Điều khiển mô hình">
<button type="button" data-id="next">Giao một kết quả</button>
<button type="button" data-id="outside">Chạy tác vụ ngoài</button>
<button type="button" data-id="finish">Chốt commit trong RAM</button>
<button type="button" data-id="abort">Hủy trong RAM</button>
</div>
<p role="status" data-id="status"></p>
<h2>Snapshot chẩn đoán của mô hình</h2>
<pre data-id="view"></pre>
<button type="button" data-id="test">Chạy kiểm thử mô hình</button>
<p role="status" data-id="checks"></p>
</main>
<script>
globalThis.lifeLesson = (() => {
  "use strict";
  const values = Object.freeze(["draft", "ready", "done"]);
  const copy = row => ({ status: row.status, revision: row.revision });
  function fault(name, message) {
    const error = new Error(message);
    error.name = name;
    return error;
  }

  function database({ failCommit = false } = {}) {
    let saved = { status: "draft", revision: 0 };
    let owner = null;
    function begin() {
      if (owner && owner.inspect().state !== "finished") {
        throw fault("BusyLabError", "Lab chỉ cho một transaction chưa kết thúc.");
      }
      const before = copy(saved);
      let staged = copy(before);
      let state = "active";
      let creationOpen = true;
      let outcome = null;
      let errorName = null;
      let total = 0;
      let results = 0;
      const queue = [];
      const history = ["create: active"];
      function log(message) {
        if (history.length < 60) history.push(message);
      }
      function requireActive() {
        if (state !== "active") {
          throw fault("TransactionInactiveError", "Không có cửa sổ nhận request.");
        }
      }
      function enqueue(kind, value, onSuccess) {
        requireActive();
        if (total === 6) throw fault("LabLimitError", "Tối đa sáu request.");
        if (onSuccess !== undefined && typeof onSuccess !== "function") {
          throw new TypeError("Callback phải là hàm nếu được truyền.");
        }
        const number = ++total;
        queue.push({ kind, value, onSuccess, number });
        log("queue " + number + ": " + kind);
        return Object.freeze({ number });
      }
      function abortInternal(name, why) {
        queue.length = 0;
        staged = copy(before);
        state = "finished";
        outcome = "aborted";
        errorName = name;
        log("abort: " + why);
      }
      function autoCommit() {
        if (state === "inactive" && queue.length === 0) {
          state = "committing";
          log("auto: committing");
        }
      }
      const store = Object.freeze({
        get(onSuccess) {
          return enqueue("get", null, onSuccess);
        },
        put(value, onSuccess) {
          requireActive();
          if (!values.includes(value)) {
            throw fault("DataError", "Lab chỉ nhận ba enum công khai.");
          }
          return enqueue("put", value, onSuccess);
        }
      });
      const tx = Object.freeze({
        store,
        endCreation() {
          if (!creationOpen) return false;
          creationOpen = false;
          if (state === "active") {
            state = "inactive";
            log("end creation: inactive");
          }
          autoCommit();
          return true;
        },
        deliver() {
          if (creationOpen || queue.length === 0 ||
              !["inactive", "committing"].includes(state)) return false;
          const request = queue.shift();
          if (state === "inactive") {
            state = "active";
            log("dispatch " + request.number + ": active");
          } else {
            log("dispatch " + request.number + ": still committing");
          }
          if (request.kind === "put") {
            staged = { status: request.value, revision: staged.revision + 1 };
          }
          const result = request.kind === "get" ? copy(staged) : "card-1";
          results += 1;
          log("success " + request.number + ": " + request.kind);
          try {
            if (request.onSuccess) request.onSuccess(result);
          } catch (error) {
            const detail = typeof error?.name === "string" ? error.name : "ThrownValue";
            if (state === "active") {
              abortInternal("AbortError", "handler " + detail);
            } else {
              log("handler exception after commit: " + detail);
            }
          }
          if (state === "active") {
            state = "inactive";
            log("end dispatch: inactive");
          }
          autoCommit();
          return true;
        },
        commit() {
          if (state !== "active") {
            throw fault("InvalidStateError", "commit cần active.");
          }
          state = "committing";
          log("explicit: committing");
        },
        abort() {
          if (state === "committing" || state === "finished") {
            throw fault("InvalidStateError", "Không thể hủy ở mốc này.");
          }
          abortInternal(null, "user");
        },
        finalize() {
          if (creationOpen || state !== "committing" || queue.length !== 0) {
            return false;
          }
          if (failCommit) {
            abortInternal("UnknownError", "fixed commit failure");
          } else {
            saved = copy(staged);
            state = "finished";
            outcome = "complete";
            log("complete: finished");
          }
          return true;
        },
        inspect() {
          return {
            state, creationOpen, pending: queue.length,
            total, results, outcome, errorName,
            staged: copy(staged), saved: copy(saved),
            history: history.slice()
          };
        }
      });
      owner = tx;
      return tx;
    }
    return Object.freeze({ begin, saved: () => copy(saved) });
  }

  const cases = Object.freeze([
    ["prepared", "Chuẩn bị trước", "Giao kết quả, rồi Chốt."],
    ["chain", "Nối trong handler", "Giao hai kết quả, rồi Chốt."],
    ["outside", "Tác vụ ngoài khi còn pending", "Giao một kết quả, chạy tác vụ ngoài, giao tiếp, rồi Chốt."],
    ["finished", "Dùng handle sau complete", "Giao, Chốt, rồi chạy tác vụ ngoài."],
    ["early", "Đóng cửa bằng commit", "Giao, quan sát lỗi request mới, rồi Chốt."],
    ["throw", "Handler ném lỗi", "Giao hai kết quả; quan sát rollback RAM."],
    ["commit-fail", "Lỗi ở bước chốt", "Giao, rồi Chốt; request success chưa phải complete."],
    ["empty", "Không có request", "Chốt ngay; không thể thêm request sau endCreation."],
    ["abort-gap", "Hủy giữa hai kết quả", "Giao một kết quả, rồi Hủy trong RAM."]
  ].map(row => Object.freeze(row)));

  function createCase(id) {
    if (!cases.some(row => row[0] === id)) throw new TypeError("Ca không hợp lệ.");
    const db = database({ failCommit: id === "commit-fail" });
    const errors = [];
    const external = [];
    const tx = db.begin();
    const store = tx.store;
    if (id === "prepared") {
      const preparedValue = "done";
      store.put(preparedValue);
    } else if (id === "chain") {
      store.get(row => {
        if (row.status === "draft") store.put("ready");
      });
    } else if (id === "outside") {
      store.get(() => external.push(() => store.put("done")));
      store.get();
    } else if (id === "finished") {
      store.get();
      external.push(() => store.put("done"));
    } else if (id === "early") {
      store.get(() => {
        try { store.put("done"); } catch (error) { errors.push(error.name); }
      });
      tx.commit();
    } else if (id === "throw") {
      store.put("ready");
      store.get(() => { throw fault("DemoHandlerError", "Lỗi giả định cố định."); });
    } else if (id === "commit-fail") {
      store.put("done");
    } else if (id === "abort-gap") {
      store.put("ready");
      store.get();
    }
    tx.endCreation();
    return Object.freeze({
      id, db, tx,
      runExternal() {
        const work = external.shift();
        if (!work) return false;
        try { work(); } catch (error) { errors.push(error.name); }
        return true;
      },
      inspect() {
        return { ...tx.inspect(), errors: errors.slice(), external: external.length };
      }
    });
  }
  return Object.freeze({ database, createCase, cases });
})();
</script>
<script>
function lifeTests() {
  "use strict";
  let count = 0;
  function equal(actual, expected, label) {
    count += 1;
    if (JSON.stringify(actual) !== JSON.stringify(expected)) {
      throw new Error(label + ": " + JSON.stringify(actual));
    }
  }
  function throws(work, name, label) {
    let found = "NO_ERROR";
    try { work(); } catch (error) { found = error.name; }
    equal(found, name, label);
  }
  function drain(tx) {
    for (let i = 0; i < 6; i += 1) {
      if (!tx.deliver()) break;
    }
  }
  let run = lifeLesson.createCase("prepared");
  equal(run.inspect().state, "inactive", "prepared starts inactive");
  equal(run.inspect().saved.status, "draft", "not saved on enqueue");
  equal(run.tx.finalize(), false, "cannot finalize before request");
  equal(run.tx.deliver(), true, "deliver put");
  equal(run.inspect().results, 1, "one request success");
  equal(run.inspect().staged.status, "done", "staged changed");
  equal(run.inspect().saved.status, "draft", "success is not complete");
  equal(run.inspect().state, "committing", "auto commit phase");
  throws(() => run.tx.store.put("ready"), "TransactionInactiveError", "committing rejects request");
  throws(() => run.tx.abort(), "InvalidStateError", "cannot abort committing");
  equal(run.tx.finalize(), true, "commit step");
  equal(run.inspect().outcome, "complete", "complete outcome");
  equal(run.db.saved(), { status: "done", revision: 1 }, "saved at complete");
  equal(run.tx.finalize(), false, "cannot finalize twice");
  equal(run.tx.endCreation(), false, "creation already ended");

  run = lifeLesson.createCase("chain");
  equal(run.inspect().pending, 1, "initial get");
  run.tx.deliver();
  equal(run.inspect().pending, 1, "handler enqueued put");
  equal(run.inspect().state, "inactive", "inactive between results");
  equal(run.inspect().total, 2, "two accepted requests");
  run.tx.deliver();
  run.tx.finalize();
  equal(run.db.saved(), { status: "ready", revision: 1 }, "chain committed");

  run = lifeLesson.createCase("outside");
  equal(run.runExternal(), false, "no external before first result");
  run.tx.deliver();
  equal(run.inspect().pending, 1, "one request still pending");
  equal(run.inspect().state, "inactive", "pending does not imply active");
  equal(run.inspect().external, 1, "outside task ready");
  equal(run.runExternal(), true, "outside attempt delivered");
  equal(run.inspect().errors, ["TransactionInactiveError"], "outside rejected");
  equal(run.inspect().total, 2, "rejected request not accepted");
  equal(run.inspect().outcome, null, "caught sync failure is not an abort");
  run.tx.deliver();
  run.tx.finalize();
  equal(run.db.saved().status, "draft", "no late write");

  run = lifeLesson.createCase("finished");
  run.tx.deliver();
  run.tx.finalize();
  equal(run.inspect().state, "finished", "finished before outside");
  run.runExternal();
  equal(run.inspect().errors, ["TransactionInactiveError"], "old handle cannot revive");
  equal(run.db.saved().revision, 0, "read transaction did not write");
  const replacement = run.db.begin();
  equal(replacement.inspect().state, "active", "new transaction has new window");
  throws(() => run.tx.store.put("ready"), "TransactionInactiveError", "old handle stays old");
  replacement.store.put("ready");
  replacement.endCreation();
  drain(replacement);
  replacement.finalize();
  equal(run.db.saved().status, "ready", "fresh handle works");

  run = lifeLesson.createCase("early");
  equal(run.inspect().state, "committing", "explicit commit before response");
  run.tx.deliver();
  equal(run.inspect().errors, ["TransactionInactiveError"], "commit seals callback chain");
  equal(run.inspect().total, 1, "no extra request");
  run.tx.finalize();
  equal(run.inspect().outcome, "complete", "caught callback exception");
  equal(run.db.saved().status, "draft", "only read was accepted");

  run = lifeLesson.createCase("throw");
  run.tx.deliver();
  equal(run.inspect().staged.status, "ready", "temporary write visible in tx");
  equal(run.db.saved().status, "draft", "outside snapshot unchanged");
  run.tx.deliver();
  equal(run.inspect().outcome, "aborted", "uncaught active-handler failure");
  equal(run.inspect().errorName, "AbortError", "model abort code");
  equal(run.inspect().pending, 0, "abort clears queue");
  equal(run.inspect().staged.status, "draft", "stage rolled back");
  equal(run.db.saved().revision, 0, "saved base preserved");
  equal(run.tx.deliver(), false, "no late result after abort");

  run = lifeLesson.createCase("commit-fail");
  run.tx.deliver();
  equal(run.inspect().results, 1, "request succeeded before commit failure");
  equal(run.tx.finalize(), true, "failure step consumed");
  equal(run.inspect().outcome, "aborted", "commit can fail in fixture");
  equal(run.inspect().errorName, "UnknownError", "fixed error");
  equal(run.db.saved().status, "draft", "failure preserves saved");

  run = lifeLesson.createCase("empty");
  equal(run.inspect().state, "committing", "empty begins commit");
  equal(run.inspect().total, 0, "empty no requests");
  throws(() => run.tx.store.get(), "TransactionInactiveError", "empty no reopened window");
  run.tx.finalize();
  equal(run.inspect().outcome, "complete", "empty completion");
  equal(run.db.saved().revision, 0, "empty no change");

  run = lifeLesson.createCase("abort-gap");
  run.tx.deliver();
  equal(run.inspect().state, "inactive", "abort from inactive");
  equal(run.inspect().staged.status, "ready", "stage before abort");
  run.tx.abort();
  equal(run.inspect().errorName, null, "explicit abort has null error");
  equal(run.inspect().outcome, "aborted", "explicit abort outcome");
  equal(run.db.saved().status, "draft", "explicit rollback");
  throws(() => run.tx.abort(), "InvalidStateError", "cannot abort twice");
  throws(() => run.tx.commit(), "InvalidStateError", "cannot commit finished");

  const db = lifeLesson.database();
  const tx = db.begin();
  throws(() => db.begin(), "BusyLabError", "one unfinished owner");
  equal(tx.deliver(), false, "creation is not delivery");
  throws(() => tx.store.put("unknown"), "DataError", "bounded value");
  throws(() => tx.store.get("callback"), "TypeError", "callback contract");
  equal(tx.inspect().total, 0, "bad arguments do not enqueue");
  tx.store.put("ready");
  tx.store.get(row => { row.status = "done"; });
  tx.endCreation();
  throws(() => tx.commit(), "InvalidStateError", "inactive commit fails");
  drain(tx);
  tx.finalize();
  equal(db.saved().status, "ready", "callback receives independent copy");
  const snapshot = tx.inspect();
  snapshot.saved.status = "done";
  snapshot.history.length = 0;
  equal(db.saved().status, "ready", "snapshot cannot mutate saved");
  equal(tx.inspect().history.length > 0, true, "snapshot history independent");
  throws(() => lifeLesson.createCase("other"), "TypeError", "known fixture only");
  return count;
}
</script>
<script>
(() => {
  "use strict";
  const root = document.getElementById("life-lab");
  const fields = Object.fromEntries(
    ["scenario", "start", "next", "outside", "finish", "abort", "test", "hint", "status", "view", "checks"]
      .map(id => [id, root.querySelector('[data-id="' + id + '"]')])
  );
  let current = null;
  function render(message) {
    const snapshot = current ? current.inspect() : null;
    fields.status.textContent = message;
    fields.view.textContent = snapshot ? JSON.stringify(snapshot, null, 2) : "Chưa có lượt mô phỏng.";
    fields.next.disabled = !snapshot || !snapshot.pending || snapshot.state === "finished";
    fields.outside.disabled = !snapshot || snapshot.external === 0;
    fields.finish.disabled = !snapshot || snapshot.state !== "committing" || snapshot.pending !== 0;
    fields.abort.disabled = !snapshot || !["active", "inactive"].includes(snapshot.state);
  }
  for (const [id, label] of lifeLesson.cases) {
    const option = document.createElement("option");
    option.value = id;
    option.textContent = label;
    fields.scenario.append(option);
  }
  function start() {
    current = lifeLesson.createCase(fields.scenario.value);
    fields.hint.textContent = lifeLesson.cases.find(row => row[0] === current.id)[2];
    render("Lượt RAM mới. Dữ liệu của lượt trước không được giữ.");
  }
  fields.start.addEventListener("click", start);
  fields.next.addEventListener("click", () => {
    if (current) current.tx.deliver();
    render("Đã giao tối đa một kết quả của mô hình.");
  });
  fields.outside.addEventListener("click", () => {
    if (current) current.runExternal();
    render("Đã chạy tối đa một tác vụ ngoài cửa sổ request.");
  });
  fields.finish.addEventListener("click", () => {
    if (current) current.tx.finalize();
    render("Đã thử bước chốt; xem outcome, không chỉ xem results.");
  });
  fields.abort.addEventListener("click", () => {
    try {
      if (current) current.tx.abort();
      render("Đã thử hủy RAM.");
    } catch (error) {
      render("Hủy không thực hiện: " + error.name);
    }
  });
  fields.test.addEventListener("click", () => {
    try {
      fields.checks.textContent = lifeTests() + " assertions PASS trong mô hình.";
    } catch (error) {
      fields.checks.textContent = "FAIL: " + error.message;
    }
  });
  start();
})();
</script>
</body>
</html>
```

### 5.3. Chín ca và kết quả mong đợi

| Ca | Lịch thao tác tối thiểu | Điểm cần đối chiếu |
| --- | --- | --- |
| Chuẩn bị trước | Giao → Chốt | `staged` đổi trước `saved`; sau chốt mới `done / 1` |
| Nối trong handler | Giao → Giao → Chốt | Callback của get được nhận thêm put; cuối cùng `ready / 1` |
| Tác vụ ngoài khi còn pending | Giao → Ngoài → Giao → Chốt | Còn một request mà lời gọi ngoài vẫn bị từ chối |
| Dùng handle sau complete | Giao → Chốt → Ngoài | Có lỗi, bản đã công bố vẫn `draft / 0` |
| Đóng cửa bằng commit | Giao → Chốt | Get vẫn có kết quả; callback không thêm được put |
| Handler ném lỗi | Giao → Giao | Stage đã đổi bị bỏ; outcome là `aborted` |
| Lỗi ở bước chốt | Giao → Chốt | Có request success nhưng không có complete |
| Không có request | Chốt | Lần trống cũng đi đến kết thúc; không đợi UI vô hạn |
| Hủy giữa hai kết quả | Giao → Hủy | Hủy ở inactive trước committing; saved được giữ |

Các nút tự vô hiệu hóa dựa trên snapshot lab. Guard trong core vẫn cần vì disabled không phải cơ chế bảo vệ logic. Bạn có thể gọi core từ kiểm thử mà không có DOM, nên core phải tự từ chối thao tác sai.

Nếu bấm không theo lịch khuyến nghị, hãy giải thích snapshot thực nhận, không sửa số liệu để khớp bảng. Ví dụ ở ca “Dùng handle sau complete”, chạy tác vụ ngoài trước Chốt kiểm tra một mốc không tiếp nhận sớm hơn. Lỗi vẫn có thể giống tên, nhưng bằng chứng không còn là “đã complete”.

### 5.4. Ba quyết định thiết kế phải giữ khi đọc demo

**Một, quyền thuộc transaction chứ không thuộc tên biến.** `store` đóng trên các biến của transaction đã tạo ra nó. Database có thể cho `begin()` lần mới sau khi chủ cũ kết thúc, nhưng store cũ không được gắn lại. Bài không có phương thức `activate` công khai.

**Hai, tách xử lý request và công bố kết quả.** `deliver()` tăng `results` và có thể thay `staged`. Chỉ `finalize()` thành công mới thay `saved`. Ca lỗi chốt làm sự tách này quan sát được mà không cần gây I/O lỗi.

**Ba, làm thời điểm thành đầu vào kiểm thử.** `endCreation`, giao kết quả, tác vụ ngoài và chốt đều là các hành động hữu hạn. Không cần chờ một khoảng ngẫu nhiên, tải một tài nguyên hoặc đợi CPU bận để tạo lỗi. Đổi sang adapter native phải thiết kế lại kiểm thử, không được mang nguyên bằng chứng RAM sang.

Chi phí của ba quyết định là có nhiều tên và hai snapshot hơn một ví dụ chỉ gồm vài lời gọi. Lợi ích là mỗi nhãn “thành công”, “đang chờ”, “bị từ chối” có một điều kiện giải thích được.

## 6. Đọc sâu theo các đường khó

### 6.1. Pending không phải giấy phép

Ca `outside` nhận hai get trong cửa sổ tạo. Sau kết quả thứ nhất, callback đã đặt một hàm vào hàng “ngoài”, còn get thứ hai chưa được xử lý.

Ở thời điểm đó:

- `pending = 1` chứng minh vẫn còn công việc trong hàng.
- `state = inactive` chứng minh core hiện không tiếp nhận.
- `total = 2` là số request đã được nhận, không phải số lần ứng dụng từng thử gọi.
- Chạy hàm ngoài ghi tên lỗi vào `errors`; `total` vẫn là 2.

Sự kết hợp này quan trọng hơn việc chụp một lỗi sau khi mọi thứ đã kết thúc. Nó loại bỏ cách giải thích sai rằng “chỉ cần giữ một request bất kỳ đang pending là mọi callback được dùng chung transaction”.

Trong core, việc bắt lỗi đồng bộ ở `runExternal` chỉ giữ cho giao diện tiếp tục hoạt động. Nó không làm một request bị từ chối biến thành request được nhận. Nếu UI hiển thị “đã lưu” sau nhánh catch, UI đang tự tạo một kết quả không có trong mô hình.

### 6.2. Cùng transaction, nhưng không phải lúc nào callback cũng được nối thêm

Ca `chain` cần đọc trước khi quyết định viết. Nó nối put trực tiếp trong callback mà lab mở ở active. Khi callback kết thúc, phần việc mới đã ở trong hàng.

Ca `early` chủ động gọi `commit()` ngay sau khi nhận get. Trong lab, state đã là `committing` khi get được giao kết quả. Callback vẫn được gọi, nhưng thử tạo put bị từ chối và được bắt. Hai hiện tượng này không mâu thuẫn:

1. Một request đã được nhận vẫn có thể trả kết quả.
2. Quyền nhận request mới đã đóng.

Bởi vậy không nên chèn commit chủ động vào giữa một chuỗi mà ta còn định mở rộng khi có kết quả. Trong thiết kế mẫu, chỉ dùng nó khi toàn bộ công việc cần nhận đã được quyết định.

Đừng biến `commit()` thành một hàm đồng nghĩa với “đã xong”. Nó không thay cho nhánh nhận kết quả cuối. [Sự kiện `complete` của IDBTransaction](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event) là tín hiệu hoàn tất thành công của giao dịch, không phải tên của mỗi request.

### 6.3. Hủy khác với từ chối request

Ở ca `abort-gap`, request put đã chạy vào stage. Get phía sau còn trong hàng. Hủy RAM tại inactive làm:

- Loại phần request còn lại.
- Đưa stage về bản trước transaction.
- Đặt outcome `aborted`.
- Giữ `saved` nguyên vẹn.
- Ghi `errorName = null` cho lần hủy chủ động của lab.

`null` ở trường lỗi không phải một nhãn thành công. Cần xét outcome. Tài liệu [`abort()`](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort) mô tả hành động hủy và các giới hạn thời điểm của nó. Lab nêu riêng việc gọi hủy khi đã `committing` hoặc `finished` là không được phép.

Ngược lại, lỗi đồng bộ đã bắt ở ca `outside` không tự chuyển outcome thành aborted trong mô hình. Viết “có bất kỳ exception nào thì transaction chắc chắn abort” cũng quá rộng. Cần biết lỗi phát ra từ thao tác nào và đang được xử lý theo đường nào.

### 6.4. Lỗi trong callback và lỗi ở lúc commit

`throw` tạo một lỗi cố định trong callback khi đang active. Core mô hình hóa kết quả hủy và rollback RAM. `commit-fail` để request thành công rồi làm bước chốt thất bại bằng cờ fixture. Hai ca đều giữ saved, nhưng đi qua lịch khác nhau.

Ứng dụng không nên mất bản nháp chỉ vì đã có một request success. Một cách đặt nhãn ít gây hiểu nhầm hơn:

| Bằng chứng | Nhãn phù hợp trong UI mẫu |
| --- | --- |
| Request đã nhận, chưa có kết quả | Đang xử lý trong lượt hiện tại |
| Request có kết quả, chưa chốt | Đã xử lý request; chưa có xác nhận cuối |
| Outcome complete | Đã chốt trong mô hình RAM |
| Outcome aborted | Lượt này không được chốt; giữ lựa chọn để sửa hoặc thử lại |
| Lời gọi bị từ chối trước nhận request | Chưa thực hiện thao tác đó |

Không cần dùng những nhãn dài này trong sản phẩm thật. Điều cần giữ là ranh giới ý nghĩa, nhất là không dùng một chữ “xong” cho tất cả.

### 6.5. Những chỗ cố ý không giống native

Cần biết chính xác mô hình đã cắt bỏ gì:

- `fault()` tạo `Error` rồi đặt `name`, không tạo đối tượng `DOMException` native.
- `DataError` trong lab là cách biểu diễn giới hạn ba enum của bài, không phải toàn bộ thuật toán kiểm khóa native.
- `endCreation()` là ranh giới do kiểm thử gọi, không phải một API để điều khiển event loop.
- `deliver()` chỉ chạy callback đồng bộ. Nó không xử lý Promise do callback trả về, microtask checkpoint hoặc event bubbling.
- Lỗi request có thể hủy mặc định, hủy mặc định có thể được xử lý trong những điều kiện cụ thể của native; lab không có hệ thống event lỗi để mô phỏng các trường hợp đó.
- `abortInternal` chuyển snapshot ngay trong một lời gọi lab, không mô phỏng thời điểm phát sự kiện abort thật.
- `UnknownError` ở ca lỗi commit chỉ là mã cố định để phân biệt nhánh; không dự đoán tên mọi lỗi I/O.
- `BusyLabError` và `LabLimitError` là lỗi riêng của ví dụ.
- Mô hình chỉ cho một chủ chưa kết thúc. Không mô phỏng lịch giao dịch đồng thời giữa nhiều scope.
- Bản sao hai field không phải structured clone tổng quát.
- `saved` vẫn chỉ là biến RAM. Complete của lab không chứng minh dữ liệu có trên đĩa hay có bản sao dự phòng.

Nếu cần hành vi chưa nằm trong danh sách đã mô phỏng, câu trả lời đúng là “lab chưa kiểm chứng”, không phải “đã chạy 75 assertions nên native cũng phải như vậy”.

## 7. Tổ chức lại một luồng ứng dụng

Một hàm xử lý nút lưu nên giữ một quyền sở hữu rõ ràng cho mỗi lượt:

| Giai đoạn | Có thể giữ | Không nên giữ thay cho kết quả |
| --- | --- | --- |
| Người dùng sửa | Draft nhỏ trong UI | Handle transaction cũ |
| Chuẩn bị | DTO đã kiểm tra, ý định lưu | Một giao dịch chờ người dùng vô hạn |
| Gửi công việc | Handle của transaction mới tạo | Promise không liên quan để “giữ sống” |
| Đợi kết quả cuối | Bộ nhận complete/abort của lượt đó | Chỉ cờ request success |
| Đã kết thúc | Outcome và snapshot cần hiển thị | Store cũ cho lần lưu tiếp |

### 7.1. Snapshot khi người dùng còn được sửa

Nếu UI cho tiếp tục gõ trong lúc một lần lưu đang chờ kết quả, cần chốt nội dung của lần lưu thành snapshot riêng. Không nên khi hoàn tất mới lấy giá trị ô nhập hiện tại rồi ghi vào nhãn “đã lưu”, vì đó có thể là một bản khác.

Lab không có ô nhập tự do; ba enum làm các nhánh nhỏ và kiểm tra được. Nhưng kiến trúc đã giữ cùng một ranh giới: giá trị enqueue thuộc request đã nhận, snapshot inspect không mở quyền sửa trực tiếp.

Một bài kiểm thử thích hợp là sửa object snapshot trả từ inspect rồi đọc lại saved. Bản đã công bố phải không đổi. Điều này chứng minh boundary do code copy định nghĩa, không chứng minh structured clone của native.

### 7.2. Khi bắt buộc làm công việc ngoài giữa hai lần truy cập kho

Có hai lựa chọn thiết kế khác nhau:

**Chuẩn bị trước khi mở:** phù hợp nếu đầu vào không phụ thuộc bản ghi trong kho. Đây là đường đơn giản của ca `prepared`.

**Đọc một snapshot, làm công việc ngoài, rồi mở lần mới:** cần nếu đầu vào phụ thuộc dữ liệu đã đọc. Khi quay lại, đọc và kiểm tra lại điều kiện trong lần mới. Nếu điều kiện không còn phù hợp, báo xung đột hoặc để người dùng chọn lại. Đừng ghi đè chỉ vì “lúc bắt đầu nó là draft”.

Cách thứ hai không bảo đảm cả quãng công việc là một giao dịch. Nó là hai lần làm việc có một ranh giới cần thừa nhận. Phần recheck trong bài thực hành dùng mô hình tuần tự một chủ; chưa chứng minh lịch concurrent native.

### 7.3. Không retry vô điều kiện bằng handle cũ

Sau khi bắt `TransactionInactiveError`, gọi lại cùng hàm với cùng store cũ chỉ lặp lại lý do thất bại. Mở transaction mới có thể là một phần của cách sửa, nhưng phải dựng lại thao tác từ ý định và kiểm tra lại dữ liệu, không tái phát mù một closure cũ.

Với demo, một lần nhấn Bắt đầu lại tạo thế giới RAM mới, nên nó là reset lab, không phải retry nghiệp vụ. Hãy giữ hai khái niệm này riêng khi diễn giải ảnh chụp kết quả.

## 8. Kiểm thử theo điều muốn chứng minh

Bộ `lifeTests` đã nằm trong trang. Bấm nút kiểm thử sẽ chạy các fixture mới, không làm thay đổi ca đang xem. Khi core và hàm test đã được nạp trong môi trường JavaScript riêng, có thể gọi:

```js
const verified = lifeTests();
if (verified !== 75) throw new Error("Số assertion công bố đã đổi: " + verified);
console.log("Mô hình vòng đời:", verified, "assertions PASS");
```

Nếu dùng Node, chỉ nạp các phần core và test của bài vào một lượt chạy riêng; không nạp script UI vì Node không có DOM trình duyệt. Không cần cài package hay nối vào một database.

### 8.1. Ma trận bằng chứng

| Điều cần chứng minh | Kiểm tra trong lab | Chưa được suy ra |
| --- | --- | --- |
| Còn pending nhưng ngoài cửa sổ | Chạy outside sau kết quả thứ nhất | Lịch đa tab native |
| Request success chưa phải complete | So staged/saved trước finalize | Độ bền đĩa |
| Handle cũ không hồi sinh | Dùng store cũ sau khi begin mới | Tất cả lỗi do đóng connection |
| Từ chối không nhận request | So total trước/sau lời gọi lỗi | Toàn bộ thứ tự kiểm lỗi native |
| Chuỗi phụ thuộc vẫn có thể nối | Handler get enqueue put | Mọi wrapper Promise đều đúng |
| Commit chủ động đóng đầu vào | early vẫn trả get nhưng từ chối put mới | Tối ưu hiệu năng của từng engine |
| Hủy giữ bản công bố | abort-gap, throw, commit-fail | Cách engine phục hồi sau crash |
| UI không tự sửa core | Snapshot copy rồi sửa ở phía gọi | Mọi kiểu object đều được clone |

### 8.2. Tiêu chí kiểm thử không phụ thuộc thời gian máy

Mỗi ca có số request rất nhỏ và cố định. Hàm drain trong test dừng sau tối đa sáu lần. Test không được dựa vào “chờ lâu hơn chắc được”, không tạo request vô hạn và không đo throughput.

Ngoài số assertion, xem điểm quan sát: một test chỉ gọi hàm không ném lỗi chưa chứng minh saved đúng. Một test chỉ thấy errorName cũng chưa chứng minh queue không tăng. Kiểm tra đúng bất biến giúp số lượng test có ý nghĩa.

### 8.3. Phạm vi xác minh của bài

Mã đã lưu được kiểm tra trên **Node v24.24.0**: **75 assertions công bố**, **110 assertions logic/biên bổ sung** và **32 assertions DOM/event-shim** đều PASS. Cả năm lời giải thực thi PASS; ba script HTML, sáu khối JS độc lập và JSON được parse/compile. Bẫy truy cập trong kiểm thử UI ghi nhận **0 truy cập kho native và 0 lời gọi mạng**. Những kết quả này được báo tách khỏi chạy trình duyệt thật.

**Không được xem là đã kiểm thử:** IndexedDB native, lịch task/microtask của engine, transaction isolation đa scope, nhiều tab, quota, quyền truy cập, I/O, reload, crash, CSS rendering, bàn phím, công nghệ hỗ trợ hoặc hiệu năng. Không có lời gọi mạng hay truy cập kho native trong demo.

Muốn đối chiếu một ứng dụng thật, cần một bộ kiểm thử riêng cho adapter và môi trường đã chọn. Bài không yêu cầu bạn nối lab này với dữ liệu đang dùng để hoàn thành kiến thức.

### 8.4. Kiểm duyệt độc lập trước khi chốt bài

Vòng rà soát thứ hai chạy lại chính mã lấy từ Markdown trên **Node v24.24.0**: **75 assertions công bố**, **171 assertions logic/biên độc lập** và **90 assertions DOM/event-shim** đều PASS. Chín đơn vị JavaScript/script được compile, JSON được parse và cả năm lời giải được thực thi. Hai biến thể sai chỉ tạo trong bộ nhớ kiểm thử — bỏ guard active và công bố saved ngay khi xử lý put — đều bị bộ test công bố phát hiện. Không thay mã gốc để tạo bằng chứng này; bẫy kiểm thử ghi nhận **0 truy cập kho native và 0 lời gọi mạng**.

Phần nguồn được đọc độc lập ở các mục vòng đời, commit/abort và phát sự kiện của W3C IndexedDB, cùng bước cleanup trong microtask checkpoint của WHATWG HTML. Đối chiếu này kiểm tra cách diễn giải; nó không biến scheduler RAM thành phép thử lịch task/microtask native. Đặc biệt, kết quả của một callback đồng bộ trong lab không chứng nhận hành vi của Promise wrapper, và việc complete trong RAM không chứng minh độ bền của một kho thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hậu quả | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Biến store vẫn còn nên cho rằng dùng tiếp được | Trộn tuổi thọ object với quyền của transaction | Tạo lần mới và lấy handle mới; test store cũ vẫn bị từ chối |
| Thấy pending lớn hơn zero là cho mọi callback ghi | Trộn công việc chưa xong với cửa sổ active | Chạy ca outside trước kết quả thứ hai; total không tăng |
| Đổi readonly sang readwrite để sửa mọi lỗi | Nhầm mode với trạng thái vòng đời | Ghi tên lỗi và lời gọi; kiểm riêng quyền ghi và thời điểm |
| Bắt được lỗi rồi UI vẫn báo đã lưu | Bắt lỗi bị hiểu là thao tác được nhận | So total, outcome và saved; giữ draft ở nhánh thất bại |
| Coi request success là kết quả cuối | Bỏ qua bước chốt còn có thể thất bại | Dùng ca commit-fail; chỉ outcome cuối cho nhãn xác nhận |
| Đặt commit ngay khi nhận get rồi còn định nối put | Đóng đầu vào trước khi có đủ công việc | Nối phần phụ thuộc trước, hoặc thiết kế lại các mốc |
| Gọi abort sau khi committing để mong rollback theo ý muốn | Xem hủy như thao tác luôn được phép | Xử lý nhánh không thể hủy, không hứa trạng thái chưa xác nhận |
| Kết luận mọi await đều hỏng hoặc đều an toàn | Bỏ qua thứ đang đợi và tích hợp event loop | Chuyển chuẩn bị ra ngoài; kiểm wrapper theo tài liệu, không đoán theo cú pháp |
| Lặp request giả để giữ transaction | Sửa triệu chứng bằng giữ tài nguyên vô ích | Giữ giao dịch ngắn, giới hạn fixture và tách công việc ngoài |
| Mở transaction mới nhưng vẫn dùng store cũ | Chỉ thay owner trong đầu, chưa thay handle | Test hai handle song song sau lần cũ kết thúc |
| Đọc trước khoảng chờ rồi ghi đè ở lần mới | Snapshot cũ bị coi là hiện trạng | Recheck điều kiện ở lần mới, có nhánh conflict |
| Mang kết quả Node RAM thành chứng nhận native | Nhầm mô hình do bài định nghĩa với engine trình duyệt | Công bố rõ API, fixture và các mục NOT_TESTED |

## Bài thực hành

Mỗi bài dùng một thế giới RAM mới và đúng các enum đã cho. Không thay mock bằng IndexedDB thật, không thêm tài nguyên ngoài hoặc tăng tải. Hãy viết dự đoán trước khi mở lời giải.

### Bài 1. Còn sống nhưng không nhận thêm

Dùng ca `outside`. Giao đúng một kết quả rồi ghi lại `state`, `pending` và `total`. Chạy tác vụ ngoài, ghi lại tên lỗi và total mới. Sau đó giao kết quả còn lại và chốt.

Yêu cầu: kết luận phải giải thích được cả pending lớn hơn zero lẫn việc request không được nhận. Không được chỉ viết “transaction đã hết”.

### Bài 2. Chuẩn bị trước khi tạo transaction

Viết `prepareAndStart(factory, input)` chỉ chấp nhận một trong ba enum. Đầu vào sai phải bị từ chối **trước khi gọi factory**. Đầu vào đúng mới tạo database RAM, bắt đầu một transaction và nhận một put.

Kiểm tra factory được gọi zero lần cho input sai, một lần cho input đúng. Request được nhận chưa được coi là đã công bố saved.

### Bài 3. Handle mới không sửa handle cũ

Hoàn tất ca `finished`. Bắt đầu một transaction mới trên cùng database RAM. Trong cửa sổ tạo mới, thử put bằng store cũ và store mới.

Chứng minh store cũ vẫn bị từ chối, store mới nhận đúng một request. Sau khi giao/chốt, saved phải là `ready / 1`.

### Bài 4. Hai phương thức, hai loại lỗi

Tạo transaction, nhận một get, rồi kết thúc cửa sổ tạo. Trong mốc inactive còn pending, thử `store.put("ready")` và `tx.commit()`, bắt riêng lỗi của từng lời gọi. Sau đó hủy chủ động trong RAM.

Chứng minh lỗi đồng bộ không làm total tăng; lần hủy được ghi ở outcome chứ không suy bằng `errorName` khác null.

### Bài 5. Khoảng chờ làm snapshot cũ đi

Đọc một giá trị giả định `draft`. Trong một lượt tiếp theo của cùng database RAM, chốt `done`. Sau đó tạo một lượt mới với ý định “chỉ chuyển draft thành ready”.

Viết một read-check-write nhỏ trong cửa sổ callback của lượt mới: nếu giá trị hiện tại khác expected thì báo `conflict` và không nhận put; nếu đúng mới nhận put. Kiểm tra kết quả cuối vẫn `done`.

Giải thích vì sao mở lần mới không làm snapshot draft trước khoảng chờ trở lại đúng.

<details>
<summary>Mở lời giải Bài 1–5 và giải thích</summary>

Các đoạn dưới chạy sau core `lifeLesson` trong môi trường riêng. Mỗi đoạn tự dựng fixture nhỏ, không dùng ca đang xem trên UI.

### Lời giải Bài 1

```js
(() => {
  const run = lifeLesson.createCase("outside");
  run.tx.deliver();
  const before = run.inspect();
  run.runExternal();
  const after = run.inspect();
  if (before.state !== "inactive" || before.pending !== 1 ||
      before.total !== 2 || after.total !== 2 ||
      after.errors[0] !== "TransactionInactiveError") {
    throw new Error("Chưa phân biệt được pending và active.");
  }
  run.tx.deliver();
  run.tx.finalize();
  if (run.db.saved().status !== "draft") throw new Error("Có ghi ngoài dự kiến.");
  return { state: before.state, pending: before.pending, accepted: after.total };
})();
```

Lỗi được quan sát trước khi giao get thứ hai, nên “không có công việc nào còn tồn tại” không phải lời giải thích đúng. Cửa sổ và hàng đợi là hai dữ kiện khác nhau.

### Lời giải Bài 2

```js
(() => {
  function prepareAndStart(factory, input) {
    if (!["draft", "ready", "done"].includes(input)) {
      throw new TypeError("Chọn một enum hợp lệ trước.");
    }
    const prepared = Object.freeze({ status: input });
    const db = factory();
    const tx = db.begin();
    tx.store.put(prepared.status);
    tx.endCreation();
    return { db, tx };
  }
  let calls = 0;
  const factory = () => { calls += 1; return lifeLesson.database(); };
  let rejected = false;
  try { prepareAndStart(factory, "other"); } catch (error) {
    rejected = error.name === "TypeError";
  }
  if (!rejected || calls !== 0) throw new Error("Đã mở trước khi kiểm tra.");
  const run = prepareAndStart(factory, "done");
  if (calls !== 1 || run.db.saved().status !== "draft") {
    throw new Error("Nhận request chưa phải saved.");
  }
  run.tx.deliver();
  run.tx.finalize();
  if (run.db.saved().status !== "done") throw new Error("Chốt sai.");
  return calls;
})();
```

Kiểm tra đầu vào diễn ra trước tài nguyên có vòng đời ngắn. Nếu bước chuẩn bị cần chờ một việc khác, hãy hoàn thành bước đó trước khi gọi phần tạo của thiết kế, thay vì giữ một store qua khoảng chờ.

### Lời giải Bài 3

```js
(() => {
  const run = lifeLesson.createCase("finished");
  run.tx.deliver();
  run.tx.finalize();
  const fresh = run.db.begin();
  let oldError = null;
  try { run.tx.store.put("ready"); } catch (error) { oldError = error.name; }
  fresh.store.put("ready");
  if (oldError !== "TransactionInactiveError" || fresh.inspect().total !== 1) {
    throw new Error("Handle cũ đã bị dùng nhầm.");
  }
  fresh.endCreation();
  fresh.deliver();
  fresh.finalize();
  const saved = run.db.saved();
  if (saved.status !== "ready" || saved.revision !== 1) throw new Error("Sai bản chốt.");
  return saved;
})();
```

Cùng database không có nghĩa cùng transaction. Handle cũ vẫn đóng trên cùng state finished của nó. Bài không cấp một thao tác đổi chủ cho handle.

### Lời giải Bài 4

```js
(() => {
  const tx = lifeLesson.database().begin();
  tx.store.get();
  tx.endCreation();
  const names = [];
  for (const operation of [() => tx.store.put("ready"), () => tx.commit()]) {
    try { operation(); } catch (error) { names.push(error.name); }
  }
  if (names.join("/") !== "TransactionInactiveError/InvalidStateError" ||
      tx.inspect().total !== 1 || tx.inspect().outcome !== null) {
    throw new Error("Đã gộp các đường lỗi không tương đương.");
  }
  tx.abort();
  const result = tx.inspect();
  if (result.outcome !== "aborted" || result.errorName !== null) {
    throw new Error("Null error không phải complete.");
  }
  return names;
})();
```

`commit` có điều kiện vào riêng. Ở lab, việc bắt hai lỗi đồng bộ không tự ghi thêm request hay tự chốt. Sau đó một hành động hủy rõ ràng mới tạo outcome aborted.

### Lời giải Bài 5

```js
(() => {
  const db = lifeLesson.database();
  const snapshotBeforeGap = "draft";
  const intervening = db.begin();
  intervening.store.put("done");
  intervening.endCreation();
  intervening.deliver();
  intervening.finalize();

  const tx = db.begin();
  let decision = "pending";
  tx.store.get(row => {
    if (row.status !== snapshotBeforeGap) {
      decision = "conflict";
      return;
    }
    decision = "accepted";
    tx.store.put("ready");
  });
  tx.endCreation();
  tx.deliver();
  tx.finalize();
  if (decision !== "conflict" || tx.inspect().total !== 1 ||
      db.saved().status !== "done") {
    throw new Error("Snapshot cũ đã ghi đè hiện trạng.");
  }
  return { decision, saved: db.saved() };
})();
```

Read-check-write của lượt cuối không nối ngược về lần đọc trước khoảng chờ. Nó chỉ phát hiện điều kiện của ý định không còn đúng trong fixture tuần tự. Không có transaction xuyên qua khoảng chờ, và kết quả này chưa chứng minh một cơ chế compare-and-swap native.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao `pending = 1` chưa đủ để cho một callback ngoài gửi thêm request?
2. `inspect().state` trong lab có phải thuộc tính có thể đọc trên `IDBTransaction` thật không?
3. Vì sao một request đã success vẫn chưa cho phép UI ghi “đã chốt”?
4. Gọi `commit()` trước khi kết quả get về ảnh hưởng gì tới ý định nối put trong callback?
5. Khi nào giữ connection có ích hơn giữ store handle, và mở transaction mới có bảo toàn cả khoảng chờ không?
6. Tại sao chạy qua bộ test RAM không trả lời được câu “await wrapper này có giữ đúng ngữ nghĩa trên engine kia không”?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Pending nói về công việc chưa có kết quả cuối, còn active nói về quyền tiếp nhận ở thời điểm gọi. Ca outside giữ pending nhưng cố ý chạy lời gọi ở ngoài cửa sổ.
2. Không. Đó là snapshot chẩn đoán riêng của mô hình. Native cần được hiểu theo hợp đồng API và sự kiện, không đọc một field mà bài tự thêm.
3. Bước chốt có thể chưa diễn ra hoặc có thể thất bại. Ca commit-fail giữ saved dù results đã là một.
4. Trong mô hình, đầu vào đã đóng ở committing. Kết quả get đã nhận vẫn có thể được giao, nhưng put mới bị từ chối. Không chèn commit trước khi xác định đủ công việc.
5. Connection phục vụ việc tạo transaction mới; store handle gắn với lần cũ. Mở lần mới không làm hai lần trở thành một giao dịch xuyên qua công việc bên ngoài; phải recheck điều kiện nếu dùng snapshot cũ.
6. Vì lab không thực thi IndexedDB native hay mô hình microtask của wrapper đó. Nó kiểm tra bất biến của code được trình bày. Cần tài liệu và kiểm thử adapter riêng trước khi đưa ra kết luận về engine.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi tên được bốn trạng thái khái niệm và không giả định native có field state công khai.
- [ ] Phân biệt pending với active bằng snapshot trước tác vụ ngoài của ca outside.
- [ ] Chỉ ra được điểm requireActive từ chối trước khi total tăng.
- [ ] Phân biệt request result, staged và saved; không dùng một cờ success chung.
- [ ] Giải thích được vì sao early trả get nhưng không nhận put trong callback.
- [ ] Chạy được ca throw và commit-fail mà saved trước đó vẫn được giữ.
- [ ] Biết rằng hủy chủ động có thể có errorName null nhưng outcome vẫn aborted.
- [ ] Lấy store mới từ transaction mới; không chỉ đổi tên handle cũ.
- [ ] Chuẩn bị đầu vào trước giai đoạn ngắn cần nhận request.
- [ ] Có chính sách recheck/conflict nếu công việc bị tách qua khoảng chờ.
- [ ] Báo riêng kiểm thử RAM/Node/shim và các mục native chưa kiểm chứng.
- [ ] Không đọc dữ liệu thật, nối mạng, giữ sống vô hạn hay tăng tải để chứng minh bài.

## Tổng kết

Cách sửa tốt không phải tìm một thời gian chờ vừa đủ để lỗi biến mất. Hãy xác định ai sở hữu công việc, khi nào còn tiếp nhận và đâu là kết quả cuối.

Trong bài, lỗi dễ thấy nhất là một tên exception. Bất biến quan trọng hơn là request ngoài cửa sổ không được nhận, handle cũ không hồi sinh và giao diện không công bố một lần lưu chưa được xác nhận. Giữ được ba điều này giúp thiết kế vẫn trung thực khi callback đến ở một mốc khác với mong đợi.

## Tài liệu tham khảo

Các nguồn được đối chiếu ngày **17/12/2026**. Đặc tả và tài liệu API có thể thay đổi; lịch RAM, enum, giới hạn sáu request và bộ fixture là thiết kế riêng của bài, không phải tiêu chuẩn hay polyfill.

1. [W3C Indexed Database API 3.0: transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle), và các thuật toán ở mục 4.10, 5.9–5.10: nguồn chuẩn cho trạng thái, phương thức và ranh giới phát sự kiện.
2. [WHATWG HTML: microtask checkpoint](https://html.spec.whatwg.org/multipage/webappapis.html#perform-a-microtask-checkpoint): tích hợp cleanup giao dịch vào xử lý công việc của nền tảng.
3. [MDN: IDBTransaction](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction): hướng dẫn đối chiếu interface, mode và sự kiện, không thay thế đặc tả.
4. [MDN: IDBObjectStore.put()](https://developer.mozilla.org/en-US/docs/Web/API/IDBObjectStore/put): phân loại lỗi tại thao tác tạo request ghi.
5. [MDN: IDBTransaction.commit()](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/commit): điều kiện gọi và ý nghĩa khởi động commit.
6. [MDN: IDBTransaction.abort()](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/abort): hành động hủy và điều kiện không còn hủy được.
7. [MDN: IDBTransaction complete event](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/complete_event): tín hiệu hoàn tất thành công để phân biệt với kết quả của request.
