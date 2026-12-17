# Chuẩn hóa tên hiển thị, mô tả, định dạng và nhóm trường

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, cùng một dữ liệu có thể xuất hiện trên báo cáo Excel, Power BI, Tableau hoặc Looker với những tên gọi, định dạng và vị trí khác nhau. Ví dụ cùng một chỉ số có nơi gọi là **“Doanh thu”**, nơi gọi **“Giá trị đơn”**, có báo cáo hiển thị **4.000.000 ₫**, có báo cáo hiển thị **4,0** nhưng không ghi đơn vị **triệu đồng**. Người xem dễ hiểu nhầm hai con số là khác nhau, hoặc tệ hơn, cho rằng chúng tương đương dù công thức khác nhau.

**Lớp ngữ nghĩa (semantic layer)** giúp đưa dữ liệu kỹ thuật thành các **trường, chiều phân tích và thước đo có ý nghĩa nghiệp vụ thống nhất**. Bài học này tập trung vào bốn yếu tố người dùng trực tiếp nhìn thấy và sử dụng:

1. **Tên hiển thị**: Người dùng nhìn thấy trường hoặc KPI được gọi là gì?
2. **Mô tả**: Trường có ý nghĩa gì, dùng và không dùng trong trường hợp nào?
3. **Định dạng**: Giá trị là tiền, số lượng, tỷ lệ, ngày hay mã; có đơn vị và độ chính xác nào?
4. **Nhóm trường**: Các trường được sắp xếp ra sao để người dùng dễ tìm, chọn đúng và tránh nhầm lẫn?

Sau bài học, bạn có thể:

- Phân biệt tên kỹ thuật với tên nghiệp vụ, chọn tên hiển thị nhất quán.
- Viết mô tả đủ chi tiết cho **dimension** (chiều dữ liệu), **measure** (thước đo/KPI) và trường hỗ trợ.
- Thiết lập kiểu, đơn vị, định dạng và quy tắc tổng hợp đúng ngữ nghĩa.
- Tổ chức trường vào nhóm chủ đề, phân cấp và thứ tự phù hợp với tác vụ báo cáo.
- Tạo từ điển siêu dữ liệu (metadata dictionary), kiểm tra tác động thay đổi và đối soát kết quả giữa công cụ BI.
- Đánh giá một giao diện dữ liệu có thật sự giúp người dùng ra quyết định đúng hay chỉ “trông gọn đẹp”.

> **Phạm vi:** Các bản ghi, công thức và tên phòng ban dùng trong bài đều là **giả định đào tạo**. Không mặc định đây là dữ liệu, quy tắc kế toán hoặc mô hình báo cáo thực tế của bất kỳ tổ chức nào.

## 1. Vì sao chuẩn hóa giao diện trường là việc của quản trị dữ liệu?

Giả sử một nhân viên mở danh sách trường trong công cụ BI và thấy:

~~~text
order_id
date_key
net_amount_vnd
cogs_vnd
sum_net
gp_pct
channel_code
~~~

Những tên này phù hợp để kỹ sư xác định cột, nhưng chưa trả lời được:

- **sum_net** có bao gồm đơn hủy và hoàn hàng không?
- **date_key** là ngày tạo, xác nhận, giao hay ghi nhận doanh thu?
- **gp_pct** là biên lãi gộp tính từ tổng hay trung bình các tỷ lệ theo từng đơn?
- **net_amount_vnd** có bao gồm thuế, phí giao hàng, chiết khấu không?
- **channel_code** trống có bị loại khỏi dashboard hay được giữ thành nhóm chưa xác định?

Một lớp ngữ nghĩa tốt có thể hiển thị:

~~~text
Bán hàng
  Kênh bán
  Số đơn đủ điều kiện
  Giá trị đơn đủ điều kiện (VND)
  Giá trị đơn trung bình (VND/đơn)

Lãi gộp
  Giá vốn của đơn đủ điều kiện (VND)
  Lãi gộp mô phỏng (VND)
  Biên lãi gộp mô phỏng (%)

Thời gian
  Ngày xác nhận đơn
  Tháng xác nhận
~~~

Sự khác biệt không chỉ là dịch tên tiếng Anh. Phía sau phải có **định nghĩa KPI, loại ngày, điều kiện lọc, kiểu dữ liệu, cách tổng hợp và quyền sở hữu** đúng với cách hiển thị.

Nếu chỉ đổi tên **net_amount_vnd** thành **“Doanh thu”** nhưng nguồn mới phản ánh giá trị đơn đặt hàng, người dùng có thể ra quyết định sai ngay cả khi dashboard chạy không lỗi.

## 2. Lớp ngữ nghĩa nằm ở đâu trong hệ thống BI?

Một mô hình dữ liệu có thể chuẩn về khóa, quan hệ và grain nhưng vẫn khó sử dụng nếu trường không được diễn giải theo ngôn ngữ nghiệp vụ.

~~~mermaid
flowchart LR
    A["Nguồn nghiệp vụ / Excel / API"] --> B["Làm sạch, đối soát, mô hình dữ liệu"]
    B --> C["Lớp ngữ nghĩa"]
    C --> D["Trường & nhóm trường dễ hiểu"]
    C --> E["Measure & định nghĩa KPI"]
    C --> F["Định dạng, lịch, đơn vị, phân quyền"]
    D --> G["Excel / Power BI / Tableau / Looker"]
    E --> G
    F --> G
    H["Chủ sở hữu nghiệp vụ & dữ liệu"] --> C
~~~

Các thành phần cần phân biệt:

| Thành phần | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Nguồn dữ liệu** | Dữ liệu sinh ra ở đâu, cập nhật khi nào? | Bảng đơn hàng từ hệ thống bán |
| **Mô hình vật lý/logic** | Khóa, grain, bảng và quan hệ thế nào? | Một dòng trên một đơn; nối dim_channel |
| **Lớp ngữ nghĩa** | Trường/KPI có nghĩa gì và sử dụng thế nào? | “Số đơn đủ điều kiện”, chỉ đếm CONFIRMED/DELIVERED |
| **Trình bày báo cáo** | Người dùng nhìn thấy biểu đồ, bảng, bộ lọc gì? | Thẻ KPI và phân rã theo kênh |
| **Quản trị** | Ai duyệt định nghĩa, kiểm tra, thay đổi và cấp quyền? | Owner kinh doanh phê duyệt công thức |

Lớp ngữ nghĩa có thể được thể hiện bằng mô hình dữ liệu dùng chung, các measure, metadata về trường, bảng danh mục, mô hình được xuất bản hoặc một dịch vụ chuyên dụng. **Không phải mọi công cụ BI đều có cấu trúc hay thuật ngữ giống nhau**, nhưng mục tiêu nhất quán là **một định nghĩa có thể tái sử dụng** thay vì nhiều báo cáo tự tính khác nhau.

### 2.1. Dimension, measure và thuộc tính kỹ thuật

- **Dimension (chiều):** Dùng để chia và lọc dữ liệu, ví dụ kênh bán, cửa hàng, khu vực, ngày.
- **Measure (thước đo):** Giá trị được tính trong ngữ cảnh lọc, ví dụ số đơn, tổng giá trị đơn, biên lãi gộp.
- **Thuộc tính kỹ thuật:** Khóa thay thế, mã liên kết, thời điểm đồng bộ, cờ kiểm tra, trường phục vụ xử lý nhưng không nhất thiết phải xuất hiện trong danh sách chọn trường của người xem.

Một trường kiểu số **không tự động là measure có thể SUM**. Mã cửa hàng dạng số vẫn là dimension/định danh; tỷ lệ hay đơn giá không cộng dồn như số lượng.

## 3. Quy tắc đặt tên hiển thị

### 3.1. Tách tên kỹ thuật khỏi tên người dùng

Tên vật lý và tên hiển thị phục vụ hai nhóm nhu cầu khác nhau:

| Tên kỹ thuật | Tên hiển thị đề xuất | Lý do |
|---|---|---|
| order_id | **Mã đơn hàng** | Giữ nghĩa định danh, không phải số đơn |
| channel_code | **Kênh bán** | Thuật ngữ nghiệp vụ quen thuộc |
| confirmed_at_utc | **Thời điểm xác nhận (UTC)** | Nêu rõ mốc và múi giờ |
| confirmed_date_vn | **Ngày xác nhận (giờ Việt Nam)** | Phục vụ phân kỳ theo ngày địa phương |
| net_amount_vnd | **Giá trị đơn sau chiết khấu (VND)** | Không tự gọi là doanh thu kế toán |
| cogs_vnd | **Giá vốn đơn hàng (VND)** | Nêu đơn vị và phạm vi nguồn |
| eligible_order_value_vnd | **Giá trị đơn đủ điều kiện (VND)** | Tách measure khỏi tiền gốc mọi trạng thái |
| eligible_order_count | **Số đơn đủ điều kiện** | Thể hiện phép đếm đã có quy tắc |
| simulated_gross_margin_pct | **Biên lãi gộp mô phỏng (%)** | Tránh nhầm với biên lợi nhuận toàn doanh nghiệp |

