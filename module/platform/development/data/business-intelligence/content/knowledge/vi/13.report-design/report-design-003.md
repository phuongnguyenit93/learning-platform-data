# Thiết kế báo cáo tổng quan và trang phân tích chi tiết

Trong hệ thống **Business Intelligence (BI)**, một trang báo cáo không chỉ là nơi đặt nhiều biểu đồ. Người ra quyết định thường cần trả lời **hai cấp câu hỏi khác nhau**: “Tình hình hiện tại có đạt kỳ vọng không?” và “Nếu chưa đạt, vấn đề nằm ở đâu, nhóm nào bị ảnh hưởng, cần kiểm tra giao dịch nào?”. Cấp thứ nhất cần **báo cáo tổng quan (*overview*)**; cấp thứ hai cần **trang phân tích chi tiết (*detail/diagnostic page*)**.

Nếu đặt mọi bảng số và bộ lọc trên một trang, người dùng dễ mất trọng tâm. Nếu chỉ có vài thẻ KPI đẹp nhưng không thể truy nguyên, báo cáo khó hỗ trợ hành động. Thiết kế tốt phải tạo **đường đi từ tín hiệu → nguyên nhân cần điều tra → hành động** mà vẫn giữ đúng định nghĩa số liệu.

Bài thuộc chương **Thiết kế báo cáo** của module **BUSINESS_INTELLIGENCE**: xây dựng báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình dữ liệu, kiểm tra số liệu và tổ chức cập nhật dashboard/bảng tính bằng **Excel, Power BI, Tableau hoặc Looker**. Ví dụ số liệu và thời điểm trong bài hoàn toàn **giả định cho việc học**, không phải báo cáo của doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mục đích, người xem, mức chi tiết và hành động** của trang tổng quan so với trang phân tích.
2. Chuyển một yêu cầu nghiệp vụ thành **kiến trúc trang, câu chuyện số liệu và bản phác thảo (wireframe)** có thứ tự ưu tiên.
3. Chọn KPI, biểu đồ và bảng chi tiết dựa trên **loại câu hỏi** thay vì trang trí.
4. Thiết kế điều hướng, filter, drill-down, drill-through và trạng thái quay lại mà không làm mất bối cảnh.
5. Đảm bảo số liệu trên overview, detail và nguồn giao dịch **khớp grain, snapshot, định nghĩa và phạm vi quyền**.
6. Xây bộ tiêu chí nghiệm thu về **khả dụng, tiếp cận, hiệu năng, độ mới, phân quyền và vận hành**.

## 1. Hai loại trang giải quyết hai cấp quyết định

### 1.1. Trang tổng quan — “Điều gì đáng chú ý?”

Một **overview page** thường được xem trong những phút đầu cuộc họp hoặc khi lãnh đạo kiểm tra tình hình. Trang cần thể hiện:

- **Bối cảnh:** kỳ báo cáo, tập đối tượng, phiên bản chỉ số, dữ liệu mới đến đâu.
- **Kết quả:** một nhóm nhỏ KPI cốt lõi gắn với mục tiêu hoặc kỳ so sánh.
- **Ngoại lệ:** chỉ ra chênh lệch lớn, khu vực/kênh cần chú ý.
- **Đường hành động:** người dùng có thể đi đến đâu để làm rõ mà không cần tự dựng truy vấn.

Overview không phải bản thu nhỏ của mọi trang chi tiết. Tính năng được lựa chọn theo **quyết định quan trọng nhất**, không theo số lượng dữ liệu có thể hiển thị.

### 1.2. Trang chi tiết — “Điều gì tạo nên chênh lệch?”

Một **detail page** phục vụ nhà phân tích, trưởng bộ phận hoặc người chịu trách nhiệm một phân đoạn. Trang này thường có:

- Chỉ dẫn **đang phân tích nhóm nào, thời gian nào, bộ lọc nào**.
- Phân rã kết quả theo vùng, chi nhánh, dòng sản phẩm hoặc phân khúc **được hỗ trợ về dữ liệu**.
- Bảng số hoặc biểu đồ để **đối chiếu actual, target, gap và tỷ lệ**.
- Khả năng tìm ngoại lệ và điều hướng tới giao dịch gốc **khi được phép**.
- Nút trở về overview hoặc đổi nhóm phân tích mà không phải bắt đầu lại từ đầu.

Chi tiết không có nghĩa đưa mọi bản ghi nguồn ra một bảng dài. Một trang chẩn đoán có thể chỉ cần **một bảng xếp hạng có khả năng lọc, một biểu đồ so mục tiêu và một liên kết truy vết**.

### 1.3. Ba cấp thông tin nên phân biệt

| Cấp | Câu hỏi người dùng | Sản phẩm phù hợp | Mức dữ liệu |
|---|---|---|---|
| **1. Overview** | Có đạt mục tiêu? Đâu là tín hiệu cần ưu tiên? | Thẻ KPI, so sánh actual–target, điểm ngoại lệ | Tổng kỳ và các nhóm lớn |
| **2. Detail/diagnostic** | Chênh lệch đến từ kênh/vùng nào? | Biểu đồ phân rã, bảng đóng góp, bộ lọc chuyên sâu | Tổ hợp chiều và phân đoạn |
| **3. Transaction/audit** | Giao dịch nào làm số sai hoặc gây biến động? | Bảng truy vết có khóa đơn, liên kết tới nguồn theo quyền | Order ID, event ID, snapshot |

Không phải báo cáo nào cũng cần cấp 3 trên cùng công cụ. Nhưng phải chỉ ra **đường xử lý khi cần điều tra số**: drill-through, export được kiểm soát hoặc phiếu yêu cầu đến người sở hữu dữ liệu.

## 2. Thiết kế bắt đầu từ câu hỏi nghiệp vụ

### 2.1. Phỏng vấn theo quyết định, không theo loại biểu đồ

Thay vì hỏi “Anh/chị muốn biểu đồ gì?”, hãy hỏi:

1. **Ai xem?** Lãnh đạo cần tổng quan nhanh, trưởng vùng cần kiểm soát địa bàn, analyst cần giải thích ngoại lệ.
2. **Quyết định nào sẽ đưa ra?** Điều chỉnh mục tiêu kênh, xác minh hoàn tiền, ưu tiên xử lý vùng.
3. **Mốc ra quyết định?** Họp sáng, chốt tháng, theo dõi trong ngày; dữ liệu chậm bao lâu thì không còn hữu ích?
4. **Ngưỡng đáng chú ý?** Không đạt target, gap âm vượt ngưỡng, giảm bất thường, chất lượng chưa xác nhận.
5. **Cần phân rã tới đâu?** Ngày, kênh, vùng, chi nhánh, sản phẩm; dữ liệu có đủ và quyền có cho phép?
6. **Hành động sau khi thấy tín hiệu?** Mở trang chi tiết, liên hệ owner, kiểm tra đơn hoặc tải một bảng có kiểm soát.

Ví dụ mục tiêu “**biết kênh nào làm doanh số lệch mục tiêu và cần xử lý ưu tiên**” dẫn tới một thiết kế khác với mục tiêu “**giải thích vì sao thời gian giao hàng tăng**”. Không nên dùng cùng một dashboard mẫu để che khác biệt nghiệp vụ.

### 2.2. Chuyển câu hỏi thành thành phần trang

| Câu hỏi | Chỉ số/đối chiếu | Vị trí phù hợp | Hành động |
|---|---|---|---|
| Tháng này đạt mục tiêu chưa? | Giá trị thực tế, target, gap, attainment | Thẻ KPI đầu overview | Chọn nhóm dưới mục tiêu |
| Kênh nào đóng góp gap? | Gap theo kênh, actual vs target | Thanh so sánh hoặc bảng xếp hạng overview | Chọn kênh → detail |
| Khu vực nào tạo chênh lệch? | Gap theo kênh × vùng | Detail | Lọc vùng, xem phân đoạn |
| Có phải số sai do dữ liệu thiếu? | Coverage, cutoff, refresh, quality status | Header hoặc dải thông tin dữ liệu | Mở mô tả nguồn/sự cố |
| Giao dịch nào cần xác minh? | Dòng order/hoàn thuộc đúng bộ lọc | Trang truy vết có quyền | Xem Order ID, mở phiếu điều tra |

