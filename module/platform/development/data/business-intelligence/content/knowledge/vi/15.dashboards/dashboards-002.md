# Lựa chọn bộ chỉ số cốt lõi và thứ tự ưu tiên thông tin

## 1. Dashboard tốt giúp quyết định nhanh, không cố hiển thị mọi con số

Một **bảng điều khiển (dashboard)** trong Business Intelligence (BI) nên giúp người dùng trả lời liên tiếp: **đang đạt mục tiêu hay không, nguyên nhân đáng kiểm tra nằm ở đâu và cần hành động gì**. Dashboard không phải nơi sao chép toàn bộ số liệu của một kho dữ liệu lên nhiều thẻ KPI.

Giả sử một doanh nghiệp bán hàng trực tuyến có doanh thu tháng tăng so với tháng trước. Nếu màn hình chỉ hiển thị “doanh thu +5,6%” bằng màu tích cực, người quản lý dễ bỏ qua ba vấn đề: doanh thu **chưa đạt kế hoạch**, biên lợi nhuận **giảm** và tỷ lệ hoàn tiền ở một kênh **vượt ngưỡng**. Ngược lại, nếu màn hình đầu có 25 chỉ số ngang hàng, người dùng mất thời gian tìm thông tin quan trọng và không biết nên xem gì trước.

**Bộ chỉ số cốt lõi (core KPI set)** là nhóm nhỏ các phép đo giúp đánh giá kết quả, giải thích biến động và kiểm soát rủi ro theo đúng quyết định cần hỗ trợ. **Thứ tự ưu tiên thông tin** là cách sắp xếp chúng thành một dòng đọc có chủ đích: kết luận chính → mức độ đạt mục tiêu → driver → ngoại lệ/giới hạn dữ liệu → chi tiết để hành động.

Đây là bài học thuộc chương **Bảng điều khiển** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

Sau bài học, người học có thể:

1. Đi từ quyết định của một vai trò cụ thể tới danh sách KPI ứng viên.
2. Phân biệt **kết quả, driver, chỉ số cảnh báo và chỉ số chất lượng dữ liệu**.
3. Định nghĩa KPI đủ chặt về tử số, mẫu số, đơn vị, grain, kỳ và nguồn.
4. Sử dụng **bộ tiêu chí ưu tiên có trọng số**, kết hợp cổng kiểm tra độ tin cậy.
5. Sắp xếp KPI theo **hệ thống phân cấp thông tin**, thay vì theo sở thích hoặc bố cục ngẫu nhiên.
6. Thiết kế dashboard có mục tiêu, so sánh, drill-down, cảnh báo và tình trạng cập nhật rõ ràng.
7. Kiểm tra kết quả bằng một bộ dữ liệu mẫu và điều chỉnh thiết kế sau khi người dùng thử nghiệm.

## 2. Xuất phát từ quyết định, người dùng và thời điểm sử dụng

Một KPI chỉ là **cốt lõi** đối với **một mục đích cụ thể**. Cùng một chỉ số “số lượt truy cập” có thể là driver quan trọng cho đội tăng trưởng nhưng chỉ là chi tiết phụ với giám đốc tài chính.

| Vai trò | Quyết định cần đưa ra | Câu hỏi trên trang đầu | Nhịp xem |
|---|---|---|---|
| **Giám đốc kinh doanh** | Điều chỉnh ưu tiên kênh và danh mục | Doanh thu/biên đang đạt kế hoạch? Nhóm nào kéo lùi? | Hằng ngày/tuần |
| **Trưởng kênh trực tuyến** | Điều chỉnh ngân sách tiếp thị, trang đích và chuyển đổi | Lưu lượng có chuyển thành mua hàng? Kênh nào vừa tăng lượng vừa giữ chất lượng? | Hằng ngày |
| **Trưởng vận hành** | Phân bổ nhân sự và xử lý giao hàng | Đơn đến hạn có giao đúng hẹn? Nguyên nhân trễ ở đâu? | Trong ngày |
| **Giám đốc tài chính** | Kiểm soát lãi gộp và hoàn tiền | Doanh thu thuần, giá vốn và tỷ lệ hoàn có đúng phạm vi ghi nhận? | Tuần/tháng |
| **Quản trị dữ liệu** | Quyết định có công bố báo cáo hay không | Nguồn đã đủ, KPI đã đối soát và cập nhật đúng lịch chưa? | Mỗi batch |

Trước khi chọn KPI, hãy viết **câu quyết định** theo mẫu:

> “Vào thời điểm **[khi nào]**, người **[vai trò]** cần quyết định **[hành động]** cho **[phạm vi]** dựa trên **[kết quả và driver]**, với giới hạn dữ liệu **[điều kiện]**.”

Ví dụ: “Mỗi sáng trước 08:00, trưởng kênh trực tuyến cần quyết định kênh nào cần rà soát ngân sách hoặc trải nghiệm mua hàng, dựa trên doanh thu thuần so kế hoạch, chuyển đổi và hoàn tiền, từ dữ liệu tháng hiện tại đã có dấu thời điểm cập nhật và trạng thái đối soát.”

Với mỗi KPI ứng viên, hỏi: **Nếu nó thay đổi, người đọc có thể quyết định điều gì khác đi?** Nếu không có hành động hoặc nhận định cụ thể, KPI đó thường nên đưa xuống lớp giải thích, bộ lọc hoặc trang chuyên sâu thay vì chiếm vị trí trang đầu.

## 3. Dùng cây chỉ số để chọn đúng kết quả và driver

**Cây chỉ số (metric tree)** kết nối một mục tiêu cấp cao với các thành phần có khả năng giải thích biến động. Cây không nhất thiết là một chuỗi phép nhân duy nhất; các chỉ số được liên kết theo **định nghĩa và quan hệ nghiệp vụ đã kiểm chứng**.

Ví dụ đối với kênh thương mại điện tử:

```mermaid
flowchart TD
    O["Mục tiêu: tăng doanh thu thuần có lãi"] --> R["Doanh thu thuần"]
    O --> M["Biên lợi nhuận gộp"]
    O --> G["Giới hạn rủi ro vận hành"]
    R --> S["Bán sau giảm giá"]
    R --> F["Hoàn tiền đã duyệt"]
    S --> Q["Số đơn hoàn tất"]
    S --> A["Giá trị đơn bình quân trước hoàn"]
    Q --> T["Phiên truy cập đủ điều kiện"]
    Q --> C["Tỷ lệ chuyển đổi phiên thành mua"]
    M --> K["Giá vốn phù hợp kỳ"]
    G --> RR["Tỷ lệ hoàn theo giá trị"]
    G --> OT["Tỷ lệ giao đúng hẹn"]
```

Sơ đồ này là **khung giải thích**, không phải cam kết rằng phép nhân `sessions × conversion rate` sẽ luôn bằng **số đơn hoàn tất**: một phiên có thể tạo nhiều đơn, một đơn có thể được hoàn tất sau phiên ban đầu. Chỉ sử dụng quan hệ toán học khi các đơn vị quan sát và quy tắc ghi nhận khớp thật.

### 3.1. Bốn nhóm chỉ số

| Nhóm | Đáp ứng câu hỏi | Ví dụ | Vai trò hiển thị |
|---|---|---|---|
| **Kết quả (*outcome/lagging*)** | Cuối cùng đã đạt gì? | Doanh thu thuần, lợi nhuận gộp, tỷ lệ giữ chân | Ưu tiên nổi bật nếu là mục tiêu |
| **Driver/leading** | Tín hiệu nào có thể giúp giải thích hoặc dự báo kết quả? | Số phiên đủ điều kiện, phiên chuyển đổi, số đơn, tồn hàng có thể bán | Nằm dưới/thấp hơn outcome; dùng để điều tra |
| **Guardrail** | Đạt mục tiêu có đi kèm tác hại hoặc rủi ro không? | Tỷ lệ hoàn tiền, đơn trễ, lỗi, chi phí thu hút | Thấy rõ khi vượt ngưỡng, không bị che bởi kết quả tốt |
| **Data health** | Con số này có đáng tin và đủ mới để ra quyết định? | Độ đầy đủ nguồn, freshness, sai lệch đối soát, số lỗi chưa xử lý | Là điều kiện trước khi đọc KPI; không chỉ là ghi chú kỹ thuật |

