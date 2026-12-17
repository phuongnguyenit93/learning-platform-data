# Xây dựng từ điển dữ liệu và mô tả ý nghĩa nghiệp vụ của trường

Trong **Business Intelligence (BI)**, cùng một cột dữ liệu có thể được dùng để lọc bảng Excel, tính KPI trên Power BI, tạo biểu đồ trong Tableau hoặc xây mô hình trên Looker. Nếu các nhóm hiểu khác nhau về ý nghĩa của cột, báo cáo dễ sai dù công thức và truy vấn đều chạy thành công.

**Từ điển dữ liệu (data dictionary)** là tài liệu mô tả có cấu trúc về bảng, trường và quy tắc sử dụng dữ liệu. Một từ điển hữu ích không chỉ ghi tên cột và kiểu dữ liệu mà còn trả lời: **trường đại diện cho điều gì trong nghiệp vụ, được ghi nhận khi nào, có đơn vị gì, hợp lệ trong điều kiện nào, lấy từ đâu và ai chịu trách nhiệm xác nhận?**

Bài này trình bày cách xây dựng từ điển dữ liệu cho một hệ thống báo cáo phục vụ quyết định kinh doanh, từ phân tích nhu cầu đến ghi metadata, kiểm tra trên dữ liệu mẫu, thống nhất định nghĩa và duy trì tài liệu khi nguồn hoặc KPI thay đổi.

## 1. Vì sao BI cần từ điển dữ liệu?

Hãy xem một trường tên là **amount** trong bảng đơn hàng. Người dùng có thể hiểu nó là:

- Tổng tiền trước chiết khấu;
- Tiền khách thực trả sau chiết khấu;
- Tiền đã gồm thuế và phí vận chuyển;
- Doanh thu đã trừ hàng hoàn;
- Số tiền theo VND hoặc theo tiền tệ của từng giao dịch.

Chỉ biết **amount: DECIMAL(18,0)** không đủ để tính doanh thu. Người xây dashboard phải biết công thức, phạm vi giao dịch, đơn vị, thời điểm ghi nhận và cách xử lý đơn hủy/hoàn. Những nội dung này phải được viết rõ để nhiều người có thể dùng chung một định nghĩa.

Một từ điển được quản trị tốt giúp:

1. **Thống nhất cách hiểu:** bộ phận bán hàng, tài chính, vận hành và BI dùng cùng ý nghĩa nghiệp vụ.
2. **Thiết kế mô hình đúng:** xác định khóa liên kết, mức chi tiết của bản ghi (*grain*), quan hệ và các phép tổng hợp hợp lệ.
3. **Kiểm tra chất lượng:** từ các quy tắc trong từ điển có thể xây điều kiện kiểm tra dữ liệu trống, trùng, sai phạm vi hoặc sai công thức.
4. **Giải thích báo cáo:** truy ngược chỉ số đến bảng và trường nguồn, biết khi nào giá trị được cập nhật.
5. **Giảm lệ thuộc vào một cá nhân:** người mới có thể hiểu dữ liệu, tác động của thay đổi và giới hạn sử dụng mà không phải hỏi từng tác giả báo cáo.
6. **Quản trị truy cập:** xác định trường nào chứa dữ liệu cá nhân, nhạy cảm hoặc chỉ dành cho một nhóm quyền.

Từ điển là **tài liệu vận hành**, không phải danh sách tên cột để lưu một lần rồi bỏ quên.

## 2. Phân biệt các loại tài liệu liên quan

| Tài liệu | Tập trung mô tả | Ví dụ |
|---|---|---|
| **Từ điển dữ liệu (data dictionary)** | Bảng và trường cụ thể, kiểu dữ liệu, ý nghĩa, quy tắc, nguồn, cách sử dụng | quantity là số sản phẩm của một dòng bán đã thanh toán |
| **Thuật ngữ nghiệp vụ (business glossary)** | Khái niệm chung mà tổ chức dùng trong trao đổi, không phụ thuộc cột nào | “Khách hàng hoạt động”, “Đơn hoàn”, “Ngày kinh doanh” |
| **Danh mục KPI / metric catalog** | Công thức chỉ số, phạm vi, cách tổng hợp và người phê duyệt | Doanh thu bán sau chiết khấu = tổng giá trị dòng bán hợp lệ |
| **Ánh xạ nguồn–đích (data mapping)** | Trường nguồn biến đổi thế nào để đến bảng/trường đích | POS.LineTotal → fact_sales_line.sale_value_vnd |
| **Dòng chảy dữ liệu (lineage)** | Dữ liệu đi qua những nguồn, bước biến đổi và báo cáo nào | POS → staging → fact_sales_line → KPI doanh thu → dashboard |

Các tài liệu liên hệ với nhau: từ điển nên **dẫn chiếu** đến định nghĩa thuật ngữ, KPI và nguồn gốc tương ứng. Không nên viết ba công thức “doanh thu thuần” khác nhau trong ba tài liệu rồi để chúng mâu thuẫn.

### Phân biệt tên trường với ý nghĩa nghiệp vụ

