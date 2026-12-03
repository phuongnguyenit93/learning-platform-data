# Định hướng trách nhiệm bảo mật

Trong chương **Mục tiêu governance**, định hướng trách nhiệm bảo mật xác định ai có nghĩa vụ thực hiện công việc, ai chịu trách nhiệm cuối cùng về kết quả và ai có quyền phê duyệt quyết định liên quan đến an toàn thông tin. Phân định rõ những vai trò này giúp tổ chức biến mục tiêu quản trị thành hành động có người phụ trách, có thẩm quyền và có bằng chứng.

Trong module **SECURITY_GOVERNANCE_RISK**, người học thực hành quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động đến lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Những quyết định đó cần gắn với chủ sở hữu phù hợp. Tổ chức cũng cần xây dựng chính sách, phân định trách nhiệm và lưu bằng chứng để hỗ trợ quyết định quản trị và hoạt động kiểm toán.

## 1. Vì sao phải phân định trách nhiệm?

Một rủi ro có thể được nhiều nhóm cùng phát hiện và xử lý, nhưng tổ chức vẫn cần xác định rõ người chịu trách nhiệm cuối cùng. Nếu không, các tình huống thường gặp là:

- Bộ phận an ninh thông tin phát hiện rủi ro nhưng đơn vị nghiệp vụ cho rằng việc xử lý thuộc về bộ phận CNTT.
- Nhóm vận hành triển khai biện pháp kiểm soát nhưng không có người có thẩm quyền chấp nhận chi phí, thời gian gián đoạn hoặc rủi ro còn lại.
- Chính sách quy định một yêu cầu nhưng không chỉ rõ ai triển khai, ai giám sát và ai xác nhận việc tuân thủ.
- Khi kiểm toán yêu cầu bằng chứng, các nhóm không xác định được ai phải cung cấp hồ sơ hoặc ai phê duyệt ngoại lệ.

Phân định trách nhiệm giúp tổ chức:

1. Gắn mỗi rủi ro quan trọng với một chủ sở hữu có đủ thẩm quyền và hiểu biết về hoạt động chịu ảnh hưởng.
2. Xác định người thực hiện biện pháp kiểm soát, người phê duyệt và người giám sát.
3. Đưa quyết định vượt thẩm quyền hoặc vượt khẩu vị rủi ro lên cấp quản trị phù hợp.
4. Duy trì dấu vết có thể kiểm tra về quyết định, hành động, phê duyệt và kết quả.
5. Tránh bỏ sót công việc hoặc phụ thuộc vào một cá nhân mà không có phương án thay thế.

Trách nhiệm bảo mật vì vậy là một phần của quản trị tổ chức. Bộ phận an ninh thông tin có thể hướng dẫn phương pháp và cung cấp chuyên môn, nhưng chủ sở hữu hoạt động vẫn phải chịu trách nhiệm về rủi ro phát sinh từ hoạt động đó trong phạm vi được giao.

## 2. Phân biệt trách nhiệm, trách nhiệm giải trình và thẩm quyền

Ba khái niệm này liên quan chặt chẽ nhưng không đồng nghĩa:

- **Trách nhiệm thực hiện (responsibility):** nghĩa vụ tiến hành một công việc cụ thể, chẳng hạn cấu hình mã hóa, rà soát quyền truy cập hoặc cập nhật hồ sơ rủi ro.
- **Trách nhiệm giải trình (accountability):** nghĩa vụ trả lời về kết quả cuối cùng và bảo đảm công việc đạt mục tiêu. Vai trò này thường gắn với quyền quyết định, phê duyệt hoặc phân bổ nguồn lực.
- **Thẩm quyền (authority):** quyền đưa ra quyết định trong một phạm vi xác định, chẳng hạn phê duyệt chính sách, cấp ngân sách, chấp nhận rủi ro còn lại hoặc cho phép một ngoại lệ.

Một người có thể trực tiếp thực hiện công việc mà không có thẩm quyền chấp nhận rủi ro. Ngược lại, người chịu trách nhiệm giải trình có thể giao nhóm chuyên môn triển khai biện pháp, nhưng vẫn phải theo dõi kết quả và xử lý khi mục tiêu không đạt.

