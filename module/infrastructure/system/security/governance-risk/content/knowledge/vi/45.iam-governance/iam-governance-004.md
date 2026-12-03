# Joiner mover leaver

Joiner mover leaver (JML) là quy trình quản trị vòng đời danh tính và quyền truy cập khi một người bắt đầu làm việc, thay đổi vai trò hoặc rời khỏi tổ chức. Quy trình này bảo đảm mỗi danh tính được tạo đúng người, được cấp quyền phù hợp với nhiệm vụ hiện tại, được điều chỉnh khi trách nhiệm thay đổi và bị thu hồi kịp thời khi không còn nhu cầu truy cập.

Trong module **SECURITY_GOVERNANCE_RISK**, JML là một kiểm soát cốt lõi của IAM governance. Quy trình kết nối dữ liệu nhân sự, quản lý danh tính, phê duyệt nghiệp vụ, hệ thống cấp quyền, vận hành CNTT và quản trị rủi ro. Nếu sự kiện nhân sự không được chuyển thành hành động IAM chính xác, tổ chức có thể tạo tài khoản sai, duy trì quyền dư thừa, bỏ sót tài khoản của người đã nghỉ hoặc không phát hiện xung đột nhiệm vụ.

JML không chỉ là một chuỗi ticket cấp và thu hồi tài khoản. Một chương trình hiệu quả cần xác định nguồn dữ liệu chuẩn, chủ sở hữu, thời hạn, quyền được phép theo vai trò, cách xử lý ngoại lệ, xác minh kết quả và bằng chứng có thể truy xuất. Cần quản lý cả nhân viên, nhà thầu, thực tập sinh, đối tác và các nhóm người dùng khác; đồng thời phân biệt danh tính con người với tài khoản dịch vụ và workload identity.

## 1. Mục tiêu của JML

JML bảo đảm quyền truy cập thay đổi đồng bộ với quan hệ lao động và trách nhiệm nghiệp vụ. Mục tiêu chính gồm:

- Tạo danh tính duy nhất và có thể xác minh cho người mới.
- Cấp quyền dựa trên vai trò, nhiệm vụ và nhu cầu công việc.
- Ngăn cấp quyền trước khi có phê duyệt phù hợp.
- Điều chỉnh quyền khi người dùng chuyển nhóm, chức năng hoặc cấp trách nhiệm.
- Thu hồi quyền và thông tin xác thực khi người dùng rời tổ chức.
- Giảm tài khoản mồ côi, quyền dư thừa và quyền không còn chủ sở hữu.
- Bảo đảm phân tách nhiệm vụ và kiểm soát tài khoản đặc quyền.
- Giữ bằng chứng về yêu cầu, phê duyệt, thực hiện và xác minh.
- Hỗ trợ điều tra, kiểm toán và quản trị rủi ro truy cập.
- Duy trì trải nghiệm cấp quyền đúng thời điểm mà vẫn đáp ứng kiểm soát.

JML phải cân bằng tính kịp thời với tính chính xác. Cấp quyền quá chậm có thể làm gián đoạn công việc; cấp quyền quá sớm hoặc quá rộng có thể tạo rủi ro. Thu hồi chậm sau khi chấm dứt quan hệ có thể để lại một đường truy cập không còn được giám sát.

## 2. Ba sự kiện JML

JML gồm ba nhóm sự kiện chính:

| Sự kiện | Ý nghĩa | Ví dụ |
|---|---|---|
| Joiner | Một người bắt đầu quan hệ làm việc hoặc được phép truy cập tổ chức | Nhân viên mới, nhà thầu bắt đầu dự án |
| Mover | Một người thay đổi vai trò, đơn vị, nhiệm vụ hoặc phạm vi trách nhiệm | Nhân viên chuyển từ bán hàng sang tài chính |
| Leaver | Một người kết thúc quan hệ hoặc không còn cần quyền truy cập | Nhân viên nghỉ việc, nhà thầu kết thúc hợp đồng |

Mỗi sự kiện có thể ảnh hưởng đến nhiều hệ thống. Một nhân viên mới có thể cần tài khoản định danh, email, thiết bị, ứng dụng nghiệp vụ, quyền truy cập vật lý và đào tạo. Một người chuyển vị trí có thể cần cấp quyền mới đồng thời thu hồi quyền cũ. Một người rời tổ chức có thể cần vô hiệu hóa tài khoản, thu hồi phiên, chuyển giao dữ liệu và xử lý tài sản.

Không nên xem mover chỉ là cấp thêm quyền. Nếu quyền cũ không được thu hồi, người dùng có thể tích lũy quyền qua nhiều vị trí và vượt quá nhu cầu công việc hiện tại.

## 3. JML trong vòng đời danh tính

JML là một phần của identity lifecycle management. Vòng đời rộng hơn có thể bao gồm tạo danh tính, xác minh, kích hoạt, xác thực, cấp quyền, rà soát, tạm khóa, khôi phục, lưu trữ hồ sơ và xóa theo chính sách.

Một vòng đời khái quát:

~~~mermaid
flowchart TD
    A[Sự kiện nhân sự hoặc hợp đồng] --> B[Tiếp nhận và xác minh dữ liệu]
    B --> C{Loại sự kiện}
    C -->|Joiner| D[Tạo danh tính và cấp quyền ban đầu]
    C -->|Mover| E[Đánh giá quyền cũ và quyền mới]
    C -->|Leaver| F[Thu hồi quyền và xử lý tài sản]
    D --> G[Kiểm tra và xác nhận]
    E --> G
    F --> H[Xác minh không còn quyền truy cập]
    G --> I[Theo dõi và rà soát định kỳ]
    H --> J[Lưu bằng chứng và đóng hồ sơ]
    I --> K[Đánh giá lại khi có thay đổi]
~~~

Mỗi trạng thái cần có điều kiện chuyển tiếp. Ví dụ, tài khoản chỉ được kích hoạt sau khi danh tính được xác minh và các phê duyệt cần thiết đã hoàn tất. Hồ sơ leaver chỉ được đóng khi các quyền trong phạm vi đã được xử lý hoặc ngoại lệ còn lại đã có chủ sở hữu và phê duyệt.

## 4. Nguồn dữ liệu chuẩn và sự kiện kích hoạt

