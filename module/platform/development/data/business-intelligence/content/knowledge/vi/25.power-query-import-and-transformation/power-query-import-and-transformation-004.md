# Đánh giá kiểu, giá trị trống và lỗi trên mẫu xem trước và toàn bộ dữ liệu

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Sử dụng **Column quality**, **Column distribution** và **Column profile** trong Power Query để đánh giá chất lượng dữ liệu.
2. Phân biệt kết quả phân tích trên **mẫu xem trước 1.000 dòng** với kết quả trên **toàn bộ tập dữ liệu**.
3. Nhận diện đúng kiểu dữ liệu, giá trị null, chuỗi rỗng, khoảng trắng, số 0 và lỗi chuyển đổi.
4. Chuyển kiểu ngày và số theo locale phù hợp; giữ dữ liệu gốc và dấu vết lỗi để kiểm tra.
5. Quyết định khi nào giữ lỗi, đưa lỗi vào bảng ngoại lệ, thay thế có kiểm soát hoặc loại dòng theo quy tắc nghiệp vụ.
6. Đối soát số dòng, tỷ lệ hợp lệ, tổng tiền và ngoại lệ trước khi nạp dữ liệu vào mô hình báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vì sao phải đánh giá chất lượng dữ liệu trước khi biến đổi?

Power Query thường được dùng để nhập, làm sạch và biến đổi dữ liệu từ Excel, CSV, thư mục, cơ sở dữ liệu hoặc dịch vụ trực tuyến. Trước khi tạo báo cáo, người phân tích cần biết:

- Cột ngày có thực sự là kiểu Date hay chỉ là văn bản trông giống ngày?
- Cột doanh thu có phải toàn bộ là Number hay có một số dòng chứa chuỗi như "không rõ"?
- Ô trống là thiếu dữ liệu, không phát sinh, hay công thức trả về chuỗi rỗng?
- Có giá trị lỗi chỉ xuất hiện ở các dòng cuối mà mẫu xem trước chưa chạm tới không?
- Việc chuyển kiểu có làm mất bản ghi hoặc thay đổi tổng doanh thu không?

Một bảng có thể trông sạch trong vài dòng đầu nhưng chứa lỗi ở cuối tệp hoặc trong một tháng ít giao dịch. Nếu chỉ kiểm tra mẫu xem trước, người làm BI có thể phát hành báo cáo thiếu số liệu mà không biết.

**Đánh giá chất lượng dữ liệu là một bước kiểm soát trước khi làm sạch.** Mục tiêu không phải làm cho mọi ô đều có vẻ hợp lệ, mà là phân loại được dữ liệu đúng, dữ liệu thiếu và dữ liệu lỗi; xác định cách xử lý có căn cứ; giữ đủ dấu vết để đối soát.

## 2. Ba công cụ Data Profiling trong Power Query

Trong Power Query Editor, mở thẻ **View** và bật các công cụ:

1. **Column quality** — chất lượng cột.
2. **Column distribution** — phân bố giá trị.
3. **Column profile** — hồ sơ chi tiết của cột.

Các công cụ này có thể giúp phát hiện dữ liệu hợp lệ, trống, lỗi, giá trị phân biệt và một số thống kê. Tên và cách trình bày có thể thay đổi nhẹ giữa Excel Power Query, Power BI Desktop và các phiên bản giao diện.

### 2.1. Column quality: hợp lệ, lỗi và trống

Column quality hiển thị tỷ lệ hoặc số lượng giá trị theo các nhóm chính:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Valid** | Giá trị phù hợp với kiểu dữ liệu và bước xử lý hiện tại | Ngày hợp lệ, số tiền chuyển thành Number |
| **Error** | Giá trị đang là lỗi trong Power Query | Chuỗi "không rõ" không chuyển được sang Number |
| **Empty** | Giá trị null/trống theo cách Power Query nhận diện | Ô nguồn thiếu giá trị |

Tỷ lệ hợp lệ, lỗi và trống giúp trả lời câu hỏi: **cột có bao nhiêu giá trị đang dùng được ở bước hiện tại?**

Ví dụ cột Amount sau khi chuẩn hóa:

- Valid: 8 giá trị.
- Error: 1 giá trị.
- Empty: 3 giá trị.
- Tổng: 12 giá trị.

Tỷ lệ tương ứng là 66,67% hợp lệ, 8,33% lỗi và 25% trống. Đây là tín hiệu để điều tra; chưa phải kết luận 25% giao dịch bị mất doanh thu, vì cần xem nghiệp vụ có yêu cầu trường tiền bắt buộc cho mọi dòng hay không.

**Lưu ý:** Column quality phản ánh dữ liệu tại bước đang được xem. Nếu trước đó đã lọc bỏ lỗi hoặc thay lỗi thành null, công cụ sẽ không còn thấy trạng thái ban đầu. Khi kiểm tra nguồn, hãy chọn bước trước khi làm sạch hoặc giữ một truy vấn kiểm toán riêng.

### 2.2. Column distribution: distinct và unique

Column distribution cho thấy phân bố giá trị và các số đếm:

- **Distinct:** số lượng giá trị khác nhau.
- **Unique:** số lượng giá trị chỉ xuất hiện đúng một lần.

Ví dụ:

| Store | Số lần xuất hiện |
|---|---:|
| A | 4 |
| B | 5 |
| C | 3 |

Có 3 giá trị distinct (A, B, C), nhưng không có giá trị unique vì mỗi cửa hàng xuất hiện nhiều hơn một lần.

Với TxnID, nếu 12 giao dịch có 12 mã khác nhau thì distinct = 12 và unique = 12. Nếu chỉ có 11 mã khác nhau, có thể có mã trùng; cần điều tra vì khóa giao dịch thường phải duy nhất.

