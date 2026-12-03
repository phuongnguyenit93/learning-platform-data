# Soạn thảo policy

Policy (chính sách) là văn bản quản trị thể hiện định hướng, cam kết, nguyên tắc và yêu cầu bắt buộc của tổ chức đối với một lĩnh vực. Trong an toàn thông tin, policy xác định tổ chức cần bảo vệ điều gì, ai chịu trách nhiệm, những nguyên tắc nào phải tuân thủ và cách xử lý khi yêu cầu không được đáp ứng. Chính sách tạo cơ sở để xây dựng tiêu chuẩn, quy trình, hướng dẫn và hoạt động giám sát.

Trong module **SECURITY_GOVERNANCE_RISK**, soạn thảo policy giúp kết nối mục tiêu quản trị với khẩu vị rủi ro, nghĩa vụ tuân thủ, trách nhiệm và bằng chứng. Một chính sách có ích cần phù hợp với bối cảnh tổ chức, được cấp có thẩm quyền phê duyệt, dễ hiểu, có thể triển khai và được rà soát khi rủi ro hoặc hoạt động thay đổi.

## 1. Policy là gì và dùng để làm gì?

Policy là tuyên bố chính thức của tổ chức về cách quản lý một lĩnh vực và những yêu cầu mà các đối tượng thuộc phạm vi phải tuân thủ. Chính sách an toàn thông tin thường đặt ra nguyên tắc bảo vệ thông tin, hệ thống và dịch vụ; xác định trách nhiệm của lãnh đạo, nhân viên, nhà thầu và bên thứ ba; đồng thời quy định cơ chế giám sát, xử lý ngoại lệ và rà soát.

Một policy tốt giúp:

- Chuyển mục tiêu kinh doanh và định hướng quản trị thành yêu cầu có thể áp dụng.
- Thể hiện cam kết của lãnh đạo đối với an toàn thông tin và quản lý rủi ro.
- Xác định phạm vi, trách nhiệm và quyền quyết định.
- Thiết lập nguyên tắc thống nhất cho các đơn vị và hệ thống.
- Tạo căn cứ để xây dựng tiêu chuẩn, quy trình và hướng dẫn.
- Làm cơ sở đánh giá tuân thủ, xử lý ngoại lệ và báo cáo rủi ro.
- Cung cấp bằng chứng về định hướng và trách nhiệm quản trị khi kiểm toán.

Chính sách không cần mô tả mọi thao tác kỹ thuật. Ví dụ, policy có thể yêu cầu quyền truy cập phải được cấp theo nhu cầu công việc, được phê duyệt và rà soát định kỳ. Tiêu chuẩn sẽ quy định yêu cầu kỹ thuật cụ thể; procedure mô tả luồng đề nghị, phê duyệt, cấp và thu hồi quyền; work instruction hướng dẫn thao tác trong công cụ quản lý danh tính.

## 2. Phân biệt policy với các loại tài liệu khác

Các loại tài liệu trong hệ thống quản trị có liên hệ với nhau nhưng phục vụ những mục đích khác nhau. Tên gọi có thể khác nhau giữa các tổ chức; điều quan trọng là định nghĩa và áp dụng nhất quán.

| Loại tài liệu | Câu hỏi chính | Nội dung |
|---|---|---|
| Policy (chính sách) | Tổ chức yêu cầu và cam kết điều gì? | Định hướng, nguyên tắc, phạm vi, trách nhiệm và yêu cầu cấp cao |
| Standard (tiêu chuẩn) | Yêu cầu tối thiểu hoặc tiêu chí bắt buộc là gì? | Thông số, cấu hình, ngưỡng và tiêu chí có thể kiểm tra |
| Procedure (quy trình) | Công việc được thực hiện theo trình tự và trách nhiệm nào? | Các bước, vai trò, điểm quyết định, ngoại lệ và hồ sơ |
| Work instruction (hướng dẫn công việc) | Một nhiệm vụ cụ thể được thao tác như thế nào? | Điều kiện trước khi làm, thao tác, kết quả mong đợi và xử lý lỗi |
| Guideline (hướng dẫn khuyến nghị) | Nên thực hiện theo cách nào? | Cách làm tốt, khuyến nghị và ví dụ áp dụng |
| Record (hồ sơ) | Điều gì đã thực sự xảy ra? | Bằng chứng về phê duyệt, thực hiện, giám sát và kết quả |

Policy thường có phạm vi rộng và ổn định hơn các tài liệu triển khai. Nếu đưa các lệnh kỹ thuật, đường dẫn giao diện hoặc từng bước vận hành vào chính sách, mỗi thay đổi công cụ có thể buộc tổ chức sửa chính sách và xin phê duyệt lại. Hãy giữ chính sách ở mức nguyên tắc và yêu cầu, sau đó dẫn chiếu đến tài liệu triển khai được quản lý riêng.

~~~mermaid
flowchart TD
    G[Mục tiêu và bối cảnh tổ chức]
    R[Khẩu vị rủi ro và nghĩa vụ]
    P[Policy<br/>Định hướng và yêu cầu]
    S[Standard<br/>Tiêu chí bắt buộc]
    PR[Procedure<br/>Trình tự và trách nhiệm]
    W[Work instruction<br/>Thao tác chi tiết]
    E[Hồ sơ và bằng chứng]
    G --> P
    R --> P
    P --> S
    P --> PR
    S --> PR
    PR --> W
    PR --> E
    W --> E
