# Kiểm tra múi giờ và tài khoản thực thi khi đặt lịch bằng trigger theo thời gian

## 1. Vì sao một trigger chạy đúng hàm nhưng sai giờ hoặc sai quyền?

Một nhóm BI dùng Google Sheets để tổng hợp báo cáo mỗi sáng. Apps Script được đặt lịch chạy gần **09:15 giờ Việt Nam**, đọc bảng dữ liệu và ghi trạng thái làm mới. Một hôm báo cáo xuất hiện sớm hơn giờ họp; hôm khác trigger báo không có quyền đọc spreadsheet. Nhóm kiểm tra thấy hàm vẫn đúng và trigger vẫn tồn tại, nhưng chưa kiểm tra hai yếu tố quan trọng: **múi giờ được dùng để lập lịch** và **tài khoản sở hữu trigger**.

Trong Google Apps Script, trigger theo thời gian (*time-driven trigger*) chạy tự động theo lịch. Trigger cài đặt (*installable trigger*) chạy dưới quyền của **tài khoản đã tạo trigger**. Lịch cũng gắn với một múi giờ xác định; múi giờ của dự án script, spreadsheet và thiết bị của người xem có thể khác nhau.

Trong công việc **BUSINESS_INTELLIGENCE**, nhầm giờ hoặc tài khoản có thể khiến báo cáo cập nhật sai kỳ, đọc nhầm dữ liệu, gửi thông báo sai người hoặc dừng chạy khi chủ trigger mất quyền truy cập. Bài học thuộc chương **Apps Script nâng cao cho Sheets**, tập trung vào kiểm tra và vận hành trigger có kiểm soát.

Sau bài học, người học có thể:

1. Phân biệt múi giờ của Apps Script project, Google Sheets và tài khoản/người dùng.
2. Cấu hình lịch bằng tên múi giờ IANA rõ ràng, ví dụ `Asia/Ho_Chi_Minh`.
3. Hiểu thời điểm chạy của trigger theo giờ không phải cam kết chạy chính xác từng phút.
4. Xác định tài khoản thực thi và lý do trigger do người khác tạo không chạy dưới quyền của mình.
5. Kiểm tra, tạo và loại bỏ trigger trùng trong phạm vi tài khoản hiện tại.
6. Dùng execution log, trigger list và nhật ký spreadsheet để xác minh giờ chạy, múi giờ và quyền.
7. Thiết kế lịch tự động có chủ sở hữu rõ, khả năng phục hồi và tránh xử lý lặp dữ liệu.

## 2. Ba khái niệm cần phân biệt: script, spreadsheet và tài khoản

Một dự án Apps Script gắn với Google Sheets vẫn có **múi giờ dự án riêng**. Spreadsheet cũng có múi giờ riêng để hiển thị ngày/giờ. Tài khoản người dùng có thiết lập vùng/ngôn ngữ và có thể đang mở bảng tính từ thiết bị ở một múi giờ khác. Những giá trị này không tự động đồng nhất.

| Thành phần | Kiểm tra bằng | Dùng cho |
| --- | --- | --- |
| **Múi giờ Apps Script project** | `Session.getScriptTimeZone()`; Project Settings | Mặc định của các thao tác định dạng thời gian theo dự án và cơ sở khi tạo lịch nếu không chỉ định múi giờ khác |
| **Múi giờ lịch trigger** | `ClockTriggerBuilder.inTimezone("Asia/Ho_Chi_Minh")` | Xác định giờ địa phương mà trigger theo thời gian sử dụng |
| **Múi giờ Google Sheets** | `spreadsheet.getSpreadsheetTimeZone()` | Diễn giải/hiển thị giá trị ngày giờ trong spreadsheet |
| **Tài khoản thực thi** | `Session.getEffectiveUser()` | Xác định tài khoản mà Apps Script đang dùng quyền để chạy |
| **Người dùng đang hoạt động** | `Session.getActiveUser()` | Nhận diện người dùng đang tương tác khi ngữ cảnh bảo mật cho phép; email có thể không được cung cấp |
| **Múi giờ thiết bị/người xem** | Cài đặt hệ điều hành/trình duyệt | Cách người xem nhìn thời gian ở thiết bị; không nên dùng làm cấu hình lịch của hệ thống |

**Quy tắc:** khi cần lịch theo giờ Việt Nam, chỉ định rõ `Asia/Ho_Chi_Minh` trong trigger. Không suy ra múi giờ lịch từ ngôn ngữ giao diện, vị trí người tạo script hay múi giờ spreadsheet.

### 2.1. Lấy thông tin múi giờ bằng Apps Script

Mở trình soạn thảo Apps Script và chạy hàm kiểm tra sau:

