# Đọc và ghi theo lô bằng getValues và setValues mà vẫn giữ công thức cần thiết

## 1. Vì sao cần đọc và ghi theo lô?

Một bảng Google Sheets có thể chứa hàng nghìn giao dịch, mã sản phẩm, số lượng, giá bán và trạng thái đơn. Khi cần chuẩn hóa mã, tra danh mục hoặc cập nhật trạng thái, cách viết dễ hiểu nhất là duyệt từng dòng rồi gọi dịch vụ Sheets cho từng ô:

~~~javascript
for (let row = 2; row <= lastRow; row++) {
  const code = sheet.getRange(row, 2).getValue();
  const cleanCode = String(code).trim().toUpperCase();
  sheet.getRange(row, 6).setValue(cleanCode);
}
~~~

Với vài dòng, cách này có thể chạy được. Khi có hàng nghìn dòng, script phải gọi dịch vụ Spreadsheet rất nhiều lần. Thời gian thực thi tăng, dễ chạm giới hạn và khó kiểm soát trạng thái nếu giữa chừng có lỗi.

Cách phù hợp hơn:

1. Đọc một vùng chữ nhật bằng **getValues()**.
2. Nhận ma trận hai chiều trong bộ nhớ JavaScript.
3. Kiểm tra, chuẩn hóa, tra cứu và tính toán bằng JavaScript.
4. Ghi cả ma trận kết quả bằng **setValues()**.
5. Chỉ ghi vào vùng dữ liệu mà script chịu trách nhiệm, để các cột công thức tiếp tục hoạt động.

Rủi ro cần xử lý ngay từ đầu: **getValues() trả kết quả đã tính của ô công thức**, không trả chuỗi công thức. Nếu lấy nguyên ma trận đó rồi setValues() trở lại cùng vùng, những công thức trong vùng có thể bị thay bằng giá trị tĩnh. Bài này tập trung vào cách tăng tốc mà vẫn bảo toàn công thức cần thiết.

Bài thuộc chương **Apps Script nâng cao cho Sheets** của module **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích dữ liệu từ getValues() là ma trận hai chiều và cách ánh xạ chỉ số hàng/cột.
2. Phân biệt getValues(), getDisplayValues() và getFormulas().
3. Dùng setValues() với ma trận có kích thước khớp chính xác vùng đích.
4. Tổ chức batch read → xử lý trong bộ nhớ → batch write.
5. Thiết kế vùng input, output và công thức để script không ghi đè công thức.
6. Nhận diện rủi ro khi setValues() nhận chuỗi bắt đầu bằng dấu bằng.
7. Bảo toàn công thức trong vùng hỗn hợp khi thật sự cần, đồng thời nhận biết giới hạn với công thức mảng.
8. Kiểm tra khóa, số dòng, trạng thái, tổng đối soát và xử lý ghi đồng thời.
9. Chia lô dữ liệu lớn, kiểm soát lỗi và lập nhật ký vận hành.

## 2. Ba cách đọc ô có mục đích khác nhau

Google Apps Script cung cấp các phương thức đọc khác nhau. Chọn đúng phương thức trước khi xử lý.

| Phương thức | Dữ liệu trả về | Dùng khi |
|---|---|---|
| **getValues()** | Ma trận hai chiều gồm Number, Boolean, Date, String; ô trống thường là chuỗi rỗng. | Tính toán, lọc, chuẩn hóa, so sánh dữ liệu. |
| **getDisplayValues()** | Ma trận hai chiều gồm chuỗi đúng như hiển thị theo định dạng và locale của sheet. | Tạo bản xuất hiển thị, đọc số tiền đã định dạng, kiểm tra nội dung người dùng nhìn thấy. |
| **getFormulas()** | Ma trận hai chiều chứa công thức A1; ô không có công thức là chuỗi rỗng. | Kiểm tra, lưu lại hoặc khôi phục công thức. |

Ví dụ, một ô ngày có thể được lưu dưới dạng Date trong getValues(), nhưng getDisplayValues() có thể trả về chuỗi như 15/12/2026. Một ô tiền có giá trị số 150000, nhưng hiển thị là 150.000 ₫. Dữ liệu hiển thị phù hợp để trình bày; **không nên dùng chuỗi đã định dạng làm đầu vào tính toán nếu có thể dùng kiểu số/ngày gốc**.

### 2.1. getValues() trả ma trận hai chiều

~~~javascript
const range = sheet.getRange(2, 1, 3, 4);
const values = range.getValues();
~~~

Nếu vùng bắt đầu tại A2 và gồm 3 hàng × 4 cột, cấu trúc JavaScript tương tự:

~~~javascript
[
  ["T001", "SP-0001", 2, 150000],
  ["T002", "SP-0002", 1, 200000],
  ["T003", "SP-0003", 3, 100000]
]
~~~

Chỉ số mảng JavaScript bắt đầu từ **0**, trong khi số hàng/cột của Range bắt đầu từ **1**:

- values[0][0] tương ứng ô A2.
- values[0][1] tương ứng ô B2.
- values[1][0] tương ứng ô A3.
- values[2][3] tương ứng ô D4.

Đây là lỗi thường gặp khi script dùng số hàng Google Sheets trực tiếp làm chỉ số mảng. Nếu sheet bắt đầu dữ liệu ở hàng 2, dòng dữ liệu đầu tiên trong mảng vẫn là chỉ số 0.

### 2.2. Công thức và kết quả là hai lớp khác nhau

Giả sử H2 có công thức:

~~~excel
=C2*D2
~~~

Nếu C2 = 2 và D2 = 150000:

- getValues() tại H2 trả về **300000** (giá trị đã tính).
- getFormulas() tại H2 trả về chuỗi công thức **=C2*D2**.
- getDisplayValues() có thể trả về **300.000 ₫** tùy định dạng.

Nếu script đọc getValues() rồi ghi nguyên ma trận về H2, nó có thể ghi **300000** và xóa công thức. Giá trị đang hiển thị vẫn đúng ở thời điểm đó, nhưng không còn tự thay đổi khi C2 hoặc D2 đổi.

**Quy tắc:** khi vùng cần ghi có công thức, hãy chủ động quyết định công thức nào phải giữ và dùng getFormulas() để kiểm tra. Không mặc định getValues() là bản sao đầy đủ của nội dung ô.

## 3. Vì sao batch operations nhanh hơn?

Mỗi lần gọi Spreadsheet service có chi phí giao tiếp và xử lý. Mã gọi getValue/setValue trong vòng lặp có thể tạo hàng nghìn lần truy cập.