**Distinct không đồng nghĩa với unique.** Một mã có thể xuất hiện nhiều lần vẫn chỉ đóng góp một giá trị distinct.

### 2.3. Column profile: thống kê sâu hơn

Column profile cung cấp thông tin chi tiết hơn cho cột được chọn. Tùy kiểu dữ liệu và phiên bản, có thể thấy:

- Count, valid, error và empty.
- Distinct và unique.
- Minimum, maximum, average, standard deviation cho kiểu số phù hợp.
- Độ dài hoặc phân bố giá trị với cột văn bản.
- Biểu đồ tần suất hoặc danh sách giá trị.

Có thể tạo một truy vấn thống kê bằng hàm M `Table.Profile`:

~~~powerquery
Table.Profile(CleanedSales)
~~~

Hàm này tạo bảng thống kê cho các cột của bảng đầu vào. Những thống kê có sẵn phụ thuộc kiểu dữ liệu và phiên bản; tổng tiền dùng để đối soát nên được tính bằng một phép tổng hợp riêng, không mặc định coi là chỉ số Column Profile.

Ví dụ cột AmountVND có thể cho:

| Chỉ số | Kết quả minh họa |
|---|---:|
| Valid | 8 |
| Error | 1 |
| Empty | 3 |
| Minimum | −150.000 |
| Maximum | 2.450.000 |

Không phải mọi loại cột đều có đủ các thống kê trên. Cột text không có Average; cột ngày có Min/Max theo thời gian; lỗi và null cần được kiểm tra riêng.
Tổng **7.300.000 VND** trong tình huống mẫu là số đối soát được tính riêng từ các giá trị hợp lệ.

## 3. Mẫu xem trước 1.000 dòng và toàn bộ dữ liệu

### 3.1. Vì sao mẫu có thể không đại diện?

Trong Power Query Editor, Data Profiling mặc định thường dựa trên **Top 1000 rows** (1.000 dòng đầu). Ở thanh trạng thái phía dưới, có thể thấy tùy chọn **Column profiling based on top 1000 rows**. Người dùng có thể đổi sang **Column profiling based on entire dataset** để phân tích toàn bộ dữ liệu của bước hiện tại.

Ví dụ:

- Tệp CSV có 250.000 dòng giao dịch.
- 1.000 dòng đầu được xuất từ hệ thống đã chuẩn hóa, không có lỗi.
- Một dòng ở cuối tệp có Amount = "không rõ".
- Nếu profile chỉ dựa trên 1.000 dòng đầu, Column quality có thể báo 100% Valid.
- Khi profile toàn bộ dữ liệu, lỗi ở dòng cuối mới xuất hiện.

Mẫu đầu không sai; nó chỉ **không bao phủ toàn bộ tập dữ liệu**. Nếu dữ liệu được sắp theo ngày, lỗi nhập liệu có thể tập trung ở tháng mới nhất và nằm ngoài mẫu.

### 3.2. Cách đổi phạm vi profiling

1. Mở truy vấn trong **Power Query Editor**.
2. Chọn thẻ **View**.
3. Bật Column quality, Column distribution và Column profile.
4. Quan sát thanh trạng thái profiling phía dưới cửa sổ.
5. Mở lựa chọn đang ghi **Column profiling based on top 1000 rows**.
6. Chọn **Column profiling based on entire dataset**.
7. Chờ Power Query hoàn tất đánh giá; kiểm tra lại tỷ lệ lỗi, trống, distinct và các thống kê.

Tên hiển thị có thể khác theo phiên bản. Nếu không thấy tùy chọn, kiểm tra phiên bản Power Query/Excel hoặc Power BI đang sử dụng.

### 3.3. Entire dataset là toàn bộ dữ liệu ở bước nào?

Phạm vi profiling cần được hiểu đúng:

- Nó đánh giá **kết quả của bước truy vấn hiện tại**, không tự quay về dữ liệu gốc trước mọi phép lọc.
- Nếu bước trước đã lọc tháng 11, profile toàn bộ sẽ là toàn bộ dữ liệu còn lại sau bộ lọc tháng 11.
- Nếu bước trước đã Remove Errors, profile sẽ không còn thấy các lỗi đã bị loại.
- Nếu bước trước đã thay null bằng 0, profile sẽ coi các giá trị đó là số 0, không còn nhận biết chúng vốn là thiếu dữ liệu.

Do đó, để kiểm toán nguồn, nên xem profile ở bước gần nguồn trước các thao tác loại dòng, thay lỗi hoặc thay null. Có thể giữ một truy vấn staging/raw và tạo truy vấn tham chiếu cho bước chuẩn hóa.

### 3.4. Khi nào dùng mẫu, khi nào dùng toàn bộ?

| Mục tiêu | Phạm vi phù hợp | Lý do |
|---|---|---|
| Kiểm tra nhanh cấu trúc và kiểu cột khi mới kết nối | Top 1000 rows | Phản hồi nhanh, thuận tiện khi khám phá |
| Xem lỗi hiếm, mã lạ hoặc giá trị ở cuối kỳ | Entire dataset | Tránh bỏ sót lỗi ngoài mẫu |
| Nghiệm thu trước khi phát hành KPI quan trọng | Entire dataset hoặc kiểm tra tương đương tại nguồn | Cần đánh giá toàn bộ phạm vi báo cáo |
| Khám phá nguồn rất lớn, chi phí truy vấn cao | Mẫu trước, sau đó truy vấn kiểm soát tại nguồn | Giảm tải trong giai đoạn khám phá |
| Xác nhận số dòng, khóa trùng và tổng tiền | Toàn bộ phạm vi nghiệp vụ tại nguồn hoặc query có thể đối soát | Cần số kiểm soát đầy đủ |

