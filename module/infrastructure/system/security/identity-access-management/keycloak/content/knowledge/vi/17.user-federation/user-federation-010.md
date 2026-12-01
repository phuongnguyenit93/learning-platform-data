# Đổi mật khẩu, khóa tài khoản và xóa người dùng từ nguồn ngoài

Khi Keycloak liên kết người dùng từ LDAP, Active Directory hoặc một kho người dùng bên ngoài, hồ sơ hiển thị trong Keycloak không nhất thiết là nơi sở hữu mật khẩu hay trạng thái tài khoản. Một thao tác “reset”, “disable” hoặc “delete” có thể tác động đến nguồn ngoài, dữ liệu cục bộ, phiên đăng nhập hoặc chỉ một phần trong số đó.

Muốn vận hành an toàn, cần trả lời được ba câu hỏi cho từng thao tác: hệ thống nào có thẩm quyền, thay đổi được ghi ở đâu và đến khi nào ứng dụng thực sự ngừng chấp nhận truy cập. Bài học này tập trung vào User federation, đặc biệt là LDAP/Active Directory, với các nguyên tắc có thể áp dụng khi đánh giá provider lưu trữ người dùng khác. Đây không phải quy trình quản trị tài khoản của Identity Provider được kết nối qua Identity Brokering OIDC/SAML.

## 1. Mô hình vòng đời: một người dùng, nhiều trạng thái

Giả sử một nhân viên có:

- Tài khoản gốc trong LDAP.
- Bản ghi người dùng đã import và liên kết với provider tại Keycloak.
- Mật khẩu được xác thực ở LDAP, hoặc thông tin xác thực cục bộ nếu mô hình đã cho phép.
- Phiên SSO tại Keycloak.
- Phiên ứng dụng, refresh token và access token do các client sử dụng.

Các lớp này không cùng một đối tượng và không có vòng đời hoàn toàn đồng nhất.

```mermaid
flowchart LR
    S[(Nguồn người dùng bên ngoài)] -->|Đọc, xác thực hoặc ghi theo provider| K[Người dùng liên kết trong Keycloak]
    K --> P[Phiên SSO và phiên client]
    P --> T[Token được phát hành]
    T --> A[Ứng dụng và API]
    A --> L[Phiên hoặc dữ liệu ứng dụng]
```

Khóa tài khoản ở nguồn không sửa lại access token đã ký. Xóa một bản ghi cục bộ không bảo đảm tài khoản LDAP đã bị xóa. Reset mật khẩu tại LDAP không bảo đảm một mật khẩu cục bộ khác đã được thay đổi.

Do đó, quy trình vòng đời phải bao phủ cả dữ liệu danh tính và khả năng truy cập đang tồn tại.

## 2. Chốt nguồn có thẩm quyền trước khi thao tác

Một bảng quyền sở hữu tối thiểu:

| Thành phần | Nguồn có thẩm quyền cần xác định | Câu hỏi vận hành |
|---|---|---|
| Mật khẩu | LDAP, AD hoặc kho thông tin xác thực được chỉ định | Đổi tại đâu? Có thông tin xác thực cục bộ không? |
| Trạng thái được phép đăng nhập | Nguồn ngoài, Keycloak hoặc kết hợp có quy tắc | Disable tại đâu có hiệu lực với mọi đường đăng nhập? |
| Liên kết federation | Keycloak và định danh ổn định của nguồn | Tài khoản được nhận diện bằng gì sau đổi tên hoặc chuyển OU? |
| Group và role | LDAP, Keycloak hoặc nhiều nguồn | Thu hồi quyền có cần nhiều thao tác không? |
| Phiên và token | Keycloak, client và ứng dụng | Thời hạn, thu hồi và kiểm tra trạng thái diễn ra thế nào? |
| Dữ liệu nghiệp vụ | Ứng dụng | Xóa tài khoản có đồng nghĩa xóa dữ liệu nghiệp vụ không? |

Đối với LDAP, edit mode là một đầu vào quan trọng:

| Edit mode | Hàm ý với đường ghi |
|---|---|
| `READ_ONLY` | Không thiết kế luồng dựa vào khả năng Keycloak ghi thay đổi về LDAP |
| `WRITABLE` | Có thể ghi theo khả năng provider, mapper, quyền bind và chính sách nguồn |
| `UNSYNCED` | Những thay đổi cục bộ được hỗ trợ không đồng bộ ngược về LDAP; có thể hình thành trạng thái khác nguồn |

Bảng này không khẳng định mọi thao tác đều được hỗ trợ ở mỗi mode. Việc đổi mật khẩu, ghi trạng thái hoặc xóa đối tượng còn phụ thuộc khả năng cụ thể của provider. Một provider tùy biến có thể cung cấp tập chức năng khác với LDAP tích hợp sẵn.

## 3. Đổi mật khẩu và reset mật khẩu là hai quy trình khác nhau

### 3.1. Đổi mật khẩu do người dùng chủ động

Luồng đổi mật khẩu thường bắt đầu từ người dùng đã đăng nhập và có thể yêu cầu xác thực lại hoặc chứng minh mật khẩu hiện tại. Với tài khoản federation, cần biết đích ghi thực tế.

```text
Người dùng yêu cầu đổi mật khẩu
→ Keycloak xác minh yêu cầu và quyền thực hiện
→ provider xác định có hỗ trợ cập nhật hay không
→ ghi vào kho thông tin xác thực được chỉ định
→ nguồn áp dụng chính sách và trả kết quả
```

Nếu LDAP là nguồn mật khẩu và provider chỉ đọc, không nên cung cấp một luồng tự phục vụ khiến người dùng tin rằng mật khẩu doanh nghiệp đã được đổi. Cần hướng dẫn đến cổng đổi mật khẩu được tổ chức phê duyệt hoặc điều chỉnh mô hình tích hợp nếu Keycloak phải tham gia đường ghi.

### 3.2. Reset mật khẩu qua quản trị hoặc khôi phục tài khoản

Reset thường không dựa vào việc biết mật khẩu cũ. Nó cần một cơ chế xác minh và phân quyền khác: hành động quản trị được cho phép hoặc luồng khôi phục đã xác minh người yêu cầu.

Có thể có nhiều kết quả khác nhau:

- Một mật khẩu mới được ghi vào LDAP.
- Một mật khẩu cục bộ được thiết lập tại Keycloak trong mô hình cho phép.
- Một required action yêu cầu người dùng đổi mật khẩu ở lần đăng nhập sau.
- Một email chứa liên kết thực hiện hành động được gửi cho người dùng.
- Yêu cầu bị từ chối vì provider không hỗ trợ ghi hoặc nguồn ngoài không chấp nhận.

Gửi được email hay tạo được required action không chứng minh rằng đường ghi cuối cùng được hỗ trợ. Cần kiểm tra toàn bộ luồng đến khi người dùng đăng nhập bằng thông tin xác thực mới.

Các hành động gửi email khôi phục phải tuân theo phạm vi quản trị và quy trình xác minh người nhận. Không trao khả năng reset mật khẩu doanh nghiệp chỉ vì một quản trị viên cần hỗ trợ một ứng dụng nhỏ.

## 4. Mật khẩu với LDAP và Active Directory

### 4.1. Import người dùng không đồng nghĩa import mật khẩu

Trong mô hình xác thực LDAP thông thường, Keycloak không lấy mật khẩu của người dùng như lấy một thuộc tính hồ sơ. Nó dùng cơ chế của provider để kiểm tra thông tin xác thực với nguồn ngoài.

Vì vậy, sau khi import người dùng:

- Bản ghi họ tên hoặc email cục bộ không chứng minh có mật khẩu cục bộ.
- Không thể suy rằng bỏ kết nối LDAP thì tài khoản sẽ tiếp tục đăng nhập được bằng mật khẩu cũ.
- Thao tác unlink hoặc di chuyển tài khoản phải có kế hoạch riêng cho thông tin xác thực.

### 4.2. Writable vẫn chịu quyền và chính sách của thư mục

