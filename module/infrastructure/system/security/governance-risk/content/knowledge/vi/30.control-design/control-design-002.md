# Chỉ định chủ sở hữu control

Một kiểm soát an ninh thông tin chỉ có thể hoạt động ổn định khi có người chịu trách nhiệm rõ ràng. Tổ chức có thể ban hành quy trình cấp quyền, triển khai hệ thống giám sát hoặc yêu cầu kiểm thử sao lưu, nhưng nếu không xác định ai bảo đảm kiểm soát được thiết kế phù hợp, vận hành đúng lịch và có bằng chứng, các hoạt động này dễ bị bỏ sót khi nhân sự thay đổi hoặc khi xảy ra sự cố.

**Chủ sở hữu kiểm soát (control owner)** là cá nhân hoặc vai trò được giao trách nhiệm giải trình về một kiểm soát cụ thể. Người này bảo đảm kiểm soát có mục tiêu, phạm vi, cách vận hành, nguồn lực, bằng chứng và cơ chế xử lý sai lệch phù hợp. Việc chỉ định chủ sở hữu là một phần quan trọng của thiết kế kiểm soát và quản trị rủi ro an ninh thông tin.

Bài học tập trung vào cách chọn đúng chủ sở hữu, phân biệt vai trò này với các vai trò quản trị khác, xác định quyền hạn và trách nhiệm, tổ chức phối hợp giữa nhiều bộ phận và duy trì dấu vết quản trị. Nội dung thuộc module SECURITY_GOVERNANCE_RISK, trong đó việc phân định trách nhiệm cần hỗ trợ nhận diện tài sản, đánh giá tác động, lựa chọn biện pháp ứng phó, theo dõi rủi ro còn lại và cung cấp bằng chứng phục vụ quyết định, kiểm toán.

## 1. Chủ sở hữu kiểm soát là ai?

Chủ sở hữu kiểm soát là người chịu trách nhiệm giải trình rằng một kiểm soát được thiết kế, triển khai và duy trì để đạt mục tiêu đã xác định. Tùy mô hình tổ chức, chủ sở hữu có thể là trưởng bộ phận, quản lý quy trình, quản lý nền tảng hoặc một vai trò được chỉ định chính thức.

Ví dụ:

- Trưởng bộ phận quản lý danh tính có thể là chủ sở hữu kiểm soát cấp quyền truy cập.
- Quản lý hạ tầng có thể là chủ sở hữu kiểm soát sao lưu và khôi phục máy chủ.
- Quản lý an ninh vận hành có thể là chủ sở hữu kiểm soát giám sát và xử lý cảnh báo.
- Quản lý mua sắm hoặc quản lý nhà cung cấp có thể là chủ sở hữu kiểm soát đánh giá an ninh nhà cung cấp trước khi ký hợp đồng.

Chủ sở hữu kiểm soát chịu trách nhiệm bảo đảm kiểm soát có thể đạt kết quả mong muốn. Trách nhiệm này thường bao gồm:

1. Hiểu mục tiêu kiểm soát và rủi ro mà kiểm soát cần xử lý.
2. Xác định phạm vi áp dụng, hệ thống, dữ liệu và đơn vị liên quan.
3. Thiết kế hoặc phê duyệt cách kiểm soát được thực hiện.
4. Bảo đảm có người vận hành, nguồn lực và hướng dẫn cần thiết.
5. Theo dõi việc thực hiện, xử lý ngoại lệ và sai lệch.
6. Duy trì bằng chứng chứng minh kiểm soát đã hoạt động.
7. Báo cáo khi kiểm soát không đạt mục tiêu hoặc rủi ro còn lại vượt giới hạn.
8. Đề xuất thay đổi khi rủi ro, công nghệ hoặc hoạt động thay đổi.

Chủ sở hữu không nhất thiết tự thực hiện mọi thao tác. Họ có thể giao công việc vận hành cho nhân viên hoặc nhóm chuyên môn, nhưng vẫn chịu trách nhiệm giải trình về kết quả trong phạm vi được giao.

## 2. Phân biệt control owner với các vai trò liên quan