Quy trình JML cần một nguồn dữ liệu đáng tin cậy để xác định ai đang có quan hệ với tổ chức, vai trò nào có hiệu lực và thời điểm thay đổi.

Nguồn thường gặp:

- Hệ thống quản lý nhân sự (HRIS).
- Hệ thống quản lý nhà thầu hoặc đối tác.
- Hệ thống quản lý hợp đồng và mua sắm.
- Hệ thống quản lý dự án.
- Quyết định tuyển dụng, điều chuyển hoặc chấm dứt.
- Yêu cầu của người quản lý có thẩm quyền.
- Hệ thống quản lý danh tính và truy cập (IAM/IGA).

Tổ chức cần chỉ định nguồn chuẩn cho từng thuộc tính. HRIS có thể là nguồn chuẩn về mã nhân viên và tình trạng làm việc; hệ thống quản lý nhà thầu có thể là nguồn chuẩn về ngày kết thúc hợp đồng. Không nên lấy email hoặc tin nhắn rời rạc làm nguồn duy nhất cho một thay đổi có tác động lớn nếu quy trình yêu cầu sự kiện được phê duyệt.

Một sự kiện kích hoạt nên có định danh người, loại sự kiện, ngày hiệu lực, người quản lý, đơn vị, vai trò mới hoặc ngày kết thúc và tham chiếu quyết định. Cần kiểm tra tính đầy đủ trước khi tạo hoặc thu hồi quyền.

## 5. Chất lượng dữ liệu nhân sự

Dữ liệu nguồn không chính xác có thể dẫn đến cấp sai quyền hoặc bỏ sót thu hồi. JML cần quản lý chất lượng dữ liệu như một phần của kiểm soát.

Các thuộc tính quan trọng:

- Mã định danh duy nhất.
- Họ tên và thông tin xác minh danh tính.
- Loại quan hệ: nhân viên, nhà thầu, thực tập sinh hoặc đối tác.
- Đơn vị, vị trí và người quản lý.
- Ngày bắt đầu và ngày kết thúc.
- Trạng thái làm việc.
- Địa điểm hoặc pháp nhân sử dụng lao động khi có liên quan.
- Vai trò và nhóm quyền được phê duyệt.
- Nhà cung cấp hoặc hợp đồng liên quan đối với nhân sự bên ngoài.

Cần xác định cách xử lý dữ liệu thiếu, trùng mã, thay đổi ngày hiệu lực hoặc sự kiện được nhập muộn. Nếu nguồn dữ liệu không đáng tin cậy, hệ thống không nên tự động cấp quyền nhạy cảm mà không có bước xác minh.

## 6. Phân biệt danh tính, tài khoản và quyền

Các khái niệm cần được tách biệt:

- **Identity – Danh tính:** biểu diễn một chủ thể duy nhất trong tổ chức hoặc hệ thống.
- **Account – Tài khoản:** phương tiện kỹ thuật để chủ thể tương tác với một hệ thống.
- **Credential – Thông tin xác thực:** yếu tố dùng để chứng minh danh tính, như mật khẩu, khóa hoặc chứng thư.
- **Entitlement – Quyền được cấp:** quyền truy cập hoặc khả năng thực hiện hành động.
- **Role – Vai trò:** tập hợp quyền hoặc trách nhiệm được định nghĩa theo chức năng.
- **Session – Phiên:** trạng thái truy cập đã được xác thực trong một khoảng thời gian.

Một người có thể có một danh tính chính nhưng nhiều tài khoản ở các hệ thống khác nhau. Việc vô hiệu hóa tài khoản email không đồng nghĩa mọi tài khoản ứng dụng, token, VPN hoặc quyền truy cập vật lý đã bị thu hồi.

JML cần liên kết danh tính với toàn bộ tài khoản và entitlement thuộc phạm vi, thay vì chỉ theo dõi một tài khoản đăng nhập trung tâm.

## 7. Joiner: tiếp nhận người mới

Joiner bắt đầu từ sự kiện một người được tuyển dụng, ký hợp đồng hoặc được phê duyệt tham gia một hoạt động cần quyền truy cập.

Các bước điển hình:

1. Nhận sự kiện từ nguồn dữ liệu chuẩn.
2. Xác minh danh tính và loại quan hệ.
3. Xác nhận ngày bắt đầu, người quản lý và đơn vị.
4. Xác định vai trò và quyền cơ bản.
5. Kiểm tra phê duyệt đối với quyền nhạy cảm.
6. Tạo danh tính và tài khoản theo quy trình.
7. Cấp thiết bị, thông tin xác thực và phương tiện truy cập.
8. Kích hoạt quyền theo ngày hiệu lực.
9. Kiểm tra kết quả và gửi xác nhận.
10. Lưu hồ sơ và đưa người dùng vào lịch rà soát.

Cần phân biệt chuẩn bị tài khoản trước ngày bắt đầu với kích hoạt quyền truy cập. Tổ chức có thể chuẩn bị thiết bị và hồ sơ trước, nhưng quyền truy cập cần chỉ được kích hoạt khi điều kiện tuyển dụng, hợp đồng và phê duyệt đã đáp ứng.

## 8. Xác minh danh tính người mới

Trước khi tạo danh tính có khả năng truy cập tài sản, tổ chức cần xác minh người được yêu cầu thực sự là chủ thể hợp lệ.

Cách xác minh phụ thuộc loại quan hệ và mức rủi ro, có thể gồm:

- Đối chiếu hồ sơ tuyển dụng hoặc hợp đồng đã phê duyệt.
- Xác nhận từ bộ phận nhân sự hoặc đơn vị quản lý nhà thầu.
- Kiểm tra định danh theo quy trình được phê duyệt.
- Xác minh người quản lý và đơn vị tiếp nhận.
- Kiểm tra thông tin liên hệ qua kênh đáng tin cậy.
- Đối chiếu danh tính với hồ sơ hiện có để tránh tạo trùng.

Không nên gửi thông tin xác thực ban đầu qua kênh không được bảo vệ. Cần dùng quy trình thiết lập credential an toàn, yêu cầu đổi bí mật ban đầu hoặc đăng ký phương thức xác thực theo chính sách.

## 9. Cấp quyền ban đầu theo vai trò

