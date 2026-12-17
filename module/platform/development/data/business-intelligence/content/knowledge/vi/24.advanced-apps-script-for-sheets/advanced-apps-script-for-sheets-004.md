# Chọn trigger đơn giản, trigger cài đặt hoặc chạy thủ công theo tình huống

## Mục tiêu bài học

Trong Google Sheets, Apps Script có thể chạy khi người dùng mở bảng tính, sửa ô, gửi biểu mẫu, thay đổi cấu trúc bảng hoặc theo lịch. Bạn cũng có thể để người dùng chủ động chạy một hàm từ menu, nút hoặc trình chỉnh sửa Apps Script. Chọn sai cơ chế chạy có thể khiến tác vụ không hoạt động, yêu cầu quyền không cần thiết, chạy trùng hoặc thực hiện một thay đổi quan trọng mà không có người xác nhận.

Bài học này giúp bạn **chọn trigger đơn giản (simple trigger), trigger cài đặt (installable trigger) hoặc chạy thủ công** theo mục tiêu, quyền truy cập và mức độ rủi ro của tác vụ.

Sau bài học, bạn có thể:

- Phân biệt trigger đơn giản, trigger cài đặt và hàm chạy thủ công.
- Chọn đúng loại cho các tình huống mở file, sửa ô, gửi Form, thay đổi cấu trúc và chạy theo lịch.
- Đọc event object để biết sự kiện nào đã xảy ra và phạm vi nào bị tác động.
- Hiểu giới hạn quyền, thời gian chạy và danh tính tài khoản thực thi.
- Tạo và quản lý installable trigger, tránh tạo nhiều trigger giống nhau.
- Tách phần hiển thị menu đơn giản khỏi phần xử lý cần cấp quyền.
- Thiết kế thao tác thủ công có xem trước và xác nhận cho hành động quan trọng.
- Xử lý lỗi, ghi log, chống chạy trùng và kiểm soát cập nhật.
- Xây quy trình chọn trigger có thể bảo trì cho hệ thống báo cáo BI.

Bài thuộc chương **Apps Script nâng cao cho Sheets** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Ví dụ dữ liệu:** Bảng Orders, Summary và AuditLog trong bài là mô hình học tập. Các mã, trạng thái và giá trị VND không đại diện cho hệ thống thật. Mọi hành động tự động cần có quy tắc nghiệp vụ và người sở hữu dữ liệu.

## 1. Ba cách để một hàm Apps Script được chạy

### 1.1. Trigger đơn giản (simple trigger)

Đây là một số hàm có tên đặc biệt mà Apps Script tự gọi khi sự kiện tương ứng xảy ra trong một **script gắn với Google Sheets**. Ví dụ:

- **onOpen(e):** khi người có quyền chỉnh sửa mở bảng tính.
- **onEdit(e):** khi người dùng thay đổi giá trị trong bảng tính.
- **onSelectionChange(e):** khi người dùng thay đổi vùng chọn.
- **onInstall(e):** trong một số quy trình cài đặt tiện ích bổ sung.

Simple trigger phù hợp với phản hồi nhỏ, tức thời và không cần dịch vụ yêu cầu cấp quyền, chẳng hạn thêm menu tùy chỉnh hoặc kiểm tra một ô vừa được sửa.

### 1.2. Trigger cài đặt (installable trigger)

Đây là trigger được tạo qua giao diện hoặc Apps Script. Chủ dự án/người cài đặt cấp quyền cho trigger và chọn loại sự kiện, ví dụ:

- On edit.
- On change.
- On form submit.
- Time-driven (theo lịch).

Installable trigger phù hợp khi tác vụ cần dịch vụ yêu cầu cấp quyền, chạy theo lịch hoặc cần nhận loại sự kiện mà simple trigger không cung cấp.

### 1.3. Chạy thủ công

Một hàm không tự chạy khi có sự kiện. Người dùng chủ động gọi nó từ:

- Trình chỉnh sửa Apps Script.
- Menu tùy chỉnh trong Google Sheets.
- Nút/hình vẽ được gán tên hàm trong sheet trên giao diện hỗ trợ.
- Một quy trình vận hành có bước xác nhận của người dùng.

Chạy thủ công phù hợp với tác vụ cần phê duyệt, cần xem trước kết quả, ít khi chạy hoặc có tác động lớn.

### 1.4. Phân biệt trigger với hàm xử lý

Một thiết kế rõ ràng thường tách:

- **Hàm nhận sự kiện:** đọc event object và xác định tác vụ có cần chạy không.
- **Hàm nghiệp vụ:** thực hiện kiểm tra, tính toán hoặc cập nhật.
- **Hàm vận hành:** tạo trigger, hiển thị menu, yêu cầu xác nhận hoặc ghi nhận kết quả.

Ví dụ, onEdit chỉ xác định một ô trạng thái vừa đổi; hàm appendStatusAudit mới thực hiện ghi nhật ký. Nhờ vậy, cùng logic nghiệp vụ có thể được gọi từ trigger hoặc chạy thủ công nếu cần.

## 2. Bảng quyết định: dùng loại nào cho tình huống nào?

| Tình huống | Cách phù hợp thường gặp | Lý do |
|---|---|---|
| Thêm menu khi mở bảng tính | Simple onOpen | Nhanh, không cần dịch vụ ngoài |
| Kiểm tra một ô trạng thái vừa được người dùng sửa | Simple onEdit | Phản hồi ngay, thao tác nhỏ trong file hiện tại |
| Ghi dữ liệu vào một hệ thống khác cần cấp quyền | Installable trigger | Có thể sử dụng dịch vụ đã được cấp quyền |
| Xử lý khi người dùng gửi Google Form | Installable onFormSubmit | Nhận sự kiện nộp biểu mẫu và event object tương ứng |
| Phát hiện thêm/xóa sheet, hàng hoặc thay đổi cấu trúc | Installable onChange | Có thông tin changeType |
| Làm mới bảng tổng hợp mỗi sáng | Time-driven installable trigger | Chạy theo lịch mà không cần người mở file |
| Phát hành báo cáo, ghi đè dữ liệu, gửi thông báo quan trọng | Chạy thủ công có xem trước/xác nhận | Có người chịu trách nhiệm quyết định thời điểm |
| Chạy lại một kỳ đã chốt sau khi kiểm tra | Chạy thủ công hoặc quy trình được phê duyệt | Tránh tự động lặp lại hành động có tác động lớn |
| Tính toán lớn kéo dài hoặc cần theo dõi tiến trình | Chạy thủ công theo lô hoặc thiết kế tác vụ có kiểm soát | Trigger sự kiện không phù hợp với tác vụ dài, khó giám sát |

Bảng này là điểm xuất phát. Trước khi chọn, hãy trả lời ba câu hỏi:

1. **Sự kiện có rõ ràng không?** Có phải một thao tác của người dùng, một lần gửi Form, một thay đổi cấu trúc hay một thời điểm theo lịch?
2. **Có cần quyền mở rộng không?** Hàm có truy cập file khác, gửi email, gọi API hoặc dùng dịch vụ cần cấp quyền không?
3. **Có cần con người xác nhận không?** Nếu chạy nhầm, tác động có khó hoàn tác hoặc ảnh hưởng người khác không?

## 3. Hiểu event object trước khi viết trigger

