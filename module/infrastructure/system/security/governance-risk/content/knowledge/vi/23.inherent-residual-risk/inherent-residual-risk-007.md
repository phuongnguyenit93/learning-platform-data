# Rà soát rủi ro còn lại (Residual Risk Review)

Sau khi tổ chức triển khai các biện pháp kiểm soát, rủi ro không tự động biến mất. Một số biện pháp có thể chưa bao phủ hết tài sản, chưa vận hành ổn định hoặc không xử lý được mọi đường dẫn đến sự cố. Môi trường công nghệ, cách thức tấn công, nhà cung cấp và mục tiêu kinh doanh cũng tiếp tục thay đổi. Vì vậy, tổ chức cần thường xuyên xem xét liệu mức rủi ro còn lại có còn chính xác, có nằm trong giới hạn chấp nhận và có cần hành động mới hay không.

**Rà soát rủi ro còn lại (residual risk review)** là hoạt động xem xét lại mức rủi ro vẫn tồn tại sau khi tính đến các kiểm soát đã được triển khai và có hiệu lực. Hoạt động này xác minh các giả định trước đây, đánh giá thay đổi về tài sản, mối đe dọa, điểm yếu và kiểm soát, xem xét mức rủi ro so với khẩu vị và ngưỡng chấp nhận, rồi xác định quyết định tiếp theo.

Trong module **SECURITY_GOVERNANCE_RISK**, rà soát residual risk kết nối đánh giá rủi ro, hiệu lực kiểm soát, quyết định chấp nhận, xử lý và chuyển cấp. Kết quả cần cho biết rủi ro nào còn tồn tại, ai sở hữu, căn cứ đánh giá là gì, ai có thẩm quyền quyết định và điều kiện nào sẽ kích hoạt lần xem xét tiếp theo. Việc rà soát phải dựa trên bằng chứng và có thể truy vết để hỗ trợ quản trị, kiểm toán và giải trình.

## 1. Rủi ro còn lại là gì?

**Rủi ro còn lại (residual risk)** là phần rủi ro vẫn tồn tại sau khi đã tính đến các biện pháp kiểm soát và xử lý thực sự được áp dụng. Kiểm soát có thể làm giảm khả năng xảy ra, giảm tác động hoặc cả hai, nhưng thường không loại bỏ hoàn toàn sự không chắc chắn.

Ví dụ, một tổ chức triển khai MFA, quản lý tài khoản đặc quyền và giám sát truy cập để bảo vệ hệ thống dữ liệu khách hàng. Những biện pháp này có thể giảm khả năng tài khoản bị chiếm hoặc rút ngắn thời gian phát hiện. Tuy nhiên, vẫn có thể tồn tại rủi ro từ tài khoản dịch vụ chưa được bao phủ, lạm dụng quyền hợp lệ, lỗi phân quyền ứng dụng hoặc nhà cung cấp bị xâm nhập. Phần rủi ro còn lại sau khi xét đến các kiểm soát đang hoạt động cần được đánh giá và quản lý.

Rủi ro còn lại không đồng nghĩa với rủi ro đã được chấp nhận. Đây là mức rủi ro được đánh giá; việc chấp nhận là một quyết định quản trị của người có thẩm quyền. Một rủi ro còn lại có thể:

- Nằm trong khẩu vị và được duy trì với hoạt động giám sát phù hợp.
- Vượt ngưỡng chấp nhận và cần xử lý thêm.
- Được chấp nhận có điều kiện trong thời hạn xác định.
- Được chuyển cấp vì vượt thẩm quyền hoặc cần quyết định ở cấp cao hơn.
- Chưa thể kết luận do thiếu bằng chứng và cần đánh giá bổ sung.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Câu hỏi chính |
|---|---|---|
| Rủi ro vốn có (inherent risk) | Mức rủi ro trước khi tính đến tác động giảm thiểu của các kiểm soát | Nếu chưa xét các kiểm soát, kịch bản có thể gây rủi ro đến mức nào? |
| Rủi ro hiện tại (current risk) | Mức rủi ro trong điều kiện đang vận hành, có xét đến các kiểm soát thực tế | Với các kiểm soát hiện đang hoạt động, rủi ro ở mức nào? |
| Rủi ro còn lại (residual risk) | Phần rủi ro còn tồn tại sau khi tính đến các kiểm soát đã triển khai hoặc xử lý | Sau các biện pháp hiện có, rủi ro nào vẫn còn? |
| Rủi ro mục tiêu (target residual risk) | Mức rủi ro dự kiến sau khi hoàn thành các biện pháp đã lên kế hoạch | Nếu kế hoạch được triển khai hiệu quả, rủi ro dự kiến còn ở mức nào? |
| Chấp nhận rủi ro (risk acceptance) | Quyết định có thẩm quyền giữ lại rủi ro trong điều kiện và thời hạn xác định | Ai quyết định giữ lại mức rủi ro này và dựa trên căn cứ nào? |

Một số tổ chức dùng “current risk” và “residual risk” gần như đồng nghĩa. Điều quan trọng là phương pháp nội bộ phải định nghĩa nhất quán, ghi rõ thời điểm đánh giá và chỉ tính những kiểm soát đã thực sự được triển khai, có bằng chứng phù hợp. Kiểm soát mới được đề xuất hoặc đang triển khai chưa thể được tính như thể đã làm giảm rủi ro hiện tại.

## 2. Vì sao phải rà soát residual risk?

Đánh giá rủi ro tại một thời điểm chỉ phản ánh thông tin và giả định ở thời điểm đó. Khi điều kiện thay đổi, kết luận cũ có thể không còn phù hợp. Rà soát residual risk giúp tổ chức:

- Xác nhận các kiểm soát vẫn hoạt động và tiếp tục bao phủ đúng tài sản, người dùng, dữ liệu và môi trường.
- Phát hiện rủi ro tăng do thay đổi công nghệ, quyền truy cập, nhà cung cấp hoặc môi trường đe dọa.
- Kiểm tra liệu các hành động xử lý đã tạo ra mức giảm rủi ro dự kiến hay chưa.
- Xác định những giả định không còn đúng và các rủi ro mới phát sinh.
- Bảo đảm quyết định chấp nhận rủi ro vẫn nằm trong thẩm quyền và còn hiệu lực.
- Nhận diện rủi ro vượt khẩu vị để chuyển cấp hoặc ưu tiên nguồn lực.
- Cung cấp bằng chứng về trách nhiệm quản lý và quá trình ra quyết định.
- Hỗ trợ lãnh đạo nhìn thấy rủi ro tập trung và các phụ thuộc chung giữa nhiều hệ thống.

