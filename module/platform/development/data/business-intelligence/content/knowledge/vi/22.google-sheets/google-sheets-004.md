# Xử lý ô trống, lỗi và vùng mở rộng khi dùng ARRAYFORMULA

## 1. Vì sao ARRAYFORMULA cần đi cùng kiểm soát dữ liệu?

Trong công việc **Business Intelligence (BI)**, một Google Sheets thường nhận dữ liệu giao dịch hằng ngày rồi tính trạng thái, doanh thu, phân loại cửa hàng và các chỉ số phục vụ dashboard. Nếu phải sao chép công thức xuống từng dòng, người làm báo cáo có thể quên kéo công thức cho dòng mới, ghi đè một ô ở giữa cột hoặc vô tình dùng hai phiên bản công thức khác nhau trong cùng bảng.

Hàm **ARRAYFORMULA** giúp một công thức xử lý **nhiều dòng hoặc nhiều cột cùng lúc**. Người dùng đặt công thức ở một ô đầu vùng kết quả; Google Sheets mở rộng kết quả xuống các ô tương ứng. Khi dữ liệu mới được thêm vào phạm vi tham chiếu, công thức có thể tự tính cho dòng mới mà không cần kéo thủ công.

Nhưng tự mở rộng không đồng nghĩa dữ liệu tự sạch. Một cột có thể trả kết quả trống vì **thiếu dữ liệu**, vì **công thức che lỗi**, hoặc vì một dòng bị lọc khỏi phép tính. Một số 0 hợp lệ có thể bị nhầm thành ô trống; một mã cửa hàng chưa có trong danh mục có thể bị biến thành 0; một kết quả mảng có thể bị chặn bởi ô đang có nội dung. Khi đó dashboard vẫn có thể trông gọn gàng trong khi tổng KPI đã sai.

Bài học thuộc chương **Google Sheets** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Hiểu cách ARRAYFORMULA mở rộng công thức theo hàng và cột trong Google Sheets.
2. Phân biệt **ô trống thật**, chuỗi rỗng, khoảng trắng, giá trị **0** và ô đang chứa lỗi.
3. Tạo công thức mảng có điều kiện để bỏ qua các hàng chưa có dữ liệu.
4. Dùng IFERROR và IFNA đúng phạm vi, tránh che lỗi nguồn hoặc lỗi cấu trúc.
5. Xây cột trạng thái để phân biệt MISSING, INVALID, UNMAPPED, READY và giá trị số hợp lệ.
6. Quản lý vùng kết quả mở rộng, giới hạn phạm vi và kiểm tra hiệu năng khi dữ liệu tăng.
7. Đối soát kết quả mảng với dữ liệu gốc trước khi đưa vào Pivot, biểu đồ hoặc dashboard.

## 2. ARRAYFORMULA là gì và khi nào cần dùng?

Cú pháp:

```excel
=ARRAYFORMULA(array_formula)
```

Đối số array_formula là biểu thức có thể tạo hoặc xử lý một mảng giá trị. Trong Google Sheets, hàm này cho phép nhiều phép toán vốn thường viết cho một ô được áp dụng lên **cả dãy ô**.

Các công thức trong bài dùng dấu phẩy để ngăn cách đối số. Nếu thiết lập Locale của bảng tính yêu cầu dấu chấm phẩy, hãy đổi **dấu ngăn đối số** theo giao diện; không thay các dấu phẩy hoặc dấu chấm nằm bên trong chuỗi dữ liệu.

Giả sử:

| Hàng | A: quantity | B: unit_price |
|---:|---:|---:|
| 2 | 2 | 120.000 |
| 3 | 1 | 85.000 |
| 4 | 3 | 45.000 |

Nếu dùng công thức thường ở C2:

```excel
=A2*B2
```

người dùng thường kéo công thức xuống C3, C4. Với công thức mảng ở C2:

```excel
=ARRAYFORMULA(A2:A4*B2:B4)
```

Google Sheets trả về ba kết quả trong C2:C4:

| Hàng | Kết quả |
|---:|---:|
| 2 | 240.000 |
| 3 | 85.000 |
| 4 | 135.000 |

Chỉ ô C2 chứa công thức; C3 và C4 là kết quả mở rộng của công thức đó. Người dùng không nhập riêng công thức vào từng ô kết quả.

### 2.1. ARRAYFORMULA không phải điều kiện bắt buộc cho mọi hàm trả mảng

Một số hàm Google Sheets vốn đã trả về mảng, ví dụ:

- FILTER trả về các dòng thỏa điều kiện.
- UNIQUE trả về danh sách giá trị duy nhất.
- SORT trả về vùng đã sắp xếp.
- SEQUENCE tạo một mảng số.

Với các hàm này, thường không cần bọc thêm ARRAYFORMULA. Ngược lại, ARRAYFORMULA **không biến mọi hàm đơn ô thành hàm mảng trong mọi trường hợp**; khả năng xử lý mảng phụ thuộc vào hàm và cách viết biểu thức.

### 2.2. Khác biệt với Excel

Google Sheets và Excel hiện đại đều có công thức mảng, nhưng cách triển khai và tương thích không hoàn toàn giống nhau:

| Nội dung | Google Sheets | Excel hiện đại |
|---|---|---|
| Mở rộng kết quả | Kết quả mảng mở rộng sang các ô liền kề | Dynamic array thường spill sang ô liền kề |
| ARRAYFORMULA | Hàm đặc trưng của Google Sheets | Không dùng cùng cơ chế/cú pháp trong Excel |
| Công thức mảng cũ | Dùng ARRAYFORMULA cho nhiều tình huống | Excel cũ có công thức mảng CSE |
| Hàm trả mảng | FILTER, UNIQUE, SORT, ... | Có các hàm tương tự nhưng tên/cú pháp và phiên bản khác nhau |
| Chia sẻ workbook | Công thức chạy trong Google Sheets | Khi xuất sang XLSX, phải kiểm tra lại hàm và kết quả |

Không giả định một công thức Google Sheets có ARRAYFORMULA sẽ chạy nguyên trạng trong Excel, Power BI, Tableau hoặc Looker. Nếu báo cáo đi qua nhiều nền tảng, cần thống nhất **quy tắc dữ liệu và KPI**, rồi kiểm thử cách triển khai ở từng nơi.

## 3. Phân biệt ô trống, chuỗi rỗng, khoảng trắng và số 0

Đây là nền tảng để viết công thức mảng đáng tin cậy. Bốn trường hợp sau có thể nhìn gần giống nhau nhưng ý nghĩa khác nhau:

