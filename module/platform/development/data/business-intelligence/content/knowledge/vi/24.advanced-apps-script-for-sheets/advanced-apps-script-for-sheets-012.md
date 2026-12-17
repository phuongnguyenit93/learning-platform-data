# Thử dữ liệu sai kiểu, khóa trùng và bản ghi bị sửa giữa hai lần chạy

## 1. Kiểm thử dữ liệu thật sự phải thử điều gì?

Một quy trình kiểm tra Google Sheets chạy thành công và tạo ra báo cáo không có nghĩa dữ liệu đã an toàn. Cột doanh thu có thể chứa chuỗi `"1.200.000"` thay vì số; hai bản ghi có thể dùng cùng một mã đơn; một dòng đã được kiểm tra buổi sáng có thể bị sửa trước lần chạy buổi chiều. Nếu script chỉ đếm số dòng hoặc chỉ kiểm tra ô trống, các vấn đề này có thể lọt qua.

Trong module **BUSINESS_INTELLIGENCE**, Apps Script thường được dùng để xác thực nguồn, ghi ngoại lệ và điều phối cập nhật báo cáo. Để quy trình đáng tin, cần kiểm thử ít nhất ba nhóm:

1. **Dữ liệu sai kiểu hoặc sai miền giá trị:** ngày ở dạng text, doanh thu là text, số âm ngoài chính sách, trạng thái lạ.
2. **Khóa trùng hoặc thiếu:** mã định danh dòng bị lặp, khóa nghiệp vụ bị lặp, mã rỗng hoặc không còn duy nhất sau khi nạp.
3. **Bản ghi thay đổi giữa hai lần chạy:** giá trị của một dòng đã kiểm tra bị sửa, dòng mới xuất hiện hoặc dòng cũ biến mất.

Ba nhóm có liên hệ nhưng trả lời các câu hỏi khác nhau. Validation cho biết **dòng hiện tại có hợp lệ không**; kiểm tra khóa cho biết **dòng có nhận diện được duy nhất không**; so sánh snapshot cho biết **dòng đã thay đổi so với lần kiểm tra trước không**. Một bản ghi có thể vừa CHANGED vừa INVALID_REVENUE_TYPE.

Sau bài học, bạn có thể thiết kế dữ liệu thử, phân biệt khóa dòng và khóa nghiệp vụ, tạo fingerprint cho bản ghi, so sánh hai snapshot bằng Apps Script, phát hiện ADDED/CHANGED/DELETED và vận hành kiểm thử mà không vô tình ghi đè dữ liệu nguồn.

## 2. Phân biệt grain, khóa dòng và khóa nghiệp vụ

Trước khi đánh dấu trùng, hãy xác định **grain**: một hàng trong bảng đại diện cho điều gì?

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Grain** | Mức chi tiết của một hàng | Một hàng tương ứng một đơn hàng đã ghi nhận. |
| **RecordID** | Khóa kỹ thuật ổn định nhận diện hàng qua các lần chạy | `R001`; không đổi khi doanh thu hoặc trạng thái của hàng thay đổi. |
| **Business key** | Khóa nghiệp vụ dùng để nhận diện thực thể theo quy tắc kinh doanh | `OrderID = O101`; trong bảng một hàng/một đơn, OrderID phải duy nhất. |
| **Composite key** | Khóa gồm nhiều trường khi một trường đơn lẻ không đủ duy nhất | `OrderID + LineID` nếu mỗi hàng là một dòng sản phẩm trong đơn. |

**Không được mặc định OrderID luôn phải duy nhất.** Nếu bảng có grain một dòng cho mỗi đơn, OrderID trùng là bất thường. Nếu bảng có grain một dòng cho mỗi sản phẩm, nhiều hàng cùng OrderID là hợp lệ; khi đó cần khóa dòng như LineID hoặc cặp OrderID + LineID.

RecordID dùng để theo dõi thay đổi nên **ổn định và không tái sử dụng**. Nếu dùng số thứ tự hàng làm RecordID, chèn hoặc sắp xếp hàng có thể khiến script tưởng bản ghi cũ đã bị sửa và bản ghi khác bị xóa. Hãy cấp mã bất biến ở nguồn, hoặc dùng khóa ghép được định nghĩa rõ và bảo đảm không thay đổi.

## 3. Bộ dữ liệu sạch làm baseline

Tạo spreadsheet có sheet **Data**, hàng đầu là các header theo đúng thứ tự:

`RecordID | OrderID | OrderDate | Region | RevenueVND | Status`

Nhập tám bản ghi giả định sau. Mỗi hàng là **một đơn hàng**, nên cả RecordID và OrderID phải duy nhất. OrderDate là Date thật của Google Sheets, RevenueVND là Number theo VND, các mã và Status là Text. Múi giờ nghiệp vụ là **Asia/Ho_Chi_Minh**.

| RecordID | OrderID | OrderDate | Region | RevenueVND | Status |
|---|---|---|---|---:|---|
| R001 | O101 | 2026-06-01 | BAC | 1.200.000 | PAID |
| R002 | O102 | 2026-06-01 | BAC | 800.000 | PAID |
| R003 | O103 | 2026-06-02 | NAM | 1.000.000 | PAID |
| R004 | O104 | 2026-06-02 | NAM | 600.000 | PAID |
| R005 | O105 | 2026-06-03 | BAC | 900.000 | PAID |
| R006 | O106 | 2026-06-03 | BAC | 700.000 | PAID |
| R007 | O107 | 2026-06-04 | NAM | 1.400.000 | PAID |
| R008 | O108 | 2026-06-04 | NAM | 400.000 | PAID |
| **Tổng** | **8 đơn** | | | **7.000.000** | **8 PAID** |

Đây là dữ liệu sạch để tạo **baseline lần chạy đầu tiên**. Ghi lại tổng doanh thu **7.000.000 VND**, số dòng **8**, số RecordID duy nhất **8**, số OrderID duy nhất **8**.

### 3.1. Các sheet do quy trình tạo

Trong cùng spreadsheet, dành riêng hai sheet đầu ra:

- **AuditResults:** kết quả của lần chạy hiện tại; mỗi bản ghi có ChangeType, các lỗi validation, fingerprint cũ/mới và số dòng nguồn.
- **AuditSnapshot:** lịch sử snapshot theo từng RunID; script đọc snapshot hoàn tất gần nhất và nối thêm snapshot mới để giữ dấu vết các lần chạy.

