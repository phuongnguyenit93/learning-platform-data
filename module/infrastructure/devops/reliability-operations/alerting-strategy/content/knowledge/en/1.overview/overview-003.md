# Phân biệt sự kiện, điều kiện cảnh báo, thông báo và sự cố

Trong vận hành dịch vụ, một lần triển khai, một tiến trình khởi động lại, một yêu cầu HTTP thất bại và một đợt gián đoạn thanh toán đều có thể xuất hiện trong dữ liệu quan sát. Tuy nhiên, chúng không cùng một loại khái niệm và không phải điều gì được ghi nhận cũng cần đánh thức đội trực.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, mục tiêu là thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Muốn làm được điều đó, trước hết cần phân biệt bốn khái niệm:

- **Sự kiện (event):** một điều đã xảy ra và được hệ thống ghi nhận.
- **Điều kiện cảnh báo (alert condition):** quy tắc xác định khi nào tín hiệu cần được chú ý hoặc xử lý.
- **Thông báo (notification):** nội dung được gửi tới người hoặc hệ thống nhận để họ biết và hành động.
- **Sự cố (incident):** tình huống cần một quy trình phối hợp để kiểm soát và khôi phục dịch vụ hoặc giảm tác động tới người dùng.

Các hệ thống giám sát có thể dùng thuật ngữ hoặc trạng thái hơi khác nhau. Dù tên gọi khác nhau, việc tách bạch bốn lớp này giúp đội vận hành biết mình đang quan sát điều gì, quy tắc nào đã được kích hoạt, ai đã được báo và khi nào cần điều phối xử lý sự cố.

## 1. Nhìn nhanh sự khác nhau

| Khái niệm | Bản chất | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|---|
| Sự kiện | Một dữ kiện xảy ra tại một thời điểm | Điều gì vừa xảy ra? | Một pod khởi động lại; một bản triển khai hoàn tất; một yêu cầu trả về HTTP 500 |
| Điều kiện cảnh báo | Một quy tắc đánh giá tín hiệu theo tiêu chí và khoảng thời gian | Khi nào tín hiệu đủ đáng lo để cần chú ý? | Tỷ lệ HTTP 5xx vượt 2% liên tục trong 5 phút |
| Thông báo | Một thông điệp được định tuyến tới nơi nhận | Ai cần biết, cần biết điều gì và qua kênh nào? | Trang trực gửi tới kỹ sư đang trực đội thanh toán |
| Sự cố | Một tình huống được quản lý bằng hoạt động phối hợp | Tác động nào cần được kiểm soát và ai chịu trách nhiệm xử lý? | Nhiều khách hàng không thể hoàn tất thanh toán, đội trực phải phối hợp khôi phục |

Một điều kiện cảnh báo được kích hoạt có thể tạo ra một cảnh báo đang hoạt động (alert instance). Cảnh báo đó có thể tạo thông báo. Người nhận thông báo sẽ xác minh tình hình và quyết định có cần mở hoặc tham gia một sự cố hay không. Đây là một luồng phổ biến, nhưng không phải quan hệ một-một: một sự kiện có thể không tạo cảnh báo, một cảnh báo có thể không trở thành sự cố, và một sự cố có thể được phát hiện từ phản ánh của khách hàng trước khi có cảnh báo tự động.

## 2. Sự kiện: dữ kiện về điều đã xảy ra

Sự kiện là bản ghi mô tả một việc đã xảy ra tại một thời điểm. Sự kiện thường có dấu thời gian, nguồn phát sinh, đối tượng liên quan và các thuộc tính giúp truy vết. Ví dụ:

- Một phiên bản mới được triển khai lên dịch vụ checkout.
- Một container bị dừng hoặc một pod được khởi động lại.
- Một yêu cầu API trả về mã HTTP 500.
- Một chứng chỉ TLS sắp hết hạn.
- Một lần kiểm tra sức khỏe dịch vụ thất bại.

