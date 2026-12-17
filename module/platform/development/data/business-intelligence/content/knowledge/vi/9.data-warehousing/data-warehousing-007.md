# Phân định trách nhiệm giữa đội dữ liệu và đội phát triển BI

Một doanh nghiệp có thể lưu dữ liệu giao dịch trong kho dữ liệu (*data warehouse*), xây dựng mô hình chỉ số và trình bày bảng điều khiển bằng **Excel, Power BI, Tableau hoặc Looker**. Nhưng khi báo cáo doanh thu không khớp, câu hỏi đầu tiên thường là: **“Đội dữ liệu chịu trách nhiệm hay đội BI chịu trách nhiệm?”**

Câu trả lời phụ thuộc **sai lệch phát sinh ở lớp nào, ai có thẩm quyền định nghĩa chỉ số và hợp đồng bàn giao đã quy định gì**. Chia việc chỉ theo tên phần mềm hoặc câu nói “Data làm dữ liệu, BI làm biểu đồ” sẽ bỏ sót những công việc chung như thống nhất grain, công thức KPI, lịch cập nhật, quyền truy cập và kiểm thử trước phát hành.

Bài thuộc chương **Kho dữ liệu** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, kiểm tra số liệu và vận hành báo cáo định kỳ. Bài hướng dẫn phân định trách nhiệm theo **sản phẩm dữ liệu và tiêu chí nghiệm thu**, đồng thời xử lý các điểm giao nhau giữa đội dữ liệu, đội phát triển BI, chủ nghiệp vụ và bên sở hữu hệ thống nguồn. Các ví dụ và cam kết thời gian trong bài đều là **giả định học tập**, cần được thống nhất lại khi áp dụng thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả luồng **hệ thống nguồn → kho dữ liệu → data mart → semantic model → báo cáo** và xác định người phụ trách ở từng lớp.
2. Phân biệt trách nhiệm **đảm bảo nguồn dữ liệu**, **hiện thực dữ liệu có thể dùng lại**, **định nghĩa nghiệp vụ KPI** và **trình bày/phân phối thông tin**.
3. Lập ma trận **RACI** với đầu mối chịu trách nhiệm cuối cùng cho mỗi hoạt động quan trọng.
4. Thiết kế **hợp đồng bàn giao** giữa đội dữ liệu và BI: grain, khóa, phạm vi, độ trễ, chất lượng, phiên bản, quyền và điều kiện nghiệm thu.
5. Phân loại và điều phối sự cố khi số liệu sai, nguồn chậm, dashboard lỗi hoặc quyền truy cập không đúng.
6. Đề xuất quy trình thay đổi, kiểm thử và phát hành giúp hai đội phối hợp mà vẫn truy vết được trách nhiệm.

## 1. Vì sao phải phân định trách nhiệm?

Một báo cáo có thể bị sai ở nhiều lớp dù mọi bước riêng lẻ đều “chạy thành công”:

- Nguồn chưa gửi đủ đơn từ kênh cửa hàng, nhưng pipeline nạp xong không phát lỗi.
- Kho dữ liệu nối bảng đơn với nhiều lần hoàn tiền khiến giá trị thanh toán bị **nhân bản**.
- Data mart chứa số chuẩn, nhưng một measure trong Power BI lại cộng **tỷ lệ theo nhóm** thay vì tính từ tổng tử số và mẫu số.
- Tableau extract chưa làm mới, trong khi kho đã có số kỳ mới.
- Một nhân viên được gán quyền vùng hiện tại nhưng dashboard lộ giao dịch của vùng khác.
- Bộ phận Kinh doanh và Tài chính sử dụng **hai định nghĩa “doanh thu thuần”** đã khác nhau từ trước.

Kết luận “báo cáo sai là lỗi của BI” hoặc “warehouse đúng là trách nhiệm xong rồi” đều không giải quyết được chuỗi nguyên nhân. Cần có **đường đi dữ liệu**, **định nghĩa KPI được phê duyệt**, **các bài kiểm thử ở điểm bàn giao** và **đầu mối xử lý khi sai lệch xuất hiện**.

Một hệ thống vận hành tốt giúp trả lời:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Dữ liệu này lấy từ đâu? | Source ID, lineage, version/schema, người sở hữu nguồn |
| Một dòng đại diện cho điều gì? | Grain, khóa duy nhất, quy tắc khử trùng |
| Số được tính theo quy tắc nào? | Metric ID, công thức, kỳ, bộ lọc, phiên bản, người phê duyệt |
| Nguồn đã đủ và đúng kỳ chưa? | Manifest, watermark, coverage, kết quả đối soát |
| Báo cáo đang hiển thị bản nào? | Partition/snapshot, trạng thái refresh, thời điểm công bố |
| Ai tiếp nhận khi có lỗi? | Chủ sở hữu sản phẩm dữ liệu, người trực vận hành, quy trình escalation |

## 2. Ranh giới trách nhiệm theo từng lớp kiến trúc

### 2.1. Luồng từ hệ thống nguồn đến quyết định kinh doanh

~~~mermaid
flowchart TD
    S["Hệ thống nguồn: giao dịch, CRM, ERP"] --> L["Landing / Raw / Staging"]
    L --> C["Core warehouse: chuẩn hóa khóa và lịch sử"]
    C --> M["Certified data mart: fact/dimension dùng chung"]
    M --> B["BI semantic model: measure, quan hệ và quyền báo cáo"]
    B --> R["Dashboard / Excel / Tableau / Looker"]
    R --> D["Quyết định và phản hồi nghiệp vụ"]
    O["Business Metric Owner: định nghĩa và phê duyệt KPI"] -.-> M
    O -.-> B
    Q["Kiểm soát dữ liệu và phát hành"] -.-> C
    Q -.-> M
    Q -.-> B
~~~

Đây là **sơ đồ trách nhiệm tham khảo**, không bắt buộc mọi doanh nghiệp phải có toàn bộ các lớp vật lý. Một hệ thống nhỏ có thể kết hợp staging và core; một kiến trúc lớn có thể tách thêm lớp lakehouse, feature store, semantic service hoặc nhiều data mart.

