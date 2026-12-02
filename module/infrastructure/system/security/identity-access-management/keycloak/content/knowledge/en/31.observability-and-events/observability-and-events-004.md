# Nhật ký thay đổi role, client, khóa và cấu hình realm

Một thay đổi nhỏ trong Keycloak có thể làm thay đổi quyền truy cập của nhiều hệ thống cùng lúc. Thêm một role tổng hợp có thể mở quyền cho hàng nghìn người dùng; sửa URI chuyển hướng có thể thay đổi nơi nhận kết quả đăng nhập; kích hoạt một khóa ký mới có thể ảnh hưởng mọi API xác minh token; đổi flow của realm có thể thay đổi yêu cầu MFA.

Nhật ký thay đổi phải giúp trả lời bốn câu hỏi: **ai thực hiện**, **đã tác động vào tài nguyên nào**, **trạng thái và ý nghĩa bảo mật thay đổi ra sao**, **thay đổi đó có được chấp thuận không**. Chỉ biết một yêu cầu quản trị đã xảy ra thường chưa đủ để trả lời cả bốn.

Bài này trình bày cách kết hợp admin events của Keycloak, ảnh chụp cấu hình đã loại bí mật và hồ sơ thay đổi để xây dựng lịch sử có thể điều tra. Phạm vi áp dụng cho nền tảng danh tính dùng chung, độc lập với ngôn ngữ hoặc framework của các ứng dụng kết nối.

## 1. Phân biệt bản ghi thao tác và bằng chứng thay đổi

### 1.1. Admin event cung cấp điều gì?

Admin events phản ánh các thao tác quản trị qua những đường mà Keycloak ghi nhận. Một sự kiện thường có thời gian, loại thao tác, loại hoặc đường dẫn tài nguyên, thông tin chủ thể quản trị và lỗi nếu thao tác thất bại. Dữ liệu cụ thể phụ thuộc vào phiên bản và thao tác.

Nếu bật tùy chọn ghi representation, sự kiện có thể kèm biểu diễn dữ liệu liên quan. Tuy nhiên, representation không mặc định là một bản diff đầy đủ trước/sau, cũng không bảo đảm chứa mọi giá trị hiệu lực sau khi hệ thống áp dụng mặc định hoặc xử lý dữ liệu.

Các loại thao tác thường được diễn giải theo nhóm tạo, cập nhật, xóa hoặc hành động quản trị. Tên loại tài nguyên và cách ghi nhận từng thao tác cần được kiểm tra trên phiên bản đang dùng, thay vì suy luận từ đường dẫn giao diện.

### 1.2. Bốn lớp bằng chứng bổ sung cho nhau

| Lớp | Mục đích | Giới hạn |
|---|---|---|
| Admin event | Gắn thao tác với thời gian, tài nguyên và chủ thể được ghi nhận | Có thể không có trạng thái trước/sau đầy đủ |
| Trạng thái trước/sau đã chuẩn hóa | Xác định cấu hình và quan hệ thực sự thay đổi | Tự nó không chứng minh ai gây ra thay đổi |
| Hồ sơ thay đổi hoặc bản triển khai cấu hình | Thể hiện ý định, phạm vi và phê duyệt | Không tự chứng minh production đã áp dụng đúng |
| Quan sát tại nơi thực thi | Xác nhận token, flow hoặc ứng dụng phản ánh thay đổi | Cần ca kiểm tra đúng phạm vi, không bao phủ mọi tình huống chỉ bằng một lần thử |

Một lịch sử đáng tin cậy thường cần nhiều lớp. Ví dụ, một event cập nhật client, bản diff chỉ ra URI mới và ca kiểm tra xác nhận URI không được phép vẫn bị từ chối sẽ có giá trị hơn một dòng “client updated”.

### 1.3. Điều admin events không thể tự bao phủ

Không mặc định admin events ghi lại đầy đủ:

- Thay đổi trực tiếp ở cơ sở dữ liệu hoặc dữ liệu được phục hồi từ bản sao.
- Biến môi trường, manifest triển khai, hostname hoặc cấu hình proxy bên ngoài.
- Thay đổi trong kho bí mật, HSM, KMS hoặc nhà cung cấp danh tính ngoài.
- Mọi hành động mà ứng dụng thực hiện bằng token đã phát hành.
- Mọi trạng thái trước đó nếu ghi sự kiện chưa được bật hoặc dữ liệu đã hết hạn.

