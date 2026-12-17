# Chia nhỏ lô xử lý và giảm số lần gọi dịch vụ khi gần hết thời gian chạy

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Nhận diện nguyên nhân Apps Script chạy chậm hoặc vượt giới hạn thời gian khi xử lý bảng dữ liệu lớn.
2. Chuyển cách xử lý từng ô sang **đọc/ghi theo mảng** và giảm số lần gọi Spreadsheet service.
3. Chia dữ liệu thành các **chunk** có kích thước phù hợp, đặt ngưỡng dừng mềm và lưu checkpoint để tiếp tục ở lần chạy sau.
4. Dùng `PropertiesService`, time-driven trigger và `LockService` để điều phối tiến trình, tránh chạy trùng và mất dữ liệu.
5. Thiết kế thao tác có thể chạy lặp an toàn (**idempotent**), xử lý lỗi tạm thời bằng retry/backoff và ghi nhật ký phục vụ đối soát BI.

## 1. Vấn đề: một script chạy hết thời gian trước khi xử lý xong

Trong Google Sheets, một tác vụ Apps Script có thể cần:

- Đọc hàng chục nghìn giao dịch.
- Chuẩn hóa mã, kiểm tra kiểu dữ liệu và tính doanh thu thuần.
- Ghi kết quả vào cột mới.
- Gọi dịch vụ ngoài để tra cứu danh mục hoặc gửi kết quả tổng hợp.
- Ghi trạng thái xử lý để người dùng biết tiến độ.

Một cách viết đơn giản là lặp từng dòng, mỗi vòng lặp gọi `getValue()` để đọc và `setValue()` để ghi. Với dữ liệu lớn, script phải thực hiện rất nhiều lần gọi dịch vụ Spreadsheet. Mỗi lần gọi có chi phí giao tiếp và xử lý riêng; tổng thời gian có thể tăng mạnh.

Một vấn đề khác là thời gian chạy của Apps Script có giới hạn theo loại tài khoản, loại thực thi và chính sách hiện hành. Nếu script bị dừng giữa chừng, phần chưa xử lý sẽ không tự động tiếp tục trừ khi ta thiết kế cơ chế checkpoint và tiếp tục.

Trong module **BUSINESS_INTELLIGENCE**, ví dụ điển hình là chuẩn hóa giao dịch bán hàng: đọc dữ liệu nguồn, tính `NetRevenueVND`, gắn trạng thái kiểm tra rồi cung cấp cho PivotTable hoặc dashboard. Nếu script xử lý không đầy đủ hoặc ghi đè sai, số liệu tổng hợp phía sau có thể thiếu hoặc trùng.

**Ba nguyên tắc nền tảng:**

1. **Giảm số lần gọi dịch vụ:** đọc một vùng lớn thành mảng, xử lý trong bộ nhớ JavaScript, ghi cả mảng kết quả một lần.
2. **Chia lô có giới hạn:** xử lý một phần dữ liệu trong mỗi lần chạy để tránh tiêu thụ hết thời gian hoặc bộ nhớ.
3. **Lưu tiến độ sau khi ghi thành công:** lần tiếp theo bắt đầu từ phần chưa hoàn tất; nếu một chunk chạy lại, kết quả không bị nhân đôi.

## 2. Vì sao gọi dịch vụ từng ô làm script chậm?

Giả sử có 20.000 dòng và cần đọc cột số lượng, đơn giá, chiết khấu rồi ghi doanh thu. Cách làm từng ô có thể tạo hàng chục nghìn lượt gọi:

~~~javascript
// Cách viết kém hiệu quả: gọi Spreadsheet service trong vòng lặp.
for (let row = 2; row <= lastRow; row++) {
  const qty = sheet.getRange(row, 2).getValue();
  const price = sheet.getRange(row, 3).getValue();
  const discount = sheet.getRange(row, 4).getValue();

  const netRevenue = qty * price - discount;
  sheet.getRange(row, 5).setValue(netRevenue);
}
~~~

Ở mỗi dòng, đoạn mã trên gọi `getRange()` và đọc ba giá trị, rồi gọi thêm một lần ghi. `getRange()` tự nó tạo đối tượng Range, còn `getValue()/setValue()` tương tác với dịch vụ bảng tính. Khi lặp hàng chục nghìn lần, số lượt giao tiếp tăng đáng kể.

### 2.1. Batch read, xử lý trong bộ nhớ, batch write

Thay vào đó, đọc một khối dữ liệu:

~~~javascript
const input = sheet.getRange(2, 2, rowCount, 3).getValues();
const output = input.map(([qty, price, discount]) => {
  return [qty * price - discount];
});
sheet.getRange(2, 5, output.length, 1).setValues(output);
~~~

Quy trình mới:

1. Một lần `getValues()` lấy toàn bộ vùng đầu vào thành mảng hai chiều.
2. JavaScript xử lý các phần tử trong bộ nhớ, không gọi Spreadsheet service cho từng ô.
3. Một lần `setValues()` ghi mảng kết quả thành một vùng.

Đây là mẫu **batch read → in-memory transform → batch write**. Nó thường giảm số lần gọi dịch vụ rất nhiều và là lựa chọn mặc định cho xử lý dữ liệu bảng tính.

### 2.2. Các thao tác nên gom lô