Từ đây xây **tiêu chí nghiệm thu**: sau khi chọn kênh WEB trên overview, người dùng phải nhìn thấy trang detail với **kỳ và kênh được giữ nguyên**, tổng chi tiết bằng đúng 96 triệu VND theo bộ dữ liệu mẫu ở phần 4.

### 2.3. Ai quyết định thứ tự ưu tiên nội dung?

Chủ sở hữu KPI xác nhận định nghĩa và mục tiêu. Chủ báo cáo/người sử dụng xác nhận câu hỏi quyết định và thứ tự ưu tiên. Người thiết kế BI chịu trách nhiệm chọn cách thể hiện, tương tác và kiểm thử. Đội dữ liệu xác nhận mô hình, khóa, grain, độ bao phủ và snapshot. Một yêu cầu có thể được xem là **hợp lý về nghiệp vụ nhưng chưa đủ dữ liệu**; lúc đó cần nêu giới hạn thay vì tạo biểu đồ không thể đối soát.

## 3. Hợp đồng số liệu trước khi phác thảo giao diện

### 3.1. Những điều phải khóa trước khi đưa KPI lên trang

| Nhóm | Cần thống nhất |
|---|---|
| **Metric** | Tên chính thức, ID, phiên bản, công thức, đơn vị và người duyệt |
| **Grain của fact** | Một dòng là đơn, dòng hàng, lần hoàn hay snapshot? |
| **Grain của target** | Target theo tháng, ngày, kênh, vùng hay tổ hợp nào? |
| **Thời gian** | Ngày thanh toán/tạo đơn, lịch tháng, múi giờ, cutoff và chính sách hoàn muộn |
| **Phạm vi** | Kênh, vùng, trạng thái và dữ liệu chưa tích hợp |
| **Bộ lọc** | Filter nào tác động đến actual, target, prior period và các measure tỷ lệ? |
| **Kỹ thuật** | Quan hệ fact–dimension, khoá, semantic layer, version công bố |
| **Trạng thái** | Kỳ đã hoàn tất hay tạm tính, chất lượng nguồn, trạng thái refresh |
| **Phân quyền** | Ai được xem tổng, nhóm chi tiết và giao dịch gốc |

Thiết kế biểu đồ trước khi thống nhất **grain target** là một nguồn lỗi phổ biến. Ví dụ target chỉ có **một dòng/tháng cho toàn công ty** thì không được lặp target nguyên tháng vào mọi kênh rồi cộng lại thành “target theo kênh”.

### 3.2. Phân biệt bốn số thường đặt cạnh nhau

- **Actual:** giá trị thực tế đã xác minh theo KPI, kỳ, phạm vi và snapshot.
- **Target:** mục tiêu được phê duyệt, có grain và phiên bản kế hoạch.
- **Gap:** Actual − Target, cùng đơn vị với actual.
- **Attainment:** Actual / Target, chỉ có ý nghĩa khi target khác 0 và hai phía cùng phạm vi.

**Growth** so với kỳ trước là một câu hỏi khác: (Actual kỳ này − Actual kỳ trước) / Actual kỳ trước. Kỳ trước phải có **cùng cách tính, phạm vi nguồn và chính sách so sánh**; không dùng target làm mẫu số rồi gắn nhãn “tăng trưởng”.

Khi target bằng 0 hoặc không tồn tại, hiển thị **không áp dụng/chưa có mục tiêu**, không tự quy thành 0% hay 100%.

### 3.3. Snapshot không được cộng gộp như giao dịch

Nếu một đơn xuất hiện trong hai bản chốt T1 và T2, không được SUM cả hai bản vào tổng doanh số. Semantic layer nên cung cấp **một revision được chứng nhận cho mỗi kỳ/phạm vi/metric version**, hoặc measure phải có điều kiện chọn phiên bản được duyệt. Nếu report đang dùng dữ liệu tạm, cần ghi rõ người dùng không được lấy làm số chính thức.

## 4. Tình huống xuyên suốt: thiết kế báo cáo bán hàng tháng

### 4.1. Dữ kiện, định nghĩa và giới hạn

Một doanh nghiệp giả định cần đánh giá **giá trị thanh toán sau hoàn** của các đơn đã thanh toán trong **tháng 11/2026**, tại hai kênh **WEB và APP**, hai vùng **Bắc và Nam**. Mốc chốt hoàn đã xác nhận là **02/12/2026 06:30 UTC+07**. Hai kênh và hai vùng **không giao nhau**, mọi số tiền là VND, nguồn đã đối soát đủ theo phạm vi.

KPI chính:

**Net After Refund = Gross Paid Amount − Refunds Confirmed As-of T**.

Trong đó Gross Paid là số tiền đã thanh toán sau giảm giá của các đơn hợp lệ trong tháng; refunds đã xác nhận tính đến T được gắn về **đơn thanh toán gốc**. Bộ dữ liệu giả định có **một dòng mỗi đơn đã thanh toán trong bản snapshot được chứng nhận**, đã khử trùng khóa. Một đơn có thể có nhiều sự kiện hoàn nhưng các hoàn đã được **gộp về một dòng/đơn** trước khi báo cáo.

**Target** được phê duyệt cho từng tổ hợp **tháng × kênh × vùng** và tổng hai kênh/hai vùng bằng target toàn bộ. Đây là chỉ số vận hành bán hàng, **không mặc nhiên là doanh thu thuần kế toán**.

### 4.2. Bảng dữ kiện để người học tự đối chiếu

| Kênh | Vùng | Paid Orders | Gross Paid (triệu VND) | Refunds (triệu VND) | Net Actual (triệu VND) | Net Target (triệu VND) |
|---|---|---:|---:|---:|---:|---:|
| WEB | Bắc | 120 | 60 | 3 | **57** | **66** |
| WEB | Nam | 80 | 40 | 1 | **39** | **44** |
| APP | Bắc | 150 | 90 | 5 | **85** | **74** |
| APP | Nam | 50 | 30 | 1 | **29** | **16** |
| **Tổng** | | **400** | **220** | **10** | **210** | **200** |

Số liệu **tháng trước, 10/2026**, chỉ được cung cấp ở **tổng hai kênh/hai vùng**: **Net Actual = 190 triệu VND**, cùng định nghĩa và phạm vi, đã chốt và được xác minh. Không có dữ kiện tháng 10 cho từng kênh/vùng, nên **không được dựng số tăng trưởng theo kênh** từ bộ mẫu này.

Bản công bố tháng 11 được đội dữ liệu phát hành giả định lúc **02/12/2026 07:15**, semantic model refresh **07:25**, BI xác minh **07:35 (UTC+07)**. Những mốc đó khác mốc **cutoff 06:30**.

### 4.3. Tính KPI cấp overview

| KPI tổng quan | Cách tính | Giá trị |
|---|---|---:|
| **Paid Orders** | Tổng đơn đã thanh toán duy nhất | **400 đơn** |
| **Gross Paid** | 60 + 40 + 90 + 30 | **220 triệu VND** |
| **Refunds As-of T** | 3 + 1 + 5 + 1 | **10 triệu VND** |
| **Net After Refund** | 220 − 10 | **210 triệu VND** |
| **Net Target** | 66 + 44 + 74 + 16 | **200 triệu VND** |
| **Gap vs Target** | 210 − 200 | **+10 triệu VND** |
| **Target Attainment** | 210 / 200 × 100% | **105,0%** |
| **Growth vs 10/2026** | (210 − 190) / 190 × 100% | **+10,5%** (làm tròn 1 chữ số) |