Các nguồn này cần nhật ký và đối chiếu riêng. Khi điều tra, phạm vi thiếu dữ liệu phải được ghi rõ; không biến sự vắng mặt của event thành bằng chứng chắc chắn rằng không có thay đổi.

## 2. Thiết kế một bản ghi kiểm toán đủ ngữ cảnh

### 2.1. Những trường cần có ở mô hình chuẩn hóa

Một hệ thống thu thập có thể chuẩn hóa dữ liệu từ nhiều nguồn theo các nhóm:

| Nhóm | Trường hoặc tham chiếu nên có |
|---|---|
| Nguồn | Môi trường, cụm triển khai, realm, loại nguồn và tham chiếu bản gốc |
| Thời gian | Thời điểm sự kiện ở nguồn, thời điểm tiếp nhận, múi giờ rõ ràng |
| Chủ thể | Người dùng quản trị hoặc client tự động hóa, ngữ cảnh xác thực quản trị nếu có |
| Thao tác | Loại thao tác, loại tài nguyên, kết quả và lỗi |
| Đích | Định danh tài nguyên, tên tại thời điểm thay đổi, đường dẫn nguồn |
| Nội dung | Bản diff đã loại bí mật hoặc tham chiếu ảnh trước/sau |
| Quản trị thay đổi | Mã công việc, bản triển khai, người chịu trách nhiệm và trạng thái chấp thuận |
| Độ tin cậy | Trường nào lấy trực tiếp từ nguồn, trường nào suy ra và giới hạn tương quan |

Đây là mô hình của pipeline kiểm toán, không phải khẳng định rằng Keycloak phát hành sẵn mọi trường trên trong một event.

### 2.2. Người dùng quản trị và công cụ tự động hóa

Nếu một client tự động hóa sửa cấu hình, bản ghi có thể chỉ ra danh tính của client hoặc tài khoản dịch vụ dùng để gọi quản trị. Để biết người nào khởi chạy tác vụ, cần liên kết thêm với hệ thống triển khai và hồ sơ công việc.

Không dùng chung một tài khoản quản trị cho nhiều người. Một bản ghi gắn với tài khoản dùng chung thường không đủ quy trách nhiệm cá nhân. Tương tự, một client tự động hóa dùng ở nhiều pipeline cần được phân biệt bằng mô hình danh tính hoặc ngữ cảnh đáng tin cậy của hệ thống triển khai.

Mã công việc hoặc correlation ID do phía gọi gửi đến chỉ có giá trị tương ứng với độ tin cậy của đường truyền và cơ chế xác thực. Không coi một chuỗi tự khai báo là bằng chứng phê duyệt.

### 2.3. Dùng định danh ổn định cùng tên dễ đọc

Tên role, group hoặc client có thể đổi. Một đường dẫn có thể phản ánh cấu trúc tài nguyên nhưng không phải lúc nào cũng là một định danh bất biến đủ dùng lâu dài.

Khi nguồn hỗ trợ, giữ định danh ổn định cùng realm, tên và loại tài nguyên. Với thao tác xóa, phải lưu được ngữ cảnh cần thiết trước khi tài nguyên không còn truy vấn được. Không chỉ lưu một liên kết đến giao diện quản trị rồi hy vọng sau này còn mở được.

## 3. Theo dõi thay đổi role: kiểm toán quyền hiệu lực

### 3.1. Những thay đổi cần theo dõi

Lịch sử quyền không chỉ gồm tạo hoặc xóa role. Cần xem xét:

- Tạo, đổi hoặc xóa realm role và client role.
- Thêm hoặc gỡ thành phần của role tổng hợp.
- Gán hoặc thu hồi role trực tiếp cho người dùng.
- Gán hoặc thu hồi role cho group; thay đổi thành viên group.
- Thay đổi group lồng nhau và quan hệ kế thừa liên quan.
- Thay đổi role mặc định, group mặc định hoặc cơ chế tạo quyền cho tài khoản mới.
- Thay đổi quyền của tài khoản dịch vụ và chủ thể quản trị.
- Thay đổi client scope hoặc mapper làm quyền xuất hiện khác trong token.

Một số thay đổi có thể được ghi dưới loại tài nguyên hoặc thao tác khác nhau. Cần tạo các thao tác thử nghiệm rồi xác nhận cách phiên bản thực tế biểu diễn chúng.

### 3.2. Role được gán khác quyền mà ứng dụng thực thi

