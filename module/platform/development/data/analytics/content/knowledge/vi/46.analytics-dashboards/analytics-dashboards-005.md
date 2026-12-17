# Thiết kế filter, drill-down và phân khúc nhất quán

Giám đốc mở dashboard và thấy **doanh thu thuần tháng 11 là 2.300 nghìn VND**. Chọn vùng **Bắc**, KPI giảm còn **1.250**. Nhấp vào kênh **Paid**, còn **800**. Nhưng một biểu đồ bên cạnh vẫn báo **2.300**, một thẻ “khách hàng duy nhất” cộng **6 khách tháng 10 + 8 khách tháng 11 = 14**, trong khi dữ liệu chỉ có **10 khách khác nhau**. Khi chọn phân khúc **khách quay lại**, tỷ lệ chuyển đổi thay đổi dù bộ đếm session không hề có phân khúc tương ứng. Dashboard lúc này trông hấp dẫn nhưng **không còn là công cụ đáng tin để ra quyết định**.

**Thiết kế filter, drill-down và phân khúc nhất quán** nghĩa là mỗi tương tác phải có **ngữ nghĩa rõ ràng, điều kiện lọc có thể tái hiện và mẫu số đúng**. Người dùng cần biết đang xem **toàn doanh nghiệp hay một tập con**, khi đi sâu từ tháng tới vùng rồi kênh thì điều kiện nào được giữ lại, và khi tính chỉ số dạng tỷ lệ/khách duy nhất thì hệ thống có **tính lại từ đúng grain** hay đang cộng những subtotal không thể cộng.

Bài thuộc chương **Dashboard phân tích** của module **DATA_ANALYTICS**. Trong phạm vi chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, người học sẽ dùng các hợp đồng chỉ số, ví dụ số liệu, SQL và Python/pandas để xác minh filter, drill-down, cohort/phân khúc và các khuyến nghị có căn cứ. **Dashboard là giao diện của một hệ thống đo lường và quyết định**, không chỉ là những biểu đồ đặt cạnh nhau. Các số liệu dưới đây hoàn toàn **giả định cho mục đích học**, không đại diện cho hoạt động của bất kỳ doanh nghiệp nào.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **filter, cross-filter, drill-down, drill-through, segment** và **cohort**.
2. Xác định **decision question**, người dùng, hành động, phạm vi và nhịp cập nhật trước khi dựng dashboard.
3. Viết **metric contract** gồm grain, numerator/denominator, timezone, trạng thái, as-of và đơn vị tiền.
4. Thiết kế **global filters, local filters, cross-filter selections và drill state** với hành vi ưu tiên có thể dự đoán.
5. Định nghĩa **AND giữa các chiều**, **OR trong một multi-select**, “All”, “None”, null và bộ lọc không có kết quả.
6. Giải thích khi nào bộ lọc phải áp dụng lên **cả tử số lẫn mẫu số**, và khi nào mẫu số cố định cần nhãn riêng.
7. Thiết kế **hierarchy từ tháng → vùng → kênh → đơn hàng** có breadcrumb và nút quay lại.
8. Hiểu ranh giới giữa **drill xuống aggregation** và **drill-through đến dữ liệu chi tiết** có phân quyền.
9. Xây phân khúc **new/returning tại thời điểm đơn hàng** mà không thay đổi quá khứ khi lọc ngày.
10. Phân biệt phân khúc **động theo phạm vi chọn** với phân khúc **đã chốt theo lịch sử đến một mốc**.
11. Kiểm tra **SUM doanh thu thuần**, `COUNT(DISTINCT order_id)`, `COUNT(DISTINCT customer_id)` và AOV khi đổi filter.
12. Tránh cộng **khách duy nhất theo tháng hoặc theo kênh** thành khách duy nhất của khoảng chọn.
13. Tính đúng **conversion rate** từ nguồn session cùng bộ chiều/thời gian; không tự ghép sai segment.
14. Chống **fanout 1-n** khi join bảng đơn hàng với bảng dòng hàng.
15. Thiết kế **denominator cho phần trăm đóng góp**, phân biệt `% of selection`, `% of parent` và `% of all`.
16. Xử lý dữ liệu trả hàng, snapshot/as-of, late data và báo cáo thay đổi lịch sử.
17. Đảm bảo **row-level security (RLS)** và điều kiện quyền truy cập không bị xóa bởi filter UI.
18. Xây **empty states, error states, filter chips, breadcrumbs, keyboard navigation** và đường dẫn chia sẻ có phạm vi hợp lệ.
19. Viết SQL/Python kiểm tra dashboard ở nhiều cấp drill, cùng assertion chống lệch subtotal/denominator.
20. Thiết kế bộ **acceptance tests** và checklist phát hành dashboard để biến kết quả thành hành động.

## 2. Bắt đầu từ quyết định thay vì danh sách biểu đồ

Một dashboard tốt giúp người quản lý trả lời tuần tự:

| Người dùng | Câu hỏi | Tương tác phù hợp | Quyết định dự kiến |
| --- | --- | --- | --- |
| **Trưởng kinh doanh** | Doanh thu thuần tháng này tăng/giảm từ vùng nào? | Chọn tháng, drill từ tổng → vùng. | Điều tra vùng đóng góp lớn vào thay đổi. |
| **Quản lý marketing** | Trong vùng đó, kênh Paid hay Organic có đơn/giá trị khác nhau? | Drill vùng → kênh, giữ phạm vi tháng. | Kiểm tra chất lượng mix kênh, không tự suy causal ROI. |
| **Product analyst** | Các đơn từ khách mới và khách quay lại phân bố thế nào? | Filter `segment_at_order`, xem số đơn/AOV. | Xem lại hành vi mua, lập giả thuyết cần kiểm chứng. |
| **Operations** | Các đơn nào bị hoàn một phần làm thay đổi net? | Drill-through đơn hàng có quyền xem. | Đối soát nguồn và hoàn tiền. |
| **Data owner** | Vì sao hai thẻ dùng số khách khác nhau? | Mở metric definition, filter context, data freshness. | Sửa hợp đồng hoặc logic model. |

Chỉ số không giúp ích nếu người xem **không biết lọc có làm thay đổi mẫu số hay không**. Giao diện phải thể hiện ngữ cảnh ngay cạnh KPI, không bắt người xem suy đoán.

## 3. Ngôn ngữ tương tác: năm khái niệm cần tách

| Tương tác | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Filter** | Giới hạn tập dữ liệu theo điều kiện. | `month=2026-11`, `region=Bắc`. |
| **Cross-filter** | Lựa chọn trong **một biểu đồ** tác động sang các biểu đồ được liên kết. | Chọn cột “Paid” làm biểu đồ chi tiết và KPI thay đổi. |
| **Drill-down** | Đi từ cấp tổng hợp sang cấp chi tiết hơn trong **một hierarchy có quan hệ rõ**. | Tháng 11 → Bắc → Paid. |
| **Drill-through** | Mở trang/danh sách record chi tiết có **đúng filter context**. | Danh sách đơn hàng Bắc/Paid tháng 11. |
| **Segment** | Quy tắc phân nhóm đối tượng có nhãn ổn định theo **định nghĩa và thời điểm**. | Đơn lần đầu vs đơn của khách đã từng mua. |

**Cohort** là tập đối tượng có cùng **mốc bắt đầu/sự kiện gốc**, ví dụ khách có đơn đầu tiên trong tháng 10, và vẫn được xác định theo mốc đó khi người xem chuyển sang tháng 11. Cohort **không đồng nghĩa** “khách new của riêng tháng đang được chọn” nếu không định nghĩa lại theo cách đo.

## 4. Hợp đồng bộ dữ liệu thực hành

Ví dụ xuyên suốt sử dụng **16 đơn đã hoàn tất** của dịch vụ S trong `[01/10/2026, 01/12/2026)` theo timezone **`Asia/Ho_Chi_Minh`**. Mỗi hàng là **một `order_id` duy nhất**, chưa có dòng hàng hay session join. Bảng nguồn đã được kiểm tra đủ tại snapshot **10/12/2026 08:00+07**, và hai khoản hoàn một phần được ghi ngược về đơn gốc **theo quy ước báo cáo phân tích của bài**.

| Thuộc tính | Quy định trong fixture |
| --- | --- |
| **Grain** | `order_id`; một đơn một dòng, mỗi đơn thuộc đúng một vùng/kênh. |
| **Thời điểm phân nhóm tháng** | `order_local_date`, không phải ngày refund posting. |
| **Metric tiền** | Tất cả cột `gross`, `discount`, `refund`, `net` trong bảng hiển thị bằng **nghìn VND**. |
| **Net** | `gross - discount - refund`, với refund không âm đã chốt **as-of 10/12**. |
| **Trạng thái** | Mọi record là đơn hoàn tất đủ điều kiện; 2 đơn có hoàn tiền một phần, vẫn là đơn. |
| **Vùng** | `Bắc`, `Nam`, là vùng **của đơn**, không tự là nơi cư trú khách. |
| **Kênh** | `Organic`/`Paid`, attribution đã khóa cho từng đơn; không có đơn nhiều credit trong fixture. |
| **Phân khúc** | `new` nếu là **đơn hoàn tất đầu tiên trong lịch sử của khách tính tới đơn đó**, `returning` nếu đã có đơn đủ điều kiện trước thời điểm này. |
| **Khách hàng duy nhất** | `COUNT(DISTINCT customer_id)` trên tập đơn sau lọc, không cộng subtotal. |
| **Snapshot** | `data_as_of=2026-12-10 08:00+07`; kết quả có thể được restate nếu hoàn tiền ghi nhận muộn. |

Trong fixture, lịch sử giao dịch của 10 khách bắt đầu bằng các đơn đầu tiên được hiển thị; một khách có thể đặt nhiều đơn trong hai tháng. Trong hệ thống thật, việc xác định `new` đòi hỏi **lịch sử đầy đủ trước cả ngày đầu dashboard**, không chỉ những hàng hiện có sau filter ngày.

## 5. Bảng nguồn tháng 10/2026

Các số tiền dưới đây tính bằng **nghìn VND**. `Net = Gross − Discount − Refund`.

| Order | Ngày | Vùng | Kênh | Khách | Segment tại đơn | Gross | Discount | Refund | **Net** |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| **O101** | 03/10 | Bắc | Organic | C01 | new | 200 | 20 | 0 | **180** |
| **O102** | 05/10 | Bắc | Paid | C02 | new | 300 | 30 | 0 | **270** |
| **O103** | 07/10 | Nam | Organic | C03 | new | 150 | 0 | 0 | **150** |
| **O104** | 10/10 | Nam | Paid | C04 | new | 400 | 40 | 0 | **360** |
| **O105** | 14/10 | Bắc | Organic | C02 | returning | 250 | 25 | 0 | **225** |
| **O106** | 18/10 | Bắc | Paid | C05 | new | 500 | 50 | 0 | **450** |
| **O107** | 22/10 | Nam | Organic | C03 | returning | 200 | 0 | 0 | **200** |
| **O108** | 27/10 | Nam | Paid | C06 | new | 350 | 35 | 70 | **245** |
| **Tổng** | — | — | — | **6 khách** | — | **2.350** | **200** | **70** | **2.080** |

