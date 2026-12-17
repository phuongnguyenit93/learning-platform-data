# Theo dõi hạn mức và thời gian chạy trong Apps Script Executions

Một quy trình BI dùng Google Sheets và Apps Script có thể chạy tốt trong giai đoạn thử nghiệm, rồi bắt đầu chậm, thất bại ngẫu nhiên hoặc dừng giữa chừng khi số dòng và số lần kích hoạt tăng lên. Nếu chỉ nhìn kết quả cuối cùng trong bảng tính, người vận hành khó biết nguyên nhân nằm ở **thời gian chạy của một lần thực thi, hạn mức theo ngày, số lần gọi dịch vụ, trigger chạy trùng hay một lỗi dữ liệu**.

Google Apps Script cung cấp trang **Executions** để xem lịch sử chạy, trạng thái, thời lượng và lỗi. Người phát triển có thể bổ sung log có cấu trúc và đo thời gian từng công đoạn để xác định điểm nghẽn. Việc theo dõi cần kết hợp cả hai: **thông tin thực thi của nền tảng** và **số đo nghiệp vụ do mã ghi lại**.

Bài học thuộc chương **Apps Script nâng cao cho Sheets** của mô-đun **BUSINESS_INTELLIGENCE**. Mục tiêu là giúp người làm báo cáo theo dõi mức sử dụng tài nguyên, nhận diện rủi ro chạm quota, cải thiện thời gian chạy và vận hành trigger ổn định.

Sau bài học, người học có thể:

1. Tìm và đọc lịch sử chạy trong **Apps Script Executions**.
2. Phân biệt thời gian của một execution, tổng thời gian trigger, quota dịch vụ và giới hạn đồng thời.
3. Xác định quota nào đang được áp dụng cho tài khoản, dịch vụ và dự án.
4. Ghi log có cấu trúc, đo tổng thời gian và thời gian từng phase.
5. Phân tích lỗi timeout, quota exceeded, service unavailable và execution trùng.
6. Tối ưu đọc/ghi theo lô, chia batch và quản lý checkpoint.
7. Lập checklist theo dõi, kiểm thử và phát hành script phục vụ báo cáo BI.

## 1. Execution là gì và vì sao cần theo dõi?

Một **execution** là một lần Apps Script thực thi hàm hoặc xử lý được khởi chạy từ một nguồn cụ thể. Ví dụ:

- Người dùng bấm Run trong trình soạn thảo.
- Một **time-driven trigger** kích hoạt hàm theo lịch.
- Một người chỉnh sửa bảng tính làm chạy trigger phù hợp.
- Một web app hoặc ứng dụng gọi Apps Script theo cách triển khai tương ứng.
- Một lời gọi từ Apps Script API hoặc một dịch vụ tích hợp khởi chạy script.

Mỗi lần chạy có **thời điểm bắt đầu, trạng thái, thời lượng, loại nguồn kích hoạt và thông tin lỗi**. Một hàm chạy thành công hôm nay không chứng minh mọi lần chạy trong tuần đều thành công; cần xem lịch sử và xu hướng.

### 1.1. Bốn câu hỏi vận hành

| Câu hỏi | Bằng chứng cần xem |
|---|---|
| Script có chạy không? | Execution record, trigger và trạng thái |
| Chạy mất bao lâu? | Duration, log tổng thời gian và thời gian từng phase |
| Vì sao thất bại? | Error message, stack trace, log và dữ liệu đầu vào |
| Có nguy cơ chạm quota không? | Quota đang áp dụng, số lần gọi, tổng runtime và xu hướng sử dụng |

Trong báo cáo BI, bốn câu hỏi này ảnh hưởng trực tiếp đến **độ mới của dữ liệu**. Một dashboard chỉ được coi là cập nhật khi job nhập và xử lý dữ liệu đã hoàn tất, đối soát đạt và trạng thái được ghi nhận.

### 1.2. Phân biệt execution với trigger

- **Trigger** là cấu hình yêu cầu Apps Script chạy một hàm khi có sự kiện hoặc đến lịch.
- **Execution** là một lần chạy thực tế của hàm.
- Một trigger có thể tạo nhiều executions theo lịch.
- Một hàm có thể được gọi bởi nhiều trigger hoặc bởi người dùng.
- Một trigger chạy trùng có thể tạo nhiều executions cùng lúc nếu lần trước chưa kết thúc.

Vì vậy, đếm số trigger không tương đương đếm số lần chạy; một lần chạy thất bại cũng vẫn là một execution cần điều tra.

## 2. Mở Apps Script Executions và đọc lịch sử

Có thể xem lịch sử từ giao diện Apps Script:

1. Mở dự án Apps Script gắn với bảng tính hoặc dự án độc lập.
2. Trong thanh điều hướng bên trái, chọn **Executions**.
3. Xem danh sách các lần chạy gần đây.
4. Chọn một execution để xem chi tiết như hàm, loại nguồn kích hoạt, thời gian, trạng thái và thông báo lỗi khi có.
5. Đối chiếu thời điểm với lịch trigger, lần nhập dữ liệu và bản báo cáo được phát hành.

Giao diện có thể thay đổi theo phiên bản. Có thể truy cập trang quản lý Apps Script từ tài khoản Google đang dùng rồi mở đúng dự án.

### 2.1. Các trường thông tin cần đọc

| Trường | Ý nghĩa | Cách dùng trong kiểm toán BI |
|---|---|---|
| **Function** | Hàm được chạy | Xác định job nhập, làm sạch hay phát hành |
| **Deployment / Version** | Bản triển khai nếu execution thuộc loại có deployment | Biết lần chạy dùng phiên bản mã nào |
| **Type** | Nguồn khởi chạy như Editor, Trigger, Web app hoặc API | Phân biệt chạy tay với chạy tự động |
| **Start time** | Thời điểm bắt đầu | Đối chiếu lịch cập nhật nguồn |
| **Duration** | Thời lượng execution | Nhận diện xu hướng chậm hoặc gần giới hạn |
| **Status** | Thành công, thất bại, đang chạy hoặc trạng thái tương ứng | Xác định job đã hoàn tất chưa |
| **Error** | Thông báo lỗi khi thất bại | Tìm nhóm nguyên nhân |
| **Logs** | Thông tin do script ghi ra | Đọc phase, số dòng và mã run |

Không phải mọi execution đều có đủ mọi trường. Ví dụ, deployment/version có thể không có ý nghĩa với lần chạy trực tiếp từ Editor. Hãy đọc các trường thực tế mà giao diện hiển thị.

### 2.2. Phân biệt trạng thái

| Trạng thái thường gặp | Diễn giải | Hành động |
|---|---|---|
| **Completed** | Execution kết thúc thành công | Vẫn kiểm tra kết quả và tổng kiểm soát |
| **Failed** | Execution kết thúc do lỗi | Đọc error, stack trace và logs |
| **Running** | Đang thực thi | Theo dõi thời lượng và nguy cơ chạy trùng |
| **Timed out** hoặc lỗi vượt thời gian | Lần chạy vượt giới hạn thời gian áp dụng | Tìm phase chậm, giảm công việc hoặc chia batch |
| **Canceled** | Lần chạy bị hủy | Xác định người hoặc cơ chế hủy và trạng thái dữ liệu dở dang |

Tên trạng thái hiển thị có thể khác theo giao diện. Điều quan trọng là **Completed không tự chứng minh số liệu đúng**: script có thể hoàn thành nhưng đọc sai kỳ, bỏ dòng hoặc ghi kết quả sai.

### 2.3. Lọc và tìm một lần chạy bất thường

Khi nhiều job dùng chung dự án, không nên chỉ mở execution mới nhất. Hãy lọc theo hàm, trạng thái và khoảng thời gian nếu giao diện hỗ trợ; sau đó so sánh:

