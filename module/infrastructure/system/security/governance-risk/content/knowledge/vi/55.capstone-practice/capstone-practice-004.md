# Đặt khẩu vị rủi ro an toàn thông tin

Khẩu vị rủi ro (risk appetite) cho biết tổ chức sẵn sàng chấp nhận mức độ rủi ro nào để đạt mục tiêu kinh doanh. Trong quản trị an toàn thông tin, khẩu vị rủi ro giúp lãnh đạo đưa ra lựa chọn nhất quán về bảo vệ dữ liệu, duy trì dịch vụ, sử dụng nhà cung cấp, đầu tư kiểm soát và xử lý ngoại lệ. Nếu không có khẩu vị được xác định rõ, các nhóm có thể đánh giá cùng một rủi ro theo những cách khác nhau: nhóm kinh doanh ưu tiên tốc độ, nhóm kỹ thuật ưu tiên ổn định, còn bộ phận tuân thủ quan tâm nghĩa vụ và bằng chứng.

Đặt risk appetite không đơn giản là chọn một mức “thấp”, “trung bình” hoặc “cao”. Tổ chức cần hiểu mục tiêu, năng lực chịu đựng tổn thất, nghĩa vụ phải tuân thủ, rủi ro hiện tại và khả năng thực hiện kiểm soát. Sau đó, tổ chức chuyển định hướng của lãnh đạo thành tuyên bố khẩu vị, ngưỡng chấp nhận, giới hạn vận hành, chỉ số cảnh báo và thẩm quyền quyết định. Các ngưỡng phải đủ cụ thể để người vận hành biết khi nào cần hành động hoặc chuyển cấp.

Bài học này là một capstone thực hành trong quản trị rủi ro an toàn thông tin. Người học sẽ xây dựng khẩu vị rủi ro cho một doanh nghiệp giả định, xác định giới hạn theo từng miền, thiết kế KRI, gắn rủi ro với thẩm quyền chấp nhận và lập kế hoạch giám sát. Các con số trong tình huống là giả định để luyện tập, không phải chuẩn chung hoặc ngưỡng pháp lý áp dụng cho mọi tổ chức.

## 1. Mục tiêu của bài thực hành

Sau khi hoàn thành, người học có thể:

- Giải thích mối quan hệ giữa risk capacity, risk appetite, risk tolerance, risk limit và risk threshold.
- Xác định mục tiêu kinh doanh, tài sản trọng yếu và nghĩa vụ cần xem xét trước khi đặt khẩu vị.
- Phân loại rủi ro an toàn thông tin theo các miền có ý nghĩa với tổ chức.
- Viết tuyên bố khẩu vị rủi ro có thể truyền đạt và phê duyệt.
- Chuyển tuyên bố định tính thành ngưỡng và chỉ số có thể theo dõi.
- Thiết lập thẩm quyền chấp nhận, chuyển cấp và xử lý ngoại lệ.
- Kiểm tra khẩu vị bằng các kịch bản rủi ro và tình huống vượt ngưỡng.
- Tạo hồ sơ, bằng chứng và báo cáo phục vụ quyết định quản trị.

Sản phẩm cuối cùng là một bộ risk appetite package gồm bối cảnh, giả định, tuyên bố khẩu vị, bảng ngưỡng, KRI, ma trận thẩm quyền, kịch bản kiểm tra và kế hoạch rà soát.

## 2. Các khái niệm cần phân biệt

Các thuật ngữ có liên quan nhưng phục vụ những quyết định khác nhau.

| Khái niệm | Ý nghĩa | Câu hỏi quản trị |
|---|---|---|
| Risk capacity | Mức tổn thất hoặc tác động tối đa tổ chức có thể chịu đựng mà vẫn duy trì khả năng tồn tại và đáp ứng nghĩa vụ | Nếu tình huống xấu xảy ra, tổ chức còn đủ khả năng hoạt động không? |
| Risk appetite | Mức và loại rủi ro tổ chức chủ động sẵn sàng chấp nhận để đạt mục tiêu | Tổ chức sẵn sàng chấp nhận rủi ro nào và đến mức nào? |
| Risk tolerance | Biên độ dao động hoặc mức sai lệch có thể chấp nhận quanh mục tiêu/khẩu vị | Kết quả có thể lệch bao nhiêu trước khi cần hành động? |
| Risk limit | Giới hạn cụ thể đặt cho một hoạt động, tài sản, giao dịch hoặc mức phơi nhiễm | Không được vượt quá mức nào? |
| Risk threshold | Ngưỡng cảnh báo để kích hoạt giám sát, điều tra hoặc chuyển cấp | Khi nào cần chú ý trước khi chạm giới hạn? |
| Risk acceptance | Quyết định có thẩm quyền chấp nhận rủi ro còn lại trong phạm vi và thời hạn xác định | Ai được phép chấp nhận rủi ro này, dựa trên căn cứ nào? |
| Risk exposure | Mức phơi nhiễm hiện tại của tổ chức trước một kịch bản hoặc nguồn rủi ro | Hiện tổ chức đang chịu mức rủi ro nào? |

### 2.1. Capacity không phải appetite

Risk capacity là giới hạn khả năng chịu đựng; risk appetite là lựa chọn quản trị bên trong giới hạn đó. Một doanh nghiệp có thể có khả năng chịu một số giờ gián đoạn, nhưng vẫn chọn khẩu vị thấp với gián đoạn dịch vụ khách hàng vì ảnh hưởng uy tín và hợp đồng. Ngược lại, doanh nghiệp có thể chủ động chấp nhận thử nghiệm công nghệ mới trong môi trường không chứa dữ liệu thật, dù vẫn đặt khẩu vị rất thấp với rủi ro lộ dữ liệu.

Khẩu vị không được đặt cao hơn năng lực chịu đựng. Nếu rủi ro có thể vượt capacity, tổ chức cần giảm phơi nhiễm, thay đổi mô hình hoạt động, tăng khả năng phục hồi hoặc tránh hoạt động đó.

### 2.2. Appetite, tolerance, limit và threshold

Có thể hình dung các khái niệm như một chuỗi điều hành:

~~~mermaid
flowchart LR
    A["Risk capacity<br/>Khả năng chịu đựng"] --> B["Risk appetite<br/>Mức chủ động chấp nhận"]
    B --> C["Risk tolerance<br/>Biên độ cho phép"]
    C --> D["Risk limit<br/>Giới hạn vận hành"]
    D --> E["Risk threshold<br/>Ngưỡng cảnh báo sớm"]
    E --> F["Giám sát và hành động"]
~~~

Sơ đồ chỉ thể hiện quan hệ quản trị khái quát. Trong thực tế, threshold có thể nằm dưới limit để cảnh báo sớm; tolerance có thể được xác định theo mục tiêu hoặc miền rủi ro; capacity có thể gồm nhiều giới hạn tài chính, vận hành, pháp lý và uy tín. Không phải tổ chức nào cũng biểu diễn chúng thành một thang tuyến tính.

### 2.3. Khẩu vị không phải lời hứa rằng rủi ro sẽ không xảy ra

Tổ chức có thể đặt khẩu vị rất thấp với mất dữ liệu hoặc truy cập trái phép, nhưng vẫn phải thừa nhận rằng rủi ro không thể bằng không trong mọi điều kiện. Tuyên bố khẩu vị cần mô tả mức chấp nhận, biện pháp phòng ngừa, cách phát hiện, điều kiện chuyển cấp và cách xử lý khi rủi ro vượt giới hạn.

Khẩu vị rủi ro cũng không cho phép bỏ qua nghĩa vụ pháp lý, quy định bắt buộc hoặc cam kết hợp đồng. Việc chấp nhận rủi ro nội bộ không làm mất nghĩa vụ phải tuân thủ. Nếu yêu cầu bắt buộc chưa được đáp ứng, tổ chức phải xử lý theo quy định áp dụng và tìm biện pháp khắc phục phù hợp.

## 3. Bối cảnh capstone: Công ty Sao Việt

