# Phân biệt nhu cầu chiến lược, quản trị và vận hành

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, người làm báo cáo không chỉ hỏi “cần biểu đồ nào?” mà phải hiểu **ai sẽ ra quyết định, quyết định điều gì, khi nào và dựa trên bằng chứng nào**. Một chỉ số doanh thu có thể được dùng ở cấp chiến lược, quản trị hoặc vận hành, nhưng mục đích, mức tổng hợp, nhịp cập nhật và hành động đi kèm rất khác nhau.

Sau bài học, bạn có thể:

- Phân biệt **nhu cầu thông tin chiến lược**, **nhu cầu quản trị** và **nhu cầu vận hành** trong hệ thống báo cáo.
- Chuyển một phát biểu mơ hồ như “muốn theo dõi kinh doanh” thành các câu hỏi, chỉ số, chiều phân tích và tiêu chí chấp nhận có thể triển khai.
- Chọn phạm vi dữ liệu, cấp độ chi tiết, tần suất làm mới và sản phẩm BI phù hợp với từng nhóm người dùng.
- Thiết kế đường liên kết từ mục tiêu dài hạn đến chỉ tiêu quản lý và tác vụ hằng ngày, đồng thời tránh nhầm lẫn giữa các loại quyết định.

## 1. Vì sao phải phân loại nhu cầu trước khi xây dựng báo cáo?

Giả sử ban giám đốc, trưởng bộ phận kinh doanh và nhân viên xử lý đơn đều yêu cầu một “dashboard doanh thu”. Nếu chỉ đặt một biểu đồ doanh thu và vài bộ lọc lên màn hình, rất có thể cả ba nhóm đều không nhận được thông tin cần thiết:

- **Ban giám đốc** cần biết mô hình tăng trưởng có bền vững không, kênh nào đáng được đầu tư trong năm tới và những rủi ro chính.
- **Trưởng bộ phận** cần biết tháng này đang lệch kế hoạch ở đâu, vì sao và phải điều chỉnh mục tiêu, nguồn lực hoặc chương trình bán hàng thế nào.
- **Nhân viên vận hành** cần biết ngay đơn nào cần xử lý, hạn chót là gì và ai chịu trách nhiệm.

Cùng là kinh doanh và cùng liên quan đến doanh thu, nhưng đó là **ba quyết định khác nhau**. Nếu phân loại sai, báo cáo dễ gặp các vấn đề: quá tổng hợp để xử lý từng đơn; quá chi tiết để nhìn xu hướng dài hạn; cập nhật chậm so với thời điểm hành động; hoặc chỉ số không gắn với quyền quyết định của người xem.

Phân loại theo ba cấp là **khung tư duy thực dụng**, không phải phân loại cứng mọi người hay mọi phòng ban. Một giám đốc có thể xử lý vấn đề vận hành khẩn cấp; một nhân viên cũng có thể đóng góp cho quyết định chiến lược. Cấp độ được xác định chủ yếu bằng **loại quyết định cần hỗ trợ**.

## 2. Nhu cầu chiến lược: chọn hướng đi và ưu tiên dài hạn

**Nhu cầu chiến lược (strategic information needs)** hỗ trợ lựa chọn mục tiêu, thị trường, mô hình tăng trưởng, năng lực cần xây dựng và cách phân bổ nguồn lực đáng kể. Quyết định thường có tác động rộng, khó đảo ngược nhanh và cần nhìn xa hơn một kỳ báo cáo.

### Dấu hiệu nhận biết

- **Câu hỏi:** Chúng ta nên phát triển ở đâu? Kênh nào có lợi thế bền vững? Mô hình kinh doanh có đạt mức sinh lời mong muốn không?
- **Người sử dụng thường gặp:** Ban lãnh đạo, hội đồng chiến lược, chủ sở hữu danh mục kinh doanh.
- **Chân trời quyết định:** Thường theo quý, năm hoặc nhiều năm; có thể ngắn hơn nếu thị trường biến động mạnh.
- **Độ chi tiết:** Toàn doanh nghiệp, nhóm sản phẩm, phân khúc khách hàng, khu vực, kênh và xu hướng nhiều kỳ.
- **Thông tin bổ sung:** Bối cảnh thị trường, rủi ro, dự báo, kịch bản và giả định ngoài dữ liệu nội bộ.
- **Đầu ra:** Báo cáo chiến lược, scorecard mục tiêu dài hạn, mô hình kịch bản, bản phân tích danh mục hoặc dashboard điều hành.

**Ví dụ:** Doanh nghiệp bán lẻ cân nhắc mở thêm cửa hàng vật lý hay dành ngân sách để mở rộng kênh thương mại điện tử trong năm sau. Doanh thu một tháng chưa đủ để quyết định. Cần đánh giá tăng trưởng, lợi nhuận sau chi phí, nhu cầu thị trường, khả năng phục vụ, vốn đầu tư và rủi ro của từng phương án.

### Đặc trưng của chỉ số chiến lược

KPI thường gắn với **kết quả đầu ra dài hạn (lagging)** như tăng trưởng doanh thu, biên lợi nhuận, tỷ lệ giữ chân khách hàng, mức sinh lời của vốn đầu tư hoặc thị phần (nếu có nguồn đo phù hợp). Bên cạnh đó cần các chỉ số **dẫn dắt (leading)** như tỷ lệ khách quay lại, chất lượng nguồn khách hàng, năng lực giao hàng hay tiến độ mở thị trường để hiểu liệu mục tiêu có khả thi không.

