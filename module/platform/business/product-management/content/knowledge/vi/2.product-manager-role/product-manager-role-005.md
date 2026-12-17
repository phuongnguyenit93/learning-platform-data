# Nhóm được trao quyền và nhóm nhận yêu cầu triển khai tính năng

> **Trọng tâm bài học:** Phân biệt hai mô hình bằng quyền chọn bài toán, chọn giải pháp và điều chỉnh kế hoạch khi có bằng chứng mới, không bằng chức danh hay tên đội. **Nguyên tắc cốt lõi:** Chỉ giao trách nhiệm về kết quả tương xứng với quyền quyết định, năng lực và ràng buộc đã thống nhất; quyền tự chủ không loại bỏ chất lượng thực thi hay trách nhiệm giải trình.

## Mục tiêu học tập

- Phân biệt output, outcome và tác động kinh doanh trong một yêu cầu sản phẩm cụ thể.
- Chẩn đoán nhóm đang được trao quyền đến đâu bằng cách truy lại người chọn giải pháp và người được quyền thay đổi quyết định.
- Chuyển một yêu cầu tính năng thành đề bài có nhóm người dùng, kết quả mong muốn, chỉ số bảo vệ và giới hạn quyết định.
- Thiết kế hợp đồng làm việc xác định quyền tự quyết, trường hợp cần phê duyệt và điều kiện dừng hoặc mở rộng.
- Đánh giá kết quả sau ra mắt mà không đồng nhất giao đúng hạn với tạo giá trị hoặc nhầm so sánh trước–sau với quan hệ nhân quả.

## 1. Khác nhau ở quyền giải bài toán, không phải ở tên gọi

Một nhóm có Product Manager, Designer và kỹ sư chưa chắc đã là nhóm được trao quyền. Nếu nhóm chỉ nhận danh sách tính năng đã chốt, ước lượng công sức và làm đúng hạn, cách vận hành của nhóm vẫn chủ yếu là **nhận yêu cầu triển khai tính năng**. Ngược lại, một nhóm nhỏ không có đủ các chức danh đó vẫn có thể được trao quyền nếu họ có bài toán rõ, có năng lực cần thiết và thực sự được quyết định cách giải trong phạm vi đã thống nhất.

Trong bài này:

- **Nhóm được trao quyền** là nhóm chịu trách nhiệm giải một bài toán sản phẩm và cải thiện kết quả đã thống nhất, được lựa chọn và điều chỉnh giải pháp trong những ràng buộc rõ ràng.
- **Nhóm nhận yêu cầu triển khai tính năng** là nhóm được giao một giải pháp hoặc phạm vi đầu ra tương đối cố định; trách nhiệm chính là biến yêu cầu đó thành sản phẩm hoạt động đúng, an toàn và đạt chất lượng triển khai.

Đây là hai mô hình phân bổ quyền quyết định, không phải cách chia nhóm thành “giỏi” và “kém”. Một nhóm triển khai có thể rất mạnh về kỹ thuật, phối hợp tốt và tạo giá trị lớn. Một nhóm mang tên “được trao quyền” vẫn có thể ra quyết định thiếu bằng chứng hoặc không tạo kết quả nếu tổ chức thiếu định hướng, dữ liệu và cơ chế phản hồi.

Với Product Manager, điểm cần hiểu là: **ai sở hữu bài toán, ai chọn giải pháp, ai đánh giá kết quả và ai có quyền thay đổi kế hoạch khi bằng chứng mới xuất hiện?** Câu trả lời quyết định cách PM xác định vấn đề người dùng, kiểm chứng giả thuyết, ưu tiên, lập lộ trình và tổ chức ra mắt.

## 2. Đầu ra, kết quả và tác động

Ba tầng này thường bị gộp làm một:

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| Đầu ra, hay output | Nhóm đã tạo và đưa ra thứ gì? | Một luồng thiết lập tài khoản mới được phát hành. |
| Kết quả, hay outcome | Hành vi hoặc trải nghiệm nào đã thay đổi? | Người dùng phù hợp hoàn tất tác vụ đầu tiên dễ hơn. |
| Tác động kinh doanh | Thay đổi đó đóng góp gì cho tổ chức? | Nhiều tài khoản đủ điều kiện tiếp tục sử dụng và trả phí. |

Phát hành đúng hạn chứng minh nhóm đã hoàn thành một đầu ra. Điều đó chưa tự chứng minh người dùng được phục vụ tốt hơn, cũng chưa chứng minh doanh thu tăng vì đầu ra ấy. Giữa các tầng luôn có giả định cần kiểm tra.

Nhóm nhận yêu cầu triển khai thường được giao trực tiếp tầng đầu ra. Người đặt yêu cầu hoặc bộ phận khác chịu trách nhiệm nhiều hơn về việc chọn đúng giải pháp và liên hệ đầu ra với kết quả. Nhóm được trao quyền nhận trách nhiệm lớn hơn đối với mối liên hệ đó: phát hiện nhu cầu, so sánh phương án, tạo thay đổi, đo lường rồi điều chỉnh.

Tuy nhiên, nhóm không thể kiểm soát mọi yếu tố của một kết quả kinh doanh. Giá, chiến dịch tiếp thị, biến động thị trường hay chất lượng hỗ trợ có thể ảnh hưởng cùng lúc. Vì vậy, trách nhiệm với outcome không nên bị hiểu là “phải bảo đảm con số bằng mọi giá”. Nó bao gồm:

1. Chọn bài toán có căn cứ và chỉ số có ý nghĩa.
2. Nêu rõ giả định, giới hạn ảnh hưởng và các bên phụ thuộc.
3. Thực hiện những quyết định hợp lý trong phạm vi được giao.
4. Đo kết quả trung thực, kể cả kết quả không như mong đợi.
5. Dừng, đổi hoặc mở rộng giải pháp dựa trên bằng chứng.

Một thay đổi làm tăng đăng ký nhưng kéo theo khiếu nại, gian lận hoặc người dùng không phù hợp chưa chắc là thành công. Outcome phải được đọc cùng các chỉ số bảo vệ chất lượng và lợi ích dài hạn.

## 3. So sánh hai cách vận hành

| Khía cạnh | Nhóm nhận yêu cầu triển khai tính năng | Nhóm được trao quyền |
|---|---|---|
| Đầu vào điển hình | Tính năng, đặc tả, phạm vi và hạn giao | Vấn đề, nhóm người dùng, kết quả mong muốn và ràng buộc |
| Câu hỏi trung tâm | “Làm thế nào để xây đúng yêu cầu này?” | “Giải pháp nào có khả năng tạo kết quả tốt nhất?” |
| Quyền chọn giải pháp | Thường nằm nhiều ở bên đặt yêu cầu | Được giao đáng kể cho nhóm trong giới hạn thống nhất |
| Hoạt động khám phá | Có thể tập trung làm rõ yêu cầu và tính khả thi | Tìm hiểu vấn đề, kiểm tra giá trị, khả năng sử dụng, khả thi và phù hợp kinh doanh |
| Ưu tiên hằng ngày | Hoàn thành các hạng mục đã cam kết | Phân bổ công sức theo giá trị kỳ vọng, rủi ro và điều đã học |
| Lộ trình | Thường mô tả tính năng và mốc giao | Thường nêu bài toán, kết quả, giả thuyết; vẫn có mốc khi cần |
| Thay đổi sau phát hiện mới | Thường cần xin thay đổi phạm vi | Nhóm được điều chỉnh trong quyền hạn đã giao và thông báo phù hợp |
| Đánh giá thành công | Phạm vi, tiến độ, chất lượng và độ ổn định | Kết quả người dùng, đóng góp kinh doanh, chất lượng và hiệu quả học hỏi |
| Vai trò nổi bật của PM | Làm rõ yêu cầu, điều phối và quản lý kỳ vọng | Kết nối chiến lược với bài toán, bằng chứng, quyết định và kết quả |