| Trường hợp | Ví dụ | ISBLANK | A2="" | Ý nghĩa |
|---|---|---:|---:|---|
| Ô trống thật | Chưa nhập gì vào A2 | TRUE | TRUE | Không có nội dung |
| Công thức trả chuỗi rỗng | Công thức IF trả "" | FALSE | TRUE | Có công thức, kết quả hiển thị rỗng |
| Chứa khoảng trắng | Ba dấu cách | FALSE | FALSE | Có ký tự, không phải ô trống |
| Số 0 | 0 | FALSE | FALSE | Giá trị số thực, có thể là kết quả hợp lệ |

### 3.1. ISBLANK và so sánh với chuỗi rỗng

- ISBLANK(A2) chỉ TRUE khi ô thực sự không có nội dung.
- A2="" thường dùng để nhận diện cả ô trống thật và ô có công thức trả chuỗi rỗng.
- LEN(A2)=0 kiểm tra chuỗi rỗng sau khi Sheets chuyển giá trị thành dạng văn bản để tính độ dài.
- LEN(TRIM(A2))=0 có thể phát hiện ô chỉ chứa khoảng trắng thông thường.

Ví dụ:

```excel
=IF(A2="","CHƯA CÓ DỮ LIỆU","CÓ GIÁ TRỊ")
```

Với một ô chứa số 0, điều kiện A2="" không xem số 0 là chuỗi rỗng. Đây là điểm quan trọng khi số 0 có nghĩa như **không phát sinh đơn**, **không có chiết khấu** hoặc **số lượng bằng 0 theo một quy tắc hợp lệ**.

### 3.2. Khoảng trắng thường và NBSP

TRIM loại bỏ khoảng trắng đầu/cuối và rút gọn khoảng trắng thường liên tiếp. Nhưng dữ liệu sao chép từ website hoặc hệ thống khác có thể chứa khoảng trắng không ngắt dòng **NBSP (U+00A0)**. Có thể chuẩn hóa trường hợp phổ biến này bằng:

```excel
=TRIM(SUBSTITUTE(A2,CHAR(160)," "))
```

Không áp dụng làm sạch hàng loạt nếu khoảng trắng có thể là ký tự hợp lệ trong mã nguồn. Nên giữ cột raw, tạo cột chuẩn hóa riêng và ghi nhận quy tắc đã được chủ dữ liệu chấp thuận.

### 3.3. COUNTBLANK và COUNTA không thay thế nhau

- COUNTBLANK(range) đếm ô trống; trong Google Sheets, công thức trả chuỗi rỗng cũng được tính là trống.
- COUNTA(range) đếm các ô có nội dung, kể cả chuỗi, số 0 và công thức trả chuỗi rỗng.
- COUNT(range) chỉ đếm các giá trị số.

Vì vậy, không dùng COUNTA để kết luận có bao nhiêu giao dịch hợp lệ nếu vùng còn chứa công thức trả chuỗi rỗng, nhãn trạng thái hoặc mã định danh.

## 4. Công thức mảng đầu tiên: tính tiền nhưng bỏ qua hàng chưa có dữ liệu

Giả sử sheet Sales có:

| Hàng | A: record_id | B: quantity | C: unit_price_vnd |
|---:|---|---:|---:|
| 2 | TX-001 | 2 | 120.000 |
| 3 | TX-002 | 1 | 85.000 |
| 4 | *(trống)* | *(trống)* | *(trống)* |
| 5 | TX-003 | 3 | 45.000 |

Nếu viết:

```excel
=ARRAYFORMULA(B2:B*C2:C)
```

Google Sheets sẽ cố tính toàn bộ phạm vi. Các hàng chưa có giao dịch có thể tạo kết quả 0 hoặc gây nhiễu trong vùng báo cáo, tùy dữ liệu và cách biểu thức được đánh giá.

Một công thức có điều kiện:

```excel
=ARRAYFORMULA(IF(A2:A="","",B2:B*C2:C))
```

Ý nghĩa:

1. Nếu record_id rỗng, trả chuỗi rỗng.
2. Nếu có record_id, nhân số lượng với đơn giá.
3. Khi có bản ghi mới ở dưới, công thức tiếp tục tính trong phạm vi mở.

Kết quả mong đợi:

| Hàng | line_amount_vnd |
|---:|---:|
| 2 | 240.000 |
| 3 | 85.000 |
| 4 | *(trống)* |
| 5 | 135.000 |

**Giới hạn của công thức đơn giản:** nếu record_id có nhưng số lượng hoặc đơn giá bị thiếu, phép nhân có thể trả 0 hoặc kết quả không đúng ý nghĩa nghiệp vụ. Công thức này chỉ phù hợp khi các cột đầu vào đã được kiểm tra đầy đủ.

## 5. Không biến ô thiếu thành số 0

Một sai lầm thường gặp là viết:

```excel
=ARRAYFORMULA(IFERROR(B2:B*C2:C,0))
```

Khi phép nhân gặp lỗi, công thức trả 0. Người đọc có thể hiểu rằng giao dịch có giá trị bằng 0, trong khi thực tế có thể là:

- Số lượng đang thiếu.
- Đơn giá chứa chuỗi không chuyển được thành số.
- Một ô nguồn có lỗi #N/A hoặc #VALUE!.
- Tham chiếu tới vùng bị xóa hoặc đổi cấu trúc.

**Giá trị 0 và dữ liệu không xác định không thể thay thế nhau.**

Ví dụ:

| record_id | Quantity | Unit price | Kết quả nghiệp vụ |
|---|---:|---:|---|
| TX-010 | 0 | 50.000 | 0 hợp lệ nếu số lượng 0 được nguồn xác nhận |
| TX-011 | *(trống)* | 50.000 | Thiếu số lượng, chưa tính |
| TX-012 | 2 | *(trống)* | Thiếu đơn giá, chưa tính |
| TX-013 | 2 | abc | Đơn giá không hợp lệ, chưa tính |

Nên tạo **cột trạng thái** để giải thích vì sao một dòng chưa có giá trị tính toán, thay vì dùng IFERROR(...,0) làm sạch màn hình.

## 6. IFERROR và IFNA: bắt đúng lỗi cần xử lý

Google Sheets có hai hàm thường dùng:

```excel
=IFERROR(value, value_if_error)
=IFNA(value, value_if_na)
```

| Hàm | Bắt lỗi nào? | Trường hợp phù hợp |
|---|---|---|
| IFERROR | Nhiều loại lỗi như #N/A, #VALUE!, #REF!, #DIV/0!, #NAME? | Bao quanh một phép chuyển đổi có thể lỗi đã được phân loại |
| IFNA | Chỉ lỗi #N/A | Tra cứu không tìm thấy khóa, trong khi muốn các lỗi khác vẫn hiện |

### 6.1. Dùng IFNA cho tra cứu không tìm thấy