Hai sheet này do script quản lý. Không đặt dữ liệu thủ công hoặc ghi chú cần giữ trong đó. AuditResults giữ kết quả mới nhất; AuditSnapshot lưu các nhóm fingerprint theo RunID và dùng nhóm COMPLETE gần nhất làm baseline. Vì snapshot là append-only, cần có chính sách lưu trữ/archiving nếu chạy thường xuyên trong thời gian dài.

## 4. Tạo các ca dữ liệu sai kiểu và sai quy tắc

Các ca sau được thử **riêng trên bản sao baseline**. Khôi phục bản sạch trước khi thử ca tiếp theo để biết kết quả do thay đổi nào. Không cộng dồn mọi lỗi vào một lượt thử nếu mục tiêu là xác định chính xác từng quy tắc.

| Ca | Thay đổi trên một bản sao | Kết quả validation kỳ vọng |
|---|---|---|
| **D01 — Ngày là text** | Đổi OrderDate của R004 thành chuỗi `"2026-06-02"` | `INVALID_ORDER_DATE` nếu giá trị đọc về là String thay vì Date. |
| **D02 — Doanh thu là text** | Đổi RevenueVND của R005 thành chuỗi `"900000"` | `INVALID_REVENUE_TYPE`; không tự ép chuỗi thành số trong bước kiểm tra. |
| **D03 — Doanh thu âm** | Đổi RevenueVND của R006 thành `-700000` | `NEGATIVE_REVENUE`; cần đối chiếu chính sách hoàn/điều chỉnh. |
| **D04 — Status lạ** | Đổi Status của R007 thành `PAID_OK` | `UNKNOWN_STATUS`; không đoán đó là PAID. |
| **D05 — Thiếu vùng** | Xóa Region của R008 | `MISSING_REGION`. |
| **D06 — Thiếu RecordID** | Xóa RecordID trên một dòng | `MISSING_RECORD_ID`; không thể theo dõi hàng này qua snapshot. |
| **D07 — Thiếu OrderID** | Xóa OrderID trên một dòng | `MISSING_ORDER_ID`. |

Một chuỗi trông giống ngày hoặc số vẫn là **text** nếu Sheets lưu nó dưới dạng văn bản. Định dạng hiển thị của ô không đủ để chứng minh kiểu dữ liệu bên trong. Apps Script cần kiểm tra giá trị trả về từ `getValues()`:

- Date hợp lệ: `value instanceof Date` và `!Number.isNaN(value.getTime())`.
- Số hợp lệ: `typeof value === 'number'` và `Number.isFinite(value)`.
- Text: `typeof value === 'string'`; cần trim và kiểm tra theo quy tắc trường.

Không tự động chuyển `"900000"` thành số trong hàm audit. Nếu cần chuẩn hóa, hãy làm trong bước staging có log giá trị gốc, giá trị sau chuyển và trạng thái chuyển đổi; validation phải có thể báo nguồn sai kiểu.

## 5. Kiểm thử khóa trùng và trường hợp không thể theo dõi

Khóa trùng cần chia thành hai trường hợp:

| Ca | Thay đổi | Kết quả |
|---|---|---|
| **K01 — Trùng OrderID** | Thêm R009 với OrderID = O102, RecordID mới | Hai dòng có OrderID O102 đều được gắn `DUPLICATE_ORDER_ID`; RecordID vẫn có thể dùng để so sánh từng hàng. |
| **K02 — Trùng RecordID** | Sao chép một dòng nhưng giữ RecordID = R003 | Các hàng mang R003 đều gắn `DUPLICATE_RECORD_ID`; không thể xác định fingerprint nào đại diện cho R003. |
| **K03 — RecordID trống** | Xóa RecordID trên một dòng | Gắn `MISSING_RECORD_ID`; dòng đó không thể được đối chiếu an toàn giữa hai lần chạy. |
| **K04 — ID được tái sử dụng** | Xóa R004 rồi tạo một giao dịch khác nhưng vẫn gán R004 | Snapshot có thể hiểu nhầm đây là R004 cũ bị sửa; cần cấm tái sử dụng ID hoặc dùng ID mới. |

Trong ví dụ một hàng/một đơn, OrderID là business key duy nhất. Nếu phát hiện trùng, cần xác minh nguồn nạp lặp, đơn bị ghi hai lần hay grain đã thay đổi. **Không xóa tự động một trong hai dòng** vì script không thể tự quyết định dòng nào là bản đúng.

RecordID trùng nghiêm trọng hơn đối với so sánh snapshot: một khóa kỹ thuật đang đại diện cho nhiều hàng. Mã mẫu ở phần sau sẽ gắn `AMBIGUOUS_ID` và **giữ snapshot cũ của ID đó**, không ghi đè fingerprint bằng một trong các hàng trùng. Sau khi dữ liệu được sửa để RecordID duy nhất, lần chạy tiếp theo mới so sánh được một cách rõ ràng.

Nếu một ID bị trùng mới xuất hiện và chưa có trong snapshot, script không tạo snapshot cho ID đó. Khi sửa trùng và chỉ còn một hàng, hàng đó sẽ được xem là ADDED vì trước đó chưa có fingerprint đáng tin.

## 6. So sánh hai lần chạy bằng fingerprint

Để biết một bản ghi đã đổi hay chưa, cần một **dấu vân tay dữ liệu** (*fingerprint*). Với mỗi RecordID duy nhất, lấy các trường cần theo dõi, chuẩn hóa kiểu biểu diễn, nối thành một chuỗi JSON ổn định rồi tính SHA-256. Lưu fingerprint của lần chạy trước vào AuditSnapshot; lần chạy tiếp theo tính lại và so sánh.

