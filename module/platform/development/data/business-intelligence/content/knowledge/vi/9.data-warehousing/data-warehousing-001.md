# Xác định vai trò của kho dữ liệu và data mart trong kiến trúc BI

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vai trò của **kho dữ liệu (data warehouse)** và **data mart** trong hệ thống Business Intelligence (BI), phân biệt chúng với cơ sở dữ liệu giao dịch và lớp báo cáo.
2. Mô tả đường đi của dữ liệu từ hệ thống nguồn qua thu thập, chuẩn hóa, mô hình phân tích và định nghĩa KPI đến Excel, Power BI, Tableau hoặc Looker.
3. Phân biệt data mart phụ thuộc và độc lập; nhận biết trường hợp mart là bảng vật lý, view hoặc lớp dữ liệu logic.
4. Đề xuất mức hạt, bảng fact, dimension, phép tổng hợp và cách dùng các chiều dùng chung để các bộ phận báo cáo nhất quán.
5. Đánh giá khi nào cần kho dữ liệu tập trung, khi nào nên bắt đầu bằng data mart, và cách kiểm chứng tính đúng đắn, cập nhật, phân quyền của giải pháp.

## 1. BI cần một nền dữ liệu chung để ra quyết định

Hệ thống bán hàng lưu đơn, hệ thống kho lưu nhập xuất, CRM lưu khách hàng và hệ thống tài chính lưu bút toán. Mỗi hệ thống tối ưu cho công việc riêng, nên cùng câu hỏi **“Doanh thu tháng này là bao nhiêu?”** có thể nhận được các kết quả khác nhau:

- Hệ thống đơn hàng tính đơn đã đặt, bao gồm cả đơn chưa hoàn thành.
- Hệ thống POS theo thời điểm bán thành công.
- Hệ thống kế toán theo kỳ hạch toán và quy tắc ghi nhận doanh thu.
- Một bảng Excel tự tổng hợp dữ liệu theo ngày tải và có thể bỏ sót đơn trả hàng đến muộn.

Trong module **BUSINESS_INTELLIGENCE**, mục tiêu là xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh: **chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo**. Kho dữ liệu và data mart hỗ trợ mục tiêu này bằng cách tổ chức dữ liệu từ nhiều nguồn thành cấu trúc có thể phân tích, kiểm tra và dùng lại.

**Kho dữ liệu (data warehouse, thường viết DW hoặc DWH)** là môi trường dữ liệu được tổ chức để tích hợp, lưu trữ và phục vụ phân tích trên nhiều chủ đề nghiệp vụ. Nó thường giữ lịch sử, quy tắc chuẩn hóa, dữ liệu đủ chi tiết để kiểm chứng và các cấu trúc tối ưu cho truy vấn phân tích.

**Data mart** là một tập dữ liệu được tổ chức cho một **lĩnh vực nghiệp vụ hoặc nhóm nhu cầu phân tích cụ thể**, ví dụ bán hàng, tồn kho, marketing hay tài chính. Mart có thể lấy dữ liệu đã chuẩn hóa từ warehouse hoặc, trong một số kiến trúc, trực tiếp từ nguồn khác. Mart có thể là các bảng lưu vật lý, view hoặc một lớp dữ liệu logic; không bắt buộc là một máy chủ hay cơ sở dữ liệu tách riêng.

Hai khái niệm mô tả **vai trò và phạm vi sử dụng** hơn là một sản phẩm công nghệ cố định.

## 2. Phân biệt warehouse, data mart và các lớp xung quanh

| Thành phần | Mục đích chính | Người hoặc quy trình sử dụng | Câu hỏi cần trả lời khi thiết kế |
|---|---|---|---|
| **Cơ sở dữ liệu giao dịch (OLTP)** | Ghi và xử lý đơn hàng, thanh toán, cập nhật trạng thái, nhập xuất | Ứng dụng vận hành, nhân viên nghiệp vụ | Giao dịch có được ghi đúng, an toàn và kịp thời không? |
| **Khu vực thu thập/staging** | Nhận dữ liệu gốc, giữ thông tin nguồn và chuẩn bị biến đổi | Pipeline dữ liệu, kiểm tra chất lượng | Dữ liệu lấy từ đâu, lúc nào, có thiếu hoặc trùng không? |
| **Kho dữ liệu (DW)** | Tích hợp nhiều nguồn, chuẩn hóa, quản lý lịch sử và tạo nền dữ liệu phân tích chung | Nhóm dữ liệu, nhóm phân tích, nhiều lĩnh vực nghiệp vụ | Các hệ thống có cùng cách hiểu về khách hàng, thời gian, sản phẩm, cửa hàng và sự kiện không? |
| **Data mart** | Chuẩn bị dữ liệu phù hợp cho một miền nghiệp vụ và nhóm báo cáo | Nhà phân tích, bộ phận kinh doanh, nhóm tài chính... | Người dùng cần những fact, dimension, mức tổng hợp và bộ lọc nào? |
| **Lớp ngữ nghĩa/KPI (semantic layer)** | Định nghĩa tên chỉ số, phép tính, quan hệ và quy tắc bộ lọc nhất quán | Dashboard, công cụ tự phục vụ phân tích | “Doanh thu thuần”, “biên gộp”, “khách mới” được tính một cách nào? |
| **Báo cáo và dashboard** | Trình bày thông tin theo câu hỏi và quy trình quyết định | Người quản lý, nhân viên vận hành | Ai cần thấy vấn đề nào, lúc nào, để làm gì? |

