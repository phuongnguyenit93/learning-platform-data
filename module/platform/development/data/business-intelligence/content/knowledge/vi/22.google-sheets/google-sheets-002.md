# Chọn vùng và múi giờ để tránh sai mã định danh, định dạng số và ngày

Trong **Business Intelligence (BI)**, một bảng tính có thể nhận dữ liệu từ nhiều hệ thống: đơn hàng, khách hàng, cửa hàng, ngân hàng, quảng cáo hoặc phần mềm kế toán. Các nguồn đó không phải lúc nào cũng dùng cùng **quy ước vùng (locale)**, định dạng ngày, dấu thập phân hay múi giờ. Nếu Google Sheets tự diễn giải dữ liệu theo thiết lập của tệp, một chuỗi `03/04/2026` có thể trở thành ngày 3 tháng 4 hoặc ngày 4 tháng 3; `1.234,56` có thể bị đọc sai thành văn bản hoặc số khác; mã `000123` có thể mất các số 0 đầu.

Bài học thuộc chương **Google Sheets** của module `BUSINESS_INTELLIGENCE`. Mục tiêu là giúp người làm báo cáo **chọn locale và múi giờ đúng, bảo toàn mã định danh dạng văn bản, chuẩn hóa ngày/giờ và số tiền trước khi tổng hợp**. Đây là bước nền để các công thức, bảng tổng hợp, biểu đồ và báo cáo chia sẻ cho nhóm cùng hiểu một dữ liệu theo cùng cách.

Sau bài học, bạn có thể:

- Phân biệt **locale của bảng tính**, **ngôn ngữ giao diện** và **múi giờ**.
- Chọn locale phù hợp với quy ước dữ liệu chính và hiểu ảnh hưởng đến ngày, số, tiền tệ và cú pháp công thức.
- Bảo toàn mã đơn, mã khách hàng, số điện thoại, mã bưu chính và chuỗi số dài dưới dạng **Plain text**.
- Nhận diện ngày mơ hồ, số có dấu phân cách khác nhau và dữ liệu CSV đến từ nhiều locale.
- Chuẩn hóa timestamp về một múi giờ nghiệp vụ, kiểm tra ngày đổi kỳ và tránh cộng lệch giờ hai lần.
- Tạo bước staging, kiểm tra kiểu dữ liệu và đối soát trước khi dùng dữ liệu trong BI.

## 1. Ba thiết lập khác nhau: locale, ngôn ngữ và múi giờ

Google Sheets có các thiết lập liên quan nhưng **không thay thế lẫn nhau**:

| Thiết lập | Trả lời câu hỏi | Ảnh hưởng chính |
|---|---|---|
| **Locale (vùng)** | Tệp đang dùng quy ước định dạng của vùng nào? | Mặc định về định dạng ngày, số, tiền tệ, dấu thập phân/ngăn nghìn và cách diễn giải một số giá trị nhập. |
| **Function language / ngôn ngữ hàm** | Tên hàm hiển thị bằng tiếng Anh hay ngôn ngữ khác? | Tên hàm và cách người dùng đọc công thức; cú pháp phân tách đối số vẫn cần phù hợp với thiết lập của tệp. |
| **Time zone (múi giờ)** | Thời điểm trong tệp được hiểu theo múi giờ nào? | Thời gian hiển thị/tính toán, `NOW()`, `TODAY()` và ranh giới ngày nghiệp vụ. |
| **Ngôn ngữ giao diện Google** | Menu và nút của người dùng hiển thị bằng ngôn ngữ nào? | Trải nghiệm giao diện cá nhân; không tự đổi quy tắc dữ liệu của toàn bảng tính. |

Ví dụ: một nhân viên có thể dùng giao diện Google bằng tiếng Anh, nhưng bảng tính đặt **Locale = Vietnam** và **Time zone = UTC+07:00 (`Asia/Ho_Chi_Minh`)**. Khi đó menu vẫn có thể hiện tiếng Anh, trong khi định dạng ngày/số và thời điểm của tệp theo quy ước đã chọn.

### 1.1. Cách mở thiết lập tệp

Trong Google Sheets trên trình duyệt:

1. Mở đúng bảng tính cần cấu hình.
2. Chọn **File → Settings**.
3. Trong thẻ **General**, kiểm tra **Locale** và **Time zone**.
4. Chọn locale phù hợp với quy ước chuẩn của tệp; với báo cáo vận hành tại Việt Nam có thể chọn **Vietnam**.
5. Chọn múi giờ nghiệp vụ **UTC+07:00** cho dữ liệu báo cáo theo giờ Việt Nam (tên hiển thị trong danh sách có thể là một thành phố cùng múi giờ, chẳng hạn Bangkok, Hanoi hoặc Jakarta).
6. Chọn **Save settings** và chờ bảng tính tải lại nếu được yêu cầu.

Thiết lập locale và múi giờ ở đây áp dụng cho **toàn bộ spreadsheet**, không phải riêng một tab hoặc một cột. Vì vậy cần thống nhất với chủ sở hữu báo cáo trước khi đổi một tệp đang được nhiều người dùng. Một người đổi locale có thể làm cách hiển thị/nhập liệu của những người khác thay đổi theo.