Một chỉ số có thể là **outcome của nhóm này và driver của nhóm khác**. Ví dụ tỷ lệ chuyển đổi là outcome của nhóm tối ưu checkout, nhưng là driver của doanh thu đối với giám đốc kênh. Vai trò được xác định bởi **câu hỏi**, không phải tên KPI.

### 3.2. Leading không tự động đồng nghĩa có quan hệ nhân quả

Lượt truy cập tăng có thể đi trước tăng doanh thu, nhưng nếu chất lượng traffic giảm thì tỷ lệ mua và lãi có thể xấu. Tỷ lệ hoàn tăng có thể do lỗi chất lượng sản phẩm, thay đổi chính sách trả hàng hoặc thay đổi cách ghi nhận. Vì vậy dashboard nên **liên kết chỉ số để tạo giả thuyết**, rồi cho phép mở sâu đến dữ liệu hỗ trợ; không tự kết luận nguyên nhân từ hai đường đồ thị di chuyển cùng nhau.

## 4. Lọc KPI ứng viên qua cổng bắt buộc trước khi chấm điểm

Một chỉ số rất có ý nghĩa vẫn **không thể dùng làm KPI chính thức** nếu cách tính không ổn định hoặc dữ liệu chưa đủ. Trước khi xếp hạng, lập danh sách ứng viên và áp dụng cổng kiểm tra:

| Cổng | Câu hỏi cần trả lời | Ví dụ lý do không đạt |
|---|---|---|
| **Định nghĩa** | Có công thức, grain, đơn vị, quy tắc thời gian và trạng thái được duyệt? | “Đơn hàng” lẫn giữa placed và completed |
| **Nguồn** | Có đủ hệ thống/kênh thuộc phạm vi và dấu chốt dữ liệu? | Bỏ sót WEB, nhưng gọi tổng toàn công ty |
| **Đối soát** | Có kiểm tra với nguồn độc lập hoặc control totals phù hợp? | Doanh thu trên dashboard không khớp chứng từ |
| **Quyền và bảo mật** | Người dùng có quyền xem/phân tích đến cấp này không? | Lộ dữ liệu khách ngoài phạm vi |
| **Khả năng diễn giải** | Một người không viết SQL có thể hiểu con số và khi nào nó thay đổi? | Một tỷ lệ không rõ mẫu số hoặc dùng thuật toán thay đổi hằng tuần |
| **Nhịp cập nhật** | Có thể có dữ liệu trước lúc người dùng cần quyết định? | Chỉ số được chốt lúc 10:00 nhưng dashboard phát hành 08:00 |

KPI không đạt cổng nên được ghi **Chưa đủ điều kiện**, giới hạn rõ hoặc chuyển sang trang thử nghiệm; **không được nâng lên vị trí cao nhờ tổng điểm ưu tiên**. Với tài liệu công bố chính thức, chủ KPI và chủ dữ liệu cần chấp nhận định nghĩa và chất lượng trước khi sử dụng.

## 5. Viết hợp đồng cho từng KPI để tránh cùng tên khác nghĩa

Một **KPI contract** nên đủ cụ thể để hai nhóm độc lập có thể tính lại cùng kết quả.

| Thuộc tính | Câu hỏi phải trả lời |
|---|---|
| `metric_id` và tên hiển thị | Tên kỹ thuật ổn định? Nhãn tiếng Việt có rõ đối tượng? |
| Câu hỏi kinh doanh | KPI hỗ trợ quyết định nào và ai là owner? |
| Tử số/mẫu số | Đếm gì, bỏ gì, xử lý NULL và mẫu số bằng 0 ra sao? |
| Grain | Dòng đơn, sự kiện hoàn, phiên truy cập, giao hàng đến hạn hay snapshot? |
| Kỳ và timezone | Ngày bán, ngày hoàn, ngày đến hạn hay ngày nạp? |
| Đơn vị và phép tổng hợp | VND, đơn, %, tỷ lệ/điểm phần trăm, tổng hay snapshot cuối kỳ? |
| Bộ lọc hợp lệ | Trạng thái, kênh, vùng, cửa hàng, sản phẩm; khóa và lịch sử? |
| So sánh | So Plan, cùng kỳ trước hay ngưỡng guardrail? Có dùng phiên Plan đã khóa? |
| Nguồn và đối soát | Bảng/cột nào, phạm vi hoàn chỉnh, kiểm soát nào chứng minh đủ? |
| Nhịp và phiên dữ liệu | Cập nhật lúc nào, backfill kỳ cũ thế nào? |
| Quyền/owner | Ai xác nhận nghĩa, ai sửa dữ liệu, ai quyết định phát hành? |

### Hợp đồng minh họa cho sáu chỉ số

Giả sử doanh nghiệp dùng **tháng kinh doanh theo `Asia/Ho_Chi_Minh`**; dữ liệu bán và hoàn đã chốt theo quy tắc đã duyệt:

| KPI | Định nghĩa cho ví dụ | Điều phải cảnh giác |
|---|---|---|
| **Doanh thu thuần (VND)** | `gross_sales - discount - approved_refunds` | Cộng VND với ngoại tệ, VAT khác cơ sở, hoàn đếm hai lần |
| **Chênh kế hoạch (%)** | `(net_actual - net_plan) / net_plan × 100%`, Plan v1 đã khóa | Plan = 0; Plan khác kỳ hoặc phạm vi |
| **Biên lợi nhuận gộp (%)** | `(net_sales - adjusted_COGS) / net_sales × 100%` | COGS không cùng trạng thái/kỳ, thiếu điều chỉnh hàng hoàn |
| **Tỷ lệ chuyển đổi phiên (%)** | `sessions_with_completed_purchase / eligible_sessions × 100%` | Mẫu số lọc bot/phiên không đồng nhất; một phiên có thể nhiều đơn |
| **Tỷ lệ hoàn theo giá trị (%)** | `approved_refunds / sales_after_discount × 100%` trong cùng kỳ sự kiện | Không phải tỷ lệ **đơn bị hoàn**, và không tự là tỷ lệ hoàn theo cohort đơn gốc |
| **Tỷ lệ giao đúng hẹn (%)** | `on_time_due_deliveries / eligible_deliveries_due × 100%` | Không lấy số đơn bán hoàn tất làm mẫu số giao đến hạn |

**Cần đọc chú thích dưới công thức:** tỷ lệ hoàn trong ví dụ so các **khoản hoàn được duyệt trong kỳ** với **bán sau giảm giá trong kỳ**, nên có thể khác *tỷ lệ hoàn của cohort đơn được bán trong kỳ*. Hai cách đều có thể phục vụ quản trị nhưng không thay thế cho nhau. Nếu doanh nghiệp dùng dữ liệu kế toán có bút toán hồi tố, phải thống nhất thời điểm ghi nhận trước khi công bố.

Các chỉ số tỷ lệ ở cấp toàn công ty phải được **tính lại từ tổng tử số và tổng mẫu số**; không cộng hoặc lấy trung bình đơn giản phần trăm các kênh. `0`, `NULL`, `N/A` và **nguồn chưa đến** phải được phân biệt.

## 6. Chấm điểm ưu tiên KPI bằng rubric, không bằng số lượng người đề xuất

Sau khi qua cổng dữ liệu, có thể dùng **bảng điểm có trọng số** để thảo luận. Ví dụ mức đánh giá **1–5** theo năm tiêu chí:

| Tiêu chí | Trọng số | Ý nghĩa của điểm 5 |
|---|---:|---|
| **Tác động đến quyết định** | **35%** | Thay đổi KPI khiến nhóm phải điều chỉnh quyết định quan trọng |
| **Khả năng hành động** | **25%** | Có người chịu trách nhiệm, có phản ứng rõ khi thay đổi |
| **Khả năng so sánh** | **15%** | Có Plan/Prior/ngưỡng nhất quán theo thời gian và nhóm |
| **Độ tin cậy vận hành** | **15%** | Có nguồn, định nghĩa, đối soát và lịch cập nhật ổn định |
| **Dễ hiểu** | **10%** | Người dùng hiểu nhanh nhãn, đơn vị và ý nghĩa |
| **Tổng** | **100%** | |

