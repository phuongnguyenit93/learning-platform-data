# Evidence đủ và phù hợp

Bằng chứng kiểm soát (control evidence) là thông tin có thể kiểm tra được, dùng để chứng minh một kiểm soát đã được thiết kế, triển khai và vận hành theo yêu cầu trong phạm vi và thời gian xác định. Bằng chứng giúp chủ sở hữu kiểm soát, chức năng quản trị rủi ro, CISO và kiểm toán hiểu kiểm soát thực sự hoạt động như thế nào, vấn đề nào còn tồn tại và kết luận đánh giá được hình thành từ đâu.

Bằng chứng **đủ** (sufficient) là bằng chứng có số lượng và phạm vi thích hợp để hỗ trợ kết luận. Bằng chứng **phù hợp** (appropriate) là bằng chứng có chất lượng, liên quan và độ tin cậy đủ để trả lời câu hỏi kiểm tra. Một thư mục có hàng trăm ảnh chụp màn hình vẫn có thể không đủ nếu không chứng minh được đúng hệ thống, đúng kỳ, đúng người thực hiện hoặc không thể xác minh dữ liệu có bị thay đổi. Ngược lại, một bản ghi hệ thống có nguồn gốc rõ ràng và bao phủ đầy đủ kỳ đánh giá có thể có giá trị cao hơn nhiều tài liệu rời rạc.

Trong module **SECURITY_GOVERNANCE_RISK**, bằng chứng đủ và phù hợp là nền tảng để chứng minh kiểm soát, đánh giá rủi ro còn lại, hỗ trợ quyết định treatment và acceptance, theo dõi nghĩa vụ, cũng như giải trình với lãnh đạo và kiểm toán. Mục tiêu không phải thu thập càng nhiều tệp càng tốt; mục tiêu là có bằng chứng đáng tin cậy, gắn đúng mục tiêu kiểm soát và đủ sức hỗ trợ kết luận.

## 1. Vì sao bằng chứng kiểm soát quan trọng?

Một chính sách hoặc quy trình mô tả cách tổ chức dự định vận hành kiểm soát. Bằng chứng cho biết kiểm soát có được thực hiện trong thực tế hay không. Ví dụ, chính sách có thể yêu cầu rà soát quyền truy cập hằng quý, nhưng chỉ biên bản, dữ liệu hệ thống và hồ sơ xử lý ngoại lệ mới cho thấy việc rà soát đã diễn ra, bao phủ đúng tài khoản và các quyền không phù hợp đã được xử lý.

Bằng chứng giúp tổ chức:

- xác minh kiểm soát có được thiết kế để đạt mục tiêu hay không;
- chứng minh kiểm soát đã được triển khai vào đúng tài sản và phạm vi;
- đánh giá kiểm soát có hoạt động nhất quán trong kỳ hay không;
- phát hiện ngoại lệ, sai lệch, khoảng trống và kiểm soát không hiệu quả;
- xác định rủi ro còn lại và mức độ tin cậy của đánh giá;
- hỗ trợ lựa chọn, ưu tiên và theo dõi biện pháp xử lý;
- chứng minh trách nhiệm, quyết định và hành động khắc phục;
- cung cấp dấu vết để người khác có thể xem xét hoặc tái thực hiện kiểm tra.

Thiếu bằng chứng không nhất thiết chứng minh kiểm soát chưa từng được thực hiện. Tuy nhiên, nếu tổ chức không thể chứng minh việc thực hiện bằng thông tin đáng tin cậy, kết luận về hiệu lực kiểm soát sẽ bị giới hạn. Cần phân biệt “kiểm soát không hoạt động” với “chưa có đủ bằng chứng để xác nhận kiểm soát hoạt động”.

## 2. Phân biệt tính đầy đủ và tính phù hợp

Hai thuộc tính này bổ trợ nhau và cần được đánh giá đồng thời.

| Thuộc tính | Câu hỏi chính | Ví dụ |
|---|---|---|
| Sufficiency – Đầy đủ | Có đủ lượng, phạm vi, kỳ và mẫu để hỗ trợ kết luận không? | Có hồ sơ của toàn bộ kỳ rà soát quyền hoặc mẫu đại diện theo phương pháp đã xác định |
| Appropriateness – Phù hợp | Bằng chứng có liên quan và đáng tin cậy không? | Dữ liệu xuất trực tiếp từ hệ thống có nguồn gốc, thời điểm và tính toàn vẹn được xác minh |

Một bộ bằng chứng có thể:

- đủ về số lượng nhưng không phù hợp vì lấy từ nguồn không đáng tin;
- phù hợp về chất lượng nhưng chưa đủ vì chỉ bao phủ một phần kỳ;
- vừa đủ vừa phù hợp để hỗ trợ kết luận;
- thiếu cả số lượng lẫn chất lượng nên không thể kết luận đáng tin cậy.

### 2.1. Ví dụ về bằng chứng đủ nhưng không phù hợp

Nhóm kiểm soát cung cấp 50 ảnh chụp màn hình cho thấy một số tài khoản đã được rà soát. Tuy nhiên, ảnh không hiển thị tên hệ thống, thời điểm, bộ lọc, tổng số tài khoản hoặc người thực hiện. Không thể xác định 50 ảnh có đại diện cho toàn bộ quần thể hay không. Số lượng ảnh nhiều không khắc phục được vấn đề về nguồn gốc, phạm vi và tính liên quan.

### 2.2. Ví dụ về bằng chứng phù hợp nhưng chưa đủ

Một báo cáo được xuất trực tiếp từ hệ thống quản lý định danh, có thời điểm và dấu vết nguồn rõ ràng, chứng minh một đợt rà soát quyền đã diễn ra. Tuy nhiên, báo cáo chỉ bao phủ một tháng trong kỳ đánh giá sáu tháng. Bằng chứng có thể đáng tin cậy cho tháng đó nhưng chưa đủ để kết luận về toàn bộ kỳ.

### 2.3. Đánh giá theo mục tiêu kiểm tra

Không có một loại tài liệu nào tự động là bằng chứng đủ và phù hợp cho mọi kiểm soát. Cần bắt đầu bằng câu hỏi: kiểm soát cần chứng minh điều gì? Sau đó xác định loại bằng chứng, phạm vi, kỳ, nguồn, thuộc tính chất lượng và cách kiểm tra phù hợp.

## 3. Các thuộc tính của bằng chứng phù hợp

Chất lượng bằng chứng có thể được đánh giá qua nhiều thuộc tính. Tùy mục tiêu kiểm soát, không phải mọi thuộc tính đều có trọng số như nhau, nhưng các thuộc tính cốt lõi cần được xem xét.

### 3.1. Tính liên quan (relevance)

