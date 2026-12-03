# Rà soát và thu hồi quyền

## 1. Quyền đã cấp hôm qua có còn cần thiết hôm nay?

**Đặc quyền tối thiểu (least privilege)** không chỉ là cấp ít quyền lúc tạo tài khoản. Trong vòng đời hệ thống, người dùng đổi vị trí, dự án kết thúc, nhà thầu hết hợp đồng, dịch vụ chuyển trách nhiệm và API được mở rộng. Quyền từng hợp lý có thể trở nên dư thừa. Nếu không **rà soát (access review)** và **thu hồi (revocation/deprovisioning)**, quyền sẽ tích lũy theo thời gian, tạo đường tấn công không còn phục vụ mục tiêu nghiệp vụ.

Ví dụ: nhân viên hỗ trợ được cấp quyền xuất dữ liệu khách hàng để giải quyết một sự cố trong một ngày. Sau khi sự cố kết thúc, quyền vẫn tồn tại, token cũ vẫn còn hiệu lực và một tác vụ nền đã lưu sẵn yêu cầu xuất dữ liệu. Việc xóa vai trò khỏi màn hình quản trị có thể **chưa đủ** để chấm dứt khả năng truy cập trên thực tế. Thiết kế an toàn phải xét cả **quyền hiệu lực** (*effective permissions*), **phiên làm việc**, **token**, **khóa dịch vụ**, **cache chính sách** và **công việc đang chờ**.

Bài này thuộc chương **Least privilege** trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Mục tiêu là vận dụng đặc quyền tối thiểu cùng **mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và giảm bề mặt tấn công**, rồi đánh giá quyết định kiến trúc trước khi đưa lên production.

Sau bài học, người học có thể:

1. Lập danh mục ai hoặc thành phần nào đang có quyền gì, đối với tài nguyên nào, và quyền đến từ nguồn nào.
2. Tổ chức rà soát dựa trên rủi ro, bằng chứng công việc và người chịu trách nhiệm phê duyệt.
3. Phân biệt **thu hồi khoản cấp quyền** với **chấm dứt khả năng truy cập thực tế** trên toàn bộ đường đi.
4. Thiết kế quy trình chuyển vị trí, nghỉ việc, hết hạn dự án, sự cố bảo mật và truy cập khẩn cấp.
5. Kiểm thử thời gian thu hồi và phát hiện các đường truy cập còn sót: phiên, token, group, policy, tài khoản dịch vụ, hàng đợi.
6. Ghi lại quyết định, rủi ro tồn dư và bằng chứng nghiệm thu.

## 2. Xem quyền dưới góc nhìn tài nguyên và đường thực thi

Muốn thu hồi đúng, trước hết phải hiểu **một danh tính có thể thực hiện hành động nào trong thời điểm hiện tại**. Tên vai trò không phải bức tranh đầy đủ.

| Khái niệm | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Principal** (chủ thể) | Người dùng, tài khoản dịch vụ, workload, ứng dụng tích hợp | Ai thực sự phát sinh yêu cầu? |
| **Action** (hành động) | Đọc, xuất, sửa, xóa, hoàn tiền, tạo token | Quyền cho phép tác động gì? |
| **Resource** (tài nguyên) | Đơn hàng, tenant, bảng dữ liệu, secret, bucket, API | Quyền áp dụng lên đối tượng cụ thể nào? |
| **Scope** (phạm vi) | Một khách hàng, một tenant, một môi trường, vài trường dữ liệu | Quyền có lan sang nơi khác không? |
| **Condition** (điều kiện) | Trong ca trực, khi được giao hồ sơ, đến ngày hết hạn | Điều kiện còn đúng tại thời điểm dùng quyền không? |
| **Grant path** (đường cấp quyền) | Cấp trực tiếp, nhóm, vai trò, kế thừa, ủy quyền, policy cloud | Quyền đến từ đâu và phải gỡ ở đâu? |
| **Credential/session** | Phiên web, access token, refresh token, API key, chứng thư | Bằng chứng đã phát hành có cho phép dùng tiếp không? |
| **Owner** (chủ sở hữu quyền/tài nguyên) | Quản lý nghiệp vụ, chủ sở hữu dữ liệu, chủ hệ thống | Ai biết quyền nào còn cần thiết? |

**Quyền hiệu lực** có thể đến từ nhiều đường: gán trực tiếp, nhóm lồng nhau, role trong tổ chức, policy của tổ chức mẹ, tài khoản dùng chung, quyền tạm thời, hoặc ủy quyền giữa hai dịch vụ. Không thể chỉ xóa một mục trong bảng gán trực tiếp rồi khẳng định đã thu hồi thành công.

Ví dụ: một nhân viên bị xóa khỏi vai trò **SupportExporter** nhưng vẫn nằm trong nhóm **AnalyticsOperators**, nhóm này lại có quyền truy vấn kho dữ liệu toàn bộ tenant. Chức năng xuất dữ liệu vẫn có thể hoạt động qua đường thứ hai.

Ở mức khái niệm:

~~~text
Khả năng thực hiện hành động tại thời điểm T
  = quyết định chính sách hiện hành
    trên danh tính + hành động + tài nguyên + ngữ cảnh
    sau khi xét tất cả đường cấp quyền, giới hạn và quy tắc từ chối
    cùng với bằng chứng phiên/credential còn hiệu lực.

Thu hồi thành công
  = không còn đường nào cho phép chủ thể thực hiện hành động đã bị rút
    trong phạm vi và thời hạn cam kết.
~~~

Các bộ máy chính sách có quy tắc kết hợp quyền khác nhau (cấp theo điều kiện, từ chối tường minh, ưu tiên rule). Vì vậy đây là **mô hình tư duy**, không phải công thức có thể cộng/trừ các role một cách cơ học. Kiểm tra quyền phải sử dụng cùng ngữ nghĩa với hệ thống thực tế.

### Phân biệt ba hành động quản trị

- **Giảm quyền:** thay quyền toàn bộ tổ chức bằng một vài tài nguyên hoặc chuyển từ ghi sang chỉ đọc.
- **Thu hồi quyền cụ thể:** rút một hành động, phạm vi hoặc mối quan hệ được cấp; các quyền hợp lệ khác có thể được giữ.
- **Vô hiệu hóa danh tính:** ngăn danh tính đăng nhập hoặc được sử dụng cho các tác vụ, thường xảy ra khi nghỉ việc hay nghi ngờ chiếm quyền. Việc này không thay thế thu hồi khóa, phiên hoặc đường truy cập đã được cấp ra bên ngoài.

