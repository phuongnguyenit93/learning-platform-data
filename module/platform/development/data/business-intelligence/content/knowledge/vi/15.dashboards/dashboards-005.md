# Thiết kế drill-down, drill-through và đường dẫn phân tích

> **Chương:** Bảng điều khiển  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **drill-down**, **drill-up**, **drill-through**, **lọc chéo (cross-filter)** và **điều hướng trang (page navigation)** trong một báo cáo BI.
- Xây dựng phân cấp hợp lệ cho thời gian, địa lý hoặc tổ chức, rồi thiết kế đường khám phá từ KPI tổng quan đến chi tiết giao dịch.
- Xác định dữ liệu cần giữ khi chuyển cấp/trang: kỳ, vùng, cửa hàng, sản phẩm, bộ lọc, mốc dữ liệu và vai trò người dùng.
- Tránh nhầm mức chi tiết (grain), nhân bản fact khi JOIN hoặc lặp mục tiêu kế hoạch khi drill vào cấp không được phân bổ.
- Thiết kế nút quay lại, breadcrumb, trạng thái lựa chọn, trường hợp thiếu dữ liệu và quyền truy cập nhằm giúp người dùng không bị lạc.
- Áp dụng nguyên tắc này trong Excel, Power BI, Tableau hoặc Looker, đồng thời kiểm thử tính đúng KPI, hành vi tương tác và bảo mật.

## 2. Khi nào bảng điều khiển cần đường dẫn phân tích?

Một dashboard tổng quan thường cho thấy **Doanh thu thuần tháng 12 đạt 1.200 triệu VND**, vượt mục tiêu **50 triệu VND**. Nhà quản lý cần tiếp tục hỏi:

1. Chênh lệch nằm ở vùng nào?
2. Vùng đó có những cửa hàng nào đóng góp chính?
3. Cửa hàng nào tăng hoặc giảm so với tháng trước?
4. Nhóm sản phẩm nào tạo ra giá trị?
5. Những đơn hàng/dòng hàng cụ thể nào giải thích số tổng?
6. Có lỗi nguồn dữ liệu, kỳ ghi nhận hay quyền truy cập nào khiến số liệu khác nhau không?

Nếu dashboard chỉ có một hình tổng hợp và nhiều bộ lọc khó hiểu, người dùng phải tự viết truy vấn hoặc yêu cầu nhóm BI xuất thêm file. **Đường dẫn phân tích** là thiết kế có chủ đích cho chuỗi câu hỏi từ tổng quan đến nguyên nhân/chi tiết phù hợp.

Một dashboard tốt không nhất thiết có càng nhiều lần nhấp càng tốt. Mục tiêu là giảm **thời gian từ tín hiệu bất thường đến bằng chứng có thể kiểm tra** mà vẫn giữ đúng định nghĩa KPI.

### 2.1. Ba cấp độ thông tin

| Cấp | Câu hỏi | Thành phần phù hợp | Ví dụ |
|---|---|---|---|
| **Tổng quan (overview)** | Có vấn đề hay cơ hội nào? | KPI cards, xu hướng, chênh mục tiêu | Actual tháng 12: 1.200; Target: 1.150 |
| **Phân rã (diagnosis)** | Giá trị thay đổi chủ yếu ở đâu? | Biểu đồ theo vùng, cửa hàng, danh mục, phân cấp | Miền Bắc tháng 12: 600; mục tiêu 650 |
| **Chi tiết (evidence)** | Những bản ghi nào tạo ra số liệu? | Bảng giao dịch, bộ lọc chi tiết, lịch sử, liên kết nguồn | Dòng đơn O201/2, giá trị 200 |

Không nên nhảy thẳng từ KPI toàn công ty sang một đơn hàng bất kỳ nếu chưa cho người dùng biết **kỳ, vùng và quy tắc chọn bản ghi**. Chi tiết phải giải thích được nó thuộc phần nào của con số tổng.

## 3. Phân biệt các kiểu tương tác

| Kiểu | Người dùng thao tác gì? | Dữ liệu/ngữ cảnh | Điểm cần nhớ |
|---|---|---|---|
| **Drill-down** | Đi từ cấp cao xuống cấp thấp trong một phân cấp | Thường ở cùng biểu đồ hoặc khu vực báo cáo | Năm → quý → tháng → ngày; vùng → cửa hàng |
| **Drill-up** | Quay từ cấp thấp lên cấp cao | Giữ bối cảnh theo cấu hình | Từ cửa hàng về vùng; không phải xóa mọi bộ lọc |
| **Drill-through** | Chọn một điểm/cột/dòng để mở trang chi tiết liên quan | Truyền khóa và bộ lọc của lựa chọn | Chọn HN01 tháng 12 → trang dòng đơn của HN01 tháng 12 |
| **Cross-filter / cross-highlight** | Chọn một biểu đồ khiến biểu đồ khác lọc hoặc tô nổi phần liên quan | Thường vẫn ở một trang | Chọn miền Bắc để xem riêng các cửa hàng miền Bắc |
| **Page navigation** | Chuyển sang trang báo cáo khác theo menu/nút | Có thể giữ hoặc không giữ bộ lọc | Tổng quan → chất lượng dữ liệu, không nhất thiết mang khóa giao dịch |
| **Drill-across** | So nhiều quy trình/fact theo các chiều chung | Cần thống nhất grain và kỳ | Doanh thu theo cửa hàng so với tiền thu cùng phạm vi |

**Drill-down không đồng nghĩa với drill-through.** Khi nhấn mở rộng từ *vùng* thành *cửa hàng* trong một biểu đồ, đó là drill-down. Khi chọn HN01 và đi đến **trang giao dịch** kèm bộ lọc HN01, đó là drill-through.

**Cross-filter không đồng nghĩa với drill-down:** việc chọn miền Bắc để cập nhật biểu đồ sản phẩm bên cạnh **không thay cấp phân cấp** của biểu đồ vùng.

### 3.1. Một phân cấp đúng cần quan hệ cha–con hợp lệ

Ví dụ:

- **Thời gian:** năm → quý → tháng → ngày.
- **Địa lý tổ chức:** vùng → cửa hàng.
- **Sản phẩm:** nhóm hàng → sản phẩm, nếu mỗi sản phẩm có đúng quan hệ phân loại phù hợp tại kỳ phân tích.

*Vùng → cửa hàng → nhóm sản phẩm* có thể là **một đường điều hướng phân tích**, nhưng **không phải một phân cấp cha–con thuần túy**: nhóm hàng không thuộc một cửa hàng duy nhất, có thể xuất hiện tại nhiều cửa hàng. Khi chuyển từ cửa hàng sang nhóm hàng, đó là **đổi chiều phân tích trong ngữ cảnh cửa hàng**, không phải tiếp tục một quan hệ tổ chức cha–con.

Tương tự, *tháng → vùng* không phải hai mức của cùng phân cấp thời gian. Hãy phân biệt rõ **drill theo phân cấp** với **chuyển chiều để chẩn đoán**; hai trải nghiệm có thể được ghép thành một hành trình, nhưng logic kỹ thuật và ý nghĩa phải rõ.

## 4. Bộ dữ liệu mẫu để thiết kế hành trình

### 4.1. Định nghĩa và phạm vi

Dùng ví dụ giả lập của doanh nghiệp bán lẻ trong **tháng 11 và tháng 12/2026**, múi giờ **Asia/Ho_Chi_Minh**.

