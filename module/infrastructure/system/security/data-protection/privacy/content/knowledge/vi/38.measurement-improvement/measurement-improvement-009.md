# Đo lường chất lượng lựa chọn của người dùng

## 1. Vì sao tỷ lệ đồng ý chưa nói lên chất lượng lựa chọn?

Một hệ thống có thể ghi nhận nhiều người bật cá nhân hóa, chia sẻ dữ liệu hoặc nhận thông báo, trong khi họ không hiểu dữ liệu nào được dùng, không nhận ra nút từ chối hoặc không tìm được cách đổi ý. Vì vậy, tỷ lệ chấp nhận cao chỉ mô tả một hành vi trên giao diện; nó không đủ chứng minh rằng lựa chọn có hiểu biết, tự nguyện và được hệ thống tôn trọng.

Trong bảo vệ quyền riêng tư, **chất lượng lựa chọn** là mức độ người dùng có thể hiểu các phương án có ý nghĩa đối với họ, quyết định theo mong muốn của mình và làm cho quyết định đó có hiệu lực trong thực tế. Cần đánh giá cả trải nghiệm ra quyết định lẫn cách dữ liệu được xử lý sau quyết định, từ thu thập, sử dụng, chia sẻ, lưu giữ đến xóa khi thích hợp.

Ví dụ, một nền tảng học tập có thể cung cấp ba hoạt động riêng biệt:

- Dùng lịch sử học để gợi ý bài phù hợp.
- Dùng bài làm để cải thiện một tính năng tùy chọn.
- Chia sẻ thông tin liên hệ với đối tác tổ chức sự kiện.

Chỉ số “80% người dùng bấm tiếp tục” không cho biết họ đã chọn hoạt động nào, có biết về đối tác hay không hoặc có thể tiếp tục học khi từ chối chia sẻ hay không. Đo lường tốt phải làm rõ các câu hỏi đó.

Không phải mọi hoạt động xử lý dữ liệu đều được triển khai bằng sự đồng ý. Bài học này tập trung vào chất lượng những lựa chọn mà sản phẩm thực sự cung cấp, như bật tính năng tùy chọn, chọn phạm vi chia sẻ hoặc đổi thiết lập. Tính hợp lệ của cơ sở xử lý và yêu cầu pháp lý cần được xem xét riêng theo bối cảnh áp dụng; một điểm trải nghiệm tốt không tự chứng minh tính hợp lệ pháp lý.

Sau bài học, người học có thể:

1. Phân biệt kết quả lựa chọn với chất lượng quá trình lựa chọn.
2. Thiết kế bộ chỉ số về khả năng hiểu, tính tự nguyện, khả năng thao tác và hiệu lực thực thi.
3. Thu thập bằng chứng với lượng dữ liệu tối thiểu.
4. Đánh giá thay đổi giao diện mà không tối ưu theo hướng gây sức ép.
5. Chuyển kết quả đo thành hành động cải tiến có thể kiểm chứng.

## 2. Xác định lựa chọn đang được đo

Trước khi chọn chỉ số, cần mô tả một **đơn vị lựa chọn** cụ thể. Không đo toàn bộ “quyền riêng tư của sản phẩm” bằng một câu hỏi chung chung.

Một đơn vị lựa chọn cần xác định:

| Thành phần | Câu hỏi cần trả lời | Ví dụ trên nền tảng học tập |
|---|---|---|
| Mục đích | Dữ liệu được dùng để làm gì? | Gợi ý bài học theo lịch sử học |
| Phạm vi dữ liệu | Những loại dữ liệu nào tham gia? | Bài đã xem và kết quả luyện tập |
| Đối tượng chịu tác động | Ai ra quyết định, ai có thể bị ảnh hưởng? | Người học đang sử dụng tài khoản |
| Phương án | Người dùng thực sự được chọn gì? | Bật hoặc tắt gợi ý dựa trên lịch sử |
| Hệ quả | Mỗi phương án làm thay đổi trải nghiệm thế nào? | Khi tắt, hiển thị danh mục chung |
| Thời điểm | Khi nào lựa chọn xuất hiện và có thể thay đổi? | Khi giới thiệu tính năng và trong phần cài đặt |
| Đích thực thi | Thành phần nào phải nhận quyết định? | Dịch vụ gợi ý, bộ xử lý sự kiện và hệ thống phân tích liên quan |

