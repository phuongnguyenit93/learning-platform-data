# Vai trò master realm và realm dành cho ứng dụng

Keycloak dùng realm để tổ chức danh tính, client và chính sách xác thực. Trong mô hình này, `master` có vai trò đặc biệt đối với quản trị nền tảng, còn các realm do tổ chức tạo ra thường chứa danh tính và cấu hình của những ứng dụng nghiệp vụ. Phân biệt hai vai trò giúp giới hạn đặc quyền, chọn đúng issuer và xác định ai có thể thay đổi một chính sách đăng nhập.

Một ứng dụng có thể đăng nhập thành công trong nhiều cấu hình khác nhau. Tuy nhiên, cách phân chia realm cần phản ánh phạm vi tin cậy và trách nhiệm vận hành, thay vì chỉ tận dụng realm đầu tiên nhìn thấy trong Admin Console.

## 1. Realm quản lý những gì?

Một realm là không gian quản lý có các đối tượng và chính sách liên quan, bao gồm:

- Người dùng, credential do Keycloak quản lý và các liên kết danh tính.
- Client OIDC hoặc SAML.
- Role, group và quan hệ gán quyền.
- Luồng xác thực, MFA, required action và chính sách tài khoản.
- Cấu hình phiên, token và các thành phần ký hoặc xác minh theo cấu hình.
- Identity provider và nguồn người dùng liên kết.

Các đối tượng tồn tại trong ngữ cảnh realm. Một client tên `employee-portal` ở realm `workforce` không tự trở thành cùng client có tên giống nó ở realm `customers`.

Tương tự, username là một thuộc tính trong không gian danh tính. Hai tài khoản có cùng username ở hai realm không tự dùng chung credential, quyền hoặc phiên. Nếu cần liên kết danh tính giữa các realm hoặc với nguồn bên ngoài, phải thiết kế cơ chế liên kết có chủ đích.

## 2. `master` là realm phục vụ quản trị nền tảng

`master` được tạo để hỗ trợ quản trị Keycloak. Tài khoản có quyền phù hợp trong realm này có thể thực hiện các công việc ở phạm vi nền tảng, như tạo realm và quản lý những realm được cấp quyền.

Không phải mọi người dùng tồn tại trong `master` đều tự có quyền quản trị toàn bộ hệ thống. Quyền thực tế còn phụ thuộc role và quyền quản trị được gán. Tuy vậy, đây là một không gian nhạy cảm vì nó liên quan trực tiếp đến cơ chế quản trị nhiều realm.

### 2.1. Những công việc thuộc phạm vi nền tảng

Ví dụ về trách nhiệm của nhóm quản trị nền tảng:

- Cấp phát realm cho các nhóm hoặc hệ thống.
- Thiết lập và kiểm soát các danh tính quản trị phù hợp.
- Quản lý quyền có ảnh hưởng đến nhiều realm.
- Duy trì các quy tắc chung về triển khai, bảo vệ và vận hành.
- Xử lý sự cố đòi hỏi quyền cao hơn phạm vi quản trị ứng dụng.

Các thao tác hạ tầng như cấu hình database, proxy hoặc mở cổng mạng còn cần công cụ và quyền ngoài Keycloak. Có quyền quản trị Keycloak không đồng nghĩa có quyền quản trị máy chủ, và ngược lại.

### 2.2. Vì sao nên giữ `master` tập trung vào quản trị?

Dùng `master` làm nơi chứa toàn bộ người dùng và client nghiệp vụ sẽ làm tăng sự pha trộn giữa hoạt động ứng dụng với chức năng quản trị. Việc thử flow, sửa role, bật đăng ký hoặc thay đổi chính sách tài khoản có thể diễn ra ngay trong vùng đang phục vụ danh tính quản trị nền tảng.

Tạo realm riêng cho ứng dụng giúp:

- Xác định rõ issuer mà ứng dụng nên tin.
- Giới hạn nơi quản lý người dùng và chính sách nghiệp vụ.
- Phân công trách nhiệm quản trị realm thuận tiện hơn.
- Thử nghiệm hoặc thay đổi cấu hình trong một phạm vi có chủ đích.
- Tránh cấp quyền nền tảng cho người dùng chỉ cần sử dụng ứng dụng.

Đây là một quyết định thiết kế và quản trị. Không nên diễn đạt rằng Keycloak tuyệt đối không thể tạo client hoặc user trong `master`; vấn đề là mục đích sử dụng và hậu quả của việc trộn các phạm vi.

