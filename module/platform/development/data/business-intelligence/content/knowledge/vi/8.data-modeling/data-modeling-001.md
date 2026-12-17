# Xác định quy trình nghiệp vụ và mức chi tiết của bảng sự kiện

> **Chương:** Mô hình dữ liệu  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định **quy trình nghiệp vụ (business process)** được một báo cáo BI đo lường, thay vì chỉ lựa chọn các bảng dữ liệu có sẵn.
- Viết phát biểu **mức chi tiết (grain)** chính xác cho một bảng sự kiện: **một dòng đại diện cho điều gì**.
- Phân biệt mức dòng đơn hàng, đơn hàng, giao dịch thanh toán, sự kiện trạng thái và ảnh chụp tồn kho theo kỳ.
- Chọn khóa định danh, chiều phân tích (dimension) và chỉ tiêu (fact/measure) phù hợp với grain đã chốt.
- Phát hiện lỗi **nhân bản số liệu do join**, đếm trùng đơn và cộng những chỉ số không có tính cộng gộp.
- Lập đặc tả, kiểm thử và đối soát grain trước khi triển khai mô hình báo cáo trên Excel, Power BI, Tableau hoặc Looker.

## 2. Quy trình nghiệp vụ và bảng sự kiện là gì?

**Quy trình nghiệp vụ** là một hoạt động hoặc chuỗi hoạt động tạo ra sự kiện, giao dịch hay trạng thái mà doanh nghiệp cần đo lường. Ví dụ: khách đặt hàng, cửa hàng hoàn tất bán hàng, kho xuất hàng, khách thanh toán, kho chốt tồn cuối ngày.

**Bảng sự kiện (fact table)** lưu các quan sát đo được theo một quy trình nghiệp vụ đã xác định. Tùy loại fact table, mỗi dòng có thể đại diện cho **một sự kiện**, **một trạng thái tại một thời điểm**, hoặc **một đối tượng đang đi qua các mốc của quy trình**.

Các bảng chiều (dimension) cung cấp ngữ cảnh để trả lời câu hỏi “theo ai, ở đâu, khi nào, sản phẩm gì, kênh nào”. Fact thường lưu **khóa liên kết chiều** và **giá trị đo lường**, còn dimension lưu mô tả có thể dùng để lọc, nhóm và giải thích.

Ví dụ lãnh đạo hỏi: “Doanh thu thuần theo sản phẩm và cửa hàng là bao nhiêu?”. Trước khi tạo biểu đồ, cần làm rõ:

1. Đang đo **đơn được tạo**, **đơn hoàn tất**, **hóa đơn đã phát hành** hay **tiền đã thu**?
2. Một dòng của dữ liệu báo cáo sẽ là **một đơn** hay **một dòng hàng trong đơn**?
3. Doanh thu thuần được ghi nhận khi nào, có bao gồm giảm giá, hoàn trả hoặc hủy đơn không?
4. Có cần xem theo **sản phẩm** không? Nếu có, dữ liệu cấp đơn hàng tổng hợp thường không đủ để phân bổ đúng cho từng sản phẩm.

**Grain là cam kết thiết kế nền tảng:** mỗi dòng trong fact table phải cùng diễn tả **một loại đơn vị quan sát**. Nếu không xác định rõ grain, công thức KPI dù viết đúng cú pháp vẫn có thể cho số sai.

## 3. Tách các quy trình nghiệp vụ trước khi mô hình hóa

Cùng một đơn hàng có thể xuất hiện trong nhiều quy trình. Bảng sau minh họa các câu hỏi khác nhau:

| Quy trình | Sự kiện hoặc trạng thái được đo | KPI điển hình | Thời điểm nghiệp vụ thường xem xét |
|---|---|---|---|
| **Đặt hàng** | Khách tạo đơn | Số đơn mới, giá trị đặt hàng | Thời điểm tạo đơn |
| **Hoàn tất bán hàng** | Giao dịch bán được xác nhận hoàn tất | Số lượng bán, doanh thu bán hàng theo định nghĩa quản trị | Thời điểm hoàn tất |
| **Thanh toán** | Phát sinh giao dịch thu/hoàn tiền | Số giao dịch thanh toán, tiền thu thực tế | Thời điểm giao dịch thanh toán |
| **Giao hàng** | Kiện hàng được giao hoặc chuyển trạng thái | Số kiện đã giao, thời gian giao | Thời điểm sự kiện vận chuyển |
| **Tồn kho** | Số lượng hàng đang có tại một mốc | Tồn cuối ngày, số ngày tồn | Mốc snapshot đã quy định |
| **Hỗ trợ khách hàng** | Phiếu hỗ trợ được tạo, cập nhật, đóng | Số phiếu mới, thời gian giải quyết | Thời điểm mở/đóng hoặc chuyển trạng thái |

Các KPI này không thay thế nhau. Một đơn có thể được tạo hôm nay, hoàn tất ngày mai, thanh toán hai lần và giao làm nhiều đợt. Nếu gộp các hoạt động vào một fact mà không nêu rõ đơn vị quan sát, việc đếm và tổng hợp rất dễ sai.

### 3.1. Cách chọn quy trình cần mô hình hóa

Bắt đầu từ **quyết định mà người dùng cần đưa ra**, sau đó hỏi:

- Quyết định thuộc giai đoạn nào của hoạt động kinh doanh?
- Sự kiện hoặc trạng thái nào chứng minh quá trình đó đã xảy ra?
- Ai là người sở hữu định nghĩa “hoàn thành”, “hợp lệ”, “đã thanh toán”, “còn tồn”?
- Khi nào số liệu được ghi nhận? Theo nguồn nào và múi giờ nào?
- Người dùng muốn so sánh theo chiều nào: sản phẩm, cửa hàng, khách hàng, nhân viên, chiến dịch, ngày?
- Báo cáo có cần kết hợp nhiều quy trình khác nhau không? Nếu có, điểm nối chung nằm ở chiều nào?