Nếu không rà soát, tổ chức có thể tiếp tục dựa vào một kiểm soát đã bị vô hiệu hóa, một ngoại lệ hết hạn hoặc một giả định về nhà cung cấp không còn đúng. Điều này tạo ra khoảng cách giữa rủi ro được báo cáo và rủi ro thực tế.

## 3. Khi nào cần rà soát?

Rà soát residual risk cần kết hợp lịch định kỳ với các sự kiện kích hoạt. Chỉ rà soát theo lịch có thể bỏ lỡ thay đổi quan trọng xảy ra ngay sau kỳ đánh giá; chỉ rà soát khi có sự cố có thể khiến tổ chức phản ứng quá muộn.

### Rà soát định kỳ

Tần suất cần dựa trên mức độ quan trọng của tài sản, mức rủi ro, tốc độ thay đổi và yêu cầu pháp lý hoặc hợp đồng. Ví dụ tham khảo:

| Mức rủi ro hoặc đặc điểm | Tần suất xem xét gợi ý |
|---|---|
| Rủi ro nghiêm trọng hoặc vượt ngưỡng | Theo dõi liên tục hoặc hàng tháng; xem xét chính thức theo chu kỳ ngắn do cấp có thẩm quyền quy định |
| Rủi ro cao | Hàng quý hoặc khi có thay đổi trọng yếu |
| Rủi ro trung bình | Sáu tháng một lần hoặc theo chu kỳ quản trị đã phê duyệt |
| Rủi ro thấp, ít thay đổi | Hàng năm hoặc khi có sự kiện kích hoạt |

Đây là tần suất minh họa, không phải chuẩn bắt buộc cho mọi tổ chức. Tổ chức cần định nghĩa thời hạn cụ thể, người thực hiện và cơ chế nhắc hoặc chuyển cấp khi quá hạn. Tài sản trọng yếu có thể cần tần suất cao hơn ngay cả khi điểm rủi ro hiện tại không cao.

### Rà soát theo sự kiện kích hoạt

Rà soát ngoài chu kỳ cần được thực hiện khi có thay đổi có thể làm thay đổi khả năng, tác động hoặc hiệu lực kiểm soát. Các sự kiện phổ biến gồm:

- Hệ thống, ứng dụng, quy trình hoặc dịch vụ mới được triển khai.
- Thay đổi kiến trúc, tích hợp API, vùng mạng, nền tảng đám mây hoặc luồng dữ liệu.
- Thu thập loại dữ liệu mới hoặc tăng độ nhạy cảm, số lượng hay phạm vi dữ liệu.
- Thay đổi quyền quản trị, mô hình truy cập hoặc nhà cung cấp có quyền kết nối.
- Phát hiện lỗ hổng nghiêm trọng, phương thức tấn công mới hoặc thông tin đe dọa có liên quan.
- Xảy ra sự cố, dấu hiệu xâm nhập, thất bại kiểm soát hoặc tình huống suýt gây sự cố.
- Kiểm soát bị vô hiệu hóa, thay đổi cấu hình hoặc không được thực hiện đúng kỳ.
- Hành động khắc phục quá hạn hoặc không đạt tiêu chí hoàn thành.
- Ngoại lệ hoặc quyết định chấp nhận rủi ro sắp hết hạn hay không còn đáp ứng điều kiện.
- Nhà cung cấp thay đổi dịch vụ, gặp sự cố, chuyển dữ liệu hoặc thay đổi điều khoản hợp đồng.
- Thay đổi pháp luật, hợp đồng, khẩu vị rủi ro hoặc mục tiêu kinh doanh.
- Kết quả kiểm toán, kiểm thử, diễn tập hoặc đánh giá độc lập cho thấy rủi ro cao hơn nhận định trước.

Không cần chờ đến kỳ rà soát tiếp theo nếu sự kiện có khả năng làm rủi ro vượt ngưỡng hoặc ảnh hưởng đến dịch vụ thiết yếu, dữ liệu nhạy cảm hay nghĩa vụ bắt buộc.

## 4. Phạm vi và đầu vào của một lần rà soát

Trước khi bắt đầu, người phụ trách cần xác định phạm vi và câu hỏi mà lần rà soát phải trả lời. Một đợt rà soát có thể tập trung vào một rủi ro, một hệ thống, một nhóm tài sản, một nhà cung cấp hoặc toàn bộ danh mục rủi ro của một đơn vị.

Phạm vi nên nêu:

- Mã rủi ro và phát biểu kịch bản cần xem xét.
- Mục tiêu, tài sản, dịch vụ và đơn vị có liên quan.
- Kiểm soát đã được tính đến trong lần đánh giá trước.
- Khoảng thời gian và thời điểm chốt dữ liệu.
- Những thay đổi kể từ lần rà soát trước.
- Các phụ thuộc, nhà cung cấp và bên liên quan cần tham vấn.
- Nội dung loại trừ và lý do loại trừ.

### Hồ sơ đầu vào

Người rà soát có thể cần thu thập:

- Risk register và kết quả đánh giá rủi ro gần nhất.
- Hồ sơ rủi ro vốn có, rủi ro hiện tại và rủi ro mục tiêu.
- Quyết định chấp nhận rủi ro, ngoại lệ và thời hạn có liên quan.
- Kế hoạch xử lý, trạng thái hành động và bằng chứng hoàn thành.
- Danh mục tài sản, phân loại dữ liệu, sơ đồ kiến trúc và phụ thuộc.
- Danh mục kiểm soát, chủ sở hữu và kết quả đánh giá hiệu lực.
- Nhật ký, cảnh báo, sự cố, kết quả kiểm thử và báo cáo vận hành.
- Thông tin lỗ hổng, môi trường đe dọa và thay đổi từ nhà cung cấp.
- Yêu cầu pháp lý, hợp đồng, chính sách và tiêu chí rủi ro đang áp dụng.

Không nên chỉ sao chép điểm đánh giá cũ vào hồ sơ mới. Cần xác minh dữ liệu và bằng chứng cập nhật, đồng thời ghi rõ nguồn, thời điểm và giới hạn của thông tin.

## 5. Các câu hỏi trọng tâm khi rà soát residual risk