Một sai lầm thường gặp là dùng chung một người hoặc một chức danh cho mọi loại trách nhiệm. Trong quản trị rủi ro và kiểm soát, cần phân biệt ít nhất các vai trò sau:

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Chủ sở hữu rủi ro (risk owner) | Chịu trách nhiệm quản lý một rủi ro, lựa chọn hoặc đề xuất phương án xử lý và theo dõi rủi ro còn lại | Quản lý nghiệp vụ chịu trách nhiệm với rủi ro truy cập trái phép dữ liệu khách hàng |
| Chủ sở hữu kiểm soát (control owner) | Chịu trách nhiệm giải trình về thiết kế và hiệu quả của một kiểm soát cụ thể | Quản lý IAM chịu trách nhiệm về kiểm soát cấp và rà soát quyền |
| Chủ sở hữu tài sản (asset owner) | Chịu trách nhiệm về giá trị, phân loại, mục đích sử dụng và yêu cầu bảo vệ tài sản | Chủ sở hữu cơ sở dữ liệu khách hàng |
| Chủ sở hữu quy trình (process owner) | Chịu trách nhiệm về kết quả và thiết kế của quy trình nghiệp vụ | Quản lý quy trình tuyển dụng và nghỉ việc |
| Người vận hành kiểm soát (control operator) | Thực hiện các bước kiểm soát theo lịch hoặc theo sự kiện | Chuyên viên IAM xử lý yêu cầu cấp quyền |
| Người kiểm tra hoặc đánh giá (control tester) | Kiểm tra độc lập hoặc theo kế hoạch xem kiểm soát được thiết kế và vận hành như thế nào | Nhóm kiểm thử kiểm soát lấy mẫu hồ sơ cấp quyền |
| Bộ phận giám sát tuân thủ/rủi ro | Theo dõi khuôn khổ, tư vấn, tổng hợp và thách thức độc lập theo mô hình quản trị | Bộ phận GRC rà soát hồ sơ và báo cáo ngoại lệ |
| Kiểm toán nội bộ | Cung cấp bảo đảm độc lập về quản trị và kiểm soát theo kế hoạch kiểm toán | Kiểm toán kiểm tra mẫu bằng chứng và đánh giá thiết kế kiểm soát |

Các vai trò có thể do cùng một người đảm nhiệm trong tổ chức nhỏ, nhưng cần ghi rõ người đó đang thực hiện trách nhiệm nào. Khi có xung đột lợi ích hoặc yêu cầu độc lập, cần tách vai trò theo chính sách.

### Control owner và risk owner có thể khác nhau

Một rủi ro có thể được xử lý bởi nhiều kiểm soát, mỗi kiểm soát có chủ sở hữu riêng. Ví dụ, rủi ro nhân viên cũ vẫn truy cập dữ liệu có thể liên quan đến kiểm soát thông báo thay đổi nhân sự, kiểm soát thu hồi tài khoản, kiểm soát rà soát quyền và kiểm soát giám sát truy cập. Chủ sở hữu rủi ro có thể là quản lý nghiệp vụ hoặc người chịu trách nhiệm về dữ liệu; chủ sở hữu từng kiểm soát có thể thuộc nhân sự, IAM và an ninh vận hành.

Risk owner xem xét tổng thể rủi ro và rủi ro còn lại. Control owner bảo đảm kiểm soát được giao đạt mục tiêu và cung cấp thông tin để risk owner đưa ra quyết định.

### Control owner và control operator có thể khác nhau

Chủ sở hữu kiểm soát thường chịu trách nhiệm về kết quả, trong khi người vận hành thực hiện các thao tác. Ví dụ, trưởng nhóm vận hành có thể là control owner của việc rà soát quyền quản trị; chuyên viên trong nhóm thực hiện việc trích xuất danh sách, gửi xác nhận và cập nhật kết quả. Chủ sở hữu cần bảo đảm người vận hành được đào tạo, có quyền truy cập phù hợp và hoàn tất công việc đúng lịch.

## 3. Vì sao phải chỉ định chủ sở hữu cho từng kiểm soát?

Việc chỉ định chủ sở hữu làm rõ ai chịu trách nhiệm khi kiểm soát chưa được thiết kế, không được thực hiện hoặc không tạo đủ bằng chứng.

Nếu không có chủ sở hữu, tổ chức có thể gặp các vấn đề:

- Không ai theo dõi việc kiểm soát được thực hiện đúng lịch.
- Các nhóm cho rằng trách nhiệm thuộc về bộ phận khác.
- Sai lệch không được xử lý hoặc không được chuyển cấp.
- Bằng chứng bị lưu rải rác, không thể xác minh.
- Kiểm soát không được cập nhật khi hệ thống hoặc quy trình thay đổi.
- Ngoại lệ kéo dài vì không có người chịu trách nhiệm về kế hoạch khắc phục.
- Khi kiểm toán hoặc xảy ra sự cố, tổ chức không xác định được người có trách nhiệm giải trình.

Chỉ định rõ chủ sở hữu giúp kiểm soát trở thành một phần của hoạt động thường ngày. Nó cũng hỗ trợ lập ngân sách, xác định nhu cầu nhân sự, đánh giá hiệu quả và báo cáo rủi ro cho lãnh đạo.

## 4. Tiêu chí lựa chọn control owner

Không nên chỉ chọn người có chức danh cao nhất hoặc người đang trực tiếp sử dụng công cụ. Người được chỉ định cần có khả năng bảo đảm kiểm soát đạt mục tiêu trong phạm vi được giao.

### 4.1. Có quyền hạn phù hợp

Người sở hữu cần có khả năng yêu cầu các bên liên quan thực hiện công việc, ưu tiên xử lý sai lệch và đề xuất nguồn lực. Nếu kiểm soát phụ thuộc nhiều đơn vị, người sở hữu cần có quyền điều phối hoặc cơ chế chuyển cấp hiệu quả.

### 4.2. Hiểu quy trình và rủi ro

Người sở hữu cần hiểu mục tiêu kiểm soát, tài sản, kịch bản rủi ro, điểm phụ thuộc và hậu quả nếu kiểm soát thất bại. Kiến thức này giúp đánh giá liệu cách kiểm soát hiện tại còn phù hợp hay không.