Ví dụ, yêu cầu “đánh giá hiệu quả bán hàng” vẫn rộng. Có thể ưu tiên **quy trình hoàn tất bán hàng** cho doanh thu/số lượng, rồi bổ sung fact thanh toán và fact giao hàng nếu cần phân tích tỷ lệ thu tiền hoặc tốc độ giao hàng.

### 3.2. Cần ghi rõ phạm vi không thuộc quy trình

Nếu fact được đặt tên `fact_sales_line` với ý nghĩa “dòng hàng đã hoàn tất”, cần chỉ rõ **không phải** toàn bộ dòng hàng của đơn mới tạo, không phải mọi sự kiện thanh toán, không phải bản ghi tồn kho. Cách diễn đạt phạm vi giúp người viết measure tránh cộng các giao dịch chưa đáp ứng điều kiện nghiệp vụ.

Ví dụ, **doanh thu bán hàng quản trị** tính theo đơn hoàn tất chưa chắc trùng **doanh thu kế toán**; doanh thu kế toán phải tuân thủ chính sách ghi nhận và quy định liên quan. Đừng đổi tên measure thành “doanh thu kế toán” chỉ vì dữ liệu có một trường tiền.

## 4. Grain: “một dòng” nghĩa là gì?

**Mức chi tiết (grain)** là mô tả chính xác đối tượng mà **mỗi bản ghi của fact table** đại diện.

Một phát biểu grain tốt có thể viết:

> Một dòng của `fact_sales_line` đại diện cho **một dòng hàng duy nhất của một đơn bán đã hoàn tất** trong hệ thống nguồn, được nhận diện bởi **(hệ thống nguồn, mã đơn, số thứ tự dòng hàng)**.

Một phát biểu yếu là “bảng chứa doanh thu theo sản phẩm”, vì chưa biết đó là mỗi dòng giao dịch hay doanh thu đã tổng hợp theo tháng/sản phẩm. Người triển khai sẽ không biết có được phép cộng, đếm hoặc join thế nào.

### 4.1. Những thành phần cần ghi trong phát biểu grain

| Thành phần | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Quy trình** | Dòng này thuộc hoạt động nào? | Hoàn tất bán hàng |
| **Đơn vị quan sát** | Một dòng đại diện cho đối tượng/sự kiện gì? | Một dòng hàng của đơn |
| **Khóa nghiệp vụ** | Điều gì khiến hai dòng khác nhau? | (source_system, order_id, line_no) |
| **Thời điểm liên quan** | Sự kiện thuộc ngày nào? | Ngày đơn hoàn tất theo Asia/Ho_Chi_Minh |
| **Phạm vi hợp lệ** | Điều kiện nào khiến dòng được tính? | Đơn COMPLETED, không bị loại theo quy tắc KPI |
| **Trường hợp biến động** | Nếu sửa/hủy/hoàn hàng thì có thêm dòng hay đổi phiên bản? | Sửa dòng cập nhật trạng thái hiện hành và giữ lịch sử theo chính sách |

Grain không nhất thiết đồng nghĩa “khóa chính là một cột”. Khóa thay thế `sales_line_key` có thể có trong kho dữ liệu, nhưng tổ chức vẫn cần nêu **khóa nghiệp vụ** để phát hiện dữ liệu trùng. Với mã dòng chỉ duy nhất bên trong từng đơn, chỉ dùng `line_no` làm khóa là sai.

### 4.2. Grain chi tiết và grain tổng hợp

| Thiết kế | Grain | Báo cáo có thể trả lời trực tiếp | Rủi ro nếu hiểu sai |
|---|---|---|---|
| **Dòng đơn hàng** | Một dòng hàng trong một đơn | Doanh thu theo sản phẩm, số lượng, danh mục, cửa hàng | Đếm số dòng thành số đơn |
| **Đầu đơn hàng** | Một đơn | Giá trị đơn, số đơn, trạng thái đơn | Không có phân bổ chính xác đến từng sản phẩm |
| **Tổng theo ngày–cửa hàng–sản phẩm** | Một ngày × một cửa hàng × một sản phẩm | Tổng doanh thu/số lượng ở đúng mức tổng hợp | Không thể khôi phục từng đơn hoặc khách nếu đã mất chi tiết |
| **Giao dịch thanh toán** | Một lần thanh toán/hoàn tiền | Tổng tiền thu, số lần thanh toán, phương thức thanh toán | Một đơn có thể có nhiều giao dịch thanh toán |
| **Tồn kho cuối ngày** | Một ngày × cửa hàng × SKU | Tồn kho theo sản phẩm và thời điểm | Cộng số tồn qua nhiều ngày gây sai |
| **Ảnh chụp quy trình đơn** | Một đơn với các mốc đặt, duyệt, giao, hoàn tất | Thời gian từ đặt đến hoàn tất, tình trạng xử lý | Một dòng được cập nhật nhiều lần; không phải từng lần đổi trạng thái |

**Chọn grain thấp nhất phù hợp nhu cầu và khả năng dữ liệu**, không mặc định “càng chi tiết càng tốt”. Dữ liệu chi tiết thường linh hoạt hơn nhưng có thể làm tăng khối lượng, yêu cầu quyền truy cập và độ phức tạp xử lý; nếu nguồn chỉ cung cấp tổng theo ngày, không được tự nhận rằng fact có grain dòng giao dịch.

## 5. Ba loại bảng sự kiện phổ biến

### 5.1. Fact giao dịch (transaction fact)

Một dòng biểu diễn một sự kiện hoặc đơn vị giao dịch cụ thể. Ví dụ:

- Một **dòng hàng bán**.
- Một **giao dịch thanh toán**.
- Một **lần quét hàng qua kho**.

Có thể xuất hiện nhiều dòng cho cùng một đơn hoặc cùng một đối tượng theo thời gian. Các chỉ số như số lượng và giá trị phát sinh thường **có thể cộng** khi không có trùng lặp và được định nghĩa cùng đơn vị.

