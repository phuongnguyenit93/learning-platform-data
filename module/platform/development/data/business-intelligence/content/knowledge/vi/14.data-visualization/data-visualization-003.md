# Thể hiện cơ cấu, đóng góp và biến động bằng biểu đồ phù hợp

## 1. Một bộ số liệu có thể cần ba biểu đồ khác nhau

Trong hệ thống Business Intelligence (BI), việc chọn biểu đồ không bắt đầu từ câu hỏi “nên dùng biểu đồ nào cho đẹp?” mà bắt đầu từ **quyết định cần hỗ trợ**. Cùng dữ liệu doanh thu theo kênh có thể trả lời ba câu hỏi khác nhau:

- **Cơ cấu:** Kênh WEB, STORE và PARTNER chiếm bao nhiêu phần trăm doanh thu ở một thời điểm?
- **Đóng góp:** Kênh nào tạo ra hoặc kéo giảm **mức thay đổi doanh thu toàn hệ thống** giữa hai kỳ?
- **Biến động:** Doanh thu từng kênh tăng hay giảm theo thời gian, nhanh hay chậm, có khác xu hướng chung không?

Nếu người dùng hỏi “kênh nào đang chiếm tỷ trọng lớn?”, biểu đồ cột thanh ngang có tỷ trọng hoặc biểu đồ cột chồng 100% là lựa chọn hợp lý. Nếu hỏi “từ 1.200 lên 1.380 triệu VND nhờ đâu?”, biểu đồ **waterfall** hoặc biểu đồ thanh hai phía theo **chênh lệch tuyệt đối** phù hợp hơn. Nếu hỏi “xu hướng doanh thu sáu tháng ra sao?”, biểu đồ **đường** thể hiện trục thời gian thường rõ nhất.

Bài học thuộc chương **Trực quan hóa** của module **BUSINESS_INTELLIGENCE**. Nội dung kết nối định nghĩa chỉ số, mô hình dữ liệu, kiểm tra số liệu và cách trình bày báo cáo trong Excel, Power BI, Tableau hoặc Looker. Mục tiêu không phải ghi nhớ tên biểu đồ, mà là **chọn hình thức thể hiện đúng với bản chất dữ liệu, giữ phép so sánh công bằng và giúp người đọc hành động dựa trên kết quả đáng tin**.

Sau bài học, người học có thể:

1. Phân biệt cơ cấu (*composition*), đóng góp (*contribution*) và biến động (*change/trend*) trước khi thiết kế trực quan.
2. Chọn biểu đồ thanh, cột chồng, 100% stacked, waterfall, đường, slope/dumbbell hoặc small multiples theo câu hỏi và số nhóm.
3. Tính đúng tỷ trọng, chênh lệch tuyệt đối, tăng trưởng tương đối, điểm phần trăm và đóng góp vào tăng trưởng tổng.
4. Tránh biểu đồ làm sai ý nghĩa dữ liệu: mẫu số không đồng nhất, nhóm quá nhiều, trục gây hiểu nhầm, ngày nguồn thiếu hoặc cộng trùng.
5. Triển khai bảng dữ liệu và kiểm thử để Excel, Power BI, Tableau, Looker đưa ra cùng phép tính.
6. Viết tiêu đề nhận định và chú giải đủ ngữ cảnh, liên kết biểu đồ với quyết định kinh doanh cụ thể.

## 2. Trước khi vẽ: xác định câu hỏi, đơn vị, grain và mẫu số

Biểu đồ chỉ đáng tin khi biết **mỗi điểm dữ liệu có nghĩa gì**. Một bảng báo cáo cần nêu tối thiểu:

| Yếu tố | Cần xác nhận | Rủi ro khi thiếu |
| --- | --- | --- |
| **Chỉ số** | Doanh thu gộp hay thuần? Chưa VAT hay gồm VAT? Số đơn hay số dòng bán? | Tổng số sai vì định nghĩa khác nhau |
| **Grain (mức chi tiết)** | Một dòng là đơn, dòng hàng, cửa hàng–tháng hay sản phẩm–ngày? | Join làm nhân tiền, đếm một đơn nhiều lần |
| **Chiều phân tích** | Kênh, vùng, nhóm hàng, tháng có các nhóm loại trừ nhau không? | Tỷ trọng các nhóm vượt 100% vì giao nhau |
| **Mốc thời gian** | Kỳ liền trước, cùng kỳ năm trước, tháng đã chốt hay MTD? | So kỳ chưa đầy đủ với kỳ hoàn chỉnh |
| **Đơn vị** | VND, triệu VND, đơn, khách, %, điểm phần trăm? | Hiểu nhầm chênh lệch 5% với 5 điểm phần trăm |
| **Mẫu số** | Tỷ trọng chia cho tổng nhóm nào, của thời điểm nào, có chịu bộ lọc không? | Các phần trăm trên biểu đồ không thể so sánh |
| **Tính đầy đủ** | Dữ liệu đã đối soát đến đâu, có nhóm/ngày chưa nạp không? | Biểu đồ coi dữ liệu thiếu thành doanh thu 0 |
| **Mục đích** | So quy mô, cơ cấu, tốc độ thay đổi hay nguồn đóng góp? | Chọn biểu đồ đúng kỹ thuật nhưng sai câu hỏi |

**Ví dụ về grain:** một đơn có ba dòng hàng. Khi trực quan **doanh thu theo nhóm sản phẩm**, có thể tổng tiền của mỗi dòng sau khi đã phân bổ giảm trừ đúng cách. Nhưng nếu trực quan **số đơn toàn hệ thống**, phải đếm `DISTINCT order_id`, không cộng số đơn duy nhất trong từng nhóm hàng nếu cùng một đơn thuộc nhiều nhóm.

**Điểm cần nhớ:** Chỉ dùng biểu đồ 100% stacked hoặc pie/donut để biểu diễn **các phần tạo thành một tổng có mẫu số rõ và không chồng lấn theo quy tắc**. Khách hàng xuất hiện ở hai chiến dịch không tự nhiên được chia thành hai nhóm khách độc lập; nếu không xử lý quan hệ nhiều–nhiều, tỷ trọng sẽ bị sai.

### 2.1. Bộ năm câu hỏi trước khi chọn biểu đồ

