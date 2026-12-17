# Ghi log, cảnh báo trễ hạn và giới hạn số lần thử lại khi gặp lỗi

Một bảng theo dõi công việc trong Google Sheets có thể lưu đúng hạn hoàn thành, người phụ trách và trạng thái, nhưng nếu không có cơ chế theo dõi tự động thì người vận hành vẫn phải mở bảng mỗi ngày để tìm việc quá hạn. Nếu Apps Script gửi email cảnh báo rồi gặp lỗi khi ghi trạng thái, lần chạy tiếp theo có thể gửi trùng. Nếu script thử lại vô hạn khi dịch vụ đang lỗi hoặc hết quota, log bị nhiễu và hệ thống có thể tiếp tục thất bại.

Trong module **BUSINESS_INTELLIGENCE**, Google Sheets và Apps Script có thể hỗ trợ thu thập, kiểm tra và cập nhật dữ liệu vận hành trước khi đưa kết quả vào báo cáo. Bài thuộc chương **Apps Script nâng cao cho Sheets** và tập trung vào ba năng lực phối hợp: **ghi log có thể truy vết, phát hiện công việc trễ hạn và thử lại có giới hạn khi gặp lỗi**. Người học sẽ xây một quy trình gửi cảnh báo theo lịch, lưu trạng thái từng lần thử, dùng exponential backoff và ngăn hai lần chạy đồng thời xử lý cùng một dòng.

Ví dụ dùng bảng công việc giả định. Email, mã công việc và mốc thời gian chỉ phục vụ thực hành; không phải dữ liệu của một tổ chức cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế sheet Tasks và RunLog để theo dõi hạn, trạng thái cảnh báo, lần thử, lỗi và thời điểm thử tiếp theo.
2. Dùng Apps Script time-driven trigger để quét công việc quá hạn theo lịch.
3. Ghi log ở Execution log/Cloud Logging và trong Google Sheets, có run ID để nối các sự kiện.
4. Dùng LockService để ngăn các lần chạy chồng lấn.
5. Thiết kế trạng thái SENDING, SENT, RETRY, HOLD, DEAD và UNKNOWN để quản lý vòng đời cảnh báo.
6. Áp dụng exponential backoff, giới hạn tổng số lần thử và phân biệt lỗi tạm thời với lỗi cần can thiệp.
7. Xử lý tình huống script dừng giữa lúc gửi email và ghi trạng thái, giảm nguy cơ gửi cảnh báo trùng.
8. Kiểm thử trigger, quyền, múi giờ, quota, log và quy trình khôi phục trước khi vận hành thật.

## 1. Tách ba nhiệm vụ: phát hiện, thông báo và ghi nhận

### 1.1. Ba việc phải hoàn thành cho mỗi cảnh báo

Một cảnh báo quá hạn có ba bước:

1. **Phát hiện:** xác định công việc chưa hoàn tất và hạn đã qua.
2. **Thông báo:** gửi email hoặc thông báo đến người phụ trách.
3. **Ghi nhận:** lưu rằng hệ thống đã gửi, đang thử lại hay cần người vận hành xử lý.

Nếu chỉ thực hiện bước gửi email, hệ thống không biết lần chạy sau có cần gửi lại hay không. Nếu chỉ cập nhật trạng thái trước khi gửi, một lỗi xảy ra sau cập nhật có thể khiến cảnh báo không bao giờ được gửi. Vì vậy cần một trạng thái trung gian và quy tắc phục hồi.

### 1.2. Luồng xử lý

~~~mermaid
flowchart TD
    A["Time-driven trigger chạy"] --> B["Đọc Tasks và kiểm tra schema"]
    B --> C["Chọn việc chưa DONE và đã quá hạn"]
    C --> D["Kiểm AlertState, NextRetryAt và AttemptCount"]
    D --> E["Ghi SENDING trước khi gửi"]
    E --> F["Gửi email cảnh báo"]
    F --> G{"Gửi thành công?"}
    G -->|Có| H["Ghi SENT và AlertSentAt"]
    G -->|Không| I["Phân loại lỗi"]
    I --> J{"Lỗi tạm thời và còn lượt thử?"}
    J -->|Có| K["Ghi RETRY và NextRetryAt"]
    J -->|Không| L["Ghi HOLD / DEAD / UNKNOWN"]
    H --> M["Ghi RunLog"]
    K --> M
    L --> M
~~~

Một lần chạy có thể bỏ qua nhiều dòng không đến hạn hoặc đã gửi. Log cần ghi các sự kiện có ý nghĩa để người vận hành hiểu hệ thống đã xử lý gì và vì sao.

### 1.3. Phân biệt log kỹ thuật và trạng thái nghiệp vụ

- **Execution log:** ghi thông tin kỹ thuật của lần chạy, lỗi và thời gian thực thi.
- **RunLog sheet:** ghi lịch sử theo TaskID, run ID, sự kiện và số lần thử để người quản lý tra cứu.
- **Tasks:** lưu trạng thái hiện tại của từng công việc và lần thử tiếp theo.

Không dùng một ô LastError duy nhất làm lịch sử đầy đủ. Ô đó chỉ phản ánh lỗi gần nhất; RunLog mới giữ được chuỗi sự kiện.

## 2. Thiết kế dữ liệu trong Google Sheets

### 2.1. Sheet Tasks

Tạo sheet **Tasks** với các cột theo đúng thứ tự:

| Cột | Header | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|---|
| A | TaskID | Text | Mã công việc duy nhất |
| B | OwnerEmail | Text | Email người nhận cảnh báo |
| C | DueAt | Date/DateTime | Thời hạn hoàn thành |
| D | Status | Text | OPEN, IN_PROGRESS hoặc DONE |
| E | AlertState | Text | Trạng thái gửi cảnh báo |
| F | AttemptCount | Number | Tổng số lần gửi đã bắt đầu |
| G | LastAttemptAt | DateTime | Thời điểm bắt đầu lần thử gần nhất |
| H | NextRetryAt | DateTime | Thời điểm được phép thử tiếp |
| I | AlertSentAt | DateTime | Thời điểm MailApp chấp nhận gửi |
| J | LastError | Text | Lỗi gần nhất, đã rút gọn |

Một dòng đại diện cho một TaskID. TaskID phải **không rỗng và duy nhất**; nếu có hai dòng trùng mã, script sẽ không thể xác định chắc chắn trạng thái nào thuộc công việc nào.

### 2.2. Giá trị trạng thái

| AlertState | Ý nghĩa | Hành động của lần chạy sau |
|---|---|---|
| *(trống)* | Chưa gửi cảnh báo | Có thể xử lý khi quá hạn |
| **SENDING** | Đã ghi nhận bắt đầu gửi | Chờ lease; nếu quá lâu chuyển UNKNOWN để kiểm tra |
| **SENT** | Lệnh gửi được chấp nhận | Không gửi lại |
| **RETRY** | Lỗi tạm thời, đã đặt lịch thử lại | Chỉ thử khi đến NextRetryAt |
| **HOLD** | Tạm dừng do quota hoặc điều kiện cần can thiệp | Chờ người vận hành xử lý |
| **DEAD** | Lỗi không thể tự thử lại hoặc đã hết lượt | Không tự gửi lại |
| **UNKNOWN** | Không xác định chắc lần gửi trước đã hoàn tất chưa | Kiểm tra thủ công trước khi reset |

Các trạng thái được viết hoa để tránh nhầm lẫn do cách nhập khác nhau. Không dùng giá trị tùy ý như “đã gửi rồi”, “lỗi lần 2” trong cột trạng thái.

### 2.3. Sheet RunLog

Tạo sheet **RunLog** với các cột:

| Cột | Header | Ý nghĩa |
|---|---|---|
| A | Timestamp | Thời điểm sự kiện |
| B | RunId | Mã duy nhất của lần chạy |
| C | TaskID | Công việc liên quan |
| D | Event | Loại sự kiện |
| E | Attempt | Lần thử |
| F | NextRetryAt | Lịch thử tiếp nếu có |
| G | Detail | Ghi chú hoặc lỗi đã rút gọn |

