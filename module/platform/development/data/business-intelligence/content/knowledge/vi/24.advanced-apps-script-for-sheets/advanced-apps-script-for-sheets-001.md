# Chọn khi nào dùng công thức, macro hoặc Apps Script để tự động hóa bảng tính

## 1. Không phải việc lặp lại nào cũng cần viết script

Một nhóm BI nhận dữ liệu đơn hàng mỗi sáng. Người phụ trách phải chuẩn hóa cột tháng, tính doanh thu PAID, làm mới bảng tổng hợp, định dạng biểu đồ, kiểm tra mã đơn trùng và chuẩn bị báo cáo cho quản lý. Có việc chỉ cần một công thức; có việc có thể ghi macro một lần rồi chạy lại; có việc cần Apps Script để đọc nhiều sheet, kiểm tra dữ liệu và tạo nhật ký tự động.

Nếu chọn sai công cụ, workbook có thể trở nên khó bảo trì. Một công thức dài có thể bị sao chép sai qua hàng trăm dòng; macro ghi lại thao tác giao diện có thể hỏng khi bố cục thay đổi; một script lớn có thể biến phép tính đơn giản thành quy trình khó cấp quyền, khó kiểm tra và khó bàn giao.

Trong chương **Apps Script nâng cao cho Sheets** của module **BUSINESS_INTELLIGENCE**, mục tiêu là chọn đúng mức tự động hóa cho từng công việc. Công thức, macro và Apps Script không loại trừ nhau:

- **Công thức** phù hợp với phép tính gắn trực tiếp vào dữ liệu và cần cập nhật theo đầu vào.
- **Macro** phù hợp với chuỗi thao tác lặp lại do người dùng thực hiện trên giao diện Google Sheets.
- **Apps Script** phù hợp với quy trình nhiều bước, nhiều sheet, kiểm tra dữ liệu, menu tùy chỉnh, trigger hoặc tích hợp dịch vụ.

Sau bài học, bạn có thể xác định tiêu chí lựa chọn, thiết kế một quy trình kết hợp ba công cụ, tạo menu Apps Script để kiểm tra bảng dữ liệu, hiểu quyền và trigger, rồi kiểm thử trước khi đưa tự động hóa vào báo cáo vận hành.

## 2. Ba cách tự động hóa khác nhau ở điểm nào?

| Tiêu chí | Công thức Google Sheets | Macro | Apps Script |
|---|---|---|---|
| **Cách tạo** | Nhập hàm vào ô hoặc vùng công thức | Ghi lại chuỗi thao tác hoặc dùng macro đã có | Viết JavaScript trong trình soạn thảo Apps Script |
| **Kích hoạt** | Tự tính lại khi đầu vào/điều kiện thay đổi | Người dùng chạy macro từ menu/phím tắt | Người dùng chạy hàm, menu tùy chỉnh hoặc trigger |
| **Phạm vi mạnh** | Tính toán theo từng dòng, tổng hợp và biến đổi dữ liệu | Lặp lại thao tác giao diện có trình tự ổn định | Điều phối nhiều bước, nhiều sheet, kiểm tra, log và tích hợp |
| **Khả năng đọc** | Dễ xem ngay trong ô, nhưng công thức dài có thể khó hiểu | Bước ghi lại có thể không thể hiện rõ logic nghiệp vụ | Có thể đặt tên hàm, chia module và ghi chú rõ |
| **Bảo trì** | Cần quản lý vùng công thức, tham chiếu và kiểu dữ liệu | Dễ lệch khi bố cục hoặc vị trí ô thay đổi | Cần quản lý mã, quyền, trigger và kiểm thử |
| **Quyền truy cập** | Theo quyền của spreadsheet và dữ liệu | Macro chạy trong ngữ cảnh Apps Script của file | Có thể yêu cầu cấp quyền khi truy cập dịch vụ hoặc dữ liệu |
| **Ví dụ BI** | Tạo YearMonth, tính doanh thu PAID bằng SUMIFS | Định dạng báo cáo, cố định hàng tiêu đề, sắp xếp vùng hiển thị | Kiểm tra khóa trùng, ghi danh sách ngoại lệ, tạo báo cáo kiểm soát |

**Macro của Google Sheets được triển khai bằng Apps Script.** Khi ghi macro, Sheets tạo một hàm trong dự án Apps Script gắn với spreadsheet. Điểm khác biệt chủ yếu là cách tạo và mục đích sử dụng: macro ghi lại thao tác để phát lại; Apps Script cho phép chủ động thiết kế logic, điều kiện, vòng lặp, trigger và tương tác với dịch vụ.

Không nên xem công cụ nào là “cao cấp nhất” cho mọi tình huống. Hãy chọn theo **logic, tần suất, độ ổn định của giao diện, yêu cầu quyền và khả năng kiểm thử**.

## 3. Dữ liệu BI dùng xuyên suốt bài học

Tạo Google Sheets spreadsheet với sheet tên **Data** và các cột sau:

`OrderDate | OrderID | Region | Channel | RevenueVND | Status`

Nhập 12 dòng dữ liệu giả định. Ngày là kiểu Date thật, doanh thu là Number theo VND, mã đơn/vùng/kênh/trạng thái là Text. Mỗi dòng là **một đơn hàng duy nhất**; ví dụ không có nhiều dòng sản phẩm trên cùng OrderID. Múi giờ nghiệp vụ là **Asia/Ho_Chi_Minh**.