1. Người ra quyết định muốn biết **ai lớn nhất**, **cái gì làm tổng thay đổi**, hay **hướng thay đổi qua thời gian**?
2. Cần so **giá trị tuyệt đối** hay **tỷ trọng/tỷ lệ**? Nếu chỉ xem tỷ lệ, có nguy cơ che quy mô thực không?
3. Có bao nhiêu nhóm và bao nhiêu mốc thời gian? Biểu đồ 3 kênh × 2 tháng khác 30 kênh × 36 tháng.
4. Có số âm, số 0, dữ liệu thiếu hoặc nhóm “Khác” đáng kể không?
5. Người xem có cần đọc **số chính xác**, so thứ hạng, tìm điểm bất thường hay chỉ nắm kết luận?

Đặt câu hỏi trước giúp tránh chọn biểu đồ tròn cho chuỗi thời gian hoặc biểu đồ đường cho danh sách hạng mục không có thứ tự thời gian.

## 3. Bản đồ chọn biểu đồ theo mục đích

| Câu hỏi | Biểu đồ thường phù hợp | Khi nên dùng | Lưu ý quan trọng |
| --- | --- | --- | --- |
| **Cơ cấu tại một kỳ** | Thanh ngang xếp hạng; cột/thanh chồng; donut trong trường hợp đơn giản | Vài nhóm loại trừ nhau, tổng xác định rõ | Thanh giúp so chính xác hơn các góc của donut; donut không hợp với số âm |
| **Cơ cấu qua vài kỳ** | Cột chồng **100%** | So **tỷ trọng** của các nhóm qua tháng/quý | Tổng của từng kỳ đều thành 100%, không thể hiện quy mô doanh thu tăng/giảm |
| **Quy mô và cơ cấu** | Cột chồng **giá trị tuyệt đối** | Cần thấy đồng thời tổng và thành phần | Thành phần không cùng điểm gốc khó so chính xác; cân nhắc small multiples |
| **Xếp hạng đóng góp kỳ hiện tại** | Thanh ngang sắp giảm dần theo giá trị | So nhóm đóng góp bao nhiêu VND hoặc đơn | Không gán nhãn “đóng góp tăng trưởng” khi dữ liệu chỉ là doanh thu kỳ hiện tại |
| **Phần tạo nên chênh lệch giữa hai kỳ** | **Waterfall/bridge** | Có mức đầu, các phần cộng/trừ và mức cuối | Các phần phải cộng đại số về đúng chênh lệch tổng |
| **So thay đổi theo từng nhóm** | Thanh hai phía (*diverging bar*) theo delta; dumbbell/slope | Có mức tăng và giảm hoặc hai thời điểm | Dùng mốc 0 rõ; giữ đơn vị tuyệt đối hoặc % nhất quán |
| **Xu hướng nhiều kỳ** | Đường (line) | Thời gian có thứ tự, đủ nhiều điểm liên tục | Đừng nối qua kỳ chưa có dữ liệu như thể đã quan sát |
| **Nhiều nhóm, nhiều kỳ** | Small multiples, heatmap hoặc bộ lọc chọn nhóm | Quá nhiều đường trên một biểu đồ | Thống nhất thang đo nếu muốn so quy mô giữa các ô |
| **Tương quan giữa hai số đo** | Scatter | Xem quan hệ giữa hai đại lượng | Tương quan không đồng nghĩa quan hệ nhân quả |

**Không có một biểu đồ “tốt nhất” trong mọi ngữ cảnh.** Khi cần so giá trị chính xác của 12 nhóm, thanh ngang có sắp xếp thường dễ đọc hơn pie. Khi cần thấy tỷ trọng thay đổi của ba nhóm trong bốn quý, 100% stacked hữu ích; nhưng nếu mục tiêu chính là **doanh thu tăng bao nhiêu VND**, hãy đi kèm biểu đồ tổng hoặc chuyển sang cột chồng tuyệt đối.

### 3.1. Sơ đồ chọn nhanh

```mermaid
flowchart TD
    A["Người dùng cần quyết định gì?"] --> B{"Câu hỏi chính"}
    B -->|Cơ cấu| C{"So một kỳ hay nhiều kỳ?"}
    C -->|Một kỳ| D["Thanh xếp hạng; donut khi rất ít nhóm"]
    C -->|Nhiều kỳ| E["100% stacked nếu so tỷ trọng; stacked giá trị nếu so quy mô"]
    B -->|Đóng góp vào thay đổi| F{"Cần nối mức đầu đến mức cuối?"}
    F -->|Có| G["Waterfall: mức đầu + delta theo nhóm = mức cuối"]
    F -->|Không| H["Thanh diverging: các delta có mốc 0"]
    B -->|Biến động| I{"Bao nhiêu mốc thời gian?"}
    I -->|Hai| J["Grouped bar / slope / dumbbell"]
    I -->|Nhiều| K["Line; small multiples nếu nhiều nhóm"]
    D --> L["Kiểm tra grain, mẫu số, độ mới và quyền"]
    E --> L
    G --> L
    H --> L
    J --> L
    K --> L
    L --> M["Gắn nhãn, đo độ đọc được và đối soát"]
```

## 4. Ví dụ xuyên suốt: doanh thu theo ba kênh

**Tình huống hoàn toàn giả định để học tập:** một chuỗi bán lẻ theo dõi **doanh thu thuần** của đơn hoàn tất, **chưa VAT**, đã trừ giảm trừ/hoàn hợp lệ, theo **kênh bán gốc của đơn**. Kỳ 10/2026 và 11/2026 đã chốt đầy đủ, cùng phạm vi cửa hàng và định nghĩa KPI, không có giao dịch trùng. Đơn vị **triệu VND**. Mỗi đơn thuộc đúng một trong ba kênh `WEB`, `STORE`, `PARTNER` trong ví dụ này.

| Kênh | Tháng 10/2026 | Tháng 11/2026 | Chênh lệch (triệu VND) | MoM |
| --- | ---: | ---: | ---: | ---: |
| WEB | 400 | 360 | **−40** | **−10%** |
| STORE | 600 | 750 | **+150** | **+25%** |
| PARTNER | 200 | 270 | **+70** | **+35%** |
| **Tổng** | **1.200** | **1.380** | **+180** | **+15%** |