Công thức:

```text
PriorityScore = 0,35 × Decision
              + 0,25 × Actionability
              + 0,15 × Comparability
              + 0,15 × Reliability
              + 0,10 × Clarity

Mỗi tiêu chí từ 1 đến 5; điểm cuối trong khoảng 1–5.
```

Ví dụ điểm **giả định** cho dashboard kênh bán trực tuyến:

| KPI ứng viên | Quyết định | Hành động | So sánh | Tin cậy | Dễ hiểu | **Điểm** |
|---|---:|---:|---:|---:|---:|---:|
| Doanh thu thuần | 5 | 4 | 5 | 5 | 5 | **4,75** |
| Biên lợi nhuận gộp | 5 | 4 | 5 | 3 | 4 | **4,35** |
| Tỷ lệ chuyển đổi phiên | 4 | 5 | 4 | 4 | 4 | **4,25** |
| Tỷ lệ hoàn theo giá trị | 4 | 4 | 4 | 4 | 4 | **4,00** |
| Tỷ lệ giao đúng hẹn | 4 | 4 | 4 | 4 | 4 | **4,00** |
| Số phiên đủ điều kiện | 3 | 4 | 3 | 5 | 5 | **3,75** |
| AOV bán trước hoàn | 3 | 3 | 4 | 5 | 4 | **3,55** |

Ví dụ tính điểm doanh thu: `5×0,35 + 4×0,25 + 5×0,15 + 5×0,15 + 5×0,10 = 4,75`. Bảng điểm là **công cụ tạo đồng thuận**, không phải phép chứng minh KPI nào có giá trị nhân quả lớn nhất. Các trọng số và điểm phải được thảo luận với nhóm sử dụng; lưu phiên bản rubric khi đổi.

**Không chọn máy móc “5 KPI có điểm cao nhất”**. Doanh thu và chênh kế hoạch có thể nằm trên **cùng một thẻ kết quả**, còn tỷ lệ hoàn và giao đúng hẹn là **guardrails cần hiển thị dù điểm chỉ 4,00**. Các biến nền như số phiên, số đơn hoặc AOV có thể đứng ở khu vực driver thay vì biến mất hoàn toàn khỏi dashboard.

## 7. Chốt bộ KPI cốt lõi và đặt mục tiêu/nhịp phản ứng

Một cấu trúc hữu dụng với trang điều hành kênh trực tuyến:

| Vai trò trên trang | KPI | Khi thay đổi cần làm gì? | Mốc so sánh |
|---|---|---|---|
| **Outcome chính** | Doanh thu thuần **và chênh Plan** | Xác định mức thiếu/vượt, đào xuống kênh | Plan đã duyệt, Prior |
| **Kiểm soát chất lượng tăng trưởng** | Biên lợi nhuận gộp | Kiểm tra giá bán, giá vốn, cơ cấu sản phẩm | Ngưỡng lợi nhuận |
| **Driver phễu** | Tỷ lệ chuyển đổi phiên | Kiểm tra trang đích/checkout, chất lượng lưu lượng | Plan hoặc cùng kỳ |
| **Guardrail chất lượng** | Tỷ lệ hoàn theo giá trị | Kiểm tra sản phẩm, thông tin bán, chính sách hoàn | Trần cảnh báo |
| **Guardrail vận hành** | Tỷ lệ giao đúng hẹn | Xem đơn đến hạn, đội giao, khu vực trễ | Ngưỡng SLA |
| **Driver bổ trợ** | Phiên đủ điều kiện, đơn hoàn tất, AOV | Giải thích chênh doanh thu | Prior/cấp kênh |

Không nên có **một KPI North Star duy nhất** rồi ẩn hết mọi hệ quả khác. Nếu doanh thu tăng nhờ giảm giá quá sâu và giao trễ, đó có thể không phải thành tích bền vững. Bộ KPI cốt lõi cần **kết quả + khả năng giải thích + guardrail**, phù hợp nguồn lực của người dùng.

Mỗi KPI chính nên có **mốc mục tiêu và quy tắc phản ứng**. Ví dụ (ngưỡng hoàn toàn giả định cho bài học):

- Doanh thu thuần: đạt ≥ kế hoạch của kỳ được chọn.
- Biên lợi nhuận gộp: ≥ **28%** theo chính sách đã duyệt.
- Tỷ lệ chuyển đổi phiên: ≥ **3,5%**.
- Tỷ lệ hoàn theo giá trị: ≤ **4%**.
- Tỷ lệ giao đúng hẹn: ≥ **95%**.

**Ngưỡng không tự sinh từ số đẹp.** Thực tế phải dựa vào mục tiêu kinh doanh, biến động lịch sử, quy mô mẫu, cam kết vận hành và sự chấp thuận của chủ KPI. Không nên thay ngưỡng sau khi nhìn thấy kết quả Actual chỉ để biến cảnh báo thành đạt.

## 8. Tình huống xuyên suốt: chọn và đọc dashboard tháng 11/2026

Một doanh nghiệp thương mại điện tử giả định muốn trưởng kênh ra quyết định đầu tháng 12. Hai nhóm nguồn truy cập: **Organic** (tự nhiên) và **Paid** (trả phí). Mọi dữ liệu bên dưới là **bài tập mô phỏng**, không phải benchmark của thị trường.

**Hợp đồng phạm vi đã chốt:**

- Kỳ báo cáo: **tháng 11/2026 theo `Asia/Ho_Chi_Minh`**.
- Dữ liệu bán: đơn `completed`, nguồn đã loại trùng; doanh thu gộp, giảm giá và hoàn đã duyệt theo quy tắc ngày sự kiện; toàn bộ là **triệu VND chưa VAT**.
- `eligible_sessions`: phiên truy cập trong kỳ đã loại bot và các phiên không đủ điều kiện theo chính sách.
- `converted_sessions`: phiên có **ít nhất một giao dịch mua hoàn tất trong phiên đó**; một phiên có thể chứa hơn một đơn, vì vậy **không đồng nhất** converted sessions với số đơn.
- `eligible_deliveries_due`: số giao hàng đến hạn trong tháng; `on_time_deliveries` là số giao đúng hẹn trong tập đó, không dùng số đơn bán làm mẫu số.
- `adjusted_COGS`: giá vốn đã được tài chính phân bổ/điều chỉnh nhất quán với doanh thu thuần và hoàn tiền trong phạm vi ví dụ.
- Đã có xác nhận **nguồn đầy đủ, logic KPI thống nhất và đối soát đạt** tại mốc **07:30 ngày 01/12/2026, giờ Việt Nam**. Nếu điều kiện này không đạt, các KPI phải được gắn trạng thái tạm thay vì gọi là cuối kỳ.

### 8.1. Bộ dữ liệu đầu vào

| Chỉ tiêu | Organic | Paid | **Tổng** |
|---|---:|---:|---:|
| Phiên đủ điều kiện | 20.000 | 10.000 | **30.000** |
| Phiên có mua hoàn tất | 580 | 380 | **960** |
| Đơn hoàn tất | 600 | 400 | **1.000** |
| Doanh thu gộp (triệu VND) | 480 | 380 | **860** |
| Giảm giá (triệu VND) | 30 | 40 | **70** |
| Hoàn được duyệt (triệu VND) | 15 | 25 | **40** |
| Giá vốn đã điều chỉnh (triệu VND) | 300 | 250 | **550** |
| Giao đến hạn | 580 | 390 | **970** |
| Giao đúng hẹn | 551 | 351 | **902** |

Kế hoạch doanh thu thuần đã phê duyệt tháng 11 là **780 triệu VND**; tháng trước theo cùng định nghĩa có doanh thu thuần **710 triệu VND**. Các ngưỡng KPI minh họa ở phần 7 áp dụng cho tổng kỳ.

### 8.2. Tính đúng từng KPI

