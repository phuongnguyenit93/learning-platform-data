# Tự chọn nâng cao với Apps Script để cập nhật theo lịch và thử phục hồi khi lỗi

## Mục tiêu bài học

Một bảng tính BI có thể nhận dữ liệu mới mỗi ngày hoặc mỗi giờ. Nếu người vận hành phải mở file, sao chép dữ liệu, chạy công thức và gửi báo cáo thủ công, quy trình dễ bị trễ, thiếu bước hoặc dùng nhầm phiên bản. Google Apps Script có thể tự động hóa một số tác vụ trong Google Sheets bằng trigger theo thời gian, gọi API, ghi dữ liệu theo lô, kiểm tra kết quả và gửi cảnh báo khi có lỗi.

Tự động hóa chỉ đáng tin khi có cơ chế bảo vệ dữ liệu. Một trigger chạy hai lần có thể tạo dòng trùng; API tạm thời không phản hồi có thể làm job dừng giữa chừng; lỗi schema có thể khiến dữ liệu sai được công bố; và thao tác xóa sheet trước khi ghi mới có thể làm mất bản đang dùng. Vì vậy, quy trình cần có khóa chống chạy đồng thời, staging, validation, backup, publish có kiểm soát, log và bài kiểm tra phục hồi.

Bài học này hướng dẫn **tự chọn nâng cao với Apps Script để cập nhật theo lịch và thử phục hồi khi lỗi**. Ví dụ tập trung vào Google Sheets và Google Apps Script. Apps Script có thể đọc/ghi Google Sheets, gọi API được cấp quyền và chạy theo trigger; nó không tự động thực thi hoặc refresh mọi truy vấn Power Query trong Excel hay mọi dataset của nền tảng BI.

Sau bài học, bạn có thể:

- Xác định tác vụ nào phù hợp để tự động hóa bằng Apps Script.
- Thiết kế trigger theo thời gian và quản lý trigger tránh tạo bản trùng.
- Hiểu tài khoản thực thi, quyền truy cập, timezone và giới hạn runtime.
- Dùng LockService để ngăn các lần chạy chồng lấn.
- Gọi API với timeout/error handling và retry có giới hạn.
- Kiểm tra schema, kiểu dữ liệu, khóa và số dòng trước khi publish.
- Ghi dữ liệu vào staging theo batch.
- Sao lưu dữ liệu hiện tại trước khi thay thế.
- Chỉ cập nhật watermark/checkpoint sau khi publish và validation thành công.
- Ghi execution log, run log và gửi cảnh báo phù hợp.
- Phân loại lỗi tạm thời, lỗi cấu hình và lỗi dữ liệu.
- Thiết kế rollback và restore drill trong môi trường thử nghiệm.
- Đánh giá khả năng chạy lặp lại an toàn (idempotency).
- Bàn giao runbook và lịch vận hành có owner.

Bài thuộc chương **Dự án bảng tính và Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Nhóm Sales nhận dữ liệu đơn hàng từ API nội bộ và cập nhật Google Sheets mỗi sáng. Bảng tính cung cấp dữ liệu cho báo cáo doanh thu. Nhóm muốn tự động chạy lúc 06:00 theo giờ Việt Nam, kiểm tra dữ liệu, giữ bản gần nhất nếu API lỗi và có thể phục hồi khi lần publish mới ghi thiếu dòng.

## 1. Chọn đúng phạm vi tự động hóa

### 1.1. Tác vụ phù hợp

Apps Script phù hợp với các tác vụ nhẹ hoặc vừa trong Google Workspace, ví dụ:

- Gọi API để lấy dữ liệu được phép truy cập.
- Đưa dữ liệu vào một sheet staging.
- Chuẩn hóa một số cột và kiểm tra điều kiện cơ bản.
- Cập nhật bảng tổng hợp hoặc bảng điều khiển trong Google Sheets.
- Gửi thông báo khi refresh thành công hoặc thất bại.
- Tạo trigger theo lịch.
- Ghi log, watermark và trạng thái lần chạy.

### 1.2. Tác vụ cần công cụ khác

Cân nhắc nền tảng ETL/orchestration hoặc dịch vụ chuyên dụng khi:

- Dữ liệu quá lớn so với giới hạn runtime và bộ nhớ của Apps Script.
- Pipeline cần xử lý phức tạp, phụ thuộc nhiều hệ thống.
- Cần SLA cao, retry orchestration và quan sát tập trung.
- Cần transaction hoặc atomic publish xuyên nhiều bảng.
- Cần chạy truy vấn Power Query trong Excel hoặc refresh dataset Power BI theo cơ chế quản trị riêng.
- Cần xử lý dữ liệu nhạy cảm hoặc secret theo yêu cầu bảo mật đặc biệt.

Không dùng Apps Script như một công cụ thay thế mặc định cho mọi hệ thống ETL.

### 1.3. Phân biệt ba lớp

| Lớp | Vai trò |
|---|---|
| Apps Script | Điều phối tác vụ trong Google Workspace, gọi API, ghi/kiểm tra sheet |
| Power Query | Kết nối, biến đổi và kết hợp dữ liệu trong Excel/Power BI |
| BI platform/orchestrator | Quản lý model, dataset, refresh, dependency và quyền ở cấp nền tảng |

Apps Script có thể gọi API của một hệ thống khác nếu API đó cho phép và tài khoản có quyền. Việc gọi API không đồng nghĩa Apps Script có thể điều khiển mọi tính năng refresh nội bộ của ứng dụng.

## 2. Thiết kế luồng cập nhật có khả năng phục hồi

### 2.1. Luồng chuẩn

Một job có thể tổ chức theo trình tự:

1. Trigger khởi chạy hàm.
2. Lấy lock để tránh chạy chồng.
3. Tạo run ID và ghi nhận thời điểm bắt đầu.
4. Đọc cấu hình và secret từ nơi lưu phù hợp.
5. Gọi API hoặc nguồn dữ liệu.
6. Kiểm tra phản hồi và schema.
7. Ghi dữ liệu vào staging.
8. Kiểm tra số dòng, khóa và các quy tắc nghiệp vụ.
9. Sao lưu dữ liệu đang publish.
10. Publish dữ liệu mới.
11. Kiểm tra lại dữ liệu sau publish.
12. Cập nhật watermark/checkpoint.
13. Ghi log và gửi thông báo.
14. Giải phóng lock.

Nếu lỗi xảy ra trước bước publish, bảng đang dùng nên được giữ nguyên. Nếu lỗi xảy ra trong lúc publish, phải có bản backup và cách khôi phục.

### 2.2. Sơ đồ luồng