Không nhất thiết phải profile mọi cột của hàng trăm triệu dòng bằng giao diện. Với nguồn lớn, dùng SQL/warehouse để tính số lượng null, lỗi parse, distinct, min/max và tổng kiểm soát; sau đó dùng Power Query để xem kết quả chi tiết trong phạm vi cần thiết.

## 4. Bộ dữ liệu tình huống: giao dịch bán hàng có giá trị thiếu và sai kiểu

Giả sử nhóm BI nhập một bảng Excel có tên **SalesRaw**. Mỗi dòng là một giao dịch. Đây là dữ liệu **giả định để học**; tiền tính bằng VND.

| TxnID | Store | DateRaw | AmountRaw |
|---|---|---|---|
| T001 | A | 01/11/2026 | 1.250.000 |
| T002 | A | 02/11/2026 | 850.000 |
| T003 | B | 03/11/2026 | *(null)* |
| T004 | B | 04/11/2026 | *(chuỗi rỗng)* |
| T005 | B | 05/11/2026 | *(ba dấu cách)* |
| T006 | C | 06/11/2026 | 2.450.000 |
| T007 | C | 07/11/2026 | không rõ |
| T008 | A | 08/11/2026 | −150.000 |
| T009 | B | 09/11/2026 | 1.100.000 |
| T010 | C | 31/11/2026 | 500.000 |
| T011 | C | *(chuỗi rỗng)* | 300.000 |
| T012 | B | 12/11/2026 | 1.000.000 |

Các quy tắc:

- `AmountRaw` là văn bản ở nguồn để giữ lại nguyên trạng trước khi parse.
- `DateRaw` là văn bản ngày theo dạng ngày/tháng/năm.
- `31/11/2026` không phải ngày hợp lệ vì tháng 11 chỉ có 30 ngày.
- `T007` có tiền dạng văn bản "không rõ", không thể chuyển thành số.
- `T003` là null, `T004` là chuỗi rỗng, `T005` là chuỗi chứa khoảng trắng.
- `T008` là khoản điều chỉnh/hoàn trả hợp lệ, phải giữ dấu âm.
- `T010` có số tiền hợp lệ nhưng ngày lỗi; `T011` có số tiền hợp lệ nhưng thiếu ngày.
- Không tự giả định giá trị trống bằng 0 hoặc loại các khoản âm.

### 4.1. Kiểm soát tổng tiền độc lập

Các giá trị AmountRaw có thể chuyển thành số:

~~~text
1.250.000 + 850.000 + 2.450.000 - 150.000
+ 1.100.000 + 500.000 + 300.000 + 1.000.000
= 7.300.000 VND
~~~

Phân nhóm theo cửa hàng, chưa lọc ngày:

| Store | Tổng các giá trị tiền hợp lệ |
|---|---:|
| A | 1.250.000 + 850.000 − 150.000 = **1.950.000** |
| B | 1.100.000 + 1.000.000 = **2.100.000** |
| C | 2.450.000 + 500.000 + 300.000 = **3.250.000** |
| **Tổng** | **7.300.000 VND** |

Trong cột AmountRaw có:

- 8 giá trị có thể chuyển thành số.
- 1 giá trị không chuyển được ("không rõ").
- 3 giá trị trống theo ý nghĩa sau chuẩn hóa (null, chuỗi rỗng, khoảng trắng).

Trong cột DateRaw có:

- 10 ngày hợp lệ.
- 1 ngày không hợp lệ (31/11/2026).
- 1 ngày trống.

Nếu báo cáo chỉ lấy giao dịch có cả ngày hợp lệ và tiền hợp lệ, T010 và T011 không được đưa vào kỳ tháng 11 cho đến khi xử lý ngoại lệ. Tổng sáu dòng vừa có ngày vừa có tiền hợp lệ trong ví dụ là **6.500.000 VND**.

## 5. Kiểu dữ liệu: nhìn thấy số chưa chắc là Number

Power Query có nhiều kiểu dữ liệu như:

| Kiểu | Dùng cho | Ví dụ |
|---|---|---|
| Text | Mã, tên, nhãn | "T001", "Cửa hàng A" |
| Whole Number | Số nguyên | 12 giao dịch |
| Decimal Number | Số thực | 12,75 |
| Fixed Decimal Number / Currency | Tiền cần độ chính xác cố định | 1.250.000,00 |
| Date | Ngày | 01/11/2026 |
| Date/Time | Ngày và giờ | 01/11/2026 08:30 |
| Date/Time/Timezone | Thời điểm kèm múi giờ | Timestamp có offset |
| True/False | Cờ logic | true/false |
| Any | Chưa xác định hoặc kiểu hỗn hợp | Cột có nhiều loại dữ liệu |

### 5.1. Kiểu Any không có nghĩa là dữ liệu đã sạch

Khi một cột có giá trị số, văn bản và null, Power Query có thể để kiểu **Any** hoặc tự nhận kiểu dựa trên mẫu. Kiểu Any không tự xác minh ý nghĩa dữ liệu và cũng không bảo đảm phép tổng hợp sau đó sẽ đúng.

Ví dụ AmountRaw có:

- "1.250.000" (text)
- "850.000" (text)
- "không rõ" (text)
- null

Nếu chưa chuyển kiểu, cột có thể được profile như văn bản và các giá trị đều được coi là hợp lệ về mặt text. Điều này không có nghĩa "không rõ" là doanh thu hợp lệ; nó chỉ là chuỗi văn bản hợp lệ.