Đổi mật khẩu qua Keycloak có thể thất bại dù provider đã đặt `WRITABLE`, chẳng hạn do:

- Tài khoản kết nối không có quyền thực hiện thao tác đó.
- Mật khẩu không đáp ứng lịch sử, độ dài hoặc độ phức tạp của nguồn.
- Nguồn phân biệt quyền tự đổi mật khẩu và quyền quản trị reset.
- Giao thức hoặc kết nối chưa đáp ứng điều kiện bảo vệ mật khẩu mà thư mục yêu cầu.
- Tài khoản đang ở một trạng thái không cho phép thao tác dự kiến.

Với AD, chính sách và cơ chế mật khẩu có những yêu cầu riêng. Không xử lý mật khẩu như một trường văn bản LDAP thông thường hoặc tự xây thao tác ghi thuộc tính để bỏ qua provider.

Kênh truyền thông tin xác thực phải được bảo vệ bằng cấu hình TLS phù hợp và xác minh chứng chỉ. Không dùng việc tắt xác minh chứng chỉ như cách khắc phục lâu dài cho lỗi đổi mật khẩu.

### 4.3. Unsynced có thể tạo hai kho thông tin xác thực

Trong mô hình unsynced cho phép thiết lập mật khẩu cục bộ, mật khẩu Keycloak có thể khác mật khẩu LDAP:

```text
Ban đầu:
  Đường xác thực dùng LDAP theo cấu hình.

Sau khi thiết lập mật khẩu cục bộ được hỗ trợ:
  Keycloak có thông tin xác thực cục bộ.
  LDAP không được đổi mật khẩu bởi thao tác cục bộ đó.
```

Phải kiểm chứng mật khẩu nào được chấp nhận trong cấu hình đang sử dụng, trước và sau khi có thông tin xác thực cục bộ. Không dựa vào phỏng đoán về thứ tự kiểm tra hoặc cơ chế fallback.

Một rủi ro vận hành điển hình là bộ phận hỗ trợ reset mật khẩu LDAP nhưng người dùng vẫn đăng nhập Keycloak bằng mật khẩu cục bộ khác. Rủi ro nghiêm trọng hơn xuất hiện nếu quy trình thu hồi chỉ tác động tới LDAP trong khi một đường xác thực cục bộ vẫn được phép hoạt động.

## 5. “Khóa tài khoản” có thể chỉ nhiều trạng thái khác nhau

| Trạng thái | Mục tiêu | Điều cần phân biệt |
|---|---|---|
| Disable tại nguồn ngoài | Chặn sử dụng tài khoản theo chính sách nguồn | Keycloak có đọc và thực thi đúng trạng thái đó không? |
| Khóa do nguồn ngoài phát hiện đăng nhập sai | Giảm đoán mật khẩu hoặc phản ứng theo chính sách nguồn | Không nhất thiết cùng cơ chế với disable hành chính |
| Disable người dùng tại Keycloak | Chặn theo trạng thái tài khoản tại Keycloak | Có bị ảnh hưởng bởi mapper, đồng bộ hoặc nguồn có thẩm quyền không? |
| Khóa tạm thời do brute-force protection của Keycloak | Hạn chế thử thông tin xác thực tại Keycloak | Không mặc nhiên khóa tài khoản tại LDAP |
| Thu hồi phiên | Dừng hoặc hạn chế khả năng tiếp tục dùng phiên | Không thay đổi mật khẩu hay tự xóa tài khoản |

Một người có thể đồng thời bị khóa ở nguồn ngoài và bị hạn chế tại Keycloak. Xóa trạng thái khóa ở một lớp chưa chắc khôi phục đăng nhập ở lớp còn lại.

### 5.1. LDAP không có một thuộc tính enabled chung cho mọi thư mục

Không nên mặc định mọi LDAP có trường `enabled=true/false` mà Keycloak tự hiểu. Cơ chế trạng thái phụ thuộc loại thư mục, schema và mapper.

Với AD, mapper chuyên biệt có thể đưa một số trạng thái tài khoản hoặc mật khẩu từ các thuộc tính AD vào Keycloak. Cần kiểm tra đúng chức năng được hỗ trợ; trạng thái disabled, mật khẩu hết hạn và lockout không phải ba tên gọi của cùng một cờ.

