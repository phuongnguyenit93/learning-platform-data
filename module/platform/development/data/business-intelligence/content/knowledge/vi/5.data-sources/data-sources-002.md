# Đánh giá dữ liệu từ cơ sở dữ liệu, tệp, API và dịch vụ đám mây

Một hệ thống **Business Intelligence (BI)** phục vụ quyết định kinh doanh chỉ đáng tin khi dữ liệu đầu vào **đúng nghĩa nghiệp vụ, đủ phạm vi, cập nhật kịp thời và có thể đối soát**. Chọn nguồn dữ liệu không đơn thuần là chọn kết nối nào đưa được dữ liệu vào Excel, Power BI, Tableau hoặc Looker. Cùng một chỉ số có thể xuất hiện trong cơ sở dữ liệu giao dịch, tệp xuất thủ công, API của ứng dụng và kho dữ liệu đám mây; các bản sao này có thể khác nhau về thời điểm, mức chi tiết và quy tắc tính.

Bài học hướng dẫn cách **đánh giá tính phù hợp của bốn nhóm nguồn**, kiểm tra dữ liệu mẫu, quyết định phương thức thu thập và lập một hồ sơ đánh giá đủ cụ thể để thiết kế báo cáo BI.

## 1. Xác định nhu cầu báo cáo trước khi đánh giá nguồn

Giả sử một nhà bán lẻ muốn có báo cáo **doanh thu bán và hoàn hàng theo cửa hàng, sản phẩm và ngày**, sẵn sàng trước **08:00 ngày D+1** theo múi giờ **Asia/Ho_Chi_Minh**. Người quản lý cũng muốn xem tồn kho và thông tin nhóm khách hàng. Dữ liệu có thể nằm ở:

- **Cơ sở dữ liệu POS:** đơn hàng, dòng hàng, thanh toán, giao dịch hoàn.
- **Tệp CSV hoặc Excel:** bảng tồn kho do bộ phận kho xuất theo ngày.
- **API của CRM:** danh mục khách hàng, phân khúc, trạng thái khách hàng.
- **Dịch vụ đám mây:** một kho dữ liệu tập trung hoặc vùng lưu trữ chứa bản sao đã nạp từ các nguồn trên.

Trước khi chấm điểm nguồn, hãy xác định:

1. **Câu hỏi/KPI:** doanh thu bán, giá trị hoàn, doanh thu thuần, số đơn, tồn kho cuối kỳ hay phân khúc khách hàng?
2. **Grain:** cần từng dòng sản phẩm của đơn, từng giao dịch hoàn, ảnh chụp tồn kho theo sản phẩm–kho–thời điểm, hay từng khách hàng?
3. **Quy tắc nghiệp vụ:** trạng thái đơn nào hợp lệ; ghi nhận hoàn theo ngày nào; tiền gồm thuế chưa; sản phẩm đổi nhóm có điều chỉnh lịch sử không?
4. **Thời gian:** kỳ dữ liệu, múi giờ, độ trễ cho phép và hạn công bố báo cáo.
5. **Phạm vi và quyền:** cửa hàng nào, bao lâu lịch sử, nhóm người dùng nào được xem thông tin nào?

**Không có “nguồn tốt nhất” cho mọi KPI.** POS có thể là nguồn có thẩm quyền cho giao dịch thanh toán, CRM cho phân khúc khách hàng, còn kho dữ liệu chỉ nên được coi là nguồn báo cáo chính thức khi đã chứng minh được dòng chảy dữ liệu và quy tắc chuẩn hóa.

## 2. Bốn nhóm nguồn dữ liệu

| Nhóm nguồn | Hình thức và ví dụ | Ưu điểm thường gặp | Rủi ro/cần xác minh | Tình huống BI phù hợp |
|---|---|---|---|---|
| **Cơ sở dữ liệu** | SQL Server, PostgreSQL, MySQL, hệ quản trị dữ liệu của ERP/POS | Truy vấn có cấu trúc; khóa, kiểu dữ liệu và quan hệ rõ; có thể truy xuất chi tiết | Quyền truy cập; tải lên hệ thống vận hành; thay đổi schema; logic nghiệp vụ nằm ở nhiều bảng | Giao dịch bán, thanh toán, tồn kho, lịch sử chi tiết |
| **Tệp** | CSV, XLSX, JSON, Parquet lưu trên thư mục chia sẻ hoặc đối tác gửi | Dễ trao đổi; triển khai nhanh; hỗ trợ xuất snapshot định kỳ | Nhập tay, đổi cột, trùng hoặc thiếu tệp, định dạng vùng, thời điểm chốt dữ liệu mơ hồ | Bảng kế hoạch, ngân sách, danh mục, snapshot từ đối tác |
| **API** | REST/GraphQL của CRM, thương mại điện tử, dịch vụ nghiệp vụ | Truy cập có hợp đồng dịch vụ; lấy dữ liệu từ SaaS; có thể hỗ trợ truy vấn tăng dần | Xác thực, phân trang, quota, giới hạn tốc độ, phiên bản API, dữ liệu đến muộn | Khách hàng, chiến dịch, lead, trạng thái đơn từ ứng dụng bên ngoài |
| **Dịch vụ đám mây** | Object storage, data lake, cloud warehouse, nền tảng tích hợp dữ liệu | Có thể mở rộng lưu trữ/tính toán; quản lý tập trung; hỗ trợ điều phối và chia sẻ | Chi phí truy vấn/lưu trữ/truyền dữ liệu; cấu hình quyền; nguồn gốc bản sao; vùng lưu trữ | Kho phân tích, data mart, vùng nhận và mô hình phục vụ nhiều dashboard |

**Các nhóm này không loại trừ nhau.** Một API có thể đọc dữ liệu từ cơ sở dữ liệu trên đám mây; một tệp CSV có thể nằm trong object storage; một cloud warehouse vẫn là cơ sở dữ liệu. Phân loại ở đây nhằm trả lời **cách truy cập** và **cách vận hành dữ liệu**, chứ không khẳng định bản chất nghiệp vụ của bản ghi.

