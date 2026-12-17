# Thiết kế dashboard theo người xem và quyết định cần hỗ trợ

> **Trọng tâm bài học:** Thiết kế dashboard từ người xem, quyết định và bằng chứng cần dùng, thay vì bắt đầu bằng danh sách biểu đồ. **Nguyên tắc cốt lõi:** Mỗi chỉ số phải có định nghĩa, phạm vi so sánh và giới hạn dữ liệu rõ ràng; thay đổi cách nhìn theo nhiệm vụ nhưng không âm thầm thay đổi cách tính.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Viết bản mô tả một dashboard bằng người dùng, câu hỏi, quyết định và nhịp sử dụng.
- Chọn chỉ số chính, chỉ số chẩn đoán và chỉ số bảo vệ cho một tình huống quản lý sản phẩm.
- Tổ chức các tầng tổng quan, giải thích và chi tiết mà vẫn dùng chung định nghĩa dữ liệu.
- Trình bày số liệu với mẫu số, thời gian, mốc so sánh và trạng thái chất lượng rõ ràng.
- Kiểm thử dashboard bằng nhiệm vụ thực tế thay vì chỉ xin nhận xét về hình thức.

Dashboard sản phẩm là một giao diện giúp một nhóm người nhận biết tình hình, tìm bằng chứng liên quan và lựa chọn hành động. Giá trị của nó nằm ở quyết định được hỗ trợ, không nằm ở số biểu đồ hay lượng dữ liệu được đưa lên màn hình.

Trong quản lý sản phẩm, cùng một bộ dữ liệu có thể phục vụ việc kiểm chứng giả thuyết, ưu tiên tính năng, điều chỉnh lộ trình hoặc theo dõi một đợt ra mắt. Mỗi công việc đòi hỏi cách trình bày khác nhau. Lãnh đạo cần biết có phải đổi hướng đầu tư hay không; nhóm sản phẩm cần biết nút thắt nào đáng giải quyết; vận hành cần biết tình huống nào phải xử lý ngay.

Bài học này hướng dẫn thiết kế từ người xem và quyết định, sau đó mới chọn chỉ số, biểu đồ và công cụ. Mọi số liệu tình huống trong bài đều là dữ liệu giả định để học, không phải chuẩn tham chiếu của ngành.

## 1. Bắt đầu bằng một quyết định cụ thể

Yêu cầu “làm dashboard cho sản phẩm” quá rộng để thiết kế. Trước khi mở công cụ trực quan hóa, hãy hoàn thành câu sau:

> Khi xem dashboard vào **thời điểm nào**, **ai** cần quyết định **việc gì**, dựa trên **bằng chứng nào**, trong phạm vi **quyền hành động nào**?

Ví dụ:

> Trong buổi rà soát hằng tuần, Product Lead cần quyết định có chuyển một phần năng lực sprint tiếp theo từ thu hút người dùng sang cải thiện kích hoạt hay không. Quyết định dựa trên tỷ lệ kích hoạt của cohort đã đủ thời gian quan sát, quy mô ảnh hưởng và các chỉ số bảo vệ.

Ví dụ này cho biết phải ưu tiên dữ liệu theo cohort, hỗ trợ phân đoạn và có nhịp cập nhật phù hợp với buổi rà soát. Nó chưa đòi hỏi một màn hình cập nhật từng giây.

### Bản cam kết quyết định

Một bản mô tả ngắn nên trả lời các câu hỏi sau:

| Thành phần | Câu hỏi cần chốt | Ví dụ |
|---|---|---|
| Người xem chính | Ai trực tiếp sử dụng? Ai chỉ nhận bản tóm tắt? | Product Lead là người dùng chính; lãnh đạo nhận tổng quan |
| Quyết định | Sau khi xem, người đó có thể thay đổi điều gì? | Chọn vấn đề ưu tiên cho sprint tiếp theo |
| Câu hỏi | Cần biết điều gì để ra quyết định? | Kích hoạt giảm ở đâu, ảnh hưởng bao nhiêu tổ chức? |
| Nhịp sử dụng | Khi nào quyết định được đưa ra? | Mỗi tuần, trước buổi lập kế hoạch |
| Độ trễ chấp nhận | Dữ liệu cũ tối đa bao lâu vẫn hữu ích? | Theo cam kết của nguồn dữ liệu và lịch họp |
| Phạm vi | Sản phẩm, thị trường, nhóm khách hàng nào? | Tổ chức mới ở gói dùng thử |
| Hành động tiếp theo | Ai xác minh, ai quyết định, khi nào đánh giá lại? | PM kiểm tra bằng chứng, Product Lead chốt ưu tiên |
| Giới hạn | Dashboard chưa thể trả lời điều gì? | Chưa xác định nguyên nhân hoặc tác động nhân quả |

Nếu một chỉ số không làm thay đổi nhận định, không giúp lựa chọn hành động và không đóng vai trò bảo vệ, hãy cân nhắc bỏ khỏi màn hình chính. Dữ liệu vẫn có thể được giữ ở tầng phân tích sâu.

Một dashboard cũng không cần giải đáp mọi câu hỏi mới xuất hiện. Câu hỏi chưa có định nghĩa hoặc cần điều tra riêng có thể được chuyển thành một phân tích có thời hạn, thay vì làm dashboard ngày càng phình to.

Tài liệu [Microsoft Learn về thiết kế dashboard](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards-design-tips) cũng đặt câu hỏi về người xem và các chỉ số giúp họ quyết định trước khi bàn cách bố trí.

## 2. Hiểu người xem qua công việc, không chỉ qua chức danh

“Dashboard cho lãnh đạo” vẫn chưa đủ cụ thể. Một lãnh đạo đang quyết định ngân sách quý cần thông tin khác với chính người đó khi xử lý sự cố ra mắt. Nên quan sát công việc và hỏi về một quyết định vừa xảy ra:

- Lần gần nhất anh/chị phải đưa ra quyết định này là khi nào?
- Anh/chị đã tìm những số liệu nào, ở đâu và mất bao lâu?
- Thông tin nào còn thiếu khiến quyết định bị trì hoãn?
- Nếu chỉ số xấu đi, anh/chị có quyền làm gì?
- Có tình huống nào cần phản ứng ngay, và tình huống nào có thể đợi đến kỳ họp?

Từ đó lập ma trận nhu cầu:

| Nhóm người xem | Quyết định thường cần hỗ trợ | Mức chi tiết phù hợp | Nhịp sử dụng điển hình |
|---|---|---|---|
| Lãnh đạo sản phẩm | Điều chỉnh đầu tư, phạm vi mục tiêu, hướng phát triển | Kết quả chính, xu hướng, khoảng cách với mục tiêu, rủi ro | Theo chu kỳ điều hành |
| PM và nhóm sản phẩm | Chọn vấn đề, ưu tiên giải pháp, đánh giá sau ra mắt | Funnel, cohort, phân đoạn, mức sử dụng, kết quả thử nghiệm liên quan | Theo nhịp khám phá và triển khai |
| Growth hoặc marketing | Điều chỉnh cơ cấu kênh, thông điệp, chất lượng thu hút | Hiệu quả và chất lượng người dùng theo kênh, chi phí cùng phạm vi đo | Theo chu kỳ chiến dịch |
| Kỹ thuật và vận hành | Khoanh vùng sự cố, ưu tiên xử lý, xác minh phục hồi | Phiên bản, nền tảng, lỗi, độ trễ, thời điểm thay đổi | Theo nhu cầu vận hành |
| Chăm sóc khách hàng | Chọn nhóm cần hỗ trợ và nội dung hỗ trợ | Tín hiệu khó khăn, quy mô ảnh hưởng, danh sách được phép truy cập | Theo quy trình hỗ trợ |

Đây là điểm khởi đầu, không phải lịch cập nhật bắt buộc. Nhịp thật phải theo thời gian ra quyết định và khả năng cung cấp dữ liệu.

### Một nguồn định nghĩa, nhiều cách nhìn

Các nhóm có thể dùng những trang khác nhau, nhưng không nên tự tính cùng một chỉ số theo những cách không tương thích. Ví dụ, “tổ chức kích hoạt” phải giữ cùng một định nghĩa giữa trang lãnh đạo và trang PM. Nếu một nhóm cần biến thể khác, hãy đặt tên khác và nêu rõ phạm vi.

Không nhất thiết nhân bản toàn bộ dashboard cho từng chức danh. Có thể dùng một lớp chỉ số dùng chung và các trang mặc định theo nhiệm vụ. Cách này hạn chế tình trạng hai cuộc họp đưa ra hai con số khác nhau cho cùng một câu hỏi.

