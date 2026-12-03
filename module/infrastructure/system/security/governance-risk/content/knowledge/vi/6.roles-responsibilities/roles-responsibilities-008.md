# Người thực thi và người kiểm tra

Trong quản trị rủi ro an toàn thông tin, một hoạt động kiểm soát chỉ đáng tin cậy khi có người thực hiện đúng quy trình và có cơ chế xác nhận rằng kết quả đáp ứng yêu cầu. Nếu cùng một người tự yêu cầu, tự phê duyệt, tự thực hiện và tự xác nhận công việc, sai sót hoặc hành vi lạm dụng có thể không được phát hiện. Vì vậy, tổ chức cần phân định rõ **người thực thi** và **người kiểm tra**.

Người thực thi chịu trách nhiệm tiến hành một hành động theo quyền hạn và quy trình đã được phê duyệt. Người kiểm tra xem xét độc lập ở mức phù hợp để xác nhận hành động, bằng chứng và kết quả đáp ứng tiêu chí. Cách phân công này là một phần của phân tách nhiệm vụ (segregation of duties – SoD), giúp giảm nguy cơ sai sót, gian lận, lạm dụng quyền và tạo bằng chứng phục vụ giám sát, kiểm toán.

Việc phân tách phải dựa trên rủi ro và quy mô công việc. Không phải mọi thao tác đều cần hai người phê duyệt, nhưng các hành động có tác động lớn, khó đảo ngược, liên quan đến dữ liệu nhạy cảm hoặc quyền đặc biệt thường cần kiểm tra rõ ràng. Khi tổ chức nhỏ không đủ nhân sự để tách hoàn toàn vai trò, cần có kiểm soát bù trừ và bằng chứng đủ để người có thẩm quyền rà soát.

## 1. Khái niệm và mục đích

### Người thực thi

Người thực thi (executor, maker hoặc operator) là cá nhân hoặc nhóm được giao thực hiện một công việc cụ thể. Họ phải hiểu yêu cầu, sử dụng quyền được cấp, tuân thủ quy trình, lưu bằng chứng và báo cáo sai lệch. Người thực thi không được tự mở rộng phạm vi quyền hoặc tự thay đổi tiêu chí phê duyệt trong quá trình làm việc.

Ví dụ về người thực thi:

- Quản trị viên tạo tài khoản theo yêu cầu đã được phê duyệt.
- Kỹ sư triển khai thay đổi cấu hình trên hệ thống sản xuất.
- Nhân viên vận hành chạy tác vụ sao lưu và ghi nhận kết quả.
- Chuyên viên xử lý lỗ hổng cài bản vá trên máy chủ.
- Nhân viên mua sắm thực hiện quy trình ký hợp đồng sau khi các điều kiện đã được chấp thuận.

### Người kiểm tra

Người kiểm tra (checker, reviewer hoặc approver tùy quyền hạn) là cá nhân được giao xác minh rằng công việc đã được thực hiện đúng yêu cầu. Việc kiểm tra có thể diễn ra trước khi hành động được phép thực hiện, sau khi hoàn thành hoặc ở cả hai thời điểm.

Người kiểm tra cần có đủ năng lực, thông tin và quyền truy cập bằng chứng để đánh giá. Họ phải kiểm tra theo tiêu chí đã định, ghi nhận kết quả, yêu cầu sửa chữa khi phát hiện sai lệch và chuyển cấp nếu rủi ro vượt thẩm quyền.

Không phải mọi người kiểm tra đều là người phê duyệt. Người kiểm tra kỹ thuật có thể xác nhận cấu hình đáp ứng tiêu chuẩn; người quản lý có thẩm quyền mới quyết định chấp nhận rủi ro hoặc cho phép thay đổi có tác động lớn. Tổ chức cần mô tả rõ sự khác biệt này trong quy trình.

### Phân tách nhiệm vụ

Phân tách nhiệm vụ là việc chia các bước hoặc quyền hạn nhạy cảm giữa các cá nhân hoặc vai trò khác nhau để một người không thể tự mình hoàn thành toàn bộ chuỗi hành động có thể tạo ra sai sót hoặc lạm dụng mà không bị phát hiện.

Một chuỗi hoạt động có thể gồm:

1. Khởi tạo yêu cầu hoặc đề xuất.
2. Xác nhận nhu cầu và phạm vi.
3. Phê duyệt hành động hoặc rủi ro.
4. Thực hiện thay đổi.
5. Kiểm tra kết quả và bằng chứng.
6. Giám sát, đối soát và xử lý ngoại lệ.

Tùy mức độ rủi ro, một cá nhân có thể đảm nhiệm nhiều bước ít nhạy cảm, nhưng các bước tạo xung đột lợi ích cần được tách. Chẳng hạn, người yêu cầu quyền truy cập không nên tự phê duyệt quyền đó; quản trị viên triển khai thay đổi quan trọng không nên là người duy nhất xác nhận thay đổi đáp ứng yêu cầu.

### Mục đích trong governance và quản trị rủi ro