Đặt tên hành động rõ ràng giúp kiểm thử đúng kết quả: rút quyền **orders.export** không có nghĩa phải xóa mọi quyền đọc đơn khác, nhưng phải chấm dứt mọi đường xuất dữ liệu bằng danh tính ấy.

## 3. Kiểm kê quyền và các nguồn sự thật

Quy trình rà soát chỉ có giá trị nếu danh sách đối tượng cần xem đủ bao quát. Một bảng role từ IAM có thể bỏ sót tài khoản trong DB, nhóm ở công cụ BI, chia sẻ trực tiếp trong kho dữ liệu, credential của CI/CD, quyền ở nhà cung cấp cloud hoặc secret được copy vào tiến trình.

Hãy xác định **hệ thống nguồn** cho từng loại quyền:

| Phạm vi | Nguồn kiểm kê gợi ý | Các quyền thường bị bỏ sót |
| --- | --- | --- |
| Danh tính nhân sự | HR/IdP và hệ thống quản lý nhà thầu | Nhân viên đã chuyển nhóm, tài khoản chưa đóng |
| Nhóm và vai trò | IdP, IAM, hệ thống ứng dụng | Group lồng nhau, quyền cấp trực tiếp ngoài nhóm |
| Dữ liệu | DB grants, chính sách row-level, kho tệp, BI | Tài khoản DB cá nhân, quyền export, liên kết chia sẻ |
| Hạ tầng | Cloud IAM, cluster, secrets manager | Role kế thừa, quyền giả danh workload, quyền admin tạm |
| Ứng dụng | Quyền nội bộ, OAuth grants, API key | Tích hợp bên thứ ba, token cá nhân còn hiệu lực |
| Tác vụ và máy móc | CI/CD, scheduler, queue consumer, service accounts | Job dùng credential cũ, khóa dài hạn, workload không còn owner |
| Truy cập khẩn cấp | Break-glass, tài khoản cứu hộ | Ngoại lệ còn tồn tại sau sự cố |

Mỗi bản ghi quyền để rà soát nên có ít nhất các trường:

| Trường | Mục đích |
| --- | --- |
| principal_id, loại principal | Xác định người/workload duy nhất |
| resource, action, scope | Diễn tả khả năng thực hiện cụ thể |
| grant_source và grant_path | Truy vết nơi gỡ quyền, kể cả quyền kế thừa |
| business_justification | Nhu cầu nghiệp vụ còn tồn tại hay không |
| approver, owner | Người hiểu mục đích và có trách nhiệm quyết định |
| granted_at, expires_at | Thời điểm cấp và hạn tồn tại |
| last_used_at (nếu có thể xác minh) | Dữ liệu hỗ trợ ra quyết định, không phải bằng chứng duy nhất |
| sensitivity, environment | Mức độ rủi ro và nơi quyền áp dụng |
| review_decision, reviewer, timestamp | Dấu vết rà soát và trách nhiệm |
| revocation_target, verified_at | Điều kiện cần thực hiện và kết quả xác minh |

**Quyền không sử dụng gần đây không chứng minh chắc chắn quyền không cần thiết.** Một quyền khôi phục khẩn cấp có thể ít được dùng nhưng vẫn cần theo quy trình rõ ràng. Ngược lại, quyền được sử dụng thường xuyên không đồng nghĩa luôn phù hợp. Người duyệt phải kết hợp **nhiệm vụ đang được giao**, **mức nhạy cảm tài sản**, **bằng chứng sử dụng**, **phạm vi** và **chính sách tổ chức**.

## 4. Chọn tần suất rà soát dựa trên rủi ro và sự kiện

**Rà soát định kỳ** giúp phát hiện quyền tích lũy. **Rà soát theo sự kiện** giúp xử lý ngay khi hoàn cảnh thay đổi; hai hình thức bổ sung cho nhau.

| Loại quyền hoặc sự kiện | Trigger rà soát | Hướng xử lý |
| --- | --- | --- |
| Quyền quản trị production, xuất dữ liệu nhạy cảm | Theo chu kỳ rủi ro cao do tổ chức quyết định và ngay khi đổi nhiệm vụ | Chủ tài nguyên xác nhận phạm vi, thu hồi phần dư |
| Quyền đọc thông thường | Chu kỳ phù hợp mức nhạy cảm và quy định nội bộ | Kiểm tra nhu cầu và quyền thừa |
| Người mới gia nhập | Trước khi cấp quyền | Gán vai trò tối thiểu theo vị trí và tài nguyên cần dùng |
| Chuyển nhóm hoặc thay nhiệm vụ | Tại thời điểm chuyển nhiệm vụ | Thu hồi quyền cũ, sau đó cấp quyền mới đã duyệt |
| Nghỉ việc/hết hợp đồng | Theo mốc kết thúc quyền truy cập được xác định | Vô hiệu hóa danh tính, phiên và các đường truy cập liên quan |
| Dự án hoặc tích hợp kết thúc | Tại thời điểm đóng dự án | Thu hồi credential, role, liên kết chia sẻ và quyền máy |
| Phát hiện tài khoản/khóa bị lộ | Ngay khi nhận diện sự cố theo playbook | Chặn quyền, thu hồi phiên/credential, cô lập tác vụ |
| Cấp quyền khẩn cấp | Khi hết thời gian được duyệt và sau sự cố | Thu hồi, kiểm tra hành vi và rà soát hậu kiểm |

Các khoảng như “30/90 ngày” đôi khi được dùng làm ví dụ trong quy trình nội bộ, nhưng **không có một con số phù hợp mọi hệ thống**. Hãy phân loại theo tác động của tài sản, yêu cầu thu hồi, tính sẵn sàng của hệ thống và quy định thực tế; ghi rõ ai chấp thuận nhịp rà soát.

Quyền được **cấp tạm thời** nên có ngày hết hạn ngay từ đầu, nhất là khi truy cập production, xuất dữ liệu, nâng quyền, hỗ trợ khách hàng hoặc sử dụng tài khoản khẩn cấp. Việc gia hạn phải là một quyết định có bằng chứng, không phải tự động giữ mãi vì chưa có người phản đối.