Không nên dùng một tỷ lệ tăng trưởng đẹp để kết luận chiến lược đang thành công nếu chưa xem **chất lượng tăng trưởng, chi phí, bối cảnh và độ tin cậy dữ liệu**.

## 3. Nhu cầu quản trị: điều hành kế hoạch và phân bổ nguồn lực

**Nhu cầu quản trị (management/tactical information needs)** hỗ trợ chuyển mục tiêu chiến lược thành kế hoạch có trách nhiệm thực hiện, giám sát tiến độ và điều chỉnh trong phạm vi một bộ phận, sản phẩm, chương trình hoặc khu vực.

### Dấu hiệu nhận biết

- **Câu hỏi:** Chúng ta có đạt kế hoạch tháng/quý không? Chênh lệch nằm ở kênh, đội hay sản phẩm nào? Cần thay đổi ngân sách hoặc nhân lực thế nào?
- **Người sử dụng thường gặp:** Trưởng phòng, quản lý vùng, trưởng kênh, quản lý sản phẩm, trưởng nhóm tài chính và vận hành.
- **Chân trời quyết định:** Thường theo tuần, tháng hoặc quý.
- **Độ chi tiết:** Kênh, vùng, nhóm hàng, chiến dịch, đội ngũ và kỳ kế hoạch.
- **Thông tin bổ sung:** Mục tiêu, ngân sách, chỉ tiêu được giao, mức chênh lệch, nguyên nhân có thể kiểm tra và chủ sở hữu.
- **Đầu ra:** Báo cáo thực hiện kế hoạch, phân tích chênh lệch, dashboard quản trị, bảng theo dõi sáng kiến khắc phục.

**Ví dụ:** Trưởng kinh doanh nhận thấy doanh thu cửa hàng thấp hơn kế hoạch tháng, trong khi kênh sàn vượt kế hoạch. Người quản lý cần biết chênh lệch đến từ số đơn, giá trị đơn trung bình, hàng thiếu, lưu lượng khách hay thay đổi khuyến mãi; sau đó cân nhắc phân bổ nhân sự, danh mục hàng hoặc ngân sách tuần tới.

### Báo cáo quản trị phải giúp phân công hành động

Một KPI “đạt 87,5% kế hoạch” chưa đủ. Báo cáo nên cho thấy **kế hoạch và thực tế**, chênh lệch tuyệt đối/tương đối, chiều phân tích tạo ra chênh lệch, trách nhiệm giải trình, thời điểm rà soát và bước hành động đã thống nhất. Cần phân biệt **biến động được quan sát** với **nguyên nhân đã được kiểm chứng**.

## 4. Nhu cầu vận hành: xử lý công việc đúng thời điểm

**Nhu cầu vận hành (operational information needs)** phục vụ các tác vụ lặp lại hoặc tình huống cần xử lý nhanh để hoạt động hằng ngày diễn ra đúng quy trình, chất lượng và cam kết dịch vụ.

### Dấu hiệu nhận biết

- **Câu hỏi:** Đơn hàng nào có nguy cơ trễ? Kho nào sắp hết hàng? Giao dịch nào cần đối soát? Nhân viên nào phải xử lý trường hợp này?
- **Người sử dụng thường gặp:** Nhân viên kho, chăm sóc khách hàng, điều phối giao hàng, trưởng ca, nhân viên tài chính đối soát.
- **Chân trời quyết định:** Thường theo ca, ngày, giờ hoặc sự kiện; phụ thuộc vào hạn xử lý thực tế.
- **Độ chi tiết:** Mã đơn, dòng hàng, yêu cầu hỗ trợ, SKU, kho, giao dịch hoặc hồ sơ cụ thể.
- **Thông tin bổ sung:** Trạng thái mới nhất, hạn chót, mức ưu tiên, người phụ trách, lịch sử xử lý.
- **Đầu ra:** Danh sách công việc cần xử lý, bảng giám sát vận hành, cảnh báo, màn hình chi tiết, báo cáo ngoại lệ.

**Ví dụ:** Tại 14:00, đội giao hàng cần biết có bao nhiêu đơn phải hoàn tất trước 18:00 nhưng chưa được bàn giao cho đơn vị vận chuyển, sau đó mở danh sách **mã đơn + địa điểm + người phụ trách** để xử lý.

### Tính cập nhật và khả năng thực thi

Độ mới dữ liệu ở cấp vận hành phải phù hợp **thời gian còn lại trước khi hành động mất tác dụng**. Nếu cần can thiệp trong vòng 30 phút, báo cáo cập nhật vào cuối ngày không đáp ứng. Tuy nhiên, “thời gian thực” không phải yêu cầu mặc định: một danh sách chốt vào đầu ca có thể đủ khi nhiệm vụ được xử lý theo ca.

Một chỉ số vận hành hữu ích phải **truy ngược được đến đối tượng cần xử lý**. Chỉ hiển thị “20% đơn có nguy cơ trễ” mà không có danh sách đơn và người chịu trách nhiệm sẽ khó tạo hành động.

## 5. Bảng so sánh ba cấp nhu cầu

