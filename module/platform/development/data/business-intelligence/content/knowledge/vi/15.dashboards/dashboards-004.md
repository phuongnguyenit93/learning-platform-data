# Xây dựng bộ lọc, tham số và phạm vi tương tác giữa biểu đồ

## Mục tiêu bài học

Một dashboard **Business Intelligence (BI)** hữu ích không chỉ hiển thị chỉ số đúng ở trạng thái ban đầu. Người quản lý còn muốn chọn một khoảng thời gian, chỉ xem một cửa hàng, thay đổi ngưỡng phân tích, bấm vào một cột để các biểu đồ liên quan cùng cập nhật, rồi quay về bức tranh tổng thể mà không mất ngữ cảnh.

Nếu những tương tác đó được thiết kế thiếu kiểm soát, hai biểu đồ có thể hiển thị những con số khác nhau dù mang cùng tên KPI. Một lựa chọn bị lưu từ phiên làm việc trước có thể khiến dashboard âm thầm chỉ còn một chi nhánh. Một tham số tưởng như chỉ đổi cách trình bày có thể thực sự đổi mẫu số của tỷ lệ.

Bài học thuộc chương **Bảng điều khiển** của module **BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số, mô hình dữ liệu và xây báo cáo hỗ trợ quyết định kinh doanh với Excel, Power BI, Tableau hoặc Looker.

Sau bài này, bạn có thể:

- Phân biệt **bộ lọc (filter)**, **tham số (parameter)** và **lựa chọn tương tác (interaction selection)**.
- Thiết kế phạm vi tác động ở mức **biểu đồ, trang, toàn báo cáo** và xác định rõ bộ lọc nào phải được đồng bộ.
- Dùng **cross-filter**, **cross-highlight**, **drill-down**, **drill-through**, tooltip và thao tác đặt lại có chủ đích.
- Tạo tham số để thay KPI, chọn ngưỡng hoặc top N mà vẫn quản lý đúng **đơn vị, kiểu dữ liệu và ngữ nghĩa**.
- Bảo vệ mẫu số tỷ lệ, xử lý lựa chọn trống, đa lựa chọn và quan hệ giữa các dimension.
- Đối soát thay đổi chỉ số sau mỗi thao tác bằng một bộ dữ liệu minh họa nhất quán.
- Thiết lập kiểm thử chức năng, hiệu năng, phân quyền và khả năng sử dụng trước khi phát hành dashboard.

> **Phạm vi:** Toàn bộ cửa hàng, dữ liệu số, ngày và quy tắc KPI dưới đây là **giả định để học**. “Giá trị đơn đủ điều kiện” là thước đo quản trị của ví dụ, không mặc định là doanh thu ghi nhận theo kế toán. Không dùng các ngưỡng hoặc quy tắc minh họa như một chính sách thật.

## 1. Ba khái niệm thường bị nhầm với nhau

### 1.1. Bộ lọc: quyết định dữ liệu nào được xét

**Filter** hạn chế tập bản ghi hoặc nhóm đóng góp vào kết quả.

Ví dụ người dùng chọn:

- Tháng 03/2026.
- Cửa hàng SG01.
- Kênh WEB.

Thước đo **Giá trị đơn đủ điều kiện** sẽ được tính trong **giao của ba điều kiện**, không phải lấy tổng của ba nhóm độc lập.

Bộ lọc có thể được đặt trực tiếp trong SQL, mô hình dữ liệu, ngữ cảnh của một measure, bảng điều khiển hoặc từ thao tác nhấp vào biểu đồ. Trong thiết kế dashboard, cần nêu rõ **bộ lọc tác động tới những đối tượng nào**.

### 1.2. Tham số: giá trị đầu vào điều khiển cách tính hoặc cách hiển thị

**Parameter** là một giá trị có kiểu và miền lựa chọn được cung cấp cho một phép tính, truy vấn hoặc hành vi.

Ví dụ:

- Chọn thước đo hiển thị: **Giá trị đơn**, **Số đơn** hay **Giá trị đơn bình quân**.
- Chọn **ngưỡng tối thiểu 80 triệu VND** cho một cửa hàng–tháng–kênh.
- Chọn **top 3 hoặc top 5 cửa hàng**.
- Chọn khoảng so sánh hoặc mức giả định cho một phép tính kịch bản.

Parameter **không nhất thiết lọc dòng**. Chọn KPI hiển thị có thể chỉ đổi công thức và định dạng của một biểu đồ. Ngược lại, tham số ngưỡng có thể được **đưa vào điều kiện lọc** thông qua measure hoặc truy vấn.

**Lưu ý thuật ngữ:** Trong SQL, một giá trị do người dùng truyền vào câu truy vấn cũng có thể được gọi là *query parameter* và được dùng để lọc. Vì vậy, phân biệt quan trọng ở đây là **mục đích giao diện và hành vi** chứ không phải mọi nền tảng đều dùng tên gọi giống nhau.

### 1.3. Tương tác: sự kiện người dùng làm thay đổi ngữ cảnh xem

**Interaction** là hành động và phản ứng của dashboard:

- Bấm một thanh “SG01” để các visual khác lọc theo SG01.
- Chọn một phần của stacked bar để làm nổi bật dữ liệu phù hợp.
- Bấm tháng 03 rồi chuyển sang trang chi tiết, giữ tháng đang chọn.
- Di chuột để xem tooltip, **không** thay đổi dữ liệu.
- Xóa lựa chọn để quay lại trạng thái mặc định.

Một lựa chọn trên biểu đồ có thể tạo **bộ lọc tạm thời** nhưng cũng có thể chỉ là **highlight**; hai hành vi không giống nhau.

### 1.4. Bảng phân biệt nhanh

| Thành phần | Đầu vào | Tác động thường gặp | Câu hỏi thiết kế |
|---|---|---|---|
| Filter thời gian | Từ ngày, đến ngày | Hạn chế phạm vi giao dịch | Đang dùng vai trò ngày nào? |
| Slicer cửa hàng | Một/nhiều mã cửa hàng | Lọc các visual được liên kết | Có ảnh hưởng mọi trang không? |
| Parameter KPI | VALUE / ORDERS / AOV | Chuyển measure và định dạng | Đơn vị trên trục có đổi theo không? |
| Parameter ngưỡng | 80 triệu VND | Dùng trong điều kiện được thiết kế | Ngưỡng áp ở grain nào? |
| Chọn thanh trong biểu đồ | SG01 | Cross-filter hoặc cross-highlight | Visual nhận lựa chọn phản ứng ra sao? |
| Tooltip | Rê chuột lên điểm | Hiện thông tin bổ trợ | Có dữ liệu nhạy cảm không? |
| Drill-through | Mã cửa hàng, kỳ | Mở trang chi tiết có ngữ cảnh | Có đường quay lại và nút đặt lại không? |

## 2. Mô hình tư duy: trạng thái, ngữ cảnh lọc và kết quả

Dashboard tương tác có thể xem như một chuỗi:

~~~mermaid
flowchart LR
    A["Lựa chọn người dùng: tháng, cửa hàng, kênh"] --> B["Trạng thái filter"]
    P["Parameter: metric, ngưỡng, top N"] --> C["Logic tính và lựa chọn hiển thị"]
    B --> D["Ngữ cảnh truy vấn / measure"]
    C --> D
    M["Mô hình dữ liệu và quan hệ"] --> D
    D --> E["KPI, xu hướng, xếp hạng, chi tiết"]
    E --> I["Nhấp chọn, drill, tooltip"]
    I --> B
    Q["Kiểm thử tổng, mẫu số, phân quyền"] --> D
~~~

Để một tương tác đáng tin, cần trả lời bốn câu hỏi:

1. **Trạng thái đang chọn là gì?** Tháng nào, cửa hàng nào, channel nào, metric nào, ngưỡng nào?
2. **Phạm vi là gì?** Chỉ một visual, cả trang hay nhiều trang?
3. **Công thức tính gì trong trạng thái đó?** Mẫu số có thay đổi theo mong muốn không?
4. **Người xem có nhận ra trạng thái đang áp dụng không?** Bộ lọc hiển thị rõ, tiêu đề động và nút đặt lại có sẵn không?

**Filter context** là tập điều kiện đang ảnh hưởng tới phép tính. Hai visual dùng cùng một measure vẫn có thể khác kết quả khi **filter context khác nhau**. Khác biệt đó có thể hợp lệ, nhưng phải **giải thích được**.

## 3. Bộ dữ liệu xuyên suốt: 12 cửa hàng–tháng–kênh

Bộ dữ liệu sau dùng để kiểm tra mọi ví dụ.

**Giả định cố định:**

- Bảng **fact_store_month_channel** có đúng **một dòng cho một tổ hợp (month_start, store_id, channel_code)**.
- Ba tháng **01–03/2026** đã kết thúc và dữ liệu được xác minh đầy đủ theo giờ Việt Nam.
- Cửa hàng **HN01** thuộc miền Bắc, **SG01** thuộc miền Nam.
- Kênh **WEB** và **STORE** là hai mã hợp lệ; trong ví dụ không có giá trị NULL.
- **order_count** là số đơn đủ điều kiện đã đếm duy nhất ở bước trước; **order_value_million_vnd** là tổng giá trị đơn đủ điều kiện, đơn vị **triệu VND**.
- Dữ liệu được tổng hợp sẵn, **không được coi mỗi dòng là một đơn**. Không dùng COUNT(*) để suy số đơn.
- Không có ngoại tệ, trả hàng hoặc đơn bị loại trong bộ 12 dòng này; các quy tắc nguồn cần xử lý những trường hợp đó trước bước tổng hợp.