- Lần chạy thành công gần nhất.
- Lần chạy thất bại đầu tiên.
- Phiên bản mã được triển khai tại thời điểm đó.
- Loại trigger và tài khoản tạo trigger.
- Số dòng đầu vào/đầu ra trong logs.
- Thời lượng trung bình và thời lượng dài nhất gần đây.

Một lần thất bại có thể là sự cố tạm thời. Nhiều lần thất bại cùng một thông báo hoặc thời lượng tăng dần thường cho thấy vấn đề hệ thống.

## 3. Hiểu các nhóm quota và giới hạn

Apps Script có nhiều hạn mức. Không nên gộp tất cả thành một con số “quota script”.

### 3.1. Giới hạn thời gian của một execution

Mỗi lần chạy có giới hạn thời gian tối đa. Khi xử lý quá nhiều dữ liệu hoặc gọi dịch vụ quá lâu, execution có thể bị dừng trước khi hoàn thành.

Ví dụ:

- Job đọc 20.000 dòng, tính toán và ghi lại toàn bộ dữ liệu.
- Job gọi dịch vụ bên ngoài nhiều lần trong vòng lặp.
- Job chờ nhiều thao tác Sheets hoặc API liên tiếp.
- Job xử lý một tệp lớn và chạy thêm nhiều bước định dạng.

**Giới hạn thời gian một execution** khác với **tổng thời gian trigger được phép trong một khoảng quota**. Chia một công việc thành nhiều execution có thể giải quyết giới hạn một lần chạy, nhưng tổng runtime của các trigger vẫn có thể chạm hạn mức theo ngày.

### 3.2. Quota tổng hợp theo người dùng và dịch vụ

Một số dịch vụ có hạn mức theo người dùng trong một khoảng thời gian, ví dụ:

- Số người nhận email hoặc thao tác Mail.
- Số lần gọi URL Fetch.
- Số thao tác hoặc tài nguyên của dịch vụ Google.
- Tổng thời gian chạy của trigger.
- Số lượng trigger được tạo.
- Số lần gọi dịch vụ nâng cao hoặc API liên quan.

Hạn mức cụ thể phụ thuộc **dịch vụ, loại tài khoản, ngữ cảnh thực thi và chính sách hiện hành**. Một số quota áp dụng theo người dùng; một số còn chịu giới hạn của API hoặc Cloud project.

### 3.3. Giới hạn đồng thời

Có thể có giới hạn số executions chạy đồng thời cho mỗi người dùng hoặc cho một script. Khi trigger mới khởi chạy trong lúc job cũ còn chạy, các executions có thể chồng lấn.

Hậu quả có thể gồm:

- Hai job cùng ghi vào một vùng dữ liệu.
- Dữ liệu bị ghi đè theo thứ tự không dự đoán.
- Tăng số lần gọi dịch vụ.
- Một số lần chạy bị từ chối hoặc thất bại do giới hạn đồng thời.
- Dashboard hiển thị kết quả của hai batch khác nhau.

Cần theo dõi cả **số executions đang chạy** và **thời gian hoàn tất**, không chỉ số lần trigger được tạo.

### 3.4. Quota Apps Script và quota Google APIs không phải một

Một script có thể dùng Spreadsheet service hoặc Advanced Google Services/API. Ngoài hạn mức Apps Script, dịch vụ hoặc API tương ứng có thể có quota riêng, chẳng hạn request theo phút, theo người dùng hoặc theo Cloud project.

Khi lỗi nói vượt quota, cần xác định **dịch vụ nào** đã vượt hạn mức. Tăng quota của Cloud project (nếu có thể yêu cầu) không tự tăng mọi giới hạn Apps Script; ngược lại, tối ưu số lần chạy không khắc phục được mọi quota API nếu request rate vẫn quá cao.

### 3.5. Quota có thể thay đổi

Quota Apps Script được Google điều chỉnh theo thời gian. Một số hạn mức được áp dụng khác nhau giữa tài khoản cá nhân và tài khoản Google Workspace; quota cũng có thể thay đổi theo dịch vụ và điều kiện sử dụng.

**Không sao chép con số quota từ một bài hướng dẫn cũ làm tiêu chuẩn lâu dài.** Khi thiết kế job, hãy tra bảng Quotas for Google Services của Apps Script và tài liệu quota của API cụ thể tại thời điểm triển khai. Ghi lại ngày kiểm tra và loại tài khoản dùng để xác minh.

Một số quota theo ngày được làm mới theo chu kỳ 24 giờ tính từ yêu cầu đầu tiên, không nhất thiết trùng 00:00 theo giờ địa phương. Đọc mô tả của quota cụ thể thay vì mặc định tất cả reset lúc nửa đêm.

## 4. Tra cứu quota và nhận diện lỗi quota

### 4.1. Nơi tra cứu chính thức

Trong tài liệu Google Apps Script, mở phần **Quotas for Google Services** để kiểm tra:

- Hạn mức theo từng dịch vụ.
- Thời gian tối đa của một execution.
- Tổng runtime cho trigger.
- Số executions đồng thời.
- Số lượng trigger hoặc giới hạn liên quan.
- Khác biệt giữa loại tài khoản.
- Thời điểm quota được làm mới và điều kiện áp dụng.

Nếu script dùng Google Sheets API, Drive API, Gmail API hoặc dịch vụ bên ngoài, kiểm tra tài liệu quota tương ứng của dịch vụ đó nữa.

### 4.2. Không có một API đọc toàn bộ quota còn lại

Apps Script không cung cấp một hàm chung trả về **tất cả quota còn lại của mọi dịch vụ** cho dự án. Một số dịch vụ có phương thức riêng, nhưng không thể dùng một chỉ số để kết luận toàn bộ script còn bao nhiêu tài nguyên.

Ví dụ, phương thức **MailApp.getRemainingDailyQuota()** cho biết số người nhận email còn lại trong quota tương ứng của MailApp tại thời điểm gọi. Nó **không** trả về số lần Spreadsheet service còn được gọi, số URL Fetch còn lại hay tổng runtime trigger còn lại.

Không xây dashboard mang nhãn **“Apps Script quota còn lại: 80%”** chỉ từ một phép đo riêng lẻ. Hãy hiển thị đúng tên dịch vụ và ý nghĩa của con số.
## 5. Đo thời gian chạy bằng log có cấu trúc

Executions cho biết tổng thời lượng của một lần chạy. Để biết **công đoạn nào chậm**, cần ghi số đo ngay trong mã.

Một log hữu ích cho vận hành BI nên có:

- **runId:** mã duy nhất cho một execution.
- **jobName/functionName:** tên quy trình.
- **phase:** công đoạn đang đo, ví dụ read_source, transform, write_output.
- **elapsedMs:** số mili giây đã chạy.
- **rowCount:** số dòng đầu vào/đầu ra khi phù hợp.
- **outcome:** SUCCESS hoặc ERROR.
- **error:** thông báo lỗi và stack trace khi thất bại.
- **batchId/sourceVersion:** định danh lô nguồn hoặc phiên bản dữ liệu nếu có.

Không ghi nguyên dòng dữ liệu khách hàng, email, token, mật khẩu hoặc thông tin nhạy cảm vào log. Chỉ ghi metadata cần thiết để điều tra.

### 5.1. Hàm đo một phase

Ví dụ helper đo thời lượng của một công đoạn đồng bộ:

~~~javascript
function measurePhase_(metrics, phaseName, work) {
  const startedAt = Date.now();

  try {
    const result = work();

    metrics.push({
      phase: phaseName,
      elapsedMs: Date.now() - startedAt,
      outcome: "SUCCESS"
    });

    return result;
  } catch (error) {
    metrics.push({
      phase: phaseName,
      elapsedMs: Date.now() - startedAt,
      outcome: "ERROR",
      error: String(error)
    });

    throw error;
  }
}
~~~

Hàm dùng Date.now() trước và sau công việc để đo **thời gian thực đã trôi qua**. Nó không đo CPU time thuần; thời gian chờ dịch vụ Sheets, Drive hoặc API cũng được tính vào.

