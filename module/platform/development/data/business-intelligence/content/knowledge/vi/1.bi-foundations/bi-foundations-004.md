# Phân biệt dữ liệu giao dịch, dữ liệu phân tích và dữ liệu chủ

Trong Business Intelligence (BI), ba nhóm dữ liệu này thường cùng xuất hiện trong một báo cáo nhưng đảm nhận **ba vai trò khác nhau**:

- **Dữ liệu giao dịch (transactional data)** ghi lại hoạt động nghiệp vụ đã xảy ra hoặc trạng thái xử lý của hoạt động đó.
- **Dữ liệu chủ (master data)** định danh và mô tả những đối tượng cốt lõi mà nhiều nghiệp vụ cùng sử dụng.
- **Dữ liệu phân tích (analytical data)** được tổ chức, tích hợp và tính toán để trả lời câu hỏi quản trị, theo dõi chỉ số và hỗ trợ ra quyết định.

Phân biệt đúng ba nhóm giúp người xây dựng báo cáo chọn nguồn dữ liệu, xác định mức chi tiết, tránh đếm trùng và thống nhất các chỉ số trong Excel, Power BI, Tableau hoặc Looker.

## 1. Nhìn từ một tình huống kinh doanh

Một nhà bán lẻ muốn xem **doanh thu thuần theo ngày và nhóm hàng**. Để tạo báo cáo, hệ thống cần biết: đã bán hoặc hoàn hàng nào, sản phẩm thuộc nhóm nào, và doanh thu thuần được tính theo quy tắc nào.

### Dữ liệu chủ: “Đó là ai, là gì?”

Danh mục sản phẩm có thể chứa:

| Mã sản phẩm | Tên sản phẩm | Nhóm hàng |
|---|---|---|
| SP01 | Bình nước | Phụ kiện |
| SP02 | Áo khoác | Thời trang |

Danh mục khách hàng có thể chứa các mã KH01, KH02 cùng tên và thông tin liên hệ được quản lý theo quyền truy cập. Mã sản phẩm và mã khách hàng cho phép các giao dịch tham chiếu đến cùng một đối tượng, ngay cả khi tên hiển thị thay đổi.

### Dữ liệu giao dịch: “Đã xảy ra điều gì?”

Giả sử có hai dòng bán hàng đã thanh toán:

| Ngày giao dịch | Mã đơn | Khách hàng | Sản phẩm | Số lượng | Đơn giá (VND) | Chiết khấu (VND) | Giá trị thuần (VND) |
|---|---|---|---|---:|---:|---:|---:|
| 05/11/2026 | B1001 | KH01 | SP01 | 2 | 150.000 | 20.000 | 280.000 |
| 05/11/2026 | B1002 | KH02 | SP02 | 1 | 400.000 | 0 | 400.000 |

Ngày 06/11/2026, khách trả lại **1 bình nước** từ đơn B1001; hệ thống ghi nhận giao dịch hoàn T2001, hoàn **140.000 VND**. Chiết khấu 20.000 VND của đơn B1001 được phân bổ đều cho hai bình nước, nên giá trị thuần một bình là 150.000 − 10.000 = 140.000 VND.

**Giả định để tính toán:** Hai đơn bán đã được thanh toán; khoản hoàn được ghi nhận vào **ngày phát sinh hoàn**; giá trị nêu trên chưa tính thuế, phí vận chuyển và các khoản điều chỉnh khác. Trong hệ thống thực tế, chính sách ghi nhận doanh thu có thể khác và phải được thống nhất trước khi lập báo cáo.

### Dữ liệu phân tích: “Kết quả kinh doanh nói lên điều gì?”

Sau khi kết hợp sự kiện bán/hoàn với danh mục sản phẩm và áp dụng quy tắc ghi nhận ở trên, báo cáo có thể là:

| Ngày | Nhóm hàng | Số lượng thuần | Doanh thu thuần (VND) |
|---|---|---:|---:|
| 05/11/2026 | Phụ kiện | 2 | 280.000 |
| 05/11/2026 | Thời trang | 1 | 400.000 |
| 06/11/2026 | Phụ kiện | -1 | -140.000 |
| **Tổng kỳ** | **Tất cả** | **2** | **540.000** |