Nếu nút có nhãn “Cải thiện trải nghiệm”, nhưng phía sau gộp nhiều mục đích không rõ ràng, vấn đề đầu tiên là thiết kế lựa chọn. Đo tốc độ bấm hoặc mức hài lòng không sửa được sự mơ hồ đó.

Cũng cần phân biệt quyền quyết định của từng vai trò. Trong sản phẩm trường học hoặc doanh nghiệp, một thiết lập do quản trị viên cấu hình không đồng nghĩa người học trực tiếp có quyền chọn. Nghiên cứu phải nói rõ ai có thể thay đổi điều gì; không tính một lựa chọn không khả dụng là người dùng “không muốn dùng quyền”.

## 3. Sáu chiều của chất lượng lựa chọn

### 3.1. Nhận biết

Người dùng có nhận ra đang có quyết định liên quan đến dữ liệu cá nhân không? Họ có thấy các phương án và biết có thể tìm lại chúng không?

Dấu hiệu cần quan sát:

- Có tìm được phương án từ chối hoặc cài đặt chi tiết không?
- Có phân biệt thông báo mang tính thông tin với yêu cầu ra quyết định không?
- Có biết lựa chọn đã được lưu hay chưa?

Một thông báo đã được tải lên màn hình chưa chắc đã được nhìn thấy, đọc hoặc hiểu. Dữ liệu sự kiện chỉ xác nhận điều kỹ thuật thực sự quan sát được.

### 3.2. Hiểu biết

Người dùng có thể diễn giải đúng mục đích, dữ liệu, bên nhận và hệ quả của quyết định hay không?

Cách kiểm tra hữu ích là yêu cầu diễn đạt lại bằng lời của họ:

> “Nếu bạn bật tùy chọn này, nền tảng sẽ dùng những thông tin nào và để làm gì?”

Cần đánh giá nội dung hiểu, không đánh giá khả năng nhắc lại thuật ngữ. Câu “Tôi đã đọc và hiểu” tự khai báo yếu hơn bằng chứng người dùng giải thích đúng một tình huống cụ thể.

### 3.3. Tự nguyện và cân bằng

Người dùng có thể chọn phương án phù hợp mà không gặp sức ép hoặc trở ngại không hợp lý không?

Cần xem xét cả nội dung và thao tác: nút nào nổi bật hơn, số bước khác nhau thế nào, có câu chữ gây tội lỗi hay không, có hỏi lại liên tục sau khi từ chối không, và việc tiếp tục chức năng chính có bị gắn với một hoạt động tùy chọn không cần thiết không.

Sự khác biệt về số bước là một tín hiệu để điều tra, không phải một ngưỡng tự động kết luận mọi thiết kế. Một lựa chọn chi tiết có thể cần thêm thao tác hợp lý, nhưng lý do đó phải được giải thích và kiểm tra bằng nghiên cứu.

### 3.4. Phù hợp với mong muốn

Kết quả được lưu có khớp với điều người dùng muốn thực hiện tại thời điểm đó không? Có người muốn từ chối nhưng bấm nhầm đồng ý không? Có người muốn bật một mục đích nhưng vô tình bật tất cả không?

Phải phân biệt **mong muốn tự bộc lộ** với “đáp án đúng” do đội sản phẩm áp đặt. Người dùng chọn chia sẻ hoặc không chia sẻ đều có thể là một lựa chọn chất lượng nếu họ hiểu và tự nguyện.

Mong muốn có thể thay đổi khi hoàn cảnh thay đổi. Việc đổi ý sau một tháng không chứng minh lựa chọn ban đầu có chất lượng thấp.

### 3.5. Khả năng thay đổi

Người dùng có thể tìm, thay đổi hoặc rút lại lựa chọn mà không gặp trở ngại không cần thiết không? Họ có hiểu thay đổi tác động đến việc xử lý trong tương lai và những dữ liệu đã tồn tại như thế nào không?

“Tắt sử dụng cho gợi ý” và “yêu cầu xóa dữ liệu” có thể là hai tác vụ khác nhau. Sản phẩm cần trình bày hệ quả thực tế, tránh khiến người dùng hiểu rằng tắt một tùy chọn luôn đồng nghĩa xóa mọi bản dữ liệu liên quan.

### 3.6. Hiệu lực thực tế

Một quyết định chỉ có ý nghĩa nếu được thực thi. Giao diện hiện “đã tắt” nhưng tác vụ nền vẫn xuất lịch sử học sang bộ phận cá nhân hóa là lỗi về chất lượng lựa chọn và thực thi quyền riêng tư.