## 3. Bộ tiêu chí đánh giá chung cho mọi nguồn

Nên ghi bằng chứng, mức đáp ứng và rủi ro cho từng tiêu chí. Tránh kết luận “nguồn chuẩn” chỉ vì tên hệ thống hoặc vì người dùng đã quen với nó.

| Tiêu chí | Câu hỏi kiểm chứng | Bằng chứng nên thu thập |
|---|---|---|
| **Đúng nghĩa nghiệp vụ** | Trường và bản ghi đại diện cho sự kiện nào? Có đúng định nghĩa KPI không? | Từ điển dữ liệu, mô tả chủ nguồn, đối chiếu giao dịch mẫu |
| **Phạm vi/độ đầy đủ** | Có đủ kỳ, cửa hàng, giao dịch, trạng thái và lịch sử không? | Số dòng theo kỳ, danh sách đơn vị thiếu, tổng đối soát |
| **Mức chi tiết (grain)** | Một dòng là một đơn, dòng sản phẩm, khoản thanh toán hay snapshot? | Khóa duy nhất, mô tả quan hệ và mẫu có nhiều dòng |
| **Tính chính xác/hợp lệ** | Tiền, số lượng, thời gian, mã có đúng miền và công thức không? | Kiểm tra giá trị âm, NULL, khóa trùng, phép tính mẫu |
| **Tính nhất quán** | Mã khách hàng, đơn vị, múi giờ, trạng thái có khớp với nguồn khác? | Quy tắc ánh xạ, danh mục mã, kiểm tra tham chiếu |
| **Độ mới và khả dụng** | Nguồn cập nhật khi nào? Khi nào có thể đọc đủ kỳ để kịp báo cáo? | Lịch phát hành, watermark, nhật ký refresh, số liệu trễ |
| **Tính ổn định** | Schema/hợp đồng truy cập có thay đổi? Có thông báo trước không? | Lịch sử lỗi, chính sách version, lịch bảo trì, tài liệu API |
| **Hiệu năng/quy mô** | Tải dữ liệu có vượt thời gian hoặc tài nguyên cho phép? | Dung lượng, tốc độ đọc, thời gian chạy thử, giới hạn truy vấn |
| **Bảo mật và quản trị** | Ai sở hữu, ai phê duyệt, dữ liệu có cá nhân/nhạy cảm không? | Phân loại dữ liệu, quyền, chính sách lưu trữ, nhật ký truy cập |
| **Chi phí và bảo trì** | Chi phí kết nối, lưu, chuyển, xử lý và giám sát ra sao? | Ước tính dữ liệu/ngày, chi phí dịch vụ, người vận hành, SLA |

Nên xác định trước **tiêu chí bắt buộc**. Ví dụ: dữ liệu chứa khách hàng phải có quyền truy cập hợp lệ; doanh thu chính thức phải đối soát được; nguồn phải kịp hạn 08:00. Một nguồn bị loại bởi điều kiện bắt buộc không nên được “cứu” bằng điểm cao ở các mục ít quan trọng hơn.

### Thang đánh giá minh họa

Có thể sử dụng thang 0–3: **0 = không đáp ứng**, **1 = có nhưng rủi ro cao hoặc thiếu bằng chứng**, **2 = đáp ứng có điều kiện**, **3 = đáp ứng và được kiểm chứng**. Mỗi điểm phải gắn với kết quả thử hoặc tài liệu kiểm chứng, không chỉ là cảm nhận.

Ví dụ khi cân nhắc hai cách lấy **cùng một bảng giao dịch POS**: kết nối cơ sở dữ liệu qua read replica hoặc lấy CSV xuất thủ công mỗi ngày. Cả hai được so trên cùng grain và kỳ, với điểm **giả định** sau:

| Tiêu chí | Trọng số | Read replica | CSV thủ công |
|---|---:|---:|---:|
| Đúng nghĩa và đối soát được | 30% | 3 | 2 |
| Kịp thời hạn báo cáo | 25% | 3 | 1 |
| Đủ grain và phạm vi | 20% | 3 | 2 |
| Vận hành ổn định | 15% | 2 | 1 |
| Chi phí/bảo trì phù hợp | 10% | 2 | 3 |

Điểm có trọng số (trên 3) là:

- Read replica = 0,30×3 + 0,25×3 + 0,20×3 + 0,15×2 + 0,10×2 = **2,75/3**.
- CSV thủ công = 0,30×2 + 0,25×1 + 0,20×2 + 0,15×1 + 0,10×3 = **1,70/3**.

Con số chỉ minh họa **phương pháp ra quyết định**, không phải đánh giá mặc định mọi cơ sở dữ liệu tốt hơn mọi tệp. Nếu CSV là xuất tự động có kiểm tra và thời điểm chốt rõ, điểm có thể rất khác. Không dùng ma trận này để cộng điểm trực tiếp giữa nguồn phục vụ **KPI khác nhau** rồi chọn một nguồn thay cho tất cả.

## 4. Đánh giá nguồn cơ sở dữ liệu

### 4.1. Cấu trúc và ngữ nghĩa

Nguồn cơ sở dữ liệu thường cho phép đọc schema, khóa, chỉ mục và quan hệ. Tuy nhiên, tên cột không xác nhận ý nghĩa. Ví dụ **order_total** có thể là giá trị trước chiết khấu hoặc tiền khách thanh toán; **created_at** có thể là lúc tạo bản ghi kỹ thuật, không phải thời điểm thanh toán.

Cần xác minh:

- Sơ đồ bảng đầu đơn, dòng đơn, thanh toán, hoàn; quan hệ một–nhiều và điều kiện JOIN.
- Khóa duy nhất ở cấp **đơn** và **dòng đơn**; khả năng mã trùng khi gộp nhiều nguồn.
- Trạng thái nào được tính vào KPI, thời điểm trạng thái có hiệu lực.
- Bản ghi có bị cập nhật/xóa sau khi đã trích xuất? Có cột updated_at đáng tin hoặc nhật ký CDC không?
- Thời gian lưu dữ liệu, partition theo ngày nào, kiểu và múi giờ của các timestamp.

