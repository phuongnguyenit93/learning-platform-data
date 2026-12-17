# Phân biệt phạm vi tự chủ và trách nhiệm của BA mới vào nghề, BA chính và BA dẫn dắt

## Mục tiêu bài học

Sau bài này, bạn có thể:

- So sánh ba phạm vi làm việc qua mức độ tự chủ, độ phức tạp và phạm vi ảnh hưởng, thay vì chỉ dựa vào chức danh.
- Phân biệt trách nhiệm về chất lượng phân tích với quyền phê duyệt chính sách, cấu hình hệ thống và quyết định triển khai.
- Chọn bằng chứng để chứng minh mình sẵn sàng nhận phạm vi lớn hơn.
- Xử lý bất đồng giữa kết quả UAT và chất lượng dữ liệu mà không nhận thay thẩm quyền của người khác.

Trong bài, **BA mới vào nghề**, **BA chính** và **BA dẫn dắt** là ba phạm vi phân công giả lập. “BA chính” được hiểu là BA có thể chủ trì phân tích một phạm vi công việc tương đối độc lập. Đây không phải hệ thống chức danh thống nhất trên thị trường. Một tổ chức có thể dùng các tên Junior, Senior, Lead hoặc những tên khác với nội dung công việc khác nhau.

## 1. Đừng dùng số năm để thay cho phạm vi công việc

Hai người cùng có chức danh BA có thể đang chịu trách nhiệm rất khác nhau:

- Người thứ nhất làm rõ một nhóm quy tắc đã được khoanh vùng và được rà soát trước khi bàn giao.
- Người thứ hai tự lập kế hoạch khảo sát, quản lý truy vết và điều phối bất đồng trong một luồng nghiệp vụ.
- Người thứ ba thống nhất cách làm giữa nhiều nhóm, xử lý điểm giao giữa các hệ thống và giúp người khác nâng chất lượng phân tích.

Điểm khác biệt không đơn thuần là “viết tài liệu nhanh hơn”. Có bốn trục để nhận diện phạm vi thực tế:

| Trục so sánh | Câu hỏi cần trả lời |
|---|---|
| Tự chủ | Người đó tự quyết được những bước phân tích nào trong ranh giới đã thống nhất? |
| Trách nhiệm đầu ra | Người đó phải bảo đảm một tài liệu, một chuỗi bằng chứng hay chất lượng phân tích của nhiều nhóm? |
| Độ mơ hồ | Bài toán đã có ranh giới rõ hay còn bất đồng về vấn đề, chính sách và tiêu chí thành công? |
| Phạm vi ảnh hưởng | Sai sót tác động đến một ca kiểm thử, một quy trình hay nhiều nhóm và hệ thống? |

**Tự chủ không có nghĩa là không cần hỏi.** BA tự chủ biết quyết định nào thuộc phạm vi của mình, quyết định nào cần người có thẩm quyền, và lúc nào phải báo vấn đề lên đúng người. Hỏi sớm về quyền tự duyệt là hành vi có trách nhiệm; tự đặt một ngoại lệ để khỏi hỏi lại không phải dấu hiệu trưởng thành.

**Chịu trách nhiệm không có nghĩa là làm mọi thứ.** BA có thể chịu trách nhiệm duy trì truy vết yêu cầu nhưng không phải người tự mình cấu hình luồng, sửa dữ liệu, ký chính sách rồi cho phép triển khai.

## 2. Bảng so sánh ba phạm vi giả lập

