# Mapping giữa các framework

Tổ chức thường phải đáp ứng nhiều bộ khung và yêu cầu an toàn thông tin cùng lúc. Một hệ thống có thể nằm trong phạm vi hệ thống quản lý an toàn thông tin theo ISO/IEC 27001, được đánh giá theo NIST Cybersecurity Framework, sử dụng danh mục kiểm soát kỹ thuật của NIST SP 800-53 hoặc CIS Controls, đồng thời phải đáp ứng yêu cầu của khách hàng, hợp đồng và quy định ngành. Nếu mỗi framework được triển khai thành một chương trình riêng, tổ chức dễ tạo ra nhiều bộ chính sách, nhiều lần đánh giá và nhiều yêu cầu bằng chứng trùng lặp.

**Mapping giữa các framework (framework mapping/crosswalk)** là quá trình phân tích và ghi nhận mối quan hệ giữa các yêu cầu, mục tiêu, kiểm soát, hoạt động và bằng chứng của hai hoặc nhiều framework. Mapping giúp tổ chức nhận biết phần nào có thể dùng chung, phần nào chỉ tương đồng một phần, phần nào còn thiếu và phần nào cần kiểm soát riêng.

Trong SECURITY_GOVERNANCE_RISK, mapping hỗ trợ xây dựng khung kiểm soát thống nhất, giảm trùng lặp trong quản trị, đánh giá khoảng trống và liên kết nghĩa vụ với rủi ro, tài sản, chủ sở hữu và bằng chứng. Mapping có giá trị khi giúp tổ chức chứng minh một kiểm soát thực sự đáp ứng yêu cầu trong phạm vi cụ thể; một bảng ghép mã điều khoản đơn thuần chưa đủ chứng minh sự tuân thủ.

## 1. Mapping giữa các framework là gì?

Framework là một tập hợp có cấu trúc các nguyên tắc, mục tiêu, yêu cầu, thực hành hoặc kiểm soát được dùng để định hướng và đánh giá một lĩnh vực. Các framework có thể cùng đề cập một chủ đề như quản lý truy cập, ứng phó sự cố hoặc quản lý nhà cung cấp, nhưng khác nhau về mục đích, phạm vi, mức chi tiết và cách chứng minh.

Mapping xác định các mối quan hệ giữa những thành phần đó. Ví dụ, một quy trình quản lý quyền truy cập có thể hỗ trợ nhiều yêu cầu trong ISO/IEC 27001, NIST CSF, NIST SP 800-53 và CIS Controls. Tuy nhiên, từng framework có thể yêu cầu phạm vi, tần suất, trách nhiệm hoặc bằng chứng khác nhau.

Một mapping tốt cần trả lời:

- Hai yêu cầu đang được so sánh có cùng mục tiêu không?
- Một kiểm soát hiện có đáp ứng toàn bộ hay chỉ một phần yêu cầu?
- Phần nào được dùng chung và phần nào cần bổ sung?
- Bằng chứng nào chứng minh kiểm soát được thiết kế, triển khai và vận hành?
- Kiểm soát có áp dụng đúng phạm vi hệ thống, dữ liệu và đơn vị không?
- Có điều kiện, ngoại lệ hoặc yêu cầu riêng nào chưa được đáp ứng?
- Mapping dựa trên phiên bản framework nào và ai chịu trách nhiệm cập nhật?

### Mapping không chỉ là ghép mã

Hai framework có thể dùng từ ngữ giống nhau nhưng yêu cầu khác nhau. Ngược lại, hai yêu cầu có thể diễn đạt khác nhau nhưng cùng hướng đến một mục tiêu kiểm soát. Vì vậy, không nên ghép chỉ dựa vào tiêu đề, từ khóa hoặc mã điều khoản.

Ví dụ, hai yêu cầu cùng đề cập xác thực đa yếu tố (MFA), nhưng một yêu cầu có thể áp dụng cho mọi truy cập từ xa, trong khi yêu cầu khác chỉ áp dụng cho tài khoản đặc quyền hoặc hệ thống thuộc phạm vi cụ thể. Một cấu hình MFA có thể hỗ trợ cả hai, nhưng tổ chức phải chứng minh phạm vi bao phủ, ngoại lệ và hiệu quả vận hành theo từng yêu cầu.

## 2. Vì sao cần mapping giữa các framework?

Mapping giúp tổ chức điều phối các yêu cầu và kiểm soát theo một cách nhất quán.

- **Giảm trùng lặp:** nhận diện các hoạt động, chính sách, đánh giá và bằng chứng có thể dùng chung.
- **Phát hiện khoảng trống:** xác định yêu cầu chưa được đáp ứng hoặc chỉ được đáp ứng một phần.
- **Tạo góc nhìn kiểm soát thống nhất:** liên kết yêu cầu từ nhiều nguồn với một kiểm soát nội bộ có chủ sở hữu.
- **Hỗ trợ đánh giá và kiểm toán:** truy vết từ yêu cầu đến kiểm soát, bằng chứng và kết quả vận hành.
- **Ưu tiên đầu tư:** tìm kiểm soát dùng chung có thể giảm nhiều rủi ro hoặc đáp ứng nhiều yêu cầu.
- **Quản lý thay đổi:** xác định tác động khi một framework hoặc phiên bản được cập nhật.
- **Hỗ trợ hợp đồng và khách hàng:** tái sử dụng bằng chứng phù hợp mà vẫn giữ yêu cầu riêng của từng khách hàng.
- **Giảm chi phí vận hành:** tránh yêu cầu cùng một đơn vị cung cấp cùng loại bằng chứng nhiều lần nếu dữ liệu và phạm vi tương đương.

Mapping cũng giúp nhận diện nơi các framework không thể thay thế cho nhau. Một chứng nhận hoặc báo cáo theo một framework không tự động chứng minh tổ chức đáp ứng mọi yêu cầu của framework khác.

## 3. Các framework thường được mapping trong an toàn thông tin

Các framework dưới đây có mục đích và mức chi tiết khác nhau. Tổ chức cần xác định phiên bản được áp dụng và nguồn tài liệu chính thức trước khi xây dựng mapping.

### ISO/IEC 27001 và ISO/IEC 27002

ISO/IEC 27001 quy định các yêu cầu đối với hệ thống quản lý an toàn thông tin (ISMS), bao gồm bối cảnh tổ chức, lãnh đạo, hoạch định, hỗ trợ, vận hành, đánh giá hiệu suất và cải tiến. Phụ lục A cung cấp tập tham chiếu các kiểm soát an toàn thông tin.