Một lần rà soát cần xem xét cả kịch bản rủi ro và các biện pháp được dùng để giảm rủi ro. Có thể tổ chức câu hỏi theo sáu nhóm.

### Kịch bản và bối cảnh có còn đúng?

- Tài sản, quy trình, dữ liệu và mục tiêu có thay đổi không?
- Sự kiện rủi ro còn được mô tả đúng với cách hệ thống vận hành không?
- Có nguồn đe dọa, điểm yếu hoặc đường tấn công mới không?
- Phạm vi ảnh hưởng, số người dùng hoặc mức độ nhạy cảm có tăng không?
- Có phụ thuộc mới hoặc điểm lỗi tập trung chưa được tính đến không?

### Kiểm soát có còn tồn tại và phù hợp?

- Kiểm soát có được duy trì, cấu hình đúng và bao phủ đủ phạm vi không?
- Thiết kế có còn xử lý đúng nguyên nhân hoặc bước sự kiện cần ngăn không?
- Có kiểm soát nào bị thay đổi, vô hiệu hóa hoặc phụ thuộc vào thành phần đã suy giảm không?
- Kiểm soát bù trừ còn hoạt động và còn đủ căn cứ không?

### Kiểm soát có vận hành hiệu quả?

- Các hoạt động được thực hiện đúng tần suất, thời hạn và người chịu trách nhiệm không?
- Bằng chứng có đầy đủ, chính xác và phản ánh đúng kỳ không?
- Sai lệch có được phát hiện, khắc phục và xác minh không?
- Có trường hợp kiểm soát bị vượt qua hoặc không ngăn được sự kiện không?

### Rủi ro còn lại có thay đổi?

- Khả năng xảy ra và tác động hiện tại có khác lần trước không?
- Mức rủi ro có phản ánh đúng hiệu lực kiểm soát và các giả định không?
- Có rủi ro mới, rủi ro tích lũy hoặc phụ thuộc chung cần đánh giá không?
- Mức bất định có tăng do thiếu dữ liệu hoặc môi trường thay đổi không?

### Quyết định quản trị còn hiệu lực?

- Rủi ro còn lại có nằm trong khẩu vị và ngưỡng chấp nhận không?
- Người chấp nhận có đúng thẩm quyền và quyết định còn trong thời hạn không?
- Các điều kiện, giới hạn và biện pháp bù trừ đã được duy trì không?
- Có cần chuyển cấp, bổ sung nguồn lực hoặc thay đổi phương án xử lý không?

### Có cần thay đổi lịch theo dõi?

- Có cần tăng tần suất rà soát hoặc giám sát không?
- Sự kiện nào sẽ kích hoạt đánh giá lại tiếp theo?
- Ai chịu trách nhiệm theo dõi và thời hạn hoàn thành là khi nào?

## 6. Xác minh kiểm soát trước khi kết luận residual risk

Rà soát residual risk cần phân biệt kiểm soát đã thực sự hoạt động với kiểm soát chỉ được mô tả trong tài liệu hoặc đang nằm trong kế hoạch. Nếu một biện pháp chưa triển khai, chưa có bằng chứng hoặc không bao phủ tài sản, không nên ghi nhận mức giảm rủi ro như thể biện pháp đó đã có hiệu lực.

### Ba khía cạnh xác minh

| Khía cạnh | Nội dung cần xác minh | Ví dụ |
|---|---|---|
| Thiết kế (design) | Kiểm soát có xử lý đúng nguyên nhân, sự kiện hoặc hậu quả không? | MFA có bảo vệ đúng loại tài khoản và phương thức truy cập trong kịch bản không? |
| Triển khai (implementation) | Kiểm soát đã áp dụng trên tài sản và phạm vi cần thiết chưa? | Tất cả tài khoản quản trị và tài khoản nhà cung cấp có nằm trong phạm vi không? |
| Vận hành (operating effectiveness) | Kiểm soát có được thực hiện nhất quán và có bằng chứng trong kỳ không? | Quyền có được rà soát đúng kỳ và quyền không phù hợp có được thu hồi không? |

Một kiểm soát có thiết kế phù hợp nhưng chỉ bao phủ một phần hệ thống sẽ không giảm rủi ro cho toàn bộ phạm vi. Một kiểm soát được triển khai rộng nhưng vận hành không đều cũng không thể được xem là có hiệu lực đầy đủ.

### Bằng chứng cần xem xét

Tùy kịch bản, bằng chứng có thể gồm:

- Cấu hình hiện hành, danh sách tài sản và báo cáo độ bao phủ.
- Nhật ký truy cập, thay đổi, cảnh báo và sử dụng quyền đặc quyền.
- Hồ sơ phê duyệt, rà soát, thu hồi và xử lý ngoại lệ.
- Kết quả quét lỗ hổng, kiểm thử xâm nhập và đánh giá cấu hình.
- Báo cáo sao lưu, kết quả khôi phục thử và thời gian phục hồi thực tế.
- Kết quả diễn tập, kiểm thử ứng phó và xử lý sự cố.
- Hồ sơ nhà cung cấp, điều khoản hợp đồng và bằng chứng giám sát.
- Biên bản kiểm tra, xác nhận của chủ sở hữu và kết quả đánh giá độc lập.

Độ tin cậy của bằng chứng cần được đánh giá theo nguồn gốc, thời điểm, tính đầy đủ, phạm vi và khả năng bị sửa đổi. Một ảnh chụp cấu hình chỉ cho thấy trạng thái tại thời điểm chụp; nó không tự chứng minh kiểm soát hoạt động liên tục trong cả kỳ.

### Xử lý trường hợp thiếu bằng chứng

Nếu không thể xác minh một kiểm soát trọng yếu, cần ghi rõ “chưa đủ bằng chứng”, xác định thông tin còn thiếu và người chịu trách nhiệm bổ sung. Không nên tự động giả định kiểm soát hoạt động tốt. Tùy mức rủi ro, tổ chức có thể tạm thời giữ nguyên hoặc nâng mức đánh giá, áp dụng biện pháp bù trừ, tăng giám sát hoặc chuyển cấp để quyết định.

## 7. Đánh giá lại khả năng xảy ra và tác động

Sau khi xác minh bối cảnh và kiểm soát, cần đánh giá lại hai thành phần chính của rủi ro. Không nên giữ nguyên điểm cũ chỉ vì chưa có sự cố xảy ra.