| Nhu cầu | Cách nên dùng | Tránh |
|---|---|---|
| Đọc 5 cột của 5.000 dòng | Một `getValues()` cho vùng liên tục | Gọi `getValue()` trong vòng lặp |
| Ghi 2 cột kết quả | Một `setValues()` cho cả ma trận | Gọi `setValue()` từng ô |
| Đọc công thức hoặc định dạng | `getFormulas()`, `getNumberFormats()` theo vùng | Đọc từng ô khi không cần |
| Ghi định dạng đồng nhất | `setNumberFormat()` cho cả vùng | Định dạng từng dòng |
| Xóa nội dung vùng | `clearContent()` cho range | Xóa từng ô |
| Ghi trạng thái tiến độ | Ghi một lần sau mỗi chunk | Ghi Properties/ô trạng thái sau từng dòng |

Không phải mọi thao tác đều có thể gom thành một lần gọi; hãy nhóm các thao tác cùng loại và cùng vùng. Với vùng không liền kề, cân nhắc sắp xếp lại layout hoặc dùng Advanced Sheets Service/batch API nếu thực sự cần và đã cấu hình quyền.

## 3. Chọn kích thước chunk phù hợp

**Chunk** là một phần liên tiếp của tập dữ liệu được xử lý trong một lần. Ví dụ 50.000 dòng có thể chia thành 100 chunk, mỗi chunk 500 dòng.

Kích thước chunk phải cân bằng:

- **Quá nhỏ:** nhiều lần đọc/ghi và nhiều lần lưu checkpoint, tăng overhead.
- **Quá lớn:** tốn bộ nhớ, một lần xử lý kéo dài, khó dừng trước giới hạn thời gian và khó thử lại.
- **Dữ liệu mỗi dòng lớn:** cần chunk nhỏ hơn vì mảng đầu vào và đầu ra chiếm nhiều bộ nhớ.
- **Phép biến đổi phức tạp hoặc gọi API ngoài:** cần chunk nhỏ hơn so với phép nhân/cộng đơn giản.

Không có một con số phù hợp cho mọi spreadsheet. Có thể bắt đầu thử nghiệm với vài trăm đến khoảng một nghìn dòng mỗi chunk, đo thời gian và bộ nhớ thực tế, rồi điều chỉnh. Với dữ liệu có nhiều cột văn bản dài hoặc JSON lớn, nên giảm kích thước.

### 3.1. Ngưỡng dừng mềm

Không nên đợi đến khi nền tảng buộc dừng script. Đặt một **soft time budget** ngắn hơn giới hạn thực thi mà môi trường đang áp dụng, để script có thời gian ghi kết quả và checkpoint.

Ví dụ, `SOFT_BUDGET_MS = 4 * 60 * 1000` là một ngưỡng vận hành minh họa cho một số script thông thường, **không phải cam kết về giới hạn chính thức của Apps Script**. Thời gian chạy và quota có thể khác theo tài khoản, loại trigger, dịch vụ và chính sách hiện hành. Hãy kiểm tra tài liệu quota chính thức và đo trong dự án thật.

Khi thời gian gần ngưỡng:

1. Không bắt đầu chunk mới.
2. Ghi kết quả chunk hiện tại nếu đã xử lý xong.
3. Lưu dòng bắt đầu tiếp theo.
4. Tạo trigger để chạy tiếp sau.
5. Kết thúc lần chạy hiện tại một cách chủ động.

## 4. Mô hình xử lý có thể tiếp tục (resumable batch)

Một quy trình batch đáng tin cậy cần lưu:

| Thành phần | Mục đích |
|---|---|
| `nextRow` | Dòng đầu tiên chưa được xử lý |
| `chunkSize` | Số dòng tối đa mỗi lần |
| `startedAt` | Thời điểm bắt đầu lần chạy để tính soft budget |
| `lastRow` | Mốc cuối của tập dữ liệu hiện tại |
| `status` | Đang chạy, hoàn tất hoặc có lỗi |
| `runId` (khi cần) | Nhận diện một đợt xử lý để truy vết |

### 4.1. Sơ đồ luồng

~~~mermaid
flowchart TD
    A["Bắt đầu hoặc tiếp tục job"] --> B["Đọc checkpoint nextRow"]
    B --> C["Đọc một chunk bằng getValues"]
    C --> D["Xử lý trong bộ nhớ"]
    D --> E["Ghi kết quả bằng setValues"]
    E --> F["Lưu checkpoint dòng tiếp theo"]
    F --> G{"Còn dữ liệu và còn thời gian?"}
    G -->|"Có"| C
    G -->|"Hết thời gian, còn dữ liệu"| H["Tạo time-driven trigger"]
    H --> I["Kết thúc lần chạy hiện tại"]
    G -->|"Đã xong"| J["Xóa checkpoint và trigger"]
    J --> K["Ghi nhận hoàn tất"]
~~~

### 4.2. Thứ tự ghi và checkpoint

Thứ tự an toàn là:

~~~text
1. Đọc chunk
2. Tính kết quả
3. Ghi kết quả xuống sheet
4. Chỉ sau khi ghi thành công mới cập nhật nextRow
~~~

Nếu cập nhật checkpoint **trước khi ghi kết quả**, một lỗi xảy ra giữa hai thao tác có thể làm script bỏ qua chunk chưa được ghi.

Nếu ghi kết quả xong nhưng script dừng trước khi cập nhật checkpoint, lần chạy tiếp theo có thể xử lý lại chunk đó. Với phép tính xác định và ghi đè đúng cùng các ô, việc chạy lại là **idempotent**: kết quả cuối vẫn giống nhau, không cộng lặp.

Đối với tác vụ tạo giao dịch, gửi email, tạo ticket hoặc gọi API làm phát sinh hành động bên ngoài, ghi lặp có thể tạo tác động hai lần. Khi đó cần khóa idempotency, mã giao dịch duy nhất hoặc bảng nhật ký đã xử lý; không chỉ dựa vào việc ghi đè ô.

## 5. Ví dụ hoàn chỉnh: xử lý giao dịch theo chunk và tự tiếp tục