### 5.2. Fact snapshot định kỳ (periodic snapshot fact)

Một dòng biểu diễn trạng thái của một đối tượng hoặc một tổ hợp chiều **tại mốc chụp định kỳ**. Ví dụ:

> Một dòng là tồn kho cuối ngày của **một SKU tại một cửa hàng**, chụp lúc 23:59:59 theo giờ nghiệp vụ hoặc tại cut-off định nghĩa rõ.

Khi muốn xem tồn kho của cửa hàng hôm 03/11, cộng lượng tồn của các SKU trong **cùng ngày** có thể hợp lệ. Nhưng cộng tồn 03/11 và 04/11 sẽ tính một lượng hàng nhiều lần: tồn kho là **chỉ số bán cộng gộp theo thời gian (semi-additive)**.

Cần quy định có tạo bản ghi cho tổ hợp không có hàng không: “không có dòng” có thể là **chưa có dữ liệu**, không đồng nghĩa **tồn bằng 0**.

### 5.3. Fact snapshot tích lũy (accumulating snapshot fact)

Một dòng biểu diễn **một thực thể đi qua các mốc của một quy trình**, thường cập nhật nhiều lần. Ví dụ:

> Một dòng cho một đơn giao hàng; có thời điểm tạo, duyệt, xuất kho, giao thành công và thời lượng giữa các mốc.

Mỗi khi đơn tiến tới một giai đoạn mới, dòng fact có thể được cập nhật. Grain là **một đơn đi qua quy trình**, không phải “mỗi lần trạng thái thay đổi”. Nếu cần phân tích đầy đủ từng lần đổi trạng thái, nên lưu **fact sự kiện trạng thái** ở mức mỗi lần chuyển trạng thái riêng.

### 5.4. Fact không có chỉ tiêu số (factless fact)

Một fact cũng có thể chỉ ghi **sự kiện hoặc quan hệ** mà không có cột số tiền/số lượng rõ ràng. Ví dụ một dòng là **một lượt nhân viên tham dự buổi đào tạo**; đếm dòng sau khi xác nhận grain chính là số lượt tham dự. Nếu một người có thể điểm danh hai lần, cần xác định đó là hai sự kiện hay bản ghi trùng.

## 6. Quy trình xác định grain từng bước

Có thể triển khai theo trình tự sau, trước khi chọn cấu trúc vật lý:

1. **Chọn quy trình nghiệp vụ.** Ví dụ: bán hàng đã hoàn tất tại cửa hàng; tạm tách khỏi thanh toán và vận chuyển.
2. **Liệt kê câu hỏi/KPI cần trả lời.** Doanh thu thuần theo sản phẩm/cửa hàng/ngày, số lượng bán, số đơn đã hoàn tất.
3. **Xác định sự kiện và hạt dữ liệu nguồn.** Nguồn có bảng đầu đơn và bảng dòng đơn; mỗi đơn có nhiều dòng hàng.
4. **Viết một câu mô tả grain.** “Một dòng fact là một dòng hàng hợp lệ của một đơn đã hoàn tất”.
5. **Chọn khóa định danh bảo đảm duy nhất.** Nếu line_no chỉ duy nhất trong đơn, dùng (source_system, order_id, line_no) để kiểm tra.
6. **Liệt kê dimension ở đúng mức chi tiết.** Ngày hoàn tất, cửa hàng, sản phẩm; khách hàng hoặc kênh nếu có quan hệ rõ ràng.
7. **Liệt kê các fact đo lường.** Số lượng, đơn giá tại giao dịch, giảm giá dòng, doanh thu gộp, doanh thu thuần; làm rõ cột nào có thể tổng hợp bằng SUM.
8. **Kiểm thử tình huống biên.** Đơn nhiều dòng, cập nhật giảm giá, xóa/hủy, đơn một mã ở nhiều nguồn, khoản giảm giá đầu đơn, nguồn đến muộn.
9. **Đối soát với nguồn và người sở hữu nghiệp vụ.** So tổng số tiền, số lượng, số đơn, ngày và phân loại; xác nhận rõ phần chưa hỗ trợ.
10. **Ghi nhận đặc tả được duyệt.** Lưu phiên bản thiết kế, định nghĩa grain, quy tắc chất lượng và tiêu chí chấp nhận để dùng trong Excel/Power BI/Tableau/Looker.

Một quy trình có thể cần **nhiều fact table** nếu có những đơn vị quan sát độc lập. Đừng cố làm “một bảng fact chứa tất cả” khi việc đó tạo ra nhiều quan hệ một–nhiều không kiểm soát.

## 7. Ví dụ xuyên suốt: dữ liệu bán hàng ở mức dòng đơn

### 7.1. Bối cảnh và giả định

Một doanh nghiệp muốn theo dõi **doanh thu thuần từ các đơn đã hoàn tất** theo **ngày, cửa hàng và sản phẩm**. Quy ước:

- Một đơn có thể chứa **nhiều dòng hàng**; một dòng chỉ thuộc một sản phẩm.
- Mỗi dòng có `source_system`, `order_id` và `line_no`; mã đơn trong ví dụ là duy nhất trong POS_A.
- Tất cả đơn mẫu có trạng thái `COMPLETED`; lấy ngày hoàn tất tại múi giờ **Asia/Ho_Chi_Minh** làm ngày báo cáo.
- **Giá trị tiền tính bằng nghìn đồng**; giảm giá trong bảng là **giảm giá riêng cho dòng**, chưa có giảm giá cấp đơn, hoàn hàng, thuế và phí.
- Doanh thu thuần dòng = `quantity × unit_price_kvnd − line_discount_kvnd`.
- Mỗi dòng mô tả một hàng bán hợp lệ trong phiên bản dữ liệu hiện hành, không phải mỗi sự kiện sửa đổi trên nguồn.