KPI 210 triệu **đạt target ở tổng** nhưng không có nghĩa mọi kênh đều đạt. Vì vậy overview nên đưa tiếp người xem đến **đóng góp gap** chứ không dừng ở dòng “105% — đạt”.

### 4.4. Phân rã theo kênh và vùng

**Theo kênh:**

| Kênh | Actual (triệu VND) | Target (triệu VND) | Gap (triệu VND) | Attainment |
|---|---:|---:|---:|---:|
| **WEB** | **96** | **110** | **−14** | **87,3%** |
| **APP** | **114** | **90** | **+24** | **126,7%** |
| **Tổng** | **210** | **200** | **+10** | **105,0%** |

**Theo vùng:**

| Vùng | Actual (triệu VND) | Target (triệu VND) | Gap (triệu VND) |
|---|---:|---:|---:|
| **Bắc** | **142** | **140** | **+2** |
| **Nam** | **68** | **60** | **+8** |
| **Tổng** | **210** | **200** | **+10** |

WEB thiếu **14 triệu** so target, trong khi APP vượt **24 triệu**, nên tổng cuối cùng vượt **10 triệu**. Đây là **phân rã số học của gap**, chưa chứng minh nguyên nhân kinh doanh là giá, marketing, sản lượng hay hoàn tiền; muốn kết luận nguyên nhân phải xem thêm dữ liệu thích hợp.

### 4.5. Điểm hành động thiết kế cần dẫn tới

Câu hỏi tiếp theo hợp lý là:

> “Trong kênh WEB, vùng nào thiếu mục tiêu nhiều nhất và liệu sai lệch có liên quan đến phạm vi dữ liệu hay hành vi giao dịch?”

Bộ dữ kiện cho biết WEB/Bắc thiếu **9 triệu**, WEB/Nam thiếu **5 triệu**, tổng WEB thiếu 14 triệu. Trang chi tiết phải dẫn người dùng tới kết quả này trong **một tương tác rõ ràng**, không bắt họ tự tính lại.

## 5. Kiến trúc trang: từ tổng quan tới chi tiết

### 5.1. Xây kiến trúc theo hành trình câu hỏi

~~~mermaid
flowchart TD
    A["Overview: kết quả vs mục tiêu"] --> B{"Kênh cần điều tra?"}
    B -->|WEB| C["Detail: WEB, giữ kỳ tháng 11"]
    B -->|APP| D["Detail: APP, giữ kỳ tháng 11"]
    C --> E["Phân rã theo vùng, actual/target/gap"]
    D --> E
    E --> F{"Có cần truy giao dịch?"}
    F -->|Có quyền| G["Trang/bảng đơn hàng và hoàn tiền"]
    F -->|Không hoặc chưa có dữ liệu| H["Giải thích giới hạn và đầu mối hỗ trợ"]
    E --> I["Trở về overview với bối cảnh đã chọn"]
~~~

Trình tự phù hợp thường là **Tổng kết → Xác định ngoại lệ → Phân đoạn → Truy vết**. Tránh điều hướng theo cấu trúc kỹ thuật như “FactSales”, “DimChannel” nếu người dùng đang cần đưa ra quyết định.

### 5.2. Kiến trúc 2 trang tối thiểu

| Thành phần | Overview | Detail |
|---|---|---|
| **Tiêu đề** | Tổng quan bán hàng tháng 11/2026 | Phân tích kênh WEB — tháng 11/2026 |
| **Bộ lọc chính** | Tháng, kênh, vùng (nếu mô hình hỗ trợ) | Giữ bộ lọc đã chọn; cho phép chọn vùng |
| **Trọng tâm** | Actual, target, gap và điểm ngoại lệ | Tìm nơi tạo gap và kiểm tra phân đoạn |
| **Biểu đồ chính** | So actual–target theo kênh | Actual–target hoặc gap theo vùng trong kênh |
| **Thông tin phụ** | Kỳ trước ở mức tổng, chất lượng/độ mới | Bảng chi tiết, drill-through nếu được phép |
| **Đường điều hướng** | Chọn WEB/APP để mở detail | Quay về overview, thay kênh, mở giao dịch |
| **Ghi chú giới hạn** | Phạm vi nguồn, cutoff, metric version | Bộ lọc hiện hành, không có tăng trưởng tháng trước theo vùng/kênh |

Một trang detail có thể dùng lại template cho WEB và APP; nội dung thay theo **ngữ cảnh chọn**, không nhân bản công thức và giao diện thành hai bản khó bảo trì.

## 6. Thiết kế trang tổng quan

### 6.1. Thứ tự thị giác

Một layout hợp lý cho màn hình ngang có thể đi theo thứ tự:

1. **Header:** tên báo cáo, kỳ, phạm vi, phiên bản, trạng thái nguồn và thời điểm dữ liệu.
2. **Hàng KPI:** Net Actual, Target/Attainment, Gap, Paid Orders và chỉ số phụ thật sự cần cho quyết định.
3. **Biểu đồ chẩn đoán chính:** Actual so Target theo kênh, làm rõ WEB thiếu 14 và APP vượt 24.
4. **Biểu đồ hoặc bảng bổ sung:** đóng góp theo vùng, hoặc bảng tổng có thể mở chi tiết.
5. **Ghi chú/điều hướng:** ngoại lệ đáng chú ý, cách mở trang detail, giới hạn của dữ liệu.

Không cần đưa mọi KPI vào những thẻ giống nhau. Một thẻ có **tên, giá trị, đơn vị, nhãn so sánh và bộ lọc** rõ hơn một thẻ chỉ có con số lớn.

### 6.2. Wireframe minh họa

~~~text
┌─────────────────────────────────────────────────────────────────┐
│ TỔNG QUAN BÁN HÀNG | 11/2026 | WEB + APP | Bắc + Nam             │
│ CHÍNH THỨC | Cutoff 02/12 06:30 | Refresh 07:25 | Verify 07:35  │
├─────────────────────────────────────────────────────────────────┤
│ NET ACTUAL          NET TARGET         GAP          PAID ORDERS │
│ 210 triệu VND       200 triệu VND      +10 triệu    400 đơn     │
│ Attainment 105,0%   Growth tổng +10,5% so với 10/2026           │
├─────────────────────────────────┬───────────────────────────────┤
│ Actual vs Target theo kênh      │ Đóng góp gap theo kênh         │
│ WEB   96 / 110                  │ WEB: −14 triệu                 │
│ APP  114 /  90                  │ APP: +24 triệu                 │
│ [Chọn kênh để phân tích]        │ Tổng: +10 triệu               │
├─────────────────────────────────┴───────────────────────────────┤
│ Phân bố theo vùng: Bắc +2 triệu | Nam +8 triệu                   │
│ [Mở detail] [Định nghĩa KPI] [Thông tin nguồn & giới hạn]        │
└─────────────────────────────────────────────────────────────────┘
~~~

Wireframe thể hiện **ưu tiên nội dung**, không quy định kích thước pixel hay buộc một công cụ nào. Với màn hình nhỏ, các khối có thể xếp thành một cột theo đúng thứ tự ra quyết định.

### 6.3. Chọn biểu đồ đúng câu hỏi

**Actual vs Target theo kênh:** biểu đồ **thanh nhóm** hoặc **bullet chart** có thể thể hiện 96/110 và 114/90 rõ ràng. Trục và đơn vị phải nhất quán, thanh bắt đầu từ 0 khi người đọc dùng chiều dài để so lượng.

**Gap theo kênh:** biểu đồ thanh **phân kỳ quanh mốc 0** giúp nhận ra WEB âm và APP dương. Nhãn **−14**, **+24** và **tổng +10** quan trọng hơn chỉ tô đỏ/xanh.

