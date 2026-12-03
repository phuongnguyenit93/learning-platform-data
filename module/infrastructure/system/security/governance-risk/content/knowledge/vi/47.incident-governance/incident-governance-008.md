# Risk register sau sự cố

Risk register sau sự cố là hồ sơ quản trị ghi nhận những rủi ro được phát hiện, xác nhận hoặc đánh giá lại sau một sự cố an toàn thông tin. Hồ sơ này chuyển kết quả ứng phó và điều tra thành thông tin có thể dùng để ra quyết định: tài sản nào còn phơi lộ, sự kiện nào có thể tái diễn, nguyên nhân và điều kiện góp phần là gì, kiểm soát nào cần thay đổi, ai chịu trách nhiệm và rủi ro còn lại có nằm trong khẩu vị đã phê duyệt hay không.

Trong module **SECURITY_GOVERNANCE_RISK**, risk register sau sự cố kết nối quản trị sự cố với nhận diện tài sản, phân tích rủi ro, lựa chọn biện pháp xử lý, chấp nhận rủi ro còn lại và theo dõi bằng chứng. Một sự cố có thể đã được khống chế nhưng rủi ro nền vẫn còn. Ví dụ, tài khoản bị chiếm quyền có thể đã được khóa, nhưng nguyên nhân là quy trình cấp quyền quá rộng và thiếu rà soát; nếu nguyên nhân này chưa được xử lý, cùng một kịch bản có thể xảy ra với tài khoản khác.

Risk register không phải bản sao của incident log. Incident record mô tả sự kiện đã xảy ra và cách tổ chức phản ứng. Risk register mô tả kịch bản có thể xảy ra trong tương lai, các điều kiện tạo ra kịch bản đó, hậu quả, kiểm soát, mức rủi ro và quyết định xử lý. Hai hồ sơ cần liên kết để giữ dấu vết từ sự kiện thực tế đến thay đổi quản trị dài hạn.

## 1. Vai trò của risk register sau sự cố

Sự cố cung cấp bằng chứng thực tế về cách một mối đe dọa, điểm yếu hoặc thất bại kiểm soát có thể tác động đến tổ chức. Nếu chỉ khôi phục dịch vụ và đóng incident, tổ chức có thể bỏ lỡ cơ hội xử lý nguyên nhân và rủi ro tái diễn.

Risk register sau sự cố giúp:

- Ghi nhận kịch bản rủi ro được xác nhận hoặc phát hiện qua sự cố.
- Đánh giá lại khả năng xảy ra và tác động dựa trên bằng chứng mới.
- Nhận diện tài sản, dữ liệu, quy trình và bên liên quan bị ảnh hưởng.
- Xác định kiểm soát đã thất bại, thiếu hoặc không được vận hành.
- Phân biệt nguyên nhân gốc, yếu tố góp phần và dấu hiệu bề mặt.
- Giao chủ sở hữu rủi ro và chủ sở hữu hành động khắc phục.
- Chọn biện pháp xử lý phù hợp với khẩu vị rủi ro.
- Ghi nhận residual risk và quyết định chấp nhận theo thẩm quyền.
- Theo dõi hành động, thời hạn và hiệu lực sau khắc phục.
- Tổng hợp xu hướng và báo cáo cho cấp quản trị.
- Đưa bài học vào chính sách, quy trình, kiến trúc và Secure SDLC.

Hồ sơ cần được tạo hoặc cập nhật khi có đủ thông tin để mô tả rủi ro. Không nhất thiết phải chờ điều tra hoàn tất mới ghi nhận một rủi ro khẩn cấp; có thể tạo hồ sơ ban đầu, đánh dấu mức độ tin cậy và cập nhật khi có bằng chứng mới.

## 2. Phân biệt incident record, finding, problem và risk

Các loại hồ sơ có quan hệ với nhau nhưng trả lời những câu hỏi khác nhau.

| Hồ sơ | Câu hỏi chính | Nội dung điển hình |
|---|---|---|
| Incident record | Điều gì đã xảy ra và tổ chức đã phản ứng ra sao? | Thời gian, phạm vi, tác động, phát hiện, ứng phó, phục hồi |
| Finding | Kiểm soát hoặc yêu cầu nào không được đáp ứng? | Tiêu chí, bằng chứng, sai lệch, mức độ và khuyến nghị |
| Problem/root cause record | Vì sao sự cố hoặc finding xảy ra? | Nguyên nhân gốc, yếu tố góp phần, lỗi hệ thống và bài học |
| Risk register | Điều gì có thể xảy ra tiếp theo và tổ chức sẽ quản lý ra sao? | Kịch bản, tài sản, likelihood, impact, controls, owner, treatment, residual risk |
| Action/remediation record | Cần làm gì để thay đổi tình trạng? | Hành động, người thực hiện, thời hạn, bằng chứng hoàn tất |
| Exception/risk acceptance | Rủi ro nào được phép tồn tại trong điều kiện nào? | Lý do, phạm vi, biện pháp bù đắp, người phê duyệt, thời hạn |

Một incident có thể tạo ra nhiều finding, problem, risk và action. Ngược lại, một risk có thể liên quan đến nhiều incident nếu cùng một kịch bản tái diễn. Không nên gộp mọi nội dung vào một ticket duy nhất vì sẽ làm mất quan hệ và trách nhiệm riêng của từng hồ sơ.

## 3. Khi nào cần tạo hoặc cập nhật risk register?

Có thể tạo hoặc cập nhật risk record trong các tình huống:

- Sự cố xác nhận một kịch bản rủi ro đã xảy ra.
- Điều tra phát hiện một điểm yếu có thể ảnh hưởng nhiều tài sản.
- Nguyên nhân gốc cho thấy kiểm soát mang tính hệ thống không hiệu lực.
- Một sự cố nhỏ cho thấy khả năng tái diễn hoặc phạm vi lan rộng.
- Một near miss chứng minh tổ chức đã ở gần một hậu quả nghiêm trọng.
- Nhà cung cấp hoặc nhà thầu phụ gây sự cố có ảnh hưởng đến nhiều dịch vụ.
- Một kiểm soát bị vô hiệu trong một khoảng thời gian đáng kể.
- Dữ liệu, hệ thống hoặc quy trình có thay đổi làm tăng phơi lộ.
- Kết quả kiểm thử sau sự cố cho thấy biện pháp khắc phục chưa đủ.
- Rủi ro đã có trong register nhưng mức độ, phạm vi hoặc kiểm soát thay đổi.