| Tiêu chí | Chiến lược | Quản trị | Vận hành |
|---|---|---|---|
| Quyết định trọng tâm | Chọn hướng phát triển, ưu tiên đầu tư | Điều chỉnh kế hoạch, ngân sách, nguồn lực | Xử lý việc, ngoại lệ, cam kết dịch vụ |
| Phạm vi ảnh hưởng | Toàn tổ chức hoặc danh mục lớn | Bộ phận, vùng, kênh, chương trình | Giao dịch, đơn hàng, trường hợp cụ thể |
| Thời hạn tham chiếu thường gặp | Quý, năm, nhiều năm | Tuần, tháng, quý | Ca, ngày, giờ, sự kiện |
| Cấp độ chi tiết | Tổng hợp, xu hướng nhiều kỳ, phân khúc | Chia theo nhóm chịu trách nhiệm và mục tiêu | Mức bản ghi, mã công việc và trạng thái |
| So sánh quan trọng | Kịch bản, xu hướng, mục tiêu dài hạn | Thực tế so với kế hoạch; kỳ trước | Thực tế so với ngưỡng, SLA, hạn chót |
| Cập nhật | Theo nhịp lập kế hoạch, cần số liệu đã kiểm tra | Theo kỳ điều hành và chu kỳ chốt số | Đủ nhanh để can thiệp trước hạn |
| Câu hỏi tiêu biểu | “Năm tới đầu tư kênh nào?” | “Tháng này điều chỉnh gì để đạt mục tiêu?” | “Ngay lúc này xử lý đơn nào trước?” |
| Đầu ra phù hợp | Tổng quan điều hành, mô hình kịch bản | Scorecard, báo cáo chênh lệch, dashboard | Hàng đợi tác vụ, cảnh báo, danh sách ngoại lệ |
| Tiêu chuẩn thành công | Quyết định đầu tư được hỗ trợ bằng bằng chứng và giả định | Phát hiện lệch kế hoạch và giao đúng hành động | Xử lý đúng việc, đúng người, đúng hạn |

**Không có quy định cứng** rằng chiến lược chỉ xem số liệu theo năm hay vận hành luôn phải cập nhật từng giây. Tần suất và chi tiết phải xuất phát từ **quyết định cụ thể, mức tổn thất nếu chậm và tính sẵn có của dữ liệu**.

## 6. Tình huống xuyên suốt: một doanh nghiệp bán lẻ đa kênh

Đây là **dữ liệu giả định dùng để học**, không phải kết quả của doanh nghiệp thực tế. Công ty bán hàng qua website, sàn thương mại điện tử và cửa hàng. Dữ liệu doanh thu tháng **11/2026** đã chốt, quy đổi cùng đơn vị **triệu đồng (VND)**.

Quy ước:

- **Doanh thu thuần:** Giá trị hàng đã ghi nhận sau giảm giá/điều chỉnh hoàn trả, không gồm VAT và phí vận chuyển.
- **Lãi gộp = Doanh thu thuần − Giá vốn hàng bán tương ứng.** Chưa trừ quảng cáo, phí nền tảng, kho vận và chi phí chung.
- **Tỷ suất lãi gộp = Lãi gộp / Doanh thu thuần × 100%.**
- **Tỷ lệ hoàn thành kế hoạch = Doanh thu thực tế / Doanh thu kế hoạch × 100%.**
- **Chênh lệch doanh thu = Doanh thu thực tế − Doanh thu kế hoạch.**

| Kênh | Kế hoạch 11/2026 | Thực tế 11/2026 | Chênh lệch | Hoàn thành KH | Lãi gộp thực tế | Tỷ suất lãi gộp |
|---|---:|---:|---:|---:|---:|---:|
| Website | 500 | 480 | −20 | 96,00% | 144 | 30,00% |
| Sàn TMĐT | 550 | 600 | +50 | 109,09% | 150 | 25,00% |
| Cửa hàng | 400 | 350 | −50 | 87,50% | 140 | 40,00% |
| **Tổng** | **1.450** | **1.430** | **−20** | **98,62%** | **434** | **30,35%** |

Kiểm tra tổng và tỷ lệ:

~~~text
Doanh thu kế hoạch = 500 + 550 + 400 = 1.450 triệu đồng
Doanh thu thực tế  = 480 + 600 + 350 = 1.430 triệu đồng
Chênh lệch         = 1.430 - 1.450   = -20 triệu đồng
Tỷ lệ hoàn thành   = 1.430 / 1.450 × 100% ≈ 98,62%

Lãi gộp            = 144 + 150 + 140 = 434 triệu đồng
Tỷ suất lãi gộp    = 434 / 1.430 × 100% ≈ 30,35%
~~~

**Lưu ý về tổng hợp:** Tỷ lệ hoàn thành toàn công ty lấy từ **tổng thực tế / tổng kế hoạch**; tỷ suất lãi gộp toàn công ty lấy từ **tổng lãi gộp / tổng doanh thu**. Không lấy trung bình cộng các tỷ lệ theo kênh, vì mẫu số khác nhau.

### 6.1. Đặt câu hỏi chiến lược

> “Năm 2027 nên ưu tiên đầu tư mở rộng kênh sàn, website hay cửa hàng?”

Bảng tháng 11 là một dấu hiệu ban đầu: sàn có doanh thu lớn nhất (**600/1.430 ≈ 41,96%**) nhưng tỷ suất lãi gộp thấp nhất (**25%**); cửa hàng có tỷ suất lãi gộp **40%** nhưng doanh thu thấp hơn kế hoạch. **Không thể chọn kênh đầu tư chỉ từ một tháng và lãi gộp**, vì thiếu chi phí vận hành, chi phí thu hút khách hàng, dòng tiền, triển vọng nhu cầu và dữ liệu nhiều kỳ.

