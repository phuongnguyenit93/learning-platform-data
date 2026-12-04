# Thu hồi refresh token và access token theo khả năng provider

Trong OAuth 2.0, access token cho phép client gọi resource server trong phạm vi quyền được cấp. Refresh token cho phép client yêu cầu access token mới tại authorization server mà không cần người dùng thực hiện lại toàn bộ authorization flow. Khi người dùng rút lại consent, quản trị viên vô hiệu hóa ứng dụng, credential bị lộ hoặc thiết bị bị mất, hệ thống cần có cách chấm dứt quyền sử dụng các token liên quan.

Thu hồi token (token revocation) là thao tác yêu cầu authorization server vô hiệu hóa một token. RFC 7009 định nghĩa revocation endpoint để client gửi token cần thu hồi. Tuy nhiên, hiệu lực thực tế phụ thuộc loại token, cách provider quản lý grant và cách resource server kiểm tra trạng thái token. Thu hồi refresh token thường ngăn việc xin access token mới; access token đã phát hành có thể vẫn dùng được đến khi hết hạn nếu API chỉ xác minh chữ ký JWT cục bộ.

Vì vậy, thiết kế thu hồi phải xem xét đồng thời authorization server, client và resource server. Client dừng sử dụng token và xóa bản sao cục bộ; provider xử lý token/grant theo chính sách; resource server cần cơ chế nhận biết token đã bị thu hồi nếu yêu cầu chặn ngay lập tức. Nội dung áp dụng cho web, mobile, SPA và service, không phụ thuộc Java hoặc Spring Security.

## Hai loại token và mục tiêu thu hồi

Access token và refresh token có vai trò khác nhau, vì vậy cách thu hồi và tác động cũng khác:

| Token | Nơi được gửi | Mục đích | Tác động thường mong muốn khi thu hồi |
|---|---|---|---|
| Access token | Resource server/API | Truy cập tài nguyên theo audience và scope | Ngăn API chấp nhận token cho các request tiếp theo |
| Refresh token | Token endpoint của authorization server | Xin access token mới | Ngăn client tiếp tục làm mới access token từ grant đó |

Refresh token thường có vòng đời dài và có thể tạo nhiều access token trong suốt grant. Thu hồi refresh token là bước quan trọng để chặn việc tiếp tục cấp token mới. Tuy nhiên, thu hồi refresh token không tự động bảo đảm mọi access token đã được phát hành trước đó lập tức mất hiệu lực.

Access token có thể là opaque token hoặc JWT tự chứa:

- Với **opaque token**, resource server thường gọi introspection endpoint hoặc dùng cơ chế trạng thái do provider cung cấp. Khi trạng thái bị thu hồi được cập nhật, API có thể từ chối token ở lần kiểm tra tiếp theo.
- Với **JWT tự chứa**, resource server có thể chỉ xác minh chữ ký, issuer, audience và thời hạn. Nếu không kiểm tra trạng thái trực tuyến hoặc danh sách thu hồi, JWT đã phát hành có thể tiếp tục hợp lệ đến exp.

Không được suy luận rằng provider hỗ trợ revocation endpoint thì mọi API lập tức biết token đã bị thu hồi. Cần kiểm tra rõ khả năng của provider và cơ chế kiểm tra trạng thái tại từng resource server.

## Revocation endpoint theo RFC 7009

RFC 7009 định nghĩa endpoint để client gửi token cần thu hồi. Authorization server thường công bố địa chỉ endpoint trong metadata. Với OAuth Authorization Server Metadata, trường **revocation_endpoint** cho biết URL được hỗ trợ. Client phải lấy endpoint từ metadata hoặc cấu hình đáng tin cậy của issuer, không tự dựng URL và không lấy URL từ token chưa xác minh.

Request thường là HTTP POST với nội dung form URL-encoded:

~~~http
POST /revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<token-to-revoke>&token_type_hint=refresh_token
~~~

Các tham số chính:

- **token**: token cần thu hồi. Đây là tham số bắt buộc.
- **token_type_hint**: gợi ý loại token, chẳng hạn refresh_token hoặc access_token. Đây là tham số tùy chọn; server có thể bỏ qua nếu không xác định được loại token.