Ví dụ, O108 có net **350−35−70=245**. Tổng đơn tháng 10 **8**; khách duy nhất **C01 đến C06** là **6** vì C02 và C03 mỗi người xuất hiện hai lần. Một đơn trả một phần vẫn được tính một lần vào **order count**, không cộng khoản refund thành một “đơn âm” để làm lệch AOV.

## 6. Bảng nguồn tháng 11/2026

| Order | Ngày | Vùng | Kênh | Khách | Segment tại đơn | Gross | Discount | Refund | **Net** |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| **O201** | 02/11 | Bắc | Organic | C07 | new | 220 | 20 | 0 | **200** |
| **O202** | 05/11 | Bắc | Paid | C02 | returning | 330 | 30 | 0 | **300** |
| **O203** | 08/11 | Nam | Organic | C08 | new | 180 | 0 | 0 | **180** |
| **O204** | 11/11 | Nam | Paid | C09 | new | 420 | 40 | 0 | **380** |
| **O205** | 15/11 | Bắc | Organic | C01 | returning | 280 | 30 | 0 | **250** |
| **O206** | 20/11 | Bắc | Paid | C10 | new | 550 | 50 | 0 | **500** |
| **O207** | 24/11 | Nam | Organic | C03 | returning | 240 | 0 | 0 | **240** |
| **O208** | 28/11 | Nam | Paid | C06 | returning | 390 | 40 | 100 | **250** |
| **Tổng** | — | — | — | **8 khách** | — | **2.610** | **210** | **100** | **2.300** |

O208 có net **390−40−100=250**. Trong tháng 11, các khách mới theo **đơn đầu tiên trong lịch sử** là C07, C08, C09, C10; C02/C01/C03/C06 quay lại từ tháng 10. Tổng **8 đơn**, và mỗi khách xuất hiện một lần trong tháng nên **8 khách duy nhất**.

## 7. Đối soát toàn kỳ và từng tháng

| Thước đo | Tháng 10 | Tháng 11 | Cả hai tháng |
| --- | ---: | ---: | ---: |
| **Gross** (nghìn VND) | **2.350** | **2.610** | **4.960** |
| **Discount** | **200** | **210** | **410** |
| **Refund** | **70** | **100** | **170** |
| **Net** | **2.080** | **2.300** | **4.380** |
| **Orders** | **8** | **8** | **16** |
| **Distinct customers** | **6** | **8** | **10, không phải 14** |
| **AOV** (nghìn VND/đơn) | **260** | **287,5** | **273,75** |

\[
\mathrm{Net}_{\mathrm{all}}=4960-410-170
=\boxed{4380\ \text{nghìn VND}}.
\]

\[
\mathrm{MoM}_{\mathrm{Nov}}
=\frac{2300-2080}{2080}
\approx\boxed{10{,}58\%}.
\]

**Net** và **Orders** là chỉ số **cộng được theo các partition không chồng nhau** ở grain đơn hàng. **Distinct customers** không cộng được theo tháng, bởi C01/C02/C03/C06 xuất hiện ở cả hai tháng; \(|C_{\mathrm{Oct}}\cup C_{\mathrm{Nov}}|=10\), dù \(6+8=14\). **AOV** cũng không cộng/trung bình thiếu trọng số; phải tính tổng net/tổng orders ở phạm vi đang xem.

## 8. Hợp đồng chỉ số: một tên chỉ một phép tính

| KPI | Định nghĩa tại filter context \(S\) | Cảnh báo khi drill/filter |
| --- | --- | --- |
| **Gross revenue** | \(\sum_{i\in S}\mathrm{gross}_i\). | Đơn vị tiền thống nhất, đủ status. |
| **Net revenue as-of** | \(\sum_{i\in S}(\mathrm{gross}_i-\mathrm{discount}_i-\mathrm{refund}_i)\). | Cần ghi snapshot và refund allocation rule. |
| **Eligible orders** | `COUNT(DISTINCT order_id)` trong \(S\). | Một order duy nhất ở grain nguồn, không đếm rows sau join. |
| **Distinct customers** | `COUNT(DISTINCT customer_id)` trong \(S\). | Tính lại ở phạm vi chọn, không cộng tháng/kênh. |
| **AOV** | \(\mathrm{Net}(S)/\mathrm{Orders}(S)\). | Không trung bình AOV các nhóm nếu không trọng số. |
| **Conversion rate** | \(\mathrm{EligibleOrders}(S)/\mathrm{EligibleSessions}(S)\). | Hai nguồn phải có **scope/time/attribution tương thích**. |
| **Contribution share** | \(\mathrm{Net}(\text{child})/\mathrm{Net}(\text{denominator context})\). | Tên metric phải chỉ rõ denominator: parent/selected/all. |

Khi mẫu số **0 hoặc không xác định**, hiển thị **N/A + lý do**; không tự ghi **0%**. Đặc biệt, nếu phân khúc chỉ có ở order fact mà session fact không có nhãn tương ứng thì **conversion rate theo phân khúc chưa xác định** — không được dùng sessions toàn bộ làm mẫu số mà gắn tên “CVR khách quay lại”.

## 9. Filter context như một hợp đồng logic

Ký hiệu:

- \(A(u)\): tập record mà người dùng \(u\) **được phép xem** theo security policy.
- \(G\): **global filters** từ trang (thời gian, region, channel...).
- \(L_v\): **local filters** của một visualization \(v\).
- \(X_v\): cross-filter từ các tương tác được liên kết với visualization \(v\).
- \(D_v\): điều kiện do đường dẫn drill-down của visualization \(v\).

Tập record đủ điều kiện cho biểu đồ \(v\):

\[
\boxed{S_v=A(u)\cap G\cap L_v\cap X_v\cap D_v}.
\]

Đây là **mô hình tư duy**, không quy định một engine bắt buộc. Các thành phần phải được **diễn giải thành truy vấn có điều kiện và quyền truy cập thật**, không chỉ thay đổi nhãn trên giao diện. **Không cho phép nút “Clear all filters” gỡ bỏ \(A(u)\)**.

Một filter có thể làm tập dữ liệu nhỏ đi, nhưng **giá trị AOV, CVR hoặc phần trăm** có thể tăng hay giảm vì mẫu số và cơ cấu nhóm thay đổi. Không dùng tính đơn điệu của SUM để suy tính đơn điệu của mọi KPI.

## 10. Phạm vi filter: toàn trang, từng biểu đồ và liên kết

| Lớp | Ví dụ | Hành vi kỳ vọng |
| --- | --- | --- |
| **Global date** | Tháng 11/2026. | Mọi KPI và biểu đồ có thời gian tương thích đều ở tháng 11. |
| **Global region** | Bắc. | Các thành phần “theo đơn” giảm còn dữ liệu vùng Bắc; không đổi RLS. |
| **Global channel** | Paid. | Chọn các đơn/kỳ session phù hợp kênh Paid theo contract. |
| **Local visualization filter** | Biểu đồ Top 5 sản phẩm. | Chỉ ảnh hưởng chính biểu đồ đó; KPI tổng không được tự đổi nếu không có quy tắc. |
| **Cross-filter** | Click cột Paid trong chart kênh. | Ảnh hưởng các KPI/charts **được liên kết rõ**, UI đánh dấu selection. |
| **Drill context** | Tháng 11 → Bắc → Paid. | Giữ điều kiện tổ tiên, thay cấp group by, có breadcrumb. |
| **Security scope** | User chỉ được xem vùng Nam. | Áp dụng ở truy vấn/API; không thể bị client filter ghi đè. |

Nếu một biểu đồ cố ý bỏ global channel filter (ví dụ **benchmark all channels**), phải gắn nhãn **“Không áp dụng bộ lọc kênh”**. Hai KPI cùng tên “Doanh thu” nhưng filter scope khác nhau sẽ gây hiểu nhầm; nên đổi tên metric hoặc giải thích chính xác.

## 11. AND, OR và trạng thái filter nhiều lựa chọn

Đề xuất chuẩn nhất quán:

- **Giữa các chiều**: **AND**, ví dụ `month=Nov AND region=Bắc AND channel=Paid`.
- **Trong cùng một chiều multi-select**: **OR**, ví dụ `region IN ('Bắc','Nam')`.
- **All**: không hạn chế chiều đó **trong phạm vi người dùng được phép**.
- **None**: lựa chọn rỗng có chủ đích; hoặc không cho áp dụng, hoặc trả **empty state**, không bí mật coi là All.
- **Unknown/NULL**: một giá trị riêng cần cho phép chọn, không tự biến thành “không dữ liệu”.
- **Exclude**: điều kiện loại trừ phải có nhãn riêng; không nhầm với không chọn.

Ví dụ: chọn **Nov**, **Bắc**, **Paid** cho đúng **O202=300** và **O206=500** ⇒ **2 đơn, net 800 nghìn VND, 2 khách**, AOV **400 nghìn VND/đơn**.

Một filter ngầm khác trong chart là “only current quarter” có thể làm kết quả không khớp. Thiết kế nên cho phép xem **“Active filters”** đầy đủ, kể cả các điều kiện ẩn do URL/drill/saved view.

## 12. Giá trị mặc định, reset và trạng thái dùng chung

Trước khi dựng dashboard, xác định:

1. **Default date range**: tháng đã chốt hay kỳ gần nhất đủ maturity?
2. **Default “All”**: mọi vùng/kênh **trong quyền truy cập**, không phải mọi dữ liệu hệ thống.
3. **Reset all**: về mặc định của dashboard, không xóa security scope.
4. **Reset drill**: quay lại cấp cha, giữ global filters; tách khỏi reset all.
5. **Selected filter chips**: hiển thị đơn vị, giá trị và số điều kiện, có thể bỏ từng chip.
6. **Share link**: lưu `time_range`, filters, hierarchy level, snapshot version nhưng **không được cấp thêm quyền**.
7. **Browser back/forward**: khôi phục đúng state đã thể hiện trước đó nếu sản phẩm hỗ trợ.
8. **Refresh**: dữ liệu có thể thay đổi nếu snapshot mới; phải hiện **last updated/as-of**.

**Không có kết quả** phải ghi “0 đơn phù hợp bộ lọc” hoặc lý do “chưa đủ dữ liệu”, không hiển thị một KPI cũ như số mới và không biến lỗi fetch thành 0.

## 13. Cross-filter không phải click nào cũng ảnh hưởng toàn trang

Khi người xem nhấp một cột trong biểu đồ channel:

- Chọn **Paid** ⇒ các biểu đồ liên kết nhận `channel=Paid`.
- Nhấp lại Paid ⇒ có thể bỏ selection (toggle) nếu đã thiết kế như vậy.
- Chọn thêm Organic ⇒ nếu multi-select, `channel IN (Paid,Organic)`, không phải `Paid AND Organic`.
- Nếu có cả **global channel=Organic** và **cross-filter Paid**, cần quy tắc ưu tiên minh bạch: hoặc **giao tập sẽ rỗng**, hoặc **click cập nhật chính filter đang tồn tại**; **không** âm thầm hiển thị Paid trong chart nhưng lấy dữ liệu Organic trong KPI.
- Biểu đồ nguồn có thể giữ highlight cho phần được chọn và vẫn cho thấy toàn trục kênh; các biểu đồ đích thường áp filter. Sự khác biệt phải có quy tắc UX.