| Khía cạnh | BA mới vào nghề | BA chính, làm việc độc lập | BA dẫn dắt |
|---|---|---|---|
| Phạm vi thường được giao | Một phần rõ ranh giới: nhóm yêu cầu, bảng quy tắc hoặc nhóm ca UAT | Một luồng nghiệp vụ hoặc hạng mục thay đổi có nhiều bên tham gia | Nhiều luồng hoặc nhiều nhóm cần cách làm và ranh giới thống nhất |
| Lập kế hoạch phân tích | Dùng khung được hướng dẫn, đề xuất bước làm và nhờ rà soát | Tự chọn thứ tự khảo sát, mô hình hóa, xác nhận và quản lý thay đổi trong phạm vi được giao | Thống nhất cách phối hợp, điểm kiểm soát và tiêu chuẩn đầu ra giữa các nhóm |
| Làm rõ yêu cầu | Ghi câu hỏi, đối chiếu nguồn, nhận diện chỗ chưa hiểu | Chủ trì làm rõ vấn đề, tìm xung đột và đưa các lựa chọn có đánh đổi | Xử lý xung đột xuyên nhóm, giúp làm rõ nguyên tắc chung và nơi cần quyết định |
| Mô hình và quy tắc | Lập BPMN, bảng quyết định theo phạm vi được giao; cần người rà kịch bản | Giữ nhất quán giữa quy trình, quy tắc, dữ liệu và điều kiện nghiệm thu | Giúp nhiều nhóm dùng thuật ngữ, mức chi tiết và tiêu chuẩn kiểm tra tương thích |
| Truy vết | Cập nhật các liên kết được giao; nêu phần thiếu | Chịu trách nhiệm duy trì chuỗi vấn đề → yêu cầu → quy tắc → kiểm thử → bằng chứng | Thiết lập cách truy vết đủ dùng giữa các nhóm, kiểm tra các điểm đứt có rủi ro cao |
| UAT và bất đồng | Chuẩn bị ca, ghi nhận kết quả, báo sai lệch, có người rà | Điều phối việc xác nhận, phân loại bất đồng và theo dõi xử lý đến khi có kết luận | Thống nhất tiêu chí chất lượng và cơ chế giải quyết bất đồng giữa các nhóm |
| Hướng dẫn người khác | Tiếp nhận phản hồi và sửa đầu ra | Rà chéo, chia sẻ cách xử lý tình huống trong phạm vi của mình | Huấn luyện, giao quyền phù hợp và giúp các nhóm tự giữ chất lượng |
| Đánh giá giá trị | Tính đúng chỉ số được giao và nêu hạn chế dữ liệu | Thống nhất cách đo, đối chiếu trước/sau và giải thích giới hạn kết luận | Bảo đảm các nhóm không dùng chỉ số mâu thuẫn hoặc tính trùng lợi ích |
| Cách hỗ trợ cần thiết | Rà soát thường xuyên ở các điểm đã định | Rà soát có mục tiêu ở quyết định quan trọng hoặc vùng rủi ro cao | Phản biện ngang hàng, phối hợp với chủ quy trình và cấp có thẩm quyền |

Bảng này không quy định rằng BA mới chỉ được làm việc đơn giản hoặc BA dẫn dắt không còn làm chi tiết. Khi có rủi ro cao, một người dẫn dắt vẫn có thể trực tiếp kiểm tra ca biên. Điều cần phân biệt là **ai chịu trách nhiệm cho phạm vi nào và cơ chế kiểm tra ra sao**, không phải ai “được phép” dùng một kỹ thuật.

## 3. Một dự án, ba cách nhận trách nhiệm

### Hồ sơ giả lập

Doanh nghiệp muốn rút ngắn thời gian chờ duyệt mua hàng. BA khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT. Nhóm phát triển cấu hình luồng. Chủ quy trình duyệt chính sách. Hội đồng quyết định triển khai.

Các quy tắc đã được cung cấp:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**, tính bằng đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ dưới 20.000.000 đồng do trưởng bộ phận duyệt.
4. Phiếu hợp lệ và đủ chứng từ từ 20.000.000 đồng do giám đốc duyệt.
5. Người đề nghị không tự duyệt.

Cụm “phiếu hợp lệ” trong phần chọn cấp bao gồm việc đã qua kiểm tra số tiền và chứng từ. Không được chọn cấp trước rồi mới kiểm tra chứng từ.

| Điều kiện | Kết quả cần diễn đạt trong yêu cầu |
|---|---|
| Số tiền không phải số nguyên dương | Báo lỗi số tiền; chưa chuyển xét chứng từ hay cấp duyệt |
| Số tiền hợp lệ, thiếu chứng từ | Trả bổ sung; chưa giao cấp duyệt |
| Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 đồng | Xác định cấp trưởng bộ phận; vẫn phải kiểm tra người đề nghị không tự duyệt |
| Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 đồng | Xác định cấp giám đốc; vẫn phải kiểm tra người đề nghị không tự duyệt |

