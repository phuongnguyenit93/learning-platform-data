# Đối chiếu mã danh mục và xử lý bản ghi không ánh xạ được

Trong một hệ thống **Business Intelligence (BI)**, các giao dịch bán hàng, tồn kho hoặc chăm sóc khách hàng thường lưu **mã danh mục** để chỉ đến sản phẩm, cửa hàng, khách hàng, kênh bán hoặc nhóm chi phí. Dữ liệu nguồn có thể dùng cùng một đối tượng nhưng nhiều loại mã khác nhau; có mã không tồn tại trong danh mục, có mã vừa được thêm, bị đổi nghĩa hoặc được tái sử dụng. Nếu liên kết sai, dashboard vẫn có thể chạy nhưng **doanh thu theo nhóm hàng, số khách hàng, số cửa hàng hoặc tồn kho** sẽ sai lệch.

**Đối chiếu mã danh mục (reference/master data mapping)** là quá trình liên hệ mã ở hệ thống nguồn với **định danh chuẩn được quản trị** và phiên bản phù hợp với thời điểm nghiệp vụ. **Bản ghi không ánh xạ được (unmapped record)** là bản ghi có mã không tìm được **đúng một** kết quả phù hợp theo các quy tắc đã phê duyệt. Ngoài trường hợp không có kết quả, cần quản lý riêng trường hợp **nhiều kết quả cùng phù hợp (ambiguous mapping)**: cả hai đều không thể tùy tiện phân loại như dữ liệu sạch.

Mục tiêu của bài học là thiết kế quy trình làm sạch giúp người xây báo cáo bằng **Excel, Power BI, Tableau hoặc Looker** biết **mã nào đã được xác minh, mã nào cần xử lý, tổng tiền có bị mất hay nhân bản không, khi sửa mapping thì báo cáo lịch sử thay đổi ra sao**.

## 1. Hiểu vai trò của mã danh mục trong báo cáo

Ví dụ một dòng bán từ POS có mã sản phẩm **P001** và doanh thu sau chiết khấu **230.000 VND**. Báo cáo cần nhóm theo **Phụ kiện**. Để chuyển từ mã P001 sang nhóm hàng, thường có ít nhất hai quan hệ:

~~~text
Dòng bán của POS
source_system = POS_A
source_product_code = P001
        |
        | Đối chiếu mã theo hệ thống nguồn, ngày hiệu lực
        v
Bảng ánh xạ mã
(POS_A, P001) -> SKU001
        |
        | Liên kết danh mục sản phẩm chuẩn
        v
Sản phẩm chuẩn
SKU001 -> Bình nước -> Phụ kiện
        |
        v
Báo cáo doanh thu theo nhóm hàng
~~~

Ba khái niệm không nên nhập làm một:

- **Mã nguồn (source code):** định danh mà một hệ thống nghiệp vụ tạo hoặc sử dụng; ví dụ P001 trong POS_A.
- **Mã chuẩn (canonical/business key):** định danh sản phẩm được toàn tổ chức đồng ý dùng để nối các nguồn; ví dụ SKU001.
- **Khóa kỹ thuật của dimension (surrogate key):** khóa của một dòng trong bảng chiều phân tích, có thể khác nhau giữa các phiên bản lịch sử của cùng SKU001.

Một **mã chuẩn** có thể nhận ánh xạ từ nhiều mã nguồn, ví dụ POS_A/P001 và POS_B/0007 đều là SKU001. Nhưng một **mã nguồn tại cùng phạm vi và thời điểm** không được tự nối tới hai sản phẩm chuẩn khác nhau khi yêu cầu một sản phẩm duy nhất.

**Mã danh mục không chỉ là mã sản phẩm.** Các kỹ thuật trong bài còn áp dụng cho mã cửa hàng giữa ERP và POS, mã nhân viên, trạng thái giao dịch, nhóm chi phí, ngành hàng, mã địa bàn hoặc mã khách hàng giữa CRM và các kênh bán.

## 2. Những nguyên nhân khiến mã không ánh xạ được

| Nhóm nguyên nhân | Dấu hiệu | Điều cần xác minh |
|---|---|---|
| Danh mục chưa đồng bộ | Giao dịch có mã mới nhưng bảng mapping chưa có | Thời điểm tạo mã và lịch đồng bộ danh mục |
| Khác hệ thống định danh | POS_A dùng P001, POS_B dùng 0007 cho cùng sản phẩm | Hệ thống phát sinh mã, quy tắc chuyển mã |
| Khác định dạng kỹ thuật | Khoảng trắng, chữ hoa/thường, encoding, số 0 đầu | Chuẩn hóa nào được nguồn phê duyệt, có nguy cơ đụng mã không |
| Mã hết hiệu lực hoặc được tái sử dụng | Mã từng đúng nhưng không còn phù hợp ở ngày giao dịch | Khoảng hiệu lực và lịch sử sử dụng mã |
| Sai hoặc thiếu mã tại nguồn | Trống, NULL, ký tự không hợp lệ, mã không tồn tại | Giao dịch gốc, quy tắc sửa nguồn, người chịu trách nhiệm |
| Xung đột quy tắc mapping | Hai bản ghi mapping đồng thời hợp lệ cho cùng mã | Phiên bản, khoảng hiệu lực, quyền phê duyệt |
| Không tương đương đơn vị | Mã thùng hoặc combo được gán thẳng với mã sản phẩm lẻ | Đơn vị tính, thành phần combo, hệ số quy đổi |
| Lỗi kết hợp dữ liệu | JOIN thiếu source_system hoặc ngày hiệu lực | Grain, khóa ghép và điều kiện JOIN |

Không nên tự động coi mọi trường hợp là lỗi nhập liệu. Nhiều trường hợp là **độ trễ cập nhật dữ liệu chủ**, vấn đề **chính sách lịch sử** hoặc **thiết kế khóa**.

### Giữ nguyên bản gốc trước khi chuẩn hóa

