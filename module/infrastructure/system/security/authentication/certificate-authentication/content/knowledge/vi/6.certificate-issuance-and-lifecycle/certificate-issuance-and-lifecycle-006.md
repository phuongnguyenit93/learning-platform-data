# Luân chuyển chứng chỉ với khoảng chuyển tiếp và kế hoạch quay lui

Luân chuyển chứng chỉ là quá trình thay chứng chỉ đang được sử dụng bằng chứng chỉ mới theo lịch hoặc để ứng phó sự cố. Một lần luân chuyển an toàn cần phối hợp việc cấp phát, phân phối, triển khai, xác minh và ngừng tin cậy chứng chỉ cũ. Nếu thay chứng chỉ quá sớm, các bên phụ thuộc có thể chưa sẵn sàng; nếu giữ chứng chỉ cũ quá lâu, khóa hoặc danh tính cũ có thể tiếp tục tạo ra rủi ro.

Khoảng chuyển tiếp (transition window) là khoảng thời gian được hoạch định để các hệ thống liên quan cùng thích nghi với chứng chỉ mới. Trong khoảng này, chứng chỉ cũ và mới có thể cùng tồn tại, nhưng mỗi bên cần biết chính xác chứng chỉ nào được chấp nhận và trong điều kiện nào. Kế hoạch quay lui (rollback plan) xác định cách khôi phục dịch vụ nếu việc chuyển đổi thất bại, đồng thời đặt ra giới hạn để không khôi phục một khóa hoặc chứng chỉ đã mất độ tin cậy.

Bài học trình bày các nguyên tắc luân chuyển chứng chỉ ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt gia hạn chứng chỉ với luân chuyển khóa và phát hành chứng chỉ mới.
- Giải thích mục đích, điều kiện và giới hạn của khoảng chuyển tiếp.
- Lập kế hoạch chuẩn bị, triển khai, giám sát và ngừng sử dụng chứng chỉ cũ.
- Xác định các điều kiện để quay lui an toàn và những trường hợp không được quay lui.
- Xây dựng tiêu chí kiểm tra, người chịu trách nhiệm và phương án ứng phó khi chuyển đổi thất bại.

## 1. Luân chuyển chứng chỉ là gì?

Chứng chỉ số có thời hạn, được phát hành cho một chủ thể và liên kết với một khóa công khai. Trong quá trình vận hành, tổ chức cần thay chứng chỉ khi gần hết hạn, khi thông tin chủ thể thay đổi, khi chính sách yêu cầu thay khóa hoặc khi có sự cố liên quan đến khóa riêng hay CA.

Luân chuyển có thể bao gồm một hoặc nhiều thay đổi:

- Phát hành chứng chỉ mới với cùng khóa công khai.
- Tạo cặp khóa mới rồi xin chứng chỉ mới tương ứng.
- Thay đổi CA phát hành hoặc đường dẫn chứng nhận.
- Thay đổi mục đích, thuộc tính hoặc giới hạn sử dụng chứng chỉ.
- Thu hồi chứng chỉ cũ và chuyển các bên phụ thuộc sang chứng chỉ mới.

Không nên xem tất cả các trường hợp này là giống nhau. Gia hạn với cùng khóa có thể ít thay đổi đối với bên xác minh ghim khóa công khai, nhưng vẫn thay đổi nội dung chứng chỉ và thời hạn. Luân chuyển sang khóa mới ảnh hưởng cả chứng chỉ, vật liệu khóa, cấu hình pinning nếu có và các bên cần tin cậy khóa mới.

### Gia hạn và thay khóa

| Hình thức | Thay đổi chính | Điểm cần chú ý |
|---|---|---|
| Gia hạn, giữ nguyên khóa | Cấp chứng chỉ mới dùng lại khóa công khai hiện tại | Cần đánh giá tuổi đời và mức độ an toàn của khóa cũ; pin toàn bộ chứng chỉ có thể phải cập nhật |
| Cấp chứng chỉ với khóa mới | Tạo cặp khóa mới và phát hành chứng chỉ tương ứng | Phải phân phối khóa công khai mới, cập nhật pin hoặc cấu hình tin cậy và bảo vệ khóa riêng mới |
| Chuyển CA | Thay CA hoặc đường dẫn chứng nhận | Các bên cần tin cậy CA mới và xây dựng được chuỗi chứng nhận phù hợp |
| Thu hồi khẩn cấp | Ngừng tin cậy chứng chỉ trước hạn | Cần loại bỏ khóa hoặc chứng chỉ bị ảnh hưởng; ưu tiên chặn rủi ro hơn duy trì tương thích |