Thiết kế **bản đồ ảnh hưởng filter**:

| Tương tác | KPI Net | Chart Region | Chart Channel | Order table |
| --- | --- | --- | --- | --- |
| Global tháng | Áp dụng | Áp dụng | Áp dụng | Áp dụng |
| Global vùng | Áp dụng | Áp dụng/giữ context | Áp dụng | Áp dụng |
| Click channel Paid | Áp dụng | Áp dụng | Chart nguồn highlight | Áp dụng |
| Local Top N | Không | Không | Chỉ chart nếu cấu hình | Không |
| Drill sang order | Giữ context | Giữ context | Giữ context | Danh sách chi tiết |

Nhờ vậy người dùng không cần thử mò xem KPI nào thay đổi sau click. Phạm vi chọn/hủy chọn phải được kiểm thử cả với keyboard và thiết bị di động.

## 14. Time filter phải nhất quán với event time

Đề xuất dùng khoảng **nửa mở**:

\[
\boxed{[t_{\mathrm{start}},t_{\mathrm{end}})}.
\]

Tháng 11 tại `Asia/Ho_Chi_Minh` là `[2026-11-01 00:00+07, 2026-12-01 00:00+07)`. SQL nên lọc timestamp gốc với hai ranh giới được quy đổi đúng timezone, không so `DATE(order_utc)` với ngày địa phương rồi bỏ mất các sự kiện sát nửa đêm.

Các lựa chọn thông dụng:

- **Calendar month** theo múi giờ nghiệp vụ.
- **Rolling 30 days** (không đồng nghĩa “tháng này”).
- **Previous complete month** để tránh một tháng còn thiếu dữ liệu.
- **Month-over-month** với hai tháng đầy đủ, cùng định nghĩa metric và snapshot comparable.
- **Cohort period** theo ngày lần đầu của khách, khác ngày phát sinh đơn đang báo cáo.

Khi so tháng 10/11, cần xác nhận **cả hai có trạng thái dữ liệu tương đương**. Snapshot khác nhau có thể dẫn tới thay đổi do backfill/refunds thay vì tăng trưởng nhu cầu.

## 15. As-of, late refunds và thay đổi số lịch sử

Fixture đã chốt **`data_as_of=10/12/2026 08:00+07`**. Hai đơn có refund:

- O108 tháng 10: refund **70 nghìn VND**.
- O208 tháng 11: refund **100 nghìn VND**.

KPI **“Net revenue by order month, as-of 10/12”** là tổng doanh thu sau các khoản refund đã biết tại snapshot, được gắn về **tháng của đơn**. Nếu 12/12 có một refund mới thuộc O108, số net tháng 10 trong dashboard snapshot mới **có thể giảm**. Đó là **restatement theo định nghĩa phân tích**, không phải báo cáo sổ cái kế toán tháng 10 nhất định phải viết lại.

**Không** trộn KPI “gross theo order date”, “refund theo posting date” rồi gọi tổng là “net theo order date” nếu chưa phân bổ rõ. Cần ghi `reporting_basis`, `order_date`/`refund_posted_at`, trạng thái hoàn tiền, `source_watermark`, as-of và version dữ liệu.

## 16. Phân biệt chỉ số cộng được, không cộng được và tỉ lệ

| Loại | Ví dụ | Cách aggregate đúng |
| --- | --- | --- |
| **Additive** | Net tiền ở grain đơn hàng, số đơn nếu partition không giao. | `SUM` trên fact đủ điều kiện; kiểm tra không nhân dòng. |
| **Non-additive** | Khách duy nhất, distinct account, active users. | `COUNT(DISTINCT key)` **sau khi áp filter** ở cấp yêu cầu. |
| **Ratio** | AOV, CVR, refund rate. | Tính **tử số và mẫu số riêng rồi chia**, không cộng hoặc trung bình tỉ lệ tùy tiện. |
| **Semi-additive** | Số dư tồn kho/backlog cuối ngày. | Tổng theo nhóm tại **một mốc thời gian**, không SUM tồn kho các ngày. |
| **Percent-of-parent** | Paid chiếm bao nhiêu net của Bắc? | Child net / **parent net** đã định nghĩa, không đổi mẫu số ngầm. |

**Nguyên tắc chấp nhận**: khi drill từ tổng đến các nhóm **rời nhau và bao phủ đầy đủ**, tổng Net cấp con phải bằng Net cấp cha; nhưng **không áp dụng quy tắc cộng subtotal cho distinct customer hoặc AOV**.

## 17. Khách duy nhất: cộng hai tháng sai vì khách quay lại

Từ bảng nguồn:

- Tháng 10 có khách **C01,C02,C03,C04,C05,C06** ⇒ **6**.
- Tháng 11 có khách **C07,C02,C08,C09,C01,C10,C03,C06** ⇒ **8**.
- Giao của hai tập là **C01,C02,C03,C06** ⇒ **4**.

Theo công thức cộng trừ tập hợp:

\[
|\mathrm{Oct}\cup\mathrm{Nov}|=6+8-4=\boxed{10}.
\]

Nếu một dashboard hiển thị “Tổng 14 khách” khi chuyển từ tháng sang **All Oct–Nov**, nó đã **cộng distinct counts** thay vì query distinct trên toàn khoảng.

Ngay cả khi chỉ chia theo **kênh**, khách C02 có đơn Paid (O102/O202) và Organic (O105). Trong toàn kỳ, **Organic có 5 khách duy nhất**, **Paid có 6**, nhưng cả hai kênh gộp lại chỉ có **10**, **không phải 11**. Có thể chọn chính sách “mỗi khách một primary channel” để có phân hoạch, nhưng phải khai báo rõ và không tự thay đổi `order_channel` nguyên gốc.

## 18. AOV và tỉ lệ không lấy trung bình tùy tiện

AOV tháng 10:

\[
\mathrm{AOV}_{\mathrm{Oct}}=\frac{2080}{8}
=\boxed{260\ \text{nghìn VND/đơn}}.
\]

AOV tháng 11:

\[
\mathrm{AOV}_{\mathrm{Nov}}=\frac{2300}{8}
=\boxed{287{,}5\ \text{nghìn VND/đơn}}.
\]

Cả kỳ:

\[
\mathrm{AOV}_{\mathrm{all}}=\frac{4380}{16}
=\boxed{273{,}75\ \text{nghìn VND/đơn}}.
\]

Ở fixture, trung bình đơn giản AOV hai tháng tình cờ cũng là **273,75** vì **mỗi tháng đúng 8 đơn**; **đừng suy đây là quy tắc tổng quát**. Nếu tháng 10 có 8 đơn còn tháng 11 có 80, phải dùng \(\sum\mathrm{Net}/\sum\mathrm{Orders}\), không lấy trung bình hai AOV.

Khi filter **Nov + Bắc**, net **1.250**, orders **4** ⇒ AOV **312,5**. Drill Paid trong context đó, net **800**, orders **2** ⇒ AOV **400**. Số AOV tăng không có nghĩa mọi đơn Paid lớn hơn mọi đơn Organic hoặc Paid gây ra doanh thu lớn hơn; đó là **tỉ lệ mô tả trong phạm vi đã chọn**.

## 19. Conversion rate: cùng phạm vi cho cả tử số và mẫu số

Để minh họa một KPI đa nguồn, giả sử bảng `eligible_sessions` đã chốt có **số session hợp lệ** theo đúng `month × region × channel`, cùng timezone, phân loại kênh và phạm vi dịch vụ S. Đây là **nguồn độc lập với bảng đơn hàng**, không cộng sessions vào số order. Với fixture, quy ước minh họa mỗi completed order gắn đúng một eligible session trong cùng ô nhóm, nên phép chia `orders/sessions` là CVR theo session của case study.

| Tháng | Vùng | Channel | Eligible sessions | Completed orders | CVR |
| --- | --- | --- | ---: | ---: | ---: |
| **10/2026** | Bắc | Organic | 200 | 2 | **1,00%** |
| **10/2026** | Bắc | Paid | 400 | 2 | **0,50%** |
| **10/2026** | Nam | Organic | 150 | 2 | **1,33%** |
| **10/2026** | Nam | Paid | 300 | 2 | **0,67%** |
| **11/2026** | Bắc | Organic | 250 | 2 | **0,80%** |
| **11/2026** | Bắc | Paid | 500 | 2 | **0,40%** |
| **11/2026** | Nam | Organic | 200 | 2 | **1,00%** |
| **11/2026** | Nam | Paid | 350 | 2 | **0,57%** |

\[
\mathrm{CVR}_{\mathrm{Oct}}=\frac{8}{1050}\approx\boxed{0{,}7619\%},
\qquad
\mathrm{CVR}_{\mathrm{Nov}}=\frac{8}{1300}\approx\boxed{0{,}6154\%}.
\]

\[
\mathrm{CVR}_{\mathrm{Oct+Nov}}
=\frac{16}{2350}\approx\boxed{0{,}6809\%}.
\]

**Không lấy trung bình hai tỷ lệ 0,7619% và 0,6154%** làm CVR toàn kỳ; lượng sessions mỗi tháng khác nhau. Khi lọc **Nov + Bắc + Paid**, tử số 2 đơn và mẫu số 500 sessions ⇒ **0,40%**. Khi lọc `segment_at_order=returning`, nguồn sessions **chưa có segment ở mốc session**, nên CVR phân khúc phải hiển thị **N/A**, không tự giữ mẫu số 1.300 của toàn tháng.

## 20. Thiết kế drill hierarchy đúng grain và đúng câu hỏi

Ví dụ đường dẫn chính:

~~~text
Toàn kỳ (Oct+Nov, net = 4.380)
      │ chọn tháng Nov
      ▼
Tháng 11 (net = 2.300, 8 đơn)
      │ drill Region
      ├── Bắc (1.250, 4 đơn)
      │     │ drill Channel
      │     ├── Organic (450, 2 đơn)
      │     └── Paid (800, 2 đơn)
      │             │ drill-through
      │             ├── O202 (300)
      │             └── O206 (500)
      └── Nam (1.050, 4 đơn)
             ├── Organic (420, 2 đơn)
             └── Paid (630, 2 đơn)
~~~

Ở mỗi cấp, **giữ toàn bộ filters của cấp cha** và đổi `GROUP BY` hoặc phạm vi record, không tự bỏ tháng/vùng khi đi xuống kênh. Breadcrumb nên cho thấy **`Oct–Nov › Nov › Bắc › Paid`**, và cho phép bấm **Bắc** để xem lại cả hai kênh trong tháng 11, không reset mọi thứ.

Không phải mọi chiều đều tạo hierarchy: `new/returning` là một **lát cắt phân khúc** chứ không tự là cấp con “phân cấp địa lý”; có thể đặt như filter/cross-filter song song. Khi người dùng đổi sang phân khúc, phải ghi rõ đường drill được giữ hay reset theo quy tắc sản phẩm.

