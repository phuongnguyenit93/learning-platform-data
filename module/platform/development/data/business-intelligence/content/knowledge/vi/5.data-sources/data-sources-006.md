# Lập danh mục nguồn dữ liệu và xác định đơn vị chịu trách nhiệm

Một hệ thống **Business Intelligence (BI)** đáng tin cậy cần trả lời được hai câu hỏi trước khi xây dashboard: **“Con số này đến từ đâu?”** và **“Ai có trách nhiệm giải thích, xác nhận hoặc sửa dữ liệu khi có vấn đề?”** Nếu chỉ biết kết nối Excel, Power BI, Tableau hoặc Looker với một cơ sở dữ liệu nhưng không xác định nguồn gốc và người chịu trách nhiệm, báo cáo có thể nhanh chóng xuất hiện các phiên bản doanh thu, số khách hàng hoặc số đơn hàng không nhất quán.

**Danh mục nguồn dữ liệu (data source inventory/catalog)** là hồ sơ có cấu trúc về những nguồn đang hoặc sẽ cung cấp dữ liệu cho phân tích. Mỗi nguồn cần được gắn với một **đơn vị chịu trách nhiệm về nghiệp vụ** và các đầu mối phụ trách chất lượng, kỹ thuật, bảo mật và sử dụng báo cáo. Bài học thuộc chương **Nguồn dữ liệu** này hướng dẫn cách lập danh mục và phân công trách nhiệm để phục vụ việc chuẩn hóa chỉ số, lập mô hình dữ liệu, kiểm tra số liệu và tổ chức cập nhật báo cáo BI.

> **Nguyên tắc làm việc:** Không coi việc “biết người có quyền truy cập hệ thống” là đã xác định được chủ sở hữu dữ liệu. Đơn vị sở hữu nghiệp vụ phải có thẩm quyền xác nhận dữ liệu mang ý nghĩa gì và được phép dùng cho mục đích nào; nhóm kỹ thuật chịu trách nhiệm duy trì luồng dữ liệu theo phạm vi đã thống nhất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hệ thống nguồn**, **bộ dữ liệu**, **bảng dữ liệu**, **báo cáo** và **nguồn có thẩm quyền** cho một mục đích cụ thể.
2. Xây dựng một danh mục nguồn dữ liệu có đủ thông tin về nghiệp vụ, truy cập, độ hạt, thời gian, chất lượng và lịch cập nhật.
3. Xác định các vai trò **data owner**, **data steward**, **technical owner** và **report/KPI owner**, cùng trách nhiệm ra quyết định tương ứng.
4. Dùng ma trận **RACI** để xác định ai thực hiện, ai phê duyệt, ai tham vấn và ai cần được thông báo khi xử lý dữ liệu.
5. Thực hành lập danh mục và xử lý tình huống nguồn dữ liệu trùng lặp hoặc thiếu người chịu trách nhiệm.

## 2. Hiểu đúng đối tượng cần đưa vào danh mục

Một doanh nghiệp thường có nhiều lớp dữ liệu. Không nên ghi tất cả dưới một tên chung như “database bán hàng”.

| Đối tượng | Ý nghĩa | Ví dụ minh họa | Cần quản lý trong danh mục? |
|---|---|---|---|
| **Hệ thống nguồn** (*source system*) | Ứng dụng/nền tảng phát sinh hoặc lưu hoạt động nghiệp vụ. | POS cửa hàng, sàn thương mại điện tử, ERP, CRM. | Có: chủ quản, công năng, đầu mối, cách kết nối. |
| **Bộ dữ liệu nguồn** (*source dataset*) | Tập bản ghi được khai thác từ hệ thống. | Đơn bán hàng tại POS, chi tiết hóa đơn trong ERP. | Có: nội dung, độ hạt, khóa, thời gian, điều kiện lấy. |
| **Tập dữ liệu xử lý** (*derived/curated dataset*) | Dữ liệu được làm sạch, hợp nhất hoặc tính toán từ nhiều nguồn. | `fact_sales_daily`, bảng khách hàng hợp nhất. | Có: nguồn đầu vào, phép biến đổi, đơn vị quản lý. |
| **Thước đo/KPI** | Định nghĩa phép tính trên dữ liệu. | Doanh thu thuần, số khách mua lặp lại, AOV. | Cần liên kết với danh mục và người phê duyệt định nghĩa. |
| **Báo cáo/dashboard** | Sản phẩm hiển thị thông tin cho người dùng. | Dashboard doanh số vùng, báo cáo tồn kho tuần. | Cần liên kết tới dataset, KPI và người sở hữu báo cáo. |

Một hệ thống có thể chứa **nhiều bộ dữ liệu với trách nhiệm khác nhau**. Ví dụ, ERP chứa dữ liệu công nợ do kế toán công nợ quản lý và dữ liệu định mức giá vốn do bộ phận tài chính/giá thành quản lý. Vì thế, danh mục nên có **mã hệ thống** và **mã bộ dữ liệu** riêng; quyền sở hữu cần đủ chi tiết ở cấp bộ dữ liệu hoặc miền dữ liệu.

### 2.1. “Nguồn gốc” và “nguồn có thẩm quyền” khác nhau

