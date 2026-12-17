# Phân biệt báo cáo, phân tích, bảng điều khiển và hệ thống BI

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, một bảng số liệu, một biểu đồ đẹp hoặc một tệp Excel chưa đủ để tạo thành hệ thống hỗ trợ quyết định kinh doanh. Người làm BI phải xác định đúng câu hỏi cần trả lời, sản phẩm thông tin cần cung cấp và cách bảo đảm số liệu đáng tin cậy.

Sau bài học, bạn có thể:

- Giải thích vai trò của **báo cáo (report)**, **phân tích (analysis)**, **bảng điều khiển (dashboard)** và **hệ thống BI (BI system)**.
- Chọn đúng hình thức cung cấp thông tin cho quyết định quản lý.
- Nhận ra mối liên hệ giữa chỉ số, mô hình dữ liệu, báo cáo, dashboard và quy trình cập nhật.
- Tránh các lỗi phổ biến như đặt tên sai sản phẩm, dùng chỉ số thiếu định nghĩa hoặc cộng gộp dữ liệu sai cấp độ.

## 1. Bốn khái niệm nhìn từ câu hỏi kinh doanh

Giả sử giám đốc kinh doanh hỏi: “Doanh thu tháng này như thế nào, vì sao tỷ suất lãi gộp ở một kênh thấp và cần theo dõi việc cải thiện ra sao?”

Câu hỏi có thể được xử lý bằng bốn thành phần phối hợp:

1. **Báo cáo:** Ghi nhận doanh thu, đơn hàng, lãi gộp theo tháng và kênh, theo cấu trúc đã thống nhất. Trả lời chủ yếu câu hỏi **“Điều gì đã xảy ra?”**.
2. **Phân tích:** Điều tra sự khác biệt giữa các kênh, kiểm tra giả thuyết, tìm yếu tố liên quan và đề xuất bước tiếp theo. Trả lời **“Vì sao có hiện tượng này, ý nghĩa là gì và nên tìm hiểu thêm điều gì?”**.
3. **Bảng điều khiển:** Đặt các KPI trọng yếu vào một màn hình cập nhật định kỳ, giúp người quản lý nhìn thấy biến động và phát hiện điểm cần chú ý. Trả lời **“Tình hình hiện tại có đang đi đúng mục tiêu không?”**.
4. **Hệ thống BI:** Tổ chức nguồn dữ liệu, quy tắc tính KPI, mô hình, quyền truy cập, cập nhật và các sản phẩm thông tin nói trên để nhiều người ra quyết định trên cơ sở nhất quán. Trả lời **“Làm sao cung cấp thông tin đáng tin cậy, đúng người và đúng lúc một cách bền vững?”**.

Đây là **các vai trò**, không phải bốn loại phần mềm tách biệt. Một dashboard có thể chứa báo cáo chi tiết; báo cáo có thể có bộ lọc tương tác; nhà phân tích có thể dùng dashboard để bắt đầu điều tra. Phân biệt theo **mục đích sử dụng** sẽ chính xác hơn phân biệt theo giao diện hay định dạng tệp.

## 2. Báo cáo (report): ghi nhận và truyền đạt kết quả

**Báo cáo** là sản phẩm trình bày dữ liệu theo các định nghĩa, kỳ thời gian và cấu trúc xác định, thường nhằm phục vụ theo dõi, đối soát, tổng kết hoặc tuân thủ quy trình.

**Ví dụ trong doanh nghiệp:**

- Báo cáo doanh thu theo ngày, tuần, tháng và kênh bán.
- Báo cáo tồn kho cuối kỳ theo kho và nhóm hàng.
- Báo cáo chi phí thực tế so với ngân sách theo phòng ban.
- Báo cáo đơn hàng chưa giao để đội vận hành xử lý.