Cần kiểm tra việc truyền thay đổi đến các hệ thống liên quan, hành vi khi đồng bộ lỗi, các xử lý đã xếp hàng và cách xử lý tại bên nhận dữ liệu. Phạm vi kiểm tra phải theo đúng mục đích và hệ thống chịu tác động, không suy ra rằng một thiết lập chi phối mọi hoạt động xử lý.

## 4. Thiết kế bộ chỉ số có mẫu số rõ ràng

Không nên gộp sáu chiều thành một điểm duy nhất rồi dùng điểm cao để bù cho một lỗi nghiêm trọng. Chẳng hạn, người dùng hiểu thông báo rất tốt vẫn không bù được việc hệ thống phớt lờ yêu cầu tắt chia sẻ.

Mỗi chỉ số cần có: định nghĩa, quần thể, khoảng thời gian, nguồn bằng chứng, điều kiện loại trừ, chủ sở hữu và hành động khi kết quả xấu đi.

### 4.1. Chỉ số từ nghiên cứu người dùng

| Chỉ số | Cách tính hoặc ghi nhận | Cách diễn giải đúng |
|---|---|---|
| Hiểu đúng mục đích trọng yếu | Số người giải thích đúng theo tiêu chí định trước / số người được hỏi | Cho biết mức hiểu trong mẫu nghiên cứu, không đại diện mặc định cho mọi người dùng |
| Hiểu đúng hệ quả từ chối | Số người mô tả đúng điều sẽ xảy ra khi từ chối / số người được hỏi | Phát hiện suy nghĩ sai như “không đồng ý sẽ mất khóa học” |
| Khớp ý định và trạng thái lưu | Số tác vụ có trạng thái lưu khớp ý định đã xác định / số tác vụ đo được | Cần cách ghi nhận ý định không dẫn dắt và không làm thay đổi quá mức hành vi |
| Tìm được cách thay đổi | Số người hoàn thành tác vụ đổi lựa chọn / số người thử tác vụ | Phải báo cả người bỏ cuộc, thất bại và cần trợ giúp |
| Cảm giác bị thúc ép | Phân bố câu trả lời tự khai báo cùng lý do | Là tín hiệu chủ quan cần đối chiếu với quan sát và thiết kế |

Với bài kiểm tra hiểu biết, nên lập tiêu chí trước khi xem kết quả. Ví dụ, câu trả lời về chia sẻ với đối tác chỉ đạt nếu nhận ra có bên ngoài nền tảng nhận thông tin liên hệ. Không cho điểm đạt chỉ vì người tham gia nói chung chung “để cải thiện dịch vụ”.

Nếu người tham gia không trả lời hoặc câu trả lời không đánh giá được, ghi riêng số lượng. Không âm thầm bỏ các trường hợp đó khỏi mẫu số để làm đẹp tỷ lệ. Có thể báo “đúng 15/24; sai 6/24; không đủ bằng chứng 3/24” để giữ nguyên bức tranh.

### 4.2. Chỉ số hành vi trong sản phẩm

| Chỉ số | Định nghĩa gợi ý | Giới hạn cần nhớ |
|---|---|---|
| Hoàn tất quyết định | Số lần có trạng thái lựa chọn cuối cùng được lưu / số lần hiển thị hợp lệ trong phạm vi đo | Không chứng minh người dùng hiểu; một người có thể được hiển thị nhiều lần |
| Lỗi lưu lựa chọn | Số lần lưu thất bại / số lần yêu cầu lưu | Cần phân biệt thao tác thất bại với lỗi ghi nhận telemetry |
| Bỏ dở theo bước | Số phiên thoát ở mỗi bước / số phiên vào bước đó | Có thể do lỗi, gián đoạn hoặc chủ động chưa quyết định |
| Thời gian hoàn thành | Phân bố thời gian từ bắt đầu đến kết quả của một tác vụ xác định | Nhanh hơn không mặc định tốt hơn; người dùng có thể bấm để đóng nhanh |
| Số bước theo phương án | Số thao tác cần để chấp nhận, từ chối hoặc cấu hình trong cùng kịch bản | Chỉ ra bất cân xứng cần giải thích và kiểm tra |
| Tần suất hỏi lại | Số lần hiện lại yêu cầu sau một quyết định trong khoảng thời gian đã định | Hữu ích để phát hiện sự quấy rầy hoặc lỗi đồng bộ |