Mã **0007** là chuỗi có bốn ký tự; nếu Excel tự chuyển thành số **7**, quan hệ tới danh mục có thể bị phá vỡ. Nên lưu cả:

- **source_product_code_raw:** giá trị nhận từ nguồn, giữ nguyên để truy vết.
- **source_product_code_normalized:** giá trị sau những phép chuẩn hóa đã được đồng ý, dùng để đối chiếu.
- **source_system:** phạm vi nguồn sinh mã.
- **business_date / event_time:** thời điểm dùng để chọn phiên bản mapping.

Các phép như bỏ khoảng trắng hai đầu hay chuẩn hóa Unicode có thể hữu ích, nhưng phải **thử nguy cơ gộp hai mã hợp lệ thành một**. Không mặc định bỏ số 0 đầu, loại ký tự đặc biệt hay chuyển chữ hoa thành chữ thường nếu hệ thống nguồn coi chúng là khác nhau.

## 3. Thiết kế bảng ánh xạ có kiểm soát

Một bảng **product_code_map** ở môi trường có nhiều hệ thống nguồn có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| source_system | Hệ thống phát sinh mã, ví dụ POS_A, POS_B |
| source_product_code | Mã đã chuẩn hóa trong phạm vi hệ thống nguồn |
| canonical_product_id | Mã sản phẩm chuẩn, ví dụ SKU001 |
| valid_from | Thời điểm đầu của khoảng mapping có hiệu lực |
| valid_to | Thời điểm kết thúc, để NULL nếu chưa xác định |
| mapping_status | DRAFT, APPROVED, REVOKED hoặc trạng thái đã quy định |
| mapping_reason | Vì sao xác định hai mã biểu thị cùng đối tượng |
| evidence_reference | Chứng cứ nguồn/danh mục hoặc yêu cầu đã xác nhận |
| approved_by / approved_at | Người phê duyệt và thời điểm duyệt |
| mapping_version | Phiên bản để truy vết thay đổi và phát hành lại |

**Quy tắc về thời gian:** có thể dùng khoảng nửa mở **[valid_from, valid_to)**, tức hiệu lực từ mốc đầu **đến trước** mốc cuối. Nếu dữ liệu tính theo ngày, phải thống nhất ngày địa phương hay UTC; nếu mã thay đổi giữa ngày, cần độ chính xác thời gian phù hợp.

**Bất biến quan trọng:** với một bộ **(source_system, source_product_code, thời điểm nghiệp vụ)** chỉ có **một ánh xạ APPROVED có hiệu lực** nếu một dòng giao dịch chỉ được phép thuộc một sản phẩm chuẩn. Hai mã nguồn khác nhau dẫn về cùng SKU chuẩn là được; hai phiên bản mapping cùng hiệu lực cho một mã nguồn thì phải xử lý xung đột.

Nên kiểm tra rằng **canonical_product_id** thực sự tồn tại và có ý nghĩa trong danh mục chuẩn. Một mapping trỏ tới SKU đã bị xóa/không hợp lệ cũng chưa phải kết quả đã kiểm chứng.

### Lịch sử nhóm hàng nằm ở đâu?

Giả sử SKU001 đổi từ **Phụ kiện** sang **Đồ gia dụng** vào 01/12/2026. Mapping POS_A/P001 → SKU001 có thể **không cần đổi**, vì sản phẩm vẫn là một đối tượng. Thay vào đó, dimension sản phẩm cần quản lý **nhóm hàng theo thời gian** nếu báo cáo dùng nhóm tại lúc bán.

Ngược lại, nếu mã nguồn **P001 được tái sử dụng cho một sản phẩm khác** từ ngày 01/12, bản thân bảng mapping cần hai khoảng hiệu lực khác nhau. Phân biệt hai tình huống để không viết lại sai lịch sử.

## 4. Ví dụ thực tế: đối chiếu mã từ hai hệ thống POS

Một nhà bán lẻ có hai hệ thống **POS_A** và **POS_B**. Dữ liệu bán hàng dưới đây là tình huống **giả định phục vụ học tập**, không phải số liệu của doanh nghiệp thực. Các dòng đều đã thanh toán và thuộc **ngày kinh doanh 06/11/2026 theo Asia/Ho_Chi_Minh**, chưa tính thuế và phí vận chuyển. Đơn giá và chiết khấu đều là VND.

### 4.1. Bảng giao dịch đã chuẩn hóa số tiền

| Hệ thống | Mã dòng | Mã sản phẩm nguồn | Số lượng | Đơn giá (VND) | Chiết khấu (VND) | Giá trị bán (VND) |
|---|---|---|---:|---:|---:|---:|
| POS_A | O201-1 | P001 | 2 | 120.000 | 10.000 | 230.000 |
| POS_A | O202-1 | P002 | 1 | 350.000 | 0 | 350.000 |
| POS_B | B101-1 | 0007 | 1 | 150.000 | 0 | 150.000 |
| POS_B | B102-1 | 0008 | 1 | 80.000 | 0 | 80.000 |
| POS_B | B103-1 | 0099 | 2 | 90.000 | 10.000 | 170.000 |
| POS_A | O203-1 | P003 | 1 | 200.000 | 0 | 200.000 |
| **Tổng** | **6 dòng** | | **8** | | | **1.180.000** |

Công thức giá trị bán của dòng là **số lượng × đơn giá − chiết khấu**. Ví dụ, O201-1 = 2 × 120.000 − 10.000 = **230.000 VND**; B103-1 = 2 × 90.000 − 10.000 = **170.000 VND**.

Vì đây là **dòng bán**, các trường hợp hoàn tiền sẽ cần sự kiện/quy tắc khác để hình thành doanh thu thuần sau hoàn. Bài này tập trung vào **đối chiếu mã danh mục**, nên giá trị 1.180.000 VND là **tổng giá trị bán sau chiết khấu**, chưa trừ hoàn.

