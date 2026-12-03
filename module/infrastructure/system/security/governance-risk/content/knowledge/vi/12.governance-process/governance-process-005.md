# Quy trình audit evidence

Audit evidence (bằng chứng kiểm toán) là thông tin được thu thập và đánh giá để hỗ trợ kết luận về việc quản trị, quản lý rủi ro và kiểm soát có được thiết kế, triển khai và vận hành phù hợp hay không. Trong an toàn thông tin, bằng chứng có thể là chính sách đã phê duyệt, hồ sơ đánh giá rủi ro, danh sách quyền truy cập, nhật ký hệ thống, ticket xử lý sự cố, kết quả kiểm thử khôi phục, hợp đồng nhà cung cấp hoặc xác nhận của người chịu trách nhiệm.

Một quy trình audit evidence tốt giúp người đánh giá chứng minh kết luận bằng thông tin có nguồn gốc, liên quan và đủ tin cậy. Quy trình cũng giúp tổ chức bảo vệ dữ liệu nhạy cảm, tránh làm thay đổi chứng cứ gốc, truy xuất được ai đã cung cấp và xử lý bằng chứng như thế nào, đồng thời lưu hồ sơ phục vụ rà soát và kiểm toán sau này.

Trong module **SECURITY_GOVERNANCE_RISK**, việc quản lý bằng chứng kết nối yêu cầu chính sách với hoạt động thực tế: tổ chức không chỉ cần xác định trách nhiệm và biện pháp ứng phó rủi ro mà còn phải chứng minh quyết định, kiểm soát và hành động đã diễn ra. Bài học này trình bày quy trình từ lập kế hoạch đến kết thúc lưu giữ bằng chứng.

## 1. Bằng chứng kiểm toán là gì?

Bằng chứng kiểm toán là thông tin mà người đánh giá sử dụng để hình thành nhận định và kết luận theo mục tiêu, tiêu chí và phạm vi đã xác định. Bằng chứng cần hỗ trợ trả lời một câu hỏi cụ thể, chẳng hạn:

- Chính sách quản lý truy cập đã được phê duyệt đúng thẩm quyền và còn hiệu lực không?
- Quyền truy cập của nhân viên được cấp theo yêu cầu và phê duyệt hợp lệ không?
- Các tài khoản đặc quyền có được rà soát theo chu kỳ quy định không?
- Rủi ro nhà cung cấp có được đánh giá trước khi dịch vụ xử lý dữ liệu không?
- Bản sao lưu có được kiểm thử khôi phục và xử lý phát hiện không?
- Quyết định chấp nhận rủi ro có đúng thẩm quyền, có thời hạn và được rà soát không?

Bằng chứng không chỉ là tài liệu do đơn vị được kiểm toán cung cấp. Nó có thể đến từ hệ thống, quan sát trực tiếp, xác nhận độc lập, kiểm tra mẫu hoặc phân tích dữ liệu. Người đánh giá phải xem xét chất lượng của thông tin, bối cảnh tạo ra nó và mối liên hệ với tiêu chí kiểm toán.

Cần phân biệt:

- **Bằng chứng kiểm toán:** thông tin được dùng để hỗ trợ kết luận.
- **Hồ sơ kiểm toán (audit documentation/workpapers):** tài liệu do nhóm kiểm toán lưu để ghi lại mục tiêu, thủ tục, mẫu, bằng chứng đã xem xét, phân tích và kết luận.
- **Hồ sơ vận hành:** tài liệu được tạo trong hoạt động thường ngày, chẳng hạn ticket, nhật ký phê duyệt hoặc báo cáo rà soát quyền. Hồ sơ vận hành có thể trở thành bằng chứng kiểm toán khi phù hợp với mục tiêu và được xác minh.

Một tài liệu tồn tại không tự động chứng minh kiểm soát có hiệu lực. Chính sách mô tả điều tổ chức yêu cầu; biên bản, nhật ký và kết quả kiểm tra có thể cho thấy yêu cầu đã được thực hiện trong thực tế.

## 2. Nguyên tắc khi quản lý bằng chứng

Quy trình cần bảo đảm bằng chứng được thu thập đúng mục đích, xử lý có trách nhiệm và không làm suy giảm độ tin cậy.

Các nguyên tắc cốt lõi:

1. **Liên quan đến mục tiêu:** chỉ thu thập thông tin cần thiết để trả lời câu hỏi kiểm toán.
2. **Đủ và phù hợp:** lượng bằng chứng và chất lượng bằng chứng phải hỗ trợ được kết luận.
3. **Có nguồn gốc:** ghi rõ hệ thống, cá nhân hoặc đơn vị cung cấp, thời điểm và cách thu thập.
4. **Giữ nguyên tính toàn vẹn:** tránh sửa đổi nguồn gốc; mọi thao tác trích xuất, lọc, chuyển đổi hoặc biên tập phải được ghi nhận.
5. **Có thể truy xuất:** mỗi bằng chứng có mã tham chiếu và liên kết đến tiêu chí, thủ tục kiểm toán và kết luận.
6. **Bảo mật và tối thiểu hóa:** chỉ thu thập dữ liệu cần thiết, giới hạn người được truy cập và che thông tin không cần cho mục tiêu.
7. **Khách quan:** phân biệt sự kiện được quan sát với giải thích của người cung cấp và nhận định của người đánh giá.
8. **Lưu giữ có kiểm soát:** xác định thời hạn, nơi lưu, quyền truy cập và cách kết thúc lưu giữ.

Mức độ kiểm soát cần tương xứng với loại bằng chứng. Một bản chính sách công khai nội bộ có thể chỉ cần lưu phiên bản và nguồn. Bằng chứng có dữ liệu cá nhân, nhật ký nhạy cảm hoặc có thể được dùng trong điều tra tranh chấp cần kiểm soát truy cập và lịch sử xử lý chặt chẽ hơn.