Ví dụ SQL kiểm tra số dòng và thời điểm cập nhật của một kỳ trên bảng minh họa:

~~~sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(DISTINCT order_id) AS so_don,
    MIN(paid_at_utc) AS dau_ky,
    MAX(paid_at_utc) AS cuoi_ky
FROM order_lines
WHERE paid_at_utc >= TIMESTAMP '2026-11-05 17:00:00'
  AND paid_at_utc <  TIMESTAMP '2026-11-06 17:00:00'
  AND payment_status = 'PAID';
~~~

Ví dụ dùng các mốc **UTC** tương đương ngày **06/11/2026** theo **Asia/Ho_Chi_Minh**. Cú pháp TIMESTAMP có thể phải điều chỉnh theo hệ quản trị. Cách đếm trên chỉ là thăm dò; KPI số đơn cần quy tắc khóa theo hệ thống nguồn, và dữ liệu hoàn thường nằm ở bảng khác.

### 4.2. Khả năng khai thác và an toàn vận hành

Ưu tiên quyền **chỉ đọc**, truy vấn có giới hạn phạm vi và lịch nạp đã thống nhất. Với nguồn giao dịch đang phục vụ khách hàng, tránh truy vấn toàn bảng quá nặng vào giờ cao điểm; cân nhắc **read replica**, bản sao CDC hoặc dữ liệu đã đưa sang warehouse.

Các phương án trích xuất:

| Phương án | Điểm phù hợp | Điểm cần kiểm soát |
|---|---|---|
| **Full extract** | Bảng nhỏ, danh mục ít thay đổi, cần làm mới toàn bộ | Tốn tài nguyên khi dữ liệu lớn; thời gian tải tăng |
| **Incremental theo thời gian sửa** | Có updated_at đúng và ổn định | Bản ghi sửa muộn, xóa vật lý, timestamp trùng và cập nhật không phản ánh |
| **CDC (Change Data Capture)** | Cần phát hiện insert/update/delete có thứ tự | Vận hành log/offset, replay, xử lý schema và quyền truy cập |
| **Snapshot theo kỳ** | Cần dữ liệu ở một thời điểm để so sánh tồn kho, tài chính | Mốc chụp và quy tắc đối soát; không tự diễn giải là từng giao dịch |

Với incremental, không nên chỉ lấy các dòng có updated_at lớn hơn mốc trước mà bỏ qua rủi ro hai dòng có cùng timestamp. Có thể sử dụng **watermark kép (timestamp, khóa ổn định)**, khoảng lấy lại có chồng lấn kết hợp upsert, hoặc cơ chế CDC. Khi cập nhật được áp dụng nhiều lần, khóa idempotent giúp tránh nhân bản dòng.

## 5. Đánh giá nguồn tệp: CSV, Excel, JSON, Parquet

Tệp là một cách trao đổi dữ liệu phổ biến, nhưng cần tách **định dạng tệp** với **quy trình tạo và giao tệp**. CSV được sinh tự động đúng quy ước mỗi ngày có thể đáng tin hơn một tệp Excel sửa bằng tay không có lịch sử.

### 5.1. Kiểm tra kỹ thuật

| Nội dung | Điều cần xác nhận |
|---|---|
| Định dạng | CSV/XLSX/JSON/Parquet; phần mềm và phiên bản xuất |
| Encoding và dấu phân cách | UTF-8, BOM (nếu có), dấu phẩy/chấm phẩy/tab, dấu bao chuỗi |
| Kiểu dữ liệu | Mã có số 0 đầu, ngày giờ, số thập phân, tiền tệ, số âm |
| Cấu trúc | Tên cột, thứ tự cột, sheet được dùng, header, cột bắt buộc |
| Quy tắc đặt tệp | Tên, ngày kỳ dữ liệu, thư mục, phiên bản, file trùng |
| Cơ chế hoàn tất | Tệp có thể bị đọc khi đang ghi không; có manifest hoặc tín hiệu “ready” không |
| Quy mô | Dung lượng, số dòng, số sheet, giới hạn bộ nhớ và thời gian tải |
| Lịch sử | Có lưu phiên bản gốc để truy vết và nạp lại khi lỗi không |

Ví dụ CSV:

~~~csv
snapshot_date,warehouse_id,product_id,on_hand_qty
2026-11-06,WH01,000123,40
2026-11-06,WH01,000456,12
~~~

**product_id** phải được xử lý như **chuỗi**, nếu không Excel có thể đổi 000123 thành 123 khiến JOIN sai. **snapshot_date** là ngày của ảnh chụp tồn kho được xác nhận bởi nguồn; không thể tự xem đây là “tồn kho cuối ngày” nếu file được xuất lúc 06:00 ngày hôm sau mà không có quy tắc thời điểm chốt.

Nếu nguồn dùng số **1.250,50** theo quy ước địa phương, cần kiểm tra bộ tách nghìn và thập phân. Nhập sai có thể biến thành văn bản hoặc số khác; không nên thay dấu bằng thao tác thủ công thiếu kiểm chứng.

### 5.2. Quy trình kiểm soát tệp

Một luồng an toàn và tái lập được:

1. Chốt tên và phiên bản cấu trúc tệp với bên cung cấp.
2. Nhận tệp vào vùng nguyên bản, ghi thời điểm nhận, tên, kích thước và mã kiểm tra nội dung nếu cần.
3. Chỉ xử lý khi có tín hiệu tệp đã ghi hoàn tất; không đọc bản đang sao chép.
4. Kiểm tra cột bắt buộc, kiểu dữ liệu, mã, kỳ, khóa duy nhất và số dòng.
5. Đối soát tổng kiểm soát với bên gửi nếu có; đưa lỗi vào khu vực ngoại lệ.
6. Nạp theo khóa định danh **kỳ + nguồn + phiên bản/tệp** để tránh nhân đôi khi gửi lại; lưu bản gốc trong thời hạn được phép.