Helper ghi lại phase lỗi rồi ném lại exception. Nhờ đó execution vẫn được đánh dấu thất bại trong Executions, thay vì bị biến thành một lần chạy thành công giả.

### 5.2. Ghi log tổng kết dạng JSON

~~~javascript
function writeRunLog_(level, payload) {
  const record = Object.assign({
    loggedAt: new Date().toISOString(),
    project: "BI_Sales_Refresh"
  }, payload);

  const message = JSON.stringify(record);

  if (level === "ERROR") {
    console.error(message);
  } else {
    console.log(message);
  }
}
~~~

Một log thành công có thể có dạng:

~~~json
{
  "event": "job_complete",
  "runId": "run-unique-id",
  "jobName": "refreshPaidSales",
  "outcome": "SUCCESS",
  "inputRows": 8,
  "outputRows": 7,
  "totalElapsedMs": 1840,
  "phaseMetrics": [
    {"phase": "read_source", "elapsedMs": 900, "outcome": "SUCCESS"},
    {"phase": "filter_paid", "elapsedMs": 2, "outcome": "SUCCESS"},
    {"phase": "write_output", "elapsedMs": 500, "outcome": "SUCCESS"}
  ]
}
~~~

Các thời lượng trong JSON chỉ là **số minh họa**, không phải kết quả benchmark của Google Sheets. Log thực tế phải được tạo từ execution thật.

### 5.3. Ví dụ hoàn chỉnh: đọc, lọc và ghi một lần

Giả sử Apps Script gắn với BI_Report, nguồn có tab Raw_Sales, đích có tab Paid_Import. Dự án cần đọc dữ liệu, chỉ giữ giao dịch PAID và ghi kết quả ra một vùng do script quản lý.

~~~javascript
function refreshPaidSales() {
  const runId = Utilities.getUuid();
  const startedAt = Date.now();
  const metrics = [];

  try {
    const input = measurePhase_(metrics, "read_source", function () {
      const source = SpreadsheetApp.openById("SOURCE_SPREADSHEET_ID");
      const sheet = source.getSheetByName("Raw_Sales");

      if (!sheet) {
        throw new Error("Missing source tab: Raw_Sales");
      }

      return sheet.getDataRange().getValues();
    });

    if (input.length < 2) {
      throw new Error("Source has no data rows");
    }

    const output = measurePhase_(metrics, "filter_paid", function () {
      const header = input[0].map(String);
      const saleIdIndex = header.indexOf("SaleID");
      const statusIndex = header.indexOf("Status");

      if (saleIdIndex < 0 || statusIndex < 0) {
        throw new Error("Required columns SaleID or Status are missing");
      }

      const paidRows = input.slice(1).filter(function (row) {
        return row[saleIdIndex] !== "" &&
          row[statusIndex] === "PAID";
      });

      return [input[0]].concat(paidRows);
    });

    measurePhase_(metrics, "write_output", function () {
      const destination = SpreadsheetApp.getActiveSpreadsheet()
        .getSheetByName("Paid_Import");

      if (!destination) {
        throw new Error("Missing destination tab: Paid_Import");
      }

      const rowsToClear = Math.max(
        destination.getLastRow(),
        output.length
      );

      if (rowsToClear > 0) {
        destination.getRange(
          1, 1, rowsToClear, output[0].length
        ).clearContent();
      }

      destination.getRange(
        1, 1, output.length, output[0].length
      ).setValues(output);
    });

    writeRunLog_("INFO", {
      event: "job_complete",
      runId: runId,
      jobName: "refreshPaidSales",
      outcome: "SUCCESS",
      inputRows: input.length - 1,
      outputRows: output.length - 1,
      totalElapsedMs: Date.now() - startedAt,
      phaseMetrics: metrics
    });

  } catch (error) {
    writeRunLog_("ERROR", {
      event: "job_failed",
      runId: runId,
      jobName: "refreshPaidSales",
      outcome: "ERROR",
      totalElapsedMs: Date.now() - startedAt,
      phaseMetrics: metrics,
      error: String(error),
      stack: error && error.stack ? error.stack : ""
    });

    throw error;
  }
}
~~~

Trước khi dùng ví dụ:

- Thay SOURCE_SPREADSHEET_ID bằng ID nguồn được chủ dữ liệu xác nhận.
- Tạo tab Paid_Import dành riêng cho output do script quản lý.
- Đảm bảo dự án là script gắn với BI_Report; nếu là standalone script, mở tệp đích bằng ID thay vì dùng getActiveSpreadsheet().
- Kiểm tra header, quyền và schema của nguồn.
- Chạy thử trên bản sao workbook trước khi dùng dữ liệu vận hành.

Ví dụ dùng một lần đọc getValues(), lọc trong bộ nhớ và một lần setValues() cho bảng đầu ra. Việc xóa nội dung cũ chỉ được thực hiện trên tab output riêng do script sở hữu; không áp dụng cách này cho sheet có dữ liệu thủ công hoặc công thức của người khác.

### 5.4. Đo thời gian từng phase và tổng execution

Sau khi chạy, log có thể cho biết:

| Phase | Ý nghĩa | Nếu chậm thì kiểm tra |
|---|---|---|
| read_source | Mở tệp và đọc vùng nguồn | Số ô, quyền, số lần mở file, kích thước dữ liệu |
| transform | Lọc, tính toán và chuẩn hóa trong bộ nhớ | Thuật toán, vòng lặp lồng, xử lý chuỗi/ngày |
| write_output | Xóa vùng cũ và ghi kết quả | Số lần gọi Sheets, vùng ghi, kích thước mảng |
| total | Tổng thời gian execution | Cả công việc và thời gian chờ dịch vụ |

Nếu read_source chiếm phần lớn, tối ưu vòng lặp lọc không giải quyết được nút thắt. Nếu write_output chậm, giảm số lần ghi hoặc số ô định dạng. Nếu transform chậm, xem lại thuật toán và dữ liệu đầu vào.

Tổng các phase có thể không bằng total một cách tuyệt đối vì còn thời gian khởi tạo, kiểm tra, tạo log và phần mã nằm ngoài helper.

### 5.5. Dùng Logger và Console đúng mục đích

- **Logger.log()** hữu ích khi cần ghi thông tin đơn giản trong execution log.
- **console.log()**, **console.warn()** và **console.error()** có thể ghi log để theo dõi trong hệ thống logging của Apps Script/Cloud project.
- Dùng JSON cho log có cấu trúc giúp lọc theo runId, jobName, outcome hoặc phase.
- Không ghi hàng nghìn dòng log trong vòng lặp; log quá nhiều làm tăng nhiễu và có thể làm execution chậm hơn.

Execution log trong trình soạn thảo phù hợp kiểm tra nhanh. Với quy trình vận hành dài hạn, xem thêm **Cloud Logging** và cấu hình dự án Google Cloud tương ứng. Khả năng lưu giữ và hiển thị log phụ thuộc cấu hình dự án và loại log.

### 5.6. Đo riêng quota dịch vụ khi có phương thức hỗ trợ

Ví dụ kiểm tra số người nhận email còn lại của MailApp:

~~~javascript
function logMailQuotaSample() {
  const remainingRecipients = MailApp.getRemainingDailyQuota();

  console.log(JSON.stringify({
    event: "service_quota_sample",
    service: "MailApp",
    metric: "remaining_daily_recipients",
    value: remainingRecipients,
    measuredAt: new Date().toISOString()
  }));
}
~~~

Đây là phép đo của **MailApp tại thời điểm gọi**, không phải bảng quota tổng thể. Không gửi email thử chỉ để kiểm tra quota; đọc phương thức đo riêng nếu dịch vụ có cung cấp.

## 6. Theo dõi trigger, chạy trùng và người thực thi

### 6.1. Xác định nguồn khởi chạy

Trong Executions, phân biệt lần chạy từ Editor với Trigger, Web app hoặc API. Nếu một job chạy hai lần gần nhau, kiểm tra:

- Có hai time-driven triggers cùng gọi một hàm không?
- Có người bấm Run đúng lúc trigger chạy không?
- Có một trigger cũ chưa bị xóa sau khi đổi lịch không?
- Có nhiều tài khoản cùng cài trigger không?
- Một trigger có gọi hàm khác rồi hàm đó lại tạo thêm công việc không?

Trigger là cấu hình thuộc dự án và người tạo; **installable trigger chạy dưới danh tính tài khoản đã tạo trigger**. Vì vậy quota và quyền truy cập có thể gắn với người tạo trigger, không nhất thiết là người đang mở dashboard.

### 6.2. Kiểm tra trigger trùng

Trong trình soạn thảo Apps Script, mở **Triggers** ở thanh điều hướng để xem các trigger của tài khoản hiện tại trong dự án. Đối chiếu handler function, event source, lịch chạy và tài khoản tạo trigger khi cần.

Không tạo trigger mới mỗi lần script khởi chạy. Việc đó có thể làm số trigger tăng dần và tạo nhiều executions ngoài dự kiến. Nên quản lý trigger theo quy trình cài đặt một lần, kiểm tra trước khi tạo và có bước gỡ trigger cũ khi thay lịch.

### 6.3. Dùng LockService để tránh ghi đè đồng thời

Nếu job có nguy cơ chạy trùng và cùng ghi vào một bảng, có thể dùng ScriptLock:

~~~javascript
function refreshPaidSalesWithLock() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(5000)) {
    console.warn(JSON.stringify({
      event: "job_skipped",
      reason: "another_execution_holds_lock"
    }));
    return;
  }

  try {
    refreshPaidSales();
  } finally {
    lock.releaseLock();
  }
}
~~~

Đây là ví dụ nguyên tắc: chỉ một execution trong phạm vi lock tương ứng được phép vào đoạn công việc tại cùng thời điểm. Thời gian chờ 5000 ms là lựa chọn minh họa, cần điều chỉnh theo lịch và mức tải.

Nếu không lấy được lock, job ví dụ ghi log và bỏ qua lần chạy đó. Trong vận hành thực tế, cần thêm cơ chế đánh dấu **SKIPPED/RETRY_REQUIRED** hoặc lịch chạy bù; không được coi bỏ qua là dữ liệu đã cập nhật.

Không giữ lock lâu hơn cần thiết. Chỉ bao quanh phần có nguy cơ xung đột, và luôn giải phóng trong finally kể cả khi có lỗi.
## 7. Tối ưu thời gian chạy và số lần gọi dịch vụ

Một nguyên nhân phổ biến khiến Apps Script chậm là gọi dịch vụ Google trong vòng lặp. Mỗi lần getValue(), setValue(), appendRow() hoặc thao tác định dạng có thể tạo thêm lần trao đổi với dịch vụ.

### 7.1. Tránh đọc và ghi từng ô

Mẫu chậm:

~~~javascript
function slowReadAndWrite_(source, destination) {
  const lastRow = source.getLastRow();

  for (let row = 2; row <= lastRow; row++) {
    const status = source.getRange(row, 6).getValue();

    if (status === "PAID") {
      const saleId = source.getRange(row, 1).getValue();
      const amount = source.getRange(row, 5).getValue();

      destination.appendRow([saleId, amount]);
    }
  }
}
~~~

Mẫu này gọi Spreadsheet service nhiều lần trong vòng lặp. Khi số dòng tăng, thời gian chờ dịch vụ và số lần gọi tăng theo.

Cách tốt hơn là đọc một lần vào mảng, xử lý trong bộ nhớ rồi ghi theo lô:

~~~javascript
function batchReadAndWrite_(source, destination) {
  const values = source.getDataRange().getValues();
  const header = values[0];
  const output = [header];

  const statusIndex = header.indexOf("Status");

  if (statusIndex < 0) {
    throw new Error("Missing Status column");
  }

  values.slice(1).forEach(function (row) {
    if (row[statusIndex] === "PAID") {
      output.push(row);
    }
  });

  destination.clearContents();

  destination.getRange(
    1, 1, output.length, output[0].length
  ).setValues(output);
}
~~~

Ví dụ thứ hai vẫn cần vùng output riêng do script quản lý, nhưng giảm số lần gọi Spreadsheet service. Trong hệ thống thực tế, cần xử lý thêm trường hợp nguồn rỗng, dữ liệu quá lớn và lỗi ghi.

### 7.2. Tối ưu theo từng nhóm

| Điểm nghẽn | Cách cải thiện |
|---|---|
| Nhiều getValue()/setValue() trong vòng lặp | Đọc bằng getValues(), xử lý mảng, ghi bằng setValues() |
| Lặp openById()/getSheetByName() | Mở tệp và lấy sheet một lần trong mỗi execution |
| Định dạng từng ô | Áp dụng định dạng cho cả range |
| Gọi API bên ngoài từng dòng | Gom request nếu API hỗ trợ batch |
| Tính toán lặp lại | Tính một lần, lưu kết quả trong biến |
| Đọc cả sheet nhưng chỉ dùng vài cột | Chỉ đọc vùng cần thiết khi schema cho phép |
| Nhiều job cùng lấy một nguồn | Dùng một job staging rồi để các báo cáo nội bộ đọc kết quả |

Không tối ưu bằng cách bỏ kiểm tra khóa, trạng thái hoặc đối soát chỉ để job chạy nhanh. Tốc độ tăng nhưng số liệu sai không phải cải thiện BI.

### 7.3. Chia batch khi một lần chạy không thể xử lý hết

Nếu dữ liệu lớn hơn mức có thể xử lý an toàn trong một execution, chia thành các batch. Mỗi lần chạy xử lý một đoạn, lưu vị trí tiếp theo và tiếp tục ở lần sau.

Ví dụ sau minh họa cách dùng PropertiesService lưu checkpoint. Tab đích Paid_Import là vùng staging riêng, chỉ script quản lý. Mỗi batch đọc tối đa 1.000 dòng.

~~~javascript
function startPaidImportJob() {
  const source = SpreadsheetApp.openById("SOURCE_SPREADSHEET_ID")
    .getSheetByName("Raw_Sales");
  const destination = SpreadsheetApp.getActiveSpreadsheet()
    .getSheetByName("Paid_Import");

  if (!source || !destination) {
    throw new Error("Source or destination sheet is missing");
  }

  const header = source.getRange(1, 1, 1, 6).getValues();

  destination.clearContents();
  destination.getRange(1, 1, 1, 6).setValues(header);

  PropertiesService.getScriptProperties().setProperties({
    SOURCE_NEXT_ROW: "2",
    DEST_NEXT_ROW: "2"
  });
}

function processPaidImportBatch() {
  const lock = LockService.getScriptLock();

  if (!lock.tryLock(5000)) {
    console.warn("Batch skipped: another execution holds the lock");
    return;
  }

  try {
    const properties = PropertiesService.getScriptProperties();
    const sourceNext = Number(
      properties.getProperty("SOURCE_NEXT_ROW") || 0
    );
    const destinationNext = Number(
      properties.getProperty("DEST_NEXT_ROW") || 0
    );

    if (sourceNext < 2 || destinationNext < 2) {
      console.log("No active batch job");
      return;
    }

    const source = SpreadsheetApp.openById("SOURCE_SPREADSHEET_ID")
      .getSheetByName("Raw_Sales");
    const destination = SpreadsheetApp.getActiveSpreadsheet()
      .getSheetByName("Paid_Import");

    if (!source || !destination) {
      throw new Error("Source or destination sheet is missing");
    }

    const lastRow = source.getLastRow();

    if (sourceNext > lastRow) {
      properties.deleteProperty("SOURCE_NEXT_ROW");
      properties.deleteProperty("DEST_NEXT_ROW");

      console.log("Batch job completed");
      return;
    }

    const batchSize = 1000;
    const rowCount = Math.min(
      batchSize,
      lastRow - sourceNext + 1
    );

    const rows = source.getRange(
      sourceNext, 1, rowCount, 6
    ).getValues();

    const paidRows = rows.filter(function (row) {
      return row[5] === "PAID" && row[0] !== "";
    });

    if (paidRows.length > 0) {
      destination.getRange(
        destinationNext, 1, paidRows.length, 6
      ).setValues(paidRows);
    }

    properties.setProperties({
      SOURCE_NEXT_ROW: String(sourceNext + rowCount),
      DEST_NEXT_ROW: String(destinationNext + paidRows.length)
    });

    console.log(JSON.stringify({
      event: "batch_complete",
      sourceStartRow: sourceNext,
      sourceRowsRead: rowCount,
      paidRowsWritten: paidRows.length,
      nextSourceRow: sourceNext + rowCount
    }));

  } finally {
    lock.releaseLock();
  }
}
~~~