Kiểm tra số học:

- Tổng tháng 10: `400 + 600 + 200 = 1.200 triệu VND`.
- Tổng tháng 11: `360 + 750 + 270 = 1.380 triệu VND`.
- Biến động: `1.380 − 1.200 = +180 triệu VND`; tăng trưởng tổng `180/1.200 = +15%`.
- Đóng góp tuyệt đối: `−40 + 150 + 70 = +180 triệu VND`, khớp chênh lệch tổng.

**Nhận định được dữ liệu hỗ trợ:** Tổng doanh thu tháng 11 tăng **180 triệu VND (+15%)**; STORE tăng mạnh nhất về giá trị tuyệt đối (**+150 triệu**), PARTNER tăng **+70 triệu**, còn WEB giảm **40 triệu**. Người quản lý nên xem cả tăng trưởng toàn hệ thống và rủi ro giảm ở WEB, thay vì kết luận mọi kênh đều cải thiện.

## 5. Thể hiện **cơ cấu**: ai đang chiếm bao nhiêu trong tổng?

Tỷ trọng kênh tại một kỳ là:

```text
Tỷ trọng kênh tại kỳ t = Doanh thu kênh tại kỳ t / Tổng doanh thu các kênh tại kỳ t
```

Với dữ liệu ví dụ:

| Kênh | Tỷ trọng tháng 10 | Tỷ trọng tháng 11 | Chênh lệch tỷ trọng |
| --- | ---: | ---: | ---: |
| WEB | `400/1.200 = 33,33%` | `360/1.380 ≈ 26,09%` | **−7,25 điểm phần trăm** |
| STORE | `600/1.200 = 50,00%` | `750/1.380 ≈ 54,35%` | **+4,35 điểm phần trăm** |
| PARTNER | `200/1.200 = 16,67%` | `270/1.380 ≈ 19,57%` | **+2,90 điểm phần trăm** |
| **Tổng** | **100%** | **100%** | **0 điểm phần trăm** (trước/làm tròn hợp lý) |

Do làm tròn hai chữ số, tổng các tỷ trọng hiển thị có thể khác 100% ở vài phần trăm nhỏ; tổng số **chưa làm tròn** phải bằng 100%. Không điều chỉnh tùy tiện một nhóm để số làm tròn khớp nếu không có quy ước trình bày rõ.

**Vì sao dùng điểm phần trăm (đpt)?** WEB giảm tỷ trọng từ 33,33% xuống 26,09%, tức giảm khoảng **7,25 đpt**. Đây không phải tăng trưởng doanh thu WEB `−7,25%`: doanh thu WEB thực tế giảm **10%**. Một tỷ lệ mô tả **cơ cấu**; tỷ lệ kia mô tả **biến động doanh thu**.

### 5.1. Chọn thanh ngang, donut hay 100% stacked

**Một kỳ, ít nhóm:** thanh ngang xếp hạng theo doanh thu có nhãn `750 / 360 / 270 triệu VND` thường giúp so tốt hơn các lát cắt. Nếu mục tiêu chính là biểu diễn “các phần của một tổng” và chỉ có 3–4 nhóm rõ ràng, **donut** có thể chấp nhận; nhưng khó so các nhóm có tỷ trọng gần nhau và không dùng cho giá trị âm hoặc nhóm chồng lấn.

**Hai kỳ hoặc nhiều kỳ cần so tỷ trọng:** **100% stacked bar/column** là lựa chọn phù hợp. Mỗi cột tháng cao 100%; dùng một màu cố định cho mỗi kênh ở mọi kỳ. Người đọc thấy WEB thu hẹp từ 33,33% xuống 26,09%, STORE mở rộng từ 50% lên 54,35%.

**Khi cũng cần thấy quy mô:** 100% stacked **che mất** việc tổng doanh thu tăng từ 1.200 lên 1.380 triệu VND, vì hai cột luôn cao bằng nhau. Hãy thêm nhãn **Tổng 1.200 / 1.380**, một thẻ KPI tổng hoặc dùng biểu đồ chồng giá trị tuyệt đối. Không nên để người đọc suy rằng “doanh thu tổng không đổi” chỉ vì hai cột đều cao 100%.

### 5.2. Cơ cấu đổi không đồng nghĩa các thành phần đổi cùng chiều

WEB có tỷ trọng giảm **7,25 đpt** đồng thời doanh thu **giảm 40 triệu**, nên hai tín hiệu cùng hướng. Nhưng một nhóm có thể **tăng doanh thu tuyệt đối mà vẫn giảm tỷ trọng** nếu tổng thị trường tăng nhanh hơn. Do đó, khi trình bày nhận định “thị phần kênh giảm”, cần có cả **tỷ trọng và giá trị tuyệt đối**, hoặc một lời chú thích phân biệt chúng.

Với nhóm lớn (ví dụ 30 SKU), pie/donut khó đọc và bảng màu không đủ phân biệt. Nên dùng **thanh ngang xếp hạng**, top N + “Khác” có định nghĩa hoặc small multiples; nếu gom “Khác”, phải cho phép drill để người dùng biết nhóm nào bị gom và đối soát được tổng.

## 6. Thể hiện **đóng góp**: điều gì làm doanh thu tổng tăng 180 triệu?

Đây là câu hỏi khác với “kênh nào chiếm nhiều nhất tháng 11?”. Ta cần so từng kênh với **chính nó ở kỳ trước** và tính **chênh lệch có dấu**:

```text
Delta kênh = Doanh thu kỳ hiện tại − Doanh thu kỳ trước
Delta tổng = Tổng các delta kênh (nếu các nhóm đầy đủ, không trùng)
```

### 6.1. Waterfall: đi từ tổng cũ đến tổng mới

Một biểu đồ waterfall cho ví dụ phải thể hiện:

```text
Tổng tháng 10             1.200 triệu VND  [cột tổng đầu]
  WEB thay đổi               −40 triệu VND  [cột giảm]
  STORE thay đổi            +150 triệu VND  [cột tăng]
  PARTNER thay đổi           +70 triệu VND  [cột tăng]
Tổng tháng 11             1.380 triệu VND  [cột tổng cuối]

Kiểm tra: 1.200 − 40 + 150 + 70 = 1.380
```

