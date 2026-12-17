# Vai trò của Business Intelligence trong quyết định kinh doanh

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Business Intelligence (BI) giúp nhà quản lý chuyển dữ liệu thành quyết định như thế nào.
2. Phân biệt việc xem báo cáo, tìm nguyên nhân và quyết định hành động; nhận biết giới hạn của bằng chứng từ BI.
3. Chọn chỉ số, mức chi tiết, nhịp cập nhật và hình thức báo cáo phù hợp với từng cấp quyết định.
4. Phân tích một tình huống kinh doanh bằng KPI có định nghĩa rõ ràng, từ đó đề xuất hành động và cách theo dõi kết quả.

## 1. BI là gì và tạo ra giá trị ở đâu?

**Business Intelligence (BI)** là tập hợp quy trình, mô hình dữ liệu, chỉ số, báo cáo và công cụ giúp tổ chức theo dõi hoạt động, hiểu điều gì đang xảy ra, phát hiện vấn đề hoặc cơ hội và lựa chọn hành động dựa trên bằng chứng. Trong phạm vi học phần **BUSINESS_INTELLIGENCE**, công việc này bao gồm chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

Ví dụ, một giám đốc bán hàng hỏi: *"Doanh thu tháng này tăng, vì sao lợi nhuận vẫn giảm?"* Một trang biểu đồ doanh thu đơn thuần chỉ xác nhận doanh thu tăng. Hệ thống BI hữu ích cần kết nối doanh thu với giá vốn, giảm giá, sản phẩm, khu vực và thời gian, rồi chỉ ra nhóm nào đang kéo biên lợi nhuận xuống. Kết luận đó giúp người phụ trách quyết định **kiểm tra chính sách giá, cơ cấu hàng bán hoặc chi phí**, thay vì thưởng cho tăng trưởng doanh thu một cách máy móc.

Giá trị của BI nằm trong một vòng lặp có thể kiểm chứng:

```mermaid
flowchart LR
    A["Câu hỏi kinh doanh"] --> B["Dữ liệu từ các hệ thống"]
    B --> C["Làm sạch, mô hình hóa, định nghĩa KPI"]
    C --> D["Báo cáo và phân tích"]
    D --> E["Quyết định và hành động"]
    E --> F["Đo kết quả sau hành động"]
    F --> A
```

**Một báo cáo không tự tạo ra quyết định tốt.** BI chỉ có giá trị khi người sử dụng biết chỉ số phản ánh điều gì, dữ liệu đáng tin đến đâu, ai chịu trách nhiệm hành động và khi nào sẽ đánh giá lại quyết định.

## 2. BI hỗ trợ những cấp quyết định nào?

| Cấp quyết định | Câu hỏi điển hình | Thông tin BI cần cung cấp | Người sử dụng / nhịp xem |
|---|---|---|---|
| **Chiến lược** | Nên mở rộng sang thị trường nào? Danh mục nào tạo lợi nhuận bền vững? | Xu hướng nhiều kỳ, doanh thu và lợi nhuận theo phân khúc, tăng trưởng, độ tập trung khách hàng, rủi ro | Ban lãnh đạo; thường theo tháng/quý |
| **Chiến thuật** | Nên phân bổ ngân sách marketing hoặc hàng tồn cho kênh nào trong kỳ tới? | Hiệu quả theo kênh/sản phẩm, so sánh kế hoạch với thực tế, tỷ lệ chuyển đổi, tồn kho, biên lợi nhuận | Trưởng bộ phận; thường theo tuần/tháng |
| **Vận hành** | Đơn nào quá hạn? Cửa hàng nào cần bổ sung hàng hôm nay? | Số đơn chậm, tồn kho dưới ngưỡng, ngoại lệ theo cửa hàng hoặc ca làm, dữ liệu đủ mới để xử lý | Nhân sự vận hành; thường hằng ngày hoặc gần thời gian thực nếu cần |

**Độ chi tiết và độ mới phải phục vụ quyết định.** Kế hoạch mở thị trường thường cần số liệu nhiều kỳ và so sánh đáng tin cậy, không nhất thiết làm mới từng phút. Ngược lại, cảnh báo hết hàng phải đủ gần thời điểm thực tế; báo cáo cuối tháng có thể đã quá muộn.

BI còn giúp giải quyết bốn nhu cầu thường gặp:

- **Có cùng một bức tranh:** các phòng ban dùng thống nhất kỳ báo cáo, phạm vi doanh thu và công thức KPI, tránh họp chỉ để tranh luận vì sao mỗi bảng có một số.
- **Theo dõi mục tiêu:** đối chiếu thực tế với kế hoạch, cùng một đơn vị và cùng khoảng thời gian.
- **Khoanh vùng bất thường:** đi từ kết quả tổng hợp xuống khu vực, cửa hàng, sản phẩm hoặc nhóm khách hàng để đặt giả thuyết có thể kiểm tra.
- **Đánh giá hành động:** sau khi điều chỉnh giá, quy trình hoặc phân bổ nguồn lực, tiếp tục theo dõi chỉ số và tác dụng phụ thay vì dừng ở bước công bố báo cáo.

## 3. Từ câu hỏi kinh doanh đến quyết định có thể thực thi

Một quy trình BI thực tế thường gồm sáu bước liên kết với nhau.

### Bước 1 — Chốt câu hỏi và chủ sở hữu quyết định

Thay vì yêu cầu *"làm dashboard bán hàng"*, hãy viết rõ: *"Trong tháng 11, cửa hàng nào không đạt mục tiêu doanh thu, cửa hàng nào có biên lợi nhuận thấp bất thường và trưởng vùng cần kiểm tra điều gì trước ngày 10/12?"* Cần biết **ai sẽ ra quyết định**, **họ có thể thay đổi điều gì**, **thời hạn hành động** và **tín hiệu nào cho thấy hành động thành công**.

### Bước 2 — Xác định nguồn dữ liệu và mức hạt

Dữ liệu có thể đến từ POS/ERP, CRM, nền tảng quảng cáo, tệp Excel hoặc kho dữ liệu. *Mức hạt* (grain) chỉ một dòng dữ liệu đại diện cho điều gì: một dòng hàng trong đơn, một đơn hàng hay một cửa hàng trong một ngày. Đặt mức hạt sai dễ làm nhân đôi doanh thu khi nối bảng đơn hàng với bảng nhiều dòng sản phẩm hoặc nhiều lần hoàn tiền.

Ví dụ, muốn tính tỷ lệ đơn hoàn phải nhận diện **một đơn duy nhất**, trạng thái hoàn và cách quy kỳ. Không thể lấy số dòng hàng bị hoàn chia cho số đơn hàng rồi gọi đó là tỷ lệ đơn hoàn.

### Bước 3 — Thống nhất từ điển chỉ số

Mỗi KPI cần có tên, công thức, đơn vị, phạm vi, mốc thời gian, chủ sở hữu định nghĩa và quy tắc xử lý dữ liệu thiếu hoặc bị điều chỉnh. Các định nghĩa mẫu dưới đây phải được tổ chức xác nhận theo nghiệp vụ thực tế:

| KPI | Công thức gợi ý | Điều phải làm rõ |
|---|---|---|
| Doanh thu thuần | Tổng giá trị bán hàng được ghi nhận − giảm giá − giá trị hoàn trả | Có tính VAT, phí vận chuyển, đơn hủy và doanh thu chưa hoàn tất không? |
| Lợi nhuận gộp | Doanh thu thuần − giá vốn tương ứng | Giá vốn được ghi nhận ở thời điểm nào? Đã tính vận chuyển, marketing chưa? |
| Biên lợi nhuận gộp | Lợi nhuận gộp / doanh thu thuần × 100% | Không phải biên lợi nhuận ròng; không lấy trung bình giản đơn tỷ lệ của các cửa hàng |
| Tỷ lệ đơn hoàn | Số đơn được xác nhận hoàn / số đơn thuộc cùng tập đơn xét × 100% | Hoàn một phần tính thế nào? Chốt trạng thái vào ngày nào? |
| Mức hoàn thành kế hoạch | Thực tế / kế hoạch × 100% | Thực tế và kế hoạch phải cùng kỳ, cùng phạm vi và cùng đơn vị |

Từ điển chỉ số là nền tảng để số trên bảng tính Excel, mô hình Power BI, Tableau hay Looker cùng mang một ý nghĩa.

### Bước 4 — Kiểm tra và mô hình hóa dữ liệu

Trước khi hiển thị, kiểm tra khóa trùng, dòng thiếu, kiểu ngày và tiền tệ, dấu âm cho hoàn trả, phạm vi thời gian, quan hệ giữa các bảng và tổng đối soát với hệ thống nguồn. Với báo cáo lớn, có thể tổ chức mô hình theo bảng giao dịch (fact) và các bảng mô tả như thời gian, cửa hàng, sản phẩm (dimension), để người dùng lọc theo cùng một cấu trúc.

**Dữ liệu có vẻ đầy đủ không đồng nghĩa đã đúng.** Ví dụ, số đơn có thể khớp nhưng bị gán sai cửa hàng; khi đó tổng toàn công ty vẫn đúng, còn quyết định cấp cửa hàng lại sai.