### 3.1. Bảng dữ liệu

| Tháng 2026 | Cửa hàng | Miền | Kênh | Số đơn đủ điều kiện | Giá trị đơn (triệu VND) |
|---|---|---|---|---:|---:|
| 01 | HN01 | Bắc | WEB | 20 | 40 |
| 01 | HN01 | Bắc | STORE | 30 | 75 |
| 01 | SG01 | Nam | WEB | 25 | 75 |
| 01 | SG01 | Nam | STORE | 35 | 105 |
| 02 | HN01 | Bắc | WEB | 25 | 55 |
| 02 | HN01 | Bắc | STORE | 30 | 78 |
| 02 | SG01 | Nam | WEB | 30 | 96 |
| 02 | SG01 | Nam | STORE | 40 | 128 |
| 03 | HN01 | Bắc | WEB | 30 | 66 |
| 03 | HN01 | Bắc | STORE | 35 | 98 |
| 03 | SG01 | Nam | WEB | 35 | 119 |
| 03 | SG01 | Nam | STORE | 45 | 144 |
| **Tổng** | | | | **380** | **1.079** |

### 3.2. Đối soát theo tháng

| Tháng | Số đơn | Giá trị đơn (triệu VND) |
|---|---:|---:|
| 01/2026 | 110 | 295 |
| 02/2026 | 125 | 357 |
| 03/2026 | 145 | 427 |
| **Tổng** | **380** | **1.079** |

~~~text
Giá trị tháng 01 = 40 + 75 + 75 + 105 = 295
Giá trị tháng 02 = 55 + 78 + 96 + 128 = 357
Giá trị tháng 03 = 66 + 98 + 119 + 144 = 427

295 + 357 + 427 = 1.079 triệu VND
110 + 125 + 145 = 380 đơn
~~~

### 3.3. Đối soát theo cửa hàng và kênh

| Phân nhóm | Nhóm | Số đơn | Giá trị đơn (triệu VND) |
|---|---|---:|---:|
| Cửa hàng | HN01 | 170 | 412 |
| Cửa hàng | SG01 | 210 | 667 |
| **Tổng cửa hàng** | | **380** | **1.079** |
| Kênh | WEB | 165 | 451 |
| Kênh | STORE | 215 | 628 |
| **Tổng kênh** | | **380** | **1.079** |

Tổng theo **tháng, cửa hàng và kênh** phải bằng nhau trong trạng thái không lọc. Không được **cộng tổng của ba bảng** vì chúng chỉ là ba cách nhóm **cùng 12 dòng**.

### 3.4. Các measure chuẩn

Đặt tên:

- **Giá trị đơn đủ điều kiện (triệu VND)** = SUM(order_value_million_vnd).
- **Số đơn đủ điều kiện (đơn)** = SUM(order_count) ở grain đã công bố.
- **Giá trị đơn bình quân (triệu VND/đơn)** = Tổng giá trị / Tổng số đơn, khi mẫu số khác 0.

Trạng thái mặc định:

~~~text
Giá trị đơn       = 1.079 triệu VND
Số đơn            = 380
Giá trị đơn bình quân = 1.079 / 380
                    ≈ 2,8395 triệu VND/đơn
~~~

**Không lấy AVG của 12 giá trị “giá trị/số đơn”** để suy AOV toàn kỳ: các tổ hợp có số đơn khác nhau, nên phải dùng **tổng tử số / tổng mẫu số**.

## 4. Thiết kế bộ lọc theo mục đích sử dụng

### 4.1. Bộ lọc thời gian

Nếu người dùng chủ yếu xem báo cáo theo tháng, cung cấp bộ lọc **Từ tháng – Đến tháng** hoặc một lựa chọn tháng rõ ràng.

Với dữ liệu ví dụ:

- **01–03/2026**: Toàn bộ, 1.079 triệu VND.
- **03/2026**: 427 triệu VND, 145 đơn.
- **01–02/2026**: 652 triệu VND, 235 đơn.

Định nghĩa cần nêu: lọc theo **tháng của ngày nghiệp vụ đã chuẩn hóa**, không phải ngày nạp dữ liệu. Trong dự án thật, có thể có nhiều vai trò ngày như ngày đặt, ngày xác nhận và ngày giao; bộ lọc phải nói rõ đang dùng vai trò nào.

Không tự động đổi **“Tháng gần nhất”** thành **tháng đang chạy** nếu báo cáo quản trị yêu cầu dữ liệu tháng đã chốt. Với dashboard có kỳ chưa hoàn tất, nên đánh dấu **tạm tính**, thời điểm dữ liệu và mẫu số phù hợp.

### 4.2. Bộ lọc danh mục

Ví dụ:

- **Cửa hàng**: HN01 hoặc SG01.
- **Miền**: Bắc hoặc Nam.
- **Kênh**: WEB hoặc STORE.

Nên chọn giao diện theo số lượng và tác vụ:

| Tình huống | Gợi ý điều khiển |
|---|---|
| Hai hoặc ba trạng thái rời rạc | Nút chọn hoặc danh sách nhỏ |
| Hàng trăm cửa hàng | Dropdown có tìm kiếm, hỗ trợ chọn nhiều |
| Miền → Thành phố → Cửa hàng | Slicer phân cấp, bộ lọc phụ thuộc |
| Kỳ có thứ tự | Range date hoặc lựa chọn năm–tháng |
| Giá trị số liên tục | Khoảng số, nhưng kiểm tra kiểu và đơn vị |
| Chọn riêng khách hàng | Tìm kiếm theo khóa được phép, không lộ thông tin nhạy cảm |

**Không hiển thị hàng trăm checkbox** nếu người dùng chủ yếu tìm một cửa hàng theo mã. Bộ lọc phải giúp chọn đúng, không tạo thêm thao tác không cần thiết.

### 4.3. Single-select và multi-select

**Single-select** phù hợp khi câu hỏi yêu cầu đúng một giá trị, ví dụ một kịch bản tham số.

**Multi-select** phù hợp khi người quản lý cần so nhóm cửa hàng hoặc kênh. Nhưng cần xác định:

- Chọn **HN01 + SG01** là **cộng cả hai cửa hàng**, không phải tính trung bình hai tỷ lệ cửa hàng.
- Chọn **WEB + STORE** là toàn bộ kênh trong ví dụ.
- Chọn một miền và một cửa hàng không thuộc miền đó có thể tạo **giao rỗng**.
- Nếu có nút **Select All**, phải giải thích nó bao gồm các mục hiện có hay tất cả mã nguồn theo phạm vi dữ liệu.

Khi có nhiều lựa chọn, tiêu đề có thể hiện **“2 cửa hàng được chọn”** thay vì kéo dài danh sách tên trong mọi visual; vẫn cần chỗ xem đầy đủ lựa chọn.

### 4.4. All, None, Blank, Unknown khác nhau

- **All:** Không hạn chế theo chiều đang xét (hoặc toàn bộ giá trị trong phạm vi cho phép).
- **None / không mục nào:** Có thể dẫn tới không kết quả, tùy giao diện.
- **Blank:** Giá trị trường thiếu, không phải “không chọn bộ lọc”.
- **UNKNOWN:** Nhãn quy ước cho mã chưa biết hoặc chưa ánh xạ, nếu nguồn có trường hợp đó.
- **No data:** Có thể là tổ hợp bộ lọc không có giao dịch, lỗi nguồn hoặc không có quyền; cần phân biệt.

Không mặc định xóa nhóm Blank/Unknown để dashboard trông gọn; điều này có thể làm **tổng các nhóm thấp hơn KPI toàn bộ**.

## 5. Các phạm vi bộ lọc: visual, trang, báo cáo và người dùng

### 5.1. Bộ lọc ở cấp biểu đồ (visual-level)

Chỉ một visual áp điều kiện riêng.

Ví dụ trên cùng dashboard có:

- Biểu đồ **Giá trị đơn theo kênh** chỉ hiển thị hai kênh có trong bảng mẫu.
- Một biểu đồ kiểm tra ngoại lệ có thể chỉ hiển thị nhóm dữ liệu đang cần rà soát.

Người dùng cần nhận ra visual có thêm điều kiện. Nếu KPI tổng là **1.079** nhưng một biểu đồ chỉ cho thấy **451** vì được lọc WEB riêng, tiêu đề của biểu đồ nên nói **“Giá trị đơn kênh WEB”**, không ghi đơn giản “Giá trị đơn”.

### 5.2. Bộ lọc ở cấp trang (page-level)

Áp cho các visual trên trang tương ứng. Phù hợp khi một trang chuyên về **bán hàng trong kỳ** và mọi visual trên trang phải dùng cùng phạm vi dữ liệu.