Confidential client xác thực tại endpoint bằng phương thức đã đăng ký. Public client không có shared secret đáng tin cậy; nó gửi thông tin nhận diện theo quy tắc provider hỗ trợ. Client chỉ gửi token đến revocation endpoint qua TLS. Không đặt token trong URL, query string, shell argument hoặc log.

Ví dụ thu hồi access token:

~~~http
POST /revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

token=<access-token>&token_type_hint=access_token
~~~

Đây là ví dụ cấu trúc. Client phải dùng đúng endpoint, phương thức xác thực và loại token được provider hỗ trợ. Một số provider có thể không hỗ trợ thu hồi access token trực tiếp hoặc có quy tắc riêng về các token liên quan cùng grant.

## Diễn giải phản hồi thu hồi

Theo RFC 7009, nếu request được xử lý hợp lệ, authorization server trả HTTP 200. Phản hồi thành công không nhất thiết cho biết token trước đó có tồn tại hay đang còn hiệu lực hay không. Server có thể trả 200 cả khi token không hợp lệ hoặc đã bị thu hồi, nhằm tránh tiết lộ trạng thái token cho bên gọi.

Vì vậy, client nên hiểu phản hồi 200 là yêu cầu revocation đã được endpoint xử lý theo giao thức, không phải bằng chứng độc lập rằng mọi resource server đã chặn token tức thời.

Nếu client authentication thất bại hoặc request không hợp lệ, server có thể trả lỗi OAuth tương ứng. Client cần phân biệt lỗi xác thực client, lỗi định dạng request và lỗi kết nối. Không retry vô hạn khi credential sai hoặc endpoint từ chối rõ ràng.

Sau khi gửi revocation request:

1. Ghi nhận kết quả xử lý ở dạng sự kiện không chứa token.
2. Dừng sử dụng token đó ngay ở client.
3. Xóa token khỏi cache/kho lưu trữ cục bộ sau khi xử lý theo chính sách.
4. Dừng các tác vụ nền phụ thuộc grant đã bị thu hồi.
5. Nếu cần chặn access token ngay, xác minh provider có cơ chế cập nhật trạng thái tại resource server hay không.

## Thu hồi refresh token và token liên quan

Refresh token có thể thuộc một grant hoặc token family, nhất là khi provider áp dụng rotation. Khi thu hồi một refresh token, authorization server có thể vô hiệu hóa token đó và các token liên quan theo chính sách của mình. RFC 7009 cho phép server thu hồi các token khác dựa trên cùng authorization grant, nhưng phạm vi cụ thể phụ thuộc triển khai.

Các khả năng có thể gặp:

| Hành vi provider | Ý nghĩa vận hành |
|---|---|
| Chỉ vô hiệu hóa refresh token được gửi | Client không thể dùng token đó để refresh; access token đã cấp có thể vẫn còn hiệu lực |
| Vô hiệu hóa toàn bộ token family | Các refresh token liên quan trong chuỗi rotation không còn dùng được |
| Vô hiệu hóa grant hoặc consent | Những token khác được cấp từ cùng grant có thể bị ảnh hưởng |
| Thu hồi cả access token liên quan | Resource server cần nhận biết trạng thái mới theo cơ chế provider hỗ trợ |
| Thu hồi theo phiên hoặc tài khoản | Có thể ảnh hưởng nhiều client/session, cần xác nhận phạm vi trước khi vận hành |

Không giả định tất cả provider có cùng hành vi. Tài liệu provider cần xác định token family, grant, consent và session có liên hệ ra sao; một số provider cung cấp API quản trị riêng để thu hồi grant hoặc tất cả phiên của người dùng.

Với refresh token rotation, nếu token cũ bị sử dụng lại sau khi đã đổi, authorization server có thể phát hiện replay và thu hồi cả token family. Client cần lưu token mới nguyên tử, đồng bộ các thao tác refresh và không tiếp tục dùng token cũ. Nếu phát hiện replay, cần xem đây là dấu hiệu credential có thể đã bị sao chép.

## Thu hồi access token theo khả năng resource server

Tác động của revocation lên access token phụ thuộc cách API xác minh token:

| Cách resource server kiểm tra | Khả năng nhận biết thu hồi |
|---|---|
| JWT tự xác minh chữ ký và exp, không kiểm tra trạng thái | Thường tiếp tục chấp nhận token đến khi exp |
| Opaque token qua introspection mỗi request | Có thể nhận trạng thái inactive ở lần introspection kế tiếp |
| Introspection có cache | Chậm hơn một khoảng tối đa bằng TTL cache hoặc cơ chế invalidation |
| JWT kết hợp denylist theo jti | Có thể từ chối token bị thu hồi khi denylist được cập nhật |
| JWT kết hợp sự kiện thu hồi/trạng thái grant | Có thể cập nhật nhanh nếu kênh sự kiện tin cậy và mọi node nhận được |

### Opaque token và introspection

Resource server gửi token đến introspection endpoint để hỏi token còn active hay không. RFC 7662 định nghĩa introspection response với claim **active**. Khi provider cập nhật trạng thái thu hồi, introspection có thể trả active=false cho các lần kiểm tra sau.

Nếu resource server cache kết quả introspection, cần giới hạn TTL theo yêu cầu thu hồi. Cache dài giảm tải nhưng kéo dài khoảng thời gian token đã thu hồi vẫn được chấp nhận. Với API nhạy cảm, có thể dùng TTL ngắn hơn hoặc kiểm tra trực tuyến cho thao tác quan trọng.

Introspection endpoint cũng là endpoint nhạy cảm. Resource server phải xác thực khi gọi, bảo vệ credential, chỉ gửi token đến đúng issuer và không ghi token vào log. Không cho client công khai tự do introspect token của người khác nếu provider không thiết kế cho mục đích đó.

### JWT tự chứa và denylist

JWT tự chứa cho phép xác minh cục bộ nhưng khó thu hồi tức thời nếu resource server không hỏi trạng thái. Một lựa chọn là denylist chứa mã định danh token như jti hoặc fingerprint được tạo theo cách an toàn. Khi token bị thu hồi, hệ thống thêm định danh vào denylist; API kiểm tra denylist sau khi xác minh chữ ký.

Denylist cần được phân phối nhất quán đến mọi instance, có TTL không vượt thời hạn token và được bảo vệ khỏi sửa đổi trái phép. Không lưu nguyên bearer token trong danh sách nếu có thể dùng jti hoặc fingerprint. Nếu JWT không có jti và profile không cung cấp định danh phù hợp, cần xác định một cơ chế nhận diện token khác theo thiết kế; không tự bịa claim cho token đã phát hành.

Một cách khác là dùng sự kiện thu hồi hoặc phiên bản grant. Resource server nhận cập nhật từ authorization server và từ chối token gắn với grant đã bị vô hiệu hóa. Kênh sự kiện phải có xác thực, chống giả mạo, xử lý mất kết nối và khả năng đồng bộ lại trạng thái sau khi node khởi động.

## Chọn thời hạn access token phù hợp

Access token ngắn hạn làm giảm khoảng thời gian sử dụng sau khi bị đánh cắp hoặc thu hồi mà resource server chưa nhận được trạng thái mới. Tuy nhiên, TTL quá ngắn làm tăng số lần xin token và tải lên authorization server.

Chọn TTL dựa trên:

- Mức độ nhạy cảm của tài nguyên và hành động API.
- Khả năng thu hồi trực tuyến hoặc phân phối trạng thái.
- Độ trễ và độ sẵn sàng của authorization server/introspection endpoint.
- Khả năng cache token và làm mới an toàn của client.
- Rủi ro token bị đánh cắp trong môi trường chạy.
- Yêu cầu vận hành khi provider hoặc mạng tạm thời không khả dụng.

Không dùng TTL ngắn thay cho mọi biện pháp bảo vệ. Token vẫn cần audience và scope hẹp, TLS, lưu trữ an toàn, kiểm soát quyền trên tài nguyên và quy trình xử lý sự cố.

## Các tình huống cần thu hồi