## 3. Chọn bộ chỉ số đủ cho quyết định

### Ba vai trò của chỉ số

**Chỉ số kết quả** cho biết vấn đề hoặc mục tiêu sản phẩm đang diễn biến ra sao. Tùy quyết định, đó có thể là tỷ lệ kích hoạt, tỷ lệ giữ chân theo cohort, số khách hàng hoàn thành tác vụ có giá trị hoặc một kết quả kinh doanh phù hợp.

**Chỉ số chẩn đoán** giúp xác định vị trí cần tìm hiểu: tỷ lệ qua từng bước onboarding, mức sử dụng theo phân đoạn, tỷ lệ lỗi theo phiên bản hoặc thời gian hoàn thành tác vụ. Chúng chưa tự chứng minh được nguyên nhân.

**Chỉ số bảo vệ** giúp tránh cải thiện một mặt bằng cách gây hại cho mặt khác. Ví dụ, rút ngắn onboarding có thể làm tăng tỷ lệ hoàn thành nhưng giảm khả năng hiểu cấu hình. Nhóm có thể theo dõi thêm tỷ lệ lỗi ở tác vụ đầu tiên hoặc nhu cầu hỗ trợ sau kích hoạt.

Một chỉ số có thể đóng vai trò khác nhau ở các dashboard. Điều quan trọng là giải thích nó đang hỗ trợ quyết định nào trong màn hình hiện tại.

### Ghép tỷ lệ với quy mô

Chỉ hiển thị tỷ lệ dễ che khuất mức độ ảnh hưởng. Tỷ lệ lỗi 20% trên 5 lượt thử khác với 20% trên 50.000 lượt thử. Chỉ hiển thị tổng số cũng có thể gây hiểu nhầm khi lưu lượng tăng.

Một thẻ tỷ lệ hữu ích thường có:

```text
Kích hoạt trong 7 ngày: 53,0%
795 / 1.500 tổ chức đủ điều kiện
So với cohort trước: giảm 7,0 điểm phần trăm
Cửa sổ quan sát: các cohort đều đã đủ 7 ngày
```

“Giảm 7 điểm phần trăm” khác với “giảm 7%”. Từ 60% xuống 53% là giảm 7 điểm phần trăm; mức giảm tương đối là 7 / 60 ≈ 11,7%. Trên dashboard, nên viết đầy đủ đơn vị thay vì chỉ dùng mũi tên và một con số.

### Không để nhãn chỉ số thay thế định nghĩa

Trước khi vẽ, cần có một hợp đồng chỉ số đủ rõ để người khác tính lại:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Tên và mục đích | Đo điều gì, hỗ trợ quyết định nào? |
| Đơn vị phân tích | Người dùng, tài khoản, tổ chức, đơn hàng hay phiên? |
| Tử số và mẫu số | Ai hoặc sự kiện nào được tính, cách loại trùng ra sao? |
| Điều kiện đủ | Loại trừ tài khoản thử nội bộ, bot, dữ liệu không hợp lệ như thế nào? |
| Cửa sổ quan sát | Theo ngày lịch, tuần lịch, hay số ngày kể từ một mốc? |
| Thời gian quy chiếu | Dùng thời điểm sự kiện hay thời điểm nhận dữ liệu? Múi giờ nào? |
| Phân đoạn | Thuộc tính được chốt tại lúc đăng ký hay lấy giá trị hiện tại? |
| Nguồn và độ trễ | Dữ liệu đến từ đâu, cập nhật theo cam kết nào? |
| Chủ sở hữu | Ai giải đáp định nghĩa và xử lý lỗi? |

Với sản phẩm B2B, nếu giá trị được tạo ở cấp tổ chức thì việc dùng số người dùng làm mẫu số có thể làm sai nhận định. Một tổ chức có 100 người dùng không nhất thiết tương đương 100 khách hàng độc lập.

### Mục tiêu, mốc so sánh và ngưỡng hành động là ba thứ khác nhau

- **Mục tiêu** là mức nhóm muốn đạt trong một khoảng thời gian xác định.
- **Mốc so sánh** có thể là kỳ trước, cohort trước, cùng kỳ hoặc nhóm đối chứng phù hợp.
- **Ngưỡng hành động** là điều kiện đã thống nhất để kiểm tra hoặc can thiệp.

Không tự tô đỏ mọi biến động âm. Chỉ số có thể dao động do quy mô mẫu, mùa vụ, cơ cấu khách hàng hoặc độ trễ ghi nhận. Một ngưỡng nên gắn với độ biến động bình thường, chi phí phản ứng, mức rủi ro và người chịu trách nhiệm. Nếu chưa có ngưỡng đáng tin, hãy ghi “chưa thiết lập” thay vì tạo cảm giác chính xác giả.

## 4. Tổ chức từ tổng quan đến bằng chứng

Một cấu trúc thực dụng gồm ba tầng:

```mermaid
flowchart TD
    A["Người xem và quyết định cần hỗ trợ"] --> B["Hợp đồng chỉ số và phạm vi so sánh"]
    B --> C{"Dữ liệu đủ tuổi và đạt kiểm tra chất lượng?"}
    C -->|Có| D["Tổng quan: mức lệch và quy mô ảnh hưởng"]
    C -->|Không| E["Cảnh báo giới hạn và giao xác minh dữ liệu"]
    D --> F["Giải thích: kênh, bước hoặc phân đoạn liên quan"]
    F --> G["Chi tiết: bằng chứng và giới hạn truy cập"]
    G --> H["Ghi quyết định hoặc câu hỏi cần điều tra"]
    H --> I["Người phụ trách và thời điểm đánh giá lại"]
    E --> I
    I --> B
```

Luồng này giữ ba câu hỏi của ba tầng: **mục tiêu nào đang lệch và ảnh hưởng bao nhiêu → lệch ở nhóm nào, bước nào, từ khi nào → bằng chứng nào hỗ trợ và ai cần xác minh**. Nhánh dữ liệu chưa đạt phải xuất hiện trước khi người xem gán ý nghĩa tốt/xấu cho biến động; vòng quay lại hợp đồng chỉ số nhắc nhóm kiểm tra lại định nghĩa khi đánh giá kết quả.

### Tầng tổng quan

Chỉ đưa các chỉ số cần cho câu hỏi chính. Mỗi chỉ số có giá trị hiện tại, xu hướng, mốc so sánh và ngữ cảnh về quy mô. Một khối tóm tắt có thể nêu phát hiện đã kiểm chứng, nhưng phải phân biệt số liệu quan sát với giả thuyết giải thích.

Ví dụ phù hợp:

> Tỷ lệ kích hoạt giảm 7 điểm phần trăm ở cohort đã đủ thời gian quan sát. Nhóm thu hút trả phí có mức giảm lớn hơn. Cần xác minh chất lượng dữ liệu và luồng onboarding trước khi điều chỉnh phân bổ nguồn lực.

Ví dụ không phù hợp:

> Chiến dịch mới làm onboarding kém đi, cần dừng ngay.

Câu thứ hai nhảy từ tương quan sang nguyên nhân và hành động khi chưa có bằng chứng đủ mạnh.

### Tầng giải thích

Cho phép phân tích theo một số chiều liên quan đến giả thuyết và quyền hành động: kênh thu hút, loại khách hàng, nền tảng, phiên bản hoặc bước trong hành trình. Ưu tiên các chiều có thể dẫn đến một bước xác minh hay hành động cụ thể.

Không nên mở hàng chục bộ lọc chỉ vì dữ liệu có sẵn. Người xem có thể vô tình kết hợp nhiều điều kiện, tạo một nhóm rất nhỏ rồi coi biến động ngẫu nhiên là phát hiện quan trọng.

### Tầng chi tiết

Hỗ trợ kiểm tra định nghĩa, truy xuất dữ liệu tổng hợp, xem danh sách công việc hoặc mở phân tích chuyên sâu. Việc truy cập dữ liệu cá nhân và xuất dữ liệu phải theo quyền của người dùng; không phải ai nhìn được tổng số cũng cần nhìn được từng khách hàng.

Giữ đường đi rõ ràng: người xem nên biết mình đang ở tầng nào, đã áp dụng bộ lọc gì và có thể quay lại tổng quan bằng cách nào.

## 5. Chọn biểu đồ theo câu hỏi