### 3.1. Cách chậm: gọi dịch vụ trong vòng lặp

~~~javascript
function capNhatTungO() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet()
    .getSheetByName("NhapLieu");
  const lastRow = sheet.getLastRow();

  for (let row = 2; row <= lastRow; row++) {
    const rawCode = sheet.getRange(row, 2).getValue();
    const cleanCode = String(rawCode).trim().toUpperCase();
    sheet.getRange(row, 6).setValue(cleanCode);
  }
}
~~~

Nếu có 10.000 dòng, vòng lặp trên gọi getRange/getValue/setValue lặp đi lặp lại. Việc này không cần thiết vì dữ liệu có thể đọc thành một mảng, xử lý trong JavaScript rồi ghi kết quả cùng lúc.

### 3.2. Cách nhanh hơn: đọc một lần, ghi một lần

~~~javascript
function capNhatTheoLo() {
  const sheet = SpreadsheetApp.getActiveSpreadsheet()
    .getSheetByName("NhapLieu");
  const firstRow = 2;
  const lastRow = sheet.getLastRow();

  if (lastRow < firstRow) return;

  const rowCount = lastRow - firstRow + 1;
  const source = sheet
    .getRange(firstRow, 2, rowCount, 1)
    .getValues();

  const output = source.map(row => {
    const rawCode = row[0];
    const cleanCode = rawCode === ""
      ? ""
      : String(rawCode).trim().toUpperCase();
    return [cleanCode];
  });

  sheet.getRange(firstRow, 6, output.length, 1)
    .setValues(output);
}
~~~

Luồng xử lý chỉ còn một lần đọc vùng mã và một lần ghi vùng kết quả. Vòng lặp map() chạy trên mảng trong bộ nhớ, không gọi Spreadsheet service cho từng ô.

**Batch không có nghĩa là bỏ kiểm tra.** Trước khi ghi, vẫn cần xác minh kích thước ma trận, dữ liệu đầu vào, khóa trùng, cột đích và công thức liên quan.

## 4. Bố trí sheet để tách input, output và công thức

Ví dụ xuyên suốt dùng một file Google Sheets với hai trang:

- **DanhMuc:** danh sách mã sản phẩm chuẩn và tên sản phẩm.
- **NhapLieu:** giao dịch đầu vào, kết quả chuẩn hóa và các cột công thức.

### 4.1. DanhMuc

| Hàng | A: MaSP_Chuan | B: TenSP |
|---:|---|---|
| 2 | SP-0001 | Laptop A |
| 3 | SP-0002 | Chuột B |
| 4 | SP-0003 | Bàn phím C |

Mỗi mã chuẩn phải duy nhất. Script sẽ đọc danh mục một lần, tạo Map trong bộ nhớ để tra cứu nhanh và dừng trước khi ghi nếu danh mục có khóa trùng hoặc sai định dạng.

### 4.2. NhapLieu

| Cột | Tên | Chủ sở hữu |
|---|---|---|
| A | MaGD | Dữ liệu đầu vào |
| B | MaSP_Goc | Dữ liệu đầu vào |
| C | SoLuong | Dữ liệu đầu vào |
| D | DonGiaVND | Dữ liệu đầu vào |
| E | TrangThaiDon | Dữ liệu đầu vào |
| F | MaSP_Chuan | Apps Script ghi |
| G | TrangThaiTraCuu | Apps Script ghi |
| H | GiaTriDongVND | Công thức trong Sheets |
| I | TenSP | Công thức trong Sheets |

Dữ liệu mẫu:

| MaGD | MaSP_Goc | SoLuong | DonGiaVND | TrangThaiDon |
|---|---|---:|---:|---|
| T001 |  sp-0001  | 2 | 150.000 | PAID |
| T002 | sp-0002 | 1 | 200.000 | PAID |
| T003 | SP - 0003 | 3 | 100.000 | PAID |
| T004 | SP-0009 | 1 | 90.000 | PAID |
| T005 | SP-0001 | 1 | 150.000 | CANCELLED |
| T006 | SP-0002 | 2 | 200.000 | PAID |

Mã gốc được giữ ở cột B. Script chỉ ghi vào F:G. Công thức ở H:I nằm ngoài vùng ghi của script nên không bị ghi đè.

### 4.3. Đặt công thức cần giữ ở H2 và I2

Tại H2, tính giá trị dòng cho tất cả giao dịch:

~~~excel
=ARRAYFORMULA(IF(A2:A="";"";C2:C*D2:D))
~~~

Tại I2, tra tên sản phẩm theo mã chuẩn ở cột F:

~~~excel
=ARRAYFORMULA(IF(F2:F="";"";IFNA(VLOOKUP(F2:F;DanhMuc!A:B;2;FALSE);"CHƯA ÁNH XẠ")))
~~~

Hai công thức mảng được đặt ở hàng đầu tiên của vùng kết quả. Không nhập dữ liệu thủ công vào các ô thuộc vùng kết quả tràn. Script sẽ không ghi vào H:I.

**Đây là cách bảo toàn công thức đơn giản và an toàn nhất:** thiết kế vùng đầu vào, vùng kết quả script và vùng công thức riêng biệt.

## 5. Xử lý dữ liệu trong bộ nhớ bằng Map

Khi tra mã sản phẩm cho nhiều giao dịch, không nên chạy một XLOOKUP bằng Apps Script cho từng hàng hoặc gọi getRange() bên trong vòng lặp. Có thể đọc danh mục một lần và tạo JavaScript Map:

~~~javascript
const productMap = new Map();

for (const row of masterValues) {
  const code = normalizeCode_(row[0]);
  const name = row[1];

  if (code === "") continue;

  if (productMap.has(code)) {
    throw new Error("Danh mục có mã trùng: " + code);
  }

  productMap.set(code, name);
}
~~~

Tra cứu trong bộ nhớ:

~~~javascript
const productName = productMap.get("SP-0001");
~~~

Map giúp kiểm tra tồn tại và lấy thuộc tính theo khóa. Trước khi tạo Map, phải xác minh khóa chuẩn không rỗng, đúng mẫu và duy nhất. Nếu Map âm thầm ghi đè khóa trùng, script sẽ che lỗi danh mục.

### 5.1. Chuẩn hóa mã trong JavaScript

~~~javascript
function normalizeCode_(value) {
  if (value === "" || value === null || value === undefined) {
    return "";
  }

  return String(value)
    .replace(/\u00A0/g, " ")
    .replace(/\u202F/g, " ")
    .replace(/\u200B/g, "")
    .replace(/\s+/g, "")
    .toUpperCase();
}
~~~