| Tình huống | Hành động ở client | Hành động cần xem xét ở provider/resource server |
|---|---|---|
| Người dùng chọn ngắt kết nối ứng dụng | Dừng tác vụ nền, thu hồi refresh token/grant nếu có, xóa credential cục bộ | Thu hồi grant hoặc token liên quan theo phạm vi consent |
| Thiết bị bị mất | Báo mất thiết bị, dừng sử dụng token, xóa từ xa nếu có | Thu hồi refresh token, session hoặc grant gắn với thiết bị |
| Client secret/private key bị lộ | Dừng client hoặc chuyển credential theo kế hoạch sự cố | Vô hiệu hóa credential/client, thu hồi token liên quan và điều tra |
| Refresh token bị phát lại | Ngừng refresh, không dùng token cũ, yêu cầu xác thực lại | Thu hồi token family/grant theo chính sách rotation |
| Nhân viên rời tổ chức | Dừng các tác vụ dùng danh tính đó | Thu hồi grant/session và áp dụng chính sách tài khoản |
| Quyền API bị thu hẹp | Dừng hành động không còn được phép | Thu hồi hoặc thay grant; cập nhật policy tại resource server |
| Tài khoản bị khóa | Dừng các tác vụ đại diện người dùng | Vô hiệu hóa session/grant và cập nhật trạng thái tại API |

Thu hồi token không thay thế việc xóa dữ liệu đã được client tải về hoặc lưu trước đó. Khi người dùng rút consent, ứng dụng cần thực hiện thêm quy trình xử lý dữ liệu theo mục đích, chính sách lưu giữ và nghĩa vụ áp dụng.

## Quy trình thu hồi đầu cuối

Một quy trình vận hành rõ ràng có thể gồm:

1. **Xác định phạm vi:** token cụ thể, token family, grant, phiên, client hay toàn bộ tài khoản.
2. **Dừng hoạt động client:** ngừng request mới và tác vụ nền phụ thuộc quyền sắp thu hồi.
3. **Gọi revocation endpoint:** gửi token qua TLS, kèm token_type_hint nếu biết và client authentication khi cần.
4. **Xử lý phản hồi:** ghi nhận mã kết quả, không diễn giải HTTP 200 thành xác nhận mọi API đã chặn token.
5. **Xóa credential cục bộ:** xóa access/refresh token và cache liên quan khỏi kho hoạt động.
6. **Cập nhật resource server:** kích hoạt introspection, denylist, sự kiện thu hồi hoặc chính sách grant/session phù hợp.
7. **Xác minh hiệu lực:** thử request kiểm soát bằng token đã thu hồi tại các resource server cần bảo vệ.
8. **Lưu audit:** ghi actor, thời điểm, client, phạm vi và kết quả; không ghi giá trị token hoặc secret.
9. **Khôi phục có kiểm soát:** nếu người dùng muốn tiếp tục, thực hiện authorization flow mới và xin consent phù hợp.

~~~mermaid
flowchart TD
    A[Phát sinh yêu cầu thu hồi] --> B[Xác định token, grant hoặc session]
    B --> C[Dừng tác vụ và request mới]
    C --> D[Gọi revocation endpoint]
    D --> E{Provider xử lý request?}
    E -- Không --> F[Retry có giới hạn hoặc quy trình quản trị]
    E -- Có --> G[Xóa token cục bộ]
    G --> H[Cập nhật trạng thái resource server]
    H --> I[Kiểm tra token đã bị chặn theo yêu cầu]
    I --> J[Ghi audit không chứa token]
~~~

Nếu provider không hỗ trợ revocation endpoint, cần dùng API quản trị hoặc quy trình thu hồi được tài liệu hóa. Không tự gửi token đến endpoint không rõ nguồn gốc. Nếu không thể thu hồi access token ngay, có thể giảm rủi ro bằng cách vô hiệu hóa grant/credential, giảm TTL ở lần cấp tiếp theo, cập nhật trạng thái tại resource server và theo dõi token cũ đến khi hết hạn.

## Khác biệt theo loại ứng dụng

| Loại ứng dụng | Nơi lưu token | Cách thực hiện thu hồi |
|---|---|---|
| Web có backend | Backend hoặc kho credential server-side | Backend gọi revocation endpoint, xóa token/session server-side và kết thúc cookie session |
| SPA | Môi trường trình duyệt hoặc BFF | Xóa trạng thái client; nếu dùng BFF, backend thu hồi token và kết thúc session; tránh để token còn trong tab/cache |
| Mobile | Keychain/Keystore hoặc vùng lưu trữ bảo mật | Gọi revocation khi còn kết nối, xóa credential cục bộ, xử lý thiết bị mất qua kênh quản trị |
| Service-to-service | Secret manager hoặc cache credential của workload | Thu hồi token/grant hoặc vô hiệu hóa workload credential; cập nhật cache và policy tại resource server |

