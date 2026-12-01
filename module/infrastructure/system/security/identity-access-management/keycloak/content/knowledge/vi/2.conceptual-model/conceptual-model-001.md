# Realm và phạm vi quản lý danh tính

Realm là một trong những quyết định nền tảng khi thiết kế Keycloak. Nó xác định phạm vi quản lý danh tính mà người dùng, client và nhiều chính sách cùng thuộc về. Nếu chọn ranh giới realm không phù hợp, hệ thống dễ gặp tài khoản trùng lặp, SSO khó hiểu hoặc yêu cầu phân tách quản trị không được đáp ứng.

Để hiểu realm, hãy bắt đầu từ câu hỏi: **những danh tính, ứng dụng và chính sách nào nên cùng nằm trong một miền quản lý và tin cậy?** Một realm có thể phục vụ nhiều ứng dụng; một cụm Keycloak có thể phục vụ nhiều realm. Những quan hệ này cần được thiết kế rõ thay vì suy từ tên phòng ban hay số lượng ứng dụng.

## 1. Realm quản lý những gì?

Keycloak mô tả realm như phạm vi quản lý người dùng, credential, role và group. Người dùng thuộc về và đăng nhập vào một realm; các realm có phạm vi danh tính độc lập. Xem phần khái niệm trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#core-concepts-and-terms).

Trong thực hành, một realm còn có các đối tượng và cấu hình liên quan tới việc phục vụ ứng dụng:

| Thành phần | Vai trò trong realm |
| --- | --- |
| Người dùng | Danh tính tham gia đăng nhập và sử dụng ứng dụng |
| Credential hoặc liên kết credential | Bằng chứng được dùng trong quá trình xác thực theo nguồn danh tính |
| Client | Đăng ký ứng dụng hoặc dịch vụ tương tác với realm |
| Role và group | Tổ chức người dùng và các ánh xạ quyền |
| Client scope và mapper | Cấu hình thông tin được đưa vào kết quả giao thức |
| Authentication flow và policy | Điều phối cách xác thực và các yêu cầu liên quan |
| Identity provider/federation | Liên kết tới hệ thống xác thực hoặc nguồn người dùng bên ngoài |
| Session, token và key | Trạng thái và cấu hình phục vụ xác thực, phát hành kết quả giao thức |

Không phải mọi tham số vận hành đều thuộc realm. Database, tài nguyên tiến trình, cấu hình hạ tầng cluster và nhiều thiết lập server có phạm vi triển khai rộng hơn.

## 2. Phân biệt server, realm và client

```mermaid
flowchart TB
    K[Triển khai Keycloak]
    K --> R1[Realm workforce]
    K --> R2[Realm customers]
    R1 --> U1[Danh tính nhân viên]
    R1 --> C1[Client cổng nhân sự]
    R1 --> C2[Client quản lý tài chính]
    R2 --> U2[Danh tính khách hàng]
    R2 --> C3[Client cửa hàng]
    R2 --> C4[Client hỗ trợ khách hàng]
```

- **Triển khai Keycloak** là nơi chạy phần mềm và các phụ thuộc hạ tầng.
- **Realm** xác định một miền quản lý danh tính và chính sách.
- **Client** xác định một ứng dụng hoặc dịch vụ tương tác với realm qua giao thức được cấu hình.

Vì một realm có thể chứa nhiều client, không cần tạo realm mới chỉ vì có thêm ứng dụng. Ngược lại, nhiều realm cùng chạy trong một triển khai vẫn có thể chia sẻ database và tài nguyên máy chủ theo kiến trúc được chọn.

Một client có tên `portal` trong realm `workforce` và một client cùng tên trong realm `customers` là hai đăng ký độc lập. Khi cấu hình tích hợp, phải xác định cả realm/issuer và client; tên client đơn lẻ không đủ.

## 3. Phạm vi danh tính: cùng email chưa phải cùng tài khoản

Giả sử hai realm đều có một người dùng dùng địa chỉ `lan@example.test`:

```text
Realm workforce:
    email = lan@example.test
    subject = user-a

Realm customers:
    email = lan@example.test
    subject = user-b
```

