# Kiểm tra vùng dữ liệu tạm trước khi công bố bản cập nhật

## 1. Vì sao phải kiểm tra dữ liệu tạm trước khi công bố?

Trong công việc **Business Intelligence (BI)**, Google Sheets thường là nơi nhận dữ liệu từ BigQuery, hệ thống bán hàng, biểu mẫu vận hành hoặc một quy trình Apps Script. Một script có thể tự động đọc dữ liệu, chuẩn hóa cột, tính chỉ số và ghi kết quả vào sheet báo cáo. Tốc độ tự động hóa rất hữu ích, nhưng một lần chạy thành công về mặt kỹ thuật **không chứng minh dữ liệu đã đúng và đủ để công bố**.

Ví dụ, báo cáo doanh thu ngày có thể bị thiếu một batch cuối ngày, chứa bản ghi gửi lại hai lần, dùng sai phiên kế hoạch hoặc cộng hoàn tiền như doanh thu dương. Nếu script ghi thẳng dữ liệu mới đè lên bảng đang được quản lý sử dụng, lỗi có thể lan sang biểu đồ, PivotTable và quyết định kinh doanh trước khi người vận hành phát hiện.

Một quy trình an toàn cần có vùng **staging (dữ liệu tạm)**. Script ghi dữ liệu mới vào staging, kiểm tra cấu trúc, kiểu dữ liệu, số dòng, khóa duy nhất, điều kiện nghiệp vụ và tổng kiểm soát. Chỉ khi tất cả điều kiện bắt buộc đạt, script mới đưa phiên dữ liệu đã kiểm tra sang vùng công bố. Nếu kiểm tra thất bại, bản đang được sử dụng vẫn còn nguyên để người phụ trách điều tra.

Đây là bài thuộc chương **Apps Script nâng cao cho Sheets** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Thiết kế luồng dữ liệu gồm nguồn, staging, kiểm tra và vùng công bố.
2. Kiểm tra schema, kiểu dữ liệu, công thức lỗi, số dòng và khóa trùng bằng Apps Script.
3. So sánh tổng tiền và số bản ghi với control totals độc lập.
4. Dùng LockService để ngăn hai lần công bố chạy chồng nhau.
5. Dùng hai vùng báo cáo luân phiên và named range làm con trỏ công bố.
6. Xác minh dữ liệu đã ghi bằng readback trước khi chuyển con trỏ.
7. Ghi nhật ký, xử lý lỗi và chuẩn bị phương án khôi phục.
8. Xây cổng kiểm tra có thể giải thích và tái hiện trước khi đưa dữ liệu lên dashboard.

## 2. Luồng dữ liệu có cổng kiểm tra

Một quy trình báo cáo có thể được tổ chức thành các lớp:

```mermaid
flowchart TD
    A["Nguồn dữ liệu / truy vấn"] --> B["STAGING: vùng tạm"]
    B --> C["Kiểm tra schema và kiểu"]
    C --> D["Kiểm tra dòng, khóa, nghiệp vụ"]
    D --> E["Đối soát control totals"]
    E --> F{"Tất cả kiểm tra PASS?"}
    F -->|Không| G["Ghi lỗi / giữ bản đang công bố"]
    F -->|Có| H["Ghi vào vùng báo cáo chưa hoạt động"]
    H --> I["Đọc lại và xác minh"]
    I --> J{"Readback PASS?"}
    J -->|Không| G
    J -->|Có| K["Chuyển con trỏ PUBLISHED_DATA"]
    K --> L["Ghi nhật ký và công bố"]
```

Các vùng có vai trò khác nhau:

| Vùng | Vai trò | Có được dashboard đọc trực tiếp? |
|---|---|---|
| Nguồn | Hệ thống hoặc bảng chuẩn chứa dữ liệu gốc | Không nhất thiết |
| `_STAGING` | Nhận dữ liệu mới, chưa được công bố | **Không** |
| `REPORT_A` / `REPORT_B` | Hai vùng báo cáo luân phiên; một vùng đang hoạt động, một vùng chuẩn bị bản mới | Chỉ vùng được con trỏ chọn |
| `_CONTROL` | Chứa batch kỳ vọng, số dòng, tổng tiền, ngày dữ liệu và vùng đang hoạt động | Dùng để điều khiển và hiển thị trạng thái |
| `PUBLISH_LOG` | Nhật ký từng lần kiểm tra và công bố | Không |
| `PUBLISHED_DATA` | Named range trỏ tới phiên dữ liệu đã công bố | **Có** |

**Staging không phải nơi lưu bản cuối.** Người dùng có thể xem và điều tra staging, nhưng báo cáo chính thức chỉ đọc vùng được công bố.

## 3. Vì sao không ghi thẳng dữ liệu mới vào sheet báo cáo?

Một cách làm dễ viết nhưng rủi ro là:

```javascript
function updateReport() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const report = ss.getSheetByName('REPORT');
  const rows = getNewRows_();

  report.clearContents();
  report.getRange(1, 1, rows.length, rows[0].length)
    .setValues(rows);
}
```

Nếu nguồn trả về mảng rỗng, dữ liệu sai cấu trúc, script bị ngắt hoặc `setValues` thất bại sau khi xóa nội dung, sheet đang được dùng có thể mất dữ liệu. Cách này cũng không có bước đối soát hoặc bằng chứng rằng kết quả mới đầy đủ.

Quy trình có staging giúp:

- Giữ bản hiện hành trong lúc kiểm tra dữ liệu mới.
- Phát hiện lỗi trước khi dashboard nhìn thấy dữ liệu.
- Đối chiếu với số dòng và tổng tiền do nguồn cung cấp độc lập.
- Ghi rõ batch nào được chấp nhận, batch nào bị từ chối.
- Tái hiện nguyên nhân khi một lần cập nhật không đạt.

Một điểm cần hiểu rõ: **Google Apps Script không cung cấp một transaction bao trùm mọi thao tác trên nhiều sheet**. Vì vậy, `clearContents()` rồi `setValues()` trên đúng sheet đang hoạt động không phải một lần công bố nguyên tử. Bài này dùng hai vùng báo cáo luân phiên và chuyển một con trỏ named range sau khi dữ liệu mới đã được ghi, đọc lại và xác minh.

## 4. Thiết kế workbook mẫu

Tạo một Google Spreadsheet có các sheet sau. Tên sheet được giữ cố định để script có thể kiểm tra đúng vùng.

| Sheet | Nội dung |
|---|---|
| `_STAGING` | Dữ liệu tạm mới, do connector/quy trình nạp ghi vào |
| `_CONTROL` | Giá trị kỳ vọng và tên vùng báo cáo đang hoạt động |
| `REPORT_A` | Vùng công bố A |
| `REPORT_B` | Vùng công bố B |
| `PUBLISH_LOG` | Nhật ký công bố |

### 4.1. Cấu trúc staging

Hàng 1 của `_STAGING` có đúng bảy tiêu đề theo thứ tự:

| Cột | Header | Kiểu mong muốn | Quy tắc |
|---|---|---|---|
| A | `event_id` | Text | Không rỗng, duy nhất trong snapshot |
| B | `business_date` | Date | Ngày nghiệp vụ hợp lệ |
| C | `channel_id` | Text | `POS` hoặc `WEB` trong ví dụ |
| D | `event_type` | Text | `SALE` hoặc `REFUND` |
| E | `net_effect_vnd` | Number nguyên | SALE không âm; REFUND không dương |
| F | `source_batch` | Text | Phải khớp batch kỳ vọng |
| G | `quality_status` | Text | Phải là `VALID` |

Trong bài này, `quality_status=VALID` có nghĩa bản ghi đã vượt qua kiểm tra upstream, bao gồm việc refund đã được duyệt. Nếu hệ thống thực tế cần phân biệt `APPROVED`, `PENDING`, `REJECTED`, hãy thêm cột trạng thái theo hợp đồng dữ liệu đã duyệt và cập nhật schema kiểm tra tương ứng.

Staging được thiết kế là **snapshot đầy đủ của phạm vi báo cáo đang chuẩn bị công bố**, không phải một phần dữ liệu tăng thêm để nối vào báo cáo cũ. Nếu quy trình của bạn chỉ nạp delta, cần một bước hợp nhất/deduplicate với dữ liệu đã công bố trước khi tạo snapshot đầy đủ.

### 4.2. Cấu trúc sheet CONTROL