Hàm trên thay một số ký tự khoảng trắng đặc biệt đã biết, xóa các khoảng trắng theo hợp đồng mã sản phẩm và đưa mã về chữ hoa. Nó phù hợp với mẫu mã ASCII trong bài. Không áp dụng nguyên xi cho tên người, địa chỉ hoặc chuỗi có khoảng trắng mang ý nghĩa.

Mã phải được nhập dưới dạng **text** để giữ số 0 đầu. Nếu nguồn đã chuyển 0007 thành một giá trị số và bỏ mất ký tự, String(value) không thể tự khôi phục thông tin.

## 6. Kiểm tra danh mục trước khi ghi

Trước khi xử lý giao dịch, đọc vùng danh mục một lần:

~~~javascript
const masterLastRow = masterSheet.getLastRow();

const masterValues = masterLastRow >= 2
  ? masterSheet.getRange(
      2, 1, masterLastRow - 1, 2
    ).getValues()
  : [];
~~~

Sau đó kiểm tra:

- Mã chuẩn không trống.
- Mã khớp mẫu /^SP-\d{4}$/.
- Không có mã chuẩn trùng sau chuẩn hóa.
- Tên sản phẩm không bị thiếu nếu nghiệp vụ yêu cầu.
- Danh mục được cập nhật đúng phiên bản.

Ví dụ:

~~~javascript
function buildProductMap_(masterValues) {
  const productMap = new Map();

  for (const row of masterValues) {
    const code = normalizeCode_(row[0]);
    const name = row[1];

    if (code === "") {
      throw new Error("Danh mục có mã sản phẩm trống.");
    }

    if (!/^SP-\d{4}$/.test(code)) {
      throw new Error("Mã danh mục sai định dạng: " + code);
    }

    if (productMap.has(code)) {
      throw new Error("Mã danh mục bị trùng: " + code);
    }

    if (name === "") {
      throw new Error("Thiếu tên sản phẩm cho mã: " + code);
    }

    productMap.set(code, name);
  }

  return productMap;
}
~~~

Nếu kiểm tra thất bại, script dừng **trước khi ghi kết quả**. Đây là nguyên tắc quan trọng: xác minh đầu vào và danh mục trước, sau đó mới cập nhật vùng đích.

## 7. Tạo ma trận kết quả mà không gọi dịch vụ trong vòng lặp

Dữ liệu đầu vào A:E được đọc một lần:

~~~javascript
const inputRange = inputSheet.getRange(
  firstRow, 1, rowCount, 5
);
const inputValues = inputRange.getValues();
~~~

Tạo ma trận hai cột F:G trong bộ nhớ:

~~~javascript
const outputValues = inputValues.map(row => {
  const rawCode = row[1];

  if (row.every(value => value === "")) {
    return ["", ""];
  }

  const canonicalCode = normalizeCode_(rawCode);

  if (rawCode === "" || rawCode === null) {
    return [canonicalCode, "THIẾU MÃ"];
  }

  if (!/^SP-\d{4}$/.test(canonicalCode)) {
    return [canonicalCode, "SAI ĐỊNH DẠNG"];
  }

  if (!productMap.has(canonicalCode)) {
    return [canonicalCode, "CHƯA CÓ DANH MỤC"];
  }

  return [canonicalCode, "HỢP LỆ"];
});
~~~

Mỗi dòng đầu vào tạo ra **đúng hai giá trị đầu ra**. Ma trận có cùng số hàng với inputValues; mỗi hàng có hai cột.

## 8. Ghi theo lô bằng setValues()

Sau khi xác thực ma trận, ghi cả vùng F:G:

~~~javascript
const outputRange = inputSheet.getRange(
  firstRow, 6, outputValues.length, 2
);

outputRange.setValues(outputValues);
~~~

Quy tắc quan trọng:

- Ma trận phải có **đúng số hàng và số cột** với Range.
- Nếu vùng đích có 100 hàng × 2 cột, ma trận cũng phải có 100 phần tử hàng, mỗi hàng 2 giá trị.
- Ô cần để trống nên dùng chuỗi rỗng trong ma trận.
- Không tạo ma trận hàng có độ dài không đồng đều.
- Không ghi thêm một ô tiêu đề vào ma trận nếu vùng đích bắt đầu từ hàng dữ liệu.
- Đảm bảo vùng đích đúng cột, đúng hàng và không chứa công thức cần giữ.

### 8.1. Kiểm tra kích thước trước khi ghi

~~~javascript
function validateMatrix_(values, expectedRows, expectedCols) {
  if (!Array.isArray(values) || values.length !== expectedRows) {
    throw new Error("Số hàng ma trận không khớp vùng đích.");
  }

  for (const row of values) {
    if (!Array.isArray(row) || row.length !== expectedCols) {
      throw new Error("Số cột trong ma trận không đồng nhất.");
    }
  }
}
~~~

Gọi trước setValues():

~~~javascript
validateMatrix_(
  outputValues,
  rowCount,
  2
);
~~~

Kiểm tra này giúp phát hiện lỗi ghép mảng trước khi gọi dịch vụ ghi.

## 9. Mẫu script hoàn chỉnh: đọc A:E, ghi F:G, giữ H:I

Đây là ví dụ có thể đặt trong Apps Script gắn với spreadsheet. Tên sheet và cấu trúc cột phải đúng như mục 4.

~~~javascript
function capNhatMaSanPhamTheoLo() {
  const lock = LockService.getDocumentLock()
    || LockService.getScriptLock();

  lock.waitLock(30000);

  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    const inputSheet = ss.getSheetByName("NhapLieu");
    const masterSheet = ss.getSheetByName("DanhMuc");

    if (!inputSheet || !masterSheet) {
      throw new Error("Thiếu sheet NhapLieu hoặc DanhMuc.");
    }

    const firstRow = 2;
    const lastRow = inputSheet.getLastRow();

    if (lastRow < firstRow) {
      return;
    }

    const masterLastRow = masterSheet.getLastRow();
    if (masterLastRow < 2) {
      throw new Error("Danh mục sản phẩm đang trống.");
    }

    // 1. Đọc danh mục một lần.
    const masterValues = masterSheet
      .getRange(2, 1, masterLastRow - 1, 2)
      .getValues();

    const productMap = buildProductMap_(masterValues);

    // 2. Đọc toàn bộ đầu vào A:E một lần.
    const rowCount = lastRow - firstRow + 1;
    const inputValues = inputSheet
      .getRange(firstRow, 1, rowCount, 5)
      .getValues();

    // 3. Tính kết quả trong bộ nhớ.
    const outputValues = inputValues.map(row => {
      const rawCode = row[1];

      if (row.every(value => value === "")) {
        return ["", ""];
      }

      const canonicalCode = normalizeCode_(rawCode);

      if (rawCode === "" || rawCode === null) {
        return [canonicalCode, "THIẾU MÃ"];
      }

      if (!/^SP-\d{4}$/.test(canonicalCode)) {
        return [canonicalCode, "SAI ĐỊNH DẠNG"];
      }

      if (!productMap.has(canonicalCode)) {
        return [canonicalCode, "CHƯA CÓ DANH MỤC"];
      }

      return [canonicalCode, "HỢP LỆ"];
    });

    validateMatrix_(outputValues, rowCount, 2);

    // 4. Chỉ ghi F:G. Công thức H:I không bị chạm tới.
    inputSheet
      .getRange(firstRow, 6, rowCount, 2)
      .setValues(outputValues);

  } finally {
    lock.releaseLock();
  }
}