**Tên hiển thị không thể thay cho mô tả.** Chẳng hạn “Giá trị đơn đủ điều kiện” vẫn cần giải thích điều kiện đủ và ngày tính.

### 3.2. Sáu nguyên tắc đặt tên

1. **Dùng từ nghiệp vụ rõ ràng:** “Số đơn” thay vì “Count”, “Ngày xác nhận” thay vì “Date 2”.
2. **Không viết tắt khó hiểu:** Nếu sử dụng AOV, GM hoặc SLA, giải thích ở mô tả và cân nhắc hiển thị tên đầy đủ.
3. **Phân biệt khái niệm gần nhau:** “Giá trị đơn”, “Doanh thu ghi nhận”, “Số tiền thu được” có thể dùng nguồn và ngày khác nhau.
4. **Nhất quán ngôn ngữ:** Thống nhất cách dùng “Kênh bán” hay “Kênh kinh doanh”; không để một khái niệm có ba tên tùy dashboard.
5. **Đơn vị khi cần:** “Giá trị đơn (VND)”, “Biên lãi gộp (%)”; khi bộ chọn tiền tệ động, tên/nhãn phụ cần phản ánh đơn vị đang chọn.
6. **Ngắn gọn nhưng không mơ hồ:** Có thể rút gọn nhãn trên biểu đồ, nhưng tên chính thức và chú giải phải đủ thông tin để hiểu.

Tên hiển thị có thể chứa dấu tiếng Việt, còn **tên kỹ thuật ổn định** thường thuận tiện cho mã nguồn và các kết nối. Không nên đổi tên cột vật lý hàng loạt chỉ để cải thiện cách hiển thị.

### 3.3. Một khái niệm, một tên chuẩn trong cùng phạm vi

Ví dụ ở ba hệ thống:

| Giao diện | Tên không thống nhất | Tên chuẩn nên dùng |
|---|---|---|
| Dashboard A | Doanh số ròng | Giá trị đơn đủ điều kiện (VND) |
| Báo cáo Excel B | Sales | Giá trị đơn đủ điều kiện (VND) |
| Dashboard C | Net Revenue | Giá trị đơn đủ điều kiện (VND) |

Chỉ thống nhất tên sau khi **kiểm tra ba công thức thực sự giống nhau**. Nếu Dashboard C thực tế dùng doanh thu kế toán, phải giữ một tên riêng đúng nghĩa, **không ép hai KPI khác nhau chung một tên**.

### 3.4. Tên trùng và từ đồng nghĩa

Trong nhiều lĩnh vực, “Ngày” có thể là ngày đặt, ngày giao, ngày thanh toán hoặc ngày ghi nhận. Không nên có ba trường cùng tên **“Ngày”** trong bộ chọn trường mà không phân biệt vai trò.

Có thể lưu **từ đồng nghĩa tìm kiếm** cho trường (nếu công cụ hỗ trợ), ví dụ **“doanh số đơn hàng”** là một thuật ngữ người dùng thường tìm. Tuy nhiên, từ đồng nghĩa chỉ phục vụ khám phá; nó **không thay thế tên chuẩn** và không nên khiến hai khái niệm khác nhau bị coi là một.

## 4. Viết mô tả trường đủ để người khác sử dụng đúng

Mô tả chất lượng không phải câu chung chung “dùng để theo dõi kinh doanh”. Nó cần giúp người dùng trả lời: **trường đo gì, tính thế nào, ở grain nào, đơn vị gì, áp dụng khi nào và giới hạn ra sao**.

### 4.1. Mẫu mô tả dimension

Một mô tả dimension nên có:

- **Khái niệm:** Trường biểu thị điều gì?
- **Nguồn/khóa:** Đến từ hệ thống/bảng chuẩn nào; liên kết bằng khóa gì?
- **Giá trị hợp lệ:** Danh mục, ý nghĩa NULL, quy ước nhóm chưa biết.
- **Ngữ cảnh thời gian:** Nếu thay đổi theo thời gian, dùng giá trị tại ngày giao dịch hay hiện tại?
- **Điều kiện sử dụng:** Có giới hạn quyền xem hoặc nguồn cập nhật không?

Ví dụ **Kênh bán**:

> Kênh tiếp nhận đơn hàng theo danh mục kênh được bộ phận kinh doanh phê duyệt. Một đơn thuộc một kênh tại thời điểm xác nhận trong mô hình ví dụ. Mã nguồn chưa xác định được hiển thị là “Chưa xác định”; không tự loại khỏi tổng. Dữ liệu lấy từ danh mục kênh của nguồn bán hàng.

Mô tả này chính xác hơn câu “Kênh bán hàng của công ty”, vì nói rõ **một đơn một kênh** và cách xử lý trường thiếu.

### 4.2. Mẫu mô tả measure

Đối với measure cần ít nhất:

| Thành phần | Cần trả lời |
|---|---|
| **Tên** | KPI được gọi là gì? |
| **Định nghĩa** | Đo điều gì và không đo điều gì? |
| **Công thức** | SUM, DISTINCTCOUNT, tỷ lệ hay phép tính khác? |
| **Grain** | Một đơn, một dòng hàng, một khách hàng hay snapshot? |
| **Bộ lọc** | Loại trạng thái, thời gian, phạm vi, ngoại lệ nào? |
| **Đơn vị và hiển thị** | VND, đơn, %, ngày; có quy tắc làm tròn không? |
| **Loại ngày** | Ngày xác nhận, giao, ghi nhận hay chốt? |
| **Owner / nguồn** | Ai xác nhận và dữ liệu được lấy từ đâu? |
| **Giới hạn** | Có bao gồm thuế, phí, hoàn trả hoặc dữ liệu tạm tính không? |

Ví dụ **Giá trị đơn đủ điều kiện (VND)**:

> Tổng **net_amount_vnd** của các đơn có trạng thái **CONFIRMED** hoặc **DELIVERED** tại thời điểm dữ liệu được trích xuất, với grain một dòng trên một đơn. Giá trị nguồn là số tiền sau chiết khấu, trước VAT, không gồm phí giao theo hợp đồng dữ liệu giả định. Khi phân kỳ, sử dụng ngày xác nhận tại Việt Nam nếu KPI được báo cáo theo ngày. Không bao gồm PENDING, CANCELLED, RETURNED. Đây là **giá trị đơn quản trị**, không mặc định là doanh thu kế toán. Đơn vị: VND; người sở hữu quy tắc: bộ phận kinh doanh.

Mô tả đầy đủ có thể dài trong catalog, nhưng **tooltip** hoặc mô tả ngắn trên giao diện nên giữ những ý không thể thiếu: **đối tượng, công thức/phạm vi, đơn vị và giới hạn quan trọng**.

### 4.3. Mô tả phải phù hợp với kiểu sử dụng

Với trường **“Biên lãi gộp mô phỏng (%)”**, mô tả nên chỉ ra:

~~~text
Biên lãi gộp mô phỏng
= (Giá trị đơn đủ điều kiện - Giá vốn của đơn đủ điều kiện)
  / Giá trị đơn đủ điều kiện

Tính trong cùng bộ lọc, từ tổng tử số và tổng mẫu số.
Không lấy trung bình cộng các tỷ lệ kênh.
Trả BLANK/NULL khi mẫu số bằng 0 hoặc thiếu dữ liệu có ý nghĩa.
~~~

Nếu người dùng chỉ đọc “Lãi gộp %” mà không biết cách tính, họ có thể dùng phép trung bình không đúng.

### 4.4. Mô tả dài và mô tả ngắn

Một danh mục trường dùng chung có thể lưu:

- **display_name:** Tên chuẩn hiển thị.
- **short_description:** Một hoặc hai câu cho bộ chọn trường hoặc tooltip.
- **full_definition:** Công thức, grain, bộ lọc, đơn vị, ngày, ngoại lệ, dữ liệu nguồn.
- **business_owner, technical_owner:** Người phụ trách.
- **last_reviewed, version:** Thời điểm và phiên bản duyệt.
- **status:** Nháp, đã duyệt, không còn dùng, đang thay thế.

Không cần hiển thị toàn bộ chi tiết kỹ thuật lên dashboard, nhưng người dùng phải có đường truy cập tới định nghĩa khi cần kiểm chứng.