## 3. Realm ứng dụng là phạm vi danh tính và chính sách nghiệp vụ

Một realm ứng dụng có thể phục vụ một ứng dụng hoặc nhiều ứng dụng dùng chung cộng đồng người dùng và chính sách đăng nhập.

Ví dụ, realm `workforce` có các client:

```text
employee-portal
expense-mobile
reporting-web
invoices-api
```

Các ứng dụng cùng realm có thể tham gia SSO theo phiên và cấu hình tương ứng. Người dùng đã đăng nhập vào một ứng dụng có thể tiếp tục vào ứng dụng khác mà không phải nhập lại credential, nếu chính sách và ngữ cảnh cho phép.

SSO không làm mọi client tự có quyền gọi mọi API. Mỗi API vẫn cần kiểm tra audience, quyền và phạm vi tài nguyên. Tên realm chung xác định một phần của ranh giới tin cậy, không thay thế hợp đồng truy cập giữa các ứng dụng.

### 3.1. Không bắt buộc một realm cho mỗi ứng dụng

Nếu ba ứng dụng dùng cùng người dùng và cùng chính sách xác thực, tách chúng thành ba realm có thể làm tăng công việc liên kết danh tính và đồng bộ vận hành.

Ngược lại, đưa mọi đối tượng vào một realm chỉ để có SSO có thể không phù hợp khi các cộng đồng người dùng, chính sách hoặc đơn vị quản trị cần tách biệt.

Câu hỏi cần trả lời là: những ai cần dùng chung không gian danh tính và chính sách, và ai được phép quản trị không gian đó?

## 4. Mô hình trách nhiệm giữa nền tảng và ứng dụng

```mermaid
flowchart TB
    Platform[Nhóm quản trị nền tảng]
    Master[Realm master]
    Workforce[Realm workforce]
    Customers[Realm customers]
    WAdmin[Quản trị viên được ủy quyền của workforce]
    CAdmin[Quản trị viên được ủy quyền của customers]
    WApps[Ứng dụng nội bộ và API]
    CApps[Cổng khách hàng và API]
    Platform -->|Xác thực và quyền quản trị phù hợp| Master
    Master -->|Quản lý theo quyền được cấp| Workforce
    Master -->|Quản lý theo quyền được cấp| Customers
    WAdmin -->|Quản trị trong phạm vi được phép| Workforce
    CAdmin -->|Quản trị trong phạm vi được phép| Customers
    Workforce -->|Token / SSO theo cấu hình| WApps
    Customers -->|Token / SSO theo cấu hình| CApps
```

Sơ đồ thể hiện hai loại đường đi: quản trị và sử dụng danh tính. Người dùng không cần đi qua `master` trong mỗi lần đăng nhập ứng dụng chỉ vì `master` tồn tại trên cùng máy chủ.

| Vai trò tổ chức | Trách nhiệm ví dụ | Phạm vi nên được cấp |
| --- | --- | --- |
| Quản trị nền tảng | Tạo realm, kiểm soát quản trị nhiều realm | Chỉ những quyền nền tảng cần thiết |
| Quản trị danh tính của đơn vị | Quản lý user hoặc group trong realm được giao | Quyền quản trị realm theo nhiệm vụ |
| Nhóm phát triển ứng dụng | Cấu hình client của hệ thống được giao | Phạm vi cấu hình ứng dụng phù hợp |
| Quản trị nghiệp vụ | Duyệt hồ sơ, quản lý nội dung hoặc đơn hàng | Quyền nghiệp vụ trong ứng dụng |
| Người dùng thông thường | Sử dụng chức năng được cấp | Quyền truy cập tài nguyên nghiệp vụ |
| Công cụ tự động | Thực hiện một tập thao tác lặp lại | Danh tính máy và quyền theo tác vụ |

Một người có thể đảm nhiệm nhiều vai trò tổ chức, nhưng các quyền vẫn cần được phân định. Việc dùng danh tính quản trị riêng có thể giúp giảm sự xuất hiện của đặc quyền trong hoạt động hằng ngày.

## 5. Ba khái niệm dễ bị nhầm lẫn

### 5.1. Realm đang quản lý khác realm đã xác thực quản trị viên

Trong Admin Console, quản trị viên có thể chuyển bộ chọn sang `workforce` sau khi xác thực qua `master`. Điều đó có nghĩa giao diện đang quản lý `workforce` theo quyền đã cấp, không nhất thiết đã đăng nhập lại bằng một user thuộc `workforce`.