Với LDAP khác, tổ chức có thể sử dụng password policy hoặc thuộc tính tùy biến. Nếu provider không diễn giải thuộc tính đó, việc quản trị viên đổi giá trị trong LDAP chưa đủ chứng minh mọi đường đăng nhập Keycloak bị chặn.

### 5.2. Vô hiệu hóa cục bộ có thể xung đột với dữ liệu nguồn

Nếu trạng thái tài khoản được mapper lấy từ LDAP, một thay đổi cục bộ cần được đánh giá cùng quy tắc đọc và đồng bộ. Không thiết kế quy trình ứng cứu dựa trên giả định một cờ cục bộ chắc chắn tồn tại nguyên trạng sau mọi lần đọc nguồn.

Ngược lại, nếu tổ chức giữ một trạng thái chặn riêng tại Keycloak, cần tài liệu hóa cách nó phối hợp với trạng thái LDAP và ai được phép gỡ chặn.

Mục tiêu là có một đường chặn khẩn cấp đã kiểm chứng, thay vì thử các nút “disable”, “clear failures” và “logout” trên tài khoản thật đến khi thấy kết quả mong muốn.

## 6. Mật khẩu mới và tài khoản bị khóa không tự kết thúc mọi quyền truy cập

Một access token JWT đã phát hành là dữ liệu được ký tại một thời điểm. API chỉ xác minh token cục bộ có thể tiếp tục chấp nhận nó đến hết hạn nếu không có cơ chế kiểm tra trạng thái bổ sung phù hợp.

Đồng thời:

- Phiên ứng dụng có thể tồn tại độc lập với phiên SSO.
- Refresh token và phiên Keycloak có cơ chế kiểm tra và vòng đời riêng.
- Offline access, nếu được sử dụng, cần được xét riêng trong quy trình thu hồi.
- Hành vi logout tại ứng dụng phụ thuộc tích hợp front-channel/back-channel hoặc cơ chế mà ứng dụng thực sự triển khai.

Đổi mật khẩu vì nghi ngờ lộ thông tin xác thực nên đi cùng đánh giá thu hồi phiên và token. Không xem việc đổi mật khẩu là bằng chứng đủ rằng kẻ đang giữ một phiên hợp lệ đã mất truy cập.

Ví dụ yêu cầu vận hành:

```text
Yêu cầu: nhân viên nghỉ việc không được gọi API sau thời hạn T.

Cần kiểm tra:
  - Chặn đăng nhập mới tại nguồn và Keycloak theo thiết kế.
  - Chặn khả năng tiếp tục lấy token từ phiên/refresh token liên quan.
  - Xử lý phiên ứng dụng.
  - Giới hạn hiệu lực access token đã phát hành hoặc dùng cơ chế kiểm tra phù hợp.
  - Xem xét offline access nếu đã cấp.
```

Không chỉ đo thời gian xuất hiện cờ disabled trên giao diện quản trị; hãy đo đến khi API từ chối truy cập theo yêu cầu.

## 7. Xóa người dùng: phải chỉ rõ xóa ở đâu

### 7.1. Xóa tại nguồn ngoài

Khi một tài khoản bị xóa khỏi LDAP, Keycloak có thể vẫn còn bản ghi đã import, quan hệ role/group cục bộ hoặc phiên liên quan cho đến khi các cơ chế tương ứng xử lý chúng.

Thời điểm phát hiện và cách xử lý người dùng không còn hợp lệ phụ thuộc provider, đường truy vấn và cấu hình. Không coi việc bật lịch đồng bộ là bằng chứng rằng mọi trường hợp xóa tại nguồn sẽ được đối soát và dọn ngay.

Đặc biệt, đồng bộ “changed users” thường dựa vào khả năng truy vấn đối tượng đã thay đổi. Một đối tượng đã bị xóa không còn xuất hiện như một đối tượng thông thường để đọc thuộc tính cập nhật. Cần kiểm chứng chiến lược phát hiện xóa của cấu hình thực tế.

