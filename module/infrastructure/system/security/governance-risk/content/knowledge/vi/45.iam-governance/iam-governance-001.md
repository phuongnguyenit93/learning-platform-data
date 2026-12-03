# Identity governance

Danh tính số là cơ sở để xác định ai hoặc thành phần nào đang truy cập hệ thống, dữ liệu và dịch vụ của tổ chức. Mỗi nhân viên, nhà thầu, khách hàng, quản trị viên, ứng dụng, máy chủ hoặc workload có thể có một hay nhiều danh tính và thông tin xác thực. Nếu tổ chức không quản lý thống nhất việc tạo, cấp quyền, thay đổi, rà soát và thu hồi các danh tính này, quyền truy cập có thể tồn tại lâu hơn nhu cầu, vượt quá nhiệm vụ hoặc không có người chịu trách nhiệm.

Identity governance là hoạt động quản trị nhằm bảo đảm danh tính và quyền truy cập được cấp đúng người, đúng mục đích, đúng phạm vi, trong đúng khoảng thời gian và có thể kiểm tra bằng bằng chứng. Hoạt động này kết nối chính sách, vai trò nghiệp vụ, quy trình nhân sự, hệ thống quản lý danh tính, chủ sở hữu tài nguyên, bộ phận an toàn thông tin và kiểm toán. Mục tiêu là giảm rủi ro truy cập trái phép, lạm dụng đặc quyền, xung đột nhiệm vụ và tài khoản tồn tại không cần thiết, đồng thời giúp người dùng hợp lệ truy cập dịch vụ đúng lúc.

Bài học này trình bày phạm vi và nguyên tắc identity governance; mô hình trách nhiệm; vòng đời danh tính; quản lý xác thực và phân quyền; rà soát quyền; tài khoản đặc quyền và danh tính phi con người; phân tách nhiệm vụ; ngoại lệ; bằng chứng và chỉ số quản trị. Nội dung tập trung vào cách tổ chức thiết lập cơ chế quản trị và giám sát, không đi sâu vào cấu hình một sản phẩm IAM cụ thể.

## 1. Identity governance là gì?

Identity governance là tập hợp chính sách, vai trò, quy trình, tiêu chí và cơ chế giám sát để quản lý danh tính cùng quyền truy cập trong toàn bộ vòng đời. Nó trả lời các câu hỏi:

- Danh tính này đại diện cho ai hoặc thành phần nào?
- Ai xác minh danh tính và phê duyệt việc tạo tài khoản?
- Người hoặc dịch vụ cần truy cập tài nguyên nào để thực hiện nhiệm vụ?
- Ai có thẩm quyền cấp, thay đổi và thu hồi quyền?
- Quyền được rà soát lại khi nào và bởi ai?
- Làm thế nào phát hiện quyền quá mức, tài khoản không còn sử dụng hoặc hành vi bất thường?
- Bằng chứng nào chứng minh quyết định cấp quyền và hoạt động rà soát đã được thực hiện?

Identity governance có phạm vi rộng hơn việc vận hành một hệ thống quản lý danh tính và truy cập (Identity and Access Management – IAM). IAM thường bao gồm các công nghệ và quy trình xác thực, cấp quyền, quản lý tài khoản và phiên truy cập. Identity governance xác định vì sao, ai được phép quyết định, tiêu chí nào được áp dụng và cách tổ chức chứng minh các quyết định đó phù hợp.

Một chương trình quản trị tốt phải bao phủ cả danh tính con người và danh tính phi con người. Tài khoản nhân viên, tài khoản nhà thầu, tài khoản quản trị, tài khoản dịch vụ, workload trên nền tảng đám mây, khóa API và chứng thư máy đều có thể tạo ra đường truy cập cần được quản lý.

## 2. Mục tiêu và phạm vi quản trị

### 2.1. Mục tiêu

**Đúng danh tính:** Mỗi tài khoản phải gắn với một cá nhân, tổ chức hoặc thành phần kỹ thuật có thể xác định và có người chịu trách nhiệm.

**Đúng quyền:** Quyền truy cập phải gắn với nhiệm vụ, mục đích xử lý và nhu cầu nghiệp vụ đã được phê duyệt.

**Đúng thời điểm:** Quyền được cấp khi cần, thay đổi khi vai trò thay đổi và thu hồi kịp thời khi quan hệ hoặc nhu cầu kết thúc.

**Đúng mức:** Người dùng chỉ có quyền tối thiểu cần thiết. Quyền nhạy cảm và đặc quyền phải có kiểm soát bổ sung.

**Có trách nhiệm giải trình:** Quyết định cấp quyền, thay đổi, rà soát và ngoại lệ phải có người phê duyệt và bằng chứng.

**Có khả năng phát hiện:** Tổ chức phải theo dõi tài khoản mồ côi, quyền bất thường, đăng nhập rủi ro và dấu hiệu lạm dụng.

**Có thể phục hồi và ứng phó:** Tổ chức có quy trình khóa tài khoản, thu hồi thông tin xác thực, xử lý tài khoản bị chiếm đoạt và cấp quyền khẩn cấp có kiểm soát.

### 2.2. Phạm vi danh tính

| Loại danh tính | Ví dụ | Mối quan tâm quản trị |
|---|---|---|
| Nhân viên | Nhân viên chính thức, nhân viên thời vụ | Quan hệ lao động, vị trí, đơn vị, thay đổi nhiệm vụ và nghỉ việc |
| Nhà thầu và đối tác | Chuyên gia tư vấn, kỹ thuật viên nhà cung cấp | Người bảo trợ nội bộ, hợp đồng, thời hạn và phạm vi truy cập |
| Khách hàng và người dùng bên ngoài | Người dùng cổng dịch vụ, khách hàng doanh nghiệp | Đăng ký, xác minh, đồng ý điều khoản, khôi phục tài khoản và chống chiếm đoạt |
| Tài khoản đặc quyền | Quản trị hệ điều hành, cơ sở dữ liệu, tenant đám mây | Phê duyệt riêng, kiểm soát phiên, ghi hình/ghi nhật ký và rà soát thường xuyên |
| Tài khoản dịch vụ | Tài khoản ứng dụng gọi API, tài khoản chạy batch | Chủ sở hữu kỹ thuật, mục đích, quyền tối thiểu, bí mật và luân chuyển |
| Workload identity | Pod, function, VM, workload trên cloud | Danh tính theo workload, liên kết môi trường, quyền ngắn hạn và tránh bí mật tĩnh |
| Danh tính thiết bị | Máy tính, thiết bị mạng, thiết bị IoT | Đăng ký, chứng thư, trạng thái tuân thủ và thu hồi khi mất hoặc ngừng sử dụng |