**OLTP và OLAP** mô tả hai kiểu xử lý khác nhau: OLTP thường tối ưu giao dịch nhỏ, cập nhật liên tục; OLAP phục vụ đọc, tổng hợp, so sánh nhiều chiều và dữ liệu lịch sử. Không nên mặc định dashboard chạy truy vấn nặng trực tiếp trên hệ thống đặt đơn đang phục vụ khách nếu điều đó ảnh hưởng tốc độ vận hành hoặc làm tăng rủi ro sử dụng dữ liệu chưa được chuẩn hóa.

### Những ngộ nhận cần tránh

- **“Warehouse là nơi lưu mọi tệp.”** Việc chứa nhiều tệp chưa bảo đảm dữ liệu đã liên kết đúng, có định nghĩa thống nhất hay đủ chất lượng cho KPI.
- **“Data mart chỉ là một dashboard.”** Dashboard là sản phẩm hiển thị; data mart là tập dữ liệu được thiết kế cho nhu cầu phân tích. Một mart có thể cấp cho nhiều dashboard hoặc bảng tính.
- **“Muốn có data mart thì nhất định phải triển khai warehouse vật lý trước.”** Data mart độc lập có thể được tạo trước; cần hiểu chi phí tích hợp về sau.
- **“Data mart nhỏ thì không cần quản trị.”** Một mart bán hàng sai định nghĩa KPI vẫn khiến nhiều quyết định sai, dù chỉ chứa vài bảng.
- **“Kho dữ liệu luôn chứa dữ liệu thời gian thực.”** Độ mới tùy cách đồng bộ, lịch xử lý và hợp đồng dịch vụ; warehouse cập nhật hằng ngày vẫn có thể đúng cho báo cáo tháng.

## 3. Vị trí trong kiến trúc BI

Một kiến trúc tham khảo:

~~~mermaid
flowchart TB
    A["POS / Đơn hàng"] --> D["Thu thập / Staging"]
    B["ERP / Kế toán"] --> D
    C["CRM / Khách hàng"] --> D
    D --> E["Kiểm tra và chuẩn hóa dữ liệu"]
    E --> F["Kho dữ liệu tích hợp và lưu lịch sử"]
    F --> G["Data mart Bán hàng"]
    F --> H["Data mart Tồn kho"]
    F --> I["Data mart Tài chính"]
    G --> J["Lớp ngữ nghĩa / KPI"]
    H --> J
    I --> J
    J --> K["Excel / Power BI / Tableau / Looker"]
    K --> L["Quyết định và theo dõi kết quả"]
~~~

Đây là **sơ đồ chức năng**, không phải yêu cầu phải triển khai từng khối thành máy chủ riêng. Trong một hệ thống nhỏ, warehouse, mart và lớp định nghĩa chỉ số có thể cùng chạy trên một nền tảng. Có trường hợp dashboard truy vấn trực tiếp warehouse hoặc một mô hình semantic thay vì đi qua mart vật lý.

### 3.1. Các bước và trách nhiệm chính

1. **Thu thập (ingestion):** lấy dữ liệu từ API, bản sao dữ liệu, truy vấn định kỳ, tệp hoặc thay đổi giao dịch (CDC nếu nguồn hỗ trợ). Cần giữ mã nguồn, thời điểm tải, phiên bản và quy tắc đồng bộ.
2. **Lưu và chuẩn hóa:** xử lý kiểu ngày, đơn vị, mã trạng thái, dữ liệu thiếu/trùng, liên kết mã sản phẩm/cửa hàng giữa hệ thống. Tài liệu hóa những trường hợp không thể tự động ghép.
3. **Tích hợp và giữ lịch sử ở warehouse:** thiết kế các sự kiện và thực thể dùng chung, lưu theo chính sách lịch sử, bảo toàn khả năng kiểm tra lại một con số đã công bố.
4. **Tạo mart theo nhu cầu báo cáo:** chọn dữ liệu cần dùng, mức chi tiết, cấu trúc dễ hiểu, bộ tổng hợp hoặc view phục vụ chủ đề nghiệp vụ.
5. **Định nghĩa metric và xuất báo cáo:** KPI có công thức, đơn vị, thời điểm, quyền truy cập và cách xử lý trường hợp ngoại lệ; dashboard thể hiện thời gian cập nhật và trạng thái dữ liệu.
6. **Đối soát và vận hành:** giám sát số dòng, khóa trùng, các tổng đối chiếu, chất lượng tải, thời gian hoàn thành và tác động khi nguồn thay đổi.