Phân định người thực thi và người kiểm tra giúp:

- Giảm khả năng một cá nhân tự tạo và che giấu sai sót hoặc hành vi trái phép.
- Hạn chế lạm dụng quyền đặc quyền và quyền truy cập dữ liệu nhạy cảm.
- Tăng độ tin cậy của kiểm soát bằng việc xác nhận kết quả từ một vai trò khác.
- Làm rõ trách nhiệm khi có sai lệch, sự cố hoặc quyết định vượt thẩm quyền.
- Tạo bằng chứng có thể truy vết cho quản lý, giám sát và kiểm toán.
- Hỗ trợ tổ chức chứng minh rằng rủi ro được xử lý theo chính sách và thẩm quyền đã quy định.

## 2. Phân biệt thực thi, kiểm tra, phê duyệt và bảo đảm độc lập

Các vai trò thường phối hợp trong một hoạt động nhưng có mục tiêu khác nhau. Nếu gộp chúng thành một khái niệm chung, tổ chức có thể hiểu sai quyền hạn hoặc cho rằng một lần ký duyệt đã thay thế mọi hình thức kiểm tra.

| Vai trò | Câu hỏi chính | Trách nhiệm điển hình | Ví dụ |
|---|---|---|---|
| Người yêu cầu/khởi tạo | Công việc nào cần được thực hiện và vì sao? | Nêu nhu cầu, phạm vi, lý do và thông tin đầu vào | Quản lý nhóm yêu cầu cấp quyền cho nhân viên mới |
| Người thực thi | Công việc đã được thực hiện theo yêu cầu chưa? | Thực hiện thao tác, ghi nhật ký và lưu bằng chứng | Quản trị viên tạo tài khoản theo phiếu đã duyệt |
| Người kiểm tra | Kết quả có đúng tiêu chí và bằng chứng có đầy đủ không? | Xác minh độc lập phù hợp với mức rủi ro, ghi nhận sai lệch | Người quản trị khác kiểm tra nhóm quyền và thời hạn tài khoản |
| Người phê duyệt | Có cho phép hành động hoặc chấp nhận rủi ro không? | Ra quyết định trong phạm vi thẩm quyền | Chủ sở hữu dữ liệu phê duyệt quyền truy cập dữ liệu nhạy cảm |
| Chủ sở hữu rủi ro | Ai chịu trách nhiệm về rủi ro và phương án xử lý? | Đánh giá rủi ro còn lại, theo dõi xử lý và đề xuất chấp nhận | Chủ sở hữu hệ thống chịu trách nhiệm về rủi ro vận hành |
| Người bảo đảm độc lập | Cơ chế governance và kiểm soát có được thiết kế, vận hành hiệu quả không? | Đánh giá độc lập, báo cáo phát hiện và kiến nghị | Kiểm toán nội bộ kiểm tra mẫu hồ sơ cấp quyền |

Trong một số quy trình, người phê duyệt cũng có thể là người kiểm tra. Tuy nhiên, tổ chức phải nêu rõ họ đang kiểm tra nội dung gì và có đủ chuyên môn, bằng chứng hay không. Một nút “Approve” trên hệ thống không tự chứng minh rằng người duyệt đã kiểm tra đầy đủ.

Kiểm tra trong quy trình vận hành cũng khác với kiểm toán độc lập. Người kiểm tra có thể thuộc cùng đơn vị vận hành nhưng cần độc lập với thao tác đang được xem xét ở mức phù hợp. Kiểm toán nội bộ có phạm vi và trách nhiệm đánh giá rộng hơn, đồng thời phải duy trì tính độc lập với hoạt động mà họ kiểm toán.

## 3. Nguyên tắc thiết kế phân tách nhiệm vụ

### Phân tách dựa trên rủi ro

Mức phân tách cần tương xứng với tác động tiềm tàng, khả năng xảy ra sai sót hoặc lạm dụng, độ nhạy cảm của dữ liệu và khả năng đảo ngược hành động. Việc thay đổi nội dung trên trang thử nghiệm có thể chỉ cần rà soát theo nhóm; thay đổi quy tắc tường lửa bảo vệ hệ thống trọng yếu thường cần phê duyệt trước và xác minh sau triển khai.

### Tách các quyền tạo xung đột

Tổ chức cần nhận diện các cặp nhiệm vụ có thể tạo điều kiện cho một cá nhân tự thực hiện và che giấu hành vi. Những cặp thường cần xem xét gồm:

- Yêu cầu quyền truy cập và phê duyệt chính quyền đó.
- Phê duyệt thanh toán và thực hiện thanh toán.
- Phát triển mã nguồn và đưa mã vào môi trường sản xuất.
- Thực hiện thay đổi và tự xác nhận thay đổi đã đáp ứng yêu cầu.
- Quản lý dữ liệu và tự sửa hoặc xóa nhật ký ghi nhận hoạt động đó.
- Quản lý khóa mã hóa và tự phê duyệt việc sử dụng hoặc khôi phục khóa.
- Đề xuất chấp nhận rủi ro và tự phê duyệt rủi ro còn lại.