**Không đổi locale chỉ để sửa một ô nhập sai.** Hãy xác định nguồn dùng quy ước nào, chọn một quy ước chuẩn cho tệp, sau đó chuẩn hóa dữ liệu ở vùng staging. Thay đổi locale không bảo đảm các chuỗi văn bản cũ sẽ tự được phân tích lại đúng.

## 2. Locale ảnh hưởng đến cách đọc số như thế nào?

Hai cách viết dưới đây có thể biểu diễn **cùng một giá trị**:

| Quy ước | Cách viết ví dụ | Giá trị số mong muốn |
|---|---|---:|
| Thường gặp ở Việt Nam và nhiều nước châu Âu | `1.234,56` | **1234,56** |
| Thường gặp ở Hoa Kỳ | `1,234.56` | **1234,56** |

Trong quy ước thứ nhất, dấu chấm phân cách hàng nghìn và dấu phẩy phân cách phần thập phân. Trong quy ước thứ hai, vai trò của hai dấu ngược lại. Nếu chuỗi được nhập vào một tệp có locale khác nguồn, Sheets có thể diễn giải sai, giữ nguyên thành văn bản hoặc báo lỗi tùy đường nhập và kiểu dữ liệu.

### 2.1. Định dạng hiển thị không giống giá trị lưu

Một ô số có thể lưu **1234,56** nhưng hiển thị `1.234,56`, `1,234.56` hoặc `1234,56` tùy locale và định dạng ô. Định dạng chỉ thay **cách nhìn**, không thay ý nghĩa số học của giá trị đã được phân tích đúng.

Ngược lại, nếu ô chứa văn bản `"1.234,56"`, chọn **Format → Number → Number** không nhất thiết biến nó thành số hợp lệ. Cần **chuyển đổi dữ liệu** bằng quy tắc đúng với nguồn rồi kiểm tra `ISNUMBER()`.

### 2.2. Tiền tệ cần có cả số và mã tiền

Không suy ra loại tiền chỉ từ ký hiệu `$`, `€` hoặc `đ`. Ký hiệu có thể trùng giữa các đồng tiền, còn định dạng ô chỉ là cách hiển thị. Trong dữ liệu BI, nên lưu riêng:

- `amount`: giá trị số đã chuẩn hóa.
- `currency_code`: mã tiền tệ rõ ràng như `VND`, `USD`, `EUR`.
- `exchange_rate` và `rate_date` nếu có quy đổi.
- `reporting_amount` cùng đơn vị báo cáo nếu đã chuyển đổi.

Locale **không tự chuyển đổi tỷ giá**. Chọn locale Vietnam không biến USD thành VND và không thay đổi giá trị kinh tế của giao dịch.

## 3. Mã định danh phải được lưu dạng văn bản

Một mã có thể chỉ gồm chữ số nhưng vẫn **không phải đại lượng để tính toán**. Ví dụ:

- Mã đơn `000123`.
- Mã khách hàng `001045`.
- Mã bưu chính `700000`.
- Số điện thoại `0901234567` hoặc `+84901234567`.
- Mã sản phẩm `00000000001234567890`.
- Mã tài khoản hoặc mã định danh có độ dài cố định.

Nếu Sheets tự nhận chuỗi `000123` là số, nó có thể lưu thành **123** và bỏ các số 0 đầu. Với chuỗi số rất dài, việc chuyển sang số còn có nguy cơ mất độ chính xác. Khi mã được dùng để **join, lookup, đếm hoặc đối soát**, một ký tự bị mất có thể khiến giao dịch không ghép được với danh mục.

### 3.1. Đặt Plain text trước khi nhập hoặc dán

Với một cột mã định danh:

1. Chọn cột hoặc vùng đích.
2. Chọn **Format → Number → Plain text**.
3. Sau đó mới dán/nhập mã hoặc import dữ liệu vào vùng đó.
4. Kiểm tra mã đầu và cuối, số ký tự, số lượng mã duy nhất và các số 0 ở đầu.

Ví dụ nhập `'000123` (dấu nháy đơn đứng đầu) cũng buộc Sheets coi nội dung là văn bản; dấu nháy đơn không được hiển thị như một phần mã trong ô. Tuy nhiên, đặt cột thành **Plain text trước khi import** dễ kiểm soát hơn.

### 3.2. Nếu mã đã bị chuyển thành số thì sao?

Nếu `000123` đã bị chuyển thành `123`, chỉ có thể khôi phục đúng khi biết **độ dài cố định** và quy tắc mã, ví dụ mọi mã luôn dài 6 ký tự:

```gs
=TEXT(A2,"000000")
```

Kết quả hiển thị là `000123`, nhưng đây là cách **tái tạo theo quy tắc độ dài đã xác nhận**, không phải khôi phục thông tin đã mất một cách tự động. Không dùng công thức này nếu mã có độ dài thay đổi.

Nếu một mã 20 chữ số đã bị lưu thành số và các chữ số cuối bị làm tròn, `TO_TEXT()` hoặc định dạng Plain text **không thể phục hồi các chữ số gốc**. Cần nạp lại từ nguồn dưới dạng văn bản.

### 3.3. Không tính toán trên mã định danh