Khi có nghi ngờ khóa riêng bị lộ, việc cấp một chứng chỉ mới nhưng tiếp tục dùng lại chính khóa đó không giải quyết được nguyên nhân. Cần tạo khóa mới, đánh giá phạm vi ảnh hưởng và thu hồi chứng chỉ liên quan theo quy trình ứng phó.

## 2. Vì sao cần khoảng chuyển tiếp?

Chứng chỉ thường được dùng bởi nhiều thành phần: dịch vụ phát hành, máy chủ, thiết bị, người dùng, đối tác, bộ cân bằng tải, hệ thống giám sát và các bên xác minh. Những thành phần này không phải lúc nào cũng được cập nhật đồng thời.

Nếu chuyển đổi diễn ra tại một thời điểm mà tất cả bên phụ thuộc chưa sẵn sàng, có thể xảy ra:

- Client chưa biết khóa hoặc CA mới và từ chối kết nối.
- Một số nút dịch vụ vẫn trình chứng chỉ cũ trong khi nút khác đã dùng chứng chỉ mới.
- Kho tin cậy hoặc cấu hình pinning ở một nhóm thiết bị chưa được cập nhật.
- Chứng chỉ trung gian mới chưa được phân phối đầy đủ để bên xác minh xây dựng đường dẫn.
- Tài liệu vận hành, hệ thống giám sát hoặc đối tác vẫn tham chiếu chứng chỉ cũ.

Khoảng chuyển tiếp tạo thời gian để phân phối và kiểm tra thay đổi. Nó có thể cho phép hai chứng chỉ cùng còn hiệu lực, nhưng **cùng còn hiệu lực không có nghĩa mọi bên đều tự động chấp nhận cả hai**. Bên xác minh vẫn phải có chuỗi tin cậy, cấu hình, pin và chính sách phù hợp.

### Minh họa khoảng chồng lấn

~~~text
Thời gian  ---------------------------------------------------->

Chứng chỉ cũ:       [===========================]
Chứng chỉ mới:                   [===========================]
                    <--- khoảng chuyển tiếp --->

Triển khai:
Chuẩn bị pin/tin cậy mới ---> Chuyển dịch vụ ---> Theo dõi ---> Gỡ cũ
~~~

Khoảng chồng lấn là phần thời gian mà cả chứng chỉ cũ và mới có thể còn hiệu lực. Tổ chức cần xác định khoảng này theo thời gian phân phối cấu hình, mức độ phân tán của hệ thống, thời hạn cập nhật client và rủi ro bảo mật. Không nên kéo dài khoảng chồng lấn chỉ để tránh xử lý các bên phụ thuộc chưa được quản lý.

## 3. Điều kiện để khoảng chuyển tiếp hoạt động

Khoảng chuyển tiếp chỉ có ích khi các điều kiện kỹ thuật và vận hành được đáp ứng.

### Chứng chỉ mới đã được cấp và kiểm tra

Trước khi đưa vào sử dụng, cần kiểm tra:

- Chứng chỉ được phát hành bởi CA được tin cậy theo chính sách.
- Danh tính hoặc tên chủ thể khớp với dịch vụ, thiết bị hoặc người dùng dự kiến.
- Not Before và Not After phù hợp với kế hoạch triển khai.
- Mục đích sử dụng và các giới hạn của chứng chỉ phù hợp.
- Chuỗi chứng nhận đầy đủ và có thể được các bên mục tiêu xây dựng.
- Trạng thái thu hồi và các điều kiện kiểm tra liên quan được đáp ứng.
- Khóa riêng tương ứng được bảo vệ và có thể sử dụng bởi đúng chủ thể.

Nếu có pinning, phải xác định pin nào được dùng và pin mới đã được phân phối qua kênh đáng tin cậy. Không được giả định rằng một chứng chỉ hợp lệ theo PKI sẽ tự động vượt qua kiểm tra pin của client.

### Hai khóa riêng được quản lý đúng cách