Nếu người đề nghị đồng thời là người giữ chức danh có thẩm quyền, dữ kiện trên chưa quy định người thay thế. BA phải ghi nhận khoảng trống và xin chủ quy trình xác nhận cách xử lý; không tự cho phép tự duyệt, tự nâng cấp hay chỉ định người khác. Cho đến khi có chính sách được chấp thuận, chưa thể coi kịch bản đó là đủ điều kiện xử lý hoàn chỉnh.

### 3.1. BA mới vào nghề: làm đúng phần việc và đưa vấn đề ra ánh sáng

Ví dụ phần việc được giao: lập bảng quyết định và các ca biên cho luồng duyệt.

Một đầu ra tốt gồm:

- Quy tắc có nguồn xác nhận và mã nhận diện.
- Ca số tiền bằng 0, số âm, số không nguyên; ca thiếu chứng từ; ca sát ngưỡng và đúng ngưỡng 20.000.000 đồng.
- Ca người đề nghị trùng người duyệt để phát hiện chính sách còn thiếu.
- Danh sách câu hỏi chưa chốt, không lẫn câu trả lời tự giả định.
- Phiên bản đã được người rà soát xem lại trước khi bàn giao.

Mức tự chủ phù hợp là tự lập nháp, tự kiểm tra tính đầy đủ và đề xuất câu hỏi. Việc được rà soát không miễn trách nhiệm đọc lại đầu ra hoặc nói rõ điều mình chưa chắc.

Ví dụ lời báo vấn đề tốt:

> Em có ca phiếu 20.000.000 đồng thiếu chứng từ. Theo thứ tự quy tắc, kết quả là trả bổ sung, chưa chuyển giám đốc. Em đã thêm ca này vào bộ kiểm thử và cần rà soát trước khi bàn giao.

Ngược lại, “em thấy đúng ngưỡng nên cứ chuyển giám đốc” cho thấy người làm chưa giữ được thứ tự kiểm tra, dù đã nhớ đúng ngưỡng tiền.

### 3.2. BA chính: giữ được toàn bộ chuỗi phân tích trong phạm vi

Với cùng dự án, BA chính không chỉ nộp một bảng quy tắc. Người này chịu trách nhiệm giữ liên kết giữa vấn đề, quy trình, quy tắc, ca UAT, dữ liệu và các quyết định còn mở.

Ví dụ chuỗi truy vết tối giản:

| Vấn đề hoặc ràng buộc | Đầu ra phân tích | Bằng chứng kiểm tra | Quyết định cần có |
|---|---|---|---|
| Phiếu thiếu chứng từ bị chuyển đi duyệt | Bước kiểm tra chứng từ đặt trước chọn cấp | Ca số tiền hợp lệ, thiếu chứng từ, kể cả đúng 20.000.000 đồng | Chủ quy trình xác nhận quy tắc và thứ tự |
| Phiếu đúng 20.000.000 đồng đi sai cấp | Ngưỡng dưới 20 triệu / từ 20 triệu | Ca 19.999.999, 20.000.000 và 20.000.001 đồng, đều đủ chứng từ | Xác nhận kết quả mong đợi |
| Người đề nghị không tự duyệt | Ràng buộc phân tách vai trò | Ca người đề nghị trùng người có thẩm quyền | Chủ quy trình xác nhận đường xử lý thay thế |
| Chưa rõ có nên triển khai | Tiêu chí sẵn sàng gồm cả chức năng và dữ liệu | Kết quả UAT và bảng đối soát chuyển đổi tách riêng | Hội đồng quyết định triển khai |

BA chính có thể chủ trì buổi làm rõ, đề xuất hai phương án, ghi quyết định và theo dõi người xử lý. Tuy vậy, việc chủ trì không biến BA thành người có quyền ký chính sách hoặc tự chấp nhận rủi ro triển khai.

Dấu hiệu quan trọng của phạm vi độc lập là: khi có thay đổi một quy tắc, người đó biết phải rà lại mô hình, ca kiểm thử, chỉ số và quyết định nào, không chờ người khác liệt kê từng nơi cần sửa.

### 3.3. BA dẫn dắt: nâng chất lượng phối hợp, không gom mọi quyết định

Khi nhiều nhóm cùng tham gia, BA dẫn dắt làm rõ các điểm giao:

- Các nhóm có cùng hiểu “đã duyệt”, “trả bổ sung” và “sẵn sàng triển khai” không?
- Quy tắc nghiệp vụ do ai xác nhận, cấu hình do ai thực hiện, bằng chứng do ai kiểm tra?
- Khi thay đổi ngưỡng hoặc luồng, nhóm nào phải nhận thông tin và cập nhật đầu ra?
- Dữ liệu chuyển đổi không đạt thì ai xác minh, ai sửa và ai có quyền xem xét rủi ro còn lại?
- Các BA khác có thể tự sử dụng tiêu chuẩn, hay mọi việc vẫn phải chờ một người kiểm tra?

Đầu ra có thể là một mẫu truy vết dùng chung, tiêu chí rà soát, danh sách quyết định xuyên nhóm và lịch kiểm tra ở các mốc quan trọng. Tiêu chuẩn nên đủ để giảm sai lệch, không phải thêm biểu mẫu chỉ để chứng tỏ đang dẫn dắt.

Một người tự viết lại tất cả tài liệu của nhóm có thể làm dự án chạy nhanh trong ngắn hạn, nhưng chưa chứng minh được năng lực dẫn dắt. Bằng chứng mạnh hơn là các nhóm tự làm đúng, hiểu vì sao phải làm, và biết khi nào cần đưa vấn đề lên.

## 4. Tách trách nhiệm phân tích khỏi quyền ra quyết định

Trong hồ sơ giả lập này, phân công có thể được diễn đạt như sau:

| Công việc | Trách nhiệm của BA trong phạm vi được giao | Người hoặc nhóm giữ phần trách nhiệm khác |
|---|---|---|
| Khảo sát và mô tả quy trình | Thu thập, mô hình hóa, kiểm tra hiểu đúng, ghi phần chưa rõ | Người thực hiện nghiệp vụ cung cấp và xác nhận thực tế vận hành |
| Chính sách duyệt mua hàng | Làm rõ, phát hiện mâu thuẫn, trình phương án và ảnh hưởng | Chủ quy trình duyệt chính sách |
| Cấu hình luồng | Làm rõ yêu cầu, kết quả mong đợi và liên kết kiểm thử | Nhóm phát triển cấu hình và xử lý lỗi kỹ thuật |
| Chuẩn bị UAT | Thiết kế ca, dữ liệu giả lập, tiêu chí và cách ghi bằng chứng | Người nghiệm thu nghiệp vụ phải được xác định theo phân công dự án |
| Đối soát chuyển đổi | Nêu khóa đối soát, sai lệch, ảnh hưởng và điều kiện kiểm tra lại | Người sửa dữ liệu và người xác nhận phải được phân công rõ |
| Quyết định triển khai | Tổng hợp bằng chứng, lựa chọn, rủi ro, kiến nghị | Hội đồng quyết định triển khai |

Hồ sơ chưa chỉ định mọi người ký nghiệm thu hoặc sửa dữ liệu. Vì vậy, BA phải yêu cầu làm rõ tên vai trò ở các ô còn thiếu, thay vì coi mình mặc nhiên là người chịu trách nhiệm cuối cùng.

Đây là lý do cần phân biệt các động từ:

- **Đề xuất:** đưa lựa chọn và lý do.
- **Thực hiện:** làm thay đổi hoặc tạo đầu ra đã được phân công.
- **Kiểm tra/xác nhận:** đối chiếu bằng chứng với tiêu chí.
- **Phê duyệt/quyết định:** dùng thẩm quyền để chấp thuận chính sách, rủi ro hoặc hành động.

Một người có thể giữ nhiều vai trò nếu tổ chức cho phép, nhưng phải ghi rõ từng vai trò và xung đột cần kiểm soát. Chức danh BA mới, BA chính hay BA dẫn dắt tự nó không cấp quyền phê duyệt.

## 5. Trưởng thành nghề nghiệp thể hiện rõ nhất khi bằng chứng không cùng một màu

Giả sử UAT của phần luồng duyệt đạt, nhưng khi chuyển 12 phiếu, số dòng nguồn và đích bằng nhau mà mã C07 bị trùng, C09 bị thiếu.

“Đủ 12 dòng” chỉ là kiểm tra số lượng. Nó không chứng minh đủ 12 khóa duy nhất, đúng đối tượng và đúng số liệu. Hai dòng cùng C07 không thay thế được phiếu C09.