**Khác biệt giữa CSV và Excel:** CSV thường là bảng phẳng, không giữ công thức và kiểu dữ liệu chặt; Excel có nhiều sheet, công thức, định dạng hiển thị và ô gộp. Với tệp Excel, phải nói rõ lấy **giá trị đã tính** hay công thức, ô nào là dữ liệu, vùng nào là ghi chú, có hàng tổng không và ai được sửa.

Khi xuất dữ liệu trở lại CSV cho người dùng mở bằng bảng tính, các giá trị văn bản do bên ngoài cung cấp bắt đầu bằng ký tự công thức có thể bị diễn giải như công thức. Cần áp dụng quy tắc xuất dữ liệu an toàn theo công cụ và không coi mọi chuỗi người dùng gửi là nội dung đáng tin.

## 6. Đánh giá nguồn API

API thường là cách lấy dữ liệu từ CRM, ứng dụng thương mại điện tử hoặc các nền tảng SaaS mà đội BI không quản lý cơ sở dữ liệu bên dưới. Có tài liệu API không có nghĩa nguồn đáp ứng ngay yêu cầu báo cáo.

### 6.1. Hợp đồng dữ liệu và quyền truy cập

Cần kiểm tra:

- **Endpoint và bản phiên:** đường dẫn, tham số, schema trả về và chính sách ngừng hỗ trợ.
- **Xác thực/ủy quyền:** token hoặc tài khoản dịch vụ được cấp đúng quyền đọc; thời hạn token, cơ chế gia hạn; nơi lưu bí mật an toàn.
- **Giới hạn:** quota tổng, giới hạn request/phút, số bản ghi/trang, thời gian timeout.
- **Phân trang:** page, offset hay cursor; cách nhận biết đã hết và tránh bỏ sót dữ liệu.
- **Lọc tăng dần:** trường updated_at, since hoặc change token; có trả cả bản ghi bị xóa/merge không?
- **Ngữ nghĩa trạng thái:** bản ghi ở API có phải bản nháp, bản đã duyệt hay trạng thái hiện thời; API có lịch sử thay đổi không?
- **Lỗi và vận hành:** mã phản hồi, retry sau giới hạn tốc độ, cách kiểm tra payload lỗi hoặc rỗng.

Ví dụ minh họa cấu trúc một bản ghi CRM:

~~~json
{
  "customer_id": "C001",
  "segment": "loyal",
  "updated_at": "2026-11-06T01:40:00Z",
  "is_active": true
}
~~~

Từ ví dụ này chưa thể kết luận lịch sử **segment** của khách hàng trước ngày cập nhật. Nếu KPI cần phân khúc **tại thời điểm mua**, API chỉ trả thuộc tính hiện tại là chưa đủ; có thể cần snapshot theo ngày hoặc lịch sử thay đổi do nguồn cung cấp.

### 6.2. Phân trang, thay đổi và retry

Luồng lấy dữ liệu API có thể mô tả:

~~~text
1. Xác định khoảng thời gian cần đồng bộ và mốc checkpoint.
2. Gọi API với bộ lọc, giới hạn bản ghi và cursor hiện tại.
3. Kiểm tra mã phản hồi, schema và các trường bắt buộc.
4. Ghi dữ liệu vào staging với khóa ổn định; upsert để chống trùng.
5. Nếu còn next_cursor, gọi trang tiếp theo.
6. Chỉ xác nhận checkpoint mới khi toàn bộ trang thuộc lượt tải đã ghi thành công.
7. Đối soát số bản ghi/tổng nếu API có hỗ trợ rồi công bố dữ liệu.
~~~

Khi gặp **HTTP 429**, dùng thời gian chờ theo hướng dẫn của dịch vụ (ví dụ header Retry-After nếu có), kết hợp tăng thời gian giữa các lần thử và giới hạn tổng lượt retry. Với lỗi tạm thời 5xx có thể thử lại có kiểm soát; không tự lặp vô hạn. Với 401/403, thường phải kiểm tra tài khoản/quyền trước khi retry.

**Không cập nhật checkpoint khi mới đọc một vài trang.** Nếu chạy dở và checkpoint bị đẩy về cuối, các trang chưa nhận có thể bị mất khỏi đợt đồng bộ sau. Cần thiết kế phân trang, lưu trạng thái và upsert sao cho có thể chạy lại an toàn.

Nếu dữ liệu bị sửa ngược thời gian hoặc API không phản ánh xóa, đồng bộ incremental chỉ dựa vào updated_at có thể sai. Cân nhắc cửa sổ nhìn lại, đối soát định kỳ hoặc endpoint hỗ trợ nhật ký thay đổi.

### 6.3. Đánh giá độ mới của API

Có ba đồng hồ khác nhau: thời điểm nghiệp vụ thay đổi, thời điểm API đã phản ánh thay đổi và thời điểm BI nhận được. Ví dụ khách được đổi phân khúc lúc 09:00, API hiển thị thay đổi lúc 09:10, BI lấy được lúc 09:15: độ trễ đầu cuối là **15 phút**. Tăng lịch gọi API mỗi phút không khắc phục được **10 phút trễ sẵn có ở phía nguồn**.

## 7. Đánh giá dịch vụ đám mây

Đám mây mô tả **nơi và cách cung cấp hạ tầng/dịch vụ**, không phải một loại dữ liệu có độ tin cậy mặc định. Có thể phân biệt ba dạng hay gặp:

| Dạng dịch vụ | Vai trò trong luồng BI | Kiểm tra trọng tâm |
|---|---|---|
| **Object storage / data lake** | Lưu file gốc và file đã xử lý theo thư mục/phân vùng | Quyền bucket/container, phiên bản, định dạng, partition, phí lưu/chuyển |
| **Cloud data warehouse / lakehouse** | Chạy truy vấn phân tích, xây data mart, semantic layer | Grain, lineage, partition, lịch nạp, hiệu năng, quyền theo hàng/cột |
| **Cloud SaaS / dịch vụ tích hợp** | Ứng dụng nguồn hoặc công cụ đồng bộ, chuyển đổi dữ liệu | API/hợp đồng connector, lịch đồng bộ, lỗi, chính sách lưu dữ liệu, chi phí |