### 5.2. Tự động phát hiện kiểu có thể bỏ sót lỗi hiếm

Khi nhập Excel, CSV hoặc workbook, Power Query có thể tự thêm bước **Changed Type** dựa trên việc nhận diện kiểu. Nếu mẫu đầu có dữ liệu sạch nhưng phần sau có chuỗi khác định dạng, bước chuyển kiểu có thể tạo lỗi ở những dòng không nằm trong mẫu.

Vì vậy:

1. Kiểm tra các bước Source, Promoted Headers và Changed Type.
2. Xem kiểu cột sau khi chuyển.
3. Bật Column quality trên toàn bộ dữ liệu cần nghiệm thu.
4. Mở các dòng Error và kiểm tra dữ liệu gốc.
5. Không xóa lỗi chỉ để bảng có màu xanh hoặc tỷ lệ Valid cao.

## 6. Phân biệt null, chuỗi rỗng, khoảng trắng, số 0 và lỗi

Đây là phần dễ gây sai KPI nhất.

| Giá trị | Bản chất | Ví dụ | Có thể thay bằng 0 không? |
|---|---|---|---|
| null | Không có giá trị | Ô nguồn chưa nhập | Chỉ khi quy tắc nghiệp vụ xác nhận không có phát sinh tương đương 0 |
| Chuỗi rỗng `""` | Text có độ dài 0 | Công thức trả `""` hoặc CSV có field rỗng | Không tự động |
| Khoảng trắng `"   "` | Text có dấu cách/ký tự trắng | Ô chứa dấu cách | Không; cần trim rồi phân loại |
| Số 0 | Giá trị số thực sự bằng 0 | Không phát sinh doanh thu trong kỳ | Giữ là 0 nếu hợp lệ |
| Error | Biểu thức hoặc chuyển kiểu thất bại | "không rõ" khi đổi sang Number | Không; phải giữ nguyên nhân hoặc đưa vào ngoại lệ |

### 6.1. Vì sao null khác 0?

Giả sử một cửa hàng chưa gửi dữ liệu doanh thu. Nếu thay null thành 0, báo cáo có thể diễn giải rằng cửa hàng đã báo cáo và không phát sinh doanh thu. Thực tế là **chưa có dữ liệu**. Hai trạng thái này ảnh hưởng khác nhau đến tỷ lệ hoàn thành báo cáo, bình quân và cảnh báo.

### 6.2. Vì sao chuỗi rỗng khác null?

Chuỗi `""` là một giá trị văn bản, còn null biểu thị không có giá trị. Một công thức Excel có thể trả chuỗi rỗng để tạo giao diện đẹp, nhưng khi nhập vào Power Query, chuỗi đó không nhất thiết tự biến thành null.

### 6.3. Chuẩn hóa khoảng trắng và ký tự điều khiển

Các hàm M hữu ích:

- `Text.Trim(text)`: bỏ khoảng trắng ở đầu và cuối.
- `Text.Clean(text)`: loại ký tự điều khiển không in được.
- `Text.Length(text)`: kiểm tra độ dài chuỗi.

Ví dụ:

~~~powerquery
Text.Trim(Text.Clean([AmountRaw]))
~~~

Sau khi chuẩn hóa, nếu chuỗi còn lại là `""` thì có thể chuyển thành null theo quy tắc dữ liệu:

~~~powerquery
if [AmountClean] = "" then null else [AmountClean]
~~~

Không xóa khoảng trắng bên trong một mã hoặc chuỗi có ý nghĩa nếu nó là thành phần hợp lệ. Hãy xác định quy tắc chuẩn hóa cho từng trường.

## 7. Chuyển kiểu theo locale

### 7.1. Vì sao locale quan trọng?

Một chuỗi số có thể được viết khác nhau theo vùng:

| Chuỗi | Locale phù hợp | Giá trị dự kiến |
|---|---|---:|
| "1.250.000" | vi-VN | 1.250.000 |
| "1.250,50" | vi-VN | 1.250,50 |
| "1,250,000" | en-US | 1.250.000 |
| "1,250.50" | en-US | 1.250,50 |

Nếu dùng sai locale, dấu chấm và dấu phẩy có thể bị diễn giải sai hoặc tạo Error. Không chỉ dựa vào cách hiển thị ô trong Excel; phải xác định **định dạng văn bản thực tế từ hệ thống nguồn**.

### 7.2. Dùng Change Type → Using Locale

Để chuyển AmountRaw:

1. Chọn cột AmountRaw hoặc cột đã chuẩn hóa khoảng trắng.
2. Chọn **Transform → Data Type → Using Locale** (hoặc menu Change Type tương ứng).
3. Chọn kiểu đích **Whole Number**, **Decimal Number** hoặc **Fixed Decimal Number** theo định nghĩa.
4. Chọn Locale **Vietnamese (Vietnam)** nếu chuỗi theo định dạng vi-VN.
5. Xem trước kết quả; bật Column quality và kiểm tra lỗi trên toàn bộ tập dữ liệu.

Đối với DateRaw:

1. Chọn **Using Locale**.
2. Chọn kiểu **Date**.
3. Chọn locale phù hợp với dạng ngày nguồn, ví dụ Vietnamese (Vietnam) cho dd/MM/yyyy.
4. Kiểm tra ngày không hợp lệ, ngày bị đảo tháng/ngày và giá trị trống.

### 7.3. Ví dụ M với locale

~~~powerquery
Table.TransformColumnTypes(
    PreviousStep,
    {
        {"AmountClean", Int64.Type},
        {"DateClean", type date}
    },
    "vi-VN"
)
~~~