## 5. Chuẩn hóa định dạng: kiểu dữ liệu trước, trình bày sau

**Định dạng hiển thị không làm thay đổi ý nghĩa hoặc kiểu dữ liệu**. Một cột lưu số 0,35 cần được hiểu là tỷ lệ 35%, không phải số lượng 0,35 đơn hay giá trị 35 đồng.

| Loại trường | Giá trị lưu chuẩn | Hiển thị gợi ý | Lưu ý |
|---|---|---|---|
| Mã đơn | **"000123"** (text) | 000123 | Không làm mất số 0 đầu |
| Số đơn | **6** (integer) | 6 đơn | Không có số lẻ |
| Giá trị VND | **4000000** (decimal) | 4.000.000 ₫ | Ký hiệu và cách phân nhóm theo locale |
| Tỷ lệ | **0.35** (decimal) | 35,0% | Không nhân 100 hai lần |
| Ngày | DATE **2026-11-15** | 15/11/2026 | Định dạng không sửa ngày gốc |
| Timestamp UTC | Một thời điểm có múi giờ/UTC | 15/11/2026 09:00 (UTC) | Múi giờ phải rõ |
| Tỷ giá | **24500.1250** (decimal) | 24.500,1250 | Không định dạng như số tiền VND |
| Trường phân loại | **"MARKETPLACE"** | Sàn thương mại điện tử | Ánh xạ nhãn có kiểm soát |

### 5.1. Đơn vị và mức chia

Nếu KPI lưu **4000000 VND**, có thể hiển thị:

- **4.000.000 ₫**, hoặc
- **4,0 triệu đồng** (khi giá trị đã được chia 1.000.000 để hiển thị).

Không được hiển thị **“4,0 VND”** khi đang dùng đơn vị triệu đồng. Nếu trục biểu đồ có nhãn **“Triệu VND”**, cần bảo đảm con số trên trục thực sự theo đơn vị đó.

Định nghĩa **đơn vị lưu trữ** và **đơn vị trình bày** nên tách nhau. Measure tiền thường tính trên giá trị đầy đủ rồi định dạng sau, không SUM những chuỗi đã rút gọn thành “triệu”.

### 5.2. Phần trăm và tỷ lệ

Một tỷ lệ có thể lưu là **0,35** và hiển thị thành **35,0%**. Nếu trường nguồn đã lưu **35** với ý nghĩa **35%**, không được áp định dạng phần trăm một lần nữa mà không đổi scale: nhiều công cụ sẽ hiển thị thành **3.500%**.

Độ chính xác hiển thị cần phù hợp nghiệp vụ:

- Tỷ lệ chênh lệch nhỏ có thể cần 1–2 chữ số thập phân.
- Số tiền kế toán phải theo đơn vị tiền và quy định đối soát.
- Các tỷ lệ có mẫu số rất nhỏ cần chú giải để tránh quyết định dựa trên biến động ngẫu nhiên.

**Định dạng 35,0% không thay thế công thức đúng**. Nếu KPI có mẫu số 0, phải có chính sách hiển thị **trống, không áp dụng, hoặc cảnh báo**, không tự ghi **0%**.

### 5.3. Ngày, kỳ và múi giờ

Tên **“Ngày”** chưa đủ. Một mô hình có thể có:

- **Ngày tạo đơn**.
- **Ngày xác nhận đơn**.
- **Ngày giao thành công**.
- **Ngày ghi nhận doanh thu**.
- **Ngày cập nhật dữ liệu**.

Mỗi ngày cần metadata chỉ rõ **vai trò nghiệp vụ**, **múi giờ**, **cách phân kỳ** và loại ngày tài chính nếu có. Ví dụ nếu báo cáo theo ngày xác nhận tại Việt Nam, timestamp UTC phải được chuyển theo **Asia/Ho_Chi_Minh** trước khi lấy ngày. Đổi định dạng ngày trên dashboard **không sửa được** việc dùng sai vai trò ngày.

### 5.4. NULL, 0 và “Chưa xác định”

Phân biệt:

- **0:** Một giá trị đo thực sự bằng không.
- **NULL/BLANK:** Chưa có, không áp dụng hoặc chưa thể tính, tùy quy ước.
- **UNKNOWN:** Nhãn phân nhóm cho dimension chưa xác định, có thể được tạo để không bỏ rơi bản ghi.

Ví dụ, kênh bán NULL có thể hiển thị **“Chưa xác định”** và vẫn được cộng vào tổng KPI. Biên lãi gộp với mẫu số bằng 0 nên trả **NULL/BLANK hoặc N/A** theo chính sách, không mặc định bằng 0%.

### 5.5. Quy tắc tổng hợp là một phần của ngữ nghĩa

| Trường/KPI | Cách tổng hợp phù hợp | Không nên làm |
|---|---|---|
| Giá trị đơn đủ điều kiện | SUM trên tập đơn đúng grain | SUM sau JOIN nhân bản |
| Số đơn | Đếm mã đơn duy nhất khi grain yêu cầu | SUM mã đơn |
| Số lượng bán | SUM nếu đơn vị và grain đồng nhất | Cộng số lượng kg với cái |
| Đơn giá | Giá trị theo sản phẩm/bản ghi hoặc bình quân gia quyền theo định nghĩa | SUM đơn giá qua sản phẩm |
| Biên lãi gộp | Tổng lãi gộp / tổng giá trị đơn đủ điều kiện | Trung bình đơn giản các biên theo kênh |
| Tỷ lệ chuyển đổi | Tổng chuyển đổi / tổng cơ hội hợp lệ | SUM tỷ lệ của các nhóm |
| Số dư cuối kỳ | Giá trị tại mốc cuối kỳ phù hợp | SUM số dư các ngày |
| Mã cửa hàng | Dùng nhóm/lọc | SUM hoặc AVG mã |

Các thước đo **không cộng được qua thời gian** (như số dư cuối ngày) cần cách tổng hợp bán cộng gộp hoặc phép đo thời điểm phù hợp. Không nên mặc định SUM cho mọi cột kiểu số.

## 6. Nhóm trường theo cách người dùng đặt câu hỏi

Bộ chọn trường rất dài khiến người dùng chọn sai hoặc không tìm được KPI đã chuẩn hóa. Cần tổ chức theo **lĩnh vực sử dụng** thay vì chỉ theo tên bảng nguồn.

### 6.1. Một cấu trúc nhóm minh họa

~~~text
01. Tổng quan
    Số đơn đủ điều kiện
    Giá trị đơn đủ điều kiện (VND)
    Lãi gộp mô phỏng (VND)
    Biên lãi gộp mô phỏng (%)

02. Bán hàng
    Kênh bán
    Mã đơn hàng
    Giá trị đơn sau chiết khấu (VND)
    Giá trị đơn trung bình (VND/đơn)

03. Lãi gộp
    Giá vốn của đơn đủ điều kiện (VND)
    Lãi gộp mô phỏng (VND)
    Biên lãi gộp mô phỏng (%)

04. Thời gian
    Ngày xác nhận đơn
    Tháng xác nhận
    Quý xác nhận
    Năm tài chính theo ngày xác nhận

99. Kỹ thuật (ẩn khỏi người xem phổ thông)
    order_id_key
    confirmed_date_key
    source_updated_at_utc
    status_code
~~~

Đây là **một cách sắp xếp minh họa**, không phải bộ nhóm bắt buộc. Tùy công cụ, có thể tổ chức bằng **display folders**, bảng mô hình, subject areas, các view hay nhóm trường tương đương.

### 6.2. Nguyên tắc chọn nhóm

- **Theo tác vụ/khái niệm:** “Bán hàng”, “Khách hàng”, “Vận hành”, “Tài chính” hữu ích hơn “Bảng 1”, “Bảng 2”.
- **Không tạo quá nhiều nhóm nhỏ:** Một nhóm chỉ có một trường đơn lẻ thường khó khám phá; nhưng một nhóm chứa hàng trăm trường cũng khó dùng.
- **Nhóm từ tổng quan đến chi tiết:** KPI thường dùng ở phía trước, khóa kỹ thuật ở phía sau hoặc ẩn.
- **Giữ tên KPI thống nhất:** Nếu cùng KPI được truy cập từ nhiều nơi, tránh tạo bản sao công thức khác nhau chỉ để đặt trong hai folder.
- **Đặt nhóm theo vai trò ngày:** Ngày xác nhận và ngày giao phải được đặt tên đủ rõ, không trộn nhầm.
- **Giữ khả năng tìm kiếm:** Dùng từ khóa nghiệp vụ và mô tả ngắn, không yêu cầu người dùng nhớ tên bảng kỹ thuật.

