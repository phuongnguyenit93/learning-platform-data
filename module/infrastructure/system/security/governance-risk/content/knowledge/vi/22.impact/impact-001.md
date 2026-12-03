# Impact đối với confidentiality

Impact đối với confidentiality (tác động đến tính bí mật) là mức độ hậu quả khi thông tin bị người không được phép truy cập, tiết lộ, sử dụng, sao chép hoặc làm mất quyền kiểm soát. Tác động không chỉ phụ thuộc vào số lượng bản ghi bị lộ. Loại dữ liệu, mức độ nhạy cảm, khả năng nhận diện cá nhân, bối cảnh sử dụng, phạm vi người nhận, thời gian phơi lộ và hậu quả đối với các bên liên quan đều có thể làm thay đổi mức độ nghiêm trọng.

Trong quản trị rủi ro an toàn thông tin, đánh giá impact giúp tổ chức hiểu điều gì có thể xảy ra nếu một kịch bản rủi ro thành hiện thực. Đối với confidentiality, tổ chức cần xác định thông tin nào có thể bị lộ, ai có thể bị ảnh hưởng, hậu quả trực tiếp và gián tiếp là gì, nghĩa vụ nào được kích hoạt và mức độ thiệt hại có thể xảy ra. Kết quả được dùng cùng likelihood để đánh giá rủi ro, so sánh với risk appetite và risk tolerance, lựa chọn biện pháp ứng phó, xác định chủ sở hữu và theo dõi rủi ro còn lại.

## 1. Confidentiality và impact có nghĩa gì?

Confidentiality (tính bí mật) là thuộc tính bảo đảm thông tin chỉ được truy cập hoặc tiết lộ cho cá nhân, tổ chức, quy trình hoặc hệ thống được phép. Một sự kiện ảnh hưởng đến confidentiality xảy ra khi thông tin đến tay người không có quyền, được dùng sai mục đích hoặc bị tiết lộ ngoài phạm vi cho phép.

Impact (tác động) là hậu quả đối với mục tiêu, con người, tổ chức hoặc các bên liên quan khi sự kiện xảy ra. Trong đánh giá rủi ro, impact mô tả mức độ nghiêm trọng của hậu quả; likelihood mô tả khả năng sự kiện xảy ra. Hai yếu tố cần được đánh giá riêng trước khi kết hợp để xác định mức rủi ro.

Ví dụ, một tệp chứa dữ liệu khách hàng được gửi nhầm cho người ngoài tổ chức. Sự kiện là việc tiết lộ trái phép. Tác động có thể gồm khách hàng bị lừa đảo, tổ chức phải điều tra và thông báo theo nghĩa vụ áp dụng, phát sinh chi phí khắc phục và mất niềm tin. Số lượng tệp hoặc bản ghi là một yếu tố, nhưng mức độ nhạy cảm và khả năng gây hại mới giúp giải thích đầy đủ hậu quả.

### 1.1. Những hình thức mất confidentiality

- **Truy cập trái phép:** người không có quyền xem dữ liệu hoặc hệ thống.
- **Tiết lộ trái phép:** thông tin được gửi, công bố hoặc chia sẻ đến người nhận không được phép.
- **Sao chép hoặc trích xuất:** dữ liệu được tải xuống, chụp lại, xuất báo cáo hoặc sao chép ra ngoài phạm vi kiểm soát.
- **Sử dụng sai mục đích:** người có quyền truy cập hợp lệ sử dụng thông tin cho mục đích không được phép.
- **Mất phương tiện chứa thông tin:** thiết bị, giấy tờ hoặc phương tiện lưu trữ bị mất và có thể bị truy cập.
- **Phơi lộ do cấu hình:** kho lưu trữ, API, hệ thống chia sẻ hoặc bản sao lưu được cấu hình để người ngoài có thể truy cập.
- **Suy luận thông tin:** dữ liệu tưởng như không nhạy cảm khi kết hợp với nguồn khác có thể tiết lộ thông tin cần bảo vệ.

Không phải mọi lần truy cập đều là vi phạm. Cần xác định người truy cập có quyền hay không, mục đích có hợp lệ không, dữ liệu nào được xem và phạm vi được phê duyệt ra sao.

### 1.2. Phân biệt confidentiality với integrity và availability

| Thuộc tính | Câu hỏi chính | Ví dụ sự kiện | Dạng tác động thường gặp |
|---|---|---|---|
| Confidentiality – Tính bí mật | Ai có thể xem hoặc nhận thông tin? | Hồ sơ khách hàng bị gửi nhầm ra ngoài | Xâm phạm quyền riêng tư, gian lận, mất bí mật kinh doanh, nghĩa vụ thông báo |
| Integrity – Tính toàn vẹn | Thông tin có chính xác và không bị sửa trái phép không? | Dữ liệu giao dịch bị thay đổi | Quyết định sai, thất thoát, tranh chấp, sai lệch báo cáo |
| Availability – Tính sẵn sàng | Thông tin hoặc dịch vụ có sẵn khi cần không? | Cơ sở dữ liệu bị mã hóa khiến không thể truy cập | Gián đoạn, chậm dịch vụ, mất doanh thu, không hoàn thành quy trình |

Một sự cố có thể ảnh hưởng đồng thời nhiều thuộc tính. Ví dụ, mã độc tống tiền có thể làm lộ dữ liệu (confidentiality), sửa hoặc mã hóa dữ liệu (integrity) và khiến dịch vụ không thể hoạt động (availability). Cần đánh giá từng chiều để không bỏ sót hậu quả hoặc cộng trùng cùng một thiệt hại.

## 2. Tại sao cần đánh giá riêng impact đối với confidentiality?