## 21. Một drill phải kiểm tra được bằng số học

**Drill từ Nov xuống vùng:**

\[
\mathrm{Net}_{\mathrm{Nov}}
=1250_{\mathrm{Bắc}}+1050_{\mathrm{Nam}}
=\boxed{2300}.
\]

**Drill tiếp trong Bắc:**

\[
\mathrm{Net}_{\mathrm{Nov,Bắc}}
=450_{\mathrm{Organic}}+800_{\mathrm{Paid}}
=\boxed{1250}.
\]

**Drill tới đơn Paid trong Bắc:**

\[
\mathrm{Net}_{\mathrm{Nov,Bắc,Paid}}
=300_{\mathrm{O202}}+500_{\mathrm{O206}}
=\boxed{800}.
\]

Đối soát `orders`: tháng 11 có **8**, Bắc có **4**, Bắc Paid có **2**. Đối soát `customer_id`: nhóm Bắc Paid có **C02/C10 ⇒ 2 khách**. Nếu một cấp drill tăng net từ 800 thành 1.100 khi không thay filter, cần nghi **join fanout, segment overlap, thiếu điều kiện cha hoặc snapshot lệch**.

## 22. Drill-through: vào chi tiết nhưng không lộ dữ liệu vượt quyền

Khi người xem nhấp Paid ở Bắc tháng 11, trang đơn hàng nhận:

```text
time_range: [2026-11-01T00:00+07, 2026-12-01T00:00+07)
region: Bắc
channel: Paid
dataset_issue: orders_asof_20261210_0800
expected_order_ids: O202, O206
expected_orders: 2
expected_net_thousand_vnd: 800
```

**Đường dẫn chia sẻ phải mã hóa filter state an toàn**, không chứa token truy cập, raw SQL, dữ liệu cá nhân hay khóa bí mật. Backend **tự kiểm quyền** và lọc lại theo resource authorization; không tin tham số `region=Bắc` chỉ vì client đã gửi. Người không có quyền xem `order_id` chi tiết có thể được xem một tổng hợp phù hợp nhưng **không được drill-through đến danh sách ID**.

Trang chi tiết nên hiển thị `as-of`, `filter chips`, số record và cách quay lại đúng vị trí dashboard. Nếu tab detail có filter local khác, ghi rõ để không làm người xem hiểu rằng các số ở hai trang bắt buộc luôn giống nhau.

## 23. Định nghĩa phân khúc: tại đơn, tại khách hay tại kỳ?

“Khách mới” có nhiều nghĩa **khác nhau**:

| Phân khúc | Khóa và thời điểm định nghĩa | Khi lọc Nov sẽ ra sao? |
| --- | --- | --- |
| **New at order** | Đơn đầu tiên đủ điều kiện trong **toàn lịch sử trước và bao gồm đơn đó**. | Chỉ O201/O203/O204/O206 thuộc `new`. |
| **Returning at order** | Khách đã có một đơn đủ điều kiện **trước** đơn đang xem. | O202/O205/O207/O208 là `returning`. |
| **New customer cohort Oct** | Khách có **first_order_month=Oct**. | Có thể có đơn Nov của C01/C02/C03/C06; **không** gắn là “new Nov”. |
| **Active this month** | Khách có ít nhất một hoạt động đủ điều kiện **trong tháng chọn**. | Khác `returning` và phụ thuộc định nghĩa activity. |
| **RFM high value as-of** | Tính từ lịch sử đến **mốc cố định** được chỉ rõ. | Có thể đổi khi as-of đổi; không tự là thuộc tính vĩnh viễn. |

Trong fixture, `segment_at_order` **đã được tính ở bước modeling trên lịch sử đầy đủ**. Filter thời gian Nov chỉ **chọn các đơn Nov**, không tái tính first purchase từ những đơn còn lại sau filter. Nếu tái tính như thế, C01/C02/C03/C06 có thể bị gắn sai thành “new” vì đơn tháng 10 đã bị ẩn.

## 24. Phân khúc nhất quán: bảng đối soát đơn mới/quay lại

| Tháng | Segment tại đơn | Số đơn | Net (nghìn VND) | Ý nghĩa |
| --- | --- | ---: | ---: | --- |
| **10/2026** | `new` | **6** | **1.655** | Sáu đơn đầu tiên của C01–C06. |
| **10/2026** | `returning` | **2** | **425** | O105 của C02 và O107 của C03. |
| **11/2026** | `new` | **4** | **1.260** | C07–C10 phát sinh đơn đầu tiên. |
| **11/2026** | `returning` | **4** | **1.040** | C02/C01/C03/C06 đã có lịch sử. |
| **Cả kỳ** | `new` | **10** | **2.915** | Đúng một đơn `new` cho mỗi khách trong fixture. |
| **Cả kỳ** | `returning` | **6** | **1.465** | Sáu đơn có ít nhất một đơn đủ điều kiện trước đó. |

Đối soát:

\[
1655+425=\boxed{2080},
\qquad
1260+1040=\boxed{2300},
\qquad
2915+1465=\boxed{4380}.
\]

Segment này phân loại **đơn**, không phân hoạch khách hàng trong một khoảng thời gian: khách C02 có cả một đơn `new` (O102) và các đơn `returning` (O105/O202), vì thế **khách duy nhất theo hai segment cộng lại có thể lớn hơn khách duy nhất cả kỳ**. Nếu kinh doanh muốn “mỗi khách được gắn đúng một lifecycle segment trong dashboard”, phải chọn **một mốc as-of duy nhất** và quy tắc ưu tiên, không tái sử dụng `segment_at_order` như thể đó là thuộc tính bất biến của khách.

## 25. Segment động: khi nào nhãn phải thay đổi?

Phân khúc có thể được định nghĩa theo:

1. **Tại event (`as_of_order`)**: phân loại dựa vào lịch sử đến thời điểm đơn; phù hợp phân tích hành vi theo từng đơn.
2. **Tại cuối kỳ (`as_of_period_end`)**: khách có nhiều đơn trong kỳ có thể được xem là returning khi chốt kỳ; không dùng để mô tả chính xác trạng thái tại từng đơn trước đó.
3. **Tại ngày xem dashboard (`as_of_dashboard`)**: RFM hay high-value segment thay đổi theo dữ liệu mới; cần version/filter thời gian rõ.
4. **Cohort cố định**: first order month được xác định từ lịch sử và **không đổi vì người xem chọn tháng khác** (trừ correction nguồn).
5. **Segment dựa trên filter selection**: chẳng hạn “top 20% doanh thu của vùng đang chọn” — nếu thay vùng thì **ngưỡng và thành viên đều thay**, bắt buộc báo là “dynamic within selection”.

Không dùng cùng nhãn “VIP” cho cả **lifetime high value** và **top 20% trong tháng đang hiển thị** nếu không giải thích mốc thời gian/tập chuẩn. Điều này đặc biệt quan trọng khi share đường dẫn dashboard: hai người có quyền xem khác nhau không nhất thiết có cùng tập đối tượng để xếp hạng.

## 26. Percent-of-total: chọn mẫu số trước khi hiển thị %

Trong đường drill tháng 11 → Bắc → Paid, net của con là **800**. Có ít nhất ba tỉ lệ khác nhau:

\[
\mathrm{ShareOfParent}=\frac{800}{1250}
=\boxed{64\%}.
\]

\[
\mathrm{ShareOfNovember}=\frac{800}{2300}
\approx\boxed{34{,}78\%}.
\]

\[
\mathrm{ShareOfBothMonths}=\frac{800}{4380}
\approx\boxed{18{,}26\%}.
\]

Tất cả đều **đúng về toán**, nhưng trả lời câu hỏi khác nhau. Nếu chart hiển thị **“Paid chiếm 64% của Bắc”**, mẫu số cần là net Bắc trong **tháng 11** sau global date filter, trước khi áp Paid; không dùng net Paid chia chính Paid ⇒ 100% trừ khi người xem yêu cầu **share of selected**.

Đặt tên metric/tooltip: `Paid % within Nov/Bắc`, `Paid % of Nov`, `Paid % of Oct–Nov`. Khi cross-filter tác động tới mẫu số, hiển thị chip “Percentage denominator: parent”, hoặc cho một tùy chọn explicit. **Không đổi ngầm từ `% of parent` sang `% of total` khi đi sâu**.

## 27. Tránh JOIN fanout khi drill xuống dòng hàng

Các bảng thường có quan hệ:

~~~text
customer_dim (1) ── (n) orders (1) ── (n) order_items
                                   │
                                   └── (n) payment/refund events
~~~

Nếu JOIN `orders` với `order_items`, một đơn nhiều dòng sẽ bị **lặp cột order-level net**. Ví dụ vi mô **chỉ lấy hai đơn đã có trong fixture**, không phải toàn bộ 16 đơn:

| Đơn | Net ở header (nghìn VND) | Dòng hàng sau phân bổ | Net ở dòng |
| --- | ---: | --- | ---: |
| O201 | **200** | A | **110** |
| O201 | **200** | B | **90** |
| O202 | **300** | A | **180** |
| O202 | **300** | B | **120** |

Hai đơn có net đúng **200+300=500**. Nếu `JOIN order_items` rồi `SUM(orders.net)` sẽ cho **200+200+300+300=1.000** sai **gấp hai**. Để drill theo loại sản phẩm, chỉ `SUM(line_net)` sau khi **đã phân bổ đầy đủ discount/refund** và đối soát:

\[
110+90+180+120=\boxed{500}.
\]

Trong hai đơn minh họa, category A có **290**, B có **210**. **Không được đem 500 này làm total category của toàn bộ 16 đơn**, vì minh họa line items không bao phủ 14 đơn còn lại. Nếu một đơn chứa nhiều category, **distinct orders theo category** cũng có thể đếm đơn lặp ở hai category; không cộng các count đó như thể các category là partition của order.

## 28. Mô hình dữ liệu tránh nhiều đường lọc mơ hồ

Thiết kế logic khuyến nghị:

- `dim_date` theo ngày địa phương và calendar nghiệp vụ.
- `dim_region` có mapping và version theo đơn.
- `dim_channel` cho phân loại kênh đã chốt, không join many-to-many credit trực tiếp.
- `dim_customer` cho danh tính được phép xử lý; định nghĩa stable ID và deletion policy.
- `fact_orders` **một dòng/order**, gồm region/channel/segment_at_order, gross/discount/refund/net.
- `fact_order_items` **một dòng/order_item**, dùng line-level metrics; không SUM header qua bảng này.
- `fact_sessions` theo session hoặc aggregate `month×region×channel`, với attribution tương thích.
- `fact_refunds` theo refund event có posting time; cần **as-of aggregation** trước khi gắn về order trong dashboard net theo order date.

Khi tạo quan hệ BI, ưu tiên **star schema hoặc semantic layer quản lý cardinality**. Tránh đường filter hai chiều tùy tiện giữa nhiều fact tables, vì có thể tạo **ambiguous filter paths**, nhân bản session/order hoặc khiến segment của đơn hàng lọc sang session mà không có định nghĩa tương ứng.

