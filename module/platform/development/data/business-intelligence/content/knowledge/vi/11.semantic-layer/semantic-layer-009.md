# Công bố giới hạn, độ mới và hướng dẫn sử dụng dữ liệu

Một bảng điều khiển có thể hiển thị số **430 triệu VND** mà vẫn khiến người dùng ra quyết định sai nếu họ không biết đó là **số cho ngày nào**, **đã bao gồm kênh nào**, **khoản hoàn tiền được tính đến mốc nào** và **được phép so sánh với chỉ số nào**. Công bố con số mà thiếu điều kiện sử dụng không tạo ra dữ liệu đáng tin cậy.

Trong module **BUSINESS_INTELLIGENCE**, việc xây dựng báo cáo phục vụ quyết định kinh doanh bao gồm chuẩn hóa KPI, mô hình dữ liệu, bảng tính và dashboard, đối soát số liệu và tổ chức cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**. **Lớp ngữ nghĩa (semantic layer)** là nơi mô tả nhất quán ý nghĩa của dữ liệu mà người dùng được phép khai thác: thực thể, quan hệ, chiều phân tích, thước đo, đơn vị, bộ lọc, quyền và các định nghĩa KPI. Bài này tập trung vào một trách nhiệm thường bị bỏ quên của lớp đó: **công bố rõ giới hạn, độ mới và hướng dẫn sử dụng dữ liệu**.

Ví dụ, ngày giờ, tên trường, số liệu và SLA dưới đây đều là **giả định phục vụ học tập**, không phải chính sách mặc định áp dụng cho mọi tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết một **hồ sơ công bố chỉ số/dataset** cho người dùng, nêu rõ định nghĩa, grain, phạm vi, ngoại lệ, lịch sử và đầu mối chịu trách nhiệm.
2. Phân biệt **ngày nghiệp vụ, cutoff/as-of, thời điểm nguồn hoàn tất, thời điểm kho dữ liệu phát hành, lần refresh semantic/extract và thời điểm báo cáo được xác minh**.
3. Đánh giá và truyền đạt **độ mới (freshness), độ bao phủ (coverage), độ tin cậy (quality)** theo từng trục, không gộp tất cả thành nhãn “đã cập nhật”.
4. Công bố **những phép lọc, cộng gộp, so sánh và diễn giải được phép hoặc không được phép** đối với chỉ số.
5. Hướng dẫn sử dụng lớp ngữ nghĩa trong Excel, Power BI, Tableau hoặc Looker mà không tạo phiên bản KPI trái quy ước.
6. Xử lý tình huống **thiếu dữ liệu nguồn, report cũ, thay đổi định nghĩa và sự cố phân quyền** trước khi cho người dùng xem số chính thức.

## 1. Vì sao lớp ngữ nghĩa cần công bố điều kiện sử dụng?

### 1.1. Định nghĩa đúng chưa đủ

Hãy xem hai câu thông báo:

> “Doanh thu hôm nay: 430 triệu VND. Đã cập nhật lúc 07:50.”

và:

> “Giá trị thanh toán sau hoàn cho **ngày thanh toán 10/12/2026**, kênh **WEB và APP**, hoàn tiền được xác nhận **trước 11/12/2026 06:30 (UTC+07)**. Dữ liệu nguồn đã đủ, đối soát đạt; mart phát hành lúc 07:35, mô hình BI refresh lúc 07:50. **Không dùng làm doanh thu kế toán** nếu chưa đối chiếu định nghĩa.”

Câu thứ hai giúp người đọc hiểu **ý nghĩa, phạm vi và tình trạng kiểm chứng**. Cùng một số có thể phù hợp cho họp vận hành bán hàng nhưng **không phù hợp** để đối chiếu với số hạch toán tài chính hoặc đánh giá doanh số cửa hàng ngoại tuyến.

Thông tin này phải đi theo KPI/dataset khi được chia sẻ hoặc đưa vào report, thay vì chỉ nằm trong một tài liệu kỹ thuật ít người truy cập.

### 1.2. Semantic layer là hợp đồng giữa kỹ thuật và người dùng

~~~mermaid
flowchart TD
    A["Nguồn: đơn hàng, thanh toán, hoàn tiền"] --> B["Kho dữ liệu và data mart đã kiểm thử"]
    B --> C["Semantic layer: KPI, chiều, quan hệ, quyền và metadata"]
    C --> D["Excel / Power Query"]
    C --> E["Power BI"]
    C --> F["Tableau / Looker"]
    D --> G["Người dùng và quyết định kinh doanh"]
    E --> G
    F --> G
    H["Chủ sở hữu KPI và quản trị dữ liệu"] -.-> C
    I["Giới hạn, độ mới, chất lượng, hướng dẫn"] -.-> C
~~~

Lớp ngữ nghĩa **không tự động** làm dữ liệu đủ, chính xác hoặc an toàn: nó cần nhận bằng chứng từ nguồn/kho, định nghĩa đã phê duyệt từ nghiệp vụ và kiểm thử ở lớp tiêu thụ. Nó cũng không thể thay chính sách bảo mật và kiểm soát truy cập của hệ thống lưu trữ.

Một semantic model có thể hiện thực phép đo trong DAX, phép tính Tableau, LookML hoặc các view SQL dùng chung; điều cần giữ nhất quán là **Metric ID, định nghĩa, giới hạn và phiên bản**.

## 2. Hồ sơ công bố (*consumer-facing data contract*)

### 2.1. Các trường tối thiểu cần hiển thị hoặc liên kết

Một bản mô tả dùng chung có thể gồm:

| Nhóm | Trường | Người dùng cần biết gì? |
|---|---|---|
| **Nhận diện** | Tên, Metric ID hoặc Dataset ID, version, trạng thái chứng nhận | Đang đọc đúng chỉ số chính thức hay bản thử? |
| **Ý nghĩa** | Mục đích quyết định, mô tả nghiệp vụ, công thức, đơn vị | Con số đo điều gì? |
| **Grain** | Một dòng hoặc một điểm dữ liệu đại diện cho gì | Có được SUM qua các chiều/kỳ không? |
| **Định nghĩa thời gian** | Ngày nghiệp vụ, múi giờ, lịch tài chính, cutoff | Một giao dịch được quy vào ngày nào? |
| **Phạm vi** | Hệ nguồn, kênh, tổ chức, địa lý, loại giao dịch, kỳ lịch sử | Những đối tượng nào được tính hoặc không được tính? |
| **Quy tắc lọc** | Trạng thái hợp lệ, hoàn/hủy, phân đoạn, điều kiện ngoại lệ | Vì sao một nhóm có số 0 hoặc không có số? |
| **Độ mới** | Kỳ hoàn chỉnh mới nhất, cutoff, published_at, semantic_refresh_at | Dữ liệu mới nhất thực chất là tới đâu? |
| **Chất lượng** | Coverage, quality gate, cảnh báo, mức tin cậy | Có được coi là chính thức không? |
| **Hạn chế** | Điều không được suy luận hoặc sử dụng, tính so sánh lịch sử | Có được dùng cho kế toán, dự báo hay so hai kỳ không? |
| **Quyền truy cập** | Đối tượng được xem, phạm vi RLS và quy tắc xuất | Người xem có đang thấy toàn bộ tổng thể không? |
| **Quản trị** | Metric Owner, Data Steward, người hỗ trợ, ngày hiệu lực | Ai xác nhận định nghĩa và giải quyết sai lệch? |
| **Truy vết** | Nguồn, mô hình, snapshot/revision, tài liệu kiểm thử | Có tái hiện được số đã công bố không? |