### 2.2. Phân định mặc định

| Lớp / sản phẩm | Đội chịu trách nhiệm triển khai và vận hành chính | Đầu ra cam kết |
|---|---|---|
| **Hệ thống nguồn và hợp đồng trích xuất** | **Chủ hệ thống nguồn** cùng đội dữ liệu | Trường, khóa, trạng thái, lịch cung cấp và quy tắc thay đổi nguồn |
| **Ingestion, raw/staging, CDC và lịch sử nguồn** | **Đội dữ liệu** | Dữ liệu nạp đúng phạm vi, không lặp ngoài quy ước, có watermark, log và khả năng truy vết |
| **Core warehouse** | **Đội dữ liệu** | Khóa chuẩn, grain, ánh xạ hệ thống, lịch sử, fact/dimension nền tảng, kiểm tra chất lượng |
| **Certified/shared data mart** | **Đội dữ liệu**, với yêu cầu và nghiệm thu chung từ BI/nghiệp vụ | Bảng có hợp đồng dữ liệu ổn định, phạm vi đủ, số tổng được đối soát |
| **Semantic model / lớp đo lường BI** | **Đội phát triển BI** | Quan hệ đúng, measure dùng định nghĩa đã phê duyệt, mô hình lọc và phân quyền ở lớp tiêu thụ |
| **Báo cáo, dashboard, bảng tính phân phối** | **Đội phát triển BI** | Trải nghiệm sử dụng, bộ lọc, biểu đồ, thời gian làm mới, kiểm tra quyền và hiệu năng |
| **Ý nghĩa KPI và quyết định nghiệp vụ** | **Chủ sở hữu KPI/nghiệp vụ** | Một định nghĩa có thẩm quyền, mục đích, ngoại lệ, ngày hiệu lực và tiêu chí chấp nhận |

Đây là cách phân công **mặc định để bắt đầu thảo luận**, không phải quy luật cứng. Có tổ chức giao đội BI xây data mart riêng hoặc giao đội dữ liệu phát triển semantic model dùng chung. Khi chuyển ranh giới, phải chuyển **cả trách nhiệm kiểm thử, tài liệu, giám sát và hỗ trợ vận hành**; không thể chỉ chuyển quyền viết SQL.

### 2.3. Ba quy tắc giúp tránh khoảng trống trách nhiệm

**Quy tắc 1 — Giao sản phẩm, không chỉ giao tác vụ.** Đội dữ liệu không chỉ “cấp một bảng”; họ bàn giao một sản phẩm có grain, khóa, lịch chốt, kiểm thử và người chịu trách nhiệm. Đội BI không chỉ “vẽ biểu đồ”; họ cung cấp một trải nghiệm quyết định có tính nhất quán của KPI, bộ lọc, quyền và trạng thái cập nhật.

**Quy tắc 2 — Phê duyệt ý nghĩa tách khỏi hiện thực kỹ thuật.** Business Metric Owner quyết định “đơn nào được tính”, “hoàn tiền thuộc kỳ nào”; đội dữ liệu và BI hiện thực, chứng minh phép tính khớp định nghĩa. Người viết SQL hoặc DAX **không tự ý đổi KPI** khi gặp số bất thường.

**Quy tắc 3 — Một cổng bàn giao không kết thúc trách nhiệm phối hợp.** Khi dashboard sai, hai đội cần đối soát ở đúng ranh giới. Đội dữ liệu hỗ trợ truy nguồn, BI hỗ trợ truy model/visual; một đầu mối điều phối sự cố bảo đảm không ai phải tự chuyển ticket qua lại.

## 3. Các vai trò phải tách biệt về quyền quyết định

| Vai trò | Trách nhiệm điển hình | Không tự quyết thay vai trò khác |
|---|---|---|
| **Source Owner** — chủ nguồn | Mô tả nghiệp vụ phát sinh dữ liệu, schema gốc, lịch gửi, tính hợp lệ của sự kiện | Định nghĩa toàn bộ KPI liên phòng ban |
| **Data Lead / Data Engineering** | Thiết kế ingestion, warehouse, bảng chuẩn, lineage, đối soát, độ tươi, phục hồi pipeline | Quyết định “doanh thu thuần” theo ý riêng |
| **BI Lead / BI Developer** | Xây semantic, measure, dashboard, dữ liệu xuất, bộ lọc, kiểm thử hiển thị, hỗ trợ người dùng | Tự bỏ qua hợp đồng dữ liệu hoặc phê duyệt nghiệp vụ |
| **Business Metric Owner** | Chốt ý nghĩa, phạm vi KPI, chính sách thời gian, tiêu chí nghiệm thu, xử lý tranh chấp | Tự sửa model sản xuất mà không kiểm thử |
| **Data Steward / Governance** | Duy trì từ điển, chất lượng, quản trị thay đổi, lineage, hồ sơ bàn giao | Thay chủ sở hữu KPI phê duyệt ý nghĩa khi chưa được ủy quyền |
| **Security / Data Access Owner** | Phê duyệt và giám sát chính sách quyền, dữ liệu nhạy cảm | Mở quyền không theo nhu cầu đã duyệt |
| **Business Consumer** | Mô tả quyết định, thử nghiệm báo cáo, thông báo sai lệch và xác nhận tính hữu ích | Ghi đè chỉ số chuẩn trong báo cáo dùng chung |

Trong nhóm nhỏ, một người có thể kiêm hai vai trò. Tuy nhiên hồ sơ vẫn nên thể hiện **người chịu trách nhiệm cuối cùng (Accountable)** và người thay thế, đặc biệt đối với dữ liệu tài chính hoặc báo cáo có tác động lớn.

### 3.1. Ai sở hữu metric dùng chung?

Ví dụ chỉ số **Net After Refund** có công thức đơn giản:

**Giá trị thanh toán hợp lệ − số tiền hoàn đã xác nhận theo quy tắc phân kỳ được duyệt.**