Khi luân chuyển sang cặp khóa mới, khóa riêng cũ và mới có thể cùng tồn tại trong một khoảng thời gian. Việc này phải có kiểm soát:

- Giới hạn người hoặc thành phần được phép truy cập từng khóa.
- Ghi nhận khóa nào đang được sử dụng cho từng dịch vụ.
- Không sao chép khóa riêng qua kênh không được bảo vệ.
- Tránh dùng khóa cũ để ký hoặc xác thực sau thời điểm chuyển đổi đã định.
- Có quy trình thu hồi quyền truy cập và hủy vật liệu khóa cũ khi hoàn tất.

Nếu khóa cũ bị nghi ngờ xâm phạm, không duy trì nó chỉ để tạo khoảng chuyển tiếp thuận tiện.

### Các bên xác minh đã sẵn sàng

Tổ chức cần biết bên nào xác minh chứng chỉ và cách các bên đó nhận cập nhật. Điều này bao gồm client do tổ chức quản lý, đối tác bên ngoài, thiết bị ít khi kết nối, hệ thống cũ và các dịch vụ phụ thuộc gián tiếp.

Một kế hoạch chỉ cập nhật máy chủ mà không tính đến client có pin, kho tin cậy hoặc chính sách riêng có thể khiến kết nối thất bại dù máy chủ đã được cấu hình đúng.

## 4. Quy trình luân chuyển theo kế hoạch

Một quy trình có thể chia thành các giai đoạn để giảm rủi ro và dễ xác định điểm kiểm tra.

### Giai đoạn 1: khảo sát và lập kế hoạch

1. Lập danh sách chứng chỉ sắp hết hạn hoặc cần thay thế.
2. Xác định chủ thể, dịch vụ, CA, khóa công khai, khóa riêng và mọi hệ thống phụ thuộc.
3. Xác định lần thay đổi là gia hạn cùng khóa, thay khóa hay chuyển CA.
4. Kiểm tra các bên xác minh có pinning, kho tin cậy riêng hoặc cơ chế kiểm tra bổ sung hay không.
5. Xác định thời điểm bắt đầu, thời lượng chuyển tiếp, thời điểm ngừng dùng chứng chỉ cũ và người chịu trách nhiệm.
6. Xác định điều kiện thành công, điều kiện dừng triển khai và tiêu chí quay lui.

Kết quả của giai đoạn này là một kế hoạch thay đổi có thể kiểm tra, bao gồm danh sách phụ thuộc, mốc thời gian và người chịu trách nhiệm.

### Giai đoạn 2: cấp phát và chuẩn bị chứng chỉ mới

1. Tạo khóa mới nếu kế hoạch yêu cầu luân chuyển khóa.
2. Bảo vệ khóa riêng và xác nhận đúng chủ thể có quyền sử dụng.
3. Gửi yêu cầu cấp chứng chỉ với thông tin danh tính và mục đích phù hợp.
4. Kiểm tra nội dung chứng chỉ, thời hạn, chuỗi chứng nhận và trạng thái.
5. Chuẩn bị các chứng chỉ trung gian cần thiết và cấu hình tin cậy liên quan.
6. Tạo hoặc cập nhật pin dự phòng nếu có áp dụng pinning.
7. Phân phối cấu hình mới tới các bên phụ thuộc qua kênh có xác thực nguồn và bảo vệ tính toàn vẹn.

Ở giai đoạn này, dịch vụ có thể tiếp tục dùng chứng chỉ cũ. Chứng chỉ mới được chuẩn bị và kiểm tra trước khi chuyển lưu lượng thực tế.

### Giai đoạn 3: thử nghiệm trước khi chuyển

Thử nghiệm cần bao phủ các trường hợp đại diện:

- Bên xác minh nhận chứng chỉ mới và xây dựng được đường dẫn tin cậy.
- Tên chủ thể, thời hạn, mục đích sử dụng và trạng thái chứng chỉ được chấp nhận.
- Pin mới khớp với chứng chỉ hoặc khóa dự kiến.
- Các client phiên bản khác nhau có thể kết nối theo chính sách.
- Các dịch vụ phụ thuộc có thể xác thực hai chiều nếu yêu cầu.
- Quy trình quay lui đã được diễn tập và không phụ thuộc vào khóa hoặc CA đang bị loại bỏ.

