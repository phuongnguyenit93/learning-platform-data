# Xác định phạm vi dữ liệu, chiều phân tích và mức chi tiết

## 1. Từ yêu cầu báo cáo đến một bộ dữ liệu có thể kiểm chứng

Trong Business Intelligence (BI), một câu hỏi như **“Doanh thu tháng này của từng khu vực thế nào?”** chưa đủ để bắt đầu dựng dashboard. Người phân tích cần làm rõ doanh thu nào, tháng theo múi giờ nào, tính những cửa hàng và trạng thái đơn nào, khu vực được xác định tại thời điểm nào, và kết quả cần xem đến mức từng đơn hay chỉ tổng theo tháng.

Ba quyết định tạo nền tảng cho yêu cầu báo cáo là:

- **Phạm vi dữ liệu (data scope):** những bản ghi, nguồn, khoảng thời gian, trạng thái và đơn vị nghiệp vụ nào được đưa vào hoặc loại ra.
- **Chiều phân tích (dimensions):** các góc nhìn dùng để lọc, nhóm và so sánh kết quả, chẳng hạn thời gian, cửa hàng, sản phẩm hay kênh bán.
- **Mức chi tiết (grain/granularity):** một dòng dữ liệu đại diện chính xác cho điều gì; ví dụ một đơn hàng, một dòng sản phẩm trong đơn, hoặc một cửa hàng trong một ngày.

Ba quyết định này liên quan chặt chẽ với nhau. Nếu báo cáo cần phân tích doanh thu theo *nhóm sản phẩm* nhưng chỉ lưu tổng tiền ở mức *đơn hàng*, không thể biết chắc phần doanh thu thuộc nhóm nào. Nếu thêm chiều *khu vực* mà không quy định khu vực hiện tại hay khu vực tại ngày bán, kết quả lịch sử có thể thay đổi khó giải thích.

Mục tiêu của bài học trong chương **Nhu cầu báo cáo** là giúp người học chuyển đề nghị kinh doanh thành đặc tả dữ liệu đủ rõ để chuẩn hóa chỉ số, mô hình hóa dữ liệu, thiết kế bảng tính và dashboard trên Excel, Power BI, Tableau hoặc Looker. Sau bài học, người học có thể xác định ranh giới dữ liệu, lập danh sách chiều cần thiết, chọn grain phù hợp và đặt tiêu chí nghiệm thu để kiểm tra số liệu.

## 2. Xác định phạm vi dữ liệu: cái gì được tính, cái gì không?

Phạm vi không chỉ là “lấy dữ liệu từ ngày A đến ngày B”. Một phạm vi đủ dùng cần trả lời các câu hỏi sau:

| Khía cạnh | Câu hỏi cần thống nhất | Ví dụ quyết định |
| --- | --- | --- |
| Mục đích và người dùng | Ai sẽ dựa vào báo cáo để quyết định việc gì? | Trưởng vùng phân bổ nhân sự theo doanh thu cửa hàng |
| Đối tượng nghiệp vụ | Đếm đơn hàng, dòng hàng, giao dịch thanh toán hay lượt truy cập? | Chỉ tính dòng hàng thuộc đơn bán đã hoàn tất |
| Nguồn và tính chủ quyền | Hệ thống nào cung cấp số gốc cho từng trường? | POS quản lý đơn; ERP quản lý cửa hàng; hệ thống hoàn trả ghi nhận trả hàng |
| Thời gian | Từ ngày nào đến ngày nào, tính theo trường thời gian và múi giờ nào? | Ngày bán theo `Asia/Ho_Chi_Minh`, khoảng ngày đầu bao gồm và ngày cuối loại trừ |
| Đơn vị, tổ chức, địa lý | Những công ty, chi nhánh, khu vực và kênh nào nằm trong báo cáo? | Cửa hàng đang vận hành tại Việt Nam; tách kênh tại quầy và trực tuyến |
| Trạng thái và ngoại lệ | Đơn hủy, đơn chưa trả tiền, trả hàng, giao dịch thử xử lý ra sao? | Loại đơn hủy; trừ hoàn tiền của đơn hoàn tất |
| Đơn vị đo và quy đổi | Tiền tệ, thuế, đơn vị số lượng được chuẩn hóa thế nào? | VND, doanh thu chưa gồm VAT |
| Độ mới và lịch sử | Cần báo cáo hiện tại đến đâu và lưu bao lâu? | Dữ liệu hôm qua hoàn tất trước 08:00; xem lịch sử 12 tháng |
| Quyền và ngoại phạm vi | Ai được xem dữ liệu chi tiết? Nội dung nào chưa triển khai? | Quản lý vùng chỉ xem vùng phụ trách; chưa tính chi phí quảng cáo |