Khi giao một nhiệm vụ bảo mật, cần trả lời được ba câu hỏi: ai thực hiện, ai chịu trách nhiệm cuối cùng và ai có quyền phê duyệt. Nếu ba câu trả lời không rõ ràng, nhiệm vụ có nguy cơ bị trì hoãn hoặc quyết định có thể được đưa ra bởi người không đủ thẩm quyền.

## 3. Các vai trò thường có trong governance bảo mật

Tên chức danh thay đổi theo quy mô tổ chức. Một tổ chức nhỏ có thể giao nhiều vai trò cho cùng một người; tổ chức lớn có thể tách thành nhiều nhóm. Dù mô hình nào được chọn, quyền hạn, trách nhiệm và các xung đột lợi ích cần được ghi nhận rõ.

| Vai trò | Trách nhiệm chính | Quyết định hoặc đầu ra thường gặp |
|---|---|---|
| Hội đồng quản trị hoặc ban lãnh đạo | Định hướng và giám sát rủi ro ở cấp tổ chức; phê duyệt khẩu vị rủi ro và nguyên tắc phân quyền | Khẩu vị rủi ro, chính sách cấp cao, quyết định đối với rủi ro vượt thẩm quyền được ủy quyền |
| Ủy ban quản trị rủi ro hoặc an ninh thông tin | Điều phối liên phòng ban, xem xét xu hướng rủi ro, theo dõi hành động và đề xuất quyết định | Biên bản họp, kiến nghị, danh sách vấn đề cần nâng cấp |
| Chủ sở hữu rủi ro (risk owner) | Chịu trách nhiệm về một rủi ro trong bối cảnh mục tiêu nghiệp vụ; đánh giá lựa chọn ứng phó và theo dõi rủi ro còn lại | Hồ sơ rủi ro, kế hoạch xử lý, quyết định chấp nhận rủi ro trong hạn mức |
| Chủ sở hữu tài sản hoặc dữ liệu (asset/data owner) | Xác định giá trị, mức độ nhạy cảm, yêu cầu bảo vệ, người được phép sử dụng và vòng đời tài sản | Phân loại tài sản, yêu cầu truy cập, thời hạn lưu giữ và tiêu chí bảo vệ |
| Chủ sở hữu kiểm soát (control owner) | Thiết kế hoặc quản lý một biện pháp kiểm soát; theo dõi việc vận hành và hiệu lực của biện pháp | Quy trình kiểm soát, lịch kiểm tra, kết quả kiểm soát và hành động khắc phục |
| Chủ sở hữu hệ thống hoặc dịch vụ | Bảo đảm hệ thống được vận hành theo yêu cầu đã phê duyệt; phối hợp triển khai biện pháp kỹ thuật | Cấu hình, nhật ký vận hành, kế hoạch thay đổi và hồ sơ khắc phục |
| Bộ phận an ninh thông tin | Xây dựng hướng dẫn chuyên môn, tư vấn đánh giá rủi ro, hỗ trợ chính sách, giám sát và báo cáo | Tiêu chuẩn bảo mật, phương pháp đánh giá, khuyến nghị và báo cáo rủi ro |
| Pháp chế, tuân thủ và quyền riêng tư | Tư vấn nghĩa vụ pháp lý, hợp đồng, quy định ngành và yêu cầu bảo vệ dữ liệu | Ý kiến tuân thủ, yêu cầu hợp đồng, đánh giá nghĩa vụ thông báo |
| Người dùng và nhà cung cấp | Tuân thủ chính sách, bảo vệ thông tin được giao và báo cáo sự cố hoặc điểm yếu | Xác nhận đào tạo, báo cáo sự cố, bằng chứng thực hiện nghĩa vụ hợp đồng |
| Kiểm toán nội bộ | Đánh giá độc lập về thiết kế và vận hành của governance, quản trị rủi ro và kiểm soát | Phát hiện kiểm toán, khuyến nghị và theo dõi việc khắc phục |

Một số ranh giới cần được giữ rõ:

- **Chủ sở hữu tài sản** hiểu tài sản có giá trị gì và cần được bảo vệ ra sao. **Chủ sở hữu rủi ro** chịu trách nhiệm về tác động của rủi ro đến mục tiêu hoạt động. Hai vai trò có thể do cùng một người đảm nhiệm, nhưng không nên mặc định là một.
- **Chủ sở hữu kiểm soát** chịu trách nhiệm về biện pháp kiểm soát. Người vận hành hệ thống có thể thực hiện biện pháp hằng ngày, nhưng việc vận hành không tự động trao cho họ quyền chấp nhận rủi ro nghiệp vụ.
- **Bộ phận an ninh thông tin** đưa ra tư vấn và giám sát theo nhiệm vụ được giao. Vai trò này không mặc nhiên thay thế trách nhiệm của đơn vị sở hữu nghiệp vụ.
- **Kiểm toán nội bộ** cần giữ tính độc lập khi đánh giá. Nhóm kiểm toán không nên trở thành người thiết kế hoặc vận hành chính kiểm soát mà sau đó họ phải đánh giá.

## 4. Dùng RACI để làm rõ ai làm gì

RACI là cách biểu diễn trách nhiệm cho từng hoạt động:

- **R — Responsible:** người trực tiếp thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng và bảo đảm kết quả; mỗi hoạt động nên có một vai trò A rõ ràng.
- **C — Consulted:** người được tham vấn trước khi quyết định hoặc thực hiện.
- **I — Informed:** người cần được thông báo về kết quả hoặc tiến độ.

Ví dụ dưới đây minh họa cách phân công cho một quy trình quản trị rủi ro. Đây là mẫu tham khảo; tổ chức cần điều chỉnh theo cơ cấu, mức độ rủi ro và văn bản ủy quyền của mình.

| Hoạt động | Ban lãnh đạo | Chủ sở hữu rủi ro | An ninh thông tin | Chủ sở hữu kiểm soát / hệ thống | Kiểm toán nội bộ |
|---|---|---|---|---|---|
| Phê duyệt khẩu vị rủi ro toàn tổ chức | A | C | R | I | I |
| Nhận diện và đánh giá rủi ro của hoạt động | I | A | C | R | I |
| Đề xuất phương án xử lý rủi ro | I | A | C | R | I |
| Phê duyệt xử lý rủi ro trong hạn mức được ủy quyền | I | A | C | R | I |
| Chấp nhận rủi ro vượt hạn mức được ủy quyền | A | R | C | C | I |
| Vận hành và ghi nhận bằng chứng kiểm soát | I | I | C | A/R* | I |
| Đánh giá độc lập về hiệu lực governance và kiểm soát | I | I | C | C | R/A** |

* Ở dòng vận hành kiểm soát, chủ sở hữu kiểm soát là A; người vận hành hệ thống là R. Nếu một cá nhân kiêm nhiệm, tổ chức cần ghi nhận rõ vai trò kép.
** Trong hoạt động kiểm toán, trưởng bộ phận kiểm toán chịu trách nhiệm giải trình về chất lượng cuộc kiểm toán; nhóm kiểm toán thực hiện các thủ tục kiểm tra. Vai trò R/A cụ thể cần tuân theo điều lệ kiểm toán nội bộ.

Bảng RACI chỉ có giá trị khi được gắn với quyền quyết định thực tế. Chẳng hạn, nếu một chủ sở hữu rủi ro được giao vai trò A nhưng không có quyền phân bổ nguồn lực, phê duyệt thay đổi hoặc nâng cấp vấn đề, phân công đó chưa đủ hiệu lực. Tổ chức cần ghi rõ giới hạn ủy quyền và cấp tiếp nhận khi quyết định vượt giới hạn.

## 5. Gắn quyền sở hữu với quy trình quản trị rủi ro

Trách nhiệm cần theo sát vòng đời của rủi ro, từ khi nhận diện đến khi theo dõi rủi ro còn lại.

### Bước 1: Xác định tài sản và hoạt động chịu ảnh hưởng

Đơn vị nghiệp vụ cùng chủ sở hữu tài sản xác định thông tin, hệ thống, dịch vụ, con người và quy trình quan trọng. Hồ sơ cần thể hiện chủ sở hữu, mục đích sử dụng, mức độ nhạy cảm và phụ thuộc chính. Nếu chưa biết ai sở hữu tài sản, tổ chức khó xác định ai có thể phê duyệt yêu cầu bảo vệ hoặc quyết định xử lý rủi ro.