### 6.3. Khi nào nên ẩn trường?

Có thể ẩn những trường chỉ phục vụ:

- Nối quan hệ: surrogate keys, các mã máy chỉ dùng JOIN.
- Sắp xếp: sort_index hoặc month_sort.
- Tính trung gian: tử số/mẫu số riêng nếu người dùng thường xuyên nhầm với KPI hoàn chỉnh.
- Giám sát kỹ thuật: source_row_id, ingest_timestamp, rule_version khi không liên quan trực tiếp tới phân tích phổ thông.

**Ẩn không phải bảo mật.** Người có quyền truy cập mô hình/nguồn vẫn có thể tiếp cận trường tùy tính năng và quyền. Dữ liệu nhạy cảm cần kiểm soát truy cập thật sự; không dựa vào “hide” để che thông tin.

### 6.4. Hierarchy và thứ tự sắp xếp

Một phân cấp có thể là:

- **Miền → Thành phố → Cửa hàng**.
- **Ngành hàng → Nhóm hàng → Sản phẩm**.
- **Năm → Quý → Tháng → Ngày**.

Nhưng phải kiểm tra **quan hệ giữa các cấp** và tính duy nhất của khóa. Ví dụ, nhiều cửa hàng có tên giống nhau tại các vùng khác nhau; không sử dụng tên hiển thị làm khóa nối nếu có khả năng trùng.

Để sắp xếp tháng, nên có cột số thứ tự tháng (1–12) hoặc khóa **năm–tháng**. Sắp xếp theo tên văn bản dễ đặt **“Tháng 10” trước “Tháng 2”** hoặc lẫn tháng của hai năm.

## 7. Thiết kế từ điển metadata cho trường và KPI

Một dự án BI nên lưu **hồ sơ trường** dùng chung, đủ để kiểm thử và tái sử dụng.

| Metadata | Ví dụ | Tác dụng |
|---|---|---|
| field_id | metric.eligible_order_value | Định danh ổn định, không phụ thuộc tên hiển thị |
| technical_reference | semantic.eligible_order_value_vnd | Tham chiếu logic/vật lý |
| display_name_vi | Giá trị đơn đủ điều kiện (VND) | Tên người dùng thấy |
| short_description_vi | Giá trị của đơn CONFIRMED/DELIVERED | Gợi ý nhanh |
| full_definition | Tổng net_amount_vnd trong tập đủ điều kiện | Tài liệu chuẩn |
| field_kind | MEASURE | Phân biệt measure với dimension |
| data_type | DECIMAL | Kiểu để tính |
| unit | VND | Đơn vị thực |
| display_format | Tiền VND, 0 chữ số lẻ | Cách hiện số |
| aggregation | SUM theo grain đơn | Tránh tự chọn AVG |
| field_group | 02. Bán hàng | Dễ tìm |
| date_role | confirmed_date_vn | Phân kỳ KPI |
| business_owner | Bộ phận kinh doanh (ví dụ) | Người duyệt ngữ nghĩa |
| technical_owner | Nhóm BI (ví dụ) | Người duy trì |
| status/version | APPROVED / v1 | Quản lý thay đổi |
| quality_rules | Kết quả khớp nguồn sau lọc | Kiểm thử |

**field_id** nên ổn định khi đổi nhãn tiếng Việt. Nếu nhãn “Giá trị đơn đủ điều kiện” đổi thành “Giá trị đơn hợp lệ” theo quyết định nghiệp vụ mà **định nghĩa không đổi**, không nhất thiết phải tạo một KPI kỹ thuật mới. Nếu định nghĩa thay đổi, cần kiểm soát phiên bản và thông báo ảnh hưởng.

### 7.1. Ví dụ đặc tả ở dạng YAML khái niệm

Đoạn sau là **mẫu metadata minh họa**, không khẳng định phù hợp với một phần mềm hoặc schema parser cụ thể:

~~~yaml
field_id: metric.eligible_order_value
technical_name: eligible_order_value_vnd
display:
  vi: "Giá trị đơn đủ điều kiện (VND)"
  en: "Eligible order value (VND)"
description_short:
  vi: "Tổng giá trị đơn CONFIRMED hoặc DELIVERED."
field_type: measure
unit: VND
format:
  kind: currency
  currency_code: VND
  decimals: 0
aggregation: sum_of_eligible_orders
grain: one_row_per_order
date_role: confirmed_date_vn
business_rule:
  source_column: net_amount_vnd
  included_statuses:
    - CONFIRMED
    - DELIVERED
  excluded_statuses:
    - PENDING
    - CANCELLED
    - RETURNED
display_folder: "02. Bán hàng"
business_owner: "Bộ phận kinh doanh"
status: approved
version: "1.0"
~~~

Metadata **không tự tạo công thức measure** nếu chưa được ánh xạ vào lớp tính toán. Mọi giá trị quan trọng phải có cơ chế xác minh công thức, mối quan hệ và bộ lọc trong hệ thống thật.

### 7.2. Đa ngôn ngữ và định dạng theo người xem

Có thể có **một định danh KPI** và nhiều nhãn vi/en. Cần bảo đảm bản dịch **không đổi nghĩa**; ví dụ tiếng Việt “Giá trị đơn đủ điều kiện” không nên dịch thành “Recognized Revenue” nếu KPI không theo chuẩn ghi nhận doanh thu.

Định dạng địa phương có thể khác:

- Việt Nam: **4.000.000 ₫**, **35,0%**, ngày **15/11/2026**.
- Một giao diện tiếng Anh: **VND 4,000,000**, **35.0%**, ngày hiển thị theo định dạng được chỉ định.

**Giá trị số, đơn vị tiền và thời điểm tuyệt đối không được đổi** chỉ vì chọn ngôn ngữ khác. Đặc biệt không dùng dấu phân cách số của giao diện làm quy tắc parse dữ liệu nguồn.

## 8. Ví dụ xuyên suốt: chuẩn hóa giao diện cho tám đơn hàng

Giả sử bảng **fact_orders** chứa đúng **một dòng/đơn**, tất cả cùng kỳ báo cáo **tháng 11/2026** tại Việt Nam. **net_amount_vnd** là giá trị đơn sau chiết khấu, trước VAT và không gồm phí giao hàng; **cogs_vnd** là giá vốn gắn với đơn trong bộ dữ liệu huấn luyện. Chúng ta dùng chỉ số quản trị, **không coi đây là dữ liệu đủ cho lợi nhuận hoặc doanh thu kế toán**.

Dữ liệu giả định:

| order_id | channel_code | status_code | net_amount_vnd | cogs_vnd |
|---|---|---|---:|---:|
| O01 | WEB | DELIVERED | 1.000.000 | 700.000 |
| O02 | WEB | CONFIRMED | 500.000 | 320.000 |
| O03 | STORE | DELIVERED | 1.200.000 | 700.000 |
| O04 | STORE | CANCELLED | 400.000 | 250.000 |
| O05 | MARKETPLACE | DELIVERED | 800.000 | 600.000 |
| O06 | MARKETPLACE | CONFIRMED | 300.000 | 180.000 |
| O07 | WEB | RETURNED | 600.000 | 400.000 |
| O08 | NULL | DELIVERED | 200.000 | 100.000 |
| **Tổng tất cả 8 dòng** | | | **5.000.000** | **3.250.000** |

**Quy tắc KPI của ví dụ:**

- Đơn **đủ điều kiện** nếu status_code thuộc **CONFIRMED** hoặc **DELIVERED**.
- **CANCELLED** và **RETURNED** không được cộng vào các measure đủ điều kiện.
- Với số liệu ví dụ, **cogs_vnd** chỉ được dùng trong phép tính lãi gộp mô phỏng khi đơn đủ điều kiện, không cộng giá vốn của đơn bị loại.
- Kênh NULL hiển thị nhóm **“Chưa xác định”** và vẫn được tính trong tổng.
- Giá trị tiền và giá vốn dùng VND, không pha trộn ngoại tệ.
- Mọi phép chia tỷ lệ dùng **tổng trong cùng ngữ cảnh lọc**, không lấy trung bình các tỷ lệ nhóm.

### 8.1. Định nghĩa những measure chuẩn

