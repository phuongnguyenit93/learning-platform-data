# Khảo sát nguồn ERP, CRM, kế toán, vận hành và dữ liệu số

## 1. Khảo sát nguồn dữ liệu để giải quyết vấn đề gì?

Một hệ thống Business Intelligence (BI) chỉ đáng tin cậy khi nhóm triển khai hiểu **dữ liệu được tạo ở đâu, đại diện cho sự kiện gì, được cập nhật như thế nào và có thể đối chiếu với ai**. Cùng một cụm từ “doanh thu tháng này” có thể xuất hiện trong ERP, phần mềm kế toán, hệ thống bán hàng và bảng tính vận hành, nhưng mỗi nguồn có thể ghi nhận **trạng thái, thời điểm và số tiền khác nhau**.

Ví dụ, ERP ghi một đơn có trạng thái đã hoàn tất, hệ thống vận chuyển cho biết đơn chưa giao đến khách, kế toán chưa ghi nhận doanh thu theo chính sách của doanh nghiệp, còn nền tảng quảng cáo báo đã có một chuyển đổi. Các bản ghi đó không nhất thiết mâu thuẫn: chúng mô tả **những sự kiện nghiệp vụ khác nhau**. Nếu sao chép tất cả vào một bảng rồi cộng trực tiếp, dashboard có thể nhân đôi doanh thu hoặc so sánh sai đơn vị.

Trong module **BUSINESS_INTELLIGENCE**, việc khảo sát nguồn là bước đầu để chuẩn hóa chỉ số, thiết kế mô hình dữ liệu, xây bảng tính và dashboard trên Excel, Power BI, Tableau hoặc Looker, kiểm tra kết quả và tổ chức cập nhật báo cáo. Bài này tập trung vào **khảo sát và lập đặc tả nguồn**, chưa cần triển khai một nền tảng tích hợp cụ thể.

Sau bài học, người học có thể:

- Nhận diện loại dữ liệu, đối tượng nghiệp vụ và hạn chế của ERP, CRM, kế toán, vận hành và dữ liệu số.
- Lập danh mục nguồn và hồ sơ từng bảng/API/tệp, gồm khóa, grain, trường thời gian, chủ sở hữu, quyền truy cập và lịch cập nhật.
- Chọn **nguồn có thẩm quyền** cho từng KPI/trường, đồng thời phân biệt dữ liệu gốc, dữ liệu suy ra và dữ liệu do con người nhập.
- Xác định cách nối dữ liệu giữa các hệ thống mà không nhân bản ghi hoặc làm mất lịch sử.
- Đề xuất kiểm tra chất lượng, cách đối soát và một kế hoạch thử nghiệm dữ liệu trước khi phát hành báo cáo.

## 2. Năm nhóm nguồn thường gặp trong một dự án BI

Tên phần mềm không đủ để khẳng định dữ liệu bên trong gồm những gì. Một doanh nghiệp có thể quản lý bán hàng trong ERP, doanh nghiệp khác dùng POS riêng; thông tin giao hàng có thể nằm trong ERP hoặc một hệ thống vận hành độc lập. **Khảo sát theo quy trình nghiệp vụ và bảng/sự kiện thực tế**, rồi mới gắn nhãn hệ thống.

| Nhóm nguồn | Đối tượng, sự kiện thường có | Ví dụ chỉ số hỗ trợ | Những điều cần xác minh |
| --- | --- | --- | --- |
| **ERP (Enterprise Resource Planning)** | Đơn bán, dòng hàng, mua hàng, tồn kho, sản phẩm, nhà cung cấp, đơn vị/cửa hàng | Doanh số đặt hàng, lượng tồn, vòng quay tồn kho, tiến độ mua hàng | Trạng thái đơn; khóa dòng hàng; đơn vị tính; giá trước/sau chiết khấu; lịch sử thay đổi |
| **CRM (Customer Relationship Management)** | Khách hàng, lead, liên hệ, cơ hội bán hàng, giai đoạn pipeline, hoạt động chăm sóc | Lead đủ điều kiện, tỷ lệ chuyển giai đoạn, giá trị pipeline | Lead trùng; quy tắc gộp khách; stage hiện tại hay lịch sử; nguồn lead; quyền xem dữ liệu cá nhân |
| **Kế toán/tài chính** | Chứng từ, bút toán sổ cái, hóa đơn, thanh toán, công nợ, tài khoản kế toán | Doanh thu ghi nhận, chi phí, công nợ, lợi nhuận theo kỳ | Ngày hạch toán; trạng thái khóa sổ; hệ thống tài khoản; VAT; bút toán đảo/điều chỉnh; đơn vị pháp lý |
| **Vận hành** | Đơn giao nhận, lần giao, phiếu xuất kho, hoàn hàng, sự kiện trạng thái, công việc | Tỷ lệ giao đúng hạn, thời gian xử lý đơn, số đơn trễ, tỷ lệ hoàn | Định nghĩa “giao thành công”; một đơn có nhiều kiện/lần giao; dấu thời gian; ngày hứa giao; lý do trả |
| **Dữ liệu số (digital)** | Sự kiện website/app, phiên truy cập, chiến dịch, lượt nhấp, form đăng ký, sự kiện quảng cáo | Phiên truy cập, số lượt gửi form, funnel, chi phí quảng cáo, chuyển đổi theo định nghĩa kênh | Cấu hình tracking; consent; bot; múi giờ; định danh người dùng/phiên; độ trễ; mô hình phân bổ chuyển đổi |

### 2.1. ERP: quy trình và trạng thái quyết định ý nghĩa con số

