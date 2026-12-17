# Diễn giải kết quả thành nhận định và hành động có căn cứ

## 1. Mục tiêu: biến số liệu BI thành quyết định có thể kiểm chứng

Một báo cáo Business Intelligence (BI) có thể tính chính xác **doanh thu tháng 11 tăng 7,5%** nhưng vẫn chưa trả lời được câu hỏi quan trọng: **“Chúng ta cần làm gì tiếp theo, vì sao, ai chịu trách nhiệm và làm sao biết hành động hiệu quả?”** Việc chuyển từ số liệu sang nhận định và hành động không phải là thêm vài dòng bình luận cho dashboard. Đó là quy trình phân biệt **sự kiện đã đo được**, **cách giải thích dữ liệu**, **giả thuyết nguyên nhân**, **quyết định** và **bằng chứng cần theo dõi**.

Trong module **BUSINESS_INTELLIGENCE**, các chỉ số đã được chuẩn hóa, mô hình dữ liệu, bảng tính và dashboard Excel, Power BI, Tableau hoặc Looker là nền tảng để người dùng ra quyết định. Bài thuộc chương **Phân tích kinh doanh** này tập trung vào bước sau khi đã có kết quả tính toán: làm thế nào để diễn giải trung thực, phát hiện vấn đề đáng ưu tiên và đề xuất hành động có điều kiện, thay vì khẳng định nguyên nhân chỉ từ một biểu đồ.

Sau bài học, người học có thể:

- Viết nhận định theo cấu trúc **bối cảnh → bằng chứng → ý nghĩa → giới hạn → hành động**.
- Phân biệt **quan sát**, **insight**, **giả thuyết** và **kết luận nhân quả**; không biến tương quan thành sự chắc chắn.
- Kiểm tra sự tương thích của kỳ, grain, mẫu số, nhóm khách hàng và độ mới dữ liệu trước khi so sánh.
- Dùng phân tích đóng góp, phân rã KPI, phân khúc và đối chiếu kế hoạch để xác định nơi cần điều tra.
- Lập đề xuất hành động có chủ sở hữu, thời hạn, giả định, KPI kết quả và chỉ số cảnh báo (*guardrail*).
- Tạo vòng phản hồi: thử nghiệm, đo lường, đánh giá tác động và cập nhật nhận định theo bằng chứng mới.

## 2. Năm tầng từ con số đến hành động

Các tầng sau liên quan chặt chẽ nhưng **không thay thế cho nhau**:

| Tầng | Câu hỏi | Ví dụ về cách phát biểu | Mức bằng chứng |
| --- | --- | --- | --- |
| **Dữ liệu/KPI** | Đo chính xác cái gì? | Doanh thu thuần WEB tháng 11 là 360 triệu VND, tính trên đơn hoàn tất chưa VAT | Cần định nghĩa KPI và đối soát nguồn |
| **Quan sát** (*observation*) | Thay đổi gì so với mốc nào? | WEB giảm 40 triệu VND, tương đương 10% so với tháng 10 | Kết quả so sánh mô tả |
| **Nhận định có ý nghĩa** (*insight*) | Vì sao kết quả đáng chú ý cho quyết định? | Dù số phiên WEB tăng, doanh thu WEB giảm; tỷ suất phát sinh đơn và giá trị đơn trung bình đều thấp hơn | Cần phân rã và xác minh quy tắc đo |
| **Giả thuyết** (*hypothesis*) | Điều gì **có thể** giải thích kết quả? | Có thể tỷ trọng truy cập ít sẵn sàng mua tăng, hoặc luồng thanh toán gặp vấn đề | Chưa phải kết luận nguyên nhân |
| **Hành động/kiểm chứng** | Làm gì, với ai, khi nào, đo kết quả ra sao? | Kiểm tra tracking và phễu thanh toán, phân tích theo nguồn truy cập, thử nghiệm cải tiến có đối chứng | Cần chủ sở hữu, ngưỡng đánh giá và kết quả theo dõi |

Một **nhận định có căn cứ** tối thiểu phải nêu **con số đúng**, **mốc so sánh rõ**, **vị trí xảy ra biến động** và **tác động đến mục tiêu**. Nhận định tốt thường gợi ra quyết định cần cân nhắc; tuy nhiên không phải mọi nhận định đều đủ bằng chứng để triển khai ngay một thay đổi tốn chi phí hoặc khó đảo ngược.

### 2.1. Phân biệt những câu viết dễ gây hiểu nhầm

| Phát biểu | Đánh giá |
| --- | --- |
| “Doanh thu giảm 10%.” | Chưa đủ: thiếu kênh, kỳ hiện tại, kỳ tham chiếu và phạm vi KPI |
| “Doanh thu thuần WEB tháng 11/2026 giảm 10% so với tháng 10/2026, từ 400 xuống 360 triệu VND.” | Quan sát rõ ràng, có thể kiểm tra |
| “Doanh thu giảm vì khách không thích sản phẩm.” | Khẳng định nguyên nhân quá mức nếu chưa có bằng chứng về nhu cầu và các tác nhân khác |
| “Số phiên WEB tăng 20%, tỷ suất đơn/phiên giảm từ 2,5% xuống 2,0%; cần kiểm tra nguồn truy cập và phễu mua.” | Nhận định có bằng chứng kèm bước điều tra thích hợp |
| “Chạy giảm giá 20% ngay để cứu doanh thu.” | Đề xuất thiếu đánh giá biên lợi nhuận, đối chứng, nguyên nhân và rủi ro |

**Ngôn ngữ phản ánh mức chắc chắn:** dùng “dữ liệu cho thấy” cho kết quả đã đo và đối soát; dùng “có thể”, “giả thuyết” cho nguyên nhân chưa được kiểm chứng; dùng “thử nghiệm cho thấy” khi có thiết kế đo lường phù hợp. Tránh dùng “chứng minh” cho một biểu đồ trước–sau không có kiểm soát các yếu tố khác.

## 3. Trước khi diễn giải: xác minh số liệu có so sánh được không

Một biểu đồ đẹp không bù được một KPI không nhất quán. Nên áp **cổng kiểm tra dữ liệu** trước khi soạn nhận định:

| Nhóm kiểm tra | Câu hỏi bắt buộc | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Định nghĩa KPI** | Doanh thu gộp hay thuần, gồm VAT không, tính hoàn tiền và trạng thái đơn thế nào? | Hai số khác nghĩa nhưng bị so sánh như một chỉ số |
| **Thời gian** | Cùng lịch và múi giờ không? Hai kỳ đã chốt hay là MTD/YTD? | So kỳ đang chạy với kỳ đầy đủ, tạo giảm giả |
| **Phạm vi** | Cùng tập cửa hàng, kênh, nhóm sản phẩm, khách hàng và đơn vị tiền? | Thay đổi cơ cấu được hiểu nhầm là hiệu suất |
| **Grain và khóa** | Một dòng là đơn hay dòng hàng? Join có nhân doanh thu/đơn không? | Đếm dòng thành đơn hoặc nhân tiền khi nối nhiều–nhiều |
| **Tử số/mẫu số** | Tỷ suất dùng lượt, phiên, khách hay số đơn? Có trùng định danh không? | Tỷ lệ không thể diễn giải hoặc thay đổi vì định nghĩa |
| **Độ mới và tính đầy đủ** | Có `data_as_of`, trạng thái ngày/kênh hoàn tất, đối soát nguồn? | Ngày chưa nạp bị xem là doanh thu bằng 0 |
| **Chất lượng và ngoại lệ** | Có thiếu giá trị, đơn bị hủy, hoàn tiền muộn, ngoại lệ lớn? | Nhận định bị chi phối bởi lỗi nguồn hoặc dữ liệu chưa giải thích |
| **Thay đổi công thức** | Hai kỳ dùng cùng phiên bản KPI và dimension lịch sử? | Số đổi vì logic mới, không phải vì kinh doanh |

Ví dụ, nếu doanh thu tháng 11 chỉ được tải tới hết 20/11, so với **cả tháng 10** rồi kết luận giảm 15% có thể sai. Hãy so hai giai đoạn cùng mức độ hoàn tất, hoặc ghi kết quả là **tạm tính**; nếu dữ liệu đến muộn chưa đối soát, không tự gán ngày còn thiếu bằng 0.

### 3.1. Ghi nguồn và phạm vi ngay trong nhận định

Một hồ sơ nhận định nên lưu các thành phần:

- `metric_id` và phiên bản định nghĩa; `period_current`/`period_reference` cùng bộ lọc.
- Nguồn dữ liệu hoặc semantic dataset đã được xác nhận, grain và các trường thời gian chính.
- `data_as_of`, `last_successful_refresh`, trạng thái chất lượng và người xác nhận.
- Giá trị, chênh lệch tuyệt đối, chênh lệch tương đối và cách làm tròn.
- Giới hạn phân tích: dữ liệu phân khúc nào thiếu, định nghĩa nào không so sánh được, có yếu tố mùa vụ hay biến cố nào chưa kiểm soát.

Không nhất thiết đưa tất cả metadata vào dòng tiêu đề dashboard, nhưng người đọc phải truy cập được ở phần chi tiết, chú thích hoặc hồ sơ KPI.

## 4. Tình huống xuyên suốt: doanh thu tổng tăng nhưng WEB giảm

**Dữ liệu giả định để học tập**, không phải số liệu doanh nghiệp thật. Một nhà bán lẻ có hai kênh **WEB** và **STORE**; tháng 10 và tháng 11/2026 đều đã chốt và dùng cùng định nghĩa:

- **Doanh thu thuần (net revenue):** tổng giá trị đơn hoàn tất, chưa VAT, đã trừ hoàn/giảm trừ hợp lệ theo chính sách của doanh nghiệp; đơn vị **triệu VND**.
- **Đơn hoàn tất:** mỗi `order_id` tính một lần. **Giá trị đơn trung bình (AOV)** bằng doanh thu thuần chia số đơn hoàn tất.
- **Lượt tiếp cận:** WEB đếm **phiên website đủ điều kiện**; STORE đếm **lượt khách vào cửa hàng được ghi nhận**. Các đơn trong mẫu giả định được gắn 1–1 với một lượt/phiên có đơn; vì vậy có thể tính tỷ lệ đơn trên lượt riêng **trong từng kênh**. Đây là giả định của ví dụ, cần kiểm tra thực tế trước khi gọi là tỷ lệ chuyển đổi.
- Hai loại lượt đo **không cùng định nghĩa**; không cộng WEB sessions và STORE footfall để công bố một “tỷ lệ chuyển đổi toàn hệ thống”.

### 4.1. Dữ liệu nguồn đã đối soát

| Kênh | Kỳ | Phiên/lượt đủ điều kiện | Đơn hoàn tất | AOV (triệu VND/đơn) | Doanh thu thuần (triệu VND) |
| --- | --- | ---: | ---: | ---: | ---: |
| WEB | 10/2026 | 20.000 | 500 | 0,80 | **400** |
| WEB | 11/2026 | 24.000 | 480 | 0,75 | **360** |
| STORE | 10/2026 | 10.000 | 1.000 | 0,60 | **600** |
| STORE | 11/2026 | 11.000 | 1.100 | 0,65 | **715** |
| **Toàn hệ thống** | **10/2026** | *Không cộng hai loại lượt* | **1.500** | *Tính lại từ tổng nếu cần* | **1.000** |
| **Toàn hệ thống** | **11/2026** | *Không cộng hai loại lượt* | **1.580** | *Tính lại từ tổng nếu cần* | **1.075** |

Các phép tính doanh thu đúng với giả định mẫu: WEB tháng 10 `500 × 0,80 = 400` triệu; WEB tháng 11 `480 × 0,75 = 360` triệu; STORE tháng 10 `1.000 × 0,60 = 600` triệu; STORE tháng 11 `1.100 × 0,65 = 715` triệu.

Mục tiêu doanh thu được duyệt riêng cho tháng 11/2026:

| Kênh | Mục tiêu tháng 11 (triệu VND) |
| --- | ---: |
| WEB | 420 |
| STORE | 700 |
| **Tổng** | **1.120** |

