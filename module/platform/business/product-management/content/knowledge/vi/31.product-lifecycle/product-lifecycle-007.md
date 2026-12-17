# Quản lý tương thích, di chuyển dữ liệu và chuyển đổi khách hàng

> **Trọng tâm bài học:** Quản lý đồng thời cam kết tương thích, tính đúng của dữ liệu và khả năng khách hàng tiếp tục công việc khi chuyển sang sản phẩm mới. **Nguyên tắc cốt lõi:** Chỉ chuyển sang giai đoạn tiếp theo khi có bằng chứng đạt cổng đã thống nhất; tỷ lệ sao chép dữ liệu cao không bù được sai quyền hoặc việc người dùng không hoàn thành tác vụ.

## Mục tiêu học tập

- Phân biệt tương thích ngược, tương thích xuôi và tương thích cùng tồn tại qua các tình huống thay đổi sản phẩm.
- Lập bảng ánh xạ dữ liệu có điều kiện đối soát, chủ sở hữu ngoại lệ và giới hạn phục hồi.
- Phân nhóm khách hàng theo mức độ sẵn sàng và chọn chiến lược chuyển đổi phù hợp với phụ thuộc thực tế.
- Tính và diễn giải tỷ lệ hoàn tất, bao phủ, tiếp nhận với mẫu số và cửa sổ quan sát rõ ràng.
- Viết quyết định mở rộng, tạm dừng hoặc kết thúc bản cũ dựa trên cổng dữ liệu, công việc và hỗ trợ.

Khi một sản phẩm bước sang thế hệ mới, đội ngũ thường nhìn thấy một giao diện tốt hơn, một mô hình dữ liệu linh hoạt hơn hoặc một nền tảng dễ phát triển hơn. Khách hàng lại nhìn thấy những câu hỏi rất cụ thể: dữ liệu cũ có còn nguyên không, công việc ngày mai có bị gián đoạn không, các kết nối đã thiết lập có còn chạy không, và ai sẽ giúp họ nếu xảy ra lỗi?

Trong quản trị vòng đời sản phẩm, chuyển đổi thành công là đưa khách hàng đến giá trị mới mà vẫn bảo toàn những năng lực họ đang dựa vào. Công việc này liên quan đồng thời đến định vị sản phẩm, ưu tiên đầu tư, lộ trình, vận hành, ra mắt và đo lường. Phát hành phiên bản mới chỉ là một mốc trong quá trình đó.

## 1. Ba luồng công việc cần được quản lý cùng nhau

### 1.1. Tương thích: những gì vẫn phải hoạt động

**Tương thích** là khả năng các thành phần, dữ liệu và cách sử dụng tiếp tục phối hợp đúng trong phạm vi đội ngũ đã cam kết. Phạm vi đó cần được viết thành các điều kiện quan sát được, thay vì một câu chung như “không ảnh hưởng người dùng”.

Ví dụ, với một sản phẩm quản lý yêu cầu hỗ trợ khách hàng, cam kết tương thích có thể gồm:

- Mã yêu cầu và đường dẫn đã chia sẻ vẫn dẫn đến đúng nội dung.
- Người đang có quyền đọc một yêu cầu vẫn đọc được sau chuyển đổi, trừ các thay đổi quyền đã được duyệt riêng.
- Hệ thống tích hợp nhận được đúng ý nghĩa của trạng thái yêu cầu, không chỉ một chuỗi ký tự có cùng tên.
- Bản xuất dữ liệu giữ được thông tin cần thiết để khách hàng tiếp tục lập báo cáo.
- Nhân viên vẫn hoàn thành được các thao tác thiết yếu trong ca làm việc.

Không phải mọi hành vi cũ đều phải tồn tại mãi. Một hành vi có thể được thay thế hoặc ngừng hỗ trợ, nhưng cần có quyết định rõ ràng, phương án thay thế và quá trình chuyển tiếp phù hợp.

### 1.2. Di chuyển dữ liệu: giữ đúng ý nghĩa, không chỉ sao chép bản ghi

**Di chuyển dữ liệu** là chuyển dữ liệu từ cấu trúc, hệ thống hoặc ngữ cảnh sử dụng cũ sang đích mới, đồng thời bảo toàn các thuộc tính đã cam kết. Các thuộc tính đó thường bao gồm tính đầy đủ, ý nghĩa nghiệp vụ, quan hệ giữa các đối tượng, quyền truy cập và khả năng truy vết.

Một bảng có cùng số dòng trước và sau chuyển đổi vẫn có thể sai: ngày tạo bị đổi múi giờ, chủ sở hữu bị gán nhầm, tệp đính kèm không còn mở được hoặc trường trạng thái đã đổi ý nghĩa. Vì vậy, “đã chép hết” chưa phải bằng chứng đủ để công bố hoàn thành.

### 1.3. Chuyển đổi khách hàng: duy trì được công việc và tiếp cận giá trị mới

**Chuyển đổi khách hàng** là giúp tổ chức và người dùng thay đổi cách làm việc để vận hành được trên sản phẩm mới. Luồng này có thể đòi hỏi đào tạo, cấu hình lại, phê duyệt từ quản trị viên, sửa tích hợp hoặc điều chỉnh quy trình nội bộ.

Ba luồng có thể tiến triển khác nhau:

| Tình trạng | Ý nghĩa đối với quyết định sản phẩm |
|---|---|
| Dữ liệu đã chuyển nhưng tích hợp chưa chạy | Chưa sẵn sàng chuyển khách hàng phụ thuộc tích hợp đó |
| Tích hợp chạy và dữ liệu đúng nhưng người dùng không hoàn thành tác vụ | Cần xử lý trải nghiệm hoặc hỗ trợ tiếp nhận trước khi mở rộng |
| Người dùng thích bản mới nhưng quyền dữ liệu sai | Phải dừng để xử lý rủi ro, không lấy mức hài lòng để bù trừ |
| Khách hàng đã dùng ổn nhưng vẫn còn hệ thống phụ ghi vào bản cũ | Chưa thể đóng hệ thống cũ |

Đơn vị quản lý cũng cần thống nhất. Với một sản phẩm cộng tác, chuyển theo từng tài khoản cá nhân có thể làm một tổ chức bị chia đôi quy trình. Khi dữ liệu và quyền được dùng chung, đơn vị chuyển đổi thường nên là tổ chức hoặc không gian làm việc.

## 2. Xác định phạm vi tương thích và những thay đổi phá vỡ hành vi cũ

### 2.1. Lập bản đồ phụ thuộc từ công việc thực tế

Bắt đầu từ những công việc khách hàng cần hoàn thành, sau đó lần theo dữ liệu, giao diện, tích hợp và bộ phận hỗ trợ liên quan. Không chỉ liệt kê các màn hình do đội sản phẩm sở hữu.

| Lớp tương thích | Câu hỏi phải trả lời | Bằng chứng kiểm chứng phù hợp |
|---|---|---|
| Công việc người dùng | Các tác vụ quan trọng còn hoàn thành được không? | Kịch bản đầu cuối với người dùng đại diện |
| Dữ liệu và ý nghĩa | Trường dữ liệu, đơn vị, thời gian, trạng thái còn được hiểu đúng không? | Quy tắc ánh xạ và đối soát nghiệp vụ |
| Quyền truy cập | Ai được xem, sửa, xuất và chia sẻ dữ liệu sau chuyển đổi? | Ma trận quyền và kiểm thử cả trường hợp bị từ chối |
| Giao diện kết nối | Ứng dụng tích hợp còn gửi và nhận đúng thông điệp không? | Bộ tình huống kiểm tra theo hợp đồng giao tiếp |
| Đường dẫn và định danh | Liên kết, mã tham chiếu và lịch sử có còn truy vết được không? | Kiểm tra liên kết cũ, chuyển hướng và bảng ánh xạ mã |
| Báo cáo và vận hành | Số liệu, cảnh báo, xử lý sự cố và hỗ trợ có tiếp tục dùng được không? | Đối chiếu báo cáo, diễn tập và hướng dẫn xử lý |
| Cam kết với khách hàng | Gói dịch vụ, phạm vi hỗ trợ và thời hạn chuyển tiếp đã được xử lý chưa? | Rà soát cam kết hiện hữu với người phụ trách liên quan |

Các thay đổi về giá hoặc quyền lợi gói dịch vụ cần được trình bày riêng. Gộp chúng vào một thông báo “nâng cấp kỹ thuật” dễ khiến khách hàng không hiểu tác động thật và làm sai lệch kết quả đánh giá phiên bản mới.

### 2.2. Phân biệt các chiều tương thích