### 3.2. ETL hay ELT không quyết định có phải warehouse hay không

- **ETL (Extract–Transform–Load):** trích xuất, biến đổi rồi tải dữ liệu đã xử lý vào đích.
- **ELT (Extract–Load–Transform):** trích xuất, nạp vào nền lưu trữ/warehouse rồi dùng năng lực xử lý ở đích để biến đổi.

Cả hai cách đều có thể tạo warehouse và mart tốt. Chọn cách nào phụ thuộc hạ tầng, lưu lượng, độ trễ, yêu cầu quản trị và khả năng khôi phục. Điều quan trọng là **kiểm soát bản gốc, phiên bản phép biến đổi và bằng chứng đối soát**, không phải tên gọi ETL hay ELT.

## 4. Warehouse giải quyết những vấn đề gì?

### 4.1. Tạo cách hiểu chung cho dữ liệu

Ví dụ một khách có mã **KH-001** trong CRM và mã **C1001** trong hệ thống POS. Kho dữ liệu có thể chứa bảng đối chiếu định danh đã xác minh để phân tích hành trình khách qua nhiều hệ thống. Việc ghép cần quy tắc đáng tin; không nên tự gộp khách chỉ vì trùng tên hoặc số điện thoại gần giống.

Các khái niệm dùng chung thường gồm **ngày/kỳ**, **cửa hàng/vùng**, **sản phẩm/danh mục**, **khách hàng** và **tiền tệ**. Tuy vậy, thống nhất dữ liệu **không có nghĩa mọi KPI phải có cùng công thức**: “giá trị đơn đặt” và “doanh thu ghi nhận” có thể cùng tồn tại nếu được đặt tên và giải thích khác nhau.

### 4.2. Lưu lịch sử để so sánh qua thời gian

Hệ thống vận hành thường chỉ cần trạng thái mới nhất. BI cần biết trạng thái **tại thời điểm chốt** để so sánh đúng.

Ví dụ cửa hàng A chuyển từ vùng Nam sang vùng Trung vào ngày 01/12:

- Báo cáo “doanh thu tháng 11 theo **vùng tại thời điểm bán**” phải dùng vùng Nam.
- Báo cáo “doanh thu các cửa hàng đang **thuộc vùng Trung hiện nay**” có thể quy lại theo cơ cấu hiện tại.

Hai câu hỏi khác nhau. Mô hình cần lưu hoặc tái dựng được lịch sử thay đổi thuộc tính khi nghiệp vụ yêu cầu. Với dimension dạng **Slowly Changing Dimension Type 2 (SCD2)**, có thể giữ các phiên bản thuộc tính với khoảng hiệu lực; fact gắn phiên bản phù hợp với thời điểm nghiệp vụ. Đây là một lựa chọn thiết kế, không phải lúc nào cũng cần SCD2 cho mọi trường.

### 4.3. Giảm ghép nối dữ liệu lặp lại giữa các báo cáo

Nếu mỗi nhóm tự tải và làm sạch cùng dữ liệu bán hàng, các quy tắc về hoàn, hủy, ngày hạch toán dễ bị lệch. Tầng tích hợp chung tạo một vị trí để kiểm tra các quy tắc quan trọng. Data mart sử dụng kết quả đó, tập trung vào câu hỏi của từng bộ phận.

### 4.4. Cho phép kiểm tra ngược và đánh giá tác động

Một thẻ KPI có thể được truy vết qua measure → mart → fact chuẩn → bản ghi nguồn và lần xử lý. Khi nguồn sửa định nghĩa trường hay xuất hiện dữ liệu đến muộn, nhóm phụ trách biết cần cập nhật mô hình, kiểm tra mart và thông báo những báo cáo chịu ảnh hưởng.

## 5. Data mart giúp bộ phận nghiệp vụ sử dụng dữ liệu ra sao?

Giả sử warehouse có hàng trăm bảng tích hợp. Trưởng vùng bán hàng không nhất thiết cần biết bảng bút toán kế toán, lịch sử cấu hình POS và toàn bộ quan hệ dữ liệu. Họ cần một tập có tên rõ:

- Doanh thu thuần, giá vốn, lợi nhuận gộp và đơn hàng theo kỳ.
- Chiều cửa hàng, vùng, danh mục sản phẩm, kênh bán và ngày.
- Khả năng xem tổng theo tháng, mở sâu đến ngày/cửa hàng, rồi đối soát tới giao dịch khi có quyền.
- Quy tắc thời gian chốt, hoàn trả, mức độ mới của dữ liệu và quyền xem theo vùng.

**Data mart bán hàng** có thể cung cấp các bảng fact/dimension đúng mức hạt, bảng tổng hợp theo ngày/cửa hàng hoặc view dễ sử dụng. **Data mart tồn kho** có thể tập trung vào bản chụp lượng hàng còn lại theo kho/SKU và dòng nhập xuất. Hai mart có thể cùng dùng bảng thời gian và mã cửa hàng chuẩn để so sánh, nhưng phép tổng hợp của tồn kho cuối ngày **khác** phép tổng hợp doanh thu.