```javascript
function inspectTimeZones() {
  const activeSpreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  const spreadsheetId = PropertiesService.getScriptProperties()
    .getProperty('SPREADSHEET_ID');
  const ss = activeSpreadsheet || (spreadsheetId
    ? SpreadsheetApp.openById(spreadsheetId)
    : null);
  const scriptTimeZone = Session.getScriptTimeZone();
  const sheetTimeZone = ss
    ? ss.getSpreadsheetTimeZone()
    : '(không có spreadsheet đang hoạt động)';

  const now = new Date();
  const effectiveEmail = Session.getEffectiveUser().getEmail();
  const activeEmail = Session.getActiveUser().getEmail();

  const result = {
    instantUtc: now.toISOString(),
    scriptTimeZone: scriptTimeZone,
    spreadsheetTimeZone: sheetTimeZone,
    effectiveUser: effectiveEmail || '(email không được cung cấp)',
    activeUser: activeEmail || '(email không được cung cấp)',
    nowInScriptZone: Utilities.formatDate(
      now, scriptTimeZone, 'yyyy-MM-dd HH:mm:ss'
    )
  };

  console.log(JSON.stringify(result, null, 2));
  return result;
}
```

`Session.getScriptTimeZone()` trả về múi giờ của dự án. `getSpreadsheetTimeZone()` trả về múi giờ của bảng tính đang mở; nếu script chạy độc lập hoặc không có spreadsheet đang hoạt động, hãy mở rõ spreadsheet bằng ID để đọc múi giờ. `Date.toISOString()` biểu diễn một thời điểm theo UTC, còn `Utilities.formatDate()` định dạng cùng thời điểm theo múi giờ được truyền vào.

Không nên kết luận hai thời điểm khác nhau chỉ vì chuỗi hiển thị khác nhau. Ví dụ, cùng một `Date` có thể được định dạng thành giờ Việt Nam và giờ Los Angeles khác nhau; đó là **cùng một thời điểm**, biểu diễn theo hai múi giờ.

### 2.2. Cấu hình múi giờ dự án

Trong Apps Script editor:

1. Mở **Project Settings** (biểu tượng bánh răng).
2. Tìm mục **Time zone**.
3. Chọn múi giờ phù hợp với quy ước của dự án, ví dụ `Asia/Ho_Chi_Minh`.
4. Lưu và chạy lại hàm kiểm tra để xác nhận `Session.getScriptTimeZone()`.

Trong Google Sheets, mở **File → Settings → Time zone** để xem hoặc điều chỉnh múi giờ của spreadsheet. Chỉ đổi cài đặt spreadsheet khi chủ sở hữu dữ liệu xác nhận cách diễn giải ngày/giờ của workbook; thay đổi múi giờ có thể ảnh hưởng cách các giá trị ngày giờ được hiển thị.

**Không cần ép hai múi giờ luôn giống nhau.** Có thể dự án xử lý dữ liệu theo UTC nhưng bảng báo cáo hiển thị theo giờ Việt Nam. Điều quan trọng là lịch, phép chuyển đổi và nhãn báo cáo phải nêu rõ múi giờ đang dùng.

## 3. Cách time-driven trigger xác định thời điểm chạy

Apps Script hỗ trợ tạo trigger theo thời gian bằng `ScriptApp.newTrigger(...).timeBased()`. Một số kiểu lịch thường gặp:

| Phương thức | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| `everyMinutes(n)` | Lặp theo số phút được hỗ trợ | Kiểm tra trạng thái định kỳ |
| `everyHours(n)` | Lặp theo số giờ | Đồng bộ trong ngày |
| `everyDays(n)` | Lặp theo số ngày | Tổng hợp hằng ngày |
| `everyWeeks(n)` | Lặp theo số tuần | Báo cáo tuần |
| `onWeekDay(day)` | Chọn ngày trong tuần cho lịch tuần | Báo cáo sáng thứ Hai |
| `atHour(hour)` | Chọn giờ trong ngày theo giờ địa phương của trigger | Chạy vào khung 09 giờ |
| `nearMinute(minute)` | Chọn phút gần thời điểm mong muốn; có độ dao động khoảng ±15 phút | Chạy gần phút 15 |
| `atDate(year, month, day)` | Lịch theo một ngày cụ thể | Chạy một lần theo ngày đã định |
| `inTimezone(timeZone)` | Chỉ định múi giờ dùng cho lịch | Chốt lịch theo `Asia/Ho_Chi_Minh` |

### 3.1. Trigger không phải đồng hồ báo thức chính xác từng phút

Lịch time-driven là **lịch gần đúng trong khoảng thời gian được Google quản lý**, không phải cam kết chạy đúng từng giây hoặc đúng chính xác phút đã chọn. Với `nearMinute(15)`, thời điểm có thể dao động quanh phút 15, khoảng ±15 phút. Lịch lặp theo giờ cũng có thể được hệ thống phân bổ thời điểm chạy trong khung giờ đó.

Ví dụ, cấu hình `atHour(9).nearMinute(15)` nghĩa là chạy **gần 09:15** theo múi giờ lịch đã chọn. Không nên thiết kế quy trình đòi hỏi trigger phải bắt đầu chính xác lúc 09:15:00. Nếu nghiệp vụ cần thời điểm chốt cứng, phải có cơ chế xác nhận trạng thái dữ liệu, xử lý trễ và thông báo khi chưa hoàn tất.

`after(milliseconds)` là yêu cầu chạy sau một khoảng thời gian tối thiểu, không phải cách đặt lịch cố định theo giờ trên đồng hồ. Không dùng `after(24 * 60 * 60 * 1000)` thay cho lịch hằng ngày nếu yêu cầu là 09:00 giờ địa phương mỗi ngày.

### 3.2. Ngày giờ theo múi giờ có DST

