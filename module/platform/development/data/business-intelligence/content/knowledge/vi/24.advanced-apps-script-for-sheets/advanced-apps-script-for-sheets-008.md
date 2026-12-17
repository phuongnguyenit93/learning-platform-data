# Dùng LockService và khóa bản ghi để ngăn hai lần chạy ghi trùng

Một Google Form nhận đơn hàng và Apps Script tự động ghi câu trả lời vào sheet giao dịch. Khi người dùng bấm gửi hai lần, trigger chạy chậm rồi được thử lại, hoặc hai request đến gần như đồng thời, script có thể ghi cùng một đơn hai lần. Một lỗi thường gặp là kiểm tra mã đơn chưa tồn tại rồi mới ghi dòng mới: nếu hai lần chạy cùng kiểm tra trước khi lần nào kịp ghi, cả hai đều thấy “chưa có” và cùng thêm bản ghi.

Trong chương **Apps Script nâng cao cho Sheets** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn kết hợp **LockService** với **khóa bản ghi ổn định (idempotency key)** để bảo vệ vùng thao tác quan trọng. Mục tiêu là làm cho các lần chạy lặp của cùng một sự kiện chỉ tạo một bản ghi logic, đồng thời phát hiện trường hợp cùng khóa nhưng payload khác nhau. Bài học dùng Google Sheets làm nơi lưu minh họa và chỉ ra giới hạn khi cần xử lý dữ liệu ở quy mô lớn.

> **Nguyên tắc:** LockService ngăn các lần chạy hợp tác đi vào vùng mã được khóa cùng lúc; khóa bản ghi xác định sự kiện nào đã được xử lý. Cần thực hiện **kiểm tra khóa và ghi bản ghi trong cùng một vùng khóa**. Chỉ khóa thao tác ghi mà để bước kiểm tra ở ngoài lock vẫn có thể tạo bản ghi trùng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích race condition phát sinh khi hai lần chạy cùng kiểm tra rồi ghi dữ liệu.
2. Phân biệt phạm vi của ScriptLock, DocumentLock và UserLock.
3. Thiết kế khóa bản ghi ổn định từ mã nguồn và mã sự kiện, không tạo khóa mới mỗi lần retry.
4. Viết quy trình **validate → acquire lock → check key → compare payload → write → flush → release**.
5. Xử lý khóa đã tồn tại, khóa trùng payload và khóa trùng nhưng dữ liệu khác nhau.
6. Chọn waitLock hoặc tryLock, xử lý timeout và luôn giải phóng lock bằng finally.
7. Kiểm thử hai lần chạy đồng thời, retry sau lỗi và tình huống khóa bị chiếm.
8. Nhận diện giới hạn của Google Sheets/LockService và biết khi nào cần kho dữ liệu có unique constraint hoặc transaction.

## 2. Vì sao hai lần chạy có thể ghi trùng?

Giả sử một script nhận sự kiện thanh toán có mã **EVT-2048**. Quy trình ban đầu:

1. Đọc cột EventID để tìm EVT-2048.
2. Nếu chưa có, thêm một dòng mới.
3. Trả kết quả thành công.

Nếu hai lần chạy A và B diễn ra gần như cùng lúc, lịch thực thi có thể như sau:

~~~text
Thời gian      Lần chạy A                  Lần chạy B
-------------------------------------------------------------
t1             Đọc danh sách khóa
t2                                        Đọc danh sách khóa
t3             Không tìm thấy EVT-2048
t4                                        Không tìm thấy EVT-2048
t5             Ghi EVT-2048
t6                                        Ghi EVT-2048
-------------------------------------------------------------
Kết quả: hai dòng có cùng EventID EVT-2048
~~~

Đây là **race condition**: kết quả phụ thuộc vào thứ tự xen kẽ giữa các thao tác của nhiều lần chạy. Mỗi lần chạy riêng lẻ có thể đúng, nhưng toàn hệ thống vẫn sai vì chuỗi “kiểm tra rồi ghi” không được bảo vệ như một thao tác thống nhất.

### 2.1. Vì sao chỉ kiểm tra trước khi append chưa đủ?

Đoạn mã sau có lỗi đồng thời:

~~~javascript
function writeIfMissing(eventId, payload) {
  const sheet = SpreadsheetApp.getActiveSpreadsheet()
    .getSheetByName('Transactions');
  const values = sheet.getRange(2, 1, sheet.getLastRow() - 1, 1)
    .getValues();
  const exists = values.some(row => row[0] === eventId);

  if (!exists) {
    sheet.appendRow([eventId, payload.orderId, payload.amountVND]);
  }
}
~~~

Hai execution có thể cùng đọc trạng thái trước khi một execution append. Việc gọi appendRow không tự bảo đảm khóa duy nhất cho EventID.

### 2.2. Vì sao chỉ khóa lệnh ghi vẫn sai?

Một biến thể tưởng như an toàn:

~~~javascript
const exists = findEventId_(eventId);
if (!exists) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    appendEvent_(eventId, payload);
  } finally {
    lock.releaseLock();
  }
}
~~~

Vẫn có race condition: cả A và B có thể cùng tính exists = false **trước khi** một bên lấy lock. Sau đó A ghi, B lấy lock rồi vẫn ghi vì không kiểm tra lại. **Điều kiện tồn tại phải được đọc lại sau khi đã lấy lock.**

### 2.3. Phân biệt hai trường hợp

- **Retry của cùng một sự kiện:** cùng EventID được gửi lại do người dùng bấm nhiều lần, trigger chạy lại hoặc client không nhận được phản hồi. Đây là trường hợp cần idempotency.
- **Hai sự kiện nghiệp vụ hợp lệ:** hai giao dịch khác nhau có thể có cùng khách hàng, số tiền hoặc thời điểm gần nhau. Không được gộp chúng chỉ vì payload giống nhau.

Vì vậy, không nên dùng tổ hợp “khách hàng + số tiền + ngày” làm khóa nếu nghiệp vụ cho phép hai giao dịch giống nhau. Khóa phải nhận diện **một sự kiện logic cụ thể**, không phải chỉ nhận diện một bộ giá trị trông giống nhau.

## 3. LockService cung cấp những loại khóa nào?

LockService có ba phạm vi khóa chính:

| Loại khóa | Phạm vi phối hợp | Dùng khi nào? | Lưu ý |
|---|---|---|---|
| **ScriptLock** | Các execution của cùng Apps Script project phối hợp trên một phạm vi script. | Một writer tập trung ghi dữ liệu dùng chung; script không có ngữ cảnh document. | Có thể làm các tác vụ độc lập trong cùng project phải chờ nhau. |
| **DocumentLock** | Các execution dùng lock của cùng tài liệu hiện hành. | Script gắn với một Google Sheet và các lần chạy cùng bảo vệ dữ liệu của sheet đó. | Có thể trả về null khi script không chạy trong ngữ cảnh tài liệu phù hợp. |
| **UserLock** | Các execution của cùng người dùng trong phạm vi script. | Bảo vệ trạng thái riêng của một người dùng. | Hai người dùng khác nhau vẫn có thể chạy đồng thời; không phù hợp làm khóa duy nhất cho sheet dùng chung. |

### 3.1. Chọn ScriptLock

~~~javascript
const lock = LockService.getScriptLock();
~~~

ScriptLock phù hợp khi:

- Một Apps Script project có nhiều trigger hoặc request cùng ghi vào một kho dùng chung.
- Script chạy dạng standalone hoặc web app không có ngữ cảnh document để lấy DocumentLock.
- Muốn mọi execution của project cùng tuần tự hóa vùng ghi quan trọng.

Đánh đổi: nếu project xử lý nhiều spreadsheet độc lập, một ScriptLock có thể làm các lần ghi ở các file khác nhau phải chờ nhau dù chúng không xung đột dữ liệu.

### 3.2. Chọn DocumentLock

~~~javascript
const lock = LockService.getDocumentLock();
~~~

DocumentLock phù hợp với Apps Script **gắn với Google Sheets** khi nhiều người hoặc trigger cùng cập nhật tài liệu hiện hành. Nếu phương thức trả về null, execution không có ngữ cảnh tài liệu phù hợp; không được gọi waitLock trên giá trị null. Có thể dùng ScriptLock cho một writer tập trung nếu phạm vi tuần tự hóa toàn project là chấp nhận được.

### 3.3. UserLock không thay thế khóa dùng chung

~~~javascript
const lock = LockService.getUserLock();
~~~

Nếu A và B là hai người dùng khác nhau, mỗi người có thể lấy UserLock riêng và cùng ghi vào sheet. Vì vậy, UserLock chỉ phù hợp khi tài nguyên cần bảo vệ thực sự thuộc phạm vi riêng của từng người. Đối với danh sách giao dịch dùng chung, thường cần DocumentLock hoặc ScriptLock.

### 3.4. Lock không khóa toàn bộ Google Sheets

LockService không ngăn:

- Người dùng chỉnh sửa thủ công sheet trong giao diện.
- Một Apps Script project khác ghi vào cùng spreadsheet nhưng không dùng cùng cơ chế phối hợp.
- Một hệ thống bên ngoài cập nhật sheet qua API.
- Một writer khác bỏ qua khóa.

Lock chỉ phối hợp các execution **cùng sử dụng lock phù hợp**. Nếu có nhiều hệ thống ghi, cần thiết kế một writer tập trung hoặc dùng kho dữ liệu có cơ chế đảm bảo tính duy nhất ở cấp lưu trữ.

## 4. Thiết kế khóa bản ghi ổn định

Lock bảo vệ thời điểm thao tác; **idempotency key** xác định bản ghi đã xử lý. Hai khái niệm bổ trợ nhau.

### 4.1. Khóa cần ổn định qua các lần retry

Ví dụ nguồn gửi một sự kiện:

| Trường | Giá trị |
|---|---|
| SourceSystem | PAYMENT_GATEWAY |
| EventID | EVT-2048 |
| OrderID | ORD-9007 |
| EventType | PAYMENT_CAPTURED |
| AmountVND | 450000 |

Có thể tạo khóa:

~~~text
["PAYMENT_GATEWAY","EVT-2048"]
~~~

Khóa này phải giữ nguyên khi cùng sự kiện được gửi lại. Nếu mỗi lần chạy đều tạo UUID mới, lần retry sẽ có khóa mới và không thể nhận ra đó là cùng sự kiện.

### 4.2. Ưu tiên ID sự kiện do nguồn cấp

Thứ tự ưu tiên:

1. **Event ID duy nhất do hệ thống nguồn cấp**, được giữ nguyên qua mọi lần gửi lại.
2. **Request ID hoặc message ID ổn định** do hệ thống hàng đợi/webhook tạo và tái sử dụng khi retry.
3. **Khóa tự nhiên ghép nhiều trường** chỉ khi nghiệp vụ xác nhận tổ hợp đó thực sự duy nhất cho một sự kiện.
4. **UUID do hệ thống tiếp nhận tạo một lần và lưu bền vững trước khi retry**, nếu nguồn không cung cấp ID.

Không dùng:

- Timestamp tạo ở mỗi execution.
- Số dòng hiện tại của sheet.
- Số ngẫu nhiên hoặc UUID mới tạo mỗi lần retry.
- Chỉ số tiền, khách hàng hoặc nội dung payload nếu nhiều sự kiện hợp lệ có thể giống nhau.

### 4.3. Phạm vi khóa phải phản ánh nghiệp vụ

Nếu EventID chỉ duy nhất trong từng nguồn, khóa nên ghép **SourceSystem + EventID**. Nếu cùng một ID có thể được dùng cho nhiều loại sự kiện, có thể cần thêm **EventType** hoặc namespace.

Ví dụ:

~~~text
["PAYMENT_GATEWAY","EVT-2048","PAYMENT_CAPTURED"]
~~~

Nếu một đơn hàng có nhiều lần thanh toán hợp lệ, chỉ dùng OrderID sẽ gộp nhầm các sự kiện khác nhau. Khóa phải phân biệt **sự kiện thanh toán**, **hoàn tiền**, **điều chỉnh** hoặc **phiên bản cập nhật** khi chúng là các thao tác nghiệp vụ độc lập.

### 4.4. Không đưa dữ liệu có thể thay đổi vào khóa nếu không cần

AmountVND có thể được điều chỉnh do nghiệp vụ, nhưng điều đó không có nghĩa đây là một sự kiện mới. Nếu khóa bao gồm amount, cùng EventID với số tiền thay đổi có thể tạo thành hai khóa khác nhau và bị ghi hai lần. Tốt hơn là:

- Dùng khóa định danh sự kiện.
- Khi khóa đã tồn tại, so sánh payload.
- Nếu payload khác, báo **KEY_CONFLICT** để điều tra thay vì ghi một bản ghi mới.

### 4.5. Khóa bản ghi và khóa nghiệp vụ

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| **RecordKey / IdempotencyKey** | Nhận diện lần xử lý logic của một sự kiện. | PAYMENT_GATEWAY + EVT-2048. |
| **OrderID** | Nhận diện đơn hàng nghiệp vụ. | ORD-9007. |
| **LineID** | Nhận diện dòng hàng trong đơn. | ORD-9007-L02. |
| **ExecutionID** | Nhận diện một lần chạy script để theo dõi log. | UUID mới cho mỗi execution. |

