# Biện minh cho acceptance

Trong quản trị rủi ro an ninh thông tin, có những rủi ro tổ chức chưa thể hoặc không cần xử lý thêm ngay lập tức. Một biện pháp kiểm soát có thể quá tốn kém so với mức giảm rủi ro, chưa thể triển khai do phụ thuộc kỹ thuật, hoặc làm gián đoạn hoạt động quan trọng. Trong những trường hợp phù hợp, người có thẩm quyền có thể quyết định **chấp nhận rủi ro (risk acceptance)**.

Tuy nhiên, một câu ghi chú như “đã chấp nhận” không đủ để chứng minh quyết định có trách nhiệm. Tổ chức cần giải thích vì sao chấp nhận là lựa chọn hợp lý, rủi ro nào vẫn tồn tại, căn cứ nào hỗ trợ quyết định, ai có thẩm quyền phê duyệt và điều kiện nào buộc phải xem xét lại. Quá trình giải thích và lưu căn cứ đó được gọi là **biện minh cho việc chấp nhận rủi ro**.

Bài học này thuộc module SECURITY_GOVERNANCE_RISK, tập trung vào quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động đến lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Việc biện minh cần tạo ra bằng chứng đủ rõ để hỗ trợ quyết định quản lý, phân định trách nhiệm và phục vụ kiểm toán.

## 1. Biện minh cho chấp nhận rủi ro là gì?

**Chấp nhận rủi ro** là quyết định có ý thức của người hoặc cấp có thẩm quyền rằng tổ chức sẽ tiếp tục hoạt động với một mức rủi ro đã được nhận diện và đánh giá. Quyết định này có thể được đưa ra khi:

- Rủi ro nằm trong khẩu vị và giới hạn được phê duyệt.
- Các phương án xử lý bổ sung không tương xứng với lợi ích dự kiến hoặc chi phí thực hiện.
- Có phụ thuộc kỹ thuật, hợp đồng hoặc vận hành khiến việc xử lý cần thời gian.
- Hoạt động có giá trị cần duy trì và tổ chức đã xác định biện pháp kiểm soát tạm thời.
- Rủi ro còn lại sau xử lý vẫn tồn tại và cần được một cấp có thẩm quyền quyết định.

**Biện minh cho chấp nhận rủi ro** là lập luận có cấu trúc, dựa trên bằng chứng, giải thích tại sao quyết định chấp nhận phù hợp với mục tiêu, khẩu vị, nghĩa vụ và năng lực chịu đựng của tổ chức. Biện minh trả lời các câu hỏi:

1. Rủi ro cụ thể nào đang được xem xét?
2. Rủi ro ảnh hưởng đến tài sản, hoạt động và mục tiêu nào?
3. Mức rủi ro hiện tại và rủi ro còn lại là bao nhiêu, được đánh giá theo phương pháp nào?
4. Những phương án xử lý nào đã được cân nhắc và vì sao không chọn chúng?
5. Vì sao chấp nhận là lựa chọn hợp lý trong hoàn cảnh này?
6. Ai có thẩm quyền quyết định và ai chịu trách nhiệm theo dõi?
7. Rủi ro được chấp nhận trong thời hạn, phạm vi và điều kiện nào?

Biện minh không làm rủi ro biến mất, không bảo đảm sự cố sẽ không xảy ra và không tự động chuyển trách nhiệm sang người phê duyệt. Nó giúp tổ chức chứng minh rằng quyết định được đưa ra có thông tin, đúng thẩm quyền, có giới hạn và có cơ chế giám sát.

## 2. Phân biệt chấp nhận rủi ro với các khái niệm gần nhau

Trong thực tế, các thuật ngữ sau đôi khi bị dùng lẫn lộn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Nhận diện rủi ro | Ghi nhận kịch bản có thể ảnh hưởng đến mục tiêu | Nhận diện nguy cơ tài khoản nhà cung cấp bị lạm dụng |
| Đánh giá rủi ro | Phân tích khả năng, tác động và mức rủi ro theo tiêu chí | Đánh giá kịch bản có khả năng trung bình, tác động cao |
| Xử lý rủi ro | Lựa chọn và thực hiện phương án thay đổi rủi ro | Bổ sung MFA, giới hạn quyền hoặc thay đổi quy trình |
| Chấp nhận rủi ro | Quyết định có thẩm quyền tiếp tục hoạt động với phần rủi ro đã xác định | Cho phép duy trì hệ thống trong 60 ngày với kiểm soát tạm thời |
| Ghi nhận rủi ro | Lưu thông tin, trạng thái và quyết định vào hồ sơ | Cập nhật sổ đăng ký rủi ro và biên bản phê duyệt |
| Biện minh cho chấp nhận | Giải thích bằng căn cứ vì sao chấp nhận là hợp lý và có điều kiện | Nêu chi phí thay thế, mức rủi ro còn lại, giới hạn và ngày rà soát |