- **Nguồn gốc (origin/source of record):** nơi một sự kiện hoặc giá trị lần đầu được ghi nhận theo quy trình. Ví dụ, đơn đặt hàng phát sinh trên website.
- **Nguồn có thẩm quyền cho một thông tin (authoritative source):** nơi được doanh nghiệp lựa chọn để xác nhận một loại dữ kiện hoặc KPI trong một ngữ cảnh cụ thể. Ví dụ, ERP là nguồn dùng để xác nhận doanh thu đã hạch toán, còn hệ thống bán hàng là nguồn dùng để phân tích đơn vừa phát sinh.
- **Nguồn phân phối cho BI (serving dataset):** bảng dữ liệu đã được kiểm soát và cung cấp cho công cụ báo cáo; có thể được tạo từ nhiều nguồn gốc.

Không có quy tắc rằng một hệ thống là “nguồn chuẩn cho mọi chỉ số”. Với **đơn đã đặt**, hệ thống giao dịch có thể phù hợp nhất; với **doanh thu ghi nhận kế toán**, dữ liệu ERP sau khi chốt có thể là nguồn được phê duyệt. Phải gắn quyết định về nguồn có thẩm quyền với **đại lượng, mốc thời gian, trạng thái, mục đích sử dụng và người phê duyệt**.

## 3. Xác định phạm vi và mức chi tiết của danh mục

Trước khi thu thập thông tin, thống nhất ba điều:

1. **Phạm vi sử dụng:** danh mục phục vụ dashboard doanh thu, quản trị khách hàng, tồn kho hay toàn doanh nghiệp? Nên bắt đầu từ các báo cáo/KPI đang cần quyết định.
2. **Đơn vị đăng ký:** mỗi mục đại diện cho một hệ thống hay một dataset? Để kiểm tra chất lượng, nên có ít nhất một bản ghi **cho mỗi dataset được BI sử dụng**, liên kết đến hệ thống gốc.
3. **Mức độ đầy đủ:** quy định trường bắt buộc trước khi nguồn được đưa vào báo cáo sản xuất và trường có thể bổ sung theo lộ trình.

Một cách lập danh mục thực tiễn là **đi ngược từ báo cáo**: liệt kê KPI quan trọng → xác định tập bản ghi cần tính KPI → tìm hệ thống phát sinh, đường đi của dữ liệu và các đơn vị có thẩm quyền xác nhận.

## 4. Các trường thông tin nên có trong danh mục

Không nhất thiết mua một công cụ data catalog chuyên dụng ngay từ đầu. Một bảng tính được quản lý phiên bản cũng có thể đủ để khởi động nếu có cấu trúc và trách nhiệm cập nhật rõ ràng.

| Nhóm | Trường gợi ý | Cách ghi để người khác sử dụng được |
|---|---|---|
| **Định danh** | `source_id`, `dataset_id`, tên hệ thống, tên dataset | Mã ổn định, duy nhất; phân biệt môi trường chạy thật và thử nghiệm. |
| **Ý nghĩa nghiệp vụ** | Mô tả, miền dữ liệu, sự kiện ghi nhận | “Mỗi dòng là một đơn đã đặt” cụ thể hơn “dữ liệu đơn hàng”. |
| **Phạm vi** | Kênh/đơn vị kinh doanh, thời gian lịch sử | Nêu nguồn có bao phủ cửa hàng, online hay cả hai; lưu từ ngày nào. |
| **Độ hạt và khóa** | Grain, khóa chính, khóa liên kết | Một dòng/đơn hay một dòng/sản phẩm trong đơn; `order_id`, `sku_id`. |
| **Thời gian** | Tên trường thời gian, múi giờ, ngày ghi nhận | `ordered_at`, `completed_at`, `posted_date`; không nhập nhằng các mốc. |
| **Đơn vị và quy ước** | Mã tiền tệ, đơn vị đo, trạng thái, mã hóa | VND hay USD; số tiền trước/sau thuế; các trạng thái hợp lệ. |
| **Khả năng truy cập** | Hình thức kết nối, vị trí logic, cách xin quyền | API, database read-only, xuất CSV; không ghi mật khẩu/token. |
| **Mức nhạy cảm** | Phân loại dữ liệu, phạm vi người được sử dụng | Dữ liệu công khai/nội bộ/hạn chế; ghi nhận có thông tin cá nhân hay không. |
| **Cập nhật** | Tần suất, độ trễ cho phép, giờ chốt, thời điểm cập nhật cuối | “Mỗi ngày trước 07:00 giờ Việt Nam” rõ hơn “daily”. |
| **Chất lượng** | Quy tắc kiểm tra, sai lệch cho phép, sự cố đã biết | Khóa không trùng, ngày không rỗng, đối soát số đơn với hệ thống nguồn. |
| **Trách nhiệm** | Đơn vị data owner, steward, technical owner, người liên hệ dự phòng | Ghi vai trò và đầu mối được xác nhận, có thời điểm rà soát. |
| **Sử dụng và phụ thuộc** | KPI, dashboard, bảng đích, upstream/downstream | Chỉ ra đổi cột này sẽ ảnh hưởng dashboard nào. |
| **Quản trị vòng đời** | Trạng thái nguồn, phiên bản, ngày rà soát, kế hoạch ngừng dùng | Phân biệt `proposed`, `approved`, `deprecated`, `retired`. |