**Ranh giới rõ ràng giúp tránh tranh luận sai vấn đề.** Một báo cáo doanh thu theo ngày bán có thể khác số thu tiền theo ngày thanh toán; cả hai có thể đúng theo định nghĩa của mình. Không nên ghép chúng vào cùng một chỉ số nếu chưa có quy tắc đối soát.

### 2.1. Phạm vi bản ghi và phép đo phải khớp nhau

Ví dụ, yêu cầu “doanh thu thuần” cần thống nhất ít nhất:

1. **Đơn vị ghi nhận:** mỗi dòng bán hàng sau khi phân bổ chiết khấu, hoặc mỗi đơn hàng, hoặc chứng từ kế toán.
2. **Điều kiện ghi nhận:** trạng thái nào đóng góp doanh thu; có tính đơn thử nghiệm, đơn nội bộ hay chưa thanh toán không?
3. **Công thức và thuế:** tiền bán trừ khoản hoàn/giảm trừ nào; có bao gồm VAT hay phí vận chuyển không?
4. **Kỳ ghi nhận:** hoàn tiền điều chỉnh lại ngày bán gốc hay ghi vào ngày hoàn tiền? Chọn một cách và ghi rõ.
5. **Phạm vi tổ chức:** đơn trực tuyến được phân cho cửa hàng nào nếu giao từ kho trung tâm?

Quy tắc phải được chủ sở hữu nghiệp vụ chấp thuận trước khi xây dựng biểu đồ. **Định nghĩa KPI quản trị** phục vụ quyết định nội bộ không tự động tương đương với định nghĩa doanh thu trong báo cáo tài chính.

### 2.2. Biên thời gian, dữ liệu đến muộn và ảnh chụp lịch sử

Nên biểu diễn lọc thời gian bằng một khoảng nửa mở, ví dụ `order_at >= 2026-11-01 00:00` và `order_at < 2026-12-01 00:00` theo múi giờ đã chọn. Cách này tránh chồng lấn hoặc bỏ sót bản ghi ở ranh giới giữa hai tháng.

Phân biệt ba thời điểm: **thời điểm sự kiện xảy ra**, **thời điểm dữ liệu được tải về**, và **thời điểm báo cáo chốt số**. Một đơn phát sinh hôm qua có thể tới kho dữ liệu hôm nay; một khoản hoàn ngày sau có thể điều chỉnh doanh thu của ngày bán cũ. Hãy thỏa thuận báo cáo được cập nhật hồi tố hay giữ một bản chốt cố định, và hiển thị **“dữ liệu cập nhật đến”** trên dashboard.

## 3. Chiều phân tích: người dùng cần xem số liệu theo góc nào?

**Measure (số đo)** là đại lượng tổng hợp như doanh thu, số đơn, số lượng bán. **Dimension (chiều)** là thuộc tính mô tả để phân nhóm, lọc, so sánh hoặc đi sâu vào measure. **Hierarchy (phân cấp)** xác định đường đi từ cấp tổng quan xuống cấp chi tiết, chẳng hạn `Năm → Tháng → Ngày` hoặc `Vùng → Cửa hàng`.

