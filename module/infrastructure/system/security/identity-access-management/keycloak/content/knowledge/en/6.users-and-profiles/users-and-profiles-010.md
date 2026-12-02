# Impersonation cùng yêu cầu kiểm soát, truy vết

Impersonation cho phép một quản trị viên được cấp quyền bắt đầu phiên làm việc dưới danh tính của một người dùng khác. Trong nền tảng quản lý danh tính tập trung như Keycloak, đây là công cụ mạnh để hỗ trợ người dùng và điều tra lỗi phân quyền. Đồng thời, nó tạo ra một đường đi đặc quyền: nhân viên hỗ trợ có thể truy cập ứng dụng bằng quyền của người dùng đích mà không biết mật khẩu của họ.

Vì Keycloak phục vụ nhiều client, giao thức OIDC/SAML và có thể nhiều tenant, tác động của một lần impersonation thường vượt ra ngoài màn hình quản trị người dùng. Thiết kế phải trả lời ba câu hỏi xuyên suốt: **ai được phép làm thay ai, được làm những gì và chứng minh được điều đó bằng bằng chứng nào**.

Sau bài này, người học có thể:

- Phân biệt impersonation với đăng nhập thông thường và các cơ chế ủy quyền khác.
- Thiết kế quyền quản trị và phạm vi người dùng đích theo nguyên tắc tối thiểu.
- Xây dựng quy trình hỗ trợ có giới hạn thời gian, ranh giới tenant và hành động bị cấm.
- Liên kết sự kiện từ Keycloak, quy trình phê duyệt và ứng dụng để truy vết người thao tác thật.
- Xử lý phiên còn hiệu lực, sự cố lạm dụng và yêu cầu kiểm toán.

## 1. Hiểu đúng danh tính của phiên impersonation

Giả sử nhân viên hỗ trợ `support-anna` cần kiểm tra vì sao `user-minh` không mở được trang báo cáo. Sau khi impersonate, ứng dụng có thể nhận một phiên đăng nhập mang danh tính `user-minh`, với những role, group và thông tin hồ sơ liên quan đến người dùng này.

Điều đó không có nghĩa Minh vừa đăng nhập bằng mật khẩu, vừa hoàn thành MFA hay đồng ý để Anna thực hiện mọi giao dịch. Cơ sở để tạo phiên là đặc quyền quản trị của Anna. Nếu ứng dụng chỉ nhìn danh tính người dùng đích, ứng dụng có thể không phân biệt được phiên hỗ trợ với phiên do Minh trực tiếp tạo.

| Khía cạnh | Đăng nhập của người dùng | Phiên impersonation |
|---|---|---|
| Người thao tác thực tế | Thường là chính người dùng | Quản trị viên hoặc nhân viên hỗ trợ |
| Danh tính nghiệp vụ tại ứng dụng | Người đăng nhập | Thường là người dùng đích |
| Bằng chứng xác thực | Luồng đăng nhập đã cấu hình cho người dùng | Đặc quyền và phiên quản trị cho phép impersonation |
| Quyền tại ứng dụng | Quyền của người dùng theo chính sách ứng dụng | Có thể trở thành quyền của người dùng đích nếu ứng dụng không bổ sung hạn chế |
| Trách nhiệm truy vết | Liên kết phiên với người dùng | Phải giữ cả người thao tác thật và người dùng đích |

Một phiên có thể đăng nhập thành công nhưng không được phép thực hiện hành động tài chính, thay đổi thông tin bảo mật hoặc tải dữ liệu hàng loạt. Xác thực danh tính và cho phép hành động vẫn là hai quyết định riêng biệt.

### Không đồng nhất với các cơ chế khác

- **Ủy quyền nghiệp vụ:** người dùng chủ động cho một người khác quyền thực hiện một số công việc. Ứng dụng có thể ghi rõ “Anna thực hiện thay Minh”, cùng phạm vi và thời hạn. Impersonation quản trị không tự cung cấp mô hình ủy quyền nghiệp vụ này.
- **Service account:** danh tính máy dành cho tiến trình tự động. Không nên dùng impersonation để che giấu hoạt động tự động dưới tên một người dùng.
- **Token exchange:** cơ chế trao đổi token có các quy tắc và khả năng phụ thuộc cấu hình, phiên bản, loại luồng. Không mặc định rằng token exchange, impersonation trên Admin Console và quan hệ actor/subject trong token có cùng ngữ nghĩa.
- **Đặt lại mật khẩu:** thay đổi phương thức xác thực của người dùng. Không cần đặt lại mật khẩu hoặc yêu cầu người dùng cung cấp OTP chỉ để thực hiện hỗ trợ bằng impersonation.