Nhập các giá trị sau ở cột A:B:

| Ô | Cột A | Cột B: ví dụ |
|---|---|---|
| A2:B2 | `expected_batch_id` | `BATCH_20261130_01` |
| A3:B3 | `expected_row_count` | `8` |
| A4:B4 | `expected_total_net_vnd` | `4.600.000` |
| A5:B5 | `expected_as_of_date` | Ngày 30/11/2026, kiểu Date |
| A6:B6 | `active_report_sheet` | `REPORT_A` |
| A7:B7 | `expected_period_start` | Ngày 01/11/2026, kiểu Date |

Các giá trị kỳ vọng phải đến từ **manifest, control query hoặc nguồn kiểm soát độc lập**. Không tính `expected_total_net_vnd` bằng chính vùng staging rồi dùng nó để xác nhận staging; như vậy chỉ là so một giá trị với chính nó.

`expected_row_count` là số dòng thuộc snapshot được phép công bố. `expected_total_net_vnd` là tổng tác động thuần của cùng tập dữ liệu và cùng phạm vi. `expected_period_start` và `expected_as_of_date` xác định hai đầu phạm vi nghiệp vụ; `expected_as_of_date` không phải thời điểm script chạy.

### 4.3. Khởi tạo hai vùng công bố

1. Tạo hai sheet `REPORT_A` và `REPORT_B`.
2. Đặt hàng tiêu đề chuẩn ở hàng 1 của `REPORT_A`.
3. Tạo named range tên **`PUBLISHED_DATA`** trỏ tới vùng báo cáo hiện hành, ban đầu là `REPORT_A!A1:G2` hoặc vùng phù hợp.
4. Đặt `_CONTROL!B6` là `REPORT_A` để chỉ ra sheet đang hoạt động.
5. Tạo sheet `PUBLISH_LOG` với mười header:

```text
prepared_at | batch_id | report_sheet | row_count | net_total_vnd
data_as_of | actor | status | status_updated_at | note
```

Named range `PUBLISHED_DATA` là **điểm đọc duy nhất của dashboard**. Công thức hoặc biểu đồ không nên tự chọn `REPORT_A` hay `REPORT_B` vì như vậy người dùng có thể vô tình đọc nhầm vùng đang được chuẩn bị.

Hai sheet REPORT_A và REPORT_B phải dành riêng cho snapshot. Script gọi `clearContents()` trên toàn bộ sheet đích chưa hoạt động trước khi ghi; không đặt ghi chú, công thức dashboard hoặc dữ liệu khác vào hai sheet này.

Ví dụ một bảng tổng hợp trong sheet Dashboard:

```excel
=QUERY(
  PUBLISHED_DATA,
  "select Col3, sum(Col5)
   where Col1 is not null
   group by Col3
   label sum(Col5) 'Actual net VND'",
  1
)
```

Khi script chuyển named range sang phiên mới, công thức đọc `PUBLISHED_DATA` sẽ tham chiếu vùng mới. Hãy kiểm tra các biểu đồ và công thức phụ thuộc named range trong chính workbook trước khi vận hành.

## 5. Bộ dữ liệu mẫu và các kiểm soát kỳ vọng

Giả sử snapshot tháng 11/2026 có tám sự kiện:

| event_id | business_date | channel_id | event_type | net_effect_vnd | source_batch | quality_status |
|---|---|---|---|---:|---|---|
| S-001 | 03/11/2026 | POS | SALE | 1.100.000 | BATCH_20261130_01 | VALID |
| S-002 | 04/11/2026 | POS | SALE | 750.000 | BATCH_20261130_01 | VALID |
| S-003 | 10/11/2026 | WEB | SALE | 810.000 | BATCH_20261130_01 | VALID |
| S-004 | 15/11/2026 | WEB | SALE | 600.000 | BATCH_20261130_01 | VALID |
| R-005 | 20/11/2026 | WEB | REFUND | −150.000 | BATCH_20261130_01 | VALID |
| S-006 | 22/11/2026 | POS | SALE | 500.000 | BATCH_20261130_01 | VALID |
| S-007 | 25/11/2026 | WEB | SALE | 360.000 | BATCH_20261130_01 | VALID |
| S-008 | 28/11/2026 | POS | SALE | 630.000 | BATCH_20261130_01 | VALID |

Các giá trị kiểm soát:

```text
Expected row count = 8
Expected net total = 4.600.000 VND
Expected batch = BATCH_20261130_01
Expected as_of = 30/11/2026

POS = 1.100.000 + 750.000 + 500.000 + 630.000
    = 2.980.000 VND

WEB = 810.000 + 600.000 - 150.000 + 360.000
    = 1.620.000 VND

Grand total = 2.980.000 + 1.620.000
            = 4.600.000 VND.
```

Một batch có thể có đúng tám dòng và đúng tổng 4.600.000 nhưng vẫn sai nếu một giao dịch bị thiếu và một giao dịch khác bị lặp với giá trị bù trừ. Vì vậy cần kiểm **khóa duy nhất và phạm vi**, không chỉ kiểm tổng.

## 6. Các lớp kiểm tra trước khi publish

### 6.1. Kiểm tra cấu trúc (schema)

- Sheet staging có tồn tại.
- Có đúng số cột dự kiến.
- Header đúng tên và đúng thứ tự.
- Không thiếu tiêu đề hoặc tự ý đổi tên.
- Không có công thức nằm trong vùng dữ liệu nếu hợp đồng staging yêu cầu values-only.

Schema sai phải làm lần công bố thất bại. Không nên tự đoán rằng cột thứ năm đổi tên vẫn là số tiền hoặc tự sắp lại cột khi nguồn thay đổi.

### 6.2. Kiểm tra kiểu dữ liệu

- `event_id`, `channel_id`, `event_type`, `source_batch`, `quality_status` là Text.
- `business_date` là Date hợp lệ, không phải chuỗi ngày.
- `net_effect_vnd` là Number nguyên an toàn trong giới hạn số của JavaScript.
- Không có ô chứa lỗi hiển thị như `#REF!`, `#N/A`, `#VALUE!`, `#DIV/0!`.

Giữ mã định danh ở dạng Text, kể cả khi chỉ gồm chữ số hoặc có số 0 đầu. Không ép mã giao dịch thành Number để so sánh.

### 6.3. Kiểm tra khóa và phạm vi

- `event_id` không rỗng.
- Không trùng `event_id` trong snapshot.
- `source_batch` của từng dòng khớp batch được duyệt.
- `business_date` không vượt `expected_as_of_date`.
- Kênh và loại sự kiện nằm trong danh sách được phép.
- Snapshot có số dòng đúng với control.

Nếu nguồn có khóa chỉ duy nhất trong từng hệ thống, khóa thực tế có thể phải là tổ hợp `source_system + event_id`. Bài mẫu dùng `event_id` duy nhất toàn nguồn; hãy điều chỉnh theo hợp đồng dữ liệu thực tế.

### 6.4. Kiểm tra logic nghiệp vụ

- SALE có tác động thuần không âm trong ví dụ.
- REFUND có tác động thuần không dương.
- Chỉ bản ghi `VALID` được đưa vào snapshot công bố.
- Ngày nghiệp vụ và batch thuộc cùng phạm vi báo cáo.
- Không nhân Plan theo số giao dịch.
- Không gộp số 0 hợp lệ thành ô trống hoặc lỗi.

Các quy tắc dấu là giả định của bộ dữ liệu mẫu. Nếu doanh nghiệp có điều chỉnh doanh thu âm, chargeback, hủy bán hoặc nhiều loại bút toán, hãy định nghĩa loại sự kiện và dấu theo hợp đồng kế toán/BI được duyệt.

### 6.5. Đối soát control totals

So sánh:

- Số dòng thực tế với `expected_row_count`.
- Tổng `net_effect_vnd` thực tế với `expected_total_net_vnd`.
- Batch trên từng dòng với `expected_batch_id`.
- Ngày nghiệp vụ lớn nhất với `expected_as_of_date`.
- Có thể mở rộng sang tổng theo kênh, cửa hàng, loại sự kiện và số lượng refund.

Control total phải đến từ một phép kiểm độc lập, ví dụ manifest của pipeline hoặc truy vấn kiểm soát riêng. Hai truy vấn cùng dùng một điều kiện lọc sai có thể cùng khớp nhưng vẫn sai nghiệp vụ.