Mô hình tác động:

```text
Role và group tại Keycloak
→ quyền hiệu lực của danh tính
→ scope/mapper và token được phát hành
→ cách ứng dụng diễn giải claims
→ thao tác thực tế được cho phép hoặc bị từ chối
```

Nhật ký một thay đổi role chỉ bao phủ một điểm trong chuỗi. Một mapper bị sửa có thể làm ứng dụng nhìn thấy quyền rộng hơn dù danh sách role trực tiếp của người dùng không đổi.

Vì vậy, với quyền quan trọng, nên lưu hoặc tạo được bản phân tích tác động: nhóm người dùng nào chịu ảnh hưởng, client nào phát hành quyền đó và tài nguyên nào thực thi nó. Báo cáo tổng hợp có thể ghi số lượng; danh sách người dùng chi tiết phải được bảo vệ phù hợp và vẫn có thể truy nguyên khi cần.

### 3.3. Ví dụ thay đổi gián tiếp

Giả sử group `support` có role tổng hợp `support-standard`. Một quản trị viên thêm role `customer-export` vào role tổng hợp này.

Không có thao tác gán role trực tiếp cho từng người dùng, nhưng mọi người thừa hưởng `support-standard` có thể bị ảnh hưởng. Cảnh báo chỉ dựa trên “gán role cho user” sẽ bỏ sót thay đổi.

Một bản ghi điều tra nên cho biết:

1. Role tổng hợp nào được sửa và thành phần nào được thêm.
2. Ai thực hiện và bằng công cụ nào theo dữ liệu có sẵn.
3. Group hoặc danh tính nào thừa hưởng role đó tại thời điểm phân tích.
4. Client và mapper nào làm quyền đi vào token.
5. Thay đổi có hồ sơ chấp thuận và phạm vi phù hợp hay không.

Sau khi thu hồi, không mặc định mọi access token đã phát hành lập tức mất quyền. Cần xét thời hạn token và cơ chế mà ứng dụng dùng để đánh giá quyền; nếu yêu cầu thu hồi khẩn cấp, phải kiểm chứng cơ chế đầy đủ.

## 4. Theo dõi thay đổi client: ranh giới tin cậy của ứng dụng

### 4.1. Các nhóm thay đổi nhạy cảm

| Cấu hình client | Ý nghĩa bảo mật cần đánh giá |
|---|---|
| URI chuyển hướng | Nơi ứng dụng được phép nhận phản hồi đăng nhập |
| Web origin và cấu hình trình duyệt | Phạm vi tương tác từ trình duyệt theo thiết kế |
| Giao thức và luồng được bật | Những cách client được phép yêu cầu xác thực hoặc token |
| Phương thức xác thực client | Cách client chứng minh danh tính |
| Secret/khóa client | Khả năng mạo danh client nếu quản lý sai |
| Client scope và mapper | Dữ liệu, audience và quyền được phát hành |
| Tài khoản dịch vụ và role | Quyền của luồng tự động hóa |
| URL đăng xuất và cấu hình liên quan | Cách kết thúc hoặc phản hồi trạng thái phiên |
| Thời gian sống và chính sách phiên riêng | Khoảng hiệu lực của quyền truy cập nếu có cấu hình tương ứng |
| Override flow | Yêu cầu xác thực riêng có thể khác chính sách realm |

Không phải thay đổi nào cũng có cùng mức rủi ro. Sửa tên hiển thị thường khác với mở rộng redirect URI hoặc bật một luồng trước đó bị cấm. Cần phân loại theo ý nghĩa thay vì cảnh báo mọi cập nhật client với cùng mức ưu tiên.

### 4.2. Nhật ký luân chuyển bí mật

Khi cấp hoặc luân chuyển client secret/khóa, nhật ký nên ghi sự kiện quản trị, client đích, chủ thể, thời gian, phiên bản hoặc tham chiếu bí mật nếu có và kết quả xác minh sau triển khai.

Không ghi giá trị secret hoặc khóa riêng vào sự kiện chuẩn hóa, ticket hay bản diff. Việc ghi “secret đã thay đổi” cùng tham chiếu được quản lý thường đủ để vận hành; không cần phát tán giá trị để chứng minh có thay đổi.

Nếu dữ liệu representation hoặc hệ thống thu thập có thể nhận thông tin nhạy cảm, phải kiểm tra bằng dữ liệu giả và thiết kế lọc phù hợp. Không mặc định mọi sản phẩm và mọi thao tác đều che cùng một cách.