Không dùng `SUM`, `AVERAGE` hoặc phép cộng/trừ để xử lý mã khách hàng, số điện thoại, số tài khoản. Dùng phép so khớp chuỗi, ví dụ `=A2=B2`, `COUNTIF`, `XLOOKUP` hoặc `MATCH` trên các cột văn bản đã chuẩn hóa. Nếu hai nguồn một bên là số `123` và bên kia là văn bản `"00123"`, cần chuẩn hóa **theo hợp đồng mã** trước khi so; không tùy ý xóa số 0 đầu vì có thể tạo trùng khóa.

## 4. Ngày tháng: cùng chuỗi, hai ngày khác nhau

Chuỗi `03/04/2026` có thể được hiểu là:

| Quy ước nguồn | Cách đọc | Ngày ISO tương ứng |
|---|---|---|
| `dd/mm/yyyy` | Ngày 03, tháng 04 | **2026-04-03** |
| `mm/dd/yyyy` | Tháng 03, ngày 04 | **2026-03-04** |

Nếu một cột trộn cả hai cách viết mà không có thông tin nguồn, không thể xác định ngày đúng chỉ bằng cách nhìn chuỗi. Đây là **mơ hồ dữ liệu**, không phải lỗi định dạng có thể sửa bằng một cú nhấp.

### 4.1. Ưu tiên định dạng ISO cho trao đổi dữ liệu

Khi có thể yêu cầu nguồn xuất theo định dạng không mơ hồ, ưu tiên:

- Ngày: `YYYY-MM-DD`, ví dụ **`2026-04-03`**.
- Timestamp: `YYYY-MM-DDTHH:MM:SSZ` nếu là UTC, hoặc có offset rõ như `+07:00`.
- Tránh xuất ngày chỉ có `03/04/2026` khi không có trường mô tả locale nguồn.

ISO giúp người nhận hiểu thứ tự năm-tháng-ngày, nhưng vẫn phải kiểm tra **kiểu dữ liệu sau import**. Một chuỗi ISO nằm trong ô Plain text vẫn là văn bản cho đến khi được chuyển thành giá trị ngày.

### 4.2. Ngày thật và chuỗi ngày

Trong Google Sheets, ngày hợp lệ được lưu như **giá trị số ngày** và có định dạng hiển thị ngày. Chuỗi `"2026-04-03"` có thể trông giống ngày nhưng vẫn là **text**. Có thể kiểm tra:

```gs
=ISNUMBER(A2)
```

Nếu `A2` là ngày đã được phân tích thành giá trị ngày, kết quả thường là `TRUE`; nếu là chuỗi ngày, là `FALSE`. Có thể thử:

```gs
=TEXT(A2,"yyyy-mm-dd")
```

nhưng phải bảo đảm `A2` đã là ngày hợp lệ trước khi định dạng. **Đổi Format → Date không tự sửa một chuỗi sai locale**.

### 4.3. Tạo ngày bằng `DATE` khi đã biết thứ tự thành phần

Nếu dữ liệu nguồn có các trường năm, tháng, ngày riêng, tạo ngày bằng:

```gs
=DATE(2026,4,3)
```

Kết quả là ngày **03/04/2026 theo cách hiển thị của locale**, tức **2026-04-03**. Hàm `DATE(year,month,day)` tránh việc Sheets phải đoán thứ tự từ một chuỗi mơ hồ.

## 5. Chuẩn hóa nhiều locale trong cùng một nguồn

Locale là thiết lập **cấp spreadsheet**. Nếu một tệp nhận dữ liệu từ cả `vi-VN` và `en-US`, không nên đổi locale qua lại cho từng nhóm dòng. Hãy giữ cột nguồn và tạo **vùng staging** có quy tắc chuyển đổi theo từng dòng.

### 5.1. Bộ dữ liệu thực hành

Toàn bộ dữ liệu sau là **giả định để học**. Tạo worksheet `Raw`, nhập các trường dưới đây. Cột `raw_id`, `raw_date_text` và `raw_amount_text` phải được đặt **Plain text trước khi dán**. Các giá trị tiền ở đây dùng đơn vị **nghìn VND**; hai locale chỉ minh họa cách viết số, không đại diện hai loại tiền khác nhau.

| `record_id` | `source_locale` | `raw_id` | `raw_date_text` | `raw_amount_text` |
|---|---|---|---|---|
| R01 | vi-VN | `000123` | `03/04/2026` | `1.234,56` |
| R02 | en-US | `000124` | `03/04/2026` | `1,234.56` |
| R03 | vi-VN | `000125` | `12/11/2026` | `2.500,00` |
| R04 | en-US | `000126` | `12/11/2026` | `2,500.00` |
| R05 | vi-VN | `12345678901234567890` | `30/04/2026` | `95,50` |
| R06 | en-US | `12345678901234567891` | `04/30/2026` | `95.50` |
| R07 | vi-VN | `A-0007` | `01/05/2026` | `0,00` |
| R08 | en-US | `A-0008` | `05/01/2026` | `0.00` |

**Kết quả chuẩn độc lập để đối chiếu:**

| `record_id` | Ngày chuẩn ISO | Giá trị chuẩn (nghìn VND) |
|---|---|---:|
| R01 | 2026-04-03 | 1.234,56 |
| R02 | 2026-03-04 | 1.234,56 |
| R03 | 2026-11-12 | 2.500,00 |
| R04 | 2026-12-11 | 2.500,00 |
| R05 | 2026-04-30 | 95,50 |
| R06 | 2026-04-30 | 95,50 |
| R07 | 2026-05-01 | 0,00 |
| R08 | 2026-05-01 | 0,00 |
| **Tổng** | **8 dòng** | **7.660,12** |