| OrderDate | OrderID | Region | Channel | RevenueVND | Status |
|---|---|---|---|---:|---|
| 2026-06-01 | O101 | BAC | WEB | 1.200.000 | PAID |
| 2026-06-01 | O102 | BAC | QUAY | 800.000 | PAID |
| 2026-06-02 | O103 | NAM | WEB | 1.000.000 | PAID |
| 2026-06-02 | O104 | NAM | QUAY | 600.000 | PAID |
| 2026-06-03 | O105 | BAC | WEB | 900.000 | PAID |
| 2026-06-03 | O106 | BAC | QUAY | 700.000 | PAID |
| 2026-06-04 | O107 | NAM | WEB | 1.400.000 | PAID |
| 2026-06-04 | O108 | NAM | QUAY | 400.000 | PAID |
| 2026-07-01 | O109 | BAC | WEB | 500.000 | PAID |
| 2026-07-02 | O110 | NAM | WEB | 1.100.000 | PAID |
| 2026-07-02 | O111 | BAC | QUAY | 300.000 | CANCELLED |
| 2026-07-03 | O112 | NAM | QUAY | 200.000 | PENDING |

Trong bài, doanh thu báo cáo **chỉ tính PAID**; CANCELLED và PENDING được giữ lại để kiểm soát trạng thái. Tổng mọi trạng thái là **9.100.000 VND**, doanh thu PAID là **8.600.000 VND**. Theo vùng, BAC = **4.100.000**, NAM = **4.500.000**; theo kênh, WEB = **6.100.000**, QUAY = **2.500.000 VND**.

Các kết quả này là mốc để kiểm tra tự động hóa. Không cộng dữ liệu sau khi thêm giao dịch vào các con số gốc trừ khi bài tập yêu cầu kịch bản đó.

## 4. Khi nào nên dùng công thức?

Dùng công thức khi kết quả là **một phép biến đổi hoặc tổng hợp trực tiếp từ dữ liệu**, có thể mô tả bằng điều kiện rõ ràng và cần cập nhật khi dữ liệu thay đổi. Ví dụ:

- Tạo nhãn tháng từ ngày giao dịch.
- Tính doanh thu chỉ với trạng thái PAID.
- Đếm số đơn theo vùng/kênh.
- Kiểm tra mã trống hoặc đánh dấu trạng thái theo từng dòng.
- Tổng hợp dữ liệu theo tiêu chí bằng SUMIFS, COUNTIFS, FILTER hoặc QUERY.

### 4.1. Ví dụ tạo YearMonth bằng ARRAYFORMULA

Đặt tiêu đề **G1 = YearMonth**, tại G2 nhập:

~~~gs
=ARRAYFORMULA(IF(A2:A="","",TEXT(A2:A,"yyyy-mm")))
~~~

Kết quả hiện tại là `2026-06` cho tám dòng đầu và `2026-07` cho bốn dòng cuối. Khi thêm giao dịch có ngày hợp lệ vào cột A, công thức tự tạo nhãn tháng cho dòng mới, miễn là vùng bên dưới G2 không có dữ liệu cản trở.

### 4.2. Ví dụ tính doanh thu PAID

Trên sheet **Control**, tại B2:

~~~gs
=SUMIFS(Data!E2:E,Data!F2:F,"PAID")
~~~

Kết quả là **8.600.000 VND**. Đây là tổng PAID toàn nguồn, không phụ thuộc slicer của PivotTable. Nếu cần tính theo vùng, thêm điều kiện:

~~~gs
=SUMIFS(Data!E2:E,Data!C2:C,"BAC",Data!F2:F,"PAID")
~~~

Kết quả BAC là **4.100.000 VND**.

### 4.3. Dấu hiệu nên giữ logic ở công thức

- Người xem cần nhìn được phép tính ngay trong sheet.
- Mỗi hàng có cùng một quy tắc biến đổi.
- Kết quả cần cập nhật ngay khi người dùng sửa đầu vào.
- Không cần tạo thêm file, gửi thông báo, chạy lịch hoặc điều phối nhiều bước.
- Logic có thể kiểm tra bằng vài dòng mẫu và tổng đối soát.

Không cần viết Apps Script chỉ để thay `=E2*F2` bằng một hàm JavaScript. Công thức thường dễ xem, dễ sao chép, dễ đối chiếu và không yêu cầu cấp quyền script.

### 4.4. Khi công thức bắt đầu trở nên khó bảo trì

Nếu công thức lồng nhiều điều kiện, lặp cùng một phép tính ở nhiều sheet, hoặc phải kiểm tra trạng thái ở nhiều bảng, hãy cân nhắc tách thành các cột kiểm tra, dùng named function nếu phù hợp, hoặc chuyển phần điều phối sang Apps Script. Tuy nhiên, **không chuyển chỉ vì công thức dài**: trước hết xác định logic có thực sự cần thao tác ngoài phạm vi tính toán của spreadsheet không.

## 5. Khi nào nên dùng macro?

Macro phù hợp khi người dùng thường xuyên thực hiện **một chuỗi thao tác giao diện giống nhau** và dữ liệu có bố cục ổn định. Ví dụ:

- Chọn vùng báo cáo, đặt định dạng số VND, in đậm hàng tiêu đề.
- Cố định hàng đầu, đổi độ rộng cột, căn chỉnh và áp dụng màu nền.
- Sắp xếp một vùng theo thứ tự đã định.
- Tạo một bố cục trình bày lặp lại trước khi xuất bản báo cáo.

### 5.1. Ghi macro trong Google Sheets