ISO/IEC 27002 cung cấp hướng dẫn triển khai các kiểm soát. Hai tài liệu có quan hệ gần nhau nhưng vai trò khác nhau: một bên quy định yêu cầu hệ thống quản lý, bên kia hướng dẫn kiểm soát. Mapping cần phân biệt yêu cầu ISMS, kiểm soát tham chiếu và bằng chứng triển khai.

### NIST Cybersecurity Framework (NIST CSF)

NIST CSF tổ chức kết quả an ninh mạng theo các chức năng và nhóm kết quả. CSF 2.0 có sáu chức năng: Govern, Identify, Protect, Detect, Respond và Recover. Framework hỗ trợ tổ chức hiểu, định hướng, ưu tiên và trao đổi về kết quả quản trị rủi ro an ninh mạng.

CSF không phải danh mục cấu hình kỹ thuật chi tiết cho mọi hệ thống. Mapping từ CSF đến một catalog kiểm soát chi tiết cần bổ sung yêu cầu triển khai và bằng chứng.

### NIST SP 800-53

NIST SP 800-53 cung cấp catalog kiểm soát an toàn và quyền riêng tư, được tổ chức theo các họ kiểm soát như Access Control, Awareness and Training, Audit and Accountability, Configuration Management, Contingency Planning, Identification and Authentication, Incident Response, Risk Assessment, System and Communications Protection và System and Information Integrity.

Catalog có mức chi tiết cao và cần được lựa chọn, điều chỉnh theo phạm vi hệ thống, mức độ rủi ro và yêu cầu áp dụng. Không nên mặc định mọi kiểm soát đều áp dụng cho mọi hệ thống.

### CIS Critical Security Controls

CIS Controls tập hợp các biện pháp ưu tiên nhằm cải thiện an ninh mạng, đi kèm các safeguards và cách triển khai theo từng phiên bản. Bộ kiểm soát thường hữu ích khi tổ chức muốn chuyển mục tiêu quản trị thành hoạt động kỹ thuật và vận hành cụ thể.

Khi mapping, cần ghi phiên bản và safeguard được dùng. Không nên giả định một safeguard tương đương hoàn toàn với một điều khoản ISO hoặc một kiểm soát NIST nếu chưa phân tích phạm vi và kết quả mong đợi.

### COBIT

COBIT hỗ trợ quản trị và quản lý thông tin, công nghệ trong doanh nghiệp. Nó tập trung vào mục tiêu quản trị và quản lý, trách nhiệm, quy trình, năng lực và kết quả. Mapping với framework an toàn thông tin giúp liên kết kiểm soát kỹ thuật với cơ chế ra quyết định, trách nhiệm và giám sát ở cấp tổ chức.

### PCI DSS

PCI DSS đặt ra các yêu cầu bảo mật đối với môi trường dữ liệu thẻ thanh toán và các thành phần có liên quan trong phạm vi áp dụng. Framework này có phạm vi và mục tiêu chuyên biệt. Một tổ chức có chứng nhận ISO hoặc đã triển khai NIST không vì thế tự động đáp ứng PCI DSS.

### Quy định, hợp đồng và yêu cầu khách hàng

Ngoài framework, tổ chức còn phải mapping nghĩa vụ từ pháp luật, quy định ngành, giấy phép, hợp đồng, SLA, phụ lục bảo mật và yêu cầu đánh giá của khách hàng. Các nguồn này có thể mang tính bắt buộc hoặc ràng buộc theo hợp đồng, vì vậy cần quản lý riêng nguồn, điều kiện áp dụng và thời hạn.

### Bảng so sánh mục đích

| Nguồn | Trọng tâm | Mức chi tiết thường gặp | Mapping thường cần làm rõ |
|---|---|---|---|
| ISO/IEC 27001 | Yêu cầu ISMS và quản trị hệ thống quản lý | Cấp hệ thống quản lý, cùng các kiểm soát tham chiếu | Phạm vi ISMS, quy trình, kiểm soát, đánh giá và cải tiến |
| ISO/IEC 27002 | Hướng dẫn kiểm soát an toàn thông tin | Mô tả kiểm soát và hướng dẫn triển khai | Thiết kế, thực hiện và bằng chứng kiểm soát |
| NIST CSF | Kết quả quản trị rủi ro an ninh mạng | Chức năng, nhóm và kết quả | Kết quả mong đợi, mức hiện tại và mục tiêu |
| NIST SP 800-53 | Catalog kiểm soát an toàn và quyền riêng tư | Chi tiết theo kiểm soát và thành phần kiểm soát | Phạm vi hệ thống, tailoring và bằng chứng |
| CIS Controls | Biện pháp an ninh mạng ưu tiên | Controls và safeguards | Hành động kỹ thuật, độ bao phủ và hiệu quả |
| COBIT | Quản trị và quản lý công nghệ | Mục tiêu, thực hành và trách nhiệm | Cơ chế quản trị, vai trò, quy trình và giám sát |
| PCI DSS | Bảo vệ môi trường dữ liệu thẻ | Yêu cầu chuyên biệt theo phạm vi | Phạm vi dữ liệu thẻ, yêu cầu bắt buộc và kiểm thử |

Không framework nào tự động bao phủ toàn bộ mục tiêu của các framework còn lại. Việc lựa chọn phụ thuộc vào mục tiêu, nghĩa vụ, ngành nghề, phạm vi hệ thống và khẩu vị rủi ro.

## 4. Các cấp độ mapping

Mapping có thể thực hiện ở nhiều cấp. Chọn sai cấp có thể khiến kết quả quá chung hoặc tạo ra khối lượng công việc không cần thiết.

### Mapping mục tiêu

So sánh mục tiêu quản trị hoặc kết quả mong đợi ở cấp cao. Ví dụ, mục tiêu “bảo đảm truy cập phù hợp” trong một framework có thể liên hệ với mục tiêu quản lý danh tính trong framework khác.

### Mapping yêu cầu

So sánh từng yêu cầu, điều khoản, category, subcategory hoặc control statement. Cấp này hữu ích khi tổ chức cần chứng minh nghĩa vụ cụ thể.

### Mapping kiểm soát

Liên kết kiểm soát của framework với kiểm soát nội bộ đang triển khai. Ví dụ, nhiều yêu cầu từ các nguồn khác nhau có thể được hỗ trợ bởi một quy trình quản lý truy cập thống nhất.

### Mapping hoạt động

Liên kết các yêu cầu với hoạt động thực tế như phê duyệt quyền, rà soát định kỳ, thu hồi tài khoản, kiểm thử khôi phục hoặc xử lý cảnh báo.

### Mapping bằng chứng

Xác định tài liệu, log, báo cáo, ticket, kết quả kiểm thử và hồ sơ phê duyệt nào chứng minh từng yêu cầu. Cần kiểm tra bằng chứng có đúng phạm vi, kỳ thời gian và chủ thể hay không.