Danh sách này là điểm khởi đầu. Tổ chức cần phân tích quy trình và quyền thực tế để phát hiện xung đột trong bối cảnh của mình.

### Độc lập đủ để kiểm tra khách quan

Người kiểm tra cần không trực tiếp tạo ra kết quả đang được kiểm tra hoặc có lợi ích khiến họ khó đánh giá khách quan. Độc lập có thể được thiết kế theo cá nhân, nhóm, cấp quản lý hoặc đơn vị khác nhau tùy mức rủi ro.

Nếu người kiểm tra cùng nhóm với người thực thi, tổ chức nên bảo đảm họ không tham gia thao tác đó, có quyền truy cập bằng chứng gốc và có thể yêu cầu sửa chữa hoặc chuyển cấp. Với hành động đặc biệt nhạy cảm, nên cân nhắc người kiểm tra thuộc đơn vị khác hoặc cấp quản lý cao hơn.

### Quyền hạn rõ ràng và giới hạn tối thiểu

Mỗi vai trò chỉ được cấp quyền cần thiết để hoàn thành nhiệm vụ. Người thực thi không nên có quyền tự nâng quyền, xóa bằng chứng hoặc sửa tiêu chí kiểm tra. Người kiểm tra cần quyền xem bằng chứng và từ chối xác nhận khi chưa đạt yêu cầu, nhưng không nhất thiết có quyền thay đổi hệ thống.

### Kiểm tra dựa trên tiêu chí và bằng chứng

Tiêu chí phải được xác định trước, có thể kiểm chứng và gắn với chính sách hoặc yêu cầu kiểm soát. Bằng chứng cần cho biết ai thực hiện, ai kiểm tra, thời điểm, đối tượng, kết quả và cách xử lý sai lệch.

### Không tạo chậm trễ không cần thiết

Phân tách quá mức có thể khiến quy trình bị đình trệ hoặc tạo ra bước duyệt hình thức. Cần thiết kế số bước vừa đủ, sử dụng tự động hóa và phân loại theo mức rủi ro. Với thao tác lặp lại, hệ thống có thể tự kiểm tra quy tắc kỹ thuật và chuyển các ngoại lệ cho người có thẩm quyền.

## 4. Các hình thức kiểm tra

Kiểm tra có thể được thiết kế theo thời điểm, phạm vi và cách thực hiện.

### Kiểm tra trước khi thực hiện

Người kiểm tra hoặc người phê duyệt xem xét yêu cầu, rủi ro, phạm vi và kế hoạch trước khi cho phép thao tác. Hình thức này phù hợp với thay đổi quan trọng, cấp quyền nhạy cảm, phát hành hệ thống và chấp nhận ngoại lệ.

Ví dụ: trước khi cấp quyền quản trị cơ sở dữ liệu sản xuất, chủ sở hữu hệ thống xác nhận nhu cầu, thời hạn và phạm vi; người phê duyệt có thẩm quyền xem xét rủi ro; quản trị viên chỉ thực hiện sau khi yêu cầu hợp lệ.

### Kiểm tra sau khi thực hiện

Người kiểm tra xác minh kết quả thực tế sau thao tác, đối chiếu với yêu cầu đã được duyệt và kiểm tra bằng chứng. Hình thức này phù hợp khi cần xác nhận cấu hình, quyền truy cập, kết quả sao lưu hoặc bản vá đã được áp dụng.

### Kiểm tra liên tục hoặc tự động

Hệ thống có thể áp dụng quy tắc tự động để kiểm tra cấu hình, quyền, nhật ký hoặc trạng thái kiểm soát. Tự động hóa tăng tính nhất quán nhưng cần có chủ sở hữu quy tắc, kiểm thử, giám sát lỗi và cơ chế xử lý ngoại lệ. Một cảnh báo tự động không được xem là kiểm tra hoàn tất nếu không có người hoặc quy trình chịu trách nhiệm xử lý khi cảnh báo phát sinh.

### Kiểm tra theo mẫu hoặc theo chu kỳ

Với số lượng giao dịch lớn và rủi ro ở mức có thể quản lý, người kiểm tra có thể chọn mẫu theo tiêu chí rủi ro, đối chiếu định kỳ hoặc rà soát các ngoại lệ. Phương pháp chọn mẫu, quy mô mẫu và cách xử lý phát hiện cần được xác định trước. Kiểm tra theo mẫu không thay thế kiểm soát trước đối với hành động có hậu quả nghiêm trọng và khó đảo ngược.

### Kiểm tra độc lập chuyên biệt

Một đơn vị độc lập có thể thực hiện đánh giá sâu khi rủi ro cao, có dấu hiệu xung đột lợi ích hoặc cần bảo đảm độc lập. Ví dụ, kiểm toán nội bộ kiểm tra việc cấp quyền đặc quyền trong một giai đoạn, hoặc nhóm assurance đánh giá hiệu quả quy trình quản lý thay đổi.