## 7. Apps Script: kiểm tra và công bố snapshot bằng hai vùng luân phiên

Ví dụ sau giả định Apps Script được gắn với spreadsheet và các sheet, named range đã được khởi tạo theo phần 4. Staging là values-only; công thức phải được tính/kiểm tra ở bước upstream rồi ghi giá trị vào staging trước khi gọi hàm công bố.

Script thực hiện:

1. Lấy document lock để ngăn hai lần publish chạy đồng thời.
2. Đọc control và staging.
3. Kiểm tra schema, formula, lỗi, kiểu, khóa, batch, ngày và tổng tiền.
4. Chọn sheet báo cáo đang không hoạt động.
5. Ghi snapshot vào sheet đó và đọc lại toàn bộ vùng.
6. Chỉ sau khi readback đạt mới chuyển named range PUBLISHED_DATA.
7. Cập nhật con trỏ trong CONTROL và nhật ký.

```javascript
const CFG = Object.freeze({
  STAGING: '_STAGING',
  CONTROL: '_CONTROL',
  REPORT_A: 'REPORT_A',
  REPORT_B: 'REPORT_B',
  LOG: 'PUBLISH_LOG',
  PUBLISHED_RANGE: 'PUBLISHED_DATA',
  MAX_ROWS: 50000,
  CONTROL_ACTIVE_SHEET: 'B6'
});

const HEADERS = Object.freeze([
  'event_id',
  'business_date',
  'channel_id',
  'event_type',
  'net_effect_vnd',
  'source_batch',
  'quality_status'
]);

const LOG_HEADERS = Object.freeze([
  'prepared_at',
  'batch_id',
  'report_sheet',
  'row_count',
  'net_total_vnd',
  'data_as_of',
  'actor',
  'status',
  'status_updated_at',
  'note'
]);

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('BI Controls')
    .addItem('Kiểm tra và công bố snapshot', 'publishValidatedSnapshot')
    .addToUi();
}

function publishValidatedSnapshot() {
  const ui = SpreadsheetApp.getUi();
  const lock = LockService.getDocumentLock();

  if (!lock) {
    throw new Error(
      'Không lấy được DocumentLock. Hãy kiểm tra script có được gắn với spreadsheet.'
    );
  }

  if (!lock.tryLock(30000)) {
    ui.alert(
      'Chưa thể công bố',
      'Một tiến trình cập nhật khác đang giữ khóa. Hãy kiểm tra nhật ký rồi thử lại.',
      ui.ButtonSet.OK
    );
    return;
  }

  try {
    const result = buildAndPublish_();
    ui.alert(
      'Đã công bố snapshot',
      'Batch: ' + result.batchId +
        '\nSheet: ' + result.reportSheet +
        '\nSố dòng: ' + result.rowCount +
        '\nActual thuần: ' + result.netTotal.toLocaleString('vi-VN') + ' VND',
      ui.ButtonSet.OK
    );
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    ui.alert(
      'Không thể xác nhận công bố',
      message,
      ui.ButtonSet.OK
    );
    throw err;
  } finally {
    lock.releaseLock();
  }
}

function buildAndPublish_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  if (!ss) {
    throw new Error('Không tìm thấy spreadsheet đang hoạt động.');
  }

  const staging = requireSheet_(ss, CFG.STAGING);
  const control = requireSheet_(ss, CFG.CONTROL);
  const log = requireSheet_(ss, CFG.LOG);
  const namedRange = requireNamedRange_(ss, CFG.PUBLISHED_RANGE);

  validateLogHeader_(log);

  const controls = readControls_(control);
  const oldRange = namedRange.getRange();
  const oldSheetName = oldRange.getSheet().getName();

  if (controls.activeSheet !== oldSheetName) {
    throw new Error(
      'CONTROL!B6 không khớp sheet mà PUBLISHED_DATA đang trỏ tới. ' +
      'Hãy điều tra trạng thái công bố trước khi chạy lại.'
    );
  }

  if (![CFG.REPORT_A, CFG.REPORT_B].includes(oldSheetName)) {
    throw new Error('PUBLISHED_DATA đang trỏ tới sheet không được phép.');
  }

  const targetName = oldSheetName === CFG.REPORT_A
    ? CFG.REPORT_B
    : CFG.REPORT_A;
  const target = requireSheet_(ss, targetName);

  const snapshot = readAndValidateStaging_(
    staging,
    controls,
    ss.getSpreadsheetTimeZone()
  );

  writeAndVerifyTarget_(target, snapshot.values);

  const logRow = appendPreparedLog_(
    log,
    controls,
    targetName,
    snapshot.rowCount,
    snapshot.netTotal
  );

  try {
    // Điểm công bố: dashboard đọc named range này.
    namedRange.setRange(
      target.getRange(1, 1, snapshot.values.length, HEADERS.length)
    );
    SpreadsheetApp.flush();

    // Ô này là metadata giúp người vận hành nhìn thấy sheet đang hoạt động.
    control.getRange(CFG.CONTROL_ACTIVE_SHEET).setValue(targetName);
    SpreadsheetApp.flush();
  } catch (switchError) {
    let rollbackMessage = '';
    let rollbackSucceeded = false;
    try {
      namedRange.setRange(oldRange);
      control.getRange(CFG.CONTROL_ACTIVE_SHEET).setValue(oldSheetName);
      SpreadsheetApp.flush();
      rollbackSucceeded = true;
    } catch (rollbackError) {
      rollbackMessage =
        ' Rollback cũng thất bại: ' + rollbackError.message +
        '. Cần kiểm tra named range và CONTROL!B6 thủ công trước lần chạy tiếp.';
      try {
        updateLogStatus_(
          log,
          logRow,
          'REVIEW_REQUIRED',
          switchError.message + rollbackMessage
        );
      } catch (ignored) {
        // Giữ nguyên lỗi gốc; nhật ký cần được kiểm tra thủ công.
      }
    }
    if (rollbackSucceeded) {
      try {
        updateLogStatus_(log, logRow, 'FAILED', switchError.message);
      } catch (logError) {
        rollbackMessage =
          ' Con trỏ đã rollback về phiên cũ, nhưng log vẫn PREPARED vì không cập nhật được: ' +
          logError.message + '. Hãy đối chiếu named range và hoàn tất nhật ký thủ công.';
      }
    }
    throw new Error(
      'Không hoàn tất bước chuyển con trỏ công bố: ' +
      switchError.message + rollbackMessage
    );
  }

  try {
    updateLogStatus_(
      log,
      logRow,
      'PUBLISHED',
      'Readback PASS; PUBLISHED_DATA đã chuyển sang ' + targetName
    );
  } catch (logError) {
    // Dữ liệu đã được công bố; chỉ trạng thái nhật ký chưa được cập nhật.
    throw new Error(
      'PUBLISHED_BUT_LOG_PENDING: dữ liệu đã được công bố ở ' +
      targetName + ', nhưng không cập nhật được PUBLISH_LOG. ' +
      'Không chạy lại ngay; hãy kiểm tra dòng nhật ký PREPARED. ' +
      logError.message
    );
  }

  return {
    batchId: controls.batchId,
    reportSheet: targetName,
    rowCount: snapshot.rowCount,
    netTotal: snapshot.netTotal
  };
}

function readControls_(sheet) {
  const values = sheet.getRange('B2:B7').getValues().map(row => row[0]);
  const batchId = values[0];
  const expectedRows = values[1];
  const expectedTotal = values[2];
  const asOfDate = values[3];
  const activeSheet = values[4];
  const periodStartDate = values[5];

  if (typeof batchId !== 'string' || !batchId.trim()) {
    throw new Error('CONTROL!B2 phải là batch ID dạng Text.');
  }
  if (!Number.isInteger(expectedRows) || expectedRows <= 0) {
    throw new Error('CONTROL!B3 phải là số dòng nguyên dương.');
  }
  if (!Number.isSafeInteger(expectedTotal)) {
    throw new Error('CONTROL!B4 phải là tổng VND dạng số nguyên an toàn.');
  }
  if (!isValidDate_(asOfDate)) {
    throw new Error('CONTROL!B5 phải là ô Date hợp lệ, không phải chuỗi ngày.');
  }
  if (!isValidDate_(periodStartDate)) {
    throw new Error('CONTROL!B7 phải là ngày bắt đầu kỳ kiểu Date.');
  }
  if (periodStartDate.getTime() > asOfDate.getTime()) {
    throw new Error('CONTROL!B7 không được sau CONTROL!B5.');
  }
  if (![CFG.REPORT_A, CFG.REPORT_B].includes(activeSheet)) {
    throw new Error('CONTROL!B6 phải là REPORT_A hoặc REPORT_B.');
  }

  return {
    batchId: batchId.trim(),
    expectedRows: expectedRows,
    expectedTotal: expectedTotal,
    asOfDate: asOfDate,
    activeSheet: activeSheet,
    periodStartDate: periodStartDate
  };
}

function readAndValidateStaging_(sheet, controls, timeZone) {
  const lastRow = sheet.getLastRow();
  const lastColumn = sheet.getLastColumn();

  if (lastColumn !== HEADERS.length) {
    throw new Error(
      'STAGING có ' + lastColumn + ' cột; yêu cầu đúng ' +
      HEADERS.length + ' cột.'
    );
  }
  if (lastRow < 2) {
    throw new Error('STAGING chưa có dòng dữ liệu.');
  }

  const actualHeaders = sheet.getRange(1, 1, 1, HEADERS.length)
    .getDisplayValues()[0]
    .map(value => value.trim());
  if (actualHeaders.some((value, index) => value !== HEADERS[index])) {
    throw new Error(
      'Header STAGING sai. Yêu cầu: ' + HEADERS.join(' | ')
    );
  }

  const rowCount = lastRow - 1;
  if (rowCount > CFG.MAX_ROWS) {
    throw new Error(
      'Snapshot có ' + rowCount + ' dòng, vượt giới hạn mẫu ' +
      CFG.MAX_ROWS + '. Hãy xử lý ở BigQuery/ETL hoặc thiết kế batch phù hợp.'
    );
  }

  const dataRange = sheet.getRange(2, 1, rowCount, HEADERS.length);
  const values = dataRange.getValues();
  const displays = dataRange.getDisplayValues();
  const formulas = dataRange.getFormulas();
  const issues = [];
  let issueCount = 0;
  let netTotal = 0;
  const seenIds = new Set();
  const asOfKey = dateKey_(controls.asOfDate, timeZone);
  const periodStartKey = dateKey_(controls.periodStartDate, timeZone);
  const errorPattern = /^#(?:REF!|N\/A|VALUE!|DIV\/0!|NAME\?|NUM!|NULL!|ERROR!)/i;

  function addIssue(message) {
    issueCount++;
    if (issues.length < 40) issues.push(message);
  }

  for (let r = 0; r < rowCount; r++) {
    const rowNumber = r + 2;
    const row = values[r];

    for (let c = 0; c < HEADERS.length; c++) {
      if (formulas[r][c]) {
        addIssue('Hàng ' + rowNumber + ': ô ' +
          HEADERS[c] + ' chứa công thức; STAGING phải là values-only.');
      }
      if (errorPattern.test(displays[r][c])) {
        addIssue('Hàng ' + rowNumber + ': ' +
          HEADERS[c] + ' hiển thị lỗi ' + displays[r][c] + '.');
      }
    }

    const eventId = row[0];
    const businessDate = row[1];
    const channel = row[2];
    const eventType = row[3];
    const amount = row[4];
    const sourceBatch = row[5];
    const qualityStatus = row[6];

    if (typeof eventId !== 'string' ||
        !eventId.trim() ||
        eventId !== eventId.trim()) {
      addIssue('Hàng ' + rowNumber + ': event_id phải là Text không rỗng, không có khoảng trắng đầu/cuối.');
    } else if (seenIds.has(eventId)) {
      addIssue('Hàng ' + rowNumber + ': event_id bị trùng: ' + eventId + '.');
    } else {
      seenIds.add(eventId);
    }

    if (!isValidDate_(businessDate)) {
      addIssue('Hàng ' + rowNumber + ': business_date phải là Date thật.');
    } else {
      const businessDateKey = dateKey_(businessDate, timeZone);
      if (businessDateKey < periodStartKey) {
        addIssue('Hàng ' + rowNumber + ': business_date trước expected_period_start.');
      }
      if (businessDateKey > asOfKey) {
        addIssue('Hàng ' + rowNumber + ': business_date vượt expected_as_of_date.');
      }
    }

    if (!['POS', 'WEB'].includes(channel)) {
      addIssue('Hàng ' + rowNumber + ': channel_id không thuộc POS/WEB.');
    }
    if (!['SALE', 'REFUND'].includes(eventType)) {
      addIssue('Hàng ' + rowNumber + ': event_type không thuộc SALE/REFUND.');
    }

    if (!Number.isSafeInteger(amount)) {
      addIssue('Hàng ' + rowNumber + ': net_effect_vnd phải là số nguyên an toàn.');
    } else {
      netTotal += amount;
      if (!Number.isSafeInteger(netTotal)) {
        addIssue('Tổng net_effect_vnd vượt giới hạn số nguyên an toàn.');
      }
      if (eventType === 'SALE' && amount < 0) {
        addIssue('Hàng ' + rowNumber + ': SALE có net_effect_vnd âm.');
      }
      if (eventType === 'REFUND' && amount > 0) {
        addIssue('Hàng ' + rowNumber + ': REFUND phải có net_effect_vnd âm hoặc bằng 0.');
      }
    }

    if (sourceBatch !== controls.batchId) {
      addIssue('Hàng ' + rowNumber + ': source_batch không khớp batch kỳ vọng.');
    }
    if (qualityStatus !== 'VALID') {
      addIssue('Hàng ' + rowNumber + ': quality_status phải là VALID.');
    }
  }

  if (rowCount !== controls.expectedRows) {
    addIssue(
      'Sai số dòng: thực tế ' + rowCount +
      ', kỳ vọng ' + controls.expectedRows + '.'
    );
  }
  if (netTotal !== controls.expectedTotal) {
    addIssue(
      'Sai control total: thực tế ' + netTotal +
      ', kỳ vọng ' + controls.expectedTotal + ' VND.'
    );
  }

  if (issueCount > 0) {
    throw new Error(
      'STAGING không đạt kiểm tra (' + issueCount + ' lỗi):\n- ' +
      issues.join('\n- ') +
      (issueCount > issues.length ? '\n- ... còn ' +
        (issueCount - issues.length) + ' lỗi khác.' : '')
    );
  }

  return {
    values: [HEADERS.slice()].concat(values),
    rowCount: rowCount,
    netTotal: netTotal
  };
}

function writeAndVerifyTarget_(sheet, values) {
  const rowCount = values.length;
  const columnCount = HEADERS.length;

  if (sheet.getMaxRows() < rowCount) {
    sheet.insertRowsAfter(
      sheet.getMaxRows(),
      rowCount - sheet.getMaxRows()
    );
  }
  if (sheet.getMaxColumns() < columnCount) {
    sheet.insertColumnsAfter(
      sheet.getMaxColumns(),
      columnCount - sheet.getMaxColumns()
    );
  }

  // Đây là sheet chưa hoạt động; vùng PUBLISHED_DATA hiện tại vẫn được giữ nguyên.
  sheet.clearContents();
  sheet.getRange(1, 1, rowCount, columnCount).setValues(values);
  SpreadsheetApp.flush();

  const readBack = sheet.getRange(1, 1, rowCount, columnCount).getValues();
  if (readBack.length !== values.length) {
    throw new Error('Readback sai số hàng ở vùng báo cáo chưa hoạt động.');
  }

  for (let r = 0; r < values.length; r++) {
    for (let c = 0; c < columnCount; c++) {
      if (!sameCellValue_(values[r][c], readBack[r][c])) {
        throw new Error(
          'Readback không khớp tại ' +
          sheet.getName() + '!' +
          columnToLetter_(c + 1) + (r + 1) + '.'
        );
      }
    }
  }

  const readBackTotal = readBack.slice(1).reduce(
    (sum, row) => sum + row[4],
    0
  );
  const expectedTotal = values.slice(1).reduce(
    (sum, row) => sum + row[4],
    0
  );
  if (readBackTotal !== expectedTotal) {
    throw new Error('Readback control total không khớp sau khi ghi.');
  }
}

function appendPreparedLog_(log, controls, targetName, rowCount, netTotal) {
  const rowNumber = log.getLastRow() + 1;
  const timeZone = SpreadsheetApp.getActiveSpreadsheet()
    .getSpreadsheetTimeZone();
  log.getRange(rowNumber, 1, 1, LOG_HEADERS.length).setValues([[
    new Date(),
    controls.batchId,
    targetName,
    rowCount,
    netTotal,
    Utilities.formatDate(controls.asOfDate, timeZone, 'yyyy-MM-dd'),
    activeUserEmail_(),
    'PREPARED',
    new Date(),
    'Validation and readback PASS; waiting for pointer switch.'
  ]]);
  SpreadsheetApp.flush();
  return rowNumber;
}

function updateLogStatus_(log, rowNumber, status, note) {
  log.getRange(rowNumber, 8).setValue(status);
  log.getRange(rowNumber, 9).setValue(new Date());
  log.getRange(rowNumber, 10).setValue(String(note || '').slice(0, 1000));
  SpreadsheetApp.flush();
}

function validateLogHeader_(sheet) {
  const actual = sheet.getRange(1, 1, 1, LOG_HEADERS.length)
    .getDisplayValues()[0]
    .map(value => value.trim());
  if (actual.some((value, index) => value !== LOG_HEADERS[index])) {
    throw new Error('Header PUBLISH_LOG không đúng schema đã định nghĩa.');
  }
}

function requireSheet_(ss, name) {
  const sheet = ss.getSheetByName(name);
  if (!sheet) throw new Error('Thiếu sheet bắt buộc: ' + name + '.');
  return sheet;
}

function requireNamedRange_(ss, name) {
  const namedRange = ss.getNamedRanges()
    .find(item => item.getName() === name);
  if (!namedRange) {
    throw new Error('Thiếu named range bắt buộc: ' + name + '.');
  }
  return namedRange;
}

function isValidDate_(value) {
  return value instanceof Date && !isNaN(value.getTime());
}

function dateKey_(value, timeZone) {
  return Utilities.formatDate(value, timeZone, 'yyyy-MM-dd');
}

function sameCellValue_(a, b) {
  if (a instanceof Date && b instanceof Date) {
    return a.getTime() === b.getTime();
  }
  return a === b;
}

function columnToLetter_(column) {
  let result = '';
  let value = column;
  while (value > 0) {
    const remainder = (value - 1) % 26;
    result = String.fromCharCode(65 + remainder) + result;
    value = Math.floor((value - 1) / 26);
  }
  return result;
}

function activeUserEmail_() {
  try {
    return Session.getActiveUser().getEmail() || 'UNAVAILABLE';
  } catch (err) {
    return 'UNAVAILABLE';
  }
}
```