Tên **created_at** chỉ gợi ý “thời điểm tạo” nhưng chưa nói rõ tạo **bản ghi kỹ thuật**, **đơn hàng**, **hóa đơn** hay **giao dịch thanh toán**. Mô tả nghiệp vụ phải nêu sự kiện tạo ra thời gian đó. Tương tự, tên **customer_id** chưa chứng minh đây là mã khách hàng dùng chung giữa CRM và POS, hay chỉ là mã riêng từng nguồn.

Một định nghĩa đủ tốt thường trả lời được sáu câu hỏi:

- **Đối tượng:** trường mô tả thực thể hoặc sự kiện nào?
- **Grain:** một dòng của bảng đại diện cho một đơn, một dòng sản phẩm, một giao dịch thanh toán hay một ngày?
- **Thời điểm:** thời gian gắn với sự kiện nào; múi giờ và quy tắc cắt ngày là gì?
- **Giá trị và đơn vị:** số lượng/tiền tệ/tỷ lệ, phạm vi giá trị, ý nghĩa số 0 và NULL?
- **Điều kiện:** những trạng thái hoặc trường hợp nào được tính; xử lý hoàn, hủy và dữ liệu đến muộn thế nào?
- **Trách nhiệm:** ai duyệt định nghĩa và nguồn nào là nơi ghi nhận có thẩm quyền?

## 3. Cấu trúc tối thiểu của một từ điển dữ liệu

Từ điển nên có hai cấp: **cấp bảng/dataset** và **cấp trường/column**. Nếu chỉ mô tả từng cột mà thiếu grain của bảng, rất dễ tính sai khi nối hoặc cộng gộp.

### 3.1. Metadata cấp bảng

| Thuộc tính | Cần ghi rõ |
|---|---|
| Tên bảng và tên nghiệp vụ | Ví dụ fact_sales_line — dòng bán hàng phục vụ phân tích |
| Mục đích sử dụng | Phục vụ chỉ số doanh thu theo ngày, cửa hàng, sản phẩm |
| Hạt dữ liệu (*grain*) | Một bản ghi tương ứng với **một dòng sản phẩm trong một đơn bán** |
| Nguồn và bộ phận chịu trách nhiệm | Hệ thống POS/đơn hàng; chủ nghiệp vụ bán hàng; đội dữ liệu quản lý pipeline |
| Khóa định danh | Ví dụ cặp order_id + line_no là duy nhất trong phạm vi nguồn đã chuẩn hóa |
| Phạm vi dữ liệu | Bán hàng hợp lệ, lịch sử bao phủ, khu vực/cửa hàng, các loại giao dịch được loại trừ |
| Quy tắc nạp/cập nhật | Theo lịch hoặc tăng dần; mốc dữ liệu cuối cùng; cơ chế sửa dữ liệu muộn |
| Quan hệ | product_id → danh mục sản phẩm; store_id → danh mục cửa hàng |
| Mức phân loại dữ liệu | Nội bộ, giới hạn hoặc chứa dữ liệu cá nhân; quyền truy cập |
| Chủ sở hữu và phiên bản | Người duyệt, người bảo trì, ngày hiệu lực, lịch sử sửa đổi |

**Grain phải được viết trước công thức KPI.** Ví dụ một đơn có ba sản phẩm sẽ tạo ba dòng ở bảng dòng bán; muốn biết số đơn phải đếm mã đơn duy nhất trong phạm vi phù hợp, không đếm số dòng.

### 3.2. Metadata cấp trường

| Nhóm | Các nội dung quan trọng |
|---|---|
| **Định danh** | Tên trường vật lý, tên hiển thị, tên nghiệp vụ, bảng chứa |
| **Kỹ thuật** | Kiểu dữ liệu, độ dài/độ chính xác, có được NULL không, khóa hoặc tham chiếu |
| **Nghiệp vụ** | Định nghĩa bằng ngôn ngữ dễ hiểu, thời điểm ghi nhận, sự kiện hoặc đối tượng liên quan |
| **Quy tắc giá trị** | Miền giá trị, đơn vị, tiền tệ, dấu âm/dương, quy tắc làm tròn, ý nghĩa NULL và 0 |
| **Nguồn và biến đổi** | Hệ thống/cột nguồn, công thức chuyển đổi, quy tắc ánh xạ mã |
| **Chất lượng** | Điều kiện hợp lệ, tính duy nhất, tính đầy đủ, kiểm tra đối soát |
| **Sử dụng** | Có thể nhóm/lọc/cộng/tính trung bình không; giới hạn sử dụng và KPI liên quan |
| **Quản trị** | Chủ sở hữu, người phê duyệt, mức nhạy cảm, phiên bản/ngày cập nhật |

Không phải mọi trường đều cần một đoạn mô tả dài. Nhưng trường dùng để tính KPI quan trọng, khóa liên kết, thời gian và dữ liệu nhạy cảm cần được mô tả đủ chi tiết để người khác triển khai nhất quán.

## 4. Ví dụ xuyên suốt: báo cáo doanh thu cửa hàng

Một doanh nghiệp bán lẻ muốn theo dõi **giá trị bán sau chiết khấu theo ngày kinh doanh và nhóm sản phẩm**. Hệ thống ghi nhận đơn trong POS; danh mục sản phẩm và cửa hàng cung cấp thuộc tính để phân tích.