Tổ chức cần xác định rõ hệ thống và nhóm danh tính thuộc phạm vi, kể cả các hệ thống cũ hoặc ứng dụng do đơn vị nghiệp vụ tự triển khai. Một danh tính không được bỏ khỏi chương trình chỉ vì nó không nằm trong nền tảng IAM trung tâm.

## 3. Nguyên tắc quản trị danh tính và quyền truy cập

1. **Một danh tính có thể quy trách nhiệm:** Mỗi tài khoản cá nhân phải liên kết với một cá nhân đã được xác minh; tài khoản kỹ thuật phải có chủ sở hữu chịu trách nhiệm.
2. **Quyền tối thiểu:** Chỉ cấp quyền cần cho nhiệm vụ, dữ liệu và thời gian cụ thể.
3. **Mặc định từ chối:** Không có quyền thì không truy cập; việc cấp quyền phải có căn cứ và được phê duyệt.
4. **Phân tách nhiệm vụ:** Không để một cá nhân tự thực hiện toàn bộ các bước nhạy cảm mà không có kiểm tra độc lập phù hợp.
5. **Tách tài khoản thường và tài khoản đặc quyền:** Hoạt động quản trị cần danh tính và quy trình riêng, hạn chế sử dụng tài khoản quản trị cho công việc hằng ngày.
6. **Quyền có thời hạn:** Quyền tạm thời hoặc quyền theo dự án phải có ngày hết hạn hoặc điều kiện thu hồi.
7. **Rà soát theo rủi ro:** Tài khoản và quyền có mức ảnh hưởng cao cần được rà soát thường xuyên hơn.
8. **Bằng chứng có thể truy vết:** Mỗi quyết định cần chỉ ra người yêu cầu, người phê duyệt, tài nguyên, quyền, thời điểm và lý do.
9. **Tách nhiệm vụ quản trị:** Người yêu cầu, người phê duyệt, người cấp quyền và người kiểm tra cần được phân công phù hợp với mức độ nhạy cảm.
10. **Bảo vệ thông tin xác thực:** Mật khẩu, khóa, token, chứng thư và yếu tố xác thực phải được bảo vệ theo mức rủi ro.

Các nguyên tắc cần được cụ thể hóa thành chính sách và tiêu chí có thể kiểm tra. Ví dụ, “quyền phải phù hợp” là tuyên bố quá chung; một tiêu chí hữu ích hơn là “quyền truy cập dữ liệu lương chỉ được cấp theo vai trò đã phê duyệt, có chủ sở hữu dữ liệu xác nhận và được rà soát theo chu kỳ quy định”.

## 4. Mô hình quản trị và trách nhiệm

Identity governance cần sự tham gia của nhiều chức năng. Không một nhóm kỹ thuật nào có thể tự quyết định toàn bộ quyền nghiệp vụ, mức chấp nhận rủi ro và nghĩa vụ tuân thủ.

| Vai trò | Trách nhiệm chính |
|---|---|
| Ban lãnh đạo / cấp quản trị | Phê duyệt chính sách, khẩu vị rủi ro, nguyên tắc và nguồn lực |
| Chủ sở hữu nghiệp vụ | Xác định nhiệm vụ, vai trò và nhu cầu truy cập phục vụ hoạt động |
| Chủ sở hữu dữ liệu hoặc ứng dụng | Xác định quyền được phép trên tài nguyên, phê duyệt truy cập nhạy cảm và rà soát định kỳ |
| Quản lý trực tiếp | Xác nhận quan hệ công việc, vị trí, nhiệm vụ và thay đổi nhân sự |
| Nhân sự | Cung cấp sự kiện tuyển dụng, điều chuyển, nghỉ việc và thay đổi trạng thái lao động |
| Nhóm IAM / IT | Vận hành nền tảng danh tính, cấp/thu hồi tài khoản và triển khai chính sách kỹ thuật |
| An toàn thông tin | Định nghĩa yêu cầu bảo mật, kiểm soát đặc quyền, giám sát và tư vấn rủi ro |
| Pháp chế / quyền riêng tư / tuân thủ | Xác định nghĩa vụ, yêu cầu bảo vệ dữ liệu và lưu giữ bằng chứng |
| Kiểm toán nội bộ | Đánh giá độc lập về thiết kế và hiệu quả của kiểm soát IAM |

### 4.1. Chủ sở hữu danh tính và chủ sở hữu quyền

Chủ sở hữu danh tính chịu trách nhiệm về tính hợp lệ và tình trạng của danh tính. Với nhân viên, dữ liệu nhân sự thường là nguồn xác nhận quan hệ lao động. Với tài khoản dịch vụ, chủ sở hữu phải là một cá nhân hoặc nhóm chịu trách nhiệm về ứng dụng sử dụng tài khoản đó.

Chủ sở hữu quyền hoặc tài nguyên chịu trách nhiệm xác định quyền nào được phép và điều kiện cấp quyền. Ví dụ, trưởng bộ phận tài chính có thể xác nhận một nhân viên cần xem báo cáo thanh toán; chủ sở hữu hệ thống tài chính xác định vai trò kỹ thuật tương ứng và giới hạn dữ liệu.

Hai trách nhiệm có thể thuộc cùng một đơn vị nhưng cần được ghi riêng. Người quản lý nhân viên không nhất thiết hiểu đầy đủ rủi ro của quyền quản trị cơ sở dữ liệu; người quản trị hệ thống cũng không nên tự quyết định nhu cầu nghiệp vụ.

### 4.2. Mô hình ba tuyến

Trong mô hình ba tuyến:

- Tuyến thứ nhất gồm các đơn vị nghiệp vụ và vận hành, chịu trách nhiệm sử dụng quyền đúng quy trình và quản lý rủi ro trong hoạt động.
- Tuyến thứ hai gồm chức năng quản trị rủi ro, an toàn thông tin và tuân thủ, thiết lập hướng dẫn, giám sát và phản biện.
- Tuyến thứ ba là kiểm toán nội bộ, đánh giá độc lập về mức độ phù hợp và hiệu quả.