```text
Sales after discount = Gross - Discount
                     = 860 - 70 = 790 triệu VND

Net sales = Gross - Discount - Approved refunds
          = 860 - 70 - 40 = 750 triệu VND

Chênh Plan = 750 - 780 = -30 triệu VND
Chênh Plan % = -30 / 780 × 100% ≈ -3,85%
Tỷ lệ đạt Plan = 750 / 780 × 100% ≈ 96,15%

Tăng so tháng trước = 750 - 710 = +40 triệu VND
Tăng trưởng so tháng trước = 40 / 710 × 100% ≈ +5,63%

Biên lợi nhuận gộp = (750 - 550) / 750 × 100%
                   ≈ 26,67%

Tỷ lệ chuyển đổi phiên = 960 / 30.000 × 100%
                       = 3,20%

Tỷ lệ hoàn theo giá trị = 40 / 790 × 100%
                        ≈ 5,06%

Tỷ lệ giao đúng hẹn = 902 / 970 × 100%
                     ≈ 92,99%

AOV bán trước hoàn = 790.000.000 / 1.000
                   = 790.000 VND/đơn
```

**Không gọi 790.000 VND/đơn là “AOV doanh thu thuần sau hoàn”**: tử số trong định nghĩa trên là bán sau giảm giá **trước hoàn**. Khi một khoản hoàn thuộc đơn tháng cũ nhưng được duyệt tháng này, việc chia thuần theo ngày sự kiện cho số đơn mới của tháng có thể cho một chỉ số khó diễn giải; vì vậy dùng AOV bán trước hoàn hoặc thiết kế chỉ số cohort riêng.

### 8.3. Dashboard cần làm nổi bật điều gì?

| KPI | Actual | Mốc | Kết luận theo ngưỡng minh họa |
|---|---:|---:|---|
| **Doanh thu thuần** | **750 triệu VND** | Plan 780 triệu | **Thiếu 30 triệu (−3,85%)** dù tăng +5,63% so tháng trước |
| **Biên lợi nhuận gộp** | **26,67%** | ≥ 28% | Dưới ngưỡng |
| **Tỷ lệ chuyển đổi** | **3,20%** | ≥ 3,5% | Dưới ngưỡng |
| **Tỷ lệ hoàn theo giá trị** | **5,06%** | ≤ 4% | Vượt trần |
| **Giao đúng hẹn** | **92,99%** | ≥ 95% | Dưới SLA |

Đây là thông điệp người quản lý cần đọc trước: **doanh thu tăng so tháng trước nhưng chưa đạt kế hoạch; đồng thời biên, chất lượng hoàn và giao hàng cần chú ý**. Nếu màn hình chỉ xếp hạng kênh theo doanh thu, ba điểm rủi ro phía sau sẽ dễ bị che khuất.

### 8.4. Đọc sâu theo kênh để hình thành giả thuyết

| Driver / guardrail | Organic | Paid | Cách đọc |
|---|---:|---:|---|
| Doanh thu thuần | **435 triệu** | **315 triệu** | Organic đóng góp tuyệt đối lớn hơn |
| Chuyển đổi phiên | **2,90%** | **3,80%** | Paid chuyển đổi phiên cao hơn |
| Biên lợi nhuận gộp | **31,03%** | **20,63%** | Paid có biên thấp hơn |
| Hoàn / bán sau giảm giá | **3,33%** | **7,35%** | Paid có tỷ lệ hoàn theo giá trị cao hơn |
| Giao đúng hẹn | **95,00%** | **90,00%** | Paid thấp hơn ngưỡng 95% |
| Đơn hoàn tất | 600 | 400 | Không suy ra trực tiếp từ số phiên chuyển đổi |

Kiểm chứng nhanh:

```text
Organic net = 480 - 30 - 15 = 435 triệu
Paid net    = 380 - 40 - 25 = 315 triệu
Total net   = 435 + 315 = 750 triệu

Organic margin = (435 - 300) / 435 ≈ 31,03%
Paid margin    = (315 - 250) / 315 ≈ 20,63%

Organic refund rate = 15 / (480 - 30) ≈ 3,33%
Paid refund rate    = 25 / (380 - 40) ≈ 7,35%

Organic on-time = 551 / 580 = 95,00%
Paid on-time    = 351 / 390 = 90,00%
Total on-time   = (551+351) / (580+390) ≈ 92,99%
```

**Đọc với kỷ luật:** kênh Paid có tỷ lệ chuyển đổi cao hơn nhưng biên thấp và hoàn/giao xấu hơn. Điều này **gợi ý cần kiểm tra chất lượng đơn, nhóm sản phẩm, chính sách giảm giá hoặc điều kiện giao hàng**; nó **không chứng minh** quảng cáo là nguyên nhân. Cần drill-down và kiểm tra nhóm khách/sản phẩm/thời điểm để xác nhận.

## 9. Thứ tự ưu tiên thông tin: từ mục tiêu tới hành động

Không có một vị trí “góc trên bên trái luôn tốt nhất” áp dụng cho mọi thiết bị và cách đọc. Nguyên tắc hữu ích hơn là **đảm bảo thứ tự nhìn và điều hướng** phản ánh mức quan trọng trong bối cảnh người dùng: phần nào cần đọc đầu tiên phải có nhãn rõ, kích thước phù hợp và nằm trên luồng đọc chính.

### 9.1. Một bố cục một trang theo lớp

```text
┌──────────────────────────────────────────────────────────────┐
│ Dashboard kinh doanh trực tuyến | Tháng 11/2026             │
│ Dữ liệu chốt 01/12 07:30 VN | Phạm vi: Organic + Paid       │
├──────────────────────────────────────────────────────────────┤
│ KẾT LUẬN: Chưa đạt Plan dù tăng so tháng trước; biên thấp   │
├──────────────────────────────────────────────────────────────┤
│ DOANH THU THUẦN: 750 tr | Plan: 780 tr | -30 tr (-3,85%)    │
│ So tháng trước: +5,63%   | Biên lợi nhuận gộp: 26,67%      │
├──────────────────────────────────────────────────────────────┤
│ GUARDRAILS: Hoàn 5,06% > 4% | Đúng hẹn 92,99% < 95%        │
├──────────────────────────────────────────────────────────────┤
│ DRIVER: Chuyển đổi 3,20% | 960 phiên mua / 30.000 phiên    │
│ Phân tách Organic / Paid, xu hướng theo ngày, nhóm sản phẩm  │
├──────────────────────────────────────────────────────────────┤
│ BẢNG ĐIỀU TRA: kênh → nhóm hàng → sản phẩm/đơn hợp lệ       │
│ Mỗi hàng: Actual, Plan nếu có, Margin, Refund, SLA           │
└──────────────────────────────────────────────────────────────┘
```

Bố cục minh họa trên có **một kết quả chính**, các guardrail **không bị giấu**, driver ở vùng kế tiếp và chi tiết phục vụ điều tra ở cuối. Không cần 20 thẻ KPI để làm rõ một tình huống kinh doanh.

### 9.2. Mỗi cấp trả lời một câu

| Cấp | Nội dung | Người dùng nên biết sau khi đọc |
|---|---|---|
| **Định danh và chất lượng** | Tên trang, kỳ, phạm vi, dữ liệu đến khi nào, trạng thái chốt | Có đang đọc đúng phiên/kỳ không? |
| **Outcome** | Actual, Plan/Prior, Δ tuyệt đối và %, đơn vị | Đạt mục tiêu chưa? Độ lớn chênh lệch? |
| **Guardrail** | Biên, hoàn, giao đúng hẹn với ngưỡng | Có rủi ro khiến tăng trưởng không bền vững không? |
| **Driver** | Chuyển đổi, số phiên, số đơn, AOV, xu hướng | Yếu tố nào cần điều tra trước? |
| **Diagnostic/drill** | Bảng kênh, SKU, cửa hàng, sự kiện, bộ lọc | Đối tượng cụ thể nào cần hành động? |
| **Giải thích và truy vết** | Công thức KPI, nguồn, phiên bản, liên hệ chủ số liệu | Làm sao kiểm chứng hoặc xử lý ngoại lệ? |

**Không đồng nghĩa** mỗi cấp bắt buộc là một khối ngang riêng; trên màn hình nhỏ có thể dùng cấu trúc dọc, trên màn hình lớn có thể bố trí nhiều cột. Điều quan trọng là **thứ tự trong trải nghiệm đọc và sử dụng** vẫn rõ ràng.