Tham số culture "vi-VN" hướng dẫn Power Query cách diễn giải chuỗi khi chuyển kiểu. Nếu nguồn theo định dạng Hoa Kỳ, cần dùng locale tương ứng thay vì ép tất cả về vi-VN.

## 8. Quy trình Power Query: giữ dữ liệu gốc, chuẩn hóa và gắn trạng thái

### 8.1. Nguyên tắc thiết kế

Không ghi đè mất cột nguồn ngay ở bước đầu. Giữ:

- `DateRaw` và `AmountRaw`: giá trị gốc để truy vết.
- `DateClean` và `AmountClean`: giá trị đã trim/clean và chuẩn hóa.
- `DateStatus` và `AmountStatus`: phân loại VALID, EMPTY hoặc ERROR.

Lợi ích:

- Có thể chứng minh chuỗi gốc đã gây lỗi.
- Phân biệt thiếu dữ liệu với sai định dạng.
- Có thể thống kê ngoại lệ mà không bỏ dòng.
- Dễ đối chiếu sau khi chủ dữ liệu sửa nguồn.

### 8.2. M code minh họa

Giả sử dữ liệu nằm trong Excel Table tên **SalesRaw**, các cột nguồn là TxnID, Store, DateRaw và AmountRaw. Cột DateRaw và AmountRaw được nhập dưới dạng text để giữ nguyên chuỗi trước khi parse.

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesRaw"]}[Content],

    KeepSourceTypes = Table.TransformColumnTypes(
        Source,
        {
            {"TxnID", type text},
            {"Store", type text},
            {"DateRaw", type text},
            {"AmountRaw", type text}
        }
    ),

    AddDateClean = Table.AddColumn(
        KeepSourceTypes,
        "DateClean",
        each
            if [DateRaw] = null
            then null
            else Text.Trim(Text.Clean([DateRaw])),
        type nullable text
    ),

    AddAmountClean = Table.AddColumn(
        AddDateClean,
        "AmountClean",
        each
            if [AmountRaw] = null
            then null
            else Text.Trim(Text.Clean([AmountRaw])),
        type nullable text
    ),

    NormalizeEmptyText = Table.TransformColumns(
        AddAmountClean,
        {
            {"DateClean", each if _ = "" then null else _, type nullable text},
            {"AmountClean", each if _ = "" then null else _, type nullable text}
        }
    ),

    ConvertUsingVietnameseLocale = Table.TransformColumnTypes(
        NormalizeEmptyText,
        {
            {"DateClean", type date},
            {"AmountClean", Int64.Type}
        },
        "vi-VN"
    ),

    AddDateStatus = Table.AddColumn(
        ConvertUsingVietnameseLocale,
        "DateStatus",
        each
            let parsed = try [DateClean]
            in
                if parsed[HasError] then "ERROR"
                else if parsed[Value] = null then "EMPTY"
                else "VALID",
        type text
    ),

    AddAmountStatus = Table.AddColumn(
        AddDateStatus,
        "AmountStatus",
        each
            let parsed = try [AmountClean]
            in
                if parsed[HasError] then "ERROR"
                else if parsed[Value] = null then "EMPTY"
                else "VALID",
        type text
    )
in
    AddAmountStatus
~~~

M code trên:

1. Đọc Excel Table SalesRaw.
2. Giữ nguyên hai trường raw.
3. Tạo cột clean bằng Text.Clean và Text.Trim.
4. Chuẩn hóa chuỗi rỗng thành null.
5. Chuyển kiểu ngày và tiền theo locale vi-VN.
6. Dùng `try ...` để nhận diện lỗi mà không làm mất dòng.
7. Tạo trạng thái riêng cho ngày và tiền.

Nếu một phép chuyển kiểu thất bại, giá trị trong cột DateClean hoặc AmountClean sẽ là Error; `try` cho phép kiểm tra trạng thái lỗi trong cột phân loại. Cột raw vẫn giữ chuỗi ban đầu để điều tra.

**Lưu ý:** nếu cột nguồn đã là Number/Date thực thay vì text, không nên ép nó thành text chỉ để dùng đúng ví dụ. Giữ kiểu nguồn phù hợp và điều chỉnh bước chuẩn hóa cho đúng schema thực tế.

### 8.3. Đếm trạng thái và tách bảng ngoại lệ

Sau khi tạo DateStatus và AmountStatus, có thể tạo truy vấn tham chiếu để đếm:

~~~powerquery
let
    Source = CleanedSales,
    AmountStatusCounts = Table.Group(
        Source,
        {"AmountStatus"},
        {{"Rows", each Table.RowCount(_), Int64.Type}}
    )
in
    AmountStatusCounts
~~~

Tạo bảng ngoại lệ tiền:

~~~powerquery
let
    Source = CleanedSales,
    Exceptions = Table.SelectRows(
        Source,
        each [AmountStatus] <> "VALID"
    )
in
    Exceptions
~~~

Tạo bảng ngoại lệ ngày:

~~~powerquery
let
    Source = CleanedSales,
    Exceptions = Table.SelectRows(
        Source,
        each [DateStatus] <> "VALID"
    )
in
    Exceptions
~~~

Tên `CleanedSales` là tên truy vấn đã lưu trong Power Query; thay bằng tên truy vấn thực tế của workbook. Có thể load bảng ngoại lệ ra worksheet riêng để chủ dữ liệu xem và xử lý.

## 9. Kiểm tra trực tiếp lỗi, giữ lỗi hay loại lỗi?

Power Query cung cấp các thao tác thường gặp:

| Thao tác | Tác dụng | Khi phù hợp |
|---|---|---|
| **Keep Errors** | Giữ lại các dòng có lỗi ở cột được chọn để điều tra | Tạo bảng ngoại lệ hoặc truy vết lỗi |
| **Remove Errors** | Loại các dòng có lỗi ở cột được chọn | Chỉ khi quy tắc nghiệp vụ cho phép loại và đã lưu số dòng bị loại |
| **Replace Errors** | Thay lỗi bằng một giá trị chỉ định | Chỉ khi có quy tắc thay thế rõ ràng và lưu dấu vết |
| `try ... otherwise` | Bắt lỗi trong biểu thức M và trả kết quả thay thế | Phân loại lỗi hoặc tạo cột trạng thái |

### 9.1. Không dùng Remove Errors như một thao tác làm sạch mặc định

Nếu cột Amount có một lỗi chuyển kiểu, chọn Remove Errors có thể xóa cả giao dịch khỏi kết quả. Nếu người dùng không đếm số dòng bị xóa, doanh thu sẽ giảm mà không có dấu vết rõ ràng.

Quy trình tốt hơn:

1. Tạo bản truy vấn lỗi hoặc cột trạng thái trước.
2. Ghi nhận số dòng và TxnID bị lỗi.
3. Xác định nguyên nhân và người chịu trách nhiệm sửa.
4. Chỉ loại khỏi bảng KPI sau khi có quy tắc được phê duyệt.
5. Đối soát tổng trước và sau khi xử lý.

### 9.2. Khi nào thay lỗi bằng null?

Thay Error bằng null có thể phù hợp khi:

- Báo cáo chính chỉ nhận giá trị hợp lệ.
- Bảng ngoại lệ riêng giữ lại mã giao dịch, raw value và thông báo lỗi.
- Người dùng biết số dòng lỗi và không coi null là số 0.
- Có quy trình xử lý và cập nhật lại dữ liệu nguồn.

Không thay Error thành 0 chỉ để hàm SUM chạy được. Làm vậy có thể khiến báo cáo trông đầy đủ nhưng che giấu số tiền chưa xác định.

### 9.3. M code bắt lỗi có chủ đích

Ví dụ:

~~~powerquery
try Number.FromText([AmountRaw], "vi-VN") otherwise null
~~~

Đoạn này trả null khi chuyển đổi thất bại. Nó ngắn nhưng **làm mất phân biệt** giữa giá trị vốn null và chuỗi sai định dạng nếu không có cột trạng thái riêng.

Cách có kiểm soát hơn:

~~~powerquery
let
    parsed = try Number.FromText([AmountRaw], "vi-VN")
in
    if parsed[HasError] then "INVALID_NUMBER"
    else if parsed[Value] = null then "EMPTY"
    else "VALID"
~~~

Đây là biểu thức tạo nhãn trạng thái; cần tạo cột giá trị số riêng nếu muốn dùng cho phép tính.

### 9.4. Các hàm M để giữ hoặc loại dòng lỗi

Giữ các dòng có lỗi ở AmountClean để điều tra:

~~~powerquery
Table.SelectRowsWithErrors(PreviousStep, {"AmountClean"})
~~~

Loại dòng có lỗi ở cột được chỉ định:

~~~powerquery
Table.RemoveRowsWithErrors(PreviousStep, {"AmountClean"})
~~~

Thay lỗi bằng null:

~~~powerquery
Table.ReplaceErrorValues(
    PreviousStep,
    {{"AmountClean", null}}
)
~~~

Các hàm này chỉ thao tác trên lỗi của cột được chỉ định. Trước khi Remove hoặc Replace, hãy tạo bản ngoại lệ hoặc giữ bước nguồn để có thể xác định dòng đã bị ảnh hưởng.

## 10. Đọc kết quả profiling của bộ dữ liệu mẫu

Sau khi chạy quy trình chuẩn hóa ở mục 8, kết quả mong đợi:

### 10.1. Cột AmountClean

| Chỉ số | Số dòng | Tỷ lệ |
|---|---:|---:|
| Valid | **8** | **66,67%** |
| Error | **1** | **8,33%** |
| Empty | **3** | **25,00%** |
| **Tổng** | **12** | **100%** |

Min = **−150.000 VND**; Max = **2.450.000 VND**. Tổng các giá trị hợp lệ = **7.300.000 VND**.

### 10.2. Cột DateClean

| Chỉ số | Số dòng | Tỷ lệ |
|---|---:|---:|
| Valid | **10** | **83,33%** |
| Error | **1** | **8,33%** |
| Empty | **1** | **8,33%** |
| **Tổng** | **12** | **100%** |

Giá trị lỗi là 31/11/2026; giá trị trống là chuỗi rỗng của T011.

### 10.3. Kết quả trên mẫu đầu so với toàn bộ dữ liệu

Giả sử bảng có 1.205 dòng:

- 1.000 dòng đầu đều có ngày và tiền hợp lệ.
- Các dòng 1.001–1.204 hợp lệ.
- Dòng 1.205 có AmountRaw = "không rõ" và DateRaw = "31/11/2026".

| Phạm vi profiling | Amount Error | Date Error | Nhận xét |
|---|---:|---:|---|
| Top 1000 rows | **0** | **0** | Mẫu không có lỗi |
| Entire dataset | **1** | **1** | Lỗi chỉ xuất hiện ở dòng 1.205 |

Nếu chỉ xem mẫu, nhóm BI có thể kết luận sai rằng dữ liệu sạch 100%. Chọn entire dataset làm lộ lỗi ở cuối tập dữ liệu. Đây là lý do cần xác định rõ phạm vi profiling trong bước nghiệm thu.

## 11. Đối soát sau khi lọc dữ liệu hợp lệ

### 11.1. Phạm vi báo cáo

