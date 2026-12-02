# Kiểm thử client, flow, mapper, federation và theme

Sau khi phục hồi hoặc nâng cấp Keycloak, một lần đăng nhập thành công chưa đủ chứng minh nền tảng danh tính hoạt động đúng. Client có thể nhận token nhưng thiếu quyền; một flow có thể vô tình bỏ qua MFA; mapper có thể đưa thuộc tính nhạy cảm vào sai loại token; nguồn người dùng ngoài có thể hoạt động với tài khoản đã lưu tạm nhưng thất bại với người dùng mới; theme có thể che mất thao tác khôi phục tài khoản.

Bộ kiểm thử hồi quy cần kiểm tra năm thành phần cùng quan hệ giữa chúng:

```text
Client đưa người dùng vào flow
→ flow xác thực hoặc liên kết danh tính
→ federation cung cấp dữ liệu người dùng nếu có
→ mapper tạo dữ liệu cho ứng dụng
→ theme thể hiện những bước người dùng phải thực hiện
```

Đây là mô hình khái niệm; thứ tự tương tác thực tế phụ thuộc vào luồng đang dùng. Mục tiêu là xác nhận cả **trải nghiệm sử dụng được** và **quyết định bảo mật đúng**, với mọi ứng dụng kết nối bất kể ngôn ngữ hay framework.

## 1. Xác định điều gì phải giữ nguyên

Trước khi viết ca kiểm thử, mô tả hợp đồng hiện tại bằng hành vi có thể quan sát. Ví dụ:

> Client `customer-web` cho người dùng đã xác minh email đăng nhập bằng authorization code với PKCE. Người dùng thuộc nhóm vận hành phải hoàn thành MFA. API chỉ nhận access token dành cho mình và chỉ cho phép thao tác quản trị khi có quyền phù hợp.

Hợp đồng này liên quan đến nhiều thành phần. Một bản xuất cấu hình cho thấy các thành phần còn tồn tại, nhưng không chứng minh chúng phối hợp đúng.

Phân biệt ba loại thay đổi:

- **Phải giữ hành vi**: ví dụ người dùng không có role vẫn bị từ chối thao tác quản trị.
- **Chủ động đổi hành vi**: ví dụ chuyển một nhóm người dùng sang MFA bắt buộc; kỳ vọng kiểm thử phải được cập nhật theo quyết định đã duyệt.
- **Chưa xác định**: phải điều tra trước khi kết luận kết quả mới là đúng.

Không sửa kỳ vọng kiểm thử chỉ vì phiên bản mới trả về kết quả khác. Trước tiên phải biết đó là thay đổi được hỗ trợ, thay đổi bảo mật có chủ đích hay lỗi cấu hình.

## 2. Chuẩn bị môi trường và dữ liệu kiểm thử

### 2.1. Dùng một bộ triển khai có thể truy nguyên

Ghi lại phiên bản Keycloak, phiên bản cơ sở dữ liệu, các tính năng được bật, cấu hình triển khai, realm/client, theme và phần mở rộng liên quan. Khi kiểm thử sau phục hồi, bổ sung tham chiếu bản sao và điểm dữ liệu được phục hồi.

Mỗi báo cáo phải trả lời được: “Kết quả này thuộc về chính xác bộ triển khai nào?”. Tên môi trường như `staging` không đủ vì nội dung môi trường có thể thay đổi trong lúc chạy.

Các phiên bản Keycloak khác nhau có thể thay đổi giao diện quản trị, cấu hình flow, mapper, cơ chế phiên hoặc khả năng federation. Tên trường và thao tác cụ thể cần được xác nhận với phiên bản đang sử dụng; kế hoạch kiểm thử nên bám vào hành vi và bằng chứng.

### 2.2. Cô lập tác động ra bên ngoài

Khi phục hồi dữ liệu thật vào môi trường diễn tập, phải kiểm soát đường ra trước khi khởi động:

- Không gửi email, SMS hoặc webhook tới người dùng thật.
- Không để tác vụ đồng bộ ghi thay đổi vào thư mục người dùng production ngoài kế hoạch.
- Không đưa client thử nghiệm vào đường lưu lượng của ứng dụng thật.
- Giới hạn người được truy cập dữ liệu, token và thông tin cá nhân phục hồi.
- Cấu hình IdP, LDAP và điểm nhận thông báo thử nghiệm khi cần.

Một môi trường cô lập vẫn phải đại diện đủ cho hostname, TLS, proxy, cookie và các phụ thuộc được kiểm tra. Nếu thay đổi chúng để phục vụ thử nghiệm, ghi rõ giới hạn của kết quả.