Yêu cầu thông tin chiến lược có thể bổ sung:

- Xu hướng 12–24 tháng về doanh thu, lãi gộp, lợi nhuận đóng góp theo kênh và nhóm khách hàng.
- Chi phí đầu tư, phí nền tảng, chi phí giao vận, quảng cáo, chi phí phục vụ và công suất hiện tại.
- Tỷ lệ giữ chân khách hàng, giá trị vòng đời khách hàng, khả năng mở rộng và các rủi ro pháp lý/thị trường khi có nguồn phù hợp.
- Kịch bản tăng trưởng cơ sở, tích cực và thận trọng, với **giả định minh bạch**.
- Đề xuất kèm tác động dự kiến, điều kiện thành công và các ngưỡng cần xem xét lại.

**Quyết định kỳ vọng:** Ưu tiên danh mục đầu tư cho năm 2027 hoặc yêu cầu phân tích/kiểm chứng bổ sung trước khi cam kết vốn.

### 6.2. Đặt câu hỏi quản trị

> “Tháng 11 hụt kế hoạch ở đâu và tháng 12 cần điều chỉnh việc gì?”

Với bảng đã cho:

- Cửa hàng hụt **50 triệu**, tỷ lệ hoàn thành **87,50%**.
- Website hụt **20 triệu**, tỷ lệ hoàn thành **96,00%**.
- Sàn vượt **50 triệu**, tỷ lệ hoàn thành **109,09%**.
- Tổng chênh lệch **−50 − 20 + 50 = −20 triệu**, tương ứng **98,62%** kế hoạch.

Báo cáo quản trị nên có các phần **kế hoạch – thực tế – chênh lệch – phân rã – chủ sở hữu – hành động**. Trưởng bộ phận cần tiếp tục phân tích doanh thu cửa hàng theo vùng, mặt hàng, số lượt khách, tỷ lệ chuyển đổi và tình trạng thiếu hàng trước khi quyết định điều chỉnh nguồn lực. Việc sàn vượt kế hoạch **không có nghĩa** toàn doanh nghiệp đạt kế hoạch; cũng không chứng minh sàn có lợi nhuận ròng tốt hơn.

**Quyết định kỳ vọng:** Thống nhất một số hoạt động khắc phục cho tháng sau, có người phụ trách, thời hạn và KPI đo hiệu quả.

### 6.3. Đặt câu hỏi vận hành

> “Tại 14:00 ngày 30/11/2026, đơn nào cần ưu tiên để kịp cam kết giao hàng trước 18:00?”

Giả sử tại thời điểm chụp dữ liệu **14:00 theo giờ Việt Nam**, có **40 đơn đang mở hẹn giao trước 18:00 cùng ngày**; trong đó **8 đơn chưa được bàn giao đơn vị vận chuyển**.

~~~text
Tỷ lệ đơn cần chú ý tại 14:00
= 8 đơn chưa bàn giao / 40 đơn hẹn giao
= 20,00%
~~~

Số **20%** ở đây là **tỷ lệ chưa bàn giao trong nhóm đơn đến hạn** tại một thời điểm. Đó là **tín hiệu nguy cơ**, không phải “tỷ lệ giao trễ” vì chưa đến 18:00 và chưa biết kết quả giao thực tế.

Người vận hành cần bảng chi tiết có mã đơn, thời hạn cam kết, vị trí kho, trạng thái đóng gói/bàn giao, đơn vị vận chuyển và người chịu trách nhiệm. Đầu ra nên cho phép **lọc danh sách, phân công xử lý, ghi nhận trạng thái** hoặc liên kết sang hệ thống xử lý đơn. Sau đó có thể đánh giá số đơn giao đúng hạn thực tế khi thời điểm chốt đã qua.

**Quyết định kỳ vọng:** Điều phối ngay các đơn có nguy cơ, không đợi báo cáo tổng kết tháng.

### 6.4. Một nguồn dữ liệu, ba cách ra quyết định

~~~mermaid
flowchart TB
    A["Nguồn chung: đơn hàng, giá vốn, kế hoạch, giao hàng"] --> B["Kiểm tra và chuẩn hóa dữ liệu + KPI"]
    B --> C["Chiến lược: xu hướng, kịch bản, lựa chọn đầu tư"]
    B --> D["Quản trị: thực tế so với kế hoạch, theo kênh/nhóm"]
    B --> E["Vận hành: đơn cụ thể, trạng thái, hạn xử lý"]
    C --> F["Định hướng và mục tiêu năm"]
    F --> D
    D --> G["Chỉ tiêu tuần/tháng, phân công nguồn lực"]
    G --> E
    E -. "Dữ liệu kết quả thực hiện" .-> B
~~~

Ba nhu cầu có thể dùng chung hạ tầng BI và danh mục KPI, nhưng **không có nghĩa một màn hình phải phục vụ đồng thời tất cả vai trò**. Một dashboard điều hành có thể liên kết tới báo cáo theo bộ phận, rồi tới danh sách giao dịch theo quyền truy cập.

## 7. Cùng một chủ đề, KPI khác nhau theo cấp độ

Chủ đề “doanh thu” minh họa cách biến đổi câu hỏi từ tổng quan đến hành động.