**Rủi ro:** Một visual dùng measure **cố ý bỏ qua** một số filter trong công thức, hoặc một visual có bộ lọc riêng. Cùng cấp trang không bảo đảm mọi con số đều phản ánh chính xác cùng filter context.

### 5.3. Bộ lọc ở cấp báo cáo (report-level)

Áp trên toàn bộ các trang thuộc phạm vi được cấu hình. Dùng khi một điều kiện thực sự là bối cảnh chung, ví dụ **loại dữ liệu giả lập** hoặc **thị trường được phép phân tích**.

Không áp một bộ lọc nghiệp vụ trên tất cả trang chỉ vì tiện: trang **khách hàng mới** và trang **hoàn trả** có thể cần trạng thái giao dịch khác nhau, nhưng vẫn chia sẻ bộ lọc thời gian hoặc khu vực.

### 5.4. Bộ lọc đồng bộ giữa trang (synced slicer)

Một bộ chọn **Kỳ báo cáo** có thể được đồng bộ giữa các trang để người dùng chuyển từ **Tổng quan → Cửa hàng → Kênh** mà vẫn dùng cùng tháng đã chọn.

Cần quyết định:

- Bộ lọc có xuất hiện ở tất cả các trang hay chỉ đồng bộ ngầm?
- Có trang nào **cố ý không đồng bộ** vì dùng một loại ngày khác?
- Khi bấm **Đặt lại**, trạng thái được khôi phục riêng từng trang hay toàn bộ báo cáo?
- Trạng thái được lưu khi mở lại hoặc qua liên kết được chia sẻ hay không?

**Đồng bộ không nên làm bí mật.** Nếu một trang chịu ảnh hưởng bởi bộ lọc đặt ở trang khác, hãy hiển thị **chip/nhãn trạng thái đang chọn** hoặc vùng filter summary.

### 5.5. Phân biệt filter nghiệp vụ với kiểm soát quyền

**Row-level security (RLS)** hoặc quyền dữ liệu là ràng buộc truy cập, **không phải** slicer tùy chọn.

- Người quản lý khu vực chỉ được phép xem một số cửa hàng theo quyền dữ liệu đã cấu hình.
- Slicer **All stores** của họ chỉ có thể có nghĩa là **tất cả cửa hàng họ được phép xem**.
- Không được xem việc ẩn nút lựa chọn hoặc ẩn một trang là biện pháp bảo mật.
- Tham số hoặc URL có thể bị sửa bởi người dùng, nên **không dùng tham số tự khai** để thực thi phân quyền.

Bộ lọc giao diện giải quyết trải nghiệm phân tích; quyền dữ liệu phải được thực thi ở nguồn hoặc mô hình/nền tảng hỗ trợ.

## 6. Ma trận tương tác giữa các visual

Trước khi tạo dashboard, cần quyết định **visual nào điều khiển visual nào** thay vì để mọi biểu đồ lọc tất cả các biểu đồ khác.

Giả sử trang **Tổng quan kinh doanh** có:

- **KPI:** Giá trị đơn, Số đơn, AOV.
- **T:** Đường xu hướng theo tháng.
- **S:** Thanh xếp hạng cửa hàng.
- **C:** Cột theo kênh.
- **D:** Bảng chi tiết cửa hàng–tháng–kênh.

Một thiết kế minh họa:

| Nguồn thao tác | KPI | T | S | C | D |
|---|---|---|---|---|---|
| Slicer thời gian | Lọc | Lọc | Lọc | Lọc | Lọc |
| Slicer kênh | Lọc | Lọc | Lọc | Lọc | Lọc |
| Chọn cửa hàng trên S | Lọc | Lọc | Chỉ hiển thị lựa chọn | Lọc | Lọc |
| Chọn tháng trên T | Lọc | Chỉ hiển thị lựa chọn | Lọc | Lọc | Lọc |
| Chọn kênh trên C | Lọc | Lọc | Lọc | Chỉ hiển thị lựa chọn | Lọc |
| Rê chuột vào T | Không đổi | Tooltip | Không đổi | Không đổi | Không đổi |
| Drill-through từ D | Mở trang chi tiết với ngữ cảnh; không tự thay phép tính ở trang gốc | | | | |

Đây là **một cấu hình được chọn trước**, không phải hành vi mặc định của mọi công cụ. Một nền tảng có thể cho cross-filter, cross-highlight hoặc tắt interaction giữa visual; phải cấu hình và kiểm thử.

### 6.1. Vì sao cần ma trận?

Nếu bấm thanh SG01 mà **đường xu hướng vẫn là toàn công ty**, người dùng có thể hiểu nhầm đường đó là của SG01. Ngược lại, đôi khi người dùng cần một đường **toàn công ty làm chuẩn so sánh** không bị lọc; trường hợp đó phải ghi rõ trong tên/tooltip.

**Nguyên tắc:** Phạm vi tương tác là một phần của **đặc tả báo cáo**, không phải chi tiết trang trí.

## 7. Cross-filter và cross-highlight không tương đương

### 7.1. Cross-filter

Khi người dùng bấm SG01 trên biểu đồ cửa hàng, các visual nhận tương tác **chỉ tính theo SG01**.

Trong ví dụ:

~~~text
Trạng thái mặc định: mọi cửa hàng, mọi kênh, 01–03/2026
Giá trị = 1.079 triệu VND; Số đơn = 380

Bấm SG01:
Giá trị = 667 triệu VND; Số đơn = 210

Đường xu hướng SG01:
Tháng 01: 180
Tháng 02: 224
Tháng 03: 263
Tổng: 667 triệu VND
~~~

Đây là một **tập con của dữ liệu**, không phải một KPI được tính bằng cách trừ nhãn cửa hàng khác ra khỏi biểu đồ một cách thủ công.

### 7.2. Cross-highlight

Một số công cụ hỗ trợ **làm nổi bật phần dữ liệu liên quan** trong khi vẫn giữ phần tổng làm nền.

Ví dụ người dùng chọn SG01:

- Biểu đồ theo tháng có thể hiển thị **tổng công ty 295/357/427** dưới nền.
- Phần được highlight theo SG01 là **180/224/263**.

Lúc này **chiều cao đầy đủ** và **phần highlight** mang hai ngữ cảnh khác nhau. Người dùng cần chú giải để biết đâu là **tổng**, đâu là **phần được chọn**. Hành vi của KPI cards hoặc biểu đồ khác có thể khác nhau theo nền tảng.

**Không khẳng định bấm một điểm luôn lọc tuyệt đối.** Phải kiểm tra đối tượng đích có đang **Filter**, **Highlight** hay **None**.

### 7.3. Bỏ lựa chọn / multi-select

Người dùng cần có cách:

- Bấm lại hoặc xóa điểm chọn.
- Dùng chức năng **Clear selections**.
- Quay về trạng thái mặc định của dashboard.
- Chọn nhiều điểm nếu nghiệp vụ cần so nhóm.

Với nhiều lựa chọn cửa hàng, có thể là **hợp của các cửa hàng được chọn trong cùng chiều**, còn kết hợp với bộ lọc tháng và kênh là **giao giữa các chiều**. Quy tắc tương tác cụ thể và trạng thái của các visual vẫn cần được xác nhận theo công cụ.

## 8. Ví dụ tương tác nhiều bước có đối soát

Dùng dữ liệu 12 dòng ở mục 3, không áp tham số ngưỡng trong các bước dưới.

### Bước A — Mở dashboard

Bộ lọc:

~~~text
Thời gian: 01–03/2026
Cửa hàng: All
Kênh: All
Metric: Giá trị đơn
~~~

KPI:

- Giá trị đơn **1.079 triệu VND**.
- Số đơn **380**.
- AOV **1.079/380 ≈ 2,8395 triệu VND/đơn**.

### Bước B — Bấm SG01 ở biểu đồ cửa hàng

Nếu tương tác tới KPI và đường là **cross-filter**:

- Giá trị đơn **667 triệu VND**.
- Số đơn **210**.
- AOV **667/210 ≈ 3,1762 triệu VND/đơn**.
- Đường xu hướng: **180 → 224 → 263** triệu VND.

### Bước C — Chọn thêm WEB ở slicer kênh

Kết quả là **SG01 ∩ WEB ∩ 01–03/2026**:

| Tháng | Số đơn SG01–WEB | Giá trị SG01–WEB (triệu VND) |
|---|---:|---:|
| 01 | 25 | 75 |
| 02 | 30 | 96 |
| 03 | 35 | 119 |
| **Tổng** | **90** | **290** |

KPI đúng:

~~~text
Giá trị đơn = 75 + 96 + 119 = 290 triệu VND
Số đơn = 25 + 30 + 35 = 90
AOV = 290 / 90 ≈ 3,2222 triệu VND/đơn
~~~

**Không cộng 667 và 451** để tìm giao SG01–WEB. Hai tổng đó là các tập có chồng lấn; cần **lọc cùng lúc** trên dữ liệu nền.

### Bước D — Giới hạn thời gian ở 03/2026

Giữ SG01 và WEB, lọc chỉ tháng 03:

- Giá trị đơn: **119 triệu VND**.
- Số đơn: **35**.
- AOV: **119/35 = 3,4 triệu VND/đơn**.

