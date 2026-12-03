# Chính sách kiểm soát truy cập (Access Control Policy)

Kiểm soát truy cập quy định ai hoặc thành phần nào được phép sử dụng tài sản thông tin, thực hiện hành động gì và trong điều kiện nào. Một tài khoản đã đăng nhập thành công không có nghĩa là tài khoản đó được phép xem mọi dữ liệu hoặc thay đổi mọi cấu hình. Tổ chức cần xác minh danh tính, quyết định quyền phù hợp với nhiệm vụ, giới hạn phạm vi sử dụng và lưu bằng chứng để có thể truy vết.

**Chính sách kiểm soát truy cập (Access Control Policy)** đặt ra các nguyên tắc, yêu cầu và trách nhiệm chung để quản lý quyền truy cập vào hệ thống, ứng dụng, mạng, dữ liệu, thiết bị và dịch vụ. Chính sách giúp bảo vệ bí mật, toàn vẹn và sẵn sàng của thông tin; hạn chế truy cập trái phép, sai mục đích hoặc vượt quyền; đồng thời hỗ trợ quản trị rủi ro, tuân thủ và kiểm toán.

Trong module **SECURITY_GOVERNANCE_RISK**, chính sách này là một ví dụ về cách chuyển khẩu vị rủi ro và yêu cầu bảo vệ tài sản thành quy tắc có thể thực hiện. Chính sách cần gắn với chủ sở hữu tài sản, người phê duyệt, đơn vị vận hành, chức năng giám sát và bằng chứng chứng minh quyền đã được cấp, sử dụng, rà soát và thu hồi đúng quy định.

## 1. Mục đích và phạm vi của chính sách

Mục đích của chính sách kiểm soát truy cập là bảo đảm quyền được cấp có căn cứ, đúng người, đúng tài sản, đúng phạm vi và trong khoảng thời gian cần thiết. Chính sách cũng quy định cách xác thực, quản lý quyền đặc quyền, rà soát quyền định kỳ, xử lý truy cập khẩn cấp và thu hồi quyền khi nhu cầu kết thúc.

Chính sách áp dụng cho:

- Nhân viên, quản lý, thực tập sinh, cộng tác viên và các cá nhân khác được tổ chức cấp quyền.
- Nhà thầu, nhà cung cấp, đối tác và người dùng bên ngoài có quyền truy cập vào tài sản hoặc dịch vụ của tổ chức.
- Tài khoản con người, tài khoản đặc quyền, tài khoản dịch vụ, danh tính máy, API, thiết bị và các danh tính phi con người khác.
- Hệ thống tại chỗ, dịch vụ đám mây, ứng dụng, cơ sở dữ liệu, mạng, thiết bị đầu cuối, môi trường phát triển và môi trường sản xuất.
- Dữ liệu ở trạng thái lưu trữ, truyền tải hoặc đang được xử lý, bao gồm bản sao, bản xuất và phương tiện lưu trữ di động.

Phạm vi cần bao gồm cả truy cập vật lý khi quyền vào phòng máy, khu vực lưu trữ hoặc địa điểm hạn chế có thể ảnh hưởng đến an toàn thông tin. Những yêu cầu chuyên biệt của hệ thống hoặc ngành có thể được quy định trong tiêu chuẩn và quy trình bổ sung, nhưng phải đáp ứng mức bảo vệ tối thiểu của chính sách này.

Chính sách áp dụng cho mọi môi trường được tổ chức quản lý hoặc có trách nhiệm bảo vệ theo hợp đồng. Với dịch vụ do bên thứ ba vận hành, tổ chức cần xác định rõ trách nhiệm của nhà cung cấp, quyền kiểm tra, cách phê duyệt truy cập hỗ trợ và bằng chứng có thể nhận được.

## 2. Các nguyên tắc kiểm soát truy cập

Thiết kế và vận hành kiểm soát truy cập cần dựa trên những nguyên tắc nhất quán.

### Danh tính có thể xác minh và trách nhiệm cá nhân

Mỗi người dùng phải được gắn với một danh tính riêng có thể xác minh. Không dùng chung tài khoản cá nhân giữa nhiều người vì việc dùng chung làm suy giảm khả năng quy trách nhiệm và điều tra. Khi hệ thống buộc phải có tài khoản dùng chung hoặc tài khoản kỹ thuật không gắn trực tiếp với một người, cần có biện pháp kiểm soát bổ sung như quản lý mật khẩu trong kho an toàn, cấp quyền sử dụng có phê duyệt, ghi nhận người nhận quyền và giám sát phiên làm việc.

Danh tính của máy, ứng dụng và dịch vụ cũng cần được quản lý như một tài sản. Tài khoản phi con người phải có chủ sở hữu, mục đích, phạm vi quyền, thông tin xác thực được bảo vệ và thời hạn rà soát. Không để thông tin xác thực của tài khoản dịch vụ được nhúng công khai trong mã nguồn hoặc tài liệu dùng chung.

### Quyền tối thiểu và nhu cầu công việc

Người dùng chỉ được cấp những quyền cần thiết để thực hiện nhiệm vụ đã được phê duyệt. Quyền không sử dụng, quyền rộng hơn nhu cầu hoặc quyền tồn tại sau khi nhiệm vụ kết thúc phải được thu hồi. Quyền truy cập cần giới hạn theo tài sản, chức năng, dữ liệu, môi trường và thời gian khi có thể.