Việc ghi nhận “đã chấp nhận” chỉ cho biết có một trạng thái trong hồ sơ. Nó không chứng minh ai đã quyết định, họ có đủ thẩm quyền hay đã xem xét các phương án. Biện minh cần cung cấp phần lập luận và bằng chứng đó.

Chấp nhận rủi ro cũng khác với việc bỏ qua rủi ro. Nếu một nhóm biết có rủi ro nhưng không báo cáo, không đánh giá và không có người có thẩm quyền quyết định, đó là thiếu sót trong quản trị. Im lặng hoặc không hành động không được xem là sự chấp nhận chính thức.

Chấp nhận cũng không đồng nghĩa với chuyển giao rủi ro. Hợp đồng với nhà cung cấp hoặc bảo hiểm có thể chia sẻ một phần tổn thất, nhưng tổ chức vẫn có thể chịu trách nhiệm về dữ liệu, khách hàng, hoạt động và nghĩa vụ của mình. Nếu rủi ro sau chuyển giao vẫn tồn tại, phần đó cần được đánh giá và quyết định riêng.

## 3. Khi nào có thể xem xét chấp nhận rủi ro?

Không có một lý do duy nhất phù hợp cho mọi tình huống. Một quyết định chấp nhận có thể được xem xét khi tổ chức đã hiểu rủi ro, có phương án thay thế và có căn cứ cho thấy việc chấp nhận nằm trong giới hạn được phép.

### 3.1. Rủi ro nằm trong khẩu vị và giới hạn

Nếu mức rủi ro còn lại nằm trong khẩu vị, mức dung sai và giới hạn đã được phê duyệt, tổ chức có thể chấp nhận theo quy trình phân quyền. Ví dụ, một dịch vụ nội bộ ít trọng yếu có thể duy trì một mức gián đoạn ngắn đã nằm trong ngưỡng hoạt động được phê duyệt.

Cần ghi rõ tiêu chí dùng để kết luận rủi ro nằm trong giới hạn. Không nên chỉ ghi “rủi ro thấp” mà không nêu thang đo, dữ liệu, thời hạn đánh giá hoặc người chịu trách nhiệm.

### 3.2. Chi phí xử lý không tương xứng với mức giảm rủi ro

Có thể tồn tại biện pháp làm giảm rủi ro nhưng chi phí vòng đời rất cao, trong khi mức giảm thêm tương đối nhỏ. Khi đó, tổ chức có thể xem xét chấp nhận phần rủi ro còn lại nếu không có nghĩa vụ bắt buộc yêu cầu biện pháp khác và người có thẩm quyền đồng ý.

Phân tích cần xem xét tổng chi phí, lợi ích, tác động và mức độ không chắc chắn. Không thể dùng câu “không đủ ngân sách” như một lý do duy nhất mà không trình bày hậu quả nếu rủi ro xảy ra và các lựa chọn ít tốn kém hơn.

### 3.3. Có giới hạn kỹ thuật hoặc phụ thuộc chưa thể giải quyết ngay

Một hệ thống cũ có thể phụ thuộc thiết bị hoặc phần mềm chưa thể thay thế trong thời gian ngắn. Tổ chức có thể chấp nhận rủi ro trong thời gian chuyển tiếp nếu đã giới hạn phạm vi, tăng giám sát, áp dụng kiểm soát bù trừ và có kế hoạch xử lý với mốc thời gian rõ ràng.

Trường hợp này thường cần chấp nhận có thời hạn. Việc gia hạn phải dựa trên đánh giá mới và lý do cụ thể.

### 3.4. Hoạt động mang lại lợi ích cần thiết

Một hoạt động có thể tạo ra giá trị kinh doanh hoặc phục vụ mục tiêu chiến lược trong khi vẫn còn một mức rủi ro nhất định. Tổ chức cần cân nhắc lợi ích, mức phơi lộ, khả năng giảm rủi ro và điều kiện vận hành.

Ví dụ, triển khai dịch vụ mới có thể được thực hiện theo giai đoạn với dữ liệu thử nghiệm trước, sau đó chỉ mở rộng khi các kiểm soát cần thiết đã được xác minh. Nếu phần rủi ro còn lại vẫn vượt giới hạn, việc tiếp tục cần được điều chỉnh hoặc trình cấp có thẩm quyền phù hợp.

### 3.5. Rủi ro còn lại sau khi đã xử lý

Nhiều biện pháp chỉ giảm khả năng xảy ra hoặc mức tác động. Không phải mọi rủi ro đều có thể đưa về bằng không. Sau khi áp dụng kiểm soát, tổ chức cần đánh giá lại và quyết định có chấp nhận phần rủi ro còn lại hay cần xử lý thêm.