### 5.1. Data mart phụ thuộc và độc lập

| Tiêu chí | **Mart phụ thuộc (dependent)** | **Mart độc lập (independent)** |
|---|---|---|
| Nguồn chính | Warehouse hoặc lớp dữ liệu đã chuẩn hóa chung | Một/vài hệ thống nguồn hoặc pipeline riêng |
| Điểm mạnh | Tái sử dụng định nghĩa, khóa và lịch sử; dễ kiểm soát thống nhất giữa bộ phận | Có thể đáp ứng nhanh một nhu cầu cục bộ khi chưa có warehouse chung |
| Rủi ro | Phụ thuộc thời gian xử lý và thay đổi ở tầng chung | Dễ có nhiều định nghĩa khách hàng, doanh thu, sản phẩm; khó hợp nhất về sau |
| Phù hợp | Nhiều nhóm cần so sánh, phân tích chéo và chia sẻ KPI | Nhu cầu hẹp, nguồn ít, thời gian/nguồn lực giới hạn |
| Yêu cầu quản trị | Quản lý hợp đồng dữ liệu giữa warehouse và mart | Tài liệu hóa định nghĩa và kế hoạch đồng bộ với dữ liệu chung |

**Mart phụ thuộc không bắt buộc là bản sao vật lý.** Nó có thể là view hoặc lớp mô hình được quản lý, truy vấn dữ liệu chung theo quyền. Mart độc lập cũng cần kiểm tra dữ liệu, định nghĩa và phân quyền nghiêm túc.

### 5.2. Chọn mức hạt phù hợp thay vì chỉ lưu bảng tổng

Nếu mart chỉ lưu **doanh thu theo tháng và vùng**, dashboard sẽ hiển thị tổng nhanh nhưng không thể phân tích lý do tăng/giảm theo sản phẩm hay lần về giao dịch để điều tra sai lệch. Nếu nhu cầu thường xuyên mở sâu đến đơn hàng, cần giữ fact đủ chi tiết ở warehouse hoặc mart và phân quyền tương ứng.

Có thể duy trì **bảng tổng hợp** để tăng tốc, nhưng nó phải được tạo từ mức hạt chuẩn và có cách đối soát với dữ liệu chi tiết. Không nên kết hợp lẫn các mức hạt khi JOIN rồi cộng tiền.

## 6. Mô hình dữ liệu: fact, dimension và chiều dùng chung

Một mô hình phân tích phổ biến là **star schema (lược đồ hình sao)**:

~~~mermaid
flowchart TD
    D["dim_date: ngày / tháng / năm"] --> F["fact_sales_event: sự kiện bán / hoàn"]
    S["dim_store: cửa hàng / vùng"] --> F
    P["dim_product: sản phẩm / ngành hàng"] --> F
    F --> M["measure: doanh thu, giá vốn, lợi nhuận"]
    M --> R["mart bán hàng / semantic model / báo cáo"]
~~~

**Fact** ghi các sự kiện hoặc bản chụp có đại lượng cần phân tích: số lượng, tiền bán, giá vốn, tồn kho cuối ngày... **Dimension** cung cấp cách phân nhóm và lọc: ngày, sản phẩm, cửa hàng, khách hàng. Một bảng fact tốt cần mô tả rõ **mỗi dòng là gì** trước khi chọn khóa và công thức.

Ví dụ:

| Bảng | Mức hạt | Khóa / cột đáng chú ý | Cách sử dụng |
|---|---|---|---|
| **fact_sales_event** | Một sự kiện bán hoặc hoàn ở cấp dòng hàng | Khóa sự kiện nguồn; ngày hạch toán; khóa cửa hàng/sản phẩm; số tiền có dấu | Cộng doanh thu và giá vốn qua những sự kiện không trùng |
| **fact_inventory_snapshot** | Một SKU tại một kho ở **một thời điểm chốt** | Khóa SKU, kho, snapshot; số lượng cuối kỳ | Cộng theo SKU/kho tại cùng mốc, **không cộng snapshot nhiều ngày** |
| **dim_date** | Một ngày trong lịch báo cáo | Ngày, tuần, tháng, quý, năm tài chính | Bộ lọc thời gian thống nhất |
| **dim_store** | Một phiên bản cửa hàng theo chính sách lịch sử | Mã cửa hàng, vùng, ngày hiệu lực nếu có SCD2 | So sánh cửa hàng và vùng đúng cách quy kỳ |
| **dim_product** | Một phiên bản sản phẩm theo chính sách lịch sử | Mã SKU, loại, ngành hàng | Nhóm doanh thu, tồn kho theo sản phẩm |