| Chiều | Thuộc tính/cấp thường dùng | Câu hỏi mà chiều hỗ trợ |
| --- | --- | --- |
| Thời gian | Năm, quý, tháng, tuần, ngày | Doanh thu thay đổi theo ngày, tuần và mùa vụ thế nào? |
| Địa điểm/tổ chức | Quốc gia, vùng, cửa hàng | Vùng nào tăng trưởng; cửa hàng nào cần hỗ trợ? |
| Sản phẩm | Ngành hàng, nhóm, SKU | Nhóm sản phẩm nào đóng góp nhiều nhất? |
| Kênh | Tại quầy, website, ứng dụng, đại lý | Kênh nào đạt mục tiêu? |
| Khách hàng | Phân khúc, nhóm thành viên | Nhóm khách hàng nào mua lại? |
| Chiến dịch | Mã chương trình, loại khuyến mại | Doanh thu phát sinh trong chương trình nào? |

Không thêm mọi chiều chỉ vì nguồn có sẵn cột. Mỗi chiều nên gắn với một quyết định hoặc thao tác thực tế của người dùng. Với dữ liệu nhạy cảm, ưu tiên phân nhóm phù hợp thay vì xuất bản thông tin nhận diện cá nhân.

### 3.1. Cách chọn chiều theo câu hỏi kinh doanh

Với câu hỏi “Vùng nào đang giảm doanh thu và nguyên nhân do kênh hay nhóm sản phẩm?”, có thể cần:

- **Chiều bắt buộc:** thời gian, vùng, cửa hàng, kênh, nhóm sản phẩm.
- **Chỉ số:** doanh thu thuần, số đơn, số lượng; nếu phân tích tăng trưởng, cần kỳ so sánh tương thích.
- **Thao tác báo cáo:** chọn kỳ → xem theo vùng → mở đến cửa hàng → phân tách theo kênh/nhóm hàng.

Trong khi đó, chiều *nhân viên bán hàng* chỉ nên thêm nếu người dùng có quyền, nguồn ghi nhận nhân viên đáng tin cậy và thực sự cần đánh giá theo nhân viên. Độ chi tiết cao hơn có thể làm báo cáo chậm, dữ liệu thưa và tăng rủi ro riêng tư.

### 3.2. Thuộc tính thay đổi theo thời gian

Một cửa hàng có thể chuyển từ vùng Bắc sang vùng Trung. Báo cáo “theo vùng” phải cho biết dùng:

- **Vùng hiện tại:** toàn bộ lịch sử của cửa hàng được xem theo vùng đang quản lý; phù hợp với đánh giá danh mục hiện thời.
- **Vùng tại thời điểm giao dịch:** mỗi đơn gắn vùng có hiệu lực lúc phát sinh; phù hợp với phân tích lịch sử trách nhiệm.

Nếu chọn phương án thứ hai, mô hình cần giữ lịch sử thuộc tính có hiệu lực theo ngày (ví dụ chiều thay đổi chậm loại 2, *SCD Type 2*, hoặc ánh xạ vùng theo khoảng hiệu lực). Nối dữ liệu quá khứ chỉ với danh mục cửa hàng hiện tại có thể âm thầm viết lại lịch sử.

### 3.3. Mỗi chiều phải có khóa và quy tắc dữ liệu thiếu

Tên cửa hàng không nên dùng làm khóa nếu tên có thể đổi hoặc trùng; dùng mã cửa hàng ổn định và quản lý bảng ánh xạ khi các nguồn sử dụng mã khác nhau. Mỗi bản ghi bán hàng phải nối được đến một cửa hàng, sản phẩm và ngày hợp lệ theo phạm vi đã chọn. Với giá trị chưa xác định, cần thống nhất cơ chế cách ly để xử lý hoặc gắn nhóm **“Chưa xác định”** kèm chỉ số kiểm soát; không bỏ dòng mà không báo.

## 4. Mức chi tiết (grain): một dòng có nghĩa là gì?

**Grain** là câu mô tả đơn vị quan sát của mỗi dòng trong bảng sự kiện (*fact*). Phải diễn đạt được bằng một câu duy nhất, ví dụ: “Mỗi dòng là một mặt hàng trong một đơn đã bán, xác định bởi `order_item_id`”. Grain là quyết định thiết kế sớm vì nó quyết định phép tính nào an toàn, chiều nào có thể dùng và việc truy vết đến nguồn có thực hiện được hay không.