## 5. Quy trình phối hợp giữa người thực thi và người kiểm tra

Một quy trình điển hình có thể được triển khai qua các bước sau:

### Bước 1: Khởi tạo yêu cầu

Người yêu cầu mô tả mục tiêu, lý do, phạm vi, đối tượng chịu ảnh hưởng, mức độ khẩn cấp và thời hạn. Yêu cầu cần có mã định danh để truy vết và gắn với tài sản, dịch vụ hoặc rủi ro liên quan.

### Bước 2: Xác định thẩm quyền và xung đột nhiệm vụ

Hệ thống hoặc người điều phối xác định ai có quyền phê duyệt, ai được thực thi và ai sẽ kiểm tra. Kiểm tra xem người được giao có đang giữ vai trò xung đột trong cùng giao dịch hay không. Nếu có, phải chuyển giao nhiệm vụ hoặc áp dụng kiểm soát bù trừ đã được phê duyệt.

### Bước 3: Đánh giá và phê duyệt trước

Người có thẩm quyền xem xét tính hợp lệ, rủi ro, biện pháp kiểm soát, cửa sổ thực hiện và phương án quay lui nếu cần. Việc phê duyệt cần nêu rõ điều kiện, phạm vi và thời hạn. Người phê duyệt không nên chỉ dựa vào mô tả chung chung mà cần đủ thông tin để hiểu tác động.

### Bước 4: Thực hiện

Người thực thi tiến hành đúng phạm vi đã duyệt, sử dụng tài khoản định danh riêng và tuân thủ quy trình. Nếu phát sinh khác biệt, họ phải dừng hoặc xin phê duyệt lại theo mức độ ảnh hưởng. Không được tự mở rộng thao tác chỉ để hoàn tất công việc nhanh hơn.

### Bước 5: Ghi nhận bằng chứng

Người thực thi lưu thông tin về thao tác, thời điểm, hệ thống, kết quả, lỗi và mọi thay đổi so với kế hoạch. Bằng chứng cần lấy từ nguồn đáng tin cậy như nhật ký hệ thống, bản ghi quy trình, kết quả kiểm thử hoặc cấu hình sau thay đổi.

### Bước 6: Kiểm tra và xác nhận

Người kiểm tra đối chiếu kết quả với yêu cầu, tiêu chí chấp nhận và bằng chứng. Họ ghi rõ đạt, không đạt hoặc cần bổ sung thông tin. Nếu không đạt, công việc phải được sửa, khôi phục hoặc chuyển cấp theo quy trình.

### Bước 7: Đóng yêu cầu và theo dõi

Chỉ đóng yêu cầu khi có đủ phê duyệt, bằng chứng thực thi và kết quả kiểm tra theo yêu cầu. Các phát hiện, ngoại lệ và rủi ro còn lại cần có chủ sở hữu, thời hạn xử lý và cơ chế theo dõi.

Quy trình có thể được rút gọn với thao tác rủi ro thấp, nhưng phải giữ các điểm kiểm soát cốt yếu và khả năng truy vết.

## 6. Áp dụng trong các hoạt động an toàn thông tin

### Quản lý quyền truy cập

| Công đoạn | Người thực hiện | Người kiểm tra/phê duyệt |
|---|---|---|
| Đề xuất quyền | Quản lý của người dùng hoặc chủ sở hữu nghiệp vụ | Người quản lý xác nhận nhu cầu và phạm vi |
| Phê duyệt quyền nhạy cảm | Chủ sở hữu hệ thống hoặc dữ liệu | Cấp có thẩm quyền theo chính sách |
| Tạo hoặc thay đổi quyền | Quản trị viên IAM | Người vận hành khác hoặc kiểm soát tự động đối chiếu quyền với yêu cầu đã duyệt |
| Rà soát định kỳ | Chủ sở hữu ứng dụng/dữ liệu xác nhận nhu cầu tiếp tục | Quản lý hoặc bộ phận kiểm soát rà soát việc hoàn tất và ngoại lệ |
| Thu hồi quyền | Quản trị viên IAM hoặc bộ phận vận hành | Đối chiếu danh sách nghỉ việc/chuyển vai trò và xác nhận quyền đã bị thu hồi |

Quản trị viên IAM không nên tự yêu cầu và tự phê duyệt quyền truy cập của chính mình. Tài khoản khẩn cấp hoặc tài khoản đặc quyền cần cơ chế cấp quyền có thời hạn, giám sát và hậu kiểm.

### Quản lý thay đổi hệ thống

Người đề xuất thay đổi nêu lý do, phạm vi, rủi ro và kế hoạch kiểm thử. Người có thẩm quyền phê duyệt trước khi triển khai. Kỹ sư thực thi thay đổi theo kế hoạch; một người khác hoặc quy trình kiểm tra độc lập xác minh cấu hình, chức năng, bảo mật và kết quả sau triển khai.