Sự kiện có thể bình thường, bất thường hoặc cần điều tra. Bản thân việc có sự kiện không khẳng định dịch vụ đang gặp sự cố. Một pod khởi động lại trong quá trình cập nhật có thể là hoạt động dự kiến; hàng trăm pod khởi động lại liên tục có thể là dấu hiệu bất ổn. Ngữ cảnh, tần suất, phạm vi ảnh hưởng và mối liên hệ với các tín hiệu khác mới giúp xác định mức độ đáng chú ý.

Không phải mọi dữ liệu quan sát đều là sự kiện theo nghĩa chặt. Một mẫu metric như CPU ở mức 72% tại thời điểm 10:05 là một phép đo theo thời gian. Một log ghi nhận yêu cầu thất bại hoặc một sự kiện triển khai là bản ghi về việc đã xảy ra. Trong thực tế, các đội có thể dùng từ event theo nghĩa rộng cho nhiều loại dữ liệu; khi thiết kế quy tắc, hãy nói rõ nguồn tín hiệu là metric, log, trace hay sự kiện nghiệp vụ.

Sự kiện hữu ích khi cần trả lời các câu hỏi như: thay đổi nào vừa diễn ra, lỗi bắt đầu từ lúc nào, thành phần nào bị ảnh hưởng và những việc gì xảy ra ngay trước khi chất lượng dịch vụ suy giảm.

## 3. Điều kiện cảnh báo: quy tắc biến tín hiệu thành trạng thái cần chú ý

Điều kiện cảnh báo là logic được đánh giá trên một hoặc nhiều tín hiệu. Nó xác định trường hợp nào cần tạo cảnh báo, đổi trạng thái cảnh báo hoặc yêu cầu người vận hành xem xét. Điều kiện tốt cần mô tả được một tình huống có ý nghĩa vận hành và có người hoặc hệ thống chịu trách nhiệm tiếp nhận.

Một điều kiện thường cần xác định:

1. **Tín hiệu:** metric, log, trace, sự kiện hoặc phép kiểm tra sức khỏe nào được dùng.
2. **Phạm vi:** dịch vụ, endpoint, vùng triển khai hoặc nhóm người dùng nào được đánh giá.
3. **Ngưỡng và phép so sánh:** giá trị nào được xem là vượt giới hạn, giảm dưới mức cho phép hoặc có mẫu hình bất thường.
4. **Khoảng thời gian:** dùng cửa sổ đánh giá nào và điều kiện phải duy trì bao lâu trước khi kích hoạt.
5. **Điều kiện dữ liệu:** cần lưu lượng tối thiểu hay xử lý thế nào khi thiếu dữ liệu.
6. **Ngữ cảnh xử lý:** đội sở hữu, mức độ nghiêm trọng, nhãn định tuyến và liên kết runbook.

Ví dụ, một điều kiện có thể kích hoạt khi tỷ lệ yêu cầu HTTP 5xx của checkout vượt 2% trong cửa sổ 5 phút và có đủ lưu lượng để phép đo đáng tin cậy. Ngưỡng 2% chỉ là con số minh họa; ngưỡng thực tế phải dựa trên hành vi bình thường của dịch vụ, mục tiêu SLO, mức độ ảnh hưởng và thời gian đội trực cần để phản ứng.

### Ngưỡng đơn lẻ và tín hiệu gắn với SLO

Một ngưỡng như CPU trên 90% có thể giúp phát hiện áp lực tài nguyên, nhưng chưa chắc phản ánh trải nghiệm người dùng. CPU cao trong thời gian ngắn có thể không ảnh hưởng đến yêu cầu; ngược lại, một lỗi ở phụ thuộc thanh toán có thể làm giao dịch thất bại dù CPU vẫn thấp.

Với dịch vụ có SLO, có thể đánh giá tốc độ tiêu thụ ngân sách lỗi (error budget burn rate). Burn rate so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi cho phép theo SLO. Nếu dịch vụ có SLO 99,9%, ngân sách lỗi tương ứng là 0,1%. Tỷ lệ lỗi thực tế 1,44% tương đương tốc độ tiêu thụ ngân sách lỗi gấp 14,4 lần mức cho phép. Đây là tín hiệu mạnh hơn về nguy cơ không đạt SLO so với một ngưỡng tài nguyên không gắn trực tiếp với trải nghiệm.