### 4.3. Kiểm tra tác động thực tế

Sau thay đổi nhạy cảm, bổ sung kiểm tra theo phạm vi:

- URI hợp lệ hoạt động, URI ngoài danh sách bị từ chối.
- Client dùng đúng phương thức xác thực; phương thức sai bị từ chối.
- Token có audience, scope và quyền đúng.
- Client dịch vụ không được thêm quyền ngoài dự kiến.
- Ứng dụng vẫn kiểm tra issuer, audience và chữ ký đúng chính sách.

Nhật ký mô tả ý định và thao tác; kết quả kiểm tra cung cấp bằng chứng về hành vi được triển khai.

## 5. Theo dõi thay đổi khóa: ghi vòng đời, giữ kín vật liệu bí mật

### 5.1. Phân biệt các loại khóa và vị trí quản lý

Trong hệ thống danh tính có thể có khóa ký token, khóa dùng cho SAML, chứng chỉ TLS, khóa của client và khóa mã hóa bản sao. Không phải tất cả đều được quản lý trong cùng một nơi hoặc tạo admin event trong Keycloak.

Một khóa lưu ở HSM hoặc kho ngoài có thể bị thay đổi thông qua hệ thống bên ngoài mà cấu hình realm không đổi. Chứng chỉ TLS thay ở proxy cũng có thể không xuất hiện trong admin events. Cần kết hợp nhật ký của chủ thể quản lý thực tế.

### 5.2. Dữ liệu nên ghi cho khóa công khai

Đối với vòng đời khóa phục vụ giao thức, có thể ghi các thông tin không bí mật phù hợp:

- Realm và mục đích sử dụng.
- Định danh provider hoặc tham chiếu kho khóa.
- `kid` nếu được dùng trong giao thức.
- Thuật toán, trạng thái và độ ưu tiên theo khả năng cấu hình.
- Dấu vân tay của khóa công khai hoặc chứng chỉ theo một quy tắc đã chuẩn hóa.
- Thời điểm tạo/kích hoạt/ngừng sử dụng theo dữ liệu có sẵn.
- Người thực hiện, mã thay đổi và kết quả kiểm tra bên nhận.

Phải phân biệt dấu vân tay của **khóa công khai** và dấu vân tay của **chứng chỉ**; chúng không phải cùng một giá trị. Nếu dùng dấu vân tay để đối chiếu, quy định rõ định dạng dữ liệu đầu vào và thuật toán băm.

Không ghi khóa riêng, mật khẩu kho khóa hoặc dữ liệu bí mật dùng để mở khóa. `kid` cũng không phải một bảo đảm duy nhất về tính an toàn hoặc danh tính của khóa; cần xác minh khóa công khai thực tế từ nguồn tin cậy.

### 5.3. Các mốc của một lần luân chuyển

Một lần thay khóa có thể gồm nhiều bước:

```text
Chuẩn bị khóa mới
→ công bố theo phương án hỗ trợ
→ chuyển sang sử dụng khóa mới
→ kiểm tra bên nhận tải và xác minh được
→ duy trì hoặc kết thúc giai đoạn chuyển tiếp theo chính sách
→ ngừng và loại bỏ khóa cũ khi đủ điều kiện
```

Cách biểu diễn và trình tự được hỗ trợ phụ thuộc vào phiên bản và cơ chế quản lý khóa. Nhật ký nên thể hiện những mốc đã thực hiện, thay vì chỉ có một dòng “rotate key”.

Nếu nghi lộ khóa, yêu cầu loại bỏ tin cậy có thể khác với luân chuyển định kỳ. Không duy trì khóa nghi bị lộ chỉ để tránh làm gián đoạn token cũ. Quyết định cần phối hợp với các bên xác minh token, metadata và chính sách ứng phó sự cố.

### 5.4. Xác nhận từ phía bên nhận

Với OIDC, kiểm tra token mới có chữ ký và thông tin khóa phù hợp, JWKS cung cấp đúng dữ liệu theo kế hoạch và các API cập nhật khóa được. Với SAML, kiểm tra metadata/chứng chỉ và cấu hình thật tại service provider.

Một event cập nhật provider khóa chưa chứng minh khóa mới đã được dùng để ký hoặc mọi ứng dụng đã chấp nhận nó. Cũng cần theo dõi lỗi xác minh chữ ký và bộ nhớ đệm khóa tại các bên kết nối.