### 4.2. Mapping đã được phê duyệt tại thời điểm kiểm tra

| source_system | source_product_code | canonical_product_id | Tên sản phẩm chuẩn | Nhóm hàng | Hiệu lực từ |
|---|---|---|---|---|---|
| POS_A | P001 | SKU001 | Bình nước | Phụ kiện | 01/01/2026 |
| POS_A | P002 | SKU002 | Áo khoác | Thời trang | 01/01/2026 |
| POS_B | 0007 | SKU001 | Bình nước | Phụ kiện | 01/01/2026 |
| POS_B | 0008 | SKU003 | Bút ghi chú | Văn phòng | 01/01/2026 |

Giả định các bản ghi trên đều **APPROVED**, hiệu lực đến sau ngày 06/11/2026 và mỗi mã có đúng một kết quả. Không có mapping đã duyệt cho **POS_B/0099** và **POS_A/P003**.

### 4.3. Kết quả LEFT JOIN

| Dòng giao dịch | Giá trị bán (VND) | Kết quả ánh xạ | Nhóm hiển thị tạm thời |
|---|---:|---|---|
| O201-1 | 230.000 | SKU001 | Phụ kiện |
| O202-1 | 350.000 | SKU002 | Thời trang |
| B101-1 | 150.000 | SKU001 | Phụ kiện |
| B102-1 | 80.000 | SKU003 | Văn phòng |
| B103-1 | 170.000 | **UNMAPPED** | Chưa phân loại |
| O203-1 | 200.000 | **UNMAPPED** | Chưa phân loại |
| **Tổng** | **1.180.000** | **4 matched, 2 unmapped** | |

Số liệu kiểm soát:

- **Giá trị đã ánh xạ** = 230.000 + 350.000 + 150.000 + 80.000 = **810.000 VND**.
- **Giá trị chưa ánh xạ** = 170.000 + 200.000 = **370.000 VND**.
- **Kiểm tra bảo toàn giá trị** = 810.000 + 370.000 = **1.180.000 VND**.
- **Tỷ lệ dòng đã ánh xạ** = 4/6 × 100% ≈ **66,67%**.
- **Tỷ lệ giá trị chưa ánh xạ** = 370.000/1.180.000 × 100% ≈ **31,36%**.

Nếu chỉ dùng **INNER JOIN**, hai dòng chưa ánh xạ biến mất và báo cáo có thể hiển thị doanh thu **810.000 VND** thay vì **1.180.000 VND**, thiếu **370.000 VND**. Ngược lại, nếu một mã nguồn khớp hai dòng mapping, báo cáo có thể **nhân đôi** tiền. Vì vậy cần vừa giữ bản ghi chưa ánh xạ, vừa kiểm tra **đúng một** bản ghi mapping cho mỗi giao dịch.

## 5. Quy trình đối chiếu mã theo từng bước

### Bước 1 — Chốt grain và khóa giao dịch

Trước khi JOIN, xác nhận một dòng đại diện cho **một dòng sản phẩm trong một đơn bán**. Có thể dùng khóa **(source_system, source_line_id)** nếu đã xác minh tính duy nhất. Khi một nguồn có source_line_id chỉ duy nhất trong mỗi cửa hàng, cần bổ sung **store_id**. Không được dùng mã sản phẩm làm khóa duy nhất của giao dịch vì nhiều giao dịch có thể bán cùng sản phẩm.

### Bước 2 — Chuẩn hóa mã theo quy tắc được duyệt

Đọc mã dưới dạng **chuỗi**, giữ số 0 đầu, lưu mã gốc, áp dụng các phép chuyển đổi đã được chủ nguồn chấp thuận. Ví dụ:

- POS_B gửi **" 0007 "**, có thể bỏ khoảng trắng hai đầu nếu nguồn xác nhận khoảng trắng là lỗi kỹ thuật.
- **"0007"** không tự biến thành **"7"** vì đây có thể là mã khác.
- Hai hệ thống cùng dùng **P001** không có nghĩa cùng sản phẩm: phạm vi của mã là **source_system + source_product_code**.

Trước khi đưa quy tắc chuẩn hóa vào vận hành, kiểm tra số mã nguồn phân biệt trước và sau chuyển đổi. Nếu hai mã hợp lệ bị gộp, dừng và sửa quy tắc.

### Bước 3 — Lấy mapping đúng phiên bản

Chọn những bản ghi mapping **APPROVED**, khớp hệ thống nguồn, mã đã chuẩn hóa và **khoảng hiệu lực bao phủ thời điểm giao dịch**. Nếu mapping chỉ có hiệu lực từ 01/12, không được dùng cho giao dịch tháng 11 trừ khi chủ nghiệp vụ xác nhận hiệu lực hồi tố.

### Bước 4 — Phân loại kết quả

Từng dòng giao dịch cần có trạng thái rõ ràng:

| Trạng thái | Ý nghĩa | Hành động mặc định có kiểm soát |
|---|---|---|
| **MATCHED** | Đúng một mã chuẩn hợp lệ | Chuyển sang curated sau các kiểm tra khác |
| **MISSING_CODE** | Trường mã nguồn NULL/trống hoặc không đọc được | Yêu cầu bổ sung từ nguồn, kiểm tra tính hợp lệ của giao dịch |
| **UNMAPPED** | Mã có giá trị nhưng không có mapping hợp lệ | Đưa vào danh sách ngoại lệ và yêu cầu tra soát |
| **AMBIGUOUS** | Có trên một mapping hợp lệ tại cùng thời điểm | Chặn tự phân nhóm; xử lý xung đột mapping |
| **EXPIRED_OR_NOT_YET_VALID** | Có mapping nhưng không hợp lệ theo thời gian sự kiện | Xem lịch sử mã và ngày hiệu lực |
| **INVALID_TARGET** | Mapping trỏ tới mã chuẩn không còn hợp lệ/không có | Sửa mapping hoặc danh mục chuẩn; không coi là MATCHED |