## 29. Security: filter giao diện không phải quyền truy cập

Một dashboard nhiều người dùng có thể cho người quản lý vùng Bắc thấy Bắc, người quản lý Nam thấy Nam. Điều kiện `allowed_region` phải thực thi **ở backend/warehouse với user identity đã xác thực**:

- **RLS/ABAC** được kiểm tra trước hoặc cùng lúc query, không phụ thuộc việc dropdown có hiển thị vùng bị cấm.
- Link share `?region=Bắc` **không làm mở quyền Bắc** cho người chỉ được xem Nam.
- `Clear all`, `drill-through`, `Export CSV`, `API download` phải giữ policy.
- Có thể ẩn `customer_id` khỏi bảng chi tiết cho vai trò chỉ được xem số tổng.
- Đặt **minimum reporting group size** hoặc masking nếu nhóm quá nhỏ và dữ liệu có thể suy ra thông tin cá nhân.
- Cache phải **key theo permission scope và dataset version**, tránh trả nhầm kết quả người dùng trước.

**Không** tin điều kiện `authorized_regions` do client tự gửi. Các ví dụ pandas sau có tham số phạm vi quyền chỉ để mô tả **semantic requirement**; production bắt buộc có enforcement đáng tin phía server.

## 30. Thiết kế UX: biết mình đang xem cái gì

Một layout có thể gồm:

1. **Header:** tên dashboard, metric basis, last updated, timezone và snapshot/as-of.
2. **Filter bar:** khoảng thời gian, vùng, kênh, phân khúc, trạng thái đơn, chips đang chọn.
3. **KPI strip:** net, orders, customers, AOV, CVR (N/A nếu denominator không tương thích).
4. **Chart theo cấp drill:** tháng → vùng → kênh, highlight lựa chọn hiện tại.
5. **Breadcrumb:** cho phép quay cấp cha mà không reset global date.
6. **Bảng chi tiết:** order IDs có phân quyền, raw amounts, link chứng cứ.
7. **Metric dictionary/tooltips:** định nghĩa numerator/denominator, filter scopes, giờ data freshness.
8. **Empty/error states:** phân biệt `no matching records`, `data still loading`, `partial data`, `access denied`.

Trên mobile, chỉ dùng màu sắc để nhận biết “đang chọn” là chưa đủ; nên có text/chips và trạng thái focus rõ. Keyboard/assistive technology cần điều khiển filter, đọc tên series và truy cập breadcrumb. Với tỷ lệ, tooltip nên nêu **phân số gốc** (ví dụ `2 orders / 500 sessions`) bên cạnh `0,40%`.

## 31. Hiệu năng và tính đúng phải cùng được kiểm soát

Dashboard có thể có nhiều người cùng lọc và drill; các kỹ thuật tăng tốc:

- Materialize metric aggregates ở grain phù hợp **nhưng không làm mất distinct key** nếu cần tái tính khách duy nhất theo chiều khác.
- Pre-aggregate net/orders cho các partition đã định, còn `COUNT(DISTINCT customer_id)` nên dùng nguồn đủ key hoặc distinct-sketch có **nhãn approximate**.
- Dùng **query parameters** và cache theo **filter state chuẩn hóa, permission scope, metric version, as-of**.
- Chỉ tải detail khi user drill-through; paginate và áp backend authorization.
- Với các chart tương quan, dùng **một data snapshot** để tránh KPI đã cập nhật còn chart chưa cập nhật.
- Cài **query guardrails** về filter combinations quá rộng và giới hạn danh sách ID export.
- Precompute segment `as_of_order` có lịch sử đầy đủ, tránh recompute toàn hành vi khách trên mỗi click.

Một cache nhanh nhưng trả số từ snapshot cũ là **không đúng** nếu tiêu đề đang nói “dữ liệu mới nhất”. Phải cho biết refresh timestamp và có cơ chế invalidation khi refund/late events làm restate số lịch sử.

## 32. Acceptance criteria: các bất biến cần giữ

Các bài kiểm thử cốt lõi khi phát hành:

| ID | Hành vi/điều kiện | Kỳ vọng theo fixture |
| --- | --- | --- |
| **T01** | All Oct–Nov | **16 orders, 10 customers, net 4.380**. |
| **T02** | Chọn riêng tháng 10 | **8 orders, 6 customers, net 2.080**. |
| **T03** | Chọn riêng tháng 11 | **8 orders, 8 customers, net 2.300**. |
| **T04** | Nov + Bắc | **4 orders, net 1.250**, AOV **312,5**. |
| **T05** | Nov + Bắc + Paid | **2 orders, net 800**, AOV **400**, customer IDs C02/C10. |
| **T06** | Drill 11 → Bắc → Paid | Child sums **450+800=1.250**, detail **300+500=800**. |
| **T07** | All months distinct customers | **10**, không phải **6+8=14**. |
| **T08** | Channel unique customers cả kỳ | Organic **5**, Paid **6**, union **10**, không phải **11**. |
| **T09** | Filter Nov + returning | **4 orders, net 1.040**; không tái gắn nhãn dựa trên chỉ Nov. |
| **T10** | Filter Nov + new | **4 orders, net 1.260**. |
| **T11** | CVR Nov | **8 / 1.300 ≈ 0,6154%**. |
| **T12** | CVR Nov + Bắc + Paid | **2 / 500 = 0,40%**. |
| **T13** | CVR Nov + returning | **N/A**, vì nguồn sessions không có cùng segment. |
| **T14** | Percent-of-parent Nov/Bắc/Paid | **800/1.250 = 64%**, không phải 800/2.300. |
| **T15** | Filter không có record | Net=0, orders=0, customers=0; **AOV=N/A**, không dùng KPI cũ. |
| **T16** | Reset drill | Quay về Bắc trong Nov, **giữ global filters**, bảo vệ RLS. |
| **T17** | Người không có quyền Bắc mở link drill Bắc | **Không có truy cập** vào dữ liệu Bắc, kể cả export. |
| **T18** | Bảng items O201/O202 | `SUM(line_net)=500`, không SUM lặp header=1.000. |
| **T19** | Snapshot refund đổi | As-of và version thay đổi rõ; không trộn chart snapshot mới với KPI cũ. |
| **T20** | Filter segment + session CVR | Không tự áp segment của orders vào sessions thiếu cùng logic. |

Chú ý: kiểm tra chỉ **Net aggregate** có thể PASS dù khách duy nhất/cỡ mẫu CVR sai; phải có regression assertions theo **từng kiểu metric**.

## 33. SQL: bộ lọc có tham số, không thay đổi nghĩa KPI

Giả sử bảng `orders_canonical_snapshot` đã có **một hàng/order** của snapshot `orders_asof_20261210_0800`, với `order_time_utc`, `region`, `channel`, `segment_at_order`, `customer_id`, `gross_vnd`, `discount_vnd`, `refund_vnd`, `status`, `service_id`. `segment_at_order` đã được tính trên **lịch sử đủ dài**. Ví dụ PostgreSQL cho **Nov + Bắc + Paid**:

~~~sql
-- PostgreSQL: tham so va metric contract cho Nov/Bac/Paid.
-- Query nay CHUA thay the backend RLS/ABAC.
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS end_at,
        'Bắc'::text AS region_filter,
        'Paid'::text AS channel_filter,
        NULL::text AS segment_filter
),
scope_orders AS (
    SELECT o.*
    FROM orders_canonical_snapshot o
    CROSS JOIN params p
    WHERE o.snapshot_id = 'orders_asof_20261210_0800'
      AND o.service_id = 'S'
      AND o.status = 'COMPLETED'
      AND o.order_time_utc >= p.start_at
      AND o.order_time_utc < p.end_at
      AND (p.region_filter IS NULL
           OR o.region = p.region_filter)
      AND (p.channel_filter IS NULL
           OR o.channel = p.channel_filter)
      AND (p.segment_filter IS NULL
           OR o.segment_at_order = p.segment_filter)
)
SELECT
    COUNT(DISTINCT order_id) AS eligible_orders,
    COUNT(DISTINCT customer_id) AS distinct_customers,
    COALESCE(SUM(
        gross_vnd - discount_vnd - refund_vnd
    ), 0) AS net_vnd,
    SUM(gross_vnd - discount_vnd - refund_vnd)::numeric
      / NULLIF(COUNT(DISTINCT order_id), 0) AS aov_vnd
FROM scope_orders;
~~~

Kỳ vọng **2 orders, 2 customers, net=800.000 VND, AOV=400.000 VND**. `NULLIF` giữ AOV **NULL** khi không có đơn. **Không đưa raw filter strings vào SQL bằng cách nối chuỗi**, hãy bind tham số ở ứng dụng và giữ RLS có hiệu lực. Câu query dùng fact grain một đơn, nên `SUM` không bị nhân bản bởi dòng hàng.

## 34. SQL: drill nhiều cấp và không cộng distinct customer

`GROUPING SETS` cho phép tính khách duy nhất từ **các order rows trực tiếp ở từng cấp** thay vì cộng `distinct_customers` cấp con:

~~~sql
-- PostgreSQL: Nov 2026, all authorized regions/channels.
-- Grouping level is explicit for dashboards/breadcrumbs.
WITH scoped AS (
    SELECT
        DATE_TRUNC(
            'month',
            o.order_time_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS local_month,
        o.region, o.channel, o.order_id, o.customer_id,
        o.gross_vnd - o.discount_vnd - o.refund_vnd AS net_vnd
    FROM orders_canonical_snapshot o
    WHERE o.snapshot_id = 'orders_asof_20261210_0800'
      AND o.service_id = 'S'
      AND o.status = 'COMPLETED'
      AND o.order_time_utc >=
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND o.order_time_utc <
          TIMESTAMPTZ '2026-12-01 00:00:00+07'
)
SELECT
    local_month,
    CASE WHEN GROUPING(region) = 1 THEN '(all)'
         ELSE region END AS region,
    CASE WHEN GROUPING(channel) = 1 THEN '(all)'
         ELSE channel END AS channel,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(DISTINCT customer_id) AS customers,
    SUM(net_vnd) AS net_vnd
FROM scoped
GROUP BY GROUPING SETS (
    (local_month),
    (local_month, region),
    (local_month, region, channel)
)
ORDER BY local_month, GROUPING(region) DESC,
         region, GROUPING(channel) DESC, channel;
~~~

Ở cấp tháng 11 net **2.300.000**, ở cấp Bắc **1.250.000**, Bắc/Paid **800.000**. Distinct customers cấp tháng là **8** và các group chỉ là **phép tính riêng ở từng scope**. Trong production, đảm bảo quyền truy cập thực thi trước query; nếu chỉ được xem Nam, kết quả `(all)` phải đại diện **all authorized Nam**, không phải số liệu bị cấm đã đi qua CTE.

## 35. SQL: conversion rate phải join trên đúng grain

Giả sử `eligible_session_month_snapshot` có **một dòng/`snapshot_id × month × region × channel`**; kỳ này ghi tổng `eligible_sessions`. Không JOIN từng session với từng order rồi COUNT(*) vì hai bảng có grain khác nhau. Để giải thích tự chứa, query dùng tám hàng session aggregate **giả định**:

~~~sql
-- PostgreSQL: mock sessions at month x region x channel.
WITH sessions(local_month, region, channel, n_sessions) AS (
    VALUES
        (DATE '2026-10-01','Bắc','Organic',200::bigint),
        (DATE '2026-10-01','Bắc','Paid',400::bigint),
        (DATE '2026-10-01','Nam','Organic',150::bigint),
        (DATE '2026-10-01','Nam','Paid',300::bigint),
        (DATE '2026-11-01','Bắc','Organic',250::bigint),
        (DATE '2026-11-01','Bắc','Paid',500::bigint),
        (DATE '2026-11-01','Nam','Organic',200::bigint),
        (DATE '2026-11-01','Nam','Paid',350::bigint)
),
order_counts AS (
    SELECT
        DATE_TRUNC(
            'month',
            o.order_time_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS local_month,
        o.region, o.channel,
        COUNT(DISTINCT o.order_id) AS n_orders
    FROM orders_canonical_snapshot o
    WHERE o.snapshot_id = 'orders_asof_20261210_0800'
      AND o.service_id = 'S'
      AND o.status = 'COMPLETED'
      AND o.order_time_utc >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND o.order_time_utc <
          TIMESTAMPTZ '2026-12-01 00:00:00+07'
    GROUP BY 1, 2, 3
)
SELECT
    s.local_month, s.region, s.channel,
    s.n_sessions, COALESCE(o.n_orders, 0) AS n_orders,
    COALESCE(o.n_orders, 0)::numeric
        / NULLIF(s.n_sessions, 0) AS session_cvr
FROM sessions s
LEFT JOIN order_counts o
    ON o.local_month = s.local_month
   AND o.region = s.region
   AND o.channel = s.channel
ORDER BY 1, 2, 3;
~~~

Mỗi ô cần đúng **một mẫu số sessions** và cùng định nghĩa order attribution. Khi group lên tháng hoặc toàn kỳ, **SUM n_orders / SUM n_sessions**; không `AVG(session_cvr)`. **Không dùng query này để báo CVR phân khúc `new/returning`**, vì bảng sessions chỉ có month/region/channel. `COALESCE n_orders=0` chỉ đúng khi nguồn đơn hàng đã xác nhận đầy đủ; nếu ingestion chưa chốt phải **QUALITY_HOLD** thay vì tự thay missing bằng zero.

## 36. SQL: chống nhân bản khi drill theo dòng hàng

Ví dụ **chỉ O201/O202** đã nêu ở mục 27:

~~~sql
-- Independent order-item illustration using two fixture orders.
WITH order_headers(order_id, net_vnd) AS (
    VALUES ('O201',200000::bigint),
           ('O202',300000::bigint)
),
order_lines(order_id, category, line_net_vnd) AS (
    VALUES ('O201','A',110000::bigint),
           ('O201','B',90000::bigint),
           ('O202','A',180000::bigint),
           ('O202','B',120000::bigint)
)
SELECT
    SUM(l.line_net_vnd) AS correct_line_net,
    SUM(h.net_vnd) AS incorrect_joined_header_net,
    COUNT(DISTINCT h.order_id) AS distinct_orders
FROM order_headers h
JOIN order_lines l ON l.order_id = h.order_id;
~~~

Kết quả **`correct_line_net=500000`**, **`incorrect_joined_header_net=1000000`**, **`distinct_orders=2`**. Muốn drill theo category, tổng `line_net_vnd` đã được phân bổ hợp lệ; muốn KPI doanh thu theo đơn, dùng **fact orders ở grain order**. Việc `COUNT(DISTINCT order_id)` sửa số đơn **không tự sửa `SUM(header_net)` sai**.

## 37. Python: dựng fixture 16 đơn và kiểm tra nhãn phân khúc

Đoạn code dùng **pandas và NumPy**, có thể chạy **theo thứ tự trong một notebook** đã cài thư viện. Đây là **mã minh họa chưa được thực thi trong lúc biên soạn bài**. Mọi bản ghi đều giả định; không có dữ liệu khách hàng thực. Cột `_k` mang đơn vị **nghìn VND**.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
DATA_AS_OF = pd.Timestamp("2026-12-10T08:00:00+07:00")

rows = [
    ("O101", "2026-10-03", "Bắc", "Organic", "C01", "new", 200, 20, 0),
    ("O102", "2026-10-05", "Bắc", "Paid", "C02", "new", 300, 30, 0),
    ("O103", "2026-10-07", "Nam", "Organic", "C03", "new", 150, 0, 0),
    ("O104", "2026-10-10", "Nam", "Paid", "C04", "new", 400, 40, 0),
    ("O105", "2026-10-14", "Bắc", "Organic", "C02", "returning", 250, 25, 0),
    ("O106", "2026-10-18", "Bắc", "Paid", "C05", "new", 500, 50, 0),
    ("O107", "2026-10-22", "Nam", "Organic", "C03", "returning", 200, 0, 0),
    ("O108", "2026-10-27", "Nam", "Paid", "C06", "new", 350, 35, 70),
    ("O201", "2026-11-02", "Bắc", "Organic", "C07", "new", 220, 20, 0),
    ("O202", "2026-11-05", "Bắc", "Paid", "C02", "returning", 330, 30, 0),
    ("O203", "2026-11-08", "Nam", "Organic", "C08", "new", 180, 0, 0),
    ("O204", "2026-11-11", "Nam", "Paid", "C09", "new", 420, 40, 0),
    ("O205", "2026-11-15", "Bắc", "Organic", "C01", "returning", 280, 30, 0),
    ("O206", "2026-11-20", "Bắc", "Paid", "C10", "new", 550, 50, 0),
    ("O207", "2026-11-24", "Nam", "Organic", "C03", "returning", 240, 0, 0),
    ("O208", "2026-11-28", "Nam", "Paid", "C06", "returning", 390, 40, 100),
]
orders = pd.DataFrame(
    rows, columns=[
        "order_id", "order_day", "region", "channel", "customer_id",
        "segment_at_order", "gross_k", "discount_k", "refund_k"
    ]
)
orders["local_ts"] = pd.to_datetime(
    orders["order_day"]
).dt.tz_localize(TZ)
orders["month"] = orders["local_ts"].dt.strftime("%Y-%m")
orders["net_k"] = (
    orders["gross_k"] - orders["discount_k"] - orders["refund_k"]
)
orders["net_vnd"] = orders["net_k"] * 1000

assert len(orders) == 16
assert orders["order_id"].is_unique
assert orders["customer_id"].nunique() == 10
assert int(orders["gross_k"].sum()) == 4960
assert int(orders["discount_k"].sum()) == 410
assert int(orders["refund_k"].sum()) == 170
assert int(orders["net_k"].sum()) == 4380
assert (orders["net_k"] >= 0).all()

# In THIS fixture all relevant customer order history is supplied.
# In production compute first order over complete eligible history.
first_order_ts = orders.groupby(
    "customer_id"
)["local_ts"].transform("min")
computed_new = orders["local_ts"].eq(first_order_ts)
assert orders["segment_at_order"].eq("new").equals(computed_new)
assert orders.loc[
    orders["month"] == "2026-11", "segment_at_order"
].value_counts().to_dict() == {"new": 4, "returning": 4}
~~~

**Không dùng code lấy `min(local_ts)` trên chỉ các đơn đã lọc tháng 11** để gắn nhãn `new`, vì sẽ coi C01/C02/C03/C06 là khách mới. Sự kiện order đầu phải được tính từ **đầy đủ lịch sử đủ điều kiện**, trước khi áp filter dashboard.

## 38. Python: filter function và KPI tính lại tại đúng scope

Hàm sau minh họa ngữ nghĩa filter: **`None` = All**, `[]` = không chọn giá trị nào, multi-select dùng `isin` và các chiều giao nhau theo AND. Tham số `allowed_regions` cho thấy giới hạn quyền không được xóa bằng UI; **nó không thay thế bảo mật ở máy chủ sản xuất**.

~~~python
def filter_orders(source, state, allowed_regions=("Bắc", "Nam")):
    permitted = set(allowed_regions)
    requested = state.get("regions")
    if requested is not None and not set(requested).issubset(permitted):
        raise PermissionError("Selected region exceeds authorization")

    out = source.loc[source["region"].isin(permitted)].copy()
    mapping = {
        "months": "month",
        "regions": "region",
        "channels": "channel",
        "segments": "segment_at_order",
    }
    for filter_name, col in mapping.items():
        selected = state.get(filter_name)
        if selected is not None:
            out = out.loc[out[col].isin(selected)]
    return out

def kpis(frame):
    net = int(frame["net_k"].sum())
    count = int(frame["order_id"].nunique())
    customers = int(frame["customer_id"].nunique())
    return {
        "net_k": net,
        "orders": count,
        "customers": customers,
        "aov_k": net / count if count else None,
    }

all_kpi = kpis(filter_orders(orders, {}))
oct_kpi = kpis(filter_orders(orders, {"months": ["2026-10"]}))
nov_kpi = kpis(filter_orders(orders, {"months": ["2026-11"]}))
nov_north = kpis(filter_orders(orders, {
    "months": ["2026-11"], "regions": ["Bắc"]
}))
nov_north_paid = kpis(filter_orders(orders, {
    "months": ["2026-11"],
    "regions": ["Bắc"], "channels": ["Paid"]
}))

assert all_kpi == {
    "net_k": 4380, "orders": 16,
    "customers": 10, "aov_k": 273.75
}
assert oct_kpi == {
    "net_k": 2080, "orders": 8,
    "customers": 6, "aov_k": 260.0
}
assert nov_kpi == {
    "net_k": 2300, "orders": 8,
    "customers": 8, "aov_k": 287.5
}
assert nov_north == {
    "net_k": 1250, "orders": 4,
    "customers": 4, "aov_k": 312.5
}
assert nov_north_paid == {
    "net_k": 800, "orders": 2,
    "customers": 2, "aov_k": 400.0
}

# Empty selection ≠ All. Undefined AOV is not 0.
empty = kpis(filter_orders(orders, {"channels": []}))
assert empty == {
    "net_k": 0, "orders": 0, "customers": 0, "aov_k": None
}
try:
    filter_orders(
        orders, {"regions": ["Bắc"]}, allowed_regions=("Nam",)
    )
    raise AssertionError("Expected authorization failure")
except PermissionError:
    pass
~~~

Để kiểm toán UI, ghi **cùng state** mà người dùng nhìn thấy, `metric_version` và `as_of`. Nếu click vào cross-filter mà KPI không chuyển từ **1.250** sang **800**, truy vấn và giao diện **không dùng cùng một filter contract**.

## 39. Python: kiểm tra drill, distinct, segment và CVR

Đầu tiên đối soát **drill** và **phân khúc** từ cùng `orders`:

~~~python
nov = filter_orders(orders, {"months": ["2026-11"]})
by_region_channel = (
    nov.groupby(["region", "channel"], as_index=False)
       .agg(net_k=("net_k", "sum"),
            n_orders=("order_id", "nunique"),
            n_customers=("customer_id", "nunique"))
)
assert int(by_region_channel["net_k"].sum()) == 2300
assert int(by_region_channel["n_orders"].sum()) == 8
assert kpis(nov.loc[nov["region"] == "Bắc"])["net_k"] == 1250
assert kpis(
    nov.loc[(nov["region"] == "Bắc")
            & (nov["channel"] == "Paid")]
)["net_k"] == 800

by_month_users = orders.groupby("month")["customer_id"].nunique()
by_channel_users = orders.groupby("channel")["customer_id"].nunique()
assert by_month_users.to_dict() == {
    "2026-10": 6, "2026-11": 8
}
assert int(by_month_users.sum()) == 14
assert int(by_channel_users["Organic"]) == 5
assert int(by_channel_users["Paid"]) == 6
assert int(by_channel_users.sum()) == 11
assert orders["customer_id"].nunique() == 10

nov_segments = nov.groupby("segment_at_order").agg(
    n_orders=("order_id", "nunique"),
    net_k=("net_k", "sum")
)
assert nov_segments.loc["new"].to_dict() == {
    "n_orders": 4, "net_k": 1260
}
assert nov_segments.loc["returning"].to_dict() == {
    "n_orders": 4, "net_k": 1040
}
assert np.isclose(800 / 1250, 0.64)
assert np.isclose(800 / 2300, 0.34782608695652173)
assert np.isclose(800 / 4380, 0.182648401826484)
~~~

Tiếp theo là nguồn session riêng, chỉ có các chiều **tháng, vùng và kênh**. Nếu filter chỉ có `segment_at_order=returning`, hàm minh họa sẽ trả **N/A** cho CVR cùng lý do thay vì chia sai mẫu số:

~~~python
session_rows = [
    ("2026-10", "Bắc", "Organic", 200),
    ("2026-10", "Bắc", "Paid", 400),
    ("2026-10", "Nam", "Organic", 150),
    ("2026-10", "Nam", "Paid", 300),
    ("2026-11", "Bắc", "Organic", 250),
    ("2026-11", "Bắc", "Paid", 500),
    ("2026-11", "Nam", "Organic", 200),
    ("2026-11", "Nam", "Paid", 350),
]
sessions = pd.DataFrame(session_rows, columns=[
    "month", "region", "channel", "eligible_sessions"
])
assert not sessions.duplicated(
    ["month", "region", "channel"]
).any()
assert int(sessions["eligible_sessions"].sum()) == 2350

def scoped_cvr(order_source, session_source, state,
               allowed_regions=("Bắc", "Nam")):
    selected_segments = state.get("segments")
    if selected_segments is not None and (
        set(selected_segments) != {"new", "returning"}
    ):
        return {"cvr": None, "reason": "SEGMENT_NOT_ON_SESSION_FACT"}

    matching_orders = filter_orders(
        order_source, state, allowed_regions=allowed_regions
    )
    permitted = set(allowed_regions)
    matching_sessions = session_source.loc[
        session_source["region"].isin(permitted)
    ].copy()
    for key, col in [
        ("months", "month"), ("regions", "region"),
        ("channels", "channel")
    ]:
        selected = state.get(key)
        if selected is not None:
            matching_sessions = matching_sessions.loc[
                matching_sessions[col].isin(selected)
            ]

    denominator = int(matching_sessions["eligible_sessions"].sum())
    if denominator == 0:
        return {"cvr": None, "reason": "ZERO_OR_MISSING_SESSIONS"}
    numerator = int(matching_orders["order_id"].nunique())
    return {
        "cvr": numerator / denominator,
        "orders": numerator,
        "sessions": denominator,
    }

assert np.isclose(
    scoped_cvr(orders, sessions, {})["cvr"], 16 / 2350
)
assert np.isclose(
    scoped_cvr(orders, sessions, {"months": ["2026-10"]})["cvr"],
    8 / 1050
)
assert np.isclose(
    scoped_cvr(orders, sessions, {"months": ["2026-11"]})["cvr"],
    8 / 1300
)
assert np.isclose(
    scoped_cvr(orders, sessions, {
        "months": ["2026-11"],
        "regions": ["Bắc"], "channels": ["Paid"]
    })["cvr"], 2 / 500
)
assert scoped_cvr(orders, sessions, {
    "months": ["2026-11"], "segments": ["returning"]
})["cvr"] is None
~~~

**Quan trọng:** `scoped_cvr` chỉ phục vụ **chứng minh ngữ nghĩa dữ liệu**. Trong sản phẩm thật, phải kiểm tra danh tính người dùng ở server, chất lượng nguồn sessions/orders, định nghĩa attributed order-to-session, và tình trạng **missing vs true zero**. Nếu thiếu dữ liệu một ô tháng/vùng/kênh, không được tự `SUM` phần còn lại rồi coi đó là mẫu số hoàn chỉnh.

## 40. Quy trình phát hành và giám sát dashboard

Một kế hoạch đưa dashboard vào sử dụng nên có:

| Giai đoạn | Việc cần làm | Dấu hiệu đạt |
| --- | --- | --- |
| **Discovery** | Phỏng vấn người ra quyết định, chốt hành động và metric contract. | Có câu hỏi, owner và mẫu số cụ thể. |
| **Data modeling** | Khóa grain, timezone, segment/history, refunds as-of, quan hệ nhiều–một. | Tính được các totals fixture từ một nguồn canonical. |
| **Interaction design** | Vẽ bản đồ filter scope, crossfilter, drill breadcrumbs và reset. | Click/hủy click/đi lùi cho cùng state và KPI nhất quán. |
| **Security** | RLS, quyền drill-through, export và cache scope. | Không bypass được bằng URL/“All”. |
| **Numerical QA** | Tests T01–T20, distinct, ratio, fanout, empty state và snapshots. | Không có sai lệch unexplained. |
| **Performance QA** | Độ trễ/filter combos; pre-aggregates đúng semantic. | Đủ nhanh nhưng không trộn versions/permissions. |
| **User acceptance** | Người dùng thực hiện quyết định từ KPI tới detail và quay lại. | Có thể giải thích vì sao mỗi con số xuất hiện. |
| **Release** | Tạo version metric/dashboard, changelog và owner. | Share link, data freshness, định nghĩa hiển thị đúng. |
| **Monitoring** | Alert nguồn dữ liệu, mismatch totals, slow queries, drift segment. | Có triage/rollback và người chịu trách nhiệm. |

Khi đổi định nghĩa `Net` (ví dụ chuyển refund từ order month sang refund posting month), phải **đổi version/label và backfill có kiểm soát**. Không giữ nguyên tên KPI như trước khiến người dùng ngầm so hai định nghĩa không tương thích.

## 41. Những sai lầm thường gặp

1. **Dùng một tên “Revenue” cho gross ở chart này và net ở KPI khác**.
2. **Không ghi as-of/refund basis**, nên số lịch sử đổi mà không ai biết lý do.
3. **Global filter chỉ áp lên chart**, không áp lên KPI đang đứng cạnh.
4. **Local Top N tự lọc KPI tổng**, dù người dùng tưởng chỉ đổi một biểu đồ.
5. **Click Paid làm mất filter tháng Nov**, drill cho 800 nhưng bảng detail nhảy sang cả kỳ.
6. **Multi-select cùng chiều dùng AND**, khiến chọn Bắc + Nam trả rỗng.
7. **`None` và `All` bị đánh đồng**, user chọn 0 options lại thấy tất cả.
8. **Reset drill cũng reset global date**, mất ngữ cảnh đang điều tra.
9. **Ẩn filter từ URL hoặc saved view**, khiến báo cáo không tái lập.
10. **Cộng 6 khách Oct và 8 khách Nov thành 14 khách cả kỳ**, thay vì 10.
11. **Cộng khách Organic 5 và Paid 6 thành 11**, bỏ qua C02 ở cả hai kênh.
12. **AVG AOV các nhóm**, không tính từ tổng net/tổng orders.
13. **Dùng 2 đơn/1.300 sessions cho CVR Nov+Bắc+Paid**, thay vì đúng 2/500.
14. **Tính CVR `returning` với mẫu số sessions toàn tháng**, dù sessions chưa phân segment.
15. **Cho segment at order đổi theo time filter**, coi C01 quay lại là khách new trong Nov.
16. **Gọi cohort first-order-month là new at every order**, trộn hai khái niệm.
17. **Dùng percent-of-parent nhưng chia vào toàn kỳ**, hoặc ngược lại.
18. **Nhân đôi `orders.net` khi join order_items**, cho 1.000 thay vì 500 ở ví dụ 2 đơn.
19. **Đếm orders theo category rồi cộng**, quên một đơn có thể thuộc hai category.
20. **Join refunds chưa aggregate** vào order và item đồng thời, nhân các sự kiện.
21. **Gộp UTC date thành tháng trước khi đổi timezone**, làm lệch các đơn sát ranh giới.
22. **COALESCE missing session feeds thành 0**, tạo tỷ lệ vô hạn hoặc N/A giả.
23. **Không phân biệt metric additive/non-additive**, dùng cùng quy tắc SUM cho mọi KPI.
24. **Coi growth Nov 10,58% là do Paid**, chỉ dựa trên biểu đồ quan sát.
25. **Xem lượng orders nhỏ theo filter như kết luận chắc chắn**, không kiểm tra cỡ mẫu/variance.
26. **Bỏ phân quyền ở API export**, chỉ ẩn vùng trong dropdown.
27. **Cache không có permission scope/as-of**, người này thấy dữ liệu của người khác.
28. **Empty data bị hiển thị như fetch error hoặc ngược lại**, gây quyết định sai.
29. **Không có breadcrumb/filter chips**, người xem không biết đang trong Nov/Bắc/Paid.
30. **Chỉ kiểm tra giao diện đẹp mà không có số đối soát**, khó phát hiện bug ngầm.

## 42. Bài tập vận dụng

**Bài 1–17** dùng đúng fixture **16 đơn** thuộc tháng 10–11/2026 với bảng ở mục 5–6: net= gross−discount−refund (nghìn VND), snapshot **10/12/2026 08:00+07**, theo đơn gốc, hai refund **70 và 100**, từng order duy nhất. Bảng sessions **8 ô month×region×channel** ở mục 19, không có segment sessions. `new/returning` là phân loại **tại đơn** từ lịch sử đầy đủ. **Bài 18–20** là thiết kế/tình huống độc lập, không cộng vào fixture. Trình bày rõ **filter context, đơn vị, mẫu số, snapshot** và giới hạn khi trả lời.

1. Phân biệt filter, cross-filter, drill-down, drill-through và segment; cho một ví dụ trên dashboard.
2. Tính tổng gross/discount/refund/net của cả 16 đơn, đối soát theo hai tháng.
3. Với `month=2026-11`, nêu net, số đơn, khách duy nhất và AOV.
4. Với `month=2026-11 AND region=Bắc`, nêu net, số đơn và AOV.
5. Drill tiếp `channel=Paid` trong Nov+Bắc: liệt kê order IDs, net từng đơn, tổng net, số khách và AOV.
6. Tính Paid share theo **Nov/Bắc parent**, theo toàn **Nov** và theo cả **Oct–Nov**. Vì sao ra ba số khác nhau?
7. Tính khách duy nhất Oct và Nov, giao hai tập, khách duy nhất cả kỳ. Vì sao không cộng 6+8?
8. Tính distinct customers cả kỳ theo Organic và Paid, giải thích nguyên nhân tổng hai subtotal khác unique toàn kỳ.
9. Tính AOV cả kỳ và MoM net growth Nov so Oct; giải thích vì sao không nên trung bình AOV tùy tiện.
10. Với Nov, tính net và số đơn của `new` và `returning`; tổng hai phân khúc có khớp net Nov không?
11. Vì sao C02 là `new` ở O102 nhưng `returning` ở O105 và O202? Tại sao filter chỉ Nov không được đổi O202 thành new?
12. Tính CVR Oct, Nov và Oct+Nov từ nguồn sessions. Có được lấy trung bình hai CVR tháng không?
13. Tính CVR Nov+Bắc+Paid; tại sao lọc `segment_at_order=returning` làm CVR của fixture thành N/A?
14. Nếu lọc `channel=[]` (multi-select rỗng), Net/Orders/Customers/AOV nên hiển thị gì? Nếu người dùng chọn “All” thì khác thế nào?
15. Hai đơn O201/O202 có net header 200/300 và bốn dòng hàng 110/90/180/120. Tính SUM header sau JOIN sai và SUM line_net đúng; nêu cách sửa.
16. Thiết kế state khi người dùng drill `Nov→Bắc→Paid`, rồi nhấn breadcrumb `Bắc`. Điều kiện nào giữ lại, điều kiện nào bỏ?
17. Viết ba phép kiểm tra QA để bảo đảm mọi cấp drill về net/orders khớp và không dùng distinct subtotal sai.
18. **Tình huống độc lập:** một viewer chỉ có quyền vùng Nam sửa URL `region=Bắc` rồi bấm Export. Thiết kế cách backend phản hồi, kiểm soát cache và audit.
19. **Tình huống độc lập:** nguồn refund tháng 10 được backfill thêm sau as-of cũ. Làm sao hiển thị hai snapshots không khiến người dùng hiểu nhầm là doanh số tháng 10 đột ngột giảm trong tháng 11?
20. Viết memo **5–7 câu** cho quản lý: mô tả filter/drill context, net Nov, North Paid, khách duy nhất và CVR, một sai lầm phân khúc/mẫu số cần tránh, QA/permission và bước tiếp theo.

### Tự đối chiếu

1. **Filter** giới hạn records; **cross-filter** là lựa chọn chart tác động chart liên kết; **drill-down** đi từ Nov đến Bắc rồi Paid; **drill-through** mở danh sách O202/O206; **segment** gắn nhãn theo quy tắc (new/returning tại đơn). Mỗi cơ chế có state/scope khác nhau.
2. Gross Oct **2.350**, Nov **2.610**, tổng **4.960**; discount **200+210=410**; refund **70+100=170**; net **2.080+2.300=4.380** nghìn VND. \(4960-410-170=\boxed{4380}\).
3. Nov **8 orders**, **8 customers**, **net 2.300 nghìn VND**, AOV \(2300/8=\boxed{287{,}5}\) nghìn VND/đơn.
4. Nov/Bắc: O201/O202/O205/O206, net \(200+300+250+500=\boxed{1250}\), 4 đơn, AOV \(\boxed{312{,}5}\) nghìn VND/đơn.
5. Nov/Bắc/Paid: **O202 =300, O206=500**, tổng net **800**, **2 orders**, khách **C02/C10**, AOV \(800/2=\boxed{400}\) nghìn VND/đơn.
6. Share of parent \(800/1250=\boxed{64\%}\); share of Nov \(800/2300\approx\boxed{34{,}78\%}\); share Oct–Nov \(800/4380\approx\boxed{18{,}26\%}\). **Khác mẫu số**, nên UI phải ghi rõ denominator.
7. Oct **6** unique C01–C06; Nov **8** unique C07,C02,C08,C09,C01,C10,C03,C06. Giao **4** (C01,C02,C03,C06), union \(6+8-4=\boxed{10}\), không phải 14.
8. Organic **5** customers (C01,C03,C02,C07,C08), Paid **6** (C02,C04,C05,C06,C09,C10), giao **C02**; \(5+6-1=\boxed{10}\). Một customer có thể xuất hiện ở nhiều kênh theo **từng order**.
9. AOV \(4380/16=\boxed{273{,}75}\) nghìn VND/đơn; net MoM \((2300-2080)/2080\approx\boxed{10{,}58\%}\). AOV toàn kỳ phải là \(\sum\mathrm{Net}/\sum\mathrm{Orders}\); trung bình hai AOV chỉ tình cờ đúng ở fixture do mỗi tháng 8 đơn.
10. Nov `new`: **4 orders, net 1.260**; `returning`: **4 orders, net 1.040**; \(1260+1040=\boxed{2300}\) và \(4+4=8\). Nhãn partition **theo đơn**, không bắt buộc là partition khách trên toàn kỳ.
11. C02 có đơn đầu tiên O102 (05/10), sau đó O105 (14/10) và O202 (05/11), nên chỉ O102 `new`. Phân loại dựa trên lịch sử **trước mỗi đơn**, không tái tính từ tập còn lại sau filter tháng.
12. CVR Oct \(8/1050\approx\boxed{0{,}7619\%}\); Nov \(8/1300\approx\boxed{0{,}6154\%}\); toàn kỳ \(16/2350\approx\boxed{0{,}6809\%}\). Không lấy trung bình không trọng số vì hai tháng có số sessions khác nhau.
13. Nov/Bắc/Paid có **2 orders/500 eligible sessions = \(\boxed{0{,}40\%}\)**. Session fact chỉ có month/region/channel, không có `segment_at_session`; vì vậy không tính CVR returning bằng denominator toàn Nov ⇒ **N/A**.
14. Chọn `[]` nghĩa **None** có chủ đích: **net=0, orders=0, customers=0, AOV=N/A**. “All” tức **không áp filter chiều kênh** trong quyền được phép; với hai tháng ở fixture thì **4.380/16/10/AOV273,75**.
15. Header JOIN lặp mỗi đơn hai lần ⇒ \(200+200+300+300=\boxed{1000}\) nghìn VND **sai**; line net đúng \(110+90+180+120=\boxed{500}\). Tính order-level net từ bảng orders hoặc group/dedup đúng grain; category-level dùng **line net đã phân bổ discount/refund**, không SUM header.
16. State ban đầu global `month=Nov`, drill `region=Bắc`, `channel=Paid`. Bấm breadcrumb **Bắc** gỡ điều kiện drill `channel=Paid`, **giữ `month=Nov` và `region=Bắc`**, xem net 1.250/4 đơn; không reset global filter hoặc RLS.
17. Ví dụ: (a) net Nov \(1250+1050=2300\); (b) Bắc \(450+800=1250\), Paid \(300+500=800\); (c) orders tổng 8, Bắc 4, Paid Bắc 2, đối soát unique/order grain và QA 1 row/order; (d) tổng khách không cộng 6+8, tính DISTINCT trực tiếp; (e) check 1–n JOIN và snapshot same-as-of.
18. Viewer chỉ được xem Nam phải bị backend **deny** dữ liệu Bắc; RLS/ABAC vẫn áp sau mọi URL filter và export. Ghi audit unauthorized request, không tiết lộ row IDs hoặc số Bắc; cache key có user/role/permission scope + dataset version, tránh trả cache của người có quyền. UI có thể báo “Không có quyền xem phạm vi này”, không tự cấp quyền từ URL.
19. Ghi rõ **Net by order month, snapshot as-of** và refund basis; giữ dataset vintage **10/12** làm mốc so sánh, phát một version mới khi backfill, có changelog/reconciliation `refund_posted_at`, đặt badge dữ liệu đã cập nhật. Không so trộn chart snapshot mới với KPI cũ; không khẳng định đây là revenue recognition kế toán nếu metric không theo ledger.
20. Ví dụ: “Dashboard tháng 11/2026 của dịch vụ S ghi **8 đơn, net 2.300 nghìn VND**, theo dữ liệu hoàn tất đã biết tới **10/12 08:00+07**. Drill **Nov→Bắc→Paid** giữ nguyên tháng/vùng và cho **O202/O206, net 800, 2 đơn, AOV 400**; Paid chiếm **64%** doanh thu thuần của Bắc (mẫu số 1.250), không phải 64% toàn tháng. Khách duy nhất của cả Oct–Nov là **10**, không được cộng 6+8 thành 14; CVR Nov là **8/1.300≈0,6154%**, còn CVR theo returning phải để N/A do thiếu session segment. Phân khúc new/returning phải tính từ lịch sử trước đơn, không thay đổi khi lọc Nov. Đề nghị chốt metric/filter contract, QA drill sums/distinct/denominators, RLS và snapshot freshness trước khi dùng kết quả quyết định phân bổ ngân sách. Khi một chart không khớp KPI, tạm dừng kết luận và điều tra grain/join/filters trước khi gán nguyên nhân kinh doanh.”

## Ghi nhớ

**Một dashboard nhất quán không chỉ cho ra đúng số tại trang đầu mà phải giữ đúng định nghĩa khi người dùng lọc, nhấp, đi sâu, quay lại và chia sẻ kết quả.** Khóa **metric grain, trạng thái, timezone, nguồn, as-of, phân khúc, mẫu số và quyền truy cập**; thiết kế filter theo **AND giữa chiều/OR trong multi-select**, phân biệt **All với None**, và làm rõ **global/local/cross-filter/drill state**. Với fixture 16 đơn, net theo tháng **2.080 và 2.300 nghìn VND**, toàn kỳ **4.380**, số đơn **16**, khách duy nhất **10** — không cộng khách tháng 10 **6** với tháng 11 **8** thành 14. Drill **Nov→Bắc→Paid** phải giữ context và cho **2.300→1.250→800 nghìn VND**, tương ứng **8→4→2 đơn**; phần trăm Paid của Bắc là **800/1.250=64%** nếu chọn denominator parent. AOV tính **tổng Net/tổng Orders**, CVR là **orders/sessions cùng scope** (Nov **8/1.300≈0,6154%**), **không bịa CVR theo segment** nếu session data thiếu segment tương ứng. `new/returning` phải được định nghĩa **tại đơn bằng lịch sử đầy đủ**, không tái gắn nhãn sau khi lọc ngày; `COUNT(DISTINCT)` cần tính lại, các `JOIN` 1–n phải chống nhân tổng tiền. **Security/RLS không thể bị xóa bằng UI hoặc URL**, và mọi dashboard nên có **breadcrumb, trạng thái rỗng, metric dictionary, data freshness, bộ kiểm thử số học và owner**. Chỉ khi những điều kiện này nhất quán, drill-down và phân khúc mới thực sự hỗ trợ quyết định thay vì tạo ra những câu chuyện sai từ biểu đồ.


