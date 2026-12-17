# Chuẩn hóa văn bản, ngày tháng, số và định dạng tiền tệ

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, dữ liệu có thể chứa cùng một giá trị nhưng được biểu diễn theo nhiều cách: tên khách hàng có khoảng trắng thừa, ngày **03/04/2027** không rõ là ngày 3 tháng 4 hay ngày 4 tháng 3, số **1.234,56** và **1,234.56** dùng hai quy ước khác nhau, còn số tiền **19.99** không thể cộng trực tiếp với **500.000 VND** khi chưa thống nhất tiền tệ.

**Làm sạch dữ liệu** không chỉ là sửa cho dữ liệu “trông đẹp”. Mục tiêu là tạo các trường **có kiểu và ý nghĩa rõ ràng, nhất quán, kiểm chứng được và đủ tin cậy để tính KPI, lập bảng tính, thiết kế dashboard và đối soát báo cáo** trên Excel, Power BI, Tableau hoặc Looker.

Sau bài học, bạn có thể:

- Phân biệt **giá trị gốc**, **giá trị chuẩn** và **giá trị hiển thị**.
- Chuẩn hóa văn bản mà không làm mất dấu, mã định danh hoặc ý nghĩa nghiệp vụ.
- Chuyển đổi ngày tháng, số và tỷ lệ theo **định dạng nguồn, locale và múi giờ đã xác nhận**.
- Chuẩn hóa mã tiền tệ, dấu âm, số thập phân và nguyên tắc làm tròn.
- Thiết kế kiểm tra chất lượng, cách ly bản ghi lỗi, đối soát số liệu và ghi lại phiên bản biến đổi.
- Vận dụng trong Excel, Power Query, mô hình dữ liệu và dashboard BI.

> **Phạm vi:** Các nguồn, tên, giao dịch, tỷ giá và chính sách trong ví dụ là **giả định để học**, không phải dữ liệu thật của doanh nghiệp. Khi triển khai, phải theo hợp đồng dữ liệu và quy tắc được người sở hữu nghiệp vụ phê duyệt.

## 1. Vì sao phải chuẩn hóa trước khi làm báo cáo?

Một báo cáo có thể tính sai dù công thức SUM hoặc COUNT được viết đúng:

- Mã kênh **"WEB"** và **" web "** trở thành hai nhóm trên dashboard.
- Mã cửa hàng **"0012"** bị Excel chuyển thành số **12**, không khớp bảng danh mục.
- Ngày **"05/06/2027"** bị phần mềm này hiểu là 5/6, phần mềm khác hiểu là 6/5.
- Số **"1.250.000"** bị chuyển sai vì phần mềm mong dấu chấm là dấu thập phân.
- Chuỗi **"12,5%"** bị nạp thành 12,5 rồi định dạng phần trăm thành 1.250%.
- Đơn vị **VND**, **VNĐ**, **₫** không được ánh xạ; các khoản **USD** cộng nhầm vào VND.

Một quy trình làm sạch có kiểm soát:

~~~mermaid
flowchart LR
    A["Nguồn: Excel, CSV, ERP, API"] --> B["Lưu dữ liệu gốc"]
    B --> C["Chuẩn hóa theo hồ sơ nguồn"]
    C --> D["Kiểm tra kiểu và nghiệp vụ"]
    D --> E["Dữ liệu chuẩn & mô hình KPI"]
    D --> F["Cách ly lỗi & phản hồi nguồn"]
    E --> G["Báo cáo và dashboard"]
~~~

Có năm nguyên tắc:

1. **Giữ nguyên dữ liệu nguồn** để có thể giải thích và sửa lại khi quy tắc thay đổi.
2. **Xác định ngữ cảnh**: trường là mã hay số; định dạng ngày, locale, múi giờ, đơn vị tiền.
3. **Chuyển về đúng kiểu dữ liệu**, không để cột cần tính tiền ở dạng chuỗi.
4. **Không đoán dữ liệu mơ hồ** hoặc thay toàn bộ lỗi bằng số 0.
5. **Kiểm tra số dòng, giá trị và KPI** trước/sau biến đổi, công bố rõ các dòng chưa xử lý.

## 2. Ba lớp dữ liệu: raw, canonical và display

| Lớp | Ví dụ | Vai trò |
|---|---|---|
| **Raw (gốc)** | Văn bản **" 1.250.000 "** từ nguồn Việt Nam | Giữ chứng cứ gốc và quy tắc nguồn |
| **Canonical (chuẩn)** | Giá trị số **1250000**, mã tiền **VND** | Tính toán, tra cứu, tổng hợp |
| **Display (hiển thị)** | **1.250.000 ₫** | Dễ đọc theo locale của người dùng |

Không lấy giá trị đã thêm ký hiệu tiền làm cột số để tính. Nên có các trường như:

- **raw_value:** Chuỗi hoặc giá trị nguyên bản.
- **parsed_value:** Kết quả phân tích cú pháp theo profile nguồn.
- **normalized_value:** Giá trị chuẩn đã kiểm tra ngữ nghĩa, đơn vị.
- **validation_status:** VALID, INVALID, AMBIGUOUS, NEEDS_REVIEW.
- **error_code:** INVALID_DATE, UNKNOWN_LOCALE, UNKNOWN_CURRENCY...
- **source_id, source_row_id, rule_version:** Dùng để truy vết, sửa và tái chạy.

Có thể hiện thực bằng các lớp **raw → staging → curated** trong kho dữ liệu hoặc các bước Power Query tương đương. Khi đổi quy tắc, cần còn khả năng tái tạo cùng kết quả từ raw và phiên bản quy tắc đã biết.