Quyền ban đầu nên dựa trên vai trò và nhu cầu công việc, không cấp theo danh sách quyền của một người khác chỉ vì họ có chức danh tương tự.

Một hồ sơ vai trò nên xác định:

- Tên và mục đích vai trò.
- Đơn vị và phạm vi áp dụng.
- Nhóm quyền được phép.
- Hệ thống hoặc dữ liệu liên quan.
- Điều kiện tiên quyết và đào tạo.
- Người phê duyệt.
- Quyền bị cấm hoặc xung đột.
- Ngày rà soát và chủ sở hữu vai trò.

Quyền phổ biến có thể được cấp theo role-based access control (RBAC). Với điều kiện ngữ cảnh như địa điểm, thiết bị hoặc mức độ nhạy cảm, có thể kết hợp attribute-based access control (ABAC). Dù dùng mô hình nào, quyền cần được giải thích bằng nhu cầu nghiệp vụ và có chủ sở hữu.

## 10. Mover: thay đổi vai trò hoặc trách nhiệm

Mover xảy ra khi một người chuyển đơn vị, chức danh, dự án, địa điểm, cấp trách nhiệm hoặc phạm vi công việc. Sự thay đổi có thể làm quyền hiện tại không còn phù hợp và tạo nhu cầu mới.

Các câu hỏi cần trả lời:

- Ngày hiệu lực của thay đổi là khi nào?
- Vai trò cũ kết thúc khi nào?
- Vai trò mới bắt đầu khi nào?
- Quyền nào cần giữ, thêm, thay thế hoặc thu hồi?
- Có xung đột nhiệm vụ mới không?
- Người quản lý mới đã phê duyệt chưa?
- Dữ liệu hoặc tài sản cần bàn giao ra sao?
- Có quyền đặc quyền hoặc quyền truy cập bên thứ ba cần đánh giá lại không?

Mover phải xử lý cả cấp quyền mới và thu hồi quyền cũ. Chỉ bổ sung quyền theo vị trí mới sẽ tạo ra tích lũy entitlement.

## 11. Quy trình mover và nguyên tắc loại bỏ quyền cũ

Một quy trình mover có thể gồm:

1. Nhận sự kiện thay đổi từ HRIS hoặc nguồn được phê duyệt.
2. Xác nhận ngày hiệu lực và người quản lý mới.
3. Trích xuất quyền hiện tại của người dùng.
4. So sánh quyền hiện tại với vai trò mới.
5. Xác định quyền giữ lại, quyền bổ sung và quyền phải thu hồi.
6. Kiểm tra phân tách nhiệm vụ và xung đột quyền.
7. Thu thập phê duyệt cần thiết.
8. Thực hiện thay đổi theo lịch hiệu lực.
9. Xác minh quyền mới và việc loại bỏ quyền cũ.
10. Cập nhật hồ sơ, chủ sở hữu và lịch rà soát.

Có thể áp dụng nguyên tắc “remove before add” với các quyền nhạy cảm để hạn chế khoảng thời gian người dùng đồng thời giữ quyền của hai vai trò. Tuy nhiên, thứ tự cụ thể phải bảo đảm không làm gián đoạn công việc thiết yếu và cần có phê duyệt cho khoảng giao thoa nếu thực sự cần thiết.

## 12. Leaver: kết thúc quan hệ

Leaver xảy ra khi nhân viên nghỉ việc, nhà thầu hết hạn, đối tác kết thúc quyền truy cập hoặc một người không còn được phép sử dụng tài sản của tổ chức.

Leaver cần được kích hoạt từ nguồn có thẩm quyền và có ngày hiệu lực rõ ràng. Cần phân biệt:

- Nghỉ việc theo lịch đã biết.
- Chấm dứt hợp đồng nhà thầu.
- Chuyển khỏi dự án.
- Nghỉ việc ngay hoặc bị chấm dứt quyền truy cập khẩn cấp.
- Tạm đình chỉ hoặc nghỉ dài hạn theo chính sách.
- Kết thúc quyền truy cập của đối tác.

Tổ chức cần xác định thời điểm vô hiệu hóa phù hợp với quyết định nhân sự, nghĩa vụ pháp lý và mức rủi ro. Đối với trường hợp khẩn cấp, quyền truy cập có thể cần được thu hồi ngay theo quy trình phối hợp HR, quản lý, IAM và an toàn thông tin.

## 13. Quy trình leaver và thu hồi quyền

Một quy trình leaver thường gồm:

1. Nhận và xác minh sự kiện kết thúc quan hệ.
2. Xác định ngày giờ hiệu lực và phạm vi hệ thống.
3. Xác định tài khoản, entitlement, thiết bị và tài sản.
4. Phê duyệt kế hoạch thu hồi theo loại sự kiện.
5. Vô hiệu hóa tài khoản hoặc chặn xác thực đúng thời điểm.
6. Thu hồi phiên, token, khóa, chứng thư và quyền từ xa.
7. Thu hồi quyền tại ứng dụng, cloud, VPN và hệ thống bên thứ ba.
8. Thu hồi quyền truy cập vật lý.
9. Chuyển giao dữ liệu, hồ sơ và nhiệm vụ theo chính sách.
10. Thu hồi hoặc thu hồi quyền truy cập của nhà thầu phụ liên quan.
11. Xác minh không còn quyền hoạt động trong phạm vi.
12. Lưu bằng chứng và đóng hồ sơ.

Tài khoản có thể cần giữ lại ở trạng thái bị khóa để đáp ứng yêu cầu lưu trữ hoặc điều tra. Giữ tài khoản không đồng nghĩa giữ quyền đăng nhập. Cần phân biệt lưu hồ sơ, lưu dữ liệu và duy trì quyền truy cập.

## 14. Thu hồi phiên và thông tin xác thực

Vô hiệu hóa tài khoản không phải lúc nào cũng chấm dứt mọi phiên đang hoạt động. Hệ thống có thể duy trì access token, refresh token, API key, session cookie hoặc kết nối đã xác thực.

Khi leaver hoặc sự kiện khẩn cấp, cần xem xét:

- Vô hiệu hóa tài khoản trong directory và IAM.
- Thu hồi refresh token và session.
- Kết thúc phiên VPN, VDI và remote access.
- Thu hồi API key, personal access token và SSH key.
- Vô hiệu hóa certificate hoặc credential gắn với người dùng.
- Luân chuyển bí mật dùng chung mà người rời đi có thể biết.
- Thu hồi quyền trong ứng dụng không liên kết SSO.
- Xác minh các tích hợp và tài khoản cục bộ.

Cần biết giới hạn kỹ thuật của từng hệ thống. Nếu token không thể thu hồi tức thời, cần xác định thời hạn hết hiệu lực, biện pháp chặn bổ sung và rủi ro trong khoảng chuyển tiếp.

## 15. Xử lý tài khoản trên nhiều hệ thống

Một tổ chức có thể có hàng chục hoặc hàng trăm ứng dụng, bao gồm hệ thống cũ không tích hợp IAM tập trung. Vì vậy, cần duy trì bản đồ tài khoản và quyền theo danh tính.

Các nhóm hệ thống cần xem xét:

- Directory và SSO.
- Email, collaboration và file sharing.
- Ứng dụng nghiệp vụ.
- Cloud console và subscription.
- VPN, VDI và remote support.
- Cơ sở dữ liệu và công cụ quản trị.
- Repository, CI/CD và artifact registry.
- Hệ thống giám sát và bảo mật.
- Công cụ SaaS của phòng ban.
- Tài khoản cục bộ và thiết bị mạng.
- Hệ thống truy cập vật lý.
- Cổng và dịch vụ của nhà cung cấp.

Cần xác định hệ thống nào được provisioning tự động, hệ thống nào cần ticket và hệ thống nào cần xác nhận thủ công. Đối với hệ thống không tích hợp, cần có danh sách owner, tần suất đối soát và bằng chứng thu hồi.

## 16. Quản lý quyền theo vai trò và least privilege

Least privilege yêu cầu mỗi danh tính chỉ có quyền cần thiết để thực hiện nhiệm vụ được phê duyệt. JML cần áp dụng nguyên tắc này ở cả ba sự kiện.

Các biện pháp:

- Dùng role catalog có chủ sở hữu.
- Cấp quyền theo nhiệm vụ và phạm vi.
- Tách quyền thông thường khỏi quyền quản trị.
- Hạn chế quyền tạm thời và đặt ngày hết hạn.
- Không sao chép toàn bộ quyền của đồng nghiệp.
- Rà soát quyền sau thay đổi vai trò.
- Loại bỏ entitlement không còn cần thiết.
- Định kỳ đối chiếu quyền thực tế với role definition.
- Yêu cầu phê duyệt riêng cho quyền nhạy cảm.

Quyền mặc định của vai trò cần được rà soát định kỳ. Nếu vai trò được định nghĩa quá rộng, tự động hóa JML có thể cấp hàng loạt quyền không phù hợp.

## 17. Segregation of duties và xung đột quyền

Segregation of duties (SoD – phân tách nhiệm vụ) ngăn một người nắm các quyền kết hợp có thể tạo điều kiện cho sai sót hoặc gian lận mà không có kiểm tra độc lập.

Ví dụ:

- Người tạo nhà cung cấp không đồng thời tự phê duyệt thanh toán.
- Người phát triển không tự phê duyệt và triển khai thay đổi sản xuất trong mọi trường hợp.
- Người yêu cầu quyền không tự phê duyệt quyền đặc quyền.
- Người quản trị log không được tự ý xóa bằng chứng về hoạt động của mình.

Trong JML, kiểm tra SoD cần diễn ra khi cấp quyền mới và khi mover làm thay đổi tổ hợp quyền. Có thể dùng ma trận xung đột để phát hiện quyền không tương thích.

Nếu ngoại lệ SoD được cho phép, cần ghi lý do, biện pháp bù đắp, người phê duyệt độc lập, thời hạn và cách giám sát. Không nên xem việc người dùng có hai vai trò là sai trong mọi trường hợp; cần đánh giá theo quy tắc và bối cảnh nghiệp vụ.

## 18. Tài khoản đặc quyền và truy cập quản trị

Tài khoản đặc quyền có thể thay đổi cấu hình, dữ liệu, quyền hoặc hoạt động của hệ thống. Vì vậy, JML đối với quyền đặc quyền cần kiểm soát chặt hơn.

Các yêu cầu nên gồm:

- Phê duyệt riêng theo hệ thống và nhiệm vụ.
- Tài khoản quản trị tách khỏi tài khoản sử dụng hằng ngày.
- MFA và kiểm soát truy cập phù hợp.
- Quản lý qua PAM khi có khả năng.
- Cấp quyền just-in-time và giới hạn thời gian.
- Ghi log phiên và hoạt động quản trị.
- Rà soát quyền khi mover.
- Thu hồi ngay khi leaver hoặc thay đổi nhiệm vụ.
- Kiểm soát tài khoản khẩn cấp và break-glass.
- Xác minh quyền còn lại sau mỗi sự kiện.

Không nên để quyền quản trị tồn tại vô thời hạn chỉ vì người dùng có thể cần trong tương lai. Quyền cần gắn với nhiệm vụ, người phê duyệt và thời hạn cụ thể.

## 19. Nhân sự bên ngoài và danh tính không phải nhân viên

Nhà thầu, tư vấn, thực tập sinh, nhân viên đối tác và nhà cung cấp có thể cần truy cập tài sản của tổ chức. JML cần bao phủ các quan hệ này, kể cả khi dữ liệu không nằm trong HRIS.

Cần xác định:

- Đơn vị bảo trợ nội bộ (sponsor).
- Nhà cung cấp hoặc pháp nhân sử dụng lao động.
- Mục đích và phạm vi truy cập.
- Ngày bắt đầu, ngày kết thúc hợp đồng.
- Hệ thống và dữ liệu được phép.
- Yêu cầu đào tạo và cam kết bảo mật.
- Quy trình gia hạn và tái xác nhận.
- Người chịu trách nhiệm thu hồi khi hợp đồng kết thúc.

Tài khoản nhà thầu nên có ngày hết hạn và tự động cảnh báo trước khi hết hạn. Gia hạn phải dựa trên xác nhận còn nhu cầu, không tự động kéo dài chỉ vì tài khoản vẫn đang hoạt động.

## 20. Tài khoản phi nhân sự và workload identity