| field_id | Tên hiển thị | Công thức/ngữ nghĩa | Định dạng |
|---|---|---|---|
| m.eligible_orders | **Số đơn đủ điều kiện** | Đếm đơn CONFIRMED/DELIVERED | Số nguyên, đơn |
| m.eligible_value | **Giá trị đơn đủ điều kiện (VND)** | Tổng net_amount_vnd của đơn đủ điều kiện | Tiền VND |
| m.eligible_cogs | **Giá vốn đơn đủ điều kiện (VND)** | Tổng cogs_vnd của đúng tập đơn trên | Tiền VND |
| m.gross_profit_demo | **Lãi gộp mô phỏng (VND)** | eligible_value - eligible_cogs | Tiền VND |
| m.gross_margin_demo | **Biên lãi gộp mô phỏng (%)** | gross_profit_demo / eligible_value, khi mẫu số hợp lệ | Phần trăm, 1 chữ số lẻ |
| m.eligible_aov | **Giá trị đơn trung bình (VND/đơn)** | eligible_value / eligible_orders | VND/đơn, tùy mức làm tròn |

Đây là **bộ KPI giả định phục vụ học**. “Lãi gộp mô phỏng” trong ví dụ không bao gồm chi phí bán hàng, vận hành, phân bổ và các điều chỉnh kế toán khác.

### 8.2. Tính đối soát từng measure

Các đơn đủ điều kiện là **O01, O02, O03, O05, O06, O08** — tổng cộng **6 đơn**.

~~~text
Giá trị đơn đủ điều kiện
= 1.000.000 + 500.000 + 1.200.000 + 800.000 + 300.000 + 200.000
= 4.000.000 VND

Giá vốn đơn đủ điều kiện
= 700.000 + 320.000 + 700.000 + 600.000 + 180.000 + 100.000
= 2.600.000 VND

Lãi gộp mô phỏng
= 4.000.000 - 2.600.000
= 1.400.000 VND

Biên lãi gộp mô phỏng
= 1.400.000 / 4.000.000 × 100%
= 35,0%

Giá trị đơn trung bình đủ điều kiện
= 4.000.000 / 6
≈ 666.666,67 VND/đơn
~~~

Kiểm tra tổng số tiền mọi trạng thái:

~~~text
Tổng giá trị danh nghĩa mọi đơn = 5.000.000 VND
Giá trị đơn bị loại (O04 + O07)
= 400.000 + 600.000 = 1.000.000 VND

5.000.000 - 1.000.000 = 4.000.000 VND đủ điều kiện
~~~

Mô tả KPI phải giải thích vì sao **4.000.000 VND** khác **5.000.000 VND**; không chỉ hiển thị tên “Tổng giá trị”.

### 8.3. Phân rã theo kênh

| Kênh hiển thị | Đơn đủ điều kiện | Giá trị đủ điều kiện (VND) | Giá vốn (VND) | Lãi gộp mô phỏng (VND) | Biên mô phỏng |
|---|---:|---:|---:|---:|---:|
| Website | 2 | 1.500.000 | 1.020.000 | 480.000 | 32,0% |
| Cửa hàng | 1 | 1.200.000 | 700.000 | 500.000 | ≈ 41,7% |
| Sàn thương mại điện tử | 2 | 1.100.000 | 780.000 | 320.000 | ≈ 29,1% |
| Chưa xác định | 1 | 200.000 | 100.000 | 100.000 | 50,0% |
| **Tổng** | **6** | **4.000.000** | **2.600.000** | **1.400.000** | **35,0%** |

Kiểm tra:

~~~text
Giá trị: 1.500.000 + 1.200.000 + 1.100.000 + 200.000 = 4.000.000
Giá vốn: 1.020.000 + 700.000 + 780.000 + 100.000 = 2.600.000
Lãi gộp: 480.000 + 500.000 + 320.000 + 100.000 = 1.400.000
Số đơn: 2 + 1 + 2 + 1 = 6
~~~

**Không lấy trung bình của 32,0%, 41,7%, 29,1% và 50,0% để tính biên toàn công ty.** Biên chung phải bằng **tổng lãi gộp / tổng giá trị**, tức **35,0%**. Nếu bỏ nhóm **Chưa xác định**, tổng theo kênh chỉ còn **3.800.000 VND**, lệch **200.000 VND** so với KPI chung.

### 8.4. Thiết kế tên, mô tả, định dạng và folder từ cùng kết quả

Ví dụ bộ trường giao diện:

| Field/kết quả | Nhãn hiển thị | Mô tả ngắn | Định dạng | Nhóm |
|---|---|---|---|---|
| channel_code | Kênh bán | Kênh nguồn; NULL thành “Chưa xác định” | Text/danh mục | Bán hàng |
| eligible_orders | Số đơn đủ điều kiện | Đếm đơn CONFIRMED/DELIVERED | 0 chữ số lẻ | Tổng quan |
| eligible_value | Giá trị đơn đủ điều kiện (VND) | Tổng giá trị sau chiết khấu của đơn đủ điều kiện | 4.000.000 ₫ | Tổng quan |
| eligible_cogs | Giá vốn đơn đủ điều kiện (VND) | Giá vốn trên cùng tập đơn đủ điều kiện | 2.600.000 ₫ | Lãi gộp |
| gross_profit_demo | Lãi gộp mô phỏng (VND) | Giá trị đơn trừ giá vốn theo bộ dữ liệu ví dụ | 1.400.000 ₫ | Lãi gộp |
| gross_margin_demo | Biên lãi gộp mô phỏng (%) | Tổng lãi gộp chia tổng giá trị đơn, cùng bộ lọc | 35,0% | Lãi gộp |
| eligible_aov | Giá trị đơn trung bình (VND/đơn) | Tổng giá trị đủ điều kiện chia số đơn đủ điều kiện | 666.667 ₫/đơn | Bán hàng |

**Giá trị đơn trung bình** được hiển thị làm tròn đến đồng trong ví dụ; khi đối soát vẫn tính từ tử/mẫu đầy đủ, không lấy số đã làm tròn để tính tiếp.

### 8.5. Trường kỹ thuật cần giữ nhưng có thể ẩn

- **order_id** có thể cần cho drill-through hoặc đối soát chi tiết, nên chưa chắc cần ẩn.
- **order_surrogate_key** chỉ phục vụ JOIN và thường có thể ẩn khỏi bộ chọn trường phổ thông.
- **status_code** có thể ẩn nếu người xem chỉ cần nhóm trạng thái được phê duyệt; nhưng nhóm kiểm tra vẫn phải có nơi xem trạng thái gốc.
- **source_updated_at_utc** có thể ẩn khỏi danh sách phân tích thông thường nhưng dùng để hiển thị **“Dữ liệu cập nhật đến...”** trên dashboard.
- **net_amount_vnd** là trường gốc; có thể ẩn khỏi người dùng tự tạo báo cáo nếu họ cần dùng measure chuẩn **eligible_value**, tránh việc SUM mọi trạng thái thành 5.000.000 VND rồi gọi là KPI đã duyệt.

Ẩn trường không có nghĩa xóa dữ liệu. Nhóm kỹ thuật vẫn cần tiếp cận để đối soát và xử lý sự cố theo phân quyền.

## 9. Tách định nghĩa measure khỏi định dạng giao diện

Một measure dùng cho nhiều biểu đồ phải có **logic nhất quán**, còn định dạng có thể phụ thuộc mục đích trình bày.

Ví dụ SQL minh họa trên bảng grain **một dòng/đơn**:

~~~sql
WITH eligible AS (
    SELECT
        order_id,
        COALESCE(channel_code, 'UNKNOWN') AS channel_group,
        net_amount_vnd,
        cogs_vnd
    FROM fact_orders
    WHERE status_code IN ('CONFIRMED', 'DELIVERED')
)
SELECT
    channel_group,
    COUNT(*) AS eligible_order_count,
    SUM(net_amount_vnd) AS eligible_value_vnd,
    SUM(cogs_vnd) AS eligible_cogs_vnd,
    SUM(net_amount_vnd) - SUM(cogs_vnd) AS gross_profit_demo_vnd,
    (SUM(net_amount_vnd) - SUM(cogs_vnd)) * 1.0
       / NULLIF(SUM(net_amount_vnd), 0) AS gross_margin_demo_ratio
FROM eligible
GROUP BY channel_group;
~~~

Cột **gross_margin_demo_ratio** là số tỷ lệ, ví dụ **0.32** cho WEB; lớp ngữ nghĩa mới định dạng nó thành **32,0%**. Phép nhân **1.0** biểu thị chủ ý tính thập phân; kiểu ép cụ thể có thể tùy hệ SQL.

Khi cần tổng toàn doanh nghiệp, **tính lại tỷ lệ từ tổng tử số và mẫu số**, không dùng AVG trên cột tỷ lệ theo kênh. Có thể xây measure từ các measure nền:

~~~text
Eligible Value = SUM tiền đơn đủ điều kiện
Eligible COGS = SUM giá vốn của đúng tập đơn
Gross Profit Demo = Eligible Value - Eligible COGS
Gross Margin Demo = Gross Profit Demo / Eligible Value
Eligible AOV = Eligible Value / Eligible Order Count
~~~

