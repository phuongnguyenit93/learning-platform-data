# Đăng xuất khi có nhà cung cấp danh tính trung gian

Khi Keycloak làm cầu nối đến nhà cung cấp danh tính bên ngoài, một lần đăng nhập tạo ra trạng thái ở nhiều hệ thống. Vì vậy, việc ứng dụng kết thúc phiên của mình chưa chứng minh phiên Keycloak đã mất; việc phiên Keycloak đã mất cũng chưa chứng minh người dùng đã đăng xuất khỏi nhà cung cấp bên ngoài.

Triệu chứng thường gặp là người dùng bấm đăng xuất, quay lại ứng dụng và lập tức đăng nhập thành công mà không nhập lại thông tin xác thực. Đây có thể là lỗi xử lý phiên, nhưng cũng có thể là một lần đăng nhập mới được thực hiện nhờ phiên còn sống ở tầng trên. Bài học này xây dựng cách phân biệt hai trường hợp, thiết kế phạm vi logout và kiểm tra từng chặng trong mô hình Keycloak làm identity broker.

## 1. Vẽ đúng chuỗi danh tính và các vai trò

Xét mô hình:

```mermaid
flowchart LR
    A[Ứng dụng học tập] -->|OIDC| K[Keycloak của nền tảng]
    B[Ứng dụng báo cáo] -->|OIDC hoặc SAML| K
    K -->|OIDC hoặc SAML| I[IdP doanh nghiệp]
    I -->|Có thể liên kết tiếp| H[Hệ thống danh tính nguồn]
```

Các mũi tên thể hiện quan hệ liên kết danh tính, không khẳng định mọi thông điệp đều đi trực tiếp giữa server. Một số bước cần browser điều hướng.

Keycloak có hai vai trò đồng thời:

- Với ứng dụng phía dưới, Keycloak là nơi xác thực và phát hành thông tin danh tính.
- Với IdP phía trên, Keycloak là ứng dụng hoặc Service Provider yêu cầu xác thực.

Cùng một sản phẩm có thể nằm ở nhiều tầng, chẳng hạn Keycloak ở realm dịch vụ liên kết đến một realm Keycloak doanh nghiệp. Điều đó không biến các realm thành một phiên chung hay một issuer chung.

| Tầng | Trạng thái điển hình | Chủ thể quyết định kết thúc |
|---|---|---|
| Ứng dụng | Cookie, session server, token đang dùng | Ứng dụng và cơ chế thông báo logout đã tích hợp |
| Keycloak | Phiên SSO của realm, các client session | Keycloak |
| IdP bên ngoài | Phiên đăng nhập với nhà cung cấp | IdP theo giao thức và chính sách của nó |
| Tầng danh tính nguồn khác | Phiên tại IdP tiếp theo hoặc cơ chế SSO thiết bị | Hệ thống nguồn và chính sách liên quan |

Một thành phần không có quyền tùy ý xóa cookie của miền khác. Logout qua liên kết danh tính là trao đổi thông điệp giữa các hệ thống có quan hệ tin cậy, không phải thao tác “xóa tất cả cookie đăng nhập” từ ứng dụng cuối.

## 2. Thống nhất phạm vi trước khi triển khai

Cụm từ “đăng xuất toàn bộ” quá mơ hồ nếu không xác định tập hệ thống và thiết bị.

| Mục tiêu | Ví dụ tiêu chí chấp nhận |
|---|---|
| Rời một ứng dụng | Phiên cục bộ của ứng dụng A không truy cập được tài nguyên được bảo vệ |
| Kết thúc SSO của nền tảng | Phiên Keycloak liên quan mất hiệu lực và các ứng dụng thuộc phạm vi được xử lý |
| Rời cả IdP doanh nghiệp | Luồng logout tới IdP thành công theo hợp đồng tích hợp |
| Kết thúc trên mọi thiết bị | Có hành động và chính sách riêng bao phủ các phiên khác, không chỉ browser hiện tại |
| Yêu cầu xác thực mới | Lần truy cập sau đáp ứng mức độ và độ mới xác thực đã quy định |

Các mục tiêu này không đồng nhất. Một người có thể muốn thoát cổng học tập mà vẫn dùng email doanh nghiệp trong tab khác. Ngược lại, trên máy dùng chung, chỉ thoát ứng dụng có thể không đáp ứng yêu cầu chuyển người dùng.