- **Actual:** doanh thu thuần của các dòng hàng thuộc đơn **COMPLETED**, theo **ngày hoàn tất**.
- **Target:** mục tiêu doanh thu **ở grain một tháng × một cửa hàng**, không có mục tiêu sản phẩm.
- **Đơn vị:** mọi giá trị tiền trong ví dụ là **triệu VND**.
- **Khóa dòng hàng:** (`source_system`, `order_id`, `line_no`); nguồn duy nhất `POS_A`.
- **Mỗi đơn chỉ thuộc một ngày và một cửa hàng**, nhưng có thể có nhiều dòng thuộc các nhóm hàng khác nhau.
- Hai vùng là **Bắc** và **Nam**; HN01, HN02 thuộc Bắc; SG01 thuộc Nam. Mã nhóm DRK = Đồ uống, FOD = Đồ ăn.
- Không có thuế, hoàn trả, dữ liệu đến muộn hoặc bản ghi sửa sau cut-off trong bộ mẫu; giá trị mỗi dòng đã là doanh thu thuần hợp lệ.
- Target được chủ kế hoạch duyệt cho đúng kỳ/cửa hàng; **chưa có quy tắc phân bổ Target theo nhóm hàng**.

**Bảng dòng đơn hàng — grain: một dòng hàng trong một đơn:**

| line_id | Ngày hoàn tất | Vùng | Cửa hàng | Nhóm | order_id | line_no | Actual (triệu VND) |
|---|---|---|---|---|---|---:|---:|
| L01 | 03/11/2026 | Bắc | HN01 | DRK | O101 | 1 | 120 |
| L02 | 03/11/2026 | Bắc | HN01 | FOD | O101 | 2 | 180 |
| L03 | 05/11/2026 | Bắc | HN02 | DRK | O102 | 1 | 80 |
| L04 | 06/11/2026 | Bắc | HN02 | FOD | O103 | 1 | 120 |
| L05 | 08/11/2026 | Nam | SG01 | DRK | O104 | 1 | 200 |
| L06 | 09/11/2026 | Nam | SG01 | FOD | O105 | 1 | 300 |
| L07 | 03/12/2026 | Bắc | HN01 | DRK | O201 | 1 | 150 |
| L08 | 03/12/2026 | Bắc | HN01 | FOD | O201 | 2 | 200 |
| L09 | 05/12/2026 | Bắc | HN02 | DRK | O202 | 1 | 100 |
| L10 | 06/12/2026 | Bắc | HN02 | FOD | O203 | 1 | 150 |
| L11 | 08/12/2026 | Nam | SG01 | DRK | O204 | 1 | 250 |
| L12 | 09/12/2026 | Nam | SG01 | FOD | O205 | 1 | 350 |

Tổng có **12 dòng hàng** và **10 đơn duy nhất**, vì O101 và O201 mỗi đơn có hai dòng. Để tính **số đơn**, không được dùng `COUNT(*)` trên bảng dòng; cần đếm mã đơn duy nhất theo phạm vi (với đa nguồn, bao gồm cả `source_system`).

**Bảng kế hoạch — grain: một tháng × một cửa hàng:**

| Tháng | Cửa hàng | Target (triệu VND) |
|---|---|---:|
| 11/2026 | HN01 | 320 |
| 11/2026 | HN02 | 220 |
| 11/2026 | SG01 | 510 |
| 12/2026 | HN01 | 380 |
| 12/2026 | HN02 | 270 |
| 12/2026 | SG01 | 500 |

### 4.2. Các tổng cần đối soát

| Kỳ | Vùng | Cửa hàng | Actual | Target | Chênh lệch |
|---|---|---|---:|---:|---:|
| 11/2026 | Bắc | HN01 | 300 | 320 | −20 |
| 11/2026 | Bắc | HN02 | 200 | 220 | −20 |
| 11/2026 | Nam | SG01 | 500 | 510 | −10 |
| **Tổng 11/2026** | | | **1.000** | **1.050** | **−50** |
| 12/2026 | Bắc | HN01 | 350 | 380 | −30 |
| 12/2026 | Bắc | HN02 | 250 | 270 | −20 |
| 12/2026 | Nam | SG01 | 600 | 500 | +100 |
| **Tổng 12/2026** | | | **1.200** | **1.150** | **+50** |
| **Tổng hai tháng** | | | **2.200** | **2.200** | **0** |

Các chỉ số phái sinh:

- **Attainment tháng 11** = `1.000 / 1.050 ≈ 95,24%`.
- **Attainment tháng 12** = `1.200 / 1.150 ≈ 104,35%`.
- **Attainment cả hai tháng** = `2.200 / 2.200 = 100%`.
- **Actual miền Bắc tháng 12** = `350 + 250 = 600`; **Target** = `380 + 270 = 650`; chênh **−50**.
- **Actual miền Nam tháng 12** = `600`; **Target** = `500`; chênh **+100**.
- **Nhóm DRK tháng 12** = `150 + 100 + 250 = 500`; **FOD** = `200 + 150 + 350 = 700`.
- **Cửa hàng HN01 tháng 12** = `150 + 200 = 350`; trong đó FOD **200**.

**Điểm quyết định quan trọng:** Target chỉ có ở cấp **tháng × cửa hàng**, nên khi người dùng chọn **nhóm FOD** tại HN01 tháng 12, không được tự coi Target FOD = 380 hoặc lấy một tỷ lệ phân bổ bất kỳ. Nếu chưa có quy tắc phân bổ được duyệt, **Target và tỷ lệ đạt mục tiêu theo FOD phải để trống/không khả dụng hoặc ghi rõ là mục tiêu cấp cửa hàng không phân rã**.

## 5. Thiết kế hành trình drill-down theo phân cấp

### 5.1. Hai phân cấp chính

**Phân cấp thời gian**:

`Năm → Quý → Tháng → Ngày`

Trong bộ mẫu, cả tháng 11 và 12 nằm ở quý IV/2026. Ở cấp ngày, biểu đồ chỉ nên hiển thị những ngày có số liệu hoặc toàn bộ lịch với định nghĩa rõ “ngày không có giao dịch” so với “ngày thiếu dữ liệu”.

**Phân cấp tổ chức**:

`Vùng → Cửa hàng`

- Bắc → HN01, HN02.
- Nam → SG01.

Để dùng đúng cấp tổ chức trong lịch sử, cần xác nhận vùng của cửa hàng **theo thời điểm giao dịch** hay vùng **hiện hành**. Nếu một cửa hàng chuyển vùng, báo cáo lịch sử cần có cách quản lý phiên bản/thời điểm rõ ràng.

### 5.2. Hai chế độ drill-down thường bị nhầm

**Drill vào riêng phần đã chọn**: người dùng chọn **Bắc** rồi xem HN01, HN02. Số trên biểu đồ được giới hạn trong Bắc.

**Mở rộng tất cả cấp**: người dùng muốn xem đồng thời các cửa hàng dưới cả Bắc và Nam. Biểu đồ có thể hiển thị Bắc/HN01, Bắc/HN02, Nam/SG01 mà không giới hạn vào một vùng.

Các công cụ có thể dùng tên thao tác khác nhau (drill, expand, hierarchy). Cần kiểm tra hành vi thực tế và **cho người dùng biết bộ lọc hiện tại**. Nhầm hai chế độ này có thể làm người xem nghĩ rằng một cửa hàng đã biến mất, trong khi chỉ vì đang drill riêng vùng khác.

### 5.3. Từ tổng tháng 12 đến vùng và cửa hàng

Hành trình mẫu:

1. **Overview:** Actual tháng 12 = **1.200**, Target = **1.150**, chênh **+50**.
2. **Chiều vùng:** Bắc Actual **600**, Target **650** (−50); Nam Actual **600**, Target **500** (+100).
3. **Drill vùng Bắc → cửa hàng:** HN01 Actual **350**, Target **380** (−30); HN02 Actual **250**, Target **270** (−20).
4. **Đổi chiều phân tích tại HN01 → nhóm hàng:** DRK **150**, FOD **200**; tổng **350**. Đây là **bước đổi chiều trong bối cảnh cửa hàng**, không phải một cấp cha–con tiếp theo của cây vùng.
5. **Chọn FOD và drill-through sang trang dòng đơn:** thấy L08/O201 dòng 2, giá trị **200** triệu VND.

**Tổng phải khớp ở mỗi bước**: `1.200 = 600 + 600`; `600 (Bắc) = 350 + 250`; `350 (HN01) = 150 + 200`. Hình có thể đổi cách trình bày, nhưng định nghĩa KPI và tổng trong bối cảnh tương ứng phải nhất quán.

### 5.4. Breadcrumb và nút trở về

Đường dẫn hiển thị gần biểu đồ, ví dụ:

`Tổng công ty › Tháng 12/2026 › Bắc › HN01 › FOD`

Nên phân biệt:

- **Breadcrumb:** diễn tả người dùng đang ở đâu trong hành trình.
- **Filter chips:** những điều kiện đang áp dụng, ví dụ `Tháng=12/2026`, `Cửa hàng=HN01`, `Nhóm=FOD`.
- **Drill-up:** lùi **một cấp** trong phân cấp đang khám phá.
- **Reset:** trở lại trạng thái tổng quan đã định nghĩa trước, có thông báo nếu nó xóa bộ lọc.
- **Back:** trở về trang/vị trí trước đó, theo khả năng công cụ.

Không thiết kế nút “Quay lại” nhưng khi nhấn lại **mất bộ lọc tháng** trong khi người dùng kỳ vọng vẫn xem tháng 12. Cần mô tả hành vi chính xác trong tiêu chí nghiệm thu.

## 6. Thiết kế drill-through sang trang chi tiết

### 6.1. Drill-through giải quyết vấn đề gì?

Drill-through chuyển từ **một kết quả tổng hợp hoặc một đối tượng được chọn** sang trang có dữ liệu chi tiết, cùng ngữ cảnh. Người dùng không chỉ muốn biết HN01 có Actual 350; họ muốn thấy **những đơn/dòng nào tạo ra 350** và kiểm tra bằng chứng.

Một drill-through tốt cần xác định:

- **Điểm xuất phát:** KPI card, thanh biểu đồ, một dòng trong bảng tổng hợp hoặc một ô ma trận.
- **Bộ khóa nhận ngữ cảnh:** kỳ, region_key, store_key, product/category key, order_key nếu có.
- **Trang đích:** trang giao dịch, hồ sơ đơn, phân tích sản phẩm hoặc trang chất lượng dữ liệu.
- **Bộ lọc được truyền:** những điều kiện nào bắt buộc giữ, điều kiện nào chỉ là lựa chọn hiển thị.
- **Quyền:** phải kiểm tra quyền thực thi trên trang đích, không chỉ ở trang nguồn.
- **Hành vi trở lại:** người dùng quay về đâu và có giữ trạng thái lọc không?

### 6.2. Trang chi tiết của HN01 tháng 12

Nếu người dùng chọn HN01 **nhưng chưa chọn nhóm sản phẩm**, trang đích nên hiển thị:

| Ngày | order_id | line_no | Nhóm | Actual (triệu VND) |
|---|---|---:|---|---:|
| 03/12/2026 | O201 | 1 | DRK | 150 |
| 03/12/2026 | O201 | 2 | FOD | 200 |
| **Tổng** | | | | **350** |

Nếu người dùng đã chọn **FOD** ở HN01 tháng 12, trang đích nhận đủ bộ lọc và chỉ còn dòng:

| Ngày | order_id | line_no | Nhóm | Actual |
|---|---|---:|---|---:|
| 03/12/2026 | O201 | 2 | FOD | **200** |

**Đừng nhầm 200 với tổng giá trị đơn O201.** O201 có hai dòng: DRK 150 và FOD 200; tổng **toàn đơn = 350**. Trang có thể cung cấp nút **“Xem toàn bộ đơn O201”** để bỏ riêng bộ lọc nhóm, giữ khóa order và quyền truy cập. Khi đó phải hiển thị rõ nhãn “Toàn bộ đơn”, vì phạm vi dữ liệu đã thay đổi từ **chỉ FOD** sang **mọi dòng của O201**.

Quan trọng: thao tác bỏ bộ lọc nhóm **không được xóa ràng buộc RLS** hoặc vượt quyền xem chi tiết khách hàng. Nếu người dùng không có quyền xem tất cả trường, trang đích chỉ trả về những trường được phép.

### 6.3. Các trường nên có trên trang giao dịch

| Nhóm trường | Ví dụ | Mục đích |
|---|---|---|
| **Ngữ cảnh báo cáo** | Kỳ 12/2026, Bắc, HN01, FOD | Xác nhận phạm vi drill-through |
| **Khóa nguồn** | source_system, order_id, line_no | Truy vết giao dịch và phân biệt dòng |
| **Thời gian** | completed_at, report_as_of | Đối chiếu kỳ, mốc dữ liệu |
| **Thông tin nghiệp vụ** | product_code, category_code, order_status | Giải thích cách phân loại |
| **Chỉ tiêu** | net_revenue, quantity, discount theo nguồn hợp lệ | Cho phép tổng khớp trang nguồn |
| **Metadata vận hành** | batch_id, mapping_version, source_updated_at nếu có | Điều tra số liệu đổi sau refresh |
| **Quyền/riêng tư** | Hạn chế cột định danh khách hàng, giá vốn | Không lộ dữ liệu ngoài vai trò được cấp |

Một trang chi tiết **không nên mặc định hiển thị mọi dòng trong kho** khi người dùng từ một cửa hàng click vào. Nếu không nhận hoặc không có filter bắt buộc, phải có trạng thái an toàn như **“Hãy chọn một cửa hàng/kỳ trước khi xem chi tiết”** hoặc một ngữ cảnh mặc định có kiểm soát.

### 6.4. Bản ghi chi tiết và dữ liệu tổng hợp phải cùng mốc

Trang nguồn có thể là bản tổng hợp đã refresh lúc 08:00, còn trang chi tiết kết nối live được cập nhật lúc 10:00. Khi đó dù bộ lọc đúng, **tổng chi tiết có thể khác** vì dữ liệu cập nhật giữa hai mốc. Không nên gắn nhãn “sai số” trước khi xác nhận **cùng snapshot hoặc as-of**.

Các lựa chọn:

1. Dùng cùng nguồn và cùng phiên bản/snapshot cho hai trang.
2. Hiển thị as-of riêng cho từng trang và cảnh báo nếu chúng khác nhau.
3. Khi yêu cầu đối soát chính thức, khóa cả hai trang vào cùng một bản phát hành dữ liệu.

## 7. Thiết kế đường dẫn phân tích đa chiều

Không phải mọi cuộc điều tra là một cây phân cấp thẳng. Ví dụ nhà quản lý bắt đầu từ **doanh thu tháng 12**, sau đó có thể rẽ theo:

- **Vùng → cửa hàng** để tìm đơn vị đóng góp.
- **Nhóm hàng → sản phẩm** để hiểu cơ cấu bán.
- **Thời gian → ngày** để phát hiện một ngày bất thường.
- **Trạng thái nguồn → bản ghi lỗi** để xem số liệu đến muộn hoặc thiếu mã.
- **Target/Actual → chênh lệch** để phân biệt chưa đạt kế hoạch do đơn vị nào.

Đó là một **mạng đường dẫn phân tích** hơn là một phân cấp duy nhất.

~~~mermaid
flowchart TD
    O[Tổng quan: Actual / Target theo tháng] --> R[Phân tích theo vùng]
    O --> T[Phân tích theo thời gian]
    O --> P[Phân tích theo nhóm sản phẩm]
    R --> S[Drill vùng → cửa hàng]
    S --> C[Đổi chiều tại cửa hàng → nhóm sản phẩm]
    C --> D[Drill-through: dòng đơn]
    T --> TD[Drill tháng → ngày]
    TD --> D
    P --> PD[Drill nhóm → sản phẩm]
    PD --> D
    D --> Q[Đối soát nguồn, snapshot và chất lượng]
    Q --> O
~~~

### 7.1. Chọn đường dẫn theo “câu hỏi tiếp theo”

Một đường dẫn nên được tạo khi có **câu hỏi tiếp theo rõ ràng**:

| Tín hiệu | Câu hỏi tiếp theo | Trang/cấp nên mở |
|---|---|---|
| Tháng 12 vượt mục tiêu +50 | Vùng nào tạo chênh lệch? | Actual/Target theo vùng |
| Bắc tháng 12 thiếu 50 | Cửa hàng nào thiếu? | HN01 −30, HN02 −20 |
| HN01 thiếu 30 | Nhóm nào tạo Actual? | DRK 150, FOD 200; **không** giả phân rã Target |
| FOD tại HN01 = 200 | Đơn/dòng nào tạo con số này? | Drill-through L08/O201 |
| Tổng dòng giao dịch không khớp trang tổng | Khác ở thời điểm nào, phiên bản nào? | Trang chất lượng dữ liệu/as-of |

Đừng thêm drill-through “đến trang bất kỳ” chỉ để nhiều tính năng. Nếu trang đích không trả lời câu hỏi tiếp theo, người dùng sẽ mất công quay lại mà không thu được thông tin.

### 7.2. Chọn điểm dừng hợp lý

Không phải lúc nào cũng nên drill đến bản ghi khách hàng. Độ sâu cần phù hợp quyền và nhu cầu:

- Người quản lý vùng có thể xem cửa hàng nhưng không được xem hồ sơ khách.
- Người xem trên thiết bị nhỏ nên thấy tóm tắt các dòng có liên quan trước khi mở bảng chi tiết dài.
- Nếu dữ liệu giao dịch quá lớn, trang chi tiết có thể cần phân trang/lọc bắt buộc, không tải cả triệu dòng.
- Với dữ liệu nhạy cảm, chỉ cho drill đến **nhóm đã tổng hợp** hoặc hiển thị dữ liệu đã ẩn danh theo chính sách.

## 8. Quản lý ngữ cảnh bộ lọc và trạng thái tương tác

### 8.1. Bốn lớp ngữ cảnh cần tách

1. **Bộ lọc toàn báo cáo:** kỳ dữ liệu, pháp nhân, vùng được cấp quyền.
2. **Bộ lọc trang:** một khu vực, nhóm sản phẩm, loại báo cáo.
3. **Bộ lọc tương tác:** điểm người dùng vừa click trên biểu đồ hoặc ma trận.
4. **Ngữ cảnh drill-through:** khóa được chuyển sang trang đích.

Một số công cụ giữ toàn bộ bộ lọc, một số chỉ giữ các trường cấu hình, và bookmark có thể lưu lại trạng thái khác. Cần **kiểm tra thực tế ở từng nền tảng**, không mặc định một cú click mang mọi bộ lọc.

Ví dụ từ tháng 12 → Bắc → HN01 → FOD, bộ lọc mong đợi trên trang dòng đơn:

`Month = 2026-12`, `Region = Bắc`, `Store = HN01`, `Category = FOD`.

Nhưng nếu một bộ lọc đã được ghi ở cấp trang nguồn mà không truyền sang đích, chi tiết có thể bao gồm **tháng 11** hoặc cả HN02. Vì vậy, nên hiển thị **filter summary** trên trang chi tiết và viết kiểm thử cụ thể.

### 8.2. Ngữ cảnh phải có nguồn gốc rõ

Một bộ lọc thường có thể đến từ:

- Vai trò bảo mật của người dùng (không được tùy tiện gỡ).
- Bộ lọc được lưu trong đường dẫn/bookmark.
- Lựa chọn trên biểu đồ.
- Bộ lọc do người dùng nhập tay.

Nếu người dùng nhấn **“Bỏ lọc”**, chỉ các điều kiện **có thể chỉnh sửa** mới được bỏ. **RLS** vẫn phải thực thi ở lớp dữ liệu/truy vấn, bất kể trạng thái trang hay URL.

Khi có xung đột bộ lọc — ví dụ người dùng ở trang đích có filter cố định `Store=SG01` nhưng drill-through truyền `Store=HN01` — báo cáo nên hiển thị rõ **không có kết quả do filter xung đột** hoặc thay đổi thiết kế lọc, thay vì âm thầm hiển thị một cửa hàng không đúng ngữ cảnh.

### 8.3. Đường dẫn sâu (deep link) và bookmark

Nếu hệ thống hỗ trợ, người dùng có thể chia sẻ một link đưa đồng nghiệp tới **trang phân tích cụ thể**. Tuy nhiên:

- URL có tham số **không phải cơ chế cấp quyền**.
- Tham số cần được xác thực/ánh xạ theo danh mục chuẩn, không tin chuỗi nhập tùy ý.
- Bookmark có thể lưu filter/selection nhưng không nhất thiết lưu **phiên bản dữ liệu**.
- Link tới giao dịch hoặc khách hàng cần xem xét chính sách chia sẻ và quyền xem.
- Khi trang hoặc mã dimension đổi, cần phương án giữ tương thích hoặc thông báo link cũ không còn hợp lệ.

Một link tốt có thể giúp người dùng quay lại đúng **tháng 12 – HN01 – FOD**; nhưng người không có quyền HN01 vẫn phải không xem được dữ liệu chỉ nhờ link đó.

## 9. Grain, measure và cách chống sai số trên đường drill

### 9.1. Một số đo, nhiều cấp nhóm

`SUM(net_revenue)` trên fact dòng có thể cộng theo tháng, vùng, cửa hàng hoặc nhóm hàng **nếu**:

- Dữ liệu đầu vào đã khử trùng.
- Mỗi dòng fact khớp đúng một bản dimension hợp lệ theo cấu hình.
- Nhóm hàng là phân loại không bị tính chồng nếu báo cáo đang trình bày **phân rã tổng**.
- Trục thời gian dùng cùng quy tắc ngày hoàn tất.
- Bộ lọc bảo mật và kỳ dữ liệu được áp dụng nhất quán.

Nếu JOIN bảng sản phẩm có hai phiên bản cùng hiệu lực vào một dòng fact, cả doanh thu và số đơn có thể bị nhân dù người dùng chỉ nhìn thấy một cửa hàng. **Drill nhiều cấp làm lỗi lộ rõ hơn, nhưng nguyên nhân nằm ở mô hình dữ liệu.**

### 9.2. Distinct count không cộng qua nhóm chồng nhau