Bằng chứng phải liên quan trực tiếp đến mục tiêu kiểm soát và câu hỏi đang kiểm tra. Ví dụ, danh sách tài khoản hiện tại có thể hỗ trợ đánh giá trạng thái quyền truy cập, nhưng không tự chứng minh rằng việc phê duyệt quyền đã được thực hiện đúng trong quá khứ.

Hãy kiểm tra:

- bằng chứng có đúng kiểm soát và mục tiêu không;
- có đúng hệ thống, môi trường, dữ liệu và đơn vị không;
- có bao phủ đúng kỳ hoặc sự kiện cần đánh giá không;
- nội dung có chứng minh được điều đang được kết luận không.

### 3.2. Độ tin cậy (reliability)

Độ tin cậy phụ thuộc vào nguồn, cách tạo, cách lưu và khả năng xác minh bằng chứng. Thông tin từ hệ thống có kiểm soát truy cập, nhật ký và quy trình xuất dữ liệu được quản lý thường đáng tin hơn một bảng tính tự lập không rõ nguồn. Tuy vậy, nguồn hệ thống cũng có thể sai nếu cấu hình, đồng hồ, bộ lọc hoặc quyền quản trị không phù hợp.

Khi đánh giá độ tin cậy, xem xét:

- nguồn tạo ra bằng chứng và người chịu trách nhiệm;
- mức độc lập của nguồn so với người được kiểm tra;
- cách dữ liệu được thu thập, xuất và truyền;
- quyền sửa, xóa hoặc thay đổi dữ liệu;
- dấu vết truy cập và thay đổi;
- khả năng đối chiếu với nguồn khác;
- tính nhất quán giữa tài liệu và thực tế vận hành.

### 3.3. Tính đầy đủ về phạm vi (completeness)

Bằng chứng cần bao phủ đúng đối tượng, hoạt động và thời gian. Một báo cáo có thể đầy đủ cho một máy chủ nhưng không đầy đủ cho toàn bộ cụm; một biên bản có thể ghi đủ chữ ký nhưng không bao gồm các tài khoản ngoại lệ.

Nên xác minh tổng số bản ghi, tiêu chí lọc, các trường bị loại, phạm vi hệ thống, kỳ báo cáo và cách xử lý dữ liệu thiếu.

### 3.4. Tính chính xác (accuracy)

Dữ liệu phải phản ánh đúng sự kiện hoặc trạng thái được mô tả. Ví dụ, thời gian thực hiện trong nhật ký cần nhất quán với múi giờ; mã tài sản phải khớp danh mục; người phê duyệt phải đúng danh tính và vai trò tại thời điểm quyết định.

Có thể kiểm tra tính chính xác bằng cách đối chiếu với nguồn độc lập, xác minh một số bản ghi gốc, kiểm tra phép biến đổi hoặc tái tạo báo cáo.

### 3.5. Tính xác thực và nguồn gốc (authenticity and provenance)

Cần biết bằng chứng do hệ thống hoặc người nào tạo, vào thời điểm nào, qua quy trình nào và đã trải qua những bước xử lý nào. Tệp được gửi qua email không tự chứng minh rằng nó được xuất từ hệ thống thật hoặc không bị chỉnh sửa.

Nguồn gốc có thể được thể hiện qua metadata, nhật ký xuất, mã hồ sơ, chữ ký số, hệ thống lưu trữ, người cung cấp, thời điểm thu thập và lịch sử xử lý.

### 3.6. Tính kịp thời (timeliness)

Bằng chứng phải phù hợp với thời kỳ và thời điểm cần kiểm tra. Một ảnh cấu hình được chụp sau ngày đánh giá không tự chứng minh cấu hình đã tồn tại trong kỳ trước. Một chứng nhận nhà cung cấp hết hạn có thể không còn phù hợp để chứng minh trạng thái hiện tại.

Ghi rõ ngày tạo, ngày thu thập, kỳ dữ liệu, ngày hiệu lực và khoảng thời gian mà bằng chứng hỗ trợ.

### 3.7. Tính toàn vẹn (integrity)

Bằng chứng cần được bảo vệ khỏi sửa đổi hoặc xóa trái phép. Tùy mức độ quan trọng, tổ chức có thể sử dụng quyền truy cập hạn chế, lưu trữ bất biến, kiểm soát phiên bản, checksum/hash, chữ ký số và nhật ký truy cập.

Hash có thể giúp phát hiện tệp thay đổi sau khi tạo hash, nhưng không tự chứng minh nội dung ban đầu là đúng hoặc nguồn tạo là đáng tin. Cần kết hợp với nguồn gốc và quy trình thu thập.

### 3.8. Khả năng truy vết và tái thực hiện (traceability and reproducibility)

Người xem xét phải có khả năng lần từ kết luận về bằng chứng gốc, hiểu cách chọn mẫu và cách kiểm tra. Nếu báo cáo được tạo từ nhiều nguồn, cần lưu truy vấn, bộ lọc, phiên bản dữ liệu và phép biến đổi quan trọng.

### 3.9. Tính độc lập và khách quan

Bằng chứng được xác nhận bởi người độc lập với hoạt động được kiểm tra có thể tăng độ tin cậy. Ví dụ, báo cáo kiểm thử độc lập hoặc xác nhận của bên thứ ba có thể bổ trợ hồ sơ tự đánh giá. Tuy nhiên, cần kiểm tra phạm vi, thời gian, phương pháp và các giới hạn của bên cung cấp.

## 4. Các nguồn bằng chứng kiểm soát

Bằng chứng có thể đến từ con người, quy trình, ứng dụng, hạ tầng, nhà cung cấp hoặc bên đánh giá độc lập.

| Nguồn | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Hệ thống kỹ thuật | Nhật ký xác thực, cấu hình, cảnh báo SIEM, báo cáo EDR | Phạm vi thu thập, đồng bộ thời gian, bộ lọc, quyền quản trị và lưu trữ |
| Hệ thống quản lý quy trình | Ticket, yêu cầu thay đổi, phê duyệt, workflow | Trạng thái, người thực hiện, thời điểm, lịch sử và liên kết hồ sơ |
| Tài liệu chính thức | Chính sách, quy trình, tiêu chuẩn, biên bản | Phiên bản, ngày hiệu lực, chủ sở hữu và phê duyệt |
| Hồ sơ nhân sự | Danh sách nhân viên, phân công, đào tạo, nghỉ việc | Tính cập nhật, quyền truy cập và bảo vệ dữ liệu cá nhân |
| Hồ sơ nhà cung cấp | Hợp đồng, báo cáo bảo đảm, SLA, xác nhận kiểm soát | Phạm vi dịch vụ, kỳ, ngoại lệ, nhà thầu phụ và độ độc lập |
| Quan sát trực tiếp | Quan sát quy trình, cấu hình hoặc thao tác | Thời điểm, người quan sát, phạm vi và khả năng lặp lại |
| Phỏng vấn | Trao đổi với người vận hành, chủ sở hữu và quản lý | Người trả lời, câu hỏi, xác nhận bằng tài liệu và giới hạn trí nhớ |
| Kiểm thử | Kết quả kiểm tra cấu hình, khôi phục, quyền hoặc quy trình | Phương pháp, môi trường, dữ liệu đầu vào, người thực hiện và kết quả |
| Kiểm toán/đánh giá độc lập | Báo cáo kiểm toán, kiểm thử xâm nhập, đánh giá tuân thủ | Phạm vi, tiêu chí, thời gian, ngoại lệ và giới hạn sử dụng |