### Khả năng xảy ra

Khả năng xảy ra cần xem xét mức phơi nhiễm, hoạt động và năng lực của tác nhân, điểm yếu, đường sự kiện, kiểm soát phòng ngừa và bằng chứng vận hành. Các thay đổi có thể làm likelihood tăng gồm:

- Tài sản được mở ra Internet hoặc thêm kết nối mới.
- Xuất hiện lỗ hổng có thể khai thác trong thành phần đang sử dụng.
- Quyền truy cập mở rộng hoặc tài khoản đặc quyền không được rà soát.
- Kiểm soát phòng ngừa bị vô hiệu hóa hoặc có nhiều ngoại lệ.
- Nhà cung cấp hoặc dịch vụ phụ thuộc có dấu hiệu suy giảm an toàn.
- Phương thức tấn công mới làm giảm hiệu quả của kiểm soát hiện tại.

Likelihood có thể giảm nếu tổ chức chứng minh đã loại bỏ đường tấn công, cải thiện kiểm soát, mở rộng độ bao phủ và xác minh hiệu lực trong kỳ. Không có sự cố trong một khoảng thời gian ngắn không đủ để kết luận khả năng xảy ra đã giảm.

### Tác động

Tác động cần được đánh giá lại khi giá trị tài sản, số lượng dữ liệu, số khách hàng, phạm vi dịch vụ, nghĩa vụ hoặc mục tiêu kinh doanh thay đổi. Một hệ thống có thể không thay đổi kỹ thuật nhưng tác động của sự cố tăng lên vì nó bắt đầu xử lý dữ liệu nhạy cảm hơn hoặc trở thành thành phần trọng yếu của quy trình.

Các khía cạnh cần xem xét gồm:

- Tác động vận hành và thời gian gián đoạn.
- Tổn thất tài chính trực tiếp và gián tiếp.
- Ảnh hưởng đến khách hàng, nhân viên và đối tác.
- Nghĩa vụ pháp lý, quyền riêng tư và hợp đồng.
- Uy tín, niềm tin và mục tiêu chiến lược.
- An toàn con người hoặc môi trường nếu hệ thống số liên quan đến hoạt động vật lý.

### Mức độ bất định

Nếu dữ liệu mới làm tăng hoặc giảm độ tin cậy của đánh giá, cần ghi nhận điều đó. Thiếu dữ liệu không đồng nghĩa với rủi ro thấp. Có thể cần dùng khoảng ước tính, nhiều kịch bản hoặc đánh giá định tính cho đến khi có đủ bằng chứng.

## 8. Phương pháp rà soát residual risk

Tổ chức có thể dùng phương pháp định tính, bán định lượng hoặc định lượng, miễn là tiêu chí nhất quán và phù hợp với dữ liệu.

| Phương pháp | Cách dùng trong rà soát | Lưu ý |
|---|---|---|
| Định tính | So sánh mức khả năng và tác động theo thang mô tả | Cần định nghĩa mức và ghi căn cứ, không chỉ chọn nhãn |
| Bán định lượng | Dùng điểm hoặc ma trận để so sánh trước và sau kiểm soát | Không nên coi tích điểm là xác suất chính xác |
| Định lượng | Cập nhật mô hình tần suất, tổn thất, phân phối hoặc xác suất vượt ngưỡng | Cần dữ liệu, giả định, kiểm định và quản trị mô hình |
| Theo kịch bản | So sánh các điều kiện cơ sở, bất lợi và sau xử lý | Cần nêu rõ khác biệt giữa các giả định |

### So sánh trước và sau kiểm soát

Một bảng theo dõi có thể ghi:

| Thành phần | Trước kiểm soát | Hiện tại sau kiểm soát |
|---|---|---|
| Kịch bản | Mô tả sự kiện và hậu quả | Xác nhận kịch bản có còn phù hợp không |
| Khả năng | Ước tính theo điều kiện chưa xét kiểm soát | Đánh giá theo phơi nhiễm và kiểm soát thực tế |
| Tác động | Hậu quả tiềm tàng theo tài sản và mục tiêu | Đánh giá lại khi phạm vi hoặc giá trị thay đổi |
| Kiểm soát | Chưa tính tác động kiểm soát | Chỉ tính kiểm soát đã triển khai và có căn cứ |
| Mức rủi ro | Inherent risk | Current/residual risk |

Không nên lấy điểm rủi ro vốn có trừ một tỷ lệ tùy ý để tạo residual risk. Nếu dùng ma trận, cần chấm lại khả năng và tác động theo tiêu chí đã định nghĩa, nêu kiểm soát nào làm thay đổi thành phần nào và giải thích căn cứ.

### Rủi ro mục tiêu và rủi ro thực tế

Nếu kế hoạch xử lý chưa hoàn thành, cần phân biệt:

- **Residual risk hiện tại:** dựa trên kiểm soát đang thực sự hoạt động.
- **Target residual risk:** mức dự kiến sau khi hoàn thành kế hoạch.

Ví dụ, tổ chức dự kiến triển khai PAM trong quý tới. Trước khi PAM được triển khai và kiểm chứng, không được dùng mức rủi ro mục tiêu làm mức residual risk hiện tại. Hồ sơ cần ghi riêng hành động đang thực hiện, thời hạn và mức rủi ro dự kiến.

## 9. So sánh residual risk với khẩu vị và ngưỡng chấp nhận

Kết quả rà soát cần được so sánh với khẩu vị rủi ro và ngưỡng đã được phê duyệt. Khẩu vị mô tả loại và mức rủi ro tổ chức sẵn sàng theo đuổi hoặc giữ lại để đạt mục tiêu; ngưỡng chấp nhận quy định giới hạn cụ thể cho quyết định và chuyển cấp.

Có thể phân loại kết quả theo hướng sau:

| Kết quả | Ý nghĩa | Hành động quản trị |
|---|---|---|
| Trong ngưỡng | Residual risk nằm trong giới hạn đã phê duyệt và điều kiện kiểm soát được duy trì | Tiếp tục giám sát, ghi nhận quyết định và lịch rà soát |
| Gần ngưỡng | Rủi ro còn trong giới hạn nhưng có xu hướng tăng hoặc biên an toàn nhỏ | Tăng giám sát, xác định chỉ báo cảnh báo và chuẩn bị phương án xử lý |
| Vượt ngưỡng | Residual risk cao hơn mức cho phép | Lập kế hoạch xử lý, chuyển cấp và xin quyết định đúng thẩm quyền |
| Không thể xác định | Thiếu bằng chứng hoặc dữ liệu không đủ tin cậy | Bổ sung đánh giá, áp dụng biện pháp thận trọng và xác định thời hạn |
| Có nghĩa vụ bắt buộc chưa đáp ứng | Một số yêu cầu pháp lý, hợp đồng hoặc chính sách không được đáp ứng | Chuyển cấp theo quy trình tuân thủ và xử lý theo yêu cầu áp dụng |

Không nên dùng một điểm tổng để che khuất tác động nghiêm trọng hoặc nghĩa vụ bắt buộc. Một rủi ro có xác suất thấp nhưng có thể gây hậu quả không thể chấp nhận vẫn có thể cần chuyển cấp. Quyết định cần xem xét cả mức độ, tính chất, thời hạn và bối cảnh.

## 10. Các lựa chọn sau khi rà soát

Rà soát không chỉ kết thúc bằng việc cập nhật điểm. Kết quả phải dẫn đến quyết định phù hợp.

### Duy trì kiểm soát và chấp nhận residual risk

Nếu rủi ro nằm trong ngưỡng, người có thẩm quyền có thể quyết định duy trì các kiểm soát và chấp nhận mức còn lại. Hồ sơ cần ghi mức rủi ro, căn cứ, người phê duyệt, thời hạn hoặc kỳ xem xét, điều kiện giám sát và sự kiện làm quyết định mất hiệu lực.

### Bổ sung hoặc cải thiện kiểm soát

Nếu rủi ro vượt ngưỡng, tổ chức có thể tăng độ bao phủ, cải thiện thiết kế, tăng tần suất, tự động hóa, bổ sung lớp bảo vệ hoặc nâng năng lực phát hiện và ứng phó. Kế hoạch cần xác định chủ sở hữu, nguồn lực, thời hạn và bằng chứng hoàn thành.

### Tránh hoặc thay đổi hoạt động

Nếu không thể giảm rủi ro đến mức phù hợp, tổ chức có thể dừng, thu hẹp hoặc thay đổi hoạt động tạo ra rủi ro. Ví dụ, ngừng một giao diện quản trị công khai hoặc không tiếp tục xử lý một loại dữ liệu nếu không đáp ứng được yêu cầu bảo vệ.

### Chia sẻ hoặc chuyển giao một phần rủi ro

Hợp đồng, bảo hiểm hoặc thỏa thuận với nhà cung cấp có thể phân bổ một phần trách nhiệm hoặc tổn thất. Tuy nhiên, chuyển giao không tự loại bỏ trách nhiệm của tổ chức đối với dữ liệu, khách hàng hoặc nghĩa vụ pháp lý của mình. Rủi ro phụ thuộc nhà cung cấp cũng cần được đánh giá.

### Chuyển cấp

Nếu mức rủi ro vượt thẩm quyền, có tác động liên đơn vị hoặc cần quyết định ngân sách, ưu tiên hay chấp nhận ngoại lệ, chủ sở hữu rủi ro cần chuyển cấp. Việc chuyển cấp phải nêu quyết định cần có, thời hạn và tác động nếu không có quyết định.

## 11. Quyết định chấp nhận residual risk

Chấp nhận rủi ro là một quyết định có trách nhiệm, không phải thao tác đổi trạng thái trong công cụ. Người phê duyệt cần hiểu mức rủi ro còn lại, các lựa chọn xử lý, hậu quả có thể xảy ra và giới hạn của bằng chứng.

### Nội dung cần có trong hồ sơ chấp nhận

- Mã rủi ro và phát biểu kịch bản.
- Tài sản, dịch vụ, dữ liệu và mục tiêu có thể bị ảnh hưởng.
- Mức residual risk và phương pháp đánh giá.
- Kiểm soát đang hoạt động, giới hạn và bằng chứng.
- Lý do chấp nhận thay vì xử lý thêm hoặc tránh rủi ro.
- Các lựa chọn đã xem xét và tác động của từng lựa chọn.
- Chủ sở hữu rủi ro và người phê duyệt theo thẩm quyền.
- Thời hạn chấp nhận, ngày rà soát lại và điều kiện hết hiệu lực.
- Chỉ báo cảnh báo, biện pháp bù trừ và kế hoạch dự phòng.

### Thẩm quyền chấp nhận

Thẩm quyền cần được quy định theo mức rủi ro, loại tài sản, tác động và khẩu vị. Chủ sở hữu rủi ro có thể đề xuất và theo dõi; lãnh đạo hoặc cấp quản trị được phân quyền quyết định theo giới hạn đã phê duyệt. Bộ phận an toàn thông tin và quản trị rủi ro tư vấn, thách thức giả định và giám sát. Họ không mặc nhiên có quyền chấp nhận thay người sở hữu rủi ro.

Kiểm toán nội bộ đánh giá độc lập quy trình và bằng chứng; không nên nhận vai trò phê duyệt hoặc quản lý rủi ro mà sau đó phải kiểm toán.

### Chấp nhận có thời hạn

Rủi ro có thể được chấp nhận trong thời gian giới hạn khi biện pháp dài hạn cần thời gian triển khai hoặc có lý do vận hành rõ ràng. Khi đó, cần ghi ngày hết hạn, điều kiện duy trì, biện pháp bù trừ và người chịu trách nhiệm. Hết hạn mà chưa có quyết định mới thì phải chuyển cấp hoặc xử lý theo quy tắc đã phê duyệt; không nên tự động gia hạn.

Quyết định chấp nhận không làm thay đổi bản chất hoặc mức độ rủi ro. Nó chỉ xác nhận tổ chức, thông qua người có thẩm quyền, quyết định giữ lại rủi ro trong các điều kiện đã nêu.

## 12. Trách nhiệm trong quá trình rà soát