Không phải mọi incident đều cần một risk record riêng. Nếu sự kiện không làm thay đổi đánh giá rủi ro hiện có và đã được liên kết với hồ sơ phù hợp, có thể cập nhật risk record hiện hữu. Quyết định tạo mới hay cập nhật cần dựa trên kịch bản, nguyên nhân, phạm vi và khả năng quản trị trùng lặp.

## 4. Quy trình chuyển kết quả sự cố thành rủi ro

Một quy trình nhất quán giúp bảo đảm kết quả điều tra được chuyển thành quyết định quản trị.

1. Tiếp nhận incident record và xác định mức độ hoàn tất điều tra.
2. Xác định tài sản, dữ liệu, dịch vụ và quy trình bị ảnh hưởng.
3. Tách sự kiện đã xảy ra khỏi kịch bản có thể tái diễn.
4. Xác định threat, vulnerability, nguyên nhân và yếu tố góp phần.
5. Đánh giá kiểm soát hiện hữu và điểm thất bại.
6. Viết risk statement theo cấu trúc rõ ràng.
7. Xác định likelihood, impact và mức rủi ro.
8. Đối chiếu với risk appetite và ngưỡng chấp nhận.
9. Chọn treatment option và giao owner.
10. Xác định residual risk, bằng chứng và ngày rà soát.
11. Liên kết incident, finding, problem và action.
12. Theo dõi khắc phục, xác minh hiệu lực và cập nhật hồ sơ.

Nếu điều tra chưa hoàn tất, cần ghi trạng thái tạm thời và mức độ chắc chắn của nhận định. Không trình bày giả thuyết như nguyên nhân đã được xác minh.

~~~mermaid
flowchart TD
    A[Incident được ghi nhận] --> B[Ứng phó và bảo toàn bằng chứng]
    B --> C[Điều tra và xác định phạm vi]
    C --> D[Phân tích nguyên nhân và kiểm soát]
    D --> E[Viết kịch bản rủi ro]
    E --> F[Đánh giá likelihood và impact]
    F --> G[Đối chiếu khẩu vị rủi ro]
    G --> H[Chọn treatment và owner]
    H --> I[Theo dõi hành động và bằng chứng]
    I --> J[Xác minh hiệu lực]
    J --> K[Đánh giá residual risk]
    K --> L[Cập nhật register và báo cáo]
~~~

## 5. Xác định phạm vi và tài sản bị ảnh hưởng

Trước khi ghi rủi ro, cần xác định tài sản và phạm vi thực tế. Một sự cố có thể ảnh hưởng trực tiếp một hệ thống nhưng tạo ra rủi ro gián tiếp cho dữ liệu, khách hàng, quy trình và nhà cung cấp khác.

Các nhóm cần xem xét:

- Ứng dụng, API, máy chủ, cloud account và container.
- Cơ sở dữ liệu, kho lưu trữ, bản sao lưu và log.
- Danh tính người dùng, tài khoản đặc quyền và workload identity.
- Mạng, endpoint, thiết bị và kết nối từ xa.
- Dữ liệu cá nhân, dữ liệu khách hàng và bí mật kinh doanh.
- Quy trình nghiệp vụ và dịch vụ phụ thuộc.
- Nhà cung cấp, nhà thầu phụ và nền tảng dùng chung.
- Mã nguồn, pipeline CI/CD và thành phần phần mềm.
- Hồ sơ, bằng chứng và tài sản vật lý.

Cần ghi rõ tài sản thuộc sở hữu của ai, mức độ trọng yếu, chủ sở hữu nghiệp vụ và người chịu trách nhiệm kỹ thuật. Nếu phạm vi chưa đầy đủ, phải nêu phần chưa xác minh và cách tiếp tục điều tra.

## 6. Phân biệt sự kiện, mối đe dọa, điểm yếu và hậu quả

Risk statement tốt cần mô tả được mối quan hệ giữa các thành phần.

- **Threat/event source:** tác nhân hoặc nguồn có thể gây ra sự kiện, như kẻ tấn công, lỗi con người, lỗi hệ thống hoặc nhà cung cấp.
- **Vulnerability/weakness:** điểm yếu hoặc điều kiện khiến sự kiện có thể xảy ra hoặc làm tăng tác động.
- **Event:** sự kiện có thể xảy ra, như truy cập trái phép, mất dữ liệu hoặc gián đoạn.
- **Asset/process:** tài sản hoặc quy trình bị tác động.
- **Consequence/impact:** hậu quả đối với tổ chức, khách hàng hoặc nghĩa vụ.

Ví dụ:

- Threat: tài khoản hỗ trợ của bên thứ ba bị chiếm quyền.
- Weakness: tài khoản có quyền rộng, MFA chưa áp dụng và phiên truy cập không được giám sát đầy đủ.
- Event: kẻ tấn công dùng tài khoản để truy cập dữ liệu khách hàng.
- Asset: CRM và kho dữ liệu khách hàng.
- Consequence: lộ dữ liệu, gián đoạn dịch vụ, chi phí điều tra và nghĩa vụ thông báo.

Không nên viết rủi ro chỉ bằng tên điểm yếu, ví dụ “thiếu MFA”. Thiếu MFA là một điểm yếu; cần nêu sự kiện và hậu quả mà điểm yếu đó có thể tạo ra.

## 7. Viết risk statement có cấu trúc

Một mẫu dễ dùng:

**Do [nguyên nhân hoặc điều kiện], [sự kiện] có thể xảy ra đối với [tài sản/quy trình], dẫn đến [hậu quả].**

Ví dụ:

> Do tài khoản quản trị của nhà cung cấp chưa được giới hạn theo thời gian và thiếu giám sát phiên, tài khoản có thể bị sử dụng trái phép để thay đổi cấu hình hệ thống khách hàng, dẫn đến truy cập dữ liệu ngoài thẩm quyền và gián đoạn dịch vụ.

Risk statement nên:

- Mô tả một kịch bản có ý nghĩa quản trị.
- Nêu nguyên nhân hoặc điều kiện quan trọng.
- Xác định tài sản hoặc mục tiêu bị ảnh hưởng.
- Nêu hậu quả cụ thể.
- Có thể liên kết với bằng chứng và kiểm soát.
- Tránh kết luận trước về biện pháp xử lý.
- Không chứa nhiều kịch bản độc lập trong một câu.

Nếu một incident có nhiều hậu quả nhưng cùng một kịch bản, có thể ghi chúng trong phần impact. Nếu các sự kiện có nguyên nhân, kiểm soát hoặc owner khác nhau, nên tách thành các risk record liên quan.

## 8. Phân tích nguyên nhân gốc và yếu tố góp phần