### 4.1. Bằng chứng trực tiếp và gián tiếp

Bằng chứng trực tiếp thể hiện việc kiểm soát đã diễn ra hoặc trạng thái được kiểm tra trực tiếp, ví dụ nhật ký phê duyệt, kết quả kiểm thử hoặc hồ sơ xử lý ticket. Bằng chứng gián tiếp hỗ trợ suy luận, ví dụ chính sách mô tả yêu cầu, tài liệu đào tạo hoặc lời xác nhận của người vận hành.

Một chính sách đã phê duyệt chứng minh tổ chức đã ban hành quy định, nhưng không chứng minh nhân viên thực hiện quy định. Một cuộc phỏng vấn có thể giúp hiểu quy trình, nhưng thường cần được củng cố bằng hồ sơ hoặc quan sát.

### 4.2. Bằng chứng nội bộ và bên ngoài

Bằng chứng nội bộ được tạo bởi chính tổ chức, chẳng hạn log, ticket và biên bản. Bằng chứng bên ngoài có thể gồm báo cáo kiểm toán nhà cung cấp, chứng nhận, xác nhận ngân hàng hoặc tài liệu từ cơ quan có thẩm quyền.

Bằng chứng bên ngoài có thể có mức độc lập cao hơn, nhưng vẫn cần kiểm tra tính liên quan. Một chứng nhận không bao phủ đúng dịch vụ, địa điểm hoặc kỳ đánh giá thì không đủ để chứng minh kiểm soát của dịch vụ đang dùng.

### 4.3. Không có thứ bậc nguồn tuyệt đối

Nguồn do hệ thống tạo không luôn đáng tin hơn tài liệu do con người tạo. Một log có thể thiếu sự kiện do cấu hình sai; một biên bản có thể đáng tin nếu được lập theo quy trình kiểm soát và đối chiếu độc lập. Cần đánh giá nguồn trong bối cảnh cụ thể, không áp dụng máy móc một thứ bậc.

## 5. Bằng chứng cho từng khía cạnh của kiểm soát

Để kết luận kiểm soát hiệu quả, cần phân biệt thiết kế, triển khai và vận hành.

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Thiết kế (design) | Nếu được thực hiện đúng, kiểm soát có đủ để đạt mục tiêu không? | Mô tả kiểm soát, tiêu chí, vai trò, tần suất, luồng phê duyệt, xử lý ngoại lệ |
| Triển khai (implementation) | Kiểm soát đã được đưa vào môi trường và phạm vi liên quan chưa? | Cấu hình, danh sách tài sản, phân công, biên bản triển khai, xác nhận nghiệm thu |
| Vận hành (operating effectiveness) | Kiểm soát có được thực hiện nhất quán trong kỳ không? | Nhật ký thực hiện, mẫu hồ sơ, ticket, phê duyệt, kết quả kiểm tra và xử lý sai lệch |

Một tài liệu thiết kế tốt không chứng minh việc triển khai. Một ảnh cấu hình tại một thời điểm không chứng minh kiểm soát vận hành suốt cả năm. Cần chọn bằng chứng phù hợp với từng câu hỏi.

### 5.1. Ví dụ với kiểm soát rà soát quyền truy cập

- **Thiết kế:** quy trình quy định chủ sở hữu ứng dụng rà soát quyền mỗi quý, xác nhận quyền cần thiết và xử lý quyền không phù hợp.
- **Triển khai:** hệ thống đã có danh sách chủ sở hữu, lịch workflow, phạm vi tài khoản và cơ chế ghi nhận phê duyệt.
- **Vận hành:** có bằng chứng các kỳ rà soát đã diễn ra, danh sách tài khoản được gửi đầy đủ, quyết định được ghi nhận và quyền không phù hợp đã bị thu hồi đúng hạn.

Nếu chỉ có policy và danh sách chủ sở hữu, tổ chức mới có bằng chứng về thiết kế và một phần triển khai. Muốn kết luận vận hành, cần bằng chứng của các lần rà soát thực tế.

### 5.2. Kiểm soát thủ công, tự động và kết hợp

| Loại kiểm soát | Bằng chứng thường cần |
|---|---|
| Thủ công | Hồ sơ người thực hiện, thời điểm, bước kiểm tra, kết quả, phê duyệt, ngoại lệ và xử lý |
| Tự động | Cấu hình, phiên bản, phạm vi tài sản, log thực thi, cảnh báo lỗi, quyền thay đổi và giám sát |
| Kết hợp | Bằng chứng hệ thống tạo đầu vào/kết quả và bằng chứng con người rà soát, xử lý hoặc phê duyệt |

Với kiểm soát tự động, cần xác minh logic và cấu hình không bị thay đổi trái phép, hệ thống có bao phủ đúng đối tượng và lỗi thực thi được phát hiện. Với kiểm soát thủ công, cần xác minh người thực hiện có đủ năng lực, thông tin đầu vào đầy đủ và các bước được thực hiện theo quy trình.

## 6. Xác định bằng chứng cần có từ mục tiêu kiểm soát

Trước khi yêu cầu tài liệu, hãy chuyển mục tiêu kiểm soát thành câu hỏi kiểm tra cụ thể.

Ví dụ, mục tiêu “chỉ người được phép mới có quyền truy cập dữ liệu nhạy cảm” có thể được tách thành:

1. Quyền truy cập được cấp sau khi có phê duyệt phù hợp không?
2. Quyền được giới hạn theo vai trò và nhu cầu công việc không?
3. Quyền được rà soát định kỳ hoặc khi thay đổi vai trò không?
4. Quyền không còn cần thiết được thu hồi đúng hạn không?
5. Hoạt động truy cập đặc quyền có được ghi nhận và giám sát không?

Mỗi câu hỏi cần bằng chứng khác nhau. Một danh sách quyền hiện tại có thể hỗ trợ câu hỏi 2, nhưng không đủ chứng minh câu hỏi 1, 3 hoặc 4. Một log đăng nhập có thể chứng minh sự kiện truy cập, nhưng không tự chứng minh quyền đó đã được phê duyệt.

### 6.1. Ma trận mục tiêu - kiểm soát - bằng chứng