### 4.3. Có khả năng duy trì hoạt động

Người được chỉ định cần có đủ thời gian, nhân sự, kỹ năng và ngân sách hoặc có khả năng đề xuất nguồn lực. Một người không có điều kiện vận hành hoặc giám sát sẽ khó thực hiện trách nhiệm thực tế.

### 4.4. Có khả năng tiếp cận bằng chứng

Chủ sở hữu phải có quyền truy cập hoặc cơ chế yêu cầu cung cấp dữ liệu cần thiết để xác minh kiểm soát. Ví dụ, chủ sở hữu kiểm soát rà soát quyền cần nhận được danh sách tài khoản, quyền thực tế và thông tin thay đổi nhân sự.

### 4.5. Có khả năng phối hợp và chuyển cấp

Người sở hữu cần biết cách làm việc với đơn vị nghiệp vụ, kỹ thuật, an ninh thông tin, pháp chế và nhà cung cấp. Khi kiểm soát không đạt mục tiêu, họ phải có khả năng báo cáo đúng cấp và đề xuất phương án.

### 4.6. Không có xung đột lợi ích không thể kiểm soát

Nếu một người vừa thực hiện kiểm soát vừa tự xác nhận độc lập rằng kiểm soát hiệu quả, độ tin cậy của đánh giá có thể bị ảnh hưởng. Tổ chức cần tách người vận hành và người kiểm tra khi mức độ rủi ro hoặc yêu cầu độc lập đòi hỏi.

### 4.7. Có người thay thế và kế hoạch bàn giao

Kiểm soát không nên phụ thuộc vào một cá nhân duy nhất. Cần có người dự phòng, hướng dẫn, quyền truy cập và cơ chế bàn giao khi người sở hữu nghỉ phép, chuyển công tác hoặc rời tổ chức.

## 5. Quy trình chỉ định chủ sở hữu kiểm soát

Có thể sử dụng quy trình bảy bước sau để chỉ định và ghi nhận trách nhiệm.

### Bước 1 – Xác định kiểm soát cần giao

Xác định mã kiểm soát, mục tiêu, rủi ro liên quan, tài sản, phạm vi và tần suất. Nếu kiểm soát chưa có mô tả rõ ràng, cần làm rõ trước khi giao trách nhiệm.

Ví dụ: kiểm soát AC-01 có mục tiêu bảo đảm quyền truy cập đặc quyền được phê duyệt và rà soát định kỳ, áp dụng cho các hệ thống sản xuất.

### Bước 2 – Xác định đơn vị có khả năng sở hữu

Tìm bộ phận quản lý quy trình, hệ thống hoặc năng lực thực hiện kiểm soát. Cân nhắc nơi có quyền quyết định, hiểu rủi ro và kiểm soát được các phụ thuộc chính.

Ví dụ: bộ phận IAM có thể sở hữu quy trình cấp quyền kỹ thuật; quản lý đơn vị nghiệp vụ chịu trách nhiệm xác nhận nhu cầu công việc của nhân viên.

### Bước 3 – Đánh giá ứng viên theo tiêu chí

Kiểm tra quyền hạn, năng lực, nguồn lực, khả năng tiếp cận bằng chứng và xung đột lợi ích. Nếu một ứng viên không đáp ứng đủ điều kiện, cần xác định người đồng sở hữu, cơ chế hỗ trợ hoặc cấp quản lý chịu trách nhiệm.

### Bước 4 – Xác định trách nhiệm và quyền hạn

Ghi rõ người chịu trách nhiệm giải trình, người thực hiện, người phê duyệt, người được tham vấn và người cần được thông báo. Nêu quyền yêu cầu dữ liệu, phê duyệt thay đổi, xử lý sai lệch và chuyển cấp.

### Bước 5 – Xác nhận chấp nhận vai trò

Người được chỉ định cần hiểu phạm vi, kết quả mong đợi, thời gian, nguồn lực và cơ chế báo cáo. Việc xác nhận có thể được ghi trong danh mục kiểm soát, quyết định phân công hoặc hồ sơ quản trị.

### Bước 6 – Công bố và cập nhật danh mục

Cập nhật tên hoặc chức danh chủ sở hữu, đơn vị, người thay thế, ngày hiệu lực và các kiểm soát liên quan trong kho quản lý. Thông báo cho người vận hành, chủ sở hữu rủi ro và bộ phận giám sát.

### Bước 7 – Rà soát định kỳ và khi có thay đổi

Kiểm tra việc phân công còn phù hợp không khi có thay đổi tổ chức, hệ thống, quy trình, nhân sự, mức rủi ro hoặc phạm vi kiểm soát. Cập nhật lịch sử khi thay đổi chủ sở hữu.

## 6. Phân công trách nhiệm bằng RACI

RACI là cách biểu diễn vai trò trong một hoạt động:

- **R – Responsible:** người trực tiếp thực hiện công việc.
- **A – Accountable:** người chịu trách nhiệm giải trình cuối cùng về kết quả.
- **C – Consulted:** bên cần được tham vấn trước hoặc trong khi thực hiện.
- **I – Informed:** bên cần được thông báo về kết quả hoặc quyết định.