Cách vận hành ví dụ:

1. Chỉ chạy startPaidImportJob() khi không còn batch cũ đang xử lý; hàm này xóa output cũ và khởi tạo checkpoint.
2. Tạo time-driven trigger gọi processPaidImportBatch() theo lịch phù hợp, hoặc tạo trigger tiếp tục một lần sau mỗi batch.
3. Mỗi execution xử lý tối đa 1.000 dòng rồi lưu vị trí tiếp theo.
4. Khi đã hết dữ liệu, job xóa checkpoint và ghi log hoàn tất.
5. Kiểm tra tổng dòng, khóa và tiền trước khi dùng Paid_Import.

Nếu dùng trigger lặp theo lịch, hãy xóa trigger sau khi job hoàn tất hoặc để hàm kiểm tra trạng thái và kết thúc không làm việc mà không tạo thêm trigger. Nếu dùng trigger tiếp tục một lần, mỗi batch cần tạo đúng một lần chạy kế tiếp và dọn trigger cũ để tránh tích lũy trigger.

Checkpoint được cập nhật **sau khi ghi batch**. Nếu execution dừng sau khi ghi nhưng trước khi lưu checkpoint, lần chạy sau có thể ghi đè lại cùng vùng batch vì con trỏ chưa tiến lên; thiết kế này tránh thêm lặp trong tình huống đó. Với nhiều bước ghi hoặc nhiều đích, cần thiết kế idempotency và batch ledger đầy đủ hơn.

Đây là ví dụ học tập, chưa xử lý schema thay đổi giữa các batch, nguồn bị chỉnh sửa trong khi job đang chạy, retry tự động, hoặc khóa batch theo phiên bản snapshot. Trong vận hành, nên chụp hoặc khóa phiên bản nguồn cho cả job để các batch không đọc hai trạng thái dữ liệu khác nhau.

### 7.4. Chọn kích thước batch bằng số đo

Không mặc định 1.000 dòng luôn tối ưu. Hãy thử các kích thước nhỏ trên dữ liệu đại diện, đo:

- Thời lượng read.
- Thời lượng transform.
- Thời lượng write.
- Bộ nhớ/khối lượng dữ liệu.
- Số lần execution và số lần trigger.
- Tổng runtime của tất cả batch.
- Tỷ lệ lỗi và số lần chạy lại.

Batch quá lớn có thể chạm thời gian execution; batch quá nhỏ làm tăng số lần trigger và tổng overhead. Chọn kích thước dựa trên **p50/p95 thời lượng và độ ổn định**, giữ khoảng an toàn dưới giới hạn áp dụng.

### 7.5. Retry có giới hạn cho lỗi tạm thời

Một số lỗi dịch vụ có thể là tạm thời. Retry nên có số lần tối đa và khoảng chờ tăng dần; không retry liên tục với lỗi quyền, sai schema hoặc quota theo ngày.

Ví dụ helper minh họa:

~~~javascript
function withTransientRetry_(work, maxAttempts) {
  const attempts = maxAttempts || 3;

  for (let attempt = 1; attempt <= attempts; attempt++) {
    try {
      return work();
    } catch (error) {
      const message = String(error);

      const isDailyQuota = /(per day|daily quota|quota exceeded for today)/i
        .test(message);
      const retryable = !isDailyQuota &&
        /(429|503|rate limit|temporarily unavailable|internal error)/i
          .test(message);

      if (!retryable || attempt === attempts) {
        throw error;
      }

      const baseDelay = Math.min(
        1000 * Math.pow(2, attempt - 1),
        8000
      );
      const jitter = Math.floor(Math.random() * 300);

      Utilities.sleep(baseDelay + jitter);
    }
  }

  throw new Error("Retry attempts exhausted");
}
~~~

Retry chỉ nên bọc thao tác có thể lặp an toàn. Nếu thao tác gửi email hoặc tạo giao dịch bên ngoài không idempotent, chạy lại có thể gửi trùng hoặc tạo bản ghi trùng. Cần idempotency key hoặc kiểm tra trạng thái trước khi retry.

**Không retry lỗi quota theo ngày ngay lập tức.** Chờ ngắn không làm quota ngày được cấp lại; hãy dừng, ghi nhận lỗi và lên lịch chạy lại sau khi quota reset theo quy định.

## 8. Theo dõi trigger và quota theo thời gian

### 8.1. Bảng giám sát execution

Có thể duy trì một bảng theo dõi ở BI_Report hoặc một hệ thống logging riêng:

| Field | Ý nghĩa |
|---|---|
| runId | ID của lần chạy |
| jobName | Tên job |
| triggerType | Editor, time-driven, web app, API... |
| startedAt | Thời điểm bắt đầu |
| durationMs | Thời lượng |
| outcome | SUCCESS / ERROR / SKIPPED |
| inputRows | Số dòng đọc |
| outputRows | Số dòng ghi |
| sourceCoveredThrough | Mốc dữ liệu nguồn được xác nhận |
| batchId | Mã batch |
| codeVersion | Phiên bản logic |
| errorClass | Nhóm lỗi, nếu có |

Không nhất thiết phải ghi toàn bộ log vào một sheet bằng nhiều appendRow() trong mỗi execution. Có thể dùng Cloud Logging cho log kỹ thuật và chỉ lưu **một bản tóm tắt mỗi lần chạy** vào bảng kiểm soát nếu cần cho dashboard.

### 8.2. Chỉ số theo dõi nên có

- **Success rate:** số executions thành công / tổng số executions trong kỳ.
- **Failure count:** số lần thất bại theo job và loại lỗi.
- **Duration p50/p95:** thời lượng trung vị và phân vị 95, giúp nhận ra job chậm bất thường.
- **Rows per second:** số dòng xử lý chia cho thời lượng, chỉ dùng khi các lần chạy có phạm vi tương đương.
- **Last successful execution:** thời điểm lần chạy thành công gần nhất.
- **Source coverage:** kỳ dữ liệu được xác nhận đầy đủ.
- **Trigger overlap:** số lần chạy chồng lấn hoặc bị bỏ qua vì lock.
- **Retry count:** số lần retry và nhóm lỗi được retry.

Không chỉ theo dõi trung bình. Một job thường chạy 30 giây nhưng thỉnh thoảng mất 5 phút có thể gây trễ báo cáo; p95 và lần chạy dài nhất giúp phát hiện rủi ro đó.

### 8.3. Phân biệt quota còn lại với mức sử dụng quan sát được

Nếu không có API cung cấp quota còn lại, có thể theo dõi **số lần gọi mà mã tự đếm**, nhưng phải đặt tên đúng:

- requestsObserved: số request do script ghi nhận.
- runtimeObservedMs: tổng thời gian đo được từ các executions của job.
- mailRecipientsRemaining: giá trị từ MailApp nếu có gọi phương thức tương ứng.
- quotaLimitReference: hạn mức tra cứu trong tài liệu, kèm ngày xác minh và loại tài khoản.

Không gọi requestsObserved / quotaLimitReference là số quota còn lại chính xác nếu hệ thống chưa tính được request từ tất cả người dùng, executions và dịch vụ liên quan. Đây chỉ là **ước tính nội bộ để cảnh báo xu hướng**.