| Mục tiêu kiểm tra | Hoạt động kiểm soát | Bằng chứng phù hợp |
|---|---|---|
| Chỉ quyền được phê duyệt mới được cấp | Quy trình yêu cầu và phê duyệt quyền | Ticket yêu cầu, phê duyệt, log cấp quyền, đối chiếu danh tính |
| Quyền phù hợp với nhiệm vụ | Rà soát quyền theo vai trò | Danh sách quyền, ma trận vai trò, xác nhận chủ sở hữu, ngoại lệ |
| Quyền dư thừa được thu hồi | Quy trình thu hồi khi nghỉ việc/chuyển vai trò | Hồ sơ nhân sự, ticket thu hồi, log hệ thống, thời gian hoàn tất |
| Truy cập đặc quyền được giám sát | Ghi nhật ký và rà soát phiên | Log phiên, cảnh báo, hồ sơ điều tra và xử lý |
| Cấu hình an toàn được duy trì | Quản lý cấu hình và thay đổi | Baseline, kết quả quét, ticket thay đổi, phê duyệt và kiểm tra sau thay đổi |

Ma trận giúp tránh thu thập tài liệu theo tên gọi mà không rõ nó chứng minh điều gì. Mỗi bằng chứng cần được liên kết với một mục tiêu hoặc một phần của mục tiêu.

## 7. Thu thập và kiểm tra tính đầy đủ của quần thể

Khi kiểm tra kiểm soát vận hành theo nhiều lần, cần xác định quần thể (population) trước khi chọn mẫu. Quần thể là toàn bộ đơn vị có thể được kiểm tra trong phạm vi và kỳ xác định, chẳng hạn mọi yêu cầu cấp quyền trong quý hoặc tất cả bản sao lưu hằng ngày trong tháng.

### 7.1. Xác định quần thể

Ghi rõ:

- đơn vị kiểm tra: giao dịch, ticket, tài khoản, lần chạy, máy chủ hoặc sự kiện;
- hệ thống nguồn và chủ sở hữu dữ liệu;
- thời gian bắt đầu và kết thúc;
- tiêu chí bao gồm và loại trừ;
- tổng số bản ghi;
- bộ lọc, truy vấn và phép biến đổi;
- các khoảng thời gian hoặc nhóm dữ liệu bị thiếu.

Không thể kết luận mẫu đại diện nếu chưa biết quần thể có đầy đủ hay không. Ví dụ, danh sách ticket chỉ lấy từ một hệ thống trong khi một số đơn vị xử lý yêu cầu qua email có thể bỏ sót phần hoạt động quan trọng.

### 7.2. Đối chiếu tính đầy đủ

Có thể đối chiếu quần thể với nguồn độc lập hoặc tổng kiểm soát:

- so sánh số ticket với báo cáo workflow;
- đối chiếu danh sách nhân viên với hệ thống định danh;
- đối chiếu số lần chạy backup với lịch tác vụ;
- kiểm tra dải thời gian và bản ghi đầu/cuối;
- kiểm tra bản ghi bị trùng, thiếu hoặc bị loại;
- so sánh số liệu với báo cáo vận hành hoặc tổng hợp khác.

Nếu quần thể không đầy đủ, cần sửa nguồn dữ liệu, mở rộng phạm vi hoặc giới hạn kết luận. Không nên lấy mẫu trên một danh sách không đáng tin rồi tuyên bố kiểm soát hiệu quả cho toàn bộ kỳ.

### 7.3. Chọn mẫu phù hợp

Phương pháp chọn mẫu phụ thuộc mục tiêu:

| Phương pháp | Khi phù hợp | Lưu ý |
|---|---|---|
| Toàn bộ (100%) | Quần thể nhỏ hoặc từng sự kiện có mức trọng yếu cao | Tốn nguồn lực nhưng có thể cần thiết với giao dịch trọng yếu |
| Ngẫu nhiên | Muốn mỗi đơn vị có cơ hội được chọn và giảm thiên lệch lựa chọn | Cần quần thể đầy đủ và cách chọn có thể tái lập |
| Phân tầng | Quần thể có nhóm khác nhau về rủi ro hoặc đặc điểm | Chọn mẫu từ từng nhóm, ví dụ quyền đặc quyền và quyền thông thường |
| Theo rủi ro (risk-based) | Muốn tập trung vào giao dịch, tài khoản hoặc ngoại lệ có rủi ro cao | Không tự động hỗ trợ suy rộng thống kê cho toàn bộ quần thể |
| Theo khoảng thời gian | Muốn bao phủ nhiều thời điểm hoặc chu kỳ | Cần bảo đảm không bỏ qua các kỳ hoặc giai đoạn quan trọng |

Không có một cỡ mẫu cố định phù hợp cho mọi kiểm soát. Cỡ mẫu cần xét tần suất, mức độ trọng yếu, độ tin cậy cần đạt, mức sai lệch chấp nhận, kết quả kỳ trước, độ biến động và mục tiêu suy luận. Nếu cần kết luận thống kê, phải sử dụng phương pháp lấy mẫu thống kê phù hợp và ghi rõ giả định.

### 7.4. Ghi lại phương pháp lấy mẫu

Hồ sơ nên nêu quần thể, nguồn, tổng số, cách chọn, tiêu chí, cỡ mẫu, ngày chọn, người chọn, các bản ghi thay thế (nếu có) và giới hạn. Nếu mẫu được chọn thủ công theo phán đoán, cần nêu lý do và không diễn giải kết quả như một ước lượng thống kê cho toàn bộ quần thể.

## 8. Kiểm tra bằng chứng kỹ thuật

Bằng chứng kỹ thuật thường có khối lượng lớn và phụ thuộc vào cấu hình hệ thống. Cần hiểu dữ liệu được tạo như thế nào trước khi sử dụng.

### 8.1. Nhật ký hệ thống

Khi sử dụng log, kiểm tra:

- nguồn phát sinh và thiết bị/hệ thống tạo log;
- phạm vi sự kiện được ghi;
- đồng bộ thời gian và múi giờ;
- cấu hình lọc, mức log và khoảng lưu trữ;
- quyền truy cập, sửa và xóa;
- tình trạng mất log hoặc gián đoạn thu thập;
- cách xuất, lưu và kiểm tra tính toàn vẹn.

Log không ghi nhận sự kiện không đồng nghĩa sự kiện không xảy ra nếu cấu hình không thu thập sự kiện đó hoặc nguồn log bị gián đoạn.

### 8.2. Ảnh chụp màn hình

Ảnh chụp có thể hữu ích để minh họa trạng thái hoặc thao tác tại một thời điểm. Tuy nhiên, ảnh thường chỉ thể hiện một góc nhìn và dễ thiếu ngữ cảnh. Nên có:

- tên hệ thống và môi trường;
- thời điểm chụp và múi giờ;
- người chụp hoặc tài khoản thực hiện;
- bộ lọc và phạm vi hiển thị;
- mã hồ sơ hoặc liên kết đến bản ghi gốc;
- thông tin về trạng thái trước/sau khi thao tác.

Khi có thể, hãy giữ bản xuất dữ liệu hoặc bản ghi gốc cùng ảnh minh họa. Không nên dùng ảnh đã cắt bỏ thông tin quan trọng hoặc không thể xác định nguồn làm bằng chứng duy nhất cho một kết luận trọng yếu.

### 8.3. Báo cáo xuất từ hệ thống

Lưu truy vấn hoặc tiêu chí xuất, ngày giờ, tài khoản xuất, phạm vi, số bản ghi và phiên bản báo cáo. Nếu báo cáo được lọc hoặc biến đổi bằng bảng tính, cần giữ bản gốc và ghi lại các bước xử lý.

### 8.4. Cấu hình và trạng thái hiện tại

Ảnh cấu hình hoặc bản export có thể chứng minh trạng thái tại thời điểm thu thập. Để chứng minh trạng thái trong cả kỳ, cần lịch sử thay đổi, cấu hình theo phiên bản, log triển khai hoặc bằng chứng giám sát định kỳ.

## 9. Kiểm tra bằng chứng thủ công và phỏng vấn

Với kiểm soát thủ công, cần kiểm tra không chỉ sự tồn tại của biểu mẫu mà cả việc thực hiện đúng bước.

Ví dụ, một biên bản phê duyệt cần thể hiện:

- yêu cầu hoặc đối tượng được phê duyệt;
- người đề nghị và người phê duyệt;
- vai trò và thẩm quyền tại thời điểm phê duyệt;
- nội dung và phạm vi quyết định;
- ngày giờ và trạng thái;
- điều kiện hoặc ngoại lệ;
- dấu vết thay đổi nếu quyết định được cập nhật.

Phỏng vấn giúp làm rõ cách kiểm soát vận hành, nhưng lời nói cần được đối chiếu với bằng chứng khác khi kết luận về việc thực hiện. Nếu người vận hành mô tả rằng mọi yêu cầu đều được phê duyệt trước, có thể chọn một số ticket để kiểm tra thời điểm phê duyệt so với thời điểm cấp quyền.

Quan sát trực tiếp cũng có giới hạn: người được quan sát có thể thay đổi hành vi khi biết đang được kiểm tra, và quan sát một lần không chứng minh kiểm soát được thực hiện trong toàn bộ kỳ. Cần kết hợp nhiều nguồn và thời điểm.

## 10. Bảo toàn nguồn gốc và tính toàn vẹn của bằng chứng

Với bằng chứng trọng yếu, tổ chức cần duy trì khả năng chứng minh dữ liệu được thu thập từ đâu và không bị thay đổi trái phép sau khi thu thập.

### 10.1. Chuỗi quản lý bằng chứng (chain of custody)

Chain of custody là hồ sơ ghi nhận quá trình thu thập, chuyển giao, truy cập, xử lý và lưu trữ bằng chứng. Không phải mọi tài liệu kiểm soát đều cần quy trình pháp chứng đầy đủ, nhưng với log điều tra, dữ liệu nhạy cảm hoặc bằng chứng có thể dùng trong tranh chấp, việc kiểm soát chuỗi quản lý rất quan trọng.

Hồ sơ có thể ghi:

- mã bằng chứng và mô tả;
- nguồn, hệ thống và vị trí lưu;
- người thu thập, ngày giờ và phương pháp;
- người tiếp nhận và lần chuyển giao;
- bản gốc, bản sao và phép biến đổi;
- hash/checksum nếu áp dụng;
- quyền truy cập và lịch sử truy cập;
- vị trí lưu trữ và thời hạn giữ;
- sự cố hoặc sai lệch trong quá trình bảo quản.

### 10.2. Hash và chữ ký số

Hash có thể hỗ trợ xác minh một tệp có thay đổi so với giá trị hash đã ghi nhận hay không. Chữ ký số có thể hỗ trợ xác minh người ký và tính toàn vẹn của nội dung theo cơ chế chứng thư và quản lý khóa. Cả hai đều cần quy trình tạo, lưu và kiểm tra phù hợp.

Hash không chứng minh tính chính xác của nội dung ban đầu. Chữ ký số cũng không tự chứng minh người ký có thẩm quyền phê duyệt nghiệp vụ. Cần kiểm tra nguồn, danh tính, vai trò và bối cảnh.

### 10.3. Bản gốc và bản làm việc

Giữ bản gốc ở chế độ chỉ đọc hoặc kho được kiểm soát; thực hiện phân tích trên bản sao làm việc. Nếu cần che dữ liệu nhạy cảm, giữ bản gốc trong vùng truy cập hạn chế và lưu bản đã che cùng thông tin về phép xử lý.

## 11. Bảo mật và quyền riêng tư của bằng chứng

Bằng chứng kiểm soát có thể chứa dữ liệu cá nhân, thông tin xác thực, cấu hình nhạy cảm, nhật ký truy cập, dữ liệu khách hàng hoặc chi tiết kiến trúc. Việc thu thập bằng chứng không tạo quyền truy cập không giới hạn vào dữ liệu.

Nguyên tắc quản lý:

- chỉ thu thập dữ liệu cần thiết để trả lời mục tiêu kiểm tra;
- hạn chế quyền truy cập theo vai trò và nhu cầu công việc;
- mã hóa khi truyền và khi lưu nếu phù hợp với mức độ nhạy cảm;
- che hoặc loại bỏ dữ liệu không cần thiết trước khi chia sẻ;
- không đưa mật khẩu, token, khóa bí mật hoặc thông tin xác thực vào hồ sơ;
- lưu ở kho được phê duyệt, có kiểm soát truy cập và nhật ký;
- đặt thời hạn lưu theo chính sách và nghĩa vụ áp dụng;
- xóa hoặc hủy an toàn khi hết thời hạn và không còn nhu cầu hợp lệ;
- kiểm soát việc chia sẻ với kiểm toán, nhà cung cấp và bên thứ ba.

Nếu bằng chứng có dữ liệu nhạy cảm, có thể cung cấp bản trích xuất đã che thông tin, kèm khả năng kiểm tra bản gốc bởi người được ủy quyền. Cần giữ đủ thông tin để xác minh kết luận mà không tiết lộ dữ liệu vượt nhu cầu.

## 12. Xử lý bằng chứng mâu thuẫn, thiếu hoặc bất thường

Không nên bỏ qua bằng chứng trái chiều chỉ vì nó không phù hợp với kết luận ban đầu.