Trong ví dụ, O201 có hai dòng: DRK 150 và FOD 200. Khi nhóm theo category:

- DRK có **một đơn O201** tại HN01 tháng 12.
- FOD cũng có **một đơn O201**.
- Tổng số đơn riêng biệt của HN01 tháng 12 vẫn **một**, không phải **hai**.

Không cộng `COUNT DISTINCT order_id` của các category để ra tổng đơn. Tại trang nguồn và trang chi tiết, phải giữ định nghĩa đếm trên **khóa đơn đầy đủ**.

### 9.3. Target khác grain không được “đổ xuống” tự động

Target tháng 12 của HN01 là **380** triệu VND. Sau khi người dùng drill theo nhóm DRK/FOD:

- Actual DRK = **150**.
- Actual FOD = **200**.
- **Không có Target chính thức DRK hoặc FOD** trong dữ liệu mẫu.

Những thiết kế sai thường gặp:

- Gắn **380** cho cả DRK và FOD, rồi SUM thành **760**.
- Chia đều **190/190** mà không có phương pháp hoặc người duyệt.
- Phân bổ theo tỷ trọng Actual rồi trình bày như mục tiêu đã được giao trước kỳ (phân bổ theo kết quả thực tế có thể khiến KPI hoàn thành vô nghĩa).

Giải pháp hợp lệ:

1. Chỉ hiển thị **Actual** ở cấp nhóm và ghi “Target không có ở cấp nhóm”.
2. Khi cần Target nhóm, tạo **bảng phân bổ được phê duyệt**, nêu phương pháp, kỳ hiệu lực và bảo đảm tổng phân bổ bằng Target cấp cửa hàng.
3. Nếu mục tiêu chỉ có ở cấp cửa hàng, hiển thị Target/Attainment ở phần tổng hợp cửa hàng, **không giả danh Target nhóm**.

### 9.4. Thay đổi hạt dữ liệu khi đi từ tổng hợp tới giao dịch

Trang overview dùng số đã tổng theo tháng/vùng/cửa hàng; trang drill-through cần fact **dòng giao dịch** để truy vết. Hai tầng phải dùng cùng điều kiện:

- Trạng thái đơn hoàn tất.
- Ngày báo cáo.
- Đơn vị tiền.
- Quy tắc giảm giá, thuế, hoàn trả và loại bản ghi.
- Snapshot/as-of.
- Ánh xạ mã và hiệu lực dimension.

Nếu overview có giảm giá đầu đơn đã phân bổ nhưng trang dòng giao dịch chỉ hiển thị giá trị trước phân bổ, tổng hai trang có thể lệch. Phải giải thích các thành phần chênh và mô hình hóa thống nhất.

## 10. SQL minh họa: tổng hợp theo đường drill và kiểm tra chi tiết

### 10.1. Dữ liệu và grain

Đoạn SQL **PostgreSQL** sau tạo dữ liệu giả lập trong `CTE`, nên có thể chạy trực tiếp mà không sửa bảng sản xuất. Các trường đã rút gọn nhưng giữ nguyên **12 dòng** và **6 dòng Target** của mục 4.

~~~sql
WITH sales_lines (
    line_id, business_date, store_code, category_code,
    order_id, line_no, net_m_vnd
) AS (
    VALUES
      ('L01',DATE '2026-11-03','HN01','DRK','O101',1,120::numeric),
      ('L02',DATE '2026-11-03','HN01','FOD','O101',2,180::numeric),
      ('L03',DATE '2026-11-05','HN02','DRK','O102',1, 80::numeric),
      ('L04',DATE '2026-11-06','HN02','FOD','O103',1,120::numeric),
      ('L05',DATE '2026-11-08','SG01','DRK','O104',1,200::numeric),
      ('L06',DATE '2026-11-09','SG01','FOD','O105',1,300::numeric),
      ('L07',DATE '2026-12-03','HN01','DRK','O201',1,150::numeric),
      ('L08',DATE '2026-12-03','HN01','FOD','O201',2,200::numeric),
      ('L09',DATE '2026-12-05','HN02','DRK','O202',1,100::numeric),
      ('L10',DATE '2026-12-06','HN02','FOD','O203',1,150::numeric),
      ('L11',DATE '2026-12-08','SG01','DRK','O204',1,250::numeric),
      ('L12',DATE '2026-12-09','SG01','FOD','O205',1,350::numeric)
),
stores (store_code, region_code) AS (
    VALUES
      ('HN01','BAC'),
      ('HN02','BAC'),
      ('SG01','NAM')
),
targets (month_start, store_code, target_m_vnd) AS (
    VALUES
      (DATE '2026-11-01','HN01',320::numeric),
      (DATE '2026-11-01','HN02',220::numeric),
      (DATE '2026-11-01','SG01',510::numeric),
      (DATE '2026-12-01','HN01',380::numeric),
      (DATE '2026-12-01','HN02',270::numeric),
      (DATE '2026-12-01','SG01',500::numeric)
),
actual_by_store AS (
    SELECT
        DATE_TRUNC('month', business_date)::date AS month_start,
        store_code,
        SUM(net_m_vnd) AS actual_m_vnd
    FROM sales_lines
    GROUP BY 1, 2
)
SELECT
    t.month_start,
    s.region_code,
    t.store_code,
    a.actual_m_vnd,
    t.target_m_vnd,
    a.actual_m_vnd - t.target_m_vnd AS variance_m_vnd,
    ROUND(
        100.0 * a.actual_m_vnd / NULLIF(t.target_m_vnd, 0),
        2
    ) AS attainment_pct
FROM targets AS t
JOIN stores AS s
  ON s.store_code = t.store_code
LEFT JOIN actual_by_store AS a
  ON a.month_start = t.month_start
 AND a.store_code = t.store_code
ORDER BY t.month_start, s.region_code, t.store_code;
~~~

Kết quả phải cho **6 hàng** (mỗi tháng × cửa hàng có kế hoạch), khớp bảng mục 4.2. Cả hai tháng cộng lại: Actual **2.200**, Target **2.200**, variance **0**. Nếu một cửa hàng không có dữ liệu Actual, `actual_m_vnd` sẽ NULL thay vì tự động 0; cần xác nhận nghĩa của “không có bản ghi” theo hợp đồng dữ liệu trước khi dùng `COALESCE`.

**Vì sao tổng hợp Actual trước khi JOIN Target?** Nếu nối trực tiếp 2 dòng fact của HN01 tháng 12 với Target 380 theo tháng–cửa hàng, Target bị lặp thành **760** khi SUM, dù kế hoạch thực chỉ 380. Tạo `actual_by_store` đúng grain của Target trước khi JOIN giúp tránh fan-out ở bảng đối chiếu.

### 10.2. SQL của trang drill-through

Một truy vấn đơn giản cho người dùng chọn **tháng 12, HN01, nhóm FOD** trên bảng fact chuẩn hóa:

~~~sql
SELECT
    business_date,
    source_system,
    order_id,
    line_no,
    category_code,
    net_m_vnd
FROM fact_sales_line
WHERE business_date >= DATE '2026-12-01'
  AND business_date <  DATE '2027-01-01'
  AND store_code = 'HN01'
  AND category_code = 'FOD'
  AND order_status = 'COMPLETED'
ORDER BY business_date, order_id, line_no;
~~~

**Mẫu truy vấn trên là mẫu cho bảng sản xuất giả định**, không phải truy vấn chạy trực tiếp cùng `CTE` ở mục 10.1; bảng `fact_sales_line` cần có các cột tương ứng. Trên tập dữ liệu giả lập, nó trả đúng **L08/O201, line_no=2, net=200 triệu VND**.