Sao Việt là doanh nghiệp bán lẻ đa kênh với 280 nhân viên, hoạt động tại ba thành phố. Công ty bán hàng qua website, ứng dụng di động và cửa hàng. Hệ thống công nghệ gồm:

- Nền tảng thương mại điện tử và dịch vụ cloud.
- Cơ sở dữ liệu khách hàng và đơn hàng.
- Cổng thanh toán của đối tác.
- Hệ thống quản lý kho và giao vận.
- SaaS CRM, email và cộng tác nội bộ.
- Hệ thống ERP và kế toán.
- Nền tảng phân tích dữ liệu và báo cáo.
- Dịch vụ hỗ trợ hạ tầng, SOC và một số nhà cung cấp phần mềm.

Ban điều hành muốn mở rộng doanh thu trực tuyến, cá nhân hóa trải nghiệm khách hàng và rút ngắn thời gian ra mắt tính năng. Đồng thời, công ty phải bảo vệ dữ liệu khách hàng, bảo đảm tính chính xác của giao dịch, duy trì dịch vụ và đáp ứng các nghĩa vụ pháp lý, hợp đồng có liên quan.

### 3.1. Mục tiêu kinh doanh và an toàn thông tin

| Mục tiêu | Yếu tố cần bảo vệ | Hậu quả nếu không đạt |
|---|---|---|
| Tăng doanh thu trực tuyến | Website, ứng dụng, thanh toán, dữ liệu đơn hàng | Mất doanh thu, giảm niềm tin và khách hàng rời bỏ |
| Bảo vệ khách hàng | Dữ liệu cá nhân, tài khoản, lịch sử mua hàng | Khiếu nại, gian lận, tổn hại quyền lợi và uy tín |
| Giao dịch chính xác | Đơn hàng, thanh toán, hoàn tiền và đối soát | Thất thoát tài chính và tranh chấp |
| Duy trì hoạt động | Cloud, mạng, danh tính, kho và giao vận | Gián đoạn bán hàng và giao hàng |
| Đổi mới có kiểm soát | Mã nguồn, pipeline, API và dữ liệu thử nghiệm | Lỗ hổng, triển khai sai hoặc rò rỉ dữ liệu |
| Đáp ứng nghĩa vụ | Hồ sơ, log, hợp đồng và quy trình | Vi phạm nghĩa vụ, chi phí xử lý và chế tài có thể áp dụng |

### 3.2. Các giả định dùng trong bài

Để thực hành, giả định Sao Việt:

- Có một ban điều hành chịu trách nhiệm phê duyệt risk appetite.
- Có bộ phận an toàn thông tin nhỏ, nhóm IT và các chủ sở hữu nghiệp vụ.
- Sử dụng nhiều dịch vụ cloud/SaaS và có một số phụ thuộc nhà cung cấp trọng yếu.
- Có hệ thống quản lý rủi ro và ticket để theo dõi hành động.
- Có thể thu thập dữ liệu về sự cố, gián đoạn, quyền truy cập, lỗ hổng và tình trạng backup.
- Chưa có risk appetite statement đủ cụ thể; các đơn vị đang dùng tiêu chí khác nhau.

Các giả định này cần được thay bằng dữ liệu thực tế khi áp dụng cho một tổ chức thật.

## 4. Bước 1 – Xác định mục tiêu và phạm vi khẩu vị

Không bắt đầu bằng cách chọn điểm số. Trước tiên, xác định khẩu vị sẽ áp dụng cho ai, hoạt động nào, loại rủi ro nào và trong khoảng thời gian nào.

### 4.1. Câu hỏi xác định phạm vi

1. Khẩu vị áp dụng cho toàn tổ chức hay một pháp nhân, đơn vị hoặc dịch vụ?
2. Những mục tiêu kinh doanh nào cần được bảo vệ?
3. Các loại dữ liệu và dịch vụ trọng yếu nào thuộc phạm vi?
4. Rủi ro nào có thể được quản lý ở cấp đơn vị và rủi ro nào cần cấp doanh nghiệp?
5. Những nghĩa vụ pháp lý, hợp đồng hoặc giấy phép nào tạo ra giới hạn không thể tự ý chấp nhận?
6. Khẩu vị được phê duyệt cho năm tài chính, chu kỳ chiến lược hay đến khi có thay đổi?
7. Những thay đổi nào buộc phải rà soát lại?

### 4.2. Xác định phạm vi rủi ro

Với Sao Việt, phạm vi có thể gồm:

- Danh tính và quyền truy cập.
- Bảo vệ dữ liệu và quyền riêng tư.
- Tính toàn vẹn của giao dịch.
- Tính sẵn sàng và khả năng phục hồi.
- Lỗ hổng, thay đổi và chuỗi cung ứng phần mềm.
- Rủi ro cloud, SaaS và nhà cung cấp.
- Phát hiện, ứng phó và thông báo sự cố.
- Tuân thủ, bằng chứng và khả năng giải trình.

Phạm vi cần ghi rõ các ngoại lệ hoặc lĩnh vực do một chương trình quản trị khác quản lý. Việc loại khỏi phạm vi phải có lý do và chủ sở hữu.

### 4.3. Xác định mục tiêu và giới hạn không thể thương lượng

Một số điều kiện không thể được xử lý như lựa chọn kinh doanh thông thường, ví dụ nghĩa vụ pháp lý bắt buộc, quyền riêng tư được bảo vệ theo quy định hoặc yêu cầu hợp đồng không thể tự ý miễn trừ. Tổ chức cần xác định những giới hạn này trước khi xây dựng khẩu vị định lượng.

## 5. Bước 2 – Đánh giá risk capacity

Risk capacity cần phản ánh khả năng chịu đựng của tổ chức, không chỉ số tiền có thể chi để xử lý sự cố. Tổ chức nên xem xét nhiều chiều:

| Chiều capacity | Câu hỏi | Dữ liệu cần xem |
|---|---|---|
| Tài chính | Tổn thất hoặc chi phí ứng phó ở mức nào có thể đe dọa khả năng hoạt động? | Dòng tiền, ngân sách dự phòng, bảo hiểm, chi phí phục hồi |
| Vận hành | Dịch vụ có thể gián đoạn bao lâu trước khi hoạt động không thể duy trì? | BIA, MTPD/MAO, RTO, RPO, năng lực thủ công |
| Pháp lý và hợp đồng | Có giới hạn hoặc nghĩa vụ bắt buộc nào phải đáp ứng? | Quy định, hợp đồng, giấy phép, nghĩa vụ thông báo |
| Dữ liệu và khách hàng | Tổ chức có thể xử lý hậu quả đến mức nào mà vẫn bảo vệ quyền lợi khách hàng? | Phân loại dữ liệu, số lượng chủ thể, mức nhạy cảm, phương án hỗ trợ |
| Uy tín | Mức mất niềm tin nào có thể làm ảnh hưởng lâu dài đến thương hiệu? | Khiếu nại, tỷ lệ rời bỏ, khảo sát, sự cố trước đây |
| Nguồn lực | Tổ chức có đủ nhân sự và năng lực để xử lý đồng thời nhiều sự cố không? | Nhân lực, năng lực chuyên môn, nhà cung cấp và phương án dự phòng |

### 5.1. Capacity phải tính đến sự kiện kết hợp

Một tổ chức có thể chịu được sự cố website ngắn hạn hoặc sự cố email riêng lẻ, nhưng không chịu được khi website, danh tính trung tâm và kênh liên lạc cùng bị gián đoạn. Khi xác định capacity, cần xem xét sự kiện có tương quan và phụ thuộc chung.

### 5.2. Không dùng capacity làm mục tiêu chấp nhận

Nếu doanh nghiệp có thể chịu gián đoạn tối đa một ngày, điều đó không có nghĩa nên đặt mục tiêu phục hồi một ngày. Cần có khoảng đệm để kiểm tra, ổn định và phục hồi nghiệp vụ. Appetite thường thấp hơn capacity để tạo biên an toàn.

### 5.3. Ghi nhận giới hạn chưa biết