Hai dòng R01 và R02 có **cùng chuỗi ngày thô** nhưng ngày chuẩn khác nhau vì locale nguồn khác nhau. Nếu chỉ chọn một locale cho toàn cột rồi chuyển tự động, ít nhất một dòng có thể bị đọc sai.

### 5.2. Tạo cột ngày chuẩn theo locale nguồn

Trong worksheet `Normalized`, sao chép các cột `record_id`, `source_locale`, `raw_id`, `raw_date_text`, `raw_amount_text` từ `Raw`. Đặt thêm:

```text
F: normalized_date
G: normalized_amount
H: validation_state
```

Với dữ liệu ngày cố định hai chữ số (`dd/mm/yyyy` cho `vi-VN`, `mm/dd/yyyy` cho `en-US`), công thức tại `Normalized!F2`:

```gs
=IF(B2="vi-VN",
   DATE(VALUE(RIGHT(D2,4)),VALUE(MID(D2,4,2)),VALUE(LEFT(D2,2))),
   IF(B2="en-US",
      DATE(VALUE(RIGHT(D2,4)),VALUE(LEFT(D2,2)),VALUE(MID(D2,4,2))),
      "CHECK_LOCALE"
   )
)
```

Định dạng cột F thành **Date** hoặc định dạng tùy chỉnh `yyyy-mm-dd` để kiểm tra. Công thức giả định chuỗi có đúng cấu trúc 10 ký tự và hai locale đã biết. Trong dữ liệu sản xuất, cần kiểm tra thêm **ngày hợp lệ**, ví dụ `31/02/2026` không được âm thầm chuyển thành tháng 3. Một cách là kiểm tra `DAY`, `MONTH`, `YEAR` của ngày được tạo có khớp ba thành phần đã tách; nếu không, trả `INVALID_DATE`.

Nếu locale của spreadsheet sử dụng dấu `;` làm dấu phân cách đối số, thay **dấu phẩy phân tách đối số** bằng dấu chấm phẩy. Không thay dấu phẩy nằm trong **chuỗi văn bản** hoặc trong dữ liệu nguồn.

### 5.3. Chuẩn hóa số theo locale nguồn

Giả sử spreadsheet staging đang dùng **Locale = Vietnam**, vì vậy `VALUE()` sẽ đọc chuỗi số theo dấu thập phân của locale này. Tại `Normalized!G2`:

```gs
=IF(B2="vi-VN",
   VALUE(SUBSTITUTE(E2,".","")),
   IF(B2="en-US",
      VALUE(SUBSTITUTE(SUBSTITUTE(E2,",",""),".",",")),
      "CHECK_LOCALE"
   )
)
```

Giải thích:

- Với `vi-VN`, bỏ dấu chấm phân cách hàng nghìn: `1.234,56` → `1234,56`; `VALUE()` đọc thành số **1234,56** theo locale Vietnam.
- Với `en-US`, bỏ dấu phẩy hàng nghìn rồi đổi dấu thập phân chấm thành dấu phẩy: `1,234.56` → `1234,56`; `VALUE()` cũng đọc được theo locale Vietnam.
- Nếu `source_locale` khác hai giá trị đã quy định, trả `CHECK_LOCALE` để điều tra, không tự đoán.

Đây là công thức **chỉ dành cho hai định dạng mẫu**: dấu phân cách hàng nghìn chuẩn, hai chữ số thập phân, không có ký hiệu tiền tệ hoặc dấu âm ở dạng ngoặc. Nếu nguồn có khoảng trắng, dấu âm kiểu `(1,234.56)`, ký hiệu tiền hoặc quy ước khác, phải mở rộng bộ phân tích và thêm ca kiểm thử; không xóa ký tự tùy tiện.

### 5.4. Kiểm tra kiểu dữ liệu và giữ mã thô

Tại `Normalized!H2`:

```gs
=IF(AND(C2<>"",ISTEXT(C2),ISNUMBER(F2),ISNUMBER(G2)),
   "READY",
   "CHECK"
)
```

Kéo công thức xuống tám dòng. Kết quả mong đợi **8/8 READY**. `raw_id` ở cột C vẫn giữ nguyên, gồm số 0 đầu và mã dài 20 chữ số. Không dùng `VALUE(C2)`; cũng không thay `raw_id` bằng `TO_TEXT()` nếu nó đã bị Sheets chuyển sang số và mất thông tin.

Định dạng cột F là ngày `yyyy-mm-dd`, cột G là Number với hai chữ số thập phân theo locale. Tổng cột G phải bằng **7.660,12 nghìn VND**. Dữ liệu chuẩn được phép dùng để tính KPI; cột thô giữ nguyên phục vụ **truy vết và kiểm toán**.

## 6. Múi giờ: ngày nghiệp vụ có thể đổi khi chuyển UTC sang giờ địa phương

**Ngày** và **thời điểm** là hai khái niệm khác nhau:

- **Ngày lịch** (ví dụ ngày hóa đơn) thường không có múi giờ. `2026-04-30` vẫn là ngày 30/04 khi xem từ nhiều quốc gia.
- **Timestamp** là một thời điểm; cần xác định offset hoặc múi giờ nguồn. Cùng một thời điểm có thể hiển thị thành ngày/giờ khác nhau ở các múi giờ khác nhau.