Nếu nguồn ngoài là nơi duy nhất xác thực mật khẩu, xóa tài khoản thường làm đường xác thực đó không còn hoạt động. Nhưng kết luận này vẫn chưa xử lý phiên, token đã cấp hoặc thông tin xác thực cục bộ có thể tồn tại.

### 7.2. Xóa qua giao diện hoặc API người dùng của Keycloak

Đối với người dùng federation, thao tác xóa không nên bị hiểu mặc nhiên là “chỉ xóa bản sao”. Tùy provider và chế độ ghi, thao tác có thể được chuyển đến nguồn ngoài hoặc bị từ chối vì nguồn chỉ đọc.

Trước khi cho phép quản trị viên sử dụng thao tác này, cần xác nhận:

- Nó có gọi đường xóa người dùng của provider không?
- LDAP có thực sự mất đối tượng không?
- Nếu nguồn từ chối, Keycloak và giao diện báo lỗi như thế nào?
- Role, group, phiên và dữ liệu cục bộ liên quan được xử lý ra sao?

Không đánh giá ngữ nghĩa chỉ từ tên nút hoặc HTTP method. Hãy dùng tài khoản thử nghiệm và quan sát dữ liệu từ cả hai phía.

### 7.3. Xóa người dùng đã import khỏi dữ liệu cục bộ

Các thao tác quản lý provider như loại bỏ người dùng đã import có mục đích khác với xóa tài khoản nguồn. Nếu tài khoản vẫn tồn tại và còn trong phạm vi truy vấn LDAP, nó có thể lại được tìm thấy hoặc import theo cấu hình.

Do đó, xóa bản ghi import không phải phương án chặn vĩnh viễn một nhân viên nghỉ việc.

Nó cũng có thể làm mất hoặc ảnh hưởng dữ liệu chỉ tồn tại tại Keycloak và các liên kết sử dụng định danh nội bộ. Cần kiểm kê trước khi thực hiện, đặc biệt khi thao tác theo lô.

### 7.4. Unlink và gỡ provider là thao tác khác

Unlink là thay đổi quan hệ giữa người dùng và provider, không đồng nghĩa xóa nguồn. Nếu người dùng trở thành tài khoản cục bộ, cần xác định họ sẽ xác thực bằng gì và trạng thái vòng đời sau đó do ai quản lý.

Gỡ provider có phạm vi ảnh hưởng rộng hơn một tài khoản. Không dùng gỡ provider như cách xử lý sự cố riêng lẻ của một người dùng.

Cũng không suy rằng xóa user tại Keycloak tự xóa dữ liệu nghiệp vụ trong mọi ứng dụng. Dữ liệu đó thường có quy trình lưu giữ và xử lý riêng.

## 8. Tránh tái cấp quyền do tái tạo hoặc tái import tài khoản

Giả sử tài khoản `minh.tran` bị xóa rồi một người khác được cấp lại cùng username. Tên giống nhau không chứng minh đó là cùng một danh tính.

Cần kiểm tra cách provider dùng định danh ổn định của nguồn để liên kết tài khoản. Những yếu tố có thể đổi gồm username, email và DN; chúng không phải lúc nào cũng là định danh bất biến.

Rủi ro cần xử lý:

- Tài khoản mới vô tình nhận role cục bộ còn gắn với danh tính cũ.
- Ứng dụng nối nhầm hồ sơ nghiệp vụ bằng email hoặc username tái sử dụng.
- Tạo mới tài khoản làm xuất hiện một user khác trong Keycloak, trong khi ứng dụng vẫn giữ subject cũ.
- Gỡ bản import rồi import lại làm thay đổi liên kết được ứng dụng sử dụng.

Không sửa định danh hoặc ghép tài khoản thủ công chỉ để làm màn hình “trông như cũ”. Cần đối soát căn cước từ nguồn có thẩm quyền và kiểm tra cả hệ thống sử dụng danh tính đó.

## 9. Quy trình đổi mật khẩu có thể kiểm chứng

