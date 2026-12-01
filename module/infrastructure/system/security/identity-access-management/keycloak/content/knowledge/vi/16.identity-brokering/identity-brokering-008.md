# Chọn nhà cung cấp theo ngữ cảnh hoặc gợi ý đăng nhập

Một realm có thể kết nối nhiều nhà cung cấp danh tính: IdP doanh nghiệp, IdP của đối tác và các dịch vụ đăng nhập xã hội. Nếu hiển thị tất cả nút cho mọi người, người dùng dễ chọn sai tài khoản. Nếu luôn chuyển thẳng đến một IdP, người dùng thuộc tổ chức khác hoặc có nhu cầu đổi tài khoản lại có thể bị mắc kẹt.

**Định tuyến đăng nhập** là quá trình chọn hành trình phù hợp từ ngữ cảnh hiện có. Ngữ cảnh có thể là trang dành riêng cho khách hàng, tổ chức đã chọn, một lời mời hợp lệ hoặc thông tin người dùng nhập. Keycloak hỗ trợ những cơ chế như IdP mặc định và gợi ý provider từ client; sản phẩm cần phối hợp chúng với chính sách tài khoản và tenant.

Bài học thuộc chương **Identity brokering** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Nội dung tập trung vào giao thức và thiết kế bảo mật dùng chung, không phụ thuộc Java, Spring hay framework ứng dụng.

## 1. Chọn đường đăng nhập khác với cấp quyền

Cần tách ba quyết định:

| Quyết định | Câu hỏi | Ví dụ |
|---|---|---|
| Định tuyến | Người dùng nên được đưa đến đâu? | Chuyển người truy cập cổng công ty A đến IdP A |
| Xác thực | Danh tính nào đã được xác minh và bằng cách nào? | Subject được IdP A xác thực, với mức bảo đảm theo hợp đồng |
| Phân quyền | Danh tính đó được làm gì trong phạm vi này? | Chỉ thành viên A được xem khóa học nội bộ của A |

Một người được đưa đến IdP A chưa chắc đăng nhập thành công. Đăng nhập thành công tại IdP A cũng chưa tự chứng minh họ được vào mọi tài nguyên của tenant A.

Cơ chế gợi ý đăng nhập giúp giảm số bước và tránh nhầm lẫn. Nó không nên là bằng chứng phân quyền, vì tham số từ trình duyệt có thể bị thay đổi.

```mermaid
flowchart LR
    A[Ngữ cảnh yêu cầu] --> B[Chọn hành trình đăng nhập]
    B --> C[Keycloak và IdP xác thực]
    C --> D[Kiểm tra danh tính và điều kiện tài khoản]
    D --> E[Ứng dụng kiểm tra tenant và quyền]
    E --> F[Tài nguyên được phép]
```

## 2. Các nguồn ngữ cảnh và mức độ tin cậy

Không phải mọi tín hiệu đều có cùng giá trị.

| Tín hiệu | Có thể dùng để làm gì? | Giới hạn |
|---|---|---|
| Tenant được backend phân giải từ cấu hình cổng | Chọn các IdP ứng viên của tenant | Vẫn phải xác thực người dùng và quyền thành viên |
| Lời mời được kiểm tra hợp lệ | Xác định tổ chức và hành trình tiếp nhận | Cần ràng buộc với người nhận và chính sách lời mời |
| Người dùng chọn tổ chức trong giao diện | Gợi ý nơi đăng nhập | Lựa chọn không chứng minh họ thuộc tổ chức |
| Email hoặc username vừa nhập | Tìm hành trình identity-first | Chưa chứng minh quyền sở hữu giá trị đó |
| Provider được dùng lần trước | Giảm thao tác trên thiết bị quen thuộc | Có thể không phù hợp khi đổi người hoặc tenant |
| Query parameter từ URL | Mang lựa chọn của client hoặc người dùng | Không phải dữ liệu phân quyền đáng tin cậy |
| IP hoặc đặc điểm thiết bị | Bổ sung tín hiệu rủi ro | Không phải bằng chứng danh tính hoặc thành viên |

Ví dụ, địa chỉ `https://a.learn.example.com` có thể giúp backend tìm cấu hình của tenant A. Tuy nhiên, hệ thống phải xử lý hostname và proxy header theo cấu hình tin cậy, không dùng tùy ý một header do bên ngoài cung cấp để chọn realm hoặc tenant.