### 2.3. Tạo tập người dùng đại diện

| Fixture | Đặc điểm | Rủi ro cần kiểm tra |
|---|---|---|
| Người dùng thường | Đã kích hoạt, dữ liệu tối thiểu | Đăng nhập cơ bản và quyền tối thiểu |
| Người dùng bị vô hiệu hóa | Có thông tin xác thực đúng nhưng tài khoản bị khóa | Không được đăng nhập chỉ vì mật khẩu đúng |
| Người dùng chưa xác minh email | Có email nhưng chưa hoàn tất xác minh | Hành động bắt buộc và luồng liên quan |
| Người dùng có MFA | Có phương thức MFA theo chính sách | Yêu cầu yếu tố thứ hai và xử lý lỗi |
| Người dùng chưa đăng ký MFA | Thuộc nhóm bắt buộc MFA | Bắt buộc đăng ký đúng cách, không có đường bỏ qua |
| Người dùng nhiều group/role | Có quyền trực tiếp và quyền kế thừa đại diện | Mapper và quyền hiệu lực |
| Người dùng không có quyền | Đăng nhập được nhưng không có role cần thiết | Từ chối ở ứng dụng/API |
| Người dùng federation | Đến từ LDAP hoặc nguồn ngoài đang dùng | Tra cứu, đồng bộ và trạng thái tài khoản |
| Người dùng qua IdP ngoài | Đã liên kết hoặc đăng nhập lần đầu | Luồng broker và liên kết tài khoản |
| Hai người dùng khác tenant | Có tên hoặc email tương tự nếu chính sách cho phép | Không nhầm danh tính và quyền qua tenant |

Không dùng tài khoản quản trị cho mọi bài kiểm tra. Không dùng một tài khoản chung cho nhiều ca chạy song song có sửa mật khẩu, MFA hoặc trạng thái phiên; các ca có thể làm nhiễu nhau.

Thông tin xác thực thử nghiệm phải được cấp qua kho bí mật hoặc cơ chế phù hợp. Biên bản chỉ ghi định danh fixture và kết quả, không ghi mật khẩu, mã MFA, token hay liên kết khôi phục còn hiệu lực.

## 3. Kiểm thử client: hợp đồng giữa ứng dụng và Keycloak

Client xác định cách ứng dụng tương tác với nền tảng danh tính. Cần kiểm tra cả cấu hình lẫn hành vi từ phía ứng dụng thực tế.

### 3.1. Lập danh mục theo kiểu sử dụng

Nhóm các client theo đặc điểm thay vì chọn ngẫu nhiên:

- Ứng dụng trình duyệt hoặc thiết bị dùng authorization code và PKCE.
- Ứng dụng có khả năng xác thực client bằng phương thức đã đăng ký.
- Dịch vụ tự động dùng luồng cấp token được tổ chức cho phép.
- Service provider SAML.
- Client có yêu cầu đặc biệt về scope, audience, đăng xuất hoặc phiên dài hạn.

Không cần thử một luồng mà hệ thống không sử dụng. Các luồng cũ hoặc có rủi ro cao đang tồn tại cần được kiểm tra theo kế hoạch chuyển đổi; không bật thêm chúng chỉ để dễ tự động hóa kiểm thử.

### 3.2. Ma trận client tối thiểu

| Ca | Thao tác | Kỳ vọng |
|---|---|---|
| C01 | Đăng nhập bằng client và redirect URI hợp lệ | Trả kết quả đến đúng ứng dụng, không rò code/token sang nơi khác |
| C02 | Dùng redirect URI không được phép | Yêu cầu bị từ chối an toàn |
| C03 | Đổi code với thông tin PKCE đúng | Thành công theo chính sách client |
| C04 | Đổi code với verifier sai, code hết hạn hoặc đã dùng | Bị từ chối |
| C05 | Xác thực client bằng secret/khóa/phương thức đúng | Chỉ client hợp lệ nhận kết quả được phép |
| C06 | Dùng thông tin xác thực client sai hoặc phương thức không được đăng ký | Bị từ chối, không tự hạ yêu cầu xác thực |
| C07 | Yêu cầu scope được phép và scope ngoài chính sách | Scope và quyền thực tế tuân theo cấu hình |
| C08 | Refresh và đăng xuất theo luồng ứng dụng đang dùng | Trạng thái phiên/token theo đúng hợp đồng |
| C09 | Ứng dụng/API nhận token sai issuer, audience hoặc chữ ký | Bên nhận từ chối theo chính sách |
| C10 | Chạy qua hostname, proxy và TLS thực tế | Discovery, callback và cookie hoạt động đúng |