- **Tương thích ngược:** phiên bản mới tiếp tục tiếp nhận hoặc xử lý được đầu vào theo hợp đồng cũ trong phạm vi xác định. Ví dụ, giao diện mới vẫn mở được đường dẫn yêu cầu cũ.
- **Tương thích xuôi:** thành phần cũ xử lý được một phạm vi đầu vào do thành phần mới tạo ra. Ví dụ, bộ đọc cũ bỏ qua an toàn một trường bổ sung mà không làm mất các trường nó hiểu. Không được mặc nhiên suy ra điều này từ tương thích ngược.
- **Tương thích cùng tồn tại:** phiên bản cũ và mới phối hợp được trong giai đoạn chuyển tiếp. Cần xác định rõ phiên bản nào được đọc, phiên bản nào được ghi và dữ liệu đi theo chiều nào.

Một thay đổi tưởng như chỉ “thêm trường” vẫn có thể phá vỡ một tích hợp kiểm tra cấu trúc quá chặt. Ngược lại, giữ nguyên tên trường không bảo đảm tương thích nếu ý nghĩa của nó đã thay đổi.

### 2.3. Viết cam kết đủ cụ thể để ra quyết định

Mỗi cam kết nên có đối tượng áp dụng, hành vi cần giữ, thời hạn, cách kiểm chứng và người chịu trách nhiệm. Ví dụ:

> Trong giai đoạn chuyển tiếp, các liên kết yêu cầu được tạo trên bản cũ phải mở đúng yêu cầu tương ứng trên bản mới đối với người có quyền. Người không có quyền không được xem nội dung hoặc thông tin nhạy cảm qua liên kết đó. Nhóm kỹ thuật chịu trách nhiệm kiểm chứng; PM xác nhận phạm vi khách hàng trước mỗi đợt chuyển đổi.

Với một khả năng sẽ bị loại bỏ, cần ghi rõ:

1. Khách hàng nào còn dùng hoặc phụ thuộc vào nó.
2. Giải pháp thay thế đáp ứng được công việc nào và còn thiếu gì.
3. Thời gian và công sức chuyển đổi dự kiến.
4. Điều kiện để tiếp tục hỗ trợ tạm thời hoặc phê duyệt ngoại lệ.
5. Cách xác nhận khách hàng đã thoát khỏi phụ thuộc cũ.

Không tìm thấy lượt sử dụng trong một khoảng quan sát ngắn không đồng nghĩa với không còn phụ thuộc. Báo cáo cuối kỳ hoặc tích hợp chạy theo đợt có thể chưa xuất hiện trong dữ liệu gần đây.

## 3. Thiết kế kế hoạch di chuyển dữ liệu có thể kiểm chứng

### 3.1. Kiểm kê dữ liệu và quyền sở hữu

Trước khi lên lịch chuyển đổi, PM cần cùng kỹ thuật, vận hành và người hiểu nghiệp vụ trả lời:

- Có những loại dữ liệu nào, đang ở đâu, thuộc tổ chức nào?
- Đối tượng nào phụ thuộc đối tượng nào? Chẳng hạn bình luận phụ thuộc yêu cầu, yêu cầu phụ thuộc không gian làm việc.
- Những trường nào nhạy cảm, những quyền nào không được mở rộng ngoài ý muốn?
- Dữ liệu nào còn thay đổi trong lúc chuyển? Có tác vụ nền, tích hợp hoặc thiết bị khác đang ghi không?
- Những trường hợp bất thường nào đang tồn tại, ai có quyền quyết định cách xử lý?
- Đích mới có chứa dữ liệu trước đó không? Nếu có, quy tắc ghép và xử lý xung đột là gì?

Danh sách này giúp ước lượng khối lượng thật. Chuyển một triệu bản ghi cùng cấu trúc có thể dễ hơn chuyển một nghìn khách hàng với một nghìn quy tắc cấu hình khác nhau.

### 3.2. Lập quy tắc ánh xạ và xử lý ngoại lệ

Bảng ánh xạ phải ghi cả điều kiện không thể chuyển tự động.

| Dữ liệu nguồn | Quy tắc đích | Điều cần kiểm chứng | Khi không ánh xạ được |
|---|---|---|---|
| Mã yêu cầu cũ | Giữ mã tham chiếu, hoặc có ánh xạ sang mã mới | Không trùng mã, liên kết cũ mở đúng | Chặn nhóm bị ảnh hưởng và điều tra |
| Trạng thái xử lý | Ánh xạ theo ý nghĩa nghiệp vụ đã duyệt | Báo cáo tồn đọng và quy tắc tự động vẫn đúng | Đưa vào danh sách ngoại lệ, không tự đoán |
| Thành viên và vai trò | Ánh xạ sang vai trò mới với quyền đã xác nhận | Không vượt quyền, không mất quyền cần thiết | Yêu cầu người có thẩm quyền xác nhận |
| Tệp đính kèm | Chuyển tệp và liên kết với đối tượng chủ | Mở được tệp, đúng quyền và nội dung | Đánh dấu chưa hoàn tất, giữ nguồn để xử lý |
| Thời gian sự kiện | Giữ mốc thời gian và quy ước hiển thị được thống nhất | Thứ tự lịch sử và báo cáo theo kỳ không sai | Xác minh định dạng và quy tắc múi giờ |
| Dữ liệu bị loại bỏ có chủ đích | Loại theo phạm vi đã được duyệt | Có danh sách và lý do, không xóa vượt phạm vi | Dừng phần loại bỏ nếu thiếu phê duyệt |

Đưa một bản ghi vào vùng cách ly để xử lý ngoại lệ là biện pháp kiểm soát, không phải bằng chứng rằng bản ghi đó đã được chuyển thành công. Chỉ công bố tổ chức đã hoàn tất khi đạt các điều kiện dữ liệu và công việc đã thống nhất.

### 3.3. Định nghĩa trước bộ kiểm chứng

Nên kết hợp nhiều lớp bằng chứng:

1. **Đầy đủ:** số đối tượng theo loại, theo tổ chức và theo trạng thái nằm trong phạm vi kỳ vọng. Các khoản loại trừ được duyệt phải được ghi riêng.
2. **Toàn vẹn quan hệ:** bình luận, tệp, người phụ trách và lịch sử gắn đúng đối tượng; không chỉ là các bản ghi rời rạc đủ số lượng.
3. **Nội dung và ý nghĩa:** giá trị quan trọng, đơn vị, trạng thái và mốc thời gian được bảo toàn theo quy tắc ánh xạ.
4. **Quyền và cách ly:** người đúng quyền truy cập được, người sai quyền không truy cập được, dữ liệu không lẫn giữa các tổ chức.
5. **Công việc đầu cuối:** tạo, tìm, sửa, phân công, xuất báo cáo và các tác vụ thiết yếu khác hoạt động trên dữ liệu đã chuyển.

Kiểm tra dấu kiểm hoặc mã băm có thể hỗ trợ phát hiện thay đổi nội dung khi cách biểu diễn được xác định rõ. Nếu dữ liệu đã đổi cấu trúc hợp lệ, so mã băm thô giữa hai bên có thể không có ý nghĩa. Kỹ thuật cần xác định phương pháp đối chiếu phù hợp, còn PM cần biết bằng chứng đó bảo vệ cam kết nào.

Lấy mẫu hữu ích để phát hiện lỗi trải nghiệm hoặc kiểm tra sâu. Không nên dùng một mẫu thuận tiện để khẳng định toàn bộ dữ liệu đều đúng. Các điều kiện có thể kiểm tra trên toàn bộ dữ liệu, như trùng mã hoặc quan hệ bị đứt, nên được kiểm tra ở phạm vi đầy đủ khi khả thi; rủi ro còn lại phải được nêu rõ.

### 3.4. Quản lý dữ liệu thay đổi trong lúc chuyển

Một bản chụp tại thời điểm bắt đầu sẽ không chứa các thay đổi phát sinh sau đó. Kế hoạch cần nêu cách thu hẹp và khép lại khoảng chênh lệch này.

Một luồng minh họa:

```mermaid
flowchart TD
    A["Chuẩn bị đích mới và bộ đối soát"] --> B["Ghi mốc ban đầu và sao chép dữ liệu nền"]
    B --> C["Thu nhận thay đổi phát sinh sau mốc"]
    C --> D["Tạm dừng ghi theo phạm vi đã thống nhất nếu cần"]
    D --> E["Chuyển phần chênh lệch cuối và đối soát"]
    E --> F{"Đạt cam kết dữ liệu và quyền?"}
    F -->|Không| G["Chưa chuyển nguồn ghi; xử lý ngoại lệ và đối soát lại"]
    G --> E
    F -->|Có| H["Chuyển nguồn ghi có thẩm quyền sang đích mới"]
    H --> I["Kiểm tra công việc và quan sát nhóm đã chuyển"]
    I --> J{"Đạt cổng mở rộng?"}
    J -->|Có| K["Phê duyệt đợt kế tiếp trong phạm vi đủ điều kiện"]
    J -->|Không| L["Dừng mở rộng; đánh giá hỗ trợ và phương án phục hồi"]
```