Các trường không nhất thiết phải hiển thị hết trên trang đầu dashboard. Phần đầu nên có **tên KPI, kỳ dữ liệu, trạng thái, cutoff và cảnh báo trọng yếu**; chi tiết có thể nằm ở phần “Thông tin dữ liệu”, tooltip, từ điển chỉ số hoặc tài liệu liên kết. Người dùng phải truy cập được hướng dẫn tại nơi ra quyết định.

### 2.2. Metric card ví dụ

| Trường | Nội dung minh họa |
|---|---|
| **Metric ID** | NET_AFTER_REFUND |
| **Tên hiển thị** | Giá trị thanh toán sau hoàn theo kỳ thanh toán |
| **Version định nghĩa** | 1.0.0 |
| **Mục đích** | Hỗ trợ theo dõi giá trị thanh toán của hoạt động bán trực tuyến |
| **Công thức** | Thanh toán thành công − hoàn xác nhận gắn với cùng tập đơn tính đến cutoff |
| **Đơn vị** | VND |
| **Thời gian kinh doanh** | Ngày thanh toán của đơn, Asia/Ho_Chi_Minh (UTC+07) |
| **Grain đầu ra** | Ngày thanh toán × kênh × phiên bản công bố đã chốt |
| **Phạm vi được chứng nhận** | WEB, APP; chỉ đơn thanh toán hợp lệ; không gồm cửa hàng ngoại tuyến |
| **Cutoff** | Theo mốc chốt được phê duyệt của mỗi lượt công bố |
| **Không dùng cho** | Doanh thu kế toán, lợi nhuận, so sánh với nguồn khác chưa đồng bộ định nghĩa |
| **Chủ sở hữu** | Vai trò phụ trách KPI kinh doanh được chỉ định |
| **Hỗ trợ** | Đội BI và chủ dữ liệu theo quy trình tổ chức |

Công thức ở trên **không mặc nhiên là khái niệm doanh thu thuần trong sổ sách**. Muốn dùng cho mục đích tài chính, phải có định nghĩa và phê duyệt thích hợp.

### 2.3. Phải phân biệt định nghĩa và phiên bản dữ liệu

Hai giá trị có thể khác nhau vì:

- **Metric version** khác: công thức hoặc quy tắc nghiệp vụ đổi.
- **Data revision/snapshot** khác: có bản ghi đến muộn, đối soát lại hoặc backfill.
- **Phạm vi quyền** khác: hai người dùng nhìn thấy tập tổ chức khác nhau.
- **Bộ lọc** khác: ngày thanh toán so với ngày tạo đơn; kênh WEB/APP so với toàn doanh nghiệp.

Vì vậy, chỉ hiển thị cùng tên KPI không đủ để khẳng định các kết quả **có thể so sánh trực tiếp**.

## 3. Công bố giới hạn dữ liệu theo bốn nhóm

### 3.1. Giới hạn về phạm vi và độ bao phủ

Ví dụ một báo cáo bao gồm **WEB và APP** nhưng chưa tích hợp cửa hàng trực tiếp. Cần công bố rõ:

- Bao gồm các kênh, đơn vị, quốc gia và trạng thái nào?
- Loại trừ những gì: đơn hủy chưa thanh toán, đơn thử, gian lận, khoản hoàn chưa xác nhận?
- Nguồn nào chưa kết nối, thời kỳ nào không có dữ liệu hoặc thiếu lịch sử?
- Một kỳ đang được xử lý hay đã chính thức hoàn tất?
- Quyền xem có giới hạn theo khu vực, chi nhánh hoặc nhóm người dùng không?

**Không có dòng** khác **có 0 giao dịch**. Một điểm dữ liệu trống do chưa nạp hoặc thiếu quyền không nên hiển thị như 0 hợp lệ khi người dùng đang theo dõi mục tiêu kinh doanh.

### 3.2. Giới hạn về grain và phép tổng hợp

| Chỉ số/dữ liệu | Có thể làm | Không được mặc định làm |
|---|---|---|
| **Số tiền ở grain giao dịch** | SUM nếu không trùng, cùng đơn vị và bộ lọc | SUM qua nhiều bản snapshot của cùng giao dịch |
| **Số đơn duy nhất** | Đếm theo khóa đơn đã chuẩn hóa | Cộng số đơn theo hai nhóm có thể giao nhau |
| **Tỷ lệ chuyển đổi** | Tổng đơn hợp lệ ÷ tổng phiên hợp lệ | AVG không trọng số của tỷ lệ từng kênh/ngày rồi gọi là tổng |
| **Số khách hoạt động** | COUNT DISTINCT theo kỳ và định nghĩa khách | SUM khách từng ngày thành khách tháng |
| **Tồn kho cuối ngày** | Lấy ảnh chụp tại mốc ngày; SUM theo SKU/kho khi hợp lệ | SUM số dư cuối ngày qua nhiều ngày |
| **Tiền nhiều loại ngoại tệ** | Quy đổi theo tỷ giá và chính sách được duyệt | Cộng trực tiếp các loại tiền khác đơn vị |

Một bảng tổng hợp **ngày × kênh** không nhất thiết đủ để trả lời “khách nào mua lại?” vì nó đã mất khóa khách. Phải chỉ ra **drill-down được đến đâu** và dữ liệu chi tiết nào cần quyền riêng.

### 3.3. Giới hạn về thời gian và lịch sử

Một metric card nên nói rõ:

- Dùng **ngày tạo đơn, ngày thanh toán hay ngày ghi sổ**?
- Từ ngày nào dữ liệu đủ và so sánh được?
- Có thay đổi định nghĩa KPI, mã kênh hoặc phân khúc ở giữa chuỗi thời gian không?
- Các kỳ đã công bố có thể được **tính lại** khi hoàn tiền đến muộn không?
- Đang xem **trạng thái tại thời điểm giao dịch** hay **phân loại hiện tại**?