Một báo cáo tốt nêu rõ **kỳ báo cáo**, **phạm vi dữ liệu**, **đơn vị đo**, **định nghĩa chỉ số**, **thời điểm chốt/cập nhật** và **người chịu trách nhiệm**. Báo cáo có thể là PDF cố định, bảng Excel nhiều trang, bảng dữ liệu trong Power BI hoặc trang Looker có thể lọc; định dạng không quyết định bản chất.

### Hai dạng thường gặp

- **Báo cáo định kỳ:** Cùng bộ chỉ số và cách trình bày được gửi hoặc xuất theo lịch, ví dụ doanh thu tháng gửi vào ngày làm việc đầu tiên của tháng sau. Giúp so sánh các kỳ và lưu dấu lịch sử.
- **Báo cáo theo yêu cầu:** Trả lời một yêu cầu cụ thể, ví dụ danh sách 20 mặt hàng có doanh thu cao nhất trong quý. Có thể sử dụng lại nếu nhu cầu lặp lại.

**Giới hạn:** Bảng “doanh thu giảm 8%” ghi nhận biến động nhưng tự nó chưa chứng minh nguyên nhân. Muốn giải thích mức giảm, cần phân tích thêm về sản lượng, giá, cơ cấu sản phẩm, khuyến mãi hoặc thay đổi nguồn dữ liệu.

## 3. Phân tích (analysis): biến số liệu thành hiểu biết để hành động

**Phân tích** là quá trình đặt câu hỏi, chuẩn bị dữ liệu, so sánh, kiểm tra giả thuyết, diễn giải bằng chứng và đưa ra kết luận kèm giới hạn. Kết quả có thể là một bản ghi nhớ, báo cáo chuyên đề, notebook, bảng tính, bài trình bày hoặc quyết định vận hành.

Ví dụ, khi tỷ suất lãi gộp của kênh bán trên sàn thấp hơn cửa hàng, người phân tích có thể:

1. **Xác nhận hiện tượng:** Cả hai kênh có dùng cùng định nghĩa doanh thu thuần và lãi gộp không? Số liệu đã chốt kỳ chưa?
2. **Phân rã chỉ số:** So sánh theo nhóm hàng, sản phẩm, giá bán sau giảm giá, giá vốn, tuần và nhóm khách hàng.
3. **Đặt giả thuyết:** Cơ cấu sản phẩm khác nhau? Chiết khấu cao hơn? Giá vốn thay đổi? Dữ liệu trả hàng chưa được phản ánh đủ?
4. **Kiểm tra bằng chứng:** Đối chiếu dữ liệu gốc, kiểm soát yếu tố gây nhiễu và xác định mức độ chắc chắn.
5. **Đề xuất bước tiếp theo:** Thử điều chỉnh chương trình giảm giá của một nhóm sản phẩm, thiết kế phép đo trước/sau hoặc thu thập thêm dữ liệu về chi phí sàn và quảng cáo.

Không nên kết luận **“khuyến mãi là nguyên nhân”** chỉ vì tỷ suất lãi gộp thấp trong thời gian chạy khuyến mãi. Sự trùng thời điểm là dấu hiệu để điều tra, chưa đủ chứng minh quan hệ nhân quả.

### Bốn mức câu hỏi phân tích

| Mức | Câu hỏi | Ví dụ |
|---|---|---|
| Mô tả (descriptive) | Điều gì đã xảy ra? | Doanh thu tăng bao nhiêu so với tháng trước? |
| Chẩn đoán (diagnostic) | Điều gì giải thích biến động? | Kênh hoặc nhóm hàng nào đóng góp vào mức tăng? |
| Dự báo (predictive) | Điều gì có thể xảy ra? | Với các giả định hiện tại, nhu cầu tháng sau có thể ở khoảng nào? |
| Khuyến nghị (prescriptive) | Nên chọn phương án nào? | Phân bổ ngân sách theo ràng buộc lợi nhuận và năng lực giao hàng ra sao? |