Thông tin bị tiết lộ có thể tạo ra hậu quả khác hẳn việc thông tin bị gián đoạn hoặc sửa đổi. Khi dữ liệu đã được sao chép ra ngoài, tổ chức có thể không thu hồi được mọi bản sao. Hậu quả có thể tiếp tục xuất hiện sau khi lỗ hổng được khắc phục, chẳng hạn dữ liệu bị sử dụng để lừa đảo, tống tiền, cạnh tranh hoặc gây tổn hại đến cá nhân.

Đánh giá impact riêng giúp tổ chức:

- Xác định dữ liệu và nhóm người có thể chịu ảnh hưởng.
- Phân biệt dữ liệu công khai, nội bộ, mật và dữ liệu nhạy cảm cao.
- Ước lượng hậu quả đối với cá nhân, khách hàng, nhân viên, đối tác và tổ chức.
- Xác định nghĩa vụ pháp lý, quy định, hợp đồng và cam kết có thể được kích hoạt.
- Ưu tiên kiểm soát như phân quyền, mã hóa, giảm thiểu dữ liệu, giám sát và ngăn thất thoát.
- Xác định risk owner, cấp phê duyệt và mức rủi ro còn lại.
- Chuẩn bị phương án ứng phó, điều tra, thông báo và phục hồi niềm tin.

Nếu chỉ dùng số lượng bản ghi làm đại diện cho impact, tổ chức có thể đánh giá thấp một tập dữ liệu nhỏ nhưng rất nhạy cảm, hoặc đánh giá quá cao một tập dữ liệu lớn đã được công khai hợp lệ. Bối cảnh và khả năng gây hại cần được xem xét cùng quy mô.

## 3. Các yếu tố quyết định mức độ tác động

Không có một yếu tố duy nhất quyết định mức impact. Cần xem xét nhiều chiều và ghi lại căn cứ của từng nhận định.

### 3.1. Loại và độ nhạy cảm của thông tin

Thông tin càng nhạy cảm hoặc càng có khả năng gây hại khi bị lộ thì impact tiềm tàng thường càng cao. Ví dụ:

| Loại thông tin | Ví dụ | Hậu quả confidentiality có thể phát sinh |
|---|---|---|
| Công khai | Thông tin sản phẩm đã công bố, thông cáo báo chí | Thường thấp nếu được công bố đúng phạm vi; vẫn có thể có tác động nếu công bố sai thời điểm hoặc sai nội dung |
| Nội bộ | Quy trình nội bộ, lịch làm việc, tài liệu vận hành thông thường | Gây bất lợi vận hành, hỗ trợ tấn công có chủ đích hoặc tiết lộ thông tin không dành cho công chúng |
| Mật | Hợp đồng, báo cáo tài chính chưa công bố, dữ liệu khách hàng, kế hoạch kinh doanh | Thiệt hại tài chính, cạnh tranh, uy tín, hợp đồng hoặc nghĩa vụ bảo vệ dữ liệu |
| Nhạy cảm cao | Thông tin xác thực, dữ liệu sức khỏe, sinh trắc học, dữ liệu tài chính nhạy cảm hoặc bí mật chiến lược | Gian lận, đánh cắp danh tính, tổn hại cá nhân nghiêm trọng, xâm nhập hệ thống hoặc thiệt hại chiến lược |

Tên cấp phân loại và nhóm dữ liệu nhạy cảm cần theo chính sách của tổ chức và quy định áp dụng. Không nên suy luận rằng mọi dữ liệu cá nhân đều có cùng mức tác động; loại dữ liệu, khả năng kết hợp và bối cảnh xử lý có thể khác nhau đáng kể.

### 3.2. Số lượng và phạm vi đối tượng bị ảnh hưởng

Quy mô có thể được đo bằng số cá nhân, tài khoản, hồ sơ, giao dịch, tổ chức hoặc hệ thống liên quan. Tuy nhiên, số lượng chỉ là một phần của đánh giá. Một bản ghi chứa thông tin xác thực quản trị có thể tạo ra tác động lớn hơn hàng nghìn bản ghi nội bộ ít nhạy cảm.

Hãy xem xét:

- Có bao nhiêu cá nhân hoặc tổ chức bị ảnh hưởng?
- Dữ liệu thuộc một người, một nhóm nhỏ hay một tập khách hàng lớn?
- Có bao nhiêu bản ghi hoặc trường dữ liệu bị lộ?
- Có bao nhiêu hệ thống, đơn vị hoặc quốc gia liên quan?
- Phạm vi đã được xác minh hay chỉ là ước lượng ban đầu?
- Có khả năng dữ liệu tiếp tục bị chia sẻ hoặc sao chép không?

### 3.3. Khả năng nhận diện và liên kết dữ liệu

Thông tin có thể gây tác động lớn hơn nếu dễ liên kết với một cá nhân hoặc tổ chức cụ thể. Một tập dữ liệu không chứa tên trực tiếp vẫn có thể nhận diện được khi kết hợp số điện thoại, vị trí, thời điểm, mã khách hàng hoặc nguồn dữ liệu công khai khác.

Khi đánh giá, cần xem dữ liệu có định danh trực tiếp, định danh gián tiếp, dữ liệu giả danh hóa hay đã được ẩn danh phù hợp. Giả danh hóa không đồng nghĩa với ẩn danh: nếu vẫn có thể liên kết lại với cá nhân bằng khóa hoặc dữ liệu khác, rủi ro nhận diện vẫn tồn tại.

### 3.4. Bối cảnh và mục đích sử dụng

Một thông tin có thể ít nhạy cảm trong bối cảnh này nhưng rất nhạy cảm trong bối cảnh khác. Danh sách nhân viên công khai trên website có thể khác với danh sách nhân viên kèm lịch trực, vị trí làm việc và thông tin liên hệ cá nhân. Thông tin giá bán đã công bố khác với chiến lược giá chưa công bố hoặc điều khoản riêng của khách hàng.

Cần hỏi thông tin được thu thập để làm gì, ai được phép nhận, người nhận có thể sử dụng ra sao và việc tiết lộ có làm thay đổi quyền lợi hoặc vị thế của bên liên quan không.

