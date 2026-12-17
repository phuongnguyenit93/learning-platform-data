# Xây dựng cấu trúc thông tin theo câu hỏi cần trả lời

Một báo cáo **Business Intelligence (BI)** có thể chứa đủ số liệu mà vẫn khó dùng: người xem phải tự tìm KPI quan trọng, mở nhiều biểu đồ để biết vấn đề ở đâu, rồi xuất Excel để xác định việc cần làm. Nguyên nhân thường nằm ở **cấu trúc thông tin**: báo cáo được sắp xếp theo những trường dữ liệu hoặc loại biểu đồ có sẵn, thay vì theo **câu hỏi và quyết định** của người dùng.

Thiết kế báo cáo tốt bắt đầu bằng câu hỏi: **Người xem cần quyết định điều gì sau khi đọc báo cáo?** Từ đó mới chọn chỉ số, mức chi tiết, cách trình bày và đường đi đến bằng chứng. Cùng một dữ liệu chuẩn hóa có thể phục vụ nhiều vai trò khác nhau, nhưng báo cáo cho giám đốc kinh doanh, quản lý cửa hàng và người đối soát dữ liệu không nhất thiết có cùng thứ tự nội dung.

Trong module `BUSINESS_INTELLIGENCE`, việc thiết kế báo cáo liên kết trực tiếp với **chuẩn hóa chỉ số, mô hình dữ liệu, kiểm tra số liệu và tổ chức cập nhật** trên Excel, Power BI, Tableau hoặc Looker. Cấu trúc hiển thị phải giúp người dùng hiểu đúng các chỉ số đã được thống nhất, không tạo thêm cách tính riêng ở từng trang.

Sau bài học, bạn có thể:

- Chuyển một yêu cầu mơ hồ thành **câu hỏi, quyết định, chỉ số và bằng chứng cần thiết**.
- Tổ chức báo cáo theo thứ tự **tổng quan → chẩn đoán → chi tiết → hành động**.
- Thiết kế bố cục, điều hướng, bộ lọc và tương tác dựa trên nhiệm vụ người dùng.
- Chọn biểu đồ phù hợp với câu hỏi, giải thích chênh lệch mà không suy diễn nguyên nhân khi chưa có bằng chứng.
- Kiểm thử mức dễ hiểu, khả năng đối soát, hiệu lực bộ lọc và tính nhất quán trên nhiều công cụ BI.

## 1. Câu hỏi và quyết định là điểm bắt đầu

Yêu cầu ban đầu thường mang dạng “Làm dashboard doanh thu đẹp”, “Cho tất cả số liệu kinh doanh lên một trang” hoặc “Thêm biểu đồ theo vùng”. Những câu này chưa cho biết **người xem sẽ làm gì với kết quả**.

Hãy chuyển chúng thành các câu hỏi có thể hành động, ví dụ:

> **Câu hỏi chính:** Trong tháng 7/2026, doanh số sau chiết khấu có đạt mục tiêu không? Nếu chưa, những đơn vị và kênh nào đóng góp nhiều nhất vào khoảng hụt để quản lý ưu tiên kiểm tra?

Câu hỏi chính có thể tách thành một chuỗi:

1. **Trạng thái:** Hiện tại đạt hay chưa đạt? Chênh lệch là bao nhiêu?
2. **So sánh:** Kết quả tốt hơn hay kém hơn kỳ trước, và kỳ nào được xem là tương đương?
3. **Phân rã:** Khoảng hụt nằm ở cửa hàng, vùng, nhóm sản phẩm hoặc kênh nào?
4. **Kiểm chứng:** Những giao dịch và dữ kiện nào tạo nên chênh lệch? Dữ liệu đã đủ và đúng chưa?
5. **Hành động:** Ai cần kiểm tra vấn đề nào trước, trong thời hạn và phạm vi nào?

Không phải báo cáo nào cũng cần đầy đủ năm bước trên. Báo cáo vận hành theo giờ có thể tập trung vào trạng thái và cảnh báo; báo cáo tháng của lãnh đạo có thể dành nhiều không gian hơn cho chênh lệch mục tiêu và xu hướng. Tuy nhiên, **mỗi phần hiển thị nên phục vụ một câu hỏi xác định**, thay vì thêm biểu đồ chỉ vì còn chỗ trống.

### 1.1. Phân biệt câu hỏi, chỉ số và hành động

| Thành phần | Ví dụ | Cần xác định |
|---|---|---|
| **Câu hỏi** | Doanh số tháng này có đạt kế hoạch không? | Thời kỳ, đối tượng, tiêu chí đánh giá. |
| **Chỉ số** | Doanh số sau chiết khấu, mục tiêu, tỷ lệ hoàn thành. | Công thức, đơn vị, phạm vi, trạng thái hợp lệ. |
| **Bằng chứng** | So sánh theo cửa hàng và kênh; bảng giao dịch để đối soát. | Grain, thời gian chốt, nguồn và cách lọc. |
| **Quyết định** | Ưu tiên kiểm tra các nhóm hụt mục tiêu lớn. | Người chịu trách nhiệm và bước xác minh tiếp theo. |

**Câu hỏi là mục tiêu nhận thức; KPI là cách đo; biểu đồ là phương tiện trình bày; hành động là kết quả sử dụng.** Trộn bốn khái niệm này khiến báo cáo có nhiều con số nhưng ít giá trị quyết định.

## 2. Xác định người xem và nhiệm vụ của họ

Trước khi vẽ giao diện, ghi lại **vai trò, tình huống sử dụng, tần suất và mức chi tiết cần thiết**. Với cùng nguồn doanh số:

| Người xem | Nhiệm vụ thường gặp | Câu hỏi ưu tiên | Mức chi tiết mặc định |
|---|---|---|---|
| Ban điều hành | Đánh giá kết quả và chọn hướng ưu tiên. | Có đạt mục tiêu? Chênh lệch tập trung ở đâu? | Tổng công ty, vùng, điểm nổi bật. |
| Quản lý vùng/cửa hàng | Xác định vấn đề để phân công kiểm tra. | Đơn vị/kênh nào hụt? Kéo dài từ khi nào? | Cửa hàng, kênh, ngày, nhóm sản phẩm. |
| Chuyên viên phân tích | Giải thích biến động và kiểm chứng giả thuyết. | Tập giao dịch nào tạo chênh lệch? Có thay đổi phạm vi không? | Dữ liệu phân rã và chi tiết có quyền truy cập. |
| Quản trị báo cáo/dữ liệu | Giữ báo cáo chính xác và cập nhật. | Nguồn đã đủ? Các con số có đối soát? | Log cập nhật, chất lượng, phiên bản chỉ số. |