Root cause analysis giúp tìm điều kiện nền làm sự cố xảy ra hoặc làm tác động nghiêm trọng hơn. Không nên dừng ở hành động cuối cùng của một cá nhân nếu quy trình, thiết kế hoặc kiểm soát đã cho phép lỗi đó.

Các lớp nguyên nhân có thể gồm:

- Con người: thiếu đào tạo, sai thao tác, nhầm lẫn hoặc quá tải.
- Quy trình: phê duyệt thiếu bước, trách nhiệm không rõ, rà soát không thực hiện.
- Công nghệ: lỗi thiết kế, cấu hình yếu, thiếu logging hoặc kiểm thử.
- Dữ liệu: dữ liệu sai, thiếu, không cập nhật hoặc không có nguồn chuẩn.
- Nhà cung cấp: kiểm soát không phù hợp, thay đổi không thông báo hoặc phụ thuộc chung.
- Quản trị: khẩu vị rủi ro không rõ, thiếu giám sát hoặc ngoại lệ quá hạn.
- Môi trường: thay đổi pháp lý, điều kiện vận hành hoặc mối đe dọa mới.

Có thể dùng kỹ thuật 5 Whys, fishbone hoặc fault tree để cấu trúc điều tra. Các kỹ thuật này hỗ trợ tư duy nhưng không tự chứng minh nguyên nhân. Kết luận cần dựa trên log, hồ sơ, phỏng vấn, tái hiện hoặc bằng chứng thích hợp.

Cần phân biệt nguyên nhân gốc đã xác minh với giả thuyết đang điều tra. Nếu có nhiều yếu tố góp phần, ghi rõ mức độ ảnh hưởng và bằng chứng hỗ trợ.

## 9. Phân tích kiểm soát đã thất bại

Sự cố có thể xảy ra vì kiểm soát không được thiết kế phù hợp, không được triển khai, không vận hành hoặc không phát hiện kịp thời.

Có thể phân tích theo ba khía cạnh:

- **Design:** kiểm soát có đủ khả năng xử lý rủi ro không?
- **Implementation:** kiểm soát đã được triển khai trên đúng tài sản và phạm vi chưa?
- **Operating effectiveness:** kiểm soát có hoạt động nhất quán trong thời kỳ liên quan không?

Ví dụ, chính sách yêu cầu tài khoản đặc quyền dùng MFA nhưng một hệ thống cũ không tích hợp MFA. Thiết kế chính sách có thể phù hợp, nhưng triển khai không đầy đủ. Nếu MFA đã bật nhưng cảnh báo đăng nhập bất thường không được xử lý, vấn đề có thể nằm ở vận hành và giám sát.

Cần xác định kiểm soát nào đã ngăn chặn, phát hiện, giới hạn hoặc phục hồi sự cố. Một kiểm soát có thể hoạt động đúng nhưng không được thiết kế để ngăn loại sự kiện vừa xảy ra; khi đó cần đánh giá xem có khoảng trống trong thiết kế rủi ro hay không.

## 10. Phân biệt incident severity và risk rating

Mức độ nghiêm trọng của incident mô tả hậu quả của một sự kiện đã xảy ra theo tiêu chí ứng phó. Risk rating đánh giá khả năng một kịch bản xảy ra trong tương lai và tác động nếu xảy ra, có xét đến kiểm soát.

| Khía cạnh | Incident severity | Risk rating |
|---|---|---|
| Đối tượng | Sự kiện đã xảy ra | Kịch bản có thể xảy ra |
| Thời điểm | Trong quá trình ứng phó và phục hồi | Trong quản trị liên tục |
| Cơ sở | Tác động quan sát được, phạm vi, thời gian, nghĩa vụ | Likelihood, impact, controls và bối cảnh |
| Mục tiêu | Điều phối phản ứng và ưu tiên nguồn lực | Quyết định xử lý và chấp nhận rủi ro |
| Thay đổi | Có thể tăng/giảm khi biết thêm về incident | Có thể thay đổi khi threat, exposure hoặc controls đổi |

Một incident có severity cao không tự động có nghĩa mọi risk liên quan đều có mức cao nhất trong dài hạn. Ngược lại, một near miss có tác động thực tế nhỏ vẫn có thể cho thấy một kịch bản có hậu quả tiềm tàng rất lớn và cần ưu tiên cao.

Cần ghi cả severity của incident và risk rating trong các trường riêng, cùng căn cứ đánh giá.

## 11. Đánh giá likelihood sau sự cố

Sự cố đã xảy ra cung cấp dữ liệu mới về khả năng khai thác hoặc thất bại kiểm soát. Tuy nhiên, một lần xảy ra không đủ để suy ra xác suất chính xác cho mọi thời kỳ tương lai.

Các yếu tố cần xem xét:

- Sự kiện có thể lặp lại với điều kiện hiện tại không?
- Lỗ hổng hoặc nguyên nhân có còn tồn tại ở hệ thống khác không?
- Tác nhân có còn khả năng và động cơ không?
- Có exploit hoặc phương thức tấn công dễ tiếp cận không?
- Kiểm soát nào đã được cải thiện sau sự cố?
- Phạm vi phơi lộ có thay đổi không?
- Có xu hướng hoặc sự cố tương tự trong quá khứ không?
- Có phụ thuộc nhà cung cấp hoặc thành phần chung không?
- Mức độ phát hiện và phản ứng có đủ nhanh không?

Nếu dùng thang định tính, cần định nghĩa tiêu chí cho từng mức và áp dụng nhất quán. Nếu dùng dữ liệu định lượng, cần nêu mẫu, thời kỳ, giả định và giới hạn. Không nên lấy số incident trong một khoảng ngắn làm xác suất mà không xem xét mức độ phơi lộ và thay đổi kiểm soát.

## 12. Đánh giá impact và mức độ trọng yếu

Impact cần phản ánh nhiều loại hậu quả, không chỉ chi phí trực tiếp.

Các chiều tác động:

- Tính bí mật, toàn vẹn và sẵn sàng của thông tin.
- An toàn khách hàng, nhân viên hoặc người sử dụng.
- Gián đoạn quy trình và dịch vụ trọng yếu.
- Tổn thất tài chính và chi phí phục hồi.
- Nghĩa vụ pháp lý, hợp đồng và quản lý.
- Quyền riêng tư và quyền của chủ thể dữ liệu.
- Uy tín, niềm tin và quan hệ khách hàng.
- Tác động đến nhà cung cấp và đối tác.
- Khả năng lan truyền sang các hệ thống khác.
- Khả năng phục hồi và thời gian gián đoạn.