## 6. Theo dõi cấu hình realm: tìm các thay đổi có phạm vi rộng

Một realm tập trung nhiều quyết định áp dụng cho nhiều client và người dùng. Những nhóm thay đổi cần ưu tiên gồm:

- Binding flow đăng nhập, đăng ký, khôi phục và luồng liên kết danh tính.
- Chính sách mật khẩu, MFA và các hành động bắt buộc.
- Cấu hình phiên, thời gian sống token và đăng xuất.
- Đăng ký tự phục vụ, xác minh email và chính sách tài khoản liên quan.
- User federation, IdP ngoài, mapper và mức tin cậy dữ liệu ngoài.
- Cấu hình email và điểm tích hợp phục vụ hành động nhạy cảm.
- Cấu hình chống thử sai và các biện pháp bảo vệ được sử dụng.
- Hostname/URL ở lớp cấu hình tương ứng và những giá trị ảnh hưởng hợp đồng công khai.
- Ghi sự kiện, mức chi tiết và thời hạn lưu.
- Quyền quản trị realm và các cơ chế quản trị được bật.

Một số mục nằm trong dữ liệu realm, một số ở cấu hình triển khai hoặc phụ thuộc ngoài. Bảng kiểm toán phải ghi nguồn nào chịu trách nhiệm, tránh chỉ theo dõi một tài nguyên realm rồi coi là đủ.

### 6.1. Đổi cấu hình quan sát cũng là một sự kiện nhạy cảm

Tắt ghi admin events, giảm thời hạn lưu đột ngột hoặc thay đích xuất có thể làm mất khả năng điều tra. Nếu chỉ dựa vào chính pipeline đang bị tắt để phát hiện việc tắt, hệ thống có một điểm mù.

Có thể bổ sung kiểm tra cấu hình định kỳ từ một hệ thống được phân quyền, đối chiếu trạng thái mong đợi và theo dõi sức khỏe đường thu thập. Cần kiểm thử xem thay đổi cấu hình sự kiện được phiên bản hiện tại ghi nhận thế nào; không mặc định nó luôn tự ghi lại đủ bằng chứng trước khi ngừng hoạt động.

## 7. Tạo bản diff an toàn và có ý nghĩa

### 7.1. Chuẩn hóa trạng thái

Để so sánh cấu hình qua thời gian:

1. Thu thập bằng giao diện được hỗ trợ với quyền phù hợp.
2. Loại hoặc thay thế các trường bí mật trước khi đưa vào kho diff.
3. Chuẩn hóa thứ tự đối tượng, tập role hoặc mapper khi thứ tự không có ý nghĩa.
4. Giữ thứ tự ở những cấu trúc mà thứ tự ảnh hưởng hành vi, như các bước của flow.
5. Phân biệt trường vắng mặt, giá trị mặc định và giá trị được cấu hình rõ ràng khi chúng có ý nghĩa khác nhau.
6. Ghi thời điểm, nguồn và phiên bản công cụ thu thập.

Không chuẩn hóa quá mức đến mức làm mất khác biệt bảo mật. Ví dụ, coi mọi danh sách đều là tập hợp có thể bỏ sót thay đổi thứ tự thực thi.

### 7.2. Ví dụ bản ghi chuẩn hóa

Mẫu sau do tổ chức tự định nghĩa, không phải cấu trúc admin event nguyên bản của Keycloak:

```json
{
  "source": "keycloak-admin-event-and-config-diff",
  "environment": "production",
  "realmReference": "customer",
  "eventTimeUtc": "2026-04-10T08:15:00Z",
  "actorReference": "approved-deployment-client",
  "resource": {
    "type": "client",
    "stableReference": "internal-client-reference",
    "displayName": "customer-portal"
  },
  "change": {
    "field": "redirect-uris",
    "added": ["https://portal.example.test/auth/callback"],
    "removed": []
  },
  "changeRecordReference": "CHG-2048",
  "sourceEventReference": "restricted-audit-record-reference",
  "verification": {
    "approvedRedirectWorks": true,
    "unapprovedRedirectRejected": true
  },
  "limitations": ["actor-reference-identifies-automation-not-human-initiator"]
}
```

Trong hệ thống thật, các trường suy ra cần được phân biệt với dữ liệu nguồn. Nếu không có correlation đáng tin cậy, không gán một event cho mã thay đổi chỉ vì chúng gần nhau về thời gian.