Ví dụ, chi nhánh chuyển vùng hoặc khách hàng chuyển phân khúc có thể làm phân bổ theo vùng/nhóm khác nhau dù **tổng số tiền không đổi**. Không diễn giải biến động nhóm như thay đổi hoạt động bán hàng nếu khác cách gán nhóm.

### 3.4. Giới hạn suy luận và sử dụng

Báo cáo mô tả không tự chứng minh **quan hệ nhân quả**. Doanh số kênh APP tăng sau chiến dịch chưa đủ để kết luận chiến dịch tạo ra toàn bộ mức tăng. Tương tự, số liệu lấy mẫu, dữ liệu chỉ của khách có tài khoản hoặc theo cửa sổ ghi nhận ngắn có thể không đại diện toàn bộ khách hàng.

Đặc biệt cần ghi cảnh báo khi dữ liệu:

- Có **mẫu số nhỏ**, mẫu chọn lọc hoặc tỷ lệ thiếu cao.
- Là **ước tính/provisional**, chưa qua cổng đối soát.
- Được tổng hợp theo quy tắc phân bổ hoặc gán kênh có giới hạn.
- Bị ẩn hoặc lược bớt vì quyền riêng tư và bảo mật.
- Có thay đổi nguồn, taxonomy, phiên bản hoặc cách xử lý backfill.
- Chỉ phù hợp cho **quyết định vận hành**, chưa đạt yêu cầu của báo cáo tài chính/pháp lý.

Một nhãn “Certified” phải chỉ rõ **được chứng nhận về cái gì, trong phạm vi nào và vào phiên bản nào**; nó không có nghĩa chỉ số thích hợp cho mọi tình huống.

## 4. Công bố độ mới: phân biệt các đồng hồ của dữ liệu

### 4.1. Các mốc thời gian không đồng nhất

| Mốc | Định nghĩa | Câu hỏi hỗ trợ |
|---|---|---|
| **Business date** | Ngày nghiệp vụ dùng để ghi nhận KPI | Số này thuộc ngày/kỳ nào? |
| **Event/recognition time** | Thời điểm sự kiện xảy ra hoặc được tính vào kỳ | Giao dịch được ghi nhận ra sao? |
| **Source watermark / source complete at** | Nguồn xác nhận đã phủ dữ liệu đến mốc nào | Đã nhận đủ dữ liệu cần thiết chưa? |
| **Cutoff / as-of T** | Mốc phiên bản dữ liệu được xét để tính | Khoản hoàn sau T có được tính không? |
| **Ingested/loaded at** | Thời điểm pipeline nhận và lưu dữ liệu | Job nạp có chạy gần đây không? |
| **Published at** | Thời điểm mart/semantic source đạt gate và được công bố | Bản dữ liệu chính thức mới được phát hành lúc nào? |
| **Semantic/extract refreshed at** | Thời điểm mô hình/extract tiêu thụ làm mới thành công | BI đã đọc bản mart mới chưa? |
| **Verified at** | Thời điểm dashboard được kiểm tra đúng version và số liệu | Người dùng thực sự xem được bản nào? |

Một dashboard ghi “**Refresh 07:50**” **không có nghĩa** mọi giao dịch tới 07:50 đều đã được tính. Nếu cutoff là **06:30**, dữ liệu hoàn chỉ được xét đến **trước 06:30** theo chính sách, dù refresh diễn ra 80 phút sau mốc đó.

**Freshness không đồng nghĩa completeness hoặc correctness.** Nguồn vừa cập nhật nhưng còn thiếu một kênh vẫn là dữ liệu chưa đầy đủ. Nguồn đủ kênh nhưng sai công thức vẫn chưa đạt chất lượng. Nguồn được kiểm thử đúng nhưng dashboard chưa refresh vẫn có thể hiển thị bản cũ.

### 4.2. Các thước đo độ mới nên tách riêng

Có thể theo dõi:

1. **Data lag so với kỳ cần báo cáo:** kỳ hoàn chỉnh mới nhất chậm bao nhiêu ngày/giờ so với kỳ mà người dùng cần?
2. **Source-to-publication latency:** từ khi nguồn hoàn tất đến khi mart đạt gate và phát hành.
3. **Publication-to-consumption latency:** từ khi mart công bố đến khi semantic/extract báo cáo hiển thị bản đó.
4. **Age of the displayed revision:** bản báo cáo hiện đang hiển thị đã được xác minh bao lâu trước thời điểm truy cập?
5. **Historical adjustment status:** số liệu kỳ cũ đã bị restatement hay được giữ nguyên theo snapshot gốc?

Ví dụ: mart phát hành lúc **07:35**, semantic refresh lúc **07:50** thì độ trễ mart → semantic là **15 phút**. Nếu cutoff **06:30**, khoảng cách từ cutoff đến refresh là **80 phút**. Hai con số đo **hai việc khác nhau**, không thể lấy một con số để kết luận nguồn đã hoàn tất hay chưa.

### 4.3. Ngưỡng và SLO phải do nghiệp vụ xác nhận

| Loại cam kết | Ví dụ câu diễn đạt | Điều cần nêu |
|---|---|---|
| **Lịch cập nhật** | Mỗi ngày một bản cho ngày nghiệp vụ D trước cuộc họp | Timezone, ngày nghỉ và kỳ bất thường |
| **Readiness** | Nguồn bắt buộc đã chốt theo manifest và đối soát | Định nghĩa “đủ”, độ trễ cho phép |
| **SLO độ mới** | Báo cáo chính thức sẵn sàng trước 08:00 | Khoảng theo dõi, điều kiện tính đạt |
| **Quality SLO** | Các rule quan trọng phải đạt trước khi xuất bản | Rule, mức độ và ngoại lệ có thẩm quyền |
| **SLA nếu có** | Cam kết dịch vụ với bên sử dụng | Trách nhiệm, khung giờ, xử lý vi phạm |

Không tự quy định “dữ liệu trễ hơn 1 giờ là sai” cho mọi KPI. Một báo cáo tài chính có thể chỉ khóa sau đối soát cuối tháng; báo cáo vận hành có thể cập nhật nhiều lần mỗi giờ và chấp nhận giá trị tạm. Phải công bố đúng **nhịp nghiệp vụ đã phê duyệt**.

## 5. Trạng thái chứng nhận, chất lượng và độ mới phải minh bạch

### 5.1. Không ép nhiều trục vào một nhãn

Một bản dữ liệu có ít nhất ba trục độc lập:

| Trục | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| **Lifecycle/publication** | DRAFT, OFFICIAL, SUPERSEDED | Bản này có phải phiên bản được công bố hay không |
| **Quality** | PASSED, FAILED, UNKNOWN | Bộ kiểm thử bắt buộc có đạt không |
| **Completeness** | COMPLETE, PARTIAL, UNKNOWN | Phạm vi nguồn có đủ theo hợp đồng không |
| **Timeliness** | WITHIN_SLO, LATE, NOT_ASSESSED | Đúng hạn sử dụng hay không |

