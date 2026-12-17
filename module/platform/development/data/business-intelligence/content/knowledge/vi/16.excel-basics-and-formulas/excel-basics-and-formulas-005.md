# Giữ mã có số 0 đầu và phát hiện số đang lưu dưới dạng văn bản

## 1. Vì sao số 0 đầu và kiểu dữ liệu quan trọng trong BI?

Trong công việc **Business Intelligence (BI)**, một bảng Excel thường chứa đồng thời **mã định danh** và **giá trị để tính toán**. Hai cột có thể cùng trông giống số, nhưng phải xử lý hoàn toàn khác nhau:

- Mã cửa hàng `000123` là **một định danh**. Số 0 ở đầu có thể là một phần bắt buộc của mã theo hệ thống nguồn; không được tự bỏ đi.
- Doanh thu `1250000,50` là **một lượng tiền**. Muốn tính tổng, so sánh kế hoạch và vẽ biểu đồ, Excel cần lưu nó dưới dạng **số thực sự**, không chỉ là chuỗi ký tự trông giống số.

Nếu Excel tự chuyển mã `000123` thành số `123`, phép nối với danh mục cửa hàng dạng văn bản có thể không khớp. Nếu Excel giữ số tiền `"1.250.000,50"` dưới dạng Text, phép `SUM` có thể bỏ qua nó và làm doanh thu báo cáo thấp hơn thực tế. Trong các bảng tổng hợp, hai lỗi có thể xuất hiện **cùng lúc**: sai nhóm cửa hàng và sai tổng tiền.

Đây là bài học thuộc chương **Excel và công thức cơ bản** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung tập trung vào cách nhập, bảo vệ, phát hiện và sửa sai kiểu dữ liệu khi chuẩn bị dữ liệu báo cáo cho **Excel, Power BI, Tableau hoặc Looker**, không chỉ làm cho ô “nhìn đúng” trên màn hình.

Sau bài học, người học có thể:

1. Phân biệt **mã có chữ số**, **giá trị số**, **chuỗi số** và **định dạng hiển thị**.
2. Nhập CSV và bảng nguồn vào Excel mà không làm mất số 0 đầu hoặc làm hỏng mã dài.
3. Dùng `ISTEXT`, `ISNUMBER`, `LEN` và các công cụ kiểm tra kiểu để phát hiện dữ liệu bất thường.
4. Chuyển **số tiền lưu dưới dạng Text** thành Number bằng quy tắc dấu thập phân/dấu nhóm đúng, không chuyển mã định danh.
5. Thiết kế cột **giá trị gốc – giá trị đã chuyển – trạng thái** và bảng ngoại lệ để đối soát.
6. Chuẩn hóa mã nguồn khi tra cứu với `XLOOKUP`, PivotTable, Power Query và mô hình BI.
7. Xử lý tình huống đã mất số 0 đầu hoặc bị mất độ chính xác, biết khi nào phải lấy lại dữ liệu từ nguồn.

## 2. Quy tắc căn bản: mã là Text, số đo là Number

Tên cột hay vẻ ngoài của dữ liệu không quyết định kiểu lưu trữ đúng. Cần căn cứ vào **ý nghĩa nghiệp vụ và phép toán sẽ thực hiện**.

| Trường dữ liệu | Giá trị ví dụ | Kiểu lưu nên dùng | Có cộng/tính trung bình không? | Vì sao? |
|---|---|---|---|---|
| `store_code` | `000123` | **Text** | Không | Mã định danh; số 0 đầu có ý nghĩa |
| `product_sku` | `000045` | **Text** | Không | Ghép mã giữa POS/ERP, có thể chứa chữ sau này |
| `postal_code` | `00123` | **Text** | Không | Mã bưu chính, không phải đại lượng |
| `invoice_number` | `0000000123456789` | **Text** | Không | Có thể dài và cần giữ nguyên từng ký tự |
| `phone_number` | `0912345678` | **Text**, xử lý theo quyền riêng tư | Không | Có số 0 đầu, ký hiệu `+`, không phải đại lượng |
| `quantity` | `25` | Number | Có, nếu cùng đơn vị và grain | Số lượng hàng |
| `unit_price_vnd` | `125000` | Number/decimal phù hợp | Có phép tính số học | Giá tiền |
| `net_sales_vnd` | `1250000,50` | Number/decimal phù hợp | Có, nếu kỳ/phạm vi nhất quán | Giá trị doanh thu |
| `conversion_rate` | `3,2%` | Number lưu ở dạng tỷ lệ | Không cộng % tùy tiện | Phải tính từ tổng tử và mẫu |
| `business_date` | `2026-12-14` | Date | Không cộng số serial ngày | Lọc nhóm theo thời gian |

**Quy tắc nhớ nhanh:** nếu một chuỗi dùng để **nhận diện**, **tra cứu**, **ghép bảng** hoặc **giữ đúng ký tự nguồn**, hãy cân nhắc **Text** ngay cả khi chỉ gồm các chữ số. Nếu đại lượng cần tính cộng/trừ/nhân/chia, hãy kiểm tra để nó trở thành **Number** thực, có đơn vị và quy tắc thập phân rõ ràng.

### Kiểu dữ liệu khác định dạng hiển thị

Một ô có thể lưu **số 123** nhưng sử dụng định dạng tùy chỉnh `000000` để **trông như** `000123`. Khi đó giá trị thực vẫn là **123**. `ISNUMBER` trả TRUE, `ISTEXT` trả FALSE và khi xuất CSV, nối chuỗi hoặc chuyển sang hệ khác có thể không giữ đúng ý tưởng mã `000123`.

Ngược lại, một ô lưu **Text "000123"** có độ dài sáu ký tự; `LEN` trả **6** và phép tra cứu với danh mục Text cùng mã có thể khớp trực tiếp.

**Định dạng số không thay đổi kiểu dữ liệu.** Đổi định dạng sau khi Excel đã làm mất số 0 đầu chỉ thay cách nhìn, không khôi phục nguồn gốc thực sự.

## 3. Excel tự đổi kiểu ở những thời điểm nào?

| Cách dữ liệu đi vào Excel | Rủi ro thường gặp | Cách phòng ngừa |
|---|---|---|
| Gõ `000123` vào ô dạng General | Thành số `123` | Đặt kiểu **Text trước khi gõ** hoặc nhập `'000123` |
| Nháy đúp mở tệp CSV | Excel đoán kiểu và có thể bỏ 0 đầu, đổi ngày, làm tròn mã dài | Dùng **Data → From Text/CSV → Transform Data**, đặt cột mã Text |
| Dán từ website, email hoặc ERP | Có khoảng trắng đặc biệt, số tiền dạng văn bản, mã bị đổi kiểu | Dán vào vùng được chuẩn bị kiểu Text, kiểm tra ngay |
| Power Query tự thêm bước `Changed Type` | Mã có 0 đầu bị ép sang Number trước khi người làm báo cáo nhận ra | Kiểm tra thứ tự Applied Steps, loại/sửa bước suy luận kiểu |
| Dùng Text to Columns mặc định General | Mã Text bị chuyển thành Number | Chọn **Text** cho cột mã tại bước chọn định dạng |
| Copy từ Excel khác và Paste Values | Kiểu/độ chính xác đã sai từ workbook nguồn vẫn theo sang | Kiểm tra nguồn, kiểu và số ký tự, không tin chỉ vẻ ngoài |
| Xuất một workbook ra CSV rồi mở lại | CSV không giữ metadata kiểu Text, định dạng và formula | Khi nhập lại phải áp dụng schema cột một lần nữa |

Đặc biệt, **Excel chỉ giữ tối đa 15 chữ số có nghĩa đối với giá trị số**. Nếu mã dài được Excel hiểu là Number, những chữ số sau giới hạn này có thể bị thay đổi; số 0 đầu cũng có thể mất. Ví dụ mã nguồn `0001234567890123456789` có nhiều hơn 15 chữ số có nghĩa. **Không dùng định dạng số hoặc hàm TEXT để “khôi phục” các chữ số đã bị làm hỏng**. Cách đúng là nhập lại từ bản gốc với kiểu **Text ngay tại bước đọc**.

Với mã khách hàng, số tài khoản, mã hóa đơn dài, đây là vấn đề **toàn vẹn dữ liệu**, không chỉ là chuyện trình bày.

## 4. Cách 1: giữ số 0 đầu khi nhập thủ công

### 4.1. Đặt cột là Text trước khi nhập

Trong Excel:

