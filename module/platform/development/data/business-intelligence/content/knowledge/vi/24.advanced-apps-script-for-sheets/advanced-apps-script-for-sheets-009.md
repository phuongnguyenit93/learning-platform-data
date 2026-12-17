# Lưu tiến độ bằng PropertiesService và tiếp tục từ lô đã hoàn thành

> **Chương:** Apps Script nâng cao cho Sheets  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao một Apps Script xử lý hàng nghìn dòng nên chia thành các lô nhỏ và lưu checkpoint.
- Chọn đúng phạm vi lưu trữ của `PropertiesService`: Script Properties, User Properties và Document Properties.
- Thiết kế trạng thái công việc nhỏ, có phiên bản schema, mã lần chạy, vị trí tiếp tục, phạm vi nguồn và thời điểm cập nhật.
- Viết Apps Script đọc một lô, xử lý, ghi kết quả vào vị trí xác định và chỉ tiến checkpoint sau khi ghi thành công.
- Thiết kế thao tác có thể chạy lại an toàn (idempotent) để lần chạy tiếp theo không tạo bản ghi trùng.
- Dùng `LockService` để ngăn hai lần chạy cùng sửa checkpoint đồng thời.
- Tạo time-driven trigger để tiếp tục công việc, đồng thời hiểu trigger chạy dưới danh tính người tạo và không bảo đảm chạy đúng từng giây.
- Xử lý retry, pause, cancel, lỗi giữa lô và thay đổi dữ liệu nguồn trong lúc chạy.
- Kiểm soát quota, thời gian thực thi, quyền, log và nghiệm thu trước khi đưa quy trình BI vào vận hành.

## 2. Bài toán: một lần chạy không đủ thời gian

Một spreadsheet BI có tab `01_Transactions` với hàng chục nghìn đơn hàng. Apps Script cần:

1. Đọc dữ liệu nguồn.
2. Kiểm tra mã, ngày, trạng thái và kiểu số.
3. Tính doanh thu thuần.
4. Ghi kết quả chuẩn hóa vào tab đích.
5. Cập nhật trạng thái xử lý để người vận hành biết công việc đã đến đâu.

Nếu script cố đọc và xử lý toàn bộ dữ liệu trong một lần chạy, nó có thể chạm giới hạn thời gian thực thi, bộ nhớ, số lần gọi dịch vụ hoặc quota. Một lỗi mạng/định dạng ở cuối quá trình cũng có thể khiến phải chạy lại từ đầu.

**Giải pháp:** chia dữ liệu thành các lô (batch), ví dụ 300–500 dòng/lần; sau mỗi lô đã ghi thành công, lưu vị trí tiếp theo vào `PropertiesService`. Lần chạy kế tiếp đọc checkpoint và tiếp tục.

### 2.1. Hình dung luồng xử lý

~~~mermaid
flowchart TD
    A[Start job] --> B[Đọc trạng thái/checkpoint]
    B --> C[Đọc một batch từ nguồn]
    C --> D[Validate và transform]
    D --> E[Ghi kết quả vào vùng đích xác định]
    E --> F[Flush và lưu checkpoint mới]
    F --> G{Còn dòng?}
    G -- Có --> H[Đặt time-driven trigger]
    H --> I[Execution tiếp theo]
    I --> B
    G -- Không --> J[Đánh dấu DONE]
~~~

Mỗi execution xử lý một phần có giới hạn, sau đó kết thúc. Trigger gọi hàm tiếp tục, đọc trạng thái và đi tiếp từ vị trí đã lưu.

### 2.2. Những gì checkpoint cần giải quyết

Checkpoint cần trả lời được:

- Công việc nào đang chạy?
- Nguồn dữ liệu nào được xử lý?
- Đã ghi thành công đến dòng nào?
- Dòng tiếp theo là dòng nào?
- Tổng phạm vi cần xử lý có cố định không?
- Trạng thái là `RUNNING`, `DONE`, `ERROR` hay `CANCELLED`?
- Lần chạy cuối cùng thành công lúc nào?
- Nếu lỗi, lỗi ở đâu và người vận hành có thể retry ra sao?

Không lưu toàn bộ dữ liệu giao dịch vào Properties. Hãy lưu **metadata nhỏ**, còn dữ liệu vẫn nằm trong Sheets hoặc nguồn dữ liệu chuẩn.

## 3. PropertiesService lưu những gì?

`PropertiesService` cung cấp kho key-value đơn giản để Apps Script lưu cấu hình và trạng thái giữa các lần execution. Giá trị lưu là **chuỗi**; nếu cần lưu object, chuyển sang JSON bằng `JSON.stringify()` và đọc lại bằng `JSON.parse()`.

### 3.1. Ba phạm vi Properties

| Kho | Cách lấy | Phạm vi chia sẻ | Trường hợp sử dụng |
|---|---|---|---|
| **Script Properties** | `PropertiesService.getScriptProperties()` | Chung cho script project | Trạng thái job của project, cấu hình dùng chung |
| **User Properties** | `PropertiesService.getUserProperties()` | Riêng người dùng hiện tại trong project | Tùy chọn giao diện, bộ lọc cá nhân, trạng thái riêng |
| **Document Properties** | `PropertiesService.getDocumentProperties()` | Theo tài liệu chứa script | Cấu hình/trạng thái gắn với một Google Workspace document trong container-bound context |

Không chọn kho chỉ vì tên nghe phù hợp:

- Một job cần mọi trigger và người vận hành cùng đọc một checkpoint thường dùng **Script Properties**.
- Một bộ lọc cá nhân không nên ghi vào Script Properties vì người khác có thể đọc và ghi đè.
- Document Properties phù hợp khi script gắn với tài liệu và dữ liệu trạng thái cần đi theo tài liệu đó. Trong ngữ cảnh không có container document phù hợp, `getDocumentProperties()` có thể không khả dụng/trả `null`.
- Với một standalone project dùng chung cho nhiều spreadsheet, Script Properties là chung cho cả project. Phải thiết kế key riêng theo spreadsheet/job hoặc chọn kho phù hợp để không đè checkpoint của nhau.

### 3.2. API cơ bản

~~~javascript
const props = PropertiesService.getScriptProperties();

// Ghi một chuỗi
props.setProperty("BI_JOB_STATUS", "RUNNING");

// Đọc; trả null nếu chưa có key
const status = props.getProperty("BI_JOB_STATUS");

// Ghi nhiều key
props.setProperties({
  BI_JOB_STATUS: "RUNNING",
  BI_JOB_NEXT_ROW: "502",
  BI_JOB_UPDATED_AT: new Date().toISOString()
});

// Đọc bản sao object các thuộc tính
const all = props.getProperties();

// Xóa một key
props.deleteProperty("BI_JOB_STATUS");
~~~

`getProperties()` trả về object các giá trị hiện có; sửa object nhận được không tự ghi ngược vào kho. Muốn lưu thay đổi phải gọi `setProperty()` hoặc `setProperties()`.

### 3.3. Lưu object dưới dạng JSON

Checkpoint có nhiều trường nên gom thành một object:

~~~javascript
const state = {
  schemaVersion: 1,
  runId: "run-2026-11-001",
  status: "RUNNING",
  nextRow: 502,
  sourceLastRow: 12001,
  updatedAt: new Date().toISOString()
};

PropertiesService.getScriptProperties()
  .setProperty("BI_IMPORT_STATE", JSON.stringify(state));
~~~

Đọc lại:

~~~javascript
function readJobState_() {
  const raw = PropertiesService.getScriptProperties()
    .getProperty("BI_IMPORT_STATE");

  if (!raw) return null;

  return JSON.parse(raw);
}
~~~

Nếu `raw` không phải JSON hợp lệ, `JSON.parse()` sẽ lỗi. Trong triển khai thật, cần xử lý trường hợp state hỏng bằng log và phục hồi từ bản ghi vận hành; không âm thầm đặt `nextRow = 2` rồi ghi đè dữ liệu đã xử lý.

### 3.4. Chỉ lưu dữ liệu nhỏ và có thể tái tạo

Nên lưu:

- `runId`, `schemaVersion`, `status`.
- `spreadsheetId`, `sourceSheetId`, `outputSheetId`.
- `nextRow`, `sourceLastRow`, `processedRows`.
- `startedAt`, `updatedAt`, `completedAt`.
- `retryCount`, `lastError` ngắn, mã lỗi.

Không nên lưu:

- Toàn bộ mảng giao dịch.
- Nội dung file CSV lớn.
- Toàn bộ kết quả transform.
- Dữ liệu nhạy cảm không cần thiết.
- Token, mật khẩu hoặc OAuth secret.
- Log dài không giới hạn.

Properties có giới hạn dung lượng theo từng giá trị và toàn bộ store; quota và giới hạn có thể thay đổi theo thời gian/tài khoản. Hãy lưu checkpoint nhỏ, tránh ghi liên tục cho từng dòng và kiểm tài liệu quota hiện hành trước khi triển khai ở quy mô lớn.

## 4. Thiết kế trạng thái công việc

Một checkpoint tốt phải đủ thông tin để execution mới tiếp tục **đúng job, đúng nguồn và đúng vị trí**.

### 4.1. Schema trạng thái đề xuất

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| `schemaVersion` | Number | Phiên bản cấu trúc state |
| `runId` | String | Mã duy nhất của lần chạy |
| `status` | String | `RUNNING`, `DONE`, `ERROR`, `CANCELLED` |
| `spreadsheetId` | String | Tệp chứa dữ liệu |
| `sourceSheetId` | Number | ID tab nguồn |
| `outputSheetId` | Number | ID tab kết quả |
| `nextRow` | Number | Dòng nguồn tiếp theo cần đọc |
| `sourceLastRow` | Number | Dòng cuối được chốt lúc bắt đầu |
| `processedRows` | Number | Tổng số dòng đã ghi thành công |
| `startedAt` | ISO datetime | Thời điểm bắt đầu |
| `updatedAt` | ISO datetime | Lần cập nhật checkpoint gần nhất |
| `completedAt` | ISO datetime/null | Thời điểm hoàn tất |
| `retryCount` | Number | Số lần retry đã thực hiện |
| `lastError` | String/null | Thông tin lỗi ngắn |

Ví dụ:

~~~json
{
  "schemaVersion": 1,
  "runId": "b72b8e1a-2f1e-4d6d-a311-1e9d2e5a8b12",
  "status": "RUNNING",
  "spreadsheetId": "SPREADSHEET_ID",
  "sourceSheetId": 123456,
  "outputSheetId": 654321,
  "nextRow": 502,
  "sourceLastRow": 12001,
  "processedRows": 500,
  "startedAt": "2026-12-15T02:00:00.000Z",
  "updatedAt": "2026-12-15T02:01:30.000Z",
  "completedAt": null,
  "retryCount": 0,
  "lastError": null
}
~~~

ID trong ví dụ chỉ là chuỗi minh họa, không phải ID spreadsheet thật.

### 4.2. Định nghĩa checkpoint là dòng tiếp theo

Chọn một quy ước duy nhất: `nextRow` luôn là **dòng nguồn tiếp theo chưa được ghi thành công**.

Nếu header ở hàng 1 và đã xử lý xong đến hàng 501 thì:

- `nextRow = 502`.
- `processedRows = 500` nếu bắt đầu từ hàng 2.
- Lô tiếp theo bắt đầu tại hàng 502.

Không dùng lúc thì “dòng cuối đã xong”, lúc thì “dòng tiếp theo”. Hai cách đều có thể đúng, nhưng trộn lẫn dễ gây bỏ dòng hoặc xử lý trùng.

### 4.3. Chốt phạm vi nguồn tại lúc bắt đầu

Khi tạo job, lưu `sourceLastRow` theo số dòng nguồn tại thời điểm bắt đầu. Như vậy, job xử lý một **snapshot theo phạm vi hàng** có giới hạn, thay vì mỗi lần resume lại tự mở rộng phạm vi không rõ ràng.

Tuy nhiên, `sourceLastRow` chỉ chốt **ranh giới dòng**, không đóng băng nội dung của các ô. Nếu người dùng sửa dữ liệu ở hàng đã hoặc chưa xử lý trong lúc job đang chạy, kết quả có thể trộn hai trạng thái nguồn.

Quy trình BI nên:

- Chốt file nguồn bất biến cho một lần import; hoặc
- Sao chép nguồn sang tab staging có mã batch; hoặc
- Ghi nhận source batch/version và từ chối resume nếu snapshot không còn hợp lệ.

Dòng mới được thêm sau lúc bắt đầu sẽ thuộc **lần chạy kế tiếp**, không tự động chen vào giữa job hiện tại.

## 5. Checkpoint phải đi cùng xử lý idempotent

Lưu `nextRow` là chưa đủ. Cần bảo đảm nếu execution ghi kết quả xong nhưng lỗi trước khi lưu checkpoint, lần tiếp theo có thể xử lý lại lô mà không tạo dữ liệu trùng.

### 5.1. Thứ tự thao tác

Quy tắc cơ bản:

1. Đọc lô tại `nextRow`.
2. Validate và transform.
3. Ghi kết quả của lô.
4. Gọi `SpreadsheetApp.flush()` khi cần xác nhận các thay đổi Spreadsheet đã được đẩy đi trước checkpoint.
5. Cập nhật `nextRow` và `processedRows`.
6. Lưu checkpoint.
7. Nếu còn dòng, tạo trigger tiếp tục.

**Ghi kết quả trước, lưu checkpoint sau.** Nếu lưu checkpoint trước rồi ghi dữ liệu thất bại, lần chạy sau sẽ bỏ qua lô chưa được ghi.

### 5.2. Ví dụ tình huống lỗi

Giả sử lô hàng 502–1001 đã được ghi vào tab đích:

- Nếu script lưu `nextRow = 1002` rồi dừng, lần sau tiếp tục từ 1002.
- Nếu script dừng sau khi ghi hàng 502–1001 nhưng trước khi lưu checkpoint, state vẫn là `nextRow = 502`.
- Lần sau sẽ ghi lại đúng hàng 502–1001. Nếu vùng đích được xác định theo cùng vị trí nguồn, dữ liệu được **ghi đè đúng vị trí**, không append thêm một bản trùng.

Đây là lý do ví dụ trong bài dùng **vùng đích xác định theo số dòng nguồn**, thay vì `appendRow()`.

### 5.3. Idempotent không có nghĩa là mọi thao tác đều an toàn khi chạy lại

Một lần chạy được gọi là idempotent khi thực hiện lại cùng đầu vào không tạo thêm tác động ngoài ý muốn.

- Ghi đè cùng một vùng đích với cùng dữ liệu: thường có thể chạy lại an toàn.
- `appendRow()` mỗi lần retry: có thể tạo bản ghi trùng.
- Gửi email mỗi lần retry: người nhận có thể nhận nhiều email.
- Cộng dồn vào một ô tổng: có thể nhân đôi giá trị.
- Ghi vào hệ thống ngoài: cần khóa idempotency hoặc kiểm tra trạng thái giao dịch ở hệ thống đó.

Nếu batch có tác dụng phụ như gửi thông báo, tạo hóa đơn hoặc ghi vào API ngoài, phải thiết kế cơ chế chống lặp riêng; checkpoint của Sheets không thể tự bảo đảm tính nguyên tử cho các hệ thống khác.

## 6. Chọn kích thước lô và tần suất lưu checkpoint

Lô quá lớn làm execution lâu và tăng nguy cơ chạm giới hạn; lô quá nhỏ tạo nhiều lần gọi dịch vụ, trigger và ghi Properties.

| Lô | Ưu điểm | Nhược điểm |
|---|---|---|
| 50–100 dòng | Dễ kiểm tra, mỗi lần chạy ngắn | Nhiều lần gọi dịch vụ và trigger |
| 300–500 dòng | Điểm bắt đầu thực tế cho nhiều bảng vừa | Vẫn phải đo thời gian và quota |
| 1.000–2.000 dòng | Giảm số execution | Có thể quá lâu nếu xử lý phức tạp |
| Toàn bộ dữ liệu | Code đơn giản | Dễ chạm giới hạn, khó tiếp tục sau lỗi |