Waterfall có tác dụng khi cần làm rõ **các thành phần cộng/trừ tạo thành chênh lệch ròng**. Nên dùng màu khác cho phần tăng và phần giảm, nhưng không chỉ dựa vào màu: ghi **dấu +/−** và số trực tiếp. Cột đầu/cuối phải được đánh dấu là **tổng**, không vô tình để công cụ coi chúng là một delta.

Nếu người xem chỉ muốn biết kênh nào giảm nhiều nhất, một **thanh ngang hai phía với trục gốc 0** có thể đọc nhanh hơn waterfall:

| Kênh | Chênh lệch (triệu VND) | Vai trò |
| --- | ---: | --- |
| STORE | +150 | Nguồn tăng lớn nhất |
| PARTNER | +70 | Nguồn tăng tiếp theo |
| WEB | −40 | Phần kéo giảm |

Kênh âm nằm bên trái mốc 0 và kênh dương bên phải. Không dùng một biểu đồ tròn cho các delta có cả giá trị dương và âm vì không thể tạo tỷ trọng bộ phận–tổng thông thường từ giá trị âm.

### 6.2. Hai nghĩa của “đóng góp %” thường bị nhầm

**Cách A – đóng góp vào tăng trưởng tổng tính theo nền kỳ trước:** lấy delta từng kênh chia **tổng doanh thu tháng 10** (`1.200`):

| Kênh | Công thức | Đóng góp vào tăng trưởng tổng |
| --- | --- | ---: |
| WEB | `−40/1.200` | **−3,33 điểm phần trăm** |
| STORE | `150/1.200` | **+12,50 điểm phần trăm** |
| PARTNER | `70/1.200` | **+5,83 điểm phần trăm** |
| **Tổng** | `180/1.200` | **+15,00 điểm phần trăm** |

Các điểm đóng góp cộng được thành mức tăng trưởng **15% của toàn hệ thống**, vì chúng dùng cùng mẫu số là tổng kỳ gốc. Ở bảng trên, “+12,50 đpt” là **đóng góp của STORE vào tăng trưởng tổng**, không phải tốc độ tăng trưởng riêng của STORE (`150/600 = +25%`).

**Cách B – tỷ trọng trong chênh lệch ròng:** lấy delta kênh chia **mức tăng tổng 180 triệu**:

- WEB: `−40/180 ≈ −22,22%`.
- STORE: `150/180 ≈ 83,33%`.
- PARTNER: `70/180 ≈ 38,89%`.
- Cộng đại số các giá trị chưa làm tròn: **100%**.

Cách B có **tỷ lệ âm** và các tỷ lệ dương có thể cộng vượt 100% vì có phần bù trừ. Nó phù hợp để diễn giải **chênh lệch ròng đã hình thành**, nhưng dễ gây hiểu nhầm trên biểu đồ tròn. Nếu delta tổng gần bằng 0, tỷ lệ `delta_kênh/delta_tổng` còn có thể cực lớn hoặc không xác định. Khi đó **ưu tiên hiển thị delta tuyệt đối** và cách A với mẫu số nền được xác định rõ.

### 6.3. Không gán “đóng góp” với “nguyên nhân”

Việc STORE tăng 150 triệu là **phần số học** tạo ra tổng tăng, chưa chứng minh thay đổi giá bán hay hoạt động marketing là nguyên nhân. Muốn giải thích *vì sao STORE tăng*, cần phân rã theo số đơn, AOV, cửa hàng mới/cũ, lượng khách, khuyến mại và kiểm tra giả thuyết. Waterfall là công cụ **mô tả**, không phải mô hình nhân quả.

Nếu sản phẩm thay đổi nhóm hoặc cửa hàng đổi vùng giữa hai kỳ, phải xác định **phân nhóm theo thời điểm giao dịch** hay **theo phân loại hiện tại**. Đóng góp theo một định nghĩa nhóm không thể so trực tiếp với tổng theo định nghĩa nhóm khác.

## 7. Thể hiện **biến động**: so hai kỳ hoặc theo dõi xu hướng nhiều kỳ

| Nhu cầu | Biểu đồ gợi ý | Cách đọc/thiết kế |
| --- | --- | --- |
| So 2 tháng ở 3 kênh | **Grouped bar/column** | Hai cột ở mỗi kênh, cùng thang đo và điểm gốc |
| Nhấn mạnh 2 mốc trước–sau | **Slope** hoặc **dumbbell** | Mỗi kênh có hai điểm nối; thể hiện hướng tăng/giảm |
| So phần tăng/giảm ròng | **Diverging bar** theo `A−P` hoặc MoM | Có trục 0 ở giữa, ghi rõ VND hay % |
| Theo dõi 12 tháng | **Line chart** | Trục X theo thời gian liên tục; cùng định nghĩa và độ mới |
| Theo dõi 30 cửa hàng × 12 tháng | **Small multiples** hoặc heatmap | Giảm rối, sắp xếp theo mục tiêu và có bộ lọc |
| So mức thực tế với kế hoạch qua tháng | Hai đường hoặc cột thực tế + đường mục tiêu | Cùng đơn vị, cùng kỳ; không đánh đồng mục tiêu và kết quả |

### 7.1. Slope/dumbbell so hai mốc, không giả làm “xu hướng”

Khi chỉ có **tháng 10 và tháng 11**, không có đủ thông tin để kết luận một **xu thế tăng liên tục nhiều tháng**. Slope chart cho thấy hướng thay đổi giữa hai điểm, nhưng đoạn nối chỉ là **kết nối để so sánh**, không phải dữ liệu diễn biến bên trong tháng.

Nếu dùng **dumbbell**, mỗi nhóm có hai điểm trên **cùng thang đo VND** và một đoạn nối. WEB có đoạn nối đi từ 400 tới 360, STORE từ 600 tới 750, PARTNER từ 200 tới 270. Thang đo không đổi giữa các nhóm để so quy mô thật, và ghi nhãn giá trị khi người dùng cần số chính xác.

### 7.2. Line chart cho chuỗi thời gian, không nối qua dữ liệu thiếu

Với chuỗi 12 tháng, biểu đồ đường giúp thấy **mùa vụ, điểm tăng/giảm và sự biến động**. Khi một tháng chưa chốt hoặc nguồn chưa đầy đủ:

- Giữ `NULL` hoặc biểu diễn dấu hiệu **chưa hoàn tất**, không tự gán 0.
- Nếu công cụ nối đường qua `NULL`, cần kiểm tra tùy chọn hiển thị vì một đoạn thẳng có thể khiến người xem tưởng có số liệu liên tục.
- Nếu dùng nét đứt cho dự báo hay số tạm tính, **chú thích rõ** trạng thái; đừng dùng cùng nét liền của dữ liệu đã chốt.
- Khi xem MoM/YoY, phải bảo đảm các kỳ có phạm vi ngày và định nghĩa KPI tương thích.

Đường nhiều kênh quá nhiều màu sẽ thành “mì spaghetti”. Khi có hơn vài nhóm, nên dùng small multiples, bộ lọc chọn nhóm, hoặc làm nổi **một nhóm cần quyết định** rồi để các nhóm khác mờ với chú giải rõ.

### 7.3. Chọn giá trị tuyệt đối hay tăng trưởng %

WEB giảm `40/400 = 10%`, STORE tăng `150/600 = 25%`, PARTNER tăng `70/200 = 35%`. **PARTNER tăng nhanh nhất theo %**, nhưng **STORE đóng góp nhiều nhất theo VND**. Nếu đặt chỉ ba tỷ lệ MoM trên cùng biểu đồ mà không ghi nền kỳ trước, có thể dẫn đến ưu tiên sai.

Một bảng nhỏ hoặc tooltip nên thể hiện song song:

- **Giá trị kỳ trước / kỳ hiện tại** (triệu VND).
- **Delta tuyệt đối** (triệu VND).
- **MoM** (`(A−P)/P`, nếu `P > 0`).

Nếu kỳ trước bằng 0 hoặc không tồn tại, tỷ lệ tăng trưởng không xác định; hiển thị “không có nền so sánh”, **không tự gán 100%**. Chênh lệch tuyệt đối vẫn có thể có ý nghĩa nếu kỳ hiện tại và kỳ trước đều đủ dữ liệu.

## 8. Nguyên tắc thiết kế để không bóp méo nhận định

Một biểu đồ đúng công thức vẫn có thể tạo ấn tượng sai nếu trục, màu, nhãn hoặc thứ tự không thích hợp.

### 8.1. Trục, thang đo và điểm gốc

- **Biểu đồ cột/thanh dùng độ dài:** thông thường phải bắt đầu từ **0**. Cột bắt đầu ở 350 thay vì 0 có thể phóng đại chênh lệch 360 và 400 thành vài lần kích thước thật.
- **Biểu đồ đường:** không phải lúc nào cũng cần bắt đầu từ 0, vì mục tiêu có thể là xem biến động nhỏ theo thời gian; nhưng phải ghi trục rõ và tránh cắt trục gây diễn giải quá mức.
- **Small multiples:** dùng chung trục Y nếu cần so **quy mô** các nhóm; dùng thang riêng có nhãn chỉ khi mục đích là so **hình dạng biến động**, và nói rõ không thể so chiều cao tuyệt đối giữa các ô.
- **Hai trục Y:** dễ tạo tương quan thị giác giả khi thay đổi thang. Nếu không thật sự cần, hãy tách doanh thu và tỷ suất thành hai biểu đồ có cùng trục thời gian.
- **Trục phần trăm:** với 100% stacked, chiều cao mỗi cột từ 0% đến 100%; với biểu đồ delta %, cần mốc 0 và giá trị âm được thể hiện đúng.

### 8.2. Màu sắc và tính nhất quán

Màu theo **kênh** nên giữ ổn định giữa cơ cấu, đóng góp và xu hướng. Khi biểu diễn **delta có dấu**, có thể dành màu tăng và màu giảm, nhưng nhãn cần có dấu `+`/`−` vì người xem có thể không phân biệt tốt hai màu. Tránh dùng đỏ–xanh làm tín hiệu duy nhất; ưu tiên độ tương phản, đường viền, nhãn hoặc ký hiệu.

Không lạm dụng biểu đồ **3D, gradient mạnh, hiệu ứng đổ bóng**, vì chúng làm việc so độ dài/góc khó chính xác. Trong báo cáo kinh doanh, độ rõ và khả năng kiểm chứng quan trọng hơn trang trí.

### 8.3. Nhãn, đơn vị và thứ tự

Một biểu đồ nên có tiêu đề trả lời câu hỏi, ví dụ **“STORE đóng góp +150 triệu vào mức tăng 180 triệu”**, không chỉ ghi “Doanh thu theo kênh”. Phải ghi rõ:

1. Kỳ hiện tại và mốc tham chiếu.
2. Tên KPI và phạm vi (doanh thu thuần chưa VAT, đơn hoàn tất, các kênh đã chốt).
3. Đơn vị (**triệu VND**, %, **điểm phần trăm**) ngay trên trục/nhãn.
4. Dấu âm/dương, giá trị tổng và trạng thái tạm tính khi có.
5. Nguồn số liệu, thời điểm cập nhật cuối và link tới định nghĩa KPI trong phần chú thích hoặc tooltip.

Với biểu đồ xếp hạng, nên sắp theo **giá trị** nếu mục tiêu là so lớn/nhỏ. Với trục thời gian, luôn giữ **thứ tự thời gian** dù tháng có giá trị nhỏ hơn. Với stacked, giữ **thứ tự các nhóm ổn định** ở mọi cột để người xem theo dõi cơ cấu.

### 8.4. Khả năng truy cập, màn hình và quyền dữ liệu

Biểu đồ cần đọc được trên màn hình nhỏ: giảm số series, chia thành các ô, giới hạn nhãn chồng lên nhau và dùng tooltip bổ sung chứ không giấu toàn bộ thông tin quan trọng sau thao tác hover. Với đối tượng dùng trình đọc màn hình, cần tiêu đề mô tả, văn bản tóm tắt và **bảng dữ liệu thay thế** khi công cụ cho phép.

Khi người dùng lọc một vùng hoặc một nhóm cửa hàng, mẫu số của tỷ trọng có thể thay đổi. Ghi rõ **“% trên tổng đang được chọn”** hay **“% trên tổng toàn công ty”**; một biểu đồ đổi mẫu số theo filter nhưng tiêu đề giữ nguyên dễ gây nhầm. Quyền xem dữ liệu theo vùng phải được thực thi ở mô hình/nguồn, không chỉ bằng cách ẩn bộ lọc trên dashboard.