| Grain của bảng sự kiện | Khóa nhận dạng mẫu | Trả lời tốt | Giới hạn |
| --- | --- | --- | --- |
| Một đơn hàng | `order_id` | Số đơn, giá trị mỗi đơn, trạng thái đơn | Không xác định chắc doanh thu từng SKU nếu đơn có nhiều hàng |
| Một dòng hàng trong đơn | `order_item_id` (hoặc `order_id` + `line_no`) | Doanh thu theo SKU, nhóm hàng, cửa hàng; tổng hợp lên đơn | Đếm đơn phải dùng `COUNT(DISTINCT order_id)` khi có nhiều dòng |
| Một sự kiện hoàn tiền | `refund_event_id`/`refund_line_id` | Lịch sử hoàn tiền, thời điểm và lý do hoàn | Cần ánh xạ đúng về dòng bán nếu muốn tính doanh thu thuần theo sản phẩm |
| Một cửa hàng–một ngày | `store_id` + `date_key` | Báo cáo doanh thu tổng hợp nhanh theo ngày/cửa hàng | Không thể đi sâu về sản phẩm hoặc đơn nếu đã bỏ các khóa chi tiết |

Ví dụ, dữ liệu gốc có đơn `SO-202` gồm hai sản phẩm. Nếu cộng doanh thu **một đơn** vào **mỗi dòng sản phẩm** sau khi nối `orders` với `order_items`, tổng sẽ bị nhân đôi. Cách đúng là lấy số tiền **của từng dòng** tại grain dòng hàng, rồi tổng hợp theo chiều muốn xem. Khi số tiền giảm giá chỉ có ở cấp đơn, cần quy tắc phân bổ xuống dòng được doanh nghiệp phê duyệt trước khi tính doanh thu theo sản phẩm.

### 4.1. Grain của dữ liệu khác grain của ô báo cáo

Hãy tách ba khái niệm:

1. **Grain lưu trữ:** mỗi dòng bảng `fact_sales_line` đại diện một dòng hàng trong đơn.
2. **Grain kết quả:** một ô báo cáo là tổng doanh thu của một cửa hàng trong một tuần.
3. **Drill-down:** người dùng từ tuần mở xuống ngày, rồi đến nhóm hàng nếu dữ liệu và phân quyền cho phép.

Lưu ở grain đủ chi tiết cho các câu hỏi đã chốt thường cho phép tổng hợp lên mức cao. Ngược lại, dữ liệu đã tổng hợp quá sớm không thể tự khôi phục chi tiết không còn được lưu. Tuy nhiên, grain chi tiết làm tăng lưu trữ và độ phức tạp, nên phải căn cứ vào các câu hỏi có thật và yêu cầu vận hành.

### 4.2. Không phải chỉ số nào cũng cộng được qua mọi chiều

- **Doanh thu từng dòng** có thể cộng qua sản phẩm và cửa hàng nếu các dòng không trùng, quy tắc tiền tệ/hoàn trả nhất quán và quan hệ chiều đúng.
- **Số đơn duy nhất** có thể tính `COUNT(DISTINCT order_id)` cho từng nhóm, nhưng **không nên cộng** số đơn các nhóm sản phẩm để ra toàn hệ thống: cùng một đơn có thể chứa nhiều nhóm.
- **Tỷ lệ** như `doanh_thu / mục_tiêu` phải tính lại từ **tử số và mẫu số đã tổng hợp cùng kỳ**, không lấy trung bình đơn giản các tỷ lệ cửa hàng.
- **Ảnh chụp tồn kho cuối ngày** không thể cộng dồn qua nhiều ngày để thành “tồn kho tháng”; phải lấy ảnh chụp phù hợp (ví dụ cuối tháng) hoặc dùng phép tính thời gian được định nghĩa rõ.

Chính vì vậy, khi thu thập yêu cầu phải ghi đồng thời **grain của nguồn, grain của bảng phân tích, grain của màn hình và quy tắc tổng hợp cho từng KPI**.