Khi một trigger được gọi do sự kiện, Apps Script thường truyền vào hàm một đối tượng sự kiện e. Những thuộc tính có sẵn phụ thuộc loại trigger.

| Trigger | Thuộc tính thường dùng | Dùng để |
|---|---|---|
| Simple onOpen | e.source, e.authMode | Bảng tính đã mở, chế độ quyền |
| Simple/installable onEdit | e.range, e.source, e.value, e.oldValue | Vùng ô được sửa, giá trị mới/cũ khi có |
| Installable onChange | e.source, e.changeType | Loại thay đổi cấu trúc |
| Installable onFormSubmit | e.range, e.values, e.namedValues | Dòng phản hồi vừa được ghi |
| Time-driven | Thông tin thời gian trong event nếu có | Lần chạy theo lịch |

**Không phải mọi event object đều có cùng trường.** Không gọi e.range trong hàm xử lý time-driven nếu không có thuộc tính đó. Không giả định e.value luôn tồn tại.

### 3.1. e.range là phạm vi bị tác động

Với onEdit, e.range là vùng ô mà người dùng vừa sửa. Có thể kiểm tra:

~~~javascript
function inspectEditEvent_(e) {
  if (!e || !e.range) return;

  const range = e.range;
  const sheet = range.getSheet();

  console.log({
    sheetName: sheet.getName(),
    row: range.getRow(),
    column: range.getColumn(),
    numRows: range.getNumRows(),
    numColumns: range.getNumColumns()
  });
}
~~~

Một thao tác dán nhiều ô có thể tạo một vùng nhiều hàng/nhiều cột. Nếu logic chỉ xử lý một ô nhưng không kiểm tra kích thước vùng, kết quả có thể không đầy đủ.

### 3.2. e.value và e.oldValue có giới hạn

Trong onEdit, e.value và e.oldValue chỉ có ý nghĩa với một số trường hợp sửa một ô. Với thao tác dán nhiều ô, các trường này có thể không được cung cấp. Khi cần dữ liệu vùng, hãy đọc e.range.getValues() và xử lý toàn bộ vùng theo thiết kế.

Ví dụ an toàn cho logic chỉ chấp nhận sửa một ô:

~~~javascript
function inspectSingleCellEdit_(e) {
  if (!e || !e.range) return;
  if (e.range.getNumRows() !== 1 || e.range.getNumColumns() !== 1) return;

  const newValue = e.value;
  const oldValue = e.oldValue;
  // Tiếp tục xử lý một ô sau khi đã kiểm tra phạm vi.
}
~~~

### 3.3. Không phụ thuộc vào e.user để phân quyền

Thông tin người dùng trong event object có thể không được cung cấp trong mọi ngữ cảnh do chính sách bảo mật. Không thiết kế kiểm soát quyền quan trọng dựa trên giả định e.user luôn có email. Nếu cần phân quyền, hãy dùng cơ chế xác thực và kiểm soát truy cập được tổ chức phê duyệt.

## 4. Simple trigger: dùng khi phản hồi nhỏ trong file hiện tại

### 4.1. onOpen(e) để thêm menu

Một simple trigger thường dùng để thêm menu tùy chỉnh khi người dùng mở bảng tính:

~~~javascript
function onOpen(e) {
  SpreadsheetApp.getUi()
    .createMenu("BI Tools")
    .addItem("Xem hướng dẫn kiểm soát", "showControlHelp")
    .addItem("Xem trước và làm mới Summary", "previewAndRefreshSummary")
    .addToUi();
}

function showControlHelp() {
  SpreadsheetApp.getUi().alert(
    "BI Tools",
    "Kiểm tra dữ liệu đầu vào và trạng thái Summary trước khi phát hành báo cáo.",
    SpreadsheetApp.getUi().ButtonSet.OK
  );
}
~~~

onOpen chỉ dựng menu. Khi người dùng chọn một mục, hàm menu được gọi trong thao tác chủ động của người dùng và có thể yêu cầu cấp quyền nếu cần.

Điều này tạo ra ranh giới hữu ích: **simple trigger mở menu; người dùng chọn lệnh để chạy tác vụ cần quyền**.

### 4.2. onEdit(e) để kiểm tra thay đổi nhỏ

Ví dụ sheet **Orders** có:

- Cột A: order_id.
- Cột E: status.
- Sheet **AuditLog** có các cột timestamp, order_id, old_status, new_status để ghi nhận thời điểm, mã đơn và thay đổi trạng thái.

Ví dụ cấu trúc dữ liệu Orders:

| Cột | Trường | Kiểu dữ liệu |
|---|---|---|
| A | order_id | Text |
| B | order_date | Date |
| C | region | Text |
| D | channel | Text |
| E | status | Text |
| F | amount_vnd | Number |

Hàng 1 là tiêu đề; dữ liệu bắt đầu từ hàng 2. Mã đơn là duy nhất trong ví dụ.

Khi người dùng sửa một ô trong cột E và đặt trạng thái thành COMPLETED, script có thể ghi một dòng nhật ký nội bộ:

~~~javascript
function onEdit(e) {
  if (!e || !e.range || !e.source) return;

  const range = e.range;
  const sheet = range.getSheet();

  // Chỉ xử lý một ô ở cột E, từ hàng dữ liệu trở xuống.
  if (sheet.getName() !== "Orders") return;
  if (range.getRow() < 2) return;
  if (range.getColumn() !== 5) return;
  if (range.getNumRows() !== 1 || range.getNumColumns() !== 1) return;

  const newStatus = String(e.value || "").trim();
  if (newStatus !== "COMPLETED") return;

  const auditSheet = e.source.getSheetByName("AuditLog");
  if (!auditSheet) return;

  const orderId = sheet.getRange(range.getRow(), 1).getValue();
  if (!orderId) return;

  auditSheet.appendRow([
    new Date(),
    orderId,
    String(e.oldValue || ""),
    newStatus
  ]);
}
~~~

Đây là ví dụ minh họa cho phản hồi nhỏ trong cùng workbook. Trong triển khai thật, phải quy định trạng thái nào hợp lệ, ai được sửa và cách xử lý khi thiếu AuditLog.

Nhật ký này chỉ hỗ trợ vận hành; nó không phải audit log bất biến hoặc bằng chứng đầy đủ cho mọi thay đổi. Thao tác dán nhiều ô bị bỏ qua trong ví dụ, còn thay đổi do script/API không kích hoạt onEdit. Nếu cần kiểm toán chính thức, dùng nguồn log và quy trình lưu vết được tổ chức phê duyệt.

### 4.3. Đừng biến onEdit thành quy trình ETL lớn

Không nên dùng simple onEdit để:

- Quét hàng trăm nghìn dòng sau mỗi lần sửa một ô.
- Làm mới nhiều nguồn dữ liệu.
- Gửi email hoặc gọi API cần cấp quyền.
- Chạy vòng lặp kéo dài.
- Tái tạo toàn bộ dashboard.
- Thực hiện hành động không thể hoàn tác.

Nếu một ô được sửa mà script tính lại cả workbook, người dùng sẽ phải chờ và có thể gặp lỗi khi thao tác liên tục. Hãy giới hạn phạm vi, chỉ xử lý phần liên quan hoặc chuyển công việc sang trigger phù hợp hay chạy thủ công.