## 3. Các loại bằng chứng thường gặp trong audit an toàn thông tin

Mỗi loại bằng chứng có ưu điểm và giới hạn riêng. Người đánh giá nên chọn nguồn phù hợp với câu hỏi cần trả lời.

| Loại bằng chứng | Ví dụ | Có thể hỗ trợ kết luận về |
|---|---|---|
| Tài liệu quản trị | Chính sách, tiêu chuẩn, quy trình, quyết định phê duyệt | Thiết kế, thẩm quyền và yêu cầu được xác lập |
| Hồ sơ giao dịch | Ticket cấp quyền, phê duyệt thay đổi, yêu cầu ngoại lệ | Một hoạt động cụ thể đã được yêu cầu và xử lý |
| Nhật ký hệ thống | Nhật ký đăng nhập, thay đổi quyền, sự kiện quản trị | Hoạt động được hệ thống ghi nhận trong một khoảng thời gian |
| Báo cáo kiểm soát | Báo cáo rà soát quyền, báo cáo lỗ hổng, báo cáo sao lưu | Kết quả kiểm soát hoặc hoạt động giám sát |
| Cấu hình và dữ liệu xuất | Danh sách tài khoản, cấu hình MFA, danh mục tài sản | Trạng thái tại thời điểm trích xuất |
| Quan sát trực tiếp | Quan sát thao tác, quy trình hoặc điều kiện vật lý | Cách hoạt động diễn ra tại thời điểm quan sát |
| Phỏng vấn và xác nhận | Giải thích của chủ sở hữu, xác nhận của nhà cung cấp | Bối cảnh, trách nhiệm và thông tin cần kiểm chứng thêm |
| Kiểm tra hoặc thử nghiệm | Thử khôi phục, kiểm tra quyền, tái thực hiện một bước kiểm soát | Hiệu quả của một phần thiết kế hoặc vận hành |
| Bằng chứng bên thứ ba | Báo cáo bảo đảm, chứng nhận, kết quả đánh giá độc lập | Kiểm soát được bên ngoài đánh giá trong phạm vi xác định |

Không nên mặc định một loại bằng chứng luôn đáng tin hơn mọi loại khác. Giá trị phụ thuộc vào câu hỏi, nguồn tạo, cách kiểm soát và khả năng xác minh. Phỏng vấn hữu ích để hiểu quy trình nhưng thường cần được đối chiếu với hồ sơ hoặc quan sát. Ảnh chụp màn hình có thể cho thấy trạng thái ở một thời điểm nhưng thường không chứng minh được toàn bộ chu kỳ kiểm soát.

## 4. Liên kết bằng chứng với tiêu chí và mục tiêu kiểm toán

Trước khi yêu cầu tài liệu, người đánh giá cần xác định mình muốn kết luận điều gì. Nếu không, việc thu thập dễ trở thành danh sách tài liệu dài nhưng không trả lời được vấn đề.

Một mục tiêu kiểm toán nên được chuyển thành các tiêu chí và câu hỏi kiểm tra cụ thể.

Ví dụ với kiểm soát rà soát quyền truy cập:

- **Mục tiêu:** xác định quyền truy cập có được rà soát và điều chỉnh phù hợp không.
- **Tiêu chí:** chính sách hoặc tiêu chuẩn nội bộ quy định chủ sở hữu hệ thống phải rà soát quyền theo chu kỳ và xử lý quyền không còn cần thiết.
- **Câu hỏi kiểm tra:** các hệ thống trong phạm vi có danh sách quyền đầy đủ không; việc rà soát có được thực hiện đúng kỳ không; người rà soát có thẩm quyền không; quyền không phù hợp có được thu hồi không?
- **Bằng chứng cần xem:** danh mục hệ thống, danh sách tài khoản, lịch rà soát, xác nhận của chủ sở hữu, ticket thu hồi và nhật ký thay đổi.

Có thể lập ma trận liên kết:

| Mục tiêu/tiêu chí | Câu hỏi kiểm toán | Bằng chứng dự kiến | Thủ tục kiểm tra |
|---|---|---|---|
| Quyền được phê duyệt | Mỗi quyền có căn cứ và người phê duyệt phù hợp? | Ticket, phê duyệt, danh sách quyền | Chọn mẫu và đối chiếu người dùng, vai trò, quyền và phê duyệt |
| Rà soát định kỳ | Chủ sở hữu có rà soát đúng kỳ? | Kế hoạch, biên bản, xác nhận rà soát | Đối chiếu kỳ phải rà soát với kỳ đã hoàn thành |
| Thu hồi quyền | Quyền không còn cần thiết có được xử lý? | Danh sách nhân sự thay đổi, ticket thu hồi, log | Lần theo mẫu từ sự kiện thay đổi đến trạng thái quyền |
| Quyền đặc quyền | Quyền nhạy cảm có được kiểm soát tăng cường? | Danh sách tài khoản đặc quyền, phê duyệt, log | Xác minh chủ sở hữu, mục đích, phê duyệt và rà soát |

Mỗi bằng chứng thu thập nên được liên kết đến ít nhất một tiêu chí hoặc thủ tục. Nếu không thể giải thích bằng chứng hỗ trợ kết luận nào, cần cân nhắc liệu nó có thực sự cần thiết.

## 5. Lập kế hoạch thu thập bằng chứng

Kế hoạch thu thập giúp xác định phạm vi, nguồn, người cung cấp, thời gian và cách kiểm tra. Kế hoạch phải phù hợp với mức rủi ro và mục tiêu kiểm toán.

Trước khi bắt đầu, hãy xác định:

- Phạm vi đơn vị, hệ thống, quy trình và khoảng thời gian.
- Mục tiêu, tiêu chí và các rủi ro trọng yếu cần kiểm tra.
- Kiểm soát nào cần đánh giá về thiết kế, triển khai hoặc vận hành.
- Nguồn bằng chứng và người có quyền cung cấp.
- Dữ liệu nhạy cảm có thể xuất hiện và biện pháp bảo vệ.
- Phương pháp kiểm tra: rà soát tài liệu, phỏng vấn, quan sát, kiểm tra mẫu hoặc tái thực hiện.
- Quy mô và cách chọn mẫu.
- Thời hạn cung cấp, đầu mối trao đổi và cách xử lý thiếu dữ liệu.
- Nơi lưu và quyền truy cập hồ sơ kiểm toán.

Một kế hoạch bằng chứng nên cho thấy mối quan hệ giữa câu hỏi, nguồn, thủ tục và kết quả mong đợi. Có thể dùng ma trận kiểm toán hoặc chương trình kiểm toán để quản lý.

## 6. Gửi yêu cầu bằng chứng

Yêu cầu bằng chứng cần cụ thể để đơn vị cung cấp hiểu đúng phạm vi và tránh gửi thừa hoặc thiếu.

Một yêu cầu tốt nên ghi:

1. Mã yêu cầu và mục tiêu kiểm toán liên quan.
2. Tên tài liệu, dữ liệu hoặc hồ sơ cần cung cấp.
3. Hệ thống, đơn vị và khoảng thời gian được yêu cầu.
4. Định dạng mong muốn và các trường dữ liệu cần có.
5. Cách trích xuất hoặc nguồn chính thức nếu cần.
6. Thời hạn và người tiếp nhận.
7. Mức phân loại và kênh truyền gửi an toàn.
8. Cách phản hồi nếu thông tin không tồn tại hoặc không thể cung cấp.

Ví dụ yêu cầu chung “gửi danh sách tài khoản” chưa đủ rõ. Yêu cầu cụ thể hơn có thể là: “Cung cấp danh sách tài khoản đang có quyền truy cập hệ thống quản lý nhân sự tại thời điểm cuối kỳ kiểm toán, gồm mã tài khoản, trạng thái, loại tài khoản, nhóm quyền, chủ sở hữu và thời điểm trích xuất. Nêu rõ bộ lọc và các hệ thống hoặc môi trường không được bao gồm.”

Không nên yêu cầu mật khẩu, khóa bí mật, token đang hoạt động hoặc dữ liệu cá nhân không cần thiết để kiểm tra. Nếu cần xác minh một cơ chế xác thực, có thể dùng cấu hình đã che thông tin nhạy cảm, báo cáo quản trị hoặc kết quả kiểm thử phù hợp.

Nếu đơn vị không thể cung cấp, cần ghi lý do, người xác nhận, phạm vi bị ảnh hưởng và phương án thay thế. Không được tự xem việc không có hồ sơ là bằng chứng chắc chắn rằng kiểm soát chưa từng được thực hiện; cần tìm hiểu liệu có nguồn thay thế hoặc vấn đề lưu hồ sơ.

## 7. Thu thập bằng chứng theo từng phương pháp

### Rà soát tài liệu

Kiểm tra tên, mã, phiên bản, ngày hiệu lực, chủ sở hữu, người phê duyệt, phạm vi và lịch sử thay đổi. Xác minh tài liệu là bản chính thức hoặc bản được trích xuất từ kho có kiểm soát. Một bản nháp hoặc bản sao không rõ nguồn không nên được coi là chính sách hiện hành.

### Thu thập dữ liệu từ hệ thống

Ghi lại hệ thống nguồn, người trích xuất, thời điểm, múi giờ, bộ lọc, phạm vi, định dạng và mọi chuyển đổi dữ liệu. Nếu dữ liệu được xuất ra bảng tính, lưu lại cách lọc hoặc xử lý để người khác có thể tái lập kết quả.

### Quan sát trực tiếp

Ghi ngày giờ, địa điểm hoặc môi trường, người tham gia, bước được quan sát và giới hạn của quan sát. Quan sát chỉ phản ánh điều diễn ra trong khoảng thời gian đó; không tự chứng minh hoạt động được duy trì suốt kỳ kiểm toán.

### Phỏng vấn

Ghi người được hỏi, vai trò, ngày giờ, chủ đề, câu trả lời trọng yếu và tài liệu cần đối chiếu. Phân biệt nội dung người được phỏng vấn trực tiếp biết với thông tin họ nghe từ người khác. Khi kết luận có ảnh hưởng lớn, nên xác nhận lại sự kiện hoặc tìm bằng chứng độc lập.

### Kiểm tra và tái thực hiện

Xác định thủ tục, mẫu, điều kiện kiểm tra, người thực hiện, kết quả mong đợi và kết quả thực tế. Không làm thay đổi hệ thống sản xuất ngoài phạm vi được phê duyệt. Nếu thử nghiệm có thể ảnh hưởng dịch vụ hoặc dữ liệu, phải phối hợp với chủ sở hữu hệ thống và sử dụng môi trường, thời điểm cùng biện pháp bảo vệ phù hợp.

## 8. Kiểm tra tính toàn vẹn và nguồn gốc

Bằng chứng cần có thể truy xuất đến nguồn tạo ra nó. Khi tiếp nhận, người đánh giá nên ghi nhận:

- Người hoặc hệ thống cung cấp.
- Ngày giờ nhận và phương thức truyền nhận.
- Tên tệp, định dạng, kích thước hoặc mã hồ sơ.
- Phạm vi dữ liệu và thời kỳ được bao phủ.
- Bộ lọc, tham số hoặc thao tác trích xuất có liên quan.
- Tình trạng tệp và mọi thay đổi được phép sau khi nhận.
- Người tiếp nhận và nơi lưu.