~~~mermaid
flowchart TD
    A["Time-driven trigger"] --> B["Acquire script lock"]
    B --> C{"Lock acquired?"}
    C -->|No| D["Log skipped / overlap"]
    C -->|Yes| E["Create run ID"]
    E --> F["Fetch source with bounded retry"]
    F --> G{"Response and schema valid?"}
    G -->|No| H["Keep current published data"]
    G -->|Yes| I["Write staging"]
    I --> J["Validate rows, keys and totals"]
    J --> K{"Validation passed?"}
    K -->|No| H
    K -->|Yes| L["Backup current output"]
    L --> M["Publish new data"]
    M --> N{"Post-publish check passed?"}
    N -->|No| O["Restore backup and alert"]
    N -->|Yes| P["Commit watermark / checkpoint"]
    P --> Q["Log success and notify"]
    H --> R["Log failure and alert"]
    O --> R
~~~

### 2.3. Tách staging và published data

Nên có ít nhất:
- Sales_Staging: dữ liệu mới vừa nhận.
- Sales: dữ liệu được báo cáo sử dụng.
- Sales_RunLog: lịch sử lần chạy.
- Sales_Backup_*: snapshot trước khi thay thế, theo retention.

Không để dashboard đọc staging vì staging có thể chứa dữ liệu chưa được kiểm tra.

### 2.4. Trạng thái lần chạy

Có thể dùng các trạng thái:
- STARTED: bắt đầu.
- FETCHED: lấy dữ liệu xong.
- VALIDATED: đạt kiểm tra trước publish.
- PUBLISHED: đã ghi dữ liệu mới.
- SUCCESS: kiểm tra sau publish và commit checkpoint hoàn tất.
- FAILED: có lỗi.
- ROLLED_BACK: publish lỗi và đã phục hồi bản trước.
- SKIPPED_LOCK: bỏ qua vì job khác đang chạy.

Trạng thái cần có định nghĩa nhất quán. Ví dụ publish thành công nhưng cập nhật checkpoint thất bại không nên ghi SUCCESS. ROLLED_BACK chỉ dùng khi phục hồi bản trước đã hoàn tất; nếu thao tác phục hồi cũng lỗi, trạng thái phải là FAILED và cần can thiệp vận hành.

## 3. Chuẩn bị Google Sheets và Apps Script

### 3.1. Cấu trúc workbook

Ví dụ workbook:

| Sheet | Mục đích |
|---|---|
| Sales | Dữ liệu đã publish cho dashboard |
| Sales_Staging | Dữ liệu mới để kiểm tra |
| Sales_RunLog | Lịch sử lần chạy |
| Sales_Backup_* | Bản sao trước khi publish |
| Control | Trạng thái vận hành nếu cần |

Giữ các sheet vận hành tách khỏi trang người dùng. Có thể ẩn staging và backup, nhưng ẩn sheet không phải biện pháp bảo mật; quyền truy cập file vẫn quyết định ai xem được dữ liệu.

### 3.2. Tạo Apps Script project

Trong Google Sheets, mở Extensions → Apps Script để tạo script gắn với workbook, hoặc dùng project độc lập và mở spreadsheet bằng ID.

Ví dụ dưới đây dùng project độc lập để tránh phụ thuộc workbook đang mở:

~~~javascript
const CONFIG = {
  spreadsheetIdProperty: 'SPREADSHEET_ID',
  apiUrlProperty: 'SALES_API_URL',
  tokenProperty: 'SALES_API_TOKEN',
  alertEmailProperty: 'BI_ALERT_EMAIL',
  outputSheet: 'Sales',
  stagingSheet: 'Sales_Staging',
  runLogSheet: 'Sales_RunLog',
  backupPrefix: 'Sales_Backup_',
  handler: 'runScheduledRefresh'
};
~~~

Đặt các giá trị cấu hình trong Script Properties. Không hardcode access token, API key hoặc mật khẩu vào source code, ô tính hay log.

### 3.3. Script Properties

Mở Project Settings → Script Properties và thêm các khóa cần thiết:

| Property | Giá trị |
|---|---|
| SPREADSHEET_ID | ID Google Sheets đích |
| SALES_API_URL | Endpoint được phê duyệt |
| SALES_API_TOKEN | Token được quản lý an toàn |
| BI_ALERT_EMAIL | Email nhóm nhận cảnh báo |
| LAST_SUCCESSFUL_REFRESH_AT | Được script cập nhật sau publish thành công |

Quyền xem/chỉnh sửa Apps Script project và Script Properties cần được giới hạn. Script Properties không thay thế một secret manager chuyên dụng khi tổ chức có yêu cầu quản lý secret cao hơn.

### 3.4. Cấp quyền lần đầu

Người cài đặt trigger cần chạy hàm từ Apps Script editor và cấp quyền phù hợp. Tùy tác vụ, script có thể yêu cầu quyền truy cập Sheets, URL Fetch hoặc gửi email. Chỉ cấp scope cần thiết và kiểm tra danh tính tài khoản thực thi.

## 4. Tạo trigger theo lịch

### 4.1. Time-driven trigger

Apps Script hỗ trợ trigger theo thời gian như mỗi giờ, mỗi ngày hoặc theo khoảng phút được nền tảng hỗ trợ. Ví dụ lịch chạy mỗi ngày vào khung giờ sáng:

~~~javascript
function installDailyTrigger() {
  const handler = CONFIG.handler;

  const newTrigger = ScriptApp.newTrigger(handler)
    .timeBased()
    .everyDays(1)
    .atHour(6)
    .inTimezone('Asia/Ho_Chi_Minh')
    .create();

  const triggers = ScriptApp.getProjectTriggers();

  triggers
    .filter(function(trigger) {
      return trigger.getHandlerFunction() === handler
        && trigger.getEventType() === ScriptApp.EventType.CLOCK
        && trigger.getUniqueId() !== newTrigger.getUniqueId();
    })
    .forEach(function(trigger) {
      ScriptApp.deleteTrigger(trigger);
    });
}
~~~

Hàm tạo trigger mới trước, sau đó xóa các trigger cũ cùng handler. Nếu tạo trigger mới thất bại, trigger cũ vẫn còn. Sau khi cài, kiểm tra danh sách trigger để xác nhận chỉ còn một trigger phù hợp.

### 4.2. Trigger không bảo đảm chạy đúng từng giây

Time-driven trigger có thể chạy trong một khoảng thời gian được nền tảng sắp lịch. atHour(6) không phải cam kết hàm bắt đầu chính xác 06:00:00. Nếu nghiệp vụ cần deadline chính xác, cần thiết kế buffer và giám sát thời điểm hoàn tất hoặc dùng scheduler chuyên dụng.

### 4.3. Timezone

Đặt timezone rõ ràng. Ví dụ trên dùng Asia/Ho_Chi_Minh. Cần thống nhất timezone giữa:
- Script project.
- Timestamp trong nguồn.
- Data-as-of watermark.
- Lịch báo cáo.
- Người nhận thông báo.

Nên lưu timestamp kỹ thuật theo UTC khi tích hợp nhiều hệ thống và hiển thị theo timezone nghiệp vụ.

### 4.4. Xóa trigger khi dừng tự động hóa