**Các trường tối thiểu trước khi cho một dataset vào dashboard quan trọng:** mã và mô tả; đơn vị sở hữu nghiệp vụ; đầu mối kỹ thuật; độ hạt và khóa; định nghĩa thời gian; phạm vi; nguồn có thẩm quyền của KPI liên quan; lịch cập nhật và quy tắc chất lượng; mức phân loại dữ liệu và cách xin quyền. Nếu thiếu một trường thiết yếu, gắn trạng thái **cần xác minh** thay vì tự điền theo tên hệ thống.

### 4.1. Độ hạt và khóa quyết định số liệu có bị nhân đôi không

Ví dụ bảng `orders` có một dòng trên một đơn (`order_id`), bảng `order_items` có nhiều dòng sản phẩm trên cùng một đơn (`order_id`, `line_id`). Nếu nối hai bảng rồi đếm số dòng làm số đơn, hệ thống sẽ **đếm lặp** đơn có nhiều sản phẩm.

Trong danh mục, ghi rõ:

> Dataset: `order_items`; **grain** = một dòng sản phẩm trong đơn; khóa phân biệt = (`order_id`, `line_id`); khóa liên kết đến bảng đơn = `order_id`; **không dùng `COUNT(*)` sau join để tính số đơn**.

Thông tin này thường quan trọng hơn một mô tả dài nhưng không thể triển khai.

## 5. Ví dụ danh mục nguồn cho doanh nghiệp bán lẻ đa kênh

Giả định doanh nghiệp A bán hàng qua cửa hàng, website và có hệ thống ERP. Danh mục khởi tạo như sau; toàn bộ tên và quy ước là **minh họa**, không phải dữ liệu của doanh nghiệp thực.

| Dataset ID | Dataset / hệ thống nguồn | Mục đích và độ hạt | Đơn vị chủ quản nghiệp vụ | Nhóm vận hành kỹ thuật | Cập nhật dự kiến |
|---|---|---|---|---|---|
| `DS-POS-001` | Giao dịch bán tại quầy / POS | Một dòng trên phiếu bán; xác nhận số giao dịch và doanh số tại cửa hàng. | Vận hành bán lẻ | Nhóm ứng dụng POS | Mỗi 60 phút |
| `DS-WEB-002` | Đơn đặt online / Website | Một dòng trên đơn đặt; theo dõi đơn và trạng thái giao hàng. | Vận hành thương mại điện tử | Nhóm tích hợp hệ thống | Mỗi 30 phút |
| `DS-ERP-003` | Bút toán doanh thu / ERP | Một dòng trên bút toán hoặc dòng hạch toán; đối soát doanh thu đã ghi nhận. | Tài chính – Kế toán | Nhóm ứng dụng ERP | Hằng ngày, sau chốt |
| `DS-CRM-004` | Hồ sơ khách hàng / CRM | Một dòng trên mã khách hàng nội bộ; phân tích phân khúc và chăm sóc khách. | Chăm sóc khách hàng / CRM | Nhóm ứng dụng CRM | Hằng ngày |
| `DS-MDM-005` | Danh mục sản phẩm / MDM | Một dòng trên mã SKU và phiên bản hiệu lực; tra nhóm hàng, đơn vị bán. | Quản lý ngành hàng | Nhóm quản trị dữ liệu chủ | Khi có thay đổi được duyệt |

**Bảng trên chưa phải danh mục hoàn chỉnh**: đây là bản nhìn nhanh để nhận diện nguồn và người chịu trách nhiệm. Muốn dùng thực tế cần bổ sung metadata chi tiết, phân loại truy cập, khóa, phạm vi lịch sử, KPI sử dụng và xác nhận tần suất làm mới.

### 5.1. Một bản ghi danh mục chi tiết

| Trường | Giá trị minh họa cho `DS-WEB-002` |
|---|---|
| Dataset | Đơn đặt trực tuyến; hệ thống website thương mại điện tử. |
| Mô tả | Các đơn được khách tạo trên website; bao gồm đơn mới, thanh toán, hủy và hoàn tất. |
| Độ hạt | Một dòng cho một `order_id` tại ảnh chụp trạng thái hiện hành. |
| Khóa | `order_id` duy nhất; khóa tham chiếu khách là `customer_id` khi được phép sử dụng. |
| Mốc thời gian | `ordered_at` lưu UTC; báo cáo theo ngày Việt Nam cần chuyển sang `Asia/Ho_Chi_Minh`. |
| Doanh thu | Tiền hàng gốc theo `currency_code`; định nghĩa khoản giảm trừ cần có hợp đồng dữ liệu riêng. |
| Phạm vi | Đơn từ website; không bao gồm đơn bán tại POS. |
| Data owner | Trưởng bộ phận Vận hành thương mại điện tử (vai trò), phê duyệt phạm vi và trạng thái đơn. |
| Data steward | Chuyên viên phân tích thương mại điện tử (vai trò), duy trì từ điển trường và kiểm tra nghiệp vụ. |
| Technical owner | Nhóm tích hợp hệ thống, chịu trách nhiệm API, pipeline và lịch nạp. |
| Lịch làm mới | Dự kiến mỗi 30 phút; độ trễ chấp nhận tối đa phải được các bên thỏa thuận và ghi riêng. |
| Phân loại dữ liệu | Nội bộ; trường chứa định danh khách hàng phải được phân loại và giới hạn quyền. |
| Kiểm tra chủ yếu | Không trùng `order_id`, trạng thái hợp lệ, số đơn theo giờ đối soát với hệ thống bán hàng. |
| Sử dụng | Dashboard đơn online, phễu xử lý đơn; **không mặc định** là nguồn doanh thu hạch toán. |
| Trạng thái phê duyệt | `proposed` cho đến khi owner xác nhận các quy ước và quyền sử dụng. |