Đoạn mã là mẫu triển khai cho workbook có cấu trúc đã nêu. Cần tạo sheet và named range đúng tên, cấp quyền Apps Script/Sheets theo chính sách tổ chức, sau đó thử trên một bản sao trước khi dùng với báo cáo thật.

## 8. Đọc mã theo từng lớp kiểm tra

### 8.1. LockService ngăn công bố đồng thời

```javascript
const lock = LockService.getDocumentLock();
if (!lock.tryLock(30000)) {
  throw new Error('Một tiến trình khác đang cập nhật.');
}
```

Nếu hai người cùng chạy script, một tiến trình có thể ghi `REPORT_B` trong khi tiến trình khác cũng đang chuẩn bị `REPORT_B`. `DocumentLock` giúp tuần tự hóa các lần chạy trong cùng tài liệu. Khóa phải được giải phóng trong `finally`, kể cả khi có lỗi.

Lock không khóa người dùng chỉnh sửa trực tiếp ô trong spreadsheet. Vì vậy nên bảo vệ các sheet hệ thống, hạn chế quyền sửa staging/control và chỉ cho phép cập nhật qua quy trình được giao.

### 8.2. Đọc dữ liệu theo lô

Script dùng một lần `getValues()`, `getDisplayValues()` và `getFormulas()` cho toàn bộ vùng staging. Đọc theo vùng thay vì gọi `getValue()` từng ô giúp giảm số lần giao tiếp với dịch vụ Sheets.