Không có một kích thước lô tối ưu cho mọi workbook. Đo trên dữ liệu gần với thực tế:

- Số cột và kiểu dữ liệu.
- Công thức/validation có cần tính lại không.
- Số lần đọc/ghi dịch vụ.
- Thời gian transform từng dòng.
- Số người chạy đồng thời.
- Quota Apps Script và Sheets hiện hành.

Bắt đầu với 300–500 dòng rồi đo. Nếu mỗi lô xử lý nhanh và ổn định, có thể tăng; nếu có lookup/API hoặc nhiều kiểm tra, giảm.

### 6.1. Đọc/ghi theo mảng

Nên dùng `getValues()` cho cả lô, transform trong bộ nhớ rồi `setValues()` một lần cho vùng kết quả. Tránh gọi `getValue()`/`setValue()` bên trong vòng lặp hàng nghìn lần.

~~~javascript
const rows = sourceSheet
  .getRange(startRow, 1, rowCount, columnCount)
  .getValues();

const outputRows = rows.map((row, index) => {
  return transformRow_(row, startRow + index);
});

outputSheet
  .getRange(startRow, 1, outputRows.length, outputRows[0].length)
  .setValues(outputRows);
~~~

Ví dụ này giả định `rowCount > 0` và mọi dòng trả về cùng số cột. Trong job thật, kiểm tra trường hợp không còn dữ liệu và đảm bảo schema output cố định.

### 6.2. Không lưu checkpoint cho từng dòng

Lưu Properties sau mỗi dòng làm tăng số lần gọi và khiến job chậm. Thường lưu **một lần sau mỗi lô đã ghi thành công** là phù hợp.

Nếu một lô 500 dòng thất bại, toàn bộ lô có thể phải chạy lại. Đó là lý do lô cần đủ nhỏ để retry không tốn quá nhiều thời gian.


## 7. Dùng LockService để bảo vệ checkpoint

Hai execution có thể bắt đầu gần như cùng lúc: người dùng bấm Run trong khi trigger cũng chạy, hoặc hai trigger trùng lịch. Nếu cả hai cùng đọc `nextRow = 502`, chúng có thể xử lý và cập nhật trạng thái theo thứ tự không mong muốn.

`LockService` cung cấp khóa để các execution trong cùng phạm vi phối hợp.

### 7.1. Các loại khóa

| Khóa | Phạm vi | Dùng khi |
|---|---|---|
| `getScriptLock()` | Một script project | Một job/state dùng chung của project |
| `getDocumentLock()` | Tài liệu chứa script | Nhiều execution cùng sửa trạng thái của một container document |
| `getUserLock()` | Người dùng hiện tại | Chặn các execution của cùng người dùng |

Ví dụ này dùng Script Properties nên dùng **Script Lock** tương ứng. Khi standalone project quản lý nhiều job, có thể dùng một khóa chung để tuần tự hóa hoặc thiết kế khóa/phạm vi trạng thái riêng phù hợp.

### 7.2. Khóa phải bao quanh đọc–ghi checkpoint

Mẫu cơ bản:

~~~javascript
function guardedWork_() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(10000)) {
    console.log("Một execution khác đang giữ khóa.");
    return;
  }

  try {
    // Đọc state, đọc batch, ghi kết quả, lưu checkpoint.
  } finally {
    lock.releaseLock();
  }
}
~~~

- `tryLock(10000)` chờ tối đa khoảng 10 giây; nếu không lấy được khóa, execution hiện tại kết thúc để lần chạy đang giữ khóa xử lý.
- `waitLock(30000)` chờ tối đa khoảng 30 giây rồi ném lỗi nếu không lấy được.
- Luôn giải phóng khóa trong `finally`, kể cả khi có lỗi.
- Không giữ khóa trong lúc chờ người dùng hoặc gọi một tác vụ dài không cần thiết.
- Chỉ khóa phần đọc/ghi state và dữ liệu cần đồng bộ; nhưng đừng nhả khóa giữa bước ghi kết quả và lưu checkpoint.

Lock không làm cho một chuỗi thao tác Sheets + Properties trở thành transaction nguyên tử. Nó chỉ phối hợp các execution dùng cùng cơ chế khóa. Tác vụ thủ công hoặc một script project khác không dùng khóa vẫn có thể sửa dữ liệu.

## 8. Xây dựng ví dụ batch có thể chạy lại an toàn

Ví dụ sau xử lý tab nguồn `01_Transactions` và ghi tab chuẩn hóa `02_Normalized`. Mỗi dòng nguồn được ghi vào **cùng số dòng ở tab đích**. Header ở hàng 1; dữ liệu bắt đầu từ hàng 2.

Ví dụ dùng Apps Script V8 và script gắn với spreadsheet. Các khối mã dưới đây là những phần của **cùng một script project**; ghép vào project một lần, không khai báo trùng các hằng số/hàm nếu chia sang nhiều tệp `.gs`.

### 8.1. Hợp đồng dữ liệu của ví dụ

Nguồn có tám cột theo thứ tự:

| Cột | Tên | Kiểu mong đợi |
|---|---|---|
| A | OrderID | Text, không rỗng |
| B | OrderDate | Date |
| C | StoreCode | Text, không rỗng |
| D | ProductCode | Text, không rỗng |
| E | Qty | Number, số nguyên dương |
| F | UnitPrice_kVND | Number, lớn hơn 0 |
| G | DiscountRate | Number từ 0 đến 1 |
| H | Status | COMPLETED, PENDING hoặc CANCELLED |

Tab đích có 11 cột:

`SourceRow`, `OrderID`, `OrderDate`, `StoreCode`, `ProductCode`, `Qty`, `UnitPrice_kVND`, `DiscountRate`, `Status`, `Net_kVND`, `RowCheck`.

Mục đích là minh họa cách lưu tiến độ. Dữ liệu tiền dùng đơn vị nghìn VND; ví dụ không thay thế hợp đồng doanh thu, quy tắc hoàn trả hoặc phê duyệt KPI của doanh nghiệp.

### 8.2. Hằng số và hàm lưu state

~~~javascript
const JOB_STATE_KEY = "BI_SALES_BATCH_STATE_V1";
const BATCH_SIZE = 400;
const SOURCE_TAB_NAME = "01_Transactions";
const OUTPUT_TAB_NAME = "02_Normalized";
const RESUME_HANDLER = "resumeSalesBatch";
const SOURCE_HEADERS = [
  "OrderID",
  "OrderDate",
  "StoreCode",
  "ProductCode",
  "Qty",
  "UnitPrice_kVND",
  "DiscountRate",
  "Status"
];

function ensureSourceHeader_(sheet) {
  const headers = sheet
    .getRange(1, 1, 1, SOURCE_HEADERS.length)
    .getValues()[0];

  if (SOURCE_HEADERS.some((header, index) => headers[index] !== header)) {
    throw new Error("Header tab nguồn không khớp schema.");
  }
}

function saveJobState_(state) {
  state.updatedAt = new Date().toISOString();

  PropertiesService.getScriptProperties()
    .setProperty(JOB_STATE_KEY, JSON.stringify(state));
}

function loadJobState_() {
  const raw = PropertiesService.getScriptProperties()
    .getProperty(JOB_STATE_KEY);

  if (!raw) return null;

  const state = JSON.parse(raw);

  if (
    state.schemaVersion !== 1 ||
    typeof state.nextRow !== "number" ||
    typeof state.sourceLastRow !== "number" ||
    !state.spreadsheetId ||
    !state.runId
  ) {
    throw new Error("Checkpoint không hợp lệ hoặc sai schema.");
  }

  return state;
}

function getSheetById_(spreadsheet, sheetId) {
  return spreadsheet.getSheets().find(
    sheet => sheet.getSheetId() === sheetId
  ) || null;
}
~~~

`JOB_STATE_KEY` là một key cố định của project. Nếu một project phục vụ nhiều spreadsheet hoặc nhiều job đồng thời, phải dùng key riêng theo `spreadsheetId + jobName`, hoặc một kho trạng thái có cấu trúc phù hợp. Không để hai job ghi đè cùng một key.