Mô hình này giúp phân biệt người thực hiện kiểm soát với người giám sát và người đánh giá độc lập. Quy mô tổ chức có thể làm thay đổi cách bố trí nhân sự, nhưng không nên xóa bỏ nhu cầu giám sát độc lập.

## 5. Vòng đời danh tính

Vòng đời danh tính thường được mô tả bằng ba nhóm sự kiện: Joiner, Mover và Leaver (JML).

### 5.1. Joiner – tạo danh tính và cấp quyền ban đầu

Khi một nhân viên hoặc nhà thầu bắt đầu làm việc, tổ chức cần:

1. Nhận sự kiện hợp lệ từ hệ thống nguồn như nhân sự hoặc quản lý hợp đồng.
2. Xác minh danh tính và quan hệ với tổ chức.
3. Tạo định danh duy nhất và liên kết với hồ sơ nguồn.
4. Xác định đơn vị, vị trí, quản lý, địa điểm và ngày bắt đầu.
5. Ánh xạ vị trí vào vai trò hoặc gói quyền được phê duyệt.
6. Yêu cầu phê duyệt bổ sung đối với quyền nhạy cảm.
7. Cấp tài khoản và thông tin xác thực qua quy trình an toàn.
8. Ghi nhận bằng chứng và thông báo cho người dùng về trách nhiệm sử dụng.

Không nên cấp quyền chỉ dựa trên yêu cầu miệng hoặc thông tin chưa xác minh. Quyền truy cập trước ngày bắt đầu hoặc quyền ngoài gói chuẩn cần có lý do và phê duyệt riêng.

### 5.2. Mover – thay đổi vị trí hoặc nhiệm vụ

Khi nhân viên chuyển nhóm, thay đổi vai trò, được giao dự án mới hoặc kết thúc nhiệm vụ tạm thời, quyền cũ cần được đánh giá lại.

- Xác định quyền mới cần thiết theo nhiệm vụ mới.
- Xác định quyền cũ không còn cần thiết.
- Kiểm tra xung đột nhiệm vụ và quyền kết hợp.
- Thu hồi hoặc điều chỉnh quyền không còn phù hợp.
- Cập nhật người quản lý và chủ sở hữu phê duyệt.
- Ghi lại thời điểm hiệu lực và bằng chứng.

Một lỗi phổ biến là chỉ cộng thêm quyền cho vai trò mới mà không gỡ quyền của vai trò cũ. Theo thời gian, người dùng tích lũy quyền và có thể truy cập dữ liệu ngoài phạm vi công việc hiện tại.

### 5.3. Leaver – thu hồi danh tính và quyền

Khi quan hệ lao động hoặc hợp đồng kết thúc, tổ chức cần:

- Nhận thông tin nghỉ việc hoặc kết thúc hợp đồng từ nguồn có thẩm quyền.
- Xác định thời điểm hiệu lực và mức độ khẩn cấp.
- Khóa hoặc vô hiệu hóa tài khoản theo thời điểm đã quy định.
- Thu hồi phiên, token, khóa, chứng thư, VPN và quyền truy cập từ xa.
- Thu hồi quyền tại ứng dụng, nền tảng đám mây, thiết bị và nhà cung cấp.
- Chuyển quyền sở hữu dữ liệu, mailbox, công việc và tài sản theo quy trình.
- Thu hồi thiết bị, thẻ ra vào và phương tiện xác thực.
- Xác minh các tài khoản phụ hoặc tài khoản dùng chung có liên quan.
- Lưu bằng chứng hoàn tất và xử lý ngoại lệ nếu có.

Việc khóa tài khoản trong thư mục danh tính trung tâm chưa chắc thu hồi được mọi quyền ở hệ thống độc lập. Cần có danh sách hệ thống thuộc phạm vi và cơ chế xác nhận từ chủ sở hữu ứng dụng.

### 5.4. Sơ đồ vòng đời JML

~~~mermaid
flowchart TD
    A["Sự kiện từ HR / hợp đồng"] --> B{"Loại sự kiện"}
    B -->|Joiner| C["Xác minh và tạo danh tính"]
    C --> D["Ánh xạ vai trò, yêu cầu quyền"]
    D --> E["Phê duyệt và cấp quyền"]
    B -->|Mover| F["Đánh giá nhiệm vụ mới"]
    F --> G["Thêm quyền cần thiết"]
    G --> H["Rà soát và gỡ quyền cũ"]
    B -->|Leaver| I["Khóa danh tính"]
    I --> J["Thu hồi phiên, token, quyền và tài sản"]
    E --> K["Giám sát và rà soát định kỳ"]
    H --> K
    J --> L["Xác minh và lưu bằng chứng"]
    K --> M["Cập nhật theo thay đổi tiếp theo"]
~~~

### 5.5. Tài khoản khẩn cấp và thay đổi ngoài giờ

Một số tình huống cần quyền truy cập ngay để khôi phục dịch vụ hoặc xử lý sự cố. Quy trình khẩn cấp phải xác định người có thẩm quyền, phạm vi quyền, thời hạn, lý do, giám sát và bước rà soát sau sự kiện. Quyền khẩn cấp cần được thu hồi ngay khi nhu cầu kết thúc; không được biến thành quyền thường trực chỉ vì việc thu hồi bị quên.

## 6. Xác thực và bảo đảm danh tính

Xác thực (authentication) là quá trình kiểm tra một chủ thể có đúng là danh tính mà họ tuyên bố hay không. Quản trị xác thực cần xét độ tin cậy của việc đăng ký ban đầu, phương thức xác thực, khôi phục tài khoản và quản lý phiên.

### 6.1. Xác minh danh tính ban đầu

Trước khi cấp danh tính có quyền truy cập tài nguyên quan trọng, tổ chức cần xác minh người hoặc thành phần đó. Mức độ xác minh nên tương xứng với tác động nếu danh tính bị giả mạo.

Với nhân viên, nguồn xác minh có thể là hồ sơ nhân sự và quy trình tuyển dụng. Với nhà thầu, cần liên kết danh tính với hợp đồng và người bảo trợ. Với khách hàng, phương pháp xác minh có thể khác tùy mức rủi ro của dịch vụ. Với workload, danh tính cần gắn với môi trường và chủ sở hữu ứng dụng.

### 6.2. Đa yếu tố và xác thực mạnh

