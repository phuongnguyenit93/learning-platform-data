# Procedure và work instruction

Procedure (quy trình thực hiện) và work instruction (hướng dẫn công việc) giúp chuyển yêu cầu quản trị, chính sách và tiêu chuẩn an toàn thông tin thành hoạt động có thể thực hiện, kiểm tra và cải tiến. Procedure mô tả cách một quy trình được khởi động, ai tham gia, trách nhiệm và quyết định được phân định ra sao, các bước nối tiếp nhau thế nào và kết quả cần được ghi nhận. Work instruction đi sâu vào một nhiệm vụ cụ thể, chỉ rõ người thực hiện cần thao tác như thế nào để hoàn thành đúng yêu cầu.

Trong module **SECURITY_GOVERNANCE_RISK**, hai loại tài liệu này hỗ trợ tổ chức triển khai kiểm soát, phân định trách nhiệm và tạo bằng chứng phục vụ quyết định, giám sát và kiểm toán. Một tài liệu tốt phải phù hợp với rủi ro và năng lực của người sử dụng, phản ánh đúng cách làm được phê duyệt và được cập nhật khi công nghệ, trách nhiệm hoặc yêu cầu thay đổi.

## 1. Vị trí của procedure và work instruction trong hệ thống tài liệu

Tổ chức thường sử dụng nhiều loại tài liệu để quản lý an toàn thông tin. Mỗi loại có mục đích và mức độ chi tiết riêng. Tên gọi có thể khác nhau giữa các tổ chức, vì vậy cần định nghĩa nhất quán trong quy định kiểm soát tài liệu.

| Loại tài liệu | Trả lời câu hỏi | Nội dung điển hình |
|---|---|---|
| Chính sách (policy) | Tổ chức cam kết và yêu cầu điều gì? | Nguyên tắc, mục tiêu, phạm vi và trách nhiệm cấp cao |
| Tiêu chuẩn (standard) | Yêu cầu tối thiểu hoặc tiêu chí bắt buộc là gì? | Mức cấu hình, yêu cầu kỹ thuật, ngưỡng hoặc tiêu chí có thể kiểm tra |
| Procedure | Công việc được tổ chức thực hiện theo trình tự và trách nhiệm nào? | Điểm bắt đầu, vai trò, bước thực hiện, quyết định, ngoại lệ, đầu ra và lưu hồ sơ |
| Work instruction | Một nhiệm vụ cụ thể được thực hiện như thế nào? | Điều kiện trước khi làm, thao tác chi tiết, công cụ, kết quả mong đợi và cách xử lý lỗi |
| Biểu mẫu (form/template) | Cần thu thập thông tin nào và theo cấu trúc nào? | Trường thông tin, câu hỏi, ô xác nhận và phần phê duyệt |
| Hồ sơ (record) | Điều gì đã thực sự xảy ra? | Phiếu yêu cầu, nhật ký, kết quả phê duyệt, biên bản và bằng chứng hoàn tất |

Có thể hình dung quan hệ giữa các tài liệu như sau:

~~~mermaid
flowchart TD
    P[Chính sách<br/>Định hướng và nguyên tắc]
    S[Tiêu chuẩn<br/>Yêu cầu bắt buộc]
    R[Procedure<br/>Trình tự và trách nhiệm]
    W[Work instruction<br/>Thao tác cụ thể]
    F[Biểu mẫu và công cụ ghi nhận]
    E[Hồ sơ và bằng chứng]
    P --> S
    P --> R
    S --> R
    R --> W
    R --> F
    W --> F
    F --> E
~~~

Không phải mọi procedure đều cần một work instruction riêng. Với quy trình đơn giản, người thực hiện có thể làm theo các bước trong procedure. Với nhiệm vụ kỹ thuật phức tạp, dễ nhầm lẫn hoặc có tác động lớn, work instruction riêng sẽ giúp giảm sai sót và hỗ trợ đào tạo.

Các tài liệu cần nhất quán. Procedure không được tạo ra yêu cầu trái với chính sách hoặc tiêu chuẩn; work instruction không được cho phép thao tác vượt quyền hoặc bỏ qua phê duyệt đã quy định.

## 2. Phân biệt procedure và work instruction

Điểm khác biệt cốt lõi nằm ở phạm vi và mức độ chi tiết.

**Procedure** mô tả luồng công việc từ khi có nhu cầu hoặc sự kiện kích hoạt đến khi hoàn tất. Tài liệu trả lời:

- Khi nào quy trình được áp dụng và điều kiện bắt đầu là gì?
- Ai có trách nhiệm thực hiện, xem xét, phê duyệt và giám sát?
- Những bước chính nào phải diễn ra và theo thứ tự nào?
- Tại mỗi điểm quyết định, điều kiện nào dẫn đến nhánh xử lý tương ứng?
- Khi có ngoại lệ, sự cố hoặc thiếu thông tin thì chuyển cho ai?
- Kết quả và hồ sơ nào phải được tạo, lưu và kiểm tra?