### Mặc định từ chối

Truy cập phải bị từ chối nếu không có quyền được cấp rõ ràng. Tài nguyên mới, vai trò mới hoặc kết nối mới không được tự động mở quyền chỉ vì đã kết nối được với mạng nội bộ. Mọi quyền cần có căn cứ và phải đi qua cơ chế phê duyệt phù hợp.

### Phân tách nhiệm vụ

Các nhiệm vụ nhạy cảm cần được chia cho những vai trò phù hợp để giảm nguy cơ sai sót, gian lận hoặc lạm dụng quyền. Ví dụ, người yêu cầu thay đổi thông tin nhận lương không nên là người duy nhất phê duyệt và thực hiện thay đổi đó. Người quản trị hệ thống không nên tự phê duyệt mọi quyền đặc quyền của chính mình.

### Quyền hạn có giới hạn và có thời hạn

Quyền cần gắn với vai trò hoặc mục đích, có ngày bắt đầu và ngày kết thúc khi phù hợp. Quyền tạm thời, quyền của nhà thầu và quyền phục vụ sự cố cần tự động hết hiệu lực hoặc được thu hồi theo thời hạn đã phê duyệt. Việc gia hạn cần được xem xét lại dựa trên nhu cầu hiện tại.

### Xác thực phù hợp với rủi ro

Mức độ xác thực cần tương xứng với độ nhạy cảm của tài sản và tác động nếu tài khoản bị chiếm. Tài khoản đặc quyền, truy cập từ xa và truy cập vào dữ liệu nhạy cảm cần biện pháp xác thực mạnh. Xác thực đa yếu tố (MFA) nên được áp dụng cho các trường hợp có rủi ro cao và theo yêu cầu nội bộ hoặc pháp lý hiện hành.

### Có thể giám sát và truy vết

Các hoạt động truy cập quan trọng cần được ghi nhận đủ để xác định danh tính, thời điểm, tài nguyên, hành động và kết quả. Nhật ký cần được bảo vệ khỏi sửa đổi hoặc xóa trái phép và chỉ được truy cập bởi vai trò có thẩm quyền.

## 3. Phân biệt nhận dạng, xác thực và phân quyền

Ba khái niệm này liên quan nhưng giải quyết các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Nhận dạng (identification) | Chủ thể khai báo mình là ai? | Nhân viên nhập tên đăng nhập hoặc hệ thống gửi mã định danh dịch vụ |
| Xác thực (authentication) | Làm sao xác minh chủ thể đúng là danh tính đã khai báo? | Mật khẩu kết hợp yếu tố thứ hai, khóa bảo mật hoặc chứng thư số |
| Phân quyền (authorization) | Chủ thể đã xác thực được phép làm gì? | Nhân viên xem hồ sơ thuộc nhóm phụ trách nhưng không được sửa bảng lương |

Một cơ chế kiểm soát truy cập đầy đủ cần kết hợp cả ba bước. Xác thực thành công chỉ xác minh danh tính; hệ thống vẫn phải kiểm tra quyền trước khi cho phép đọc, sửa, tải xuống, phê duyệt hoặc thực hiện hành động khác.

Quyền có thể được quyết định theo nhiều thuộc tính, chẳng hạn vai trò công việc, đơn vị, loại dữ liệu, thiết bị, vị trí, thời gian, trạng thái rủi ro và mục đích truy cập. Các quyết định theo ngữ cảnh cần có quy tắc rõ ràng, có thể kiểm thử và được giám sát để tránh tạo ra quyền không nhất quán.

## 4. Vai trò và trách nhiệm

Kiểm soát truy cập cần có sự tham gia của nhiều vai trò. Mỗi tổ chức có thể điều chỉnh tên chức danh, nhưng trách nhiệm phải được xác định rõ.

| Vai trò | Trách nhiệm chính |
|---|---|
| Cơ quan quản trị hoặc lãnh đạo cấp cao | Phê duyệt chính sách, khẩu vị rủi ro và các ngoại lệ vượt thẩm quyền điều hành |
| Chủ sở hữu dữ liệu hoặc tài sản | Phân loại tài sản, xác định quyền phù hợp, phê duyệt truy cập theo thẩm quyền và rà soát quyền |
| Quản lý trực tiếp | Xác nhận nhu cầu công việc, thay đổi nhiệm vụ và việc chấm dứt quyền của nhân sự thuộc phạm vi quản lý |
| Bộ phận nhân sự hoặc quản lý nhà cung cấp | Cung cấp thông tin tuyển dụng, điều chuyển, nghỉ việc và kết thúc hợp đồng kịp thời |
| Bộ phận quản lý danh tính và truy cập (IAM) | Vận hành quy trình cấp, thay đổi, thu hồi quyền; duy trì danh tính và hồ sơ phê duyệt |
| Quản trị viên hệ thống | Triển khai quyền đã được phê duyệt, bảo vệ tài khoản quản trị và lưu bằng chứng vận hành |
| Bộ phận an toàn thông tin | Xây dựng tiêu chuẩn, tư vấn, giám sát, đánh giá rủi ro và theo dõi ngoại lệ |
| Người dùng | Bảo vệ thông tin xác thực, sử dụng quyền đúng mục đích và báo cáo dấu hiệu bất thường |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và hiệu quả vận hành của kiểm soát truy cập |