ExecutionID có thể khác nhau giữa các lần retry; RecordKey của cùng sự kiện phải giống nhau.

## 5. Cấu trúc sheet giao dịch mẫu

Tạo một Google Sheet gắn Apps Script và một tab tên **Transactions**. Hàng 1 có các cột:

| Cột | Tên | Ý nghĩa |
|---|---|---|
| A | RecordKey | Khóa idempotency, lưu dưới dạng text. |
| B | SourceSystem | Hệ thống gửi sự kiện. |
| C | EventID | Mã sự kiện ổn định từ nguồn. |
| D | OrderID | Mã đơn hàng nghiệp vụ. |
| E | EventType | Loại sự kiện. |
| F | AmountVND | Số tiền kiểu số. |
| G | ReceivedAt | Thời điểm script nhận và ghi sự kiện. |

Ví dụ hàng tiêu đề:

~~~text
RecordKey | SourceSystem | EventID | OrderID | EventType | AmountVND | ReceivedAt
~~~

Trước khi chạy script, cần bảo đảm:

- Tab Transactions tồn tại đúng tên.
- Hàng 1 có đúng thứ tự tiêu đề.
- Cột A lưu RecordKey dạng text và không bị công thức tự biến đổi.
- Các lần chạy ghi vào cùng tab và cùng cấu trúc.
- Không có writer khác ghi vào vùng này mà bỏ qua quy tắc khóa.

**ReceivedAt** là thời điểm tiếp nhận, không phải thời điểm sự kiện nghiệp vụ xảy ra. Nếu cần phân tích thời gian sự kiện, nên lưu thêm EventTime do nguồn cung cấp.

## 6. Quy trình ghi an toàn: kiểm tra và ghi trong cùng lock

Mẫu quy trình:

~~~text
1. Kiểm tra và chuẩn hóa payload
2. Tạo RecordKey ổn định
3. Lấy lock phù hợp
4. Đọc lại danh sách RecordKey trong vùng khóa
5. Nếu đã có khóa:
     a. Payload giống → trả DUPLICATE
     b. Payload khác → báo KEY_CONFLICT
6. Nếu chưa có:
     a. Ghi một dòng
     b. Flush thay đổi
     c. Trả INSERTED
7. Luôn release lock trong finally
~~~

Điểm quan trọng là bước 4 và bước 6 nằm trong **cùng một vùng khóa**. Khi A đã lấy lock, B phải chờ. Sau khi A ghi và nhả lock, B mới đọc danh sách khóa và thấy bản ghi của A.

### 6.1. Validate trước khi lấy lock

Các việc không phụ thuộc trạng thái sheet nên thực hiện trước:

- Kiểm tra payload có phải object hợp lệ.
- Kiểm tra SourceSystem, EventID, OrderID, EventType không rỗng.
- Chuyển AmountVND thành số và xác nhận hữu hạn.
- Tạo RecordKey ổn định.

Việc validate trước giúp thời gian giữ lock ngắn. Tuy nhiên, **không được kiểm tra RecordKey tồn tại ở ngoài lock rồi dùng kết quả đó để quyết định ghi**; trạng thái bản ghi phải được đọc lại trong vùng khóa.

### 6.2. Lấy lock và xử lý timeout

Hai cách thường dùng:

~~~javascript
lock.waitLock(30000);
~~~

waitLock chờ tối đa thời gian chỉ định; nếu không lấy được lock, phương thức ném lỗi. Không nên giả định đã có lock nếu lời gọi thất bại.

Hoặc:

~~~javascript
const acquired = lock.tryLock(30000);
if (!acquired) {
  return { status: 'BUSY' };
}
~~~

tryLock trả true nếu lấy được lock trong thời gian chờ, false nếu không. Có thể dùng BUSY để phía gọi thử lại sau với cùng RecordKey.

### 6.3. Giải phóng trong finally

Mọi đường đi sau khi lấy lock cần đi qua finally:

~~~javascript
lock.waitLock(30000);
try {
  // Đọc trạng thái và ghi dữ liệu
} finally {
  lock.releaseLock();
}
~~~

Nếu return xảy ra trong try, finally vẫn được thực thi. Nếu lỗi phát sinh trong quá trình đọc hoặc ghi, finally cũng giải phóng lock. Không đặt releaseLock chỉ ở nhánh thành công.

## 7. Mã Apps Script hoàn chỉnh cho sheet mẫu

Ví dụ dưới đây dành cho **Apps Script gắn trực tiếp với Google Sheets**. Nó sử dụng DocumentLock, kiểm tra khóa và so sánh payload trong vùng khóa, ghi một dòng bằng setValues, flush rồi mới release.

~~~javascript
const WRITER_CONFIG = {
  SHEET_NAME: 'Transactions',
  LOCK_TIMEOUT_MS: 30000,
  HEADERS: [
    'RecordKey',
    'SourceSystem',
    'EventID',
    'OrderID',
    'EventType',
    'AmountVND',
    'ReceivedAt'
  ]
};

function recordEvent(payload) {
  // Validate và chuẩn hóa trước khi chiếm lock.
  const record = normalizeEvent_(payload);
  const recordKey = JSON.stringify([
    record.sourceSystem,
    record.eventId
  ]);

  // Mẫu này chạy trong script gắn với spreadsheet.
  const lock = LockService.getDocumentLock();
  if (lock === null) {
    throw new Error(
      'DOCUMENT_LOCK_UNAVAILABLE: run from the bound spreadsheet context.'
    );
  }

  // Nếu timeout, waitLock ném lỗi và không đi vào vùng ghi.
  lock.waitLock(WRITER_CONFIG.LOCK_TIMEOUT_MS);

  try {
    const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
    if (spreadsheet === null) {
      throw new Error('ACTIVE_SPREADSHEET_NOT_FOUND');
    }

    const sheet = spreadsheet.getSheetByName(
      WRITER_CONFIG.SHEET_NAME
    );
    if (sheet === null) {
      throw new Error('TRANSACTIONS_SHEET_NOT_FOUND');
    }

    assertHeaders_(sheet);

    // Quan trọng: đọc lại khóa sau khi đã lấy lock.
    const lastRow = sheet.getLastRow();
    if (lastRow >= 2) {
      const existingRows = sheet
        .getRange(2, 1, lastRow - 1, 7)
        .getValues();

      for (let i = 0; i < existingRows.length; i++) {
        const existing = existingRows[i];
        if (String(existing[0]) !== recordKey) {
          continue;
        }

        const samePayload =
          String(existing[1]) === record.sourceSystem &&
          String(existing[2]) === record.eventId &&
          String(existing[3]) === record.orderId &&
          String(existing[4]) === record.eventType &&
          Number(existing[5]) === record.amountVND;

        if (!samePayload) {
          throw new Error(
            'IDEMPOTENCY_KEY_CONFLICT: ' + recordKey
          );
        }

        return {
          status: 'DUPLICATE',
          recordKey: recordKey,
          row: i + 2
        };
      }
    }

    // Chỉ một execution có cùng lock scope được tới đây tại một thời điểm.
    const newRow = Math.max(sheet.getLastRow() + 1, 2);
    sheet.getRange(newRow, 1, 1, 7).setValues([[
      recordKey,
      record.sourceSystem,
      record.eventId,
      record.orderId,
      record.eventType,
      record.amountVND,
      new Date()
    ]]);

    // Đảm bảo các thay đổi Spreadsheet đang chờ được áp dụng
    // trước khi nhả lock cho execution kế tiếp.
    SpreadsheetApp.flush();

    return {
      status: 'INSERTED',
      recordKey: recordKey,
      row: newRow
    };
  } finally {
    lock.releaseLock();
  }
}