Không gộp **UNMAPPED** với **AMBIGUOUS**. Một bên thiếu căn cứ, một bên có căn cứ mâu thuẫn; quy trình xử lý khác nhau.

### Bước 5 — Đối soát và đưa vào báo cáo theo chính sách

Phải làm rõ **bản ghi có hợp lệ về giao dịch hay không**, tách khỏi câu hỏi **đã biết nhóm sản phẩm chưa**. Nếu POS xác nhận tiền bán hợp lệ nhưng chưa tìm được danh mục, doanh nghiệp có thể chọn hiển thị giá trị trong nhóm **“Chưa phân loại”** để tổng tiền không bị mất, kèm cảnh báo mức thiếu. Nếu chính sách chất lượng yêu cầu 100% sản phẩm phải được xác định, có thể **chặn xuất bản báo cáo chính thức**.

Không tự ý xóa giao dịch để làm tỷ lệ mapping đạt 100%. Nếu bản ghi thiếu cả khóa giao dịch hoặc tiền không đối soát được, cần cách ly theo quy tắc chất lượng riêng; việc giữ doanh thu vào nhóm “Chưa phân loại” không thay thế kiểm tra tính hợp lệ của tiền.

### Bước 6 — Phân công xử lý và cập nhật mapping

Gắn bản ghi chưa ánh xạ với nguồn, chủ danh mục, người xử lý, hạn xử lý và bằng chứng. Mapping mới cần kiểm tra **đúng đối tượng, đúng thời điểm hiệu lực, không trùng/conflict**, rồi mới duyệt.

### Bước 7 — Tái xử lý, đối soát và công bố

Sau khi sửa mapping, chạy lại những kỳ/dòng bị ảnh hưởng theo cách **idempotent** (chạy lại không sinh thêm bản ghi). Đối soát số dòng, tổng tiền và số lượng theo nhóm; ghi phiên bản và lý do thay đổi để giải thích báo cáo trước/sau.

## 6. SQL mẫu để tìm giao dịch chưa ánh xạ

Giả định hai bảng:

- **stg_sales_line:** source_system, source_line_id, source_product_code, business_date, sale_value_vnd. Mỗi (source_system, source_line_id) là một dòng bán duy nhất.
- **product_code_map:** source_system, source_product_code, canonical_product_id, valid_from, valid_to, mapping_status. valid_from có hiệu lực, valid_to không bao gồm mốc cuối và có thể NULL.

Các truy vấn sau là minh họa SQL tương đối phổ biến; kiểu DATE và cú pháp tùy hệ quản trị có thể cần chỉnh. Trước khi sử dụng trong báo cáo chính thức, cần xác nhận khóa, trạng thái và lịch sử đúng với nguồn thực tế.

### 6.1. Kiểm tra số mapping phù hợp của từng dòng

~~~sql
SELECT
    s.source_system,
    s.source_line_id,
    s.source_product_code,
    COUNT(m.canonical_product_id) AS mapping_matches
FROM stg_sales_line AS s
LEFT JOIN product_code_map AS m
    ON s.source_system = m.source_system
   AND s.source_product_code = m.source_product_code
   AND s.business_date >= m.valid_from
   AND (s.business_date < m.valid_to OR m.valid_to IS NULL)
   AND m.mapping_status = 'APPROVED'
GROUP BY
    s.source_system,
    s.source_line_id,
    s.source_product_code
HAVING COUNT(m.canonical_product_id) <> 1;
~~~

- **mapping_matches = 0:** không có mapping được duyệt phù hợp với ngày sự kiện; cần phân biệt mã thiếu, chưa có mã và mapping hết hiệu lực.
- **mapping_matches > 1:** có nhiều bản ghi mapping phù hợp; phải sửa xung đột trước khi JOIN phục vụ KPI.
- **mapping_matches = 1:** đạt điều kiện số lượng mapping, nhưng vẫn cần kiểm tra mã chuẩn tồn tại, hợp lệ và được phép sử dụng.

Nếu dòng nguồn có cùng khóa xuất hiện hai lần, truy vấn có thể đếm sai số ứng viên; phải kiểm tra **khóa duy nhất của staging** trước.

### 6.2. Lấy danh sách mã chưa có mapping

Chỉ dùng truy vấn này sau khi xác nhận không có mapping xung đột ở bước 6.1:

~~~sql
SELECT
    s.source_system,
    s.source_line_id,
    s.source_product_code,
    s.business_date,
    s.sale_value_vnd
FROM stg_sales_line AS s
LEFT JOIN product_code_map AS m
    ON s.source_system = m.source_system
   AND s.source_product_code = m.source_product_code
   AND s.business_date >= m.valid_from
   AND (s.business_date < m.valid_to OR m.valid_to IS NULL)
   AND m.mapping_status = 'APPROVED'
WHERE m.canonical_product_id IS NULL;
~~~

Đây là kiểu **LEFT JOIN anti-match**: giữ mọi dòng bán ở phía trái, sau đó lấy những dòng không tìm được đối tượng phía phải. **Đặt điều kiện hiệu lực và trạng thái APPROVED trong mệnh đề ON**, không chuyển tùy tiện xuống WHERE, vì có thể khiến LEFT JOIN bị biến thành lọc mất dòng chưa ánh xạ.

Nếu có mapping chứa canonical_product_id NULL, cần coi đó là dữ liệu mapping lỗi, không phải mapping hợp lệ. Nên có kiểm tra ràng buộc NOT NULL hoặc tách trạng thái **INVALID_TARGET**.

### 6.3. Tổng hợp tác động giá trị

Khi đã bảo đảm mapping phù hợp là duy nhất, có thể tính:

~~~sql
SELECT
    COUNT(*) AS total_lines,
    SUM(CASE WHEN m.canonical_product_id IS NULL THEN 1 ELSE 0 END)
        AS unmapped_lines,
    SUM(s.sale_value_vnd) AS total_sale_value_vnd,
    SUM(CASE WHEN m.canonical_product_id IS NULL
             THEN s.sale_value_vnd ELSE 0 END) AS unmapped_value_vnd