Với thay đổi khẩn cấp, tổ chức có thể cho phép quy trình rút gọn theo chính sách, nhưng cần ghi nhận lý do, người cho phép, phạm vi và hậu kiểm trong thời hạn quy định. “Khẩn cấp” không nên trở thành lý do thường xuyên để bỏ qua kiểm soát.

### Quản lý lỗ hổng và bản vá

Nhóm kỹ thuật nhận danh sách lỗ hổng, đánh giá phạm vi và thực hiện bản vá hoặc biện pháp giảm thiểu. Người kiểm tra xác nhận phiên bản, cấu hình, kết quả quét lại và khả năng hoạt động của dịch vụ. Nếu không thể vá đúng hạn, chủ sở hữu rủi ro phê duyệt biện pháp tạm thời và thời hạn xử lý.

Người triển khai không nên tự đóng phát hiện chỉ dựa trên việc lệnh cập nhật đã chạy thành công. Cần có bằng chứng rằng lỗ hổng thực sự được xử lý hoặc rủi ro được giảm bằng biện pháp bù trừ.

### Sao lưu và khôi phục

Nhân viên vận hành theo dõi tác vụ sao lưu, xử lý lỗi và lưu nhật ký. Người kiểm tra rà soát trạng thái, phạm vi và tính toàn vẹn của bản sao. Với bài kiểm thử khôi phục quan trọng, nên có người giám sát độc lập xác nhận dữ liệu và dịch vụ đạt mục tiêu phục hồi.

Người thực thi không nên là người duy nhất xác nhận rằng bản sao lưu có thể khôi phục. Kết quả kiểm thử phải ghi rõ dữ liệu, thời điểm, thời gian khôi phục, sai lệch và các giới hạn.

### Quản lý khóa mã hóa

Người quản trị khóa thực hiện tạo, luân chuyển, sao lưu hoặc thu hồi khóa theo quy trình. Các hành động nhạy cảm như xuất khóa, khôi phục khóa hoặc thay đổi chính sách sử dụng cần có phê duyệt và kiểm tra độc lập phù hợp. Với cơ chế kiểm soát kép, hai cá nhân giữ các thành phần hoặc quyền cần thiết để một người không thể tự hoàn tất hành động nhạy cảm.

### Quản lý nhà cung cấp

Đơn vị nghiệp vụ đề xuất nhu cầu sử dụng dịch vụ; bộ phận an toàn thông tin, pháp chế và mua sắm đánh giá các khía cạnh tương ứng. Người có thẩm quyền phê duyệt rủi ro và hợp đồng. Nhân viên vận hành cấp quyền theo điều kiện được duyệt; người khác kiểm tra quyền, thời hạn và nhật ký truy cập. Việc đánh giá định kỳ cần có người chịu trách nhiệm độc lập với hoạt động quản lý hợp đồng hàng ngày ở mức phù hợp.

### Chấp nhận rủi ro và ngoại lệ

Người đề xuất ngoại lệ mô tả lý do, phạm vi, thời hạn và biện pháp bù trừ. Chủ sở hữu rủi ro đánh giá hậu quả và phương án. Người có thẩm quyền quyết định chấp nhận hoặc từ chối. Một vai trò khác theo dõi điều kiện, ngày hết hạn và việc đóng ngoại lệ.

Người đề xuất không được tự phê duyệt rủi ro của chính hoạt động mình phụ trách nếu điều đó tạo xung đột với chính sách phân quyền.

## 7. Ma trận trách nhiệm và xung đột nhiệm vụ

Tổ chức có thể dùng ma trận RACI để làm rõ vai trò. RACI gồm:

- **R – Responsible:** người trực tiếp thực hiện công việc.
- **A – Accountable:** người chịu trách nhiệm cuối cùng và có quyền quyết định đối với kết quả.
- **C – Consulted:** người cần được tham vấn trước khi quyết định hoặc thực hiện.
- **I – Informed:** người cần được thông báo về kết quả.

Ví dụ cho quy trình cấp quyền truy cập nhạy cảm:

| Hoạt động | Quản lý yêu cầu | Chủ sở hữu dữ liệu | Quản trị IAM | Người kiểm tra | An toàn thông tin |
|---|---|---|---|---|---|
| Xác định nhu cầu | R | A | I | I | C |
| Đánh giá mức nhạy cảm | C | A/R | I | I | C |
| Phê duyệt quyền | C | A | I | I | C |
| Tạo quyền | I | I | R | I | I |
| Xác minh quyền được cấp | I | C | I | A/R | C |
| Rà soát quyền định kỳ | R | A | C | C | I |
| Thu hồi quyền | I | A | R | C | I |

Ma trận cần được điều chỉnh theo cơ cấu thực tế. Với mỗi hoạt động, cần có một người hoặc vai trò A rõ ràng; nhiều người cùng được gắn A có thể khiến trách nhiệm cuối cùng không rõ. RACI cũng không thay thế việc xác định quyền phê duyệt và xung đột nhiệm vụ trong hệ thống.

### Ma trận xung đột nhiệm vụ tham khảo

