# Pairwise subject và hạn chế theo dõi chéo client

OpenID Connect dùng claim `sub` để định danh người dùng trong issuer. Nếu một OpenID Provider (OP) trả cùng một giá trị `sub` cho người dùng ở mọi client, các ứng dụng có thể đối chiếu giá trị đó để nhận ra cùng một người đang sử dụng nhiều dịch vụ. Điều này thuận tiện cho liên kết tài khoản, nhưng cũng tạo khả năng theo dõi chéo ứng dụng mà người dùng không mong muốn.

Pairwise subject identifier giải quyết một phần vấn đề bằng cách cấp cho cùng một người các giá trị `sub` khác nhau ở những nhóm client khác nhau. OP tạo định danh theo sector identifier, nhờ đó các client thuộc cùng một sector có thể nhận diện cùng người dùng trong phạm vi đã xác định, trong khi client ở sector khác không thể chỉ dựa vào `sub` để liên kết người đó.

**Pairwise subject giảm khả năng tương quan người dùng giữa các sector; nó không làm người dùng ẩn danh và không ngăn mọi hình thức theo dõi.** Thiết kế cần kết hợp lựa chọn subject type, cấu hình sector, tối thiểu hóa claim và quy trình liên kết tài khoản có sự đồng ý.

## 1. Public subject và pairwise subject

OIDC định nghĩa hai loại subject identifier chính:

- **Public subject:** OP có thể trả cùng một `sub` cho người dùng ở các client khác nhau thuộc cùng issuer. Các client có thể đối chiếu giá trị này để nhận ra cùng một người.
- **Pairwise subject:** OP trả một giá trị `sub` riêng cho từng sector identifier. Hai client ở các sector khác nhau nhận các giá trị khác nhau cho cùng một người.

Ví dụ, người dùng có định danh nội bộ `user-482` đăng nhập qua OP:

| Client | Sector | Subject type | Giá trị `sub` minh họa |
|---|---|---|---|
| Cổng nhân viên | `company.example` | Pairwise | `p_7d91...` |
| Ứng dụng lịch | `company.example` | Pairwise | `p_7d91...` |
| Cửa hàng đối tác | `partner.example` | Pairwise | `p_b204...` |
| Ứng dụng diễn đàn | `community.example` | Pairwise | `p_83a0...` |

Hai client đầu cùng sector nên có thể nhận cùng subject identifier. Các client ở sector khác nhận giá trị khác. Các giá trị trong bảng chỉ minh họa; OP tự tạo pairwise identifier theo thuật toán nội bộ và client không được tự tính hoặc suy ra định danh đó.

Với public subject, các client của cùng issuer có thể nhận một `sub` giống nhau cho cùng người dùng. Đây là cách dễ triển khai nhưng tạo một khóa tương quan trực tiếp giữa các dịch vụ. Với pairwise subject, OP giới hạn phạm vi tương quan theo sector.

### 1.1. `sub` là định danh theo issuer

Client phải coi `sub` là chuỗi opaque do issuer cấp. Không phân tích cấu trúc, không suy ra email, username hoặc ID nội bộ từ giá trị này. Định danh người dùng ở phía RP nên dùng cặp:

`(iss, sub)`

Không dùng `sub` một mình làm khóa toàn cục vì hai issuer khác nhau có thể phát hành cùng chuỗi. Không dùng email hoặc tên hiển thị thay cho `sub`: các thuộc tính này có thể thay đổi, trùng lặp hoặc được tái cấp.

Pairwise subject thường ổn định trong phạm vi issuer và sector theo chính sách của OP, nhưng không phải định danh toàn cầu. Nếu sector identifier thay đổi hoặc OP thay đổi cách tạo pairwise identifier, giá trị `sub` có thể thay đổi và ảnh hưởng đến liên kết tài khoản hiện có.

## 2. Sector identifier xác định phạm vi chia sẻ