Để dễ tính, giả định tất cả số tiền trong ví dụ là **VND, chưa gồm thuế và phí vận chuyển**. Bảng phân tích **fact_sales_line** chứa những dòng bán đủ điều kiện theo quy tắc “đã thanh toán”, mỗi dòng bán gắn với một sản phẩm. Khoản hoàn trả được ghi trong luồng sự kiện/bảng hoàn riêng và không tự làm giảm giá trị của các dòng bán đã phát sinh.

### Dữ liệu minh họa

| order_id | line_no | sold_at_utc | product_id | store_id | quantity | unit_price_vnd | discount_vnd | sale_value_vnd |
|---|---:|---|---|---|---:|---:|---:|---:|
| B1001 | 1 | 2026-11-05 17:30:00Z | SP01 | CH01 | 2 | 150.000 | 20.000 | 280.000 |
| B1002 | 1 | 2026-11-06 02:10:00Z | SP02 | CH01 | 1 | 400.000 | 0 | 400.000 |

Danh mục sản phẩm có **SP01 = Bình nước, nhóm Phụ kiện** và **SP02 = Áo khoác, nhóm Thời trang**.

Quy tắc được thống nhất:

- **Giá trị bán dòng** = quantity × unit_price_vnd − discount_vnd.
- Với B1001: 2 × 150.000 − 20.000 = **280.000 VND**.
- Với B1002: 1 × 400.000 − 0 = **400.000 VND**.
- **Tổng giá trị bán sau chiết khấu** của hai dòng = **680.000 VND**.
- Số **đơn bán** = **2**, dù số dòng và số đơn chỉ tình cờ cùng bằng 2 trong ví dụ này.
- Ngày kinh doanh được xác định bằng cách chuyển **thời điểm bán UTC sang Asia/Ho_Chi_Minh** rồi lấy phần ngày; cả hai giao dịch trên thuộc **06/11/2026** theo giờ Việt Nam.

Nếu một khách hoàn một bình nước của đơn B1001 và hệ thống hoàn **140.000 VND** vào **07/11/2026**, có thể định nghĩa thêm **giá trị bán ròng sau hoàn trong khoảng 06–07/11** = 680.000 − 140.000 = **540.000 VND** theo giả định ghi nhận hoàn vào ngày phát sinh. Không được tự coi trường sale_value_vnd đã bao gồm hoàn tiền; đây là hai luồng sự kiện và hai định nghĩa chỉ số khác nhau. Quy tắc chính thức có thể khác tùy nghiệp vụ/kế toán.

### 4.1. Từ điển cấp bảng cho ví dụ

| Mục | Đặc tả |
|---|---|
| Dataset | fact_sales_line |
| Tên nghiệp vụ | Dòng bán hàng đã thanh toán |
| Grain | Một dòng sản phẩm của một đơn bán hợp lệ |
| Khóa duy nhất | (source_system, order_id, line_no); nếu order_id chỉ duy nhất trong từng hệ thống |
| Nguồn | POS, hệ thống đơn hàng; trường được chuẩn hóa sau nạp |
| Phạm vi | Dòng bán đã thanh toán; loại bản nháp, đơn hủy trước thanh toán và bản ghi thử nghiệm |
| Sự kiện thời gian | sold_at_utc là lúc thanh toán được xác nhận theo định nghĩa nguồn đã thống nhất |
| Cách xử lý hoàn | Theo bảng/sự kiện hoàn riêng, có tham chiếu dòng bán gốc |
| Đơn vị tiền | VND, giá trị không gồm thuế và phí vận chuyển trong ví dụ |
| Cập nhật | Theo lịch pipeline được phê duyệt; công bố mốc cập nhật và cách xử lý sự kiện muộn |
| Người phê duyệt | Chủ nghiệp vụ bán hàng xác nhận định nghĩa; người quản trị dữ liệu xác nhận ánh xạ |

**Lưu ý khóa:** Nếu chắc chắn order_id là duy nhất trên toàn bộ hệ thống, cặp (order_id, line_no) có thể đủ. Trong trường hợp nhập dữ liệu từ nhiều POS, nên tính đến **source_system** để tránh các mã đơn trùng giữa nguồn. Tên và kiểu khóa phải theo thiết kế thực tế, không suy từ tên trường.

### 4.2. Từ điển cấp trường cho ví dụ