Với tác vụ như chẩn đoán role, group hoặc thuộc tính hồ sơ, kiểm tra cấu hình và log có thể đã đủ. Chỉ sử dụng impersonation khi cần quan sát hành vi thực sự dưới quyền của người dùng đích.

## 2. Ranh giới tin cậy và phạm vi ảnh hưởng

Một lần impersonation liên quan đến nhiều hệ thống:

```mermaid
sequenceDiagram
    participant S as Nhân viên hỗ trợ
    participant P as Quy trình hỗ trợ và phê duyệt
    participant K as Keycloak
    participant A as Ứng dụng nghiệp vụ
    participant L as Kho bằng chứng tập trung
    S->>P: Yêu cầu theo ticket, tenant và người dùng đích
    P->>P: Kiểm tra phạm vi, phê duyệt, thời hạn
    S->>K: Thực hiện impersonation bằng quyền đã cấp
    K-->>L: Sự kiện xác thực và quản trị đã bật
    K-->>S: Thiết lập phiên theo người dùng đích
    S->>A: Mở ứng dụng bằng phiên hỗ trợ
    A->>A: Kiểm tra quyền và hạn chế hành động
    A-->>L: Ghi người dùng đích và ngữ cảnh hỗ trợ tin cậy
    S->>P: Kết thúc, xác nhận đóng phiên
    P-->>L: Lưu kết quả và liên kết bằng chứng
```

Sơ đồ thể hiện kiến trúc kiểm soát cần xây dựng. Nó không có nghĩa Keycloak mặc định đã cung cấp cổng phê duyệt, ticket, chế độ chỉ đọc hoặc truyền đầy đủ người thao tác thật đến mọi ứng dụng.

Cần phân biệt các ranh giới sau:

1. **Quyền quản trị tại Keycloak:** ai được gọi chức năng impersonation và với người dùng đích nào.
2. **Phiên SSO:** phiên được tạo có thể được sử dụng để đăng nhập vào những client nào.
3. **Quyền tại ứng dụng/API:** ứng dụng cho phép người dùng đích làm gì và có nhận diện được phiên hỗ trợ không.
4. **Dữ liệu và tenant:** role, group, thuộc tính tenant và các bộ lọc dữ liệu ảnh hưởng đến tập bản ghi có thể nhìn thấy.
5. **Bằng chứng:** ai giữ liên kết giữa quản trị viên, phiên của người dùng đích, ticket và các hành động phát sinh.

Nếu chỉ kiểm soát nút Impersonate mà bỏ qua bốn ranh giới còn lại, đặc quyền vẫn có thể lan sang dữ liệu hoặc hành động ngoài phạm vi hỗ trợ.

## 3. Cấp quyền impersonation theo nguyên tắc tối thiểu

### Quyền quản trị là một nhóm quyền riêng

Trong mô hình quản trị Keycloak, role `impersonation` của client quản trị `realm-management` là quyền nhạy cảm cần xem xét. Quyền xem hoặc tìm người dùng cũng có thể cần cho luồng thao tác trên Admin Console, nhưng không nên cấp cả nhóm quyền quản lý người dùng chỉ để tiện tìm kiếm.

Cơ chế fine-grained admin permissions có thể cho phép kiểm soát quản trị chi tiết hơn trong các cấu hình hỗ trợ. Khả năng, tên permission/scope và thứ tự đánh giá phụ thuộc phiên bản Keycloak và mô hình quyền đang bật. Phải xác nhận chính sách thực tế bằng tài khoản thử nghiệm trước khi dùng để bảo vệ một phạm vi người dùng đích.

Một role quản trị tổng quát như `realm-admin`, hoặc quyền quản trị tương đương được thừa hưởng qua composite role, có thể làm mất ý nghĩa của giới hạn hẹp vừa cấu hình. Vì vậy, kiểm tra quyền hiệu lực phải bao gồm:

- Role gán trực tiếp cho quản trị viên.
- Role kế thừa từ group và composite role.
- Quyền quản trị từ realm quản trị hoặc tài khoản cấp cao hơn.
- Fine-grained admin permissions đang có hiệu lực.
- Các đường gọi Admin REST API ngoài giao diện quản trị.

**Ẩn nút trên giao diện không phải là kiểm soát phân quyền.** Cùng một người dùng phải bị từ chối khi gọi API trực tiếp nếu họ nằm ngoài phạm vi được cho phép.

### Tách tài khoản và trách nhiệm

Một mô hình vận hành phù hợp thường có các vai trò sau. Đây là vai trò tổ chức minh họa, không phải tên role có sẵn của Keycloak.

| Vai trò vận hành | Quyền cần thiết | Giới hạn chính |
|---|---|---|
| Nhân viên hỗ trợ thông thường | Đọc thông tin cần cho chẩn đoán | Không impersonate mặc định |
| Nhân viên hỗ trợ được nâng quyền | Impersonate theo yêu cầu đã duyệt | Đúng tenant, đúng đích, thời hạn ngắn |
| Người phê duyệt | Kiểm tra lý do và phạm vi | Không tự phê duyệt yêu cầu của mình |
| Người kiểm toán | Đọc bằng chứng đã lọc | Không có quyền tạo phiên impersonation |
| Tài khoản khẩn cấp | Khắc phục sự cố theo quy trình riêng | Theo dõi và rà soát sau khi sử dụng |

Dùng tài khoản quản trị cá nhân, có MFA và có chủ sở hữu rõ ràng. Tài khoản dùng chung làm mất khả năng xác định ai đã thực sự khởi tạo phiên. Không gán quyền impersonation thường trực cho toàn bộ nhóm helpdesk khi phần lớn công việc chỉ cần quyền đọc.

Nếu hệ thống quản lý đặc quyền hỗ trợ cấp quyền tạm thời, có thể sử dụng cơ chế đó để gán và thu hồi quyền theo thời hạn. Khi triển khai bên ngoài Keycloak, phải ghi nhận cả lần cấp, lần hết hạn và kết quả thu hồi; không mặc định Keycloak đã có sẵn quy trình này.

### Người dùng đích cần bảo vệ đặc biệt

Chính sách nên mặc định từ chối các tài khoản sau trừ khi có quy trình ngoại lệ cụ thể:

- Quản trị viên realm hoặc nền tảng.
- Tài khoản khẩn cấp và tài khoản có quyền truy cập dữ liệu đặc biệt.
- Tài khoản nội bộ dùng để vận hành hạ tầng.
- Tài khoản bị khóa hoặc đang được điều tra, nếu quy trình không cho phép truy cập tiếp.
- Người dùng ngoài tenant mà nhân viên hỗ trợ được phân công.

Không dựa hoàn toàn vào quy tắc đặt tên như tiền tố `admin-` hoặc tên group dễ thay đổi. Ràng buộc phải dựa vào định danh và quyền hiệu lực có thể kiểm chứng.

## 4. Kiểm soát tenant và client

### Tenant tách bằng realm

Khi mỗi tenant có realm riêng, cần gắn quyền hỗ trợ với realm được phép. Không cấp quyền quản trị trung tâm quá rộng chỉ để nhân viên hỗ trợ thuận tiện chuyển tenant.

Bằng chứng phải ghi realm cùng định danh người dùng. Một `username` giống nhau ở hai realm không chứng minh đó là cùng một danh tính.

### Nhiều tenant trong một realm

Nếu nhiều tenant chia sẻ realm, role hoặc group của tenant chưa chắc tự giới hạn quyền quản trị impersonation. Quyền nghiệp vụ của ứng dụng và quyền quản trị Keycloak là hai lớp khác nhau.

Ví dụ: Anna có group `support-tenant-a`; Minh thuộc tenant B. Nếu Anna vẫn có role impersonation rộng, tên group của Anna không tự làm Keycloak từ chối impersonate Minh. Phải có chính sách quản trị thực sự giới hạn người dùng đích, hoặc một kiến trúc khác loại bỏ quyền trực tiếp đi vòng qua cổng hỗ trợ.