| Kết quả so sánh | Điều kiện | Ý nghĩa |
|---|---|---|
| **BASELINE** | Chưa có snapshot trước | Ghi nhận trạng thái đầu tiên. |
| **ADDED** | RecordID hiện tại chưa có trong snapshot | Bản ghi mới xuất hiện. |
| **UNCHANGED** | RecordID có ở cả hai lần, fingerprint giống nhau | Các trường được theo dõi không đổi. |
| **CHANGED** | RecordID có ở cả hai lần, fingerprint khác nhau | Ít nhất một trường được theo dõi đã thay đổi. |
| **DELETED** | RecordID có ở snapshot trước nhưng không có trong nguồn hiện tại | Bản ghi đã biến mất khỏi tập dữ liệu đang kiểm tra. |
| **AMBIGUOUS_ID** | RecordID xuất hiện nhiều lần trong nguồn hiện tại | Không thể gán duy nhất fingerprint cho ID đó. |
| **UNTRACKED** | RecordID trống | Không có khóa để đối chiếu qua các lần chạy. |

Fingerprint phải bao gồm **kiểu dữ liệu**, không chỉ giá trị hiển thị. Nếu số 900000 bị đổi thành chuỗi `"900000"`, hai giá trị nhìn giống nhau nhưng có kiểu khác nhau; nếu chỉ chuyển tất cả thành chuỗi trước khi hash, thay đổi kiểu này sẽ bị bỏ sót.

Trong ví dụ, fingerprint theo dõi sáu trường: RecordID, OrderID, OrderDate, Region, RevenueVND và Status. Nếu thêm trường quan trọng như Channel hoặc CustomerID, hãy thêm vào danh sách tracked fields. Công thức trong ô được fingerprint theo **giá trị trả về của `getValues()`**; nếu cần phát hiện cả thay đổi công thức mà kết quả chưa đổi, phải đọc thêm `getFormulas()` và đưa nội dung công thức vào payload.

### 6.1. Giới hạn của so sánh snapshot

- Snapshot chỉ so sánh **các trường được chọn**; trường không nằm trong fingerprint sẽ không làm bản ghi thành CHANGED.
- RecordID phải ổn định và không tái sử dụng. Nếu ID thay đổi, script có thể báo một bản ghi DELETED và một bản ghi ADDED.
- DELETED có nghĩa là **không còn trong tập nguồn hiện tại**, không chứng minh bản ghi đã bị xóa khỏi hệ thống nghiệp vụ. Nếu nguồn chỉ là một trang, một kỳ hoặc một vùng đã lọc, việc vắng mặt có thể chỉ là ngoài phạm vi.
- Khi một RecordID bị trùng, không thể xác định bản nào là bản gốc. Mã mẫu sẽ giữ snapshot cũ cho ID mơ hồ để không ghi đè bằng một hàng được chọn tùy ý.
- So sánh hai lần chạy không phải cơ chế lưu trữ lịch sử đầy đủ. Nếu cần truy vết mọi thay đổi, phải giữ log append-only hoặc dùng hệ thống nguồn có audit trail.

## 7. Mã Apps Script: validation, khóa và snapshot

Mã dưới đây dành cho **container-bound script** gắn với spreadsheet có sheet Data. Script tạo hai sheet do nó quản lý: AuditResults và AuditSnapshot. Nó không sửa dữ liệu trong Data. Các quy tắc được định nghĩa cho bài mẫu: một hàng/một đơn, vùng BAC/NAM, trạng thái PAID/CANCELLED/PENDING, doanh thu là số hữu hạn không âm.

~~~javascript
/** @OnlyCurrentDoc */

const AUDIT_CONFIG = {
  sourceSheet: 'Data',
  resultSheet: 'AuditResults',
  snapshotSheet: 'AuditSnapshot',
  requiredHeaders: [
    'RecordID',
    'OrderID',
    'OrderDate',
    'Region',
    'RevenueVND',
    'Status'
  ],
  trackedHeaders: [
    'RecordID',
    'OrderID',
    'OrderDate',
    'Region',
    'RevenueVND',
    'Status'
  ],
  allowedRegions: ['BAC', 'NAM'],
  allowedStatuses: ['PAID', 'CANCELLED', 'PENDING']
};

function onOpen(e) {
  SpreadsheetApp.getUi()
    .createMenu('BI audit')
    .addItem('Kiểm tra và so sánh snapshot', 'runAuditComparison')
    .addToUi();
}