**Xu hướng:** biểu đồ đường theo ngày chỉ nên thêm nếu có **dữ liệu theo ngày đã đối soát**. Bộ dữ kiện trong bài chỉ có số tháng, nên **không tự sinh các điểm ngày để vẽ đường**. Có thể dùng so sánh tổng tháng 10 và 11 vì hai giá trị 190 và 210 đã được cung cấp, nhưng không suy ra xu hướng từng kênh hoặc từng ngày.

**Bảng:** khi cần đối chiếu chính xác nhiều chỉ tiêu, một bảng gọn có actual, target, gap, attainment có thể hiệu quả hơn biểu đồ phức tạp.

### 6.4. Một điểm nhấn hành động rõ

Overview nên có một câu chú giải trung tính, có thể tự động hóa từ số liệu đã đối soát:

> “Tổng tháng 11 vượt mục tiêu 10 triệu VND. WEB thiếu 14 triệu, APP vượt 24 triệu. Chọn kênh WEB để xem phân rã theo vùng.”

Đây là **tóm tắt số học**, không khẳng định nguyên nhân sâu xa. Nếu dữ liệu không đủ hoặc đang tạm tính, thay câu kết luận bằng **cảnh báo trạng thái** chứ không tạo khuyến nghị dứt khoát từ một tập dữ liệu thiếu.

## 7. Thiết kế trang phân tích chi tiết

### 7.1. Trang chi tiết phải giữ bối cảnh

Khi người dùng chọn **WEB** ở overview, detail nên hiển thị:

- **Kênh: WEB** và **tháng: 11/2026** ở vùng dễ nhìn.
- Phạm vi **Bắc + Nam**, cùng Metric ID/version, cutoff và snapshot.
- **Net Actual WEB = 96 triệu**, **Target WEB = 110 triệu**, **Gap = −14 triệu**.
- Bảng vùng hoặc biểu đồ gap thể hiện **Bắc −9**, **Nam −5**.
- Một hành động **“Quay về tổng quan”**, không làm mất kỳ báo cáo đã chọn.

Nếu chi tiết đổi sang một bộ lọc khác do mặc định trang, người dùng có thể tưởng hai trang đang mâu thuẫn. Điều hướng phải truyền **ngữ cảnh truy vấn**, không chỉ mở URL/trang.

### 7.2. Wireframe detail kênh WEB

~~~text
┌─────────────────────────────────────────────────────────────────┐
│ ← TỔNG QUAN  /  KÊNH WEB                                        │
│ Kỳ 11/2026 | Vùng: Tất cả | Cutoff 02/12 06:30 | CHÍNH THỨC      │
├─────────────────────────────────────────────────────────────────┤
│ WEB NET ACTUAL        WEB TARGET         WEB GAP                 │
│ 96 triệu VND         110 triệu VND      −14 triệu VND           │
│ Attainment: 87,3%                                              │
├─────────────────────────────────┬───────────────────────────────┤
│ Gap theo vùng                   │ Actual so Target theo vùng    │
│ Bắc: −9 triệu                   │ Bắc: 57 / 66                  │
│ Nam: −5 triệu                   │ Nam: 39 / 44                  │
├─────────────────────────────────┴───────────────────────────────┤
│ BẢNG PHÂN RÃ  |  Lọc vùng [Bắc / Nam / Tất cả]                   │
│ Vùng    Paid Orders   Gross   Refunds   Net   Target   Gap       │
│ Bắc     120           60      3         57    66       −9        │
│ Nam      80           40      1         39    44       −5        │
│ Tổng    200          100      4         96   110      −14        │
├─────────────────────────────────────────────────────────────────┤
│ [Xem giao dịch được phép] [Đổi kênh] [Về tổng quan]              │
│ Giới hạn: số tháng; chưa có số so kỳ trước riêng cho kênh WEB    │
└─────────────────────────────────────────────────────────────────┘
~~~

Các con số tiền trong wireframe tính bằng **triệu VND**; Paid Orders có đơn vị **đơn**. Mỗi cột phải ghi rõ đơn vị ở đầu bảng hoặc trong chú thích, tránh hiểu 60 là 60 VND thay vì 60 triệu.

### 7.3. Bảng phân tích chi tiết phải có tổng kiểm soát

| Vùng — kênh WEB | Paid Orders | Gross (triệu VND) | Refunds (triệu VND) | Net (triệu VND) | Target (triệu VND) | Gap (triệu VND) |
|---|---:|---:|---:|---:|---:|---:|
| Bắc | 120 | 60 | 3 | **57** | 66 | **−9** |
| Nam | 80 | 40 | 1 | **39** | 44 | **−5** |
| **Tổng WEB** | **200** | **100** | **4** | **96** | **110** | **−14** |

Tổng các dòng **57 + 39 = 96** phải khớp thẻ KPI trên detail và con số WEB trên overview. Tương tự **−9 + (−5) = −14**. Đây là **bất biến nghiệm thu** quan trọng cho báo cáo phân rã: nếu không khớp, trước hết kiểm tra grain, bộ lọc, quan hệ bảng và version dữ liệu.

Nếu chọn **APP**, dùng cùng thiết kế và dữ liệu tương ứng: Bắc **85 vs 74, gap +11**; Nam **29 vs 16, gap +13**; tổng APP **114 vs 90, gap +24**.

### 7.4. Chọn mức chi tiết đủ để hành động

Trang này có thể trả lời **vùng nào chênh lệch**, nhưng bộ dữ liệu không có các biến giải thích như chi phí quảng cáo, lượng truy cập, giá trung bình từng sản phẩm hoặc mức hoàn theo nguyên nhân. Vì thế không kết luận “WEB Bắc thiếu do chiến dịch marketing” khi chưa có chứng cứ.

Khi người dùng cần đi sâu hơn, điều hướng đến **một bảng giao dịch có quyền truy cập**, hoặc mở yêu cầu phân tích tiếp; không tự bịa một biểu đồ phân tích nguyên nhân.

## 8. Điều hướng, bộ lọc và tương tác nhất quán

### 8.1. Phân biệt bốn dạng tương tác

| Tương tác | Chức năng | Điều cần kiểm tra |
|---|---|---|
| **Filter/Slicer** | Giới hạn tập dữ liệu đang xem | Tác động nhất quán tới actual, target, prior period |
| **Cross-filter/Cross-highlight** | Chọn một dấu trên biểu đồ để lọc hoặc làm nổi phần còn lại | Không gây hiểu nhầm con số nhấn mạnh với tổng |
| **Drill-down** | Đi xuống cấp phân cấp trong cùng visual/trang (vùng → chi nhánh) | Có dữ liệu và định nghĩa ở cấp tiếp theo |
| **Drill-through/navigation** | Chuyển sang trang chuyên biệt cho đối tượng đã chọn | Truyền đúng kỳ, kênh, vùng, quyền và snapshot |

Không gọi mọi thao tác click là drill-down. Người dùng cần thấy rõ đang **lọc trên trang**, **mở trang khác** hay **thay đổi cấp nhóm**.

### 8.2. Trạng thái bộ lọc cần được thể hiện

Một trang detail nên cho biết:

- **Bộ lọc toàn cục:** kỳ báo cáo, version KPI/snapshot chính thức nếu được kiểm soát.
- **Bộ lọc chuyên sâu:** kênh/chi nhánh/vùng được chọn.
- **Bộ lọc theo quyền:** RLS hoặc phạm vi dữ liệu người dùng có quyền xem.
- **Bộ lọc ẩn:** các trạng thái nghiệp vụ bắt buộc như PAID, CONFIRMED; phải được giải thích ở phần định nghĩa.