## 4. Những trường hợp không thể biện minh chỉ bằng lợi ích kinh doanh

Khẩu vị rủi ro và quyết định chấp nhận không tạo quyền miễn trừ đối với luật, quy định, nghĩa vụ hợp đồng hoặc yêu cầu bắt buộc. Nếu một hoạt động vi phạm yêu cầu bắt buộc, việc lợi ích tài chính cao hoặc chi phí khắc phục lớn không đủ để hợp thức hóa việc tiếp tục.

Ví dụ:

- Không thể viện dẫn khẩu vị rủi ro để cho phép xử lý dữ liệu cá nhân trái quy định.
- Không thể chấp nhận việc bỏ qua nghĩa vụ thông báo hoặc lưu giữ bằng chứng khi quy định yêu cầu.
- Không thể dùng biên bản chấp nhận để hợp thức hóa quyền truy cập trái phép đã biết mà không có quy trình xử lý phù hợp.
- Không thể để một cá nhân tự phê duyệt rủi ro vượt quá thẩm quyền được giao.
- Không thể chấp nhận rủi ro vượt năng lực chịu đựng đến mức đe dọa khả năng tiếp tục hoạt động nếu không có quyết định ở cấp có thẩm quyền và phương án phù hợp.

Khi phát hiện xung đột với yêu cầu pháp lý hoặc hợp đồng, cần chuyển vấn đề đến bộ phận pháp chế, tuân thủ hoặc người phụ trách có thẩm quyền để xác định nghĩa vụ. Hồ sơ có thể ghi nhận việc chưa thể xử lý ngay và kế hoạch khắc phục, nhưng không được trình bày điều đó như một ngoại lệ hợp lệ nếu không có căn cứ.

## 5. Các yếu tố cần có trong một lập luận chấp nhận

Một biện minh có chất lượng cần trả lời đủ các nhóm nội dung dưới đây.

### 5.1. Bối cảnh và mục tiêu

Nêu hoạt động, hệ thống, dữ liệu hoặc dịch vụ liên quan; lý do tổ chức cần duy trì hoạt động; mục tiêu kinh doanh và mục tiêu an ninh thông tin cần bảo vệ.

Ví dụ: “Hệ thống quản lý đơn hàng cần tiếp tục hoạt động trong thời gian chuyển đổi sang nền tảng mới để bảo đảm khả năng tiếp nhận và xử lý đơn của khách hàng.”

### 5.2. Mô tả kịch bản rủi ro

Mô tả nguyên nhân hoặc điều kiện, sự kiện có thể xảy ra và hậu quả. Cần chỉ ra tài sản và mục tiêu bị ảnh hưởng.

Ví dụ: “Do máy chủ ứng dụng chưa được nâng cấp và vẫn dùng thành phần phần mềm cũ, kẻ tấn công có thể khai thác điểm yếu để truy cập trái phép, làm lộ dữ liệu đơn hàng và gián đoạn xử lý giao dịch.”

### 5.3. Đánh giá khả năng và tác động

Nêu phương pháp, thang đo, thời hạn và bằng chứng. Nếu sử dụng mức định tính, cần viện dẫn tiêu chí cho mức thấp, trung bình hoặc cao. Nếu dùng số liệu, cần ghi nguồn và giả định.

Tác động nên xem xét các chiều phù hợp như tài chính, hoạt động, pháp lý, khách hàng, uy tín, quyền riêng tư và an toàn con người. Không nên chỉ nêu điểm tổng hợp mà bỏ qua hậu quả cụ thể.

### 5.4. Kiểm soát hiện có và hiệu lực

Liệt kê biện pháp đang vận hành, chủ sở hữu kiểm soát và bằng chứng cho thấy chúng có hiệu lực. Ví dụ: phân đoạn mạng, giới hạn quyền, giám sát nhật ký, sao lưu, kiểm thử khôi phục hoặc quy trình ứng phó.

Một kiểm soát mới được đề xuất nhưng chưa triển khai không được tính như kiểm soát hiện có. Nếu hiệu lực chưa được kiểm chứng, cần nêu rõ giới hạn.

### 5.5. Mức rủi ro còn lại

Nêu mức rủi ro sau khi tính đến kiểm soát hiện có hoặc sau khi hoàn tất biện pháp xử lý đã được xác định. Cần phân biệt rõ rủi ro hiện tại với rủi ro dự kiến sau kế hoạch.