## 3. Chuẩn hóa văn bản đúng mục đích

### 3.1. Phân biệt mã định danh với nhãn

| Loại trường | Giá trị gốc | Cách xử lý phù hợp |
|---|---|---|
| Mã đơn | **"000123"** | Giữ kiểu **STRING/TEXT**, không mất số 0 đầu |
| Mã kênh | **" web "** | Bỏ khoảng trắng, đối chiếu mã chuẩn WEB |
| Tên khách hàng | **"  Công ty An  "** | Chuẩn hóa khoảng trắng, giữ dấu và bản gốc |
| Trạng thái | **"Hoàn tất"** | Ánh xạ qua danh mục trạng thái được duyệt |
| Tên riêng | **"Đà Nẵng"** | Không tự bỏ dấu hoặc viết hoa toàn bộ |
| Mô tả tự do | Văn bản nhiều dòng | Không xóa xuống dòng nếu nội dung có ý nghĩa |

Mã bưu chính, SKU, mã nhân viên, số điện thoại hoặc mã đơn **không phải đại lượng toán học** dù chỉ gồm chữ số. Chuyển sang NUMBER có thể làm mất số 0 đầu hoặc các ký tự định danh.

### 3.2. Khoảng trắng và ký tự vô hình

Văn bản sao chép từ website, hệ thống hoặc Excel có thể chứa:

- Khoảng trắng thông thường ở đầu/cuối.
- **Non-breaking space** (U+00A0), khoảng trắng hẹp (U+202F), tab.
- Nhiều khoảng trắng liên tiếp.
- Ký tự điều khiển hoặc ký tự vô hình có thể làm hai chuỗi trông giống nhau nhưng không so sánh bằng nhau.

Với **nhãn hiển thị** được phép làm sạch, một quy trình thường là:

1. Giữ raw.
2. Chuyển các loại khoảng trắng đã nhận diện sang khoảng trắng chuẩn.
3. Cắt khoảng trắng đầu/cuối.
4. Gộp các khoảng trắng liên tiếp thành một.
5. Kiểm tra kết quả rỗng; chỉ thay giá trị mặc định khi có quy tắc.

~~~text
Raw:       "  Công ty   An  "
Cleaned:   "Công ty An"

Raw:       " web "
Cleaned:   "web"
Canonical: "WEB" (sau khi tra bảng mã kênh)
~~~

Không thực hiện các bước trên một cách máy móc với **mã, mật khẩu, chữ ký, mã có độ dài cố định hoặc biểu thức** mà khoảng trắng có thể mang ý nghĩa.

### 3.3. Unicode, chữ hoa và dấu tiếng Việt

Hai chuỗi nhìn giống nhau có thể có cách mã hóa Unicode khác nhau. Với trường dùng để tìm kiếm hoặc so khớp, cân nhắc chuẩn hóa Unicode về **NFC** trong lớp công nghệ hỗ trợ.

Cần phân biệt:

- **Giá trị hiển thị:** Giữ tên và dấu theo nghiệp vụ.
- **Khóa so khớp:** Có thể dùng chữ thường, khoảng trắng chuẩn hoặc quy tắc đối chiếu phù hợp.
- **Khóa định danh:** Dùng ID đáng tin, không dựa duy nhất vào tên.

**"CÔNG TY BÌNH"** và **"Công ty Bình"** có thể là cùng tên, nhưng chưa đủ chứng minh là cùng một khách hàng. **"Hoa"** và **"Hòa"** có thể là hai tên khác nhau, không nên bỏ dấu tự động để gộp bản ghi.

### 3.4. Danh mục và bảng ánh xạ

Ví dụ bảng chuẩn hóa kênh:

| raw_channel | canonical_channel | Ghi chú |
|---|---|---|
| WEB | WEB | Mã đã chuẩn |
| web | WEB | Quy tắc chữ hoa |
| Website | WEB | Có ánh xạ được duyệt |
| Sàn | MARKETPLACE | Chỉ khi nguồn xác nhận ý nghĩa |
| ? | NULL + lỗi | Chưa đủ cơ sở để đoán |

Bảng ánh xạ nên có **source_id, giá trị nguồn, giá trị chuẩn, ngày hiệu lực, phiên bản và owner**. Nếu mã chưa ánh xạ, nên giữ bản ghi và báo lỗi, không tự động xóa dòng khỏi tập dữ liệu báo cáo.

## 4. Chuẩn hóa ngày tháng

### 4.1. Phân biệt ngày, giờ địa phương và thời điểm tuyệt đối

| Kiểu | Ví dụ | Ý nghĩa |
|---|---|---|
| **DATE** | 2027-04-01 | Ngày nghiệp vụ, không chứa giờ |
| **Local datetime** | 2027-04-01 09:30:00 | Giờ địa phương, cần biết múi giờ |
| **Timestamp có offset** | 2027-04-01T09:30:00+07:00 | Một thời điểm xác định |
| **UTC timestamp** | 2027-04-01T02:30:00Z | Cùng thời điểm ví dụ trên |

Trường **DATE** đơn thuần không nên tự gắn giờ 00:00 UTC. Với sự kiện có thời điểm tuyệt đối, giữ giá trị gốc và có thể lưu thêm UTC; sau đó suy ngày báo cáo theo **múi giờ nghiệp vụ đã phê duyệt**.

### 4.2. Không tự đoán dd/MM hay MM/dd