Không chỉ thử một nút dịch vụ hoặc một loại client. Các cấu hình khác nhau có thể tạo ra kết quả khác nhau.

### Giai đoạn 4: chuyển đổi có kiểm soát

1. Bắt đầu trong cửa sổ thay đổi đã được phê duyệt.
2. Chuyển một nhóm nhỏ dịch vụ hoặc một phần lưu lượng sang chứng chỉ mới nếu kiến trúc cho phép.
3. Xác minh kết nối, danh tính và các chức năng cần thiết.
4. Mở rộng chuyển đổi theo từng nhóm sau khi tiêu chí kiểm tra đạt.
5. Theo dõi lỗi xác thực, lỗi chuỗi chứng nhận, lỗi pin và tỷ lệ kết nối thất bại.
6. Giữ chứng chỉ cũ trong trạng thái dự phòng chỉ trong phạm vi thời gian và điều kiện đã định.

Nếu hệ thống không hỗ trợ chuyển từng phần, có thể cần một lần chuyển đổi đồng bộ. Khi đó, chuẩn bị và kiểm tra trước càng quan trọng vì khả năng giảm phạm vi ảnh hưởng trong lúc triển khai thấp hơn.

### Giai đoạn 5: kết thúc chuyển đổi

1. Xác nhận các bên phụ thuộc quan trọng đã dùng chứng chỉ mới.
2. Xác nhận không còn lưu lượng hợp lệ phụ thuộc chứng chỉ cũ.
3. Ngừng sử dụng khóa riêng cũ.
4. Thu hồi chứng chỉ cũ khi phù hợp với chính sách và kế hoạch.
5. Gỡ pin cũ, cấu hình cũ hoặc đường dẫn tin cậy cũ khi không còn cần thiết.
6. Hủy hoặc lưu trữ vật liệu khóa cũ theo chính sách bảo mật và lưu giữ.
7. Cập nhật hồ sơ tài sản, thời hạn và lịch luân chuyển tiếp theo.

Không nên đánh dấu hoàn tất chỉ vì máy chủ chính đã trình chứng chỉ mới. Cần xác nhận cả các hệ thống phụ thuộc và đường xử lý dự phòng.

## 5. Kế hoạch quay lui

Quay lui là đưa dịch vụ trở lại trạng thái đã biết là hoạt động được khi việc chuyển đổi mới gây lỗi nghiêm trọng. Kế hoạch quay lui cần được xác định trước khi triển khai, bao gồm hành động, người có quyền quyết định, thời gian tối đa và điều kiện an toàn.

### Khi nào có thể quay lui?

Quay lui về chứng chỉ hoặc khóa cũ chỉ được xem xét nếu tất cả điều kiện cần thiết đều đúng:

- Chứng chỉ cũ vẫn nằm trong khoảng hiệu lực tại thời điểm sử dụng.
- Chứng chỉ cũ chưa bị thu hồi và vẫn đáp ứng chính sách.
- Khóa riêng cũ chưa bị nghi ngờ xâm phạm hoặc mất kiểm soát.
- CA và đường dẫn tin cậy cũ vẫn được chấp nhận.
- Việc sử dụng lại chứng chỉ cũ không vi phạm yêu cầu bảo mật hoặc quyết định ứng phó sự cố.
- Nguyên nhân lỗi của chứng chỉ mới đã được xác định đủ rõ để việc quay lui không che giấu một sự cố đang tiếp diễn.

Nếu một trong các điều kiện an toàn không được đáp ứng, không được khôi phục chứng chỉ hoặc khóa cũ chỉ để làm dịch vụ hoạt động trở lại.

### Khi nào không được quay lui?

Không quay lui về khóa hoặc chứng chỉ cũ nếu:

- Khóa riêng cũ bị lộ, bị đánh cắp hoặc có dấu hiệu bị sử dụng trái phép.
- Chứng chỉ cũ đã bị thu hồi.
- CA cũ bị xâm phạm hoặc đã bị loại khỏi tập tin cậy vì lý do bảo mật.
- Chứng chỉ cũ đã hết hạn hoặc không còn đáp ứng chính sách.
- Việc quay lui sẽ mở lại đường truy cập đã bị chặn do một sự cố bảo mật.