Các **dimension dùng chung (conformed dimensions)** giúp nhiều fact/mart sử dụng cùng quy ước cửa hàng, thời gian, sản phẩm. Không nên hiểu điều này là phải JOIN thẳng fact bán hàng với fact tồn kho: chúng có mức hạt khác nhau, JOIN trực tiếp có thể nhân bản doanh thu hoặc tồn kho. Hãy tổng hợp từng fact ở cấp phù hợp rồi so sánh qua các chiều chung.

**KPI phải tôn trọng khả năng cộng:** doanh thu dạng dòng phát sinh có thể cộng qua kỳ/cửa hàng không trùng; tồn kho cuối kỳ là bán cộng được theo thời gian; biên lợi nhuận gộp % phải tính bằng **tổng lợi nhuận gộp / tổng doanh thu thuần**, không lấy trung bình đơn giản tỷ lệ từng dòng.

## 7. Tình huống xuyên suốt: từ sự kiện nguồn đến data mart bán hàng

Giả sử doanh nghiệp bán lẻ có **hai cửa hàng A và B**, dùng hệ thống POS để ghi bán hàng và hoàn trả. Nhóm BI xây một kho dữ liệu dùng chung; data mart bán hàng phục vụ trưởng vùng. Đây là **dữ liệu giả định cho học tập**, không phải số liệu doanh nghiệp thực.

Các quy ước minh họa:

- Ngày báo cáo là **ngày hạch toán** sự kiện theo múi giờ **Asia/Ho_Chi_Minh**.
- Bảng fact có mức hạt **một sự kiện bán hoặc hoàn tiền của một dòng hàng**, với ID duy nhất cho mỗi sự kiện trong nguồn.
- **Doanh thu thuần** đã trừ giảm giá; hoàn trả được ghi bằng **sự kiện doanh thu âm** tại ngày hạch toán hoàn.
- **Giá vốn** của hàng trả được đảo dấu nếu hàng được nhận lại theo quy tắc nghiệp vụ trong ví dụ. Dữ liệu mẫu giả định cả bốn sự kiện đã được hạch toán và xác minh.
- Không tính chi phí marketing, vận chuyển, quản lý hoặc thuế bổ sung vào phép tính minh họa. Đơn vị tiền là **VND**.

### 7.1. Dữ liệu chi tiết ở warehouse

| event_id | Ngày hạch toán | Cửa hàng | Loại sự kiện | Doanh thu thay đổi (VND) | Giá vốn thay đổi (VND) |
|---|---|---|---|---:|---:|
| EV01 | 01/11/2026 | A | Bán | +1.000.000 | +650.000 |
| EV02 | 01/11/2026 | B | Bán | +700.000 | +420.000 |
| EV03 | 02/11/2026 | A | Bán | +500.000 | +300.000 |
| EV04 | 03/11/2026 | B | Hoàn | −200.000 | −120.000 |
| **Tổng** | | | | **2.000.000** | **1.250.000** |

Người quản trị dữ liệu cần giữ `source_system`, `source_event_type`, `source_event_id`, khóa định danh gốc, phiên bản xử lý và thời điểm cập nhật bên cạnh các cột ở bảng minh họa. Các mã trên chỉ là ví dụ hiển thị; trong thực tế khóa cần phân biệt được các hệ thống và loại sự kiện khác nhau.

### 7.2. Từ warehouse đến mart

Mart có thể xuất một view/tổng hợp theo ngày và cửa hàng:

| Ngày | Cửa hàng | Doanh thu thuần (VND) | Giá vốn (VND) | Lợi nhuận gộp (VND) |
|---|---|---:|---:|---:|
| 01/11 | A | 1.000.000 | 650.000 | 350.000 |
| 01/11 | B | 700.000 | 420.000 | 280.000 |
| 02/11 | A | 500.000 | 300.000 | 200.000 |
| 03/11 | B | −200.000 | −120.000 | −80.000 |
| **Tổng** | | **2.000.000** | **1.250.000** | **750.000** |

Số liệu khi báo cáo theo cửa hàng:

| Cửa hàng | Doanh thu thuần | Giá vốn | Lợi nhuận gộp | Biên lợi nhuận gộp |
|---|---:|---:|---:|---:|
| A | 1.500.000 | 950.000 | 550.000 | **36,67%** |
| B | 500.000 | 300.000 | 200.000 | **40,00%** |
| **Toàn công ty** | **2.000.000** | **1.250.000** | **750.000** | **37,50%** |

**Cách tính đúng:** lợi nhuận gộp = doanh thu thuần − giá vốn; biên gộp toàn công ty = 750.000 / 2.000.000 × 100% = **37,50%**. Không lấy trung bình giản đơn 36,67% và 40% vì doanh thu làm mẫu số của hai cửa hàng khác nhau.

Một truy vấn đơn giản trên fact chuẩn để tạo dữ liệu cho mart (tên bảng/cột minh họa; cú pháp `month_key` cần có ở dimension):

~~~sql
SELECT
    d.month_key,
    s.store_code,
    SUM(f.revenue_delta_vnd) AS net_revenue_vnd,
    SUM(f.cogs_delta_vnd) AS cogs_vnd,
    SUM(f.revenue_delta_vnd - f.cogs_delta_vnd) AS gross_profit_vnd