### 5.1. Cấu trúc bảng

Tạo một Google Sheets có tab tên `Transactions`, với hàng tiêu đề:

| Cột | Trường | Ý nghĩa |
|---|---|---|
| A | `TxnID` | Mã giao dịch |
| B | `Qty` | Số lượng |
| C | `UnitPriceVND` | Đơn giá VND |
| D | `DiscountTotalVND` | Tổng chiết khấu của cả dòng |
| E | `NetRevenueVND` | Doanh thu thuần do script ghi |
| F | `ProcessStatus` | Trạng thái kiểm tra |

Mỗi dòng từ dòng 2 là một giao dịch. Quy tắc:

~~~text
NetRevenueVND = Qty × UnitPriceVND − DiscountTotalVND
~~~

Trong ví dụ này, ba trường đầu vào phải là số hợp lệ; mã giao dịch không được trống. Nếu dữ liệu không hợp lệ, script ghi trạng thái lỗi và để doanh thu trống, không tự đổi thành 0.

### 5.2. Mã Apps Script

Mã sau dành cho **script gắn với spreadsheet (container-bound)**. Nó:

- Xử lý tối đa 500 dòng mỗi chunk.
- Dừng theo soft budget.
- Đọc một vùng A:D và ghi một vùng E:F.
- Lưu dòng tiếp theo trong `PropertiesService`.
- Dùng `LockService` để ngăn hai lần chạy cùng xử lý checkpoint.
- Tạo time-driven trigger để tiếp tục nếu còn dữ liệu.
- Xóa trigger và checkpoint khi hoàn tất.

~~~javascript
const JOB_CONFIG = {
  SHEET_NAME: 'Transactions',
  START_ROW: 2,
  CHUNK_SIZE: 500,
  SOFT_BUDGET_MS: 4 * 60 * 1000,
  CURSOR_KEY: 'BI_TXN_NEXT_ROW',
  SPREADSHEET_ID_KEY: 'BI_TXN_SPREADSHEET_ID',
  HANDLER: 'processTransactionChunk'
};

/**
 * Chạy thủ công để bắt đầu một lượt xử lý mới từ dòng 2.
 * Dữ liệu nguồn nên ổn định trong lúc job chạy.
 */
function startTransactionJob() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) {
    throw new Error('Một lượt xử lý khác đang chạy. Hãy thử lại sau.');
  }

  try {
    const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
    if (!spreadsheet) {
      throw new Error('Không xác định được spreadsheet đang mở.');
    }
    const sheet = spreadsheet.getSheetByName(JOB_CONFIG.SHEET_NAME);
    if (!sheet) {
      throw new Error('Không tìm thấy sheet Transactions.');
    }

    deleteContinuationTriggers_();

    const props = PropertiesService.getScriptProperties();
    props.setProperty(JOB_CONFIG.CURSOR_KEY, String(JOB_CONFIG.START_ROW));
    props.setProperty(JOB_CONFIG.SPREADSHEET_ID_KEY, spreadsheet.getId());
    props.deleteProperty('BI_TXN_LAST_ERROR');

    sheet.getRange(1, 5, 1, 2).setValues([[
      'NetRevenueVND',
      'ProcessStatus'
    ]]);
  } finally {
    lock.releaseLock();
  }

  processTransactionChunk();
}

/**
 * Hàm được gọi thủ công hoặc bởi time-driven trigger.
 */
function processTransactionChunk() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) {
    // Lượt đang giữ lock sẽ chịu trách nhiệm lên lịch tiếp tục.
    return;
  }

  try {
    // Xóa trigger cũ của cùng handler; nếu đây là trigger vừa kích hoạt,
    // job sẽ tạo một trigger mới ở cuối lần chạy nếu còn dữ liệu.
    deleteContinuationTriggers_();

    const startedAt = Date.now();
    const props = PropertiesService.getScriptProperties();
    const spreadsheetId = props.getProperty(JOB_CONFIG.SPREADSHEET_ID_KEY);
    if (!spreadsheetId) {
      throw new Error('Thiếu spreadsheet ID; hãy chạy startTransactionJob().');
    }
    const sheet = SpreadsheetApp.openById(spreadsheetId)
      .getSheetByName(JOB_CONFIG.SHEET_NAME);

    if (!sheet) {
      throw new Error('Không tìm thấy sheet Transactions.');
    }

    const savedCursor = props.getProperty(JOB_CONFIG.CURSOR_KEY);
    let nextRow = savedCursor
      ? Number(savedCursor)
      : JOB_CONFIG.START_ROW;
    if (!Number.isInteger(nextRow) || nextRow < JOB_CONFIG.START_ROW) {
      throw new Error('Checkpoint nextRow không hợp lệ.');
    }
    const lastRow = sheet.getLastRow();

    while (
      nextRow <= lastRow &&
      Date.now() - startedAt < JOB_CONFIG.SOFT_BUDGET_MS
    ) {
      const rowCount = Math.min(
        JOB_CONFIG.CHUNK_SIZE,
        lastRow - nextRow + 1
      );

      // Một lần đọc cho cả chunk: A:D.
      const input = sheet.getRange(nextRow, 1, rowCount, 4)
        .getValues();

      // Xử lý trong bộ nhớ, không gọi Spreadsheet service theo từng dòng.
      const output = input.map(([txnId, qty, price, discount]) => {
        if (txnId === '' || txnId === null) {
          return ['', 'SKIP_EMPTY_ID'];
        }

        const numbersAreValid = [qty, price, discount].every(
          value => typeof value === 'number' && Number.isFinite(value)
        );

        if (!numbersAreValid) {
          return ['', 'INVALID_INPUT'];
        }

        return [qty * price - discount, 'OK'];
      });

      // Một lần ghi cho cả chunk: E:F.
      sheet.getRange(nextRow, 5, output.length, 2)
        .setValues(output);

      // Chỉ tiến checkpoint sau khi setValues thành công.
      nextRow += rowCount;
      props.setProperty(JOB_CONFIG.CURSOR_KEY, String(nextRow));
    }

    if (nextRow <= lastRow) {
      scheduleContinuation_();
    } else {
      deleteContinuationTriggers_();
      props.deleteProperty(JOB_CONFIG.CURSOR_KEY);
      props.deleteProperty(JOB_CONFIG.SPREADSHEET_ID_KEY);
      props.deleteProperty('BI_TXN_LAST_ERROR');
      console.log('Transaction job completed.');
    }
  } catch (error) {
    // Giữ checkpoint ở chunk cuối đã ghi thành công để có thể resume.
    PropertiesService.getScriptProperties()
      .setProperty('BI_TXN_LAST_ERROR', String(error));
    throw error;
  } finally {
    lock.releaseLock();
  }
}