Các mức có thể dùng chung dữ liệu và công cụ, nhưng mức dự báo/khuyến nghị đòi hỏi thêm giả định, phương pháp kiểm chứng và cách trình bày bất định. Không phải mọi công việc BI đều cần mô hình dự báo.

## 4. Bảng điều khiển (dashboard): theo dõi và nhận biết tín hiệu

**Dashboard** tập hợp một số chỉ số, biểu đồ và tín hiệu quan trọng trên một giao diện để người dùng nắm tình hình nhanh, so sánh với mục tiêu và đi sâu khi cần.

Ví dụ dashboard kinh doanh có thể hiển thị:

- **KPI đầu trang:** Doanh thu thuần, số đơn hợp lệ, giá trị đơn hàng trung bình, tỷ suất lãi gộp.
- **Xu hướng:** Doanh thu theo ngày/tuần, so với kỳ trước hoặc kế hoạch.
- **Phân rã:** Doanh thu và lãi gộp theo kênh, nhóm hàng, khu vực.
- **Bộ lọc:** Kỳ, kênh, khu vực; có thể chọn một chỉ số để xem dữ liệu chi tiết.
- **Ngữ cảnh:** Thời điểm làm mới, phạm vi dữ liệu, mục tiêu và định nghĩa KPI.

Dashboard thường được sử dụng **lặp lại** để quan sát biến động. Nhưng dashboard không nhất thiết là dữ liệu thời gian thực: một bảng quản trị cập nhật vào 06:00 hằng ngày vẫn là dashboard nếu nhịp đó phù hợp quyết định. Ngược lại, việc tự động làm mới liên tục không hữu ích nếu số liệu nguồn chỉ được xác nhận vào cuối ngày.

Một dashboard hiệu quả ưu tiên **tín hiệu và hành động**: ai cần nhìn chỉ số nào, ngưỡng nào cần chú ý, khi bất thường xảy ra thì người dùng sẽ kiểm tra ở đâu hoặc liên hệ ai. Nhồi quá nhiều biểu đồ làm người dùng khó phát hiện vấn đề.

### Dashboard khác báo cáo thế nào?

Một báo cáo thường ưu tiên **đầy đủ, truy vết và đối soát**; dashboard ưu tiên **nhìn nhanh, theo dõi và phát hiện ngoại lệ**. Chẳng hạn, dashboard cho biết “số đơn chưa giao tăng vượt ngưỡng”; báo cáo chi tiết liệt kê từng mã đơn, tuổi đơn và người phụ trách. Hai sản phẩm bổ sung cho nhau.

## 5. Hệ thống BI: năng lực dữ liệu từ đầu đến cuối

**Hệ thống BI** không đồng nghĩa với một tệp Power BI, một dashboard hay một giấy phép công cụ. Đó là tập hợp **dữ liệu, công nghệ, quy tắc, con người và quy trình** giúp chuyển dữ liệu hoạt động thành thông tin phục vụ quyết định.

Một luồng BI điển hình:

~~~mermaid
flowchart LR
    A["Nguồn: bán hàng, ERP, CRM, Excel"] --> B["Thu thập và làm sạch dữ liệu"]
    B --> C["Kho dữ liệu / tập dữ liệu chuẩn"]
    C --> D["Mô hình dữ liệu và định nghĩa KPI"]
    D --> E["Báo cáo"]
    D --> F["Dashboard"]
    D --> G["Phân tích chuyên đề"]
    E --> H["Quyết định và hành động"]
    F --> H
    G --> H
    H -. "Phản hồi về nhu cầu đo lường" .-> D
~~~

Các lớp chính gồm:

1. **Nguồn dữ liệu:** Hệ thống giao dịch, bán hàng, kế toán, chăm sóc khách hàng và tệp nhập liệu. Cần biết chủ sở hữu, ý nghĩa từng trường và độ trễ dữ liệu.
2. **Tích hợp và kiểm tra:** Thu thập, chuẩn hóa mã, xử lý bản ghi trùng, dữ liệu thiếu, múi giờ, trạng thái đơn và lịch cập nhật. Đây thường là các bước ETL/ELT.
3. **Lưu trữ và mô hình dữ liệu:** Tổ chức dữ liệu theo cấp độ chi tiết thích hợp, liên kết bảng sự kiện với bảng danh mục/thời gian để lọc và tổng hợp chính xác.
4. **Lớp ngữ nghĩa và KPI:** Thống nhất công thức, mẫu số, điều kiện lọc, đơn vị tiền tệ, cách xử lý hoàn trả và phạm vi áp dụng. Ví dụ “doanh thu” phải có cùng ý nghĩa giữa nhóm bán hàng và tài chính, hoặc được đặt tên khác rõ ràng nếu nghiệp vụ khác nhau.
5. **Sản phẩm và phân phối:** Cung cấp báo cáo, dashboard, môi trường phân tích hoặc cảnh báo đúng vai trò người dùng.
6. **Quản trị và vận hành:** Phân quyền, bảo mật, giám sát lịch làm mới, kiểm thử số liệu, lưu dấu thay đổi, xử lý sự cố và quy định ai phê duyệt định nghĩa chỉ số.

Một hệ thống BI có thể bắt đầu quy mô nhỏ với Excel và quy trình kiểm tra rõ ràng; khi nhiều nguồn dữ liệu và người dùng hơn, tổ chức có thể dùng kho dữ liệu, Power BI, Tableau hoặc Looker. Giá trị cốt lõi nằm ở **tính nhất quán, độ tin cậy và khả năng duy trì**, không nằm ở tên công cụ.

## 6. So sánh bốn khái niệm

| Tiêu chí | Báo cáo | Phân tích | Dashboard | Hệ thống BI |
|---|---|---|---|---|
| Mục đích chính | Ghi nhận, đối soát, tổng kết | Giải thích, kiểm tra giả thuyết, hỗ trợ lựa chọn | Theo dõi nhanh và phát hiện bất thường | Cung cấp dữ liệu và thông tin nhất quán, bền vững |
| Câu hỏi điển hình | “Kết quả kỳ này là bao nhiêu?” | “Vì sao thay đổi và tác động thế nào?” | “Chỉ số nào đang lệch mục tiêu?” | “Mọi bộ phận lấy số liệu chuẩn từ đâu?” |
| Đầu ra thường gặp | Bảng chi tiết, tệp định kỳ | Kết luận, bằng chứng, khuyến nghị | Giao diện KPI, xu hướng, bộ lọc | Dữ liệu, mô hình, quy trình và các sản phẩm BI |
| Nhịp sử dụng | Theo kỳ hoặc yêu cầu | Theo vấn đề cần giải quyết | Liên tục hoặc định kỳ | Vận hành xuyên suốt |
| Người dùng chính | Kế toán, vận hành, quản lý | Chuyên viên phân tích, người ra quyết định | Quản lý, nhóm điều hành | Nhiều bộ phận, nhóm dữ liệu và quản trị |
| Cách đánh giá | Đúng số, đủ phạm vi, chốt kỳ rõ | Lập luận hợp lý, kiểm chứng được, giúp hành động | Dễ hiểu, kịp thời, thấy được ngoại lệ | Đáng tin cậy, có quản trị, mở rộng và vận hành ổn định |

**Lưu ý:** Đây là khác biệt về **vai trò chủ đạo**, không phải những ranh giới tuyệt đối. Một sản phẩm có thể thực hiện nhiều vai trò; đừng quyết định chỉ dựa vào số biểu đồ, khả năng tương tác hoặc phần mềm sử dụng.

## 7. Ví dụ xuyên suốt: doanh thu và lãi gộp của một doanh nghiệp bán lẻ

Xét một **bộ dữ liệu giả định để học**, không phải dữ liệu của doanh nghiệp thực tế. Doanh nghiệp bán hàng qua website, sàn thương mại điện tử và cửa hàng. Dữ liệu đã chốt cho **tháng 11/2026**.