Giả sử A2:A là mã cửa hàng và StoreMaster!A:B là danh mục mã – tên cửa hàng:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    IFNA(
      VLOOKUP(A2:A,StoreMaster!A:B,2,FALSE),
      "UNMAPPED"
    )
  )
)
```

Nếu mã không có trong danh mục, kết quả là UNMAPPED. Nếu có lỗi cấu trúc khác như tham chiếu không hợp lệ, lỗi đó vẫn có thể hiện ra để người quản lý điều tra.

VLOOKUP lấy kết quả khớp đầu tiên. Nếu danh mục có mã trùng, công thức này không tự cảnh báo; cần kiểm tra tính duy nhất của master trước khi dùng.

### 6.2. Khi nào dùng IFERROR?

Ví dụ, một cột số tiền nhập dạng văn bản có thể cần chuyển bằng VALUE:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    IFERROR(VALUE(B2:B),"")
  )
)
```

Đây là ví dụ về **chuyển kiểu có thể thất bại**. Nhưng nếu chỉ trả chuỗi rỗng, người dùng không phân biệt được ô thiếu với chuỗi sai. Cần một cột trạng thái riêng như MISSING, TEXT_NUMBER, INVALID_TEXT.

### 6.3. Không che lỗi tham chiếu bằng IFERROR toàn cột

Không nên dùng:

```excel
=ARRAYFORMULA(IFERROR(VLOOKUP(A2:A,StoreMaster!A:B,2,FALSE),""))
```

nếu mục tiêu là phát hiện mọi vấn đề. Công thức này có thể che cả #REF! do xóa sheet, lỗi tên vùng hoặc lỗi dữ liệu. Khi cần xử lý trường hợp không tìm thấy, ưu tiên IFNA; lỗi khác nên được giữ lại hoặc ghi vào trạng thái riêng.

## 7. Xây cột trạng thái trước cột kết quả

Một bảng dữ liệu BI tốt không chỉ có cột kết quả tính toán. Nó nên có cột **status** cho biết dòng có đủ điều kiện để dùng trong KPI hay không.

Ví dụ các trạng thái:

| Trạng thái | Ý nghĩa | Có tính vào KPI chính thức? |
|---|---|---|
| READY | Mã, số lượng và đơn giá đều hợp lệ | Có |
| READY_TEXT_PRICE | Đơn giá là chuỗi số và đã chuyển đổi theo locale | Có sau khi kiểm tra quy tắc parse |
| MISSING_RECORD_ID | Thiếu mã giao dịch | Không |
| MISSING_STORE | Thiếu mã cửa hàng | Không |
| UNMAPPED_STORE | Mã cửa hàng không có trong master | Chưa |
| DUPLICATE_MASTER | Mã xuất hiện nhiều lần trong danh mục | Chưa |
| MISSING_QTY | Thiếu số lượng | Không |
| INVALID_QTY | Số lượng không phải Number hợp lệ | Không |
| MISSING_PRICE | Thiếu đơn giá | Không |
| INVALID_TEXT | Đơn giá dạng Text nhưng không chuyển được | Không |
| SOURCE_ERROR | Ô nguồn đang chứa lỗi | Không |

**Thứ tự kiểm tra có ý nghĩa.** Ví dụ, nếu mã cửa hàng chưa ánh xạ và đơn giá cũng lỗi, cột trạng thái chính có thể hiển thị lỗi ưu tiên đầu tiên; các cột kiểm tra riêng vẫn nên giữ đủ thông tin để không mất lỗi thứ hai.

## 8. Ví dụ xuyên suốt: tính tiền theo ARRAYFORMULA với dữ liệu chưa hoàn hảo

### 8.1. Dữ liệu đầu vào

Giả sử worksheet SalesRaw có các cột:

| Cột | Tên | Kiểu mong muốn |
|---|---|---|
| A | record_id | Text, khóa giao dịch |
| B | store_code | Text, mã cửa hàng 6 chữ số |
| C | quantity | Number, không âm trong ví dụ |
| D | unit_price_raw | Number hoặc Text số theo locale |

Danh mục StoreMaster có:

| store_code (Text) | store_name |
|---|---|
| 000123 | Cửa hàng A |
| 000124 | Cửa hàng B |
| 000125 | Cửa hàng C |

Dữ liệu giao dịch giả định:

| record_id | store_code | quantity | unit_price_raw | Ghi chú |
|---|---|---:|---:|---|
| TX-001 | 000123 | 2 | 120000 | Số thật |
| TX-002 | 000124 | 1 | 85000 | Số thật |
| TX-003 | 000123 | *(trống)* | 50000 | Thiếu số lượng |
| TX-004 | 000125 | 3 | "45000" | Chuỗi số |
| TX-005 | 000999 | 1 | 30000 | Mã cửa hàng chưa ánh xạ |
| TX-006 | 000124 | 0 | 50000 | Số lượng 0 hợp lệ theo giả định |
| *(trống)* | 000124 | 2 | 40000 | Thiếu mã giao dịch |
| TX-008 | 000123 | 1 | "abc" | Đơn giá sai |

Trong ví dụ, các mã cửa hàng được nhập dạng **Text** và danh mục đã được xác nhận không trùng. Các dòng có mã 000999 chưa có trong master. Chuỗi 45000 là Text nhưng chuyển được bằng VALUE theo locale của bảng tính; abc không chuyển được.

### 8.2. Thêm cột kiểm tra

Tạo các cột kết quả ở bên phải:

| Cột | Tên | Mục đích |
|---|---|---|
| E | row_present | Phân biệt hàng hoàn toàn rỗng với hàng có dữ liệu |
| F | store_match_count | Đếm số bản ghi master khớp mã |
| G | price_status | Phân loại kiểu đơn giá |
| H | row_status | Kết luận dòng có đủ điều kiện không |
| I | unit_price_num | Đơn giá sau chuyển đổi |
| J | candidate_amount | Giá trị tính được về mặt số học trước cổng nghiệp vụ |
| K | accepted_amount | Chỉ tính dòng được phép đưa vào KPI |

Các công thức dưới đây đặt **một lần ở hàng 2** và để vùng kết quả phía dưới trống.

### 8.3. Nhận diện hàng có dữ liệu

Tại E2:

```excel
=ARRAYFORMULA(
  IF(
    IFERROR(A2:A="",FALSE)*
    IFERROR(B2:B="",FALSE)*
    IFERROR(C2:C="",FALSE)*
    IFERROR(D2:D="",FALSE),
    "",
    "PRESENT"
  )
)
```

Nếu cả bốn trường đều rỗng, công thức trả chuỗi rỗng. Nếu một trường có lỗi, IFERROR(...,FALSE) khiến hàng được xem là có nội dung để không âm thầm bỏ qua lỗi nguồn.

### 8.4. Đếm số mã cửa hàng khớp trong master

Tại F2:

```excel
=ARRAYFORMULA(
  IF(
    E2:E="",
    "",
    IFERROR(
      COUNTIF(StoreMaster!$A$2:$A$100,B2:B),
      0
    )
  )
)
```

Diễn giải:

- 0: không tìm thấy mã.
- 1: có đúng một dòng danh mục khớp.
- Lớn hơn 1: master có mã trùng.

Hai phía phải cùng chuẩn **Text**. Một mã có số 0 đầu không nên bị đổi thành Number rồi định dạng lại cho giống; cần kiểm tra ISTEXT và độ dài của mã ở cả bảng giao dịch và master.

### 8.5. Phân loại đơn giá

Tại G2:

```excel
=ARRAYFORMULA(
  IF(
    E2:E="",
    "",
    IF(
      ISERROR(D2:D),
      "SOURCE_ERROR",
      IF(
        D2:D="",
        "MISSING_PRICE",
        IF(
          ISNUMBER(D2:D),
          "NUMBER_OK",
          IF(
            IFERROR(ISNUMBER(VALUE(D2:D)),FALSE),
            "TEXT_NUMBER",
            "INVALID_TEXT"
          )
        )
      )
    )
  )
)
```

ISNUMBER xác nhận số thật; VALUE thử chuyển chuỗi số theo locale của Google Sheets. Nếu chuỗi không thể chuyển, trạng thái là INVALID_TEXT. Nếu ô chứa lỗi nguồn, trạng thái là SOURCE_ERROR.

**Lưu ý về locale:** VALUE("45000") không gây nhập nhằng, nhưng chuỗi "1.250,50" và "1,250.50" có thể được hiểu khác theo thiết lập khu vực. Kiểm tra **File → Settings → Locale** và hợp đồng dấu thập phân/dấu nhóm của nguồn. Không tự thay dấu chấm/phẩy hàng loạt khi chưa xác định định dạng.

### 8.6. Phân loại trạng thái toàn dòng

Tại H2:

```excel
=ARRAYFORMULA(
  IF(
    E2:E="",
    "",
    IF(
      ISERROR(A2:A),
      "SOURCE_ERROR",
      IF(
        A2:A="",
        "MISSING_RECORD_ID",
        IF(
          ISERROR(B2:B),
          "SOURCE_ERROR",
          IF(
            B2:B="",
            "MISSING_STORE",
            IF(
              F2:F=0,
              "UNMAPPED_STORE",
              IF(
                F2:F>1,
                "DUPLICATE_MASTER",
                IF(
                  ISERROR(C2:C),
                  "SOURCE_ERROR",
                  IF(
                    C2:C="",
                    "MISSING_QTY",
                    IF(
                      ISNUMBER(C2:C),
                      IF(
                        G2:G="NUMBER_OK",
                        "READY",
                        IF(
                          G2:G="TEXT_NUMBER",
                          "READY_TEXT_PRICE",
                          G2:G
                        )
                      ),
                      "INVALID_QTY"
                    )
                  )
                )
              )
            )
          )
        )
      )
    )
  )
)
```

Đây là trạng thái ưu tiên đầu tiên theo thứ tự: lỗi nguồn → thiếu ID → thiếu mã cửa hàng → unmapped/duplicate → lỗi số lượng → trạng thái đơn giá. Cột price_status vẫn giữ thông tin đơn giá để người kiểm tra thấy thêm vấn đề nếu một dòng có nhiều lỗi.

Ví dụ không chấp nhận quantity âm trong bài này. Nếu nghiệp vụ dùng số lượng âm cho trả hàng hoặc điều chỉnh, cần một loại sự kiện và công thức riêng, không áp dụng máy móc điều kiện hiện tại.

### 8.7. Chuyển đơn giá sang Number

Tại I2:

```excel
=ARRAYFORMULA(
  IF(
    E2:E="",
    "",
    IF(
      ISERROR(D2:D),
      "",
      IF(
        D2:D="",
        "",
        IF(
          ISNUMBER(D2:D),
          D2:D,
          IFERROR(VALUE(D2:D),"")
        )
      )
    )
  )
)
```

Cột này giữ số thật, chuyển chuỗi số thành Number theo locale và để trống khi không chuyển được. **Không dùng riêng cột này để xác định dòng hợp lệ**; phải kết hợp với row_status.

### 8.8. Tính số tiền ứng viên và số tiền được chấp nhận

Tại J2, tính số tiền có thể tính về mặt số học khi quantity và unit price đều là Number:

```excel
=ARRAYFORMULA(
  IF(
    E2:E="",
    "",
    IF(
      ISNUMBER(C2:C)*ISNUMBER(I2:I),
      C2:C*I2:I,
      ""
    )
  )
)
```

Tại K2, chỉ tính các dòng đã qua cổng:

```excel
=ARRAYFORMULA(
  IF(
    (H2:H="READY")+(H2:H="READY_TEXT_PRICE"),
    C2:C*I2:I,
    ""
  )
)
```

Hai cột có mục đích khác nhau:

- candidate_amount giúp phát hiện số tiền **có thể tính được** nhưng chưa chắc được phép dùng.
- accepted_amount chỉ đưa vào KPI những dòng có ID, mã cửa hàng, số lượng và giá hợp lệ.

Không coi tổng candidate_amount là doanh thu được duyệt.

## 9. Kết quả của ví dụ và đối soát

Sau khi áp dụng các công thức:

| record_id | store_code | quantity | unit_price_num | row_status | candidate_amount | accepted_amount |
|---|---|---:|---:|---|---:|---:|
| TX-001 | 000123 | 2 | 120.000 | READY | 240.000 | **240.000** |
| TX-002 | 000124 | 1 | 85.000 | READY | 85.000 | **85.000** |
| TX-003 | 000123 | *(trống)* | 50.000 | MISSING_QTY | *(trống)* | *(trống)* |
| TX-004 | 000125 | 3 | 45.000 | READY_TEXT_PRICE | 135.000 | **135.000** |
| TX-005 | 000999 | 1 | 30.000 | UNMAPPED_STORE | 30.000 | *(trống)* |
| TX-006 | 000124 | 0 | 50.000 | READY | 0 | **0** |
| *(trống)* | 000124 | 2 | 40.000 | MISSING_RECORD_ID | 80.000 | *(trống)* |
| TX-008 | 000123 | 1 | *(trống)* | INVALID_TEXT | *(trống)* | *(trống)* |

### 9.1. Tổng số dòng theo trạng thái

| Trạng thái | Số dòng |
|---|---:|
| READY | 3 |
| READY_TEXT_PRICE | 1 |
| MISSING_QTY | 1 |
| UNMAPPED_STORE | 1 |
| MISSING_RECORD_ID | 1 |
| INVALID_TEXT | 1 |
| **Tổng** | **8** |

### 9.2. Đối soát tiền