Ví dụ, biên bản rà soát quyền ghi rằng tất cả tài khoản đã được xác nhận, nhưng log hệ thống cho thấy một số tài khoản đặc quyền vẫn hoạt động sau khi nhân viên nghỉ việc. Nhóm đánh giá cần xác minh:

- hai nguồn có cùng phạm vi và thời điểm không;
- log có đúng hệ thống và múi giờ không;
- biên bản có bao gồm tài khoản đặc quyền và tài khoản dịch vụ không;
- có ticket thu hồi quyền nhưng chưa đồng bộ không;
- có ngoại lệ được phê duyệt hay không;
- ai chịu trách nhiệm xử lý sai lệch và khi nào.

Kết quả có thể cho thấy một trong các nguồn không đầy đủ, kiểm soát có ngoại lệ hoặc quy trình không vận hành đúng. Cần ghi lại cách xử lý khác biệt, bằng chứng bổ sung và ảnh hưởng đến kết luận.

### 12.1. Khi bằng chứng không đủ

Nếu không thể thu thập bằng chứng cần thiết:

1. xác định chính xác câu hỏi nào chưa được chứng minh;
2. yêu cầu nguồn thay thế hoặc bằng chứng bổ sung;
3. đánh giá liệu nguồn thay thế có độ tin cậy tương đương không;
4. giới hạn phạm vi hoặc kỳ kết luận nếu cần;
5. ghi rõ hạn chế và mức độ ảnh hưởng;
6. chuyển vấn đề cho chủ sở hữu kiểm soát hoặc cấp quản lý phù hợp;
7. xem xét tác động đến residual risk và quyết định acceptance.

Không nên tự động kết luận “đạt” khi thiếu bằng chứng. Cũng không nên kết luận “không hoạt động” nếu chỉ biết chưa thể xác minh; cần diễn đạt chính xác mức độ không chắc chắn.

## 13. Quy trình quản lý bằng chứng kiểm soát

Một quy trình có thể gồm chín bước:

~~~mermaid
flowchart TD
    A[Xác định mục tiêu và câu hỏi kiểm tra] --> B[Định nghĩa bằng chứng cần có]
    B --> C[Xác định nguồn, phạm vi và kỳ]
    C --> D[Thu thập và ghi metadata]
    D --> E[Kiểm tra đầy đủ và chất lượng]
    E --> F{Đủ và phù hợp?}
    F -- Không --> G[Yêu cầu bổ sung hoặc giới hạn kết luận]
    G --> D
    F -- Có --> H[Phân tích, đối chiếu và kết luận]
    H --> I[Lưu trữ, bảo vệ và đặt lịch rà soát]
~~~

### Bước 1. Xác định mục tiêu và câu hỏi kiểm tra

Làm rõ mục tiêu kiểm soát, rủi ro cần xử lý, tiêu chí đánh giá và kết luận cần đưa ra. Tránh yêu cầu tài liệu chung chung như “gửi bằng chứng kiểm soát truy cập”.

### Bước 2. Định nghĩa bằng chứng cần có

Xác định tài liệu hoặc dữ liệu nào có thể chứng minh từng phần của mục tiêu. Nêu thuộc tính cần có như hệ thống, kỳ, người thực hiện, phạm vi, trạng thái, phê duyệt và kết quả xử lý.

### Bước 3. Xác định nguồn, phạm vi và kỳ

Chọn hệ thống nguồn, chủ sở hữu, quần thể, thời hạn và phương pháp lấy mẫu. Kiểm tra liệu nguồn có bao phủ toàn bộ hoạt động thuộc phạm vi hay không.

### Bước 4. Thu thập và ghi metadata

Ghi mã bằng chứng, người cung cấp, người thu thập, ngày giờ, nguồn, kỳ, phiên bản, bộ lọc và vị trí lưu. Giữ bản gốc hoặc liên kết nguồn theo quy định.

### Bước 5. Kiểm tra đầy đủ và chất lượng

Đánh giá tính liên quan, độ tin cậy, tính chính xác, phạm vi, thời điểm, nguồn gốc và toàn vẹn. Đối chiếu tổng số, mẫu và nguồn độc lập khi cần.

### Bước 6. Xử lý thiếu sót

Yêu cầu bổ sung, chọn nguồn thay thế, mở rộng mẫu hoặc ghi rõ giới hạn. Không hạ tiêu chí chỉ để có thể đánh dấu kiểm soát đạt.

### Bước 7. Phân tích và kết luận

Liên kết bằng chứng với tiêu chí kiểm tra, ghi ngoại lệ và căn cứ. Kết luận nên nêu phạm vi, kỳ, mức độ tin cậy và các hạn chế.

### Bước 8. Lưu trữ và bảo vệ

Đưa bằng chứng vào kho được kiểm soát, phân quyền, bảo vệ tính toàn vẹn và đặt thời hạn lưu.

### Bước 9. Rà soát và cập nhật

Khi kiểm soát, hệ thống, phạm vi hoặc nghĩa vụ thay đổi, cập nhật yêu cầu bằng chứng và cách kiểm tra. Theo dõi các bằng chứng hết hạn hoặc không còn phù hợp.

## 14. Ví dụ: bằng chứng cho kiểm soát rà soát quyền truy cập

Một doanh nghiệp yêu cầu chủ sở hữu ứng dụng rà soát quyền truy cập mỗi quý. Mục tiêu là bảo đảm người dùng chỉ có quyền phù hợp với nhiệm vụ và quyền không còn cần thiết được thu hồi.

### 14.1. Câu hỏi kiểm tra

- Quần thể tài khoản có đầy đủ và đúng kỳ không?
- Chủ sở hữu có đủ thẩm quyền xác nhận không?
- Tất cả tài khoản và quyền có được xem xét không?
- Quyết định giữ, sửa hoặc thu hồi quyền có được ghi lại không?
- Các hành động thu hồi có hoàn thành đúng hạn không?
- Ngoại lệ có được phê duyệt và theo dõi không?

### 14.2. Bằng chứng cần thu thập

| Câu hỏi | Bằng chứng chính | Bằng chứng bổ trợ |
|---|---|---|
| Quần thể đầy đủ? | Báo cáo tài khoản và quyền xuất từ hệ thống | Đối chiếu danh sách nhân sự, tài khoản dịch vụ và danh mục ứng dụng |
| Có rà soát? | Workflow hoặc biên bản rà soát có người xác nhận | Lịch gửi yêu cầu, nhật ký hoàn tất |
| Đúng người phê duyệt? | Danh sách chủ sở hữu và vai trò tại thời điểm rà soát | Ma trận trách nhiệm, ủy quyền |
| Quyết định có được thực hiện? | Ticket thay đổi/thu hồi và log hệ thống | Báo cáo quyền trước và sau xử lý |
| Ngoại lệ được quản lý? | Hồ sơ ngoại lệ, lý do, thời hạn và phê duyệt | Danh sách theo dõi và cảnh báo hết hạn |

