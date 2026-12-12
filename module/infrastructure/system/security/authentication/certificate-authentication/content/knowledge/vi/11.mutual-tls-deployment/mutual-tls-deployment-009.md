# Phân biệt xác thực trong bắt tay mTLS với cho phép truy cập tài nguyên

Mutual TLS (mTLS) cho phép hai đầu kết nối xác minh chứng chỉ của nhau trong quá trình thiết lập kênh TLS. Bước này giúp xác định peer và chứng minh peer kiểm soát khóa riêng tương ứng với chứng chỉ được trình bày. Tuy nhiên, **một peer đã xác thực thành công không mặc nhiên được phép truy cập mọi tài nguyên hoặc thực hiện mọi hành động**.

Xác thực và phân quyền giải quyết hai câu hỏi khác nhau:

- **Authentication:** Peer là ai, chứng chỉ có được tin cậy cho mục đích này không, và peer có chứng minh được quyền kiểm soát khóa riêng không?
- **Authorization:** Principal đã xác thực có được phép thực hiện hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện tại không?

Nếu gộp hai quyết định này, hệ thống có thể cấp quyền quá rộng cho mọi chứng chỉ do một CA tin cậy phát hành, hoặc tiếp tục cho phép truy cập chỉ vì kết nối TLS vẫn còn mở dù quyền của peer đã thay đổi. Bài học này trình bày ranh giới giữa xác thực trong handshake và quyết định truy cập tài nguyên, cách ánh xạ chứng chỉ thành principal, cách thực thi chính sách và các tình huống kiểm thử. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Hai câu hỏi bảo mật khác nhau

Trong một kết nối mTLS, hai bên có thể trình chứng chỉ và xác minh chứng chỉ peer. Khi handshake hoàn tất, mỗi bên có thể có bằng chứng rằng peer đã đáp ứng các điều kiện xác thực được cấu hình.

Điều đó không tự trả lời những câu hỏi nghiệp vụ như:

- Peer có được gọi API này không?
- Peer có được đọc bản ghi của tenant này không?
- Peer có được ghi hoặc xóa dữ liệu không?
- Peer có được phê duyệt giao dịch hay chỉ được gửi yêu cầu?
- Peer có được truy cập tài nguyên trong môi trường sản xuất không?
- Quyền của peer còn hiệu lực sau khi vai trò hoặc trạng thái tài khoản thay đổi không?

Ví dụ, một dịch vụ nhận kết nối từ workload của đối tác. Chứng chỉ client được cấp bởi CA đối tác đã được tổ chức chấp nhận, chữ ký hợp lệ và workload chứng minh được quyền kiểm soát khóa riêng. Điều này xác thực workload theo danh tính được chứng nhận. Nhưng workload đó có thể chỉ được phép gửi dữ liệu đối soát vào một endpoint nhất định; nó không được phép đọc dữ liệu khách hàng, thay đổi cấu hình hoặc gọi API quản trị.

| Khái niệm | Câu hỏi | Kết quả |
|---|---|---|
| Xác thực peer | Peer nào đang kết nối và có bằng chứng hợp lệ không? | Danh tính đã xác minh hoặc handshake bị từ chối |
| Ánh xạ danh tính | Danh tính trong chứng chỉ tương ứng với principal nào trong miền quản trị? | Principal chuẩn hóa |
| Phân quyền | Principal có được phép thực hiện hành động trên tài nguyên không? | Cho phép, từ chối hoặc yêu cầu điều kiện bổ sung |
| Thực thi | Thành phần nào áp dụng quyết định đó? | Yêu cầu được xử lý hoặc bị chặn |

Xác thực là cơ sở đầu vào cho phân quyền. Nó không thay thế phân quyền.

## 2. mTLS xác minh điều gì trong handshake?

Trong mTLS, mỗi bên có thể trình chứng chỉ theo vai trò TLS của mình. Bên nhận kiểm tra chứng chỉ và bằng chứng kiểm soát khóa theo cấu hình.

Quá trình xác minh thường bao gồm:

1. Kiểm tra cấu trúc chứng chỉ và các thuộc tính cần thiết.
2. Xây dựng đường dẫn chứng chỉ đến trust anchor được chấp nhận.
3. Xác minh chữ ký trên các chứng chỉ trong đường dẫn.
4. Kiểm tra thời hạn, Basic Constraints, Key Usage, EKU, Name Constraints và chính sách áp dụng.
5. Kiểm tra trạng thái thu hồi theo cơ chế và chính sách đã cấu hình.
6. Đối chiếu định danh mong đợi với SAN hoặc định danh được profile quy định.
7. Xác minh peer kiểm soát khóa riêng tương ứng trong quá trình handshake.