### 4.2. Tính biến động, hoàn thành mục tiêu và đóng góp

Đặt `A` là kết quả thực tế tháng 11, `P` là thực tế tháng 10, `T` là mục tiêu tháng 11. Áp dụng:

- Chênh lệch tuyệt đối: `A − P`; tăng trưởng theo tháng (MoM): `(A − P) / P × 100%` khi `P > 0`.
- Chênh lệch kế hoạch: `A − T`; hoàn thành mục tiêu: `A / T × 100%` khi `T > 0`.
- Phần đóng góp vào thay đổi doanh thu tổng: chênh lệch tuyệt đối của mỗi kênh. **Không lấy trung bình phần trăm tăng trưởng của các kênh** để suy ra mức tăng tổng.

| Chỉ số | WEB | STORE | Toàn hệ thống |
| --- | ---: | ---: | ---: |
| Doanh thu tháng 10 (triệu VND) | 400 | 600 | **1.000** |
| Doanh thu tháng 11 (triệu VND) | 360 | 715 | **1.075** |
| Chênh lệch MoM (triệu VND) | **−40** | **+115** | **+75** |
| Tăng trưởng MoM | **−10%** | **+19,17%** | **+7,5%** |
| Mục tiêu tháng 11 (triệu VND) | 420 | 700 | **1.120** |
| Hoàn thành mục tiêu | **85,71%** | **102,14%** | **95,98%** |
| Chênh lệch mục tiêu (triệu VND) | **−60** | **+15** | **−45** |

**Nhận định tầng 1:** tổng doanh thu thuần **tăng 75 triệu VND (+7,5%)** so với tháng 10 nhưng **chỉ đạt khoảng 95,98% mục tiêu tháng 11**, còn thiếu **45 triệu VND**. Việc doanh thu **tăng trưởng** và **chưa đạt kế hoạch** không mâu thuẫn.

**Nhận định tầng 2:** STORE tăng **115 triệu VND**, đủ bù WEB giảm **40 triệu VND**, khiến tổng vẫn tăng 75 triệu. WEB hụt kế hoạch **60 triệu**, STORE vượt kế hoạch **15 triệu**. Vì vậy, chỉ nhìn thẻ KPI toàn hệ thống sẽ bỏ qua vấn đề cần điều tra ở WEB.

Số chênh lệch **−40 và +115** là phép **phân bổ biến động theo kênh**, không phải tỷ lệ phần trăm “tác động nhân quả” của kênh lên nhau. Những khoản đóng góp cùng dấu và khác dấu nên hiển thị bằng đơn vị tiền, để tránh diễn giải sai khi tổng biến động nhỏ nhưng nhiều nhóm biến động lớn.

### 4.3. Phân rã doanh thu WEB để xác định nơi cần kiểm tra

Với giả định mỗi đơn thuộc một lượt mua duy nhất và phạm vi đo ổn định, doanh thu có thể viết:

```text
Doanh thu = Số lượt/phiên đủ điều kiện
            × Tỷ suất đơn trên lượt/phiên
            × Doanh thu thuần bình quân một đơn (AOV)
```

Riêng WEB:

| Yếu tố | Tháng 10 | Tháng 11 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Phiên website đủ điều kiện | 20.000 | 24.000 | **+20%** |
| Tỷ suất đơn/phiên | `500/20.000 = 2,5%` | `480/24.000 = 2,0%` | **−0,5 điểm phần trăm** |
| AOV (triệu VND/đơn) | 0,80 | 0,75 | **−6,25%** |
| Doanh thu thuần (triệu VND) | 400 | 360 | **−10%** |

Một phép phân rã **mang tính số học** theo thứ tự **lượt → tỷ suất → AOV**:

1. Giữ tỷ suất `2,5%` và AOV `0,80` triệu, tăng phiên từ 20.000 lên 24.000: doanh thu giả định từ **400 lên 480 triệu** (**+80 triệu**).
2. Giữ 24.000 phiên và AOV `0,80`, đổi tỷ suất từ `2,5%` xuống `2,0%`: từ **480 xuống 384 triệu** (**−96 triệu**).
3. Giữ 24.000 phiên và tỷ suất `2,0%`, đổi AOV từ `0,80` xuống `0,75`: từ **384 xuống 360 triệu** (**−24 triệu**).

Tổng cộng `+80 − 96 − 24 = −40 triệu VND`, khớp chênh lệch WEB. Điều này giúp chỉ ra **hai thành phần đang đi ngược hướng với lưu lượng tăng**: tỷ suất đơn/phiên và AOV.

**Giới hạn:** phân rã theo thứ tự khác có thể phân bổ phần tương tác giữa các yếu tố khác đi. Nó **không chứng minh** tỷ suất thấp do lỗi thanh toán, chất lượng nguồn quảng cáo hay giá sản phẩm; cũng không chứng minh AOV giảm là xấu nếu biên lợi nhuận hoặc tỷ lệ mua lại cải thiện. Mục tiêu của phân rã là xác định **điểm cần tìm hiểu tiếp**, không phải đưa ra quan hệ nhân quả.

### 4.4. Kiểm tra STORE trước khi kết luận toàn hệ thống

STORE có tỷ suất đơn/lượt ổn định:

- Tháng 10: `1.000 / 10.000 = 10%`.
- Tháng 11: `1.100 / 11.000 = 10%`.
- Lượt vào cửa hàng tăng **10%**, số đơn tăng **10%**, AOV tăng từ `0,60` lên `0,65` triệu (**≈ 8,33%**).

Doanh thu STORE tăng `715 − 600 = 115 triệu` (**≈ 19,17%**). Không thể từ đây khẳng định **nhân viên cửa hàng làm việc hiệu quả hơn** nếu chưa kiểm tra chương trình khuyến mại, biến động số ngày mở cửa, nhóm sản phẩm, đơn giá, cửa hàng mới/mất, tình hình hoàn tiền và tính đồng nhất phép đếm lượt khách.

## 5. Từ phân rã đến câu hỏi điều tra có khả năng kiểm chứng

Khi WEB giảm dù số phiên tăng, cần hình thành **các giả thuyết cạnh tranh** chứ không chọn một nguyên nhân ưa thích:

| Giả thuyết chưa xác minh | Dữ liệu cần tìm | Kết quả nào ủng hộ hoặc bác bỏ giả thuyết? |
| --- | --- | --- |
| Chất lượng nguồn truy cập thay đổi | Phiên, đơn, doanh thu theo nguồn/kênh quảng cáo, thiết bị và cohort | Tỷ suất giảm tập trung ở một số nguồn mới; so cùng phân khúc vẫn ổn định hoặc không |
| Phễu thanh toán gặp cản trở | Sự kiện xem sản phẩm, giỏ, checkout, thanh toán thất bại, lỗi ứng dụng | Tỷ lệ rơi tăng ở một bước cụ thể; log lỗi đồng thời tăng |
| Giá trị đơn thay đổi vì cơ cấu sản phẩm | Số dòng bán, SKU, nhóm hàng, giá, khuyến mại, số sản phẩm/đơn | Tỷ trọng đơn giá trị thấp tăng, hoặc từng nhóm đều giảm AOV |
| Thiếu hàng/khả năng giao | Tồn kho, tỷ lệ hết hàng, thời gian giao dự kiến, đơn hủy | Mức giảm tập trung ở SKU/địa bàn hết hàng và liên hệ thời gian |
| Thay đổi tracking làm lệch mẫu số | Phiên bị đếm đôi, consent, bot, release analytics, mã sự kiện | Số phiên tăng nhưng số người/phiên hợp lệ hoặc hành vi khác không tăng tương ứng |
| Mùa vụ hoặc khuyến mại kỳ trước | Lịch chiến dịch, ngày nghỉ, số ngày hoạt động, cùng kỳ năm trước | Biến động phù hợp lịch; chưa đủ cơ sở quy cho một thay đổi kỹ thuật |

**Câu hỏi điều tra tốt phải có khả năng bị bác bỏ.** “Khách web không muốn mua” rất khó kiểm chứng nếu không định nghĩa “không muốn mua” thành tín hiệu đo được. Ngược lại, “tỷ lệ lỗi thanh toán của một nhóm thiết bị tăng trong tháng 11 so với tháng 10” có thể kiểm tra bằng event log, với lưu ý phải xác minh thay đổi mã tracking.

### 5.1. Phân khúc, cohort và bẫy số tổng

Cần phân tích theo một số chiều **liên quan đến quyết định**, chẳng hạn nguồn marketing, thiết bị, khách mới/cũ, nhóm sản phẩm, khu vực và ngày. Nhưng phải giữ cùng KPI, kỳ, mẫu số và **đủ kích thước mẫu**. Một nhóm chỉ có vài lượt mua dễ dao động rất mạnh; không nên ưu tiên hành động lớn dựa trên một biến động hiếm.