Sector identifier là yếu tố OP dùng để nhóm các client được phép nhận cùng pairwise subject identifier. Theo OIDC Core, nếu client đăng ký `sector_identifier_uri`, sector identifier được xác định từ thành phần host của URI đó. Nếu không đăng ký thuộc tính này, OP sử dụng host của redirect URI làm sector identifier.

Ví dụ không dùng `sector_identifier_uri`:

- Client A có redirect URI `https://portal.example.com/oidc/callback`.
- Client B có redirect URI `https://calendar.example.com/oidc/callback`.
- Host khác nhau nên hai client có thể thuộc hai sector khác nhau.

Nếu hai client cần dùng chung pairwise subject, chúng có thể dùng cùng một `sector_identifier_uri` đã được OP chấp thuận. Khi đó, host của URI sector xác định sector chung dù redirect URI của từng client nằm trên host khác nhau.

### 2.1. Dùng `sector_identifier_uri`

`sector_identifier_uri` trỏ đến một tài liệu JSON chứa danh sách redirect URI của các client thuộc sector. Tài liệu cần được phục vụ qua HTTPS và đáp ứng quy tắc của OIDC. OP tải tài liệu này để kiểm tra các redirect URI đã đăng ký.

Ví dụ nội dung tài liệu sector:

```json
[
  "https://portal.example.com/oidc/callback",
  "https://calendar.example.com/oidc/callback",
  "https://reports.example.com/oidc/callback"
]
```

Giả sử các client đăng ký:

`sector_identifier_uri = https://identity-sector.example.com/oidc/sector.json`

Host `identity-sector.example.com` là sector identifier. Tài liệu JSON liệt kê các redirect URI được phép của các client trong sector đó. OP kiểm tra các URI đã đăng ký của client có nằm trong danh sách phù hợp hay không.

Tài liệu sector không phải nơi tùy ý khai báo domain để gom các ứng dụng. Tổ chức cần kiểm soát domain, quyền thay đổi file và vòng đời các redirect URI. Nếu người không có thẩm quyền sửa tài liệu, họ có thể làm thay đổi nhóm client và ảnh hưởng đến cách định danh người dùng.

### 2.2. Khi nào cần `sector_identifier_uri`?

Thuộc tính này hữu ích khi:

- Một tổ chức có nhiều client trên nhiều hostname nhưng muốn dùng cùng một sector.
- Client có nhiều redirect URI và các host của chúng không đồng nhất.
- Tổ chức muốn giữ sector ổn định khi chuyển callback giữa các host, theo điều kiện OP hỗ trợ và chấp thuận.
- Nhiều ứng dụng thuộc cùng một miền nghiệp vụ cần nhận cùng pairwise subject để hỗ trợ liên kết tài khoản nội bộ.

Nếu không có yêu cầu chia sẻ subject giữa nhiều host, dùng host của redirect URI có thể đủ. Quyết định phải tính đến quyền sở hữu domain, phạm vi liên kết mong muốn và khả năng của OP.

## 3. Cấu hình subject type khi đăng ký client

Client thường khai báo subject type mong muốn qua metadata `subject_type` trong quá trình đăng ký với OP. Các giá trị tiêu biểu là `public` và `pairwise`. OP có thể có chính sách hoặc giới hạn riêng, nên client phải kiểm tra khả năng được hỗ trợ và kết quả đăng ký thực tế.

Ví dụ metadata client minh họa:

```json
{
  "client_name": "Employee Portal",
  "redirect_uris": [
    "https://portal.example.com/oidc/callback"
  ],
  "subject_type": "pairwise",
  "sector_identifier_uri": "https://identity-sector.example.com/oidc/sector.json"
}
```

Đây là ví dụ cấu hình, không phải mọi OP đều chấp nhận cùng một tập thuộc tính hoặc quy trình đăng ký. Với đăng ký tĩnh, thuộc tính có thể được cấu hình trong cổng quản trị của OP. Với Dynamic Client Registration, client gửi metadata theo giao thức và OP phản hồi cấu hình được chấp nhận.

Client không thể tự yêu cầu một sector tùy ý rồi mặc định OP phải cấp subject theo ý muốn. OP xác minh redirect URI, tài liệu sector và quyền kiểm soát các domain theo chính sách đăng ký.