~~~

## 3. Xác định nhu cầu và lý do ban hành

Không nên bắt đầu bằng việc mở mẫu tài liệu rồi viết các điều khoản chung chung. Trước hết, cần xác định vấn đề quản trị mà policy sẽ giải quyết.

Nhu cầu xây dựng hoặc sửa đổi chính sách có thể xuất phát từ:

- Chiến lược, mục tiêu hoặc thay đổi mô hình hoạt động.
- Rủi ro mới hoặc thay đổi về mức độ nghiêm trọng của rủi ro hiện có.
- Sự cố, vi phạm, phát hiện kiểm toán hoặc điểm yếu trong kiểm soát.
- Yêu cầu pháp lý, quy định ngành, hợp đồng hoặc cam kết với khách hàng.
- Thay đổi công nghệ, dữ liệu, hệ thống, nhà cung cấp hoặc cách làm việc.
- Khoảng trống về trách nhiệm, quyền hạn hoặc cơ chế giám sát.
- Chính sách hiện tại đã lỗi thời, mâu thuẫn hoặc không thể triển khai.

Một đề xuất policy nên nêu vấn đề, hậu quả nếu không xử lý, đối tượng chịu ảnh hưởng, mục tiêu mong muốn và lý do cần một chính sách cấp tổ chức. Nếu vấn đề chỉ liên quan đến cách thao tác của một nhóm, procedure hoặc work instruction có thể là tài liệu phù hợp hơn.

## 4. Xác định phạm vi và đối tượng áp dụng

Phạm vi phải đủ rõ để người đọc biết ai và điều gì chịu sự điều chỉnh. Policy có thể áp dụng cho toàn tổ chức hoặc một lĩnh vực, đơn vị, loại thông tin, hệ thống hay dịch vụ cụ thể.

Cần xem xét:

- Đơn vị, chi nhánh, địa điểm và quy trình thuộc phạm vi.
- Nhân viên, quản lý, nhà thầu, tư vấn, nhà cung cấp và bên thứ ba có liên quan.
- Dữ liệu, tài sản, ứng dụng, hạ tầng và dịch vụ được điều chỉnh.
- Hoạt động nội bộ, làm việc từ xa, sử dụng thiết bị cá nhân hoặc dịch vụ đám mây khi có liên quan.
- Các trường hợp loại trừ, giới hạn và lý do.
- Mối liên hệ với chính sách khác và các nghĩa vụ theo hợp đồng.

Ví dụ, một chính sách phân loại và xử lý thông tin có thể áp dụng cho mọi nhân viên, nhà thầu và bên xử lý dữ liệu thay mặt tổ chức; bao gồm thông tin ở dạng điện tử, giấy và trao đổi bằng lời nói. Nếu chỉ ghi “áp dụng cho toàn bộ hệ thống”, người đọc có thể không biết chính sách có bao gồm dữ liệu giấy, bản sao lưu hoặc dịch vụ thuê ngoài hay không.

Phạm vi cần được diễn đạt chính xác nhưng không nên đưa vào những đối tượng mà tổ chức không có quyền điều chỉnh trực tiếp. Với bên thứ ba, chính sách nội bộ có thể yêu cầu đơn vị quản lý hợp đồng đưa nghĩa vụ tương ứng vào hợp đồng và giám sát việc thực hiện.

## 5. Thu thập căn cứ trước khi viết

Chính sách cần phản ánh bối cảnh và căn cứ của tổ chức. Người soạn nên thu thập thông tin từ các nguồn có thẩm quyền, đồng thời ghi lại giả định và điểm còn cần xác minh.

Các đầu vào thường gồm:

- Chiến lược, mục tiêu kinh doanh và mô hình hoạt động.
- Khẩu vị rủi ro, ngưỡng chịu đựng và tiêu chí đánh giá rủi ro.
- Danh mục tài sản, phân loại dữ liệu và các hệ thống trọng yếu.
- Hồ sơ rủi ro, sự cố, phát hiện kiểm toán và kế hoạch khắc phục.
- Cơ cấu quản trị, vai trò, quyền hạn và ma trận trách nhiệm.
- Chính sách, tiêu chuẩn và quy trình hiện có.
- Yêu cầu pháp lý, quy định ngành, hợp đồng và cam kết dịch vụ.
- Phụ thuộc vào nhà cung cấp, nền tảng đám mây và nhà thầu phụ.
- Năng lực, nguồn lực và khả năng triển khai kiểm soát.

Cần xác minh hiệu lực và phạm vi của từng căn cứ. Một yêu cầu hợp đồng có thể chỉ áp dụng cho một khách hàng hoặc dịch vụ cụ thể; không nên biến nó thành yêu cầu chung của toàn tổ chức nếu chưa có quyết định quản trị phù hợp. Tương tự, không nên viện dẫn một quy định pháp lý nếu chưa xác nhận quy định đó áp dụng cho tổ chức và hoạt động đang xét.

## 6. Liên kết policy với rủi ro và khẩu vị rủi ro