```text
Accepted amount:
240.000 + 85.000 + 135.000 + 0
= 460.000 VND

Candidate amount có thể tính:
240.000 + 85.000 + 135.000 + 30.000 + 0 + 80.000
= 570.000 VND

Phần tính được nhưng chưa đủ điều kiện:
30.000 (UNMAPPED_STORE) + 80.000 (MISSING_RECORD_ID)
= 110.000 VND

570.000 = 460.000 + 110.000 VND.
```

**460.000 VND là tổng của bốn dòng đã qua cổng trong bộ mẫu**, không tự động là doanh thu cuối cùng của doanh nghiệp. TX-003 thiếu số lượng; TX-008 có đơn giá không hợp lệ; TX-005 chưa ánh xạ cửa hàng; một dòng thiếu mã giao dịch. Cần xử lý các ngoại lệ và đối chiếu số dòng với nguồn trước khi công bố tổng đầy đủ.

Số 0 ở TX-006 vẫn được giữ vì **quantity = 0 là giá trị Number hợp lệ theo giả định bài tập**. Nếu thay điều kiện C2:C="" bằng kiểm tra C2:C=0, công thức có thể loại nhầm dòng này.

## 10. ARRAYFORMULA với vùng mở rộng và hàng mới

Một lợi ích của ARRAYFORMULA là dùng dải mở:

```excel
=ARRAYFORMULA(IF(A2:A="","",B2:B*C2:C))
```

A2:A tham chiếu từ hàng 2 đến cuối cột. Khi người dùng thêm bản ghi mới ở hàng dưới, công thức có thể áp dụng tiếp.

### 10.1. Dải mở và dải giới hạn

| Cách tham chiếu | Ví dụ | Ưu điểm | Rủi ro |
|---|---|---|---|
| Dải mở | A2:A | Dễ nhận dòng mới | Có thể làm bảng tính tính toán trên rất nhiều hàng trống |
| Dải giới hạn | A2:A5000 | Giới hạn khối lượng tính | Dòng mới ngoài 5000 không được tính |
| Dải đặt tên | Named range do quản trị workbook định nghĩa | Dễ đọc và quản lý | Phải duy trì phạm vi tên |

Chọn phạm vi theo khối lượng dữ liệu thực tế. Với bảng vài trăm nghìn dòng, nhiều cột ARRAYFORMULA dùng dải mở có thể khiến workbook chậm. Khi đó cân nhắc **bảng dữ liệu trung gian, Apps Script có kiểm soát, BigQuery hoặc pipeline ETL** thay vì nhân bản hàng chục công thức toàn cột.

### 10.2. Công thức đặt trong cột kết quả riêng

Nếu dữ liệu nguồn ở A:D, đặt công thức kết quả ở E hoặc xa hơn. Không đặt công thức trong cột mà chính công thức đang đọc theo cách tạo **tham chiếu vòng**. Ví dụ đặt công thức tại B2 rồi tham chiếu B2:B trong chính biểu thức sẽ gây vòng lặp hoặc lỗi.

### 10.3. Dòng mới ngoài vùng giới hạn

Nếu dùng A2:A5000, cần một kiểm tra phát hiện dòng nguồn mới vượt giới hạn. Có thể dùng bộ đếm:

```excel
=COUNTA(A2:A)
```

và so với số dòng đã được công thức bao phủ. Nếu nguồn tăng đến hàng 5001, mở rộng vùng công thức theo quy trình. Không chỉ tăng vùng vì thấy số liệu bị thiếu mà không ghi lại thay đổi phạm vi.

## 11. Vùng kết quả bị chặn và lỗi #REF!

Một công thức mảng có thể cần điền kết quả vào nhiều ô. Nếu các ô đích đã có dữ liệu, Google Sheets có thể báo lỗi như:

**#REF! Array result was not expanded because it would overwrite data in ...**

Các nguyên nhân thường gặp:

- Có giá trị cũ ở một ô trong vùng kết quả.
- Một ô phía dưới có công thức hoặc chuỗi rỗng do công thức.
- Một ô đã được gộp (merge) trong vùng mở rộng.
- Công thức đặt sai vị trí hoặc vùng kết quả chồng lên bảng khác.
- Công thức tham chiếu vùng có kích thước không tương thích.

### Cách xử lý

1. Chọn ô chứa công thức mảng.
2. Xem thông báo lỗi để xác định ô đang chặn kết quả.
3. Kiểm tra ô chặn có dữ liệu cần giữ hay không; không xóa tự động.
4. Di chuyển dữ liệu hoặc đặt công thức vào một vùng trống khác.
5. Bảo đảm không có công thức thủ công xen vào giữa vùng do ARRAYFORMULA quản lý.
6. Kiểm tra lại số hàng/cột trả về sau khi sửa.

**Không dùng IFERROR để che lỗi #REF! do vùng kết quả bị chặn.** Đây là lỗi bố cục và quản trị vùng tính, cần sửa trực tiếp.

## 12. Công thức mảng và ô trống trong điều kiện IF

Một mẫu rất phổ biến:

```excel
=ARRAYFORMULA(IF(A2:A="","",B2:B*C2:C))
```

Mẫu này phù hợp khi:

- A là khóa bắt buộc để xác định hàng có giao dịch.
- B và C đã được chuẩn hóa kiểu Number.
- Dòng chưa có khóa không được tính.

Nhưng nếu A có ID mà B hoặc C thiếu, phép nhân có thể không biểu đạt đúng tình trạng thiếu. Có thể dùng cột trạng thái trước:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    IF(
      B2:B="",
      "MISSING_QTY",
      IF(
        C2:C="",
        "MISSING_PRICE",
        IF(
          ISNUMBER(B2:B)*ISNUMBER(C2:C),
          "READY",
          "INVALID_VALUE"
        )
      )
    )
  )
)
```

Sau đó tính tiền:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    IF(
      G2:G="READY",
      B2:B*C2:C,
      ""
    )
  )
)
```

Trong ví dụ, cột G là row_status. Khi B hoặc C bằng 0, điều kiện B2:B="" hoặc C2:C="" không loại giá trị 0; chỉ số 0 thực sự vẫn có thể đi qua cổng ISNUMBER.

## 13. Xử lý lỗi tra cứu và khóa không có trong danh mục

Một công thức tra cứu mảng:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    IFNA(
      VLOOKUP(A2:A,StoreMaster!A:B,2,FALSE),
      "UNMAPPED"
    )
  )
)
```

Giả sử mã cửa hàng 000999 không có trong danh mục, kết quả là UNMAPPED. Không nên thay bằng 0 hoặc Khác nếu chưa có chính sách ánh xạ được duyệt.

### 13.1. Trùng khóa trong master

VLOOKUP(...,FALSE) tìm kết quả khớp chính xác, nhưng nếu master có hai dòng cùng mã, nó vẫn có thể trả dòng đầu tiên. Cần kiểm tra số lần xuất hiện:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    COUNTIF(StoreMaster!$A$2:$A$100,A2:A)
  )
)
```