Với mỗi hoạt động, nên có một vai trò A rõ ràng. Có thể có nhiều người R, C hoặc I tùy phạm vi. Nếu một kiểm soát có nhiều chủ sở hữu cùng chịu trách nhiệm, cần tách các mục tiêu hoặc hoạt động để tránh không rõ ai chịu trách nhiệm cuối cùng.

### Ví dụ RACI cho kiểm soát cấp và rà soát quyền truy cập

| Hoạt động | Control owner IAM | Quản lý đơn vị | Nhân sự | Người vận hành IAM | GRC |
|---|---|---|---|---|---|
| Xác định tiêu chí cấp quyền | A | C | C | R | C |
| Xác nhận nhu cầu công việc | I | A/R | C | I | I |
| Thực hiện cấp quyền | A | I | I | R | I |
| Rà soát quyền định kỳ | A | R | C | R | C |
| Thu hồi quyền khi nhân sự nghỉ việc | A | C | R | R | I |
| Theo dõi sai lệch và hành động khắc phục | A | R | C | R | C |
| Báo cáo hiệu quả kiểm soát | A/R | I | I | C | C |

Bảng trên chỉ là ví dụ. Trong tổ chức thực tế, RACI phải phản ánh phân quyền và quy trình đã được phê duyệt. Chẳng hạn, quản lý đơn vị có thể chịu trách nhiệm xác nhận quyền cần thiết, còn control owner IAM chịu trách nhiệm bảo đảm quy trình kỹ thuật cấp và thu hồi quyền hoạt động.

Không nên dùng RACI thay cho mô tả trách nhiệm chi tiết. Với mỗi kiểm soát, vẫn cần ghi rõ đầu ra, tần suất, bằng chứng và cơ chế xử lý khi không hoàn thành.

## 7. Một kiểm soát có nhiều đơn vị tham gia

Nhiều kiểm soát chạy xuyên suốt các bộ phận. Ví dụ, quy trình thu hồi quyền khi nhân viên nghỉ việc phụ thuộc vào nhân sự thông báo sự kiện, quản lý xác nhận, hệ thống IAM thực hiện thu hồi và an ninh vận hành giám sát các truy cập bất thường.

Có ba cách tổ chức trách nhiệm:

**Một chủ sở hữu đầu mối, nhiều đơn vị thực hiện.** Chọn một control owner chịu trách nhiệm tổng thể về kết quả kiểm soát. Các bộ phận khác có nhiệm vụ được mô tả rõ trong quy trình hoặc RACI. Cách này phù hợp khi kiểm soát có một quy trình đầu cuối và có đơn vị điều phối đủ thẩm quyền.

**Tách thành các kiểm soát thành phần.** Nếu mỗi bộ phận chịu trách nhiệm về một mục tiêu hoặc hoạt động riêng biệt, có thể tạo các kiểm soát thành phần với chủ sở hữu riêng. Ví dụ, kiểm soát thông báo nghỉ việc thuộc nhân sự; kiểm soát thu hồi tài khoản thuộc IAM; kiểm soát giám sát truy cập sau khi nghỉ việc thuộc an ninh vận hành. Các kiểm soát cần được liên kết với cùng kịch bản rủi ro.

**Chủ sở hữu ở cấp dịch vụ hoặc quy trình dùng chung.** Với dịch vụ tập trung như nền tảng danh tính, một đơn vị có thể sở hữu dịch vụ và chịu trách nhiệm về kiểm soát nền tảng. Các đơn vị sử dụng dịch vụ chịu trách nhiệm về dữ liệu, vai trò và yêu cầu nghiệp vụ trong phạm vi của họ.

Dù chọn cách nào, cần tránh hai tình huống: không ai nhận trách nhiệm cuối cùng, hoặc nhiều đơn vị cùng nghĩ rằng đơn vị khác chịu trách nhiệm. Mỗi mục tiêu và hoạt động quan trọng phải có người chịu trách nhiệm giải trình rõ ràng.

## 8. Quyền hạn và nguồn lực cần giao cho control owner

Chỉ ghi tên người sở hữu trong danh mục là chưa đủ. Người này cần được trao quyền và nguồn lực tương xứng.

| Năng lực hoặc quyền hạn | Nội dung cần bảo đảm |
|---|---|
| Quyền điều phối | Yêu cầu các đơn vị liên quan thực hiện phần việc đã được giao |
| Quyền tiếp cận thông tin | Nhận dữ liệu, nhật ký, hồ sơ và kết quả cần thiết để giám sát |
| Quyền đề xuất thay đổi | Đề xuất cập nhật quy trình, cấu hình, phạm vi hoặc tiêu chí kiểm soát |
| Quyền chuyển cấp | Báo cáo rủi ro, sai lệch hoặc thiếu nguồn lực đến cấp có thẩm quyền |
| Nguồn lực | Nhân sự, ngân sách, công cụ và thời gian để duy trì kiểm soát |
| Năng lực chuyên môn | Kiến thức về quy trình, hệ thống, rủi ro và phương pháp kiểm soát |
| Hỗ trợ vận hành | Người thay thế, hướng dẫn và quy trình bàn giao |
| Quyền xác nhận kết quả | Có thể xem xét và xác nhận bằng chứng vận hành trong phạm vi trách nhiệm |