## 9. Xây bảng dữ liệu phục vụ biểu đồ từ nguồn đã chuẩn hóa

Để ba loại biểu đồ khớp số, nên dùng **một lớp số liệu được quản trị** thay vì viết ba công thức khác nhau trong ba công cụ BI. Mô hình tối thiểu có:

- `fact_sales_line`: một dòng bán, khóa dòng duy nhất, `transaction_date` kiểu DATE theo múi giờ nghiệp vụ, `channel`, `net_revenue_vnd`, `order_status`.
- `dim_date`: lịch đầy đủ theo ngày/tháng/quý, mốc kỳ và ngày làm việc nếu cần.
- `dim_channel`: kênh và thứ tự hiển thị có kiểm soát.
- `source_period_control`: dấu hiệu kỳ đã nạp/đối soát đủ; không suy ra hoàn tất chỉ từ `MAX(transaction_date)`.

### 9.1. SQL chuẩn bị tháng, tỷ trọng và delta

Ví dụ dùng **GoogleSQL (BigQuery)**. Giả sử **cả tháng 10 và 11/2026 đã được xác nhận đầy đủ** cho ba kênh, trạng thái đơn và số tiền đã chuẩn hóa; bảng không trùng dòng bán và kênh trong phạm vi là các nhóm không giao nhau.

```sql
WITH monthly_sales AS (
  SELECT
    DATE_TRUNC(transaction_date, MONTH) AS month_start,
    channel,
    SUM(net_revenue_vnd) AS revenue_vnd
  FROM fact_sales_line
  WHERE transaction_date >= DATE '2026-10-01'
    AND transaction_date <  DATE '2026-12-01'
    AND order_status = 'COMPLETED'
  GROUP BY month_start, channel
),
by_channel AS (
  SELECT
    channel,
    SUM(IF(month_start = DATE '2026-10-01',
           revenue_vnd, 0)) AS revenue_oct_vnd,
    SUM(IF(month_start = DATE '2026-11-01',
           revenue_vnd, 0)) AS revenue_nov_vnd
  FROM monthly_sales
  GROUP BY channel
)
SELECT
  channel,
  revenue_oct_vnd,
  revenue_nov_vnd,
  revenue_nov_vnd - revenue_oct_vnd AS delta_vnd,
  SAFE_DIVIDE(revenue_oct_vnd,
              SUM(revenue_oct_vnd) OVER ()) AS share_oct,
  SAFE_DIVIDE(revenue_nov_vnd,
              SUM(revenue_nov_vnd) OVER ()) AS share_nov,
  SAFE_DIVIDE(revenue_nov_vnd - revenue_oct_vnd,
              revenue_oct_vnd) AS mom_rate,
  SAFE_DIVIDE(revenue_nov_vnd - revenue_oct_vnd,
              SUM(revenue_oct_vnd) OVER ()) AS
              contribution_to_total_growth_rate
FROM by_channel
ORDER BY delta_vnd DESC;
```

Các trường tỷ lệ trả về dạng **số thập phân**: `0.15` được hiển thị là **15%**, còn `-0.0333` tương ứng **−3,33 điểm phần trăm đóng góp vào tăng trưởng tổng** khi hiển thị theo đơn vị điểm phần trăm. Kết quả `delta_vnd` dùng cho waterfall/thanh diverging; `share_oct`, `share_nov` dùng cho 100% stacked; `revenue_oct_vnd`, `revenue_nov_vnd` dùng cho grouped bar hoặc slope.

**Lưu ý về dữ liệu thiếu:** phép `SUM(IF(..., revenue_vnd, 0))` ở đây chỉ xem một kênh không có giao dịch trong tháng là **0** vì giả định hai kỳ đều đã đối soát đầy đủ. Nếu thiếu nguồn ngày/tháng, không được dùng truy vấn này để biến thiếu thành 0; cần nối bảng kiểm soát kỳ và giữ `NULL/INCOMPLETE` đến khi xác nhận.

**Lưu ý về tổng toàn doanh nghiệp:** bảng ở trên lấy mẫu số theo **các kênh hiện diện trong phạm vi truy vấn**. Nếu báo cáo có bộ lọc chỉ chọn WEB và STORE, tỷ trọng có thể là `% trên WEB + STORE`, không còn là `% toàn ba kênh`. Phải quyết định trước liệu filter có làm thay đổi mẫu số và ghi nhãn phù hợp. Nếu có kênh hợp lệ nhưng không có dòng trong cả hai kỳ, cần bảng danh mục kênh làm **trục kỳ vọng** để thể hiện 0 hoặc trạng thái chưa đủ theo chính sách.

### 9.2. Vận hành trong Excel

Với bảng doanh thu theo kênh, sắp cột `B = Tháng 10`, `C = Tháng 11`, `D = Delta`, `E = Tỷ trọng tháng 11`, `F = MoM`. Giả sử các kênh ở dòng 2–4, dòng 5 là tổng:

| Ô | Công thức Excel có thể nhập trực tiếp | Ý nghĩa |
| --- | --- | --- |
| `B5` | `=SUM(B2:B4)` | Tổng kỳ trước |
| `C5` | `=SUM(C2:C4)` | Tổng kỳ hiện tại |
| `D2` | `=C2-B2` | Delta của một kênh |
| `E2` | `=IF($C$5=0,"",C2/$C$5)` | Tỷ trọng trong tổng kỳ hiện tại |
| `F2` | `=IF(OR(B2="",B2=0),"",(C2-B2)/B2)` | Tăng trưởng kênh khi có nền khác 0 |
| `D5` | `=C5-B5` | Delta tổng, đối chiếu với `SUM(D2:D4)` |

Tùy ngôn ngữ Excel, dấu phân cách tham số có thể là `;` thay vì `,`. Định dạng E/F theo %, D theo triệu VND. Kiểm tra dữ liệu đã đủ trước khi áp công thức. Để làm **waterfall**, dùng cột tổng tháng trước, ba delta có dấu và cột tổng tháng sau; đánh dấu hai cột đầu/cuối là **Set as Total** nếu loại biểu đồ Excel hỗ trợ.