FROM fact_sales_event AS f
JOIN dim_date AS d
  ON f.posting_date_key = d.date_key
JOIN dim_store AS s
  ON f.store_key = s.store_key
WHERE d.month_key = '2026-11'
GROUP BY d.month_key, s.store_code;
~~~

**Điều kiện để kết quả đúng:** fact có một dòng cho mỗi sự kiện hợp lệ, khóa dimension ánh xạ một cách rõ ràng; không có JOIN một-nhiều làm nhân sự kiện; đơn vị tiền và ngày hạch toán thống nhất; hoàn trả đã được xử lý đúng dấu. Nếu `dim_store` giữ lịch sử SCD2, `store_key` trên fact phải trỏ đúng phiên bản dimension theo chính sách lịch sử đã chốt.

### 7.3. Data mart và lớp KPI phục vụ hai câu hỏi khác nhau

- **Mart cung cấp dữ liệu:** bao nhiêu doanh thu và giá vốn theo cửa hàng, ngày, sản phẩm? Có thể truy ngược về fact khi cần đối soát.
- **Lớp KPI xác định phép tính:** biên gộp của bộ lọc hiện tại = SUM(lợi nhuận gộp) / SUM(doanh thu thuần), với quy tắc xử lý mẫu số bằng 0 và dữ liệu chưa chốt.

Lớp KPI có thể nằm trong mart, warehouse hoặc semantic model của công cụ BI; điều quan trọng là được kiểm soát phiên bản và dùng nhất quán giữa nhiều báo cáo. Mart cũng có thể chứa measure được định nghĩa sẵn nếu hạ tầng hỗ trợ; không nhất thiết phải thêm một thành phần vật lý chỉ để có lớp KPI.

### 7.4. Từ dashboard truy ngược về nguồn

Giả sử thẻ “Doanh thu thuần tháng 11” hiển thị **2.000.000 VND**. Đường kiểm tra cần đi được:

~~~text
Thẻ dashboard: doanh thu thuần tháng 11
  -> Metric net_revenue_vnd (định nghĩa, phiên bản và bộ lọc)
  -> Mart bán hàng theo tháng/cửa hàng
  -> fact_sales_event ở mức sự kiện
  -> EV01, EV02, EV03, EV04
  -> chứng từ bán/hoàn trong POS và thông tin lần đồng bộ
~~~

Nếu dashboard lại hiển thị **2.200.000 VND**, một giả thuyết cần kiểm tra là khoản hoàn EV04 chưa được nạp; khi đó số tiền bán trước hoàn = 2.200.000 VND. **Đây chỉ là giả thuyết điều tra, chưa phải kết luận**: cũng phải kiểm tra kỳ, quyền xem, bộ lọc, dấu giao dịch, phiên bản metric và trạng thái dữ liệu.

## 8. Thiết kế warehouse và mart theo từng bối cảnh

Không phải tổ chức nào cũng cần triển khai một warehouse lớn ngay. Hãy bắt đầu từ câu hỏi và phạm vi quyết định:

| Bối cảnh | Cách bắt đầu hợp lý | Điểm cần kiểm soát |
|---|---|---|
| Một nhóm theo dõi một nguồn dữ liệu nhỏ, ít thay đổi | Bảng dữ liệu được chuẩn hóa, mô hình đơn giản hoặc mart cục bộ | Công thức KPI, quyền và lịch cập nhật; khả năng chuyển đổi về sau |
| Nhiều phòng ban cần cùng mã khách/cửa hàng và đối chiếu KPI | Tầng dữ liệu tích hợp dùng chung rồi xây các mart theo chủ đề | Định danh chung, ngữ nghĩa, lịch sử, chất lượng và sở hữu |
| Nhu cầu gần thời gian thực như cảnh báo tồn kho | Pipeline cập nhật ngắn, mô hình trạng thái đúng mốc và cách cảnh báo | Độ trễ nguồn, hiệu lực sự kiện, yêu cầu SLA, xử lý dữ liệu đến muộn |
| Báo cáo tài chính chốt kỳ, cần tái dựng số cũ | Mô hình có lịch sử và thông tin phiên bản/chốt kỳ, mart tài chính rõ phạm vi | Quy tắc hạch toán, điều chỉnh sau chốt, truy vết và quyền truy cập |
| Nhiều dashboard chậm khi truy vấn chi tiết | Xem lại mô hình, truy vấn, cấu trúc lưu trữ hoặc bảng tổng hợp phù hợp | Kết quả bảng tổng phải đối soát với dữ liệu chi tiết |

**Data lake và lakehouse** là các lựa chọn nền tảng/lưu trữ có thể góp mặt trong kiến trúc hiện đại. Chúng không tự thay thế nhu cầu chuẩn hóa KPI, quản trị lịch sử và thiết kế mart. Cùng một tổ chức có thể lưu dữ liệu thô ở lake, tổ chức bảng đã quản trị cho phân tích và cung cấp mart cho bộ phận nghiệp vụ. Tên công nghệ không bảo đảm chất lượng nếu thiếu quy tắc dữ liệu.