“Không thao tác” phải có trạng thái riêng như chưa quyết định hoặc không đủ dữ liệu quan sát, tùy thiết kế. Không tự biến sự im lặng thành đồng ý. Đồng thời cần xác định hệ thống thực sự làm gì khi chưa có lựa chọn, thay vì chỉ đặt tên cho trạng thái trong báo cáo.

### 4.3. Chỉ số về thực thi

**Tỷ lệ thực thi đúng trong kiểm tra**:

```text
Số trường hợp kiểm tra mà xử lý thực tế tuân theo lựa chọn đã có hiệu lực
──────────────────────────────────────────────────────────────────────────
Tổng số trường hợp kiểm tra có kết luận được trong cùng phạm vi
```

Phải công bố riêng các trường hợp chưa kiểm tra được hoặc thiếu bằng chứng. Không xem chúng là đạt. Phạm vi kiểm tra có thể gồm luồng thu thập, việc dùng dữ liệu cho một mục đích, chia sẻ với bên nhận và thay đổi lựa chọn ở các điểm giao tiếp liên quan.

**Thời gian áp dụng thay đổi** là khoảng từ lúc hệ thống xác nhận nhận thay đổi đến lúc thay đổi có hiệu lực tại đích kiểm tra đã xác định. Nên báo phân vị, tỷ lệ vượt cam kết và số trường hợp chưa hoàn tất tại thời điểm chốt số. Chỉ tính trung bình các trường hợp đã xong sẽ che khuất những thay đổi bị treo.

Ví dụ, đội sản phẩm có thể đặt mục tiêu nội bộ rằng việc tắt cá nhân hóa có hiệu lực tại dịch vụ gợi ý trong một khoảng thời gian cụ thể. Mục tiêu đó phải dựa trên thiết kế và nghĩa vụ áp dụng; không được trình bày một con số tùy ý thành thời hạn pháp lý chung.

### 4.4. Chỉ số kết quả quyết định

Tỷ lệ bật, tắt, từ chối toàn bộ, chọn từng mục đích và thay đổi lựa chọn vẫn hữu ích để hiểu phân bố quyết định. Tuy nhiên, chúng là **kết quả cần giải thích**, không phải thước đo thành công độc lập.

Các tình huống sau đều cần nhiều nguồn bằng chứng:

- Tỷ lệ từ chối tăng: có thể người dùng hiểu rõ hơn, có thể họ lo ngại một tính năng mới.
- Tỷ lệ đổi ý tăng: có thể đường dẫn cài đặt dễ tìm hơn, có thể thông báo ban đầu gây hiểu nhầm.
- Số yêu cầu hỗ trợ giảm: có thể trải nghiệm tốt hơn, có thể kênh hỗ trợ trở nên khó tiếp cận.
- Thời gian đọc tăng: có thể người dùng cân nhắc kỹ hơn, có thể nội dung quá khó hiểu.

Không chọn một diễn giải thuận lợi chỉ vì nó phù hợp với mục tiêu kinh doanh.

## 5. Đo lường mà không tạo thêm gánh nặng quyền riêng tư

Chương trình đo lựa chọn cũng xử lý dữ liệu. Nó cần tuân thủ các nguyên tắc về mục đích, tối thiểu hóa, minh bạch, kiểm soát truy cập và lưu giữ phù hợp.

### 5.1. Tách ba loại dữ liệu

1. **Trạng thái lựa chọn có hiệu lực:** dữ liệu nghiệp vụ để hệ thống biết phải xử lý thế nào.
2. **Bằng chứng cần thiết cho việc quản lý lựa chọn:** chẳng hạn phiên bản nội dung và thời điểm ghi nhận, theo nhu cầu đã xác định.
3. **Telemetry nghiên cứu và cải tiến:** dữ liệu dùng để đánh giá giao diện và quy trình.

Ba loại có thể có mục đích, quyền truy cập và thời hạn lưu khác nhau. Không mặc định giữ toàn bộ lịch sử nhấp chuột lâu bằng bằng chứng quản lý lựa chọn. Cũng không xóa trạng thái cần thiết khiến hệ thống quên rằng một người đã từ chối rồi tiếp tục hỏi lại họ.

Việc đo lường phải có cơ sở xử lý thích hợp và được mô tả minh bạch theo bối cảnh. Không gắn một cơ chế theo dõi tùy chọn vào thao tác từ chối chính cơ chế đó.

### 5.2. Chỉ ghi sự kiện cần thiết