function runAuditComparison() {
  const lock = LockService.getDocumentLock();
  if (!lock) {
    throw new Error('Hàm này cần chạy trong spreadsheet gắn với script.');
  }

  lock.waitLock(30000);
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const source = ss.getSheetByName(AUDIT_CONFIG.sourceSheet);
    if (!source) {
      throw new Error('Không tìm thấy sheet Data.');
    }

    const values = source.getDataRange().getValues();
    if (values.length < 1) {
      throw new Error('Sheet Data không có header.');
    }

    const headers = values[0].map(value => String(value).trim());
    const headerCounts = countKeys_(headers.filter(Boolean));
    const duplicateHeaders = Array.from(headerCounts.entries())
      .filter(entry => entry[1] > 1)
      .map(entry => entry[0]);
    if (duplicateHeaders.length > 0) {
      throw new Error(
        'Header bị trùng: ' + duplicateHeaders.join(', ')
      );
    }

    const index = {};
    headers.forEach((name, i) => {
      if (name) index[name] = i;
    });
    const missingHeaders = AUDIT_CONFIG.requiredHeaders.filter(
      name => !(name in index)
    );
    if (missingHeaders.length > 0) {
      throw new Error(
        'Thiếu header: ' + missingHeaders.join(', ')
      );
    }

    const snapshot = readSnapshot_(ss);
    const runId = Utilities.getUuid();
    const runAt = new Date();
    const timezone = ss.getSpreadsheetTimeZone();
    const sourceRows = values.slice(1);
    const recordCounts = new Map();
    const orderCounts = new Map();

    sourceRows.forEach(row => {
      if (isBlankRow_(row)) return;
      const recordId = normalizeKey_(row[index.RecordID]);
      const orderId = normalizeKey_(row[index.OrderID]);
      if (recordId) {
        recordCounts.set(
          recordId,
          (recordCounts.get(recordId) || 0) + 1
        );
      }
      if (orderId) {
        orderCounts.set(
          orderId,
          (orderCounts.get(orderId) || 0) + 1
        );
      }
    });

    const resultRows = [[
      'RunID',
      'RunAt',
      'SourceRow',
      'RecordID',
      'OrderID',
      'ChangeType',
      'ValidationIssues',
      'PreviousFingerprint',
      'CurrentFingerprint'
    ]];
    const nextSnapshot = new Map();
    const currentIds = new Set();
    const ambiguousIds = new Set();

    sourceRows.forEach((row, offset) => {
      if (isBlankRow_(row)) return;
      const sourceRow = offset + 2;
      const rawRecordId = row[index.RecordID];
      const rawOrderId = row[index.OrderID];
      const recordId = normalizeKey_(rawRecordId);
      const orderId = normalizeKey_(rawOrderId);
      const issues = [];

      if (!recordId) {
        issues.push('MISSING_RECORD_ID');
      } else {
        currentIds.add(recordId);
        if (typeof rawRecordId !== 'string') {
          issues.push('INVALID_RECORD_ID_TYPE');
        }
        if (recordCounts.get(recordId) > 1) {
          issues.push('DUPLICATE_RECORD_ID');
          ambiguousIds.add(recordId);
        }
      }

      if (!orderId) {
        issues.push('MISSING_ORDER_ID');
      } else {
        if (typeof rawOrderId !== 'string') {
          issues.push('INVALID_ORDER_ID_TYPE');
        }
        if (orderCounts.get(orderId) > 1) {
          issues.push('DUPLICATE_ORDER_ID');
        }
      }

      const orderDate = row[index.OrderDate];
      if (!(orderDate instanceof Date) ||
          Number.isNaN(orderDate.getTime())) {
        issues.push('INVALID_ORDER_DATE');
      }

      const region = normalizeKey_(row[index.Region]);
      if (!region) {
        issues.push('MISSING_REGION');
      } else if (!AUDIT_CONFIG.allowedRegions.includes(region)) {
        issues.push('UNKNOWN_REGION');
      }

      const revenue = row[index.RevenueVND];
      if (typeof revenue !== 'number' ||
          !Number.isFinite(revenue)) {
        issues.push('INVALID_REVENUE_TYPE');
      } else if (revenue < 0) {
        issues.push('NEGATIVE_REVENUE');
      }

      const status = normalizeKey_(row[index.Status]);
      if (!AUDIT_CONFIG.allowedStatuses.includes(status)) {
        issues.push('UNKNOWN_STATUS');
      }

      const fingerprint = fingerprint_(
        row,
        index,
        timezone
      );
      const previous = recordId
        ? snapshot.records.get(recordId)
        : null;
      let changeType = 'UNTRACKED';
      let previousFingerprint = '';

      if (recordId && recordCounts.get(recordId) > 1) {
        changeType = 'AMBIGUOUS_ID';
      } else if (recordId) {
        if (previous) {
          previousFingerprint = previous.fingerprint;
          changeType =
            previous.fingerprint === fingerprint
              ? 'UNCHANGED'
              : 'CHANGED';
        } else {
          changeType = snapshot.initialized
            ? 'ADDED'
            : 'BASELINE';
        }

        nextSnapshot.set(recordId, {
          recordId: recordId,
          fingerprint: fingerprint,
          lastSeenRun: runId,
          lastSeenAt: runAt
        });
      }

      resultRows.push([
        runId,
        runAt,
        sourceRow,
        recordId,
        orderId,
        changeType,
        issues.length ? issues.join('|') : 'NONE',
        previousFingerprint,
        fingerprint
      ]);
    });

    snapshot.records.forEach((previous, recordId) => {
      if (ambiguousIds.has(recordId)) {
        // Không chọn tùy ý một hàng trong nhóm RecordID bị trùng.
        nextSnapshot.set(recordId, previous);
      } else if (!currentIds.has(recordId)) {
        resultRows.push([
          runId,
          runAt,
          '',
          recordId,
          '',
          'DELETED',
          'RECORD_NOT_IN_CURRENT_SOURCE',
          previous.fingerprint,
          ''
        ]);
      }
    });

    writeResults_(ss, resultRows);
    appendSnapshotRun_(ss, nextSnapshot, runId, runAt);
    SpreadsheetApp.flush();
    Logger.log(
      'RunID ' + runId + ': ' + (resultRows.length - 1) +
        ' kết quả được ghi.'
    );
  } finally {
    lock.releaseLock();
  }
}

function readSnapshot_(ss) {
  const sheet = ss.getSheetByName(AUDIT_CONFIG.snapshotSheet);
  if (!sheet || sheet.getLastRow() === 0) {
    return { initialized: false, records: new Map() };
  }

  const values = sheet.getDataRange().getValues();
  const expected = [
    'SnapshotRunID',
    'RecordID',
    'Fingerprint',
    'LastSeenAt',
    'RowType'
  ];
  if (expected.some((name, i) => values[0][i] !== name)) {
    throw new Error('Header AuditSnapshot không đúng cấu trúc.');
  }
  if (values.length < 2) {
    return { initialized: false, records: new Map() };
  }

  let latestCompleteRun = '';
  for (let i = values.length - 1; i >= 1; i--) {
    if (values[i][4] === 'COMPLETE') {
      latestCompleteRun = String(values[i][0]);
      break;
    }
  }
  if (!latestCompleteRun) {
    return { initialized: false, records: new Map() };
  }

  const records = new Map();
  for (let i = 1; i < values.length; i++) {
    if (String(values[i][0]) !== latestCompleteRun ||
        values[i][4] !== 'DATA') continue;
    const recordId = normalizeKey_(values[i][1]);
    if (!recordId) continue;
    if (records.has(recordId)) {
      throw new Error('RecordID trùng trong AuditSnapshot: ' + recordId);
    }
    records.set(recordId, {
      recordId: recordId,
      fingerprint: String(values[i][2]),
      lastSeenAt: values[i][3]
    });
  }
  return {
    initialized: true,
    records: records
  };
}

function fingerprint_(row, index, timezone) {
  const payload = AUDIT_CONFIG.trackedHeaders.map(name => {
    return typedValue_(row[index[name]], timezone);
  });
  const canonical = JSON.stringify(payload);
  const digest = Utilities.computeDigest(
    Utilities.DigestAlgorithm.SHA_256,
    canonical,
    Utilities.Charset.UTF_8
  );
  return Utilities.base64Encode(digest);
}