Các Event có thể gồm:

- RUN_STARTED, RUN_FINISHED.
- SKIP_NOT_DUE, SKIP_DONE, SKIP_RETRY_NOT_DUE.
- ATTEMPT_STARTED, SENT.
- RETRY_SCHEDULED, DEAD, HOLD, UNKNOWN.
- INVALID_DUE_AT, INVALID_EMAIL, DUPLICATE_TASK_ID.
- SENT_STATE_WRITE_FAILED, LOG_WRITE_FAILED.

RunId giúp ghép nhiều sự kiện thuộc cùng một lần chạy. TaskID giúp truy lịch sử của một công việc qua nhiều lần chạy.

### 2.4. Dữ liệu mẫu

| TaskID | OwnerEmail | DueAt | Status | AlertState | AttemptCount |
|---|---|---|---|---|---:|
| **BI-101** | analyst@example.com | 10/12/2026 17:00 | OPEN | *(trống)* | **0** |
| **BI-102** | owner@example.com | 14/12/2026 17:00 | IN_PROGRESS | RETRY | **1** |
| **BI-103** | manager@example.com | 18/12/2026 17:00 | OPEN | *(trống)* | **0** |
| **BI-104** | analyst@example.com | 01/12/2026 17:00 | DONE | *(trống)* | **0** |

Các cột LastAttemptAt, NextRetryAt, AlertSentAt và LastError để trống khi chưa có sự kiện tương ứng. Với BI-102, giả định NextRetryAt đã đến; nếu chưa đến, lần chạy phải bỏ qua.

## 3. Chốt quy tắc quá hạn và múi giờ

### 3.1. Công việc nào được xem là quá hạn?

Trong bài, một dòng đủ điều kiện cảnh báo khi:

- TaskID hợp lệ và không trùng.
- Status là OPEN hoặc IN_PROGRESS.
- DueAt là ngày giờ hợp lệ.
- DueAt nhỏ hơn thời điểm hiện tại.
- AlertState chưa SENT, DEAD, HOLD hoặc UNKNOWN.
- Nếu đang RETRY, NextRetryAt đã đến.

Công việc DONE không cần cảnh báo. Công việc chưa tới hạn không được gửi chỉ vì trigger vừa chạy.

Có thể dùng định dạng có điều kiện trong Google Sheets để tô màu dòng quá hạn. Với dữ liệu bắt đầu ở hàng 2 và cột C là DueAt, D là Status, công thức tùy chỉnh:

~~~excel
=AND($D2<>"DONE",$C2<NOW())
~~~

Quy tắc tô màu chỉ hỗ trợ người xem; Apps Script vẫn phải tự kiểm điều kiện trước khi gửi.

### 3.2. DueAt phải là ngày giờ thực

Cột DueAt cần chứa giá trị Date/DateTime của Sheets, không phải chuỗi như “10/12/2026 17:00”. Nếu dữ liệu nhập từ CSV hoặc form, kiểm kiểu dữ liệu và locale.

Nếu nghiệp vụ chỉ có ngày mà không có giờ, phải thống nhất thời điểm chốt hạn. Ví dụ, hạn ngày 10/12 có thể được hiểu là 17:00 giờ địa phương hoặc cuối ngày. Không để script tự hiểu ngày-only là nửa đêm rồi gửi cảnh báo từ đầu ngày.

### 3.3. Đồng bộ múi giờ

Kiểm tra:

- Spreadsheet timezone trong **File → Settings**.
- Apps Script project timezone trong **Project Settings**.
- Múi giờ nghiệp vụ dùng để nhập DueAt và đọc log.

Ví dụ dưới đây lấy múi giờ của spreadsheet để định dạng thời hạn trong email. Việc so sánh Date trong Apps Script dựa trên thời điểm; người thiết kế vẫn phải bảo đảm dữ liệu DueAt được tạo theo múi giờ đúng. Nên lưu DateTime đầy đủ và tránh chuyển qua chuỗi ngày không có múi giờ.

### 3.4. Trigger không chạy đúng từng giây

Time-driven trigger chạy theo lịch và có thể có độ trễ do cơ chế lập lịch của Apps Script. Trigger 15 phút không phải cam kết rằng email sẽ được gửi chính xác 15 phút sau hạn. Nếu SLA yêu cầu gần thời gian thực, cần nền tảng thông báo phù hợp hơn hoặc thiết kế lịch chạy và giám sát theo mức dịch vụ đã thống nhất.

## 4. Ghi log trong Apps Script và trong Sheets

### 4.1. Execution log và Cloud Logging

Trong Apps Script, có thể dùng:

~~~javascript
console.log(JSON.stringify({
  runId: runId,
  taskId: taskId,
  event: 'ATTEMPT_STARTED',
  attempt: attempt
}));
~~~

Thông tin xuất hiện trong phần **Executions** và log của Apps Script; khi dự án được cấu hình phù hợp, log cũng có thể xem qua Cloud Logging.

Nên ghi:

- RunId.
- TaskID.
- Tên sự kiện.
- Số lần thử.
- Thời điểm và thời lượng nếu cần.
- Mã lỗi hoặc thông báo đã rút gọn.

Không ghi toàn bộ dòng Tasks, email cá nhân, dữ liệu khách hàng hoặc nội dung nhạy cảm vào log nếu không cần thiết.

### 4.2. RunLog giúp kiểm toán theo công việc

RunLog phù hợp cho người quản lý muốn biết:

- Công việc nào đã được phát hiện quá hạn.
- Cảnh báo đã được gửi hay đang thử lại.
- Lỗi nào xảy ra và khi nào.
- Khi nào lần thử tiếp theo được lên lịch.
- Vì sao một dòng bị chuyển sang HOLD, DEAD hoặc UNKNOWN.

Log là dữ liệu vận hành: cần giới hạn người có quyền sửa, quy định thời gian lưu và tránh để cộng tác viên tùy tiện xóa lịch sử.

### 4.3. Ghi log không được làm mất lỗi gốc

Nếu appendRow vào RunLog cũng thất bại, script vẫn cần ghi lỗi vào Execution log. Một lỗi ghi log không nên che lỗi gửi email ban đầu.

Với lượng sự kiện nhỏ, appendRow cho mỗi sự kiện dễ đọc. Với số lượng lớn, nên gom nhiều log vào mảng rồi ghi theo batch để giảm số lần gọi dịch vụ Sheets; đồng thời bảo đảm các sự kiện quan trọng vẫn được lưu khi xử lý lỗi.

### 4.4. Rút gọn lỗi và bảo vệ dữ liệu

Chỉ ghi thông tin cần để chẩn đoán. Ví dụ:

- Nên ghi: “Invalid recipient”, “Service unavailable”, “Daily email quota exceeded”.
- Tránh ghi: toàn bộ email body, danh sách khách hàng hoặc token truy cập.

Nếu thông báo lỗi có chứa địa chỉ email, nên che trước khi ghi RunLog. Log không phải nơi lưu credential; dùng Script Properties hoặc cơ chế quản lý bí mật được tổ chức phê duyệt cho cấu hình cần bảo vệ.

## 5. Thiết kế retry có giới hạn

### 5.1. Không phải lỗi nào cũng nên thử lại

Phân loại thực hành:

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| **Tạm thời** | Service unavailable, timeout, backend error, rate limit ngắn | RETRY nếu còn lượt |
| **Lỗi dữ liệu/người nhận** | Email sai định dạng, thiếu TaskID, DueAt không hợp lệ | DEAD hoặc bỏ qua để sửa dữ liệu |
| **Quota theo ngày** | Đã dùng hết quota email trong ngày | HOLD, chờ quota được xử lý |
| **Lỗi không phân loại được** | Thông báo ngoại lệ không rõ nguyên nhân | UNKNOWN, cần người vận hành xem |
| **Hết lượt thử** | Lỗi tạm thời vẫn còn sau lần thử tối đa | DEAD và cảnh báo người quản trị |