Đăng xuất giao diện và thu hồi token là hai thao tác liên quan nhưng không đồng nhất. Một ứng dụng có thể xóa session cục bộ mà không thu hồi grant tại OP. Ngược lại, thu hồi grant tại OP không tự động xóa cookie hoặc dữ liệu cục bộ của ứng dụng. Thiết kế cần mô tả rõ hành vi của từng thao tác logout, disconnect và revoke.

## Kiểm tra provider trước khi triển khai

Khả năng thu hồi khác nhau giữa các provider. Trước khi phát hành tính năng, xác minh:

- Metadata có công bố revocation_endpoint hay không.
- Endpoint hỗ trợ access token, refresh token hay cả hai.
- Phương thức client authentication nào được chấp nhận.
- Có hỗ trợ token_type_hint và loại token nào.
- Thu hồi một refresh token ảnh hưởng đến token family, grant hoặc access token liên quan ra sao.
- Access token JWT có bị chặn ngay tại resource server hay chỉ hết hiệu lực theo exp.
- Opaque token introspection cập nhật trạng thái nhanh đến mức nào.
- Cache introspection có thể được invalidation hay không và TTL tối đa là bao lâu.
- Có API quản trị để thu hồi session, grant, consent hoặc tất cả phiên của người dùng không.
- Có sự kiện/audit về revocation và cách xác minh kết quả tại các resource server.

Không dựa vào tên endpoint hoặc hành vi quan sát được ở một môi trường thử nghiệm để kết luận mọi tenant/region của provider có cùng chính sách. Ghi nhận capability và giới hạn trong cấu hình triển khai.

## Những lỗi cần tránh

- Cho rằng thu hồi refresh token sẽ lập tức vô hiệu hóa mọi access token đã cấp.
- Cho rằng HTTP 200 từ revocation endpoint chứng minh token chắc chắn đã bị chặn tại mọi API.
- Gửi token qua URL, query string hoặc log.
- Gọi revocation endpoint không lấy từ metadata/cấu hình issuer tin cậy.
- Không xác thực confidential client tại endpoint khi provider yêu cầu.
- Dùng token_type_hint như một bằng chứng xác thực token; đây chỉ là gợi ý loại token.
- Giả định provider luôn thu hồi toàn bộ token family hoặc grant khi thu hồi một token.
- Không cập nhật introspection cache, denylist hoặc trạng thái grant tại resource server.
- Xóa token cục bộ nhưng quên dừng tác vụ nền tiếp tục gọi API.
- Cho rằng logout giao diện đồng nghĩa với revoke consent hoặc grant tại OP.
- Lưu nguyên token trong audit log để “dễ điều tra”.
- Không kiểm tra hiệu lực thu hồi ở các resource server và replica liên quan.

## Tự kiểm tra

1. RFC 7009 định nghĩa endpoint nào và client gửi những tham số nào?
2. Vì sao revocation endpoint có thể trả HTTP 200 dù token đã không hợp lệ?
3. Thu hồi refresh token khác thu hồi access token ở mục tiêu và tác động như thế nào?
4. Vì sao JWT tự xác minh có thể tiếp tục được chấp nhận sau khi provider thu hồi token?
5. Introspection, denylist và sự kiện thu hồi giúp resource server nhận biết trạng thái mới ra sao?
6. Token family và replay detection liên quan thế nào đến refresh token rotation?
7. Khi provider không hỗ trợ thu hồi access token tức thời, hệ thống có thể giảm rủi ro bằng những biện pháp nào?
8. Vì sao logout, disconnect, revoke token và xóa dữ liệu cục bộ cần được mô tả thành các hành động riêng?

Người học nắm vững bài này khi có thể mô tả request/response của revocation endpoint, xác định phạm vi thu hồi theo capability của provider, phân tích khoảng thời gian access token còn hiệu lực và thiết kế quy trình phối hợp giữa client, authorization server và resource server.