1. Mở spreadsheet và chuẩn bị một bản sao thử nghiệm.
2. Chọn **Extensions → Macros → Record macro**.
3. Chọn loại tham chiếu **absolute references** hoặc **relative references** tùy mục đích. Absolute giữ địa chỉ thao tác; relative áp dụng thao tác tương đối với vùng/ô đang chọn theo cách macro ghi nhận.
4. Thực hiện các thao tác giao diện cần lặp, chẳng hạn định dạng hàng tiêu đề và cột doanh thu.
5. Chọn **Save**, đặt tên macro và nếu cần gán phím tắt theo lựa chọn của Sheets.
6. Chạy macro từ **Extensions → Macros** và so sánh kết quả với bố cục kỳ vọng.
7. Nếu cần điều chỉnh logic, mở **Extensions → Apps Script** để xem và sửa hàm do macro tạo ra.

Tên menu hoặc tùy chọn có thể thay đổi theo giao diện. Macro được lưu trong dự án Apps Script gắn với spreadsheet, vì vậy người quản lý file cần kiểm soát cả mã nguồn macro.

### 5.2. Ví dụ một macro hợp lý

Giả sử mỗi sáng, nhân viên cần trình bày sheet **Dashboard** theo cùng một mẫu: chọn vùng A1:G20, in đậm hàng 1, đặt định dạng doanh thu VND, cố định hàng tiêu đề và điều chỉnh độ rộng cột. Nếu thao tác luôn diễn ra trên cùng bố cục, macro ghi lại có thể tiết kiệm thời gian.

Macro thích hợp vì công việc chủ yếu là **phát lại thao tác định dạng**. Nếu dữ liệu đổi cấu trúc, cột doanh thu chuyển từ E sang F hoặc PivotTable tăng số hàng, macro dùng địa chỉ tuyệt đối có thể định dạng sai vùng. Cần kiểm thử trên bản sao và xem lại mã sau khi thay đổi layout.

### 5.3. Khi nào không nên dùng macro?

- Phải đọc và xác thực nhiều nguồn dữ liệu trước khi thực hiện.
- Cần rẽ nhánh theo điều kiện nghiệp vụ hoặc xử lý hàng nghìn bản ghi.
- Cần chạy theo lịch hoặc khi có sự kiện.
- Cần ghi log chi tiết, gửi cảnh báo hoặc tương tác API.
- Bố cục thay đổi thường xuyên khiến các thao tác ghi lại không còn đúng.

Macro vẫn có thể chỉnh sửa bằng Apps Script, nhưng nếu logic phụ thuộc dữ liệu và điều kiện, nên thiết kế một hàm có tên rõ thay vì dựa vào chuỗi thao tác giao diện.

## 6. Khi nào nên dùng Apps Script?

Apps Script là môi trường JavaScript do Google cung cấp để mở rộng Sheets và các dịch vụ Google Workspace. Dùng Apps Script khi công việc cần **điều phối hoặc hành động** vượt quá phép tính trong ô:

- Đọc nhiều sheet, kiểm tra header/kiểu dữ liệu/khóa trùng và tạo danh sách ngoại lệ.
- Tạo menu riêng để nhân viên chạy một quy trình kiểm soát.
- Ghi nhật ký lần chạy, người chạy, thời điểm và số dòng được kiểm tra.
- Tạo báo cáo định kỳ bằng trigger đã cài đặt.
- Kết nối dịch vụ Google hoặc API bên ngoài sau khi đánh giá quyền và chính sách dữ liệu.
- Tạo, sao chép hoặc định dạng nhiều sheet theo một quy tắc chung.

Apps Script không tự làm một chỉ số trở nên đúng. Nếu định nghĩa doanh thu PAID sai hoặc dữ liệu nguồn có bản ghi trùng, script chỉ tự động hóa sai lệch nhanh hơn. Hãy chuẩn hóa **quy tắc nghiệp vụ và tiêu chí kiểm thử** trước khi viết mã.

### 6.1. Mở dự án Apps Script

Với script gắn với spreadsheet (*container-bound script*):

1. Mở file Google Sheets.
2. Chọn **Extensions → Apps Script**.
3. Đặt tên dự án theo mục đích, ví dụ `BI Data Audit`.
4. Viết hàm có trách nhiệm rõ ràng, đặt tên dễ hiểu và thêm chú thích về nguồn/đầu ra.
5. Lưu mã, chạy thử một hàm từ trình soạn thảo hoặc dùng menu tùy chỉnh.
6. Cấp quyền theo yêu cầu thực tế; kiểm tra tài khoản nào đã cấp quyền và dữ liệu nào script có thể truy cập.

Script gắn với file có thể sử dụng spreadsheet hiện hành qua `SpreadsheetApp.getActiveSpreadsheet()`. Với dự án độc lập (*standalone script*), không có cùng ngữ cảnh file đang mở; cần xác định spreadsheet đích một cách rõ ràng và quản lý quyền truy cập tương ứng.

## 7. Ví dụ Apps Script: tạo menu và kiểm tra dữ liệu nguồn

Giả sử nhóm muốn mỗi sáng kiểm tra sheet **Data** trước khi tạo báo cáo. Quy trình cần:

1. Xác nhận có đủ cột OrderDate, OrderID, Region, RevenueVND và Status.
2. Phát hiện OrderID trống hoặc trùng.
3. Phát hiện ngày không phải Date, doanh thu không phải số hoặc âm, vùng trống và trạng thái không nằm trong danh sách cho phép.
4. Ghi kết quả vào sheet **Audit**, giữ nguyên sheet Data.

Với dữ liệu mẫu, mỗi OrderID là duy nhất. Nếu bảng thực tế có grain **một dòng sản phẩm**, không được coi OrderID lặp là lỗi; khi đó hãy kiểm tra khóa ghép OrderID + LineID hoặc khóa dòng giao dịch.