function scheduleContinuation_() {
  const handler = JOB_CONFIG.HANDLER;
  const alreadyScheduled = ScriptApp.getProjectTriggers().some(
    trigger => trigger.getHandlerFunction() === handler
  );

  if (!alreadyScheduled) {
    ScriptApp.newTrigger(handler)
      .timeBased()
      .after(60 * 1000)
      .create();
  }
}

function deleteContinuationTriggers_() {
  ScriptApp.getProjectTriggers().forEach(trigger => {
    if (trigger.getHandlerFunction() === JOB_CONFIG.HANDLER) {
      ScriptApp.deleteTrigger(trigger);
    }
  });
}
~~~

### 5.3. Cách triển khai

1. Mở spreadsheet, vào **Extensions → Apps Script**.
2. Dán mã vào project gắn với spreadsheet; lưu project.
3. Kiểm tra tab `Transactions` có đúng cấu trúc A:F và dữ liệu bắt đầu từ dòng 2.
4. Chạy `startTransactionJob()` lần đầu; cấp quyền theo hộp thoại của Google nếu được yêu cầu.
5. Theo dõi cột E:F để xem doanh thu thuần và trạng thái từng dòng.
6. Nếu còn dữ liệu sau soft budget, trigger sẽ tiếp tục gọi `processTransactionChunk()`.
7. Khi hoàn tất, checkpoint được xóa và trigger tiếp tục được dọn.

`startTransactionJob()` khởi động lại toàn bộ từ dòng 2. Chỉ chạy lại khi muốn **rebuild** kết quả hoặc sau khi đã kiểm tra trạng thái lỗi; không chạy đồng thời nhiều lượt cho cùng một sheet.

Handler tiếp tục dùng ID spreadsheet đã lưu trong `PropertiesService` và mở tệp bằng `SpreadsheetApp.openById()`. Cách này giúp lần chạy do trigger không phụ thuộc vào một cửa sổ spreadsheet đang mở. Nếu một chunk thất bại, checkpoint vẫn trỏ tới chunk cuối đã ghi thành công; sau khi khắc phục nguyên nhân, có thể chạy `processTransactionChunk()` thủ công để tiếp tục từ checkpoint. Chỉ dùng `startTransactionJob()` nếu chủ đích chạy lại toàn bộ từ đầu.

### 5.4. Vì sao ví dụ an toàn hơn cách xử lý từng ô?

Với chunk 500 dòng, mỗi vòng chunk có:

- Một lần đọc vùng A:D.
- Tính toán trong bộ nhớ JavaScript.
- Một lần ghi vùng E:F.
- Một lần cập nhật checkpoint.

Nếu có 20.000 dòng, số lần đọc/ghi bảng tính giảm từ hàng chục nghìn lượt xuống khoảng 40 lượt đọc và 40 lượt ghi (cộng các thao tác checkpoint và điều phối). Con số thực tế phụ thuộc chunk cuối và số lần tiếp tục; đây là minh họa về **mức giảm số lần gọi**, không phải benchmark thời gian bảo đảm.

## 6. Chọn checkpoint phù hợp

### 6.1. PropertiesService

`PropertiesService` lưu các cặp khóa–giá trị dạng chuỗi, phù hợp cho:

- Dòng bắt đầu tiếp theo.
- ID của lượt chạy.
- Trạng thái job.
- Dấu thời gian lần chạy gần nhất.
- Số lần thử lại.

Ví dụ:

~~~javascript
const props = PropertiesService.getScriptProperties();
props.setProperty('BI_NEXT_ROW', '2502');

const nextRow = Number(props.getProperty('BI_NEXT_ROW') || '2');
~~~

Các loại property:

| Loại | Phạm vi | Ví dụ sử dụng |
|---|---|---|
| `ScriptProperties` | Dùng chung trong Apps Script project | Checkpoint cho job chung |
| `UserProperties` | Riêng từng người dùng | Cài đặt giao diện cá nhân |
| `DocumentProperties` | Gắn với tài liệu trong ngữ cảnh hỗ trợ | Trạng thái liên quan một tài liệu |

Không lưu toàn bộ hàng chục nghìn bản ghi vào PropertiesService. Đây là nơi lưu **trạng thái nhỏ**, không phải kho dữ liệu. Dung lượng và quota property có giới hạn; cần kiểm tra tài liệu hiện hành.

### 6.2. Checkpoint theo khóa thay vì số dòng

Checkpoint bằng số dòng dễ triển khai, nhưng có rủi ro nếu người dùng sắp xếp, chèn hoặc xóa dòng trong lúc job chạy. `nextRow = 2502` có thể trỏ sang bản ghi khác sau khi thứ tự thay đổi.