Đường xu hướng có thể chỉ còn **một điểm tháng 03**, điều này hợp lệ nếu thiết kế theo đúng phạm vi thời gian được chọn.

### Bước E — Đặt lại tất cả các lựa chọn phân tích

Khi reset đúng theo thiết kế:

~~~text
Tháng: 01–03/2026
Cửa hàng: All
Kênh: All
Metric: Giá trị đơn
Parameter ngưỡng: Mặc định/không kích hoạt
Tất cả lựa chọn trên biểu đồ: Đã xóa
~~~

KPI trở về **1.079 triệu VND / 380 đơn**. Nếu không trở về như vậy, cần kiểm tra bộ lọc ẩn, trạng thái bookmark, synced slicer hoặc quan hệ trong mô hình.

## 9. Tham số chuyển metric: một vị trí, nhiều góc nhìn

Một use case phổ biến là cho người dùng chọn cách đọc số:

- **Giá trị đơn (triệu VND)**.
- **Số đơn (đơn)**.
- **AOV (triệu VND/đơn)**.

### 9.1. Định nghĩa tham số được phép

| Giá trị parameter | Measure trả về | Đơn vị | Định dạng gợi ý |
|---|---|---|---|
| VALUE | SUM(order_value_million_vnd) | Triệu VND | 0–1 chữ số lẻ |
| ORDERS | SUM(order_count) | Đơn | Số nguyên |
| AOV | SUM(value)/SUM(orders) | Triệu VND/đơn | 2–3 chữ số lẻ |

Một bộ chuyển metric tốt cần đổi cả **giá trị, tiêu đề, trục và tooltip**. Không chuyển từ VALUE sang ORDERS mà vẫn giữ tên trục **“Triệu VND”**.

### 9.2. Quy tắc tổng hợp phải bám measure

Trong trạng thái SG01–WEB:

- VALUE = **290 triệu VND**.
- ORDERS = **90 đơn**.
- AOV ≈ **3,2222 triệu VND/đơn**.

Nếu người dùng chọn AOV, biểu đồ theo tháng phải tính:

~~~text
Tháng 01: 75 / 25 = 3,00 triệu VND/đơn
Tháng 02: 96 / 30 = 3,20 triệu VND/đơn
Tháng 03: 119 / 35 = 3,40 triệu VND/đơn

AOV toàn kỳ SG01–WEB = 290 / 90 ≈ 3,2222
~~~

Trung bình ba AOV tháng = **(3,0 + 3,2 + 3,4)/3 = 3,2**, **không bằng** AOV cả kỳ. Phải tính từ tổng tử và mẫu, không lấy AVG các tỷ lệ/giá trị trung bình đã tổng hợp.

### 9.3. Khi nào không nên cho chuyển metric tùy ý?

Không phải mọi measure đều phù hợp cùng biểu đồ hoặc cùng thang trục.

Ví dụ cho phép đổi giữa **số đơn** và **biên lợi nhuận (%)** mà vẫn giữ cùng biểu đồ có thể gây khó hiểu. Có thể chia parameter thành **nhóm metric tương thích**, hoặc đổi luôn kiểu biểu đồ và phần giải thích.

Parameter nên có **giá trị mặc định**, **danh sách giá trị hợp lệ**, nhãn tự giải thích và chính sách khi người dùng chọn không có/multiple.

## 10. Tham số ngưỡng: điều kiện trên grain nào?

Giả sử người quản lý muốn xem các tổ hợp **cửa hàng–tháng–kênh có giá trị đơn đạt tối thiểu 80 triệu VND**.

Đây là một bài toán **lọc trên 12 dòng đã tổng hợp**, **không phải** lọc từng đơn hàng có giá trị ít nhất 80 triệu.

### 10.1. Ngưỡng 80 triệu VND áp vào bảng mẫu

Các dòng đạt **>= 80 triệu VND**:

| Tổ hợp | Giá trị (triệu VND) | Số đơn |
|---|---:|---:|
| SG01–01–STORE | 105 | 35 |
| SG01–02–WEB | 96 | 30 |
| SG01–02–STORE | 128 | 40 |
| HN01–03–STORE | 98 | 35 |
| SG01–03–WEB | 119 | 35 |
| SG01–03–STORE | 144 | 45 |
| **Tổng sau ngưỡng** | **690** | **220** |

Kiểm tra:

~~~text
Số tổ hợp đạt ngưỡng = 6 / 12
Giá trị còn lại = 105 + 96 + 128 + 98 + 119 + 144
               = 690 triệu VND
Số đơn của các tổ hợp đạt ngưỡng
               = 35 + 30 + 40 + 35 + 35 + 45
               = 220 đơn
~~~

Nếu sau đó chỉ chọn tháng 03, ba dòng đạt ngưỡng là **HN01–STORE 98**, **SG01–WEB 119**, **SG01–STORE 144**, tổng **361 triệu VND / 115 đơn**.

### 10.2. Lỗi dùng ngưỡng ở cấp sai

- **Ngưỡng >= 80 triệu trên từng dòng cửa hàng–tháng–kênh:** Có **6 dòng**, tổng 690.
- **Ngưỡng >= 80 triệu trên mỗi cửa hàng cả quý:** Có hai cửa hàng, vì HN01 = 412 và SG01 = 667; tổng **1.079**, không phải 690.
- **Ngưỡng >= 80 triệu trên từng đơn hàng:** Bảng mẫu **không có giá trị từng đơn**, nên không thể trả lời.

Ba câu hỏi dùng cùng số 80 nhưng có **grain và kết quả khác nhau**. Tên parameter phải rõ, ví dụ **“Ngưỡng giá trị mỗi tổ hợp cửa hàng–tháng–kênh (triệu VND)”**.

### 10.3. Kịch bản tách biệt khỏi KPI chính

Một thiết kế an toàn là dùng tham số ngưỡng cho **khung phân tích chuyên đề**, còn KPI đầu trang vẫn là tổng trong phạm vi bộ lọc chính. Nếu tham số làm thay đổi cả KPI đầu trang, nhãn KPI phải đổi thành **“Giá trị của các tổ hợp đạt ngưỡng”** và có thể hiển thị tổng gốc để đối chiếu.

Không giấu việc một tham số làm **loại bản ghi**. Người xem phải biết số KPI đã bị giới hạn bởi kịch bản.

## 11. Top N, tìm kiếm và bộ lọc phụ thuộc

### 11.1. Top N thay đổi theo phạm vi lọc

Với tất cả ba tháng:

- Top 1 cửa hàng theo giá trị: **SG01 = 667 triệu VND**.
- Top 2 cửa hàng: **SG01 + HN01 = 1.079 triệu VND** vì chỉ có hai cửa hàng.

Nếu người dùng chọn tháng 03:

- SG01 = **263 triệu VND**.
- HN01 = **164 triệu VND**.

Top N phải được xếp hạng **trong phạm vi bộ lọc được thiết kế**, không lén dùng thứ hạng toàn kỳ khi người dùng kỳ vọng thứ hạng theo tháng đang chọn.

Cần quy định:

- **Ties:** Nếu hai cửa hàng bằng giá trị ở vị trí N, hiển thị cả hai hay dùng một tiêu chí phụ?
- **Other:** Những cửa hàng không nằm trong top N có xuất hiện trong nhóm “Khác” không?
- **Slicer:** Chọn một miền rồi Top N theo miền, hay Top N cả doanh nghiệp nhưng chỉ hiển thị những mục trong miền?
- **Tính ổn định:** Mọi report dùng cùng measure xếp hạng và quy tắc xử lý số bằng nhau.

### 11.2. Bộ lọc phụ thuộc (cascading filters)

Ví dụ:

**Miền → Cửa hàng → Kênh**

Khi chọn miền Bắc, danh sách cửa hàng nên chỉ gồm những cửa hàng thuộc miền Bắc **theo mô hình dữ liệu**. Tuy nhiên:

- Kênh WEB/STORE có thể vẫn hiện dù trong một phạm vi không có giao dịch, tùy lựa chọn hiển thị.
- Nếu chọn SG01 trước rồi chọn miền Bắc, giao hai điều kiện có thể rỗng.
- Dashboard nên **hiển thị nguyên nhân không có dữ liệu** và cho cách xóa lựa chọn xung đột.

Không tự động đổi lựa chọn cửa hàng của người dùng sang HN01 mà **không cho biết** nếu hành vi đó làm thay đổi phân tích ngoài ý muốn.

### 11.3. Bộ lọc tìm kiếm

Với hàng trăm cửa hàng:

- Dùng mã/tên tìm kiếm được nhưng không để hai cửa hàng cùng tên nhập nhằng.
- Có thể hiện tên + mã + miền.
- Kết quả tìm kiếm phải tôn trọng quyền dữ liệu và các filter phụ thuộc.
- Tránh tìm theo thông tin cá nhân khi chưa có nhu cầu và quyền hợp lệ.

## 12. Phạm vi bộ lọc và vấn đề mẫu số tỷ lệ

Đây là một trong những nguồn sai lệch BI khó nhận biết nhất.

### 12.1. “Tỷ trọng” so với cái gì?