Trong TLS, bằng chứng kiểm soát khóa được tạo thông qua các thông điệp handshake và phép xác minh mật mã theo phiên bản giao thức. Chỉ có bản sao chứng chỉ công khai là chưa đủ để chứng minh quyền kiểm soát khóa riêng.

Khi các kiểm tra bắt buộc thành công, bên xác minh có thể kết luận rằng peer đã được xác thực theo trust store và chính sách TLS đang áp dụng.

### Chứng chỉ hợp lệ không có nghĩa mọi thuộc tính đều được tin

Chứng chỉ có thể được ký bởi CA được tin cậy nhưng vẫn không phù hợp với mục đích đang dùng. Ví dụ:

- Chứng chỉ chỉ được cấp cho server authentication nhưng bị dùng làm client identity.
- SAN không thuộc namespace được phép.
- Chứng chỉ đại diện cho workload thử nghiệm nhưng kết nối đến tài nguyên sản xuất.
- Chứng chỉ còn hạn nhưng principal đã bị vô hiệu hóa trong hệ thống quản lý danh tính.
- CA được tin cho một dịch vụ nhưng không được phép cấp danh tính có quyền quản trị.

Bên xác minh cần áp dụng profile và chính sách theo mục đích, không chỉ kiểm tra rằng chữ ký CA hợp lệ.

### Cấu hình mTLS phải yêu cầu chứng chỉ khi cần

Một số listener có thể được cấu hình yêu cầu client certificate; một số khác chỉ yêu cầu tùy chọn hoặc cho phép kết nối tiếp tục khi không có chứng chỉ. Nếu ứng dụng cần mTLS bắt buộc, phải xác nhận rằng chứng chỉ client thực sự được yêu cầu, xác minh và gắn với phiên trước khi cho phép xử lý chức năng cần danh tính đó.

Không nên suy luận mTLS đã được thực thi chỉ từ việc server có cấu hình trust store hoặc có khả năng nhận chứng chỉ. Cần kiểm tra hành vi thực tế khi client không trình chứng chỉ, trình chứng chỉ sai hoặc không chứng minh được quyền kiểm soát khóa.

## 3. Vai trò client và server trong xác thực hai chiều

Trong một kết nối TLS, server thường trình server certificate để client xác minh. Khi dùng mTLS, server yêu cầu client trình thêm client certificate và xác minh nó.

| Vai trò trong handshake | Bằng chứng được trình | Bên xác minh | Kết quả |
|---|---|---|---|
| TLS server | Server certificate và bằng chứng kiểm soát khóa | TLS client | Client xác minh endpoint server |
| TLS client trong mTLS | Client certificate và bằng chứng kiểm soát khóa | TLS server | Server xác minh client peer |
| Ứng dụng phía sau TLS terminator | Thông tin danh tính được chuyển tiếp theo kênh tin cậy | Backend | Backend xác minh nguồn chuyển tiếp và ngữ cảnh được ủy quyền |

Hai hướng xác thực là hai quyết định riêng. Client tin CA của server không đồng nghĩa server tin CA cấp client certificate. Trong mTLS, server cần trust store và profile cho client identity; client cần trust store và quy tắc định danh cho server identity.

Cũng cần xác định chứng chỉ đại diện cho loại chủ thể nào:

- Người dùng cá nhân.
- Thiết bị.
- Dịch vụ hoặc workload.
- Tổ chức hoặc đối tác.
- Thành phần hạ tầng.

Một client certificate của workload thường xác thực workload, không tự xác thực người dùng cuối đang sử dụng ứng dụng đó.

## 4. Từ chứng chỉ đến principal đã xác minh

Sau handshake, ứng dụng hoặc thành phần thực thi cần một định danh ổn định để dùng trong chính sách. Định danh đó thường được biểu diễn thành **principal**.

Principal là đối tượng mà hệ thống dùng để đưa ra quyết định truy cập. Nó có thể đại diện cho một người dùng, workload, dịch vụ, thiết bị hoặc một thực thể khác.

Quá trình ánh xạ cần được kiểm soát:

1. Xác định chứng chỉ và đường dẫn đã được xác minh.
2. Xác định issuer hoặc miền phát hành được chấp nhận.
3. Đọc định danh thích hợp từ SAN hoặc thuộc tính được profile quy định.
4. Kiểm tra định danh thuộc namespace và loại chủ thể được phép.
5. Ánh xạ định danh sang bản ghi principal trong hệ thống quản lý danh tính hoặc danh mục workload.
6. Kiểm tra principal còn hoạt động và quan hệ với miền đối tác còn hiệu lực.
7. Gắn principal đã xác minh vào ngữ cảnh bảo mật của kết nối hoặc yêu cầu.

Ví dụ, chứng chỉ có URI SAN:

\`\`\`text
spiffe://partner.example/workload/reconciliation-agent
\`\`\`

Bên nhận có thể ánh xạ định danh này thành principal nội bộ như:

\`\`\`text
principal_id: partner-b/reconciliation-agent
principal_type: workload
issuer_domain: partner.example
status: active
\`\`\`

Đây là minh họa khái niệm về bản ghi principal, không phải cú pháp bắt buộc của một nền tảng cụ thể.

### Không ánh xạ mọi chứng chỉ của một CA thành cùng một principal

Một CA có thể phát hành hàng nghìn chứng chỉ cho nhiều dịch vụ và chủ thể khác nhau. Nếu hệ thống chỉ kiểm tra issuer rồi gán tất cả thành principal “trusted-partner”, nó đã làm mất sự phân biệt giữa các workload.

Nên ánh xạ bằng tổ hợp thuộc tính phù hợp, chẳng hạn issuer đã phê duyệt, SAN, profile, loại chứng chỉ và trạng thái principal. Không nên dựa vào CN hoặc tên hiển thị nếu chúng không được xác minh và quản lý theo quy tắc ổn định.

### Không biến thuộc tính tự khai thành danh tính tin cậy

Header HTTP, metadata RPC hoặc trường dữ liệu do client gửi có thể chứa tên người dùng hay vai trò. Những giá trị đó không trở thành danh tính đã xác minh chỉ vì chúng xuất hiện cùng một kết nối mTLS.

Nếu một gateway chuyển danh tính đã xác minh đến backend, backend cần xác thực gateway, bảo vệ kênh chuyển tiếp và bảo đảm client bên ngoài không thể tự đặt hoặc ghi đè trường danh tính.

## 5. Authorization cần xét principal, action và resource

Sau khi principal được xác định, hệ thống phải đánh giá yêu cầu cụ thể. Một quyết định phân quyền thường xét ít nhất:

- **Subject / principal:** ai hoặc workload nào đang yêu cầu?
- **Action:** muốn thực hiện hành động gì?
- **Resource:** tài nguyên nào bị tác động?
- **Context:** trong điều kiện nào, ở thời điểm nào và qua kênh nào?
- **Policy:** quy tắc nào cho phép hoặc từ chối hành động đó?

Ví dụ:

| Principal | Action | Resource | Quyết định minh họa |
|---|---|---|---|
| Workload đối soát B | Gửi dữ liệu | Endpoint tiếp nhận đối soát | Cho phép |
| Workload đối soát B | Đọc hồ sơ khách hàng | Kho hồ sơ khách hàng | Từ chối |
| Workload báo cáo B | Đọc báo cáo tổng hợp | API báo cáo được cấp | Cho phép |
| Workload báo cáo B | Thay đổi CA tin cậy | Cấu hình PKI | Từ chối |
| Workload thử nghiệm B | Gửi dữ liệu | Endpoint sản xuất | Từ chối |

Một chứng chỉ hợp lệ chỉ có thể giúp hệ thống nhận diện principal. Quyền của principal được xác định bởi chính sách tài nguyên, không phải chỉ bởi việc chứng chỉ được CA tin cậy ký.

### Các mô hình phân quyền

- **RBAC (Role-Based Access Control):** quyền gắn với vai trò; principal được gán vai trò theo quy trình quản trị.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính principal, tài nguyên, hành động và ngữ cảnh.
- **ReBAC (Relationship-Based Access Control):** quyền dựa trên quan hệ giữa principal và tài nguyên, chẳng hạn chủ sở hữu, thành viên hoặc đơn vị quản lý.

Các mô hình có thể được kết hợp. Ví dụ, workload phải có vai trò “reconciliation-writer”, thuộc miền đối tác được phê duyệt và chỉ được ghi vào tài nguyên thuộc tenant đã đăng ký.

Không nên nhúng toàn bộ quyền nghiệp vụ vào chứng chỉ. Chứng chỉ thường có vòng đời và thời hạn riêng; quyền truy cập có thể thay đổi nhanh hơn. Hãy giữ việc xác thực danh tính và quản lý quyền ở các lớp phù hợp.

## 6. Một handshake có thể phục vụ nhiều yêu cầu

Handshake xác thực peer tại thời điểm thiết lập kết nối. Sau khi kết nối được thiết lập, nhiều yêu cầu ứng dụng có thể chạy trên cùng một kết nối.

Điều này đặc biệt quan trọng với giao thức hỗ trợ multiplexing, nơi nhiều stream hoặc request cùng chia sẻ một kết nối TLS. Việc xác thực kết nối không đồng nghĩa mọi request đều có cùng quyền hoặc được phép truy cập cùng dữ liệu.

Ví dụ:

- Một workload có thể gửi dữ liệu vào một endpoint nhưng không được đọc dữ liệu từ endpoint khác.
- Một dịch vụ có thể được phép gọi phương thức tra cứu nhưng không được gọi phương thức xóa.
- Một principal có thể truy cập tenant A nhưng không được truy cập tenant B.
- Một kết nối đã xác thực có thể tiếp tục tồn tại sau khi quyền principal bị thay đổi.

Vì vậy, authorization cần được áp dụng ở ranh giới xử lý yêu cầu hoặc tại một lớp enforcement tương đương. Không nên chỉ kiểm tra quyền một lần khi mở socket rồi mặc định mọi thao tác tiếp theo đều được phép.

### Quyết định theo từng request

Một luồng xử lý an toàn có thể gồm:

\`\`\`mermaid
flowchart TD
    A[Thiết lập mTLS] --> B[Xác minh chứng chỉ và proof of possession]
    B --> C{Peer hợp lệ?}
    C -- Không --> X[Từ chối handshake]
    C -- Có --> D[Ánh xạ chứng chỉ thành principal]
    D --> E[Nhận request]
    E --> F[Xác định action và resource]
    F --> G[Đánh giá policy và context]
    G --> H{Được phép?}
    H -- Có --> I[Thực thi hành động]
    H -- Không --> J[Từ chối request và ghi nhận]
\`\`\`

Một kết nối có thể được xác thực một lần, nhưng mỗi request vẫn cần kiểm tra principal, action, resource và điều kiện chính sách tương ứng.

## 7. Quyền hạn không nên được cấp chỉ từ CA hoặc nhóm chứng chỉ

Tin một CA nghĩa là chấp nhận một phạm vi chứng chỉ được CA đó phát hành theo chính sách đã cấu hình. Nó không có nghĩa mọi chủ thể do CA cấp đều có cùng quyền.

Ví dụ sai:

- “Chứng chỉ từ CA đối tác hợp lệ nên được gọi mọi API đối tác.”
- “Bất kỳ client certificate nào có EKU clientAuth đều được truy cập dữ liệu sản xuất.”
- “Peer có Subject chứa tên quản trị viên nên được quyền quản trị.”
- “Chứng chỉ được cấp trong cùng tổ chức nên được quyền đọc mọi tenant.”

Một thiết kế tốt hơn là giới hạn trust anchor và profile, sau đó ánh xạ từng định danh đã xác minh sang principal và cấp quyền tối thiểu.

Các thuộc tính chứng chỉ có thể tham gia vào quyết định policy, nhưng cần được phát hành và xác minh theo quy tắc có thẩm quyền. Không nên dùng trường có thể tự khai hoặc không được CA kiểm soát để cấp quyền.

## 8. Giới hạn quyền theo tenant, môi trường và hành động

Một principal đã xác thực có thể cần quyền khác nhau theo tenant, môi trường hoặc loại hành động. Authorization cần ngăn việc một danh tính hợp lệ vượt ranh giới dữ liệu.

Ví dụ một đối tác có ba workload:

| Workload | Môi trường | Quyền được cấp |
|---|---|---|
| reconciliation-agent | Production | Gửi dữ liệu đối soát vào tenant được đăng ký |
| reporting-agent | Production | Đọc báo cáo tổng hợp đã được phê duyệt |
| test-agent | Test | Gửi dữ liệu thử nghiệm, không truy cập production |

Các kiểm soát cần có:

- Phân biệt principal giữa môi trường test và production.
- Giới hạn tài nguyên theo tenant hoặc đơn vị sở hữu.
- Phân biệt quyền đọc, ghi, xóa, phê duyệt và quản trị.
- Không cho phép principal tự chọn tenant rồi mặc định có quyền.
- Xác minh quyền trên từng resource, không chỉ dựa vào endpoint chung.
- Rà soát quyền khi workload đổi mục đích hoặc chủ sở hữu.

Nếu hệ thống dùng một chứng chỉ chung cho nhiều workload, việc phân quyền chi tiết trở nên khó khăn và phạm vi ảnh hưởng khi khóa bị lộ tăng lên. Nên cân nhắc danh tính và khóa riêng theo workload hoặc theo ranh giới tin cậy phù hợp.

## 9. Thu hồi chứng chỉ và thu hồi quyền là hai thao tác khác nhau

Chứng chỉ có thể bị thu hồi vì khóa bị lộ hoặc danh tính không còn hợp lệ. Nhưng quyền truy cập có thể cần bị thay đổi ngay cả khi chứng chỉ vẫn còn hợp lệ.

| Sự kiện | Trạng thái chứng chỉ | Trạng thái quyền | Hành động cần thiết |
|---|---|---|---|
| Khóa riêng bị xâm phạm | Cần thu hồi chứng chỉ liên quan | Chặn principal ngay | Thu hồi, thay khóa, điều tra và vô hiệu hóa phiên |
| Workload đổi nhiệm vụ | Có thể vẫn hợp lệ về mật mã | Quyền cũ không còn phù hợp | Cập nhật policy và rà soát principal |
| Đối tác kết thúc hợp tác | Chứng chỉ có thể chưa hết hạn | Không còn quyền truy cập | Chặn principal, thu hồi hoặc vô hiệu hóa credential và gỡ trust theo kế hoạch |
| Nhân viên chuyển vai trò | Chứng chỉ có thể vẫn còn hạn | Vai trò và quyền thay đổi | Cập nhật danh tính và policy |
| Chứng chỉ hết hạn | Không còn hợp lệ theo thời gian | Không nên tiếp tục truy cập qua credential đó | Từ chối xác thực và cấp lại theo quy trình |
| Tài nguyên chuyển chủ sở hữu | Chứng chỉ không đổi | Quyền trên tài nguyên thay đổi | Cập nhật policy tài nguyên |

CRL hoặc OCSP cung cấp trạng thái chứng chỉ. Chúng không tự cập nhật mọi vai trò hoặc quyền nghiệp vụ trong ứng dụng. Ngược lại, xóa quyền trong ứng dụng không tự thu hồi chứng chỉ tại CA.

Khi xảy ra sự cố, có thể cần cả hai hành động: chặn principal ở authorization layer ngay lập tức và yêu cầu CA thu hồi chứng chỉ. Điều này giảm phụ thuộc vào chu kỳ cập nhật CRL/OCSP.

## 10. Kết nối lâu dài, session resumption và thay đổi quyền

Một kết nối mTLS có thể tồn tại lâu hơn khoảng thời gian mà chính sách quyền của principal còn phù hợp. Chứng chỉ có thể được xác minh lúc kết nối mở, sau đó tài khoản bị khóa hoặc workload bị thu hồi quyền.

Các hệ thống cần quyết định:

- Authorization được kiểm tra ở mỗi request hay được cache?
- Cache quyền có thời hạn bao lâu?
- Khi principal bị vô hiệu hóa, làm sao các kết nối hiện tại nhận biết?
- Có cần đóng kết nối hoặc hủy session không?
- Session resumption có thể tiếp tục dựa trên danh tính đã xác minh trước đó trong bao lâu?
- Khi chứng chỉ bị thu hồi, hệ thống cập nhật trạng thái và vô hiệu hóa phiên như thế nào?

Với tài nguyên nhạy cảm, nên có cơ chế cập nhật hoặc kiểm tra quyền đủ mới. Không nên giữ một quyết định “được phép” vô thời hạn chỉ vì handshake ban đầu thành công.

### Cache authorization

Cache có thể cải thiện hiệu năng nhưng phải gắn với principal, action, resource và phiên bản policy phù hợp. Nếu chỉ cache theo principal, hệ thống có thể vô tình dùng quyết định cho một tài nguyên để áp dụng lên tài nguyên khác.

Cần có:

- Thời hạn cache ngắn hoặc phù hợp với rủi ro.
- Cơ chế invalidation khi quyền hoặc trạng thái principal thay đổi.
- Phiên bản policy hoặc dấu thời gian cập nhật.
- Hành vi xác định khi không thể làm mới dữ liệu quyền.
- Nhật ký quyết định cho các thao tác quan trọng.

## 11. Proxy và TLS termination: ai đang được xác thực?

Trong kiến trúc có reverse proxy, API gateway, load balancer hoặc service mesh, cần xác định thành phần nào thực sự kết thúc TLS.

Nếu client kết nối mTLS đến gateway, gateway là bên trực tiếp xác minh client certificate. Backend không tự nhìn thấy bằng chứng handshake ban đầu nếu gateway kết thúc TLS rồi tạo một kết nối mới.

Có hai mô hình phổ biến:

### Gateway thực thi authorization

Gateway xác minh chứng chỉ, ánh xạ principal, đánh giá policy và chỉ chuyển request được phép đến backend. Backend có thể vẫn thực hiện kiểm tra bổ sung cho tài nguyên hoặc nghiệp vụ nhạy cảm.

### Gateway chuyển danh tính đã xác minh

Gateway xác minh peer rồi chuyển principal hoặc assertion đến backend qua kênh được bảo vệ. Backend chỉ tin thông tin đó nếu:

- Kết nối backend xác thực gateway.
- Header hoặc metadata do client bên ngoài gửi đã bị loại bỏ hoặc ghi đè.
- Gateway chỉ chuyển principal sau khi xác minh đầy đủ.
- Thông tin chuyển tiếp có tính toàn vẹn và được giới hạn phạm vi.
- Backend biết rõ mức bảo đảm và ngữ cảnh mà gateway đã xác minh.

Nếu backend nhận một header như \`X-Client-Identity\` từ bất kỳ nguồn nào mà không xác thực gateway, kẻ tấn công có thể tự khai danh tính. Header không thay thế bằng chứng mTLS.

### mTLS giữa các hop

Một gateway có thể thiết lập mTLS riêng với backend. Trong kết nối đó, backend xác thực gateway như peer trực tiếp. Điều này bảo vệ kênh và xác minh gateway, nhưng không tự chứng minh danh tính client ban đầu. Nếu cần giữ danh tính client gốc, phải có cơ chế chuyển tiếp danh tính được xác thực và được ủy quyền rõ ràng.

## 12. Delegation và danh tính người dùng cuối

Một workload có thể gọi dịch vụ thay mặt cho người dùng. Khi đó cần phân biệt:

- **Workload identity:** dịch vụ hoặc tiến trình nào đang mở kết nối.
- **End-user identity:** người dùng cuối nào khởi tạo hành động.
- **Delegation context:** workload được phép thực hiện hành động thay mặt người dùng trong phạm vi nào.

mTLS thường xác thực workload peer. Nó không tự chứng minh người dùng cuối. Nếu nghiệp vụ cần danh tính người dùng, hệ thống phải dùng cơ chế xác thực hoặc token/assertion riêng, có issuer, audience, thời hạn, chữ ký và quyền được kiểm tra.

Ví dụ, một API gateway xác thực workload A bằng mTLS, đồng thời nhận token người dùng U. Dịch vụ phía sau cần xác minh token hoặc tin cậy một assertion do gateway phát hành theo hợp đồng bảo mật. Quyết định có thể xét cả workload A, user U, hành động và tài nguyên. Không được coi chứng chỉ workload A là bằng chứng rằng người dùng U đã xác thực.

Delegation cần giới hạn:

- Ai được phép hành động thay mặt ai?
- Hành động nào được ủy quyền?
- Tài nguyên hoặc tenant nào nằm trong phạm vi?
- Thời hạn ủy quyền là bao lâu?
- Có được ủy quyền tiếp (delegation onward) không?
- Làm sao thu hồi hoặc giới hạn khi người dùng hay workload bị vô hiệu hóa?

## 13. Mô hình điểm thực thi và điểm quyết định chính sách

Trong kiến trúc phân quyền, có thể tách:

- **Policy Enforcement Point (PEP):** thành phần chặn hoặc cho request đi tiếp dựa trên quyết định.
- **Policy Decision Point (PDP):** thành phần đánh giá policy và trả kết quả.
- **Policy Information Point (PIP):** cung cấp thuộc tính hoặc dữ liệu ngữ cảnh.
- **Policy Administration Point (PAP):** nơi quản trị và thay đổi chính sách.

Các thành phần này có thể nằm trong một ứng dụng hoặc được tách thành dịch vụ riêng. Dù tổ chức thế nào, cần xác định rõ ai xác thực peer, ai tạo principal, ai đưa ra quyết định và ai thực thi.

Luồng tham khảo:

\`\`\`text
mTLS handshake
     |
     v
Xác minh peer certificate
     |
     v
Principal đã xác minh
     |
     v
Request: action + resource + context
     |
     v
PEP ----> PDP ----> PIP / policy data
 |             |
 |             v
 |       Allow / Deny
 v
Thực thi hoặc từ chối
\`\`\`

Không nên để thành phần không có đủ thông tin hoặc không có thẩm quyền tự suy diễn quyết định. Nếu PDP không khả dụng, PEP phải có chính sách dự phòng rõ ràng. Với thao tác nhạy cảm, mặc định an toàn thường là từ chối khi không thể xác định quyền; ngoại lệ về tính sẵn sàng cần được phê duyệt và giới hạn.

## 14. Ghi nhật ký và khả năng truy vết

Để điều tra và kiểm toán, cần ghi nhận riêng kết quả xác thực và kết quả phân quyền.

Một sự kiện hữu ích có thể bao gồm:

- Thời điểm và mã request/trace.
- Danh tính peer hoặc principal đã xác minh.
- Issuer hoặc miền tin cậy được dùng.
- Định danh chứng chỉ hoặc fingerprint công khai cần thiết.
- Kết quả xác thực và lý do thất bại nếu có.
- Action và resource được yêu cầu.
- Tenant hoặc phạm vi dữ liệu liên quan.
- Quyết định authorization và phiên bản policy.
- PEP/PDP hoặc thành phần thực thi.
- Kết quả xử lý cuối cùng.

Không ghi khóa riêng, mật khẩu, token bí mật hoặc dữ liệu xác thực nhạy cảm. Nếu cần liên kết sự kiện với chứng chỉ, dùng định danh công khai hoặc mã tham chiếu phù hợp theo chính sách.

Log cần giúp phân biệt các trường hợp:

- Handshake thất bại vì chứng chỉ không hợp lệ.
- Handshake thành công nhưng principal không được ánh xạ.
- Principal hợp lệ nhưng policy từ chối.
- Policy cho phép nhưng thao tác thất bại vì lỗi nghiệp vụ hoặc hệ thống.

Nếu chỉ ghi “mTLS failed” hoặc “access denied”, việc điều tra sẽ khó xác định lỗi nằm ở trust, identity mapping hay authorization.

## 15. Ví dụ end-to-end: workload đối tác gọi API

Giả sử miền A cung cấp API nhận dữ liệu đối soát. Miền B có hai workload: một workload gửi dữ liệu và một workload đọc báo cáo.

**Bước 1 — Xác thực kết nối**

Workload gửi dữ liệu của B mở mTLS đến A và trình client certificate. A xác minh đường dẫn, trạng thái, mục đích client authentication, SAN và bằng chứng kiểm soát khóa. Nếu đạt, A xác định principal:

\`\`\`text
partner-b/reconciliation-writer
\`\`\`

**Bước 2 — Xác định request**

Request yêu cầu:

\`\`\`text
action: reconciliation.submit
resource: tenant-42/reconciliation-batch
environment: production
\`\`\`

**Bước 3 — Đánh giá policy**

A kiểm tra principal có được phép gửi dữ liệu cho tenant 42 ở production không. Nếu principal chỉ được phép gửi cho tenant 17, request bị từ chối dù handshake hoàn toàn hợp lệ.

**Bước 4 — Ghi nhận**

A ghi nhận principal, action, resource, policy version và quyết định. Log không chứa khóa riêng hoặc bí mật của workload.

**Bước 5 — Thay đổi quyền**

Nếu đối tác kết thúc hợp đồng, A có thể vô hiệu hóa principal ngay trong authorization store, chặn request mới và yêu cầu B thu hồi chứng chỉ. Việc chặn quyền không cần chờ đến khi chứng chỉ hết hạn hoặc CRL tiếp theo được tải.

Ví dụ này cho thấy mTLS xác minh workload; policy quyết định workload được phép làm gì.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
|---|---|---|
| Coi handshake thành công là đã được cấp quyền | Peer có thể truy cập mọi tài nguyên | Đánh giá authorization theo action và resource |
| Cấp cùng quyền cho mọi chứng chỉ của một CA | Quyền quá rộng và khó thu hồi theo chủ thể | Ánh xạ SAN/profile sang principal riêng |
| Dùng chứng chỉ workload để suy ra người dùng cuối | Quy trách nhiệm sai và bỏ qua xác thực người dùng | Xác minh user identity hoặc delegation riêng |
| Chỉ kiểm tra quyền lúc mở kết nối | Quyền cũ còn hiệu lực trên kết nối lâu dài | Kiểm tra theo request hoặc cache có hạn |
| Dùng CN hoặc header tự khai làm principal | Có thể giả mạo danh tính | Dùng định danh được xác minh và kênh chuyển tiếp tin cậy |
| Tin CA mà không giới hạn namespace/profile | Chấp nhận chứng chỉ ngoài mục đích | Giới hạn CA, EKU, SAN và policy |
| Bỏ qua tenant/resource trong policy | Rò rỉ dữ liệu giữa tenant | Kiểm tra quyền trên từng resource |
| Cho proxy chuyển header danh tính không kiểm soát | Client có thể giả danh người khác | Strip header ngoài, xác thực proxy và bảo vệ assertion |
| Không vô hiệu hóa principal khi đối tác rời đi | Chứng chỉ còn hạn tiếp tục được dùng | Offboarding, chặn quyền và thu hồi credential |
| Không ghi riêng authn và authz | Khó điều tra nguyên nhân từ chối | Log từng giai đoạn với mã tương quan |
| Cho phép mặc định khi PDP lỗi | Bypass policy khi hệ thống gặp sự cố | Quy định fail-safe và giới hạn ngoại lệ |

## 17. Ma trận kiểm thử xác thực và phân quyền

Kiểm thử phải chứng minh rằng xác thực và phân quyền là hai bước độc lập, đồng thời kiểm tra ranh giới giữa chúng.

| Tình huống | Kết quả handshake | Kết quả authorization mong đợi |
|---|---|---|
| Chứng chỉ hợp lệ, principal có quyền | Thành công | Cho phép hành động trong phạm vi |
| Chứng chỉ không được tin cậy | Thất bại | Không tạo request có principal đã xác minh |
| Không trình client certificate khi mTLS bắt buộc | Thất bại | Không cho truy cập chức năng yêu cầu mTLS |
| Chứng chỉ hợp lệ nhưng SAN ngoài namespace | Thất bại xác minh định danh | Không tạo principal được tin cậy |
| Chứng chỉ hợp lệ nhưng principal không tồn tại hoặc đã bị vô hiệu hóa | TLS có thể xác minh mật mã, mapping/policy từ chối | Từ chối |
| Principal hợp lệ nhưng không có quyền trên action | Thành công | Từ chối action |
| Principal có quyền đọc nhưng yêu cầu xóa | Thành công | Từ chối vì sai action |
| Principal có quyền trên tenant A nhưng yêu cầu tenant B | Thành công | Từ chối vì sai resource scope |
| Principal thuộc môi trường test gọi production | Thành công nếu chứng chỉ được tin cho kết nối | Từ chối theo môi trường |
| Chứng chỉ bị thu hồi | Thất bại theo chính sách trạng thái | Không cho truy cập |
| Chứng chỉ còn hạn nhưng đối tác đã bị offboard | Handshake có thể còn hợp lệ nếu trust chưa gỡ | Chặn principal và xử lý trust/credential |
| Quyền thay đổi khi kết nối đang mở | Handshake ban đầu thành công | Request sau thay đổi phải theo policy mới |
| PDP không khả dụng | Handshake có thể thành công | PEP xử lý theo fail-safe policy, không tự cho phép |
| Proxy chuyển principal đã xác minh | Backend xác thực gateway và metadata | Chỉ chấp nhận principal từ nguồn được tin |
| Client gửi header giả danh principal | Handshake của client không chứng minh header đó | Header bị loại bỏ hoặc bỏ qua |
| Session được resume | Có thể dựa trên trạng thái xác thực trước đó theo TLS | Vẫn áp dụng chính sách phiên và quyền hiện tại |

### Kiểm thử âm tính là bắt buộc

Không chỉ kiểm tra trường hợp chứng chỉ hợp lệ và request được phép. Cần có các trường hợp chứng chỉ hợp lệ nhưng request bị từ chối. Đây là cách chứng minh hệ thống không nhầm authentication với authorization.

Cũng cần kiểm tra trường hợp handshake thất bại để chắc chắn ứng dụng không tiếp tục xử lý request bằng một danh tính mặc định hoặc một header do peer tự khai.

## 18. Checklist thiết kế và vận hành

Trước khi đưa mTLS vào môi trường thật, hãy xác nhận:

1. mTLS có thực sự bắt buộc ở listener và peer được yêu cầu trình chứng chỉ khi cần.
2. Trust anchor, path validation, mục đích chứng chỉ và định danh peer được kiểm tra đầy đủ.
3. Bằng chứng kiểm soát khóa riêng được xác minh trong handshake.
4. Danh tính chứng chỉ được ánh xạ sang principal ổn định, có nguồn và namespace rõ.
5. Không dùng issuer đơn lẻ để cấp cùng quyền cho mọi chứng chỉ.
6. Authorization xét principal, action, resource và context.
7. Quyền được giới hạn theo tenant, môi trường và mục đích.
8. Kết nối lâu dài và session resumption không giữ quyết định quyền vô thời hạn.
9. Thu hồi chứng chỉ và vô hiệu hóa quyền được xử lý như hai thao tác liên quan nhưng riêng biệt.
10. Proxy hoặc TLS terminator có trách nhiệm xác minh và chuyển tiếp danh tính rõ ràng.
11. Danh tính người dùng cuối và delegation được xác minh riêng khi nghiệp vụ yêu cầu.
12. PEP/PDP có hành vi xác định khi policy service không sẵn sàng.
13. Log phân biệt xác thực, ánh xạ principal và quyết định phân quyền.
14. Kiểm thử có các trường hợp handshake thành công nhưng authorization thất bại.
15. Có quy trình thay đổi quyền, offboarding, thu hồi và rà soát định kỳ.

## Kết luận

mTLS xác minh peer trong handshake bằng chứng chỉ, đường dẫn tin cậy và bằng chứng kiểm soát khóa riêng. Kết quả là một danh tính peer được xác minh trong phạm vi trust policy. Nó không tự cấp quyền truy cập tài nguyên.

Sau handshake, hệ thống cần ánh xạ chứng chỉ sang principal ổn định, rồi đánh giá từng hành động trên từng tài nguyên theo chính sách và ngữ cảnh. Quyền có thể thay đổi trong khi kết nối vẫn mở; vì vậy, authorization cần được kiểm tra hoặc làm mới theo thời hạn phù hợp. Khi tách rõ xác thực, ánh xạ danh tính, phân quyền và thực thi, mTLS trở thành nền tảng xác thực peer đáng tin cậy mà không biến việc có chứng chỉ hợp lệ thành quyền truy cập không giới hạn.