Giả sử nguồn gửi timestamp UTC:

```text
2026-04-30T18:30:00Z
```

Việt Nam dùng **UTC+07:00** trong ví dụ. Thời điểm địa phương tương ứng là:

```text
2026-05-01 01:30:00  (Asia/Ho_Chi_Minh)
```

Một giao dịch diễn ra lúc 18:30 UTC ngày 30/04 đã thuộc **ngày nghiệp vụ 01/05** nếu doanh nghiệp chốt theo giờ Việt Nam. Nếu dùng UTC để gán tháng, doanh thu có thể rơi vào **tháng 4** thay vì tháng 5.

### 6.1. Chọn múi giờ cho spreadsheet

Vào **File → Settings → General → Time zone** và chọn múi giờ **UTC+07:00** cho báo cáo hoạt động theo giờ Việt Nam. Trong metadata và tài liệu tích hợp, có thể ghi mã chuẩn **`Asia/Ho_Chi_Minh`**. Tất cả người cộng tác trên tệp dùng cùng thiết lập của spreadsheet; không phụ thuộc mỗi người đang ngồi ở múi giờ nào.

Các hàm như `NOW()` và `TODAY()` được tính theo múi giờ của spreadsheet. Vì vậy, nếu một báo cáo dùng `TODAY()` để chốt ngày, cần xác nhận múi giờ tệp khớp với **ngày nghiệp vụ** đã thống nhất. `NOW()` là giá trị biến động theo lần tính lại; không dùng nó làm dấu thời gian kiểm toán bất biến nếu cần lưu thời điểm chốt.

### 6.2. Chuyển chuỗi UTC có hậu tố Z sang giờ Việt Nam

Nếu ô `A2` chứa **văn bản ISO UTC** dạng `2026-04-30T18:30:00Z` (chưa được connector tự chuyển múi giờ), có thể tách các thành phần và cộng 7 giờ:

```gs
=DATE(VALUE(LEFT(A2,4)),VALUE(MID(A2,6,2)),VALUE(MID(A2,9,2)))
 +TIME(VALUE(MID(A2,12,2)),VALUE(MID(A2,15,2)),VALUE(MID(A2,18,2)))
 +7/24
```

Định dạng kết quả `yyyy-mm-dd hh:mm:ss`. Đây là công thức **chỉ cho chuỗi UTC có cấu trúc cố định và hậu tố `Z`**, áp dụng khi chuyển sang múi giờ Việt Nam UTC+7. Nếu nguồn đã trả timestamp theo giờ Việt Nam, hoặc connector đã chuyển offset trước khi ghi vào ô, **không cộng thêm 7 giờ**. Nếu nguồn có offset khác `Z` hoặc múi giờ có quy tắc đổi giờ mùa hè, cần xử lý offset/múi giờ theo dữ liệu nguồn, không dùng hằng số `7/24`.

### 6.3. Không tự chuyển ngày lịch sang timestamp

Nếu cột `invoice_date` là **ngày hóa đơn** theo lịch địa phương, không cộng/trừ 7 giờ chỉ vì spreadsheet dùng UTC hoặc có timestamp ở cột khác. Ngược lại, nếu `event_timestamp` là thời điểm UTC, cần chuyển theo múi giờ nghiệp vụ **trước khi** tạo `business_date`, ngày báo cáo hoặc khóa tháng.

Nên lưu riêng các trường:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `event_timestamp_utc` | `2026-04-30T18:30:00Z` | Thời điểm gốc chuẩn UTC. |
| `event_timestamp_local` | `2026-05-01 01:30:00` | Thời điểm hiển thị theo Asia/Ho_Chi_Minh. |
| `business_date` | `2026-05-01` | Ngày nghiệp vụ dùng để tổng hợp. |
| `source_timezone` | `UTC` | Múi giờ/offset của nguồn. |
| `report_timezone` | `Asia/Ho_Chi_Minh` | Quy tắc báo cáo. |

Giữ lại timestamp gốc giúp có thể tái lập kết quả nếu doanh nghiệp thay đổi quy tắc chốt ngày hoặc cần đối chiếu với hệ thống nguồn.

## 7. Import CSV và sao chép dữ liệu từ nhiều nguồn

Một file CSV không mang theo đầy đủ thông tin kiểu dữ liệu như workbook. Các cột mã, ngày và số có thể bị tự nhận dạng khi import.

Quy trình đề xuất:

1. **Xác nhận nguồn:** locale, dấu phân cách cột, dấu thập phân, quy tắc ngày, múi giờ, encoding và đơn vị tiền.
2. **Mở vùng staging trống:** không import đè lên bảng báo cáo đang sử dụng.
3. Trong **File → Import**, xem trước cách tách cột; xác nhận **Separator type** phù hợp (comma, tab hoặc custom), không để phát hiện tự động mà không kiểm tra.
4. Với cột mã định danh, chuẩn bị cột đích **Plain text** hoặc giữ raw text theo cách import phù hợp.
5. Nếu hộp thoại có lựa chọn **Convert text to numbers, dates, and formulas**, chỉ bật sau khi đã xác nhận dữ liệu nguồn đồng nhất và việc chuyển đổi không làm mất mã/đổi ngày. Với dữ liệu nhiều locale, nên giữ trường thô dạng text rồi chuẩn hóa có kiểm soát.
6. Đối chiếu số dòng, số cột, các ID đầu/cuối, tổng số tiền và số ngày hợp lệ sau import.
7. Chỉ đưa dữ liệu đã chuẩn hóa sang bảng mô hình/reporting.