### Trước thao tác

1. Xác định đúng user và provider; tránh chọn nhầm tài khoản cùng tên hiển thị.
2. Xác định mật khẩu được quản lý tại LDAP hay cục bộ.
3. Kiểm tra quyền thực hiện và luồng xác minh người yêu cầu.
4. Xác định có cần xử lý phiên đang tồn tại do sự cố bảo mật hay không.

### Thực hiện

Dùng luồng được provider hỗ trợ. Nếu nguồn trả lỗi chính sách hoặc quyền, giữ nguyên trạng thái lỗi và hướng dẫn xử lý đúng nguyên nhân; không âm thầm chuyển sang tạo mật khẩu cục bộ chỉ để hoàn tất yêu cầu.

### Sau thao tác

- Kiểm tra đăng nhập mới bằng thông tin xác thực mới trên một phiên trình duyệt riêng.
- Kiểm tra thông tin xác thực cũ theo kịch bản được phép và không gây khóa tài khoản ngoài ý muốn.
- Nếu LDAP là đích ghi, xác minh tác động với một đường xác thực nguồn phù hợp.
- Kiểm tra phiên và khả năng lấy token theo yêu cầu của tình huống.
- Ghi audit về đối tượng, người thực hiện, thời điểm, đích thay đổi và kết quả; không ghi mật khẩu.

Một phép thử thành công phải chứng minh đúng kho thông tin xác thực đã thay đổi, không chỉ chứng minh Keycloak trả thông báo thành công.

## 10. Quy trình offboarding có thứ tự rõ ràng

Một quy trình mẫu có thể gồm:

1. **Xác định đúng danh tính và phạm vi truy cập.** Liệt kê realm/provider, client quan trọng, role/group cục bộ và mọi phương thức xác thực được phép.
2. **Chặn phát sinh truy cập mới.** Vô hiệu hóa tài khoản ở nguồn có thẩm quyền và áp dụng biện pháp Keycloak cần thiết theo đường chặn đã kiểm chứng.
3. **Xử lý phiên và quyền truy cập đang tồn tại.** Thu hồi phiên theo thiết kế, xem xét offline access và yêu cầu đối với token/API.
4. **Thu hồi quyền.** Gỡ group/role ở đúng nguồn, bao gồm quyền gán trực tiếp hoặc thừa hưởng qua nhiều đường.
5. **Xác minh từ phía ứng dụng.** Thử đăng nhập mới, refresh và gọi API với các trạng thái token phù hợp trong môi trường kiểm thử hoặc theo quy trình vận hành được duyệt.
6. **Đối soát và lưu bằng chứng.** Ghi nhận các mốc hiệu lực, lỗi nguồn và phần việc chưa hoàn tất.
7. **Xóa hoặc lưu giữ tài khoản theo chính sách.** Việc xóa có thể được thực hiện sau giai đoạn vô hiệu hóa nếu cần giữ audit, liên kết nghiệp vụ hoặc khả năng xử lý sự cố.

Thứ tự thực tế có thể điều chỉnh theo hệ thống, nhưng cần ưu tiên chặn truy cập đúng hạn trước khi dọn dữ liệu. Không dùng xóa hàng loạt làm bước đầu khi chưa hiểu đường ghi và khả năng tái import.