### 8.3. Kiểm tra header và dung lượng tab đích

~~~javascript
const OUTPUT_HEADERS = [
  "SourceRow",
  "OrderID",
  "OrderDate",
  "StoreCode",
  "ProductCode",
  "Qty",
  "UnitPrice_kVND",
  "DiscountRate",
  "Status",
  "Net_kVND",
  "RowCheck"
];

function ensureOutputSheet_(sheet, requiredLastRow) {
  const currentHeader = sheet
    .getRange(1, 1, 1, OUTPUT_HEADERS.length)
    .getValues()[0];

  const headerIsEmpty = currentHeader.every(
    value => value === "" || value === null
  );

  if (headerIsEmpty) {
    sheet.getRange(1, 1, 1, OUTPUT_HEADERS.length)
      .setValues([OUTPUT_HEADERS]);
  } else if (
    OUTPUT_HEADERS.some((header, index) => currentHeader[index] !== header)
  ) {
    throw new Error("Header tab đích không khớp schema.");
  }

  const currentMaxRows = sheet.getMaxRows();

  if (currentMaxRows < requiredLastRow) {
    sheet.insertRowsAfter(
      currentMaxRows,
      requiredLastRow - currentMaxRows
    );
  }
}
~~~

Hàm chỉ thêm hàng khi cần và không tự xóa nội dung cũ. Trong ví dụ, `startSalesBatch()` xóa các hàng dữ liệu cũ trong **tab output chuyên dụng do script quản lý**, giữ header trước khi khởi tạo run mới. Không dùng cách này nếu tab đích có ghi chú hoặc dữ liệu người dùng cần giữ; khi đó hãy tạo tab output riêng theo run hoặc lưu snapshot trước khi làm mới.

### 8.4. Validate và transform một batch

~~~javascript
function transformBatch_(rows, firstSourceRow) {
  const allowedStatuses = new Set([
    "COMPLETED",
    "PENDING",
    "CANCELLED"
  ]);

  return rows.map((row, index) => {
    const sourceRow = firstSourceRow + index;

    const [
      orderId,
      orderDate,
      storeCode,
      productCode,
      qty,
      unitPrice,
      discountRate,
      status
    ] = row;

    const allBlank = row.every(
      value => value === "" || value === null
    );

    if (allBlank) {
      return [
        sourceRow, "", "", "", "", "", "", "", "", "", "EMPTY_ROW"
      ];
    }

    const validDate =
      orderDate instanceof Date &&
      !Number.isNaN(orderDate.getTime());

    const validNumbers =
      typeof qty === "number" &&
      Number.isFinite(qty) &&
      typeof unitPrice === "number" &&
      Number.isFinite(unitPrice) &&
      typeof discountRate === "number" &&
      Number.isFinite(discountRate);

    let rowCheck = "OK";
    let net = "";

    if (!orderId || !storeCode || !productCode || !status) {
      rowCheck = "MISSING_REQUIRED_FIELD";
    } else if (!validDate) {
      rowCheck = "INVALID_DATE";
    } else if (!validNumbers) {
      rowCheck = "INVALID_NUMBER_TYPE";
    } else if (
      qty < 1 ||
      !Number.isInteger(qty) ||
      unitPrice <= 0 ||
      discountRate < 0 ||
      discountRate > 1
    ) {
      rowCheck = "INVALID_VALUE";
    } else if (!allowedStatuses.has(String(status))) {
      rowCheck = "INVALID_STATUS";
    } else {
      net = Math.round(
        qty * unitPrice * (1 - discountRate) * 100
      ) / 100;
    }

    return [
      sourceRow,
      orderId,
      orderDate,
      storeCode,
      productCode,
      qty,
      unitPrice,
      discountRate,
      status,
      net,
      rowCheck
    ];
  });
}
~~~

Các dòng lỗi vẫn được ghi vào tab đích cùng `RowCheck`, giúp người kiểm tra thấy vị trí cần xử lý. Với báo cáo phát hành, cần có điều kiện chặn: nếu batch có dòng lỗi thì không tự chuyển trạng thái toàn job sang PASS.

## 9. Bắt đầu một job và tạo snapshot phạm vi

Hàm start chỉ khởi tạo state một lần. Nó chốt số dòng cuối nguồn, ID spreadsheet/tab, dòng tiếp theo và mã run.

~~~javascript
function startSalesBatch() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);

  let newState;

  try {
    const existing = loadJobState_();

    if (existing && existing.status === "RUNNING") {
      throw new Error("Job đang chạy; không khởi tạo run mới.");
    }

    const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();

    if (!spreadsheet) {
      throw new Error("Không tìm thấy spreadsheet đang chứa script.");
    }

    const source = spreadsheet.getSheetByName(SOURCE_TAB_NAME);
    const output = spreadsheet.getSheetByName(OUTPUT_TAB_NAME);

    if (!source || !output) {
      throw new Error("Thiếu tab nguồn hoặc tab đích.");
    }

    ensureSourceHeader_(source);
    const sourceLastRow = source.getLastRow();
    const isEmpty = sourceLastRow < 2;
    const now = new Date().toISOString();

    newState = {
      schemaVersion: 1,
      runId: Utilities.getUuid(),
      status: isEmpty ? "DONE" : "RUNNING",
      spreadsheetId: spreadsheet.getId(),
      sourceSheetId: source.getSheetId(),
      outputSheetId: output.getSheetId(),
      nextRow: 2,
      sourceLastRow: sourceLastRow,
      processedRows: 0,
      startedAt: now,
      updatedAt: now,
      completedAt: isEmpty ? now : null,
      retryCount: 0,
      lastError: null
    };

    saveJobState_(newState);

    try {
      deleteSalesResumeTriggers_();
      // Tab đích là vùng output chuyên dụng do script quản lý.
      // Giữ header và xóa dữ liệu run cũ trước khi xử lý snapshot mới.
      ensureOutputSheet_(output, Math.max(sourceLastRow, 2));
      const oldOutputLastRow = output.getLastRow();
      if (oldOutputLastRow > 1) {
        output.getRange(
          2, 1, oldOutputLastRow - 1, OUTPUT_HEADERS.length
        ).clearContent();
        SpreadsheetApp.flush();
      }
    } catch (error) {
      newState.status = "ERROR";
      newState.lastError = String(error && error.message ? error.message : error)
        .slice(0, 1000);
      saveJobState_(newState);
      throw error;
    }
  } finally {
    lock.releaseLock();
  }

  if (newState.status === "RUNNING") {
    resumeSalesBatch();
  }

  return newState;
}
~~~

Ví dụ giả định script được gắn với spreadsheet chứa hai tab trên. `sourceLastRow` được chốt khi bắt đầu; nếu có dòng mới sau thời điểm này, dòng mới thuộc run sau.

Trước khi bắt đầu run mới, cần xác nhận dữ liệu nguồn đã được chốt và vùng output có thể được ghi lại an toàn. Nếu output đang chứa kết quả được người dùng chỉnh tay, hãy lưu snapshot hoặc dùng tab output riêng theo run.

## 10. Tiếp tục xử lý từ checkpoint

Đây là hàm được chạy thủ công hoặc bởi time-driven trigger. Mỗi lần chỉ xử lý một batch, lưu checkpoint sau khi vùng đích đã được ghi.