Một cổng hỗ trợ kiểm tra tenant nhưng vẫn để nhân viên giữ quyền impersonation rộng qua Admin REST API không tạo ra ranh giới bảo vệ đầy đủ. Cần đồng bộ kiểm soát ở nơi thực thi đặc quyền, đồng thời kiểm thử đường gọi trực tiếp.

### Một người dùng có thể mở nhiều ứng dụng

Một phiên SSO dưới danh tính người dùng đích có thể giúp truy cập các client mà người dùng đó được phép dùng, tùy cấu hình và chính sách từng client. Việc ticket chỉ ghi “hỗ trợ ứng dụng báo cáo” không tự giới hạn phiên vào ứng dụng báo cáo.

Nếu tổ chức yêu cầu phiên hỗ trợ chỉ vào một client, phải thiết kế và kiểm chứng ràng buộc đó. Có thể cần một luồng hỗ trợ riêng hoặc cơ chế cấp quyền riêng của ứng dụng. Không coi client scope trong token là danh sách giới hạn duy nhất cho mọi ứng dụng mà phiên SSO có thể đăng nhập.

## 5. Quy trình thực hiện một phiên hỗ trợ

### Bước 1: Xác định nhu cầu và bằng chứng ban đầu

Ticket cần nêu rõ lỗi, tenant, ứng dụng, người dùng đích, khoảng thời gian dự kiến và lý do phải dùng impersonation. Ưu tiên định danh ổn định của người dùng thay vì chỉ tên hiển thị hoặc email.

Trước khi mở phiên, kiểm tra xem lỗi đã có thể giải thích bằng role mapping, group, thuộc tính hồ sơ, policy ứng dụng hoặc log từ lần đăng nhập của người dùng hay chưa. Impersonation không tái hiện đầy đủ mọi lỗi của luồng đăng nhập gốc.

Ví dụ, một lỗi chỉ xuất hiện khi đăng nhập qua nhà cung cấp danh tính liên kết, yêu cầu MFA hoặc required action có thể không xuất hiện trong phiên impersonation. Kết quả “nhân viên hỗ trợ vào được” không chứng minh luồng đăng nhập thực của người dùng hoạt động bình thường.

### Bước 2: Xác minh người thao tác và phê duyệt

Yêu cầu nhân viên dùng tài khoản quản trị cá nhân, đã hoàn thành phương thức xác thực mạnh theo chính sách. Xác minh phạm vi được duyệt bao gồm cả tenant và người dùng đích.

MFA của quản trị viên bảo vệ đường cấp đặc quyền. Nó không chứng minh người dùng đích đã vừa hoàn thành MFA. Các hệ thống nghiệp vụ không được suy ra điều đó chỉ từ việc phiên được tạo thành công.

### Bước 3: Chuẩn bị môi trường thao tác

Dùng browser profile dành riêng cho hỗ trợ để hạn chế trộn cookie giữa công việc cá nhân, quản trị và người dùng đích. Mở tab mới thường vẫn dùng cùng cookie của profile, vì vậy không bảo đảm tách phiên.

Tùy việc quản trị viên và người dùng đích có cùng realm, luồng impersonation có thể thay thế hoặc ảnh hưởng phiên trình duyệt đang dùng. Nhân viên cần xác nhận danh tính hiện tại trước mỗi thao tác quan trọng và đăng nhập lại tài khoản quản trị khi cần. Không cho rằng hai tab tương ứng với hai danh tính độc lập.

### Bước 4: Tạo phiên và xác nhận đích

Trên các phiên bản cung cấp chức năng tương ứng, quản trị viên được cấp quyền có thể dùng thao tác Impersonate trên Admin Console. Admin REST API có tài nguyên quản trị cho thao tác này, với dạng đường dẫn:

```http
POST /admin/realms/{realm}/users/{user-id}/impersonation
Authorization: Bearer <admin-access-token>
```

Đây là đường đi quản trị nhạy cảm. Ví dụ trên chỉ minh họa tài nguyên, không phải hướng dẫn lưu token trong script hay cơ chế tích hợp backend hoàn chỉnh. Kết quả của luồng impersonation quản trị thường liên quan đến thiết lập phiên trình duyệt và chuyển hướng; không mặc định response chứa access token của người dùng đích để sử dụng như một API cấp token thông thường.