Nếu chưa có dữ liệu về chi phí sự cố, thời gian phục hồi hoặc tác động khách hàng, không nên bịa số. Hãy ghi giả định, mức tin cậy, người cần cung cấp dữ liệu và thời hạn xác minh. Khẩu vị tạm thời có thể thận trọng hơn cho đến khi có đủ căn cứ.

## 6. Bước 3 – Phân loại miền rủi ro và mức khẩu vị

Một tuyên bố chung như “doanh nghiệp có khẩu vị thấp với rủi ro an toàn thông tin” thường không đủ để ra quyết định. Cần chia thành các miền rủi ro có ý nghĩa.

### 6.1. Taxonomy gợi ý

| Miền rủi ro | Ví dụ kịch bản |
|---|---|
| Identity and access | Tài khoản bị chiếm đoạt, quyền quá mức, tài khoản mồ côi |
| Data protection and privacy | Dữ liệu bị tiết lộ, xử lý sai mục đích hoặc lưu giữ quá hạn |
| Transaction integrity | Đơn hàng, thanh toán hoặc hoàn tiền bị thay đổi trái phép |
| Availability and resilience | Cloud, DNS, mạng hoặc nhà cung cấp ngừng hoạt động |
| Vulnerability and change | Lỗ hổng nghiêm trọng không được xử lý hoặc thay đổi gây gián đoạn |
| Third-party and supply chain | Nhà cung cấp bị xâm nhập hoặc phụ thuộc không có phương án thay thế |
| Detection and response | Không phát hiện kịp thời hoặc không thể điều phối ứng phó |
| Compliance and evidence | Không thực hiện nghĩa vụ hoặc không chứng minh được kiểm soát |
| Insider and misuse | Nhân viên hoặc nhà thầu lạm dụng quyền |
| Physical and environmental | Mất thiết bị, địa điểm hoặc hạ tầng hỗ trợ |

### 6.2. Thang mô tả khẩu vị

Tổ chức có thể dùng một thang định tính thống nhất:

| Mức | Diễn giải | Hành vi quản trị |
|---|---|---|
| Rất thấp | Chỉ chấp nhận phơi nhiễm nhỏ, có kiểm soát và thời hạn rõ | Ưu tiên phòng ngừa; chuyển cấp nhanh khi vượt ngưỡng |
| Thấp | Chấp nhận rủi ro hạn chế khi lợi ích rõ và có kiểm soát phù hợp | Yêu cầu owner, biện pháp và giám sát |
| Trung bình | Có thể chấp nhận rủi ro có kiểm soát để đạt mục tiêu | Cần phân tích lợi ích, tác động và giới hạn |
| Cao có điều kiện | Có thể chấp nhận rủi ro lớn hơn trong phạm vi thử nghiệm hoặc cơ hội được phê duyệt | Phải cô lập phạm vi, có thời hạn và tiêu chí dừng |

Không nên diễn giải “rất thấp” thành “không có rủi ro” hoặc “cao có điều kiện” thành quyền bỏ qua kiểm soát. Mỗi mức phải đi kèm hành vi, thẩm quyền và điều kiện.

### 6.3. Ví dụ khẩu vị theo miền

| Miền | Khẩu vị đề xuất cho Sao Việt | Lý do |
|---|---|---|
| Dữ liệu khách hàng | Rất thấp | Dữ liệu liên quan trực tiếp đến quyền lợi và niềm tin khách hàng |
| Danh tính đặc quyền | Rất thấp | Một tài khoản có thể ảnh hưởng nhiều hệ thống |
| Tính toàn vẹn thanh toán | Rất thấp | Sai lệch có thể gây thất thoát và tranh chấp |
| Tính sẵn sàng website | Thấp | Gián đoạn ảnh hưởng doanh thu, nhưng có thể có phương án tạm thời |
| Nhà cung cấp trọng yếu | Thấp | Phụ thuộc ngoài tổ chức có thể tạo tác động lớn |
| Thử nghiệm tính năng mới | Trung bình trong môi trường kiểm soát | Hỗ trợ đổi mới nếu tách dữ liệu và phạm vi |
| Công cụ nội bộ ít trọng yếu | Trung bình | Có thể chấp nhận gián đoạn ngắn với phương án thay thế |
| Nghĩa vụ bắt buộc | Không được tự ý miễn trừ | Phải đáp ứng quy định và cam kết áp dụng |

Khẩu vị theo miền giúp lãnh đạo thể hiện rằng tổ chức có thể chấp nhận thử nghiệm trong môi trường kiểm soát, đồng thời giữ mức chấp nhận rất thấp với dữ liệu nhạy cảm và giao dịch.

## 7. Bước 4 – Viết risk appetite statement

Risk appetite statement (RAS) là tuyên bố chính thức mô tả mức và loại rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. RAS cần ngắn gọn ở cấp tổng thể và có phần triển khai chi tiết theo miền.

### 7.1. Cấu trúc một tuyên bố tốt

Một tuyên bố nên có:

- Mục tiêu hoặc hoạt động được hỗ trợ.
- Loại rủi ro và mức chấp nhận.
- Điều kiện hoặc giới hạn áp dụng.
- Kiểm soát tối thiểu cần có.
- Dấu hiệu vượt khẩu vị và yêu cầu chuyển cấp.
- Vai trò phê duyệt và chu kỳ rà soát.

### 7.2. Ví dụ tuyên bố tổng thể

> Sao Việt chấp nhận rủi ro ở mức thận trọng để hỗ trợ tăng trưởng đa kênh và đổi mới dịch vụ. Công ty duy trì khẩu vị rất thấp đối với rủi ro làm lộ dữ liệu khách hàng, lạm dụng danh tính đặc quyền, sai lệch giao dịch hoặc không đáp ứng nghĩa vụ bắt buộc. Công ty có thể chấp nhận rủi ro trung bình trong hoạt động thử nghiệm nếu phạm vi được cô lập, không sử dụng dữ liệu thật ngoài phạm vi được phép, có người chịu trách nhiệm, thời hạn và tiêu chí dừng. Rủi ro vượt ngưỡng phải được chuyển cấp theo thẩm quyền; mọi quyết định chấp nhận rủi ro còn lại phải có căn cứ, biện pháp bù đắp và ngày rà soát.

### 7.3. Ví dụ tuyên bố theo miền

**Dữ liệu khách hàng:** Công ty có khẩu vị rất thấp với truy cập, sử dụng hoặc chia sẻ dữ liệu khách hàng ngoài mục đích và quyền được phê duyệt. Các hệ thống xử lý dữ liệu phải có chủ sở hữu, phân quyền theo nhiệm vụ, bảo vệ thông tin xác thực, logging phù hợp và quy trình xử lý vi phạm. Mọi dấu hiệu truy cập trái phép phải được đánh giá và chuyển cấp theo quy trình sự cố.

**Danh tính đặc quyền:** Công ty có khẩu vị rất thấp với tài khoản quản trị dùng chung, không có chủ sở hữu hoặc không được giám sát. Quyền đặc quyền phải được phê duyệt, giới hạn phạm vi, dùng xác thực mạnh và rà soát theo chu kỳ.

**Tính sẵn sàng:** Công ty có khẩu vị thấp với gián đoạn dịch vụ bán hàng và thanh toán vượt mục tiêu phục hồi được phê duyệt. Dịch vụ trọng yếu phải có phương án phục hồi được kiểm thử; sai lệch RTO/RPO phải được ghi nhận và chuyển cấp.

**Đổi mới:** Công ty có thể chấp nhận khẩu vị trung bình đối với rủi ro thử nghiệm tính năng trong môi trường phi sản xuất được kiểm soát. Thử nghiệm phải có owner, dữ liệu phù hợp, quyền giới hạn và phương án quay lui.

### 7.4. Những câu chữ cần tránh

- “Không chấp nhận bất kỳ rủi ro nào” – không thực tế và không chỉ ra hành động.
- “Chấp nhận rủi ro thấp” – không định nghĩa thấp là gì.
- “Đảm bảo không xảy ra sự cố” – biến mục tiêu thành lời hứa không thể chứng minh.
- “Rủi ro do IT chịu trách nhiệm” – không xác định chủ sở hữu nghiệp vụ và thẩm quyền.
- “Ngoại lệ được phê duyệt khi cần” – không nêu ai phê duyệt, điều kiện và thời hạn.