Nếu quyết định chấp nhận chỉ áp dụng cho mức rủi ro hiện tại trong khi kế hoạch xử lý chưa hoàn thành, hồ sơ phải ghi điều kiện và thời điểm đánh giá lại. Không nên dùng mức rủi ro dự kiến trong tương lai để mô tả như thể kiểm soát đã hoạt động hôm nay.

### 5.6. Phương án thay thế và lý do lựa chọn

Nêu các phương án đã cân nhắc, chẳng hạn giảm thiểu, tránh, chuyển giao hoặc chia sẻ, hoãn triển khai, thay thế hệ thống hay chấp nhận. Với mỗi phương án, giải thích lợi ích, chi phí, thời gian, tác động và rủi ro còn lại.

Biện minh cần thể hiện vì sao phương án chấp nhận phù hợp hơn trong hoàn cảnh cụ thể. Ví dụ, thay thế ngay một hệ thống có thể gây gián đoạn lớn hơn trong giai đoạn cao điểm; tổ chức có thể chọn duy trì có kiểm soát trong thời hạn ngắn đến khi hoàn tất chuyển đổi.

### 5.7. Sự phù hợp với khẩu vị và nghĩa vụ

Nêu mức rủi ro có nằm trong khẩu vị, dung sai và giới hạn hay không. Nếu vượt ngưỡng, phải nêu rõ cấp có thẩm quyền cần xem xét, biện pháp giảm thiểu bổ sung và điều kiện chuyển cấp.

Đồng thời, xác nhận các nghĩa vụ pháp lý, hợp đồng và chính sách bắt buộc đã được xem xét bởi vai trò phù hợp.

### 5.8. Người phê duyệt, thời hạn và điều kiện

Ghi tên hoặc chức danh người có thẩm quyền, ngày quyết định, phạm vi áp dụng, ngày hết hiệu lực hoặc ngày rà soát, điều kiện duy trì và sự kiện kích hoạt xem xét lại.

Một quyết định chấp nhận không thời hạn có thể khiến rủi ro tồn tại lâu hơn dự kiến. Với rủi ro thay đổi theo công nghệ hoặc môi trường, nên xác định ngày rà soát và điều kiện kết thúc rõ ràng.

## 6. Quy trình xây dựng và phê duyệt biện minh

Có thể áp dụng quy trình gồm tám bước.

### Bước 1 – Xác định chủ sở hữu và phạm vi

Chỉ định chủ sở hữu rủi ro, xác định hệ thống, dữ liệu, quy trình và mục tiêu liên quan. Làm rõ ai là người đề xuất chấp nhận và cấp nào có thẩm quyền quyết định.

### Bước 2 – Xác minh kịch bản và đánh giá rủi ro

Kiểm tra mô tả rủi ro có đầy đủ nguyên nhân, sự kiện, tài sản và hậu quả hay không. Cập nhật khả năng, tác động, kiểm soát hiện có và mức rủi ro theo phương pháp đã thống nhất.

### Bước 3 – Thu thập bằng chứng

Tập hợp kết quả kiểm thử, nhật ký, báo cáo sự cố, đánh giá kỹ thuật, hợp đồng, phân tích chi phí, yêu cầu pháp lý và ý kiến chuyên môn. Mỗi kết luận quan trọng cần có nguồn và thời điểm.

### Bước 4 – Phân tích phương án

So sánh các phương án xử lý theo chi phí, lợi ích, thời gian, tác động hoạt động, khả năng thực hiện và rủi ro còn lại. Nêu rõ phương án được chọn và lý do.

### Bước 5 – Kiểm tra giới hạn và nghĩa vụ

Đối chiếu khẩu vị, mức dung sai, giới hạn và năng lực chịu đựng. Xác định các nghĩa vụ không thể miễn trừ. Nếu có vấn đề pháp lý, tuân thủ hoặc hợp đồng chưa rõ, yêu cầu bộ phận phụ trách làm rõ trước khi trình quyết định.

### Bước 6 – Soạn biện minh và điều kiện chấp nhận

Ghi rõ lập luận, mức rủi ro được chấp nhận, phạm vi, thời hạn, kiểm soát bù trừ, chỉ báo theo dõi, điều kiện dừng và người chịu trách nhiệm.

### Bước 7 – Phê duyệt đúng thẩm quyền

Trình hồ sơ cho cấp có quyền chấp nhận mức rủi ro đó. Người phê duyệt cần hiểu hậu quả, giới hạn và điều kiện. Nếu rủi ro vượt thẩm quyền của người nhận hồ sơ, phải chuyển cấp.

### Bước 8 – Ghi nhận, truyền đạt và theo dõi

Cập nhật sổ đăng ký rủi ro, lưu quyết định và bằng chứng, thông báo cho các bên chịu trách nhiệm. Theo dõi chỉ báo và rà soát khi đến hạn hoặc có sự kiện kích hoạt.