- **Metric Owner** quyết định thanh toán và hoàn tiền nào được đưa vào, kỳ ghi nhận, thời điểm khóa kỳ.
- **Đội dữ liệu** chuẩn hóa giao dịch và cung cấp các số tiền, trạng thái, khóa đơn, snapshot đúng grain.
- **Đội BI** triển khai phép đo trong semantic model hoặc dùng measure đã được chứng nhận, đảm bảo bộ lọc và biểu đồ không làm đổi ý nghĩa.
- **Steward/kiểm soát** đối soát và quản lý lịch sử phiên bản, nếu được giao.
- **Chủ báo cáo** xác nhận cách thể hiện phục vụ quyết định kinh doanh.

Nếu hai đội đều có khả năng viết công thức, cần chốt **một nơi chính thức làm nguồn định nghĩa đo lường** (certified metric). Có thể tính sẵn KPI ở warehouse hoặc định nghĩa bằng semantic layer; nhưng không để hai bản độc lập cùng mang nhãn “chính thức” mà thiếu quy tắc đối soát.

## 4. Ma trận RACI cho quy trình kho dữ liệu và BI

Quy ước **R = Responsible (thực hiện)**, **A = Accountable (chịu trách nhiệm cuối cùng)**, **C = Consulted (được tham vấn)**, **I = Informed (được thông báo)**. Mỗi hoạt động trong ma trận dưới có **một đầu mối A**; các hoạt động có cổng phê duyệt khác nhau được tách thành hàng riêng.

| Hoạt động | Nguồn (S) | Dữ liệu (D) | BI (B) | Nghiệp vụ/KPI (K) | Bảo mật (P) |
|---|---|---|---|---|---|
| Chốt hợp đồng phát sinh và gửi dữ liệu của nguồn | **A** | R | C | C | I |
| Xây, chạy và giám sát ingestion/CDC | C | **A/R** | I | I | I |
| Chuẩn hóa khóa, grain và lịch sử warehouse | C | **A/R** | C | C | I |
| Xây certified mart và kiểm tra đối soát vật lý | C | **A/R** | C | C | I |
| Xác định ý nghĩa KPI và ngày hiệu lực | C | C | R | **A** | I |
| Triển khai quan hệ và measure của semantic model | I | C | **A/R** | C | C |
| Thiết kế dashboard, bộ lọc và trải nghiệm sử dụng | I | C | **A/R** | C | I |
| Phê duyệt chính sách truy cập dữ liệu/báo cáo | C | C | R | C | **A** |
| Kiểm tra kết quả refresh, KPI và quyền hiển thị ở BI | I | C | **A/R** | C | C |
| Nghiệm thu báo cáo đáp ứng câu hỏi kinh doanh | I | C | R | **A** | I |
| Khôi phục pipeline kho dữ liệu khi hỏng | C | **A/R** | I | I | I |
| Khôi phục refresh/semantic/dashboard khi hỏng | I | C | **A/R** | I | C |

**Lưu ý:** “Chốt ý nghĩa KPI” và “nghiệm thu sử dụng” là hai loại trách nhiệm khác nhau dù cùng có K là A. **Phê duyệt bảo mật** không thay thế kiểm thử phân quyền; BI vẫn phải hiện thực và kiểm tra hành vi người dùng theo chính sách đã phê duyệt.

Nếu có thêm một nhóm Data Platform, Analytics Engineering hoặc Data Governance riêng, cần sửa ma trận cho phù hợp. Điều quan trọng là **không để một hoạt động có hai A không thể phân xử**, cũng không để bước bắt buộc nào thiếu A.

## 5. Hợp đồng bàn giao: từ warehouse sang BI

### 5.1. Hợp đồng phải mô tả “có thể dùng” nghĩa là gì

Một data mart cần có *data contract* được cả bên cung cấp và tiêu thụ hiểu chung. Các trường tối thiểu:

| Nhóm | Nội dung bắt buộc |
|---|---|
| **Định danh** | Tên dataset/mart, môi trường, người chịu trách nhiệm, phiên bản schema |
| **Grain và khóa** | Một dòng đại diện cho gì, khóa duy nhất, khóa nối dimension |
| **Phạm vi** | Kênh, địa bàn, trạng thái nghiệp vụ, kỳ có dữ liệu và phần chưa bao phủ |
| **Định nghĩa tiền/chỉ số** | Đơn vị tiền, nghĩa của trường fact, Metric ID và phiên bản nếu đã tính KPI |
| **Thời gian** | Ngày nghiệp vụ, múi giờ, cutoff/as-of, dữ liệu đến trễ, thời gian khóa sổ |
| **Lịch và SLA/SLO** | Kỳ vọng cập nhật, độ trễ tối đa, hạn dùng của báo cáo, cách xử lý khi trễ |
| **Chất lượng** | Khóa không trùng, cột bắt buộc, đối soát, ngưỡng được duyệt và trạng thái đạt gate |
| **Lịch sử** | Snapshot, CDC, backfill, chính sách ghi đè và phiên bản đã công bố |
| **Truy cập** | Phân loại nhạy cảm, nhóm được phép xem, lớp chịu trách nhiệm thực thi quyền |
| **Thay đổi** | Quy trình đổi schema/logic, thông báo, deprecation, người chấp nhận |
| **Nghiệm thu** | Bộ mẫu đối soát, dashboard tiêu thụ, người ký chấp nhận và danh sách giới hạn |

**Grain là điều kiện không thể bỏ qua.** Nếu một bảng chứa **một dòng/đơn × snapshot**, việc SUM các dòng thuộc hai snapshot của cùng đơn sẽ **đếm đôi tiền**. Hợp đồng phải yêu cầu consumer chỉ chọn **một snapshot chính thức** cho kỳ đang đọc.

### 5.2. Bảng ví dụ bàn giao

Một bộ phận dữ liệu cung cấp dataset **mart_order_finance** cho dashboard điều hành. Hợp đồng minh họa:

| Trường | Giá trị đã thống nhất trong ví dụ |
|---|---|
| **Mục đích** | Báo cáo đơn thanh toán và tiền sau hoàn theo ngày thanh toán |
| **Grain** | Một dòng cho một **Order ID trong một Snapshot ID** |
| **Khóa** | Snapshot ID + Source System + Order ID |
| **Thuộc tính** | PaidDate, Channel, OrderStatus, PaidAmount, RefundAmountAsOf |
| **Đơn vị** | VND, các trường tiền không cộng chồng snapshot |
| **Kỳ báo cáo** | D = ngày thanh toán theo UTC+07 |
| **Cutoff** | T = 06:30 ngày D+1 theo UTC+07 |
| **Lịch công bố** | Được xác minh và sẵn sàng cho refresh BI trước thời hạn đã thỏa thuận |
| **Quy tắc hoàn** | Hoàn xác nhận đến T được gắn về **đơn gốc** có ngày thanh toán thuộc D |
| **Chất lượng** | Không trùng khóa; đối soát số đơn, tiền và hoàn; đủ các nguồn bắt buộc |
| **Người cung cấp** | Đội dữ liệu — sở hữu nội dung vật lý và trạng thái bản công bố |
| **Người tiêu thụ** | Đội BI — chọn snapshot chính thức, liên kết dimension và phát hành dashboard |
| **Người duyệt logic** | Metric Owner của nghiệp vụ tài chính/bán hàng, theo quyền nội bộ |

Hợp đồng không cần bắt buộc dataset phải tên như ví dụ, nhưng phải đủ thông tin để hai đội **tính cùng một KPI và phát hiện sai ở đúng nơi**.

### 5.3. Quy tắc chấp nhận khi bàn giao

Một bước bàn giao **PASS** khi ít nhất:

1. Đội dữ liệu cung cấp snapshot/partition **đúng kỳ và trạng thái đã kiểm tra**.
2. Grain và khóa được xác nhận; không có trùng ngoài quy tắc hoặc thiếu khóa bắt buộc.
3. Có bằng chứng đối soát với nguồn đã duyệt theo **cùng thời điểm chốt và bộ lọc**.
4. Version schema/metric và danh sách trường được công bố; tác động thay đổi được nêu rõ.
5. Đội BI chạy bài kiểm tra hợp đồng ở lớp tiêu thụ: truy vấn được, filter/join không nhân số, measure dùng đúng định nghĩa.
6. Nếu có ngoại lệ, phải ghi **phạm vi ảnh hưởng, người chấp nhận và cách thể hiện** trước khi sử dụng.

Việc “cấp quyền đọc bảng” không phải bằng chứng cho một cuộc bàn giao đã hoàn tất.

## 6. Tách kiểm thử dữ liệu khỏi kiểm thử BI

### 6.1. Bài kiểm tra của đội dữ liệu

Đội dữ liệu chịu trách nhiệm chứng minh **dataset được phát hành đúng hợp đồng**:

- **Uniqueness:** mỗi khóa ở grain đã chốt chỉ có một bản ghi.
- **Referential integrity:** đơn, dòng hàng, hoàn tiền và dimension có khóa nối hợp lệ theo phạm vi.
- **Coverage:** đủ ngày, kênh, nguồn và trạng thái dùng cho KPI.
- **Freshness:** snapshot và watermark đã phủ đúng cutoff; không thay dữ liệu chưa đủ bằng số 0.
- **Reconciliation:** số giao dịch, tổng tiền và số tiền hoàn khớp hệ nguồn cùng kỳ.
- **History:** dữ liệu đến muộn, backfill và chỉnh sửa lịch sử có version và dấu vết.
- **Data access:** quyền đọc kho, bảo vệ trường nhạy cảm theo chính sách.

Ví dụ SQL kiểm tra khóa ghép của **mart_order_finance**:

~~~sql
SELECT snapshot_id, source_system, order_id, COUNT(*) AS n
FROM mart_order_finance
GROUP BY snapshot_id, source_system, order_id
HAVING COUNT(*) > 1
    OR snapshot_id IS NULL
    OR source_system IS NULL
    OR order_id IS NULL;
~~~

Kết quả kỳ vọng **không có dòng**. Đây là một kiểm tra ở đúng grain một dòng/đơn/snapshot; nếu bảng lưu nhiều dòng thanh toán hay hoàn tiền riêng, cần kiểm khóa tương ứng trước khi gộp. SQL chỉ mang tính minh họa; cú pháp có thể điều chỉnh theo hệ quản trị.

### 6.2. Bài kiểm tra của đội BI

Đội BI chịu trách nhiệm chứng minh **số được diễn giải và thể hiện đúng**:

- Measure, tính tổng, tỷ lệ và filter context đúng theo Metric ID/version.
- Mỗi trang báo cáo sử dụng **đúng một snapshot chính thức** hoặc giải thích rõ phép so sánh giữa snapshot.
- Join tới dimension, bộ lọc thời gian, drill-down không làm nhân bản hay mất dòng.
- Người dùng theo vai trò chỉ xem được phạm vi được phép; chức năng xuất dữ liệu tuân thủ quyền tương ứng.
- Semantic model, extract, cache, file Excel và dashboard được làm mới thành công.
- Biểu đồ hiển thị đơn vị, mốc cập nhật, ngày nghiệp vụ và giới hạn số liệu rõ ràng.
- Dashboard có các trường hợp kiểm thử đại diện và được người nghiệp vụ nghiệm thu.

Ví dụ, nếu mart đã đưa mỗi Order ID về **một dòng ở snapshot chính thức** và có các cột PaidAmount, RefundAmountAsOf, nhóm BI có thể hiện thực một measure đơn giản như sau trong Power BI:

~~~dax
Paid Amount =
    SUM(FactOrderFinance[PaidAmount])

Refund Amount As Of =
    SUM(FactOrderFinance[RefundAmountAsOf])

Net After Refund =
    [Paid Amount] - [Refund Amount As Of]
~~~

**Điều kiện:** mô hình phải giới hạn chính xác **một Snapshot ID có hiệu lực** và chỉ chứa đơn thuộc phạm vi KPI đã duyệt, hoặc measure phải áp dụng các bộ lọc đó. Nếu bỏ qua điều kiện snapshot, measure DAX vẫn chạy nhưng có thể cộng lặp số tiền. Với Tableau/Looker hoặc bảng tính Excel, nguyên tắc lọc và đối soát tương tự.