## 5. Giới hạn quan trọng của simple trigger

Simple trigger thuận tiện vì không cần cài đặt và không tự yêu cầu cấp quyền mở rộng, nhưng có các giới hạn:

- Không thể gọi dịch vụ yêu cầu cấp quyền như một tác vụ gửi email hoặc truy cập file khác cần authorization.
- Có giới hạn thời gian thực thi ngắn; simple trigger có thời gian chạy tối đa **30 giây**.
- onOpen chạy trong ngữ cảnh mở bảng tính với quyền chỉnh sửa; người chỉ có quyền xem hoặc nhận xét không kích hoạt simple onOpen theo cách này.
- Script phải được gắn với tài liệu phù hợp để nhận sự kiện đơn giản của tài liệu đó.
- onEdit (simple hoặc installable) phản ứng với thao tác sửa của người dùng; thay đổi do Apps Script hoặc API thực hiện không tự kích hoạt trigger chỉnh sửa.
- Event object chỉ cung cấp các thuộc tính phù hợp với loại sự kiện; một số trường có thể không có.

Không nên dùng simple trigger nếu tác vụ phụ thuộc quyền mở rộng, cần chạy theo lịch hoặc cần xử lý một quy trình nhiều bước.

### 5.1. Thay đổi do script/API không kích hoạt trigger chỉnh sửa

Ví dụ một hàm thực hiện:

~~~javascript
function setCompletedStatus() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = ss.getSheetByName("Orders");
  sheet.getRange("E2").setValue("COMPLETED");
}
~~~

Lệnh setValue này **không làm onEdit trigger chạy lại**, dù handler là simple hay installable. Nếu sau khi đặt trạng thái cần cập nhật KPI hoặc ghi nhật ký, hãy gọi hàm nghiệp vụ đó trực tiếp trong setCompletedStatus hoặc đưa cả hai thao tác vào một quy trình rõ ràng.

Không thiết kế chuỗi phụ thuộc theo giả định “script sửa ô thì onEdit sẽ tự chạy”.

## 6. Chọn installable trigger khi cần quyền hoặc sự kiện phù hợp

Installable trigger được tạo bằng giao diện hoặc ScriptApp.newTrigger(). Nó có thể gọi các dịch vụ cần cấp quyền theo tài khoản đã cài trigger.

### 6.1. Các loại phổ biến

| Loại installable trigger | Khi xảy ra | Tình huống BI |
|---|---|---|
| On edit | Người dùng sửa giá trị ô | Kiểm tra hoặc đồng bộ một trường theo sự kiện |
| On change | Có thay đổi bảng tính, gồm một số thay đổi cấu trúc | Phát hiện thêm/xóa hàng, cột hoặc sheet |
| On form submit | Người dùng gửi Form và phản hồi được ghi | Kiểm tra dòng phản hồi mới |
| Time-driven | Đến lịch được thiết lập | Tổng hợp báo cáo hàng ngày/tuần |

Chọn trigger đúng với **sự kiện thực tế**. Nếu chỉ cần xử lý lúc có dòng phản hồi mới, không dùng onChange chung rồi tự đoán đó có phải form submit hay không.

### 6.2. On edit cài đặt

Dùng khi xử lý chỉnh sửa cần dịch vụ được cấp quyền hoặc khi cần quản lý trigger cài đặt riêng. Tuy nhiên, nếu cùng lúc tồn tại simple onEdit và installable onEdit gọi logic tương tự, một thao tác sửa có thể làm công việc chạy hai lần.

Hãy xác định rõ mỗi loại trigger gọi hàm nào. Không tạo simple và installable trigger cùng thực hiện một hành động ghi dữ liệu nếu chưa có cơ chế chống trùng.

### 6.3. On change cài đặt

On change phù hợp với một số thay đổi cấu trúc như thêm/xóa hàng, cột, sheet hoặc thay đổi định dạng. Event object thường cung cấp changeType để phân loại.

Ví dụ:

~~~javascript
function handleSpreadsheetChange(e) {
  if (!e || !e.changeType) return;

  const relevantTypes = [
    "INSERT_ROW",
    "REMOVE_ROW",
    "INSERT_COLUMN",
    "REMOVE_COLUMN",
    "INSERT_GRID",
    "REMOVE_GRID"
  ];

  if (!relevantTypes.includes(e.changeType)) return;

  console.log("Cấu trúc bảng tính đã thay đổi:", e.changeType);
}
~~~

Không dùng onChange để thay thế mọi onEdit. Nếu chỉ cần biết một ô trạng thái đổi giá trị, onEdit có phạm vi chính xác hơn.

### 6.4. On form submit cài đặt

Khi Google Form ghi câu trả lời vào một spreadsheet, có thể dùng installable onFormSubmit để kiểm tra dòng mới. Event object của loại này có thể cung cấp e.range, e.values và e.namedValues.

Ví dụ kiểm tra cơ bản:

~~~javascript
function handleFormSubmit(e) {
  if (!e || !e.range || !e.values) return;

  const responseSheet = e.range.getSheet();
  const submittedRow = e.range.getRow();

  console.log({
    sheet: responseSheet.getName(),
    row: submittedRow,
    values: e.values
  });
}
~~~

Hãy tránh ghi lại dữ liệu cá nhân nhạy cảm trong log nếu không có mục đích và quyền phù hợp. Nếu phản hồi có thể chứa nhiều trường, chỉ đọc các cột cần cho tác vụ.

## 7. Quyền thực thi và danh tính của installable trigger

Đây là khác biệt quan trọng nhất giữa simple trigger và installable trigger.

### 7.1. Trigger cài đặt chạy dưới tài khoản của người tạo

Installable trigger thường chạy dưới **tài khoản đã tạo trigger**, kể cả khi một người dùng khác là người gây ra sự kiện.

Ví dụ:

- Nhân viên A cài trigger làm mới báo cáo.
- Nhân viên B sửa dữ liệu trong Orders.
- Trigger được kích hoạt do thao tác của B, nhưng phần xử lý chạy với quyền của A.

Do đó, trigger có thể truy cập tài nguyên mà A được cấp quyền. Nếu A rời tổ chức hoặc mất quyền truy cập, quy trình có thể ngừng hoạt động.

### 7.2. Người tạo trigger cần cấp quyền

Khi cài trigger lần đầu, Apps Script có thể yêu cầu người tạo cấp quyền cho các dịch vụ mà hàm sử dụng, ví dụ mở spreadsheet khác hoặc gửi email.

Không cấp quyền rộng hơn nhu cầu. Đọc dữ liệu từ một workbook không đồng nghĩa cần quyền gửi thư hoặc truy cập mọi file.

### 7.3. Trigger không kế thừa quyền của người vừa sửa ô

Không giả định người gây ra sự kiện sẽ là người cấp quyền cho trigger. Đây là lý do cần chọn tài khoản sở hữu quy trình, quản lý quyền và có phương án bàn giao.

### 7.4. Tránh dùng trigger cá nhân cho quy trình trọng yếu mà không có chủ sở hữu

Với báo cáo phục vụ quyết định kinh doanh, hãy ghi rõ:

- Tài khoản tạo trigger.
- Người chịu trách nhiệm dữ liệu.
- Người có quyền sửa script.
- Workbook và dịch vụ được cấp quyền.
- Quy trình khi tài khoản thay đổi hoặc trigger thất bại.