Truy vấn cho **toàn bộ đơn O201** phải giữ `order_id = 'O201'` và bỏ **riêng** filter category, nếu chính sách truy cập cho phép. Khi đó hai dòng L07/L08 cộng **350 triệu VND**. Trang phải đặt nhãn rõ “Chi tiết toàn bộ đơn O201”.

### 10.3. Kiểm tra tổng nguồn/trang chi tiết

Một quy tắc tổng quát:

`SUM(Actual của các dòng sau cùng filter và snapshot) = Actual hiển thị ở điểm được chọn`.

Trong ví dụ:

- Trang tháng 12 toàn công ty: **1.200**.
- Drill chọn Bắc: **600**.
- Drill Bắc → HN01: **350**.
- Đổi chiều chọn FOD tại HN01: **200**.
- Drill-through FOD → dòng L08: **200**.

Nếu tổng ở trang chi tiết khác, cần kiểm tra **khóa, filter, JOIN, ngày nghiệp vụ, unit, bảo mật và as-of** trước khi sửa công thức KPI.

## 11. Vận dụng trong Excel, Power BI, Tableau và Looker

### 11.1. Excel: PivotTable, phân cấp và Show Details

Excel phù hợp khi người dùng làm báo cáo từ bảng chuẩn đã có grain đúng:

- Dùng **PivotTable** với trường hàng **Vùng → Cửa hàng**, nhóm ngày/tháng phù hợp; thao tác mở rộng/thu gọn có thể đóng vai trò drill-down/drill-up.
- Dùng slicer/timeline (nếu phù hợp) để chọn tháng và lọc các PivotTable cùng nguồn hoặc mô hình.
- Với dữ liệu ở mức giao dịch có thể truy vết, tính năng **Show Details** trên một ô PivotTable có thể hiển thị các dòng liên quan; phạm vi và khả năng truy xuất phụ thuộc loại nguồn/connection.
- Nếu tạo sheet giao dịch riêng bằng Power Query, dùng bộ lọc tháng–cửa hàng–category để đối chiếu từ tổng xuống dòng.
- **Không mặc định** mọi PivotTable ở nguồn OLAP/semantic model đều xuất được toàn bộ dòng giao dịch hoặc cho phép người dùng xem các trường bị hạn chế.
- Giữ mã cửa hàng/đơn dạng **text** nếu có số 0 đầu; đừng biến mã thành số khi dùng filter.

Excel thường không có trải nghiệm drill-through đa trang với truyền filter động giống một số dashboard BI. Có thể dùng **bảng chi tiết liên kết, PivotTable Show Details hoặc báo cáo được làm sẵn**, nhưng cần ghi rõ thao tác nào thực sự giữ filter và quyền.

### 11.2. Power BI: hierarchy, drill-through page và back

Trong Power BI, nhóm thiết kế có thể:

1. Tạo **Date hierarchy** có các cấp năm/quý/tháng/ngày dựa trên calendar chuẩn hoặc các trường ngày được quản trị.
2. Tạo phân cấp **Vùng → Cửa hàng** trong mô hình chiều tổ chức.
3. Dùng biểu đồ cột/ma trận hỗ trợ **drill-down/drill-up/expand** theo phân cấp.
4. Tạo **trang drill-through** cho giao dịch, đặt trường nhận ngữ cảnh phù hợp như `store_key`, `month_key` hoặc `category_key` tùy điểm vào.
5. Kiểm tra lựa chọn **giữ các bộ lọc** khi drill-through theo cấu hình trang/report, thay vì mặc định tất cả đều được truyền.
6. Thêm nút **Back**, tiêu đề động/nhãn bộ lọc và thông báo nếu thiếu ngữ cảnh bắt buộc.
7. Đảm bảo RLS trong semantic model được thực thi trên cả overview và detail.

**Lưu ý:** bộ lọc ở cấp tháng truyền sang detail phải tương ứng đúng với ngày giao dịch được dùng trong KPI. Nếu dùng label tháng dạng chuỗi không có năm, tháng 12/2026 có thể bị trộn với tháng 12 năm khác. Cần dùng khóa tháng hoặc ngày đúng.

Không dùng drill-through chỉ theo `store_code` khi cùng mã cửa hàng có thể tồn tại ở nhiều công ty/nguồn; đưa vào khóa đầy đủ hoặc quan hệ chuẩn.

### 11.3. Tableau: hierarchy và dashboard actions

Tableau có thể sử dụng:

- **Hierarchy** trong data pane hoặc cấu trúc trường có quan hệ để mở rộng cấp.
- **Filter actions** giữa các worksheet khi chọn vùng/cửa hàng.
- **Go to Sheet/Navigation actions** để mở trang/worksheet chi tiết theo thiết kế.
- **Parameter actions** hoặc bộ lọc điều kiện khi cần lựa chọn một đường khám phá phức tạp.

Không phải mọi navigation action đều tự truyền toàn bộ bộ lọc từ nguồn sang đích; cần cấu hình **source field, target field** và các lựa chọn về tác động của hành động. Dùng một worksheet/tên trang hiển thị **kỳ, vùng và cửa hàng đang chọn** để người dùng xác nhận ngữ cảnh.

Đối soát sau khi liên kết nguồn: quan hệ logic và JOIN vật lý ở Tableau có thể tạo kết quả khác nếu bảng Target và Actual khác grain; nên tổng hợp đúng cấp hoặc dùng mô hình dữ liệu phù hợp trước khi tạo dashboard.

### 11.4. Looker và Looker Studio

Trong **Looker**, mô hình LookML có thể quy định dimension, measure, khóa, Explore và các trường **drill_fields** cho phép người dùng mở chi tiết theo ngữ nghĩa đã quản trị. Cũng có thể thiết kế liên kết điều hướng từ một điểm dữ liệu tới báo cáo/trang khác khi môi trường và quyền hỗ trợ.

- Khóa của bảng được khai báo chính xác để phép đo không bị nhân qua JOIN.
- Các trường drill_fields chỉ gồm thông tin người dùng được phép xem.
- Kiểm tra rằng truy vấn drill dùng **cùng ngữ cảnh lọc** của ô được chọn; không mặc định mọi liên kết ngoài Explore sẽ giữ đủ filter.
- Với link sang báo cáo khác, phải kiểm soát việc tạo tham số, quyền và thay đổi schema.

**Looker Studio** là sản phẩm khác với Looker LookML. Nếu tổ chức sử dụng Looker Studio, kiểm tra khả năng drill-down theo dimension và tương tác lọc của **phiên bản đang dùng**; không giả định tất cả chức năng drill_fields hoặc drill-through của Looker đều xuất hiện như nhau.

### 11.5. Nguyên tắc không phụ thuộc nhà cung cấp

| Nhu cầu | Kiểm tra ở mọi nền tảng |
|---|---|
| Drill vùng → cửa hàng | Phân cấp đúng, đủ cấp, không lẫn vùng hiện hành/lịch sử |
| Mở trang giao dịch | Có điểm vào, filter nhận, tiêu đề ngữ cảnh, nút trở lại |
| Giữ kỳ báo cáo | Tháng/năm đúng và không bị reset ngoài ý muốn |
| Đếm đơn | Distinct theo khóa đơn, không dùng số dòng fact |
| Actual–Target | Hai fact khác grain, không nhân Target ở cấp sản phẩm |
| RLS và thông tin nhạy cảm | Không vượt quyền khi đi qua URL, bookmark hoặc nút |
| Đối soát | Tổng các dòng hiển thị khớp KPI tại chính ngữ cảnh |
| Hiệu năng | Có filter giới hạn dữ liệu, paging và cảnh báo khi kết quả quá lớn |