| Trường vật lý | Kiểu / NULL | Ý nghĩa nghiệp vụ | Quy tắc và ví dụ |
|---|---|---|---|
| source_system | VARCHAR(30) / Không | Hệ thống phát sinh dòng bán | Ví dụ POS_STORE; kết hợp vào khóa khi cần |
| order_id | VARCHAR(30) / Không | Mã đơn bán do hệ thống nguồn cấp | B1001; có thể xuất hiện ở nhiều dòng của một đơn |
| line_no | INTEGER / Không | Số thứ tự dòng sản phẩm trong một đơn | Số nguyên dương; duy nhất trong phạm vi đơn |
| sold_at_utc | TIMESTAMP / Không | Thời điểm hệ thống xác nhận thanh toán theo quy tắc đã chốt | Lưu chuẩn UTC, ví dụ 2026-11-05 17:30:00Z |
| business_date | DATE / Không | Ngày dùng để nhóm doanh thu theo giờ Việt Nam | Chuyển sold_at_utc sang Asia/Ho_Chi_Minh rồi lấy ngày; B1001 → 06/11/2026 |
| product_id | VARCHAR(30) / Không | Mã sản phẩm tại dòng bán | SP01; đối chiếu được với danh mục sản phẩm |
| store_id | VARCHAR(30) / Không | Mã cửa hàng ghi nhận giao dịch | CH01; liên kết với danh mục cửa hàng |
| quantity | INTEGER / Không | Số đơn vị sản phẩm được bán trên dòng | > 0; B1001 có 2 bình nước |
| unit_price_vnd | DECIMAL(18,0) / Không | Đơn giá một sản phẩm tại lúc bán, trước chiết khấu dòng | ≥ 0; chưa gồm thuế và phí; B1001: 150.000 |
| discount_vnd | DECIMAL(18,0) / Không | Tổng chiết khấu áp cho dòng bán | Từ 0 đến quantity × unit_price_vnd; B1001: 20.000 |
| sale_value_vnd | DECIMAL(18,0) / Không | Giá trị bán của dòng sau chiết khấu | quantity × unit_price_vnd − discount_vnd; B1001: 280.000 |

Giả định kiểu INTEGER cho quantity chỉ phù hợp với hàng hóa bán theo **đơn vị nguyên** trong ví dụ. Nếu có sản phẩm cân theo kg hoặc bán lẻ theo mét, cần chuyển quantity thành số thập phân có độ chính xác phù hợp và bổ sung **unit_of_measure**, quy tắc quy đổi đơn vị trước khi cộng số lượng.

**Ý nghĩa NULL cần mô tả riêng:** Với bảng đã chuẩn hóa này, các trường cốt lõi được yêu cầu **không NULL**. Nếu nguồn chưa có mã sản phẩm hoặc đơn giá, pipeline phải ghi nhận lỗi/quy tắc xử lý; không tự thay NULL bằng 0 hoặc mã giả mà không được nghiệp vụ chấp thuận. **0 VND chiết khấu** có nghĩa là không giảm giá; **NULL chiết khấu** có thể nghĩa là chưa biết hoặc thiếu dữ liệu và không tương đương 0.

## 5. Cách viết mô tả nghiệp vụ cho từng trường

Định nghĩa tốt cần **cụ thể, tự kiểm chứng và không vòng lặp**. Tránh kiểu “order_date: ngày của đơn hàng” vì không biết là ngày tạo, ngày thanh toán, ngày giao hay ngày ghi nhận doanh thu.

### Mẫu mô tả chi tiết

~~~yaml
field_name: sale_value_vnd
business_name: Giá trị bán dòng sau chiết khấu
dataset: fact_sales_line
data_type: DECIMAL(18,0)
nullable: false
business_definition: >
  Giá trị của một dòng sản phẩm thuộc đơn bán đã thanh toán,
  tính từ số lượng nhân đơn giá tại thời điểm bán trừ tổng
  chiết khấu phân bổ cho dòng; chưa bao gồm thuế và phí vận chuyển.
grain: Một dòng sản phẩm của một đơn bán hợp lệ
unit: VND
formula: quantity * unit_price_vnd - discount_vnd
valid_range: Lớn hơn hoặc bằng 0 theo quy tắc ví dụ
exclusions: Không bao gồm giá trị hoàn tiền và dòng đơn hủy trước thanh toán
source: POS -> staging -> fact_sales_line
quality_rule: Khớp công thức; không NULL
aggregation: Có thể SUM trên các dòng hợp lệ, tránh nhân bản do JOIN
business_owner: Bộ phận kinh doanh
~~~

Đây là **mẫu minh họa nội dung từ điển**, không phải cấu trúc bắt buộc của bất kỳ công cụ BI nào. Trong hệ thống thật, nên bổ sung mã thuật ngữ/KPI, tên người phê duyệt cụ thể, liên kết nguồn, phiên bản và ngày có hiệu lực.

### Ví dụ về định nghĩa kém và định nghĩa đạt

| Trường | Mô tả mơ hồ | Mô tả có thể dùng để triển khai |
|---|---|---|
| sold_at_utc | Ngày đơn hàng | Thời điểm nguồn xác nhận đơn đã thanh toán, lưu UTC; không phải ngày tạo đơn |
| business_date | Ngày giao dịch | Ngày địa phương Asia/Ho_Chi_Minh tính từ sold_at_utc; dùng để nhóm báo cáo doanh thu |
| quantity | Số lượng | Số đơn vị bán trên một dòng sản phẩm, là số nguyên > 0; không bao gồm đơn vị hoàn |
| discount_vnd | Giảm giá | Tổng số VND giảm trực tiếp hoặc được phân bổ cho dòng, chưa vượt giá trị trước chiết khấu |
| product_id | Mã sản phẩm | Khóa nhận diện sản phẩm trong hệ thống đã chuẩn hóa; cách ánh xạ từ POS sang danh mục được quản trị |
| sale_value_vnd | Thành tiền | quantity × unit_price_vnd − discount_vnd; chưa gồm thuế/phí, chưa trừ hàng hoàn |