~~~javascript
function removeRefreshTriggers() {
  ScriptApp.getProjectTriggers()
    .filter(function(trigger) {
      return trigger.getHandlerFunction() === CONFIG.handler;
    })
    .forEach(function(trigger) {
      ScriptApp.deleteTrigger(trigger);
    });
}
~~~

Chỉ xóa trigger khi có thay đổi vận hành đã được phê duyệt. Sau khi xóa, xác nhận lịch tự động không còn chạy và thông báo cho owner.

### 4.5. Danh tính thực thi

Installable trigger chạy dưới quyền của tài khoản đã tạo trigger. Nếu người đó mất quyền vào spreadsheet, API hoặc nguồn dữ liệu, job có thể thất bại. Cần có owner vận hành, quy trình bàn giao và kiểm tra định kỳ tài khoản thực thi.

## 5. Ngăn chạy chồng bằng LockService

### 5.1. Vì sao cần lock?

Một lần chạy có thể kéo dài hơn khoảng cách giữa hai trigger. Người dùng cũng có thể bấm Run thủ công trong khi trigger đang chạy. Nếu hai lần cùng ghi vào một sheet, kết quả có thể bị ghi đè hoặc trộn.

### 5.2. Script lock

~~~javascript
function runScheduledRefresh() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(5000)) {
    console.warn('SKIPPED_LOCK: another refresh is running');
    return;
  }

  try {
    runRefreshJob_();
  } finally {
    lock.releaseLock();
  }
}
~~~

Script lock đồng bộ các lần chạy trong cùng Apps Script project. Nếu không lấy được lock trong 5 giây, ví dụ này bỏ qua lần chạy và ghi log thực thi. Với nghiệp vụ cần bảo đảm không bỏ lỡ kỳ, phải có cơ chế phát hiện lần chạy bị bỏ qua và chạy bù.

### 5.3. Lock không thay thế idempotency

Lock ngăn hai tiến trình đồng thời, nhưng không ngăn một job chạy lại sau khi lỗi hoặc người dùng bấm chạy lần nữa. Cần thiết kế ghi dữ liệu sao cho chạy lại cùng một batch không tạo bản ghi trùng.

## 6. Lấy dữ liệu từ API có retry giới hạn

### 6.1. Lỗi tạm thời và lỗi cố định

Có thể phân loại:

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| Transient | HTTP 429, 408, 5xx, timeout mạng | Retry có giới hạn và backoff |
| Authentication | HTTP 401/403 | Dừng, kiểm tra token/quyền |
| Request/config | HTTP 400/404 | Dừng, kiểm tra URL và tham số |
| Schema | Thiếu field, kiểu không hợp lệ | Dừng, yêu cầu owner nguồn xác nhận |
| Business validation | Trùng key, amount sai rule | Quarantine hoặc dừng publish |

Không retry vô hạn với lỗi 401, schema hoặc dữ liệu sai. Retry chỉ hữu ích khi lỗi có khả năng tự hết.

### 6.2. Gọi API một lần

Ví dụ endpoint minh họa trả JSON có cấu trúc rows. Thay URL và field theo API được phê duyệt:

~~~javascript
function fetchRowsOnce_() {
  const props = PropertiesService.getScriptProperties();
  const url = props.getProperty(CONFIG.apiUrlProperty);
  const token = props.getProperty(CONFIG.tokenProperty);

  if (!url || !token) {
    throw new Error('Missing API URL or token in Script Properties');
  }

  let response;

  try {
    response = UrlFetchApp.fetch(url, {
      method: 'get',
      headers: {
        Authorization: 'Bearer ' + token
      },
      muteHttpExceptions: true
    });
  } catch (error) {
    const networkError = new Error('API transport failure: ' + error.message);
    networkError.retryable = true;
    throw networkError;
  }

  const status = response.getResponseCode();

  if (status === 408 || status === 429 || status >= 500) {
    const transientError = new Error('Transient API status: ' + status);
    transientError.retryable = true;
    throw transientError;
  }

  if (status < 200 || status >= 300) {
    throw new Error('API request failed with status ' + status);
  }

  const payload = JSON.parse(response.getContentText());

  if (!payload || !Array.isArray(payload.rows)) {
    throw new Error('API response schema is invalid: rows array is missing');
  }

  return payload.rows.map(function(item) {
    const orderId = String(item.orderId || '').trim();
    const customerId = String(item.customerId || '').trim();
    const orderDate = new Date(item.orderDate);
    const quantity = Number(item.quantity);
    const netAmount = Number(item.netAmount);

    if (!orderId || !customerId) {
      throw new Error('API row is missing a required identifier');
    }

    if (isNaN(orderDate.getTime())) {
      throw new Error('Invalid orderDate for order ' + orderId);
    }

    if (!Number.isFinite(quantity) || !Number.isFinite(netAmount)) {
      throw new Error('Invalid numeric value for order ' + orderId);
    }

    return [
      orderId,
      orderDate,
      customerId,
      quantity,
      netAmount
    ];
  });
}
~~~

Ví dụ giả định API trả orderDate theo định dạng ngày/giờ mà JavaScript Date có thể phân tích nhất quán, tốt nhất là ISO 8601 có timezone. Nếu nguồn chỉ trả ngày dạng text mơ hồ như 05/06/2026, cần parser theo contract thay vì dựa vào cách diễn giải mặc định.

### 6.3. Retry với exponential backoff

~~~javascript
function fetchRowsWithRetry_() {
  const maxAttempts = 4;
  let lastError = null;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    try {
      return fetchRowsOnce_();
    } catch (error) {
      lastError = error;

      if (!error.retryable || attempt === maxAttempts - 1) {
        throw error;
      }

      const baseDelay = Math.min(30000, 1000 * Math.pow(2, attempt));
      const jitter = Math.floor(Math.random() * 500);

      Utilities.sleep(baseDelay + jitter);
    }
  }

  throw lastError || new Error('API retry attempts exhausted');
}
~~~

Backoff tăng thời gian chờ giữa các lần thử và jitter giảm khả năng nhiều job cùng gọi lại API một lúc. Giới hạn số lần retry để không vượt thời gian thực thi của Apps Script.

Nếu API trả Retry-After, có thể dùng header đó theo contract của API và vẫn phải áp dụng giới hạn tổng thời gian.

### 6.4. Phân trang và giới hạn dữ liệu

Nếu API trả nhiều trang:
- Dùng page token hoặc cursor theo tài liệu API.
- Kiểm tra mỗi trang có schema đúng.
- Chống lặp record giữa các trang bằng business key.
- Ghi nhận số trang và tổng số dòng.
- Không commit watermark khi chưa đọc hết các trang.
- Nếu job không đủ thời gian, chia batch hoặc dùng orchestrator phù hợp.

Không giả định API trả đầy đủ dữ liệu trong một response.

## 7. Kiểm tra dữ liệu trước khi ghi

### 7.1. Kiểm tra khóa và kiểu