### 9.3. Trong Power BI, Tableau và Looker

**Power BI:** nên tạo measure doanh thu thuần có định nghĩa chung, bảng Date liên tục và quan hệ đúng; dùng measure `[Doanh thu]`, `[Doanh thu kỳ trước]`, `[Delta]`, `[MoM %]`, `[Tỷ trọng]` thay vì kéo cột số tiền ở nhiều bảng không cùng grain. Ví dụ DAX khi bảng fact chứa cả đơn hủy:

```dax
Doanh thu =
CALCULATE(
    SUM('fact_sales_line'[net_revenue_vnd]),
    'fact_sales_line'[order_status] = "COMPLETED"
)

Doanh thu kỳ trước =
CALCULATE(
    [Doanh thu],
    DATEADD('dim_date'[Date], -1, MONTH)
)

MoM % =
DIVIDE([Doanh thu] - [Doanh thu kỳ trước],
       [Doanh thu kỳ trước])
```

Các measure trên **giả định** quan hệ ngày đang hoạt động, bảng Date bao phủ kỳ cần dùng và ngữ cảnh lọc là **tháng**. Cần xử lý kiểm tra trạng thái kỳ đã chốt trong lớp số liệu hoặc measure riêng; `DIVIDE` trả BLANK khi mẫu số bằng 0 theo mặc định, nhưng không tự biết kỳ bị thiếu dữ liệu.

**Tableau:** tạo calculated field/LOD hoặc dữ liệu tháng đã chuẩn hóa để xác định đúng mẫu số. `Percent of Total` dạng table calculation phụ thuộc phạm vi phân vùng đang hiển thị; khi đổi filter hoặc drill-down, phải kiểm tra tổng tỷ trọng vẫn mang đúng ý nghĩa. Với waterfall, dùng các chênh lệch có dấu và giá trị lũy kế theo đúng thứ tự.

**Looker:** khai báo measure, time dimension, quan hệ và fanout theo semantic model. Định nghĩa doanh thu ở một nơi, kiểm soát filter ảnh hưởng mẫu số và không để join một–nhiều nhân giá trị. Một giao diện visualization có sẵn không thay thế kiểm thử tính đúng của measure.

Ở cả ba, quyền truy cập theo kênh/vùng và quy tắc công bố kỳ phải nhất quán với bảng số liệu nền. Nếu hai công cụ tạo số khác nhau, nên đối chiếu **measure, filter, grain, timezone, trạng thái dữ liệu, phiên bản** trước khi tranh luận về màu hoặc kiểu biểu đồ.

## 10. Đối soát biểu đồ trước khi đưa vào dashboard

Một biểu đồ tốt cần kiểm tra cả **tính đúng số liệu** lẫn **tính đúng ý nghĩa thị giác**.

| Kiểm thử | Tiêu chí nghiệm thu trong ví dụ |
| --- | --- |
| **Tổng theo kỳ** | Tháng 10 bằng **1.200**, tháng 11 bằng **1.380 triệu VND** |
| **Cơ cấu** | Tỷ trọng từng kỳ cộng thành 100% trước làm tròn; mẫu số đúng phạm vi |
| **Thay đổi** | Delta từng kênh là **−40, +150, +70**, cộng thành **+180 triệu** |
| **MoM** | WEB −10%, STORE +25%, PARTNER +35%, tổng +15% |
| **Đóng góp tăng trưởng** | `−3,33 + 12,50 + 5,83 ≈ +15` điểm phần trăm |
| **Waterfall** | Đầu **1.200** + delta **180** = cuối **1.380**, tổng được gắn đúng |
| **Kỳ và nguồn** | Hai tháng dùng cùng định nghĩa, đều COMPLETE; không thay missing bằng zero |
| **Grain và filter** | Một giao dịch tính đúng một lần; filter kênh thay mẫu số theo quy tắc |
| **Trục và màu** | Cột/thanh có mốc 0; màu/nhãn của từng kênh nhất quán |
| **Khả năng hiểu** | Tiêu đề có kết luận được hỗ trợ; nhãn ghi triệu VND, %, đpt và chú thích |
| **Thiết bị và quyền** | Đọc được trên màn hình mục tiêu; người dùng chỉ xem dữ liệu được phép |

### 10.1. Những lỗi có thể đảo ngược kết luận

**Lỗi 1 – Nhầm cơ cấu với tăng trưởng.** STORE tăng tỷ trọng **4,35 đpt**, nhưng doanh thu STORE tăng **25%**. Dùng `+4,35%` dưới nhãn “tăng trưởng STORE” là sai ý nghĩa.

**Lỗi 2 – Chỉ nhìn 100% stacked.** Tỷ trọng WEB giảm không có nghĩa tổng doanh thu giảm. Biểu đồ 100% có hai cột luôn cùng chiều cao dù tổng tăng 180 triệu.

**Lỗi 3 – Tính trung bình các tốc độ tăng trưởng.** `(−10% + 25% + 35%)/3 ≈ 16,67%` **không** phải tăng trưởng tổng (**15%**). Tỷ lệ tổng phải tính `(1.380−1.200)/1.200`, hoặc cộng các đóng góp trên cùng nền tháng 10.

**Lỗi 4 – Biểu đồ waterfall không khớp tổng.** Nếu một kênh xuất hiện ở hai nhóm hoặc doanh thu hoàn bị tính sai, tổng các delta không còn bằng chênh lệch tổng. Phải sửa bảng nền, không chỉnh thủ công chiều cao cột để “trông đúng”.

**Lỗi 5 – Tháng chưa chốt bị xem bằng 0.** Khi tháng 11 mới tải đến 20/11, cột tháng 11 thấp hơn có thể chỉ phản ánh dữ liệu chưa đủ. Gắn trạng thái tạm tính và so kỳ tương thích; không công bố tăng trưởng chính thức.

**Lỗi 6 – Dùng mẫu số đổi theo filter mà không báo.** Nếu người dùng bỏ PARTNER, tỷ trọng WEB/STORE sẽ cộng thành 100% trên hai kênh, không phải tỷ trọng của toàn doanh nghiệp. Tiêu đề và tooltip phải phản ánh phạm vi.