## 10. Chọn hình thức trực quan theo câu hỏi, không theo độ bắt mắt

| Câu hỏi | Biểu diễn gợi ý | Không nên làm |
|---|---|---|
| Actual có đạt mục tiêu? | KPI + Plan + chênh tuyệt đối/%; thanh tiến độ có nhãn | Một con số lớn không có mốc |
| Tháng nào bắt đầu lệch? | Đường xu hướng Actual/Plan theo thời gian với đơn vị rõ | Ghép các kỳ khác grain lên cùng đường |
| Kênh nào đóng góp chênh? | Thanh ngang xếp hạng, bảng có Δ VND và Δ% | Chỉ dùng tỷ lệ % khiến nhóm rất nhỏ được thổi phồng |
| Vì sao chênh tổng? | Waterfall với các driver được đối soát | Cộng driver trùng nghĩa, không khớp tổng |
| Chuyển đổi giảm ở bước nào? | Funnel/phân bước với mẫu số xác định | So các bước có cohort khác nhau |
| Nhóm nào vượt ngưỡng? | Bảng ngoại lệ có ngưỡng, dấu và trạng thái | Màu đỏ/xanh nhưng không ghi ngưỡng |
| Cơ cấu tỷ trọng ra sao? | Thanh xếp chồng 100% khi các nhóm loại trừ nhau | Biểu đồ tròn có quá nhiều lát hoặc nhóm chồng lấn |
| Cần xem giao dịch gì? | Bảng chi tiết có tìm kiếm và lọc, quyền truy cập | Ở trang đầu liệt kê hàng nghìn giao dịch |

**Không sử dụng hình thức thay thế phép toán đúng.** Ví dụ cột tỷ lệ hoàn theo kênh không được lấy trung bình để thành “tổng tỷ lệ hoàn”, và tổng khách duy nhất qua ngày không được SUM từ các daily distinct counts. Biểu đồ trông cân đối vẫn có thể sai nếu measure sai grain.

### 10.1. Quy tắc định dạng và khả năng tiếp cận

- Đặt **đơn vị trong nhãn**: `Doanh thu thuần (triệu VND)`, `Tỷ lệ hoàn (%)`, `Số đơn`.
- Hiển thị **dấu âm và dấu dương** khi giúp so sánh; `−3,85%` khác `3,85%`.
- Dùng số chữ số thập phân hợp lý: tiền triệu có thể 0–2 chữ số; tỷ lệ thường 1–2 chữ số. **Tính toán bằng giá trị chưa làm tròn**.
- Phân biệt **% thay đổi** và **điểm phần trăm**: chuyển đổi tăng từ 3% lên 4% là **+1 điểm phần trăm**, tăng **33,33% tương đối**.
- Không dùng **màu đơn độc** để nói tốt/xấu: kèm nhãn “Dưới Plan”, “Vượt ngưỡng”, “Chưa nhận nguồn”; bảo đảm tương phản và thao tác bàn phím.
- Tránh trục biểu đồ bị cắt hoặc hai trục với quy mô khác nhau khiến mức biến động được phóng đại. Khi trục không bắt đầu từ 0 đối với cột, cần đặc biệt thận trọng với cảm giác độ lớn.
- Giữ nhãn thời gian rõ: `11/2026 (tháng kinh doanh VN)`, không để chuỗi `11/12` mơ hồ giữa ngày và tháng.
- Khi chuyển đơn vị nghìn/triệu/tỷ, chuyển **toàn bộ cột** theo cùng một quy tắc, không làm người dùng tưởng tổng 750 đang cùng đơn vị với từng giao dịch 750.000.

## 11. Bộ lọc, phân cấp và drill-down có chủ đích

Một dashboard không nên yêu cầu người dùng điều chỉnh năm bộ lọc mới đọc được KPI chính. Thiết kế bộ lọc theo câu hỏi:

1. **Kỳ**: mặc định kỳ gần nhất đã đạt tiêu chí chất lượng; khi chọn tháng khác, Plan và Prior phải đổi theo.
2. **Phạm vi**: kênh, cửa hàng, vùng, nhóm sản phẩm; chỉ những chiều mà KPI có thể phân rã hợp lệ.
3. **So sánh**: Actual–Plan hay Actual–Prior được ghi rõ; tránh đổi âm thầm giữa hai mẫu số.
4. **Cấp mở sâu**: từ tổng → kênh → nhóm hàng → SKU/đơn đã được cấp quyền.
5. **Trạng thái dữ liệu**: đã chốt/chưa chốt/thiếu nguồn, với cách xử lý công bố được duyệt.

### 11.1. Bộ lọc phải nhất quán giữa các thẻ

Nếu bộ lọc chọn Paid, doanh thu, margin, hoàn và SLA phải cùng thể hiện **phạm vi Paid** theo quy tắc quy thuộc nguồn đã duyệt. Nếu một KPI không hỗ trợ cấp lọc đó, nó phải có nhãn rõ hoặc bị ẩn với giải thích; **không tái sử dụng tổng toàn công ty dưới nhãn Paid**.

Khi kênh đang không có kế hoạch riêng, đừng tính `Actual Paid − Plan toàn công ty` rồi đặt tên chênh kênh. Phải có **Plan được phân bổ hợp lệ** hoặc hiển thị “Không có Plan cấp kênh”.

### 11.2. Drill-through không được làm lộ thông tin ngoài quyền

Một quản lý vùng có thể xem tổng vùng, nhưng không mặc định có quyền tải danh sách khách hàng với email/số điện thoại. Cần kiểm tra **row-level security**, quyền xuất tệp, quyền theo nhóm và cấp chi tiết khi drill. **RLS của dashboard không tự đảm bảo một tệp Excel đã tải xuống tiếp tục được phân quyền**.

### 11.3. Ngữ cảnh khi đi sâu

Luôn giữ dấu đường đi, ví dụ: `Tháng 11/2026 → Paid → Nhóm điện tử → SKU-A`, cùng vùng so sánh và mốc dữ liệu. Cho phép quay lại cấp trên mà không đánh mất bộ lọc. Khi ở cấp SKU, đối chiếu doanh thu SKU và chênh giá chỉ có nghĩa nếu nguồn đã có định nghĩa chi tiết tương ứng.

## 12. Thiết kế cảnh báo và trạng thái dữ liệu trước khi gọi một KPI là “đúng”

Một KPI có con số hợp lệ về cú pháp vẫn có thể **không đáng dùng** vì một nguồn chưa đến, thay định nghĩa hoặc bản refresh đang lỗi.

### 12.1. Các trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Cách trình bày |
|---|---|---|
| `VERIFIED` | Đã đủ nguồn, đối soát đạt, nằm trong kỳ/phiên công bố | Hiển thị KPI và mốc xác minh |
| `PARTIAL` | Chỉ nhận được một phần cửa hàng/kênh/dữ liệu | Gắn nhãn **Tạm, chưa đủ phạm vi**; không trình bày là tổng cuối |
| `PENDING` | Chưa đến thời điểm nguồn chốt hoặc đang xử lý | Nêu thời điểm dự kiến có nguồn theo SLA (nếu đã xác nhận) |
| `FAILED_CHECK` | Sai đối soát, vi phạm khóa hoặc schema | Chặn KPI chính thức, hiển thị vấn đề theo quyền |
| `STALE` | Bản được duyệt cũ hơn kỳ cần cập nhật | Hiển thị ngày dữ liệu thực và thông báo |
| `NOT_APPLICABLE` | KPI không có nghĩa ở phạm vi hoặc cấp lọc này | N/A, không điền 0 |

**Một chỉ số thật sự bằng 0** chỉ được hiển thị 0 nếu dữ liệu của đối tượng/kỳ đã xác nhận đầy đủ và không phát sinh hoạt động theo định nghĩa. Một cửa hàng không có dòng giao dịch do file chưa tới **không phải doanh thu 0**.

### 12.2. Chất lượng là phần của thứ tự ưu tiên