function normalizeEvent_(payload) {
  if (payload === null || typeof payload !== 'object') {
    throw new Error('INVALID_PAYLOAD');
  }

  const sourceSystem = String(
    payload.sourceSystem === undefined ? '' : payload.sourceSystem
  ).trim();
  const eventId = String(
    payload.eventId === undefined ? '' : payload.eventId
  ).trim();
  const orderId = String(
    payload.orderId === undefined ? '' : payload.orderId
  ).trim();
  const eventType = String(
    payload.eventType === undefined ? '' : payload.eventType
  ).trim();

  if (!sourceSystem || !eventId || !orderId || !eventType) {
    throw new Error('MISSING_REQUIRED_EVENT_FIELD');
  }

  if (
    payload.amountVND === null ||
    payload.amountVND === undefined ||
    String(payload.amountVND).trim() === ''
  ) {
    throw new Error('MISSING_AMOUNT');
  }

  const amountVND = Number(payload.amountVND);
  if (!Number.isFinite(amountVND)) {
    throw new Error('INVALID_AMOUNT');
  }

  return {
    sourceSystem: sourceSystem,
    eventId: eventId,
    orderId: orderId,
    eventType: eventType,
    amountVND: amountVND
  };
}

function assertHeaders_(sheet) {
  const actual = sheet.getRange(
    1,
    1,
    1,
    WRITER_CONFIG.HEADERS.length
  ).getValues()[0];

  const expected = WRITER_CONFIG.HEADERS;
  for (let i = 0; i < expected.length; i++) {
    if (actual[i] !== expected[i]) {
      throw new Error('INVALID_TRANSACTIONS_HEADERS');
    }
  }
}
~~~

### 7.1. Vì sao mẫu dùng JSON.stringify để tạo khóa?

Khóa được tạo từ mảng hai phần tử:

~~~javascript
JSON.stringify([sourceSystem, eventId])
~~~

Cách này tránh một số nhập nhằng khi nối chuỗi bằng dấu phân cách. Ví dụ, nếu tự nối A + "|" + B mà giá trị A hoặc B có chứa ký tự "|", cần có quy tắc escape rõ ràng. JSON của mảng biểu diễn hai thành phần theo cấu trúc ổn định, dễ tái tạo.

Mã nguồn và EventID phải được chuẩn hóa giống nhau ở mọi lần gửi: trim khoảng trắng nếu quy tắc nguồn cho phép, thống nhất chữ hoa/thường nếu ID không phân biệt hoa thường, và không tự thay đổi định dạng tùy execution.

### 7.2. Vì sao kiểm tra payload khi khóa đã tồn tại?

Nếu RecordKey đã có:

- **Payload giống:** đây là retry hoặc gửi lặp cùng sự kiện; trả DUPLICATE và không ghi dòng mới.
- **Payload khác:** cùng khóa nhưng dữ liệu khác; có thể nguồn gửi sai, event ID bị tái sử dụng hoặc có một bản cập nhật nghiệp vụ bị mô hình hóa sai. Báo IDEMPOTENCY_KEY_CONFLICT để điều tra.

Không ghi đè bản ghi cũ âm thầm. Nếu nghiệp vụ cho phép sửa đổi, hãy mô hình hóa một sự kiện cập nhật mới có ID/phiên bản riêng hoặc tạo quy trình điều chỉnh có audit trail.

### 7.3. Vì sao dùng setValues thay cho appendRow?

Trong mẫu, số cột và vị trí ghi đã được xác định, nên setValues ghi một mảng 1 × 7 vào đúng hàng. Điều quan trọng về tính đồng thời vẫn là **tìm hàng và ghi hàng nằm trong cùng lock**. appendRow cũng có thể dùng trong vùng khóa, nhưng không tự cung cấp idempotency hoặc tính duy nhất.

### 7.4. Vì sao gọi SpreadsheetApp.flush trước releaseLock?

Các thao tác Spreadsheet có thể được gom/buffer trong quá trình thực thi. Gọi flush trước khi nhả lock giúp áp dụng các thay đổi đang chờ trước khi execution kế tiếp lấy lock và đọc trạng thái. Flush không biến Google Sheets thành cơ sở dữ liệu transaction; nó là bước đồng bộ thao tác Spreadsheet trong quy trình này.

## 8. Dùng ScriptLock cho writer không có ngữ cảnh tài liệu

Nếu script chạy standalone hoặc web app và ghi vào một spreadsheet cố định, có thể mở file theo ID và dùng ScriptLock:

~~~javascript
function recordEventFromStandalone(payload) {
  const record = normalizeEvent_(payload);
  const recordKey = JSON.stringify([
    record.sourceSystem,
    record.eventId
  ]);

  const lock = LockService.getScriptLock();
  lock.waitLock(30000);

  try {
    const spreadsheet = SpreadsheetApp.openById(
      'SPREADSHEET_ID_FROM_CONFIGURATION'
    );
    const sheet = spreadsheet.getSheetByName('Transactions');

    if (sheet === null) {
      throw new Error('TRANSACTIONS_SHEET_NOT_FOUND');
    }

    assertHeaders_(sheet);

    const lastRow = sheet.getLastRow();
    if (lastRow >= 2) {
      const keys = sheet.getRange(2, 1, lastRow - 1, 1).getValues();
      for (let i = 0; i < keys.length; i++) {
        if (String(keys[i][0]) === recordKey) {
          return {
            status: 'DUPLICATE',
            recordKey: recordKey,
            row: i + 2
          };
        }
      }
    }

    const newRow = Math.max(sheet.getLastRow() + 1, 2);
    sheet.getRange(newRow, 1, 1, 7).setValues([[
      recordKey,
      record.sourceSystem,
      record.eventId,
      record.orderId,
      record.eventType,
      record.amountVND,
      new Date()
    ]]);

    SpreadsheetApp.flush();
    return { status: 'INSERTED', recordKey: recordKey, row: newRow };
  } finally {
    lock.releaseLock();
  }
}
~~~