**Lưu ý về tên cá nhân:** danh mục nên ghi **đơn vị/vai trò chịu trách nhiệm** làm thông tin bền vững; thêm người liên hệ chính và người thay thế theo cơ chế danh bạ nội bộ. Khi nhân sự thay đổi, quyền sở hữu dữ liệu không nên biến mất.

## 6. Xác định đúng đơn vị chịu trách nhiệm

Trong dự án BI, các bên thường cùng làm việc với một dataset nhưng không thay thế được trách nhiệm của nhau.

| Vai trò | Quyết định hoặc công việc chính | Ví dụ |
|---|---|---|
| **Data owner (chủ sở hữu nghiệp vụ)** | Chịu trách nhiệm cuối về ý nghĩa, mục đích sử dụng, mức chất lượng chấp nhận được và phê duyệt quy tắc nghiệp vụ đối với dữ liệu trong phạm vi quản lý. | Trưởng Vận hành thương mại điện tử đối với đơn online. |
| **Data steward (điều phối/quản trị dữ liệu)** | Duy trì định nghĩa trường, mã trạng thái, quy tắc chất lượng; tổ chức đối soát và theo dõi lỗi với owner. | Chuyên viên quản trị dữ liệu đơn hàng. |
| **Technical owner / data custodian** | Quản lý kết nối, phân quyền kỹ thuật, đồng bộ, sao lưu, giám sát pipeline và xử lý sự cố hạ tầng. | Nhóm tích hợp hệ thống hoặc data engineering. |
| **KPI owner / report owner** | Chịu trách nhiệm mục đích sử dụng và định nghĩa KPI được phê duyệt trong báo cáo; xác nhận nhu cầu của người dùng. | Trưởng bộ phận kinh doanh đối với KPI tỷ lệ hoàn tất đơn. |
| **Bảo mật / quản trị quyền** | Hướng dẫn phân loại và kiểm soát truy cập theo chính sách tổ chức, kiểm tra xử lý dữ liệu nhạy cảm. | Bộ phận an toàn thông tin hoặc quản trị tuân thủ. |
| **Người dùng dữ liệu** | Sử dụng dữ liệu theo quyền được cấp; phản hồi sai lệch và không tự ý thay định nghĩa nguồn. | Nhân viên phân tích BI, quản lý vùng. |

Một cá nhân có thể kiêm nhiều vai trò ở đội nhỏ, nhưng **trách nhiệm phải được ghi riêng**. Đừng gắn toàn bộ trách nhiệm cho “team BI” khi nhóm BI không có thẩm quyền xác nhận trạng thái đơn hay quyết định nguồn doanh thu tài chính.

### 6.1. Cách chọn data owner

Hỏi theo thứ tự:

1. Bộ phận nào **tạo ra hoặc chịu trách nhiệm vận hành quy trình nghiệp vụ** tạo dữ liệu?
2. Bộ phận nào có quyền **giải thích định nghĩa, chấp nhận sai lệch và phê duyệt thay đổi** đối với dữ liệu đó?
3. Bộ phận nào có thể **quyết định cách xử lý ngoại lệ** như đơn hủy, khách trùng, hóa đơn điều chỉnh?
4. Nếu hai bộ phận cùng liên quan, có cần phân quyền theo **dataset, miền dữ liệu hoặc loại quyết định** thay vì đặt hai owner “cùng chịu trách nhiệm” cho một quyết định không?

Ví dụ, cùng dữ liệu đơn hàng: **Vận hành bán lẻ** xác nhận trạng thái giao dịch POS; **Tài chính – Kế toán** xác nhận các khoản doanh thu đã hạch toán. Khi cần KPI tổng doanh thu thuần, chủ sở hữu KPI phải thống nhất với các data owner về nguồn, quy tắc thời điểm và giảm trừ. Cơ chế xử lý bất đồng cần chỉ rõ ai là người phê duyệt cuối.

### 6.2. RACI: làm rõ vai trò theo từng hoạt động

**RACI** gồm bốn loại trách nhiệm:

- **R – Responsible:** trực tiếp thực hiện công việc.
- **A – Accountable:** chịu trách nhiệm cuối và có quyền chấp thuận kết quả/ra quyết định. Nên có **một A được xác định rõ cho mỗi hoạt động**.
- **C – Consulted:** được hỏi ý kiến trước quyết định.
- **I – Informed:** được thông báo về kết quả.

Ma trận minh họa cho bộ dữ liệu đơn online, với cơ cấu giả định:

| Hoạt động | Owner đơn online (nghiệp vụ) | Steward đơn online | Nhóm tích hợp | Chủ dashboard BI | An toàn thông tin |
|---|:---:|:---:|:---:|:---:|:---:|
| Xác nhận ý nghĩa trạng thái đơn | **A** | **R** | C | C | I |
| Duy trì từ điển trường và kiểm tra nghiệp vụ | **A** | **R** | C | C | I |
| Sửa lỗi đồng bộ API/pipeline | I | C | **A/R** | I | I |
| Phê duyệt nguồn dùng cho KPI đơn online | **A** | R | C | C | I |
| Thiết kế bố cục dashboard đơn online | C | C | I | **A/R** | I |
| Đánh giá kiểm soát truy cập dữ liệu nhạy cảm | C | C | R | I | **A** |