### 7.1. CSV có nhiều quy ước trong cùng một file

Nếu một CSV có `source_locale` theo từng dòng, **đừng dựa vào một locale duy nhất để tự chuyển cả cột**. Import raw columns dưới dạng văn bản, giữ cột locale nguồn, rồi dùng logic theo locale như mục 5. Nếu file không cung cấp locale và chuỗi ngày mơ hồ, hãy yêu cầu nguồn bổ sung metadata hoặc xuất lại định dạng ISO; không đoán dựa trên những dòng “có vẻ đúng”.

### 7.2. Phân biệt dấu phân cách cột với dấu thập phân

Một CSV có thể dùng dấu phẩy để tách cột và dấu phẩy làm dấu thập phân; khi đó nguồn thường cần **quote** trường có dấu phẩy hoặc dùng dấu phân cách cột khác như semicolon. Không thay dấu phẩy trong toàn file bằng dấu chấm trước khi import vì có thể phá cấu trúc cột. Kiểm tra preview và số cột thực tế trước khi xác nhận.

## 8. Kiểm soát chất lượng sau khi đổi locale hoặc múi giờ

Thay đổi thiết lập không phải là nghiệm thu. Sau khi chọn locale/time zone hoặc import dữ liệu, cần chạy một bộ kiểm tra:

| Kiểm tra | Công thức/cách làm | Kỳ vọng |
|---|---|---|
| Mã định danh là text | `=ISTEXT(C2)` | `TRUE` cho mã dạng chuỗi. |
| Mã không rỗng | `=C2<>""` | `TRUE` cho từng bản ghi hợp lệ. |
| Ngày đã chuẩn hóa là giá trị ngày | `=ISNUMBER(F2)` | `TRUE` sau khi parse thành công. |
| Số tiền đã chuẩn hóa là số | `=ISNUMBER(G2)` | `TRUE`; không còn chuỗi số. |
| Trạng thái chuyển đổi | `=H2="READY"` | `TRUE` cho bản ghi đạt kiểm tra. |
| Số dòng staging | `=COUNTA(A2:A9)` | **8** bản ghi. |
| Số mã dài nguyên vẹn | So `raw_id` với nguồn và đếm ký tự. | Không mất số 0 đầu hoặc chữ số cuối. |
| Tổng tiền | `=SUM(G2:G9)` | **7.660,12 nghìn VND**. |
| Ngày mơ hồ | Đối chiếu raw text + `source_locale` với ngày ISO. | R01 và R02 khác ngày đúng như bảng kỳ vọng. |
| Timestamp | So UTC, giờ địa phương và `business_date`. | `18:30 UTC` thành `01:30` ngày hôm sau ở UTC+7. |

**Không chỉ kiểm tra một ô mẫu.** Nên đếm số dòng `READY`, `CHECK`, `INVALID_DATE`, `CHECK_LOCALE`; mọi bản ghi lỗi phải có danh sách để xử lý. Nếu có 1.000.000 dòng, cần tổng hợp số lỗi theo nguồn, ngày nạp và loại lỗi, không đọc thủ công từng dòng.

## 9. Chuẩn hóa vùng staging trước khi xây báo cáo BI

Một cấu trúc dữ liệu gọn nên tách **raw**, **normalized** và **reporting**:

```mermaid
flowchart TD
    A[CSV / export / connector] --> B[RAW: giữ nguyên giá trị nguồn]
    B --> C[Đọc source_locale, source_timezone, đơn vị]
    C --> D[STAGING: parse ID, số, ngày, timestamp]
    D --> E{Kiểm tra kiểu, miền, số dòng, khóa}
    E -- Có lỗi --> F[Quarantine / danh sách cần sửa]
    E -- Đạt --> G[NORMALIZED: kiểu dữ liệu chuẩn]
    G --> H[REPORTING: KPI, Pivot, dashboard]
    F --> B
```

### 9.1. Các trường nên giữ trong bảng chuẩn

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Truy vết | `source_file`, `source_system`, `source_row_id`, `loaded_at` | Biết dữ liệu đến từ đâu và nạp lúc nào. |
| Locale | `source_locale`, `source_date_format`, `source_decimal_separator` | Biết quy tắc phân tích nguồn. |
| Định danh | `order_id_text`, `customer_id_text`, `store_code_text` | Bảo toàn khóa nguyên gốc. |
| Ngày/giờ | `event_timestamp_utc`, `business_date`, `report_timezone` | Tách thời điểm và ngày nghiệp vụ. |
| Số | `amount_numeric`, `currency_code`, `unit_code` | Có số để tính và đơn vị để diễn giải. |
| Chất lượng | `parse_status`, `validation_error`, `is_complete` | Ngăn dữ liệu chưa hợp lệ vào KPI. |
| Phiên bản | `schema_version`, `mapping_version`, `as_of` | Tái lập báo cáo theo cùng logic. |

### 9.2. Không xóa raw sau khi chuẩn hóa