Nên có nút **“Xóa bộ lọc phân tích”** nhưng không cho người dùng vô tình bỏ bộ lọc bảo mật hoặc bỏ yêu cầu chọn một snapshot chính thức. Trạng thái **“Tất cả”** phải có nghĩa trong **phạm vi đã được cấp quyền**, không nhất thiết là toàn công ty.

### 8.3. Điều hướng giữ được ngữ cảnh

Ví dụ luồng:

1. Overview mặc định tháng **11/2026**, kênh **WEB + APP**, vùng **Bắc + Nam**.
2. Người dùng chọn thanh **WEB**.
3. Trang detail mở với **kênh WEB** và **tháng 11/2026**; nếu trước đó đã lọc vùng Bắc, chính sách thiết kế phải ghi rõ có truyền vùng Bắc hay mở “Tất cả vùng thuộc WEB”.
4. Bấm “Về tổng quan” trở về kỳ, bộ lọc và trạng thái đã chọn, hoặc ít nhất hiện rõ những bộ lọc đã được khôi phục/đặt lại.
5. Với nhiều lựa chọn WEB + APP cùng lúc, trang detail cần xử lý được đa chọn **hoặc** yêu cầu chọn đúng một kênh bằng chỉ dẫn rõ.

**Nguyên tắc:** không để một trang tổng quan hiển thị 210 triệu ở phạm vi WEB+APP rồi mở detail 96 triệu do filter WEB mà thiếu nhãn bối cảnh. Sự khác nhau là đúng nhưng có thể gây hiểu nhầm nếu người dùng không biết filter đang hoạt động.

### 8.4. Target cùng mức lọc

Target của bộ mẫu có grain **tháng × kênh × vùng**; vì vậy có thể lọc nhất quán theo kênh và vùng. Nếu người dùng chỉ lọc ngày 15/11, nhưng target chỉ được giao theo tháng và **không có quy tắc phân bổ theo ngày**, không nên hiển thị target tháng cạnh actual một ngày rồi tính attainment.

Có hai cách hợp lệ:

- **Giới hạn dashboard mục tiêu ở các tháng hoàn chỉnh**, không cho lọc arbitrary date range xuống ngày khi dùng target.
- **Xây target theo ngày** với quy tắc được nghiệp vụ phê duyệt, rồi tính từ grain ngày đúng.

Không tự chia target tháng cho 30 ngày vì số ngày làm việc, phân bổ chiến dịch hay kỳ kế hoạch có thể không đồng đều.

### 8.5. Những trạng thái tương tác biên cần thiết kế

| Tình huống | Hành vi mong muốn |
|---|---|
| Chưa chọn kênh ở nút drill-through | Hướng dẫn chọn WEB hoặc APP thay vì mở trang trống không giải thích |
| Kênh/vùng không có dữ liệu, nguồn đủ | Hiển thị “Không có giao dịch phù hợp” hoặc 0 theo chính sách |
| Kênh/vùng chưa đủ dữ liệu | “Chưa có dữ liệu được xác nhận”, không suy ra 0 |
| Target không có hoặc bằng 0 | Gap có thể thể hiện theo chính sách; attainment là N/A |
| Người dùng không có quyền xem giao dịch | Không hiển thị liên kết truy vết nhạy cảm; có hướng dẫn liên hệ đầu mối |
| Kỳ báo cáo không còn nhất quán version | Cảnh báo không so sánh trực tiếp hoặc yêu cầu chọn phiên bản |
| Mở trang detail sau refresh | Xác minh filter và revision còn hợp lệ; thông báo nếu dữ liệu đã đổi |

## 9. Lựa chọn trực quan hóa và nguyên tắc thiết kế thị giác

### 9.1. Phép đối chiếu quyết định loại biểu đồ

| Mục đích | Biểu đồ/bảng nên cân nhắc | Cần tránh |
|---|---|---|
| So actual–target giữa vài nhóm | Thanh nhóm, bullet chart hoặc bảng có gap | 3D, thước đo gauge lặp nhiều trang |
| Tìm gap âm/dương | Thanh phân kỳ quanh 0, sắp xếp theo độ lệch | Chỉ dùng màu mà không ghi số/nhãn |
| Xem xu hướng theo thời gian | Đường cho chuỗi ngày/tuần đã kiểm chứng | Nối điểm giữa các kỳ thiếu dữ liệu mà không ghi rõ |
| So đóng góp vào tổng | Thanh xếp chồng nếu các nhóm không giao nhau | Pie/donut cho nhiều nhóm nhỏ hoặc giá trị âm |
| So hai chiều kênh × vùng | Heatmap có thang có chú thích hoặc bảng | Màu không có giá trị, thiếu đơn vị |
| Kiểm tra giá trị chính xác | Bảng có subtotal/total và phân trang | Nhồi mọi con số lên cùng biểu đồ |

Không có biểu đồ “tốt nhất” cho mọi trường hợp. Ưu tiên cách thể hiện giúp người dùng **đọc đúng mức độ chênh lệch và tìm đúng đối tượng cần điều tra**.

### 9.2. Thứ bậc thị giác, màu và đơn vị

- **Tiêu đề rõ:** “Net After Refund theo kênh — tháng 11/2026” tốt hơn “Biểu đồ 1”.
- **Đơn vị rõ:** 210 **triệu VND**, 400 **đơn**, attainment **105,0%**.
- **Thang đo nhất quán:** hai thanh actual dùng cùng trục; tránh cắt gốc trục gây phóng đại độ dài.
- **Màu có ý nghĩa và ổn định:** cùng một kênh dùng nhất quán qua hai trang; dấu gap âm/dương có cả **dấu −/+ và nhãn**.
- **Không dùng màu làm tín hiệu duy nhất:** hỗ trợ người xem mù màu, in đen trắng và công cụ đọc màn hình.
- **Làm tròn có kỷ luật:** số tổng 210 không đổi sau khi làm tròn; nếu các dòng có phần thập phân, lưu số chính xác bên dưới và giải thích sai số do làm tròn.

Thẻ KPI cần có **mốc tham chiếu**. Viết “+10 triệu so với target” giúp người xem hiểu hơn một mũi tên xanh +10 không chú giải.

### 9.3. Sắp xếp và nhãn

Nếu mục tiêu là tìm điểm thiếu target, hãy sắp xếp theo **gap tăng dần** để nhóm âm lớn xuất hiện đầu. Nếu mục tiêu là tìm nhóm có quy mô lớn, sắp xếp theo actual. Ghi cách sắp xếp để tránh người dùng nhầm thứ tự là thứ bậc cố định trong tổ chức.

Trong bảng phân rã, có thể làm nổi những dòng thiếu target, nhưng không giấu dòng đạt target: nếu chỉ hiển thị WEB/Bắc −9 và WEB/Nam −5 mà thiếu tổng WEB −14, người xem khó đối soát với overview.

### 9.4. Thiết kế cho truy cập và nhiều kích thước màn hình

- Màn hình lớn: bố trí thông tin theo hàng, ưu tiên KPI và biểu đồ so sánh.
- Màn hình nhỏ: xếp khối theo chiều dọc, giảm số cột, giữ bộ lọc quan trọng dễ tìm.
- Bảng dài: hỗ trợ cuộn/phân trang, nhãn cột cố định nếu công cụ cho phép và không cắt đơn vị.
- Tương tác: vùng click đủ lớn, tooltip không che nhãn hoặc là đường duy nhất dẫn tới thông tin quan trọng.
- Tiếp cận: thứ tự đọc hợp lý, mô tả thay thế cho biểu đồ khi công cụ hỗ trợ, tương phản đủ, không dùng ký hiệu màu độc quyền.

Một wireframe cho desktop không thể tự đảm bảo phiên bản điện thoại dễ dùng; cần kiểm tra riêng trên kích cỡ mục tiêu.

## 10. Hiện thực hóa trên Excel, Power BI, Tableau và Looker

### 10.1. Chuẩn bị semantic model dùng chung