## 8. Bước 5 – Chuyển khẩu vị thành tolerance và limit

RAS cần được cụ thể hóa thành giới hạn vận hành. Tổ chức không nhất thiết phải định lượng mọi rủi ro bằng tiền; có thể kết hợp chỉ số định lượng, tiêu chí định tính và điều kiện bắt buộc.

### 8.1. Ví dụ bảng tolerance và limit

Các giá trị dưới đây là giả định để thực hành cho Sao Việt. Chúng cần được xác minh bằng BIA, dữ liệu lịch sử, hợp đồng, năng lực kỹ thuật và phê duyệt của tổ chức trước khi áp dụng thật.

| Miền | Chỉ số / điều kiện | Threshold cảnh báo | Limit / tolerance minh họa | Hành động |
|---|---|---|---|---|
| Website bán hàng | Thời gian gián đoạn ngoài kế hoạch trong tháng | Đạt 50% ngân sách gián đoạn nội bộ | Không vượt mục tiêu được BIA phê duyệt | Rà soát nguyên nhân, kích hoạt phương án liên tục nếu cần |
| Khôi phục dữ liệu đơn hàng | Độ cũ dữ liệu sau restore | Tiệm cận RPO mục tiêu | Không vượt RPO đã phê duyệt | Dừng đưa dữ liệu vào sử dụng, đối soát và chuyển cấp |
| Danh tính đặc quyền | Tỷ lệ tài khoản đặc quyền có MFA và owner | Có tài khoản chưa được xác minh | 100% tài khoản trong phạm vi phải đáp ứng yêu cầu đã phê duyệt | Chặn cấp quyền mới, khắc phục hoặc chuyển cấp ngay |
| Lỗ hổng nghiêm trọng | Số phát hiện quá hạn theo SLA nội bộ | Có nguy cơ quá hạn | Không có phát hiện vượt SLA được phê duyệt nếu chưa có ngoại lệ | Giao owner, biện pháp bù đắp và chuyển cấp |
| Dữ liệu khách hàng | Truy cập hoặc chia sẻ không được phép | Có tín hiệu bất thường | Không chấp nhận hành vi đã xác nhận trái phép | Kích hoạt quy trình sự cố và đánh giá nghĩa vụ |
| Nhà cung cấp trọng yếu | Thiếu đầu mối sự cố hoặc bằng chứng phục hồi | Tài liệu gần hết hạn | Không đưa dịch vụ trọng yếu vào vận hành nếu thiếu kiểm soát bắt buộc đã xác định | Đánh giá lại, yêu cầu khắc phục hoặc phương án thay thế |
| Ngoại lệ | Thời gian tồn tại | Sắp đến hạn rà soát | Không có ngoại lệ không owner hoặc không thời hạn | Tạm dừng/gỡ quyền hoặc trình phê duyệt lại |

### 8.2. Threshold không phải limit

Threshold được đặt để tổ chức có thời gian hành động trước khi chạm giới hạn. Ví dụ, nếu ngân sách gián đoạn cho một kỳ là mục tiêu đã phê duyệt, cảnh báo ở mức sử dụng một nửa ngân sách giúp đội vận hành xem xét xu hướng. Khi chạm limit, tổ chức phải kích hoạt hành động hoặc chuyển cấp theo quy trình.

### 8.3. Tránh chỉ số không có owner

Mỗi chỉ số cần có:

- Định nghĩa và công thức.
- Nguồn dữ liệu.
- Phạm vi và mẫu số.
- Tần suất cập nhật.
- Người sở hữu và người nhận cảnh báo.
- Ngưỡng xanh, vàng, đỏ hoặc trạng thái tương đương.
- Hành động cần thực hiện khi vượt ngưỡng.

Nếu không có người chịu trách nhiệm hoặc không có dữ liệu đáng tin cậy, chỉ số chưa đủ điều kiện làm giới hạn quản trị.

## 9. Bước 6 – Thiết kế KRI và cơ chế cảnh báo

Key Risk Indicator (KRI) là chỉ số giúp theo dõi mức phơi nhiễm hoặc dấu hiệu rủi ro. KRI khác KPI: KPI đo hiệu quả thực hiện, còn KRI tập trung vào tín hiệu cho thấy rủi ro có thể tăng hoặc đã tăng.

### 9.1. Cấu trúc KRI

Một KRI cần xác định:

1. Tên và mục đích.
2. Rủi ro hoặc miền khẩu vị liên quan.
3. Công thức và đơn vị.
4. Nguồn dữ liệu và chất lượng dữ liệu.
5. Chu kỳ thu thập.
6. Ngưỡng cảnh báo và giới hạn.
7. Owner, người nhận và thời gian phản hồi.
8. Hành động theo từng mức.

### 9.2. Danh mục KRI minh họa

| KRI | Công thức / cách đo | Tín hiệu cần theo dõi |
|---|---|---|
| Tài khoản đặc quyền thiếu MFA | Số tài khoản thiếu MFA / tổng tài khoản đặc quyền thuộc phạm vi | Có tài khoản không đáp ứng yêu cầu |
| Quyền truy cập quá hạn | Số quyền tạm thời quá hạn chưa thu hồi | Quyền tồn tại lâu hơn nhu cầu |
| Lỗ hổng nghiêm trọng quá SLA | Số lỗ hổng nghiêm trọng chưa xử lý sau hạn | Phơi nhiễm kỹ thuật kéo dài |
| Backup không kiểm thử | Số workload trọng yếu chưa có bằng chứng restore test trong kỳ | Năng lực phục hồi chưa được xác minh |
| Sự cố lặp lại | Số sự cố cùng nguyên nhân hoặc cùng kiểm soát trong kỳ | Nguyên nhân gốc chưa được xử lý |
| Nhà cung cấp thiếu assurance | Số nhà cung cấp trọng yếu thiếu đánh giá hoặc bằng chứng còn hiệu lực | Phụ thuộc bên thứ ba chưa được giám sát |
| Action quá hạn | Số hành động rủi ro cao quá hạn / tổng hành động rủi ro cao | Remediation chậm |
| Dữ liệu chưa phân loại | Số tài sản dữ liệu trọng yếu chưa có nhãn / tổng tài sản thuộc phạm vi | Không đủ căn cứ áp dụng kiểm soát |

### 9.3. Ngưỡng xanh, vàng và đỏ

Một ví dụ quy ước:

- **Xanh:** Chỉ số trong mức bình thường; owner tiếp tục giám sát.
- **Vàng:** Tiệm cận threshold hoặc có xu hướng xấu; owner phân tích nguyên nhân và lập hành động phòng ngừa.
- **Đỏ:** Đã vượt limit hoặc xuất hiện điều kiện nghiêm trọng; kích hoạt chuyển cấp, đánh giá rủi ro và quyết định của người có thẩm quyền.

Ngưỡng cần được hiệu chỉnh theo dữ liệu thực tế. Nếu một KRI luôn đỏ do ngưỡng đặt không phù hợp, tổ chức phải xem lại chất lượng dữ liệu và giả định, không tự ý nâng limit để làm báo cáo đẹp hơn.

### 9.4. Chỉ số dẫn dắt và chỉ số kết quả

KRI dẫn dắt cảnh báo điều kiện có thể làm tăng rủi ro, ví dụ số tài khoản đặc quyền chưa được rà soát. Chỉ số kết quả phản ánh sự kiện đã xảy ra, ví dụ số sự cố truy cập trái phép. Cần kết hợp cả hai để tránh chỉ biết vấn đề sau khi tổn thất đã phát sinh.

## 10. Bước 7 – Gắn khẩu vị với risk register

Khẩu vị chỉ có tác dụng khi được dùng trong đánh giá từng kịch bản rủi ro. Risk register cần thể hiện rủi ro hiện tại so với khẩu vị và giới hạn.

### 10.1. Trường thông tin cần bổ sung