### 14.3. Đánh giá tính đầy đủ

Giả sử kỳ kiểm tra có 420 tài khoản. Báo cáo hệ thống chỉ có 390 tài khoản. Nhóm không nên lấy mẫu ngay trên 390 bản ghi. Trước hết cần xác định 30 tài khoản thiếu là tài khoản dịch vụ, tài khoản bị khóa, tài khoản ở tenant khác hay dữ liệu bị lọc nhầm. Chỉ sau khi giải thích và đối chiếu được chênh lệch mới có thể xác định quần thể phù hợp.

### 14.4. Đánh giá tính phù hợp

Một biên bản có chữ ký của chủ sở hữu chứng minh có xác nhận, nhưng cần kiểm tra danh sách đính kèm, thời điểm, phạm vi và quyết định cụ thể. Nếu biên bản ghi “đã rà soát” nhưng không có danh sách quyền hoặc hành động xử lý, nó chưa đủ để chứng minh nội dung rà soát.

### 14.5. Kết luận

Nếu quần thể đầy đủ, người rà soát có thẩm quyền, mẫu được chọn theo phương pháp phù hợp và các sai lệch được xử lý bằng ticket cùng log xác nhận, nhóm có cơ sở kết luận kiểm soát hoạt động trong phạm vi và kỳ đã kiểm tra. Nếu còn 30 tài khoản chưa giải thích, kết luận cần giới hạn hoặc yêu cầu bổ sung bằng chứng.

## 15. Ví dụ: bằng chứng cho kiểm soát sao lưu và phục hồi

Một dịch vụ trọng yếu yêu cầu sao lưu dữ liệu hằng ngày và kiểm thử phục hồi theo lịch.

Các loại bằng chứng khác nhau chứng minh các khía cạnh khác nhau:

- lịch tác vụ và cấu hình chứng minh thiết kế lịch sao lưu;
- log từng lần chạy chứng minh tác vụ đã được thực hiện;
- báo cáo lỗi và cảnh báo chứng minh ngoại lệ được phát hiện;
- ticket xử lý chứng minh lỗi được điều tra và khắc phục;
- báo cáo kiểm thử phục hồi chứng minh dữ liệu có thể được khôi phục;
- kết quả diễn tập chứng minh thời gian và trình tự phục hồi có đáp ứng mục tiêu.

Một dashboard màu xanh chỉ cho thấy trạng thái được hiển thị tại thời điểm xem. Nó không tự chứng minh bản sao lưu đầy đủ, không bị sửa đổi, được lưu ở vị trí độc lập hoặc đã phục hồi thành công. Cần xem dữ liệu gốc, phạm vi và kết quả kiểm thử.

## 16. Sổ đăng ký bằng chứng (evidence register)

Một evidence register giúp tổ chức quản lý mối liên hệ giữa kiểm soát, yêu cầu kiểm tra, bằng chứng và kết luận.

| Trường | Nội dung |
|---|---|
| Evidence ID | Mã duy nhất |
| Control ID | Mã kiểm soát được chứng minh |
| Objective/assertion | Mục tiêu hoặc khẳng định cần kiểm tra |
| Evidence description | Mô tả tài liệu hoặc dữ liệu |
| Source system | Hệ thống hoặc người cung cấp |
| Scope/population | Phạm vi, quần thể và tổng số |
| Period | Kỳ được bao phủ |
| Collection date | Ngày giờ thu thập |
| Collector/owner | Người thu thập và chủ sở hữu |
| Method/query | Cách xuất, truy vấn, bộ lọc hoặc phương pháp lấy mẫu |
| Version/hash | Phiên bản hoặc giá trị kiểm tra toàn vẹn nếu áp dụng |
| Quality assessment | Liên quan, độ tin cậy, đầy đủ, chính xác, kịp thời |
| Finding/reference | Ngoại lệ, kết luận và liên kết hồ sơ |
| Storage/access | Vị trí lưu và quyền truy cập |
| Retention | Thời hạn lưu và ngày rà soát/xóa |

### 16.1. Mẫu metadata cho một bằng chứng

~~~text
Evidence ID:
Control ID:
Mục tiêu kiểm tra:
Mô tả bằng chứng:
Nguồn/hệ thống:
Người cung cấp:
Người thu thập:
Ngày giờ và múi giờ:
Kỳ được bao phủ:
Phạm vi/quần thể:
Tổng số bản ghi:
Truy vấn/bộ lọc:
Phương pháp lấy mẫu:
Phiên bản/hash (nếu áp dụng):
Đánh giá relevance:
Đánh giá reliability:
Đánh giá completeness:
Đánh giá accuracy/timeliness:
Ngoại lệ hoặc giới hạn:
Kết luận được hỗ trợ:
Vị trí lưu:
Quyền truy cập:
Thời hạn lưu:
~~~

## 17. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Control owner | Xác định mục tiêu kiểm soát, bảo đảm kiểm soát được vận hành và cung cấp bằng chứng |
| Evidence owner/source owner | Bảo đảm dữ liệu nguồn đầy đủ, chính xác và có thể truy xuất |
| Người thực hiện kiểm soát | Tạo hồ sơ thực hiện, ghi kết quả và xử lý ngoại lệ |
| Risk owner | Sử dụng bằng chứng để đánh giá rủi ro và quyết định xử lý trong phạm vi thẩm quyền |
| CISO/GRC | Định nghĩa yêu cầu bằng chứng, giám sát chất lượng và tổng hợp trạng thái kiểm soát |
| IT/System administrator | Bảo vệ log, cấu hình, quyền và khả năng truy xuất dữ liệu |
| Legal/Privacy | Tư vấn nghĩa vụ, quyền riêng tư, thời hạn lưu và chia sẻ dữ liệu |
| Internal/External auditor | Đánh giá độc lập bằng chứng trong phạm vi và tiêu chí được giao |

Người cung cấp bằng chứng không nhất thiết là người xác nhận chất lượng cuối cùng. Với kiểm soát trọng yếu, nên có người rà soát độc lập hoặc cơ chế đối chiếu nhằm giảm nguy cơ tự xác nhận không có kiểm chứng.

## 18. Lưu trữ, thời hạn và khả năng truy xuất

Bằng chứng cần được lưu ở vị trí được tổ chức phê duyệt, có cấu trúc và khả năng truy xuất. Cần quy định:

- quy tắc đặt tên và mã định danh;
- cấu trúc thư mục hoặc kho theo kiểm soát, kỳ và hệ thống;
- phiên bản và lịch sử thay đổi;
- quyền xem, tải xuống, sửa và xóa;
- nhật ký truy cập;
- sao lưu và phục hồi kho bằng chứng;
- thời hạn lưu theo chính sách và nghĩa vụ;
- quy trình legal hold hoặc bảo toàn khi có điều tra/tranh chấp;
- hủy an toàn khi hết hạn.