Sau khi tạo phiên, xác nhận ít nhất realm, tenant, định danh người dùng đích và ứng dụng đang mở. Không chỉ nhìn tên hiển thị vì có thể có nhiều người dùng trùng tên.

### Bước 5: Thao tác trong phạm vi đã duyệt

Thực hiện bước tái hiện lỗi đã xác định. Chỉ thu thập bằng chứng cần cho việc hỗ trợ; tránh sao chép dữ liệu cá nhân hoặc chụp toàn bộ màn hình chứa thông tin ngoài phạm vi.

Nếu đang điều tra lỗi phân quyền, không đồng thời sửa role hoặc group rồi tiếp tục dùng kết quả của phiên cũ như một phép kiểm tra sạch. Thay đổi quyền có thể cần phiên hoặc token mới để được phản ánh đầy đủ. Ghi rõ thời điểm thay đổi và làm mới ngữ cảnh theo thiết kế hệ thống.

### Bước 6: Đóng phiên và kết thúc quyền tạm thời

Kết thúc phiên của người dùng đích theo phạm vi cần thiết, đóng phiên ứng dụng hỗ trợ và xác nhận quyền tạm thời đã bị thu hồi. Ghi kết quả hỗ trợ vào ticket cùng liên kết đến bằng chứng.

Ba việc sau khác nhau:

- Thu hồi quyền để nhân viên không tạo thêm phiên impersonation.
- Kết thúc phiên Keycloak đã được tạo.
- Vô hiệu hóa hoặc chờ hết hạn token và phiên riêng mà ứng dụng đã nhận.

Chỉ thực hiện việc thứ nhất không bảo đảm hai việc còn lại đã xảy ra. Các API xác minh JWT cục bộ có thể tiếp tục chấp nhận access token chưa hết hạn nếu không có cơ chế thu hồi bổ sung phù hợp. Ứng dụng cũng có thể duy trì cookie phiên riêng sau khi nhận kết quả đăng nhập từ Keycloak.

## 6. Hạn chế hành động tại ứng dụng

### “Chỉ đọc” cần được thực thi ở backend

Keycloak không tự chuyển toàn bộ ứng dụng thành chế độ chỉ đọc khi người dùng được impersonate. Nếu ứng dụng nhận cùng danh tính và quyền của người dùng đích, các API ghi dữ liệu vẫn có thể hoạt động.

Chế độ hỗ trợ chỉ đọc cần một thiết kế mà backend nhận diện được ngữ cảnh đáng tin cậy và thực thi hạn chế tại mọi đường ghi. Một banner hoặc nút bị vô hiệu hóa trên giao diện chỉ giúp người thao tác nhận biết; nó không chặn được request trực tiếp.

Các hành động nên được đánh giá riêng gồm:

| Nhóm hành động | Chính sách thường phù hợp cho phiên hỗ trợ |
|---|---|
| Xem cấu hình và thông tin không nhạy cảm | Cho phép khi nằm trong phạm vi ticket |
| Xem dữ liệu cá nhân | Chỉ cho phép dữ liệu cần thiết, có audit |
| Xuất dữ liệu hàng loạt | Từ chối mặc định hoặc yêu cầu quy trình riêng |
| Đổi email, mật khẩu, MFA, phương thức khôi phục | Từ chối trong phiên hỗ trợ thông thường |
| Gán quyền, thêm người dùng, tạo API key | Từ chối hoặc tách sang thao tác quản trị riêng |
| Thanh toán, phê duyệt, ký số, giao dịch không thể đảo ngược | Yêu cầu chính sách riêng và bằng chứng từ chủ thể có thẩm quyền |

Mục tiêu là tránh biến một lần hỗ trợ thành đường chiếm quyền lâu dài. Ví dụ, tạo API key dưới danh tính người dùng đích có thể duy trì truy cập sau khi phiên impersonation đã kết thúc.

### Truyền ngữ cảnh hỗ trợ phải có nguồn tin cậy

Ứng dụng không nên tin một header như `X-Impersonator`, tham số URL `support=true` hoặc giá trị do trình duyệt tự gửi để xác định người thao tác thật. Kẻ tấn công có thể giả mạo, xóa hoặc thay đổi những dữ liệu này.