### Mapping năng lực và mức trưởng thành

So sánh năng lực tổ chức hiện có với kết quả mục tiêu hoặc mức thực hành mong muốn. Cần phân biệt mức trưởng thành của quy trình với mức đáp ứng một yêu cầu cụ thể.

Một mapping cấp cao hữu ích cho kế hoạch chiến lược, nhưng không đủ thay cho mapping chi tiết khi cần đánh giá tuân thủ hoặc kiểm toán.

## 5. Nguyên tắc mapping đáng tin cậy

### So sánh mục tiêu và ý nghĩa

Đọc nội dung đầy đủ của yêu cầu, phần định nghĩa, phạm vi, điều kiện và hướng dẫn. Không dựa vào tiêu đề hoặc từ khóa giống nhau.

### Xem xét phạm vi

Hai yêu cầu chỉ có thể được coi là đáp ứng chung nếu cùng áp dụng cho đúng hệ thống, dữ liệu, đơn vị, người dùng, môi trường và khoảng thời gian. Một kiểm soát chỉ triển khai trên môi trường sản xuất không tự động bao phủ môi trường phát triển hoặc hệ thống dự phòng.

### Xem xét kết quả mong đợi

Mapping cần xác định yêu cầu muốn tổ chức đạt kết quả gì. Hai hoạt động có thể khác cách thực hiện nhưng cùng đạt một kết quả; ngược lại, cùng một công cụ có thể không đáp ứng hai kết quả khác nhau.

### Không suy diễn tương đương

Tương đồng về chủ đề không có nghĩa tương đương về yêu cầu. Cần ghi rõ mapping là tương đương toàn bộ, tương đương một phần, liên quan hay không có mapping.

### Giữ lại yêu cầu đặc thù

Một framework có thể yêu cầu tần suất, nội dung, thời hạn, vai trò hoặc bằng chứng riêng. Không được bỏ qua các điều kiện này chỉ vì một kiểm soát nội bộ đã được mapping với một yêu cầu khác.

### Duy trì khả năng truy vết

Mỗi quan hệ mapping cần chỉ rõ nguồn, phiên bản, đoạn yêu cầu, kiểm soát nội bộ, lý do, bằng chứng, người rà soát và ngày cập nhật.

### Phân biệt thiết kế với hiệu quả vận hành

Một chính sách được phê duyệt có thể chứng minh thiết kế hoặc ý định kiểm soát, nhưng không tự chứng minh kiểm soát đã được triển khai và vận hành hiệu quả. Cần có bằng chứng tương ứng với từng mức đánh giá.

## 6. Phân loại quan hệ mapping

Một bộ nhãn rõ ràng giúp người đọc hiểu mức độ liên hệ và tránh tuyên bố tuân thủ quá mức.

| Nhãn | Ý nghĩa | Cách xử lý |
|---|---|---|
| Full / Direct | Kiểm soát nội bộ đáp ứng đầy đủ mục tiêu, phạm vi và điều kiện của yêu cầu | Xác minh bằng chứng và phạm vi trước khi kết luận |
| Partial | Chỉ đáp ứng một phần yêu cầu hoặc thiếu điều kiện | Ghi phần được đáp ứng, phần thiếu và hành động bổ sung |
| Related / Supporting | Có hỗ trợ hoặc liên quan nhưng chưa trực tiếp đáp ứng yêu cầu | Giữ liên kết tham khảo, không coi là bằng chứng tuân thủ |
| No mapping | Không có kiểm soát hoặc hoạt động tương ứng | Đưa vào gap analysis |
| Not applicable | Yêu cầu không áp dụng theo phạm vi và căn cứ đã được xác nhận | Ghi lý do, người phê duyệt và bằng chứng về phạm vi |
| Conflict / Needs interpretation | Yêu cầu có thể mâu thuẫn, khác cách diễn giải hoặc cần tư vấn | Chuyển pháp chế, tuân thủ hoặc chủ sở hữu framework xem xét |

### Quan hệ một-nhiều và nhiều-một

Một kiểm soát nội bộ có thể hỗ trợ nhiều yêu cầu từ nhiều framework. Ngược lại, một yêu cầu có thể cần nhiều kiểm soát nội bộ để được đáp ứng đầy đủ.

Ví dụ, yêu cầu quản lý quyền truy cập có thể cần:

- Chính sách và quy trình cấp quyền.
- Phê duyệt của chủ sở hữu dữ liệu.
- Xác thực mạnh.
- Rà soát quyền định kỳ.
- Thu hồi quyền khi thay đổi vai trò.
- Log và giám sát hoạt động.

Vì vậy, không nên ép quan hệ mapping thành một-một. Mô hình dữ liệu phải hỗ trợ nhiều quan hệ và ghi rõ phần đóng góp của từng kiểm soát.

## 7. Xây dựng một control framework nội bộ làm lớp trung gian

Khi tổ chức áp dụng nhiều framework, một cách tiếp cận hữu ích là xây dựng **khung kiểm soát nội bộ (internal control framework)** làm lớp trung gian. Khung này mô tả các kiểm soát mà tổ chức thực sự vận hành, cùng chủ sở hữu, phạm vi, tần suất, bằng chứng và cách đánh giá hiệu quả.

Thay vì quản lý từng framework thành một bộ kiểm soát độc lập, tổ chức liên kết các yêu cầu bên ngoài với kiểm soát nội bộ. Khung nội bộ cần phản ánh môi trường thực tế và không được sao chép nguyên xi một framework mà không xác định phạm vi áp dụng.

### Thành phần của một kiểm soát nội bộ

- Mã kiểm soát và tên.
- Mục tiêu kiểm soát.
- Mô tả hoạt động và kết quả mong đợi.
- Phạm vi tài sản, hệ thống, dữ liệu và đơn vị.
- Chủ sở hữu kiểm soát và người thực hiện.
- Tần suất hoặc sự kiện kích hoạt.
- Cách thức thực hiện và công cụ hỗ trợ.
- Bằng chứng đầu vào và đầu ra.
- Chỉ số hoặc tiêu chí hiệu quả.
- Liên kết đến rủi ro và yêu cầu framework.
- Ngoại lệ, phụ thuộc và kiểm soát bù trừ.

### Ví dụ cấu trúc kiểm soát