FROM stg_sales_line AS s
LEFT JOIN product_code_map AS m
    ON s.source_system = m.source_system
   AND s.source_product_code = m.source_product_code
   AND s.business_date >= m.valid_from
   AND (s.business_date < m.valid_to OR m.valid_to IS NULL)
   AND m.mapping_status = 'APPROVED';
~~~

Không dùng tổng này khi mapping còn xung đột, vì nhiều dòng bên phải có thể **nhân doanh thu**. Các phép tổng hợp cũng cần lọc cùng kỳ, trạng thái bán và đơn vị tiền tệ như KPI chính thức.

## 7. Cách xử lý bản ghi chưa ánh xạ: giữ, cách ly hay chặn báo cáo?

Không có một quy tắc áp dụng cho mọi KPI. Quyết định cần dựa trên **chất lượng giao dịch**, **mức độ quan trọng của phân loại** và **điều kiện chấp nhận báo cáo**.

| Trường hợp | Phương án có thể dùng | Điều kiện để chấp nhận |
|---|---|---|
| Giao dịch hợp lệ, thiếu nhóm sản phẩm | Giữ số tiền, gắn nhóm “Chưa phân loại” | Chủ nghiệp vụ chấp thuận, có cảnh báo và theo dõi tỷ lệ |
| Mã mới, danh mục được cập nhật trễ | Tạm gắn UNMAPPED, chờ mapping rồi replay | Có người xử lý, hạn xử lý, cơ chế sửa báo cáo |
| Mã đã hết hiệu lực | Tra lịch sử; sửa khoảng hiệu lực nếu có bằng chứng | Không làm thay đổi lịch sử tùy tiện |
| Một mã trỏ đến nhiều sản phẩm | Chặn phép gắn nhóm; sửa mapping | Không chọn ngẫu nhiên bản ghi đầu tiên |
| Thiếu trường tiền hoặc không xác định giao dịch có hợp lệ | Cách ly khỏi số liệu chính thức theo quy tắc chất lượng | Có nhật ký, ảnh hưởng định lượng và quyết định xử lý |
| Báo cáo bắt buộc đầy đủ nhóm hàng | Chặn phát hành bản chính thức khi ngoại lệ vượt ngưỡng | Ngưỡng và người duyệt được xác định trước |
| Trường danh mục chỉ dùng cho phân tích phụ | Có thể phát hành phần không phụ thuộc trường đó | Không tuyên bố báo cáo phân nhóm đã đầy đủ |

**Nhóm “Chưa phân loại” là một trạng thái chất lượng, không phải sản phẩm thật.** Một dimension có thể có dòng kỹ thuật “Unknown” để giữ tính toàn vẹn JOIN; cần lưu thêm trạng thái mapping, mã gốc và lý do ngoại lệ. Không dùng một khóa Unknown để che xung đột mà không có cách truy ra nguồn.

### Những KPI nào bị ảnh hưởng?

- **Doanh thu tổng:** có thể vẫn đúng nếu giữ đầy đủ các giao dịch đã kiểm chứng, kể cả chưa phân loại.
- **Doanh thu theo nhóm hàng:** thiếu một phần ở các nhóm biết tên; “Chưa phân loại” phải được hiển thị riêng.
- **Tỷ trọng nhóm hàng:** mẫu số/tử số phải được định nghĩa rõ. Loại nhóm Unknown khỏi mẫu số làm tỷ trọng các nhóm đã biết tăng lên; cần ghi nhãn phạm vi.
- **Số sản phẩm duy nhất:** không thể tính chính xác theo mã chuẩn nếu nhiều mã nguồn chưa ánh xạ; không dùng số mã nguồn thay cho số sản phẩm chuẩn.
- **Tồn kho theo SKU:** mã thiếu có thể khiến số lượng bị loại khỏi nhóm hoặc đếm sai SKU; phải chốt đơn vị, kho và thời điểm snapshot.

## 8. Đo lường chất lượng mapping

Một dashboard giám sát dữ liệu nên có cả **tỷ lệ theo dòng** và **tỷ lệ theo giá trị kinh doanh**, vì vài dòng chưa ánh xạ có thể chiếm phần lớn doanh thu.

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| Tỷ lệ dòng MATCHED | Số dòng có đúng một mapping hợp lệ ÷ tổng dòng hợp lệ × 100% | Mức bao phủ giao dịch theo dòng |
| Tỷ lệ giá trị chưa ánh xạ | Tổng giá trị của dòng UNMAPPED ÷ tổng giá trị hợp lệ × 100% | Mức ảnh hưởng đến doanh thu |
| Số mã nguồn chưa ánh xạ | Số cặp (source_system, source_code) khác nhau chưa có mapping | Khối lượng mã cần tra soát |
| Số dòng AMBIGUOUS | Số dòng khớp hơn một mapping | Mức nguy cơ nhân số dòng |
| Tuổi ngoại lệ | Thời điểm kiểm tra − thời điểm phát hiện đầu tiên | Mức chậm xử lý |
| Giá trị điều chỉnh sau mapping | Chênh lệch doanh thu theo nhóm giữa hai phiên bản công bố | Tác động lên báo cáo lịch sử |

**Phải giới hạn cùng phạm vi thời gian và tập giao dịch hợp lệ** khi tính tỷ lệ. Với số tiền có âm/dương như hàng hoàn, tỷ lệ theo giá trị có thể mất ý nghĩa nếu mẫu số là số ròng gần 0; khi đó nên báo cáo riêng **giá trị tuyệt đối của các sự kiện**, số dòng hoặc giá trị bán/hoàn theo nhóm, cùng cách tính được phê duyệt.

Với dữ liệu ở mục 4:

- Số mã nguồn chưa ánh xạ: **2 cặp mã**, là (POS_B, 0099) và (POS_A, P003).
- Tỷ lệ dòng MATCHED: **66,67%**.
- Tỷ lệ giá trị UNMAPPED: **31,36%**.
- Tổng giá trị bán vẫn là **1.180.000 VND** nếu nhóm “Chưa phân loại” được phép dùng.
- Số dòng AMBIGUOUS: **0** theo giả định mapping chỉ có bốn dòng hợp lệ.

Nếu nghiệp vụ đặt mục tiêu minh họa **ít nhất 98% giá trị bán được ánh xạ**, trường hợp 68,64% giá trị đã ánh xạ **không đạt**; đây chỉ là ngưỡng ví dụ, phải được thỏa thuận theo từng báo cáo.

## 9. Sửa mapping và tái xử lý ví dụ

Sau điều tra, **chủ danh mục xác nhận** POS_A/P003 là sản phẩm **SKU004 — Hộp đựng đồ**, thuộc nhóm **Gia dụng**, có hiệu lực từ **01/11/2026**, kèm bằng chứng và người duyệt. Do ngày bán là 06/11, mapping mới phù hợp với giao dịch O203-1. Mã POS_B/0099 vẫn chưa có căn cứ nên tiếp tục để UNMAPPED.

Sau khi duyệt mapping và **xử lý lại đúng tập dòng ảnh hưởng**, kết quả thành:

| Nhóm hàng | Giá trị bán sau cập nhật (VND) |
|---|---:|
| Phụ kiện | 380.000 |
| Thời trang | 350.000 |
| Văn phòng | 80.000 |
| Gia dụng | 200.000 |
| Chưa phân loại | 170.000 |
| **Tổng** | **1.180.000** |

Các phép kiểm tra:

- Giá trị đã ánh xạ mới = **1.010.000 VND** (810.000 + 200.000).
- Giá trị còn chưa ánh xạ = **170.000 VND**, tương đương **14,41%** tổng 1.180.000.
- Tỷ lệ dòng MATCHED mới = **5/6 ≈ 83,33%**.
- **Tổng giá trị bán không đổi:** 1.010.000 + 170.000 = **1.180.000 VND**.

Trường hợp này minh họa một điều quan trọng: **sửa mapping thường thay đổi phân bổ giữa các nhóm, nhưng không nên tự thay đổi tổng tiền giao dịch**. Nếu tổng tiền thay đổi, phải kiểm tra lại số dòng, điều kiện JOIN hoặc có thay đổi nghiệp vụ độc lập nào đã được giải thích.

Nếu mapping mới có hiệu lực từ **07/11/2026** thay vì 01/11, không được áp dụng ngược cho dòng ngày 06/11 chỉ để làm tỷ lệ khớp tăng. Chủ dữ liệu phải xác nhận khoảng hiệu lực đúng hoặc giữ ngoại lệ để điều tra.

### Lưu phiên bản và cách giải thích số liệu cũ

Báo cáo đã công bố trước đó có thể hiển thị **370.000 VND Chưa phân loại**; bản sau khi sửa còn **170.000 VND**. Nên ghi:

- Ngày/giờ áp dụng mapping và ngày hiệu lực nghiệp vụ.
- Phiên bản bảng mapping cùng số yêu cầu/bằng chứng phê duyệt.
- Kỳ dữ liệu và dòng giao dịch đã được xử lý lại.
- Chênh lệch theo nhóm; tổng doanh thu trước và sau.
- Thời điểm công bố lại dashboard và người xác nhận.

Không âm thầm sửa quá khứ nếu báo cáo đã được dùng để ra quyết định hoặc đã gửi chính thức.

## 10. Quản lý ngoại lệ và trách nhiệm

Nên có **danh sách ngoại lệ mapping** để phối hợp giữa chủ danh mục, đội dữ liệu và chủ báo cáo.

| Trường quản lý | Ví dụ giá trị |
|---|---|
| exception_id | EX-20261106-001 |
| first_seen_at | 06/11/2026 10:00 +07:00 |
| source_system / source_code | POS_B / 0099 |
| business_date / source_line_id | 06/11/2026 / B103-1 |
| exception_type | UNMAPPED |
| affected_rows / affected_value_vnd | 1 / 170.000 |
| evidence_link | Đường dẫn bản ghi nguồn hoặc yêu cầu danh mục được phép truy cập |
| owner | Người quản trị danh mục sản phẩm |
| priority / due_at | Theo ngưỡng SLA dữ liệu đã thống nhất |
| investigation_status | OPEN, IN_REVIEW, RESOLVED, REJECTED |
| resolution | Mã chuẩn được duyệt hoặc lý do không thể ánh xạ |
| approved_by / approved_at | Người duyệt và thời điểm |
| mapping_version / replay_run_id | Truy vết sửa mapping và xử lý lại |

Các mã và thời điểm chỉ là ví dụ. Với danh sách thực tế, nên quản lý ngoại lệ ở mức **(source_system, source_code, khoảng hiệu lực)** và liên kết những giao dịch chịu ảnh hưởng; tránh tạo một yêu cầu trùng cho từng giao dịch khi tất cả cùng chung một mã thiếu.

### Phân công xử lý

1. **Chủ hệ thống nguồn:** xác nhận mã có thực, ý nghĩa lúc phát sinh, quy tắc đổi mã hoặc mã hết hiệu lực.
2. **Người quản trị danh mục (data steward):** xác nhận đối tượng chuẩn, đơn vị tính, bằng chứng ánh xạ và khoảng hiệu lực.
3. **Chủ nghiệp vụ/KPI:** phê duyệt quy tắc khi thiếu mapping, ngưỡng cảnh báo và điều kiện báo cáo chính thức.
4. **Đội tích hợp dữ liệu:** kiểm tra nguồn, thực hiện mapping, bắt lỗi conflict, replay và lưu lineage.
5. **Đội BI:** kiểm tra tổng tiền, nhóm hàng, phiên bản chỉ số và cảnh báo trên báo cáo.