Nếu control owner chịu trách nhiệm nhưng không có quyền yêu cầu bộ phận phụ thuộc cung cấp dữ liệu hoặc xử lý sai lệch, tổ chức cần thiết lập cơ chế hỗ trợ ở cấp quản lý. Trách nhiệm phải đi cùng thẩm quyền thực tế.

## 9. Duy trì trách nhiệm trong suốt vòng đời kiểm soát

Trách nhiệm của chủ sở hữu không kết thúc sau khi kiểm soát được thiết kế hoặc triển khai. Có thể chia thành các giai đoạn:

| Giai đoạn | Trách nhiệm của control owner | Đầu ra hoặc bằng chứng |
|---|---|---|
| Thiết kế | Xác nhận mục tiêu, phạm vi, tần suất, tiêu chí và phương thức thực hiện | Mô tả kiểm soát, quy trình, RACI |
| Triển khai | Bảo đảm có người, công cụ, quyền và đào tạo cần thiết | Cấu hình, hướng dẫn, hồ sơ triển khai |
| Vận hành | Theo dõi thực hiện đúng lịch, xử lý lỗi và ngoại lệ | Nhật ký, phiếu công việc, báo cáo |
| Đánh giá | Kiểm tra hiệu lực thiết kế và vận hành, phối hợp kiểm thử | Kết quả kiểm tra, phát hiện, hành động |
| Cải tiến | Điều chỉnh khi rủi ro, hệ thống hoặc nghĩa vụ thay đổi | Phiên bản mới, quyết định thay đổi |
| Kết thúc hoặc thay thế | Bảo đảm kiểm soát cũ được ngừng đúng cách và trách nhiệm được chuyển giao | Biên bản bàn giao, lịch sử thay đổi |

### Theo dõi hoạt động kiểm soát

Chủ sở hữu cần biết kiểm soát có được thực hiện đúng lịch và có bằng chứng không. Có thể sử dụng bảng theo dõi:

| Kiểm soát | Tần suất | Người vận hành | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Rà soát quyền đặc quyền | Hằng tháng | Chuyên viên IAM | Danh sách quyền và xác nhận quản lý | Đúng hạn/Trễ |
| Kiểm thử khôi phục sao lưu | Hằng quý | Nhóm hạ tầng | Biên bản khôi phục | Đạt/Không đạt |
| Rà soát cảnh báo truy cập | Hằng ngày | Nhóm SOC | Hồ sơ xử lý cảnh báo | Đạt/Quá hạn |
| Đánh giá nhà cung cấp trọng yếu | Theo kỳ hợp đồng | Quản lý nhà cung cấp | Hồ sơ đánh giá và kế hoạch xử lý | Hoàn tất/Chờ xử lý |

Bảng cần phản ánh tình trạng thực tế và có đường dẫn hoặc mã tham chiếu đến bằng chứng. Không nên chỉ ghi trạng thái “đạt” mà không lưu căn cứ.

### Xử lý khi kiểm soát không đạt

Khi kiểm soát thất bại, chủ sở hữu cần:

1. Xác định phạm vi và thời gian sai lệch.
2. Đánh giá ảnh hưởng đến tài sản và kịch bản rủi ro.
3. Thực hiện biện pháp tạm thời hoặc kiểm soát bù trừ khi cần.
4. Giao người phụ trách và thời hạn khắc phục.
5. Chuyển cấp nếu rủi ro vượt giới hạn hoặc có sự cố.
6. Xác minh hành động khắc phục đã có hiệu lực.
7. Cập nhật hồ sơ, bằng chứng và đánh giá rủi ro còn lại.

Nếu sai lệch liên quan sự cố an ninh, cần kích hoạt quy trình ứng phó tương ứng. Control owner phối hợp cung cấp thông tin về kiểm soát và bằng chứng, không thay thế vai trò chỉ huy xử lý sự cố nếu tổ chức đã phân công vai trò đó.

## 10. Quản lý thay đổi chủ sở hữu

Chủ sở hữu có thể thay đổi khi nhân sự nghỉ việc, chuyển bộ phận, tái cơ cấu, thay đổi nhà cung cấp hoặc chuyển dịch vụ sang đơn vị khác. Nếu danh mục không được cập nhật, thông báo và yêu cầu phê duyệt có thể gửi đến người không còn chịu trách nhiệm.

Khi thay đổi chủ sở hữu, cần thực hiện:

- Xác định người hoặc vai trò tiếp nhận.
- Kiểm tra năng lực, quyền hạn và nguồn lực của người mới.
- Bàn giao mục tiêu, phạm vi, lịch vận hành, người thực hiện và bằng chứng.
- Bàn giao các sai lệch, ngoại lệ, rủi ro còn lại và kế hoạch chưa hoàn thành.
- Cập nhật danh mục kiểm soát, RACI và danh sách liên hệ.
- Ghi nhận ngày hiệu lực và người phê duyệt thay đổi.
- Thông báo cho risk owner, đơn vị vận hành và bộ phận giám sát.