| Chuỗi nguồn | Định dạng được công bố | Kết quả |
|---|---|---|
| 31/03/2027 | dd/MM/yyyy | 31/03/2027 |
| 03/04/2027 | dd/MM/yyyy | 03/04/2027 |
| 03/04/2027 | MM/dd/yyyy | 04/03/2027 |
| 2027-04-03 | yyyy-MM-dd | 03/04/2027 |
| 31/02/2027 | dd/MM/yyyy | **Không hợp lệ** |
| 05/06/2027 | Chưa rõ định dạng | **Mơ hồ** |

Việc máy tính parse thành công **không chứng minh ngày đúng**: một chuỗi như 05/06 sẽ hợp lệ theo cả hai quy ước nhưng cho ra hai ngày khác nhau. Cần có **metadata định dạng theo nguồn/trường**.

Một số hàm tạo ngày có thể tự chuyển ngày không hợp lệ sang tháng kế tiếp. Không chấp nhận **31/02/2027** thành một ngày trong tháng 3. Dùng parser nghiêm ngặt hoặc kiểm tra ngược năm–tháng–ngày sau chuyển đổi.

### 4.3. Năm nhuận và kiểm thử biên

Các ca nên có trong bộ kiểm thử:

- **29/02/2028** hợp lệ; **29/02/2027** không hợp lệ.
- **30/04** hợp lệ; **31/04** không hợp lệ.
- 31/12 sang 01/01.
- Bản ghi đúng 00:00 đầu kỳ.
- Sự kiện nhận muộn nhưng xảy ra kỳ cũ.
- Timestamp có offset khác 0.

Khi lọc thời điểm theo kỳ, dùng **khoảng nửa mở**:

~~~text
start_inclusive <= timestamp < end_exclusive

Tháng 4/2027 tại Việt Nam:
Bao gồm: 2027-04-01 00:00:00 Asia/Ho_Chi_Minh
Không gồm: 2027-05-01 00:00:00 Asia/Ho_Chi_Minh
~~~

Nhờ đó kỳ liên tiếp không đếm trùng mốc 00:00 và không bỏ sót phần lẻ của giây cuối ngày.

### 4.4. Múi giờ có thể làm đổi ngày và kỳ tài chính

~~~text
Nguồn UTC:     2027-03-31T17:10:00Z
Giờ Việt Nam:  2027-04-01T00:10:00+07:00
Ngày Việt Nam: 2027-04-01
~~~

Nếu KPI nhóm theo **ngày Việt Nam**, giao dịch trên thuộc ngày **01/04/2027**. Nếu năm tài chính của ví dụ bắt đầu ngày 01/04, đặt tên theo năm kết thúc, giao dịch thuộc **FY2028-P01**. Lấy phần ngày của timestamp UTC trực tiếp sẽ xếp nhầm vào **FY2027-P12**.

Ghi rõ sự kiện nào quyết định kỳ: **ngày đặt, ngày xác nhận, ngày giao, ngày ghi nhận doanh thu hay ngày ghi sổ**. Ngày **nạp dữ liệu** không tự động là ngày nghiệp vụ.

### 4.5. Ngày trong Excel

Excel có thể lưu ngày dưới dạng **số sê-ri** với định dạng hiển thị. CSV thường lưu ngày dưới dạng **chuỗi**. Đổi định dạng ô chỉ thay cách hiển thị và **không bảo đảm chuỗi đã trở thành kiểu DATE**.

Khi nhập file cần kiểm tra:

- Các cột ngày bị tự động đổi thứ tự tháng/ngày.
- Cột lẫn số sê-ri và văn bản.
- Hệ ngày của workbook nếu dữ liệu được chuyển giữa môi trường dùng hệ 1900 và 1904.
- Các ô có giá trị ngày không hợp lệ hoặc trường ngày bị trống.

## 5. Chuẩn hóa số và tỷ lệ

### 5.1. Dấu phân cách theo locale

| Chuỗi gốc | Quy ước nguồn | Số chuẩn |
|---|---|---:|
| 1.234,56 | vi-VN: dấu chấm nhóm, dấu phẩy thập phân | 1234.56 |
| 1,234.56 | en-US: dấu phẩy nhóm, dấu chấm thập phân | 1234.56 |
| 1 234,56 | Nguồn xác nhận dấu cách nhóm | 1234.56 |
| 1.250.000 | vi-VN | 1250000 |
| 1,250,000 | en-US | 1250000 |
| 1,234 | Không rõ locale | **Mơ hồ** |
| 12,5% | vi-VN, phần trăm | Tỷ lệ **0.125** |
| (500.000) | vi-VN, dấu ngoặc biểu thị âm | **-500000** |

Không xóa toàn bộ dấu chấm/phẩy trước khi biết quy tắc. Với chuỗi **1,234** không có metadata, không thể biết đang nói đến **1234** hay **1.234**.

Dấu ngoặc âm chỉ hợp lệ khi **hợp đồng nguồn** quy định. Nếu ngoặc chỉ mang ý nghĩa chú thích, tự chuyển thành số âm sẽ sai.

### 5.2. Phân biệt đơn vị và loại trường

- **Số lượng** thường là số nguyên, có đơn vị như cái, kg, kiện.
- **Giá trị đo** có thể là số thập phân, cần độ chính xác và ngưỡng hợp lệ.
- **Tỷ lệ** có thể lưu dạng **0–1** theo quy ước mô hình; hiển thị thành **%**.
- **Mã ID** có thể toàn chữ số nhưng phải giữ kiểu chuỗi.
- **Số tiền** phải có **currency_code** và dấu âm đúng nghiệp vụ.

Khi nguồn cung cấp **12,5**, cần biết đó là **12,5%** hay **12,5 lần**, không mặc nhiên chia cho 100.