Ngược lại, có thể thiết kế quản trị viên cục bộ trong một realm với quyền quản trị realm phù hợp. Những tài khoản này không mặc nhiên được quản lý mọi realm khác.

Khi điều tra một thao tác, cần xác định:

```text
Danh tính gọi là ai?
Danh tính được xác thực bởi realm nào?
Realm đích của thao tác là gì?
Quyền nào cho phép thực hiện thao tác đó?
```

### 5.2. Quyền quản trị ứng dụng khác quyền quản trị Keycloak

Ứng dụng có thể định nghĩa role `content-admin` hoặc `order-admin`. Những role này cho phép thực hiện nghiệp vụ trong ứng dụng theo chính sách của ứng dụng.

Chúng không tự trở thành quyền tạo user, đổi authentication flow hay quản trị client trong Keycloak. Ngược lại, một tài khoản quản trị Keycloak có thể tác động tới hệ thống danh tính nhưng không nhất thiết đang được API nghiệp vụ coi là một quản trị viên nghiệp vụ.

Tránh đặt tên hoặc ánh xạ làm người vận hành hiểu nhầm một role chung tên `admin` có cùng ý nghĩa ở mọi hệ thống.

### 5.3. Client quản trị khác client nghiệp vụ

Keycloak có các client và role tích hợp để phục vụ quản trị. Một client nghiệp vụ do nhóm tạo không nên vô tình được gán các quyền quản trị chỉ vì nó cần biết thông tin người dùng.

Ví dụ, API hóa đơn cần xác minh token và đọc claim đã được phát hành. Nó không vì thế cần toàn quyền Admin REST API. Nếu một tác vụ thực sự cần tạo hoặc cập nhật user, hãy cấp quyền cho danh tính thực hiện tác vụ đó trong phạm vi rõ ràng.

## 6. Quản trị realm bằng quyền được ủy quyền

Keycloak cung cấp các quyền quản trị theo realm; trong nhiều cấu hình, các client role dưới client quản trị như `realm-management` là một phần của mô hình này.

Những tên quen thuộc như `view-users`, `query-users`, `manage-users` hoặc `realm-admin` biểu thị các phạm vi khác nhau. Không được giả định `manage-users` là quyền rất hẹp chỉ cho một trường dữ liệu, hoặc `realm-admin` chỉ là quyền đăng nhập giao diện.

Trước khi cấp quyền:

1. Liệt kê thao tác thực tế người vận hành cần làm.
2. Xác định tài nguyên và realm được phép tác động.
3. Kiểm tra quyền nào của phiên bản đang dùng bao phủ thao tác đó.
4. Kiểm tra các quyền tổng hợp và quyền được kế thừa.
5. Thử cả thao tác được phép và thao tác ngoài phạm vi.

Một số mô hình cần cơ chế quản trị chi tiết hơn, phụ thuộc khả năng được hỗ trợ và cấu hình phiên bản. Không chỉ nhìn tên role rồi kết luận đã đạt giới hạn theo nhóm người dùng, theo client hoặc theo thuộc tính.

### 6.1. Không biến role mặc định thành đường cấp đặc quyền

Default role, composite role hoặc group có thể làm quyền lan đến nhiều người hơn dự định. Nếu một role mặc định chứa quyền quản trị, người dùng mới có thể nhận đặc quyền mà người tạo tài khoản không chủ động chọn.

Do đó, khi rà soát quản trị realm, cần xem cả các đường gán gián tiếp. Không chỉ xem một trang role mapping trực tiếp của một tài khoản mẫu.

### 6.2. Tự động hóa cũng phải theo phạm vi

Một công cụ đồng bộ người dùng có thể dùng danh tính dịch vụ hoặc cơ chế quản trị được hỗ trợ. Nó nên có credential riêng và chỉ được làm những tác vụ cần thiết trong realm đích.

Dùng chung tài khoản quản trị nền tảng cho mọi automation tạo ra một phạm vi tác động lớn khi credential bị lộ. Nó cũng làm khó việc xác định công cụ nào đã thực hiện thay đổi.

## 7. URL quản trị và issuer là hai chiều khác nhau

Xét một request Admin REST API dạng:

```http
GET /admin/realms/workforce/users HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

Đường dẫn cho biết tài nguyên đích thuộc realm `workforce`. Nó không tự cho biết token của người gọi được phát hành từ realm nào.

Một quản trị viên từ `master` có thể được phép quản lý realm đích theo mô hình quyền của Keycloak. Một quản trị viên cục bộ trong `workforce` cũng có thể có quyền phù hợp cho thao tác trong realm đó.

Điều này không có nghĩa API nghiệp vụ phải chấp nhận token từ `master`. Admin REST API là giao diện quản trị với mô hình tin cậy và phân quyền của Keycloak. Resource server của ứng dụng phải có chính sách issuer, audience và quyền riêng.

Ví dụ, API nhân viên được cấu hình tin:

```text
https://identity.example.com/realms/workforce
```

API không nên chấp nhận một token khác issuer chỉ vì token đó được cấp trên cùng máy chủ. Quyền quản trị nền tảng và quyền truy cập API nghiệp vụ phải được thiết kế rõ ràng, thay vì suy ra từ vị trí triển khai.

## 8. Chọn số lượng realm theo phạm vi tin cậy

Một số câu hỏi giúp quyết định nên dùng chung hay tách realm:

- Các ứng dụng có cùng tập người dùng không?
- Có cần SSO giữa chúng không?
- Chính sách MFA, khôi phục tài khoản và phiên có tương thích không?
- Có đơn vị nào cần tự quản trị chính sách danh tính của mình không?
- Có yêu cầu tách issuer, khóa, liên kết IdP hoặc cấu hình client không?
- Đội vận hành có khả năng quản lý số lượng realm dự kiến không?
- Sự phân tách cần ở mức logic hay còn cần cách ly hạ tầng?

| Mô hình | Khi có thể phù hợp | Chi phí cần xét |
| --- | --- | --- |
| Một realm, nhiều client | Cộng đồng người dùng và chính sách chung, cần SSO | Quản lý quyền và phạm vi tenant trong cùng không gian |
| Nhiều realm ứng dụng hoặc cộng đồng | Cần tách issuer, chính sách hoặc quản trị | Nhiều cấu hình, tích hợp và vòng đời realm hơn |
| Một realm cho mỗi tenant | Tenant cần một số thuộc tính danh tính độc lập | Chi phí cấp phát, cập nhật và quan sát tăng theo số tenant |
| Nhiều triển khai Keycloak | Cần cách ly hạ tầng hoặc vận hành mạnh hơn | Chi phí vận hành, dữ liệu và liên kết danh tính cao hơn |

Bảng không đưa ra một lựa chọn duy nhất cho mọi hệ thống nhiều tenant. Một tổ chức có thể dùng kết hợp các mô hình, miễn các ranh giới và trách nhiệm được ghi nhận rõ.

## 9. Tách realm không thay thế cách ly hạ tầng

Realm cung cấp ranh giới logic cho danh tính và chính sách, nhưng các realm trên cùng triển khai có thể chia sẻ:

```text
Tiến trình và tài nguyên tính toán
Database hoặc tầng lưu trữ
Cơ chế cache và mạng cụm
Proxy và load balancer
Quy trình sao lưu, nâng cấp và phục hồi
Quyền của một số quản trị viên nền tảng
```

Một realm có tải tăng đột biến có thể ảnh hưởng những realm khác nếu tài nguyên chung không đủ. Việc khôi phục database hoặc nâng cấp Keycloak cũng có thể liên quan nhiều realm.

Nếu yêu cầu nói rằng “quản trị viên của nền tảng A tuyệt đối không được tác động dữ liệu của nền tảng B”, cần đánh giá toàn bộ quyền hạ tầng và quản trị. Chỉ tạo hai realm trên cùng một triển khai có thể chưa đáp ứng yêu cầu đó.

Tương tự, không dùng tên realm khó đoán làm cơ chế bảo vệ. Các endpoint giao thức thường cần có thể tiếp cận và issuer được công bố cho client tin cậy.

## 10. Ví dụ phân chia cho một doanh nghiệp

Một doanh nghiệp có ba nhóm nhu cầu:

1. Nhân viên dùng cổng nội bộ và các hệ thống nghiệp vụ.
2. Khách hàng dùng cổng dịch vụ bên ngoài.
3. Nhóm nền tảng vận hành Keycloak và cấp phát không gian danh tính.

Một thiết kế có thể gồm:

```text
master
    Danh tính và quyền phục vụ quản trị nền tảng

workforce
    Người dùng nhân viên hoặc liên kết nguồn nhân viên
    Client employee-portal, expense-mobile, invoices-api
    Chính sách đăng nhập nội bộ và MFA tương ứng

customers
    Danh tính khách hàng hoặc liên kết IdP phù hợp
    Client customer-web, customer-mobile, service-api
    Chính sách đăng ký và khôi phục tài khoản dành cho khách hàng