Giả sử báo cáo doanh thu tháng 11 yêu cầu:

- DateStatus = VALID.
- AmountStatus = VALID.
- Ngày hạch toán nằm trong tháng 11/2026.
- Giữ giao dịch âm nếu là hoàn trả đã ghi nhận.

Các dòng T010 và T011 bị loại khỏi báo cáo tháng 11 do ngày lỗi/trống, nhưng vẫn phải xuất hiện trong bảng ngoại lệ. T007 bị loại khỏi tổng tiền vì AmountRaw không chuyển được thành số, nhưng vẫn phải giữ để điều tra.

### 11.2. Kết quả theo cửa hàng trong phạm vi ngày và tiền hợp lệ

| Store | Các dòng được tính | Doanh thu |
|---|---|---:|
| A | T001 + T002 + T008 | **1.950.000 VND** |
| B | T009 + T012 | **2.100.000 VND** |
| C | T006 | **2.450.000 VND** |
| **Tổng báo cáo** | 6 dòng | **6.500.000 VND** |

Tổng 6.500.000 VND khác tổng 7.300.000 VND của mọi giá trị tiền chuyển đổi được vì T010 và T011 có tiền hợp lệ nhưng ngày không hợp lệ/trống. Không được coi phần chênh 800.000 VND là lỗi cộng; đó là hai dòng đang chờ xử lý ngày.

### 11.3. Bảng kiểm soát đầy đủ

| Kiểm soát | Kết quả mong đợi |
|---|---:|
| Tổng số dòng nguồn | **12** |
| Amount VALID | **8** |
| Amount ERROR | **1** |
| Amount EMPTY | **3** |
| Date VALID | **10** |
| Date ERROR | **1** |
| Date EMPTY | **1** |
| Số dòng có cả Date và Amount hợp lệ | **6** |
| Tổng Amount của mọi dòng chuyển được | **7.300.000 VND** |
| Tổng báo cáo tháng 11 có ngày và tiền hợp lệ | **6.500.000 VND** |
| Dòng lỗi tiền | **T007** |
| Dòng lỗi ngày | **T010** |
| Dòng trống ngày | **T011** |

Đếm theo từng cột độc lập không thể thay cho đếm giao nhau. Ví dụ Amount VALID = 8 và Date VALID = 10 không có nghĩa có 8 dòng đủ điều kiện báo cáo; phải kiểm tra **cùng một dòng có cả hai trường hợp lệ**.

## 12. Query folding và hiệu năng khi profile toàn bộ dữ liệu

Khi nguồn là SQL Server, PostgreSQL, BigQuery hoặc một nguồn hỗ trợ query folding, Power Query có thể đẩy một số phép biến đổi về nguồn thay vì tải tất cả dữ liệu về máy trước khi xử lý.

**Query folding** phụ thuộc connector, bước biến đổi và biểu thức M. Không phải mọi thao tác đều fold được. Một số bước thêm custom function, xử lý văn bản phức tạp hoặc kết hợp nguồn có thể làm mất khả năng folding từ bước đó trở đi.

### 12.1. Nguyên tắc giảm tải

1. Lọc theo kỳ và chọn cột cần thiết sớm, nếu điều đó phù hợp với mục tiêu profiling.
2. Dùng bộ lọc trên cột partition ở nguồn lớn.
3. Kiểm tra chỉ báo folding hoặc tùy chọn **View Native Query** nếu connector hỗ trợ.
4. Với hàng trăm triệu dòng, tính null/error/distinct/min/max và tổng kiểm soát tại BigQuery hoặc hệ quản trị trước; chỉ tải bảng kiểm soát nhỏ vào Power Query.
5. Không bật profile toàn bộ mọi cột một cách máy móc nếu nguồn có chi phí truy vấn cao.
6. Ghi lại phạm vi đã profile: toàn bộ nguồn hay toàn bộ kết quả sau filter.

Nếu cần đánh giá **toàn bộ dữ liệu báo cáo tháng 11**, có thể lọc tháng 11 ở nguồn rồi profile toàn bộ kết quả tháng 11. Điều này khác với profile toàn bộ lịch sử nhiều năm; phải ghi rõ phạm vi.

### 12.2. Khi nào profile toàn bộ dữ liệu vẫn chưa đủ?

Profiling không thay thế mọi kiểm tra nghiệp vụ:

- Cột doanh thu có thể 100% Number nhưng dùng sai đơn vị (nghìn đồng thay vì VND).
- Ngày có thể 100% Date nhưng dùng ngày đặt hàng thay vì ngày hạch toán.
- Khóa có thể 100% Text nhưng bị trùng.
- Cột trạng thái có thể không lỗi kiểu nhưng chứa nhãn sai chính tả hoặc giá trị ngoài danh mục.
- Tổng tiền có thể đúng do hai lỗi bù trừ nhau.

Do đó cần kết hợp profiling với **quy tắc dữ liệu, kiểm tra khóa, kiểm tra miền giá trị, đối soát tổng và xác nhận của chủ sở hữu KPI**.

## 13. Checklist nghiệm thu dữ liệu Power Query

### Phạm vi profiling

- [ ] Đã bật Column quality, Column distribution và Column profile.
- [ ] Đã ghi rõ profile đang dựa trên Top 1000 rows hay Entire dataset.
- [ ] Đã kiểm tra ở bước trước khi Remove Errors, Replace Errors hoặc thay null.
- [ ] Với nguồn lớn, đã xác định rõ phạm vi sau filter và chi phí đánh giá.

### Kiểu và giá trị