Ví dụ **Quality = PASSED** trên một bảng staging nhỏ không làm **Completeness = COMPLETE** nếu nguồn APP chưa gửi. Ngược lại, báo cáo thuộc kỳ cũ có thể **đúng số và đã được chứng nhận** nhưng **không còn đủ mới cho quyết định sáng nay**.

### 5.2. Điều kiện công bố chính thức

Một chính sách minh họa:

- Định nghĩa **Metric ID/version** đã được phê duyệt và còn hiệu lực.
- Tất cả **nguồn bắt buộc** đủ kỳ/kênh/trạng thái và đúng cutoff.
- Kiểm tra **schema, uniqueness, grain, quan hệ, giá trị, đối soát** đạt.
- Chính sách **truy cập** và những ngoại lệ bắt buộc đã được kiểm tra.
- Chỉ có **một revision chính thức được chọn cho mỗi tổ hợp kỳ/phạm vi/metric version** theo hợp đồng.
- Lớp semantic/extract làm mới đúng revision và kiểm thử hiển thị qua được.

Cần phân biệt **kho dữ liệu đã công bố** với **báo cáo đã sẵn sàng**: bước semantic refresh và xác minh còn có thể lỗi. Người dùng nên nhận thông báo “sẵn sàng” **sau khi đã kiểm tra ở lớp tiêu thụ**, không chỉ sau khi ETL báo xanh.

### 5.3. Những trạng thái hiển thị cho người sử dụng

| Tình huống | Trạng thái/nhãn gợi ý | Hành động |
|---|---|---|
| Đủ nguồn, kiểm thử và refresh đạt | **CHÍNH THỨC** cùng kỳ/cutoff | Cho phép ra quyết định trong phạm vi đã nêu |
| Mart chính thức nhưng dashboard refresh lỗi | **DỮ LIỆU HIỂN THỊ CŨ** | Hiện kỳ/revision đang thấy, cảnh báo và retry refresh |
| Thiếu nguồn bắt buộc | **CHƯA ĐẦY ĐỦ / CHƯA CÔNG BỐ** | Không suy ra 0, giữ bản chính thức trước |
| Bản thử được cho phép sử dụng hạn chế | **TẠM TÍNH** | Nêu nguồn thiếu, người dùng được phép và giới hạn diễn giải |
| Kiểm thử quan trọng thất bại | **KHÔNG ĐỦ TIN CẬY** | Chặn chỉ số chính thức, điều tra |
| Thay định nghĩa làm chuỗi không đồng nhất | **ĐỔI PHƯƠNG PHÁP TÍNH** | Gắn mốc hiệu lực, tránh so trực tiếp không điều chỉnh |

Màu sắc hoặc biểu tượng chỉ là trợ giúp nhìn nhanh; **nhãn chữ và giải thích phải đủ** để không phụ thuộc vào màu và không gây hiểu lầm.

## 6. Hướng dẫn sử dụng KPI và dữ liệu cho người dùng

Một chỉ số công bố tốt phải có phần **“cách dùng đúng”** đi cùng phần “giới hạn”. Có thể tổ chức theo luồng sau.

### 6.1. Câu hỏi nào có thể trả lời?

Ví dụ với **NET_AFTER_REFUND**:

- **Có thể:** so giá trị thanh toán sau hoàn theo ngày thanh toán, trong các kênh WEB/APP và snapshot đã chứng nhận.
- **Có thể:** lọc từng kênh, so các kỳ **cùng version công thức và cùng chính sách cutoff**.
- **Có điều kiện:** so với chỉ tiêu kế hoạch nếu kế hoạch đo cùng kỳ, phạm vi và đơn vị.
- **Không mặc định:** dùng để chốt doanh thu kế toán, đánh giá lợi nhuận hoặc suy toàn bộ doanh nghiệp khi chưa có dữ liệu cửa hàng trực tiếp.
- **Không mặc định:** cộng các revision của cùng một kỳ rồi coi đó là tổng.

Hướng dẫn không nên chỉ viết “dùng đúng định nghĩa KPI”. Phải kèm **ví dụ câu hỏi hợp lệ và không hợp lệ** để người dùng tự kiểm tra.

### 6.2. Bộ lọc và chiều phân tích được hỗ trợ

| Chiều | Cho phép | Giới hạn cần nêu |
|---|---|---|
| **Ngày thanh toán** | Lọc ngày/kỳ đã chốt | Không nhầm với ngày hoàn hay ngày tạo đơn |
| **Kênh WEB/APP** | So hai kênh trong phạm vi dataset | Không gọi tổng này là toàn bộ doanh nghiệp nếu thiếu offline |
| **Vùng/chi nhánh** | Nếu có mapping được chứng nhận và quyền phù hợp | Cần rõ phân cấp tổ chức hiện hành hay tại lúc bán |
| **Phân khúc khách hàng** | Nếu định nghĩa và lịch sử đã được quản lý | Phân khúc hiện tại có thể phân loại lại số quá khứ |
| **Mức chi tiết đơn** | Chỉ khi có đường drill-down và người dùng có quyền | Bảng tổng hợp ngày × kênh không tự chứa dữ liệu đơn |
| **Metric version** | So sánh khi có chủ đích và thông tin phiên bản | Không ghép v1/v2 thành xu hướng liên tục mà thiếu cảnh báo |

Để tránh người dùng tự tạo “KPI doanh thu” khác nhau trong Excel và các dashboard, cung cấp **tên measure chính thức, liên kết từ điển và ví dụ phép lọc**. Nếu người dùng cần định nghĩa khác, tạo đề xuất KPI mới hoặc phiên bản thay đổi theo quy trình.

### 6.3. Cộng gộp và tỷ lệ

Ví dụ hai kênh có đơn và số phiên:

| Kênh | Sessions hợp lệ | Orders hợp lệ | Conversion Rate |
|---|---:|---:|---:|
| WEB | 10.000 | 500 | 5,00% |
| APP | 30.000 | 600 | 2,00% |
| **Tổng** | **40.000** | **1.100** | **2,75%** |

Tỷ lệ tổng là **1.100 / 40.000 = 2,75%**, không phải trung bình số học của **5% và 2% = 3,5%**. Ví dụ này **độc lập** với bộ số liệu doanh thu ở phần sau, nhằm minh họa quy tắc tổng hợp tỷ lệ.

Trong metric card, nên công bố **cách tổng hợp numerator/denominator**, đặc biệt khi người dùng có quyền thay đổi chiều lọc hoặc dùng subtotal trong pivot. Đối với chỉ số bán hàng theo tiền, cần xác nhận đơn vị tiền, quy tắc làm tròn và snapshot hợp lệ.