Một lược đồ tối giản cho báo cáo tổng hợp có thể gồm:

```text
choice_flow_event
  flow_version          # Phiên bản luồng lựa chọn
  purpose_code          # Mục đích cụ thể đang được chọn
  event_kind            # shown, submitted, save_failed, effect_checked
  outcome_code          # enabled, disabled, granular, undecided nếu phù hợp
  ui_language           # Chỉ thu thập nếu cần đánh giá khả năng hiểu theo ngôn ngữ
  device_class          # Nhóm thiết bị đủ rộng, nếu cần kiểm tra khả năng thao tác
  event_time_bucket     # Khoảng thời gian có độ chi tiết vừa đủ
```

Đây là minh họa, không phải danh sách bắt buộc phải thu thập. Từng trường phải trả lời được: “Không có trường này, câu hỏi đo lường nào không trả lời được?”

Nếu cần liên kết các bước trong một luồng để tính tỷ lệ bỏ dở, có thể dùng mã luồng có thời hạn ngắn và phạm vi hạn chế. Mã đó vẫn có thể liên kết hành vi; không được gọi là dữ liệu vô danh chỉ vì không chứa tên hoặc email. Cần xem xét rủi ro liên kết và kiểm soát tương ứng.

Không cần đưa nội dung bài làm, câu trả lời học tập, email hoặc hồ sơ đầy đủ vào bảng đo chất lượng lựa chọn. Không ghi toàn bộ nội dung màn hình hay phím gõ chỉ để biết nút từ chối có dễ tìm không. Khi nghiên cứu thực sự cần ghi hình, phải đánh giá riêng mức cần thiết, thông báo, cách bảo vệ và thời hạn lưu.

### 5.3. Hạn chế suy luận và chia nhỏ quá mức

Phân tích theo thiết bị, ngôn ngữ hoặc công nghệ hỗ trợ có thể giúp phát hiện rào cản. Nhưng kết hợp nhiều chiều có thể tạo nhóm rất nhỏ, làm tăng nguy cơ nhận diện và tạo kết luận thiếu ổn định.

Chỉ chọn các phân nhóm gắn với giả thuyết rõ ràng. Hạn chế quyền truy cập dữ liệu chi tiết, áp dụng quy tắc công bố nhóm nhỏ phù hợp và không cố suy ra các đặc điểm nhạy cảm từ hành vi chỉ để hoàn thiện dashboard.

## 6. Kết hợp nghiên cứu định tính với dữ liệu vận hành

Không có một nguồn dữ liệu nào quan sát được toàn bộ chất lượng lựa chọn.

| Phương pháp | Trả lời tốt câu hỏi nào? | Điểm mù chính |
|---|---|---|
| Kiểm thử khả dụng theo tác vụ | Người dùng có tìm và thực hiện được lựa chọn không? | Bối cảnh nghiên cứu có thể khác hành vi sử dụng thật |
| Phỏng vấn hoặc diễn đạt lại | Người dùng hiểu mục đích và hệ quả ra sao? | Câu hỏi có thể dẫn dắt hoặc khiến họ đọc kỹ hơn bình thường |
| Khảo sát ngắn sau quyết định | Họ cảm nhận mức rõ ràng và sức ép thế nào? | Tự khai báo, người phản hồi có thể khác người không phản hồi |
| Telemetry tối thiểu | Lỗi và hành vi xuất hiện với tần suất nào? | Không trực tiếp quan sát hiểu biết và động cơ |
| Kiểm tra thực thi | Hệ thống có làm theo trạng thái lựa chọn không? | Chỉ phản ánh những luồng, đích và tình huống đã kiểm tra |
| Phản hồi hỗ trợ | Những sự cố có tác động thực tế nào đã được báo? | Nhiều người gặp vấn đề nhưng không báo |

Một quy trình nghiên cứu nhỏ có thể như sau:

1. Chọn vài tác vụ thực tế: từ chối chia sẻ với đối tác, bật riêng gợi ý học tập, rồi tắt lại tính năng.
2. Tuyển người phản ánh các nhóm sử dụng có liên quan, gồm người mới và người ít quen công nghệ nếu thuộc đối tượng của sản phẩm.
3. Dùng lời dẫn trung tính: “Hãy cấu hình theo điều bạn thấy phù hợp” thay cho “Hãy bật tính năng này”.
4. Ghi nhận kết quả và mức trợ giúp. Khi phải gợi ý để người tham gia hoàn thành, đánh dấu là cần trợ giúp.
5. Hỏi lại bằng tình huống cụ thể và tránh đưa đáp án ngay trong câu hỏi.
6. Tổng hợp nguyên nhân nhầm lẫn, đối chiếu với dữ liệu lỗi và kiểm tra thực thi.