**Bảng đầu đơn — `orders_header` (một dòng cho một đơn):**

| order_id | completed_date | store_id | status |
|---|---|---|---|
| O101 | 03/11/2026 | HCM | COMPLETED |
| O102 | 03/11/2026 | HN | COMPLETED |
| O103 | 04/11/2026 | HN | COMPLETED |

**Bảng dòng đơn — `order_lines` (một dòng cho một dòng hàng):**

| order_id | line_no | product_id | quantity | unit_price_kvnd | line_discount_kvnd |
|---|---:|---|---:|---:|---:|
| O101 | 1 | P01 | 2 | 100 | 20 |
| O101 | 2 | P02 | 1 | 200 | 0 |
| O102 | 1 | P01 | 1 | 100 | 10 |
| O103 | 1 | P03 | 3 | 80 | 0 |

Grain của `orders_header` là **một đơn**; grain của `order_lines` là **một dòng hàng trong một đơn**. Nếu đơn cần phân tích theo sản phẩm, bảng fact nên dựa trên dòng đơn sau khi xác nhận quan hệ với đầu đơn.

### 7.2. Xây `fact_sales_line`

Sau khi kết hợp thông tin đầu đơn hợp lệ và dòng hàng theo đúng khóa, fact ở mức dòng có dạng:

| sales_line_key (minh họa) | order_id | line_no | date | store_id | product_id | qty | Gross | Discount | Net |
|---|---|---:|---|---|---|---:|---:|---:|---:|
| SL001 | O101 | 1 | 03/11 | HCM | P01 | 2 | 200 | 20 | 180 |
| SL002 | O101 | 2 | 03/11 | HCM | P02 | 1 | 200 | 0 | 200 |
| SL003 | O102 | 1 | 03/11 | HN | P01 | 1 | 100 | 10 | 90 |
| SL004 | O103 | 1 | 04/11 | HN | P03 | 3 | 240 | 0 | 240 |
| **Tổng** | | | | | | **7** | **740** | **30** | **710** |

Đơn vị Gross, Discount và Net đều là **nghìn đồng**. Các khóa `SL001` đến `SL004` chỉ là **surrogate key minh họa**, không thay thế việc kiểm tra khóa nghiệp vụ (`source_system`, `order_id`, `line_no`).

**Đối soát tổng:**

- Doanh thu gộp: `200 + 200 + 100 + 240 = 740`.
- Giảm giá dòng: `20 + 0 + 10 + 0 = 30`.
- Doanh thu thuần: `740 − 30 = 710`.
- Số lượng bán: `2 + 1 + 1 + 3 = 7`.
- **Số dòng hàng:** 4.
- **Số đơn duy nhất:** 3 (`O101`, `O102`, `O103`).

Số dòng hàng **không phải** số đơn; nếu báo cáo dùng `COUNT(*)` trong fact dòng để đếm đơn, nó sẽ hiển thị **4** thay vì **3**.

### 7.3. Phân tích theo cửa hàng và ngày

| Cửa hàng | Doanh thu gộp | Giảm giá | Doanh thu thuần | Số lượng | Số đơn duy nhất |
|---|---:|---:|---:|---:|---:|
| HCM | 400 | 20 | 380 | 3 | 1 |
| HN | 340 | 10 | 330 | 4 | 2 |
| **Tổng** | **740** | **30** | **710** | **7** | **3** |

| Ngày hoàn tất | Doanh thu thuần (nghìn đồng) | Số đơn duy nhất |
|---|---:|---:|
| 03/11/2026 | 470 | 2 |
| 04/11/2026 | 240 | 1 |
| **Tổng** | **710** | **3** |

Trong **ví dụ này**, mỗi đơn thuộc đúng một cửa hàng và một ngày hoàn tất, nên cộng số đơn giữa hai nhóm cửa hàng hoặc hai ngày không trùng. Nhưng khi phân tích theo **sản phẩm**, đơn O101 có cả P01 và P02:

| Sản phẩm | Doanh thu thuần (nghìn đồng) | Số đơn có sản phẩm đó |
|---|---:|---:|
| P01 | 270 | 2 |
| P02 | 200 | 1 |
| P03 | 240 | 1 |
| **Tổng doanh thu** | **710** | **Không cộng các ô số đơn để ra số đơn toàn công ty** |

Tổng `2 + 1 + 1 = 4` là số lượt **đơn xuất hiện trong từng nhóm sản phẩm**, trong khi số đơn riêng biệt toàn công ty chỉ là **3**. `COUNT(DISTINCT order_id)` phải được tính **trên phạm vi lọc được chọn**, không được cộng đơn giản kết quả distinct của các nhóm giao nhau.

### 7.4. Tại sao số liệu sai nếu join ở hai grain khác nhau?

Giả sử O101 có **hai giao dịch thanh toán** (chẳng hạn thanh toán tách làm hai phần). Bảng `payments` có grain **một giao dịch thanh toán**:

| payment_id | order_id | amount_kvnd |
|---|---|---:|
| PAY01 | O101 | 200 |
| PAY02 | O101 | 180 |
| PAY03 | O102 | 90 |
| PAY04 | O103 | 240 |

Nếu nối trực tiếp `fact_sales_line` với `payments` chỉ bằng `order_id`, hai dòng hàng của O101 sẽ khớp với **hai** dòng thanh toán, tạo **bốn dòng kết quả** cho O101. Khi đó doanh thu dòng của O101 là **380** bị lặp **hai lần**, thành **760**. Tổng toàn bộ bị nâng từ **710 lên 1.090 nghìn đồng**, dù thực tế không có doanh thu mới.

Đây là lỗi **fan-out**: phép join mở rộng số bản ghi vì quan hệ **một–nhiều** ở cả hai phía. Không thể sửa bằng cách “lấy DISTINCT theo số tiền” vì hai dòng hàng hợp lệ có thể có giá trị bằng nhau.