Với bộ dữ liệu ví dụ, có thể thiết kế:

~~~mermaid
erDiagram
    DIM_MONTH ||--o{ FACT_PAID_ORDER : month_key
    DIM_CHANNEL ||--o{ FACT_PAID_ORDER : channel_key
    DIM_REGION ||--o{ FACT_PAID_ORDER : region_key
    DIM_MONTH ||--o{ FACT_TARGET : month_key
    DIM_CHANNEL ||--o{ FACT_TARGET : channel_key
    DIM_REGION ||--o{ FACT_TARGET : region_key
~~~

**FactPaidOrder** đã được xử lý một dòng/đơn ở **một snapshot chính thức**, gồm PaidAmount và RefundAsOfT; **FactTarget** có grain **tháng × kênh × vùng**. Các dimension Month, Channel và Region cần có khóa duy nhất ở phía một, cùng chính sách lọc và quyền. Khi mô hình hỗ trợ nhiều snapshot, phải thêm cơ chế chọn **một revision chính thức** theo hợp đồng.

Bộ lọc **tháng/kênh/vùng** phải đến từ dimension dùng chung hoặc cơ chế tương đương để tác động nhất quán lên actual lẫn target. Khi có nhiều tuyến lọc, phải kiểm tra quan hệ mơ hồ, many-to-many và hiện tượng nhân fact.

### 10.2. Minh họa measure Power BI / DAX

Với giả định **một dòng/đơn** trong FactPaidOrder ở snapshot chính thức và **một dòng/tháng × kênh × vùng** trong FactTarget:

~~~dax
Paid Orders =
    DISTINCTCOUNT(FactPaidOrder[OrderKey])

Gross Paid =
    SUM(FactPaidOrder[PaidAmount])

Refunds As Of T =
    SUM(FactPaidOrder[RefundAsOfT])

Net After Refund =
    [Gross Paid] - [Refunds As Of T]

Net Target =
    SUM(FactTarget[TargetNet])

Net Gap =
    [Net After Refund] - [Net Target]

Target Attainment =
    DIVIDE([Net After Refund], [Net Target])
~~~

**Điều kiện để measure đúng:** mô hình chỉ truy cập snapshot được chứng nhận, các bảng fact không nhân bản dòng khi liên kết, bộ lọc tháng/kênh/vùng áp dụng lên cả actual/target, và việc đếm OrderKey duy nhất phù hợp phạm vi nguồn. **DIVIDE** trả blank theo mặc định khi mẫu số bằng 0 hoặc không xác định; giao diện nên ghi **N/A**, không tự gắn 0%.

Đây là ví dụ logic, không phải yêu cầu phải viết mọi measure bằng DAX. Nếu KPI đã được chứng nhận ở semantic layer khác hoặc mart, cần tái sử dụng bản chuẩn và kiểm thử cùng kết quả.

### 10.3. Excel / Power Query

Đối với Excel, có thể tạo hai worksheet chính **Overview** và **Detail**, giữ cùng nguồn dữ liệu đã đối soát. Dùng bảng Pivot, Power Query hoặc Data Model tùy quy mô:

- Một vùng điều khiển **tháng/kênh/vùng** hoặc slicer liên kết các bảng Pivot phù hợp.
- KPI tổng trên Overview tham chiếu một nguồn chuẩn, không nhập tay các giá trị vào ô phân tán.
- Detail có bảng theo vùng và điều hướng về Overview qua liên kết nội bộ hoặc hướng dẫn rõ.
- Cần lưu **thời điểm trích xuất, snapshot và version** trong workbook; khi gửi file qua email, số trong file có thể cũ hơn nguồn.

Nếu dùng công thức Excel minh họa trên bảng số tháng đã tổng hợp, Gap của WEB có thể là:

~~~excel
=96-110
~~~

Kết quả **−14** với đơn vị **triệu VND**. Trong file thực tế, công thức nên tham chiếu **ô/bảng nguồn có kiểm soát**, không gõ cứng các số 96 và 110 như mẫu.

### 10.4. Power BI

- Xây **Overview** với cards, biểu đồ so actual–target, gap, các slicer cần thiết.
- Xây **Detail** cùng metric, tạo drill-through theo Channel khi thích hợp; kiểm tra cách **giữ các bộ lọc** giữa trang theo cấu hình.
- Hiện rõ tháng, Channel đã chọn và chú thích unit; có nút **Back** hoặc điều hướng về tổng quan.
- Kiểm thử cross-filter của biểu đồ: một lựa chọn không được vô tình làm target giữ nguyên trong khi actual đổi phạm vi.
- Kiểm tra **RLS** ở cả hai trang, các trang ẩn và khả năng export, đồng thời theo dõi trạng thái refresh.

Không mặc định drill-through có sẵn cho mọi measure/tình huống nếu trường khóa không tương thích hoặc người dùng đa chọn. Xác minh thao tác trên chính báo cáo.

### 10.5. Tableau

- Tạo dashboard tổng quan với sheet KPI, so sánh theo Channel và hành động chọn kênh.
- Trang/detail dashboard nhận tham số hoặc filter action đã được kiểm thử; chú thích bộ lọc đang hoạt động.
- Đảm bảo dữ liệu nguồn và các bảng có grain được khai báo đúng; kiểm tra nếu dùng **relationship** hay **physical join** để tránh nhân dòng.
- Với extract, thử thời điểm refresh và cách truyền filter sau khi công bố bản mới.

Không dựa vào việc hai sheet dùng cùng nhãn “Net” để khẳng định cùng định nghĩa; nên kiểm nguồn và các phép tính dùng chung.

### 10.6. Looker

- Dùng **Explore** hoặc semantic model với measure và dimension đã được chốt, đảm bảo khóa/relationship và hạn chế dữ liệu đúng.
- Thiết kế overview thể hiện KPIs và nhóm chính; cho phép mở trang phân tích theo kênh, dùng đường dẫn đã kiểm tra tính bảo toàn filter.
- Kiểm điều kiện cache và thời điểm dữ liệu, quyền truy cập trong mô hình và nội dung dashboard.
- Với số liệu target ở grain tháng × kênh × vùng, phải chắc rằng join target không làm **nhân giá trị mục tiêu** khi đi tới giao dịch.

Ở mọi công cụ, trước khi bàn giao hãy đối chiếu cùng một bộ lọc: **Overview WEB = 96 triệu**, **Detail WEB tổng = 96 triệu**, **bảng hai vùng cộng = 96 triệu**.

## 11. Kiểm thử trang tổng quan và chi tiết

### 11.1. Kiểm thử số liệu ở ba cấp

| Cấp | Phép đối soát | Giá trị kỳ vọng của bài |
|---|---|---|
| **Toàn bộ overview** | Net = gross − refunds | 220 − 10 = **210 triệu** |
| **Overview theo Channel** | WEB + APP = tổng | 96 + 114 = **210 triệu** |
| **Overview theo gap** | WEB + APP gap = tổng gap | −14 + 24 = **+10 triệu** |
| **Theo Region** | Bắc + Nam = tổng | 142 + 68 = **210 triệu** |
| **Detail WEB** | Bắc + Nam = WEB | 57 + 39 = **96 triệu** |
| **Detail APP** | Bắc + Nam = APP | 85 + 29 = **114 triệu** |
| **Target** | 4 ô target cộng đúng | 66 + 44 + 74 + 16 = **200 triệu** |
| **Snapshot** | Chỉ một revision chính thức | Không nhân số qua snapshot |
| **Kỳ trước** | Tổng tháng 10 đã xác nhận | **190 triệu**, không suy chi tiết kênh |

Không chỉ so con số tổng: một dashboard có thể có tổng đúng nhưng phân bố vùng sai do ánh xạ tổ chức, hoặc actual đúng nhưng target sai vì lặp target tháng khi JOIN.

### 11.2. Ma trận nghiệm thu chức năng

| Tình huống thử | Hành vi mong đợi |
|---|---|
| Mở Overview lần đầu | Hiển thị tháng 11/2026, các thẻ 210/200/+10/105% và trạng thái dữ liệu |
| Chọn WEB | Mở Detail với tháng 11 và WEB; hiện 96/110/−14 |
| Chọn APP | Detail hiện 114/90/+24; phân rã +11 và +13 theo vùng |
| Chọn vùng Bắc trong WEB | Chỉ còn 120 đơn, net 57, target 66, gap −9 (theo chính sách filter đã chốt) |
| Xóa bộ lọc vùng | Trở lại toàn WEB và tổng 96, không bỏ filter snapshot/quyền |
| Trở về Overview | Kỳ và bối cảnh được giữ hoặc thay đổi được thông báo rõ |
| Không có target | Hiện N/A cho attainment, không chia cho 0 |
| Dữ liệu nguồn chưa đủ | Không gắn CHÍNH THỨC, không mặc định giá trị thiếu = 0 |
| Người dùng chỉ có quyền Bắc | Không thấy số Nam hoặc transaction ngoài quyền; tổng theo quyền được giải thích |
| Refresh BI thất bại | Hiện kỳ/revision đang dùng và cảnh báo dữ liệu cũ |
| Thiết bị nhỏ | Header, KPI, gap và đường tới detail vẫn đọc và thao tác được |
| Export | Đi kèm kỳ, phạm vi và nguồn; không vượt giới hạn phân quyền |

### 11.3. Kiểm thử giao diện với người thật

Nên đưa người dùng 3 nhiệm vụ **không gợi ý đường đi**:

1. “Trong tháng 11, tổng có đạt mục tiêu không? Chênh bao nhiêu?”
2. “Kênh nào thiếu mục tiêu? Vùng nào đóng góp phần thiếu trong kênh đó?”
3. “Số đang xem được chốt đến lúc nào và có bao gồm cửa hàng offline không?”

Quan sát xem họ có tìm đúng **+10 triệu**, **WEB −14, Bắc −9**, **cutoff 02/12 06:30** và **chỉ WEB/APP** hay không. Nếu người dùng tìm sai, hãy sửa thiết kế hoặc chú giải; không chỉ giải thích miệng rồi kết luận “họ sẽ quen”.

### 11.4. Kiểm thử hiệu năng và khả năng vận hành

Đo trên tập dữ liệu và số người dùng đại diện:

- Thời gian mở overview với các bộ lọc mặc định.
- Thời gian chuyển từ overview sang detail và quay lại.
- Thời gian hiển thị bảng khi lọc một vùng hoặc nhiều vùng.
- Chi phí truy vấn khi nhiều visual chạy đồng thời.
- Thời gian refresh semantic/extract sau khi data mart có bản công bố.

Ngưỡng chấp nhận phải được thỏa thuận theo **mục tiêu sử dụng** và môi trường; không coi một lần chạy nhanh trên cache ấm là bảo đảm hiệu năng mọi lúc. Nếu chậm, xem quan hệ fact–dimension, measure, tổng hợp sẵn ở grain phù hợp, cache và số lượng visual; đừng bỏ kiểm tra đúng-sai để đổi lấy tốc độ.

## 12. Phát hành, bàn giao và bảo trì

### 12.1. Ai chịu trách nhiệm phần nào?

| Vai trò | Trách nhiệm |
|---|---|
| **Metric Owner** | Chốt công thức, target, kỳ, cách xử lý hoàn tiền, phiên bản và tiêu chí so sánh |
| **Data Owner/Engineering** | Bảo đảm nguồn, grain, coverage, snapshot, data mart và chất lượng |
| **BI Developer/Designer** | Kiến trúc trang, visual, tương tác, semantic, phân quyền lớp báo cáo và kiểm thử |
| **Business Consumer** | Nghiệm thu câu hỏi quyết định và khả năng đi từ overview đến chi tiết |
| **Security/Data Access Owner** | Phê duyệt chính sách quyền và xuất dữ liệu trong phạm vi áp dụng |
| **Đầu mối vận hành** | Nhận cảnh báo, duy trì lịch refresh, xử lý sự cố và thông báo người dùng |

Khi KPI đổi công thức hoặc mục tiêu đổi theo version, không sửa riêng thẻ trên overview rồi quên bảng target ở detail. Hai trang là **một sản phẩm** và phải thay đổi có kiểm soát.

### 12.2. Điều kiện bàn giao một báo cáo hai cấp

Trước khi phát hành, lưu:

1. **Yêu cầu nghiệp vụ:** ai ra quyết định, câu hỏi quan trọng và các câu không thể trả lời.
2. **Hợp đồng KPI:** ID, version, công thức, grain, quy tắc thời gian, target, điều kiện lọc.
3. **Thiết kế trang:** wireframe, sơ đồ điều hướng, filter pass-through, trạng thái rỗng/lỗi.
4. **Tài liệu số liệu:** nguồn, snapshot/cutoff, kỳ hoàn chỉnh, lineage và người sở hữu.
5. **Bộ kiểm thử:** số tổng, số phân nhóm, target, tình huống quyền và tải hiệu năng.
6. **Quy trình refresh:** khi nào kho công bố, khi nào BI refresh và ai kiểm tra bản hiển thị.
7. **Kênh hỗ trợ:** liên hệ khi KPI sai, khi không có dữ liệu, khi trang detail không mở.
8. **Nhật ký phiên bản:** đổi measure, bổ sung vùng/kênh, thay mục tiêu hoặc sửa điều hướng.

Nếu chỉ gửi một tệp báo cáo nhưng không có định nghĩa target, kiểm tra phân quyền và cách xử lý dữ liệu chậm, quá trình bàn giao chưa đủ để vận hành tin cậy.

### 12.3. Các thay đổi sau phát hành phải được rà soát

Một vài tình huống phổ biến:

- **Thêm kênh bán:** thay tổng phạm vi, target và thứ tự các thanh; cần cập nhật “Tất cả kênh”.
- **Chi nhánh chuyển vùng:** quyết định dùng lịch sử tổ chức hay phân cấp hiện tại; không để hai trang khác cách phân loại.
- **Bổ sung refund đến muộn:** có thể thay actual trong snapshot mới; phải giữ hoặc ghi lịch sử số đã công bố nếu chính sách yêu cầu.
- **Thay target:** lưu phiên bản kế hoạch, ngày hiệu lực và ảnh hưởng tới thẻ attainment/gap.
- **Thay quyền xem:** kiểm các đường drill-through, export và tổng theo RLS.
- **Mở rộng sang điện thoại:** kiểm lại vị trí KPI và tính dễ dùng của tương tác, không chỉ thu nhỏ trang desktop.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Overview nhồi mọi bảng chi tiết | Người dùng không thấy tín hiệu quan trọng | Chọn KPI và ngoại lệ theo quyết định |
| Chỉ có thẻ KPI nhưng không có trang phân rã | Không biết nhóm nào tạo gap | Thiết kế đường overview → detail |
| Dùng hai định nghĩa khác nhau ở hai trang | “Số tổng” không khớp | Dùng Metric ID/version và measure chung |
| Filter actual nhưng target vẫn toàn tháng/toàn vùng | Gap và attainment sai | Mô hình target cùng grain và filter |
| Dùng target tháng khi lọc một ngày | So khác phạm vi | Giới hạn chọn kỳ hoặc phân bổ target có phê duyệt |
| JOIN các fact/target khác grain trực tiếp | Nhân số tiền hoặc target | Mô hình sao và kiểm thử cardinality |
| Không truyền kỳ khi drill-through | Hai trang hiện hai kỳ khác nhau | Giữ bối cảnh và hiện bộ lọc đang áp dụng |
| Chỉ dùng màu xanh/đỏ | Khó hiểu, thiếu tính tiếp cận | Kèm số, dấu +/− và nhãn |
| Dựng trend khi không có dữ liệu theo ngày | Xu hướng bịa hoặc nội suy sai | Chỉ vẽ cấp thời gian có dữ liệu |
| Biến dữ liệu chưa nhận thành 0 | Tạo tín hiệu hiệu quả giả | Tách “không phát sinh” và “chưa có dữ liệu” |
| Không nêu ngày/cutoff/refresh | Người dùng tưởng số mới hơn thực tế | Header trạng thái dữ liệu |
| Cho drill-through truy cập vượt quyền | Lộ giao dịch hoặc thông tin khách | RLS, cấp quyền và kiểm export |
| Không kiểm trạng thái trống/mobile | Trang trắng, thao tác khó | Thiết kế empty states và responsive |
| Copy dashboard từ dự án cũ không hỏi câu quyết định | Nhiều visual nhưng ít hành động | Phỏng vấn theo quyết định và kiểm thử nhiệm vụ |
| Bỏ qua quản trị thay đổi sau phát hành | Hai trang lệch version hoặc target | Nhật ký phát hành và test hồi quy |

## 14. Bài tập thực hành

Sử dụng **duy nhất bộ dữ liệu bốn tổ hợp kênh × vùng ở mục 4**, tháng 11/2026, snapshot T = 02/12/2026 06:30 UTC+07 và số tháng 10 tổng = 190 triệu VND.

**Câu 1.** Tính tổng Paid Orders, Gross Paid, Refunds, Net Actual, Net Target, Gap và Attainment. So tháng 10 theo đúng phạm vi đã xác nhận.

**Câu 2.** Kênh nào cần được ưu tiên mở detail khi muốn tìm nhóm thiếu mục tiêu? Ghi số actual, target, gap và attainment của kênh đó.

**Câu 3.** Khi chọn kênh WEB, hãy tính phân rã gap theo Bắc và Nam. Tổng từng vùng có khớp số trên overview không?

**Câu 4.** Nếu người dùng chọn APP trong overview, detail cần thể hiện những số và bộ lọc nào? Nêu cách trở về overview mà không mất bối cảnh.

**Câu 5.** Vì sao không thể từ bộ dữ liệu này vẽ “tăng trưởng riêng của WEB so tháng 10” hoặc xu hướng ngày trong tháng 11? Nêu dữ liệu cần bổ sung.

**Câu 6.** Nếu target chỉ có tổng tháng 200 triệu, không có target theo kênh/vùng, thiết kế nào sẽ sai? Bạn sẽ sửa mô hình hoặc giao diện thế nào?

**Câu 7.** Một người dùng chỉ có quyền xem vùng Bắc mở báo cáo. Họ có được thấy tổng 210 triệu VND không? Hãy mô tả cách ghi phạm vi và kiểm thử đường drill-through.

**Câu 8.** Sau khi mart công bố revision mới, semantic refresh thất bại. Header báo cáo nên thể hiện điều gì? Có nên tiếp tục ghi “dữ liệu đã cập nhật 07:25” nếu đó là một lần refresh không thành công?

**Câu 9.** Phác thảo một overview và một detail tối giản theo wireframe: mỗi trang chỉ dùng một biểu đồ chính, một nhóm KPI và một bảng/đường truy vết. Giải thích hành trình từ gap tổng đến vùng cần điều tra.

### Gợi ý tự đối chiếu

1. **400 đơn; gross 220 triệu; refund 10 triệu; net 210 triệu; target 200 triệu; gap +10 triệu; attainment 105,0%.** So tháng 10: (210 − 190)/190 = **+10,5%** làm tròn một chữ số. Không kết luận tăng trưởng của từng kênh.
2. **WEB**: actual **96**, target **110**, gap **−14 triệu VND**, attainment khoảng **87,3%**; APP vượt target **+24 triệu** nên che được gap thiếu của WEB khi nhìn tổng.
3. WEB/Bắc: **57 − 66 = −9 triệu**; WEB/Nam: **39 − 44 = −5 triệu**; tổng **−14 triệu**, net **57 + 39 = 96 triệu** đúng overview WEB.
4. APP total **114/90, gap +24**, Bắc **85/74 gap +11**, Nam **29/16 gap +13**; giữ **tháng 11, cutoff, version, phạm vi quyền**. Có nút Back/Overview; trạng thái filter phải rõ.
5. Tháng 10 chỉ có **tổng 190 triệu**, không có WEB/APP riêng; tháng 11 chỉ có **số tháng**, không có chuỗi ngày. Cần dữ liệu chi tiết đúng kỳ, định nghĩa và snapshot để vẽ.
6. Không được sao chép target **200 triệu** vào từng kênh hoặc vùng rồi SUM. Cần target được phân bổ theo grain hợp lệ có phê duyệt, hoặc chỉ so actual với target ở **cấp tổng**, không tính attainment của phân đoạn.
7. Tổng sau RLS có thể chỉ còn **Bắc = 142 triệu VND** (nếu đúng cấu hình và phạm vi được phép), không được mặc định hiện tổng toàn công ty **210 triệu**. Ghi “Tổng theo vùng được cấp quyền” và kiểm ở overview, detail, export và transaction.
8. Phải hiện **revision/kỳ đang thực sự hiển thị**, trạng thái **dữ liệu hiển thị cũ/chưa refresh**, thời điểm thành công gần nhất nếu có. Không sử dụng timestamp của một **lần refresh lỗi** như bằng chứng số đã cập nhật.
9. Overview dùng cards **210/200/+10** và biểu đồ gap WEB −14, APP +24; click WEB mở detail **96/110/−14**, biểu đồ/bảng Bắc −9 và Nam −5; truy vết theo đúng snapshot/quyền rồi quay lại overview.

### Checklist trước khi bàn giao báo cáo hai cấp

- [ ] Có **câu hỏi quyết định** và người dùng chính cho overview lẫn detail.
- [ ] Overview làm rõ **kỳ, phạm vi, trạng thái dữ liệu, KPI và điểm ngoại lệ**.
- [ ] Detail giữ **ngữ cảnh bộ lọc** và phân rã được KPI quan trọng ở cấp có dữ liệu.
- [ ] Có một định nghĩa Metric ID/version dùng chung; actual/target cùng grain hợp lệ.
- [ ] Tổng overview = tổng detail = tổng dữ liệu nguồn sau các bộ lọc được kiểm soát.
- [ ] Không nhân tiền khi JOIN nhiều sự kiện, target hoặc snapshot.
- [ ] Tỷ lệ, tăng trưởng và gap có đúng mẫu số, đơn vị, dấu và kỳ so sánh.
- [ ] Chọn biểu đồ phù hợp câu hỏi; trục, đơn vị, thứ tự và nhãn dễ đọc.
- [ ] Filter, cross-filter, drill-through, Back, trạng thái trống và đa chọn được kiểm thử.
- [ ] Có giới hạn dữ liệu, cutoff, thời điểm refresh/verify và hướng dẫn sử dụng.
- [ ] Phân quyền, export và truy vết giao dịch không vượt quyền người xem.
- [ ] Trang hoạt động trên thiết bị mục tiêu, có thể tiếp cận và hiệu năng được đo.
- [ ] Có hồ sơ nghiệm thu, đầu mối xử lý lỗi và quy trình đổi KPI/target/nguồn sau phát hành.

**Ghi nhớ:** **Trang tổng quan** cho người dùng biết điều gì quan trọng và nơi nên hành động; **trang phân tích chi tiết** giúp họ hiểu chênh lệch được phân bổ ra sao và có đường kiểm chứng. Giá trị của thiết kế BI nằm ở **đường đi rõ ràng từ quyết định tới dữ liệu, với số liệu nhất quán, phạm vi minh bạch và tương tác không làm mất bối cảnh**.