Một báo cáo chung có thể có **trang tổng quan** cho hầu hết vai trò và **trang chẩn đoán/chi tiết** theo nhu cầu. Việc cá nhân hóa không được vượt quyền dữ liệu: nếu quản lý chỉ được xem vùng mình, các KPI tổng hợp và liên kết drill-through cũng phải tuân thủ chính sách truy cập tương ứng.

Để làm rõ nhu cầu, có thể phỏng vấn ngắn theo các câu hỏi: “Lần gần nhất bạn dùng báo cáo để ra quyết định gì?”, “Nếu chỉ xem trong một phút, bạn cần thấy điều gì trước?”, “Bạn cần biết điều gì để tin vào con số?”, “Khi phát hiện bất thường, bạn tìm tới đâu để kiểm chứng?”.

## 3. Lập bản đồ từ câu hỏi đến thành phần báo cáo

**Question-to-view mapping** là bảng nối mỗi câu hỏi với bằng chứng và cách thể hiện phù hợp. Nó giúp kiểm soát phạm vi trước khi triển khai Excel, Power BI, Tableau hoặc Looker.

| Thứ tự | Câu hỏi phải trả lời | Dữ liệu/KPI cần có | Cách trình bày gợi ý | Hành động sau khi đọc |
|---:|---|---|---|---|
| 1 | Đã đạt mục tiêu chưa? | Thực hiện, mục tiêu, chênh lệch, tỷ lệ hoàn thành. | Thẻ KPI có giá trị, đơn vị, so sánh và mốc cập nhật. | Xác định trạng thái chung. |
| 2 | Xu hướng tốt lên hay xấu đi? | Số đo theo thời gian, kỳ trước tương ứng. | Đường thời gian hoặc cột theo kỳ có trục rõ. | Kiểm tra biến động có kéo dài không. |
| 3 | Chênh lệch nằm ở đâu? | Phân rã theo cửa hàng, kênh; tổng chênh lệch. | Thanh ngang phân kỳ hoặc bảng có cột chênh lệch. | Chọn nhóm ưu tiên. |
| 4 | Điều gì đang tạo ra chênh lệch? | Dữ liệu nhóm nhỏ, cơ cấu bán, lịch sử, giả thuyết. | Ma trận cửa hàng × kênh, biểu đồ bổ trợ, chú thích. | Đưa ra giả thuyết cần kiểm chứng. |
| 5 | Có thể kiểm chứng và thực hiện không? | Dữ liệu chi tiết được cấp quyền, chủ sở hữu, chất lượng nguồn. | Trang chi tiết, bảng giao dịch, thông tin cập nhật. | Giao người kiểm tra và theo dõi. |

**Thứ tự thông tin** cần phản ánh đường suy nghĩ tự nhiên của người xem: biết kết quả chung trước, rồi tìm phần đóng góp lớn nhất vào chênh lệch và xem chứng cứ. Nếu báo cáo bắt người xem chọn 10 bộ lọc hoặc đọc 200 dòng dữ liệu trước khi thấy kết quả chung, thứ tự đó chưa phù hợp với câu hỏi chính.

```mermaid
flowchart TD
    A[Quyết định cần hỗ trợ] --> B[Câu hỏi chính]
    B --> C[Chỉ số và tiêu chí đạt]
    C --> D[Phân rã, xu hướng, so sánh]
    D --> E[Bằng chứng và kiểm tra dữ liệu]
    E --> F[Hành động và người chịu trách nhiệm]
    C -.-> G[Đặc tả KPI / Semantic layer]
    D -.-> G
    E -.-> G
```

Sơ đồ là **logic tổ chức thông tin**, không quy định người dùng chỉ được đi theo một đường. Người có câu hỏi cụ thể vẫn cần tìm nhanh trang chi tiết, bộ lọc hoặc chức năng tìm kiếm.

## 4. Ví dụ xuyên suốt: thiết kế báo cáo doanh số tháng 7

Toàn bộ dữ liệu trong phần này **là số liệu giả định để học**, không phải số liệu của doanh nghiệp thật. Doanh nghiệp có ba cửa hàng A, B, C và hai kênh `web`/`store`. Mục tiêu báo cáo là trả lời câu hỏi chính ở mục 1.

### 4.1. Hợp đồng chỉ số và bối cảnh

| Thuộc tính | Quy ước trong ví dụ |
|---|---|
| Chỉ số | **Doanh số sau chiết khấu** = tổng giá trị bán hợp lệ sau chiết khấu dòng; chưa bao gồm hoàn tiền, thuế và phí giao hàng trong bài tập. |
| Đơn vị | **Triệu VND** cho mọi số trong các bảng dưới đây. |
| Kỳ hiện tại | Tháng **07/2026**, từ 01/07 đến hết 31/07, đã chốt đủ. |
| Kỳ trước | Tháng **06/2026**, từ 01/06 đến hết 30/06, đã chốt đủ, cùng ba cửa hàng và hai kênh. |
| Mục tiêu | Kế hoạch doanh số tháng 07/2026 được phê duyệt cùng grain *tháng × cửa hàng × kênh* và cùng cách tính doanh số. |
| Grain dữ liệu ví dụ | Một dòng cho mỗi tổ hợp `(month, store_id, channel)`. Không có tổ hợp trùng. |
| Thời điểm chốt | Báo cáo có phiên bản dữ liệu tại **03/08/2026 08:00 (Asia/Ho_Chi_Minh)**. |
| Chênh lệch so mục tiêu | `gap = actual − target`; âm nghĩa là hụt kế hoạch. |
| Tỷ lệ hoàn thành | `actual / target × 100%`; nếu mục tiêu bằng 0 thì không tự gán 0%. |
| Biến động so tháng trước | `(actual − previous) / previous × 100%` nếu mẫu số khác 0. |