~~~javascript
function validateRows_(rows) {
  if (!Array.isArray(rows)) {
    throw new Error('Rows must be an array');
  }

  if (rows.length === 0) {
    throw new Error('Empty dataset; publish was stopped pending source confirmation');
  }

  const seenOrderIds = new Set();

  rows.forEach(function(row, index) {
    if (!Array.isArray(row) || row.length !== 5) {
      throw new Error('Invalid column count at row ' + (index + 1));
    }

    const orderId = String(row[0] || '').trim();

    if (!orderId) {
      throw new Error('Missing OrderID at row ' + (index + 1));
    }

    if (seenOrderIds.has(orderId)) {
      throw new Error('Duplicate OrderID: ' + orderId);
    }

    seenOrderIds.add(orderId);

    if (!(row[1] instanceof Date) || isNaN(row[1].getTime())) {
      throw new Error('Invalid OrderDate for ' + orderId);
    }

    if (!String(row[2] || '').trim()) {
      throw new Error('Missing CustomerID for ' + orderId);
    }

    if (!Number.isFinite(row[3]) || !Number.isFinite(row[4])) {
      throw new Error('Invalid numeric values for ' + orderId);
    }
  });
}
~~~

Quy tắc quantity dương và amount không âm cần thêm theo data contract nếu bảng chỉ chứa đơn bán thông thường. Nếu bảng bao gồm return/refund hoặc adjustment, phải phân biệt transaction type trước khi áp dụng rule.

### 7.2. Kiểm tra tính đầy đủ

Ngoài schema, có thể kiểm tra:
- Số dòng không thấp bất thường so với kỳ trước.
- Kỳ dữ liệu có đúng expected period không.
- Tất cả partition hoặc page đã được nhận.
- Tổng amount nằm trong tolerance.
- Không có duplicate business key.
- Source watermark đủ mới.
- Tỷ lệ null trong field quan trọng không vượt ngưỡng.

Ngưỡng cần được xác định theo nghiệp vụ. Không dùng một tỷ lệ phần trăm tùy tiện làm tiêu chuẩn cho mọi dataset.

### 7.3. Phân biệt dữ liệu rỗng hợp lệ và dữ liệu bị thiếu

Một ngày không có đơn có thể là kết quả hợp lệ. Nhưng API trả rows rỗng do lỗi filter hoặc thiếu quyền cũng có thể là lỗi. Hãy kiểm tra expected period, response metadata và trạng thái nguồn trước khi publish một bảng rỗng. Hàm validateRows_ trong ví dụ mặc định chặn dataset rỗng; chỉ thay đổi quy tắc này khi API có metadata xác nhận kỳ đó thực sự không có giao dịch và owner đã duyệt hành vi output rỗng.

## 8. Ghi staging theo batch

### 8.1. Ghi theo lô

Ghi nhiều ô bằng một lần setValues thường hiệu quả hơn ghi từng ô. Ví dụ:

~~~javascript
function getOrCreateSheet_(spreadsheet, name) {
  return spreadsheet.getSheetByName(name)
    || spreadsheet.insertSheet(name);
}

function writeDataset_(sheet, rows) {
  const headers = [
    'OrderID',
    'OrderDate',
    'CustomerID',
    'Quantity',
    'NetAmount'
  ];

  sheet.clearContents();
  sheet.getRange(1, 1, 1, headers.length).setValues([headers]);

  const batchSize = 5000;

  for (let offset = 0; offset < rows.length; offset += batchSize) {
    const batch = rows.slice(offset, offset + batchSize);
    sheet.getRange(
      offset + 2,
      1,
      batch.length,
      headers.length
    ).setValues(batch);
  }

  SpreadsheetApp.flush();
}
~~~

Batch size 5.000 là giá trị minh họa, cần thử với kích thước dữ liệu và giới hạn thực tế. Với dữ liệu lớn, tránh giữ toàn bộ payload và nhiều bản sao trong bộ nhớ cùng lúc.

### 8.2. Vì sao staging được ghi trước?

Nếu ghi trực tiếp vào sheet Sales, lỗi giữa chừng có thể để lại một phần dữ liệu mới. Staging cho phép kiểm tra trước và giữ bảng publish nguyên trạng khi fetch hoặc validation thất bại.

### 8.3. Kiểm tra staging

~~~javascript
function validateSheetRowCount_(sheet, expectedRows) {
  const actualRows = Math.max(sheet.getLastRow() - 1, 0);

  if (actualRows !== expectedRows) {
    throw new Error(
      'Staging row count mismatch. Expected '
      + expectedRows + ', got ' + actualRows
    );
  }
}
~~~

Với bảng có header một dòng, getLastRow trừ đi một để lấy số dòng dữ liệu. Nếu sheet có ghi chú hoặc công thức bên dưới vùng dữ liệu, phải dùng một vùng dữ liệu được xác định rõ thay vì phụ thuộc getLastRow đơn giản.

## 9. Sao lưu và publish có kiểm soát

### 9.1. Backup trước khi thay thế

Với sheet output dạng bảng dữ liệu, có thể sao chép sheet hiện tại trước khi publish:

~~~javascript
function createSheetBackup_(spreadsheet, outputSheet, runId) {
  const timestamp = Utilities.formatDate(
    new Date(),
    Session.getScriptTimeZone(),
    'yyyyMMdd_HHmmss'
  );

  const backupName = CONFIG.backupPrefix
    + timestamp + '_' + runId.substring(0, 8);

  return outputSheet.copyTo(spreadsheet).setName(backupName);
}
~~~

Backup nằm trong cùng spreadsheet nên có cùng phạm vi chia sẻ và không bảo vệ được trước mọi sự cố xóa hoặc mất quyền đối với toàn bộ file. Với yêu cầu disaster recovery, cần thêm bản sao workbook ở vị trí được quản trị độc lập, có retention và quyền riêng.

### 9.2. Thay dữ liệu output

~~~javascript
function replaceOutputFromStaging_(outputSheet, stagingSheet) {
  const values = stagingSheet.getDataRange().getValues();

  if (!values.length || !values[0].length) {
    throw new Error('Staging is empty; publish was stopped');
  }

  outputSheet.clearContents();
  outputSheet.getRange(
    1,
    1,
    values.length,
    values[0].length
  ).setValues(values);

  SpreadsheetApp.flush();
}
~~~

Ví dụ này giả định output là sheet dữ liệu được thay toàn bộ. Nếu workbook có công thức, formatting, named range hoặc người dùng nhập liệu trong cùng sheet, không nên clearContents rồi ghi đè mà không thiết kế riêng vùng dữ liệu và restore.

### 9.3. Kiểm tra sau publish

Sau khi ghi output:
- Kiểm tra số dòng.
- Kiểm tra header.
- Kiểm tra business key.
- So sánh tổng amount và quantity với staging.
- Kiểm tra Data As Of.
- Kiểm tra một số KPI mẫu.

Chỉ đánh dấu SUCCESS khi kiểm tra sau publish hoàn tất.

### 9.4. Giới hạn atomicity