Bảng mô tả khuynh hướng, không phải quy luật tuyệt đối. Nhóm triển khai vẫn cần hiểu người dùng và nêu rủi ro. Nhóm được trao quyền vẫn phải quản lý phạm vi, nợ kỹ thuật, lịch phát hành và các cam kết đã được phê duyệt. Khác biệt quan trọng nhất không nằm ở việc có họp nghiên cứu hay có bảng chỉ số, mà ở **bằng chứng có thực sự làm thay đổi quyết định hay không**.

### Một phép thử đơn giản

Hãy hỏi: “Nếu nhóm chứng minh được tính năng được yêu cầu không giải quyết vấn đề, nhóm có thể đề xuất không xây, đổi phương án hoặc thu hẹp phạm vi không?”

- Nếu câu trả lời là “không, vẫn phải làm vì đã được yêu cầu”, quyền chủ yếu đang nằm ngoài nhóm.
- Nếu câu trả lời là “có, miễn là nhóm giải thích được bằng chứng và tuân thủ cam kết, giới hạn đã thống nhất”, nhóm có quyền giải bài toán thực chất hơn.

Không cần nhóm có quyền đơn phương hủy mọi cam kết mới được gọi là trao quyền. Những quyết định ảnh hưởng ngân sách lớn, nghĩa vụ pháp lý, hợp đồng hoặc nhiều đơn vị vẫn có thể cần phê duyệt ở cấp khác.

### Sơ đồ quyền quyết định và vòng phản hồi

```mermaid
flowchart TD
    A["Chiến lược, người dùng và ràng buộc"] --> B["Làm rõ vấn đề và kết quả cần đạt"]
    B --> C{"Giải pháp đã được chốt hợp lệ?"}
    C -->|Có| D["Nhóm triển khai làm rõ phạm vi và tiêu chí chấp nhận"]
    C -->|Chưa| E["Nhóm được trao quyền so sánh và kiểm chứng phương án"]
    E --> F{"Phương án nằm trong quyền hạn?"}
    F -->|Không| G["Xin quyết định ở cấp có thẩm quyền"]
    G --> F
    F -->|Có| H["Xây và phát hành trong phạm vi đã duyệt"]
    D --> H
    H --> I["Đo outcome, chất lượng và chỉ số bảo vệ"]
    I --> J["Ghi bằng chứng; quyết định dừng, đổi hoặc mở rộng"]
    J --> B
```

Nhánh triển khai không bỏ bước đo kết quả. Nhánh trao quyền có thêm quyền chọn và đổi phương án trong giới hạn, còn quyết định vượt giới hạn vẫn phải đi qua đúng người có thẩm quyền.

## 4. Trao quyền cần một “hợp đồng làm việc” rõ ràng

“Các bạn tự quyết hết” không phải một bản giao việc tốt. Nếu không có chiến lược, nhóm có thể tối ưu một chỉ số cục bộ, chọn người dùng sai hoặc theo đuổi vấn đề không đáng giải quyết. Trao quyền hữu ích cần ít nhất sáu thành phần.

### 4.1. Định hướng và bài toán

Lãnh đạo cần làm rõ sản phẩm phục vụ ai, đem lại giá trị gì, lợi thế nào cần củng cố và ưu tiên chiến lược hiện tại là gì. Bài toán nhóm nhận phải đủ cụ thể để hành động nhưng không khóa sẵn một phương án.

Ví dụ, “tăng trưởng” quá rộng; “xây một trình hướng dẫn gồm sáu bước” lại khóa giải pháp quá sớm. Một đề bài tốt hơn là: “Giảm trở ngại khi các cửa hàng nhỏ thiết lập danh mục lần đầu để họ sớm hoàn tất giao dịch thử, không làm tăng gánh nặng hỗ trợ.”

Đề bài đó liên hệ với định vị sản phẩm: nếu lời hứa cốt lõi là giúp cửa hàng nhỏ bắt đầu nhanh, thời gian đi đến giá trị đầu tiên quan trọng hơn số lượng màn hình hướng dẫn đã xây.

### 4.2. Phạm vi và ràng buộc

Nhóm cần biết mình được thay đổi những gì, với nguồn lực và điều kiện nào:

- Phân khúc người dùng và hành trình thuộc phạm vi nhóm.
- Ngân sách, nhân sự, hạ tầng và dữ liệu có thể sử dụng.
- Các nghĩa vụ bảo mật, quyền riêng tư, pháp lý, hợp đồng và khả năng tiếp cận.
- Những mốc bắt buộc, những hệ thống dùng chung và các phụ thuộc liên nhóm.
- Phạm vi thử nghiệm, điều kiện dừng và kế hoạch khôi phục khi phát hành gây vấn đề.

Một ràng buộc hợp lệ không phải bằng chứng rằng nhóm thiếu quyền. Vấn đề là ràng buộc phải được công khai và đủ cụ thể, không liên tục xuất hiện sau khi nhóm đã đưa ra quyết định.

### 4.3. Quyền quyết định và đường xử lý bất đồng

Không dùng câu “mọi người cùng chịu trách nhiệm” để né tránh người có quyền quyết định. Cần thống nhất theo từng loại việc, chẳng hạn:

| Loại quyết định | Nhóm có thể tự quyết trong thỏa thuận | Khi nào cần phối hợp hoặc phê duyệt thêm? |
|---|---|---|
| Cách kiểm tra giả thuyết | Chọn phỏng vấn, mẫu thử, phân tích dữ liệu phù hợp | Có dữ liệu nhạy cảm, chi phí vượt hạn mức hoặc ảnh hưởng người dùng ngoài phạm vi |
| Thiết kế và phạm vi giải pháp | Chọn phương án và chia nhỏ phạm vi thử nghiệm | Thay đổi định vị, chính sách giá, hợp đồng hoặc trải nghiệm chung của sản phẩm |
| Triển khai kỹ thuật | Chọn cách xây trong chuẩn kỹ thuật và vận hành | Ảnh hưởng kiến trúc chung, bảo mật hay năng lực hệ thống của nhóm khác |
| Phát hành | Chọn thời điểm thử nghiệm trong giới hạn đã duyệt | Có mốc công bố, yêu cầu kiểm định hoặc cam kết đối tác phải tuân thủ |
| Dừng một hướng | Dừng thử nghiệm chưa hiệu quả trong phạm vi nhóm | Việc dừng làm thay đổi cam kết với khách hàng hoặc mục tiêu cấp công ty |

Đây là mẫu tham khảo, không phải ma trận áp dụng sẵn cho mọi tổ chức. Nhóm cần ghi rõ người quyết định cuối cùng, ai cần được hỏi và cách giải quyết khi bất đồng. PM không mặc nhiên có quyền bỏ qua ý kiến chuyên môn của kỹ sư, thiết kế, pháp chế hay vận hành.

### 4.4. Năng lực và quyền tiếp cận

Quyền tự chọn giải pháp không có nhiều ý nghĩa nếu nhóm không thể gặp người dùng, không có dữ liệu đáng tin, không thể thử nghiệm hoặc phải chờ nhiều tháng để được phát hành. Năng lực cần có có thể nằm trong nhóm hoặc đến từ cơ chế hỗ trợ rõ ràng:

- Nghiên cứu nhu cầu, phân tích dữ liệu và đánh giá thị trường.
- Thiết kế trải nghiệm và kiểm tra khả năng sử dụng.
- Đánh giá tính khả thi, xây dựng và vận hành sản phẩm.
- Hiểu mô hình kinh doanh, chi phí, rủi ro và điều kiện ra mắt.

Thiếu một năng lực không phải lý do tự ý bỏ qua bước đó. PM cần nêu giới hạn, tìm hỗ trợ hoặc giảm phạm vi quyết định cho phù hợp.

### 4.5. Cơ chế đo lường

Mục tiêu phải đi cùng định nghĩa chỉ số, nhóm người dùng được tính, khoảng thời gian quan sát, dữ liệu nền và các chỉ số bảo vệ. Nếu chỉ nói “tăng trải nghiệm” hoặc “cải thiện giữ chân”, nhóm và lãnh đạo có thể diễn giải kết quả khác nhau.