## 9. Các điều kiện vận hành để kiến trúc tạo giá trị

### 9.1. Chất lượng và đối soát

Nhóm BI nên có phép kiểm tra ở từng tầng:

| Điểm kiểm tra | Ví dụ tiêu chí nghiệm thu |
|---|---|
| Thu thập nguồn | Số sự kiện hợp lệ đã nạp theo kỳ; mã nguồn không trùng; có cảnh báo khi nguồn chưa gửi đủ |
| Chuẩn hóa | Ngày, đơn vị tiền, trạng thái, khóa tham chiếu đúng quy tắc; sự kiện không ánh xạ được được ghi riêng |
| Warehouse | Khóa fact duy nhất theo mức hạt; quan hệ dimension hợp lệ; có thể truy đến bản ghi nguồn |
| Mart | Tổng tiền sau nhóm theo cửa hàng bằng tổng ở fact với cùng kỳ và điều kiện lọc |
| Semantic/KPI | Biên gộp tính lại từ tổng tử/mẫu số, không SUM các tỷ lệ; quy tắc mẫu số 0 rõ ràng |
| Báo cáo | Bộ lọc, quyền xem, thời điểm chốt và kết quả hiển thị trùng với số đã nghiệm thu |

Trong dữ liệu mẫu, một phép đối soát trực tiếp là **1.000.000 + 700.000 + 500.000 − 200.000 = 2.000.000 VND**. Một phép đối soát khác là **1.500.000 + 500.000 = 2.000.000 VND** từ hai cửa hàng; cả hai phải dùng cùng phạm vi và phiên bản dữ liệu.

### 9.2. Độ mới, lịch cập nhật và dữ liệu đến muộn

Một dashboard doanh thu có thể chấp nhận cập nhật sáng hôm sau; một cảnh báo hàng sắp hết có thể cần thời gian ngắn hơn. Cần ghi:

- **Event time:** giao dịch hoặc trạng thái có hiệu lực khi nào.
- **Ingestion time:** dữ liệu đến hệ thống phân tích khi nào.
- **Refresh/publication time:** mart hoặc dashboard cập nhật thành công khi nào.
- **Cutoff:** báo cáo đã tính sự kiện đến mốc nào, dữ liệu muộn được bổ sung vào kỳ cũ hay ghi điều chỉnh vào kỳ mới.

Nếu POS gửi hoàn trả EV04 muộn, kỳ báo cáo có thể thay đổi sau lần cập nhật. Việc tính lại hay giữ bản đã công bố phải theo chính sách được phê duyệt. Ghi rõ phiên bản và thời điểm dữ liệu trên báo cáo để người xem không hiểu số cũ là số mới nhất.

### 9.3. Bảo mật và phân quyền

Warehouse có thể lưu giao dịch cấp khách hàng, còn trưởng vùng chỉ cần tổng theo cửa hàng và những đơn thuộc quyền xử lý. Mart và lớp BI nên phân quyền theo vai trò, kiểm soát việc xuất chi tiết, hạn chế trường nhạy cảm và không đưa mật khẩu hoặc token vào metadata. Một bảng tổng hợp có thể giảm phạm vi lộ dữ liệu nhưng vẫn cần xem xét rủi ro suy ngược khi nhóm có rất ít bản ghi.

### 9.4. Trách nhiệm, chi phí và thay đổi

Xác định ai sở hữu định nghĩa KPI, ai vận hành pipeline, ai phụ trách mô hình, ai được duyệt thay đổi và ai nhận cảnh báo thất bại. Các quyết định về tần suất cập nhật, số bảng tổng hợp, thời gian lưu lịch sử và năng lực tính toán có đánh đổi chi phí. Đừng xây trước nhiều mart tương tự nhau nếu chúng chỉ sao chép dữ liệu và logic mà không giải quyết nhu cầu khác biệt.

Khi thay đổi nguồn, cần lần theo quan hệ phụ thuộc **nguồn → warehouse → mart → metric → báo cáo** để xác định phần cần kiểm thử lại.

## 10. Quy trình đề xuất để bắt đầu một mart bán hàng