### 7.3. Xử lý thay đổi đồng thời

Hai quản trị viên hoặc hai pipeline có thể sửa cùng một tài nguyên trong khoảng ngắn. Một ảnh chụp trước và một ảnh chụp sau có thể chứa kết quả của cả hai.

Vì vậy:

- Lưu thời gian sự kiện ở nguồn và thời gian tiếp nhận riêng.
- Dùng thông tin giao dịch/correlation khi thực sự có và được kiểm chứng.
- Bảo đảm đồng bộ thời gian ở các thành phần.
- Hạn chế thay đổi cạnh tranh trong cửa sổ triển khai quan trọng.
- Ghi mức không chắc chắn nếu không xác định được quan hệ nhân quả.

Thứ tự đến collector không nhất thiết là thứ tự thực hiện. Không trình bày một timeline có độ chính xác cao hơn bằng chứng thực tế.

## 8. Bảo vệ nhật ký khỏi sửa, xóa và lộ dữ liệu

Nhật ký kiểm toán có thể chứa thông tin cá nhân, cấu trúc phân quyền và cấu hình nhạy cảm. Cần bảo vệ cả tính bí mật và tính toàn vẹn.

Một kiến trúc thường dùng là chuyển bản ghi sang một đích có phân quyền độc lập với quản trị viên Keycloak, áp dụng cơ chế lưu không cho sửa hoặc xóa ngoài quy trình khi phù hợp. Tuy nhiên, hệ thống bên ngoài cũng phải được cấu hình và giám sát; không tự nhiên trở thành bất biến chỉ vì đã tách máy chủ.

Các quyết định cần có:

- Ai được ghi, đọc, xuất và xóa dữ liệu.
- Thời hạn lưu theo loại dữ liệu và nhu cầu điều tra.
- Cách mã hóa khi truyền/lưu và quản lý quyền truy cập.
- Cách phát hiện mất kết nối, backlog, trùng hoặc thiếu dữ liệu.
- Chính sách cho bản sao, tệp xuất và báo cáo.
- Cách bảo toàn bằng chứng trong một cuộc điều tra được mở.

Băm một tệp có thể giúp so sánh tính toàn vẹn với giá trị tham chiếu đáng tin cậy; nó không chứng minh tệp là đầy đủ hoặc chưa bị sửa trước khi băm. Tương tự, chữ ký hoặc kho lưu bảo vệ cần được đánh giá cùng mô hình quản lý khóa và quyền quản trị.

## 9. Quy tắc cảnh báo dựa trên ý nghĩa thay đổi

Các ví dụ sau là điểm khởi đầu, cần hiệu chỉnh theo môi trường:

| Tín hiệu | Lý do cần xem xét | Ngữ cảnh bổ sung |
|---|---|---|
| Cấp hoặc mở rộng quyền quản trị | Tăng khả năng tác động vào danh tính và cấu hình | Chủ thể, nhóm ảnh hưởng, hồ sơ chấp thuận |
| Thêm thành phần nhạy cảm vào role tổng hợp | Có thể mở quyền gián tiếp cho nhiều người | Đồ thị role/group và client phát hành quyền |
| Redirect URI được mở rộng ngoài mẫu đã duyệt | Thay đổi nơi nhận phản hồi xác thực | URI mới, chủ sở hữu domain và client |
| Thay phương thức xác thực client hoặc luồng được bật | Có thể thay đổi yêu cầu chứng minh danh tính | Chính sách client và lý do triển khai |
| Thay khóa hoạt động ngoài lịch | Ảnh hưởng tin cậy của nhiều bên | Fingerprint, provider, hồ sơ luân chuyển |
| Đổi flow MFA hoặc binding | Có thể bỏ qua yếu tố bổ sung | Diff flow và ca kiểm tra bắt buộc |
| Tắt sự kiện hoặc đổi thời hạn lưu đột ngột | Có thể tạo khoảng mù điều tra | Sức khỏe pipeline và cấu hình nền |
| Xóa realm/client hoặc sửa hàng loạt | Có thể gây gián đoạn diện rộng | Phạm vi, nguồn tự động hóa và kế hoạch |

Một cửa sổ bảo trì có thể giải thích một thay đổi nhưng không tự làm mọi thay đổi trong cửa sổ trở thành hợp lệ. Nên đối chiếu đúng tài nguyên, trường và phạm vi đã được duyệt; tránh tắt toàn bộ cảnh báo trong nhiều giờ.