### Bước 5 — Trình bày phát hiện theo ngữ cảnh

Một bảng điều khiển tốt thể hiện mục tiêu, thực tế, chênh lệch, xu hướng, khả năng lọc và thời điểm cập nhật. Đặt biểu đồ theo câu hỏi người sử dụng cần trả lời; dùng nhãn đơn vị, kỳ báo cáo và chú thích cho số liệu chưa chốt. Với tình huống cần hành động, hãy cho thấy **vấn đề nằm ở đâu**, **mức độ nghiêm trọng** và **có thể mở sâu đến dữ liệu hỗ trợ**.

### Bước 6 — Ghi quyết định và kiểm tra tác động

Chốt rõ: quyết định gì, ai phụ trách, giả thuyết đang kiểm tra, hạn thực hiện và KPI sẽ theo dõi sau hành động. Nếu triển khai thử tại vài cửa hàng, cần chú ý mùa vụ, khác biệt nhóm khách hàng và các thay đổi diễn ra đồng thời trước khi quy kết kết quả chỉ do một biện pháp.

## 4. Tình huống minh họa: doanh thu lớn chưa chắc là hiệu quả cao

Giả sử một doanh nghiệp bán lẻ có ba cửa hàng A, B, C. Bảng sau là **dữ liệu giả định dùng để học**, tính cho đơn phát sinh trong **tháng 11/2026**; tình trạng hoàn đơn được chốt đến ngày **07/12/2026**. Doanh thu thuần đã trừ giảm giá và hoàn trả; giá vốn chỉ tính cho doanh thu được ghi nhận, chưa gồm chi phí bán hàng và quản lý. Mọi số tiền đều tính bằng **triệu đồng**.

| Cửa hàng | Kế hoạch doanh thu | Doanh thu thuần | Giá vốn | Số đơn phát sinh | Số đơn hoàn |
|---|---:|---:|---:|---:|---:|
| A | 190 | 180 | 126 | 450 | 9 |
| B | 250 | 240 | 192 | 600 | 36 |
| C | 200 | 210 | 126 | 500 | 10 |
| **Tổng** | **640** | **630** | **444** | **1.550** | **55** |

Áp dụng từ điển KPI:

| Cửa hàng | Hoàn thành kế hoạch | Lợi nhuận gộp (triệu đồng) | Biên lợi nhuận gộp | Tỷ lệ đơn hoàn |
|---|---:|---:|---:|---:|
| A | 94,74% | 54 | 30,00% | 2,00% |
| B | 96,00% | 48 | 20,00% | 6,00% |
| C | 105,00% | 84 | 40,00% | 2,00% |
| **Tổng** | **98,44%** | **186** | **29,52%** | **3,55%** |

Các phép tính cần kiểm chứng:

```text
Lợi nhuận gộp B        = 240 - 192 = 48 (triệu đồng)
Biên lợi nhuận gộp B  = 48 / 240 x 100% = 20,00%
Tỷ lệ đơn hoàn B      = 36 / 600 x 100% = 6,00%
Mức hoàn thành tổng   = 630 / 640 x 100% = 98,44%
Biên lợi nhuận tổng   = (630 - 444) / 630 x 100% = 29,52%
Tỷ lệ hoàn đơn tổng   = 55 / 1.550 x 100% = 3,55%
```

Lưu ý: biên lợi nhuận tổng phải tính từ **tổng lợi nhuận / tổng doanh thu**, không lấy trung bình của 30%, 20% và 40%. Tương tự, tỷ lệ hoàn tổng được tính bằng tổng số đơn hoàn chia tổng số đơn, không lấy trung bình ba tỷ lệ cửa hàng.

### Đọc kết quả để đề xuất quyết định

Nếu chỉ nhìn doanh thu, B đứng đầu với 240 triệu đồng. Tuy nhiên, B có **biên lợi nhuận gộp thấp nhất (20%)** và **tỷ lệ đơn hoàn cao nhất (6%)**. C có doanh thu thấp hơn B nhưng tạo **84 triệu đồng lợi nhuận gộp**, vượt B **36 triệu đồng**. Toàn hệ thống thiếu **10 triệu đồng** so với mục tiêu doanh thu, tương đương khoảng **1,56%** kế hoạch.