Không thử lại vô hạn với email sai, quyền bị thu hồi hoặc cấu trúc sheet sai. Những lỗi này cần sửa nguyên nhân trước.

### 5.2. Exponential backoff

Một cách phổ biến là tăng khoảng chờ theo lũy thừa:

\[
Delay(a)=\min(BaseDelay\times 2^{a-1},MaxDelay)
\]

Trong ví dụ:

- BaseDelay = **15 phút**.
- MaxDelay = **60 phút**.
- MaxAttempts = **4 lần gửi tổng cộng**, bao gồm lần đầu.

| Lần thử vừa thất bại | Thời gian chờ trước lượt kế | Nếu vẫn lỗi |
|---:|---:|---|
| **1** | **15 phút** | Lên lịch lần 2 |
| **2** | **30 phút** | Lên lịch lần 3 |
| **3** | **60 phút** | Lên lịch lần 4 |
| **4** | Không còn lượt | Chuyển DEAD |

Khoảng chờ là thời điểm sớm nhất được phép thử. Nếu trigger chạy mỗi 15 phút, lần thử thực tế diễn ra ở lần trigger tiếp theo sau NextRetryAt, không nhất thiết đúng từng phút.

### 5.3. Giới hạn tổng số lần thử

AttemptCount tăng **ngay trước khi gọi gửi email**, sau khi trạng thái SENDING đã được lưu. Khi AttemptCount đạt 4 và lần thứ tư vẫn thất bại, chuyển DEAD.

Giới hạn này bảo vệ hệ thống khỏi:

- Lặp email không kiểm soát.
- Tốn quota và thời gian thực thi.
- Ghi log quá nhiều.
- Tiếp tục xử lý lỗi cần người quản trị can thiệp.

Không reset AttemptCount chỉ để làm một dòng được thử lại liên tục. Nếu cần mở lại, phải ghi lý do, người phê duyệt và lần reset vào log.

### 5.4. Vì sao cần LockService?

Hai trigger hoặc hai lần chạy thủ công có thể chồng lấn. Nếu cả hai cùng đọc một dòng AlertState trống và AttemptCount = 0, chúng có thể cùng gửi cảnh báo.

Dùng:

~~~javascript
const lock = LockService.getScriptLock();
if (!lock.tryLock(30000)) {
  console.warn('Another execution is already processing alerts.');
  return;
}
~~~

Khóa script giúp chỉ một lần chạy trong project đi vào vùng xử lý tại một thời điểm. Luôn giải phóng khóa trong finally. LockService không thay thế khóa ở hệ thống bên ngoài và không bảo đảm chống trùng nếu một email đã được chấp nhận nhưng trạng thái không được lưu.

## 6. Mã Apps Script hoàn chỉnh cho ví dụ

### 6.1. Quy ước trước khi chạy

Code dưới đây giả định:

- Script được gắn với spreadsheet chứa sheet Tasks.
- Tasks có đúng các header và thứ tự cột ở mục 2.1.
- Các cột E:J là sáu cột trạng thái do script quản lý, nằm liền nhau.
- RunLog được script tạo nếu chưa có.
- DueAt là Date/DateTime thật.
- Chạy thử với DRY_RUN = true trước; chỉ đổi thành false sau khi kiểm thử quyền và người nhận.

~~~javascript
const CFG = {
  TASK_SHEET: 'Tasks',
  LOG_SHEET: 'RunLog',
  MAX_ATTEMPTS: 4,
  BASE_DELAY_MINUTES: 15,
  MAX_DELAY_MINUTES: 60,
  SENDING_LEASE_MINUTES: 45,
  DRY_RUN: true
};

const LOG_HEADERS = [
  'Timestamp',
  'RunId',
  'TaskID',
  'Event',
  'Attempt',
  'NextRetryAt',
  'Detail'
];