Người phê duyệt quyền cần có thẩm quyền đối với dữ liệu hoặc hệ thống liên quan. Quản lý trực tiếp có thể xác nhận nhu cầu công việc, nhưng quyền truy cập dữ liệu nhạy cảm hoặc quyền quản trị cần được chủ sở hữu tài sản hoặc người được ủy quyền phê duyệt. Người thực hiện cấp quyền cần dựa trên phê duyệt đã lưu, không tự quyết định mở rộng phạm vi.

Trong tổ chức nhỏ, một cá nhân có thể đảm nhiệm nhiều vai trò. Khi không thể phân tách đầy đủ, cần có kiểm soát bù trừ như phê duyệt kép, nhật ký tập trung, hậu kiểm độc lập hoặc rà soát định kỳ bởi người không trực tiếp cấp quyền.

## 5. Quản lý vòng đời quyền truy cập

Quyền truy cập cần được quản lý xuyên suốt vòng đời của một danh tính, từ khi phát sinh nhu cầu đến khi nhu cầu kết thúc. Quy trình phổ biến thường được mô tả bằng ba giai đoạn: người mới (joiner), thay đổi vai trò (mover) và rời tổ chức (leaver).

### Cấp quyền ban đầu

Yêu cầu cấp quyền cần ghi nhận tối thiểu:

- Danh tính người dùng hoặc danh tính dịch vụ.
- Hệ thống, dữ liệu hoặc tài sản cần truy cập.
- Vai trò, nhóm quyền hoặc hành động được yêu cầu.
- Mục đích công việc và lý do cần quyền.
- Thời hạn, nếu là quyền tạm thời hoặc quyền của bên thứ ba.
- Người quản lý xác nhận nhu cầu và chủ sở hữu tài sản phê duyệt.

Trước khi cấp quyền, cần xác minh danh tính và trạng thái làm việc hoặc hợp đồng. Quyền được cấp theo vai trò chuẩn khi có thể; quyền bổ sung cần có lý do cụ thể. Với tài sản nhạy cảm, cần phê duyệt bổ sung hoặc xác nhận đã đáp ứng yêu cầu đào tạo, cam kết bảo mật và điều kiện truy cập.

### Thay đổi quyền khi thay đổi công việc

Khi nhân sự chuyển đơn vị, đổi vị trí, thay đổi nhiệm vụ hoặc kết thúc một dự án, quyền cũ cần được đánh giá. Không nên chỉ cộng quyền mới vào quyền hiện có vì cách làm này dễ tạo ra tích lũy quyền (privilege creep). Quy trình mover cần xác định quyền nào được giữ, quyền nào cần thay đổi và quyền nào phải thu hồi.

### Thu hồi khi chấm dứt nhu cầu

Khi nhân sự nghỉ việc, hợp đồng kết thúc hoặc nhu cầu truy cập chấm dứt, quyền cần được thu hồi kịp thời theo mức độ rủi ro và yêu cầu pháp lý. Việc thu hồi có thể bao gồm vô hiệu hóa tài khoản, thu hồi phiên đăng nhập, chứng thư, token, khóa API, quyền VPN, thẻ ra vào và quyền truy cập do nhà cung cấp quản lý.

Với trường hợp chấm dứt quan hệ có rủi ro cao, thời điểm vô hiệu hóa cần được phối hợp giữa nhân sự, quản lý, IAM và an toàn thông tin để hạn chế cửa sổ truy cập không phù hợp. Cần có bằng chứng xác nhận các hệ thống trọng yếu đã nhận thông tin và quyền đã được thu hồi.

```mermaid
flowchart TD
    A[Phát sinh nhu cầu truy cập] --> B[Xác minh danh tính và mục đích]
    B --> C[Quản lý xác nhận nhu cầu]
    C --> D[Chủ sở hữu tài sản phê duyệt]
    D --> E[Cấp quyền theo phạm vi và thời hạn]
    E --> F[Giám sát và rà soát định kỳ]
    F --> G{Còn nhu cầu truy cập?}
    G -->|Có| H{Vai trò hoặc phạm vi thay đổi?}
    H -->|Có| I[Đánh giá lại và điều chỉnh quyền]
    I --> F
    H -->|Không| F
    G -->|Không| J[Thu hồi quyền và xác nhận]
    J --> K[Lưu bằng chứng]
```

## 6. Mô hình phân quyền và thiết kế quyền

Tổ chức cần chọn mô hình phân quyền phù hợp với tính chất hệ thống, dữ liệu và hoạt động. Các mô hình có thể được kết hợp.

### Phân quyền theo vai trò (RBAC)

Role-Based Access Control gán quyền cho vai trò công việc, sau đó gán người dùng vào vai trò phù hợp. Ví dụ, vai trò “nhân viên kế toán” có thể xem chứng từ và lập đề nghị thanh toán; vai trò “người phê duyệt thanh toán” có quyền phê duyệt trong hạn mức được giao.

RBAC giúp quản lý nhất quán khi tổ chức có nhiều người dùng và chức năng tương tự. Tuy nhiên, vai trò cần được thiết kế và rà soát để tránh quá rộng, chồng chéo hoặc tích lũy quyền. Cần có chủ sở hữu vai trò, tiêu chí thành viên và quy trình thay đổi.

### Phân quyền theo thuộc tính (ABAC)