Các kiểm tra phía ứng dụng là bắt buộc khi quyết định cho phép truy cập nằm ở ứng dụng. Keycloak phát hành một token đúng chưa chứng minh rằng API kiểm tra token đúng.

### 3.3. Với client SAML

Kiểm tra cả phía Keycloak và service provider:

- Đăng nhập qua các hướng khởi tạo đang được hỗ trợ và sử dụng.
- Entity ID, ACS URL, binding và audience đúng với hợp đồng.
- NameID và thuộc tính được ánh xạ đúng người dùng.
- Chữ ký, chứng chỉ, mã hóa nếu dùng và giới hạn thời gian được xác minh.
- Assertion hoặc response có ràng buộc sai bị từ chối theo thiết kế.
- Đăng xuất liên kết nếu là chức năng được cam kết.

Nếu metadata hoặc chứng chỉ thay đổi, xác nhận service provider đã nhận thay đổi. Không kết luận từ việc trang metadata trên Keycloak hiển thị đúng.

## 4. Kiểm thử flow: quyết định xác thực có còn đúng không?

Authentication flow mô tả các bước và điều kiện của quá trình xác thực. Trong một môi trường có flow tùy chỉnh, việc “mọi execution còn tồn tại” không đủ: thứ tự, yêu cầu và điều kiện phối hợp mới quyết định có thể đi qua đường nào.

### 4.1. Kiểm tra cấu trúc trước khi chạy

Ghi lại flow đang gắn với từng chức năng và client đại diện:

- Đăng nhập trình duyệt và các override riêng cho client nếu có.
- Đăng ký, đặt lại thông tin xác thực và hành động bắt buộc.
- Đăng nhập lần đầu qua IdP ngoài và luồng sau liên kết nếu có.
- Các nhánh có điều kiện, ví dụ theo trạng thái MFA hoặc yêu cầu tăng mức xác thực.

Đối chiếu cấu trúc theo ý nghĩa. Đặc biệt chú ý các execution bắt buộc, thay thế, có điều kiện hoặc bị tắt theo khả năng của phiên bản. Một thay đổi nhỏ ở nhánh cha có thể làm cả nhánh MFA không còn được thực thi.

### 4.2. Dùng bảng quyết định cho MFA

Ví dụ về bảng kỳ vọng do tổ chức định nghĩa:

| Người dùng | Tình huống | Kết quả mong đợi |
|---|---|---|
| Có MFA | Đăng nhập bình thường | Yêu cầu và xác minh yếu tố theo chính sách |
| Thuộc nhóm bắt buộc nhưng chưa có MFA | Đăng nhập lần đầu | Đi vào đăng ký MFA trước khi hoàn tất phần truy cập yêu cầu MFA |
| Có MFA | Mã sai hoặc thao tác bị hủy | Không được cấp quyền như đã hoàn thành MFA |
| Có MFA | Truy cập chức năng yêu cầu tăng mức xác thực | Đánh giá lại điều kiện và thực hiện bước cần thiết |
| Không có MFA, không thuộc nhóm bắt buộc | Luồng thông thường | Hành vi đúng với chính sách đã thống nhất |

Nếu ứng dụng dựa vào mức xác thực, kiểm tra cả phía Keycloak và điều kiện mà ứng dụng thực thi. Việc hiển thị một trang MFA không chứng minh token hoặc phiên mang đúng ngữ cảnh xác thực cần thiết.

Với phương thức phụ thuộc trình duyệt, thiết bị hoặc khóa bảo mật, chạy trên tập trình duyệt và thiết bị đại diện. Tự động hóa không thay thế hoàn toàn kiểm tra có người thực hiện đối với những tương tác phụ thuộc thiết bị thật.

### 4.3. Kiểm tra nhánh lỗi và khôi phục

Các tình huống quan trọng gồm:

- Sai mật khẩu, sai MFA và tài khoản bị vô hiệu hóa.
- Hết hạn trang, hết hạn phiên hoặc dùng lại liên kết hành động.
- Quay lại trang trước, tải lại trang, mở nhiều tab hoặc hủy rồi thử lại.
- Đặt lại mật khẩu và hoàn thành các hành động bắt buộc.
- Người dùng có phiên sẵn nhưng truy cập client có yêu cầu khác.
- Người dùng liên kết ngoài khi IdP lỗi hoặc trả về dữ liệu không đáp ứng chính sách.

Kiểm tra cơ chế chống thử sai trong môi trường được kiểm soát, với fixture riêng và giới hạn rõ ràng. Tránh thử hàng loạt vào tài khoản thật gây khóa tài khoản hoặc ảnh hưởng giám sát production.