## 5. Quy trình rà soát quyền có thể kiểm chứng

Quy trình rõ ràng giúp người sở hữu tài nguyên đánh giá được quyền thay vì chỉ bấm “Approve” hàng loạt:

1. **Lập phạm vi và chụp trạng thái:** chọn hệ thống, principal, quyền, environment, mức nhạy cảm và dấu thời gian. Phải đọc được quyền hiệu lực và đường cấp quyền.
2. **Đối chiếu nhiệm vụ hiện tại:** dùng thông tin từ quản lý trực tiếp, chủ dữ liệu, yêu cầu công việc và lịch sử cấp quyền đáng tin.
3. **Yêu cầu quyết định của người có trách nhiệm:** giữ nguyên, giảm phạm vi, thu hồi, đặt hạn hoặc chuyển điều tra. Người duyệt không nên tự phê duyệt quyền nhạy cảm của chính họ nếu chính sách yêu cầu phân tách trách nhiệm.
4. **Ghi lý do cụ thể:** quyền có phục vụ nhiệm vụ nào, trong bao lâu và ở phạm vi nào; tránh mô tả “cần cho công việc” mà không có tài nguyên hoặc thao tác.
5. **Thực thi thay đổi:** chọn đúng tất cả đường grant và bằng chứng truy cập còn hiệu lực; phân công người thực hiện.
6. **Kiểm chứng độc lập:** tra lại quyền hiệu lực và thử truy cập phù hợp; đánh giá session, token, credential, API và tác vụ nền.
7. **Đóng vòng rà soát:** ghi kết quả, người duyệt, thời điểm thực thi/xác minh, bất thường và kế hoạch xử lý phần tồn đọng.

Các quyết định mẫu:

| Tình huống | Quyết định | Bằng chứng |
| --- | --- | --- |
| Nhân viên hỗ trợ đang xử lý khách A nhưng có quyền xem toàn bộ tenant | **Giảm quyền** | Chỉ giữ hồ sơ được giao; kiểm tra các hồ sơ khác bị chặn |
| Nhân viên đã chuyển sang nhóm khác | **Thu hồi quyền cũ**, xem xét yêu cầu mới riêng | Quản lý xác nhận nhiệm vụ, IAM và ứng dụng phản ánh quyền mới |
| Service account không có chủ sở hữu, không có tài liệu mục đích | **Cô lập/điều tra theo mức rủi ro** | Tìm dependency, xác nhận tác động và thu hồi an toàn |
| Quyền production còn cần để trực sự cố | **Giữ có điều kiện** | Owner, phạm vi, thời hạn, biện pháp giám sát và phê duyệt |
| Quyền xuất dữ liệu cấp cho một tác vụ đã kết thúc | **Thu hồi** | Job/token/key không còn sử dụng để xuất |

Không nên tự động “giữ lại” mọi quyền khi người duyệt không phản hồi. Chính sách xử lý quá hạn cần được xác định trước: nhắc, nâng cấp thẩm quyền, tạm hạn chế hoặc thu hồi theo mức rủi ro, tránh cả bỏ sót bảo mật lẫn làm gián đoạn dịch vụ không được dự kiến.

### Rà soát có ý nghĩa khác kiểm tra checkbox

Một đợt rà soát hình thức thường chỉ gửi tên vai trò và nút xác nhận. Người duyệt khó biết quyền đó bao phủ dữ liệu nào. Hãy hiển thị **hành động nhạy cảm**, **scope thật**, **đường cấp quyền**, **hạn**, **dấu vết sử dụng liên quan** và **mức rủi ro**; định nghĩa tên quyền dễ hiểu để người duyệt đánh giá đúng.

## 6. Quy trình người vào, chuyển, rời tổ chức (joiner–mover–leaver)

Quyền cá nhân thay đổi theo vòng đời nhân sự. Kết nối HR/IdP với các hệ thống ứng dụng giúp giảm thao tác thủ công nhưng cần chú ý dữ liệu nguồn và lỗi đồng bộ.

~~~mermaid
flowchart TD
    E[HR hoặc nguồn thay đổi được xác thực]
    E --> T{Loại sự kiện}
    T -->|Gia nhập| J[Cấp role tối thiểu theo nhiệm vụ]
    T -->|Chuyển vị trí| M[Thu hồi scope cũ, xét quyền mới]
    T -->|Nghỉ việc / hết hợp đồng| L[Chặn danh tính và revoke đường truy cập]
    J --> V[Đối chiếu quyền hiệu lực]
    M --> V
    L --> V
    V -->|Bằng chứng đạt| A[Đóng tác vụ và lưu audit]
    V -->|Còn quyền / lỗi đồng bộ| R[Cảnh báo, khắc phục, xác minh lại]
~~~

**Gia nhập (joiner):** tài khoản mới chưa tự có quyền production, xuất dữ liệu hay secret. Cấp theo vai trò và phạm vi thực tế, có chủ sở hữu phê duyệt; tài khoản chưa định danh đúng vị trí được giữ ở trạng thái an toàn.

**Chuyển vị trí (mover):** thu hồi quyền từ nhiệm vụ cũ đúng thời điểm, rồi cấp quyền mới theo phê duyệt. Cấp chồng lên tất cả quyền cũ làm tăng đặc quyền theo thời gian. Kiểm tra cả group cũ, quyền trực tiếp, nhóm ứng dụng và credential cá nhân. Với luồng chuyển giao có khoảng chồng lấn được chấp thuận, phải có thời hạn và phạm vi rõ.

**Rời tổ chức (leaver):** khóa đăng nhập là một bước. Cần xử lý session còn mở, refresh token, API key, khóa SSH, quyền truy cập từ thiết bị, OAuth grants, khả năng sử dụng secret và việc ủy quyền cho ứng dụng. Đối với các hệ thống offline, liên kết chia sẻ đã tạo hoặc bản sao dữ liệu đã được tải, cần nhận diện giới hạn kỹ thuật của việc thu hồi và giải quyết bằng quy trình thích hợp.