### 3.5. Thời gian phơi lộ và khả năng kiểm soát sau tiết lộ

Thời gian dữ liệu có thể bị truy cập ảnh hưởng đến phạm vi hậu quả. Một liên kết chia sẻ công khai tồn tại vài phút có thể khác với một kho dữ liệu bị mở trong nhiều tháng. Tuy vậy, thời gian ngắn không tự động làm impact thấp nếu dữ liệu đã được tải xuống hoặc phát tán.

Đánh giá cần xem:

- Khoảng thời gian dữ liệu có thể truy cập trái phép.
- Có bằng chứng cho thấy dữ liệu đã được xem, tải hoặc sao chép không?
- Có thể thu hồi liên kết, khóa tài khoản hoặc xóa bản sao trong phạm vi kiểm soát không?
- Dữ liệu có thể đã được lưu ở thiết bị hoặc hệ thống bên ngoài không?
- Có khả năng thông tin tiếp tục được sử dụng sau khi sự cố được xử lý không?

### 3.6. Khả năng gây hại cho cá nhân

Hậu quả với cá nhân có thể gồm:

- Lừa đảo, chiếm đoạt tài khoản hoặc gian lận tài chính.
- Đánh cắp danh tính hoặc mạo danh.
- Quấy rối, đe dọa, phân biệt đối xử hoặc tổn hại danh tiếng.
- Tiết lộ thông tin sức khỏe, đời tư hoặc hoàn cảnh dễ bị tổn thương.
- Mất cơ hội, ảnh hưởng việc làm hoặc quyền lợi.
- Rủi ro an toàn cá nhân nếu vị trí, lịch trình hoặc thông tin liên hệ bị lộ.

Không nên đánh giá impact chỉ theo chi phí của tổ chức. Tác động đến cá nhân có thể nghiêm trọng ngay cả khi tổ chức chưa ghi nhận thiệt hại tài chính trực tiếp.

### 3.7. Nghĩa vụ pháp lý, quy định và hợp đồng

Việc tiết lộ dữ liệu có thể kích hoạt yêu cầu đánh giá, lưu hồ sơ, thông báo cho cơ quan có thẩm quyền, cá nhân bị ảnh hưởng, khách hàng hoặc đối tác. Nghĩa vụ và thời hạn phụ thuộc vào loại dữ liệu, vai trò của tổ chức, khu vực pháp lý, hợp đồng và tình huống cụ thể.

Không nên mặc định mọi sự cố đều phải thông báo giống nhau hoặc mọi trường hợp đều có cùng thời hạn. Pháp chế, quyền riêng tư và tuân thủ cần xác định nghĩa vụ áp dụng trên cơ sở thông tin sự cố đã được xác minh. Dù chưa xác định nghĩa vụ thông báo, tác động tiềm tàng vẫn cần được đánh giá.

## 4. Các nhóm hậu quả của vi phạm confidentiality

Một kịch bản tiết lộ thông tin có thể tạo ra nhiều hậu quả cùng lúc. Phân nhóm giúp người đánh giá không chỉ nhìn vào thiệt hại tài chính.

| Nhóm tác động | Nội dung | Ví dụ |
|---|---|---|
| Cá nhân và quyền riêng tư | Tổn hại quyền, lợi ích, sự an toàn hoặc đời tư của cá nhân | Dữ liệu định danh bị dùng để mạo danh hoặc lừa đảo |
| Tài chính | Chi phí điều tra, khắc phục, hỗ trợ, bồi thường, tranh chấp hoặc mất doanh thu | Tổ chức phải thuê chuyên gia điều tra và cung cấp dịch vụ hỗ trợ khách hàng |
| Pháp lý và tuân thủ | Vi phạm nghĩa vụ, điều tra của cơ quan quản lý, xử phạt hoặc kiện tụng | Không đáp ứng nghĩa vụ bảo vệ hoặc thông báo theo quy định áp dụng |
| Hợp đồng và đối tác | Vi phạm cam kết bảo mật, điều khoản xử lý dữ liệu hoặc thỏa thuận dịch vụ | Khách hàng yêu cầu kiểm tra, bồi thường hoặc chấm dứt hợp đồng |
| Uy tín và niềm tin | Khách hàng, nhân viên, nhà đầu tư hoặc đối tác mất niềm tin | Khách hàng rời bỏ dịch vụ sau khi thông tin bị lộ |
| Cạnh tranh và chiến lược | Mất bí mật thương mại, lợi thế đàm phán hoặc kế hoạch chưa công bố | Đối thủ biết trước chiến lược sản phẩm hoặc mức giá dự kiến |
| Hoạt động | Phải tạm dừng quy trình, thay đổi thông tin xác thực hoặc giới hạn dịch vụ để kiểm soát hậu quả | Ngừng một tích hợp để ngăn dữ liệu tiếp tục bị trích xuất |
| An toàn và an ninh | Thông tin bị dùng để nhắm mục tiêu, xâm nhập hoặc gây nguy hiểm | Sơ đồ hệ thống và thông tin quản trị bị lộ, hỗ trợ tấn công tiếp theo |

### 4.1. Tác động trực tiếp và gián tiếp

Tác động trực tiếp xuất hiện gần thời điểm sự kiện, như chi phí điều tra, khóa tài khoản, thu hồi quyền truy cập hoặc hỗ trợ người bị ảnh hưởng. Tác động gián tiếp có thể kéo dài, như mất khách hàng, giảm khả năng cạnh tranh, tăng phí bảo hiểm, chi phí kiện tụng hoặc phải thay đổi mô hình vận hành.

Một số hậu quả chỉ xuất hiện sau thời gian dài. Ví dụ, thông tin xác thực bị lộ có thể được lưu lại và sử dụng nhiều tháng sau; bí mật kinh doanh có thể bị khai thác sau khi đối thủ chuẩn bị sản phẩm; dữ liệu cá nhân có thể bị dùng trong các chiến dịch lừa đảo kéo dài.