Ma trận chỉ là **ví dụ tổ chức vai trò**, không phải quy định bắt buộc. Trong thực tế, phê duyệt quyền truy cập có thể cần sự chấp thuận đồng thời của data owner và bộ phận bảo mật theo các **quyết định tách biệt**. Khi đó lập hai hoạt động trong RACI để mỗi hoạt động có một đầu mối phê duyệt rõ ràng.

## 7. Quy trình lập danh mục từ đầu đến vận hành

### Bước 1 – Đi từ nhu cầu báo cáo

Liệt kê những dashboard/KPI quan trọng: số đơn đã đặt, doanh thu đã hạch toán, tồn kho cuối ngày, khách hàng mua lại. Với mỗi KPI, ghi **định nghĩa, mức chi tiết, thời điểm ghi nhận, đơn vị đo và người dùng chính**. Việc này giúp tránh thu thập vô số bảng nhưng không rõ chúng phục vụ quyết định nào.

### Bước 2 – Khảo sát nguồn và xác định luồng dữ liệu

Làm việc với các bộ phận nghiệp vụ và kỹ thuật để liệt kê nguồn phát sinh, cơ chế xuất dữ liệu và tập dữ liệu đích. Phân biệt dữ liệu gốc với dữ liệu đã biến đổi. Ví dụ:

```mermaid
flowchart LR
    POS[POS cửa hàng] --> PIPE[Đồng bộ và kiểm tra dữ liệu]
    WEB[Đơn từ website] --> PIPE
    ERP[ERP kế toán] --> PIPE
    PIPE --> DWH[Kho dữ liệu / bảng BI đã chuẩn hóa]
    DWH --> DASH[Dashboard doanh thu và đơn hàng]
    OWNER[Data owner và KPI owner] -.Xác nhận định nghĩa và đối soát.-> DWH
```

Sơ đồ này chỉ phản ánh **đường đi chính**. Nếu ERP nhận dữ liệu từ POS và website trước khi đồng bộ vào kho dữ liệu, cần ghi rõ chuỗi trung gian trong lineage thực tế; nếu không, có thể vô tình đếm cùng giao dịch ở hai nguồn.

### Bước 3 – Tạo mã, thu thập metadata và xác nhận độ hạt

Đăng ký mã ổn định cho từng dataset; điền các trường tại mục 4. Kiểm tra vài bản ghi thực tế với người hiểu quy trình để xác minh **mỗi dòng là gì**, khóa có duy nhất không, trạng thái có thay đổi sau ghi nhận không và ngày nghiệp vụ khác ngày tải dữ liệu như thế nào.

### Bước 4 – Xác định owner và các vai trò vận hành

Đề xuất owner theo thẩm quyền nghiệp vụ, rồi **lấy xác nhận của đơn vị đó**. Chỉ định steward, nhóm kỹ thuật và người liên hệ dự phòng. Ghi luồng xử lý khi owner không phản hồi hoặc khi có bất đồng giữa hai bộ phận.

### Bước 5 – Xác nhận nguồn có thẩm quyền cho từng KPI

Lập bản đồ **KPI → dataset → trường → quy tắc → người phê duyệt**. Đặc biệt phân biệt nguồn dành cho báo cáo vận hành và nguồn dành cho báo cáo tài chính; nếu cần kết hợp, phải mô tả quy tắc đối soát thay vì tự chọn một nguồn theo cảm tính.

### Bước 6 – Chốt tiêu chí chất lượng, cập nhật và quyền sử dụng

Thống nhất lịch làm mới, mức trễ được phép, các kiểm tra đầu vào, cách cảnh báo và xử lý sự cố. Phân loại dữ liệu và xác định luồng xin quyền. Thử đối soát một kỳ trước khi đưa vào dashboard dùng thường xuyên.

### Bước 7 – Phê duyệt, công bố và cập nhật danh mục

Owner nghiệp vụ xác nhận nội dung chuyên môn; nhóm kỹ thuật xác nhận khả năng truy xuất và cập nhật; đơn vị quản trị dữ liệu đưa mục vào trạng thái sử dụng được. Định kỳ rà soát hoặc kích hoạt rà soát khi hệ thống, trường dữ liệu, chủ quản hay quy tắc nghiệp vụ thay đổi.

## 8. Xử lý khi nhiều nguồn cho kết quả khác nhau

Tình huống phổ biến: website ghi **1.000 đơn đặt trong ngày**, hệ thống giao hàng ghi **940 đơn đã giao**, ERP ghi **920 chứng từ ghi nhận doanh thu**. Không thể chọn đại một số và gọi là “số đơn hôm nay”. Ba hệ thống có thể đang đo **ba sự kiện khác nhau**.

Một bảng quyết định minh họa:

| Câu hỏi/KPI | Nguồn ưu tiên để xác nhận | Đơn vị xác nhận | Lý do cần mô tả |
|---|---|---|---|
| Có bao nhiêu đơn được đặt trong ngày? | Bảng đơn đặt trong website | Vận hành thương mại điện tử | Theo thời điểm tạo đơn, kể cả đơn chưa giao. |
| Có bao nhiêu đơn giao thành công? | Hệ thống xử lý/giao hàng sau đối soát | Vận hành giao nhận | Theo trạng thái và thời điểm giao thành công. |
| Doanh thu được ghi nhận kỳ này là bao nhiêu? | ERP theo chính sách ghi nhận | Tài chính – Kế toán | Theo chứng từ/bút toán và kỳ kế toán phù hợp. |