Chính sách phải hỗ trợ tổ chức quản lý những rủi ro có thể ảnh hưởng đến mục tiêu. Vì vậy, người soạn cần hiểu rủi ro nào chính sách nhằm kiểm soát và yêu cầu nào giúp giảm khả năng xảy ra hoặc tác động.

Có thể xây dựng mối liên hệ theo trình tự:

1. Xác định mục tiêu cần bảo vệ.
2. Xác định tài sản, dữ liệu, quy trình và bên liên quan.
3. Nhận diện kịch bản rủi ro quan trọng.
4. Xác định nguyên tắc và yêu cầu quản trị cần có.
5. Chỉ rõ vai trò chịu trách nhiệm và cấp quyết định.
6. Xác định cách triển khai, theo dõi và xử lý ngoại lệ.

Ví dụ, nếu tổ chức có rủi ro nhân viên hoặc nhà cung cấp truy cập dữ liệu nhạy cảm vượt quá nhu cầu công việc, policy quản lý truy cập có thể yêu cầu:

- Quyền truy cập phải dựa trên nhiệm vụ và nguyên tắc đặc quyền tối thiểu.
- Việc cấp quyền phải có yêu cầu và phê duyệt phù hợp.
- Quyền đặc quyền phải được kiểm soát chặt hơn và có khả năng truy vết.
- Quyền phải được rà soát khi thay đổi vai trò và thu hồi khi không còn cần thiết.
- Ngoại lệ phải có căn cứ, thời hạn và người có thẩm quyền chấp nhận.

Khẩu vị rủi ro giúp xác định mức độ chặt chẽ và ngưỡng cần báo cáo. Những rủi ro có thể gây vi phạm pháp luật, ảnh hưởng nghiêm trọng đến cá nhân hoặc làm gián đoạn dịch vụ thiết yếu có thể cần yêu cầu bắt buộc và cơ chế leo thang rõ ràng. Policy không nên tự đặt ra mức chấp nhận rủi ro nếu thẩm quyền đó thuộc lãnh đạo hoặc cơ quan quản trị.

## 7. Xác định chủ sở hữu và các bên tham gia soạn thảo

Policy là tài liệu quản trị nên phải có chủ sở hữu và cấp phê duyệt. Người soạn không mặc nhiên là người có quyền ban hành.

Các vai trò thường gặp:

| Vai trò | Trách nhiệm |
|---|---|
| Sponsor hoặc lãnh đạo bảo trợ | Xác nhận nhu cầu, hỗ trợ nguồn lực và đưa vấn đề đến cấp quyết định |
| Policy owner (chủ sở hữu chính sách) | Chịu trách nhiệm về nội dung, tính phù hợp, triển khai và rà soát |
| Người soạn | Thu thập đầu vào, xây dựng dự thảo và quản lý phản hồi |
| An toàn thông tin/quản lý rủi ro | Đánh giá rủi ro, yêu cầu bảo vệ và tính nhất quán với khung quản trị |
| Pháp chế/tuân thủ/quyền riêng tư | Rà soát nghĩa vụ, phạm vi áp dụng và nội dung liên quan |
| Đơn vị nghiệp vụ và công nghệ | Xác nhận tính khả thi, tác động vận hành và nguồn lực |
| Nhân sự/truyền thông nội bộ | Hỗ trợ phổ biến, đào tạo và xác nhận tiếp nhận |
| Cấp phê duyệt | Phê duyệt chính sách theo thẩm quyền đã quy định |

Một policy owner cần có đủ thẩm quyền điều phối các đơn vị liên quan. Nếu chính sách áp dụng toàn tổ chức, chủ sở hữu cần có khả năng yêu cầu đơn vị triển khai và báo cáo. Nếu chính sách chỉ áp dụng một hệ thống hoặc lĩnh vực, chủ sở hữu có thể là lãnh đạo phụ trách lĩnh vực đó, theo cơ chế phân quyền.

## 8. Cấu trúc khuyến nghị của một policy

Cấu trúc nên thống nhất trong tổ chức để người đọc dễ tìm thông tin. Một mẫu tham khảo gồm:

| Phần | Nội dung |
|---|---|
| Tiêu đề và thông tin kiểm soát | Mã, tên, phiên bản, chủ sở hữu, người phê duyệt, ngày hiệu lực |
| 1. Mục đích | Vấn đề cần giải quyết và kết quả mong muốn |
| 2. Phạm vi | Đối tượng, dữ liệu, hệ thống, hoạt động và trường hợp áp dụng |
| 3. Căn cứ và tài liệu liên quan | Nghĩa vụ, khung quản trị, tiêu chuẩn và chính sách liên quan |
| 4. Thuật ngữ | Định nghĩa các khái niệm cần hiểu thống nhất |
| 5. Nguyên tắc | Các nguyên tắc quản trị và yêu cầu nền tảng |
| 6. Chính sách và yêu cầu | Những điều bắt buộc phải thực hiện |
| 7. Vai trò và trách nhiệm | Chủ sở hữu, người thực hiện, giám sát và phê duyệt |
| 8. Ngoại lệ | Điều kiện, thẩm quyền, thời hạn và biện pháp bù đắp |
| 9. Giám sát và xử lý vi phạm | Cách theo dõi, báo cáo và xử lý không tuân thủ |
| 10. Rà soát và cập nhật | Chu kỳ, sự kiện kích hoạt và trách nhiệm cập nhật |
| Phụ lục (nếu cần) | Ma trận trách nhiệm, thuật ngữ hoặc tài liệu tham chiếu |