Xác thực đa yếu tố (MFA) kết hợp ít nhất hai yếu tố thuộc các nhóm khác nhau, chẳng hạn:

- Điều người dùng biết: mật khẩu hoặc PIN.
- Điều người dùng có: khóa bảo mật, thiết bị hoặc token.
- Đặc điểm sinh trắc học: yếu tố sinh học được hệ thống xác minh.

MFA có thể giảm rủi ro khi mật khẩu bị lộ, nhưng hiệu quả phụ thuộc vào phương thức, khả năng chống lừa đảo, quy trình khôi phục và cách quản lý thiết bị. Với tài khoản đặc quyền và truy cập từ xa nhạy cảm, nên ưu tiên phương thức xác thực chống phishing khi phù hợp.

### 6.3. Single Sign-On và liên kết danh tính

Single Sign-On (SSO) cho phép người dùng xác thực tại một nhà cung cấp danh tính rồi truy cập nhiều ứng dụng theo cơ chế liên kết. SSO giúp giảm số thông tin xác thực và hỗ trợ quản trị tập trung, nhưng cũng làm nhà cung cấp danh tính trở thành thành phần trọng yếu. Cần bảo vệ tài khoản quản trị, cấu hình liên kết, khóa ký, phiên và quy trình khôi phục.

Khi liên kết danh tính với đối tác hoặc nhà cung cấp, tổ chức cần xác định bên nào xác minh người dùng, thuộc tính nào được tin cậy, quyền nào được ánh xạ và cách thu hồi khi quan hệ kết thúc.

### 6.4. Khôi phục tài khoản và vòng đời thông tin xác thực

Quy trình đặt lại mật khẩu, thay thiết bị MFA, khôi phục khóa hoặc cấp lại chứng thư có thể bị lợi dụng để chiếm đoạt tài khoản. Cần xác minh yêu cầu, giới hạn quyền của nhân viên hỗ trợ, ghi nhận hành động và cảnh báo khi có thay đổi nhạy cảm.

Thông tin xác thực cần được cấp, lưu trữ, xoay vòng hoặc thu hồi theo mức rủi ro. Không gửi mật khẩu hoặc khóa bí mật qua kênh không được bảo vệ; không lưu bí mật trong mã nguồn, tài liệu chia sẻ hoặc hệ thống quản lý công việc thông thường.

## 7. Phân quyền và mô hình kiểm soát truy cập

Ủy quyền (authorization) xác định một danh tính được phép thực hiện hành động nào trên tài nguyên nào trong điều kiện nào. Quản trị quyền phải gắn với mục tiêu nghiệp vụ, phân loại dữ liệu và trách nhiệm chủ sở hữu.

### 7.1. RBAC – kiểm soát truy cập dựa trên vai trò

Role-Based Access Control (RBAC) gán quyền cho vai trò; người dùng được gán vào vai trò theo công việc. Ví dụ:

- Vai trò “Nhân viên bán hàng” được xem đơn hàng trong phạm vi được giao.
- Vai trò “Kế toán thanh toán” được tạo và đối chiếu giao dịch.
- Vai trò “Quản lý nhân sự” được xem một số hồ sơ nhân viên theo phạm vi trách nhiệm.

RBAC dễ quản lý khi tổ chức có cơ cấu vai trò tương đối ổn định. Tuy nhiên, nếu tạo quá nhiều vai trò hoặc gán vai trò quá rộng, mô hình có thể phức tạp và quyền vẫn vượt nhu cầu.

### 7.2. ABAC – kiểm soát truy cập dựa trên thuộc tính

Attribute-Based Access Control (ABAC) quyết định quyền dựa trên thuộc tính của chủ thể, tài nguyên, hành động và ngữ cảnh. Ví dụ, người dùng thuộc phòng tài chính chỉ được xem báo cáo của đơn vị mình trong giờ làm việc và từ thiết bị đạt yêu cầu.

ABAC hữu ích khi quyền phụ thuộc vào ngữ cảnh động, nhưng cần quản trị chất lượng thuộc tính, nguồn dữ liệu, chính sách và cách kiểm thử. Một thuộc tính sai hoặc lỗi thời có thể dẫn đến cấp quyền sai.

### 7.3. Quyền theo quan hệ và chính sách

Một số hệ thống dùng quan hệ giữa người dùng và đối tượng, ví dụ chủ sở hữu tài liệu, thành viên dự án hoặc người được chia sẻ. Dù dùng RBAC, ABAC hay mô hình quan hệ, tổ chức vẫn cần xác định:

- Ai sở hữu chính sách truy cập?
- Ai xác nhận thuộc tính hoặc quan hệ?
- Cách xử lý khi thuộc tính thay đổi hoặc nguồn dữ liệu không khả dụng?
- Làm thế nào kiểm tra quyền hiệu lực và phát hiện quyền thừa?
- Cách ghi lại quyết định cấp quyền và thay đổi chính sách?

### 7.4. Nguyên tắc cấp quyền

- Cấp quyền theo nhóm hoặc vai trò đã được chuẩn hóa khi có thể.
- Tránh gán trực tiếp quyền cá nhân nếu không có lý do cần thiết.
- Tách quyền đọc, sửa, xóa, xuất, phê duyệt và quản trị khi mức rủi ro yêu cầu.
- Giới hạn quyền theo phạm vi dữ liệu, đơn vị, môi trường và thời gian.
- Dùng quyền tạm thời cho nhu cầu ngắn hạn.
- Kiểm tra quyền hiệu lực sau khi kết hợp vai trò, nhóm, quyền trực tiếp và quyền kế thừa.
- Đảm bảo thay đổi chính sách có kiểm thử và phê duyệt.

## 8. Quản lý tài khoản và quyền đặc quyền

Tài khoản đặc quyền có khả năng thay đổi cấu hình, truy cập dữ liệu nhạy cảm, quản lý danh tính hoặc ảnh hưởng nhiều hệ thống. Việc sử dụng sai hoặc bị chiếm đoạt có thể gây hậu quả lớn.

### 8.1. Kiểm soát tài khoản đặc quyền