Đây là một phương án, không phải lựa chọn bắt buộc cho mọi sản phẩm. Một sản phẩm không thể ngừng ghi có thể cần cơ chế đồng bộ hoặc định tuyến phức tạp hơn. Việc cho cả hai hệ thống cùng ghi tạo ra nguy cơ xung đột, lặp sự kiện và khác thứ tự xử lý; không nên xem đó là lựa chọn “miễn phí” để tránh gián đoạn.

Trong từng giai đoạn phải xác định **nguồn dữ liệu có thẩm quyền**: nơi nào quyết định giá trị đúng nếu hai bên khác nhau. Cũng cần xác định ai đang được ghi, cách xử lý bản ghi bị xóa trong khi chuyển và lúc nào cơ chế đồng bộ được phép dừng.

### 3.5. Chuẩn bị khả năng chạy lại và phục hồi

Từ góc nhìn sản phẩm, một tác vụ chuyển đổi tốt phải có khả năng giải thích được trạng thái của từng đơn vị chuyển đổi và không gây nhân đôi dữ liệu khi cần thử lại. Kỹ thuật có thể sử dụng mã tác vụ, điểm tiếp tục và quy tắc ghi lặp an toàn để đạt mục tiêu này.

Cần phân biệt ba quyết định:

- **Tạm dừng mở rộng:** không chuyển thêm tổ chức, nhưng các tổ chức đã ổn định có thể tiếp tục dùng bản mới nếu an toàn.
- **Quay lại phiên bản cũ:** chuyển luồng sử dụng về hệ thống cũ theo phương án đã chuẩn bị.
- **Khôi phục dữ liệu:** phục hồi hoặc sửa dữ liệu để đạt trạng thái đúng, có thể cần một quy trình khác với đổi giao diện.

Quay lại giao diện cũ không tự đưa các thay đổi mới về dữ liệu cũ. Sau khi khách hàng đã tạo dữ liệu chỉ tồn tại trên hệ thống mới, việc quay lại có thể cần ánh xạ ngược, đồng bộ bổ sung hoặc khắc phục tiến về phía trước. Nếu cấu trúc cũ không biểu diễn được dữ liệu mới, phải công bố giới hạn đó trong quyết định chuyển đổi.

Một bản sao lưu chỉ hữu ích khi đội ngũ đã kiểm tra khôi phục được và hiểu nó bỏ sót khoảng thay đổi nào. Kế hoạch cần nói rõ mức gián đoạn chấp nhận được, lượng dữ liệu phát sinh có nguy cơ chưa được phục hồi, người quyết định và cách đối soát sau phục hồi. Không hứa “quay lại bất kỳ lúc nào” nếu chưa có phương án thực hiện.

## 4. Tổ chức chuyển đổi khách hàng theo mức độ sẵn sàng

### 4.1. Phân nhóm theo rủi ro công việc

Nên xem xét đồng thời:

- Mức độ quan trọng của sản phẩm trong hoạt động hằng ngày.
- Quy mô và độ phức tạp của dữ liệu.
- Tích hợp, cấu hình riêng và quy trình phê duyệt nội bộ.
- Năng lực quản trị, thời gian học và khả năng tiếp nhận thay đổi.
- Lịch kinh doanh nhạy cảm của khách hàng.
- Khả năng hỗ trợ trực tiếp và phương án phục hồi.

Nhóm đầu nên có rủi ro được kiểm soát và sẵn sàng hợp tác, nhưng không nên chỉ gồm những khách hàng dễ nhất. Sau đợt thăm dò ban đầu, cần các nhóm đại diện cho phụ thuộc thực tế trước khi kết luận sản phẩm đã sẵn sàng cho toàn bộ khách hàng.

### 4.2. Chọn chiến lược chuyển đổi

| Chiến lược | Khi đáng cân nhắc | Đánh đổi chính |
|---|---|---|
| Tự chọn chuyển sang bản mới | Công việc không quá nhạy cảm, đường quay lại rõ, khách hàng tự chuẩn bị được | Khó dự báo tiến độ; nhóm phụ thuộc bản cũ có thể ở lại rất lâu |
| Chuyển theo từng nhóm tổ chức | Có thể phân nhóm, đo lường và cô lập tác động | Phải vận hành nhiều trạng thái sản phẩm trong một thời gian |
| Chuyển có hỗ trợ riêng | Dữ liệu hoặc tích hợp phức tạp, rủi ro gián đoạn lớn | Tốn năng lực triển khai và chăm sóc khách hàng |
| Chuyển đồng loạt | Tính phụ thuộc bắt buộc hoặc không thể duy trì cùng tồn tại | Phạm vi ảnh hưởng lớn, yêu cầu chuẩn bị và phục hồi chặt chẽ |

Một tổ chức có thể cần được chuyển trọn vẹn dù toàn bộ cơ sở khách hàng được chia thành nhiều đợt. Cũng có thể dùng nhiều chiến lược cho các phân khúc khác nhau, miễn là không tạo ra quy tắc hỗ trợ khó hiểu.

### 4.3. Định nghĩa “sẵn sàng” cho từng tổ chức

Một hồ sơ sẵn sàng nên trả lời được:

- Dữ liệu đã qua kiểm tra trước chuyển đổi chưa? Còn ngoại lệ nào?
- Các tác vụ quan trọng và tích hợp đã được kiểm chứng với cấu hình thực tế chưa?
- Quản trị viên có hiểu những gì thay đổi và việc họ cần làm không?
- Người dùng quan trọng có được hướng dẫn và biết nơi nhận hỗ trợ không?
- Lịch chuyển đổi có phù hợp với hoạt động của tổ chức không?
- Có người phụ trách ở hai phía và kênh xử lý sự cố không?
- Đường phục hồi áp dụng được đến thời điểm nào, với giới hạn gì?

Gửi thông báo chỉ chứng minh rằng đội ngũ đã gửi. Nó không chứng minh đúng người đã hiểu hoặc đã hoàn tất chuẩn bị. Với tổ chức có rủi ro cao, có thể cần một bước xác nhận sẵn sàng cụ thể.

### 4.4. Truyền thông theo công việc và trách nhiệm

Thông báo chuyển đổi nên trả lời sáu câu hỏi: vì sao đổi, điều gì thay đổi, điều gì được giữ, khách hàng phải làm gì, mốc áp dụng đã xác nhận là khi nào, và cần liên hệ ai nếu có vấn đề.

Tách hướng dẫn theo vai trò:

- **Người quyết định hoặc chủ tài khoản:** tác động đến giá trị, hoạt động và cam kết dịch vụ.
- **Quản trị viên:** cấu hình, quyền, kiểm tra sẵn sàng và lịch chuyển.
- **Người quản lý tích hợp:** hợp đồng giao tiếp, môi trường thử và việc phải thay đổi.
- **Người dùng cuối:** tác vụ quen thuộc nằm ở đâu và thao tác mới khác gì.
- **Đội hỗ trợ:** dấu hiệu nhận biết lỗi, cách xác định trạng thái chuyển đổi và quy trình chuyển cấp.

Tài liệu hướng dẫn cần gắn với hành động cụ thể. Một video giới thiệu tính năng chung không thay thế được hướng dẫn hoàn tất tác vụ đang bị đổi cách làm.

## 5. Đặt cổng quyết định và đo đúng kết quả

### 5.1. Cổng quyết định phải có từ trước khi triển khai

Mỗi cổng gồm điều kiện, nguồn bằng chứng, người phê duyệt và hành động khi không đạt. Những điều kiện sau là ví dụ để thiết kế, không phải ngưỡng chuẩn cho mọi sản phẩm.

| Cổng | Ví dụ điều kiện | Không đạt thì làm gì? |
|---|---|---|
| Cho phép chạy thử | Có ánh xạ dữ liệu, danh sách ngoại lệ, môi trường thử và người xử lý | Bổ sung chuẩn bị, chưa dùng dữ liệu để chuyển thật |
| Cho phép chuyển nhóm đầu | Kiểm chứng tác vụ quan trọng, quyền, đối soát và diễn tập phục hồi đạt yêu cầu | Giữ nhóm ở bản cũ, xử lý thiếu sót |
| Cho phép mở rộng | Nhóm trước ổn định đủ thời gian quan sát, không còn sự cố chặn, năng lực hỗ trợ còn đủ | Tạm dừng nhóm tiếp theo, sửa và kiểm chứng lại |
| Cho phép đóng khả năng ghi ở bản cũ | Không còn khách hàng hoặc hệ thống phụ cần ghi; nguồn dữ liệu có thẩm quyền đã chuyển | Giữ cơ chế cần thiết trong thời hạn có chủ sở hữu |
| Cho phép ngừng vận hành bản cũ | Đã xử lý phụ thuộc còn lại, dữ liệu cần lưu có đường truy cập phù hợp, cam kết chuyển tiếp đã hoàn tất | Gia hạn có phạm vi hoặc thay đổi kế hoạch đã được duyệt |