Không phải chính sách nào cũng cần đầy đủ mọi mục. Hãy điều chỉnh theo chủ đề và mức độ rủi ro. Nếu một phần không áp dụng, có thể bỏ hoặc ghi rõ lý do theo mẫu tài liệu của tổ chức.

## 9. Viết mục đích, nguyên tắc và yêu cầu chính sách

**Mục đích** nên nêu chính sách tồn tại để giải quyết vấn đề gì, bảo vệ mục tiêu nào và hỗ trợ quyết định quản trị nào. Tránh những câu chung chung như “nhằm bảo đảm an toàn thông tin tốt nhất” mà không xác định đối tượng hoặc kết quả.

**Nguyên tắc** thể hiện định hướng ổn định, chẳng hạn:

- Thông tin được bảo vệ theo mức độ nhạy cảm và giá trị đối với tổ chức.
- Quyền truy cập được giới hạn theo nhiệm vụ và nhu cầu hợp lệ.
- Rủi ro được quản lý theo mức tác động đến mục tiêu và khẩu vị rủi ro.
- Trách nhiệm được phân định và có thể giải trình.
- Kiểm soát cần được theo dõi và cải tiến dựa trên bằng chứng.

**Yêu cầu chính sách** cần diễn đạt đủ rõ để đơn vị triển khai và người đánh giá có thể xác định việc tuân thủ. Một yêu cầu thường có các thành phần:

- Đối tượng chịu trách nhiệm.
- Hành động hoặc điều kiện bắt buộc.
- Phạm vi áp dụng.
- Thời điểm hoặc sự kiện kích hoạt.
- Ngoại lệ hoặc cấp phê duyệt nếu có.
- Cách chứng minh hoặc giám sát.

Ví dụ:

| Câu viết yếu | Câu yêu cầu rõ hơn |
|---|---|
| Tài khoản cần được bảo vệ tốt | Tài khoản truy cập hệ thống của tổ chức phải được định danh duy nhất và bảo vệ bằng cơ chế xác thực được phê duyệt |
| Quyền truy cập nên được kiểm tra thường xuyên | Chủ sở hữu hệ thống phải bảo đảm quyền truy cập được rà soát theo tần suất do tiêu chuẩn quản lý truy cập quy định và lưu kết quả |
| Dữ liệu quan trọng phải an toàn | Dữ liệu được phân loại theo chính sách phân loại thông tin phải được bảo vệ bằng các biện pháp tương ứng với mức phân loại |
| Nhà cung cấp cần tuân thủ | Đơn vị quản lý quan hệ nhà cung cấp phải xác định và đưa yêu cầu an toàn thông tin phù hợp vào hợp đồng trước khi dịch vụ xử lý dữ liệu hoặc kết nối hệ thống |

Các từ “phải”, “không được”, “cần” và “nên” cần được định nghĩa trong quy định kiểm soát tài liệu. Thông thường, “phải” biểu thị yêu cầu bắt buộc, “không được” biểu thị hành vi bị cấm, còn “nên” biểu thị khuyến nghị. Tránh dùng lẫn lộn khiến người đọc không biết yêu cầu nào bắt buộc.

## 10. Giữ yêu cầu có thể triển khai và đo lường

Một policy có nhiều tuyên bố đúng nhưng không xác định ai làm, khi nào và bằng chứng gì sẽ khó áp dụng. Trước khi giữ một điều khoản, hãy kiểm tra:

- Có vai trò hoặc đơn vị chịu trách nhiệm rõ ràng không?
- Người đó có thẩm quyền và nguồn lực thực hiện không?
- Yêu cầu có thể được chuyển thành tiêu chuẩn hoặc quy trình không?
- Có cách xác minh việc tuân thủ không?
- Yêu cầu có phù hợp với hệ thống và năng lực hiện có không?
- Có xung đột với chính sách, hợp đồng hoặc nghĩa vụ khác không?
- Nếu chưa thể đáp ứng ngay, có lộ trình và cơ chế ngoại lệ được phê duyệt không?

Tránh đưa vào chính sách những cam kết tuyệt đối mà tổ chức không thể chứng minh, chẳng hạn “không bao giờ xảy ra sự cố” hoặc “mọi rủi ro đều được loại bỏ”. Quản lý rủi ro hướng đến nhận diện, giảm thiểu, theo dõi và chấp nhận có thẩm quyền đối với rủi ro còn lại.

Cũng cần tránh đặt thời hạn hoặc ngưỡng tùy ý. Nếu cần thời gian xử lý lỗ hổng, chu kỳ rà soát quyền hoặc thời hạn thông báo sự cố, nên căn cứ vào mức độ rủi ro, nghĩa vụ áp dụng và năng lực thực tế; có thể quy định chi tiết trong tiêu chuẩn hoặc procedure để dễ điều chỉnh.