- Duy trì danh mục tài khoản và quyền đặc quyền trên các hệ thống.
- Xác định người dùng, chủ sở hữu, mục đích và hệ thống liên quan.
- Tách tài khoản quản trị khỏi tài khoản làm việc hằng ngày.
- Yêu cầu phê duyệt riêng và MFA mạnh.
- Chỉ cấp quyền khi cần và trong thời gian giới hạn.
- Dùng giải pháp quản lý truy cập đặc quyền (PAM) khi phù hợp để kiểm soát cấp phát, phiên, bí mật và ghi nhận hoạt động.
- Giám sát hành động nhạy cảm và cảnh báo bất thường.
- Rà soát thường xuyên hơn tài khoản thông thường.
- Có quy trình thu hồi, xoay vòng thông tin xác thực và xử lý khẩn cấp.

### 8.2. Just-in-Time và Just-Enough-Access

Just-in-Time (JIT) cấp quyền đặc quyền trong một khoảng thời gian ngắn khi có yêu cầu hợp lệ. Just-Enough-Access (JEA) giới hạn quyền ở mức đủ cho tác vụ cụ thể. Hai cách tiếp cận giúp giảm thời gian và phạm vi phơi nhiễm của quyền cao.

Một yêu cầu JIT cần nêu người yêu cầu, hệ thống, tác vụ, thời hạn, người phê duyệt và lý do. Sau khi hết thời hạn, quyền phải tự động hoặc theo quy trình được kiểm soát thu hồi. Nhật ký phải cho phép truy vết hành động đã thực hiện trong phiên.

### 8.3. Tài khoản dùng chung

Tài khoản dùng chung làm suy yếu khả năng quy trách nhiệm vì nhiều người sử dụng cùng một danh tính. Nếu không thể loại bỏ ngay, cần có cơ chế cấp phát bí mật theo từng người, ghi nhận người sử dụng, giới hạn thời gian, giám sát phiên và thay đổi bí mật sau khi có sự kiện phù hợp. Tài khoản dùng chung không được xem là ngoại lệ vô thời hạn.

## 9. Quản trị danh tính phi con người

Ứng dụng, dịch vụ, máy chủ, container, workload, thiết bị và pipeline có thể truy cập dữ liệu hoặc gọi API mà không có người dùng tương tác trực tiếp. Các danh tính này thường bị bỏ sót vì không đi qua quy trình nhân sự.

Một danh tính phi con người cần có:

- Mã định danh và mục đích sử dụng rõ ràng.
- Chủ sở hữu kỹ thuật và đơn vị nghiệp vụ chịu trách nhiệm.
- Hệ thống, môi trường, tài nguyên và phạm vi quyền được phép.
- Cơ chế cấp phát và lưu trữ bí mật hoặc chứng thư an toàn.
- Thời hạn, điều kiện xoay vòng hoặc thu hồi.
- Nhật ký sử dụng và cơ chế phát hiện bất thường.
- Quy trình bàn giao khi chủ sở hữu thay đổi hoặc ứng dụng ngừng hoạt động.

Ưu tiên danh tính workload ngắn hạn và cơ chế liên kết danh tính khi nền tảng hỗ trợ, thay vì nhúng khóa dài hạn vào mã nguồn hoặc tệp cấu hình. Không nên dùng một tài khoản dịch vụ cho nhiều ứng dụng không liên quan vì sẽ khó xác định phạm vi ảnh hưởng và thu hồi an toàn.

Với khóa API và token, cần xác định ai tạo, nơi lưu, ai được đọc, quyền của khóa, thời hạn, cách xoay vòng và quy trình xử lý khi nghi ngờ bị lộ. Khi một dịch vụ kết thúc, cần thu hồi thông tin xác thực và kiểm tra các bản sao cấu hình có liên quan.

## 10. Phân tách nhiệm vụ và xung đột quyền

Phân tách nhiệm vụ (Segregation of Duties – SoD) giảm nguy cơ một cá nhân tự tạo, phê duyệt và thực hiện một giao dịch nhạy cảm mà không có kiểm tra độc lập. Ví dụ:

- Người tạo nhà cung cấp không đồng thời là người phê duyệt thanh toán cho nhà cung cấp đó.
- Người yêu cầu cấp quyền không tự phê duyệt quyền đặc quyền của mình.
- Người phát triển thay đổi không tự phê duyệt và phát hành thay đổi nhạy cảm trong trường hợp cần kiểm tra độc lập.
- Người quản trị hệ thống không có quyền sửa hoặc xóa toàn bộ bằng chứng nhật ký mà không có kiểm soát bổ sung.

### 10.1. Xác định ma trận xung đột

Tổ chức cần xác định các tổ hợp quyền có thể tạo xung đột theo quy trình nghiệp vụ. Một ma trận SoD có thể mô tả:

| Quyền A | Quyền B | Rủi ro xung đột | Cách xử lý |
|---|---|---|---|
| Tạo nhà cung cấp | Phê duyệt thanh toán | Tạo đối tượng giả và tự thanh toán | Tách người thực hiện và người phê duyệt |
| Phát triển mã | Phê duyệt phát hành sản xuất | Đưa thay đổi không được kiểm tra vào môi trường thật | Bắt buộc phê duyệt độc lập và pipeline kiểm soát |
| Cấp quyền | Tự phê duyệt yêu cầu cấp quyền | Tự mở rộng quyền | Yêu cầu chủ sở hữu tài nguyên hoặc quản lý phê duyệt |
| Quản trị dữ liệu | Xóa nhật ký truy cập | Che giấu hành động | Tách quyền, lưu log bất biến hoặc gửi log đến hệ thống độc lập |

### 10.2. Xử lý xung đột không thể loại bỏ

Ở tổ chức nhỏ, một số nhiệm vụ có thể phải do cùng một người thực hiện. Khi đó cần biện pháp bù đắp như phê duyệt cấp cao hơn, rà soát độc lập sau giao dịch, giới hạn giá trị, cảnh báo và lưu bằng chứng. Biện pháp bù đắp phải có người chịu trách nhiệm và được kiểm tra hiệu quả.

Không nên chỉ ghi “đã chấp nhận SoD” mà không mô tả xung đột, lý do, phạm vi, biện pháp bù đắp, thời hạn và người phê duyệt.

## 11. Rà soát và chứng nhận quyền truy cập

Access review hoặc access certification là quá trình chủ sở hữu và quản lý xác nhận quyền hiện tại vẫn cần thiết, đúng phạm vi và phù hợp với nhiệm vụ.

### 11.1. Phạm vi rà soát

Rà soát có thể bao gồm:

- Danh tính đang hoạt động và tài khoản không hoạt động.
- Quyền trên ứng dụng, cơ sở dữ liệu, kho dữ liệu và nền tảng đám mây.
- Nhóm, vai trò, quyền trực tiếp và quyền kế thừa.
- Tài khoản đặc quyền và tài khoản khẩn cấp.
- Tài khoản dịch vụ, workload identity và khóa API.
- Quyền của nhà thầu, đối tác và bên thứ ba.
- Xung đột SoD và ngoại lệ còn hiệu lực.

### 11.2. Tần suất theo rủi ro

Không phải mọi quyền đều cần rà soát cùng chu kỳ. Tần suất nên dựa trên mức nhạy cảm của dữ liệu, mức đặc quyền, khả năng gây ảnh hưởng, mức phơi bày và yêu cầu nội bộ hoặc pháp lý.

Ví dụ, tài khoản quản trị nền tảng trọng yếu có thể cần rà soát thường xuyên hơn quyền truy cập tài liệu nội bộ thông thường. Quyền của nhà thầu có thời hạn nên được rà soát khi hợp đồng hoặc phạm vi công việc thay đổi, ngoài chu kỳ định kỳ.

### 11.3. Quy trình rà soát

1. Xác định hệ thống, danh tính, quyền và kỳ rà soát.
2. Lấy dữ liệu quyền hiệu lực từ nguồn có thẩm quyền.
3. Làm giàu thông tin về người dùng, quản lý, chủ sở hữu tài nguyên và nhiệm vụ.
4. Phân công người rà soát có đủ hiểu biết và thẩm quyền.
5. Yêu cầu xác nhận từng quyền: giữ, sửa, thu hồi hoặc cần điều tra.
6. Theo dõi các mục không phản hồi và chuyển cấp khi quá hạn.
7. Thực hiện thay đổi quyền đã được phê duyệt.
8. Xác minh thay đổi thực tế trong hệ thống.
9. Lưu bằng chứng, lý do và người quyết định.
10. Phân tích xu hướng quyền thừa, quyền xung đột và ngoại lệ lặp lại.

Người rà soát cần thấy đủ thông tin để ra quyết định. Một danh sách tên tài khoản và nhóm quyền kỹ thuật thường không đủ; cần mô tả quyền cho phép làm gì, dữ liệu nào bị ảnh hưởng và lý do người đó cần quyền.

### 11.4. Chất lượng bằng chứng

Bằng chứng rà soát cần cho biết:

- Danh sách quyền được lấy từ hệ thống nào và thời điểm nào.
- Phạm vi rà soát có đầy đủ hệ thống và danh tính cần thiết không.
- Ai đã rà soát, vai trò và thẩm quyền của họ.
- Quyết định đối với từng quyền và lý do.
- Hành động thu hồi hoặc sửa đổi có được thực hiện không.
- Có mục nào quá hạn, không phản hồi hoặc cần chuyển cấp không.
- Bằng chứng được bảo vệ và lưu giữ theo quy định nào.

Việc người quản lý bấm “xác nhận tất cả” mà không xem xét từng quyền không chứng minh được chất lượng rà soát. Có thể dùng lấy mẫu hoặc kiểm tra độc lập để đánh giá độ tin cậy của quy trình.

## 12. Quản lý ngoại lệ và quyền truy cập tạm thời

Một số công việc cần quyền ngoài gói chuẩn, ví dụ hỗ trợ sự cố, dự án đặc biệt, chuyển đổi dữ liệu hoặc bảo trì nhà cung cấp. Ngoại lệ phải được quản lý như một quyết định rủi ro.

Một yêu cầu ngoại lệ cần ghi:

- Danh tính và đơn vị yêu cầu.
- Tài nguyên, quyền và phạm vi dữ liệu.
- Mục đích và lý do không thể dùng quyền chuẩn.
- Thời điểm bắt đầu và hết hạn.
- Người phê duyệt và chủ sở hữu tài nguyên.
- Biện pháp giám sát hoặc bù đắp.
- Điều kiện thu hồi và người xác nhận hoàn tất.
- Ngày rà soát và bằng chứng sử dụng.

Quyền tạm thời nên có thời hạn mặc định ngắn và tự động hết hiệu lực nếu nền tảng hỗ trợ. Gia hạn cần được đánh giá lại, không nên kéo dài chỉ bằng thao tác cập nhật ngày.

Với tài khoản khẩn cấp (break-glass), tổ chức cần kiểm soát việc lưu giữ thông tin xác thực, người có thể kích hoạt, cách ghi nhận lý do, cảnh báo sử dụng, rà soát sau sự kiện và xoay vòng bí mật. Tài khoản khẩn cấp phải được kiểm tra định kỳ để bảo đảm có thể sử dụng khi cần và không bị lạm dụng trong vận hành thường ngày.

## 13. Giám sát, phát hiện và ứng phó sự cố danh tính

Identity governance cần kết hợp quản trị vòng đời với giám sát hoạt động. Các sự kiện đáng chú ý gồm:

- Đăng nhập thất bại nhiều lần hoặc từ ngữ cảnh bất thường.
- Thay đổi MFA, phương thức khôi phục hoặc thiết bị xác thực.
- Tạo tài khoản, thêm vào nhóm đặc quyền hoặc thay đổi chính sách truy cập.
- Sử dụng quyền quản trị ngoài khung thời gian hoặc mục đích thông thường.
- Tài khoản không hoạt động đột ngột có hoạt động trở lại.
- Tài khoản dịch vụ truy cập tài nguyên mới hoặc khối lượng dữ liệu bất thường.
- Tạo khóa, token hoặc chứng thư không theo quy trình.
- Tài khoản của người đã nghỉ việc vẫn phát sinh truy cập.

Khi nghi ngờ danh tính bị chiếm đoạt, tổ chức cần có quy trình:

1. Xác minh tín hiệu và xác định tài khoản, hệ thống, quyền liên quan.
2. Ngăn truy cập tiếp theo bằng khóa tài khoản, thu hồi phiên/token hoặc cô lập thông tin xác thực.
3. Bảo toàn nhật ký và bằng chứng để điều tra.
4. Xác định tài nguyên, dữ liệu và giao dịch bị ảnh hưởng.
5. Đổi hoặc thu hồi bí mật, chứng thư và khóa có liên quan.
6. Khôi phục quyền hợp lệ sau khi xác minh danh tính và thiết bị.
7. Thông báo cho chủ sở hữu rủi ro và các chức năng cần thiết.
8. Rà soát nguyên nhân, quyền thừa và điểm yếu trong quy trình quản trị.