Đây là biến thể tối giản để minh họa phạm vi lock; trong hệ thống thật nên tái sử dụng cùng hàm kiểm tra payload và xử lý KEY_CONFLICT như mẫu ở mục 7. Thay chuỗi cấu hình bằng Spreadsheet ID được quản lý an toàn, không lấy ID tùy tiện từ input người dùng.

**ScriptLock áp dụng ở phạm vi script project**, nên các lần ghi vào các spreadsheet khác nhau nhưng cùng project cũng có thể phải chờ. Nếu cần đồng thời cao hoặc có nhiều writer project độc lập, không dựa vào lock của một project để bảo vệ tất cả.

## 9. waitLock và tryLock: chọn cách chờ phù hợp

| Phương thức | Kết quả | Khi nên dùng |
|---|---|---|
| **waitLock(timeoutMs)** | Chờ tới thời hạn; nếu không lấy được lock thì ném lỗi. | Trigger hoặc xử lý backend có thể chờ trong giới hạn thời gian cho phép. |
| **tryLock(timeoutMs)** | Trả true/false tùy có lấy được lock hay không. | Web app/API muốn trả BUSY hoặc lên lịch retry có kiểm soát. |
| **hasLock()** | Cho biết execution hiện có giữ lock hay không. | Kiểm tra trạng thái trong logic cần thiết. |
| **releaseLock()** | Nhả lock. | Gọi trong finally sau khi đã lấy lock. |

### 9.1. Dùng tryLock để trả BUSY

~~~javascript
function acquireDocumentLockForWork_() {
  const lock = LockService.getDocumentLock();
  if (lock === null) {
    throw new Error('DOCUMENT_LOCK_UNAVAILABLE');
  }
  return lock.tryLock(10000) ? lock : null;
}

function runWithTryLock_(work) {
  const lock = acquireDocumentLockForWork_();
  if (lock === null) {
    return { status: 'BUSY', retryable: true };
  }

  try {
    // work phải thực hiện cả check-key và write trong lock này.
    return work();
  } finally {
    lock.releaseLock();
  }
}
~~~

Ví dụ trên minh họa cách bọc một thao tác bằng tryLock. Khi sử dụng, truyền vào work một hàm thực hiện đầy đủ **đọc khóa → so sánh payload → ghi → flush**. Không được để hàm work lấy một lock khác lồng bên trong hoặc tự release lock do caller quản lý.

### 9.2. Retry phải giữ nguyên RecordKey

Khi trả BUSY hoặc timeout:

- Client có thể thử lại sau một khoảng chờ tăng dần (backoff).
- Mỗi lần thử lại phải dùng **cùng SourceSystem và EventID**.
- Không tạo EventID mới chỉ vì lần trước timeout.
- Giới hạn số lần retry và ghi log lỗi cuối cùng.
- Nếu không thể xác định lần trước đã ghi hay chưa, gọi lại cùng khóa để script kiểm tra trạng thái trước khi ghi.

Một phản hồi timeout ở phía client không chứng minh server chưa ghi dữ liệu. Có thể server đã ghi xong nhưng phản hồi bị mất. Idempotency key giúp lần retry xác định bản ghi đã tồn tại.

## 10. Kiểm thử tình huống đồng thời và retry

Với payload:

~~~javascript
const sampleEvent = {
  sourceSystem: 'PAYMENT_GATEWAY',
  eventId: 'EVT-2048',
  orderId: 'ORD-9007',
  eventType: 'PAYMENT_CAPTURED',
  amountVND: 450000
};
~~~

Chạy hàm ghi lần đầu:

~~~javascript
recordEvent(sampleEvent);
~~~

Kết quả kỳ vọng:

~~~text
status = INSERTED
RecordKey = ["PAYMENT_GATEWAY","EVT-2048"]
~~~

Chạy lại đúng payload:

~~~javascript
recordEvent(sampleEvent);
~~~

Kết quả kỳ vọng:

~~~text
status = DUPLICATE
~~~

Sheet vẫn chỉ có **một dòng dữ liệu** cho RecordKey này.

### 10.1. Kiểm thử hai execution gần như đồng thời

Để thử race condition:

1. Gửi hai request cùng lúc với cùng SourceSystem, EventID và payload.
2. Cả hai execution phải gọi cùng writer và cùng lock scope.
3. Một execution lấy lock trước, kiểm tra chưa có khóa và ghi.
4. Execution còn lại chờ; sau khi lấy lock, đọc lại khóa và trả DUPLICATE.
5. Kiểm tra sheet chỉ có một dòng cho khóa đó.

Kết quả logic:

| Lần chạy | Kết quả | Số dòng mới |
|---|---|---:|
| A | INSERTED | 1 |
| B | DUPLICATE | 0 |
| **Tổng** | | **1** |

Thứ tự A/B có thể đảo; điều cần kiểm tra là **tổng số dòng mới bằng 1**.

### 10.2. Kiểm thử hai sự kiện khác nhau

Gửi EVT-2048 và EVT-2049 với cùng OrderID nhưng là hai sự kiện thanh toán hợp lệ. Cả hai có RecordKey khác nhau và phải được ghi thành hai dòng. Điều này xác nhận khóa không gộp mọi sự kiện của cùng một đơn hàng.

### 10.3. Kiểm thử cùng khóa, payload khác

Gửi lại EVT-2048 nhưng AmountVND = 460000. Kết quả phải là:

~~~text
IDEMPOTENCY_KEY_CONFLICT
~~~

Không ghi thêm dòng, không âm thầm thay 450000 thành 460000. Chủ sở hữu dữ liệu phải xác định đây là lỗi gửi event, điều chỉnh hợp lệ hay cần một EventID/phiên bản mới.

### 10.4. Kiểm thử timeout

Giữ lock trong một execution thử nghiệm, rồi gửi request thứ hai:

- Với waitLock, execution thứ hai chờ tới timeout và nhận lỗi.
- Với tryLock, execution thứ hai nhận false/BUSY nếu không lấy được khóa trong thời gian chờ.
- Sau khi lock được nhả, retry cùng EventID phải kiểm tra khóa trước khi ghi.