1. Chọn **cả cột** dự kiến chứa mã cửa hàng/SKU.
2. Ở tab **Home → Number Format**, chọn **Text**.
3. Nhập `000123`, `000124`, `000125`; kiểm tra ô lưu đúng chuỗi sáu ký tự.
4. Tạo tên cột rõ như `store_code` và bổ sung Data Validation nếu có danh sách mã hợp lệ.
5. Kiểm tra bằng `=ISTEXT(A2)` và `=LEN(A2)`.

Nếu đã nhập vào ô General rồi mất số 0, **đổi ô sang Text sau đó không làm trở lại `000123`**. Bạn phải nhập lại mã từ nguồn hoặc chỉ tái dựng theo **quy tắc độ dài đã được xác nhận** ở phần 10.

### 4.2. Dùng dấu nháy đơn khi nhập một vài giá trị

Gõ:

```text
'000123
```

Excel thường dùng dấu nháy đơn đầu tiên làm **ký hiệu nhập Text**, không xem nó là một ký tự của giá trị ô. Ô hiển thị `000123` và lưu giá trị chuỗi `000123`. Cách này hữu ích khi sửa vài ô, **không phải giải pháp xử lý hàng vạn dòng CSV**. Nếu ký tự nháy đơn vốn là một phần của mã nguồn, phải xử lý riêng theo hợp đồng dữ liệu, không tự xóa.

### 4.3. Định dạng Custom `000000` dùng lúc nào?

Chọn Format Cells → Custom → nhập mẫu `000000` có thể làm **số 123** hiển thị thành **000123**, nhưng:

- Kiểu vẫn là Number.
- `=LEN(A2)` trên giá trị số 123 thường cho 3, không phải 6.
- `=ISTEXT(A2)` trả FALSE.
- Các hệ thống khác đọc giá trị có thể nhận 123, không phải 000123.

Chỉ dùng Custom Format **khi mục tiêu thực sự chỉ là trình bày số**, ví dụ đánh số thứ tự tạm trên báo cáo và nguồn cho phép. Với **khóa ghép giữa các hệ thống**, ưu tiên chuỗi Text chuẩn.

## 5. Cách 2: nhập CSV đúng quy trình để bảo vệ ID

Một tệp CSV chỉ chứa nội dung ký tự và dấu phân cách; **nó không mang theo kiểu Excel Text/Number**. Đặt dấu ngoặc kép quanh `"000123"` trong CSV giúp phân tách trường nhưng **không chắc ngăn Excel tự suy kiểu khi mở bằng cách nháy đúp**.

Ví dụ nội dung CSV dùng dấu phẩy làm delimiter:

```csv
order_id,store_code,amount_text
OD-01,"000123","1.250.000,50"
OD-02,"000124","850000"
OD-03,"000125","2.400,75"
```

Giá trị tiền có dấu phẩy thập phân nên được **đặt trong dấu nháy kép CSV** khi delimiter cũng là dấu phẩy; nếu không, cấu trúc cột có thể bị tách sai.

### Quy trình nhập an toàn trên Excel có Power Query

1. Mở một workbook mới, vào **Data → Get Data → From File → From Text/CSV** (hoặc **Data → From Text/CSV**, tùy phiên bản).
2. Chọn tệp nguồn, kiểm tra **encoding UTF-8**, dấu phân cách và xem trước số cột. Nếu thấy số cột sai vì dấu phẩy thập phân, kiểm tra quy tắc dấu nháy và delimiter của file.
3. Chọn **Transform Data** thay vì vội **Load**.
4. Trong Power Query, kiểm tra **Applied Steps**. Nếu có bước tự tạo `Changed Type` đang đổi `store_code`, `order_id` hoặc `customer_id` sang Number, **sửa hoặc xóa bước đó trước khi các giá trị bị chuyển**.
5. Đặt các cột ID thành **Text** ngay khi vẫn còn đủ ký tự từ Source. Kiểm tra ngay `000123` và các mã dài.
6. Giữ `amount_text` dạng Text ở tầng raw; chỉ tại bước riêng mới chuyển sang kiểu số theo dấu thập phân và dấu nhóm được nguồn công bố.
7. Thêm cột trạng thái parse/kiểm tra mã; không xóa những dòng lỗi khi chưa có bảng ngoại lệ.
8. **Close & Load** ra Excel Table hoặc Data Model; kiểm tra lại vài mã mẫu và số tiền trước khi xây PivotTable.

**Điểm kiểm soát quan trọng:** đặt lại kiểu Text **sau khi bước Number đã làm mất 0 đầu** không khôi phục được giá trị. Khi đó phải quay lại bước nguồn chưa bị đổi, hoặc nhập lại file gốc. Không chỉ nhìn biểu tượng `ABC` ở bước cuối rồi kết luận dữ liệu đã an toàn.

Nếu doanh nghiệp cần nạp dữ liệu tự động hằng ngày, nên giữ **query nhập có schema và các bước kiểm tra** để mỗi lần Refresh áp dụng lại quy tắc. Không dựa vào việc một người nhớ đặt kiểu bằng tay sau mỗi lần mở CSV.

## 6. Phát hiện “số đang lưu dưới dạng văn bản” bằng công thức

**Số lưu dạng văn bản** là một chuỗi như `"125000"` hoặc `"1.250.000,50"` mà Excel chưa nhận là Number. Nó có thể có vẻ ngoài giống số, thậm chí căn phải do người dùng định dạng thủ công. Vì thế không kết luận dựa vào căn trái/căn phải hoặc ký hiệu cảnh báo xanh trên ô.

### 6.1. Các hàm kiểm tra kiểu

Giả sử ô `C2` chứa giá trị cần phân loại:

| Công thức | Ý nghĩa | Ví dụ |
|---|---|---|
| `=ISTEXT(C2)` | TRUE nếu giá trị được lưu dạng Text | Chuỗi `"125000"` → TRUE |
| `=ISNUMBER(C2)` | TRUE nếu giá trị là Number (kể cả 0, ngày dưới dạng serial) | Số `125000` → TRUE |
| `=LEN(C2)` | Số ký tự sau khi Excel chuyển sang biểu diễn văn bản để đếm | Mã Text `"000123"` → 6; số 123 → 3 |
| `=TYPE(C2)` | Kiểm tra loại giá trị: thường 1 là Number, 2 là Text, 4 là logic, 16 là lỗi | Hữu ích khi rà soát dữ liệu lẫn kiểu |
| `=COUNT(C2:C8)` | Đếm các giá trị Number thực ở vùng | Bỏ qua nhiều chuỗi số |
| `=COUNTA(C2:C8)` | Đếm ô có giá trị/nội dung, kể cả chuỗi và công thức trả `""` | Không đồng nghĩa số giá trị hợp lệ |
| `=COUNTBLANK(C2:C8)` | Đếm ô trống và thường cả công thức trả chuỗi rỗng `""` | Không phân biệt mất nguồn với không áp dụng |

Ví dụ:

| Giá trị trong C2 | Kiểu thực | `ISTEXT` | `ISNUMBER` | `LEN` |
|---|---|---:|---:|---:|
| `"000123"` | Text | TRUE | FALSE | 6 |
| `123` | Number | FALSE | TRUE | 3 |
| `"850000"` | Text | TRUE | FALSE | 6 |
| `850000` | Number | FALSE | TRUE | 6 |
| `"0"` | Text | TRUE | FALSE | 1 |
| `0` | Number | FALSE | TRUE | 1 |
| Ô rỗng thật | Blank | FALSE | FALSE | 0 |

**`ISTEXT=TRUE` không có nghĩa chắc chắn cột bị lỗi.** Với `store_code`, đó là điều mong muốn; với `amount_vnd` phải xem chuỗi có parse được thành số hợp lệ hay không. Tên cột và hợp đồng dữ liệu quyết định kết luận.

### 6.2. Nhận diện ký tự thừa

Hai chuỗi nhìn giống nhau có thể khác do khoảng trắng:

```text
"000123"       -- đúng 6 ký tự
" 000123 "     -- có khoảng trắng đầu/cuối
"000123 "      -- thừa khoảng trắng cuối
"000123" + NBSP (U+00A0) -- khoảng trắng không ngắt dòng
```

Các hàm liên quan:

- `TRIM(text)` xóa khoảng trắng thông thường ở đầu/cuối và rút gọn khoảng trắng liên tiếp theo cách Excel hỗ trợ.
- `CLEAN(text)` xóa một số ký tự điều khiển không in được, chủ yếu trong tập ASCII đầu; **không loại bỏ mọi ký tự Unicode vô hình**.
- `SUBSTITUTE(text,CHAR(160)," ")` thay khoảng trắng không ngắt dòng U+00A0 thành khoảng trắng thường để xử lý tiếp.
- `LEN` và so sánh chuỗi trước/sau làm sạch giúp tìm ID có ký tự không mong muốn.

Ví dụ:

```excel
=TRIM(SUBSTITUTE(B2,CHAR(160)," "))
```

Không dùng `TRIM` bừa bãi để sửa **nội dung mã nếu khoảng trắng có ý nghĩa theo nguồn**. Nếu chuẩn mã không cho phép khoảng trắng, ghi rõ quy tắc, lưu raw và biến đổi trong cột chuẩn, không ghi đè cột gốc. Nếu dữ liệu có khoảng trắng hẹp U+202F hoặc ký tự vô hình khác, cần kiểm tra riêng với `UNICODE`/`UNICHAR` hoặc công cụ làm sạch phù hợp; `CHAR(160)` không xử lý mọi biến thể Unicode.

## 7. Vì sao SUM, COUNT và phép cộng có thể cho kết quả khác nhau?

Giả sử vùng `D2:D5` có:

| Ô | Nội dung lưu | Kiểu |
|---|---|---|
| D2 | `100` | Number |
| D3 | `"200"` | Text |
| D4 | `50` | Number |
| D5 | `"0"` | Text |

Thông thường:

```excel
=SUM(D2:D5)         // 150: bỏ qua số được lưu dưới dạng Text trong ô tham chiếu
=COUNT(D2:D5)       // 2: chỉ có hai ô Number
=COUNTA(D2:D5)      // 4: cả bốn ô đều có nội dung
```

**Tổng nghiệp vụ dự kiến nếu cả bốn giá trị hợp lệ là 350**, nhưng `SUM` chỉ ra 150. Việc dùng toán tử `+`, `*` hoặc một số hàm khác có thể **ngầm ép chuỗi số thành Number**, khiến hai công thức trên cùng một bảng trả kết quả khác nhau hoặc phát sinh `#VALUE!`.

**Không coi việc cộng “ra một con số” là chứng cứ dữ liệu đã chuẩn.** Hãy chuẩn hóa kiểu ở cột dữ liệu, kiểm tra bản ghi lỗi, rồi mới tổng hợp. Cũng không khắc phục bằng cách chuyển **mọi cột Text** sang Number, vì mã `000123` phải tiếp tục là chuỗi.

## 8. Chuyển chuỗi số sang Number đúng với locale

Để tính toán tiền, cần biết **nguồn dùng dấu nào cho phần thập phân và dấu nào để nhóm nghìn**.

| Chuỗi gốc | Quy tắc nguồn | Giá trị Number đúng |
|---|---|---:|
| `"1.250.000,50"` | Dấu `,` thập phân; dấu `.` nhóm nghìn | **1.250.000,50** |
| `"2.400,75"` | Cùng chuẩn Việt Nam | **2.400,75** |
| `"1,250,000.50"` | Dấu `.` thập phân; dấu `,` nhóm nghìn | **1.250.000,50** |
| `"0"` | Chuỗi số nguyên | **0** |
| `"1.200x"` | Có ký tự ngoài quy tắc | **Lỗi dữ liệu** |
| `""` / ô trống | Không có thông tin | **Thiếu**, không tự bằng 0 |

### 8.1. `VALUE` và `NUMBERVALUE` khác nhau ở đâu?

`VALUE(text)` chuyển chuỗi số theo quy ước mà Excel có thể hiểu từ thiết lập vùng và định dạng. Nó nhanh với dữ liệu đồng nhất với hệ thống hiện tại, nhưng có thể gây bất ngờ khi người nhận dùng một locale khác.

`NUMBERVALUE(text,decimal_separator,group_separator)` cho phép chỉ rõ **dấu phân cách của dữ liệu đầu vào**:

```excel
=NUMBERVALUE("1.250.000,50",",",".")
// Kết quả Number: 1250000,5 (giá trị; cách hiển thị tùy locale)

=NUMBERVALUE("1,250,000.50",".",",")
// Kết quả Number: 1250000,5
```

Trong ví dụ, tài liệu trình bày các công thức theo **tên hàm tiếng Anh và dấu phẩy ngăn đối số**. Trên Excel cấu hình vùng Việt Nam, dấu ngăn đối số có thể là **dấu chấm phẩy**; khi đó công thức tương đương:

```excel
=NUMBERVALUE("1.250.000,50";",";".")
```

**Phải kiểm tra dấu ở file nguồn, không đoán theo máy đang mở Excel.** Chuỗi `"1,234"` có thể biểu diễn 1,234 (một phẩy hai ba bốn) hoặc 1.234 (một nghìn hai trăm ba mươi bốn) tùy hệ thống. Nếu nguồn trộn chuẩn hoặc không có metadata, cần phân loại và hỏi chủ dữ liệu; không tự parse tất cả theo một quy tắc.

### 8.2. Vì sao không dùng `--A2` cho mọi thứ?

`--A2` là cách ép kiểu nhanh trong một số tình huống. Nhưng:

- Nó có thể phụ thuộc quy ước vùng, gây lỗi với dấu nhóm/dấu thập phân khác.
- Nó có thể biến **mã Text** thành Number làm mất số 0 đầu.
- Nếu chuỗi có ký tự ẩn hoặc rỗng, kết quả có thể khác mong đợi.
- Nó không để lại **trạng thái phân loại** giúp biết dòng nào đã sửa, dòng nào lỗi.

Dùng `NUMBERVALUE` hoặc một bước chuyển đổi theo locale **trên cột đại lượng đã xác định**, giữ raw để điều tra. Không dùng phép ép kiểu như phương pháp khám phá xem cột ID “có phải số hay không”.

## 9. Tách giá trị gốc, giá trị chuyển kiểu và trạng thái

Thay vì “chọn cả cột → Convert to Number”, hãy dùng ba trường:

1. `amount_raw`: giá trị nguồn nguyên vẹn, có thể là Text/Number tùy nguồn Excel.
2. `amount_vnd`: giá trị Number sau khi chuyển đổi thành công.
3. `amount_status`: `NUMBER_OK`, `TEXT_NUMBER`, `MISSING` hoặc `INVALID_TEXT`.

Việc tách lớp cho phép nhìn thấy **nguồn đã gửi gì** và **Excel đã thay đổi gì**, đo chất lượng và phát hành có kiểm soát.

### 9.1. Bộ dữ liệu mẫu trong Excel

Giả sử worksheet có:

- Cột `A`: `order_id`, Text.
- Cột `B`: `store_code`, Text 6 chữ số.
- Cột `C`: `amount_raw`, gồm chuỗi số và số thực.
- Cột `D`: cờ `ISTEXT` để kiểm tra kiểu ban đầu.
- Cột `E`: `amount_vnd` sau chuyển đổi.
- Cột `F`: `amount_status`.

| Dòng Excel | order_id (A) | store_code (B) | amount_raw (C) | **Kiểu C** | Diễn giải nguồn |
|---:|---|---|---|---|---|
| 2 | OD-01 | `000123` | `"1.250.000,50"` | Text | Tiền viết theo chuẩn Việt Nam |
| 3 | OD-02 | `000124` | `850000` | Number | Đã là số thật |
| 4 | OD-03 | `000125` | `"2.400,75"` | Text | Chuỗi số thập phân |
| 5 | OD-04 | `000126` | `CHAR(160)&"750.000,25"&CHAR(160)` | Text | Tiền có khoảng trắng không ngắt dòng hai đầu |
| 6 | OD-05 | `000127` | `"1.200x"` | Text | Giá trị không hợp lệ |
| 7 | OD-06 | `000128` | **Ô trống thật** | Blank | Giá trị chưa được nguồn cung cấp |
| 8 | OD-07 | `000129` | `"0"` | Text | **Giá trị 0 hợp lệ** nếu nguồn xác nhận |

Dấu nháy kép trong bảng chỉ để **diễn tả chuỗi Text**, không phải ký tự phải gõ vào ô. Ở dòng 5, hãy tạo nội dung mẫu bằng cách đặt `=CHAR(160)&"750.000,25"&CHAR(160)` vào ô C5 rồi **Paste Values**; như vậy ô C5 là chuỗi có hai NBSP thật. Ở dòng 8, nhập `'0` để buộc kiểu Text.