**Work instruction** hướng dẫn một nhiệm vụ cụ thể trong một hoặc nhiều bước của procedure. Tài liệu trả lời:

- Người thực hiện cần chuẩn bị quyền, công cụ và dữ liệu nào?
- Cần thao tác ở đâu và theo trình tự nào?
- Cần nhập hoặc kiểm tra những giá trị nào?
- Kết quả đúng trông như thế nào?
- Khi gặp lỗi hoặc kết quả khác dự kiến thì dừng và báo cho ai?
- Bằng chứng nào chứng minh nhiệm vụ đã hoàn tất?

| Tiêu chí | Procedure | Work instruction |
|---|---|---|
| Phạm vi | Toàn bộ quy trình hoặc một luồng công việc | Một nhiệm vụ hoặc thao tác cụ thể |
| Độc giả | Các vai trò tham gia quy trình | Người trực tiếp thực hiện nhiệm vụ |
| Trọng tâm | Trách nhiệm, trình tự, quyết định và phối hợp | Cách thao tác, điều kiện và kết quả |
| Chi tiết | Đủ để hiểu và điều phối công việc | Đủ chi tiết để thực hiện nhất quán |
| Thay đổi thường gặp | Thay đổi vai trò, luồng phê duyệt, chính sách hoặc quy trình | Thay đổi giao diện, lệnh, công cụ hoặc cách thao tác |
| Ví dụ | Quy trình cấp và thu hồi quyền truy cập | Hướng dẫn tạo tài khoản trong hệ thống quản lý danh tính |

Một procedure có thể dẫn chiếu đến nhiều work instruction. Chẳng hạn, procedure ứng phó sự cố có thể dẫn đến hướng dẫn cô lập thiết bị đầu cuối, thu thập nhật ký, khóa tài khoản hoặc khôi phục từ bản sao lưu. Mỗi hướng dẫn cần xác định rõ nó được sử dụng ở bước nào và ai được phép thực hiện.

## 3. Khi nào cần xây dựng từng loại tài liệu?

Không nên tạo tài liệu chỉ để tăng số lượng hồ sơ. Hãy bắt đầu từ yêu cầu, rủi ro và nhu cầu thực hiện công việc.

Nên có procedure khi:

- Công việc liên quan nhiều vai trò hoặc nhiều đơn vị.
- Có bước phê duyệt, điểm quyết định hoặc yêu cầu chuyển cấp.
- Cần bảo đảm quy trình được thực hiện nhất quán giữa các nhóm.
- Cần lưu bằng chứng để chứng minh trách nhiệm và kết quả.
- Sai sót có thể ảnh hưởng đáng kể đến dữ liệu, dịch vụ, nghĩa vụ hoặc khẩu vị rủi ro.
- Có yêu cầu phải xác định rõ thời hạn, mức dịch vụ hoặc cách xử lý ngoại lệ.

Nên có work instruction khi:

- Nhiệm vụ có nhiều thao tác hoặc phụ thuộc vào công cụ cụ thể.
- Người thực hiện cần hướng dẫn từng bước để tránh nhầm lẫn.
- Thao tác sai có thể gây mất dữ liệu, gián đoạn dịch vụ hoặc mở rộng quyền không phù hợp.
- Công việc được lặp lại thường xuyên bởi nhiều người.
- Người mới cần được đào tạo và xác minh năng lực trước khi thực hiện độc lập.
- Cần thống nhất cách thu thập bằng chứng hoặc kiểm tra kết quả.

Một số nhiệm vụ đơn giản, ít rủi ro có thể chỉ cần checklist hoặc hướng dẫn ngắn. Ngược lại, thao tác đặc quyền trên hệ thống trọng yếu có thể cần work instruction được kiểm tra kỹ, phân quyền truy cập, phê duyệt trước và xác nhận sau khi hoàn thành.

## 4. Cấu trúc tối thiểu của một procedure

Procedure cần đủ thông tin để người đọc hiểu mục tiêu, phạm vi, vai trò và luồng công việc. Cấu trúc tham khảo:

| Thành phần | Nội dung cần có |
|---|---|
| Mục đích | Lý do quy trình tồn tại và kết quả cần đạt |
| Phạm vi | Đơn vị, hệ thống, dữ liệu, trường hợp áp dụng và phần loại trừ |
| Tài liệu liên quan | Chính sách, tiêu chuẩn, procedure hoặc biểu mẫu liên quan |
| Thuật ngữ | Từ viết tắt và khái niệm cần hiểu thống nhất |
| Vai trò và trách nhiệm | Người đề nghị, thực hiện, kiểm tra, phê duyệt, giám sát và chủ sở hữu rủi ro |
| Điều kiện kích hoạt | Sự kiện hoặc yêu cầu bắt đầu quy trình |
| Đầu vào | Thông tin, phê duyệt, dữ liệu hoặc điều kiện cần có |
| Các bước thực hiện | Trình tự, người chịu trách nhiệm, kiểm tra và điểm quyết định |
| Ngoại lệ và leo thang | Cách xử lý khi thiếu điều kiện, quá hạn hoặc vượt thẩm quyền |
| Đầu ra và hồ sơ | Kết quả, bằng chứng, nơi lưu và thời hạn lưu giữ |
| Chỉ số và giám sát | Cách theo dõi thời gian, chất lượng và vấn đề tồn đọng |
| Kiểm soát tài liệu | Chủ sở hữu, người phê duyệt, phiên bản, ngày hiệu lực và lịch rà soát |