| Nhiệm vụ thứ nhất | Nhiệm vụ có thể xung đột | Rủi ro nếu cùng một người kiểm soát cả hai |
|---|---|---|
| Yêu cầu cấp quyền | Phê duyệt quyền | Tự cấp quyền cho bản thân hoặc người không phù hợp |
| Thực hiện thay đổi | Kiểm tra và đóng thay đổi | Che giấu lỗi hoặc thay đổi ngoài phạm vi |
| Phát triển mã | Phê duyệt và triển khai lên sản xuất | Đưa mã chưa được rà soát vào môi trường thật |
| Ghi nhận giao dịch | Đối soát giao dịch | Tạo và che giấu giao dịch sai lệch |
| Quản lý dữ liệu | Xóa hoặc sửa nhật ký kiểm toán | Xóa dấu vết hoạt động trái phép |
| Đề xuất ngoại lệ | Phê duyệt ngoại lệ | Tự chấp nhận rủi ro để tránh thực hiện kiểm soát |
| Vận hành sao lưu | Xác nhận độc lập khả năng khôi phục | Bỏ sót bản sao lỗi hoặc không thể khôi phục |

Ma trận xung đột nên được duy trì theo vai trò và quyền thực tế trong hệ thống. Việc chỉ xem chức danh trên sơ đồ tổ chức có thể bỏ sót trường hợp một tài khoản dùng chung hoặc một người có nhiều tài khoản được cấp quyền khác nhau.

## 8. Kiểm soát bù trừ khi không thể phân tách hoàn toàn

Trong tổ chức nhỏ, nhóm vận hành có thể chỉ có một hoặc hai người. Một người có thể phải thực hiện nhiều công việc do hạn chế nhân sự. Điều này không tự động có nghĩa kiểm soát không thể hoạt động, nhưng tổ chức cần nhận diện xung đột và thiết kế biện pháp bù trừ.

Các biện pháp có thể gồm:

- **Phê duyệt trước bởi cấp quản lý:** người có thẩm quyền xác nhận nhu cầu, phạm vi và thời hạn trước khi thao tác.
- **Hậu kiểm độc lập:** quản lý hoặc chuyên gia bên ngoài rà soát nhật ký, cấu hình và bằng chứng sau thao tác trong thời hạn xác định.
- **Giám sát tự động:** hệ thống ghi nhật ký bất biến, cảnh báo hành động đặc quyền và phát hiện thay đổi ngoài quy trình.
- **Giới hạn thời gian và phạm vi:** cấp quyền tạm thời, quyền tối thiểu, phiên truy cập được giám sát và tự động thu hồi.
- **Đối soát định kỳ:** người khác đối chiếu yêu cầu, nhật ký, kết quả và danh sách quyền hiện tại.
- **Kiểm soát kép:** yêu cầu hai cá nhân cùng tham gia hoặc cùng cung cấp thành phần xác thực cho hành động nhạy cảm.
- **Rà soát độc lập theo mẫu:** đơn vị khác hoặc bên đánh giá độc lập kiểm tra các giao dịch có rủi ro cao.

Kiểm soát bù trừ cần có người sở hữu, tần suất, tiêu chí, bằng chứng và cách xử lý khi phát hiện sai lệch. Một cuộc rà soát chỉ tồn tại trên lịch nhưng không có bằng chứng thực hiện không đủ để bù cho việc thiếu phân tách.

### Ví dụ cho nhóm CNTT nhỏ

Một công ty có một quản trị viên hệ thống trực tiếp triển khai thay đổi máy chủ. Công ty chưa thể bố trí người thứ hai trực ca. Có thể thiết kế quy trình như sau:

1. Quản lý dịch vụ phê duyệt yêu cầu, phạm vi, cửa sổ thay đổi và phương án quay lui.
2. Quản trị viên thực hiện bằng tài khoản cá nhân; hệ thống ghi nhật ký tập trung và lưu bản cấu hình trước/sau.
3. Quản lý dịch vụ hoặc chuyên gia được chỉ định kiểm tra kết quả, nhật ký và tiêu chí chấp nhận vào ngày làm việc tiếp theo.
4. Hành động ngoài kế hoạch tạo cảnh báo và được báo cáo ngay cho người chịu trách nhiệm.
5. Các thay đổi khẩn cấp được hậu kiểm theo thời hạn ngắn hơn và phải có lý do.

Biện pháp này không loại bỏ mọi xung đột, nhưng tạo ra khả năng phát hiện độc lập và truy vết. Khi hệ thống hoặc mức rủi ro tăng, công ty cần xem xét bổ sung nhân sự hoặc dịch vụ giám sát độc lập.

## 9. Bằng chứng về thực thi và kiểm tra

Bằng chứng cần cho thấy toàn bộ chuỗi trách nhiệm, không chỉ một dấu xác nhận chung. Hồ sơ cho một giao dịch hoặc thay đổi quan trọng nên bao gồm:

1. Mã yêu cầu, người khởi tạo, mục đích và thời điểm.
2. Phạm vi, đối tượng, mức độ nhạy cảm và đánh giá rủi ro liên quan.
3. Người phê duyệt, thẩm quyền, thời gian và điều kiện phê duyệt.
4. Người thực thi, tài khoản sử dụng, thời điểm và các thao tác đã thực hiện.
5. Bằng chứng gốc như nhật ký hệ thống, cấu hình trước/sau, kết quả kiểm thử hoặc biên bản.
6. Người kiểm tra, tiêu chí kiểm tra, kết quả và thời điểm xác nhận.
7. Sai lệch, ngoại lệ, hành động khắc phục, người chịu trách nhiệm và thời hạn.
8. Kết quả đóng yêu cầu và rủi ro còn lại nếu có.

Bằng chứng cần được bảo vệ khỏi sửa đổi trái phép, có thời hạn lưu giữ và quyền truy cập phù hợp. Nếu hệ thống ghi nhận thời gian, cần đồng bộ nguồn thời gian và giữ khả năng đối chiếu giữa các hệ thống. Tài khoản dùng chung làm giảm khả năng quy trách nhiệm; nên sử dụng định danh cá nhân và cơ chế quản lý phiên đặc quyền.

### Ví dụ cấu trúc hồ sơ kiểm tra thay đổi

| Trường | Ví dụ nội dung |
|---|---|
| Mã thay đổi | CHG-2026-015 |
| Mục tiêu | Cập nhật cấu hình bảo mật cho máy chủ ứng dụng |
| Phê duyệt | Chủ sở hữu dịch vụ; thời điểm và phạm vi được duyệt |
| Người thực thi | Tài khoản định danh của kỹ sư vận hành |
| Bằng chứng thực thi | Nhật ký lệnh, phiên bản cấu hình trước/sau, thời gian triển khai |
| Tiêu chí kiểm tra | Dịch vụ hoạt động, cấu hình đạt chuẩn, không có lỗi nghiêm trọng |
| Người kiểm tra | Kỹ sư khác hoặc người quản lý kỹ thuật được chỉ định |
| Kết quả | Đạt/không đạt; phát hiện và hành động khắc phục |
| Đóng thay đổi | Người có thẩm quyền xác nhận và thời điểm đóng |

Mã và dữ liệu trong bảng chỉ là ví dụ. Hồ sơ thực tế phải liên kết đến hệ thống quản lý thay đổi và bằng chứng gốc của tổ chức.

## 10. Giám sát hiệu quả của phân tách nhiệm vụ

Tổ chức cần theo dõi xem quy trình phân tách có được thực hiện thật sự và có phát hiện sai lệch hay không. Một số chỉ số có thể sử dụng:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ giao dịch nhạy cảm có người thực thi và người kiểm tra khác nhau | Đo mức độ tuân thủ nguyên tắc maker-checker | Theo dõi theo loại giao dịch và mức rủi ro |
| Số xung đột SoD chưa xử lý | Cho biết các tổ hợp quyền có nguy cơ bị lạm dụng | Ưu tiên xung đột liên quan đến quyền đặc quyền và dữ liệu nhạy cảm |
| Tỷ lệ kiểm tra hoàn thành đúng hạn | Đo việc kiểm tra có diễn ra theo quy trình | Phân tích các trường hợp trễ và nguyên nhân |
| Tỷ lệ kiểm tra phát hiện sai lệch | Cho biết khả năng phát hiện vấn đề của kiểm soát | Xem xét chất lượng tiêu chí và mức độ sai lệch |
| Số ngoại lệ quá hạn | Đo rủi ro tồn đọng do thiếu phân tách hoặc bỏ qua quy trình | Báo cáo chủ sở hữu và cấp phê duyệt |
| Tỷ lệ hành động khắc phục hoàn thành | Theo dõi việc xử lý phát hiện sau kiểm tra | Kiểm tra bằng chứng đóng và hiệu quả sửa chữa |
| Số hành động đặc quyền không có định danh cá nhân | Phát hiện tài khoản dùng chung hoặc nhật ký thiếu truy vết | Lập kế hoạch thay thế và giám sát tăng cường |

Chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, chủ sở hữu và tần suất báo cáo. Tỷ lệ kiểm tra hoàn thành cao không có nghĩa kiểm soát hiệu quả nếu người kiểm tra chỉ ký xác nhận mà không xem bằng chứng. Ngược lại, số phát hiện tăng có thể cho thấy hoạt động kiểm tra đang phát hiện vấn đề tốt hơn; cần xem xét mức độ nghiêm trọng và xu hướng khắc phục.

## 11. Ví dụ thực tế: cấp quyền quản trị cho hệ thống dữ liệu khách hàng

Một nhân viên kỹ thuật cần quyền quản trị tạm thời trên cơ sở dữ liệu khách hàng để xử lý lỗi hiệu năng. Cơ sở dữ liệu chứa thông tin cá nhân và được sử dụng bởi nhiều dịch vụ. Nếu nhân viên tự yêu cầu, tự phê duyệt và tự cấp quyền, họ có thể nhận quyền rộng hơn nhu cầu hoặc truy cập dữ liệu mà không có sự giám sát phù hợp.