Google Sheets không cung cấp transaction nhiều thao tác sheet như database transaction. Trong khoảng thời gian clear và ghi dữ liệu, người dùng có thể thấy output chưa hoàn chỉnh. Với dashboard trọng yếu, cân nhắc versioned dataset và cơ chế chuyển pointer sau khi phiên bản mới đã được xác nhận, hoặc dùng warehouse/BI platform có cơ chế publish phù hợp.

## 10. Phục hồi khi publish lỗi

### 10.1. Khôi phục sheet dữ liệu từ backup

~~~javascript
function restoreDataOnlySheet_(outputSheet, backupSheet) {
  const backupValues = backupSheet.getDataRange().getValues();

  outputSheet.clearContents();

  if (backupValues.length && backupValues[0].length) {
    outputSheet.getRange(
      1,
      1,
      backupValues.length,
      backupValues[0].length
    ).setValues(backupValues);
  }

  SpreadsheetApp.flush();
}
~~~

Hàm này phục hồi giá trị trong một sheet dữ liệu đơn giản. Nó không khôi phục đầy đủ mọi thuộc tính như protection, named ranges, chart, formatting hoặc công thức gốc nếu chỉ lấy getValues. Với workbook phức tạp, cần restore toàn bộ file snapshot hoặc dùng template/versioned deployment đã kiểm tra.

### 10.2. Luồng publish có rollback

~~~javascript
function publishWithRollback_(spreadsheet, stagingSheet, outputSheet, runId) {
  const backupSheet = createSheetBackup_(
    spreadsheet,
    outputSheet,
    runId
  );

  try {
    replaceOutputFromStaging_(outputSheet, stagingSheet);

    const expectedRows = Math.max(stagingSheet.getLastRow() - 1, 0);
    validateSheetRowCount_(outputSheet, expectedRows);

    return {
      backupSheetName: backupSheet.getName(),
      publishedRows: expectedRows
    };
  } catch (publishError) {
    try {
      restoreDataOnlySheet_(outputSheet, backupSheet);
    } catch (restoreError) {
      const recoveryError = new Error(
        'Publish failed and automatic restore also failed. Backup: '
        + backupSheet.getName()
        + '. Publish cause: ' + publishError.message
        + '. Restore cause: ' + restoreError.message
      );
      recoveryError.backupSheetName = backupSheet.getName();
      recoveryError.restoreFailed = true;
      throw recoveryError;
    }

    const rollbackError = new Error(
      'Publish failed; previous data restored from '
      + backupSheet.getName()
      + '. Cause: ' + publishError.message
    );
    rollbackError.backupSheetName = backupSheet.getName();
    rollbackError.rolledBack = true;
    throw rollbackError;
  }
}
~~~

Nếu việc phục hồi cũng thất bại, không được ghi ROLLED_BACK hoặc SUCCESS. Ghi trạng thái phục hồi thất bại, giữ backup và yêu cầu người vận hành kiểm tra.

Trong skeleton, lỗi publish được gắn cờ rolledBack khi restore hoàn tất; nếu restore cũng lỗi, error record giữ backup reference và trạng thái chung là FAILED. Run log lưu RowsFetched và BackupReference để người vận hành tìm lại snapshot. Nếu không lấy được lock, lần chạy bị skip và chỉ ghi execution log trong ví dụ này; cần monitor riêng nếu nghiệp vụ yêu cầu lưu cả các lần skip vào hệ thống log tập trung.

### 10.3. Không xóa backup ngay sau publish

Giữ backup theo retention được duyệt, ví dụ số phiên bản gần nhất hoặc số ngày phù hợp. Chỉ dọn bản cũ sau khi:
- Phiên bản mới đã qua validation.
- Có ít nhất một lần kiểm tra downstream.
- Backup còn lại đáp ứng retention.
- Owner chấp thuận quy tắc dọn dẹp.

## 11. Idempotency, watermark và checkpoint

### 11.1. Idempotency

Một job idempotent có thể chạy lại cùng input mà không làm kết quả sai hoặc tạo thêm bản ghi trùng. Với full snapshot, thay toàn bộ bảng output từ một staging đã kiểm tra thường dễ kiểm soát hơn append lặp lại.

Với incremental load, cần khóa nghiệp vụ và upsert/deduplicate theo quy tắc. Không dùng timestamp của lần chạy làm business key.

### 11.2. Watermark

Watermark cho biết nguồn đã được xử lý đến mốc nào, ví dụ updated_at hoặc source sequence. Chỉ commit watermark sau khi:
- Đã đọc đủ dữ liệu đến mốc đó.
- Đã ghi staging.
- Đã validation.
- Đã publish.
- Đã post-check thành công.

Nếu cập nhật watermark trước publish rồi job lỗi, lần sau có thể bỏ qua dữ liệu chưa được công bố.

### 11.3. Script Properties cho checkpoint

~~~javascript
function getLastSuccessfulRefresh_() {
  return PropertiesService.getScriptProperties()
    .getProperty('LAST_SUCCESSFUL_REFRESH_AT');
}

function commitSuccessfulRefresh_(timestamp) {
  PropertiesService.getScriptProperties()
    .setProperty('LAST_SUCCESSFUL_REFRESH_AT', timestamp);
}
~~~

Đây là timestamp hoàn tất gần nhất, không tự động là source watermark. Nếu API hỗ trợ cursor, lưu cursor nguồn riêng và chỉ commit sau khi publish thành công.

### 11.4. Incremental load và dữ liệu đến muộn

Nếu nguồn có thể cập nhật giao dịch cũ hoặc gửi event muộn, lấy dữ liệu theo updated_at với overlap window và deduplicate bằng key/version. Ví dụ đọc lại một khoảng gần đây để bắt correction, sau đó upsert theo OrderID và UpdatedAt. Cần quy định cách xử lý xóa, hủy và restatement.

### 11.5. Kiểm soát chạy lại

Ghi run ID, input watermark, output version và số dòng. Nếu một run đã publish thành công, chạy lại cùng batch nên cho kết quả tương đương. Không append lại dữ liệu mà không kiểm tra khóa.

## 12. Ghi log, theo dõi và thông báo

### 12.1. Run log

Một bảng log nên có:
- Run ID.
- Start time.
- End time.
- Status.
- Rows fetched.
- Rows published.
- Source watermark.
- Backup reference.
- Error category.
- Error message đã làm sạch.
- Script version hoặc release ID.

Không ghi token, secret, raw customer data hoặc payload nhạy cảm vào log.

### 12.2. Hàm ghi log

~~~javascript
function appendRunLog_(
  spreadsheet,
  runId,
  startedAt,
  status,
  rowsFetched,
  backupReference,
  errorMessage
) {
  const sheet = getOrCreateSheet_(
    spreadsheet,
    CONFIG.runLogSheet
  );

  if (sheet.getLastRow() === 0) {
    sheet.appendRow([
      'RunID',
      'StartedAt',
      'EndedAt',
      'Status',
      'RowsFetched',
      'BackupReference',
      'ErrorMessage'
    ]);
  }

  sheet.appendRow([
    runId,
    startedAt,
    new Date(),
    status,
    rowsFetched,
    backupReference || '',
    errorMessage || ''
  ]);
}
~~~