Không cố tình giữ lock lâu trong môi trường sản xuất để thử. Thực hiện thử nghiệm trong bản sao workbook và môi trường test.

## 11. Những giới hạn cần hiểu trước khi triển khai

LockService là cơ chế phối hợp execution của Apps Script. Nó không phải transaction database và không tự tạo ràng buộc duy nhất cho cột RecordKey.

### 11.1. Lock chỉ có tác dụng với writer cùng phối hợp

Giả sử Apps Script A dùng DocumentLock nhưng một script project B ghi trực tiếp vào cùng tab Transactions mà không dùng lock tương ứng. B không bị A ngăn lại. Tương tự, người dùng sửa tay hoặc hệ thống bên ngoài gọi Sheets API không tự động tham gia lock của Apps Script.

Để có kết quả đáng tin:

- Mọi đường ghi vào vùng dữ liệu phải đi qua **một writer được kiểm soát** hoặc cùng quy ước lock.
- Không để một trigger cũ, một script thử nghiệm hoặc integration khác append trực tiếp vào tab.
- Nếu không thể kiểm soát tất cả writer, chuyển kiểm soát uniqueness xuống hệ thống lưu trữ có ràng buộc phù hợp.

### 11.2. Lock không làm cho nhiều thao tác trở thành transaction

Đoạn code có thể thực hiện nhiều thao tác:

1. Đọc RecordKey.
2. Ghi dòng giao dịch.
3. Ghi log ở tab khác.
4. Gửi email hoặc gọi API ngoài.

Lock giữ các execution hợp tác không xen vào vùng mã đó, nhưng không bảo đảm cả bốn thao tác được commit hoặc rollback cùng nhau. Nếu bước 2 thành công nhưng bước 3 lỗi, dữ liệu có thể ở trạng thái một phần. Cần thiết kế trạng thái xử lý, retry và đối soát cho từng side effect.

### 11.3. Không giữ lock trong lúc gọi dịch vụ chậm

Tránh giữ lock trong khi:

- Gọi API thanh toán hoặc API bên thứ ba.
- Chờ người dùng nhập dữ liệu.
- Tải file lớn hoặc xử lý hàng trăm nghìn dòng.
- Gửi email hoặc thực hiện tác vụ không liên quan đến vùng ghi.

Hãy chuẩn hóa/kiểm tra dữ liệu và thực hiện các bước đọc không phụ thuộc trạng thái uniqueness trước khi lấy lock. Sau đó giữ vùng khóa ngắn: **đọc trạng thái mới nhất, kiểm tra khóa và ghi**.

Nếu cần gọi hệ thống ngoài, cân nhắc mẫu **outbox**: ghi sự kiện và trạng thái cần gửi trong một vùng kiểm soát, sau đó một worker riêng gửi đi với idempotency key mà hệ thống đích cũng hiểu. Không giả định LockService có thể làm cho một thao tác Sheets và một HTTP request trở thành giao dịch nguyên tử.

### 11.4. CacheService và PropertiesService không thay thế sổ khóa bền vững

| Dịch vụ | Dùng được cho | Không nên dùng làm |
|---|---|---|
| **CacheService** | Tăng tốc đọc tạm thời, cache kết quả có thể tái tạo. | Nguồn sự thật về khóa đã xử lý; cache có thể hết hạn hoặc bị loại bỏ. |
| **PropertiesService** | Lưu cấu hình hoặc trạng thái nhỏ theo script/user/document. | Ràng buộc unique nguyên tử đồng bộ với thao tác ghi Sheet. |
| **Sheet RecordKey ledger** | Sổ idempotency minh họa, khi mọi writer tuân theo cùng lock. | Cơ sở dữ liệu giao dịch quy mô lớn hoặc nơi có nhiều writer không kiểm soát. |

Nếu ghi key vào PropertiesService rồi ghi giao dịch vào Sheet, lỗi có thể xảy ra giữa hai bước: key đã lưu nhưng dòng chưa ghi, hoặc dòng đã ghi nhưng key chưa lưu. Đây là **dual-write problem**. Một kho khóa phụ không tự giải quyết được tính nguyên tử nếu hai nơi lưu không có transaction chung.

### 11.5. Tìm khóa bằng cách quét toàn sheet có giới hạn hiệu năng

Mẫu ở mục 7 đọc cột RecordKey từ hàng 2 đến lastRow. Cách này dễ hiểu và phù hợp bảng vừa phải, nhưng chi phí đọc tăng theo số dòng. Khi bảng tăng lớn:

- Thời gian giữ lock có thể dài hơn.
- Các execution khác phải chờ lâu hơn.
- Có thể chạm giới hạn thời gian chạy hoặc giới hạn thao tác Sheets.
- Một lần retry có thể phải quét nhiều dữ liệu để xác định bản ghi cũ.

TextFinder hoặc một chỉ mục phụ có thể giúp tìm nhanh trong một số tình huống, nhưng vẫn cần đọc/kiểm tra trong lock và không tạo ràng buộc unique ở cấp lưu trữ. Với khối lượng lớn hoặc nhiều writer, nên dùng cơ sở dữ liệu có **unique constraint** và transaction.

### 11.6. Giữ khóa lâu hơn thời gian retry

Nếu sổ RecordKey bị xóa hoặc archive quá sớm, một request cũ được gửi lại có thể không còn tìm thấy khóa và bị ghi lại. Thời gian giữ khóa phải dài hơn **cửa sổ retry, thời gian replay và yêu cầu audit** của nguồn. Nếu cần archive, giữ một ledger khóa riêng hoặc quy trình tra cứu có thẩm quyền trước khi nhận sự kiện cũ.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ khóa append, không khóa bước check | Hai execution cùng thấy key chưa có rồi cùng ghi. | Đưa cả check và write vào cùng vùng khóa. |
| Kiểm tra key trước khi lấy lock | Kết quả kiểm tra đã cũ khi lock được cấp. | Đọc lại key sau khi lấy lock. |
| Dùng UserLock cho sheet dùng chung | Hai người khác nhau vẫn có thể chạy đồng thời. | Dùng DocumentLock hoặc ScriptLock phù hợp. |
| Mỗi retry tạo UUID mới | Cùng sự kiện bị coi là sự kiện mới. | Dùng EventID ổn định từ nguồn. |
| Dùng OrderID làm khóa cho mọi loại sự kiện | Các thanh toán/hoàn tiền hợp lệ của một đơn bị gộp. | Khóa theo event ID và loại sự kiện phù hợp. |
| Không so sánh payload khi key đã tồn tại | Một bản cập nhật khác dữ liệu bị bỏ qua âm thầm. | Trả KEY_CONFLICT và điều tra. |
| Không release lock khi lỗi | Execution sau phải chờ đến khi lock được giải phóng theo vòng đời runtime. | Dùng try/finally. |
| Giữ lock trong lúc gọi API chậm | Tăng timeout, giảm thông lượng. | Đưa công việc ngoài vùng critical section. |
| Tin CacheService là nguồn chống trùng | Cache hết hạn/evict có thể làm bản ghi được ghi lại. | Dùng sổ khóa bền vững hoặc unique constraint. |
| Có writer khác không dùng lock | Vẫn có thể ghi trùng dù writer chính an toàn. | Tập trung writer hoặc kiểm soát uniqueness ở database. |
| Nghĩ flush là transaction | Không có rollback nguyên tử cho nhiều dịch vụ. | Thiết kế trạng thái, retry và đối soát. |
| Quét toàn bộ sheet quá lâu | Lock bị giữ lâu, các execution khác timeout. | Giảm kích thước ledger hoặc chuyển sang database. |
| Xóa khóa cũ trước khi hết cửa sổ retry | Event cũ có thể được ghi lại. | Giữ khóa theo chính sách replay/audit. |