Một lỗi luồng không nên để người dùng mắc kẹt trong vòng lặp vô hạn hoặc vô tình đi sang đường ít bảo vệ hơn. Thông báo phải giúp người dùng tiếp tục an toàn mà không tiết lộ quá mức về sự tồn tại hoặc trạng thái tài khoản.

## 5. Kiểm thử mapper: dữ liệu đúng nơi, đúng kiểu và đúng quyền

Mapper biến dữ liệu danh tính thành claims, thuộc tính hoặc các dữ liệu giao thức. Có nhiều loại mapper ở các lớp khác nhau; trước khi kiểm tra, xác định mapper đang tác động vào token, SAML assertion, dữ liệu IdP ngoài hay nguồn federation.

### 5.1. Lập hợp đồng đầu ra

Với mỗi mapper quan trọng, ghi rõ:

- Nguồn dữ liệu: thuộc tính người dùng, role, group hoặc dữ liệu bên ngoài.
- Điều kiện áp dụng: client, scope, nhóm người dùng hoặc cấu hình liên quan.
- Đầu ra đích: access token, ID token, UserInfo, SAML attribute hoặc dữ liệu người dùng.
- Tên, kiểu và dạng giá trị: chuỗi, số, boolean, danh sách hoặc cấu trúc theo thiết kế.
- Hành vi khi nguồn rỗng, thiếu, nhiều giá trị hoặc không hợp lệ.
- Mức nhạy cảm và lý do cần phát hành dữ liệu đó.

Không mặc định một claim phải xuất hiện trong mọi đầu ra. Dữ liệu cần cho API có thể không cần xuất hiện trong ID token; thông tin hồ sơ cần cho ứng dụng này có thể không nên phát hành cho ứng dụng khác.

### 5.2. Ma trận kiểm thử mapper

| Ca | Dữ liệu đầu vào | Điều cần xác nhận |
|---|---|---|
| M01 | Giá trị đơn hợp lệ | Tên và kiểu dữ liệu đúng |
| M02 | Nhiều giá trị | Không mất giá trị hoặc đổi kiểu ngoài dự kiến |
| M03 | Thiếu hoặc rỗng | Bỏ trường, phát hành rỗng hoặc từ chối theo hợp đồng |
| M04 | Ký tự Unicode và ký tự đặc biệt | Dữ liệu được mã hóa đúng, không trở thành nội dung thực thi |
| M05 | Người dùng có role/group trực tiếp và kế thừa | Quyền hiệu lực đúng theo thiết kế |
| M06 | Client không được cấp scope tương ứng | Không nhận dữ liệu hoặc quyền ngoài chính sách |
| M07 | Hai tenant có thuộc tính giống nhau | Không phát hành nhầm dữ liệu tenant |
| M08 | Dữ liệu dài hoặc nhiều group | Không vượt các giới hạn thực tế của token, proxy và ứng dụng |

Kiểm tra cả **có gì** và **không được có gì**. Một token có đúng role nhưng đồng thời lộ thuộc tính nội bộ nhạy cảm vẫn là kết quả thất bại.

### 5.3. So sánh token và assertion theo ngữ nghĩa

Không so sánh nguyên chuỗi token trước và sau. Thời gian, định danh, chữ ký và thứ tự trường có thể thay đổi hợp lệ.

Quy trình phù hợp:

1. Xác minh chữ ký và nguồn tin cậy bằng cơ chế kiểm thử được kiểm soát.
2. Đọc payload hoặc assertion trong môi trường an toàn.
3. Chuẩn hóa các trường động theo quy tắc đã định.
4. So sánh tên, kiểu, giá trị quan trọng và điều kiện vắng mặt.
5. Chạy một thao tác tại ứng dụng/API dùng chính dữ liệu đó để ra quyết định.

Không bỏ qua toàn bộ một vùng quyền chỉ vì nó có thể thay đổi thứ tự. Với một tập role, có thể so sánh theo tập hợp nhưng vẫn phải kiểm tra role thừa và thiếu.

### 5.4. Kiểm tra nơi sử dụng claims

Ví dụ, mapper phát hành `department` đúng kiểu chuỗi nhưng ứng dụng coi mọi giá trị khác rỗng là quyền quản trị. Khi đó, kiểm tra mapper có thể đạt trong khi hệ thống vẫn sai.

Với claims ảnh hưởng đến quyền, cần có ca đầu cuối:

```text
Người dùng không có quyền quản trị
→ đăng nhập thành công
→ token không có quyền quản trị ngoài dự kiến
→ API quản trị từ chối
```

Ca tương ứng với người có quyền phải thành công. Cặp ca này phát hiện cả cấp thiếu quyền và cấp thừa quyền.