Diễn giải:

- 0: không có mã.
- 1: một dòng master.
- Lớn hơn 1: trùng khóa cần xử lý.

Kiểm tra trùng theo **khóa và thời gian hiệu lực** nếu master lưu lịch sử. Một mã có nhiều phiên bản ở các khoảng ngày khác nhau không nhất thiết là lỗi; vấn đề là có bao nhiêu phiên bản hợp lệ tại ngày giao dịch.

### 13.2. Mã có số 0 đầu

Mã cửa hàng 000123 là **Text**, không phải số 123 được định dạng hiển thị thành sáu chữ số. Nếu một phía là Text và phía kia là Number, phép tra cứu có thể không khớp như kỳ vọng.

Kiểm tra:

```excel
=ISTEXT(B2)
=LEN(B2)
```

Với mã chuẩn sáu chữ số, ISTEXT(B2) phải TRUE và LEN(B2) phải bằng 6. Định dạng số tùy chỉnh không khôi phục các ký tự đã mất khi nhập dữ liệu.

## 14. Locale và chuyển số dạng Text trong ARRAYFORMULA

Google Sheets dùng thiết lập **Locale của bảng tính** để hiểu dấu thập phân, dấu nhóm và ngày. VALUE phụ thuộc vào quy tắc đó.

Ví dụ:

| Chuỗi | Locale Việt Nam (giả định) | Locale Hoa Kỳ (giả định) |
|---|---:|---:|
| 45000 | 45.000 | 45.000 |
| 1.250,50 | 1.250,50 | Có thể không parse như mong đợi |
| 1,250.50 | Có thể không parse như mong đợi | 1.250,50 |

Không áp dụng một công thức VALUE chung cho dữ liệu trộn nhiều chuẩn mà không phân loại nguồn.