Cảnh báo cần có hướng xử lý: ai nhận, kiểm tra gì, khi nào cô lập hoặc thu hồi quyền và cách bảo toàn bằng chứng. Nếu không có hành động tiếp theo, lượng cảnh báo lớn dễ làm giảm hiệu quả điều tra.

## 10. Kiểm thử hệ thống nhật ký

Trong một realm thử nghiệm hoặc phạm vi được kiểm soát, thực hiện các thao tác đại diện:

1. Tạo role, thêm vào role tổng hợp rồi gỡ bỏ.
2. Gán role qua group và thay đổi thành viên group.
3. Sửa redirect URI và client scope của client thử nghiệm.
4. Luân chuyển bí mật thử nghiệm mà không đưa giá trị vào báo cáo.
5. Thực hiện một vòng đời khóa thử nghiệm theo cơ chế được hỗ trợ.
6. Đổi một cấu hình realm ảnh hưởng flow trong phạm vi thử nghiệm.
7. Thử một thao tác quản trị không đủ quyền hoặc không hợp lệ.
8. Tạo thay đổi qua client tự động hóa và qua người quản trị để kiểm tra phân biệt chủ thể.

Với mỗi thao tác, xác nhận:

- Sự kiện nguồn có những trường nào và kết quả được biểu diễn ra sao.
- Bản ghi đến được đích với đúng realm và môi trường.
- Diff phản ánh đúng trạng thái mà không chứa bí mật.
- Cảnh báo quan trọng được kích hoạt và định tuyến đúng.
- Tài khoản ngoài phạm vi không đọc được dữ liệu chi tiết.
- Thời hạn lưu và quy trình xóa hoạt động theo chính sách.

Không thực hiện thay khóa hoặc sửa quyền production chỉ để thử pipeline nếu có thể kiểm chứng an toàn trong môi trường phù hợp. Với những đặc điểm chỉ có ở production, lập một ca xác minh có phạm vi và quy trình thay đổi rõ ràng.

## 11. Điều tra một thay đổi đáng ngờ

Giả sử API xuất dữ liệu bắt đầu cho phép một nhóm người dùng ngoài dự kiến. Trình tự điều tra có thể là:

1. Xác nhận sai lệch tại API bằng dữ liệu kiểm thử được phép.
2. Xác định quyền/claim mà API đã dùng để cho phép.
3. Truy ngược mapper, client scope, role tổng hợp, group và gán role liên quan.
4. Tìm admin events và diff cấu hình trong khoảng thời gian phù hợp.
5. Xác định chủ thể thực hiện; nếu là tự động hóa, đối chiếu hồ sơ pipeline.
6. Kiểm tra thay đổi có chủ đích, phạm vi ảnh hưởng và các thay đổi liên quan khác.
7. Thu hồi hoặc sửa cấu hình theo quy trình ứng phó, xét cả token đã phát hành.
8. Bảo toàn bằng chứng và ghi những khoảng thiếu dữ liệu.

Không chỉ tìm sự kiện “thêm role cho user”. Quyền có thể đến từ thay group, role tổng hợp, mapper hoặc chính sách của chính ứng dụng.

## 12. Điều kiện của một lịch sử thay đổi sử dụng được

Một hệ thống nhật ký thay đổi có thể phục vụ vận hành và điều tra khi:

- Bao phủ cả thay đổi trực tiếp lẫn các đường làm thay đổi quyền gián tiếp.
- Phân biệt được người quản trị, client tự động hóa và các giới hạn quy trách nhiệm.
- Có ngữ cảnh tài nguyên sau khi đổi tên hoặc xóa.
- Kết hợp event với diff có ý nghĩa mà không lưu bí mật.
- Theo dõi vòng đời khóa ở đúng nơi quản lý và xác nhận tại các bên nhận.
- Phát hiện được thay đổi làm giảm khả năng quan sát.
- Bảo vệ và giám sát đường thu thập độc lập theo mức rủi ro.
- Có bằng chứng kiểm thử cho khả năng truy vấn, cảnh báo, lưu giữ và phân quyền.

Giá trị của nhật ký không nằm ở số dòng được ghi. Nó nằm ở khả năng dựng lại một thay đổi, hiểu tác động tới danh tính và quyền, rồi quyết định cách xử lý dựa trên bằng chứng có giới hạn rõ ràng.