**Không dùng suy đoán từ tên gần giống để tự quyết định mã chuẩn** đối với dữ liệu quan trọng. Thuật toán so khớp gần đúng có thể **gợi ý ứng viên**, nhưng kết quả cần được xác nhận theo quy trình khi có nguy cơ gộp nhầm sản phẩm hoặc khách hàng.

## 11. Triển khai bằng Excel, Power Query và các nền tảng BI

### Trong Excel/Power Query

Một quy trình minh họa:

1. Nhập dữ liệu giao dịch và bảng mapping; đặt **mã nguồn là Text** trước khi các giá trị như 0007 bị chuyển thành số.
2. Làm sạch mã theo quy tắc được duyệt và giữ cột mã gốc.
3. Dùng **Merge Queries** với nhiều khóa: source_system và source_product_code; nếu có mapping theo thời gian, cần xử lý điều kiện ngày hiệu lực phù hợp thay vì chỉ JOIN hai cột.
4. Dùng **Left Outer Join** để giữ toàn bộ dòng bán; bung các cột mapping sau khi kiểm tra rằng mỗi dòng chỉ nhận đúng một kết quả.
5. Đặt trạng thái MATCHED/UNMAPPED/AMBIGUOUS; tạo bảng ngoại lệ và đối soát số dòng, tổng tiền trước/sau.
6. Chỉ đưa dữ liệu đã đạt quy tắc vào PivotTable/dashboard; có thể hiển thị “Chưa phân loại” với tỷ lệ ảnh hưởng.

**Cảnh báo:** Một Merge không kiểm soát quan hệ một-nhiều có thể nhân bản giao dịch khi Expand cột mapping. Không nên chỉ so xem bảng có còn cột và số tiền hay không; phải kiểm tra **số dòng và tổng**.

### Trong Power BI

Có thể chuẩn hóa mapping ở Power Query/dataflow, xác lập dimension và fact trong mô hình dữ liệu, dùng measure chung để tính doanh thu. Nếu dùng một dòng dimension **Unknown**, giữ trạng thái và mã nguồn trong lớp kiểm soát để giải thích giá trị chưa phân loại. Quan hệ fact–dimension cần được kiểm tra về tính duy nhất ở phía dimension.

### Trong Tableau hoặc Looker

Có thể dùng nguồn dữ liệu đã chuẩn hóa ở warehouse/data mart, cung cấp dimension nhóm hàng và số đo doanh thu nhất quán. Cần xác định rõ **grain và quan hệ JOIN**; nếu một mã có nhiều mapping cùng hiệu lực, dashboard có thể tổng hợp sai dù công thức doanh thu đúng.

Dù dùng công cụ nào, **quy tắc mapping nên được quản lý và duyệt tập trung**, thay vì viết thủ công nhiều bảng chuyển mã khác nhau ở mỗi dashboard.

## 12. Kiểm tra chất lượng trước khi phát hành báo cáo

Một bộ kiểm tra tối thiểu cho mỗi kỳ:

| Phép kiểm tra | Câu hỏi đạt/chưa đạt |
|---|---|
| Phạm vi giao dịch | Có đủ ngày, nguồn, cửa hàng và trạng thái bán hợp lệ không? |
| Khóa nguồn | Có dòng bán trùng khóa do nạp lại hoặc JOIN không? |
| Tính hợp lệ của mã | Có mã NULL/trống/định dạng sai không? |
| Tính duy nhất mapping | Mỗi giao dịch có tối đa một mapping được duyệt ở thời điểm tương ứng không? |
| Mã đích tồn tại | Mỗi canonical_product_id có dimension record hợp lệ không? |
| Tỷ lệ mapping | Tỷ lệ theo dòng và theo tiền đạt ngưỡng nghiệp vụ chấp nhận không? |
| Bảo toàn tổng | Tổng tiền, số dòng và số lượng hợp lệ trước/sau JOIN có giữ nguyên không? |
| Lịch sử | Giao dịch quá khứ có dùng đúng mapping/nhóm hàng có hiệu lực không? |
| Replay | Chạy lại cùng lô có tạo thêm dòng hoặc đổi tổng không? |
| Công bố | Nếu còn ngoại lệ, báo cáo có nhãn, trạng thái chất lượng và người phê duyệt không? |

**Ngưỡng chặn phải do nghiệp vụ quyết định.** Ví dụ trong một dashboard điều hành theo nhóm sản phẩm, có thể cần gần như toàn bộ giá trị được ánh xạ trước khi công bố chính thức. Nhưng với màn hình theo dõi tổng tiền, việc giữ nhóm “Chưa phân loại” cùng cảnh báo có thể chấp nhận được. Không có tỷ lệ 95%, 98% hay 100% nào tự động phù hợp cho mọi trường hợp.

### Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng INNER JOIN với danh mục | Mất giao dịch chưa ánh xạ, giảm tổng tiền | Dùng LEFT JOIN có kiểm soát và quản lý UNMAPPED |
| Không ghép theo source_system | Trùng mã khác hệ thống dẫn đến phân loại sai | Đưa phạm vi mã vào khóa mapping |
| Loại số 0 đầu | 0007 thành 7, JOIN sai hoặc gộp mã | Lưu mã nguồn dưới dạng chuỗi |
| Chọn dòng mapping đầu tiên | Che conflict và có thể ghép sai sản phẩm | Kiểm tra số mapping và giải quyết AMBIGUOUS |
| Không xét ngày hiệu lực | Sai nhóm hàng hoặc sản phẩm quá khứ | Dùng mapping theo thời điểm nghiệp vụ |
| Đánh đồng mã “Unknown” với sản phẩm thật | Khó truy lỗi và làm sai số SKU | Có trạng thái chất lượng và khóa ngoại lệ riêng |
| Bỏ bản ghi lỗi khỏi báo cáo mà không đo | Tổng tiền sai, thiếu minh bạch | Lưu bảng ngoại lệ, tỷ lệ và tác động giá trị |
| Sửa mapping không chạy lại dữ liệu | KPI theo nhóm vẫn sai | Replay có kiểm soát, đối soát và version |
| Chỉ kiểm tra tỷ lệ theo số dòng | Vài dòng giá trị lớn bị che | Đo tỷ lệ theo giá trị và cả giá trị tuyệt đối |
| Gán mã theo độ giống tên mà không duyệt | Gộp nhầm sản phẩm/khách hàng | Chỉ dùng gợi ý tự động như ứng viên, cần xác minh |