function processOverdueAlerts() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(30000)) {
    console.warn('Another execution is already processing alerts.');
    return;
  }

  const runId = Utilities.getUuid();
  let logSheet = null;

  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    if (!ss) {
      throw new Error('No active spreadsheet. Use openById for a standalone script.');
    }

    const taskSheet = ss.getSheetByName(CFG.TASK_SHEET);
    if (!taskSheet) {
      throw new Error('Missing sheet: ' + CFG.TASK_SHEET);
    }

    logSheet = getOrCreateLogSheet(ss);
    const values = taskSheet.getDataRange().getValues();

    if (values.length < 2) {
      logEvent(logSheet, runId, '', 'RUN_NO_TASKS', 0, '', 'No task rows.');
      return;
    }

    const headers = values[0].map(function (value) {
      return String(value).trim();
    });

    const required = [
      'TaskID',
      'OwnerEmail',
      'DueAt',
      'Status',
      'AlertState',
      'AttemptCount',
      'LastAttemptAt',
      'NextRetryAt',
      'AlertSentAt',
      'LastError'
    ];

    const index = {};
    required.forEach(function (name) {
      index[name] = headers.indexOf(name);
      if (index[name] < 0) {
        throw new Error('Missing required header: ' + name);
      }
    });

    const stateFields = [
      'AlertState',
      'AttemptCount',
      'LastAttemptAt',
      'NextRetryAt',
      'AlertSentAt',
      'LastError'
    ];

    const stateStart = index[stateFields[0]];
    const stateFieldsAreContiguous = stateFields.every(function (name, offset) {
      return index[name] === stateStart + offset;
    });

    if (!stateFieldsAreContiguous) {
      throw new Error('AlertState through LastError must be adjacent columns in this order.');
    }

    const taskIdCounts = Object.create(null);
    values.slice(1).forEach(function (row) {
      const id = String(row[index.TaskID] || '').trim();
      if (id) {
        taskIdCounts[id] = (taskIdCounts[id] || 0) + 1;
      }
    });

    const now = new Date();
    const timeZone = ss.getSpreadsheetTimeZone();

    logEvent(logSheet, runId, '', 'RUN_STARTED', 0, '', 'Task rows: ' + (values.length - 1));

    for (let i = 1; i < values.length; i++) {
      const row = values[i];
      const rowNumber = i + 1;
      const taskId = String(row[index.TaskID] || '').trim();

      if (!taskId) {
        logEvent(logSheet, runId, '', 'SKIP_MISSING_TASK_ID', 0, '', 'Row ' + rowNumber);
        continue;
      }

      if (taskIdCounts[taskId] > 1) {
        logEvent(logSheet, runId, taskId, 'DUPLICATE_TASK_ID', 0, '', 'Resolve duplicate key before sending.');
        continue;
      }

      const status = String(row[index.Status] || '').trim().toUpperCase();

      if (!['OPEN', 'IN_PROGRESS', 'DONE'].includes(status)) {
        logEvent(logSheet, runId, taskId, 'INVALID_STATUS', 0, '', 'Status must be OPEN, IN_PROGRESS or DONE.');
        continue;
      }

      if (status === 'DONE') {
        continue;
      }

      const dueAt = row[index.DueAt];
      if (!isValidDate(dueAt)) {
        logEvent(logSheet, runId, taskId, 'INVALID_DUE_AT', 0, '', 'DueAt must be a real date/time value.');
        continue;
      }

      if (dueAt.getTime() >= now.getTime()) {
        continue;
      }

      const state = String(row[index.AlertState] || '').trim().toUpperCase();

      if (isValidDate(row[index.AlertSentAt])) {
        if (state !== 'SENT') {
          row[index.AlertState] = 'SENT';
          row[index.LastError] = 'AlertSentAt already exists; automatic resend suppressed.';
          writeTaskState(taskSheet, rowNumber, index, row);
          SpreadsheetApp.flush();
          logEvent(
            logSheet,
            runId,
            taskId,
            'RECONCILED_SENT_MARKER',
            Number(row[index.AttemptCount] || 0),
            '',
            'Existing AlertSentAt prevents automatic resend.'
          );
        }
        continue;
      }

      if (['SENT', 'HOLD', 'DEAD', 'UNKNOWN'].includes(state)) {
        continue;
      }

      if (state === 'SENDING') {
        const lastAttemptAt = row[index.LastAttemptAt];
        const leaseMs = CFG.SENDING_LEASE_MINUTES * 60 * 1000;
        const stillWithinLease =
          isValidDate(lastAttemptAt) &&
          (now.getTime() - lastAttemptAt.getTime()) < leaseMs;

        if (stillWithinLease) {
          continue;
        }

        row[index.AlertState] = 'UNKNOWN';
        row[index.LastError] =
          'Previous run stopped while sending. Verify delivery before manual retry.';
        writeTaskState(taskSheet, rowNumber, index, row);
        SpreadsheetApp.flush();

        logEvent(
          logSheet,
          runId,
          taskId,
          'UNKNOWN',
          Number(row[index.AttemptCount] || 0),
          '',
          'Stale SENDING state; manual reconciliation required.'
        );
        continue;
      }

      if (state !== '' && state !== 'RETRY') {
        row[index.AlertState] = 'UNKNOWN';
        row[index.LastError] = 'Unrecognized AlertState: ' + state;
        writeTaskState(taskSheet, rowNumber, index, row);
        SpreadsheetApp.flush();
        logEvent(logSheet, runId, taskId, 'UNKNOWN', 0, '', 'Unrecognized alert state.');
        continue;
      }

      if (state === 'RETRY') {
        const nextRetryAt = row[index.NextRetryAt];

        if (!isValidDate(nextRetryAt)) {
          row[index.AlertState] = 'UNKNOWN';
          row[index.LastError] = 'RETRY state has an invalid NextRetryAt value.';
          writeTaskState(taskSheet, rowNumber, index, row);
          SpreadsheetApp.flush();
          logEvent(logSheet, runId, taskId, 'UNKNOWN', 0, '', 'Invalid retry schedule.');
          continue;
        }

        if (nextRetryAt.getTime() > now.getTime()) {
          continue;
        }
      }

      const attemptCount = Number(row[index.AttemptCount] || 0);

      if (!Number.isInteger(attemptCount) || attemptCount < 0) {
        row[index.AlertState] = 'UNKNOWN';
        row[index.LastError] = 'AttemptCount must be a non-negative integer.';
        writeTaskState(taskSheet, rowNumber, index, row);
        SpreadsheetApp.flush();
        logEvent(logSheet, runId, taskId, 'UNKNOWN', 0, '', 'Invalid AttemptCount.');
        continue;
      }

      if (attemptCount >= CFG.MAX_ATTEMPTS) {
        row[index.AlertState] = 'DEAD';
        row[index.LastError] = 'Maximum attempts already reached.';
        writeTaskState(taskSheet, rowNumber, index, row);
        SpreadsheetApp.flush();
        logEvent(logSheet, runId, taskId, 'DEAD', attemptCount, '', 'Maximum attempts reached.');
        continue;
      }

      const email = String(row[index.OwnerEmail] || '').trim();

      if (!isValidEmail(email)) {
        row[index.AlertState] = 'DEAD';
        row[index.LastError] = 'Missing or invalid OwnerEmail.';
        writeTaskState(taskSheet, rowNumber, index, row);
        SpreadsheetApp.flush();
        logEvent(logSheet, runId, taskId, 'INVALID_EMAIL', attemptCount, '', 'Correct OwnerEmail before retry.');
        continue;
      }

      if (CFG.DRY_RUN) {
        logEvent(
          logSheet,
          runId,
          taskId,
          'DRY_RUN_WOULD_SEND',
          attemptCount,
          '',
          'No email sent. Set DRY_RUN to false only after validation.'
        );
        continue;
      }

      const attempt = attemptCount + 1;

      row[index.AlertState] = 'SENDING';
      row[index.AttemptCount] = attempt;
      row[index.LastAttemptAt] = now;
      row[index.NextRetryAt] = '';
      row[index.LastError] = '';

      writeTaskState(taskSheet, rowNumber, index, row);
      SpreadsheetApp.flush();

      logEvent(logSheet, runId, taskId, 'ATTEMPT_STARTED', attempt, '', 'Sending overdue alert.');

      const dueText = Utilities.formatDate(
        dueAt,
        timeZone,
        'yyyy-MM-dd HH:mm'
      );

      try {
        MailApp.sendEmail({
          to: email,
          subject: '[BI] Overdue task: ' + taskId,
          body:
            'Task ID: ' + taskId + '\n' +
            'Due at: ' + dueText + '\n' +
            'Current status: ' + status + '\n\n' +
            'Please review the task and update its status in the tracker.'
        });
      } catch (sendError) {
        const message = safeError(sendError);
        const category = classifyEmailError(message);
        let eventName = 'UNKNOWN';
        let nextRetryAt = '';

        if (category === 'TRANSIENT') {
          if (attempt < CFG.MAX_ATTEMPTS) {
            const delay = retryDelayMinutes(attempt);
            nextRetryAt = new Date(now.getTime() + delay * 60 * 1000);
            row[index.AlertState] = 'RETRY';
            row[index.NextRetryAt] = nextRetryAt;
            eventName = 'RETRY_SCHEDULED';
          } else {
            row[index.AlertState] = 'DEAD';
            row[index.NextRetryAt] = '';
            eventName = 'DEAD';
          }
        } else if (category === 'HOLD') {
          row[index.AlertState] = 'HOLD';
          row[index.NextRetryAt] = '';
          eventName = 'HOLD';
        } else if (category === 'PERMANENT') {
          row[index.AlertState] = 'DEAD';
          row[index.NextRetryAt] = '';
          eventName = 'DEAD';
        } else {
          row[index.AlertState] = 'UNKNOWN';
          row[index.NextRetryAt] = '';
          eventName = 'UNKNOWN';
        }

        row[index.LastError] = message;

        try {
          writeTaskState(taskSheet, rowNumber, index, row);
          SpreadsheetApp.flush();
        } catch (stateError) {
          console.error(JSON.stringify({
            runId: runId,
            taskId: taskId,
            event: 'STATE_WRITE_FAILED',
            error: safeError(stateError)
          }));
          logEvent(
            logSheet,
            runId,
            taskId,
            'STATE_WRITE_FAILED',
            attempt,
            nextRetryAt,
            'Could not persist send error state.'
          );
          continue;
        }

        logEvent(logSheet, runId, taskId, eventName, attempt, nextRetryAt, message);
        continue;
      }

      row[index.AlertState] = 'SENT';
      row[index.AlertSentAt] = new Date();
      row[index.NextRetryAt] = '';
      row[index.LastError] = '';

      try {
        writeTaskState(taskSheet, rowNumber, index, row);
        SpreadsheetApp.flush();
        logEvent(logSheet, runId, taskId, 'SENT', attempt, '', 'MailApp accepted the send request.');
      } catch (stateError) {
        console.error(JSON.stringify({
          runId: runId,
          taskId: taskId,
          event: 'SENT_STATE_WRITE_FAILED',
          error: safeError(stateError)
        }));
        logEvent(
          logSheet,
          runId,
          taskId,
          'SENT_STATE_WRITE_FAILED',
          attempt,
          '',
          'Email send returned successfully, but SENT state could not be saved.'
        );
      }
    }

    logEvent(logSheet, runId, '', 'RUN_FINISHED', 0, '', 'Alert scan completed.');
  } catch (error) {
    const message = safeError(error);
    console.error(JSON.stringify({
      runId: runId,
      event: 'RUN_FAILED',
      error: message
    }));

    if (logSheet) {
      logEvent(logSheet, runId, '', 'RUN_FAILED', 0, '', message);
    }
  } finally {
    lock.releaseLock();
  }
}