Khi dữ liệu thường xuyên thay đổi, nên:

- Chốt một snapshot nguồn hoặc khóa phạm vi dữ liệu trong suốt lượt xử lý.
- Dùng `TxnID`/`LineID` duy nhất và ghi nhận ID cuối đã xử lý.
- Tốt hơn nữa, nạp dữ liệu vào staging bất biến có `run_id` hoặc `batch_id`.
- Lưu checkpoint theo khóa hoặc theo partition/batch, không dựa hoàn toàn vào vị trí dòng.

Trong ví dụ ở mục 5, giả định dữ liệu nguồn **không bị sắp xếp, chèn hoặc xóa** khi job đang chạy. Nếu có cập nhật đồng thời, phải bổ sung cơ chế snapshot hoặc khóa dữ liệu.

### 6.3. Lưu trạng thái rõ ràng

Một job vận hành lâu dài nên lưu thêm:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `run_id` | `sales-202611-001` | Truy vết một lượt |
| `status` | `RUNNING`, `COMPLETED`, `FAILED` | Theo dõi trạng thái |
| `next_row` | `2502` | Tiếp tục từ đâu |
| `started_at` | ISO timestamp | Đo thời gian |
| `updated_at` | ISO timestamp | Biết lần cập nhật cuối |
| `processed_rows` | `2500` | Đối soát tiến độ |
| `last_error` | Thông báo rút gọn | Điều tra lỗi |

Không ghi thông tin nhạy cảm, token hoặc thông tin xác thực vào property hoặc log. Nếu có nhiều job khác nhau trong cùng project, dùng prefix khóa rõ ràng theo job hoặc run ID.

## 7. Tự động tiếp tục bằng time-driven trigger

### 7.1. Trigger làm gì?

Một **time-driven trigger** có thể gọi hàm tiếp tục sau một khoảng trễ:

~~~javascript
ScriptApp.newTrigger('processTransactionChunk')
  .timeBased()
  .after(60 * 1000)
  .create();
~~~

Trigger không tiếp tục cùng một phiên chạy cũ; nó tạo **một lần thực thi mới**. Lần chạy mới đọc checkpoint, xử lý chunk tiếp theo và có thể lên lịch một trigger mới nếu chưa xong.

Thời điểm trigger chạy là thời điểm được lên lịch gần đúng, không phải cam kết thực thi chính xác từng giây. Không dùng time-driven trigger cho yêu cầu độ trễ thời gian thực.

### 7.2. Tránh tạo nhiều trigger trùng

Nếu mỗi chunk đều tạo một trigger mới mà không kiểm tra/dọn trigger cũ, project có thể tích lũy nhiều trigger cùng handler. Khi chúng chạy gần nhau, nhiều execution có thể tranh chấp checkpoint và ghi cùng vùng.

Mẫu trong mục 5:

1. Dùng `LockService` để bảo vệ vùng trạng thái.
2. Khi bắt đầu một lần xử lý, xóa trigger cũ của cùng handler.
3. Chỉ tạo một trigger tiếp tục nếu còn dữ liệu.
4. Khi hoàn tất, xóa trigger và checkpoint.

Đây là một cách triển khai cho **một job cùng handler**. Nếu project có nhiều job song song, cần quản lý trigger theo job ID, không xóa mọi trigger một cách tổng quát.

### 7.3. Danh tính chạy và quyền

Installable trigger chạy dưới danh tính của người tạo trigger và sử dụng quyền đã cấp cho tài khoản đó. Nếu người tạo bị mất quyền truy cập spreadsheet/BigQuery hoặc tài khoản bị vô hiệu hóa, job có thể thất bại.

Vì vậy cần:

- Chọn người sở hữu trigger có trách nhiệm vận hành lâu dài theo chính sách tổ chức.
- Chỉ cấp quyền dịch vụ cần thiết cho tài khoản đó.
- Có người thay thế và quy trình bàn giao trigger khi nhân sự thay đổi.
- Kiểm tra lỗi trigger và quyền truy cập định kỳ.

Không lưu thông tin đăng nhập trong mã Apps Script để “giữ trigger chạy”.

## 8. LockService: tránh hai lượt chạy ghi đè nhau

Nếu người dùng bấm Run hai lần hoặc trigger và thao tác thủ công chạy gần nhau, hai execution có thể cùng đọc một checkpoint. Cả hai cùng xử lý dòng 2–501 rồi ghi kết quả, sau đó một lượt có thể ghi checkpoint khác lượt còn lại.

`LockService` cung cấp cơ chế khóa:

| Loại khóa | Phạm vi | Trường hợp |
|---|---|---|
| `getScriptLock()` | Một Apps Script project | Khóa toàn bộ job dùng chung checkpoint |
| `getDocumentLock()` | Tài liệu hiện tại trong ngữ cảnh hỗ trợ | Khóa thao tác gắn với một document |
| `getUserLock()` | Riêng người dùng | Ngăn hai thao tác của cùng người dùng xung đột |

Ví dụ:

~~~javascript
const lock = LockService.getScriptLock();
if (!lock.tryLock(5000)) {
  return;
}

try {
  // Đọc checkpoint, xử lý chunk, ghi dữ liệu và cập nhật trạng thái.
} finally {
  lock.releaseLock();
}
~~~

Phải giải phóng lock trong `finally` để tránh giữ khóa khi xảy ra lỗi. `tryLock()` có thể trả về false nếu không lấy được khóa trong khoảng chờ; xử lý trường hợp đó rõ ràng thay vì tiếp tục chạy không khóa.