## 7. Ví dụ: Biện minh chấp nhận rủi ro trong thời gian chuyển đổi hệ thống

Một doanh nghiệp đang chuyển hệ thống quản lý đơn hàng từ máy chủ cũ sang nền tảng mới. Máy chủ cũ có một thành phần phần mềm sắp hết hỗ trợ. Việc khai thác điểm yếu có thể dẫn đến truy cập trái phép và gián đoạn dịch vụ. Tuy nhiên, thay thế ngay trong tuần cao điểm có thể gây gián đoạn lớn, còn dự án chuyển đổi sẽ hoàn thành trong khoảng tám tuần.

### 7.1. Xác định kịch bản

| Nội dung | Thông tin |
|---|---|
| Tài sản | Dữ liệu đơn hàng, thông tin khách hàng và máy chủ ứng dụng cũ |
| Mục tiêu | Duy trì xử lý đơn hàng, bảo vệ dữ liệu và hoàn thành chuyển đổi an toàn |
| Điều kiện | Thành phần phần mềm cũ sắp hết hỗ trợ; việc nâng cấp tại chỗ có nguy cơ ảnh hưởng tương thích |
| Sự kiện | Kẻ tấn công khai thác điểm yếu để truy cập trái phép hoặc làm gián đoạn máy chủ |
| Tác động | Lộ dữ liệu, gián đoạn bán hàng, chi phí khôi phục và ảnh hưởng niềm tin khách hàng |
| Thời gian xem xét | Giai đoạn chuyển đổi dự kiến tám tuần |

### 7.2. Kiểm soát hiện có và biện pháp tạm thời

Nhóm vận hành xác nhận máy chủ đã được đặt trong phân đoạn mạng riêng, quyền quản trị giới hạn cho nhóm nhỏ, truy cập từ xa đi qua cổng quản trị có xác thực đa yếu tố và nhật ký được chuyển về hệ thống giám sát tập trung. Nhóm bổ sung rà soát quyền hằng tuần, kiểm tra cảnh báo hằng ngày, sao lưu trước mỗi đợt chuyển đổi và cấm đưa dữ liệu mới không cần thiết vào máy chủ cũ.

Các biện pháp này có thể giảm khả năng xảy ra hoặc hỗ trợ phát hiện, khôi phục. Chúng không loại bỏ điểm yếu của phần mềm cũ. Nhóm cần lưu kết quả rà soát, nhật ký, cấu hình mạng và bằng chứng kiểm tra sao lưu để chứng minh các kiểm soát đang hoạt động.

### 7.3. Phân tích phương án

| Phương án | Lợi ích | Hạn chế và rủi ro còn lại |
|---|---|---|
| Thay thế ngay | Loại bỏ sớm phụ thuộc vào thành phần cũ | Có nguy cơ gián đoạn trong thời điểm cao điểm; cần kiểm thử gấp và có thể phát sinh lỗi chuyển đổi |
| Duy trì có kiểm soát trong tám tuần | Giữ hoạt động ổn định trong khi hoàn tất chuyển đổi; có thời gian kiểm thử nền tảng mới | Điểm yếu vẫn tồn tại; cần giám sát, giới hạn truy cập và mốc kết thúc bắt buộc |
| Tắt hệ thống cũ ngay | Ngừng phơi lộ từ máy chủ này | Hoạt động xử lý đơn hàng có thể dừng nếu nền tảng mới chưa sẵn sàng |
| Thu hẹp chức năng và truy cập | Giảm bề mặt tấn công và số người có thể tiếp cận | Không loại bỏ toàn bộ rủi ro; cần kiểm tra tác động đến quy trình |

### 7.4. Lập luận chấp nhận

Giả sử đánh giá nội bộ xác định mức rủi ro hiện tại là cao trước khi bổ sung kiểm soát tạm thời và còn ở mức trung bình sau khi các kiểm soát tạm thời được xác minh. Mức này vẫn cần được đối chiếu với thang đo và khẩu vị đã phê duyệt của tổ chức.

Biện minh có thể được viết như sau:

> Doanh nghiệp đề xuất chấp nhận có thời hạn phần rủi ro còn lại từ máy chủ quản lý đơn hàng cũ trong tối đa tám tuần để hoàn tất chuyển đổi sang nền tảng mới. Việc thay thế ngay trong giai đoạn cao điểm có thể gây gián đoạn hoạt động và làm tăng rủi ro chuyển đổi. Máy chủ hiện được phân đoạn mạng, giới hạn quyền quản trị, áp dụng xác thực đa yếu tố cho truy cập từ xa, giám sát nhật ký và sao lưu trước mỗi đợt chuyển đổi. Các kiểm soát tạm thời được xác minh bằng hồ sơ cấu hình, kết quả rà soát quyền và kiểm tra sao lưu. Rủi ro còn lại vẫn tồn tại do thành phần phần mềm cũ chưa được khắc phục. Việc chấp nhận chỉ áp dụng trong phạm vi máy chủ này, không mở rộng dữ liệu hoặc chức năng, hết hiệu lực khi chuyển đổi hoàn tất hoặc đến ngày rà soát đã phê duyệt. Nếu xuất hiện dấu hiệu khai thác, truy cập trái phép, kiểm soát tạm thời mất hiệu lực hoặc mốc chuyển đổi bị trễ, chủ sở hữu rủi ro phải chuyển cấp và xem xét dừng hệ thống cũ.