## 5. Ví dụ: đặc tả báo cáo doanh thu theo vùng, kênh và nhóm hàng

Đây là **dữ liệu minh họa giả định** của một doanh nghiệp bán lẻ, không phải dữ liệu thật. Trưởng vùng muốn xem doanh thu thuần theo ngày, cửa hàng, kênh và nhóm sản phẩm, so sánh các nhóm trong tháng 11/2026. Quy ước kinh doanh được xác nhận như sau:

- **Phạm vi:** đơn thuộc hai cửa hàng `HN1` và `HCM1`, phát sinh từ 00:00 ngày 01/11 đến trước 00:00 ngày 01/12/2026 theo múi giờ Việt Nam; gồm kênh `POS` và `ONLINE`.
- **Điều kiện:** chỉ đơn có `order_status = COMPLETED` tạo doanh thu; đơn `CANCELLED` loại khỏi các chỉ số doanh thu và số đơn hoàn tất.
- **Chỉ số:** `doanh_thu_thuan_vnd = SUM(tien_ban_chua_vat - tien_hoan_chua_vat)` trên các dòng hợp lệ; tiền hoàn được phân bổ về dòng và **ngày bán gốc**, dù sự kiện hoàn phát sinh sau đó. Không tính phí giao hàng.
- **Chiều:** ngày bán, cửa hàng, vùng hiệu lực tại ngày bán, nhóm sản phẩm và kênh. Kênh trực tuyến được ghi theo cửa hàng chịu trách nhiệm đơn theo quy tắc nghiệp vụ đã thống nhất.
- **Grain phân tích:** một dòng bán trong một đơn, khóa `order_item_id`; các sự kiện hoàn tiền được tổng hợp theo `order_item_id` trước khi nối.

### 5.1. Dữ liệu kiểm thử tối giản

Giả sử dữ liệu đã được làm sạch thành các dòng sau (mọi số tiền đều là VND, chưa gồm VAT):

| `order_id` / `order_item_id` | Ngày bán | Cửa hàng | Kênh | Nhóm hàng | Tiền bán | Tiền hoàn | Trạng thái |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| SO-201 / L01 | 02/11 | HN1 | POS | Phụ kiện | 400.000 | 0 | COMPLETED |
| SO-202 / L02 | 02/11 | HCM1 | ONLINE | Điện tử | 700.000 | 100.000 | COMPLETED |
| SO-202 / L03 | 02/11 | HCM1 | ONLINE | Phụ kiện | 150.000 | 0 | COMPLETED |
| SO-203 / L04 | 03/11 | HN1 | POS | Phụ kiện | 200.000 | 0 | CANCELLED |

Đơn `SO-202` có hai dòng: đó là **hai dòng bán**, nhưng chỉ **một đơn**. `L04` thuộc đơn bị hủy, không góp doanh thu. Tiền hoàn 100.000 VND của `L02` đã được xác định ở mức dòng bán để khi phân tích nhóm hàng không phân bổ sai sang sản phẩm khác.

Tổng doanh thu thuần theo dữ liệu mẫu:

| Chiều nhóm | Giá trị | Doanh thu thuần |
| --- | --- | ---: |
| Cửa hàng | HN1 | 400.000 |
| Cửa hàng | HCM1 | 750.000 |
| Nhóm hàng | Phụ kiện | 550.000 |
| Nhóm hàng | Điện tử | 600.000 |
| Toàn phạm vi | Tất cả | **1.150.000** |

Có **2 đơn hoàn tất** (`SO-201`, `SO-202`) và **3 dòng bán hoàn tất** (`L01`, `L02`, `L03`). Nếu đếm ba dòng là ba đơn, KPI số đơn sẽ sai. Nếu cộng nguyên tiền đơn `SO-202` cho cả hai dòng hàng, KPI doanh thu theo sản phẩm sẽ bị phóng đại.

### 5.2. Thiết kế dữ liệu để thực hiện đặc tả