Khi chọn **SG01–WEB** trên toàn kỳ, tử số là **290 triệu VND**. Có ít nhất ba mẫu số hợp lý:

| Câu hỏi | Phép chia | Kết quả xấp xỉ |
|---|---|---:|
| SG01–WEB chiếm bao nhiêu **toàn công ty**? | 290 / 1.079 | 26,88% |
| WEB chiếm bao nhiêu **trong SG01**? | 290 / 667 | 43,48% |
| SG01 chiếm bao nhiêu **trong kênh WEB toàn công ty**? | 290 / 451 | 64,30% |

Cùng tử số, ba tỷ lệ **đều có thể đúng** nếu tên và mẫu số được ghi rõ.

**Sai lầm:** Người dùng bấm SG01, rồi chọn WEB, thẻ mang tên **“Tỷ trọng toàn doanh nghiệp”** vô tình dùng mẫu số chỉ gồm SG01–WEB và trả 100%.

### 12.2. Mẫu số cố định và mẫu số theo lựa chọn

Có thể phân loại:

- **Tỷ trọng trong ngữ cảnh lọc hiện tại:** Mẫu số được tính từ toàn bộ nhóm liên quan **sau khi giữ các filter mong muốn**.
- **Tỷ trọng so với một mốc chung:** Mẫu số giữ nguyên toàn doanh nghiệp hoặc một kỳ chuẩn.
- **Tỷ trọng trong một nhóm mẹ:** Ví dụ WEB trong SG01, giữ filter SG01 nhưng bỏ filter channel.
- **Tỷ trọng của SG01 trong WEB:** Giữ channel WEB nhưng bỏ filter cửa hàng.

Không viết “% tổng” mà không nói **tổng nào**. Trong tài liệu KPI nên ghi cả **filter nào được giữ và filter nào được bỏ khi tính mẫu số**.

### 12.3. Ngữ cảnh có thể khác nhau vì tương tác

Khi click một điểm trong visual, ngữ cảnh của các visual đích có thể thay đổi. Nếu một measure cố ý tính tổng benchmark không chịu ảnh hưởng của lựa chọn cửa hàng, hãy hiển thị **“Mốc toàn công ty”**, không để người dùng tưởng nó là tổng của SG01.

Nếu dùng công thức thay đổi filter context trong DAX hoặc phép tính cấp chi tiết ở công cụ khác, phải kiểm thử cả khi có slicer, cross-filter và bộ lọc trang đồng thời.

## 13. Triển khai minh họa bằng Power BI/DAX

Ví dụ đặt tên bảng **FactStoreMonthChannel**, **DimStore**, **DimChannel**, **DimDate**. Giả định quan hệ **một–nhiều** từ khóa duy nhất ở dimension đến fact, chiều lọc được cấu hình có chủ đích.

### 13.1. Measure nền

~~~dax
GiaTriDonTrieu =
    SUM(FactStoreMonthChannel[order_value_million_vnd])

SoDon =
    SUM(FactStoreMonthChannel[order_count])

AOVTrieuMoiDon =
    DIVIDE([GiaTriDonTrieu], [SoDon])
~~~

**Điều kiện:** Fact đúng grain, không nhân dòng qua quan hệ và cột giá trị đã chuẩn hóa về triệu VND. DIVIDE trả BLANK nếu mẫu số bằng 0 khi không cung cấp kết quả thay thế; cần có quy ước hiển thị phù hợp.

### 13.2. Parameter chuyển KPI

Giả sử một bảng lựa chọn **MetricSelector** không có quan hệ lọc tới fact, cột **metric_code** gồm VALUE, ORDERS và AOV. Đây là **parameter table rời (disconnected)** dùng để chọn phép đo.

~~~dax
MetricDangChon =
    SELECTEDVALUE(MetricSelector[metric_code], "VALUE")

MetricHienThi =
    SWITCH(
        [MetricDangChon],
        "VALUE", [GiaTriDonTrieu],
        "ORDERS", [SoDon],
        "AOV", [AOVTrieuMoiDon],
        [GiaTriDonTrieu]
    )
~~~

Khi dùng measure chuyển metric, cần quản lý **định dạng động** nếu nền tảng hỗ trợ, hoặc hiển thị nhãn/đơn vị riêng:

~~~text
VALUE  -> "Giá trị đơn (triệu VND)"
ORDERS -> "Số đơn (đơn)"
AOV    -> "Giá trị đơn bình quân (triệu VND/đơn)"
~~~

**Không cố gán một format currency cho cả ORDERS và AOV.** Nếu slicer cho chọn nhiều giá trị, SELECTEDVALUE có thể trở về fallback; nên dùng single-select hoặc xử lý tình trạng multi-select rõ ràng.

### 13.3. Parameter ngưỡng ở grain đã tổng hợp

Giả sử bảng rời **ThresholdSelector** có cột **min_value_million_vnd**, với các giá trị lựa chọn 0, 50, 80, 100. Measure để tính tổng trên các dòng đạt ngưỡng:

~~~dax
GiaTriTrenNguong =
    VAR MinValue =
        SELECTEDVALUE(
            ThresholdSelector[min_value_million_vnd],
            0
        )
    RETURN
        SUMX(
            FILTER(
                FactStoreMonthChannel,
                FactStoreMonthChannel[order_value_million_vnd] >= MinValue
            ),
            FactStoreMonthChannel[order_value_million_vnd]
        )
~~~

Trong ngữ cảnh mặc định, parameter = 0 không loại dòng vì dữ liệu mẫu đều dương; ở ngưỡng 80, measure trả **690 triệu VND** khi chưa có filter khác.

Để tính **Số đơn trên ngưỡng**, dùng cùng điều kiện và SUMX trên **order_count**; phải kiểm tra tránh tình huống measure giá trị và số đơn dùng **hai phạm vi khác nhau**.

**Lưu ý thực thi:** Với dữ liệu nhiều triệu hàng, cách tính trực tiếp bằng FILTER/SUMX có thể tốn tài nguyên. Cân nhắc đẩy logic ngưỡng về tầng dữ liệu, measure tối ưu hoặc bảng tổng hợp phù hợp; kiểm tra hiệu năng trên dữ liệu thật. DAX này là minh họa logic, không phải cấu hình tối ưu phổ quát.

### 13.4. Measure với mẫu số được kiểm soát

Để tính **tỷ trọng giá trị trong SG01 của từng kênh**, có thể bỏ filter kênh ở mẫu số nhưng vẫn giữ filter cửa hàng và thời gian:

~~~dax
TyTrongKenhTrongCuaHang =
    DIVIDE(
        [GiaTriDonTrieu],
        CALCULATE(
            [GiaTriDonTrieu],
            REMOVEFILTERS(DimChannel)
        )
    )
~~~

Nếu ngữ cảnh đang chọn **SG01 và WEB**, kết quả dự kiến là **290 / 667 ≈ 43,48%**.

Để tính **tỷ trọng cửa hàng trong phạm vi kênh đang chọn**, có thể bỏ filter cửa hàng trong mẫu số:

~~~dax
TyTrongCuaHangTrongKenh =
    DIVIDE(
        [GiaTriDonTrieu],
        CALCULATE(
            [GiaTriDonTrieu],
            REMOVEFILTERS(DimStore)
        )
    )
~~~

Trong ngữ cảnh SG01–WEB, kết quả dự kiến **290 / 451 ≈ 64,30%**.

**Quan trọng:** Ví dụ giả định bộ lọc cửa hàng/kênh đi qua đúng các dimension trên. Nếu người dùng lọc trực tiếp cột fact, có quan hệ nhiều chiều, RLS, hoặc measure khác đổi filter context, REMOVEFILTERS trên dimension có thể **không xóa đúng các filter bạn dự kiến**. Cần kiểm thử mô hình thực tế và không dùng REMOVEFILTERS để vượt quyền dữ liệu.

### 13.5. Cấu hình tương tác ở Power BI

Trong giao diện tạo báo cáo, có thể thiết lập để lựa chọn visual nguồn khiến visual đích **Filter**, **Highlight** hoặc **không nhận tương tác**, tùy loại visual và chức năng hỗ trợ. Cũng có thể đặt slicer, đồng bộ slicer giữa trang, cấu hình drill-through và nút đặt lại.

**Thứ cần nghiệm thu không phải tên nút bấm**, mà là ma trận tương tác ở mục 6 và những số liệu kiểm thử ở mục 8.

## 14. Triển khai SQL với tham số an toàn

Một dashboard dùng truy vấn SQL có thể nhận các giá trị đã xác định **:from_month, :to_month_exclusive, :store_id, :channel_code**.

~~~sql
SELECT
    month_start,
    SUM(order_count) AS orders,
    SUM(order_value_million_vnd) AS value_million_vnd
FROM fact_store_month_channel
WHERE month_start >= :from_month
  AND month_start <  :to_month_exclusive
  AND (:store_id IS NULL OR store_id = :store_id)
  AND (:channel_code IS NULL OR channel_code = :channel_code)
GROUP BY month_start
ORDER BY month_start;
~~~

Đây là **cú pháp placeholder minh họa**; cách bind tham số tùy cơ sở dữ liệu, driver và công cụ BI.

Ví dụ trạng thái:

~~~text
:from_month = 2026-01-01
:to_month_exclusive = 2026-04-01
:store_id = "SG01"
:channel_code = "WEB"

Kết quả theo tháng: 75, 96, 119 triệu VND
Tổng: 290 triệu VND; 90 đơn
~~~

### 14.1. Không ghép giá trị tùy ý thành chuỗi SQL

Tránh tạo SQL bằng cách nối trực tiếp văn bản người dùng nhập. Hãy dùng **parameter binding**, tập giá trị hợp lệ, kiểm tra kiểu DATE/STRING/NUMBER và cơ chế phân quyền ở cơ sở dữ liệu/mô hình.

Tham số truy vấn **không phải kiểm soát quyền**. Dù một user sửa store_id thành cửa hàng khác, tầng dữ liệu vẫn phải ngăn truy cập trái phép.

### 14.2. Multi-select cần cách truyền phù hợp hệ quản trị

Ví dụ chọn **HN01 + SG01** có thể cần dạng danh sách hoặc bảng tạm có kiểu rõ. Không mặc định mọi SQL engine đều chấp nhận cú pháp **IN (:store_id_list)** với cùng cách bind.

Hãy thiết kế ở tầng ứng dụng/công cụ BI để:

- Kiểm tra và truyền nhiều giá trị **an toàn, đúng kiểu**.
- Quy định select-all và không chọn giá trị.
- Giới hạn số lựa chọn nếu truy vấn trở nên quá nặng.
- Trả thông báo rõ khi không có tổ hợp phù hợp.

### 14.3. Kiểm soát hiệu năng

Bộ lọc theo **thời gian, store_id, channel_code** có thể được tối ưu bằng partitioning, chỉ mục hoặc bảng tổng hợp tùy nguồn. Tuy nhiên một điều kiện với nhiều nhánh **OR** có thể có kế hoạch thực thi kém trong một số hệ quản trị; cần xem kế hoạch thực tế chứ không dựa vào giả định.

Không tạo một câu SQL quá lớn với hàng trăm tham số và gọi lại sau **mỗi lần người dùng rê chuột** nếu giao diện không cần. Hover tooltip có thể sử dụng kết quả đã có hoặc truy vấn được giới hạn.

## 15. Excel, Tableau và Looker: giữ cùng ý nghĩa tương tác

### 15.1. Excel và Power Query

- **Slicer/Timeline** trong PivotTable có thể điều khiển một hoặc nhiều PivotTable phù hợp khi cùng nguồn/quan hệ hỗ trợ.
- Dùng **Report Connections** hoặc cơ chế kết nối tương ứng để xác nhận slicer nào tác động PivotTable nào.
- Bộ lọc trong **Power Query** làm thay đổi dữ liệu được nạp, khác với slicer trên PivotTable lọc **bản dữ liệu đã nạp**.
- Với parameter dùng trong Power Query, cần biết thay đổi giá trị có yêu cầu **refresh** mới có kết quả hay không.
- Có thể đặt **ô điều khiển có data validation** để người dùng chọn metric/ngưỡng, nhưng các công thức/PivotTable liên quan phải được kiểm tra đúng ngữ nghĩa.
- Một biểu đồ Excel thường không tự có hành vi cross-filter như dashboard BI chuyên dụng. Đừng hứa “nhấp mọi cột sẽ lọc biểu đồ khác” nếu chưa xây cơ chế tương ứng.

### 15.2. Tableau

- **Filters** hạn chế tập dữ liệu hiển thị/đóng góp theo phạm vi thiết kế.
- **Parameters** là giá trị độc lập có thể điều khiển calculated fields, nhóm hoặc các chức năng khác.
- **Dashboard actions** có thể truyền lựa chọn từ một sheet sang sheet khác bằng filter hoặc các tác động tương tác được hỗ trợ.
- Có thể xây **parameter actions** và dùng tooltip, highlight, drill/navigation theo khả năng bản triển khai.
- Cần kiểm tra ngữ cảnh phép tính tổng, LOD và thứ tự tác động của các loại filter, vì chúng ảnh hưởng mẫu số tỷ lệ.

**Một parameter không tự lọc dữ liệu** nếu chưa được dùng trong calculated field, filter hoặc hành động có cấu hình.

### 15.3. Looker

- **Dashboard filters** có thể liên kết tới những tile/field được cấu hình nhận filter.
- Điều khiển có thể hướng người dùng chọn kỳ, cửa hàng hoặc kênh phù hợp với model/Explore.
- Các **parameter/templated filters** trong mô hình, nếu dùng, cần kiểm soát danh sách giá trị, câu SQL sinh ra và quyền truy cập.
- Liên kết/drill giữa nội dung có thể truyền ngữ cảnh tùy cấu hình; phải kiểm thử tính nhất quán của bộ lọc và mẫu số KPI.
- Khi thay tên/định nghĩa trường, kiểm tra tác động tới từng tile và dashboard.

**Không mặc định** một filter áp cho mọi tile: các tile có thể dùng Explore/model khác nhau hoặc thiếu liên kết trường tương ứng.

### 15.4. Nguyên tắc chung đa nền tảng

Cùng bộ dữ liệu, cùng trạng thái lọc và cùng định nghĩa measure phải cho **cùng số liệu**:

~~~text
All:           1.079 triệu VND / 380 đơn
SG01:            667 triệu VND / 210 đơn
SG01 + WEB:      290 triệu VND /  90 đơn
SG01 + WEB + 03: 119 triệu VND /  35 đơn
~~~

Nếu Excel, Power BI, Tableau hoặc Looker khác kết quả, kiểm tra **grain, ngày, trạng thái, cách nối, phạm vi filter và công thức** trước khi kết luận công cụ này đúng hơn công cụ kia.

## 16. Trạng thái mặc định, nút đặt lại và điều hướng

### 16.1. Trạng thái mặc định phải có chủ đích

Ví dụ khi người dùng mở dashboard:

- Kỳ: **ba tháng đã chốt gần nhất** hoặc một khoảng do tổ chức quy định.
- Cửa hàng/kênh: **All trong phạm vi quyền**.
- Metric: **VALUE**.
- Ngưỡng: **0 / không giới hạn**.
- Không có điểm biểu đồ nào đang được chọn.

Trong ví dụ dữ liệu cố định, mặc định là **01–03/2026**. Với dashboard thật, nếu dùng ngày tương đối như “3 tháng gần nhất”, phải xác định **3 tháng đã chốt** hay **3 tháng tính đến hiện tại**.

### 16.2. Persistent filters và trạng thái chia sẻ

Một số nền tảng lưu trạng thái filter người dùng từ phiên trước hoặc kèm trong liên kết/bookmark. Điều đó hữu ích nhưng tạo rủi ro:

- Người dùng thấy 290 triệu VND và tưởng là tổng 1.079 vì bộ lọc SG01–WEB còn lưu.
- Một liên kết chuyển trạng thái sang đồng nghiệp có quyền/phạm vi khác.
- Sau khi thay dữ liệu, lựa chọn đã lưu có thể không còn hợp lệ.

Giải pháp: **filter summary luôn nhìn thấy**, tiêu đề phản ánh phạm vi, trạng thái mặc định dễ phục hồi và mô tả rõ khi chia sẻ liên kết có kèm filter.

### 16.3. Reset khác Refresh

- **Reset/Clear filters:** Khôi phục trạng thái lựa chọn về mặc định đã thiết kế.
- **Refresh data:** Yêu cầu nạp/truy vấn lại dữ liệu, không nhất thiết xóa filter.
- **Reload page:** Hành vi về trạng thái có thể phụ thuộc thiết lập nền tảng hoặc trình duyệt.

Nút ghi **“Đặt lại bộ lọc”** phải thực hiện đúng hành vi đó; không nên dùng nó để chạy refresh rồi giữ các bộ lọc ẩn.

### 16.4. Drill-down, drill-through và đường quay lại

- **Drill-down:** Chuyển cấp trong một phân cấp, ví dụ Miền → Cửa hàng.
- **Drill-through:** Chuyển sang trang chi tiết với điều kiện từ điểm đã chọn, ví dụ SG01 và tháng 03.
- **Tooltip:** Hiển thị thêm thông tin mà không bắt buộc thay đổi trang hoặc filter.
- **Navigation:** Chuyển trang theo cấu trúc báo cáo, có thể giữ hoặc không giữ filter tùy thiết kế.

Trang chi tiết cần cho biết **ngữ cảnh nào được truyền**, ví dụ “Chi tiết SG01 — Tháng 03/2026”, và có nút quay lại. Nếu bấm vào một điểm nhưng trang chi tiết hiển thị dữ liệu toàn công ty, đó là lỗi tương tác trừ khi có chú thích rất rõ.

## 17. Khả năng sử dụng, truy cập và thiết kế tương tác

### 17.1. Trạng thái lựa chọn phải thấy được

Hiển thị các nhãn như:

~~~text
Kỳ: 01–03/2026
Cửa hàng: SG01
Kênh: WEB
Metric: Giá trị đơn (triệu VND)
Ngưỡng phân tích chuyên đề: Không áp dụng
Dữ liệu cập nhật đến: theo thời điểm thực tế của nguồn
~~~