Khi không thể xác minh một giả định với người sở hữu nghiệp vụ, ghi **“chưa xác nhận”** cùng câu hỏi cần giải đáp. Không biến suy đoán thành định nghĩa chính thức.

## 6. Đặt quy ước tên, đơn vị và kiểu dữ liệu

Quy ước giúp đọc hiểu nhanh, nhưng **tên cột không thay thế định nghĩa**.

### 6.1. Đặt tên trường

Một bộ quy ước mẫu:

- Dùng chữ thường và dấu gạch dưới: **order_id**, **sold_at_utc**, **unit_price_vnd**.
- Phân biệt rõ loại thời gian: **created_at_utc**, **paid_at_utc**, **shipped_at_utc**; không gộp thành **date**.
- Nếu nhiều đồng tiền có thể xuất hiện, ghi **amount_original**, **currency_code**, **amount_vnd** và quy tắc quy đổi thay vì dùng một tên amount mơ hồ.
- Với cờ logic, dùng tên trả lời được có/không: **is_test_order**, **is_active**; xác định ý nghĩa NULL nếu có.
- Với tỷ lệ, ghi rõ đơn vị: **discount_rate** là số từ 0 đến 1 hay **discount_pct** là số từ 0 đến 100. Tên phải đi kèm quy tắc được phê duyệt.

Không buộc đổi mọi tên trường nguồn. Có thể giữ nguyên trường vật lý của nguồn và chuẩn hóa tên ở **staging/mart hoặc semantic model**, miễn có bảng ánh xạ.

### 6.2. Đơn vị đo và cách tổng hợp

| Loại dữ liệu | Cần mô tả thêm |
|---|---|
| Tiền | Mã tiền tệ, gồm/chưa gồm thuế, tỷ giá và thời điểm quy đổi, quy tắc làm tròn |
| Số lượng | Đơn vị chiếc, kg, hộp, mét; quy tắc chuyển đổi; số âm có ý nghĩa gì |
| Tỷ lệ | Tử số, mẫu số, phạm vi lọc, cách hiển thị và cách tính tổng |
| Thời gian | UTC hay múi giờ địa phương, sự kiện gốc, độ chính xác, ngày kinh doanh |
| Trạng thái | Danh sách mã hợp lệ, thời điểm trạng thái có hiệu lực, cách xử lý chuyển trạng thái |
| Mã định danh | Phạm vi duy nhất, khả năng bị tái sử dụng, khóa liên kết và chính sách hợp nhất |

**Không cộng trực tiếp các tỷ lệ phần trăm.** Ví dụ cửa hàng A có 1/10 đơn hoàn = 10%, cửa hàng B có 9/90 đơn hoàn = 10% thì tỷ lệ chung = (1+9)/(10+90) = **10%**, không phải 20%. Nếu hai cửa hàng có quy mô khác nhau và tỷ lệ khác nhau, tính tỷ lệ chung từ **tổng tử số và tổng mẫu số**, không mặc định lấy trung bình đơn giản. Đây là quy tắc nên lưu trong danh mục KPI liên kết với từ điển.

### 6.3. NULL, rỗng và 0

Cần mô tả ba trạng thái khác nhau:

- **NULL:** giá trị không tồn tại, không biết hoặc chưa áp dụng; phải xác định ngữ nghĩa cụ thể.
- **Chuỗi rỗng:** nguồn có gửi trường dạng chuỗi nhưng không có nội dung; có thể cần chuẩn hóa thành NULL nếu được chấp thuận.
- **0:** giá trị số bằng không và thường mang ý nghĩa nghiệp vụ thực, ví dụ chiết khấu bằng 0 VND.

Ví dụ với **discount_vnd**, hệ thống chỉ được thay giá trị thiếu bằng 0 nếu chính sách nguồn xác nhận giá trị thiếu tương đương “không có chiết khấu”. Nếu không, phải đưa vào kiểm tra hoặc danh sách ngoại lệ.

## 7. Liên kết dữ liệu chủ, mã trạng thái và lịch sử

Trường **product_id** trong fact không tự nói sản phẩm thuộc nhóm nào. Cần liên kết tới bảng danh mục/dimension đã chuẩn hóa. Từ điển phải ghi:

- Khóa sản phẩm có duy nhất ở bảng danh mục không?
- Nếu nguồn A dùng SP01 và nguồn B dùng P-001 cho cùng một sản phẩm, bảng nào lưu ánh xạ?
- Nếu không tra được mã sản phẩm, dòng doanh thu bị loại, gắn nhóm “Chưa xác định” hay báo lỗi?
- Khi danh mục đổi nhóm hàng, báo cáo lịch sử dùng **nhóm tại thời điểm bán** hay **nhóm hiện hành**?

Ví dụ ngày 01/12/2026, SP01 chuyển từ nhóm **Phụ kiện** sang **Đồ gia dụng**. Muốn phân tích tháng 11 theo nhóm tại thời điểm bán, cần dimension có thời gian hiệu lực (chẳng hạn SCD Type 2) hoặc snapshot nhóm lúc bán. Nếu doanh nghiệp chủ đích phân loại lại toàn bộ lịch sử theo nhóm mới, tài liệu phải nói rõ. Tên trường chung chung **category** sẽ không truyền tải lựa chọn này.