Đo lường cũng cần ghi nhận độ trễ: một thay đổi thiết lập ban đầu có thể tác động ngay đến hoàn tất tác vụ nhưng cần thêm thời gian mới thấy được sử dụng lặp lại. Không nên kết luận về tác động dài hạn chỉ từ một đợt phát hành ngắn.

### 4.6. Trách nhiệm giải trình và nhịp phản hồi

Trao quyền không có nghĩa là nhóm đóng cửa làm việc rồi cuối quý mới báo cáo. Nhóm cần chia sẻ bài toán, lựa chọn, bằng chứng và rủi ro theo nhịp phù hợp. Lãnh đạo có quyền thách thức giả định và điều chỉnh chiến lược; nhóm có trách nhiệm giải thích quyết định.

Khác biệt với kiểm soát vi mô nằm ở đối tượng của cuộc trao đổi. Thảo luận hữu ích tập trung vào “bằng chứng nào khiến nhóm chọn hướng này?” thay vì “tại sao nút này không làm đúng ý người quản lý?”.

## 5. Product Manager làm gì trong từng mô hình?

### 5.1. Trong nhóm được trao quyền

PM tạo sự rõ ràng ở giao điểm giữa người dùng, mục tiêu kinh doanh và khả năng thực hiện của tổ chức. Công việc thường gồm:

1. **Làm rõ bài toán:** phân biệt triệu chứng với nguyên nhân; xác định ai bị ảnh hưởng, trong tình huống nào và vì sao vấn đề đáng giải quyết.
2. **Kết nối với chiến lược:** giải thích vì sao bài toán phù hợp với phân khúc, định vị và ưu tiên hiện tại; nêu rõ những việc chưa làm.
3. **Kiểm chứng giả thuyết cùng nhóm:** phối hợp với thiết kế, kỹ thuật và các bên liên quan để chọn điều cần học trước khi đầu tư lớn.
4. **Ưu tiên theo giá trị và rủi ro:** so sánh phương án dựa trên lợi ích kỳ vọng, mức độ tin cậy, chi phí, phụ thuộc và rủi ro; không coi điểm số là câu trả lời tự động.
5. **Lập lộ trình có thể điều chỉnh:** thể hiện mục tiêu, cơ hội, giả thuyết và mốc cần thiết; phân biệt cam kết chắc chắn với hướng đang khám phá.
6. **Chuẩn bị ra mắt và học sau ra mắt:** phối hợp thông điệp, hỗ trợ, vận hành, đo lường, triển khai theo phạm vi thích hợp rồi quyết định bước tiếp theo.

PM không phải người tự nghĩ tính năng rồi giao cho cả nhóm thực hiện. Nếu PM giữ độc quyền tiếp xúc người dùng, diễn giải dữ liệu và chọn giải pháp, nhóm có thể chỉ chuyển từ “làm theo sếp” sang “làm theo PM”. Quyền giải bài toán phải đi kèm sự tham gia thực chất của những người sẽ thiết kế, xây dựng và vận hành giải pháp.

### 5.2. Trong nhóm nhận yêu cầu triển khai

PM vẫn có thể nâng chất lượng quyết định mà không giả vờ mình có quyền chưa được giao:

- Hỏi yêu cầu nhằm phục vụ ai, giải quyết vấn đề nào và kết quả kỳ vọng là gì.
- Chỉ ra giả định chưa kiểm tra, chi phí cơ hội và rủi ro trước khi chốt phạm vi.
- Làm rõ tiêu chí chấp nhận, thứ tự ưu tiên và người phê duyệt thay đổi.
- Chia nhỏ phạm vi để có phản hồi sớm, nếu cam kết cho phép.
- Theo dõi việc sử dụng sau phát hành, không chỉ số hạng mục đã hoàn tất.
- Ghi nhận bằng chứng và đề xuất thay đổi với người sở hữu quyết định.

Nếu quyết định cuối cùng vẫn là triển khai, PM cần phân biệt giữa bất đồng về lựa chọn kinh doanh và vấn đề vượt giới hạn an toàn, pháp lý hoặc đạo đức. Bất đồng kinh doanh cần được ghi nhận và xử lý theo quyền hạn; rủi ro không thể chấp nhận cần được chuyển tới bên có trách nhiệm, không bị che giấu để đạt tiến độ.

## 6. Sản phẩm mẫu: có nên xây trình hướng dẫn thiết lập?

Toàn bộ dữ kiện và con số trong tình huống này là **giả định phục vụ học tập**, không phải kết quả thực tế hay mức chuẩn của ngành.

### 6.1. Cùng một tín hiệu ban đầu

Một sản phẩm quản lý bán hàng cho cửa hàng nhỏ nhận được phản ánh rằng nhiều tài khoản mới chưa đưa được danh mục sản phẩm lên hệ thống. Một bên liên quan đề nghị: “Hãy xây trình hướng dẫn thiết lập danh mục nhiều bước.”

Trong một nhóm chủ yếu nhận yêu cầu triển khai, PM có thể làm rõ nội dung từng bước, thiết kế luồng, thống nhất tiêu chí chấp nhận và lập lịch phát hành. Đây là công việc cần thiết nếu giải pháp đã được quyết định hợp lệ. Nhưng nếu không kiểm tra thêm, nhóm chưa biết trình hướng dẫn có giải đúng nguyên nhân hay không.

Nhóm được trao quyền sẽ bắt đầu bằng việc tách:

- **Tín hiệu:** nhiều tài khoản chưa có danh mục.
- **Vấn đề giả định:** việc thiết lập đang cản trở các cửa hàng đạt giá trị đầu tiên.
- **Giải pháp được đề xuất:** trình hướng dẫn nhiều bước.

Một tín hiệu có thể có nhiều nguyên nhân. Cửa hàng có thể chưa chuẩn bị dữ liệu, gặp lỗi nhập tệp, không hiểu lợi ích của việc nhập danh mục, chỉ đang khảo sát sản phẩm hoặc không thuộc phân khúc mục tiêu. Mỗi nguyên nhân gợi ý cách xử lý khác nhau.

### 6.2. Chuyển yêu cầu thành đề bài có thể kiểm chứng

Giả sử tổ chức thống nhất đề bài:

> Với cửa hàng nhỏ thuộc phân khúc mục tiêu, tăng tỷ lệ tài khoản mới hoàn tất một giao dịch thử hợp lệ trong bảy ngày đầu; không làm tăng đáng kể yêu cầu hỗ trợ và không làm giảm độ chính xác dữ liệu danh mục.

Các bên thống nhất thêm:

- “Tài khoản mới đủ điều kiện” được xác định bằng tiêu chí đăng ký và phân khúc đã ghi trước khi đo, không thay tiêu chí sau khi xem kết quả.
- “Giao dịch thử hợp lệ” yêu cầu dùng sản phẩm do cửa hàng xác nhận, lưu thành công và không chỉ là thao tác xem dữ liệu mẫu.
- Nhóm được điều chỉnh luồng thiết lập và thử nghiệm với một phạm vi cửa hàng đã duyệt; không được đổi giá hoặc thu thập thêm dữ liệu nhạy cảm.
- Đội hỗ trợ và kỹ thuật cùng xác định chỉ số bảo vệ, ngưỡng dừng và điều kiện mở rộng trước khi phát hành thử.

Đề bài này cho nhóm quyền tìm cách giải nhưng không bỏ đi định hướng hay trách nhiệm vận hành.

### 6.3. Khám phá trước khi đầu tư lớn

PM cùng nhóm kết hợp các nguồn bằng chứng:

1. Phân tích hành trình từ đăng ký đến thiết lập và giao dịch thử, kiểm tra sự kiện đo có phản ánh đúng hành vi không.
2. Đọc các phản ánh hỗ trợ liên quan và quan sát một số cửa hàng thực hiện tác vụ.
3. Phân biệt người chưa có nhu cầu thực với người có nhu cầu nhưng gặp trở ngại.
4. Kiểm tra những phương án nhỏ trước khi xây cả luồng mới.