```mermaid
flowchart LR
    Q["Yêu cầu: doanh thu theo ngày, cửa hàng, kênh, nhóm hàng"] --> S["Chốt phạm vi, trạng thái, ngày bán, công thức"]
    S --> I["POS/đơn hàng, dòng hàng, sự kiện hoàn"]
    I --> V["Chuẩn hóa khóa và tổng hợp hoàn theo order_item_id"]
    V --> F["fact_sales_line: 1 dòng / order_item_id"]
    D1["dim_date"] --> F
    D2["dim_store và lịch sử vùng"] --> F
    D3["dim_product"] --> F
    D4["dim_channel"] --> F
    F --> K["Measure chuẩn hóa và quy tắc phân quyền"]
    K --> R["Bảng tính / Dashboard BI"]
```

Một truy vấn minh họa trên **bảng dòng bán đã tích hợp tiền hoàn** có thể là:

```sql
SELECT
    order_date,
    store_id,
    channel,
    product_group,
    SUM(sale_amount_excl_vat - COALESCE(return_amount_excl_vat, 0))
        AS net_revenue_vnd,
    COUNT(DISTINCT order_id) AS completed_orders
FROM fact_sales_line
WHERE order_status = 'COMPLETED'
  AND order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
  AND store_id IN ('HN1', 'HCM1')
  AND channel IN ('POS', 'ONLINE')
GROUP BY order_date, store_id, channel, product_group
ORDER BY order_date, store_id, channel, product_group;
```

Truy vấn giả định `fact_sales_line` có **một dòng duy nhất cho mỗi `order_item_id`**, `order_date` đã quy về ngày Việt Nam, và bảng đã có nhóm sản phẩm đúng theo kỳ hiệu lực. Cú pháp `DATE` có thể cần điều chỉnh theo hệ quản trị dữ liệu. Cột `completed_orders` được tính đúng trong **mỗi nhóm trả về**, nhưng cộng các nhóm lên mức toàn hệ thống có thể đếm trùng đơn chứa nhiều nhóm hàng; KPI tổng số đơn cần tính lại `COUNT(DISTINCT order_id)` tại phạm vi tổng tương ứng.

Trong Excel, có thể nhập dữ liệu sạch vào Power Query, xây bảng dữ liệu và PivotTable theo cửa hàng/nhóm hàng. Trong Power BI, Tableau hoặc Looker, có thể dùng mô hình quan hệ và measure đã chuẩn hóa để người dùng đổi chiều phân tích. Dù dùng công cụ nào, **định nghĩa phạm vi và grain phải giữ nguyên**.

### 5.3. Khi cần ghép chỉ tiêu kế hoạch

Giả sử kế hoạch doanh thu do phòng kinh doanh nhập ở grain **một cửa hàng–một tháng**, còn doanh thu thực tế nằm ở grain **một dòng hàng**. Nối trực tiếp chỉ tiêu tháng vào từng dòng bán rồi `SUM(target_amount)` sẽ nhân chỉ tiêu theo số dòng hàng.

Giải pháp là giữ riêng `fact_sales_line` và `fact_store_month_target`, thống nhất khóa cửa hàng–tháng, rồi tổng hợp doanh thu thực tế lên đúng cửa hàng–tháng trước khi so sánh. Nếu muốn mục tiêu **theo ngày, kênh hoặc nhóm hàng**, phải có quy tắc phân bổ được phê duyệt hoặc dữ liệu mục tiêu tương ứng; không tự chia đều rồi trình bày như số liệu thực tế.

## 6. Biến kết quả khảo sát thành đặc tả yêu cầu báo cáo

Một tài liệu **reporting requirements** hữu ích nên được viết để cả người làm kinh doanh, người mô hình hóa dữ liệu và người kiểm thử đều có thể đối chiếu. Có thể dùng mẫu rút gọn sau:

| Trường đặc tả | Ví dụ ghi nhận |
| --- | --- |
| Tên báo cáo và quyết định hỗ trợ | Doanh thu thuần theo vùng/kênh/nhóm hàng; phát hiện vùng giảm để điều chỉnh bán hàng |
| Người dùng và quyền xem | Trưởng vùng; chỉ xem cửa hàng thuộc vùng được phân quyền |
| Nguồn dữ liệu | POS: đơn/dòng bán; hệ thống hoàn: hoàn theo dòng; ERP: danh mục cửa hàng và vùng; danh mục sản phẩm |
| Phạm vi và điều kiện loại trừ | Việt Nam, tháng 11/2026, `COMPLETED`, không tính đơn hủy, không gồm VAT/phí giao hàng |
| Định nghĩa và đơn vị KPI | Doanh thu thuần VND = tiền bán chưa VAT – tiền hoàn chưa VAT theo ngày đơn gốc |
| Chiều và phân cấp | Thời gian `tháng → ngày`; vùng `vùng → cửa hàng`; nhóm sản phẩm; kênh |
| Grain và khóa | Fact một dòng hàng/`order_item_id`; dimension nối qua khóa ổn định |
| Điều chỉnh/lịch sử | Hoàn cập nhật vào ngày bán gốc; vùng tính theo hiệu lực lịch sử |
| Cập nhật và độ trễ | Hoàn tất nạp/kiểm tra trước 07:30 để công bố lúc 08:00; hiển thị mốc cập nhật |
| Nghiệm thu | Không trùng khóa dòng bán; đối soát tổng theo nguồn; đếm đơn duy nhất; kiểm tra quyền vùng |
| Ngoài phạm vi | Chưa phân tích lợi nhuận, chi phí quảng cáo và dự báo nhu cầu |
| Phê duyệt/chịu trách nhiệm | Chủ sở hữu KPI: kinh doanh; dữ liệu nguồn: bộ phận vận hành; triển khai/giám sát: nhóm BI |

Trong buổi lấy yêu cầu, nên hỏi bằng ví dụ đầu ra: **“Nếu lọc nhóm hàng Phụ kiện của ngày 02/11, bạn mong nhìn thấy con số nào và phải kiểm tra nó ở nguồn nào?”** Cách hỏi này giúp tìm ra bất đồng về công thức, trạng thái và grain trước khi triển khai.

### 6.1. Checklist nghiệm thu bắt buộc

| Kiểm tra | Cách xác nhận |
| --- | --- |
| Phạm vi | Bản ghi ngoài tháng, ngoài đơn vị/kênh được xác định không xuất hiện trong số liệu |
| Định nghĩa tiền | Đơn hủy không tạo doanh thu; hoàn trừ đúng dòng và kỳ; thống nhất VAT và tiền tệ |
| Grain | `order_item_id` duy nhất; mỗi chiều nối nhiều–một tại kỳ hiệu lực, không làm nhân dòng |
| Tổng hợp | Tổng theo cửa hàng = tổng theo nhóm hàng = tổng toàn phạm vi ở cùng bộ lọc, nếu chiều phân nhóm là đầy đủ và loại trừ lẫn nhau |
| Chỉ số không cộng trực tiếp | Số đơn dùng distinct; tỷ lệ tính từ tổng tử/mẫu thay vì cộng/trung bình sai |
| Tính đầy đủ | Theo dõi dòng thiếu khóa chiều, trạng thái lạ, dữ liệu đến muộn và số dòng tải mỗi lần |
| Độ mới | Có mốc tải thành công; cảnh báo khi vượt thời hạn công bố |
| Phân quyền | Người dùng thử nghiệm chỉ truy cập dữ liệu mình được phép xem |

**Lưu ý:** Không đặt “tổng theo mọi chiều phải bằng nhau” một cách mù quáng. Chỉ kiểm tra tương đương khi cùng phạm vi lọc, không mất dòng vì thiếu khóa, và mỗi bản ghi thuộc đúng một nhóm trong chiều được kiểm tra. Với dimension nhiều giá trị (ví dụ một đơn có nhiều mã chiến dịch), tổng theo chiến dịch có thể lặp đóng góp nếu chưa có quy tắc phân bổ.

## 7. Quy trình thực hiện khi nhận một yêu cầu mới