Với **trạng thái đơn**, phải ghi định nghĩa từng giá trị như CREATED, PAID, CANCELLED, REFUNDED, thời điểm và hệ thống phát sinh. Một đơn có thể chuyển từ PAID sang REFUNDED; nếu chỉ lấy trạng thái *hiện tại* để lọc doanh thu của kỳ quá khứ, báo cáo có thể sai. Từ điển và KPI cần thống nhất dùng sự kiện bán/hoàn theo thời điểm hay trạng thái chụp tại một mốc.

Các danh mục mã tiền tệ, trạng thái, quốc gia là **dữ liệu tham chiếu**; tên khách hàng và sản phẩm thường là **dữ liệu chủ**; hai nhóm này đều cần mô tả ý nghĩa và quy tắc liên kết, nhưng không được đồng nhất với dữ liệu giao dịch.

## 8. Từ từ điển dữ liệu đến kiểm tra chất lượng

Từ điển có ích khi mỗi quy tắc quan trọng tạo ra phép kiểm tra thực tế. Ví dụ với bảng minh họa:

| Quy tắc được ghi trong từ điển | Phép kiểm tra |
|---|---|
| (source_system, order_id, line_no) là duy nhất | Không có nhóm khóa xuất hiện từ hai lần trở lên |
| quantity > 0 | Không có dòng bán quantity bằng 0, âm hoặc NULL |
| discount_vnd trong khoảng cho phép | Không âm, không vượt quantity × unit_price_vnd |
| sale_value_vnd theo công thức thống nhất | Giá trị lưu bằng quantity × unit_price_vnd − discount_vnd |
| product_id phải tra được danh mục | Không có khóa lạ chưa xử lý bằng quy tắc được duyệt |
| business_date theo giờ Việt Nam | Đối chiếu chuyển đổi từ sold_at_utc trên tập mẫu, nhất là gần nửa đêm |
| Tổng tiền phục vụ báo cáo phải đối soát | Tổng tại mart khớp tổng từ nguồn trong cùng kỳ, trạng thái, định nghĩa |

Ví dụ SQL phát hiện khóa dòng bán trùng:

~~~sql
SELECT
    source_system,
    order_id,
    line_no,
    COUNT(*) AS record_count
FROM fact_sales_line
GROUP BY source_system, order_id, line_no
HAVING COUNT(*) > 1;
~~~

Và kiểm tra giá trị dòng không khớp công thức:

~~~sql
SELECT
    source_system,
    order_id,
    line_no,
    quantity,
    unit_price_vnd,
    discount_vnd,
    sale_value_vnd
FROM fact_sales_line
WHERE quantity IS NULL
   OR unit_price_vnd IS NULL
   OR discount_vnd IS NULL
   OR sale_value_vnd IS NULL
   OR quantity <= 0
   OR unit_price_vnd < 0
   OR discount_vnd < 0
   OR discount_vnd > quantity * unit_price_vnd
   OR sale_value_vnd <> quantity * unit_price_vnd - discount_vnd;
~~~

Các truy vấn minh họa giả định số tiền dùng kiểu thập phân chính xác, không phải số thực dấu chấm động. Nếu thực tế dùng tỷ giá, phân bổ chiết khấu hoặc làm tròn đến đơn vị khác, điều kiện so sánh phải tuân theo **quy tắc làm tròn đã công bố**.

**Không chỉ kiểm tra hợp lệ từng dòng.** Cần thêm đối soát tổng hợp theo kỳ/cửa hàng, độ đầy đủ của nguồn, dữ liệu về trễ và kết quả sau khi JOIN. Một phép nối một-nhiều sai có thể làm tổng tiền tăng gấp đôi dù mỗi dòng gốc hoàn toàn hợp lệ.

## 9. Quy trình xây dựng và duy trì từ điển

### Bước 1 — Chốt phạm vi từ câu hỏi báo cáo

Bắt đầu từ câu hỏi người dùng cần trả lời: doanh thu theo ngày/cửa hàng, tồn kho theo kho, tỷ lệ hoàn theo nhóm sản phẩm, v.v. Xác định báo cáo ưu tiên, bảng và trường thật sự dùng trong KPI. Ghi người sử dụng, người sở hữu chỉ số và mục đích quyết định.

### Bước 2 — Khảo sát nguồn và cấu trúc hiện có

Thu thập schema do chủ nguồn cung cấp, tên trường, kiểu dữ liệu, khóa, một số bản ghi mẫu được phép sử dụng và tài liệu nghiệp vụ hiện hành. Kiểm tra những trường tên giống nhau nhưng khác ngữ nghĩa; có thể có nhiều timestamp hoặc nhiều dạng “thành tiền”.

### Bước 3 — Xác định grain, khóa, quan hệ

Viết rõ một bản ghi đại diện cho điều gì, khóa duy nhất gồm các cột nào, bảng nào là fact/dimension, quan hệ một-một, một-nhiều hoặc nhiều-nhiều. Với nguồn nhiều hệ thống, xác định phạm vi mã và bảng ánh xạ.