ERP có thể chứa một đơn bán ở nhiều bảng: đầu đơn (`order_header`), chi tiết sản phẩm (`order_line`), giao hàng, hóa đơn hoặc thanh toán. **Một đơn** có thể có **nhiều dòng sản phẩm**, nhiều lần xuất kho và nhiều lần thanh toán. Vì vậy, `order_id` thường định danh đầu đơn, còn `order_line_id` hoặc cặp `(order_id, line_no)` định danh một dòng hàng.

Khi khảo sát ERP, cần hỏi: thời điểm nào đơn được xem là hoàn tất? Mức tiền bao gồm thuế hay chưa? Chiết khấu ở cấp đơn được phân bổ xuống từng dòng thế nào? Đơn bị hủy/xóa mềm có còn trong API không? Mã sản phẩm và cửa hàng có ổn định theo thời gian không? Với tồn kho, số lượng **tại một thời điểm** khác với tổng nhập/xuất **trong một khoảng**; không cộng các ảnh chụp tồn kho cuối ngày để tạo “tồn kho tháng”.

### 2.2. CRM: trạng thái hiện tại không thay thế lịch sử pipeline

Một lead có thể chuyển từ `NEW → QUALIFIED → OPPORTUNITY → WON/LOST`, được gán lại cho nhân viên khác hoặc gộp với lead trùng. Nếu API chỉ trả `current_stage`, báo cáo “bao nhiêu lead chuyển giai đoạn trong tháng trước?” **không thể suy ra chính xác** từ một ảnh chụp hiện tại. Cần log thay đổi stage, bảng lịch sử hoặc snapshot được lưu theo lịch.

CRM thường lưu email, số điện thoại và nội dung trao đổi khách hàng. Khảo sát phải phân biệt dữ liệu cần cho KPI tổng hợp với dữ liệu nhận diện cá nhân; chỉ yêu cầu trường thật sự cần dùng, áp quyền truy cập và chính sách lưu giữ phù hợp. Không mặc nhiên dùng email làm khóa duy nhất: email có thể đổi, chia sẻ hoặc bị nhập sai.

### 2.3. Kế toán: phân biệt doanh số quản trị và số ghi nhận tài chính

Hệ thống kế toán có thể có **ngày chứng từ**, **ngày hạch toán**, **ngày thanh toán** và **kỳ kế toán**. Một hóa đơn có nhiều dòng; một bút toán có nhiều dòng nợ/có; số liệu có thể tiếp tục được điều chỉnh trước khi khóa sổ. Doanh số đơn hàng trong ERP và doanh thu ghi nhận trong kế toán vì thế **không bắt buộc bằng nhau theo từng ngày**.

Khi khảo sát cần có người hiểu hệ thống tài khoản và nguyên tắc ghi nhận xác định: tài khoản nào tham gia KPI, cách lấy dấu theo nợ/có, bút toán đảo, ngoại tệ, tỷ giá, VAT, công ty pháp nhân và kỳ khóa sổ. Không được cộng mọi dòng sổ cái hoặc mọi dòng hóa đơn rồi gọi đó là doanh thu. Bản đối soát nên giải thích khác biệt do thời điểm ghi nhận, hủy/hoàn, thuế, doanh thu chưa thực hiện hoặc điều chỉnh, tùy quy trình thực tế của tổ chức.

### 2.4. Vận hành: một đối tượng có thể có nhiều sự kiện

Một đơn giao hàng có thể được đóng thành hai kiện, giao hai lần, chuyển đơn vị vận chuyển và trải qua nhiều trạng thái. Nếu chỉ lấy trạng thái mới nhất, nhóm BI tính được “đang ở đâu?” nhưng có thể mất dữ liệu để tính “mất bao lâu từ xác nhận đến giao thành công?”. Hãy khảo sát bảng **sự kiện có timestamp**, khóa `shipment_id`/`package_id`/`event_id` và mối quan hệ với `order_id`.

Với KPI **tỷ lệ giao đúng hạn**, cần xác định ngày/giờ hứa giao, ngày/giờ giao thành công, đơn vị đánh giá là **đơn, kiện hay lần giao**, và cách xử lý đơn chưa đến hạn hoặc chưa giao. Lọc các dòng sự kiện rồi đếm trực tiếp dễ tạo nhiều bản ghi cho một đơn. Một số chỉ số vận hành là ảnh chụp trạng thái *as of* một thời điểm, cần hiển thị thời điểm quan sát.

### 2.5. Dữ liệu số: nhiều sự kiện không đồng nghĩa nhiều người

Dữ liệu website, ứng dụng và quảng cáo có thể chứa `event_id`, `session_id`, `anonymous_id`, `user_id`, `campaign_id` cùng dấu thời gian. **Lượt xem, sự kiện, phiên và người dùng là những grain khác nhau**: 100 sự kiện xem trang không có nghĩa có 100 người truy cập; 12 lần gửi form không nhất thiết là 12 lead hợp lệ.

Nền tảng quảng cáo và công cụ phân tích có thể dùng **cửa sổ ghi nhận chuyển đổi, mô hình phân bổ, lọc bot, lấy mẫu hoặc chính sách xử lý quyền riêng tư** khác nhau. Báo cáo chiến dịch cần nêu nguồn/định nghĩa của từng chỉ số thay vì cố ép số chuyển đổi của nền tảng quảng cáo bằng số đơn hoàn tất trong ERP. Nếu liên kết người dùng giữa web và CRM/ERP, phải có cơ sở nhận dạng đáng tin cậy, sự cho phép phù hợp và cơ chế bảo vệ dữ liệu cá nhân.

## 3. Bắt đầu từ câu hỏi kinh doanh rồi đi ngược tới nguồn