Ví dụ một bảng sales trong cloud warehouse có thể được nạp từ POS. Việc bảng xuất hiện trong warehouse **không chứng minh** nó đã đối soát với POS. Cần biết bảng đó là raw, staging hay curated; đã loại đơn hủy chưa; có theo dõi bản ghi hoàn không; logic ngày và múi giờ có đúng không.

### Năm nội dung đặc biệt cần đánh giá

1. **Lineage:** nguồn gốc đến từng dataset, quy trình nạp, biến đổi, người sở hữu; tránh coi hai bản sao của cùng nguồn là hai bằng chứng độc lập.
2. **Vùng dữ liệu và quyền:** dữ liệu cá nhân đặt ở đâu, ai có thể truy cập/tải xuống, cách phân quyền hàng/cột và ghi log.
3. **Chi phí:** lưu trữ, compute theo lần truy vấn/khối lượng dữ liệu, transfer/egress, tác vụ làm mới và lưu lịch sử.
4. **Hiệu năng:** partition/pruning, clustering hoặc chỉ mục thích hợp, mức đồng thời, giới hạn kết nối của công cụ BI.
5. **Khả năng phục hồi:** lưu bản gốc, chính sách version/backup, cơ chế nạp lại dữ liệu và phương án khi dịch vụ gặp sự cố.

Một dashboard Power BI, Tableau hoặc Looker có thể dùng nguồn warehouse tập trung, nhưng vẫn cần kiểm tra **cache**, lịch làm mới semantic model, thời điểm hoàn tất pipeline và mốc dữ liệu đã bao phủ đầy đủ. Thời gian refresh giao diện không đồng nghĩa với độ mới của bản ghi nguồn.

## 8. Chọn phương án kết nối và nạp dữ liệu

Cùng một nguồn có nhiều cách đưa vào báo cáo. Hãy chọn theo yêu cầu và giới hạn thực tế.

| Cách khai thác | Lợi ích | Giới hạn và điều kiện |
|---|---|---|
| **Truy vấn trực tiếp/live** | Có thể phản ánh nhanh thay đổi của dữ liệu nguồn | Phụ thuộc mạng, tốc độ truy vấn, quyền; vẫn có cache và độ trễ phía nguồn; tải lên hệ thống nguồn |
| **Import theo lịch** | Hiệu năng dashboard tốt; dễ kiểm soát phiên bản công bố | Cần lịch refresh; giữa hai lần làm mới dữ liệu sẽ cũ dần |
| **Nạp tăng dần** | Giảm lượng dữ liệu truyền và tính toán | Phải có khóa, watermark/changelog và cách sửa/xóa lịch sử |
| **CDC/streaming** | Theo dõi thay đổi gần thời gian thực khi nguồn hỗ trợ | Vận hành phức tạp; giám sát thứ tự, backlog, replay và deduplication |
| **Snapshot định kỳ** | Hữu ích cho tồn kho, trạng thái tại mốc, chốt kỳ | Không suy được mọi biến động giữa hai ảnh chụp nếu không có nhật ký sự kiện |

### Khi nào đưa dữ liệu vào mô hình trung gian?

Nếu báo cáo cần kết hợp POS, CRM và tệp tồn kho, việc nối trực tiếp tất cả trong từng dashboard thường tạo nhiều bản định nghĩa KPI. Nên cân nhắc các lớp:

~~~text
Nguồn giao dịch (DB) ───────┐
                            │
Tệp tồn kho (CSV/XLSX) ─────┼──> Raw/staging ──> Chuẩn hóa/kiểm tra
                            │                            │
CRM (API) ──────────────────┘                            v
                                               Data mart / fact-dimension
                                                         │
                                                         v
                                            KPI và semantic model dùng chung
                                                         │
                                                         v
                                          Excel / Power BI / Tableau / Looker
~~~

Vùng **raw/staging** giúp truy vết và tái xử lý. Data mart phục vụ báo cáo với khóa, grain, đơn vị và thời gian thống nhất. Tuy vậy, với báo cáo đơn giản dùng một bảng nhỏ đã được duyệt, có thể không cần xây toàn bộ kiến trúc trên; mức đầu tư phụ thuộc số nguồn và nhu cầu vận hành.

## 9. Thực hành đánh giá một bộ nguồn cho báo cáo D+1

Xét tình huống **giả định** dưới đây. Nhóm BI cần công bố báo cáo doanh thu ngày **05/11/2026** trước **08:00 ngày 06/11/2026**, giờ Việt Nam. Hệ thống chưa có quy tắc chính thức về thời điểm hoàn hàng nên phải chốt quy tắc đó trước khi tính doanh thu thuần.

| Ứng viên nguồn | Dữ liệu cung cấp | Tình trạng được khảo sát | Kết luận sơ bộ |
|---|---|---|---|
| **POS database (read replica)** | Đơn, dòng bán, hoàn; khóa và thời điểm giao dịch | Dữ liệu đến 23:59:59 ngày D được xác nhận đủ lúc 01:30 D+1; truy vấn thử đối soát đạt | **Phù hợp làm nguồn gốc doanh thu**, với điều kiện xác nhận logic bán/hoàn |
| **CSV tồn kho** | Sản phẩm–kho–số lượng | Tệp được xuất lúc 06:15 D+1; chưa rõ là chụp tồn kho cuối ngày D hay tại 06:15 | **Chưa đủ bằng chứng** cho tồn kho cuối ngày D; cần mốc snapshot |
| **CRM API** | Mã khách hàng, nhóm khách, trạng thái hiện tại | Có cursor, 100 bản ghi/trang, giới hạn 60 request/phút; không có lịch sử phân nhóm | **Phù hợp thông tin khách hàng hiện tại**; chưa đủ cho nhóm khách tại ngày mua |
| **Cloud warehouse** | Bảng báo cáo doanh thu sẵn có | Nạp từ cùng POS; chưa có biên bản đối soát và lịch sửa dữ liệu hoàn | **Chưa công nhận là nguồn KPI chính thức** trước khi xác minh lineage và phép tính |