Phần tử và mẫu số phải sử dụng **cùng bộ lọc**, ngày nghiệp vụ và phạm vi. Nếu số đơn xuất hiện nhiều lần do nối dòng hàng, phải sửa mô hình grain hoặc dùng phép đếm đơn duy nhất phù hợp.

### 9.1. Cần đo gì khi người dùng đổi bộ lọc?

Giả sử người dùng lọc **Kênh bán = Website**:

- Giá trị đơn đủ điều kiện: **1.500.000 VND**.
- Giá vốn: **1.020.000 VND**.
- Lãi gộp mô phỏng: **480.000 VND**.
- Biên: **480.000 / 1.500.000 = 32,0%**.
- Số đơn: **2**.

Measure phải tự tính trong ngữ cảnh lọc, không hiển thị biên toàn công ty **35,0%** nếu nhãn đang ghi “Biên Website”.

Khi bỏ bộ lọc, tổng trở lại **4.000.000 VND** và **35,0%**. Đây là một kiểm tra tốt cho semantic layer.

### 9.2. Tránh phép cộng sai do loại measure

Các thước đo có thể phân loại theo cách tổng hợp:

- **Additive:** Cộng được theo các dimension áp dụng (ví dụ giá trị đơn đủ điều kiện, khi grain và đơn vị đúng).
- **Semi-additive:** Có thể cộng theo một số chiều nhưng không cộng theo thời gian (ví dụ số dư cuối kỳ).
- **Non-additive:** Không cộng trực tiếp được (ví dụ tỷ lệ, biên lãi gộp, đơn giá trung bình).

Thông tin này nên có trong metadata và cách cấu hình measure. Người dùng không nên phải suy từ kiểu số để biết có thể kéo **SUM** hay không.

## 10. Áp dụng nhất quán trên Excel, Power BI, Tableau và Looker

Cách đặt tên, nhóm và mô tả cụ thể tùy công cụ, phiên bản và mô hình triển khai; mục tiêu là cung cấp **cùng một định nghĩa được duyệt**.

### 10.1. Excel và Power Query

Với báo cáo Excel:

- Dùng **bảng dữ liệu chuẩn** có tên cột rõ ràng, quy tắc định dạng số/ngày nhất quán.
- Nếu dùng Power Query, đặt tên bước và cột đầu ra có chủ đích; không để tiêu đề tùy ý trong file nguồn làm thay đổi logic làm mới.
- Với PivotTable hoặc mô hình dữ liệu, dùng **measure** tính đúng điều kiện thay vì kéo SUM cột gốc rồi đặt tên “Doanh thu”.
- Áp kiểu ngày, tỷ lệ và tiền từ mô hình hoặc bảng dữ liệu; định dạng ô chỉ dùng để hiển thị.
- Có **sheet hoặc trang giải thích KPI** gồm tên chuẩn, công thức, kỳ, đơn vị, nguồn và thời điểm cập nhật.
- Quản lý phiên bản tệp và công thức, tránh một file Excel cũ duy trì định nghĩa khác dashboard BI.

### 10.2. Power BI

Có thể dùng:

- **Tên trường/measure** dễ hiểu bằng tiếng Việt.
- **Description** cho trường và measure.
- **Display folders** để nhóm trường.
- **Format string** hoặc cấu hình định dạng tương ứng cho tiền, số và phần trăm.
- **Hide in report view** với khóa/kết quả trung gian không phục vụ tự phân tích.
- **Sort by column** để sắp tháng, mức ưu tiên và nhãn.
- Một mô hình ngữ nghĩa được quản lý để nhiều báo cáo dùng chung KPI.

Ví dụ logic DAX minh họa:

~~~dax
Eligible Order Value VND =
    CALCULATE(
        SUM(FactOrders[net_amount_vnd]),
        FactOrders[status_code] IN {"CONFIRMED", "DELIVERED"}
    )

Eligible Order Count =
    CALCULATE(
        DISTINCTCOUNT(FactOrders[order_id]),
        FactOrders[status_code] IN {"CONFIRMED", "DELIVERED"}
    )

Eligible COGS VND =
    CALCULATE(
        SUM(FactOrders[cogs_vnd]),
        FactOrders[status_code] IN {"CONFIRMED", "DELIVERED"}
    )

Gross Profit Demo VND =
    [Eligible Order Value VND] - [Eligible COGS VND]

Gross Margin Demo =
    DIVIDE(
        [Gross Profit Demo VND],
        [Eligible Order Value VND]
    )
~~~

Cần kiểm tra các measure trong **ngữ cảnh lọc thực tế**. Đoạn DAX giả định quan hệ đúng, không có bản ghi fact bị nhân và trạng thái đủ điều kiện chưa được định nghĩa khác trong nguồn. Với KPI ngày, phải kiểm tra quan hệ tới **đúng vai trò ngày**; định dạng và folder không thể sửa lỗi quan hệ.

### 10.3. Tableau

Có thể thiết kế:

- **Calculated fields** có tên nghiệp vụ, mô tả phù hợp.
- **Folders hoặc các cách tổ chức field** mà phiên bản/kiểu nguồn hỗ trợ.
- **Aliases** cho mã kênh/trạng thái khi cần hiển thị nhãn.
- **Default number format** cho tiền và phần trăm.
- **Hierarchies** cho khu vực–cửa hàng, năm–tháng.
- Nguồn dữ liệu được quản lý/công bố để hạn chế mỗi workbook tự định nghĩa KPI khác nhau.

Khi dùng một nguồn chung, cần kiểm tra các phép tổng hợp và ngữ cảnh tính toán. Một calculated field đúng ở cấp từng dòng chưa chắc được tổng hợp đúng trong mọi biểu đồ, nhất là tỷ lệ hoặc phép tính có level of detail.

### 10.4. Looker

Có thể triển khai lớp ngữ nghĩa thông qua các **dimension, measure, view/model**, nhãn và mô tả có quản lý, cùng cách nhóm và định dạng phù hợp khả năng hệ thống.

Cần đặc biệt kiểm tra:

- **Tên/nhãn** khi người dùng khám phá dữ liệu.
- **Mô tả** đi cùng dimension và measure.
- **Cách định nghĩa measure** theo grain và join; tránh phép tổng hợp sai khi quan hệ một–nhiều.
- **Nhóm lĩnh vực** và trường được ưu tiên/ẩn.
- **Quy tắc truy cập** tách khỏi việc ẩn trường trong giao diện.
- **Thay đổi định nghĩa** được review và kiểm thử trước khi công bố.

Không nên khẳng định mọi tính năng dùng đúng cùng một thuộc tính kỹ thuật trên mọi công cụ. Điểm kiểm tra quan trọng là: **cùng một KPI, một bộ lọc và một bộ dữ liệu cho kết quả giống nhau**, không chỉ có nhãn trùng nhau.

## 11. Thiết kế trải nghiệm tự phục vụ mà vẫn kiểm soát được số liệu

Một danh sách trường tốt giúp người dùng không cần nhớ SQL mới biết phải kéo gì vào biểu đồ. Nhưng tự phục vụ không có nghĩa cho phép mọi tổ hợp trường đều tạo KPI hợp lệ.

### 11.1. “Đường đi an toàn” cho người sử dụng

Ví dụ người dùng muốn xem **biên lãi gộp theo kênh**:

1. Mở nhóm **Lãi gộp**.
2. Chọn measure **Biên lãi gộp mô phỏng (%)**.
3. Từ nhóm **Bán hàng**, chọn dimension **Kênh bán**.
4. Chọn kỳ báo cáo theo **Ngày xác nhận** nếu KPI đã quy định.
5. Xem tooltip định nghĩa và đối soát tổng **35,0%** của toàn bộ ví dụ.

Nếu người dùng thay bằng **AVG(cogs_vnd / net_amount_vnd)** trên từng đơn, kết quả có thể không đúng với measure chính thức. Hãy ưu tiên cho họ dùng **measure đã kiểm soát** và hạn chế những trường gốc dễ gây ngộ nhận.

### 11.2. Phân biệt “ẩn”, “hết hiệu lực” và “không được phép”

Ba trạng thái khác nhau:

- **Hidden:** Trường vẫn tồn tại và phục vụ kỹ thuật, không hiển thị mặc định trong bộ chọn.
- **Deprecated:** Trường/KPI sẽ không còn được hỗ trợ hoặc đã có trường thay thế; nên có hướng dẫn chuyển đổi.
- **Restricted:** Trường/dữ liệu bị giới hạn theo chính sách bảo mật; cần quyền thực tế ở lớp dữ liệu hoặc nền tảng.