appendRow phù hợp khi chỉ ghi một dòng log mỗi lần chạy. Với log khối lượng lớn, dùng ghi theo batch và chính sách retention riêng.

### 12.3. Execution log

Dùng console.log, console.warn hoặc console.error để ghi thông tin chẩn đoán trong Apps Script execution logs. Log trong workbook hỗ trợ người dùng nghiệp vụ; execution log hỗ trợ người vận hành kỹ thuật. Hai nơi phục vụ hai mục đích khác nhau.

### 12.4. Cảnh báo lỗi

~~~javascript
function notifyFailure_(runId, errorMessage) {
  const props = PropertiesService.getScriptProperties();
  const recipient = props.getProperty(CONFIG.alertEmailProperty);

  if (!recipient) {
    console.warn('No BI alert recipient configured');
    return;
  }

  MailApp.sendEmail({
    to: recipient,
    subject: '[BI refresh failed] ' + runId,
    body: 'Scheduled refresh failed.\n'
      + 'Run ID: ' + runId + '\n'
      + 'Error: ' + errorMessage
  });
}
~~~

Chỉ gửi thông tin cần thiết. Không đưa dữ liệu khách hàng, access token hoặc toàn bộ response body vào email. Có thể giới hạn tần suất cảnh báo và gửi thông báo khôi phục riêng để tránh spam.

## 13. Hàm điều phối hoàn chỉnh

Đoạn dưới kết nối các helper đã trình bày. Đây là skeleton cần điều chỉnh theo endpoint, schema, dung lượng và policy của môi trường thực tế:

~~~javascript
function runScheduledRefresh() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(5000)) {
    console.warn('SKIPPED_LOCK: refresh already running');
    return;
  }

  const runId = Utilities.getUuid();
  const startedAt = new Date();
  let spreadsheet = null;
  let status = 'FAILED';
  let rowCount = 0;
  let backupReference = '';
  let errorMessage = '';

  try {
    const props = PropertiesService.getScriptProperties();
    const spreadsheetId = props.getProperty(
      CONFIG.spreadsheetIdProperty
    );

    if (!spreadsheetId) {
      throw new Error('SPREADSHEET_ID is not configured');
    }

    spreadsheet = SpreadsheetApp.openById(spreadsheetId);

    const rows = fetchRowsWithRetry_();
    rowCount = rows.length;

    validateRows_(rows);

    const staging = getOrCreateSheet_(
      spreadsheet,
      CONFIG.stagingSheet
    );

    writeDataset_(staging, rows);
    validateSheetRowCount_(staging, rows.length);

    const output = getOrCreateSheet_(
      spreadsheet,
      CONFIG.outputSheet
    );

    const publishResult = publishWithRollback_(
      spreadsheet,
      staging,
      output,
      runId
    );
    backupReference = publishResult.backupSheetName;

    validateSheetRowCount_(output, rows.length);

    commitSuccessfulRefresh_(new Date().toISOString());
    status = 'SUCCESS';
  } catch (error) {
    status = error.rolledBack ? 'ROLLED_BACK' : 'FAILED';
    backupReference = error.backupSheetName || backupReference;
    errorMessage = String(error.message || error).slice(0, 500);

    console.error(
      'Refresh failed. Run ID: ' + runId
      + '. Error: ' + errorMessage
    );

    try {
      notifyFailure_(runId, errorMessage);
    } catch (notificationError) {
      console.error(
        'Failure notification also failed: '
        + notificationError.message
      );
    }

    throw error;
  } finally {
    if (spreadsheet) {
      try {
        appendRunLog_(
          spreadsheet,
          runId,
          startedAt,
          status,
          rowCount,
          backupReference,
          errorMessage
        );
      } catch (logError) {
        console.error(
          'Could not append run log: ' + logError.message
        );
      }
    }

    lock.releaseLock();
  }
}
~~~

Lưu ý: nếu publish đã thành công nhưng cập nhật checkpoint hoặc ghi run log thất bại, dữ liệu vẫn có thể đã được cập nhật. Vì vậy, trạng thái FAILED không tự động có nghĩa output vẫn là bản cũ. Trước khi retry, kiểm tra output, watermark và backup reference để tránh xử lý trùng hoặc ghi đè sai. Run log trong ví dụ là bản tối thiểu; môi trường thật nên bổ sung RowsPublished, SourceWatermark, ErrorCategory và ScriptVersion. Trong môi trường yêu cầu audit nghiêm ngặt, nên ghi trạng thái vào kho vận hành độc lập.

## 14. Phân loại lỗi và cách phục hồi

### 14.1. Ma trận lỗi

| Lỗi | Có retry? | Output hiện tại | Hành động |
|---|---|---|---|
| API timeout/429/5xx | Có, giới hạn | Giữ nguyên | Retry, sau đó cảnh báo |
| 401/403 | Không tự retry | Giữ nguyên | Sửa credential/quyền |
| Thiếu field bắt buộc | Không | Giữ nguyên | Dừng và xác nhận schema |
| Duplicate business key | Không | Giữ nguyên | Điều tra nguồn/deduplicate theo rule |
| Staging write failure | Chỉ retry nếu nguyên nhân tạm thời | Giữ nguyên | Kiểm tra quota/quyền |
| Publish failure | Không lặp mù quáng | Phục hồi từ backup nếu có thể | Verify restore và báo owner |
| Post-publish validation fail | Không | Rollback | Kiểm tra dữ liệu và code |
| Restore cũng thất bại | Không | Trạng thái output chưa xác nhận | Dừng job, giữ backup/staging và xử lý thủ công |
| Log/notification failure | Không ảnh hưởng trực tiếp dữ liệu | Có thể đã publish | Tạo cảnh báo vận hành riêng |

### 14.2. Phân biệt retry và replay

- Retry: thử lại một thao tác thất bại, ví dụ gọi API do lỗi mạng.
- Replay: xử lý lại một batch hoặc khoảng dữ liệu đã xác định.
- Backfill: nạp bù khoảng dữ liệu lịch sử còn thiếu.
- Rollback: đưa output về phiên bản trước.
- Restore: khôi phục từ bản backup.

Mỗi hành động cần run ID và phạm vi rõ để tránh nạp trùng hoặc ghi đè dữ liệu mới hơn.

### 14.3. Khi không thể rollback tự động

Nếu backup không tồn tại, bị lỗi hoặc restore thất bại:
1. Dừng các lần publish tiếp theo.
2. Giữ nguyên staging và log.
3. Không xóa các backup còn lại.
4. Xác định thời điểm output bắt đầu sai.
5. Chọn bản sao hợp lệ gần nhất.
6. Restore vào bản thử nghiệm.
7. Đối soát dữ liệu.
8. Chỉ thay production sau khi owner phê duyệt.