function normalizeCode_(value) {
  if (value === "" || value === null || value === undefined) {
    return "";
  }

  return String(value)
    .replace(/\u00A0/g, " ")
    .replace(/\u202F/g, " ")
    .replace(/\u200B/g, "")
    .replace(/\s+/g, "")
    .toUpperCase();
}

function buildProductMap_(masterValues) {
  const productMap = new Map();

  for (const row of masterValues) {
    const code = normalizeCode_(row[0]);
    const name = row[1];

    if (code === "") {
      throw new Error("Danh mục có mã sản phẩm trống.");
    }

    if (!/^SP-\d{4}$/.test(code)) {
      throw new Error("Mã danh mục sai định dạng: " + code);
    }

    if (productMap.has(code)) {
      throw new Error("Mã danh mục bị trùng: " + code);
    }

    if (name === "") {
      throw new Error("Thiếu tên sản phẩm cho mã: " + code);
    }

    productMap.set(code, name);
  }

  return productMap;
}

function validateMatrix_(values, expectedRows, expectedCols) {
  if (!Array.isArray(values) || values.length !== expectedRows) {
    throw new Error("Số hàng ma trận không khớp vùng đích.");
  }

  for (const row of values) {
    if (!Array.isArray(row) || row.length !== expectedCols) {
      throw new Error("Số cột ma trận không đồng nhất.");
    }
  }
}
~~~

### 9.1. Vì sao H:I vẫn giữ công thức?

Script chỉ ghi vùng **F:G**. Các công thức H:I nằm ngoài vùng này, nên setValues() không ghi đè chúng. Khi cột F có mã chuẩn mới, công thức tra tên ở I có thể tính lại theo cơ chế của Sheets.

**Không cần đọc rồi ghi lại cả A:I** nếu chỉ cần cập nhật F:G. Vùng ghi càng hẹp và rõ trách nhiệm, nguy cơ làm mất công thức hoặc dữ liệu người dùng càng thấp.

## 10. getValues() rồi setValues() có thể xóa công thức như thế nào?

Giả sử vùng A2:C3 có:

| Ô | Nội dung |
|---|---|
| A2 | 100 |
| B2 | 200 |
| C2 | =A2+B2 |
| A3 | 300 |
| B3 | 400 |
| C3 | =A3+B3 |

Script đọc:

~~~javascript
const range = sheet.getRange("A2:C3");
const values = range.getValues();
~~~

Ma trận nhận được tương tự:

~~~javascript
[
  [100, 200, 300],
  [300, 400, 700]
]
~~~

Cột C trả về **kết quả công thức** 300 và 700, không phải chuỗi =A2+B2 và =A3+B3.

Nếu chạy:

~~~javascript
range.setValues(values);
~~~

Cột C có thể bị ghi thành hai số tĩnh **300** và **700**. Ngay sau đó bảng vẫn trông đúng. Nhưng nếu A2 đổi thành 150, C2 không còn công thức để tự cập nhật thành 350.

Đây là một lỗi nguy hiểm vì người dùng có thể không phát hiện cho đến kỳ cập nhật tiếp theo.

## 11. Cách ưu tiên: không ghi vào cột công thức

Trước khi dùng getFormulas() để khôi phục công thức, hãy hỏi:

- Script có thật sự cần ghi vào cột đó không?
- Có thể tách cột nhập liệu và cột tính toán không?
- Có thể chỉ ghi một hoặc vài vùng liên tục không?
- Có thể để công thức ARRAYFORMULA ở vùng kết quả riêng không?

Ví dụ nếu cột A:D là đầu vào, E là công thức, F:G là trường script cập nhật, hãy chia vùng ghi thành:

~~~javascript
sheet.getRange(firstRow, 1, rowCount, 4)
  .setValues(inputBlock);

sheet.getRange(firstRow, 6, rowCount, 2)
  .setValues(outputBlock);
~~~

Cột E nằm giữa hai vùng và không bị ghi. Nếu chỉ ghi F:G thì càng tốt: chỉ cập nhật phần thực sự thuộc trách nhiệm script.

**Tách vùng là biện pháp bảo vệ tốt hơn việc ghi lại toàn bộ sheet rồi cố khôi phục công thức.**

## 12. Khi buộc phải ghi một vùng có cả dữ liệu và công thức

Đôi khi dữ liệu đầu vào và công thức nằm xen kẽ trong cùng một vùng chữ nhật, hoặc một quy trình cần cập nhật nhiều cột cùng lúc. Khi đó có thể đọc công thức trước, xây dựng ma trận ghi sao cho ô công thức nhận lại chính công thức ban đầu.

### 12.1. Đọc cả values và formulas

~~~javascript
const range = sheet.getRange("A2:C3");
const values = range.getValues();
const formulas = range.getFormulas();
~~~

Ma trận công thức tương tự:

~~~javascript
[
  ["", "", "=A2+B2"],
  ["", "", "=A3+B3"]
]
~~~

Ô không có công thức là chuỗi rỗng. Ô có công thức chứa công thức A1.

### 12.2. Tạo ma trận ghi, ưu tiên công thức đã lưu