- Miền khẩu vị áp dụng.
- Mức appetite đã phê duyệt.
- Mức rủi ro hiện tại và cơ sở đánh giá.
- Limit hoặc tolerance liên quan.
- Trạng thái so với threshold.
- Khoảng cách đến limit.
- Owner và cấp có thẩm quyền.
- Hành động xử lý hoặc quyết định chấp nhận.
- Ngày rà soát và điều kiện đánh giá lại.

### 10.2. Ví dụ risk register

| ID | Kịch bản | Rủi ro hiện tại | Appetite | Trạng thái | Quyết định cần có |
|---|---|---|---|---|---|
| R-01 | Tài khoản quản trị bị chiếm đoạt | Cao | Rất thấp | Vượt khẩu vị | Giảm quyền, MFA mạnh, rà soát phiên và chuyển cấp |
| R-02 | Website gián đoạn do cloud outage | Trung bình | Thấp | Trong tolerance nhưng gần threshold | Kiểm thử failover và theo dõi phụ thuộc |
| R-03 | Dữ liệu khách hàng bị chia sẻ sai phạm vi | Cao | Rất thấp | Vượt khẩu vị | Cô lập chia sẻ, điều tra, đánh giá nghĩa vụ |
| R-04 | Lỗ hổng ở thành phần ít trọng yếu | Thấp | Thấp | Trong khẩu vị | Xử lý theo SLA và theo dõi |
| R-05 | Nhà cung cấp trọng yếu không có phương án exit | Cao | Thấp | Vượt khẩu vị | Lập kế hoạch giảm phụ thuộc và trình lãnh đạo |

### 10.3. Không đánh đồng điểm rủi ro và khẩu vị

Một điểm số rủi ro chỉ cho biết kết quả theo phương pháp đánh giá. Khẩu vị là quyết định quản trị về mức chấp nhận. Hai rủi ro cùng điểm có thể có quyết định khác nhau nếu một rủi ro liên quan dữ liệu nhạy cảm hoặc nghĩa vụ bắt buộc.

## 11. Bước 8 – Thiết lập thẩm quyền chấp nhận và chuyển cấp

Không phải mọi cấp quản lý đều có quyền chấp nhận mọi mức rủi ro. Ma trận thẩm quyền cần liên kết mức độ, phạm vi, thời hạn và khẩu vị.

### 11.1. Nguyên tắc phân quyền

- Chủ sở hữu rủi ro chịu trách nhiệm theo dõi và đề xuất xử lý.
- Chủ sở hữu kiểm soát chịu trách nhiệm thiết kế và vận hành kiểm soát.
- Bộ phận an toàn thông tin tư vấn mức rủi ro, biện pháp và yêu cầu giám sát.
- Pháp chế/tuân thủ xác nhận nghĩa vụ và giới hạn không thể tự ý miễn trừ.
- Ban điều hành hoặc cấp quản trị chấp nhận rủi ro vượt thẩm quyền đơn vị.
- Người phê duyệt không nên tự chấp nhận rủi ro do chính mình tạo ra nếu cần rà soát độc lập.

### 11.2. Ma trận thẩm quyền minh họa

| Mức rủi ro / trạng thái | Người đề xuất | Người rà soát | Người phê duyệt |
|---|---|---|---|
| Thấp, trong khẩu vị | Chủ sở hữu rủi ro | Quản lý đơn vị hoặc kiểm soát owner | Quản lý đơn vị theo ủy quyền |
| Trung bình, trong tolerance | Chủ sở hữu rủi ro | An toàn thông tin và chủ sở hữu nghiệp vụ | Giám đốc chức năng |
| Cao hoặc gần/vượt limit | Chủ sở hữu rủi ro | An toàn thông tin, tuân thủ, pháp chế khi cần | Ban điều hành |
| Vượt capacity hoặc ảnh hưởng nghiêm trọng | Chủ sở hữu rủi ro | Các chức năng liên quan và hội đồng quản trị nếu có | Cấp quản trị cao nhất theo điều lệ |
| Vi phạm nghĩa vụ bắt buộc | Chủ sở hữu quy trình | Pháp chế/tuân thủ | Xử lý theo nghĩa vụ; không dùng risk acceptance để miễn trừ |

Ma trận thực tế phải dựa trên điều lệ, phân quyền, ngành nghề và quy mô tổ chức. Không nên áp dụng bảng minh họa như một quy tắc pháp lý.

### 11.3. Hồ sơ chấp nhận rủi ro

Một quyết định chấp nhận rủi ro cần ghi:

- Mã rủi ro và mô tả kịch bản.
- Mức rủi ro hiện tại và rủi ro còn lại.
- Appetite, tolerance và limit liên quan.
- Lý do chưa xử lý hoặc chưa thể giảm thêm.
- Phương án đã cân nhắc.
- Biện pháp bù đắp và giám sát.
- Phạm vi, thời hạn và ngày hết hiệu lực.
- Người đề xuất, người rà soát và người phê duyệt.
- Điều kiện buộc phải đánh giá lại hoặc dừng hoạt động.

### 11.4. Ngoại lệ không được kéo dài tự động

Khi ngoại lệ hết hạn, quyền hoặc cấu hình phải được đưa về trạng thái chuẩn, hoặc có quyết định gia hạn mới. Gia hạn phải có căn cứ và đánh giá rủi ro cập nhật. Không nên biến ngoại lệ thành một cách vận hành thường trực.

## 12. Bước 9 – Kiểm tra khẩu vị bằng kịch bản

Một tuyên bố có thể nghe hợp lý nhưng không đủ rõ khi áp dụng vào tình huống khó. Scenario analysis giúp kiểm tra xem khẩu vị, giới hạn và thẩm quyền có hướng dẫn được quyết định không.

### 12.1. Kịch bản A: Tài khoản quản trị bị chiếm đoạt

Một tài khoản quản trị cloud bị sử dụng từ vị trí bất thường. Tài khoản có quyền thay đổi mạng, role và cấu hình lưu trữ. Nhóm vận hành phát hiện dấu hiệu sau khi một số policy bị thay đổi.

**Câu hỏi kiểm tra:**

- Miền khẩu vị nào áp dụng?
- Có điều kiện nào yêu cầu kích hoạt ứng phó ngay?
- Ai có quyền khóa tài khoản và thu hồi phiên?
- Ai đánh giá tác động đến dữ liệu và dịch vụ?
- Rủi ro hiện tại đã vượt appetite hoặc limit chưa?
- Ai quyết định tạm dừng triển khai hoặc cô lập môi trường?
- Bằng chứng nào cần lưu?

**Kết quả mong đợi:** Khẩu vị rất thấp với lạm dụng quyền đặc quyền phải dẫn đến hành động khẩn, chuyển cấp và điều tra. Không chờ đến kỳ báo cáo KRI tiếp theo.

### 12.2. Kịch bản B: Website gián đoạn gần chạm mục tiêu

Website đã có nhiều đợt gián đoạn trong tháng. Mức gián đoạn tích lũy gần chạm ngưỡng cảnh báo; nhà cung cấp thông báo bảo trì ngoài kế hoạch.

**Câu hỏi kiểm tra:**

- KRI nào phản ánh xu hướng?
- Threshold nào kích hoạt phân tích nguyên nhân?
- Ai quyết định chuyển sang phương án dự phòng?
- Mức dịch vụ tối thiểu cần duy trì là gì?
- Nếu limit bị vượt, cần báo cáo cho cấp nào?

**Kết quả mong đợi:** Ngưỡng cảnh báo phải kích hoạt hành động trước khi limit bị vượt; owner cần xem xu hướng và phụ thuộc thay vì chỉ chờ tổng thời gian gián đoạn.

### 12.3. Kịch bản C: Đề nghị chấp nhận lỗ hổng nghiêm trọng

Đội phát triển đề nghị giữ một thành phần có lỗ hổng nghiêm trọng thêm một chu kỳ phát hành vì chưa thể nâng cấp. Thành phần được truy cập từ Internet và xử lý dữ liệu khách hàng.

**Câu hỏi kiểm tra:**