### 8.4. Cảnh báo vận hành

Các điều kiện cảnh báo hữu ích:

- Không có execution thành công trong thời gian SLA cho phép.
- Duration p95 tăng liên tục.
- Số lần thất bại theo quota vượt ngưỡng.
- Trigger chạy chồng lấn nhiều lần.
- InputRows hoặc OutputRows giảm đột ngột.
- SourceCoveredThrough chậm hơn kỳ báo cáo cần công bố.
- Batch checkpoint không tiến lên qua nhiều executions.
- Một job tạo ra nhiều trigger hơn cấu hình mong đợi.

Cảnh báo cần chỉ rõ **job, thời điểm, trạng thái, mã run và hành động cần thực hiện**. Tránh gửi một email cho mỗi dòng log; gom cảnh báo theo lỗi và giới hạn tần suất để tránh chính hệ thống cảnh báo chạm quota MailApp.
## 9. Chẩn đoán lỗi trong Executions

Không nên sửa mã chỉ dựa trên một thông báo ngắn. Hãy ghép **error message + stack trace + log phase + execution type + dữ liệu đầu vào** để tìm nguyên nhân.

| Thông báo hoặc dấu hiệu | Nhóm nguyên nhân có thể | Việc cần kiểm tra |
|---|---|---|
| **Exceeded maximum execution time** | Một execution chạy quá lâu | Phase chậm, kích thước dữ liệu, vòng lặp, request bên ngoài |
| **Service invoked too many times** | Gọi dịch vụ vượt quota hoặc quá dày | Dịch vụ cụ thể, số lần gọi, quota theo ngày hay theo khoảng ngắn |
| **Too many simultaneous executions** | Nhiều execution cùng chạy | Trigger trùng, job chạy lâu, người dùng bấm Run đồng thời |
| **Service unavailable / Internal error** | Lỗi dịch vụ tạm thời hoặc phía dịch vụ | Thời điểm, log, thử lại có giới hạn nếu thao tác an toàn |
| **Authorization required / Permission denied** | Tài khoản hoặc quyền truy cập không đủ | Người tạo trigger, quyền file, phạm vi OAuth và quyền API |
| **Cannot call method of null / Sheet not found** | Tên sheet hoặc đối tượng không tồn tại | Schema, tên tab, cấu hình và ID tệp |
| **Execution completed nhưng số dòng giảm** | Script chạy xong nhưng lọc sai hoặc thiếu dữ liệu | InputRows, OutputRows, status, ngày và tổng kiểm soát |
| **Job không xuất hiện trong lịch sử như dự kiến** | Trigger không được cài, bị xóa hoặc không đến lịch | Trang Triggers, tài khoản tạo, loại trigger và lỗi cài đặt |
| **Execution kéo dài hơn lịch trigger** | Job chạy lâu hoặc lịch quá dày | Duration, overlap, lock, batch và tần suất |

Tên thông báo có thể khác nhau theo dịch vụ và thời điểm. Phân loại lỗi theo nguyên nhân thực tế, không chỉ dựa vào một chuỗi văn bản.

### 9.1. Lỗi vượt thời gian execution

Dấu hiệu: execution kết thúc gần giới hạn thời gian, thường với lỗi vượt thời gian tối đa.

Cách xử lý:

1. Mở execution thất bại trong Executions.
2. Tìm log phase cuối cùng đã ghi.
3. So thời lượng read, transform và write.
4. So sánh số dòng với các lần chạy thành công.
5. Tối ưu thao tác dịch vụ hoặc chia batch.
6. Chạy lại trên dữ liệu đại diện và đo p95.

Nếu không có phase log, bổ sung instrumentation trước khi đoán. Đừng tăng kích thước batch khi chưa biết công đoạn nào chậm.

### 9.2. Lỗi quota dịch vụ

Dấu hiệu: thông báo nêu một dịch vụ cụ thể đã được gọi quá nhiều lần hoặc vượt hạn mức.

Cách xử lý:

- Xác định service name trong thông báo.
- Phân biệt quota theo ngày với rate limit trong một khoảng ngắn.
- Kiểm tra tổng số executions của tài khoản tạo trigger và các script khác nếu quota áp dụng ở cấp người dùng.
- Đếm request trong chính job bằng log hoặc metric nội bộ.
- Giảm số lần gọi, gom batch hoặc giảm tần suất.
- Nếu quota thực sự cần cao hơn, xem quy trình yêu cầu tăng hạn mức của dịch vụ/API đó.

Không giả định một dự án Apps Script chỉ dùng quota do chính file hiện tại tạo ra. Quota theo người dùng có thể bị tiêu thụ bởi những script hoặc hoạt động khác cùng tài khoản.

### 9.3. Lỗi chạy đồng thời

Dấu hiệu: nhiều executions cùng hàm xuất hiện trong một khoảng thời gian; log có cùng batchId; dữ liệu đầu ra bị ghi đè hoặc nhân đôi.

Cách xử lý:

1. Kiểm tra số trigger và tài khoản tạo trigger.
2. Kiểm tra duration so với chu kỳ kích hoạt.
3. Dùng LockService cho vùng ghi có nguy cơ xung đột.
4. Ghi runId và batchId để nhận diện lần chạy.
5. Đặt chính sách bỏ qua, xếp hàng hoặc chạy bù khi lock bận.
6. Thiết kế thao tác ghi idempotent để retry không tạo dữ liệu trùng.

### 9.4. Execution Completed nhưng KPI sai

Đây là trường hợp nguy hiểm vì trang Executions có thể cho thấy chạy thành công. Hãy kiểm tra:

- InputRows có đủ so với nguồn không?
- OutputRows có giảm bất thường không?
- SourceCoveredThrough có đạt hết kỳ không?
- Tổng tiền trước/sau lọc có khớp không?
- Header có đổi vị trí hoặc tên không?
- Trạng thái PAID/CANCELLED có đúng điều kiện?
- Script có ghi vào đúng tab/đúng phiên bản không?
- Dashboard có đang tham chiếu vùng kết quả hiện tại không?

Trạng thái execution phản ánh **kết quả kỹ thuật của lần chạy**, không thay thế nghiệm thu số liệu.

## 10. Lập kế hoạch sử dụng quota trước khi đặt lịch

### 10.1. Tính số lần chạy dự kiến

Ví dụ một job được cấu hình chạy mỗi 15 phút, liên tục trong 24 giờ:

- 4 lần mỗi giờ.
- 24 giờ mỗi ngày.
- Tổng số lần chạy theo lịch: **4 × 24 = 96 executions/ngày**.

Nếu mỗi execution mất trung bình 3 phút, tổng runtime dự kiến:

**96 × 3 = 288 phút/ngày.**

Đây là phép tính lập kế hoạch, không phải tuyên bố quota hiện hành của Apps Script. Phải so sánh 288 phút với **quota trigger runtime áp dụng cho loại tài khoản và người tạo trigger** tại thời điểm triển khai. Còn phải tính cả job khác cùng dùng quota đó.

### 10.2. Dùng p95 thay cho chỉ nhìn trung bình

Giả sử thời lượng 10 lần chạy gần nhất (giây):

| Lần chạy | Duration |
|---|---:|
| 1 | 42 |
| 2 | 44 |
| 3 | 43 |
| 4 | 45 |
| 5 | 44 |
| 6 | 46 |
| 7 | 48 |
| 8 | 47 |
| 9 | 80 |
| 10 | 110 |

Trung bình có thể bị kéo lên bởi các lần chậm; p95 cho thấy phần đuôi rủi ro. Với mẫu nhỏ, percentile chỉ mang tính tham khảo; cần đủ số lần chạy và phương pháp tính nhất quán.

Khi thời lượng tiến sát giới hạn một execution, không chờ đến khi job thất bại mới tối ưu. Đặt ngưỡng cảnh báo nội bộ thấp hơn giới hạn để có thời gian điều tra và điều chỉnh.