Một incident có thể ảnh hưởng nhỏ về số lượng bản ghi nhưng rất trọng yếu nếu dữ liệu liên quan đến nhóm nhạy cảm hoặc tài khoản đặc quyền. Cần xem xét cả quy mô và bản chất tác động.

Mức impact trong risk register cần phản ánh hậu quả tiềm tàng của kịch bản tương lai. Hậu quả thực tế của incident là bằng chứng quan trọng nhưng không phải giới hạn tối đa của tác động có thể xảy ra.

## 13. Inherent risk, current risk và residual risk

Cần định nghĩa rõ trạng thái rủi ro để tránh so sánh sai.

- **Inherent risk:** mức rủi ro khi chưa tính đến hiệu lực của kiểm soát.
- **Current risk:** mức rủi ro hiện tại sau khi xét các kiểm soát đang tồn tại và đã được xác minh.
- **Residual risk:** mức rủi ro còn lại sau khi các biện pháp xử lý dự kiến hoặc đã triển khai được đánh giá theo quy ước của tổ chức.

Một số tổ chức dùng residual risk để chỉ rủi ro sau kiểm soát hiện hữu; tổ chức khác dùng để chỉ mức còn lại sau treatment. Cần quy định rõ thuật ngữ trong phương pháp đánh giá và không thay đổi cách hiểu giữa các hồ sơ.

Ví dụ, trước sự cố, một ứng dụng có rủi ro truy cập trái phép do quyền rộng. Sau sự cố, tổ chức đã thu hồi tài khoản bị xâm phạm và bật giám sát bổ sung. Đây là thay đổi trong current risk. Khi hoàn tất phân quyền lại, MFA, rà soát quyền và kiểm thử, residual risk có thể giảm thêm nếu bằng chứng xác nhận biện pháp hoạt động.

Không được giảm risk score chỉ vì action được đánh dấu hoàn thành. Cần xác minh trạng thái thực tế và hiệu lực của kiểm soát.

## 14. Xác định kiểm soát hiện hữu và biện pháp bù đắp

Risk record cần ghi kiểm soát đang tồn tại và bằng chứng chứng minh chúng hoạt động. Không nên chỉ liệt kê tên chính sách hoặc công cụ.

Mỗi kiểm soát nên có:

- Mục tiêu kiểm soát.
- Phạm vi tài sản và người dùng.
- Chủ sở hữu.
- Tần suất hoặc điều kiện kích hoạt.
- Cách thực hiện.
- Bằng chứng vận hành.
- Kết quả kiểm tra gần nhất.
- Ngoại lệ và giới hạn.
- Quan hệ với kịch bản rủi ro.

Biện pháp bù đắp có thể giảm một phần khả năng hoặc tác động trong khi biện pháp dài hạn chưa hoàn tất. Ví dụ, nếu chưa thể vá một hệ thống cũ, tổ chức có thể cô lập mạng, giới hạn quyền, tăng giám sát và đặt thời hạn thay thế. Cần đánh giá xem biện pháp bù đắp có thực sự làm giảm risk exposure hay chỉ chuyển rủi ro sang quy trình khác.

## 15. Đối chiếu với risk appetite và tolerance

Risk appetite thể hiện mức và loại rủi ro tổ chức sẵn sàng theo đuổi hoặc duy trì để đạt mục tiêu. Risk tolerance mô tả giới hạn hoặc mức biến động có thể chấp nhận trong một phạm vi cụ thể.

Sau sự cố, cần xem xét:

- Rủi ro hiện tại có vượt khẩu vị không?
- Có ngưỡng bắt buộc hoặc giới hạn pháp lý không?
- Tổ chức có thể duy trì dịch vụ với kiểm soát hiện tại không?
- Có cần giảm phạm vi, tạm dừng chức năng hoặc ngừng dịch vụ không?
- Ai có thẩm quyền chấp nhận residual risk?
- Quyết định có thời hạn và điều kiện rà soát không?

Nếu rủi ro vượt khẩu vị, cần có hành động giảm thiểu hoặc quyết định leo thang. Không nên hạ mức rủi ro trên giấy để đưa vào ngưỡng. Chấp nhận rủi ro cũng không miễn trừ nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc.

## 16. Chọn phương án xử lý rủi ro

Các phương án phổ biến gồm:

| Phương án | Mục tiêu | Ví dụ sau sự cố |
|---|---|---|
| Mitigate | Giảm likelihood hoặc impact | Bổ sung MFA, phân đoạn mạng, vá lỗi, tăng giám sát |
| Avoid | Loại bỏ hoạt động tạo rủi ro | Tắt API hoặc chức năng không còn cần thiết |
| Transfer/share | Chia sẻ một phần hậu quả hoặc trách nhiệm | Bổ sung điều khoản hợp đồng và bảo hiểm phù hợp |
| Accept | Chấp nhận residual risk theo thẩm quyền | Chấp nhận có thời hạn với kiểm soát bù đắp |
| Contain | Giới hạn phạm vi trong khi điều tra hoặc khắc phục | Cô lập hệ thống hoặc thu hồi quyền |

Một risk record có thể có nhiều hành động phối hợp. Ví dụ, tổ chức vừa vá lỗ hổng, vừa cải thiện giám sát, vừa thay đổi điều khoản với nhà cung cấp. Cần chỉ rõ hành động nào tác động đến likelihood, hành động nào giảm impact và hành động nào cải thiện khả năng phát hiện hoặc phục hồi.

## 17. Giao risk owner và action owner

Risk owner chịu trách nhiệm bảo đảm rủi ro được đánh giá và quản lý theo thẩm quyền. Action owner chịu trách nhiệm thực hiện một hành động cụ thể. Hai vai trò có thể thuộc các cá nhân hoặc đơn vị khác nhau.

Risk owner cần:

- Hiểu mục tiêu và tài sản bị ảnh hưởng.
- Xác nhận kịch bản và mức rủi ro.
- Chọn hoặc đề xuất phương án xử lý.
- Theo dõi hành động và residual risk.
- Trình phê duyệt khi vượt thẩm quyền.
- Bảo đảm hồ sơ được cập nhật.

Action owner cần:

- Xác định cách triển khai và nguồn lực.
- Hoàn thành theo thời hạn.
- Cung cấp bằng chứng.
- Thông báo khi có trở ngại.
- Hỗ trợ kiểm thử và xác minh hiệu lực.

Không nên giao rủi ro cho một nhóm chung chung như “IT” mà không có người chịu trách nhiệm cụ thể. Người phê duyệt chấp nhận rủi ro phải có thẩm quyền phù hợp và không mặc nhiên là action owner.

## 18. Lập kế hoạch hành động khắc phục