Không phải procedure nào cũng cần mọi mục ở cùng độ dài. Có thể gộp các mục đơn giản, nhưng cần bảo đảm người sử dụng vẫn tìm được thông tin quan trọng.

## 5. Cấu trúc tối thiểu của một work instruction

Work instruction cần hướng dẫn đủ cụ thể để người có quyền và năng lực phù hợp có thể thực hiện nhiệm vụ. Cấu trúc tham khảo:

1. **Tên và mã tài liệu:** nhận diện nhiệm vụ và phiên bản.
2. **Mục đích và phạm vi:** mô tả nhiệm vụ, hệ thống hoặc môi trường áp dụng.
3. **Người thực hiện:** vai trò, quyền truy cập và năng lực cần có.
4. **Điều kiện trước khi làm:** phê duyệt, ticket, cửa sổ thay đổi, bản sao lưu hoặc thông báo cần thiết.
5. **Công cụ và đầu vào:** thiết bị, ứng dụng, lệnh, thông tin và quyền cần sử dụng.
6. **Các bước thao tác:** thứ tự rõ ràng, mỗi bước có hành động và kết quả mong đợi.
7. **Điểm kiểm tra:** điều kiện xác nhận đúng, giới hạn và dấu hiệu cần dừng.
8. **Xử lý lỗi và tình huống bất thường:** cách quay lui, bảo toàn bằng chứng và chuyển cấp.
9. **Kết quả và hồ sơ:** thông tin cần ghi lại, nơi lưu và cách xác nhận hoàn tất.
10. **Tài liệu tham chiếu và kiểm soát phiên bản:** procedure liên quan, chủ sở hữu, phê duyệt và ngày hiệu lực.

Một bước thao tác tốt thường có cấu trúc: **điều kiện → hành động → kết quả mong đợi → cách xác minh → cách xử lý nếu không đạt**.

Ví dụ, câu “kiểm tra tài khoản” quá chung. Hướng dẫn cụ thể hơn có thể yêu cầu người thực hiện mở danh sách tài khoản theo bộ lọc đã xác định, đối chiếu từng tài khoản với danh sách nhân sự và phê duyệt hiện hành, ghi lại các trường hợp không khớp, rồi chuyển chủ sở hữu hệ thống xác nhận trước khi thu hồi. Các chi tiết giao diện hoặc lệnh cụ thể phải được xác minh theo công cụ đang sử dụng.

## 6. Cách viết các bước rõ ràng và có thể kiểm tra

Procedure và work instruction cần dùng ngôn ngữ trực tiếp, nhất quán và có thể kiểm chứng. Mỗi bước nên xác định người chịu trách nhiệm và kết quả cần đạt.

Nên:

- Dùng động từ cụ thể như “gửi yêu cầu”, “đối chiếu”, “phê duyệt”, “ghi nhận”, “thu hồi” hoặc “xác minh”.
- Nêu rõ vai trò thay vì dùng cách diễn đạt chung như “bộ phận liên quan”.
- Ghi điều kiện và thời hạn khi chúng ảnh hưởng đến quyết định.
- Phân biệt việc bắt buộc với khuyến nghị.
- Xác định đầu ra của bước, chẳng hạn yêu cầu đã phê duyệt hoặc hồ sơ đã cập nhật.
- Dùng cùng một thuật ngữ cho cùng một vai trò, hệ thống và loại hồ sơ.
- Đưa thông tin cảnh báo ngay trước thao tác có thể gây tác động lớn.

Tránh các câu mơ hồ như:

| Cách viết chưa rõ | Cách viết có thể kiểm tra |
|---|---|
| Xử lý sớm | Hoàn tất trong thời hạn được quy định theo mức ưu tiên; nếu có nguy cơ trễ hạn, báo chủ sở hữu quy trình |
| Kiểm tra phù hợp | Đối chiếu yêu cầu, quyền được phê duyệt và trạng thái thực tế; ghi nhận kết quả |
| Báo người liên quan | Gửi thông báo đến vai trò được chỉ định qua kênh chính thức và lưu dấu thời gian |
| Khi cần thì phê duyệt | Chỉ thực hiện bước tiếp theo sau khi người có thẩm quyền phê duyệt |
| Đảm bảo an toàn | Thực hiện các kiểm soát cụ thể và xác minh bằng tiêu chí được nêu trong tài liệu |