## 15. Thử phục hồi trong môi trường kiểm thử

### 15.1. Không thử lỗi trên bảng production

Tạo một bản sao workbook hoặc project test với dữ liệu giả lập. Dùng endpoint mock hoặc hàm trả payload kiểm thử. Không chủ động làm hỏng production để chứng minh rollback.

### 15.2. Kịch bản kiểm thử

| Kịch bản | Cách tạo tình huống | Kết quả mong đợi |
|---|---|---|
| API thành công | Payload hợp lệ | Staging và output có số dòng đúng |
| API 429/500 | Mock status tạm thời | Retry có giới hạn |
| API 401 | Token test không hợp lệ | Dừng, không retry vô hạn |
| Thiếu field | Payload thiếu OrderID | Validation fail, output cũ giữ nguyên |
| Duplicate ID | Hai dòng cùng OrderID | Dừng trước publish |
| Dữ liệu rỗng | Payload rows rỗng | Áp dụng policy empty dataset, không tự xóa output |
| Staging write lỗi | Mô phỏng quyền hoặc range sai | Output cũ không đổi |
| Publish lỗi | Mô phỏng lỗi sau khi backup | Restore từ backup |
| Chạy chồng | Khởi chạy hai lần gần nhau | Một lần lấy lock, lần kia bị bỏ qua |
| Trigger trùng | Cài trigger nhiều lần | Cuối cùng chỉ còn trigger mong muốn |
| Log lỗi | Không ghi được RunLog | Output status vẫn được kiểm tra độc lập |
| Chạy lại cùng batch | Chạy lại cùng input | Không tạo duplicate |

### 15.3. Tiêu chí PASS

- Output cũ được giữ khi fetch hoặc validation fail.
- Backup được tạo trước publish.
- Publish lỗi có thể phục hồi đúng bản trước.
- Số dòng và tổng tiền sau restore khớp backup.
- Retry không vượt giới hạn.
- Không có trigger trùng.
- Lock ngăn hai lần ghi đồng thời.
- Watermark chỉ tiến lên sau publish và post-check.
- Log có thể truy vết run ID.
- Không lộ secret hoặc dữ liệu nhạy cảm.

### 15.4. Ghi biên bản restore drill

Ghi:
- Test ID.
- Workbook/project test.
- Script version.
- Kịch bản.
- Backup reference.
- Run ID.
- Thời gian bắt đầu/kết thúc.
- Kết quả trước và sau restore.
- Row count và aggregate checks.
- Kết quả lock/retry/trigger.
- Lỗi còn tồn tại.
- Người thực hiện và người review.

## 16. Bảo mật, quyền và giới hạn nền tảng

### 16.1. Quyền thực thi

Trigger dùng quyền của người tạo trigger. Kiểm tra quyền đối với:
- Google Sheets.
- API endpoint.
- Drive files nếu dùng backup file.
- Email service nếu gửi cảnh báo.
- Các dịch vụ Google Workspace khác.

Khi đổi owner hoặc tài khoản bị thu hồi quyền, phải cài lại trigger bằng danh tính vận hành được phê duyệt và test end-to-end.

### 16.2. Secret management

- Không hardcode token trong script.
- Không ghi secret vào sheet.
- Không log Authorization header.
- Giới hạn người chỉnh sửa project.
- Rotate token khi hết hạn hoặc có dấu hiệu lộ.
- Xem xét secret manager chuyên dụng cho hệ thống trọng yếu.

### 16.3. Quotas và runtime

Apps Script có quota theo dịch vụ và loại tài khoản; giới hạn có thể thay đổi. Một job có thể thất bại do thời gian thực thi, số lần gọi URL Fetch, email, trigger hoặc dung lượng dịch vụ.

Trước khi thiết kế lịch:
- Kiểm tra trang quotas hiện hành của Apps Script.
- Đo runtime với dữ liệu lớn nhất dự kiến.
- Giảm số lần gọi service.
- Ghi dữ liệu theo batch.
- Giới hạn retry.
- Chia nhỏ công việc hoặc chuyển sang nền tảng khác khi vượt ngưỡng.

Không xây SLA quan trọng dựa trên giả định quota không bao giờ thay đổi.

### 16.4. Privacy và audit

Chỉ lấy trường cần thiết, hạn chế quyền editor, dùng dữ liệu giả lập khi test và đặt retention cho backup/log. Nếu log lưu customer ID, chỉ dùng khóa giả danh khi đủ cho điều tra.

### 16.5. Khác biệt với Excel và Power Query

Apps Script chạy trong hệ sinh thái Google Apps Script/Workspace. Nó có thể ghi dữ liệu vào Google Sheets và gọi API được cấp quyền. Nó không chạy M code, không trực tiếp làm mới truy vấn Power Query trong một workbook Excel trên máy tính và không tự thay thế lịch refresh của Power BI Service.

Nếu dự án dùng Excel/Power BI, chọn cơ chế automation phù hợp với nền tảng đó, chẳng hạn quy trình refresh được hỗ trợ bởi Excel/Power BI hoặc orchestration được tổ chức quản trị. Không đặt Apps Script vào giữa chỉ vì muốn dùng JavaScript.

## 17. Runbook vận hành hằng ngày

### 17.1. Trước giờ chạy

- Kiểm tra API availability và quyền.
- Xác nhận token chưa hết hạn.
- Xác nhận workbook còn dung lượng và quyền ghi.
- Xác nhận trigger đang tồn tại.
- Kiểm tra lần chạy thành công gần nhất.

### 17.2. Sau giờ chạy

- Kiểm tra status SUCCESS.
- Kiểm tra RowsPublished và Data As Of.
- Kiểm tra freshness.
- Đối soát số dòng và tổng tiền.
- Kiểm tra dashboard downstream.
- Xử lý cảnh báo nếu có.

### 17.3. Khi job thất bại

1. Lấy Run ID.
2. Xem error category và execution log.
3. Xác định lỗi tạm thời hay lỗi cố định.
4. Xác nhận output hiện tại có còn là bản hợp lệ không.
5. Kiểm tra backup và staging.
6. Chỉ retry khi nguyên nhân cho phép.
7. Nếu cần replay/backfill, ghi phạm vi và khóa chống trùng.
8. Đối soát sau khi chạy lại.
9. Ghi resolution note và owner.

### 17.4. Khi thay đổi script

- Review code và config.
- Chạy test với payload mẫu.
- Thử các failure scenario.
- Kiểm tra trigger.
- Ghi version/release ID.
- Có backup trước lần publish đầu tiên.
- Theo dõi ít nhất một chu kỳ vận hành sau thay đổi.

## 18. Checklist nghiệm thu

### Thiết kế

- [ ] Tác vụ phù hợp với Apps Script và quy mô dữ liệu.
- [ ] Trigger có lịch và timezone rõ.
- [ ] Owner tài khoản thực thi được xác định.
- [ ] Có staging, output, backup và run log.
- [ ] Có data contract và expected period.