Đây là hai bản ghi danh tính trong hai phạm vi khác nhau. Chúng có thể tương ứng cùng một con người ngoài đời, nhưng ứng dụng không được tự kết luận rằng hai tài khoản có cùng quyền hoặc cùng lịch sử chỉ từ email.

Trong một tích hợp OIDC, ứng dụng nên đối chiếu danh tính theo định danh do issuer tin cậy phát hành, thường thể hiện bằng cặp `iss` và `sub` theo hợp đồng giao thức. Email phục vụ liên hệ và trải nghiệm; nó có thể thay đổi và có chính sách xác minh riêng.

Bài toán “một người dùng nhiều realm” cần một thiết kế danh tính rõ ràng: người dùng đăng nhập độc lập, dùng chung IdP bên ngoài hoặc được liên kết qua cơ chế brokering. Các phương án này không biến mọi bản ghi trong mọi realm thành một tài khoản duy nhất.

## 4. Realm là một phần của ranh giới tin cậy giao thức

Một issuer OIDC minh họa có dạng:

```text
https://login.example.test/realms/workforce
```

Realm khác có issuer khác:

```text
https://login.example.test/realms/customers
```

URL thực tế còn phụ thuộc hostname và context path của triển khai. Ứng dụng cần lấy cấu hình từ issuer đã được tin cậy và kiểm tra phản hồi đúng với issuer dự kiến; không chấp nhận một realm bất kỳ chỉ vì nó chạy trên cùng hostname.

Ví dụ API nhân sự chỉ chấp nhận token phát hành bởi realm `workforce` và có audience phù hợp. Token từ `customers` phải bị từ chối dù chữ ký được kiểm chứng bằng một khóa lấy từ hệ thống cùng tổ chức.

```text
Yêu cầu truy cập API nhân sự
        │
        ├── Issuer có đúng realm được API tin cậy?
        ├── Token có đúng đối tượng nhận và mục đích?
        ├── Chữ ký, thời hạn và ràng buộc liên quan có hợp lệ?
        └── Chủ thể có quyền trên tài nguyên đang truy cập?
```

Không dùng việc tên role giống nhau giữa hai realm để bỏ qua các bước này. Role `reader` chỉ có nghĩa trong ngữ cảnh được định nghĩa; sự trùng tên không tạo ra quan hệ tin cậy.

## 5. SSO và phiên trong phạm vi realm

Hai ứng dụng trong cùng realm có thể tận dụng phiên SSO của realm khi luồng, chính sách và cấu hình cho phép. Ứng dụng thứ hai vẫn phải thực hiện giao thức đăng nhập của nó; Keycloak có thể tái sử dụng trạng thái xác thực hiện có để giảm tương tác.

Tách sang realm khác đồng nghĩa không nên giả định có SSO trực tiếp như trong cùng realm. Nếu realm B liên kết tới realm A hoặc cả hai dùng chung một IdP bên ngoài, người dùng có thể trải nghiệm ít lần nhập credential hơn. Khi đó trải nghiệm đến từ quan hệ liên kết và các phiên tương ứng, không phải mọi realm tự chia sẻ cùng phiên.

Mỗi ứng dụng còn có phiên cục bộ riêng. Bởi vậy, kể cả trong một realm, cần thiết kế logout và thời hạn rõ ràng:

| Câu hỏi | Vì sao cần trả lời |
| --- | --- |
| Logout ứng dụng có gọi cơ chế logout tại Keycloak không? | Xóa phiên cục bộ có thể vẫn giữ trạng thái SSO |
| Các client khác được thông báo bằng cách nào? | Kết thúc một phiên không tự xóa mọi phiên ứng dụng |
| Token đã phát hành được API kiểm tra ra sao? | JWT được xác minh cục bộ có thể còn hiệu lực tới khi hết hạn |
| Có IdP bên ngoài tham gia không? | Phiên ở IdP ngoài có vòng đời và quy tắc logout riêng |

## 6. Master realm và realm phục vụ nghiệp vụ