Nếu tổ chức có tài khoản vận hành được phê duyệt, hãy dùng theo chính sách nội bộ. Không tự ý chuyển quyền sở hữu hoặc dùng tài khoản cá nhân của người khác.

## 8. Tạo installable trigger và tránh cài trùng

Có thể tạo trigger qua giao diện **Apps Script → Triggers → Add Trigger** hoặc bằng mã.

Ví dụ cài trigger theo lịch:

~~~javascript
function installDailySummaryTrigger() {
  const handlerName = "refreshDailySummary";

  const alreadyExists = ScriptApp.getProjectTriggers().some(trigger =>
    trigger.getHandlerFunction() === handlerName &&
    trigger.getEventType() === ScriptApp.EventType.CLOCK
  );

  if (alreadyExists) {
    console.log("Trigger lịch đã tồn tại cho tài khoản hiện tại.");
    return;
  }

  ScriptApp.newTrigger(handlerName)
    .timeBased()
    .everyDays(1)
    .atHour(7)
    .create();
}
~~~

Chạy installDailySummaryTrigger thủ công một lần trong trình chỉnh sửa Apps Script và cấp quyền nếu được yêu cầu. Sau đó, trigger sẽ gọi refreshDailySummary theo lịch.

### 8.1. Vì sao cần kiểm tra trước khi tạo?

Nếu mỗi lần mở menu hoặc chạy hàm cài đặt lại tạo thêm một trigger, một tác vụ có thể chạy nhiều lần:

- Ghi nhiều bản ghi trùng.
- Gửi nhiều thông báo.
- Cập nhật cùng bảng nhiều lần.
- Tiêu thụ hạn mức và làm khó điều tra.

Hàm ví dụ kiểm tra trigger cùng handler và loại sự kiện trước khi tạo. getProjectTriggers chỉ liệt kê trigger thuộc dự án và người dùng hiện tại; nó không phải danh sách toàn bộ trigger của mọi người dùng khác.

### 8.2. Xóa trigger khi không còn dùng

Có thể liệt kê và xóa trigger của người dùng hiện tại:

~~~javascript
function removeDailySummaryTrigger() {
  const handlerName = "refreshDailySummary";

  ScriptApp.getProjectTriggers().forEach(trigger => {
    if (
      trigger.getHandlerFunction() === handlerName &&
      trigger.getEventType() === ScriptApp.EventType.CLOCK
    ) {
      ScriptApp.deleteTrigger(trigger);
    }
  });
}
~~~

Không xóa trigger của người khác bằng giả định rằng danh sách của bạn là đầy đủ. Khi ngừng một quy trình, ghi lại lý do, người duyệt và ngày thay đổi.

## 9. Trigger theo lịch: dùng khi tác vụ cần chạy định kỳ

Time-driven installable trigger phù hợp với tác vụ tổng hợp hoặc kiểm tra theo lịch, ví dụ:

- Làm mới bảng Summary mỗi sáng.
- Kiểm tra dữ liệu thiếu sau khi pipeline nạp xong.
- Tạo ảnh chụp KPI theo tuần.
- Cập nhật trạng thái kỳ báo cáo.

Không cần người dùng mở bảng tính tại thời điểm chạy. Trigger sẽ chạy dưới tài khoản đã cài đặt.

### 9.1. Lịch giờ không phải cam kết chính xác từng phút

Ví dụ:

~~~javascript
ScriptApp.newTrigger("refreshDailySummary")
  .timeBased()
  .everyDays(1)
  .atHour(7)
  .create();
~~~

Cấu hình atHour(7) chọn một khung giờ trong giờ 7 theo múi giờ của dự án/script; thời điểm thực thi có thể được hệ thống phân bổ trong khung đó. Không dùng trigger này làm cam kết SLA chính xác lúc 07:00:00.

Kiểm tra múi giờ dự án Apps Script và múi giờ bảng tính có phù hợp không. Nếu báo cáo tổng hợp theo ngày hoặc tháng, phải dùng đúng múi giờ nghiệp vụ khi tạo khóa thời gian.

### 9.2. Lưu ID bảng tính cho tác vụ chạy nền

Một time-driven trigger không nên phụ thuộc vào việc có một spreadsheet đang mở trên màn hình. Có thể lưu ID workbook khi cài đặt:

~~~javascript
function setupDailySummary() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  if (!ss) {
    throw new Error("Hãy chạy hàm này từ bảng tính được cấu hình.");
  }

  PropertiesService.getScriptProperties()
    .setProperty("BI_SPREADSHEET_ID", ss.getId());

  const handlerName = "refreshDailySummary";
  const exists = ScriptApp.getProjectTriggers().some(trigger =>
    trigger.getHandlerFunction() === handlerName &&
    trigger.getEventType() === ScriptApp.EventType.CLOCK
  );

  if (!exists) {
    ScriptApp.newTrigger(handlerName)
      .timeBased()
      .everyDays(1)
      .atHour(7)
      .create();
  }
}
~~~

Chạy setupDailySummary thủ công từ Apps Script Editor một lần, sau đó cấp quyền theo yêu cầu. Hàm lưu ID trong Script Properties và tạo trigger nếu tài khoản hiện tại chưa có trigger tương ứng. Mẫu installDailySummaryTrigger ở mục 8 chỉ minh họa thao tác tạo; trong workbook thực tế, dùng một hàm cài đặt thống nhất và không chạy cả hai mẫu cho cùng handler. Nếu muốn đổi giờ chạy, hãy xóa trigger cũ của tài khoản cài đặt rồi tạo lại theo lịch mới; đoạn kiểm tra tồn tại không tự sửa lịch của trigger đã có.

### 9.3. Ví dụ hàm làm mới Summary

Giả sử sheet **Orders** có các tiêu đề chính xác ở hàng 1:

- order_id
- order_date
- status
- amount_vnd

Sheet **Summary** có các tiêu đề ở hàng 1:

- month_key
- completed_orders
- completed_amount_vnd

Với năm dòng dữ liệu mẫu sau trong Orders:

| order_id | order_date | status | amount_vnd |
|---|---|---|---:|
| O001 | 03/01/2026 | COMPLETED | 1.200.000 |
| O002 | 05/01/2026 | COMPLETED | 800.000 |
| O003 | 11/01/2026 | CANCELLED | 400.000 |
| O004 | 02/02/2026 | COMPLETED | 900.000 |
| O005 | 08/02/2026 | PENDING | 500.000 |

Hàm phải tạo hai hàng Summary: **2026-01 / 2 đơn / 2.000.000 VND** và **2026-02 / 1 đơn / 900.000 VND**. Các dòng CANCELLED và PENDING không được cộng vào measure này.

Hàm sau đọc nguồn một lần, tổng hợp trong bộ nhớ rồi ghi kết quả theo lô:

~~~javascript
function refreshDailySummary() {
  const spreadsheetId = PropertiesService.getScriptProperties()
    .getProperty("BI_SPREADSHEET_ID");

  if (!spreadsheetId) {
    throw new Error("Chưa cấu hình BI_SPREADSHEET_ID. Hãy chạy setupDailySummary.");
  }

  const ss = SpreadsheetApp.openById(spreadsheetId);
  const source = ss.getSheetByName("Orders");
  const summary = ss.getSheetByName("Summary");

  if (!source || !summary) {
    throw new Error("Thiếu sheet Orders hoặc Summary.");
  }

  const values = source.getDataRange().getValues();
  if (values.length === 0) {
    throw new Error("Sheet Orders chưa có hàng tiêu đề.");
  }

  const headers = values[0].map(value => String(value).trim());
  const index = {
    orderId: headers.indexOf("order_id"),
    orderDate: headers.indexOf("order_date"),
    status: headers.indexOf("status"),
    amount: headers.indexOf("amount_vnd")
  };

  if (Object.values(index).some(position => position < 0)) {
    throw new Error("Thiếu một trong các cột bắt buộc của Orders.");
  }

  const totalsByMonth = new Map();
  const timeZone = ss.getSpreadsheetTimeZone();

  for (const row of values.slice(1)) {
    const orderId = row[index.orderId];
    if (orderId === "" || orderId === null) continue;

    const status = String(row[index.status]).trim();
    if (status !== "COMPLETED") continue;

    const orderDate = row[index.orderDate];
    if (!(orderDate instanceof Date) || isNaN(orderDate.getTime())) {
      throw new Error("Ngày không hợp lệ ở đơn " + orderId);
    }

    const amount = row[index.amount];
    if (typeof amount !== "number" || !Number.isFinite(amount)) {
      throw new Error("Giá trị tiền không hợp lệ ở đơn " + orderId);
    }

    const monthKey = Utilities.formatDate(
      orderDate,
      timeZone,
      "yyyy-MM"
    );

    const current = totalsByMonth.get(monthKey) || {
      orders: 0,
      amount: 0
    };

    current.orders += 1;
    current.amount += amount;
    totalsByMonth.set(monthKey, current);
  }

  const output = [...totalsByMonth.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([month, total]) => [
      month,
      total.orders,
      total.amount
    ]);

  const lastRow = summary.getLastRow();
  if (lastRow > 1) {
    summary.getRange(2, 1, lastRow - 1, 3).clearContent();
  }

  if (output.length > 0) {
    summary.getRange(2, 1, output.length, 3).setValues(output);
  }
}
~~~

Thiết kế này có một lần đọc vùng Orders và một lần ghi vùng Summary, thay vì đọc/ghi từng ô trong vòng lặp. Hàm không tạo sheet hoặc tự đoán cấu trúc; nếu thiếu sheet, tiêu đề hoặc dữ liệu bắt buộc, nó báo lỗi để người vận hành điều tra.

month_key là khóa Text dạng yyyy-MM để sắp xếp và nhóm trong ví dụ. Nếu Summary cần nối với một calendar dimension bằng ngày thật, hãy tạo month_start kiểu Date theo múi giờ nghiệp vụ và kiểm tra quan hệ trước khi phát hành. Sheet Summary trong ví dụ dành riêng cho vùng kết quả A:C. Trong workbook thật, kiểm tra watermark/trạng thái nạp đã hoàn tất trước khi xóa và ghi lại Summary; không coi nguồn trống do lỗi nạp là một kỳ có 0 đơn.

**Chú ý:** Mẫu này giả định một dòng Orders là một đơn và dữ liệu đầy đủ cho phạm vi cần tổng hợp. Nếu một đơn có nhiều dòng mặt hàng, phải đổi phép đếm sang distinct order_id và xác định cách tổng hợp amount trước khi dùng.

### 9.4. Tạo trigger onEdit hoặc onFormSubmit bằng mã

Ví dụ cài trigger onEdit cho hàm có tên riêng:

~~~javascript
function installOrderEditTrigger() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const handlerName = "handleOrderEdit";

  const exists = ScriptApp.getProjectTriggers().some(trigger =>
    trigger.getHandlerFunction() === handlerName &&
    trigger.getEventType() === ScriptApp.EventType.ON_EDIT &&
    trigger.getTriggerSourceId() === ss.getId()
  );

  if (!exists) {
    ScriptApp.newTrigger(handlerName)
      .forSpreadsheet(ss)
      .onEdit()
      .create();
  }
}
~~~

Hàm handleOrderEdit phải được định nghĩa riêng và chỉ xử lý các trường hợp cần thiết. Không đặt cùng logic trong cả simple onEdit và installable handler nếu chưa thiết kế chống chạy trùng.

Với Form responses, trigger cài đặt có thể được tạo bằng:

~~~javascript
function installFormSubmitTrigger() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const handlerName = "handleFormSubmit";

  const exists = ScriptApp.getProjectTriggers().some(trigger =>
    trigger.getHandlerFunction() === handlerName &&
    trigger.getEventType() === ScriptApp.EventType.ON_FORM_SUBMIT &&
    trigger.getTriggerSourceId() === ss.getId()
  );

  if (!exists) {
    ScriptApp.newTrigger(handlerName)
      .forSpreadsheet(ss)
      .onFormSubmit()
      .create();
  }
}
~~~

Cần chọn đúng spreadsheet nhận phản hồi. Một trigger cài đặt không tự biết sheet nào là bảng phản hồi nếu dự án có nhiều nguồn.

## 10. Chạy thủ công khi cần người chịu trách nhiệm xác nhận

Không phải tác vụ nào cũng nên tự chạy. Nếu hành động có thể ghi đè dữ liệu, chốt kỳ, gửi báo cáo ra ngoài hoặc ảnh hưởng nhiều người, nên có bước xem trước và xác nhận.

### 10.1. Menu tùy chỉnh là điểm gọi lệnh

Hãy dùng menu onOpen đã tạo ở mục 4.1. Mục này định nghĩa hàm mà menu gọi; không cần khai báo thêm một onOpen thứ hai trong cùng dự án.

Hàm menu được gọi khi người dùng chọn mục:

~~~javascript
function previewAndRefreshSummary() {
  const ui = SpreadsheetApp.getUi();

  const response = ui.alert(
    "Làm mới bảng tổng hợp",
    "Hệ thống sẽ tính lại Summary từ các đơn COMPLETED trong Orders. Bạn có muốn tiếp tục?",
    ui.ButtonSet.YES_NO
  );

  if (response !== ui.Button.YES) {
    return;
  }

  try {
    refreshDailySummary();
    ui.alert("Đã hoàn tất làm mới Summary.");
  } catch (error) {
    console.error(error);
    ui.alert("Không thể làm mới Summary: " + error.message);
    throw error;
  }
}
~~~

Hàm này giả định workbook đã được cấu hình BI_SPREADSHEET_ID và người dùng đã cấp quyền cần thiết. Nếu chạy từ menu lần đầu, Google có thể yêu cầu người dùng cấp quyền cho hàm nghiệp vụ.

### 10.2. Chạy từ Apps Script Editor

Trong trình chỉnh sửa Apps Script, chọn hàm cần chạy rồi nhấn **Run**. Cách này phù hợp với:

- Cài đặt trigger lần đầu.
- Chạy thử một hàm mới.
- Xử lý lại một kỳ sau khi điều tra lỗi.
- Chạy tác vụ quản trị chỉ dành cho người có quyền sửa script.

Người chạy có thể phải cấp quyền. Đọc kỹ màn hình quyền và chỉ cấp nếu hiểu hàm cần truy cập dịch vụ nào.