Tài khoản dịch vụ, service principal, bot, API client, workload identity và tài khoản tích hợp không gắn trực tiếp với một nhân viên nhưng vẫn có quyền truy cập.

Những danh tính này cần được quản trị riêng:

- Có chủ sở hữu nghiệp vụ và kỹ thuật.
- Có mục đích sử dụng và phạm vi quyền rõ.
- Dùng credential hoặc cơ chế xác thực phù hợp.
- Không dùng tài khoản con người dùng chung để thay thế.
- Có ngày rà soát và điều kiện hết hạn.
- Có quy trình thay đổi chủ sở hữu.
- Thu hồi khi ứng dụng hoặc tích hợp ngừng hoạt động.
- Luân chuyển secret và certificate.
- Giám sát hoạt động và phát hiện sử dụng bất thường.

Khi một nhân viên rời tổ chức, các service account do người đó sở hữu cần được chuyển giao sang chủ sở hữu mới hoặc thu hồi nếu không còn cần thiết. Không nên tự động xóa tài khoản dịch vụ chỉ vì owner rời đi nếu nó đang hỗ trợ hệ thống; cần đánh giá tác động và chuyển ownership trước.

## 21. Quyền truy cập vật lý và tài sản

JML không chỉ liên quan đến tài khoản số. Nhân sự có thể được cấp thẻ ra vào, chìa khóa, thiết bị, token phần cứng và phương tiện lưu trữ.

Cần phối hợp:

- Thẻ ra vào và quyền vào khu vực.
- Chìa khóa, mã cửa và quyền khách.
- Laptop, điện thoại và thiết bị chuyên dụng.
- Token MFA phần cứng và smart card.
- Thiết bị lưu trữ và tài liệu giấy.
- Tài sản mượn hoặc thiết bị của nhà cung cấp.
- Quyền sử dụng phòng máy hoặc khu vực hạn chế.

Khi mover, quyền vật lý cần cập nhật theo địa điểm và nhiệm vụ. Khi leaver, tài sản phải được thu hồi hoặc ghi nhận ngoại lệ; thiết bị thất lạc cần kích hoạt quy trình bảo vệ dữ liệu phù hợp.

## 22. Quy trình tự động hóa JML

IAM/IGA có thể tự động hóa việc tạo danh tính, gán nhóm, cấp quyền, thu hồi quyền và gửi thông báo. Tự động hóa giúp giảm thao tác thủ công nhưng phụ thuộc vào chất lượng dữ liệu, thiết kế role và kiểm soát workflow.

Một luồng tự động thường gồm:

1. Nhận sự kiện từ HRIS hoặc nguồn được tin cậy.
2. Kiểm tra schema, mã định danh và ngày hiệu lực.
3. Tạo hoặc cập nhật identity record.
4. Tính entitlement theo role và thuộc tính.
5. Kiểm tra SoD và chính sách.
6. Yêu cầu phê duyệt khi quyền vượt phạm vi tự động.
7. Gửi lệnh provisioning/deprovisioning.
8. Thu nhận kết quả từ hệ thống đích.
9. Đối chiếu trạng thái mong đợi với trạng thái thực tế.
10. Ghi log và tạo ticket khi thất bại.

Không nên coi API trả về HTTP success là bằng chứng quyền đã được cấp hoặc thu hồi đúng. Cần kiểm tra trạng thái trong hệ thống đích hoặc có cơ chế xác nhận tương đương.

## 23. Quản lý lỗi tích hợp và xử lý thủ công

Không phải hệ thống nào cũng hỗ trợ provisioning tự động. Tích hợp có thể lỗi, dữ liệu có thể đến muộn hoặc ứng dụng có thể không phản hồi.

Cần có:

- Hàng đợi sự kiện và cơ chế retry an toàn.
- Phát hiện sự kiện trùng lặp.
- Idempotency để tránh tạo nhiều tài khoản.
- Cảnh báo khi provisioning/deprovisioning thất bại.
- Danh sách hệ thống cần thao tác thủ công.
- Người chịu trách nhiệm và thời hạn xử lý.
- Đối soát định kỳ giữa nguồn nhân sự và hệ thống đích.
- Quy trình escalation khi không xác minh được kết quả.

Với leaver, thất bại thu hồi quyền cần được ưu tiên và leo thang theo mức độ rủi ro. Không nên để ticket đóng tự động chỉ vì lệnh đã gửi mà không có xác nhận từ hệ thống đích.

## 24. Thời hạn xử lý và SLA

JML cần có thời hạn cho từng bước để bảo đảm quyền thay đổi đúng lúc. SLA nên dựa trên mức độ rủi ro, loại sự kiện và năng lực hệ thống.

Các mốc có thể định nghĩa:

- Thời gian từ khi nguồn phát sinh sự kiện đến khi IAM nhận được.
- Thời gian xác minh và phê duyệt.
- Thời gian tạo danh tính.
- Thời gian cấp quyền sau ngày hiệu lực.
- Thời gian hoàn tất thay đổi quyền khi mover.
- Thời gian vô hiệu hóa quyền sau leaver.
- Thời gian thu hồi phiên và credential.
- Thời gian xác minh kết quả và đóng hồ sơ.

Ví dụ về nhóm thời hạn:

| Sự kiện | Mục tiêu kiểm soát | Lưu ý |
|---|---|---|
| Joiner thông thường | Hoàn tất trước hoặc tại thời điểm bắt đầu đã phê duyệt | Không kích hoạt sớm khi chưa đủ điều kiện |
| Mover | Cập nhật quyền theo ngày hiệu lực | Đồng bộ cấp quyền mới và thu hồi quyền cũ |
| Leaver theo lịch | Thu hồi tại thời điểm kết thúc đã xác định | Phải xử lý cả hệ thống ngoài SSO |
| Leaver khẩn cấp | Thu hồi ngay theo playbook được phê duyệt | Phối hợp HR, quản lý, IAM và an toàn thông tin |
| Nhà thầu hết hạn | Thu hồi theo ngày kết thúc hợp đồng | Có cảnh báo và kiểm tra gia hạn |

Các mốc thời gian cụ thể phải được tổ chức phê duyệt. Cần phân biệt thời gian xử lý mục tiêu với thời điểm có hiệu lực của sự kiện.