### 12.1. Không thể lấy DocumentLock

Nếu getDocumentLock trả null, kiểm tra script có thực sự gắn với Google Sheets và execution có ngữ cảnh tài liệu hay không. Với writer chạy độc lập, có thể dùng ScriptLock nếu mọi request đi qua cùng Apps Script project và việc tuần tự hóa toàn project chấp nhận được.

### 12.2. Lock timeout liên tục

Kiểm tra:

- Có đoạn xử lý dài đang giữ lock không?
- Có thao tác Spreadsheet đọc/ghi quá nhiều ô trong vùng khóa không?
- Có nhiều trigger trùng lịch hoặc request burst không?
- Có execution nào không release lock do thiếu finally không?
- Có nên gom nhiều bản ghi vào một batch trong cùng critical section không?

Không chỉ tăng timeout để che một vùng khóa quá lớn. Trước hết cần rút ngắn critical section và giảm số lần truy cập sheet.

## 13. Thiết kế vận hành và ghi log

Một writer có thể trả trạng thái rõ ràng:

| Status | Ý nghĩa | Hành động phía gọi |
|---|---|---|
| **INSERTED** | Bản ghi mới được ghi. | Xác nhận đã tiếp nhận. |
| **DUPLICATE** | RecordKey đã tồn tại và payload tương đương. | Xem như retry thành công, không gửi lại thao tác tạo. |
| **BUSY** | Không lấy được lock trong thời hạn chờ. | Retry sau với cùng key và backoff. |
| **IDEMPOTENCY_KEY_CONFLICT** | Cùng key nhưng payload khác. | Dừng retry mù; chuyển điều tra. |
| **INVALID_PAYLOAD** | Dữ liệu đầu vào thiếu hoặc sai kiểu. | Sửa nguồn hoặc từ chối yêu cầu. |
| **WRITE_FAILED** | Không xác nhận được thao tác ghi. | Retry cùng key sau khi kiểm tra trạng thái. |

### 13.1. Những trường nên ghi trong log

- RecordKey hoặc một dạng định danh có thể truy vết.
- EventID và SourceSystem.
- ExecutionID riêng cho mỗi lần chạy.
- Trạng thái INSERTED/DUPLICATE/BUSY/CONFLICT/FAILED.
- Thời điểm nhận và thời gian xử lý.
- Số hàng được ghi hoặc hàng đã tìm thấy khi duplicate.
- Mã lỗi và thông tin cần thiết để điều tra, không ghi bí mật hoặc dữ liệu cá nhân không cần thiết.

Không dùng ReceivedAt làm RecordKey vì mỗi lần retry có thể tạo timestamp khác nhau. ExecutionID có thể thay đổi; EventID phải ổn định.

### 13.2. Phân biệt duplicate với conflict

Nếu khóa đã tồn tại và payload giống, trả DUPLICATE. Nếu khóa đã tồn tại nhưng amount hoặc order ID khác, trả conflict. Không dùng quy tắc “đã có key thì bỏ qua tất cả” nếu hệ thống cần phát hiện sự kiện nguồn bị thay đổi sai.

### 13.3. Ghi nhận thời điểm sự kiện và thời điểm tiếp nhận

Nên tách:

- **EventTime:** thời điểm nghiệp vụ xảy ra do nguồn gửi.
- **ReceivedAt:** thời điểm Apps Script nhận/ghi sự kiện.
- **ProcessedAt:** thời điểm hoàn tất xử lý nếu có quy trình nhiều bước.

Các thời điểm này giúp phân tích độ trễ và audit, nhưng không thay thế EventID ổn định.

## 14. Khi nào nên chuyển từ Sheets sang cơ sở dữ liệu?

Google Sheets phù hợp với quy trình nhỏ, lượng ghi vừa phải và số writer có thể kiểm soát. Khi nhu cầu vượt quá phạm vi này, nên chọn nơi lưu trữ có tính duy nhất ở cấp dữ liệu.

| Nhu cầu | Google Sheets + LockService | Database có unique constraint/transaction |
|---|---|---|
| Ít writer, khối lượng nhỏ | Có thể phù hợp nếu mọi writer dùng cùng lock. | Có thể chưa cần. |
| Nhiều writer độc lập | Khó phối hợp nếu không tập trung một writer. | Phù hợp hơn. |
| Cần unique key được cưỡng chế ở cấp lưu trữ | Lock chỉ là quy ước của script. | Unique constraint/index có thể cưỡng chế. |
| Cần commit nhiều bảng cùng nhau | Không có transaction chung với Sheets. | Transaction database phù hợp hơn. |
| Lưu ledger lớn và truy vấn nhanh | Quét sheet ngày càng tốn thời gian. | Index và truy vấn theo khóa hiệu quả hơn. |
| Cần kiểm soát đồng thời ở mức cao | Có giới hạn Apps Script và Sheets. | Chọn database theo workload và SLA. |

Với Cloud SQL, có thể dùng UNIQUE constraint trên RecordKey và transaction. Với Firestore, có thể thiết kế document ID ổn định cùng thao tác tạo chỉ khi chưa tồn tại/transaction. Cần chọn dịch vụ theo mô hình dữ liệu, yêu cầu nhất quán, chi phí và năng lực vận hành của tổ chức.

**BigQuery chủ yếu phục vụ phân tích và kho dữ liệu**, không nên mặc định dùng làm nơi nhận sự kiện OLTP cần unique insert tức thời. Có thể dùng BigQuery để phân tích ledger đã được kiểm soát ở một hệ thống ghi phù hợp.