Phép đối soát: **280.000 + 400.000 − 140.000 = 540.000 VND**. Có **2 đơn bán**, **1 giao dịch hoàn** và **2 sản phẩm bán ròng** trong kỳ. Không được đếm giao dịch hoàn như một đơn bán mới.

Ví dụ cho thấy danh mục sản phẩm không tự cung cấp doanh thu, giao dịch đơn lẻ chưa phải báo cáo quản trị, còn bảng tổng hợp chỉ đáng tin khi liên kết đúng mã và áp dụng cùng định nghĩa chỉ số.

## 2. Dữ liệu giao dịch (transactional data)

Dữ liệu giao dịch phản ánh **sự kiện hoặc thao tác nghiệp vụ**: đặt hàng, thanh toán, xuất kho, hoàn tiền, đặt lịch, phát hành hóa đơn, ghi nhận công nợ, v.v. “Giao dịch” ở đây không chỉ là giao dịch tiền; nó có thể là một nghiệp vụ làm thay đổi trạng thái hệ thống.

**Đặc trưng thường gặp:**

- Có khóa giao dịch hoặc khóa dòng giao dịch, ví dụ mã đơn B1001 và số dòng 1; có thời gian phát sinh, đối tượng liên quan, số lượng, số tiền, trạng thái.
- **Mức chi tiết (grain)** thường là từng đơn, từng dòng sản phẩm trong đơn, từng khoản thanh toán hoặc từng lần di chuyển hàng tồn. Phải nói rõ một dòng đại diện cho cái gì.
- Hệ thống vận hành thường ưu tiên ghi nhận và tra cứu nhanh, nhất quán khi xử lý nghiệp vụ (**OLTP**). Bản ghi có thể được thêm mới, cập nhật trạng thái hoặc lưu dưới dạng nhật ký sự kiện; không được mặc định mọi dòng đều bất biến.
- Có thể chứa các thuộc tính chụp tại thời điểm giao dịch như đơn giá bán, thuế suất hay địa chỉ giao hàng, vì giá trị lịch sử không nhất thiết giống dữ liệu chủ hiện tại.

Ví dụ: đơn B1001 gồm hai bình nước là **một đơn** nhưng có thể là **một dòng chi tiết đơn** với số lượng 2. Nếu một đơn gồm ba loại hàng, bảng dòng đơn sẽ có ba dòng. Đếm số dòng làm “số đơn hàng” sẽ sai; muốn đếm đơn phải đếm **mã đơn duy nhất** trên tập giao dịch đủ điều kiện.

Các bảng thường gặp: order_header, order_line, payment, invoice, return_line, inventory_movement. Những bảng này là nguồn quan trọng cho BI nhưng truy vấn trực tiếp vào hệ thống vận hành để chạy báo cáo nặng có thể ảnh hưởng hiệu năng và dễ gây sai lệch khi logic kinh doanh chưa được chuẩn hóa.

## 3. Dữ liệu chủ (master data)

Dữ liệu chủ mô tả các **thực thể kinh doanh dùng chung** như khách hàng, sản phẩm, nhà cung cấp, cửa hàng, nhân viên hoặc đơn vị tổ chức. Mục tiêu là có cách nhận diện và mô tả nhất quán để những hệ thống khác nhau hiểu rằng đang nói đến cùng một đối tượng.

Một bản ghi sản phẩm có thể chứa mã SP01, tên Bình nước, nhóm Phụ kiện, đơn vị tính và trạng thái đang kinh doanh. **Giá niêm yết hiện hành** có thể là thuộc tính của dữ liệu chủ tùy thiết kế, nhưng **giá thực bán** của đơn B1001 phải lấy từ giao dịch vì giá có thể thay đổi hoặc được chiết khấu.

**Chất lượng dữ liệu chủ cần được quản trị**, không tự động tốt chỉ vì bảng được đặt tên “master”:

- **Định danh:** mã duy nhất, quy tắc tạo mã, xử lý mã trùng và ánh xạ mã giữa các hệ thống.
- **Thuộc tính chuẩn:** tên, phân loại, đơn vị đo, chủ sở hữu nghiệp vụ và giá trị hợp lệ.
- **Vòng đời:** tạo, phê duyệt, cập nhật, ngừng sử dụng; lưu lịch sử thay đổi khi cần.
- **Phân quyền:** xác định ai được sửa thuộc tính quan trọng, ai được xem thông tin cá nhân.
- **Đối soát liên hệ:** mọi mã sản phẩm/khách hàng dùng trong giao dịch có thể tra được bản ghi tương ứng hoặc được xử lý rõ ràng khi chưa khớp.

Hoạt động quản lý dữ liệu chủ thường gọi là **Master Data Management (MDM)**. MDM có thể hợp nhất bản ghi khách hàng từ CRM và hệ thống bán hàng, loại trùng, chọn nguồn đáng tin cho từng thuộc tính và cấp mã chung.

**Phân biệt với dữ liệu tham chiếu (reference data):** tập mã nhỏ hoặc danh sách giá trị được kiểm soát như mã tiền tệ VND/USD, trạng thái đơn hàng, mã quốc gia thường được xem là dữ liệu tham chiếu. Chúng hỗ trợ chuẩn hóa dữ liệu chủ và giao dịch nhưng không nhất thiết là các thực thể như khách hàng hay sản phẩm.

## 4. Dữ liệu phân tích (analytical data)

Dữ liệu phân tích được thiết kế để **so sánh, tổng hợp, phân đoạn, tìm xu hướng và theo dõi KPI**. Nó thường đến từ nhiều hệ thống và được làm sạch, chuẩn hóa, kết hợp, bổ sung lịch sử hoặc tính toán trước.

Ví dụ: bảng phân tích doanh thu có thể lưu từng sự kiện bán/hoàn ở mức chi tiết, gắn mã sản phẩm và ngày; trên đó công cụ BI tính doanh thu theo ngày, tháng, nhóm hàng hoặc cửa hàng. **Dữ liệu phân tích không bắt buộc là bảng đã cộng gộp**. Một bảng fact lưu chi tiết nhưng đã chuẩn hóa để phục vụ truy vấn phân tích vẫn là một thành phần của mô hình phân tích.

Các thành phần phổ biến:

- **Fact (bảng sự kiện/số đo):** lưu số lượng, doanh thu, chi phí, số lần, cùng các khóa tới chiều phân tích. Ví dụ: fact_sales_event, grain = **một dòng bán hoặc hoàn của một sản phẩm tại một thời điểm**.
- **Dimension (bảng chiều):** cung cấp ngữ cảnh để nhóm/lọc fact, như dim_product, dim_customer, dim_date, dim_store.
- **Semantic model / lớp chỉ số:** định nghĩa KPI dùng chung, quan hệ bảng, quyền truy cập và quy tắc tổng hợp.
- **Dashboard/báo cáo:** biểu diễn chỉ số qua bảng, biểu đồ và bộ lọc để hỗ trợ quyết định.

Kho dữ liệu (data warehouse), data mart và mô hình semantic thường phục vụ truy vấn phân tích (**OLAP**). Tuy nhiên, **OLTP/OLAP mô tả kiểu xử lý và khối lượng công việc**, không phải nhãn thay thế hoàn toàn cho ba nhóm dữ liệu. Một bản sao chi tiết giao dịch trong kho dữ liệu vẫn mang bản chất sự kiện; nó trở thành thành phần phân tích khi được tổ chức, kiểm soát và sử dụng trong mô hình phân tích.

### Từ dữ liệu chủ đến dimension có lịch sử

Dữ liệu chủ và bảng dimension thường có liên hệ nhưng **không phải một**. Dữ liệu chủ có thể giữ tên/nhóm hàng mới nhất; dimension có thể bổ sung thuộc tính phân tích hoặc lưu nhiều phiên bản theo thời gian.