| Trường | Ví dụ |
|---|---|
| Mã | IAM-04 |
| Tên | Rà soát quyền truy cập |
| Mục tiêu | Bảo đảm quyền phù hợp với nhiệm vụ và được thu hồi khi không còn cần thiết |
| Phạm vi | Ứng dụng trọng yếu và kho dữ liệu nhạy cảm |
| Chủ sở hữu | Chủ sở hữu hệ thống |
| Người thực hiện | Quản trị ứng dụng và quản lý đơn vị |
| Tần suất | Theo chu kỳ được phê duyệt và khi có thay đổi vai trò |
| Bằng chứng | Danh sách quyền, xác nhận rà soát, ticket thu hồi |
| Hiệu quả | Tỷ lệ rà soát đúng hạn và thời gian thu hồi quyền |
| Liên kết | Các yêu cầu quản lý truy cập từ framework áp dụng |

Một kiểm soát nội bộ có thể đáp ứng nhiều yêu cầu nhưng cần duy trì bằng chứng theo từng phạm vi. Nếu một yêu cầu cần bằng chứng riêng, khung nội bộ phải ghi rõ.

## 8. Quy trình mapping giữa các framework

Một quy trình có thể triển khai qua mười hai bước.

### Bước 1: Xác định mục tiêu và phạm vi

Làm rõ vì sao cần mapping: hợp nhất kiểm soát, chuẩn bị đánh giá, đáp ứng hợp đồng, giảm trùng lặp hay phân tích khoảng trống. Xác định hệ thống, đơn vị, dữ liệu, địa lý và kỳ đánh giá.

### Bước 2: Xác định các framework và phiên bản

Liệt kê nguồn cần mapping, phiên bản, ngày hiệu lực, nguồn tài liệu chính thức và yêu cầu áp dụng. Phân biệt framework tự nguyện với nghĩa vụ pháp lý hoặc hợp đồng bắt buộc.

### Bước 3: Thu thập yêu cầu và cấu trúc

Thu thập điều khoản, mục tiêu, control statement, category, safeguard và hướng dẫn liên quan. Giữ nguyên mã tham chiếu và cấu trúc gốc để truy vết.

### Bước 4: Chuẩn hóa thuật ngữ và đơn vị mapping

Thống nhất đang so sánh mục tiêu, yêu cầu, kiểm soát, hoạt động hay bằng chứng. Xác định các thuật ngữ có nghĩa khác nhau giữa framework.

### Bước 5: Xây dựng taxonomy kiểm soát nội bộ

Nhóm các hoạt động tổ chức thực sự vận hành theo mục tiêu kiểm soát. Mỗi kiểm soát cần có chủ sở hữu, phạm vi, tần suất và bằng chứng.

### Bước 6: Phân tích nội dung và đề xuất quan hệ

So sánh mục tiêu, phạm vi, điều kiện, kết quả và bằng chứng. Đề xuất loại quan hệ mapping cùng lý do. Cho phép một-nhiều và nhiều-một.

### Bước 7: Đánh giá độ bao phủ và khoảng trống

Xác định yêu cầu được đáp ứng toàn bộ, một phần, chỉ hỗ trợ hoặc chưa có kiểm soát. Ghi rõ phần thiếu, điều kiện chưa đáp ứng và rủi ro phát sinh.

### Bước 8: Rà soát chuyên môn

Chủ sở hữu kiểm soát, an toàn thông tin, quản trị rủi ro, pháp chế, tuân thủ, quyền riêng tư và đơn vị vận hành rà soát mapping trong phạm vi chuyên môn. Những trường hợp mơ hồ hoặc mâu thuẫn cần được chuyển cấp.

### Bước 9: Xác minh bằng chứng

Kiểm tra bằng chứng có đúng nguồn, phạm vi, kỳ thời gian, độ đầy đủ và tính toàn vẹn. Xác minh kiểm soát được thiết kế, triển khai và vận hành như mô tả.

### Bước 10: Phê duyệt mapping và gap

Chủ sở hữu framework hoặc cấp có thẩm quyền phê duyệt kết quả, các trường hợp không áp dụng, khoảng trống và kế hoạch xử lý. Không để người tạo mapping tự phê duyệt toàn bộ khi có xung đột lợi ích.

### Bước 11: Triển khai và theo dõi

Giao hành động cho chủ sở hữu, đặt thời hạn, nguồn lực, chỉ số và trạng thái. Theo dõi các yêu cầu chưa đáp ứng, ngoại lệ và phụ thuộc.

### Bước 12: Cập nhật theo phiên bản và thay đổi

Rà soát khi framework thay đổi, hệ thống mở rộng, kiểm soát được sửa đổi, hợp đồng mới hoặc phát hiện kiểm toán. Lưu lịch sử để biết quan hệ mapping nào đã thay đổi và vì sao.

### Luồng mapping

~~~text
Xác định mục tiêu và phạm vi
             |
             v
Chọn framework và phiên bản
             |
             v
Thu thập yêu cầu và chuẩn hóa thuật ngữ
             |
             v
Xây dựng kiểm soát nội bộ
             |
             v
Phân tích và ghi quan hệ mapping
             |
             v
Đánh giá độ bao phủ và khoảng trống
             |
             v
Rà soát chuyên môn, xác minh bằng chứng
             |
             v
Phê duyệt và lập kế hoạch xử lý
             |
             v
Theo dõi, báo cáo và cập nhật phiên bản
~~~

## 9. Ma trận mapping và trường thông tin

Ma trận mapping là hồ sơ trung tâm để truy vết yêu cầu từ các framework đến kiểm soát nội bộ.

### Cấu trúc ma trận gợi ý

| Trường | Mục đích |
|---|---|
| Framework nguồn | Tên framework |
| Phiên bản nguồn | Phiên bản và ngày hiệu lực |
| Mã yêu cầu nguồn | Mã điều khoản, control, category hoặc safeguard |
| Nội dung yêu cầu | Tóm tắt chính xác, không làm mất điều kiện |
| Framework đích | Framework được so sánh |
| Mã yêu cầu đích | Mã tham chiếu tương ứng |
| Kiểm soát nội bộ | Mã và tên kiểm soát đang vận hành |
| Loại quan hệ | Full, partial, related, no mapping, N/A hoặc conflict |
| Lý do mapping | Cơ sở về mục tiêu, phạm vi và kết quả |
| Phần còn thiếu | Điều kiện chưa đáp ứng hoặc khác biệt |
| Phạm vi áp dụng | Hệ thống, đơn vị, dữ liệu và môi trường |
| Bằng chứng | Liên kết đến hồ sơ và thời gian |
| Hiệu quả kiểm soát | Thiết kế, triển khai và vận hành |
| Chủ sở hữu | Người chịu trách nhiệm |
| Người rà soát/phê duyệt | Vai trò xác nhận |
| Ngày cập nhật | Thời điểm rà soát gần nhất |
| Trạng thái | Đề xuất, đã rà soát, phê duyệt, cần cập nhật |

### Ví dụ ma trận rút gọn