Nếu lọc nhiều cửa hàng, có thể dùng **“3 cửa hàng”** kèm nơi xem danh sách. Không để trạng thái quan trọng chỉ được biểu thị bằng một màu nền khó nhận biết.

### 17.2. Bàn phím, màn hình nhỏ và cảm ứng

- Bộ lọc phải có nhãn dễ hiểu, vùng bấm đủ lớn.
- Tránh bắt người dùng rê chuột mới biết số liệu; tooltip nên có giải pháp tương đương trên cảm ứng.
- Nếu hỗ trợ tương tác bằng bàn phím, cần thứ tự focus và thao tác xóa lựa chọn.
- Trên điện thoại, có thể đưa bộ lọc vào panel gọn nhưng **vẫn hiển thị tóm tắt trạng thái**.
- Không dùng chỉ màu đỏ/xanh để báo filter đang chọn; có thể kết hợp dấu chọn, nhãn và biểu tượng.

### 17.3. Giải thích trạng thái không có dữ liệu

Khi người dùng chọn **Miền Bắc + SG01**:

~~~text
Không có dữ liệu cho tổ hợp bộ lọc hiện tại.
Miền đã chọn: Bắc
Cửa hàng đã chọn: SG01 (thuộc Nam trong mô hình ví dụ)
Hành động gợi ý: Xóa bộ lọc cửa hàng hoặc đổi miền.
~~~

Thông báo này tốt hơn biểu đồ trống không giải thích. Tuy nhiên, **không có kết quả do filter** khác **lỗi truy cập hoặc nguồn chưa cập nhật**; phân loại thông báo đúng nguyên nhân khi có thông tin.

### 17.4. Tránh tương tác quá mức

- Không cần cho một biểu đồ xếp hạng **lọc ngược chính nó** theo cách làm biến mất các thanh khác mà người dùng cần so.
- Không cần mọi điểm hover đều gửi nhiều truy vấn nặng.
- Không gắn quá nhiều bộ lọc nhỏ khiến người xem không còn biết KPI phản ánh phạm vi nào.
- Với dashboard điều hành, có thể chỉ cho vài tương tác chính và đặt khám phá sâu ở trang riêng.

**Một tương tác tốt là tương tác giúp trả lời câu hỏi mới mà vẫn giữ được ngữ cảnh.**

## 18. Kiểm thử chức năng và đối soát trạng thái

Một dashboard tương tác cần kiểm thử **trạng thái** chứ không chỉ chụp màn hình ban đầu.

### 18.1. Ma trận trường hợp kiểm thử số liệu

| Trường hợp | Tháng | Cửa hàng | Kênh | Giá trị (triệu VND) | Số đơn |
|---|---|---|---|---:|---:|
| Mặc định | 01–03 | All | All | 1.079 | 380 |
| Chỉ tháng 03 | 03 | All | All | 427 | 145 |
| Chỉ SG01 | 01–03 | SG01 | All | 667 | 210 |
| Chỉ WEB | 01–03 | All | WEB | 451 | 165 |
| SG01 và WEB | 01–03 | SG01 | WEB | 290 | 90 |
| SG01, WEB, tháng 03 | 03 | SG01 | WEB | 119 | 35 |
| Ngưỡng 80 trên tổ hợp, không filter khác | 01–03 | All | All | 690 | 220 |
| Ngưỡng 80 và tháng 03 | 03 | All | All | 361 | 115 |

Hai dòng **ngưỡng 80** áp **measure chuyên đề** theo mục 10, không phải KPI gốc nếu bạn chọn thiết kế tách biệt hai loại measure.

### 18.2. Kiểm thử tương tác không chỉ có số

- **Cross-filter:** Nhấp SG01, thẻ KPI và đường xu hướng đổi đúng; xóa chọn trở lại 1.079/380.
- **Cross-highlight:** Phân biệt tổng làm nền và phần được chọn, không gọi phần highlight là tổng.
- **Multi-select:** Chọn WEB và STORE cho lại toàn bộ kênh trong bộ mẫu.
- **Filter xung đột:** Bắc + SG01 tạo trạng thái không có dữ liệu có giải thích.
- **Reset:** Khôi phục cả slicer, lựa chọn visual và tham số theo phạm vi đã công bố.
- **Sync:** Chuyển trang vẫn đúng kỳ nếu slicer phải đồng bộ; trang có vai trò ngày khác không bị lọc nhầm.
- **Drill-through:** Trang chi tiết nhận đúng mã/kỳ và quay lại được.
- **Tooltip:** Giá trị và đơn vị đúng tại từng điểm, không làm thay đổi KPI khi chỉ hover.
- **Đơn vị metric:** VALUE, ORDERS, AOV có tên và định dạng tương ứng.
- **Phân quyền:** Không truy cập được dòng dữ liệu ngoài quyền dù sửa parameter, URL hoặc filter.

### 18.3. Kiểm thử mẫu số tỷ lệ

Với trạng thái SG01 + WEB, xác minh:

~~~text
Giá trị SG01–WEB           = 290 triệu VND
Toàn công ty               = 1.079 triệu VND
Tổng SG01                  = 667 triệu VND
Tổng kênh WEB toàn công ty = 451 triệu VND

% của toàn công ty = 290/1079 ≈ 26,88%
% WEB trong SG01   = 290/667  ≈ 43,48%
% SG01 trong WEB   = 290/451  ≈ 64,30%
~~~

Nếu một biểu đồ có tên **“Tỷ trọng WEB trong SG01”** nhưng kết quả là 100%, nhiều khả năng mẫu số bị **lọc quá hẹp**.

### 18.4. Kiểm thử thời điểm dữ liệu và tính nhất quán

Trong dự án thật, cần thử:

- Kỳ đang chạy, kỳ chốt và dữ liệu đến muộn.
- Giá trị NULL/mã mới làm slicer thay đổi danh sách.
- Cửa hàng chuyển vùng: phân cấp hiện tại hay lịch sử.
- Tỷ lệ tính từ nhiều đồng tiền: chỉ cộng khi đã quy đổi đúng.
- Dữ liệu lớn, phân quyền nhiều nhóm, lượng người truy cập đồng thời.
- Filter chọn phạm vi rất rộng hoặc rất hẹp.

**Không dùng dữ liệu giả định 12 dòng để kết luận hiệu năng production**. Bộ mẫu chỉ để xác minh logic; cần kiểm thử riêng với dung lượng và quyền thật.

## 19. Hiệu năng và quản trị dashboard tương tác

### 19.1. Phạm vi ảnh hưởng càng rộng, chi phí tính toán càng lớn

Nếu một slicer thay đổi 30 biểu đồ và mỗi biểu đồ gửi truy vấn nặng, thời gian phản hồi có thể tăng mạnh. Cần cân nhắc:

- Giảm số visual đồng thời nếu không phục vụ quyết định.
- Dùng bảng tổng hợp phù hợp grain và dữ liệu mẫu số.
- Tránh measure lặp phép tính không cần thiết.
- Dùng filter ở tầng nguồn khi có thể, nhưng không đánh đổi ngữ nghĩa KPI.
- Tối ưu quan hệ, mô hình sao, khóa và truy vấn.
- Cân nhắc cơ chế **Apply filters** khi cho người dùng chọn nhiều điều kiện trước khi chạy.
- Giới hạn top N và phạm vi kỳ khi việc xem toàn bộ dữ liệu không thực sự cần thiết.

### 19.2. Bảo trì logic tương tác

Lưu một đặc tả gồm:

| Thành phần | Điều cần tài liệu hóa |
|---|---|
| Filter | Field, kiểu chọn, mặc định, phạm vi, xử lý NULL |
| Parameter | Tên, kiểu, miền giá trị, fallback, measure chịu tác động |
| Interaction | Nguồn, đích, filter/highlight/none, hành vi xóa |
| Drill | Trường được truyền, bộ lọc giữ lại, đường quay về |
| KPI | Công thức, grain, mẫu số, vai trò ngày, đơn vị và owner |
| Security | RLS/quyền dữ liệu độc lập với UI |
| QA | Bộ trạng thái kiểm thử, số kỳ vọng, người nghiệm thu |
| Change log | Lý do đổi, phiên bản, tác động, ngày hiệu lực |

Khi thêm một cửa hàng hoặc một giá trị kênh mới, không chỉ kiểm tra danh sách slicer: cần bảo đảm **filter propagation**, nhóm Unknown, top N, phân quyền và tổng KPI vẫn hợp lệ.

### 19.3. Kiểm soát thay đổi và chia sẻ

Người sở hữu nghiệp vụ cần duyệt khi thay:

- Định nghĩa KPI.
- Vai trò ngày hoặc lịch phân kỳ.
- Mẫu số tỷ lệ.
- Điều kiện lọc mặc định có thể ảnh hưởng quyết định.
- Quy tắc quyền truy cập dữ liệu.

Những thay đổi chỉ đổi vị trí bộ lọc hoặc màu nhấn thường ít tác động ngữ nghĩa hơn, nhưng vẫn cần kiểm tra khả năng tìm thấy và chức năng tương tác.

## 20. Bài tập thực hành