```

Các quyết định đi kèm:

- Quản trị viên khách hàng chỉ có quyền được giao trong `customers`.
- Nhóm quản trị nhân viên không tự có quyền thay đổi chính sách khách hàng.
- Nhóm nền tảng giữ quyền cấp phát và khôi phục cần thiết.
- API nội bộ tin issuer `workforce`; API khách hàng tin issuer `customers` theo hợp đồng.
- Một người có hai loại tài khoản được xử lý theo chính sách liên kết cụ thể, thay vì ghép tài khoản bằng email một cách tự động.

Nếu cần SSO hoặc liên kết giữa hai cộng đồng, đó là một phần thiết kế bổ sung. Không có SSO tự động chỉ vì các realm cùng được tạo bởi một `master`.

## 11. Quy trình quản trị realm có thể kiểm chứng

Khi cấp phát realm ứng dụng mới:

1. Xác định chủ sở hữu và mục đích của realm.
2. Chọn tên ổn định vì tên ảnh hưởng URL và issuer.
3. Tạo realm bằng tài khoản có quyền phù hợp.
4. Kiểm tra discovery và địa chỉ công bố.
5. Tạo danh tính, client và chính sách trong đúng realm.
6. Cấp quyền quản trị theo trách nhiệm, kiểm tra cả quyền gián tiếp.
7. Kiểm tra các thao tác vượt phạm vi bị từ chối.
8. Ghi nhận quy trình thay đổi, sao lưu và ngừng sử dụng realm.

Trước một thao tác nhạy cảm trong Admin Console, kiểm tra realm đang chọn. Khi gọi Admin REST API, kiểm tra realm trong đường dẫn và phạm vi quyền của credential đang dùng.

Đối với thay đổi có ảnh hưởng tới xác thực quản trị, cần có kế hoạch phục hồi đã được tổ chức cho phép. Một cấu hình flow sai có thể làm người quản trị không hoàn tất đăng nhập dù tiến trình Keycloak vẫn khỏe.

## 12. Các ngộ nhận cần tránh

**“Mọi ứng dụng nên dùng `master` vì đó là realm mặc định.”** Realm được tạo trước không phải là sự lựa chọn mặc định cho danh tính nghiệp vụ.

**“Có user trong `master` là có toàn quyền.”** Quyền còn phụ thuộc phân quyền, nhưng danh tính và credential liên quan quản trị vẫn cần được bảo vệ theo phạm vi thực tế.

**“Chọn realm khác trong giao diện là đổi sang một tài khoản khác.”** Bộ chọn xác định ngữ cảnh quản lý; danh tính quản trị đã xác thực có thể không thay đổi.

**“Một role tên `admin` có cùng ý nghĩa ở mọi nơi.”** Role ứng dụng và quyền quản trị Keycloak có mô hình thực thi riêng.

**“Realm riêng có database và năng lực xử lý riêng.”** Cách ly logic không tự cung cấp cách ly vật lý hoặc tài nguyên.

**“Token từ bất kỳ realm nào trên cùng host đều đáng tin.”** Resource server phải kiểm tra đúng issuer và các ràng buộc của mình.

**“Mỗi ứng dụng bắt buộc có realm riêng.”** Cần chọn phạm vi theo danh tính, chính sách và trách nhiệm, đồng thời xét nhu cầu SSO.

## 13. Câu hỏi tự kiểm tra

- Ai có thể tạo realm và bằng quyền nào?
- Nhóm nào quản trị danh tính trong từng realm ứng dụng?
- Các tài khoản quản trị nền tảng có được dùng trong hoạt động ứng dụng thông thường không?
- Client nào đang được cấp quyền quản trị và vì sao?
- API nghiệp vụ đang tin issuer nào, có chấp nhận issuer ngoài kế hoạch không?
- Quyền có thể được kế thừa qua composite role hoặc group nào?
- Những realm nào cùng chia sẻ hạ tầng và cùng chịu tác động của một lần phục hồi?
- Khi bỏ một ứng dụng, ai chịu trách nhiệm thu hồi client, credential và quyền liên quan?

Trả lời được các câu hỏi này giúp giữ `master` đúng vai trò quản trị nền tảng và các realm ứng dụng đúng vai trò cung cấp danh tính cho nghiệp vụ. Khi đó, việc cấp quyền, tích hợp SSO và vận hành nhiều realm có thể dựa trên một mô hình trách nhiệm rõ ràng thay vì những cấu hình được thêm dần mà không xác định phạm vi.