Rà soát residual risk cần sự phối hợp của người hiểu tài sản, người vận hành kiểm soát, chủ sở hữu rủi ro và người có quyền quyết định.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu rủi ro | Khởi xướng hoặc phối hợp rà soát, xác nhận kịch bản, đánh giá residual risk và đề xuất quyết định |
| Chủ sở hữu tài sản/dịch vụ | Xác nhận giá trị, phạm vi, thay đổi và tác động đến hoạt động |
| Chủ sở hữu kiểm soát | Cung cấp bằng chứng, xác nhận thiết kế/triển khai/vận hành và báo cáo sai lệch |
| Đơn vị vận hành | Cung cấp dữ liệu kỹ thuật, nhật ký, sự cố và trạng thái xử lý |
| Bộ phận an toàn thông tin | Hỗ trợ đánh giá đe dọa, điểm yếu, kiểm soát và biện pháp kỹ thuật |
| Chức năng quản trị rủi ro | Duy trì phương pháp, kiểm tra tính nhất quán, theo dõi ngưỡng và tổng hợp báo cáo |
| Pháp lý/tuân thủ/quyền riêng tư | Đánh giá nghĩa vụ và tác động pháp lý, hợp đồng, quyền riêng tư |
| Lãnh đạo có thẩm quyền | Phê duyệt phương án, nguồn lực và quyết định chấp nhận trong phạm vi được giao |
| Kiểm toán nội bộ | Đánh giá độc lập chất lượng quy trình, hồ sơ và việc thực hiện quyết định |

Trong mô hình ba tuyến, tuyến một quản lý rủi ro trong hoạt động và duy trì kiểm soát; tuyến hai hỗ trợ, giám sát và thách thức cách quản lý rủi ro; tuyến ba cung cấp đảm bảo độc lập. Cách phân công cụ thể có thể khác nhau, nhưng cần tránh để chức năng giám sát hoặc kiểm toán trở thành người sở hữu rủi ro thay đơn vị kinh doanh.

## 13. Quy trình rà soát residual risk

Một quy trình có thể được thực hiện theo các bước sau:

### Bước 1: Khởi tạo và xác định phạm vi

Xác định lý do rà soát là định kỳ hay do sự kiện kích hoạt. Chọn mã rủi ro, tài sản, kịch bản, kỳ đánh giá và người tham gia. Xác định câu hỏi hoặc quyết định cần hỗ trợ.

### Bước 2: Thu thập thông tin mới

Thu thập dữ liệu về thay đổi hệ thống, tài sản, nhà cung cấp, mối đe dọa, sự cố, kiểm soát, hành động khắc phục và nghĩa vụ. So sánh với lần đánh giá trước để nhận diện thay đổi.

### Bước 3: Xác minh kiểm soát

Kiểm tra thiết kế, độ bao phủ và hiệu lực vận hành của các kiểm soát được tính đến. Phân biệt kiểm soát đã hoạt động với kiểm soát đang triển khai, dự kiến hoặc chưa đủ bằng chứng.

### Bước 4: Đánh giá lại kịch bản

Xác nhận tài sản, nguồn đe dọa, điểm yếu, sự kiện và hậu quả. Bổ sung hoặc tách kịch bản nếu xuất hiện đường sự kiện mới hoặc phạm vi tác động thay đổi đáng kể.

### Bước 5: Đánh giá likelihood và impact

Sử dụng tiêu chí hiện hành để đánh giá khả năng và tác động. Ghi rõ bằng chứng, giả định, mức bất định và lý do thay đổi so với lần trước.

### Bước 6: Xác định residual risk

Kết hợp kết quả đánh giá với hiệu lực kiểm soát thực tế. Không tính các biện pháp chưa triển khai như đã có tác dụng. Ghi nhận mức hiện tại và mức mục tiêu riêng biệt nếu còn hành động đang thực hiện.

### Bước 7: So sánh với khẩu vị và ngưỡng

Xác định rủi ro nằm trong ngưỡng, gần ngưỡng, vượt ngưỡng hay chưa thể kết luận. Kiểm tra cả nghĩa vụ bắt buộc và các điều kiện chấp nhận trước đây.

### Bước 8: Đề xuất và phê duyệt quyết định

Đề xuất duy trì, xử lý, tránh, chia sẻ hoặc chấp nhận có điều kiện. Trình đúng cấp có thẩm quyền, kèm lựa chọn, nguồn lực, thời hạn và hậu quả nếu không hành động.

### Bước 9: Cập nhật hồ sơ và giao trách nhiệm

Cập nhật risk register, quyết định, chủ sở hữu, hành động, thời hạn, bằng chứng và lịch rà soát tiếp theo. Thông báo cho các bên cần biết theo phân loại thông tin.

### Bước 10: Theo dõi và đánh giá lại

Theo dõi chỉ báo, điều kiện chấp nhận, tiến độ xử lý và sự kiện kích hoạt. Mở lại đánh giá nếu giả định không còn đúng, kiểm soát thất bại hoặc rủi ro vượt ngưỡng.

```mermaid
flowchart TD
    A[Đến kỳ hoặc có sự kiện kích hoạt] --> B[Xác định phạm vi và thu thập thông tin mới]
    B --> C[Xác minh kiểm soát và bằng chứng]
    C --> D[Đánh giá lại kịch bản, likelihood và impact]
    D --> E[Xác định residual risk hiện tại]
    E --> F{So với khẩu vị và ngưỡng}
    F -->|Trong ngưỡng| G[Đề xuất duy trì và giám sát]
    F -->|Vượt ngưỡng| H[Đề xuất xử lý hoặc chuyển cấp]
    F -->|Chưa đủ căn cứ| I[Bổ sung bằng chứng và biện pháp thận trọng]
    G --> J[Phê duyệt theo thẩm quyền]
    H --> J
    I --> J
    J --> K[Cập nhật risk register và giao hành động]
    K --> L[Theo dõi điều kiện và sự kiện kích hoạt]
    L --> A
```

## 14. Hồ sơ và bằng chứng cần duy trì

Hồ sơ rà soát cần cho phép người khác hiểu mức rủi ro thay đổi thế nào, dựa trên thông tin gì và ai đã quyết định. Một bản ghi có thể gồm:

| Trường | Nội dung |
|---|---|
| Mã rủi ro | Mã định danh trong risk register |
| Ngày và lý do rà soát | Định kỳ hay do sự kiện kích hoạt |
| Chủ sở hữu | Chủ sở hữu rủi ro, tài sản và kiểm soát liên quan |
| Kịch bản và phạm vi | Tài sản, sự kiện, hậu quả và ranh giới đánh giá |
| Thay đổi từ lần trước | Tài sản, mối đe dọa, điểm yếu, nhà cung cấp, nghĩa vụ hoặc kiểm soát |
| Kiểm soát đã xác minh | Thiết kế, triển khai, vận hành, phạm vi và bằng chứng |
| Likelihood và impact | Mức hiện tại, tiêu chí, căn cứ và giả định |
| Inherent và residual risk | Mức vốn có, mức còn lại và thời điểm đánh giá |
| So sánh khẩu vị | Trong ngưỡng, gần ngưỡng, vượt ngưỡng hoặc chưa xác định |
| Quyết định | Duy trì, xử lý, tránh, chia sẻ, chấp nhận hoặc chuyển cấp |
| Người phê duyệt | Người có thẩm quyền và ngày quyết định |
| Hành động | Người phụ trách, thời hạn, nguồn lực và tiêu chí hoàn thành |
| Điều kiện giám sát | Chỉ báo, ngưỡng cảnh báo và sự kiện kích hoạt |
| Lịch rà soát tiếp | Ngày dự kiến hoặc điều kiện cần rà soát sớm |

Bằng chứng có thể gồm báo cáo kiểm soát, cấu hình, nhật ký, kết quả kiểm thử, biên bản họp, phê duyệt, hồ sơ ngoại lệ, báo cáo sự cố và xác nhận hoàn thành. Hồ sơ cần có dấu thời gian, nguồn gốc, quyền truy cập phù hợp và lịch sử thay đổi.

Không nên chỉ lưu điểm rủi ro mới. Cần giữ được lý do thay đổi, các giả định đã thay, bằng chứng hỗ trợ và người phê duyệt để có thể so sánh qua các kỳ.

## 15. Ví dụ: rà soát residual risk của truy cập nhà cung cấp

Một doanh nghiệp cho phép nhà cung cấp hỗ trợ từ xa hệ thống quản lý khách hàng. Kịch bản rủi ro là tài khoản hỗ trợ bị chiếm hoặc bị sử dụng sai mục đích để truy cập dữ liệu khách hàng.

### Đánh giá trước đây

Tổ chức đã triển khai MFA, tài khoản riêng cho từng kỹ thuật viên, phê duyệt của chủ sở hữu hệ thống và nhật ký phiên. Rủi ro còn lại được đánh giá ở mức trung bình vì quyền truy cập vẫn có thể được sử dụng trong thời gian hỗ trợ và hoạt động xuất dữ liệu chưa được giám sát đầy đủ.

### Thay đổi kể từ lần rà soát

Nhà cung cấp thay đổi đội ngũ hỗ trợ và bổ sung một dịch vụ quản trị mới. Một số phiên hỗ trợ vẫn được cấp quyền theo nhóm chung; hồ sơ cho thấy hai tài khoản không được thu hồi đúng hạn sau khi yêu cầu kết thúc. Một cảnh báo đăng nhập bất thường đã được tạo nhưng không có bằng chứng xác nhận nhóm vận hành đã xử lý.

### Xác minh kiểm soát

Nhóm rà soát xác nhận MFA vẫn được bật cho phần lớn tài khoản, nhưng độ bao phủ chưa đầy đủ. Phê duyệt vẫn tồn tại, song quy trình kết thúc hỗ trợ chưa tự động thu hồi quyền. Nhật ký phiên được lưu nhưng cảnh báo chưa có người tiếp nhận rõ ràng. Vì vậy, thiết kế có một số khoảng trống, triển khai chưa bao phủ hết và hiệu lực vận hành chưa nhất quán.

### Đánh giá lại residual risk

Khả năng xảy ra được xem xét tăng do tài khoản không thu hồi đúng hạn và cảnh báo không được xử lý. Tác động vẫn nghiêm trọng vì hệ thống chứa dữ liệu khách hàng. Residual risk được đánh giá lại ở mức cao và vượt ngưỡng nội bộ trong ví dụ này.

### Quyết định và theo dõi

Chủ sở hữu rủi ro chuyển cấp để yêu cầu:

- Thu hồi ngay các tài khoản không còn nhu cầu và xác minh quyền của toàn bộ kỹ thuật viên.
- Cấp quyền theo từng yêu cầu, giới hạn thời gian và tự động thu hồi khi đóng phiên hỗ trợ.
- Bổ sung người tiếp nhận cảnh báo và thời hạn xử lý.
- Giới hạn khả năng xuất dữ liệu và rà soát nhật ký phiên.
- Đánh giá lại sau khi hoàn thành và xác minh bằng chứng.

Trong thời gian xử lý, cấp có thẩm quyền có thể yêu cầu biện pháp bù trừ như tạm dừng quyền truy cập không thiết yếu hoặc yêu cầu phê duyệt bổ sung cho mỗi phiên. Rủi ro chỉ được đánh giá giảm sau khi kiểm soát được triển khai và có bằng chứng hoạt động.

## 16. Ví dụ: rà soát residual risk của sao lưu và phục hồi

Một dịch vụ xử lý đơn hàng có rủi ro mất dữ liệu hoặc gián đoạn do mã độc. Tổ chức đã triển khai sao lưu hằng ngày, bản sao tách biệt và quy trình phục hồi. Lần đánh giá trước kết luận residual risk ở mức thấp đến trung bình.

Trong kỳ rà soát, báo cáo sao lưu cho thấy tác vụ hằng ngày vẫn thành công. Tuy nhiên, lần thử khôi phục gần nhất đã cách đây hơn một năm; một thay đổi kiến trúc mới khiến cơ sở dữ liệu giao dịch phụ thuộc vào một dịch vụ khóa mã hóa chưa được đưa vào quy trình phục hồi. Ngoài ra, thời gian phục hồi thực tế trong một sự cố nhỏ dài hơn mục tiêu RTO.

Những thông tin này làm thay đổi đánh giá về hiệu lực kiểm soát. Tác vụ sao lưu thành công không chứng minh toàn bộ dịch vụ có thể phục hồi. Tổ chức cần kiểm thử khôi phục từ đầu đến cuối, bổ sung dịch vụ khóa vào quy trình, xác minh tính toàn vẹn dữ liệu và cập nhật RTO/RPO nếu mục tiêu kinh doanh đã thay đổi.

Trong khi chờ xác minh, residual risk cần được đánh giá thận trọng. Kế hoạch cải thiện và mức rủi ro mục tiêu phải được ghi riêng. Sau khi thử khôi phục thành công trong phạm vi đại diện và xử lý phụ thuộc, tổ chức mới có căn cứ để xem xét điều chỉnh mức residual risk.