### 6.4. Quyền truy cập và diễn giải tổng

Lớp ngữ nghĩa có thể áp dụng **row-level security (RLS)**: người quản lý vùng A thấy chỉ vùng A, người quản lý toàn quốc thấy nhiều vùng. Hai người cùng mở một báo cáo có tổng khác nhau **không nhất thiết là lỗi** nếu quyền lọc được thiết kế đúng.

Cần công bố **phạm vi người xem được phép thấy**, tối thiểu bằng mô tả rõ ràng như “Dữ liệu được lọc theo vùng phụ trách của tài khoản đang đăng nhập”. Không công bố chi tiết quy tắc nhạy cảm có thể làm lộ dữ liệu; mô tả đủ để người dùng không nhầm tổng cá nhân với tổng toàn doanh nghiệp.

Quyền **xuất file** cần được kiểm soát riêng theo cấu hình và chính sách. Việc có quyền xem biểu đồ tổng không tự động có nghĩa được xuất dữ liệu khách hàng chi tiết.

## 7. Triển khai thông tin công bố trên các công cụ BI

| Công cụ | Cách thể hiện và hướng dẫn | Kiểm tra thực tế cần có |
|---|---|---|
| **Excel / Power Query** | Sheet “Hướng dẫn dữ liệu”, header chỉ rõ kỳ, cutoff, version, nguồn và ngày trích; dùng bảng/measure đã kiểm thử | Khi copy workbook, metadata đi cùng số liệu; không cộng nhiều snapshot hoặc sửa công thức âm thầm |
| **Power BI** | Mô tả measure, trang “Thông tin dữ liệu”, hiển thị trạng thái và thời điểm refresh; bộ lọc đã kiểm soát trong semantic model | Đúng relationship/filter context, RLS, trạng thái refresh và version đang hiển thị |
| **Tableau** | Mô tả trường tính, chú thích nguồn, dashboard information và hiển thị mốc dữ liệu | Extract nếu dùng đã refresh; join/relationship không nhân số, quyền xem phù hợp |
| **Looker** | Mô tả measure/dimension trong mô hình và phần hướng dẫn Explore; liên kết từ điển/metadata | Người dùng thấy định nghĩa đúng, cache/query dùng snapshot và quyền thích hợp |

Các khả năng cụ thể phụ thuộc **phiên bản và cấu hình hệ thống**; không nên giả định mọi công cụ tự đồng bộ metadata từ một registry. Nếu cập nhật semantic model nhưng tài liệu trên workbook hoặc báo cáo khác chưa đổi, phải có **kiểm tra đồng bộ tài liệu** trước phát hành.

### 7.1. Ví dụ view công bố được chứng nhận

Giả sử kho dữ liệu đã có view **vw_certified_sales_daily_channel**, do đội dữ liệu kiểm soát để mỗi tổ hợp ngày/kênh chỉ hiển thị **một revision chính thức, còn hiệu lực**. Người sử dụng có thể truy vấn:

~~~sql
SELECT
    business_date,
    channel,
    paid_orders,
    gross_paid_vnd,
    refunds_as_of_vnd,
    net_after_refund_vnd,
    metric_version,
    data_cutoff
FROM vw_certified_sales_daily_channel
WHERE business_date = DATE '2026-12-10';
~~~

Điều kiện quan trọng nằm **trong hợp đồng của view**: chỉ cho phép dữ liệu đạt cổng chất lượng; lọc snapshot đúng trạng thái; không trộn các bản cùng kỳ. SQL trên là ví dụ đọc dữ liệu, không phải bằng chứng một view có tên đó tự bảo đảm các tính chất này.

Nếu công cụ BI hiển thị dữ liệu từ mart chưa được lọc revision, **đội BI phải áp dụng hoặc yêu cầu một lớp truy vấn chứng nhận** trước khi người dùng có thể SUM tiền.

### 7.2. Ví dụ khai báo metric metadata (minh họa)

~~~yaml
metric_id: NET_AFTER_REFUND
display_name: Gia tri thanh toan sau hoan
definition_version: 1.0.0
unit: VND
business_date_basis: paid_date
timezone: Asia/Ho_Chi_Minh
grain: business_date x channel
scope_included: [WEB, APP]
scope_excluded: [OFFLINE, unpaid_cancelled_orders]
refund_policy: confirmed refund before approved cutoff, attributed to paid order
source_contract: orders_payments_refunds_certified
quality_requirement: mandatory_gates_pass_and_sources_complete
aggregation: sum across disjoint dates and channels within one revision
limitations: not accounting revenue; no sum across snapshots
owner_role: Business Metric Owner
~~~

Đây là **ví dụ cấu trúc metadata để trao đổi**, không phải file cấu hình tự chạy trên mọi công cụ. Thông tin trạng thái từng lần phát hành như **data_cutoff, published_at, source manifests, latest completed business date, semantic_refresh_at, revision và kiểm tra đạt/trượt** nên được lưu ở **bản ghi công bố/run metadata** riêng, gắn với cùng Metric ID/version.

### 7.3. Hiển thị trạng thái động không thay bằng chữ cố định

Không nên viết thủ công “Dữ liệu đã cập nhật 07:50” trong tiêu đề rồi để nguyên sau khi refresh thất bại ngày hôm sau. Metadata cho banner phải đến từ **lượt phát hành và lượt kiểm thử gần nhất**, ví dụ:

~~~text
KPI: Giá trị thanh toán sau hoàn (NET_AFTER_REFUND v1.0.0)
Kỳ: 10/12/2026 | Phạm vi: WEB + APP
Cutoff hoàn tiền: trước 11/12/2026 06:30 UTC+07
Mart công bố: 11/12/2026 07:35 | BI refresh: 07:50
Đã xác minh báo cáo: 07:55 | Trạng thái: CHÍNH THỨC
Giới hạn: không bao gồm cửa hàng offline; không dùng như doanh thu kế toán
~~~

Nếu không thể xác nhận chính xác metadata, hãy thể hiện **chưa xác nhận** và chuyển sự cố; không hiển thị dấu thời gian giả để tạo cảm giác số mới.

## 8. Tình huống xuyên suốt: nguồn hoàn tiền APP đến muộn

### 8.1. Dữ kiện và chính sách giả định

Một nhóm BI vận hành dashboard trước cuộc họp **08:00 (UTC+07)**. Cần báo **NET_AFTER_REFUND** cho ngày thanh toán **D = 10/12/2026**. Các khoản hoàn được tính nếu đã **CONFIRMED trước cutoff T = 11/12/2026 06:30 UTC+07** và gắn với các đơn đã thanh toán trong D.

Bộ dữ liệu kỳ D đã đối soát cuối cùng:

| Kênh | Đơn tạo | Đơn đã thanh toán | Đơn hủy chưa thanh toán | Tổng thanh toán (VND) | Hoàn xác nhận trước T (VND) |
|---|---:|---:|---:|---:|---:|
| **WEB** | **600** | **540** | **60** | **270.000.000** | **12.000.000** |
| **APP** | **400** | **360** | **40** | **180.000.000** | **8.000.000** |
| **Tổng** | **1.000** | **900** | **100** | **450.000.000** | **20.000.000** |

Giả định các giao dịch/thanh toán đã được khử trùng, cùng đơn vị VND, mỗi đơn PAID được đếm đúng một lần. Hoàn tiền không vượt giá trị thanh toán liên quan, không có nguồn offline trong hợp đồng. **Chính sách phân kỳ** trong ví dụ quy khoản hoàn về ngày thanh toán của đơn gốc, không phải ngày hoàn. Đây là chỉ số vận hành, **không mặc nhiên là doanh thu kế toán**.

### 8.2. Kết quả chính thức khi các nguồn đã hoàn tất

| Kênh | Paid Orders | Gross Paid (VND) | Refunds As-of T (VND) | Net After Refund (VND) |
|---|---:|---:|---:|---:|
| **WEB** | **540** | **270.000.000** | **12.000.000** | **258.000.000** |
| **APP** | **360** | **180.000.000** | **8.000.000** | **172.000.000** |
| **Tổng** | **900** | **450.000.000** | **20.000.000** | **430.000.000** |

Công thức: **450.000.000 − 20.000.000 = 430.000.000 VND**.

Tổng theo hai kênh là hợp lệ trong ví dụ vì WEB và APP **không giao nhau**, cùng version và cutoff, mỗi thanh toán/hoàn được gán vào đúng một kênh. Không cộng hai snapshot của cùng ngày.

### 8.3. Timeline công bố

| Thời điểm 11/12/2026 (UTC+07) | Tình huống |
|---|---|
| **06:30** | Cutoff T để xét khoản hoàn đã được xác nhận |
| **06:45** | Nguồn thanh toán, đơn hàng và hoàn WEB đã có manifest đủ phạm vi; nguồn hoàn APP chưa hoàn tất chuyển giao |
| **07:10** | Một bảng thử chỉ thấy WEB refund = 12 triệu; APP refund chưa biết |
| **07:20** | Manifest APP tới, xác nhận đủ sự kiện được chốt **trước T**, tổng hoàn APP = 8 triệu |
| **07:35** | Đội dữ liệu đối soát và công bố mart chính thức cho D, revision giả định **r2** |
| **07:50** | Semantic model/extract làm mới thành công từ r2 |
| **07:55** | BI đối chiếu 900 đơn, 450 triệu paid, 20 triệu refund, 430 triệu net; xác minh quyền và trạng thái |
| **08:00** | Người dùng có dữ liệu chính thức cho cuộc họp |

**Ngày nguồn chuyển đến (07:20) khác ngày/giờ nghiệp vụ của khoản hoàn (trước 06:30).** Việc nhận dữ liệu sau cutoff không tự loại bỏ sự kiện: cần dùng chính sách mốc dữ liệu đã chốt và snapshot đầy đủ.

### 8.4. Nếu công bố quá sớm thì sai ở đâu?

Lúc 07:10, nếu hệ thống coi “chưa nhận hoàn APP” là **0 VND**, nó sẽ tính:

**450.000.000 − 12.000.000 − 0 = 438.000.000 VND**.

Con số này **cao hơn 8.000.000 VND** so với kết quả đã được đối soát sau khi nhận đầy đủ APP. Lỗi chính là **độ bao phủ không đủ**, không phải lỗi phép trừ.

Ở 07:10, ta có thể biết **1 trong 2 kênh** đã có manifest hoàn tiền hoàn tất. Nói “coverage kênh đã hoàn tất = 50%” chỉ đúng **theo số kênh**, **không phải** theo số khoản hoàn hay số tiền. Không thể suy từ đó rằng tỷ lệ hoàn còn thiếu là 50%.

**Quyết định công bố phù hợp ở 07:10:**

- **Không** ghi 438 triệu là NET_AFTER_REFUND **chính thức**.
- Giữ bản chính thức của kỳ đã công bố gần nhất, ghi rõ kỳ và cutoff của bản đó.
- Thể hiện kỳ D đang **CHỜ HOÀN THIỆN NGUỒN APP** và mốc chốt dự kiến.
- Nếu có cơ chế số tạm được chủ nghiệp vụ phê duyệt, có thể hiển thị **438 triệu TẠM TÍNH** cho người được phép, kèm cảnh báo số này có thể giảm khi hoàn APP về; không đưa vào báo cáo chính thức tự động.
- Sau 07:20, chạy kiểm tra và đối soát; không chỉ thay 0 thành 8 triệu mà bỏ qua kiểm thử.

### 8.5. Thông báo nào nên xuất hiện sau 07:55?

Một thông báo sử dụng được:

> **CHÍNH THỨC — ngày thanh toán 10/12/2026, WEB và APP:** 900 đơn đã thanh toán; tổng tiền 450 triệu VND, hoàn xác nhận trước 11/12 06:30 là 20 triệu, số tiền sau hoàn 430 triệu VND. Nguồn đủ và đối soát đạt; mart r2 phát hành 07:35, BI refresh 07:50, xác minh 07:55. Dữ liệu chưa bao gồm cửa hàng offline; không dùng trực tiếp làm doanh thu kế toán.

Từ ví dụ, thời gian từ cutoff **06:30 đến refresh 07:50 là 80 phút**, từ mart publish đến BI refresh **15 phút**. Nhưng chỉ số “đã đủ nguồn và đúng công thức” được quyết định bởi **manifest, đối soát và kiểm thử**, không phải hai khoảng thời gian này.

## 9. Vòng đời công bố, cập nhật và sửa giới hạn

### 9.1. Ai chịu trách nhiệm nội dung công bố?

| Vai trò | Trách nhiệm |
|---|---|
| **Business Metric Owner** | Phê duyệt định nghĩa, mục đích sử dụng, phạm vi nghiệp vụ, quy tắc thời gian, hạn chế diễn giải |
| **Data Owner / Data Steward** | Xác nhận nguồn, grain, coverage, chất lượng, lịch sử và metadata công bố |
| **Đội Data Engineering / Warehouse** | Ghi manifest, cutoff, revision, quality gate, thời gian mart phát hành và cảnh báo nguồn |
| **Đội BI / Semantic Owner** | Mô tả measure/chiều, kiểm filter/RLS, hiện trạng thái và thời điểm refresh, xác minh report |
| **Chủ bảo mật / Data Access Owner** | Phê duyệt phân quyền, đối tượng xem và xuất dữ liệu theo chính sách |
| **Người sử dụng báo cáo** | Xác minh hướng dẫn dễ hiểu, thử tình huống quyết định, phản hồi số sai hoặc cảnh báo khó hiểu |