Khóa tài khoản không phải lúc nào cũng đủ. Token đang hoạt động, khóa API, phiên liên kết hoặc quyền ở hệ thống bên thứ ba có thể vẫn còn hiệu lực. Kế hoạch ứng phó phải bao phủ các dạng thông tin xác thực và tích hợp thực tế.

## 14. Tích hợp identity governance với các quy trình khác

Identity governance phụ thuộc vào dữ liệu và quy trình của nhiều lĩnh vực:

| Quy trình liên quan | Điểm tích hợp |
|---|---|
| Nhân sự | Sự kiện tuyển dụng, điều chuyển, nghỉ việc, nghỉ dài hạn và thay đổi quản lý |
| Quản lý nhà cung cấp | Hợp đồng, người bảo trợ, thời hạn dịch vụ, nhà thầu phụ và kết thúc quan hệ |
| Quản lý tài sản | Chủ sở hữu hệ thống, phân loại dữ liệu, mức trọng yếu và phạm vi truy cập |
| Quản lý thay đổi | Đánh giá quyền khi triển khai ứng dụng, API, nền tảng hoặc tích hợp mới |
| Quản lý rủi ro | Ghi nhận quyền thừa, SoD, tài khoản mồ côi và rủi ro còn lại |
| Quản lý sự cố | Khóa danh tính, thu hồi phiên, bảo toàn bằng chứng và điều tra |
| Quản lý dữ liệu cá nhân | Giới hạn người truy cập dữ liệu cá nhân và chứng minh quyền được cấp |
| Kiểm toán và tuân thủ | Bằng chứng cấp quyền, rà soát, phê duyệt, ngoại lệ và thu hồi |

Ví dụ, khi triển khai hệ thống nhân sự mới, dự án cần xác định ai được xem hồ sơ nhân viên, ai có thể sửa dữ liệu lương, ai phê duyệt thay đổi và cách thu hồi quyền khi nhân viên chuyển đơn vị. Quyết định này cần được liên kết với phân loại dữ liệu và yêu cầu bảo vệ thông tin cá nhân.

## 15. Hồ sơ và bằng chứng quản trị IAM

Một chương trình identity governance cần duy trì các hồ sơ có thể truy vết:

- Chính sách quản lý danh tính và kiểm soát truy cập.
- Danh mục hệ thống, chủ sở hữu tài nguyên và nguồn danh tính.
- Danh mục tài khoản con người, tài khoản đặc quyền và danh tính phi con người.
- Ma trận vai trò, quyền, nhóm và quy tắc SoD.
- Yêu cầu cấp quyền, phê duyệt và bằng chứng thực hiện.
- Hồ sơ JML và thời gian hoàn tất cấp/thu hồi quyền.
- Kết quả access review, quyết định và hành động khắc phục.
- Danh sách ngoại lệ, thời hạn, biện pháp bù đắp và phê duyệt.
- Nhật ký xác thực, thay đổi quyền và hoạt động đặc quyền.
- Kết quả kiểm tra tài khoản mồ côi, quyền không sử dụng và quyền xung đột.
- Hồ sơ sự cố danh tính và bằng chứng thu hồi thông tin xác thực.

Mỗi hồ sơ cần có chủ sở hữu, nguồn dữ liệu, thời điểm, phiên bản và quy tắc lưu giữ. Quyền truy cập vào hồ sơ cũng cần được giới hạn vì danh mục tài khoản đặc quyền, sơ đồ quyền và nhật ký xác thực có thể tiết lộ cấu trúc bảo mật của tổ chức.

## 16. Chỉ số theo dõi hiệu quả

Chỉ số nên phản ánh chất lượng và kết quả quản trị, không chỉ số lượng tài khoản được tạo.

| Chỉ số | Cách diễn giải |
|---|---|
| Thời gian cấp quyền chuẩn | Thời gian từ yêu cầu hợp lệ đến khi quyền được cấp và xác minh |
| Thời gian thu hồi sau nghỉ việc | Khoảng thời gian từ thời điểm hiệu lực đến khi quyền được thu hồi trên các hệ thống thuộc phạm vi |
| Tỷ lệ tài khoản có chủ sở hữu | Mức độ xác định được người chịu trách nhiệm cho tài khoản |
| Tỷ lệ tài khoản đặc quyền được rà soát | Mức bao phủ của kiểm soát rà soát quyền cao |
| Tỷ lệ access review hoàn tất đúng hạn | Mức tuân thủ chu kỳ và khả năng thực hiện của chủ sở hữu |
| Số quyền thừa bị phát hiện | Dấu hiệu chất lượng cấp quyền và thay đổi vai trò |
| Số tài khoản mồ côi | Tài khoản không còn chủ sở hữu hoặc không liên kết với quan hệ hợp lệ |
| Số ngoại lệ quá hạn | Quyền tạm thời hoặc ngoại lệ chưa được thu hồi/rà soát |
| Tỷ lệ xung đột SoD chưa xử lý | Mức rủi ro do quyền kết hợp không phù hợp |
| Số sự cố liên quan danh tính | Xu hướng chiếm đoạt, lạm dụng hoặc lỗi quy trình |
| Tỷ lệ danh tính phi con người có bí mật được quản lý | Mức bao phủ của kiểm soát khóa, token và chứng thư |

Khi tính chỉ số, cần thống nhất mẫu số, phạm vi hệ thống và khoảng thời gian. Ví dụ, tỷ lệ thu hồi đúng hạn phải xác định “đúng hạn” theo chính sách và tính cả ứng dụng ngoài hệ thống danh tính trung tâm nếu chúng nằm trong phạm vi.

## 17. Ví dụ thực hành: Nhân viên chuyển từ bán hàng sang tài chính

Một nhân viên chuyển từ bộ phận bán hàng sang bộ phận tài chính. Ở vai trò cũ, người này có quyền xem khách hàng tiềm năng, cập nhật cơ hội bán hàng và xuất báo cáo doanh số. Vai trò mới cần xem hóa đơn, đối chiếu giao dịch và truy cập báo cáo thanh toán. Một số quyền cũ không còn cần thiết; một số quyền mới liên quan dữ liệu tài chính nhạy cảm.

### 17.1. Xác định thay đổi