### 10.3. Nút/hình vẽ trong sheet

Trong giao diện Google Sheets trên máy tính, có thể gán tên hàm cho hình vẽ hoặc hình ảnh được chèn vào sheet. Khi người dùng bấm, hàm được gọi. Đây là cách tạo nút thao tác cho người dùng không cần mở Apps Script Editor.

Nút chỉ là giao diện gọi hàm. Nó **không tự tạo quyền**, không thay thế xác nhận nghiệp vụ và không phải trigger tự động. Cần kiểm thử quyền của người bấm và khả năng sử dụng trên giao diện/thiết bị thực tế.

### 10.4. Khi nào phải có bước xem trước?

Nên yêu cầu xác nhận nếu tác vụ:

- Ghi đè hoặc xóa vùng dữ liệu.
- Đánh dấu một kỳ đã chốt.
- Xuất hoặc chia sẻ báo cáo.
- Gửi thông báo đến người khác.
- Chạy lại một batch có thể tạo dữ liệu trùng.
- Thay đổi cấu trúc hoặc quyền truy cập.

Một hộp thoại YES/NO không thay thế phân quyền. Người dùng vẫn phải có quyền phù hợp và tác vụ nên có log, kiểm tra đầu vào, khả năng khôi phục.

## 11. Cây quyết định chọn trigger

~~~mermaid
flowchart TD
    A["Có cần tự chạy khi một sự kiện xảy ra?"] -->|Không| M["Chạy thủ công từ menu, nút hoặc Editor"]
    A -->|Có| B["Sự kiện là mở file hoặc sửa ô nhỏ trong cùng file?"]
    B -->|Có| C["Không cần dịch vụ yêu cầu cấp quyền?"]
    C -->|Có| S["Simple onOpen / onEdit"]
    C -->|Không| I["Installable trigger"]
    B -->|Không| D["Sự kiện là Form, thay đổi cấu trúc hay lịch?"]
    D -->|Có| I
    D -->|Không| M
    I --> E["Xác định tài khoản cài, quyền, lịch và chống chạy trùng"]
    S --> F["Giới hạn phạm vi và thời gian xử lý"]
    M --> G["Xem trước, xác nhận, ghi nhận kết quả"]
~~~

### 11.1. Áp dụng cho các tình huống BI

| Tình huống | Lựa chọn | Thiết kế cần có |
|---|---|---|
| Mở workbook và hiển thị menu BI | Simple onOpen | Menu chỉ gọi các hàm đã xác định |
| Người dùng đổi status của một đơn | Simple onEdit nếu chỉ xử lý trong file | Kiểm tra sheet, cột, hàng và kích thước vùng |
| Ghi kết quả vào workbook khác | Installable trigger hoặc chạy thủ công | Quyền truy cập, tài khoản cài, log |
| Khi Form nhận phản hồi mới | Installable onFormSubmit | Kiểm tra event object và khóa phản hồi |
| Báo cáo tổng hợp chạy mỗi sáng | Time-driven installable | Múi giờ, watermark, kiểm tra đầu vào, xử lý lỗi |
| Chốt quý và phát hành số liệu | Chạy thủ công có phê duyệt | Xem trước, đối soát và ghi nhận người duyệt |
| Xóa dữ liệu cũ theo chính sách lưu trữ | Chạy thủ công hoặc quy trình quản trị riêng | Sao lưu, phạm vi rõ, phê duyệt và khả năng phục hồi |

## 12. Chống chạy trùng và xử lý nhiều sự kiện đồng thời

Trigger tự động có thể được cài nhiều lần hoặc nhận nhiều sự kiện gần nhau. Nếu hàm ghi một dòng mới mỗi lần chạy, dữ liệu có thể bị nhân đôi.

### 12.1. Không cài nhiều trigger giống nhau

Trước khi tạo trigger, kiểm tra handler và event type. Đồng thời, rà soát trang **Triggers** trong Apps Script vì trigger có thể do nhiều tài khoản khác nhau tạo.

Nếu có cả simple onEdit và installable onEdit cùng thực hiện một thao tác, một lần sửa có thể tạo hai lần ghi. Hãy giữ một đường gọi cho mỗi hành động hoặc thiết kế cơ chế chống trùng.

### 12.2. Thiết kế thao tác idempotent

Một thao tác idempotent có thể chạy lại mà không làm kết quả cuối bị nhân đôi.

Ví dụ:

- Cập nhật trạng thái của một dòng theo order_id.
- Ghi kết quả vào một hàng Summary xác định bằng month_start.
- Dùng response ID hoặc khóa sự kiện để kiểm tra đã xử lý chưa.
- Ghi đè một vùng kết quả đã xác định thay vì luôn append thêm bản sao.

Đối với audit log, append là hành động tạo thêm dòng nên cần chính sách phát hiện sự kiện lặp và lưu khóa tham chiếu. Không giả định mỗi lần trigger chạy tương ứng một sự kiện duy nhất.

### 12.3. Dùng LockService khi có thể chạy đồng thời

Nếu nhiều lần chạy có thể cập nhật cùng vùng, LockService giúp tránh hai lần thực thi cùng bước vào vùng tới hạn:

~~~javascript
function updateSharedSummarySafely() {
  const lock = LockService.getDocumentLock();

  if (!lock.tryLock(5000)) {
    throw new Error("Không lấy được khóa cập nhật Summary.");
  }

  try {
    // Đọc, tính và ghi vùng Summary trong phạm vi khóa.
    refreshDailySummary();
  } finally {
    lock.releaseLock();
  }
}
~~~

Ví dụ này minh họa khóa tài liệu trong cùng một spreadsheet. Chọn loại lock và phạm vi khóa phù hợp với kiến trúc thực tế. Lock không thay thế kiểm tra trùng khóa nghiệp vụ và không bảo đảm chống xử lý lại cùng một sự kiện.

### 12.4. Không dựa vào trigger để tạo chuỗi gọi ngầm

Thay đổi ô do Apps Script/API thực hiện không tự kích hoạt onEdit. Nếu hàm A ghi ô rồi cần hàm B chạy, hãy gọi B trực tiếp hoặc đưa cả hai vào một quy trình điều phối. Cách này dễ kiểm soát thứ tự, lỗi và tính lặp hơn.

## 13. Ghi log, xử lý lỗi và theo dõi trigger

Một trigger chạy nền có thể thất bại khi thiếu quyền, mất sheet, sai tiêu đề, vượt giới hạn hoặc gặp dữ liệu bất thường. Người dùng không nhất thiết nhìn thấy lỗi ngay trên sheet.

### 13.1. Không nuốt lỗi

Mẫu không nên dùng:

~~~javascript
function refreshWithSilentFailure() {
  try {
    refreshDailySummary();
  } catch (error) {
    console.log(error);
  }
}
~~~

Hàm chỉ ghi log rồi kết thúc bình thường có thể làm quy trình giám sát khó nhận ra thất bại. Nếu lỗi khiến tác vụ chưa hoàn tất, ghi thông tin cần thiết rồi ném lỗi trở lại:

~~~javascript
function refreshWithFailureSignal() {
  try {
    refreshDailySummary();
  } catch (error) {
    console.error("Refresh Summary thất bại:", error);
    throw error;
  }
}
~~~