### 5.3. NULL khác 0

**NULL** có thể nghĩa là chưa biết hoặc chưa cung cấp; **0** là số đo thực sự bằng 0. Nếu thay mọi giá trị trống bằng 0, tỷ lệ trung bình, KPI hoàn thành hay báo cáo doanh thu có thể bị sai.

Chỉ gán 0 khi quy tắc nghiệp vụ xác định là phù hợp. Bản ghi không parse được phải có mã lỗi, không dùng 0 để che giấu.

### 5.4. Kiểu số và làm tròn

Với tiền cần đối soát, ưu tiên kiểu thập phân chính xác như **DECIMAL/NUMERIC** theo hỗ trợ của hệ thống. Kiểu số thực dấu phẩy động có thể tạo sai số biểu diễn nhỏ trong phép tính thập phân.

Phải xác định:

- Độ chính xác và số chữ số lẻ thích hợp cho từng đồng tiền, nghiệp vụ.
- Giá trị quá lớn, âm, bằng 0 hay thiếu có hợp lệ không.
- Nguồn cung cấp **đồng**, **nghìn đồng** hay **triệu đồng**.
- Quy tắc **làm tròn từng dòng hay sau tổng**.

Định dạng hiển thị số đã rút gọn, ví dụ **1,2 triệu**, không nên trở thành số đầu vào cho tổng hợp chính thức.

## 6. Chuẩn hóa tiền tệ

### 6.1. Cấu trúc dữ liệu tiền

Nên tách tối thiểu:

| Trường chuẩn | Ví dụ | Ý nghĩa |
|---|---|---|
| amount_original | 19.99 | Số parse đúng theo nguồn |
| currency_code | USD | Mã tiền nguồn |
| transaction_type | SALE / REFUND | Loại nghiệp vụ |
| signed_amount | -500000 | Tiền đã áp dụng dấu, đúng đơn vị nguồn |
| amount_reporting | Có thể NULL | Giá trị đã quy đổi theo chính sách |
| reporting_currency | VND | Tiền dùng trên báo cáo |
| fx_rate / fx_rate_date | Có thể NULL | Tỷ giá và ngày áp dụng |
| fx_rate_type | Theo nghiệp vụ | Loại tỷ giá để đối soát |

Không thể cộng **500.000 VND + 19.99 USD** thành một con số tổng có ý nghĩa. Hãy **nhóm theo currency_code** hoặc quy đổi sang đồng tiền báo cáo bằng tỷ giá đã duyệt.

### 6.2. Ánh xạ mã và ký hiệu

| Dữ liệu thô | Giá trị chuẩn nếu nguồn đã xác nhận |
|---|---|
| vnd, VNĐ, ₫ | VND |
| usd, USD | USD |
| $ | **Không đủ cơ sở** nếu chưa biết nguồn |
| Ký hiệu lạ | UNKNOWN_CURRENCY và kiểm tra nguồn |

Ký hiệu **$** có thể biểu diễn nhiều đồng tiền. Đừng tự đoán là USD khi dữ liệu không cung cấp mã tiền.

### 6.3. Âm, hoàn tiền, thuế và phí

Với nguồn bán hàng, phải biết số **đã gồm VAT chưa**, **đã trừ chiết khấu chưa**, **có bao gồm phí vận chuyển không**, **hoàn tiền có mang dấu âm không**. Chỉ thay đổi cách hiển thị tiền không giải quyết được khác biệt nghiệp vụ này.

Giả sử theo hợp đồng nguồn:

- SALE dùng số dương.
- REFUND biểu thị bằng số âm; dấu ngoặc ngoài tiền là dấu âm.
- Mỗi dòng là một **biến động giá trị**; đây chưa phải doanh thu kế toán.

Khi đó **(500.000)** được parse thành **-500000** nếu đến từ nguồn đã xác nhận quy ước. Không tự loại số âm khỏi tổng, vì có thể làm doanh thu bị tăng giả.

### 6.4. Quy đổi tiền và làm tròn

Ví dụ tỷ giá **giả định**, đã được nghiệp vụ chấp thuận cho phép tính minh họa: **1 USD = 24.500 VND**.

~~~text
19.99 USD × 24.500 VND/USD = 489.755 VND
~~~

Đây là số học minh họa, **không phải tỷ giá thị trường hiện tại**. Khi triển khai thật, phải biết:

- Nguồn và loại tỷ giá.
- Ngày tỷ giá gắn với ngày giao dịch, ngày báo cáo hay kỳ chốt.
- Cách xử lý ngày không có tỷ giá.
- Cách làm tròn và lưu giá trị.
- Quy tắc đối soát chênh lệch tỷ giá.

Cột **"489.755 ₫"** chỉ nên được tạo ở bước hiển thị cuối cùng, không dùng để tính toán tiếp.

## 7. Quy trình làm sạch có kiểm soát

### Bước 1 — Ghi hồ sơ nguồn

Mỗi nguồn phải có **source_id**, owner, loại file/API, encoding, thứ tự cột, kiểu dữ liệu, locale, múi giờ, đơn vị tiền, grain và nhịp cập nhật. Nếu thiếu metadata quyết định cách parse, cách ly và yêu cầu bổ sung thay vì thử ngẫu nhiên các định dạng.

### Bước 2 — Giữ nguyên raw

Lưu dữ liệu gốc, mã dòng, thời điểm nạp, lô nhập và phiên bản quy tắc. Tránh sửa trực tiếp trên bản duy nhất, nhất là thao tác **Find & Replace** hàng loạt không thể truy vết.