Các điều kiện nghiêm trọng như lộ dữ liệu giữa hai tổ chức phải chặn triển khai dù tổng tỷ lệ thành công vẫn cao. Không gộp chúng vào một điểm trung bình để quyết định tiếp tục.

### 5.2. Đo trên nhiều mẫu số

Những chỉ số sau trả lời các câu hỏi khác nhau:

```text
Tỷ lệ bao phủ trên toàn bộ khách hàng
= Số tổ chức hoàn tất chuyển đổi / Tổng số tổ chức thuộc phạm vi chuyển đổi

Tỷ lệ hoàn tất trong nhóm đủ điều kiện
= Số tổ chức hoàn tất chuyển đổi / Số tổ chức đã đạt điều kiện để chuyển

Tỷ lệ hoàn tất đợt
= Số tổ chức đạt toàn bộ tiêu chí hoàn tất / Số tổ chức bắt đầu đợt

Tỷ lệ tiếp nhận công việc cốt lõi
= Số tổ chức đạt tiêu chí sử dụng cốt lõi trong cửa sổ quan sát
  / Số tổ chức đã chuyển và có đủ thời gian quan sát
```

Trong bài này, “hoàn tất chuyển đổi” ở ba tỷ lệ tiến độ được tính khi tổ chức đạt gói nghiệm thu di chuyển: dữ liệu, quyền và kịch bản tác vụ trước bàn giao đã được kiểm chứng. Đây chưa phải kết luận tiếp nhận trong sử dụng thực tế. Cổng tiếp nhận được đánh giá riêng sau cửa sổ quan sát; nếu tổ chức chưa đạt gói nghiệm thu ban đầu thì chưa được đưa vào tử số hoàn tất.

Tử số và mẫu số phải cùng phạm vi, cùng thời điểm chốt và không đếm lặp tổ chức. Luôn công bố số tuyệt đối cùng tỷ lệ. Nếu mẫu số bằng không, ghi chưa có dữ liệu phù hợp thay vì báo tỷ lệ thành công.

Chỉ báo cáo tỷ lệ trong nhóm đủ điều kiện có thể che khuất những khách hàng bị mắc kẹt. Vì vậy cần thêm số tổ chức chưa đủ điều kiện, lý do chặn, tuổi của ngoại lệ và người chịu trách nhiệm xử lý.

### 5.3. Theo dõi giá trị, rủi ro và chi phí chuyển đổi

Một bảng theo dõi gọn có thể chia thành bốn lớp:

- **Dữ liệu và an toàn:** bản ghi chưa đối soát, quyền sai, dữ liệu bị thiếu hoặc lẫn tổ chức, mức trễ đồng bộ.
- **Độ tin cậy vận hành:** tác vụ lỗi, gián đoạn, thời gian xử lý ngoại lệ, lượng việc hỗ trợ còn tồn.
- **Khả năng tiếp nhận và giá trị:** hoàn thành công việc cốt lõi, thời gian hoàn thành, tiếp tục sử dụng qua chu kỳ phù hợp, kết quả nghiệp vụ mà bản mới muốn cải thiện.
- **Sức khỏe chuyển tiếp:** chi phí vận hành hai phiên bản, tỷ lệ phụ thuộc bản cũ còn lại, chi phí hỗ trợ mỗi tổ chức và số ngoại lệ quá hạn.

Chọn chu kỳ quan sát theo nhịp sử dụng. Một tính năng dùng hằng tháng không thể được xác nhận tiếp nhận đầy đủ chỉ sau vài ngày. So sánh với đường cơ sở trước chuyển đổi và phân tích theo nhóm có độ phức tạp tương tự. Khách hàng tự nguyện thử sớm thường khác khách hàng chuyển sau; kết quả của họ chưa đủ để khẳng định hiệu quả cho mọi phân khúc.

Đăng nhập thành công là một tín hiệu kỹ thuật, không phải bằng chứng rằng khách hàng đã tiếp tục được công việc hay đã nhận giá trị mới.

## 6. Phối hợp thực thi và xử lý khi kế hoạch lệch hướng

### 6.1. Phân trách nhiệm theo quyết định

PM không cần tự thiết kế công cụ di chuyển, nhưng cần bảo đảm các rủi ro ảnh hưởng đến giá trị và lộ trình có người xử lý.

| Vai trò | Trách nhiệm tiêu biểu |
|---|---|
| PM | Mục tiêu, phạm vi, ưu tiên, tiêu chí thành công, đánh đổi và quyết định mở rộng trong phạm vi được giao |
| Kỹ thuật và dữ liệu | Ánh xạ kỹ thuật, cơ chế chuyển, kiểm chứng, giám sát và phương án phục hồi |
| Thiết kế và nghiên cứu | Tác vụ cốt lõi, khả năng học, điểm vướng và kiểm chứng trải nghiệm |
| Chăm sóc khách hàng và hỗ trợ | Mức độ sẵn sàng, hướng dẫn, xử lý câu hỏi và thu thập vấn đề theo nhóm |
| Vận hành và người phụ trách sự cố | Điều phối khi triển khai, phân loại sự cố, hành động an toàn và cập nhật trạng thái |
| Người phụ trách bảo mật hoặc cam kết dịch vụ | Rà soát quyền, dữ liệu nhạy cảm và nghĩa vụ thuộc chuyên môn tương ứng |

Cần nêu tên người thực hiện thực tế trong kế hoạch nội bộ, không chỉ tên phòng ban. Quyền quyết định tiếp tục, tạm dừng hoặc quay lại phải được ủy quyền trước, đặc biệt khi PM hoặc trưởng nhóm không có mặt.

### 6.2. Viết hướng dẫn thực thi cho mỗi đợt

Một hướng dẫn thực thi nên đủ để người được phân công biết:

1. Đợt này chuyển những tổ chức nào và loại trừ tổ chức nào.
2. Điều kiện bắt đầu và bằng chứng đã kiểm tra.
3. Trình tự thao tác, mốc đổi nguồn ghi và điểm không còn quay lại đơn giản.
4. Người theo dõi các chỉ báo và người xác nhận kết quả.
5. Điều kiện dừng, cô lập phạm vi ảnh hưởng và phục hồi.
6. Nội dung cần báo cho khách hàng theo tình huống.
7. Cách ghi nhận ngoại lệ và thời điểm bàn giao sau đợt.

Khi có sự cố, ưu tiên bảo vệ dữ liệu và khả năng vận hành. Một luồng xử lý hợp lý là dừng mở rộng, xác định tổ chức bị ảnh hưởng, cô lập thao tác có thể làm tăng thiệt hại, chọn phương án phục hồi đã kiểm chứng rồi mới khôi phục triển khai. Không chạy lại toàn bộ tác vụ chỉ để làm tỷ lệ hoàn tất trông tốt hơn khi chưa biết lỗi có gây ghi trùng hay không.

Nhật ký quyết định cần lưu điều gì đã quan sát, quyết định nào được đưa ra, ai chịu trách nhiệm và khi nào sẽ đánh giá lại. Đây là căn cứ điều chỉnh lộ trình, không chỉ là tài liệu báo cáo sau sự cố.

### 6.3. Không để giai đoạn cùng tồn tại kéo dài vô hạn

Vận hành hai phiên bản thường làm tăng công sức phát triển, kiểm thử, hỗ trợ và giải thích cho khách hàng. Tuy nhiên, đóng bản cũ quá sớm có thể gây gián đoạn hoặc mất niềm tin.

PM cần quản lý phần chuyển tiếp như một hạng mục sản phẩm có mục tiêu, ngân sách, chủ sở hữu và tiêu chí kết thúc. Với mỗi ngoại lệ, ghi rõ lý do, số khách hàng ảnh hưởng, giải pháp tạm, kế hoạch gỡ chặn và lần xem xét tiếp theo. Gia hạn không có người chịu trách nhiệm chỉ chuyển rủi ro sang tương lai.

Việc kết thúc có thể cần tách thành nhiều mốc: ngừng nhận khách hàng mới ở bản cũ, ngừng thay đổi dữ liệu, giữ chế độ chỉ đọc trong phạm vi cần thiết, xử lý dữ liệu lưu giữ rồi mới ngừng hạ tầng. Thời hạn cụ thể phải dựa vào nhu cầu và cam kết thật, không tự áp dụng một lịch chung cho mọi sản phẩm.

## 7. Sản phẩm mẫu: thay đổi mô hình không gian làm việc