Quy ước trong ví dụ:

- **Đơn hợp lệ:** Đơn đã giao thành công, không bị hủy hoặc hoàn toàn bộ; mỗi đơn chỉ được tính một lần.
- **Doanh thu thuần:** Giá trị hàng hóa sau chiết khấu và điều chỉnh hoàn trả, **không bao gồm VAT và phí vận chuyển**.
- **Giá vốn:** Giá vốn hàng bán tương ứng với doanh thu thuần đã ghi nhận.
- **Lãi gộp = Doanh thu thuần − Giá vốn.**
- **Tỷ suất lãi gộp = Lãi gộp / Doanh thu thuần × 100%.** Chỉ số này chưa trừ chi phí quảng cáo, phí sàn và chi phí vận hành.
- **Giá trị đơn hàng trung bình (AOV) = Doanh thu thuần / Số đơn hợp lệ.**
- Đơn vị tiền trong bảng là **triệu đồng (VND)**.

| Kênh | Đơn hợp lệ | Doanh thu thuần | Giá vốn | Lãi gộp | Tỷ suất lãi gộp |
|---|---:|---:|---:|---:|---:|
| Website | 800 | 480 | 336 | 144 | 30,00% |
| Sàn TMĐT | 1.200 | 600 | 450 | 150 | 25,00% |
| Cửa hàng | 500 | 350 | 210 | 140 | 40,00% |
| **Tổng** | **2.500** | **1.430** | **996** | **434** | **30,35%** |

Kiểm tra phép tính tổng:

~~~text
Doanh thu thuần = 480 + 600 + 350 = 1.430 triệu đồng
Giá vốn         = 336 + 450 + 210 =   996 triệu đồng
Lãi gộp         = 1.430 - 996      =   434 triệu đồng
Tỷ suất lãi gộp = 434 / 1.430      ≈ 30,35%
AOV toàn bộ     = 1.430.000.000 / 2.500 = 572.000 đồng/đơn
~~~

**Điểm dễ sai:** Không tính tỷ suất lãi gộp toàn bộ bằng trung bình cộng đơn giản của 30%, 25% và 40%. Phải lấy **tổng lãi gộp chia tổng doanh thu thuần**, bởi doanh thu các kênh khác nhau. Tương tự, AOV toàn bộ phải tính trên tổng doanh thu và tổng số đơn.

### 7.1. Nếu yêu cầu là báo cáo

Phòng tài chính cần bảng tổng kết tháng 11 với tổng số đơn, doanh thu thuần, giá vốn, lãi gộp và số liệu theo từng kênh. Bảng trên, đi kèm định nghĩa chỉ số, nguồn và thời điểm chốt số, là **báo cáo doanh thu và lãi gộp theo kênh**.

Nếu doanh thu thuần toàn doanh nghiệp tháng 10 là **1.350 triệu đồng**, báo cáo có thể thêm:

~~~text
Tăng trưởng doanh thu tháng 11 so với tháng 10
= (1.430 - 1.350) / 1.350 × 100%
≈ 5,93%
~~~

Không thể tự suy ra tốc độ tăng **số đơn** hay **lãi gộp** so với tháng 10, vì ví dụ chưa cung cấp các chỉ số tháng 10 tương ứng.

### 7.2. Nếu yêu cầu là phân tích

Giám đốc hỏi: “Sàn TMĐT mang về nhiều đơn nhất nhưng có thực sự hiệu quả?”

Những nhận xét **có thể tính được** từ bảng:

- Sàn TMĐT chiếm **1.200/2.500 = 48,00% số đơn**.
- Sàn TMĐT chiếm **600/1.430 ≈ 41,96% doanh thu thuần**.
- Sàn TMĐT đóng góp **150/434 ≈ 34,56% lãi gộp**.
- AOV sàn TMĐT là **600 triệu / 1.200 = 500.000 đồng/đơn**, thấp hơn mức chung **572.000 đồng/đơn**.
- Tỷ suất lãi gộp của sàn **25%**, thấp hơn website **30%** và cửa hàng **40%**.