Thiết kế sản phẩm cần nói rõ phạm vi. Nhãn “Đăng xuất khỏi cổng học tập” và “Đăng xuất khỏi hệ thống doanh nghiệp” chỉ nên xuất hiện khi hệ thống thực sự thực hiện được phạm vi tương ứng. Không hứa kết thúc mọi phiên trên mọi thiết bị nếu mới xử lý một phiên browser.

## 3. Logout broker trong Keycloak có nghĩa gì?

Hướng dẫn quản trị Keycloak mô tả identity broker logout là gửi yêu cầu đến nhà cung cấp bên ngoài đã được dùng để đăng nhập ban đầu. Khả năng thực tế còn phụ thuộc provider và cấu hình logout của nó. Với OIDC, có `Logout URL` và lựa chọn `Backchannel Logout`; với SAML có `Single Logout Service URL` và lựa chọn backchannel tương ứng. Xem [tích hợp IdP và identity broker logout](https://www.keycloak.org/docs/latest/server_admin/).

Từ đó có ba câu hỏi cần trả lời riêng:

1. Phiên Keycloak hiện tại bắt nguồn từ provider nào?
2. Provider đó có hỗ trợ cơ chế logout đang được chọn không?
3. Các ứng dụng phía dưới có nhận và xử lý thông báo logout không?

Danh sách tài khoản liên kết không trả lời câu hỏi thứ nhất. Một người dùng có thể liên kết nhiều IdP nhưng phiên hiện tại chỉ được tạo thông qua một luồng cụ thể. Không suy ra Keycloak sẽ đăng xuất mọi nhà cung cấp từng được liên kết với tài khoản.

Logout cũng không xóa tài khoản, gỡ liên kết danh tính hay thu hồi mọi consent đã cấp cho ứng dụng. Đó là những thao tác quản trị khác với kết thúc phiên.

### Hai vị trí cấu hình rất dễ nhầm

| Vị trí trong mô hình | Quan hệ cần cấu hình |
|---|---|
| Client của ứng dụng trong Keycloak | Keycloak thông báo logout cho ứng dụng phía dưới |
| Identity Provider trong Keycloak | Keycloak phối hợp logout với IdP phía trên |

Bật backchannel cho client A không tự cấu hình logout với IdP doanh nghiệp. Ngược lại, cấu hình IdP phía trên đúng cũng chưa chứng minh client A đã hủy session cục bộ.

## 4. Luồng logout qua OIDC có hai quan hệ client khác nhau

Giả sử:

```text
Ứng dụng A:
  client_id tại Keycloak = learning-portal

Keycloak khi kết nối IdP:
  client_id tại IdP = platform-broker

Issuer Keycloak:
  https://sso.example.com/realms/employees

Issuer IdP:
  https://identity.example.net
```

Có hai bộ thông tin danh tính:

| Thông tin | Bên phát hành | Bên nhận trực tiếp |
|---|---|---|
| ID token của ứng dụng A | Keycloak | Client `learning-portal` |
| ID token dùng trong quan hệ broker | IdP bên ngoài | Client `platform-broker`, do Keycloak đại diện |

Đây là hai token khác issuer và đối tượng nhận. Không chuyển nguyên ID token do Keycloak cấp cho ứng dụng đến logout endpoint của IdP bên ngoài rồi kỳ vọng nó được xem như token của quan hệ broker.

Trong RP-Initiated Logout, `id_token_hint` là ID token trước đó được OP cấp cho RP; logout endpoint thường được tìm qua `end_session_endpoint`. `post_logout_redirect_uri` phải tuân theo đăng ký và kiểm tra của OP. Xem [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Vì Keycloak đứng ở giữa, cần tách hai đường quay về:

```text
Ứng dụng → logout của Keycloak
  đường quay về cuối cùng: trang đã đăng xuất của ứng dụng

Keycloak → logout của IdP
  đường quay về trung gian: callback do broker sử dụng
```

Đường quay về của broker tại IdP và đường quay về của ứng dụng tại Keycloak không phải một bản đăng ký chung. Nếu IdP báo redirect URI không hợp lệ, cần kiểm tra quan hệ broker–IdP thay vì chỉ sửa danh sách redirect của ứng dụng.

### Luồng logic mong muốn

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Ứng dụng
    participant K as Keycloak broker
    participant I as IdP bên ngoài
    B->>A: Chọn đăng xuất
    A->>A: Kết thúc trạng thái ứng dụng theo thiết kế
    A-->>B: Khởi tạo logout với Keycloak
    B->>K: Yêu cầu logout phiên liên quan
    K->>K: Xử lý phiên và thông báo client theo cấu hình
    K-->>B: Điều phối logout tới IdP nếu dùng browser
    B->>I: Yêu cầu logout trong quan hệ broker
    I->>I: Xử lý phiên thuộc phạm vi IdP hỗ trợ
    I-->>B: Trả về callback được đăng ký
    B->>K: Hoàn tất chặng broker
    K-->>B: Quay về trang công khai đã đăng xuất
```

Sơ đồ diễn tả trách nhiệm, không quy định thứ tự nội bộ cho mọi phiên bản hoặc provider. Đường backchannel có thể thay một số bước browser bằng kết nối server. Không tự viết lại chuỗi bằng cách ghép URL và xóa cookie thủ công nếu thư viện hoặc giao thức tích hợp đã quản lý ngữ cảnh logout.

## 5. Không đồng nhất mọi tùy chọn có tên backchannel

Trong quan hệ OIDC chuẩn, OP có thể gửi logout token đã ký tới endpoint backchannel của RP. RP phải kiểm tra chữ ký, issuer, audience, thời điểm và các claim đặc thù logout trước khi xác định phiên cần hủy. Một broker vừa là RP vừa là OP có thể tiếp tục phát thông báo xuống các RP của nó. Xem [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Nhưng tên “Backchannel Logout” trong một màn hình provider không đủ chứng minh hai bên đang sử dụng đúng cùng giao thức và thông điệp. Phải xác minh tài liệu của provider và phiên bản Keycloak được triển khai.

Đặc biệt, một số IdP chỉ xử lý logout qua browser vì cần cookie để nhận diện phiên. Gửi request từ Keycloak server không mang cookie browser của người dùng. Do đó, đổi sang backchannel chỉ vì muốn tránh redirect có thể làm mất điều kiện cần để IdP kết thúc phiên; hạn chế này được nêu trong [cấu hình OIDC identity provider của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Lập hợp đồng theo từng chiều:

| Chiều | Cần làm rõ |
|---|---|
| Keycloak đề nghị IdP logout | Endpoint, method, dữ liệu nhận diện phiên, cách xác thực, có cần browser không |
| IdP thông báo Keycloak logout | Endpoint đã đăng ký, giao thức, kiểm tra thông điệp, phạm vi phiên |
| Keycloak thông báo ứng dụng logout | Cơ chế front-channel/backchannel và ánh xạ session ứng dụng |

Logout do IdP khởi tạo là một ca kiểm thử riêng. Việc Keycloak chủ động gọi logout IdP thành công không chứng minh chiều ngược lại đã được đăng ký và hoạt động.

Khi phải chuyển thông báo giữa các tầng, mỗi quan hệ dùng issuer, client và định danh phiên của nó. Không relay nguyên logout token dành cho Keycloak đến ứng dụng cuối nếu token đó không có đúng issuer và audience mà ứng dụng tin cậy.

## 6. Nếu phía trên dùng SAML

Một ứng dụng phía dưới có thể dùng OIDC trong khi Keycloak liên kết IdP phía trên bằng SAML. Khi đó không tồn tại một `id_token_hint` OIDC chung cho cả chuỗi.

SAML Single Logout dùng thông điệp `LogoutRequest` và `LogoutResponse`; định danh chủ thể và `SessionIndex` tham gia xác định phiên theo giao thức. Binding được hỗ trợ và metadata của hai bên cần khớp. Xem [SAML 2.0 Profiles, phần Single Logout](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

Ví dụ bản kiểm kê tích hợp:

```text
Chặng ứng dụng → Keycloak:
  OIDC, issuer của realm employees

Chặng Keycloak → IdP doanh nghiệp:
  SAML, SP entity ID của broker
  IdP entity ID doanh nghiệp
  Single Logout Service và binding lấy từ metadata phù hợp
```

Khi điều tra chặng SAML, ghi nhận:

- Entity ID và endpoint đang dùng có thuộc đúng môi trường hay không.
- Hai bên có hỗ trợ cùng binding cho logout không.
- Chữ ký và chứng thư tin cậy có đáp ứng cấu hình không.
- Định danh chủ thể, định danh phiên và liên kết request–response có khớp luồng ban đầu không.
- Kết quả phản hồi thể hiện logout thành công hay lỗi ở đâu.

Không bỏ kiểm tra chữ ký hoặc mở rộng endpoint tùy ý để làm một redirect vượt qua lỗi. Nếu metadata được cập nhật, cần xác minh cả chiều nhận lẫn chiều gửi sau thay đổi.

## 7. Vì sao người dùng đăng nhập lại ngay sau khi logout?

Đây là điểm cần phân biệt rõ nhất:

```text
Phiên cũ chưa bị hủy
                 khác với
Phiên cũ đã bị hủy, rồi một phiên mới được tạo
```

Ví dụ diễn biến:

```text
10:00:00  Ứng dụng kết thúc session APP-1
10:00:01  Keycloak kết thúc session KC-1
10:00:02  Browser được đưa về một trang yêu cầu xác thực
10:00:03  Trang đó khởi tạo authorization request mới
10:00:04  IdP vẫn còn phiên IDP-1 nên xác thực người dùng
10:00:05  Keycloak tạo session KC-2
10:00:06  Ứng dụng tạo session APP-2
```

Các định danh ở đây chỉ minh họa. Nếu chỉ nhìn vào việc ứng dụng “lại đăng nhập được”, đội vận hành có thể nhầm KC-2 là KC-1 chưa bị hủy.

Những bằng chứng giúp phân biệt là thời điểm tạo phiên, luồng authorization mới, lần đổi authorization code và sự kiện xác thực mới. Việc giao diện không hỏi mật khẩu không đủ xác định một phiên cũ còn tồn tại.

### Tránh tạo lại phiên ngay trên trang kết thúc

Trang sau logout nên là trang công khai, không tự động bắt đầu đăng nhập ngay khi tải. Nếu trang landing nằm sau middleware yêu cầu xác thực, browser có thể lập tức quay lại Keycloak và IdP.

Một thiết kế dễ kiểm chứng là:

```text
/logout-complete
  hiển thị trạng thái đã rời ứng dụng
  không tự khởi tạo SSO
  có nút “Đăng nhập lại” do người dùng chủ động chọn
```

Thiết kế này không tự giải quyết logout IdP, nhưng tránh che lấp kết quả bằng một lần login mới ngoài ý muốn.

## 8. Đăng xuất và xác thực mới là hai yêu cầu riêng

Nếu nghiệp vụ yêu cầu xác thực lại trước thao tác nhạy cảm, đừng chỉ dùng logout như một cách gián tiếp buộc nhập mật khẩu.

OIDC có `prompt=login` và `max_age` để yêu cầu xác thực lại hoặc giới hạn độ cũ của lần xác thực; khi dùng `max_age`, ID token trả về phải có `auth_time`. Xem [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

Trong mô hình broker, phải kiểm tra yêu cầu ở chặng ứng dụng–Keycloak được xử lý như thế nào ở chặng Keycloak–IdP. Không mặc định một tham số tự động được chuyển nguyên nghĩa xuyên qua mọi giao thức và tầng trung gian.

Xác thực mới cũng không nhất thiết đồng nghĩa gõ mật khẩu. Tùy chính sách, người dùng có thể dùng passkey, xác thực thiết bị hoặc phương thức khác. Tiêu chí cần mô tả mức độ bảo đảm và độ mới xác thực, thay vì chỉ mô tả một màn hình.

Với máy dùng chung, còn phải xem xét phiên thiết bị và phạm vi kiểm soát của hệ điều hành hoặc hệ thống nguồn. Web logout ở một realm không tự chứng minh người tiếp theo sẽ không được hệ thống nguồn xác thực tự động.

## 9. Nhiều tầng trung gian làm giới hạn tích hợp lộ rõ hơn

Mở rộng mô hình:

```text
Ứng dụng → Keycloak dịch vụ → Broker doanh nghiệp → IdP nguồn
```

Mỗi chặng cần có khả năng gửi, nhận và ánh xạ logout. Một chặng chỉ hỗ trợ login có thể làm chuỗi đăng nhập hoạt động hoàn hảo nhưng chuỗi logout dừng lại ở đó.

Không thể suy ra khả năng logout từ việc đăng nhập thành công. OIDC discovery mô tả metadata của provider; các khả năng và endpoint logout cần được kiểm tra theo phần mở rộng tương ứng, không suy ra từ sự hiện diện của authorization endpoint. Xem [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html).

Lập bảng khả năng trước khi cam kết SLO cho toàn chuỗi:

| Chặng | Giao thức đăng nhập | Logout đi lên | Logout đi xuống | Kết quả đã kiểm chứng |
|---|---|---|---|---|
| Ứng dụng–Keycloak | OIDC | Cơ chế ứng dụng khởi tạo | Front/backchannel ứng dụng hỗ trợ | Điền từ kiểm thử |
| Keycloak–broker doanh nghiệp | OIDC hoặc SAML | Theo tích hợp provider | Theo đăng ký broker | Điền từ kiểm thử |
| Broker doanh nghiệp–IdP nguồn | Theo thiết kế nguồn | Theo hợp đồng nguồn | Theo khả năng nguồn | Điền từ kiểm thử |

Các ô chưa biết là giới hạn cần làm rõ. Không lấp chúng bằng giả định rằng một thành phần trung gian sẽ tự chuyển tiếp mọi thông điệp.

## 10. Xử lý thất bại một phần

Logout qua nhiều hệ thống không phải giao dịch nguyên tử. Có thể ứng dụng đã hủy phiên, Keycloak đã kết thúc SSO nhưng IdP bị timeout hoặc browser bị đóng trước khi hoàn tất chặng ngoài.

Thiết kế ứng dụng cần kết thúc quyền dùng phiên cục bộ theo phạm vi của mình và xử lý kết quả chặng ngoài một cách rõ ràng. Không khôi phục session ứng dụng đã hủy chỉ để quay lại trạng thái “tất cả cùng đăng nhập” khi một IdP lỗi.

Một thông báo phù hợp khi chưa xác nhận chặng ngoài là:

> Phiên tại ứng dụng đã kết thúc. Chưa xác nhận đăng xuất khỏi nhà cung cấp danh tính doanh nghiệp.

Thông báo này chỉ nên được hiển thị khi hệ thống có bằng chứng tương ứng. Không dùng trạng thái HTTP 200 từ một trang landing làm bằng chứng toàn bộ chuỗi đã hủy phiên.

Các biện pháp thiết kế nên có:

- Điểm kết thúc công khai và không tạo vòng lặp login–logout.
- Xử lý callback lặp an toàn và liên kết callback với đúng giao dịch.
- Giới hạn URL quay về theo các địa chỉ đã đăng ký; không nhận URL tùy ý làm đích redirect.
- Timeout và quan sát lỗi rõ theo chặng; tránh retry mù một luồng browser đã mất ngữ cảnh.
- Bản ghi kiểm toán đủ nối sự kiện giữa các hệ thống mà không lộ token hay cookie.

Không xóa ngữ cảnh broker thủ công trước khi thư viện hoàn thành các bước cần dùng nó. Cách làm đó có thể khiến callback không còn liên kết được với giao dịch logout. Hãy dùng luồng được hỗ trợ và kiểm thử theo đúng bản phân phối đang chạy.

## 11. Kiểm thử theo từng lớp, trước khi kiểm tra cả chuỗi

Chuẩn bị hai ứng dụng A, B cùng realm và một IdP kiểm thử. Ghi rõ browser profile, realm, alias IdP, client ở mỗi phía và phiên bản cấu hình. Không dùng cùng một tên “client” để chỉ cả ứng dụng cuối lẫn broker tại IdP.

### Quy trình kiểm tra

1. Đăng nhập A qua IdP đã chọn; sau đó đăng nhập B qua cùng phiên Keycloak. Xác nhận tài nguyên được bảo vệ thật sự truy cập được.
2. Ghi định danh tương quan của phiên ở từng tầng theo cách không lộ giá trị nhạy cảm. Xác định provider tạo phiên ban đầu.
3. Khởi tạo logout từ A và giữ log Network của browser. Thu thập thêm log server cho các chặng backchannel.
4. Xác nhận A đã vô hiệu hóa phiên cũ, không chỉ chuyển sang trang trống.
5. Xác nhận phiên Keycloak mục tiêu đã kết thúc và B phản ứng đúng với cơ chế logout của nó.
6. Xác nhận request đi lên IdP dùng đúng endpoint, quan hệ client và đường quay về; kiểm tra kết quả theo công cụ hoặc log mà IdP cung cấp.
7. Khi quay lại A, quan sát có authorization request mới không. Phân biệt tạo phiên mới với chấp nhận lại phiên cũ.
8. Kiểm tra riêng token còn hạn, refresh token và phiên trên thiết bị khác nếu chúng thuộc tiêu chí nghiệp vụ.

Một request API được bảo vệ là bằng chứng tốt hơn việc chỉ nhìn tên người dùng trên màn hình cũ. Access token kiểm tra cục bộ có thể còn thời hạn sử dụng; phải nêu rõ cơ chế API áp dụng khi đánh giá kết quả logout.

### Ma trận ca kiểm thử

| Ca | Điều cần chứng minh |
|---|---|
| Login qua IdP, logout từ ứng dụng | Cả chặng downstream và upstream hoạt động theo phạm vi đã chọn |
| Login trực tiếp tại Keycloak | Không dựa vào việc người dùng có tài khoản IdP liên kết để suy đoán phiên nguồn |
| Logout được khởi tạo ở IdP | Chiều thông báo ngược đã được tích hợp và xác minh |
| IdP không hỗ trợ logout | Hệ thống mô tả đúng giới hạn, ứng dụng vẫn xử lý phiên của mình |
| IdP timeout hoặc trả lỗi | Có bằng chứng thất bại một phần, không rơi vào vòng lặp |
| Browser đóng giữa luồng | Phân biệt các bước đã hoàn thành và chưa được xác nhận |
| Hai phiên hoặc hai thiết bị | Hành động chỉ tác động phạm vi dự kiến hoặc phạm vi đã công bố |
| Hai tenant có tên người dùng giống nhau | Không logout nhầm theo email hoặc định danh không có phạm vi issuer |
| Chứng thư hoặc khóa IdP được thay | Luồng xác minh thông điệp vẫn hoạt động theo quy trình xoay khóa |

## 12. Chẩn đoán theo triệu chứng

| Triệu chứng | Giả thuyết cần kiểm tra trước |
|---|---|
| Ứng dụng mất phiên nhưng login lại không hỏi gì | IdP còn phiên hoặc có cơ chế xác thực tự động; kiểm tra luồng login mới |
| Keycloak mất phiên nhưng B vẫn truy cập được | B chưa xử lý logout, session store chưa cập nhật hoặc API còn chấp nhận token |
| IdP báo callback không hợp lệ | Sai đăng ký đường quay về của broker tại IdP |
| Logout OIDC hoạt động, logout SAML thất bại | Kiểm tra metadata, binding, chữ ký và định danh phiên của chặng SAML |
| Backchannel trả thành công nhưng cookie IdP còn | Provider có thật sự hỗ trợ kết thúc phiên theo cách đó không? |
| Chỉ một số tenant hoặc provider lỗi | Kiểm tra alias, cấu hình và đăng ký client của đúng quan hệ |
| Cứ logout xong lại login ngay | Trang kết thúc tự yêu cầu xác thực hoặc frontend tự khởi tạo SSO |

Tránh sửa đồng thời nhiều tầng khi chưa có bằng chứng. Một lần thay logout URL, redirect URI và cơ chế session ứng dụng cùng lúc có thể che nguyên nhân và làm kết quả khó tái lập.

## 13. Bài tập tình huống

Cổng học tập đăng nhập qua Keycloak; Keycloak liên kết một IdP doanh nghiệp bằng OIDC. Khi người dùng bấm đăng xuất, session của cổng học tập và Keycloak đều được ghi nhận đã kết thúc. Browser sau đó được chuyển về `/dashboard`, nơi yêu cầu xác thực. Một authorization request mới đi qua Keycloak đến IdP; người dùng quay lại dashboard mà không nhập mật khẩu.

Hãy trả lời:

1. Có thể kết luận session Keycloak cũ chưa bị hủy không?
2. Những bằng chứng nào cho thấy đây là một lần đăng nhập mới?
3. Cần thay đổi gì nếu mục tiêu chỉ là giữ trạng thái đã rời ứng dụng?
4. Cần xác minh gì thêm nếu mục tiêu là đăng xuất khỏi cả IdP doanh nghiệp?

Một lời giải phù hợp là chưa thể kết luận logout cũ thất bại. Cần đối chiếu định danh và thời điểm tạo session, authorization request mới và sự kiện phát hành token mới. Để không tự tạo lại phiên, dùng trang kết thúc công khai, chỉ bắt đầu login khi người dùng chủ động chọn. Để bao phủ IdP, xác minh khả năng logout của provider, cấu hình quan hệ broker, request/response thực tế và phạm vi IdP cam kết xử lý.

Nếu IdP không hỗ trợ phạm vi mong muốn, cần phản ánh giới hạn đó trong thiết kế và tiêu chí nghiệm thu. Một nhãn “đăng xuất toàn bộ” không thể tạo ra khả năng mà chuỗi tích hợp chưa có.