Nếu ứng dụng cần nhận diện phiên hỗ trợ, tổ chức phải thiết kế cách truyền bằng chứng có thể xác minh, chẳng hạn ngữ cảnh được ký từ một thành phần tin cậy hoặc liên kết phiên ở backend. Mọi giải pháp phải xác định được:

- Ai có quyền phát hành ngữ cảnh.
- Ngữ cảnh ràng buộc với người dùng đích, realm, tenant, client và phiên nào.
- Thời hạn và cách chống sử dụng lại ngoài phiên được duyệt.
- Cách phát hiện ngữ cảnh thiếu, hết hạn hoặc không khớp.
- Chính sách khi xác minh thất bại.

Không mặc định token OIDC hoặc assertion SAML thông thường luôn có claim chuẩn thể hiện quản trị viên đã impersonate. Nếu thêm mapper, extension hoặc cơ chế tích hợp riêng, cần kiểm tra dữ liệu thực sự phát hành và chữ ký tại phía nhận. Không tự thêm một claim tên `act` rồi cho rằng mọi hệ thống đã hiểu đúng ngữ nghĩa actor của nó.

## 7. Thiết kế truy vết từ Keycloak đến hành động nghiệp vụ

### Phải lưu hai danh tính

Một audit record hữu ích cần phân biệt:

- **Actor:** người thực hiện thao tác, ví dụ quản trị viên `support-anna`.
- **Subject:** người dùng đích mà ứng dụng đang đại diện, ví dụ `user-minh`.

Chỉ ghi `subject=user-minh` sẽ khiến hành động hỗ trợ bị quy nhầm cho Minh. Chỉ ghi Anna đã bấm Impersonate cũng chưa chứng minh Anna đã làm gì sau đó trong ứng dụng.

Tùy phiên bản và loại sự kiện, Keycloak có thể ghi thông tin liên quan đến người impersonate trong sự kiện hoặc ngữ cảnh phiên. Không suy ra rằng mọi log ứng dụng hoặc mọi token đều tự mang các thông tin đó. Cần kiểm tra nơi lưu, thời hạn giữ và cách liên kết thực tế trong môi trường triển khai.

### Ba nguồn bằng chứng bổ sung cho nhau

1. **Quy trình hỗ trợ:** ticket, lý do, người phê duyệt, phạm vi, thời hạn cấp quyền.
2. **Keycloak:** sự kiện tạo phiên, thao tác quản trị liên quan, kết quả thành công hoặc thất bại và các định danh có sẵn.
3. **Ứng dụng/API:** request, hành động nghiệp vụ, tài nguyên bị tác động, kết quả và ngữ cảnh hỗ trợ đã xác minh.

Bật và cấu hình lưu user events, admin events cùng cơ chế xuất log theo yêu cầu triển khai. Hai loại sự kiện có mục đích khác nhau; không chỉ bật một loại rồi mặc định đã đủ bằng chứng cho toàn bộ chuỗi hành động.

Việc lưu representation chi tiết cho admin events cần được đánh giá vì payload có thể chứa dữ liệu cá nhân hoặc thông tin nhạy cảm. Không bật ghi toàn bộ payload một cách thiếu chọn lọc chỉ để tiện điều tra.

### Ví dụ bản ghi audit đã chuẩn hóa

Mẫu sau là schema nội bộ minh họa sau khi hệ thống tập hợp bằng chứng. Đây không phải cấu trúc JSON mà Keycloak bảo đảm phát hành nguyên bản.

```json
{
  "audit_event_id": "audit-7d32",
  "event_type": "support.impersonation.started",
  "occurred_at": "2026-06-18T08:15:30Z",
  "actor": {
    "realm": "operations",
    "user_id": "admin-41"
  },
  "subject": {
    "realm": "tenant-a",
    "user_id": "user-928"
  },
  "tenant_id": "tenant-a",
  "support_session_id": "support-session-802",
  "ticket_id": "SUP-2048",
  "approved_by": "approver-17",
  "approved_until": "2026-06-18T08:30:00Z",
  "source_event_reference": "keycloak-event-reference-63",
  "result": "success"
}
```

Các định danh có tiền tố dễ đọc chỉ phục vụ ví dụ. Trong thực tế, lưu định danh ổn định do hệ thống cấp và lấy tham chiếu sự kiện từ dữ liệu thật. Không tự suy đoán hoặc bịa quan hệ giữa hai phiên chỉ vì timestamp gần nhau.