**Diễn giải hợp lệ:** Sàn tạo gần một nửa số đơn nhưng tỷ trọng lãi gộp thấp hơn tỷ trọng số đơn. **Chưa thể kết luận** sàn kém hiệu quả về lợi nhuận ròng, vì chưa có chi phí marketing, phí nền tảng, vận chuyển, phục vụ đơn và chi phí vận hành theo kênh.

**Bước phân tích tiếp:** Xem cơ cấu mặt hàng, mức giảm giá, giá vốn, hoàn trả và chi phí theo kênh; sau đó so sánh các nhóm hàng tương đồng để tránh quy sai khác biệt về cơ cấu sản phẩm thành tác động của kênh.

### 7.3. Nếu yêu cầu là dashboard

Trưởng bộ phận muốn theo dõi hiệu quả bán hàng mỗi sáng. Một dashboard phù hợp có thể có:

| Khu vực giao diện | Nội dung cần xem | Câu hỏi để hành động |
|---|---|---|
| Thẻ KPI | Doanh thu thuần, số đơn, AOV, tỷ suất lãi gộp | Có đạt kế hoạch ngày/tháng không? |
| Biểu đồ đường | Doanh thu theo ngày và so với kỳ tham chiếu | Xu hướng đang cải thiện hay suy giảm? |
| Biểu đồ theo kênh | Doanh thu, lãi gộp và tỷ suất lãi gộp | Kênh nào cần điều tra? |
| Bộ lọc và chi tiết | Ngày, kênh, nhóm hàng; xem giao dịch khi cần | Phạm vi nào gây ra biến động? |
| Chú thích vận hành | Lần làm mới gần nhất, kỳ đã chốt, ngoại lệ dữ liệu | Số liệu đã đủ mới và đáng tin chưa? |

Nếu dữ liệu nguồn được xác nhận mỗi ngày vào 06:00, dashboard nên ghi rõ **“Cập nhật đến 06:00, giờ Việt Nam”** và chỉ thiết lập cảnh báo phù hợp với nhịp cập nhật đó. Ngưỡng cảnh báo phải đến từ mục tiêu kinh doanh hoặc mức biến động có ý nghĩa; không tự đặt màu đỏ/xanh mà thiếu cơ sở.

### 7.4. Nếu yêu cầu là hệ thống BI

Doanh nghiệp muốn trưởng kênh, tài chính và ban giám đốc không phải tự ghép ba tệp Excel rồi tranh luận về ba con số doanh thu khác nhau. Khi đó cần một hệ thống BI có:

- Tích hợp dữ liệu đơn hàng của website, sàn và cửa hàng, cùng bảng giá vốn.
- Quy tắc rõ cho đơn hợp lệ, trả hàng, giảm giá, VAT và ngày ghi nhận.
- Mô hình dữ liệu theo **dòng hàng trong đơn** và các chiều thời gian, sản phẩm, kênh; tổng số đơn dùng **đếm mã đơn duy nhất** để tránh nhân số đơn khi nối với nhiều dòng hàng.
- Định nghĩa KPI dùng chung, có chủ sở hữu và lịch sử thay đổi.
- Lịch làm mới, kiểm tra tổng đối soát với hệ thống nguồn, phân quyền theo vai trò và quy trình xử lý lỗi.
- Báo cáo tháng cho tài chính, dashboard hằng ngày cho quản lý và dữ liệu đủ chi tiết cho chuyên viên phân tích.

Như vậy, ba sản phẩm báo cáo, phân tích và dashboard có thể dựa vào **cùng lớp dữ liệu chuẩn**; hệ thống BI là cơ chế làm cho sự phối hợp đó hoạt động ổn định.

## 8. Chọn hình thức đúng với nhu cầu