Với dữ liệu điện tử có mức độ quan trọng cao hoặc có khả năng bị tranh chấp, tổ chức có thể dùng giá trị băm (hash) để kiểm tra tệp có bị thay đổi giữa các lần lưu hoặc chuyển giao hay không. Việc tính hash chỉ hỗ trợ xác minh tính nhất quán của bản dữ liệu; nó không tự chứng minh dữ liệu ban đầu là chính xác hoặc đầy đủ.

Cần giữ bản nguồn ở trạng thái chỉ đọc khi phù hợp và thực hiện phân tích trên bản làm việc. Nếu phải giải nén, chuẩn hóa, lọc, che dữ liệu hoặc chuyển định dạng, ghi rõ thao tác và giữ khả năng đối chiếu với bản gốc.

Với bằng chứng phục vụ điều tra sự cố, tranh chấp hoặc có yêu cầu bảo toàn nghiêm ngặt, cần áp dụng quy trình chain of custody (chuỗi kiểm soát bàn giao). Hồ sơ này ghi từng lần thu thập, truy cập, sao chép, bàn giao, lưu trữ và người chịu trách nhiệm. Không phải mọi tài liệu kiểm toán thông thường đều cần quy trình bàn giao pháp chứng đầy đủ; mức kiểm soát phải phù hợp với tính chất và rủi ro của bằng chứng.

## 9. Đánh giá chất lượng bằng chứng

Trước khi dùng bằng chứng để kết luận, cần đánh giá nó có đủ sức hỗ trợ nhận định hay không.

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Liên quan (relevance) | Bằng chứng có trả lời câu hỏi hoặc hỗ trợ tiêu chí đang kiểm tra không? |
| Đầy đủ (completeness) | Phạm vi, kỳ, hệ thống và trường dữ liệu có bị thiếu không? |
| Độ tin cậy (reliability) | Nguồn tạo có đáng tin, được kiểm soát và có thể xác minh không? |
| Tính chính xác (accuracy) | Dữ liệu có đúng, nhất quán và không bị sai lệch khi trích xuất không? |
| Tính kịp thời (timeliness) | Bằng chứng có thuộc thời kỳ cần kiểm tra và phản ánh trạng thái phù hợp không? |
| Tính xác thực (authenticity) | Có cơ sở xác định nguồn và người tạo hoặc phê duyệt không? |
| Khả năng truy xuất (traceability) | Có mã tham chiếu, nguồn, thời điểm và lịch sử xử lý không? |
| Tính toàn vẹn (integrity) | Có dấu hiệu thay đổi không được giải thích hoặc mất mát dữ liệu không? |

Một số ví dụ về giới hạn:

- Ảnh chụp màn hình có thể cho thấy một trạng thái, nhưng không nhất thiết thể hiện đầy đủ thời kỳ hoặc lịch sử thay đổi.
- Danh sách tài khoản xuất tại một thời điểm có thể không đại diện cho toàn bộ kỳ kiểm toán.
- Bản tự khai của nhà cung cấp có thể hữu ích nhưng cần xem xét bằng chứng hỗ trợ và mức độ độc lập.
- Biên bản họp có thể chứng minh đã thảo luận một vấn đề, nhưng chưa chắc chứng minh hành động được thực hiện.
- Một chính sách được phê duyệt chứng minh yêu cầu đã được xác lập, nhưng không chứng minh nhân viên đã tuân thủ.

Khi bằng chứng không đủ tin cậy, hãy yêu cầu nguồn bổ sung, xác minh độc lập, mở rộng mẫu hoặc giới hạn phạm vi kết luận. Không nên lấp khoảng trống bằng giả định.

## 10. Lấy mẫu và xác định phạm vi kiểm tra

Trong nhiều cuộc kiểm toán, không thể kiểm tra mọi giao dịch hoặc mọi tài khoản. Người đánh giá có thể chọn mẫu dựa trên rủi ro, mục tiêu và đặc điểm của tổng thể.

Trước khi lấy mẫu, cần xác định:

- **Tổng thể (population):** toàn bộ đối tượng có thể được chọn, ví dụ tất cả yêu cầu cấp quyền trong kỳ.
- **Đơn vị lấy mẫu:** một giao dịch, tài khoản, hệ thống, nhà cung cấp hoặc kỳ rà soát.
- **Thời kỳ:** khoảng thời gian được kiểm tra.
- **Phương pháp chọn:** ngẫu nhiên, theo rủi ro, theo giá trị, theo loại giao dịch hoặc kết hợp.
- **Cỡ mẫu:** xác định dựa trên mục tiêu, mức độ rủi ro, độ tin cậy cần đạt và đặc điểm tổng thể.
- **Cách xử lý ngoại lệ:** mở rộng mẫu, kiểm tra bổ sung hoặc đánh giá tác động khi phát hiện sai lệch.

Ví dụ, khi kiểm tra quyền truy cập, có thể chọn mẫu bao gồm tài khoản đặc quyền, tài khoản của nhân sự đã chuyển vị trí, tài khoản nhà cung cấp và một số tài khoản thông thường. Cách chọn cần phù hợp mục tiêu và được ghi lại. Nếu muốn đưa ra kết luận thống kê cho toàn bộ tổng thể, cần sử dụng phương pháp lấy mẫu phù hợp và thận trọng với giới hạn suy rộng.

Không có một cỡ mẫu cố định phù hợp cho mọi cuộc kiểm toán. Chọn quá ít có thể bỏ sót vấn đề; chọn mẫu không có căn cứ có thể tạo ra kết luận sai về tổng thể.

## 11. Đối chiếu và xử lý bằng chứng mâu thuẫn

Nhiều nguồn có thể đưa ra thông tin khác nhau. Ví dụ, chủ sở hữu hệ thống xác nhận đã rà soát toàn bộ quyền, nhưng danh sách tài khoản xuất từ hệ thống cho thấy vẫn có tài khoản không có chủ sở hữu.