Không nên để người viết visual tự sửa nghĩa KPI khi nhận thấy khác số của phòng ban khác. Nếu giới hạn hoặc công thức thay đổi, cần có **hồ sơ thay đổi và người phê duyệt**.

### 9.2. Các loại thay đổi phải truyền thông

- **Đổi định nghĩa KPI:** tử số, mẫu số, trạng thái, cách ghi nhận hoàn tiền hoặc phiên bản mới; có thể làm thay đổi khả năng so sánh lịch sử.
- **Đổi phạm vi:** thêm kênh offline, chi nhánh mới, địa lý, hệ nguồn hoặc thời điểm bắt đầu có dữ liệu.
- **Đổi mô hình chiều:** phân khúc khách, nhóm sản phẩm, tổ chức theo hiện tại/hồi tố.
- **Đổi thời gian:** cutoff, lịch chốt, múi giờ, ngày tài chính và quy tắc dữ liệu muộn.
- **Đổi vận hành:** SLA, thời điểm refresh, kỹ thuật cache/extract, cơ chế công bố snapshot.
- **Đổi quyền:** vai trò được xem hoặc xuất dữ liệu, cấp phân nhóm bị ẩn.

Thông báo nên nêu **trước/sau, ngày hiệu lực, kỳ bị ảnh hưởng, những báo cáo phụ thuộc, cách so sánh và người hỗ trợ**. Không xóa ghi chú cũ khi công thức hay nguồn thay đổi; cần có lịch sử phiên bản và thông báo đủ để người dùng tái hiện quyết định trước.

### 9.3. Khi xảy ra sự cố

~~~mermaid
flowchart TD
    A["Phát hiện số sai, nguồn trễ hoặc report cũ"] --> B["Xác định kỳ, Metric ID, revision và phạm vi"]
    B --> C{"Mart/nguồn đạt kiểm tra?"}
    C -->|Không| D["Data Owner xử lý nguồn, chặn hoặc sửa công bố"]
    C -->|Có| E["BI kiểm tra measure, quyền, bộ lọc, refresh/cache"]
    D --> F["Đối soát, phê duyệt điều chỉnh nếu cần"]
    E --> F
    F --> G["Refresh và xác minh báo cáo"]
    G --> H["Cập nhật trạng thái, thông báo, lưu nhật ký"]
~~~

Một thông báo sự cố cần rõ: **“NET_AFTER_REFUND ngày 10/12 chưa chính thức vì nguồn APP refund chưa xác nhận đủ cutoff 06:30”**, thay vì chung chung “hệ thống đang lỗi”.

Nếu chất lượng hoặc quyền bị ảnh hưởng nghiêm trọng, có thể phải **tạm ngừng công bố** hoặc hạn chế truy cập theo chính sách, không chỉ thêm chú thích nhỏ.

## 10. Thiết kế hướng dẫn ngắn dễ tìm và dễ hành động

### 10.1. Mẫu nội dung trên dashboard

Phần tóm tắt ở đầu hoặc gần số liệu chính nên trả lời:

1. **Số này là gì?** Tên và định nghĩa ngắn gắn Metric ID.
2. **Thuộc kỳ nào?** Ngày/tháng, timezone và ngày nghiệp vụ.
3. **Mới tới đâu?** Cutoff, kỳ hoàn chỉnh gần nhất, lần refresh báo cáo.
4. **Tin cậy tới mức nào?** Chính thức/tạm/thiếu nguồn/cũ; trạng thái kiểm thử.
5. **Giới hạn ra sao?** Những kênh và đối tượng chưa bao gồm, trường hợp không được dùng.
6. **Cần làm gì khi bất thường?** Link tới hướng dẫn và đầu mối hỗ trợ.

Không cần đặt toàn bộ data dictionary lên một màn hình. Tối ưu cho **đọc nhanh trước khi quyết định**, đồng thời cho phép mở chi tiết dễ dàng.

### 10.2. Mẫu hướng dẫn một trang

| Câu hỏi của người sử dụng | Nội dung trả lời cần công bố |
|---|---|
| Tôi có thể dùng con số này để quyết định gì? | Mục đích, người dùng, ngưỡng/câu hỏi nghiệp vụ |
| Tôi đang thấy toàn bộ dữ liệu hay theo quyền? | Kênh, vùng, vai trò và bộ lọc đang có hiệu lực |
| Bao nhiêu dữ liệu đã hoàn tất? | Kỳ hoàn chỉnh gần nhất và trạng thái nguồn bắt buộc |
| Số có thể đổi sau này không? | Quy tắc hoàn đến muộn, backfill, snapshot và version |
| Tôi được SUM, AVG hay COUNT DISTINCT? | Quy tắc tổng hợp của KPI và grain |
| Có thể so kỳ này với kỳ trước không? | Cùng phạm vi, mốc cutoff, lịch và metric version hay chưa |
| Số 0 có nghĩa không có giao dịch không? | Chỉ khi nguồn hoàn chỉnh và đã kiểm tra |
| Ai giải đáp khi khác số ở báo cáo khác? | Metric Owner, BI support, Data Steward và quy trình báo lỗi |

Với người dùng tự phục vụ, bổ sung **ví dụ sai/đúng theo chính các bộ lọc phổ biến**. Đây thường là phần thực tế hơn một danh sách dài thuật ngữ SQL.

## 11. Những lỗi công bố thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi “Updated 07:50” | Người dùng tưởng dữ liệu gồm mọi sự kiện đến 07:50 | Hiện cả cutoff, kỳ và mốc refresh |
| Chứng nhận một dataset mà không nêu phạm vi | Người dùng suy ra dữ liệu đại diện toàn công ty | Gắn chứng nhận với nguồn, kênh, kỳ và version |
| Đưa nguồn thiếu thành 0 | Tạo chênh lệch giả và quyết định sai | Trạng thái PARTIAL/UNKNOWN, kiểm manifest |
| Chỉ nêu freshness mà không nêu quality | Dữ liệu mới nhưng sai vẫn được dùng | Công bố các trục độc lập |
| Không nêu grain | Cộng nhiều snapshot hoặc tỷ lệ sai | Metric card có grain và aggregation rule |
| Gọi giá trị sau hoàn là doanh thu kế toán | Đưa sai chỉ số vào mục đích hạch toán | Định nghĩa mục đích và giới hạn rõ ràng |
| Thay công thức mà không gắn version | Chuỗi thời gian mất tính so sánh | Change log, effective date, xử lý lịch sử |
| Không nêu phạm vi RLS | Người dùng nhầm tổng theo quyền là tổng toàn bộ | Mô tả phạm vi hiển thị theo vai trò |
| Tài liệu nằm ngoài dashboard và thất lạc | Người dùng không biết quy tắc | Link từ báo cáo và metadata đi cùng export |
| Thông báo dữ liệu cũ không chỉ rõ kỳ | Cuộc họp dùng nhầm ngày | Nêu ngày nghiệp vụ, cutoff và thời điểm xác minh |
| Dữ liệu đã publish nhưng extract chưa refresh | Người dùng vẫn xem bản trước | Kiểm lớp tiêu thụ, không chỉ job ETL |
| Viết nhãn trạng thái cố định không tự cập nhật | Hôm sau nhãn sai thực tế | Tạo nhãn từ publication/refresh metadata |