### Bước 3 — Parse và chuẩn hóa theo loại trường

- Văn bản: kiểm soát Unicode, khoảng trắng, mã chuẩn.
- Ngày: parser nghiêm ngặt theo format nguồn, chuyển timezone khi cần.
- Số: parse theo locale, kiểm tra dấu và đơn vị.
- Tiền: chuẩn mã tiền, số âm và tỷ giá, có quy tắc làm tròn.

### Bước 4 — Kiểm tra nghiệp vụ

Ví dụ: khóa không rỗng; không trùng nếu grain yêu cầu; ngày hợp lệ; mã trạng thái/tiền được hỗ trợ; số âm chỉ với giao dịch phù hợp; tổng theo kỳ/nguồn có thể đối soát.

### Bước 5 — Cách ly lỗi

| error_code | Ví dụ | Hướng xử lý |
|---|---|---|
| INVALID_DATE | 31/02/2027 | Giữ raw, trả về nguồn xác minh |
| AMBIGUOUS_DATE | 03/04/2027 khi chưa biết format | Yêu cầu định dạng nguồn |
| UNKNOWN_LOCALE | 1,234 khi thiếu quy ước số | Không đoán dấu ngăn cách |
| INVALID_NUMBER | 12x.000 | Cách ly và giữ raw |
| UNKNOWN_CURRENCY | $ thiếu ngữ cảnh | Xác định tiền tệ trước khi SUM |
| MISSING_REQUIRED | Thiếu mã đơn | Không đưa vào tập đòi hỏi khóa |
| DUPLICATE_KEY | Trùng khóa snapshot | Kiểm tra grain và phiên bản |
| OUT_OF_RANGE | Số lượng âm khi nguồn cấm | Kiểm tra với owner |

Một dòng sai ngày có thể vẫn có số tiền parse hợp lệ trong staging, nhưng **không được coi là dòng VALID cho báo cáo cần ngày hợp lệ**. Đừng xóa âm thầm các dòng lỗi; lưu **lý do, trách nhiệm xử lý và kết quả khắc phục**.

### Bước 6 — Đối soát rồi phát hành

Đối chiếu:

- Tổng số dòng raw = số dòng VALID + số dòng cách ly và các trạng thái khác có quy tắc.
- Số khóa duy nhất, số dòng trùng và tỷ lệ null.
- Tổng tiền theo **tiền tệ, ngày và loại giao dịch**, không cộng lẫn.
- Ngày giáp ranh tháng/quý/năm trước và sau chuyển đổi.
- Ngày chốt, thời gian nạp muộn, phiên bản quy tắc.

Dashboard hoặc báo cáo chính thức nên hiển thị **thời điểm dữ liệu**, **trạng thái chốt** và **phạm vi dữ liệu chưa được xác minh** khi các dòng lỗi có thể ảnh hưởng quyết định.

## 8. Ví dụ xuyên suốt: chuẩn hóa giao dịch đa nguồn

Xét **7 dòng giả định** gồm bán hàng và hoàn tiền. Mỗi dòng là một **biến động giá trị**, chưa đủ cơ sở gọi là doanh thu được ghi nhận theo chính sách kế toán.

**Quy ước nguồn:**

| source_id | Định dạng ngày | Quy ước số | Múi giờ và tiền |
|---|---|---|---|
| SRC_VN | dd/MM/yyyy HH:mm | Dấu chấm nhóm, dấu phẩy thập phân | Asia/Ho_Chi_Minh, VND |
| SRC_INTL | ISO 8601 có Z | en-US, dấu chấm thập phân | UTC, USD |
| SRC_UNKNOWN | Chưa có hợp đồng | Chưa rõ locale | Chưa đủ cơ sở parse |

SRC_VN xác nhận dấu ngoặc ngoài biểu thị số âm với bản ghi **REFUND**; ký hiệu **₫, VNĐ, VND** cùng chỉ VND. **order_code** luôn là chuỗi có thể bắt đầu bằng 0.

### 8.1. Dữ liệu thô

| Dòng | Nguồn | order_code | customer_raw | event_time_raw | amount_raw | currency_raw | event_type |
|---|---|---|---|---|---|---|---|
| R01 | SRC_VN | 000123 | "  Công ty An  " | 31/03/2027 23:50 | 1.250.000 | ₫ | SALE |
| R02 | SRC_VN | 000124 | CÔNG TY BÌNH | 01/04/2027 00:10 | 2.000.000 | VND | SALE |
| R03 | SRC_VN | 000125 | Công ty Bình | 01/04/2027 09:00 | (500.000) | VNĐ | REFUND |
| R04 | SRC_VN | 000126 | Đại lý C | 02/04/2027 10:00 | 1.234.000 | vnd | SALE |
| R05 | SRC_UNKNOWN | 000127 | Khách lẻ | 03/04/2027 | 1,234.56 | VND | SALE |
| R06 | SRC_VN | 000128 | Khách lẻ | 31/02/2027 11:00 | 250.000 | VND | SALE |
| R07 | SRC_INTL | 000129 | Client D | 2027-03-31T17:10:00Z | 19.99 | USD | SALE |

Khoảng trắng ở R01/R03 có thể chứa **non-breaking space**; khi làm việc với nguồn thật cần kiểm tra ký tự và xử lý theo quy tắc đã thống nhất.

### 8.2. Kết quả chuẩn hóa