## 11. Tham vấn và đánh giá tác động dự thảo

Policy có thể ảnh hưởng đến nhiều đơn vị. Tham vấn giúp phát hiện yêu cầu thiếu khả thi, xung đột trách nhiệm và tác động chưa được tính đến.

Những bên nên được tham vấn tùy phạm vi:

- Lãnh đạo đơn vị và chủ sở hữu quy trình.
- An toàn thông tin, quản lý rủi ro và tuân thủ.
- Pháp chế và bộ phận quyền riêng tư.
- Công nghệ thông tin, kiến trúc, vận hành và phát triển hệ thống.
- Nhân sự, mua sắm và quản lý nhà cung cấp.
- Người sử dụng hoặc nhóm chịu tác động trực tiếp.

Khi gửi dự thảo, cần nêu rõ mục tiêu, phạm vi, các thay đổi chính, thời hạn phản hồi và cách gửi ý kiến. Người soạn nên lập bảng xử lý góp ý để ghi nhận nội dung, người góp ý, quyết định chấp nhận hoặc từ chối và lý do.

Đánh giá tác động nên xem xét:

- Thay đổi trách nhiệm và quyền hạn.
- Nguồn lực, ngân sách và công cụ cần thiết.
- Tác động đến quy trình, hợp đồng và hệ thống hiện tại.
- Khả năng đáp ứng của nhà cung cấp.
- Thời gian chuyển tiếp và nhu cầu đào tạo.
- Rủi ro phát sinh khi triển khai hoặc khi chưa thể đáp ứng.
- Các chính sách, tiêu chuẩn và quy trình cần sửa đổi đồng bộ.

Nếu một yêu cầu chưa thể áp dụng ngay cho tất cả đơn vị, dự thảo cần có lộ trình chuyển tiếp được cấp có thẩm quyền phê duyệt, cùng thời hạn và biện pháp kiểm soát tạm thời.

## 12. Rà soát tính nhất quán và chất lượng nội dung

Trước khi trình phê duyệt, người soạn cần rà soát toàn bộ dự thảo để phát hiện nội dung mâu thuẫn hoặc thiếu căn cứ.

Các câu hỏi kiểm tra:

- Mục đích có phù hợp với vấn đề đã xác định không?
- Phạm vi có rõ và nhất quán trong toàn văn không?
- Thuật ngữ có được dùng thống nhất không?
- Các yêu cầu có mâu thuẫn với chính sách hoặc tiêu chuẩn khác không?
- Vai trò và thẩm quyền có phù hợp với cơ cấu tổ chức không?
- Yêu cầu có thể triển khai và xác minh không?
- Ngoại lệ có được giới hạn và có người phê duyệt không?
- Tài liệu tham chiếu có chính xác và còn hiệu lực không?
- Có cam kết hoặc tuyên bố nào vượt quá khả năng thực hiện không?
- Người chịu tác động có thể hiểu điều cần làm không?

Có thể tổ chức một buổi walkthrough với đại diện các đơn vị. Hãy đưa ra tình huống cụ thể và yêu cầu họ giải thích chính sách áp dụng thế nào. Nếu hai đơn vị hiểu cùng một điều khoản theo hai cách khác nhau, cần làm rõ câu chữ hoặc bổ sung tiêu chí.

## 13. Phê duyệt chính sách theo thẩm quyền

Chính sách chỉ trở thành yêu cầu chính thức sau khi được phê duyệt theo cơ chế của tổ chức. Cấp phê duyệt phụ thuộc vào phạm vi và mức độ ảnh hưởng.

Ví dụ:

- Chính sách cấp tổ chức có thể cần lãnh đạo điều hành hoặc hội đồng quản trị phê duyệt.
- Chính sách chuyên môn có thể được lãnh đạo chức năng phê duyệt trong phạm vi ủy quyền.
- Phụ lục hoặc thay đổi kỹ thuật có thể được phê duyệt theo cơ chế quản lý tài liệu nếu không làm thay đổi nguyên tắc hoặc mức rủi ro đã được chấp thuận.

Hồ sơ trình phê duyệt nên bao gồm:

- Lý do và mục tiêu ban hành.
- Phạm vi và đối tượng áp dụng.
- Tóm tắt yêu cầu chính và thay đổi so với phiên bản hiện tại.
- Căn cứ rủi ro, pháp lý và nghiệp vụ.
- Kết quả tham vấn và các ý kiến chưa thống nhất.
- Tác động nguồn lực, chi phí và lộ trình triển khai.
- Rủi ro còn lại hoặc ngoại lệ cần quyết định.
- Chủ sở hữu chính sách, ngày hiệu lực và kế hoạch rà soát.

Bằng chứng phê duyệt cần ghi người phê duyệt, thẩm quyền, ngày và phiên bản được phê duyệt. Không nên dùng một email không rõ nội dung hoặc một bản dự thảo chưa xác định phiên bản làm bằng chứng ban hành chính thức.

## 14. Công bố, truyền đạt và triển khai

Một policy đã được phê duyệt nhưng người cần tuân thủ không biết đến thì chưa tạo ra hiệu quả quản trị. Kế hoạch công bố cần xác định:

- Nơi lưu bản chính thức và cách người dùng truy cập.
- Đối tượng cần nhận thông báo hoặc đào tạo.
- Kênh truyền đạt và người chịu trách nhiệm.
- Thời điểm có hiệu lực và giai đoạn chuyển tiếp.
- Các quy trình, tiêu chuẩn hoặc biểu mẫu cần ban hành kèm.
- Cách xác nhận người dùng đã tiếp nhận hoặc hoàn thành đào tạo.
- Cách tiếp nhận câu hỏi và báo cáo khó khăn khi triển khai.

Mức độ truyền đạt nên tương ứng với tác động. Một chính sách có ảnh hưởng đến toàn bộ nhân viên có thể cần thông báo rộng và đào tạo nhận thức; một chính sách kỹ thuật chuyên sâu có thể cần đào tạo theo vai trò cho quản trị viên, nhà phát triển và chủ sở hữu hệ thống.

Đối với nhà cung cấp và bên thứ ba, tổ chức cần xác định yêu cầu nào phải được truyền đạt và đưa vào hợp đồng. Không nên giả định rằng việc đăng chính sách trên cổng nội bộ tự động ràng buộc các bên bên ngoài.

## 15. Quản lý ngoại lệ đối với policy

Có trường hợp một đơn vị chưa thể đáp ứng đầy đủ yêu cầu vì giới hạn kỹ thuật, phụ thuộc nhà cung cấp hoặc nhu cầu hoạt động. Ngoại lệ cần được quản lý có kiểm soát.

Một yêu cầu ngoại lệ nên ghi:

- Điều khoản và hệ thống hoặc hoạt động chịu ảnh hưởng.
- Lý do không thể đáp ứng và thời gian cần ngoại lệ.
- Rủi ro phát sinh và mức rủi ro còn lại.
- Biện pháp kiểm soát bù đắp.
- Người chịu trách nhiệm và đơn vị liên quan.
- Người có thẩm quyền xem xét, phê duyệt.
- Ngày bắt đầu, ngày hết hạn và điều kiện rà soát.
- Kế hoạch đưa hoạt động trở lại tuân thủ.

Ngoại lệ không được tự động gia hạn. Khi gần hết hạn, chủ sở hữu phải đánh giá lại rủi ro và trình phê duyệt mới nếu vẫn cần. Nếu rủi ro vượt khẩu vị hoặc thuộc lĩnh vực không được phép ngoại lệ theo nghĩa vụ bắt buộc, cần dừng hoạt động hoặc trình cấp có thẩm quyền xem xét phương án khác.

Tất cả ngoại lệ cần được ghi nhận tập trung để tổ chức biết đang có những yêu cầu nào chưa được đáp ứng, ai chịu trách nhiệm và khi nào phải xử lý.

## 16. Giám sát tuân thủ và xử lý vi phạm

Policy cần quy định cơ chế theo dõi để biết yêu cầu có được thực hiện hay không. Trách nhiệm giám sát có thể được phân bổ cho quản lý đơn vị, chủ sở hữu kiểm soát, chức năng an toàn thông tin, tuân thủ và kiểm toán nội bộ theo vai trò của từng bên.

Cần phân biệt:

- **Theo dõi vận hành:** đơn vị thực hiện kiểm tra thường xuyên trong hoạt động.
- **Giám sát chuyên môn:** chức năng tuyến thứ hai tổng hợp, phân tích và thách thức kết quả.
- **Đánh giá độc lập:** kiểm toán nội bộ hoặc bên đánh giá độc lập xem xét thiết kế và hiệu lực kiểm soát theo phạm vi được giao.

Chỉ số có thể gồm tỷ lệ hoàn thành đào tạo, tỷ lệ rà soát quyền đúng hạn, số ngoại lệ còn hiệu lực, số phát hiện quá hạn và số sự cố liên quan đến yêu cầu chính sách. Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng báo cáo.

Khi phát hiện không tuân thủ, cần xác định mức độ, nguyên nhân, tác động và biện pháp xử lý. Việc xử lý có thể gồm khắc phục, đào tạo, thu hồi quyền, thay đổi kiểm soát hoặc áp dụng cơ chế kỷ luật theo quy định nội bộ và pháp luật áp dụng. Chính sách cần dẫn chiếu cơ chế xử lý phù hợp, không tự đặt hình thức kỷ luật vượt thẩm quyền.

## 17. Rà soát và cập nhật policy trong vòng đời

Chính sách cần được rà soát định kỳ và khi có thay đổi quan trọng. Chủ sở hữu chính sách chịu trách nhiệm khởi động việc rà soát, thu thập ý kiến và trình phê duyệt sửa đổi.

Các sự kiện có thể kích hoạt rà soát:

- Chiến lược, cơ cấu hoặc mô hình hoạt động thay đổi.
- Xuất hiện rủi ro mới hoặc xảy ra sự cố nghiêm trọng.
- Có thay đổi về pháp luật, quy định ngành hoặc nghĩa vụ hợp đồng.
- Công nghệ, dữ liệu, hệ thống hoặc nhà cung cấp thay đổi.
- Kết quả kiểm toán hoặc giám sát cho thấy yêu cầu không hiệu quả.
- Có nhiều ngoại lệ hoặc vi phạm lặp lại.
- Vai trò, quyền hạn hoặc khẩu vị rủi ro được điều chỉnh.