## 11. Kiểm thử theo ma trận trạng thái

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Tình huống | Điều cần quan sát tại Keycloak | Điều cần quan sát ở nguồn/ứng dụng |
|---|---|---|
| Đổi mật khẩu ở LDAP | Đăng nhập mới và trạng thái user | Mật khẩu nguồn đã đổi; token cũ theo vòng đời riêng |
| Đổi qua Keycloak ở writable | Kết quả provider, required action, audit | Mật khẩu LDAP thực sự đổi và chính sách được áp dụng |
| Reset ở provider chỉ đọc | Không tạo kỳ vọng thành công sai | Nguồn không bị thay đổi ngoài thiết kế |
| Thiết lập mật khẩu cục bộ ở mô hình unsynced | Kho thông tin xác thực và đường đăng nhập thực tế | LDAP không bị đổi ngoài ý muốn; offboarding vẫn có hiệu lực |
| Disable tại AD/LDAP | Thời điểm trạng thái được quan sát, đăng nhập mới | Thử API và phiên đang tồn tại theo yêu cầu |
| Khóa do brute-force tại Keycloak | Trạng thái hạn chế ở Keycloak | Không mặc nhiên coi LDAP cũng đã bị khóa |
| Gỡ khóa tại nguồn | Đăng nhập có còn bị chặn tại Keycloak không | Phân biệt khóa nguồn với cơ chế Keycloak |
| Xóa user ở nguồn | Bản import, lookup, đăng nhập, role cục bộ | Phát hiện xóa, phiên, token và dữ liệu ứng dụng |
| Xóa user qua Keycloak | Hành vi chuyển tới provider hoặc từ chối | Có xóa đối tượng nguồn hay không |
| Xóa riêng bản import | Liên kết và dữ liệu cục bộ | User có tái xuất hiện khi còn tồn tại ở LDAP không |
| Xóa rồi tạo lại cùng username | Định danh và quyền của user mới | Không nhận nhầm dữ liệu/quyền của danh tính cũ |

Khi đo hiệu lực, ghi ít nhất các mốc:

```text
T0: thao tác tại nguồn hoặc Keycloak hoàn tất
T1: Keycloak quan sát được trạng thái mới
T2: không thể đăng nhập mới
T3: không thể tiếp tục lấy token theo phiên cũ
T4: API không còn chấp nhận truy cập theo yêu cầu
```

Các mốc này không nhất thiết trùng nhau. Một kết quả kiểm thử hữu ích chỉ rõ khoảng trễ và cơ chế gây ra nó.

## 12. Xử lý lỗi và giới hạn vận hành

### Nguồn ngoài không truy cập được

Không coi lỗi kết nối là bằng chứng rằng người dùng đã bị xóa hoặc mật khẩu sai. Phân biệt lỗi tìm user, lỗi kết nối, lỗi xác thực và lỗi chính sách để tránh thực hiện các thao tác dọn dữ liệu không phù hợp.

Cũng không hứa rằng dữ liệu đã cache luôn cho phép đăng nhập khi nguồn lỗi. Cache hồ sơ và khả năng kiểm tra mật khẩu là hai vấn đề khác nhau.

### Thao tác ghi thất bại

Nếu reset, disable hoặc delete không thành công ở nguồn, quy trình cần báo rõ phần nào đã hoàn tất và phần nào thất bại. Trong tích hợp nhiều hệ thống, không mặc nhiên có một giao dịch nguyên tử bao trùm LDAP, Keycloak và mọi ứng dụng.

Ví dụ, đã thu hồi phiên nhưng chưa khóa được tài khoản nguồn có thể để người dùng đăng nhập lại. Ngược lại, đã khóa nguồn nhưng chưa xử lý access token có thể để API tiếp tục chấp nhận token cũ.

### Đồng bộ làm xuất hiện lại dữ liệu

Nếu user hoặc quyền xuất hiện lại sau khi xóa cục bộ, kiểm tra nguồn vẫn tồn tại, phạm vi provider và chế độ mapper. Không lặp lại thao tác xóa cục bộ như một giải pháp lâu dài cho dữ liệu có nguồn gốc bên ngoài.

### Audit thiếu ngữ cảnh

Một dòng “password reset succeeded” không đủ nếu không biết reset tại kho nào. Bằng chứng vận hành nên chỉ rõ hành động, định danh đối tượng, provider, người thực hiện, thời điểm và kết quả từ từng hệ thống cần thiết. Tránh ghi mật khẩu, token còn hiệu lực hoặc dữ liệu cá nhân không phục vụ mục đích kiểm toán.

Một quy trình vòng đời đáng tin cậy làm rõ cả trạng thái danh tính và trạng thái truy cập. Đổi mật khẩu, khóa tài khoản và xóa người dùng chỉ đạt mục tiêu khi tác động thực tế từ nguồn ngoài đến Keycloak và ứng dụng đã được xác nhận.