### Reliability

- [ ] Trigger không bị tạo trùng.
- [ ] Có LockService.
- [ ] Retry chỉ áp dụng lỗi tạm thời và có giới hạn.
- [ ] Schema và business validation chạy trước publish.
- [ ] Có backup trước khi thay output.
- [ ] Có rollback và restore procedure.
- [ ] Watermark commit sau post-publish validation.
- [ ] Job chạy lại không tạo duplicate.

### Observability

- [ ] Run ID và status được ghi.
- [ ] Error category và message được làm sạch.
- [ ] Có cảnh báo cho owner.
- [ ] Log không chứa secret/PII không cần thiết.
- [ ] Có cách phát hiện trigger bị bỏ qua hoặc job stale.

### Recovery test

- [ ] Có test API transient và permanent failure.
- [ ] Có test schema/duplicate/empty dataset.
- [ ] Có test publish failure và restore.
- [ ] Có test lock và duplicate trigger.
- [ ] Row count và totals sau restore khớp.
- [ ] Có biên bản và người review.

## 19. Bài tập thực hành

Dùng tình huống Sales API cập nhật Google Sheets lúc 06:00 ICT.

### Bài 1 — Chọn kiến trúc

Vẽ luồng từ API đến dashboard, có staging, validation, backup và run log. Nêu thành phần nào thuộc Apps Script và thành phần nào thuộc BI platform.

### Bài 2 — Cài trigger

Viết hàm cài time-driven trigger chạy hằng ngày trong timezone Asia/Ho_Chi_Minh. Giải thích cách tránh trigger trùng và giới hạn về thời điểm chạy chính xác.

### Bài 3 — Phân loại lỗi API

Phân loại các status 429, 500, 401 và 400. Chỉ ra lỗi nào retry, lỗi nào cần dừng để xử lý cấu hình.

### Bài 4 — Kiểm tra dữ liệu

Thiết kế validation cho OrderID, OrderDate, CustomerID, Quantity và NetAmount. Nêu cách xử lý duplicate và payload rỗng.

### Bài 5 — Thiết kế rollback

Mô tả cách backup sheet Sales, publish từ Sales_Staging và phục hồi khi lỗi xảy ra giữa chừng. Nêu giới hạn của sheet-level backup.

### Bài 6 — Watermark

Giải thích vì sao không cập nhật watermark ngay sau khi fetch API. Xác định thời điểm commit hợp lý.

### Bài 7 — Restore drill

Thiết kế ít nhất bốn kịch bản kiểm thử, gồm một lỗi API, một lỗi schema, một lỗi publish và một tình huống chạy chồng.

### Bài 8 — Runbook

Viết checklist người vận hành cần thực hiện sau một lần refresh thất bại, gồm Run ID, log, backup, retry/replay và đối soát.

## 20. Gợi ý tự đối chiếu

### Bài 1

Luồng gồm time-driven trigger, lock, API fetch, schema validation, staging, business checks, backup, publish, post-check, watermark commit và run log/alert. Apps Script điều phối tác vụ Google Workspace; dashboard và semantic model thuộc nền tảng BI sử dụng dữ liệu.

### Bài 2

Dùng ScriptApp.newTrigger(handler).timeBased().everyDays(1).atHour(6).inTimezone('Asia/Ho_Chi_Minh').create(). Trước hoặc sau khi tạo trigger mới, rà soát trigger cùng handler và xóa bản trùng. atHour(6) là khung giờ được sắp lịch, không bảo đảm đúng giây.

### Bài 3

- 429: retry có backoff, tôn trọng Retry-After nếu API cung cấp.
- 500: retry giới hạn.
- 401: dừng và sửa token.
- 400: dừng và kiểm tra request/schema đầu vào.

### Bài 4

Kiểm tra OrderID và CustomerID không rỗng; OrderID duy nhất ở grain order; OrderDate parse được; Quantity và NetAmount là số hữu hạn. Payload rỗng cần so với expected period và source metadata; không tự xóa bảng output nếu chưa xác nhận đó là kỳ không có giao dịch.

### Bài 5

Tạo backup trước khi thay output; ghi staging; kiểm tra; thay output; kiểm tra số dòng và tổng; nếu lỗi thì phục hồi từ backup. Sheet-level copy/restore chỉ đủ cho bảng dữ liệu đơn giản, không thay thế full workbook backup khi có formula, chart, protection hoặc cấu trúc phức tạp.

### Bài 6

Nếu commit watermark ngay sau fetch rồi publish lỗi, lần chạy sau có thể bỏ qua các dòng chưa được công bố. Commit sau publish và post-check thành công; với API incremental, lưu source cursor riêng và bảo đảm reprocess/overlap an toàn.

### Bài 7

Ví dụ:
- API 500: retry có giới hạn, output cũ giữ nguyên.
- Thiếu OrderID: validation fail trước publish.
- Publish ghi thiếu dòng: post-check fail, restore backup và đối soát.
- Hai lần chạy đồng thời: một lần lấy lock, lần còn lại bị skip và được giám sát.

### Bài 8

Lấy Run ID, xem execution log và run log, xác định error category, kiểm tra output và Data As Of, giữ staging/backup, retry nếu lỗi tạm thời, sửa nguồn/config nếu lỗi cố định, replay/backfill theo phạm vi có khóa chống trùng, đối soát số dòng và tổng tiền, ghi resolution note và đóng lỗi sau khi owner xác nhận.

## Ghi nhớ để áp dụng

Apps Script phù hợp để tự động hóa tác vụ Google Sheets có phạm vi và dung lượng phù hợp. Trigger theo thời gian cần timezone, owner và quản lý bản trùng; thời điểm chạy không được bảo đảm chính xác từng giây. LockService ngăn chạy chồng, còn idempotency bảo vệ khi job chạy lại.

Một lần refresh đáng tin cần fetch có retry giới hạn, kiểm tra schema và business rules, ghi staging, backup output, publish, post-check rồi mới commit watermark. Log phải có run ID và trạng thái; secret không được ghi vào code hoặc log. Khi publish lỗi, phải biết bản nào đang được dùng và có thể phục hồi đến đâu.

Hãy thử các kịch bản API lỗi, schema thay đổi, payload rỗng, duplicate, publish thất bại và chạy chồng trong môi trường kiểm thử. Đối soát sau restore và lưu biên bản. Nếu dữ liệu hoặc yêu cầu SLA vượt khả năng Apps Script, chuyển tác vụ sang nền tảng orchestration phù hợp.

Trước khi bật trigger production, hãy xác nhận: **tác vụ có đúng phạm vi Apps Script không? trigger có đúng owner và timezone không? chạy đồng thời có bị chặn không? dữ liệu có được validate trước publish không? backup có thể phục hồi không? watermark chỉ tiến sau khi kiểm tra thành công không? log và cảnh báo có đủ để vận hành không?**