### Bước 4 — Soạn mô tả nghiệp vụ cho trường quan trọng

Ưu tiên các cột phục vụ KPI, số tiền, số lượng, trạng thái, thời điểm, khóa liên kết và dữ liệu nhạy cảm. Dùng ngôn ngữ đơn nghĩa; thêm ví dụ hợp lệ, ngoại lệ và câu hỏi chưa xác nhận. Thể hiện cả cách trường **không nên được sử dụng** nếu dễ gây hiểu nhầm.

### Bước 5 — Kiểm chứng với nguồn và số liệu

Cùng chủ nguồn chọn vài giao dịch có thể truy vết; tính bằng tay số tiền, số lượng và ngày kinh doanh rồi so với dữ liệu. Kiểm tra trường hợp biên: đơn có nhiều dòng, hoàn một phần, trạng thái đổi, giá bằng 0, mã thiếu, phát sinh gần nửa đêm.

### Bước 6 — Phê duyệt, liên kết và công bố

Chủ nghiệp vụ xác nhận **ý nghĩa và quy tắc chỉ số**; chủ hệ thống nguồn xác nhận **cách dữ liệu hình thành**; đội BI xác nhận **ánh xạ, mô hình và điều kiện kiểm thử**. Cung cấp cùng từ điển một nơi truy cập thống nhất và liên kết tới báo cáo/dashboard liên quan.

### Bước 7 — Quản lý thay đổi

Mỗi thay đổi trường cần ghi: **trường nào đổi, lý do, ảnh hưởng lên công thức và báo cáo, thời điểm có hiệu lực, người phê duyệt, phiên bản và kế hoạch cập nhật**. Nếu thay đổi nghĩa của trường tiền hoặc cách phân loại sản phẩm, đánh giá lại dữ liệu lịch sử và so sánh xu hướng trước khi phát hành.

### Mẫu nhật ký thay đổi

| Phiên bản | Ngày hiệu lực | Thay đổi | Ảnh hưởng | Người duyệt |
|---|---|---|---|---|
| 1.0 | 06/11/2026 | Khởi tạo định nghĩa fact_sales_line | Công bố KPI giá trị bán sau chiết khấu | Chủ nghiệp vụ bán hàng |
| 1.1 (minh họa) | 01/12/2026 | Bổ sung cách xử lý nhóm sản phẩm lịch sử | Cần kiểm tra biểu đồ doanh thu theo nhóm | Chủ nghiệp vụ và quản trị dữ liệu |

Các bản ghi trên chỉ minh họa định dạng, không mô tả thay đổi có thật của một hệ thống cụ thể.

## 10. Tổ chức từ điển trong công cụ BI

Có thể duy trì từ điển bằng bảng tính, hệ thống catalog hoặc metadata trong mô hình BI; lựa chọn phụ thuộc quy mô và khả năng quản trị. Dù dùng công cụ nào, hãy bảo đảm có **một nơi kiểm soát phiên bản và phê duyệt định nghĩa**, rồi đồng bộ tên hiển thị và mô tả tới nơi người dùng làm báo cáo.

### Trong Excel

Một bảng từ điển có thể gồm các cột:

~~~text
dataset | field_name | business_name | business_definition
data_type | nullable | grain | unit | valid_values
source_field | transformation | quality_rule
business_owner | steward | classification | updated_at | version
~~~

Dùng một dòng cho một trường, bộ lọc để tra cứu theo bảng/chủ sở hữu và trang riêng cho glossary/KPI. Power Query có thể xử lý ánh xạ nguồn và kiểm tra dữ liệu theo quy tắc đã ghi; bảng tính không nên trở thành nơi thay đổi định nghĩa mà thiếu phê duyệt.

### Trong Power BI, Tableau hoặc Looker

- **Power BI:** dùng tên hiển thị, mô tả trường, quan hệ bảng và định nghĩa measure nhất quán với từ điển; ghi rõ các cột kỹ thuật nên ẩn với người làm báo cáo.
- **Tableau:** mô tả nguồn/trường và công thức tính toán theo định nghĩa được duyệt; kiểm tra mối quan hệ dữ liệu trước khi cộng gộp.
- **Looker:** chuyển quy ước nghiệp vụ vào cấu trúc semantic và metric được quản trị, như dimension, measure, mô tả, điều kiện lọc và quan hệ join.