Hành động cần gắn với nguyên nhân và mục tiêu kiểm soát. Một danh sách công việc không giải thích được vì sao hành động sẽ giảm rủi ro sẽ khó đánh giá hiệu quả.

Mỗi action nên có:

- Action ID và Risk ID.
- Finding hoặc incident liên quan.
- Mô tả vấn đề cần giải quyết.
- Kết quả mong đợi.
- Phạm vi tài sản.
- Chủ sở hữu và người phê duyệt.
- Thời hạn và mốc trung gian.
- Nguồn lực và phụ thuộc.
- Biện pháp tạm thời.
- Bằng chứng hoàn thành.
- Phương pháp xác minh.
- Tiêu chí đóng và ngày rà soát.

Ví dụ, “đào tạo lại nhân viên” có thể chưa đủ nếu nguyên nhân là quy trình phê duyệt không có bước xác minh độc lập. Hành động cần xử lý thiết kế quy trình, công cụ và trách nhiệm, đồng thời có cách kiểm tra việc áp dụng.

## 19. Phân biệt containment, corrective action và preventive action

Ba loại hành động thường xuất hiện sau sự cố:

- **Containment:** hành động tức thời nhằm giới hạn sự cố đang diễn ra hoặc ngăn phạm vi lan rộng.
- **Corrective action:** hành động xử lý nguyên nhân của sai lệch hoặc sự cố đã xảy ra.
- **Preventive action:** hành động giảm khả năng xuất hiện kịch bản tương tự ở phạm vi khác.

Ví dụ, khóa tài khoản bị xâm phạm là containment. Sửa quy trình cấp quyền và bổ sung xác thực mạnh là corrective action. Đối soát toàn bộ tài khoản đặc quyền ở các hệ thống khác để phát hiện cùng điểm yếu là preventive action.

Một hành động có thể phục vụ nhiều mục tiêu, nhưng hồ sơ cần ghi rõ mục đích và bằng chứng. Không nên coi containment đã hoàn tất đồng nghĩa nguyên nhân gốc đã được xử lý.

## 20. Liên kết incident, risk, finding và action

Các hồ sơ nên dùng định danh ổn định để truy xuất hai chiều.

Ví dụ quan hệ:

~~~text
INC-2026-014
  ├── FIND-2026-031: Quyền truy cập hỗ trợ quá rộng
  ├── FIND-2026-032: Thiếu xác minh phiên quản trị
  ├── RISK-2026-018: Truy cập trái phép qua tài khoản bên thứ ba
  │     ├── ACT-2026-081: Giới hạn quyền theo thời gian
  │     ├── ACT-2026-082: Bắt buộc MFA và giám sát phiên
  │     └── ACT-2026-083: Rà soát các tài khoản hỗ trợ khác
  └── PROB-2026-009: Quy trình quản lý truy cập nhà cung cấp thiếu bước tái xác nhận
~~~

Một incident có thể liên quan đến risk record đã tồn tại. Khi đó, nên cập nhật bằng chứng, likelihood, impact, controls và action của risk hiện hữu thay vì tạo hồ sơ trùng. Nếu phát hiện kịch bản mới khác biệt đáng kể, tạo risk record mới và liên kết với incident.

Không nên sao chép toàn bộ nội dung điều tra vào mọi hồ sơ. Hãy lưu tham chiếu, tóm tắt cần thiết và quyền truy cập đến nguồn gốc để tránh sai lệch phiên bản.

## 21. Tránh trùng lặp và quản lý risk aggregation

Một sự cố có thể tạo nhiều risk record gần giống nhau ở các nhóm hoặc hệ thống khác nhau. Trùng lặp làm sai số liệu, phân tán trách nhiệm và gây khó khăn khi tổng hợp.

Trước khi tạo mới, kiểm tra:

- Kịch bản có cùng nguyên nhân và hậu quả không?
- Tài sản và phạm vi có giao nhau không?
- Có risk ID hiện hữu phù hợp không?
- Owner và treatment có thể quản lý chung không?
- Đây là một rủi ro cấp hệ thống hay nhiều rủi ro riêng?
- Có quan hệ phụ thuộc hoặc nguyên nhân chung không?

Risk aggregation giúp nhìn tác động tổng thể khi nhiều rủi ro cùng ảnh hưởng một mục tiêu. Không nên cộng cơ học các điểm rủi ro nếu thang đo không cho phép. Cần xem xét tương quan, phụ thuộc, kịch bản chung và nguy cơ một sự kiện gây nhiều hậu quả.

Có thể giữ risk record riêng cho từng tài sản nhưng liên kết với một risk theme hoặc enterprise risk để báo cáo cấp tổ chức.

## 22. Đánh giá rủi ro lan rộng sau sự cố

Một sự cố tại một tài sản có thể là dấu hiệu của điểm yếu phổ biến. Cần xác định liệu nguyên nhân có tồn tại ở hệ thống khác hay không.

Ví dụ:

- Một máy chủ chưa vá có thể cho thấy quy trình patch management thiếu bao phủ.
- Một tài khoản nhà cung cấp quá quyền có thể cho thấy mô hình quản lý vendor access chưa chuẩn.
- Một bucket công khai có thể cho thấy policy-as-code hoặc cloud guardrail thiếu hiệu lực.
- Một API thiếu authorization có thể cho thấy mẫu thiết kế hoặc thư viện dùng chung có lỗi.
- Một khóa mã hóa bị lộ có thể ảnh hưởng nhiều dịch vụ dùng chung secret store.

Cần xác định tổng thể có khả năng bị ảnh hưởng, phương pháp kiểm tra, kết quả, ngoại lệ và phần chưa xác minh. Không nên suy rộng một phát hiện cho toàn bộ tổ chức nếu chưa có bằng chứng; cũng không nên coi sự cố là cá biệt trước khi kiểm tra phạm vi tương tự.

## 23. Cập nhật risk register theo trạng thái

Một risk record cần có trạng thái rõ để người dùng hiểu đang ở giai đoạn nào.

Các trạng thái gợi ý:

| Trạng thái | Ý nghĩa |
|---|---|
| Identified | Rủi ro mới được ghi nhận, đang xác minh |
| Assessed | Đã xác định kịch bản và đánh giá ban đầu |
| Treatment planned | Đã có phương án và hành động |
| In progress | Hành động đang được triển khai |
| Pending validation | Hành động báo hoàn tất, chờ xác minh hiệu lực |
| Accepted | Residual risk được chấp nhận đúng thẩm quyền và điều kiện |
| Monitored | Kiểm soát và rủi ro đang được theo dõi |
| Closed | Đủ điều kiện đóng theo tiêu chí đã xác định |
| Reopened | Có bằng chứng mới hoặc kiểm soát suy giảm khiến cần đánh giá lại |