| Dòng | order_code kiểu TEXT | Ngày Việt Nam | signed_amount | Tiền | Trạng thái |
|---|---|---|---:|---|---|
| R01 | 000123 | 31/03/2027 | 1.250.000 | VND | VALID |
| R02 | 000124 | 01/04/2027 | 2.000.000 | VND | VALID |
| R03 | 000125 | 01/04/2027 | -500.000 | VND | VALID |
| R04 | 000126 | 02/04/2027 | 1.234.000 | VND | VALID |
| R05 | 000127 | Chưa xác định | — | VND | AMBIGUOUS / UNKNOWN_LOCALE |
| R06 | 000128 | — | — | VND | INVALID_DATE |
| R07 | 000129 | 01/04/2027 | 19.99 | USD | VALID |

**Diễn giải:**

- **R01:** Trim tên thành **Công ty An**; giữ mã **000123**; parse số 1.250.000 VND.
- **R02:** Không được kết luận tên viết hoa là một khách hàng cụ thể khi thiếu khóa định danh; ngày 01/04 theo SRC_VN.
- **R03:** Theo hợp đồng SRC_VN, ngoặc đơn với REFUND nghĩa là **-500000 VND**.
- **R04:** **vnd** trở thành mã chuẩn **VND**.
- **R05:** Không đủ thông tin để biết định dạng ngày và locale số; cách ly và yêu cầu xác nhận nguồn.
- **R06:** **31/02/2027** không tồn tại. Dù tiền có thể parse, bản ghi không đạt điều kiện ngày bắt buộc hợp lệ.
- **R07:** 17:10 UTC ngày 31/03 = **00:10 ngày 01/04 tại Việt Nam**, vẫn giữ **19.99 USD** nếu chưa có chính sách quy đổi.

### 8.3. Đối soát theo tiền tệ

Từ **bốn dòng VND hợp lệ R01–R04**:

~~~text
Tổng biến động VND hợp lệ
= 1.250.000 + 2.000.000 - 500.000 + 1.234.000
= 3.984.000 VND
~~~

**R07 = 19.99 USD** phải được báo riêng hoặc quy đổi theo tỷ giá được phê duyệt. Không cộng số 19.99 vào 3.984.000 rồi ghi đơn vị VND.

Tỷ lệ dòng đã được chấp nhận:

~~~text
Tổng dòng nguồn:          7
Dòng VALID:               5 (R01, R02, R03, R04, R07)
Dòng chưa hợp lệ:         2 (R05, R06)
Tỷ lệ VALID:              5 / 7 × 100% ≈ 71,43%
Tỷ lệ cần xử lý:          2 / 7 × 100% ≈ 28,57%
~~~

Đây là tỷ lệ kiểm tra của **bộ dữ liệu minh họa bảy dòng**, không đại diện cho chất lượng một hệ thống thật.

### 8.4. Tác động đến phân kỳ KPI

Giả sử tổ chức dùng lịch tài chính từ **01/04** và gọi năm tài chính theo năm kết thúc:

- R01 ngày 31/03/2027 thuộc **FY2027-P12**.
- R02, R03, R04, R07 tại Việt Nam thuộc **FY2028-P01**.
- R05, R06 chưa được đưa vào KPI theo ngày vì còn lỗi/mơ hồ.

Nếu không chuyển UTC sang ngày Việt Nam trước khi phân kỳ, R07 sẽ bị xếp nhầm vào kỳ tháng 3.

## 9. Áp dụng trong Excel và Power Query

### 9.1. Nhập dữ liệu với kiểu được xác định

Khi nhập CSV hoặc Excel:

1. Xác nhận **encoding**, delimiter và header.
2. Giữ mã định danh như **order_code** ở kiểu **Text** ngay từ lúc nhập.
3. Với trường ngày/số còn là chuỗi, đừng để phần mềm tự đoán locale.
4. Xác nhận đúng format theo **source_id** trước khi đổi kiểu.
5. Kiểm tra một số dòng ranh giới và tổng sau khi nạp.

Một file CSV được tự động đổi kiểu có thể **mất số 0 đầu mã** hoặc **đảo tháng/ngày** mà không hiện thông báo lỗi.

### 9.2. Công thức Excel minh họa

Giả sử ô A2 chứa chuỗi **1.250.000** từ nguồn vi-VN:

~~~excel
=NUMBERVALUE(A2; ","; ".")
~~~

Kết quả là **1250000**. Một số cấu hình Excel dùng **dấu phẩy** ngăn tham số, khi đó phải điều chỉnh dấu phân cách tham số công thức. Tham số về dấu thập phân và phân nhóm vẫn phải tương ứng định dạng nguồn.

Không dùng công thức trên để đoán giá trị **1,234** từ một nguồn chưa có locale. Với tỷ lệ, phải biết nguồn đang viết giá trị ở dạng **12,5%** hay **0,125**, rồi mới thống nhất thang đo.

### 9.3. Power Query M: parse có culture và giữ trạng thái lỗi

Đoạn sau minh họa với bảng **RawVN** đã được nhập các cột nguyên liệu dưới dạng text:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="RawVN"]}[Content],
    WithAmountResult = Table.AddColumn(
        Source,
        "amount_try",
        each try Number.FromText(
            Text.Trim(Text.From([amount_raw])),
            "vi-VN"
        ),
        type any
    ),
    WithDateResult = Table.AddColumn(
        WithAmountResult,
        "date_try",
        each try DateTime.FromText(
            Text.From([event_time_raw]),
            [Format="dd/MM/yyyy HH:mm", Culture="vi-VN"]
        ),
        type any
    )
in
    WithDateResult
~~~