function getOrCreateLogSheet(ss) {
  let sheet = ss.getSheetByName(CFG.LOG_SHEET);

  if (!sheet) {
    sheet = ss.insertSheet(CFG.LOG_SHEET);
  }

  if (sheet.getLastRow() === 0) {
    sheet.getRange(1, 1, 1, LOG_HEADERS.length).setValues([LOG_HEADERS]);
  }

  return sheet;
}

function writeTaskState(sheet, rowNumber, index, row) {
  const fields = [
    'AlertState',
    'AttemptCount',
    'LastAttemptAt',
    'NextRetryAt',
    'AlertSentAt',
    'LastError'
  ];

  const start = index[fields[0]];
  const contiguous = fields.every(function (name, offset) {
    return index[name] === start + offset;
  });

  if (!contiguous) {
    throw new Error('State columns are not contiguous.');
  }

  const stateValues = fields.map(function (name) {
    return row[index[name]];
  });

  sheet.getRange(rowNumber, start + 1, 1, fields.length).setValues([stateValues]);
}

function logEvent(sheet, runId, taskId, eventName, attempt, nextRetryAt, detail) {
  const timestamp = new Date();
  const safeDetail = String(detail || '').slice(0, 400);

  console.log(JSON.stringify({
    timestamp: timestamp.toISOString(),
    runId: runId,
    taskId: taskId,
    event: eventName,
    attempt: attempt,
    detail: safeDetail
  }));

  if (!sheet) {
    return;
  }

  try {
    sheet.appendRow([
      timestamp,
      runId,
      taskId,
      eventName,
      attempt || '',
      nextRetryAt || '',
      safeDetail
    ]);
  } catch (error) {
    console.error(JSON.stringify({
      runId: runId,
      taskId: taskId,
      event: 'LOG_WRITE_FAILED',
      error: safeError(error)
    }));
  }
}

function isValidDate(value) {
  return value instanceof Date && !isNaN(value.getTime());
}

function isValidEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

function retryDelayMinutes(attempt) {
  return Math.min(
    CFG.BASE_DELAY_MINUTES * Math.pow(2, attempt - 1),
    CFG.MAX_DELAY_MINUTES
  );
}

function classifyEmailError(message) {
  if (/daily quota|email quota|too many times for one day/i.test(message)) {
    return 'HOLD';
  }

  if (/invalid email|invalid recipient|not authorized|permission denied|authorization is required/i.test(message)) {
    return 'PERMANENT';
  }

  if (/temporarily unavailable|service unavailable|internal error|timed out|timeout|try again|rate limit|too many times in a short time|429|500|503|backend error/i.test(message)) {
    return 'TRANSIENT';
  }

  return 'UNKNOWN';
}

function safeError(error) {
  const raw = String(error && error.message ? error.message : error);
  return raw
    .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, '[email]')
    .slice(0, 400);
}

function installOverdueAlertTrigger() {
  const handler = 'processOverdueAlerts';
  const exists = ScriptApp.getProjectTriggers().some(function (trigger) {
    return trigger.getHandlerFunction() === handler;
  });

  if (exists) {
    console.log('Trigger already exists: ' + handler);
    return;
  }

  ScriptApp.newTrigger(handler)
    .timeBased()
    .everyMinutes(15)
    .create();

  console.log('Installed 15-minute trigger for ' + handler);
}
~~~

### 6.2. Những điểm quan trọng trong code

- **DRY_RUN = true:** chỉ ghi DRY_RUN_WOULD_SEND, không gửi email và không tăng AttemptCount. Hãy kiểm dữ liệu, quyền và người nhận trước khi đổi sang false.
- **LockService:** ngăn hai lần chạy trong cùng project cùng xử lý Tasks.
- **Ghi SENDING trước khi gửi:** lưu trạng thái và AttemptCount trước side effect; SpreadsheetApp.flush giúp đẩy thay đổi đang chờ.
- **SENT:** chỉ được ghi sau khi MailApp.sendEmail trả về thành công.
- **AlertSentAt:** là chốt phụ để ngăn gửi lại nếu trạng thái bị xóa nhầm; muốn mở một chu kỳ cảnh báo mới phải có quy tắc nghiệp vụ và thao tác reset có ghi log.
- **RETRY:** chỉ dùng cho lỗi được nhận diện là tạm thời và còn lượt thử.
- **HOLD:** dùng khi gặp quota theo ngày hoặc cần người vận hành can thiệp.
- **DEAD:** dùng cho lỗi không thể tự khắc phục hoặc đã hết lượt thử.
- **UNKNOWN:** dùng khi không thể xác định chắc trạng thái; không tự gửi lại.
- **SENDING quá thời gian lease:** chuyển UNKNOWN để kiểm tra thủ công, tránh gửi lại ngay sau một lần chạy bị dừng giữa chừng.
- **Chỉ ghi các cột E:J:** không ghi đè những cột khác của dòng Tasks.

Mẫu email chỉ gửi TaskID, hạn và trạng thái. Nếu thông báo cần chứa dữ liệu khách hàng hoặc nội dung kinh doanh, hãy kiểm tra quyền người nhận và tối thiểu hóa dữ liệu trước khi thêm vào body.

## 7. Cài trigger và cấp quyền

### 7.1. Cài đặt trong Apps Script

1. Mở spreadsheet chứa Tasks.
2. Chọn **Extensions → Apps Script**.
3. Dán code vào dự án gắn với spreadsheet.
4. Lưu dự án.
5. Kiểm tra tên sheet, header và timezone.
6. Giữ **DRY_RUN = true**.
7. Chạy thủ công hàm processOverdueAlerts để kiểm log và trạng thái mô phỏng.
8. Chạy hàm installOverdueAlertTrigger một lần để tạo trigger 15 phút.
9. Chấp thuận các quyền mà Google yêu cầu, bao gồm quyền đọc/ghi spreadsheet và gửi email.
10. Kiểm tra trang **Triggers** và **Executions** để xác nhận trigger đã được tạo và chạy.

Nếu dự án là standalone thay vì bound script, thay SpreadsheetApp.getActiveSpreadsheet() bằng SpreadsheetApp.openById('SPREADSHEET_ID') và lưu ID theo cấu hình phù hợp. Không đặt credential hoặc token trong sheet công khai.

### 7.2. Trigger chạy dưới danh tính người tạo

Installable trigger chạy dưới tài khoản đã tạo trigger. Vì vậy:

- Người tạo trigger phải có quyền truy cập spreadsheet.
- Người tạo phải có quyền gửi email theo chính sách Google Workspace.
- Nếu người tạo rời nhóm, bị thu hồi quyền hoặc tài khoản bị vô hiệu hóa, trigger có thể ngừng hoạt động.
- Trigger của cộng tác viên khác không tự động thay thế trigger của chủ sở hữu hiện tại.

Nên chỉ định một tài khoản vận hành ổn định theo chính sách tổ chức, có người chịu trách nhiệm rà soát quyền và tình trạng trigger.

### 7.3. Kiểm tra trigger trùng

Hàm installOverdueAlertTrigger tìm trigger cùng handler trong project của người dùng hiện tại trước khi tạo mới. Trigger có thể được cài bởi tài khoản khác; do đó vẫn cần kiểm danh sách trigger và người sở hữu trong dự án.

Không chạy hàm cài đặt nhiều lần từ nhiều tài khoản rồi giả định chỉ có một trigger toàn hệ thống.

### 7.4. Kiểm tra thời điểm và trạng thái chạy

Trong Apps Script:

- **Triggers:** xem handler, loại trigger và tài khoản cài.
- **Executions:** xem thời điểm chạy, thời lượng, trạng thái thành công/thất bại và lỗi.
- **RunLog:** xem từng TaskID và sự kiện.
- **Tasks:** xem trạng thái hiện tại, AttemptCount và NextRetryAt.

Một trigger tồn tại không có nghĩa lần chạy gần nhất thành công. Phải kiểm cả lịch sử thực thi và dữ liệu nghiệp vụ.