Không nên giữ bằng chứng mãi mãi nếu không có cơ sở; lưu quá lâu làm tăng rủi ro lộ dữ liệu và chi phí quản lý. Ngược lại, xóa quá sớm có thể làm mất khả năng giải trình hoặc vi phạm yêu cầu lưu trữ. Thời hạn cần được xác định với pháp chế, tuân thủ và chủ sở hữu dữ liệu.

## 19. Chỉ số theo dõi chất lượng bằng chứng

Tổ chức có thể theo dõi chất lượng và tính sẵn sàng của bằng chứng qua các chỉ số:

| Chỉ số | Cách hiểu |
|---|---|
| Evidence completeness rate | Tỷ lệ mục bằng chứng bắt buộc đã được cung cấp đầy đủ |
| Evidence acceptance rate | Tỷ lệ bằng chứng được chấp nhận sau kiểm tra chất lượng |
| Evidence rejection rate | Tỷ lệ bằng chứng bị từ chối hoặc yêu cầu bổ sung |
| Timeliness | Tỷ lệ bằng chứng được cung cấp đúng hạn |
| Traceability | Tỷ lệ bằng chứng có nguồn, kỳ, người thu thập và liên kết kiểm soát rõ |
| Exception closure | Tỷ lệ sai lệch được xử lý và có bằng chứng xác minh |
| Stale evidence | Số bằng chứng quá cũ hoặc không còn phù hợp |
| Rework rate | Tỷ lệ hồ sơ phải thu thập lại do sai phạm vi hoặc thiếu metadata |

Một chỉ số cao không tự chứng minh chất lượng tốt. Ví dụ, tỷ lệ cung cấp đúng hạn cao nhưng bằng chứng không liên quan vẫn không hỗ trợ kết luận. Nên kết hợp chỉ số định lượng với rà soát chất lượng mẫu.

## 20. Những sai lầm thường gặp

- **Đồng nhất nhiều tài liệu với bằng chứng đủ:** số lượng lớn nhưng không chứng minh mục tiêu. Cần liên kết từng tài liệu với câu hỏi kiểm tra.
- **Chỉ dùng policy:** policy chứng minh yêu cầu được ban hành, không chứng minh thực hiện. Cần hồ sơ vận hành.
- **Chỉ dùng ảnh chụp màn hình:** thiếu nguồn, phạm vi và lịch sử. Cần bản ghi gốc hoặc dữ liệu xuất có thể truy vết.
- **Không xác minh quần thể:** mẫu được chọn từ danh sách thiếu. Cần đối chiếu tổng số và tiêu chí lọc.
- **Dùng bằng chứng sai kỳ:** trạng thái hiện tại được dùng để kết luận cho quá khứ. Cần lịch sử và timestamp phù hợp.
- **Không đánh giá độ tin cậy nguồn:** dữ liệu tự lập hoặc không rõ quyền sửa được coi là đáng tin. Cần kiểm tra nguồn gốc và kiểm soát thay đổi.
- **Nhầm thiết kế với vận hành:** tài liệu quy trình được coi là bằng chứng kiểm soát hoạt động. Cần bằng chứng thực hiện trong kỳ.
- **Phỏng vấn là bằng chứng duy nhất:** lời xác nhận không được đối chiếu. Cần tài liệu, log, quan sát hoặc kiểm tra giao dịch.
- **Không ghi phương pháp lấy mẫu:** người khác không thể tái lập. Cần lưu quần thể, cách chọn và giới hạn.
- **Bỏ qua bằng chứng trái chiều:** kết luận bị thiên lệch xác nhận. Cần điều tra và ghi cách xử lý mâu thuẫn.
- **Không bảo vệ dữ liệu:** bằng chứng chứa thông tin nhạy cảm được chia sẻ rộng. Cần tối thiểu hóa và phân quyền.
- **Không quản lý phiên bản và thời hạn:** bằng chứng cũ hoặc bị thay đổi vẫn được sử dụng. Cần metadata, lịch sử và trigger rà soát.
- **Coi hash là chứng minh nội dung đúng:** hash chỉ hỗ trợ phát hiện thay đổi sau thời điểm tạo. Cần kiểm tra nguồn và tính chính xác riêng.
- **Không nêu giới hạn kết luận:** thiếu bằng chứng được diễn giải thành kiểm soát đạt. Cần mô tả chính xác phạm vi chưa xác minh.

## 21. Câu hỏi kiểm tra trước khi chấp nhận bằng chứng

Trước khi dùng bằng chứng để kết luận về kiểm soát, người rà soát có thể kiểm tra:

1. Bằng chứng có liên quan trực tiếp đến mục tiêu và câu hỏi kiểm tra không?
2. Nguồn tạo, người cung cấp và người thu thập có được xác định không?
3. Bằng chứng có bao phủ đúng hệ thống, môi trường, quần thể và kỳ không?
4. Tổng số, bộ lọc, truy vấn và bản ghi bị loại có được giải thích không?
5. Dữ liệu có chính xác, cập nhật và nhất quán với nguồn khác không?
6. Có thể xác minh tính xác thực, toàn vẹn và lịch sử thay đổi không?
7. Bằng chứng có chứng minh đúng thiết kế, triển khai hay vận hành cần kiểm tra không?
8. Phương pháp lấy mẫu có phù hợp và có thể tái lập không?
9. Ngoại lệ và bằng chứng mâu thuẫn đã được điều tra chưa?
10. Bằng chứng có được bảo vệ và chia sẻ đúng quyền không?
11. Người khác có thể lần từ kết luận về hồ sơ gốc không?
12. Các giới hạn và mức độ không chắc chắn đã được nêu chưa?

Nếu bằng chứng không đáp ứng một thuộc tính quan trọng, cần yêu cầu bổ sung, tìm nguồn thay thế hoặc giới hạn kết luận. Không nên chấp nhận chỉ vì tài liệu đã được gửi đúng hạn.

## Kết luận

Bằng chứng kiểm soát chỉ hỗ trợ kết luận đáng tin cậy khi vừa đủ về phạm vi và số lượng, vừa phù hợp về tính liên quan, độ tin cậy, chính xác, kịp thời, xác thực và toàn vẹn. Tổ chức cần bắt đầu từ mục tiêu kiểm soát, xác định nguồn và quần thể, thu thập có metadata, kiểm tra chất lượng, xử lý ngoại lệ, bảo vệ dữ liệu và lưu trữ có thể truy vết. Khi bằng chứng được quản lý theo quy trình nhất quán, doanh nghiệp có thể đánh giá đúng hiệu lực kiểm soát, xác định rủi ro còn lại và giải trình quyết định dựa trên căn cứ có thể kiểm tra.