### 9.2. Công thức kiểm tra và chuyển đổi

Tại `D2`:

```excel
=ISTEXT(C2)
```

Tại `E2`, giữ nguyên giá trị đã là Number; nếu là Text thì chuẩn hóa NBSP, kiểm tra trống và parse theo quy tắc `,` thập phân, `.` nhóm nghìn:

```excel
=IF(
    ISNUMBER(C2),
    C2,
    IF(
        LEN(TRIM(SUBSTITUTE(C2,CHAR(160)," ")))=0,
        "",
        IFERROR(
            NUMBERVALUE(
                TRIM(SUBSTITUTE(C2,CHAR(160)," ")),
                ",",
                "."
            ),
            ""
        )
    )
)
```

Tại `F2`:

```excel
=IF(
    ISNUMBER(C2),
    "NUMBER_OK",
    IF(
        LEN(TRIM(SUBSTITUTE(C2,CHAR(160)," ")))=0,
        "MISSING",
        IF(ISNUMBER(E2),"TEXT_NUMBER","INVALID_TEXT")
    )
)
```

Sao chép `D2:F2` tới dòng 8. Với các môi trường dùng `;` làm dấu ngăn đối số, cần đổi **dấu ngăn đối số** theo Excel đang dùng; các chuỗi `","` và `"."` bên trong `NUMBERVALUE` **không thay đổi** nếu dữ liệu nguồn vẫn dùng chuẩn Việt Nam.

Trong công thức `E2`, kết quả `""` của nguồn rỗng và lỗi parse chỉ để không làm phép cộng gãy; **trạng thái `F2` mới phân biệt hai trường hợp**. Không được gọi `""` là số 0 hoặc lặng lẽ bỏ hai dòng khỏi KPI đã chốt.

### 9.3. Kết quả đúng của bộ mẫu

| order_id | E: amount_vnd | F: amount_status |
|---|---:|---|
| OD-01 | 1.250.000,50 | `TEXT_NUMBER` |
| OD-02 | 850.000,00 | `NUMBER_OK` |
| OD-03 | 2.400,75 | `TEXT_NUMBER` |
| OD-04 | 750.000,25 | `TEXT_NUMBER` |
| OD-05 | — | `INVALID_TEXT` |
| OD-06 | — | `MISSING` |
| OD-07 | 0,00 | `TEXT_NUMBER` |

Kiểm tra:

```text
Số dòng nguồn: 7
NUMBER_OK:     1
TEXT_NUMBER:   4
INVALID_TEXT:  1
MISSING:       1
Các dòng có giá trị Number hợp lệ: 5

Tổng phần hợp lệ =
  1.250.000,50 + 850.000,00 + 2.400,75 + 750.000,25 + 0
  = 2.852.401,50 VND.
```

**Quan trọng:** `2.852.401,50 VND` là **tổng của năm dòng đã chuyển thành công**, **không phải doanh thu cuối cùng của bảy dòng**. OD-05 có lỗi và OD-06 thiếu nguồn. Hai dòng này cần xử lý hoặc có quyết định ngoại lệ được phê duyệt trước khi công bố tổng đủ.

### 9.4. Đếm trạng thái bằng công thức

```excel
=COUNTIF(F2:F8,"NUMBER_OK")
// 1

=COUNTIF(F2:F8,"TEXT_NUMBER")
// 4

=COUNTIF(F2:F8,"INVALID_TEXT")
// 1

=COUNTIF(F2:F8,"MISSING")
// 1

=COUNTIF(F2:F8,"NUMBER_OK")+COUNTIF(F2:F8,"TEXT_NUMBER")
// 5

=SUM(E2:E8)
// 2852401,5: chỉ cộng các ô Number
```

Một cổng kiểm tra minh họa:

```excel
=IF(
    COUNTIF(F2:F8,"INVALID_TEXT")
      + COUNTIF(F2:F8,"MISSING") > 0,
    "CHƯA ĐỦ ĐIỀU KIỆN CHỐT",
    "SẴN SÀNG KIỂM TRA ĐỐI SOÁT"
)
```

Trạng thái **“Sẵn sàng kiểm tra đối soát” chưa có nghĩa “đã chốt”**: vẫn phải kiểm tra mã hợp lệ, số bản ghi kỳ vọng, trùng đơn, ngày, tiền tệ và các control tổng từ nguồn.

## 10. Kiểm tra độ dài và ký tự mã có số 0 đầu

Giả sử mã cửa hàng theo quy ước được chủ dữ liệu xác nhận là **đúng sáu chữ số ASCII, có thể bắt đầu bằng 0**, ví dụ `000123`. Cần kiểm tra:

1. Giá trị là **Text**, không phải Number được format thêm 0.
2. Có **đúng 6 ký tự**, không có ký tự ẩn.
3. Mỗi ký tự thuộc `0–9` theo chuẩn mã, không có dấu cách, dấu chấm, dấu cộng/trừ.
4. Mã thuộc **danh mục cửa hàng được duyệt** tại thời điểm giao dịch.
5. Nếu có nhiều nguồn, mã có **namespace** đủ để tránh hai hệ dùng chung chuỗi nhưng chỉ hai thực thể khác nhau.

### 10.1. Kiểm tra nhanh bằng hàm cơ bản

```excel
=ISTEXT(B2)
// TRUE với mã Text

=LEN(B2)
// 6 nếu mã đúng độ dài

=LEFT(B2,2)
// "00" với mã "000123"

=AND(ISTEXT(B2),LEN(B2)=6)
// Một kiểm tra sơ bộ về kiểu và độ dài
```

Kiểm tra cuối **chưa đủ**, vì `"00A123"` cũng có sáu ký tự. Đừng dùng `ISNUMBER(VALUE(B2))` làm kiểm tra duy nhất cho mã thuần chữ số: việc parse có thể chấp nhận một số ký hiệu/định dạng không được phép, tùy locale.

### 10.2. Kiểm tra đúng sáu chữ số nếu Excel hỗ trợ REGEXTEST

Một số phiên bản Microsoft 365 mới có hàm `REGEXTEST`:

```excel
=AND(ISTEXT(B2),REGEXTEST(B2,"^[0-9]{6}$"))
```

Kết quả TRUE chỉ khi ô là Text và chuỗi khớp **sáu chữ số 0–9**. Hàm này **không có trong mọi bản Excel**. Với phiên bản cũ, có thể kiểm tra nghiêm ngặt bằng Power Query, Data Validation theo danh mục mã hoặc một cột kiểm tra ký tự thiết kế riêng, không giả định REGEXTEST luôn có sẵn.

### 10.3. Chỉ phát hiện sự bất thường, không tự bổ sung 0 thiếu

Ví dụ:

| Giá trị đã nhập | Loại thực | Kết quả kiểm tra sáu chữ số Text | Hành động |
|---|---|---|---|
| `"000123"` | Text | PASS | Tra danh mục nguồn |
| `123` | Number | FAIL | Kiểm tra nhập sai; xin lại mã nguồn nếu chưa chắc |
| `"00123"` | Text, 5 ký tự | FAIL | Hỏi nguồn, không tự đoán độ dài |
| `"00A123"` | Text, có chữ | FAIL theo quy ước sáu chữ số | Kiểm tra có thay đổi chuẩn mã không |
| `"000123 "` | Text, dư khoảng trắng | FAIL | Lưu raw và chuẩn hóa theo quy tắc đã duyệt |
| `"999999"` | Text, sáu chữ số | PASS về cấu trúc | Vẫn phải xác minh mã tồn tại trong master |

**Regex hoặc độ dài chỉ xác minh hình thức mã**, không chứng minh mã đó thực sự thuộc một cửa hàng hợp lệ. Bảng mã master và ngày hiệu lực vẫn là bước quan trọng trước khi nối dữ liệu.

## 11. Có thể “khôi phục” mã đã mất số 0 đầu bằng TEXT không?

Hàm `TEXT` có thể tạo một chuỗi hiển thị độ rộng cố định từ **số đã có**:

```excel
=TEXT(123,"000000")
// "000123" (Text)
```

Đây là **tái dựng theo giả định chuẩn mã**, không phải phục hồi dữ liệu gốc một cách chắc chắn. Chỉ dùng khi **đã có xác nhận rằng**:

- Mọi mã thuộc trường này đều là **sáu chữ số**.
- Phần giá trị số còn giữ được **đúng**, không bị mất độ chính xác.
- Nguồn xác nhận số `123` phải được biểu diễn là `000123` (không phải một mã khác).
- Không có trường hợp mã bắt đầu bằng ký tự khác hay cần phân biệt các chuỗi gốc có cùng giá trị số.