Chẳng hạn ngày 01/12/2026, SP01 được chuyển từ nhóm **Phụ kiện** sang **Đồ gia dụng**. Nếu báo cáo doanh thu tháng 11 ghép với **nhóm hiện tại** mà không có quy tắc lịch sử, doanh thu cũ có thể bị phân loại lại. Nếu doanh nghiệp muốn giữ “nhóm hàng tại thời điểm bán”, dim_product cần có phiên bản hiệu lực theo thời gian (ví dụ Slowly Changing Dimension Type 2) hoặc lưu nhóm tại thời điểm giao dịch. Nếu muốn phân tích lại lịch sử theo phân loại mới nhất thì phải chọn một quy tắc khác và ghi rõ trên báo cáo.

## 5. Bảng so sánh theo mục đích sử dụng

| Tiêu chí | Dữ liệu giao dịch | Dữ liệu phân tích | Dữ liệu chủ |
|---|---|---|---|
| Câu hỏi chính | **Điều gì đã xảy ra?** | **Kết quả, xu hướng và nguyên nhân là gì?** | **Đối tượng đó là ai/cái gì?** |
| Ví dụ | Dòng đơn hàng, thanh toán, hoàn tiền | Fact doanh thu, báo cáo doanh thu ngày, KPI tỷ lệ hoàn | Sản phẩm, khách hàng, cửa hàng |
| Grain thường gặp | Một sự kiện, một dòng nghiệp vụ | Một dòng fact đã quy định grain; hoặc một nhóm theo thời gian/chiều | Một thực thể hoặc một phiên bản của thực thể |
| Thay đổi theo thời gian | Phát sinh thường xuyên; trạng thái có thể cập nhật | Nạp lại theo lịch, tính lại hoặc cập nhật tăng dần | Sửa thuộc tính khi thực thể thay đổi, có thể quản lý phiên bản |
| Trọng tâm chất lượng | Đủ giao dịch, đúng thời điểm, trạng thái, tiền và số lượng | Đúng KPI, grain, quan hệ, thời gian cập nhật và đối soát | Không trùng định danh, thuộc tính chuẩn, quyền sở hữu rõ |
| Người dùng chính | Nhân viên vận hành và hệ thống xử lý nghiệp vụ | Nhà phân tích, quản lý, lãnh đạo | Nhiều bộ phận cùng tham chiếu |
| Nơi lưu phổ biến | ERP, POS, CRM, hệ thống đơn hàng | Warehouse, data mart, semantic model, tệp tổng hợp | Danh mục dùng chung, hệ thống MDM hoặc hệ thống nguồn được quản trị |

Đây là **phân loại theo vai trò**. Một nền tảng có thể lưu nhiều loại dữ liệu; một bảng đặt trong Excel, SQL hay Power BI không tự động trở thành “phân tích” hoặc “chủ” chỉ vì công cụ lưu trữ.

## 6. Cách kết hợp ba nhóm thành báo cáo BI

Một luồng triển khai có thể hình dung như sau:

~~~text
POS / ERP: đơn, thanh toán, hoàn hàng ────┐
                                         ├──> Nạp và kiểm tra dữ liệu
CRM / Danh mục: khách hàng, sản phẩm ─────┘             │
                                                       v
                                          Chuẩn hóa mã và quy tắc
                                                       │
                                                       v
                                      Fact bán/hoàn + Dimension
                                                       │
                                                       v
                                       KPI thống nhất / Semantic
                                                       │
                                                       v
                                         Excel / Power BI /
                                         Tableau / Looker
~~~

Các bước cần quyết định rõ:

1. **Chọn câu hỏi và KPI.** Ví dụ “doanh thu thuần theo ngày, nhóm hàng” cần định nghĩa ngày theo giờ địa phương nào, trạng thái đơn được chấp nhận, cách xử lý hoàn/huỷ, thuế, chiết khấu và đơn vị tiền tệ. “Doanh thu thuần” trong ví dụ này được tính bằng giá trị bán sau chiết khấu trừ giá trị hoàn, theo ngày ghi nhận từng sự kiện.
2. **Xác định grain từng nguồn.** Bảng đầu đơn, dòng đơn, khoản thanh toán và khoản hoàn không cùng grain. Không nối hai bảng một-nhiều rồi cộng tiền nếu phép nối có thể nhân số dòng.
3. **Chuẩn hóa khóa và dữ liệu chủ.** Ánh xạ mã sản phẩm, khách hàng, cửa hàng; xác định cách xử lý mã thiếu, mã không khớp và các phiên bản thuộc tính.
4. **Thiết kế mô hình phân tích.** Lưu bán và hoàn với số lượng/giá trị có dấu; chọn dimension ngày, sản phẩm và các chiều cần lọc; xác định quy tắc lịch sử.
5. **Đối soát.** So số đơn hợp lệ, số lượng, tiền bán, tiền hoàn và doanh thu thuần giữa nguồn và mô hình, theo cùng phạm vi và thời điểm. Cần lưu cả nguyên nhân chênh lệch do đồng bộ trễ hoặc sửa giao dịch.
6. **Cập nhật và công bố.** Đặt lịch nạp dữ liệu, hiển thị thời điểm cập nhật cuối, kiểm tra lỗi và phân quyền các thông tin nhạy cảm. Báo cáo dùng để quyết định phải cho biết số liệu mới đến đâu.

### Ví dụ truy vấn trên mô hình phân tích

Giả sử đã chuẩn bị fact_sales_event với **mỗi dòng là một sự kiện bán hoặc hoàn ở mức dòng sản phẩm**. Quy ước quantity_signed và net_amount_vnd là số dương khi bán, số âm khi hoàn. Mỗi dòng tham chiếu một ngày và một phiên bản sản phẩm phù hợp với quy tắc lịch sử đã chọn.

~~~sql
SELECT
    d.calendar_date AS ngay,
    p.category_name AS nhom_hang,
    SUM(f.quantity_signed) AS so_luong_thuan,
    SUM(f.net_amount_vnd) AS doanh_thu_thuan_vnd
FROM fact_sales_event AS f
JOIN dim_date AS d
  ON f.date_key = d.date_key
JOIN dim_product AS p
  ON f.product_key = p.product_key
GROUP BY
    d.calendar_date,
    p.category_name
ORDER BY
    d.calendar_date,
    p.category_name;
~~~

Kết quả kỳ ví dụ phải khớp **540.000 VND**. Điều kiện “đã thanh toán”, cách loại giao dịch thử/huỷ, cách hoàn và giá trị tiền tệ nên được áp dụng khi chuẩn bị fact hoặc thể hiện minh bạch tại lớp chỉ số. Câu SQL minh họa giả định fact đã được xử lý theo những quy tắc ấy.

Khi làm bằng **Excel**, có thể dùng Power Query để lấy/làm sạch dữ liệu, mô hình dữ liệu hoặc PivotTable để tổng hợp; khi dùng **Power BI, Tableau, Looker**, có thể tạo quan hệ fact–dimension và định nghĩa chỉ số dùng chung. Công cụ có thể khác nhau, nhưng **grain, mã tham chiếu, công thức KPI và cách đối soát** phải nhất quán.

## 7. Những nhầm lẫn dễ làm sai báo cáo

| Nhầm lẫn | Hệ quả | Cách xử lý |
|---|---|---|
| Lấy giá hiện tại trong danh mục sản phẩm để tính doanh thu quá khứ | Doanh thu lịch sử thay đổi khi sửa giá | Dùng đơn giá và chiết khấu được ghi nhận trên giao dịch |
| Xem mỗi dòng đơn hàng là một đơn | Thổi phồng số đơn khi một đơn có nhiều sản phẩm | Nêu rõ grain; đếm mã đơn duy nhất trong tập hợp lệ |
| Nối dòng đơn với nhiều khoản thanh toán hoặc nhiều dòng hoàn rồi cộng thẳng | Nhân số dòng, đếm trùng tiền | Tổng hợp trước về grain phù hợp, hoặc thiết kế fact riêng cho mỗi quy trình |
| Nối với nhóm sản phẩm hiện tại trong khi cần nhóm tại thời điểm bán | Sai cơ cấu doanh thu lịch sử | Lưu phiên bản dimension có hiệu lực hoặc snapshot thuộc tính |
| Coi khách hàng trùng tên là một người, hoặc hai mã là hai người khác nhau | Sai số khách hàng duy nhất | Dùng mã định danh được quản trị và quy tắc hợp nhất có kiểm soát |
| Chỉ nhìn dữ liệu ngày bán mà bỏ qua hoàn/huỷ | Doanh thu thuần bị cao hơn thực tế | Định nghĩa riêng bán, hoàn, huỷ và thời điểm ghi nhận |
| Trộn VND với USD, hoặc dữ liệu cập nhật ở các giờ khác nhau | Tổng tiền sai hoặc các biểu đồ không khớp | Chuẩn hóa đơn vị/tỷ giá theo quy tắc và công bố mốc cập nhật |