## 15. Bài thực hành: chống ghi trùng cho sự kiện thanh toán

Một Apps Script gắn với Google Sheets nhận các sự kiện từ hệ thống thanh toán. Tab Transactions có các cột:

**RecordKey, SourceSystem, EventID, OrderID, EventType, AmountVND, ReceivedAt**

Các tình huống độc lập:

| Tình huống | SourceSystem | EventID | OrderID | EventType | AmountVND |
|---|---|---|---|---|---:|
| A | PAYMENT_GATEWAY | EVT-2048 | ORD-9007 | PAYMENT_CAPTURED | 450.000 |
| B | PAYMENT_GATEWAY | EVT-2048 | ORD-9007 | PAYMENT_CAPTURED | 450.000 |
| C | PAYMENT_GATEWAY | EVT-2049 | ORD-9007 | PAYMENT_CAPTURED | 200.000 |
| D | PAYMENT_GATEWAY | EVT-2048 | ORD-9007 | PAYMENT_CAPTURED | 460.000 |

Tình huống A và B là cùng một sự kiện được gửi hai lần. C là một sự kiện thanh toán khác cho cùng đơn hàng. D dùng lại EventID nhưng payload khác.

### Yêu cầu

1. Giải thích vì sao đoạn check-then-append không khóa có thể ghi hai dòng cho A và B.
2. Chọn loại lock phù hợp cho script gắn với cùng spreadsheet và giải thích vì sao UserLock không đủ.
3. Thiết kế RecordKey cho các sự kiện trên. Nêu vì sao không dùng OrderID hoặc timestamp execution làm khóa.
4. Mô tả chính xác thứ tự validate, lấy lock, đọc key, so sánh payload, ghi, flush và release.
5. Dự đoán trạng thái cho A, B, C và D nếu A được xử lý trước.
6. Nếu hai execution chạy đồng thời với A và B, tổng số dòng mới phải là bao nhiêu?
7. Nếu lock timeout, client nên retry thế nào để không tạo key mới?
8. Nêu ba giới hạn khiến một hệ thống ghi nhiều sự kiện nên chuyển sang database có unique constraint.

### Đáp án tự đối chiếu

**1. Race condition:** A và B có thể cùng đọc thấy EVT-2048 chưa tồn tại trước khi bên nào append. Cả hai cùng ghi, dẫn đến hai dòng cùng sự kiện.

**2. Loại lock:** dùng DocumentLock cho các execution của script gắn với cùng spreadsheet. UserLock chỉ tuần tự hóa execution của cùng người dùng; hai người khác nhau có thể chạy đồng thời.

**3. RecordKey:** JSON.stringify([SourceSystem, EventID]), ví dụ ["PAYMENT_GATEWAY","EVT-2048"]. Không dùng OrderID vì một đơn có nhiều sự kiện thanh toán; không dùng timestamp execution vì mỗi lần retry có timestamp khác.

**4. Thứ tự:** validate payload → tạo key ổn định → lấy DocumentLock → đọc key trong sheet → nếu key có thì so payload → trả DUPLICATE hoặc KEY_CONFLICT → nếu chưa có thì ghi một dòng → flush → release trong finally.

**5. Trạng thái khi A đã được xử lý trước:**

- A: **INSERTED**.
- B: **DUPLICATE**, không thêm dòng.
- C: **INSERTED**, vì EventID khác.
- D: **IDEMPOTENCY_KEY_CONFLICT**, vì cùng key với A nhưng amount khác.

**6. Hai execution A/B đồng thời:** chỉ **một dòng mới**. Một execution INSERTED, execution còn lại DUPLICATE sau khi lấy được lock và đọc lại key.

**7. Retry:** chờ/backoff rồi gửi lại cùng SourceSystem và EventID. Không tạo UUID hoặc EventID mới. Server kiểm tra sổ khóa trước khi quyết định ghi.

**8. Khi nên dùng database:** có nhiều writer project độc lập, cần unique constraint/transaction ở cấp lưu trữ, hoặc ledger quá lớn khiến quét khóa trong Sheets chậm và lock timeout tăng.

## 16. Checklist trước khi triển khai LockService

- [ ] Đã mô tả race condition có thể xảy ra ở chuỗi kiểm tra và ghi.
- [ ] Mọi writer được xác định; không có đường ghi song song bỏ qua quy tắc lock.
- [ ] Chọn ScriptLock, DocumentLock hoặc UserLock đúng phạm vi dữ liệu.
- [ ] Có kiểm tra null khi lấy DocumentLock trong môi trường không bảo đảm có document context.
- [ ] RecordKey ổn định qua mọi retry và nhận diện đúng một sự kiện logic.
- [ ] Không dùng timestamp execution, số dòng hoặc UUID mới cho mỗi lần thử làm khóa idempotency.
- [ ] Validate payload trước khi lấy lock; đọc lại RecordKey sau khi đã lấy lock.
- [ ] Kiểm tra và ghi nằm trong cùng critical section.
- [ ] Khi key tồn tại, phân biệt payload giống (DUPLICATE) và payload khác (CONFLICT).
- [ ] waitLock/tryLock có timeout và hành vi khi BUSY rõ ràng.
- [ ] releaseLock được đặt trong finally.
- [ ] Gọi SpreadsheetApp.flush trước khi nhả lock khi cần bảo đảm các thao tác Sheet đang chờ được áp dụng.
- [ ] Không giữ lock trong lúc gọi API chậm hoặc xử lý không liên quan.
- [ ] Đã kiểm thử hai request cùng key, hai event khác key, payload conflict và timeout.
- [ ] Retry dùng cùng key và có backoff/giới hạn số lần.
- [ ] Ledger khóa được giữ đủ lâu cho cửa sổ retry và audit.
- [ ] Đã hiểu CacheService/PropertiesService không phải transaction uniqueness cùng Sheet.
- [ ] Đánh giá hiệu năng quét key và kế hoạch chuyển database khi khối lượng tăng.

**Kết luận:** Để ngăn Apps Script ghi trùng khi có hai lần chạy gần như đồng thời, cần kết hợp **LockService** và **khóa bản ghi idempotency ổn định**. Lock bảo vệ vùng check-and-write khỏi các execution hợp tác chạy xen kẽ; RecordKey giúp nhận diện cùng một sự kiện qua retry; so sánh payload giúp phát hiện xung đột. Cả ba yếu tố phải đi cùng validate, timeout, finally, flush và kiểm thử. Với nhiều writer không kiểm soát hoặc yêu cầu uniqueness/transaction ở cấp lưu trữ, hãy chuyển cơ chế ghi sang database phù hợp thay vì xem Google Sheets lock như một transaction engine.