### Bước 2: Xác định chủ sở hữu rủi ro

Chọn người hiểu mục tiêu nghiệp vụ và có đủ thẩm quyền để điều phối nguồn lực hoặc đưa quyết định trong phạm vi được giao. Không nên chỉ định người phát hiện rủi ro làm chủ sở hữu nếu người đó không kiểm soát hoạt động chịu ảnh hưởng.

### Bước 3: Đánh giá rủi ro và đối chiếu khẩu vị rủi ro

Nhóm chuyên môn có thể hỗ trợ phân tích mối đe dọa, điểm yếu, khả năng xảy ra và tác động. Chủ sở hữu rủi ro cần hiểu kết quả đánh giá, xác nhận bối cảnh nghiệp vụ và xác định mức rủi ro có thể chấp nhận theo chính sách đã phê duyệt. Rủi ro vượt khẩu vị hoặc thẩm quyền phải được nâng cấp.

### Bước 4: Chọn phương án ứng phó và giao người thực hiện

Các lựa chọn phổ biến gồm giảm thiểu, tránh, chuyển giao hoặc chấp nhận rủi ro. Với mỗi lựa chọn, hồ sơ cần nêu rõ người phê duyệt, người thực hiện, nguồn lực, thời hạn và tiêu chí hoàn thành. Việc chuyển giao qua hợp đồng hoặc bảo hiểm không loại bỏ hoàn toàn trách nhiệm giám sát của tổ chức.

### Bước 5: Xác nhận và theo dõi rủi ro còn lại

Sau khi triển khai kiểm soát, chủ sở hữu rủi ro xem xét kết quả đánh giá lại, các giả định còn hiệu lực và phần rủi ro vẫn tồn tại. Chỉ người có thẩm quyền theo chính sách mới được chấp nhận rủi ro còn lại. Nếu mức rủi ro vượt ngưỡng cho phép, cần bổ sung biện pháp hoặc trình cấp có thẩm quyền quyết định.

### Bước 6: Rà soát khi có thay đổi

Thay đổi hệ thống, nhà cung cấp, dữ liệu, quy định, mô hình kinh doanh hoặc mức độ đe dọa có thể làm thay đổi rủi ro. Chủ sở hữu cần được thông báo và xem xét lại quyết định khi giả định ban đầu không còn đúng. Việc rà soát cũng cần được thực hiện theo chu kỳ do tổ chức quy định.

## 6. Ví dụ: phân định trách nhiệm khi bảo vệ dữ liệu khách hàng

Một doanh nghiệp vận hành nền tảng trực tuyến và lưu dữ liệu khách hàng trên hệ thống đám mây. Trong quá trình rà soát, nhóm an ninh thông tin phát hiện bản sao lưu chứa dữ liệu nhạy cảm chưa được mã hóa. Nếu tài khoản lưu trữ bị truy cập trái phép, dữ liệu có thể bị lộ và doanh nghiệp có thể chịu thiệt hại về khách hàng, pháp lý và uy tín.

Có thể phân định trách nhiệm như sau:

1. **Chủ sở hữu dữ liệu** xác nhận loại dữ liệu, mức độ nhạy cảm, mục đích sử dụng và yêu cầu bảo vệ.
2. **Chủ sở hữu rủi ro của dịch vụ nghiệp vụ** chịu trách nhiệm về tác động đến hoạt động kinh doanh, đánh giá lựa chọn xử lý và đưa ra quyết định trong phạm vi thẩm quyền.
3. **Bộ phận an ninh thông tin** phân tích nguy cơ, tư vấn yêu cầu mã hóa, kiểm soát khóa và giám sát quyền truy cập.
4. **Chủ sở hữu hệ thống hoặc dịch vụ** lập kế hoạch cấu hình mã hóa, kiểm thử khôi phục và triển khai thay đổi.
5. **Chủ sở hữu kiểm soát** xác định cách kiểm tra định kỳ để xác nhận bản sao lưu tiếp tục được mã hóa và quyền truy cập được giới hạn.
6. **Pháp chế hoặc bộ phận quyền riêng tư** tư vấn nghĩa vụ pháp lý và hợp đồng có liên quan.
7. **Cấp lãnh đạo có thẩm quyền** xem xét nếu phương án xử lý cần nguồn lực vượt hạn mức hoặc rủi ro còn lại vượt khẩu vị đã phê duyệt.