- Khẩu vị với dữ liệu và lỗ hổng đang áp dụng ở mức nào?
- Có biện pháp cô lập hoặc giảm phơi nhiễm không?
- Có điều kiện bắt buộc hoặc cam kết khách hàng liên quan không?
- Ai có thẩm quyền chấp nhận rủi ro còn lại?
- Thời hạn và điều kiện dừng là gì?

**Kết quả mong đợi:** Đề nghị phải có đánh giá và biện pháp bù đắp; quyền phê duyệt phải đúng cấp. Nếu vi phạm nghĩa vụ bắt buộc hoặc vượt capacity, không thể dùng quyết định nội bộ để hợp thức hóa việc tiếp tục.

### 12.4. Kịch bản D: Nhà cung cấp trọng yếu mất dịch vụ

Nhà cung cấp SaaS quản lý đơn hàng bị gián đoạn, chưa xác định thời gian khôi phục. Doanh nghiệp không thể truy cập danh sách đơn hàng mới.

**Câu hỏi kiểm tra:**

- Khẩu vị với phụ thuộc nhà cung cấp được thể hiện ra sao?
- Có giới hạn tập trung hoặc yêu cầu exit plan không?
- Dữ liệu có thể xuất và khôi phục đến thời điểm nào?
- Phương án làm việc thủ công có đáp ứng mức dịch vụ tối thiểu không?
- Ai quyết định kích hoạt kế hoạch liên tục?

**Kết quả mong đợi:** Rủi ro nhà cung cấp phải có owner, ngưỡng cảnh báo, kế hoạch thay thế và kiểm tra khả năng phục hồi.

### 12.5. Sơ đồ quyết định vượt khẩu vị

~~~mermaid
flowchart TD
    A["Theo dõi KRI / phát hiện rủi ro"] --> B{"Trong appetite?"}
    B -->|Có| C["Duy trì kiểm soát và giám sát"]
    B -->|Không| D["Đánh giá mức vượt tolerance / limit"]
    D --> E["Thông báo owner và chức năng liên quan"]
    E --> F{"Có thể giảm trong thẩm quyền?"}
    F -->|Có| G["Thực hiện xử lý và xác minh"]
    F -->|Không| H["Chuyển cấp đúng thẩm quyền"]
    H --> I{"Có được chấp nhận?"}
    I -->|Có điều kiện| J["Ghi risk acceptance, thời hạn và biện pháp bù đắp"]
    I -->|Không| K["Giảm phơi nhiễm, dừng hoặc thay đổi hoạt động"]
    G --> L["Theo dõi rủi ro còn lại"]
    J --> L
    K --> L
    L --> M["Rà soát và báo cáo"]
~~~

## 13. Bước 10 – Theo dõi, báo cáo và rà soát khẩu vị

Khẩu vị không phải tài liệu phê duyệt một lần rồi để nguyên. Nó cần được theo dõi qua KRI, sự cố, đánh giá kiểm soát, thay đổi kinh doanh và khả năng chịu đựng.

### 13.1. Dashboard khẩu vị

Một dashboard quản trị nên thể hiện:

- Tuyên bố khẩu vị và phiên bản đang có hiệu lực.
- Risk capacity hoặc giới hạn trọng yếu đã xác định.
- KRI theo miền với trạng thái xanh/vàng/đỏ.
- Rủi ro hiện tại so với appetite và tolerance.
- Số rủi ro vượt limit và thời gian tồn tại.
- Ngoại lệ, người phê duyệt và ngày hết hạn.
- Hành động khắc phục quá hạn.
- Sự cố và near miss có thể làm thay đổi đánh giá.
- Quyết định cần lãnh đạo xem xét.

### 13.2. Chu kỳ báo cáo

| Cấp | Nội dung | Nhịp gợi ý |
|---|---|---|
| Vận hành | KRI, sai lệch, action và sự cố | Hàng tuần hoặc theo mức rủi ro |
| Chủ sở hữu rủi ro | Mức rủi ro hiện tại, ngoại lệ và kế hoạch xử lý | Hàng tháng |
| Ban điều hành | Rủi ro vượt khẩu vị, xu hướng, nguồn lực và quyết định | Hàng quý hoặc khi có sự kiện nghiêm trọng |
| Cấp quản trị | Khẩu vị, capacity, rủi ro trọng yếu và hiệu quả quản trị | Theo chu kỳ quản trị và khi có thay đổi lớn |

Nhịp báo cáo cần phù hợp với tốc độ thay đổi và yêu cầu nội bộ. Sự cố nghiêm trọng hoặc vượt ngưỡng khẩn cấp phải được chuyển cấp ngay, không chờ kỳ họp.

### 13.3. Sự kiện kích hoạt rà soát

- Mục tiêu, chiến lược hoặc mô hình kinh doanh thay đổi.
- Mua bán, sáp nhập hoặc mở rộng địa bàn.
- Thay đổi loại dữ liệu, dịch vụ hoặc nền tảng.
- Nhà cung cấp trọng yếu thay đổi hoặc gặp sự cố.
- Sự cố lớn, near miss hoặc phát hiện kiểm toán.
- Thay đổi nghĩa vụ pháp lý, quy định hoặc hợp đồng.
- Tổ chức không còn đủ năng lực chịu đựng như giả định.
- KRI vượt ngưỡng lặp lại hoặc xu hướng xấu kéo dài.

## 14. Bộ tài liệu cần tạo cho capstone

Một bộ risk appetite package hoàn chỉnh có thể gồm các sản phẩm sau:

| Sản phẩm | Nội dung tối thiểu | Người phê duyệt / xác nhận |
|---|---|---|
| Context and scope | Mục tiêu, pháp nhân, dịch vụ, tài sản và phạm vi rủi ro | Ban điều hành |
| Capacity assessment | Khả năng chịu đựng tài chính, vận hành, pháp lý, khách hàng và nguồn lực | Chủ sở hữu nghiệp vụ và lãnh đạo |
| Risk appetite statement | Tuyên bố tổng thể và tuyên bố theo miền | Cấp quản trị có thẩm quyền |
| Appetite/tolerance matrix | Mức chấp nhận, tolerance, limit và threshold | Ban điều hành |
| KRI catalogue | Định nghĩa, công thức, nguồn, owner, tần suất và ngưỡng | Risk owner và control owner |
| Authority matrix | Quyền đề xuất, rà soát, phê duyệt và chuyển cấp | Lãnh đạo |
| Risk register mapping | Rủi ro, mức hiện tại, appetite, trạng thái và hành động | Chủ sở hữu rủi ro |
| Scenario test record | Kịch bản, quyết định mong đợi, kết quả và bài học | Incident/risk governance |
| Monitoring and reporting plan | Dashboard, nhịp báo cáo, trigger và escalation | Ban điều hành |
| Review record | Lịch sử thay đổi, căn cứ và phê duyệt | Chủ sở hữu chương trình GRC |

### 14.1. Mẫu ghi risk appetite

Có thể dùng mẫu sau để thống nhất nội dung:

~~~text
RISK APPETITE RECORD

Mã miền rủi ro:
Tên miền:
Mục tiêu kinh doanh liên quan:
Phạm vi tài sản / dịch vụ:
Risk capacity:
Risk appetite:
Risk tolerance:
Risk limit:
Early-warning threshold:
Kiểm soát tối thiểu:
KRI và nguồn dữ liệu:
Owner:
Người rà soát:
Người phê duyệt:
Hành động khi vượt ngưỡng:
Điều kiện chấp nhận ngoại lệ:
Thời hạn / ngày rà soát:
Phiên bản và ngày hiệu lực:
~~~

### 14.2. Mẫu KRI

~~~text
KRI RECORD

Mã KRI:
Rủi ro liên quan:
Mục đích:
Định nghĩa:
Công thức:
Đơn vị:
Nguồn dữ liệu:
Phạm vi / mẫu số:
Tần suất:
Ngưỡng xanh:
Ngưỡng vàng:
Ngưỡng đỏ:
Owner:
Người nhận cảnh báo:
Hành động khi vàng:
Hành động khi đỏ:
Giới hạn dữ liệu và giả định:
Ngày rà soát:
~~~

## 15. Kế hoạch workshop đặt risk appetite