Một số khu vực đổi giờ mùa hè (*Daylight Saving Time – DST*). Nếu dùng múi giờ có DST, chênh lệch so với UTC có thể thay đổi theo ngày. Không nên mã hóa cố định `UTC-7` hoặc `UTC-8` thay cho tên múi giờ IANA như `America/Los_Angeles`.

Việt Nam hiện dùng `Asia/Ho_Chi_Minh` và không áp dụng DST. Nếu báo cáo phục vụ nhiều quốc gia, hãy xác định múi giờ theo **quy ước nghiệp vụ của báo cáo**, không theo nơi nhân viên đang đăng nhập. Các khoảng giờ chuyển DST có thể có thời điểm địa phương bị bỏ qua hoặc lặp lại; cần kiểm thử lịch quanh ngày chuyển đổi nếu dùng múi giờ có DST.

## 4. Tình huống xuyên suốt: báo cáo BI chạy gần 09:15 giờ Việt Nam

Một spreadsheet có tên `BI_Daily_Report` chứa dữ liệu bán hàng và sheet `TriggerLog`. Nhóm muốn Apps Script ghi một dòng nhật ký mỗi sáng để kiểm tra:

- Trigger có chạy theo giờ Việt Nam không?
- Script project và spreadsheet có đang dùng cùng múi giờ không?
- Trigger chạy dưới tài khoản nào?
- Có nhiều trigger cùng gọi một handler hay không?

Thông tin cấu hình giả định:

| Thành phần | Giá trị |
| --- | --- |
| Múi giờ nghiệp vụ | `Asia/Ho_Chi_Minh` |
| Giờ dự kiến | Gần 09:15 mỗi ngày |
| Múi giờ project | Có thể đang là `America/Los_Angeles` trước khi kiểm tra |
| Múi giờ spreadsheet | Có thể đang là `Asia/Ho_Chi_Minh` |
| Tài khoản chủ trigger | Một tài khoản Workspace được tổ chức chỉ định |
| Handler | `recordDailyRun` |

Giả sử project timezone và spreadsheet timezone khác nhau. Nếu trigger không chỉ định `inTimezone`, lịch có thể dựa vào múi giờ dự án, khiến thời điểm chạy không trùng với kỳ vọng giờ Việt Nam. Cách giải quyết là **đặt múi giờ lịch rõ ràng trong trigger**, đồng thời ghi lại cả ba thông tin để kiểm tra.

## 5. Chuẩn bị cấu hình an toàn cho Apps Script

### 5.1. Lưu ID spreadsheet trong Script Properties

Với trigger chạy nền, không nên phụ thuộc vào spreadsheet đang được người dùng mở trên màn hình. Dùng `SpreadsheetApp.openById()` để mở đúng file theo ID đã cấu hình.

Trong Apps Script, tạo Script Property tên `SPREADSHEET_ID` chứa ID của spreadsheet được phép cập nhật. Có thể thiết lập một lần bằng hàm sau:

```javascript
function saveSpreadsheetId() {
  const spreadsheetId = 'PASTE_SPREADSHEET_ID_HERE';

  if (spreadsheetId === 'PASTE_SPREADSHEET_ID_HERE') {
    throw new Error('Hãy thay placeholder bằng ID spreadsheet đã được duyệt.');
  }

  PropertiesService.getScriptProperties()
    .setProperty('SPREADSHEET_ID', spreadsheetId);
}
```

Chạy `saveSpreadsheetId()` thủ công một lần bằng tài khoản được chọn làm chủ trigger và cấp quyền khi Google yêu cầu. Thay placeholder bằng ID thật của spreadsheet đích. Script Properties dùng để lưu cấu hình dùng chung của dự án; **không lưu mật khẩu, refresh token hoặc khóa bí mật nhạy cảm** trong đó.

### 5.2. Khai báo múi giờ lịch ở một nơi

Đặt cấu hình thống nhất ở đầu file:

```javascript
const CONFIG = Object.freeze({
  timeZone: 'Asia/Ho_Chi_Minh',
  handler: 'recordDailyRun',
  hour: 9,
  nearMinute: 15,
  logSheetName: 'TriggerLog'
});

function openReportSpreadsheet_() {
  const id = PropertiesService.getScriptProperties()
    .getProperty('SPREADSHEET_ID');

  if (!id) {
    throw new Error('Thiếu Script Property SPREADSHEET_ID.');
  }

  return SpreadsheetApp.openById(id);
}
```

Tên múi giờ nên dùng chuẩn IANA. Không dùng chuỗi tự đặt như `Vietnam time`, `GMT+7` hoặc giờ lấy từ máy tính của nhân viên làm cấu hình lâu dài.

## 6. Tạo trigger và ghi nhật ký lần chạy

### 6.1. Tạo một trigger hằng ngày cho tài khoản hiện tại

Hàm cài đặt sau xóa các trigger kiểu CLOCK **của tài khoản hiện tại trong dự án này** có cùng handler, rồi tạo một trigger mới:

```javascript
function installDailyAuditTrigger() {
  const handler = CONFIG.handler;

  const ownedTriggers = ScriptApp.getProjectTriggers();
  ownedTriggers
    .filter(trigger =>
      trigger.getHandlerFunction() === handler &&
      trigger.getEventType() === ScriptApp.EventType.CLOCK
    )
    .forEach(trigger => ScriptApp.deleteTrigger(trigger));

  const trigger = ScriptApp.newTrigger(handler)
    .timeBased()
    .everyDays(1)
    .atHour(CONFIG.hour)
    .nearMinute(CONFIG.nearMinute)
    .inTimezone(CONFIG.timeZone)
    .create();

  const ownerEmail = Session.getEffectiveUser().getEmail();
  console.log(JSON.stringify({
    action: 'TRIGGER_CREATED',
    handler: trigger.getHandlerFunction(),
    triggerId: trigger.getUniqueId(),
    timeZone: CONFIG.timeZone,
    hour: CONFIG.hour,
    nearMinute: CONFIG.nearMinute,
    effectiveUser: ownerEmail || '(email không được cung cấp)'
  }));
}
```

Đây là thao tác **có thay đổi trigger**. Chỉ tài khoản được chỉ định làm chủ lịch mới chạy hàm cài đặt. Khi chạy, Google có thể yêu cầu cấp quyền cho Apps Script. Sau khi cấp quyền, trigger được tạo dưới tài khoản đó.

Hàm trên có tính lặp an toàn **trong phạm vi trigger mà tài khoản hiện tại nhìn thấy**: chạy lại sẽ thay các trigger CLOCK cùng handler do chính tài khoản này sở hữu. Nó không thể xóa trigger do tài khoản đồng nghiệp khác tạo.

Trong ví dụ, `recordDailyRun` được dành riêng cho một lịch. Vì hàm cài đặt xóa mọi trigger CLOCK cùng handler trong tài khoản hiện tại, không dùng chung handler đó cho nhiều lịch nghiệp vụ khác nhau; hãy tách handler nếu cần lịch độc lập.

### 6.2. Handler ghi nhật ký thực thi

Tạo hàm được trigger gọi:

```javascript
function recordDailyRun(e) {
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);

  try {
    const ss = openReportSpreadsheet_();
    let logSheet = ss.getSheetByName(CONFIG.logSheetName);

    if (!logSheet) {
      logSheet = ss.insertSheet(CONFIG.logSheetName);
    }

    if (logSheet.getLastRow() === 0) {
      logSheet.appendRow([
        'RunInstant',
        'RunTimeBusinessZone',
        'RunTimeScriptZone',
        'SpreadsheetTimeZone',
        'EffectiveUser',
        'ActiveUser',
        'TriggerUid',
        'RunMode'
      ]);
    }

    const now = new Date();
    const scriptZone = Session.getScriptTimeZone();
    const effectiveEmail = Session.getEffectiveUser().getEmail();
    const activeEmail = Session.getActiveUser().getEmail();
    const triggerUid = e && e.triggerUid ? e.triggerUid : '';

    logSheet.appendRow([
      now,
      Utilities.formatDate(now, CONFIG.timeZone, 'yyyy-MM-dd HH:mm:ss'),
      Utilities.formatDate(now, scriptZone, 'yyyy-MM-dd HH:mm:ss'),
      ss.getSpreadsheetTimeZone(),
      effectiveEmail || '(email không được cung cấp)',
      activeEmail || '(email không được cung cấp)',
      triggerUid || '(chạy thủ công hoặc không có UID)',
      triggerUid ? 'TIME_TRIGGER' : 'MANUAL'
    ]);
  } finally {
    lock.releaseLock();
  }
}
```

`LockService.getScriptLock()` giúp tránh hai lần chạy của cùng dự án cùng ghi nhật ký vào một thời điểm. `RunInstant` lưu một giá trị `Date`; các cột thời gian đã định dạng lưu chuỗi có múi giờ rõ ràng để dễ đối chiếu. `TriggerUid` giúp phân biệt lần gọi từ trigger với lần chạy thủ công trong ví dụ này.

`Session.getEffectiveUser().getEmail()` là thông tin cần kiểm tra để biết tài khoản có quyền thực thi. Email có thể không được cung cấp trong một số ngữ cảnh bảo mật; khi đó cần kiểm tra danh sách trigger và tài khoản đăng nhập đã cài đặt trigger. `Session.getActiveUser().getEmail()` cũng có thể rỗng với trigger chạy nền; không dùng giá trị rỗng này để kết luận trigger không có chủ.

Nhật ký có thể chứa email tài khoản nội bộ. Chỉ cấp quyền đọc sheet `TriggerLog` cho người cần vận hành và kiểm toán.

### 6.3. Từng bước cài đặt và kiểm thử

1. Mở Apps Script từ spreadsheet hoặc dự án đã được cấp quyền.
2. Kiểm tra **Project Settings → Time zone**; ghi lại giá trị hiện tại.
3. Thiết lập `SPREADSHEET_ID` bằng `saveSpreadsheetId()`.
4. Chạy `inspectTimeZones()` và đối chiếu với File → Settings của spreadsheet.
5. Đăng nhập đúng tài khoản được chỉ định làm chủ trigger.
6. Chạy `installDailyAuditTrigger()` một lần; cấp quyền khi được hỏi.
7. Mở mục **Triggers** ở thanh bên Apps Script để kiểm tra handler, loại event và lịch.
8. Chạy `recordDailyRun()` thủ công để kiểm tra quyền mở spreadsheet và ghi sheet `TriggerLog`.
9. Phân biệt dòng `MANUAL` với dòng `TIME_TRIGGER`; lần chạy thủ công **không chứng minh** lịch tự động đã được kích hoạt.
10. Sau thời điểm lịch dự kiến, kiểm tra **Executions** và `TriggerLog` để xác nhận lần chạy tự động, múi giờ và tài khoản.