Sau khi triển khai, nhóm kỹ thuật cung cấp cấu hình và kết quả kiểm thử; chủ sở hữu kiểm soát cung cấp kết quả rà soát; bộ phận an ninh thông tin cập nhật đánh giá; chủ sở hữu rủi ro xem xét và phê duyệt trạng thái rủi ro còn lại theo thẩm quyền. Nếu rủi ro vẫn vượt ngưỡng, hồ sơ phải được nâng cấp thay vì tự động đóng chỉ vì đã hoàn thành một thay đổi kỹ thuật.

Ví dụ cho thấy một phát hiện kỹ thuật có thể cần nhiều nhóm phối hợp, nhưng quyết định chấp nhận rủi ro phải thuộc về vai trò có trách nhiệm với mục tiêu nghiệp vụ và có thẩm quyền tương ứng.

## 7. Chính sách và bằng chứng cần duy trì

Chính sách bảo mật nên quy định tối thiểu:

- Phạm vi áp dụng và nguyên tắc quản trị.
- Vai trò, trách nhiệm và quyền hạn của các cấp.
- Cách chỉ định chủ sở hữu tài sản, rủi ro và kiểm soát.
- Ngưỡng chấp nhận rủi ro, giới hạn ủy quyền và quy trình nâng cấp.
- Cách phê duyệt ngoại lệ, thời hạn ngoại lệ và điều kiện xem xét lại.
- Nghĩa vụ lưu trữ hồ sơ, báo cáo và rà soát định kỳ.

Để chứng minh chính sách được thực hiện, tổ chức cần lưu bằng chứng phù hợp với từng hoạt động. Ví dụ:

| Hoạt động | Bằng chứng có thể lưu | Điều cần xác minh |
|---|---|---|
| Phê duyệt chính sách và phân quyền | Phiên bản chính sách, lịch sử phê duyệt, quyết định ủy quyền | Người phê duyệt có đúng thẩm quyền và phiên bản còn hiệu lực không? |
| Xác định chủ sở hữu tài sản | Danh mục tài sản, phân loại dữ liệu, thông tin chủ sở hữu | Tài sản quan trọng có người chịu trách nhiệm và yêu cầu bảo vệ rõ ràng không? |
| Đánh giá rủi ro | Hồ sơ đánh giá, giả định, mức tác động, người rà soát | Đánh giá có gắn với hoạt động và người sở hữu rủi ro cụ thể không? |
| Xử lý và chấp nhận rủi ro | Kế hoạch xử lý, phê duyệt, hồ sơ chấp nhận rủi ro còn lại | Người phê duyệt có đúng hạn mức và quyết định có thời hạn rà soát không? |
| Vận hành kiểm soát | Nhật ký, báo cáo kiểm tra, phiếu rà soát quyền truy cập, kết quả khắc phục | Bằng chứng có cho thấy kiểm soát được thực hiện trong kỳ không? |
| Giám sát governance | Biên bản họp, báo cáo chỉ số, danh sách hành động và trạng thái | Vấn đề tồn đọng có chủ sở hữu, hạn hoàn thành và cấp xử lý không? |
| Đào tạo và truyền thông | Nội dung đào tạo, danh sách tham dự, xác nhận đã đọc chính sách | Người liên quan có được thông báo về nghĩa vụ của mình không? |

Bằng chứng tốt cần xác định được ai tạo hoặc phê duyệt, thời điểm, phạm vi, phiên bản và hoạt động liên quan. Tổ chức nên bảo vệ tính toàn vẹn và giới hạn quyền truy cập hồ sơ theo mức độ nhạy cảm.

Một bản chính sách đã ký là bằng chứng về phê duyệt chính sách; nó chưa chứng minh các kiểm soát đã vận hành. Tương tự, một ảnh chụp cấu hình có thể cho thấy trạng thái tại một thời điểm nhưng chưa đủ để chứng minh kiểm soát hoạt động liên tục. Khi có thể, nên kết hợp tài liệu quy định, bằng chứng thực hiện và kết quả kiểm tra hiệu lực.