### 10.3. Ước lượng công việc trước khi tăng tần suất

Đặt các biến:

- R: số lần chạy mỗi ngày.
- T: thời lượng trung bình mỗi lần.
- N: số dòng xử lý mỗi lần.
- C: số request dịch vụ ước tính mỗi lần.

Các ước lượng:

- Runtime trigger/ngày ≈ R × T.
- Tổng dòng xử lý/ngày ≈ R × N.
- Số request/ngày ≈ R × C.

Đây chỉ là **mô hình ước lượng nội bộ**, không phải cách tính quota chính thức. Một lần gọi Sheets service có thể có chi phí và giới hạn khác với một URL Fetch hoặc API request; một số quota còn phụ thuộc người dùng, dự án hoặc các script khác.

### 10.4. Chọn lịch chạy theo nhu cầu BI

| Nhu cầu báo cáo | Cách tổ chức gợi ý |
|---|---|
| Dashboard vận hành cần gần thời gian thực | Chọn chu kỳ đáp ứng SLA, batch nhỏ, theo dõi overlap |
| Báo cáo theo giờ | Một trigger theo giờ, gom dữ liệu thay đổi kể từ watermark |
| Báo cáo cuối ngày | Một job sau khi nguồn đóng kỳ và có xác nhận coverage |
| Báo cáo tháng đã chốt | Chạy theo sự kiện/chốt kỳ, lưu snapshot và version |
| Dữ liệu lớn, nhiều nguồn | Nạp vào staging/warehouse, Apps Script làm điều phối hoặc thông báo |

Không tăng tần suất trigger chỉ để làm dashboard trông mới hơn nếu nguồn không phát sinh dữ liệu mới. Lịch chạy cần phù hợp với **tần suất nguồn, SLA và chi phí quota**.

## 11. Checklist theo dõi và vận hành

### 11.1. Trước khi đưa script vào lịch

- [ ] Xác định hàm chính, người tạo trigger và tài khoản thực thi.
- [ ] Kiểm tra quyền của tệp nguồn, tệp đích và dịch vụ được gọi.
- [ ] Tra quota hiện hành theo loại tài khoản và dịch vụ.
- [ ] Đo thời lượng trên dữ liệu đại diện.
- [ ] Đo riêng read, transform, write và tổng thời gian.
- [ ] Ước lượng số lần chạy/ngày và tổng runtime trigger.
- [ ] Kiểm tra nguy cơ trigger trùng và executions đồng thời.
- [ ] Có log runId, batchId, row counts và outcome.
- [ ] Có cơ chế lock, retry phù hợp và checkpoint nếu job dài.
- [ ] Kiểm tra ghi lại có idempotent không.
- [ ] Xác minh nguồn đủ kỳ và tổng kiểm soát trước khi phát hành.

### 11.2. Kiểm tra định kỳ

| Tần suất gợi ý | Việc kiểm tra |
|---|---|
| Mỗi lần chạy | Status, duration, input/output rows, batchId, coverage |
| Hằng ngày | Execution failures, lần chạy thành công cuối, trigger overlap |
| Hằng tuần | Duration p50/p95, xu hướng request, tỷ lệ retry, quota errors |
| Khi schema thay đổi | Kiểm tra cột, quyền, vùng ghi và logic chuyển đổi |
| Khi tăng dữ liệu hoặc tần suất | Benchmark lại batch, runtime và quota forecast |
| Trước phát hành lớn | Kiểm tra phiên bản code, quyền, trigger và rollback |

Tần suất thực tế cần theo SLA, rủi ro và khối lượng công việc; đây là lịch mẫu.

### 11.3. Điều kiện công bố báo cáo

Một job được coi là sẵn sàng cung cấp dữ liệu khi:

1. Execution kết thúc thành công.
2. Không có lỗi quota hoặc lỗi dịch vụ chưa được xử lý.
3. InputRows và OutputRows nằm trong phạm vi kỳ vọng.
4. Source coverage đạt kỳ báo cáo.
5. Tổng số dòng và tổng tiền được đối soát.
6. Dashboard đã đọc đúng output mới.
7. RunId, batchId, code version và thời điểm thành công được lưu.

Nếu job hoàn tất nhưng coverage chưa đủ, trạng thái báo cáo nên là **PROVISIONAL** hoặc **BLOCK** theo chính sách. Không ghi “Cập nhật thành công” chỉ dựa trên Completed.
## 12. Bài tập thực hành

Các bài dưới đây dùng ví dụ Apps Script và dữ liệu bán hàng ở mục 5–10. Các tình huống là độc lập, trừ khi đề bài nói rõ đang xét cùng một job.

### Bài 1 — Đọc trang Executions

Một dự án có ba execution trong buổi sáng:

| Execution | Type | Duration | Status | Ghi chú |
|---|---|---:|---|---|
| E101 | Time-driven | 48 giây | Completed | outputRows = 7 |
| E102 | Time-driven | 190 giây | Failed | Exceeded maximum execution time |
| E103 | Editor | 12 giây | Completed | Chạy hàm kiểm tra thủ công |

Hãy trả lời:

1. Execution nào có dấu hiệu timeout?
2. Có thể kết luận job theo lịch luôn thành công không?
3. Cần xem log và metadata nào để tìm nguyên nhân?
4. Vì sao E103 thành công không chứng minh E102 sẽ thành công?

### Bài 2 — Phân biệt các loại quota

Phân loại các trường hợp:

1. Một execution chạy vượt thời gian tối đa.
2. Một tài khoản gửi quá nhiều email trong ngày.
3. Nhiều executions cùng chạy vượt giới hạn đồng thời.
4. Script gọi API bên ngoài quá nhiều request trong một khoảng ngắn.
5. Tổng thời gian của các trigger trong ngày vượt quota.

Với mỗi trường hợp, nêu nhóm quota/giới hạn và nơi cần kiểm tra.

### Bài 3 — Đo thời gian từng phase

Một execution có log:

| Phase | elapsedMs |
|---|---:|
| read_source | 18.000 |
| transform | 1.200 |
| write_output | 22.000 |
| total | 43.000 |

1. Phase nào chậm nhất?
2. Nên tối ưu điều gì trước?
3. Vì sao tối ưu vòng lặp transform chưa chắc giảm nhiều tổng thời gian?
4. Có thể so total với tổng ba phase và kết luận gì?

### Bài 4 — Phát hiện trigger chạy trùng

Một job được cấu hình chạy mỗi 5 phút nhưng thường mất 8 phút. Executions hiển thị hai hoặc ba lần chạy cùng hàm đang Running.

1. Rủi ro dữ liệu nào có thể xảy ra?
2. Vì sao tần suất 5 phút không phù hợp với thời lượng 8 phút?
3. Đề xuất hai biện pháp ngăn xung đột.
4. Nếu lock bận và job bỏ qua một lần chạy, cần ghi trạng thái gì để không hiểu nhầm dữ liệu đã mới?

### Bài 5 — Tối ưu thao tác Sheets

Một script xử lý 5.000 dòng, mỗi dòng gọi getRange().getValue() nhiều lần và appendRow() nếu Status = PAID.

1. Vì sao cách này dễ chậm?
2. Viết lại theo hướng đọc getValues() một lần, lọc trong mảng và setValues() theo lô.
3. Nêu rủi ro nếu destination có dữ liệu thủ công.
4. Vì sao cần giữ kiểm tra Status và SaleID khi tối ưu?

### Bài 6 — Chia batch và checkpoint

Một nguồn có 25.000 dòng. Job xử lý tối đa 1.000 dòng mỗi execution.

1. Cần tối thiểu bao nhiêu batch nếu bỏ qua header?
2. Checkpoint nên lưu những gì?
3. Vì sao cần cập nhật checkpoint sau khi ghi batch thành công?
4. Nếu job dừng sau khi ghi nhưng trước khi cập nhật checkpoint, thiết kế nào giúp tránh nhân đôi output?
5. Khi nguồn thay đổi trong lúc job đang chạy, rủi ro là gì?