Trạng thái phải phản ánh thực tế. “Closed” không nên chỉ có nghĩa ticket hành động đã hoàn tất. Nếu rủi ro vẫn tồn tại nhưng được chấp nhận, dùng trạng thái phù hợp và giữ ngày hết hạn, điều kiện rà soát.

## 24. Xác minh hiệu lực hành động và điều kiện đóng

Sau khi action owner báo hoàn thành, risk owner hoặc người xác minh phù hợp cần kiểm tra kết quả.

Các cách xác minh:

- Kiểm tra cấu hình hoặc phiên bản thực tế.
- Thử nghiệm kiểm soát theo tình huống.
- Đối chiếu log trước và sau.
- Kiểm tra mẫu tài khoản hoặc giao dịch.
- Tái quét lỗ hổng.
- Kiểm thử khôi phục hoặc failover.
- Xác minh quyền truy cập và phê duyệt.
- Rà soát tài liệu và hồ sơ vận hành.
- Theo dõi trong một khoảng thời gian để xác nhận kiểm soát ổn định.

Tiêu chí đóng nên được định nghĩa trước. Ví dụ, không chỉ “đã bật MFA” mà còn xác minh phạm vi tài khoản, ngoại lệ, cách thu hồi phiên và báo cáo cấu hình.

Nếu hành động chưa hiệu quả, cần giữ risk record mở, cập nhật residual risk và tạo hành động bổ sung. Không được giảm mức rủi ro chỉ dựa trên cam kết hoặc ảnh chụp cấu hình đơn lẻ nếu mục tiêu cần chứng minh vận hành liên tục.

## 25. Chấp nhận residual risk sau sự cố

Sau xử lý, một phần rủi ro có thể còn tồn tại do giới hạn công nghệ, phụ thuộc nhà cung cấp, chi phí hoặc thời gian chuyển đổi. Chấp nhận cần có căn cứ, thẩm quyền và thời hạn.

Hồ sơ chấp nhận nên ghi:

- Risk ID và kịch bản.
- Mức rủi ro hiện tại và residual risk.
- Nguyên nhân chưa thể xử lý triệt để.
- Các phương án đã xem xét.
- Kiểm soát bù đắp và bằng chứng.
- Tác động nếu sự kiện tái diễn.
- Người chịu trách nhiệm.
- Người phê duyệt và căn cứ thẩm quyền.
- Thời hạn hoặc ngày rà soát.
- Trigger buộc xem xét lại.

Không nên để người trực tiếp sở hữu hành động tự phê duyệt ngoại lệ vượt thẩm quyền. Nếu rủi ro vượt khẩu vị, cần leo thang để giảm phạm vi, dừng chức năng hoặc quyết định theo cơ chế quản trị phù hợp.

## 26. Theo dõi hành động quá hạn và ngoại lệ

Hành động quá hạn có thể làm residual risk cao hơn đánh giá ban đầu, đặc biệt khi biện pháp tạm thời suy giảm hoặc bối cảnh thay đổi.

Cần theo dõi:

- Action owner và risk owner.
- Ngày đến hạn và số ngày quá hạn.
- Lý do chậm.
- Phụ thuộc và nguồn lực còn thiếu.
- Hiệu lực của biện pháp tạm thời.
- Tác động nếu chưa hoàn tất.
- Ngày phê duyệt gia hạn.
- Cấp escalation và quyết định.

Gia hạn cần có đánh giá lại rủi ro, không chỉ cập nhật ngày. Nếu action quá hạn nhiều lần, cần xem xét liệu kế hoạch có khả thi, owner có đủ nguồn lực hoặc biện pháp xử lý có cần thay đổi.

Ngoại lệ hết hạn phải được tự động hoặc thủ công đưa vào danh sách cần rà soát. Không nên mặc định ngoại lệ tiếp tục có hiệu lực nếu không có phê duyệt mới.

## 27. Tích hợp với quản trị sự cố và problem management

Risk register nên là một phần của luồng quản trị, không phải kho dữ liệu tách biệt.

Tích hợp có thể gồm:

- Incident management tạo tham chiếu sang risk record.
- Problem management quản lý nguyên nhân gốc và lỗi lặp lại.
- Vulnerability management theo dõi điểm yếu và bản vá.
- Change management kiểm soát thay đổi để xử lý risk.
- IAM ghi nhận quyền liên quan đến sự cố.
- Vendor management theo dõi cam kết và rủi ro bên thứ ba.
- Business continuity quản lý khả năng duy trì và phục hồi.
- Compliance theo dõi nghĩa vụ và thời hạn.
- Audit theo dõi phát hiện và bằng chứng.
- SDLC đưa bài học vào yêu cầu, thiết kế và kiểm thử.

Cần thống nhất định danh và trường dữ liệu tối thiểu để các hệ thống trao đổi được. Tích hợp không nhất thiết phải là một nền tảng duy nhất; có thể dùng liên kết và quy tắc đồng bộ nếu có owner và kiểm soát chất lượng dữ liệu.

## 28. Báo cáo cho lãnh đạo và hội đồng quản trị

Báo cáo cần tập trung vào quyết định, xu hướng và mức rủi ro còn lại thay vì chỉ liệt kê số incident.

Nội dung nên có:

- Rủi ro mới hoặc tăng mức sau sự cố.
- Rủi ro vượt khẩu vị hoặc ngưỡng.
- Kịch bản có thể ảnh hưởng nhiều dịch vụ.
- Nguyên nhân gốc mang tính hệ thống.
- Hành động trọng yếu và tiến độ.
- Hành động quá hạn và lý do.
- Ngoại lệ và residual risk được chấp nhận.
- Kiểm soát chưa được xác minh.
- Sự cố lặp lại và xu hướng.
- Quyết định, nguồn lực hoặc hỗ trợ cần từ lãnh đạo.

Báo cáo cần phân biệt sự kiện thực tế với đánh giá tương lai. Không nên dùng số lượng incident làm đại diện duy nhất cho mức rủi ro; số incident tăng có thể phản ánh khả năng phát hiện tốt hơn, còn số incident giảm có thể do thiếu giám sát.

## 29. Chỉ số và KRI sau sự cố