Thông tin “dữ liệu chốt 07:30, 100% nguồn dự kiến đã nhận, đối soát PASS” không nhất thiết cần là thẻ KPI lớn ngang doanh thu, nhưng phải nằm ở vị trí người đọc **không bỏ qua trước khi quyết định**. Khi nguồn lỗi, trạng thái chất lượng phải nổi bật hơn kết luận kinh doanh chưa đủ căn cứ.

Quy tắc cảnh báo cần xác định:

- **Điều kiện:** so mức cảnh báo với mục tiêu hay ngưỡng theo từng kỳ và phạm vi.
- **Bằng chứng:** số lượng bản ghi, nguồn, chênh tiền và thời điểm.
- **Mức trọng yếu:** chênh nhỏ ở nhóm ít giao dịch khác với mất hẳn một kênh chính.
- **Người nhận:** chủ KPI, chủ dữ liệu, người vận hành hay người có quyền xử lý.
- **Hành động:** điều tra nguồn, chạy lại, điều chỉnh vận hành hoặc theo dõi tiếp.
- **Lịch sử:** cảnh báo đã xác nhận và xử lý không nên bị xóa mất; cần trạng thái và thời điểm đóng.

Đừng gửi cảnh báo chỉ vì chỉ số biến động một vài phần trăm trong mẫu rất nhỏ. Cân nhắc quy mô mẫu, biến động thường gặp, độ nhạy kỳ và chi phí hành động sai.

## 13. Tránh tính tỷ lệ sai ở tổng, nhóm và kỳ

Đối với KPI tỷ lệ, **cách hiển thị có thể đổi theo cấp lọc nhưng định nghĩa toán học không được đổi**.

Giả sử hai kênh từ phần 8:

| KPI | Organic | Paid | **Tổng đúng** |
|---|---:|---:|---:|
| Chuyển đổi phiên | `580/20.000 = 2,90%` | `380/10.000 = 3,80%` | `960/30.000 = 3,20%` |
| Hoàn theo giá trị | `15/450 ≈ 3,33%` | `25/340 ≈ 7,35%` | `40/790 ≈ 5,06%` |
| Đúng hẹn | `551/580 = 95%` | `351/390 = 90%` | `902/970 ≈ 92,99%` |

Các phép tính **(2,90% + 3,80%)/2 = 3,35%**, **(3,33% + 7,35%)/2 = 5,34%**, hay **(95% + 90%)/2 = 92,5%** đều **khác tổng đúng** vì mẫu số của các kênh khác nhau. Tại cấp toàn kỳ, phải **SUM tử số và SUM mẫu số**, sau đó chia.

### 13.1. Tỷ lệ có mẫu số bằng 0

Nếu trong một kỳ không có phiên đủ điều kiện, conversion rate là **không xác định**, không tự gán 0%. Nếu không có giao hàng đến hạn, tỷ lệ đúng hẹn là **N/A**, không phải 100% chỉ vì không có đơn trễ.

### 13.2. Khách hàng duy nhất và snapshot

Không cộng `daily_unique_customers` để ra số khách duy nhất tháng vì cùng khách có thể xuất hiện nhiều ngày. Với tồn kho cuối ngày, không SUM tồn ngày này và ngày khác để ra tồn tháng; cần chọn snapshot cuối kỳ hoặc định nghĩa tồn bình quân phù hợp.

Dashboard phải dùng measure có đúng loại phép tổng hợp, ngay cả khi con số không trực tiếp xuất hiện trên trang đầu. Một KPI cốt lõi sai ở cấp tổng có thể làm sai mọi quyết định sau đó.

## 14. Ví dụ tổ chức lớp dữ liệu và measure cho dashboard

Dashboard không nên để từng biểu đồ tự viết lại cách tính KPI. Cần lớp dữ liệu chuẩn, các dimension chung và semantic measure được quản lý.

| Bảng | Grain | Trường minh họa | Trách nhiệm |
|---|---|---|---|
| `fact_sales_line` | Một dòng hàng bán hợp lệ | `gross_amount_vnd`, `discount_vnd`, `order_key` | Dùng cho tiền bán/đơn sau khi dedupe |
| `fact_refund_event` | Một sự kiện hoàn | `approved_refund_vnd`, `approval_date`, `source_refund_id` | Trừ tiền hoàn theo kỳ đã duyệt |
| `fact_session_daily` | Ngày × kênh nếu đã tổng hợp an toàn | `eligible_sessions`, `converted_sessions` | Tử/mẫu chuyển đổi đúng định nghĩa |
| `fact_delivery_due_daily` | Ngày đến hạn × kênh | `eligible_due`, `on_time_due` | Tử/mẫu SLA giao hàng |
| `fact_cost_adjusted_daily` | Ngày × kênh theo quy tắc kế toán đã chốt | `adjusted_cogs_vnd` | Tính biên trên cơ sở tương thích |
| `fact_plan_month` | Tháng × phạm vi được duyệt × phiên Plan | `planned_net_vnd`, `plan_version` | Đánh giá mục tiêu, tránh nhân khi drill |
| `dim_date`, `dim_channel` | Ngày/kênh và thuộc tính phân loại | `business_date`, `channel_id` | Bộ lọc và quy tắc thời gian chung |
| `data_quality_control` | Kỳ × nguồn × phạm vi | `expected`, `received`, `verified`, `as_of` | Gate công bố và trạng thái |

Không JOIN các fact khác grain vào cùng một tập bản ghi rồi `SUM` tiền và số phiên; việc này có thể **nhân doanh thu** theo số phiên hoặc số giao hàng. Tổng hợp từng fact ở grain mục tiêu, hoặc để semantic model sử dụng dimension chung với quan hệ được kiểm soát.

### 14.1. SQL minh họa kiểm tra KPI theo một kênh/kỳ

Giả sử đã có **bảng phục vụ báo cáo được kiểm tra đầy đủ** `mart_channel_monthly`, một dòng duy nhất cho mỗi (`month_start`, `channel_id`) trong một phiên dữ liệu. Cột tiền là DECIMAL chính xác cùng VND, các khoản hoàn và giá vốn đã được ghi theo cùng hợp đồng:

```sql
SELECT
    month_start,
    channel_id,
    gross_sales_vnd
      - discount_vnd
      - approved_refunds_vnd AS net_sales_vnd,
    completed_orders,
    (gross_sales_vnd - discount_vnd)
      / NULLIF(completed_orders, 0) AS aov_sales_vnd,
    100.0 * converted_sessions
      / NULLIF(eligible_sessions, 0) AS conversion_pct,
    100.0 * approved_refunds_vnd
      / NULLIF(gross_sales_vnd - discount_vnd, 0)
      AS refund_rate_pct,
    100.0 * on_time_due
      / NULLIF(eligible_due, 0) AS on_time_pct
FROM mart_channel_monthly
WHERE month_start = DATE '2026-11-01';
```

Đoạn SQL này minh họa **một lớp phục vụ đã hoàn chỉnh**, không phải cách tự tạo dữ liệu gốc bằng JOIN. Việc chia số nguyên có thể khác giữa các hệ SQL; `100.0` biểu diễn ý định dùng số thập phân cho tỷ lệ, và `NULLIF` phòng mẫu số bằng 0. Trong triển khai, nên đặt giá trị theo ngữ nghĩa đã duyệt và kiểm tra kiểu NUMERIC/DECIMAL.

**Không dùng `AVG(conversion_pct)` để tính tỷ lệ toàn kênh.** Tính lại từ tổng `converted_sessions` và `eligible_sessions` ở cấp tổng. Nếu bảng mart thiếu một tháng/kênh, câu truy vấn này không thể tự biết; phải dùng bảng kiểm soát nguồn và tập kỳ vọng trước khi công bố.

### 14.2. DAX minh họa khi dùng Power BI

Giả sử dữ liệu đã được căn grain và cột liên quan nằm trong `FactChannelMonthly`:

```dax
Eligible Sessions =
SUM ( FactChannelMonthly[eligible_sessions] )

Converted Sessions =
SUM ( FactChannelMonthly[converted_sessions] )

Conversion Rate =
DIVIDE ( [Converted Sessions], [Eligible Sessions] )

Net Sales VND =
SUM ( FactChannelMonthly[gross_sales_vnd] )
  - SUM ( FactChannelMonthly[discount_vnd] )
  - SUM ( FactChannelMonthly[approved_refunds_vnd] )

Refund Rate =
DIVIDE (
    SUM ( FactChannelMonthly[approved_refunds_vnd] ),
    SUM ( FactChannelMonthly[gross_sales_vnd] )
      - SUM ( FactChannelMonthly[discount_vnd] )
)
```