Một mô tả được viết ở dashboard đơn lẻ không đảm bảo các dashboard khác cùng hiểu như vậy. Mọi sự sửa đổi định nghĩa phải được đưa trở lại từ điển và cơ chế quản trị chung.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách tránh |
|---|---|---|
| Chỉ liệt kê tên trường và kiểu dữ liệu | Người dùng tự đoán nghiệp vụ, KPI lệch nhau | Viết rõ sự kiện, phạm vi, đơn vị, ngoại lệ và chủ sở hữu |
| Không ghi grain | Đếm số dòng thành số đơn, nối bảng làm nhân doanh thu | Xác định grain cấp bảng và khóa duy nhất trước khi làm measure |
| Gọi mọi trường tiền là amount | Trộn tổng trước/sau chiết khấu, thuế, phí, hoàn | Gắn tên cụ thể và công thức/đơn vị |
| Không phân biệt 0 và NULL | Tính sai mức giảm giá, tỷ lệ, dữ liệu thiếu | Mô tả ngữ nghĩa NULL, kiểm tra tại bước nạp |
| Bỏ qua múi giờ | Báo cáo sai ngày, nhất là giao dịch gần nửa đêm | Lưu thời điểm gốc, định nghĩa ngày nghiệp vụ theo múi giờ |
| Nối vào danh mục sản phẩm hiện tại cho mọi kỳ | Lịch sử nhóm hàng thay đổi âm thầm | Thống nhất dùng nhóm hiện tại hay nhóm tại thời điểm bán |
| Không ghi nguồn/chủ sở hữu | Không biết hỏi ai khi giá trị sai | Lưu nguồn, người duyệt, người quản trị, liên kết lineage |
| Từ điển không có phiên bản | Thay đổi cột nhưng dashboard vẫn tính theo logic cũ | Quản lý thay đổi và kiểm tra tác động trước khi cập nhật |

## 12. Thực hành tự kiểm tra

### Bài 1 — Viết định nghĩa trường

Một bảng từ hệ thống đơn hàng có ba cột **order_date**, **total_amount**, **status**. Hệ thống dùng để tính doanh thu ngày, nhưng chưa có tài liệu.

Hãy viết ít nhất **sáu câu hỏi xác minh nghiệp vụ** cần hỏi trước khi sử dụng ba trường. Nêu thêm vì sao tên cột không đủ để xác định giá trị doanh thu.

### Bài 2 — Kiểm tra trường theo dữ liệu mẫu

Với hai dòng ở mục 4, giả định fact chỉ gồm các dòng bán hợp lệ và không tính hoàn vào sale_value_vnd:

1. Tính sale_value_vnd cho từng dòng và tổng giá trị bán.
2. Chuyển sold_at_utc của B1001 sang giờ Việt Nam và xác định business_date.
3. Nếu mã B1001 gồm hai dòng sản phẩm thay vì một dòng, việc đếm COUNT(*) làm “số đơn” có còn đúng không?
4. Nếu discount_vnd của một dòng là NULL, có được mặc định là 0 không? Vì sao?

### Bài 3 — Soạn một mục từ điển

Chủ báo cáo yêu cầu chỉ số “doanh thu theo nhóm hàng tháng 11”. Ngày 01/12, SP01 được đổi nhóm. Hãy ghi mục từ điển tối thiểu cho trường **product_category_at_sale**: ý nghĩa, nguồn/quan hệ, quy tắc lịch sử, xử lý thiếu mã và người chịu trách nhiệm phê duyệt. Giải thích vì sao trường **category_current** không thay thế được trong trường hợp báo cáo theo nhóm tại thời điểm bán.

### Gợi ý đối chiếu

**Bài 1:** Cần hỏi order_date là thời điểm tạo, thanh toán hay giao hàng; dùng múi giờ nào; total_amount trước hay sau chiết khấu; đã gồm thuế/phí chưa; có trừ hoàn chưa; đơn vị tiền tệ; status có những giá trị nào; trạng thái nào được tính; trạng thái được chụp tại mốc nào; ai xác nhận quy tắc doanh thu. Chỉ tên trường không trả lời được những câu hỏi đó.

**Bài 2:** B1001 = 2 × 150.000 − 20.000 = **280.000 VND**; B1002 = 1 × 400.000 = **400.000 VND**; tổng = **680.000 VND**. B1001 phát sinh lúc **00:30 ngày 06/11/2026** ở Việt Nam. Khi một đơn có hai dòng, COUNT(*) đếm **dòng bán** chứ không đếm số **đơn**; phải đếm mã đơn duy nhất trong phạm vi khóa nguồn. NULL chiết khấu chỉ được đổi thành 0 khi có quy tắc nguồn đã xác nhận; nếu không phải xử lý ngoại lệ.

**Bài 3:** product_category_at_sale là nhóm sản phẩm có hiệu lực tại lúc phát sinh dòng bán, được ánh xạ từ product_id đến phiên bản danh mục tương ứng với sold_at_utc; khi mã không tra được, ghi ngoại lệ hoặc nhãn được phép bởi chính sách thay vì tự suy nhóm. Chủ nghiệp vụ sản phẩm/kinh doanh duyệt cách phân loại và đội dữ liệu quản lý phiên bản, phép nối. category_current chỉ là nhóm **ở thời điểm hiện tại**, có thể làm thay đổi doanh thu lịch sử giữa các nhóm khi danh mục được sửa.

**Ghi nhớ:** Từ điển dữ liệu hữu ích cho BI phải liên kết **tên và cấu trúc trường** với **nghĩa nghiệp vụ, grain, đơn vị, quy tắc tính, thời điểm, nguồn, kiểm tra chất lượng và người chịu trách nhiệm**. Khi các yếu tố này được ghi rõ và cập nhật có kiểm soát, việc lập mô hình, đối soát và xuất bản báo cáo trong Excel, Power BI, Tableau hay Looker sẽ nhất quán và dễ kiểm chứng hơn.