Không cần chờ đúng 09:15:00. Hãy chờ hết cửa sổ thời gian hợp lý của trigger và kiểm tra execution log nếu chưa thấy kết quả.

## 7. Tài khoản thực thi: ai tạo trigger, người đó cấp quyền chạy

### 7.1. Installable trigger chạy dưới quyền người tạo

Một installable trigger chạy dưới **tài khoản đã tạo trigger**, kể cả khi một cộng tác viên khác đang mở hoặc chỉnh sửa spreadsheet. Ví dụ:

- An tạo trigger và cấp quyền đọc spreadsheet.
- Minh chỉnh sửa hàm `recordDailyRun` trong cùng dự án.
- Trigger của An vẫn chạy dưới quyền của **An**, không tự chuyển sang quyền của Minh.

Điều này quan trọng với `SpreadsheetApp.openById`, Gmail, Drive và các dịch vụ khác cần quyền. Một editor có thể sửa code nhưng không mặc nhiên trở thành tài khoản thực thi của trigger đã được An cài đặt.

### 7.2. Active user và effective user

| API | Ý nghĩa | Lưu ý với trigger nền |
| --- | --- | --- |
| `Session.getEffectiveUser()` | Người dùng mà script đang dùng quyền để thực thi | Với installable trigger, thường là người đã tạo trigger |
| `Session.getActiveUser()` | Người dùng đang hoạt động trong ngữ cảnh gọi | Có thể không xác định/không cung cấp email khi không có người dùng tương tác |
| `Session.getScriptTimeZone()` | Múi giờ của dự án script | Không cho biết ai sở hữu trigger |

Không dùng `getActiveUser()` để xác định chủ trigger trong mọi trường hợp. Để kiểm tra người tạo, kết hợp `getEffectiveUser()` trong lần chạy thực tế, danh sách trigger của tài khoản sở hữu và execution log.

### 7.3. Quyền truy cập có thể thay đổi sau khi cài đặt

Trigger có thể thất bại nếu:

- Chủ trigger bị xóa, khóa hoặc mất quyền truy cập spreadsheet.
- Spreadsheet được chuyển quyền sở hữu hoặc thay đổi quyền chia sẻ.
- Tài khoản thu hồi quyền OAuth hoặc quản trị Workspace thay đổi chính sách.
- Script được sửa để gọi dịch vụ mới nhưng chưa được cấp quyền tương ứng.
- Hạn mức dịch vụ hoặc thời gian thực thi bị vượt.

Nếu trigger dùng cho báo cáo vận hành lâu dài, tổ chức nên chọn **tài khoản Workspace được quản lý cho mục đích tự động hóa** theo chính sách nội bộ, bảo đảm tài khoản có quyền tối thiểu cần thiết, có người quản lý và quy trình bàn giao. Không dùng tài khoản cá nhân của nhân viên sắp rời tổ chức làm chủ sở hữu dài hạn nếu có lựa chọn quản trị phù hợp.

## 8. Trigger trùng và phạm vi quản lý theo người dùng

### 8.1. Vì sao có thể có hai trigger cùng handler?

Installable triggers gắn với tài khoản đã tạo chúng. `ScriptApp.getProjectTriggers()` trả về trigger của **người dùng hiện tại trong dự án hiện tại**; nó không phải danh sách tổng hợp trigger do mọi editor tạo.

Ví dụ An và Minh đều chạy `installDailyAuditTrigger()`:

- An tạo một trigger gọi `recordDailyRun`.
- Minh cũng tạo một trigger gọi `recordDailyRun`.
- Cả hai trigger có thể cùng chạy, tạo hai dòng log hoặc xử lý báo cáo hai lần.

Khi An chạy hàm dọn trigger của mình, trigger do Minh tạo vẫn còn. Minh phải kiểm tra và quản lý trigger thuộc tài khoản Minh. Vì vậy, cần chỉ định **một chủ lịch chính** và ghi rõ người thay thế được phép cài đặt khi bàn giao.

### 8.2. Liệt kê trigger mà tài khoản hiện tại quản lý

```javascript
function listMyClockTriggers() {
  const rows = ScriptApp.getProjectTriggers().map(trigger => ({
    handler: trigger.getHandlerFunction(),
    eventType: String(trigger.getEventType()),
    source: String(trigger.getTriggerSource()),
    triggerUid: trigger.getUniqueId()
  }));

  console.log(JSON.stringify(rows, null, 2));
  return rows;
}
```

Chạy hàm bằng từng tài khoản được nghi ngờ đã cài trigger. Kết quả chỉ phản ánh trigger mà tài khoản đó có thể liệt kê; không dùng một lần chạy từ tài khoản An để khẳng định không có trigger nào do Minh tạo.

### 8.3. Xóa đúng trigger, không xóa hàng loạt

Khi cần thay đổi lịch, chỉ xóa trigger đúng handler và đúng loại event trong phạm vi tài khoản hiện tại, sau đó tạo lại một trigger. Không dùng thao tác xóa rộng nếu dự án còn trigger cho các nghiệp vụ khác.