Một audit record nghiệp vụ tiếp theo có thể tham chiếu `support_session_id`, subject, hành động `report.view`, tài nguyên và kết quả. Nếu chưa có cơ chế liên kết chắc chắn từ ứng dụng, phải ghi nhận khoảng trống đó thay vì khẳng định đã xác định actor cho từng request.

### Dữ liệu nên ghi và dữ liệu không nên ghi

| Nên ghi khi có cơ sở hợp lệ | Không đưa vào audit log |
|---|---|
| Định danh actor và subject, realm, tenant | Mật khẩu, OTP, mã khôi phục |
| Thời điểm, kết quả, ticket, phạm vi duyệt | Access token, refresh token, cookie phiên |
| Client, action, resource ID cần thiết | Nội dung hồ sơ đầy đủ nếu không phục vụ điều tra |
| Tham chiếu phiên và sự kiện từ nguồn tin cậy | Header Authorization hoặc toàn bộ request thiếu lọc |
| Lý do từ chối và thay đổi quyền đặc quyền | Dữ liệu nhạy cảm chỉ để “phòng khi cần” |

Đồng bộ thời gian, dùng UTC cho các nguồn log và bảo vệ đường chuyển log. Kho bằng chứng cần kiểm soát truy cập, chính sách lưu giữ và khả năng phát hiện sửa/xóa. Quản trị viên có quyền impersonation không nên đồng thời có khả năng xóa toàn bộ bằng chứng về hoạt động của mình.

## 8. Cảnh báo và xử lý lạm dụng

Các tín hiệu sau có thể hữu ích cho hệ thống giám sát:

- Tạo phiên impersonation ngoài thời hạn được duyệt hoặc không có ticket tương ứng.
- Một actor impersonate nhiều người dùng trong thời gian ngắn.
- Người dùng đích thuộc tenant khác hoặc là tài khoản đặc quyền.
- Lần từ chối lặp lại khi thử người dùng đích ngoài phạm vi.
- Có hoạt động xuất dữ liệu, đổi phương thức khôi phục hoặc tạo thông tin xác thực mới sau khi impersonation bắt đầu.
- Quyền impersonation được gán rồi dùng ngay, đặc biệt từ địa chỉ hoặc thiết bị bất thường.

Ngưỡng cảnh báo phải phù hợp quy mô hỗ trợ. Số lần nhiều không tự chứng minh có tấn công, nhưng là tín hiệu cần kiểm tra cùng lịch trực, ticket và dữ liệu ứng dụng.

Khi nghi ngờ lạm dụng:

1. Bảo toàn log và bằng chứng trước khi thực hiện các thay đổi có thể làm mất ngữ cảnh.
2. Thu hồi quyền tạo phiên mới và cô lập tài khoản quản trị nếu cần.
3. Xác định các phiên người dùng đích và phiên ứng dụng liên quan để kết thúc theo phạm vi phù hợp.
4. Đánh giá token đã phát hành, thời hạn còn lại và cơ chế vô hiệu hóa mà từng ứng dụng hỗ trợ.
5. Tìm hành động tạo quyền hoặc thông tin xác thực bền vững, như API key hoặc thay đổi MFA.
6. Xác định dữ liệu bị truy cập hoặc thay đổi, thông báo theo quy trình và khắc phục nguyên nhân.

Không kết luận sự cố đã được chặn chỉ vì nút Impersonate không còn xuất hiện. Phiên cũ hoặc quyền truy cập do ứng dụng phát hành có thể vẫn tồn tại.

## 9. Ma trận kiểm chứng trước khi đưa vào vận hành

Kiểm chứng cần bao gồm các trường hợp bị từ chối và hành vi sau khi thu hồi. Bảng dưới là tiêu chí cho một thiết kế kiểm soát, không khẳng định tất cả đều có sẵn trong cấu hình Keycloak mặc định.