Trong các trường hợp này, cần chuyển sang phương án khôi phục bằng khóa và chứng chỉ thay thế đã được xác minh, hoặc duy trì từ chối truy cập đối với thành phần chưa an toàn cho tới khi khôi phục xong.

### Quy trình quay lui tham khảo

1. Dừng mở rộng triển khai và cô lập nhóm đang gặp lỗi nếu cần.
2. Ghi nhận thời điểm, phạm vi, loại lỗi và các thay đổi vừa thực hiện.
3. Xác định lỗi là lỗi tương thích, cấu hình, đường dẫn chứng nhận, pinning hay dấu hiệu xâm phạm khóa.
4. Đánh giá các điều kiện an toàn để sử dụng lại chứng chỉ cũ.
5. Nếu đủ điều kiện, khôi phục cấu hình trước đó qua kênh quản trị đáng tin cậy.
6. Xác minh lại danh tính, chuỗi chứng nhận, thời hạn, trạng thái thu hồi và chức năng dịch vụ.
7. Theo dõi sau quay lui và lập kế hoạch sửa nguyên nhân trước lần triển khai tiếp theo.

Quay lui cấu hình không nhất thiết đồng nghĩa quay lui khóa. Có thể khôi phục một phần cấu hình dịch vụ trong khi vẫn giữ khóa mới, nếu lỗi nằm ở một thành phần cấu hình và việc đó không làm giảm an toàn. Phải xác định rõ thành phần nào được khôi phục để tránh vô tình đưa khóa cũ trở lại.

## 6. Ví dụ: thay chứng chỉ máy chủ theo lịch

Một dịch vụ đang dùng chứng chỉ A, dự kiến hết hạn sau vài tuần. Tổ chức quyết định phát hành chứng chỉ B với cặp khóa mới. Nhiều client xác minh dịch vụ bằng chuỗi chứng nhận công khai; một số client còn ghim khóa công khai A.

Kế hoạch có thể thực hiện như sau:

| Giai đoạn | Dịch vụ | Client và bên xác minh | Điểm kiểm tra |
|---|---|---|---|
| Khảo sát | Tiếp tục dùng A | Ghi nhận các client ghim khóa A | Xác định đầy đủ phụ thuộc |
| Chuẩn bị | Tạo khóa mới và nhận chứng chỉ B | Phân phối pin B và cấu hình tin cậy cần thiết | Xác minh B và pin B |
| Thử nghiệm | Một môi trường thử dùng B | Client đại diện kiểm tra kết nối | Xác nhận chuỗi, danh tính, thời hạn và pin |
| Chuyển đổi | Chuyển dần sang B | Client chấp nhận A và B trong khoảng đã hoạch định | Theo dõi lỗi và tỷ lệ thành công |
| Hoàn tất | Chỉ dùng B | Gỡ pin A sau khi xác nhận phụ thuộc đã chuyển | Xác nhận không còn bên cần A |
| Dọn dẹp | Ngừng khóa A và xử lý chứng chỉ A | Cập nhật hồ sơ và lịch luân chuyển | Kiểm tra trạng thái cuối |

Nếu B gây lỗi do một nhóm client chưa nhận pin mới, tổ chức có thể tạm dừng mở rộng và quay về A trong thời gian ngắn nếu A vẫn an toàn, còn hiệu lực và chưa bị thu hồi. Sau đó, cần phân phối pin B qua kênh cập nhật đáng tin cậy và thử lại.

Nếu phát hiện khóa riêng A đã bị sao chép trái phép, tình huống hoàn toàn khác. Không được quay về A dù nó vẫn còn thời hạn. Cần chặn tin cậy A, thay khóa và chứng chỉ, phân phối cấu hình mới qua kênh độc lập và xử lý các client chưa cập nhật theo chính sách an toàn.

## 7. Luân chuyển CA và đường dẫn chứng nhận

Khi chuyển CA, khoảng chuyển tiếp có thể phức tạp hơn vì bên xác minh cần tin cậy một đường dẫn chứng nhận mới. Việc cấp chứng chỉ chủ thể mới chưa đủ nếu client chưa tin CA mới hoặc không nhận được chứng chỉ trung gian cần thiết.

Kế hoạch chuyển CA nên xem xét:

- CA mới đã được đưa vào kho tin cậy của các bên liên quan theo quy trình phê duyệt.
- Chứng chỉ trung gian được phân phối đầy đủ và có thể xây dựng đường dẫn.
- Các chứng chỉ chủ thể mới có danh tính và mục đích phù hợp.
- Pin CA hoặc pin khóa công khai được cập nhật nếu có sử dụng.
- Đường dẫn cũ và mới được thử nghiệm trong các cấu hình client đại diện.
- Thời điểm ngừng tin cậy CA cũ được xác định rõ.

Một số tổ chức dùng chứng chỉ ký chéo để hỗ trợ chuyển đổi giữa các hệ thống tin cậy. Việc này có thể tạo nhiều đường dẫn hợp lệ khác nhau, nhưng không bảo đảm mọi client đều chọn cùng một đường dẫn. Cần kiểm tra thực tế trên các bên xác minh mục tiêu và loại bỏ đường dẫn cũ khi không còn an toàn hoặc không còn cần thiết.

Nếu CA cũ bị xâm phạm, không nên duy trì tin cậy CA cũ chỉ vì một số client chưa được cập nhật. Phải đánh giá rủi ro, thu hồi hoặc loại bỏ tin cậy theo quyết định ứng phó và cung cấp kênh cập nhật độc lập cho các client.

## 8. Giám sát và tiêu chí thành công

Trong khoảng chuyển tiếp, giám sát cần giúp phân biệt lỗi do chứng chỉ mới với lỗi sẵn có của dịch vụ. Các chỉ số và sự kiện có thể gồm:

- Số lượng kết nối thành công và thất bại theo nhóm client.
- Lỗi chứng chỉ chưa có hiệu lực hoặc đã hết hạn.
- Lỗi xác minh chữ ký, chuỗi chứng nhận hoặc tên chủ thể.
- Lỗi do pin chứng chỉ hoặc khóa công khai không khớp.
- Lỗi kiểm tra trạng thái thu hồi hoặc thông tin trạng thái quá cũ.
- Tỷ lệ client còn sử dụng chứng chỉ hoặc pin cũ.
- Tình trạng phân phối cấu hình mới và phiên bản cập nhật.
- Các cảnh báo về truy cập khóa riêng hoặc hoạt động ký bất thường.

Tiêu chí hoàn tất nên đo được, ví dụ:

1. Tất cả dịch vụ thuộc phạm vi đã chuyển sang chứng chỉ mới.
2. Các nhóm client được hỗ trợ xác minh chứng chỉ mới thành công.
3. Không còn lỗi pin hoặc đường dẫn chứng nhận chưa được giải quyết.
4. Không còn lưu lượng hợp lệ phụ thuộc chứng chỉ cũ.
5. Khóa cũ đã ngừng sử dụng và được xử lý theo chính sách.
6. Chứng chỉ cũ đã được thu hồi hoặc để hết hạn theo quyết định đã ghi nhận.
7. Hồ sơ thay đổi và kết quả kiểm tra đã được lưu.

Không nên chỉ dựa vào việc không thấy lỗi trong một khoảng ngắn. Một số thiết bị chỉ kết nối định kỳ, nên cần xét chu kỳ hoạt động và thời gian cập nhật thực tế của chúng.

## 9. Quản lý rủi ro và trách nhiệm

Luân chuyển chứng chỉ thường liên quan nhiều nhóm. Cần chỉ rõ trách nhiệm để tránh khoảng trống trong phê duyệt và xử lý sự cố.

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ sở hữu dịch vụ | Xác định tác động nghiệp vụ, thời điểm chuyển đổi và tiêu chí chấp nhận |
| Nhóm quản lý PKI/CA | Cấp phát, xác minh, thu hồi và quản lý chuỗi chứng nhận |
| Nhóm vận hành | Triển khai cấu hình, giám sát và thực hiện quay lui được phê duyệt |
| Nhóm bảo mật | Đánh giá rủi ro khóa, pinning, CA và quyết định ứng phó sự cố |
| Chủ sở hữu client hoặc đối tác | Xác nhận khả năng nhận pin, chứng chỉ và cấu hình tin cậy mới |

Các quyết định quan trọng cần được ghi lại: vì sao luân chuyển, khóa nào được thay, chứng chỉ nào bị ảnh hưởng, thời gian chuyển tiếp, điều kiện quay lui và người phê duyệt. Hồ sơ này hỗ trợ điều tra khi có sự cố và giúp lần luân chuyển sau có thể dự đoán hơn.