Tương tự, email có đuôi của công ty A có thể gợi ý IdP A, nhưng không đủ để cấp quyền thành viên. Người dùng có thể nhập bất kỳ chuỗi nào trước khi xác thực.

## 3. Các cách chọn IdP trong Keycloak

### 3.1. Người dùng chọn trên trang đăng nhập

Đây là cách trực tiếp: trang đăng nhập hiển thị những lựa chọn phù hợp và người dùng chọn provider. Cách này hữu ích khi chưa có ngữ cảnh đáng tin cậy hoặc khi realm phục vụ nhiều nhóm đối tượng.

Nhãn nút nên thể hiện ý nghĩa với người dùng, chẳng hạn **Tài khoản doanh nghiệp A**, thay vì chỉ một alias kỹ thuật. Nếu có nhiều phương thức dẫn đến cùng tài khoản, cần thiết kế liên kết tài khoản và khôi phục để người dùng không tạo bản ghi trùng ngoài ý muốn.

Đừng hiển thị quá nhiều nút chỉ vì realm có nhiều provider. Có thể chia hành trình theo cổng ứng dụng hoặc tổ chức, nhưng phần kiểm soát truy cập vẫn phải tồn tại độc lập với giao diện.

### 3.2. IdP mặc định bằng Identity Provider Redirector

Keycloak có authenticator **Identity Provider Redirector** trong browser flow. Cấu hình **Default Identity Provider** bằng alias thích hợp giúp chuyển đến provider thay vì luôn hiển thị biểu mẫu chung. Nếu cấu hình không tìm thấy provider, hành vi được tài liệu mô tả là quay về trang đăng nhập. [IdP mặc định của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_default_identity_provider).

Khi dùng cách này, cần kiểm tra flow hiệu lực và binding của realm hoặc client. Không chỉ thay một flow chưa được sử dụng rồi kết luận tính năng không hoạt động.

IdP mặc định phù hợp khi một nhóm ứng dụng chủ yếu dùng một nguồn danh tính. Với realm phục vụ nhiều tổ chức, một mặc định toàn cục dễ đưa người dùng sang nhầm nơi hoặc tạo vòng lặp quay về cùng provider.

### 3.3. Client gợi ý bằng `kc_idp_hint`

Với OIDC, client có thể thêm `kc_idp_hint` vào authorization request. Giá trị là alias provider trong realm, ví dụ:

```text
kc_idp_hint=corporate-a
```