| Câu hỏi | Cách thể hiện phù hợp | Điều cần tránh |
|---|---|---|
| Hiện đang ở mức nào? | Thẻ số kèm mẫu số, mốc so sánh và xu hướng nhỏ | Một con số lớn không có đơn vị hoặc thời gian |
| Biến động từ khi nào? | Biểu đồ đường theo thời gian | So sánh kỳ chưa đủ dữ liệu với kỳ đã hoàn tất |
| Nhóm nào khác biệt? | Biểu đồ thanh, có quy mô mẫu | Xếp hạng nhóm quá nhỏ như bằng chứng chắc chắn |
| Rơi rụng ở bước nào? | Funnel với định nghĩa thứ tự và cửa sổ hoàn tất | Ghép các tổng sự kiện không thuộc cùng tập người dùng |
| Hành vi thay đổi sau đăng ký thế nào? | Bảng cohort theo tuổi cohort | Đọc ô chưa đủ thời gian như giá trị bằng 0 |
| Trải nghiệm điển hình và phần đuôi ra sao? | Phân phối, trung vị hoặc các phân vị phù hợp | Chỉ dùng trung bình khi nó che khuất nhóm chờ lâu |
| Cần tra con số chính xác nào? | Bảng có sắp xếp, đơn vị và nhãn rõ | Dùng quá nhiều biểu đồ thay cho bảng tra cứu |

### Quy tắc so sánh cần nhìn thấy được

- Ghi rõ khoảng thời gian và múi giờ, nhất là khi có người xem ở nhiều khu vực.
- Với tuần hoặc tháng đang chạy, gắn nhãn “chưa hoàn tất”. Chỉ so sánh cùng mức hoàn tất khi cách đó phù hợp với câu hỏi.
- Với cohort, chỉ tính tỷ lệ của những đối tượng đã có đủ cửa sổ quan sát hoặc đánh dấu rõ ô chưa trưởng thành.
- Thể hiện số tuyệt đối bên cạnh tỷ lệ khi cần hiểu quy mô.
- Không đổi trục, khoảng thời gian hoặc phạm vi bộ lọc âm thầm giữa các biểu đồ có chủ đích so sánh.
- Với biểu đồ thanh, thông thường nên bắt đầu trục giá trị từ 0. Nếu cần phóng đại một khoảng biến động bằng cách khác, phải làm rõ cách đọc để tránh gây hiểu sai.
- Không dùng hai trục khác đơn vị nếu nó làm người xem tưởng hai đường có quan hệ chặt chẽ hơn thực tế. Hai biểu đồ đặt cạnh nhau thường dễ đọc hơn.

### Màu sắc mang nghĩa, không chỉ trang trí

Một chỉ số tăng chưa chắc là tốt. Số yêu cầu hỗ trợ tăng có thể do tăng trưởng khách hàng hoặc do lỗi sản phẩm. Chỉ dùng màu tốt/xấu khi ý nghĩa đã được xác định trong ngữ cảnh.

Không chỉ dùng đỏ và xanh để truyền đạt trạng thái. Thêm chữ, biểu tượng hoặc kiểu nét; giữ nhãn và độ tương phản dễ đọc. Người xem cần hiểu được kết luận chính cả khi in thang xám hoặc không phân biệt được một số màu.

Đây cũng là nội dung của [WCAG 2.2, giải thích tiêu chí 1.4.1](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): màu không được là cách duy nhất truyền đạt thông tin. Đáp ứng riêng tiêu chí này chưa đồng nghĩa toàn bộ dashboard đạt khả năng tiếp cận.

## 6. Thiết kế bố cục và tương tác có chủ đích

Phác thảo bằng chữ trước khi xây dựng:

```text
KÍCH HOẠT TỔ CHỨC MỚI | Dùng cho rà soát sản phẩm hằng tuần
Phạm vi: gói dùng thử | Múi giờ: theo hợp đồng chỉ số | Cohort: đã đủ 7 ngày
Dữ liệu đến hết: mốc bao phủ nguồn | Lần tải thành công: mốc xử lý | Trạng thái: kết quả kiểm tra nguồn

[Tỷ lệ kích hoạt] [Số tổ chức kích hoạt] [Chỉ số bảo vệ]
  Giá trị + mẫu số + thay đổi + mốc so sánh trên từng thẻ

[Xu hướng các cohort đã đủ thời gian quan sát]

[Kích hoạt theo kênh + quy mô] [Rơi rụng theo bước]

Phát hiện đã xác minh | Giả thuyết cần kiểm tra | Người phụ trách
Định nghĩa chỉ số | Giới hạn dữ liệu | Mở phân tích chi tiết
```

Các nguyên tắc quan trọng:

1. **Thông tin cần cho quyết định chính xuất hiện trước.** Không bắt người xem cuộn qua nhiều chỉ số hoạt động mới thấy kết quả sản phẩm.
2. **Bộ lọc đang áp dụng luôn nhìn thấy.** Nếu lọc một biểu đồ nhưng không lọc các thẻ phía trên, giao diện phải nói rõ phạm vi đó.
3. **Có cách đặt lại trạng thái.** Người mở một liên kết chia sẻ phải biết đang xem mặc định hay một lát cắt đặc biệt.
4. **Nhãn đủ để hiểu mà không cần rê chuột.** Công thức chi tiết có thể nằm trong phần giải thích, nhưng đơn vị và thời gian không nên bị giấu hết trong chú giải nổi.
5. **Bản xuất vẫn giữ ngữ cảnh.** Ảnh, PDF hoặc bảng xuất cần chứa thời gian, bộ lọc, thời điểm cập nhật và định nghĩa rút gọn liên quan.
6. **Tốc độ tải phù hợp với công việc.** Nếu phải tổng hợp lâu, có thể dùng dữ liệu tính trước và ghi rõ độ mới, thay vì hứa cập nhật tức thời nhưng thường xuyên thất bại.

Đừng biến mọi biểu đồ thành nút bấm nếu người dùng không biết thao tác đó làm gì. Một tương tác chỉ có ích khi nó giảm công sức trả lời câu hỏi hoặc chuyển người xem sang bước làm việc tiếp theo.