Đây là ví dụ về cấu trúc lập luận. Trong thực tế, doanh nghiệp phải thay các giả định bằng dữ liệu, ngưỡng, ngày và thẩm quyền thực tế. Nếu mức rủi ro trung bình vẫn vượt khẩu vị hoặc giới hạn, người có thẩm quyền phải quyết định phương án khác hoặc yêu cầu giảm rủi ro thêm.

### 7.5. Điều kiện phê duyệt và theo dõi

Một quyết định có thể đặt các điều kiện:

- Chỉ duy trì đúng máy chủ và chức năng đã xác định.
- Không mở thêm kết nối hoặc tài khoản quản trị khi chưa được phê duyệt.
- Kiểm tra cảnh báo hằng ngày và rà soát quyền hằng tuần.
- Thực hiện sao lưu và kiểm tra khả năng khôi phục theo lịch đã phê duyệt.
- Hoàn tất chuyển đổi trước ngày hết hiệu lực.
- Rà soát ngay khi có dấu hiệu khai thác, sự cố hoặc thay đổi phạm vi.
- Chỉ gia hạn khi có đánh giá mới, bằng chứng cập nhật và phê duyệt đúng thẩm quyền.

## 8. Cấp phê duyệt và trách nhiệm

Thẩm quyền chấp nhận cần dựa trên chính sách phân quyền và mức rủi ro. Một cấu trúc tham khảo:

| Vai trò | Trách nhiệm trong việc biện minh và chấp nhận |
|---|---|
| Người phát hiện hoặc nhóm vận hành | Cung cấp dữ liệu kỹ thuật, mô tả điều kiện và bằng chứng kiểm soát |
| Chủ sở hữu tài sản | Xác định giá trị tài sản, nhu cầu hoạt động và hậu quả |
| Chủ sở hữu rủi ro | Điều phối đánh giá, soạn biện minh, đề xuất phương án và theo dõi điều kiện |
| Bộ phận an ninh thông tin | Kiểm tra kịch bản, phương pháp đánh giá, hiệu lực kiểm soát và rủi ro còn lại |
| Pháp chế hoặc tuân thủ | Làm rõ nghĩa vụ pháp lý, hợp đồng và yêu cầu bắt buộc |
| Quản lý đơn vị | Đánh giá ảnh hưởng hoạt động và phê duyệt trong giới hạn được giao |
| Lãnh đạo có thẩm quyền | Quyết định chấp nhận rủi ro vượt ngưỡng hoặc có ảnh hưởng trọng yếu theo phân quyền |
| Kiểm toán nội bộ | Đánh giá độc lập việc tuân thủ quy trình và tính đầy đủ của bằng chứng |

Người lập biện minh có thể là chủ sở hữu rủi ro hoặc người được giao hỗ trợ, nhưng quyết định phải do cấp có thẩm quyền đưa ra. Người vận hành kiểm soát không mặc nhiên có quyền chấp nhận rủi ro kinh doanh. Tổ chức nên tránh tình trạng một cá nhân vừa đề xuất, vừa tự phê duyệt ngoại lệ vượt giới hạn của mình.

## 9. Mẫu hồ sơ biện minh chấp nhận rủi ro

Có thể dùng mẫu dưới đây để bảo đảm các quyết định được ghi nhận nhất quán.