Một workshop hiệu quả cần người có thẩm quyền và đại diện các đơn vị hiểu mục tiêu, tài sản, rủi ro và năng lực vận hành.

### 15.1. Thành phần tham gia

- Lãnh đạo hoặc người được ủy quyền quyết định.
- Chủ sở hữu nghiệp vụ và dịch vụ trọng yếu.
- An toàn thông tin và quản trị rủi ro.
- IT, cloud, vận hành và quản lý dữ liệu.
- Pháp chế, tuân thủ hoặc quyền riêng tư khi có nghĩa vụ liên quan.
- Tài chính để đánh giá capacity và nguồn lực.
- Quản lý nhà cung cấp đối với phụ thuộc trọng yếu.

### 15.2. Agenda gợi ý

1. Xác nhận mục tiêu kinh doanh và phạm vi.
2. Xem xét tài sản, dịch vụ và phụ thuộc trọng yếu.
3. Xác định giới hạn capacity và nghĩa vụ không thể miễn trừ.
4. Thảo luận khẩu vị theo từng miền rủi ro.
5. Chuyển khẩu vị thành tolerance, limit và threshold.
6. Xác định KRI, nguồn dữ liệu và owner.
7. Thống nhất thẩm quyền chấp nhận và chuyển cấp.
8. Kiểm tra các tuyên bố bằng kịch bản.
9. Ghi nhận bất đồng, giả định và dữ liệu còn thiếu.
10. Chốt quyết định, người soạn, người phê duyệt và thời hạn.

### 15.3. Xử lý bất đồng

Các đơn vị có thể bất đồng về mức rủi ro chấp nhận được. Nhóm điều phối cần đưa cuộc thảo luận về mục tiêu, tác động, capacity, nghĩa vụ và bằng chứng. Nếu chưa có dữ liệu, ghi nhận giả định và giao người xác minh. Không nên giải quyết bất đồng bằng cách lấy trung bình các mức đánh giá mà không hiểu lý do.

Quyết định cuối cùng thuộc người có thẩm quyền. Ý kiến phản biện và rủi ro còn lại cần được lưu trong biên bản để bảo đảm khả năng giải trình.

## 16. Quy trình 10 bước hoàn thiện risk appetite

~~~mermaid
flowchart TD
    A["1. Xác định mục tiêu và phạm vi"] --> B["2. Đánh giá risk capacity"]
    B --> C["3. Phân loại miền rủi ro"]
    C --> D["4. Soạn risk appetite statement"]
    D --> E["5. Đặt tolerance, limit và threshold"]
    E --> F["6. Thiết kế KRI và nguồn dữ liệu"]
    F --> G["7. Gắn với risk register"]
    G --> H["8. Thiết lập thẩm quyền và escalation"]
    H --> I["9. Kiểm tra bằng scenario"]
    I --> J["10. Phê duyệt, giám sát và rà soát"]
    J --> K["Cập nhật khi bối cảnh thay đổi"]
    K --> A
~~~

### 16.1. Tiêu chí hoàn thành

Một risk appetite package có thể được xem là sẵn sàng trình phê duyệt khi:

- Phạm vi và mục tiêu rõ ràng.
- Capacity có căn cứ và nêu giả định.
- Tuyên bố theo miền có thể hiểu và áp dụng.
- Ngưỡng có định nghĩa, nguồn dữ liệu và owner.
- Thẩm quyền chấp nhận và chuyển cấp rõ.
- Các giới hạn bắt buộc được xác định và không bị ghi đè bằng risk acceptance.
- Kịch bản kiểm tra cho thấy người vận hành biết phải làm gì khi vượt ngưỡng.
- Có kế hoạch giám sát, báo cáo và rà soát.
- Có bằng chứng về tham vấn, phê duyệt và phiên bản.

## 17. Case study tính toán và quyết định

### 17.1. Tình huống: Rủi ro gián đoạn website

Sao Việt phụ thuộc website để nhận đơn hàng. BIA nội bộ xác định dịch vụ cần khôi phục trong một khoảng thời gian được lãnh đạo phê duyệt; dữ liệu đơn hàng chỉ được phép mất trong giới hạn RPO đã xác định. Trong ba tháng gần nhất, hệ thống có nhiều đợt gián đoạn ngắn và một lần phục hồi chậm do phụ thuộc DNS.

Nhóm quản trị đề xuất:

- Appetite thấp đối với gián đoạn website.
- Threshold cảnh báo khi mức gián đoạn tích lũy đạt một nửa ngân sách nội bộ của kỳ.
- Limit là mục tiêu phục hồi đã được phê duyệt theo BIA.
- KRI theo dõi thời gian gián đoạn, lỗi DNS, kết quả failover và backup restore.
- Owner là chủ sở hữu dịch vụ; nhóm cloud và nhà cung cấp chịu trách nhiệm hành động kỹ thuật.

### 17.2. Đánh giá dữ liệu

Trước khi chốt ngưỡng, nhóm cần xác minh:

- Dữ liệu lịch sử về thời gian gián đoạn có đầy đủ không?
- Thời gian đo tính từ lúc người dùng bị ảnh hưởng hay lúc hệ thống giám sát báo lỗi?
- Các lần bảo trì có được tính vào không?
- RTO có đo đến khi chức năng nghiệp vụ hoạt động hay chỉ đến khi máy chủ sẵn sàng?
- RPO được kiểm tra bằng dữ liệu thực tế nào?
- DNS là phụ thuộc đơn lẻ hay có phương án dự phòng độc lập?
- SLA của nhà cung cấp có trùng với mục tiêu nội bộ không?

Nếu các định nghĩa không thống nhất, số liệu lịch sử không thể dùng trực tiếp để đặt limit.

### 17.3. Tình huống vượt threshold

Trong kỳ tiếp theo, KRI cho thấy thời gian gián đoạn đã đạt threshold. Dịch vụ vẫn chưa vượt limit nhưng xu hướng lỗi DNS tăng.

Hành động phù hợp:

1. Owner xác nhận dữ liệu và mở phân tích nguyên nhân.
2. Nhóm kỹ thuật kiểm tra cấu hình DNS, nhà cung cấp và phương án dự phòng.
3. Đánh giá khả năng chạm limit nếu xu hướng tiếp tục.
4. Lập hành động phòng ngừa và thời hạn.
5. Báo cáo chủ sở hữu rủi ro.
6. Kiểm tra lại bằng failover test có kiểm soát.

Không cần chờ vượt limit mới hành động. Threshold được đặt để tổ chức có thời gian giảm phơi nhiễm.

### 17.4. Tình huống vượt limit

Giả sử một sự cố mới khiến dịch vụ vượt mục tiêu phục hồi. Owner phải ghi nhận vi phạm tolerance, kích hoạt chuyển cấp và đánh giá rủi ro còn lại. Ban điều hành xem xét:

- Có cần thay đổi kiến trúc hoặc nhà cung cấp không?
- Có cần tăng dự phòng hoặc đầu tư thêm không?
- Có cần giới hạn chức năng hoặc giao dịch trong thời gian chờ không?
- Có nghĩa vụ thông báo cho khách hàng hoặc cơ quan có thẩm quyền không?
- Ai phê duyệt phương án và thời hạn?

Nếu không thể giảm rủi ro ngay, quyết định chấp nhận tạm thời phải có căn cứ, phạm vi, biện pháp bù đắp và ngày hết hiệu lực. Việc chấp nhận không làm mất nghĩa vụ đã phát sinh.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong risk appetite |
|---|---|
| Hội đồng quản trị / cấp quản trị | Phê duyệt định hướng và khẩu vị ở cấp tổ chức theo thẩm quyền |
| Ban điều hành | Chuyển định hướng thành giới hạn, phân bổ nguồn lực và theo dõi |
| CRO / risk lead nếu có | Điều phối phương pháp, tổng hợp rủi ro và giám sát khung |
| CISO / security lead | Tư vấn miền rủi ro an toàn thông tin, kiểm soát và KRI |
| Chủ sở hữu nghiệp vụ | Xác định tác động, mục tiêu và rủi ro của dịch vụ |
| Chủ sở hữu rủi ro | Theo dõi kịch bản, đề xuất xử lý và báo cáo vượt ngưỡng |
| Chủ sở hữu kiểm soát | Vận hành kiểm soát và cung cấp bằng chứng |
| Pháp chế / tuân thủ / privacy | Xác nhận nghĩa vụ và giới hạn bắt buộc |
| Tài chính | Cung cấp dữ liệu về capacity và tác động tài chính |
| Kiểm toán nội bộ | Đánh giá độc lập quy trình, bằng chứng và hiệu quả quản trị |