`DIVIDE` trả về blank khi không thể chia, trừ khi mô hình chỉ định giá trị thay thế phù hợp. Đừng tự biến blank thành 0 khi thiếu nguồn. Nếu bảng fact chứa nhiều `data_version` cho một kỳ hoặc nhiều phiên kế hoạch, phải lọc **một phiên dữ liệu được chọn**; nếu không `SUM` có thể nhân số.

## 15. Triển khai ưu tiên thông tin trên Excel, Power BI, Tableau và Looker

| Công cụ | Cách thể hiện bộ KPI và mức ưu tiên | Điểm cần kiểm thử |
|---|---|---|
| **Excel / Power Query** | Sheet `Tổng quan` chứa vài thẻ kết quả, biểu đồ xu hướng và bảng kênh; sheet nguồn/mapping/đối soát riêng | Refresh, công thức, tham chiếu ô, kiểu ngày/tiền, quyền khi chia sẻ tệp |
| **Power BI** | Trang Overview theo thứ tự kết luận → outcome → guardrail → driver; trang Drill bằng Matrix, biểu đồ và drill-through | Filter context, RLS, Plan khác grain, DAX ratio, trạng thái dữ liệu |
| **Tableau** | Dashboard có KPI summary, bộ lọc kỳ/kênh, hành động để xem vùng hoặc sản phẩm | LOD, join/relationship, tổng của tỷ lệ, cấp lọc và quyền |
| **Looker** | Bộ measure chuẩn trong mô hình ngữ nghĩa; trang dashboard tập trung KPI và khám phá qua Explore | Khóa/grain, fanout từ JOIN, cache/freshness, so Plan, phân quyền |

Không nên để **mỗi công cụ tự định nghĩa “doanh thu thuần” riêng**. Nếu hệ thống đã có lớp semantic hoặc bảng dữ liệu chuẩn, các trang Excel/Power BI/Tableau/Looker phải bám cùng từ điển, cùng phiên KPI và cùng quy tắc phân quyền.

**Đặc biệt khi làm trang đầu trên điện thoại:** giảm số thẻ nằm cạnh nhau, ưu tiên một kết quả chính rồi các cảnh báo và driver theo chiều dọc. Tránh yêu cầu người dùng cuộn ngang một bảng 20 cột để tìm chênh kế hoạch. Kiểm tra khi màn hình thu nhỏ: nhãn, số âm, ngưỡng, thời điểm dữ liệu và thao tác drill vẫn phải đọc/nhấn được.

## 16. Kiểm thử hiệu quả của dashboard với người sử dụng thực

Độ đúng kỹ thuật chưa đủ; dashboard phải **giúp người đọc phát hiện và hành động**. Trước khi công bố, chạy thử với tình huống cụ thể thay vì chỉ hỏi “trang này có đẹp không?”.

### 16.1. Năm bài thử sử dụng

| Thử nghiệm | Yêu cầu đối với người dùng | Dấu hiệu thành công |
|---|---|---|
| **Nhận biết mục tiêu** | “Trong vài giây, cho biết doanh thu đạt Plan chưa?” | Chỉ đúng 750 so 780 triệu, −3,85% |
| **Nhận biết rủi ro** | “Có chỉ số nào đáng lo dù doanh thu tăng?” | Nhìn thấy margin, hoàn và SLA |
| **Tìm nơi điều tra** | “Kênh nào cần kiểm tra hoàn/giao hàng trước?” | Xác định Paid theo ngưỡng và số liệu |
| **Hiểu phạm vi** | “Đây là kỳ nào, nguồn đã chốt chưa?” | Nêu được tháng 11/2026, as-of và status |
| **Kiểm tra quyền và xuất dữ liệu** | “Đăng nhập vai trò giới hạn, drill và xuất file” | Không xem/tải dữ liệu ngoài quyền |

Có thể đo thời gian trả lời, tỷ lệ trả lời đúng, số lần phải mở các trang phụ, số lỗi hiểu tỷ lệ và phản hồi về khả năng hành động. **Mục tiêu thời gian** nên được đặt theo người dùng và tác vụ thực, không coi một con số phổ quát là tiêu chuẩn cho mọi dashboard.

### 16.2. Nghiệm thu dữ liệu và vận hành

- Chạy đối soát doanh thu, hoàn, giá vốn, số đơn, số phiên và số giao hàng ở cùng kỳ/phạm vi.
- Thử dữ liệu **tháng chỉ có hoàn tiền**; doanh thu có thể âm, không được ẩn nhóm hoặc ép thành 0.
- Thử **một nguồn chưa đến**; dashboard phải hiện trạng thái chưa đầy đủ, không tự nhận 0.
- Thử Plan bằng 0, mẫu số conversion/delivery bằng 0, kỳ không có Plan và KPI chỉ hỗ trợ một cấp.
- Thử nguồn gửi trùng batch, chỉnh giao dịch kỳ cũ hoặc hoàn đến muộn; số liệu phải cập nhật đúng kỳ và có dấu vết.
- Thử bộ lọc Paid/Organic và mức tổng; các tỷ lệ phải tính lại bằng tử/mẫu, số tiền không nhân khi JOIN.
- Thử mốc cập nhật trễ, cache, refresh thất bại và vai trò có quyền khác nhau.

### 16.3. Điều chỉnh ưu tiên theo hiệu quả quyết định

Sau một vài chu kỳ, hỏi người dùng **họ đã thực sự sử dụng KPI nào để quyết định, còn phải mở báo cáo ngoài nào và thường bỏ lỡ cảnh báo gì**. Một chỉ số có điểm rubric cao nhưng liên tục không dẫn tới quyết định có thể được hạ cấp; một chỉ số guardrail mới phát hiện sự cố quan trọng có thể được nâng cấp.

Lưu các thay đổi về **thứ tự, tên, định nghĩa KPI, ngưỡng và nguồn** với ngày hiệu lực. Không lén sửa công thức metric trong khi giữ nguyên nhãn rồi so với lịch sử như thể không có thay đổi.

## 17. Bài thực hành: chọn KPI và thiết kế ưu tiên cho một dashboard mới

**Tình huống độc lập**, không cộng dữ liệu với phần 8. Một nhóm thương mại điện tử xây dashboard cho quản lý hai kênh **Organic** và **Paid** vào cuối tháng **12/2026**. Người quản lý cần xác định **đạt kế hoạch không**, **kênh nào nên điều tra chất lượng đơn/giao hàng** và **có dữ liệu đủ tin để quyết định không**.

**Giả định đã xác minh:** nguồn đã chốt đủ kỳ theo giờ Việt Nam, không có bản ghi trùng. Doanh thu là **triệu VND chưa VAT**; khoản hoàn được duyệt trong kỳ, giá vốn đã điều chỉnh cùng phạm vi. Converted session là phiên đủ điều kiện có ít nhất một mua hoàn tất trong phiên, không đồng nhất với số đơn. Giao đúng hẹn xét **giao đến hạn trong kỳ**. Plan doanh thu thuần tháng 12 là **450 triệu**; doanh thu thuần tháng 11 cùng định nghĩa là **400 triệu**.

| Chỉ tiêu | Organic | Paid |
|---|---:|---:|
| Phiên đủ điều kiện | 12.000 | 8.000 |
| Phiên có mua hoàn tất | 420 | 280 |
| Đơn hoàn tất | 450 | 300 |
| Doanh thu gộp (triệu VND) | 270 | 240 |
| Giảm giá (triệu VND) | 20 | 30 |
| Hoàn được duyệt (triệu VND) | 10 | 20 |
| Giá vốn đã điều chỉnh (triệu VND) | 168 | 145 |
| Giao đến hạn | 400 | 275 |
| Giao đúng hẹn | 380 | 240 |