Vì tháng 6 có **30 ngày** và tháng 7 có **31 ngày**, biến động tổng tháng có thể chịu ảnh hưởng của số ngày khác nhau. Nếu cần đánh giá nhịp bán, bổ sung doanh số **bình quân mỗi ngày** theo cùng quy tắc thay vì diễn giải mọi thay đổi tổng như tăng năng suất.

### 4.2. Dữ liệu gốc dùng cho thiết kế thông tin

| Cửa hàng | Kênh | Thực hiện 07/2026 | Mục tiêu 07/2026 | Thực hiện 06/2026 | Chênh so mục tiêu |
|---|---|---:|---:|---:|---:|
| A | web | 260 | 300 | 230 | −40 |
| A | store | 460 | 500 | 420 | −40 |
| B | web | 120 | 180 | 170 | −60 |
| B | store | 380 | 420 | 380 | −40 |
| C | web | 330 | 300 | 300 | +30 |
| C | store | 550 | 500 | 500 | +50 |
| **Tổng** | | **2.100** | **2.200** | **2.000** | **−100** |

Đây là **một bảng có sáu tổ hợp**, không cộng dòng tổng như bản ghi thứ bảy khi tính KPI. Các giá trị `actual`, `target`, `previous` cùng đơn vị, cùng phạm vi và không có giá trị thiếu trong bộ ví dụ.

Từ bảng này ta kiểm tra được:

- **Thực hiện toàn bộ:** `2.100` triệu VND; **mục tiêu:** `2.200` triệu VND.
- **Tỷ lệ hoàn thành:** `2.100 / 2.200 × 100% = 95,45%`.
- **Chênh lệch mục tiêu:** `2.100 − 2.200 = −100` triệu VND.
- **Biến động so tháng 6:** `(2.100 − 2.000) / 2.000 × 100% = +5,00%`.
- **Bình quân ngày dương lịch:** tháng 7 `2.100/31 ≈ 67,74` triệu/ngày, tháng 6 `2.000/30 ≈ 66,67` triệu/ngày, tăng xấp xỉ **1,61%**. Đây là góc nhìn bổ sung, không thay cho KPI tổng tháng.

### 4.3. Kết quả theo cửa hàng

| Cửa hàng | Thực hiện | Mục tiêu | Chênh mục tiêu | Hoàn thành | Tháng trước | Biến động so tháng trước |
|---|---:|---:|---:|---:|---:|---:|
| A | 720 | 800 | −80 | 90,00% | 650 | +10,77% |
| B | 500 | 600 | **−100** | **83,33%** | 550 | −9,09% |
| C | 880 | 800 | +80 | 110,00% | 800 | +10,00% |
| **Tổng** | **2.100** | **2.200** | **−100** | **95,45%** | **2.000** | **+5,00%** |

**Nhận định trực tiếp từ số liệu:** Toàn doanh nghiệp **hụt 100 triệu VND so mục tiêu**. Cửa hàng B hụt nhiều nhất theo giá trị tuyệt đối (**−100**), A hụt **−80**, trong khi C vượt **+80** và bù một phần. Theo kênh, `web` đạt **710** so mục tiêu **780** (hụt **−70**), `store` đạt **1.390** so mục tiêu **1.420** (hụt **−30**). Trong các tổ hợp cửa hàng × kênh, **B/web hụt 60 triệu VND**, lớn nhất theo mức hụt từng tổ hợp.

**Không kết luận nguyên nhân chỉ từ chênh lệch.** B/web có thể hụt vì thiếu hàng, lưu lượng, tỷ lệ chuyển đổi, gián đoạn website, chính sách giá hoặc mục tiêu phân bổ không phù hợp. Các nguyên nhân đó là **giả thuyết cần thêm dữ liệu**. Báo cáo nên dẫn người xem tới thông tin kiểm chứng thay vì viết “B/web giảm do marketing kém” khi chưa có bằng chứng.

## 5. Xây dựng cấu trúc ba tầng thông tin

Với câu hỏi “Đạt mục tiêu chưa, hụt ở đâu và ưu tiên gì?”, một cấu trúc thông tin hiệu quả có thể gồm ba tầng:

### Tầng 1 — Tổng quan để quyết định nhanh

Mục tiêu: người xem nhận ra **kết quả chung và mức độ chênh lệch** mà không phải tương tác.

- Tiêu đề nêu **đối tượng, kỳ và nội dung:** “Doanh số sau chiết khấu — 07/2026”.
- Thẻ KPI chính: **2.100 triệu VND**, mục tiêu **2.200**, hoàn thành **95,45%**, khoảng hụt **−100**.
- So sánh bổ sung: **+5,00%** so tháng 6, có nhãn rõ “so tháng trước”.
- Câu kết luận ngắn: “Chưa đạt mục tiêu; B hụt nhiều nhất, C bù một phần”.
- Mốc dữ liệu: “Dữ liệu đã chốt, cập nhật 03/08/2026 08:00 +07”.

Không nên biến khu vực đầu trang thành 12 thẻ có trọng số giống nhau. Khi mục tiêu chính là **đạt kế hoạch**, tỷ lệ hoàn thành và chênh lệch phải nổi bật hơn các số liệu phụ như số lượng cửa hàng hoặc tổng lượt xem báo cáo.

### Tầng 2 — Phân rã để tìm nơi cần chú ý

Mục tiêu: chỉ ra **những nhóm đóng góp lớn nhất vào khoảng chênh lệch**.

- Biểu đồ thanh ngang **chênh lệch theo cửa hàng**: B `−100`, A `−80`, C `+80`, có đường 0 và nhãn đơn vị.
- Ma trận **cửa hàng × kênh** với số tiền chênh lệch: người xem thấy B/web `−60` cần kiểm tra trước.
- Biểu đồ xu hướng ngày/tuần chỉ xuất hiện nếu dữ liệu theo thời gian đủ chi tiết và câu hỏi cần biết **vấn đề xảy ra khi nào**. Dữ liệu bảng giả định chỉ có cấp tháng nên **không thể tự dựng xu hướng ngày** từ nó.

Thứ tự sắp xếp nên dựa vào **mức độ cần hành động**, chẳng hạn từ hụt lớn đến vượt mục tiêu. Nếu báo cáo chủ yếu phục vụ kiểm soát mục tiêu, không tự động xếp theo doanh thu cao nhất vì cửa hàng C có doanh thu cao nhưng lại vượt kế hoạch.