~~~javascript
function buildValuesKeepingFormulas_(range, newValues) {
  const formulas = range.getFormulas();

  if (newValues.length !== formulas.length) {
    throw new Error("Số hàng values và formulas không khớp.");
  }

  const output = newValues.map((row, rowIndex) => {
    if (row.length !== formulas[rowIndex].length) {
      throw new Error("Số cột values và formulas không khớp.");
    }

    return row.map((value, columnIndex) => {
      const formula = formulas[rowIndex][columnIndex];

      if (formula !== "") {
        return formula;
      }

      if (typeof value === "string" && value.startsWith("=")) {
        throw new Error(
          "Chuỗi dữ liệu bắt đầu bằng dấu bằng cần xử lý riêng."
        );
      }

      return value;
    });
  });

  return output;
}
~~~

Sử dụng:

~~~javascript
const range = sheet.getRange("A2:C3");
const currentValues = range.getValues();

// Thực hiện thay đổi cần thiết trên currentValues trong bộ nhớ.
const writeValues = buildValuesKeepingFormulas_(
  range,
  currentValues
);

range.setValues(writeValues);
~~~

Trong ma trận ghi, ô có công thức nhận chuỗi công thức lấy từ getFormulas(); ô không có công thức nhận giá trị dữ liệu mới. Điều này có thể giữ lại **công thức thông thường từng ô** trong vùng.

### 12.3. Những giới hạn của cách khôi phục công thức

Cách trên chỉ dùng khi hiểu rõ cấu trúc vùng:

- Công thức mảng/ARRAYFORMULA thường chỉ có công thức ở ô neo; các ô kết quả tràn không chứa công thức riêng. Ghi vào ô thuộc vùng tràn có thể gây lỗi hoặc phá cấu trúc.
- Công thức có tham chiếu tương đối phải được khôi phục đúng vào ô gốc; không chuyển công thức sang vị trí khác mà không điều chỉnh.
- Nếu ô không có công thức nhưng dữ liệu text bắt đầu bằng dấu bằng, setValues() có thể hiểu chuỗi đó là công thức.
- Cách này không khôi phục được công thức đã bị xóa trước khi chụp getFormulas().
- Không dùng cách này thay cho kiểm tra quyền sở hữu cột và kiểm soát dữ liệu.

**Với công thức mảng, vùng spill hoặc workbook có cấu trúc phức tạp, hãy loại vùng công thức khỏi vùng ghi.** Đó vẫn là cách an toàn hơn.

## 13. Chuỗi bắt đầu bằng dấu bằng: setValues() có thể hiểu là công thức

Theo tài liệu Range của Apps Script, nếu một giá trị chuỗi trong setValues() bắt đầu bằng dấu bằng, Sheets diễn giải nó là công thức.

Ví dụ dữ liệu nguồn có chuỗi văn bản:

~~~text
=A123
=IMPORTXML(...)
=ghi chú của khách hàng
~~~

Nếu đây là **dữ liệu text nguyên bản**, không được để setValues() vô tình thực thi chúng như công thức.

Biện pháp:

1. Xác định cột nào chỉ nhận dữ liệu văn bản và kiểm tra chuỗi bắt đầu bằng dấu bằng trước khi ghi.
2. Từ chối hoặc đưa giá trị bất thường vào bảng ngoại lệ nếu nghiệp vụ không cho phép.
3. Nếu phải ghi nguyên văn text có dấu bằng, cân nhắc dùng **Google Sheets API với valueInputOption = RAW** qua Advanced Sheets service đã bật và cấp quyền phù hợp.
4. Không coi đổi định dạng ô sang Plain text là bằng chứng đủ rằng mọi chuỗi đã được ghi theo chế độ RAW.
5. Không chạy công thức hoặc nội dung ngoài ý muốn từ dữ liệu không tin cậy.

Trong ví dụ chuẩn hóa mã SP, các mã hợp lệ bắt đầu bằng SP-, không bắt đầu bằng dấu bằng. Dù vậy, script thực tế nên kiểm tra dữ liệu đầu vào và giới hạn vùng được phép ghi.

## 14. setValues() không phải setFormulas()

Hai phương thức có mục đích khác nhau:

| Phương thức | Nội dung ghi | Khi dùng |
|---|---|---|
| **setValues()** | Ma trận giá trị. Chuỗi bắt đầu bằng dấu bằng được diễn giải là công thức. | Ghi dữ liệu, kết quả xử lý và giá trị đã xác thực. |
| **setFormulas()** | Ma trận công thức A1. | Ghi hoặc cập nhật công thức một cách có chủ đích. |

Ví dụ:

~~~javascript
sheet.getRange("H2:H4").setFormulas([
  ["=C2*D2"],
  ["=C3*D3"],
  ["=C4*D4"]
]);
~~~

Kích thước ma trận công thức cũng phải khớp vùng đích. Với ô không cần công thức, setFormulas() nhận chuỗi rỗng và có thể xóa công thức hiện có ở ô đó. Không dùng setFormulas() cho toàn vùng nếu chưa chuẩn bị ma trận công thức đầy đủ.

Nếu chỉ cần cập nhật dữ liệu, không dùng setFormulas() để ghi công thức thay cho giá trị. Nếu cần giữ công thức, hãy dùng getFormulas() để kiểm tra hoặc thiết kế vùng ghi không chạm công thức.

## 15. Kiểm soát đồng thời bằng LockService

Một sheet có thể được cập nhật từ nhiều nguồn:

- Người dùng bấm menu chạy Apps Script.
- Trigger theo thời gian chạy.
- Trigger onEdit chạy khi người dùng sửa dữ liệu.
- Một người khác chạy cùng chức năng gần như đồng thời.

Nếu hai lần chạy cùng đọc một trạng thái cũ rồi cùng ghi kết quả, lần ghi sau có thể ghi đè kết quả mới hoặc tạo trạng thái không nhất quán.

**LockService** cung cấp khóa để tránh các đoạn code cùng chạy đồng thời trong phạm vi được chọn.

Ví dụ:

~~~javascript
function capNhatCoKhoa_() {
  const lock = LockService.getDocumentLock()
    || LockService.getScriptLock();

  lock.waitLock(30000);

  try {
    // Đọc, kiểm tra, xử lý và ghi theo lô tại đây.
  } finally {
    lock.releaseLock();
  }
}
~~~

- **Document lock** phù hợp với script gắn với tài liệu hiện tại.
- **Script lock** phù hợp để tuần tự hóa các lần chạy trong cùng project.
- **User lock** chỉ tuần tự hóa theo người dùng hiện tại, không thay thế khóa tài liệu khi nhiều người cùng sửa.

Luôn giải phóng khóa trong finally để tránh giữ khóa khi có lỗi. Chỉ khóa đoạn cần bảo vệ; không giữ khóa trong lúc làm tác vụ mạng lâu không cần thiết.