function typedValue_(value, timezone) {
  if (value === '' || value === null) {
    return { type: 'blank', value: '' };
  }
  if (value instanceof Date) {
    if (Number.isNaN(value.getTime())) {
      return { type: 'invalid-date', value: '' };
    }
    return {
      type: 'date',
      value: Utilities.formatDate(
        value,
        timezone,
        "yyyy-MM-dd'T'HH:mm:ss.SSS"
      )
    };
  }
  if (typeof value === 'number') {
    return { type: 'number', value: String(value) };
  }
  if (typeof value === 'boolean') {
    return { type: 'boolean', value: value };
  }
  return { type: typeof value, value: String(value) };
}

function normalizeKey_(value) {
  return String(value === null || value === undefined ? '' : value)
    .trim()
    .toUpperCase();
}

function countKeys_(values) {
  const counts = new Map();
  values.forEach(value => {
    counts.set(value, (counts.get(value) || 0) + 1);
  });
  return counts;
}

function isBlankRow_(row) {
  return row.every(value => value === '' || value === null);
}

function writeResults_(ss, rows) {
  const sheet =
    ss.getSheetByName(AUDIT_CONFIG.resultSheet) ||
    ss.insertSheet(AUDIT_CONFIG.resultSheet);
  sheet.clearContents();
  sheet.getRange(1, 1, rows.length, rows[0].length)
    .setValues(rows);
  sheet.setFrozenRows(1);
  sheet.autoResizeColumns(1, rows[0].length);
}

function appendSnapshotRun_(ss, records, runId, runAt) {
  const sheet =
    ss.getSheetByName(AUDIT_CONFIG.snapshotSheet) ||
    ss.insertSheet(AUDIT_CONFIG.snapshotSheet);
  const rows = [[
    'SnapshotRunID',
    'RecordID',
    'Fingerprint',
    'LastSeenAt',
    'RowType'
  ]];
  Array.from(records.values())
    .sort((a, b) => a.recordId.localeCompare(b.recordId))
    .forEach(record => {
      rows.push([
        runId,
        record.recordId,
        record.fingerprint,
        record.lastSeenAt || runAt,
        'DATA'
      ]);
    });
  rows.push([runId, '', '', runAt, 'COMPLETE']);
  if (sheet.getLastRow() === 0) {
    sheet.getRange(1, 1, 1, rows[0].length)
      .setValues([rows[0]]);
  }
  const bodyRows = rows.slice(1);
  sheet.getRange(
    sheet.getLastRow() + 1,
    1,
    bodyRows.length,
    bodyRows[0].length
  ).setValues(bodyRows);
  sheet.setFrozenRows(1);
  sheet.autoResizeColumns(1, rows[0].length);
}
~~~

### 7.1. Những quyết định quan trọng trong mã

- **Đọc nguồn một lần:** `getValues()` lấy dữ liệu thành mảng; script tính số lần xuất hiện của RecordID và OrderID bằng Map trước khi kiểm tra từng dòng.
- **So sánh theo ID ổn định:** `RecordID` được chuẩn hóa trim và uppercase để so sánh; fingerprint vẫn giữ kiểu và giá trị gốc của các trường được theo dõi.
- **Tách lỗi khỏi thay đổi:** ChangeType cho biết bản ghi đã đổi thế nào; ValidationIssues cho biết dòng hiện tại vi phạm quy tắc gì.
- **Không tự sửa nguồn:** script chỉ đọc Data, ghi AuditResults và AuditSnapshot.
- **Không ghi snapshot cho ID mơ hồ:** nếu RecordID trùng, snapshot cũ được giữ lại để tránh chọn nhầm một hàng.
- **Khóa lượt chạy script:** `DocumentLock` ngăn hai lần chạy của cùng dự án cùng cập nhật snapshot một lúc. Nó không khóa thao tác chỉnh sửa thủ công của người dùng.

Nếu dùng bảng có nhiều dòng cho một đơn, sửa cấu hình validation theo đúng grain. Ví dụ OrderID có thể lặp hợp lệ, còn khóa cần kiểm tra là `OrderID + LineID`. Khi đó phải đưa LineID vào required/tracked headers, tạo composite key và fingerprint theo khóa dòng.

## 8. Chạy baseline và đọc kết quả lần đầu

Thực hiện trên **bản sao thử nghiệm**:

1. Tạo sheet Data và nhập đúng tám dòng baseline ở mục 3.
2. Mở **Extensions → Apps Script**, dán mã ở mục 7 vào dự án gắn với spreadsheet và lưu.
3. Tải lại spreadsheet để hàm `onOpen` tạo menu **BI audit**.
4. Chọn **BI audit → Kiểm tra và so sánh snapshot**.
5. Ở lần chạy đầu, script tạo AuditResults và AuditSnapshot. Tám dòng được gắn ChangeType = **BASELINE**, ValidationIssues = **NONE**.
6. Chạy lại ngay mà không thay dữ liệu. Tám dòng phải chuyển thành **UNCHANGED** vì fingerprint không đổi.

Kết quả baseline mong đợi:

| Kiểm soát | Giá trị |
|---|---:|
| Số dòng nguồn | **8** |
| RecordID duy nhất | **8** |
| OrderID duy nhất | **8** |
| Dòng có validation issue | **0** |
| Doanh thu PAID | **7.000.000 VND** |
| ChangeType ở lần chạy đầu | **8 BASELINE** |
| ChangeType ở lần chạy thứ hai không sửa dữ liệu | **8 UNCHANGED** |

AuditSnapshot lưu fingerprint theo từng RunID; hàm đọc snapshot chọn nhóm COMPLETE gần nhất. AuditResults chỉ hiển thị kết quả của lần chạy hiện tại; chạy lại sẽ thay nội dung kết quả cũ. Nếu cần lưu lịch sử các lỗi và kết quả kiểm tra, hãy bổ sung một bảng log riêng thay vì dùng AuditResults làm nhật ký dài hạn.

## 9. Kiểm thử bản ghi bị sửa, thêm và xóa giữa hai lần chạy

Sau khi baseline đã được tạo và lần chạy thứ hai xác nhận UNCHANGED, thực hiện **một thay đổi có chủ đích** trước lần chạy thứ ba:

- Sửa doanh thu của **R003** từ 1.000.000 thành **1.150.000 VND**.
- Thêm bản ghi **R009 / O109 / 2026-06-05 / BAC / 500.000 / PAID**.
- Xóa bản ghi **R008 / O108** khỏi sheet Data.