Khi gặp mâu thuẫn:

1. Ghi rõ các nguồn và nội dung khác biệt.
2. Xác định thời điểm, phạm vi và phương pháp tạo từng nguồn.
3. Kiểm tra liệu các nguồn đang mô tả cùng một hệ thống, kỳ hoặc định nghĩa không.
4. Yêu cầu giải thích từ người chịu trách nhiệm.
5. Thu thập nguồn bổ sung hoặc thực hiện kiểm tra độc lập.
6. Ghi nhận kết quả xác minh và phần chưa thể kết luận.

Không nên tự chọn nguồn phù hợp với nhận định ban đầu. Cũng không nên loại bỏ bằng chứng bất lợi chỉ vì đơn vị cung cấp không đồng ý với kết quả. Nếu mâu thuẫn chưa được giải quyết, báo cáo cần nêu giới hạn và ảnh hưởng của nó đến kết luận.

## 12. Quản lý bằng chứng bên thứ ba

Trong quản trị rủi ro an toàn thông tin, tổ chức thường dựa vào nhà cung cấp đám mây, SaaS, trung tâm dữ liệu, đơn vị xử lý dữ liệu hoặc dịch vụ bảo mật. Bằng chứng bên thứ ba cần được đánh giá theo phạm vi và trách nhiệm thực tế.

Khi nhận báo cáo hoặc chứng nhận, cần kiểm tra:

- Tổ chức phát hành và mức độ độc lập của đơn vị đánh giá.
- Dịch vụ, pháp nhân, địa điểm và hệ thống nằm trong phạm vi.
- Thời kỳ báo cáo hoặc ngày hiệu lực của chứng nhận.
- Các ngoại lệ, phát hiện và ý kiến của người đánh giá.
- Nhà thầu phụ hoặc dịch vụ phụ trợ được đề cập.
- Những kiểm soát mà khách hàng phải tự thực hiện (complementary user entity controls) nếu báo cáo có nêu.
- Khoảng thời gian giữa kỳ báo cáo và kỳ kiểm toán hiện tại.
- Mọi thay đổi đáng kể sau ngày báo cáo.

Ví dụ, báo cáo kiểm soát của nhà cung cấp đám mây có thể bao phủ hạ tầng nền tảng nhưng không bao phủ cấu hình tài khoản, phân quyền, phân loại dữ liệu hoặc ứng dụng do khách hàng quản lý. Tổ chức phải kiểm tra phần trách nhiệm thuộc mình.

Không nên coi một chứng nhận hoặc báo cáo có tên quen thuộc là bằng chứng đầy đủ cho mọi dịch vụ của nhà cung cấp. Cần xác định đúng phạm vi và xem xét các ngoại lệ liên quan đến dịch vụ đang sử dụng.

## 13. Bảo mật và quyền riêng tư khi xử lý bằng chứng

Bằng chứng kiểm toán có thể chứa dữ liệu cá nhân, thông tin tài chính, kiến trúc hệ thống, nhật ký truy cập, thông tin nhà cung cấp hoặc chi tiết cấu hình nhạy cảm. Thu thập và lưu giữ phải tuân thủ nguyên tắc cần biết và yêu cầu bảo vệ dữ liệu.

Biện pháp thực hành:

- Chỉ yêu cầu trường dữ liệu cần cho mục tiêu kiểm toán.
- Ưu tiên dữ liệu đã che định danh hoặc được tổng hợp khi vẫn đủ để kiểm tra.
- Sử dụng kênh truyền nhận được tổ chức phê duyệt.
- Giới hạn quyền truy cập theo vai trò và thời hạn.
- Bảo vệ tệp bằng cơ chế lưu trữ phù hợp, ghi nhận truy cập và sao lưu khi cần.
- Không đưa mật khẩu, khóa bí mật hoặc token hoạt động vào hồ sơ kiểm toán.
- Không lưu bằng chứng trên thiết bị hoặc kho cá nhân không được phép.
- Thông báo và xử lý ngay nếu bằng chứng bị gửi nhầm, thất lạc hoặc truy cập trái phép.

Nếu cần che thông tin, hãy giữ bản nguồn được bảo vệ và ghi rõ bản làm việc đã được che như thế nào, ai thực hiện và vì sao. Che dữ liệu không được làm mất trường thông tin cần thiết để đánh giá.

## 14. Lập sổ đăng ký bằng chứng (evidence register)

Evidence register là danh mục giúp theo dõi yêu cầu, tiếp nhận, trạng thái, chất lượng và nơi lưu từng bằng chứng. Mỗi mục nên có mã duy nhất để liên kết với thủ tục kiểm toán và phát hiện.

Các trường tham khảo:

| Trường | Mục đích |
|---|---|
| Evidence ID | Mã tham chiếu duy nhất |
| Audit objective/control | Mục tiêu hoặc tiêu chí được hỗ trợ |
| Evidence description | Mô tả nội dung |
| Source/provider | Hệ thống, đơn vị hoặc người cung cấp |
| Period/scope | Thời kỳ và phạm vi dữ liệu |
| Date received/collected | Thời điểm tiếp nhận |
| Collector | Người thu thập |
| File reference/location | Tên tệp hoặc vị trí lưu được kiểm soát |
| Extraction/filter | Cách trích xuất, bộ lọc và tham số |
| Classification | Mức phân loại và yêu cầu bảo vệ |
| Integrity/validation | Cách kiểm tra tính toàn vẹn và xác minh |
| Status | Đã yêu cầu, đã nhận, cần bổ sung, đã xác minh hoặc bị từ chối |
| Workpaper reference | Liên kết đến giấy tờ làm việc |
| Conclusion/use | Kết luận hoặc thủ tục sử dụng bằng chứng |

Ví dụ:

| Evidence ID | Mô tả | Nguồn | Phạm vi | Trạng thái |
|---|---|---|---|---|
| EV-AC-001 | Danh sách tài khoản hệ thống nhân sự | Hệ thống IAM | Tại ngày chốt kỳ | Đã nhận, cần xác minh tổng thể |
| EV-AC-002 | Biên bản rà soát quyền quý | Chủ sở hữu hệ thống | Quý được kiểm toán | Đã xác minh phiên bản |
| EV-AC-003 | Ticket thu hồi quyền của nhân viên chuyển vị trí | ITSM | Mẫu giao dịch | Đã đối chiếu với log |
| EV-AC-004 | Báo cáo tài khoản đặc quyền | Công cụ quản trị | Toàn hệ thống trong phạm vi | Cần bổ sung bộ lọc trích xuất |

Sổ đăng ký nên được cập nhật khi có yêu cầu mới, nhận tệp, thay đổi trạng thái, xác minh, sử dụng hoặc kết thúc lưu giữ. Không nên ghi thông tin bí mật trực tiếp vào bảng theo dõi nếu chỉ cần lưu đường dẫn đến kho được kiểm soát.

## 15. Phân tích bằng chứng và hình thành phát hiện

Sau khi thu thập, người đánh giá phải liên kết sự kiện với tiêu chí và xác định tác động. Một phát hiện thường có các thành phần:

- **Tiêu chí (criteria):** yêu cầu hoặc chuẩn mực được dùng để đánh giá.
- **Hiện trạng (condition):** điều quan sát hoặc bằng chứng cho thấy đã xảy ra.
- **Nguyên nhân (cause):** lý do dẫn đến hiện trạng, nếu có đủ căn cứ.
- **Tác động/rủi ro (effect):** hậu quả thực tế hoặc khả năng ảnh hưởng đến mục tiêu.
- **Kiến nghị (recommendation):** hành động cần thiết để xử lý nguyên nhân và giảm rủi ro.

Ví dụ:

- **Tiêu chí:** quyền truy cập phải được chủ sở hữu hệ thống rà soát theo chu kỳ quy định.
- **Hiện trạng:** trong mẫu được kiểm tra, một số tài khoản đặc quyền không có xác nhận rà soát cho kỳ tương ứng.
- **Nguyên nhân:** trách nhiệm rà soát giữa nhóm vận hành và chủ sở hữu nghiệp vụ chưa được phân định rõ; báo cáo không bao phủ tài khoản nhà cung cấp.
- **Tác động:** quyền không còn cần thiết có thể tiếp tục tồn tại, làm tăng nguy cơ truy cập trái phép.
- **Kiến nghị:** xác định một chủ sở hữu chịu trách nhiệm tổng thể, bổ sung tài khoản nhà cung cấp vào tổng thể rà soát, theo dõi ngoại lệ và kiểm tra việc thu hồi.

Không được suy diễn nguyên nhân khi bằng chứng chỉ cho thấy hiện trạng. Có thể ghi nguyên nhân là “chưa xác định” hoặc yêu cầu phân tích bổ sung. Phát hiện cần phân biệt sự kiện đã được xác minh với rủi ro tiềm tàng.

## 16. Trao đổi và xác nhận bằng chứng với đơn vị được kiểm toán

Trước khi chốt phát hiện, cần trao đổi với đơn vị liên quan để xác nhận sự kiện, phạm vi và bối cảnh. Mục tiêu là bảo đảm kết luận chính xác và cho phép đơn vị cung cấp bằng chứng bổ sung.

Trong quá trình trao đổi:

- Trình bày tiêu chí, bằng chứng và cách diễn giải.
- Cho đơn vị cơ hội xác nhận hoặc phản hồi về tính chính xác.
- Yêu cầu tài liệu bổ sung nếu có thông tin mới.
- Ghi nhận phản hồi, bằng chứng mới và cách nhóm kiểm toán đánh giá.
- Giữ lại bất đồng chưa giải quyết cùng lý do và tác động.
- Không thay đổi kết luận chỉ để đạt đồng thuận nếu bằng chứng không hỗ trợ thay đổi đó.

Việc đơn vị xác nhận đã nhận phát hiện không có nghĩa họ đồng ý với kết luận. Báo cáo cần ghi rõ phản hồi hoặc ý kiến khác biệt nếu vấn đề còn tồn tại.

## 17. Lưu trữ, thời hạn lưu giữ và kết thúc xử lý

Bằng chứng và hồ sơ kiểm toán cần được lưu trong kho có kiểm soát theo chính sách lưu giữ của tổ chức, nghĩa vụ pháp lý và yêu cầu kiểm toán áp dụng.

Cần xác định:

- Kho lưu chính thức và cấu trúc thư mục hoặc mã hồ sơ.
- Quyền truy cập, người quản lý và cơ chế cấp quyền.
- Thời hạn lưu theo loại hồ sơ và yêu cầu áp dụng.
- Cách bảo vệ tính toàn vẹn, khả năng phục hồi và lịch sử truy cập.
- Cách xử lý bản làm việc, bản sao và tệp đã che dữ liệu.
- Điều kiện tạm dừng tiêu hủy khi có tranh chấp, điều tra hoặc yêu cầu lưu giữ.
- Phương thức tiêu hủy an toàn khi hết thời hạn và được phép.

Không tự đặt một thời hạn lưu chung cho mọi loại bằng chứng. Thời hạn phải theo quy định của tổ chức và nghĩa vụ áp dụng. Khi không còn mục đích lưu giữ và không có yêu cầu bảo toàn, dữ liệu cần được tiêu hủy theo quy trình được phê duyệt.