~~~javascript
function resumeSalesBatch() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(10000)) {
    console.log("Một execution khác đang xử lý; lần này kết thúc.");
    return;
  }

  let state = null;

  try {
    state = loadJobState_();

    if (!state) {
      throw new Error("Chưa có checkpoint. Hãy chạy startSalesBatch.");
    }

    if (state.status !== "RUNNING") {
      console.log("Job không ở trạng thái RUNNING: " + state.status);
      return;
    }

    const spreadsheet = SpreadsheetApp.openById(state.spreadsheetId);
    const source = getSheetById_(spreadsheet, state.sourceSheetId);
    const output = getSheetById_(spreadsheet, state.outputSheetId);

    if (!source || !output) {
      throw new Error("Không tìm thấy tab nguồn hoặc tab đích theo sheet ID.");
    }

    if (source.getLastRow() < state.sourceLastRow) {
      throw new Error("Nguồn đã ngắn hơn snapshot; dừng để kiểm tra.");
    }

    const startRow = state.nextRow;

    if (startRow > state.sourceLastRow) {
      state.status = "DONE";
      state.completedAt = new Date().toISOString();
      saveJobState_(state);
      deleteSalesResumeTriggers_();
      return;
    }

    const rowCount = Math.min(
      BATCH_SIZE,
      state.sourceLastRow - startRow + 1
    );

    const sourceRows = source
      .getRange(startRow, 1, rowCount, 8)
      .getValues();

    const outputRows = transformBatch_(sourceRows, startRow);
    const endRow = startRow + rowCount - 1;

    ensureOutputSheet_(output, endRow);

    output
      .getRange(startRow, 1, outputRows.length, OUTPUT_HEADERS.length)
      .setValues(outputRows);

    SpreadsheetApp.flush();

    // Chỉ tiến checkpoint sau khi vùng kết quả đã được ghi.
    state.nextRow = endRow + 1;
    state.processedRows += rowCount;
    state.lastBatchStartRow = startRow;
    state.lastBatchEndRow = endRow;

    if (state.nextRow > state.sourceLastRow) {
      state.status = "DONE";
      state.completedAt = new Date().toISOString();
      deleteSalesResumeTriggers_();
    }

    saveJobState_(state);

    if (state.status === "RUNNING") {
      scheduleNextSalesBatch_();
    }
  } catch (error) {
    if (state) {
      state.status = "ERROR";
      state.lastError = String(error && error.message ? error.message : error)
        .slice(0, 1000);
      state.updatedAt = new Date().toISOString();

      saveJobState_(state);
    }

    deleteSalesResumeTriggers_();
    console.error(error);
    throw error;
  } finally {
    lock.releaseLock();
  }
}
~~~

### 10.1. Vì sao ghi output theo cùng số dòng nguồn?

Giả sử batch đang xử lý hàng 502–901:

- Nguồn đọc `01_Transactions!A502:H901`.
- Output ghi `02_Normalized!A502:K901`.
- State chỉ chuyển `nextRow` sang 902 sau khi ghi thành công.

Nếu execution dừng trước khi checkpoint được lưu, lần tiếp theo vẫn đọc từ 502 và ghi đè cùng vùng output. Nó không tạo thêm 400 dòng mới ở cuối bảng.

Cách này giúp xử lý lại batch an toàn khi lỗi xảy ra giữa bước ghi và bước lưu state. Nó không bảo đảm mọi tác vụ ngoài Sheets đều idempotent; email, API hoặc append vào bảng khác vẫn cần khóa chống lặp riêng.

## 11. Tạo trigger để tự tiếp tục

Apps Script có thể tạo time-driven trigger để gọi `resumeSalesBatch()` sau một khoảng thời gian tối thiểu.

~~~javascript
function deleteSalesResumeTriggers_() {
  const triggers = ScriptApp.getProjectTriggers();

  triggers.forEach(trigger => {
    if (trigger.getHandlerFunction() === RESUME_HANDLER) {
      ScriptApp.deleteTrigger(trigger);
    }
  });
}

function scheduleNextSalesBatch_() {
  deleteSalesResumeTriggers_();

  ScriptApp.newTrigger(RESUME_HANDLER)
    .timeBased()
    .after(60 * 1000)
    .create();
}
~~~

`after(60 * 1000)` yêu cầu trigger chạy sau khoảng tối thiểu đó; thời điểm thực tế có thể muộn hơn do lịch thực thi và quota. Không thiết kế báo cáo yêu cầu trigger chạy chính xác từng phút.

### 11.1. Vì sao xóa trigger cũ trước khi tạo?

Nếu mỗi lần resume đều tạo trigger mới mà không kiểm tra, một job có thể tích lũy nhiều trigger cùng gọi một handler. Khi chúng chạy gần nhau, chúng có thể cạnh tranh tài nguyên và tạo nhiều execution không cần thiết.

Ví dụ xóa các trigger của handler hiện tại trước khi tạo trigger kế tiếp. `getProjectTriggers()` làm việc với các trigger mà tài khoản hiện tại có thể quản lý; trigger do tài khoản khác tạo có thể không xuất hiện trong danh sách này. Vì vậy, nên có **một tài khoản vận hành chịu trách nhiệm tạo trigger** cho job.

### 11.2. Danh tính chạy của trigger

Installable trigger chạy dưới danh tính **người tạo trigger**. Chuyển Owner spreadsheet không tự chuyển trigger sang người sở hữu mới.

Khi bàn giao:

- Xác định tài khoản tạo trigger.
- Kiểm tra tài khoản đó còn quyền mở spreadsheet và nguồn.
- Người vận hành mới xác thực, tạo trigger của mình và cấp quyền cần thiết.
- Kiểm thử trigger mới trước khi xóa trigger cũ.
- Tránh để hai tài khoản cùng duy trì trigger cho cùng một job.

## 12. Retry, cancel và xem trạng thái

Một job vận hành cần có cách phục hồi khi lỗi, dừng an toàn và đọc trạng thái mà không phải mở Properties bằng tay.

### 12.1. Retry từ checkpoint

~~~javascript
function retrySalesBatch() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);

  let shouldResume = false;

  try {
    const state = loadJobState_();

    if (!state) {
      throw new Error("Không tìm thấy checkpoint.");
    }

    if (state.status !== "ERROR") {
      throw new Error("Chỉ retry job ở trạng thái ERROR.");
    }

    state.status = "RUNNING";
    state.retryCount = (state.retryCount || 0) + 1;
    state.lastError = null;

    saveJobState_(state);
    deleteSalesResumeTriggers_();
    shouldResume = true;
  } finally {
    lock.releaseLock();
  }

  if (shouldResume) {
    resumeSalesBatch();
  }
}
~~~

Retry không đặt `nextRow` về 2. Nó tiếp tục từ checkpoint đã lưu. Nếu lỗi xảy ra sau khi output được ghi nhưng trước khi checkpoint tăng, cùng batch được ghi lại vào cùng vùng đích.

### 12.2. Cancel job

~~~javascript
function cancelSalesBatch() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);

  try {
    const state = loadJobState_();

    if (!state) {
      throw new Error("Không tìm thấy checkpoint.");
    }

    if (state.status === "RUNNING") {
      state.status = "CANCELLED";
      state.lastError = null;
      saveJobState_(state);
    }

    deleteSalesResumeTriggers_();
  } finally {
    lock.releaseLock();
  }
}
~~~

Cancel chỉ thay trạng thái giữa các execution vì script hiện tại xử lý một batch trong khi giữ khóa. Nếu một batch đang chạy, thao tác cancel phải chờ khóa; batch đó có thể hoàn tất trước, rồi trạng thái chuyển sang `CANCELLED`.

Nếu cần dừng ngay giữa một vòng lặp rất dài, thiết kế thêm kiểm tra cờ cancel ở các điểm an toàn trong batch. Ví dụ hiện tại xử lý một lô có giới hạn rồi mới kiểm tra trạng thái ở execution kế tiếp.

### 12.3. Xem trạng thái job

~~~javascript
function getSalesBatchStatus() {
  const state = loadJobState_();

  if (!state) {
    console.log("Chưa có job.");
    return null;
  }

  console.log(JSON.stringify(state, null, 2));
  return state;
}
~~~

Trạng thái có thể được hiển thị trong log hoặc ghi vào tab Audit. Nếu đưa ra dashboard, chỉ hiển thị thông tin cần thiết như status, processedRows, sourceLastRow, updatedAt và lastError đã rút gọn; không hiển thị dữ liệu nhạy cảm hoặc ID nội bộ cho người xem không cần biết.


## 13. Giới hạn execution, quota và cách điều chỉnh batch

Chia batch và checkpoint giúp chia nhỏ công việc, nhưng **không loại bỏ giới hạn Apps Script**. Mỗi execution vẫn chịu giới hạn thời gian, số lần gọi dịch vụ, quota trigger và các giới hạn theo tài khoản/loại dịch vụ.