Ví dụ dưới đây chỉ minh họa cách ghi nhận quan hệ. Mã tham chiếu cụ thể phải được xác minh từ phiên bản framework mà tổ chức áp dụng.

| Mục tiêu nội bộ | Nguồn yêu cầu có thể liên quan | Kiểm soát nội bộ | Quan hệ minh họa | Bằng chứng cần kiểm tra |
|---|---|---|---|---|
| Quản lý danh tính và quyền | ISO/IEC 27001 Annex A; NIST CSF Protect; NIST SP 800-53 AC/IA; CIS Controls | Quy trình cấp, sửa, rà soát và thu hồi quyền | Partial đến Full tùy phạm vi | Ticket, danh sách quyền, phê duyệt và kết quả rà soát |
| Bảo vệ log | ISO/IEC 27001 Annex A; NIST CSF Detect; NIST SP 800-53 AU; CIS Controls | Thu thập, bảo vệ và rà soát log | Partial nếu chưa bao phủ mọi nguồn | Cấu hình log, báo cáo nguồn gửi, kiểm tra quyền và lưu giữ |
| Ứng phó sự cố | ISO/IEC 27001; NIST CSF Respond; NIST SP 800-53 IR; CIS Controls | Quy trình phân loại, xử lý và rút kinh nghiệm sự cố | Related hoặc Full tùy yêu cầu cụ thể | Playbook, ticket, timeline, biên bản diễn tập |
| Quản lý nhà cung cấp | ISO/IEC 27001 Annex A; NIST CSF Govern; NIST SP 800-53 SR; COBIT | Đánh giá, hợp đồng, giám sát và kết thúc dịch vụ | Partial nếu thiếu nhà thầu phụ hoặc quyền kiểm toán | Đánh giá nhà cung cấp, hợp đồng, báo cáo và rà soát định kỳ |

Một dòng mapping không nên kết luận Full chỉ vì đã tìm thấy một kiểm soát có tên tương tự. Cần xem phạm vi và bằng chứng cụ thể.

## 10. Đánh giá độ bao phủ và khoảng trống

Sau khi mapping, tổ chức cần xác định yêu cầu nào được đáp ứng và phần nào cần hành động.

### Các trạng thái độ bao phủ

- **Đầy đủ:** kiểm soát nội bộ đáp ứng mục tiêu, phạm vi và điều kiện của yêu cầu; bằng chứng xác nhận hiệu quả.
- **Một phần:** đã có hoạt động liên quan nhưng thiếu phạm vi, tần suất, trách nhiệm hoặc bằng chứng.
- **Chỉ hỗ trợ:** hoạt động có liên quan nhưng không trực tiếp đạt kết quả yêu cầu.
- **Chưa có:** chưa xác định được kiểm soát hoặc hoạt động phù hợp.
- **Không áp dụng:** có căn cứ xác định yêu cầu nằm ngoài phạm vi, được phê duyệt theo quy trình.
- **Chưa xác minh:** chưa đủ bằng chứng để kết luận.

### Phân biệt khoảng trống thiết kế và vận hành

Khoảng trống thiết kế xuất hiện khi tổ chức chưa có chính sách, quy trình hoặc kiểm soát cần thiết. Khoảng trống vận hành xuất hiện khi kiểm soát đã được thiết kế nhưng không được thực hiện nhất quán hoặc không có bằng chứng.

Ví dụ:

- Có quy trình rà soát quyền nhưng không xác định tần suất: khoảng trống thiết kế.
- Có quy định rà soát hằng quý nhưng kỳ gần nhất không được thực hiện: khoảng trống vận hành.
- Có log nhưng không giám sát nguồn log bị ngừng gửi: khoảng trống về độ bao phủ hoặc thiết kế giám sát.
- Có báo cáo đánh giá nhà cung cấp nhưng không bao gồm nhà thầu phụ trọng yếu: khoảng trống phạm vi.

### Ưu tiên khoảng trống

Không phải mọi gap đều có mức ưu tiên giống nhau. Có thể xem xét:

- Mức rủi ro và tác động đến mục tiêu.
- Nghĩa vụ bắt buộc và thời hạn.
- Phạm vi hệ thống hoặc dữ liệu bị ảnh hưởng.
- Khả năng khai thác và mức phơi lộ.
- Tính phụ thuộc và khả năng lan truyền.
- Chi phí, thời gian và hiệu quả của biện pháp.
- Mức độ tin cậy của bằng chứng.

Các gap liên quan nghĩa vụ bắt buộc cần được chuyển cấp theo quy trình. Không nên dùng điểm tổng hợp để trì hoãn một nghĩa vụ có thời hạn rõ ràng.

## 11. Tái sử dụng kiểm soát và bằng chứng

Mapping có thể giúp tổ chức dùng chung một kiểm soát cho nhiều yêu cầu. Tuy nhiên, tái sử dụng cần được xác minh theo phạm vi và điều kiện của từng framework.

### Tái sử dụng kiểm soát

Một kiểm soát nội bộ có thể hỗ trợ nhiều yêu cầu nếu:

- Mục tiêu của kiểm soát phù hợp với các yêu cầu liên quan.
- Phạm vi triển khai bao phủ đúng hệ thống, dữ liệu và đơn vị.
- Tần suất và điều kiện thực hiện đáp ứng từng yêu cầu.
- Chủ sở hữu và trách nhiệm được xác định.
- Kiểm soát có hiệu quả và được giám sát.
- Không có yêu cầu bổ sung riêng chưa được đáp ứng.

### Tái sử dụng bằng chứng

Một bằng chứng có thể hỗ trợ nhiều cuộc đánh giá nếu nó:

- Có nguồn gốc rõ ràng và có thể xác minh.
- Bao phủ đúng phạm vi của yêu cầu.
- Được tạo trong kỳ thời gian phù hợp.
- Đầy đủ, chính xác và không bị sửa đổi trái phép.
- Được phê duyệt hoặc xác nhận bởi vai trò có thẩm quyền.
- Có thể truy cập và được bảo vệ phù hợp.

Ví dụ, báo cáo rà soát quyền truy cập có thể hỗ trợ nhiều framework. Nhưng nếu một framework yêu cầu rà soát toàn bộ tài khoản đặc quyền hàng quý còn báo cáo chỉ bao phủ tài khoản nhân viên thường, bằng chứng đó chỉ đáp ứng một phần.

### Shared control và inherited control

Kiểm soát dùng chung (shared control) được cung cấp cho nhiều hệ thống hoặc đơn vị. Kiểm soát kế thừa (inherited control) là kiểm soát mà một hệ thống dựa vào từ nền tảng hoặc nhà cung cấp bên dưới. Khi mapping, cần xác định:

- Ai vận hành kiểm soát?
- Hệ thống nào được bao phủ?
- Tổ chức nhận được loại bằng chứng nào?
- Có trách nhiệm bổ sung ở cấp ứng dụng hoặc đơn vị không?
- Nếu kiểm soát dùng chung thất bại, những yêu cầu nào bị ảnh hưởng?

Không nên coi báo cáo của nhà cung cấp là bằng chứng đầy đủ cho mọi trách nhiệm của tổ chức. Phải xác định phần kiểm soát tổ chức vẫn cần tự thực hiện.

## 12. Quản lý xung đột và khác biệt giữa framework

Một số framework có thể yêu cầu mức kiểm soát, thời hạn hoặc cách chứng minh khác nhau. Mapping cần thể hiện khác biệt thay vì làm phẳng thành một quy tắc chung.

### Khác biệt về phạm vi

Một framework áp dụng cho toàn tổ chức, framework khác chỉ áp dụng cho môi trường dữ liệu thẻ. Cần duy trì phạm vi riêng và xác định các hệ thống giao nhau.

### Khác biệt về tần suất

Một yêu cầu có thể đòi hỏi rà soát theo chu kỳ cụ thể, yêu cầu khác chỉ yêu cầu thực hiện định kỳ theo rủi ro. Tổ chức có thể thiết kế lịch đáp ứng mức nghiêm ngặt hơn nếu phù hợp, nhưng phải kiểm tra điều kiện và phạm vi.

### Khác biệt về bằng chứng

Một framework có thể yêu cầu chính sách, framework khác yêu cầu log hoặc kết quả kiểm thử. Một tài liệu chính sách không thay thế bằng chứng vận hành nếu yêu cầu cần chứng minh hoạt động thực tế.

### Khác biệt về vai trò

Framework có thể yêu cầu phê duyệt ở cấp quản trị, chủ sở hữu dữ liệu hoặc chức năng độc lập. Cần xác định đúng vai trò, không gom mọi phê duyệt vào một người.

### Mâu thuẫn hoặc chưa rõ

Nếu hai yêu cầu dường như mâu thuẫn, cần xác minh văn bản, phạm vi và thứ bậc nghĩa vụ. Pháp chế hoặc tuân thủ cần xác định nghĩa vụ bắt buộc; chủ sở hữu framework cần giải thích cách áp dụng. Không tự chọn yêu cầu dễ hơn.

## 13. Quản lý phiên bản và thay đổi mapping

Mapping có thể trở nên lỗi thời khi framework, hệ thống hoặc kiểm soát thay đổi. Mỗi bản mapping cần có quản lý phiên bản.

### Thông tin phiên bản

- Tên và phiên bản từng framework.
- Ngày công bố, ngày hiệu lực và ngày tổ chức áp dụng.
- Nguồn tài liệu chính thức.
- Ngày lập và ngày rà soát mapping.
- Người tạo, người rà soát và người phê duyệt.
- Các thay đổi so với phiên bản trước.
- Các quan hệ bị thêm, sửa, loại bỏ hoặc cần đánh giá lại.

### Sự kiện kích hoạt cập nhật

- Framework ban hành phiên bản mới hoặc corrigendum.
- Thay đổi phạm vi chứng nhận hoặc đánh giá.
- Tổ chức triển khai hệ thống, dịch vụ hoặc công nghệ mới.
- Kiểm soát nội bộ thay đổi thiết kế hoặc chủ sở hữu.
- Có phát hiện kiểm toán hoặc sự cố cho thấy mapping sai.
- Yêu cầu khách hàng hoặc hợp đồng thay đổi.
- Quy định pháp lý hoặc hướng dẫn ngành được cập nhật.

### Phân tích tác động phiên bản

Khi framework thay đổi, cần xác định:

1. Yêu cầu nào mới, bị sửa hoặc bị loại bỏ?
2. Quan hệ mapping cũ có còn phù hợp?
3. Kiểm soát nội bộ nào cần bổ sung hoặc sửa?
4. Bằng chứng nào cần thay đổi?
5. Hệ thống và đơn vị nào bị ảnh hưởng?
6. Có khoảng trống mới hoặc rủi ro phát sinh không?
7. Cần đào tạo, truyền thông hoặc phê duyệt lại không?

Không nên thay thế toàn bộ bảng mapping bằng một bản mới mà không giữ lịch sử. Lịch sử cần thiết để giải thích kết luận đánh giá trong các kỳ trước.

## 14. Vai trò và trách nhiệm

Mapping liên quan nhiều chức năng. Cần xác định ai sở hữu framework, ai sở hữu kiểm soát, ai đánh giá và ai phê duyệt.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Hội đồng quản trị/ủy ban rủi ro | Giám sát mức đáp ứng, rủi ro trọng yếu và các gap vượt thẩm quyền |
| Ban điều hành | Phê duyệt nguồn lực và ưu tiên xử lý các gap liên đơn vị |
| Quản trị rủi ro | Duy trì phương pháp mapping, tổng hợp gap và theo dõi rủi ro |
| CISO/an toàn thông tin | Xác định kiểm soát kỹ thuật, phạm vi và hiệu quả bảo mật |
| Chủ sở hữu framework | Quản lý phiên bản, mục tiêu, phạm vi và tiêu chí áp dụng |
| Chủ sở hữu kiểm soát | Cung cấp mô tả, bằng chứng và xác nhận vận hành |
| Pháp chế/tuân thủ | Xác định nghĩa vụ bắt buộc, điều kiện áp dụng và cách xử lý mâu thuẫn |
| Chủ sở hữu tài sản/dịch vụ | Xác nhận phạm vi hệ thống, dữ liệu và bên liên quan |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ, chính xác và khả năng truy vết |
| Quản lý nhà cung cấp | Xác minh kiểm soát kế thừa, báo cáo và trách nhiệm bên thứ ba |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Quản trị rủi ro | ATTT/CISO | Chủ sở hữu kiểm soát | Pháp chế/tuân thủ | Chủ sở hữu framework |
|---|---|---|---|---|---|
| Xác định mục tiêu và phạm vi | R | C | C | C | A |
| Thu thập yêu cầu và phiên bản | R | C | I | C | A |
| Xây dựng mapping đề xuất | R | R | C | C | A |
| Xác minh bằng chứng | C | R | R | C | A/C |
| Xác định nghĩa vụ bắt buộc | C | C | I | R/A | C |
| Phê duyệt mapping | R | C | C | C | A |
| Theo dõi gap và hành động | R | C | R | C | A/C |
| Cập nhật phiên bản | R | C | C | C | A |

Ma trận phải được điều chỉnh theo cơ cấu tổ chức. Người lập mapping không nên tự phê duyệt kết luận quan trọng nếu có xung đột lợi ích.