| Trường | Nội dung cần điền |
|---|---|
| Mã rủi ro và tên | Mã duy nhất, tên ngắn, phản ánh sự kiện và hậu quả |
| Đơn vị và hệ thống | Đơn vị sở hữu, tài sản, dịch vụ, dữ liệu và phạm vi |
| Chủ sở hữu rủi ro | Người chịu trách nhiệm theo dõi và báo cáo |
| Mục tiêu liên quan | Mục tiêu kinh doanh và mục tiêu an ninh thông tin |
| Kịch bản rủi ro | Nguyên nhân, sự kiện, hậu quả và điều kiện |
| Đánh giá hiện tại | Khả năng, tác động, mức rủi ro, phương pháp và thời hạn |
| Kiểm soát hiện có | Kiểm soát, chủ sở hữu kiểm soát và bằng chứng hiệu lực |
| Rủi ro còn lại | Mức rủi ro sau kiểm soát, giả định và độ tin cậy |
| Phương án đã xem xét | Giảm thiểu, tránh, chuyển giao, trì hoãn hoặc chấp nhận |
| Lý do chấp nhận | Lợi ích, chi phí, tính khả thi và lý do không chọn phương án khác |
| Kiểm tra giới hạn | Khẩu vị, dung sai, giới hạn, năng lực chịu đựng và nghĩa vụ bắt buộc |
| Điều kiện chấp nhận | Phạm vi, kiểm soát bù trừ, hạn chế và điều kiện dừng |
| Thời hạn | Ngày hiệu lực, ngày hết hạn hoặc ngày rà soát |
| Người phê duyệt | Chức danh, ngày phê duyệt và căn cứ thẩm quyền |
| Kế hoạch theo dõi | Chỉ báo, ngưỡng cảnh báo, tần suất và người phụ trách |
| Lịch sử thay đổi | Gia hạn, thay đổi điều kiện, sự cố và quyết định tiếp theo |

Một biên bản tốt phải cho phép người xem lại sau này trả lời được: tổ chức đã biết gì tại thời điểm quyết định, đã cân nhắc phương án nào, ai đã quyết định và điều kiện nào được đặt ra.

## 10. Theo dõi sau khi chấp nhận

Chấp nhận là một quyết định có điều kiện và có thể thay đổi. Mức rủi ro hôm nay có thể không còn phù hợp khi hệ thống, mối đe dọa, dữ liệu hoặc hoạt động thay đổi.

### 10.1. Chỉ báo theo dõi

Chọn chỉ báo gắn với kịch bản đã chấp nhận. Ví dụ:

- Số cảnh báo truy cập bất thường đối với tài sản liên quan.
- Số tài khoản đặc quyền hoặc quyền truy cập ngoài phạm vi.
- Số phát hiện chưa được khắc phục trong thời hạn.
- Thời gian gián đoạn và kết quả kiểm tra khôi phục.
- Tình trạng hoàn thành các mốc của kế hoạch chuyển đổi.
- Số sự cố hoặc dấu hiệu khai thác liên quan.

Mỗi chỉ báo cần có nguồn dữ liệu, người phụ trách, tần suất, ngưỡng và hành động khi vượt ngưỡng. Không nên thu thập chỉ số chỉ để báo cáo mà không có quyết định hoặc hành động tương ứng.

### 10.2. Sự kiện kích hoạt đánh giá lại

Cần xem xét lại quyết định khi:

- Xuất hiện bằng chứng mới về khả năng khai thác hoặc mức tác động.
- Xảy ra sự cố hoặc dấu hiệu truy cập trái phép.
- Kiểm soát bù trừ bị vô hiệu, suy giảm hoặc không được vận hành.
- Tài sản, dữ liệu, người dùng hoặc phạm vi hệ thống thay đổi.
- Mức rủi ro vượt ngưỡng hoặc tiến gần giới hạn cảnh báo.
- Kế hoạch xử lý bị trễ hoặc chi phí, lợi ích thay đổi đáng kể.
- Đến ngày rà soát hoặc hết hạn chấp nhận.

Khi có sự kiện kích hoạt, chủ sở hữu rủi ro cần đánh giá lại, ghi nhận kết quả và trình cấp có thẩm quyền. Không nên đợi đến kỳ rà soát định kỳ nếu đã xuất hiện bằng chứng làm thay đổi đáng kể mức rủi ro.

### 10.3. Gia hạn hoặc kết thúc chấp nhận

Gia hạn cần có căn cứ mới. Hồ sơ phải giải thích vì sao điều kiện trước đây vẫn phù hợp, phần việc chưa hoàn thành, thay đổi của rủi ro và các kiểm soát bổ sung. Việc gia hạn lặp lại nhiều lần là dấu hiệu cần xem xét liệu kế hoạch xử lý có thực tế hay tổ chức đang biến chấp nhận tạm thời thành trạng thái lâu dài.

Kết thúc chấp nhận khi rủi ro đã được xử lý, hoạt động hoặc tài sản không còn tồn tại, phạm vi thay đổi hoặc quyết định mới thay thế quyết định cũ. Trạng thái kết thúc cần được cập nhật trong sổ đăng ký và lưu bằng chứng.

## 11. Những sai lầm thường gặp khi biện minh

**Chỉ ghi “chi phí khắc phục cao”.** Cần có ước tính chi phí, lợi ích giảm rủi ro, phương án thay thế và hậu quả nếu không xử lý.