Chỉ số nên đo chất lượng chuyển hóa sự cố thành quản trị rủi ro và hiệu lực xử lý.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Incident-to-risk linkage rate | Tỷ lệ incident trọng yếu có đánh giá risk liên quan | Cần định nghĩa incident thuộc phạm vi |
| Post-incident risk review time | Thời gian từ incident đến đánh giá risk | Phân nhóm theo severity và complexity |
| Root cause action completion | Tỷ lệ hành động xử lý nguyên nhân hoàn tất | Cần xác minh hiệu lực |
| Recurrence rate | Tỷ lệ sự cố lặp lại cùng kịch bản hoặc nguyên nhân | Cần taxonomy nhất quán |
| Overdue risk actions | Số hành động rủi ro quá hạn | Xem mức độ và tuổi tồn đọng |
| Residual risk above appetite | Số risk record vượt khẩu vị | Theo dõi quyết định và escalation |
| Risk acceptance expiry | Số ngoại lệ sắp hoặc đã hết hạn | Không tự gia hạn |
| Remediation validation pass rate | Tỷ lệ hành động đạt kiểm tra xác minh | Nêu phạm vi và phương pháp |
| Cross-system exposure coverage | Tỷ lệ hệ thống tương tự đã được rà soát | Phản ánh phạm vi lan rộng |
| Evidence completeness | Tỷ lệ hồ sơ có đủ liên kết và bằng chứng | Định nghĩa trường bắt buộc |

Mỗi chỉ số cần có công thức, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động khi vượt ngưỡng. Không nên tối ưu chỉ số bằng cách tạo risk record ít hơn hoặc đóng hồ sơ nhanh hơn mà không nâng chất lượng xử lý.

## 30. Vai trò và trách nhiệm

Quản trị risk register sau sự cố cần phối hợp nhiều chức năng.

| Vai trò | Trách nhiệm |
|---|---|
| Incident manager | Điều phối ứng phó và bảo đảm hồ sơ sự cố đầy đủ |
| Investigation/forensics lead | Phân tích phạm vi, bằng chứng và nguyên nhân |
| Risk owner | Chịu trách nhiệm đánh giá và quản lý kịch bản rủi ro |
| Action owner | Triển khai hành động được giao |
| Asset/service owner | Xác nhận tài sản, mức trọng yếu và tác động |
| Control owner | Xác nhận thiết kế và vận hành kiểm soát |
| Security governance/risk team | Phương pháp đánh giá, taxonomy, appetite và tổng hợp |
| Legal/privacy/compliance | Đánh giá nghĩa vụ và yêu cầu thông báo/lưu giữ |
| Vendor owner | Phối hợp nhà cung cấp và theo dõi cam kết |
| Business owner | Đánh giá tác động nghiệp vụ và ưu tiên |
| Approver | Phê duyệt treatment hoặc risk acceptance theo thẩm quyền |
| Internal audit | Đánh giá độc lập theo kế hoạch và phạm vi |

Cần phân biệt người điều tra incident với người sở hữu rủi ro dài hạn. Điều tra viên cung cấp dữ kiện; risk owner chịu trách nhiệm quản trị kịch bản và theo dõi. Có thể cùng một đơn vị tham gia nhưng vai trò phải được xác định rõ.

## 31. Mẫu cấu trúc risk record

Một risk record sau sự cố có thể dùng cấu trúc như sau:

~~~yaml
risk_id: RISK-2026-018
title: Truy cập trái phép qua tài khoản hỗ trợ bên thứ ba
source:
  incident_id: INC-2026-014
  finding_ids:
    - FIND-2026-031
  problem_id: PROB-2026-009
scenario:
  cause: Tài khoản hỗ trợ có quyền rộng và thiếu kiểm soát phiên
  event: Tài khoản bị sử dụng trái phép để truy cập CRM
  consequence: Lộ dữ liệu khách hàng và gián đoạn dịch vụ
assets:
  - CRM
  - customer-data
risk_owner: crm_service_owner
inherent_risk:
  likelihood: High
  impact: High
current_controls:
  - MFA
  - session_logging
treatment:
  strategy: Mitigate
  actions:
    - ACT-2026-081
    - ACT-2026-082
residual_risk:
  likelihood: Medium
  impact: High
  status: Pending validation
acceptance:
  approver: null
  expiry_date: null
review_date: 2027-01-15
~~~

Đây là ví dụ minh họa về nội dung, không phải schema bắt buộc. Tổ chức cần chuẩn hóa trường, giá trị cho phép, cách biểu diễn mức rủi ro và quy tắc xử lý dữ liệu thiếu. Không ghi thông tin nhạy cảm của điều tra vào trường mở nếu risk register có phạm vi người đọc rộng hơn incident record.

## 32. Bảo vệ bằng chứng và thông tin nhạy cảm

Risk register có thể chứa thông tin về lỗ hổng, điểm yếu kiểm soát, tài sản trọng yếu và khả năng bị khai thác. Cần phân loại và kiểm soát quyền truy cập.

Nguyên tắc:

- Chỉ lưu tóm tắt cần thiết trong risk record.
- Liên kết đến incident evidence trong kho được bảo vệ.
- Giới hạn quyền xem chi tiết kỹ thuật và dữ liệu cá nhân.
- Ghi nhận nguồn, timestamp và người cung cấp bằng chứng.
- Bảo vệ audit trail khỏi sửa đổi trái phép.
- Lưu theo thời hạn và legal hold khi áp dụng.
- Ghi rõ phiên bản đánh giá và lịch sử thay đổi.
- Không đưa bí mật, credential hoặc dữ liệu điều tra không cần thiết vào báo cáo rộng.

Khi cập nhật risk score hoặc trạng thái, cần ghi người thay đổi, ngày giờ, lý do và bằng chứng. Lịch sử giúp người rà soát hiểu vì sao đánh giá thay đổi theo thời gian.

## 33. Ví dụ thực hành: Rủi ro sau sự cố chiếm quyền tài khoản

Một tổ chức phát hiện tài khoản của nhân viên hỗ trợ bị sử dụng trái phép để truy cập CRM. Tài khoản đã bị khóa và phiên đăng nhập bị thu hồi. Điều tra cho thấy tài khoản có quyền truy cập nhiều nhóm khách hàng, MFA không được áp dụng cho một đường truy cập cũ và log phiên chưa đầy đủ.

**Incident record:** ghi thời gian phát hiện, phạm vi truy cập, dữ liệu liên quan, hành động cô lập và kết quả điều tra.

**Findings:** ghi nhận quyền truy cập quá rộng, thiếu MFA ở đường truy cập cũ và thiếu giám sát phiên.

**Risk statement:** do quyền hỗ trợ rộng và xác thực/giám sát chưa đầy đủ, tài khoản hỗ trợ có thể tiếp tục bị sử dụng trái phép để truy cập dữ liệu khách hàng, dẫn đến lộ dữ liệu và ảnh hưởng dịch vụ.