Trước khi đóng hồ sơ, hãy kiểm tra mọi bằng chứng được tham chiếu trong giấy tờ làm việc có tồn tại, mở được, đúng phiên bản và có quyền truy cập phù hợp. Các yêu cầu còn thiếu hoặc giới hạn phạm vi phải được ghi trong kết luận.

## 18. Quy trình audit evidence tổng thể

Một quy trình thực hành có thể tổ chức thành các bước:

1. Xác định mục tiêu, phạm vi và tiêu chí kiểm toán.
2. Lập ma trận mục tiêu–tiêu chí–bằng chứng–thủ tục.
3. Xác định nguồn, người cung cấp, thời kỳ và phương pháp lấy mẫu.
4. Gửi yêu cầu bằng chứng cụ thể và an toàn.
5. Tiếp nhận, gán mã và cập nhật evidence register.
6. Kiểm tra nguồn gốc, phạm vi, tính toàn vẹn và chất lượng.
7. Thực hiện phỏng vấn, quan sát, kiểm tra mẫu hoặc tái thực hiện.
8. Đối chiếu nguồn, xử lý mâu thuẫn và yêu cầu bổ sung.
9. Phân tích bằng chứng, ghi nhận phát hiện và liên kết đến tiêu chí.
10. Trao đổi xác nhận sự kiện với đơn vị được kiểm toán.
11. Hoàn thiện kết luận, giấy tờ làm việc và báo cáo.
12. Lưu trữ, kiểm tra hồ sơ và kết thúc lưu giữ theo quy định.

~~~mermaid
flowchart TD
    A[Xác định mục tiêu và tiêu chí] --> B[Lập ma trận bằng chứng]
    B --> C[Gửi yêu cầu]
    C --> D[Tiếp nhận và gán Evidence ID]
    D --> E[Kiểm tra nguồn, phạm vi và tính toàn vẹn]
    E --> F{Bằng chứng đủ và phù hợp?}
    F -->|Chưa| G[Yêu cầu bổ sung hoặc nguồn thay thế]
    G --> D
    F -->|Đạt| H[Kiểm tra mẫu và đối chiếu]
    H --> I[Phân tích kết quả]
    I --> J[Trao đổi xác nhận phát hiện]
    J --> K[Hoàn thiện kết luận và báo cáo]
    K --> L[Lưu hồ sơ và đóng cuộc kiểm toán]
~~~

Ở mỗi bước cần có người chịu trách nhiệm và đầu ra có thể kiểm tra. Nếu bằng chứng không đạt, phải ghi rõ thiếu hụt và cách xử lý; không chuyển sang kết luận như thể đã xác minh đầy đủ.

## 19. Ví dụ thực hành: Kiểm toán quy trình chấp nhận rủi ro

Giả sử cuộc kiểm toán xem xét các quyết định chấp nhận rủi ro an toàn thông tin trong một năm. Mục tiêu là xác định quyết định có đúng thẩm quyền, có căn cứ và được rà soát đúng hạn hay không.

**Bước 1 — Xác định tiêu chí:** quy định nội bộ yêu cầu mỗi quyết định có kịch bản rủi ro, mức đánh giá, lý do chấp nhận, biện pháp đang duy trì, chủ sở hữu, người phê duyệt và ngày rà soát.

**Bước 2 — Xác định tổng thể:** lấy danh mục các quyết định chấp nhận rủi ro thuộc phạm vi và đối chiếu với sổ đăng ký rủi ro để kiểm tra tính đầy đủ.

**Bước 3 — Chọn mẫu:** chọn các quyết định có mức rủi ro cao, quyết định sắp hết hạn, quyết định liên quan đến nhà cung cấp và một số quyết định thông thường. Ghi phương pháp chọn và giới hạn suy rộng.

**Bước 4 — Thu thập bằng chứng:** yêu cầu hồ sơ rủi ro, phân tích tác động, kế hoạch xử lý, quyết định phê duyệt, căn cứ thẩm quyền và biên bản rà soát.

**Bước 5 — Kiểm tra:** đối chiếu người phê duyệt với thẩm quyền; xác minh nội dung quyết định gắn với đúng phiên bản hồ sơ; kiểm tra ngày hiệu lực, thời hạn và bằng chứng rà soát.

**Bước 6 — Đối chiếu vận hành:** kiểm tra các biện pháp kiểm soát được nêu trong hồ sơ có đang hoạt động và có bằng chứng hay không. Nếu quyết định dựa trên biện pháp bù đắp, cần kiểm tra biện pháp đó thay vì chỉ đọc mô tả.

**Bước 7 — Ghi nhận phát hiện:** nếu có quyết định hết hạn nhưng chưa rà soát, ghi rõ tiêu chí, hồ sơ được kiểm tra, hiện trạng và tác động. Không kết luận mọi quyết định đều không hợp lệ nếu mẫu không hỗ trợ suy rộng đó.

**Bước 8 — Báo cáo và lưu hồ sơ:** liên kết mỗi kết luận với Evidence ID, ghi giới hạn và lưu hồ sơ theo quyền truy cập phù hợp.

Ví dụ này cho thấy bằng chứng phải hỗ trợ từng thành phần của quyết định: rủi ro nào được chấp nhận, ai chấp nhận, theo thẩm quyền nào, trong bao lâu và các điều kiện có được duy trì không.

## 20. Ví dụ thực hành: Kiểm toán kiểm soát sao lưu và khôi phục

Mục tiêu là xác định dữ liệu và dịch vụ quan trọng có được sao lưu, giám sát và kiểm thử khôi phục theo yêu cầu không.

Bằng chứng có thể gồm:

- Danh mục hệ thống và dữ liệu thuộc phạm vi sao lưu.
- Chính sách, tiêu chuẩn và lịch sao lưu được phê duyệt.
- Cấu hình hoặc báo cáo trạng thái tác vụ sao lưu.
- Nhật ký thành công, thất bại và cảnh báo.
- Ticket xử lý tác vụ thất bại.
- Kế hoạch, kịch bản và biên bản kiểm thử khôi phục.
- Kết quả đối chiếu dữ liệu sau khôi phục.
- Hành động khắc phục và xác nhận hoàn tất.