**LockService chỉ điều phối các lần chạy Apps Script có dùng cùng cơ chế khóa.** Nó không tự ngăn người dùng sửa ô bằng tay hoặc một hệ thống khác ghi trực tiếp nếu hệ thống đó không dùng khóa này. Vẫn cần thiết kế vùng sở hữu, quyền chỉnh sửa và quy trình đồng bộ.

## 16. Xác minh trước khi ghi và đối soát sau khi ghi

Batch write có thể rất nhanh nhưng nếu ma trận sai thì nhiều dòng sai cùng lúc. Vì vậy cần kiểm tra trước và sau.

### 16.1. Trước khi ghi

- Tên sheet có tồn tại.
- Header đúng cột và đúng thứ tự.
- Số dòng nguồn phù hợp.
- Ma trận đầu ra có đúng số hàng/cột.
- Mã danh mục không trùng, không sai định dạng.
- Các dòng trống được xử lý có chủ đích.
- Vùng đích đúng vị trí và không chạm cột công thức.
- Các chuỗi text không tin cậy không bị diễn giải thành công thức.
- Lock đã được lấy nếu có nhiều tiến trình ghi.

### 16.2. Sau khi ghi

Có thể đọc lại đúng vùng F:G một lần:

~~~javascript
const written = inputSheet
  .getRange(firstRow, 6, rowCount, 2)
  .getValues();
~~~

So sánh kết quả với outputValues trong bộ nhớ. Nếu cần kiểm tra công thức H:I, đọc getFormulas() để xác nhận công thức neo vẫn tồn tại, hoặc đọc giá trị tính sau khi flush khi quy trình thực sự cần xác minh kết quả tức thời.

Không cần đọc lại từng ô riêng lẻ. Hãy đọc cả vùng và so sánh trong bộ nhớ.

### 16.3. Tổng đối soát của ví dụ

Với sáu giao dịch:

- Có **5 dòng PAID** và **1 dòng CANCELLED**.
- Doanh thu PAID nguồn: **1.290.000 VND**.
- Doanh thu PAID đã ánh xạ: **1.200.000 VND**.
- Doanh thu PAID chưa ánh xạ: **90.000 VND**.
- Doanh thu CANCELLED: **150.000 VND**.
- Tổng giá trị mọi trạng thái: **1.440.000 VND**.

~~~text
T001 = 2 × 150.000 = 300.000 PAID
T002 = 1 × 200.000 = 200.000 PAID
T003 = 3 × 100.000 = 300.000 PAID
T004 = 1 × 90.000  = 90.000  PAID, mã chưa có danh mục
T005 = 1 × 150.000 = 150.000 CANCELLED
T006 = 2 × 200.000 = 400.000 PAID

PAID = 300.000 + 200.000 + 300.000 + 90.000 + 400.000
     = 1.290.000 VND

Đã ánh xạ = 300.000 + 200.000 + 300.000 + 400.000
          = 1.200.000 VND

Chưa ánh xạ = 90.000 VND
Đối soát = 1.200.000 + 90.000 = 1.290.000 VND
~~~

Công thức kiểm tra trên sheet:

~~~excel
=SUMIFS(H2:H;E2:E;"PAID")
~~~

Doanh thu PAID đã ánh xạ:

~~~excel
=SUMIFS(H2:H;E2:E;"PAID";G2:G;"HỢP LỆ")
~~~

Doanh thu PAID chưa ánh xạ:

~~~excel
=SUMIFS(H2:H;E2:E;"PAID";G2:G;"CHƯA CÓ DANH MỤC")
~~~

Khi cộng hai nhóm đã ánh xạ và chưa ánh xạ, kết quả phải bằng doanh thu PAID nguồn. Nếu không khớp, cần điều tra trạng thái trống, sai định dạng, mã trùng hoặc dòng bị bỏ qua.

## 17. Dùng SpreadsheetApp.flush() đúng lúc

**flush()** yêu cầu Spreadsheet service áp dụng các thay đổi đang chờ. Không cần gọi sau mỗi setValue hoặc mỗi dòng.

Ví dụ, nếu script ghi F:G rồi ngay lập tức cần đọc kết quả công thức phụ thuộc ở H:I trong cùng lần chạy:

~~~javascript
outputRange.setValues(outputValues);
SpreadsheetApp.flush();

const calculatedValues = inputSheet
  .getRange(firstRow, 8, rowCount, 2)
  .getValues();
~~~

Nếu script không cần đọc kết quả vừa tính ngay, thường có thể bỏ flush() để tránh thêm công việc không cần thiết. Không dùng flush() như cách thay thế batch write; gọi flush trong vòng lặp từng hàng có thể làm giảm hiệu năng đáng kể.

## 18. Chia chunk khi dữ liệu quá lớn

Một batch lớn giảm số lần gọi dịch vụ, nhưng cũng dùng nhiều bộ nhớ và có thể vượt thời gian thực thi. Khi dữ liệu lớn, chia thành các chunk có kích thước hợp lý.

Ví dụ ghi ma trận đã xử lý theo từng khối 5.000 hàng:

~~~javascript
function writeInChunks_(sheet, startRow, startColumn, values) {
  const chunkSize = 5000;

  for (let offset = 0; offset < values.length; offset += chunkSize) {
    const chunk = values.slice(offset, offset + chunkSize);

    sheet.getRange(
      startRow + offset,
      startColumn,
      chunk.length,
      chunk[0].length
    ).setValues(chunk);
  }
}
~~~

Kích thước 5.000 chỉ là **ví dụ cấu hình**, không phải giới hạn chính thức. Tùy độ rộng dữ liệu, bộ nhớ, thời gian và mức độ phức tạp, có thể chọn khối nhỏ hơn hoặc lớn hơn.

Với dữ liệu rất lớn, hãy chia cả **đọc và xử lý** theo chunk thay vì nạp toàn bộ vào bộ nhớ. Ghi checkpoint như batch ID, dòng cuối đã xử lý, phiên bản nguồn và trạng thái để lần chạy tiếp theo có thể tiếp tục đúng chỗ.

### 18.1. Ghi nhiều chunk không tự động là giao dịch nguyên tử

Nếu chunk 1 và chunk 2 đã ghi thành công nhưng chunk 3 lỗi, vùng đích có thể ở trạng thái **ghi một phần**. Apps Script không tự biến nhiều lần setValues() thành một giao dịch rollback toàn bộ.

Các biện pháp:

- Xử lý và xác thực dữ liệu trước khi ghi.
- Ghi vào sheet staging rồi kiểm tra, sau đó mới chuyển sang vùng công bố.
- Ghi batch ID và trạng thái RUNNING/COMPLETED/FAILED.
- Có checkpoint và quy tắc chạy lại không nhân đôi dữ liệu.
- Nếu cần rollback, lưu snapshot dữ liệu đích hoặc thiết kế vùng ghi có thể tái tạo.
- Chỉ đánh dấu batch hoàn tất sau khi đối soát thành công.

## 19. Hiệu năng, giới hạn và giám sát thực thi

Apps Script có giới hạn thời gian thực thi, hạn mức dịch vụ và số lần gọi. Các giới hạn thay đổi theo loại tài khoản và chính sách Google; không nên mã hóa một con số hạn mức cố định vào tài liệu vận hành mà không kiểm tra trang quotas hiện hành.

Các nguyên tắc:

1. Giảm số lần gọi Spreadsheet service.
2. Không gọi getRange/getValue/setValue trong vòng lặp dữ liệu lớn.
3. Đọc đúng vùng cần thiết, không đọc toàn bộ sheet nếu chỉ cần vài cột.
4. Dùng Map/Set để tra cứu và phát hiện trùng trong bộ nhớ.
5. Dùng chunk khi cần kiểm soát thời gian và bộ nhớ.
6. Theo dõi Apps Script Executions để nhận biết lỗi, thời gian chạy và lần chạy trùng.
7. Ghi batch ID, số dòng đọc/ghi và thời điểm hoàn thành.
8. Xử lý lỗi có thông báo rõ, không bắt lỗi rồi bỏ qua khiến dashboard vẫn công bố.

Một script tối ưu không chỉ là script chạy nhanh; nó phải **có thể tái chạy, đối soát và giải thích được**.

## 20. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Công thức biến thành số tĩnh sau khi chạy | setValues() ghi lại getValues() lên vùng có công thức. | Tách vùng công thức hoặc khôi phục từ getFormulas(). |
| Exception: number of columns does not match | Ma trận có số cột không đúng Range. | Kiểm tra kích thước ma trận trước khi setValues(). |
| Dòng cuối bị thiếu | Dùng lastRow hoặc rowCount sai, phạm vi đọc không bao gồm dòng mới. | Xác định lastRow, firstRow và vùng nguồn rõ ràng. |
| Mã sản phẩm mất số 0 đầu | Nguồn được nhập dưới dạng số. | Định dạng cột text từ đầu; không thể tự phục hồi nếu thiếu quy tắc. |
| Công thức H:I bị mất | Script ghi quá rộng tới vùng công thức. | Chỉ ghi F:G; kiểm tra vùng đích. |
| Dữ liệu bắt đầu bằng dấu bằng thành công thức | setValues() diễn giải chuỗi đó là formula. | Kiểm tra đầu vào hoặc dùng Sheets API RAW cho literal text. |
| Công thức ARRAYFORMULA báo lỗi khi ghi | Script ghi vào vùng spill hoặc ô kết quả mảng. | Để vùng spill ngoài phạm vi ghi. |
| XLOOKUP/Map trả sai tên | Danh mục có khóa trùng hoặc normalize không thống nhất. | Chặn duplicate và dùng cùng quy tắc chuẩn hóa. |
| Chạy đồng thời ghi đè kết quả | Không có khóa hoặc hai quy trình dùng phạm vi chung. | Dùng LockService và batch ID. |
| Script dừng giữa chừng | Hết thời gian, quota hoặc lỗi dữ liệu. | Chia chunk, checkpoint và ghi trạng thái. |
| Dashboard hiển thị kết quả cũ | Công thức downstream chưa được tính/Refresh theo quy trình. | Flush nếu cần đọc ngay; kiểm tra trạng thái công thức và nguồn. |
| Ghi xong nhưng tổng không khớp | Dòng trống, trạng thái bị bỏ, dữ liệu trùng hoặc lỗi logic. | Đối soát tổng nguồn = mapped + unmatched + các nhóm được định nghĩa. |

## 21. Bài tập độc lập: cập nhật danh mục nhà cung cấp theo lô mà không làm mất công thức

**Tình huống mới**, độc lập với mã SP-0001 đến SP-0003. Một nhóm BI quản lý danh sách phiếu nhập hàng bằng Google Sheets. Cần chuẩn hóa mã nhà cung cấp, ghi trạng thái tra cứu theo lô và giữ nguyên công thức tính giá trị dòng.

### 21.1. Sheet DanhMucNCC

| MaNCC_Chuan | TenNCC |
|---|---|
| NCC-0101 | Công ty An |
| NCC-0102 | Công ty Bình |
| NCC-0103 | Công ty Chi |

Mỗi mã NCC phải duy nhất.

### 21.2. Sheet PhieuNhap

| MaPhieu | MaNCC_Goc | SoLuong | DonGiaVND | MaNCC_Chuan | TrangThaiTraCuu | GiaTriVND |
|---|---|---:|---:|---|---|---:|
| PN01 | ncc-0101 | 2 | 100.000 | (script) | (script) | (formula) |
| PN02 | NCC - 0102 | 3 | 50.000 | (script) | (script) | (formula) |
| PN03 | NCC-0199 | 1 | 200.000 | (script) | (script) | (formula) |
| PN04 | NCC-0103 | 4 | 75.000 | (script) | (script) | (formula) |

Cấu trúc cột:

- A:D là đầu vào.
- E:F là đầu ra Apps Script.
- G là cột công thức, tại G2 có công thức mảng:

~~~excel
=ARRAYFORMULA(IF(A2:A="";"";C2:C*D2:D))
~~~

### 21.3. Yêu cầu

1. Đọc A:D bằng một lệnh getValues().
2. Đọc danh mục bằng một lệnh getValues() và tạo Map.
3. Chuẩn hóa mã NCC về dạng NCC- cộng bốn chữ số.
4. Tạo hai cột đầu ra: mã chuẩn và trạng thái HỢP LỆ/SAI ĐỊNH DẠNG/CHƯA CÓ DANH MỤC.
5. Ghi E:F bằng một lệnh setValues().
6. Giữ nguyên công thức mảng ở G2.
7. Kiểm tra số dòng đầu ra và tổng giá trị sau ghi.
8. Giải thích vì sao không dùng getValues() trên A:G rồi setValues() trả lại A:G.
9. Nếu một mã trong danh mục bị trùng sau chuẩn hóa, script cần xử lý ra sao?
10. Nếu có 50.000 dòng, cần cân nhắc gì trước khi chọn một batch duy nhất?