### 4.2. Tác động tức thời, tích lũy và dây chuyền

- **Tức thời:** xảy ra ngay khi thông tin bị truy cập hoặc công bố.
- **Tích lũy:** tăng theo thời gian hoặc số lần sử dụng thông tin bị lộ.
- **Dây chuyền:** một tiết lộ dẫn đến sự kiện khác, ví dụ sơ đồ mạng bị lộ giúp kẻ tấn công xác định hệ thống mục tiêu.

Khi lập kịch bản, cần mô tả các hậu quả có quan hệ nhân quả để đánh giá mức tác động tổng thể mà không cộng trùng một thiệt hại được ghi nhận ở nhiều nhóm.

## 5. Phương pháp đánh giá impact đối với confidentiality

Đánh giá nên có cấu trúc, dựa trên bằng chứng và đủ rõ để người khác có thể hiểu hoặc tái lập kết luận.

### 5.1. Quy trình đánh giá

```mermaid
flowchart TD
    A[Xác định tài sản và thông tin] --> B[Mô tả kịch bản tiết lộ hoặc truy cập trái phép]
    B --> C[Xác định đối tượng và phạm vi ảnh hưởng]
    C --> D[Đánh giá độ nhạy cảm và khả năng nhận diện]
    D --> E[Phân tích hậu quả theo các nhóm]
    E --> F[Xem xét nghĩa vụ và bối cảnh]
    F --> G[Ước lượng mức impact và ghi căn cứ]
    G --> H[Kiểm tra kiểm soát giảm tác động]
    H --> I[Xác định impact còn lại và báo cáo]
```

Các bước thực hiện:

1. **Xác định tài sản:** dữ liệu, hệ thống, dịch vụ, quy trình hoặc thông tin cần bảo vệ.
2. **Mô tả sự kiện:** ai có thể truy cập hoặc nhận thông tin, bằng cách nào và trong điều kiện nào.
3. **Xác định phạm vi:** loại dữ liệu, số lượng bản ghi, cá nhân, tổ chức, hệ thống và địa điểm có thể bị ảnh hưởng.
4. **Đánh giá độ nhạy cảm:** xem phân loại dữ liệu, khả năng nhận diện, mục đích, ngữ cảnh và khả năng kết hợp.
5. **Phân tích hậu quả:** xem tác động đến cá nhân, tài chính, pháp lý, hợp đồng, uy tín, cạnh tranh và hoạt động.
6. **Xem xét thời gian và khả năng kiểm soát:** thời gian phơi lộ, khả năng sao chép, phát tán và hạn chế sử dụng tiếp.
7. **Ước lượng mức impact:** dùng thang đo định tính hoặc định lượng đã được tổ chức phê duyệt.
8. **Xem xét biện pháp giảm tác động:** mã hóa, tokenization, giảm thiểu dữ liệu, phân đoạn và giám sát có thể làm giảm hậu quả trong những điều kiện cụ thể.
9. **Ghi nhận kết luận:** nêu mức impact, giả định, độ tin cậy, dữ liệu còn thiếu và người xác nhận.

### 5.2. Xây dựng kịch bản rõ ràng

Kịch bản nên thể hiện mối liên hệ giữa nguyên nhân, sự kiện và hậu quả. Ví dụ:

“Do quyền chia sẻ của kho lưu trữ đám mây được cấu hình công khai, người ngoài tổ chức có thể tải xuống hồ sơ khách hàng chứa thông tin định danh và lịch sử giao dịch, dẫn đến nguy cơ lừa đảo, tổn hại quyền riêng tư, chi phí ứng phó và nghĩa vụ thông báo theo quy định áp dụng.”

Kịch bản này giúp người đánh giá nhận diện được dữ liệu, đường truy cập, đối tượng có thể nhận, hậu quả và các kiểm soát cần xem xét. Câu “rò rỉ dữ liệu” quá chung vì không cho biết dữ liệu gì, phạm vi nào hoặc tác động ra sao.

### 5.3. Xác định impact tiềm tàng và impact quan sát được

Trong đánh giá rủi ro trước sự cố, tổ chức ước lượng hậu quả có thể xảy ra nếu kịch bản thành hiện thực. Khi sự cố đã xảy ra, nhóm ứng phó cần phân biệt:

- **Impact tiềm tàng:** hậu quả có thể phát sinh theo kịch bản, kể cả khi chưa có bằng chứng cho thấy đã xảy ra.
- **Impact quan sát được:** hậu quả đã được xác minh bằng bằng chứng, như số hồ sơ đã truy cập hoặc chi phí thực tế.
- **Impact còn có thể phát sinh:** hậu quả chưa xuất hiện nhưng vẫn có khả năng xảy ra do dữ liệu đã bị sao chép hoặc phát tán.

Không nên kết luận impact bằng không chỉ vì chưa tìm thấy bằng chứng sử dụng dữ liệu. Việc không phát hiện hoạt động khai thác khác với bằng chứng chứng minh dữ liệu chưa bị truy cập hoặc sao chép.

## 6. Thang đo định tính

Tổ chức có thể dùng thang bốn hoặc năm mức. Điều quan trọng là mỗi mức có mô tả đủ cụ thể để các đơn vị xếp loại nhất quán. Bảng dưới đây là ví dụ tham khảo, cần được hiệu chỉnh theo phân loại dữ liệu, quy mô, nghĩa vụ và bối cảnh tổ chức.