Attribute-Based Access Control quyết định quyền dựa trên thuộc tính của chủ thể, tài nguyên, hành động và ngữ cảnh. Ví dụ, nhân viên chỉ được xem hồ sơ khách hàng thuộc khu vực phụ trách, trong giờ làm việc và từ thiết bị đáp ứng yêu cầu bảo mật.

ABAC hữu ích khi quyền phụ thuộc vào nhiều yếu tố thay đổi. Tuy nhiên, quy tắc cần dễ hiểu, có thể kiểm thử và có người chịu trách nhiệm. Quy tắc phức tạp hoặc dữ liệu thuộc tính sai có thể dẫn đến cấp quyền nhầm hoặc từ chối truy cập hợp lệ.

### Danh sách kiểm soát truy cập và quyền theo tài nguyên

Access Control List (ACL) gắn danh sách chủ thể và quyền với từng tài nguyên. Cách này phù hợp với một số hệ thống tệp, thiết bị mạng hoặc đối tượng dữ liệu. Khi số lượng tài nguyên tăng, cần quản lý tập trung và rà soát để tránh quyền tồn tại lâu hoặc khó truy vết.

### Nguyên tắc thiết kế chung

Khi thiết kế quyền, cần:

- Dùng vai trò chuẩn và nhóm quyền có chủ sở hữu.
- Tránh cấp quyền trực tiếp tùy tiện cho từng tài khoản nếu có thể quản lý qua nhóm hoặc vai trò.
- Giới hạn quyền đọc, sửa, xóa, xuất, chia sẻ, phê duyệt và quản trị theo nhu cầu.
- Phân tách quyền phát triển, kiểm thử và sản xuất.
- Kiểm tra xung đột nhiệm vụ và quyền kết hợp có thể tạo ra rủi ro.
- Kiểm thử trường hợp được phép và bị từ chối trước khi triển khai thay đổi lớn.
- Ghi lại lý do và phê duyệt cho quyền ngoại lệ.

## 7. Xác thực và bảo vệ thông tin xác thực

Xác thực là lớp xác minh danh tính trước khi hệ thống áp dụng quyết định phân quyền. Chính sách cần quy định yêu cầu đối với mật khẩu, MFA, thiết bị xác thực, chứng thư và các thông tin xác thực khác.

### Xác thực đa yếu tố

MFA sử dụng từ hai yếu tố thuộc các nhóm khác nhau, chẳng hạn thứ người dùng biết, thứ người dùng sở hữu hoặc đặc điểm sinh trắc học. MFA giúp giảm nguy cơ tài khoản bị chiếm chỉ từ mật khẩu bị lộ. Với quyền quản trị, truy cập từ xa và dữ liệu nhạy cảm, tổ chức nên yêu cầu phương thức MFA mạnh và chống lừa đảo khi có thể.

Không phải mọi phương thức MFA có mức bảo vệ như nhau. Mã dùng một lần qua SMS có thể chịu một số hình thức tấn công chiếm đoạt số điện thoại hoặc lừa đảo; ứng dụng xác thực, khóa bảo mật hoặc cơ chế xác thực dựa trên chứng thư có thể phù hợp hơn tùy bối cảnh. Tổ chức cần xác định phương thức được chấp nhận trong tiêu chuẩn xác thực.

### Quản lý mật khẩu và bí mật

Thông tin xác thực phải được bảo vệ khỏi tiết lộ, chia sẻ và lưu trữ không an toàn. Người dùng không được ghi mật khẩu vào tài liệu công khai, gửi qua kênh không được phê duyệt hoặc dùng lại mật khẩu tổ chức trên dịch vụ cá nhân. Hệ thống cần hỗ trợ lưu trữ và xác minh thông tin xác thực theo cơ chế an toàn, giới hạn thử đăng nhập và phát hiện hành vi bất thường.

Khóa API, token, chứng thư và bí mật của ứng dụng cũng phải được quản lý, luân chuyển hoặc thu hồi theo rủi ro và thời hạn. Khi có dấu hiệu lộ bí mật, cần vô hiệu hóa hoặc thay thế nhanh chóng, xác định phạm vi sử dụng và điều tra các hoạt động liên quan.

### Truy cập từ xa và thiết bị

Truy cập từ xa cần được xác thực mạnh, mã hóa kênh truyền và kiểm tra điều kiện thiết bị phù hợp với độ nhạy cảm của tài sản. Tổ chức có thể yêu cầu thiết bị được quản lý, cập nhật, bật bảo vệ đầu cuối và đáp ứng cấu hình an toàn. Thiết bị không đáp ứng điều kiện có thể bị hạn chế hoặc từ chối truy cập vào tài nguyên nhạy cảm.

Quyết định truy cập có thể xem xét danh tính, tình trạng thiết bị, vị trí, thời gian và dấu hiệu rủi ro. Đây là cách áp dụng nguyên tắc xác minh liên tục theo ngữ cảnh; việc truy cập từ mạng nội bộ tự nó không được xem là bằng chứng đủ về độ tin cậy.

## 8. Quản lý quyền đặc quyền và tài khoản dịch vụ

Quyền đặc quyền cho phép thực hiện các hành động có ảnh hưởng lớn như quản trị hệ thống, thay đổi cấu hình, tạo tài khoản, truy cập dữ liệu nhạy cảm hoặc vô hiệu hóa kiểm soát. Việc sử dụng quyền này cần được kiểm soát chặt chẽ.

Yêu cầu đối với tài khoản đặc quyền:

- Có danh tính cá nhân riêng và chủ sở hữu được chỉ định.
- Tách tài khoản quản trị khỏi tài khoản dùng cho công việc thông thường khi phù hợp.
- Chỉ cấp quyền cần thiết, đúng phạm vi và có thời hạn.
- Sử dụng MFA và cơ chế quản lý truy cập đặc quyền phù hợp với rủi ro.
- Lưu nhật ký hoạt động, ghi nhận phiên hoặc lệnh quan trọng khi hệ thống hỗ trợ.
- Rà soát quyền thường xuyên hơn so với tài khoản thông thường nếu mức rủi ro cao.
- Thu hồi quyền khi kết thúc nhiệm vụ hoặc khi có dấu hiệu bị xâm phạm.

Truy cập khẩn cấp (break-glass access) có thể cần thiết khi hệ thống gặp sự cố và quy trình thông thường không khả dụng. Tài khoản khẩn cấp cần được bảo vệ, kiểm soát việc lấy thông tin xác thực, ghi nhận người sử dụng, giới hạn thời gian và thực hiện hậu kiểm ngay sau khi sử dụng. Mọi lần sử dụng phải có lý do và bằng chứng.

Tài khoản dịch vụ và danh tính máy cần được quản lý tương tự tài khoản con người về chủ sở hữu, mục đích, quyền tối thiểu và rà soát. Không dùng tài khoản quản trị cá nhân làm danh tính dịch vụ. Bí mật của tài khoản dịch vụ nên được lưu trong kho bí mật được kiểm soát, có cơ chế luân chuyển và giám sát truy cập.

## 9. Truy cập của nhà cung cấp và bên thứ ba

Quyền truy cập của nhà cung cấp có thể tạo ra rủi ro cho dữ liệu và hệ thống của tổ chức, đặc biệt khi nhà cung cấp cần quyền hỗ trợ từ xa hoặc quyền quản trị. Trước khi cấp quyền, tổ chức cần xác định nhu cầu, phạm vi, thời hạn, người bảo trợ nội bộ và nghĩa vụ bảo mật theo hợp đồng.

Các yêu cầu tối thiểu gồm:

- Nhà cung cấp phải xác định danh tính từng cá nhân truy cập; tránh tài khoản dùng chung không thể truy vết.
- Quyền chỉ áp dụng cho hệ thống và thời gian phục vụ hợp đồng hoặc yêu cầu hỗ trợ.
- Chủ sở hữu tài sản hoặc người được ủy quyền phê duyệt.
- Truy cập từ xa sử dụng kênh bảo mật, MFA và thiết bị đáp ứng yêu cầu.
- Hoạt động nhạy cảm được giám sát và lưu nhật ký.
- Quyền được thu hồi khi kết thúc công việc, hợp đồng hoặc khi không còn nhu cầu.
- Hợp đồng quy định trách nhiệm, thông báo sự cố, bảo vệ dữ liệu và quyền kiểm tra phù hợp.

Đối với nhà cung cấp có quyền truy cập rộng hoặc xử lý dữ liệu nhạy cảm, cần đánh giá rủi ro trước khi kết nối, xác định biện pháp bù trừ và theo dõi việc tuân thủ trong suốt thời gian hợp tác. Tổ chức vẫn chịu trách nhiệm quản lý rủi ro đối với tài sản và dữ liệu thuộc phạm vi của mình.

## 10. Rà soát quyền và giám sát hoạt động truy cập

Quyền phù hợp tại thời điểm cấp có thể trở nên không phù hợp khi nhiệm vụ, hệ thống hoặc rủi ro thay đổi. Chủ sở hữu tài sản cần rà soát quyền định kỳ theo mức độ nhạy cảm và rủi ro. Quyền đặc quyền, quyền truy cập dữ liệu nhạy cảm và quyền của bên thứ ba thường cần được xem xét thường xuyên hơn.

Một đợt rà soát cần xác minh:

- Danh tính còn hoạt động và đúng chủ thể không?
- Người dùng còn nhu cầu công việc không?
- Quyền có vượt quá nhiệm vụ hoặc chồng chéo với nhiệm vụ khác không?
- Quyền đặc quyền, quyền tạm thời và quyền của nhà cung cấp có còn cần thiết không?
- Có tài khoản không sử dụng, tài khoản dùng chung hoặc tài khoản không có chủ sở hữu không?
- Những thay đổi và ngoại lệ đã được phê duyệt, ghi nhận và giới hạn thời gian chưa?

Kết quả rà soát cần ghi nhận người thực hiện, phạm vi, thời điểm, quyết định giữ/điều chỉnh/thu hồi và bằng chứng hoàn tất. Việc không phản hồi không nên mặc nhiên được coi là phê duyệt tiếp tục quyền đối với tài sản có rủi ro cao; quy trình cần có cơ chế nhắc, leo thang và xử lý quyền chưa được xác nhận.

### Nhật ký và giám sát

Hệ thống cần ghi nhận các sự kiện phù hợp, bao gồm đăng nhập thành công và thất bại, thay đổi quyền, sử dụng tài khoản đặc quyền, truy cập dữ liệu nhạy cảm, thay đổi cấu hình xác thực và hoạt động bất thường. Nhật ký cần có dấu thời gian đáng tin cậy, định danh chủ thể, nguồn sự kiện và thông tin hành động đủ để điều tra.