**Nguồn dữ liệu nhân sự có thể chậm hoặc sai**: một danh tính không nên bị cấp quyền nhạy cảm chỉ vì một trường HR chưa được xác minh. Cần xác định thời điểm hiệu lực của sự kiện, ánh xạ danh tính ổn định, xử lý sự kiện lặp và tình huống người rời rồi quay lại tổ chức với ID hoặc vai trò khác.

## 7. Thu hồi ở control plane và data plane

Một sai lầm phổ biến là báo “đã thu hồi” khi chỉ cập nhật dữ liệu quản lý quyền (**control plane**), trong khi đường xử lý request (**data plane**) vẫn chấp nhận credential hoặc quyết định cho phép cũ.

| Lớp cần kiểm tra | Bước thu hồi | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| **Directory/IdP** | Vô hiệu hóa tài khoản, rút nhóm, role và quyền ủy quyền | Người dùng còn đường đăng nhập/được kế thừa quyền |
| **Ứng dụng/PEP** | Làm mới quyết định quyền; không chấp nhận session không hợp lệ | Giao diện chặn nhưng endpoint trực tiếp vẫn được gọi |
| **Phiên web** | Hủy session ở server, chặn refresh, yêu cầu xác thực lại khi cần | Cookie phiên cũ vẫn thực hiện thao tác |
| **Access token** | Cân nhắc thời hạn ngắn, kiểm tra trạng thái thu hồi hoặc cơ chế vô hiệu hóa phù hợp | Token tự chứa còn hạn tiếp tục được chấp nhận |
| **Refresh token/OAuth grants** | Thu hồi refresh token và grant tương ứng | Người dùng có thể xin access token mới |
| **API key/chứng thư/SSH key** | Vô hiệu hóa key, thu hồi hoặc xoay vòng credential liên quan | Script và dịch vụ vẫn dùng khóa cũ |
| **Policy cache** | Invalidate cache theo subject, resource, scope, version hoặc epoch | Quyết định Permit cũ vẫn được áp dụng |
| **DB/IAM/storage** | Rút grant trực tiếp và gián tiếp, link chia sẻ, chính sách dữ liệu | Có đường truy cập bỏ qua API |
| **Tác vụ nền/hàng đợi** | Recheck ủy quyền khi thực thi hoặc kiểm tra bằng chứng ủy quyền còn hiệu lực | Job đã xếp hàng vẫn chạy sau lúc quyền bị rút |
| **Thiết bị/bản sao dữ liệu** | Chặn đồng bộ và quyền truy cập quản lý được; áp dụng chính sách dữ liệu | Dữ liệu tải từ trước không thể luôn xóa từ xa |

Trong hệ thống thực, **thu hồi credential và thu hồi quyền nghiệp vụ khác nhau**: khóa dùng chung cho nhiều hệ thống có thể cần kế hoạch xoay vòng và chuyển đổi; rút quyền của một người không nhất thiết phải thay mọi khóa ký token toàn cục. Chọn giải pháp có phạm vi đúng, vừa bảo vệ tài sản vừa tránh phá vỡ những người dùng hợp lệ khác.

### Token tự chứa và độ trễ thu hồi

Một token có chữ ký tự chứa (ví dụ JWT) có thể được xác minh cục bộ đến khi hết hạn mà không hỏi lại IdP. Nếu role được nhúng trong token, **rút role ở IdP có thể không tác động ngay đến token đã phát hành**. Các phương án được cân nhắc gồm:

- **Access token ngắn hạn** và refresh token có thể thu hồi, với giới hạn thời gian tồn tại quyền cũ được chấp thuận.
- **Introspection hoặc kiểm tra trạng thái phiên** tại nơi thực thi quyền cho thao tác cần thu hồi gần như tức thời.
- **Phiên bản quyền / revocation epoch** được kiểm tra từ nguồn đáng tin; token hoặc phiên cũ không còn đạt điều kiện.
- **Danh sách thu hồi có thời hạn** hoặc cơ chế push invalidation phù hợp, xét khả năng đồng bộ và lỗi khi nguồn danh sách không sẵn sàng.

Tùy phương án, vẫn tồn tại độ trễ mạng, cache và đồng hồ. Thiết kế phải công bố **thời gian thu hồi có hiệu lực** đối với lớp quyền quan trọng thay vì hứa “thu hồi tức thì” khi hệ thống chỉ dùng token còn hạn. Nếu phụ thuộc xác minh thu hồi gặp lỗi, các thao tác nhạy cảm cần có đường xử lý **fail secure**, không mặc định dùng quyết định cho phép cũ.

## 8. Thu hồi quyền phải là một quy trình có trạng thái

Không nên coi một lời gọi xóa grant thành công là sự hoàn tất của mọi bước. Quy trình cần đủ sức xử lý lỗi đồng bộ, retry, tác vụ trùng và hệ thống con chưa sẵn sàng.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved: Xác minh thẩm quyền và yêu cầu
    Approved --> Revoking: Chặn quyền tại nguồn và gửi lệnh thu hồi
    Revoking --> Verifying: Các hệ thống con phản hồi
    Verifying --> Completed: Quyền hiệu lực bị chặn theo tiêu chí
    Verifying --> Remediation: Còn đường quyền hoặc chưa có bằng chứng
    Remediation --> Revoking: Sửa lỗi, đồng bộ và thử lại
    Completed --> [*]
~~~

Nên tách **thời điểm yêu cầu**, **thời điểm chặn ở nguồn**, **thời điểm các hệ thống áp dụng** và **thời điểm kiểm chứng thành công**. Nếu một hệ thống phụ không phản hồi, trạng thái phải là “chưa xác minh” hoặc “cần khắc phục”; không tự đánh dấu hoàn tất.

Quy trình có thể sử dụng **idempotent operations**: gửi yêu cầu rút cùng quyền nhiều lần không gây cấp lại quyền hay hủy sai tài nguyên khác. Với yêu cầu đến đồng thời (ví dụ thu hồi và cấp lại), cần quy tắc ưu tiên hoặc kiểm tra phiên bản trạng thái để tránh sự kiện cũ cấp lại quyền sau khi đã thu hồi.

Đối với tài khoản được nghi ngờ bị chiếm quyền, có thể cần **từ chối ngay tại điểm vào** trong khi các bước xóa grant chậm hơn được xử lý tiếp. Việc chặn sớm này giảm cửa sổ rủi ro, nhưng vẫn cần hoàn tất các nguồn cấp quyền và credential độc lập.