Các phương án có thể gồm sửa lỗi nhập tệp, cải thiện thông báo lỗi, cho phép thêm một sản phẩm đầu tiên nhanh hơn, cung cấp mẫu dữ liệu hoặc tạo trình hướng dẫn. Không phương án nào được mặc định đúng chỉ vì dễ mô tả trên lộ trình.

Ví dụ, nếu trở ngại chủ yếu là không biết vì sao tệp nhập bị từ chối, một thông báo chỉ rõ dòng lỗi có thể đáng thử trước một trình hướng dẫn dài. Đây là giả thuyết để kiểm tra, không phải kết luận chỉ rút ra từ vài lời phàn nàn.

### 6.4. Cách dùng số liệu mà không nhầm tương quan với tác động

Giả sử dữ liệu nền của một nhóm tài khoản đủ điều kiện là:

| Chỉ số trong bảy ngày đầu | Dữ kiện giả định |
|---|---:|
| Tài khoản mới đủ điều kiện | 1.000 |
| Tài khoản hoàn tất ít nhất một giao dịch thử hợp lệ | 400 |
| Tỷ lệ hoàn tất giao dịch thử | 40% |

Nhóm đặt mục tiêu thử nghiệm hướng tới 50%. Từ 40% lên 50% là tăng **10 điểm phần trăm**, tương đương tăng **25% so với tỷ lệ nền**. Nếu quy mô vẫn là 1.000 tài khoản đủ điều kiện và mục tiêu đạt được, số tài khoản hoàn tất tương ứng là 500, tăng 100 tài khoản so với dữ kiện nền. Đây là phép quy đổi mục tiêu, không phải dự báo đã được chứng minh.

Một đợt phát hành sau đó đạt 50% chưa đủ để khẳng định giải pháp gây ra toàn bộ mức tăng. Nguồn người dùng, mùa vụ hoặc hoạt động hỗ trợ có thể đã thay đổi. Khi phù hợp và đủ điều kiện, nhóm có thể dùng thử nghiệm có nhóm đối chứng; nếu không, cần thiết kế cách so sánh hợp lý, nêu yếu tố gây nhiễu và giới hạn kết luận. Không đặt thời hạn kết thúc thử nghiệm chỉ dựa vào việc “đã đủ một tuần” nếu chưa có đủ quan sát cho câu hỏi cần trả lời.

Song song với tỷ lệ chính, nhóm xem yêu cầu hỗ trợ trên mỗi 100 tài khoản, lỗi dữ liệu, độ ổn định và dấu hiệu sử dụng tiếp. Thay đổi giúp người dùng bấm qua nhanh hơn nhưng tạo nhiều danh mục sai không phải một chiến thắng có thể công bố chỉ bằng tỷ lệ hoàn tất.

### 6.5. Lộ trình và ra mắt khác đi như thế nào?

Lộ trình không nhất thiết ghi “tháng này giao trình hướng dẫn”. Nó có thể ghi:

| Giai đoạn | Trọng tâm | Căn cứ để đi tiếp |
|---|---|---|
| Khám phá | Xác định trở ngại chính trên đường đến giao dịch thử | Có bằng chứng đủ rõ về nhóm người dùng, nguyên nhân và cơ hội |
| Thử nghiệm nhỏ | Kiểm tra giải pháp ưu tiên với phạm vi được duyệt | Kết quả có ích, rủi ro trong giới hạn, dữ liệu đo đủ tin cậy |
| Mở rộng | Triển khai rộng hơn, chuẩn bị hỗ trợ và truyền thông | Chất lượng ổn định và có kế hoạch xử lý nếu chỉ số xấu đi |
| Theo dõi | Kiểm tra duy trì sử dụng và chi phí vận hành | Có cơ sở tiếp tục, điều chỉnh hoặc dừng đầu tư |

Nếu có mốc kinh doanh bắt buộc, nhóm vẫn đưa mốc đó vào kế hoạch. Quyền lựa chọn thường nằm ở cách chia phạm vi, thứ tự học và giải pháp trong mốc, không phải quyền tự ý bỏ qua cam kết.

Sau ra mắt, báo cáo tốt không dừng ở “đã phát hành”. Nó trả lời: ai đã dùng, hành vi thay đổi ra sao, chỉ số bảo vệ thế nào, điều gì còn chưa chắc và quyết định tiếp theo là gì.

### 6.6. Đầu ra hoàn chỉnh: hợp đồng thử nghiệm và quy tắc quyết định

Tiếp tục **cùng tình huống giả định**: qua quan sát tác vụ và kiểm tra nhật ký đã được phép sử dụng, nhóm xác định việc không tìm được dòng lỗi nhập tệp là một trở ngại đáng kiểm chứng. Nhóm chọn thử thông báo lỗi theo dòng trước, không coi đây là kết luận rằng mọi cửa hàng đều cần phương án này. Bản sau là sản phẩm làm việc dùng để thống nhất với bên liên quan trước khi triển khai.

| Thành phần | Nội dung đã thống nhất cho ca học tập |
|---|---|
| Người dùng và vấn đề | Cửa hàng nhỏ thuộc phân khúc mục tiêu, đang thiết lập danh mục lần đầu, khó sửa tệp bị từ chối vì không xác định được dòng và trường dữ liệu sai. |
| Kết quả và nền đo | Tỷ lệ tài khoản đủ điều kiện hoàn tất ít nhất một giao dịch thử hợp lệ trong bảy ngày đầu. Nền lịch sử: 400/1.000 = 40%; hướng cải thiện mong muốn: 50%, không phải cam kết tác động đã chắc chắn. |
| Định nghĩa đo | Mẫu số gồm tài khoản mới thuộc phân khúc đã ghi nhận trước khi thử; mỗi tài khoản chỉ tính một lần. Tử số là tài khoản trong mẫu số có giao dịch thử dùng sản phẩm do cửa hàng xác nhận và lưu thành công trong bảy ngày đầu. Chỉ báo cáo cohort đã đủ cửa sổ bảy ngày; tách riêng cohort chưa đủ thời gian. |
| Phương án và giả thuyết | Nếu chỉ ra dòng, trường và cách sửa lỗi, cửa hàng có thể tự sửa tệp và đi đến giao dịch thử dễ hơn. Chưa xây trình hướng dẫn nhiều bước; giữ phương án đó trong danh sách có thể xem lại. |
| Phạm vi và nguồn lực | Dùng nhóm PM–Designer–kỹ sư hiện có, ưu tiên một thay đổi nhỏ trong luồng nhập tệp. Tối đa 100 tài khoản đủ điều kiện tham gia đợt thử vận hành; không tự mở rộng đối tượng hoặc tăng ngân sách. Đây không phải cỡ mẫu được chứng minh đủ để kết luận tác động. |
| Quyền quyết định | PM quyết định ưu tiên phương án trong phạm vi được giao sau khi nhóm cùng xem bằng chứng; Designer chịu trách nhiệm đánh giá khả năng sử dụng; kỹ sư phụ trách quyết định cách triển khai trong chuẩn chung và có quyền tắt thay đổi khi mất an toàn dữ liệu. PM báo cáo quyết định mở rộng cho người phụ trách sản phẩm phê duyệt. |
| Giới hạn | Không đổi giá, quyền truy cập hoặc hợp đồng; không thu thêm dữ liệu nhạy cảm. Mọi đề xuất vượt giới hạn phải xin bên có thẩm quyền trước khi làm. |
| Chỉ số bảo vệ | Nền hỗ trợ giả định: 4 tài khoản cần hỗ trợ liên quan thiết lập/100 tài khoản đủ điều kiện trong bảy ngày đầu. Trần thí điểm: 5/100; tỷ lệ tài khoản có dữ liệu danh mục bị lưu sai do thay đổi trong cùng cửa sổ không quá 2%. Mỗi tỷ lệ dùng cohort đã đủ cửa sổ và mẫu số tương ứng, kèm số đếm. Một sự cố lộ dữ liệu hoặc mất dữ liệu đã xác nhận là điều kiện dừng ngay, không chờ tỷ lệ. |
| Nhịp kiểm tra | Kỹ sư theo dõi sự cố và khả năng tắt thay đổi khi phát hành; PM cùng hỗ trợ rà số liệu hằng ngày. Chỉ đánh giá outcome của tài khoản đủ cửa sổ; không chờ đến cuối đợt nếu có sự cố nghiêm trọng. |
| Giới hạn kết luận | Đợt 100 tài khoản kiểm tra khả năng vận hành và hướng tín hiệu, không chứng minh hiệu quả so với nền lịch sử. Trước khi kết luận về tác động cần thống nhất thiết kế so sánh, cỡ mẫu và độ bất định với người phụ trách phân tích. |