`master` là realm đặc biệt phục vụ quản trị hệ thống realm. Quản trị viên được cấp quyền phù hợp trong `master` có thể quản lý một hoặc nhiều realm khác. Tài liệu Keycloak hướng dẫn dùng `master` cho việc tạo và quản lý realm, còn danh tính và ứng dụng nghiệp vụ đặt trong các realm riêng. Xem [The master realm](https://www.keycloak.org/docs/latest/server_admin/index.html#the-master-realm).

Cần phân biệt hai loại quyền:

- **Quyền quản trị Keycloak**: tạo client, đổi flow, quản lý người dùng, cấu hình key hoặc thao tác realm theo phạm vi được cấp.
- **Quyền nghiệp vụ**: đọc hóa đơn, duyệt đơn hàng, quản lý sản phẩm trong ứng dụng.

Người duyệt hóa đơn không cần quyền quản trị Keycloak. Ngược lại, quản trị viên có thể thay đổi cấu hình có ảnh hưởng lớn đến bảo mật dù họ không có role nghiệp vụ trong một token gọi API cụ thể.

Một ranh giới realm chỉ có giá trị khi đường quản trị của nó cũng được kiểm soát: tài khoản quản trị, credential tự động hóa, quyền trên hạ tầng và khả năng truy cập database đều nằm trong mô hình tin cậy.

## 7. Tách biệt logic không đồng nghĩa độc lập hoàn toàn về hạ tầng

Có thể dùng realm để tách cấu hình danh tính và nhiều chính sách, nhưng phải kiểm tra yêu cầu cách ly ở lớp nào:

| Yêu cầu | Realm riêng có ý nghĩa gì? | Vẫn cần thiết kế thêm |
| --- | --- | --- |
| Người dùng và client riêng | Tạo không gian quản lý riêng | Quyền quản trị và luồng liên kết |
| Chính sách đăng nhập khác | Cho phép cấu hình trong phạm vi realm | Kiểm chứng tác động và quy trình thay đổi |
| Chứng minh API chỉ tin đúng miền danh tính | Realm có issuer riêng trong OIDC | API phải kiểm tra issuer và audience |
| Khả năng chịu tải độc lập | Chưa bảo đảm tài nguyên độc lập | Capacity, giới hạn tải hoặc triển khai riêng |
| Nâng cấp độc lập | Realm cùng server thường cùng phiên bản phần mềm | Tách đơn vị triển khai khi cần |
| Phục hồi độc lập | Phải đánh giá theo dữ liệu và công cụ thực tế | Backup, khôi phục và phụ thuộc được thử |
| Cách ly database hoặc miền lỗi | Realm riêng không tự tạo database riêng | Kiến trúc triển khai và lưu trữ riêng |

Một lỗi cấu hình proxy hoặc database không sẵn sàng có thể ảnh hưởng nhiều realm cùng triển khai. Không dùng số lượng realm làm thước đo duy nhất cho mức độ cách ly.

## 8. Khi nào cân nhắc một realm, khi nào cân nhắc nhiều realm?

Bắt đầu từ yêu cầu rồi đánh giá đánh đổi:

| Tình huống | Hướng cân nhắc | Điều cần kiểm chứng |
| --- | --- | --- |
| Nhiều ứng dụng cho cùng tập nhân viên | Một realm với nhiều client | Quyền từng ứng dụng và nhu cầu SSO |
| Nhân viên và khách hàng có chính sách/quản trị khác | Có thể tách realm | Liên kết danh tính, luồng hỗ trợ và chi phí vận hành |
| SaaS có nhiều tenant | Đánh giá realm theo tenant hoặc mô hình chung | Cách ly, quản trị, SSO, quy mô và quyền dữ liệu |
| Môi trường phát triển và sản xuất | Cần ranh giới môi trường rõ | Hạ tầng, secret, dữ liệu, quản trị; chỉ đổi tên realm có đủ không? |
| Yêu cầu độc lập phiên bản hoặc miền lỗi | Cân nhắc triển khai riêng | Vận hành, dữ liệu và khả năng phục hồi độc lập |

Tạo nhiều realm có lợi khi cần chính sách hoặc ranh giới quản trị riêng, đồng thời tăng số lượng đối tượng cần tự động hóa: client, mapper, flow, IdP, role, khóa và cấu hình môi trường. Thiết kế phải tính cả thao tác cập nhật hàng loạt và phát hiện cấu hình lệch.

Một realm chung có thể giảm trùng lặp và thuận tiện SSO, nhưng không tự tạo cách ly tenant trong API. Nếu tài nguyên có `tenant_id`, API vẫn cần kiểm tra người gọi được thao tác với tenant đó. Group hoặc thuộc tính người dùng có thể hỗ trợ mô hình, nhưng không thay thế việc thực thi quyền trên dữ liệu.

## 9. Tình huống thiết kế: nhân viên và khách hàng

Một công ty có cổng nhân viên, ứng dụng kế toán và cửa hàng cho khách hàng.

### Bước đầu: xác định phạm vi

- Cổng nhân viên và kế toán dùng cùng tập nhân sự, có nhu cầu SSO nội bộ.
- Khách hàng tự đăng ký và có quy trình phục hồi tài khoản khác.
- Quản trị nhân sự không cần quản lý tài khoản khách hàng.

Một thiết kế để đánh giá là realm `workforce` cho hai ứng dụng nội bộ và realm `customers` cho cửa hàng. Đây là lựa chọn dựa trên yêu cầu cụ thể, không phải quy tắc mọi công ty đều phải có đúng hai realm.

### Kiểm tra các hệ quả

1. Nhân viên mua hàng tại cửa hàng bằng danh tính nào? Có cần liên kết hai tài khoản không?
2. Hệ thống hỗ trợ cần nhận diện khách hàng bằng định danh nào ngoài email?
3. API nào tin issuer nào? Có API dùng cho cả hai loại chủ thể không?
4. Ai quản lý cấu hình của từng realm và ai có quyền ở cấp triển khai?
5. Khi database chung gián đoạn, phạm vi ảnh hưởng có được chấp nhận không?
6. Nếu sau này đổi ranh giới realm, sẽ di chuyển tài khoản và liên kết dữ liệu ứng dụng thế nào?

Những câu hỏi này nên được trả lời trước khi onboarding số lượng lớn người dùng. Chuyển một ứng dụng sang issuer khác là thay đổi hợp đồng tin cậy và có thể ảnh hưởng liên kết danh tính trong dữ liệu nghiệp vụ.

## 10. Thực hành tối thiểu để hiểu ranh giới realm

Thực hiện trong môi trường lab với dữ liệu giả:

1. Tạo hai realm có tên riêng, chẳng hạn `lab-staff` và `lab-customers`.
2. Tạo một người dùng giả ở mỗi realm; có thể dùng cùng email để quan sát rằng tài khoản vẫn độc lập.
3. Đăng ký client thích hợp trong từng realm và ghi lại issuer dự kiến của từng ứng dụng.
4. Đăng nhập ứng dụng của realm thứ nhất; quan sát giao dịch đăng nhập của ứng dụng thuộc realm thứ hai.
5. Với một API lab chỉ tin realm thứ nhất, thử token của realm thứ hai và yêu cầu kết quả bị từ chối.
6. Kiểm tra role trùng tên ở hai realm có được API xử lý đúng theo issuer đã tin cậy hay không.
7. Ghi rõ trạng thái phiên ứng dụng, phiên Keycloak và token khi logout.

Không đưa token thật vào báo cáo thực hành. Có thể ghi thời điểm, issuer đã che thông tin môi trường nhạy cảm, mã giao dịch và kết quả kiểm tra thay cho credential hoặc token thô.

## 11. Dấu hiệu một mô hình realm chưa rõ ràng

- Tài liệu chỉ ghi tên client mà không ghi realm/issuer.
- Ứng dụng lấy email làm khóa duy nhất để gộp tài khoản từ nhiều issuer mà không có quy trình liên kết.
- API chấp nhận mọi token từ một hostname mà không kiểm tra realm dự kiến.
- Người dùng được đưa vào `master` để tiện dùng chung tài khoản với quản trị viên.
- Mỗi client được tạo một realm dù không có yêu cầu cách ly tương ứng.
- Group được coi là bằng chứng đầy đủ về cách ly dữ liệu tenant.
- Nhiều realm cùng database được mô tả là độc lập hoàn toàn về sự cố hoặc phục hồi.

Để mô tả realm trong một thiết kế, hãy ghi tối thiểu tập người dùng, client, issuer, chính sách chính, nguồn danh tính, chủ thể quản trị và các phụ thuộc hạ tầng. Khi những thông tin này rõ, quyết định một hay nhiều realm trở thành lựa chọn có thể đánh giá, kiểm thử và vận hành.