## 12. Thiết kế tương tác dễ hiểu và có khả năng truy cập

### 12.1. Hiển thị dấu hiệu “có thể drill”

Người dùng cần biết biểu đồ nào có thể được nhấp để đi sâu:

- Tiêu đề hoặc chú thích ngắn: **“Chọn một vùng để xem cửa hàng”**.
- Dấu hiệu tương tác rõ ràng (tùy khả năng nền tảng): biểu tượng mở rộng, menu ngữ cảnh hoặc nút “Xem chi tiết”.
- Không bắt người dùng đoán rằng nhấp đúp vào một thanh sẽ mở trang khác.
- Trên thiết bị di động, không dựa vào thao tác hover duy nhất vì màn hình cảm ứng không có hover giống desktop.

### 12.2. Khả năng truy cập

- Không chỉ dùng màu để phân biệt “Đang lọc” và “Không lọc”; thêm nhãn và trạng thái.
- Bảo đảm tương phản và kích thước chữ đọc được trên màn hình nhỏ.
- Với chức năng được hỗ trợ, kiểm tra điều hướng bằng bàn phím, focus, screen-reader labels hoặc bảng dữ liệu thay thế.
- Nút Back/Reset có nhãn nhất quán, không thay đổi ngữ nghĩa giữa các trang.
- Hiển thị thông điệp **“Không có dữ liệu ở bộ lọc này”** khác với **“Bạn không có quyền xem”** và **“Nguồn dữ liệu chưa làm mới”**, nhưng không tiết lộ sự tồn tại chi tiết của bản ghi bị hạn chế nếu chính sách bảo mật không cho phép.

### 12.3. Tải dữ liệu và hiệu năng

Trang overview có thể dùng aggregate; trang giao dịch chỉ nên truy vấn dữ liệu chi tiết **sau khi đã có ngữ cảnh đủ cụ thể**. Nếu cửa hàng có hàng triệu dòng, cần:

- Bộ lọc kỳ bắt buộc hoặc khoảng ngày giới hạn.
- Phân trang/giới hạn số bản ghi và chỉ chọn các cột cần thiết.
- Cảnh báo khi bộ lọc quá rộng.
- Tránh truy vấn nặng mỗi lần người dùng rê chuột hoặc drill trong một bảng không có chỉ mục.
- Giám sát thời gian phản hồi và lỗi tải detail.

**Không tối ưu bằng cách trả trang rỗng rồi ghi “không có đơn”** nếu thực tế truy vấn bị timeout. Trạng thái lỗi tải phải khác trạng thái không có dữ liệu.

## 13. Kiểm thử nghiệm thu hành trình phân tích

Bộ kiểm thử nên bao gồm **số học**, **trạng thái tương tác**, **ngữ cảnh**, **bảo mật** và **hiệu năng**. Dùng dữ liệu mục 4 làm bộ expected result:

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Mở overview tháng 11 | Actual 1.000, Target 1.050, variance −50, attainment ≈95,24% |
| **AC-02** | Mở overview tháng 12 | Actual 1.200, Target 1.150, variance +50, attainment ≈104,35% |
| **AC-03** | Drill tháng 12 → vùng | Bắc 600/650 (−50), Nam 600/500 (+100); Actual cộng 1.200 |
| **AC-04** | Drill vùng Bắc → cửa hàng tháng 12 | HN01 350/380, HN02 250/270; tổng Bắc 600/650 |
| **AC-05** | Đổi chiều HN01 → nhóm hàng | DRK 150, FOD 200; tổng 350; Target nhóm không được tự sao chép/phân bổ |
| **AC-06** | Drill-through HN01 tháng 12 chưa lọc nhóm | Chi tiết O201 dòng 1=150 và dòng 2=200; tổng 350 |
| **AC-07** | Drill-through HN01 tháng 12 với FOD | Chỉ L08/O201 dòng 2=200; tổng 200 |
| **AC-08** | Chọn “Xem toàn bộ đơn O201” từ FOD | Thấy 2 dòng, tổng 350; nhãn phạm vi đổi, RLS vẫn còn |
| **AC-09** | Đếm đơn trên HN01 tháng 12 | 1 đơn O201 dù có 2 dòng |
| **AC-10** | Tháng 12 drill sang nhóm hàng ở toàn công ty | DRK 500, FOD 700; tổng 1.200 |
| **AC-11** | Drill-up/Back từ HN01 về Bắc | Giữ tháng 12 và các filter chủ đích; tổng Bắc 600 |
| **AC-12** | Chọn filter không có giao dịch | Có trạng thái không dữ liệu hợp lệ, không tự biến mọi ô trống thành 0 |
| **AC-13** | Chọn vùng/cửa hàng người dùng không có quyền | Không truy cập được dữ liệu chi tiết; URL/bookmark không vượt RLS |
| **AC-14** | So overview/detail khác mốc refresh | Có cảnh báo khác as-of hoặc dùng snapshot thống nhất trước khi đối soát |
| **AC-15** | Cấp Target chỉ tháng × cửa hàng | Ở cấp category, Target/Attainment không khả dụng khi chưa có quy tắc phân bổ |
| **AC-16** | Thêm duplicate mapping làm mỗi fact khớp 2 dimension | Phát hiện fan-out, không cho công bố số doanh thu bị nhân |
| **AC-17** | Mở trang detail không có filter bắt buộc | Không tải toàn bộ dữ liệu nhạy cảm; thông báo yêu cầu chọn ngữ cảnh |
| **AC-18** | Thử trên màn hình nhỏ và bằng bàn phím nếu hỗ trợ | Thấy đường dẫn, filter, nút Back/Reset; có bảng dữ liệu thay thế khi cần |

Mỗi kiểm thử nên lưu **phiên bản dataset/model, vai trò tài khoản, filter đầu vào, thao tác, trang đích, expected/actual, PASS/FAIL và bằng chứng**. Các kiểm tra quyền hoặc khả năng truy cập cần chạy trong môi trường triển khai thực tế; ví dụ giả lập chỉ là cơ sở xác định kết quả mong đợi.

### 13.1. Bộ câu hỏi QA không phụ thuộc công cụ

- Khi click HN01, trang có **giữ tháng 12** không?
- Khi đổi từ Bắc sang Nam, biểu đồ cửa hàng có thực sự đổi sang SG01 không?
- Một người dùng mở link HN01 có vượt được phân quyền vùng không?
- Khi chọn FOD, Target nhóm có được hiển thị thành 380 mà không có phân bổ không?
- Khi bỏ filter nhóm để xem toàn đơn, trang có nói rõ đã đổi phạm vi không?
- Khi quay lại, KPI card có hiển thị cùng cut-off với bảng chi tiết không?
- Khi có dòng chưa ánh xạ dimension, giao dịch có bị mất vì INNER JOIN không?
- Số dòng/đơn/giao dịch có được kiểm tra theo grain phù hợp không?

## 14. Bài tập thực hành độc lập

Một doanh nghiệp khác có hai cửa hàng: **DN01** ở **Miền Trung** và **CT01** ở **Miền Nam**, theo dõi doanh thu thuần đơn COMPLETED trong **tháng 01/2027**. Dữ liệu này **độc lập** với ví dụ ở mục 4; không cộng chung hai bộ số.