**Bẫy trộn cơ cấu (Simpson's paradox):** tỷ lệ chung có thể giảm vì tỷ trọng chuyển sang nhóm vốn có tỷ lệ thấp hơn, kể cả khi hiệu quả trong từng nhóm không đổi hoặc tốt hơn. Vì vậy, trước khi nói “toàn bộ website chuyển đổi kém đi”, cần kiểm tra **từng phân khúc và cơ cấu phân khúc**. Tuy nhiên, không được chỉ chọn nhóm có kết quả đẹp để bỏ qua sự suy giảm ở tổng.

**Cohort** là nhóm đối tượng được xác định từ một sự kiện gốc chung, ví dụ khách mua lần đầu trong tháng 10. Nếu đánh giá giữ chân khách, cần so các cohort có **thời gian theo dõi tương đương**, tránh so nhóm mới chỉ có 5 ngày quan sát với nhóm đã có 30 ngày.

### 5.2. Ưu tiên vấn đề theo quy mô và khả năng tác động

Không phải biến động nào lớn về phần trăm cũng lớn về giá trị tuyệt đối. Một nhóm tăng 100% từ 1 lên 2 đơn ít ảnh hưởng hơn WEB giảm 40 triệu VND, tùy mục tiêu. Có thể xếp ưu tiên theo:

1. **Ảnh hưởng đến KPI mục tiêu:** giá trị chênh lệch, số khách, biên lợi nhuận, chất lượng dịch vụ.
2. **Độ chắc của bằng chứng:** số liệu đã chốt, khả năng tái hiện, mẫu đủ lớn, nguyên nhân đã hay chưa được kiểm chứng.
3. **Khả năng kiểm soát:** nhóm nào có thể thay đổi quy trình, nội dung, sản phẩm hoặc tracking.
4. **Chi phí và thời gian:** mức độ nỗ lực, độ đảo ngược, rủi ro tới người dùng.
5. **Ảnh hưởng phụ:** giảm hủy đơn, giảm hoàn, chi phí khuyến mại, tỷ suất lợi nhuận và trải nghiệm.

Đừng biến “cơ hội doanh thu” thành một dự báo chắc chắn khi còn thiếu dữ liệu về nhân quả, chi phí, khả năng thực thi hoặc nhu cầu thị trường.

## 6. Dùng SQL và BI để tạo bằng chứng có thể đối soát

Nhận định cần được sinh từ cùng một định nghĩa metric và lớp dữ liệu tin cậy. Ví dụ dưới đây minh họa một bảng semantic **`mart_channel_month`** đã tổng hợp tới **một kênh – một tháng**, và `approved_channel_month_target` có **một mục tiêu đã duyệt cho kênh – tháng**. Mọi doanh thu/target đều là **VND**; cột `coverage_status` chỉ bằng `COMPLETE` khi kỳ nguồn đã được đối soát.

Ví dụ dùng **GoogleSQL (BigQuery)**; nó kiểm tra tình trạng kỳ trước và kỳ hiện tại **trước** khi tính tăng trưởng, đồng thời để `NULL` khi thiếu kỳ chứ không tự suy `0`.

```sql
WITH channel_periods AS (
  SELECT
    channel,
    MAX(IF(month_start = DATE '2026-10-01',
           net_revenue_vnd, NULL)) AS revenue_oct,
    MAX(IF(month_start = DATE '2026-11-01',
           net_revenue_vnd, NULL)) AS revenue_nov,
    COUNTIF(month_start = DATE '2026-10-01'
            AND coverage_status = 'COMPLETE') AS oct_complete,
    COUNTIF(month_start = DATE '2026-11-01'
            AND coverage_status = 'COMPLETE') AS nov_complete
  FROM mart_channel_month
  WHERE month_start IN (DATE '2026-10-01', DATE '2026-11-01')
  GROUP BY channel
)
SELECT
  p.channel,
  IF(p.oct_complete = 1 AND p.nov_complete = 1,
     p.revenue_nov - p.revenue_oct, NULL) AS revenue_change_vnd,
  IF(p.oct_complete = 1 AND p.nov_complete = 1
       AND p.revenue_oct > 0,
     SAFE_DIVIDE(p.revenue_nov - p.revenue_oct, p.revenue_oct),
     NULL) AS mom_rate,
  IF(p.nov_complete = 1 AND t.target_vnd > 0,
     SAFE_DIVIDE(p.revenue_nov, t.target_vnd),
     NULL) AS target_attainment_rate,
  IF(p.nov_complete = 1 AND t.target_vnd IS NOT NULL,
     p.revenue_nov - t.target_vnd,
     NULL) AS target_gap_vnd
FROM channel_periods AS p
LEFT JOIN approved_channel_month_target AS t
  ON t.channel = p.channel
 AND t.month_start = DATE '2026-11-01'
ORDER BY p.channel;
```

**Điều kiện quan trọng:** `mart_channel_month` phải thực sự duy nhất theo `(channel, month_start)`, còn bảng target phải chỉ có **một phiên bản đã duyệt** cho mỗi kênh–tháng. `MAX(IF(...))` ở đây chỉ xoay hai dòng thành cột theo giả định đó, **không sửa được dòng trùng**. Nếu các kênh không có dòng tháng 10, phải có quy tắc tạo tập kênh kỳ vọng và đánh dấu `MISSING`. Nếu target không tồn tại, KPI hoàn thành phải hiển thị thiếu kế hoạch thay vì xem là hoàn thành 0%. Các tỷ lệ SQL trả về dạng thập phân (`0.075` tương ứng **7,5%**).

Một dashboard phân tích nên cho phép đi từ **tổng → kênh → nhóm sản phẩm/nguồn truy cập → chi tiết kiểm chứng**, nhưng không tự tạo phép cộng tỷ lệ sai khi drill-up. Ví dụ **tỷ lệ hoàn thành toàn hệ thống** phải tính `SUM(actual) / SUM(target)`, không phải trung bình giản đơn tỷ lệ từng kênh.

### 6.1. Chú thích cần đặt ngay cạnh biểu đồ

Với biểu đồ doanh thu tháng, nên hiển thị:

- Đơn vị **triệu VND** và định nghĩa doanh thu thuần.
- Kỳ so sánh và thời điểm dữ liệu đã hoàn tất.
- Bộ lọc kênh, cửa hàng, trạng thái đơn và phần doanh thu bị loại trừ.
- Ngưỡng/mục tiêu và nguồn kế hoạch đã được duyệt.
- Khi cần, cột `coverage_status` hoặc nhãn “tạm tính”, không dùng biểu đồ 0 để che ngày nguồn bị thiếu.

Không cần đưa toàn bộ SQL ra trước người sử dụng, nhưng **mỗi con số quan trọng phải có thể lần về measure và truy vấn nguồn** khi đối soát.

## 7. Thiết kế hành động có căn cứ thay vì lời khuyên chung chung

Sau khi đã xác định dấu hiệu WEB đáng điều tra, có thể xây **sổ đăng ký quyết định và hành động**. Mỗi hành động nên có:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Vấn đề và mốc ban đầu** | Kết quả nào đang lệch? | WEB giảm 40 triệu MoM, hụt kế hoạch 60 triệu; tỷ suất đơn/phiên giảm 0,5 điểm phần trăm |
| **Giả thuyết và chứng cứ** | Vì sao ưu tiên giải quyết điểm này, chưa biết điều gì? | Tỷ suất giảm dù số phiên tăng; chưa xác nhận nguyên nhân |
| **Hành động cụ thể** | Làm gì, tác động lên bước nào của quá trình? | Kiểm tra tracking, phân tích nguồn truy cập và lỗi checkout; thiết kế thử nghiệm nếu có cơ sở |
| **Chủ sở hữu** | Ai điều phối và chịu trách nhiệm kết quả? | BI analyst + đại diện marketing/product theo phạm vi |
| **Thời hạn** | Khi nào có kết quả điều tra, khi nào đánh giá? | Báo cáo kiểm tra dữ liệu và giả thuyết trong đợt rà soát kế tiếp |
| **KPI kết quả** | Đo hành động có hiệu quả không? | Tỷ suất đơn/phiên của cùng nhóm khách, doanh thu thuần và giá trị đơn |
| **Guardrails** | Điều gì không được xấu đi khi tối ưu một KPI? | Tỷ lệ hủy/hoàn, lỗi thanh toán, biên lợi nhuận, chi phí thu hút và trải nghiệm |
| **Ngưỡng quyết định** | Khi nào mở rộng, giữ, điều chỉnh hay dừng? | Tiêu chí tối thiểu đã được phê duyệt trước khi xem kết quả |
| **Bằng chứng theo dõi** | Ai và bằng công cụ nào kiểm tra? | Dashboard theo ngày + log sự kiện + báo cáo thử nghiệm có phạm vi rõ |

Đây là **cấu trúc triển khai**, không phải khẳng định kiểm tra checkout chắc chắn làm doanh thu tăng. Một hành động thích hợp ở giai đoạn còn nghi ngờ nguyên nhân thường là **kiểm tra dữ liệu và phân tích bổ sung**, không phải lập tức thay giá, cắt ngân sách quảng cáo hay mở rộng khuyến mại.

### 7.1. Ví dụ kế hoạch hai giai đoạn cho kênh WEB

**Giai đoạn A – xác minh và chẩn đoán**

1. BI analyst xác nhận doanh thu, số đơn, phiên và AOV theo cùng lịch, cùng điều kiện loại trừ; kiểm tra hệ thống tracking có thay đổi trong tháng 11 không.
2. Marketing và Product phân khúc nguồn truy cập, thiết bị, khách mới/cũ; xem tỷ suất đơn/phiên có giảm **trong từng nhóm** hay chỉ do cơ cấu thay đổi.
3. Đội vận hành đối chiếu tồn kho, lỗi checkout, giao hàng, giá và hoàn tiền để tìm biến cố đồng thời.
4. Ghi kết quả dưới dạng **giả thuyết được ủng hộ/chưa được ủng hộ**, có con số và mức độ tin cậy; không gọi một sự trùng thời điểm là nguyên nhân đã chứng minh.

**Giai đoạn B – thử nghiệm và quyết định (nếu Giai đoạn A có bằng chứng)**

1. Chọn một thay đổi **nhỏ và có thể đảo ngược**, ví dụ điều chỉnh thông báo lỗi checkout trên thiết bị gặp vấn đề đã được xác minh.
2. Xác định tập khách đủ điều kiện, cách chia nhóm đối chứng/thử nghiệm và thời gian thu thập dữ liệu; tránh để một người xuất hiện trong cả hai nhóm nếu thiết kế không cho phép.
3. Quy định KPI chính, guardrail, cỡ mẫu/khả năng phát hiện hiệu ứng và ngưỡng ra quyết định **trước khi xem kết quả**, với người phụ trách phương pháp.
4. Khi kết quả đủ tin cậy và không vi phạm guardrail, quyết định triển khai rộng; nếu chưa rõ, giữ thử nghiệm hoặc dừng thay vì gắn nhãn “thành công” chỉ vì một ngày có số tốt.

**Kịch bản giả định để hiểu quy mô, không phải dự báo:** nếu WEB giữ 24.000 phiên, AOV `0,75 triệu VND` và tỷ suất đơn/phiên tăng từ `2,0%` về `2,5%`, số đơn lý thuyết tăng từ 480 lên 600 và doanh thu từ 360 lên **450 triệu VND** (chênh **+90 triệu**). Con số này **không bảo đảm đạt được** vì tỷ suất có thể bị tác động bởi cơ cấu truy cập, giá, hành vi và các điều kiện khác; chi phí, lợi nhuận và tác động thuần cần được đánh giá riêng.

### 7.2. Không nhầm tác động tăng doanh thu với lợi ích ròng

Một khuyến mại có thể tăng doanh thu gộp nhưng làm giảm biên lợi nhuận; việc thu hút nhiều lượt truy cập có thể tăng chi phí cao hơn doanh thu bổ sung. Trước khi đề xuất đầu tư, cần xác minh **chi phí và lợi nhuận đóng góp**, khả năng thực thi, ảnh hưởng giữ chân khách, hủy/hoàn và phương án thay thế.

Nếu không có dữ liệu chi phí, có thể nói “**cơ hội doanh thu cần kiểm chứng**”, không kết luận “tăng lợi nhuận” hay “ROI dương”. Một kế hoạch hành động có thể dừng ở mức **thu thập thêm dữ liệu** nếu chi phí của quyết định sai lớn hơn lợi ích kỳ vọng.

## 8. Đo tác động: tránh đánh đồng tương quan và nhân quả

Sau khi triển khai, KPI cải thiện không nhất thiết vì hành động đã làm. Có thể cùng lúc xảy ra lễ hội mua sắm, đối thủ tăng giá, nguồn quảng cáo thay đổi hoặc hệ thống tracking được sửa. Vì vậy, cần chọn thiết kế đánh giá phù hợp:

| Cách đánh giá | Có thể kết luận gì? | Giới hạn |
| --- | --- | --- |
| **Trước–sau đơn giản** | Sau hành động, KPI thay đổi bao nhiêu | Dễ bị mùa vụ, xu hướng chung, hồi quy về trung bình và yếu tố đồng thời chi phối |
| **So sánh nhóm tương đồng** | Nhóm triển khai và nhóm không triển khai thay đổi khác nhau ra sao | Hai nhóm có thể khác nhau từ đầu; cần kiểm tra đặc điểm và giả định |
| **A/B ngẫu nhiên khi khả thi** | Ước lượng tác động của thay đổi theo thiết kế thử nghiệm đã xác định | Cần chia nhóm đúng, kiểm tra mẫu, độ tuân thủ, can nhiễu và thời gian đủ |
| **Difference-in-differences hoặc phương pháp quan sát phù hợp** | Ước lượng thay đổi tương đối nếu giả định nhận dạng được đáp ứng | Cần kiểm tra xu hướng song song/yếu tố nhiễu; không tự bảo đảm nhân quả |
| **Phân tích chuỗi thời gian** | Nhận diện xu hướng, mùa vụ, điểm gãy, dự báo theo giả định | Dự báo không tự chứng minh vì sao biến động xảy ra |

Không phải mọi quyết định kinh doanh đều có thể chạy A/B; điều quan trọng là **phát biểu phù hợp với thiết kế có được**. Nếu chỉ có bảng tháng, kết luận an toàn có thể là “chưa đủ bằng chứng để xác định nguyên nhân”; bước tốt nhất là thu thập dữ liệu ở grain thấp hơn hoặc tổ chức thử nghiệm thích hợp.

### 8.1. Các rủi ro suy luận thường gặp

- **Lựa chọn mốc tham chiếu tùy tiện:** chọn đúng một tháng xấu để làm cải thiện trông lớn; nên xem xu hướng dài hơn, cùng kỳ và bối cảnh mùa vụ.
- **Cherry-picking phân khúc:** chỉ báo nhóm thành công, bỏ các nhóm không cải thiện; ghi rõ số phép so sánh và phạm vi chọn từ đầu.
- **Cỡ mẫu nhỏ và nhiễu:** một tỷ lệ tăng từ 1/10 lên 2/10 không đồng nghĩa có bằng chứng chắc chắn về hiệu ứng bền vững.
- **Survivorship bias:** chỉ phân tích khách còn hoạt động, bỏ người rời bỏ; kết quả có thể lạc quan giả.
- **Nhân quả đảo chiều:** tương quan giữa khuyến mại và doanh thu thấp có thể vì khuyến mại được mở ở nơi doanh thu đang thấp.
- **Mix shift / Simpson's paradox:** tổng tỷ lệ thay đổi do tỷ trọng phân khúc đổi; phải xem cả tổng và phân khúc.
- **Đơn vị đo khác nhau:** WEB sessions và lượt khách STORE không được cộng như một mẫu số đồng nhất.
- **Đổi định nghĩa metric:** AOV hoặc doanh thu có thể thay do quy tắc hoàn tiền, chứ không phải hành vi khách.

Khi đưa ra nhận định, nên ghi **mức tin cậy** bằng ngôn ngữ thực tế: `đã đối soát số`, `giả thuyết cần kiểm tra`, `có bằng chứng quan sát`, hoặc `đã thử nghiệm với thiết kế phù hợp`. Tránh gắn “95% chắc chắn” nếu chưa có mô hình suy luận và cơ sở thống kê cho con số đó.

## 9. Trình bày kết quả cho người ra quyết định

Một bản tóm tắt điều hành nên trả lời nhanh **điều gì xảy ra, vì sao quan trọng, cần quyết định gì và có gì chưa chắc chắn**. Có thể dùng mẫu:

> **Nhận định:** Doanh thu thuần tháng 11/2026 tăng 75 triệu VND (+7,5%) so với tháng 10, nhưng mới đạt 95,98% kế hoạch; chênh kế hoạch −45 triệu.  
> **Điểm cần ưu tiên:** WEB giảm 40 triệu VND và hụt kế hoạch 60 triệu dù số phiên tăng 20%; tỷ suất đơn/phiên giảm 0,5 điểm phần trăm và AOV giảm 6,25%. STORE tăng 115 triệu, giúp tổng tăng.  
> **Giới hạn:** Đây là phân tích mô tả trên dữ liệu đã chốt, chưa xác định nguyên nhân của suy giảm WEB hoặc tác động lợi nhuận.  
> **Đề xuất:** BI, Marketing và Product xác minh tracking, phân khúc traffic, phễu checkout, cơ cấu đơn và tồn kho; chỉ triển khai thay đổi tốn chi phí sau khi có kết quả điều tra hoặc thử nghiệm.  
> **Theo dõi:** Tỷ suất đơn/phiên cùng phạm vi, AOV, doanh thu thuần, chi phí và các guardrail về hoàn/hủy; báo cáo kết quả tại kỳ rà soát đã thống nhất.

Trong một slide hoặc dashboard, nên ưu tiên **tiêu đề dạng kết luận đã được dữ liệu hỗ trợ**, ví dụ “Tổng doanh thu tăng, nhưng WEB hụt kế hoạch”, thay vì “Doanh thu tháng 11”. Dùng biểu đồ waterfall/bridge cho đóng góp `−40 + 115 = +75`, biểu đồ đường theo thời gian cho xu hướng và bảng nhỏ cho mục tiêu. Tránh tô nổi quá nhiều KPI cạnh tranh, hoặc dùng trục bị cắt khiến chênh lệch nhỏ trông khổng lồ.

### 9.1. Checklist chất lượng một nhận định trước khi gửi lãnh đạo

1. **Có câu hỏi kinh doanh cụ thể:** người nhận có thể quyết định điều gì sau khi đọc?
2. **KPI có định nghĩa và nguồn:** doanh thu, tỷ lệ, mục tiêu, tiền tệ, grain và trạng thái dữ liệu đã rõ.
3. **So sánh hợp lệ:** cùng kỳ/độ dài kỳ, trạng thái hoàn tất, tập đối tượng và định nghĩa.
4. **Có cả tuyệt đối và tương đối:** `−40 triệu` và `−10%` mang hai góc nhìn bổ sung.
5. **Có phân tích đóng góp:** biết khu vực/kênh nào thực sự tạo biến động, không chỉ nhìn số tổng.
6. **Không khẳng định nhân quả quá mức:** tách quan sát và giả thuyết; nêu dữ liệu cần kiểm chứng.
7. **Có hành động thực thi được:** ai làm gì, khi nào, dựa trên điều kiện nào, có cách dừng hay điều chỉnh.
8. **Có đo lường sau quyết định:** KPI đầu ra, KPI kết quả, guardrail và mốc đánh giá.
9. **Có giới hạn minh bạch:** dữ liệu thiếu, mẫu nhỏ, thay đổi tracking hoặc chi phí chưa quan sát.

## 10. Theo dõi sau hành động và tổ chức nhịp rà soát

Hệ thống BI phục vụ quyết định nên có chu trình:

```mermaid
flowchart TD
    A["Xác định quyết định và KPI đã chuẩn hóa"] --> B["Kiểm tra chất lượng, kỳ và nguồn"]
    B --> C["Quan sát biến động và phân rã đóng góp"]
    C --> D["Lập nhiều giả thuyết cạnh tranh"]
    D --> E["Thu thập thêm bằng chứng / thiết kế thử nghiệm"]
    E --> F{"Đủ căn cứ để hành động?"}
    F -->|Chưa| D
    F -->|Có| G["Chốt owner, thời hạn, KPI, guardrail"]
    G --> H["Thực hiện có kiểm soát"]
    H --> I["Đo kết quả và kiểm tra tác động phụ"]
    I --> J{"Đạt tiêu chí định trước?"}
    J -->|Có| K["Nhân rộng và cập nhật chuẩn vận hành"]
    J -->|Không/chưa rõ| L["Dừng, điều chỉnh hoặc thử lại"]
    K --> A
    L --> D
```

Một sổ theo dõi hành động nên có các cột `insight_id`, `metric_version`, `baseline_period`, `hypothesis`, `action`, `owner`, `due_date`, `decision_rule`, `result_metric`, `guardrail`, `status`, `evidence_link`. Giữ lịch sử kết quả qua các lần rà soát để phân biệt **đã triển khai hành động** với **đã tạo tác động**.

Tùy tốc độ biến động của doanh nghiệp, có thể theo dõi hoạt động hằng ngày/tuần và đánh giá quyết định theo tháng/quý. Những KPI dễ dao động như số đơn theo ngày cần ngữ cảnh, ngưỡng cảnh báo và dữ liệu đủ ngày; không nên đổi chiến lược chỉ vì một điểm bất thường chưa kiểm tra.

### 10.1. Những chỉ báo giúp đóng vòng học hỏi

| Nhóm | Ví dụ | Diễn giải |
| --- | --- | --- |
| **Thực thi** | Tỷ lệ hành động hoàn tất đúng hạn, số giả thuyết đã được kiểm chứng | Đo việc nhóm có thực hiện kế hoạch không, **không** trực tiếp đo hiệu quả kinh doanh |
| **Kết quả chính** | Doanh thu thuần, tỷ suất đơn/phiên, số đơn hoàn tất, lợi nhuận đóng góp nếu có | Đo giá trị thực tế theo mục tiêu đã phê duyệt |
| **Guardrail** | Tỷ lệ lỗi checkout, hoàn/hủy, chi phí thu hút, khiếu nại | Phát hiện tối ưu một KPI nhưng làm hại chỉ số khác |
| **Độ tin cậy dữ liệu** | Ngày nguồn hoàn tất, tỷ lệ bản ghi lỗi, lệch đối soát | Tránh ra quyết định trên KPI thay đổi do chất lượng dữ liệu |
| **Kiến thức tích lũy** | Giả thuyết bị bác bỏ/được ủng hộ, kết quả thử nghiệm, bài học | Giảm việc lặp lại hành động theo cảm tính |

**Tách thước đo đầu ra và kết quả:** “đã sửa giao diện checkout” là hoàn thành công việc; “tỷ suất mua cải thiện trong thử nghiệm mà không tăng lỗi thanh toán” mới là bằng chứng về kết quả. Cả hai cần được theo dõi nhưng không được báo cáo như một.

## 11. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập:** Một doanh nghiệp phân tích doanh thu thuần theo hai kênh **APP** và **CỬA HÀNG** của tháng **09/2026** so với tháng **08/2026**. Dữ liệu hoàn tất, cùng phạm vi và quy tắc doanh thu chưa VAT; đơn vị **triệu VND**.

| Kênh | Doanh thu 08/2026 | Doanh thu 09/2026 | Mục tiêu 09/2026 |
| --- | ---: | ---: | ---: |
| APP | 250 | 225 | 240 |
| CỬA HÀNG | 350 | 420 | 400 |

Đội sản phẩm còn báo tỷ suất đơn/phiên APP giảm từ **4,0%** xuống **3,5%**, nhưng chưa có thông tin về thay đổi đo lường, cơ cấu nguồn truy cập, số phiên, AOV hoặc lợi nhuận.

**Hãy tự làm trước khi xem đáp án:**

1. Tính doanh thu tổng hai kỳ, biến động tuyệt đối và MoM theo từng kênh/toàn hệ thống.
2. Tính chênh lệch so với mục tiêu và tỷ lệ hoàn thành mục tiêu của mỗi kênh/toàn hệ thống.
3. Viết một câu **quan sát đã chứng minh bằng số**, một câu **nhận định có ý nghĩa**, một **giả thuyết chưa kiểm chứng** và một **hành động chẩn đoán**.
4. Giải thích vì sao không thể từ chênh lệch tỷ suất APP suy ra chắc chắn do lỗi giao diện, và vì sao không nên khẳng định giảm giá sẽ tăng lợi nhuận.
5. Thiết kế một thẻ hành động có owner, hạn rà soát, KPI đo, guardrail và điều kiện đưa ra quyết định.

**Tự đối chiếu:**

- Tháng 08 tổng `250 + 350 = 600 triệu VND`; tháng 09 tổng `225 + 420 = 645 triệu`, tăng **45 triệu**, tương đương **7,5%**. APP giảm `225−250 = −25 triệu` (**−10%**); CỬA HÀNG tăng `420−350 = +70 triệu` (**+20%**). Đóng góp `−25 + 70 = +45`.
- Mục tiêu tháng 09 tổng `240 + 400 = 640 triệu`; toàn hệ thống vượt **5 triệu**, đạt `645/640 × 100% ≈ 100,78%`. APP hụt **15 triệu**, đạt `225/240 = 93,75%`; CỬA HÀNG vượt **20 triệu**, đạt `420/400 = 105%`. Không lấy trung bình giản đơn 93,75% và 105% làm tỷ lệ tổng.
- Quan sát phù hợp: “Doanh thu toàn hệ thống tăng 7,5% và vượt kế hoạch 5 triệu, nhưng APP giảm 10% và hụt kế hoạch 15 triệu.” Nhận định: “Kết quả tốt của CỬA HÀNG đang bù cho sự suy yếu APP; cần phân tích riêng APP thay vì kết luận mọi kênh đều tốt.”
- Tỷ suất APP giảm `4,0% − 3,5% = 0,5 điểm phần trăm`, tức giảm tương đối `(3,5−4,0)/4,0 = −12,5%`. Chưa biết nguồn truy cập/track hoặc mẫu có thay đổi, nên chưa xác định được nguyên nhân; cũng chưa có biên lợi nhuận hay chi phí khuyến mại để tính ROI.
- Hành động mẫu: BI và Product xác minh KPI APP và phân rã theo thiết bị, nguồn truy cập, bước thanh toán; thống nhất kỳ rà soát. Nếu có dấu hiệu lỗi thực, thiết kế thay đổi có đối chứng; đánh giá theo tỷ suất đơn/phiên, doanh thu, lỗi thanh toán và tỷ lệ hoàn/hủy trước khi mở rộng.

**Ghi nhớ:** Một báo cáo BI tạo ra giá trị không chỉ khi nêu **“chỉ số tăng hay giảm”**, mà khi có thể chỉ ra **“so với mốc nào, phần nào đóng góp, điều gì đã biết, điều gì mới là giả thuyết và hành động nào sẽ tạo thêm bằng chứng”**. Nhận định trung thực, có nguồn, có chủ sở hữu và có vòng đánh giá sẽ giúp biến bảng tính và dashboard thành công cụ ra quyết định có trách nhiệm.