| Tình huống | Kết quả mong đợi |
|---|---|
| Nhân viên chỉ có quyền đọc yêu cầu impersonation | Bị từ chối ở nơi thực thi quyền |
| Nhân viên tenant A chọn người dùng tenant B | Bị từ chối bằng cả UI và API trực tiếp |
| Người dùng đích là quản trị viên bị bảo vệ | Bị từ chối, có bằng chứng phù hợp |
| Yêu cầu đúng người nhưng đã hết thời hạn phê duyệt | Không tạo được phiên mới |
| Có composite role mở rộng ngoài dự kiến | Phát hiện trong kiểm tra quyền hiệu lực |
| Phiên hỗ trợ gọi API ghi bị cấm | Backend từ chối, không chỉ ẩn nút |
| Trình duyệt tự gửi header mạo danh actor | Không được tin để gán trách nhiệm |
| Thu hồi quyền impersonation khi phiên đang hoạt động | Xác định riêng khả năng tạo mới và hiệu lực phiên cũ |
| Kết thúc phiên Keycloak nhưng ứng dụng giữ cookie riêng | Hành vi được quan sát và có biện pháp xử lý |
| Mở một client khác bằng cùng phiên SSO | Phù hợp chính sách phạm vi đã thiết kế |
| Đăng nhập qua OIDC và ứng dụng SAML | Mỗi tích hợp có bằng chứng và hạn chế tương ứng |
| Hệ thống thu thập log bị gián đoạn | Có cảnh báo và chính sách xử lý phiên hỗ trợ rõ ràng |

Với các hành động nhạy cảm cần chứng minh actor, có thể chọn không cho bắt đầu phiên mới khi không ghi được bằng chứng bắt buộc. Đây là quyết định vận hành cần thiết kế rõ về độ sẵn sàng, không phải giả định rằng Keycloak mặc định từ chối khi hệ thống log bên ngoài gặp lỗi.

## 10. Tình huống áp dụng

Một doanh nghiệp dùng một realm cho ba tenant và một client báo cáo. Nhân viên hỗ trợ cần tái hiện lỗi không nhìn thấy báo cáo của người dùng tenant A.

Thiết kế chưa đủ chặt là gán role impersonation rộng cho cả helpdesk, nhắc nhân viên chỉ hỗ trợ tenant của mình và lưu duy nhất log đăng nhập của người dùng đích. Thiết kế đó tạo ra hai khoảng trống: nhân viên vẫn có thể chọn người dùng tenant B, và các lần xem báo cáo có thể chỉ mang tên người dùng đích.

Một thiết kế phù hợp hơn cần xác định rõ ranh giới người dùng đích tại nơi kiểm tra đặc quyền, cấp quyền theo thời hạn, giữ liên kết actor–subject với ticket và kiểm soát hành động trên backend. Nếu chưa thể giới hạn đích một cách đáng tin cậy trong mô hình hiện tại, không nên coi cổng giao diện hỗ trợ là biện pháp thay thế. Có thể phải thay đổi mô hình phân tách tenant hoặc xây dựng một chức năng hỗ trợ ở ứng dụng có quyền hạn hẹp hơn.

Sau phiên hỗ trợ, nhóm vận hành cần chứng minh được Anna đã mở phiên cho Minh thuộc tenant A theo ticket nào, vào thời điểm nào, ứng dụng ghi nhận những hành động nào và quyền/phiên đã được đóng ra sao. Nếu chỉ chứng minh được Minh có một lần đăng nhập thành công, yêu cầu truy vết vẫn chưa đạt.

## 11. Các nguyên tắc cần ghi nhớ

- Impersonation là đặc quyền tạo phiên dưới danh tính người khác; phải quản trị như một đường truy cập đặc quyền.
- Quyền của người dùng đích có thể rất rộng, nên giới hạn người khởi tạo chưa đủ để giới hạn hậu quả.
- MFA của quản trị viên không phải bằng chứng người dùng đích đã xác thực giao dịch.
- Ranh giới tenant, client và chế độ chỉ đọc phải được thực thi, không chỉ mô tả trong ticket hoặc giao diện.
- Muốn truy trách nhiệm phải giữ cả actor và subject, đồng thời nối được bằng chứng từ Keycloak đến ứng dụng.
- Thu hồi quyền tạo phiên, kết thúc phiên SSO và vô hiệu hóa truy cập tại ứng dụng là các công việc khác nhau.
- Cấu hình quyền và dữ liệu audit phải được kiểm chứng trên phiên bản, client và cơ chế tích hợp thực tế của hệ thống.