Dùng **bảng 12 dòng ở mục 3**. Mọi phép tính dùng đơn vị **triệu VND**, cùng phạm vi ba tháng đã chốt và grain cửa hàng–tháng–kênh, trừ khi bài nêu rõ điều kiện khác.

### Bài 1 — Phân biệt filter, parameter và interaction

Phân loại các tình huống:

1. Người dùng chọn tháng 03 trên một slicer.
2. Người dùng chọn KPI muốn xem là AOV thay vì Giá trị đơn.
3. Người dùng bấm thanh SG01 và đường theo tháng chỉ còn số SG01.
4. Người dùng rê chuột vào một điểm để xem tooltip.
5. Người dùng thay ngưỡng 80 triệu cho tập tổ hợp cần phân tích.

Cho biết tình huống nào làm **lọc tập dữ liệu**, tình huống nào có thể chỉ **đổi phép tính hoặc cách hiển thị**.

### Bài 2 — Tính các trạng thái bộ lọc

1. Mặc định có bao nhiêu đơn và bao nhiêu triệu VND?
2. Chọn SG01 thì tổng giá trị và số đơn là bao nhiêu?
3. Chọn thêm WEB thì còn bao nhiêu?
4. Giữ SG01 + WEB và chỉ tháng 03 thì còn bao nhiêu?
5. Xóa tất cả lựa chọn tương tác, dashboard cần trở về kết quả nào?

### Bài 3 — Parameter chuyển KPI

Ở trạng thái **SG01–WEB**:

1. Giá trị, số đơn và AOV là bao nhiêu?
2. AOV tháng 01, 02, 03 lần lượt là bao nhiêu?
3. Vì sao trung bình ba AOV tháng không phải AOV toàn kỳ?
4. Khi parameter đổi từ VALUE sang ORDERS, những thành phần giao diện nào cần đổi?

### Bài 4 — Phạm vi và mẫu số

Trong trạng thái SG01–WEB:

1. Tính tỷ trọng SG01–WEB trên toàn công ty.
2. Tính tỷ trọng WEB trong SG01.
3. Tính tỷ trọng SG01 trong tổng kênh WEB.
4. Vì sao ba tỷ lệ khác nhau mà đều có thể đúng?
5. Nếu KPI “Tỷ trọng trong SG01” trả 100%, điều gì có thể sai?

### Bài 5 — Ngưỡng phân tích

1. Với ngưỡng **>= 80 triệu VND trên từng cửa hàng–tháng–kênh**, có bao nhiêu dòng đạt ngưỡng?
2. Tổng giá trị và số đơn của các dòng đó là bao nhiêu?
3. Nếu chỉ chọn tháng 03 thì còn bao nhiêu giá trị và số đơn?
4. Có thể dùng kết quả này để kết luận có bao nhiêu **đơn hàng riêng lẻ đạt ít nhất 80 triệu** không? Vì sao?

### Bài 6 — Thiết kế ma trận tương tác

Một dashboard gồm KPI, đường tháng, thanh cửa hàng và bảng chi tiết. Hãy chọn:

1. Slicer thời gian tác động visual nào?
2. Khi nhấp một cửa hàng, biểu đồ đường nên filter, highlight hay không thay đổi? Chọn một phương án và giải thích.
3. Nếu muốn giữ đường toàn công ty làm benchmark, cần đặt nhãn nào để tránh hiểu nhầm?
4. Khi drill-through sang trang chi tiết, những điều kiện nào phải được truyền?
5. Nút “Đặt lại” phải làm gì ngoài xóa slicer?

### Bài 7 — Tìm lỗi và đề xuất sửa

Báo cáo có các hiện tượng:

- Bộ lọc tháng ở trang tổng quan âm thầm tác động trang báo cáo giao hàng theo một vai trò ngày khác.
- Nhấp SG01 nhưng bảng chi tiết vẫn hiển thị cả HN01.
- Slicer chọn AOV nhưng trục vẫn ghi “Triệu VND”.
- Thẻ tỷ trọng sau khi chọn một cửa hàng luôn hiển thị 100%.
- Người dùng không có quyền xem một cửa hàng nhưng có thể sửa URL để thử truy cập.
- Một số visual không có dữ liệu khi chọn Bắc + SG01 mà không báo lý do.

Hãy mô tả **nguyên nhân có thể có**, **kiểm thử xác nhận** và **cách khắc phục** cho từng hiện tượng.

### Bài 8 — Nghiệm thu đa công cụ

Cùng dữ liệu được dựng trên Excel và Power BI. Hãy viết danh sách tối thiểu **năm trạng thái** cần đối soát; nêu rõ vì sao hai báo cáo có cùng tổng mặc định **1.079** vẫn có thể khác nhau về chất lượng tương tác.

### Gợi ý tự đối chiếu

**Bài 1:** (1) Filter thời gian. (2) Parameter chọn measure, không nhất thiết lọc dòng. (3) Interaction tạo cross-filter nếu cấu hình như đề. (4) Tooltip, không đổi filter. (5) Parameter điều khiển điều kiện ngưỡng khi được dùng trong measure/truy vấn, nên có thể làm đổi tập được tính.

**Bài 2:** (1) **1.079 triệu VND / 380 đơn**; (2) SG01 **667/210**; (3) SG01–WEB **290/90**; (4) tháng 03 SG01–WEB **119/35**; (5) trở lại **1.079/380** và hiển thị trạng thái mặc định rõ ràng.

**Bài 3:** (1) VALUE **290**, ORDERS **90**, AOV **290/90 ≈ 3,2222 triệu VND/đơn**; (2) **3,00; 3,20; 3,40**; (3) các tháng có **25, 30 và 35 đơn** nên phải tính từ tổng tử/mẫu, không bình quân ba tháng. (4) Đổi tiêu đề, nhãn trục, đơn vị, tooltip và định dạng số.

**Bài 4:** (1) **290/1.079 ≈ 26,88%**; (2) **290/667 ≈ 43,48%**; (3) **290/451 ≈ 64,30%**; (4) mẫu số phản ánh ba câu hỏi khác nhau; (5) có thể measure đã bỏ sai hoặc giữ quá nhiều filter, khiến mẫu số chỉ còn 290.

**Bài 5:** (1) **6 dòng**; (2) **690 triệu VND / 220 đơn**; (3) tháng 03 **361 triệu VND / 115 đơn**; (4) không, vì một dòng trong nguồn là **tổng cửa hàng–tháng–kênh**, không có giá trị từng đơn.

**Bài 6:** Một phương án hợp lệ: slicer thời gian lọc tất cả visual được thiết kế theo cùng ngày nghiệp vụ; click cửa hàng lọc KPI, đường và bảng; nếu giữ benchmark toàn công ty, ghi **“Toàn công ty — không chịu lọc cửa hàng”** và phân biệt với phần được chọn. Drill-through mang mã cửa hàng, tháng và kênh liên quan theo ý định. Reset cần xóa cả điểm đang chọn, filter đã đồng bộ và trả parameter về mặc định theo phạm vi công bố.

**Bài 7:** (1) Đồng bộ sai vai trò ngày: tách slicer/đặt ngoại lệ và kiểm tra ngày nguồn. (2) Ma trận interaction chưa cấu hình hoặc bảng dùng nguồn không nhận filter: kiểm tra selection và đường quan hệ. (3) Metric switch chưa đổi nhãn/format: dùng đơn vị động hoặc tiêu đề tương ứng. (4) Mẫu số chịu cùng filter như tử: điều chỉnh logic mẫu số, kiểm tra **290/667** hoặc benchmark mục tiêu. (5) Không dùng URL/slicer thay RLS; kiểm thử bằng tài khoản có quyền hạn khác nhau. (6) Filter xung đột hoặc khóa phân cấp không khớp; hiển thị trạng thái không dữ liệu và gợi ý xóa/đổi lựa chọn.

**Bài 8:** Ít nhất: **All 1.079/380**, **03/2026 427/145**, **SG01 667/210**, **WEB 451/165**, **SG01–WEB 290/90**, **SG01–WEB–03 119/35**, cùng AOV đúng. Hai công cụ có thể cùng tổng mặc định nhưng khác ở **phạm vi slicer, kết nối PivotTable, tác động click, reset, drill-through, trạng thái lưu và quyền dữ liệu**.

## Ghi nhớ để áp dụng

**Bộ lọc** chọn dữ liệu được xét; **tham số** điều khiển phép tính hoặc cách trình bày; **tương tác** truyền lựa chọn và ngữ cảnh giữa các phần của dashboard. Muốn dashboard đáng tin, không chỉ cần số KPI đúng ở màn hình ban đầu, mà còn cần **đúng sau mỗi thao tác**.

Trước khi phát hành, hãy hỏi: **“Người dùng đang chọn điều gì? Bộ lọc tác động tới visual nào? Measure nào bị đổi và đơn vị có còn đúng không? Tử số/mẫu số của tỷ lệ giữ hoặc bỏ những filter nào? Có thể xóa lựa chọn và quay lại trạng thái mặc định không? Người dùng có bị giới hạn đúng theo quyền dữ liệu không?”**. Một dashboard tương tác tốt trả lời được những câu hỏi đó bằng thiết kế rõ ràng và bằng các kết quả kiểm thử có thể đối soát.