### 7.1. Mã mẫu

Mở Extensions → Apps Script và thay nội dung file mã bằng đoạn sau trong một dự án thử nghiệm:

~~~javascript
/** @OnlyCurrentDoc */

function onOpen(e) {
  SpreadsheetApp.getUi()
    .createMenu('BI tools')
    .addItem('Kiểm tra dữ liệu', 'auditSales')
    .addToUi();
}

function auditSales() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const source = ss.getSheetByName('Data');

  if (!source) {
    throw new Error('Không tìm thấy sheet Data.');
  }

  const values = source.getDataRange().getValues();
  if (values.length < 2) {
    throw new Error('Sheet Data chưa có dòng giao dịch.');
  }

  const headers = values[0].map(value => String(value).trim());
  const required = [
    'OrderDate',
    'OrderID',
    'Region',
    'RevenueVND',
    'Status'
  ];
  const col = {};

  headers.forEach((name, index) => {
    if (!(name in col)) col[name] = index;
  });

  const missing = required.filter(name => !(name in col));
  if (missing.length > 0) {
    throw new Error('Thiếu cột: ' + missing.join(', '));
  }

  const allowedStatus = new Set([
    'PAID',
    'CANCELLED',
    'PENDING'
  ]);
  const seenOrderIds = new Map();
  const output = [
    ['SourceRow', 'OrderID', 'Issue', 'Details']
  ];

  for (let i = 1; i < values.length; i++) {
    const row = values[i];
    const isEmpty = row.every(
      value => value === '' || value === null
    );
    if (isEmpty) continue;

    const sourceRow = i + 1;
    const orderId = String(row[col.OrderID] ?? '').trim();
    const orderDate = row[col.OrderDate];
    const region = String(row[col.Region] ?? '').trim();
    const revenue = row[col.RevenueVND];
    const status = String(row[col.Status] ?? '')
      .trim()
      .toUpperCase();

    if (!orderId) {
      output.push([
        sourceRow,
        '',
        'MISSING_ORDER_ID',
        'OrderID đang trống.'
      ]);
    } else if (seenOrderIds.has(orderId)) {
      output.push([
        sourceRow,
        orderId,
        'DUPLICATE_ORDER_ID',
        'OrderID đã xuất hiện ở dòng ' +
          seenOrderIds.get(orderId) + '.'
      ]);
    } else {
      seenOrderIds.set(orderId, sourceRow);
    }

    const validDate =
      orderDate instanceof Date &&
      !Number.isNaN(orderDate.getTime());
    if (!validDate) {
      output.push([
        sourceRow,
        orderId,
        'INVALID_ORDER_DATE',
        'OrderDate không phải giá trị Date hợp lệ.'
      ]);
    }

    if (!region) {
      output.push([
        sourceRow,
        orderId,
        'MISSING_REGION',
        'Region đang trống.'
      ]);
    }

    if (typeof revenue !== 'number' ||
        !Number.isFinite(revenue)) {
      output.push([
        sourceRow,
        orderId,
        'INVALID_REVENUE_TYPE',
        'RevenueVND phải là số.'
      ]);
    } else if (revenue < 0) {
      output.push([
        sourceRow,
        orderId,
        'NEGATIVE_REVENUE',
        'Xác minh chính sách hoàn tiền/điều chỉnh.'
      ]);
    }

    if (!allowedStatus.has(status)) {
      output.push([
        sourceRow,
        orderId,
        'UNKNOWN_STATUS',
        'Status không thuộc danh sách cho phép.'
      ]);
    }
  }

  if (output.length === 1) {
    output.push([
      '',
      '',
      'OK',
      'Không phát hiện ngoại lệ theo các quy tắc hiện tại.'
    ]);
  }

  // Sheet Audit dành riêng cho kết quả do script tạo.
  const audit =
    ss.getSheetByName('Audit') || ss.insertSheet('Audit');
  audit.clearContents();
  audit.getRange(
    1, 1, output.length, output[0].length
  ).setValues(output);
  audit.setFrozenRows(1);
  audit.autoResizeColumns(1, 4);

  const issueCount = output.length - 1;
  ss.toast(
    'Đã kiểm tra ' + (values.length - 1) +
      ' dòng; số kết quả kiểm tra: ' + issueCount,
    'BI tools',
    5
  );
}
~~~

### 7.2. Cách chạy và đọc kết quả

1. Lưu dự án Apps Script.
2. Quay lại spreadsheet và tải lại trang để trigger `onOpen` tạo menu **BI tools**.
3. Chọn **BI tools → Kiểm tra dữ liệu**.
4. Ở lần chạy đầu, Google có thể yêu cầu xem xét và cấp quyền. Đọc kỹ phạm vi quyền và xác nhận đúng tài khoản/dự án trước khi tiếp tục.
5. Script tạo hoặc làm mới sheet **Audit** với các cột SourceRow, OrderID, Issue và Details.
6. Mỗi ngoại lệ là một dòng riêng; dữ liệu nguồn ở sheet Data không bị sửa.

Trong 12 dòng mẫu, script không nên phát hiện lỗi nếu các cột được nhập đúng kiểu và OrderID duy nhất. Nếu nhập thêm một dòng có OrderID O101, Audit phải ghi **DUPLICATE_ORDER_ID**. Nếu RevenueVND là chuỗi text, phải có **INVALID_REVENUE_TYPE**.