Đây là **quy ước minh họa**. Nếu báo cáo cần số đơn đã đặt và doanh thu hạch toán cùng một màn hình, hãy hiển thị **tên KPI, mốc thời gian và chú thích nguồn** đầy đủ, không suy diễn rằng các số phải bằng nhau.

Khi có hai nguồn cùng đo một dữ kiện và cho kết quả không khớp, dùng quy trình:

1. Kiểm tra chúng có cùng **định nghĩa, tập đối tượng, kỳ, múi giờ và điều kiện lọc** hay không.
2. Đối chiếu theo **khóa giao dịch**, trạng thái, bản ghi hủy/hoàn và thời điểm dữ liệu được cập nhật.
3. Phân nhóm khác biệt: **độ trễ**, **thiếu dòng**, **trùng khóa**, **khác định nghĩa**, **khác đơn vị**, **lỗi biến đổi**.
4. Giao sự cố cho owner nghiệp vụ xác nhận ý nghĩa và technical owner xử lý đồng bộ, theo RACI đã phê duyệt.
5. Lưu **quyết định, nguyên nhân, số lượng ảnh hưởng, phiên bản báo cáo và ngày giải quyết**; cập nhật danh mục và lineage nếu quy ước thay đổi.

## 9. Chất lượng dữ liệu và cam kết cập nhật

Trong danh mục, các mô tả như “dữ liệu tương đối sạch” hoặc “cập nhật thường xuyên” rất khó kiểm tra. Nên ghi điều kiện có thể đo được.

| Khía cạnh | Câu hỏi kiểm tra | Ví dụ tiêu chí cần chủ sở hữu xác nhận |
|---|---|---|
| **Đầy đủ (completeness)** | Có thiếu giao dịch hoặc trường bắt buộc? | `order_id` có giá trị ở 100% bản ghi đưa vào KPI. |
| **Duy nhất (uniqueness)** | Khóa có bị trùng? | Không có hai dòng cùng `order_id` trong bảng một dòng/một đơn. |
| **Hợp lệ (validity)** | Giá trị có thuộc tập cho phép? | `status` chỉ thuộc danh sách mã được owner phê duyệt. |
| **Nhất quán (consistency)** | Cùng dữ kiện có khớp giữa nguồn và bảng BI? | Số đơn ngày D đối soát với hệ thống giao dịch theo cùng bộ lọc. |
| **Kịp thời (timeliness)** | Dữ liệu có đến trước giờ cần dùng? | Bảng ngày D có đầy đủ trước 07:00 ngày D+1 theo giờ Việt Nam. |
| **Truy xuất (traceability)** | Có tìm lại bản ghi gốc và phép biến đổi? | Mỗi dòng có `source_system` và khóa nguồn; pipeline có mã phiên chạy. |

Ví dụ giả định: nguồn có **10.000** đơn đủ điều kiện, bảng BI nhận **9.950** đơn và không có trùng. Mức bao phủ là `9.950 / 10.000 = 99,5%`; số thiếu là **50 đơn**. Nếu KPI yêu cầu đủ **100%**, nguồn chưa đạt; nếu có ngưỡng cho phép thấp hơn, cần ghi rõ quyết định được phê duyệt, vì **99,5% không tự động được coi là đạt**.

### 9.1. Phân biệt lịch chạy với mức đáp ứng

- **Tần suất nạp:** pipeline chạy mỗi 30 phút.
- **Độ trễ dữ liệu:** một sự kiện có thể xuất hiện trong kho BI sau 15–45 phút, tùy nguồn và xử lý.
- **Mức cam kết (SLA/SLO theo nội bộ):** chỉ tiêu có thể kiểm chứng, ví dụ dữ liệu đến trước 07:00 ít nhất 99% số ngày trong tháng, với điều kiện đo đã thống nhất.
- **Thời điểm chốt kỳ:** sau mốc này có cho phép cập nhật hồi tố không, ai quyết định việc xuất bản lại?

Không suy ra “độ trễ dưới 30 phút” chỉ vì một pipeline chạy 30 phút/lần. Còn phải xét độ trễ của hệ thống nguồn, thời gian chạy, retry, lỗi nạp và quy tắc chốt.

### 9.2. Quyền truy cập và thông tin nhạy cảm

Danh mục cần ghi **mức phân loại**, **lý do sử dụng**, **nhóm được phép truy cập** và **cách yêu cầu quyền**. Với dữ liệu khách hàng, có thể áp dụng các biện pháp như chỉ xuất bản số liệu tổng hợp, giảm các trường định danh không cần thiết và kiểm soát truy cập theo vai trò. Mọi xử lý cần tuân thủ quy định áp dụng và chính sách của doanh nghiệp.

**Không lưu mật khẩu, API token, khóa bí mật hoặc dữ liệu cá nhân chi tiết trong file danh mục.** Chỉ nên ghi đường dẫn logic/ID kết nối và đầu mối quản trị; bí mật truy cập phải do hệ thống quản lý bí mật phù hợp đảm nhiệm.

## 10. Biến danh mục thành công cụ vận hành của nhóm BI