Ba góc nhìn có vai trò khác nhau:

- `getValues()` đọc giá trị thực đã được Sheets lưu.
- `getDisplayValues()` đọc nội dung đang hiển thị, hữu ích để nhận diện chuỗi lỗi và định dạng.
- `getFormulas()` cho biết ô có công thức hay không.

Trong ví dụ, staging bắt buộc là values-only. Nếu cần công thức tính cột trung gian, hãy kiểm tra công thức ở bước riêng, sau đó ghi **giá trị đã xác minh** vào staging.

### 8.3. Kiểm tra schema trước khi duyệt dòng

Header sai phải dừng sớm. Nếu cột `net_effect_vnd` bị đổi vị trí, script không được âm thầm đọc nhầm `source_batch` thành số tiền.

Ví dụ kiểm tra:

```javascript
const expected = [
  'event_id', 'business_date', 'channel_id',
  'event_type', 'net_effect_vnd',
  'source_batch', 'quality_status'
];

const actual = sheet.getRange(1, 1, 1, expected.length)
  .getDisplayValues()[0];

if (actual.some((value, index) => value.trim() !== expected[index])) {
  throw new Error('Schema không khớp.');
}
```

Schema nên là một hợp đồng có phiên bản. Khi cần thêm cột, thay đổi tên hoặc kiểu, cập nhật cả producer, validator, dashboard và bài kiểm thử; không chỉ đổi header ở một sheet.

### 8.4. Kiểm tra ngày theo múi giờ bảng tính

Ngày trong Sheets có thể được trả về Apps Script dưới dạng đối tượng `Date`. Ví dụ chuẩn hóa thành khóa ngày:

```javascript
const tz = ss.getSpreadsheetTimeZone();
const key = Utilities.formatDate(dateValue, tz, 'yyyy-MM-dd');
```

Không so sánh chuỗi ngày hiển thị kiểu `dd/MM/yyyy` theo thứ tự chữ cái. So sánh `yyyy-MM-dd` sau khi xác nhận timezone, hoặc chuẩn hóa thành timestamp theo một quy tắc rõ ràng. Với báo cáo theo ngày, cần thống nhất `business_date` và múi giờ nghiệp vụ.

### 8.5. Khóa trùng phải được kiểm trước khi cộng

`Set` giúp nhận diện `event_id` đã gặp:

```javascript
const seen = new Set();
if (seen.has(eventId)) {
  issues.push('Duplicate event_id: ' + eventId);
} else {
  seen.add(eventId);
}
```

Không dùng `order_id` thay cho `event_id` nếu một đơn có thể có nhiều dòng bán và một dòng hoàn. Grain và khóa phải phản ánh đúng sự kiện mà bảng fact lưu trữ.

## 9. Tách lỗi dữ liệu khỏi lỗi công bố

Không phải mọi lỗi đều nên được xử lý giống nhau. Có thể chia thành:

| Nhóm | Ví dụ | Hành động |
|---|---|---|
| Lỗi cấu trúc | Thiếu cột, đổi header, sheet không tồn tại | Dừng trước khi ghi vùng công bố |
| Lỗi dữ liệu | ID rỗng/trùng, ngày sai, số tiền Text | Từ chối snapshot, ghi dòng lỗi để xử lý |
| Lỗi nghiệp vụ | Refund dương, SALE âm ngoài quy tắc | Từ chối và yêu cầu chủ KPI xác minh |
| Lỗi đối soát | Số dòng hoặc tổng tiền lệch control | Không chuyển con trỏ công bố |
| Lỗi ghi vùng đích | Thiếu hàng, quota, lỗi setValues | Giữ vùng hiện hành; điều tra vùng chưa hoạt động |
| Lỗi chuyển con trỏ | Named range hoặc CONTROL không cập nhật | Rollback nếu có thể, ghi REVIEW_REQUIRED nếu rollback lỗi |
| Lỗi nhật ký sau publish | Dữ liệu đã công bố nhưng log còn PREPARED | Không publish lại ngay; đối chiếu con trỏ và hoàn tất log |

**Không biến mọi ngoại lệ thành 0 hoặc chuỗi rỗng.** Dòng không hợp lệ cần được giữ trong vùng quarantine/exception để người quản lý biết số lượng và giá trị bị loại.

### 9.1. Ghi lỗi theo dòng

Với dữ liệu lớn, thay vì chỉ ném một thông báo dài, có thể ghi danh sách lỗi vào sheet `VALIDATION_ERRORS` riêng. Một dòng lỗi nên có:

| Trường | Nội dung |
|---|---|
| `run_id` | Mã lần kiểm tra |
| `batch_id` | Batch đang kiểm |
| `source_row` | Hàng nguồn |
| `event_id` | Khóa nếu đọc được |
| `field_name` | Cột có vấn đề |
| `error_code` | `DUPLICATE_ID`, `INVALID_DATE`, `UNMAPPED`, ... |
| `observed_value` | Giá trị đọc được, đã giới hạn độ dài |
| `detected_at` | Thời điểm phát hiện |

Không đưa thông tin nhạy cảm hoặc toàn bộ payload khách hàng vào log lỗi nếu không cần. Có thể chỉ lưu khóa và giá trị tối thiểu đủ để truy ngược nguồn.

## 10. Double-buffer: ghi vùng chưa hoạt động rồi mới chuyển con trỏ

Giả sử lần hiện tại `PUBLISHED_DATA` đang trỏ tới `REPORT_A`. Khi snapshot mới đạt kiểm tra:

1. Chọn `REPORT_B` làm vùng đích chưa hoạt động.
2. Xóa nội dung cũ của `REPORT_B`.
3. Ghi snapshot mới vào `REPORT_B`.
4. `flush()` để hoàn tất các thay đổi đang chờ.
5. Đọc lại vùng vừa ghi, so từng ô, số dòng và tổng tiền.
6. Ghi một dòng nhật ký `PREPARED`.
7. Chuyển named range `PUBLISHED_DATA` sang `REPORT_B`.
8. Cập nhật `_CONTROL!B6` thành `REPORT_B`.
9. Cập nhật log thành `PUBLISHED`.

Nếu bước 1–6 thất bại, dashboard vẫn đọc `REPORT_A`. Nếu bước chuyển con trỏ lỗi, script cố gắng đưa named range và CONTROL trở về vùng cũ. Nếu rollback cũng lỗi, trạng thái phải là `REVIEW_REQUIRED`; người vận hành cần kiểm tra con trỏ thực tế trước lần chạy kế tiếp.

### 10.1. Vì sao cần named range?

Nếu dashboard tham chiếu cố định `REPORT_A!A:G`, sau lần công bố tiếp theo nó có thể vẫn đọc bản cũ. Named range `PUBLISHED_DATA` đóng vai trò một **con trỏ logic**. Công thức và biểu đồ đọc qua tên này, còn script thay đổi vùng mà tên đó trỏ tới sau khi xác minh snapshot mới.

### 10.2. Double-buffer không thay thế sao lưu

Hai sheet luân phiên giữ bản đang hoạt động và bản chuẩn bị kế tiếp. Khi chạy lần thứ ba, vùng không hoạt động có thể bị ghi đè. Nếu cần lịch sử nhiều phiên hoặc khả năng phục hồi dài hạn, hãy lưu snapshot bất biến theo batch ở kho dữ liệu, Drive hoặc hệ thống lưu trữ được quản lý; đừng coi hai sheet luân phiên là kho lưu trữ lịch sử.

## 11. Readback là kiểm tra sau ghi

Không nên coi việc `setValues()` không ném lỗi là bằng chứng duy nhất. Sau khi ghi vào vùng chưa hoạt động, đọc lại dữ liệu:

```javascript
sheet.getRange(1, 1, values.length, values[0].length)
  .setValues(values);
SpreadsheetApp.flush();

const readBack = sheet.getRange(
  1, 1, values.length, values[0].length
).getValues();
```

Sau đó so sánh:

- Số hàng và số cột.
- Header đúng thứ tự.
- Giá trị từng ô, chú ý đối tượng Date.
- Số khóa duy nhất.
- Tổng tiền hoặc các control totals khác.

Trong script mẫu, `sameCellValue_` so thời gian của hai đối tượng Date và so trực tiếp các giá trị còn lại. Nếu dữ liệu có kiểu phức tạp hơn, cần định nghĩa cách so sánh chuẩn hóa riêng.

**Readback xác nhận nội dung đã ghi giống nội dung dự kiến**, nhưng không tự chứng minh nội dung đó đúng nghiệp vụ. Vì vậy nó phải đứng sau bước validate staging và đối soát độc lập.

## 12. Control totals cần độc lập với staging

Một số kiểm soát hữu ích:

| Kiểm soát | Ví dụ nguồn độc lập | Mục đích |
|---|---|---|
| Số dòng | Manifest của batch | Phát hiện thiếu hoặc thừa dòng |
| Tổng tiền | Truy vấn control riêng | Phát hiện sai phép tính hoặc thiếu nhóm |
| Số event duy nhất | Kiểm tra distinct key ở nguồn | Phát hiện bản gửi lại |
| Tổng theo kênh | Truy vấn group by channel | Phát hiện lọc nhầm kênh |
| Tổng SALE/REFUND | Truy vấn theo event_type | Phát hiện bỏ hoặc đảo dấu hoàn |
| Ngày lớn nhất | Metadata batch | Phát hiện dữ liệu chưa đủ đến mốc |
| Số dòng ngoại lệ | Bảng quarantine | Đảm bảo bản ghi bị loại vẫn được giải trình |

### 12.1. Vì sao chỉ so tổng tiền chưa đủ?

Giả sử staging thiếu giao dịch `+200.000` và đồng thời có một bản ghi thừa `+200.000`. Tổng tiền vẫn bằng control, nhưng tập sự kiện sai. Cần kiểm tra `event_id`, số dòng và các chiều phân tích quan trọng.

Tương tự, nếu một refund `−150.000` bị bỏ và một SALE khác bị giảm sai `150.000`, grand total có thể vẫn khớp. Kiểm theo `event_type`, kênh và batch giúp phát hiện chênh lệch có cấu trúc.

### 12.2. Kiểm tra phân nhóm

Có thể mở rộng CONTROL để chứa:

| Nhóm | Expected count | Expected total |
|---|---:|---:|
| POS / SALE | 4 | 2.980.000 |
| WEB / SALE | 3 | 1.770.000 |
| WEB / REFUND | 1 | −150.000 |

Validator cần tổng hợp thực tế theo cùng khóa nhóm rồi so sánh từng control row. Hãy dùng cùng phạm vi ngày, trạng thái, timezone và định nghĩa dấu. Đừng so tổng theo nhóm từ một nguồn đã áp dụng bộ lọc khác.

## 13. Xử lý dữ liệu lớn và giới hạn Apps Script

Ví dụ mã đặt giới hạn mẫu `MAX_ROWS=50000` để tránh đọc một vùng quá lớn trong một lần chạy. Đây là **giới hạn do người thiết kế chọn cho bài mẫu**, không phải giới hạn chung của Google Sheets hay Apps Script.

Khi dữ liệu lớn:

- Lọc và tổng hợp ở BigQuery trước khi đưa kết quả cần thiết về Sheets.
- Chỉ đọc/ghi theo lô thay vì thao tác từng ô.
- Hạn chế số lần gọi dịch vụ Spreadsheet.
- Giảm số cột và số hàng không cần thiết.
- Dùng một manifest/control query để đối soát.
- Đưa logic nặng hoặc dữ liệu lịch sử lớn sang SQL/ETL.

Không chia một snapshot thành nhiều lần ghi vào **vùng đang hoạt động** chỉ để né timeout; dashboard có thể thấy dữ liệu nửa cũ nửa mới. Nếu phải xử lý theo batch, hãy ghi tất cả các phần vào vùng chưa hoạt động, xác minh hoàn tất toàn bộ, rồi mới chuyển con trỏ.

## 14. Quyền truy cập, trigger và nhật ký vận hành

Apps Script chạy với quyền được cấp cho script và ngữ cảnh thực thi. Khi dùng trigger cài đặt, trigger thường chạy dưới danh tính người tạo trigger; thay đổi nhân sự hoặc quyền nguồn có thể làm refresh thất bại. Vì vậy:

- Dùng tài khoản sở hữu/quản trị theo chính sách tổ chức.
- Chỉ cấp quyền cần thiết cho nguồn và spreadsheet.
- Không nhúng mật khẩu, token hoặc khóa API vào mã nguồn.
- Không dùng log để ghi dữ liệu khách hàng nhạy cảm.
- Kiểm tra người có quyền sửa `CONTROL`, staging, named range và sheet báo cáo.
- Ghi lại ai chạy, batch nào, số dòng, tổng tiền, thời điểm và trạng thái.
- Theo dõi trigger lỗi và lần refresh bị bỏ lỡ.