Các từ như “thường”, “nếu phù hợp” hoặc “khi cần” có thể hữu ích nhưng cần giải thích ai quyết định và dựa trên tiêu chí nào. Nếu không, người thực hiện có thể diễn giải khác nhau.

## 7. Thiết kế luồng công việc và điểm quyết định

Procedure nên thể hiện trình tự và các nhánh xử lý. Một sơ đồ đơn giản giúp người đọc nhìn thấy điểm bắt đầu, trách nhiệm, phê duyệt và điều kiện kết thúc.

~~~mermaid
flowchart TD
    A[Nhận yêu cầu] --> B[Kiểm tra tính đầy đủ]
    B --> C{Đủ thông tin?}
    C -->|Không| D[Yêu cầu bổ sung và theo dõi]
    D --> B
    C -->|Có| E[Đánh giá rủi ro và phạm vi]
    E --> F{Cần phê duyệt?}
    F -->|Có| G[Trình người có thẩm quyền]
    G --> H{Được phê duyệt?}
    H -->|Không| I[Từ chối hoặc yêu cầu điều chỉnh]
    H -->|Có| J[Thực hiện công việc]
    F -->|Không| J
    J --> K[Kiểm tra kết quả]
    K --> L{Đạt yêu cầu?}
    L -->|Không| M[Khắc phục hoặc chuyển cấp]
    M --> K
    L -->|Có| N[Lưu bằng chứng và đóng yêu cầu]
~~~

Sơ đồ không thay thế nội dung procedure. Mỗi bước quan trọng vẫn cần nêu vai trò, đầu vào, tiêu chí, đầu ra và hồ sơ. Với quy trình có nhiều nhánh, nên tách sơ đồ tổng quan và hướng dẫn chi tiết để dễ đọc.

Các điểm quyết định cần được viết thành điều kiện có thể xác định. Ví dụ, “được phê duyệt” phải gắn với cấp phê duyệt và bằng chứng; “đạt yêu cầu” phải có tiêu chí kiểm tra; “chuyển cấp” phải chỉ rõ người nhận và thời hạn.

## 8. Gắn trách nhiệm vào procedure

Một quy trình chỉ rõ bước làm nhưng không rõ người chịu trách nhiệm vẫn có thể thất bại. Cần xác định ai thực hiện, ai chịu trách nhiệm cuối cùng, ai được tham vấn và ai cần được thông báo.

Có thể sử dụng ma trận RACI:

- **R — Responsible:** người trực tiếp thực hiện.
- **A — Accountable:** người chịu trách nhiệm cuối cùng về kết quả.
- **C — Consulted:** người được tham vấn trước khi quyết định hoặc thực hiện.
- **I — Informed:** người cần được thông báo.

Ví dụ cho quy trình cấp quyền truy cập:

| Hoạt động | Quản lý yêu cầu | Chủ sở hữu hệ thống | Bộ phận IAM/IT | An toàn thông tin |
|---|---|---|---|---|
| Gửi yêu cầu | R | I | I | I |
| Xác nhận nhu cầu nghiệp vụ | R | A | I | C |
| Đánh giá quyền đặc quyền | C | A | C | R/C theo phân công |
| Cấp quyền đã duyệt | I | A | R | I |
| Kiểm tra và lưu bằng chứng | I | A | R | C |
| Rà soát quyền định kỳ | C | A | R | C |

Ma trận chỉ là ví dụ; tổ chức phải xác định trách nhiệm thực tế. Mỗi hoạt động nên có một A rõ ràng. Nếu có nhiều đơn vị cùng thực hiện, cần ghi rõ điểm bàn giao và người xác nhận kết quả.

Không dùng RACI để thay thế mô tả trách nhiệm pháp lý hoặc thẩm quyền đã được quy định trong tổ chức. Khi có xung đột giữa tài liệu, cần xử lý theo cơ chế quản trị tài liệu và phân quyền.

## 9. Xây dựng procedure và work instruction theo rủi ro

Độ chi tiết và mức kiểm soát của tài liệu nên tương xứng với tác động của sai sót.

Với công việc có rủi ro thấp, procedure ngắn hoặc checklist có thể đủ. Với công việc có quyền đặc quyền, xử lý dữ liệu nhạy cảm, thay đổi hệ thống trọng yếu hoặc ứng phó sự cố, tài liệu cần xác định rõ phê duyệt, phân tách nhiệm vụ, xác minh kết quả, lưu bằng chứng và điều kiện dừng.

Khi xác định mức chi tiết, cân nhắc:

- Mức độ nghiêm trọng nếu thao tác sai.
- Khả năng đảo ngược và khôi phục.
- Mức độ phức tạp và tần suất thực hiện.
- Kinh nghiệm và năng lực của người thực hiện.
- Số lượng vai trò hoặc đơn vị tham gia.
- Mức độ thay đổi của công cụ và môi trường.
- Yêu cầu tuân thủ, hợp đồng và kiểm toán.