Nhật ký phải được bảo vệ khỏi sửa đổi hoặc xóa trái phép, giới hạn người truy cập và lưu giữ theo yêu cầu pháp lý, hợp đồng, mục đích điều tra và chính sách lưu trữ của tổ chức. Không nên đặt một thời hạn lưu chung mà không xét đến loại dữ liệu và nghĩa vụ áp dụng.

Các cảnh báo cần có người hoặc nhóm tiếp nhận, mức độ ưu tiên, thời hạn xử lý và quy trình leo thang. Dấu hiệu như đăng nhập bất thường, truy cập hàng loạt, sử dụng tài khoản đặc quyền ngoài khung thời gian, nhiều lần thất bại hoặc thay đổi quyền trái quy trình cần được điều tra theo mức rủi ro.

## 11. Ngoại lệ và truy cập khẩn cấp

Một số tình huống vận hành có thể không đáp ứng đầy đủ yêu cầu tiêu chuẩn. Ngoại lệ cần được xử lý theo quy trình chính thức và không trở thành cách cấp quyền thường xuyên ngoài kiểm soát.

Yêu cầu ngoại lệ cần nêu:

1. Hệ thống, dữ liệu, danh tính và quyền được đề nghị ngoại lệ.
2. Nhu cầu công việc và lý do không thể đáp ứng chính sách.
3. Kịch bản rủi ro và tác động có thể xảy ra.
4. Biện pháp bù trừ để giảm khả năng hoặc tác động.
5. Chủ sở hữu rủi ro, người đề xuất và người phê duyệt.
6. Ngày hết hạn, điều kiện thu hồi và thời điểm đánh giá lại.

Người phê duyệt phải có thẩm quyền tương ứng với mức rủi ro. Ngoại lệ có rủi ro cao hoặc vượt khẩu vị cần được chuyển đến cấp quản trị phù hợp. Bộ phận an toàn thông tin có thể tư vấn và theo dõi, nhưng không mặc nhiên thay chủ sở hữu rủi ro quyết định chấp nhận.

Truy cập khẩn cấp được phép khi cần bảo vệ con người, duy trì dịch vụ thiết yếu hoặc xử lý sự cố và không thể chờ quy trình thông thường. Việc sử dụng phải giới hạn phạm vi, ghi nhận người thực hiện, lý do, thời điểm, hành động và thời hạn. Sau sự kiện, quyền phải được thu hồi hoặc chuyển về cơ chế bình thường; hoạt động phải được hậu kiểm và lưu bằng chứng.

## 12. Xử lý vi phạm và sự cố liên quan đến truy cập

Khi phát hiện truy cập trái phép, sử dụng sai mục đích, chia sẻ thông tin xác thực hoặc dấu hiệu tài khoản bị chiếm, người dùng và đơn vị vận hành phải báo cáo theo quy trình xử lý sự cố. Tùy tình huống, biện pháp có thể gồm khóa tài khoản, thu hồi phiên và token, đổi thông tin xác thực, cô lập thiết bị, bảo toàn nhật ký, điều tra phạm vi và thông báo cho các bên liên quan theo nghĩa vụ.

Việc khóa hoặc thu hồi quyền cần cân nhắc tác động đến hoạt động thiết yếu. Với hệ thống trọng yếu, người có thẩm quyền và nhóm ứng phó cần phối hợp để kiểm soát sự cố trong khi duy trì dịch vụ ở mức phù hợp. Bằng chứng phải được bảo toàn theo quy trình điều tra và yêu cầu pháp lý.

Vi phạm chính sách có thể dẫn đến đào tạo lại, thu hồi quyền, biện pháp quản lý nhân sự, xử lý hợp đồng hoặc hành động pháp lý tùy mức độ và quy định áp dụng. Việc xử lý cần nhất quán, có căn cứ và được ghi nhận. Nếu nguyên nhân đến từ thiết kế quy trình hoặc hệ thống, tổ chức cần khắc phục nguyên nhân đó thay vì chỉ xử lý cá nhân.

## 13. Bằng chứng và hồ sơ cần duy trì

Để chứng minh chính sách được triển khai, tổ chức cần duy trì bằng chứng có thể truy xuất và gắn với danh tính, tài sản, thời điểm, người phê duyệt và hành động. Hồ sơ có thể gồm:

- Danh mục danh tính, tài khoản, vai trò, nhóm quyền và chủ sở hữu.
- Yêu cầu cấp quyền, phê duyệt, thay đổi và thu hồi quyền.
- Bằng chứng xác minh danh tính và cấu hình xác thực.
- Danh sách tài khoản đặc quyền, tài khoản dịch vụ và quyền của nhà cung cấp.
- Kết quả rà soát quyền định kỳ và hồ sơ xử lý quyền không phù hợp.
- Nhật ký truy cập, thay đổi quyền, sử dụng quyền đặc quyền và cảnh báo.
- Hồ sơ ngoại lệ, phê duyệt, thời hạn và biện pháp bù trừ.
- Báo cáo sự cố, điều tra, thu hồi quyền và bài học sau sự cố.
- Kết quả kiểm tra độc lập, phát hiện kiểm toán và bằng chứng khắc phục.

Một hồ sơ đầy đủ cần cho phép trả lời: ai đã yêu cầu quyền, ai phê duyệt, quyền nào được cấp, ai thực hiện, vào thời điểm nào, trên tài sản nào và khi nào quyền được rà soát hoặc thu hồi. Ảnh chụp màn hình hoặc email rời rạc có thể là một phần bằng chứng, nhưng cần được liên kết với hồ sơ hệ thống và thông tin xác thực nguồn gốc.

