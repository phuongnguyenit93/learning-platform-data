# First Broker Login Flow và tạo người dùng lần đầu

Một người dùng đăng nhập thành công ở nhà cung cấp danh tính bên ngoài rồi quay về Keycloak. Keycloak vẫn phải xác định danh tính đó thuộc tài khoản nào trong realm: đã có liên kết, cần tạo tài khoản mới hay đang trùng với một tài khoản hiện hữu?

**First Broker Login Flow** xử lý phần quyết định quan trọng này khi danh tính ngoài chưa có liên kết phù hợp. Cấu hình đúng giúp tiếp nhận người dùng mới thuận lợi; cấu hình sai có thể tạo tài khoản trùng, cấp quyền ngoài ý muốn hoặc liên kết nhầm vào tài khoản của người khác.

Bài này thuộc chương Identity brokering của nền tảng quản lý danh tính tập trung Keycloak. Nội dung tập trung vào vòng đời người dùng lần đầu, bằng chứng liên kết và cách kiểm thử chính sách; áp dụng chung cho IdP OIDC/SAML, không phụ thuộc ngôn ngữ lập trình của ứng dụng.

## 1. “Lần đầu” là lần đầu của liên kết nào?

Không hiểu tên flow là “chỉ chạy đúng một lần trong đời người dùng”. Điểm quan trọng là Keycloak có nhận ra một liên kết đã tồn tại giữa danh tính của provider và người dùng trong realm hay chưa.

| Tình huống | Điều cần xử lý |
|---|---|
| Danh tính ngoài đã liên kết với tài khoản trong realm | Thường tiếp tục với tài khoản đã liên kết; không tạo người dùng mới |
| Danh tính ngoài chưa liên kết và không trùng tài khoản | Đánh giá có được tạo mới hay không |
| Danh tính ngoài chưa liên kết nhưng trùng username/email theo chính sách | Xử lý tài khoản hiện hữu và bằng chứng để liên kết |
| Người dùng cũ đăng nhập qua một IdP mới | Vẫn có thể cần xử lý first broker login cho liên kết mới |
| Liên kết cũ bị gỡ hoặc định danh phía provider thay đổi | Có thể đi lại đường xử lý danh tính chưa liên kết |

Một tài khoản Keycloak đã tồn tại nhiều năm vẫn có thể gặp flow này khi lần đầu dùng một danh tính ngoài chưa liên kết. Ngược lại, việc người dùng mở một ứng dụng mới không tự làm first broker login chạy lại nếu Keycloak đã biết liên kết cần dùng.

First broker login cũng khác đăng ký công khai trên trang đăng nhập. Tắt nút hoặc thiết lập tự đăng ký không đủ để kết luận đã cấm tạo người dùng qua IdP. Chính sách tiếp nhận qua broker phải được kiểm tra riêng.

## 2. Ba kết quả phải phân biệt

Một lần xử lý có thể đi tới ba nhóm kết quả:

1. **Tạo người dùng mới:** có tài khoản trong realm và liên kết với danh tính ngoài.
2. **Liên kết tài khoản hiện có:** giữ tài khoản cũ và bổ sung liên kết sau kiểm chứng phù hợp.
3. **Từ chối hoặc chưa hoàn tất:** điều kiện không đạt, người dùng hủy, phiên hết hạn hoặc cần hoàn thành bước khác.

Không gộp “đã xác thực ở IdP”, “đã tạo người dùng” và “đã vào được ứng dụng” thành một sự kiện duy nhất. Keycloak có thể còn required actions, chính sách bổ sung và điều kiện cấp quyền trước khi ứng dụng nhận được kết quả cuối cùng.

```mermaid
flowchart TD
    A[IdP ngoài xác thực và trả kết quả] --> B[Keycloak kiểm tra kết quả giao thức]
    B --> C{Đã có liên kết phù hợp?}
    C -->|Có| D[Chọn tài khoản đã liên kết]
    C -->|Chưa| E[First Broker Login Flow]
    E --> F[Kiểm tra và hoàn thiện hồ sơ theo chính sách]
    F --> G{Có tài khoản trùng phù hợp?}
    G -->|Không| H{Cho phép tạo mới?}
    H -->|Có| I[Tạo tài khoản và thiết lập liên kết]
    H -->|Không| J[Từ chối hoặc hướng dẫn quy trình được phép]
    G -->|Có| K[Chứng minh quyền kiểm soát tài khoản đích]
    K -->|Đạt| L[Liên kết với tài khoản hiện có]
    K -->|Không đạt| J
    D --> M[Hoàn tất các bước tiếp theo của luồng]
    I --> M
    L --> M
    M --> N[Phát hành kết quả cho ứng dụng nếu đủ điều kiện]
```