Raw là bằng chứng để kiểm tra vì sao `03/04/2026` được phân tích thành 3 tháng 4 hoặc 4 tháng 3. Khi chỉ lưu ngày đã chuẩn hóa mà không lưu locale nguồn/chuỗi gốc, rất khó xác minh một sai lệch đã xảy ra ở bước import hay ở hệ thống gốc.

Trong báo cáo người dùng cuối, có thể chỉ hiển thị các trường chuẩn cần thiết. Nhưng tầng staging nên giữ raw và lịch sử chuyển đổi theo chính sách lưu trữ, quyền truy cập và bảo vệ dữ liệu của tổ chức.

## 10. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `03/04/2026` hiển thị thành tháng/ngày ngược | Locale nguồn và locale tệp khác nhau; ngày mơ hồ. | Giữ raw + `source_locale`, parse thành ISO hoặc `DATE`. |
| `1.234,56` thành text hoặc số sai | Dấu thập phân/hàng nghìn không khớp locale. | Phân tích theo nguồn; dùng `VALUE` sau khi chuẩn hóa dấu. |
| Mã `000123` thành `123` | Cột được nhận dạng là số. | Đặt Plain text trước import; nạp lại từ nguồn. |
| Mã dài đổi chữ số cuối | Lưu ID dưới dạng số vượt độ chính xác cần thiết. | Lưu ID dạng text từ đầu; không thể phục hồi chữ số đã mất. |
| `SUM` bỏ qua ô nhìn giống số | Giá trị thực tế là text. | `ISNUMBER`, parse số và kiểm tra tổng. |
| `DATEVALUE` cho ngày khác | Hàm đọc chuỗi theo locale của tệp. | Dùng thành phần năm/tháng/ngày tách theo locale nguồn rồi `DATE`. |
| Công thức báo lỗi phân tích | Dùng dấu `,`/`;` không phù hợp với locale hoặc tên hàm. | Dùng dấu phân cách và ngôn ngữ hàm mà spreadsheet yêu cầu. |
| Ngày báo cáo lệch một ngày | Timestamp UTC chưa đổi sang giờ nghiệp vụ hoặc bị cộng offset hai lần. | Xác định nguồn có Z/offset hay đã chuyển; chuẩn hóa một lần. |
| Doanh thu rơi sai tháng | Dùng ngày UTC thay vì `business_date` theo múi giờ báo cáo. | Chuyển timestamp trước khi tạo ngày nghiệp vụ. |
| Đổi locale nhưng ô text không đổi | Locale không tự sửa mọi chuỗi đã nhập. | Re-parse từ raw theo quy tắc rõ ràng. |
| CSV bị tách sai cột | Chọn sai delimiter hoặc dấu thập phân bị nhầm với dấu cột. | Kiểm tra preview, quote và separator type. |
| `NOW()` lệch kỳ vọng | Time zone của spreadsheet khác quy tắc nghiệp vụ. | Chỉnh timezone tệp và kiểm tra thời điểm chốt. |

## 11. Chia sẻ spreadsheet để cộng tác không làm sai dữ liệu

Locale và múi giờ là **thiết lập cấp tệp**, còn người cộng tác có thể ở nhiều quốc gia và dùng giao diện/ngôn ngữ khác nhau. Trước khi chia sẻ rộng:

- Ghi locale và time zone trong tab `README` hoặc phần mô tả báo cáo: ví dụ **Locale: Vietnam; Time zone: Asia/Ho_Chi_Minh**.
- Dùng tiêu đề cột có đơn vị: `amount_vnd`, `amount_thousand_vnd`, `event_timestamp_utc`, `business_date`.
- Giữ cột mã ở Plain text; không cho người dùng sửa tùy ý định dạng hoặc công thức khóa nếu có thể bảo vệ vùng.
- Đặt raw và normalized ở các tab/phạm vi có quyền phù hợp; không dùng ẩn hàng/cột thay cho bảo mật.
- Cung cấp một vài dòng ví dụ chuẩn hóa và quy tắc import để người cộng tác nạp dữ liệu đúng.
- Nếu nhận file từ nhiều locale, yêu cầu nguồn cung cấp metadata hoặc định dạng chuẩn; không đổi locale toàn tệp theo từng người gửi.

Khi một người tải CSV xuống và mở bằng ứng dụng bảng tính khác, quy tắc locale của **ứng dụng nhận** có thể khác Google Sheets. Nếu cần trao đổi dữ liệu ổn định, ưu tiên xuất định dạng có kiểu dữ liệu/schema rõ ràng hoặc dùng CSV với **ngày ISO, mã text được quote, số theo một quy ước được công bố**, rồi kiểm tra lại khi nhập.

## 12. Bài tập thực hành

Dùng **đúng 8 dòng dữ liệu ở mục 5**, coi `source_locale` là metadata đã được nguồn xác nhận. Spreadsheet staging đặt **Locale = Vietnam** và **Time zone = Ho Chi Minh**. Tự giải trước khi xem phần đối chiếu.