## 8. Xử lý lỗi và giới hạn retry

### 8.1. Ví dụ lịch thử lại

Giả sử BI-101 quá hạn và mỗi lần gửi gặp lỗi tạm thời:

| Thời điểm minh họa | Sự kiện | AttemptCount | AlertState | NextRetryAt |
|---|---|---:|---|---|
| 09:00 | Lần thử 1 lỗi tạm thời | **1** | RETRY | 09:15 |
| 09:15 hoặc lần trigger sau | Lần thử 2 lỗi | **2** | RETRY | 09:45 |
| 09:45 hoặc lần trigger sau | Lần thử 3 lỗi | **3** | RETRY | 10:45 |
| 10:45 hoặc lần trigger sau | Lần thử 4 lỗi | **4** | DEAD | *(trống)* |

Các giờ trên minh họa lịch sớm nhất; trigger 15 phút có thể chạy trễ hơn. Không đặt lịch thử tiếp nhỏ hơn chu kỳ trigger nếu kỳ vọng cần kiểm soát theo phút.

### 8.2. Lỗi dữ liệu không phải lỗi gửi tạm thời

Nếu DueAt không phải ngày thật, TaskID trống hoặc OwnerEmail không hợp lệ, script không nên thử gửi lặp. Sửa dữ liệu gốc trước rồi mới mở lại cảnh báo theo quy trình.

Ví dụ:

- Email sai: sửa OwnerEmail, ghi nhận người sửa, chuyển trạng thái về RETRY hoặc trạng thái chờ phù hợp.
- Status không thuộc danh mục: sửa danh mục hoặc dữ liệu.
- TaskID trùng: xác minh giao dịch/công việc, tạo khóa đúng.
- Header thiếu: sửa schema trước khi chạy lại.

Không tự biến mọi ngoại lệ thành retryable. Một lỗi không phân loại được nên chuyển UNKNOWN để người vận hành xem.

### 8.3. Quota email theo ngày

Quota dịch vụ có thể khác nhau theo loại tài khoản, chính sách Workspace và thời điểm. Không nên ghi cứng một con số quota cố định vào code. Kiểm tài liệu quota Apps Script hiện hành và theo dõi lỗi thực tế trong Executions.

Code chuyển lỗi nhận diện là quota theo ngày sang **HOLD**. Người vận hành có thể:

1. Kiểm quota và thời điểm quota được phép dùng lại.
2. Kiểm xem email nào đã được chấp nhận trước khi lỗi xuất hiện.
3. Xác nhận người nhận và nội dung còn hợp lệ.
4. Chuyển HOLD sang RETRY khi đã sẵn sàng, đặt NextRetryAt phù hợp.
5. Ghi người thực hiện và lý do vào RunLog.

Không dùng retry 15 phút để giải quyết quota đã hết trong ngày; điều đó chỉ tạo thêm lỗi và log.

### 8.4. Hết số lần thử

Khi lần thử thứ tư gặp lỗi tạm thời, script chuyển DEAD. Cần có một quy trình vận hành:

- Xem RunLog để xác định lỗi cuối và các lần thử trước.
- Sửa nguyên nhân gốc.
- Xác minh cảnh báo chưa được gửi thành công hoặc đã được xử lý.
- Chỉ người có trách nhiệm mới đặt lại AttemptCount/AlertState.
- Ghi sự kiện MANUAL_RESET, người thực hiện và lý do.

Không xóa RunLog để “làm sạch” trạng thái. Lịch sử cần được giữ để kiểm toán và cải thiện độ tin cậy.

## 9. Tránh gửi trùng và hiểu giới hạn exactly-once

### 9.1. Vì sao lưu SENDING trước khi gửi?

Nếu script gửi email trước rồi mới ghi trạng thái, một lần chạy khác có thể nhìn thấy AlertState trống và gửi lại. Ghi SENDING trước khi gọi MailApp làm giảm cửa sổ cạnh tranh đó.

LockService cũng đảm bảo một execution trong cùng project không đồng thời xử lý một dòng. Tuy vậy, khóa chỉ tồn tại trong thời gian thực thi; nó không tạo giao dịch nguyên tử giữa Google Sheets và dịch vụ email.

### 9.2. Trường hợp gửi thành công nhưng ghi SENT thất bại

Một tình huống có thể xảy ra:

1. Script ghi SENDING và AttemptCount = 1.
2. MailApp.sendEmail trả về thành công.
3. Việc ghi SENT/AlertSentAt vào sheet thất bại hoặc execution dừng.
4. Dòng vẫn ở SENDING.

Khi lần chạy sau phát hiện SENDING đã quá 45 phút, code chuyển sang **UNKNOWN**, không tự gửi lại. Người vận hành kiểm tra RunLog và hộp thư/nhật ký gửi theo khả năng sẵn có rồi mới quyết định reset.

Cách này ưu tiên tránh gửi trùng, nhưng có thể cần thao tác thủ công nếu email thực tế chưa được gửi.

### 9.3. MailApp không cung cấp bảo đảm exactly-once

Một ngoại lệ khi gọi dịch vụ email không luôn chứng minh email chưa được chấp nhận. Nếu dịch vụ đã nhận yêu cầu nhưng phản hồi bị mất, thử lại có thể gửi trùng. Vì vậy code dùng retry có giới hạn cho lỗi được nhận diện là tạm thời, nhưng vẫn cần hiểu đây là cơ chế **at-least-once có kiểm soát**, không phải exactly-once.

Nếu yêu cầu không gửi trùng là rất nghiêm ngặt:

- Dùng hệ thống gửi thông báo có hỗ trợ idempotency key hoặc API tra trạng thái theo mã yêu cầu.
- Dùng một outbox có TaskID + AlertType + DueAt làm khóa duy nhất.
- Có bước đối soát trạng thái gửi trước khi retry một yêu cầu mơ hồ.
- Chấp nhận chuyển UNKNOWN để người vận hành xác minh thay vì tự gửi lại.

Không tuyên bố email được gửi chính xác một lần chỉ vì đã dùng LockService.

### 9.4. Khóa nghiệp vụ cho cảnh báo

Một công việc có thể quá hạn nhiều lần hoặc được mở lại sau khi hoàn tất. Nếu chỉ dùng TaskID, hệ thống chỉ có thể gửi một cảnh báo trong vòng đời dòng đó nếu state đã SENT.

Nếu muốn cảnh báo lại theo từng chu kỳ, cần một AlertKey riêng, ví dụ:

**AlertKey = TaskID + loại cảnh báo + hạn áp dụng**

Khi DueAt thay đổi hoặc công việc được mở lại, quy trình phải xác định đây là cảnh báo mới hay tiếp tục cảnh báo cũ. Không tự xóa SENT khi sửa DueAt nếu chưa có quy tắc nghiệp vụ.

Trong code mẫu, AlertSentAt đã có giá trị thì script sẽ khôi phục trạng thái SENT và bỏ qua việc gửi lại. Nếu chủ nghiệp vụ cho phép một chu kỳ cảnh báo mới, người quản trị phải xác minh lịch sử, tạo AlertKey mới hoặc reset AlertSentAt theo quy trình có ghi nhận; không chỉ xóa ô để kích hoạt gửi lại.

## 10. Kiểm thử trước khi gửi thật

### 10.1. Kiểm thử chế độ DRY_RUN

Giữ DRY_RUN = true và tạo một dòng quá hạn với email thử hợp lệ. Chạy processOverdueAlerts thủ công.

Kết quả mong đợi:

- RunLog có DRY_RUN_WOULD_SEND.
- AttemptCount không tăng.
- AlertState không chuyển SENDING hoặc SENT.
- Không có email được gửi.
- Công việc DONE hoặc chưa đến hạn không tạo email mô phỏng.

Sau khi kiểm tra, xác nhận người nhận và đổi DRY_RUN = false trong môi trường được phê duyệt.