### 3.1. Khả năng hỗ trợ phải được xác nhận

Nếu OP không hỗ trợ pairwise subject hoặc không chấp nhận `sector_identifier_uri`, client không thể tự tạo ra tính chất pairwise bằng cách đổi cách lưu `sub`. Cần xác nhận:

- OP hỗ trợ subject type nào.
- Client được đăng ký với subject type nào.
- Sector identifier được tính từ redirect URI hay `sector_identifier_uri`.
- Các redirect URI có đáp ứng kiểm tra của OP không.
- Thay đổi metadata hoặc domain có ảnh hưởng đến subject đã cấp không.

Nếu ứng dụng cần hạn chế theo dõi chéo client, không nên âm thầm chuyển sang public subject chỉ vì đăng ký pairwise gặp lỗi. Cần ghi nhận khoảng trống và quyết định theo yêu cầu riêng tư của sản phẩm.

## 4. Pairwise subject hoạt động trong OIDC flow

Pairwise subject không thay đổi cấu trúc luồng OIDC. Client vẫn thực hiện Authorization Code Flow, xác minh ID token và dùng `sub` làm định danh người dùng trong issuer.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant U as User
    participant C1 as Client A
    participant C2 as Client B
    participant OP as OpenID Provider

    U->>C1: Đăng nhập
    C1->>OP: Authorization request
    OP-->>C1: ID token với pairwise sub P-A
    Note over C1,OP: Sector A

    U->>C2: Đăng nhập
    C2->>OP: Authorization request
    OP-->>C2: ID token với pairwise sub P-B
    Note over C2,OP: Sector B

    Note over C1,C2: P-A và P-B khác nhau