## 6. Kiểm thử federation: dữ liệu ngoài có còn được diễn giải đúng?

### 6.1. Phân biệt hai kiểu kết nối

**User federation** thường nói đến việc Keycloak kết nối nguồn người dùng ngoài như LDAP, với cách tra cứu, nhập hoặc đồng bộ tùy cấu hình. **Identity brokering** là việc Keycloak chuyển xác thực đến một IdP khác qua giao thức như OIDC hoặc SAML rồi xử lý danh tính trả về.

Hai kiểu này có thể cùng tồn tại nhưng không có cùng bộ kiểm tra. Đăng nhập thành công qua IdP không chứng minh đồng bộ LDAP đúng, và ngược lại.

### 6.2. Với nguồn người dùng như LDAP

Kiểm tra theo cách triển khai thực sự đang dùng:

| Nhóm | Ca kiểm thử đại diện |
|---|---|
| Kết nối | TLS, chứng chỉ, tài khoản kết nối, timeout và lỗi kết nối |
| Tìm người dùng | Tên đăng nhập, phân biệt hoa/thường theo chính sách, thuộc tính tìm kiếm |
| Người dùng mới | Người chưa từng đăng nhập hoặc chưa được nhập vào Keycloak |
| Người dùng đã có | Tài khoản đã được nhập hoặc có dữ liệu lưu tạm theo cấu hình |
| Trạng thái | Tài khoản bị khóa, vô hiệu hóa hoặc xóa ở nguồn ngoài |
| Thuộc tính | Email, họ tên, định danh ổn định và thuộc tính tùy chỉnh |
| Group/role | Ánh xạ thành viên, nhóm lồng nhau nếu được dùng và cách xử lý thay đổi |
| Đồng bộ | Đồng bộ ban đầu, thay đổi sau đó và báo cáo lỗi |
| Ghi dữ liệu | Chỉ kiểm tra nếu chế độ cấu hình cho phép và trên nguồn thử nghiệm |
| Mất nguồn | Hành vi đăng nhập và quản trị khi nguồn ngoài không khả dụng |

Cache hoặc dữ liệu đã nhập có thể che một lỗi kết nối: người dùng cũ đăng nhập được trong khi người dùng mới không được tìm thấy. Vì vậy, luôn có cả fixture cũ và mới.

Hành vi khi nguồn ngoài mất khả dụng phải được xác định theo cấu hình và chính sách đang áp dụng. Không giả định mọi tài khoản tiếp tục đăng nhập được hoặc mọi tài khoản bị chặn như nhau.

### 6.3. Với IdP OIDC/SAML bên ngoài

Kiểm tra ít nhất:

- Người dùng đã liên kết đăng nhập lại đúng tài khoản.
- Người dùng mới đi qua đúng luồng đăng nhập lần đầu.
- Hủy đăng nhập hoặc IdP trả lỗi được xử lý an toàn.
- Thuộc tính thiếu hoặc thay đổi được ánh xạ theo hợp đồng.
- Email hoặc tên trùng với tài khoản hiện có không gây tự động liên kết ngoài chính sách.
- Yêu cầu mức xác thực hoặc MFA từ IdP được xử lý đúng nếu tổ chức sử dụng chúng.
- Logout và trạng thái phiên giữa hai bên phù hợp với chức năng đã cam kết.

Một email giống nhau không tự nó chứng minh hai danh tính là cùng một người. Các ca kiểm tra liên kết tài khoản phải dựa trên chính sách xác minh quyền sở hữu và mức tin cậy đã định.

### 6.4. Đừng chỉ kiểm tra ngay sau khi đồng bộ

Một số lỗi chỉ xuất hiện sau lần đồng bộ tiếp theo, khi token refresh, khi dữ liệu lưu tạm hết hạn hoặc khi người dùng đổi thuộc tính ở nguồn ngoài. Cần có ca kiểm thử theo chuỗi trạng thái, ví dụ:

```text
Người dùng đăng nhập lần đầu
→ nguồn ngoài đổi group
→ chạy cơ chế cập nhật theo cấu hình
→ đăng nhập hoặc lấy token mới theo kế hoạch
→ xác nhận quyền được cấp/thu hồi đúng
```

Nếu một access token cũ còn hiệu lực, ứng dụng có thể tiếp tục nhìn thấy quyền cũ theo thiết kế. Cần phân biệt thời gian cập nhật dữ liệu người dùng, thời điểm phát hành token mới và thời điểm API ngừng chấp nhận token cũ.

## 7. Kiểm thử theme: giao diện là một phần của luồng bảo mật