| Chủ đề | Chiến lược | Quản trị | Vận hành |
|---|---|---|---|
| Doanh thu | Tăng trưởng nhiều kỳ, cơ cấu và chất lượng nguồn thu | Doanh thu thực tế so với kế hoạch theo kênh/nhóm/tháng | Giá trị đơn đã ghi nhận hôm nay, đơn còn chờ xác nhận |
| Khách hàng | Tỷ lệ giữ chân, giá trị vòng đời, phát triển phân khúc | Tỷ lệ khách quay lại theo chiến dịch/vùng | Yêu cầu hỗ trợ còn mở, khách cần phản hồi trước hạn |
| Hàng tồn | Vốn nằm trong tồn kho, mức sẵn sàng mở rộng | Vòng quay tồn, tồn chậm luân chuyển theo nhóm hàng | SKU sắp hết, vị trí cần bổ sung ngay |
| Giao hàng | Năng lực phục vụ và trải nghiệm dài hạn | Tỷ lệ giao đúng hạn theo vùng/đơn vị vận chuyển | Đơn sắp trễ, danh sách cần điều phối |

Để chuyển cấp độ mà không mâu thuẫn, cần thống nhất **định nghĩa gốc** rồi thay đổi kỳ quan sát, mức phân nhóm và ngưỡng hành động một cách có chủ đích.

### Phân biệt kết quả và tín hiệu dẫn dắt

Ví dụ mục tiêu chiến lược là **cải thiện trải nghiệm giao hàng**:

1. **Chiến lược:** Tỷ lệ khách tiếp tục mua hàng và chi phí phục vụ trên đơn trong nhiều quý có cải thiện không?
2. **Quản trị:** Tỷ lệ giao đúng hạn tháng này theo vùng và nhà vận chuyển có đạt cam kết không?
3. **Vận hành:** Đơn nào còn hai giờ đến hạn nhưng chưa bàn giao?

Tín hiệu vận hành có thể giúp can thiệp trước khi tác động thành kết quả tháng/quý. Tuy nhiên, chỉ số vận hành không tự chứng minh hiệu quả chiến lược; cần kiểm tra xem các thay đổi hằng ngày có thực sự cải thiện kết quả dài hạn hay không.

### Chọn cấp độ dữ liệu phù hợp

- **Chiến lược:** Dữ liệu tổng hợp theo tháng/quý và phân khúc, giữ khả năng truy vết nguồn để kiểm chứng.
- **Quản trị:** Dữ liệu theo ngày/tuần, nhóm hàng/kênh/đội; đối chiếu kế hoạch ở cùng cấp độ.
- **Vận hành:** Bản ghi giao dịch/sự kiện với khóa định danh, dấu thời gian, trạng thái và người xử lý.

Đừng tổng hợp quá sớm đến mức mất mã đơn cần xử lý; cũng đừng hiển thị hàng triệu dòng giao dịch cho lãnh đạo khi câu hỏi là lựa chọn đầu tư.

## 8. Thu thập yêu cầu báo cáo: bắt đầu từ quyết định

Một buổi phỏng vấn yêu cầu BI có thể đi theo trình tự sau.

### Bước 1 — Xác định người sử dụng và quyền quyết định

Hỏi: **“Ai xem kết quả và họ được quyền thay đổi điều gì dựa trên đó?”** Ghi rõ người chịu trách nhiệm nghiệp vụ, người phê duyệt KPI, người dùng trực tiếp và ai nhận thông báo khi có ngoại lệ.

Không suy ra cấp độ từ chức danh đơn thuần. Ví dụ trưởng ca có thể cần danh sách vận hành theo phút và báo cáo quản trị theo tuần.

### Bước 2 — Viết câu hỏi bằng ngôn ngữ hành động

Thay vì “cần dashboard kinh doanh”, hãy cụ thể:

- “Vào 08:00 mỗi sáng, trưởng vùng cần phát hiện cửa hàng nào dưới 90% nhịp doanh thu mục tiêu để gọi quản lý cửa hàng.”
- “Đầu tháng, trưởng kinh doanh cần xác định chênh lệch so với kế hoạch tháng trước theo kênh để phân bổ ngân sách tháng sau.”
- “Mỗi quý, ban lãnh đạo cần so sánh lợi nhuận sau chi phí và rủi ro các kênh để quyết định kế hoạch đầu tư.”

Ngưỡng **90%** trong ví dụ chỉ là **giả định yêu cầu** để minh họa; phải được người sở hữu nghiệp vụ xác nhận trước khi triển khai thật.

### Bước 3 — Xác định chỉ số và công thức

Với mỗi KPI, làm rõ:

- Tên hiển thị, định nghĩa nghiệp vụ, **tử số/mẫu số**, đơn vị và định dạng.
- Điều kiện bao gồm/loại trừ (đơn hủy, hoàn trả, thuế, chiết khấu, giao dịch thử).
- Ngày ghi nhận, múi giờ, kỳ tài chính và cách chốt số.
- Cấp độ dữ liệu gốc (grain), cách tổng hợp và các chiều lọc.
- Chủ sở hữu định nghĩa và quy trình thay đổi KPI.

Ví dụ, “tỷ lệ giao đúng hạn” cần trả lời: tính theo **đơn hay kiện**? Hạn dựa trên **cam kết khi đặt** hay hạn điều chỉnh? Đơn bị hủy có nằm trong mẫu số? Chốt kết quả khi nào? Nếu các nhóm dùng định nghĩa khác nhau, phải đặt tên chỉ số riêng hoặc thống nhất tiêu chuẩn trước.

### Bước 4 — Chọn chiều phân tích và mức chi tiết