Một công thức minh họa có cổng điều kiện:

```excel
=IF(
    AND(ISNUMBER(A2),A2>=0,A2=INT(A2),A2<1000000),
    TEXT(A2,"000000"),
    "REVIEW"
)
```

Với một hệ mã dài trên 15 chữ số có nghĩa đã bị Excel chuyển thành số, **không có công thức nào biết chắc các chữ số cuối ban đầu là gì**. Cần quay lại tệp gốc/ERP/CRM hoặc bản trích xuất nguyên trạng. Không “sửa đại” bằng `RIGHT("000000"&A2,6)`: công thức này có thể **cắt mất ký tự đầu** của mã dài và che lỗi sai schema.

Khi đã có cột mã chuẩn `store_code_text`, giữ cả `store_code_raw` và `correction_reason`/`source_evidence` nếu việc tái dựng ảnh hưởng đến báo cáo chính thức. Việc sửa mã phải có khả năng kiểm toán.

## 12. Tra cứu, nối bảng và PivotTable: mã phải cùng ý nghĩa và cùng kiểu

Ví dụ bảng giao dịch có mã cửa hàng `"000123"` dạng Text; bảng danh mục cửa hàng có mã `123` dạng Number. Người dùng có thể nhìn thấy cả hai được format là “000123”, nhưng hai bảng đang **khác kiểu và khác giá trị gốc**. Một số hàm tra cứu, điều kiện lọc và thao tác merge có thể không khớp hoặc cho kết quả không nhất quán.

### 12.1. Chuẩn hóa *hai bên* trước khi XLOOKUP

Tạo cột `store_code_text` ở **cả** bảng giao dịch và bảng cửa hàng. Nếu danh mục gốc có mã Text chuẩn:

```excel
=XLOOKUP(
    B2,
    StoreMaster[store_code_text],
    StoreMaster[store_name],
    "KHÔNG TÌM THẤY",
    0
)
```

Đối số `0` ở cuối yêu cầu **so khớp chính xác**. Nhưng `XLOOKUP` không tự sửa sai mã, không khôi phục số 0 và không giải quyết trường hợp hai cửa hàng khác nhau dùng chung mã trong hai nguồn.

Nếu danh mục mã nguồn là Number `123`, chỉ được tạo `store_code_text` bằng `TEXT(...,"000000")` khi **đã xác minh chuẩn sáu chữ số**. Tốt hơn là xin danh mục chuẩn có mã gốc Text ngay từ hệ thống cấp mã.

### 12.2. Các bẫy JOIN và nhóm dữ liệu

| Tình huống | Hậu quả | Kiểm tra |
|---|---|---|
| Giao dịch `000123` Text, master `123` Number | Không match hoặc match phụ thuộc ép kiểu | Kiểm tra kiểu/canonical ID trước nối |
| Master có hai dòng `000123` do hai phiên bản lịch sử | Một giao dịch JOIN thành hai dòng, nhân doanh thu | SCD/hiệu lực ngày, cardinality |
| POS và WEB đều cấp mã `000123` nhưng khác thực thể | Gộp hai đơn/vùng sai | Khóa ghép `source_system + source_id` |
| Một mã có NBSP ở cuối | Tạo hai nhóm Pivot nhìn gần giống | Kiểm tra ký tự, độ dài, raw/clean |
| Không tìm thấy mã và bị gán “Cửa hàng khác” | Che lỗi và sai tỷ trọng | Giữ nhóm `UNMAPPED`, đối soát tiền và xử lý ngoại lệ |

**Đừng lấy một phép JOIN “ra đủ số dòng” làm chứng cứ đã đúng.** Cần kiểm tra không có giao dịch mồ côi, không có giao dịch khớp nhiều mã và **tổng tiền trước/sau JOIN không bị nhân**.

### 12.3. PivotTable khi Amount có Text

Nếu cột tiền chứa cả Number và Text:

- PivotTable có thể **không tổng hợp tiền như mong đợi**, hoặc mặc định sang Count tùy cách nhận diện field.
- Các nhóm mã có kiểu Text/Number khác nhau có thể xuất hiện khác biệt ngay cả khi nhãn nhìn tương tự.
- Refresh có thể làm kết quả thay đổi khi batch mới xuất hiện chuỗi số/locale khác.

Trước khi tạo PivotTable, nên dùng **Excel Table có cột `amount_vnd` kiểu Number và `amount_status`**, kiểm tra mọi ngoại lệ, sau đó mới tạo bảng tổng hợp. Không sửa trực tiếp con số trong PivotTable rồi tin rằng nguồn đã được làm sạch.

## 13. Làm sạch bằng Power Query với trạng thái lỗi rõ ràng

Power Query thuận tiện khi cần xử lý hằng ngày, nạp nhiều file hoặc giữ quy tắc chuyển kiểu tái sử dụng. Các phép xử lý nên xảy ra **sau bước đọc nguyên vẹn ID từ nguồn**.

### 13.1. Ví dụ M để giữ mã và parse số theo locale

Ví dụ minh họa với tệp CSV mã UTF-8 có ba cột `order_id`, `store_code`, `amount_text`. Đường dẫn `C:\DuLieu\orders.csv` là **đường dẫn ví dụ**, phải thay bằng nguồn thực. File phải có cấu trúc CSV hợp lệ, các chuỗi tiền có dấu phẩy thập phân được đặt trong dấu nháy kép nếu delimiter là dấu phẩy.

```powerquery
let
    Source = Csv.Document(
        File.Contents("C:\DuLieu\orders.csv"),
        [Delimiter = ",", Encoding = 65001,
         QuoteStyle = QuoteStyle.Csv]
    ),
    Headers = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    ),
    // Cột mã vẫn là Text trước mọi bước đoán kiểu Number.
    RawTyped = Table.TransformColumnTypes(
        Headers,
        {
            {"order_id", type text},
            {"store_code", type text},
            {"amount_text", type text}
        }
    ),
    CleanAmount = Table.AddColumn(
        RawTyped,
        "amount_clean",
        each if [amount_text] = null then null
             else Text.Trim(
                 Text.Replace(
                     [amount_text],
                     Character.FromNumber(160),
                     " "
                 )
             ),
        type nullable text
    ),
    Parsed = Table.AddColumn(
        CleanAmount,
        "amount_parse",
        each
            if [amount_clean] = null
                or [amount_clean] = ""
            then [status = "MISSING", value = null]
            else
                let v = try Number.FromText(
                    [amount_clean], "vi-VN"
                )
                in if v[HasError]
                   then [status = "INVALID_TEXT", value = null]
                   else [status = "VALID", value = v[Value]]
    ),
    Expanded = Table.ExpandRecordColumn(
        Parsed,
        "amount_parse",
        {"status", "value"},
        {"amount_status", "amount_vnd"}
    ),
    Typed = Table.TransformColumnTypes(
        Expanded,
        {{"amount_status", type text},
         {"amount_vnd", Currency.Type}}
    )
in
    Typed
```

**Giới hạn của ví dụ:**

- Trong Power Query, bước `Source` đọc CSV và `RawTyped` đặt ID thành Text **trước khi có bất kỳ bước ép Number nào**; nếu query gốc đã chuyển ID sang Number trong một bước trước đó, cần quay lại sửa bước ấy.
- `Number.FromText(...,"vi-VN")` giả định **toàn bộ số tiền được biểu diễn theo locale Việt Nam**, như `1.250.000,50`; nếu nguồn dùng chuẩn khác hoặc trộn chuẩn, phải chia luồng và báo ngoại lệ.
- `Currency.Type` trong Power Query là kiểu tiền cố định **bốn chữ số thập phân**. Nếu bài toán cần độ chính xác/thang đo vượt khả năng của kiểu này hoặc hệ BI đích, cần thiết kế kiểu tiền chính xác ở nguồn/kho dữ liệu; **không ép giá trị có độ chính xác lớn sang Number rồi cho rằng có thể khôi phục hoàn toàn**.
- Parse lỗi và thiếu trả `null` nhưng **cột `amount_status` phân biệt**, không biến thành 0.
- Mã nguồn chỉ đúng sau khi kiểm tra **độ dài, miền ký tự, uniqueness, ngày hiệu lực và crosswalk**, không chỉ vì cột có kiểu Text.

### 13.2. Kiểm tra mã sáu chữ số trong Power Query