Mỗi lần rà soát cần ghi ngày, người thực hiện, phạm vi, kết quả và quyết định giữ nguyên hoặc sửa đổi. Nếu không thay đổi, vẫn nên lưu bằng chứng rằng nội dung đã được xem xét và tiếp tục phù hợp.

Khi sửa đổi, cần đánh giá tác động đến tiêu chuẩn, procedure, work instruction, hợp đồng và chương trình đào tạo liên quan. Phiên bản cũ phải được đánh dấu hết hiệu lực hoặc lưu trữ theo quy định; người dùng cần biết phiên bản nào đang được áp dụng.

## 18. Ví dụ thực hành: Soạn thảo chính sách an toàn thông tin

Giả sử một doanh nghiệp cung cấp dịch vụ trực tuyến xử lý dữ liệu khách hàng, sử dụng nền tảng đám mây và có nhân viên làm việc từ xa. Doanh nghiệp cần một chính sách an toàn thông tin cấp tổ chức.

**Bước 1 — Xác định nhu cầu:** các hệ thống lưu dữ liệu khách hàng, quyền truy cập của nhân viên và phụ thuộc nhà cung cấp làm phát sinh rủi ro lộ dữ liệu, sửa đổi trái phép và gián đoạn dịch vụ.

**Bước 2 — Xác định phạm vi:** chính sách áp dụng cho lãnh đạo, nhân viên, nhà thầu và các bên được cấp quyền truy cập; bao gồm dữ liệu, thiết bị, ứng dụng, hạ tầng và dịch vụ được sử dụng cho hoạt động của doanh nghiệp.

**Bước 3 — Thu thập căn cứ:** xem mục tiêu kinh doanh, khẩu vị rủi ro, danh mục tài sản, phân loại dữ liệu, nghĩa vụ hợp đồng, kết quả đánh giá rủi ro và các chính sách hiện có.

**Bước 4 — Xác định nguyên tắc:** thông tin được bảo vệ theo mức độ nhạy cảm; quyền truy cập theo nhiệm vụ; rủi ro được đánh giá và xử lý; trách nhiệm được giao rõ; hoạt động quan trọng có bằng chứng.

**Bước 5 — Soạn yêu cầu:** dự thảo quy định trách nhiệm lãnh đạo, chủ sở hữu tài sản, người dùng và nhà cung cấp; yêu cầu quản lý truy cập, bảo vệ dữ liệu, giám sát, ứng phó sự cố và liên tục kinh doanh.

**Bước 6 — Tham vấn:** lấy ý kiến công nghệ, an toàn thông tin, pháp chế, nhân sự, mua sắm và các đơn vị nghiệp vụ; ghi nhận các điểm chưa khả thi và điều chỉnh.

**Bước 7 — Phê duyệt:** trình cấp có thẩm quyền cùng hồ sơ rủi ro, tác động nguồn lực và kế hoạch triển khai.

**Bước 8 — Công bố và theo dõi:** ban hành phiên bản chính thức, đào tạo theo vai trò, triển khai tiêu chuẩn và quy trình, theo dõi ngoại lệ và báo cáo kết quả.

Một trích đoạn yêu cầu có thể viết như sau:

> **Quản lý quyền truy cập:** Mọi quyền truy cập vào thông tin và hệ thống của tổ chức phải phục vụ mục đích công việc hợp lệ, được cấp theo phê duyệt của người có thẩm quyền và giới hạn ở mức cần thiết. Chủ sở hữu hệ thống phải bảo đảm quyền được rà soát theo yêu cầu của tiêu chuẩn quản lý truy cập. Quyền không còn cần thiết phải được thu hồi kịp thời và có bằng chứng.

Đây là ví dụ về cách diễn đạt ở cấp chính sách. Tần suất rà soát, thời hạn thu hồi và cách thao tác cần được quy định trong tài liệu triển khai tương ứng dựa trên mức độ rủi ro.

## 19. Ví dụ cấu trúc rút gọn của policy

Một chính sách an toàn thông tin có thể có bố cục rút gọn như sau:

~~~text
TÊN: CHÍNH SÁCH AN TOÀN THÔNG TIN

Thông tin kiểm soát
- Mã tài liệu:
- Phiên bản:
- Chủ sở hữu:
- Người phê duyệt:
- Ngày hiệu lực:
- Ngày rà soát tiếp theo:

1. Mục đích
Nêu mục tiêu bảo vệ thông tin, hệ thống và dịch vụ.

2. Phạm vi
Xác định đối tượng, dữ liệu, hệ thống và hoạt động áp dụng.

3. Nguyên tắc
Nêu các nguyên tắc quản trị và quản lý rủi ro.

4. Yêu cầu chính sách
4.1. Quản lý tài sản và phân loại thông tin
4.2. Quản lý danh tính và quyền truy cập
4.3. Bảo vệ dữ liệu và quyền riêng tư
4.4. Quản lý cấu hình và thay đổi
4.5. Giám sát và ứng phó sự cố
4.6. Sao lưu, khôi phục và liên tục kinh doanh
4.7. Quản lý nhà cung cấp và bên thứ ba
4.8. Nhận thức và trách nhiệm người dùng