**Ngưỡng minh họa** để báo cáo: biên lợi nhuận gộp ≥ 28%, tỷ lệ hoàn theo giá trị ≤ 5%, giao đúng hẹn ≥ 94%, tỷ lệ chuyển đổi phiên ≥ 3,4%. Đây chỉ là ngưỡng bài tập.

### Yêu cầu

1. Viết **một câu quyết định** cho quản lý hai kênh; chọn **tối đa sáu** chỉ số ở tầng cốt lõi, có outcome, driver và guardrail. Đặt tên/đơn vị rõ.
2. Tính doanh thu thuần, chênh Plan (VND và %), tăng trưởng so tháng trước, biên lợi nhuận gộp, conversion, tỷ lệ hoàn, tỷ lệ giao đúng hẹn và AOV bán trước hoàn **ở cấp tổng**.
3. Tính doanh thu thuần, tỷ lệ hoàn và tỷ lệ đúng hẹn theo **Organic/Paid**, cho biết kênh nào cần kiểm tra chất lượng trước và lý do.
4. Đề xuất thứ tự phần đầu trang và phần mở sâu. Phải cho người dùng nhìn thấy **nguồn đã chốt** và **các ngưỡng**.
5. Giải thích vì sao không lấy trung bình đơn giản tỷ lệ giao đúng hẹn hai kênh hoặc cộng số đơn từ các phiên có mua.
6. Nếu file Paid tháng 12 **chưa đến**, chỉ Organic được xác nhận đầy đủ, hãy đề xuất cách hiển thị và nêu có được công bố tổng doanh thu thuần như đã chốt hay không.
7. Đề xuất tối thiểu **năm bài kiểm thử** trước khi triển khai trên Excel, Power BI, Tableau hoặc Looker.

### Gợi ý tự đối chiếu

**Tính tổng:**

```text
Eligible sessions = 12.000 + 8.000 = 20.000
Converted sessions = 420 + 280 = 700
Completed orders = 450 + 300 = 750

Gross = 270 + 240 = 510 triệu VND
Discount = 20 + 30 = 50 triệu VND
Approved refund = 10 + 20 = 30 triệu VND
Adjusted COGS = 168 + 145 = 313 triệu VND
Net = 510 - 50 - 30 = 430 triệu VND

Plan gap = 430 - 450 = -20 triệu VND
Plan gap % = -20 / 450 × 100% ≈ -4,44%
Prior growth = (430 - 400) / 400 × 100% = +7,50%

Gross margin = (430 - 313) / 430 × 100% ≈ 27,21%
Conversion = 700 / 20.000 × 100% = 3,50%
Refund rate = 30 / (510 - 50) × 100% ≈ 6,52%
On-time rate = (380 + 240) / (400 + 275) × 100%
             = 620 / 675 × 100% ≈ 91,85%

AOV_sales = (510 - 50) × 1.000.000 / 750
          ≈ 613.333,33 VND/đơn
```

**Theo kênh:**

| KPI | Organic | Paid |
|---|---:|---:|
| Doanh thu thuần | **240 triệu** (`270−20−10`) | **190 triệu** (`240−30−20`) |
| Tỷ lệ hoàn theo giá trị | **4,00%** (`10/250`) | **9,52%** (`20/210`) |
| Giao đúng hẹn | **95,00%** (`380/400`) | **87,27%** (`240/275`) |
| Chuyển đổi phiên | **3,50%** (`420/12.000`) | **3,50%** (`280/8.000`) |

**Diễn giải:** doanh thu tháng 12 tăng so tháng trước nhưng **thiếu 20 triệu so Plan**. Biên **27,21%** dưới ngưỡng 28%; tỷ lệ hoàn **6,52%** vượt trần 5%; giao đúng hẹn **91,85%** dưới 94%. Kênh Paid có tỷ lệ hoàn và giao trễ bất lợi hơn, đáng ưu tiên kiểm tra, **không tự kết luận Paid là nguyên nhân gây ra mọi vấn đề**.

**Thứ tự hiển thị gợi ý:** tiêu đề/kỳ và trạng thái nguồn → doanh thu thuần kèm chênh Plan/Prior → biên và cảnh báo hoàn/giao → chuyển đổi phiên → bảng Organic/Paid và drill tới nhóm sản phẩm/đơn. Chọn KPI khác vẫn có thể hợp lệ nếu giải thích được hành động và không che guardrails.

**Khi Paid chưa đến:** doanh thu Organic **240 triệu** là **số của phần đã có**, không phải tổng toàn doanh nghiệp **430 triệu** đã chốt. Tổng kỳ phải hiện **Chưa đủ dữ liệu** hoặc chỉ hiển thị số tạm gắn phạm vi, không kết luận đạt hay hụt Plan toàn kỳ, không coi Paid là 0.

Các kiểm thử tối thiểu: số nguồn và kỳ đầy đủ; công thức tiền theo cùng đơn vị; tỷ lệ tính lại bằng tổng tử/mẫu; lọc kênh không nhân bản ghi; Plan đúng cấp; refund đến muộn; trường hợp số 0/NULL; RLS và xuất file; refresh, mốc dữ liệu và ngưỡng đúng phiên.

## 18. Checklist trước khi công bố bộ KPI cốt lõi

- [ ] Đã mô tả người dùng, quyết định, thời điểm sử dụng và phạm vi trang.
- [ ] Có **cây KPI** phân biệt outcome, driver, guardrail và data health.
- [ ] Mọi KPI cốt lõi có **hợp đồng định nghĩa**: tử số/mẫu số, trạng thái, grain, đơn vị, kỳ, timezone, owner.
- [ ] KPI đã qua **cổng chất lượng** và có nguồn được đối soát; không nâng một số chưa đáng tin chỉ vì có điểm ưu tiên cao.
- [ ] Sử dụng **rubric có trọng số** để thảo luận, nhưng chọn bộ KPI cuối theo hành động và cân bằng rủi ro.
- [ ] Trang đầu có **một kết luận trọng tâm**, Actual/Plan/Prior đúng phiên và chênh lệch dễ đọc.
- [ ] Các guardrails trọng yếu đủ nổi bật; doanh thu tăng không che biên giảm, hoàn cao hoặc giao trễ.
- [ ] Driver và trang chẩn đoán hỗ trợ drill-down theo các chiều hợp lệ, không tạo chênh lệch sai grain.
- [ ] Tỷ lệ ở cấp tổng tính lại từ **tử/mẫu**, không trung bình tỷ lệ; mẫu số bằng 0 biểu diễn N/A.
- [ ] Số đơn, phiên chuyển đổi, khách duy nhất, snapshot tồn kho được tính đúng grain, không cộng chồng.
- [ ] Bộ lọc kỳ/kênh/vùng và cấp drill giữ **ngữ cảnh**; Plan không bị lặp xuống cấp không hỗ trợ.
- [ ] Trạng thái **đã chốt, một phần, đang chờ, lỗi, stale, không áp dụng** có biểu diễn dễ hiểu.
- [ ] Đã kiểm tra **quyền xem và quyền xuất**, các tổng không tiết lộ dữ liệu ngoài phạm vi.
- [ ] Định dạng, màu, đơn vị, số âm, chữ và bố cục vẫn đọc được trên màn hình nhỏ và khi không phân biệt màu.
- [ ] Có thử nghiệm tác vụ thật: người dùng tìm đúng câu trả lời, thấy cảnh báo và biết phải điều tra ở đâu.
- [ ] Có lịch sử thay đổi định nghĩa/ngưỡng/thứ tự KPI, thời điểm cập nhật và người chịu trách nhiệm.

**Lựa chọn KPI và thứ tự ưu tiên thông tin là một quyết định về quản trị kinh doanh, không chỉ là thiết kế giao diện.** Dashboard BI đáng tin giúp người dùng đọc **kết quả đúng kỳ và đúng phạm vi**, thấy **nguyên nhân cần kiểm tra**, nhận biết **rủi ro và giới hạn chất lượng dữ liệu**, rồi đi tới hành động có căn cứ. Khi có bộ KPI nhỏ nhưng đủ cân bằng và lớp semantic nhất quán, Excel, Power BI, Tableau hay Looker mới thực sự giúp doanh nghiệp quyết định nhanh mà không đánh đổi độ đúng của số liệu.