Không sửa các dòng còn lại. Chạy lại menu BI audit.

### 9.1. Kết quả thay đổi mong đợi

| RecordID | Thay đổi | ChangeType | Fingerprint |
|---|---|---|---|
| **R003** | RevenueVND tăng 150.000 | **CHANGED** | Khác snapshot cũ |
| **R009** | Bản ghi mới | **ADDED** | Chưa có snapshot cũ |
| **R008** | Không còn trong nguồn hiện tại | **DELETED** | Chỉ có fingerprint cũ |
| R001, R002, R004, R005, R006, R007 | Không đổi | **UNCHANGED** | Giống snapshot cũ |

Tổng doanh thu mới: **7.000.000 − 400.000 + 150.000 + 500.000 = 7.250.000 VND**. Số dòng hiện tại vẫn là **8** (bảy dòng cũ còn lại và một dòng mới): **1 CHANGED, 1 ADDED, 1 DELETED và 6 UNCHANGED**. Đây là đối soát độc lập để kiểm tra việc phát hiện thêm/sửa/xóa.

### 9.2. Sửa dữ liệu sai kiểu giữa hai lần chạy

Một ca riêng: sau baseline, đổi RevenueVND của R005 từ số **900.000** thành chuỗi text `"900000"`. Lần chạy kế tiếp cần cho kết quả:

- ChangeType = **CHANGED**, vì kiểu dữ liệu và fingerprint thay đổi.
- ValidationIssues có **INVALID_REVENUE_TYPE**, vì giá trị hiện tại không phải Number.
- PreviousFingerprint và CurrentFingerprint khác nhau.

Nếu script chỉ ép cả hai giá trị về chuỗi trước khi hash, nó có thể coi số 900000 và text "900000" là giống nhau. Vì vậy hàm typedValue_ giữ nhãn kiểu như number/string trong payload trước khi tính SHA-256.

## 10. Đọc kết quả khi có khóa trùng

### 10.1. Trùng OrderID nhưng RecordID vẫn duy nhất

Tạo một ca thử riêng trên bản sao baseline: thêm dòng R009 có **OrderID = O102**, các trường còn lại hợp lệ. R002 và R009 đều phải có ValidationIssues chứa **DUPLICATE_ORDER_ID**. R009 vẫn có RecordID riêng, do đó có thể được so sánh với snapshot ở lần chạy sau.

Không tự động chọn một trong hai đơn. Người phụ trách nguồn cần xác minh đó là giao dịch nạp lặp, mã đơn bị tái sử dụng hay grain đã thay đổi. Nếu quy tắc nghiệp vụ cho phép OrderID lặp (ví dụ bảng chi tiết dòng hàng), thay kiểm tra business key bằng composite key đã được phê duyệt.

### 10.2. Trùng RecordID

Sao chép một hàng nhưng giữ nguyên RecordID = R003. Cả hai hàng mang R003 phải có:

- ChangeType = **AMBIGUOUS_ID**.
- ValidationIssues chứa **DUPLICATE_RECORD_ID**.
- Không ghi fingerprint của bất kỳ hàng nào trong nhóm trùng vào snapshot mới.
- Nếu R003 đã có snapshot trước đó, giữ nguyên fingerprint cũ cho tới khi nhóm dữ liệu được sửa.

Sau khi loại bỏ bản ghi trùng và chỉ còn một R003, script mới có thể so sánh fingerprint. Nếu hàng còn lại khác bản cũ, kết quả sẽ là **CHANGED**; nếu giống, **UNCHANGED**.

### 10.3. Thiếu RecordID và xóa bản ghi

Nếu RecordID bị xóa khỏi một hàng, script không thể biết chắc hàng đó từng là ID nào. Hàng hiện tại sẽ có **UNTRACKED / MISSING_RECORD_ID**; ID cũ trong snapshot có thể được báo **DELETED** vì không còn thấy trong nguồn. Đây là một cảnh báo cần đối chiếu thủ công, không phải bằng chứng đủ để xóa bản ghi khỏi hệ thống nghiệp vụ.

Nếu toàn bộ dữ liệu bị xóa nhưng header vẫn còn, mã mẫu vẫn chạy: các ID trong snapshot cũ được báo DELETED. Nếu sheet Data cũng mất header, script dừng và yêu cầu khôi phục schema trước khi tiếp tục.

## 11. Bảo vệ lần chạy trước và xử lý chỉnh sửa đồng thời

### 11.1. Vì sao snapshot nên có dấu hoàn tất?

Nếu ghi đè snapshot cũ bằng cách xóa rồi ghi dữ liệu mới, một lỗi giữa chừng có thể làm mất baseline. Mã mẫu dùng AuditSnapshot theo kiểu **append-only**: mỗi RunID ghi một nhóm hàng DATA và một hàng COMPLETE. Hàm đọc snapshot chỉ sử dụng nhóm gần nhất có hàng COMPLETE.

| Tình huống | Cách xử lý |
|---|---|
| Lần chạy ghi đủ dữ liệu và hàng COMPLETE | Nhóm snapshot trở thành baseline mới. |
| Lỗi trước khi ghi hàng COMPLETE | Nhóm chưa hoàn tất bị bỏ qua; lần chạy sau vẫn dùng snapshot hoàn tất trước đó. |
| Nguồn có RecordID mơ hồ | Snapshot cũ của ID được giữ trong nhóm mới để không chọn một hàng tùy ý. |
| Nguồn không còn bản ghi nào nhưng vẫn có header | Ghi một nhóm snapshot rỗng có marker COMPLETE; lần chạy sau biết đây là một lần chạy hợp lệ. |

Thiết kế này giúp tránh việc một lần chạy dở dang tự nhận làm baseline mới. Tuy vậy, Apps Script và Google Sheets không cung cấp giao dịch cơ sở dữ liệu bao trùm mọi thao tác đọc/ghi. Với quy trình quan trọng, vẫn cần sao lưu, giám sát lỗi và kiểm tra nhóm snapshot hoàn tất gần nhất.

AuditResults là bảng kết quả lần chạy mới nhất và được ghi đè; AuditSnapshot là lịch sử fingerprint theo các lần chạy. Nếu cần lưu kết quả lỗi của mọi lần chạy, hãy thêm AuditRunLog append-only có RunID, thời gian, số dòng, trạng thái hoàn tất và lỗi tổng thể.

