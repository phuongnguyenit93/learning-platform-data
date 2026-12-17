# Tạm dừng trigger, khôi phục dữ liệu và xác nhận lịch chạy sau khi nạp bù

> **Chương:** Apps Script nâng cao cho Sheets  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Google Sheets, Excel, Power BI, Tableau hoặc Looker.

Một trigger theo giờ đang tự động đồng bộ dữ liệu vào Google Sheets. Nhóm BI phát hiện nguồn tháng trước còn thiếu một số giao dịch và cần nạp bù. Nếu chạy nạp bù trong lúc trigger định kỳ vẫn ghi vào cùng bảng, hai tiến trình có thể đọc cùng một trạng thái, ghi đè hoặc thêm trùng bản ghi. Nếu nạp bù xong nhưng trigger vẫn bị xóa, bị trùng hoặc dùng sai múi giờ, báo cáo có thể ngừng cập nhật hoặc chạy hai lần.

Quy trình an toàn cần kiểm soát cả **trạng thái tự động hóa, dữ liệu trước/sau, khóa đồng thời, bản sao lưu và lịch trigger**. Bài này xây dựng một luồng có thể kiểm thử: đặt cờ tạm dừng, chờ tiến trình đang chạy kết thúc, sao lưu bảng dữ liệu, nạp bù theo khóa để có thể chạy lại, đối soát, khôi phục nếu thất bại, xác minh trigger và chỉ mở lại lịch khi đủ điều kiện.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trigger đơn giản, installable trigger và hàm được gọi thủ công.
2. Tạm dừng một quy trình định kỳ bằng **cờ điều khiển** mà không phải xóa trigger.
3. Dùng **LockService** để tránh trigger và tác vụ nạp bù cùng ghi vào một vùng dữ liệu.
4. Tạo snapshot trước khi thay đổi, nạp bù theo khóa và kiểm tra tính idempotent.
5. Khôi phục bảng dữ liệu từ bản sao lưu và ghi log sự cố.
6. Xác nhận trigger thuộc đúng tài khoản, đúng handler, đúng lịch dự kiến và đúng múi giờ trước khi resume.
7. Kiểm tra lần chạy đầu tiên sau khi mở lại và phân biệt **trigger đã tồn tại** với **trigger đã chạy thành công**.

## 2. Tình huống vận hành và phạm vi dữ liệu

Một bảng tính BI có:

- Sheet **Orders**: dữ liệu đơn hàng đã nhập.
- Sheet **Backfill_Staging**: dữ liệu cần nạp bù, có mã snapshot nguồn.
- Sheet **Ops_Log**: nhật ký thao tác.
- Các trigger thời gian gọi hàm \`scheduledSync\` để đồng bộ định kỳ.

Trigger chạy mỗi giờ. Đầu tháng 04/2026, nhóm phát hiện một đợt đồng bộ trước đó bỏ sót ba dòng trong snapshot đã xác nhận. Người vận hành cần nạp lại ba dòng mà không làm mất dữ liệu hiện tại, không thêm trùng khi chạy lại và không để trigger định kỳ ghi xen kẽ.

**Phạm vi bài học:** sheet Orders là bảng dữ liệu thô, bốn cột cố định, không chứa công thức tính toán, PivotTable hoặc dữ liệu thủ công ngoài bảng. Bản sao lưu minh họa giữ **giá trị của bảng dữ liệu**. Nếu workbook thật có công thức, định dạng, xác thực, bộ lọc, Named range, Pivot cache hoặc cấu trúc nhiều sheet, phải thiết kế backup/restore cho đầy đủ các thành phần đó; không dùng đoạn mã chỉ sao chép values để tuyên bố đã khôi phục cả workbook.

## 3. Dữ liệu mẫu trước khi nạp bù

Sheet **Orders** có header ở hàng 1 và bốn trường:

| Cột | Tên | Kiểu |
|---|---|---|
| A | \`order_id\` | Mã đơn duy nhất, text |
| B | \`event_date\` | Ngày Excel/Sheets thực |
| C | \`status\` | \`COMPLETED\`, \`PENDING\`, \`CANCELLED\` |
| D | \`amount_vnd\` | Số nguyên VND, không phải text |

Các dòng hiện có:

| order_id | event_date | status | amount_vnd |
|---|---|---|---:|
| O-101 | 2026-04-01 | COMPLETED | 500.000 |
| O-102 | 2026-04-02 | COMPLETED | 300.000 |
| O-103 | 2026-04-03 | PENDING | 200.000 |
| O-104 | 2026-04-04 | CANCELLED | 0 |

**Baseline trước nạp bù:** 4 dòng, 2 đơn COMPLETED, 1 PENDING, 1 CANCELLED; tổng tiền COMPLETED **800.000 VND**.

Sheet **Backfill_Staging** có header:

| order_id | event_date | status | amount_vnd | source_snapshot_id |
|---|---|---|---:|---|
| O-105 | 2026-04-05 | COMPLETED | 400.000 | SRC-2026-04-08-0900 |
| O-106 | 2026-04-06 | COMPLETED | **0** | SRC-2026-04-08-0900 |
| O-107 | 2026-04-07 | PENDING | 150.000 | SRC-2026-04-08-0900 |

Sau khi nạp đúng, Orders có **7 dòng**, gồm 4 COMPLETED, 2 PENDING, 1 CANCELLED; tổng COMPLETED **1.200.000 VND**. O-106 là đơn hoàn tất bằng 0, vẫn phải được đếm là một đơn. Tổng tiền mọi trạng thái là **1.550.000 VND**, không được gắn nhãn là tổng COMPLETED.

## 4. Hiểu trigger và giới hạn của thao tác tạm dừng

Apps Script có hai nhóm trigger thường gặp:

- **Simple trigger** như \`onOpen(e)\`, \`onEdit(e)\`: chạy theo tên hàm và sự kiện, có giới hạn về quyền/khả năng gọi dịch vụ.
- **Installable trigger**: được tạo trong trình chỉnh sửa Apps Script hoặc bằng \`ScriptApp.newTrigger(...)\`; có thể dùng các dịch vụ cần cấp quyền, gồm time-driven trigger.

Installable trigger luôn chạy bằng **tài khoản đã tạo trigger**. Một người dùng khác không nhìn thấy các trigger do tài khoản khác tạo qua \`ScriptApp.getProjectTriggers()\`, dù trigger của người kia vẫn có thể kích hoạt trong cùng dự án. Vì vậy, một quy trình sản xuất nên có **một tài khoản sở hữu trigger được chỉ định**, thay vì nhiều editor tự tạo trigger cho cùng handler.

### 4.1. Apps Script không có lệnh pause trigger tổng quát

Script Service cung cấp thao tác tạo và xóa trigger; không có phương thức chung kiểu \`pauseTrigger()\` để giữ trigger nhưng tạm ngừng thực thi. Có hai cách quản trị:

1. **Cờ tạm dừng ở đầu handler:** trigger vẫn tồn tại, nhưng hàm kiểm tra cờ và thoát trước khi ghi dữ liệu.
2. **Xóa rồi tạo lại trigger:** chỉ dùng khi chủ động thay lịch/handler hoặc quy trình yêu cầu teardown; phải lưu cấu hình, trigger ID, owner và lịch trước khi xóa.

Với một đợt backfill ngắn, cờ tạm dừng thường dễ kiểm soát và giữ được trigger hiện hữu. **Không xóa trigger chỉ để tạm dừng**, vì thao tác đó làm mất đối tượng lịch cũ; khi tạo lại có thể vô tình đổi giờ, múi giờ, tài khoản sở hữu hoặc tạo trigger trùng.

### 4.2. Mọi đường ghi dữ liệu phải tuân theo cùng cờ và khóa

Cờ tạm dừng chỉ có tác dụng nếu **tất cả handler có thể ghi vào Orders** đều kiểm tra cờ trước khi chạy. Nếu còn một trigger khác, một script project khác, macro ngoài hoặc người dùng sửa tay không theo quy trình, cờ của project này không tự khóa được các tiến trình đó.

Trước khi nạp bù, lập danh sách:

- Trigger thời gian đang gọi hàm đồng bộ.
- Trigger onEdit/onFormSubmit hoặc handler khác có thể ghi cùng bảng.
- Hàm chạy thủ công, web app hoặc script khác cùng cập nhật Orders.
- Người dùng có quyền chỉnh sửa trực tiếp dữ liệu.

Tạm dừng hoặc điều phối các đường ghi liên quan. LockService chỉ khóa các đoạn code cùng sử dụng **cùng phạm vi lock trong cùng script project**; nó không khóa một file trước mọi thao tác thủ công hoặc script project độc lập.

## 5. Cờ tạm dừng bằng Script Properties

Script Properties là kho key–value dùng chung cho các người dùng của cùng một script project. Có thể lưu trạng thái tự động hóa:

| Key | Ví dụ | Ý nghĩa |
|---|---|---|
| \`AUTOMATION_PAUSED\` | \`true\` / \`false\` | Handler có được phép chạy không |
| \`PAUSE_REASON\` | \`BACKFILL\` | Lý do tạm dừng |
| \`SCHEDULE_TRIGGER_ID\` | ID trigger | Định danh trigger được quản lý |
| \`SCHEDULE_SPEC\` | \`EVERY_HOUR\` | Lịch dự kiến trong manifest |
| \`SCHEDULE_TIME_ZONE\` | \`Asia/Ho_Chi_Minh\` | Múi giờ dự án lúc tạo lịch |
| \`SCHEDULE_UI_CONFIRMED_AT\` | ISO timestamp | Mốc operator xác nhận trên giao diện Triggers |

Đọc cờ:

~~~javascript
function isAutomationPaused_() {
  const value = PropertiesService
    .getScriptProperties()
    .getProperty('AUTOMATION_PAUSED');
  return value === 'true';
}
~~~

Nếu chưa có property, ví dụ này xem automation là đang mở. Trong môi trường sản xuất, nên **khởi tạo property rõ ràng** và kiểm tra trạng thái trước khi cài trigger lần đầu.

Không dùng User Properties cho cờ chung: giá trị đó chỉ thuộc người dùng hiện tại; trigger do một tài khoản khác tạo có thể không đọc cùng trạng thái. Script Properties phù hợp hơn khi mọi handler trong một project cần nhìn thấy một cờ chung.

## 6. LockService: chờ lần chạy đang hoạt động kết thúc

Giả sử trigger và backfill cùng sửa sheet Orders. Nếu không có khóa, hai lần chạy có thể:

1. Cùng đọc 4 dòng cũ.
2. Mỗi lần tạo một bản kết quả dựa trên 4 dòng.
3. Một lần ghi đè kết quả của lần kia hoặc cùng append một mã.

Dùng **ScriptLock** để tuần tự hóa các đoạn ghi:

~~~javascript
function protectedWriteExample_() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    // Đọc, kiểm tra và ghi dữ liệu trong vùng được khóa.
    SpreadsheetApp.flush();
  } finally {
    lock.releaseLock();
  }
}
~~~

\`waitLock(30000)\` chờ tối đa 30 giây; nếu không lấy được khóa, Apps Script ném lỗi. Khi lỗi xảy ra, không được tiếp tục nạp bù ngoài vùng khóa. Nếu đang tạm dừng, giữ cờ \`AUTOMATION_PAUSED=true\` và điều tra tiến trình còn chạy.

### 6.1. Trình tự pause đúng

1. Ghi \`AUTOMATION_PAUSED=true\` trước.
2. Chờ lấy ScriptLock.
3. Khi lấy được khóa, tiến trình đang dùng cùng khóa đã kết thúc; ghi log trạng thái PAUSED.
4. Nhả khóa sau khi flush các thay đổi còn chờ.
5. Chạy backfill bằng một hàm cũng yêu cầu cờ pause và lấy chính ScriptLock.

Trigger mới khởi động sau khi cờ đã đặt sẽ lấy khóa rồi thấy PAUSED và thoát. Nếu một trigger đã chạy trước thời điểm đặt cờ, hàm pause sẽ chờ khóa cho tới khi đoạn ghi hiện tại kết thúc.

**Nếu việc chờ khóa timeout:** cờ vẫn ở trạng thái true; không tự xóa cờ để “thử lại cho nhanh”. Kiểm tra Executions và log, xác định tiến trình còn chạy hoặc deadlock, rồi mới tiếp tục.

## 7. Tạo trigger định kỳ có quản lý

Ví dụ cài một trigger mỗi giờ cho hàm \`scheduledSync\`:

~~~javascript
function installHourlyTrigger() {
  const props = PropertiesService.getScriptProperties();
  const existing = ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'scheduledSync');

  if (existing.length !== 0) {
    throw new Error(
      'Đã có trigger scheduledSync của tài khoản hiện tại; kiểm tra trước khi cài.'
    );
  }

  const trigger = ScriptApp.newTrigger('scheduledSync')
    .timeBased()
    .everyHours(1)
    .create();

  try {
    props.setProperty('SCHEDULE_TRIGGER_ID', trigger.getUniqueId());
    props.setProperty('SCHEDULE_SPEC', 'EVERY_HOUR');
    props.setProperty('SCHEDULE_TIME_ZONE', Session.getScriptTimeZone());
    props.setProperty('SCHEDULE_UI_CONFIRMED_AT', '');
    props.setProperty('SCHEDULE_UI_CONFIRMED_TRIGGER_ID', '');
  } catch (error) {
    ScriptApp.deleteTrigger(trigger);
    throw error;
  }
}
~~~

Chỉ chạy hàm cài đặt **một lần** dưới tài khoản sở hữu trigger. Hàm cố ý dừng nếu đã nhìn thấy trigger cùng handler, để người vận hành kiểm tra thay vì tạo thêm trigger trùng. Lưu ý \`getProjectTriggers()\` chỉ trả về trigger của **project hiện tại và tài khoản hiện tại**; cần chính sách một owner để tránh trigger do người khác tạo mà tài khoản này không nhìn thấy.

### 7.1. Handler phải kiểm tra cờ trước khi ghi

~~~javascript
function scheduledSync(e) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) {
    console.log('SKIPPED_LOCK: một tiến trình khác đang giữ khóa.');
    return;
  }

  try {
    if (isAutomationPaused_()) {
      console.log('SKIPPED_PAUSED: đang bảo trì/backfill.');
      return;
    }

    runScheduledSync_();
  } catch (error) {
    writeOpsLog_(
      Utilities.getUuid(),
      'SCHEDULED_SYNC',
      'FAILED',
      String(error),
      '',
      ''
    );
    throw error;
  } finally {
    SpreadsheetApp.flush();
    lock.releaseLock();
  }
}

function runScheduledSync_() {
  // Đặt logic đồng bộ định kỳ hiện có vào đây.
  // Mọi thao tác ghi vào Orders phải nằm trong cùng cơ chế lock.
}
~~~

\`tryLock(5000)\` giúp trigger không chờ vô hạn nếu một tác vụ khác đang giữ khóa. Ví dụ này ghi log SKIPPED_LOCK vào execution log; nếu nghiệp vụ yêu cầu không được bỏ lỡ một lần chạy, hãy tạo cơ chế hàng đợi/retry riêng. Không coi việc bỏ qua vì bận là một lần đồng bộ thành công.

Với các handler khác như installable onEdit/onFormSubmit, thêm cùng kiểm tra \`isAutomationPaused_()\` và cùng ScriptLock nếu chúng ghi vào cùng vùng. Simple trigger cũng phải được cập nhật nếu đang ghi dữ liệu.

## 8. Tạm dừng tự động hóa trước backfill

~~~javascript
function pauseAutomationForBackfill() {
  const props = PropertiesService.getScriptProperties();
  props.setProperty('AUTOMATION_PAUSED', 'true');
  props.setProperty('PAUSE_REASON', 'BACKFILL');

  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    writeOpsLog_(
      Utilities.getUuid(),
      'PAUSE',
      'PAUSED',
      'Đã đặt cờ; lấy được khóa sau khi tiến trình đang chạy kết thúc.',
      '',
      ''
    );
  } finally {
    SpreadsheetApp.flush();
    lock.releaseLock();
  }
}
~~~

Sau khi chạy hàm:

- Script Properties phải có \`AUTOMATION_PAUSED=true\`.
- Log phải có sự kiện PAUSE/PAUSED.
- Không còn tiến trình ghi dữ liệu nào đang giữ cùng ScriptLock.
- Trigger định kỳ vẫn được cài, nhưng handler sẽ thoát khi đến lượt.

Nếu \`waitLock\` timeout, hàm ném lỗi và không hoàn tất. **Không chuyển sang nạp bù** cho đến khi đã xử lý nguyên nhân timeout.

## 9. Sao lưu dữ liệu trước khi thay đổi

Trong ví dụ, backup là một sheet mới trong cùng spreadsheet, lưu **giá trị của bảng Orders** trước nạp bù. Hàm \`createOrdersBackup_\` ở mục 11 tạo tên backup có timestamp và run ID, sau đó chép bốn cột dữ liệu sang sheet mới. Dùng một định danh khác nhau cho mỗi lần chạy để không ghi đè bản sao cũ.

Không xóa backup sau khi nạp bù thành công; giữ theo chính sách lưu trữ và quyền của tổ chức.

**Giới hạn:** sheet backup trong cùng spreadsheet không bảo vệ được trước mọi tình huống như xóa nhầm cả file, mất quyền sở hữu hoặc hỏng workbook. Báo cáo quan trọng nên có bản backup độc lập ở vị trí được kiểm soát, có retention và thử khôi phục định kỳ. Nếu bảng gốc chứa công thức, định dạng, validation, filter hoặc cấu trúc khác, cần backup đầy đủ các thành phần đó; đoạn mã này chỉ phục vụ bảng dữ liệu thô bốn cột.

## 10. Quy tắc nạp bù idempotent

Một lần nạp bù có thể bị chạy lại sau timeout, người vận hành nhấn chạy lần hai hoặc trigger bị retry. Nếu cứ append tất cả dòng staging, cùng một đơn sẽ bị cộng nhiều lần.

Quy tắc của bài:

- \`order_id\` là khóa duy nhất.
- Nếu mã chưa tồn tại, thêm bản ghi.
- Nếu mã đã tồn tại và **toàn bộ bốn trường giống hệt**, bỏ qua như một lần chạy lại an toàn.
- Nếu mã đã tồn tại nhưng ngày, trạng thái hoặc số tiền khác, dừng và yêu cầu xử lý xung đột theo nghiệp vụ.
- Nếu staging có hai dòng trùng mã, dừng ngay.

Không tự cập nhật một dòng cũ chỉ vì ID giống nhau. Điều chỉnh giao dịch cần một quy trình sửa đổi riêng có người duyệt và log; backfill dạng append không được biến thành công cụ ghi đè dữ liệu.

## 11. Mã Apps Script cho backfill, kiểm tra và tự khôi phục

Đoạn mã sau dùng các sheet \`Orders\`, \`Backfill_Staging\`, \`Ops_Log\`. Nó minh họa một luồng hoàn chỉnh cho **bảng dữ liệu thô bốn cột** của bài.

~~~javascript
const OPS = {
  ORDERS: 'Orders',
  STAGING: 'Backfill_Staging',
  LOG: 'Ops_Log',
  ORDER_HEADERS: ['order_id', 'event_date', 'status', 'amount_vnd'],
  STAGING_HEADERS: [
    'order_id',
    'event_date',
    'status',
    'amount_vnd',
    'source_snapshot_id'
  ],
  ALLOWED_STATUS: ['COMPLETED', 'PENDING', 'CANCELLED']
};

function getBook_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  if (!ss) throw new Error('Không tìm thấy spreadsheet đang gắn script.');
  return ss;
}

function writeOpsLog_(runId, action, status, detail, snapshotId, backupName) {
  const ss = getBook_();
  let sheet = ss.getSheetByName(OPS.LOG);
  if (!sheet) {
    sheet = ss.insertSheet(OPS.LOG);
    sheet.appendRow([
      'logged_at',
      'run_id',
      'action',
      'status',
      'detail',
      'source_snapshot_id',
      'backup_sheet'
    ]);
  }
  sheet.appendRow([
    new Date(),
    runId,
    action,
    status,
    detail,
    snapshotId || '',
    backupName || ''
  ]);
}

function validateOrder_(row, label) {
  if (!row[0]) throw new Error(label + ': thiếu order_id.');
  if (!(row[1] instanceof Date) || isNaN(row[1].getTime())) {
    throw new Error(label + ': event_date phải là ngày thực.');
  }
  if (OPS.ALLOWED_STATUS.indexOf(row[2]) === -1) {
    throw new Error(label + ': status không hợp lệ: ' + row[2]);
  }
  if (typeof row[3] !== 'number' ||
      !Number.isFinite(row[3]) ||
      !Number.isInteger(row[3]) ||
      row[3] < 0) {
    throw new Error(label + ': amount_vnd phải là số nguyên không âm.');
  }
}

function sameOrder_(a, b) {
  return String(a[0]) === String(b[0]) &&
    a[1] instanceof Date &&
    b[1] instanceof Date &&
    a[1].getTime() === b[1].getTime() &&
    a[2] === b[2] &&
    a[3] === b[3];
}

function summarizeOrders_(values) {
  const expectedHeader = OPS.ORDER_HEADERS;
  if (JSON.stringify(values[0].slice(0, 4)) !==
      JSON.stringify(expectedHeader)) {
    throw new Error('Header Orders không đúng schema.');
  }

  const seen = new Set();
  const summary = {
    rowCount: 0,
    completedCount: 0,
    pendingCount: 0,
    cancelledCount: 0,
    completedAmount: 0
  };

  values.slice(1).forEach((row, index) => {
    if (row.slice(0, 4).every(v => v === '' || v === null)) return;
    validateOrder_(row, 'Orders row ' + (index + 2));
    const id = String(row[0]);
    if (seen.has(id)) throw new Error('order_id trùng trong Orders: ' + id);
    seen.add(id);
    summary.rowCount++;

    if (row[2] === 'COMPLETED') {
      summary.completedCount++;
      summary.completedAmount += row[3];
    } else if (row[2] === 'PENDING') {
      summary.pendingCount++;
    } else if (row[2] === 'CANCELLED') {
      summary.cancelledCount++;
    }
  });
  return summary;
}

function assertBackfillResult_(summary) {
  const ok = summary.rowCount === 7 &&
    summary.completedCount === 4 &&
    summary.pendingCount === 2 &&
    summary.cancelledCount === 1 &&
    summary.completedAmount === 1200000;
  if (!ok) {
    throw new Error(
      'Đối soát thất bại: ' + JSON.stringify(summary)
    );
  }
}

function restoreRawOrders_(target, backup) {
  const values = backup.getDataRange().getValues();
  if (!values.length) throw new Error('Backup rỗng.');

  const rowsToClear = Math.max(target.getLastRow(), values.length);
  target.getRange(1, 1, rowsToClear, 4).clearContent();
  target.getRange(1, 1, values.length, 4).setValues(
    values.map(row => row.slice(0, 4))
  );
  SpreadsheetApp.flush();
}

function runBackfill() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);

  const runId = Utilities.getUuid();
  let ss = null;
  let baseline = null;
  let backupName = '';
  let snapshotId = '';

  try {
    ss = getBook_();
    const props = PropertiesService.getScriptProperties();
    if (props.getProperty('AUTOMATION_PAUSED') !== 'true') {
      throw new Error('Phải pause automation trước khi nạp bù.');
    }

    const target = ss.getSheetByName(OPS.ORDERS);
    const staging = ss.getSheetByName(OPS.STAGING);
    if (!target || !staging) {
      throw new Error('Thiếu sheet Orders hoặc Backfill_Staging.');
    }

    const current = target.getDataRange().getValues();
    const staged = staging.getDataRange().getValues();
    if (JSON.stringify(staged[0]) !==
        JSON.stringify(OPS.STAGING_HEADERS)) {
      throw new Error('Header Backfill_Staging không đúng schema.');
    }

    baseline = summarizeOrders_(current);
    const existing = new Map();
    current.slice(1).forEach(row => {
      if (row[0]) existing.set(String(row[0]), row.slice(0, 4));
    });

    const stagedRows = staged.slice(1).filter(row =>
      !row.every(v => v === '' || v === null)
    );
    if (!stagedRows.length) throw new Error('Không có dòng nạp bù.');

    const seenStage = new Set();
    const snapshots = new Set();
    const additions = [];

    stagedRows.forEach((row, index) => {
      validateOrder_(row, 'Backfill_Staging row ' + (index + 2));
      const id = String(row[0]);
      const sourceSnapshot = String(row[4] || '');
      if (!sourceSnapshot) throw new Error('Thiếu source_snapshot_id.');
      if (seenStage.has(id)) {
        throw new Error('order_id trùng trong staging: ' + id);
      }
      seenStage.add(id);
      snapshots.add(sourceSnapshot);

      const incoming = row.slice(0, 4);
      if (existing.has(id)) {
        if (!sameOrder_(existing.get(id), incoming)) {
          throw new Error('Xung đột dữ liệu cho order_id: ' + id);
        }
        // Dòng đã có và giống hệt: bỏ qua để lần chạy lại không nhân đôi.
      } else {
        additions.push(incoming);
      }
    });

    if (snapshots.size !== 1) {
      throw new Error('Staging chứa nhiều source_snapshot_id.');
    }
    snapshotId = Array.from(snapshots)[0];

    if (additions.length > 0) {
      backupName = createOrdersBackup_(ss, current, runId);
      const merged = current.concat(additions);
      const rowsToClear = Math.max(target.getLastRow(), merged.length);
      target.getRange(1, 1, rowsToClear, 4).clearContent();
      target.getRange(1, 1, merged.length, 4).setValues(merged);
      SpreadsheetApp.flush();
    }

    const actual = summarizeOrders_(target.getDataRange().getValues());
    assertBackfillResult_(actual);
    writeOpsLog_(
      runId,
      'BACKFILL',
      additions.length ? 'PASS' : 'NO_OP',
      JSON.stringify({
        before: baseline,
        added: additions.length,
        after: actual
      }),
      snapshotId,
      backupName
    );
    return actual;
  } catch (error) {
    let restoreError = '';
    let restoredOk = false;
    if (backupName) {
      try {
        const target = ss.getSheetByName(OPS.ORDERS);
        const backup = ss.getSheetByName(backupName);
        restoreRawOrders_(target, backup);
        const restored = summarizeOrders_(target.getDataRange().getValues());
        if (JSON.stringify(restored) !== JSON.stringify(baseline)) {
          throw new Error('Dữ liệu sau restore không khớp baseline trước backfill.');
        }
        restoredOk = true;
      } catch (rollbackFailure) {
        restoreError = String(rollbackFailure);
      }
    }

    if (ss) {
      writeOpsLog_(
        runId,
        'BACKFILL',
        restoreError ? 'FAILED_RESTORE' : (restoredOk ? 'ROLLED_BACK' : 'FAILED'),
        String(error) + (restoreError ? ' | RESTORE: ' + restoreError : ''),
        snapshotId,
        backupName
      );
    }
    if (restoreError) {
      throw new Error(
        'Backfill thất bại và khôi phục tự động cũng thất bại: ' + restoreError
      );
    }
    throw error;
  } finally {
    SpreadsheetApp.flush();
    lock.releaseLock();
  }
}

function createOrdersBackup_(ss, sourceValues, runId) {
  const stamp = Utilities.formatDate(
    new Date(),
    Session.getScriptTimeZone(),
    'yyyyMMdd_HHmmss'
  );
  const name = 'Backup_' + stamp + '_' + runId.substring(0, 6);
  if (ss.getSheetByName(name)) {
    throw new Error('Tên backup đã tồn tại: ' + name);
  }
  const backup = ss.insertSheet(name);
  backup.getRange(1, 1, sourceValues.length, 4).setValues(
    sourceValues.map(row => row.slice(0, 4))
  );
  SpreadsheetApp.flush();
  return name;
}
~~~

**Điểm cần hiểu trong mã:**

- Hàm chỉ chạy khi cờ pause đang bật và lấy cùng ScriptLock với handler định kỳ.
- Mã kiểm tra header, kiểu ngày, status, số tiền, snapshot nguồn và khóa trùng trước khi ghi.
- Nếu mã đã tồn tại và dữ liệu giống hệt, hàm bỏ qua; nếu khác, hàm dừng vì xung đột.
- Backup được tạo trước lần ghi đầu tiên.
- Sau khi ghi, hàm kiểm tra tổng và số đơn; nếu lỗi sau khi đã tạo backup, nó cố khôi phục bảng Orders.
- Nếu khôi phục tự động cũng thất bại, log có trạng thái \`FAILED_RESTORE\`; phải giữ automation ở trạng thái pause và xử lý thủ công theo runbook.

Mã mẫu cố ý kiểm tra đáp án cụ thể của bộ dữ liệu học tập. Trong môi trường thật, chuyển các con số kỳ vọng vào một control record/manifest đã duyệt, thay vì hard-code 7 dòng và 1.200.000 VND.

## 12. Quy trình khôi phục dữ liệu từ backup

Khi backfill ghi sai, người vận hành cần biết rõ **đang phục hồi vùng nào** và **điểm phục hồi có đúng baseline không**. Không chọn sheet backup chỉ vì tên có timestamp mới nhất.

### 12.1. Khôi phục bảng Orders về baseline

Hàm mẫu dưới đây chỉ khôi phục bảng dữ liệu thô bốn cột từ một backup đã xác định:

~~~javascript
function restoreOrdersFromBackup(backupSheetName) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    if (PropertiesService.getScriptProperties()
        .getProperty('AUTOMATION_PAUSED') !== 'true') {
      throw new Error('Phải giữ automation ở trạng thái pause khi restore.');
    }

    if (!/^Backup_/.test(backupSheetName)) {
      throw new Error('Tên backup không hợp lệ.');
    }

    const ss = getBook_();
    const target = ss.getSheetByName(OPS.ORDERS);
    const backup = ss.getSheetByName(backupSheetName);
    if (!target || !backup) throw new Error('Không tìm thấy target/backup.');

    const backupValues = backup.getDataRange().getValues();
    const baseline = summarizeOrders_(backupValues);
    const expectedBaseline =
      baseline.rowCount === 4 &&
      baseline.completedCount === 2 &&
      baseline.completedAmount === 800000;
    if (!expectedBaseline) {
      throw new Error(
        'Backup không khớp baseline mong đợi: ' +
        JSON.stringify(baseline)
      );
    }

    restoreRawOrders_(target, backup);
    const restored = summarizeOrders_(target.getDataRange().getValues());
    if (restored.rowCount !== 4 ||
        restored.completedCount !== 2 ||
        restored.completedAmount !== 800000) {
      throw new Error('Đối soát sau restore thất bại.');
    }

    writeOpsLog_(
      Utilities.getUuid(),
      'RESTORE',
      'PASS',
      JSON.stringify(restored),
      '',
      backupSheetName
    );
    return restored;
  } finally {
    SpreadsheetApp.flush();
    lock.releaseLock();
  }
}
~~~

Hàm kiểm tra backup có 4 dòng, 2 COMPLETED và 800.000 VND trước khi chép. Đây là điều kiện riêng của ví dụ. Với workbook thật, đối chiếu backup với **manifest baseline đã duyệt**: version, snapshot, số dòng, khóa và KPI; không dùng một tổng tiền duy nhất làm bằng chứng đầy đủ.

### 12.2. Khi nào phải giữ backup để điều tra?

Giữ bản backup và bản lỗi khi:

- Không xác định được dữ liệu sai bắt đầu từ lần chạy nào.
- Có bản ghi bị ghi đè hoặc xung đột khóa.
- Người dùng đã dùng số sai để ra quyết định.
- Khôi phục tự động thất bại hoặc bản backup không khớp manifest.

Không xóa staging, backup, log hay execution evidence trước khi hoàn tất đối soát và quy trình lưu giữ.

## 13. Kiểm tra trigger sau khi nạp bù

Sau backfill thành công, dữ liệu đã đúng nhưng automation vẫn đang pause. Trước khi mở lại, phải xác nhận:

1. Trigger có tồn tại trong project dưới tài khoản owner dự kiến.
2. Trigger gọi đúng handler \`scheduledSync\`.
3. Nguồn trigger là CLOCK/time-driven.
4. Trigger ID khớp manifest đã ghi lúc cài.
5. Lịch dự kiến và múi giờ khớp cấu hình.
6. Không có trigger trùng do cùng owner tạo nhiều lần.
7. Tài khoản owner còn quyền đọc nguồn, sửa đích và cấp OAuth cần thiết.

### 13.1. Kiểm tra trigger mà API có thể xác nhận

~~~javascript
function getExpectedScheduledTrigger_() {
  const props = PropertiesService.getScriptProperties();
  const triggers = ScriptApp.getProjectTriggers().filter(
    t => t.getHandlerFunction() === 'scheduledSync'
  );

  if (triggers.length !== 1) {
    throw new Error(
      'Cần đúng một trigger scheduledSync của tài khoản hiện tại; tìm thấy ' +
      triggers.length
    );
  }

  const trigger = triggers[0];
  if (trigger.getTriggerSource() !== ScriptApp.TriggerSource.CLOCK) {
    throw new Error('scheduledSync không phải trigger CLOCK.');
  }
  if (trigger.getUniqueId() !== props.getProperty('SCHEDULE_TRIGGER_ID')) {
    throw new Error('Trigger ID không khớp manifest.');
  }
  if (props.getProperty('SCHEDULE_SPEC') !== 'EVERY_HOUR') {
    throw new Error('Manifest không khai báo lịch EVERY_HOUR.');
  }
  if (props.getProperty('SCHEDULE_TIME_ZONE') !==
      Session.getScriptTimeZone()) {
    throw new Error('Múi giờ dự án khác manifest.');
  }
  return trigger;
}
~~~

**Giới hạn quan trọng:** \`getProjectTriggers()\` cho phép kiểm tra trigger của tài khoản hiện tại, handler, nguồn và ID. Nó **không cung cấp getter để đọc lại chu kỳ everyHours(1) hoặc thời điểm chạy kế tiếp**. \`SCHEDULE_SPEC\` là manifest ghi lúc tạo, không phải bằng chứng độc lập rằng người dùng chưa thay đổi lịch ở giao diện.

Vì vậy cần thêm bước operator kiểm tra trang **Apps Script → Triggers** dưới đúng tài khoản sở hữu trigger: handler, event source, loại lịch, múi giờ/giờ dự kiến và không có trigger thừa. Sau khi nhìn thấy đúng cấu hình, chạy hàm xác nhận:

~~~javascript
function confirmScheduleInUi() {
  const trigger = getExpectedScheduledTrigger_();
  const props = PropertiesService.getScriptProperties();
  props.setProperty('SCHEDULE_UI_CONFIRMED_TRIGGER_ID', trigger.getUniqueId());
  props.setProperty('SCHEDULE_UI_CONFIRMED_AT', new Date().toISOString());
}
~~~

Hàm này chỉ ghi nhận **operator đã kiểm tra giao diện** và API thấy trigger ID khớp; nó không tự đọc hoặc chứng minh lịch trong giao diện. Chỉ gọi sau khi đã kiểm tra bằng mắt.

### 13.2. Xác nhận dữ liệu rồi mới resume

~~~javascript
function resumeAutomationAfterBackfill() {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const props = PropertiesService.getScriptProperties();
    if (props.getProperty('AUTOMATION_PAUSED') !== 'true') {
      throw new Error('Automation không ở trạng thái pause.');
    }

    const ss = getBook_();
    const orders = ss.getSheetByName(OPS.ORDERS);
    const summary = summarizeOrders_(orders.getDataRange().getValues());
    assertBackfillResult_(summary);

    const trigger = getExpectedScheduledTrigger_();
    if (props.getProperty('SCHEDULE_UI_CONFIRMED_TRIGGER_ID') !==
        trigger.getUniqueId() ||
        !props.getProperty('SCHEDULE_UI_CONFIRMED_AT')) {
      throw new Error('Chưa xác nhận lịch trigger trên giao diện.');
    }

    writeOpsLog_(
      Utilities.getUuid(),
      'RESUME_GATE',
      'READY_TO_OPEN',
      'Dữ liệu và trigger đã qua kiểm tra; chuẩn bị mở lại handler.',
      '',
      ''
    );
    props.setProperty('AUTOMATION_PAUSED', 'false');
    props.deleteProperty('PAUSE_REASON');
  } finally {
    SpreadsheetApp.flush();
    lock.releaseLock();
  }
}
~~~

Nếu bất kỳ điều kiện nào không đạt, hàm ném lỗi và cờ pause vẫn giữ true. Không xóa cờ bằng tay để vượt qua lỗi.

## 14. Xác nhận lần chạy đầu tiên sau khi resume

Resume chỉ mở quyền cho handler chạy ở lần trigger kế tiếp; nó **không chứng minh trigger đã chạy thành công**. Sau khi mở lại:

1. Kiểm tra Script Properties: \`AUTOMATION_PAUSED=false\`.
2. Mở **Apps Script → Executions** dưới tài khoản owner.
3. Chờ một chu kỳ lịch phù hợp; tìm execution của \`scheduledSync\`.
4. Xác nhận trạng thái Completed, thời điểm, thời lượng và log không có lỗi.
5. Kiểm tra Orders không có mã trùng, số dòng không tăng ngoài dự kiến và KPI không đổi sai.
6. Ghi \`last_successful_run_at\`, run ID, snapshot nguồn và tổng đã đối soát vào log/control. Handler định kỳ nên dùng **watermark của lần chạy thành công cuối** để lấy đủ dữ liệu bị bỏ lỡ; không giả định trigger tự chạy bù một execution đã bị bỏ qua vì PAUSED hoặc lock bận.
7. Nếu lần chạy đầu thất bại hoặc ghi sai, gọi pause lại, giữ log và backup, rồi điều tra.

Time-driven trigger có thể được Google phân bổ thời điểm thực thi trong một khoảng thay vì đúng một phút cố định. Ví dụ lịch 9 giờ có thể được chạy vào khoảng 9–10 giờ và giữ nhịp đó cho các ngày sau. Vì vậy, xác nhận lịch theo **cửa sổ/SLA được phê duyệt**, không kết luận trigger hỏng chỉ vì không chạy đúng phút 00.

Không dùng một lần chạy thủ công của \`scheduledSync()\` để chứng minh trigger định kỳ đang hoạt động. Chạy thủ công kiểm tra handler; execution do trigger tạo mới xác nhận đường lịch thực sự.

## 15. Múi giờ, tài khoản sở hữu và quyền

### 15.1. Múi giờ dự án

Múi giờ của Apps Script project được cấu hình trong **Project Settings**. Với báo cáo vận hành tại Việt Nam, có thể dùng \`Asia/Ho_Chi_Minh\` nếu chính sách báo cáo yêu cầu. Ngày dùng trong bảng tính, timestamp trong log và giờ trigger phải được diễn giải nhất quán.

Hàm \`Session.getScriptTimeZone()\` trả múi giờ của project để ghi manifest/log. Không mặc định timezone của trình duyệt, spreadsheet và script luôn giống nhau; kiểm tra từng nơi khi thiết lập lịch.

### 15.2. Trigger chạy dưới tài khoản người tạo

Installable trigger chạy dưới quyền của tài khoản tạo trigger, không phải người tình cờ mở spreadsheet. Nếu tài khoản owner mất quyền nguồn, bị vô hiệu hóa hoặc không còn được cấp OAuth, trigger có thể thất bại dù các editor khác vẫn mở được file.

Gói vận hành cần ghi:

- Tài khoản/nhóm chịu trách nhiệm sở hữu trigger.
- Người thay thế và quy trình bàn giao khi owner nghỉ việc.
- Những nguồn và spreadsheet mà owner cần quyền truy cập.
- Các phạm vi OAuth cần cấp và cách xử lý khi quyền bị thu hồi.
- Ai được phép tạo, sửa hoặc xóa trigger.

Không để nhiều người tự cài trigger cùng handler. Vì trigger của người khác có thể không hiển thị trong danh sách của bạn, hãy dùng **một owner có kiểm soát** và kiểm kê trigger theo tài khoản.

## 16. Trigger không chạy hoặc chạy thất bại: xử lý thế nào?

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy execution mới | Trigger bị xóa, sai owner, chưa tới cửa sổ chạy hoặc lịch không đúng | Triggers UI, owner, lịch và múi giờ |
| Execution FAILED | Lỗi code, mất quyền OAuth, nguồn lỗi, quota | Executions, thông báo lỗi và log |
| Trigger chạy nhưng không ghi dữ liệu | Cờ pause còn true hoặc handler thoát do lock bận | Script Properties, log SKIPPED_PAUSED/SKIPPED_LOCK |
| Dữ liệu bị thêm trùng | Không có khóa duy nhất hoặc handler không idempotent | So record ID, run ID, snapshot và số dòng |
| Chạy hai lần trong một khoảng | Có trigger trùng, nhiều owner hoặc nhiều handler | Kiểm kê Triggers của từng owner, manifest trigger ID |
| Nạp bù xong rồi dữ liệu lại bị ghi đè | Trigger khác không dùng cùng lock/cờ hoặc thao tác thủ công | Kiểm kê tất cả đường ghi và timestamp thay đổi |
| Lịch lệch giờ địa phương | Project timezone và kỳ vọng khác nhau | Project Settings, trigger UI, log timezone |
| Trigger bị dừng sau nhiều lần chạy | Quota, thời lượng hoặc lỗi lặp lại | Executions, quota, thông báo lỗi |

Apps Script có giới hạn thời gian chạy, số lần gọi dịch vụ và tổng thời lượng trigger. Các mức quota có thể khác theo loại tài khoản và Google có thể thay đổi; không hard-code một con số quota lâu dài trong runbook. Khi chạm giới hạn, execution có thể ném lỗi và dừng. Backfill cần được thiết kế theo lô vừa đủ, ghi checkpoint và có thể chạy lại an toàn.

## 17. SOP tổng thể: pause → backup → backfill → verify → resume

~~~text
BƯỚC 1. Chốt kỳ, snapshot nguồn, số dòng thiếu và KPI mong đợi
   |
   v
BƯỚC 2. Kiểm kê mọi trigger/đường ghi; xác nhận owner
   |
   v
BƯỚC 3. Đặt AUTOMATION_PAUSED=true
   |
   v
BƯỚC 4. Lấy ScriptLock; chờ tiến trình đang chạy kết thúc
   |
   v
BƯỚC 5. Sao lưu Orders + ghi run_id/backup/snapshot vào log
   |
   v
BƯỚC 6. Validate staging, khóa, ngày, status, số tiền
   |
   v
BƯỚC 7. Upsert theo khóa; bỏ qua dòng giống hệt, chặn xung đột
   |
   v
BƯỚC 8. Flush và đối soát số dòng, status, tổng tiền
   |
   +---- FAIL ----> restore backup; giữ PAUSED; điều tra
   |
   v
BƯỚC 9. Kiểm tra trigger ID, handler, owner, lịch và timezone
   |
   v
BƯỚC 10. Operator xác nhận Triggers UI; resume có điều kiện
   |
   v
BƯỚC 11. Chờ lần chạy định kỳ tiếp theo; kiểm tra Executions và KPI
   |
   +---- FAIL ----> pause lại, giữ bằng chứng, xử lý sự cố
   |
   v
BƯỚC 12. Ghi hoàn tất, lưu backup/log và thông báo người dùng
~~~

### 17.1. Điều kiện BLOCKED

Không tiếp tục nạp bù hoặc resume nếu:

- Không biết đầy đủ những trigger/handler nào có thể ghi vào bảng.
- Không lấy được ScriptLock hoặc không chứng minh tiến trình trước đã kết thúc.
- Backup không tạo được, không đọc lại được hoặc không khớp baseline đã duyệt.
- Staging thiếu snapshot ID, khóa trùng, kiểu ngày/tiền sai hoặc trạng thái ngoài danh mục.
- ID đã có nhưng nội dung khác mà chưa có quy tắc điều chỉnh.
- Tổng/số dòng sau nạp không khớp manifest.
- Trigger ID không khớp, có nhiều trigger hoặc lịch/múi giờ chưa được xác nhận.
- Tài khoản owner mất quyền nguồn hoặc không hoàn tất cấp quyền.

Không tự chuyển BLOCKED thành PASS chỉ vì hàm chạy đến cuối hoặc log ghi một dòng SUCCESS. Bằng chứng phải bao gồm **dữ liệu và lịch**.

## 18. Nhật ký vận hành và dấu vết kiểm toán

Một log hữu ích cần trả lời:

- Ai/tiến trình nào chạy? (trigger owner, handler, run ID)
- Chạy trên snapshot nào? (source snapshot ID)
- Trạng thái trước và sau? (PAUSED, BACKFILL PASS, RESTORE, RESUME)
- Đã backup vào đâu?
- Có bao nhiêu dòng mới, bỏ qua, xung đột?
- Số dòng/status/tổng tiền trước và sau?
- Trigger ID/lịch/timezone nào được xác nhận?
- Lần chạy định kỳ đầu tiên sau resume thành công lúc nào?

Ví dụ bảng Ops_Log:

| logged_at | run_id | action | status | detail | source_snapshot_id | backup_sheet |
|---|---|---|---|---|---|---|
| 2026-04-08 09:00 | R-001 | PAUSE | PAUSED | Đợi lock hoàn tất | — | — |
| 2026-04-08 09:02 | R-002 | BACKFILL | PASS | Thêm 3 dòng, 7 dòng sau nạp | SRC-2026-04-08-0900 | Backup_... |
| 2026-04-08 09:05 | R-003 | SCHEDULE_CHECK | PASS | Handler/ID/lịch đã xác nhận | — | — |
| 2026-04-08 09:06 | R-004 | RESUME | READY | Mở lại handler | — | — |
| 2026-04-08 10:03 | R-005 | SCHEDULED_SYNC | PASS | Execution định kỳ đầu tiên đạt | SRC-NEXT | — |

Thời gian trong bảng là ví dụ. Trong file thật, lưu timestamp thực và timezone. Không dùng một timestamp được tự nhập sau sự kiện làm bằng chứng tự động rằng trigger đã chạy.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Xóa trigger để tạm dừng rồi quên tạo lại | Lịch tự động biến mất | Dùng cờ pause ở handler |
| Chỉ pause một trigger trong khi handler khác vẫn ghi | Backfill vẫn bị ghi xen kẽ | Kiểm kê mọi đường ghi và dùng chung lock |
| Đặt cờ pause sau khi đã bắt đầu nạp bù | Trigger có thể ghi trong lúc backfill | Đặt cờ trước, chờ lock rồi mới thao tác |
| Không backup trước khi ghi | Khó khôi phục khi dữ liệu sai | Tạo snapshot và kiểm tra đọc được |
| Append lại toàn bộ staging mỗi lần | Đơn bị nhân đôi | Upsert/idempotency theo khóa |
| Cùng ID nhưng nội dung khác thì ghi đè | Mất lịch sử hoặc sửa sai giao dịch | Chặn xung đột, dùng quy trình correction riêng |
| Chỉ kiểm tra tổng tiền | Lỗi giữa các nhóm có thể bù trừ | Kiểm tra dòng, khóa, status, theo kỳ/cửa hàng |
| Restore nhưng quên xóa dòng dư | Dữ liệu sau backup vẫn còn ở cuối bảng | Clear vùng cũ lớn nhất rồi ghi lại snapshot |
| Mở automation ngay sau khi ghi dữ liệu | Trigger có thể chạy trước khi kiểm tra lịch | Chỉ resume sau data QA và trigger QA |
| Tin rằng getProjectTriggers thấy trigger mọi người | Bỏ sót trigger do owner khác tạo | Dùng một owner và kiểm kê từng tài khoản |
| Nghĩ API xác nhận được lần chạy kế tiếp chính xác | Lịch bị hiểu sai | Kiểm tra UI, Executions và cửa sổ SLA |
| Dùng NOW() làm bằng chứng run thành công | Timestamp tự thay đổi khi tính lại | Ghi log sự kiện một lần |
| Không theo dõi quota và lỗi execution | Trigger dừng mà dashboard vẫn hiện số cũ | Theo dõi Executions, lỗi và last_successful_run |

## 20. Tiêu chí chấp nhận có thể kiểm thử

Dùng bộ dữ liệu ở mục 3 và quy trình/mã ở mục 5–14:

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Khởi tạo Orders với bốn dòng baseline | 4 dòng, 2 COMPLETED, tổng **800.000 VND** |
| **AC-02** | Chạy pauseAutomationForBackfill | Script Properties có AUTOMATION_PAUSED=true |
| **AC-03** | Trigger scheduledSync chạy khi đang pause | Handler thoát trước khi ghi; log/execution cho thấy SKIPPED_PAUSED |
| **AC-04** | Một lần scheduledSync đang giữ ScriptLock khi pause được gọi | Pause chờ tiến trình kết thúc trước khi báo PAUSED |
| **AC-05** | ScriptLock timeout | Backfill không chạy; cờ pause vẫn true; có hướng điều tra |
| **AC-06** | Tạo backup trước lần ghi đầu tiên | Có backup mang run ID và snapshot baseline đọc lại được |
| **AC-07** | Staging có ba dòng đúng và một snapshot | Nạp thêm đúng 3 dòng; Orders có 7 dòng |
| **AC-08** | Kiểm tra kết quả sau nạp | 4 COMPLETED, 2 PENDING, 1 CANCELLED; tổng COMPLETED **1.200.000 VND** |
| **AC-09** | O-106 có amount bằng 0 và status COMPLETED | Vẫn được tính 1 đơn; tổng tiền không tăng |
| **AC-10** | Chạy lại cùng staging lần thứ hai | Không thêm dòng trùng; vẫn 7 dòng và 1.200.000 VND |
| **AC-11** | Staging có hai dòng cùng order_id | Dừng trước khi ghi; không thay đổi Orders |
| **AC-12** | ID đã có nhưng amount/status khác | Báo xung đột; không ghi đè |
| **AC-13** | amount_vnd là text hoặc event_date là text | Validate thất bại; không ghi dữ liệu |
| **AC-14** | Tổng/số dòng sau ghi không khớp kỳ vọng | Tự khôi phục từ backup nếu backup có sẵn; giữ pause |
| **AC-15** | Restore backup baseline | Orders trở lại 4 dòng, 2 COMPLETED, **800.000 VND** |
| **AC-16** | Trigger ID khác manifest hoặc có nhiều trigger cùng handler của owner hiện tại | Không xác nhận lịch; không resume |
| **AC-17** | Trigger UI hiển thị sai lịch/timezone hoặc owner | Không ghi nhận xác nhận UI; tiếp tục pause để sửa |
| **AC-18** | Dữ liệu đúng, trigger ID đúng, operator xác nhận UI | Có thể gọi resumeAutomationAfterBackfill; cờ chuyển false |
| **AC-19** | Kiểm tra Executions sau chu kỳ tiếp theo | Có execution scheduledSync thành công và KPI vẫn khớp |
| **AC-20** | Trigger chạy dưới tài khoản khác owner dự kiến | Phát hiện lệch quyền sở hữu; xử lý theo chính sách một owner |
| **AC-21** | Giả lập quota/exception | Execution ghi lỗi; không coi lần chạy thất bại là last_successful_run |
| **AC-22** | Sau backfill và resume, chạy đối soát toàn bộ bảng | Không trùng khóa, không thiếu dòng, tổng và trạng thái đúng |

Với mỗi AC, lưu **run ID, dữ liệu đầu vào, snapshot, backup, trạng thái cờ, trigger ID, execution ID/thời điểm, kết quả mong đợi và thực tế**. Các AC-05, AC-11, AC-12, AC-13, AC-14, AC-16, AC-17, AC-21 là ca lỗi; PASS nghĩa là phát hiện và chặn đúng, không phải chấp nhận dữ liệu sai.

## 21. Bài tập độc lập: nạp bù phiếu dịch vụ và khôi phục lịch chạy

**Bộ dữ liệu riêng**, không cộng với O-101…O-107. Một workbook có sheet \`Tickets\`, \`Backfill_Staging\`, trigger \`scheduledTicketSync\` chạy mỗi 6 giờ. Bảng Tickets có các trường \`ticket_id\`, \`event_date\`, \`status\`, \`amount_vnd\`.

### 21.1. Baseline trước nạp bù

| ticket_id | event_date | status | amount_vnd |
|---|---|---|---:|
| T-201 | 2026-08-01 | COMPLETED | 250.000 |
| T-202 | 2026-08-02 | PENDING | 80.000 |
| T-203 | 2026-08-03 | COMPLETED | 150.000 |
| T-204 | 2026-08-04 | CANCELLED | 0 |

### 21.2. Dữ liệu nạp bù

| ticket_id | event_date | status | amount_vnd | source_snapshot_id |
|---|---|---|---:|---|
| T-205 | 2026-08-05 | COMPLETED | 300.000 | TKT-2026-08-07-1200 |
| T-206 | 2026-08-06 | COMPLETED | **0** | TKT-2026-08-07-1200 |
| T-207 | 2026-08-07 | PENDING | 60.000 | TKT-2026-08-07-1200 |

**Yêu cầu:**

1. Tính số dòng, số COMPLETED/PENDING/CANCELLED và tổng COMPLETED trước/sau nạp bù.
2. Xác định khóa duy nhất và quy tắc xử lý khi chạy lại cùng staging.
3. Viết trình tự pause flag → ScriptLock → backup → backfill → verify.
4. Nếu T-205 đã tồn tại với số tiền khác, giải thích vì sao phải dừng.
5. Nếu kiểm tra sau nạp thất bại, chọn backup nào và cần kiểm tra gì sau restore?
6. Nêu các trường cần kiểm tra trên trigger 6 giờ, owner và timezone trước resume.
7. Phân biệt xác nhận trigger còn tồn tại với bằng chứng lần chạy định kỳ tiếp theo đã thành công.

### 21.3. Gợi ý tự đối chiếu

- Baseline: **4 dòng**, 2 COMPLETED, 1 PENDING, 1 CANCELLED; tổng COMPLETED **400.000 VND**.
- Sau nạp đúng: **7 dòng**, 4 COMPLETED, 2 PENDING, 1 CANCELLED; tổng COMPLETED **700.000 VND**.
- Tổng tiền mọi trạng thái là **840.000 VND**; không được gọi đây là tổng COMPLETED vì gồm 140.000 VND từ hai khoản PENDING.
- T-206 có giá trị 0 nhưng là một phiếu COMPLETED; Count tăng, Sum không đổi.
- Nếu chạy lại cùng snapshot, T-205/T-206/T-207 đã có và giống hệt thì bỏ qua; kết quả vẫn 7 dòng. Nếu T-205 có số tiền khác, đó là xung đột dữ liệu, không phải bản ghi mới.
- Backup baseline phải có **4 dòng, 2 COMPLETED, 400.000 VND**; sau restore phải xác nhận lại các điều kiện đó và giữ nhãn dữ liệu ở trạng thái trước nạp bù.
- Trigger phải có đúng handler \`scheduledTicketSync\`, CLOCK source, ID khớp manifest, lịch 6 giờ, owner đúng và timezone dự án đúng. API không đọc lại được chu kỳ chính xác; operator phải kiểm tra trang Triggers.
- Sau resume, chờ execution do trigger tạo, xem Executions có Completed, kiểm tra log và xác nhận số liệu không bị nạp lặp. Một lần gọi hàm thủ công không chứng minh lịch 6 giờ hoạt động.

## 22. Checklist bàn giao sau backfill

- [ ] Đã xác định tất cả trigger, handler và các tiến trình có thể ghi vào cùng bảng?
- [ ] Có một tài khoản owner chịu trách nhiệm tạo và quản lý installable trigger?
- [ ] Tất cả đường ghi dùng chung cờ pause và cùng phạm vi LockService?
- [ ] Cờ pause đã đặt trước khi bắt đầu nạp bù?
- [ ] Đã chờ tiến trình đang chạy kết thúc; không bỏ qua lỗi lock timeout?
- [ ] Backup được tạo trước lần ghi đầu tiên và có thể đọc lại?
- [ ] Đã lưu snapshot ID, run ID, thời gian, baseline và người vận hành?
- [ ] Staging có header/schema, khóa, ngày, trạng thái, số tiền và snapshot hợp lệ?
- [ ] Nạp bù theo khóa; bản ghi giống hệt được bỏ qua, xung đột bị chặn?
- [ ] Đã flush, kiểm tra số dòng, khóa duy nhất, status, tổng và số 0 hợp lệ?
- [ ] Khi verify thất bại, đã khôi phục từ đúng backup và đối soát lại?
- [ ] Trigger vẫn tồn tại, đúng handler, CLOCK source và ID khớp manifest?
- [ ] Đã kiểm tra lịch thực tế, owner và timezone trên giao diện Triggers?
- [ ] Operator đã ghi nhận xác nhận giao diện sau khi kiểm tra bằng mắt?
- [ ] Hàm resume kiểm tra dữ liệu và trigger trước khi xóa cờ pause?
- [ ] Sau resume đã kiểm tra execution định kỳ đầu tiên trong Executions?
- [ ] Có kế hoạch pause lại nếu execution đầu tiên thất bại hoặc dữ liệu lệch?
- [ ] Backup, log, staging và bằng chứng được giữ theo chính sách lưu trữ?

**Ghi nhớ:** Tạm dừng trigger an toàn là **chặn handler bằng cờ và chờ lock**, không phải xóa lịch một cách vội vàng. Nạp bù phải có **backup, khóa duy nhất, quy tắc idempotent và phép đối soát**. Chỉ resume sau khi dữ liệu đã đúng, trigger đúng owner/handler/lịch/múi giờ và người vận hành đã xác nhận cấu hình trên giao diện. Cuối cùng, hãy kiểm tra **execution định kỳ thực sự đầu tiên** — trigger tồn tại chưa đồng nghĩa lịch đã chạy thành công.

**Tài liệu tham khảo chính thức:**

- [Installable Triggers — Apps Script](https://developers.google.com/apps-script/guides/triggers/installable)
- [Class ScriptApp — Apps Script](https://developers.google.com/apps-script/reference/script/script-app)
- [Lock Service — Apps Script](https://developers.google.com/apps-script/reference/lock/)
- [Properties Service — Apps Script](https://developers.google.com/apps-script/guides/properties)
- [Quotas for Google Services — Apps Script](https://developers.google.com/apps-script/guides/services/quotas)