## 12. Bài tập áp dụng

Dùng **duy nhất tình huống kỳ D = 10/12/2026 ở mục 8**, các nguồn WEB và APP, cutoff trước 11/12/2026 06:30 UTC+07, cùng timeline đã cho.

**Câu 1.** Tính Paid Orders, Gross Paid, Refunds As-of T và Net After Refund cho từng kênh và toàn bộ tập hợp. Kiểm tra tính nhất quán của tổng.

**Câu 2.** Lúc **07:10**, chỉ nguồn hoàn WEB có manifest hoàn tất. Nếu một dashboard công bố net bằng **438 triệu VND**, điều gì sai? Nêu trạng thái và cách hiển thị phù hợp.

**Câu 3.** Khi có **1/2 kênh** hoàn tất nguồn hoàn tiền, có thể khẳng định “đã nhận 50% khoản hoàn” không? Tại sao?

**Câu 4.** Sau 07:55, dashboard có thể công bố **những mốc thời gian nào**? Phân biệt cutoff, publish, refresh và verify.

**Câu 5.** Một người tải dữ liệu về Excel, cộng số tiền ngày D của **revision r1 và r2**. Vấn đề là gì? Hồ sơ hướng dẫn cần nói gì?

**Câu 6.** Một quản lý hỏi dùng 430 triệu VND để chốt **doanh thu kế toán toàn doanh nghiệp**. Hãy trả lời dựa trên phạm vi và giới hạn chỉ số.

**Câu 7.** Với Conversion Rate = Orders / Sessions, kênh WEB có 500/10.000, APP có 600/30.000. Tỷ lệ tổng là bao nhiêu? Vì sao không lấy trung bình 5% và 2%?

**Câu 8.** Dashboard đã dùng mart revision r2 nhưng extract vẫn từ r1. Trục trạng thái nào cần cảnh báo và đội nào tiếp nhận việc kiểm tra đầu tiên?

### Gợi ý tự đối chiếu

1. **WEB:** 540 đơn, 270 triệu paid, 12 triệu refund, **258 triệu net**. **APP:** 360 đơn, 180 triệu paid, 8 triệu refund, **172 triệu net**. **Tổng:** 900 đơn, 450 triệu paid, 20 triệu refund, **430 triệu VND net**. Hai kênh không giao nhau theo giả định.
2. **438 triệu** là lấy APP refund chưa biết thành 0, cao sai **8 triệu**. Cần **CHƯA ĐẦY ĐỦ/CHƯA CÔNG BỐ** cho kỳ D, giữ bản kỳ cũ có nhãn; chỉ cho xem số tạm nếu chính sách đã duyệt và nêu nguồn thiếu.
3. **Không.** 1/2 = 50% chỉ theo **số kênh có manifest**, không suy ra số giao dịch hoặc số tiền. Tại thời điểm 07:10, mẫu số khoản hoàn thực tế của APP chưa được xác nhận.
4. Cutoff **06:30**, mart publish **07:35**, semantic refresh **07:50**, báo cáo verify **07:55** (11/12/2026 UTC+07). Kỳ nghiệp vụ là **10/12**, không phải ngày refresh.
5. Hai revision có thể chứa **cùng giao dịch của cùng kỳ**, cộng lại sẽ **đếm đôi**. Chỉ dùng một revision chính thức theo hợp đồng; ghi rõ version và snapshot.
6. **Không tự dùng trực tiếp.** Chỉ số bao gồm WEB/APP và theo chính sách hoàn tiền của ví dụ; không bao gồm offline và chưa được định nghĩa/duyệt như doanh thu kế toán.
7. **1.100 / 40.000 = 2,75%**. AVG không trọng số của 5% và 2% = **3,5%**, sai vì mẫu số hai kênh khác nhau.
8. Cảnh báo **lớp tiêu thụ chưa đủ mới so với bản công bố**, dù mart có thể đạt chất lượng. Đội BI kiểm refresh/extract/cache và xác minh revision, phối hợp Data nếu cần; không tự suy nguyên nhân do công thức.

### Checklist công bố trước khi mở báo cáo cho người dùng

- [ ] Metric/Dataset có **ID, phiên bản, chủ sở hữu và mục đích ra quyết định**.
- [ ] Công bố **công thức, đơn vị, grain và quy tắc cộng gộp**.
- [ ] Nêu rõ **bao gồm/loại trừ kênh, vùng, trạng thái, kỳ lịch sử và phạm vi quyền**.
- [ ] Phân biệt **business date, cutoff, published at, semantic refresh at và verified at**.
- [ ] Kiểm tra source completeness, quality, freshness **theo các trục riêng**.
- [ ] Không thay NULL/thiếu nguồn bằng 0 nếu nguồn chưa được xác minh.
- [ ] Chỉ chọn **một revision chính thức** cho cùng kỳ/phạm vi/metric version theo hợp đồng.
- [ ] Giới hạn sử dụng và khả năng so sánh lịch sử được nêu rõ ở nơi người dùng ra quyết định.
- [ ] Tài liệu/tooltip đi cùng dashboard, workbook, extract hoặc đường dẫn công bố.
- [ ] Đã thử **bộ lọc, RLS, export, phép tổng hợp, trường hợp biên và refresh**.
- [ ] Có trạng thái rõ khi trễ nguồn, chất lượng thất bại hoặc báo cáo hiển thị bản cũ.
- [ ] Có đầu mối tiếp nhận sự cố, nhật ký thay đổi và cơ chế đính chính khi số đã công bố đổi.

**Ghi nhớ:** Công bố dữ liệu đáng tin cậy là công bố cả **con số, điều kiện tính, phạm vi, giới hạn diễn giải, độ mới và trạng thái kiểm chứng**. Lớp ngữ nghĩa giúp các công cụ BI dùng chung cách hiểu; hướng dẫn sử dụng rõ ràng mới giúp người ra quyết định biết **khi nào nên tin, khi nào cần kiểm tra và khi nào không được dùng một chỉ số cho mục đích khác**.