Nên kết hợp các cửa sổ thời gian phù hợp để nhận ra cả suy giảm nhanh lẫn suy giảm kéo dài. Cửa sổ ngắn giúp phản ứng sớm; cửa sổ dài giúp xác nhận xu hướng và giảm cảnh báo do dao động nhất thời. Cách chọn cửa sổ và ngưỡng phải xét lưu lượng, độ trễ phát hiện, độ trễ khắc phục và ngân sách lỗi còn lại.

### Từ điều kiện đến trạng thái cảnh báo

Khi hệ thống đánh giá điều kiện, nó thường duy trì trạng thái cho từng cảnh báo. Tên trạng thái tùy nền tảng, nhưng một vòng đời thường gặp gồm:

- **Không hoạt động (inactive):** điều kiện chưa được thỏa mãn.
- **Đang chờ (pending):** điều kiện đã đúng nhưng chưa đủ thời gian duy trì theo cấu hình.
- **Đang kích hoạt (firing):** điều kiện đã đáp ứng đầy đủ và cảnh báo cần được xử lý.
- **Đã phục hồi (resolved):** tín hiệu trở lại trạng thái bình thường theo quy tắc phục hồi.

Trạng thái firing có nghĩa là quy tắc đã phát hiện điều kiện được định nghĩa. Nó chưa tự chứng minh rằng người dùng đang chịu tác động hoặc một sự cố đã được khai báo. Người trực vẫn cần kiểm tra bằng chứng, phạm vi ảnh hưởng và các tín hiệu liên quan.

## 4. Thông báo: đưa thông tin tới đúng người, đúng lúc

Thông báo là nội dung được tạo ra từ một cảnh báo hoặc một sự kiện vận hành rồi gửi tới một đích nhận. Đích nhận có thể là hệ thống paging, chat vận hành, email, ticket hoặc nền tảng quản lý sự cố. Một thông báo tốt giúp người nhận nhanh chóng hiểu điều gì đang xảy ra và bước đầu tiên nên làm gì.

Thông báo nên có đủ ngữ cảnh để hành động:

- Tên dịch vụ và thành phần bị ảnh hưởng.
- Triệu chứng quan sát được, giá trị hiện tại và ngưỡng liên quan.
- Thời điểm bắt đầu, thời lượng và phạm vi ảnh hưởng nếu đã biết.
- Mức độ ưu tiên hoặc mức độ nghiêm trọng theo quy ước của tổ chức.
- Đội chịu trách nhiệm và người hoặc lịch trực được định tuyến tới.
- Liên kết tới dashboard, truy vấn bằng chứng và runbook phù hợp.

Quy tắc định tuyến quyết định ai nhận thông báo. Grouping gom các cảnh báo có cùng nguyên nhân hoặc cùng phạm vi thành một nhóm để tránh gửi nhiều thông điệp gần như giống nhau. Inhibition tạm ngăn các cảnh báo phụ thuộc hoặc có mức độ thấp hơn tạo thêm thông báo khi một cảnh báo nguyên nhân đã được kích hoạt. Deduplication nhận diện thông điệp trùng lặp. Các cơ chế này giảm nhiễu nhưng cần được cấu hình cẩn thận để không che mất tín hiệu độc lập có ý nghĩa.

Thông báo đã được gửi không có nghĩa là người nhận đã đọc, đã xác nhận hoặc đã khắc phục vấn đề. Cần phân biệt trạng thái gửi thành công, xác nhận tiếp nhận (acknowledgement), hành động xử lý và trạng thái phục hồi. Với cảnh báo cần phản ứng gấp, chính sách escalation phải xác định bước tiếp theo nếu người trực không xác nhận trong thời hạn quy định.

## 5. Sự cố: tình huống cần phối hợp để kiểm soát tác động