Đây là **dữ liệu khảo sát giả lập** để luyện phương pháp đánh giá; không đại diện năng lực mặc định của bất cứ sản phẩm nào.

### 9.1. Phân biệt thông tin đã biết và còn thiếu

Với POS, cần bổ sung bằng chứng về cột thời điểm thanh toán, quy tắc loại đơn hủy, phương pháp ghi nhận hoàn, khóa chống trùng và quyền lấy dữ liệu. Với CSV, phải hỏi bên kho **ảnh chụp lúc nào**, có gồm tồn giữ chỗ không và hàng đang chuyển kho có được tính không. Với CRM API, phải biết mã khách hàng nào liên kết với POS và chuyện khách hàng bị hợp nhất/xóa được phản ánh ra sao. Với warehouse, phải có đường đi của trường và phép đối soát độc lập với bảng đích.

### 9.2. Ví dụ đối soát giá trị

Giả sử POS có hai dòng bán hợp lệ trong ngày D:

| order_id | quantity | unit_price_vnd | discount_vnd | Giá trị bán sau chiết khấu |
|---|---:|---:|---:|---:|
| O201 | 2 | 120.000 | 10.000 | 230.000 |
| O202 | 1 | 350.000 | 0 | 350.000 |

Tổng bán sau chiết khấu = (2 × 120.000 − 10.000) + (1 × 350.000) = **580.000 VND**. Có **2 đơn** trong dữ liệu mẫu.

Một giao dịch hoàn phát sinh **ngày 06/11/2026** cho **1 sản phẩm từ O201**, số tiền hoàn **115.000 VND** (giả định phân bổ 10.000 VND chiết khấu cho hai sản phẩm, mỗi sản phẩm giảm 5.000 VND).

- Nếu thống nhất ghi nhận **bán và hoàn theo ngày phát sinh từng sự kiện**, doanh thu bán sau chiết khấu ngày **05/11** là **580.000 VND**, còn số tiền hoàn ngày **06/11** là **115.000 VND**; không được đưa khoản hoàn ngày 06/11 vào doanh thu thuần ngày 05/11 nếu báo cáo dùng ngày ghi nhận sự kiện.
- Nếu xem **gộp cả hai ngày** trên cùng phạm vi, giá trị bán ròng sau hoàn = **580.000 − 115.000 = 465.000 VND**.
- Nếu KPI yêu cầu **điều chỉnh trở lại kỳ bán**, phải nêu và áp dụng một chính sách khác; đây là **quyết định nghiệp vụ**, không phải hành vi tự nhiên của hệ quản trị dữ liệu.

Phép đối soát nguồn–đích phải dùng **cùng khoảng ngày, cùng trạng thái, cùng tiền tệ và cùng quy tắc hoàn**. Chỉ so hai tổng không đủ: một dòng bị mất và một dòng bị nhân đôi có thể vô tình bù nhau. Cần kiểm tra cả **khóa duy nhất, số dòng, số đơn và các ngoại lệ**.

### 9.3. Khả năng đáp ứng hạn 08:00

Một lịch khả thi trong điều kiện giả định:

| Thời điểm (Asia/Ho_Chi_Minh) | Kết quả cần đạt |
|---|---|
| 06/11 01:30 | Snapshot POS của ngày 05/11 đã được xác nhận đủ |
| 06/11 02:00 | Bắt đầu nạp dữ liệu vào staging/data mart |
| 06/11 04:00 | Kiểm tra khóa, phạm vi, công thức và đối soát xong |
| 06/11 07:30 | Báo cáo đạt chất lượng và được công bố |
| **06/11 08:00** | **Hạn cung cấp tới người dùng** |

Đây là **lịch minh họa phải xác minh qua chạy thử**, không phải đảm bảo hệ thống thực tế sẽ đạt. Nếu nguồn POS chỉ cập nhật đủ sau 09:00, cần điều chỉnh hạn hoặc chấp nhận bản sơ bộ có nhãn, không được công bố số liệu chưa đủ như bản chính thức.

### 9.4. Bảng kết luận đánh giá theo từng dataset

| Dataset cần cho báo cáo | Nguồn đề xuất ban đầu | Điều kiện trước khi sử dụng chính thức |
|---|---|---|
| Dòng bán và hoàn | POS qua read replica/warehouse đã đối soát | Quy tắc KPI, quyền, khóa, độ đầy đủ và mốc dữ liệu |
| Danh mục/nhóm sản phẩm | Nguồn danh mục có chủ sở hữu được xác nhận | Mã thống nhất; nhóm hiện tại hay nhóm tại thời điểm bán |
| Snapshot tồn kho | Tệp kho hoặc nguồn tồn kho gốc | Thời điểm chụp, ý nghĩa on-hand, kiểm tra đủ kho/sản phẩm |
| Thuộc tính khách hàng | CRM API | Ánh xạ mã, quyền dữ liệu cá nhân, yêu cầu lịch sử phân khúc |
| Lớp phục vụ dashboard | Data mart/semantic model đã kiểm tra | Lineage, công thức dùng chung, lịch cập nhật và quyền truy cập |

## 10. Kiểm thử chất lượng và đối soát khi kết hợp nguồn

Nguồn có thể hợp lệ khi đứng riêng nhưng sai sau khi ghép. Cần kiểm thử ở **ba mức**:

### 10.1. Trước khi nạp

- **Cơ sở dữ liệu:** kiểm tra kết nối read-only, điều kiện lọc thời gian, khóa và số dòng theo kỳ.
- **Tệp:** kiểm tra cấu trúc, dấu phân cách, encoding, cột, phiên bản, mốc chụp và tính hoàn tất.
- **API:** kiểm tra mã phản hồi, phân trang, tài khoản dịch vụ, quota và một lượt dữ liệu mẫu.
- **Đám mây:** kiểm tra lineage, quyền, dataset version, thời gian sẵn sàng và chi phí dự kiến.

### 10.2. Trong quá trình nạp/chuyển đổi