### Tầng 3 — Chi tiết và kiểm chứng trước hành động

Mục tiêu: giúp quản lý đặt câu hỏi tiếp theo và kiểm tra giả thuyết.

- Chọn **B/web** để mở trang chi tiết nhóm, xem doanh số theo ngày, sản phẩm, tỷ lệ chuyển đổi hoặc tình trạng hết hàng **nếu** các nguồn và định nghĩa này có sẵn.
- Cho phép truy về giao dịch đủ quyền và đối chiếu với kết quả tổng; hiển thị bộ lọc đang áp, nguồn dữ liệu, thời điểm chốt.
- Có vùng **ghi chú/kết luận đã được xác minh** và đầu việc kiểm tra; phân biệt nhãn “phát hiện trong số liệu” với “nguyên nhân đã kiểm chứng”.
- Nếu dữ liệu chi tiết chưa sẵn có, cần ghi **“cần kiểm chứng”** và chỉ định nguồn/cá nhân phụ trách, không giả lập một kết luận.

```mermaid
flowchart TD
    A[Tổng quan: 2.100 / 2.200 - hụt 100] --> B[Phân rã theo cửa hàng]
    B --> C[Chọn B: hụt 100]
    C --> D[Phân rã kênh của B]
    D --> E[Chọn B/web: hụt 60]
    E --> F[Chi tiết, chứng cứ, kiểm tra nguyên nhân]
    F --> G[Đầu việc và người phụ trách]
```

Đây là một **đường đi phân tích**, không phải kết luận rằng B/web đã gây ra toàn bộ chênh lệch của doanh nghiệp.

## 6. Bản phác thảo bố cục (wireframe)