Đây là sơ đồ khái niệm, không phải cấu trúc execution mặc định để import vào Keycloak. Cây flow thực tế có thể gồm subflow, điều kiện và yêu cầu khác nhau theo phiên bản hoặc cấu hình của realm.

## 3. Hiểu vai trò các bước trong flow mặc định

Các tên thường gặp gồm Review Profile, Create User If Unique, Confirm Link Existing Account và các lựa chọn xác minh tài khoản hiện có bằng email hoặc tái xác thực. Tên hiển thị và cấu trúc chi tiết cần đối chiếu trực tiếp trên phiên bản triển khai.

Tài liệu chính thức mô tả các bước và cảnh báo về việc tự liên kết tại [First login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

### 3.1. Review Profile: hồ sơ có đáp ứng yêu cầu không?

Bước xem lại hồ sơ cho phép xử lý thông tin mà IdP cung cấp và những trường còn thiếu hoặc chưa hợp lệ. Tùy cấu hình, trang có thể xuất hiện luôn, chỉ khi thiếu thông tin hoặc không xuất hiện ở nhánh thông thường.

Cần trả lời ba câu hỏi riêng:

- Trường nào bắt buộc theo User Profile và ngữ cảnh đang chạy?
- Người dùng được phép tự sửa trường nào?
- Dữ liệu nào chỉ được nhận từ nguồn được tổ chức tin cậy?

Ví dụ, người dùng có thể tự nhập tên hiển thị còn thiếu. Nhưng mã nhân viên, tenant hoặc điều kiện cấp role đặc quyền không nên trở thành trường tự nhập chỉ để biểu mẫu hoàn tất.

Keycloak User Profile cung cấp quy tắc thuộc tính, quyền xem/sửa và validation cho cả ngữ cảnh review profile khi brokering. Xem [Server Administration Guide: User Profile](https://www.keycloak.org/docs/latest/server_admin/index.html#_user-profile).

Ẩn một trường trong theme không thay thế kiểm soát quyền sửa ở phía máy chủ. Một HTTP client có thể gửi thêm dữ liệu mà giao diện không hiển thị.

### 3.2. Create User If Unique: chọn nhánh tạo mới

Chức năng này đánh giá việc tạo người dùng khi không có tài khoản xung đột theo định danh và chính sách của realm. Nếu được tạo, người dùng mới được gắn với danh tính ngoài tương ứng.

“Unique” không đồng nghĩa “đã đủ điều kiện trở thành thành viên tổ chức”. Một email chưa xuất hiện trong realm có thể thuộc người ngoài hoàn toàn. Cũng không đồng nghĩa người dùng chỉ sở hữu đúng một hộp thư hay một tài khoản trên toàn hệ thống.

Việc trùng được xác định thế nào còn liên quan đến username, email, quy tắc chuẩn hóa và các lựa chọn của realm. Không giả định mọi realm đều có cùng chính sách email duy nhất.

### 3.3. Confirm Link Existing Account: xác nhận ý định

Người dùng có thể được thông báo về một tài khoản hiện hữu và hỏi có muốn liên kết không. Bước này giúp xác nhận ý định, nhưng một nút **Đồng ý liên kết** không tự chứng minh người đang nhấn là chủ tài khoản đích.

Cần phân biệt:

```text
Xác nhận ý định:
  Tôi muốn liên kết với tài khoản được đề xuất.

Bằng chứng quyền kiểm soát:
  Tôi đã vượt qua phương thức xác minh được chấp nhận cho tài khoản đó.
```

Nếu bỏ trang xác nhận để giảm số màn hình, không được vô tình bỏ luôn phần bằng chứng quyền kiểm soát ở nhánh phía sau.

### 3.4. Xác minh tài khoản hiện có

Hai nhóm lựa chọn thường gặp là xác minh bằng email của tài khoản đích hoặc yêu cầu tái xác thực tài khoản đó. Việc phương thức nào có thể chạy tùy cấu trúc flow, cấu hình SMTP, credential và những phương thức đã liên kết.

Email xác minh cần gửi tới địa chỉ được xem là hợp lệ của tài khoản hiện hữu theo quy trình, không tùy ý chuyển sang địa chỉ mới do người đang cố liên kết nhập. Tái xác thực cần kiểm tra chính tài khoản đích; không coi việc IdP mới đã xác thực thành công là bằng chứng thay thế mặc định.

Nếu tài khoản không có mật khẩu cục bộ, phải thiết kế một phương thức được phép khác hoặc hướng dẫn liên kết từ ngữ cảnh đã xác thực. Không thêm mật khẩu tạm hoặc bỏ xác minh chỉ để tránh một màn hình bị kẹt.

## 4. Requirement và subflow quyết định đường chạy

Khi chỉnh flow, thứ tự dòng chưa đủ để hiểu hành vi. Cần đọc cây cha–con và requirement của từng execution/subflow.

| Requirement | Cách hiểu khi thiết kế |
|---|---|
| REQUIRED | Bước hoặc nhánh bắt buộc theo ngữ nghĩa của flow chứa nó |
| ALTERNATIVE | Một lựa chọn thay thế trong cấu trúc tương ứng; không có nghĩa mọi kiểm tra đều tùy ý |
| CONDITIONAL | Nhánh có hiệu lực tùy điều kiện được đánh giá |
| DISABLED | Không thực hiện bước đó |

Không suy rằng đổi mọi bước sang REQUIRED sẽ an toàn hơn. Ví dụ, một nhánh có mục đích tạo mới và một nhánh có mục đích xác minh tài khoản hiện hữu có thể là hai kết quả loại trừ nhau. Bắt buộc cả hai có thể khiến người dùng không hoàn tất được luồng.

Cũng không suy rằng đặt kiểm tra xác minh ở đâu đó trong cây là đủ. Nếu có nhánh ALTERNATIVE khác hoàn tất mà không đi qua nó, điều kiện bảo vệ có thể bị bỏ qua.

Cách đọc hữu ích là tự mô phỏng mỗi loại người dùng từ đầu tới cuối, đánh dấu nhánh nào có thể thành công, nhánh nào thất bại và thời điểm tài khoản được chọn. Những điều kiện phải có cho tất cả đường thành công cần nằm ở vị trí mà các đường đó thực sự đi qua.

## 5. Tạo người dùng đúng lúc và đúng quyền

Tạo người dùng qua lần đăng nhập đầu thường được gọi là just-in-time provisioning: tài khoản được tạo khi người đó cần truy cập và đáp ứng chính sách tiếp nhận.

### Dữ liệu khởi tạo

Một hợp đồng hồ sơ minh họa:

| Dữ liệu | Nguồn đề xuất | Quy tắc |
|---|---|---|
| Định danh ngoài ổn định | IdP và quan hệ tin cậy đã cấu hình | Không thay bằng email tự nhập |
| Username | Quy tắc realm và dữ liệu provider | Có chiến lược khi trùng hoặc thay đổi |
| Email | Claim từ IdP hoặc quy trình thu thập có xác minh | Phân biệt có giá trị với đã được xác minh |
| Tên hiển thị | IdP hoặc người dùng nếu được phép | Validation và giới hạn độ dài phù hợp |
| Mã nhân viên/đối tác | Nguồn tổ chức được chỉ định | Không cho tự khai để nhận quyền |
| Role/group ban đầu | Quy tắc cấp quyền được phê duyệt | Chỉ cấp mức tối thiểu cần thiết |

Identity provider mapper và sync mode ảnh hưởng thông tin được nhập hoặc cập nhật. Mô tả các lựa chọn nằm trong [Mapping claims and assertions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc).

### Không sao chép credential một cách ngầm định

Tài khoản biểu diễn danh tính trong Keycloak không có nghĩa mật khẩu upstream đã được sao chép vào đó. Người dùng broker có thể không có mật khẩu cục bộ. Cần rà soát riêng chính sách đổi credential, khôi phục và liên kết thêm phương thức đăng nhập.

Một tổ chức muốn buộc nhân viên luôn qua IdP doanh nghiệp phải kiểm tra các đường có thể tạo credential cục bộ, chẳng hạn luồng khôi phục hoặc thao tác quản trị. Chỉ cấu hình provider mặc định không tự chứng minh mọi đường đăng nhập khác đã bị cấm.

### Quyền mặc định phải phù hợp với người mới

Kiểm tra default roles, composite roles, default groups và mapper cấp quyền. Một first broker login tạo tài khoản thành công có thể làm người dùng nhận quyền gián tiếp qua các cấu hình này.

Tài khoản mới từ IdP đối tác có thể chỉ được quyền đọc khóa học công khai. Quyền tạo khóa học hoặc quản trị người dùng nên cần quy trình được tổ chức xác định. Đừng để tên nhóm do một nguồn ngoài ít tin cậy tự ánh xạ sang role quản trị realm.

Ứng dụng vẫn phải kiểm tra quyền ở API. Sự tồn tại của user trong realm không đồng nghĩa user được truy cập mọi client hoặc mọi tenant.

## 6. Chọn chính sách tiếp nhận trước khi sửa flow

### Mô hình A: cho phép tạo mới theo điều kiện

Phù hợp với cổng khách hàng hoặc một tập người dùng ngoài mà tổ chức cho phép tự gia nhập. Cần chỉ rõ:

- Provider nào được tin cậy để tiếp nhận người mới.
- Điều kiện membership hoặc tenant được kiểm chứng như thế nào.
- Thuộc tính nào phải có và nguồn nào được phép cung cấp.
- Tài khoản mới nhận quyền gì trước và sau bước phê duyệt.
- Điều gì xảy ra khi trùng một tài khoản hiện có.

Một domain email có thể hỗ trợ một phần chính sách, nhưng chuỗi domain đơn lẻ không tự chứng minh tư cách thành viên. Nếu dùng claim tổ chức hoặc tenant, phải hiểu IdP ký nó trong phạm vi nào và ai có thể ảnh hưởng giá trị đó.

### Mô hình B: chỉ cho tài khoản đã được chuẩn bị trước

Phù hợp khi bộ phận quản trị hoặc hệ thống nhân sự phải tạo tài khoản trước. Người chưa có tài khoản phù hợp không được tự động tạo mới khi đăng nhập từ IdP.

Trong mô hình này, cần loại bỏ đường tạo mới hoặc thay bằng cấu trúc chỉ chấp nhận tài khoản đã tồn tại, rồi kiểm tra cách chọn và xác minh tài khoản đó. Chức năng phát hiện tài khoản hiện hữu chỉ giải quyết việc tìm ứng viên; chính sách tin cậy phải quyết định có cần bằng chứng bổ sung hay không.

Nếu triển khai một luồng tự gắn tài khoản được chuẩn bị trước, phải chứng minh rằng định danh khớp không do người dùng tùy ý khai báo. Tên giống nhau hoặc email giống nhau chưa tự đủ để bỏ phần kiểm chứng.

### Mô hình C: tạo mới được, nhưng trùng thì liên kết từ tài khoản đã xác thực

Tổ chức có thể không muốn xử lý liên kết trên đường đăng nhập đầu. Với người dùng không trùng, cho phép tạo mới; với người dùng trùng, dừng và hướng dẫn đăng nhập tài khoản hiện hữu để thêm liên kết qua quy trình được phép.

Mô hình này giảm số nhánh trên first login nhưng cần trải nghiệm hướng dẫn tốt và một cơ chế liên kết tài khoản an toàn. Không hướng người dùng tạo thêm một email khác chỉ để né xung đột nếu yêu cầu nghiệp vụ là duy trì một tài khoản duy nhất.

### Auto-link là một quyết định tin cậy đặc biệt

Các thành phần tự chọn tài khoản hiện hữu có thể bỏ qua một phần tương tác xác minh nếu cấu trúc flow cho phép. Chúng chỉ phù hợp khi quá trình cấp định danh, đăng ký và thuộc tính được quản lý chặt theo mô hình tin cậy đã xác định.

Ví dụ không an toàn:

```text
IdP đối tác cho phép người dùng tự nhập email tùy ý.
Realm nội bộ có tài khoản trưởng bộ phận dùng cùng email.
First login chọn tự động tài khoản nội bộ mà không có bằng chứng khác.
Người ngoài được gắn vào tài khoản của trưởng bộ phận.
```

Không chọn auto-link chỉ để “giảm số lần bấm”. Tắt một lời nhắc là thay đổi trải nghiệm; bỏ bằng chứng quyền kiểm soát là thay đổi bảo mật của hệ thống.

## 7. Trust Email không thay thế chính sách liên kết

Cấu hình provider có thể ảnh hưởng việc Keycloak coi email từ ngoài đã được xác minh. Giá trị `email_verified`, lựa chọn Trust Email và chế độ đồng bộ cần được hiểu theo provider và phiên bản. Xem [General IdP configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

Phân biệt ba khẳng định:

1. IdP trả về chuỗi email này.
2. IdP có bằng chứng hoặc chính sách để coi email đó đã xác minh.
3. Danh tính ngoài này được phép nhận quyền của một tài khoản Keycloak hiện hữu.

Khẳng định thứ hai không tự suy ra khẳng định thứ ba trong mọi môi trường. Một email có thể được tái cấp, thay đổi hoặc mang ý nghĩa khác nhau giữa các tổ chức. Liên kết tài khoản đặc quyền thường cần bằng chứng mạnh hơn một thuộc tính có cùng giá trị.

Đối với OIDC, cặp issuer và subject có tính chất định danh khác email; quy tắc ổn định được mô tả trong [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0-errata2.html#ClaimStability).

## 8. Cấu hình trên một realm thử nghiệm

Ví dụ dùng realm `workforce-lab`, provider alias `corporate-oidc` và client `learning-web`.

1. **Ghi chính sách đích.** Chọn một trong các mô hình tiếp nhận và mô tả rõ điều kiện tạo mới, xử lý trùng, xác minh liên kết và quyền ban đầu.
2. **Xem flow hiện tại.** Vào Authentication → Flows, mở flow first broker login đang được sử dụng để hiểu cây execution và cấu hình từng bước.
3. **Tạo bản sao để thay đổi.** Đặt tên rõ, chẳng hạn `corporate-first-login-v1`, và dùng flow gốc làm điểm tham chiếu. Tránh chỉnh một flow dùng chung khi chưa biết những provider nào đang dựa vào nó.
4. **Điều chỉnh theo chính sách.** Giữ các đường tạo mới/liên kết cần thiết, kiểm tra requirement, profile review, xác minh và hành vi thất bại.
5. **Bind tại provider.** Vào Identity Providers → provider tương ứng và chọn flow ở trường First Login Flow. Đây là binding cho provider; không nhầm với việc thay browser flow của toàn realm.
6. **Đối chiếu dữ liệu.** Kiểm tra User Profile, mapper, email verification, username/email policy và default roles/groups có phù hợp không.
7. **Thử trên tập tài khoản có chủ đích.** Dùng tài khoản ngoài mới, tài khoản trùng, tài khoản hiện hữu không có mật khẩu cục bộ và trường hợp thiếu thuộc tính.
8. **Đọc kết quả cuối.** Quan sát user, liên kết, quyền và kết quả ứng dụng; không chỉ nhìn thấy không còn màn hình lỗi.

Tên giao diện và khả năng chỉnh sửa có thể khác theo phiên bản. Cây flow thật của môi trường mới là đối tượng cần kiểm chứng; một ảnh hướng dẫn của phiên bản khác không thay thế việc kiểm tra này.

### Bảng quyết định làm căn cứ kiểm thử

| Trạng thái | Được tạo mới? | Được liên kết? | Kết quả mong muốn minh họa |
|---|---|---|---|
| Danh tính mới, đủ điều kiện, không trùng | Có | Liên kết với user mới | Tạo đúng một user và chỉ cấp quyền ban đầu |
| Danh tính mới, không đủ membership | Không | Không | Dừng trước khi được truy cập ứng dụng |
| Trùng tài khoản, xác minh chủ tài khoản đạt | Không | Có | Giữ user cũ và dữ liệu nghiệp vụ của nó |
| Trùng tài khoản, xác minh không đạt hoặc hủy | Không | Không | Không thay đổi liên kết đích trái phép |
| Đã có liên kết hợp lệ | Không | Đã liên kết | Dùng đúng user hiện hữu |
| Tài khoản hiện hữu bị vô hiệu hóa | Không tạo bản thay thế để vượt chặn | Theo chính sách xử lý tài khoản | Không dùng broker làm đường vòng |

Đây là ví dụ chính sách, không phải khẳng định tất cả các hành vi trong bảng đã được bật sẵn trong realm.

## 9. Ví dụ tạo mới và xử lý trùng

### Người dùng mới được tiếp nhận

IdP doanh nghiệp trả định danh ổn định `EMP-0042`, email `mai@example.org` và dữ liệu phòng ban từ nguồn được phép. Realm chưa có liên kết hoặc xung đột phù hợp.

Chính sách cho phép tiếp nhận nhân viên thuộc tập đã được xác minh. Flow thu thập tên hiển thị còn thiếu theo User Profile, tạo user mới, thiết lập liên kết và cấp quyền tối thiểu. Nếu cần hành động bổ sung, người dùng phải hoàn tất trước khi nhận kết quả đăng nhập ứng dụng theo luồng đã thiết kế.

Lần sau, danh tính `EMP-0042` được nhận ra qua liên kết. Keycloak không nên tạo thêm một user chỉ vì email hiển thị đã đổi; hành vi cụ thể phải được kiểm thử với định danh mà provider thực sự sử dụng.

### Trùng email với một tài khoản cũ

Realm đã có user `mai-local`, email `mai@example.org`, đang gắn với lịch sử học tập. Một danh tính ngoài chưa liên kết trả cùng email.

Nhánh xử lý trùng phải kiểm chứng quyền đối với `mai-local` theo chính sách, rồi mới gắn liên kết. Tạo thêm user bằng một biến thể username để tránh lỗi có thể làm lịch sử học tập bị chia tách; tự liên kết vì email giống nhau có thể dẫn tới chiếm tài khoản.

Sau liên kết đúng, ứng dụng cần tiếp tục nhìn thấy danh tính nội bộ phù hợp để dữ liệu nghiệp vụ không bị chuyển sang một người dùng mới ngoài ý muốn. Không dùng email làm khóa duy nhất cho việc nối dữ liệu ứng dụng.

## 10. Hủy giữa chừng, đăng nhập đồng thời và tác dụng phụ

### Tạo tài khoản chưa phải hoàn tất mọi bước

Người dùng có thể được tạo rồi dừng ở một required action, hủy consent hoặc đóng trình duyệt. Không khẳng định hệ thống luôn tự xóa user khi phần cuối chưa hoàn tất.

Cần kiểm chứng trạng thái nào còn lại trong phiên bản và flow đang dùng, sau đó xác định chính sách cho tài khoản chưa hoàn tất: quyền ban đầu, thời gian giữ, nhắc hoàn thiện hoặc xử lý bởi quản trị viên.

Không cấp giấy phép đắt tiền hoặc tài nguyên nghiệp vụ chỉ vì thấy user vừa xuất hiện. Nếu có provisioning phía ứng dụng, cần dựa trên điều kiện được tổ chức xác định và có cơ chế tránh tạo trùng khi cùng một sự kiện hoặc request được xử lý lại.

### Nhiều tab hoặc nhiều request cùng lúc

Hai lần first login đồng thời có thể cùng đánh giá một danh tính hoặc định danh hiển thị. Cần kiểm thử trên topology thực tế để bảo đảm không sinh người dùng hoặc liên kết ngoài ý muốn và thông báo lỗi có thể phục hồi được.

Ràng buộc dữ liệu ở backend giúp bảo vệ tính duy nhất nhưng không tự bảo đảm trải nghiệm tốt. Sau một lỗi xung đột, người dùng có thể cần bắt đầu lại để hệ thống nhận liên kết đã được tạo bởi lần đăng nhập kia.

### Thay đổi provider và liên kết đang dùng

Đổi alias, thay upstream tenant, đổi định danh ngoài hoặc gỡ liên kết có thể làm một danh tính vốn quen thuộc trở thành danh tính chưa liên kết. Cần có kế hoạch migration và thử trên dữ liệu mẫu; không coi việc chạy lại first login là cách sửa mặc định cho mọi thay đổi.

## 11. First Login Flow khác các lớp kiểm soát khác

| Thành phần | Trách nhiệm chính |
|---|---|
| Kiểm tra phản hồi OIDC/SAML | Bảo đảm kết quả ngoài phù hợp quan hệ tin cậy và giao thức |
| First Login Flow | Giải quyết danh tính chưa liên kết, tạo mới hoặc liên kết tài khoản |
| Post Login Flow | Bước bổ sung sau đăng nhập qua provider theo cấu hình |
| Required actions | Các hành động tài khoản phải hoàn tất theo trạng thái/chính sách |
| Mapper và sync mode | Nhập/cập nhật dữ liệu hoặc quyền theo cấu hình |
| Phân quyền của ứng dụng | Kiểm tra quyền truy cập tài nguyên thực tế |
| Quản trị vòng đời người dùng | Vô hiệu hóa, thu hồi, nghỉ việc và thay đổi membership |

Một bước chỉ đặt ở first login không tự áp dụng lại mỗi lần người dùng quay lại. Nếu phải kiểm tra điều kiện thay đổi thường xuyên, cần có cơ chế phù hợp ở lần xác thực, đồng bộ hoặc phân quyền; không dựa vào một quyết định nhập tài khoản đã diễn ra nhiều tháng trước.

Tương tự, yêu cầu MFA không được chứng minh chỉ bằng việc người dùng đã từng hoàn tất first login. Cần xác định phương thức, thời gian và mức bảo đảm cho phiên hiện tại theo yêu cầu ứng dụng.

## 12. Ma trận kiểm thử và điều tra

| Kịch bản | Điều cần xác minh |
|---|---|
| Người mới, dữ liệu đầy đủ | Đúng số user, đúng liên kết, đúng quyền tối thiểu |
| Thiếu thuộc tính bắt buộc | Có bước thu thập/validation phù hợp, không bỏ qua bằng cách sửa request |
| Thuộc tính nhạy cảm được tự gửi thêm | Không nhận giá trị ngoài quyền sửa của người dùng |
| Trùng username | Xử lý theo chính sách, không nối nhầm tài khoản |
| Trùng email | Không liên kết khi chưa đạt bằng chứng cần thiết |
| Email chưa xác minh | Không tự coi đủ độ tin cậy chỉ vì claim có giá trị |
| Tài khoản đích không có mật khẩu cục bộ | Có đường xác minh được phép hoặc hướng dẫn rõ ràng |
| Email liên kết hết hạn | Không chấp nhận bằng chứng cũ, có đường bắt đầu lại phù hợp |
| Người dùng hủy ở trang xác nhận | Không liên kết trái ý muốn |
| Provider khác trả cùng định danh hiển thị | Không đồng nhất hai miền danh tính một cách tùy tiện |
| Tài khoản bị vô hiệu hóa | Không tạo tài khoản thay thế để vượt chính sách |
| Đăng nhập lại sau khi đã liên kết | Dùng user cũ, không chạy lại tạo mới ngoài ý muốn |
| Hai tab đăng nhập đồng thời | Không sinh bản trùng hoặc liên kết sai |
| User được tạo nhưng chưa hoàn tất hành động | Trạng thái còn lại và quyền thực tế đúng chính sách |
| Thay flow cho một provider | Provider khác không bị thay đổi ngoài phạm vi dự định |
| Người dùng nhiều tenant | Không lấy tenant tự khai làm căn cứ cấp quyền |

Khi điều tra, ghi nhận realm, provider alias, client, thời điểm, tên flow hiệu lực và bước đang thất bại. Đối chiếu trạng thái user, liên kết và sự kiện thực tế của phiên bản triển khai.

Không ghi token, authorization code, assertion SAML đầy đủ, liên kết email chứa bí mật hoặc credential vào ticket. Lỗi có tên liên quan first broker login có thể do profile, xung đột tài khoản, SMTP hoặc nhánh flow; không mặc định mọi trường hợp đều là sai mật khẩu upstream.

## 13. Bài tập thiết kế chính sách

Một cổng đào tạo có ba yêu cầu:

- Nhân viên mới đủ điều kiện được tạo tài khoản khi dùng IdP doanh nghiệp lần đầu.
- Người đã có lịch sử học tập ở tài khoản cũ phải giữ nguyên tài khoản và chứng minh quyền kiểm soát trước khi liên kết.
- Người ngoài không được nhận quyền chỉ vì tự nhập email có domain doanh nghiệp.

Hãy viết bảng quyết định cho từng trạng thái, chọn nguồn tin cậy cho thuộc tính nhân viên và mô tả các nhánh thành công của flow. Sau đó thử một tài khoản quản trị có email trùng với hồ sơ bên ngoài, một tài khoản không có mật khẩu cục bộ và một người dùng hủy giữa chừng.

Thiết kế đạt yêu cầu khi người học có thể giải thích được: điều kiện nào cho phép tạo user, bằng chứng nào cho phép chọn user cũ, liên kết được gắn vào lúc nào, và quyền nào có thể được sử dụng sau mỗi kết quả. Một flow ít màn hình chỉ có giá trị khi các quyết định đó vẫn được bảo đảm.