Trước khi mở Excel, Power BI, Tableau hay Looker, hãy hỏi:

1. **Ai quyết định, quyết định gì?** Ví dụ giám đốc vùng cần điều chuyển tồn kho, còn kế toán cần chốt số cuối tháng.
2. **Cần trả lời câu hỏi nào?** Ghi nhận kết quả, tìm nguyên nhân, theo dõi ngưỡng hay thiết lập nguồn dữ liệu dùng chung?
3. **Cần chi tiết đến đâu?** Một tổng số toàn công ty, số theo kênh hay từng dòng đơn hàng?
4. **Dữ liệu phải mới đến mức nào?** Theo tháng, ngày, giờ hay gần thời gian thực? Nhịp cập nhật phải dựa vào nghiệp vụ và khả năng của nguồn.
5. **Làm sao xác nhận đúng?** Định nghĩa KPI, kiểm tra tổng, người duyệt và kỳ khóa sổ là gì?
6. **Người dùng sẽ hành động thế nào?** Xem dashboard rồi mở danh sách đơn, nhận báo cáo để duyệt, hay chạy phân tích để quyết định thử nghiệm?

| Nhu cầu cụ thể | Sản phẩm/hoạt động ưu tiên | Lý do |
|---|---|---|
| Cuối tháng gửi số liệu doanh thu đã chốt | Báo cáo định kỳ | Cần đầy đủ, nhất quán và lưu vết kỳ |
| Lý giải vì sao một kênh giảm lãi gộp | Phân tích chuyên đề | Cần giả thuyết, phân rã và kiểm chứng |
| Mỗi sáng theo dõi KPI so với kế hoạch | Dashboard | Cần nhận diện tín hiệu và đi sâu nhanh |
| Nhiều phòng ban cùng dùng một công thức doanh thu | Hệ thống BI và mô hình KPI chung | Cần tích hợp, quản trị và vận hành dữ liệu |

**Lựa chọn công cụ:** Excel thuận tiện để tổng hợp và phân tích nhanh, Power BI, Tableau và Looker đều có thể dùng để trực quan hóa và phân phối thông tin. Các công cụ có những cách tổ chức mô hình, quyền truy cập và làm mới khác nhau; lựa chọn phải theo quy mô dữ liệu, kỹ năng đội ngũ, chi phí và cách vận hành. **Không nên gọi một sản phẩm là “hệ thống BI hoàn chỉnh” chỉ vì nó có biểu đồ tương tác.**

## 9. Những nhầm lẫn cần tránh

### “Có nhiều biểu đồ tức là dashboard”

Một báo cáo tháng có nhiều biểu đồ vẫn có thể là **báo cáo**, nếu mục tiêu chủ yếu là tổng kết một kỳ và lưu vết. Dashboard được thiết kế cho việc **theo dõi lặp lại**, nhận biết thay đổi và điều hướng hành động.

### “Dashboard tự giải thích nguyên nhân”

Dashboard có thể cho thấy kênh nào thay đổi, nhưng phân tích nguyên nhân cần dữ liệu phù hợp, giả thuyết và phép kiểm tra. Tính năng **drill-down** giúp tìm vị trí biến động; không tự chứng minh nguyên nhân.

### “Mọi người đều hiểu doanh thu giống nhau”

“Doanh thu” có thể là tổng giá trị đặt hàng, giá trị giao thành công, doanh thu sau hoàn trả hoặc doanh thu kế toán. Nếu không ghi rõ công thức, ngày ghi nhận và phạm vi lọc, hai biểu đồ cùng nhãn “doanh thu” có thể khác nhau mà vẫn tính đúng theo quy ước riêng.

### “Tổng hợp luôn đúng sau khi nối bảng”

Nếu một đơn có ba dòng hàng, nối bảng đơn hàng với bảng dòng hàng có thể khiến đơn đó xuất hiện ba lần. Cộng doanh thu ở cấp đơn hoặc đếm số đơn trên kết quả nối mà không kiểm soát cấp độ dữ liệu sẽ gây **đếm trùng**. Cần xác định **grain** (mỗi dòng đại diện cho sự kiện gì) và dùng phép tổng hợp đúng.