### 11.2. Lock không ngăn người dùng sửa sheet

`LockService.getDocumentLock()` ngăn hai lần thực thi script cùng dự án giành quyền ghi snapshot đồng thời. Lock **không khóa thao tác chỉnh sửa thủ công** trên sheet Data, cũng không khóa một ứng dụng khác đang cập nhật nguồn.

Nếu người dùng sửa dòng trong khi script đang chạy, script có thể đọc phiên bản trước, ghi fingerprint của phiên bản đã đọc, rồi lần chạy tiếp theo phát hiện CHANGED. Để tránh báo cáo được phát hành từ snapshot chưa ổn định:

- Dùng sheet staging hoặc bản chụp dữ liệu theo RunID trước khi kiểm tra.
- Tạm dừng ingestion/chỉnh sửa trong cửa sổ kiểm toán nếu quy trình cho phép.
- Bảo vệ vùng dữ liệu nguồn và quy định người/tiến trình nào được ghi.
- Ghi thời điểm bắt đầu/kết thúc, số dòng nguồn và mã snapshot để có thể tái lập.
- Nếu cần phát hiện chỉnh sửa ngay trong lúc kiểm tra, đọc lại fingerprint sau bước xử lý và so sánh với lần đọc đầu trước khi đánh dấu run hoàn tất.

Không tuyên bố một lần chạy là ảnh chụp giao dịch nguyên tử nếu dữ liệu vẫn có thể bị thay đổi bởi người dùng hoặc hệ thống khác.

### 11.3. DELETED chỉ có nghĩa trong cùng một phạm vi nguồn

Nếu lần chạy đầu dùng toàn bộ đơn tháng 6, nhưng lần chạy sau người dùng lọc chỉ còn vùng Bắc rồi chạy snapshot, tất cả đơn Nam sẽ bị báo DELETED. Vì vậy hai lần chạy phải dùng **cùng định nghĩa phạm vi nguồn**. Có thể lưu thêm kỳ báo cáo, vùng, hệ thống nguồn hoặc mã extract vào metadata của snapshot để ngăn so sánh hai tập dữ liệu khác phạm vi.

## 12. Sai lệch thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Một hàng không bị phát hiện CHANGED | Trường vừa sửa không nằm trong trackedHeaders | Thêm trường đó vào fingerprint và chạy baseline mới có kiểm soát. |
| Số 900000 đổi thành text "900000" nhưng hash không đổi | Hàm chuẩn hóa đã bỏ mất kiểu dữ liệu | Giữ type marker trong payload như hàm typedValue_. |
| Một ID bị báo ADDED sau khi đổi cách viết | RecordID bị đổi chữ hoa/thường, khoảng trắng hoặc tái sử dụng | Quy định chuẩn hóa ID và tính bất biến; đối chiếu mapping ID. |
| Nhiều hàng cùng OrderID bị báo lỗi | Business key trùng hoặc grain được hiểu sai | Xác minh grain; nếu là dòng hàng, dùng OrderID + LineID. |
| ID trùng làm snapshot bị ghi đè | Script chọn hàng đầu/cuối làm đại diện | Đánh dấu AMBIGUOUS_ID, giữ fingerprint cũ và yêu cầu xử lý nguồn. |
| Hàng bị báo DELETED sau khi lọc nguồn | Hai lần chạy dùng phạm vi dữ liệu khác nhau | Dùng full extract cùng scope hoặc ghi metadata phạm vi. |
| Một bản ghi có CHANGED và INVALID_REVENUE_TYPE | Giá trị vừa đổi vừa sai kiểu | Đây là hai kết quả bổ sung, không phải mâu thuẫn. |
| Lần chạy lỗi khi đọc AuditSnapshot | Header sai, snapshot bị sửa thủ công hoặc có ID lặp | Bảo vệ sheet snapshot, kiểm tra header và khôi phục từ nhóm COMPLETE hợp lệ. |
| Nhiều bản ghi DELETED bất ngờ | Data range bị thu hẹp, nguồn tải thiếu trang hoặc filter còn bật | Kiểm tra số dòng nguồn, thời điểm extract và phạm vi trước khi chấp nhận. |
| Chạy song song tạo kết quả không nhất quán | Thiếu lock hoặc một script khác ghi cùng sheet | Dùng cùng lock trong mọi entry point và tách vùng output. |

**Thứ tự điều tra:** xác nhận snapshot hoàn tất gần nhất → cùng nguồn và cùng scope → khóa có ổn định/duy nhất → kiểu dữ liệu hiện tại → danh sách trường được hash → thay đổi nguồn giữa hai lần chạy → kết quả ghi và marker COMPLETE.

## 13. Ma trận kiểm thử end-to-end

Mỗi ca dưới đây được chạy riêng trên một bản sao phù hợp. Các ca K01/K02 và D01–D07 không cộng dồn vào baseline chuẩn.

| Test | Thiết lập | Kết quả mong đợi |
|---|---|---|
| **T01 — Baseline** | Chạy lần đầu với 8 dòng sạch | 8 BASELINE, không có validation issue, tổng 7.000.000 VND. |
| **T02 — No change** | Chạy lại không sửa dữ liệu | 8 UNCHANGED. |
| **T03 — Update** | Sửa R003 từ 1.000.000 lên 1.150.000 | R003 CHANGED. |
| **T04 — Add** | Thêm R009/O109/500.000 | R009 ADDED. |
| **T05 — Delete** | Xóa R008 khỏi nguồn | R008 DELETED. |
| **T06 — Data type** | Đổi RevenueVND từ Number sang text "900000" | CHANGED và INVALID_REVENUE_TYPE. |
| **T07 — Invalid date** | Đổi OrderDate thành chuỗi text | INVALID_ORDER_DATE. |
| **T08 — Negative amount** | Đổi doanh thu thành -700.000 | NEGATIVE_REVENUE. |
| **T09 — Duplicate business key** | Hai RecordID khác nhau cùng OrderID | Cả hai dòng có DUPLICATE_ORDER_ID. |
| **T10 — Duplicate RecordID** | Hai dòng cùng RecordID | AMBIGUOUS_ID và DUPLICATE_RECORD_ID; snapshot cũ được giữ. |
| **T11 — Missing ID** | Xóa RecordID | UNTRACKED và MISSING_RECORD_ID; ID cũ có thể xuất hiện là DELETED. |
| **T12 — Unknown status** | Đổi Status thành PAID_OK | UNKNOWN_STATUS. |
| **T13 — Empty source** | Chỉ giữ header Data sau khi đã có baseline | Các ID cũ được báo DELETED; snapshot mới có marker COMPLETE và không có DATA row. |
| **T14 — Incomplete snapshot run** | Tạo một nhóm DATA không có marker COMPLETE trên bản thử | Lần đọc tiếp theo bỏ qua nhóm dở và dùng nhóm COMPLETE trước đó. |
| **T15 — Repeated execution** | Chạy hai lần liên tiếp không sửa dữ liệu | Lần đầu sau thay đổi có ADDED/CHANGED/DELETED; lần tiếp theo các ID hiện có UNCHANGED. |