Identity Provider Redirector xử lý gợi ý này. Gợi ý có thể thay lựa chọn mặc định; giá trị rỗng có thể dùng để bỏ chuyển hướng tự động của cơ chế mặc định đó. [Client-suggested Identity Provider](https://www.keycloak.org/docs/latest/server_admin/#_client_suggested_idp).

Hai trường hợp cần phân biệt:

```text
Không gửi kc_idp_hint
→ để cấu hình và flow quyết định

Gửi kc_idp_hint=
→ yêu cầu bỏ chuyển hướng mặc định theo cơ chế này
```

Giá trị rỗng không có nghĩa mọi authenticator, phiên SSO hoặc cơ chế organization khác đều bị vô hiệu. Cần kiểm thử hành vi của toàn flow đang triển khai.

`kc_idp_hint` là cơ chế đặc thù của Keycloak. Không coi nó là tham số SAML chuẩn hoặc giả định mọi authorization server khác đều hiểu nó.

## 4. `login_hint` và `kc_idp_hint` trả lời hai câu hỏi khác nhau

| Tham số hoặc lựa chọn | Ý nghĩa chính | Không tự làm được |
|---|---|---|
| `kc_idp_hint` | Gợi ý provider theo alias của Keycloak | Chứng minh provider thực tế đã xác thực hay cấp quyền tenant |
| `login_hint` | Gợi ý thông tin nhận diện người dùng cho quá trình đăng nhập | Chứng minh người dùng sở hữu email/username |
| `prompt=login` | Yêu cầu xác thực lại theo OIDC | Tự chọn đúng provider hay tự bảo đảm MFA |
| `max_age` | Giới hạn tuổi xác thực được yêu cầu | Quyết định membership hoặc thời hạn token |
| Ngữ cảnh tổ chức | Hỗ trợ flow và chính sách theo tổ chức | Tự thay thế việc kiểm tra kết quả và quyền tài nguyên |

Theo OIDC, `login_hint` là gợi ý về người dùng mà client muốn đăng nhập. Nó có thể giúp điền trước hoặc lựa chọn tài khoản tùy nhà cung cấp, nhưng không phải credential. [OpenID Connect Core: Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Ví dụ:

```text
kc_idp_hint=corporate-a
login_hint=linh@a.example
```

Yêu cầu này có thể giúp đưa Linh tới IdP A và giảm việc nhập lại username. Nó chưa chứng minh danh tính của Linh, chưa liên kết tài khoản và chưa cấp quyền vào dữ liệu A.

Việc chuyển tiếp login hint tới upstream còn phụ thuộc loại provider và cấu hình của nó. Không mặc định một hint được Keycloak nhận sẽ được mọi OIDC, SAML hoặc social provider xử lý giống nhau.

## 5. Ví dụ tích hợp bằng JavaScript adapter

Đoạn mã sau giả định Keycloak JavaScript adapter đã được khởi tạo đúng. `route` là lựa chọn hành trình đã được ứng dụng phân giải từ cấu hình của mình; nó chỉ hỗ trợ trải nghiệm đăng nhập.

```javascript
async function startOrganizationLogin(keycloak, route) {
  await keycloak.login({
    idpHint: route.idpAlias,
    redirectUri: "https://learn.example.com/oidc/callback"
  });
}
```

Tên tùy chọn của adapter là `idpHint`, trong khi tên tham số giao thức là `kc_idp_hint`. Adapter cũng có `loginHint` cho gợi ý người dùng. [Tài liệu Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Nếu cần một nút thử phương thức khác trong hành trình phù hợp:

```javascript
async function showOtherLoginMethods(keycloak) {
  await keycloak.login({
    idpHint: "",
    redirectUri: "https://learn.example.com/oidc/callback"
  });
}
```

Cần kiểm thử nút này với cấu hình thực tế vì phiên SSO hoặc flow theo tổ chức vẫn có thể tác động đến hành vi cuối cùng.

Không lấy một URL IdP tùy ý từ query parameter rồi redirect trình duyệt trực tiếp đến đó. Ứng dụng nên chọn alias từ các provider đã cấu hình, bắt đầu bằng giao thức hỗ trợ của Keycloak và để thư viện OIDC quản lý giao dịch, state, nonce, PKCE và callback phù hợp.

Callback là địa chỉ được đăng ký cố định hoặc nằm trong tập kiểm soát chặt. Đường trang muốn quay lại sau đăng nhập nên được lưu trong giao dịch ứng dụng và kiểm tra riêng; không đưa một `returnTo` tùy ý vào redirect URI để tạo open redirect.

## 6. Thiết kế bảng định tuyến cho ứng dụng

Khi yêu cầu vượt quá một IdP mặc định, hãy định nghĩa bảng quyết định rõ ràng. Bảng dưới đây là thiết kế của sản phẩm, không phải cấu hình tự có trong Keycloak:

| Ngữ cảnh | Provider gợi ý | Hành vi khi không phân giải được | Điều kiện truy cập cuối |
|---|---|---|---|
| Cổng nội bộ công ty A | `corporate-a` | Báo lỗi có hướng hỗ trợ hoặc cho chọn lại theo chính sách | Đúng thành viên A và quyền ứng dụng |
| Cổng đối tác B | `partner-b` | Giữ ngữ cảnh B và hướng dẫn đăng nhập phù hợp | Đúng thành viên/khách được phép của B |
| Trang học tập công khai | Chưa chọn | Hiển thị các phương thức dành cho người học | Quyền đối với khóa học yêu cầu |
| Lời mời hợp lệ vào A | Theo chính sách lời mời | Xử lý lời mời thay vì chuyển sang tenant khác | Lời mời, tài khoản và membership hợp lệ |
| Khu vực quản trị | Provider được chính sách cho phép | Không tự hạ yêu cầu khi IdP lỗi | Quyền quản trị và mức xác thực cần thiết |

Một thứ tự quyết định minh họa:

```text
1. Phân giải ngữ cảnh ứng dụng hoặc tổ chức đã được kiểm tra.
2. Xác định tập provider ứng viên theo cấu hình cho ngữ cảnh đó.
3. Xét lựa chọn rõ ràng của người dùng nếu nằm trong tập phù hợp.
4. Dùng gợi ý email hoặc lựa chọn trước đó để hỗ trợ trải nghiệm.
5. Nếu còn nhiều phương án, cho người dùng chọn.
6. Sau đăng nhập, kiểm tra danh tính và quyền theo ngữ cảnh đã lưu.
```

Đây không phải thứ tự ưu tiên mặc định áp dụng cho mọi Keycloak flow. Khi kết hợp redirector, organization flow và client-specific flow, cần ghi lại thứ tự thực thi thực tế và tránh các nguồn định tuyến mâu thuẫn.

### 6.1. Phân biệt “gợi ý” và “bắt buộc” trong chính sách

Nếu mục tiêu chỉ là giảm số lần bấm, người dùng có thể chọn cách khác và hệ thống vẫn áp dụng quyền thông thường.

Nếu mục tiêu là chỉ chấp nhận một nguồn xác thực cho chức năng nhạy cảm, cần thực thi điều kiện ở máy chủ và kiểm tra bằng chứng xác thực phù hợp. Việc client gửi `kc_idp_hint=corporate-a` không phải bằng chứng họ đã dùng corporate A.

Điều kiện nên được mô tả rõ, ví dụ “phải là thành viên A với mức xác thực được chấp nhận”. Đôi khi điều kiện thực tế không phải tên IdP, mà là assurance, trạng thái tài khoản và quyền tenant. Tránh gắn một quy tắc đơn giản theo alias nếu nó không phản ánh yêu cầu bảo mật.

## 7. Định tuyến theo email và Organizations

### 7.1. Identity-first cần một bước nhận diện trước

Hành trình identity-first thường hỏi email hoặc username trước khi hỏi credential. Hệ thống dùng thông tin đó để tìm ngữ cảnh tổ chức và phương thức đăng nhập phù hợp.

Ví dụ:

```text
Người dùng nhập linh@a.example
→ tìm domain trong cấu hình được quản trị
→ xác định hành trình ứng viên của A
→ xác thực tại nơi phù hợp
→ kiểm tra kết quả và quyền thành viên
```

Không gửi mật khẩu đến ứng dụng chỉ để chọn IdP. Bước định tuyến chỉ cần thông tin đủ cho quyết định hành trình; credential phải được xử lý ở nơi xác thực được thiết kế.

### 7.2. Dùng tính năng Organizations khi phù hợp

Keycloak Organizations hỗ trợ hành trình theo tổ chức và identity-first. Việc chọn phương thức còn phụ thuộc cấu hình domain, liên kết provider, membership và credential của người dùng. Chi tiết định tuyến đã thay đổi giữa các phiên bản; cần dùng tài liệu đúng phiên bản đang triển khai. [Organizations và xác thực thành viên](https://www.keycloak.org/docs/latest/server_admin/#_organizations).

Không mô tả một bảng map email trong JavaScript như thể đó là cấu hình Organizations. Nếu dùng tính năng tích hợp, hãy quản trị ngữ cảnh và provider tại các phần cấu hình tương ứng. Nếu dùng bộ phân giải riêng của sản phẩm, cần ghi rõ ranh giới và hợp đồng với Keycloak.

Những câu hỏi cần trả lời:

- Một tổ chức có bao nhiêu domain và provider?
- Người dùng có thể thuộc nhiều tổ chức không?
- Khách dùng email cá nhân được tiếp nhận bằng cách nào?
- Người đã có credential local có hành trình khác người mới không?
- Khi domain không khớp, hiển thị lựa chọn hay dừng tại ngữ cảnh hiện tại?
- Khi provider được chia sẻ giữa tổ chức, điều kiện membership và scope được kiểm soát ra sao?

Không giả định một domain luôn tương ứng đúng một IdP trong mọi kiến trúc. Một doanh nghiệp có thể có nhiều domain, một provider có thể phục vụ nhiều khách hàng và một người có thể thuộc nhiều tổ chức.

### 7.3. Domain chỉ hỗ trợ phân giải

Người nhập `linh@a.example` chưa chứng minh họ thuộc A. Người đã xác minh một hộp thư ở domain A cũng chưa tự động được phép làm quản trị viên của A.

Membership có thể được cấp qua lời mời, provisioning hoặc chính sách onboarding được phê duyệt. Nếu một cấu hình cho phép tự tiếp nhận thành viên dựa trên IdP và domain, đó là chính sách cấp thành viên cần được kiểm tra riêng, không phải hậu quả tất yếu của việc định tuyến.

## 8. Phiên SSO có thể làm hành vi khác dự kiến

Một lỗi phổ biến là người dùng đang có phiên Keycloak từ provider X, ứng dụng gửi gợi ý provider Y rồi cho rằng người dùng chắc chắn vừa xác thực tại Y.

Flow có thể sử dụng phiên đã tồn tại theo cấu hình. Một authorization request mới cũng không tự chứng minh có xác thực chủ động mới ở upstream. Vì vậy, phải kiểm thử ít nhất ba trạng thái:

1. Chưa có phiên ở Keycloak và upstream.
2. Có phiên Keycloak của đúng hoặc sai tài khoản so với ngữ cảnh hiện tại.
3. Không còn phiên Keycloak nhưng upstream vẫn có SSO.

Nếu thao tác đòi xác thực mới, dùng yêu cầu và chính sách phù hợp về độ mới, sau đó kiểm tra bằng chứng trả về. Nếu đòi mức bảo đảm cao hơn, cần thiết kế step-up; một gợi ý IdP không thay thế yêu cầu đó.

Ứng dụng cần kiểm tra issuer và subject của kết quả OIDC hợp lệ, đồng thời đối chiếu ngữ cảnh tenant đã lưu. Trong hành trình xác thực lại cho tài khoản sẵn có, không dùng email hay tên hiển thị để coi tài khoản mới là tài khoản cũ.

Nếu cần biết nguồn đăng nhập, chỉ dùng dữ liệu được Keycloak cung cấp qua cấu hình tin cậy và được ứng dụng kiểm tra trong kết quả hợp lệ. Không đọc lại `kc_idp_hint` ban đầu rồi lưu thành “provider đã xác thực”. Dữ liệu về provider cũng không tự chứng minh upstream đã xác thực chủ động ở thời điểm gần nhất.

## 9. Trải nghiệm chọn lại, lỗi và bảo vệ riêng tư

### 9.1. Có đường thoát khỏi lựa chọn sai

Người dùng có thể dùng chung thiết bị, đổi công ty hoặc chọn nhầm tài khoản. Hành trình nên có cách quay lại chọn tổ chức hoặc phương thức khác mà vẫn giữ trang đích hợp lệ.

Nếu ứng dụng nhớ provider gần nhất bằng cookie hoặc bộ nhớ trình duyệt, coi đó là sở thích trải nghiệm. Đây không phải dữ liệu có thẩm quyền về membership. Cần cách xóa hoặc thay lựa chọn, đặc biệt trên thiết bị dùng chung.

Một nút chọn lại cần tránh vòng lặp: quay về ứng dụng rồi lại tự động áp dụng chính lựa chọn cũ. Phân biệt hành trình tự động lần đầu và hành động người dùng chủ động yêu cầu đổi phương thức.

### 9.2. Fallback phải có chính sách

Không đồng nhất các lỗi:

| Tình huống | Hướng xử lý cần thiết kế |
|---|---|
| Alias không tồn tại | Phát hiện cấu hình sai, có thể cho chọn lại theo ngữ cảnh |
| Provider bị vô hiệu | Không coi là IdP bình thường có thể tiếp tục |
| Provider không phản hồi | Có thông báo và đường hỗ trợ; giữ điều kiện bảo mật |
| Người dùng từ chối đăng nhập/consent | Kết thúc có thể hiểu và cho thử lại chủ động |
| Đăng nhập đúng nhưng không thuộc tenant | Từ chối tài nguyên tương ứng, không đổi membership theo hint |
| Đã có phiên của tài khoản khác | Áp dụng chính sách chuyển tài khoản thay vì gắn nhầm dữ liệu |

Đối với chức năng yêu cầu nguồn xác thực doanh nghiệp, không tự chuyển sang social login rồi bỏ yêu cầu khi IdP doanh nghiệp lỗi. Phương thức dự phòng chỉ được dùng nếu đã có chính sách và kiểm thử phù hợp.

### 9.3. Hạn chế tiết lộ thông tin

Email trong URL có thể xuất hiện ở lịch sử trình duyệt hoặc dữ liệu quan sát nếu không được xử lý cẩn thận. Chỉ gửi login hint khi có mục đích rõ ràng; không đưa credential, token hoặc thông tin nhạy cảm khác vào hint.

Trang identity-first cũng có thể làm lộ tài khoản, membership hoặc quan hệ giữa domain và tổ chức thông qua thông báo khác biệt. Cần kiểm tra câu chữ, redirect, mã trạng thái và giới hạn yêu cầu ở các đường công khai.

Việc một domain được định tuyến là thông tin chính sách của hệ thống, không nên tự trở thành API dò chi tiết mọi tài khoản thuộc domain đó.

## 10. Ví dụ: một realm phục vụ ba nhóm người dùng

Realm `learning` phục vụ công ty A, đối tác B và người học cá nhân. Có ba alias: `corporate-a`, `partner-b` và `social-public`.

Thiết kế mong muốn:

- Người truy cập cổng của A được gợi ý `corporate-a`.
- Người mở tài nguyên của B được giữ ngữ cảnh B và dùng hành trình B cho thành viên hoặc khách phù hợp.
- Người học cá nhân vào trang chung được chọn phương thức dành cho họ.
- Ứng dụng kiểm tra quyền đối với tài nguyên sau khi xác thực, dù người dùng sửa hint.

Một thiết kế sai:

```text
URL có tenant=A và kc_idp_hint=corporate-a
→ sau callback đặt tenant của phiên thành A
→ cho đọc dữ liệu A
```

Một thiết kế tốt hơn lưu ngữ cảnh yêu cầu đã được phân giải trong giao dịch, xử lý OIDC bằng thư viện phù hợp rồi kiểm tra quyền thành viên A bằng nguồn đáng tin cậy. Nếu người dùng đăng nhập thành công bằng phương thức khác nhưng không đáp ứng chính sách A, họ vẫn không được đọc dữ liệu A.

Điều này cho phép hệ thống tối ưu trải nghiệm mà không phải tin một tham số điều hướng như quyền truy cập.

## 11. Bộ kiểm thử định tuyến

| Kịch bản | Điều cần xác minh |
|---|---|
| Không có hint, chưa có phiên | Áp dụng mặc định hoặc màn hình chọn đúng thiết kế |
| Hint hợp lệ | Tới đúng provider và giữ đúng giao dịch |
| Hint rỗng | Bỏ redirect mặc định theo cơ chế đã cấu hình; không bị vòng lặp |
| Hint không tồn tại hoặc bị vô hiệu | Không phá điều kiện truy cập khi fallback |
| Sửa hint từ A sang provider khác | Không nhận quyền A chỉ từ tham số ban đầu |
| Sửa tenant hoặc Host header không tin cậy | Không chuyển sang ngữ cảnh hoặc cấu hình trái phép |
| Email domain không khớp | Có đường tiếp tục phù hợp với khách và người dùng công khai |
| Người dùng thuộc nhiều tổ chức | Chọn đúng ngữ cảnh và quyền tài nguyên |
| Khách dùng email cá nhân | Không bị buộc sai về domain của tổ chức mời |
| Có phiên Keycloak từ provider khác | Không suy ra provider mới đã xác thực |
| Có phiên của tài khoản khác | Không gắn dữ liệu hoặc kết quả vào sai tài khoản |
| Upstream có SSO nhưng Keycloak chưa có | Độ mới và mức xác thực đáp ứng chính sách khi cần |
| Người dùng bấm quay lại hoặc mở nhiều tab | State và ngữ cảnh không lẫn giữa giao dịch |
| Provider lỗi hoặc người dùng hủy | Hành vi có kiểm soát, không tự hạ yêu cầu bảo mật |
| Provider bị ẩn khỏi giao diện | Chính sách vẫn đúng nếu có người yêu cầu alias trực tiếp |
| Nâng cấp Keycloak hoặc sửa flow | Thứ tự redirector/organization flow vẫn đúng dự kiến |

Ghi lại quyết định định tuyến và kết quả theo mã giao dịch, ngữ cảnh và alias ở phạm vi cần thiết. Không ghi authorization code, token hay toàn bộ URL chứa dữ liệu nhạy cảm vào log thông thường.

Bài thực hành là viết bảng quyết định cho ba nhóm trên, sau đó đánh dấu mỗi đầu vào là dữ liệu tin cậy, gợi ý hay dữ liệu chưa xác minh. Tiếp theo, sửa lần lượt hint, tenant và trạng thái phiên trong môi trường thử nghiệm. Thiết kế đạt yêu cầu khi người dùng vẫn được dẫn đến hành trình dễ hiểu, còn quyền tài nguyên chỉ đến từ danh tính và chính sách đã được kiểm tra.