## 15. Ví dụ thực tế: mapping kiểm soát MFA

Một tổ chức cung cấp dịch vụ số cần quản lý truy cập quản trị vào môi trường cloud, ứng dụng khách hàng và hệ thống dữ liệu. Tổ chức áp dụng nhiều framework và muốn dùng một kiểm soát nội bộ để giảm trùng lặp.

### Mục tiêu kiểm soát nội bộ

Kiểm soát IAM-01 yêu cầu:

- Tài khoản đặc quyền phải sử dụng MFA.
- Truy cập quản trị từ xa phải qua cơ chế xác thực được phê duyệt.
- Tài khoản dịch vụ và trường hợp ngoại lệ phải có biện pháp riêng.
- Quyền và phương thức xác thực được rà soát định kỳ.
- Thay đổi cấu hình MFA có log và được giám sát.
- Có quy trình xử lý khi MFA không hoạt động hoặc bị vô hiệu hóa.

### Các nguồn yêu cầu có thể liên quan

| Nguồn | Chủ đề liên quan | Điều cần kiểm tra |
|---|---|---|
| ISO/IEC 27001 và ISO/IEC 27002 | Quản lý truy cập và thông tin xác thực | Chính sách, phạm vi, trách nhiệm và kiểm soát áp dụng |
| NIST CSF | Kết quả bảo vệ danh tính và truy cập | Kết quả mục tiêu, phạm vi và cách đo |
| NIST SP 800-53 | Identification and Authentication, Access Control | Loại tài khoản, phương thức xác thực và yêu cầu hệ thống |
| CIS Controls | Quản lý tài khoản và kiểm soát truy cập | Safeguard áp dụng và phạm vi triển khai |
| PCI DSS | Yêu cầu xác thực cho truy cập thuộc phạm vi dữ liệu thẻ | Điều kiện, đối tượng, phạm vi và bằng chứng theo phiên bản áp dụng |

Đây là mapping theo chủ đề, không phải tuyên bố các điều khoản tương đương hoàn toàn. Tổ chức phải tra cứu mã yêu cầu và phiên bản chính thức trước khi đưa vào ma trận kiểm toán.

### Đánh giá độ bao phủ

Kiểm tra phát hiện:

- MFA đã áp dụng cho quản trị viên cloud và nhân viên vận hành.
- Một số tài khoản dịch vụ chưa hỗ trợ MFA và cần cơ chế xác thực thay thế.
- Một ứng dụng cũ cho phép truy cập quản trị qua mạng nội bộ nhưng chưa có xác thực mạnh.
- Báo cáo MFA hiện tại chưa phân biệt tài khoản đặc quyền với tài khoản thông thường.
- Chưa có cảnh báo khi MFA bị tắt trên một số nhóm tài khoản.

Do đó, kiểm soát IAM-01 chỉ đáp ứng một phần đối với một số yêu cầu. Tổ chức không thể đánh dấu toàn bộ mapping là Full chỉ vì MFA đã được bật trên phần lớn tài khoản.

### Hành động xử lý gap

- Lập danh mục tài khoản dịch vụ và chủ sở hữu.
- Thiết kế cơ chế xác thực thay thế có kiểm soát cho tài khoản không hỗ trợ MFA.
- Hạn chế hoặc loại bỏ truy cập quản trị trên ứng dụng cũ.
- Bổ sung báo cáo độ bao phủ theo loại tài khoản và hệ thống.
- Cảnh báo khi MFA bị tắt hoặc cấu hình bị thay đổi.
- Kiểm thử đăng nhập và quy trình khôi phục khi mất yếu tố xác thực.
- Cập nhật mapping sau khi có bằng chứng triển khai.

### Bằng chứng

Hồ sơ có thể gồm cấu hình IAM/PAM, danh sách tài khoản, báo cáo độ bao phủ, phê duyệt ngoại lệ, log thay đổi, kết quả kiểm thử và ticket khắc phục. Mỗi bằng chứng cần xác định phạm vi và kỳ thời gian.

## 16. Ví dụ thực tế: mapping ứng phó sự cố

Một tổ chức muốn dùng chung quy trình ứng phó sự cố cho nhiều framework. Quy trình bao gồm phát hiện, phân loại, chỉ định người xử lý, khoanh vùng, thông báo, khôi phục và rút kinh nghiệm.

Mapping cho thấy nhiều framework cùng có yêu cầu về năng lực ứng phó, nhưng có thể khác về:

- Phạm vi sự cố phải báo cáo.
- Thời hạn thông báo.
- Người nhận thông báo.
- Nội dung và bằng chứng cần lưu.
- Vai trò phê duyệt quyết định.
- Yêu cầu kiểm thử hoặc diễn tập.
- Trách nhiệm với nhà cung cấp và khách hàng.

Tổ chức có thể dùng chung một quy trình vận hành, nhưng cần duy trì phụ lục theo từng nghĩa vụ. Khi sự cố xảy ra, đội ứng phó sử dụng quy trình chung và ma trận nghĩa vụ để xác định các thông báo riêng. Một báo cáo sự cố nội bộ không tự động đáp ứng mọi yêu cầu thông báo bên ngoài.

## 17. Chỉ số đo lường hiệu quả mapping

Tổ chức có thể theo dõi các chỉ số sau:

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ yêu cầu có mapping đã được rà soát | Mức độ hoàn thành công việc mapping | Không đồng nghĩa với tỷ lệ tuân thủ |
| Tỷ lệ mapping có bằng chứng hợp lệ | Chất lượng khả năng truy vết | Cần kiểm tra phạm vi và kỳ thời gian |
| Tỷ lệ yêu cầu được đáp ứng đầy đủ | Mức độ bao phủ theo đánh giá | Phải xác định tiêu chí Full |
| Số gap nghiêm trọng chưa xử lý | Mức tồn đọng có tác động cao | Phân tích theo nghĩa vụ và thời hạn |
| Tỷ lệ gap hoàn thành đúng hạn | Hiệu quả xử lý | Xác minh kết quả thực tế |
| Số kiểm soát nội bộ dùng chung | Mức độ hợp nhất hoạt động | Không nên tối đa hóa bằng cách gộp kiểm soát không phù hợp |
| Số mapping cần diễn giải hoặc có tranh chấp | Mức độ mơ hồ giữa nguồn yêu cầu | Cần theo dõi thời gian giải quyết |
| Tỷ lệ mapping được cập nhật sau thay đổi phiên bản | Năng lực quản lý thay đổi | Phải xác minh các yêu cầu bị ảnh hưởng |
| Số phát hiện kiểm toán do mapping sai | Chất lượng mapping | Phân tích nguyên nhân và biện pháp ngăn tái diễn |
| Thời gian chuẩn bị bằng chứng cho nhiều cuộc đánh giá | Mức hiệu quả tái sử dụng | Cần bảo đảm không làm giảm chất lượng bằng chứng |