**Thiết kế phù hợp hơn:** giữ `fact_sales_line` và `fact_payment_transaction` riêng, liên kết qua chiều chung hoặc tính trước các chỉ số **ở cùng grain** trước khi ghép kết quả. Nếu báo cáo cần so sánh tiền bán và tiền thanh toán ở cấp đơn, có thể tổng hợp **doanh thu dòng theo order_id** và **tiền thanh toán theo order_id** thành hai bảng tạm có mỗi đơn một dòng rồi mới join. Với fact ở mức sản phẩm, không tự phân bổ tiền thanh toán xuống sản phẩm khi chưa có quy tắc nghiệp vụ.

## 8. Gắn chiều phân tích sau khi đã chốt grain

Mô hình sao (star schema) thường đặt fact ở giữa, nối đến các bảng chiều qua khóa tương ứng.

~~~mermaid
flowchart LR
    D1[dim_date: một dòng mỗi ngày] --> F[fact_sales_line: một dòng mỗi dòng hàng]
    D2[dim_store: một dòng mỗi cửa hàng/phiên bản] --> F
    D3[dim_product: một dòng mỗi sản phẩm/phiên bản] --> F
    D4[dim_customer: một dòng mỗi khách hàng/phiên bản] --> F
~~~

Trong thiết kế thực tế, một số chiều có thể có phiên bản lịch sử theo thời gian. **Bảng chiều phải khớp đúng một bản ghi hợp lệ cho mỗi khóa sự kiện**; nếu một mã sản phẩm nối với hai bản dimension cùng hiệu lực, fact có thể bị nhân đôi. Nếu đang dùng Slowly Changing Dimension (SCD) Type 2, khóa `product_key` trong fact phải trỏ đến **đúng phiên bản** hoặc phép tìm khóa cần áp dụng thời điểm hiệu lực rõ ràng.

### 8.1. Cấu trúc fact đề xuất

| Trường | Vai trò | Ghi chú |
|---|---|---|
| `sales_line_key` | Surrogate key của fact | Khóa kỹ thuật nếu nền tảng cần |
| `source_system`, `order_id`, `line_no` | Khóa nghiệp vụ | Kiểm tra duy nhất, đối soát với nguồn |
| `completed_date_key` | FK đến dim_date | Ngày ghi nhận theo định nghĩa KPI |
| `store_key` | FK đến dim_store | Một cửa hàng hợp lệ cho dòng |
| `product_key` | FK đến dim_product | Một sản phẩm hợp lệ cho dòng |
| `customer_key` | FK đến dim_customer nếu có | Không suy đoán khách nếu nguồn không cung cấp |
| `quantity` | Chỉ tiêu cộng được | Đơn vị hàng bán |
| `gross_amount_kvnd` | Chỉ tiêu cộng được | `quantity × unit_price_kvnd` |
| `line_discount_kvnd` | Chỉ tiêu cộng được | Giảm giá áp dụng riêng dòng |
| `net_amount_kvnd` | Chỉ tiêu cộng được | Gross − Discount trong phạm vi ví dụ |
| `source_updated_at` / `loaded_at` | Metadata đồng bộ | Theo dõi bản sửa và dữ liệu đến muộn |

`order_id` trong fact dòng có thể đóng vai trò **degenerate dimension**: mã giao dịch hữu ích để lọc, truy vết và đếm đơn dù không cần tạo dimension đơn riêng chỉ chứa một mã.

### 8.2. Nhiều vai trò thời gian

Một đơn có thể có **ngày tạo**, **ngày thanh toán**, **ngày hoàn tất**, **ngày xuất hóa đơn**. Nếu fact cần nhiều ngày, các khóa như `created_date_key` và `completed_date_key` có thể cùng trỏ đến các vai trò khác nhau của `dim_date`. Phải định nghĩa vai trò nào được dùng mặc định cho từng KPI.

Nếu cần phân tích “thời gian từ tạo đến hoàn tất”, có thể dùng fact cấp đơn hoặc bảng snapshot tích lũy có cả các mốc; không tự khẳng định ngày tạo và ngày hoàn tất là một ngày. Nếu ngày nghiệp vụ có thể đổi do nguồn sửa, cần chính sách cập nhật/recompute đúng những kỳ bị ảnh hưởng.

### 8.3. Sự kiện không có dimension như mong đợi

Ví dụ nguồn thiếu mã sản phẩm hoặc mã cửa hàng chưa ánh xạ. Một số mô hình dùng khóa **Unknown** được quản lý để giữ giao dịch và báo ngoại lệ. Không inner join để giao dịch biến mất âm thầm; phải theo dõi số lượng/giá trị chưa ánh xạ và đối soát tổng trước/sau khi liên kết dimension.

## 9. Cộng được hay không là hệ quả của grain

Không phải cột số nào trong fact cũng được phép `SUM` theo mọi chiều.

| Chỉ số | Tính chất thường gặp | Quy tắc tổng hợp |
|---|---|---|
| **Số lượng dòng bán** | Cộng được (additive) trên fact dòng đã khử trùng | `SUM(quantity)` |
| **Doanh thu gộp/giảm giá/doanh thu thuần dòng** | Cộng được khi cùng đơn vị và không chồng giao dịch | `SUM` theo ngày, sản phẩm, cửa hàng |
| **Số đơn duy nhất từ fact dòng** | Không cộng được qua nhóm sản phẩm giao nhau | `COUNT(DISTINCT order_id)` ở cấp lọc cần xem |
| **Đơn giá** | Không nên SUM thành “tổng giá bán” | Tính đơn giá bình quân có trọng số nếu nghiệp vụ yêu cầu |
| **Biên lợi nhuận, tỷ lệ hoàn tất** | Tỷ lệ không cộng được | Tính lại bằng tử số/mẫu số tổng hợp |
| **Tồn kho cuối ngày** | Cộng được theo SKU/cửa hàng tại một ngày, không cộng qua ngày | Chọn snapshot cuối kỳ hoặc phép đo theo thời điểm |
| **Thời gian xử lý trung bình** | Trung bình không cộng được | Tính lại từ tổng thời lượng / số đối tượng đúng grain |