| Phạm vi | Cách phản ứng phù hợp |
|---|---|
| BA mới vào nghề | Ghi rõ C07 trùng, C09 thiếu; giữ bằng chứng; báo người rà và BA phụ trách. Không đánh dấu đối soát đạt chỉ vì đủ dòng |
| BA chính | Xác định tiêu chí không đạt, phân tích ảnh hưởng, đề nghị chỉ định người sửa và người kiểm tra lại; tách kết luận UAT chức năng khỏi kết luận chuyển đổi |
| BA dẫn dắt | Giúp các nhóm thống nhất tiêu chí sẵn sàng, cơ chế xử lý bất đồng và điểm quyết định; bảo đảm không có nhóm nào dùng UAT đạt để che lấp lỗi dữ liệu |

Một kiến nghị có thể trình bày:

> Phần duyệt có thể được xem xét nghiệm thu riêng nếu đúng phạm vi và đủ người xác nhận. Phần chuyển đổi chưa đạt vì C07 trùng và C09 thiếu. Kiến nghị hoãn chuyển cho tới khi đối soát đủ 12 khóa duy nhất, đúng đối tượng và số liệu; trình hội đồng xem xét triển khai sau khi kiểm tra lại.

BA không tự bấm triển khai hoặc tự ký hoãn thay hội đồng. BA có trách nhiệm không mô tả sai tình trạng để tạo cảm giác “mọi thứ đều đạt”.

Nếu cân nhắc triển khai theo giai đoạn, phải chỉ ra phần nào có thể tách biệt, phụ thuộc nào còn tồn tại và ai có thẩm quyền chấp thuận. Đây là phương án cần chứng minh, không phải cách né tiêu chí dữ liệu. Nếu có phương án quay về, cần làm rõ người thực hiện, dữ liệu bị ảnh hưởng và điều kiện kích hoạt trước khi đề xuất sử dụng.

## 6. Nói về giá trị mà không nhận quá phần đóng góp

Mẫu giả lập có bốn thời gian chờ trước thay đổi: **8, 12, 10, 14 giờ**. Sau thay đổi: **5, 7, 6, 6 giờ**. Mẫu trước có một phiếu đúng 20.000.000 đồng chuyển sai cấp; mẫu sau không ghi nhận sai cấp. Mục tiêu là giảm ít nhất 30% thời gian chờ.

Khi dùng dữ liệu này, cần thống nhất điểm bắt đầu/kết thúc đo và áp dụng cùng một định nghĩa cho hai mẫu. Nếu cách ghi thời gian khác nhau thì phải xử lý khả năng không so sánh được trước khi kết luận.

Theo số liệu đã cho:

- Trung bình trước: (8 + 12 + 10 + 14) / 4 = **11 giờ**.
- Trung bình sau: (5 + 7 + 6 + 6) / 4 = **6 giờ**.
- Mức giảm trung bình: (11 − 6) / 11 × 100 ≈ **45,45%**.
- Tỷ lệ sai cấp trong hai mẫu bốn phiếu lần lượt là **1/4 = 25%** và **0/4 = 0%**.

Mức giảm quan sát được vượt mục tiêu 30% trong mẫu. Tuy nhiên, bốn phiếu mỗi giai đoạn chưa đủ để suy rộng rằng quy trình luôn đạt kết quả đó. Không ghi nhận sai cấp trong bốn phiếu sau cũng không chứng minh hệ thống không bao giờ sai.

Thời gian chờ khác công thao tác. Giảm năm giờ chờ trung bình không có nghĩa tiết kiệm năm giờ lao động cho mỗi phiếu, càng chưa đủ để quy thành tiền lương tiết kiệm. Muốn ước tính lợi ích tiền tệ cần thêm dữ liệu phù hợp, chẳng hạn công thao tác thực tế, khối lượng và chi phí được xác nhận.

Cách kể đóng góp cá nhân cần tương xứng:

- BA mới: “Tôi xây ca biên và sửa bảng quyết định sau rà soát; bằng chứng cho thấy mẫu sau không có phiếu sai cấp.”
- BA chính: “Tôi duy trì truy vết và điều phối làm rõ quy tắc, giúp nhóm kiểm thử đúng các rủi ro đã xác định.”
- BA dẫn dắt: “Tôi thống nhất tiêu chuẩn rà soát giữa các nhóm và hỗ trợ các BA áp dụng, tránh kết luận triển khai chỉ từ kết quả UAT.”