**Phạm vi ghi:** hàm xóa nội dung sheet Audit trước khi ghi kết quả mới. Vì vậy, chỉ dùng một sheet Audit dành riêng cho báo cáo do script tạo; không đặt ghi chú hoặc dữ liệu thủ công khác trong sheet đó. Nếu tổ chức cần lưu lịch sử qua nhiều lần chạy, hãy thiết kế bảng log append-only có RunID/RunAt và quy tắc lưu trữ riêng, không dùng thao tác xóa này.

**Giới hạn grain:** mã mẫu giả định một dòng cho một OrderID. Nếu nguồn là một dòng cho mỗi sản phẩm trong đơn, phải thay kiểm tra trùng bằng khóa dòng, ví dụ OrderID + LineID; nếu không, script sẽ đánh dấu nhầm các dòng hợp lệ.

## 8. Thiết kế script an toàn và dễ bảo trì

Một Apps Script phục vụ BI nên có hợp đồng rõ ràng:

| Thành phần | Cần định nghĩa |
|---|---|
| **Input** | Sheet nào, header nào, grain nào, kiểu dữ liệu nào, timezone nào. |
| **Validation** | Quy tắc khóa, ngày, tiền, trạng thái, giá trị thiếu và ngoại lệ được chấp nhận. |
| **Output** | Ghi vào sheet nào, cột nào, có ghi đè hay lưu lịch sử, ai sở hữu output. |
| **Failure** | Khi thiếu sheet/header/quyền, dừng ra sao và ghi lỗi ở đâu. |
| **Run context** | Ai chạy, chạy thủ công hay trigger, snapshot dữ liệu nào. |
| **Access** | Chỉ yêu cầu phạm vi quyền cần thiết; xác định dữ liệu có thể đọc/ghi. |
| **Test** | Dữ liệu mẫu, số dòng kỳ vọng, kết quả chuẩn và ca lỗi. |

### 8.1. Đọc và ghi theo lô

Đối với dữ liệu nhiều dòng, tránh gọi `getValue()` và `setValue()` bên trong vòng lặp cho từng ô. Thay vào đó:

1. Dùng `getValues()` để đọc một vùng thành mảng hai chiều.
2. Xử lý trong bộ nhớ JavaScript.
3. Gom kết quả vào mảng có cùng kích thước.
4. Dùng `setValues()` một lần cho vùng đầu ra.

Cách này giảm số lần gọi dịch vụ Spreadsheet, thường nhanh và ổn định hơn. Luôn kiểm tra kích thước mảng đầu ra khớp với số hàng/cột của `getRange()` trước khi ghi.

### 8.2. Làm cho thao tác có thể chạy lại

Một thao tác kiểm tra hoặc tạo báo cáo nên có hành vi rõ khi chạy lần hai:

- **Idempotent:** chạy lại không nhân đôi báo cáo hoặc tạo thêm sheet không cần thiết.
- **Có phạm vi:** chỉ đọc Data và ghi Audit như hợp đồng.
- **Có thể đối soát:** số dòng đọc, số dòng hợp lệ, số ngoại lệ và thời điểm chạy được ghi lại.
- **Có thể phục hồi:** nếu lỗi giữa chừng, người vận hành biết phần nào đã hoàn thành và có thể chạy lại.
- **Không tự sửa nguồn:** kiểm tra dữ liệu và sửa dữ liệu là hai bước có chủ sở hữu khác nhau.

Nếu nhiều trigger có thể cùng ghi một vùng, cân nhắc dùng `LockService` để tránh hai lần chạy đồng thời ghi đè kết quả của nhau. Không thêm lock chỉ để trang trí; dùng khi có nguy cơ cạnh tranh tài nguyên thực tế.

## 9. Trigger: chạy khi mở, khi sửa hay theo lịch?

Trigger là cơ chế gọi Apps Script theo một sự kiện hoặc lịch. Cần phân biệt **simple trigger** và **installable trigger**:

| Loại | Ví dụ | Đặc điểm |
|---|---|---|
| **Simple trigger** | `onOpen(e)`, `onEdit(e)` | Được Google gọi theo sự kiện đơn giản; có giới hạn quyền, thời gian chạy và dịch vụ sử dụng. |
| **Installable trigger** | Trigger mở/sửa có cài đặt, time-driven trigger | Người dùng tạo trigger và cấp quyền; trigger chạy bằng quyền của tài khoản đã tạo trigger. |
| **Time-driven trigger** | Chạy kiểm tra mỗi ngày | Hữu ích cho quy trình định kỳ; thời điểm chạy có thể nằm trong khung giờ, không nên hứa đúng từng phút. |

### 9.1. Simple trigger onOpen

Trong ví dụ, `onOpen(e)` chỉ tạo menu. Đây là tác vụ giao diện phù hợp với simple trigger; không cần gọi dịch vụ bên ngoài hoặc đọc/ghi dữ liệu để tạo menu.

Simple trigger có giới hạn thời gian thực thi (thường tối đa 30 giây) và không được sử dụng những dịch vụ cần cấp quyền. Trigger đơn giản không chạy khi file chỉ được mở ở chế độ xem/bình luận. Hãy xem tài liệu Apps Script hiện hành trước khi thiết kế một quy trình phụ thuộc vào trigger.

### 9.2. Simple trigger onEdit

`onEdit(e)` chạy khi người dùng thay đổi giá trị trên spreadsheet. Đối tượng sự kiện `e` cung cấp phạm vi đã sửa; có thể kiểm tra sheet, hàng và cột trước khi xử lý. Tuy nhiên:

- Thay đổi được thực hiện bằng script hoặc API **không kích hoạt onEdit**.
- Một thao tác dán nhiều ô có thể tạo sự kiện với một vùng, không nên giả định chỉ một ô thay đổi.
- Không chạy một quy trình nặng cho mọi lần sửa; lọc đúng sheet/cột và thoát sớm khi không liên quan.
- Simple trigger bị giới hạn quyền và thời gian; nếu cần dịch vụ được cấp quyền hoặc quy trình dài, cân nhắc installable trigger hay menu chạy thủ công.

### 9.3. Installable time-driven trigger

Nếu nhóm cần kiểm tra mỗi sáng, có thể cài trigger theo lịch. Ví dụ dưới đây kiểm tra xem trigger cho `auditSales` đã tồn tại hay chưa trước khi tạo:

~~~javascript
function createDailyAuditTrigger() {
  const exists = ScriptApp.getProjectTriggers().some(
    trigger =>
      trigger.getHandlerFunction() === 'auditSales' &&
      trigger.getEventType() === ScriptApp.EventType.CLOCK
  );

  if (!exists) {
    ScriptApp.newTrigger('auditSales')
      .timeBased()
      .everyDays(1)
      .atHour(7)
      .create();
  }
}
~~~

Chạy `createDailyAuditTrigger` một lần từ trình soạn thảo, xem lại yêu cầu cấp quyền và xác nhận lịch. `atHour(7)` chọn khung giờ chạy theo cấu hình múi giờ của dự án, không cam kết trigger chạy đúng 07:00:00. Kiểm tra timezone dự án và timezone spreadsheet nhất quán với quy tắc báo cáo Việt Nam.

Trigger cài đặt chạy bằng **tài khoản người tạo trigger**. Nếu nhân viên nghỉ việc, mất quyền truy cập nguồn hoặc tài khoản bị thu hồi, quy trình có thể ngừng chạy. Tổ chức cần tài khoản sở hữu phù hợp, người dự phòng và quy trình bàn giao trigger.

## 10. Quyền truy cập, bảo mật và dữ liệu BI

Apps Script có thể yêu cầu quyền truy cập spreadsheet, Drive, Gmail, Calendar hoặc dịch vụ khác tùy mã được viết. Trước khi cấp quyền:

- Đọc danh sách quyền mà Google hiển thị và kiểm tra dự án có đúng nguồn gốc.
- Chỉ yêu cầu phạm vi dịch vụ cần thiết; không dùng quyền rộng nếu chỉ cần đọc/ghi spreadsheet hiện tại.
- Xác định script chạy theo tài khoản ai và dữ liệu nào tài khoản đó có thể truy cập.
- Không ghi token, mật khẩu, API key hoặc thông tin đăng nhập vào ô, mã nguồn chia sẻ rộng hoặc log.
- Không gửi dữ liệu khách hàng ra API bên ngoài nếu chưa có mục đích, quyền và phê duyệt phù hợp.
- Tách dữ liệu chi tiết khỏi bảng tổng hợp nếu người nhận chỉ cần KPI; bảo vệ file và quyền chia sẻ ở cấp nguồn.

Chú thích `@OnlyCurrentDoc` trong ví dụ yêu cầu phạm vi truy cập giới hạn ở tài liệu hiện tại khi phù hợp với mã. Nó không thay thế việc đọc màn hình cấp quyền và kiểm tra hành vi của script.

### 10.1. Quản lý mã và phiên bản

- Dùng tên hàm phản ánh hành động: `auditSales`, `buildMonthlyReport`, `refreshControlSheet`.
- Tách hàm đọc nguồn, kiểm tra, tạo output và ghi log khi logic lớn lên.
- Ghi chú đầu vào/đầu ra, grain và giả định nghiệp vụ.
- Giữ bản thử nghiệm tách khỏi workbook sản xuất; kiểm tra trên bản sao trước khi phát hành.
- Dùng lịch sử phiên bản của Apps Script hoặc hệ thống quản lý mã phù hợp khi dự án cần review và rollback.
- Hạn chế nhiều người cùng sửa script trong giờ chạy; xác định người sở hữu và quy trình review.

**Không coi ẩn sheet hoặc đặt slicer là bảo mật.** Nếu người dùng có quyền đọc file, họ có thể truy cập dữ liệu ở những vùng khác tùy quyền và cấu trúc workbook. Phân quyền phải được thiết kế tại nguồn và nơi chia sẻ.

## 11. Giới hạn thực thi và hiệu năng

Apps Script có giới hạn về thời gian chạy, số lần gọi dịch vụ, trigger, gửi email, truy cập dịch vụ và hạn mức theo loại tài khoản. Hạn mức có thể thay đổi và khác nhau giữa tài khoản cá nhân, Workspace hoặc loại dịch vụ. **Không hard-code một con số quota cũ vào quy trình**; trước khi triển khai, tra bảng quota Apps Script hiện hành và thử với kích thước dữ liệu thực tế.

Các nguyên tắc hiệu năng:

1. **Đọc theo lô:** lấy một vùng lớn bằng `getValues()` thay vì đọc từng ô.
2. **Tính trong bộ nhớ:** dùng mảng, Map và Set cho tra cứu/đếm trùng; không gọi Spreadsheet service lặp lại trong mỗi vòng.
3. **Ghi theo lô:** chuẩn bị mảng output rồi `setValues()` một lần.
4. **Giới hạn vùng:** không dùng `getDataRange()` trên sheet có hàng/cột định dạng thừa hàng triệu ô nếu chỉ cần một bảng xác định; cân nhắc `getLastRow()` và `getLastColumn()`.
5. **Giảm trigger thừa:** không chạy kiểm tra nặng sau mỗi lần sửa một ô nếu chỉ cần kiểm tra theo lịch hoặc khi người dùng bấm menu.
6. **Ghi log có chọn lọc:** lưu mã lỗi, thời gian và số dòng; không ghi toàn bộ dữ liệu nhạy cảm vào log.
7. **Thiết kế tiếp tục:** với tác vụ quá dài, chia batch có checkpoint và kiểm soát lần chạy tiếp theo, thay vì vượt giới hạn thực thi.