**Quy tắc vận hành theo thứ tự ưu tiên:** áp dụng dòng đầu tiên phù hợp. Mỗi quyết định phải ghi người chịu trách nhiệm, căn cứ và thời điểm xem lại.

| Điều kiện | Quyết định | Người thực hiện và bước tiếp theo |
|---|---|---|
| Có sự cố lộ hoặc mất dữ liệu được xác nhận | Tắt thay đổi ngay, bảo toàn chứng cứ vận hành và xử lý sự cố theo quy trình | Kỹ sư phụ trách phối hợp bên bảo mật; PM thông báo người phụ trách sản phẩm. Không mở lại trước khi được xác nhận an toàn. |
| Không có sự cố trên nhưng vượt trần hỗ trợ hoặc lỗi dữ liệu | Dừng nhận thêm tài khoản và sửa nguyên nhân; không mở rộng dù outcome tăng | PM phối hợp kỹ thuật và hỗ trợ; đánh giá lại chỉ số bảo vệ trước đợt thử tiếp theo. |
| Không vượt trần nhưng dữ liệu sự kiện không tin cậy hoặc cohort chưa đủ cửa sổ | Chưa kết luận; khắc phục đo lường hoặc chờ đủ quan sát trong phạm vi đã duyệt | PM và người phụ trách dữ liệu kiểm tra tử số, mẫu số, thời gian; không tự đổi định nghĩa để làm đẹp kết quả. |
| Dữ liệu hợp lệ, đủ cửa sổ và an toàn nhưng chưa đủ bằng chứng tác động | Đề xuất phép kiểm chứng tiếp theo, không công bố thành công nhân quả | PM trình kế hoạch so sánh và nguồn lực cho người phụ trách sản phẩm; nếu hết phạm vi đã duyệt thì xin thêm trước khi thử tiếp. |
| Thiết kế so sánh đã thống nhất cho bằng chứng cải thiện đủ tin cậy, chỉ số bảo vệ đạt và hỗ trợ sẵn sàng | Đề xuất mở rộng từng phần kèm khả năng quay lui | Người phụ trách sản phẩm phê duyệt mở rộng; nhóm tiếp tục theo dõi sử dụng và chi phí vận hành. |

**Tiêu chí chấp nhận cho thay đổi nhỏ đã chọn:**

1. **Given** cửa hàng trong đợt thử gửi tệp có trường bắt buộc bị trống, **When** hệ thống kiểm tra tệp, **Then** hiển thị đúng dòng, tên trường và hướng sửa; không ghi âm thầm dòng sai thành dữ liệu hợp lệ.
2. **Given** cửa hàng sửa tệp và tệp hợp lệ, **When** nhập lại, **Then** hệ thống lưu danh mục thành công, xác nhận kết quả và cho phép tiếp tục giao dịch thử; lần nhập lại không tạo bản ghi trùng do lặp yêu cầu.
3. **Given** phát hiện lỗi đo sự kiện hoặc sự cố dữ liệu, **When** nhóm rà soát, **Then** áp dụng bảng quyết định, đánh dấu báo cáo chưa đủ tin cậy nếu cần và không gắn nhãn “đã đạt outcome” chỉ vì giao diện đã phát hành.

### 6.7. Đọc kết quả và xử lý ngoại lệ

Giả sử 100 tài khoản trong đợt thử đều đã đủ cửa sổ quan sát, 52 tài khoản có giao dịch thử hợp lệ, 6 tài khoản cần hỗ trợ liên quan thiết lập và 1 tài khoản có lỗi dữ liệu thuộc định nghĩa trên. Kết quả quan sát là **52% hoàn tất, 6/100 cần hỗ trợ và 1% lỗi dữ liệu**. So với 40% lịch sử, tỷ lệ hoàn tất cao hơn 12 điểm phần trăm, nhưng chưa thể gán mức tăng đó cho giải pháp.

Quan trọng hơn, 6/100 vượt trần 5/100 nên nhóm **dừng nhận thêm tài khoản, chưa mở rộng**, tìm nguyên nhân hỗ trợ tăng và sửa trước khi xin thử tiếp. Báo cáo ghi cả tín hiệu tích cực, trần bị vi phạm và giới hạn so sánh. Quyền được trao là quyền điều chỉnh phương án có căn cứ, không phải quyền bỏ trần để công bố thành công.

**Trường hợp biên:** nếu chỉ 70 trong 100 tài khoản đủ bảy ngày, không lấy tử số của 70 chia cho 100 hoặc coi 30 tài khoản còn lại là thất bại. Báo cáo riêng cohort trưởng thành 70 tài khoản với tử số tương ứng; chờ phần còn lại theo quy tắc đã ghi. Nếu sự cố lộ dữ liệu xảy ra ngay từ đầu, áp dụng nhánh dừng ngay dù mẫu còn rất nhỏ và outcome chưa tính được.

### 6.8. Vì sao thiết kế hợp đồng như vậy?

- **Giao outcome nhưng không khóa phương án:** Nhóm có thể chọn sửa thông báo trước trình hướng dẫn vì kiểm chứng giả thuyết với đầu tư nhỏ hơn; nếu bằng chứng mới phủ định giả thuyết thì có quyền đổi trong giới hạn.
- **Tách quyền theo loại quyết định:** Chuyên môn thiết kế, triển khai, ưu tiên và mở rộng có chủ trách nhiệm rõ, tránh biến “trao quyền cho nhóm” thành PM tự quyết mọi thứ hoặc không ai nhận quyết định cuối cùng.
- **Gắn kết quả với chỉ số bảo vệ và cửa sổ đo:** Tỷ lệ cao hơn không che được gánh nặng hỗ trợ hoặc dữ liệu sai; định nghĩa cohort ngăn việc thay mẫu số sau khi nhìn kết quả.
- **Tách kiểm tra vận hành khỏi chứng minh tác động:** Đợt nhỏ giúp phát hiện rủi ro sớm, nhưng mở rộng đầu tư vẫn cần bằng chứng phù hợp với quyết định, không dựa riêng vào một tỷ lệ trước–sau.

## 7. Phối hợp với bên liên quan mà không biến nhóm thành nơi nhận lệnh

Khách hàng, bán hàng, vận hành, hỗ trợ và lãnh đạo đều có thông tin mà nhóm sản phẩm không tự có. Nhóm được trao quyền không loại bỏ các bên đó; nhóm thay cách sử dụng thông tin và phân định quyền quyết định.

### Tách nhu cầu khỏi phương án được yêu cầu

Khi nhận đề nghị “cần có tính năng X”, PM có thể trao đổi theo trình tự:

1. Người dùng nào đang gặp khó khăn, ở tình huống nào?
2. Họ đang làm cách nào và hậu quả của khó khăn là gì?
3. Có bằng chứng nào cho thấy vấn đề phổ biến hoặc có giá trị kinh doanh đáng kể?
4. Vì sao X được cho là phù hợp? Có cam kết hay ràng buộc nào đã tồn tại?
5. Dấu hiệu nào cho biết vấn đề đã được giải quyết?

Đây không phải kỹ thuật né yêu cầu. Mục đích là bảo toàn thông tin quan trọng nhưng không vội coi một đề xuất là đáp án duy nhất.

### Minh bạch quyết định và phần chưa chắc

PM nên ghi ngắn gọn bài toán, lựa chọn, bằng chứng, đánh đổi, người quyết định và điều kiện xem xét lại. Với một yêu cầu chưa được ưu tiên, phản hồi hữu ích là lý do so sánh cùng thời điểm có thể xem lại, thay vì chỉ nói “không nằm trong lộ trình”.