Nếu có trigger trùng do nhiều tài khoản:

1. Xác định tài khoản nào là chủ lịch được phê duyệt.
2. Mỗi tài khoản kiểm tra danh sách trigger của chính mình.
3. Tài khoản không còn được phép vận hành xóa trigger do mình tạo.
4. Chủ lịch tạo lại một trigger theo cấu hình đã duyệt.
5. Kiểm tra `TriggerLog` sau lịch tiếp theo để xác nhận chỉ có một lần xử lý dự kiến.

Không thể dùng code chạy dưới An để tự động xóa trigger do Minh sở hữu chỉ vì chúng nằm trong cùng dự án.

## 9. Định dạng thời gian và xác định đúng kỳ báo cáo

### 9.1. Một Date là một thời điểm, chuỗi định dạng là cách hiển thị

Trong JavaScript Apps Script, `new Date()` biểu diễn một thời điểm. Khi ghi giá trị `Date` vào Sheets, cách hiển thị có thể phụ thuộc múi giờ spreadsheet. Khi ghi chuỗi từ `Utilities.formatDate()`, chuỗi đã được định dạng theo múi giờ được chỉ định.

Ví dụ:

```javascript
function compareTimeZoneDisplays() {
  const now = new Date();

  const utc = now.toISOString();
  const vietnam = Utilities.formatDate(
    now, 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd HH:mm:ss'
  );
  const scriptZone = Utilities.formatDate(
    now, Session.getScriptTimeZone(), 'yyyy-MM-dd HH:mm:ss'
  );

  console.log(JSON.stringify({ utc, vietnam, scriptZone }, null, 2));
}
```

Không cộng thủ công bảy giờ vào `Date` chỉ để hiển thị giờ Việt Nam. Việc cộng giờ sẽ thay đổi thời điểm thực. Hãy giữ `Date` làm thời điểm và dùng `Utilities.formatDate(date, timeZone, format)` khi cần chuỗi hiển thị theo múi giờ nghiệp vụ.

### 9.2. Tạo khóa ngày theo múi giờ nghiệp vụ

Nếu báo cáo có một dòng mỗi ngày, hãy tạo khóa ngày theo timezone được phê duyệt:

```javascript
function getBusinessDateKey_(date) {
  return Utilities.formatDate(
    date,
    CONFIG.timeZone,
    'yyyy-MM-dd'
  );
}
```

Không dùng `date.getDate()` hoặc `date.toDateString()` như khóa ngày nghiệp vụ nếu chưa xác định múi giờ. Cùng một thời điểm UTC có thể đang là ngày hôm trước ở một khu vực và ngày hôm sau ở khu vực khác.

### 9.3. Tránh xử lý sai ranh giới ngày

Nếu trigger chạy gần nửa đêm, hoặc dữ liệu nguồn được ghi theo UTC, cần xác định rõ:

- Ngày nghiệp vụ được tính theo timezone nào?
- Khoảng ngày là [00:00, 00:00 ngày kế tiếp) theo giờ địa phương hay theo UTC?
- Timestamp nguồn có offset/múi giờ rõ ràng không?
- Bản ghi tới trễ được đưa vào kỳ cũ hay kỳ hiện tại?

Với báo cáo ngày Việt Nam, tạo `businessDateKey` bằng `Asia/Ho_Chi_Minh` rồi dùng khóa đó trong logic chọn kỳ. Không lấy ngày của máy tính người chạy script làm mốc báo cáo.

## 10. Vận hành tin cậy: chống chạy lặp, xử lý lỗi và bàn giao

### 10.1. Trigger có thể chạy lại hoặc có nhiều nguồn kích hoạt

Ngay cả khi chỉ có một trigger, handler có thể được chạy thủ công để kiểm thử, hoặc một trigger trùng do tài khoản khác tạo có thể gọi cùng hàm. Nếu handler cứ `appendRow()` một báo cáo mỗi lần chạy, dữ liệu có thể bị nhân đôi.

Với tác vụ BI theo ngày, hãy thiết kế **idempotency**: cùng một khóa kỳ và loại báo cáo được xử lý nhiều lần vẫn cho ra một kết quả cuối không bị nhân bản. Ví dụ:

- Tạo khóa `reportType + businessDateKey`.
- Ghi kết quả vào vùng/kỳ tương ứng bằng thao tác cập nhật/ghi đè có kiểm soát thay vì append không điều kiện.
- Ghi trạng thái `STARTED`, `SUCCEEDED` hoặc `FAILED` cùng thời điểm và mã lần chạy.
- Chỉ đánh dấu thành công sau khi toàn bộ bước xử lý và đối soát hoàn tất.

Không chỉ ghi `LAST_RUN_AT` rồi bỏ qua mọi lần chạy cùng ngày nếu quy trình cần cho phép chạy lại sau lỗi. Cần phân biệt **đã bắt đầu**, **đã hoàn tất** và **được phép retry**.

### 10.2. Khóa khi có nhiều lần chạy

`LockService` giúp ngăn các execution của cùng script chạy đồng thời ở đoạn cập nhật chung. Ví dụ ở phần 6 đã dùng `getScriptLock()` quanh thao tác ghi nhật ký.