### 13.1. Đừng hard-code giả định quota vĩnh viễn

Google có thể thay đổi quota và giới hạn theo loại tài khoản, phiên bản dịch vụ và chính sách. Trước khi triển khai:

- Kiểm tra trang quota/limitations chính thức của Apps Script tại thời điểm vận hành.
- Đo thời gian trên dữ liệu đại diện, không chỉ trên 20 dòng mẫu.
- Theo dõi thời gian mỗi batch và số batch trung bình.
- Chừa khoảng an toàn trước giới hạn execution; đừng đợi sát thời gian tối đa mới lưu checkpoint.
- Kiểm tra quota trigger, Properties và dịch vụ Sheets liên quan.
- Có kế hoạch cho ngày dữ liệu tăng đột biến.

Không hứa rằng batch 500 dòng luôn hoàn thành trong một khoảng cố định. Một batch 500 dòng có 8 cột text đơn giản khác xa batch 500 dòng có nhiều lookup, API hoặc thao tác định dạng.

### 13.2. Tính kích thước batch từ số đo

Ghi thời gian thực thi mỗi batch. Ví dụ:

| Batch | Số dòng | Thời gian đo | Nhận xét |
|---|---:|---:|---|
| 1 | 400 | 12 giây | Lần đầu có thể gồm chi phí khởi tạo |
| 2 | 400 | 8 giây | Ổn định hơn |
| 3 | 400 | 9 giây | Dùng làm mốc ước tính |
| 4 | 400 | 25 giây | Cần xem dữ liệu bất thường hoặc dịch vụ chậm |

Số đo trên chỉ minh họa. Nếu thời gian biến động lớn, hãy điều tra nguyên nhân trước khi tăng batch. Có thể giảm batch để giữ execution ngắn và dễ retry.

### 13.3. Giảm số lần gọi dịch vụ

- Dùng một lần `getValues()` cho cả batch.
- Transform trong bộ nhớ JavaScript.
- Dùng một lần `setValues()` cho vùng output.
- Tránh `getRange()`/`getValue()` lặp lại trong từng dòng nếu không cần.
- Không định dạng hàng nghìn ô trong mỗi batch nếu định dạng có thể đặt một lần.
- Tránh gọi `flush()` sau mỗi dòng; dùng ở ranh giới cần bảo đảm trước khi lưu checkpoint.
- Chỉ ghi Properties sau khi batch đã thành công.

Nếu cần gọi API ngoài, gom yêu cầu theo batch nếu API cho phép, tôn trọng quota và dùng cơ chế retry/backoff cho lỗi tạm thời.

## 14. Xử lý lỗi và retry có kiểm soát

Không phải lỗi nào cũng nên retry tự động. Phân loại lỗi giúp tránh chạy lặp vô ích.

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Dữ liệu nghiệp vụ | Mã cửa hàng không có trong danh mục | Ghi RowCheck, chuyển người xử lý |
| Schema | Thiếu cột, header đổi tên | Dừng job, sửa mapping sau khi xác nhận |
| Quyền | Tài khoản trigger mất quyền nguồn | Cấp lại quyền đúng danh tính, rồi retry |
| Lỗi tạm thời | Dịch vụ quá tải, lỗi mạng thoáng qua | Retry có giới hạn và khoảng chờ |
| Checkpoint hỏng | JSON không parse được, thiếu field | Dừng, giữ bằng chứng, phục hồi state có kiểm soát |
| Nguồn thay đổi | Tab bị xóa, nguồn ngắn hơn snapshot | Dừng, xác nhận snapshot và tạo run phù hợp |

### 14.1. Không tự retry vô hạn

Nếu mỗi execution gặp cùng một lỗi quyền hoặc schema mà vẫn tạo trigger mới, job sẽ tiếp tục thất bại và tiêu quota.

Quy trình phù hợp:

1. Lưu `status = ERROR`, `lastError` ngắn và checkpoint hiện tại.
2. Không tạo trigger tiếp tục khi lỗi chưa được phân loại.
3. Người vận hành xem lỗi và xác định cách sửa.
4. Sau khi sửa quyền/schema/nguồn, chạy `retrySalesBatch()`.
5. Kiểm tra số dòng và vùng output sau retry.

Với lỗi dịch vụ tạm thời, có thể bổ sung bộ đếm retry và backoff tăng dần. Giới hạn số lần thử, ví dụ 3 lần, sau đó chuyển ERROR để người vận hành kiểm tra. Không retry lỗi dữ liệu cố định như `INVALID_STATUS`.

### 14.2. Ghi lỗi mà không làm hỏng checkpoint

State chỉ nên chứa thông tin ngắn:

- Mã run.
- Dòng bắt đầu của batch lỗi.
- Loại lỗi.
- Thông báo đã rút gọn.
- Thời điểm xảy ra.
- Số lần retry.

Không lưu stack trace dài, toàn bộ dữ liệu dòng lỗi hoặc thông tin nhạy cảm trong Properties. Chi tiết chẩn đoán nên ghi vào Apps Script execution log hoặc tab Audit có quyền phù hợp.

### 14.3. Khi checkpoint không hợp lệ

Nếu `JSON.parse()` lỗi hoặc state thiếu `runId`, `nextRow`, `sourceLastRow`, không tự khởi tạo lại từ hàng 2. Làm như vậy có thể ghi đè kết quả đã hoàn thành hoặc tạo dữ liệu trùng.

Quy trình an toàn:

1. Dừng trigger tiếp tục nếu có thể.
2. Ghi nhận key và thông báo lỗi, không công bố nội dung nhạy cảm.
3. Tạo bản sao tab output hiện tại.
4. Đối chiếu output với nguồn để xác định batch cuối đã ghi.
5. Phục hồi state từ log/metadata đáng tin cậy hoặc tạo run mới theo kế hoạch có phê duyệt.
6. Ghi nhận người duyệt và mốc bắt đầu lại.

## 15. Bảo vệ tính nhất quán của snapshot nguồn

Checkpoint lưu vị trí, nhưng không lưu bản sao nội dung của toàn bộ nguồn. Vì vậy, người vận hành cần quy định nguồn được sửa như thế nào trong lúc job chạy.

### 15.1. Ba chiến lược snapshot

| Chiến lược | Cách làm | Khi phù hợp |
|---|---|---|
| **Freeze source** | Không cho sửa tab nguồn trong thời gian job chạy | Quy trình nhập liệu có thể tạm dừng |
| **Staging copy** | Sao chép dữ liệu vào tab staging có BatchID, rồi xử lý bản staging | Nguồn tiếp tục nhận giao dịch |
| **Immutable file/batch** | Mỗi lần import tạo file/batch nguồn riêng, không sửa sau khi chốt | Quy trình BI cần tái hiện lịch sử |

Chỉ lưu `sourceLastRow` không đủ để chứng minh dữ liệu chưa thay đổi. Nếu người dùng sửa hàng 300 sau khi batch 1 đã chạy, batch sau sẽ đọc nội dung mới trong cùng snapshot phạm vi.

### 15.2. Dòng mới và dòng bị xóa

- Dòng mới thêm sau khi job bắt đầu nằm ngoài `sourceLastRow`; xử lý trong run sau.
- Nếu nguồn bị xóa dòng làm `getLastRow()` nhỏ hơn snapshot, ví dụ code sẽ dừng.
- Nếu người dùng sắp xếp hoặc chèn dòng giữa nguồn, vị trí dòng không còn đại diện cho cùng bản ghi; phải dừng hoặc xử lý từ snapshot bất biến.
- Nếu nguồn có filter view, `getValues()` vẫn đọc vùng dữ liệu theo phạm vi, không chỉ các dòng đang nhìn thấy. Đừng coi filter view là điều kiện lọc của batch.
- Nếu cần chỉ xử lý `COMPLETED`, đưa điều kiện vào transform và vẫn giữ mapping rõ ràng giữa source row và output row.

### 15.3. Run mới không phải retry