### 6.3. Kiểm thử chung tại điểm giao

| Tình huống | Đội dữ liệu xác minh | Đội BI xác minh | Người duyệt nghĩa |
|---|---|---|---|
| Doanh số theo ngày | Snapshot và tổng tiền theo ngày đúng nguồn | Bộ lọc thời gian và kết quả báo cáo khớp mart | Metric Owner |
| Đơn có nhiều hoàn tiền | Hoàn được gộp đúng grain đơn | Measure không nhân doanh số khi join | Metric Owner |
| Sản phẩm đổi ngành hàng | Lịch sử dimension và phiên bản đúng | Lọc theo ngành hàng lịch sử/hiện tại đúng nhãn | Chủ nghiệp vụ sản phẩm |
| Chi nhánh chuyển vùng | Mapping tổ chức, thời điểm hiệu lực đúng | RLS và tổng theo vùng hiển thị đúng | Chủ tổ chức và bảo mật theo phạm vi |
| Báo cáo đến hạn nhưng nguồn trễ | Có cờ kỳ chưa hoàn tất và cảnh báo | Giữ bản công bố cũ hoặc nhãn tạm đúng chính sách | Người quyết định báo cáo |

Để tránh tranh luận, hãy lưu **bảng số đối soát nhỏ có thể tái hiện** từ mart và một phép tính tương ứng ở semantic/report, kèm snapshot và phiên bản.

## 7. Ví dụ xuyên suốt: sai số doanh thu do nguồn hoàn tiền đến muộn

### 7.1. Yêu cầu kinh doanh và dữ liệu mẫu

Một doanh nghiệp giả định cần báo cáo điều hành trước cuộc họp **08:00 UTC+07**. Định nghĩa do Metric Owner phê duyệt:

**Net After Refund = Tổng tiền thanh toán thành công cho đơn thuộc kỳ D − hoàn tiền đã xác nhận đến T, gắn với chính các đơn kỳ D.**

Ngày nghiệp vụ **D = 01/12/2026**, mốc chốt **T = 02/12/2026 06:30 UTC+07**. Số liệu được hệ nguồn xác nhận thuộc bộ dữ liệu minh họa:

| Nguồn và mức chi tiết | Số lượng | Giá trị |
|---|---:|---:|
| **Orders** — một dòng/đơn tạo trong D | **800 đơn**: 720 thanh toán trong D, 80 hủy trước thanh toán | Không tính tiền của đơn hủy |
| **Payments** — một dòng/sự kiện thanh toán trong mẫu | **720 thanh toán SUCCESS**, thuộc 720 Order ID duy nhất | **360.000.000 VND** |
| **Refunds** — một dòng/sự kiện hoàn, gắn đơn thuộc D | **18 hoàn CONFIRMED** đến T | **9.000.000 VND** |

Trong bộ mẫu này, mỗi đơn thanh toán có đúng một sự kiện SUCCESS, không có sự kiện trùng và toàn bộ tiền đều là VND. Một đơn có thể có nhiều hoàn tiền nên **Refunds cần được tổng hợp về Order ID** trước khi đưa vào mart một dòng/đơn.

KPI đã phê duyệt tại T là:

| Chỉ số | Kết quả |
|---|---:|
| **Paid Orders** | **720 đơn** |
| **Gross Paid Amount** | **360.000.000 VND** |
| **Refunds As-of T** | **9.000.000 VND** |
| **Net After Refund** | **351.000.000 VND** |

Không gọi con số này là “doanh thu thuần kế toán” nếu chưa có định nghĩa tương ứng; đây là chỉ số **giá trị thanh toán sau hoàn theo cohort đơn** của ví dụ.

### 7.2. Sự cố và đường truy vết

Giả sử lúc **06:50**, pipeline orders/payments hoàn thành nhưng snapshot refunds chưa được nguồn xác nhận. Một công việc tự động đã hiểu bảng refunds tạm trống là **không có hoàn** rồi phát hành mart với RefundAmountAsOf = 0. Lúc 07:20, dashboard lấy mart đã phát hành và hiển thị:

**360.000.000 − 0 = 360.000.000 VND**, cao hơn kết quả đúng theo T **9.000.000 VND**.

Những dữ kiện cần điều tra:

1. **Source Owner:** nguồn refunds đã gửi manifest xác nhận đủ đến cutoff T hay chưa? Snapshot nào là chính thức?
2. **Đội dữ liệu:** tại sao readiness gate cho phép phát hành khi thiếu refunds? Mart đang có Snapshot ID nào? Có cờ incomplete không?
3. **Đội BI:** dashboard đọc đúng mart/snapshot được công bố hay có thêm lỗi filter, cache hoặc measure? Có hiện cảnh báo dữ liệu thiếu không?
4. **Metric Owner:** quy định có cho phép **công bố số tạm khi thiếu hoàn** không, nếu có phải gắn nhãn nào? Số nào được dùng trong cuộc họp?
5. **Người vận hành:** ai điều phối việc chặn công bố, làm lại snapshot và thông báo người dùng?

Trong tình huống giả định, **nguyên nhân trực tiếp** nằm ở **điều kiện phát hành của đội dữ liệu**: mart được công bố khi nguồn bắt buộc chưa đạt readiness. Nếu BI đã nhận một bản được đánh dấu “chính thức” nhưng không có cờ chất lượng, không đủ bằng chứng để quy lỗi measure BI. Tuy nhiên, hai đội vẫn cần phối hợp để **gắn cảnh báo và thay bản chính thức** sau khi dữ liệu được xác minh.

### 7.3. Hành động và trách nhiệm đúng lúc