## 14. Đo lường hiệu quả kiểm soát truy cập

Chỉ số giúp lãnh đạo theo dõi độ bao phủ, hiệu quả vận hành và rủi ro còn lại. Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, phạm vi, tần suất, chủ sở hữu và ngưỡng cần hành động.

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Tỷ lệ tài sản trọng yếu có chủ sở hữu được chỉ định | Độ bao phủ trách nhiệm phê duyệt | Tỷ lệ thấp cho thấy có tài sản chưa rõ người quyết định quyền |
| Tỷ lệ yêu cầu cấp quyền có phê duyệt hợp lệ | Mức độ tuân thủ quy trình cấp quyền | Cần kiểm tra cả chất lượng và thẩm quyền phê duyệt |
| Thời gian thu hồi quyền sau khi chấm dứt nhu cầu | Tốc độ loại bỏ quyền không còn phù hợp | Phân tích theo mức rủi ro và loại hệ thống |
| Tỷ lệ tài khoản đặc quyền được rà soát đúng kỳ | Mức độ giám sát quyền nhạy cảm | Cần kiểm tra phạm vi và bằng chứng rà soát |
| Số tài khoản không có chủ sở hữu hoặc không sử dụng | Dấu hiệu quyền tồn tại không được quản lý | Cần phân loại, xác minh và thu hồi hoặc gán chủ sở hữu |
| Tỷ lệ quyền tạm thời quá hạn | Hiệu quả quản lý thời hạn | Cần tự động thu hồi hoặc leo thang ngoại lệ |
| Tỷ lệ tài khoản nhạy cảm áp dụng MFA theo yêu cầu | Độ bao phủ xác thực mạnh | Phải xác định đúng mẫu tài khoản và phương thức được chấp nhận |
| Số sự cố liên quan đến lạm dụng hoặc chiếm tài khoản | Xu hướng rủi ro truy cập | Cần phân tích mức độ, nguyên nhân và thời gian phát hiện |

Chỉ số không nên chỉ dùng để xếp hạng đơn vị. Ví dụ, số lượng tài khoản không hoạt động được phát hiện tăng có thể là dấu hiệu hoạt động rà soát tốt hơn. Cần xem xét xu hướng, nguyên nhân, độ bao phủ và kết quả xử lý để đánh giá đúng.

## 15. Ví dụ: áp dụng chính sách kiểm soát truy cập cho hệ thống tính lương

Giả sử một doanh nghiệp sử dụng hệ thống tính lương lưu trữ thông tin nhân viên, mức lương, tài khoản ngân hàng và lịch sử thanh toán. Các vai trò chính gồm nhân viên, chuyên viên nhân sự, kế toán lập bảng lương, người phê duyệt và quản trị viên hệ thống.

### Xác định quyền theo nhiệm vụ

Nhân viên chỉ được xem thông tin của chính mình. Chuyên viên nhân sự được xem và cập nhật thông tin nhân sự trong phạm vi nhiệm vụ, nhưng không tự phê duyệt thay đổi tài khoản nhận lương. Kế toán có thể lập bảng lương và kiểm tra dữ liệu cần thiết, còn người phê duyệt có quyền xác nhận lệnh thanh toán theo hạn mức. Quản trị viên quản lý cấu hình kỹ thuật nhưng không được tự ý thay đổi dữ liệu lương để phục vụ mục đích nghiệp vụ.

### Cấp và thay đổi quyền

Khi nhân viên mới gia nhập, quản lý yêu cầu quyền theo vai trò chuẩn; chủ sở hữu hệ thống phê duyệt quyền đặc biệt; IAM cấp quyền và lưu hồ sơ. Khi nhân viên chuyển từ nhân sự sang kế toán, quyền nhân sự cũ được đánh giá và thu hồi trước hoặc cùng thời điểm cấp quyền mới để tránh tích lũy quyền. Khi nhân viên nghỉ việc, tài khoản và các phiên truy cập bị vô hiệu hóa theo quy trình chấm dứt.

### Giám sát và rà soát

Thay đổi tài khoản ngân hàng nhận lương cần có bước xác minh hoặc phê duyệt độc lập. Hoạt động xuất dữ liệu hàng loạt, thay đổi quyền và sử dụng tài khoản đặc quyền được ghi nhật ký. Chủ sở hữu hệ thống rà soát quyền theo chu kỳ phù hợp với mức độ nhạy cảm; tài khoản của nhà cung cấp hỗ trợ chỉ được mở trong thời gian có yêu cầu và được giám sát.

### Xử lý tình huống bất thường

Nếu phát hiện tài khoản kế toán đăng nhập bất thường và thay đổi nhiều thông tin nhận lương, nhóm ứng phó có thể khóa tài khoản, thu hồi phiên, bảo toàn nhật ký, xác minh các thay đổi và phối hợp với bộ phận thanh toán để ngăn giao dịch sai. Sau điều tra, tổ chức đánh giá nguyên nhân, kiểm tra tài khoản tương tự, điều chỉnh quyền và cập nhật quy trình xác minh.

Ví dụ này cho thấy chính sách kiểm soát truy cập phải chuyển thành vai trò, quy tắc phân quyền, phê duyệt, giám sát và bằng chứng cụ thể. Chỉ khi các bước đó được thực hiện và kiểm tra, tổ chức mới có thể chứng minh quyền truy cập được quản lý phù hợp với rủi ro.