Bố cục nên diễn đạt thứ tự đọc và vị trí tìm câu trả lời **trước khi tô màu hoặc chọn thư viện biểu đồ**. Một wireframe desktop có thể như sau:

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ DOANH SỐ SAU CHIẾT KHẤU — THÁNG 07/2026              Cập nhật: 03/08 │
│ Phạm vi: 3 cửa hàng | Kênh: web + store | Kỳ đã chốt | [Đặt lại lọc] │
├─────────────────────────────────────────────────────────────────────────┤
│ THỰC HIỆN        MỤC TIÊU         HOÀN THÀNH        SO THÁNG TRƯỚC    │
│ 2.100 triệu      2.200 triệu      95,45%            +5,00%           │
│                   Chênh lệch mục tiêu: −100 triệu                     │
├─────────────────────────────────────────────────────────────────────────┤
│ CÂU TRẢ LỜI NGẮN: Chưa đạt; B hụt 100, C vượt 80, bù một phần.       │
├───────────────────────────────┬─────────────────────────────────────────┤
│ CHÊNH LỆCH THEO CỬA HÀNG      │ MA TRẬN CỬA HÀNG × KÊNH              │
│ B  −100                       │ A: web −40 | store −40                │
│ A   −80                       │ B: web −60 | store −40                │
│ C   +80                       │ C: web +30 | store +50                │
│ (đường mốc 0, triệu VND)      │ Chọn nhóm để xem chi tiết             │
├───────────────────────────────┴─────────────────────────────────────────┤
│ KIỂM CHỨNG / HÀNH ĐỘNG: B/web −60 → xem chi tiết; kiểm tra nguyên nhân│
│ Định nghĩa KPI | nguồn dữ liệu | phiên bản | trạng thái chất lượng    │
└─────────────────────────────────────────────────────────────────────────┘
```

Các khối trên cùng **không độc lập với nhau**: giá trị 2.100, mục tiêu 2.200, chênh −100 và tỷ lệ 95,45% phải được tính theo **cùng phạm vi lọc và cùng thời điểm chốt**. Khi chọn riêng cửa hàng B, không giữ tỷ lệ hoàn thành toàn doanh nghiệp trong thẻ “B” mà quên cập nhật mục tiêu của B.

Trên màn hình nhỏ, ưu tiên thứ tự dọc: **tiêu đề/bối cảnh → KPI/chênh lệch → phát hiện chính → phân rã → chi tiết**. Không cố thu nhỏ ma trận nhiều cột khiến chữ và con số khó đọc; có thể chuyển sang danh sách nhóm, chọn lọc hoặc trang riêng. Với báo cáo in/PDF, cần bảo đảm kết luận chính và bộ lọc áp dụng vẫn hiển thị khi không có tương tác.

## 7. Chọn hình thức trình bày theo loại câu hỏi

Không có biểu đồ tốt cho mọi chỉ số. Chọn dựa vào **động từ trong câu hỏi**: so sánh, thay đổi theo thời gian, phân rã, phân bố hay kiểm chứng.

| Câu hỏi | Cách thể hiện ưu tiên | Vì sao phù hợp | Điều cần tránh |
|---|---|---|---|
| Giá trị hiện tại so với mục tiêu? | Thẻ KPI + chênh lệch; thanh/bullet actual-vs-target. | Cho thấy kết quả và mốc cần đạt. | Thẻ chỉ có số lớn, thiếu mục tiêu hoặc đơn vị. |
| Nhóm nào hụt mục tiêu nhiều nhất? | Thanh ngang có mốc 0, sắp theo chênh lệch. | Dễ so độ lớn và dấu âm/dương. | Chỉ tô màu mà không ghi giá trị. |
| Chỉ số biến động theo thời gian thế nào? | Đường hoặc cột ngày/tuần/tháng. | Thấy xu hướng, điểm gãy, mùa vụ. | Nối các ngày thiếu dữ liệu thành đường liền như số thực. |
| Chênh lệch từ nhóm nào bù/trừ nhóm nào? | Waterfall hoặc bảng phân rã có tổng đối soát. | Dễ thấy đóng góp tăng và giảm. | Cộng các nhóm chồng lấn rồi xem là tổng. |
| Cửa hàng và kênh nào cần kiểm tra? | Ma trận cửa hàng × kênh, số tiền + tô sắc độ có chú giải. | Tìm tổ hợp có độ lệch lớn. | Dùng màu mà không có số, không nêu đơn vị. |
| Giao dịch nào tạo nên kết quả? | Bảng chi tiết có tìm kiếm, lọc và drill-through. | Phục vụ truy vết và xuất dữ liệu có quyền. | Đưa hàng nghìn dòng lên trang tổng quan. |
| Cơ cấu tỷ trọng giữa vài nhóm? | Thanh xếp chồng hoặc bảng tỷ trọng. | Cho thấy phần đóng góp vào tổng có phân nhóm loại trừ nhau. | Pie có quá nhiều lát, nhóm trùng hoặc tổng không rõ. |

Với các số **−100, −80, +80**, biểu đồ thanh phân kỳ có đường **0** giúp người xem phân biệt hụt và vượt. Nếu dùng chỉ một thang màu đỏ–xanh, phải kèm dấu `+`/`−`, nhãn, chú giải và khả năng đọc khi không nhận biết màu sắc. Không dùng biểu đồ 3D hoặc cắt trục để tạo cảm giác chênh lệch lớn hơn thực tế.

### 7.1. Viết tiêu đề mang thông tin

So sánh hai kiểu tiêu đề:

- **Chung chung:** “Doanh thu theo cửa hàng”.
- **Theo câu hỏi:** “B hụt mục tiêu nhiều nhất (−100 triệu VND); C vượt +80 triệu VND”.

Tiêu đề theo kết luận giúp người xem nhanh chóng nắm nội dung, **nếu** kết luận đúng với bộ lọc hiện tại. Khi biểu đồ tương tác, tiêu đề kết luận phải cập nhật động hoặc dùng tên trung tính; không để tiêu đề cố định “B hụt nhiều nhất” khi người dùng đã chọn chỉ cửa hàng C. Kết luận có thể nêu một **phát hiện đã quan sát**, không nên biến giả thuyết thành sự thật.

## 8. Thiết kế điều hướng và tương tác theo đường câu hỏi

Tương tác có ích khi rút ngắn đường đi từ **phát hiện → bằng chứng**, không chỉ để trang báo cáo sinh động.

| Tương tác | Khi nào dùng | Quy tắc cần ghi rõ |
|---|---|---|
| **Bộ lọc kỳ** | Khi cần so các tháng hoặc khoảng ngày. | Mặc định kỳ đã chốt; chỉ hiển thị chỉ số tương ứng khi dữ liệu đủ. |
| **Bộ lọc cửa hàng/vùng** | Khi mỗi vai trò xem nhóm phụ trách. | Không vượt quyền RLS; tổng, mục tiêu, chênh phải thay đổi cùng nhau. |
| **Bộ lọc kênh** | Khi muốn so web với cửa hàng. | Hiển thị trạng thái bộ lọc; giải thích nhóm tổng có bao gồm kênh nào. |
| **Click vào thanh/ma trận** | Khi muốn chọn nhóm hụt để tìm hiểu. | Hành vi cross-filter/cross-highlight rõ ràng, có cách bỏ chọn. |
| **Drill-through** | Khi cần chuyển từ B/web sang chi tiết. | Giữ đúng kỳ, cửa hàng, kênh, quyền truy cập và đường quay lại. |
| **Tooltip** | Khi người xem cần mẫu số, mục tiêu, nguồn, diễn giải. | Thông tin ngắn, không giấu bằng chứng bắt buộc trong tooltip. |
| **Đặt lại bộ lọc** | Khi đã tương tác nhiều lần. | Trở về phạm vi và kỳ mặc định được mô tả công khai. |
| **Xuất dữ liệu** | Khi cần kiểm chứng bên ngoài báo cáo. | Xuất đúng phạm vi đã cấp quyền, kèm định nghĩa/đơn vị/as-of. |

Một thiết kế dễ mắc lỗi là cho phép lọc **chỉ phần thực hiện** nhưng mục tiêu vẫn là toàn công ty: tỷ lệ hoàn thành lập tức sai. Cần kiểm soát mức chi tiết của **bảng mục tiêu** và bảo đảm mỗi tổ hợp kỳ × cửa hàng × kênh được nối chính xác, hoặc hiển thị rõ khi không có mục tiêu tương ứng.

**Ví dụ thao tác đúng:** Người quản lý mở báo cáo toàn công ty, thấy chênh `−100`; chọn B, các thẻ đổi thành `thực hiện 500`, `mục tiêu 600`, `chênh −100`; chọn `web`, các thẻ đổi thành `120`, `180`, `−60`; drill-through vẫn giữ `B/web/07-2026`. Nếu người xem bỏ lọc `web` rồi quay lại, trang cần thể hiện trạng thái lọc mới để tránh hiểu dữ liệu cũ là dữ liệu hiện hành.

### 8.1. Trường hợp thiếu dữ liệu và phạm vi không tương thích

Phân biệt ít nhất ba trạng thái:

1. **Giá trị bằng 0 đã xác minh**: có dữ liệu đầy đủ và kết quả bằng 0; trình bày `0`.
2. **Chưa có dữ liệu / chưa chốt kỳ**: dùng nhãn “Chưa đủ dữ liệu”, không tự điền `0` để đồ thị đẹp.
3. **Không áp dụng hoặc mẫu số bằng 0**: hiển thị `N/A` hoặc nhãn phù hợp; không gọi tỷ lệ `0%` nếu không có cơ sở.

Nếu người xem chọn một nhóm không có mục tiêu hợp lệ, KPI “tỷ lệ hoàn thành” phải theo hợp đồng đã chốt, thường không tính được; có thể hiển thị giá trị thực hiện và thông báo “Chưa có mục tiêu phù hợp” thay vì bịa mẫu số.

## 9. Tính nhất quán với mô hình dữ liệu và KPI

Thiết kế thông tin phải tương thích với **grain** và **đặc tả chỉ số**. Trong ví dụ, bảng mục tiêu và bảng thực hiện được so tại grain `(month, store_id, channel)`. Nếu dữ liệu giao dịch có nhiều dòng/đơn, không nối trực tiếp mỗi dòng giao dịch với mục tiêu cùng cấp rồi `SUM(target)` — như vậy mục tiêu sẽ bị **nhân theo số giao dịch**.

Hai phương án an toàn:

- **Tổng hợp thực hiện lên grain mục tiêu trước khi nối** theo kỳ × cửa hàng × kênh, kiểm tra mỗi khóa chỉ xuất hiện một lần.
- **Giữ fact riêng cho thực hiện và mục tiêu** cùng các dimension dùng chung; định nghĩa measure ở semantic layer rồi để công cụ tính theo bộ lọc tương ứng, kiểm thử các tổ hợp lọc.

Tương tự, đếm khách hàng duy nhất hoặc tỷ lệ chuyển đổi không thể luôn cộng/trung bình từ các dòng tổng hợp. Khi biểu đồ đổi từ cửa hàng sang công ty, phải **tính lại trên cùng tập đối tượng đủ điều kiện** thay vì cộng các chỉ số không cộng được.

### 9.1. SQL đối soát bảng số liệu ví dụ

Đoạn SQL sau dùng cú pháp **PostgreSQL** và bộ dữ liệu **sáu tổ hợp** từ mục 4. Có thể chạy độc lập để tạo số tổng theo cửa hàng và toàn công ty, rồi dùng làm dữ liệu kiểm tra wireframe.

```sql
WITH sample(store_id, channel, actual, target, previous) AS (
    VALUES
        ('A', 'web',   260::numeric, 300::numeric, 230::numeric),
        ('A', 'store', 460::numeric, 500::numeric, 420::numeric),
        ('B', 'web',   120::numeric, 180::numeric, 170::numeric),
        ('B', 'store', 380::numeric, 420::numeric, 380::numeric),
        ('C', 'web',   330::numeric, 300::numeric, 300::numeric),
        ('C', 'store', 550::numeric, 500::numeric, 500::numeric)
),
summarized AS (
    SELECT store_id, SUM(actual) AS actual,
           SUM(target) AS target, SUM(previous) AS previous
    FROM sample
    GROUP BY store_id
    UNION ALL
    SELECT 'TOTAL', SUM(actual), SUM(target), SUM(previous)
    FROM sample
)
SELECT
    store_id,
    actual,
    target,
    actual - target AS target_gap,
    ROUND(100.0 * actual / NULLIF(target, 0), 2)
        AS target_attainment_pct,
    previous,
    ROUND(100.0 * (actual - previous) / NULLIF(previous, 0), 2)
        AS previous_change_pct