- **Retry:** tiếp tục cùng `runId`, cùng snapshot và cùng `nextRow`.
- **New run:** tạo `runId` mới, chốt lại `sourceLastRow`, nguồn và thời điểm.
- **Resume:** tiếp tục một state `RUNNING` đã lưu.
- **Restart from beginning:** tạo run mới hoặc quy trình reset được phê duyệt; không tự đặt `nextRow = 2` trên state cũ.

Không đổi `sourceLastRow` trong lúc retry để lén đưa dòng mới vào một snapshot đang xử lý.

## 16. Theo dõi tiến độ và vận hành job

Một checkpoint hữu ích cần có cách quan sát. Người vận hành không nên phải đọc Properties thủ công để biết job đang chạy đến đâu.

### 16.1. Các trường trạng thái nên hiển thị

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| Run ID | UUID | Phân biệt các lần chạy |
| Status | RUNNING | Trạng thái hiện tại |
| Next row | 902 | Dòng tiếp theo |
| Source last row | 12.001 | Phạm vi snapshot |
| Processed rows | 900 | Số dòng đã ghi |
| Progress | 7,5% | Tiến độ tham khảo |
| Updated at | ISO timestamp | Lần checkpoint gần nhất |
| Last error | null | Lỗi gần nhất, nếu có |

Tiến độ có thể tính bằng `processedRows / (sourceLastRow - 1)`.

Chỉ tính khi nguồn có dữ liệu từ hàng 2; với nguồn trống, job được đánh dấu DONE và phần trăm là 100% theo quy ước báo cáo.

### 16.2. Ghi tab Audit

Có thể ghi một dòng Audit sau mỗi batch:

| RunID | BatchStart | BatchEnd | Rows | Status | UpdatedAt |
|---|---:|---:|---:|---|---|
| run-A | 2 | 401 | 400 | OK | timestamp |
| run-A | 402 | 801 | 400 | OK | timestamp |
| run-A | 802 | 1201 | 400 | OK | timestamp |

Tab Audit cần giới hạn quyền sửa và tránh log toàn bộ dữ liệu cá nhân. Với bảng lớn, có thể lưu log vào hệ thống logging hoặc file riêng thay vì thêm vô hạn vào một tab.

Nếu log được ghi bằng `appendRow()`, hãy xem nó là log quan sát, không phải checkpoint duy nhất. Nếu batch lỗi sau khi append log nhưng trước khi cập nhật state, log có thể có dòng lặp; dùng `runId + batchStart` làm khóa để nhận diện hoặc ghi đè vào một vùng xác định.

### 16.3. Cảnh báo khi job không tiến triển

Một job có status RUNNING nhưng `updatedAt` không thay đổi quá lâu có thể đã mất trigger, bị lỗi hoặc không có quyền chạy.

Có thể có quy trình giám sát định kỳ kiểm:

- Status RUNNING.
- `updatedAt` quá cũ so với SLA.
- Không có trigger tiếp tục của tài khoản vận hành.
- Last error và lần retry.
- Người sở hữu job còn hoạt động và có quyền.

Không kết luận job bị treo chỉ dựa trên một khoảng thời gian cố định; đối chiếu với batch duration, lịch trigger và lịch làm mới dữ liệu.

## 17. Quyền, bảo mật và bàn giao

### 17.1. Properties không phải kho bí mật

Script Properties thuận tiện cho state/config nhưng không nên dùng để cất mật khẩu, token hoặc dữ liệu nhạy cảm. Người có quyền chỉnh sửa script/project có thể có khả năng đọc các giá trị này.

- Chỉ lưu ID, cursor, status và metadata tối thiểu.
- Không log token, nội dung credential hoặc dữ liệu cá nhân.
- Dùng cơ chế quản lý bí mật được tổ chức phê duyệt cho credential.
- Kiểm soát quyền chỉnh sửa Apps Script project.
- Không chia sẻ project với người không cần quyền.

### 17.2. Trigger chạy bằng quyền của người tạo

Installable trigger thực thi dưới tài khoản đã tạo nó. Nếu tài khoản đó bị thu hồi, đổi mật khẩu, mất quyền nguồn hoặc rời tổ chức, job có thể dừng.

Bàn giao cần:

1. Kiểm kê trigger và handler.
2. Ghi người tạo và lịch chạy.
3. Người mới xác nhận quyền với spreadsheet và nguồn ngoài.
4. Tạo trigger mới dưới tài khoản vận hành phù hợp.
5. Cấp quyền OAuth theo quy trình.
6. Chạy thử, xem execution log và đối soát output.
7. Xóa trigger cũ sau khi trigger mới hoạt động.

Không sao chép OAuth token của người cũ. Người mới phải tự xác thực hoặc dùng danh tính dịch vụ được tổ chức quản trị.

### 17.3. Chống hai người khởi chạy cùng một job

Ví dụ dùng Script Lock và state `RUNNING` để ngăn khởi tạo run mới. Trong hệ thống nhiều job, mỗi job cần khóa/state phù hợp; không chỉ dựa vào việc ẩn nút Run hoặc nhắc người dùng không bấm hai lần.

## 18. Bộ kiểm thử nghiệm thu

Dùng một bản sao thử nghiệm của spreadsheet. Không thử lỗi cố ý trên workbook sản xuất đang được dùng để ra quyết định.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Chạy start với nguồn 1.001 dòng dữ liệu | State có runId, nextRow=2, sourceLastRow=1002 |
| **AC-02** | Chạy batch đầu 400 dòng | Output hàng 2–401 đúng, nextRow=402 |
| **AC-03** | Chạy resume lần hai | Tiếp tục từ hàng 402, không đọc lại batch đầu |
| **AC-04** | Chạy đến hết nguồn | Status DONE, completedAt có giá trị |
| **AC-05** | Chạy start khi job đang RUNNING | Bị từ chối, không tạo run ghi đè state |
| **AC-06** | Chạy resume khi status DONE | Không ghi thêm dữ liệu |
| **AC-07** | Giả lập lỗi sau khi ghi output nhưng trước checkpoint | Retry ghi đè cùng vùng, không tạo dòng append trùng |
| **AC-08** | Retry state ERROR | Cùng runId, tiếp tục từ nextRow đã lưu |
| **AC-09** | Cancel job | Status CANCELLED và trigger tiếp tục bị dọn |
| **AC-10** | Hai execution cùng resume | Script Lock ngăn xử lý checkpoint đồng thời |
| **AC-11** | Hai người cùng start | Chỉ một người khởi tạo thành công |
| **AC-12** | Trigger bị tạo trùng | Hàm dọn trigger của handler hiện tại chỉ giữ lịch tiếp tục dự kiến |
| **AC-13** | Trigger do tài khoản khác tạo | Nhận diện giới hạn quyền quản lý trigger theo người tạo |
| **AC-14** | Thiếu tab nguồn hoặc tab đích | Job chuyển ERROR, ghi thông tin lỗi |
| **AC-15** | Nguồn ngắn hơn sourceLastRow | Dừng để kiểm tra snapshot |
| **AC-16** | Có dòng mới sau khi start | Dòng mới nằm ngoài snapshot và thuộc run sau |
| **AC-17** | Nội dung nguồn thay đổi giữa hai batch | Quy trình freeze/staging phát hiện hoặc ngăn thay đổi |
| **AC-18** | Một dòng sai kiểu số/ngày | Output có RowCheck lỗi, không làm hỏng toàn batch |
| **AC-19** | Header output không khớp | Dừng, không ghi đè cấu trúc không rõ |
| **AC-20** | Output cũ dài hơn snapshot mới | Start dọn dữ liệu cũ trong vùng output chuyên dụng, giữ header |
| **AC-21** | Properties JSON hỏng | Job dừng an toàn, không tự reset về hàng 2 |
| **AC-22** | Người vận hành mới tạo trigger | Trigger mới chạy bằng danh tính mới và có quyền nguồn |
| **AC-23** | Vượt quota hoặc execution timeout | State không tiến nếu batch chưa được xác nhận; retry có kiểm soát |
| **AC-24** | Chạy lại cùng batch nhiều lần | Kết quả tại vùng đích không bị nhân bản |
| **AC-25** | Đối soát cuối run | Số dòng, khóa, Net và số dòng lỗi khớp snapshot |
| **AC-26** | Đổi tên hoặc đảo thứ tự cột nguồn | Header validation dừng job trước khi đọc/ghi sai cột |