1. `03/04/2026` của R01 và R02 có cùng ngày không? Viết ngày ISO đúng của từng dòng.
2. Tại sao cột `raw_id` phải là Plain text trước khi dán? Điều gì có thể mất với `000123` và mã 20 chữ số?
3. Chuẩn hóa `1,234.56` của R02 thành số trong một spreadsheet Locale Vietnam. Cần bỏ/thay dấu nào trước `VALUE()`?
4. Tính tổng `normalized_amount` của cả tám dòng. Nêu cách xác nhận tất cả giá trị đã thành số.
5. Nếu người gửi chỉ cung cấp chuỗi `03/04/2026` mà không cho biết locale, có thể tự chọn Vietnam vì báo cáo do nhóm Việt Nam lập không? Vì sao?
6. Nguồn gửi `2026-04-30T18:30:00Z`. Hãy tính thời điểm tại `Asia/Ho_Chi_Minh` và cho biết `business_date` nếu chốt theo giờ Việt Nam.
7. Nếu connector đã chuyển timestamp sang giờ Việt Nam nhưng người phân tích vẫn cộng `7/24`, kết quả sẽ sai như thế nào?
8. Đổi locale của spreadsheet sang United States có tự phục hồi các số 0 đầu đã mất trong mã hoặc chuyển đúng mọi chuỗi ngày cũ không?
9. Vì sao cột `currency_code` vẫn cần thiết dù ô tiền đã được định dạng VND?
10. Hãy nêu ít nhất bốn kiểm tra phải PASS trước khi cho dữ liệu normalized đi vào PivotTable hoặc dashboard.

### Đáp án tự đối chiếu

1. **Không.** R01 `vi-VN` dùng `dd/mm/yyyy` → **2026-04-03**; R02 `en-US` dùng `mm/dd/yyyy` → **2026-03-04**.
2. ID là **khóa văn bản**, không phải số để tính. `000123` có thể mất số 0 đầu; mã 20 chữ số có thể mất độ chính xác nếu bị lưu số. Phải giữ raw text ngay khi nhập.
3. Xóa dấu phẩy hàng nghìn, đổi dấu chấm thập phân sang dấu phẩy của locale Vietnam: `1,234.56` → `1234,56`, rồi `VALUE()` → **1234,56**.
4. Tổng **7.660,12 nghìn VND**. Kiểm tra `ISNUMBER()` từng ô normalized và đếm `READY` = **8**; so tổng với số kiểm soát độc lập.
5. **Không.** Cùng chuỗi có thể là 3/4 hoặc 4/3. Cần metadata locale, nguồn xuất ISO hoặc xác nhận của chủ sở hữu dữ liệu trước khi parse.
6. **2026-05-01 01:30:00** theo UTC+7; `business_date = 2026-05-01`.
7. Thời điểm bị cộng thêm bảy giờ lần nữa thành **08:30** thay vì **01:30**, có thể rơi sai ca/ngày nghiệp vụ.
8. **Không.** Đổi locale không khôi phục chữ số đã mất và không bảo đảm tự phân tích lại mọi chuỗi text. Cần nạp lại từ raw/source và parse theo metadata.
9. Ký hiệu tiền tệ có thể trùng và định dạng không chuyển đổi tỷ giá. `currency_code` cho biết đồng tiền thực tế để tổng hợp/đối chiếu đúng.
10. Ví dụ: mã là text và giữ nguyên độ dài; ngày parse thành giá trị Date; số parse thành Number; timestamp dùng đúng timezone; source locale được xác nhận; số dòng và khóa duy nhất khớp; tổng tiền đối soát; không còn trạng thái `CHECK`/`INVALID` chưa xử lý.

## 13. Checklist trước khi dùng dữ liệu trong báo cáo BI

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Locale spreadsheet** | Được chọn và ghi rõ; phù hợp quy ước chuẩn của workbook. |
| **Time zone** | Đúng múi giờ nghiệp vụ; timestamp nguồn có offset/zone rõ. |
| **Mã định danh** | Plain text từ lúc nhập; giữ số 0 đầu và toàn bộ ký tự; không dùng làm số học. |
| **Ngày** | Chuỗi thô có locale/format; ngày chuẩn là Date thật; không còn ngày mơ hồ. |
| **Số và tiền** | Dấu thập phân/hàng nghìn đã chuẩn hóa; giá trị là Number; đơn vị và `currency_code` rõ. |
| **CSV** | Delimiter, encoding, preview và quy tắc chuyển đổi được xác minh. |
| **Timezone conversion** | Chuyển UTC/local đúng một lần; `business_date` được tính theo múi giờ báo cáo. |
| **Raw và normalized** | Giữ raw để truy vết; staging có trạng thái và lỗi parse. |
| **Kiểm tra chất lượng** | Số dòng, khóa duy nhất, `ISNUMBER`, `ISTEXT`, tổng và trạng thái `READY` được đối soát. |
| **Bàn giao** | Người dùng biết locale, timezone, đơn vị, quy tắc ngày và cách import. |

**Ghi nhớ:** Google Sheets cần một **locale thống nhất cho từng spreadsheet** và một **múi giờ rõ ràng cho báo cáo**. Mã định danh phải giữ dạng **văn bản**, ngày và số phải được parse theo **quy ước thực của nguồn**, timestamp phải đổi sang múi giờ nghiệp vụ **đúng một lần**. Khi giữ raw, chuẩn hóa trong staging và đối soát trước khi tổng hợp, báo cáo BI mới tránh được những sai lệch âm thầm do dấu phân cách, ngày tháng, mã và thời gian.