| Mức | Mô tả tác động confidentiality | Ví dụ minh họa |
|---|---|---|
| 1 – Không đáng kể | Thông tin ít nhạy cảm, phạm vi rất hẹp, khả năng gây hại thấp và có thể kiểm soát nhanh | Một tài liệu nội bộ thông thường được gửi nhầm cho một người nhận đã xác minh và không tiếp tục chia sẻ |
| 2 – Thấp | Có tiết lộ thông tin nội bộ hoặc một lượng nhỏ dữ liệu ít nhạy cảm; tác động hạn chế và có thể xử lý trong phạm vi đơn vị | Danh sách lịch họp nội bộ bị lộ nhưng không chứa thông tin nhạy cảm hoặc chi tiết bảo mật |
| 3 – Trung bình | Dữ liệu mật hoặc một nhóm nhỏ dữ liệu cá nhân bị ảnh hưởng; cần điều tra, hỗ trợ và có thể phát sinh nghĩa vụ xử lý | Một số hồ sơ khách hàng bị truy cập trái phép, cần đánh giá nguy cơ gian lận và thông báo theo yêu cầu áp dụng |
| 4 – Cao | Dữ liệu nhạy cảm hoặc phạm vi lớn bị tiết lộ; tác động đáng kể đến cá nhân, hoạt động, hợp đồng, uy tín hoặc tuân thủ | Tập dữ liệu khách hàng lớn có thông tin định danh và giao dịch bị sao chép ra ngoài |
| 5 – Rất cao / Nghiêm trọng | Thông tin có mức nhạy cảm rất cao hoặc tiết lộ gây hậu quả nghiêm trọng, lan rộng, khó đảo ngược hay ảnh hưởng đến mục tiêu trọng yếu | Thông tin xác thực quản trị, dữ liệu nhạy cảm quy mô lớn hoặc bí mật chiến lược bị phát tán và có thể gây tổn hại kéo dài |

### 6.1. Tiêu chí để phân biệt các mức

Người đánh giá nên so sánh theo một số chiều:

- **Độ nhạy cảm:** dữ liệu công khai, nội bộ, mật hay nhạy cảm cao.
- **Quy mô:** số lượng cá nhân, hồ sơ, tài khoản hoặc đơn vị bị ảnh hưởng.
- **Khả năng gây hại:** mức độ có thể dẫn đến gian lận, tổn hại cá nhân, cạnh tranh hoặc xâm nhập tiếp.
- **Khả năng khôi phục:** có thể thu hồi, thay đổi thông tin xác thực hoặc ngăn sử dụng tiếp hay không.
- **Nghĩa vụ:** có nghĩa vụ pháp lý, quy định, hợp đồng hoặc thông báo nào được kích hoạt.
- **Thời gian:** hậu quả ngắn hạn hay kéo dài, dữ liệu có thể được sử dụng lại về sau không.

Nếu các chiều cho kết quả khác nhau, cần áp dụng quy tắc tổng hợp đã được tổ chức phê duyệt. Với dữ liệu có hậu quả nghiêm trọng cho cá nhân hoặc nghĩa vụ bắt buộc, một chiều tác động rất cao có thể quyết định mức tổng thể dù số lượng bản ghi nhỏ.

## 7. Định lượng impact

Định lượng giúp so sánh phương án và ước lượng nguồn lực cần thiết, nhưng không phải mọi hậu quả confidentiality đều có thể chuyển thành tiền. Tổ chức nên phân biệt khoản chi phí có thể ước tính tương đối trực tiếp với tác động phi tài chính hoặc khó lượng hóa.

### 7.1. Các nhóm chi phí có thể ước lượng

- Điều tra pháp chứng, tư vấn pháp lý và hỗ trợ chuyên gia.
- Khoanh vùng, thay đổi thông tin xác thực, vá lỗi và tái cấu hình hệ thống.
- Thông báo, hỗ trợ, giám sát hoặc cung cấp dịch vụ bảo vệ cho cá nhân bị ảnh hưởng khi phù hợp.
- Chi phí xử lý yêu cầu, khiếu nại, tranh chấp hoặc bồi thường.
- Phạt hoặc nghĩa vụ tài chính nếu được xác định theo quy định và tình huống cụ thể.
- Mất doanh thu, mất khách hàng hoặc chi phí khôi phục quan hệ đối tác.
- Chi phí thay đổi quy trình, kiểm soát và hệ thống để ngăn tái diễn.

Không nên cộng cùng một khoản chi phí vào nhiều nhóm. Ví dụ, chi phí thuê chuyên gia điều tra chỉ nên ghi nhận một lần trong mô hình tổng hợp, dù nó phục vụ cả điều tra kỹ thuật và hỗ trợ pháp lý.

### 7.2. Ước lượng theo kịch bản

Có thể xây dựng các kịch bản thấp, cơ sở và cao. Mỗi kịch bản nêu rõ giả định về số người bị ảnh hưởng, loại dữ liệu, phạm vi phát tán, thời gian điều tra, mức hỗ trợ và hậu quả kinh doanh.

| Kịch bản | Giả định | Nhóm chi phí cần xem xét |
|---|---|---|
| Thấp | Một nhóm nhỏ hồ sơ ít nhạy cảm bị gửi nhầm; người nhận được xác minh và hợp tác xóa | Điều tra hạn chế, thu hồi quyền chia sẻ, xác minh xóa và hỗ trợ nội bộ |
| Cơ sở | Một tập dữ liệu khách hàng bị truy cập trái phép; phạm vi cần điều tra và có thể phải thông báo | Pháp chứng, tư vấn, thông báo, hỗ trợ khách hàng, tăng cường kiểm soát và xử lý yêu cầu |
| Cao | Dữ liệu nhạy cảm quy mô lớn bị sao chép và phát tán; có khả năng bị sử dụng cho gian lận hoặc tống tiền | Điều tra mở rộng, hỗ trợ cá nhân, tranh chấp, gián đoạn, mất khách hàng, xử lý pháp lý và thay đổi kiến trúc |

Các con số cần dựa trên dữ liệu lịch sử, báo giá, hợp đồng, quy mô thực tế và giả định có thể giải thích. Không nên gán giá trị tiền tệ tùy ý cho uy tín hoặc tổn hại cá nhân để tạo cảm giác chính xác.

### 7.3. Tác động phi tài chính