## 9. Định nghĩa và đo thời gian thu hồi có hiệu lực

“Đã bấm nút revoke” và “không thể dùng quyền đã bị rút” là hai mốc khác nhau. Nếu quyền truy cập nhạy cảm phải chấm dứt trong một khoảng xác định, hãy đưa yêu cầu đó vào thiết kế ngay từ đầu.

Ví dụ các mốc cần ghi lại:

| Mốc | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Sự kiện cần thu hồi được xác nhận | T0 | Nghỉ việc có hiệu lực, mất nhiệm vụ, phát hiện tài khoản bị lộ |
| Lệnh thu hồi được tiếp nhận và xác thực | T1 | Hệ thống biết yêu cầu có thẩm quyền |
| Nguồn quyền chính thay đổi | T2 | Group, policy hoặc trạng thái phiên tại nguồn đã cập nhật |
| Các điểm thực thi áp dụng thay đổi | T3 | API, cache, phiên, DB và workload chịu ảnh hưởng đã nhận cập nhật |
| Kiểm chứng truy cập trái quyền bị chặn | T4 | Có bằng chứng trạng thái không còn cho phép |

Độ trễ cần quan tâm thường là **T4 − T0** đối với một sự kiện thu hồi có thời điểm hiệu lực rõ ràng; theo dõi thêm T2 − T1 và T3 − T2 để khoanh vùng. Một hệ thống khác có thể định nghĩa thời gian bắt đầu theo lúc nhận yêu cầu hợp lệ; phải ghi rõ định nghĩa khi đo.

Không áp dụng một thời gian mục tiêu cho mọi quyền. Quyền quản trị production, hoàn tiền hoặc xuất dữ liệu nhạy cảm có thể cần yêu cầu thu hồi nghiêm ngặt hơn quyền đọc tài liệu ít nhạy cảm. Các mục tiêu này phụ thuộc vào nguy cơ, giới hạn token, khả năng cập nhật cache, giao thức và vận hành thực tế; cần **người chịu trách nhiệm phê duyệt**, kiểm thử và quan sát.

**Ví dụ phân tích cửa sổ rủi ro:** nếu access token có thời hạn tối đa 15 phút, không có kiểm tra thu hồi, không có cơ chế invalidation và hệ thống luôn chấp nhận token còn hạn, việc rút role khỏi IdP có thể chưa chặn được token đã phát hành trong phần thời gian còn lại. Con số 15 phút ở đây chỉ là giả định minh họa; mục tiêu thực tế cần thiết kế theo yêu cầu bảo mật của hệ thống. Không được mô tả quy trình này là “thu hồi lập tức”.

Với **cache Permit**, định danh khóa cache phải bao gồm những yếu tố quyết định quyền (chủ thể, hành động, tài nguyên, tenant, phiên bản chính sách và các thuộc tính liên quan). Thu hồi quyền phải vô hiệu hóa hoặc làm hết hiệu lực quyết định phù hợp. Nếu không thể chứng minh cache còn đúng, thao tác nhạy cảm cần kiểm tra lại hoặc từ chối theo nguyên tắc **fail secure**.

## 10. Ví dụ kỹ thuật: kiểm tra quyền hiện hành ở nơi thực thi

Một ứng dụng quản lý đơn hàng dùng role để xác định nhân viên hỗ trợ có chức năng xử lý hoàn tiền. Tuy nhiên, quyền thực tế còn phụ thuộc vào tenant, hồ sơ được phân công, trạng thái đơn, giới hạn tiền và việc quyền của nhân viên có vừa bị thu hồi hay không.

~~~python
# Giả mã mô tả ý tưởng, không phải API/SDK triển khai hoàn chỉnh.