Không chỉ ẩn một measure lỗi thời mà bỏ qua các dashboard vẫn tham chiếu nó. Cần kiểm tra **lineage/phụ thuộc** trước khi xóa hoặc đổi định nghĩa.

### 11.3. Quyền sử dụng và hiểu nhầm về metadata

Mô tả có thể chứa thông tin về nguồn và công thức, nhưng **không nên ghi dữ liệu nhạy cảm hoặc bí mật** vào description mà người không có quyền vẫn có thể nhìn thấy. Nhãn và group không thay thế **row-level security**, quyền cột hoặc quy tắc phân phối báo cáo.

### 11.4. Khả năng truy cập và tính dễ đọc

- Tránh tên chỉ có viết tắt hoặc mã viết hoa.
- Gắn **đơn vị trực tiếp** vào KPI/trục khi người dùng cần.
- Với tỷ lệ và tiền, không dựa hoàn toàn vào màu đỏ/xanh để diễn giải.
- Phân biệt số **0**, **chưa có dữ liệu** và **không áp dụng**.
- Không đặt hai measure có tên chỉ khác một dấu hoặc một từ khó nhận biết.

## 12. Quản trị vòng đời metadata và thay đổi tên trường

Một công việc đổi nhãn tưởng nhỏ có thể ảnh hưởng nhiều báo cáo, tài liệu và hướng dẫn người dùng.

### 12.1. Phân loại thay đổi

| Thay đổi | Tác động thường gặp | Cách xử lý |
|---|---|---|
| Sửa lỗi chính tả trong mô tả | Chủ yếu trải nghiệm đọc | Review, công bố cập nhật |
| Đổi tên hiển thị nhưng **không đổi ý nghĩa** | Người dùng tìm lại trường; một số liên kết/ứng dụng có thể phụ thuộc tên | Thông báo, kiểm tra phụ thuộc và alias nếu có |
| Chuyển field sang folder khác | Thay vị trí người dùng tìm kiếm | Cập nhật hướng dẫn, kiểm thử khả năng khám phá |
| Đổi định dạng VND sang triệu VND | Rủi ro hiểu sai đơn vị hoặc xuất số | Ghi đơn vị mới, đối chiếu giá trị thực |
| Đổi phần trăm từ 0–1 sang 0–100 | **Thay đổi ngữ nghĩa/scale** | Quản lý phiên bản, kiểm thử kỹ thuật và nghiệp vụ |
| Đổi điều kiện đơn đủ điều kiện | **Thay đổi KPI chính thức** | Chủ sở hữu phê duyệt, đánh giá lịch sử và các báo cáo |
| Xóa measure/field | Có thể phá vỡ dashboard | Thời gian chuyển tiếp, truy vết consumer |
| Chỉ ẩn field | Có thể làm khó người dùng tự phục vụ | Xác nhận không ảnh hưởng tác vụ quan trọng |

**Không đồng nhất thay đổi nhãn với thay đổi công thức.** Một công thức đổi nhưng tên không đổi thường nguy hiểm hơn, vì người dùng không nhận thấy KPI đã thay nghĩa.

### 12.2. Quy trình đề xuất và phê duyệt

1. Ghi **field_id**, tên cũ/mới, mô tả cũ/mới, định dạng và nhóm mới.
2. Xác định **loại thay đổi**: trình bày hay ngữ nghĩa.
3. Tìm **dashboard, bảng tính, measure, API, tài liệu** đang dùng.
4. Nếu đổi ngữ nghĩa KPI, lấy **phê duyệt owner nghiệp vụ** và quy định hiệu lực.
5. Triển khai ở môi trường thử; xác minh **kiểu, tên, mô tả, folder, cách sắp xếp, công thức, quyền**.
6. Đối soát bộ KPI tiêu chuẩn và thử các bộ lọc.
7. Công bố **changelog** và hướng dẫn người dùng; lưu phiên bản có thể truy vết.
8. Theo dõi phản hồi và ngừng nhãn/field cũ có kiểm soát.

### 12.3. Chỉ số theo dõi chất lượng semantic layer

Ngoài chất lượng dữ liệu, có thể đo **chất lượng metadata**:

| Chỉ số kiểm tra | Ý nghĩa |
|---|---|
| Tỷ lệ field có mô tả | Tính đầy đủ của từ điển |
| Tỷ lệ measure có đơn vị/format | Tránh hiển thị số không rõ nghĩa |
| Số KPI trùng tên nhưng khác công thức | Rủi ro xung đột định nghĩa |
| Số field chưa có owner | Rủi ro không ai duyệt thay đổi |
| Số KPI deprecated vẫn có consumer | Rủi ro khi loại bỏ |
| Tỷ lệ phép đối soát KPI PASS | Tính nhất quán của lớp tính |
| Số phản ánh “không tìm thấy trường” | Khả năng khám phá và tổ chức nhóm |
| Số lỗi do thay đổi tên/kiểu | Mức ổn định khi triển khai |

Cần đặt ngưỡng chất lượng theo độ quan trọng và thực tế tổ chức; đừng chạy theo tỷ lệ “100% có mô tả” bằng cách điền cùng một câu chung chung cho mọi trường.

## 13. Checklist nghiệm thu tên, mô tả, định dạng và nhóm trường

Trước khi phát hành semantic model, dùng checklist:

### 13.1. Tên và ngữ nghĩa

- [ ] Tên hiển thị dễ hiểu với người dùng mục tiêu, không chỉ là tên cột kỹ thuật.
- [ ] Không có hai KPI khác công thức nhưng trùng tên không phân biệt.
- [ ] Trường ngày có **vai trò ngày** rõ.
- [ ] Trường tiền có đơn vị và phạm vi rõ.
- [ ] Tên không gọi “doanh thu” nếu nguồn chỉ biểu thị giá trị đơn.
- [ ] Dịch thuật giữa các ngôn ngữ giữ đúng cùng ngữ nghĩa.

### 13.2. Mô tả

- [ ] Mỗi KPI trọng yếu có công thức, điều kiện lọc, grain và chủ sở hữu.
- [ ] Trường dimension có giải thích mã/nhãn, NULL và thời điểm hiệu lực nếu liên quan.
- [ ] Có giới hạn sử dụng và điểm cần phân biệt với KPI tương tự.
- [ ] Mô tả ngắn phù hợp tooltip; mô tả đầy đủ đủ để kiểm thử.

### 13.3. Định dạng và tổng hợp

- [ ] Tiền, tỷ lệ, ngày và số lượng có **kiểu dữ liệu đúng**.
- [ ] Định dạng hiển thị không làm thay đổi giá trị tính toán.
- [ ] VND không bị cộng lẫn với USD; tiền quy đổi có chính sách tỷ giá.
- [ ] Tỷ lệ tính theo **tổng tử số/tổng mẫu số**, không AVG bừa.
- [ ] NULL và 0 được phân biệt theo quy tắc.
- [ ] Trục và bộ lọc có đơn vị, múi giờ và kỳ phù hợp.

### 13.4. Nhóm trường và người dùng

- [ ] Folder/nhóm theo chủ đề nghiệp vụ, dễ tìm.
- [ ] Measure dùng thường xuyên xuất hiện ở vị trí hợp lý.
- [ ] Khóa kỹ thuật hoặc trường trung gian được ẩn nếu không phục vụ người dùng phổ thông.
- [ ] Những trường ẩn không bị hiểu nhầm là đã được bảo mật.
- [ ] Thứ tự thời gian và phân cấp sắp đúng.
- [ ] Người dùng thử nghiệm có thể tạo báo cáo theo câu hỏi thực tế mà không cần đoán tên.

### 13.5. Đối soát

- [ ] Tổng đủ điều kiện của bộ ví dụ: **4.000.000 VND**.
- [ ] Số đơn đủ điều kiện: **6**.
- [ ] Lãi gộp mô phỏng: **1.400.000 VND**.
- [ ] Biên lãi gộp mô phỏng: **35,0%**.
- [ ] Tổng kênh có nhóm Chưa xác định khớp số toàn bộ.
- [ ] Khi lọc Website, biên là **32,0%**, không phải 35,0%.
- [ ] Chênh lệch do thay đổi điều kiện/phiên bản có thể giải thích.

## 14. Những lỗi thường gặp

### Đặt tên đẹp nhưng công thức vẫn sai

Gọi SUM(net_amount_vnd) là “Giá trị đơn đủ điều kiện” mà không lọc trạng thái sẽ trả **5.000.000 VND** thay vì **4.000.000 VND**. Phải sửa **measure**, không chỉ nhãn.

### Gọi nhiều KPI khác nhau cùng là “Doanh thu”