### 10.2. Ma trận kiểm thử nghiệp vụ

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **T01** | OPEN, DueAt đã qua, AlertState trống | Đủ điều kiện gửi |
| **T02** | IN_PROGRESS, DueAt đã qua | Đủ điều kiện gửi |
| **T03** | DONE, DueAt đã qua | Bỏ qua |
| **T04** | OPEN, DueAt trong tương lai | Bỏ qua |
| **T05** | RETRY, NextRetryAt trong tương lai | Bỏ qua |
| **T06** | RETRY, NextRetryAt đã đến | Đủ điều kiện thử lại |
| **T07** | SENT | Không gửi lại |
| **T08** | Email không hợp lệ | DEAD, không gửi |
| **T09** | TaskID trùng | Bỏ qua các dòng trùng và ghi log |
| **T10** | DueAt là chuỗi văn bản | INVALID_DUE_AT |
| **T11** | SENDING còn trong lease | Bỏ qua để execution trước hoàn tất |
| **T12** | SENDING đã quá lease | UNKNOWN, yêu cầu kiểm tra thủ công |
| **T13** | Lỗi tạm thời, còn lượt | RETRY và có NextRetryAt |
| **T14** | Lỗi tạm thời ở lần cuối | DEAD |
| **T15** | Daily email quota exceeded | HOLD |
| **T16** | Lỗi không phân loại | UNKNOWN |
| **T17** | AlertSentAt đã có nhưng AlertState bị xóa | Khôi phục SENT, không gửi lại |

### 10.3. Kiểm thử retry có kiểm soát

Không cố tình gửi nhiều email đến người dùng thật để tạo lỗi. Có thể tách hàm phân loại lỗi và hàm tính delay để kiểm tra giá trị:

| Attempt | Delay tính toán |
|---:|---:|
| 1 | **15 phút** |
| 2 | **30 phút** |
| 3 | **60 phút** |
| 4 | **Không lên lịch lần 5** |

Kiểm tra thêm:

- AttemptCount không vượt 4.
- NextRetryAt luôn lớn hơn thời điểm hiện tại khi RETRY.
- RETRY phải có NextRetryAt hợp lệ.
- HOLD, DEAD và UNKNOWN không tự chạy lại.
- SENDING cũ không tự được coi là chưa gửi.

### 10.4. Kiểm thử quyền và trigger

- Tài khoản tạo trigger có thể đọc/ghi Tasks và RunLog.
- Tài khoản tạo trigger có quyền gửi email.
- Trigger tồn tại đúng handler và chu kỳ.
- DRY_RUN được giữ trong giai đoạn kiểm thử.
- RunLog không cho cộng tác viên không liên quan sửa hoặc xóa.
- Người vận hành có thể xem Executions và tra RunId.
- Khi thu hồi quyền hoặc thay owner, có quy trình cài lại trigger và kiểm thử.

## 11. Giám sát, bảo trì và giới hạn dịch vụ

### 11.1. Quota và thời gian chạy

Apps Script có giới hạn về thời gian thực thi, số trigger, gửi email, dịch vụ Sheets và các tài nguyên khác. Mức giới hạn có thể thay đổi theo loại tài khoản và chính sách Google Workspace.

Để vận hành ổn định:

- Chỉ đọc vùng cần thiết, không đọc toàn workbook lớn nếu không cần.
- Ghi nhiều ô theo batch thay vì setValue lặp lại quá nhiều.
- Giới hạn số dòng được xử lý trong một lần chạy nếu bảng rất lớn.
- Không gửi email cho mọi dòng mỗi lần quét; chỉ xử lý dòng đủ điều kiện.
- Theo dõi số lần chạy, thời lượng, lỗi và quota.
- Chọn chu kỳ trigger phù hợp SLA, không chạy mỗi phút nếu không có nhu cầu.

Nếu dữ liệu tăng đến hàng chục nghìn dòng hoặc cần thông báo có SLA nghiêm ngặt, cân nhắc lưu trữ và xử lý trong hệ thống chuyên dụng thay vì quét toàn bộ Google Sheets mỗi lần.

### 11.2. Dọn log theo chính sách

RunLog có thể tăng liên tục. Cần quy định:

- Thời gian lưu log.
- Ai được đọc và ai được xóa.
- Cách xuất log định kỳ nếu cần lưu dài hạn.
- Có giữ các sự kiện DEAD/UNKNOWN lâu hơn sự kiện bỏ qua thông thường không.
- Có cần mã hóa hoặc hạn chế truy cập log theo phân loại dữ liệu không.

Không xóa log lỗi đang cần điều tra. Nếu cần archive, lưu bản theo tháng hoặc theo kỳ và ghi rõ thời điểm chuyển.

### 11.3. Theo dõi tỷ lệ lỗi

Có thể tổng hợp theo Event:

| Chỉ số vận hành | Ý nghĩa |
|---|---|
| Số ATTEMPT_STARTED | Số lần bắt đầu gửi |
| Số SENT | Số yêu cầu gửi được chấp nhận |
| Số RETRY_SCHEDULED | Số lỗi tạm thời được lên lịch lại |
| Số HOLD | Số dòng cần xử lý quota/điều kiện |
| Số DEAD | Số dòng hết lượt hoặc lỗi vĩnh viễn |
| Số UNKNOWN | Số dòng cần đối soát thủ công |
| Số INVALID_DUE_AT / INVALID_EMAIL | Chất lượng dữ liệu đầu vào |

Tỷ lệ SENT trên ATTEMPT_STARTED có thể giúp theo dõi xu hướng, nhưng không đồng nghĩa tỷ lệ email thực sự đến inbox. Bounce, spam filtering và trạng thái nhận cần công cụ gửi/giám sát phù hợp.

### 11.4. Xử lý khi trigger ngừng chạy

Nếu không có log mới:

1. Kiểm tra trang Triggers xem trigger còn tồn tại không.
2. Kiểm tra Executions có lỗi quyền, quota hoặc thời gian chạy không.
3. Kiểm tài khoản tạo trigger còn hoạt động và còn quyền spreadsheet không.
4. Kiểm sheet Tasks/RunLog còn đúng tên và header không.
5. Chạy thủ công ở DRY_RUN để xác minh logic.
6. Cài lại trigger dưới tài khoản được phê duyệt nếu cần.
7. Ghi thời gian gián đoạn và những cảnh báo có thể bị bỏ lỡ.

Không xóa và tạo lại trigger liên tục khi chưa tìm nguyên nhân. Việc đó có thể tạo nhiều trigger trùng hoặc làm khó truy vết.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gửi email trước khi ghi SENDING | Hai lần chạy có thể gửi trùng | Ghi trạng thái trung gian và flush trước side effect |
| Không ghi RunId | Khó nối sự kiện cùng lần chạy | Tạo UUID cho mỗi execution |
| Không có LockService | Hai trigger có thể xử lý cùng dòng | Dùng ScriptLock và finally release |
| Retry vô hạn | Spam email, tốn quota và log | MAX_ATTEMPTS và backoff |
| Thử lại email sai | Lỗi lặp không có khả năng tự hết | DEAD, sửa OwnerEmail rồi reset có kiểm soát |
| Retry quota theo ngày sau vài phút | Lặp lỗi quota | HOLD và chờ người vận hành |
| Coi mọi exception là transient | Lặp lỗi quyền hoặc schema | Phân loại TRANSIENT/PERMANENT/HOLD/UNKNOWN |
| SENDING bị treo | Không biết email đã gửi chưa | Lease timeout rồi UNKNOWN để đối soát |
| Ghi SENT thất bại sau khi gửi | Lần chạy sau có nguy cơ gửi trùng | Giữ trạng thái mơ hồ, không tự retry |
| Log lỗi ghi đè lỗi gốc | Mất nguyên nhân ban đầu | Bắt lỗi log riêng và ghi console |
| DueAt là chuỗi | So sánh ngày sai | Chuẩn hóa Date/DateTime |
| Múi giờ không thống nhất | Cảnh báo sớm hoặc muộn | Đồng bộ spreadsheet/project timezone |
| Trigger do tài khoản không còn hoạt động tạo | Tự động hóa ngừng chạy | Chọn owner ổn định và kiểm quyền định kỳ |
| Trigger cài nhiều lần | Gửi nhiều cảnh báo | Kiểm handler hiện có trước khi tạo |
| AttemptCount nhập dạng text hoặc âm | Lịch retry không đáng tin | Kiểm kiểu và chuyển UNKNOWN khi dữ liệu sai |
| TaskID trùng | Trạng thái cảnh báo không xác định | Kiểm khóa duy nhất trước khi xử lý |
| Log chứa email/body/credential | Tăng rủi ro lộ dữ liệu | Tối thiểu hóa và che thông tin nhạy cảm |
| Coi MailApp thành công là email đến inbox | Báo cáo sai tình trạng giao nhận | Diễn đạt là yêu cầu gửi được chấp nhận; theo dõi bounce riêng nếu cần |