Cả ba đều không nên nói “tôi làm giảm 45,45% thời gian chờ” như thể BA một mình tạo ra kết quả. Thay đổi còn có đóng góp của chủ quy trình, nhóm phát triển, người kiểm thử và người vận hành.

## 7. Chọn phạm vi tiếp theo bằng bằng chứng

Thay vì hỏi “bao lâu thì lên cấp?”, hãy hỏi “tôi đã làm chủ được phạm vi nào, còn cần cơ chế hỗ trợ gì?”.

| Bước chuyển mong muốn | Bằng chứng nên có | Khoảng trống cần xử lý |
|---|---|---|
| Từ làm phần việc sang chủ trì một luồng | Tự hoàn thiện chuỗi truy vết, phát hiện thay đổi ảnh hưởng nhiều đầu ra, chủ trì một buổi làm rõ có kết luận | Chỉ viết tốt một tài liệu nhưng bỏ sót ca biên, nguồn xác nhận hoặc quyết định còn mở |
| Từ chủ trì một luồng sang hỗ trợ nhiều nhóm | Thống nhất được thuật ngữ và tiêu chí, giúp nhóm khác tự áp dụng, giải quyết được một điểm giao gây bất đồng | Tự làm thay mọi người, áp mẫu cứng nhắc hoặc nhầm quyền điều phối với quyền quyết định |
| Nhận bài toán mơ hồ hơn | Biết đặt vấn đề, đưa phương án, phân tích đánh đổi và đề nghị đúng người quyết định | Vội chọn giải pháp khi chưa rõ mục tiêu, dữ liệu hoặc thẩm quyền |

Có thể thỏa thuận một phạm vi thử nghiệm nhỏ: chủ trì một nhóm yêu cầu trong một chu kỳ, có mốc rà trước khi xác nhận và trước khi nghiệm thu. Kết thúc chu kỳ, đối chiếu đầu ra và mức hỗ trợ thực tế cần dùng. Cách này cho bằng chứng cụ thể hơn việc giao toàn bộ dự án chỉ vì người đó có chức danh mới.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều chỉnh |
|---|---|
| BA mới chỉ cần chép lại lời người dùng | Vẫn phải kiểm tra hiểu đúng, phát hiện mâu thuẫn và báo phần chưa rõ trong phạm vi được giao |
| BA chính phải tự trả lời được mọi câu hỏi | Phải biết tìm bằng chứng, đưa lựa chọn và tìm đúng người có quyền trả lời |
| BA dẫn dắt có quyền đổi chính sách | Dẫn dắt phân tích không đồng nghĩa được duyệt chính sách |
| Tài liệu nhiều và đẹp chứng minh cấp độ cao | Cần xem đầu ra có giúp quyết định đúng, kiểm thử được và quản lý thay đổi được không |
| UAT đạt tức là đủ điều kiện triển khai | Còn phải xét phạm vi nghiệm thu, dữ liệu, điều kiện vận hành và quyết định có thẩm quyền |
| Dòng nguồn bằng dòng đích tức là chuyển đổi đạt | Cần kiểm tra khóa duy nhất, đủ đối tượng và đúng số liệu |
| Chứng chỉ hoặc tên chức danh tự chứng minh phạm vi tự chủ | Phải xem công việc và bằng chứng thực tế; không suy cấp bậc từ tên chứng chỉ |

## 9. Bài thực hành: giao cùng một dự án cho ba phạm vi BA

### Đề bài

Dùng dữ liệu giả lập sau, không dùng hồ sơ thật:

- BA khảo sát quy trình, lập bảng quyết định và thiết kế ca UAT; nhóm phát triển cấu hình luồng; chủ quy trình duyệt chính sách; hội đồng quyết định triển khai.
- Kiểm tra số tiền là số nguyên dương trước. Phiếu có số tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước khi chọn cấp. Phiếu hợp lệ và đủ chứng từ dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt. Người đề nghị không tự duyệt; chưa có quy định người thay thế nếu hai vai trò trùng nhau.
- Bốn thời gian chờ trước là 8, 12, 10, 14 giờ; bốn thời gian sau là 5, 7, 6, 6 giờ. Mẫu trước có một phiếu 20.000.000 đồng chuyển sai cấp; mẫu sau không sai cấp. Mục tiêu giảm thời gian chờ ít nhất 30%.
- UAT phần duyệt được báo đạt. Khi chuyển 12 phiếu, số dòng nguồn và đích khớp nhưng C07 trùng và C09 thiếu. Người quản lý muốn triển khai; kế toán phản đối vì dữ liệu lệch.