Khi bất đồng, phân biệt:

- **Khác dữ kiện:** cần kiểm tra nguồn hoặc thu thập bằng chứng.
- **Khác giả định:** cần một phép kiểm chứng có thể làm thay đổi quyết định.
- **Khác ưu tiên chiến lược:** cần người có quyền ở cấp tương ứng quyết định.
- **Khác trách nhiệm pháp lý, an toàn hoặc vận hành:** cần bên chuyên trách đánh giá trong phạm vi của họ.

Không thể dùng một cuộc phỏng vấn người dùng để tự giải quyết xung đột về hợp đồng; cũng không nên để cấp bậc thay thế hoàn toàn bằng chứng về hành vi người dùng.

## 8. Khi nào nhóm triển khai là lựa chọn hợp lý?

Không phải mọi việc đều cần mở lại câu hỏi “có nên xây không?”. Mô hình nhận phạm vi triển khai có thể phù hợp khi:

- Một thay đổi bắt buộc đã được xác minh bởi bộ phận có trách nhiệm và hạn hoàn tất không thể tùy ý thay đổi.
- Giải pháp đã được lựa chọn qua một quy trình khám phá trước đó; trọng tâm hiện tại là thực thi nhất quán, an toàn.
- Một hạng mục kỹ thuật hoặc hạ tầng dùng chung có yêu cầu rõ, phụ thuộc lớn và cần điều phối tập trung.
- Tổ chức đang xử lý sự cố hoặc cần khôi phục dịch vụ theo một đầu mối chỉ huy rõ ràng.

Ngay trong các trường hợp này vẫn có quyền lựa chọn ở một số tầng: cách triển khai, chia nhỏ, kiểm thử, giảm rủi ro hoặc truyền thông thay đổi. Tổ chức cần gọi đúng phần nào đã chốt và phần nào còn mở.

Nhóm được trao quyền phù hợp hơn khi bài toán quan trọng nhưng giải pháp chưa chắc chắn, có nhiều lựa chọn khả thi và tổ chức có thể tạo vòng phản hồi để học. Tuy vậy, mức độ quyền nên tương xứng với rủi ro và năng lực. Quyết định thay đổi một chi tiết giao diện có thể được giao rộng hơn quyết định thay đổi chính sách dữ liệu hay mô hình thu phí.

Một sản phẩm cũng có thể vận hành kết hợp: nhóm khám phá giải một bài toán, nhóm nền tảng cung cấp năng lực dùng chung và một nhóm triển khai xử lý phạm vi đã chốt. Điều cần tránh là giao outcome cho một nhóm nhưng giữ mọi quyền liên quan ở nơi khác mà không thừa nhận sự lệ thuộc.

## 9. Chuyển dần sang trao quyền thực chất

Chuyển đổi không bắt đầu bằng đổi tên đội hay bỏ hết ngày giao. Một cách làm thận trọng là chọn một bài toán có ranh giới rõ và thí điểm cơ chế mới.

### Bước 1: Chẩn đoán quyền hiện tại

Chọn một quyết định gần đây và truy lại: ai chọn vấn đề, ai chọn giải pháp, ai kiểm soát nguồn lực, ai chấp nhận đánh đổi, ai có thể dừng? Dùng quyết định thật thay vì chỉ đọc sơ đồ tổ chức.

### Bước 2: Chọn phạm vi thí điểm

Ưu tiên một bài toán đủ quan trọng để có ý nghĩa, đủ hẹp để nhóm có thể tác động và có cách thu phản hồi trong thời gian phù hợp. Không nhất thiết chọn bài toán dễ nhất, nhưng tránh giao một mục tiêu phụ thuộc gần như hoàn toàn vào nhiều bộ phận chưa tham gia.

### Bước 3: Thống nhất hợp đồng làm việc

Ghi rõ nhóm người dùng, outcome, phạm vi quyết định, nguồn lực, ràng buộc, phụ thuộc, cách đo và nhịp trao đổi. Nêu những hạng mục bắt buộc phải làm, để phần công suất thực sự dành cho khám phá và thay đổi không bị hiểu nhầm.

### Bước 4: Thay cách lập kế hoạch và đánh giá

Giữ lại thông tin tiến độ cần cho phối hợp, đồng thời thêm câu hỏi về giả thuyết, bằng chứng và kết quả. Nếu mọi cuộc đánh giá vẫn chỉ thưởng cho số tính năng giao, nhóm khó ưu tiên việc dừng một tính năng không có giá trị.

Một quyết định dừng có căn cứ có thể là kết quả tốt của quá trình học, nhưng không phải mọi lần thất bại đều được hợp lý hóa thành “đã học”. Nhóm cần chỉ rõ điều đã kiểm chứng, chi phí bỏ ra, quyết định nào được cải thiện và cách tránh lặp lại sai lầm có thể phòng ngừa.

### Bước 5: Mở rộng theo năng lực đã chứng minh

Rà lại kết quả thí điểm cùng cách ra quyết định. Nhóm có dùng dữ liệu đúng không, phối hợp tốt không, phát hiện rủi ro sớm không? Có giới hạn tổ chức nào đang cản trở? Điều chỉnh cơ chế trước khi mở rộng. Không hứa rằng chỉ cần trao quyền là tốc độ hay doanh thu sẽ tự tăng.

## Lỗi thường gặp và cách sửa

| Hiểu nhầm hoặc biểu hiện | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Giao mục tiêu nhưng vẫn áp sẵn toàn bộ tính năng | Nhóm chịu trách nhiệm outcome mà không có quyền lựa chọn cách tác động | Sai: “Tự tăng kích hoạt nhưng phải làm đúng sáu bước”. Đúng: ghi phần nào bắt buộc và phần nào được đổi; nếu toàn bộ giải pháp đã chốt thì đánh giá nhóm theo trách nhiệm triển khai tương ứng. |
| PM được tự quyết nên không cần tham khảo nhóm | Mất góc nhìn chuyên môn và tạo nút thắt quyết định mới | Trước khi chọn phương án, PM cùng Designer và kỹ sư rà giá trị, khả năng sử dụng, khả thi và rủi ro; ghi người quyết định cuối theo từng loại việc. |
| Không có chiến lược nhưng yêu cầu nhóm tự tìm việc | Nhóm khó biết cơ hội nào đáng ưu tiên | Thay “hãy làm gì đó để tăng trưởng” bằng phân khúc ưu tiên, lời hứa giá trị, kết quả cần cải thiện và giới hạn đầu tư; làm rõ với người phụ trách trước khi chọn vấn đề. |
| Chỉ số tăng bằng cách làm người dùng khó từ chối | Có thể tối ưu ngắn hạn bằng tổn hại niềm tin | Bỏ cách ép người dùng đi tiếp; thống nhất chỉ số bảo vệ và nhánh dừng trước thử nghiệm, đọc cả phản ánh và tỷ lệ lỗi thay vì chỉ công bố tỷ lệ hoàn tất. |
| Cứ thử nghiệm liên tục là tốt | Có thể tạo hoạt động nhiều nhưng ít học hoặc bỏ qua rủi ro | Với mỗi thử nghiệm ghi giả thuyết, bằng chứng nào sẽ đổi quyết định và quyền cho phép; không chọn biến thể chỉ vì dễ làm hoặc dừng đo khi vừa thấy kết quả đẹp. |
| Có quyền là không cần ngày giao | Không đáp ứng nhu cầu phối hợp, cam kết và ra mắt | Gắn nhãn từng mốc là cam kết bắt buộc, dự báo hay hướng khám phá; nếu cần đổi cam kết thì xin đúng người phê duyệt, không âm thầm bỏ mốc. |
| Một thử nghiệm không thành công là lỗi của nhóm | Khuyến khích che dữ liệu hoặc chỉ chọn việc an toàn | Rà giả thuyết, thiết kế kiểm chứng, chất lượng triển khai và phản ứng riêng; ghi điều đã học cùng quyết định dừng/đổi, vẫn xử lý lỗi có thể phòng ngừa thay vì hợp lý hóa mọi thất bại. |
| Bên liên quan chỉ được biết khi ra mắt | Dễ bỏ sót ràng buộc và mất cơ hội phối hợp | Chia sẻ đề bài, lựa chọn và rủi ro trước thử; thống nhất nhịp phản hồi, đầu mối hỗ trợ và các quyết định cần phê duyệt trước khi công bố. |