Ví dụ từ dữ liệu bán hàng, **đơn giá bình quân trên mỗi đơn vị** cho toàn bộ tập không được lấy trung bình đơn giá bốn dòng `(100 + 200 + 100 + 80) / 4 = 120`. Nếu định nghĩa chỉ số là **doanh thu gộp trên mỗi đơn vị đã bán**, đúng bằng `740 / 7 ≈ 105,71` nghìn đồng/đơn vị. Phải nêu rõ dùng gross hay net trong định nghĩa chỉ số trước khi tính.

### 9.1. Cần làm gì với giảm giá cấp đơn?

Giả sử một đơn có **hai dòng**, mỗi dòng giá trị trước giảm giá cấp đơn là **200 nghìn đồng**, và đơn có một khoản giảm giá chung **40 nghìn đồng**. Nếu đưa **40** vào cả hai dòng rồi cộng, báo cáo sẽ trừ thành **80**, sai tổng.

Có hai hướng hợp lệ tùy nhu cầu:

1. **Giữ khoản giảm giá cấp đơn ở fact cấp đơn** và chỉ báo doanh thu dòng trước khoản giảm đó khi phân tích theo sản phẩm; trình bày riêng khoản chưa phân bổ.
2. **Phân bổ khoản giảm giá cấp đơn xuống dòng** theo quy tắc được chủ nghiệp vụ duyệt, ví dụ hai dòng bằng giá trị nên mỗi dòng được phân bổ **20**. Khi đó tổng phân bổ đúng bằng **40**, có thể phân tích net theo sản phẩm và vẫn đối soát được với cấp đơn.

Với tỷ lệ phân bổ gây số thập phân, cần quy tắc **làm tròn và phân phối chênh lệch còn dư** để tổng sau làm tròn khớp giá trị cấp đơn. Không để người viết dashboard tự chọn phương pháp phân bổ khác nhau.

## 10. SQL minh họa: khai báo grain, tổng hợp và kiểm tra

Ví dụ dưới dùng cú pháp **PostgreSQL** và dữ liệu giả lập đúng mục 7. Mã nguồn đã được chuẩn hóa thành một dòng cho một `(source_system, order_id, line_no)`, tất cả giao dịch đều hợp lệ.

~~~sql
WITH fact_sales_line (
    source_system,
    order_id,
    line_no,
    completed_date,
    store_id,
    product_id,
    quantity,
    unit_price_kvnd,
    line_discount_kvnd
) AS (
    VALUES
      ('POS_A', 'O101', 1, DATE '2026-11-03', 'HCM', 'P01', 2, 100, 20),
      ('POS_A', 'O101', 2, DATE '2026-11-03', 'HCM', 'P02', 1, 200,  0),
      ('POS_A', 'O102', 1, DATE '2026-11-03', 'HN',  'P01', 1, 100, 10),
      ('POS_A', 'O103', 1, DATE '2026-11-04', 'HN',  'P03', 3,  80,  0)
)
SELECT
    store_id,
    COUNT(*) AS sales_line_count,
    COUNT(DISTINCT (source_system, order_id)) AS distinct_order_count,
    SUM(quantity) AS units_sold,
    SUM(quantity * unit_price_kvnd) AS gross_kvnd,
    SUM(line_discount_kvnd) AS discount_kvnd,
    SUM(quantity * unit_price_kvnd - line_discount_kvnd) AS net_kvnd
FROM fact_sales_line
GROUP BY store_id
ORDER BY store_id;
~~~

**Kết quả mong đợi:**

| store_id | sales_line_count | distinct_order_count | units_sold | gross_kvnd | discount_kvnd | net_kvnd |
|---|---:|---:|---:|---:|---:|---:|
| HCM | 2 | 1 | 3 | 400 | 20 | 380 |
| HN | 2 | 2 | 4 | 340 | 10 | 330 |

Hàm `COUNT(DISTINCT (source_system, order_id))` minh họa cách đếm khóa ghép trong PostgreSQL. Với các hệ quản trị khác, cú pháp distinct trên nhiều cột có thể khác; không ghép chuỗi thô thiếu dấu phân cách an toàn vì có thể tạo xung đột mã.

### 10.1. Kiểm tra khóa nghiệp vụ bị lặp

Trong bảng đích thực tế, nên kiểm tra:

~~~sql
SELECT
    source_system,
    order_id,
    line_no,
    COUNT(*) AS row_count
FROM fact_sales_line
GROUP BY source_system, order_id, line_no
HAVING COUNT(*) > 1;
~~~

Theo hợp đồng **mỗi dòng nguồn hiện hành chỉ được có một bản trong fact**, kết quả mong đợi là **không có dòng nào**. Nếu bảng lưu lịch sử phiên bản, phải thêm trường/điều kiện phiên bản hoặc current flag thích hợp; áp dụng kiểm tra duy nhất trực tiếp lên mọi dòng lịch sử sẽ cho cảnh báo giả.

### 10.2. Kiểm tra phép join không làm nhân bản fact

Trước và sau khi nối dimension hay một bảng liên quan, so:

- `COUNT(*)` hoặc `COUNT(DISTINCT sales_line_key)`.
- Tổng số lượng, gross, discount và net.
- Số dòng không khớp dimension hoặc khớp nhiều dòng.
- Độ bao phủ các khóa dimension.

Nếu sau khi join dimension sản phẩm có **nhiều dòng hơn fact ban đầu**, phải tìm nguyên nhân trùng khóa/chồng phiên bản dimension; không che lỗi bằng một phép `DISTINCT` ngoài cùng, vì nó có thể loại các giao dịch hợp lệ có nội dung giống nhau.

### 10.3. Các giới hạn khi nguồn thực tế phức tạp hơn