## 25. Xử lý sự kiện khẩn cấp

Một số trường hợp cần thu hồi quyền trước lịch thông thường, ví dụ nghi ngờ tài khoản bị xâm phạm, nhân sự bị chấm dứt quyền ngay hoặc nhà thầu vi phạm điều kiện truy cập.

Quy trình khẩn cấp cần:

- Xác định người có quyền kích hoạt.
- Xác minh danh tính và phạm vi liên quan.
- Chặn xác thực hoặc cô lập tài khoản theo playbook.
- Thu hồi phiên và credential có nguy cơ.
- Đánh giá tài khoản liên quan và quyền dùng chung.
- Bảo toàn log và bằng chứng.
- Phối hợp incident response khi có dấu hiệu xâm nhập.
- Thông báo các chủ sở hữu hệ thống.
- Kiểm tra quyền vật lý và tài sản.
- Rà soát hậu kiểm và lưu quyết định.

Trong trường hợp khẩn cấp, có thể phải hành động trước khi hoàn tất mọi thủ tục hành chính. Tuy nhiên, lý do, người phê duyệt hoặc cơ chế ủy quyền và bước hậu kiểm cần được ghi nhận đầy đủ.

## 26. Quản lý ngoại lệ JML

Ngoại lệ có thể phát sinh khi người dùng cần quyền ngoài role, sự kiện nhân sự chưa được cập nhật, hệ thống đích không hỗ trợ thu hồi tự động hoặc có yêu cầu duy trì truy cập trong giai đoạn chuyển tiếp.

Một ngoại lệ cần có:

- Người dùng và danh tính liên quan.
- Hệ thống và quyền cụ thể.
- Lý do nghiệp vụ.
- Rủi ro và tác động.
- Biện pháp bù đắp.
- Người quản lý và cấp phê duyệt.
- Ngày bắt đầu và ngày hết hạn.
- Cách giám sát và bằng chứng.
- Điều kiện thu hồi hoặc rà soát lại.

Không nên dùng ngoại lệ để thay thế quy trình chuẩn một cách thường xuyên. Nếu một loại ngoại lệ lặp lại, cần xem lại role model, tích hợp hoặc quy trình nguồn.

## 27. Rà soát quyền và phát hiện tài khoản mồ côi

JML là kiểm soát theo sự kiện, nhưng cần kết hợp rà soát định kỳ để phát hiện sự kiện bị bỏ sót.

Tài khoản mồ côi (orphan account) là tài khoản không còn gắn với chủ sở hữu hợp lệ hoặc không có nhu cầu được xác nhận. Các dấu hiệu:

- Không tìm thấy mã nhân sự hoặc hợp đồng còn hiệu lực.
- Người quản lý không xác nhận chủ sở hữu.
- Tài khoản thuộc người đã rời tổ chức.
- Tài khoản không đăng nhập lâu nhưng vẫn có quyền.
- Tài khoản có owner đã rời đi.
- Tài khoản cục bộ không nằm trong danh mục IAM.

Rà soát nên đối chiếu HRIS, danh sách nhà thầu, directory, ứng dụng và tài khoản đặc quyền. Không nên xóa tài khoản chỉ dựa trên việc không hoạt động trong một thời gian; cần xác định loại tài khoản, owner và tác động trước khi xử lý.

## 28. Bằng chứng và audit trail

JML cần tạo bằng chứng để chứng minh sự kiện đã được xử lý đúng, đúng người và đúng thời điểm.

Hồ sơ nên gồm:

- Sự kiện nguồn và mã tham chiếu.
- Danh tính và loại quan hệ.
- Ngày giờ hiệu lực và múi giờ.
- Vai trò cũ và mới khi mover.
- Quyền được yêu cầu, phê duyệt và thực tế.
- Người phê duyệt và thẩm quyền.
- Thời điểm provisioning/deprovisioning.
- Kết quả từ hệ thống đích.
- Bằng chứng thu hồi phiên và credential.
- Tài sản đã bàn giao hoặc thu hồi.
- Ngoại lệ, lý do và thời hạn.
- Người xác minh và thời điểm đóng.

Audit trail cần được bảo vệ khỏi sửa đổi trái phép. Người có quyền thực hiện cấp/thu hồi không nên có khả năng tự xóa dấu vết về hành động của mình mà không có kiểm soát độc lập.

## 29. Đo lường hiệu quả JML

Chỉ số giúp phát hiện quy trình chậm, dữ liệu không chính xác và tài khoản còn tồn dư.

| Chỉ số | Ý nghĩa |
|---|---|
| Joiner provisioning on-time rate | Tỷ lệ cấp quyền đúng ngày hiệu lực |
| Mover completion time | Thời gian hoàn tất thay đổi quyền |
| Leaver deprovisioning time | Thời gian từ sự kiện hiệu lực đến khi thu hồi |
| Orphan account count | Số tài khoản không có chủ sở hữu hợp lệ |
| Failed provisioning rate | Tỷ lệ cấp quyền thất bại |
| Failed deprovisioning rate | Tỷ lệ thu hồi quyền thất bại |
| Stale entitlement count | Số quyền không còn nhu cầu được xác nhận |
| Privileged access review coverage | Tỷ lệ quyền đặc quyền được rà soát |
| Contractor account expiry compliance | Tỷ lệ tài khoản nhà thầu được xử lý đúng ngày hết hạn |
| SoD conflict count | Số xung đột quyền chưa được xử lý |
| Manual process backlog | Số yêu cầu JML đang chờ thao tác thủ công |
| Evidence completeness | Tỷ lệ hồ sơ có đủ phê duyệt, kết quả và xác minh |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Không nên chỉ báo cáo thời gian trung bình; cần xem cả trường hợp trễ nghiêm trọng và phân bố theo hệ thống, loại người dùng hoặc mức quyền.

## 30. Vai trò và trách nhiệm

JML cần sự phối hợp giữa HR, quản lý nghiệp vụ, IAM, chủ sở hữu hệ thống và an toàn thông tin.