Tất cả tên, số liệu và ngưỡng trong tình huống sau là giả định để học cách ra quyết định.

### 7.1. Bối cảnh và giả thuyết giá trị

Một sản phẩm quản lý yêu cầu hỗ trợ muốn thay mô hình “mỗi tổ chức chỉ có một hộp thư” bằng “mỗi tổ chức có nhiều không gian làm việc”. Giả thuyết là các nhóm hỗ trợ có thể phân công rõ hơn và giảm thao tác chuyển yêu cầu nhầm nhóm.

Sản phẩm có 200 tổ chức thuộc phạm vi chuyển đổi, được chia thành ba nhóm không trùng nhau:

| Nhóm | Tổng số tổ chức | Đủ điều kiện ở thời điểm lập kế hoạch | Chưa đủ điều kiện |
|---|---:|---:|---:|
| Cấu hình chuẩn | 140 | 140 | 0 |
| Có tích hợp bên ngoài | 40 | 30 | 10 |
| Có cấu hình riêng phức tạp | 20 | 0 | 20 |
| **Tổng** | **200** | **170** | **30** |

Mười tổ chức có tích hợp bị chặn vì tích hợp vẫn giả định một tổ chức chỉ có một hộp thư. Hai mươi tổ chức cấu hình riêng cần xác nhận lại quy tắc quyền. Không được coi 30 tổ chức này là nằm ngoài trách nhiệm của kế hoạch chỉ để tăng tỷ lệ chuyển đổi.

### 7.2. Kế hoạch đợt đầu và các cam kết

Nhóm chọn 10 tổ chức cấu hình chuẩn để thử có kiểm soát. Đây là bước kiểm tra cơ chế trước, chưa đại diện cho nhóm có tích hợp hoặc cấu hình riêng.

Các cam kết của đợt:

- Mỗi yêu cầu cũ được gắn vào một không gian mặc định theo quy tắc đã thống nhất.
- Mã yêu cầu, bình luận, tệp và lịch sử vẫn truy vết được.
- Không ai nhận thêm quyền ngoài phạm vi được phê duyệt.
- Không gian mới không làm thay đổi chủ sở hữu dữ liệu giữa các tổ chức.
- Đơn vị chuyển đổi là cả tổ chức, không chia người dùng trong cùng tổ chức sang hai mô hình ghi dữ liệu khác nhau.

Điều kiện mở rộng đã được chốt trước khi chạy: tất cả tổ chức của đợt phải hoàn tất đối soát dữ liệu, không còn sự cố chặn, ít nhất 90% tổ chức đủ thời gian quan sát đạt tiêu chí công việc cốt lõi, và thời gian hoàn thành tác vụ trung vị không tăng quá 20% so với đường cơ sở. Cửa sổ quan sát giả định là bảy ngày vì đây là nhóm sử dụng tác vụ hằng ngày.

Tiêu chí công việc cốt lõi được định nghĩa cho tình huống này là tổ chức có người dùng đại diện hoàn tất chuỗi nhận yêu cầu, phân công và đóng một yêu cầu hợp lệ trên bản mới trong cửa sổ quan sát. Tiêu chí này dùng để phát hiện cản trở ban đầu; đội ngũ vẫn phải theo dõi việc sử dụng tiếp tục sau đó.

### 7.3. Kết quả cần diễn giải, không chỉ tô màu xanh

Đợt đầu có tổng cộng 50.000 yêu cầu. Công cụ tự động xử lý được 49.995 yêu cầu, còn 5 yêu cầu không ánh xạ được danh mục cũ.

```text
Tỷ lệ xử lý tự động ở lượt đầu
= 49.995 / 50.000 × 100%
= 99,99%
```

Tỷ lệ cao này không đủ để tuyên bố dữ liệu hoàn tất. Năm yêu cầu còn lại phải được ghi nhận, xác minh ý nghĩa danh mục và xử lý theo quy tắc được người có thẩm quyền duyệt. Không được tự gán một danh mục bất kỳ để làm đủ số lượng.

Giả sử sau xử lý ngoại lệ, cả 10 tổ chức đạt toàn bộ điều kiện đối soát, kiểm tra quyền và kịch bản tác vụ trước bàn giao. Khi đó:

- Tỷ lệ hoàn tất của đợt là 10/10 = 100%.
- Tỷ lệ hoàn tất trong nhóm đủ điều kiện tại mốc chốt, giả định nhóm này vẫn là 170 tổ chức, là 10/170 ≈ 5,88%.
- Tỷ lệ bao phủ trên toàn bộ phạm vi là 10/200 = 5%.
- Vẫn còn 30 tổ chức chưa đủ điều kiện, chưa có bằng chứng chúng chuyển được an toàn.

Sau bảy ngày, cả 10 tổ chức đều đủ thời gian quan sát nhưng chỉ 8 tổ chức đạt tiêu chí công việc cốt lõi. Trung vị thời gian hoàn thành tác vụ tăng từ 50 giây ở đường cơ sở lên 65 giây trên bản mới, với cùng định nghĩa tác vụ và cách ghi nhận.

```text
Tỷ lệ tiếp nhận công việc cốt lõi = 8 / 10 × 100% = 80%

Mức tăng trung vị thời gian tác vụ
= (65 − 50) / 50 × 100%
= 30%
```

Cả điều kiện tiếp nhận tối thiểu 90% và giới hạn tăng thời gian 20% đều không đạt. Quyết định hợp lý là chưa mở rộng đợt tiếp theo, dù việc chuyển dữ liệu đã hoàn tất. Các tổ chức đã chuyển có thể tiếp tục dùng bản mới nếu an toàn và có hỗ trợ phù hợp; việc tạm dừng mở rộng không tự động có nghĩa phải quay tất cả về bản cũ.

### 7.4. Dùng phát hiện để điều chỉnh lộ trình

Đội ngũ cần tìm hiểu vì sao hai tổ chức chưa hoàn thành tác vụ và vì sao thời gian tăng. Có thể nguyên nhân nằm ở vị trí nút phân công mới, quyền cấu hình chưa phù hợp hoặc yêu cầu chọn không gian làm việc gây thêm bước. Đây là các giả thuyết cần kiểm chứng, chưa phải kết luận từ hai tỷ lệ trên.

Nếu xác nhận một bước chọn mặc định khó hiểu là nguyên nhân, PM có thể ưu tiên sửa bước đó và hướng dẫn ngay trong tác vụ trước các tính năng mới ít cấp thiết. Sau sửa, phải thu thập lại bằng chứng ở cửa sổ quan sát phù hợp và ghi rõ đó là kết quả của phiên bản nào. Không trộn số trước và sau sửa để tạo một tỷ lệ chung khó diễn giải.

Đồng thời, nhóm vẫn phải tiếp tục gỡ chặn 30 tổ chức còn lại. Kết quả tốt hơn ở nhóm cấu hình chuẩn không thay thế được kiểm chứng hợp đồng tích hợp và quy tắc quyền của hai nhóm phức tạp.

### 7.5. Đầu ra hoàn chỉnh: phiếu quyết định và quy tắc nghiệm thu

Phiếu dưới đây là sản phẩm làm việc mẫu của PM, không phải thông báo đã gửi cho khách hàng. Các vai trò là phân công giả định trong tình huống; khi áp dụng thật phải điền người được ủy quyền cụ thể.