```mermaid
flowchart TD
    A["Ghi quyết định kinh doanh và người sử dụng"] --> B["Chốt KPI, đơn vị và phạm vi bao gồm/loại trừ"]
    B --> C["Liệt kê chiều, bộ lọc, phân cấp, đường đi drill-down"]
    C --> D["Chọn grain nhỏ nhất cần cho câu hỏi đã xác nhận"]
    D --> E["Đối chiếu nguồn, khóa, lịch sử, chính sách dữ liệu thiếu"]
    E --> F["Thử dữ liệu mẫu và phép tính tay"]
    F --> G{"Số liệu và ngữ nghĩa đã được xác nhận?"}
    G -->|Chưa| B
    G -->|Rồi| H["Chốt đặc tả, quyền xem, lịch cập nhật, tiêu chí nghiệm thu"]
```

Đầu ra của bước này có thể là một trang đặc tả, một bảng mapping trường nguồn và vài trường hợp kiểm thử mẫu. Với hệ thống có nhiều nguồn, cần thêm danh mục KPI và mô tả lineage để truy ra mọi giá trị trên dashboard. Một công cụ BI không giải quyết được sự thiếu rõ ràng của phạm vi, chiều hoặc grain; chúng phải được quyết định ở bước lấy yêu cầu.

## 8. Bài thực hành và tự đối chiếu

**Tình huống:** Doanh nghiệp có đơn bán ở POS, mã sản phẩm thuộc nhiều nhóm hàng và bảng mục tiêu doanh thu theo **cửa hàng–tháng** trong Excel. Trưởng vùng muốn xem mỗi sáng lúc 08:00: doanh thu thuần hôm qua theo cửa hàng, so sánh với tháng trước và xác định nhóm hàng kéo kết quả đi xuống. Một số đơn nhiều dòng hàng, có đơn bị hủy, có khoản hoàn tiền được ghi nhận sau ngày bán.

Hãy hoàn thành năm nhiệm vụ:

1. Viết một đoạn **phạm vi** nêu rõ thời kỳ, đơn vị tiền tệ, kênh, trạng thái được tính/loại, VAT và cách xử lý khoản hoàn đến muộn.
2. Lập danh sách **chiều phân tích** và phân cấp thời gian/địa điểm; nêu chiều nào bắt buộc và chiều nào chỉ thêm khi có dữ liệu đáng tin cậy.
3. Chọn **grain** cho dữ liệu doanh thu và cho bảng mục tiêu; nêu khóa nhận dạng từng dòng.
4. Mô tả cách tính **doanh thu thuần**, **số đơn hoàn tất** và **tỷ lệ đạt mục tiêu** mà không đếm trùng hay nhân chỉ tiêu kế hoạch.
5. Viết ít nhất bốn **kiểm tra nghiệm thu** trước khi phát hành báo cáo.

**Tự đối chiếu sau khi làm:** Một phương án phù hợp sẽ giữ doanh thu ở grain **dòng hàng trong đơn**, mục tiêu ở grain **cửa hàng–tháng**, tổng hợp về cùng cửa hàng–tháng rồi mới tính tỷ lệ đạt mục tiêu. Muốn phân tích hôm qua theo nhóm hàng cần biết tiền bán và tiền hoàn ở mức dòng hàng; số đơn phải đếm distinct `order_id`. Phạm vi phải nói rõ ngày bán hay ngày thanh toán, quy tắc hoàn tiền và khoảng thời gian so sánh. Kiểm tra cần bao gồm khóa duy nhất, nối chiều không nhân bản ghi, đối soát tổng và cập nhật trước giờ họp. Nếu dữ liệu nguồn không cung cấp dòng hoàn hoặc vùng lịch sử, phải ghi nhận giới hạn đó và xin quyết định nghiệp vụ, không tự suy ra.

**Ghi nhớ:** Một báo cáo BI đáng tin cậy bắt đầu bằng ba câu chính xác: **đếm những bản ghi nào, phân tích theo chiều nào và một dòng dữ liệu đại diện cho điều gì**. Khi ba câu đã được chốt, việc chọn mô hình dữ liệu, công thức, bộ lọc và công cụ dashboard mới có cơ sở kiểm chứng.