**Ý nghĩa:** Biểu thức **try** trả về bản ghi kết quả để biết **HasError** và đọc **Value** khi thành công; lỗi được giữ để kiểm tra, thay vì tự chuyển thành 0. Đoạn mã chỉ xử lý ví dụ **SRC_VN** và chưa có bước chuẩn hóa dấu ngoặc âm hay múi giờ. Hai bước đó phải được thực hiện theo hợp đồng nguồn ở bước thích hợp.

Để xây bản chạy production, cần thêm cột **validation_status**, **error_code**, cách xử lý null và kiểu số tiền phù hợp cho đối soát. Không được chuyển một lỗi ngày thành hàng VALID chỉ vì phần tiền parse được.

### 9.4. Kiểm tra sau refresh

Với ví dụ bảy dòng, một bảng kiểm tra nên cho thấy:

| Kiểm tra | Kết quả |
|---|---:|
| Số dòng raw | 7 |
| Dòng VALID | 5 |
| Dòng cách ly | 2 |
| Tổng VND hợp lệ | 3.984.000 VND |
| Tổng USD hợp lệ chưa quy đổi | 19.99 USD |
| Mã 000123 bị mất số 0 đầu | 0 |
| Dòng ngày sai | 1 |
| Dòng thiếu quy tắc định dạng | 1 |

Nếu báo cáo chỉ hiển thị **3.984.000 VND**, người xem cũng cần biết có hai bản ghi chưa được xác minh, để không hiểu đây là tổng đầy đủ của tất cả các dòng nguồn.

## 10. Mô hình BI và SQL sau chuẩn hóa

Sau khi xử lý ở staging, truy vấn báo cáo nên sử dụng trường có kiểu chính xác:

~~~sql
SELECT
    business_date,
    currency_code,
    SUM(signed_amount) AS total_amount
FROM fact_value_change
WHERE validation_status = 'VALID'
GROUP BY business_date, currency_code
ORDER BY business_date, currency_code;
~~~

Truy vấn giả định bảng đã có **business_date**, **currency_code**, **signed_amount**. Số tiền được **tổng hợp riêng theo loại tiền**, không trộn USD với VND.

Kiểm soát thêm:

- **Grain:** Một đơn có thể có nhiều dòng mặt hàng hoặc sự kiện. Không nhân bản số tiền khi JOIN.
- **Ngày nghiệp vụ:** Xác định theo mốc đúng, không dùng ngày nạp thay cho ngày phát sinh.
- **Thứ tự thao tác:** Parse và kiểm tra kiểu trước khi tổng hợp; định dạng hiển thị sau khi tính.
- **Tỷ lệ:** Tính từ tổng tử số/tổng mẫu số phù hợp, không lấy trung bình đơn giản các tỷ lệ có mẫu số khác nhau.
- **Lịch sử và quyền truy cập:** Raw có thể chứa dữ liệu cá nhân; chỉ cấp quyền cần thiết.

## 11. Tiêu chí chấp nhận cho một quy trình chuẩn hóa

| Nhóm | Kiểm thử cần có |
|---|---|
| Schema | Mã có kiểu chuỗi, ngày có kiểu DATE/timestamp, tiền có kiểu số |
| Văn bản | Không mất số 0 đầu; tên và mã kênh chuẩn hóa theo chính sách |
| Ngày | Ngày không tồn tại bị từ chối; timestamp chuyển đúng múi giờ |
| Số | Parse đúng locale; không có giá trị mơ hồ trong tập VALID |
| Tiền | Có mã tiền hợp lệ; tổng hợp đúng đơn vị và dấu |
| Toàn vẹn | Mỗi raw có trạng thái, không bị xóa âm thầm |
| Đối soát | Tổng theo ngày, tiền tệ, loại giao dịch khớp theo cùng phạm vi |
| Truy vết | Lưu source_id, rule_version, lô nạp và error_code |
| Cập nhật | Có thời gian làm mới, trạng thái kỳ và xử lý dữ liệu muộn |

**Bộ kiểm thử biên** nên gồm:

- **" web "** và **"WEB"** cùng về mã WEB khi quy tắc đã duyệt.
- **"000123"** không bị mất số 0 đầu.
- **"03/04/2027"** có kết quả khác nhau dưới dd/MM và MM/dd.
- **31/02/2027** bị đánh dấu INVALID_DATE.
- **2027-03-31T17:10:00Z** thuộc ngày 01/04 tại Việt Nam.
- **1.234,56** và **1,234.56** chỉ cùng ra 1234.56 với profile tương ứng.
- **12,5%** trở thành tỷ lệ **0.125** nếu đó là chuẩn mô hình.
- **(500.000)** là âm **chỉ khi** nguồn định nghĩa như vậy.
- **$** không được tự động đoán thành USD.
- **NULL** và **0** không bị đồng nhất.

Không nên “làm sạch cho đạt 100% VALID” bằng cách điền giá trị đoán cho mọi lỗi. Cần thống kê tỷ lệ lỗi, giải quyết nguồn gây lỗi và công bố các giới hạn còn lại.

## 12. Các sai lầm thường gặp

### Dùng một quy tắc parse cho nhiều locale

Việc xóa mọi dấu chấm sẽ biến **19.99** thành **1999** ở nguồn en-US. Cần **source profile** và parser phù hợp từng trường.

### Chỉ đổi định dạng ô mà không đổi kiểu

Bảng Excel nhìn giống số có thể thực chất chứa chuỗi, khiến tổng hoặc so sánh bị sai. Cần kiểm tra kiểu thực tế và kết quả phép tính.

### Dùng tỷ lệ parse thành công để kết luận ngày đúng