| Trường | Nội dung đã chốt trong ví dụ |
|---|---|
| Quyết định tại cuối cửa sổ bảy ngày | **Tạm dừng mở rộng**, chưa chuyển thêm tổ chức |
| Phạm vi | Đợt đầu gồm 10 tổ chức chuẩn; tổng phạm vi 200; đủ điều kiện 170 tại cùng mốc chốt; 30 tổ chức vẫn có hồ sơ chặn |
| Bằng chứng nghiệm thu di chuyển | 49.995/50.000 yêu cầu xử lý tự động; 5 ngoại lệ đã được duyệt ánh xạ, xử lý và đối soát lại theo giả định ở mục 7.3; 10/10 tổ chức đạt kiểm tra dữ liệu, quyền và tác vụ trước bàn giao |
| Bằng chứng công việc | 8/10 tổ chức đạt chuỗi tác vụ, bằng 80% so với cổng 90%; trung vị 65 giây so với 50 giây, tăng 30% so với giới hạn 20% |
| Xử lý nhóm đang dùng bản mới | Tiếp tục phục vụ nếu an toàn, có hỗ trợ; không tự động quay về dữ liệu cũ chỉ vì cổng mở rộng thất bại |
| Việc ưu tiên | Thiết kế/nghiên cứu cùng hỗ trợ quan sát hai tổ chức chưa đạt và truy vết bước làm chậm; kỹ thuật sửa vấn đề đã kiểm chứng; PM ưu tiên phần gỡ cản trở trước tính năng ít cấp thiết |
| Gỡ chặn nhóm còn lại | Kỹ thuật tích hợp kiểm chứng mô hình nhiều không gian cho 10 tổ chức; người phụ trách quyền cùng quản trị viên xác nhận cấu hình của 20 tổ chức còn lại |
| Người quyết định và cập nhật | PM được ủy quyền quyết định mở rộng; người điều phối sự cố được quyền dừng ngay khi có rủi ro dữ liệu; hỗ trợ chuẩn bị hướng dẫn theo vai trò và cập nhật nhóm bị ảnh hưởng theo kế hoạch đã duyệt |
| Lần xét lại | Sau khi sửa đã được kiểm chứng và hoàn thành cửa sổ bảy ngày mới cho nhóm quan sát của phiên bản sửa; lưu riêng số trước/sau sửa, không đổi ngưỡng hậu nghiệm |
| Điều kiện mở lại | Tất cả đối soát và quyền đạt; không còn sự cố chặn; tiếp nhận ≥ 90%; thời gian trung vị tăng ≤ 20% với đường cơ sở tương ứng; nhóm tiếp theo sẵn sàng và hỗ trợ xác nhận đủ năng lực |
| Kết thúc bản cũ | Chưa được phê duyệt; còn phụ thuộc phải kiểm kê và gỡ bỏ, chưa dùng thành công của nhóm chuẩn để kết luận cho cả 200 tổ chức |

**Bảng quyết định vận hành:** xét từ trên xuống, lấy dòng khớp đầu tiên. Các cổng số dưới đây chỉ áp dụng cho tình huống giả định này.

| Ưu tiên | Điều kiện quan sát | Quyết định và bằng chứng cần lưu |
|---|---|---|
| 1 | Có lộ dữ liệu, sai cách ly tổ chức hoặc sự cố chặn đang mở | Dừng mở rộng ngay, cô lập phạm vi và kích hoạt quy trình sự cố; chỉ phục hồi theo phương án đã kiểm chứng, lưu dữ liệu phát sinh để không làm mất thay đổi mới |
| 2 | Còn ngoại lệ chưa giải quyết hoặc chưa đạt đối soát | Chưa công bố tổ chức bị ảnh hưởng hoàn tất; xử lý, duyệt và đối soát lại trước khi xét tiếp |
| 3 | Chưa đủ cửa sổ quan sát hoặc thiếu bằng chứng bắt buộc | Giữ trạng thái chờ, không suy diễn thành đạt; ghi rõ dữ liệu thiếu và người bổ sung |
| 4 | Tiếp nhận dưới 90% hoặc thời gian trung vị tăng trên 20% | Tạm dừng mở rộng, điều tra theo tác vụ và phiên bản; không tự động quay lại mọi tổ chức |
| 5 | Các cổng trên đạt, nhóm tiếp theo sẵn sàng, hỗ trợ xác nhận đủ năng lực | PM phê duyệt đúng đợt tiếp theo đã định danh, không phê duyệt vô điều kiện toàn bộ khách hàng |
| 6 | Các chỉ số đạt nhưng nhóm tiếp theo hoặc hỗ trợ chưa sẵn sàng | Chờ gỡ chặn sẵn sàng; kết quả nhóm trước không thay thế được phụ thuộc của nhóm sau |

**Tiêu chí nghiệm thu Given–When–Then** cho cam kết tương thích và biên:

| Mã | Given: điều kiện có sẵn | When: hành động | Then: kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | Một yêu cầu cũ có danh mục chưa ánh xạ | Chạy lượt chuyển của tổ chức | Yêu cầu nằm trong hồ sơ ngoại lệ có chủ sở hữu, không tự gán danh mục; tổ chức chưa được đánh dấu hoàn tất cho đến khi ánh xạ được duyệt và đối soát lại đạt |
| AC-02 | Một liên kết yêu cầu cũ và hai người, một người đúng quyền, một người khác tổ chức | Mỗi người mở liên kết sau chuyển đổi | Người đúng quyền đến đúng yêu cầu và lịch sử; người sai quyền không thấy nội dung, tiêu đề hoặc tệp nhạy cảm |
| AC-03 | Lượt chuyển đã ghi một phần dữ liệu rồi gián đoạn, có mã tác vụ và điểm tiếp tục | Người vận hành chạy tiếp theo hướng dẫn | Không nhân đôi yêu cầu, bình luận hoặc tệp; kết quả đối soát chỉ ghi nhận mỗi đối tượng hợp lệ một lần |
| AC-04 | Khách hàng đã tạo dữ liệu chỉ tồn tại ở bản mới và bản cũ không biểu diễn được | Xuất hiện đề nghị quay lại bản cũ | Dừng quyết định quay lại tự động; bảo toàn dữ liệu mới, đánh giá ánh xạ ngược hoặc sửa tiến về trước và yêu cầu người được ủy quyền duyệt phương án có giới hạn rõ ràng |

**Ba lựa chọn thiết kế và lý do:**

1. **Chuyển nguyên tổ chức:** giữ dữ liệu dùng chung và quyền trong cùng một mô hình ghi, tránh chia đôi quy trình giữa các thành viên. Việc cô lập theo tổ chức vẫn phải được kiểm chứng, không chỉ dựa vào cách chia đợt.
2. **Tách trạng thái dữ liệu và giá trị sử dụng:** phiếu vẫn ghi 10/10 hoàn tất dữ liệu nhưng không cho mở rộng vì hai cổng công việc thất bại. Cách tách này giữ trung thực tiến độ và đưa ưu tiên về cản trở thật của khách hàng.
3. **Cổng có thứ tự và hành động riêng:** sự cố dữ liệu luôn được xét trước chỉ số tiếp nhận; chờ bằng chứng khác với thất bại, và tạm dừng mở rộng khác với quay lại. Nhờ đó đội ngũ không lấy tỷ lệ trung bình để bỏ qua ngoại lệ nguy hiểm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo “chuyển xong” vì số dòng nguồn và đích bằng nhau | Không đối chiếu ngữ nghĩa, quan hệ và quyền; dữ liệu đủ lượng nhưng sai chủ hoặc sai trạng thái | Đối soát theo loại và tổ chức, kiểm tra quan hệ, trạng thái, tệp và quyền; chỉ đóng hoàn tất khi các lớp bằng chứng đã đạt |
| Giữ tên trường nhưng đổi ý nghĩa mà không coi là thay đổi phá vỡ | Tích hợp vẫn nhận thông điệp hợp lệ nhưng báo cáo hoặc tự động hóa xử lý sai | Ghi hợp đồng ngữ nghĩa và kịch bản kiểm chứng; dùng phiên bản/ánh xạ hoặc chuyển tiếp có kiểm soát thay vì đổi âm thầm |
| Tự gán danh mục bất kỳ cho bản ghi lỗi để đạt 100% | Che mất ngoại lệ và có thể làm sai báo cáo, ưu tiên xử lý hoặc quyền | Giữ mã bản ghi, lý do chặn và người duyệt; sửa quy tắc, chạy lại an toàn và đối soát trước khi tăng tử số hoàn tất |
| Chỉ công bố tỷ lệ trên nhóm đủ điều kiện rồi bỏ 30 khách hàng bị chặn | Mẫu số chọn lọc làm tiến độ đẹp hơn nhưng không phản ánh phạm vi trách nhiệm | Công bố đồng thời tỷ lệ theo đợt, nhóm đủ điều kiện và toàn phạm vi; kèm số tuyệt đối, mốc chốt và hồ sơ gỡ chặn |
| Thấy khách hàng đăng nhập được là kết luận đã tiếp nhận | Đăng nhập chưa chứng minh hoàn thành công việc; dễ mở rộng khi người dùng còn mắc kẹt | Định nghĩa chuỗi tác vụ cốt lõi và cửa sổ quan sát theo nhịp sử dụng; kết hợp số liệu tác vụ với quan sát và phản hồi |
| Khi có lỗi chỉ đổi giao diện hoặc trỏ về bản cũ | Bản cũ có thể thiếu dữ liệu mới hoặc không biểu diễn được cấu trúc mới; quay lại có thể làm mất thay đổi | Diễn tập phục hồi, ghi rõ điểm giới hạn; kiểm kê phần thay đổi sau chuyển, xác minh đồng bộ ngược hoặc sửa tiến về trước trước khi quyết định |
| Tắt đường ghi cũ vì đã đến ngày ra mắt | Bỏ sót tích hợp định kỳ hoặc tác vụ nền; công việc khách hàng bị gián đoạn dù màn hình mới ổn | Kiểm kê phụ thuộc theo chu kỳ thực, xác nhận chủ sở hữu và không còn nguồn ghi cần thiết; tách mốc đóng ghi, chỉ đọc và ngừng hạ tầng |