Sự kiện điều chuyển được ghi trong hệ thống nhân sự, có ngày hiệu lực và quản lý mới. Quản lý mới xác nhận nhiệm vụ; chủ sở hữu hệ thống CRM và hệ thống tài chính xác định quyền phù hợp.

### 17.2. Đánh giá quyền cũ và quyền mới

| Quyền | Xử lý | Lý do |
|---|---|---|
| Xem khách hàng tiềm năng | Thu hồi hoặc giới hạn | Không còn thuộc nhiệm vụ mới |
| Cập nhật cơ hội bán hàng | Thu hồi | Không còn trách nhiệm trong quy trình bán hàng |
| Xuất báo cáo doanh số | Đánh giá và thu hồi nếu không cần | Tránh duy trì quyền dữ liệu ngoài phạm vi |
| Xem hóa đơn | Cấp sau phê duyệt | Phục vụ nhiệm vụ tài chính |
| Đối chiếu giao dịch | Cấp theo vai trò | Cần cho nhiệm vụ mới |
| Phê duyệt thanh toán | Không tự động cấp | Cần xem xét SoD và thẩm quyền riêng |

### 17.3. Kiểm tra phân tách nhiệm vụ

Nếu nhân viên vừa tạo giao dịch thanh toán vừa phê duyệt chính giao dịch đó, có thể phát sinh xung đột. Chủ sở hữu quy trình cần xác định quyền nào được cấp và có cần kiểm soát bù đắp hay không.

### 17.4. Bằng chứng và xác minh

Hồ sơ cần lưu sự kiện điều chuyển, người xác nhận nhiệm vụ, yêu cầu cấp quyền, phê duyệt của chủ sở hữu tài nguyên, kết quả thu hồi quyền cũ và kết quả xác minh quyền mới. Sau khi thay đổi, nhóm IAM kiểm tra quyền hiệu lực trên cả CRM và hệ thống tài chính.

Ví dụ cho thấy quy trình Mover phải xử lý cả thêm quyền và gỡ quyền. Nếu chỉ cấp quyền mới, nhân viên có thể giữ quyền tích lũy từ vai trò cũ và tạo ra rủi ro không cần thiết.

## 18. Những sai lầm thường gặp

- **Chỉ quản lý tài khoản nhân viên:** Bỏ sót nhà thầu, khách hàng, tài khoản dịch vụ, workload và thiết bị.
- **Cấp quyền theo yêu cầu chung chung:** Không có mục đích, tài nguyên, thời hạn hoặc chủ sở hữu phê duyệt.
- **Chỉ thêm quyền khi đổi vai trò:** Không thu hồi quyền cũ, dẫn đến tích lũy quyền.
- **Dùng tài khoản dùng chung:** Khó quy trách nhiệm và điều tra hành động.
- **Để quyền đặc quyền thường trực:** Tăng thời gian phơi nhiễm và khả năng lạm dụng.
- **Không rà soát quyền hiệu lực:** Chỉ kiểm tra nhóm vai trò mà bỏ qua quyền trực tiếp, quyền kế thừa và quyền ở hệ thống độc lập.
- **Rà soát hình thức:** Người phê duyệt xác nhận hàng loạt mà không hiểu quyền cho phép làm gì.
- **Không quản lý ngoại lệ:** Quyền tạm thời tồn tại vô thời hạn hoặc thiếu biện pháp bù đắp.
- **Không tích hợp với HR và nhà cung cấp:** Sự kiện nghỉ việc hoặc kết thúc hợp đồng không kích hoạt thu hồi đầy đủ.
- **Chỉ thu hồi tài khoản trung tâm:** Token, khóa API, phiên liên kết và quyền ở bên thứ ba vẫn còn hoạt động.
- **Không có chủ sở hữu tài khoản dịch vụ:** Không ai chịu trách nhiệm khi ứng dụng đổi chủ hoặc ngừng hoạt động.
- **Lưu bằng chứng không đầy đủ:** Không thể xác định ai đã phê duyệt, quyền nào được thay đổi và khi nào thay đổi có hiệu lực.

## 19. Tự kiểm tra

Khi thiết kế hoặc rà soát chương trình identity governance, hãy tự hỏi:

1. Phạm vi đã bao gồm danh tính con người, phi con người, nhà thầu và bên thứ ba chưa?
2. Mỗi danh tính có nguồn xác minh và chủ sở hữu chịu trách nhiệm không?
3. Việc tạo, thay đổi và thu hồi quyền có gắn với sự kiện nguồn hợp lệ không?
4. Quyền được cấp theo nhiệm vụ, phạm vi dữ liệu và thời hạn cụ thể chưa?
5. Tài khoản đặc quyền có phê duyệt, giám sát và rà soát tăng cường không?
6. Danh tính phi con người có chủ sở hữu, quyền tối thiểu và cơ chế quản lý bí mật không?
7. Các xung đột SoD đã được xác định và có biện pháp xử lý không?
8. Access review có dữ liệu đủ rõ để người rà soát quyết định không?
9. Ngoại lệ có thời hạn, biện pháp bù đắp và người phê duyệt đúng thẩm quyền không?
10. Bằng chứng có thể truy vết từ yêu cầu đến phê duyệt, thực hiện và xác minh không?

**Bài tập áp dụng:** Một nhà thầu được thuê hỗ trợ vận hành nền tảng đám mây trong ba tháng. Nhà thầu cần truy cập môi trường sản xuất để xử lý sự cố, xem nhật ký và thực hiện một số thao tác quản trị. Hãy thiết kế quy trình cấp danh tính và quyền cho nhà thầu: xác minh danh tính, người bảo trợ, phạm vi quyền, MFA, JIT/JEA, giám sát phiên, thời hạn, access review và thu hồi khi hợp đồng kết thúc. Xác định vai trò phê duyệt, các xung đột SoD có thể phát sinh và bằng chứng cần lưu. Nêu cách xử lý nếu nhà thầu cần quyền khẩn cấp ngoài phạm vi đã phê duyệt.

Identity governance có hiệu quả khi mọi danh tính và quyền truy cập đều có mục đích, chủ sở hữu, thời hạn và bằng chứng. Khi vòng đời danh tính được kết nối với nghiệp vụ, nhân sự, nhà cung cấp, an toàn thông tin và kiểm toán, tổ chức có thể giảm quyền thừa, phát hiện lạm dụng sớm và chứng minh rằng quyền truy cập được quản lý phù hợp với rủi ro.