| Vai trò | Trách nhiệm |
|---|---|
| HR/HRIS owner | Duy trì sự kiện và dữ liệu nhân sự chuẩn |
| Contractor/vendor manager | Quản lý quan hệ và ngày hiệu lực của nhân sự bên ngoài |
| Line manager | Xác nhận nhu cầu, vai trò và quyền công việc |
| Identity governance/IAM | Quản lý identity lifecycle, workflow và provisioning |
| Application owner | Xác định role, quyền và xác minh trên hệ thống |
| System/IT operations | Thực hiện hoặc hỗ trợ thay đổi tài khoản |
| Security team | Định nghĩa yêu cầu, giám sát quyền nhạy cảm và xử lý sự cố |
| Physical security | Quản lý thẻ, khu vực và tài sản vật lý |
| Data owner | Xác định quyền với dữ liệu và xử lý bàn giao |
| Risk/compliance | Theo dõi ngoại lệ, nghĩa vụ và rủi ro còn lại |
| Internal audit | Đánh giá độc lập thiết kế và hiệu lực quy trình |

Cần xác định rõ ai chịu trách nhiệm cuối cùng cho sự kiện, ai phê duyệt quyền, ai thực hiện và ai xác minh. Một ma trận RACI có thể làm rõ vai trò giữa HR, IAM và chủ sở hữu ứng dụng.

## 31. Quản trị vai trò và catalog quyền

JML tự động hóa tốt khi tổ chức có role catalog được quản lý. Nếu vai trò mơ hồ hoặc chứa quá nhiều quyền, quy trình tự động sẽ khuếch đại sai sót.

Một role record nên có:

~~~yaml
role_id: ROLE-FIN-ANALYST
role_name: Chuyên viên phân tích tài chính
business_owner: finance_manager
systems:
  - finance_reporting
entitlements:
  - report_read
  - budget_view
approval:
  manager: required
  data_owner: required
sod_conflicts:
  - payment_release
review_frequency: quarterly
expiry_policy: employment_or_role_end
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Tổ chức cần quy định giá trị cho phép, mã định danh, người quản lý và cách thay đổi role.

Role catalog cần được rà soát khi quy trình nghiệp vụ, ứng dụng hoặc yêu cầu kiểm soát thay đổi. Quyền không còn được sử dụng cần được loại bỏ sau khi đánh giá tác động.

## 32. Quy trình JML đầu cuối

Một quy trình đầu cuối có thể triển khai như sau:

1. Phát sinh sự kiện từ nguồn dữ liệu chuẩn.
2. Xác minh tính hợp lệ và ngày hiệu lực.
3. Xác định danh tính, loại quan hệ và người quản lý.
4. Xác định vai trò, hệ thống và quyền liên quan.
5. Kiểm tra chính sách, least privilege và SoD.
6. Thu thập phê duyệt theo mức quyền.
7. Thực hiện provisioning, modification hoặc deprovisioning.
8. Kiểm tra trạng thái thực tế trong hệ thống đích.
9. Xử lý lỗi, ngoại lệ và trường hợp thủ công.
10. Lưu audit trail và bằng chứng.
11. Đóng sự kiện và cập nhật danh mục.
12. Đưa người dùng vào lịch rà soát hoặc xác minh đã thu hồi hoàn toàn.

~~~mermaid
flowchart TD
    A[HR hoặc nguồn hợp đồng phát sự kiện] --> B[Kiểm tra dữ liệu và ngày hiệu lực]
    B --> C[Phân loại Joiner, Mover, Leaver]
    C --> D[Xác định identity, role và hệ thống]
    D --> E[Kiểm tra least privilege và SoD]
    E --> F[Phê duyệt theo thẩm quyền]
    F --> G[Provision hoặc modify hoặc revoke]
    G --> H[Đối chiếu trạng thái hệ thống đích]
    H --> I{Đúng với yêu cầu?}
    I -->|Không| J[Tạo ngoại lệ hoặc xử lý lỗi và escalation]
    J --> G
    I -->|Có| K[Lưu bằng chứng và đóng sự kiện]
    K --> L[Rà soát định kỳ]
~~~

Quy trình cần có cơ chế xử lý riêng cho sự kiện khẩn cấp, hệ thống chưa tích hợp và các tài khoản đặc quyền.

## 33. Ví dụ thực hành: Nhân viên mới vào bộ phận tài chính

Một nhân viên mới được tuyển vào vị trí chuyên viên phân tích tài chính. Người này cần email, công cụ cộng tác, hệ thống báo cáo và quyền xem dữ liệu ngân sách.

**Sự kiện nguồn:** HRIS ghi mã nhân viên, ngày bắt đầu, đơn vị, vị trí và người quản lý.

**Xác minh:** HR xác nhận hồ sơ tuyển dụng và ngày hiệu lực. IAM kiểm tra danh tính chưa tồn tại để tránh tạo trùng.

**Vai trò:** line manager chọn role đã được định nghĩa. Data owner phê duyệt quyền xem dữ liệu ngân sách nếu chính sách yêu cầu.

**Kiểm soát:** hệ thống kiểm tra SoD để bảo đảm vai trò không đồng thời có quyền tạo và phê duyệt thanh toán.

**Cấp quyền:** tài khoản được chuẩn bị trước nhưng chỉ kích hoạt theo ngày bắt đầu. MFA được đăng ký theo quy trình.

**Xác minh:** IAM nhận trạng thái provisioning từ các ứng dụng. Application owner kiểm tra quyền thực tế và hồ sơ được lưu.

Nếu một quyền đặc biệt không nằm trong role chuẩn, quyền đó phải có yêu cầu và phê duyệt riêng, thời hạn và lịch rà soát.

## 34. Ví dụ thực hành: Nhân viên chuyển từ bán hàng sang tài chính

Một nhân viên chuyển từ bộ phận bán hàng sang bộ phận tài chính. Người đó trước đây có quyền truy cập CRM, dữ liệu khách hàng và công cụ chiến dịch; vai trò mới cần hệ thống báo cáo tài chính.

**Nhận sự kiện:** HRIS ghi vai trò mới và ngày hiệu lực. IAM trích xuất entitlement hiện tại.

**Đánh giá:** quản lý mới xác nhận quyền cần thiết; quản lý cũ xác nhận quyền bán hàng không còn cần. Data owner đánh giá quyền dữ liệu khách hàng và dữ liệu tài chính.

**Kiểm tra SoD:** hệ thống phát hiện một quyền cũ có thể xung đột với nhiệm vụ mới. Quyền này được đưa vào danh sách thu hồi trước khi cấp quyền nhạy cảm mới.