## Bài thực hành

Các dữ kiện dưới đây là giả định. Bài 1–3 là ba ca độc lập; bài 4 dùng riêng sản phẩm mẫu ở mục 7, không cộng dồn số giữa các bài.

### Bài 1. Viết cam kết tương thích có thể kiểm chứng

**Đầu vào:** API tạo yêu cầu đang cho phép bỏ trống trường nhóm xử lý và tự gán “Chung”. Bản mới đề xuất bắt buộc truyền trường này. Một bộ đọc cũ chỉ chấp nhận trạng thái `open` hoặc `closed`, trong khi bản mới định thêm `waiting` vào phản hồi. Sản phẩm phải giữ khách hàng tích hợp cũ hoạt động trong giai đoạn chuyển tiếp đã thỏa thuận.

**Đầu ra:** Lập bảng hai thay đổi, nêu rủi ro tương thích ngược/xuôi theo thành phần đang xét và phương án chuyển tiếp. Viết hai tiêu chí Given–When–Then, mỗi thay đổi một tiêu chí, có kết quả quan sát được; không chỉ ghi “không ảnh hưởng khách hàng”.

### Bài 2. Đọc bảng tiến độ mà không đổi mẫu số

**Đầu vào:** Tại cùng mốc chốt có 120 tổ chức trong phạm vi, 90 tổ chức đủ điều kiện, một đợt bắt đầu với 20 tổ chức và 18 tổ chức đạt gói nghiệm thu di chuyển nêu ở mục 5.2. Trong 18 tổ chức này chỉ 15 tổ chức đã đủ cửa sổ bảy ngày; 12 trong số 15 đạt chuỗi tác vụ cốt lõi trong sử dụng thực tế. Ba tổ chức còn lại mới dùng được ba ngày. Một nhóm phụ mới mở có 0 tổ chức đủ thời gian quan sát.

**Đầu ra:** Tính bốn tỷ lệ: hoàn tất đợt, hoàn tất trong nhóm đủ điều kiện, bao phủ toàn phạm vi và tiếp nhận công việc. Kèm tử số/mẫu số và nêu cách báo cáo nhóm phụ có mẫu số bằng 0. Viết một câu cảnh báo về ba tổ chức chưa đủ thời gian quan sát.

### Bài 3. Quyết định tại biên phục hồi

**Đầu vào:** Một tổ chức đã chuyển nguồn ghi sang bản mới. Sau chuyển, người dùng tạo 40 yêu cầu, trong đó 6 yêu cầu nằm ở không gian làm việc thứ hai mà mô hình cũ không biểu diễn được. Một tích hợp vẫn ghi vào bản cũ, chưa biết có bao nhiêu thay đổi phát sinh. Chưa phát hiện lộ dữ liệu; có lỗi phân công gây gián đoạn tác vụ. Kế hoạch phục hồi hiện tại chỉ được diễn tập trước thời điểm đổi nguồn ghi.

**Đầu ra:** Viết quyết định gồm bốn phần: việc dừng ngay, dữ liệu phải bảo toàn/kiểm kê, bằng chứng cần có để chọn quay lại hoặc sửa tiến về trước, và thông tin phải có trong cập nhật cho khách hàng. Chỉ rõ ai có quyền duyệt, không mặc định quay lại an toàn hoặc tự xóa dữ liệu mới.

### Bài 4. Tổng hợp đề xuất chuyển đổi sản phẩm

**Đầu vào:** Dùng riêng tình huống ở mục 7: 200 tổ chức, 170 đủ điều kiện; đợt đầu 10 tổ chức; 5/50.000 yêu cầu từng cần xử lý ngoại lệ; sau xử lý 10/10 đạt đối soát, quyền và tác vụ trước bàn giao; sau bảy ngày 8/10 đạt tác vụ trong sử dụng thực tế, trung vị tăng từ 50 lên 65 giây. Cổng mở rộng là tiếp nhận ≥ 90%, mức tăng thời gian ≤ 20%, cùng các điều kiện dữ liệu, sự cố và sẵn sàng đã nêu.

**Đầu ra:** Chuẩn bị đề xuất quyết định ngắn cho cuộc họp chuyển đổi, gồm:

1. Nêu rõ có mở đợt tiếp theo không và dùng bằng chứng nào.
2. Chọn ba cam kết tương thích có khả năng chặn chuyển đổi nếu không đạt.
3. Xác định cách xử lý 5 yêu cầu không ánh xạ tự động mà không che giấu dữ liệu chưa hoàn tất.
4. Nêu dữ liệu cần thu thập trước khi mở rộng sang nhóm có tích hợp.
5. Đưa ra điều kiện để có thể ngừng khả năng ghi trên bản cũ.

Không tự giả định 30 tổ chức bị chặn đã sẵn sàng, không thay đổi mẫu số để làm đẹp tiến độ và không xem thời gian tác vụ tăng là bằng chứng duy nhất về nguyên nhân.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Thay đổi bắt buộc trường mới làm khách gọi cũ bị từ chối, nên phá tương thích ngược của API mới với yêu cầu cũ. Giữ hành vi mặc định “Chung” cho hợp đồng cũ, hoặc chuyển sang hợp đồng mới có kế hoạch trước khi bắt buộc trường. Thêm `waiting` khiến bộ đọc cũ không xử lý được phản hồi mới, tức bộ đọc thiếu khả năng tương thích xuôi; đồng thời dịch vụ không thể coi thay đổi này là an toàn với khách cũ. Cần trì hoãn phát trạng thái mới cho khách cũ hoặc dùng hợp đồng/ánh xạ đã duyệt bảo toàn ý nghĩa, không ép `waiting` thành `closed` một cách tùy tiện.

- Given khách đang dùng hợp đồng cũ và không truyền nhóm, When tạo yêu cầu trong giai đoạn chuyển tiếp, Then yêu cầu vẫn được tạo ở “Chung” với quyền đúng như trước; không bị từ chối vì thiếu trường mới.
- Given bộ đọc cũ chỉ hỗ trợ hai trạng thái và hợp đồng cũ còn hiệu lực, When nhận phản hồi từ dịch vụ mới, Then phản hồi tuân theo hợp đồng cũ với ý nghĩa đã được duyệt và bộ đọc xử lý thành công. Nếu chưa thiết kế được biểu diễn đúng cho `waiting`, chưa bật thay đổi đó cho nhóm này.

Hai tiêu chí nêu cả hành vi lẫn phạm vi hợp đồng vì chỉ giữ tên trường hoặc kiểu chuỗi không bảo đảm tương thích.

**Bài 2.** Hoàn tất đợt = 18/20 = **90%**; trong nhóm đủ điều kiện = 18/90 = **20%**; bao phủ = 18/120 = **15%**; tiếp nhận = 12/15 = **80%**. Nhóm phụ có mẫu số 0 phải báo “chưa có tổ chức đủ thời gian quan sát”, không báo 0% hoặc 100%. Ba tổ chức mới dùng ba ngày được báo riêng là chờ đủ cửa sổ, chưa tính là thất bại hay thành công trong tỷ lệ tiếp nhận, vì chúng chưa có cơ hội quan sát tương đương 15 tổ chức kia. Hai tổ chức chưa hoàn tất trong đợt và 30 tổ chức chưa đủ điều kiện cũng cần chủ sở hữu xử lý, không biến mất khỏi báo cáo.

**Bài 3.** Một phương án hợp lệ:

1. Dừng mở rộng và phối hợp kỹ thuật cô lập đường ghi cũ trong phạm vi được duyệt để không tiếp tục phân kỳ; giữ dịch vụ an toàn ở phạm vi có thể phục vụ. Không trỏ toàn bộ về bản cũ chỉ để hết lỗi giao diện.
2. Bảo toàn 40 yêu cầu mới cùng lịch sử, tệp và quyền; đánh dấu riêng 6 yêu cầu không biểu diễn được ở mô hình cũ. Kiểm kê thay đổi trên cả hai phía từ mốc chuyển nguồn ghi, kể cả xóa/sửa và dữ liệu do tích hợp tạo; chưa biết số lượng thì ghi rõ chưa biết.
3. Người điều phối sự cố cùng kỹ thuật đánh giá phạm vi; người được ủy quyền duyệt phục hồi phải có bằng chứng đối soát chênh lệch, kiểm thử quyền, bảo toàn ngữ nghĩa và diễn tập phương án ở trạng thái có dữ liệu mới. Nếu không thể ánh xạ 6 yêu cầu an toàn, ưu tiên đánh giá sửa tiến về trước; bản diễn tập trước đổi nguồn ghi không chứng minh quay lại hiện tại an toàn.
4. Cập nhật cần nêu tác vụ bị ảnh hưởng, phạm vi đã xác minh, điều đã/chưa biết về dữ liệu, hành động an toàn khách hàng nên làm, đầu mối hỗ trợ và mốc cập nhật tiếp theo do người phụ trách xác nhận. Không hứa thời gian khắc phục hoặc mất dữ liệu bằng 0 khi chưa kiểm chứng.