### Bài 7 — Lập kế hoạch quota runtime

Một trigger chạy mỗi 15 phút trong 24 giờ. Mỗi execution trung bình 3 phút.

1. Tính số execution dự kiến mỗi ngày.
2. Tính tổng runtime trigger ước lượng mỗi ngày.
3. Vì sao phải cộng cả job khác của cùng người tạo trigger khi quota áp dụng theo người dùng?
4. Nêu nơi tra quota hiện hành trước khi phát hành.

### Bài 8 — Completed nhưng dashboard vẫn cũ

Executions hiển thị Completed. Log ghi outputRows = 0; SourceCoveredThrough vẫn là ngày hôm trước; Dashboard không đổi.

1. Vì sao không thể đánh dấu báo cáo PASS?
2. Nêu các bước kiểm tra theo thứ tự.
3. Trạng thái nên hiển thị là gì nếu chưa xác minh đủ kỳ?
4. Cần bổ sung trường log nào để lần sau dễ chẩn đoán?

### Bài 9 — Phân biệt retry tạm thời và lỗi quota

Một helper retry ba lần với exponential backoff. Một lần gọi API trả HTTP 503; lần khác trả lỗi quota theo ngày.

1. Trường hợp nào có thể retry giới hạn?
2. Vì sao retry quota theo ngày ngay lập tức không hữu ích?
3. Những thao tác nào cần idempotency trước khi retry?
4. Vì sao retry phải có giới hạn và jitter?

### Bài 10 — Thiết kế bảng giám sát

Hãy đề xuất một bảng Execution_Monitor có ít nhất tám trường, phục vụ theo dõi:

- Thời lượng và lỗi.
- Số dòng đầu vào/đầu ra.
- Phiên bản nguồn và mốc coverage.
- Trạng thái công bố.
- Mã run và batch.

Giải thích hai chỉ số nên dùng để phát hiện job chậm dần và hai chỉ số để phát hiện dữ liệu thiếu.

## 13. Gợi ý tự đối chiếu

### Bài 1

- **E102** có dấu hiệu timeout.
- E101 và E103 thành công không chứng minh mọi lần chạy theo lịch thành công.
- Kiểm tra function, trigger type, runId, batchId, phaseMetrics, inputRows, outputRows, stack trace và code version.
- E103 có thể dùng dữ liệu ít hơn, chạy bằng thao tác thủ công hoặc không đi qua cùng nhánh xử lý.

### Bài 2

1. Thời gian tối đa của một execution.
2. Quota Mail/email theo người dùng và khoảng thời gian.
3. Giới hạn executions đồng thời.
4. Quota/rate limit của API hoặc dịch vụ ngoài.
5. Tổng runtime trigger theo quota áp dụng.

Tra Apps Script Quotas for Google Services và tài liệu quota của API tương ứng. Không dùng một phương thức riêng như MailApp.getRemainingDailyQuota() để suy ra mọi quota.

### Bài 3

- write_output **22.000 ms** là phase chậm nhất, read_source **18.000 ms** đứng thứ hai.
- Kiểm tra số lần setValues/clear, kích thước vùng, mở file và số lần gọi dịch vụ.
- Transform chỉ chiếm 1.200 ms; giảm một nửa phase này chỉ tiết kiệm khoảng 600 ms.
- Tổng ba phase = **41.200 ms**, thấp hơn total **43.000 ms** khoảng 1.800 ms. Phần còn lại có thể là khởi tạo, kiểm tra và ghi log ngoài các phase.

### Bài 4

- Hai execution cùng ghi một output có thể ghi đè, trùng dữ liệu hoặc cập nhật batch khác nhau.
- Job 8 phút dài hơn chu kỳ 5 phút nên lần tiếp theo có thể bắt đầu khi lần trước chưa kết thúc.
- Dùng LockService và điều chỉnh lịch/batch; thêm runId/batchId và ghi log.
- Nếu bỏ qua vì lock bận, ghi **SKIPPED / RETRY_REQUIRED** hoặc trạng thái tương ứng, không ghi SUCCESS/UPDATED.

### Bài 5

- Gọi dịch vụ trong vòng lặp tạo nhiều lần trao đổi với Sheets và làm tăng thời gian.
- Đọc cả vùng một lần bằng getValues(), lọc trong mảng JavaScript, ghi mảng kết quả bằng một lần setValues().
- Chỉ clear vùng output chuyên dụng do script sở hữu; không xóa sheet có dữ liệu thủ công.
- Kiểm tra Status và SaleID giữ đúng định nghĩa KPI, tránh CANCELLED hoặc dòng thiếu khóa lọt vào output.

### Bài 6

- 25.000 dòng / 1.000 = **25 batch**.
- Checkpoint tối thiểu: source next row, destination next row, batchId/source snapshot và trạng thái job.
- Lưu checkpoint sau khi ghi thành công để không bỏ qua batch chưa được ghi.
- Nếu ghi thành công nhưng checkpoint chưa cập nhật, lần chạy lại nên ghi đè đúng vùng đích của batch đó hoặc dùng khóa idempotency; không append mù.
- Nếu nguồn thay đổi, các batch có thể đọc hai phiên bản dữ liệu. Nên khóa snapshot hoặc chụp source version/watermark trước khi bắt đầu.

### Bài 7

- 4 × 24 = **96 executions/ngày**.
- 96 × 3 = **288 phút runtime/ngày**.
- Nếu quota tính theo người dùng, các trigger/job khác của cùng người tạo có thể cùng tiêu thụ hạn mức.
- Tra **Quotas for Google Services** của Apps Script và quota dịch vụ/API được gọi; ghi ngày kiểm tra và loại tài khoản.

### Bài 8

Không PASS vì outputRows = 0 và coverage chưa đạt kỳ cần báo cáo. Kiểm tra lần lượt nguồn, quyền, batchId, inputRows, điều kiện lọc, log phase, vùng ghi, chart range và metadata. Có thể là **PROVISIONAL** nếu được phép công bố sơ bộ; nếu KPI trọng yếu không có dữ liệu đủ kỳ thì **BLOCK**. Bổ sung inputRows, outputRows, sourceCoveredThrough, sourceBatchId, runId, codeVersion và phaseMetrics.

### Bài 9

- HTTP 503 có thể được retry giới hạn nếu thao tác an toàn và lỗi mang tính tạm thời.
- Quota theo ngày chưa được cấp lại chỉ vì chờ vài giây; retry liên tục chỉ tiêu thụ thêm thời gian execution.
- Gửi email, tạo file, append bản ghi hoặc gọi API tạo giao dịch cần idempotency key hoặc kiểm tra trạng thái trước khi chạy lại.
- Giới hạn retry tránh vòng lặp vô hạn; jitter giảm khả năng nhiều executions cùng retry tại một thời điểm.

### Bài 10

Bảng có thể gồm **runId, jobName, triggerType, startedAt, durationMs, outcome, inputRows, outputRows, sourceBatchId, sourceCoveredThrough, codeVersion, errorClass**. Theo dõi **duration p95** và **failure rate** để phát hiện chậm/lỗi; theo dõi **input/output rows** và **source coverage** để phát hiện thiếu dữ liệu.

**Ghi nhớ:** Theo dõi Apps Script cần kết hợp **Executions, log có cấu trúc, số đo từng phase và kiểm soát dữ liệu đầu ra**. Hạn mức một execution, quota tổng hợp theo dịch vụ/người dùng và giới hạn đồng thời là các vấn đề khác nhau. Hãy đo trước khi tối ưu, đọc/ghi theo lô, dùng lock và checkpoint cho job dài, retry có giới hạn cho lỗi tạm thời, và tra quota chính thức theo loại tài khoản. Một execution Completed chỉ xác nhận lần chạy kết thúc; báo cáo BI chỉ được phát hành khi dữ liệu đủ kỳ và tổng kiểm soát đã đạt.