Nếu tác vụ chỉ tính một cột từ các cột khác, công thức mảng có thể đơn giản và ít tốn công vận hành hơn Apps Script. Nếu tác vụ cần xử lý hàng chục nghìn dòng, đo thời gian thực tế và đánh giá Power Query, BigQuery hoặc công cụ ETL thay vì mặc định Apps Script là đủ.

## 12. Kết hợp công thức, macro và Apps Script trong cùng một quy trình

Một thiết kế hợp lý thường phân vai:

~~~mermaid
flowchart TD
    A["Nhập dữ liệu đơn hàng vào Data"] --> B["Công thức: YearMonth và KPI kiểm soát"]
    B --> C["PivotTable / Chart: tổng hợp và trình bày"]
    C --> D["Macro: định dạng báo cáo lặp lại nếu layout ổn định"]
    D --> E["Apps Script: kiểm tra schema, khóa, trạng thái và ghi Audit"]
    E --> F{"Có ngoại lệ hoặc tổng không khớp?"}
    F -->|Có| G["Dừng phát hành, chuyển chủ dữ liệu xử lý"]
    F -->|Không| H["Lưu snapshot, thời điểm và người xác nhận"]
~~~

Ví dụ vận hành mỗi sáng:

- **Công thức** tự tạo YearMonth và tính doanh thu PAID toàn nguồn.
- **PivotTable/chart** tổng hợp doanh thu theo tháng, vùng và kênh.
- **Macro** định dạng khu vực báo cáo theo mẫu đã duyệt nếu thao tác giao diện không thay đổi.
- **Apps Script** kiểm tra thiếu header, OrderID trùng, ngày sai kiểu và trạng thái lạ; ghi ngoại lệ vào Audit.
- **Người phụ trách** xem Audit, xác minh ngoại lệ và phê duyệt snapshot trước khi chia sẻ.

Không nên tự động phát hành chỉ vì script kết thúc mà không ném lỗi. Một script có thể chạy thành công nhưng phát hiện 20 dòng ngoại lệ; quy trình cần **điều kiện chặn phát hành** riêng.

## 13. Chọn công cụ bằng cây quyết định và kiểm thử

~~~mermaid
flowchart TD
    A["Công việc cần lặp lại là gì?"] --> B{"Chủ yếu là tính toán từ dữ liệu?"}
    B -->|Có| C["Ưu tiên công thức"]
    B -->|Không| D{"Chủ yếu là thao tác giao diện ổn định?"}
    D -->|Có| E["Cân nhắc macro"]
    D -->|Không| F{"Cần điều phối nhiều bước, trigger, log hoặc API?"}
    F -->|Có| G["Dùng Apps Script"]
    F -->|Không| H["Thiết kế lại quy trình; không tự động hóa khi lợi ích chưa rõ"]
    C --> I["Đối soát đầu vào và kết quả"]
    E --> I
    G --> J["Kiểm tra quyền, quota và log"]
    J --> I
~~~

### 13.1. Ma trận kiểm thử cho quy trình mẫu

| Test | Hành động | Kết quả mong đợi |
|---|---|---|
| T01 | Tính YearMonth bằng ARRAYFORMULA | 8 dòng đầu là 2026-06, 4 dòng sau là 2026-07. |
| T02 | SUMIFS với Status = PAID | **8.600.000 VND**. |
| T03 | SUMIFS theo BAC + PAID | **4.100.000 VND**. |
| T04 | Ghi macro định dạng Dashboard rồi chạy lại | Định dạng giống mẫu; dữ liệu và tổng không đổi. |
| T05 | Chạy auditSales trên 12 dòng chuẩn | Audit ghi trạng thái OK, không có ngoại lệ. |
| T06 | Thêm dòng có OrderID trùng O101 | Audit phát hiện DUPLICATE_ORDER_ID nếu grain vẫn là một dòng/đơn. |
| T07 | Đổi RevenueVND thành text ở một dòng | Audit phát hiện INVALID_REVENUE_TYPE. |
| T08 | Đổi Status thành UNKNOWN | Audit phát hiện UNKNOWN_STATUS. |
| T09 | Chạy auditSales lần thứ hai trên cùng dữ liệu | Sheet Audit được tạo lại đúng một bộ kết quả, không nhân đôi bản ghi cũ. |
| T10 | Chạy từ menu BI tools | Menu xuất hiện sau khi mở lại file; hàm auditSales chạy được sau khi cấp quyền cần thiết. |
| T11 | Chạy trigger theo lịch trên bản thử | Lần chạy xuất hiện trong lịch sử thực thi; kết quả có timestamp/đầu ra kiểm tra. |
| T12 | Thu hồi quyền hoặc đổi quyền nguồn trong môi trường thử | Quy trình báo lỗi có thể điều tra; không ghi thành trạng thái “OK” giả. |

**T06–T08 là các ca thử riêng trên bản sao**, không cộng dồn các lỗi vào dữ liệu chuẩn. Nếu chạy T06 rồi T07, hãy khôi phục snapshot trước mỗi ca để biết kết quả đến từ thay đổi nào.

### 13.2. Tiêu chí chọn công cụ sau kiểm thử