Không nên để khoảng trống trách nhiệm trong thời gian bàn giao. Nếu người mới chưa được chỉ định, quản lý cấp trên hoặc vai trò dự phòng cần tạm thời tiếp nhận trách nhiệm theo quy trình.

## 11. Danh mục kiểm soát và thông tin cần quản lý

Tổ chức nên duy trì một danh mục kiểm soát tập trung hoặc kho dữ liệu tương đương. Mỗi bản ghi cần có mã duy nhất và thông tin đủ để xác định trách nhiệm.

| Trường thông tin | Nội dung |
|---|---|
| Control ID | Mã định danh duy nhất |
| Tên kiểm soát | Tên ngắn phản ánh hoạt động hoặc kết quả |
| Control objective | Mục tiêu kiểm soát cần đạt |
| Risk ID | Rủi ro được kiểm soát hoặc giảm thiểu |
| Phạm vi | Hệ thống, dữ liệu, quy trình, đơn vị và môi trường |
| Control owner | Người hoặc vai trò chịu trách nhiệm giải trình |
| Đơn vị sở hữu | Bộ phận chịu trách nhiệm chính |
| Control operator | Người hoặc nhóm thực hiện |
| Người thay thế | Vai trò dự phòng khi chủ sở hữu vắng mặt |
| Tần suất | Liên tục, theo sự kiện, hằng ngày, hằng tháng hoặc theo kỳ |
| Loại kiểm soát | Phòng ngừa, phát hiện, khắc phục; thủ công, tự động hoặc kết hợp |
| Bằng chứng | Loại bằng chứng, nơi lưu, thời hạn lưu và người xác nhận |
| Chỉ số | KPI, KRI hoặc tiêu chí đánh giá hiệu quả |
| Trạng thái | Thiết kế, triển khai, vận hành, cần khắc phục hoặc ngừng |
| Ngày hiệu lực | Ngày bắt đầu trách nhiệm |
| Ngày rà soát | Thời điểm đánh giá lại chủ sở hữu và kiểm soát |
| Lịch sử | Thay đổi chủ sở hữu, phạm vi, tần suất và quyết định liên quan |

Danh mục cần được bảo vệ phù hợp vì có thể chứa thông tin về kiến trúc, quyền truy cập, điểm yếu và hoạt động kiểm soát. Chỉ những người có nhu cầu công việc mới được truy cập hoặc chỉnh sửa.

## 12. Đo lường chất lượng phân công control owner

Tổ chức có thể theo dõi chất lượng phân công bằng một số chỉ số:

- Tỷ lệ kiểm soát trọng yếu có control owner được xác nhận.
- Tỷ lệ kiểm soát có người vận hành và người thay thế.
- Tỷ lệ chủ sở hữu đã xác nhận trách nhiệm trong kỳ.
- Tỷ lệ kiểm soát có bằng chứng vận hành đúng lịch.
- Số kiểm soát quá hạn chưa có người chịu trách nhiệm xử lý.
- Số lần phát hiện sai lệch do trách nhiệm giữa các bộ phận không rõ.
- Thời gian trung bình để cập nhật chủ sở hữu sau thay đổi tổ chức.
- Tỷ lệ hành động khắc phục được hoàn thành đúng hạn.

Không nên chỉ tối ưu tỷ lệ kiểm soát có tên chủ sở hữu. Một bản ghi có tên người nhưng người đó không có thẩm quyền, không hiểu mục tiêu hoặc không tiếp cận được bằng chứng vẫn là phân công yếu. Cần kết hợp số liệu với đánh giá về năng lực, nguồn lực, trách nhiệm thực tế và hiệu quả kiểm soát.

## 13. Ví dụ thực hành: Chỉ định chủ sở hữu cho kiểm soát sao lưu

Một doanh nghiệp cung cấp dịch vụ trực tuyến cần bảo đảm dữ liệu giao dịch có thể khôi phục sau sự cố. Mục tiêu kiểm soát là dữ liệu trọng yếu phải được sao lưu theo lịch, được bảo vệ và có thể khôi phục trong giới hạn RTO/RPO đã phê duyệt.

### Xác định các vai trò

| Vai trò | Người hoặc đơn vị được chỉ định trong ví dụ | Trách nhiệm |
|---|---|---|
| Risk owner | Giám đốc vận hành dịch vụ | Chịu trách nhiệm về rủi ro gián đoạn và mất dữ liệu |
| Control owner | Quản lý hạ tầng | Bảo đảm thiết kế, lịch, phạm vi và hiệu quả kiểm soát sao lưu |
| Control operator | Nhóm vận hành nền tảng | Theo dõi tác vụ, xử lý lỗi và lưu nhật ký |
| Asset owner | Chủ sở hữu dữ liệu giao dịch | Xác nhận phạm vi, phân loại và yêu cầu khôi phục |
| Control tester | Nhóm kiểm thử độc lập hoặc người được phân công | Kiểm tra kết quả khôi phục và bằng chứng |
| GRC | Bộ phận quản trị rủi ro và tuân thủ | Theo dõi chỉ báo, ngoại lệ và báo cáo |