Không nên thu thập tất cả bảng mà doanh nghiệp sở hữu. Trước tiên hãy viết câu hỏi có thể ra quyết định, ví dụ: **“Trong tuần vừa qua, kênh web tạo ra bao nhiêu doanh thu thuần và có bao nhiêu đơn đã giao thành công?”**. Sau đó phân rã thành KPI, grain, bộ lọc và trường cần thiết.

| Câu hỏi con | Đơn vị quan sát (*grain*) | Nguồn cần khảo sát | Cạm bẫy thường gặp |
| --- | --- | --- | --- |
| Có bao nhiêu đơn web đã hoàn tất? | Một đơn (`order_id`) | ERP/POS | Một đơn có nhiều dòng sản phẩm |
| Doanh thu thuần web là bao nhiêu? | Một đơn hoặc một dòng bán có phân bổ tiền hoàn | ERP/POS + nguồn hoàn tiền | Nhầm doanh thu gộp với doanh thu thuần; cộng trùng do join |
| Bao nhiêu đơn hoàn tất đã giao thành công? | Một đơn có trạng thái giao tại thời điểm chốt | Hệ thống vận hành | Nhiều kiện/nhiều sự kiện mỗi đơn |
| Bao nhiêu lead có nguồn từ web? | Một lead được định nghĩa duy nhất | CRM | Lead trùng, dữ liệu gán nguồn thiếu hoặc đổi |
| Website có bao nhiêu phiên? | Một phiên (`session_id`) theo quy tắc tracking | Công cụ phân tích số | Không tương đương số người hay số đơn |
| Số doanh thu trên sổ kế toán có khớp? | Chứng từ/bút toán và kỳ hạch toán | Kế toán | Khác chính sách và thời điểm ghi nhận |

Mỗi KPI cần **một định nghĩa quản trị được phê duyệt** và danh sách nguồn đóng góp. Nguồn được gọi là *system of record* cho một trường khi tổ chức thống nhất hệ thống đó là nơi quản lý chính thức giá trị trường ấy. Chẳng hạn, CRM có thể là nguồn chính cho giai đoạn lead, ERP cho trạng thái đơn, kế toán cho số liệu ghi nhận tài chính và nền tảng vận hành cho mốc giao hàng thực tế. Không nhất thiết một hệ thống là nguồn chính cho tất cả KPI.

## 4. Lập hồ sơ nguồn dữ liệu (*source profiling*)

Khảo sát hiệu quả phải tạo được một hồ sơ mà người xây pipeline, người kiểm thử và chủ sở hữu nghiệp vụ có thể cùng đọc. Đối với mỗi bảng, tệp hoặc endpoint API, ghi tối thiểu:

| Nhóm thông tin | Nội dung cần ghi | Ví dụ minh họa |
| --- | --- | --- |
| Danh tính và người phụ trách | Hệ thống, môi trường, đối tượng, chủ sở hữu nghiệp vụ/kỹ thuật | `ERP_PROD`, bảng `sales_order`, phụ trách vận hành bán hàng |
| Mục đích | Sự kiện nào tạo bản ghi, ai dùng | Một đơn được tạo khi nhân viên xác nhận giao dịch |
| Grain và khóa | Một dòng là gì, khóa chính, khóa ngoại | `order_id` duy nhất cho đầu đơn; `order_line_id` cho dòng hàng |
| Trường và kiểu | Tên cột, kiểu, đơn vị, null, enum và quy tắc diễn giải | `gross_amount_excl_vat` là VND chưa VAT |
| Thời gian | Thời điểm phát sinh, cập nhật, hạch toán, múi giờ | `created_at_utc`, `updated_at_utc`; quy về ngày tại Việt Nam |
| Lịch sử và thay đổi | Insert/update/delete, xóa mềm, version, snapshot, CDC | Đơn bị hủy vẫn lưu với `status=CANCELLED` |
| Kết nối và giới hạn | SQL, API, file, webhook; quyền, giới hạn tải, phân trang | API phân trang, giới hạn theo phút, token chỉ đọc |
| Độ mới và quy mô | Lịch cập nhật, độ trễ, số bản ghi/ngày, lịch sử giữ lại | Nạp mỗi 2 giờ; dữ liệu nguồn lưu 24 tháng |
| Chất lượng và bảo mật | Tỷ lệ null/trùng, khóa thiếu, PII, phân quyền, retention | `customer_email` là PII; chỉ cần mã khách đã bảo vệ |
| Đối soát và tiêu chí chấp nhận | Tổng kiểm soát, kỳ thử, người xác nhận | So số đơn hợp lệ và tổng tiền theo ngày với báo cáo nguồn |

**Không dùng các giá trị ví dụ trên như thuộc tính mặc định của mọi ERP/CRM.** Mỗi dự án phải xác nhận tên trường, quyền truy cập, định dạng tiền và lịch sử thực tế.

### 4.1. Quy trình phỏng vấn chủ nguồn và người dùng báo cáo

Có thể triển khai một buổi khảo sát theo thứ tự:

1. **Vẽ quy trình nghiệp vụ:** điều gì tạo đơn/lead/chứng từ/sự kiện, trạng thái nào làm thay đổi KPI?
2. **Chọn nguồn chính:** dữ liệu nào được người nghiệp vụ dùng để chốt số; khi hai nguồn lệch thì ai giải thích và phê duyệt?
3. **Lấy một vài bản ghi mẫu:** xem đủ trường của đơn thường, đơn hủy, đơn nhiều dòng, hoàn tiền và trường hợp cập nhật muộn.
4. **Kiểm tra grain và quan hệ:** khóa nào là duy nhất, quan hệ một–nhiều nào có thể nhân dòng, khóa có tái sử dụng qua công ty/chi nhánh không?
5. **Hỏi về thời gian:** ai đặt múi giờ, nguồn có cập nhật hồi tố không, có khóa sổ/chốt kỳ không, lịch sử trước thời điểm triển khai có đủ không?
6. **Xác định đường truy cập và vận hành:** truy vấn, API hay xuất file; ai cấp quyền; ai nhận cảnh báo khi đổi schema hoặc lỗi đồng bộ?
7. **Chốt phép đối soát và giới hạn:** số nào phải bằng nhau, số nào có thể lệch do nghiệp vụ, điều gì ngoài phạm vi giai đoạn đầu?