Nếu tổ chức không có CRO hoặc CISO chuyên trách, cần chỉ định người đảm nhiệm trách nhiệm tương ứng. Chức danh có thể khác nhau nhưng trách nhiệm và thẩm quyền phải được ghi rõ.

## 19. Những sai lầm thường gặp khi đặt risk appetite

- **Chọn mức trước khi hiểu mục tiêu:** Khẩu vị không phản ánh chiến lược và tác động thực tế.
- **Nhầm capacity với appetite:** Dùng toàn bộ khả năng chịu đựng làm mức chấp nhận thường xuyên.
- **Chỉ dùng một mức cho mọi miền:** Không phân biệt dữ liệu, danh tính, tính sẵn sàng và đổi mới.
- **Dùng từ định tính không có hành vi:** “Thấp” nhưng không rõ cần làm gì.
- **Đặt ngưỡng không có dữ liệu:** Con số không có căn cứ hoặc không thể đo.
- **Không có threshold cảnh báo sớm:** Chỉ hành động sau khi limit đã bị vượt.
- **Không có owner KRI:** Cảnh báo được tạo nhưng không ai xử lý.
- **Không xác định thẩm quyền:** Người vận hành tự chấp nhận rủi ro vượt giới hạn.
- **Dùng risk acceptance để bỏ qua nghĩa vụ bắt buộc:** Quyết định nội bộ không thay thế nghĩa vụ pháp lý hoặc hợp đồng.
- **Không kiểm tra bằng kịch bản:** Tuyên bố không giúp ra quyết định trong tình huống thực tế.
- **Không rà soát khi bối cảnh thay đổi:** Khẩu vị nhanh chóng lỗi thời.
- **Điều chỉnh limit để làm báo cáo xanh:** Che giấu xu hướng rủi ro thay vì xử lý nguyên nhân.

## 20. Tự kiểm tra và rubric đánh giá capstone

Trước khi trình phê duyệt, hãy kiểm tra:

1. Mục tiêu, phạm vi và các bên liên quan đã rõ chưa?
2. Risk capacity có căn cứ, giả định và giới hạn chưa biết chưa?
3. Các miền rủi ro có phản ánh tài sản, dữ liệu và phụ thuộc trọng yếu không?
4. Risk appetite statement có thể hiểu và chuyển thành hành động không?
5. Tolerance, limit và threshold có phân biệt rõ không?
6. Mỗi KRI có công thức, nguồn, owner, tần suất và hành động không?
7. Risk register thể hiện trạng thái so với appetite không?
8. Ma trận thẩm quyền có quy định chuyển cấp và xử lý ngoại lệ không?
9. Kịch bản kiểm tra có cho thấy người vận hành biết phải làm gì không?
10. Có bằng chứng phê duyệt, giám sát và rà soát không?

### 20.1. Đề bài capstone

Hãy đóng vai nhóm GRC của Sao Việt. Xây dựng bộ risk appetite package cho năm hoạt động tiếp theo. Bạn cần:

**Phần A – Bối cảnh và capacity**

- Xác định ít nhất năm mục tiêu kinh doanh hoặc an toàn thông tin.
- Chọn tài sản, dịch vụ và phụ thuộc trọng yếu.
- Đánh giá capacity theo ít nhất bốn chiều: tài chính, vận hành, dữ liệu/khách hàng và pháp lý/hợp đồng.
- Nêu dữ liệu cần thu thập và giả định chưa được xác minh.

**Phần B – Tuyên bố khẩu vị**

- Xây dựng một tuyên bố tổng thể.
- Xây dựng tuyên bố cho ít nhất sáu miền rủi ro.
- Giải thích lý do chọn mức khẩu vị theo mục tiêu và tác động.
- Chỉ rõ các nghĩa vụ hoặc giới hạn không thể được miễn trừ bằng quyết định chấp nhận rủi ro.

**Phần C – Ngưỡng và KRI**

- Xây dựng bảng appetite/tolerance/limit/threshold cho ít nhất sáu miền.
- Thiết kế tối thiểu tám KRI có công thức, nguồn, owner, tần suất và ngưỡng.
- Xác định hành động khi KRI ở mức vàng và đỏ.

**Phần D – Thẩm quyền và xử lý**

- Xây dựng ma trận đề xuất, rà soát, phê duyệt và chuyển cấp.
- Viết một hồ sơ risk acceptance có thời hạn và biện pháp bù đắp.
- Xác định trường hợp không được dùng risk acceptance để miễn trừ nghĩa vụ.

**Phần E – Kiểm tra và báo cáo**

- Phân tích ít nhất ba kịch bản: tài khoản đặc quyền bị chiếm đoạt, gián đoạn cloud và lộ dữ liệu khách hàng.
- Xác định điều kiện vượt appetite, người phải hành động và bằng chứng cần lưu.
- Thiết kế dashboard quản trị một trang và lịch rà soát khẩu vị.

### 20.2. Rubric đánh giá

| Tiêu chí | Trọng số | Biểu hiện đạt yêu cầu |
|---|---:|---|
| Hiểu bối cảnh và capacity | 15% | Gắn khẩu vị với mục tiêu, dữ liệu, năng lực và giới hạn |
| Chất lượng RAS | 20% | Rõ, nhất quán, phân theo miền và có hành vi quản trị |
| Tolerance, limit và KRI | 20% | Đo được, có nguồn, owner, ngưỡng và hành động |
| Thẩm quyền và risk acceptance | 15% | Đúng cấp, có căn cứ, thời hạn và biện pháp bù đắp |
| Scenario analysis | 15% | Kiểm tra được quyết định và chuyển cấp trong tình huống |
| Bằng chứng và giám sát | 10% | Có hồ sơ, dashboard, chu kỳ và điều kiện rà soát |
| Trình bày và giải trình | 5% | Lập luận rõ, giả định được công khai và quyết định truy vết được |

### 20.3. Sản phẩm cần nộp

- Một bản risk appetite statement tổng thể.
- Một bảng khẩu vị theo miền.
- Một bảng tolerance, limit và threshold.
- Danh mục KRI.
- Ma trận thẩm quyền.
- Một hồ sơ risk acceptance mẫu.
- Ba bản phân tích kịch bản.
- Dashboard và kế hoạch rà soát.
- Biên bản quyết định, giả định và dữ liệu còn thiếu.

### 20.4. Câu hỏi phản biện khi bảo vệ capstone

- Vì sao khẩu vị với dữ liệu khách hàng thấp hơn khẩu vị với thử nghiệm tính năng?
- Ngưỡng nào được đặt từ dữ liệu, ngưỡng nào còn là giả định?
- Nếu KRI không có dữ liệu đáng tin cậy, tổ chức phải làm gì?
- Ai được quyền chấp nhận rủi ro vượt appetite và giới hạn nào không thể miễn trừ?
- Nếu hai rủi ro cùng vượt ngưỡng nhưng chỉ đủ ngân sách xử lý một, ưu tiên dựa trên tiêu chí nào?
- Khi nào phải rà soát lại RAS?

Đặt risk appetite là quá trình biến chiến lược và năng lực chịu đựng thành những giới hạn có thể thực hiện. Một bộ khẩu vị tốt không chỉ nói tổ chức chấp nhận rủi ro nào; nó còn xác định cách đo, người chịu trách nhiệm, hành động khi vượt ngưỡng và bằng chứng cho quyết định. Khi được kiểm tra bằng kịch bản và rà soát theo thay đổi thực tế, risk appetite trở thành công cụ điều hành giúp tổ chức theo đuổi mục tiêu trong giới hạn rủi ro đã được phê duyệt.