Một tác vụ kiểm tra khả năng từ chối có thể yêu cầu rõ “Hãy từ chối chia sẻ”. Kết quả tác vụ đó đo khả năng thao tác, không đo sở thích tự nhiên của người dùng. Hai loại nghiên cứu cần có nhãn và cách diễn giải riêng.

Cần bảo vệ người tham gia nghiên cứu: chỉ lấy dữ liệu cần thiết, cho phép dừng tham gia, kiểm soát quyền truy cập bản ghi và tránh để việc thử nghiệm làm thay đổi ngoài ý muốn trạng thái dữ liệu thật. Khi có thể, dùng tài khoản hoặc môi trường kiểm thử được chuẩn bị cho tác vụ.

## 7. Ví dụ: cải tiến lựa chọn chia sẻ trên nền tảng học tập

### 7.1. Vấn đề và giả thuyết

Phiên bản A đặt một nút “Đồng ý và tiếp tục” lớn trên màn hình. Phương án không chia sẻ nằm sau liên kết “Tùy chỉnh”. Người học vẫn có thể tiếp tục khóa học nếu không chia sẻ, nhưng thông báo không nói rõ điều này.

Đội sản phẩm nhận thấy tỷ lệ đồng ý là 86%. Họ không kết luận chất lượng tốt từ con số đó mà đặt giả thuyết:

> Một phần người học đồng ý vì nghĩ rằng đây là điều kiện để tiếp tục học, và vì chưa nhận ra phương án từ chối.

Phiên bản B tách mục đích gợi ý học tập và chia sẻ thông tin với đối tác, dùng lời giải thích ngắn, nêu rõ hệ quả đối với khóa học và cho các phương án chính mức độ dễ tìm tương xứng.

### 7.2. Kết quả minh họa

Bảng dưới là số liệu giả định từ hai đợt kiểm thử khả dụng, mỗi đợt 24 người. Mẫu này dùng để phát hiện vấn đề và xem hướng cải thiện, chưa đủ để tự khẳng định hiệu quả trên toàn bộ người dùng.

| Quan sát | Phiên bản A | Phiên bản B |
|---|---:|---:|
| Hiểu đúng rằng từ chối chia sẻ vẫn tiếp tục học | 11/24 | 21/24 |
| Tìm và hoàn thành tác vụ từ chối mà không cần trợ giúp | 10/24 | 22/24 |
| Trạng thái lưu khớp ý định trong tác vụ tự chọn | 16/24 | 22/24 |
| Báo cảm giác phải đồng ý mới đi tiếp | 13/24 | 3/24 |

Tỷ lệ đồng ý trong vận hành sau đó giảm. Điều đó không tự chứng minh B tốt hơn hoặc kém hơn. Bằng chứng về chất lượng nằm ở việc hiểu đúng, thực hiện được phương án mong muốn và giảm nhầm lẫn; cần tiếp tục đối chiếu với dữ liệu vận hành và độ đa dạng của người sử dụng.

### 7.3. Phát hiện ở lớp thực thi

Kiểm tra tích hợp cho thấy một tác vụ xuất dữ liệu đã xếp hàng vẫn chạy sau khi người dùng tắt chia sẻ. Đội phải xác định tác động theo chính sách và nghĩa vụ áp dụng, sửa cách kiểm tra trạng thái tại điểm thực thi, xử lý phạm vi dữ liệu bị ảnh hưởng và kiểm tra lại các tác vụ đã xếp hàng.

Không nên tuyên bố luồng đạt chất lượng chỉ vì các chỉ số giao diện tăng. Lỗi không thực thi lựa chọn cần được xử lý như một phát hiện riêng có mức ưu tiên tương xứng với tác động.

## 8. Đánh giá thay đổi và thí nghiệm một cách có trách nhiệm

### 8.1. Định nghĩa thành công trước khi xem số liệu

Ví dụ một giả thuyết có thể kiểm chứng:

> Khi tách hai mục đích và diễn đạt rõ hệ quả từ chối, nhiều người sẽ hiểu đúng hơn và lưu được trạng thái phù hợp với ý định, trong khi tỷ lệ lỗi lưu và lỗi thực thi không tăng.