**Lock không thay thế idempotency.** Nó giúp tránh các execution trong phạm vi khóa cùng thao tác đồng thời, nhưng không ngăn việc một chunk đã ghi thành công bị chạy lại sau khi tiến trình bị dừng.

## 9. Retry, backoff và xử lý lỗi tạm thời

Khi gọi dịch vụ ngoài hoặc API, có thể gặp lỗi tạm thời như:

- HTTP 429 do giới hạn tần suất.
- HTTP 500/502/503 do dịch vụ tạm thời không sẵn sàng.
- Lỗi mạng hoặc timeout.
- Quota dịch vụ đã dùng hết trong một khoảng thời gian.

Không nên lặp gọi liên tục không nghỉ. Dùng **exponential backoff**: tăng khoảng chờ sau mỗi lần thất bại và có thể thêm jitter để nhiều client không retry cùng lúc.

Ví dụ minh họa cho `UrlFetchApp`:

~~~javascript
function fetchWithBackoff(url, options) {
  const maxAttempts = 5;
  let delayMs = 500;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    let response = null;
    try {
      response = UrlFetchApp.fetch(url, {
        ...options,
        muteHttpExceptions: true
      });
    } catch (error) {
      if (attempt === maxAttempts) {
        throw error;
      }
    }

    if (response) {
      const code = response.getResponseCode();
      if (code >= 200 && code < 300) {
        return response;
      }

      const retryable = code === 429 || (code >= 500 && code <= 599);
      if (!retryable || attempt === maxAttempts) {
        throw new Error('HTTP ' + code + ': ' + response.getContentText());
      }
    }

    if (attempt < maxAttempts) {
      const jitterMs = Math.floor(Math.random() * 250);
      Utilities.sleep(delayMs + jitterMs);
      delayMs = Math.min(delayMs * 2, 8000);
    }
  }

  throw new Error('Request failed after retries.');
}
~~~

Đây là mẫu khái quát; trong triển khai thật nên phân biệt lỗi mạng có thể retry với lỗi xác thực/định dạng không thể tự hết. Nếu API trả header `Retry-After`, nên đọc và áp dụng thời gian chờ đó; đoạn mã minh họa ở trên chỉ dùng exponential backoff cơ bản, chưa đọc header. Không retry vô hạn, vì mỗi lần chờ cũng tiêu thụ thời gian thực thi và có thể làm script vượt giới hạn.

### 9.1. Retry cả chunk hay chỉ một thao tác?

- Nếu đọc dữ liệu thất bại trước khi xử lý, có thể thử lại thao tác đọc.
- Nếu phép tính trong bộ nhớ thất bại vì dữ liệu không hợp lệ, đánh dấu dòng lỗi và tiếp tục theo quy tắc nghiệp vụ; không retry cùng dữ liệu vô hạn.
- Nếu ghi một chunk thất bại, giữ checkpoint ở chunk đó; sau khi điều tra, chạy lại chunk nếu thao tác ghi là idempotent.
- Nếu gọi API tạo giao dịch bên ngoài, phải có idempotency key hoặc kiểm tra trạng thái trước khi gửi lại.

### 9.2. Ghi log có ích

Nên ghi:

- `run_id`, tên job và thời điểm bắt đầu.
- Dòng đầu/cuối của chunk.
- Số dòng đọc, số dòng ghi thành công, số dòng bị loại.
- Thời gian xử lý chunk và số lần retry.
- Lỗi, mã HTTP và checkpoint gần nhất.
- Thời điểm hoàn tất.

Không ghi toàn bộ dữ liệu khách hàng, thông tin cá nhân hoặc token vào log. Ghi ID giao dịch và thông tin lỗi tối thiểu đủ để truy vết theo quyền.

## 10. Những cách giảm số lần gọi dịch vụ khác

### 10.1. Không gọi Spreadsheet service trong vòng lặp

Thay vì:

~~~javascript
for (let i = 0; i < ids.length; i++) {
  sheet.getRange(i + 2, 1).setValue(ids[i]);
}
~~~

Dùng:

~~~javascript
const output = ids.map(id => [id]);
sheet.getRange(2, 1, output.length, 1).setValues(output);
~~~

### 10.2. Dùng CacheService cho dữ liệu tra cứu lặp lại

Nếu nhiều dòng cùng tra một mã sản phẩm, không nên gọi dịch vụ ngoài cho mỗi dòng. Có thể:

1. Thu thập các mã duy nhất trong chunk.
2. Kiểm tra cache cho các mã đã có.
3. Gọi API theo batch cho các mã còn thiếu nếu API hỗ trợ.
4. Lưu kết quả tra cứu vào cache với thời hạn phù hợp.
5. Ánh xạ lại kết quả cho các dòng giao dịch.

Cache có thể bị loại bỏ bất kỳ lúc nào và không phải kho lưu trữ bền vững. Dữ liệu chuẩn quan trọng cần lưu trong bảng/dataset có quản lý; cache chỉ giúp giảm truy vấn lặp.

### 10.3. Tránh flush sau mỗi lần ghi

`SpreadsheetApp.flush()` yêu cầu áp dụng các thay đổi đang chờ của Spreadsheet service. Chỉ dùng khi cần đảm bảo thay đổi được áp dụng trước một thao tác phụ thuộc tiếp theo. Gọi `flush()` trong từng vòng lặp thường làm giảm lợi ích của batch write.

### 10.4. Dùng Advanced Service hoặc API batch khi phù hợp

Khi phải cập nhật nhiều vùng không liền kề hoặc cần thao tác nâng cao, có thể cân nhắc **Advanced Sheets Service** và các phương thức batch như `spreadsheets.values.batchUpdate`, nếu đã bật dịch vụ và cấu hình quyền phù hợp.