Ngày 05/06 có thể hợp lệ theo cả dd/MM và MM/dd, nhưng là hai ngày khác nhau. **Hợp đồng định dạng** là yêu cầu bắt buộc.

### Tự bỏ dấu, đổi hoa/thường rồi gộp khách hàng

Tên gần giống nhau không chứng minh trùng danh tính. So khớp tên chỉ tạo **ứng viên**, cần ID hoặc quy trình xác minh.

### Thay lỗi bằng số 0

Một tiền sai định dạng bị đổi thành 0 sẽ làm tổng thiếu mà không thể truy dấu. Hãy cách ly và giữ raw.

### Cộng lẫn tiền tệ sau khi bỏ ký hiệu

Mã tiền là một phần của dữ liệu. Phép tổng thiếu currency_code hoặc tỷ giá được duyệt là sai ngữ nghĩa.

### Tính KPI từ giá trị đã làm tròn để hiển thị

Các thẻ KPI có thể làm tròn thành triệu, nghìn hay phần trăm; tổng chính thức phải tính từ số chuẩn trước khi định dạng.

### Không công bố số dòng bị cách ly

Nếu chỉ 5/7 dòng được xử lý, dashboard không được ngầm nói đó là tổng đầy đủ. Phải hiển thị trạng thái chất lượng và phạm vi hợp lệ.

## 13. Bài tập thực hành

Dùng **bộ dữ liệu 7 dòng ở mục 8**, các quy ước nguồn đã cho, không tự bổ sung dữ kiện.

### Bài 1 — Văn bản và mã định danh

1. Vì sao phải giữ mã **000123** dưới dạng chuỗi?
2. Kết quả làm sạch khoảng trắng của tên R01 là gì?
3. Có thể coi R02 và R03 cùng một khách hàng chỉ từ tên đã chuẩn hóa không?

### Bài 2 — Ngày và múi giờ

1. R07 có ngày UTC 31/03/2027. Ngày/giờ theo Việt Nam là gì?
2. Vì sao không tự sửa ngày **31/02/2027** của R06?
3. Cần thông tin nào để parse ngày **03/04/2027** của R05?

### Bài 3 — Số và tiền

1. Parse **1.250.000** từ SRC_VN.
2. Vì sao **1,234.56** của SRC_UNKNOWN chưa được đưa vào KPI?
3. Vì sao **(500.000)** được coi là âm ở R03 nhưng không được dùng như quy tắc chung cho mọi nguồn?
4. Có thể cộng trực tiếp **19.99 USD** vào tổng VND không?

### Bài 4 — Đối soát

1. Tính tổng biến động VND từ các dòng VALID.
2. Có bao nhiêu dòng VALID và bao nhiêu dòng cần xử lý?
3. Nếu báo cáo chỉ ghi 3.984.000 VND mà không chú thích R05, R06, người xem có thể hiểu sai điều gì?

### Bài 5 — Thiết kế pipeline

Một CSV có **order_code**, **event_time_raw**, **amount_raw**, **currency_raw** được nhập bằng tự nhận diện kiểu: số 0 đầu mã mất, ngày/tháng bị đảo. Hãy đề xuất ít nhất bốn bước để tránh lỗi trong lần nhập sau.

### Gợi ý tự đối chiếu

**Bài 1:** (1) Đây là mã định danh, không phải số để tính; (2) **Công ty An**; (3) **không**, cần ID hoặc đối soát danh tính.

**Bài 2:** (1) **01/04/2027 lúc 00:10** theo Việt Nam; (2) ngày không tồn tại, tự thay sẽ tạo dữ liệu giả; (3) cần định dạng ngày chính thức từ SRC_UNKNOWN.

**Bài 3:** (1) **1250000 VND**; (2) thiếu quy tắc locale; (3) vì chỉ SRC_VN có thỏa thuận dấu ngoặc biểu thị âm cho REFUND; (4) không, phải giữ riêng hoặc quy đổi theo tỷ giá đã duyệt.

**Bài 4:** (1) **1.250.000 + 2.000.000 - 500.000 + 1.234.000 = 3.984.000 VND**; (2) **5 VALID, 2 cần xử lý**; (3) người xem có thể tưởng tổng đã bao gồm toàn bộ dữ liệu gốc dù còn bản ghi chưa xác minh.

**Bài 5:** Một quy trình phù hợp: **(i)** giữ file raw, **(ii)** cấu hình encoding, delimiter và mã kiểu text khi nhập, **(iii)** dùng profile locale/ngày/tiền được xác nhận, **(iv)** parse nghiêm ngặt và cách ly lỗi, **(v)** đối soát tổng và số dòng, **(vi)** lưu phiên bản quy tắc và công bố trạng thái chất lượng.

## Ghi nhớ để áp dụng

Chuẩn hóa dữ liệu là biến các cách biểu diễn không nhất quán thành **giá trị có kiểu, đơn vị, mốc thời gian và ý nghĩa rõ ràng**, đồng thời giữ khả năng truy vết raw. Với văn bản, bảo vệ mã định danh và dấu; với ngày, xác định thứ tự ngày/tháng và múi giờ; với số, parse theo locale; với tiền, giữ mã tiền và chính sách quy đổi.

Trước khi phát hành KPI, hãy hỏi: **“Giá trị này được đọc theo quy tắc nào? Còn dòng nào mơ hồ hoặc không hợp lệ? Tổng số sau chuẩn hóa đã đối soát đúng theo ngày, tiền tệ và phạm vi nghiệp vụ chưa?”**. Câu trả lời phải kiểm tra được, không chỉ nhìn vào một dashboard có vẻ hợp lý.