- Nếu công thức đáp ứng đúng, dễ hiểu và tự cập nhật, giữ công thức.
- Nếu macro lặp thao tác ổn định và không cần điều kiện dữ liệu, dùng macro.
- Nếu cần kiểm tra nhiều điều kiện, ghi ngoại lệ, điều phối sheet hoặc chạy lịch, dùng Apps Script.
- Nếu script đòi quyền rộng, thời gian chạy dài hoặc dữ liệu lớn, xem xét công cụ khác hoặc thiết kế lại quy trình.
- Nếu bất kỳ cách nào không có phép đối soát độc lập, chưa nên tự động phát hành kết quả.

## 14. Bài tập thực hành

Dùng bộ dữ liệu 12 đơn ở mục 3, với một dòng trên mỗi OrderID và doanh thu PAID là **8.600.000 VND**. Spreadsheet có sheet Data, Control và Dashboard. Chưa thêm dòng mới hoặc thay đổi dữ liệu trước khi làm bài.

**Yêu cầu:**

1. Chọn công cụ phù hợp để tạo cột YearMonth tự cập nhật. Viết công thức.
2. Chọn công cụ để tính doanh thu PAID toàn nguồn và theo BAC. Viết hai công thức.
3. Nhóm thường xuyên cần in đậm header, định dạng tiền VND và cố định hàng đầu trên Dashboard. Nên chọn công cụ nào, vì sao?
4. Nhóm muốn có menu “BI tools → Kiểm tra dữ liệu”, kiểm tra OrderID trùng và ghi ngoại lệ sang sheet Audit. Nên chọn công cụ nào, vì sao?
5. Giải thích sự khác nhau giữa macro ghi lại thao tác và Apps Script viết thủ công, dù macro cũng được triển khai bằng Apps Script.
6. Vì sao hàm auditSales trong ví dụ cần xác định grain một dòng/đơn trước khi đánh dấu OrderID lặp?
7. Nếu muốn chạy audit mỗi ngày, nên dùng trigger nào? Nêu hai rủi ro vận hành cần kiểm soát.
8. Một người đề nghị tạo Apps Script chỉ để nhân cột Qty với UnitPrice ở mỗi dòng. Hãy đánh giá và đề xuất cách đơn giản hơn.
9. Sau khi chạy auditSales, sheet Audit bị ghi lại. Điều kiện nào phải đúng để thao tác này an toàn?
10. Nêu ít nhất bốn ca kiểm thử trước khi cho tự động hóa chạy trên workbook sản xuất.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Dùng công thức `=ARRAYFORMULA(IF(A2:A="","",TEXT(A2:A,"yyyy-mm")))` tại G2; nó tự tạo YearMonth theo ngày của từng dòng. |
| 2 | Toàn nguồn: `=SUMIFS(Data!E2:E,Data!F2:F,"PAID")` → **8.600.000**. BAC: `=SUMIFS(Data!E2:E,Data!C2:C,"BAC",Data!F2:F,"PAID")` → **4.100.000 VND**. |
| 3 | Dùng **macro** nếu chuỗi thao tác giao diện cố định và lặp lại. Ghi trên bản sao, kiểm tra relative/absolute references và chạy lại để xác nhận. |
| 4 | Dùng **Apps Script** vì cần kiểm tra nhiều điều kiện, điều phối dữ liệu và ghi kết quả vào sheet Audit. |
| 5 | Macro được ghi từ thao tác giao diện rồi lưu thành hàm trong dự án Apps Script; Apps Script thủ công được thiết kế trực tiếp bằng code, có thể xử lý logic, điều kiện, dữ liệu và trigger rộng hơn. |
| 6 | Trong mẫu này một dòng tương ứng một đơn, nên OrderID phải duy nhất. Nếu grain là dòng sản phẩm, OrderID lặp là hợp lệ và phải kiểm tra khóa dòng hoặc OrderID + LineID. |
| 7 | Dùng **installable time-driven trigger**; kiểm soát tài khoản tạo trigger, quyền truy cập nguồn, timezone, quota, lỗi thực thi và tránh tạo trigger trùng. |
| 8 | Dùng công thức trong cột tính toán hoặc ARRAYFORMULA. Apps Script không cần thiết cho một phép tính từng dòng tự cập nhật. |
| 9 | Sheet Audit phải dành riêng cho output do script quản lý; không chứa ghi chú/dữ liệu thủ công cần giữ. Nếu cần lịch sử, thiết kế log append-only có RunID thay vì xóa nội dung cũ. |
| 10 | Ví dụ: kiểm tra tổng PAID; OrderID trùng; doanh thu text; trạng thái lạ; ngày sai kiểu; chạy lại không nhân bản; kiểm tra quyền và trigger trên bản sao. |

## 15. Ghi nhớ

Chọn công cụ tự động hóa theo bản chất công việc: **công thức** cho phép tính và biến đổi dữ liệu tự cập nhật, **macro** cho chuỗi thao tác giao diện ổn định, **Apps Script** cho quy trình nhiều bước, kiểm tra, menu, trigger và tích hợp. Macro được lưu bằng Apps Script nhưng cách tạo và phạm vi sử dụng khác với một chương trình được thiết kế thủ công. Trước khi chạy tự động, hãy chốt grain, schema, định nghĩa KPI, quyền, đầu ra và các ca kiểm thử; đọc/ghi theo lô, giữ log và thiết kế thao tác có thể chạy lại. Tự động hóa tốt giúp báo cáo cập nhật nhất quán, còn trách nhiệm kiểm tra và phê duyệt số liệu vẫn phải rõ ràng để phục vụ quyết định kinh doanh.