Thực hiện bốn yêu cầu:

1. Viết ba mô tả phân công, mỗi mô tả gồm phạm vi, đầu ra tự chịu trách nhiệm, điểm cần rà và giới hạn quyết định. Không chỉ thay tên chức danh trên cùng một mô tả.
2. Với ca phiếu 20.000.000 đồng thiếu chứng từ và ca người đề nghị trùng người duyệt, nêu đầu ra BA cần chuẩn bị ở từng phạm vi. Chỉ ra nội dung cần xin xác nhận, không tự bổ sung chính sách.
3. Viết kiến nghị tối đa 150 từ cho bất đồng triển khai. Tách điều đã có bằng chứng, điều chưa đạt, người có thẩm quyền và điều kiện xem xét lại.
4. Chọn một phạm vi tiếp theo phù hợp với mình. Nêu hai bằng chứng công việc đã có và một khoảng trống cần học. Đề xuất một việc nhỏ để kiểm chứng tiến bộ.

### Tự đối chiếu

Một câu trả lời đạt cần thể hiện:

- BA mới có phạm vi đủ rõ và người rà kịch bản. BA chính chịu trách nhiệm truy vết, điều phối bất đồng trong phạm vi. BA dẫn dắt thống nhất tiêu chuẩn giữa các nhóm và hướng dẫn người khác.
- Phiếu 20.000.000 đồng thiếu chứng từ phải trả bổ sung, chưa giao giám đốc. Với số tiền không hợp lệ phải xử lý kiểm tra số tiền trước. Ca tự duyệt làm lộ khoảng trống chính sách; chưa được tự chỉ định người thay thế.
- UAT chức năng và chất lượng chuyển đổi là hai kết luận khác nhau. Đủ 12 dòng không xóa được lỗi C07/C09. Hoãn chuyển cho đến khi đủ 12 khóa duy nhất, đúng đối tượng và số liệu; xác định người sửa, người kiểm tra và mốc xem xét lại. Hội đồng vẫn là nơi quyết định triển khai.
- Có thể báo mẫu giảm từ 11 xuống 6 giờ, khoảng 45,45%; nêu giới hạn bốn phiếu và không quy toàn bộ thời gian chờ thành công lao động.
- Không tự nhận công của cả nhóm, không dùng tên chức danh hay chứng chỉ thay cho minh chứng.

Chấm 0–2 điểm cho mỗi tiêu chí dưới đây. Đây là thước rà bài học, không phải thang xếp hạng nhân sự.

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Xác định vai trò | Nhầm BA với người ký duyệt hoặc triển khai | Có phân vai nhưng thiếu ranh giới | Phân biệt rõ người đề xuất, thực hiện, xác nhận và quyết định |
| Truy vết bằng chứng | Chỉ nêu “đạt” | Có bằng chứng nhưng chưa gắn với điều kiện | Liên kết được quy tắc, ca biên, UAT và sai lệch chuyển đổi |
| Phân tích đánh đổi | Chỉ thúc triển khai hoặc chặn mà không có lý do | Nêu rủi ro nhưng thiếu điều kiện xem xét lại | Tách phạm vi, nêu lựa chọn, phụ thuộc và điều kiện kiểm tra lại |
| Giải thích tác động | Suy rộng hoặc quy thời gian chờ thành tiền lương | Tính đúng nhưng giới hạn kết luận chưa rõ | Tính đúng, giới hạn đúng và mô tả đóng góp cá nhân tương xứng |

## Kết luận

Phạm vi BA lớn hơn nghĩa là làm chủ một chuỗi phân tích rộng hơn, xử lý nhiều mơ hồ hơn và giúp nhiều người phối hợp tốt hơn. Nó không mặc nhiên trao thêm quyền ký duyệt. Để chứng minh sự trưởng thành, hãy cho thấy bạn biết giữ bằng chứng, nêu đúng giới hạn, đưa quyết định đến đúng người và nâng chất lượng công việc của cả phạm vi mình nhận.