Theme không chỉ là màu sắc và logo. Một giao diện có thể hiển thị đẹp nhưng làm mất trường cần thiết, dùng endpoint cũ hoặc khiến người dùng không thể hoàn tất MFA và khôi phục tài khoản.

### 7.1. Kiểm tra mọi trang quan trọng

Tập trang cần kiểm tra phụ thuộc vào tính năng đang dùng, thường bao gồm:

- Đăng nhập và chọn nhà cung cấp danh tính.
- Đăng ký và xác minh email nếu được bật.
- Nhập hoặc đăng ký phương thức MFA.
- Đổi và đặt lại mật khẩu.
- Các hành động bắt buộc của người dùng.
- Đồng ý cấp quyền nếu được sử dụng.
- Trang lỗi, hết hạn, hủy thao tác và đăng xuất.
- Email giao dịch và liên kết hành động liên quan.

Trang chỉ xuất hiện trong nhánh lỗi thường ít được xem trước nâng cấp. Tuy nhiên, chính nó quyết định người dùng có thể tự khôi phục khi gặp sự cố hay phải nhờ hỗ trợ.

### 7.2. Kiểm tra chức năng, khả năng tiếp cận và thiết bị

| Góc kiểm tra | Điều cần xác nhận |
|---|---|
| Form | Trường bắt buộc, tên trường, dữ liệu ẩn và điểm gửi form phù hợp với phiên bản |
| Điều hướng | Nút tiếp tục, quay lại, hủy, chọn phương thức khác và liên kết hỗ trợ hoạt động |
| Bàn phím | Thứ tự focus, gửi form và thao tác không cần chuột |
| Nhãn và lỗi | Nhãn gắn với trường, lỗi dễ hiểu, không chỉ dựa vào màu |
| Trình đọc màn hình | Nội dung và trạng thái quan trọng có thể nhận biết |
| Di động | Không che nút, không tràn trang hoặc làm mất trường nhập |
| Ngôn ngữ | Tiếng Việt, dấu, chuỗi dài và ngôn ngữ dự phòng hiển thị đúng |
| Trình quản lý mật khẩu | Trường thông tin xác thực có thể được dùng theo chính sách |
| Trình duyệt/thiết bị | Cookie, chuyển hướng và phương thức xác thực thiết bị hoạt động |

So sánh ảnh chụp giúp phát hiện bố cục lệch, nhưng không phát hiện một form gửi sai hoặc một nút không nhận focus. Kết hợp kiểm tra hình ảnh, thao tác trình duyệt và kiểm tra chức năng.

### 7.3. Kiểm tra bảo mật của theme

Các điểm cần chú ý:

- Dữ liệu hiển thị từ người dùng hoặc IdP được xử lý phù hợp, không chèn thành mã thực thi.
- Theme không đưa mật khẩu, token, mã MFA hoặc liên kết bí mật vào log, URL ngoài hay dịch vụ phân tích không được phép.
- Script, stylesheet và tài nguyên ngoài phù hợp với chính sách nội dung và độ tin cậy của tổ chức.
- Biểu mẫu giữ các cơ chế bảo vệ do nền tảng cung cấp theo đúng phiên bản.
- Thông báo lỗi không tiết lộ thông tin nhạy cảm vượt chính sách.

Không nới chính sách nội dung hoặc loại bỏ cơ chế bảo vệ form chỉ để theme cũ chạy lại. Sửa theme theo hợp đồng được hỗ trợ và kiểm tra lại các trang bị ảnh hưởng.

Khi kiểm tra email, dùng nơi nhận thử nghiệm. Xác nhận liên kết có hostname đúng, còn hạn theo chính sách và chỉ dùng được trong điều kiện được thiết kế; không đưa liên kết còn hiệu lực vào báo cáo chia sẻ rộng.

## 8. Kết hợp năm thành phần bằng các kịch bản đầu cuối

Kiểm thử riêng từng thành phần giúp tìm nguyên nhân, nhưng không thay thế kiểm thử liên thông. Một bộ kịch bản đầu cuối tiêu biểu:

### Kịch bản A: người dùng nội bộ có MFA

```text
Ứng dụng OIDC khởi tạo đăng nhập
→ theme hiển thị đúng màn hình
→ federation tìm đúng người dùng
→ flow yêu cầu MFA theo chính sách
→ mapper phát hành quyền và thuộc tính được phép
→ ứng dụng/API chấp nhận thao tác đúng quyền
→ thao tác ngoài quyền bị từ chối
```

### Kịch bản B: người dùng mới qua IdP ngoài