Truy vấn minh họa chưa tự xử lý hoàn tiền, hủy, đơn nhiều tiền tệ, thuế, chênh lệch làm tròn và điều chỉnh lịch sử. Trước triển khai thật, cần thống nhất:

- Sự kiện hoàn trả có được ghi thành **fact trả hàng riêng** hay bản ghi âm trong cùng fact, với khóa phân biệt thế nào?
- Đơn hủy có bị loại khỏi **fact trạng thái hiện hành** hay cần giữ **sự kiện hủy** để đo tỷ lệ hủy?
- Có giữ lịch sử mọi thay đổi hay bảng fact chỉ lưu trạng thái đã xác nhận mới nhất?
- Khi điều chỉnh ngày hoàn tất, mô hình có tái tính cả kỳ cũ và kỳ mới không?
- Nếu giá trị đơn chỉ có ở đầu đơn, liệu có đủ thông tin hợp lệ để phân bổ theo dòng?

Đây là các **quyết định grain và định nghĩa nghiệp vụ**, không thể giải quyết chắc chắn chỉ bằng cách thêm một cột trong SQL.

## 11. Tài liệu đặc tả grain và cách nghiệm thu

### 11.1. Mẫu đặc tả một bảng fact

| Mục | Ví dụ cho `fact_sales_line` |
|---|---|
| **Business process** | Hoàn tất bán hàng tại cửa hàng |
| **Đối tượng được đo** | Một dòng hàng thuộc một đơn đã hoàn tất |
| **Grain** | 1 dòng = 1 (`source_system`, `order_id`, `line_no`) hợp lệ tại phiên bản hiện hành |
| **Khóa nghiệp vụ** | (`source_system`, `order_id`, `line_no`) |
| **Bảng nguồn** | Header đơn, dòng hàng; các thuộc tính nguồn bổ sung theo hợp đồng dữ liệu |
| **Điều kiện được ghi nhận** | Đơn COMPLETED, đủ điều kiện bán hàng quản trị |
| **Ngày nghiệp vụ** | Ngày hoàn tất theo Asia/Ho_Chi_Minh |
| **Chiều phân tích** | Ngày, cửa hàng, sản phẩm; thêm khách hàng/kênh nếu có quan hệ hợp lệ |
| **Fact cộng được** | Quantity, gross, line discount, net |
| **Measure tính lại** | Số đơn duy nhất, giá trị đơn trung bình, tỷ lệ/biên lợi nhuận |
| **Xử lý giảm giá đầu đơn** | Chưa có trong bản mẫu; cần quyết định có phân bổ hay báo riêng |
| **Sửa/xóa/đến muộn** | Upsert đúng phiên bản, tái tính kỳ chịu tác động, lưu mốc báo cáo |
| **Chất lượng tối thiểu** | Không trùng khóa hiện hành; join không nhân dòng; đối soát tổng với nguồn |
| **Chủ sở hữu định nghĩa** | Trưởng bộ phận bán hàng phối hợp bộ phận dữ liệu |
| **Giới hạn phạm vi** | Chưa phải fact thanh toán, fact hàng tồn, doanh thu kế toán |

Mẫu này giúp nhóm phân tích, kỹ sư dữ liệu và người sở hữu nghiệp vụ có cùng cách hiểu trước khi tạo bảng vật lý hoặc semantic model.

### 11.2. Tiêu chí chấp nhận

| Mã | Kiểm tra | Kết quả kỳ vọng |
|---|---|---|
| **AC-01** | Khóa (`source_system`, `order_id`, `line_no`) trên fact hiện hành | Mỗi bộ khóa có đúng một dòng |
| **AC-02** | Đếm dòng và số đơn trên dữ liệu mục 7 | **4 dòng**, **3 đơn** |
| **AC-03** | Tính tổng fact | Gross **740**, discount **30**, net **710** nghìn đồng, quantity **7** |
| **AC-04** | Lọc HCM, HN | Net lần lượt **380** và **330**; tổng **710** |
| **AC-05** | Nhóm ngày hoàn tất | 03/11 net **470**, 04/11 net **240** |
| **AC-06** | Đếm số đơn theo P01, P02, P03 | Từng nhóm **2, 1, 1**; toàn bộ tập vẫn chỉ **3 đơn** |
| **AC-07** | Nối fact dòng với payments có hai giao dịch của O101 | Không chấp nhận báo cáo doanh thu bị nhân thành **1.090**; phải tổng hợp lại ở grain phù hợp |
| **AC-08** | Nối fact với dim_product có khóa bị trùng hoặc thời gian hiệu lực chồng nhau | Phát hiện và xử lý fan-out trước khi công bố |
| **AC-09** | Bản cập nhật/hủy của một dòng đến muộn | Không tạo bản hiện hành trùng; KPI và kỳ liên quan được tái tính, có dấu vết |
| **AC-10** | Thiếu mã dimension | Giao dịch không biến mất âm thầm; có nhãn ngoại lệ và chỉ số độ bao phủ |

Các tiêu chí số học là dành cho **dữ liệu giả lập trong bài**. Khi nghiệm thu trên nguồn thật, phải dùng tập kiểm thử đã được người sở hữu nghiệp vụ duyệt, bao gồm các tình huống ít gặp như đơn có nhiều dòng trùng sản phẩm, mã dòng được tái sử dụng, hoặc giao dịch ở ranh giới ngày.