```

ID token minh họa của client A:

```json
{
  "iss": "https://identity.example",
  "sub": "p_7d91a4f2",
  "aud": "employee-portal",
  "iat": 1796407500,
  "exp": 1796411100
}
```

Client B có thể nhận một ID token với cùng `iss` nhưng `sub` khác. Mỗi client lưu tài khoản cục bộ bằng cặp `(iss, sub)` đã xác minh. Không dùng một subject của sector khác để tìm tài khoản nếu không có quy trình liên kết rõ ràng.

### 4.1. UserInfo phải khớp subject

Nếu client gọi UserInfo endpoint, claim `sub` trong UserInfo response phải khớp chính xác `sub` trong ID token đã xác minh. Nếu không khớp, client phải từ chối kết quả UserInfo theo quy tắc OIDC.

Quy tắc này đặc biệt quan trọng khi client dùng pairwise subject: không được lấy thông tin hồ sơ từ một luồng hoặc issuer khác rồi ghép vào tài khoản chỉ dựa trên email hoặc tên.

### 4.2. Pairwise subject không thay thế xác minh ID token

Pairwise chỉ quyết định cách OP biểu diễn subject. Client vẫn phải xác minh chữ ký ID token, issuer, audience, thời hạn, nonce nếu có và các điều kiện OIDC khác. Không được tin `sub` chỉ vì giá trị trông ngẫu nhiên hoặc có tiền tố khó đoán.

## 5. Pairwise subject hạn chế điều gì?

Giả sử một người sử dụng ba ứng dụng độc lập. Nếu OP phát public subject, các ứng dụng có thể đối chiếu `(iss, sub)` và biết rằng các tài khoản thuộc cùng một người. Với pairwise subject và ba sector riêng, mỗi ứng dụng nhận một giá trị khác nhau; việc so sánh trực tiếp `sub` không giúp chúng liên kết tài khoản.

Pairwise subject đặc biệt hữu ích khi:

- Các RP độc lập không cần biết người dùng có sử dụng dịch vụ của RP khác hay không.
- Một tổ chức muốn tách định danh giữa các sản phẩm hoặc tenant.
- Một OP cung cấp đăng nhập cho nhiều bên thứ ba và muốn giảm khả năng các bên đối chiếu người dùng.
- Ứng dụng cần một định danh ổn định trong phạm vi riêng của mình mà không dùng một ID toàn cầu.

Tuy nhiên, pairwise subject chỉ giới hạn một kênh tương quan. Nó không ngăn các RP cùng sector nhận ra người dùng, và không ngăn họ đối chiếu các dữ liệu khác.

## 6. Pairwise subject không tạo ra ẩn danh hoàn toàn

Một RP vẫn có thể nhận ra hoặc suy luận cùng người dùng qua các thuộc tính khác. Ví dụ:

- Email hoặc số điện thoại giống nhau.
- Tên, ngày sinh, địa chỉ hoặc mã nhân viên.
- Ảnh đại diện hoặc thông tin hồ sơ hiếm.
- Claim nhóm, tổ chức, vai trò hoặc tenant.
- Thời điểm đăng nhập, hành vi sử dụng và dữ liệu giao dịch.
- IP, cookie, thiết bị, browser fingerprint hoặc hệ thống phân tích bên thứ ba.
- Một mã định danh chung do ứng dụng hoặc tổ chức khác gửi trong claim tùy chỉnh.

Nếu client yêu cầu scope `email`, `profile` hoặc claim tùy chỉnh không cần thiết, OP có thể cung cấp dữ liệu đủ để liên kết tài khoản dù `sub` khác nhau. Vì vậy, cần áp dụng data minimization:

1. Chỉ yêu cầu scope và claim cần cho chức năng.
2. Không đưa global user ID, email hoặc mã nhân viên vào mọi ID token nếu RP không cần.
3. Tách dữ liệu analytics khỏi định danh đăng nhập.
4. Hạn chế chia sẻ cookie, tracking pixel và mã quảng cáo giữa các ứng dụng.
5. Không dùng cùng một khóa định danh nội bộ trong các hệ thống độc lập nếu không có lý do và cơ sở phù hợp.
6. Công bố rõ dữ liệu nào được chia sẻ giữa các dịch vụ và vì sao.

Pairwise subject là biện pháp bảo vệ quyền riêng tư ở lớp định danh OIDC. Nó cần đi cùng thiết kế dữ liệu và phân tích để tránh tạo lại khả năng theo dõi bằng một trường khác.

## 7. Liên kết tài khoản giữa các client

Một tổ chức đôi khi cần người dùng đăng nhập ở nhiều ứng dụng và liên kết tài khoản, ví dụ portal nhân viên và hệ thống đào tạo. Nếu hai client thuộc cùng sector, pairwise subject có thể giống nhau và giúp nhận diện cùng subject trong phạm vi đó. Nhưng việc dùng chung sector cũng có nghĩa các client trong nhóm có thể tương quan người dùng.

Nếu hai client thuộc sector khác nhau, subject sẽ khác. Không nên cố liên kết bằng cách so sánh `sub` hoặc giả định OP có một phép biến đổi để chuyển từ subject này sang subject khác. Pairwise identifier được thiết kế để không cho RP tự suy ra định danh chung.

Các phương án liên kết tài khoản cần có chủ đích:

- **Dùng chung sector:** phù hợp khi các ứng dụng thuộc cùng tổ chức và được phép nhận diện cùng người dùng. Cần kiểm soát thành viên sector và phạm vi dữ liệu.
- **Luồng account linking có xác thực:** người dùng chủ động đăng nhập vào cả hai tài khoản và xác nhận liên kết. Hệ thống lưu mapping nội bộ sau khi xác minh cả hai danh tính.
- **Identity broker:** broker quản lý mapping giữa các issuer/sector và phát hành định danh nội bộ phù hợp cho ứng dụng được phép.
- **Quy trình quản trị:** dùng khi tổ chức cần liên kết tài khoản nhân viên theo quy trình đã xác minh, có audit và kiểm soát truy cập.

Không nên tự động liên kết chỉ vì hai tài khoản có cùng email. Email có thể thay đổi, chưa xác minh, được dùng chung hoặc được tái cấp cho người khác. Nếu dùng email làm tín hiệu gợi ý, vẫn cần xác thực cả hai tài khoản và sự đồng ý phù hợp trước khi tạo liên kết.

## 8. Thay đổi sector và di chuyển ứng dụng

Pairwise subject phụ thuộc sector identifier. Thay đổi host của redirect URI có thể làm thay đổi sector nếu client không dùng `sector_identifier_uri`. Khi sector thay đổi, OP có thể phát hành một `sub` khác cho cùng người dùng. Điều này có thể khiến RP tạo tài khoản mới nếu không có kế hoạch migration.

Các thay đổi cần đánh giá:

- Chuyển callback từ `app-old.example` sang `app-new.example`.
- Thay `sector_identifier_uri` hoặc host của URI đó.
- Gộp hai client vào một sector.
- Tách một sector thành nhiều sector.
- Chuyển OP hoặc issuer.
- Đổi từ public subject sang pairwise subject hoặc ngược lại.

Một kế hoạch migration nên:

1. Ghi nhận issuer, subject type, sector và redirect URI hiện tại.
2. Xác định thay đổi nào làm sector identifier thay đổi theo quy tắc OP.
3. Kiểm thử với tài khoản thử nghiệm để xác nhận subject trước/sau.
4. Giữ mapping tài khoản cũ trong hệ thống nội bộ theo chính sách bảo vệ dữ liệu.
5. Yêu cầu người dùng xác thực lại hoặc thực hiện account linking có kiểm soát khi không thể xác định mapping an toàn.
6. Không xóa mapping cũ cho đến khi quá trình chuyển đổi và thời hạn lưu giữ hoàn tất.
7. Theo dõi số tài khoản không khớp, tài khoản trùng và lỗi đăng nhập sau migration.

Nếu cần giữ subject ổn định qua thay đổi redirect host, có thể cân nhắc `sector_identifier_uri` ổn định được OP chấp thuận. Không đảm bảo mọi thay đổi sector đều có thể chuyển đổi mà không đổi `sub`; phải xác nhận hành vi của OP trước khi triển khai.

## 9. Những lựa chọn thiết kế và đánh đổi

| Lựa chọn | Lợi ích | Đánh đổi |
|---|---|---|
| Public subject | Đơn giản, dễ nhận diện cùng người dùng giữa client | Tạo khả năng tương quan trực tiếp giữa client |
| Pairwise theo host redirect URI | Tách subject tự nhiên theo host | Di chuyển host có thể làm thay đổi subject |
| Pairwise với sector URI chung | Chia sẻ subject có kiểm soát giữa nhiều host/client | Các client cùng sector có thể tương quan; cần quản lý tài liệu sector |
| Sector riêng cho từng client | Giảm tương quan giữa các client | Account linking và SSO giữa các ứng dụng phức tạp hơn |
| Identity broker | Quản lý mapping tập trung và quy trình liên kết | Thêm thành phần tin cậy, dữ liệu mapping và trách nhiệm bảo vệ |

Không có một cách chia sector phù hợp cho mọi tổ chức. Ranh giới sector nên phản ánh ranh giới chia sẻ danh tính mà người dùng và tổ chức chấp nhận. Không gom các ứng dụng độc lập vào cùng sector chỉ để tiện đồng bộ tài khoản.

## 10. Bảo vệ cấu hình sector và dữ liệu định danh

Cấu hình pairwise có ảnh hưởng trực tiếp đến khả năng tương quan và liên kết tài khoản. Cần bảo vệ cả metadata client lẫn tài liệu sector:

- Giới hạn ai có thể đăng ký hoặc thay đổi `subject_type` và `sector_identifier_uri`.
- Bảo vệ domain và endpoint lưu tài liệu sector bằng HTTPS.
- Review mọi thay đổi redirect URI và danh sách URI trong tài liệu sector.
- Không cho phép client tự thêm URI không thuộc quyền kiểm soát của tổ chức.
- Lưu audit khi client được thêm, xóa hoặc chuyển sector.
- Không ghi ID token hoặc thông tin hồ sơ đầy đủ vào log.
- Giới hạn quyền truy cập mapping giữa subject pairwise và tài khoản nội bộ.
- Đặt thời hạn lưu giữ và quy trình xóa mapping theo chính sách riêng tư.

OP nên kiểm tra tài liệu sector và redirect URI khi đăng ký hoặc cập nhật client. RP nên coi thay đổi sector là thay đổi định danh có tác động dữ liệu, yêu cầu review và kiểm thử.

## 11. Kiểm thử pairwise subject

Kiểm thử cần chứng minh cả tính ổn định trong sector lẫn sự khác biệt giữa sector:

- Cùng người dùng, cùng issuer, hai client cùng sector: xác nhận `sub` giống nhau theo chính sách OP.
- Cùng người dùng, cùng issuer, hai client khác sector: xác nhận `sub` khác nhau khi dùng pairwise.
- Hai người dùng khác nhau trong cùng sector: xác nhận subject không bị trùng.
- Client đăng ký `public` và `pairwise`: xác nhận OP cấp đúng subject type đã chấp nhận.
- Dùng `sector_identifier_uri` có tài liệu JSON hợp lệ: xác nhận OP kiểm tra các redirect URI.
- Tài liệu sector không hợp lệ, không truy cập được hoặc thiếu redirect URI đã đăng ký: xác nhận đăng ký/cập nhật bị từ chối theo chính sách.
- Thay host redirect URI khi không dùng sector URI: xác nhận ảnh hưởng đến sector và `sub`.
- Thay sector URI hoặc host: kiểm tra migration và account mapping.
- Gọi UserInfo: xác nhận `sub` khớp ID token.
- Cố liên kết tài khoản bằng email trùng nhưng chưa xác thực cả hai phía: xác nhận hệ thống không tự động gộp tài khoản.
- Kiểm tra claim và scope được phát hành: bảo đảm không có global identifier không cần thiết.
- Kiểm tra log, analytics và telemetry: bảo đảm không vô tình tái tạo định danh chung giữa các sector.

Nên theo dõi tỷ lệ đăng nhập tạo tài khoản mới sau thay đổi sector, lỗi UserInfo subject mismatch, số lần account linking, thay đổi sector, claim không mong muốn và các sự kiện truy cập mapping. Chỉ số vận hành không nên chứa giá trị `sub` hoặc email thô nếu không cần; có thể dùng mã tương quan được bảo vệ.

## 12. Nguyên tắc cần nhớ

- Public subject có thể cho phép client cùng issuer đối chiếu trực tiếp một người dùng; pairwise subject tạo định danh riêng theo sector.
- Pairwise subject vẫn ổn định trong phạm vi được xác định theo chính sách OP, nhưng không phải ID toàn cầu.
- Sector identifier lấy từ host của `sector_identifier_uri` nếu có; nếu không, lấy từ host của redirect URI.
- Tài liệu `sector_identifier_uri` liệt kê redirect URI của các client trong sector và cần được bảo vệ.
- Các client cùng sector có thể nhận cùng `sub`; việc gom client vào sector là quyết định về quyền riêng tư.
- RP lưu người dùng bằng cặp `(iss, sub)`, coi `sub` là opaque và xác minh ID token theo OIDC.
- Pairwise không ngăn tương quan qua email, số điện thoại, claim tùy chỉnh, cookie, IP hoặc fingerprint.
- Account linking giữa sector cần xác thực cả hai danh tính và có quy trình rõ ràng; không tự động ghép chỉ vì email giống nhau.
- Thay đổi sector có thể làm thay đổi `sub`; cần migration và kiểm thử trước khi chuyển host hoặc provider.
- Bảo vệ cấu hình sector, giảm claim không cần thiết và kiểm soát mapping nội bộ trong toàn bộ vòng đời tài khoản.

Một thiết kế pairwise tốt phải trả lời được ứng dụng nào được phép nhận diện cùng một người, ứng dụng nào cần được tách biệt và dữ liệu nào có thể vô tình phá vỡ ranh giới riêng tư đó.