## Bài thực hành

Các bài sau là bốn tình huống giả định độc lập; không cộng dồn dữ liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1 — Nhận diện quyền và trách nhiệm

Một nhóm sản phẩm đặt lịch có PM, Designer và kỹ sư. Giám đốc đã chốt sáu màn hình, quy định không được đổi hoặc bỏ màn hình ngay cả khi nghiên cứu cho thấy không cần; nhóm được chọn giải pháp kỹ thuật và phải ra mắt đúng hạn. Báo cáo hiện chỉ đếm số màn hình đã giao.

**Yêu cầu đầu ra:** Viết chẩn đoán 3–5 câu về mô hình đang vận hành, chỉ ra một quyền nhóm có và một quyền nhóm không có. Đề xuất một chỉ số outcome cần bổ sung và ghi điều chưa được phép kết luận từ chỉ số đó. Không giả định có đủ bằng chứng để hủy sáu màn hình.

### Bài 2 — Xử lý ranh giới quyền quyết định

Nhóm ứng dụng quản lý chi tiêu được quyền thay nội dung hướng dẫn và bố cục luồng nhập khoản chi bằng dữ liệu sẵn có. Nhóm không được đổi giá, quyền truy cập dữ liệu hoặc điều khoản dịch vụ. Ba đề xuất là: **A** rút gọn lời hướng dẫn; **B** thu thêm dữ liệu tài khoản ngân hàng để gợi ý; **C** tự động thu phí người dùng sau thử nghiệm, khác điều khoản hiện tại.

**Yêu cầu đầu ra:** Lập bảng A/B/C với quyền tự quyết hay cần phê duyệt, căn cứ ranh giới, hành động tiếp theo và bên cần tham gia theo vai trò. Nêu một phương án học tiếp vẫn nằm trong quyền đã giao khi B và C chưa được phê duyệt.

### Bài 3 — Đánh giá kết quả có điều kiện dừng

Nhóm sản phẩm đào tạo có quyền thử nhắc học với tối đa 200 học viên. Cả 200 đã đủ cửa sổ bảy ngày; 120 hoàn tất một bài học. Nền lịch sử là 50% và chưa có nhóm đối chứng. Trần bảo vệ đã thống nhất: không quá 3% học viên phản ánh nhắc học gây phiền; có 10 học viên khác nhau trong mẫu thử phản ánh như vậy. Nhóm không được tự nới trần.

**Yêu cầu đầu ra:** Tính tỷ lệ hoàn tất, chênh lệch điểm phần trăm so với nền và tỷ lệ phản ánh. Viết quyết định dừng/tiếp tục/mở rộng kèm hai bước tiếp theo, một giới hạn kết luận và người cần phê duyệt nếu muốn đổi phạm vi.

### Bài 4 — Thiết kế tổng hợp đề bài và hợp đồng làm việc

Một sản phẩm quản lý công việc cho các nhóm nhỏ nhận yêu cầu: “Trong tháng tới phải có màn hình bảng điều khiển với mười biểu đồ.” Bên đề nghị nói rằng người quản lý hiện mất nhiều thời gian chuẩn bị cuộc họp tuần. Chưa có dữ liệu xác nhận họ cần mười biểu đồ, và đội sản phẩm chưa gặp những người quản lý đó.

Giả sử đây là một đề xuất nội bộ, chưa có hợp đồng hoặc thông báo ra ngoài về phạm vi. Nhóm có một PM, một Designer và các kỹ sư; có thể tiếp cận người dùng sau khi thống nhất lịch và có dữ liệu sử dụng cơ bản. Các ví dụ ở phần này độc lập với tình huống cửa hàng phía trên.

**Yêu cầu đầu ra:** Một đề bài outcome và bản đề xuất làm việc ngắn, bao gồm đủ sáu nội dung:

1. Chỉ ra đâu là tín hiệu vấn đề và đâu là giải pháp được đề xuất.
2. Viết lại đề bài theo hướng giao outcome, không mặc định loại bỏ bảng điều khiển.
3. Liệt kê ít nhất ba điều cần làm rõ trước khi chọn giải pháp.
4. Đề xuất hai phương án khác nhau để kiểm tra, cùng một chỉ số kết quả và một chỉ số bảo vệ.
5. Nêu nhóm được tự quyết điều gì, và thay đổi nào cần người khác phê duyệt.
6. Nếu tổ chức vẫn quyết định giao đủ mười biểu đồ trong tháng, PM cần làm gì để thực thi có trách nhiệm?

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Đây chủ yếu là nhóm nhận yêu cầu triển khai, dù đầy đủ chức danh. Nhóm có quyền chọn cách xây kỹ thuật nhưng không có quyền bỏ hoặc thay giải pháp đã chốt, nên không thể gọi là được giao quyền giải bài toán chỉ từ tên đội. Có thể bổ sung tỷ lệ người dùng đủ điều kiện hoàn tất một lượt đặt lịch hợp lệ trong cửa sổ đã định trước; cần ghi dữ liệu nền và chỉ số bảo vệ tương ứng. Chỉ số giúp đánh giá giá trị sau ra mắt nhưng tự nó không chứng minh sáu màn hình gây ra cải thiện hoặc cho nhóm quyền hủy cam kết.

**Bài 2.** Một bảng trả lời hợp lý:

| Đề xuất | Phân loại và căn cứ | Hành động tiếp theo |
|---|---|---|
| A | Trong quyền vì chỉ đổi nội dung bằng dữ liệu sẵn có | PM, Designer và kỹ sư kiểm tra khả năng sử dụng, đo lỗi nhập khoản chi trong phạm vi hiện có rồi triển khai theo cơ chế đã giao. |
| B | Cần phê duyệt vì mở rộng dữ liệu thu thập và quyền truy cập | Chưa thu dữ liệu; nêu mục đích, lợi ích, rủi ro và đề nghị người phụ trách sản phẩm phối hợp bên quyền riêng tư, bảo mật xem xét. Việc được phép thiết kế giao diện không cấp quyền thu thêm dữ liệu. |
| C | Cần phê duyệt vì đổi giá và điều khoản | Không tự thu phí; trình người có quyền về chính sách giá và điều khoản cùng pháp chế xem xét, không coi đây là thử nghiệm giao diện thông thường. |

Trong lúc chờ, nhóm có thể kiểm tra mẫu thử rút gọn hướng dẫn A bằng dữ liệu hiện có và trong quyền tiếp cận đã được cấp. Cách này vẫn học được về trở ngại nhập khoản chi mà không vượt ranh giới B/C; nếu cần quyền tiếp cận mới thì phải xin trước.

**Bài 3.** Hoàn tất = 120/200 = **60%**, cao hơn nền **10 điểm phần trăm**. Phản ánh = 10/200 = **5%**, vượt trần 3%, nên **dừng nhận thêm người vào thử nghiệm, chưa mở rộng** dù tỷ lệ hoàn tất cao. Bước tiếp theo: xác định nội dung, tần suất hoặc thời điểm gây phiền và thử sửa trong phạm vi được duyệt; rà lại đo lường cùng kế hoạch so sánh trước lần kiểm chứng sau. Chưa có đối chứng nên không thể quy toàn bộ mức tăng cho nhắc học. Nếu muốn thêm học viên, nới trần hoặc đổi giới hạn đã giao, cần người phụ trách sản phẩm có thẩm quyền phê duyệt trước, không xin hợp thức hóa sau.

**Bài 4.** Một đáp án hợp lý có thể bao gồm các ý sau, nhưng cách diễn đạt không cần giống hệt:

- Tín hiệu vấn đề là công sức chuẩn bị cuộc họp; mười biểu đồ là phương án chưa được kiểm chứng.
- Đề bài có thể là: “Giúp người quản lý của các nhóm nhỏ nắm được tình trạng công việc và chuẩn bị cuộc họp tuần với ít công sức hơn, không làm giảm độ chính xác của thông tin.” Cần xác định dữ liệu nền và mức cải thiện mục tiêu trước khi dùng để đánh giá.
- Cần biết họ chuẩn bị thông tin gì, mất thời gian ở đâu, quyết định nào cần đưa ra trong cuộc họp, dữ liệu hiện có đáng tin không và vì sao tháng tới là mốc quan trọng.
- Hai hướng có thể là một bản tóm tắt trạng thái tập trung vào quyết định, và một bộ lọc giúp tạo danh sách công việc cần chú ý. Bảng điều khiển cũng có thể là một hướng nếu bằng chứng ủng hộ.
- Chỉ số kết quả có thể là thời gian chuẩn bị một cuộc họp với tập nhiệm vụ được xác định trước. Chỉ số bảo vệ có thể là tỷ lệ bỏ sót vấn đề quan trọng hoặc sai thông tin trong phần chuẩn bị. Không chỉ đo thời gian xem màn hình.
- Nhóm có thể tự quyết thiết kế mẫu thử trong giới hạn dữ liệu và chi phí. Việc mở rộng quyền truy cập dữ liệu nhạy cảm hoặc thay cam kết khách hàng cần bên có trách nhiệm phê duyệt.
- Nếu giải pháp đã chốt, PM làm rõ phạm vi, tiêu chí chấp nhận, nguồn lực, rủi ro và quyền thay đổi; vẫn đề nghị kiểm tra nhanh với người dùng, chuẩn bị đo sau ra mắt và báo cáo giới hạn bằng chứng. Không âm thầm đổi cam kết, cũng không mô tả giá trị là đã được chứng minh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có đủ PM, Designer và kỹ sư vẫn chưa chứng minh nhóm được trao quyền?
2. Một nhóm được giao outcome có phải chịu trách nhiệm bảo đảm con số bất chấp mọi yếu tố bên ngoài không? Vì sao?
3. Quyền tự chủ của nhóm khác gì quyền PM tự quyết mọi vấn đề?
4. Khi nào nhận một giải pháp đã chốt để triển khai là lựa chọn hợp lý thay vì dấu hiệu cần “chuyển đổi” ngay?
5. Điều gì xảy ra nếu nhóm được phép khám phá nhưng các kỳ đánh giá chỉ thưởng theo số tính năng giao?
6. Vì sao một quyết định dừng có căn cứ có thể là kết quả tốt nhưng không phải mọi thử nghiệm thất bại đều được coi là thành công?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Chức danh không xác định quyền.** Cần xem ai chọn giải pháp, ai được đổi hoặc dừng hướng khi có bằng chứng và giới hạn đó được thực hiện thật không. Một đội đầy đủ vai trò vẫn có thể chỉ thực thi phạm vi do nơi khác quyết định.
2. **Không.** Nhóm phải nêu giả định, kiểm soát chất lượng quyết định, đo trung thực và điều chỉnh trong quyền được giao. Giá, tiếp thị và thị trường có thể cùng ảnh hưởng outcome, nên trách nhiệm cần tương xứng khả năng tác động và phụ thuộc.
3. **Quyền thuộc cơ chế làm việc của nhóm, không mặc nhiên tập trung ở PM.** Người có chuyên môn cùng tham gia kiểm chứng và có quyền theo loại quyết định; PM tự quyết mọi thứ có thể chỉ thay một người ra lệnh bằng người khác.
4. **Khi giải pháp đã được chọn hợp lệ hoặc có việc bắt buộc, sự cố cần xử lý theo đầu mối rõ.** Khi đó tối ưu cách xây, kiểm thử, phối hợp và giảm rủi ro là phù hợp; vẫn ghi quyền thay đổi còn lại và đo kết quả sau triển khai.
5. **Động lực kéo nhóm trở lại sản xuất đầu ra.** Nhóm có thể né quyết định dừng hoặc khám phá khó vì không được ghi nhận. Cần đánh giá cả chất lượng bằng chứng, kết quả người dùng và phản ứng trước rủi ro, đồng thời giữ chuẩn tiến độ đã cam kết.
6. **Dừng đúng có thể tránh đầu tư lớn vào hướng sai.** Giá trị nằm ở việc bằng chứng cải thiện quyết định với chi phí hợp lý. Một thử nghiệm đo sai, vượt quyền hoặc lặp lại lỗi có thể phòng ngừa vẫn cần khắc phục, không được gọi chung là “đã học” để né trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nhóm đang nhận bài toán hay giải pháp đã chốt; phần được thay đổi và phần bắt buộc không mâu thuẫn nhau.
- [ ] Đề bài xác định người dùng mục tiêu, hoàn cảnh và vấn đề thay vì chỉ liệt kê tính năng.
- [ ] Phân biệt output, outcome và tác động kinh doanh; không dùng số tính năng làm bằng chứng duy nhất về giá trị.
- [ ] Có giả thuyết cần kiểm chứng cùng phương án thay thế, bằng chứng sẽ làm đổi quyết định và giới hạn suy luận.
- [ ] Hợp đồng làm việc ghi người quyết định, bên tham gia và đường xin phê duyệt cho việc vượt quyền.
- [ ] Chỉ số chính có tử số, mẫu số, dữ liệu nền và cửa sổ quan sát cố định trước khi xem kết quả.
- [ ] Chỉ số bảo vệ có điều kiện dừng cụ thể, bao gồm xử lý sự cố nghiêm trọng không phụ thuộc cỡ mẫu.
- [ ] Có cách xử lý cohort chưa đủ thời gian hoặc dữ liệu đo sai; không âm thầm đổi mẫu số hay bỏ nhóm kết quả xấu.
- [ ] Phạm vi ra mắt, mốc bắt buộc, đầu mối hỗ trợ và cách quay lui đã được thống nhất với bên liên quan.
- [ ] Báo cáo sau ra mắt ghi kết quả, phần chưa chắc, quyết định tiếp theo và người chịu trách nhiệm; không gán nhân quả từ so sánh trước–sau đơn thuần.

## 10. Điều cần giữ lại

Nhóm nhận yêu cầu triển khai tối ưu việc **xây đúng một giải pháp đã chọn**. Nhóm được trao quyền nhận thêm trách nhiệm **chọn và điều chỉnh giải pháp để giải đúng bài toán**. Hai cách vận hành có thể cùng tồn tại và đều cần chất lượng thực thi.

Trao quyền thực chất cần định hướng rõ, quyền quyết định thật, năng lực, dữ liệu, ràng buộc và trách nhiệm giải trình tương xứng. Với PM, chuyển biến quan trọng nhất là từ quản lý danh sách tính năng sang dẫn dắt một quá trình ra quyết định dựa trên vấn đề, giá trị, bằng chứng và kết quả sau ra mắt.

## Tài liệu tham khảo

- [Silicon Valley Product Group — tài liệu về Product Teams và EMPOWERED](https://www.svpg.com/): Tra cứu cách tác giả chuyên ngành phân biệt nhóm giải bài toán được trao quyền với nhóm triển khai danh sách tính năng, cùng vai trò lãnh đạo trong việc tạo điều kiện cho nhóm.
- [Scrum Guides — The Scrum Guide, Ken Schwaber và Jeff Sutherland](https://scrumguides.org/): Đọc các mục Scrum Team, Product Owner và Product Goal để đối chiếu tự quản, trách nhiệm và mục tiêu. Scrum là một khuôn khổ làm việc, không tự bảo đảm tổ chức đã trao quyền sản phẩm thực chất.
- [GOV.UK Service Manual](https://www.gov.uk/service-manual): Tra cứu hướng dẫn về nhóm đa chuyên môn, hiểu nhu cầu người dùng và đo thành công của dịch vụ; dùng để đối chiếu điều kiện phối hợp và bằng chứng cần có trước khi mở rộng thay đổi.