| Công đoạn | Người chịu trách nhiệm chính | Bằng chứng kết thúc |
|---|---|---|
| Xác minh nguồn hoàn tiền đã phủ tới T | Source Owner + đội dữ liệu | Manifest và tổng 18 hoàn, 9 triệu VND |
| Dừng dùng mart chưa đủ điều kiện | Đội dữ liệu, điều phối cùng BI | Revision bị rút/đánh dấu invalid theo cơ chế hệ thống |
| Thông báo KPI đang chưa đáng tin | BI/đầu mối dịch vụ báo cáo, phối hợp Metric Owner | Nhãn kỳ/chốt và thông báo tới người dùng |
| Chạy lại, đối soát, phát hành snapshot đạt gate | Đội dữ liệu | 720 đơn, 360 triệu paid, 9 triệu refund, 351 triệu net |
| Refresh và xác minh dashboard | Đội BI | Dashboard hiện 351 triệu ở đúng kỳ và snapshot |
| Ghi nguyên nhân, phòng ngừa tái diễn | Điều phối sự cố cùng hai đội | Gate hoàn tiền bắt buộc, kiểm thử và nhật ký quyết định |

Một vấn đề hiển thị khác, chẳng hạn Power BI **đã có mart 351 triệu nhưng measure thiếu điều kiện lọc snapshot**, sẽ có chủ xử lý chính ở **đội BI**. Nếu hai nhóm vẫn tranh cãi nên gắn hoàn theo **ngày đơn** hay **ngày hoàn**, quyết định thuộc **Metric Owner**, sau đó mới triển khai lại ở đúng lớp.

## 8. Quy trình phối hợp từ yêu cầu đến phát hành

### 8.1. Các cổng làm việc

~~~mermaid
flowchart TD
    A["Nhu cầu báo cáo và quyết định"] --> B["Metric Owner duyệt định nghĩa KPI"]
    B --> C["Data và BI chốt grain, contract, SLO"]
    C --> D["Data xây nguồn, warehouse và mart"]
    D --> E["Data chạy quality gate và đối soát"]
    E --> F["BI xây semantic, measure, dashboard"]
    F --> G["BI kiểm thử filter, quyền, refresh"]
    G --> H["Nghiệp vụ nghiệm thu quyết định"]
    H --> I["Phát hành và giám sát theo owner"]
    E -->|Lỗi| D
    G -->|Lỗi| F
~~~

Luồng này minh họa **cổng chấp nhận**. Trong thực tế, BI có thể dựng prototype bằng dữ liệu mẫu khi mart chưa xong và đội dữ liệu có thể xây staging song song. Tuy nhiên chỉ **phát hành chính thức** khi các điều kiện phụ thuộc, chất lượng, quyền và nghiệm thu đã hoàn tất.

### 8.2. Deliverable tối thiểu ở từng lần bàn giao

| Bàn giao | Người cung cấp | Người nhận | Tiêu chí chấp nhận |
|---|---|---|---|
| Yêu cầu KPI | Nghiệp vụ | Data + BI | Có câu hỏi quyết định, công thức, phạm vi, kỳ, owner |
| Hợp đồng nguồn | Source Owner | Data | Khóa, grain, schema, cutoff, lịch gửi và thay đổi |
| Certified mart | Data | BI | Cấu trúc/khóa, coverage, freshness, đối soát, version và quyền |
| Semantic/dashboard | BI | Nghiệp vụ | Measure đúng metric, filter, truy vết, quyền, thử tình huống |
| Bản phát hành | Data + BI theo từng lớp | Người vận hành/người dùng | Log, version, thời điểm mới nhất, người hỗ trợ và rollback |

Đối với dự án nhiều tháng, thiết lập **phiên bản hợp đồng** và ngày chốt từng đầu ra. Không để BI triển khai tới cuối rồi mới phát hiện nguồn thiếu thuộc tính cần lọc, hoặc Data làm bảng đã tối ưu chi tiết nhưng không hỗ trợ đúng KPI.

### 8.3. Quy trình thay đổi có tác động đến nhiều lớp

Ví dụ yêu cầu đổi **Net After Refund** để tính thêm một loại hoàn tiền:

1. **Metric Owner** ghi yêu cầu, thay đổi ý nghĩa, ngày hiệu lực và quy tắc sửa lịch sử.
2. **Đội dữ liệu** xác định nguồn có loại hoàn đó không, grain, phạm vi ngày và thay đổi mart/ETL.
3. **Đội BI** liệt kê measure, dashboard, file Excel và cảnh báo tiêu thụ KPI bị ảnh hưởng.
4. Hai đội thống nhất **phiên bản schema/metric**, hợp đồng mới và bộ số mẫu trước/sau.
5. Mỗi đội kiểm thử ở lớp của mình; **đối soát chung** qua cùng snapshot.
6. Phát hành có thứ tự, có thể chạy song song v1/v2, tránh báo cáo đổi công thức trước khi mart sẵn sàng.
7. Thông báo đến người dùng, hiển thị thay đổi định nghĩa và lưu bản có thể tái hiện.

**Thay đổi schema tương thích** cũng cần thông báo nếu có thể ảnh hưởng consumer. Xóa hoặc đổi nghĩa cột đang dùng phải có kế hoạch chuyển đổi; không coi sửa bảng kho là việc chỉ nội bộ đội dữ liệu.

## 9. Định nghĩa SLA, SLO và hỗ trợ vận hành cuối đến cuối

### 9.1. Không chỉ đo thời gian job ETL

Người dùng quan tâm **báo cáo đúng và sẵn sàng trước giờ ra quyết định**, trong khi đội dữ liệu thường đo thời gian ingestion/mart, đội BI đo refresh/hiển thị. Cần phân biệt:

| Chỉ số vận hành | Người theo dõi chính | Ý nghĩa |
|---|---|---|
| **Source availability / completeness** | Source Owner + Data | Nguồn đã gửi đủ phạm vi kỳ theo hợp đồng |
| **Warehouse freshness** | Data | Mart đạt gate và được công bố đến kỳ/cutoff nào |
| **Data quality success** | Data, Steward | Bao nhiêu partition đạt rule và đối soát |
| **Semantic/report refresh success** | BI | Báo cáo đã cập nhật từ revision đúng chưa |
| **Report readiness deadline** | Đầu mối dịch vụ BI phối hợp Data | Người dùng nhận báo cáo đúng giờ và đúng phiên bản |
| **Incident response / recovery** | Người vận hành từng lớp | Mốc phát hiện, phản hồi, khôi phục, thông báo |