- Chuẩn hóa mã sản phẩm/cửa hàng/khách hàng; không nối mã từ các nguồn nếu chưa kiểm tra phạm vi định danh.
- Dùng chuẩn timestamp nhất quán và chuyển đổi ngày kinh doanh theo múi giờ được duyệt.
- Giữ số tiền ở kiểu thập phân chính xác, không làm tròn tùy tiện giữa bước xử lý.
- Lưu khóa nguồn, mã lần nạp, thời điểm nạp và phiên bản để có thể truy vết.
- Dùng upsert/deduplication theo khóa có nghĩa nghiệp vụ; không bỏ bản ghi hợp lệ chỉ vì nội dung giống nhau.

### 10.3. Trước khi công bố báo cáo

| Phép kiểm tra | Ví dụ điều kiện đạt |
|---|---|
| Đầy đủ | Có đủ cửa hàng/ngày/kỳ bắt buộc |
| Duy nhất | Không trùng khóa dòng bán theo phạm vi nguồn |
| Hợp lệ | Số lượng, tiền, mã trạng thái đúng miền được định nghĩa |
| Tham chiếu | Mỗi product_id đã được ánh xạ hoặc xử lý ngoại lệ được duyệt |
| Đối soát | Tổng tiền bán/hoàn và số đơn khớp với nguồn theo cùng quy tắc |
| Đúng thời hạn | Dữ liệu sẵn sàng, kiểm tra đạt và báo cáo truy cập được trước hạn |
| Đúng quyền | Người dùng chỉ thấy tập dữ liệu thuộc phạm vi được phép |

Nên lưu **kết quả kiểm thử và nguyên nhân lỗi**. Khi đối soát không đạt, báo cáo phải thông báo tình trạng/chưa đủ dữ liệu; không nên để giao diện hiện thời gian refresh mới khiến người dùng nhầm là số liệu đã xác minh.

## 11. Bảo mật, trách nhiệm và chi phí vận hành

Một kết nối hoạt động được chưa chắc được phép dùng cho mọi mục đích. Đánh giá nguồn cần xác nhận:

- **Chủ sở hữu và thẩm quyền:** ai cho phép khai thác, ai giải thích trường dữ liệu và ai xử lý khi nguồn thay đổi?
- **Quyền tối thiểu:** tài khoản BI chỉ có quyền cần thiết; tách quyền đọc nguồn với quyền sửa dữ liệu.
- **Dữ liệu nhạy cảm:** hạn chế trường cá nhân, mã hóa trên đường truyền và nơi lưu phù hợp, quản lý thời gian lưu; cân nhắc ẩn danh hoặc gom nhóm khi báo cáo không cần danh tính.
- **Bí mật kết nối:** lưu token, mật khẩu và khóa API trong nơi quản lý bí mật được phép; không đưa vào tài liệu, tệp CSV công khai hoặc mã nguồn.
- **Theo dõi hoạt động:** có log lần nạp, truy cập, lỗi, tài khoản liên quan và dấu vết thay đổi dữ liệu.
- **Chi phí vòng đời:** tính cả thời gian của người nạp tệp thủ công, phí gọi API, sao lưu, truy vấn warehouse, truyền dữ liệu và vận hành cảnh báo.

Ví dụ nguồn tệp có thể gần như miễn phí về license nhưng cần một nhân viên kiểm tra và gửi file hằng ngày. Ngược lại, một connector tự động có phí nhưng giảm thao tác và sai lệch. Quyết định nên dựa trên **chi phí tổng và độ tin cậy phục vụ nhu cầu báo cáo**, không chỉ dựa vào phí mua dịch vụ.

## 12. Hồ sơ đánh giá nguồn dữ liệu nên bàn giao

Để phục vụ thiết kế BI, có thể ghi **mỗi dataset một dòng** trong bảng tổng quan và kèm phiếu mô tả chi tiết cho nguồn có rủi ro.

| Trường trong hồ sơ | Nội dung cần điền |
|---|---|
| dataset_id / tên nghiệp vụ | Ví dụ pos_sales_line — dòng bán tại quầy |
| KPI/báo cáo sử dụng | Doanh thu bán sau chiết khấu theo ngày và cửa hàng |
| Chủ nguồn / người xác nhận | Bộ phận sở hữu hệ thống và người duyệt định nghĩa |
| Loại nguồn và cách truy cập | DB read replica, CSV theo lịch, API, cloud warehouse |
| Grain và khóa | Một dòng sản phẩm trong một đơn; khóa duy nhất |
| Mốc thời gian và múi giờ | Sự kiện phát sinh, ngày nghiệp vụ, thời điểm dữ liệu bao phủ |
| Phạm vi/lịch sử | Từ ngày nào, đủ cửa hàng/kênh/sản phẩm nào |
| Lịch và độ trễ | Cách đồng bộ, mốc nguồn sẵn sàng, thời hạn báo cáo |
| Kiểm thử và kết quả | Bảng test, số dòng, tổng tiền, ngoại lệ, ngày chạy |
| Quy tắc thay đổi/xóa | CDC, snapshot, chỉnh sửa muộn, phiên bản nguồn |
| Quyền/phân loại bảo mật | Phạm vi truy cập, thông tin cá nhân, điều kiện lưu |
| Chi phí và giới hạn | Query/giờ, API quota, dung lượng, thời gian nạp |
| Rủi ro và phương án | Điểm thiếu, cách đối soát, khi nào cần chuyển nguồn |
| Trạng thái quyết định | Đạt / Đạt có điều kiện / Chưa đạt; người phê duyệt |

Mỗi kết luận nên viết dạng kiểm chứng được, chẳng hạn **“Đạt có điều kiện: POS có đủ dòng đơn và hoàn; cần xác nhận cách phân bổ chiết khấu khi hoàn một phần trước khi công bố doanh thu thuần”**. Không nên viết “đã kiểm tra tốt” nếu chưa ghi tiêu chí, mẫu thử và kết quả.

## 13. Sai lầm phổ biến khi chọn nguồn