### Ví dụ chuyển số có trạng thái

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    IF(
      ISNUMBER(B2:B),
      "NUMBER_OK",
      IF(
        B2:B="",
        "MISSING",
        IF(
          IFERROR(ISNUMBER(VALUE(B2:B)),FALSE),
          "TEXT_NUMBER",
          "INVALID_TEXT"
        )
      )
    )
  )
)
```

Kết quả phân biệt số thật, chuỗi số, giá trị thiếu và chuỗi không hợp lệ. Khi chuyển thành Number, giữ cột raw và không ghi đè dữ liệu gốc.

## 15. ARRAYFORMULA với nhiều cột và kết quả dạng ma trận

Google Sheets có thể tạo một mảng hai chiều bằng cách ghép các vùng trong dấu ngoặc nhọn. Ví dụ:

```excel
=ARRAYFORMULA(
  IF(
    A2:A="",
    "",
    {A2:A,B2:B*C2:C}
  )
)
```

Kết quả gồm hai cột: mã giao dịch và số tiền. Dấu phẩy trong array literal ở ví dụ là dấu nối cột theo cú pháp locale thường dùng; một số thiết lập vùng có thể dùng dấu phân cách mảng khác. Cần kiểm tra công thức theo locale bảng tính.

Với nhiều cột, số hàng của từng vùng phải tương thích. Nếu một vùng dài 1000 hàng và vùng khác chỉ dài 500 hàng, mảng ghép có thể lỗi hoặc tạo kết quả không như mong đợi.

**Không dùng ma trận nhiều cột khi chưa xác định rõ schema.** Nếu cần một bảng báo cáo bền vững, đặt tiêu đề cột riêng và ghi rõ từng cột kết quả.

## 16. Hiệu năng và giới hạn khi dùng vùng mở

Một công thức ARRAYFORMULA với A2:A có thể xử lý rất nhiều hàng trống. Khi workbook có nhiều cột tính, mỗi cột lại tham chiếu toàn bộ cột, thời gian tính toán có thể tăng.

### Quy tắc hiệu năng

1. **Dùng vùng đủ rộng nhưng có giới hạn hợp lý** nếu biết khối lượng dữ liệu dự kiến, ví dụ A2:A10000.
2. Hạn chế lặp lại cùng một phép chuyển đổi nặng trong nhiều công thức; tạo cột trung gian chuẩn hóa một lần.
3. Tránh dùng nhiều hàm biến động như NOW, TODAY, RAND trên vùng lớn nếu không cần thiết.
4. Không ghép toàn bộ cột văn bản lớn thành một chuỗi chỉ để kiểm tra đơn giản.
5. Khi dữ liệu tăng đến hàng trăm nghìn dòng, cân nhắc **BigQuery, Apps Script, SQL hoặc ETL**.
6. Theo dõi thời gian tính lại sau khi thêm dữ liệu và kiểm tra vùng kết quả có còn đủ chỗ.

### Dải mở và dải giới hạn

| Tình huống | Khuyến nghị |
|---|---|
| Dữ liệu vài trăm dòng, cập nhật thường xuyên | Dải mở có thể phù hợp |
| Dữ liệu vài nghìn đến vài chục nghìn dòng | Cân nhắc giới hạn vùng và đo thời gian tính |
| Dữ liệu rất lớn, nhiều phép biến đổi | Chuyển xử lý sang pipeline dữ liệu |
| Cần kiểm toán số dòng đầu vào | Có bộ đếm/expected row count và cổng phát hiện dòng ngoài phạm vi |

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| #REF! vì mảng không mở rộng | Ô đích có dữ liệu hoặc ô gộp | Kiểm tra vùng kết quả, dời dữ liệu, bỏ merge khi phù hợp |
| #VALUE! | Kiểu dữ liệu hoặc kích thước mảng không phù hợp | Kiểm tra từng cột, chiều dài vùng và phép chuyển kiểu |
| #N/A | Tra cứu không tìm thấy mã | Kiểm tra master, kiểu Text/Number, mã và khoảng trắng |
| Tổng bằng 0 bất thường | IFERROR(...,0) che lỗi hoặc ô đầu vào thực sự rỗng | Tách trạng thái và kiểm giá trị nguồn |
| Một số dòng không có công thức kết quả | Vùng công thức bị chặn hoặc tham chiếu giới hạn | Kiểm tra ô công thức gốc, vùng mở rộng và hàng mới |
| Công thức chậm | Dải mở lớn, nhiều phép tính lặp | Giới hạn phạm vi, tạo cột trung gian hoặc chuyển ETL |
| Số 0 biến mất | Điều kiện IF(...=0,"",...) loại nhầm số 0 | Phân biệt blank với zero |
| Dòng mới không được tính | Dải tham chiếu cố định kết thúc trước dòng mới | Mở rộng phạm vi và thêm kiểm tra row count |
| Mã không tra được dù nhìn giống nhau | Một bên Text, bên kia Number hoặc có ký tự ẩn | Kiểm ISTEXT, LEN, chuẩn hóa và đối chiếu master |
| Ô trống bị tính như một giao dịch | Công thức trả chuỗi rỗng nhưng vùng tổng hợp đếm nội dung không đúng kỳ vọng | Dùng status và hàm đếm phù hợp |

### 17.1. Đừng biến mọi lỗi thành ô trống

Ví dụ:

```excel
=ARRAYFORMULA(IFERROR(VLOOKUP(A2:A,StoreMaster!A:B,2,FALSE),""))
```

Nếu sheet master bị xóa hoặc vùng tham chiếu sai, công thức cũng có thể trả chuỗi rỗng. Người dùng sẽ khó biết lỗi đến từ **mã không tồn tại** hay **công thức tham chiếu hỏng**.

Nếu chỉ cần xử lý mã không tìm thấy, dùng IFNA. Nếu cần bắt lỗi parse, tạo cột trạng thái. Nếu lỗi là #REF! do vùng mở rộng bị chặn, sửa bố cục thay vì che lỗi.

### 17.2. Không đếm chuỗi rỗng như một giao dịch

Nếu công thức mảng trả chuỗi rỗng cho các hàng chưa có dữ liệu, hãy dùng khóa giao dịch đã được xác nhận để đếm:

```excel
=COUNTIF(H2:H,"READY")+COUNTIF(H2:H,"READY_TEXT_PRICE")
```

Không dùng COUNTA trên cột kết quả có công thức mảng để kết luận số giao dịch hợp lệ.

## 18. Kiểm thử công thức mảng trước khi phát hành

Một công thức chạy trên ba dòng mẫu chưa chứng minh nó đúng với dữ liệu thật. Cần thử ít nhất các trường hợp:

| Ca kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Dòng hợp lệ có số thật | ID, mã, qty, price đều hợp lệ | READY, tính đúng amount |
| Đơn giá dạng Text số | 45000 | TEXT_NUMBER, chuyển theo locale |
| Số lượng bằng 0 | 0 | Giữ 0 nếu hợp đồng cho phép |
| Ô số lượng trống | Blank | MISSING_QTY, không tính amount |
| Đơn giá trống | Blank | MISSING_PRICE |
| Đơn giá không chuyển được | abc | INVALID_TEXT |
| Mã cửa hàng không có master | 000999 | UNMAPPED_STORE |
| Mã trùng master | Hai dòng cùng mã | DUPLICATE_MASTER |
| Dòng hoàn toàn rỗng | Không có trường nào | Không tạo trạng thái giao dịch giả |
| Hàng có dữ liệu nhưng thiếu ID | ID trống, trường khác có giá trị | MISSING_RECORD_ID |
| Nguồn có lỗi | Ô chứa #N/A hoặc #VALUE! | SOURCE_ERROR hoặc lỗi được ghi rõ |
| Dòng mới được thêm | Thêm hàng sau vùng hiện có | Công thức mở rộng hoặc cảnh báo phạm vi |
| Vùng kết quả bị chặn | Có nội dung trong ô dự kiến mở rộng | Nhận biết #REF!, không che lỗi |

### 18.1. Đối chiếu số dòng và tổng tiền

Trước khi đưa dữ liệu vào PivotTable hoặc dashboard:

- Đếm tổng số dòng nguồn theo batch.
- Đếm số dòng READY và READY_TEXT_PRICE.
- Đếm riêng MISSING, INVALID, UNMAPPED, DUPLICATE và SOURCE_ERROR.
- So sánh tổng tiền được chấp nhận với tổng nguồn độc lập cùng kỳ, cùng đơn vị và trạng thái.
- Kiểm tra dòng mới đã nằm trong phạm vi ARRAYFORMULA.
- Xác minh không có dữ liệu thủ công ghi đè vùng kết quả.

**Không gọi tổng phần hợp lệ là tổng doanh thu cuối cùng** khi còn dòng lỗi hoặc nguồn chưa đủ. Báo cáo có thể hiển thị số tạm, nhưng phải gắn nhãn phạm vi và trạng thái.

## 19. Bài thực hành: xử lý dữ liệu chưa hoàn hảo bằng ARRAYFORMULA

**Tình huống độc lập:** một nhóm BI nhận bảng bán hàng tháng 12/2026 trong Google Sheets. Mỗi dòng là một dòng giao dịch bán. Mã cửa hàng phải là Text sáu chữ số; danh mục cửa hàng đã duyệt gồm 000123, 000124, 000125. Số lượng không âm, giá đơn vị là VND. Chuỗi số được parse theo locale của bảng tính; trong bài này chuỗi 45000 chuyển được thành 45.000 VND. Dữ liệu giả định chưa có xác nhận control totals của toàn doanh nghiệp.

### 19.1. Dữ liệu đầu vào

| record_id | store_code | quantity | unit_price_raw |
|---|---|---:|---:|
| TX-101 | 000123 | 2 | 120000 |
| TX-102 | 000124 | 1 | 85000 |
| TX-103 | 000123 | *(trống)* | 50000 |
| TX-104 | 000125 | 3 | 45000 (Text) |
| TX-105 | 000999 | 1 | 30000 |
| TX-106 | 000124 | 0 | 50000 |
| *(trống)* | 000124 | 2 | 40000 |
| TX-108 | 000123 | 1 | abc |

### 19.2. Yêu cầu

1. Tạo một công thức ARRAYFORMULA để nhận diện hàng có dữ liệu, không tạo trạng thái cho các hàng hoàn toàn rỗng.
2. Đếm số lần mã cửa hàng xuất hiện trong master; phân biệt mã chưa ánh xạ và mã trùng.
3. Phân loại đơn giá thành NUMBER_OK, TEXT_NUMBER, MISSING_PRICE, INVALID_TEXT hoặc SOURCE_ERROR.
4. Tạo row_status để phân biệt dòng hợp lệ, thiếu ID, thiếu số lượng, mã chưa ánh xạ và dữ liệu sai.
5. Tạo unit_price_num, candidate_amount và accepted_amount bằng công thức mảng. Không đổi số 0 hợp lệ thành ô trống.
6. Tính tổng tiền được chấp nhận và phần tiền có thể tính nhưng chưa đủ điều kiện.
7. Giải thích tại sao tổng được chấp nhận chưa phải doanh thu cuối cùng của doanh nghiệp.
8. Nêu cách xử lý khi công thức trả #REF! vì một ô trong vùng kết quả đang có dữ liệu.
9. Đề xuất ít nhất sáu ca kiểm thử trước khi chuyển bảng sang PivotTable hoặc dashboard.

### 19.3. Gợi ý tự đối chiếu

| record_id | row_status | candidate_amount | accepted_amount |
|---|---|---:|---:|
| TX-101 | READY | 240.000 | 240.000 |
| TX-102 | READY | 85.000 | 85.000 |
| TX-103 | MISSING_QTY | *(trống)* | *(trống)* |
| TX-104 | READY_TEXT_PRICE | 135.000 | 135.000 |
| TX-105 | UNMAPPED_STORE | 30.000 | *(trống)* |
| TX-106 | READY | 0 | 0 |
| *(trống)* | MISSING_RECORD_ID | 80.000 | *(trống)* |
| TX-108 | INVALID_TEXT | *(trống)* | *(trống)* |

```text
Số dòng có record_id = 7
Số dòng READY = 3
Số dòng READY_TEXT_PRICE = 1
Số dòng MISSING_QTY = 1
Số dòng UNMAPPED_STORE = 1
Số dòng MISSING_RECORD_ID = 1
Số dòng INVALID_TEXT = 1