Không ghi toàn bộ dữ liệu khách hàng hoặc thông tin nhạy cảm vào log. Chỉ ghi mã batch, sheet, loại lỗi, thời gian và thông tin tối thiểu để điều tra.

### 13.2. Theo dõi Executions và Triggers

Trong Apps Script Editor:

- **Executions:** xem lần chạy, thời gian, trạng thái và lỗi.
- **Triggers:** xem trigger do tài khoản hiện tại cài đặt, loại sự kiện và hàm xử lý.
- **Logs:** đọc thông tin log do script ghi.

Nếu tác vụ định kỳ không chạy, kiểm tra tài khoản cài trigger, quyền truy cập, lỗi lần chạy gần nhất, múi giờ và hạn mức.

### 13.3. Hạn mức và thời gian chạy

Apps Script có giới hạn thời gian thực thi, số lần gọi dịch vụ và hạn mức theo tài khoản/dịch vụ. Các mức có thể thay đổi theo loại tài khoản và chính sách Google. Không thiết kế quy trình dựa trên một con số quota cố định mà không kiểm tra tài liệu hiện hành và trang lỗi thực tế.

Nếu tác vụ tiến gần giới hạn, chia thành các lô có checkpoint, xử lý theo batch và lưu trạng thái tiếp tục. Không dùng một trigger onEdit để chạy một công việc dài.

## 14. Bảo mật, dữ liệu và quyền tối thiểu

Trigger có thể làm một việc tự động với quyền của tài khoản cài đặt. Vì vậy, trước khi bật tự động hóa:

- Chỉ cấp các quyền cần thiết cho hàm.
- Xác định ai được sửa script và ai được cài trigger.
- Không lưu mật khẩu, token hoặc thông tin xác thực trong ô sheet.
- Không đưa dữ liệu nhạy cảm vào Logger hoặc thông báo lỗi.
- Kiểm tra quyền chia sẻ của workbook và các file mà script mở.
- Có người chịu trách nhiệm khi tài khoản tạo trigger thay đổi.
- Không gửi dữ liệu ra ngoài nếu chưa có mục đích, quyền và phê duyệt phù hợp.

Simple trigger không yêu cầu cấp quyền mở rộng không có nghĩa là dữ liệu trong workbook tự động an toàn. Quyền truy cập file vẫn do cơ chế chia sẻ của Google Sheets quyết định.

## 15. Quy trình cài đặt và nghiệm thu một trigger

Một quy trình triển khai có thể gồm:

1. **Viết rõ mục đích:** sự kiện nào cần kích hoạt và kết quả mong muốn.
2. **Chọn cơ chế:** simple, installable hay manual.
3. **Xác định dữ liệu đầu vào:** sheet, cột, khóa, trạng thái và phạm vi.
4. **Tách hàm nghiệp vụ:** không nhồi toàn bộ quy trình vào hàm trigger.
5. **Kiểm tra quyền:** dịch vụ nào cần cấp quyền, tài khoản nào cài trigger.
6. **Kiểm tra chống trùng:** một hành động không tạo nhiều trigger hoặc nhiều dòng kết quả.
7. **Thử trên bản sao:** sửa một ô, dán nhiều ô, gửi Form hoặc chờ lịch theo từng ca cần kiểm tra.
8. **Đối soát đầu ra:** số dòng, số đơn, tổng tiền và trạng thái phải khớp.
9. **Kiểm tra lỗi:** thiếu sheet, sai tiêu đề, thiếu quyền và dữ liệu không hợp lệ.
10. **Ghi nhận vận hành:** owner, tài khoản cài, múi giờ, lịch, cách tắt và quy trình bàn giao.

Không cài trigger vào workbook sản xuất trước khi đã kiểm tra hành vi với dữ liệu thử và xác định cách xử lý khi chạy sai.

## 16. Những lỗi thường gặp khi chọn trigger

### 16.1. Dùng simple onEdit để gửi email

Simple trigger không thể gọi dịch vụ yêu cầu cấp quyền như gửi email. Chọn installable trigger nếu tự động gửi là yêu cầu đã được phê duyệt, hoặc dùng thao tác thủ công để người có quyền xác nhận.

### 16.2. Dùng onChange cho mọi thay đổi ô

onChange phục vụ các thay đổi bảng tính và cấu trúc; nếu cần đọc chính xác ô được sửa, onEdit phù hợp hơn.

### 16.3. Cài trigger mỗi lần mở file

Nếu đặt lệnh tạo trigger bên trong onOpen, mỗi lần mở file có thể tạo thêm trigger. Hãy dùng hàm cài đặt riêng, kiểm tra trigger đã tồn tại và chỉ chạy thủ công khi thiết lập.

### 16.4. Nghĩ rằng trigger chạy bằng quyền người sửa ô

Installable trigger chạy dưới tài khoản người tạo trigger. Quản lý owner và quyền truy cập trước khi dùng trong quy trình quan trọng.

### 16.5. Dùng time-driven trigger như lịch đúng từng phút

atHour chọn khung giờ; không đảm bảo đúng giây hoặc đúng phút. Với quy trình cần SLA chặt, cần kiến trúc điều phối và giám sát phù hợp.

### 16.6. Cho rằng script sửa ô sẽ kích hoạt onEdit

Thao tác setValue hoặc cập nhật qua API không tự kích hoạt onEdit. Gọi hàm xử lý tiếp theo trực tiếp.

### 16.7. Bỏ qua thao tác dán nhiều ô

e.value có thể không có khi vùng sửa có nhiều ô. Kiểm tra kích thước e.range và đọc getValues nếu cần.

### 16.8. Tạo cả simple và installable onEdit cho cùng hành động

Một lần sửa có thể chạy hai đường xử lý. Dùng một handler hoặc thiết kế chống trùng và kiểm tra số lần thực thi.

### 16.9. Ghi log dữ liệu quá chi tiết

Logger không phải kho lưu trữ an toàn. Chỉ ghi thông tin tối thiểu phục vụ điều tra, không đưa token hoặc dữ liệu nhạy cảm vào log.

### 16.10. Không có quy trình bàn giao

Trigger gắn với tài khoản tạo. Khi người đó nghỉ việc hoặc mất quyền, quy trình có thể dừng. Ghi owner, quyền, lịch và hướng dẫn chuyển giao.

## 17. Bài tập thực hành

Dùng mô hình Orders, Summary và AuditLog đã mô tả. Không gửi email hoặc chia sẻ dữ liệu ra ngoài trong các bài tập; mọi thay đổi chỉ thực hiện trên bản sao thử nghiệm.

### Bài 1 — Chọn cơ chế chạy

Chọn simple trigger, installable trigger hoặc manual cho từng tình huống và giải thích:

1. Hiển thị menu BI khi mở file.
2. Kiểm tra ô status vừa được sửa trong cùng workbook.
3. Ghi kết quả sang một spreadsheet khác cần cấp quyền.
4. Làm mới Summary vào mỗi buổi sáng.
5. Chốt kỳ quý và ghi đè vùng báo cáo đã phát hành.
6. Xử lý một dòng Google Form mới.

### Bài 2 — Đọc event object

1. onEdit cần thuộc tính nào để biết sheet và vùng bị sửa?
2. Khi người dùng dán 20 ô, có thể luôn dựa vào e.value không?
3. onChange dùng thuộc tính nào để biết loại thay đổi?
4. onFormSubmit có thể cung cấp những dữ liệu nào?
5. Vì sao không dùng e.user làm cơ chế phân quyền duy nhất?