Không nên chuyển sang API nâng cao chỉ vì nghe nói nhanh hơn. Trước tiên hãy:

- Đo số lần gọi và thời gian hiện tại.
- Gom các vùng có thể thành một range liên tục.
- Dùng `getValues()/setValues()` nếu đã đáp ứng.
- Chỉ dùng batch API khi thao tác thực sự cần và có lợi ích đo được.

## 11. Kiểm tra chất lượng và đối soát sau mỗi chunk

Một job xử lý BI không chỉ cần hoàn thành; nó phải chứng minh không bỏ sót hoặc nhân bản dòng.

Với bảng `Transactions`:

| Kiểm soát | Cách kiểm tra |
|---|---|
| Số dòng nguồn | Chốt `lastRow - START_ROW + 1` ở đầu lượt hoặc theo snapshot |
| Số dòng đã xử lý | Tổng số dòng của các chunk đã ghi thành công |
| Số `OK` | Đếm `ProcessStatus = OK` |
| Số `INVALID_INPUT` | Đếm dòng đầu vào không hợp lệ |
| Số `SKIP_EMPTY_ID` | Đếm dòng không có mã giao dịch |
| Tổng doanh thu | Tổng `NetRevenueVND` của các dòng OK |
| Tính duy nhất | Kiểm tra `TxnID` không trùng theo quy tắc nguồn |
| Checkpoint | Dòng tiếp theo luôn lớn hơn dòng cuối của chunk đã ghi |

### 11.1. Ví dụ dữ liệu kiểm thử

| TxnID | Qty | UnitPriceVND | DiscountTotalVND | Kết quả | ProcessStatus |
|---|---:|---:|---:|---:|---|
| T001 | 2 | 100.000 | 10.000 | **190.000** | OK |
| T002 | 1 | 200.000 | 0 | **200.000** | OK |
| T003 | 3 | 150.000 | 0 | **450.000** | OK |
| T004 | 1 | 500.000 | 50.000 | **450.000** | OK |
| T005 | 2 | 80.000 | *(trống)* | *(trống)* | INVALID_INPUT |
| T006 | *(trống ID)* | 1 | 300.000 | *(trống)* | SKIP_EMPTY_ID |

Tổng doanh thu của bốn dòng OK là:

~~~text
190.000 + 200.000 + 450.000 + 450.000
= 1.290.000 VND
~~~

Hai dòng ngoại lệ không được tính thành 0 trong KPI. Chúng được thống kê riêng để chủ sở hữu dữ liệu xử lý.

### 11.2. Kiểm tra sau khi chạy lại

Giả sử script ghi xong chunk dòng 2–501 nhưng bị dừng trước khi cập nhật checkpoint. Lần tiếp theo có thể đọc và ghi lại cùng chunk.

Vì kết quả được tính lại từ cùng dữ liệu đầu vào và ghi đè đúng vùng E:F, tổng không bị nhân đôi. Đây là tính **idempotent của thao tác ghi kết quả**.

Nếu script thay vào đó làm:

~~~javascript
sheet.getRange(row, 5).setValue(
  sheet.getRange(row, 5).getValue() + calculatedAmount
);
~~~

thì chạy lại có thể cộng doanh thu lần thứ hai. Không dùng kiểu cập nhật cộng dồn này trong job có thể retry nếu chưa có cơ chế chống lặp.

## 12. Những giới hạn và tình huống phải thiết kế thêm

1. **Nguồn thay đổi trong lúc chạy:** chèn/xóa/sắp xếp dòng có thể làm checkpoint theo số dòng trỏ sai. Dùng snapshot hoặc khóa nguồn trong lúc xử lý.
2. **Dữ liệu tăng sau khi chốt `lastRow`:** phần mới có thể nằm ngoài phạm vi lần chạy hiện tại. Cần một lượt tiếp theo hoặc quy trình incremental có watermark.
3. **Trigger trùng:** nhiều trigger có thể cùng chạy; kiểm soát bằng lock và quản lý trigger theo job.
4. **Tài khoản tạo trigger mất quyền:** job có thể thất bại; cần người sở hữu vận hành ổn định và quy trình bàn giao.
5. **Quota dịch vụ:** Apps Script có giới hạn thời gian, số lần gọi, trigger, Properties, URL Fetch và dịch vụ khác; giới hạn thay đổi theo loại tài khoản và chính sách.
6. **Chunk quá lớn:** có thể vượt bộ nhớ hoặc kéo dài; giảm chunk và đo thời gian.
7. **Chunk quá nhỏ:** tăng overhead và số lần ghi; tăng dần sau khi kiểm thử.
8. **Lỗi không tạm thời:** sai tên sheet, quyền bị thu hồi, dữ liệu sai schema không tự hết khi retry; cần dừng và sửa nguyên nhân.
9. **Tác động bên ngoài không idempotent:** gửi email, tạo thanh toán hoặc cập nhật hệ thống khác cần khóa chống lặp.
10. **Không có nhật ký:** khó xác định chunk cuối đã ghi thành công; lưu checkpoint và trạng thái rõ ràng.

Không dựa vào một con số quota cố định được ghi trong mã mẫu. Hãy kiểm tra trang **Apps Script quotas** và tài liệu dịch vụ Google đang dùng tại thời điểm triển khai. Các giới hạn có thể thay đổi và không giống nhau giữa tài khoản cá nhân, Workspace, loại trigger hoặc dịch vụ nâng cao.

## 13. Checklist trước khi đưa job vào vận hành

### Thiết kế và hiệu năng