Một kết luận BI phù hợp là: *"Ưu tiên rà soát cấu trúc giá vốn và nguyên nhân đơn hoàn tại B; theo dõi đồng thời doanh thu thuần, lợi nhuận gộp và trải nghiệm khách hàng trước khi tăng ngân sách bán hàng cho B."* Đây là **ưu tiên điều tra dựa trên bằng chứng**, chưa phải khẳng định rằng chính sách giảm giá hoặc chất lượng giao hàng đã gây ra vấn đề.

Để kiểm tra giả thuyết, phân tích viên có thể mở sâu B theo nhóm sản phẩm, kênh bán, chương trình khuyến mại, nhà cung cấp và lý do hoàn đơn. Cần so sánh cùng kỳ trước đó, quy mô đơn hàng và khác biệt cơ cấu sản phẩm. Nếu điều chỉnh cách bán một nhóm sản phẩm, người quản lý phải ghi ngày triển khai và theo dõi cả biên lợi nhuận lẫn lượng đơn sau thay đổi.

Ví dụ về một **biên bản quyết định**:

| Thành phần | Nội dung mẫu |
|---|---|
| Vấn đề | Cửa hàng B có biên lợi nhuận gộp 20% và tỷ lệ đơn hoàn 6% trong tập dữ liệu minh họa |
| Giả thuyết cần kiểm tra | Một số nhóm sản phẩm hoặc kênh bán có giá vốn/hoàn đơn cao |
| Hành động tiếp theo | Trưởng vùng cùng vận hành và tài chính đối chiếu dữ liệu chi tiết của B, chọn nguyên nhân có bằng chứng để xử lý |
| Thời hạn rà soát | Trong kỳ họp vận hành kế tiếp; ghi lại ngày thay đổi nếu có |
| Đánh giá sau hành động | So sánh biên lợi nhuận gộp, tỷ lệ hoàn và số đơn theo cùng quy tắc chốt dữ liệu; theo dõi tác động phụ lên doanh thu |

BI giúp chỉ ra **chỗ nên đặt câu hỏi và hành động**, còn chất lượng quyết định phụ thuộc vào việc kiểm tra nguyên nhân và đánh giá kết quả.

## 5. Báo cáo, dashboard và phân tích: dùng đúng mục đích

Các hình thức phân phối thông tin không thay thế nhau hoàn toàn:

| Hình thức | Phù hợp khi | Điều cần lưu ý |
|---|---|---|
| **Bảng tính/báo cáo định kỳ** | Cần đối soát chi tiết, tổng hợp kỳ cố định, phân tích ad hoc với phạm vi nhỏ | Quản lý phiên bản, công thức, quyền sửa và dấu thời gian |
| **Dashboard KPI** | Cần nhìn nhanh hiệu quả so với mục tiêu và nhận biết ngoại lệ | Ưu tiên chỉ số có hành động đi kèm, tránh quá nhiều biểu đồ không gắn câu hỏi |
| **Phân tích đào sâu** | Cần tìm nhóm dữ liệu làm phát sinh chênh lệch hoặc kiểm tra giả thuyết | Kết quả phân nhóm thể hiện tương quan; chưa tự chứng minh quan hệ nhân quả |
| **Cảnh báo vận hành** | Cần phản ứng trước ngưỡng tồn kho, đơn trễ, sai lệch đáng kể | Xác nhận độ mới và chất lượng dữ liệu để tránh cảnh báo giả |

**Excel** thích hợp cho đối soát, nguyên mẫu chỉ số và báo cáo quy mô vừa; **Power BI, Tableau và Looker** hỗ trợ mô hình chỉ số, lọc tương tác, chia sẻ và cập nhật báo cáo theo hạ tầng cụ thể. Việc chọn phần mềm phụ thuộc số nguồn dữ liệu, yêu cầu phân quyền, tần suất cập nhật, ngân sách và năng lực vận hành. **BI là cách tổ chức thông tin và quyết định; công cụ chỉ là một phần của hệ thống.**

## 6. Các điều kiện để BI thực sự đáng tin

1. **Một định nghĩa thống nhất:** doanh thu, khách hàng hoạt động, đơn hoàn phải có công thức, phạm vi và chủ sở hữu. Nếu các bộ phận cần góc nhìn khác nhau, đặt tên rõ cho từng biến thể.
2. **Số liệu đối soát được:** tổng theo dashboard có thể truy về giao dịch nguồn; quản lý thay đổi công thức và dữ liệu đến muộn; cảnh báo khi thiếu hoặc trùng dữ liệu.
3. **Độ trễ phù hợp:** ghi rõ *"Dữ liệu đến 08:00 ngày ..."* và lịch làm mới. Dashboard trông như thời gian thực nhưng cập nhật hôm qua có thể dẫn đến quyết định sai.
4. **Bảo mật theo vai trò:** chỉ cấp dữ liệu khách hàng, nhân viên và tài chính cho người có quyền cần thiết; cân nhắc tổng hợp hoặc ẩn danh trước khi chia sẻ rộng.
5. **Ngữ cảnh đầy đủ:** số tăng/giảm cần có mốc so sánh, quy mô mẫu, tính mùa vụ và thay đổi định nghĩa. Chênh lệch nhỏ trên số đơn ít có thể không đủ để đổi chính sách.
6. **Trách nhiệm sau báo cáo:** có người xem, người quyết định, lịch họp hoặc quy trình xử lý ngoại lệ và lần kiểm tra lại.