Liệt kê những cách người dùng cần chia dữ liệu: thời gian, kênh, vùng, nhóm hàng, khách hàng, đơn vị vận chuyển, ca làm. Xác định **chiều bắt buộc** và **chiều tùy chọn**.

Với báo cáo chênh lệch kế hoạch, chỉ so sánh được khi **thực tế và kế hoạch có cùng phạm vi, kỳ và cấp phân nhóm**. Không thể tự suy ra kế hoạch theo từng ngày từ một mục tiêu tháng nếu chưa có quy tắc phân bổ được duyệt.

### Bước 5 — Chốt độ mới và thời điểm chốt

Ghi rõ:

- Tần suất cập nhật cần thiết: theo sự kiện, 15 phút, mỗi ngày hay sau khóa sổ.
- **Thời điểm dữ liệu nguồn có hiệu lực**, độ trễ dự kiến và số liệu có thể thay đổi hồi tố hay không.
- Cần hiển thị thông báo gì khi cập nhật lỗi, dữ liệu thiếu hoặc chưa chốt.
- Khi nào báo cáo được dùng để **ra quyết định chính thức**, không chỉ để tham khảo.

Độ mới đo bằng chênh lệch giữa hiện tại và thời điểm dữ liệu được phản ánh, **không chỉ là thời gian chạy lại dashboard**.

### Bước 6 — Xác định hành động, cảnh báo và quyền truy cập

Với mỗi ngoại lệ, người dùng phải biết **làm gì tiếp theo**. Báo cáo vận hành thường cần drill-through tới bản ghi, bộ lọc người phụ trách hoặc liên kết đến ứng dụng nghiệp vụ. Báo cáo chiến lược có thể cần chú giải rủi ro, giả định và người phê duyệt thay vì tương tác theo đơn hàng.

Xác định dữ liệu nhạy cảm nào được xem bởi ai. Trưởng vùng có thể chỉ được xem dữ liệu vùng được phân công, trong khi ban điều hành xem số tổng; đây là yêu cầu bảo mật/nghiệp vụ cần kiểm thử.

### Bước 7 — Xác nhận bằng mẫu và tiêu chí chấp nhận

Phác thảo bảng/biểu đồ hoặc một trang mẫu với số liệu thử; mời người dùng giải thích họ sẽ quyết định gì từ mẫu đó. Sau đó ghi tiêu chí chấp nhận **đo được** như:

- Tổng doanh thu theo từng kênh và toàn công ty phải khớp số đã chốt từ nguồn đối soát.
- Dashboard thể hiện thời gian cập nhật cuối và trạng thái số liệu chưa chốt.
- Người vận hành mở được danh sách đơn có nguy cơ trễ từ thẻ KPI.
- Người không được phân quyền không xem được bản ghi thuộc vùng khác.
- Bộ lọc theo tháng và kênh không làm nhân đôi số đơn hoặc số tiền.

Đây là tiêu chí thực tế để kiểm tra sản phẩm, thay cho câu chung chung “dashboard dễ dùng”.

## 9. Mẫu đặc tả yêu cầu theo ba cấp độ

Có thể dùng bảng sau làm khởi điểm cho tài liệu thu thập yêu cầu (mỗi dòng là **một quyết định hoặc nhóm câu hỏi có cùng người sở hữu**).

| Trường yêu cầu | Chiến lược | Quản trị | Vận hành |
|---|---|---|---|
| Người dùng | Giám đốc điều hành | Trưởng kinh doanh | Điều phối giao hàng |
| Quyết định | Ưu tiên vốn cho kênh năm 2027 | Điều chỉnh phân bổ nguồn lực tháng 12 | Ưu tiên đơn sắp đến hạn hôm nay |
| Câu hỏi chính | Kênh nào tăng trưởng và sinh lời bền vững? | Kênh nào lệch kế hoạch tháng 11? | Đơn nào chưa bàn giao và gần quá hạn? |
| KPI chính | Tăng trưởng nhiều kỳ, lợi nhuận sau chi phí, giữ chân | Doanh thu, % hoàn thành, chênh lệch, lãi gộp | Số đơn chưa bàn giao trước hạn, thời gian còn lại |
| Chiều cần xem | Kênh, quý, phân khúc | Kênh, tháng, vùng, nhóm hàng | Mã đơn, kho, người phụ trách, giờ hẹn |
| Cập nhật kỳ vọng | Sau chốt quý và khi thay kịch bản | Sau chốt tháng; theo dõi bổ sung hằng tuần | Theo nhịp có thể can thiệp trước giờ hẹn |
| Đầu ra | Bộ phân tích phương án + chú thích giả định | Scorecard kế hoạch/thực tế và phân rã | Danh sách ngoại lệ có khả năng điều phối |
| Tiêu chí chấp nhận | So sánh phương án theo cùng giả định và chi phí | Tổng khớp nguồn; thấy được chủ nhân chênh lệch | Tìm đúng đơn có nguy cơ; trạng thái đủ mới |

Đây là **mẫu minh họa**, không mặc định mọi tổ chức có cùng chu kỳ hay tên vai trò.

### Ví dụ đặc tả có thể kiểm thử cho một nhu cầu vận hành

**Mã nhu cầu:** OPS-DELIVERY-01 (mã ví dụ).

**Người sử dụng:** Điều phối giao hàng theo ca.

**Câu hỏi:** “Tại thời điểm xem, các đơn hẹn giao trong bốn giờ tới nào còn chưa bàn giao vận chuyển?”