### Xác nhận năng lực của chủ sở hữu

Quản lý hạ tầng được chọn vì quản lý nền tảng sao lưu, có quyền phân bổ nhân sự vận hành, có khả năng yêu cầu nhóm ứng dụng xác nhận phạm vi dữ liệu và có thể trình lãnh đạo khi thiếu nguồn lực. Người này không cần tự chạy từng tác vụ sao lưu, nhưng phải bảo đảm có lịch, giám sát, cảnh báo và kiểm thử khôi phục.

### Giao nhiệm vụ và bằng chứng

| Nội dung | Trách nhiệm | Bằng chứng |
|---|---|---|
| Phê duyệt phạm vi dữ liệu | Asset owner phối hợp control owner | Danh sách hệ thống và dữ liệu |
| Thiết kế lịch và chính sách sao lưu | Control owner | Tài liệu cấu hình và lịch sao lưu |
| Vận hành tác vụ | Control operator | Nhật ký và cảnh báo |
| Kiểm tra khả năng khôi phục | Control owner phối hợp control tester | Biên bản kiểm thử, thời gian và kết quả |
| Theo dõi sai lệch | Control owner | Danh sách lỗi, hành động và thời hạn |
| Báo cáo rủi ro còn lại | Risk owner | Báo cáo rủi ro và quyết định xử lý |

Nếu kiểm thử khôi phục thất bại, control owner cần xác định nguyên nhân, đề xuất biện pháp sửa và thông báo risk owner. Risk owner đánh giá ảnh hưởng tổng thể đến hoạt động và quyết định có cần chấp nhận rủi ro còn lại, bổ sung nguồn lực hoặc thay đổi kế hoạch không.

Ví dụ cho thấy control owner phải có khả năng điều phối và giải trình về kết quả, còn người vận hành thực hiện các bước kỹ thuật. Phân công rõ giúp tổ chức không nhầm lẫn giữa người chạy tác vụ và người chịu trách nhiệm bảo đảm kiểm soát đạt mục tiêu.

## 14. Những sai lầm thường gặp khi chỉ định chủ sở hữu

**Chỉ ghi tên một người mà không xác định trách nhiệm.** Cần nêu rõ mục tiêu, phạm vi, quyền hạn, đầu ra và cơ chế báo cáo.

**Chọn người có chức danh cao nhưng không kiểm soát được hoạt động.** Chức danh không thay thế hiểu biết quy trình, quyền điều phối và khả năng tiếp cận bằng chứng.

**Giao trách nhiệm nhưng không giao nguồn lực.** Chủ sở hữu cần nhân sự, thời gian, công cụ và quyền yêu cầu hỗ trợ.

**Nhầm risk owner với control owner.** Risk owner quản lý rủi ro tổng thể; control owner chịu trách nhiệm về kiểm soát cụ thể. Một rủi ro có thể có nhiều control owner.

**Để nhiều người cùng chịu trách nhiệm cuối cùng mà không phân định.** Cần một vai trò A rõ ràng cho từng hoạt động hoặc mục tiêu. Nếu kiểm soát gồm nhiều phần độc lập, hãy tách thành các kiểm soát thành phần.

**Không có người thay thế.** Nghỉ phép, chuyển công tác hoặc nghỉ việc có thể tạo khoảng trống. Cần cơ chế dự phòng và bàn giao.

**Để chủ sở hữu tự kiểm tra độc lập công việc của mình.** Cần xem xét xung đột lợi ích và bố trí đánh giá độc lập phù hợp với mức rủi ro.

**Không cập nhật khi cơ cấu tổ chức thay đổi.** Danh mục lỗi thời làm cảnh báo và trách nhiệm chuyển cấp không đến đúng người.

**Đánh giá chủ sở hữu chỉ qua việc hoàn thành biểu mẫu.** Cần xem kiểm soát có đạt mục tiêu, bằng chứng có tin cậy và sai lệch có được xử lý hay không.

## 15. Bài tập tình huống

Một công ty sử dụng dịch vụ đám mây để lưu trữ dữ liệu khách hàng. Quyền truy cập được cấp bởi nhóm IAM, nhu cầu công việc do quản lý đơn vị xác nhận, dữ liệu được phân loại bởi chủ sở hữu dữ liệu và các cảnh báo truy cập được theo dõi bởi nhóm SOC. Kiểm toán gần đây phát hiện một số quyền đã được cấp nhưng không có xác nhận nhu cầu công việc, đồng thời việc rà soát quyền giữa các đơn vị chưa được thực hiện đúng lịch.

### Nhiệm vụ

1. Xác định mục tiêu kiểm soát cần đạt.
2. Đề xuất control owner cho quy trình cấp và rà soát quyền.
3. Phân biệt trách nhiệm của risk owner, asset owner, control owner và control operator.
4. Lập RACI cho các hoạt động xác nhận nhu cầu, phê duyệt, cấp quyền, rà soát và thu hồi.
5. Xác định quyền hạn và nguồn lực cần giao cho control owner.
6. Nêu bằng chứng cần lưu và chỉ số theo dõi hiệu quả.
7. Đề xuất cách xử lý nếu quản lý đơn vị không hoàn tất rà soát đúng hạn.