## 13. Bài tập thực hành

Dùng sheet Tasks với các cột A:J và trạng thái trong mục 2. Không gửi email thật khi chưa hoàn thành DRY_RUN và xác nhận người nhận.

**Câu 1.** Mô tả điều kiện để một Task được coi là quá hạn và đủ điều kiện gửi cảnh báo. Vì sao Task DONE không được gửi?

**Câu 2.** Giải thích vai trò của Tasks, RunLog và Execution log. Mỗi nơi lưu loại thông tin nào?

**Câu 3.** Một Task có AlertState = RETRY, AttemptCount = 2 và NextRetryAt ở tương lai. Lần trigger hiện tại phải làm gì? Vì sao?

**Câu 4.** Tính các khoảng chờ với BaseDelay = 15 phút, MaxDelay = 60 phút và tối đa 4 lần thử. Sau lần thử thứ tư thất bại, trạng thái là gì?

**Câu 5.** Vì sao cần ghi SENDING và flush trước khi gọi MailApp.sendEmail? LockService giải quyết rủi ro nào?

**Câu 6.** Email được gửi thành công nhưng ghi SENT thất bại. Vì sao không nên tự động gửi lại ngay? Trạng thái UNKNOWN có ý nghĩa gì?

**Câu 7.** Phân loại các lỗi sau: email sai định dạng, service unavailable, daily email quota exceeded, lỗi không rõ nguyên nhân. Chọn DEAD, RETRY, HOLD hoặc UNKNOWN.

**Câu 8.** Một Task có DueAt dạng văn bản và một Task khác có TaskID trùng. Script nên xử lý thế nào?

**Câu 9.** Nếu trigger chạy mỗi 15 phút nhưng NextRetryAt là 09:17, lần thử tiếp theo diễn ra chính xác lúc nào? Vì sao?

**Câu 10.** Người tạo trigger bị thu hồi quyền spreadsheet. Nêu các kiểm tra và cách khôi phục.

**Câu 11.** Vì sao MailApp.sendEmail trả về thành công không chứng minh email đã đến inbox? Hệ thống cần ghi trạng thái theo cách diễn đạt nào?

**Câu 12.** Đề xuất checklist trước khi đổi DRY_RUN sang false và cài trigger vận hành thật.

### Gợi ý tự đối chiếu

1. Status OPEN/IN_PROGRESS, DueAt hợp lệ và nhỏ hơn hiện tại; TaskID duy nhất; AlertState chưa ở trạng thái kết thúc; nếu RETRY thì NextRetryAt đã đến. DONE đã hoàn thành nên không cần cảnh báo quá hạn.
2. Tasks lưu trạng thái hiện tại; RunLog lưu lịch sử sự kiện theo TaskID/RunId; Execution log lưu lỗi và thông tin kỹ thuật của lần chạy.
3. Bỏ qua cho đến khi NextRetryAt đến. Không tiêu thụ lượt thử sớm hơn lịch.
4. **15, 30, 60 phút**; lần thứ tư thất bại chuyển **DEAD**, không lên lịch lần thứ năm.
5. SENDING giảm nguy cơ lần chạy khác cùng gửi; flush giúp lưu trạng thái trước side effect. LockService ngăn execution đồng thời trong cùng project.
6. Có khả năng email đã được chấp nhận nhưng trạng thái không lưu. UNKNOWN yêu cầu đối soát trước khi gửi lại để tránh trùng.
7. Email sai: DEAD; service unavailable: RETRY nếu còn lượt; daily quota: HOLD; lỗi không rõ: UNKNOWN.
8. DueAt văn bản: INVALID_DUE_AT và sửa nguồn. TaskID trùng: ghi DUPLICATE_TASK_ID và không gửi các dòng trùng cho đến khi khóa được xử lý.
9. Ở lần trigger kế tiếp sau 09:17, ví dụ khoảng 09:30 nếu lịch chạy đúng nhịp. Time trigger không phải bộ hẹn giờ chính xác từng phút.
10. Kiểm trigger, Executions, quyền tài khoản tạo, quyền đọc/ghi sheet và quyền gửi email; cấp lại quyền/cài trigger bằng owner được phê duyệt và chạy DRY_RUN.
11. MailApp trả về thành công chỉ cho biết yêu cầu gửi đã được chấp nhận. Ghi SENT với nghĩa “send request accepted”, không khẳng định delivered/read.
12. Kiểm header và khóa, timezone, DueAt, email, quota, quyền, DRY_RUN, LockService, max attempts, retry schedule, log, trigger owner và người nhận thử; phê duyệt trước khi gửi thật.

### Checklist nghiệm thu Apps Script cảnh báo và retry

- [ ] Tasks có đủ header A:J, TaskID không rỗng và duy nhất.
- [ ] DueAt là Date/DateTime thực; múi giờ spreadsheet và script đã được kiểm.
- [ ] Status chỉ dùng OPEN, IN_PROGRESS hoặc DONE.
- [ ] AlertState chỉ dùng các trạng thái đã định nghĩa.
- [ ] RunLog có Timestamp, RunId, TaskID, Event, Attempt, NextRetryAt và Detail.
- [ ] Execution log ghi lỗi kỹ thuật; RunLog ghi sự kiện nghiệp vụ.
- [ ] LockService được dùng và khóa được giải phóng trong finally.
- [ ] SENDING được lưu trước khi gửi; SENT chỉ ghi sau khi MailApp trả về thành công.
- [ ] RETRY có NextRetryAt hợp lệ; backoff là 15/30/60 phút.
- [ ] Tổng số lần thử không vượt **4**.
- [ ] Lỗi dữ liệu, lỗi quota và lỗi không phân loại không bị retry vô hạn.
- [ ] SENDING quá lease chuyển UNKNOWN để kiểm tra, không tự gửi lại.
- [ ] Đã hiểu giới hạn exactly-once và nguy cơ email trùng khi phản hồi dịch vụ mơ hồ.
- [ ] DRY_RUN được kiểm trước khi bật gửi thật.
- [ ] Trigger được tạo một lần bởi tài khoản vận hành ổn định.
- [ ] Executions và Triggers được kiểm sau lần chạy thử.
- [ ] Log không chứa email body, token hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có quy trình xử lý HOLD, DEAD, UNKNOWN và reset thủ công có ghi nhận.
- [ ] Có người chịu trách nhiệm giám sát quota, lỗi, log retention và trigger health.

**Ghi nhớ:** Một quy trình cảnh báo đáng tin cần **phát hiện đúng hạn → ghi SENDING → gửi → ghi kết quả → log sự kiện**. Khi lỗi, chỉ retry lỗi tạm thời, tăng thời gian chờ theo cấp số nhân và dừng sau số lượt đã định. Với trạng thái không rõ hoặc nguy cơ gửi trùng, chuyển UNKNOWN để đối soát. Apps Script giúp tự động hóa công việc; log, quyền, quota và người vận hành mới giúp quy trình có thể kiểm soát.