Sự cố là tình huống dịch vụ suy giảm, gián đoạn, mất an toàn dữ liệu hoặc có nguy cơ đáng kể tới người dùng và cần một hoạt động ứng phó có tổ chức. Việc quản lý sự cố thường bao gồm:

- Xác định tác động, phạm vi và mức độ nghiêm trọng.
- Chỉ định người điều phối và những người phụ trách kỹ thuật, liên lạc hoặc hỗ trợ cần thiết.
- Ghi lại mốc thời gian, bằng chứng, quyết định và hành động đã thực hiện.
- Chọn biện pháp giảm thiểu hoặc khôi phục, chẳng hạn rollback, chuyển lưu lượng hoặc cô lập thành phần lỗi.
- Cập nhật tình hình cho các bên liên quan theo nhịp phù hợp.
- Xác nhận dịch vụ đã ổn định, đóng sự cố và thực hiện đánh giá sau sự cố khi cần.

Sự cố được xác định dựa trên tác động và nhu cầu phối hợp, không chỉ dựa vào việc có một cảnh báo đang firing. Một cảnh báo CPU cao có thể chỉ cần kỹ sư xem xét trong giờ làm việc nếu chưa có ảnh hưởng. Một lỗi thanh toán diện rộng có thể cần mở sự cố ngay cả khi hệ thống cảnh báo chưa kích hoạt, chẳng hạn khi đội hỗ trợ nhận được nhiều phản ánh của khách hàng.

Tổ chức có thể tự động tạo hồ sơ sự cố từ một số cảnh báo nghiêm trọng. Khi đó, cảnh báo là tín hiệu khởi tạo quy trình; hồ sơ sự cố vẫn cần được xác minh, phân loại và điều phối theo chính sách ứng phó. Một incident cũng có thể liên quan đến nhiều cảnh báo, nhiều sự kiện và nhiều dịch vụ phụ thuộc.

## 6. Luồng vận hành điển hình

Sơ đồ sau mô tả cách các khái niệm thường nối với nhau. Luồng thực tế có thể có thêm nguồn phát hiện thủ công hoặc cơ chế tự động mở sự cố.

~~~mermaid
flowchart TD
    A["Sự kiện và dữ liệu quan sát"] --> B["Đánh giá điều kiện cảnh báo"]
    B -->|Chưa thỏa| C["Tiếp tục theo dõi"]
    C --> B
    B -->|Đã thỏa| D["Cảnh báo chuyển sang firing"]
    D --> E["Grouping, inhibition và định tuyến"]
    E --> F["Gửi thông báo tới đội trực"]
    F --> G["Xác minh tín hiệu và tác động"]
    G -->|Chưa cần điều phối sự cố| H["Theo dõi, xử lý theo runbook hoặc đóng cảnh báo"]
    G -->|Cần phối hợp ứng phó| I["Khai báo hoặc tham gia sự cố"]
    I --> J["Điều phối, giảm thiểu và khôi phục"]
    J --> K["Xác nhận ổn định và đóng sự cố"]
    K --> L["Rút kinh nghiệm, cập nhật quy tắc và runbook"]
    L --> B
~~~

Ở mỗi bước cần lưu lại thông tin đủ để truy nguyên: tín hiệu nào kích hoạt quy tắc, quy tắc đã đánh giá ra sao, thông báo được gửi đến đâu, ai xác nhận, quyết định mở sự cố dựa trên bằng chứng nào và dịch vụ được xác nhận phục hồi lúc nào.

## 7. Ví dụ xuyên suốt: lỗi tăng trên dịch vụ checkout

Giả sử dịch vụ checkout xử lý giao dịch thanh toán. Trong vài phút, hệ thống ghi nhận các dữ kiện sau:

1. Một bản triển khai mới hoàn tất.
2. Một số pod của checkout khởi động lại.
3. Tỷ lệ yêu cầu HTTP 5xx tăng lên 3% trong 7 phút.
4. Tỷ lệ giao dịch thanh toán thành công giảm rõ rệt.

Có thể phân loại như sau:

| Lớp | Diễn giải trong tình huống |
|---|---|
| Sự kiện | Bản triển khai hoàn tất; pod khởi động lại; các yêu cầu cụ thể trả về HTTP 5xx |
| Tín hiệu | Tỷ lệ HTTP 5xx, tỷ lệ thanh toán thành công, lưu lượng yêu cầu và trạng thái pod |
| Điều kiện cảnh báo | Quy tắc phát hiện tỷ lệ 5xx vượt ngưỡng trong thời gian quy định, đồng thời có đủ lưu lượng |
| Cảnh báo | Một alert instance có tên và nhãn như dịch vụ checkout, đội payments và mức độ ưu tiên đã cấu hình chuyển sang firing |
| Thông báo | Nội dung có số liệu 5xx, thời điểm bắt đầu, dashboard và runbook được gửi tới lịch trực của đội payments |
| Sự cố | Sau khi xác minh nhiều khách hàng không thể thanh toán, đội khai báo sự cố, phân công điều phối và kỹ sư xử lý, rồi xem xét rollback bản triển khai |

Ví dụ này cho thấy sự kiện triển khai có thể là manh mối về nguyên nhân, nhưng không tự nó là sự cố. Điều kiện cảnh báo biến xu hướng lỗi thành tín hiệu cần chú ý. Thông báo đưa tín hiệu tới người chịu trách nhiệm. Khi bằng chứng cho thấy có tác động thực tế và cần phối hợp, đội vận hành khai báo sự cố.

Nếu chỉ có một pod khởi động lại trong lúc triển khai, tỷ lệ lỗi và tỷ lệ thanh toán vẫn bình thường, đội có thể chỉ theo dõi hoặc ghi nhận sự kiện. Nếu tỷ lệ lỗi tăng nhưng lưu lượng rất thấp, quy tắc cần tránh kết luận vội từ một mẫu nhỏ. Nếu khách hàng đã báo lỗi diện rộng nhưng metric chưa cập nhật, đội vẫn có thể mở sự cố dựa trên bằng chứng đó.

## 8. Cách phân loại khi nhận được tín hiệu

Khi thấy một dòng log, một biểu đồ bất thường hoặc một tin nhắn từ hệ thống giám sát, hãy lần lượt tự hỏi:

1. **Đây là dữ kiện nào?** Ghi nhận sự kiện, phép đo hay dấu vết nào đã xuất hiện?
2. **Có quy tắc nào được thỏa mãn?** Điều kiện cảnh báo dùng tín hiệu, ngưỡng và cửa sổ thời gian nào?
3. **Cảnh báo đang ở trạng thái nào?** Đang chờ, đang firing hay đã resolved theo nền tảng?
4. **Thông báo đã tới đâu?** Đúng đội trực chưa, có xác nhận tiếp nhận chưa, có cần escalation không?
5. **Có tác động cần điều phối không?** Người dùng, giao dịch, dữ liệu hoặc cam kết SLO bị ảnh hưởng đến mức nào?

Các câu hỏi này tránh ba nhầm lẫn phổ biến:

- **Coi mọi sự kiện là cảnh báo:** điều này làm tăng nhiễu và khiến người trực khó nhận ra tín hiệu quan trọng.
- **Coi mọi cảnh báo là sự cố:** cảnh báo là kết quả của quy tắc; cần xác minh tác động và nhu cầu phối hợp trước khi phân loại sự cố theo chính sách.
- **Coi gửi thông báo là đã xử lý xong:** gửi, xác nhận, khắc phục và phục hồi là các trạng thái khác nhau.

Một nhầm lẫn khác là cho rằng không có cảnh báo nghĩa là dịch vụ chắc chắn khỏe mạnh. Điều kiện có thể thiếu độ bao phủ, dữ liệu có thể bị gián đoạn hoặc quy tắc có thể cấu hình sai. Vì vậy, cần kiểm thử đường truyền cảnh báo từ nguồn tín hiệu tới người nhận và kiểm tra khả năng phát hiện bằng các tình huống mô phỏng phù hợp.