**SLO** là mục tiêu đo được (ví dụ tỷ lệ báo cáo sẵn sàng trước 08:00 trong một khoảng theo dõi); **SLA** là cam kết dịch vụ được các bên thống nhất, có thể kèm quy tắc xử lý khi không đạt. Không gọi một chỉ số vận hành bất kỳ là SLA khi chưa có bên chấp nhận.

### 9.2. Thiết lập điều phối sự cố có chủ

Khi báo cáo sai, người dùng không cần tự biết nên liên hệ đội dữ liệu hay BI. Nên có **một đầu mối tiếp nhận của sản phẩm báo cáo**, có quyền điều phối:

1. Xác nhận **báo cáo, Metric ID/version, ngày nghiệp vụ, cutoff và revision đang thấy**.
2. So số trong dashboard với **certified mart cùng snapshot**.
3. Nếu mart lệch nguồn, chuyển chủ xử lý Data/Source Owner và chặn hoặc gắn nhãn dữ liệu theo mức độ.
4. Nếu mart đúng mà report lệch, chuyển BI xử lý measure, filter, relationship, cache hoặc quyền.
5. Nếu hai bên khớp nhưng người dùng tranh chấp định nghĩa, nhờ **Metric Owner** chốt ý nghĩa.
6. Sau khắc phục, đối soát lại hai lớp, ghi nguyên nhân và thông báo phiên bản đã sửa.

Đầu mối tiếp nhận chịu trách nhiệm **điều phối và truyền thông**, không nhất thiết trực tiếp sửa mọi thành phần kỹ thuật. Việc này ngăn tình trạng ticket bị chuyển qua lại mà không ai chịu trách nhiệm kết quả cuối cùng.

## 10. Các trường hợp ngoại lệ và cách xử lý

### 10.1. Khi đội BI tự xây data mart

Một nhóm BI có thể sở hữu các bảng tổng hợp riêng để tối ưu truy vấn và phục vụ một dashboard đặc thù. Điều đó hợp lý nếu được phê duyệt, nhưng cần làm rõ:

- Dataset nào là **certified/shared**, dataset nào chỉ dùng cho một báo cáo?
- BI có quyền xử lý và lưu dữ liệu nhạy cảm đến đâu?
- Ai giám sát lịch nạp, chất lượng, lịch sử, bản sửa và sự cố ở mart do BI xây?
- Logic nào được tái sử dụng, logic nào được coi là bản sao cần đối soát?
- Khi chuyển giao cho đội dữ liệu, ai nhận **trọn bộ tài liệu, kiểm thử và hỗ trợ vận hành**?

Quyền tạo bảng không tự đồng nghĩa quyền thay đổi KPI doanh nghiệp. Các thay đổi ở BI mart vẫn cần tuân thủ Metric Owner và hợp đồng nguồn.

### 10.2. Khi đội dữ liệu sở hữu semantic layer tập trung

Một tổ chức có thể đặt measure được chứng nhận trong mô hình dữ liệu/semantic dùng chung do Data/Analytics Engineering quản lý. Lúc đó đội BI có thể chỉ xây visual và trải nghiệm. Hợp đồng bàn giao phải chỉ rõ **ai sửa measure, ai kiểm thử, ai quản lý phiên bản và ai giải đáp khi KPI lệch**. Tránh để BI viết measure cùng tên trong từng báo cáo nếu đã có bản chuẩn.

### 10.3. Khi dùng self-service BI

Người dùng có thể tự tạo pivot trong Excel hoặc sửa báo cáo được cấp quyền. Cần phân biệt:

- **Báo cáo chính thức** dùng KPI/semantic đã được duyệt và có người vận hành.
- **Phân tích tự phục vụ** có thể linh hoạt nhưng phải biết nguồn, thời điểm và giới hạn.
- Khi một phân tích thử trở thành báo cáo dùng cho quyết định quan trọng, cần chuyển vào **quy trình kiểm thử, phê duyệt và quản trị thay đổi**.

Cấp quyền self-service phải đi cùng quản lý dữ liệu nhạy cảm và hướng dẫn dùng **measure dùng chung**. Không suy rằng file Excel được chia sẻ rộng rãi tự trở thành “nguồn chuẩn”.

## 11. Những sai lầm phân công phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| “Đội dữ liệu chỉ xuất bảng, BI tự chịu số liệu” | BI phải đoán grain, trạng thái và độ đủ | Bàn giao theo data contract có kiểm thử |
| “Warehouse có số đúng thì dashboard đương nhiên đúng” | Sai filter, snapshot, cache hoặc measure | BI kiểm thử semantic và lớp hiển thị |
| Không có Metric Owner | Mỗi nhóm tự định nghĩa doanh thu, đơn hợp lệ | Giao người chốt ý nghĩa và hiệu lực |
| Hai đội cùng sửa KPI không có version | Số không tái hiện và tranh chấp nguyên nhân | Certified metric và hồ sơ thay đổi |
| Chỉ đối soát tổng toàn hệ | Thiếu kênh hoặc lỗi phân khúc bị che | Đối soát theo kỳ, kênh, trạng thái, grain |
| Đội BI tự nối nhiều fact một-nhiều | SUM số tiền bị nhân | Gộp về grain phù hợp hoặc dùng mô hình quan hệ đã kiểm thử |
| Đổi schema kho không thông báo | Dashboard lỗi sau refresh | Hợp đồng version và lộ trình deprecation |
| Phân quyền bị coi là chuyện riêng BI | Nguồn/đích xuất dữ liệu trái chính sách | Phê duyệt quyền chung, kiểm thử tại cả kho và report |
| Không biết ai nhận lỗi lúc sáng sớm | Sự cố kéo dài, report trễ giờ họp | Đầu mối điều phối, on-call, SLA và runbook |
| Dùng bảng tạm làm nguồn chính thức | Phát hành dữ liệu chưa đối soát | Certified dataset, cờ chính thức và quality gate |
| Trộn hai snapshot hoặc metric version | So kỳ sai, cộng đôi tiền | Lưu version, as-of và quy tắc chọn một bản |