### Bài 3 — Simple trigger và quyền

Một script gắn với spreadsheet cần thêm menu khi mở file và gửi email khi status đổi thành COMPLETED.

1. Phần nào có thể dùng simple onOpen?
2. Có nên gọi dịch vụ gửi email trực tiếp từ simple onEdit không?
3. Nếu tổ chức phê duyệt tự động gửi, nên chọn cách nào?
4. Nếu cần người quản lý xác nhận trước khi gửi, nên thiết kế ra sao?

### Bài 4 — Trigger theo lịch

1. Vì sao time-driven trigger không nên phụ thuộc một spreadsheet đang mở?
2. Nên lưu thông tin gì để mở đúng workbook khi chạy nền?
3. atHour(7) có bảo đảm chạy đúng 07:00:00 không?
4. Vì sao cần kiểm tra timezone của dự án?
5. Nêu một cách tránh cài nhiều trigger cùng handler.

### Bài 5 — Chống chạy trùng

Một lần chỉnh sửa status khiến AuditLog xuất hiện hai dòng giống nhau.

1. Nêu hai nguyên nhân có thể xảy ra.
2. Nếu có cả simple onEdit và installable onEdit, điều gì có thể xảy ra?
3. Idempotent update là gì?
4. LockService giúp giải quyết loại vấn đề nào?
5. LockService có thay thế kiểm tra khóa nghiệp vụ hoặc chống xử lý lại sự kiện không?

### Bài 6 — Xử lý lỗi

Một trigger hằng ngày không cập nhật Summary.

Hãy nêu thứ tự kiểm tra:

1. Trigger có tồn tại không?
2. Tài khoản nào tạo trigger?
3. Có lỗi trong Executions không?
4. Workbook, sheet và tiêu đề còn đúng không?
5. Quyền và quota có vấn đề không?
6. Mốc thời gian và timezone có phù hợp không?

### Bài 7 — Phân tích một yêu cầu

Nhóm BI muốn tự động:
- Khi Form có phản hồi mới, kiểm tra trường bắt buộc.
- Mỗi ngày tổng hợp số đơn COMPLETED theo tháng.
- Khi chốt quý, xuất một báo cáo để quản lý duyệt trước khi phát hành.

Hãy chọn trigger cho từng bước, nêu hàm xử lý và kiểm soát cần có.

### Bài 8 — Viết kế hoạch nghiệm thu

Soạn checklist để kiểm tra một installable time-driven trigger trước khi dùng trên workbook chính thức. Bao gồm quyền, owner, timezone, chống chạy trùng, dữ liệu đầu vào, kết quả, log và cách tắt trigger.

## 18. Gợi ý tự đối chiếu

### Bài 1

1. Simple onOpen: thêm menu.
2. Simple onEdit: phản hồi nhỏ trong cùng file, không cần dịch vụ yêu cầu cấp quyền.
3. Installable trigger: khi cần quyền mở file khác; nếu thao tác quan trọng có thể chọn manual.
4. Time-driven installable trigger: chạy định kỳ.
5. Manual có xem trước và phê duyệt: tránh ghi đè báo cáo đã phát hành ngoài ý muốn.
6. Installable onFormSubmit: xử lý dòng phản hồi mới.

### Bài 2

- onEdit: e.range, e.source; e.value/e.oldValue chỉ có trong trường hợp phù hợp.
- Dán 20 ô: không giả định e.value tồn tại; đọc e.range.getValues() nếu xử lý vùng.
- onChange: e.changeType.
- onFormSubmit: có thể có e.range, e.values, e.namedValues.
- e.user có thể không được cung cấp; phân quyền phải dựa trên cơ chế xác thực/quyền truy cập phù hợp.

### Bài 3

onOpen có thể dựng menu. Simple onEdit không được dùng để gọi dịch vụ gửi email cần authorization. Nếu tự động gửi đã được duyệt, dùng installable trigger với owner và quyền rõ ràng. Nếu cần quản lý xác nhận, menu/nút gọi hàm thủ công, hiển thị xem trước và xác nhận trước khi gửi.

### Bài 4

Time-driven chạy nền, không có bảo đảm spreadsheet đang mở. Lưu spreadsheet ID trong Script Properties hoặc cấu hình được quản trị để mở đúng file. atHour(7) là khung giờ theo cấu hình, không phải cam kết đúng 07:00:00. Kiểm tra timezone dự án và workbook. Trước khi tạo, dùng getProjectTriggers kiểm tra handler/event type; lưu ý danh sách chỉ thuộc người dùng hiện tại.

### Bài 5

Hai dòng audit có thể do cài trùng trigger, hoặc simple và installable cùng gọi một logic. Idempotent update là cập nhật theo khóa để chạy lại không nhân bản kết quả. LockService giúp ngăn các lần chạy đồng thời cùng vào vùng tới hạn. Lock không tự xác định sự kiện nào đã xử lý và không thay kiểm tra khóa nghiệp vụ.

### Bài 6

Kiểm tra trigger trong trang Triggers; xác định tài khoản tạo; xem Executions và lỗi; kiểm tra sheet/tiêu đề/ID workbook; xác minh quyền, hạn mức; cuối cùng đối chiếu timezone và cửa sổ chạy. Sau khi sửa, chạy thử hàm thủ công trên bản sao và đối soát kết quả.

### Bài 7

- Form mới: installable onFormSubmit; kiểm tra trường bắt buộc và ghi trạng thái ngoại lệ theo response ID.
- Tổng hợp hàng ngày: time-driven installable trigger; dùng timezone đúng, đọc dữ liệu theo batch, cập nhật Summary idempotent và ghi log.
- Chốt quý: manual có xem trước, đối soát và phê duyệt trước khi phát hành.

### Bài 8

Checklist nên có: mục đích trigger; handler; event type; tài khoản cài và quyền; ID workbook; timezone và lịch; kiểm tra trigger trùng; dữ liệu mẫu và kết quả chuẩn; kiểm tra lỗi thiếu sheet/tiêu đề/quyền; log và trang Executions; owner dự phòng; cách xóa trigger và quy trình khôi phục.

## Ghi nhớ để áp dụng

Hãy chọn trigger dựa trên **sự kiện, quyền và mức độ cần con người kiểm soát**. Simple trigger phù hợp với phản hồi nhỏ trong tài liệu hiện tại. Installable trigger phù hợp khi cần sự kiện chuyên biệt, quyền mở rộng hoặc lịch chạy nền. Chạy thủ công phù hợp khi cần xem trước, phê duyệt hoặc xử lý tác vụ có tác động lớn.

Trước khi triển khai, hãy xác nhận: **sự kiện nào thực sự kích hoạt hàm? Event object có đủ dữ liệu không? Tài khoản nào thực thi? Hàm có cần quyền mở rộng không? Một sự kiện có thể tạo nhiều lần chạy không? Nếu lỗi xảy ra, ai nhận biết và xử lý?**

Một hệ thống báo cáo BI đáng tin không chỉ tự động chạy; nó phải chạy đúng lúc, đúng quyền, đúng dữ liệu, có thể kiểm tra và có người chịu trách nhiệm.