`Session.getActiveUser().getEmail()` có thể trả chuỗi rỗng tùy ngữ cảnh bảo mật/tài khoản. Vì vậy script mẫu ghi `UNAVAILABLE` nếu không đọc được email; không được suy diễn rằng email trống nghĩa là không có người thực thi.

### 14.1. Không tự động công bố chỉ vì trigger chạy xong

Một trigger theo giờ có thể chạy khi batch nguồn chưa hoàn tất. Nếu cần công bố tự động, phải có cổng xác nhận nguồn đủ, manifest đúng batch, SLA, quyền và chính sách retry. Với báo cáo ảnh hưởng quyết định, có thể yêu cầu người phụ trách xác nhận trước khi chuyển con trỏ.

### 14.2. Ý nghĩa trạng thái nhật ký

| Status | Ý nghĩa |
|---|---|
| `PREPARED` | Dữ liệu đã validate và readback, chờ chuyển con trỏ |
| `PUBLISHED` | Named range đã chuyển và CONTROL đã cập nhật |
| `FAILED` | Chuyển con trỏ thất bại, rollback thành công |
| `REVIEW_REQUIRED` | Rollback hoặc trạng thái con trỏ chưa thể xác nhận |
| `PUBLISHED_BUT_LOG_PENDING` | Dữ liệu đã được công bố nhưng log chưa cập nhật được; cần đối chiếu thủ công |

Nếu gặp `PUBLISHED_BUT_LOG_PENDING`, **không chạy lại ngay**. Trước tiên kiểm tra `PUBLISHED_DATA`, `CONTROL!B6` và dòng `PREPARED` để tránh công bố lặp hoặc làm mất dấu lần chạy.

## 15. Thử nghiệm lỗi trước khi dùng báo cáo thật

Không chỉ thử trường hợp tốt. Hãy cố tình đưa lỗi vào staging trên một bản sao workbook:

| Ca kiểm thử | Thay đổi trong staging/control | Kết quả mong đợi |
|---|---|---|
| Thiếu cột | Xóa header `quality_status` | Dừng ở schema |
| Đổi thứ tự cột | Hoán đổi `event_type` và `channel_id` | Dừng ở schema |
| ID trống | Xóa `event_id` của một dòng | Dừng ở validate |
| ID trùng | Sao chép một `event_id` | Dừng ở kiểm tra khóa |
| Ngày sai kiểu | Nhập ngày dưới dạng Text | Dừng ở kiểm tra Date |
| Ngày trước kỳ | Đặt `business_date` trước `CONTROL!B7` | Dừng ở phạm vi |
| Ngày vượt as-of | Đặt `business_date` sau `CONTROL!B5` | Dừng ở phạm vi |
| Kênh không hợp lệ | Nhập `MOBILE` khi chưa được phép | Dừng ở nghiệp vụ |
| Refund dương | Đặt `net_effect_vnd` dương cho REFUND | Dừng ở nghiệp vụ |
| Batch sai | Một dòng có `source_batch` khác | Dừng ở batch |
| Công thức trong staging | Thêm công thức vào cột tiền | Dừng theo chính sách values-only |
| Lỗi công thức | Đưa `#N/A` vào một ô nguồn | Dừng ở kiểm tra lỗi |
| Sai số dòng | Control kỳ vọng 9, staging có 8 | Dừng ở đối soát |
| Sai tổng | Control kỳ vọng 4.700.000 thay vì 4.600.000 | Dừng ở control total |
| Readback không khớp | Thử mô phỏng lỗi ghi/đọc trên bản test | Không chuyển con trỏ |
| Đang có tiến trình khác | Chạy hai lần gần đồng thời | Một lần giữ lock, lần còn lại chờ/thất bại an toàn |
| Log sai schema | Đổi header `PUBLISH_LOG` | Dừng trước công bố |
| Chuyển con trỏ lỗi | Mô phỏng lỗi quyền/đổi named range | Rollback hoặc REVIEW_REQUIRED |

Mỗi ca cần xác nhận thêm rằng **named range vẫn trỏ tới phiên cũ** nếu validate hoặc readback thất bại. Chỉ nhìn thông báo lỗi của script là chưa đủ.

## 16. Phương án khôi phục và xử lý sự cố

Nếu lần publish thất bại:

1. Giữ nguyên staging và control của batch lỗi để điều tra.
2. Xem dòng `PUBLISH_LOG` gần nhất.
3. Xác định lỗi thuộc schema, dữ liệu, đối soát, ghi vùng đích hay chuyển con trỏ.
4. Kiểm tra named range `PUBLISHED_DATA` đang trỏ tới sheet nào.
5. Kiểm tra `_CONTROL!B6` có khớp tên sheet đó không.
6. Nếu hai giá trị không khớp, dừng các lần publish tiếp theo và khôi phục trạng thái theo bản đã xác minh.
7. Sửa dữ liệu hoặc quy tắc ở upstream, tạo lại snapshot và chạy kiểm tra từ đầu.
8. Ghi nguyên nhân, phạm vi ảnh hưởng, người xử lý và kết quả đối soát.

### 16.1. Không tự xóa staging sau khi thất bại

Staging là bằng chứng của batch vừa bị từ chối. Xóa ngay có thể làm mất khả năng tái hiện lỗi. Chỉ dọn dẹp sau khi:

- Đã ghi nhận batch ID và nguyên nhân.
- Dữ liệu ngoại lệ đã được chuyển tới vùng xử lý phù hợp.
- Chủ dữ liệu xác nhận có thể loại bỏ bản staging.
- Chính sách lưu trữ và quyền dữ liệu cho phép.

### 16.2. Giữ phiên đã công bố trước đó

Vùng báo cáo đang hoạt động chỉ được thay sau khi bản mới qua kiểm tra và readback. Nếu bản mới bị từ chối, người dùng tiếp tục xem phiên cũ; dashboard nên hiển thị `refreshed_at` hoặc `data_as_of` để họ biết dữ liệu cũ đang được giữ.

## 17. Tối ưu thêm cho môi trường vận hành

Khi quy trình cơ bản ổn định, có thể mở rộng:

- **Schema version:** thêm `schema_version` vào manifest để nhận biết thay đổi cột.
- **Run ID:** tạo ID riêng cho mỗi lần thực thi, kể cả khi cùng batch được thử lại.
- **Idempotency:** cùng batch và cùng nội dung không tạo bản ghi công bố trùng; nếu batch ID đã PUBLISHED, yêu cầu xác nhận hoặc so hash trước khi chạy lại.
- **Checksum:** tạo hash ổn định từ các trường khóa và giá trị để phát hiện thay đổi nội dung ngoài kiểm soát.
- **Control theo chiều:** so tổng theo channel, event_type, store hoặc ngày.
- **Quarantine:** lưu dòng lỗi riêng, có mã nguyên nhân và quy trình xử lý.
- **Monitoring:** cảnh báo khi refresh trễ SLA, batch thiếu hoặc trạng thái `REVIEW_REQUIRED`.
- **Retention:** lưu snapshot đã chốt ở kho có lịch sử thay vì chỉ giữ hai sheet luân phiên.

Không nên thêm tất cả cơ chế ngay khi chưa có nhu cầu. Bắt đầu từ schema, control totals, khóa duy nhất, readback và log; sau đó bổ sung theo rủi ro thực tế.

## 18. Bài thực hành độc lập: kiểm tra và công bố snapshot tháng 12

**Tình huống giả định riêng:** nhóm BI dùng Apps Script để chuẩn bị snapshot tháng 12/2026 cho báo cáo kênh bán. Mỗi dòng là một sự kiện bán hoặc hoàn; `event_id` duy nhất; `business_date` theo múi giờ `Asia/Ho_Chi_Minh`. `net_effect_vnd` đã tính dấu đúng: SALE không âm, REFUND âm. Chỉ sự kiện có `quality_status=VALID` được đưa vào snapshot công bố. Dữ liệu sau đây là tập hợp đầy đủ của phạm vi đã duyệt trong bài tập.

### 18.1. Dữ liệu staging