Không nên đưa mọi lệnh kỹ thuật vào procedure cấp cao. Hãy giữ luồng trách nhiệm ở procedure và đặt thao tác thay đổi thường xuyên trong work instruction tương ứng. Cách tổ chức này giúp cập nhật giao diện hoặc công cụ mà không phải sửa lại toàn bộ quy trình, đồng thời vẫn giữ liên kết giữa các tài liệu.

## 10. Vòng đời xây dựng và duy trì tài liệu

Procedure và work instruction cần được quản lý như tài liệu có kiểm soát. Một vòng đời tham khảo gồm:

1. **Xác định nhu cầu:** phát hiện yêu cầu mới, rủi ro, phát hiện kiểm toán hoặc công việc chưa được chuẩn hóa.
2. **Xác định chủ sở hữu:** giao người chịu trách nhiệm về nội dung và tính phù hợp.
3. **Thu thập đầu vào:** xem chính sách, tiêu chuẩn, quy trình hiện tại, yêu cầu nghiệp vụ và phản hồi người thực hiện.
4. **Thiết kế luồng:** xác định điểm bắt đầu, vai trò, bước, quyết định, ngoại lệ và đầu ra.
5. **Soạn thảo:** viết nội dung theo mẫu và thuật ngữ thống nhất.
6. **Rà soát chuyên môn:** nhờ người vận hành, an toàn thông tin, pháp chế hoặc đơn vị liên quan kiểm tra phần thuộc trách nhiệm của họ.
7. **Thử nghiệm:** walkthrough hoặc chạy thử trên một trường hợp đại diện để tìm bước thiếu, điểm mơ hồ và rủi ro thao tác.
8. **Phê duyệt:** trình đúng cấp có thẩm quyền trước khi ban hành.
9. **Công bố và đào tạo:** đưa bản có hiệu lực đến đúng đối tượng, hướng dẫn thay đổi và xác nhận năng lực nếu cần.
10. **Theo dõi và rà soát:** xem xét hiệu quả, phản hồi, sự cố, thay đổi và phát hiện.
11. **Sửa đổi hoặc thu hồi:** quản lý phiên bản mới, lưu lịch sử và ngăn sử dụng bản hết hiệu lực.

Chủ sở hữu tài liệu cần xác định chu kỳ rà soát theo rủi ro và yêu cầu nội bộ. Ngoài rà soát định kỳ, cần xem xét ngay khi có thay đổi quan trọng về hệ thống, vai trò, công cụ, nghĩa vụ hoặc kết quả sự cố.

## 11. Kiểm soát phiên bản, phê duyệt và phân phối

Tài liệu cần có thông tin để người dùng xác định đây có phải bản được phê duyệt và còn hiệu lực hay không.

Thông tin kiểm soát thường gồm:

| Trường | Mục đích |
|---|---|
| Mã tài liệu | Nhận diện duy nhất |
| Tên tài liệu | Nêu rõ quy trình hoặc nhiệm vụ |
| Chủ sở hữu | Chịu trách nhiệm về nội dung và rà soát |
| Người soạn và người rà soát | Ghi nhận vai trò tham gia xây dựng |
| Người phê duyệt | Xác định thẩm quyền ban hành |
| Phiên bản | Phân biệt các lần sửa đổi |
| Ngày ban hành và ngày hiệu lực | Xác định thời điểm áp dụng |
| Ngày rà soát tiếp theo | Bảo đảm tài liệu được xem xét đúng chu kỳ |
| Phân loại và đối tượng sử dụng | Kiểm soát việc truy cập và phân phối |
| Lịch sử thay đổi | Cho biết nội dung nào đã thay đổi và lý do |

Tổ chức cần xác định nơi lưu bản chính thức và cách phân phối. Bản in, bản tải xuống hoặc bản sao cục bộ có thể trở nên lỗi thời; người dùng cần biết cách kiểm tra phiên bản hiện hành. Khi ban hành bản mới, bản cũ phải được đánh dấu hết hiệu lực hoặc lưu trữ theo quy định để tránh tiếp tục sử dụng nhầm.

Tài liệu có thể chứa thông tin nhạy cảm như tên hệ thống, lệnh quản trị, đường dẫn nội bộ hoặc quy trình ứng phó. Vì vậy, quyền xem và quyền sửa phải phù hợp với đối tượng sử dụng. Không phải mọi work instruction đều nên công khai rộng rãi.

## 12. Thử nghiệm và xác minh tính khả thi

Trước khi ban hành, hãy kiểm tra tài liệu với người sẽ thực hiện công việc. Người soạn có thể hiểu ngầm nhiều điều mà người sử dụng không biết, vì vậy việc đọc lại trên bàn giấy chưa đủ.

Một buổi walkthrough có thể kiểm tra:

- Người dùng có hiểu khi nào phải bắt đầu quy trình không?
- Có đủ thông tin để xác định người chịu trách nhiệm ở từng bước không?
- Đầu vào và điều kiện phê duyệt có sẵn trong thực tế không?
- Các nhánh từ chối, thiếu thông tin, lỗi kỹ thuật và quá hạn có được mô tả không?
- Công cụ, quyền và dữ liệu cần thiết có thực sự tồn tại?
- Người thực hiện có thể xác định kết quả đúng và cách lưu bằng chứng?
- Có bước nào lặp lại, mâu thuẫn hoặc yêu cầu cùng một thông tin nhiều lần không?

Với work instruction kỹ thuật, nên thử trên môi trường phù hợp và có kiểm soát. Không thử thao tác có thể gây gián đoạn hoặc thay đổi dữ liệu thật nếu chưa có phê duyệt và phương án bảo vệ. Ghi lại vấn đề tìm được, người chịu trách nhiệm sửa và kết quả thử lại.

## 13. Quản lý ngoại lệ và tình huống khẩn cấp

Không phải mọi tình huống đều diễn ra đúng luồng thông thường. Procedure cần mô tả cách xử lý ngoại lệ thay vì để người thực hiện tự bỏ qua bước kiểm soát.

Một quy trình ngoại lệ nên nêu:

- Điều kiện nào được xem là ngoại lệ và lý do có thể chấp nhận.
- Ai có quyền yêu cầu, xem xét và phê duyệt ngoại lệ.
- Rủi ro phát sinh và biện pháp kiểm soát bù đắp.
- Thời hạn, phạm vi và hệ thống chịu ảnh hưởng.
- Cách ghi nhận, thông báo và theo dõi.
- Điều kiện kết thúc hoặc rà soát lại ngoại lệ.

Với tình huống khẩn cấp, procedure có thể cho phép luồng xử lý rút gọn trong giới hạn đã được phê duyệt. Tuy nhiên, cần xác định người có quyền kích hoạt, cách ghi nhận quyết định, biện pháp bảo vệ tạm thời và thời điểm rà soát sau sự kiện. Không nên biến ngoại lệ khẩn cấp thành đường đi thường xuyên để né quy trình.

Nếu work instruction không còn phù hợp với phiên bản hệ thống hoặc môi trường hiện tại, người thực hiện cần dừng tại điểm an toàn, thông báo cho chủ sở hữu và sử dụng phương án được phê duyệt. Tự suy đoán lệnh hoặc thao tác thay thế có thể tạo rủi ro mới.

## 14. Hồ sơ và bằng chứng chứng minh quy trình được thực hiện

Procedure mô tả công việc cần làm; hồ sơ cho thấy công việc đã được thực hiện. Tổ chức cần xác định loại bằng chứng được tạo ở từng bước và cách bảo vệ chúng.

Ví dụ:

| Bước trong procedure | Hồ sơ hoặc bằng chứng |
|---|---|
| Tiếp nhận yêu cầu | Ticket hoặc biểu mẫu có mã, người gửi và thời điểm |
| Kiểm tra tính đầy đủ | Kết quả kiểm tra và thông tin bổ sung |
| Đánh giá rủi ro | Hồ sơ đánh giá, phân loại và biện pháp đề xuất |
| Phê duyệt | Dấu vết phê duyệt của đúng thẩm quyền |
| Thực hiện | Nhật ký thao tác, kết quả hệ thống hoặc xác nhận công việc |
| Kiểm tra kết quả | Bằng chứng đối chiếu với tiêu chí chấp nhận |
| Xử lý ngoại lệ | Quyết định, lý do, kiểm soát bù đắp và thời hạn |
| Đóng quy trình | Xác nhận hoàn tất, người đóng và nơi lưu hồ sơ |

Bằng chứng cần có nguồn gốc, thời điểm, phạm vi, người tạo hoặc xác nhận và khả năng truy xuất. Cần bảo vệ hồ sơ khỏi sửa đổi trái phép, giới hạn quyền truy cập và áp dụng thời hạn lưu giữ theo yêu cầu của tổ chức.

Một ảnh chụp màn hình có thể minh họa trạng thái tại một thời điểm, nhưng có thể không chứng minh được ai phê duyệt hoặc toàn bộ quá trình đã diễn ra. Khi cần, hãy kết hợp ticket, nhật ký hệ thống, phê duyệt và xác nhận sau thao tác.

## 15. Theo dõi hiệu quả của procedure và work instruction

Sau khi ban hành, cần theo dõi xem tài liệu có giúp công việc đạt kết quả mong muốn hay không. Chỉ số nên phản ánh chất lượng, thời gian, lỗi và mức độ tuân thủ.

Một số chỉ số tham khảo:

- Tỷ lệ yêu cầu hoàn tất trong thời hạn quy định.
- Tỷ lệ hồ sơ có đủ phê duyệt và bằng chứng bắt buộc.
- Số trường hợp phải làm lại do hướng dẫn không rõ hoặc thiếu bước.
- Số ngoại lệ và thời gian ngoại lệ còn hiệu lực.
- Số phát hiện kiểm toán liên quan đến việc không tuân thủ quy trình.
- Tỷ lệ người thực hiện đã được đào tạo hoặc xác nhận năng lực.
- Số lần work instruction phải sửa do thay đổi công cụ hoặc giao diện.
- Số sự cố hoặc sai sót lặp lại liên quan đến cùng một bước.

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng cần hành động. Tỷ lệ hoàn thành cao không đủ chứng minh hiệu quả nếu hồ sơ được đóng mà không kiểm tra kết quả. Cũng không nên đặt mục tiêu “không có ngoại lệ” bằng mọi giá; ngoại lệ được phê duyệt và kiểm soát có thể cần thiết, điều quan trọng là biết nguyên nhân, phạm vi và mức rủi ro.

Khi có lỗi lặp lại, hãy xem xét liệu nguyên nhân nằm ở nội dung tài liệu, đào tạo, công cụ, quyền hạn, khối lượng công việc hay thiết kế quy trình. Chỉ sửa câu chữ mà không xử lý nguyên nhân vận hành có thể không cải thiện kết quả.

## 16. Ví dụ thực hành: Procedure cấp quyền truy cập và work instruction tạo tài khoản

Một nhân viên mới cần truy cập hệ thống quản lý nhân sự. Tổ chức có procedure cấp quyền truy cập và work instruction dành cho nhóm quản lý danh tính (IAM).

**Procedure cấp quyền truy cập** mô tả toàn bộ luồng:

1. Quản lý trực tiếp gửi yêu cầu qua kênh chính thức, nêu người dùng, hệ thống, vai trò và lý do nghiệp vụ.
2. Chủ sở hữu hệ thống kiểm tra nhu cầu và xác nhận quyền phù hợp.
3. Nếu yêu cầu có quyền đặc quyền hoặc truy cập dữ liệu nhạy cảm, chuyển đến cấp phê duyệt bổ sung theo quy định.
4. Nhóm IAM kiểm tra phê duyệt, thực hiện cấp quyền và ghi lại kết quả.
5. Người yêu cầu hoặc chủ sở hữu hệ thống xác minh quyền đã cấp đúng.
6. Nhóm IAM lưu bằng chứng và đóng yêu cầu.
7. Quyền được rà soát hoặc thu hồi khi thay đổi vai trò, chấm dứt công việc hoặc hết thời hạn.

Procedure cũng quy định cách xử lý yêu cầu thiếu thông tin, từ chối, quyền khẩn cấp và yêu cầu vượt thẩm quyền.

**Work instruction tạo tài khoản** mô tả nhiệm vụ của nhân viên IAM:

- Xác minh ticket có phê duyệt hợp lệ và đúng hệ thống.
- Đối chiếu định danh người dùng với nguồn dữ liệu được tổ chức chỉ định.
- Chọn đúng nhóm vai trò đã được phê duyệt.
- Thực hiện thao tác trong công cụ IAM theo hướng dẫn vận hành hiện hành.
- Kiểm tra tài khoản thuộc đúng người dùng và quyền thực tế khớp yêu cầu.
- Ghi nhận mã tài khoản, thời điểm, người thực hiện và kết quả kiểm tra vào ticket.
- Nếu không thể xác minh hoặc quyền hiển thị khác với phê duyệt, dừng thao tác tiếp theo và chuyển chủ sở hữu hệ thống xử lý.

Trong ví dụ này, procedure bảo đảm yêu cầu đi qua đúng trách nhiệm và phê duyệt. Work instruction giúp nhân viên IAM thao tác nhất quán. Ticket, phê duyệt và nhật ký là bằng chứng để chủ sở hữu, tuyến giám sát hoặc kiểm toán kiểm tra sau này.

## 17. Ví dụ khác: Procedure ứng phó sự cố và hướng dẫn cô lập thiết bị

Khi tổ chức phát hiện một máy tính có dấu hiệu bị mã độc, procedure ứng phó sự cố xác định cách tiếp nhận cảnh báo, phân loại mức độ, chỉ huy xử lý, thông báo, bảo toàn bằng chứng, khôi phục và rút kinh nghiệm.

Work instruction cô lập thiết bị có thể hướng dẫn chuyên viên được ủy quyền:

1. Xác minh mã thiết bị, người sử dụng và ticket sự cố.
2. Kiểm tra điều kiện cô lập và xác nhận quyền thực hiện.
3. Thực hiện thao tác cô lập qua công cụ quản lý điểm cuối đã được phê duyệt.
4. Xác nhận thiết bị đã bị hạn chế kết nối theo mục tiêu của thao tác.
5. Ghi lại thời điểm, người thực hiện, kết quả và thông tin liên quan.
6. Báo người chỉ huy sự cố để quyết định bước điều tra tiếp theo.