Một số hậu quả nên được mô tả riêng thay vì cố quy đổi thành tiền:

- Mất quyền riêng tư hoặc quyền kiểm soát thông tin cá nhân.
- Nguy cơ an toàn đối với cá nhân hoặc nhóm dễ bị tổn thương.
- Mất bí mật nghề nghiệp hoặc bí mật thương mại.
- Suy giảm niềm tin của khách hàng, nhân viên hoặc đối tác.
- Ảnh hưởng đến khả năng cạnh tranh hoặc quan hệ với cơ quan quản lý.

Tổ chức có thể dùng thang định tính song song với ước lượng chi phí để lãnh đạo nhìn thấy đầy đủ hậu quả.

## 8. Kiểm soát có thể làm giảm impact như thế nào?

Một số kiểm soát làm giảm khả năng xảy ra sự kiện; một số kiểm soát làm giảm phạm vi hoặc hậu quả nếu sự kiện xảy ra. Khi đánh giá impact, cần nêu rõ kiểm soát nào có khả năng hạn chế hậu quả và điều kiện để kiểm soát đó có hiệu lực.

| Kiểm soát | Cách giảm tác động confidentiality | Điều kiện cần kiểm tra |
|---|---|---|
| Data minimization | Giảm lượng dữ liệu có thể bị lộ | Chỉ lưu và chia sẻ trường dữ liệu cần thiết; kiểm tra bản sao và dữ liệu phụ |
| Phân loại và gắn nhãn | Nhận diện dữ liệu cần bảo vệ cao và áp dụng cách xử lý phù hợp | Nhãn chính xác, được duy trì khi dữ liệu di chuyển hoặc kết hợp |
| Least privilege | Giảm số người hoặc tài khoản có thể truy cập | Quyền được rà soát, thu hồi và giới hạn theo nhiệm vụ |
| Mã hóa khi lưu và truyền | Làm giảm khả năng đọc dữ liệu khi phương tiện hoặc luồng truyền bị truy cập trái phép | Khóa được bảo vệ riêng, không bị lộ cùng dữ liệu và cơ chế mã hóa được cấu hình đúng |
| Tokenization / masking | Giảm khả năng nhận diện hoặc sử dụng dữ liệu thật trong môi trường không cần dữ liệu đầy đủ | Bản đồ token hoặc dữ liệu gốc được bảo vệ; phương pháp phù hợp mục đích |
| Phân đoạn và giới hạn xuất dữ liệu | Giới hạn phạm vi dữ liệu có thể truy cập hoặc trích xuất | Ranh giới hoạt động đúng và có giám sát việc thay đổi quyền |
| DLP và giám sát | Phát hiện hoặc ngăn chia sẻ, tải xuống và truyền dữ liệu bất thường | Quy tắc phù hợp, cảnh báo được xử lý và không có điểm mù lớn |
| Thu hồi và xoay vòng thông tin xác thực | Hạn chế việc tiếp tục sử dụng tài khoản hoặc bí mật đã lộ | Thu hồi trên mọi hệ thống liên quan; kiểm tra token, khóa và phiên đang hoạt động |
| Ứng phó và containment | Giảm thời gian phơi lộ và ngăn dữ liệu tiếp tục bị truy cập | Có khả năng phát hiện, người trực và quyền hành động đủ nhanh |

Mã hóa không tự động loại bỏ tác động của mọi sự cố. Nếu khóa giải mã bị lộ, dữ liệu đã được đọc trước khi mã hóa hoặc dữ liệu hiển thị cho người dùng trái phép qua ứng dụng hợp lệ, confidentiality vẫn có thể bị ảnh hưởng. Tương tự, thu hồi một liên kết chia sẻ không bảo đảm các bản sao đã tải xuống biến mất.

### 8.1. Inherent impact và residual impact

Trong một số phương pháp, tổ chức có thể ghi nhận impact trước khi tính đến kiểm soát và impact còn lại sau khi xem xét kiểm soát có khả năng hạn chế hậu quả. Cần định nghĩa rõ phương pháp để tránh nhầm lẫn với inherent risk và residual risk.

- **Impact tiềm tàng trước kiểm soát:** hậu quả có thể xảy ra nếu kịch bản tiết lộ thành hiện thực mà không tính hiệu quả của biện pháp giảm tác động.
- **Impact sau kiểm soát:** hậu quả còn có thể xảy ra khi các biện pháp giảm tác động được triển khai và vận hành hiệu quả.

Không phải kiểm soát nào cũng làm giảm impact. MFA có thể chủ yếu giảm likelihood của truy cập trái phép; mã hóa với khóa được bảo vệ có thể giảm khả năng đọc dữ liệu khi phương tiện bị đánh cắp. Phải đánh giá đúng cơ chế tác động của từng kiểm soát.

## 9. Mối quan hệ giữa impact và likelihood

Impact mô tả hậu quả nếu sự kiện xảy ra; likelihood mô tả khả năng sự kiện xảy ra trong một khoảng thời gian và bối cảnh xác định. Một kịch bản có impact rất cao nhưng likelihood thấp vẫn có thể cần ưu tiên nếu hậu quả vượt khẩu vị hoặc đe dọa mục tiêu trọng yếu. Ngược lại, sự kiện thường xuyên nhưng hậu quả nhỏ có thể được quản lý bằng kiểm soát vận hành và theo dõi xu hướng.

Một ma trận rủi ro có thể kết hợp hai chiều để phân loại mức rủi ro. Ví dụ minh họa:

| Likelihood \ Impact | Thấp | Trung bình | Cao | Rất cao |
|---|---:|---:|---:|---:|
| Hiếm | Thấp | Thấp | Trung bình | Cao |
| Ít có khả năng | Thấp | Trung bình | Cao | Cao |
| Có thể | Trung bình | Trung bình | Cao | Rất cao |
| Có khả năng cao | Trung bình | Cao | Rất cao | Rất cao |