### 21.4. Đáp án tự đối chiếu

**Câu 1–2.** Đọc vùng A2:D5 của PhieuNhap một lần; đọc danh mục A2:B4 của DanhMucNCC một lần. Không gọi getValue() cho từng hàng.

**Câu 3.** Hàm chuẩn hóa có thể viết:

~~~javascript
function normalizeSupplierCode_(value) {
  if (value === "" || value === null || value === undefined) {
    return "";
  }

  return String(value)
    .replace(/\u00A0/g, " ")
    .replace(/\s+/g, "")
    .toUpperCase();
}
~~~

**Câu 4.** Quy tắc trạng thái:

- Mã trống → THIẾU MÃ.
- Không khớp /^NCC-\d{4}$/ → SAI ĐỊNH DẠNG.
- Đúng mẫu nhưng không có trong Map → CHƯA CÓ DANH MỤC.
- Đúng mẫu và có một khóa duy nhất → HỢP LỆ.

**Câu 5.** Tạo ma trận có đúng 4 hàng × 2 cột rồi ghi vào E2:F5 bằng một lệnh setValues().

**Câu 6.** Công thức G2 nằm ngoài vùng E:F, nên không bị ghi đè.

**Câu 7.**

~~~text
PN01 = 2 × 100.000 = 200.000 VND
PN02 = 3 × 50.000  = 150.000 VND
PN03 = 1 × 200.000 = 200.000 VND
PN04 = 4 × 75.000  = 300.000 VND

Tổng = 200.000 + 150.000 + 200.000 + 300.000
     = 850.000 VND
~~~

PN03 có mã NCC-0199 chưa có danh mục, nhưng giá trị phiếu vẫn là 200.000 VND. Tổng nguồn phải đối soát đủ **850.000 VND**, trong đó 650.000 VND thuộc các mã đã ánh xạ và 200.000 VND chưa ánh xạ. Không xóa dòng chưa ánh xạ khỏi tổng nguồn.

**Câu 8.** getValues() trả giá trị tính toán của G2; nếu ghi lại A:G, công thức mảng có thể bị thay bằng giá trị tĩnh hoặc gây lỗi vùng tràn. Chỉ ghi E:F.

**Câu 9.** Phát hiện duplicate trước khi ghi; dừng script, ghi rõ mã và dòng liên quan, không dùng Map để âm thầm ghi đè bản ghi trước.

**Câu 10.** Xem bộ nhớ, thời gian thực thi, kích thước ma trận, số lần gọi dịch vụ và khả năng ghi một phần. Có thể đọc/xử lý/ghi theo chunk, dùng checkpoint và batch ID, khóa đồng thời và đối soát sau mỗi đợt.

## 22. Checklist triển khai batch read/write trong báo cáo BI

- [ ] Đã xác định rõ vùng đầu vào, vùng script ghi và vùng công thức.
- [ ] Đọc dữ liệu bằng getValues() theo **mảng hai chiều**.
- [ ] Dùng getDisplayValues() chỉ khi cần chuỗi trình bày.
- [ ] Dùng getFormulas() để kiểm tra công thức cần giữ.
- [ ] Đã hiểu getValues() trả kết quả tính, không trả chuỗi công thức.
- [ ] Tránh gọi getRange/getValue/setValue trong vòng lặp dữ liệu lớn.
- [ ] Đã xử lý trong bộ nhớ bằng map/filter/Map/Set khi phù hợp.
- [ ] Ma trận setValues() có đúng kích thước với vùng đích.
- [ ] Không ghi chồng lên cột công thức hoặc vùng ARRAYFORMULA spill.
- [ ] Nếu phải ghi vùng hỗn hợp, đã lưu và khôi phục công thức đúng vị trí.
- [ ] Đã kiểm tra chuỗi đầu vào bắt đầu bằng dấu bằng để tránh ghi thành công thức ngoài ý muốn.
- [ ] Mã định danh được giữ kiểu text để không mất số 0 đầu.
- [ ] Danh mục có khóa duy nhất, đúng mẫu và không rỗng.
- [ ] Dữ liệu lỗi được đưa vào trạng thái ngoại lệ thay vì đổi thành 0 hoặc bỏ dòng.
- [ ] Có LockService nếu nhiều tiến trình có thể cùng ghi.
- [ ] Có kiểm tra trước ghi, đọc lại/đối soát sau ghi.
- [ ] flush() chỉ được dùng khi cần áp dụng thay đổi trước khi đọc tiếp.
- [ ] Batch lớn có chunk, checkpoint và trạng thái chạy lại.
- [ ] Quy trình ghi nhiều chunk có phương án xử lý nếu dừng giữa chừng.
- [ ] Có log batch ID, thời điểm, số dòng đọc/ghi, lỗi và kết quả.
- [ ] Đã kiểm tra giới hạn Apps Script hiện hành trước khi triển khai quy mô lớn.
- [ ] Dashboard chỉ công bố khi tổng nguồn, đã ánh xạ và chưa ánh xạ đối soát được.

## 23. Tài liệu tham khảo kỹ thuật

Đối chiếu phiên bản hiện hành của Google Apps Script trước khi triển khai vì API, hạn mức và chính sách có thể thay đổi:

1. [Class Range — Google Apps Script](https://developers.google.com/apps-script/reference/spreadsheet/range): getValues(), getDisplayValues(), getFormulas(), setValues() và setFormulas().
2. [Best Practices — Google Apps Script](https://developers.google.com/apps-script/guides/support/best-practices): giảm số lần gọi dịch vụ và dùng batch operations.
3. [Lock Service — Google Apps Script](https://developers.google.com/apps-script/reference/lock/lock-service): khóa tài liệu, script và người dùng khi cần tránh ghi đồng thời.
4. [Quotas for Google Services — Apps Script](https://developers.google.com/apps-script/guides/services/quotas): giới hạn thực thi và hạn mức dịch vụ; các con số có thể thay đổi.

**Ghi nhớ:** Đọc một lần, xử lý trong bộ nhớ, ghi một lần là nền tảng hiệu năng của Apps Script. Để bảo toàn báo cáo, hãy **chỉ ghi đúng vùng dữ liệu thuộc trách nhiệm script**, kiểm tra công thức trước khi ghi vùng hỗn hợp, xác thực ma trận và đối soát kết quả sau cập nhật. Một script tốt không chỉ chạy nhanh mà còn giữ được logic tính toán, không làm mất ngoại lệ và có thể chạy lại an toàn khi dữ liệu tăng hoặc nhiều người cùng thao tác.