## 16. Ngoại lệ, rà soát và cập nhật chính sách

Chính sách cần được phê duyệt bởi cấp có thẩm quyền, truyền thông đến các đối tượng áp dụng và rà soát theo chu kỳ hoặc khi có thay đổi trọng yếu. Những sự kiện có thể yêu cầu cập nhật gồm thay đổi mô hình kinh doanh, kiến trúc hệ thống, loại dữ liệu, yêu cầu pháp lý, nhà cung cấp, phương thức xác thực hoặc sự cố truy cập nghiêm trọng.

Chủ sở hữu chính sách cần phối hợp với an toàn thông tin, quản trị rủi ro, IAM, nhân sự, pháp lý và các chủ sở hữu tài sản để xác định nội dung cần thay đổi. Mỗi phiên bản cần có người soạn, người rà soát, người phê duyệt, ngày hiệu lực, lịch sử thay đổi và kế hoạch truyền thông.

Quy trình triển khai cần xác định cách xử lý hệ thống chưa thể đáp ứng ngay, thời hạn khắc phục, biện pháp bù trừ và người chịu trách nhiệm. Các ngoại lệ phải được theo dõi đến khi thu hồi hoặc chuyển thành yêu cầu kiểm soát chính thức đã được phê duyệt.

## 17. Những cách hiểu dễ nhầm

- **“Đã đăng nhập thành công thì được truy cập tài nguyên.”** Xác thực chỉ xác minh danh tính; hệ thống vẫn phải kiểm tra quyền đối với từng tài nguyên và hành động.
- **“Nhân viên cùng phòng ban có thể dùng chung tài khoản.”** Tài khoản cá nhân giúp truy vết và quy trách nhiệm. Tài khoản dùng chung chỉ nên tồn tại khi có lý do kỹ thuật và biện pháp kiểm soát bổ sung.
- **“Cấp quyền một lần là đủ.”** Nhiệm vụ và rủi ro thay đổi; quyền cần được rà soát, điều chỉnh và thu hồi khi không còn nhu cầu.
- **“Quản lý trực tiếp có thể phê duyệt mọi quyền.”** Quyền nhạy cảm cần được chủ sở hữu tài sản hoặc người được ủy quyền phê duyệt theo thẩm quyền.
- **“MFA làm cho tài khoản không thể bị chiếm.”** MFA giảm một số nguy cơ nhưng vẫn cần bảo vệ thiết bị, phiên, token, quy trình khôi phục và giám sát hành vi.
- **“Tài khoản dịch vụ không cần chủ sở hữu vì không phải con người.”** Danh tính phi con người vẫn cần mục đích, quyền tối thiểu, thông tin xác thực an toàn và người chịu trách nhiệm.
- **“Nhà cung cấp chịu trách nhiệm nên tổ chức không cần theo dõi quyền của họ.”** Tổ chức cần kiểm soát phạm vi, thời hạn, phê duyệt, giám sát và thu hồi quyền bên thứ ba.
- **“Có nhật ký nghĩa là đã giám sát.”** Nhật ký chỉ có giá trị khi được bảo vệ, phân tích, cảnh báo và có người xử lý.

## 18. Cách triển khai chính sách kiểm soát truy cập

Một chương trình triển khai có thể thực hiện theo trình tự sau:

1. **Kiểm kê tài sản và danh tính:** xác định hệ thống, dữ liệu, người dùng, tài khoản dịch vụ và chủ sở hữu.
2. **Phân loại và đánh giá rủi ro:** xác định mức nhạy cảm, tác động và yêu cầu truy cập của từng tài sản.
3. **Xây dựng mô hình quyền:** xác định vai trò, nhóm quyền, thuộc tính, quy tắc phân tách nhiệm vụ và quyền đặc quyền.
4. **Thiết lập quy trình vòng đời:** chuẩn hóa cấp, thay đổi, rà soát, thu hồi và truy cập khẩn cấp.
5. **Triển khai xác thực và giám sát:** áp dụng MFA theo rủi ro, bảo vệ bí mật, ghi nhật ký và cảnh báo hoạt động bất thường.
6. **Quản lý bên thứ ba và ngoại lệ:** quy định phê duyệt, thời hạn, biện pháp bù trừ và trách nhiệm hợp đồng.
7. **Phân công và đào tạo:** chỉ định chủ sở hữu, người phê duyệt, người vận hành và hướng dẫn người dùng.
8. **Thu thập bằng chứng và đo lường:** theo dõi độ bao phủ, quyền quá hạn, kết quả rà soát và sự cố.
9. **Đánh giá độc lập và cải tiến:** kiểm tra mẫu, xác minh hiệu quả, xử lý phát hiện và cập nhật chính sách.

Chính sách kiểm soát truy cập có hiệu lực khi các quy tắc được áp dụng nhất quán trong hệ thống và quy trình làm việc. Quyền phải có căn cứ, người chịu trách nhiệm, giới hạn phù hợp và bằng chứng. Việc rà soát, giám sát và thu hồi giúp tổ chức duy trì quyền truy cập đúng nhu cầu khi con người, hệ thống và rủi ro thay đổi. Đây là cơ sở để bảo vệ tài sản thông tin và chứng minh trách nhiệm quản trị.