Mỗi ca cần lưu `runId`, phiên bản code, nguồn snapshot, thời điểm, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Các tình huống timeout/quota nên mô phỏng trên bản thử nghiệm với batch nhỏ và cơ chế lỗi có kiểm soát.

## 19. Bài tập thực hành độc lập

Một nhóm BI cần chuẩn hóa dữ liệu POS tháng 12/2026 trong Google Sheets. Tab `RawSales` có 1.250 dòng dữ liệu, header ở hàng 1. Mỗi dòng gồm `OrderID`, `OrderDate`, `StoreCode`, `Qty`, `UnitPrice`, `DiscountRate`, `Status`. Tab `CleanSales` là vùng output do script quản lý, có header ở hàng 1 và cần giữ thứ tự dòng tương ứng nguồn.

Người vận hành muốn mỗi execution xử lý tối đa 300 dòng. Nếu execution dừng giữa batch, lần tiếp theo phải tiếp tục từ checkpoint. Job chạy bằng một installable time-driven trigger do tài khoản vận hành BI tạo.

### Yêu cầu

1. Chọn Script Properties, User Properties hoặc Document Properties và giải thích phạm vi chia sẻ phù hợp.
2. Thiết kế object state tối thiểu gồm runId, status, spreadsheetId, source/destination sheet ID, nextRow, sourceLastRow, processedRows và timestamp.
3. Xác định giá trị nextRow sau khi xử lý thành công batch đầu.
4. Mô tả thứ tự đọc, transform, ghi output, flush và lưu checkpoint.
5. Giải thích cách ghi output vào cùng số dòng nguồn giúp retry idempotent.
6. Thiết kế LockService để hai execution không cùng tiến checkpoint.
7. Mô tả trigger tiếp tục và lý do không nên giả định trigger chạy chính xác từng phút.
8. Nêu cách xử lý lỗi trước và sau khi ghi output, retry, cancel và checkpoint JSON bị hỏng.
9. Đề xuất cách xử lý khi có dòng mới hoặc người dùng sửa nguồn trong lúc job đang chạy.
10. Đề xuất ít nhất sáu ca nghiệm thu.

### Gợi ý tự đối chiếu

- Có 1.250 dòng dữ liệu, header ở hàng 1; nguồn kết thúc tại hàng **1.251**.
- Batch size 300: batch đầu đọc hàng **2–301**; sau khi ghi thành công, `nextRow = 302`, `processedRows = 300`.
- Batch thứ hai: hàng **302–601**; checkpoint tiếp theo là 602.
- Batch thứ ba: hàng **602–901**; checkpoint tiếp theo là 902.
- Batch thứ tư: hàng **902–1.201**; checkpoint tiếp theo là 1.202.
- Batch cuối: hàng **1.202–1.251**, có **50 dòng**; khi ghi xong status chuyển DONE.
- Nếu batch 302–601 đã ghi nhưng state chưa tăng từ 302, retry ghi lại cùng vùng 302–601; không append thêm 300 dòng.
- Script Lock bảo vệ chuỗi đọc state → ghi output → lưu checkpoint; trigger tiếp theo chỉ được tạo sau khi state đã lưu.
- Trigger time-driven có thể chạy muộn hơn mốc yêu cầu; trạng thái và checkpoint mới là nguồn xác định tiến độ.
- Nguồn nên được freeze hoặc copy sang staging; `sourceLastRow` chỉ chốt ranh giới, không đóng băng giá trị ô.
- Khi JSON state hỏng, dừng và đối soát output/log trước khi tạo run mới; không tự reset `nextRow` về 2.

## 20. Lỗi thường gặp và checklist trước vận hành

### 20.1. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ lưu status, không lưu cursor | Không biết tiếp tục từ dòng nào | Lưu nextRow và sourceLastRow |
| Lưu checkpoint trước khi ghi output | Bỏ qua batch chưa ghi | Ghi output, flush, rồi mới lưu state |
| Dùng appendRow khi retry | Bản ghi trùng | Ghi vào vùng xác định hoặc deduplicate theo khóa |
| Hai execution cùng đọc state | Cursor bị ghi đè hoặc batch chạy trùng | Dùng LockService |
| Tạo trigger mỗi lần mà không dọn trigger cũ | Nhiều execution trùng | Quản lý trigger theo handler và người tạo |
| Dùng User Properties cho job chung | Trigger/tài khoản khác không thấy state chung | Chọn Script/Document Properties phù hợp |
| Lưu cả mảng dữ liệu trong Properties | Vượt giới hạn store và khó bảo trì | Chỉ lưu metadata nhỏ |
| Mỗi dòng ghi một lần | Chậm, tốn quota | Đọc/ghi theo batch bằng mảng |
| Không chốt snapshot nguồn | Kết quả trộn nhiều phiên bản dữ liệu | Freeze, staging hoặc batch bất biến |
| Retry vô hạn khi lỗi quyền/schema | Tiêu quota mà không tiến | Phân loại lỗi, giới hạn retry |
| Xóa state khi job lỗi | Mất khả năng tiếp tục và điều tra | Giữ checkpoint và lastError |
| Tự reset nextRow về 2 khi JSON lỗi | Ghi đè/nhân bản output | Dừng và phục hồi có kiểm soát |
| Chuyển Owner nhưng quên trigger | Job chạy bằng tài khoản cũ hoặc ngừng | Tạo trigger dưới tài khoản mới |
| Dùng một key cho nhiều job | Job ghi đè trạng thái nhau | Key riêng theo job/file hoặc store riêng |
| Không dọn output cũ | Dòng dư bị tính vào báo cáo | Xóa vùng output chuyên dụng hoặc version output theo run |

### 20.2. Checklist trước khi phát hành

| Hạng mục | Điều kiện đạt |
|---|---|
| **Nguồn** | Có schema, grain, snapshot/batch ID và phạm vi dòng |
| **State** | Có schemaVersion, runId, status, cursor và timestamp |
| **Properties** | Chọn đúng scope, state nhỏ, không chứa secret |
| **Batch** | Kích thước đã đo trên dữ liệu đại diện |
| **Idempotency** | Retry không append trùng hoặc cộng dồn sai |
| **Checkpoint order** | Ghi output và xác nhận trước khi tiến cursor |
| **Concurrency** | LockService bảo vệ state và vùng ghi |
| **Trigger** | Có một tài khoản vận hành, quản lý trigger và quyền |
| **Retry/cancel** | Có trạng thái lỗi, retry giới hạn và dừng an toàn |
| **Snapshot** | Nguồn không thay đổi giữa các batch hoặc có staging |
| **Audit** | Có runId, batch, thời gian, số dòng và lỗi |
| **Quota** | Đã kiểm tra giới hạn hiện hành và có khoảng an toàn |
| **Nghiệm thu** | Các ca lỗi, retry, concurrency và đối soát PASS |

## 21. Ghi nhớ

`PropertiesService` phù hợp để lưu **checkpoint nhỏ**, chẳng hạn run ID, trạng thái, dòng tiếp theo và thời điểm cập nhật. Nó không phải cơ sở dữ liệu để chứa toàn bộ giao dịch. Chọn Script, User hay Document Properties theo phạm vi chia sẻ của job.

Một batch an toàn cần **đọc → validate/transform → ghi vào vùng xác định → flush → lưu checkpoint**. Dùng `LockService` để tránh execution cạnh tranh; dùng time-driven trigger để tiếp tục khi cần; phân loại lỗi và chỉ retry sau khi đã xử lý nguyên nhân.

Điểm quyết định là **idempotency và snapshot**: nếu batch chạy lại, nó không được tạo dữ liệu trùng; nếu nguồn thay đổi giữa các lần chạy, kết quả phải được phát hiện hoặc xử lý trên snapshot bất biến. Chỉ đưa job vào vận hành khi có thể xem trạng thái, retry, cancel, đối soát và bàn giao trigger/quyền cho người phụ trách tiếp theo.