Một câu hỏi thực tế rất hữu ích: **“Bạn hãy chỉ ra một giao dịch đã bị hủy hoặc được hoàn tiền và cho biết nó đi qua những hệ thống nào.”** Giao dịch ngoại lệ thường phơi bày sự khác biệt về trạng thái và thời điểm mà việc xem vài bản ghi “đẹp” không phát hiện được.

### 4.2. Phép kiểm tra dữ liệu khám phá (*data profiling*)

Trước khi thiết kế mô hình BI, thực hiện phép kiểm tra trên mẫu đại diện hoặc kỳ đã chốt:

| Chiều chất lượng | Kiểm tra | Ý nghĩa khi thất bại |
| --- | --- | --- |
| **Đầy đủ (completeness)** | `COUNT(*)`, số dòng thiếu khóa/thời gian/trường bắt buộc | Không đủ dữ liệu để nối hoặc tính KPI |
| **Duy nhất (uniqueness)** | `COUNT(*)` so với `COUNT(DISTINCT business_key)` tại grain đã định nghĩa | Khóa trùng hoặc hiểu sai grain |
| **Hợp lệ (validity)** | Kiểu dữ liệu, trạng thái cho phép, tiền tệ, khoảng ngày hợp lệ | Dữ liệu đầu vào không theo hợp đồng đã thống nhất |
| **Nhất quán (consistency)** | So mã cửa hàng/sản phẩm/khách giữa nguồn; quy tắc quy đổi | Bản ghi không khớp hoặc khác từ điển |
| **Kịp thời (timeliness)** | `MAX(updated_at)`, `MAX(business_date)`, thời điểm nạp thành công | Dashboard có thể dùng dữ liệu cũ |
| **Đúng theo nghiệp vụ (accuracy)** | Đối chiếu đơn/hóa đơn/số tiền mẫu với màn hình nguồn và người phụ trách | Công thức/diễn giải trường đang sai |

Kiểm tra “không có bản ghi trùng” phải gắn với **khóa ở grain đúng**. Một `order_id` xuất hiện ba lần trong bảng dòng hàng **chưa chắc là lỗi**, nhưng cùng `order_line_id` xuất hiện ba lần trong snapshot hiện tại thì cần điều tra. Với dữ liệu sự kiện CDC, nhiều phiên bản của cùng khóa là điều bình thường trước khi hợp nhất bản ghi hiện hành.

### 4.3. Câu SQL khảo sát tối giản

Ví dụ dưới đây dùng bảng giả định `source_orders` có **một dòng cho một đơn**. Cú pháp SQL có thể cần thay đổi theo cơ sở dữ liệu thực tế.

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_count,
    SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS missing_id_count,
    SUM(CASE WHEN store_id IS NULL THEN 1 ELSE 0 END) AS missing_store_count,
    MIN(order_date) AS earliest_order_date,
    MAX(order_date) AS latest_order_date,
    MAX(updated_at) AS latest_source_update
FROM source_orders;
```

Nếu `row_count > distinct_order_count` thì chưa thể kết luận ngay: có thể có nhiều phiên bản, dữ liệu CDC, dòng trùng hoặc khóa chứa cả `company_id` mà chưa được xét. Cần kiểm tra thiết kế thực tế, đếm số dòng `order_id IS NULL` riêng và thử khóa ghép như `(company_id, order_id)` nếu đúng theo tài liệu nguồn.

## 5. Nối dữ liệu nhiều hệ thống: chọn khóa, thời gian và mức chi tiết

Điểm khó nhất của khảo sát đa nguồn không chỉ là “có trường nào?” mà là **có thể ghép các trường đó theo quy tắc nào**. Nên vẽ sơ đồ quan hệ trước khi làm dashboard.

```mermaid
flowchart LR
    ERP["ERP / POS: đơn và dòng bán"] --> MAP["Chuẩn hóa khóa, trạng thái, đơn vị, ngày"]
    REF["Hoàn tiền: sự kiện hoàn"] --> MAP
    OPS["Vận hành: đơn giao và sự kiện giao"] --> AGG["Gộp trạng thái theo order_id tại thời điểm chốt"]
    CRM["CRM: lead và khách hàng"] --> XW["Ánh xạ ID có kiểm soát"]
    WEB["Digital: phiên, sự kiện, chiến dịch"] --> DIG["Định nghĩa KPI digital theo đúng grain"]
    MAP --> FACT["Fact đơn / dòng bán có khóa ổn định"]
    FACT --> MART["Data mart báo cáo"]
    AGG --> MART
    XW --> MART
    DIG --> MART
    GL["Kế toán: chứng từ, kỳ hạch toán"] --> REC["Đối soát theo chính sách và kỳ"]
    MART --> REC
    MART --> DASH["Excel / Power BI / Tableau / Looker"]
    REC --> DASH