Ba sai lầm cần tránh:

- **Đánh đồng KPI với mục tiêu cuối cùng:** tăng doanh thu bằng mọi giá có thể làm giảm lợi nhuận hoặc tăng hoàn đơn.
- **Suy nguyên nhân từ sự trùng thời điểm:** giảm lợi nhuận cùng lúc chạy khuyến mại chưa đủ chứng minh khuyến mại là nguyên nhân; cần thêm dữ liệu, so sánh phù hợp hoặc thử nghiệm.
- **Càng nhiều biểu đồ càng tốt:** báo cáo dày đặc khiến người quản lý khó nhận ra việc cần làm; hãy ưu tiên các câu hỏi, chỉ số và ngoại lệ liên quan tới quyền quyết định của họ.

BI chủ yếu mạnh ở việc **mô tả** (đã xảy ra gì) và hỗ trợ **chẩn đoán** (xảy ra ở đâu, những yếu tố nào đi kèm). Dự báo và tối ưu có thể được tích hợp bằng các mô hình phân tích nâng cao, nhưng cần kiểm định riêng. Không nên trình bày một dự báo như sự thật chắc chắn hoặc một tương quan như bằng chứng nhân quả.

## 7. Tự thực hành: biến số liệu thành quyết định

Dựa trên bảng ba cửa hàng ở mục 4, hãy thực hiện ba việc trước khi xem gợi ý:

1. Viết một câu hỏi kinh doanh dành cho trưởng vùng để quyết định ưu tiên xử lý trong tuần tới. Chọn **hai hoặc ba KPI** hỗ trợ trực tiếp cho câu hỏi.
2. Giải thích vì sao chỉ xếp hạng cửa hàng theo doanh thu có thể dẫn đến phân bổ nguồn lực không hợp lý. Nêu **ít nhất một dữ liệu bổ sung** cần lấy trước khi thay đổi chính sách tại B.
3. Phác thảo một dashboard một trang: khu vực chỉ số tổng, phần so sánh cửa hàng, khả năng lọc và thông tin về thời điểm cập nhật. Ghi rõ ai là người ra quyết định và sẽ xem dashboard vào lúc nào.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Một câu hỏi tốt: *"B có cần ưu tiên kiểm tra hiệu quả kinh doanh dù doanh thu cao nhất không?"* Các KPI có thể gồm biên lợi nhuận gộp, tỷ lệ đơn hoàn và doanh thu so với kế hoạch.
- Chỉ xếp doanh thu sẽ bỏ qua B có biên lợi nhuận thấp và nhiều đơn hoàn. Có thể cần chi tiết giá vốn theo sản phẩm, lý do hoàn đơn, giá trị đơn trung bình và dữ liệu cùng kỳ để tìm nguyên nhân.
- Dashboard có thể gồm: doanh thu thuần 630/640 triệu đồng, lợi nhuận gộp 186 triệu đồng, biên gộp 29,52%; biểu đồ so sánh từng cửa hàng; bảng ngoại lệ đánh dấu B; bộ lọc thời gian/cửa hàng/nhóm sản phẩm; dòng *"Đơn tháng 11/2026; hoàn đơn chốt đến 07/12/2026"*. Trưởng vùng xem trong cuộc họp vận hành định kỳ và ghi hành động để đánh giá lại ở kỳ kế tiếp.

</details>

## Ghi nhớ

Vai trò quan trọng nhất của BI là xây dựng **chuỗi bằng chứng có thể truy vết từ dữ liệu đến hành động và kết quả**. Muốn làm được điều đó, cần bắt đầu từ câu hỏi quyết định, thống nhất KPI, xây dựng mô hình dữ liệu đúng mức hạt, kiểm tra chất lượng, trình bày có ngữ cảnh và theo dõi tác động sau khi hành động. Chỉ khi các khâu này nối với nhau, một bảng Excel hay dashboard Power BI, Tableau, Looker mới thực sự hỗ trợ ra quyết định kinh doanh.