1. **Chốt quyết định kinh doanh:** ai cần so sánh doanh thu, lợi nhuận, theo kỳ/cửa hàng và hành động sau khi xem.
2. **Viết từ điển KPI:** doanh thu là đơn đặt hay doanh thu hạch toán, xử lý hoàn trả ra sao, giá vốn và biên gộp có cùng phạm vi không.
3. **Liệt kê nguồn và chủ sở hữu:** POS, ERP, CRM; xác nhận khóa giao dịch, ngày hiệu lực, tần suất và giới hạn dữ liệu.
4. **Chọn mức hạt và mô hình:** một sự kiện bán/hoàn ở fact, các dimension ngày, cửa hàng, sản phẩm. Tách snapshot tồn kho nếu có.
5. **Xây tầng chuẩn và mart có thể kiểm tra:** lưu khóa/truy vết, tạo tổng hợp theo nhu cầu và định nghĩa cách truy về chi tiết.
6. **Đối soát bằng dữ liệu mẫu:** thử trường hợp hoàn tiền, đơn trùng, thiếu cửa hàng, mã sản phẩm đổi và dữ liệu đến muộn.
7. **Cấp quyền, gắn lịch làm mới và công bố:** kiểm tra dữ liệu có kịp họp, báo lỗi khi trễ, ghi mốc dữ liệu và phiên bản KPI.
8. **Theo dõi thực tế sử dụng:** người dùng có ra được quyết định mong muốn không, những câu hỏi mới có cần mở rộng mức hạt hay thêm mart khác.

## 11. Bài thực hành

Sử dụng duy nhất **bốn sự kiện giả định** ở mục 7. Không cần hệ thống dữ liệu thực tế.

1. Giải thích vì sao báo cáo của trưởng vùng nên dùng một mart bán hàng đã chuẩn hóa thay vì tự ghép bảng giao dịch POS với bảng hoàn trả trong từng file Excel. Nêu ít nhất **hai lợi ích** và **một giới hạn** của mart.
2. Xác định **mức hạt** của fact bán hàng và đề xuất ba dimension có thể dùng chung cho mart bán hàng và mart tồn kho. Giải thích vì sao không JOIN trực tiếp hai fact rồi SUM mọi cột.
3. Tính **doanh thu thuần, giá vốn, lợi nhuận gộp và biên gộp toàn công ty**; tính riêng doanh thu thuần cửa hàng B.
4. Giả sử báo cáo chỉ lấy các sự kiện loại **Bán**. Hãy tính doanh thu hiển thị và chênh lệch so với KPI đã quy định, rồi nêu hướng truy vết để tìm nguyên nhân.
5. Phác thảo kiến trúc bằng các khối: POS, staging, kho dữ liệu, data mart, lớp KPI, dashboard; nêu **một phép đối soát** và **một quy tắc phân quyền**.
6. Nếu trưởng vùng hỏi **“tồn kho còn bao nhiêu cuối tháng 11?”**, bạn cần một fact nào, mức hạt nào và phép tổng hợp theo thời gian ra sao?

### Gợi ý tự đối chiếu

- Mart giúp dùng chung quy tắc hoàn trả và mã cửa hàng, đơn giản hóa cách khai thác, có thể kiểm tra ngược đến giao dịch. Giới hạn: một mart chỉ chứa tổng theo tháng/vùng sẽ không hỗ trợ phân tích đến từng đơn nếu không có đường truy vấn vào fact chi tiết.
- Mức hạt fact doanh thu là một sự kiện bán/hoàn ở cấp dòng hàng; dimension dùng chung có thể là ngày, cửa hàng và sản phẩm. Tồn kho là snapshot theo SKU/kho/ngày, nên JOIN trực tiếp có thể nhân dòng tiền hoặc hàng tồn.
- Doanh thu thuần = **2.000.000 VND**; giá vốn = **1.250.000 VND**; lợi nhuận gộp = **750.000 VND**; biên gộp = **37,50%**. Doanh thu thuần B = **700.000 − 200.000 = 500.000 VND**.
- Chỉ lấy sự kiện bán sẽ cho **2.200.000 VND**, cao hơn KPI đúng **200.000 VND**. Kiểm tra filter `event_type`, có đủ EV04, ngày hạch toán của hoàn trả và lịch nạp dữ liệu.
- Có thể yêu cầu tổng mart khớp tổng fact ở cùng kỳ/bộ lọc; trưởng vùng chỉ được xem dữ liệu thuộc vùng mình được cấp quyền.
- Fact tồn kho cuối kỳ có mức hạt một SKU/một kho/một thời điểm chốt. Cần lấy snapshot **tại mốc cuối kỳ hợp lệ và đầy đủ** rồi cộng các kho/SKU không chồng lặp; không SUM số tồn cuối từng ngày trong tháng.

## Ghi nhớ

**Warehouse tạo nền dữ liệu tích hợp, có lịch sử và kiểm chứng được cho nhiều chủ đề nghiệp vụ. Data mart tổ chức phần dữ liệu phù hợp với một nhóm câu hỏi, người dùng và quyết định cụ thể.** Mart có thể phụ thuộc hoặc độc lập, vật lý hoặc logic; điểm cốt lõi là giữ đúng mức hạt, định nghĩa KPI, quan hệ với dữ liệu nguồn và chính sách cập nhật. Khi warehouse, mart, lớp ngữ nghĩa và dashboard được thiết kế thành một chuỗi có thể đối soát, các báo cáo Excel, Power BI, Tableau hoặc Looker mới giúp người dùng đưa ra quyết định từ số liệu nhất quán.