```text
Client đưa người dùng sang IdP
→ IdP trả danh tính
→ flow lần đầu xử lý tạo/liên kết tài khoản đúng chính sách
→ mapper áp dụng thuộc tính cần thiết
→ theme hiển thị hành động bổ sung nếu có
→ người dùng vào đúng tenant và đúng quyền
```

Phải có một ca biến thể với email trùng hoặc thiếu thuộc tính để chứng minh không liên kết hoặc cấp quyền sai.

### Kịch bản C: quyền vừa bị thu hồi

```text
Người dùng có quyền ở trạng thái ban đầu
→ nguồn quản lý thu hồi quyền
→ cơ chế cập nhật dữ liệu diễn ra theo cấu hình
→ token hoặc phiên mới phản ánh thay đổi theo chính sách
→ tài nguyên được bảo vệ từ chối thao tác
```

Ghi riêng hành vi của token cũ còn hạn. Nếu yêu cầu thu hồi khẩn cấp, phải kiểm tra cơ chế thực thi yêu cầu đó tại cả Keycloak và ứng dụng.

### Kịch bản D: phục hồi dữ liệu hoặc nâng cấp

Tạo một tập fixture ở trạng thái trước chuyển đổi, thực hiện đúng quy trình dự kiến, rồi chạy lại các kịch bản trên. Bổ sung người dùng tạo mới sau chuyển đổi để phát hiện trường hợp dữ liệu cũ đọc được nhưng ghi mới bị lỗi.

## 9. Cấu trúc một ca kiểm thử có thể lặp lại

Một ca kiểm thử tốt cần có tiền điều kiện, thao tác và kết quả đủ rõ để người khác chạy lại. Mẫu sau là mô tả quản lý kiểm thử tự định nghĩa, không phải cấu hình Keycloak:

```yaml
test_case:
  id: IAM-FLOW-MFA-001
  purpose: required-mfa-is-enforced
  components: [client, flow, theme, mapper]
  preconditions:
    realm_fixture: workforce-test
    client_fixture: portal-code-pkce
    user_fixture: employee-mfa-enrolled
    browser_state: no-existing-session
  actions:
    - start-login-from-portal
    - submit-valid-primary-credential
    - submit-invalid-second-factor
    - verify-no-successful-login
    - retry-with-valid-second-factor
    - call-protected-resource
  expected:
    invalid_second_factor_rejected: true
    valid_login_completes: true
    required_resource_access_matches_policy: true
    unrelated_admin_action_denied: true
  evidence:
    include: [timestamp, deployment-reference, case-result, redacted-error]
    exclude: [password, otp, token, recovery-link]
  cleanup:
    - end-test-session
    - reset-fixture-state-if-needed
```

Mẫu thực tế cần bổ sung chính xác thao tác, mã lỗi hoặc điều kiện quan sát phù hợp với hệ thống. Không dùng một mô tả mơ hồ như “MFA hoạt động” làm kết quả mong đợi duy nhất.

## 10. Tổ chức tự động hóa và kiểm tra thủ công

### 10.1. Tự động hóa phần ổn định và có giá trị

Phù hợp để tự động hóa:

- Kiểm tra discovery và các endpoint đang dùng.
- Các luồng token của fixture được thiết kế cho kiểm thử.
- Hợp đồng claims và quyết định cho phép/từ chối của API.
- Trình duyệt đi qua các trang, trường và nhánh lỗi ổn định.
- Diff cấu hình đã che bí mật và so sánh ảnh ở mức hợp lý.
- Dọn trạng thái fixture để lần chạy sau có tiền điều kiện rõ ràng.

Không dùng cơ chế bỏ qua MFA trong môi trường thử nghiệm làm bằng chứng MFA hoạt động. Nếu cần tài khoản chuyên biệt để kiểm tra phần khác, ghi rõ phần MFA bị loại khỏi ca đó và có ca riêng xác minh MFA thật.

### 10.2. Giữ phần cần người quan sát

Kiểm tra thủ công vẫn cần cho các tương tác thiết bị, khả năng tiếp cận, ngôn ngữ và những nhánh không thể mô phỏng đủ sát. Chọn phạm vi thủ công theo rủi ro, đồng thời ghi bằng chứng có thể truy nguyên.

Thử nghiệm khả năng chịu tải là một hoạt động khác với kiểm tra hồi quy chức năng. Có thể kết hợp ở mức phù hợp, nhưng một bài kiểm tra nhiều yêu cầu HTTP thành công không thay cho việc xác minh quyền và luồng người dùng.

### 10.3. Tránh bài kiểm tra làm nhiễu kết quả

Các nguyên nhân nhiễu thường gặp:

- Dùng lại cookie hoặc phiên từ lần chạy trước.
- Nhiều ca thay đổi cùng một người dùng hoặc client.
- Chờ bằng thời lượng cố định trong khi tác vụ đồng bộ có độ trễ biến động.
- Dùng dữ liệu thay đổi ngoài quyền kiểm soát của bộ kiểm thử.
- Bỏ qua lỗi chỉ vì chúng xuất hiện không đều.

Nên đợi một điều kiện quan sát được với thời hạn rõ ràng, tạo fixture riêng khi cần và ghi trạng thái ban đầu. Khi cần kiểm tra cache hoặc phiên sẵn có, cố ý chuẩn bị trạng thái đó thay vì vô tình kế thừa nó.

## 11. Tiêu chí mở dịch vụ và cách xử lý kết quả không đạt

Các ca bắt buộc phải được chọn trước khi chạy dựa trên mức quan trọng của client, tenant và luồng danh tính. Ví dụ về điều kiện chặn mở dịch vụ:

- Có đường bỏ qua MFA hoặc liên kết tài khoản ngoài chính sách.
- Có cấp thừa quyền, lộ dữ liệu nhạy cảm hoặc sai ranh giới tenant.
- Một client quan trọng không đăng nhập, refresh hoặc xác minh token được.
- Người dùng nguồn ngoài không thể truy cập theo phạm vi đã cam kết.
- Theme làm một luồng bắt buộc không thể hoàn tất.
- Không xác định được nguyên nhân của sai lệch bảo mật.

Một lỗi hiển thị nhỏ có thể được chấp nhận theo quy trình của tổ chức nếu không ảnh hưởng chức năng, khả năng tiếp cận hoặc bảo mật. Quyết định phải có người chịu trách nhiệm và thời hạn sửa. Không hạ tiêu chí sau khi chạy chỉ để báo cáo thành công.

Với mỗi ca không đạt, phân loại:

| Nhóm nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Cấu hình | Client scope hoặc flow binding sai | Sửa cấu hình đã duyệt và chạy lại phạm vi liên quan |
| Thay đổi được hỗ trợ | Hành vi mới chặt hơn làm client cũ bị từ chối | Cập nhật client hoặc kế hoạch chuyển tiếp an toàn |
| Dữ liệu | Thuộc tính hoặc liên kết bị thiếu sau phục hồi | Điều tra tính đầy đủ và quy trình chuyển đổi/phục hồi |
| Phụ thuộc ngoài | LDAP, IdP, SMTP hoặc DNS lỗi | Xác minh kết nối và hợp đồng với phụ thuộc |
| Theme/phần mở rộng | Form hoặc giao diện không tương thích | Sửa artifact, kiểm tra lại luồng chức năng và bảo mật |
| Bộ kiểm thử | Fixture bị nhiễu hoặc kỳ vọng không đúng | Sửa dựa trên bằng chứng; giữ nguyên yêu cầu nghiệp vụ |

Sau một sửa đổi, chạy lại ca lỗi và các ca chịu tác động của cùng thay đổi. Khi đổi mapper quyền hoặc cấu trúc flow, phạm vi hồi quy thường rộng hơn một màn hình bị lỗi.

## 12. Báo cáo có ích cho quyết định vận hành

Báo cáo nên nêu rõ:

- Bộ phiên bản, cấu hình và dữ liệu đã kiểm tra.
- Danh sách client, flow, mapper, nguồn federation, theme và tenant trong phạm vi.
- Các ca bắt buộc đạt, không đạt hoặc chưa chạy, cùng lý do.
- Thay đổi hành vi có chủ đích và bằng chứng chấp thuận.
- Những phần được giả lập hoặc không đại diện production.
- Sai lệch còn lại, tác động, người xử lý và hạn hoàn thành.
- Kết luận có đáp ứng điều kiện mở dịch vụ đã định hay không.

Bằng chứng có thể gồm thời điểm chạy, tham chiếu log đã che dữ liệu, tóm tắt claims, ảnh giao diện đã xử lý thông tin cá nhân và kết quả gọi API. Chỉ lưu dữ liệu cần thiết, kiểm soát quyền truy cập và không phát tán bí mật trong hệ thống quản lý lỗi.

Một bộ kiểm thử đáng tin cậy phải phát hiện cả hai phía của sai lệch: người hợp lệ không thể dùng dịch vụ và người không có quyền lại truy cập được. Khi client, flow, mapper, federation và theme được kiểm tra riêng rồi kết nối trong các kịch bản đầu cuối, đội vận hành có cơ sở cụ thể để quyết định một bản phục hồi hoặc nâng cấp đã sẵn sàng phục vụ.