## 11. Kết hợp nhiều biểu đồ thành một câu chuyện phân tích

Một trang dashboard cho quản lý có thể tổ chức theo trình tự **tổng quan → cơ cấu → đóng góp → kiểm tra biến động**:

1. **Thẻ KPI:** Doanh thu thuần tháng 11 = **1.380 triệu VND**, tăng **180 triệu (+15%)** so với tháng 10; ghi rõ ngày dữ liệu đã chốt.
2. **Biểu đồ cơ cấu:** 100% stacked tháng 10/11 cho ba kênh, kèm nhãn tổng tiền. Người xem thấy tỷ trọng WEB giảm, STORE và PARTNER tăng.
3. **Biểu đồ đóng góp:** waterfall đi từ **1.200** đến **1.380**, thể hiện WEB **−40**, STORE **+150**, PARTNER **+70**.
4. **Biểu đồ biến động:** grouped bar hoặc diverging bar cho delta từng kênh; nếu có đủ lịch sử, thêm line theo tháng để biết biến động hiện tại có bất thường hay thuộc mùa vụ.
5. **Phần chú thích và hành động:** “STORE tăng lớn nhất về giá trị, WEB giảm 40 triệu cần kiểm tra sâu theo nguồn khách, tỷ suất đơn và AOV”; nhấn mạnh **đây là giả thuyết điều tra**, chưa kết luận nguyên nhân.

Không cần đưa tất cả loại biểu đồ lên một trang nếu chúng lặp cùng thông tin. Ưu tiên **hai hoặc ba góc nhìn bổ trợ** đủ để trả lời quyết định, cùng một định nghĩa KPI và bộ lọc. Nếu người dùng cần đi sâu, cung cấp drill-down và bảng chi tiết có thể xuất để đối soát.

## 12. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập:** một doanh nghiệp có ba kênh ONLINE, CỬA HÀNG và BÁN BUÔN. Doanh thu thuần chưa VAT của **quý I/2026** và **quý II/2026** đã được đối soát, dùng cùng danh mục kênh và một đơn vị **triệu VND**:

| Kênh | Quý I/2026 | Quý II/2026 |
| --- | ---: | ---: |
| ONLINE | 120 | 150 |
| CỬA HÀNG | 180 | 165 |
| BÁN BUÔN | 100 | 125 |

**Yêu cầu thực hành:**

1. Tính tổng doanh thu hai quý, delta tuyệt đối và mức tăng trưởng toàn doanh nghiệp.
2. Tính **tỷ trọng từng kênh** ở cả hai quý và chênh lệch tỷ trọng bằng **điểm phần trăm**.
3. Tính **delta của mỗi kênh** và phần đóng góp vào tăng trưởng tổng theo mẫu số **tổng quý I**.
4. Chọn một biểu đồ cho **cơ cấu**, một biểu đồ cho **đóng góp**, một biểu đồ cho **biến động**; giải thích ngắn vì sao các lựa chọn phù hợp.
5. Viết tiêu đề nhận định có số liệu hỗ trợ, chỉ ra **một câu kết luận chưa đủ căn cứ** và đề xuất kiểm tra cần thiết trước khi hành động.
6. Nêu bốn kiểm thử phải đạt để biểu đồ trên Excel/Power BI/Tableau/Looker không lệch nhau.

**Tự đối chiếu sau khi làm:**

- Quý I = `120 + 180 + 100 = 400 triệu VND`; quý II = `150 + 165 + 125 = 440 triệu`; tăng **40 triệu (+10%)**.
- Tỷ trọng quý I: ONLINE **30%**, CỬA HÀNG **45%**, BÁN BUÔN **25%**. Tỷ trọng quý II: ONLINE `150/440 ≈ 34,09%`, CỬA HÀNG `165/440 = 37,50%`, BÁN BUÔN `125/440 ≈ 28,41%`. Chênh lệch: ONLINE **+4,09 đpt**, CỬA HÀNG **−7,50 đpt**, BÁN BUÔN **+3,41 đpt**.
- Delta kênh: ONLINE **+30 triệu**, CỬA HÀNG **−15 triệu**, BÁN BUÔN **+25 triệu**; cộng `+30 − 15 + 25 = +40`. Đóng góp vào tăng trưởng tổng: `30/400 = +7,50 đpt`, `−15/400 = −3,75 đpt`, `25/400 = +6,25 đpt`; tổng **+10 đpt**, tương ứng tăng trưởng tổng 10%.
- Cơ cấu: **100% stacked** cho hai quý hoặc thanh tỷ trọng theo từng quý. Đóng góp: **waterfall 400 → +30 → −15 → +25 → 440**. Biến động: **grouped bar** giữa hai quý hoặc **diverging bar** theo delta.
- Nhận định phù hợp: “Doanh thu quý II tăng 40 triệu (+10%); ONLINE và BÁN BUÔN tạo phần tăng, trong khi CỬA HÀNG giảm 15 triệu và mất 7,5 đpt tỷ trọng.” Chưa đủ căn cứ để nói “CỬA HÀNG giảm do nhân viên làm việc kém”; cần kiểm tra lượt khách, số đơn, AOV, lịch hoạt động, tồn kho và chính sách ghi nhận.
- Bộ kiểm thử tối thiểu: **(i)** tổng mỗi quý khớp bảng gốc, **(ii)** tỷ trọng cộng 100% trên cùng mẫu số, **(iii)** delta cộng đúng 40 triệu, **(iv)** phân loại và kỳ dữ liệu thống nhất và hoàn tất. Kiểm tra thêm trục 0, nhãn đơn vị, quyền xem dữ liệu và filter làm đổi mẫu số.

**Ghi nhớ:** Cơ cấu trả lời **“mỗi phần chiếm bao nhiêu trong tổng”**, đóng góp trả lời **“phần nào làm tổng thay đổi bao nhiêu”**, còn biến động trả lời **“chỉ số thay đổi ra sao giữa các thời điểm”**. Chọn biểu đồ theo ba câu hỏi này, giữ mẫu số/grain/kỳ nhất quán và kiểm tra số học trước khi trình bày sẽ giúp bảng tính và dashboard BI truyền đạt nhận định chính xác, dễ kiểm chứng và hữu ích cho quyết định kinh doanh.