| Sai lầm | Hậu quả trong báo cáo | Biện pháp |
|---|---|---|
| Chọn tệp dễ tải nhất mà không xác minh nguồn gốc | KPI lệch quy tắc chính thức | Chốt chủ nguồn, ý nghĩa nghiệp vụ và đối soát |
| Cho rằng warehouse là nguồn độc lập với POS | Đối chiếu hai bản sao cùng sai mà tưởng đúng | Xem lineage, lấy kiểm tra từ nguồn có thẩm quyền |
| Chỉ nhìn số dòng mới nhất làm độ tươi | Bỏ qua khoảng dữ liệu nguồn chưa đủ | Dùng watermark/mốc bao phủ được xác nhận |
| Không phân biệt grain đơn và dòng đơn | JOIN nhân tiền, đếm sai số đơn | Viết grain, khóa và quan hệ trước khi tổng hợp |
| Lấy thuộc tính khách hàng hiện tại để phân tích quá khứ | Phân khúc lịch sử thay đổi ngoài ý muốn | Chốt quy tắc lịch sử, lưu snapshot/phiên bản khi cần |
| Chạy truy vấn BI nặng trên DB vận hành | Ảnh hưởng xử lý giao dịch | Dùng read replica, CDC hoặc warehouse |
| Không xử lý API pagination/429 | Mất bản ghi hoặc pipeline trễ không báo | Dùng cursor, retry hợp lý, checkpoint an toàn |
| Đọc CSV trước khi ghi hoàn tất | Nạp dữ liệu thiếu | Tín hiệu file ready, kiểm tra kích thước/manifest |
| Bỏ qua mã có số 0 đầu, dấu thập phân, múi giờ | Sai JOIN, tiền và ngày báo cáo | Chuẩn hóa kiểu và kiểm tra trường hợp biên |
| Không kiểm soát phiên bản và dữ liệu đến muộn | Bản báo cáo hôm nay khác hôm qua mà không giải thích | Lưu lịch sử nạp, bản gốc và chính sách điều chỉnh |

## 14. Bài tập tự kiểm tra

### Bài 1 — Chọn nguồn cho từng KPI

Doanh nghiệp có bốn nguồn ở mục 9. Hãy chọn nguồn phù hợp nhất để bắt đầu xây (a) doanh thu bán sau chiết khấu ngày D; (b) phân khúc khách hàng **tại thời điểm mua**; (c) tồn kho **cuối ngày D**. Với mỗi lựa chọn, nêu **ít nhất hai điều kiện cần xác minh** trước khi công bố KPI chính thức.

### Bài 2 — Kiểm tra số liệu và mốc thời gian

Dùng hai dòng bán và giao dịch hoàn trong mục 9.2:

1. Tính giá trị bán sau chiết khấu của từng đơn và tổng ngày 05/11/2026.
2. Khoản hoàn 115.000 VND phát sinh ngày 06/11 có được trừ vào doanh thu ngày 05/11 nếu dùng ngày phát sinh sự kiện không?
3. Tính giá trị bán ròng sau hoàn khi tổng hợp cả hai ngày.
4. Tại sao hai tổng tiền trùng nhau giữa POS và warehouse vẫn chưa đủ để chứng minh mọi dòng đúng?

### Bài 3 — Đọc hiểu rủi ro API và tệp

Một API có 235 khách hàng, mỗi trang tối đa 100 khách hàng; dữ liệu có thể bị sửa sau khi đã đọc. Một tệp tồn kho ngày D được nhân viên gửi lúc 06:15 D+1 nhưng không có thời điểm chụp.

Hãy trả lời:

1. Nếu không có giới hạn bổ sung, cần **ít nhất bao nhiêu trang** để lấy đủ 235 khách hàng?
2. Vì sao checkpoint API chỉ được xác nhận sau khi xử lý đầy đủ một lượt nạp?
3. Tại sao chưa thể coi tệp tồn kho là snapshot cuối ngày D?
4. Đề xuất hai kiểm tra kỹ thuật để giảm rủi ro từ hai nguồn này.

### Gợi ý tự đối chiếu

- **Bài 1:** (a) POS database/read replica là ứng viên gốc cho giao dịch, nhưng cần xác nhận quy tắc thanh toán, hoàn, khóa và đối soát. (b) CRM API chỉ cung cấp phân khúc **hiện tại** nên chưa đủ cho phân khúc **lúc mua** nếu thiếu lịch sử/snapshot và ánh xạ mã. (c) CSV chỉ dùng được cho tồn kho cuối D sau khi biết **mốc chụp** và quy tắc on-hand/giữ chỗ, kèm đối soát các kho bắt buộc.
- **Bài 2:** O201 = **230.000 VND**, O202 = **350.000 VND**, tổng bán ngày 05/11 = **580.000 VND**. Khoản hoàn phát sinh 06/11 không trừ vào doanh thu ngày 05/11 theo **quy tắc ngày sự kiện**; tổng bán ròng qua hai ngày = **465.000 VND**. Tổng bằng nhau có thể che giấu cặp lỗi thiếu/trùng dòng; phải so khóa, phạm vi, số dòng, số đơn và logic xử lý.
- **Bài 3:** (1) Ít nhất **3 trang** (100 + 100 + 35); (2) tránh mất các trang chưa ghi khi job hỏng và chạy tiếp từ checkpoint mới; (3) giờ **gửi file** không phải **giờ chụp dữ liệu**; (4) có thể dùng kiểm tra cursor/đếm số bản ghi và upsert/checkpoint an toàn cho API; dùng schema/đếm dòng, thông tin snapshot và tín hiệu file hoàn tất cho tệp.

**Ghi nhớ:** Đánh giá nguồn cho BI phải bắt đầu bằng **KPI, grain, phạm vi và thời hạn quyết định**. Sau đó mới kiểm chứng **nghĩa nghiệp vụ, tính đầy đủ, độ mới, khả năng kết nối, chất lượng, bảo mật, chi phí và trách nhiệm vận hành** của cơ sở dữ liệu, tệp, API hay dịch vụ đám mây. Một kết nối thành công chỉ là điều kiện kỹ thuật ban đầu; dữ liệu phải được hiểu, thử và đối soát trước khi trở thành nền tảng cho báo cáo kinh doanh.