### 10.1. Một quy trình thay đổi đơn giản

Khi hệ thống nguồn thêm cột, đổi mã trạng thái hoặc chuyển từ cập nhật 30 phút sang 24 giờ:

1. **Technical owner** ghi yêu cầu thay đổi và đánh giá pipeline/dataset bị ảnh hưởng.
2. **Data steward** đối chiếu lại từ điển dữ liệu, quy tắc chất lượng và lineage.
3. **Data owner** xác nhận ý nghĩa nghiệp vụ và quyền sử dụng mới nếu có thay đổi.
4. **KPI/report owner** đánh giá dashboard nào cần sửa, có phải giải thích lại số liệu kỳ trước không.
5. Người quản trị danh mục cập nhật **phiên bản, ngày áp dụng, trạng thái và lịch sử phê duyệt**; báo cho người dùng trước hoặc khi thay đổi có hiệu lực.

Nếu nguồn bị ngừng dùng, cần ghi nguồn thay thế, thời điểm ngừng, cách chuyển đối chiếu và các báo cáo đang phụ thuộc. Không xóa lịch sử trước khi việc truy vết và thời hạn lưu trữ liên quan đã được xử lý theo quy định.

### 10.2. Kết nối danh mục với Excel, Power BI, Tableau và Looker

- **Excel:** giữ bảng danh mục có mã định danh, danh sách giá trị hợp lệ và lọc trạng thái. Khóa các cột tiêu chuẩn; có người kiểm tra thay đổi và ngày rà soát. Không dùng nhiều bản Excel độc lập mà không có đầu mối tổng hợp.
- **Power BI:** đối chiếu dataset/semantic model, refresh schedule, quyền truy cập, measure và báo cáo sử dụng với mục danh mục. Theo dõi tác động khi thay đổi nguồn hoặc định nghĩa KPI.
- **Tableau:** gắn tên nguồn đã quản trị với các published data sources, workbook liên quan, chủ sở hữu và lịch extract/refresh.
- **Looker:** liên kết dataset/nguồn vật lý với model, Explore, định nghĩa measure và người quản trị, giúp phát hiện KPI trùng định nghĩa.

Điểm chung là **bảng danh mục phải liên kết được với tài sản BI đang vận hành**, dù nền tảng có tính năng catalog tự động hay chỉ quản lý thủ công.

### 10.3. Mẫu hồ sơ ngắn cho một dataset

Dạng YAML dưới đây minh họa một bản ghi metadata; tổ chức có thể thay bằng các cột trong bảng tính hoặc hệ thống catalog. Tên nhóm là **vai trò**, không chứa thông tin nhạy cảm:

```yaml
dataset_id: DS-WEB-002
source_system: ecommerce_website
dataset_name: online_orders_current
description: Don hang duoc tao tren website, trang thai hien tai
business_domain: ecommerce_operations
grain: one_row_per_order_id
primary_key: [order_id]
business_time_field: ordered_at
business_timezone: Asia/Ho_Chi_Minh
business_owner_unit: Van hanh thuong mai dien tu
data_steward_unit: Phan tich thuong mai dien tu
technical_owner_unit: Nhom tich hop he thong
classification: internal_restricted_fields
refresh_target: every_30_minutes
approved_for: [online_order_count]
status: proposed
```

Để đưa ví dụ này vào thực tế, cần xác nhận chính xác trường thời gian, hệ thống mã hóa, mức phân loại, tình trạng dữ liệu hiện hành hay lịch sử trạng thái và cách đo độ trễ. Metadata là **đầu mối để kiểm chứng**, không thay thế việc đối soát với dữ liệu gốc.

## 11. Bài thực hành: lập danh mục và phân quyền sở hữu

Một công ty bán lẻ giả định muốn có dashboard gồm ba chỉ số: **số đơn đặt hôm qua**, **doanh thu đã ghi nhận trong tháng** và **số sản phẩm còn tồn cuối ngày**. Khảo sát ban đầu thu được:

| Mã tạm | Nguồn | Dữ kiện đang có | Vấn đề chưa rõ |
|---|---|---|---|
| S1 | Website | `order_id`, `created_at` UTC, `status`; một dòng trên đơn, nạp mỗi 30 phút; do Vận hành thương mại điện tử quản lý. | Chưa có người kiểm tra độ trễ và xác nhận bộ trạng thái. |
| S2 | ERP kế toán | Bút toán bán hàng với `posting_date`, `amount_vnd`; nạp hằng ngày sau chốt; do Tài chính – Kế toán quản lý. | Có nhiều dòng trên một chứng từ, chưa ghi rõ quy tắc chọn loại bút toán. |
| S3 | Hệ thống kho | `sku_id`, `warehouse_id`, `stock_qty`, `snapshot_at`; một dòng trên SKU/kho tại mỗi lần chụp; do Vận hành kho quản lý. | Chưa biết đơn vị tồn kho và thời điểm chụp cuối ngày. |

Nhóm BI phụ trách thiết kế dashboard và có một nhóm kỹ thuật tích hợp hệ thống xử lý các luồng nạp.

**Yêu cầu thực hiện:**