- [ ] Đã đo thời gian và số lần gọi dịch vụ của cách xử lý hiện tại.
- [ ] Đã thay đọc/ghi từng ô bằng batch read/write.
- [ ] Chunk size được thử với dữ liệu đại diện, không chọn tùy ý.
- [ ] Có soft budget và đủ thời gian lưu checkpoint.
- [ ] Không gọi `flush()` trong từng vòng lặp nếu không cần.
- [ ] API ngoài được gom batch hoặc cache khi phù hợp.

### Độ tin cậy

- [ ] Checkpoint được lưu sau khi ghi kết quả thành công.
- [ ] Chạy lại chunk không nhân đôi dữ liệu hoặc tác động.
- [ ] Có LockService để tránh chạy chồng.
- [ ] Trigger tiếp tục không bị tạo trùng và được dọn khi hoàn tất.
- [ ] Lỗi giữ checkpoint ở chunk cuối đã hoàn tất.
- [ ] Có retry/backoff giới hạn cho lỗi tạm thời.
- [ ] Dữ liệu nguồn không bị thay đổi thứ tự trong lúc job chạy hoặc đã có snapshot.

### Đối soát và vận hành

- [ ] Số dòng nguồn = số dòng OK + số dòng ngoại lệ theo quy tắc.
- [ ] Tổng tiền và số dòng đã xử lý khớp kiểm soát độc lập.
- [ ] Có run ID, thời điểm, checkpoint và thông tin lỗi.
- [ ] Tài khoản tạo trigger có quyền cần thiết và chủ sở hữu thay thế.
- [ ] Quota hiện hành đã được kiểm tra.
- [ ] Có hướng dẫn bắt đầu lại, tiếp tục hoặc hủy job.

## 14. Bài thực hành: xử lý 12.000 dòng theo chunk

Một nhóm BI có tab `Orders` với **12.000 dòng giao dịch**, hàng tiêu đề ở dòng 1. Các cột:

| Cột | Trường | Kiểu |
|---|---|---|
| A | `OrderLineID` | Văn bản, duy nhất |
| B | `Qty` | Number |
| C | `UnitPriceVND` | Number |
| D | `DiscountVND` | Number |
| E | `NetRevenueVND` | Đầu ra cần tính |
| F | `Status` | Đầu ra cần ghi `OK` hoặc trạng thái ngoại lệ |

Quy tắc: `NetRevenueVND = Qty × UnitPriceVND − DiscountVND`. Dòng có ID trống hoặc một trong ba trường số không hợp lệ phải được đánh dấu ngoại lệ, không tự chuyển sang 0. Dữ liệu nguồn được giữ ổn định trong lúc job chạy.

**Yêu cầu:**

1. Giải thích vì sao cách gọi `getValue()` và `setValue()` trong vòng lặp có thể chậm.
2. Đề xuất chunk size ban đầu, soft budget và cách đo để điều chỉnh; giải thích vì sao các giá trị đó chỉ là tham số vận hành.
3. Viết logic batch read A:D, tính trong bộ nhớ và batch write E:F.
4. Thiết kế checkpoint `nextRow` bằng `PropertiesService`; xác định thời điểm an toàn để cập nhật checkpoint.
5. Thiết kế time-driven trigger để tiếp tục khi hết soft budget; tránh trigger trùng.
6. Giải thích cách `LockService` ngăn hai execution cùng xử lý một checkpoint.
7. Nếu script dừng sau `setValues()` nhưng trước `setProperty()`, lần chạy tiếp theo cần làm gì để không nhân đôi?
8. Nêu ba chỉ tiêu đối soát và cách xử lý một lỗi 429 từ API ngoài.

### Gợi ý tự đối chiếu

- Đọc/ghi từng ô làm tăng số lần gọi Spreadsheet service; đọc A:D theo chunk, xử lý mảng trong JavaScript rồi ghi E:F một lần sẽ giảm overhead.
- Có thể bắt đầu thử 500 dòng/chunk và soft budget ngắn hơn giới hạn thực tế; đo thời gian mỗi chunk và bộ nhớ với dữ liệu thật rồi điều chỉnh. Không coi 500 dòng hay 4 phút là giới hạn nền tảng.
- Sau `setValues()` thành công mới cập nhật `nextRow`; nếu script dừng trước checkpoint, chạy lại chunk và ghi đè kết quả xác định, không cộng dồn.
- Trigger tiếp tục gọi cùng handler, kiểm tra/dọn trigger cũ, tạo một trigger khi còn dữ liệu; `LockService` bảo vệ checkpoint và vùng ghi.
- Đối soát: tổng dòng nguồn 12.000; số dòng OK + số ngoại lệ = 12.000; tổng doanh thu từ dòng OK khớp phép tính độc lập; kiểm tra ID trùng; checkpoint vượt qua dòng cuối của chunk đã ghi.
- Với HTTP 429, tôn trọng `Retry-After` nếu có; nếu không, retry có giới hạn bằng exponential backoff và jitter. Không lặp vô hạn, ghi số lần retry và dừng nếu hết số lần thử.

## Ghi nhớ

**Muốn Apps Script xử lý dữ liệu lớn ổn định, hãy giảm số lần gọi dịch vụ trước, rồi chia công việc thành các chunk có checkpoint.** Đọc và ghi mảng bằng `getValues()/setValues()`, xử lý trong bộ nhớ, dừng trước giới hạn thời gian, lưu tiến độ sau khi ghi thành công và dùng trigger để tiếp tục. `LockService` ngăn các lượt chạy tranh chấp; idempotency bảo đảm chạy lại không nhân đôi; retry/backoff xử lý lỗi tạm thời có giới hạn. Cuối cùng, đối soát số dòng, tổng tiền và trạng thái ngoại lệ trước khi đưa kết quả vào báo cáo BI.