[Tableau Help về dashboard hiệu quả](https://help.tableau.com/current/pro/desktop/en-us/dashboards_best_practices.htm) hướng dẫn giới hạn số góc nhìn để giữ trọng tâm, thiết kế theo kích thước hiển thị thực tế và làm rõ bộ lọc. Đó là gợi ý thiết kế, không phải số lượng biểu đồ bắt buộc cho mọi sản phẩm.

## 7. Sản phẩm mẫu: dashboard ưu tiên cải thiện kích hoạt

### Bối cảnh và định nghĩa

Giả sử **Nhịp** là sản phẩm quản lý lịch hẹn cho tổ chức nhỏ. Nhóm sản phẩm cần chọn giữa đầu tư thêm vào thu hút tổ chức mới và cải thiện onboarding trong chu kỳ tới.

Trong tình huống học tập này:

- Đơn vị phân tích là **tổ chức**, không phải số thành viên.
- Cohort được xác định theo tuần tạo tổ chức, cùng một múi giờ đã thống nhất.
- Một tổ chức được tính là kích hoạt khi hoàn thành cả hai việc: tạo lịch hẹn đầu tiên và có ít nhất một thành viên được mời chấp nhận lời mời trong vòng 7 ngày kể từ lúc tạo tổ chức.
- Mỗi tổ chức chỉ được tính một lần trong mẫu số và tối đa một lần trong tử số.
- Chỉ đưa các cohort đã đủ 7 ngày quan sát vào phép so sánh. Hai cohort A và B dưới đây đều đã đủ cửa sổ này.
- Kênh thu hút được gán tại thời điểm tạo tổ chức. Hai nhóm trong bảng loại trừ nhau và bao phủ toàn bộ mẫu; tài khoản thử nội bộ đã được loại theo cùng một quy tắc.

Kích hoạt là chỉ báo giá trị ban đầu trong tình huống này. Nó chưa thay thế việc đo giữ chân, chất lượng trải nghiệm hoặc kết quả kinh doanh lâu dài.

### Dữ liệu

| Kênh thu hút | Tổ chức mới, A | Kích hoạt, A | Tỷ lệ A | Tổ chức mới, B | Kích hoạt, B | Tỷ lệ B |
|---|---:|---:|---:|---:|---:|---:|
| Tự nhiên | 700 | 490 | 70,0% | 700 | 490 | 70,0% |
| Trả phí | 500 | 230 | 46,0% | 800 | 305 | 38,125% |
| **Tổng** | **1.200** | **720** | **60,0%** | **1.500** | **795** | **53,0%** |

Tổng tỷ lệ được tính bằng tổng tử số chia tổng mẫu số, không phải trung bình cộng đơn giản của tỷ lệ hai kênh. Trên giao diện có thể làm tròn tỷ lệ trả phí B thành 38,1%, nhưng phép tính nên dùng dữ liệu chưa làm tròn.

### Đọc số liệu trước khi quyết định

- Tổ chức mới tăng từ 1.200 lên 1.500, tương đương **25,0%**.
- Tổ chức kích hoạt tăng từ 720 lên 795, tương đương khoảng **10,4%**.
- Tỷ lệ kích hoạt giảm từ 60,0% xuống 53,0%, tức **7,0 điểm phần trăm**.
- Tỷ trọng tổ chức đến từ kênh trả phí tăng từ khoảng 41,7% lên 53,3%.
- Tỷ lệ kích hoạt của kênh tự nhiên không đổi; tỷ lệ của kênh trả phí giảm **7,875 điểm phần trăm**.

Một dashboard chỉ hiển thị số tổ chức kích hoạt sẽ kể câu chuyện tăng trưởng. Một dashboard chỉ hiển thị tỷ lệ sẽ kể câu chuyện suy giảm. Cả hai đều thiếu nếu không cho thấy quy mô và cơ cấu kênh.

Có thể làm một phép phân rã mô tả: giữ nguyên tỷ lệ từng kênh của A nhưng áp dụng cơ cấu kênh của B thì tỷ lệ tổng là:

```text
(700 × 70% + 800 × 46%) / 1.500
= 858 / 1.500
= 57,2%
```

Theo cách phân rã lấy tỷ lệ A làm mốc này, thay đổi cơ cấu gắn với mức giảm từ 60,0% xuống 57,2%, tức 2,8 điểm phần trăm. Phần chênh còn lại từ 57,2% xuống 53,0% là 4,2 điểm phần trăm, gắn với thay đổi tỷ lệ trong kênh. Đây là phép mô tả số học theo một mốc quy chiếu cụ thể, không phải bằng chứng rằng kênh trả phí gây ra mức giảm.

Chưa thể kết luận chất lượng chiến dịch giảm, giao diện bị lỗi hay nhu cầu của khách hàng mới khác trước. Các giả thuyết đó cần dữ liệu và cách kiểm chứng riêng.

### Ba góc nhìn từ cùng một bộ dữ liệu

**Trang cho Product Lead**

- Câu hỏi: có cần ưu tiên điều tra và cải thiện kích hoạt trong chu kỳ tới không?
- Nội dung đầu trang: tỷ lệ, tử số/mẫu số, xu hướng cohort, quy mô ảnh hưởng và chỉ số bảo vệ được nhóm chọn.
- Điểm nhấn: tổng số tăng nhưng hiệu suất kích hoạt giảm; cần xem cả cơ cấu kênh và thay đổi trong từng kênh.
- Bước tiếp theo: giao người xác minh dữ liệu và khoanh vùng trước khi chốt phân bổ nguồn lực.

**Trang cho PM phụ trách onboarding**

- Câu hỏi: tổ chức gặp trở ngại ở bước nào và trong nhóm nào?
- Nội dung: funnel của cùng các cohort, thời gian qua từng bước, phân đoạn kênh và phiên bản có liên quan.
- Giới hạn: bảng hiện có chưa chứa dữ liệu từng bước, nên dashboard không được bịa ra một bước đang gây rơi rụng.
- Bước tiếp theo: kiểm tra dữ liệu sự kiện, phân tích hành trình và đối chiếu với nghiên cứu người dùng hoặc phản hồi hỗ trợ phù hợp.

**Trang cho nhóm growth**

- Câu hỏi: cần kiểm tra chiến dịch hoặc nhóm đối tượng nào trước?
- Nội dung: tổ chức mới, tỷ lệ kích hoạt theo kênh; chỉ thêm phân đoạn chiến dịch và chi phí khi đã có dữ liệu cùng phạm vi và định nghĩa.
- Giới hạn: chưa có chi phí nên không tính chi phí trên một tổ chức kích hoạt hay lợi tức đầu tư từ bảng trên.
- Bước tiếp theo: kiểm tra cơ cấu chiến dịch, tính nhất quán của gán nguồn và chất lượng người dùng sau đăng ký.

Các trang khác nhau về thứ tự câu hỏi và chiều phân tích, không khác nhau về định nghĩa “kích hoạt trong 7 ngày”.

### Đầu ra hoàn chỉnh: đặc tả dashboard Product Lead

Đầu ra dưới đây là bản đặc tả nghiệp vụ để dựng và nghiệm thu prototype từ dữ liệu A/B, không phải một dashboard vận hành đã kết nối nguồn. Nó dùng đúng dữ kiện đã có; lịch cohort cụ thể, dấu thời gian nguồn và số đo bảo vệ phải được chủ sở hữu cung cấp trước khi phát hành bản vận hành.

| Thành phần | Nội dung phải hiển thị hoặc thực hiện |
|---|---|
| Tiêu đề và nhiệm vụ | “Nhịp — Kích hoạt tổ chức mới”; hỗ trợ Product Lead chọn ưu tiên điều tra trước khi phân bổ sprint, xem hằng tuần |
| Ngữ cảnh chung | Cohort A so với B, đều đủ 7 ngày; đơn vị tổ chức; kênh gán lúc tạo; đã loại thử nội bộ; dùng chung múi giờ của nguồn, không tự chuyển múi giờ giữa các trang |
| Thẻ kết quả | “Kích hoạt trong 7 ngày — B: 53,0% (795/1.500 tổ chức); A: 60,0% (720/1.200); giảm 7,0 điểm phần trăm” |
| Thẻ quy mô | “Tổ chức kích hoạt — B: 795; A: 720; tăng 75 tổ chức, khoảng 10,4%”; dòng phụ: “Tổ chức mới: 1.500 so với 1.200, tăng 25,0%” |
| Thẻ bảo vệ | “Lỗi tác vụ đầu tiên sau kích hoạt: chưa có dữ liệu”; đây là chỉ số đề xuất, chưa có định nghĩa vận hành hay giá trị để chấm đạt |
| Tầng giải thích | Bảng theo kênh ở trên, kèm tử số/mẫu số và tỷ lệ A/B; chỉ có hai cohort nên dùng so sánh A/B, không vẽ thành xu hướng dài hạn |
| Bộ lọc | Mặc định tất cả kênh; chọn kênh cập nhật cả hai thẻ số và bảng, giữ cặp A/B; hiện nhãn kênh đang chọn và nút “Đặt lại” |
| Phân tích chưa sẵn sàng | Funnel ghi “Chưa có dữ liệu theo bước”; không suy từ tổng kích hoạt ra số tổ chức rơi rụng ở từng bước |
| Kết luận hiển thị | “Quy mô kích hoạt tăng nhưng tỷ lệ giảm. Cần xác minh dữ liệu và phân tích kênh trả phí trước khi chốt ưu tiên; chưa xác định nguyên nhân” |
| Chất lượng và xuất bản | Prototype ghi “Dữ liệu giả định A/B; chưa nối nguồn vận hành”. Bản vận hành phải có ranh giới cohort, múi giờ cụ thể, mốc bao phủ và lần tải; thiếu các trường đó thì chưa nghiệm thu, không hiện trạng thái dữ liệu đạt |
| Hành động và quyền | PM xác minh định nghĩa, gán kênh và hành trình; growth kiểm tra cơ cấu chiến dịch; Product Lead xem lại trước buổi chốt sprint. Bản tổng hợp không chứa danh tính; mọi trang chi tiết và xuất dữ liệu phải kiểm tra quyền riêng |

**Bảng quyết định cho cùng màn hình:** kiểm tra chất lượng trước khi diễn giải biến động; chỉ áp dụng hàng “đủ dữ liệu” sau khi loại các trạng thái lỗi.

| Điều kiện | Cách hiển thị | Bước tiếp theo |
|---|---|---|
| Cohort chưa đủ 7 ngày | “Chưa hoàn tất cửa sổ”, không đưa vào tỷ lệ so sánh đã trưởng thành | Chờ đủ cửa sổ; không xếp hạng với A/B |
| Nguồn trễ hoặc mất kiểm tra bao phủ | Cảnh báo; số liệu của lần chốt hợp lệ gần nhất nếu có phải gắn nhãn cũ, không tô trạng thái đạt | Chủ sở hữu dữ liệu xác minh trước khi quyết định |
| Bộ lọc không có tổ chức đủ điều kiện | Mẫu số 0; tỷ lệ “Không áp dụng”, có nút đặt lại | Kiểm tra phạm vi, không coi là hiệu suất 0% |
| Đủ dữ liệu, tổng số tăng nhưng tỷ lệ giảm như A/B | Hiện đồng thời 795 và 53,0%, nhãn giảm 7,0 điểm phần trăm | Điều tra cơ cấu và tỷ lệ theo kênh; chưa tự dừng thu hút |
| Chưa có số đo bảo vệ hoặc chi phí | Hiện rõ trường nào chưa đo; không tính lợi tức hay tuyên bố an toàn toàn diện | Bổ sung hợp đồng và nguồn đo tương ứng |

**Acceptance Criteria theo Given–When–Then:**

1. **Given** dữ liệu A/B hợp lệ, **When** mở mặc định tất cả kênh, **Then** thẻ B là 795/1.500 = 53,0%, chênh A là −7,0 điểm phần trăm; bảng kênh khớp tổng. Điều này kiểm tra phép tính lẫn cách ghi đơn vị.
2. **Given** đang ở mặc định, **When** chọn “Trả phí”, **Then** B là 305/800 = 38,125% (hiển thị 38,1%), A là 230/500 = 46,0%, chênh khoảng −7,9 điểm phần trăm; thẻ quy mô B là 305, không còn 795. “Đặt lại” khôi phục các tổng ban đầu.
3. **Given** bộ lọc cho mẫu số 0, **When** đọc hoặc xuất dashboard, **Then** tỷ lệ là “Không áp dụng”, không phải 0%; bản xuất giữ nhãn bộ lọc và trạng thái này.
4. **Given** nguồn bị trễ hoặc cohort chưa đủ tuổi, **When** tới buổi rà soát, **Then** dashboard hiển thị giới hạn tương ứng và không đưa kết luận tăng/giảm như số liệu đã hoàn tất.
5. **Given** người xem không được phép truy cập danh sách tổ chức, **When** mở đường dẫn chi tiết hoặc yêu cầu xuất danh sách, **Then** quyền đó vẫn bị chặn dù người xem được đọc tổng số. Không chỉ giấu nút trên giao diện.

**Vì sao chọn thiết kế này?**

1. **Tỷ lệ và quy mô đứng cạnh nhau** để ngăn cả hai kết luận phiến diện “tăng số là tốt” và “giảm tỷ lệ là mất số khách hàng”. Dữ liệu A/B minh họa hai chiều có thể đi ngược nhau.
2. **Một bộ lọc chung và một định nghĩa kích hoạt** giữ được tính đối chiếu giữa thẻ và bảng. Tên kênh hiện rõ giúp người nhận ảnh xuất không tưởng 38,1% là tỷ lệ của toàn bộ tổ chức.
3. **Giới hạn nằm ngay trên sản phẩm đầu ra**, không giấu trong tài liệu triển khai: chi phí, dữ liệu từng bước và chỉ số bảo vệ đều chưa có. Nhờ đó nhóm vẫn ra quyết định điều tra mà không giả vờ đã chứng minh nguyên nhân hoặc hiệu quả đầu tư.
4. **Trạng thái ngoại lệ có hành động riêng** để người xem biết lúc nào cần kiểm tra nguồn thay vì sửa onboarding. Các trường hợp mẫu số 0, cohort non và nguồn trễ không bị ép chung thành màu đỏ hoặc giá trị 0.

## 8. Thiết kế cho dữ liệu thiếu, trễ và thay đổi

Người xem cần biết có thể tin số liệu đến mức nào. Chỉ một nhãn “cập nhật hôm nay” thường chưa đủ vì lần tải gần nhất có thể thành công trong khi dữ liệu sự kiện vẫn thiếu.

Nên phân biệt:

- **Thời điểm dữ liệu bao phủ:** dữ liệu sự kiện đã đầy đủ đến mốc nào theo cam kết hiện có.
- **Lần xử lý hoặc tải thành công gần nhất:** hệ thống đã chạy lúc nào.
- **Trạng thái kiểm tra chất lượng:** có mất nguồn, tăng trùng lặp, thiếu định danh hay thay đổi sơ đồ dữ liệu không.

### Các trạng thái phải được thiết kế trước

| Trạng thái | Cách hiển thị nên dùng | Điều không nên làm |
|---|---|---|
| Giá trị thực bằng 0 | Hiển thị 0, giữ đơn vị và phạm vi | Đánh đồng với chưa có dữ liệu |
| Mẫu số bằng 0 | “Không áp dụng” hoặc “chưa có mẫu số”, kèm giải thích | Hiển thị tỷ lệ 0% như một kết quả hợp lệ |
| Dữ liệu chưa đến đủ | “Chưa đủ dữ liệu”, nêu mốc dự kiến nếu biết | Điền 0 hoặc giữ số cũ mà không báo |
| Cohort chưa đủ tuổi | Đánh dấu chưa hoàn tất; loại khỏi so sánh cần đủ cửa sổ | Xếp hạng cùng cohort đã trưởng thành |
| Bộ lọc không có bản ghi | Nêu bộ lọc hiện tại và cho phép đặt lại | Một trang trống không giải thích |
| Nguồn lỗi hoặc dữ liệu quá cũ | Cảnh báo nổi bật, nêu ảnh hưởng đến quyết định | Tiếp tục tô xanh trạng thái dựa trên số cũ |
| Nhóm quá nhỏ để công bố | Ẩn hoặc gộp theo chính sách, giải thích việc che dữ liệu | Để lộ danh tính qua bảng chi tiết hoặc phép trừ |

Đừng dùng dashboard như nơi lưu dữ liệu cá nhân mặc định. Thiết kế phân quyền từ tầng dữ liệu, áp dụng cho cả đường dẫn chi tiết và xuất dữ liệu. Giảm thông tin nhận dạng đến mức cần cho công việc; việc che một cột trên giao diện chưa bảo đảm dữ liệu đã được bảo vệ.

Khi sửa định nghĩa một chỉ số, cần ghi phiên bản và thời điểm có hiệu lực. Nếu tính lại lịch sử thì nêu rõ; nếu không thể tính lại thì đánh dấu điểm đứt trong chuỗi thời gian. Không để người xem tưởng một thay đổi cách đo là thay đổi hành vi người dùng.

## 9. Nối dashboard với hành động mà không tự động hóa kết luận

Một dashboard có ích nên dẫn đến một trong những kết quả:

- Tiếp tục theo dõi vì kết quả nằm trong phạm vi chấp nhận.
- Xác minh dữ liệu trước khi tin vào biến động.
- Điều tra một vấn đề đã được khoanh vùng.
- Đưa ra quyết định trong phạm vi đã được thống nhất.
- Ghi nhận chưa đủ bằng chứng và chỉ rõ dữ liệu còn thiếu.

Có thể đặt bên cạnh biểu đồ một bảng theo dõi ngắn:

| Quan sát | Cần xác minh | Người phụ trách | Khi nào xem lại |
|---|---|---|---|
| Kích hoạt tổng giảm 7 điểm phần trăm | Cohort đã đủ tuổi và định nghĩa không đổi? | Chủ sở hữu chỉ số | Trước buổi chốt ưu tiên |
| Kênh trả phí giảm trong khi tự nhiên ổn định | Gán kênh, cơ cấu chiến dịch, khác biệt hành trình | PM và growth | Theo kế hoạch điều tra |

Tách bảng này khỏi bảng dữ kiện để người xem biết đâu là số đo, đâu là công việc đang chờ xử lý.

### Dashboard và cảnh báo phục vụ hai nhu cầu khác nhau

Dashboard phù hợp với việc chủ động xem và phân tích. Cảnh báo phù hợp khi một điều kiện cần phản ứng trước kỳ xem tiếp theo. Nếu thiết kế thêm cảnh báo, phải chốt người nhận, ngưỡng, khoảng thời gian đánh giá, điều kiện đủ mẫu, hành động mong đợi và cách tránh gửi lặp.

Không phải mọi mũi tên đi xuống đều cần một thông báo. Cảnh báo không có người xử lý hoặc không thay đổi hành động sẽ làm người dùng quen với việc bỏ qua cả các cảnh báo quan trọng.

Với tác động của một tính năng hoặc lần ra mắt, dashboard mô tả giúp quan sát diễn biến. Nếu cần trả lời “chính thay đổi này có tạo ra kết quả không”, nhóm cần một thiết kế đánh giá nhân quả phù hợp, thay vì chỉ so sánh trước và sau trên màn hình.

## 10. Kiểm thử bằng nhiệm vụ ra quyết định

Trước khi xây dựng đầy đủ, cho người xem chính thử bản phác thảo hoặc bản có dữ liệu mẫu. Giao một nhiệm vụ gần công việc thật, tránh hướng dẫn họ bấm vào biểu đồ nào.

Ví dụ nhiệm vụ:

> Bạn có một buổi chốt ưu tiên sắp tới. Hãy dùng dashboard để xác định kích hoạt có vấn đề cần điều tra không, nhóm nào cần xem trước, và điều gì bạn chưa thể kết luận.

Quan sát người dùng có làm được các việc sau không:

- Xác định đúng phạm vi và khoảng thời gian đang xem.
- Phân biệt số tổ chức mới với số tổ chức kích hoạt.
- Nhận ra tỷ lệ giảm dù tổng số kích hoạt tăng.
- Tìm được phân đoạn liên quan mà không mất dấu bộ lọc.
- Nhận biết dữ liệu chưa đủ tuổi, thiếu hoặc trễ.
- Nêu được bước tiếp theo và giới hạn của bằng chứng.

Đừng chỉ hỏi “dashboard có đẹp không?”. Hãy hỏi “bạn sẽ quyết định gì từ những gì vừa thấy?” và “bạn tự tin đến mức nào, vì sao?”. Nếu hai người đọc ra hai phạm vi đo khác nhau thì cần sửa nhãn hoặc bố cục, không chỉ tổ chức thêm một buổi hướng dẫn.

### Tiêu chí nghiệm thu có thể thống nhất

- Chỉ số chính được đối chiếu với một phép tính độc lập trên cùng định nghĩa.
- Tử số, mẫu số, đơn vị và cửa sổ thời gian có thể tra cứu được.
- Các bộ lọc áp dụng nhất quán theo phạm vi đã công bố.
- Người xem hoàn thành được nhiệm vụ ưu tiên mà không cần người thiết kế dẫn đường.
- Trạng thái lỗi, chưa có dữ liệu và chưa đủ cửa sổ quan sát hiển thị khác nhau.
- Quyền truy cập hoạt động ở cả trang tổng hợp, trang chi tiết và thao tác xuất.
- Mức độ mới và thời gian tải đáp ứng nhu cầu quyết định đã chốt.

Mục tiêu về thời gian hoàn thành nhiệm vụ hoặc thời gian tải nên được đặt theo bối cảnh sử dụng và kiểm thử thực tế, không sao chép một con số chung cho mọi dashboard.

## 11. Duy trì dashboard sau khi ra mắt

Dashboard cũng là một sản phẩm nội bộ: có người dùng, nhu cầu thay đổi, chi phí bảo trì và nguy cơ lỗi thời.

Chỉ định rõ:

- **Chủ sở hữu nghiệp vụ:** giữ câu hỏi và quyết định cần hỗ trợ còn phù hợp.
- **Chủ sở hữu định nghĩa:** chịu trách nhiệm về logic chỉ số và cách giải thích.
- **Chủ sở hữu dữ liệu:** xử lý nguồn, chất lượng và độ trễ theo phân công.
- **Người sử dụng chính:** phản hồi khi cách trình bày không hỗ trợ công việc.

Các vai trò có thể do cùng một người đảm nhiệm trong nhóm nhỏ, nhưng trách nhiệm không nên bị bỏ trống.

Định kỳ xem lại dashboard dựa trên những quyết định thật đã được hỗ trợ, thời gian tìm bằng chứng, chỗ thường bị hiểu sai và các vấn đề dữ liệu. Số lượt mở trang là tín hiệu sử dụng, chưa đủ chứng minh giá trị. Một dashboard được mở ít nhưng phục vụ quyết định ngân sách định kỳ vẫn có thể quan trọng.

Khi một mục tiêu kết thúc, nên gộp, lưu trữ hoặc ngừng dashboard tương ứng. Dashboard không còn chủ sở hữu hoặc không còn hỗ trợ quyết định nào cần được xử lý thay vì để xuất hiện như một nguồn đáng tin mãi mãi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gom tất cả chỉ số cho mọi chức danh vào một trang | Thiết kế theo dữ liệu sẵn có thay vì nhiệm vụ; người xem không tìm ra bằng chứng cho quyết định chính | Viết lại bản cam kết người xem–quyết định–nhịp sử dụng; đưa kết quả cần quyết định lên đầu, chuyển chẩn đoán sang tầng sau |
| Ghi “B giảm 7%” khi từ 60% xuống 53% | Nhầm thay đổi tương đối với điểm phần trăm; người xem đánh giá sai độ lớn biến động | Sai: “−7%”. Đúng: “−7,0 điểm phần trăm; giảm tương đối khoảng 11,7% so với A”, kèm 795/1.500 |
| Lấy trung bình tỷ lệ hai kênh để ra tỷ lệ toàn bộ | Bỏ qua mẫu số khác nhau; mức tổng bị sai và có thể dẫn đến ưu tiên sai | Dùng (490 + 305)/(700 + 800) = 53,0%, không dùng (70% + 38,125%)/2 = 54,0625% |
| Chọn “Trả phí” nhưng thẻ tổng vẫn là 795 còn bảng chỉ còn 305 | Phạm vi bộ lọc giữa các thành phần không thống nhất; người xem đang so hai tập tổ chức khác nhau | Trong thiết kế mẫu, cho bộ lọc cập nhật cả thẻ và bảng; kiểm thử B = 305/800 và nút đặt lại B = 795/1.500 |
| Điền 0 cho nguồn chưa tới, mẫu số 0 hoặc cohort chưa đủ tuổi | Nhầm trạng thái dữ liệu với hành vi thật; nhóm có thể xử lý một “sự cố kích hoạt” không tồn tại | Phân biệt “Chưa đủ dữ liệu”, “Không áp dụng” và “Chưa hoàn tất cửa sổ”; chỉ hiển thị 0% khi tử số 0 trên mẫu số dương hợp lệ |
| Tô xanh vì tổng kích hoạt tăng hoặc tuyên bố chiến dịch gây giảm tỷ lệ | Bỏ qua quy mô và cơ cấu, nhảy từ mô tả sang nhân quả; dễ dừng nhầm kênh hoặc giải pháp | Hiện số lượng cùng tỷ lệ, bảng kênh và phần “chưa biết”; giao xác minh dữ liệu rồi chọn phương pháp kiểm chứng giả thuyết |
| Chỉ dùng đỏ/xanh và chỉ giấu nút xuất danh sách | Bỏ qua khả năng tiếp cận và kiểm soát truy cập thật; một số người không đọc được trạng thái, người khác có thể mở thẳng dữ liệu chi tiết | Thêm nhãn chữ/biểu tượng; kiểm thử không dựa vào màu và kiểm tra quyền ở tầng dữ liệu cho cả đường dẫn chi tiết lẫn xuất file |

## Bài thực hành

Các bài độc lập dưới đây tăng từ mô tả quyết định đến tính toán, diễn giải, xử lý biên và thiết kế nghiệm thu. Mọi dữ kiện bổ sung đều là giả định của riêng bài đó, không phải số liệu vận hành Nhịp.

### Bài 1 — Chốt người xem và quyết định

**Đầu vào:** Product Lead họp hằng tuần để chọn ưu tiên sprint giữa thu hút tổ chức mới và cải thiện onboarding. Có tỷ lệ kích hoạt trong 7 ngày của các cohort đủ tuổi và số tổ chức kích hoạt; chưa có số đo bảo vệ, dữ liệu chi phí hay kết quả thử nghiệm.

**Đầu ra:** Viết bản cam kết dashboard tối đa sáu dòng gồm người xem, quyết định, câu hỏi, nhịp sử dụng, chỉ số và giới hạn. Chọn ba vị trí thẻ đầu trang, ghi rõ thẻ nào chưa có dữ liệu; không tự đặt giá trị cho thẻ đó.

### Bài 2 — Tính và ghi nhãn đúng

**Đầu vào:** Cohort A có 720/1.200 tổ chức kích hoạt. Cohort B gồm tự nhiên 490/700 và trả phí 305/800; hai kênh loại trừ nhau, bao phủ toàn mẫu, cả A/B đều đủ 7 ngày và dùng cùng định nghĩa.

**Đầu ra:** Tính tỷ lệ B, thay đổi theo điểm phần trăm so với A, thay đổi tương đối của tỷ lệ và tăng trưởng số tổ chức kích hoạt. Viết nguyên văn nhãn thẻ B có tử số/mẫu số, cửa sổ và mốc so sánh; giải thích vì sao không lấy trung bình hai tỷ lệ kênh.

### Bài 3 — Chọn hình theo câu hỏi và dữ liệu thật có

**Đầu vào:** Hai cohort đủ tuổi có dữ liệu theo kênh: A tự nhiên 490/700, trả phí 230/500; B tự nhiên 490/700, trả phí 305/800. Không có dấu thời gian từng bước onboarding, không có chuỗi nhiều tuần, không có chi phí.

**Đầu ra:** Đề xuất hai góc nhìn ở tầng giải thích: một có thể dựng ngay và một cần thu thập thêm dữ liệu. Với mỗi góc nhìn, nêu câu hỏi, dạng bảng/biểu đồ, trường dữ liệu cần dùng và giới hạn; không dựng số rơi rụng hay xu hướng dài hạn từ tổng hai cohort.

### Bài 4 — Sửa kết luận vượt bằng chứng

**Đầu vào:** Tổng kích hoạt tăng từ 720 lên 795, tỷ lệ giảm từ 60,0% xuống 53,0%; tỷ trọng trả phí tăng, tỷ lệ tự nhiên giữ 70,0% còn trả phí giảm từ 46,0% xuống 38,125%. Chưa kiểm tra chất lượng dữ liệu và chưa có thử nghiệm. Đồng nghiệp viết: “Tô xanh toàn trang vì onboarding đã tốt lên; dừng chiến dịch mới là đủ để sửa tỷ lệ.”

**Đầu ra:** Viết nhận xét thay thế trong tối đa ba câu, gồm bằng chứng định lượng, điều chưa thể kết luận và một bước xác minh có người chịu trách nhiệm. Chỉ rõ hai suy diễn sai trong nhận xét cũ.

### Bài 5 — Xử lý trạng thái biên

**Đầu vào:** Bốn lát cắt độc lập: X có 0 kích hoạt/0 tổ chức đủ điều kiện; Y có 0/40, cohort đã đủ 7 ngày và dữ liệu đầy đủ; Z có 12/30 nhưng cohort mới 3 ngày trong khi chỉ số cần 7 ngày; W có số liệu ở lần chốt hợp lệ gần nhất là 24/60 nhưng dữ liệu nguồn cũ 48 giờ, vượt độ trễ chấp nhận 24 giờ của riêng bài này.

**Đầu ra:** Lập bảng bốn hàng với nhãn tỷ lệ/trạng thái, có được so sánh như cohort hoàn tất không và hành động tiếp theo. Với W, nói rõ nếu giữ số cũ trên màn hình thì phải ghi gì; không tự xem dữ liệu cũ là hiện tại.

### Bài 6 — Thiết kế và nghiệm thu theo nhiệm vụ

**Đầu vào:** Product Lead cần quyết định có ưu tiên điều tra kích hoạt trong sprint tới. A = 720/1.200, B = 795/1.500, đều đủ 7 ngày; B trả phí = 305/800 và A trả phí = 230/500. Chưa có số đo bảo vệ hay dữ liệu funnel. PM được xem tổng hợp nhưng không được xuất danh sách tổ chức; chủ sở hữu dữ liệu chịu trách nhiệm xác minh nguồn trước buổi chốt sprint.

**Đầu ra:** Phác thảo sáu khối của dashboard có trạng thái thiếu dữ liệu và đường đến hành động; viết hai tiêu chí Given–When–Then, một cho bộ lọc trả phí và một cho quyền xuất. Đặt một nhiệm vụ kiểm thử không chỉ sẵn chỗ bấm, kèm ba dấu hiệu quan sát đạt/không đạt và người tiếp nhận vấn đề sau kiểm thử.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Một bản cam kết sáu dòng hợp lệ:

1. Người xem chính: Product Lead; nhóm sản phẩm dùng cùng định nghĩa để chuẩn bị bằng chứng.
2. Quyết định: chọn ưu tiên sprint giữa thu hút và cải thiện onboarding sau khi xác minh dữ liệu.
3. Câu hỏi: kích hoạt đang lệch ở đâu, ảnh hưởng bao nhiêu tổ chức, cần điều tra gì trước?
4. Nhịp sử dụng: rà soát hằng tuần trước buổi chốt sprint.
5. Chỉ số: tỷ lệ kích hoạt 7 ngày, số tổ chức kích hoạt và vị trí chỉ số bảo vệ đang chờ định nghĩa/nguồn đo.
6. Giới hạn: chỉ dùng cohort đủ tuổi; chưa xác định nguyên nhân, hiệu quả chi phí hoặc tác động nhân quả.

Ba thẻ lần lượt có thể là tỷ lệ, số kích hoạt, chỉ số bảo vệ. Thẻ thứ ba phải ghi chưa có dữ liệu chứ không tạo một giá trị “đạt”, vì chưa có dữ liệu để xác nhận đánh đổi chất lượng.

**Bài 2.** B = (490 + 305)/(700 + 800) = 795/1.500 = **53,0%**. Chênh A = 53,0% − 60,0% = **−7,0 điểm phần trăm**; thay đổi tương đối = (53 − 60)/60 ≈ **−11,7%**. Số kích hoạt tăng (795 − 720)/720 ≈ **10,4%**, không phải 25,0%: 25,0% là tăng trưởng số tổ chức mới.

Nhãn mẫu: “Kích hoạt trong 7 ngày — cohort B: 53,0% (795/1.500 tổ chức); giảm 7,0 điểm phần trăm so với A; cả hai cohort đã đủ cửa sổ quan sát.” Mỗi kênh có quy mô khác nhau nên tổng phải bằng tổng tử số/tổng mẫu số; trung bình hai tỷ lệ sẽ gán trọng số bằng nhau một cách sai lệch.

**Bài 3.** Góc nhìn dựng ngay: bảng so sánh tỷ lệ theo kênh A/B, kèm tử số/mẫu số, để trả lời kênh nào có biến động và quy mô bao nhiêu; các trường cần thiết đều có. Có thể dùng thanh nhóm thay bảng nếu vẫn hiện quy mô và nhãn, nhưng bảng phù hợp khi cần tra số chính xác. Góc nhìn chờ: funnel theo bước để trả lời tổ chức dừng ở đâu; cần sự kiện theo tổ chức, thứ tự bước, dấu thời gian và cùng cửa sổ 7 ngày. Không được suy số từng bước từ số kích hoạt cuối cùng, cũng không đủ dữ liệu để kết luận nguyên nhân hay hiệu quả chi phí.

**Bài 4.** Nhận xét thay thế: “Số tổ chức kích hoạt tăng khoảng 10,4%, nhưng tỷ lệ giảm từ 60,0% xuống 53,0%. Cả cơ cấu kênh và tỷ lệ trong kênh trả phí đều thay đổi; chưa đủ bằng chứng quy nguyên nhân cho chiến dịch hoặc kết luận onboarding tốt hơn. PM phối hợp chủ sở hữu dữ liệu xác minh định nghĩa và gán kênh trước buổi chốt ưu tiên.” Hai suy diễn sai là dùng tăng số tuyệt đối để chứng minh hiệu suất tốt hơn và coi liên hệ với chiến dịch là quan hệ nhân quả đủ để dừng chiến dịch.

**Bài 5.**

| Lát cắt | Hiển thị đúng | So sánh như cohort hoàn tất? | Hành động |
|---|---|---|---|
| X | “Không áp dụng — chưa có tổ chức đủ điều kiện”, mẫu số 0 | Không có tỷ lệ hợp lệ để so sánh | Kiểm tra/đặt lại bộ lọc; không ép 0/0 thành 0% |
| Y | “0,0% (0/40)” | Có, nếu cùng định nghĩa/phạm vi; quy mô 40 vẫn phải nhìn thấy | Xác minh vì sao chưa có kích hoạt, không đổi thành nhãn thiếu dữ liệu |
| Z | “Chưa hoàn tất cửa sổ — mới 3/7 ngày” | Không trong so sánh tỷ lệ 7 ngày đã trưởng thành | Chờ đủ tuổi hoặc xem riêng dữ liệu tạm; không xếp hạng với cohort đủ 7 ngày |
| W | Cảnh báo “Dữ liệu cũ 48 giờ, vượt cam kết 24 giờ”; nếu giữ 40,0% (24/60) thì ghi rõ đây là lần chốt cũ và mốc tương ứng | Không coi là kết quả hiện tại để quyết định | Chủ sở hữu dữ liệu kiểm tra bao phủ nguồn, cập nhật/xác minh trước khi diễn giải |

Các trạng thái phân biệt được vấn đề về dữ liệu với hành vi thật. Riêng Y có mẫu số dương và dữ liệu đầy đủ nên 0% là một kết quả hợp lệ, dù cần cân nhắc độ bất định trước khi kết luận rộng.

**Bài 6.** Sáu khối có thể là: (1) tiêu đề, người xem, quyết định và nhịp tuần; (2) phạm vi A/B, cohort đủ tuổi và trạng thái nguồn cần xác minh; (3) thẻ 53,0% với 795/1.500, so A 60,0%, số kích hoạt 795 và nhãn bảo vệ chưa có dữ liệu; (4) bảng kênh cùng bộ lọc/đặt lại; (5) vùng “funnel chưa có dữ liệu” và giới hạn nguyên nhân; (6) PM xác minh, chủ sở hữu dữ liệu xử lý nguồn, Product Lead xem lại trước buổi chốt sprint. Tách nguồn chưa được xác minh khỏi việc cohort đã đủ tuổi: đủ tuổi không bảo đảm đủ dữ liệu.

- **Given** thẻ và bảng dùng chung cặp A/B, **When** chọn trả phí, **Then** B hiển thị 305/800 = 38,1%, A = 230/500 = 46,0%, chênh khoảng −7,9 điểm phần trăm và cùng nhãn kênh; đặt lại trả B về 795/1.500. Như vậy mới kiểm tra được phạm vi chứ không chỉ kiểm tra nút có bấm được.
- **Given** PM chỉ có quyền tổng hợp, **When** yêu cầu xuất danh sách tổ chức kể cả qua đường dẫn trực tiếp, **Then** hệ thống từ chối và không trả bản ghi chi tiết. Giấu nút không đủ bảo vệ dữ liệu.

Nhiệm vụ kiểm thử: “Trước buổi chốt sprint, hãy xác định vấn đề cần điều tra, nhóm cần xem trước và điều bạn chưa thể kết luận.” Ba dấu hiệu: người xem đọc đúng tăng số nhưng giảm tỷ lệ; tự tìm được trả phí mà vẫn nhận biết bộ lọc; nêu được giới hạn và bước xác minh thay vì khẳng định chiến dịch gây giảm. Đọc “−7%”, không biết đang lọc kênh nào hoặc chốt nguyên nhân ngay là dấu hiệu chưa đạt. PM tiếp nhận vấn đề nhãn/bố cục, chủ sở hữu dữ liệu tiếp nhận lỗi nguồn; thử lại trước khi Product Lead dùng bản đó để chốt ưu tiên.

</details>

## Câu hỏi tự kiểm tra

1. Dashboard và cảnh báo khác nhau ở công việc người dùng chủ động thực hiện như thế nào?
2. Vì sao cùng một chỉ số cần giữ một định nghĩa, nhưng hai nhóm vẫn có thể cần thứ tự biểu đồ khác nhau?
3. Mục tiêu, mốc so sánh và ngưỡng hành động có thể thay thế cho nhau không? Vì sao?
4. Nếu cohort đủ 7 ngày nhưng sự kiện ngày cuối chưa tới, dữ liệu có đủ điều kiện để so sánh không?
5. Một phép phân rã theo cơ cấu kênh có tự chứng minh được tác động nhân quả của kênh không?
6. Vì sao dashboard ít lượt mở vẫn có thể có giá trị, còn dashboard mở nhiều chưa chắc hỗ trợ quyết định tốt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Dashboard phục vụ chủ động xem và khám phá; cảnh báo kéo sự chú ý khi một điều kiện cần phản ứng xuất hiện trước kỳ xem tiếp theo. Cảnh báo cần người nhận và hành động rõ, nếu không chỉ tạo nhiễu.
2. Định nghĩa chung giữ các con số so sánh được; thứ tự và độ chi tiết phụ thuộc nhiệm vụ. Product Lead cần kết quả/đánh đổi trước, PM có thể cần nút thắt hành trình trước, nhưng không được âm thầm đổi mẫu số “kích hoạt”.
3. Không. Mục tiêu nói muốn đạt mức nào, mốc so sánh đặt hiện trạng vào bối cảnh, ngưỡng hành động nói khi nào phải kiểm tra/can thiệp. Thấp hơn mục tiêu không tự chứng minh đã xảy ra sự cố, vì còn biến động, thời gian và chất lượng dữ liệu.
4. Chưa. Tuổi cohort là điều kiện về thời gian quan sát, còn sự kiện đầy đủ là điều kiện về bao phủ nguồn. Phải ghi dữ liệu chưa đủ, không dùng tuổi cohort để che mất độ trễ sự kiện.
5. Không. Phân rã phụ thuộc mốc quy chiếu và chỉ tách chênh lệch số học; các khác biệt khách hàng, chiến dịch hay hành trình có thể cùng thay đổi. Muốn kết luận tác động phải có thiết kế kiểm chứng nhân quả phù hợp.
6. Giá trị nằm ở quyết định được hỗ trợ và chi phí tìm bằng chứng, không chỉ tần suất truy cập. Một dashboard phục vụ quyết định ngân sách định kỳ có thể ít lượt mở nhưng hữu ích; nhiều lượt mở có thể do khó tìm số hoặc thiếu tin tưởng nên phải kiểm tra đi kiểm tra lại.

</details>

## Checklist nghiệm thu

- [ ] Người xem chính, quyết định, quyền hành động, nhịp xem và người chốt cuối đã ghi trong bản cam kết.
- [ ] Chỉ số chính có đơn vị tổ chức, tử số/mẫu số, loại trùng, điều kiện loại trừ và cửa sổ 7 ngày tra cứu được.
- [ ] Ngày bắt đầu/kết thúc cohort, múi giờ và độ trưởng thành được chốt; không so cohort non với cohort hoàn tất như nhau.
- [ ] Tỷ lệ tổng được kiểm tính bằng tổng tử số/tổng mẫu số, đi kèm quy mô; nhãn phân biệt % với điểm phần trăm.
- [ ] Bộ lọc có phạm vi công khai, áp dụng đúng trên thẻ/bảng, hiện trạng thái đang chọn và đặt lại được.
- [ ] Giá trị 0 thật, mẫu số 0, thiếu dữ liệu, nguồn trễ và cohort non có nhãn khác nhau; kiểm thử ít nhất một ca cho mỗi trạng thái.
- [ ] Mốc bao phủ nguồn, lần tải và kết quả kiểm tra chất lượng tách biệt; thiếu kiểm chứng thì không hiển thị dữ liệu đạt.
- [ ] Quan sát, giả thuyết và kết luận nhân quả được tách rõ; funnel, chi phí và bảo vệ chưa đo không bị điền số giả.
- [ ] Người không phân biệt đỏ/xanh vẫn đọc được trạng thái; kiểm thử quyền ở trang tổng hợp, đường dẫn chi tiết và bản xuất, kể cả giữ ngữ cảnh bộ lọc.
- [ ] Người xem hoàn thành nhiệm vụ ra quyết định theo tiêu chí đã chốt; có chủ sở hữu xử lý phản hồi, thời điểm xem lại và cách cập nhật định nghĩa khi thay đổi.

## Tóm tắt

Thiết kế dashboard hiệu quả đi theo thứ tự: **quyết định → người xem và công việc → chỉ số cùng định nghĩa → bố cục và cách so sánh → đường đi đến hành động**. Giữ nhất quán nguồn định nghĩa, nhưng thay đổi thứ tự và độ chi tiết theo nhiệm vụ. Một dashboard đáng tin cho biết cả điều dữ liệu đang nói, điều còn chưa biết và người cần làm bước tiếp theo.

## Tài liệu tham khảo

1. [Microsoft Learn — Tips for designing a great Power BI dashboard](https://learn.microsoft.com/en-us/power-bi/create-reports/service-dashboards-design-tips)
   - Tra cứu cách xác định người xem, ưu tiên thông tin chính và giữ ngữ cảnh khi bố trí thẻ, biểu đồ và khoảng thời gian.
2. [Tableau Help — Best Practices for Effective Dashboards](https://help.tableau.com/current/pro/desktop/en-us/dashboards_best_practices.htm)
   - Tra cứu mục đích/người xem, kích thước hiển thị, giới hạn độ phức tạp và tương tác bộ lọc phù hợp công việc.
3. [W3C WAI — Understanding WCAG 2.2, Success Criterion 1.4.1: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)
   - Tra cứu vì sao màu không được là phương tiện duy nhất báo trạng thái và cách bổ sung tín hiệu chữ, hình hoặc kiểu nét.