## 9. Nguyên tắc áp dụng khi thiết kế cảnh báo

Khi chuyển từ quan sát sang cảnh báo, hãy bảo đảm mỗi quy tắc trả lời được các câu hỏi vận hành sau:

- **Có ý nghĩa với người dùng hoặc SLO không?** Ưu tiên tín hiệu phản ánh lỗi, độ trễ, khả năng hoàn thành tác vụ và mức tiêu thụ ngân sách lỗi. Tín hiệu tài nguyên nên được gắn với nguy cơ dịch vụ khi có thể.
- **Có đủ bền vững không?** Chọn ngưỡng, cửa sổ, thời gian duy trì và điều kiện lưu lượng để giảm dao động ngắn hạn và cảnh báo do mẫu quá nhỏ.
- **Có người sở hữu không?** Gắn dịch vụ, đội phụ trách, mức độ ưu tiên và chính sách định tuyến rõ ràng.
- **Người nhận có thể hành động không?** Nội dung thông báo phải có triệu chứng, bằng chứng và runbook giúp bắt đầu điều tra.
- **Có kiểm soát được nhiễu không?** Dùng grouping, deduplication và inhibition để giảm thông điệp lặp, đồng thời xác minh rằng các cảnh báo độc lập quan trọng vẫn được gửi.
- **Có kiểm thử được toàn tuyến không?** Tạo tình huống thử để xác nhận điều kiện chuyển trạng thái, thông báo tới đúng đích, cơ chế xác nhận và escalation hoạt động như dự kiến.

Đối với mỗi cảnh báo cần đánh thức người trực, hãy ghi rõ hành động mong đợi. Nếu người nhận không thể xác định việc cần làm, không biết đội nào sở hữu hoặc không có bằng chứng để bắt đầu điều tra, điều kiện đó cần được xem xét lại trước khi đưa vào paging.

## 10. Bài tập tự kiểm tra

Một hệ thống ghi nhận ba việc: (a) dịch vụ tìm kiếm được triển khai phiên bản mới; (b) tỷ lệ lỗi tìm kiếm vượt 4% trong 10 phút và quy tắc chuyển sang firing; (c) trang trực gửi thông báo tới đội tìm kiếm. Sau khi xác minh, đội thấy người dùng không thể tìm sản phẩm và mở một hồ sơ ứng phó chung.

**Câu hỏi:** Việc nào là sự kiện, việc nào là điều kiện hoặc trạng thái cảnh báo, việc nào là thông báo và việc nào là sự cố?

**Đáp án:**

- Việc triển khai phiên bản mới là sự kiện.
- Quy tắc “tỷ lệ lỗi vượt 4% trong 10 phút” là điều kiện cảnh báo; trạng thái firing là kết quả đánh giá điều kiện tại thời điểm đó.
- Trang trực gửi nội dung tới đội tìm kiếm là thông báo.
- Việc người dùng không thể tìm sản phẩm và đội cần phối hợp ứng phó được quản lý thành sự cố.

Hãy thử thay đổi tình huống: nếu triển khai hoàn tất nhưng không có lỗi, chỉ có sự kiện được ghi nhận. Nếu quy tắc firing nhưng xác minh không có tác động đáng kể, cảnh báo vẫn cần được xử lý theo chính sách nhưng chưa chắc phải mở sự cố. Nếu người dùng báo lỗi diện rộng trước khi quy tắc firing, đội vẫn có thể khai báo sự cố và dùng phản ánh đó làm tín hiệu điều tra.

## Ghi nhớ

Sự kiện cho biết điều gì đã xảy ra; điều kiện cảnh báo xác định khi nào tín hiệu cần được chú ý; thông báo đưa thông tin tới người có trách nhiệm; sự cố tổ chức việc phối hợp kiểm soát tác động và khôi phục dịch vụ. Khi giữ rõ ranh giới giữa bốn lớp, đội vận hành có thể xây dựng cảnh báo ít nhiễu, định tuyến chính xác và phản ứng dựa trên ảnh hưởng thực tế tới người dùng.