### Phân công vai trò

- Quản lý kỹ thuật khởi tạo yêu cầu, nêu sự cố, công việc cần làm và thời hạn.
- Chủ sở hữu dữ liệu xác nhận phạm vi dữ liệu và mục đích truy cập.
- Chủ sở hữu hệ thống hoặc người được ủy quyền phê duyệt quyền quản trị tạm thời.
- Quản trị viên IAM thực hiện cấp quyền theo cấu hình được duyệt.
- Người kiểm tra độc lập xác nhận quyền, thời hạn, nhóm đặc quyền và nhật ký phiên.
- Chủ sở hữu rủi ro theo dõi ngoại lệ và rủi ro còn lại nếu điều kiện kiểm soát chưa đầy đủ.

### Các bước thực hiện

1. Yêu cầu ghi rõ mã sự cố, lý do, tài khoản, hệ thống, thao tác dự kiến và thời gian cần quyền.
2. Người phê duyệt xác nhận quyền tối thiểu, thời hạn ngắn nhất cần thiết và yêu cầu giám sát.
3. Quản trị viên IAM cấp quyền cho tài khoản cá nhân, bật xác thực mạnh và cấu hình tự động thu hồi.
4. Nhân viên kỹ thuật thực hiện qua phiên được ghi nhật ký; mọi thao tác ngoài phạm vi phải xin phê duyệt lại.
5. Người kiểm tra xác minh quyền đã được thu hồi, nhật ký được lưu và dữ liệu không bị truy cập ngoài mục đích.
6. Nếu phát hiện sai lệch, người kiểm tra báo cáo chủ sở hữu hệ thống và an toàn thông tin để xử lý.

### Bằng chứng và kết quả

Hồ sơ gồm yêu cầu, phê duyệt, bản ghi cấp quyền, nhật ký phiên, thời điểm thu hồi, kết quả kiểm tra và các phát hiện. Nhờ phân tách nhiệm vụ, tổ chức có thể xác định ai yêu cầu, ai cho phép, ai cấp quyền, ai sử dụng và ai xác nhận kết quả. Nếu xảy ra sự cố, bằng chứng hỗ trợ điều tra và xác định trách nhiệm.

## 12. Sai lầm thường gặp

- **Chỉ phân tách theo chức danh:** hai người có chức danh khác nhau vẫn có thể dùng chung tài khoản hoặc cùng kiểm soát toàn bộ quy trình.
- **Người kiểm tra chỉ ký tên:** không xem bằng chứng, tiêu chí hoặc kết quả thực tế nên không tạo thêm giá trị kiểm soát.
- **Người thực thi tự phê duyệt:** tạo điều kiện cho tự cấp quyền, tự triển khai thay đổi hoặc tự chấp nhận rủi ro.
- **Không phân biệt kiểm tra và kiểm toán:** rà soát vận hành hàng ngày không thay thế đánh giá độc lập về hiệu quả của toàn bộ cơ chế.
- **Không xác định tiêu chí trước:** người kiểm tra đánh giá theo cảm tính, kết quả thiếu nhất quán và khó truy vết.
- **Tạo quá nhiều bước duyệt:** quy trình chậm, người dùng tìm cách đi vòng hoặc phê duyệt hình thức.
- **Bỏ qua ngoại lệ khẩn cấp:** thao tác khẩn cấp không có hậu kiểm, thời hạn hoặc người chịu trách nhiệm.
- **Không xử lý xung đột quyền:** ma trận SoD được lập nhưng quyền thực tế trong hệ thống không được rà soát.
- **Không có kiểm soát bù trừ:** tổ chức biết thiếu nhân sự nhưng không thiết kế giám sát hoặc đối soát độc lập.
- **Không lưu bằng chứng:** sau một thời gian không thể chứng minh ai đã làm, ai đã kiểm tra và kết quả ra sao.
- **Không theo dõi phát hiện:** sai lệch được ghi nhận nhưng không có người chịu trách nhiệm hoặc thời hạn khắc phục.

## 13. Kết luận

Phân định người thực thi và người kiểm tra là một cơ chế quan trọng để giảm xung đột nhiệm vụ, hạn chế lạm dụng quyền và tăng độ tin cậy của kiểm soát an toàn thông tin. Tổ chức cần xác định rõ ai khởi tạo, ai phê duyệt, ai thực hiện, ai kiểm tra và ai chịu trách nhiệm về rủi ro; đồng thời quy định tiêu chí, quyền hạn, bằng chứng và cách xử lý sai lệch.

Mức phân tách phải phù hợp với tác động và khả năng xảy ra rủi ro. Khi không thể tách hoàn toàn, tổ chức cần sử dụng kiểm soát bù trừ có chủ sở hữu, thời hạn và bằng chứng. Việc theo dõi định kỳ giúp bảo đảm phân tách nhiệm vụ hoạt động trong thực tế và hỗ trợ quyết định, giám sát cũng như kiểm toán.