**Bài 4.** Một đề xuất tốt có các ý sau:

- **Chưa mở rộng:** tỷ lệ tiếp nhận là 80%, thấp hơn 90%; thời gian tác vụ tăng 30%, vượt giới hạn 20%. Hai cổng đã đặt trước đều không đạt dù dữ liệu đợt đầu đã hoàn tất.
- **Cam kết trọng yếu:** dữ liệu đúng tổ chức và đúng quyền; yêu cầu cùng lịch sử, tệp và liên kết truy vết được; tác vụ hoặc tích hợp thiết yếu hoạt động theo ý nghĩa đã cam kết. Đây là điều kiện bảo vệ công việc chứ không chỉ là tiện ích mới.
- **Ngoại lệ dữ liệu:** giữ danh sách 5 yêu cầu, xác minh nguyên nhân, có người duyệt ánh xạ và đối soát lại. Chỉ công bố hoàn tất sau khi xử lý đạt yêu cầu; trong giả định cuối ca, bước này đã xong nên không tiếp tục gọi chúng là ngoại lệ đang mở.
- **Bằng chứng cho tích hợp:** kiểm kê tích hợp thực, xác nhận cách biểu diễn không gian làm việc, thử luồng gửi nhận và xử lý lỗi, chỉ định người chịu trách nhiệm và kiểm tra nguồn ghi còn sót. Nhóm chuẩn thành công không chứng minh tích hợp sẵn sàng.
- **Điều kiện đóng ghi bản cũ:** không còn khách hàng, tích hợp hoặc tác vụ nền phụ thuộc đường ghi cũ; dữ liệu đích đã đối soát; đã xác nhận nguồn dữ liệu có thẩm quyền; giới hạn phục hồi được chấp thuận; đội hỗ trợ sẵn sàng và các cam kết chuyển tiếp liên quan đã được xử lý. Chưa đủ bằng chứng thì chưa phê duyệt đóng ghi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ nguyên số lượng bản ghi chưa đủ để kết luận di chuyển dữ liệu đúng?
2. Tương thích ngược có tự bảo đảm tương thích xuôi không? Hãy nêu một phản ví dụ ngắn.
3. Tạm dừng mở rộng khác quay lại phiên bản cũ ở điểm nào?
4. Vì sao phải công bố cả tiến độ trên toàn phạm vi lẫn trên nhóm đủ điều kiện?
5. Điều gì sai khi dùng ba ngày quan sát để kết luận một tác vụ chỉ thực hiện cuối tháng đã được tiếp nhận?
6. Vì sao không được lấy tỷ lệ tiếp nhận cao để bù cho một trường hợp dữ liệu lẫn tổ chức?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Số lượng không kiểm chứng ý nghĩa, quan hệ, nội dung hoặc quyền. Cần thêm đối soát nghiệp vụ, tệp, lịch sử và tác vụ đầu cuối vì hai tập dữ liệu bằng số dòng vẫn có thể sai chủ sở hữu.
2. Không. Bản mới có thể đọc dữ liệu cũ nhưng bộ đọc cũ không hiểu một trạng thái mới được thêm; hai chiều phụ thuộc khả năng của thành phần nhận và hợp đồng cụ thể.
3. Tạm dừng mở rộng chỉ chặn chuyển thêm khách hàng. Quay lại đổi luồng sử dụng về bản cũ và cần xử lý cả dữ liệu mới phát sinh, nên không phải hành động mặc định mỗi khi cổng mở rộng không đạt.
4. Nhóm đủ điều kiện phản ánh tiến độ trong phần đang chuyển được; toàn phạm vi cho thấy trách nhiệm còn lại. Chỉ số thứ nhất có thể tăng bằng cách thu hẹp mẫu số dù khách hàng bị chặn không được gỡ khó khăn nào.
5. Chưa quan sát đến chu kỳ tác vụ nên chưa có cơ hội đo tương đương. Cần đợi cửa sổ phù hợp hoặc ghi rõ chỉ kiểm chứng thử nghiệm, không kết luận tiếp nhận thực tế từ việc chưa xuất hiện lỗi.
6. Sai cách ly tổ chức vi phạm cam kết dữ liệu và cần xử lý độc lập. Tỷ lệ trung bình không xóa tác hại của ngoại lệ này, nên cổng an toàn phải chặn trước cổng tăng trưởng sử dụng.

</details>

## Checklist nghiệm thu

- [ ] Đã định danh phạm vi, đơn vị chuyển đổi và các nhóm khách hàng không trùng nhau; số tổng khớp báo cáo.
- [ ] Mỗi cam kết tương thích có hành vi cần giữ, đối tượng áp dụng, thời hạn, bằng chứng và người chịu trách nhiệm.
- [ ] Bảng ánh xạ có quy tắc cho mã, trạng thái, quan hệ, tệp, thời gian và quyền; ngoại lệ không bị gán giá trị tùy tiện.
- [ ] Bộ đối soát kiểm tra cả đầy đủ, ý nghĩa, quan hệ, cách ly tổ chức và tác vụ đầu cuối; phần chưa kiểm chứng được nêu rõ.
- [ ] Nguồn dữ liệu có thẩm quyền và đường ghi của khách hàng, tích hợp, tác vụ nền được xác nhận ở từng giai đoạn.
- [ ] Hướng dẫn chạy lại và phục hồi đã diễn tập, có giới hạn sau khi phát sinh dữ liệu mới và người được quyền quyết định.
- [ ] Mỗi tổ chức sắp chuyển có hồ sơ sẵn sàng, người phụ trách hai phía, hướng dẫn theo vai trò và kênh hỗ trợ.
- [ ] Cổng dừng, mở rộng và quan sát được chốt trước; sự cố dữ liệu không được bù bằng chỉ số trung bình.
- [ ] Chỉ số công bố đủ tử số, mẫu số, mốc chốt, phiên bản và cửa sổ; mẫu số 0 cùng khách hàng chưa đủ thời gian được ghi riêng.
- [ ] Kế hoạch đóng bản cũ kiểm tra phụ thuộc theo chu kỳ thực, tách mốc đóng ghi/chỉ đọc/ngừng hạ tầng và có chủ sở hữu mọi ngoại lệ.

## Kết luận

Quản lý chuyển đổi sản phẩm cần một chuỗi bằng chứng nối từ cam kết tương thích đến dữ liệu đúng, công việc tiếp tục được và giá trị mới thực sự xuất hiện. PM giữ vai trò kết nối các quyết định này với ưu tiên, lộ trình và việc ra mắt.

Hãy bắt đầu bằng các công việc phải bảo vệ, định nghĩa phạm vi tương thích, làm rõ nguồn dữ liệu có thẩm quyền, chuyển theo nhóm có kiểm soát và đo bằng những mẫu số minh bạch. Chỉ kết thúc sản phẩm cũ khi các phụ thuộc đã được xử lý, không chỉ khi lịch ra mắt sản phẩm mới đã đi qua.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây hỗ trợ từng phần của kế hoạch. Ngưỡng 90%, 20% và cửa sổ bảy ngày trong bài là thiết kế giả định của tình huống, không phải chuẩn do các nguồn này quy định.

1. [Google AIP-180: Backwards compatibility](https://google.aip.dev/180)
   Tra cứu tương thích API ở lớp giao tiếp và ngữ nghĩa, đặc biệt các thay đổi trường bắt buộc, trạng thái và hành vi mặc định; phạm vi hướng dẫn API không thay thế toàn bộ kế hoạch chuyển đổi khách hàng.
2. [AWS Prescriptive Guidance: Pre-cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/pre-cutover-stage.html)
   Tra cứu kế hoạch chuyển nguồn vận hành, kiểm tra phụ thuộc, diễn tập, phân công và chuẩn bị phục hồi trước chuyển đổi.
3. [AWS Prescriptive Guidance: Cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html)
   Tra cứu chuyển đồng loạt/theo giai đoạn, cổng kiểm chứng và khác biệt phục hồi khi đã có dữ liệu mới; áp dụng theo ràng buộc sản phẩm, không sao chép nguyên phương án hạ tầng.
4. [Microsoft Learn: Manage changes during transition and handover](https://learn.microsoft.com/en-us/dynamics365/guidance/implementation-guide/change-management-transition-handover)
   Tra cứu bàn giao kiến thức, đào tạo hỗ trợ và đo tiếp nhận sau khi đưa giải pháp vào sử dụng, thay vì coi ra mắt là kết thúc thay đổi.