**Dữ liệu cần:** Mã đơn, thời điểm cam kết, trạng thái giao hàng mới nhất, thời điểm sự kiện cuối, kho, người phụ trách, vùng giao. **Không đưa đơn đã hủy hoặc đã hoàn tất vào danh sách**; xác nhận quy tắc trạng thái với đội vận hành.

**Đầu ra:** Một số đếm tổng kèm danh sách chi tiết có thể lọc/sắp xếp theo thời gian còn lại; hiển thị rõ **“Dữ liệu cập nhật đến...”**. Trường hợp chưa nhận được trạng thái mới từ đối tác vận chuyển phải có nhãn **“chưa xác minh”**, không tự coi là trễ.

**Tiêu chí chấp nhận:** Với bộ đơn kiểm thử có thời hạn và trạng thái đã biết, danh sách trả đúng từng mã đơn; không xuất hiện đơn đã hủy; người dùng mở được chi tiết để phân công; dữ liệu quá hạn cập nhật được cảnh báo. **Chu kỳ làm mới cụ thể** phải được thống nhất dựa vào SLA và khả năng của nguồn.

## 10. Thiết kế hệ thống BI để ba cấp không mâu thuẫn

Hệ thống báo cáo phục vụ quyết định kinh doanh phải có **một lớp quy tắc dữ liệu đáng tin cậy** và nhiều hình thức sử dụng phù hợp. Một số lưu ý triển khai:

### 10.1. Thiết kế dữ liệu theo đúng cấp độ chi tiết

Giả sử một đơn có ba dòng sản phẩm. Bảng **dòng hàng** có thể có ba dòng cho một đơn; bảng **đơn hàng** chỉ có một dòng theo mã đơn; bảng **sự kiện giao vận** có thể có nhiều lần cập nhật trạng thái cho cùng đơn.

Nếu nối ba bảng trực tiếp và cộng doanh thu ở cấp đơn, số tiền có thể bị **nhân bản**. Tương tự, kế hoạch doanh thu theo **kênh–tháng** không được nhân lên cho mỗi giao dịch khi so sánh thực tế với kế hoạch.

Cách tiếp cận phù hợp:

- Xác định **grain** của từng bảng sự kiện: dòng hàng, đơn, sự kiện giao vận, hoặc kế hoạch theo kênh–tháng.
- Xây dựng các chiều thống nhất như ngày, kênh, sản phẩm, vùng.
- Định nghĩa KPI trong lớp ngữ nghĩa/mô hình dùng chung, tính số đơn bằng **đếm mã đơn duy nhất** khi cần.
- Tổng hợp về **cùng mức kênh–tháng** trước khi ghép kết quả thực tế với kế hoạch.
- Đối soát tổng và kiểm tra trường hợp hoàn trả, đổi trạng thái, cập nhật muộn.

### 10.2. Tách chu kỳ cập nhật khỏi giao diện

Báo cáo chiến lược có thể dùng dữ liệu đã khóa sổ; quản trị có thể cần bản thực tế tạm tính trong tháng và bản chốt cuối tháng; vận hành cần trạng thái đơn mới nhất. Phải đánh dấu rõ **bản tạm tính/bản chốt**, thời điểm làm mới và nguồn tương ứng. Không trộn số đã chốt với số tạm tính trong cùng một phép so sánh nếu chưa có quy ước.

### 10.3. Áp dụng công cụ theo nhu cầu

- **Excel:** Thích hợp cho mô hình kế hoạch, đối soát, phân tích theo yêu cầu và báo cáo quy mô phù hợp; cần quản lý phiên bản, công thức và nguồn nhập.
- **Power BI, Tableau, Looker:** Có thể xây dựng dashboard, bộ lọc, phân phối báo cáo và kết nối mô hình dữ liệu; khả năng cụ thể phụ thuộc cấu hình, giấy phép và kiến trúc triển khai.
- **Nguồn vận hành và ứng dụng nghiệp vụ:** Đôi khi thao tác xử lý đơn cần diễn ra trong phần mềm đơn hàng/kho; dashboard BI có thể hiển thị ngoại lệ và dẫn tới nơi xử lý.

**Chọn công cụ sau khi xác định quyết định, KPI, dữ liệu, quyền truy cập và mức cập nhật**. Công cụ không giải quyết được việc định nghĩa chỉ số thiếu nhất quán.

## 11. Các lỗi thường gặp khi phân loại nhu cầu

### Dùng chức danh để quyết định toàn bộ thiết kế

“Báo cáo cho giám đốc” không mặc định là báo cáo chiến lược. Nếu giám đốc cần gọi nhân viên xử lý ngay một đơn giao trễ thì đó là **nhu cầu vận hành**. Phải hỏi **hành động cần hỗ trợ**.

### Chỉ hỏi người dùng muốn xem gì

Yêu cầu “muốn biểu đồ cột” chỉ mô tả cách thể hiện. Chưa rõ **quyết định**, chỉ số đúng, chu kỳ hay ngưỡng hành động. Cần quay lại câu hỏi kinh doanh trước khi chọn biểu đồ.

### Nhồi cả ba cấp vào một dashboard

Màn hình chứa tăng trưởng ba năm, kế hoạch theo từng đội và hàng nghìn mã đơn có thể quá tải, khó đọc và rủi ro về quyền truy cập. Nên có **đường điều hướng từ tổng quan đến chi tiết**, tùy nhóm người dùng và quyền được cấp.