## 8. Theo dõi hiệu quả phân định trách nhiệm

Tổ chức có thể sử dụng các chỉ số để phát hiện nơi trách nhiệm chưa rõ hoặc hành động chưa hoàn tất, chẳng hạn:

- Tỷ lệ tài sản quan trọng có chủ sở hữu được xác nhận.
- Tỷ lệ rủi ro cao có chủ sở hữu và kế hoạch xử lý còn hiệu lực.
- Số quyết định chấp nhận rủi ro đã hết hạn hoặc chưa được rà soát.
- Tỷ lệ hành động khắc phục hoàn thành đúng hạn.
- Tỷ lệ kiểm soát quan trọng có bằng chứng kiểm tra trong kỳ.
- Số vấn đề bị quá hạn ở cấp quản lý hoặc chưa được nâng cấp đúng quy trình.

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, người phụ trách, tần suất báo cáo và ngưỡng cần hành động. Không nên chỉ tối ưu tỷ lệ hoàn thành: một tỷ lệ cao vẫn có thể che giấu việc đánh giá rủi ro sơ sài hoặc phê duyệt không đúng thẩm quyền. Cần xem xét cả chất lượng bằng chứng và mức độ giảm rủi ro.

## 9. Những sai sót thường gặp

- **Giao mọi trách nhiệm cho bộ phận an ninh thông tin:** làm mờ trách nhiệm của đơn vị nghiệp vụ đối với rủi ro trong hoạt động của họ.
- **Có tên người phụ trách nhưng không có quyền hạn:** khiến người đó không thể phê duyệt, điều phối nguồn lực hoặc nâng cấp vấn đề.
- **Một hoạt động có nhiều người cùng được xem là A:** làm cho trách nhiệm cuối cùng không rõ. Cần chỉ định một vai trò A hoặc quy định rõ cơ chế đồng phê duyệt và người chịu trách nhiệm tổng thể.
- **Dùng RACI thay cho văn bản ủy quyền:** RACI mô tả vai trò trong hoạt động nhưng không tự tạo ra thẩm quyền pháp lý hoặc ngân sách.
- **Chấp nhận rủi ro không có thời hạn:** khiến quyết định cũ tiếp tục được sử dụng dù hệ thống, dữ liệu hoặc bối cảnh đã thay đổi.
- **Lưu hồ sơ nhưng không kiểm tra chất lượng:** tạo ra nhiều tài liệu nhưng không chứng minh được ai đã quyết định hoặc kiểm soát có hoạt động hiệu quả hay không.
- **Không cập nhật khi tổ chức thay đổi:** khiến danh sách chủ sở hữu và ma trận trách nhiệm nhanh chóng lỗi thời.

## 10. Tự kiểm tra trước khi đưa mô hình vào vận hành

Với mỗi tài sản, rủi ro hoặc kiểm soát quan trọng, hãy xác minh:

1. Có chủ sở hữu được chỉ định và người đó đã xác nhận vai trò chưa?
2. Người chịu trách nhiệm có đủ quyền hạn và nguồn lực để thực hiện nhiệm vụ không?
3. Người thực hiện, người phê duyệt và người giám sát đã được phân biệt rõ chưa?
4. Có giới hạn ủy quyền và tuyến nâng cấp khi rủi ro vượt ngưỡng không?
5. Quyết định chấp nhận rủi ro còn lại có căn cứ, người phê duyệt và thời điểm rà soát không?
6. Có bằng chứng đủ tin cậy để chứng minh chính sách và kiểm soát đã được thực hiện không?
7. Trách nhiệm có được rà soát khi thay đổi nhân sự, hệ thống, nhà cung cấp hoặc hoạt động không?

Một mô hình governance hiệu quả giúp người có thẩm quyền đưa ra quyết định đúng lúc, người thực hiện hiểu rõ nghĩa vụ và tổ chức có thể giải thích được vì sao một rủi ro được xử lý hoặc chấp nhận. Khi trách nhiệm, thẩm quyền và bằng chứng được liên kết, các mục tiêu bảo mật có thể được chuyển thành hoạt động quản trị có thể theo dõi và kiểm toán.