**Thực hiện:** IAM thu hồi quyền chiến dịch và quyền không còn phù hợp, sau đó cấp quyền báo cáo theo phê duyệt.

**Xác minh:** application owner kiểm tra cả quyền mới và quyền cũ. Hồ sơ ghi ngày hiệu lực, người phê duyệt và kết quả.

Ví dụ cho thấy mover cần xử lý toàn bộ tập quyền, không chỉ thêm nhóm quyền cho vị trí mới.

## 35. Ví dụ thực hành: Nhà thầu kết thúc hợp đồng

Một nhà thầu hỗ trợ vận hành hạ tầng kết thúc hợp đồng vào ngày đã xác định. Người này có tài khoản SSO, quyền VPN, quyền truy cập cloud console và một SSH key dùng trong quá trình hỗ trợ.

**Kích hoạt:** hệ thống quản lý hợp đồng phát sự kiện kết thúc; sponsor nội bộ xác nhận ngày hiệu lực.

**Phạm vi:** IAM lập danh sách tài khoản, nhóm quyền, token, SSH key, phiên và kết nối của nhà thầu.

**Thu hồi:** tại thời điểm hiệu lực, tài khoản bị vô hiệu hóa; phiên từ xa bị kết thúc; key và token bị thu hồi; quyền cloud được kiểm tra.

**Bàn giao:** tài liệu, ticket và nhiệm vụ đang mở được chuyển cho người tiếp nhận. Các service account do nhà thầu quản lý được chuyển owner hoặc đánh giá lại, không xóa tự động.

**Xác minh:** cloud owner và system owner xác nhận không còn quyền của nhà thầu; hồ sơ lưu bằng chứng và các ngoại lệ.

Nếu nhà thầu không bàn giao thông tin xác thực hoặc có dấu hiệu truy cập bất thường, cần kích hoạt quy trình sự cố phù hợp.

## 36. Những sai lầm thường gặp

- Chỉ xử lý tài khoản email mà bỏ sót ứng dụng và hệ thống ngoài SSO.
- Dùng email hoặc tin nhắn làm nguồn duy nhất cho sự kiện nhân sự.
- Cấp quyền trước ngày hiệu lực mà không có phê duyệt.
- Sao chép quyền của một người khác thay vì dùng role được quản lý.
- Chỉ thêm quyền khi mover mà không thu hồi quyền cũ.
- Không kiểm tra SoD khi thay đổi vai trò.
- Vô hiệu hóa tài khoản nhưng để token hoặc phiên còn hoạt động.
- Không quản lý tài khoản nhà thầu và ngày hết hạn.
- Xóa service account khi owner rời đi mà chưa chuyển quyền sở hữu.
- Không có cơ chế xử lý hệ thống chưa tích hợp.
- Đóng ticket khi lệnh đã gửi nhưng chưa xác minh trạng thái đích.
- Không thu hồi quyền vật lý hoặc thiết bị.
- Chấp nhận ngoại lệ không có ngày hết hạn.
- Không đối soát định kỳ để tìm orphan account.
- Không giữ bằng chứng về người phê duyệt và thời điểm thực hiện.

## 37. Danh sách tự rà soát JML

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Nguồn sự kiện có được xác định và tin cậy không? | HRIS, hệ thống hợp đồng và owner nguồn |
| Danh tính có duy nhất và được xác minh không? | Identity record và kết quả đối chiếu |
| Ngày hiệu lực có rõ không? | Event timestamp và quyết định được phê duyệt |
| Joiner được cấp theo role chuẩn không? | Role catalog và entitlement mapping |
| Quyền nhạy cảm có phê duyệt phù hợp không? | Approval record và thẩm quyền |
| Mover có đánh giá quyền cũ và mới không? | Entitlement comparison và revoke record |
| SoD có được kiểm tra không? | Conflict matrix và kết quả kiểm tra |
| Leaver có thu hồi toàn bộ tài khoản và phiên không? | Deprovisioning log, token/session revocation |
| Quyền hệ thống ngoài SSO có được xử lý không? | Application inventory và owner confirmation |
| Tài khoản nhà thầu có ngày hết hạn không? | Contract end date và expiry control |
| Service account có owner và mục đích rõ không? | Non-human identity register |
| Quyền vật lý và tài sản có được thu hồi không? | Badge, device và asset return records |
| Lỗi provisioning/deprovisioning có được xử lý không? | Queue, ticket và escalation evidence |
| Ngoại lệ có owner và ngày hết hạn không? | Risk acceptance và review date |
| Có rà soát orphan account và quyền dư thừa không? | Reconciliation và access review |
| Hồ sơ có đủ bằng chứng không? | Request, approval, execution, verification và timestamp |

## 38. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vai trò của JML trong IAM governance.
2. Phân biệt joiner, mover và leaver cùng các sự kiện kích hoạt.
3. Xác định nguồn dữ liệu chuẩn và yêu cầu chất lượng dữ liệu nhân sự.
4. Phân biệt identity, account, credential, entitlement, role và session.
5. Thiết kế quy trình cấp quyền ban đầu theo vai trò và least privilege.
6. Đánh giá quyền cũ, quyền mới và xung đột SoD khi mover.
7. Xây dựng quy trình thu hồi quyền, phiên và credential khi leaver.
8. Quản lý nhân sự bên ngoài, tài khoản đặc quyền và danh tính phi nhân sự.
9. Thiết lập tự động hóa, xử lý lỗi, SLA và bằng chứng JML.
10. Phát hiện orphan account, quyền dư thừa và ngoại lệ quá hạn.
11. Phân công trách nhiệm và sử dụng chỉ số để đánh giá hiệu quả quy trình.

JML là kiểm soát vòng đời bảo đảm quyền truy cập luôn gắn với một danh tính hợp lệ và nhu cầu công việc hiện tại. Khi sự kiện nhân sự được xác minh, quyền được cấp và thu hồi có kiểm soát, kết quả được đối chiếu ở hệ thống đích và bằng chứng được lưu đầy đủ, tổ chức có thể giảm tài khoản mồ côi, quyền dư thừa và nguy cơ truy cập tồn tại sau khi quan hệ kết thúc.