**Chỉ nêu điểm rủi ro mà không giải thích kịch bản.** Người phê duyệt cần hiểu sự kiện có thể xảy ra, tài sản bị ảnh hưởng và hậu quả thực tế.

**Dùng kiểm soát dự kiến như thể đã vận hành.** Chỉ tính kiểm soát hiện có khi có bằng chứng triển khai và hiệu lực. Kiểm soát tương lai phải được ghi thành điều kiện hoặc kế hoạch.

**Không xác định thời hạn.** Chấp nhận vô thời hạn có thể làm mất động lực xử lý. Cần đặt ngày rà soát, ngày hết hiệu lực hoặc điều kiện kết thúc.

**Không kiểm tra thẩm quyền.** Một người quản lý hệ thống có thể hiểu rủi ro nhưng không nhất thiết có quyền chấp nhận hậu quả kinh doanh ở cấp tổ chức.

**Bỏ qua nghĩa vụ pháp lý và hợp đồng.** Lợi ích, chi phí hoặc khẩu vị không thay thế yêu cầu bắt buộc. Cần xác minh nghĩa vụ trước khi trình quyết định.

**Không theo dõi sau phê duyệt.** Nếu không có chỉ báo, ngưỡng và người phụ trách, tổ chức khó phát hiện khi giả định ban đầu không còn đúng.

**Gia hạn tự động.** Mỗi lần gia hạn cần đánh giá lại rủi ro, bằng chứng, tiến độ xử lý và thẩm quyền. Việc quyết định cũ đã được phê duyệt không có nghĩa các điều kiện hiện tại vẫn còn phù hợp.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Mục đích chính của biện minh cho chấp nhận rủi ro là gì?

- A. Chứng minh rủi ro sẽ không xảy ra.
- B. Giải thích bằng căn cứ vì sao tổ chức có thể chấp nhận phần rủi ro đã xác định trong phạm vi và điều kiện cụ thể.
- C. Thay thế việc đánh giá rủi ro.
- D. Chuyển toàn bộ trách nhiệm sang người phê duyệt.

Đáp án: **B**. Biện minh giúp quyết định có căn cứ, đúng thẩm quyền và có điều kiện theo dõi; nó không loại bỏ rủi ro.

**Câu 2.** Một nhóm ghi “đã chấp nhận rủi ro” trong sổ đăng ký nhưng không có người phê duyệt hoặc căn cứ. Có thể xem đây là một quyết định chấp nhận đầy đủ không?

Đáp án: **Không**. Cần xác định người có thẩm quyền, phạm vi, căn cứ, điều kiện và bằng chứng phê duyệt.

**Câu 3.** Khi chi phí xử lý cao, tổ chức có thể tự động chấp nhận rủi ro không?

Đáp án: **Không**. Chi phí là một yếu tố cần phân tích. Tổ chức còn phải xem xét hậu quả, phương án thay thế, khẩu vị, năng lực chịu đựng, nghĩa vụ bắt buộc và thẩm quyền.

**Câu 4.** Vì sao quyết định chấp nhận tạm thời nên có ngày hết hạn hoặc ngày rà soát?

Đáp án gợi ý: Vì rủi ro và điều kiện kiểm soát có thể thay đổi. Thời hạn giúp bảo đảm quyết định được xem xét lại, kế hoạch xử lý có tiến độ và ngoại lệ không kéo dài ngoài dự kiến.

**Câu 5.** Một kiểm soát bù trừ đã được đưa vào kế hoạch nhưng chưa triển khai. Có thể dùng nó để chứng minh rủi ro hiện tại đã giảm không?

Đáp án: **Không**. Chỉ kiểm soát đã triển khai và có bằng chứng vận hành mới được tính vào đánh giá hiện tại. Kiểm soát dự kiến cần được ghi là điều kiện phải hoàn thành.

**Câu 6.** Khi nào cần đánh giá lại quyết định chấp nhận trước ngày rà soát định kỳ?

Đáp án gợi ý: Khi xảy ra sự cố, xuất hiện bằng chứng mới, kiểm soát suy giảm, phạm vi tài sản thay đổi, rủi ro vượt ngưỡng hoặc kế hoạch xử lý bị trễ đáng kể.

---

Biện minh cho chấp nhận rủi ro là một phần của quản trị có trách nhiệm. Một quyết định tốt cần cho thấy tổ chức hiểu kịch bản, đánh giá hậu quả, cân nhắc phương án, kiểm tra giới hạn, xác định người có thẩm quyền và đặt điều kiện theo dõi. Khi lập luận cùng bằng chứng được lưu đầy đủ, tổ chức có thể giải thích quyết định, xem xét lại khi bối cảnh thay đổi và chứng minh trách nhiệm trước lãnh đạo, khách hàng hoặc kiểm toán.