Không nên dùng tỷ lệ mapping Full làm mục tiêu duy nhất. Nếu tổ chức gắn nhãn Full quá dễ, dashboard có thể đẹp nhưng không phản ánh thực tế. Chất lượng mapping cần được đo cùng độ chính xác, độ tin cậy bằng chứng và kết quả đánh giá độc lập.

## 18. Quản lý khoảng trống và ngoại lệ

Mapping có thể phát hiện yêu cầu chưa đáp ứng. Mỗi gap cần được quản lý như một vấn đề rủi ro hoặc nghĩa vụ, có chủ sở hữu và kế hoạch.

### Nội dung quản lý gap

- Mã yêu cầu và framework nguồn.
- Mô tả phần chưa đáp ứng.
- Phạm vi và tài sản liên quan.
- Rủi ro hoặc nghĩa vụ phát sinh.
- Mức độ ưu tiên và thời hạn.
- Nguyên nhân gốc.
- Phương án xử lý và kiểm soát bù trừ.
- Chủ sở hữu, nguồn lực và người phê duyệt.
- Bằng chứng hoàn thành và xác minh hiệu quả.

### Ngoại lệ

Nếu tổ chức xin ngoại lệ, cần xác định yêu cầu có cho phép ngoại lệ hay không, ai có thẩm quyền, điều kiện, thời hạn và biện pháp bù trừ. Một ngoại lệ nội bộ không thể miễn trừ nghĩa vụ pháp luật hoặc hợp đồng nếu bên có quyền không cho phép.

### Không áp dụng

Trạng thái Not Applicable cần có căn cứ về phạm vi, kiến trúc hoặc hoạt động. Ví dụ, một yêu cầu chuyên biệt cho dữ liệu thẻ có thể không áp dụng nếu tổ chức không lưu trữ, xử lý hoặc truyền dữ liệu thẻ và điều đó được xác minh theo phạm vi chính thức. Không nên đánh dấu N/A chỉ vì kiểm soát khó triển khai.

## 19. Rủi ro và sai lầm thường gặp khi mapping

- **Ghép theo từ khóa:** hai yêu cầu có tên giống nhau nhưng phạm vi hoặc kết quả khác nhau.
- **Coi mapping là chứng nhận:** một quan hệ mapping không chứng minh tổ chức đã tuân thủ hoặc được chứng nhận.
- **Không ghi phiên bản:** mã và nội dung yêu cầu có thể thay đổi, làm mapping lỗi thời.
- **Ép quan hệ một-một:** bỏ qua một kiểm soát có thể đáp ứng nhiều yêu cầu hoặc một yêu cầu cần nhiều kiểm soát.
- **Bỏ qua phạm vi:** bằng chứng của một hệ thống bị dùng để kết luận cho toàn tổ chức.
- **Chỉ dùng chính sách làm bằng chứng:** không xác minh triển khai và hiệu quả vận hành.
- **Đánh dấu Full quá sớm:** không kiểm tra tần suất, đối tượng, ngoại lệ và điều kiện riêng.
- **Gộp nghĩa vụ bắt buộc với framework tự nguyện:** làm sai thứ bậc và mức ưu tiên.
- **Bỏ qua yêu cầu đặc thù:** một kiểm soát chung không đáp ứng mọi điều kiện về thời hạn hoặc báo cáo.
- **Không quản lý gap:** mapping phát hiện thiếu sót nhưng không có chủ sở hữu và thời hạn.
- **Tái sử dụng bằng chứng lỗi thời:** tài liệu không còn phản ánh trạng thái hệ thống.
- **Không kiểm soát xung đột lợi ích:** người lập tự phê duyệt kết luận.
- **Không cập nhật khi framework thay đổi:** tiếp tục sử dụng quan hệ cũ mà không đánh giá tác động.
- **Tối ưu số lượng kiểm soát:** gộp nhiều hoạt động thành một kiểm soát khó đo và khó chứng minh.
- **Bỏ qua kiểm soát kế thừa:** tin rằng nhà cung cấp đã đáp ứng toàn bộ trách nhiệm của tổ chức.

## 20. Danh sách kiểm tra mapping giữa các framework

Trước khi phê duyệt một ma trận mapping, có thể xác nhận:

- Mục tiêu, phạm vi và người sử dụng kết quả đã rõ.
- Tên, phiên bản và nguồn chính thức của từng framework đã được ghi.
- Yêu cầu được trích dẫn đúng và giữ nguyên điều kiện quan trọng.
- Đơn vị mapping được xác định rõ: mục tiêu, yêu cầu, kiểm soát, hoạt động hay bằng chứng.
- Kiểm soát nội bộ phản ánh hoạt động thực tế.
- Quan hệ mapping có loại và lý do rõ ràng.
- Mapping một phần ghi cụ thể phần còn thiếu.
- Phạm vi tài sản, dữ liệu, đơn vị và thời gian được xác minh.
- Bằng chứng có nguồn, kỳ thời gian và chủ sở hữu.
- Thiết kế, triển khai và hiệu quả vận hành được phân biệt.
- Yêu cầu bắt buộc và yêu cầu tự nguyện được quản lý đúng.
- Gap, ngoại lệ và N/A có căn cứ, người phê duyệt và thời hạn.
- Mapping được rà soát độc lập và phê duyệt.
- Có lịch cập nhật khi framework hoặc kiểm soát thay đổi.
- Kết quả có thể truy vết đến hồ sơ gốc và bằng chứng.

## 21. Kết luận

Mapping giữa các framework giúp tổ chức hiểu cách các yêu cầu, mục tiêu và kiểm soát liên hệ với nhau, từ đó xây dựng khung kiểm soát nội bộ thống nhất, giảm trùng lặp và phát hiện khoảng trống. Mapping có giá trị khi phản ánh đúng mục tiêu, phạm vi, điều kiện, bằng chứng và hiệu quả vận hành của từng yêu cầu.

Tổ chức cần xác định rõ phiên bản framework, chọn cấp mapping phù hợp, phân loại quan hệ, xác minh bằng chứng và quản lý gap theo rủi ro. Một kiểm soát nội bộ có thể hỗ trợ nhiều framework, nhưng không tự động thay thế các điều kiện riêng của từng nguồn. Khi mapping được quản lý theo phiên bản, có chủ sở hữu, rà soát độc lập và liên kết với quy trình quản trị rủi ro, tổ chức có thể sử dụng nguồn lực hiệu quả hơn và giải trình nhất quán trước lãnh đạo, khách hàng, đối tác và kiểm toán.