5. Vai trò và trách nhiệm
Nêu trách nhiệm lãnh đạo, chủ sở hữu, quản lý, người dùng
và các chức năng giám sát.

6. Ngoại lệ
Nêu điều kiện, thẩm quyền, thời hạn và biện pháp bù đắp.

7. Giám sát và xử lý không tuân thủ
Nêu cơ chế báo cáo, kiểm tra và xử lý.

8. Rà soát và cập nhật
Nêu chủ sở hữu, chu kỳ và sự kiện kích hoạt rà soát.

Tài liệu liên quan
- Tiêu chuẩn, procedure, work instruction và biểu mẫu.
~~~

Bố cục này chỉ là khung tham khảo. Tổ chức cần chọn các chủ đề theo rủi ro và có thể ban hành một chính sách chung cùng các chính sách chuyên đề nếu phạm vi lớn.

## 20. Những sai lầm thường gặp khi soạn policy

- Viết chính sách như một tuyên bố khẩu hiệu, không có yêu cầu cụ thể.
- Đưa quá nhiều chi tiết kỹ thuật khiến chính sách nhanh lỗi thời.
- Không xác định rõ phạm vi và đối tượng phải tuân thủ.
- Không gắn yêu cầu với rủi ro, mục tiêu và nghĩa vụ thực tế.
- Dùng từ bắt buộc và khuyến nghị không nhất quán.
- Giao trách nhiệm cho “các bộ phận liên quan” mà không xác định chủ sở hữu.
- Đặt yêu cầu không có nguồn lực hoặc cách triển khai.
- Không tham vấn đơn vị chịu tác động trước khi trình phê duyệt.
- Không ghi nhận ý kiến chưa thống nhất và lý do quyết định.
- Để ngoại lệ không có thời hạn hoặc người phê duyệt.
- Không truyền đạt, đào tạo hoặc theo dõi sau khi ban hành.
- Không rà soát khi xảy ra sự cố hoặc thay đổi quan trọng.
- Coi việc ký ban hành là bằng chứng duy nhất cho hiệu lực của chính sách.

## 21. Danh sách tự rà soát trước khi trình phê duyệt

| Câu hỏi | Điều cần xác minh |
|---|---|
| Nhu cầu ban hành đã rõ chưa? | Có vấn đề, mục tiêu và lý do cần chính sách |
| Phạm vi có xác định cụ thể không? | Biết đối tượng, dữ liệu, hệ thống và hoạt động áp dụng |
| Căn cứ có chính xác không? | Đã xác minh yêu cầu, rủi ro và tài liệu liên quan |
| Yêu cầu có rõ và đo lường được không? | Có vai trò, hành động và cách kiểm tra |
| Trách nhiệm có được phân định không? | Có chủ sở hữu, đơn vị thực hiện, giám sát và cấp phê duyệt |
| Có thể triển khai không? | Đã xem xét nguồn lực, công cụ và thời gian chuyển tiếp |
| Có nhất quán với tài liệu khác không? | Không mâu thuẫn với chính sách, tiêu chuẩn và quy trình |
| Đã tham vấn các bên chưa? | Có phản hồi và bảng xử lý góp ý |
| Ngoại lệ có được kiểm soát không? | Có điều kiện, thẩm quyền, thời hạn và biện pháp bù đắp |
| Phê duyệt có đúng thẩm quyền không? | Có người phê duyệt, phiên bản và bằng chứng |
| Kế hoạch triển khai đã sẵn sàng chưa? | Có truyền đạt, đào tạo, tài liệu hỗ trợ và người phụ trách |
| Có cơ chế giám sát và rà soát không? | Có chỉ số, nguồn dữ liệu, chu kỳ và sự kiện kích hoạt |

## 22. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích mục đích và vai trò của policy trong hệ thống quản trị an toàn thông tin.
2. Phân biệt policy với standard, procedure, work instruction, guideline và record.
3. Xác định nhu cầu, phạm vi, đối tượng và căn cứ xây dựng chính sách.
4. Liên kết yêu cầu chính sách với mục tiêu, rủi ro, khẩu vị rủi ro và nghĩa vụ.
5. Xác định chủ sở hữu, các bên tham gia và cấp phê duyệt.
6. Viết mục đích, nguyên tắc và yêu cầu có thể triển khai, giám sát.
7. Tổ chức tham vấn, đánh giá tác động và xử lý góp ý.
8. Quản lý phê duyệt, công bố, ngoại lệ, giám sát và rà soát trong vòng đời chính sách.
9. Xác định hồ sơ và bằng chứng cần lưu để chứng minh chính sách được quản trị.

Một policy có chất lượng giúp người trong tổ chức hiểu điều gì được yêu cầu, vì sao yêu cầu đó tồn tại, ai chịu trách nhiệm và cách chứng minh việc thực hiện. Khi chính sách được xây dựng dựa trên rủi ro, phê duyệt đúng thẩm quyền, truyền đạt đến đúng đối tượng và rà soát theo thay đổi, tổ chức có nền tảng rõ ràng để quản trị an toàn thông tin và đưa ra quyết định có căn cứ.