### Lấy KPI vận hành làm kết luận chiến lược

Giảm số đơn đang chờ xử lý trong một ngày là tín hiệu tốt, nhưng chưa đủ chứng minh khả năng giữ chân khách hàng sẽ tăng dài hạn. Cần xem xu hướng nhiều kỳ và kết quả sau can thiệp.

### Không phân biệt chậm cập nhật với kết quả xấu

Một kênh có doanh thu bằng 0 vào buổi sáng có thể vì dữ liệu nguồn chưa đồng bộ, không phải thực sự không có bán hàng. Cần hiển thị **trạng thái và độ trễ dữ liệu**, tránh kích hoạt quyết định sai.

### Cộng hoặc lấy trung bình các tỷ lệ không đúng

Các tỷ lệ theo kênh có mẫu số khác nhau. Cần tính lại từ **tổng tử số và tổng mẫu số**; so sánh kế hoạch với thực tế ở cùng thời gian và mức tổng hợp.

### Đặt ngưỡng cảnh báo không có chủ sở hữu

Màu đỏ khi KPI giảm 5% sẽ gây nhiễu nếu không gắn với mục tiêu, biến động thường gặp và mức độ khẩn cấp. Người chủ sở hữu nghiệp vụ cần thống nhất ngưỡng, hành động và quy trình rà soát.

## 12. Bài tập thực hành

### Bài 1 — Phân loại theo quyết định

Xác định **cấp nhu cầu chủ đạo** và giải thích ngắn cho từng yêu cầu:

1. Ban lãnh đạo so sánh kịch bản mở 20 cửa hàng mới với đầu tư tăng trưởng trực tuyến trong hai năm tới.
2. Trưởng vùng xem tỷ lệ đạt kế hoạch tháng của từng cửa hàng để quyết định điều chuyển nhân lực tuần sau.
3. Điều phối viên muốn danh sách đơn còn 90 phút tới hạn nhưng chưa được xuất kho.
4. Giám đốc điều hành đích thân kiểm tra một đơn của khách hàng lớn và yêu cầu hỗ trợ giao ngay.
5. Trưởng sản phẩm phân tích tỷ lệ khách quay lại trong 18 tháng để đề xuất mô hình kinh doanh mới.

### Bài 2 — Chọn sản phẩm BI

Một người nói: “Tôi muốn xem tình hình kho tốt hơn.” Hãy viết **ba câu hỏi làm rõ**, mỗi câu nhắm đến một cấp chiến lược, quản trị, vận hành. Chọn đầu ra phù hợp cho mỗi câu.

### Bài 3 — Kiểm tra ví dụ số liệu

Dùng bảng tháng 11/2026 ở mục 6:

1. Kênh nào có mức hụt kế hoạch lớn nhất, tính theo triệu đồng?
2. Tổng doanh thu thực tế đạt bao nhiêu phần trăm kế hoạch?
3. Có thể kết luận kênh sàn đáng đầu tư nhất trong năm tới chỉ từ bảng này không? Vì sao?
4. Tại 14:00 ngày 30/11, có 8/40 đơn chưa bàn giao vận chuyển. Có được gọi 20% là “tỷ lệ giao trễ” không?

### Gợi ý tự đối chiếu

**Bài 1:** (1) chiến lược vì lựa chọn đầu tư dài hạn; (2) quản trị vì điều chỉnh nguồn lực để hoàn thành mục tiêu; (3) vận hành vì cần danh sách mã đơn có hạn xử lý; (4) vận hành dù người yêu cầu là giám đốc; (5) chiến lược vì phân tích dài hạn để chọn mô hình phát triển.

**Bài 2 — Một cách trả lời:** “Về dài hạn, có nên xây thêm kho hay thuê ngoài?” → phân tích kịch bản chiến lược. “Tháng này vòng quay tồn kho theo vùng lệch chỉ tiêu ở đâu?” → dashboard/báo cáo quản trị. “Lúc 09:00 hôm nay SKU nào dưới mức tồn tối thiểu và cần bổ sung?” → danh sách ngoại lệ vận hành. Cần xác nhận định nghĩa tồn có thể bán và ngưỡng tồn tối thiểu trước khi triển khai.

**Bài 3:** (1) Cửa hàng hụt **50 triệu đồng**; (2) **1.430/1.450 × 100% ≈ 98,62%**; (3) **không**, vì thiếu dữ liệu nhiều kỳ, lợi nhuận sau chi phí, đầu tư và rủi ro; (4) **không**, đó là tỷ lệ **chưa bàn giao** trong nhóm đơn có hạn giao trước 18:00 tại thời điểm 14:00, chưa phải kết quả giao trễ.

## Ghi nhớ để áp dụng

**Chiến lược** cần nhìn xu hướng, kịch bản và lựa chọn đầu tư; **quản trị** cần biết kế hoạch đang lệch ở đâu và điều chỉnh nguồn lực nào; **vận hành** cần xác định bản ghi nào phải xử lý, bởi ai và trước khi nào.

Khi tiếp nhận một yêu cầu BI, hãy bắt đầu bằng chuỗi câu hỏi: **Ai quyết định? → Quyết định gì? → Bao giờ phải hành động? → Cần chỉ số và mức chi tiết nào? → Lấy dữ liệu đáng tin từ đâu? → Người dùng sẽ làm gì sau khi xem?** Từ đó mới lựa chọn báo cáo, dashboard, phân tích và công cụ như Excel, Power BI, Tableau hoặc Looker.