### Gợi ý phân tích

Mục tiêu kiểm soát có thể là: quyền truy cập dữ liệu khách hàng phải được cấp dựa trên nhu cầu công việc được xác nhận và phê duyệt, được rà soát theo lịch, đồng thời quyền không còn phù hợp phải được thu hồi kịp thời.

Quản lý IAM có thể là control owner của quy trình kỹ thuật cấp và rà soát quyền nếu có quyền điều phối nhóm IAM, kiểm soát hệ thống và theo dõi các yêu cầu. Quản lý đơn vị chịu trách nhiệm xác nhận nhu cầu công việc. Chủ sở hữu dữ liệu xác định yêu cầu bảo vệ và phân loại. Nhóm IAM vận hành cấp/thu hồi. Nhóm SOC giám sát truy cập. Risk owner chịu trách nhiệm tổng thể về rủi ro truy cập trái phép.

Bằng chứng gồm yêu cầu cấp quyền, phê duyệt, danh sách quyền thực tế, báo cáo rà soát, nhật ký cấp/thu hồi và hồ sơ xử lý sai lệch. Chỉ số có thể gồm tỷ lệ yêu cầu có phê duyệt trước khi cấp, tỷ lệ rà soát hoàn thành đúng hạn, thời gian thu hồi quyền và số quyền không phù hợp còn tồn tại.

Nếu quản lý đơn vị không rà soát đúng hạn, control owner cần nhắc việc, ghi nhận quá hạn, đánh giá ảnh hưởng và chuyển cấp theo quy trình. Với quyền có rủi ro cao, tổ chức có thể áp dụng biện pháp tạm thời như hạn chế quyền hoặc yêu cầu xác nhận lại trước khi tiếp tục truy cập, theo chính sách đã phê duyệt.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Trách nhiệm chính của control owner là gì?

- A. Tự thực hiện mọi thao tác kỹ thuật của kiểm soát.
- B. Chịu trách nhiệm giải trình rằng kiểm soát được thiết kế, triển khai và duy trì để đạt mục tiêu.
- C. Thay thế chủ sở hữu rủi ro trong mọi quyết định.
- D. Thực hiện kiểm toán độc lập cho chính kiểm soát của mình.

Đáp án: **B**. Control owner có thể giao hoạt động vận hành nhưng vẫn chịu trách nhiệm về kết quả trong phạm vi được giao.

**Câu 2.** Risk owner khác control owner như thế nào?

Đáp án gợi ý: Risk owner chịu trách nhiệm quản lý rủi ro tổng thể và rủi ro còn lại; control owner chịu trách nhiệm về thiết kế và hiệu quả của một kiểm soát cụ thể. Một rủi ro có thể liên quan đến nhiều kiểm soát và nhiều control owner.

**Câu 3.** Vì sao không nên chỉ định một control owner mà không giao quyền hạn và nguồn lực?

Đáp án gợi ý: Vì người đó sẽ không thể điều phối đơn vị liên quan, yêu cầu bằng chứng, xử lý sai lệch hoặc duy trì hoạt động. Trách nhiệm cần đi cùng thẩm quyền và điều kiện thực hiện.

**Câu 4.** Một kiểm soát có nhiều bộ phận tham gia. Làm thế nào để tránh không ai chịu trách nhiệm cuối cùng?

Đáp án gợi ý: Chỉ định một chủ sở hữu đầu mối cho mục tiêu hoặc kiểm soát đầu cuối, mô tả rõ nhiệm vụ các bên bằng RACI; hoặc tách thành các kiểm soát thành phần với chủ sở hữu riêng và liên kết chúng với cùng rủi ro.

**Câu 5.** Khi nào cần cập nhật control owner?

Đáp án gợi ý: Khi nhân sự hoặc cơ cấu tổ chức thay đổi, kiểm soát chuyển sang đơn vị khác, phạm vi hệ thống thay đổi hoặc người sở hữu không còn quyền hạn, năng lực và nguồn lực cần thiết.

**Câu 6.** Bằng chứng nào giúp xác nhận control owner đang thực hiện trách nhiệm?

Đáp án gợi ý: Mô tả kiểm soát và phân công, lịch vận hành, hồ sơ rà soát, nhật ký, báo cáo sai lệch, hành động khắc phục, biên bản đánh giá và quyết định thay đổi.

---

Chỉ định chủ sở hữu kiểm soát là cách chuyển trách nhiệm quản trị thành công việc có người nhận, quyền hạn và bằng chứng cụ thể. Khi control owner được chọn phù hợp, có nguồn lực, hiểu mục tiêu và duy trì phối hợp với risk owner, chủ sở hữu tài sản cùng người vận hành, tổ chức có thể kiểm soát hiệu quả hơn, phát hiện sai lệch sớm và giải trình rõ ràng về rủi ro còn lại.