Đối với T03–T05, đối soát tổng sau thay đổi là **7.250.000 VND**; số dòng hiện tại **8**; một CHANGED, một ADDED, một DELETED và sáu UNCHANGED. Không dùng tổng này cho các ca dữ liệu sai kiểu độc lập.

## 14. Bài tập thực hành

Dùng baseline tám đơn ở mục 3. Quy ước một hàng/một đơn; RecordID và OrderID phải duy nhất; OrderDate là Date, RevenueVND là số không âm, Region thuộc BAC/NAM, Status thuộc PAID/CANCELLED/PENDING. Mỗi câu là một tình huống riêng trừ khi đề yêu cầu rõ chuỗi nhiều lần chạy.

**Yêu cầu:**

1. Giải thích vì sao cần cả RecordID và OrderID. Nếu bảng chuyển sang grain một dòng/sản phẩm, khóa nghiệp vụ cần đổi thế nào?
2. Sau baseline, chạy lại không sửa dữ liệu. Kết quả ChangeType của tám dòng là gì?
3. Sửa R003 lên 1.150.000, thêm R009 trị giá 500.000 và xóa R008 trị giá 400.000. Tính tổng mới và xác định số dòng CHANGED/ADDED/DELETED/UNCHANGED.
4. Đổi RevenueVND của R005 từ số 900.000 sang text "900000". Vì sao cần có cả CHANGED và INVALID_REVENUE_TYPE?
5. Thêm R009 với OrderID = O102 nhưng RecordID mới. Dòng nào phải mang DUPLICATE_ORDER_ID? Có được tự xóa một dòng không?
6. Sao chép dòng R003 và giữ RecordID R003. Script cần làm gì với snapshot cũ? Vì sao không được chọn một hàng làm đại diện?
7. Xóa RecordID khỏi một hàng. Vì sao kết quả UNTRACKED và DELETED có thể cùng xuất hiện?
8. Nếu nguồn sau lần chạy thứ hai chỉ còn vùng BAC, vì sao các bản ghi NAM có thể bị báo DELETED? Nêu cách ngăn so sánh sai phạm vi.
9. DocumentLock có ngăn nhân viên sửa Data trong khi script đang chạy không? Nêu hai biện pháp để giảm rủi ro.
10. Nếu script ghi AuditResults thành công nhưng không ghi được marker COMPLETE cho snapshot, lần chạy sau nên dùng snapshot nào?

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | RecordID là khóa kỹ thuật ổn định theo dõi hàng qua các lần chạy; OrderID là khóa nghiệp vụ. Với grain một dòng/sản phẩm, dùng OrderID + LineID hoặc khóa dòng tương đương. |
| 2 | Cả **8 dòng UNCHANGED**. |
| 3 | Tổng mới **7.250.000 VND**; **1 CHANGED (R003), 1 ADDED (R009), 1 DELETED (R008), 5 UNCHANGED**. |
| 4 | Kiểu dữ liệu và giá trị đã đổi nên fingerprint khác; giá trị hiện tại là text nên validation thêm INVALID_REVENUE_TYPE. Hai cột trả lời hai câu hỏi khác nhau. |
| 5 | Cả R002 và R009 có DUPLICATE_ORDER_ID. Không tự xóa; chủ dữ liệu xác minh nguồn nạp lặp, mã đơn tái sử dụng hoặc grain. |
| 6 | Gắn AMBIGUOUS_ID/DUPLICATE_RECORD_ID cho cả hai hàng; giữ fingerprint cũ, không chọn hàng tùy ý. |
| 7 | Hàng hiện tại không có khóa để liên kết nên UNTRACKED; ID cũ không còn xuất hiện nên snapshot có thể báo DELETED. Cần đối chiếu thủ công. |
| 8 | Vì tập dữ liệu bị thu hẹp, bản ghi NAM vắng khỏi extract chứ chưa chắc bị xóa. Dùng cùng full scope, lưu metadata kỳ/vùng và chỉ so sánh snapshot cùng phạm vi. |
| 9 | Không. DocumentLock chỉ phối hợp các lần chạy script dùng cùng lock. Có thể bảo vệ vùng nguồn, tạm dừng ingestion hoặc dùng staging snapshot có RunID. |
| 10 | Dùng snapshot COMPLETE gần nhất trước đó; nhóm chưa có marker COMPLETE không được xem là baseline mới. |

## 15. Nguyên tắc ghi nhớ

Một quy trình Apps Script đáng tin cần kiểm tra **kiểu dữ liệu, quy tắc nghiệp vụ và tính duy nhất của khóa** trước khi tin vào số liệu. RecordID ổn định cho phép nhận diện hàng qua các lần chạy; business key và composite key phải phù hợp grain. Fingerprint SHA-256 giúp phân loại BASELINE, ADDED, CHANGED, UNCHANGED và DELETED, nhưng chỉ phát hiện thay đổi ở những trường được đưa vào payload. RecordID trùng phải được coi là mơ hồ; không chọn một hàng để ghi đè snapshot. Hãy so sánh cùng phạm vi nguồn, giữ snapshot hoàn tất, phối hợp các lần chạy bằng lock và ghi rõ giới hạn khi người dùng vẫn có thể sửa dữ liệu. Những kiểm thử này giúp phát hiện bản ghi sai kiểu, trùng khóa hoặc bị sửa trước khi số liệu đi vào báo cáo và quyết định kinh doanh.