Với báo cáo lớn, giữ lock càng ngắn càng tốt:

1. Lấy lock trước khi kiểm tra/cập nhật trạng thái kỳ.
2. Xác định kỳ và trạng thái idempotency.
3. Thực hiện cập nhật nguyên tử ở mức logic phù hợp.
4. Ghi kết quả và trạng thái cuối.
5. Giải phóng lock trong `finally`.

Lock không thay thế thiết kế idempotent và không bảo đảm mọi dịch vụ ngoài spreadsheet cùng nằm trong một giao dịch. Nếu một bước gửi email đã thành công nhưng bước ghi trạng thái thất bại, lần chạy lại vẫn có thể gửi email lần hai; cần có khóa chống gửi trùng riêng.

### 10.3. Kiểm tra Executions và lỗi quyền

Trong Apps Script, mở **Executions** để xem lần chạy, trạng thái, thời lượng và thông báo lỗi. Kết hợp với:

- Trigger list để xác nhận loại trigger, handler và tài khoản đang xem.
- `TriggerLog` để so giờ UTC, giờ nghiệp vụ, giờ script và timezone spreadsheet.
- `Session.getEffectiveUser()` trong execution thực tế để kiểm tra danh tính thực thi khi được phép hiển thị.
- Quyền chia sẻ spreadsheet và quyền dịch vụ được trigger sử dụng.
- Quota/giới hạn thực thi và thông báo từ Google Workspace nếu có.

Một lần chạy thủ công thành công chỉ chứng minh tài khoản đang bấm Run có quyền thực hiện. Nó **không chứng minh** trigger do tài khoản khác tạo cũng có quyền. Muốn kiểm tra trigger thật, phải xem execution do trigger tạo và danh tính thực thi tương ứng.

### 10.4. Bàn giao chủ trigger

Khi nhân viên phụ trách tự động hóa đổi vai trò hoặc rời tổ chức:

1. Ghi lại handler, lịch, timezone, spreadsheet ID và các dịch vụ được sử dụng.
2. Chỉ định tài khoản chủ lịch tiếp theo theo chính sách tổ chức.
3. Tài khoản mới mở script, kiểm tra quyền và chạy quy trình cài đặt trigger của mình.
4. Chạy thử, kiểm tra log và xác nhận dữ liệu báo cáo.
5. Sau khi lịch mới ổn định, chủ cũ xóa trigger do mình tạo.
6. Ghi lại ngày bàn giao và người phê duyệt.

Không xóa quyền của chủ cũ trước khi xác nhận trigger mới hoạt động nếu báo cáo đang phụ thuộc lịch tự động đó.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Trigger chạy lệch giờ mong muốn | Dùng timezone project khác timezone nghiệp vụ hoặc chưa gọi `inTimezone()` | Kiểm tra Project Settings và cấu hình timezone của trigger |
| Giờ trong log khác giờ hiển thị ở sheet | Script và spreadsheet timezone khác nhau | Ghi cả UTC, business timezone, script timezone và spreadsheet timezone |
| Chạy thủ công được nhưng trigger báo thiếu quyền | Trigger do tài khoản khác tạo hoặc chủ trigger mất quyền | Kiểm tra effective user, trigger owner, quyền file và OAuth |
| Một báo cáo được ghi hai lần | Nhiều tài khoản tạo trigger hoặc handler không idempotent | Kiểm tra trigger theo từng owner, khóa kỳ và log lần chạy |
| Không thấy trigger trong `getProjectTriggers()` | Trigger thuộc tài khoản khác hoặc dự án khác | Đăng nhập tài khoản đã tạo trigger và kiểm tra đúng project |
| Email active user trống | Ngữ cảnh bảo mật không cung cấp email | Dùng effective user, trigger owner và execution log; không coi email trống là lỗi |
| Trigger không chạy đúng phút đã chọn | Time-driven trigger có cửa sổ thời gian và độ ngẫu nhiên | Dùng `nearMinute` như mốc gần đúng; thiết kế xử lý trễ và kiểm tra hoàn tất |
| Báo cáo ghi sai ngày ở gần nửa đêm | Dùng timezone thiết bị hoặc timezone project sai | Tạo khóa ngày bằng `Utilities.formatDate` với timezone nghiệp vụ |
| Lịch đổi sau mùa DST | Dùng timezone/offset không phù hợp hoặc chưa tính DST | Dùng tên IANA và kiểm thử quanh ngày chuyển DST |
| Trigger cũ còn sau khi cài đặt lại | Chỉ xóa trigger thuộc tài khoản hiện tại | Từng chủ trigger phải dọn trigger của mình |
| Lỗi khi mở spreadsheet theo ID | Script Property thiếu/sai hoặc chủ trigger không có quyền | Kiểm tra `SPREADSHEET_ID`, chia sẻ file và execution identity |

## 12. Checklist nghiệm thu lịch tự động cho báo cáo BI

Trước khi bật trigger:

1. Đã xác định **múi giờ nghiệp vụ** và tên IANA chính xác.
2. Đã kiểm tra `Session.getScriptTimeZone()` và `getSpreadsheetTimeZone()`.
3. Trigger có gọi `.inTimezone(CONFIG.timeZone)` nếu lịch cần theo timezone riêng.
4. Đã xác định tài khoản Workspace làm chủ trigger và xác nhận quyền truy cập nguồn/đích.
5. Đã kiểm tra `SPREADSHEET_ID` và các cấu hình cần thiết.
6. Có một người chịu trách nhiệm cài đặt; không để nhiều editor tự tạo lịch giống nhau.
7. Handler có khóa kỳ, log và cách chạy lại an toàn.

Sau khi bật:

1. Trigger xuất hiện trong danh sách của tài khoản chủ lịch.
2. Chạy thử thủ công để kiểm tra quyền và cấu trúc đầu ra; phân biệt với lần chạy tự động.
3. Execution log ghi nhận thời điểm, timezone và danh tính thực thi khi được cung cấp.
4. Trigger thực tế chạy trong cửa sổ thời gian mong đợi, không yêu cầu đúng từng giây.
5. Dữ liệu được đối soát trước khi công bố; lần chạy lặp không tạo bản ghi trùng.
6. Có hướng dẫn bàn giao và cách dừng trigger khi cần.

## 13. Bài thực hành độc lập: trigger báo cáo theo giờ Việt Nam

**Tình huống:** một nhóm BI có spreadsheet `Ops_Daily_Summary` với sheet `TriggerLog`. Apps Script project hiện đặt timezone `America/Los_Angeles`, còn spreadsheet đặt timezone `Asia/Ho_Chi_Minh`. Nhóm muốn ghi log mỗi ngày **gần 08:30 giờ Việt Nam**. An và Bình đều là Editor; An hiện là người đã tạo một trigger `recordDailyRun`, còn Bình muốn tiếp quản lịch. Tài khoản An có quyền Editor trên spreadsheet; Bình cũng có quyền Editor.

**Yêu cầu:**

1. Viết hàm kiểm tra và ghi lại script timezone, spreadsheet timezone, thời điểm UTC, thời điểm Việt Nam, effective user và active user.
2. Đề xuất cấu hình `ClockTriggerBuilder` để chạy hằng ngày gần 08:30 theo `Asia/Ho_Chi_Minh`. Giải thích vì sao không hứa chạy chính xác 08:30:00.
3. Mô tả các bước Bình cài trigger mới dưới tài khoản của mình, cấp quyền và xác nhận trigger chạy thành công.
4. Giải thích vì sao Bình chạy `getProjectTriggers()` có thể không thấy trigger do An tạo, và vì sao An cần xóa trigger do mình sở hữu sau khi lịch mới đã được xác nhận.
5. Nếu báo cáo bị ghi hai lần trong một ngày, nêu cách phân biệt trigger trùng với việc handler không idempotent; đề xuất khóa kỳ và cách ghi log.
6. Nêu các điều kiện phải kiểm tra trước khi thu hồi quyền An.

### 13.1. Phần tự đối chiếu

- Cấu hình lịch phù hợp:

  ```javascript
  ScriptApp.newTrigger('recordDailyRun')
    .timeBased()
    .everyDays(1)
    .atHour(8)
    .nearMinute(30)
    .inTimezone('Asia/Ho_Chi_Minh')
    .create();
  ```

- `Asia/Ho_Chi_Minh` là timezone của lịch; `America/Los_Angeles` vẫn là timezone project cho đến khi được thay đổi trong Project Settings. Spreadsheet timezone cũng vẫn là `Asia/Ho_Chi_Minh`. Ba cấu hình cần được ghi rõ khi kiểm tra.
- `nearMinute(30)` cho thời điểm gần phút 30, có độ dao động khoảng ±15 phút; không phải SLA chính xác 08:30:00. Trigger theo thời gian có thể được hệ thống phân bổ thời điểm trong cửa sổ chạy.
- Trigger của An chạy dưới quyền An. Bình tạo trigger mới thì trigger mới chạy dưới quyền Bình. Hai người đều Editor không làm trigger của An tự chuyển chủ sở hữu sang Bình.
- `getProjectTriggers()` của Bình không phải danh sách tổng hợp trigger do An tạo. An cần đăng nhập tài khoản mình để kiểm tra/xóa trigger cũ sau khi Bình xác nhận trigger mới hoạt động.
- Nếu có hai dòng log cùng ngày, kiểm tra `TriggerUid`, execution history và trigger list theo từng owner. Nếu chỉ có một trigger nhưng handler được chạy thủ công hoặc retry, cần dùng khóa idempotency theo `reportType + businessDateKey` và cập nhật kết quả theo kỳ thay vì append không điều kiện.
- Chỉ thu hồi quyền An sau khi trigger của Bình đã chạy tự động thành công, mở được spreadsheet, ghi đúng timezone, có log, dữ liệu đối soát và lịch bàn giao được phê duyệt.

**Ghi nhớ:** Một trigger BI đáng tin cậy cần biết **chạy theo múi giờ nào** và **dùng quyền của tài khoản nào**. Chỉ định timezone IANA trong lịch, kiểm tra script/spreadsheet timezone, xác nhận effective user, quản lý trigger theo đúng chủ sở hữu và thiết kế handler idempotent. Việc thấy trigger tồn tại hoặc chạy thủ công thành công chưa đủ để chứng minh lịch tự động sẽ chạy đúng giờ, đúng quyền và đúng kỳ báo cáo.