Chọn một số ít chỉ số chính, chỉ số hỗ trợ và điều kiện phải dừng. Không lấy “tăng tỷ lệ đồng ý” làm mục tiêu duy nhất. Những điều kiện như không thực thi lựa chọn, làm mất khả năng từ chối hoặc gây hiểu sai nghiêm trọng phải được điều tra và khắc phục, kể cả khi một chỉ số kinh doanh cải thiện.

### 8.2. Chỉ so sánh những phương án chấp nhận được

Thử nghiệm không phải lý do để cố ý triển khai một giao diện gây hiểu nhầm, che giấu lựa chọn hoặc làm suy yếu quyền của một nhóm người dùng. Nếu thiết kế hiện tại đã được xác định có vấn đề nghiêm trọng, cần khắc phục; không duy trì nó chỉ để có nhóm đối chứng.

Có thể so sánh những cách diễn đạt rõ ràng, bố cục có khả năng tiếp cận hoặc vị trí giải thích khác nhau sau khi đã đáp ứng các yêu cầu nền tảng. Khi thay đổi tác động lớn đến dữ liệu hoặc quyền riêng tư, cần đưa kết quả nghiên cứu và đánh giá rủi ro vào quy trình xem xét thiết kế, kể cả đánh giá tác động quyền riêng tư khi thích hợp.

### 8.3. Bảo vệ khả năng diễn giải

Cần lưu ý các yếu tố sau:

- **Đúng đơn vị so sánh:** nếu phân nhóm theo người dùng nhưng tính từng lần hiển thị là các quan sát độc lập, kết quả có thể quá tự tin.
- **Ảnh hưởng lặp lại:** một người đã đọc phiên bản trước có thể hiểu phiên bản mới nhanh hơn; điều đó khác với trải nghiệm người mới.
- **Khác biệt bối cảnh:** học viên trên điện thoại, người dùng công nghệ hỗ trợ và quản trị viên có các tác vụ khác nhau.
- **Sai lệch phản hồi:** người chấp nhận trả lời khảo sát có thể quan tâm quyền riêng tư hơn nhóm còn lại.
- **Thiếu dữ liệu:** không quan sát được vì một cơ chế phân tích bị tắt không đồng nghĩa người dùng không hoàn thành.
- **Nhiều chỉ số:** xem rất nhiều chỉ số rồi chỉ chọn chỉ số tăng có thể tạo kết luận sai.
- **Thay đổi đồng thời:** nếu cùng lúc thay nội dung, bố cục và cơ chế lưu, khó quy kết hiệu quả cho một yếu tố cụ thể.

Báo cả số lượng quan sát, mức thiếu dữ liệu và độ bất định phù hợp. Khi sử dụng thử nghiệm định lượng để kết luận tác động, cần thiết kế và phân tích thống kê tương xứng; không khẳng định quan hệ nhân quả từ hai con số trước và sau đơn thuần.

## 9. Biến bằng chứng thành chu kỳ cải tiến

Đo lường có ích khi dẫn đến một thay đổi cụ thể và kiểm tra lại kết quả. Mỗi phát hiện nên có một bản ghi ngắn:

| Nội dung | Ví dụ |
|---|---|
| Vấn đề quan sát được | Người học nghĩ chia sẻ với đối tác là điều kiện để tiếp tục học |
| Bằng chứng | 13/24 người trong nghiên cứu nêu hiểu nhầm; trích ý kiến đã loại thông tin nhận diện |
| Phạm vi | Luồng tiếng Việt trên điện thoại, người học mới |
| Tác động | Lựa chọn có thể khác mong muốn; cần đánh giá hoạt động xử lý liên quan |
| Thay đổi | Tách mục đích, làm rõ hệ quả và hiển thị phương án từ chối dễ tìm |
| Người phụ trách | Chủ sản phẩm phối hợp thiết kế, kỹ thuật và phụ trách quyền riêng tư |
| Cách xác minh | Lặp lại tác vụ hiểu biết, kiểm tra trạng thái lưu và kiểm tra thực thi |
| Điều chưa biết | Chưa có bằng chứng đủ về người sử dụng trình đọc màn hình |

Nên tổ chức trách nhiệm theo kết quả cần đạt:

- Nhóm nghiên cứu và thiết kế kiểm tra cách người dùng hiểu và thao tác.
- Nhóm kỹ thuật kiểm tra lưu trạng thái, đồng bộ và thực thi tại các hệ thống liên quan.
- Nhóm phụ trách quyền riêng tư xem xét mục đích, rủi ro, thông báo và quan hệ với các quyền, nghĩa vụ áp dụng.
- Chủ sản phẩm quyết định ưu tiên và nguồn lực, đồng thời tránh đặt chỉ tiêu thưởng phạt chỉ dựa vào tỷ lệ đồng ý.

Cần đo lại sau các thay đổi quan trọng: thêm mục đích, thêm bên nhận, đổi luồng cài đặt, đổi cách lưu lựa chọn hoặc xuất hiện sự cố. Tần suất xem xét định kỳ còn lại phụ thuộc mức rủi ro và tốc độ thay đổi của sản phẩm; không có một lịch duy nhất phù hợp mọi hệ thống.

## 10. Các sai lầm thường gặp

### Chỉ đo tỷ lệ đồng ý

**Vấn đề:** khuyến khích che giấu phương án từ chối và coi sở thích của người dùng là trở ngại.

**Cải tiến:** báo phân bố quyết định cùng bằng chứng về hiểu biết, tự nguyện và thực thi.

### Dùng thời gian đọc để kết luận đã hiểu

**Vấn đề:** màn hình có thể mở trong khi người dùng làm việc khác; thời gian dài cũng có thể do nội dung khó đọc.

**Cải tiến:** dùng thời gian như chỉ báo hỗ trợ và kiểm tra hiểu bằng câu hỏi tình huống.

### Xem mọi lần đổi ý là thất bại

**Vấn đề:** mục tiêu này có thể khiến đội sản phẩm làm đường dẫn thay đổi khó tìm hơn.

**Cải tiến:** nghiên cứu lý do đổi ý và khả năng thực hiện tác vụ. Phân biệt nhầm lẫn ban đầu với thay đổi sở thích hợp lý.

### Bỏ những người không hoàn thành khỏi mẫu số

**Vấn đề:** tạo tỷ lệ hoàn thành hoặc hiểu đúng cao giả tạo.

**Cải tiến:** công bố người thất bại, bỏ dở, cần trợ giúp và thiếu dữ liệu theo định nghĩa thống nhất.

### Coi giao diện lưu thành công là hệ thống đã tuân thủ

**Vấn đề:** không phát hiện tác vụ nền, hệ thống hạ nguồn hoặc bên nhận chưa cập nhật.

**Cải tiến:** kiểm tra từ quyết định đến đích thực thi và theo dõi các trường hợp chưa hoàn tất.

### Thu thập quá nhiều dữ liệu để đo quyền riêng tư

**Vấn đề:** chương trình cải tiến tự tạo thêm khả năng theo dõi và liên kết hành vi.

**Cải tiến:** bắt đầu từ câu hỏi cần trả lời, tối thiểu hóa trường dữ liệu, giới hạn liên kết và đặt thời hạn lưu theo mục đích.

## 11. Bài tập thực hành

Giả sử một nền tảng học tập muốn thêm tùy chọn dùng lịch sử luyện tập để gợi ý kế hoạch học. Người học có thể tắt tùy chọn này trong phần cài đặt và tiếp tục dùng các chức năng học tập chính.

Hãy xây dựng một kế hoạch đo lường ngắn với các nội dung sau:

1. Mô tả một đơn vị lựa chọn: mục đích, dữ liệu, phương án và hệ quả.
2. Viết hai câu hỏi kiểm tra hiểu biết, tránh câu hỏi chỉ cần trả lời “có”.
3. Chọn một tác vụ kiểm tra khả năng tìm và thay đổi lựa chọn.
4. Định nghĩa ba chỉ số chính, ghi rõ tử số, mẫu số hoặc cách ghi nhận, phạm vi và nguồn dữ liệu.
5. Xác định cách kiểm tra dịch vụ gợi ý thực sự dừng dùng lịch sử sau khi lựa chọn tắt có hiệu lực.
6. Liệt kê những trường telemetry cần thu thập và giải thích vì sao cần từng trường.
7. Nêu một kết quả có thể bị hiểu nhầm và bằng chứng bổ sung để giải thích nó.

Một phương án tốt không cần nhiều chỉ số. Nó cần trả lời rõ: người học có hiểu điều đang chọn, có thực hiện được điều họ muốn và hệ thống có làm đúng theo lựa chọn đó hay không. Các kết quả đo chỉ có giá trị khi phạm vi, giới hạn và hành động cải tiến được trình bày cùng nhau.