## 17. Chỉ số theo dõi chất lượng rà soát residual risk

Chỉ số giúp lãnh đạo đánh giá liệu tổ chức có xem xét rủi ro đúng hạn, có căn cứ và có xử lý các vấn đề vượt ngưỡng hay không.

| Chỉ số | Ý nghĩa | Lưu ý khi diễn giải |
|---|---|---|
| Tỷ lệ rủi ro trọng yếu được rà soát đúng hạn | Độ bao phủ của hoạt động rà soát | Cần xác định mẫu số và các trường hợp được miễn có phê duyệt |
| Tỷ lệ hồ sơ có bằng chứng kiểm soát cập nhật | Mức độ dựa trên bằng chứng | Cần kiểm tra chất lượng, phạm vi và thời điểm của bằng chứng |
| Số rủi ro vượt ngưỡng chưa có quyết định hoặc kế hoạch | Khoảng trống quản trị cần ưu tiên | Phân tích thời gian tồn tại và cấp chịu trách nhiệm |
| Số quyết định chấp nhận sắp hết hạn hoặc quá hạn | Rủi ro có thể đang được giữ lại mà thiếu xem xét mới | Cần cảnh báo trước hạn và chuyển cấp khi hết hạn |
| Tỷ lệ hành động xử lý được xác minh | Mức độ đóng khoảng trống bằng bằng chứng | Không chỉ dựa trên trạng thái tự báo cáo |
| Số lần đánh giá phải mở lại do thay đổi hoặc sự cố | Mức độ biến động và khả năng phản ứng | Tăng có thể phản ánh giám sát tốt hơn hoặc môi trường rủi ro xấu đi |
| Tỷ lệ rủi ro có chủ sở hữu và lịch rà soát tiếp | Mức độ rõ ràng của trách nhiệm | Kiểm tra chủ sở hữu có thực sự nhận nhiệm vụ |
| Số rủi ro lặp lại hoặc tăng mức qua nhiều kỳ | Dấu hiệu kiểm soát chưa xử lý được nguyên nhân | Cần xem xét nguyên nhân gốc và phụ thuộc chung |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, chủ sở hữu và ngưỡng hành động. Không nên dùng tỷ lệ rà soát hoàn thành làm đại diện duy nhất cho chất lượng. Một hồ sơ được cập nhật đúng hạn nhưng không có bằng chứng mới hoặc không kiểm tra quyết định chấp nhận vẫn có thể không phản ánh rủi ro thực tế.

## 18. Những sai lầm thường gặp

- **Coi residual risk là rủi ro đã được chấp nhận:** residual risk là kết quả đánh giá; acceptance là quyết định có thẩm quyền.
- **Tính cả kiểm soát chưa triển khai:** kế hoạch hoặc cam kết chưa tạo ra mức giảm rủi ro hiện tại.
- **Giữ nguyên điểm cũ vì chưa xảy ra sự cố:** không có sự cố trong thời gian ngắn không chứng minh likelihood giảm.
- **Chỉ rà soát theo lịch:** có thể bỏ lỡ lỗ hổng mới, thay đổi kiến trúc hoặc sự cố nhà cung cấp.
- **Chỉ xem xét kiểm soát kỹ thuật:** quy trình, con người, hợp đồng và phụ thuộc cũng có thể làm thay đổi rủi ro.
- **Không xác minh bằng chứng:** lời xác nhận hoặc tài liệu chính sách không đủ chứng minh kiểm soát đang vận hành.
- **Nhầm residual risk hiện tại với target residual risk:** mức dự kiến sau hành động không phải mức hiện tại.
- **Chấp nhận rủi ro vô thời hạn:** quyết định cần có người phê duyệt, điều kiện, thời hạn và sự kiện xem xét lại.
- **Không chuyển cấp khi vượt ngưỡng:** rủi ro có thể bị giữ ở cấp không đủ thẩm quyền.
- **Đóng rủi ro khi hành động mới chỉ hoàn thành trên giấy:** cần xác minh hiệu lực và đánh giá lại mức còn lại.
- **Không lưu lý do thay đổi:** thiếu căn cứ khiến người khác không thể hiểu hoặc kiểm tra kết luận.

## 19. Cách thực hiện một lần rà soát trong thực tế

Khi đến kỳ hoặc có sự kiện kích hoạt, người phụ trách có thể sử dụng trình tự sau:

1. **Chọn rủi ro và phạm vi:** xác định mã rủi ro, tài sản, kịch bản, khoảng thời gian và lý do rà soát.
2. **Thu thập thay đổi:** kiểm tra sự cố, lỗ hổng, kiến trúc, dữ liệu, nhà cung cấp, yêu cầu và mục tiêu mới.
3. **Xác minh kiểm soát:** kiểm tra thiết kế, độ bao phủ, vận hành, ngoại lệ và bằng chứng.
4. **Đánh giá lại khả năng và tác động:** dùng cùng tiêu chí đã phê duyệt, nêu rõ căn cứ và bất định.
5. **Xác định residual risk hiện tại:** chỉ tính kiểm soát thực sự hoạt động; tách riêng mức rủi ro mục tiêu.
6. **So sánh với khẩu vị:** xác định trong ngưỡng, gần ngưỡng, vượt ngưỡng hoặc chưa đủ căn cứ.
7. **Đề xuất quyết định:** duy trì, xử lý, tránh, chia sẻ, chấp nhận có điều kiện hoặc chuyển cấp.
8. **Phê duyệt đúng thẩm quyền:** ghi người quyết định, lý do, điều kiện và thời hạn.
9. **Cập nhật hồ sơ:** lưu bằng chứng, hành động, chủ sở hữu, chỉ báo và lịch rà soát tiếp.
10. **Theo dõi và mở lại khi cần:** rà soát sớm khi có sự kiện làm thay đổi giả định hoặc hiệu lực kiểm soát.

Rà soát residual risk giúp tổ chức duy trì một bức tranh rủi ro sát với điều kiện vận hành hiện tại. Khi kiểm soát được xác minh bằng bằng chứng, thay đổi được xem xét, mức rủi ro được so sánh với khẩu vị và quyết định được giao đúng thẩm quyền, tổ chức có thể biết rủi ro nào cần tiếp tục xử lý, rủi ro nào có thể chấp nhận và khi nào phải đánh giá lại. Đây là cơ sở để quản lý rủi ro còn lại một cách liên tục, minh bạch và có thể giải trình.