Accepted amount:
240.000 + 85.000 + 135.000 + 0
= 460.000 VND

Candidate amount có thể tính:
240.000 + 85.000 + 135.000 + 30.000 + 0 + 80.000
= 570.000 VND

Candidate có thể tính nhưng chưa đủ điều kiện:
30.000 + 80.000 = 110.000 VND

570.000 = 460.000 + 110.000 VND.
```

Số **460.000 VND** là tổng của bốn dòng đủ điều kiện trong mẫu. TX-103 thiếu số lượng, TX-105 chưa ánh xạ cửa hàng, dòng không có record_id và TX-108 có đơn giá sai. Cần xử lý ngoại lệ và đối chiếu nguồn trước khi công bố số cuối kỳ.

## 20. Lỗi tư duy thường gặp và cách thay thế

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Dùng IFERROR(...,0) cho cả cột | Lỗi bị biến thành số 0 | Tạo trạng thái lỗi riêng |
| Dùng IF(A2:A=0,"",...) | Loại nhầm số 0 hợp lệ | Kiểm tra blank bằng A2:A="" hoặc ISBLANK theo ý nghĩa |
| Dùng ISBLANK để phát hiện mọi ô nhìn trống | Không nhận ra công thức trả chuỗi rỗng | Kết hợp A2="", LEN, COUNTBLANK và trạng thái |
| Dùng COUNTA để đếm giao dịch hợp lệ | Đếm cả công thức trả rỗng và nhãn | Đếm theo khóa và trạng thái hợp lệ |
| Bọc mọi lỗi bằng IFERROR | Che cả #REF! và lỗi cấu trúc | Dùng IFNA cho lỗi không tìm thấy; điều tra lỗi khác |
| Đặt dữ liệu thủ công trong vùng kết quả mảng | Gây #REF! vì không thể mở rộng | Dành vùng kết quả riêng |
| Dùng cả cột cho nhiều phép tính nặng | Tính toán chậm | Giới hạn phạm vi hoặc chuyển ETL |
| Chỉ kiểm vài dòng đầu | Bỏ sót hàng mới hoặc dữ liệu bất thường | Thử missing, zero, text, lỗi, duplicate và row mới |
| Chuyển mã ID thành Number | Mất số 0 đầu, hỏng khóa nối | Giữ ID dạng Text |
| Dùng VALUE mà không biết locale | Chuyển sai dấu thập phân/dấu nhóm | Chuẩn hóa locale và hợp đồng nguồn |
| Coi số tiền tính được là số tiền được duyệt | Bỏ qua unmapped/thiếu ID | Phân biệt candidate với accepted |
| Coi ARRAYFORMULA là ETL hoàn chỉnh | Thiếu kiểm soát nguồn, batch và lịch sử | Kết hợp kiểm tra nguồn, log và đối soát |

## 21. Checklist trước khi dùng ARRAYFORMULA trong báo cáo BI

- [ ] Đã xác định rõ **mỗi dòng đại diện cho gì** và khóa giao dịch bắt buộc.
- [ ] Đã phân biệt ô trống thật, chuỗi rỗng, khoảng trắng, NULL và số 0.
- [ ] Mã định danh được giữ **Text**, kể cả khi chỉ chứa chữ số hoặc có số 0 đầu.
- [ ] Số tiền, số lượng và ngày có kiểu dữ liệu đúng, cùng đơn vị và locale được xác nhận.
- [ ] Công thức mảng được đặt ở ô đầu vùng, có **vùng kết quả trống** và không tạo tham chiếu vòng.
- [ ] Dải mở/dải giới hạn được chọn theo khối lượng dữ liệu và có cơ chế phát hiện dòng ngoài phạm vi.
- [ ] Không nhập tay vào các ô thuộc vùng ARRAYFORMULA đang quản lý.
- [ ] Có cột trạng thái phân biệt READY, MISSING, INVALID, UNMAPPED, DUPLICATE và SOURCE_ERROR.
- [ ] IFERROR không biến lỗi quan trọng thành 0 hoặc chuỗi rỗng mà không có trạng thái giải thích.
- [ ] IFNA được dùng cho tình huống không tìm thấy khóa khi cần giữ các lỗi khác hiển thị.
- [ ] Chuỗi số được chuyển theo đúng locale, giữ cột raw và không ghi đè nguồn.
- [ ] Mã master được kiểm tra tồn tại, duy nhất và đúng ngày hiệu lực.
- [ ] Tổng candidate và accepted được phân biệt; ngoại lệ có số dòng và số tiền ảnh hưởng.
- [ ] Đã thử trường hợp số 0, ô trống, công thức trả chuỗi rỗng, chuỗi sai, mã không có master và mã trùng.
- [ ] Đã thử thêm dòng mới, làm mới dữ liệu và trường hợp vùng kết quả bị chặn.
- [ ] Đã đối soát số dòng và tổng tiền với nguồn độc lập trước khi phát hành KPI.
- [ ] Đã kiểm tra tốc độ tính và giới hạn khi workbook tăng kích thước.
- [ ] Nếu xuất sang Excel hoặc nền tảng BI khác, đã kiểm tra lại kiểu dữ liệu, công thức và kết quả.

**Kết luận:** ARRAYFORMULA giúp Google Sheets áp dụng một quy tắc cho nhiều dòng và tự mở rộng kết quả, nhưng một bảng tính BI chỉ đáng tin khi **ô trống, số 0 và lỗi được phân biệt đúng**. Hãy xây trạng thái trước khi tính KPI, giữ dữ liệu raw, dành vùng kết quả riêng, kiểm soát locale và phạm vi, rồi đối soát tổng được chấp nhận với nguồn. Khi đó công thức mảng giúp giảm thao tác thủ công mà vẫn giữ được khả năng giải thích và kiểm toán số liệu.