Giá trị đặt hàng, giá trị đã giao, doanh thu được ghi nhận và số tiền thu về khác nhau về điều kiện, ngày và chính sách. Tên phải phản ánh đúng đối tượng đo.

### Gộp mô tả thành một câu chung chung

Mô tả “Dùng để theo dõi hiệu quả” không nói được số tiền bao gồm gì hay tỷ lệ chia cho mẫu số nào. Người dùng cần **quy tắc đủ để đối soát**.

### Định dạng che giấu đơn vị

Hiển thị **4,0** mà không ghi “triệu đồng” dễ bị hiểu là 4 VND hoặc 4 đơn. Định dạng là một phần của khả năng diễn giải, không chỉ thẩm mỹ.

### Dùng tiền/tỷ lệ làm mặc định SUM

Một trường là NUMBER không có nghĩa tổng hợp SUM là đúng. Tỷ lệ biên phải tính từ tử/mẫu, số dư cuối kỳ không cộng theo ngày.

### Bỏ nhóm “Chưa xác định”

Nếu xóa kênh NULL để biểu đồ trông gọn hơn, tổng kênh bị thiếu **200.000 VND**. Cần thể hiện rõ dữ liệu chưa xác định và trách nhiệm cải thiện nguồn.

### Đặt tên nhóm theo bảng nguồn

Nhóm “Fact01”, “Dim02” có thể thuận tiện cho kỹ sư nhưng khó cho nhân viên kinh doanh tự chọn trường. Nên ưu tiên chủ đề và tác vụ người dùng.

### Ẩn trường thay cho kiểm soát quyền

“Hide” trên bộ chọn trường không phải cơ chế bảo mật. Cần áp quyền thực sự đối với cột và dòng dữ liệu nhạy cảm.

### Đổi KPI âm thầm dưới cùng tên

Khi tiêu chí đủ điều kiện đổi, báo cáo tháng trước có thể đổi kết quả mà không có phiên bản hoặc chú thích. Cần công bố ngày hiệu lực và cách tái hiện số đã báo cáo.

## 15. Bài tập thực hành

Dùng **bộ tám đơn ở mục 8** và các quy tắc KPI đã nêu. Không tự bổ sung giao dịch hoặc thay đổi định nghĩa.

### Bài 1 — Chuẩn hóa tên hiển thị

Hãy đề xuất tên tiếng Việt phù hợp cho các trường kỹ thuật:

1. **order_id**
2. **channel_code**
3. **eligible_order_count**
4. **eligible_order_value_vnd**
5. **gross_margin_demo_ratio**

Giải thích vì sao không nên đặt **eligible_order_value_vnd** là **“Doanh thu thuần”** khi bộ dữ liệu chỉ là giá trị đơn đủ điều kiện.

### Bài 2 — Viết mô tả

Viết **một mô tả ngắn** và **một mô tả đầy đủ** cho KPI **Biên lãi gộp mô phỏng (%)**. Mô tả đầy đủ phải có công thức, mẫu số, điều kiện lọc, đơn vị và lưu ý khi mẫu số bằng 0.

### Bài 3 — Đối soát và định dạng

1. Tính **Số đơn đủ điều kiện** và **Giá trị đơn đủ điều kiện**.
2. Tính **Giá vốn**, **Lãi gộp** và **Biên lãi gộp mô phỏng**.
3. Người tạo dashboard nhập tỷ lệ **0.35** và phần mềm hiển thị **0,35%**. Cần sửa điều gì?
4. Có thể tính biên chung bằng trung bình của bốn tỷ lệ kênh không?

### Bài 4 — Nhóm trường và khả năng tìm kiếm

Người dùng muốn kéo **Kênh bán**, **Giá trị đơn đủ điều kiện**, **Biên lãi gộp** lên một báo cáo. Hãy bố trí chúng vào các nhóm dễ tìm, chỉ ra hai trường kỹ thuật có thể ẩn và giải thích vì sao việc ẩn không làm thay quyền truy cập dữ liệu.

### Bài 5 — Đánh giá thay đổi

Nhóm kinh doanh đề xuất đổi tên **“Giá trị đơn đủ điều kiện”** thành **“Doanh thu”** và đồng thời đổi điều kiện từ **CONFIRMED/DELIVERED** sang chỉ **DELIVERED**. Hãy chỉ ra:

1. Đây có phải chỉ là đổi nhãn không?
2. Ai cần duyệt?
3. Cần kiểm tra những đối tượng/báo cáo nào?
4. Làm sao giải thích chênh lệch số cũ và số mới?

### Bài 6 — Tìm sai lệch theo kênh

Một dashboard chỉ hiển thị WEB, STORE và MARKETPLACE, tổng giá trị là **3.800.000 VND**; KPI toàn doanh nghiệp là **4.000.000 VND**.

1. Chênh lệch là bao nhiêu?
2. Nguyên nhân nằm ở nhóm nào?
3. Bạn đề xuất tên nhãn và mô tả dimension kênh ra sao để người dùng không hiểu sai?

### Gợi ý tự đối chiếu

**Bài 1:** Có thể dùng **Mã đơn hàng**, **Kênh bán**, **Số đơn đủ điều kiện**, **Giá trị đơn đủ điều kiện (VND)**, **Biên lãi gộp mô phỏng (%)**. Không gọi là “Doanh thu thuần” vì dữ liệu và chính sách trong ví dụ **chưa xác định ghi nhận doanh thu theo kế toán**.

**Bài 2:** Mô tả ngắn: *“Lãi gộp mô phỏng chia cho giá trị đơn đủ điều kiện, theo cùng bộ lọc.”* Mô tả dài: **(SUM giá trị của đơn CONFIRMED/DELIVERED − SUM giá vốn của chính những đơn đó) / SUM giá trị đơn đủ điều kiện**; đơn vị hiển thị **%**, tính trên tổng chứ không lấy bình quân tỷ lệ, và trả BLANK/NULL khi mẫu số bằng 0 theo quy tắc.

**Bài 3:** **6 đơn**, **4.000.000 VND** giá trị, **2.600.000 VND** giá vốn, **1.400.000 VND** lãi gộp mô phỏng, **35,0%** biên. Nếu giá trị lưu là **0.35**, cần áp **định dạng phần trăm** đúng để hiển thị **35,0%**, không biến thành **0,35%**. Không lấy trung bình bốn tỷ lệ kênh vì mẫu số khác nhau.

**Bài 4:** Chẳng hạn **Kênh bán** trong nhóm *Bán hàng*, **Giá trị đơn đủ điều kiện** trong *Tổng quan/Bán hàng*, **Biên lãi gộp** trong *Lãi gộp*. Có thể ẩn **order_surrogate_key**, **confirmed_date_key**, nhưng quyền xem dữ liệu phải kiểm soát bằng cơ chế truy cập thực tế, không dựa vào trạng thái ẩn.

**Bài 5:** Đây là **đổi nghĩa KPI**, không chỉ nhãn: bỏ CONFIRMED sẽ thay tử số, mẫu số các KPI liên quan, và có thể khiến tên “Doanh thu” vẫn không chính xác. Cần **owner nghiệp vụ** phê duyệt, nhóm BI/nguồn đánh giá lineage, kiểm thử dashboard, Excel và báo cáo phụ thuộc; công bố phiên bản, ngày hiệu lực, quy tắc tính lịch sử và chênh lệch đối soát.

**Bài 6:** Chênh **200.000 VND**, từ đơn **O08** có kênh NULL. Cần hiển thị nhóm **“Chưa xác định”**, mô tả rằng nhóm này gồm đơn thiếu hoặc chưa ánh xạ mã kênh và **vẫn được cộng vào tổng KPI**, kèm cảnh báo chất lượng nguồn khi cần.

## Ghi nhớ để áp dụng

**Tên hiển thị, mô tả, định dạng và nhóm trường** là bề mặt người dùng tiếp xúc với mô hình dữ liệu, nhưng phải phản ánh chính xác **định nghĩa nghiệp vụ, kiểu, đơn vị, grain, bộ lọc, vai trò ngày và cách tổng hợp** phía sau. Lớp ngữ nghĩa có ích khi người dùng có thể chọn đúng trường mà không phải đoán, đồng thời các báo cáo khác nhau vẫn đối soát được cùng KPI.

Trước khi phát hành một semantic model, hãy hỏi: **“Trường này tên gì và đo gì? Mô tả có đủ để sử dụng đúng không? Số đang hiển thị ở đơn vị, thang đo và kỳ nào? Người dùng sẽ tìm thấy nó ở đâu? Nếu định nghĩa đổi, ai phê duyệt và những báo cáo nào bị ảnh hưởng?”** Một hệ thống BI đáng tin cần câu trả lời rõ ràng cho cả năm câu hỏi.