## 13. Bài tập tự kiểm tra

### Bài 1 — Nhận diện loại ngoại lệ

Một hệ thống POS gửi bốn dòng với mã sản phẩm lần lượt: **P001**, **P009**, NULL, **P003**. Bảng mapping đã duyệt chứa P001 → SKU001; P003 có hai dòng mapping **cùng có hiệu lực** nhưng trỏ tới SKU003 và SKU004; P009 chỉ có mapping hết hiệu lực từ trước ngày giao dịch.

Hãy phân loại từng dòng thành MATCHED, MISSING_CODE, EXPIRED_OR_NOT_YET_VALID hoặc AMBIGUOUS. Cho biết mã nào cần bổ sung bằng chứng từ nguồn và mã nào cần sửa xung đột.

### Bài 2 — Đối soát giá trị

Dùng sáu dòng ở mục 4 trước khi bổ sung mapping:

1. Tính tổng giá trị bán sau chiết khấu.
2. Tính giá trị bán đã ánh xạ và chưa ánh xạ.
3. Tính tỷ lệ số dòng MATCHED và tỷ lệ giá trị UNMAPPED.
4. Nếu dashboard chỉ INNER JOIN với bảng mapping, giá trị báo cáo bị thiếu bao nhiêu?
5. Vì sao tổng vẫn có thể sai theo chiều ngược lại nếu bảng mapping có hai dòng hợp lệ cho một mã?

### Bài 3 — Cập nhật mapping có lịch sử

Chủ danh mục xác nhận **POS_A/P003 → SKU004** có hiệu lực từ 01/11/2026. POS_B/0099 chưa được xác nhận. Hãy:

1. Viết kết quả phân nhóm sau khi xử lý lại.
2. Tính giá trị còn chưa ánh xạ và tỷ lệ theo giá trị.
3. Giải thích vì sao tổng 1.180.000 VND phải giữ nguyên.
4. Nêu những thông tin cần lưu vào nhật ký thay đổi và điều kiện không được áp dụng mapping ngược thời gian.

### Bài 4 — Thiết kế quy trình xử lý

Một dashboard doanh thu theo nhóm hàng phải công bố trước **08:00 D+1**. Đến 07:30, còn ba mã sản phẩm chưa xác nhận và một mã có mapping xung đột.

Hãy đề xuất: (a) ai được quyết định phát hành bản sơ bộ; (b) cần hiển thị những cảnh báo nào; (c) vì sao không thể đánh dấu tất cả là “Chưa phân loại” và tự xem là đã giải quyết; (d) cần kiểm tra gì sau khi cập nhật mapping.

### Gợi ý tự đối chiếu

- **Bài 1:** P001 = MATCHED; P009 = EXPIRED_OR_NOT_YET_VALID; NULL = MISSING_CODE; P003 = AMBIGUOUS. P009 cần xác minh thời gian/mã thay thế từ nguồn; P003 cần loại bỏ khoảng hiệu lực chồng lấn hoặc sửa quy tắc theo bằng chứng. NULL cần tra lại giao dịch nguồn.
- **Bài 2:** Tổng **1.180.000 VND**; đã ánh xạ **810.000 VND**; chưa ánh xạ **370.000 VND**; 4/6 = **66,67%** dòng MATCHED; 370.000/1.180.000 ≈ **31,36%** giá trị UNMAPPED. INNER JOIN làm thiếu **370.000 VND**; JOIN 1–nhiều có thể nhân doanh thu khi một dòng khớp nhiều mapping.
- **Bài 3:** Phụ kiện **380.000**, Thời trang **350.000**, Văn phòng **80.000**, Gia dụng **200.000**, Chưa phân loại **170.000 VND**; còn **14,41%** giá trị chưa ánh xạ. Sửa mã danh mục chỉ phân nhóm lại dòng đã có, không tự sửa tiền bán. Cần ghi hiệu lực, bằng chứng, người duyệt, phiên bản mapping, kỳ chịu tác động, replay và kết quả đối soát. Nếu chỉ chứng minh hiệu lực từ 07/11, không được áp dụng cho giao dịch 06/11.
- **Bài 4:** Chủ nghiệp vụ/KPI quyết định có phát hành bản sơ bộ theo chính sách được duyệt; báo rõ giá trị và tỷ lệ chưa ánh xạ, xung đột, mốc cập nhật, phạm vi và người xử lý. AMBIGUOUS là lỗi phân loại có nhiều ứng viên nên không thể coi bằng UNMAPPED đã xử lý; cần sửa mapping và đối soát trước/sau cùng log thay đổi.

**Ghi nhớ:** Làm sạch mã danh mục là một quá trình **xác minh định danh, phạm vi hệ thống, lịch sử hiệu lực và quyết định nghiệp vụ**, không chỉ là ghép hai cột có tên giống nhau. Cần giữ dòng nguồn để đối soát, phát hiện cả **0 và nhiều hơn 1** kết quả mapping, đo ảnh hưởng đến KPI, xử lý ngoại lệ có chủ sở hữu và chạy lại có kiểm soát. Khi làm được điều đó, bảng tính và dashboard BI mới vừa **đúng tổng**, vừa **đúng phân nhóm**, đồng thời có thể giải thích những thay đổi số liệu qua các kỳ.