Một bảng sự kiện được sao chép từ hệ thống vận hành vào data warehouse **không bảo đảm** đã sẵn sàng làm dashboard. Cần kiểm tra chất lượng, liên kết dữ liệu chủ và quy tắc nghiệp vụ trước khi sử dụng cho KPI chính thức.

## 8. Tự kiểm tra

**Bài 1 — Nhận diện vai trò.** Với mỗi mục sau, hãy xác định vai trò chính là **giao dịch**, **chủ**, **phân tích** hoặc **tham chiếu**:

1. Dòng “ngày 05/11/2026, B1001 bán 2 SP01 với giá trị sau chiết khấu 280.000 VND”.
2. Bản ghi “SP01 — Bình nước — Phụ kiện”.
3. Bảng doanh thu thuần theo tháng và nhóm hàng, phục vụ họp kinh doanh.
4. Danh sách mã trạng thái đơn: CREATED, PAID, CANCELED.
5. Lần hoàn 1 SP01 từ B1001 vào ngày 06/11/2026.
6. Dimension sản phẩm được giữ phiên bản để phân tích theo nhóm tại thời điểm bán.

**Bài 2 — Tính và giải thích.** Với dữ kiện ở mục 1, tính tổng giá trị bán trước hoàn, tổng giá trị hoàn, doanh thu thuần và số đơn bán. Vì sao số đơn không bằng số giao dịch bán cộng hoàn?

**Bài 3 — Thiết kế.** Doanh nghiệp có hai hệ thống ghi mã khách hàng khác nhau cho cùng một người. Đề xuất cách quản trị dữ liệu chủ và giải thích tác động lên KPI “số khách hàng mua hàng duy nhất”. Sau đó xác định một quy tắc cần chốt khi sản phẩm đổi nhóm hàng.

### Đáp án và gợi ý đối chiếu

- **Bài 1:** (1) giao dịch; (2) chủ; (3) phân tích; (4) tham chiếu; (5) giao dịch; (6) phân tích. Dimension (6) có thể lấy dữ liệu đầu vào từ danh mục sản phẩm, nhưng vai trò trong mô hình BI là chiều phân tích có lịch sử.
- **Bài 2:** Giá trị bán là 280.000 + 400.000 = **680.000 VND**; giá trị hoàn là **140.000 VND**; doanh thu thuần **540.000 VND**; số đơn bán **2** (B1001 và B1002). T2001 là giao dịch hoàn tham chiếu B1001, không phải đơn bán mới.
- **Bài 3:** Cần quy tắc nhận dạng, đối soát và hợp nhất hai mã nguồn vào **một mã khách hàng chung**, đồng thời lưu ánh xạ để truy ngược giao dịch. Nếu không hợp nhất, chỉ số khách hàng mua duy nhất có thể bị đếm thành hai. Với thay đổi nhóm hàng, phải chốt phân tích theo **nhóm hiện tại** hay **nhóm có hiệu lực tại thời điểm bán**; hai cách có thể tạo kết quả phân nhóm khác nhau dù tổng doanh thu không đổi.

**Điểm cần nhớ:** Giao dịch cung cấp **sự kiện và số tiền tại thời điểm nghiệp vụ**; dữ liệu chủ cung cấp **định danh và thuộc tính chuẩn của đối tượng**; dữ liệu phân tích tổ chức cả hai theo **grain, thời gian và KPI đã thống nhất** để hỗ trợ quyết định kinh doanh.