Nếu cột `store_code` là Text và quy tắc là **đúng sáu chữ số ASCII**:

```powerquery
if [store_code] = null then false
else
    Text.Length([store_code]) = 6
    and Text.Select(
        [store_code], "0123456789"
    ) = [store_code]
```

Đây là biểu thức cho **Custom Column** trả TRUE/FALSE; nó bắt được mã có chữ, dấu cách và mã sai độ dài. Nhưng **không xác minh mã tồn tại trong master**, do đó cần thêm bước **anti join** để liệt kê các mã chưa đối chiếu. Nếu dữ liệu nguồn cho phép Unicode digits hoặc ký hiệu khác, phải sửa quy tắc theo hợp đồng, không tự đổi.

### 13.3. Bảng ngoại lệ và kiểm tra sau Refresh

Nên tách thành:

- **Raw**: giữ nguyên `order_id`, `store_code` và `amount_text` để truy vết.
- **Clean/Validated**: cột mã chuẩn dạng Text, `amount_vnd` là số, có dấu `amount_status`, `batch_id` và ngày nguồn.
- **Quarantine**: dòng invalid, missing hoặc unmapped, có lý do và người xử lý.
- **Summary/Dashboard**: chỉ công bố phần đã đủ điều kiện theo định nghĩa KPI, không âm thầm loại dòng lỗi và xem tổng phần còn lại là toàn bộ.

Với dữ liệu định kỳ, hãy đo **số dòng nguồn = dòng hợp lệ + dòng lỗi + dòng thiếu** theo phạm vi được quy định; đồng thời kiểm tra số đơn duy nhất, tổng tiền và số dòng trùng.

## 14. Khi nguồn đã mất ký tự hoặc đã bị làm tròn: giới hạn khôi phục

Có ba tình huống khác nhau cần xử lý khác nhau:

| Tình huống | Ví dụ | Có thể làm gì? |
|---|---|---|
| **Chưa mất dữ liệu, chỉ đang hiển thị khác** | ID lưu `"000123"` nhưng font/căn lề khiến khó nhìn | Kiểm tra `ISTEXT`, `LEN` và chỉnh cách trình bày |
| **Đã mất 0 đầu nhưng phần số còn đúng** | Excel lưu số `123` thay vì mã `000123` | Chỉ tái dựng theo **độ dài/mapping đã được xác nhận**, giữ bằng chứng |
| **Đã vượt giới hạn chính xác số của Excel** | ID dài bị biến thành Number, chữ số cuối thay đổi | **Lấy lại bản gốc Text** từ nguồn; không thể suy ra chữ số đã mất |

Một lỗi khác là **chuỗi CSV đã có sẵn mã không đầy đủ** do hệ thống xuất không chuẩn. Ngay cả khi Excel nhập Text đúng cách, nó chỉ giữ **đúng giá trị sai đã nhận**; không thể tự đoán mã hợp lệ. Cần quản trị dữ liệu nguồn và đối soát với master.

Không sửa khóa định danh từ dữ liệu cá nhân dựa trên việc “giống họ tên/địa chỉ/số điện thoại”. Việc xác nhận cùng thực thể cần **quy tắc và quyền xử lý phù hợp**, đặc biệt khi mã liên quan khách hàng hoặc tài khoản.

## 15. Công thức trên Excel Table và kiểm soát bảng tính

Khi dữ liệu được chuyển thành **Excel Table** bằng **Ctrl+T** và đặt tên, ví dụ `OrdersRaw`, các công thức dùng **structured references** giúp mở rộng khi thêm dòng.

Giả sử Table có các cột:

```text
order_id
store_code
amount_raw
amount_vnd
amount_status
```

Trong cột `amount_vnd` có thể dùng công thức tương tự phần 9 nhưng thay `C2` bằng `[@amount_raw]`:

```excel
=IF(
    ISNUMBER([@amount_raw]),
    [@amount_raw],
    IF(
        LEN(TRIM(SUBSTITUTE([@amount_raw],CHAR(160)," ")))=0,
        "",
        IFERROR(
            NUMBERVALUE(
                TRIM(SUBSTITUTE([@amount_raw],CHAR(160)," ")),
                ",","."
            ),
            ""
        )
    )
)
```

Trong cột trạng thái:

```excel
=IF(
    ISNUMBER([@amount_raw]),
    "NUMBER_OK",
    IF(
        LEN(TRIM(SUBSTITUTE([@amount_raw],CHAR(160)," ")))=0,
        "MISSING",
        IF(ISNUMBER([@amount_vnd]),"TEXT_NUMBER","INVALID_TEXT")
    )
)
```

Lợi ích:

- Công thức tự lan xuống các dòng mới khi Table được duy trì đúng.
- Dễ lọc `INVALID_TEXT` và `MISSING` để chuyển ngoại lệ.
- Không vô tình tính luôn các dòng subtotal nếu bảng nguồn chỉ chứa giao dịch.
- Dễ dùng PivotTable hoặc Power Query làm đầu vào.

**Nhưng Table không tự giải quyết lỗi file CSV đã nhập sai kiểu.** Cần kiểm tra bước đọc trước khi dữ liệu đi vào Table. Khi người dùng dán dữ liệu trực tiếp, có thể có các trường hợp ngoại lệ vượt công thức hiện tại, ví dụ mã 17–20 chữ số hoặc dấu phân cách không khớp.

### Cách tránh sai khi công thức được sao chép

1. Dùng **tên cột** thay vì dựa vào vị trí khi có thể.
2. Không viết đè `amount_raw` bằng kết quả parse; giữ cột nguồn.
3. Bảo vệ các cột công thức quan trọng nếu nhiều người cùng sửa.
4. Dùng **Data Validation** hoặc kiểm tra nhập liệu cho mã, nhưng nhớ Data Validation không thay thế quy tắc import.
5. Có tab **Data Dictionary** nêu rõ cột nào Text, Number, Date, tỷ lệ và trạng thái.
6. Ghi `source_file`, `batch_id`, `loaded_at` nếu là báo cáo dùng lại, để truy vết khi Refresh cho kết quả khác.

## 16. Những trường hợp số như Text dễ bị bỏ sót

### 16.1. Chuỗi rỗng do công thức

Một ô chứa:

```excel
=IF(A2="","",A2)
```

có thể **hiển thị trống** nhưng vẫn có **công thức**, và hàm `ISTEXT` trên kết quả `""` có thể là TRUE. `COUNTA` thường xem ô này là có nội dung. Vì vậy hãy phân biệt **ô trống thật**, **chuỗi rỗng từ công thức**, **khoảng trắng** và **NULL khi nhập dữ liệu**.

### 16.2. Dấu âm, phần trăm và tiền tệ

`"−1.200,50"` có thể dùng dấu trừ Unicode U+2212 thay vì dấu trừ ASCII `-`; ký tự này có thể làm parse thất bại. `"12%"` không có cùng đơn vị với `12`; khi convert cần xác nhận mục tiêu là **0,12** hay **12**. `"₫1.200"` có ký hiệu tiền tệ cần xử lý theo quy tắc nguồn, không tự xóa mọi ký tự không phải số.

Không nên “lọc toàn bộ ký tự chữ rồi lấy những chữ số còn lại”: chuỗi `"1.200x"` nếu bị cắt `x` và parse thành 1200 sẽ **che dữ liệu lỗi**. Khi xử lý tự động, định nghĩa rõ **ký tự được chấp nhận**, và đưa phần không hợp lệ vào ngoại lệ.

### 16.3. Dấu phân cách hỗn hợp

Cùng cột có:

```text
1.250.000,50
1,250,000.50
1250000.50
1 250 000,50
```

không nên áp dụng một lệnh `Replace All` mù quáng. Cần xác minh định dạng theo **nguồn, quốc gia, trường và batch**, phân nhóm, parse bằng quy tắc phù hợp. Nếu không chắc, giữ nguyên chuỗi và yêu cầu chủ dữ liệu làm rõ.

### 16.4. Giá trị khoa học và mã dài

Một mã dài có thể hiện như `1,23E+18` vì Excel đã đọc nó thành số. Định dạng số mũ không nhất thiết có nghĩa Excel đã làm tròn sai, nhưng nếu mã **vượt 15 chữ số có nghĩa**, nguy cơ mất thông tin là thực. Kiểm tra **kiểu dữ liệu, độ dài gốc và nguồn**, không chỉ đổi cột rộng hơn.

### 16.5. Ngày tháng bị xem như số