def can_refund(actor, order, amount, authorization_service):
    if actor is None or not actor.authenticated:
        return False
    if order is None or actor.tenant_id is None:
        return False
    if actor.tenant_id != order.tenant_id or amount <= 0:
        return False

    try:
        # Phải đánh giá theo trạng thái quyền còn hiệu lực hiện tại.
        # Dịch vụ quyết định cũng xét tài khoản bị vô hiệu,
        # các đường cấp quyền, hạn quyền, assignment và revocation.
        decision = authorization_service.evaluate_current(
            subject_id=actor.id,
            action="orders.refund",
            resource_id=order.id,
            context={
                "tenant_id": order.tenant_id,
                "amount": amount,
                "order_status": order.status,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        # Không suy diễn quyền khi hệ thống chính sách đang lỗi.
        return False

    return decision == "Permit"


def refund_handler(request, order_id, amount):
    actor = authenticate_request(request)
    order = repository.load_trusted_order(order_id)
    if not can_refund(actor, order, amount, authz_service):
        return error_response_without_exposing_sensitive_data()

    # Tầng thực thi phải giữ các bất biến khi dữ liệu thay đổi đồng thời:
    # tính nhất quán, điều kiện trạng thái, chống xử lý lặp và không
    # phát lệnh thanh toán nếu quyền không còn hiệu lực theo mô hình đã chọn.
    return execute_refund_with_transactional_checks(order_id, amount, actor.id)
~~~

Chỉ một **Permit hợp lệ theo trạng thái hiện hành** mới có thể cho phép tác vụ. Giá trị quyền được nhúng trong token cũ hoặc cache cũ không thể tự chứng minh rằng quyền vẫn tồn tại. Giả mã còn cần các thành phần thực tế như xác thực nguồn policy, kiểm soát quyền ở DB, xử lý lỗi đúng loại và đảm bảo giao dịch.

### Tránh kiểm tra trước rồi dùng quyền đã lỗi thời

Trong một luồng cập nhật, có thể xảy ra **time-of-check/time-of-use (TOCTOU)**: ứng dụng kiểm tra quyền, sau đó quyền bị thu hồi hoặc tài nguyên đổi trạng thái, rồi ứng dụng mới ghi dữ liệu. Vì vậy cần quy định rõ thời điểm quyết định có hiệu lực, mức độ nhất quán và cách bảo vệ thao tác.

Một số cách phối hợp theo rủi ro:

- Thực thi kiểm tra quyền và điều kiện trên tài nguyên trong **cùng giao dịch** hoặc dùng ràng buộc/version check ở nơi có thể.
- Với tác vụ bất đồng bộ, xác minh quyền **ở thời điểm tiêu thụ job** hoặc chỉ sử dụng bằng chứng ủy quyền có phạm vi, thời hạn và điều kiện thu hồi được định nghĩa rõ.
- Khi có thể bị xử lý lặp, dùng mã idempotency và quy tắc chuyển trạng thái để không phát sinh tác động trùng lặp.
- Với hành động độ nhạy cao, đảm bảo điểm thực thi có cách phát hiện thu hồi trong giới hạn đã cam kết.

Mức “thu hồi có tác động ngay giữa một giao dịch đang thực hiện” là yêu cầu riêng phải được thiết kế và kiểm chứng; không tự giả định hệ thống phân tán có thể dừng một thao tác đã hoàn tất. Cần mô tả rõ xử lý giao dịch đang chạy và hành động bù nếu nghiệp vụ yêu cầu.

## 11. Quyền của workload, tích hợp và truy cập khẩn cấp

Rà soát quyền không chỉ tập trung vào nhân viên. **Machine identities** có thể giữ quyền suốt nhiều năm vì chúng không có sự kiện nghỉ việc tự nhiên.

### Workload và tài khoản dịch vụ

Mỗi workload nên có **danh tính riêng, owner, môi trường, phạm vi tài nguyên, mục đích và vòng đời**. Hạn chế tài khoản dùng chung vì khó biết dịch vụ nào còn cần quyền và khó xoay vòng secret mà không ảnh hưởng tất cả.

Khi dịch vụ ngừng hoạt động hoặc chuyển sang chức năng khác:

1. Xác định các tiến trình, deployment, tác vụ định kỳ, pipeline và tích hợp còn sử dụng danh tính.
2. Ghi lại các IAM role, DB grant, quyền đọc secret, OAuth grant, API key, chứng thư và tài khoản đối tác.
3. Xác định đường thay thế nếu workload còn phụ thuộc; triển khai chuyển đổi quyền có giới hạn.
4. Thu hồi role/key/grant không còn cần, vô hiệu hóa phiên hoặc bằng chứng truy cập liên quan.
5. Kiểm chứng từ góc nhìn workload cũ: thao tác nhạy cảm bị chặn, workload mới hợp lệ vẫn hoạt động.

Không nên chỉ **xoay vòng khóa** rồi giữ nguyên scope quá rộng. Xoay vòng giải quyết vấn đề vòng đời credential; rà soát quyền cần xử lý cả **hành động được phép** và **tài nguyên được phép**.

### Tích hợp và ủy quyền của bên thứ ba

Một ứng dụng bên thứ ba có thể đang có OAuth grant đọc dữ liệu người dùng. Khi hợp đồng kết thúc, cần rút consent/grant, thu hồi refresh token hoặc credential, chặn API key, kiểm tra webhook subscription và đường chia sẻ dữ liệu. Việc chấm dứt truy cập mới không luôn xóa được dữ liệu bên thứ ba đã nhận trước đó; trách nhiệm quản lý dữ liệu đã chuyển giao phải được quy định riêng.

### Just-in-time access và quyền khẩn cấp

**JIT (just-in-time access)** giảm thời gian giữ quyền cao: chỉ cấp khi có yêu cầu hợp lệ, trong phạm vi và thời hạn đã duyệt, rồi thu hồi tự động. Nó phù hợp với quyền admin production hoặc xử lý sự cố, nếu có giám sát.

**Break-glass** là cơ chế truy cập khẩn cấp đã thiết kế từ trước. Cần có người chịu trách nhiệm, xác thực mạnh, phạm vi tối thiểu, mục đích, giới hạn thời gian, nhật ký kiểm toán và rà soát sau sử dụng. Một tài khoản khẩn cấp dùng chung không ghi nhận người sử dụng thực tế hoặc một nút bỏ kiểm tra phân quyền toàn hệ thống có thể gây rủi ro lớn hơn chính sự cố.

## 12. Kiểm thử quyền sau khi rà soát và thu hồi

Kiểm thử cần đi qua **đường truy cập thực**, thay vì chỉ khẳng định bản ghi quyền đã bị xóa. Một yêu cầu trả 403 có thể chưa đủ nếu hệ thống đã phát sự kiện hoặc thay đổi dữ liệu trước khi kiểm tra quyền.

| Mã ca | Tình huống | Kết quả phải kiểm chứng |
| --- | --- | --- |
| R01 | Người dùng hợp lệ với role và scope đúng | Thực hiện được đúng thao tác cho phép; chỉ trả dữ liệu được phép |
| R02 | Rút quyền trực tiếp khỏi người dùng | Không thể thực hiện hành động bị rút |
| R03 | Xóa role nhưng còn group cấp cùng quyền | Phát hiện quyền hiệu lực vẫn còn; không đóng trạng thái “đã thu hồi” |
| R04 | Người dùng chuyển sang tenant/nhóm khác | Quyền trên dữ liệu/nhiệm vụ cũ bị chặn, quyền mới theo phê duyệt |
| R05 | Vô hiệu hóa người dùng nhưng phiên web còn mở | Session không còn được thực hiện thao tác ngoài cam kết thu hồi |
| R06 | Thu hồi refresh token | Không xin được access token mới qua refresh grant đã thu hồi |
| R07 | Access token tự chứa còn hạn | Hành vi phù hợp cơ chế thu hồi và độ trễ đã công bố; không tuyên bố thu hồi tức thì khi không hỗ trợ |
| R08 | Cache còn Permit cũ | Quyền đã thu hồi không được chấp nhận sau giới hạn hiệu lực được phê duyệt |
| R09 | Thu hồi quyền khi service phân quyền timeout | Thao tác nhạy cảm không tự mở quyền vì thiếu thông tin |
| R10 | Job đã được xếp hàng trước khi quyền bị thu hồi | Quyền hoặc bằng chứng ủy quyền được xét lại theo thiết kế trước khi thực thi |
| R11 | API key của tích hợp hết hợp đồng | Không gọi được API bảo vệ; không tự tạo lại quyền từ grant cũ |
| R12 | Service account còn quyền DB trực tiếp dù role API đã bị rút | Phát hiện đường truy cập trực tiếp còn sót, xử lý và kiểm tra lại |
| R13 | Quyền JIT hết hạn | Quyền cao không tiếp tục hoạt động |
| R14 | Break-glass kết thúc | Phiên/credential và scope khẩn cấp được đóng; audit đầy đủ |
| R15 | Hai sự kiện “cấp lại” và “thu hồi” đến sai thứ tự | Không để sự kiện cũ tái cấp quyền trái ý định; bảo đảm version/ordering |
| R16 | Một hệ thống con không phản hồi lệnh revoke | Trạng thái chưa hoàn tất, có cảnh báo và retry/khắc phục |
| R17 | Người dùng mới không có role | Không có quyền nhạy cảm theo mặc định |
| R18 | Rà soát dựa vào lần dùng gần nhất nhưng owner không xác định | Không tự phê duyệt; chuyển xử lý theo quy trình rủi ro |

Để xác minh, có thể sử dụng **công cụ kiểm tra quyền hiệu lực** kết hợp **thử từ danh tính đã bị thu hồi** trong môi trường được phép. Với luồng hoàn tiền, phải quan sát thêm hệ thống ghi sổ, trạng thái đơn, hàng đợi và lời gọi bên thứ ba; với luồng xuất dữ liệu, xác minh không tạo được tệp xuất hay liên kết chia sẻ.

Lưu kết quả kiểm thử cùng thời điểm, cấu hình/policy version, danh tính thử, hành động, tài nguyên, quyết định dự kiến, quyết định quan sát được và các hiệu ứng nghiệp vụ. Không lưu token hoặc bí mật thật trong báo cáo.

## 13. Bài thực hành: giảm quyền và thu hồi đúng ở nền tảng đặt hàng

### Bối cảnh

Một hệ thống thương mại điện tử phục vụ nhiều tenant có:

- Nhân viên **Minh** từng thuộc nhóm SupportExport để hỗ trợ xuất đơn hàng, nay chuyển sang bộ phận vận hành kho.
- Vai trò SupportExport bị gỡ trong ứng dụng, nhưng Minh vẫn nằm trong nhóm AnalyticsOperators có quyền truy vấn dữ liệu tổng hợp và đôi khi truy cập chi tiết đơn.
- Minh còn một phiên đăng nhập và một access token tự chứa được cấp trước lúc chuyển nhóm.
- Một job xuất dữ liệu được đặt vào hàng đợi từ hôm trước, chưa chạy.
- Tích hợp **LegacyReporting** dùng API key dài hạn, dự án đã kết thúc.
- Nhân viên trực hệ thống có quyền quản trị tạm thời theo đợt khắc phục sự cố hôm trước và chưa được rà soát sau sự cố.

Nhóm vận hành đề xuất “gỡ role SupportExport là xong”, vì dashboard đã hiển thị người dùng không còn role này.

### Nhiệm vụ

1. **Vẽ bản đồ quyền hiệu lực:** liệt kê principal, action, resource, tenant, các đường cấp quyền và credential/session. Đánh dấu quyền đến từ group lồng nhau hoặc hệ thống khác.
2. **Lập bảng quyết định rà soát:** cho mỗi quyền, ghi nhu cầu công việc hiện tại, chủ sở hữu tài nguyên, quyết định giữ/giảm/rút và lý do.
3. **Thiết kế sự kiện mover:** mô tả thứ tự thu hồi quyền Support và cấp quyền kho, cơ chế xử lý nếu hai sự kiện đồng bộ lệch thời gian.
4. **Thiết kế thu hồi hiệu lực:** xử lý session, access token, refresh token, cache Permit, group AnalyticsOperators, job đã xếp hàng, API key LegacyReporting và quyền JIT quá hạn.
5. **Chọn giới hạn thu hồi:** phân biệt thao tác xem đơn bình thường và quyền xuất dữ liệu nhạy cảm; ghi cách đo và kiểm chứng thời gian thu hồi.
6. **Xử lý failure mode:** một hệ thống con tạm mất kết nối; đưa ra trạng thái theo dõi, cơ chế retry và biện pháp chặn sớm tại PEP.
7. **Thiết kế ít nhất tám ca kiểm thử**, gồm quyền hợp lệ, role bị rút, group còn quyền, session cũ, token còn hạn, queue job, API key cũ và outage nguồn phân quyền.
8. **Viết bản ghi quyết định kiến trúc** kèm đánh đổi về độ trễ, tính sẵn sàng, cơ chế đồng bộ, quyền tồn dư và bằng chứng trước triển khai.

### Bảng đánh giá mẫu

| Principal / quyền | Quyết định đề xuất | Xác minh sau hành động |
| --- | --- | --- |
| Minh / SupportExport | Thu hồi | Không còn quyền xuất qua API trực tiếp hoặc giao diện |
| Minh / AnalyticsOperators | Đánh giá phạm vi, gỡ đường truy cập chi tiết nếu không còn nhu cầu | Không đọc chi tiết đơn ngoài vai trò mới |
| Minh / phiên và token cũ | Áp dụng cơ chế vô hiệu hóa theo cam kết thu hồi | Không dùng bằng chứng cũ để gọi thao tác bị rút |
| Job xuất dữ liệu chờ chạy | Kiểm tra quyền lại khi thực thi hoặc bằng chứng có hiệu lực theo chính sách | Không tạo file xuất trái quyền |
| LegacyReporting / API key | Thu hồi key và quyền tích hợp | Request từ key cũ bị từ chối |
| Quyền admin JIT quá hạn | Thu hồi và rà soát hậu kiểm | Không còn khả năng thực thi hành động admin bằng đường cũ |

**Tiêu chí đạt:** học viên phải chứng minh tất cả **đường cấp quyền** bị loại bỏ hoặc giảm phạm vi đúng yêu cầu, các **đường sử dụng quyền cũ** bị vô hiệu trong giới hạn cam kết, và không còn job hay tích hợp dùng quyền đã thu hồi. Những quyền còn giữ có chủ sở hữu, mục đích, phạm vi và thời hạn rõ ràng.

## 14. Mẫu bản ghi quyết định kiến trúc (ADR)

~~~text
ADR-SEC-REVOCATION-01 — Rà soát và thu hồi quyền xuất dữ liệu

Bối cảnh:
  Quyền đến từ role ứng dụng, group IAM, token, cache và job bất đồng bộ.
Tài sản:
  Dữ liệu đơn hàng và dữ liệu khách hàng trong từng tenant.
Ranh giới tin cậy:
  IdP -> API/PEP -> PDP -> DB / kho export / bộ xử lý job.
Đe dọa:
  Vai trò đã rút nhưng còn Permit cũ, token cũ, group khác hoặc job chờ.
Quyết định:
  Rà soát định kỳ theo rủi ro và ngay khi người dùng chuyển nhiệm vụ.
  Thu hồi theo mọi đường grant, phiên, credential và tác vụ liên quan.
  Các điểm thực thi đánh giá quyền còn hiệu lực theo thời gian cam kết.
  Với job xuất dữ liệu, kiểm tra quyền ở thời điểm thực thi.
  Xác minh quyền hiệu lực và kiểm thử truy cập sau khi đồng bộ.
Đánh đổi:
  Tăng chi phí gọi nguồn quyền và độ phức tạp thu hồi đa hệ thống.
Rủi ro còn lại:
  Cache/event propagation delay; dữ liệu đã tải về không thể
  bảo đảm thu hồi; thao tác đang thực thi cần chính sách riêng.
Bằng chứng:
  Báo cáo quyền hiệu lực trước/sau, test role/group/token/job,
  log các bước revoke, thời điểm hiệu lực và xác nhận của data owner.
Chủ sở hữu:
  Nhóm IAM, chủ dữ liệu, chủ ứng dụng và vận hành từng hệ thống.
Điều kiện phát hành:
  Các test truy cập trái quyền đạt và giới hạn thu hồi đáp ứng yêu cầu.
~~~

Mẫu chỉ có ý nghĩa khi các giá trị định lượng, nguồn quyền, cách kiểm chứng và người phê duyệt được điền phù hợp hệ thống thật. Một biên bản “thu hồi thành công” không đủ nếu không có kết quả kiểm tra quyền hiệu lực.

## 15. Checklist trước khi triển khai và vận hành

- [ ] Mỗi principal, gồm cả người và workload, có owner, mục đích và phạm vi quyền được ghi nhận.
- [ ] Danh mục quyền bao gồm cấp trực tiếp, qua nhóm, vai trò kế thừa, ủy quyền và đường truy cập dữ liệu độc lập.
- [ ] Người duyệt nhìn được hành động/tài nguyên cụ thể và có bằng chứng nhu cầu hiện tại.
- [ ] Quyền nhạy cảm có thời hạn, trigger rà soát và cơ chế gia hạn có phê duyệt.
- [ ] Sự kiện joiner–mover–leaver được đồng bộ với trạng thái quyền hiệu lực.
- [ ] Quy trình thu hồi xử lý phiên, access/refresh token, OAuth grant, API key, secret, SSH key và cache theo loại quyền.
- [ ] Các task đã xếp hàng hoặc đang chạy có quy tắc ủy quyền và thu hồi được xác định rõ.
- [ ] Không còn một group hoặc tài khoản phụ cấp lại quyền sau khi role chính đã bị gỡ.
- [ ] Mọi điểm thực thi quyền đều từ chối thao tác nhạy cảm khi thiếu bằng chứng cho phép hiện hành.
- [ ] Có xử lý sự kiện trùng, sai thứ tự, retry và lỗi hệ thống con, không tự đánh dấu thu hồi hoàn tất khi chưa xác minh.
- [ ] Có giới hạn thời gian thu hồi được công bố, giám sát và kiểm thử với quyền quan trọng.
- [ ] Có kiểm tra tác động thật: DB, file export, hàng đợi, hệ thống thanh toán và API trực tiếp.
- [ ] Quyền break-glass/JIT có phạm vi, hạn, audit trail và bước thu hồi sau sử dụng.
- [ ] Trạng thái quyền còn tồn đọng, tài khoản không owner, quyền ngoại lệ được phân công xử lý.
- [ ] ADR ghi rõ rủi ro còn lại, đánh đổi và bằng chứng được chấp nhận trước triển khai.

## 16. Câu hỏi tự kiểm tra

1. Vì sao xóa một role khỏi tài khoản chưa chứng minh rằng quyền đã được thu hồi, nếu có group lồng nhau hoặc DB grant trực tiếp?
2. Quyền nào nên được rà soát theo sự kiện ngay khi người dùng đổi nhiệm vụ, thay vì chờ đợt rà soát định kỳ?
3. Tài khoản bị vô hiệu tại IdP nhưng access token tự chứa còn hiệu lực. Những phương án thiết kế nào có thể rút ngắn thời gian thu hồi thực tế?
4. Sự khác nhau giữa thu hồi refresh token và chặn access token đã phát hành là gì?
5. Một job xuất dữ liệu được xếp hàng khi người dùng còn quyền, nhưng chạy sau khi người đó bị rút quyền. Cần xem xét điều gì ở thời điểm thực thi?
6. Vì sao báo “revoke API trả 200” chưa đủ để đóng một yêu cầu thu hồi?
7. Làm thế nào kiểm chứng quyền đã bị rút mà không lộ dữ liệu nhạy cảm trong log hoặc báo cáo kiểm thử?
8. Vì sao một quyền ít được sử dụng không nhất thiết phải thu hồi ngay, và một quyền được dùng nhiều không nhất thiết đáng được giữ?
9. Nếu hệ thống phân quyền gặp timeout sau khi yêu cầu thu hồi được tạo, PEP nên xử lý thao tác nhạy cảm như thế nào?
10. Những rủi ro nào còn tồn tại ngay cả khi đã thu hồi toàn bộ quyền truy cập hệ thống, chẳng hạn bản sao dữ liệu đã tải hoặc giao dịch đang thực hiện?

**Ghi nhớ:** **đặc quyền tối thiểu là một quá trình liên tục**. Rà soát giúp phát hiện quyền không còn phù hợp; thu hồi chỉ hoàn tất khi tất cả các đường sử dụng quyền cũ đã bị chặn theo giới hạn thời gian và phạm vi được thiết kế. Hãy gắn từng quyền với tài nguyên, nhiệm vụ, người chịu trách nhiệm và bằng chứng kiểm chứng, đồng thời giữ trạng thái **từ chối khi không thể xác minh quyền**.