**Đánh giá:** xác định các tài khoản hỗ trợ tương tự, mức độ phơi lộ, dữ liệu và hệ thống liên quan. Đánh giá likelihood sau khi đã khóa tài khoản nhưng trước khi xử lý các tài khoản khác.

**Treatment:** thu hẹp quyền theo nhiệm vụ, bắt buộc MFA, dùng truy cập có thời hạn, giám sát phiên và rà soát toàn bộ tài khoản hỗ trợ.

**Validation:** kiểm tra phạm vi tài khoản, cấu hình, log và thử nghiệm quy trình cấp/thu hồi. Sau xác minh, cập nhật current risk và residual risk.

**Liên kết:** risk record tham chiếu incident, findings, problem và actions; không sao chép toàn bộ bằng chứng điều tra vào register.

## 34. Ví dụ thực hành: Rủi ro cấu hình cloud sau sự cố lộ dữ liệu

Một bucket lưu trữ dữ liệu được phát hiện có quyền truy cập công khai ngoài dự kiến. Tổ chức đã chuyển bucket về private và kiểm tra log, nhưng điều tra cho thấy nhiều nhóm dự án có quyền thay đổi cấu hình mà không có kiểm tra tự động.

Risk record cần phản ánh kịch bản rộng hơn bucket cụ thể: do quyền thay đổi cấu hình rộng và thiếu guardrail, tài nguyên lưu trữ khác có thể bị mở công khai, dẫn đến lộ dữ liệu nhạy cảm.

Các hành động có thể gồm:

- Kiểm tra toàn bộ tài nguyên lưu trữ trong phạm vi.
- Chuẩn hóa baseline và policy-as-code.
- Giới hạn quyền thay đổi cấu hình.
- Cảnh báo khi tài nguyên chuyển sang public.
- Đối soát log và bằng chứng thay đổi.
- Kiểm thử guardrail trong pipeline.
- Xác minh hiệu lực trên các môi trường.

Risk owner cần đánh giá phạm vi đã rà soát, ngoại lệ còn tồn tại và khả năng tái diễn. Chỉ khi guardrail được triển khai và xác minh trên phạm vi phù hợp mới có cơ sở giảm residual risk.

## 35. Những sai lầm thường gặp

- Sao chép nguyên incident report vào risk register.
- Nhầm incident severity với risk rating.
- Chỉ ghi điểm yếu mà không mô tả sự kiện và hậu quả.
- Coi containment là xử lý xong nguyên nhân gốc.
- Gán nguyên nhân cho cá nhân mà không phân tích quy trình và thiết kế.
- Tạo risk record trùng cho cùng một kịch bản.
- Không rà soát hệ thống tương tự sau khi phát hiện một điểm yếu.
- Giảm risk score khi action mới chỉ được lên kế hoạch.
- Không phân biệt current risk với residual risk.
- Không giao risk owner và action owner rõ ràng.
- Chấp nhận ngoại lệ không có thời hạn hoặc thẩm quyền.
- Đóng risk record khi chưa xác minh hiệu lực.
- Không liên kết incident, finding, problem và action.
- Lưu quá nhiều thông tin nhạy cảm trong register.
- Báo cáo số incident mà không chỉ ra rủi ro và quyết định cần thiết.

## 36. Danh sách tự rà soát risk register sau sự cố

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Incident và phạm vi điều tra có được xác định không? | Incident ID, timeline và scope |
| Tài sản, dữ liệu và quy trình bị ảnh hưởng đã rõ chưa? | Asset inventory, data flow và service owner |
| Sự kiện đã xảy ra được tách khỏi kịch bản tương lai chưa? | Incident facts và risk statement riêng |
| Nguyên nhân gốc và yếu tố góp phần có bằng chứng không? | RCA, log, phỏng vấn và kiểm tra |
| Kiểm soát đã được đánh giá theo design/implementation/operation chưa? | Control evidence và failure analysis |
| Risk statement có đủ cause-event-consequence không? | Kịch bản và tài sản bị ảnh hưởng |
| Likelihood và impact có căn cứ không? | Thang đo, dữ liệu, giả định và rationale |
| Incident severity có được lưu riêng không? | Incident classification và risk rating |
| Current và residual risk được định nghĩa rõ không? | Methodology và trạng thái kiểm soát |
| Risk appetite và tolerance đã được đối chiếu chưa? | Threshold, escalation và approval |
| Có risk owner và action owner không? | Ownership record |
| Actions có xử lý nguyên nhân không? | Treatment plan, due date và acceptance criteria |
| Các hệ thống tương tự đã được rà soát chưa? | Scope review và kết quả |
| Incident, finding, problem và action đã liên kết chưa? | ID references và traceability |
| Hành động đã được xác minh hiệu lực chưa? | Retest, log, configuration check và sign-off |
| Residual risk có được chấp nhận đúng thẩm quyền không? | Approval, expiry và review date |
| Bằng chứng được bảo vệ và truy xuất không? | Evidence ID, access control và audit trail |
| Báo cáo có thể hiện xu hướng và quyết định cần thiết không? | KRI, overdue actions và management report |

## 37. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vai trò của risk register sau sự cố trong Incident governance.
2. Phân biệt incident record, finding, problem, risk, action và risk acceptance.
3. Chuyển sự kiện thực tế thành kịch bản rủi ro có nguyên nhân, sự kiện và hậu quả.
4. Phân tích nguyên nhân gốc, yếu tố góp phần và hiệu lực kiểm soát.
5. Phân biệt incident severity với likelihood, impact và risk rating.
6. Đánh giá inherent, current và residual risk theo phương pháp đã định nghĩa.
7. Đối chiếu rủi ro với risk appetite và tolerance.
8. Lựa chọn treatment, giao owner và xác định bằng chứng xác minh.
9. Liên kết các hồ sơ và tránh trùng lặp khi tổng hợp rủi ro.
10. Theo dõi action quá hạn, ngoại lệ và risk acceptance.
11. Báo cáo xu hướng, rủi ro hệ thống và quyết định cần từ lãnh đạo.

Risk register sau sự cố biến những gì tổ chức đã học được từ sự kiện thực tế thành trách nhiệm quản trị có thể theo dõi. Khi kịch bản rủi ro được mô tả rõ, nguyên nhân và kiểm soát được đánh giá bằng bằng chứng, hành động có owner và tiêu chí xác minh, còn residual risk được chấp nhận đúng thẩm quyền, tổ chức có thể giảm khả năng tái diễn và cải thiện khả năng giải trình trong toàn bộ hệ thống quản trị rủi ro.