```

| Cặp dữ liệu | Nguy cơ | Cách xử lý được ưu tiên |
| --- | --- | --- |
| Đơn hàng ↔ dòng hàng | Một–nhiều: tiền cấp đơn bị lặp | Xác định fact ở grain đơn hoặc dòng; phân bổ tiền cấp đơn nếu cần phân tích sản phẩm |
| Đơn hàng ↔ sự kiện hoàn | Một đơn có nhiều sự kiện hoàn | Tổng hợp hoàn theo `order_id` hoặc `order_line_id` trước khi join |
| Đơn hàng ↔ vận đơn | Một đơn có nhiều kiện/lần giao | Tạo trạng thái đơn tại thời điểm chốt hoặc phân tích theo grain kiện riêng |
| CRM ↔ ERP | `lead_id`, `customer_id`, `account_id` không tự khớp | Dùng bảng ánh xạ định danh được xác nhận, quản lý merge/split và lịch sử |
| Digital ↔ đơn hàng | Cookie/session không luôn ánh xạ được sang đơn | Chỉ dùng sự kiện có định danh được phép và quy tắc attribution rõ; không ép các con số bằng nhau |
| Kế toán ↔ đơn hàng | Khác chứng từ, ngày và quy tắc ghi nhận | Xây bảng đối soát theo kỳ và nguyên nhân chênh; không nối trực tiếp toàn bộ bút toán vào mỗi đơn |

**Nguyên tắc:** Chỉ cộng KPI sau khi xác nhận mỗi dòng fact được tính đúng **một lần** trong phạm vi cần báo cáo. Khi phải phân tích theo nhiều grain, có thể giữ **nhiều bảng fact riêng** nối qua chiều thời gian/cửa hàng/kênh; không bắt buộc dồn mọi sự kiện vào một bảng khổng lồ.

### 5.1. Những trường thời gian không thể thay thế nhau

Một giao dịch có thể có `order_created_at`, `paid_at`, `shipped_at`, `delivered_at`, `refund_at`, `posted_at` và `ingested_at`. Trong đó:

- **Business/event time:** thời điểm nghiệp vụ phát sinh, dùng để tính KPI theo định nghĩa đã duyệt.
- **Posting time:** thời điểm vào sổ/kỳ kế toán; có thể thuộc kỳ khác ngày bán.
- **Processing/ingestion time:** thời điểm pipeline ghi nhận hoặc nạp dữ liệu; dùng theo dõi độ trễ và xử lý dữ liệu đến muộn.
- **Snapshot/as-of time:** thời điểm trạng thái/số dư được quan sát; quan trọng với tồn kho, công nợ hoặc tiến độ giao hàng.

Không dùng `ingested_at` thay ngày bán chỉ vì trường đó luôn có dữ liệu. Cần quy đổi timestamp theo đúng múi giờ nghiệp vụ và chỉ cắt thành `DATE` sau khi quy đổi. Nếu nguồn lưu UTC mà báo cáo dùng ngày Việt Nam, giao dịch lúc **2026-11-03 18:00 UTC** thuộc **ngày 04/11/2026 tại Việt Nam (UTC+7)**.

### 5.2. Lịch sử thay đổi và khả năng nạp lại

Khảo sát nguồn cần biết có hỗ trợ **full load**, **incremental theo `updated_at`**, **CDC** hay **API theo cursor**. Với nạp gia tăng, chỉ dùng `created_at` sẽ bỏ sót đơn cũ vừa đổi trạng thái hoặc vừa được hoàn tiền. Mặt khác, hệ thống có thể cập nhật nhiều lần trong một giây hoặc đồng hồ hai bên lệch nhau; cần thiết kế checkpoint an toàn, cửa sổ đọc chồng lấn có kiểm soát và xử lý **upsert theo khóa** để chạy lại không nhân dòng.

Nếu nguồn xóa bản ghi, cần xác định có cờ xóa mềm, log CDC hoặc API phản ánh xóa hay không. Nếu chỉ lấy snapshot hằng ngày, có thể không biết một bản ghi đã tồn tại và bị xóa giữa hai lần nạp. Nên lưu dấu nguồn, thời điểm trích xuất và phiên bản quy tắc để có thể truy vết số liệu quá khứ.

## 6. Ví dụ xuyên suốt: đánh giá doanh thu kênh web và trạng thái giao hàng

**Tình huống giả định để học tập.** Chuỗi bán lẻ muốn xem báo cáo tuần **01–07/11/2026**, theo ngày đặt đơn tại Việt Nam. ERP lưu đơn; hệ thống hoàn tiền lưu giao dịch hoàn; vận hành lưu trạng thái giao; CRM lưu lead; website lưu phiên; kế toán lưu sổ theo kỳ. Các số sau đây là dữ liệu mẫu đã được đối chiếu khóa, không đại diện cho một doanh nghiệp cụ thể.

Định nghĩa KPI quản trị được chủ sở hữu kinh doanh duyệt:

- **Đơn hoàn tất:** `order_status = COMPLETED`, đếm duy nhất theo `order_id`.
- **Doanh thu thuần theo ngày đặt đơn:** tổng `(gross_excl_vat - discount_excl_vat - approved_refund_excl_vat)` của đơn hoàn tất; khoản hoàn được quy về đơn gốc và tính lại kỳ ảnh hưởng, không gồm VAT và phí giao hàng.
- **Đã giao thành công tại mốc chốt:** mỗi đơn hoàn tất có trạng thái giao tổng hợp là `DELIVERED` tính đến thời điểm chốt dữ liệu **08:00 ngày 08/11/2026**; không đồng nhất với KPI *giao đúng hạn*.
- **Phạm vi:** đơn thuộc hai kênh `WEB`, `STORE`, có ngày đặt trong khoảng `[2026-11-01, 2026-11-08)` theo múi giờ Việt Nam. Các cột tiền đều tính bằng **VND**.

### 6.1. Dữ liệu mẫu của ERP, hoàn tiền và vận hành

| `order_id` | Ngày đặt | Kênh | Tiền gộp chưa VAT | Chiết khấu | Hoàn được duyệt | Trạng thái đơn | Trạng thái giao tại mốc chốt |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| E001 | 03/11 | WEB | 1.500.000 | 100.000 | 200.000 | COMPLETED | DELIVERED |
| E002 | 04/11 | WEB | 800.000 | 0 | 0 | CANCELLED | Chưa phát sinh giao |
| E003 | 05/11 | STORE | 2.000.000 | 200.000 | 0 | COMPLETED | DELIVERED |
| E004 | 06/11 | WEB | 600.000 | 0 | 0 | COMPLETED | IN_TRANSIT |

Phép tính thủ công:

| Chỉ số | WEB | STORE | Toàn phạm vi |
| --- | ---: | ---: | ---: |
| Đơn hoàn tất | 2 | 1 | **3** |
| Doanh thu thuần (VND) | 1.800.000 | 1.800.000 | **3.600.000** |
| Đơn hoàn tất đã giao tại mốc chốt | 1 | 1 | **2** |

Trong đó E001 đóng góp `1.500.000 − 100.000 − 200.000 = 1.200.000 VND`; E002 bị hủy nên đóng góp **0**; E003 là **1.800.000 VND**; E004 là **600.000 VND**. Tỷ lệ đã giao của **các đơn hoàn tất toàn phạm vi** tại mốc chốt là `2/3 ≈ 66,67%`. Tỷ lệ này có thể tăng khi E004 giao thành công; nó **không phải tỷ lệ giao đúng hạn**, vì ví dụ chưa cung cấp giờ hứa giao.

**Dấu hiệu lỗi khi tích hợp:** Giả sử E001 có **hai dòng sự kiện hoàn tiền** tổng 200.000 VND và **ba sự kiện giao hàng**. Nếu nối thẳng cả hai bảng vào đầu đơn theo `order_id`, E001 có thể thành **6 dòng** trước khi tính tiền; tổng bị nhân sai. Hãy tổng hợp hoàn về **một dòng trên đơn** (hoặc dòng bán nếu KPI theo sản phẩm) và chọn **một trạng thái giao tại mốc chốt** trước khi nối.

### 6.2. SQL minh họa để tránh nhân dòng

Đoạn SQL sau dựa trên ba bảng đã được làm sạch: `stg_orders` có **một dòng/đơn**, `stg_refund_events` có **một dòng/sự kiện hoàn**, và `order_delivery_snapshot` có **một dòng/đơn tại mốc 08:00 ngày 08/11/2026**. Bảng snapshot được tạo riêng bằng quy tắc nghiệp vụ cho đơn có nhiều kiện; không chọn tùy tiện sự kiện mới nhất khi nhiều kiện có thể có trạng thái khác nhau.

```sql
WITH approved_refunds AS (
    SELECT
        order_id,
        SUM(refund_amount_excl_vat) AS refund_vnd
    FROM stg_refund_events
    WHERE refund_status = 'APPROVED'
    GROUP BY order_id
),
completed_orders AS (
    SELECT
        o.order_id,
        o.channel,
        o.order_date,
        o.gross_amount_excl_vat - o.discount_amount_excl_vat
          - COALESCE(r.refund_vnd, 0) AS net_revenue_vnd
    FROM stg_orders AS o
    LEFT JOIN approved_refunds AS r
      ON o.order_id = r.order_id
    WHERE o.order_status = 'COMPLETED'
      AND o.order_date >= DATE '2026-11-01'
      AND o.order_date < DATE '2026-11-08'
      AND o.channel IN ('WEB', 'STORE')
)
SELECT
    c.channel,
    COUNT(*) AS completed_orders,
    SUM(c.net_revenue_vnd) AS net_revenue_vnd,
    SUM(CASE WHEN d.delivery_status = 'DELIVERED' THEN 1 ELSE 0 END)
      AS delivered_orders_at_cutoff