### “Dữ liệu càng thời gian thực càng tốt”

Một dashboard cập nhật từng phút nhưng dữ liệu giá vốn chỉ chốt cuối ngày có thể khiến tỷ suất lãi gộp tạm thời gây hiểu lầm. Người thiết kế phải chỉ rõ **độ mới của từng nguồn**, trạng thái chưa hoàn tất và thời điểm hợp lệ để ra quyết định.

### “Cài công cụ xong là có hệ thống BI”

Thiếu định nghĩa chỉ số, đối soát, phân quyền, chủ sở hữu và xử lý lỗi thì phần mềm vẫn có thể tạo ra nhiều phiên bản sự thật. Hệ thống BI cần cả **quy trình và trách nhiệm vận hành**.

## 10. Bài tập tự kiểm tra

**Tình huống A.** Mỗi thứ Hai, phòng vận hành xuất danh sách đơn giao trễ, có mã đơn, số ngày trễ và người phụ trách. Sản phẩm nào phù hợp nhất?

**Tình huống B.** Trưởng kinh doanh muốn mở một trang mỗi sáng để biết doanh thu theo ngày có thấp hơn mục tiêu và kênh nào đang cảnh báo.

**Tình huống C.** Sau khi nhận thấy doanh thu giảm, chuyên viên so sánh nhóm khách hàng, tỷ lệ chuyển đổi, biến động giá và chiến dịch trong các tuần để đánh giá nhiều giả thuyết.

**Tình huống D.** Ba phòng ban có công thức “khách hàng hoạt động” khác nhau. Công ty muốn tích hợp nguồn và thống nhất định nghĩa, quyền truy cập, lịch cập nhật.

**Tình huống E.** Từ bảng ví dụ tháng 11, một người lấy trung bình cộng ba tỷ suất lãi gộp theo kênh để công bố tỷ suất lãi gộp toàn công ty. Cách đó đúng hay sai? Giá trị đúng là bao nhiêu?

### Đáp án và giải thích

- **A — Báo cáo:** Cần danh sách chi tiết theo nhịp tuần để phân công và đối soát. Có thể gắn báo cáo vào dashboard nếu cần theo dõi số lượng đơn trễ.
- **B — Dashboard:** Cần quan sát lặp lại, so sánh với mục tiêu và phát hiện ngoại lệ.
- **C — Phân tích:** Có quá trình phân rã vấn đề và kiểm tra giả thuyết; không nên khẳng định quan hệ nhân quả khi chưa có thiết kế kiểm chứng phù hợp.
- **D — Hệ thống BI:** Vấn đề nằm ở quy tắc và cách tổ chức dữ liệu dùng chung, không chỉ ở một sản phẩm trực quan.
- **E — Sai:** Tỷ suất đúng là **434 / 1.430 × 100% ≈ 30,35%**. Trung bình cộng 30%, 25% và 40% bỏ qua quy mô doanh thu khác nhau giữa các kênh.

## Ghi nhớ để vận dụng

**Báo cáo** giúp thống nhất kết quả đã ghi nhận; **phân tích** giúp hiểu vấn đề và đánh giá phương án; **dashboard** giúp theo dõi tín hiệu thường xuyên; **hệ thống BI** bảo đảm dữ liệu, chỉ số và các sản phẩm đó được xây dựng, cập nhật, bảo vệ và sử dụng đáng tin cậy.

Khi bắt đầu công việc BI, hãy đi từ **quyết định kinh doanh cần hỗ trợ → câu hỏi → định nghĩa chỉ số và dữ liệu → sản phẩm phù hợp → quy trình kiểm tra, cập nhật và sử dụng**. Trình tự này quan trọng hơn việc chọn biểu đồ hay phần mềm trước.