- [ ] Mỗi cột có kiểu dữ liệu phù hợp với ý nghĩa nghiệp vụ.
- [ ] Đã xác định locale cho số và ngày.
- [ ] Đã phân biệt null, chuỗi rỗng, khoảng trắng và số 0.
- [ ] Đã kiểm tra giá trị âm, biên, ngày không hợp lệ và mã lạ.
- [ ] Không dùng Any như bằng chứng cột sạch.

### Lỗi và ngoại lệ

- [ ] Đã đếm lỗi và dòng trống theo cột.
- [ ] Đã giữ raw value hoặc bản truy vấn nguồn để truy vết.
- [ ] Có bảng ngoại lệ cho lỗi chuyển kiểu.
- [ ] Không Remove Errors hoặc Replace Errors nếu chưa có quy tắc và đối soát.
- [ ] Số dòng trước/sau mỗi bước biến đổi được kiểm tra.

### Báo cáo BI

- [ ] Tổng tiền và số dòng khớp nguồn độc lập.
- [ ] Dòng có cả ngày và tiền hợp lệ được xác định đúng.
- [ ] Khoản âm hợp lệ không bị xóa.
- [ ] Trạng thái thiếu dữ liệu không bị biến thành số 0.
- [ ] Có ghi phạm vi, kỳ, thời điểm refresh và số dòng ngoại lệ.

## 14. Bài thực hành: đánh giá chất lượng bảng giao dịch

Một nhóm BI nhận bảng Excel Table tên **OrdersRaw**, có 10 dòng dữ liệu và các cột:

| TxnID | DateRaw | AmountRaw |
|---|---|---|
| P01 | 01/12/2026 | 500.000 |
| P02 | 02/12/2026 | 250.000 |
| P03 | 03/12/2026 | *(null)* |
| P04 | 04/12/2026 | *(chuỗi rỗng)* |
| P05 | 05/12/2026 | *(hai dấu cách)* |
| P06 | 06/12/2026 | không có số |
| P07 | 31/12/2026 | 700.000 |
| P08 | 31/11/2026 | 100.000 |
| P09 | *(chuỗi rỗng)* | 200.000 |
| P10 | 10/12/2026 | −50.000 |

Quy ước:

- DateRaw và AmountRaw được giữ là text trước khi chuẩn hóa.
- Locale nguồn là vi-VN.
- P08 có ngày không hợp lệ.
- P09 thiếu ngày.
- P10 là khoản điều chỉnh âm hợp lệ.
- Báo cáo chỉ lấy dòng có ngày và tiền hợp lệ.

**Yêu cầu:**

1. Nêu cách bật ba công cụ profiling và chuyển từ Top 1000 rows sang Entire dataset.
2. Phân loại AmountRaw thành null, chuỗi rỗng, khoảng trắng, số hợp lệ và lỗi parse.
3. Phân loại DateRaw thành ngày hợp lệ, ngày lỗi và ngày trống.
4. Viết M code tạo cột AmountClean bằng Text.Trim/Text.Clean và chuyển kiểu theo vi-VN.
5. Giải thích vì sao không thay null, chuỗi rỗng và "không có số" bằng 0.
6. Tính tổng tiền của mọi dòng parse được và tổng báo cáo sau khi chỉ giữ ngày hợp lệ.
7. Đề xuất bảng ngoại lệ và các chỉ tiêu đối soát trước khi load dữ liệu vào mô hình BI.

### Gợi ý tự đối chiếu

- Amount hợp lệ: P01 500.000, P02 250.000, P07 700.000, P08 100.000, P09 200.000, P10 −50.000 = **6 giá trị**, tổng **1.700.000 VND**.
- Amount trống: P03 null, P04 chuỗi rỗng, P05 khoảng trắng = **3 giá trị**.
- Amount lỗi: P06 "không có số" = **1 giá trị**.
- Date hợp lệ: P01–P07 có ngày hợp lệ, P10 có ngày hợp lệ; tổng **8**. P08 lỗi, P09 trống; Date Error **1**, Empty **1**.
- Các dòng có cả Date và Amount hợp lệ: P01, P02, P07, P10 = **4 dòng**; tổng = 500.000 + 250.000 + 700.000 − 50.000 = **1.400.000 VND**.
- P08 có tiền hợp lệ nhưng ngày lỗi nên không vào báo cáo theo kỳ cho đến khi xác minh ngày. P09 có tiền hợp lệ nhưng ngày trống, cũng nằm trong ngoại lệ ngày.
- Bảng ngoại lệ cần giữ TxnID, DateRaw, AmountRaw, trạng thái lỗi, thông điệp lỗi nếu có, người xử lý và trạng thái khắc phục.
- Kiểm tra số dòng nguồn 10 = Amount VALID 6 + Amount EMPTY 3 + Amount ERROR 1; Date VALID 8 + Date EMPTY 1 + Date ERROR 1; đối soát tổng tiền parse được 1.700.000 và tổng đủ điều kiện báo cáo 1.400.000 VND.

## Ghi nhớ

**Mẫu xem trước giúp khám phá nhanh; profiling toàn bộ dữ liệu mới cho biết tình trạng của toàn bộ phạm vi đang xét.** Column quality cho biết valid/error/empty; Column distribution cho biết distinct/unique; Column profile cung cấp thống kê sâu hơn. Hãy phân biệt null, chuỗi rỗng, khoảng trắng, số 0 và lỗi; chuyển kiểu theo locale đúng; giữ raw value và bảng ngoại lệ; không tự xóa lỗi hoặc đổi thiếu dữ liệu thành 0. Cuối cùng, đối soát số dòng, tổng tiền và giao nhau giữa các trường hợp lệ trước khi nạp dữ liệu vào báo cáo BUSINESS_INTELLIGENCE.