Người đánh giá cần xác minh báo cáo bao phủ đúng hệ thống và kỳ cần kiểm tra, không chỉ chọn một bản ghi thành công. Nếu báo cáo tổng hợp hiển thị 100% thành công, hãy kiểm tra cách tính, các tác vụ bị loại trừ và dữ liệu nguồn. Với thử nghiệm khôi phục, cần xem hệ thống hoặc dữ liệu được phục hồi có đáp ứng mục tiêu đã thống nhất không.

Nếu một số hệ thống không được đưa vào phạm vi sao lưu, cần xác định lý do, người phê duyệt và mức rủi ro còn lại. Không nên coi việc có cấu hình sao lưu là bằng chứng đủ về khả năng khôi phục.

## 21. Những sai lầm thường gặp

- Thu thập thật nhiều tài liệu nhưng không liên kết với mục tiêu và tiêu chí kiểm toán.
- Chấp nhận bản nháp hoặc bản sao không rõ nguồn như tài liệu chính thức.
- Dùng phỏng vấn làm bằng chứng duy nhất cho một kiểm soát quan trọng.
- Dùng ảnh chụp màn hình để suy rộng cho cả kỳ mà không kiểm tra thời gian và phạm vi.
- Không ghi lại bộ lọc, tham số hoặc cách trích xuất dữ liệu.
- Không xác định tổng thể trước khi lấy mẫu.
- Chọn mẫu thuận tiện nhưng đưa ra kết luận cho toàn bộ tổng thể.
- Chỉnh sửa tệp nguồn mà không lưu bản gốc hoặc lịch sử xử lý.
- Thu thập dữ liệu nhạy cảm vượt quá nhu cầu kiểm toán.
- Không ghi nhận bằng chứng mâu thuẫn hoặc phản hồi bất lợi.
- Dùng báo cáo của nhà cung cấp mà không kiểm tra phạm vi, kỳ và ngoại lệ.
- Kết luận nguyên nhân khi bằng chứng chỉ cho thấy hiện trạng.
- Không liên kết phát hiện với Evidence ID và giấy tờ làm việc.
- Lưu bằng chứng trong kho không kiểm soát hoặc giữ quá thời hạn.
- Đóng hồ sơ khi bằng chứng được dẫn chiếu còn thiếu hoặc không thể truy xuất.

## 22. Danh sách tự kiểm tra quy trình audit evidence

| Giai đoạn | Câu hỏi kiểm tra |
|---|---|
| Lập kế hoạch | Mục tiêu, tiêu chí, phạm vi và kỳ kiểm toán đã rõ chưa? |
| Thiết kế thủ tục | Mỗi câu hỏi có nguồn bằng chứng và cách kiểm tra phù hợp chưa? |
| Yêu cầu | Yêu cầu có nêu hệ thống, thời kỳ, trường dữ liệu, định dạng và hạn cung cấp không? |
| Tiếp nhận | Mỗi bằng chứng đã có Evidence ID, nguồn, người cung cấp và ngày nhận chưa? |
| Toàn vẹn | Đã ghi cách trích xuất, bộ lọc, chuyển đổi và kiểm tra tệp chưa? |
| Chất lượng | Bằng chứng có liên quan, đủ, tin cậy, chính xác và đúng thời kỳ không? |
| Lấy mẫu | Tổng thể, đơn vị mẫu, phương pháp và giới hạn suy rộng đã ghi chưa? |
| Bảo mật | Quyền truy cập, che dữ liệu và kênh truyền nhận có phù hợp không? |
| Phân tích | Kết luận có liên kết đến tiêu chí và bằng chứng cụ thể không? |
| Xác nhận | Đã trao đổi sự kiện và ghi nhận phản hồi hoặc bất đồng chưa? |
| Lưu hồ sơ | Bằng chứng có thể mở, truy xuất, bảo vệ và lưu đúng hạn không? |
| Đóng hồ sơ | Các thiếu hụt, giới hạn và yêu cầu còn mở đã được phản ánh chưa? |

## 23. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích bằng chứng kiểm toán và phân biệt bằng chứng, hồ sơ vận hành và giấy tờ làm việc.
2. Liên kết mục tiêu, tiêu chí, câu hỏi kiểm toán và bằng chứng cần thu thập.
3. Lập kế hoạch và gửi yêu cầu bằng chứng cụ thể.
4. Thu thập bằng chứng qua tài liệu, hệ thống, quan sát, phỏng vấn, kiểm tra và nguồn bên thứ ba.
5. Ghi nhận nguồn gốc, phạm vi, thời điểm, phương pháp trích xuất và lịch sử xử lý.
6. Đánh giá tính liên quan, đầy đủ, tin cậy, chính xác, kịp thời và toàn vẹn.
7. Thiết kế mẫu và nêu giới hạn khi suy rộng kết quả.
8. Bảo vệ dữ liệu nhạy cảm và quản lý quyền truy cập vào bằng chứng.
9. Dùng bằng chứng để hình thành phát hiện, trao đổi và hỗ trợ kết luận.
10. Duy trì evidence register và lưu hồ sơ theo thời hạn, quyền hạn được quy định.

Một quy trình audit evidence hiệu quả giúp mọi kết luận có thể lần ngược về tiêu chí, thủ tục, nguồn và bằng chứng cụ thể. Khi nguồn gốc, chất lượng, bảo mật và lịch sử xử lý được kiểm soát, tổ chức có thể giải thích rõ điều gì đã được kiểm tra, giới hạn nào còn tồn tại và vì sao kết luận kiểm toán là hợp lý.