Excel lưu Date dưới dạng **số serial**, nên `ISNUMBER(date_cell)` thường trả TRUE. Do đó `ISNUMBER` một mình không chứng minh ô thuộc cột doanh thu là **giá trị tiền hợp lệ**. Cần thêm schema cột, ràng buộc khoảng giá trị, ngày và bằng chứng nguồn.

## 17. Chất lượng dữ liệu và đối soát trước khi công bố báo cáo

Một bảng “đã chuyển Text sang Number” vẫn có thể sai khi **một số dòng không nhập được** hoặc **mã không tìm thấy trong danh mục**.

### 17.1. Bộ kiểm tra tối thiểu

| Phép kiểm | Mẫu số/phạm vi | Ví dụ kết quả cần theo dõi |
|---|---|---|
| **Số dòng nguồn** | Dòng mong đợi từ file/API hoặc control | Đã nhận bao nhiêu, có mất cả file không? |
| **Độ hợp lệ của ID** | Các bản ghi cần mã tại grain đã duyệt | Mã Text, độ dài, miền ký tự, master |
| **Số tiền parse hợp lệ** | Các bản ghi phải có amount | `NUMBER_OK` + `TEXT_NUMBER` |
| **Số dòng thiếu** | Bản ghi bắt buộc có amount nhưng không có giá trị | `MISSING` |
| **Số dòng lỗi parse** | Bản ghi chứa chuỗi không chuyển được | `INVALID_TEXT` |
| **Số mã không ánh xạ** | ID nguồn đủ điều kiện tra master | Nhóm `UNMAPPED` và tiền bị ảnh hưởng |
| **Số bản ghi trùng** | Khóa nghiệp vụ của dòng/đơn | Retry không làm nhân doanh thu |
| **Chênh tiền nguồn–đích** | Cùng kỳ, currency, trạng thái | Giá trị chênh và nguyên nhân |
| **Freshness** | Kỳ/batch được chốt và thời gian nhận | Tệp chưa đến không xem là 0 |

Ví dụ bộ mẫu phần 9 có **7 dòng** nhưng chỉ **5 dòng parse thành công**: tỷ lệ dòng chuyển hợp lệ trong phạm vi mẫu là `5/7≈71,43%`. **1 dòng thiếu và 1 dòng lỗi**. Không thể kết luận tổng `2.852.401,50 VND` đã phản ánh toàn bộ nguồn, dù Excel tính `SUM` mà không báo lỗi.

### 17.2. Vì sao phải kiểm tra độc lập với Excel?

Excel có thể cộng đúng **những số đang tồn tại trong bảng** nhưng không biết file nguồn đã mất một ngày, một cửa hàng hoặc một batch hay chưa. Cần đối chiếu:

- **Số dòng/đơn** trong file gốc với số nhập thành công và số ngoại lệ.
- **Tổng tiền** theo control nguồn với tổng giá trị hợp lệ, sau khi xử lý các bản ghi lỗi.
- **Danh mục mã**: mọi giao dịch có thể ánh xạ đúng thực thể, không gây nhân khi JOIN.
- **Trạng thái/đơn vị/kỳ**: VND, ngày kinh doanh, giao dịch hoàn tất/hoàn tiền đúng hợp đồng.

Nên có một **trạng thái phát hành**: `VERIFIED` (đã đủ và đối soát), `PARTIAL` (một phần), `BLOCKED` (lỗi), `PENDING` (đang chờ), `NOT_APPLICABLE`. Trạng thái này khác với **giá trị số**, nên báo cáo vẫn có thể lưu phần tạm để điều tra mà không làm người dùng tưởng là kết quả đã chốt.

## 18. Dùng kết quả làm sạch trong Excel, Power BI, Tableau và Looker

| Công cụ | Cách dùng an toàn | Rủi ro khi bỏ qua kiểu |
|---|---|---|
| **Excel / PivotTable** | Dùng Table có ID Text, tiền Number, cột trạng thái; tạo Pivot sau khi kiểm tra | SUM bỏ qua numeric text, nhóm mã trùng nhãn nhưng khác kiểu |
| **Power Query / Power BI** | Đặt type Text cho khóa trước bước suy luận số, chuyển amount theo locale, dùng dimension mã chuẩn | Lost leading zeros, sai relationship, âm thầm loại errors |
| **Tableau** | Nguồn chuẩn giữ ID Text/String, tiền Number/Decimal phù hợp; kiểm tra các thành phần KPI | Mã bị hiểu thành numeric, join fanout hoặc filter lệch |
| **Looker / LookML** | Khóa nguồn/canonical ID được khai báo đúng kiểu String trong kho dữ liệu, metric tiền dùng kiểu số chính xác | Join không ổn định hoặc trùng ID giữa hệ thống, sai SUM |

**Một quy tắc dùng được xuyên công cụ:**

```text
RAW:
    store_code_raw = "000123"  (Text, nguyên bản)
    amount_raw     = "1.250.000,50"  (Text)

VALIDATED:
    store_code_text = "000123" (Text, đúng schema)
    amount_vnd      = 1250000.50 (Number, đã parse và đối soát)
    amount_status   = "TEXT_NUMBER"

SEMANTIC / REPORT:
    Nhóm theo store_code_text
    SUM(amount_vnd) trong phạm vi đã xác minh
    Hiển thị đơn vị, kỳ, trạng thái dữ liệu và số ngoại lệ
```

Đừng xử lý mã Text và tiền Number khác nhau giữa Excel và Power BI rồi so số giữa hai dashboard mà không biết nguyên nhân. Quy tắc nhập, kiểu, ngày hiệu lực, công thức KPI và chất lượng nên là một **hợp đồng dữ liệu dùng chung**.

## 19. Bài thực hành: bảo toàn mã và phát hiện chuỗi tiền

**Bối cảnh độc lập**, không cộng dữ liệu với phần 9. Nhóm BI nhận file xuất POS cho ngày **14/12/2026**, gồm bảy bản ghi. Nguồn đã xác nhận:

- `store_code` là **chuỗi đúng sáu chữ số ASCII**, có thể bắt đầu bằng 0.
- `amount_text` là **VND** với dấu `,` thập phân và dấu `.` nhóm nghìn, một số dòng gốc có thể đã là Number do nhập Excel thủ công.
- Tất cả bản ghi phải có mã cửa hàng và số tiền; **ô trống không có nghĩa bằng 0**.
- Danh mục cửa hàng hợp lệ gồm `000301`, `000302`, `000303`, `000304`, `000305`. Mã `000399` đúng dạng nhưng **không tồn tại trong danh mục** và phải được điều tra.
- Các bản ghi là dữ liệu học tập giả định, chưa có nghĩa đã đối soát đủ nguồn.

### 19.1. Tệp dữ liệu cần xử lý

| Dòng | `order_id` | `store_code` lấy từ nguồn | `amount_raw` | Kiểu ban đầu |
|---:|---|---|---|---|
| 1 | S-01 | `"000301"` | `"1.500.000,00"` | Text |
| 2 | S-02 | `"000302"` | `750000` | Number |
| 3 | S-03 | `"000303"` | `"250.000,50"` | Text |
| 4 | S-04 | `"000304"` | `"0"` | Text |
| 5 | S-05 | `"000305"` | `"90.000x"` | Text, có ký tự lạ |
| 6 | S-06 | `"000301"` | Ô trống | Blank |
| 7 | S-07 | `"000399"` | `"100.000,00"` | Text, mã chưa có trong master |

### Yêu cầu

1. Nêu cách mở CSV/Excel nguồn để bảo đảm `"000301"` vẫn là **Text**, không thành số 301. Trình bày vì sao **định dạng Custom `000000` sau khi nhập** chưa đủ.
2. Tạo cột **`store_code_text`**, **`amount_vnd`**, **`amount_status`** và **`store_mapping_status`**. Dùng công thức hoặc Power Query, không xóa cột raw.
3. Phân loại giá trị Number, numeric text, invalid text, missing và mã unmapped. Tính số dòng thuộc từng loại.
4. Tính **tổng tiền đã parse hợp lệ**, sau đó tính **phần hợp lệ với cửa hàng đã ánh xạ**. Nêu có được gọi kết quả đó là tổng doanh thu đã chốt không.
5. Viết công thức kiểm tra mã đúng **sáu chữ số**, chỉ ra vì sao nó **không đủ** để xác nhận mã có trong danh mục.
6. Giả sử Excel tự làm mã S-01 `"000301"` thành số 301. Khi nào có thể tái dựng thành `"000301"` bằng `TEXT` và khi nào phải xin lại dữ liệu nguồn?
7. Mô tả ít nhất **năm phép kiểm tra** trước khi đưa bảng vào PivotTable và chuyển sang Power BI/Tableau/Looker.