**Bảng dòng đơn — tiền tính bằng triệu VND:**

| Ngày hoàn tất | Vùng | Cửa hàng | Nhóm | order_id | line_no | Actual |
|---|---|---|---|---|---:|---:|
| 03/01/2027 | Miền Trung | DN01 | DRK | X301 | 1 | 90 |
| 03/01/2027 | Miền Trung | DN01 | FOD | X301 | 2 | 110 |
| 05/01/2027 | Miền Trung | DN01 | DRK | X302 | 1 | 70 |
| 06/01/2027 | Miền Nam | CT01 | FOD | X303 | 1 | 160 |
| 07/01/2027 | Miền Nam | CT01 | DRK | X304 | 1 | 120 |

**Bảng Target — grain: tháng × cửa hàng:**

| Tháng | Cửa hàng | Target |
|---|---|---:|
| 01/2027 | DN01 | 300 |
| 01/2027 | CT01 | 260 |

Giả định: mỗi dòng được nhận diện duy nhất bởi mã đơn và số dòng trong hệ thống POS_TEST; các đơn không trùng nhau giữa cửa hàng; không có hoàn trả, sửa/xóa, hay giao dịch đến trễ; bảng Target **không** có phân bổ theo DRK/FOD.

**Yêu cầu:**

1. Tính Actual, Target, variance và attainment của **toàn công ty**, **Miền Trung** và **Miền Nam**.
2. Viết hành trình từ overview tháng 01 → Miền Trung → DN01 → nhóm DRK, chỉ rõ bước nào là drill-down theo phân cấp và bước nào là đổi chiều phân tích.
3. Nếu chọn DN01 + DRK để drill-through, trang chi tiết trả những dòng nào và tổng bao nhiêu?
4. Nếu từ dòng X301/1 chọn “Xem toàn bộ đơn X301”, tổng đơn là bao nhiêu? Bộ lọc nào cần thay đổi?
5. Target của DN01 cho nhóm DRK là bao nhiêu? Có tính được attainment DRK khi chưa có phân bổ Target không?
6. Đếm **số đơn duy nhất toàn công ty**, rồi giải thích vì sao cộng số đơn của hai nhóm DRK và FOD có thể sai.
7. Nêu ít nhất bốn tiêu chí nghiệm thu, gồm số liệu, giữ filter, nút Back và kiểm tra quyền.

### Gợi ý tự đối chiếu

- **Miền Trung / DN01:** Actual `90 + 110 + 70 = 270`; Target `300`; variance **−30**; attainment `270/300 = 90%`.
- **Miền Nam / CT01:** Actual `160 + 120 = 280`; Target `260`; variance **+20**; attainment `280/260 ≈ 107,69%`.
- **Toàn công ty:** Actual `270 + 280 = 550`; Target `300 + 260 = 560`; variance **−10**; attainment `550/560 ≈ 98,21%`.
- **Đường dẫn:** Vùng → cửa hàng là drill-down theo phân cấp; tại DN01 chuyển sang **nhóm hàng** là đổi chiều phân tích trong bối cảnh DN01.
- **DN01 + DRK:** chi tiết X301 dòng 1 = **90** và X302 dòng 1 = **70**, tổng **160 triệu VND**.
- **Toàn đơn X301:** X301 dòng DRK 90 + FOD 110 = **200 triệu VND**. Cần bỏ riêng bộ lọc category nhưng vẫn giữ khóa order, kỳ và ràng buộc quyền.
- **Target DRK của DN01:** không xác định trong bộ dữ liệu. Không gán toàn bộ **300** hay chia tùy ý; **attainment theo DRK không tính được** khi chưa có phân bổ.
- **Số đơn riêng biệt:** X301, X302, X303, X304 = **4**. Đơn có DRK = 3 (X301, X302, X304); đơn có FOD = 2 (X301, X303); cộng 3 + 2 = 5 bị đếm X301 hai lần.
- **Nghiệm thu:** tổng DN01 theo nhóm = 270; tổng công ty = 550; bộ lọc tháng/vùng/cửa hàng giữ khi drill-through; Back quay về đúng bối cảnh; RLS không bị bỏ; trang detail không mở toàn bộ dữ liệu nếu thiếu khóa.

## 15. Những lỗi cần tránh

| Lỗi | Biểu hiện | Cách phòng ngừa |
|---|---|---|
| Xem drill-down và drill-through là cùng một thao tác | Người dùng không biết đang mở cấp hay đổi trang | Đặt tên, thiết kế và nút rõ ràng |
| Lấy cửa hàng → nhóm hàng làm phân cấp cha–con thuần | Nhóm hàng bị gắn với một cửa hàng dù có nhiều nơi | Xem đây là đổi chiều phân tích có filter |
| Mất tháng khi chuyển trang | Tổng chi tiết gồm tháng khác | Truyền/giữ khóa tháng, hiển thị filter summary |
| Nhầm trang chi tiết theo category với toàn đơn | Tổng 200 bị gọi là tổng đơn 350 | Ghi nhãn phạm vi, đổi filter có chủ đích |
| Nhân Target theo dòng sản phẩm | Mục tiêu 380 bị lặp thành 760 | JOIN/summarize đúng grain và chặn Target không có ở cấp nhóm |
| Đếm dòng hàng thành số đơn | O201 có 2 dòng bị đếm 2 đơn | Distinct theo khóa đơn đầy đủ |
| Nút “Reset” xóa cả điều kiện quyền | Rủi ro truy cập trái phép | RLS phải thực thi độc lập tại nguồn/mô hình |
| Trang nguồn và detail dùng snapshot khác | Tổng không khớp dù filter đúng | Hiển thị as-of hoặc dùng cùng release |
| Link sâu chứa mã mà không kiểm tra quyền | Người khác có thể xem dữ liệu trái phép | Kiểm tra quyền ở trang đích và nguồn |
| Trang chi tiết tải tất cả giao dịch | Chậm, khó đọc, rò rỉ dữ liệu | Filter bắt buộc, giới hạn kết quả, phân trang |
| Trạng thái “không có dữ liệu” thay cho lỗi | Người dùng tưởng không phát sinh giao dịch | Phân biệt lỗi tải, thiếu dữ liệu, thiếu quyền |
| Không kiểm thử trên dữ liệu biên | Giao dịch nhiều dòng và phân cấp đổi nghĩa làm KPI sai | Bộ test nhiều dòng/đơn, thiếu dimension, SCD và quyền |

## 16. Ghi nhớ

**Drill-down** đưa người dùng xuống cấp thấp hơn của một phân cấp hợp lệ; **drill-up** quay lên; **drill-through** mở trang bằng chứng theo bộ lọc/khóa đã chọn; còn **đường dẫn phân tích** nối các câu hỏi kinh doanh qua nhiều chiều dữ liệu, có thể kết hợp lọc chéo, đổi chiều và điều hướng. Tính đúng của hành trình phụ thuộc vào **grain, khóa, phạm vi bộ lọc, mốc dữ liệu, quyền và quy tắc tổng hợp** chứ không chỉ vào nút bấm.

Khi thiết kế trên Excel, Power BI, Tableau hoặc Looker, hãy làm rõ **người dùng đang ở đâu, đang xem dữ liệu nào, có thể đi tiếp ra sao và làm thế nào quay lại mà không mất ngữ cảnh**. Mỗi bước phải đối soát được từ KPI tổng quan đến chi tiết, đồng thời bảo vệ dữ liệu và không tự tạo Target hoặc số liệu ở những cấp mà nguồn chưa cung cấp.