FROM summarized
ORDER BY CASE WHEN store_id = 'TOTAL' THEN 1 ELSE 0 END, store_id;
```

Kết quả cần khớp **A: 720/800/650; B: 500/600/550; C: 880/800/800; TOTAL: 2.100/2.200/2.000**. Nếu SQL và thẻ KPI trên trang không khớp, cần xem lại bộ lọc, cách nối mục tiêu, trạng thái giao dịch hoặc cách xử lý bản ghi bị trùng trước khi sửa giao diện.

Trong **Power BI**, nếu nguồn đã có bảng `Sales` và `Targets` cùng các dimension chuẩn, có thể định nghĩa `Actual = SUM(Sales[net_sales])`, `Target = SUM(Targets[target_sales])`, `Gap = [Actual] - [Target]`, `Attainment = DIVIDE([Actual], [Target])`. Đặt `Target` và `Actual` dưới **cùng chiều lọc tháng/cửa hàng/kênh**. Trong **Excel**, dùng PivotTable/Data Model hoặc `SUMIFS` theo các khóa tương tự. Trong **Tableau** và **Looker**, giữ cùng định nghĩa thông qua mô hình được quản trị, tránh tính một KPI khác bằng trường tính tự tạo trên mỗi trang.

## 10. Quy tắc thị giác giúp người xem đọc đúng thứ tự

Thiết kế trực quan là phương tiện **làm nổi bật cấu trúc thông tin**, không phải mục tiêu tự thân.

- **Phân cấp rõ:** tiêu đề trang và kết luận nổi bật; KPI chính lớn hơn KPI phụ; nhãn, nguồn và chú thích nhỏ hơn nhưng vẫn đọc được.
- **Nhóm theo chức năng:** đặt thực hiện, mục tiêu, chênh lệch và tỷ lệ cạnh nhau; đặt các biểu đồ chẩn đoán liên quan trong một vùng thị giác.
- **Nhất quán ngôn ngữ:** dùng cùng một tên chỉ số và đơn vị trên trang, tooltip, bảng chi tiết, file xuất và tài liệu KPI.
- **Nhất quán dấu:** số âm nghĩa là hụt mục tiêu, số dương là vượt; không đổi ý nghĩa màu giữa hai biểu đồ.
- **Dễ so sánh:** biểu đồ thanh so chênh lệch có mốc 0 rõ; dùng cùng đơn vị và phạm vi khi đặt hai nhóm cạnh nhau.
- **Giảm nhiễu:** bỏ viền/trang trí thừa, biểu đồ 3D, nhãn trùng và số liệu không góp phần trả lời câu hỏi.
- **Dễ tiếp cận:** màu đi kèm nhãn/dấu/ký hiệu; tương phản đủ đọc; cung cấp tiêu đề và nội dung thay thế phù hợp khi xuất/nhúng.

**Đơn vị phải hiện rõ**: `2.100` với nhãn “triệu VND”, không ghi `2.100` mơ hồ có thể bị hiểu thành đơn vị nghìn, triệu hoặc tỷ. Quy ước hiển thị số thập phân nhất quán: ví dụ `95,45%` và `−100 triệu VND`; tránh bảng dùng `95.45` trong khi thẻ dùng `0,9545` mà không giải thích.

### 10.1. Cân bằng thông tin và diện tích

Không cố nén mọi phân tích vào một trang. Nếu biểu đồ đang làm người dùng đọc chậm, hỏi **“Nó trả lời câu hỏi nào?”** rồi quyết định giữ, chuyển vào trang chi tiết hay bỏ. Một trang tổng quan có thể chỉ cần 1–2 hàng KPI và 2 phần phân rã chính. Người dùng chuyên sâu vẫn có thể truy cập các bảng chi tiết ở tầng sau.

Thứ tự thị giác phải hỗ trợ việc **quét nhanh** từ đầu trang tới câu trả lời; vị trí cố định của bộ lọc kỳ/phạm vi giúp tránh hiểu một con số ngoài bối cảnh. Trên thiết bị nhỏ, duy trì trình tự nội dung khi các cột xếp chồng.

## 11. Kiểm tra báo cáo theo nhiệm vụ thực tế

Kiểm thử giao diện không dừng ở việc “biểu đồ có hiển thị không”. Hãy đưa **câu hỏi ban đầu** cho người dùng thử và quan sát họ tìm câu trả lời như thế nào.

| Nhiệm vụ thử | Kỳ vọng với ví dụ | Phát hiện nếu không đạt |
|---|---|---|
| Kể lại trạng thái trong một lần xem | “Đạt **95,45%**, hụt **100 triệu** so mục tiêu; tăng **5%** so tháng 6.” | KPI không có nhãn hoặc người xem nhầm tỷ lệ hoàn thành với tăng trưởng. |
| Chỉ nơi cần chú ý | Người xem xác định **B hụt −100**, A hụt −80, C vượt +80. | Biểu đồ sắp theo doanh thu tuyệt đối thay vì chênh lệch mục tiêu. |
| Tìm tổ hợp hụt lớn nhất | Chọn **B/web, −60 triệu**. | Ma trận không rõ kênh/cửa hàng hoặc không có dấu âm/dương. |
| Chọn riêng B | KPI đổi thành `500/600`, hụt `−100`, hoàn thành **83,33%**. | Bộ lọc áp thực hiện nhưng không áp mục tiêu. |
| Chọn B rồi chọn web | KPI đổi thành `120/180`, hụt **−60**, hoàn thành **66,67%**. | Bộ lọc không giữ trạng thái, drill-through sai phạm vi. |
| Truy về số liệu | Tổng sáu tổ hợp cho ra `2.100` và `2.200`. | Nhân dòng khi nối bảng, dữ liệu lỗi hoặc nhãn đơn vị sai. |
| Kiểm tra trạng thái nguồn | Báo cáo ghi kỳ chốt, as-of và nguồn/phiên bản rõ. | Ngày chưa đầy đủ bị coi là 0 hoặc không giải thích được thay đổi số. |
| Thử người dùng ít quyền | Chỉ xem đơn vị và phần KPI được cấp. | Lộ tổng toàn công ty qua thẻ tổng hoặc xuất dữ liệu. |

Tập hợp các câu hỏi thử nên gồm **người ít quen dashboard** và **người cần chẩn đoán chi tiết**. Quan sát họ có cần hỏi lại “con số này là gì”, “đã lọc gì”, “bấm đâu để xem tiếp” không. Những câu hỏi đó là tín hiệu cần cải thiện cấu trúc thông tin hoặc nhãn, không nhất thiết cần thêm biểu đồ.

### 11.1. Kiểm tra số liệu trước khi đánh giá giao diện

Trong ví dụ cần đối soát đồng thời:

1. `720 + 500 + 880 = 2.100` triệu VND; mục tiêu `800 + 600 + 800 = 2.200`.
2. Chênh theo cửa hàng `−80 − 100 + 80 = −100` triệu VND.
3. Chênh theo kênh `−70 − 30 = −100` triệu VND.
4. Tổng các tổ hợp hụt riêng lẻ `−40 − 40 − 60 − 40 = −180`, tổ hợp vượt `+30 + 50 = +80`; cộng lại **−100**.
5. Dữ liệu `actual`, `target`, `previous` phải cùng phạm vi và cùng đơn vị; bộ lọc không tự tạo bản ghi mục tiêu bị lặp.

Nếu báo cáo không đạt những đối soát đó, **không thể sửa bằng màu sắc hoặc bố cục**. Cần xử lý nguyên nhân ở mô hình dữ liệu, định nghĩa KPI hoặc phép tính.

## 12. Lập tài liệu bàn giao và tổ chức cập nhật

Báo cáo phục vụ quyết định cần tiếp tục hoạt động đúng sau khi người thiết kế ban đầu không còn trực tiếp bảo trì. Vì vậy, tài liệu tối thiểu nên ghi:

| Mục bàn giao | Nội dung cụ thể |
|---|---|
| Mục tiêu báo cáo | Câu hỏi chính, các quyết định được hỗ trợ và nhóm người xem. |
| Bản đồ câu hỏi → nội dung | Mỗi khu vực/trang trả lời câu hỏi nào, đường đi tới chi tiết. |
| Hợp đồng chỉ số | Công thức, đơn vị, kỳ, múi giờ, phạm vi, cách xử lý 0/`NULL`, mẫu số. |
| Nguồn và grain | Fact/dimension, khóa, bảng mục tiêu, mức tổng hợp và điều kiện loại trừ. |
| Tương tác | Bộ lọc mặc định, cơ chế chọn, drill-through, đặt lại và xuất dữ liệu. |
| Quyền truy cập | Nhóm được xem, RLS, các chỉ số/cột nhạy cảm, quyền tải xuống. |
| Tần suất và chất lượng | Lịch cập nhật, as-of, trạng thái chốt, kiểm tra đối soát và cảnh báo lỗi. |
| Tiêu chí nghiệm thu | Các nhiệm vụ thử, kết quả mẫu, người duyệt và phiên bản phát hành. |
| Quản lý thay đổi | Khi thêm KPI, đổi định nghĩa kỳ hoặc thay cấu trúc tổ chức thì ai duyệt và kiểm thử lại? |

Khi thêm một yêu cầu mới, chẳng hạn “so doanh số theo nhóm sản phẩm”, hãy xác định **câu hỏi và quyết định mới** rồi xét nó thuộc trang tổng quan hay trang chẩn đoán. Không thêm một biểu đồ mới ngay vào đầu trang khiến trọng tâm đạt mục tiêu bị loãng.

Nếu nguồn dữ liệu chỉ được cập nhật vào sáng hôm sau, báo cáo phải hiển thị đúng **độ trễ**. Có thể thiết kế lịch làm mới cho Power BI, Tableau hoặc Looker và quy trình xuất Excel theo cùng thời điểm công bố; không để tệp Excel của bộ phận này dùng snapshot cũ trong khi dashboard bộ phận khác dùng snapshot mới mà không có nhãn phiên bản.

## 13. Bài tập thực hành và tự đối chiếu

Dùng **đúng sáu tổ hợp** ở mục 4 và đơn vị **triệu VND**. Tự trả lời trước khi xem đáp án.

1. Viết một câu hỏi chính cho báo cáo, đề xuất ba câu hỏi phụ theo thứ tự và cho biết phần nào nên nằm ở đầu trang.
2. Tính doanh số thực hiện, mục tiêu, khoảng chênh và tỷ lệ hoàn thành của toàn doanh nghiệp. Vì sao không được dùng số tăng trưởng tháng trước thay thế tỷ lệ hoàn thành?
3. Nếu chỉ được chọn một biểu đồ để phát hiện cửa hàng cần kiểm tra trước, bạn chọn loại nào và sắp xếp theo tiêu chí gì?
4. Người xem chọn cửa hàng B và kênh `web`. Thẻ KPI phải hiện thực hiện, mục tiêu, chênh lệch và tỷ lệ hoàn thành bao nhiêu?
5. Thiết kế một đường **drill-through** từ tổng công ty đến B/web. Những bộ lọc và metadata nào phải được giữ lại?
6. Nếu tác giả báo cáo khẳng định “do marketing yếu nên B/web hụt 60 triệu”, điều gì chưa được chứng minh? Bạn sẽ đưa các câu hỏi kiểm chứng nào vào trang chi tiết?
7. Nếu nguồn chỉ có bảng sáu tổ hợp theo **tháng**, người thiết kế có thể dựng một biểu đồ doanh số **theo từng ngày** của tháng 7 từ đó không? Nếu không, cần dữ liệu gì?
8. Khi `actual` được lọc riêng kênh `web` nhưng `target` vẫn là mục tiêu cả hai kênh, tỷ lệ hoàn thành hiển thị bị sai như thế nào? Nêu cách sửa.

### Đáp án tự đối chiếu

1. Ví dụ câu hỏi chính: “Tháng 7 đã đạt mục tiêu chưa, hụt ở đơn vị/kênh nào cần ưu tiên kiểm tra?”. Câu hỏi phụ: **đạt bao nhiêu → nhóm nào chênh nhiều → dữ liệu/giả thuyết nào cần kiểm chứng**. Đặt kết quả chung và khoảng chênh ở đầu trang.
2. `2.100` thực hiện, `2.200` mục tiêu, `−100` triệu VND, hoàn thành **95,45%**. Tăng trưởng so tháng 6 là **+5,00%**, trả lời **so quá khứ**, không trả lời **đạt mục tiêu hay chưa**.
3. Thanh ngang phân kỳ có đường 0, sắp theo chênh so mục tiêu từ hụt lớn tới vượt: **B −100, A −80, C +80**. Trục/nhãn dùng triệu VND.
4. B/web: thực hiện **120**, mục tiêu **180**, chênh **−60** triệu VND, hoàn thành `120/180 × 100%` = **66,67%**.
5. Giữ **tháng 07/2026**, cửa hàng **B**, kênh **web**, đơn vị tiền và quyền người xem; hiển thị **as-of 03/08/2026 08:00 +07**, định nghĩa chỉ số và đường trở về trang tổng quan.
6. Bảng chỉ chứng minh **khoảng hụt**, không chứng minh **nguyên nhân**. Có thể kiểm tra lưu lượng web, chuyển đổi, hết hàng, giá, chương trình khuyến mãi, độ đầy đủ nguồn và phương pháp phân bổ mục tiêu; phải có bằng chứng trước khi kết luận.
7. **Không.** Dữ liệu tổng theo tháng không cho biết giao dịch phân bố vào ngày nào. Cần fact giao dịch hoặc bảng tổng hợp **theo ngày** với trạng thái nguồn đã chốt trước khi vẽ xu hướng ngày.
8. `actual_web=710` mà dùng `target_all=2.200` sẽ cho **32,27%**, là tỷ lệ vô nghĩa nếu gắn nhãn “hoàn thành mục tiêu web”. Mục tiêu `web` đúng là **780**, vì vậy tỷ lệ hoàn thành của web là `710/780 × 100% ≈ 91,03%`. Cần lọc/quan hệ đúng cả actual và target theo kênh.

## 14. Checklist xây dựng cấu trúc thông tin theo câu hỏi

| Câu hỏi tự kiểm tra | Tiêu chí chấp nhận |
|---|---|
| Người xem cần quyết định gì? | Có một câu hỏi chính, chủ sở hữu và tình huống sử dụng rõ ràng. |
| Người xem thấy câu trả lời chính ở đâu? | Kết quả, kỳ, mục tiêu và chênh lệch xuất hiện ngay vùng tổng quan. |
| Mỗi thành phần trả lời câu hỏi nào? | Không có biểu đồ “để trang cho đẹp” mà không phục vụ nhiệm vụ. |
| Có đường đi từ phát hiện đến bằng chứng không? | Có phân rã, chi tiết, thông tin nguồn và trạng thái dữ liệu. |
| Bộ lọc có nhất quán không? | KPI thực hiện, mục tiêu, kỳ trước đều dùng cùng phạm vi hợp lệ. |
| Biểu đồ có phù hợp phép so sánh không? | Có đúng loại biểu đồ, đơn vị, dấu, trục, chú giải và mức chi tiết. |
| Dữ liệu có đối soát được không? | Tổng theo các chiều hợp lệ khớp tổng toàn bộ; tránh nhân bản fact/mục tiêu. |
| Kết luận có được dữ liệu chứng minh không? | Phân biệt phát hiện quan sát với giả thuyết nguyên nhân. |
| Người dùng ít quyền có được bảo vệ không? | Không lộ dữ liệu ngoài quyền qua trang, drill, xuất tệp hoặc mart tổng. |
| Báo cáo có còn hiểu được sau khi xuất/in không? | Câu trả lời, kỳ, bộ lọc, nguồn, as-of vẫn hiển thị rõ. |
| Báo cáo có thể vận hành lâu dài không? | Có lịch cập nhật, kiểm tra chất lượng, tài liệu chỉ số và quản lý thay đổi. |

**Ghi nhớ:** Cấu trúc thông tin của một báo cáo BI tốt đi từ **câu hỏi cần trả lời** đến **quyết định cần hỗ trợ**, rồi mới đến KPI, biểu đồ và tương tác. Hãy để người xem nhìn thấy **kết quả chính**, xác định **nơi phát sinh chênh lệch**, truy đến **bằng chứng đáng tin cậy** và hiểu **bước kiểm tra tiếp theo**. Một báo cáo có giá trị khi người dùng trả lời được câu hỏi kinh doanh nhanh, chính xác và trong đúng phạm vi dữ liệu được phép xem.