### 19.2. Gợi ý tự đối chiếu

**Phân loại tiền:**

| order_id | amount_vnd | amount_status | store_mapping_status |
|---|---:|---|---|
| S-01 | 1.500.000,00 | `TEXT_NUMBER` | `MAPPED` |
| S-02 | 750.000,00 | `NUMBER_OK` | `MAPPED` |
| S-03 | 250.000,50 | `TEXT_NUMBER` | `MAPPED` |
| S-04 | 0,00 | `TEXT_NUMBER` | `MAPPED` |
| S-05 | — | `INVALID_TEXT` | `MAPPED` |
| S-06 | — | `MISSING` | `MAPPED` |
| S-07 | 100.000,00 | `TEXT_NUMBER` | `UNMAPPED` |

**Kiểm đếm:**

```text
Tổng bản ghi            = 7
NUMBER_OK               = 1
TEXT_NUMBER             = 4
INVALID_TEXT            = 1
MISSING                 = 1

Mã đúng hình thức sáu chữ số = 7
Mã có trong master         = 6
Mã chưa ánh xạ            = 1 (S-07)

Tổng amount parse hợp lệ:
  1.500.000,00
  + 750.000,00
  + 250.000,50
  + 0
  + 100.000,00
  = 2.600.000,50 VND

Tổng parse hợp lệ và mã đã ánh xạ:
  1.500.000,00 + 750.000,00 + 250.000,50 + 0
  = 2.500.000,50 VND.

Chênh giữa hai tổng = 100.000,00 VND,
do một dòng tiền đã parse nhưng mã chưa ánh xạ.
```

**Không công bố `2.500.000,50 VND` là doanh thu đầy đủ**: còn S-05 sai định dạng, S-06 thiếu tiền và S-07 chưa ánh xạ. Ngay cả tổng `2.600.000,50 VND` của các số parse thành công cũng **không chứng minh đủ nguồn**. Cần xác minh từng ngoại lệ, master cửa hàng, trạng thái giao dịch và control tổng của hệ POS.

**Bài kiểm tra mã:** dùng `=AND(ISTEXT(B2),REGEXTEST(B2,"^[0-9]{6}$"))` nếu Excel hỗ trợ REGEXTEST, hoặc Power Query `Text.Length = 6` và `Text.Select(...,"0123456789")`. Sau đó **tra master chính thức** và kiểm tra uniqueness/namespace. Mã `000399` vượt qua kiểm tra hình thức nhưng **không hợp lệ về ánh xạ**.

**Khôi phục:** `=TEXT(301,"000000")` tạo `"000301"` nếu chủ nguồn xác nhận quy tắc sáu chữ số và phần 301 không bị sai. Với mã dài bị Excel làm mất chữ số có nghĩa sau vị trí 15, **phải lấy lại chuỗi nguồn**.

## 20. Các lỗi phổ biến và cách xử lý

| Lỗi thường gặp | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| Dùng định dạng `000000` rồi cho rằng đã lưu ID sáu ký tự | Chỉ đổi cách nhìn của Number | Nhập ID dạng Text và kiểm tra `LEN` |
| Mở CSV bằng nháy đúp, để Excel tự suy kiểu | Có thể mất 0 đầu, chữ số ID dài | Dùng From Text/CSV, kiểm tra bước ép kiểu |
| Dùng `VALUE` hoặc `--` cho cả cột mã | Mất số 0 đầu và thay ý nghĩa khóa | Chỉ parse cột đại lượng, không parse identifier |
| Dùng `SUM` khi các ô tiền còn numeric text | Một phần doanh thu bị bỏ qua | Chuyển đổi có trạng thái và đối soát |
| Dùng `COUNTA` làm số giao dịch hợp lệ | Đếm cả lỗi, công thức trả rỗng | Đếm khóa nghiệp vụ duy nhất và trạng thái hợp lệ |
| Dùng `LEFT/RIGHT` cắt/gắn mã tùy ý | Có thể làm trùng/cắt mã nguồn | Áp dụng hợp đồng độ dài và mapping được duyệt |
| Đổi sang Text sau khi đã mất 0 đầu | Không phục hồi giá trị gốc | Trở lại bước import gốc hoặc tra nguồn |
| Dùng Replace All để bỏ dấu chấm/phẩy | Làm sai giá trị theo locale khác | Parse có quy tắc dấu rõ |
| Dùng `IFERROR(...,0)` cho tiền lỗi | Lỗi trở thành 0 thật, che thiếu tiền | Trạng thái `INVALID_TEXT` và null/blank tạm |
| Xóa mọi dòng parse lỗi để Pivot chạy | Tổng báo cáo thiếu nhưng không cảnh báo | Giữ quarantine và thống kê tiền bị ảnh hưởng |
| Tin vào cảnh báo tam giác xanh như dấu hiệu duy nhất | Nhiều numeric text không được đánh dấu | Kiểm tra `ISTEXT`, `ISNUMBER`, schema và nguồn |
| Tra mã bằng tên cửa hàng | Tên có thể trùng hoặc đổi | Dùng ID chuẩn, ngày hiệu lực và kiểm tra JOIN |
| Chỉ nhìn tổng sau làm sạch | Mất cả batch vẫn có thể cho SUM hợp lệ | Đối chiếu expected population và control nguồn |

## 21. Checklist trước khi phát hành báo cáo có dữ liệu Excel

- [ ] Đã có **data dictionary** phân biệt mã ID, tiền, lượng, tỷ lệ, ngày và đơn vị.
- [ ] Mọi cột mã có **số 0 đầu hoặc chiều dài lớn** được đọc dưới dạng Text ngay từ nguồn, chưa từng qua bước Number làm mất ký tự.
- [ ] Mã không bị sửa tùy ý bằng Custom Format, `VALUE`, `RIGHT` hoặc ép kiểu tự động.
- [ ] Mã đã qua kiểm tra **kiểu, độ dài, miền ký tự, master và namespace**.
- [ ] Chuỗi tiền có **quy tắc decimal/group separator** được nguồn xác nhận, không đoán theo locale máy.
- [ ] Đã phân biệt `NUMBER_OK`, `TEXT_NUMBER`, `INVALID_TEXT`, `MISSING` và **giá trị 0 thực**.
- [ ] Giữ **raw**, cột sau chuyển đổi, trạng thái và bản ghi ngoại lệ, không xóa thông tin nguồn.
- [ ] Các công thức `SUM`, `COUNT`, `COUNTA`, `ISTEXT`, `ISNUMBER`, `LEN`, `NUMBERVALUE` được dùng đúng vai trò.
- [ ] Không có công thức `IFERROR(...,0)` che lỗi dữ liệu bắt buộc hoặc dữ liệu chưa nhận.
- [ ] Excel Table/PivotTable sử dụng cột tiền **Number** và mã **Text**, không nhân dòng qua JOIN.
- [ ] Có kiểm tra **số dòng nguồn, trùng khóa, mã unmapped, tiền lỗi và số bản ghi đã parse**.
- [ ] Tổng KPI được đối chiếu với nguồn, cùng kỳ, currency, trạng thái và mức đầy đủ.
- [ ] Chưa gọi tổng phần hợp lệ là **tổng cuối cùng** khi còn lỗi parse, thiếu nguồn hoặc mã không xác định.
- [ ] Refresh thử với CSV mới và kiểm tra bước `Changed Type`/locale không làm hỏng cấu trúc.
- [ ] Khi chuyển sang Power BI, Tableau hoặc Looker, **kiểu dữ liệu và định nghĩa KPI không thay đổi**.
- [ ] Đã ghi nhận mốc làm mới, phiên dữ liệu, người xử lý ngoại lệ và trạng thái phát hành.

**Thông điệp cốt lõi:** “trông giống số” không đồng nghĩa “phải lưu như Number”. Một **mã có số 0 đầu** cần được bảo toàn như **chuỗi định danh**; một **số tiền lưu dưới dạng văn bản** cần được phân loại và chuyển thành **giá trị số** theo quy tắc nguồn. Khi kiểm tra cả kiểu, ký tự, phép nối và độ đầy đủ trước khi tổng hợp, dữ liệu Excel mới tạo nền tảng đáng tin cho những báo cáo và dashboard phục vụ quyết định kinh doanh.