Ma trận và màu sắc chỉ là ví dụ. Tổ chức phải phê duyệt thang đo, cách kết hợp, ngưỡng và quy tắc chuyển cấp. Không nên xem phép nhân số thứ tự của thang định tính là giá trị toán học chính xác nếu thang đo không có tính chất định lượng phù hợp.

## 10. Ví dụ thực tế: lộ dữ liệu khách hàng từ kho lưu trữ đám mây

Một doanh nghiệp thương mại điện tử lưu trữ hồ sơ khách hàng và lịch sử đơn hàng trong một kho dữ liệu đám mây. Một thay đổi cấu hình làm cho một vùng lưu trữ có thể truy cập từ Internet mà không cần xác thực. Kho dữ liệu chứa họ tên, địa chỉ liên hệ, lịch sử mua hàng và một số trường thông tin tài khoản.

### 10.1. Mô tả kịch bản

Do cấu hình quyền truy cập công khai, người ngoài tổ chức có thể tải dữ liệu khách hàng. Nếu dữ liệu bị sao chép, họ có thể sử dụng thông tin để gửi thông điệp lừa đảo có mục tiêu, mạo danh dịch vụ hoặc liên kết với nguồn dữ liệu khác để nhận diện cá nhân.

### 10.2. Xác định phạm vi và hậu quả

Nhóm đánh giá cần xác định:

- Những trường dữ liệu nào nằm trong kho và mức phân loại của chúng.
- Có bao nhiêu hồ sơ bị lưu trong vùng bị phơi lộ.
- Khoảng thời gian cấu hình tồn tại.
- Có nhật ký cho biết dữ liệu đã được truy cập hoặc tải xuống không.
- Dữ liệu có chứa thông tin xác thực hoặc dữ liệu nhạy cảm cao không.
- Cá nhân, khách hàng, đối tác và hệ thống nào có thể bị ảnh hưởng.
- Nghĩa vụ thông báo hoặc hợp đồng nào cần được pháp chế, quyền riêng tư và tuân thủ đánh giá.

### 10.3. Đánh giá mức impact

Giả sử dữ liệu có thể nhận diện khách hàng và chứa lịch sử giao dịch, mức impact có thể được đánh giá là cao, ngay cả khi chưa có bằng chứng dữ liệu đã bị sử dụng để gian lận. Lý do là dữ liệu có thể gây hại cho cá nhân, ảnh hưởng niềm tin và kích hoạt nghĩa vụ xử lý. Nếu phát hiện thêm thông tin xác thực hoặc dữ liệu nhạy cảm cao bị lộ trên diện rộng, mức impact có thể tăng.

Kết luận cần ghi rõ giả định và độ tin cậy. Nếu nhật ký không đầy đủ, không nên kết luận số hồ sơ bị truy cập bằng không; cần mô tả khoảng không chắc chắn và đánh giá theo kịch bản thận trọng phù hợp.

### 10.4. Kiểm soát và xử lý

- Thu hồi quyền truy cập công khai và xác minh cấu hình trên các vùng lưu trữ liên quan.
- Bảo toàn nhật ký, xác định phạm vi và thời điểm phơi lộ.
- Xoay vòng khóa hoặc thông tin xác thực nếu có khả năng bị lộ.
- Kiểm tra bản sao, dữ liệu xuất và luồng đồng bộ.
- Phối hợp pháp chế và quyền riêng tư để xác định nghĩa vụ thông báo.
- Hỗ trợ khách hàng bị ảnh hưởng theo kế hoạch đã phê duyệt.
- Rà soát nguyên nhân cấu hình, quy trình thay đổi và kiểm soát phòng ngừa tái diễn.

Sau khi kiểm soát, tổ chức đánh giá lại impact còn lại theo phạm vi dữ liệu thực tế bị lộ và khả năng dữ liệu tiếp tục được sử dụng. Việc đóng lỗ hổng không đồng nghĩa hậu quả đã chấm dứt.

## 11. Hồ sơ và bằng chứng đánh giá impact

Một hồ sơ impact tốt cần cho người đọc hiểu dữ liệu nào bị ảnh hưởng, hậu quả nào được xem xét, mức đánh giá dựa trên căn cứ nào và điều gì còn chưa chắc chắn.

| Trường hồ sơ | Nội dung cần ghi |
|---|---|
| Impact ID / Risk ID | Mã liên kết với hồ sơ rủi ro hoặc sự cố |
| Tài sản và chủ sở hữu | Dữ liệu, hệ thống, dịch vụ và asset/data owner |
| Kịch bản | Nguyên nhân, sự kiện tiết lộ và hậu quả dự kiến |
| Loại dữ liệu | Phân loại, trường dữ liệu và mức nhạy cảm |
| Phạm vi | Số hồ sơ, cá nhân, đơn vị, hệ thống và địa điểm liên quan |
| Bối cảnh | Mục đích xử lý, người nhận, thời gian và cách dữ liệu có thể được sử dụng |
| Nhóm hậu quả | Cá nhân, tài chính, pháp lý, hợp đồng, uy tín, cạnh tranh và hoạt động |
| Mức impact | Mức định tính hoặc ước lượng định lượng theo phương pháp được duyệt |
| Giả định và bất định | Dữ liệu thiếu, giới hạn nhật ký, phạm vi chưa xác minh và độ tin cậy |
| Kiểm soát giảm tác động | Biện pháp, owner, bằng chứng và điều kiện hiệu lực |
| Impact còn lại | Hậu quả vẫn có thể xảy ra sau khi tính đến kiểm soát |
| Người xác nhận | Risk owner, data owner và chức năng chuyên môn tham gia |
| Ngày đánh giá | Thời điểm đánh giá và ngày cần rà soát lại |