1. Đặt mã dataset ổn định, xác định **data owner theo đơn vị nghiệp vụ** và **technical owner** cho từng nguồn.
2. Ghi **grain, khóa và mốc thời gian** quan trọng của từng nguồn; nêu ít nhất một trường thông tin phải xác minh trước khi dùng.
3. Chọn nguồn ưu tiên cho từng KPI và giải thích vì sao không dùng trực tiếp một nguồn chung cho cả ba.
4. Chỉ định R/A cho hoạt động **phê duyệt định nghĩa số đơn đặt** và cho hoạt động **sửa lỗi nạp đơn bị trễ**.
5. Đề xuất hai quy tắc kiểm tra chất lượng và một tình huống cần thông báo đến người dùng dashboard.

### Hướng dẫn tự đối chiếu

| Dataset đề xuất | Đơn vị data owner | Technical owner | Độ hạt và khóa/mốc thời gian |
|---|---|---|---|
| `DS-WEB-ORDER` | Vận hành thương mại điện tử | Nhóm tích hợp | Một dòng/đơn; `order_id`; mốc đặt đơn từ `created_at` sau khi chuyển đúng múi giờ. |
| `DS-ERP-POSTING` | Tài chính – Kế toán | Nhóm tích hợp/ứng dụng ERP được phân công | Một dòng/bút toán hoặc dòng chứng từ; cần khóa bút toán phân biệt; `posting_date`. |
| `DS-WMS-STOCK` | Vận hành kho | Nhóm tích hợp/ứng dụng kho được phân công | Một dòng/SKU/kho/lần chụp; khóa gồm SKU, kho, thời điểm; `snapshot_at`. |

- **Số đơn đặt hôm qua:** ưu tiên S1; owner thương mại điện tử xác nhận trạng thái được tính và định nghĩa “hôm qua” theo múi giờ nghiệp vụ.
- **Doanh thu đã ghi nhận tháng:** ưu tiên S2, theo kỳ hạch toán và quy tắc được Tài chính – Kế toán phê duyệt; không cộng toàn bộ dòng ERP nếu chưa xác định loại bút toán, bút toán đảo hoặc điều chỉnh.
- **Tồn kho cuối ngày:** ưu tiên S3 nhưng phải chốt **đơn vị tính** (chiếc, hộp, kg…) và quy tắc chọn lần chụp tại từng kho. Không cộng số lượng khác đơn vị nếu chưa chuẩn hóa.
- **RACI ví dụ:** xác nhận định nghĩa đơn đặt → steward thương mại điện tử **R**, owner thương mại điện tử **A**, BI **C**, tích hợp **I**. Sửa lỗi nạp đơn trễ → nhóm tích hợp **A/R**, steward **C**, owner và BI **I**; nếu cần đổi SLA, đó là hoạt động phê duyệt riêng.
- **Kiểm tra chất lượng:** `order_id` không trùng trong S1; đối soát số đơn theo cùng ngày và bộ lọc; với S3 kiểm tra không trùng tổ hợp `sku_id + warehouse_id + snapshot_at` và xác định các SKU dùng đơn vị khác nhau.
- **Tình huống cần thông báo:** pipeline S1 chậm hơn mức độ trễ được thống nhất làm dashboard hiển thị thiếu đơn của hôm qua. Thông báo phải nêu phạm vi ảnh hưởng, thời gian dữ liệu mới nhất, đầu mối xử lý và trạng thái khắc phục.

Không có một ma trận vai trò duy nhất đúng cho mọi tổ chức. Đáp án cần thể hiện được **thẩm quyền nghiệp vụ, người thực hiện và trách nhiệm cuối** cho từng quyết định; ghi cả vấn đề chưa xác minh thay vì tự suy đoán.

## 12. Checklist sử dụng trước khi công bố một nguồn dữ liệu BI

Trước khi đánh dấu một dataset là **approved/production-ready**, hãy kiểm tra:

- [ ] Dataset có mã định danh, tên, mục đích và liên kết đến hệ thống gốc.
- [ ] Phạm vi dữ liệu, **độ hạt, khóa, mốc thời gian và múi giờ** được mô tả rõ.
- [ ] Có **data owner** ở đơn vị nghiệp vụ và đầu mối steward/technical owner đã nhận trách nhiệm.
- [ ] Đã xác nhận **KPI nào dùng nguồn này**, định nghĩa KPI và nguồn có thẩm quyền tương ứng.
- [ ] Đơn vị đo, tiền tệ, mã trạng thái và trường hợp ngoại lệ được ghi rõ.
- [ ] Tần suất cập nhật, độ trễ chấp nhận, thời điểm chốt và quy tắc đối soát đã thống nhất.
- [ ] Nguồn được phân loại truy cập và có quy trình cấp quyền phù hợp; danh mục không chứa bí mật đăng nhập.
- [ ] Có quy trình ghi nhận sự cố, người ra quyết định xử lý và phương án thông báo khi chất lượng không đạt.
- [ ] Đã kiểm tra các phụ thuộc dữ liệu và báo cáo; có phiên bản và ngày rà soát hồ sơ.

**Điểm mấu chốt:** danh mục nguồn dữ liệu có giá trị khi nó giúp đội BI **truy được số liệu về nguồn, tìm đúng người có thẩm quyền và biết cách xử lý sai lệch**. Nhờ đó, việc chuẩn hóa KPI, mô hình dữ liệu, bảng tính và dashboard sẽ dựa trên trách nhiệm minh bạch, chứ không phụ thuộc vào trí nhớ của một cá nhân hoặc tên một bảng trong cơ sở dữ liệu.