## 12. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả trong báo cáo | Cách phòng tránh |
|---|---|---|
| **Chọn bảng vật lý trước, chưa chọn quy trình** | Trộn doanh thu đơn, tiền thanh toán và số liệu giao hàng | Bắt đầu từ câu hỏi kinh doanh và sự kiện đo lường |
| **Không viết câu mô tả grain** | Người dùng nhầm một dòng với một đơn | Viết “một dòng = …”, quy định khóa duy nhất |
| **Đếm dòng để đếm đơn** | Đơn nhiều sản phẩm bị đếm nhiều lần | Dùng số mã đơn duy nhất ở phạm vi truy vấn |
| **Join hai fact một–nhiều trực tiếp** | Doanh thu và tiền thanh toán bị nhân bản | Giữ fact riêng, tổng hợp về cùng grain khi cần |
| **Đưa giá trị đầu đơn xuống mọi dòng** | Giảm giá/phí/giá trị đơn bị nhân theo số dòng | Phân bổ có quy tắc hoặc giữ ở fact cấp đơn |
| **Cộng snapshot qua thời gian** | Tồn kho/dư nợ bị tăng ảo | Chọn snapshot cuối kỳ hoặc chỉ số thời điểm thích hợp |
| **Dimension trùng khóa** | Một fact khớp nhiều mô tả và nhân giá trị | Kiểm tra uniqueness và ngày hiệu lực của dimension |
| **Không quản lý sửa/xóa/đến muộn** | Fact hiện hành trùng, thiếu hoặc không khớp kỳ | Khóa/phiên bản, quy trình upsert và đối soát chênh lệch |
| **Dùng tên thay khóa định danh** | Đổi tên gây sai phân loại, mất khả năng truy vết | Dùng khóa chuẩn ổn định và lưu mã nguồn |
| **Tổng hợp quá sớm** | Không thể lọc theo sản phẩm/khách hàng về sau | Kiểm tra nhu cầu chiều phân tích trước khi hạ grain |

## 13. Bài tập vận dụng

Một cửa hàng muốn xem **doanh thu thuần theo sản phẩm và ngày hoàn tất**, đồng thời báo cáo **số đơn riêng biệt**. Dữ liệu giả lập dưới đây là các dòng hàng của đơn đã hoàn tất trong **tháng 11/2026**, theo giờ Việt Nam; một `order_id` có thể xuất hiện ở nhiều dòng. Đơn giá và giảm giá tính bằng **nghìn đồng**, không có hoàn trả, thuế, phí hay giảm giá cấp đơn.

| order_id | line_no | completed_date | product_id | quantity | unit_price_kvnd | line_discount_kvnd |
|---|---:|---|---|---:|---:|---:|
| Q201 | 1 | 05/11/2026 | X | 2 | 50 | 10 |
| Q201 | 2 | 05/11/2026 | Y | 1 | 120 | 0 |
| Q202 | 1 | 06/11/2026 | X | 3 | 50 | 0 |

Giả định tất cả bản ghi đến từ `POS_A` và mỗi bộ (`source_system`, `order_id`, `line_no`) là duy nhất.

**Yêu cầu:**

1. Chỉ ra **business process** và viết câu **grain** đủ chính xác cho fact dùng để phân tích theo sản phẩm.
2. Nêu khóa nghiệp vụ và ba dimension có thể dùng; giải thích vì sao không thể dùng riêng `order_id` làm khóa fact dòng.
3. Tính gross, giảm giá, net, số lượng, **số dòng hàng** và **số đơn** của toàn bộ tập.
4. Tính net theo sản phẩm X và Y; vì sao cộng “số đơn có sản phẩm X” với “số đơn có sản phẩm Y” không ra số đơn toàn cửa hàng?
5. Tính net theo ngày hoàn tất. Nếu một bảng thanh toán có hai giao dịch cho Q201 và được join trực tiếp với fact dòng theo `order_id`, điều gì có thể xảy ra?
6. Trưởng phòng đề nghị thêm “tồn kho cuối mỗi ngày” vào **cùng dòng fact bán hàng**. Hãy cho biết có nên dùng cùng grain không, và đề xuất grain phù hợp cho bảng tồn kho riêng.

### Gợi ý tự đối chiếu

- **Quy trình:** hoàn tất bán hàng; **grain:** một dòng hàng của một đơn đã hoàn tất từ POS_A, định danh bằng (`source_system`, `order_id`, `line_no`).
- **Khóa:** bộ ba trường trên; dimension có thể là ngày hoàn tất, sản phẩm, cửa hàng (nếu nguồn có khóa cửa hàng). `order_id` riêng chỉ duy nhất tại mức đơn.
- **Gross:** `2×50 + 1×120 + 3×50 = 370`; giảm giá **10**; net **360** nghìn đồng; số lượng **6**; **3 dòng**; **2 đơn**.
- **Theo sản phẩm:** X = `(2×50−10) + 3×50 = 240`; Y = `120`. Q201 chứa cả X và Y nên số đơn xuất hiện theo hai sản phẩm là **X: 2**, **Y: 1**; cộng thành 3 không phải 2 đơn riêng biệt của cửa hàng.
- **Theo ngày:** 05/11 net **210**, 06/11 net **150**. Hai giao dịch thanh toán của Q201 có thể khiến các dòng Q201 bị lặp hai lần khi join; không nên cộng doanh thu từ kết quả join trực tiếp.
- **Tồn kho:** snapshot cuối ngày là quy trình và grain khác; có thể dùng **một dòng mỗi (ngày, cửa hàng, SKU)** tại mốc chốt tồn kho, tính tổng theo SKU/cửa hàng của cùng một ngày nhưng không cộng tồn nhiều ngày thành tồn tháng.

## 14. Ghi nhớ

Trước khi mô hình hóa dữ liệu cho BI, hãy xác định **quy trình nào tạo ra số liệu**, sau đó phát biểu **mỗi dòng fact đại diện cho điều gì**. Grain quyết định khóa định danh, chiều phân tích, phép cộng gộp và cách join; sai grain sẽ làm KPI sai dù biểu đồ và công thức có vẻ hợp lệ. Với báo cáo đáng tin cậy trên Excel, Power BI, Tableau hoặc Looker, cần **chốt grain bằng văn bản, kiểm tra khóa duy nhất, bảo đảm quan hệ join không nhân dòng, phân biệt số dòng với số thực thể riêng biệt và đối soát số liệu theo đúng quy trình nghiệp vụ**.