## 12. Bài tập ứng dụng

Dùng đúng bộ dữ liệu giả định ở **mục 7**: D = 01/12/2026; T = 02/12/2026 lúc 06:30 UTC+07; 800 đơn, trong đó 720 thanh toán và 80 hủy; 720 payments SUCCESS tổng 360 triệu VND; 18 refunds CONFIRMED tổng 9 triệu VND tính đến T.

**Câu 1.** Xác định đầu mối chịu trách nhiệm cuối cùng cho: (a) định nghĩa “Net After Refund”; (b) tính đầy đủ của dữ liệu hoàn tiền trong mart; (c) measure DAX và bộ lọc snapshot; (d) chính sách phân quyền xem doanh số theo vùng.

**Câu 2.** Tính Paid Orders, Gross Paid Amount, Refunds As-of T, Net After Refund. Nêu lý do không thể coi nguồn refunds **chưa gửi đủ** là 0.

**Câu 3.** Dashboard hiển thị 360 triệu VND sau hoàn, còn nguồn được xác nhận là 351 triệu VND. Hãy đề xuất **thứ tự kiểm tra** để phân biệt lỗi mart với lỗi measure BI.

**Câu 4.** Có hai snapshot của cùng đơn trong mart; một bảng tính cộng cả hai. Sai lệch thuộc loại gì và nhóm nào cần sửa phần nào?

**Câu 5.** Bộ phận Kinh doanh muốn đổi quy tắc hoàn tiền sang ngày xác nhận hoàn thay vì ngày thanh toán gốc. Ai cần phê duyệt và những đầu ra nào phải được kiểm tra trước phát hành?

**Câu 6.** Đội BI tự tạo bảng tổng hợp tạm để ra mẫu dashboard. Nêu các điều kiện để nâng bảng này thành **nguồn chính thức**, hoặc lý do nên chuyển logic vào certified mart.

### Gợi ý tự đối chiếu

1. **(a) Metric Owner/nghiệp vụ** chốt ý nghĩa; **(b) Data Lead** chịu trách nhiệm mart đạt hợp đồng và phối hợp Source Owner; **(c) BI Lead** chịu trách nhiệm triển khai, kiểm thử measure/filter; **(d) người có thẩm quyền quản trị truy cập/bảo mật** duyệt chính sách, BI và Data thực thi ở lớp tương ứng.
2. Paid Orders = **720**, Gross Paid Amount = **360.000.000 VND**, Refunds As-of T = **9.000.000 VND**, Net After Refund = **351.000.000 VND**. Chưa đủ nguồn là **chưa xác nhận**, không phải số 0 đã được kiểm chứng.
3. Kiểm **ngày/cutoff/Metric ID/revision** đang hiển thị → lấy số từ **certified mart cùng snapshot** → đối soát mart với nguồn/manifest → nếu mart đúng, xem measure BI, filter, join, cache và refresh. Mỗi bước chỉ ra lớp cần chủ xử lý, nhưng thông tin phản hồi cho người dùng do đầu mối báo cáo điều phối.
4. Đó là lỗi **cộng nhiều snapshot tại grain đơn × snapshot**. Data phải công bố khóa/grain và phiên bản chính thức; BI phải lọc đúng **một snapshot** hoặc điều chỉnh cách dùng file/tổng hợp, đồng thời đối soát sau sửa.
5. **Metric Owner** chốt thay đổi ngữ nghĩa, ngày hiệu lực và xử lý lịch sử; Data kiểm tra nguồn, mart, dữ liệu hoàn trễ; BI kiểm tra semantic, tất cả dashboard, bộ lọc kỳ và báo cáo lịch sử. Có thể cần thông báo số trước/sau và chạy song song phiên bản.
6. Bảng tạm cần **owner, contract, grain, kiểm thử, lịch sử, nguồn được duyệt, quyền, SLO, version và người hỗ trợ**. Nếu nhiều báo cáo dùng lại, hợp nhất vào certified mart thường giúp giảm công thức sao chép và tranh chấp định nghĩa.

### Checklist trước khi bàn giao giữa đội dữ liệu và BI

- [ ] Có **Metric Owner** quyết định ý nghĩa và tiêu chí nghiệp vụ.
- [ ] Mỗi lớp dữ liệu, semantic và báo cáo có **một đầu mối accountable**.
- [ ] Data contract ghi grain, khóa, phạm vi, đơn vị, cutoff, lịch sử và version.
- [ ] Có bằng chứng **coverage, uniqueness, freshness, đối soát** ở warehouse/mart.
- [ ] BI kiểm tra measure, filter context, mô hình quan hệ, snapshot, refresh và quyền.
- [ ] RACI phân biệt **chủ nguồn, Data, BI, nghiệp vụ và bảo mật**.
- [ ] Có quy trình duyệt thay đổi KPI/schema, kiểm thử trước/sau và thông báo người dùng.
- [ ] Khi trễ nguồn hoặc lỗi report, có người điều phối sự cố và đường escalation.
- [ ] Dashboard thể hiện **ngày nghiệp vụ, cutoff, thời gian refresh và trạng thái dữ liệu**.
- [ ] Bản đã công bố có thể truy vết bằng run ID, metric version và snapshot/revision.

**Ghi nhớ:** Đội dữ liệu chủ yếu đảm bảo **nguồn và dữ liệu được chuẩn hóa, đối soát, phát hành theo hợp đồng**; đội BI đảm bảo **lớp đo lường và báo cáo diễn giải, lọc, hiển thị đúng**; chủ nghiệp vụ chịu trách nhiệm **định nghĩa KPI và quyết định chấp nhận**. **Điểm bàn giao có hợp đồng, kiểm thử và đầu mối xử lý rõ ràng** là cách biến các trách nhiệm đó thành một hệ thống BI đáng tin cậy.