| event_id | business_date | channel_id | event_type | net_effect_vnd | source_batch | quality_status |
|---|---|---|---|---:|---|---|
| E-001 | 02/12/2026 | POS | SALE | 630.000 | BATCH_20261231_01 | VALID |
| E-002 | 04/12/2026 | POS | SALE | 400.000 | BATCH_20261231_01 | VALID |
| E-003 | 06/12/2026 | WEB | SALE | 810.000 | BATCH_20261231_01 | VALID |
| E-004 | 10/12/2026 | WEB | SALE | 450.000 | BATCH_20261231_01 | VALID |
| E-005 | 15/12/2026 | WEB | REFUND | −100.000 | BATCH_20261231_01 | VALID |
| E-006 | 20/12/2026 | POS | SALE | 300.000 | BATCH_20261231_01 | VALID |
| E-007 | 23/12/2026 | WEB | SALE | 180.000 | BATCH_20261231_01 | VALID |

Control được cung cấp độc lập:

| Trường | Giá trị |
|---|---|
| `expected_batch_id` | `BATCH_20261231_01` |
| `expected_row_count` | 7 |
| `expected_total_net_vnd` | 2.670.000 |
| `expected_as_of_date` | 31/12/2026 |
| `active_report_sheet` | `REPORT_A` |
| `expected_period_start` | 01/12/2026 |

### 18.2. Nhiệm vụ

1. Xác định snapshot có đạt schema, kiểu, khóa, batch, ngày và quy tắc dấu không.
2. Tính tổng theo POS, WEB và tổng chung; đối chiếu với control.
3. Nêu sheet đích mà script phải ghi nếu `PUBLISHED_DATA` hiện trỏ tới `REPORT_A`.
4. Giải thích vì sao phải đọc lại dữ liệu ở sheet đích trước khi chuyển named range.
5. Giả sử một dòng E-007 bị đổi `source_batch` thành `BATCH_20261230_01`; xác định kết quả validate và trạng thái dashboard.
6. Giả sử E-005 bị nhập thành `+100.000`; xác định quy tắc nào phải từ chối.
7. Giả sử tổng staging là 2.670.000 nhưng E-002 bị lặp và một sự kiện khác bị thiếu có cùng giá trị; giải thích vì sao chỉ kiểm tổng không phát hiện đủ.
8. Giả sử named range đã chuyển sang `REPORT_B` nhưng cập nhật `PUBLISH_LOG` thất bại; cần làm gì trước lần chạy kế tiếp?

### 18.3. Gợi ý tự đối chiếu

```text
POS = 630.000 + 400.000 + 300.000
    = 1.330.000 VND

WEB = 810.000 + 450.000 - 100.000 + 180.000
    = 1.340.000 VND

Grand total = 1.330.000 + 1.340.000
            = 2.670.000 VND.
```

Snapshot có bảy dòng, bảy `event_id` duy nhất, batch nhất quán, ngày không vượt 31/12/2026 và dấu SALE/REFUND hợp lệ. Tổng khớp control **2.670.000 VND**. Nếu mọi kiểm tra khác đều PASS, script ghi vào `REPORT_B`, đọc lại toàn bộ vùng, rồi mới chuyển `PUBLISHED_DATA` và `CONTROL!B6` sang `REPORT_B`.

Nếu E-007 có batch khác, validator từ chối snapshot; nếu E-005 có giá trị dương, validator từ chối do REFUND mang dấu sai. Trong cả hai trường hợp, named range vẫn phải trỏ tới `REPORT_A`, và người xem tiếp tục dùng phiên cũ.

Nếu có một ID trùng và một ID bị thiếu với cùng số tiền, tổng có thể vẫn khớp. Kiểm tra tính duy nhất và đối chiếu danh sách `event_id` là bắt buộc. Nếu dữ liệu đã chuyển sang `REPORT_B` nhưng log còn `PREPARED`, kiểm tra named range và CONTROL trước; không chạy lại ngay. Hoàn tất hoặc sửa trạng thái log theo bằng chứng thực tế.

## 19. Sai lầm thường gặp khi kiểm tra staging

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Ghi trực tiếp vào sheet dashboard | Dữ liệu dở dang có thể xuất hiện | Dùng staging và vùng công bố riêng |
| Chỉ kiểm tổng tiền | Thiếu và dư bản ghi có thể bù trừ | Kiểm row count, event ID và tổng theo chiều |
| Dùng staging để tự tạo expected total | So dữ liệu với chính nó | Lấy control độc lập từ nguồn/manifest |
| Dùng IFERROR biến lỗi thành 0 | Lỗi bị che và lọt vào KPI | Giữ trạng thái lỗi và từ chối snapshot |
| Chỉ kiểm header, bỏ kiểu dữ liệu | Ngày/mã/tiền có thể sai ngữ nghĩa | Kiểm kiểu và quy tắc nghiệp vụ |
| Coi `order_id` là khóa duy nhất | Loại nhầm dòng hợp lệ của đơn nhiều dòng | Dùng khóa theo grain, ví dụ event_id |
| Bỏ LockService | Hai lần publish có thể ghi đè lẫn nhau | Dùng document lock và release trong finally |
| Xóa vùng đang hoạt động trước khi ghi | Báo cáo có thể trống khi lỗi | Ghi vùng chưa hoạt động rồi chuyển con trỏ |
| Không readback sau setValues | Không xác minh nội dung đích | Đọc lại và so từng ô/control totals |
| Dùng hai sheet luân phiên như kho lịch sử | Phiên cũ bị ghi đè sau lần chạy sau | Lưu snapshot bất biến ở kho phù hợp |
| Xóa staging ngay sau lỗi | Mất bằng chứng điều tra | Giữ batch, log và ngoại lệ theo chính sách |
| Coi trigger chạy thành công là dữ liệu đủ | Batch đến muộn có thể bị bỏ | Kiểm manifest, as-of và trạng thái nguồn |
| Bỏ qua lỗi log sau khi publish | Không biết trạng thái công bố | Xử lý PREPARED/PUBLISHED_BUT_LOG_PENDING rõ ràng |

## 20. Checklist trước khi công bố bản cập nhật

- [ ] Staging là snapshot đầy đủ của đúng phạm vi cần công bố.
- [ ] Schema và thứ tự header khớp hợp đồng dữ liệu.
- [ ] Kiểu Text, Date, Number và đơn vị tiền được kiểm tra.
- [ ] Không có công thức ngoài chính sách values-only hoặc ô lỗi chưa xử lý.
- [ ] Khóa sự kiện không rỗng, duy nhất và đúng grain.
- [ ] Batch ID nhất quán; ngày nghiệp vụ nằm trong khoảng `expected_period_start` đến `expected_as_of_date`.
- [ ] Quy tắc SALE/REFUND và trạng thái phê duyệt đúng định nghĩa KPI.
- [ ] Số dòng và tổng tiền khớp control độc lập.
- [ ] Đã kiểm tra tổng theo chiều quan trọng và danh sách ID thiếu/dư.
- [ ] DocumentLock được lấy thành công và giải phóng trong `finally`.
- [ ] Dữ liệu mới được ghi vào vùng báo cáo chưa hoạt động.
- [ ] Đã `flush()` và readback; header, số dòng, giá trị và tổng khớp.
- [ ] Named range `PUBLISHED_DATA` chỉ được chuyển sau khi readback PASS.
- [ ] `CONTROL!B6` khớp sheet mà named range đang trỏ tới.
- [ ] Nhật ký có batch, thời điểm, actor, số dòng, tổng tiền và trạng thái.
- [ ] Nếu rollback lỗi hoặc log còn PREPARED, đã kiểm tra con trỏ trước lần chạy tiếp.
- [ ] Dashboard hiển thị `data_as_of`/`refreshed_at` để người xem biết độ mới.
- [ ] Staging và snapshot lỗi được giữ đủ lâu để điều tra theo chính sách.
- [ ] Đã thử ca lỗi trên bản sao workbook trước khi chạy dữ liệu thật.
- [ ] Quyền script, nguồn, sheet và người nhận phù hợp chính sách tổ chức.

**Kết luận:** Apps Script có thể tự động hóa việc cập nhật báo cáo, nhưng chỉ nên công bố sau khi vùng dữ liệu tạm vượt qua kiểm tra cấu trúc, kiểu, khóa, nghiệp vụ và control totals. Ghi snapshot vào vùng chưa hoạt động, đọc lại dữ liệu, rồi mới chuyển con trỏ công bố giúp giữ bản hiện hành khi có lỗi. Kết hợp LockService, nhật ký và quy trình khôi phục sẽ biến thao tác cập nhật Sheets thành một quy trình BI có kiểm soát, giải thích được và đáng tin cậy.