## 10. Những lỗi thường gặp

- **Chỉ thay chứng chỉ trên máy chủ:** các client có pin hoặc kho tin cậy riêng vẫn có thể từ chối kết nối.
- **Không phân biệt gia hạn và thay khóa:** giữ khóa cũ có thể không xử lý được rủi ro tuổi đời hoặc lộ khóa.
- **Cho rằng khoảng chồng lấn tự giải quyết tương thích:** hai chứng chỉ cùng hạn không bảo đảm mọi bên đã tin cậy cả hai.
- **Không chuẩn bị pin dự phòng:** client có thể bị khóa kết nối khi khóa mới được đưa vào sử dụng.
- **Không kiểm tra chuỗi trung gian:** chứng chỉ chủ thể mới có thể hợp lệ nhưng client không xây dựng được đường dẫn.
- **Quay lui theo cảm tính:** khôi phục chứng chỉ cũ khi chưa xác minh thời hạn, trạng thái thu hồi hoặc tình trạng khóa có thể tái mở lỗ hổng.
- **Dùng lại khóa bị nghi ngờ xâm phạm:** tạo chứng chỉ mới cho cùng khóa không loại bỏ nguy cơ từ khóa riêng đã lộ.
- **Giữ chứng chỉ cũ vô thời hạn:** làm tăng bề mặt tin cậy và khiến việc dọn dẹp khó kiểm soát.
- **Không có người quyết định dừng:** triển khai có thể tiếp tục dù lỗi đang lan rộng vì không ai được giao quyền tạm dừng.
- **Không kiểm tra client ít hoạt động:** các thiết bị kết nối theo chu kỳ có thể thất bại sau khi khoảng chuyển tiếp đã kết thúc.

## 11. Bài tập tự kiểm tra

1. Một chứng chỉ sắp hết hạn và tổ chức muốn cấp chứng chỉ mới nhưng giữ nguyên khóa. Hãy nêu các lợi ích, rủi ro và kiểm tra cần làm trước khi quyết định.
2. Một dịch vụ chuyển sang cặp khóa mới nhưng client đang ghim khóa cũ. Hãy xây dựng kế hoạch phân phối pin mới trước khi chuyển dịch vụ.
3. Xác định khoảng chuyển tiếp phù hợp cho hệ thống có nhiều thiết bị chỉ kết nối một lần mỗi tuần. Những dữ liệu nào cần biết trước khi chọn thời lượng?
4. Trong lúc chuyển đổi, chứng chỉ mới gây lỗi xác minh chuỗi trên một nhóm client. Hãy nêu các bước dừng triển khai, chẩn đoán và quyết định quay lui.
5. Chứng chỉ cũ vẫn còn hạn nhưng khóa riêng bị nghi ngờ đã bị sao chép. Có được quay lui không? Giải thích điều kiện an toàn và phương án thay thế.
6. Một tổ chức chuyển từ CA cũ sang CA mới. Lập danh sách các thành phần cần cập nhật và tiêu chí để ngừng tin cậy CA cũ.
7. Đề xuất các chỉ số giám sát và tiêu chí hoàn tất cho một lần luân chuyển chứng chỉ trong hệ thống có nhiều dịch vụ và đối tác.

## Kết luận

Luân chuyển chứng chỉ an toàn đòi hỏi chuẩn bị chứng chỉ và khóa mới, cập nhật các bên xác minh, chuyển dịch vụ có kiểm soát, giám sát kết quả và ngừng tin cậy tài sản cũ đúng thời điểm. Khoảng chuyển tiếp giúp các thành phần có thời gian thích nghi nhưng cần giới hạn rõ ràng. Kế hoạch quay lui chỉ được sử dụng khi chứng chỉ và khóa cũ vẫn đáng tin cậy, còn hiệu lực và chưa bị thu hồi. Khi có dấu hiệu xâm phạm khóa hoặc CA, phải loại bỏ tin cậy cũ và khôi phục bằng vật liệu mới đã xác minh. Phân biệt rõ các trường hợp này giúp duy trì dịch vụ mà vẫn bảo vệ được ranh giới tin cậy.