FROM completed_orders AS c
LEFT JOIN order_delivery_snapshot AS d
  ON c.order_id = d.order_id
GROUP BY c.channel
ORDER BY c.channel;
```

Điều kiện đúng của phép tính: `stg_orders.order_id` duy nhất; `approved_refunds` được gộp còn một dòng/đơn; `order_delivery_snapshot.order_id` duy nhất và phản ánh **cùng mốc chốt**. Nếu bảng có nhiều công ty dùng trùng `order_id`, khóa nối phải thêm `company_id`. Nếu mỗi lần hoàn ảnh hưởng nhiều dòng bán, cần thiết kế quy tắc phân bổ phù hợp grain trước khi dùng kết quả cho báo cáo sản phẩm.

### 6.3. Đưa CRM, dữ liệu số và kế toán vào cùng câu chuyện

Giả sử trong cùng tuần, công cụ phân tích số báo **100 phiên web** và nhận **12 sự kiện gửi form**; CRM có **10 lead hợp lệ được tạo từ nguồn web** sau khi lọc trùng và xác nhận quy tắc. Không thể tự kết luận “tỷ lệ chuyển đổi web là 12%” hay “10 lead chuyển thành 2 đơn”: 12 là **số sự kiện**, 10 là **số lead**, 100 là **số phiên**, hai đơn web hoàn tất có thể thuộc khách hàng đã có từ trước.

Để tính *tỷ lệ phiên có gửi form*, cần đếm **phiên duy nhất có ít nhất một sự kiện form** trên tổng phiên đủ điều kiện. Để tính *tỷ lệ lead chuyển thành khách mua*, cần xác định cohort lead, thời hạn theo dõi, quy tắc ánh xạ lead–khách–đơn và xử lý các lead không thể liên kết. Các phép tính này cần quyền xử lý dữ liệu phù hợp và không được suy ra từ việc cộng các bảng tổng hợp khác grain.

Sổ kế toán có thể ghi nhận **một khoản doanh thu ở kỳ khác** do thời điểm lập chứng từ, quy tắc ghi nhận hoặc điều chỉnh sau khóa sổ. Vì thế, không lấy **3.600.000 VND** trong ví dụ rồi khẳng định sổ cái phải có cùng số ở tuần 01–07/11. Nhiệm vụ của báo cáo đối soát là lập bảng **doanh thu theo đơn → các điều chỉnh/khoản chuyển kỳ → số hạch toán**, cùng định nghĩa và nguồn chứng từ có thẩm quyền.

## 7. Rủi ro chất lượng, quyền truy cập và lịch cập nhật

Một danh mục nguồn chỉ hữu ích khi chỉ ra được **điều gì có thể làm số liệu sai** và ai sẽ chịu trách nhiệm xử lý. Có thể dùng bảng kiểm soát sau:

| Rủi ro | Kiểm tra hoặc biện pháp | Người phối hợp phù hợp |
| --- | --- | --- |
| Thay đổi schema hoặc mã trạng thái | Giám sát cột mới/bị xóa, giá trị enum lạ; hợp đồng dữ liệu (*data contract*) | Chủ API/ERP và nhóm BI |
| Dữ liệu đến muộn hoặc sửa quá khứ | Theo dõi `updated_at`, thời gian nạp, CDC; nạp bù cửa sổ ảnh hưởng | Nhóm nguồn và vận hành pipeline |
| Khóa trùng hoặc không nối được | Kiểm tra uniqueness theo grain, tỷ lệ foreign key không khớp | Chủ nguồn và nhóm mô hình dữ liệu |
| Join nhiều–nhiều làm nhân số | Kiểm tra số dòng và tổng tiền trước/sau join; tổng hợp sự kiện về grain đích | Nhóm BI/data engineering |
| Không thống nhất thời gian/tiền tệ | Chốt múi giờ, đơn vị tiền, thuế, tỷ giá và kỳ hạch toán | Kinh doanh, tài chính và nhóm BI |
| Dashboard hiển thị dữ liệu cũ | Đo SLA cập nhật, hiển thị `data_as_of` và `last_successful_refresh` | Nhóm vận hành báo cáo |
| Rò rỉ dữ liệu khách hàng | Phân quyền tối thiểu, ẩn trường PII, log truy cập, lưu giữ theo chính sách | Chủ dữ liệu và bộ phận phụ trách bảo mật |
| Nguồn không sẵn sàng hoặc hạn chế API | Phân trang, retry có kiểm soát, giới hạn tốc độ, checkpoint, cảnh báo | Chủ hệ thống và nhóm tích hợp |

Việc cấp quyền truy cập thường nên bắt đầu bằng **tài khoản chỉ đọc** tới đúng bảng/API/field cần thiết. Nếu nguồn có thông tin nhạy cảm, tránh tải toàn bộ bản ghi cá nhân vào tệp Excel dùng chung khi báo cáo chỉ yêu cầu số tổng hợp. Cũng cần đánh giá dữ liệu được phép giữ trong bao lâu và ai có thể xuất báo cáo chi tiết.

### 7.1. Ba thời điểm bắt buộc để giải thích số trên dashboard

Khi báo cáo chứa dữ liệu kết hợp nhiều nguồn, tối thiểu cần giải thích:

- **`business_date` hoặc `event_time`:** dữ liệu thuộc kỳ nghiệp vụ nào.
- **`data_as_of`:** số liệu đã bao phủ và được chốt đến thời điểm nào ở từng nguồn, đặc biệt khi có dữ liệu đến muộn.
- **`last_successful_refresh`:** hệ thống BI đồng bộ thành công lần gần nhất khi nào.

Ví dụ, nếu đơn ERP mới tới 07:00 nhưng trạng thái giao hàng mới tới 02:00, bảng “đã giao” có thể trễ hơn số đơn. Dashboard nên thể hiện độ mới theo nguồn hoặc cảnh báo KPI phụ thuộc nguồn chậm, thay vì gắn một thời gian cập nhật chung rồi khiến người dùng tưởng mọi dữ liệu đã đồng bộ đến cùng mốc.

## 8. Mẫu bàn giao khảo sát nguồn cho nhóm triển khai BI

Sau khảo sát, mỗi nguồn có thể được bàn giao bằng một dòng tổng quan kèm tài liệu mapping chi tiết. Ví dụ một danh mục tối giản:

| Mã nguồn | Đối tượng | Grain | Khóa | Thời gian KPI | Cơ chế cập nhật | Mục đích BI |
| --- | --- | --- | --- | --- | --- | --- |
| `SRC_ERP_ORD` | Đơn bán | Một đơn | `order_id` hoặc khóa ghép theo công ty | Ngày đặt đã chuẩn múi giờ | Nạp theo `updated_at`, upsert | Số đơn và doanh thu quản trị |
| `SRC_REFUND` | Sự kiện hoàn tiền | Một lần hoàn | `refund_event_id` | Ngày hoàn và ngày đơn gốc | API/CDC theo phát sinh và cập nhật | Điều chỉnh doanh thu thuần |
| `SRC_CRM_LEAD` | Lead | Một lead | `lead_id` | Ngày tạo và lịch sử chuyển stage | API theo lịch và log thay đổi nếu có | Funnel lead và nguồn khách |
| `SRC_GL` | Dòng bút toán | Một dòng bút toán | `journal_line_id`/khóa chứng từ hợp lệ | Ngày hạch toán, kỳ kế toán | Tải theo kỳ + bản điều chỉnh | Đối soát tài chính |
| `SRC_SHIPMENT` | Sự kiện giao | Một sự kiện theo kiện/đơn | `event_id` | Thời gian sự kiện tại nguồn | API/webhook theo lịch | Tiến độ và chất lượng giao |
| `SRC_WEB_EVENT` | Sự kiện số | Một sự kiện | `event_id` nếu nguồn bảo đảm | Thời điểm sự kiện | Export theo batch/stream | Phiên, form và funnel số |

Đây là **mẫu mô hình hóa dự kiến**, không phải khẳng định mọi hệ thống đều có các trường vừa nêu. Trong lần bàn giao thực tế, mỗi dòng cần đính kèm địa chỉ nguồn/hợp đồng kết nối, bảng mô tả kiểu dữ liệu, quyền truy cập, thống kê profiling, quy tắc ngoại lệ và người xác nhận.

### 8.1. Danh sách tiêu chí chấp nhận nguồn trước khi xây dashboard

1. **Có chủ sở hữu và định nghĩa:** biết nguồn nào quyết định giá trị của mỗi KPI/trường; phân biệt doanh thu quản trị với doanh thu kế toán.
2. **Khóa và grain rõ:** có khóa duy nhất ở từng bảng fact; biết quan hệ một–nhiều, nhiều–nhiều; không nhân dòng khi kết hợp.
3. **Thời gian đáng tin cậy:** biết múi giờ, ngày nghiệp vụ, ngày cập nhật và độ trễ chấp nhận được; có chính sách dữ liệu đến muộn.
4. **Quy tắc nghiệp vụ được duyệt:** trạng thái đơn, hoàn tiền, thuế, tỷ giá, phiên bản lịch sử và điều kiện loại trừ có người xác nhận.
5. **Đối soát được:** ít nhất một kỳ mẫu có số dòng, tổng tiền và bản ghi ngoại lệ khớp báo cáo nguồn trong cùng phạm vi định nghĩa; mọi chênh lệch được giải thích.
6. **Có quyền và vận hành:** quyền đọc phù hợp, nguồn không làm lộ PII không cần thiết; có lịch tải, cảnh báo và người chịu trách nhiệm.

Một nguồn **chưa đạt** không nhất thiết khiến dự án dừng hoàn toàn: có thể giới hạn phạm vi bản phát hành đầu, gắn cảnh báo dữ liệu tạm tính hoặc loại tạm KPI chưa kiểm chứng. Tuy nhiên không nên âm thầm công bố con số không rõ nguồn hoặc không thể đối chiếu.

## 9. Bài thực hành tự kiểm tra

**Tình huống:** Công ty bán hàng đa kênh dùng ERP lưu đơn và dòng hàng, CRM lưu lead, phần mềm kế toán lưu bút toán, ứng dụng vận chuyển ghi nhiều sự kiện cho mỗi đơn và hệ thống phân tích website ghi phiên cùng sự kiện form. Ban giám đốc cần bảng điều khiển lúc **08:00 mỗi ngày** gồm **doanh thu thuần hôm trước theo kênh**, **số đơn hoàn tất đã giao**, **số lead web đủ điều kiện**, và một bảng **đối soát doanh thu quản trị với kế toán theo tháng**.

**Yêu cầu người học:**

1. Lập danh sách nguồn của bốn nhóm KPI, nêu grain, khóa và **một trường thời gian nghiệp vụ** của từng nguồn.
2. Xác định ít nhất **hai quan hệ một–nhiều** có thể làm tăng sai số và đề xuất bước tổng hợp/khử trùng phù hợp trước khi join.
3. Viết rõ quy tắc doanh thu thuần, cách xử lý đơn hủy, khoản hoàn đến muộn và vì sao doanh thu ERP không nhất thiết bằng số hạch toán trong ngày.
4. Đề xuất **năm kiểm tra profiling hoặc nghiệm thu**, nêu phương pháp kiểm tra dữ liệu cũ và mới cập nhật.
5. Thiết kế nhãn **độ mới theo nguồn** và người chịu trách nhiệm khi dữ liệu CRM hoặc vận hành chưa cập nhật trước giờ họp.

**Gợi ý tự đối chiếu (xem sau khi tự làm):**

- ERP cần phân biệt `order_id` ở đầu đơn với khóa dòng bán; hoàn tiền có thể nhiều sự kiện cho một đơn; giao hàng có thể nhiều kiện và nhiều sự kiện. Nên tổng hợp hoàn theo grain doanh thu được duyệt và xây trạng thái giao tại một mốc chốt trước khi nối.
- KPI lead phải định nghĩa lead đủ điều kiện và loại trùng; trạng thái CRM hiện tại không đủ để khôi phục mọi thay đổi lịch sử nếu không có log/snapshot.
- Đối soát với kế toán cần chuẩn hóa kỳ, tài khoản, hạch toán điều chỉnh, dấu nợ/có, thuế và phạm vi; ghi lý do chênh thay vì ép tổng bằng nhau.
- Kiểm tra mẫu nên bao gồm khóa duy nhất theo grain, thiếu khóa liên kết, trạng thái lạ, tổng tiền trước/sau join, dữ liệu đến muộn và độ mới của từng nguồn.
- Nếu báo cáo cần số liệu tới hết hôm qua trước 08:00 nhưng một nguồn mới đồng bộ tới 02:00, cần đánh dấu KPI phụ thuộc nguồn đó là **chưa cập nhật đủ**, ghi mốc dữ liệu thực tế và cảnh báo người phụ trách.

**Ghi nhớ:** Khảo sát nguồn dữ liệu BI là quá trình chứng minh **một giá trị trên báo cáo đến từ sự kiện nào, ở hệ thống nào, có grain và khóa gì, được ghi nhận vào lúc nào và đã được kiểm tra bằng cách nào**. Khi các điều kiện này rõ ràng, Excel, Power BI, Tableau hay Looker mới có cơ sở tạo ra những báo cáo nhất quán phục vụ quyết định kinh doanh.