Hướng dẫn cần nêu rõ giới hạn: người thực hiện không tự ý xóa dữ liệu, cài lại hệ điều hành hoặc tắt thiết bị nếu hành động đó có thể làm mất bằng chứng và chưa được người có thẩm quyền chỉ đạo. Trường hợp công cụ không hoạt động hoặc không thể xác nhận kết quả phải được chuyển cấp theo quy trình.

Ví dụ cho thấy work instruction cần tính đến tác động của thao tác và yêu cầu bảo toàn bằng chứng, nhất là trong các hoạt động ứng phó sự cố.

## 18. Những sai lầm thường gặp

- Viết procedure như một danh sách thao tác kỹ thuật mà không nêu vai trò, phê duyệt và đầu ra.
- Viết work instruction quá chung chung khiến người mới vẫn phải tự suy đoán.
- Lặp lại cùng một nội dung ở nhiều tài liệu nhưng không có cơ chế đồng bộ khi thay đổi.
- Không chỉ rõ người có thẩm quyền phê duyệt hoặc xử lý ngoại lệ.
- Dùng từ mơ hồ như “sớm”, “phù hợp” hoặc “khi cần” mà không có tiêu chí.
- Đưa lệnh hoặc ảnh giao diện đã lỗi thời vào hướng dẫn mà không có ngày rà soát.
- Không thử nghiệm tài liệu với người trực tiếp thực hiện.
- Không đào tạo hoặc thông báo khi ban hành phiên bản mới.
- Không thu hồi bản cũ, dẫn đến sử dụng nhầm tài liệu hết hiệu lực.
- Không xác định hồ sơ và bằng chứng cần tạo ở từng bước.
- Đóng yêu cầu khi đã thao tác xong nhưng chưa xác minh kết quả.
- Cho phép quy trình khẩn cấp trở thành cách làm thường xuyên mà không rà soát nguyên nhân.

## 19. Danh sách tự rà soát trước khi ban hành

Chủ sở hữu tài liệu có thể dùng danh sách sau để kiểm tra bản dự thảo:

| Câu hỏi | Điều cần xác minh |
|---|---|
| Mục đích và phạm vi có rõ không? | Người đọc biết tài liệu áp dụng cho công việc, hệ thống và trường hợp nào |
| Tài liệu có phù hợp với chính sách và tiêu chuẩn không? | Không có yêu cầu mâu thuẫn hoặc vượt thẩm quyền |
| Vai trò và quyền quyết định đã rõ chưa? | Có người thực hiện, người chịu trách nhiệm cuối cùng và cấp phê duyệt |
| Đầu vào và đầu ra có xác định không? | Biết cần thông tin gì và kết quả nào phải được tạo |
| Các bước có trình tự và tiêu chí kiểm tra không? | Mỗi bước có hành động, người thực hiện và kết quả mong đợi |
| Nhánh ngoại lệ có được mô tả không? | Có cách dừng, xử lý lỗi và chuyển cấp |
| Work instruction có thể thực hiện được không? | Công cụ, quyền và thao tác đã được xác minh |
| Bằng chứng cần lưu đã rõ chưa? | Biết loại hồ sơ, nơi lưu và người chịu trách nhiệm |
| Đã thử nghiệm với người dùng chưa? | Đã walkthrough hoặc thử trên môi trường phù hợp |
| Kiểm soát tài liệu đã đầy đủ chưa? | Có chủ sở hữu, người phê duyệt, phiên bản và ngày hiệu lực |
| Đã có kế hoạch đào tạo và rà soát chưa? | Người dùng nhận được bản hiện hành và biết cách phản hồi |

## 20. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Phân biệt policy, standard, procedure, work instruction, form và record.
2. Giải thích khi nào cần procedure và khi nào cần work instruction.
3. Xây dựng cấu trúc procedure với mục đích, phạm vi, vai trò, trình tự, ngoại lệ và hồ sơ.
4. Viết hướng dẫn thao tác có điều kiện trước khi làm, hành động, kết quả mong đợi và cách xác minh.
5. Gắn trách nhiệm và quyền phê duyệt vào các bước bằng mô tả vai trò hoặc RACI.
6. Xác định mức chi tiết phù hợp với rủi ro và năng lực người thực hiện.
7. Quản lý vòng đời, phiên bản, phê duyệt, phân phối và rà soát tài liệu.
8. Thu thập bằng chứng và theo dõi hiệu quả để cải tiến quy trình.

Procedure và work instruction có giá trị khi người sử dụng thực hiện được công việc đúng thẩm quyền, kết quả có thể xác minh và bằng chứng được lưu có kiểm soát. Khi tài liệu được xây dựng dựa trên rủi ro, thử nghiệm với người dùng và cập nhật theo thay đổi thực tế, tổ chức có cơ sở tốt hơn để duy trì chính sách, phân định trách nhiệm và chứng minh hoạt động quản trị rủi ro an toàn thông tin.