Bằng chứng có thể gồm danh mục dữ liệu, nhãn phân loại, sơ đồ luồng dữ liệu, nhật ký truy cập, báo cáo DLP, cấu hình quyền, hồ sơ hợp đồng, kết quả điều tra, đánh giá pháp lý và biên bản phê duyệt. Cần bảo vệ chính các bằng chứng này vì chúng có thể chứa thông tin nhạy cảm hoặc dữ liệu cá nhân.

## 12. Vai trò và trách nhiệm

Đánh giá impact cần phối hợp giữa người hiểu dữ liệu, người chịu trách nhiệm về rủi ro và các chức năng chuyên môn.

| Vai trò | Trách nhiệm |
|---|---|
| Data / asset owner | Xác nhận mục đích, loại dữ liệu, phân loại, giá trị và nhóm bị ảnh hưởng |
| Risk owner | Chịu trách nhiệm về đánh giá rủi ro tổng thể, kết luận impact trong hồ sơ và kế hoạch xử lý |
| Information Security | Phân tích kịch bản truy cập trái phép, đường phơi lộ, kiểm soát kỹ thuật và bằng chứng |
| Privacy / Legal | Đánh giá tác động đến cá nhân, quyền riêng tư, nghĩa vụ pháp lý và thông báo |
| Business / service owner | Xác định hậu quả đối với khách hàng, dịch vụ, doanh thu và hoạt động |
| Incident response team | Xác minh phạm vi, bảo toàn chứng cứ, khoanh vùng và cập nhật thông tin sự cố |
| GRC / Risk management | Hướng dẫn phương pháp, thang đo, tính nhất quán và liên kết với appetite/tolerance |
| Senior management | Quyết định nguồn lực, mức rủi ro và chuyển cấp theo thẩm quyền |
| Internal Audit / Assurance | Đánh giá độc lập quy trình và bằng chứng theo phạm vi được giao |

Risk owner không nhất thiết tự mình ước lượng mọi hậu quả. Họ cần tham vấn đúng chuyên gia và bảo đảm kết luận có căn cứ. Khi có ý kiến khác nhau về mức impact, hồ sơ nên ghi rõ bất đồng, giả định và người có thẩm quyền quyết định.

## 13. Sai lầm thường gặp khi đánh giá impact confidentiality

- **Chỉ đếm số bản ghi:** bỏ qua loại dữ liệu, khả năng nhận diện và hậu quả đối với cá nhân.
- **Đồng nhất impact với likelihood:** đánh giá thấp hậu quả chỉ vì sự kiện được cho là khó xảy ra.
- **Chỉ tính thiệt hại tài chính:** bỏ qua quyền riêng tư, an toàn cá nhân, uy tín và nghĩa vụ.
- **Coi dữ liệu đã mã hóa luôn an toàn:** không kiểm tra việc lộ khóa, dữ liệu hiển thị qua ứng dụng hoặc bản sao không mã hóa.
- **Giả định không có bằng chứng nghĩa là không có truy cập:** nhầm giới hạn giám sát với bằng chứng phủ định.
- **Không xét dữ liệu kết hợp:** đánh giá từng trường riêng lẻ mà bỏ qua khả năng nhận diện khi ghép dữ liệu.
- **Không phân biệt dữ liệu giả danh và ẩn danh:** đánh giá thấp khả năng liên kết lại với cá nhân.
- **Cộng trùng hậu quả:** tính cùng một chi phí điều tra hoặc khắc phục trong nhiều nhóm tác động.
- **Không ghi giả định và độ tin cậy:** tạo ra mức impact có vẻ chắc chắn dù dữ liệu chưa đầy đủ.
- **Cho rằng khắc phục lỗ hổng xóa được hậu quả:** bỏ qua dữ liệu đã sao chép và khả năng sử dụng về sau.
- **Không tham vấn pháp chế và quyền riêng tư:** kết luận sai về nghĩa vụ và thời hạn thông báo.
- **Không cập nhật sau điều tra:** giữ nguyên đánh giá ban đầu dù phạm vi hoặc loại dữ liệu đã thay đổi.

## 14. Tự kiểm tra chất lượng đánh giá

Trước khi hoàn tất đánh giá impact đối với confidentiality, hãy tự hỏi:

- Kịch bản có mô tả rõ thông tin nào có thể bị truy cập hoặc tiết lộ không?
- Đã xác định loại dữ liệu, phân loại và mức nhạy cảm chưa?
- Đã xem xét số lượng, khả năng nhận diện và khả năng kết hợp dữ liệu chưa?
- Đã xác định nhóm cá nhân, khách hàng, đối tác và hệ thống có thể bị ảnh hưởng chưa?
- Đã phân tích hậu quả trực tiếp, gián tiếp, tích lũy và dây chuyền chưa?
- Đã xem xét tác động tài chính, pháp lý, hợp đồng, uy tín, cạnh tranh và an toàn cá nhân chưa?
- Đã tách impact khỏi likelihood chưa?
- Đã xem xét thời gian phơi lộ, bản sao dữ liệu và khả năng sử dụng tiếp chưa?
- Các kiểm soát được cho là giảm impact có thực sự làm giảm hậu quả trong kịch bản này không?
- Mức đánh giá có căn cứ, giả định và độ tin cậy rõ ràng không?
- Risk owner và các chức năng chuyên môn đã xác nhận phần việc của mình chưa?
- Hồ sơ và bằng chứng có được bảo vệ và truy xuất phù hợp không?

Impact đối với confidentiality phản ánh hậu quả khi thông tin mất tính bí mật, từ tổn hại quyền riêng tư đến thiệt hại tài chính, pháp lý, uy tín và chiến lược. Đánh giá tốt cần đi từ dữ liệu và bối cảnh cụ thể đến các hậu quả có thể xảy ra, nêu rõ giả định và kiểm soát có khả năng giảm tác động. Khi kết quả được liên kết với likelihood, risk appetite, risk tolerance, risk owner và bằng chứng, tổ chức có cơ sở để ưu tiên biện pháp bảo vệ và đưa ra quyết định rủi ro có thể giải trình.
