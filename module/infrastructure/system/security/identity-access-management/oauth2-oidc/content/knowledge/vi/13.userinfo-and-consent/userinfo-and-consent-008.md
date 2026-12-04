# Quyền người dùng rút lại và ảnh hưởng tới ứng dụng

Khi người dùng chấp thuận cho một ứng dụng truy cập dữ liệu qua OAuth 2.0 hoặc OpenID Connect (OIDC), authorization server (AS) có thể lưu một **grant** gắn với người dùng, client, tài nguyên và các scope được cấp. Người dùng có thể rút lại quyền này trong trang quản lý ứng dụng hoặc quyền truy cập của tài khoản tại nhà cung cấp danh tính. Khi grant bị thu hồi, ứng dụng có thể mất khả năng làm mới token hoặc gọi API, nhưng tác động không phải lúc nào cũng xuất hiện tức thì với mọi access token và mọi phiên đang hoạt động.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, cần phân biệt việc người dùng thu hồi consent với logout, thu hồi token và xóa dữ liệu. Hiểu đúng các ranh giới này giúp ứng dụng web, mobile và dịch vụ phản ứng an toàn khi người dùng rút quyền, thông báo rõ chức năng bị ảnh hưởng và tránh tiếp tục truy cập dữ liệu ngoài phạm vi được phép. Nội dung áp dụng chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Consent và grant được lưu ở đâu?

Trong luồng OAuth/OIDC, client gửi yêu cầu với các scope cần cho một tính năng. AS kiểm tra đăng ký client, chính sách tổ chức, quyền của người dùng và quyết định consent. Nếu được chấp thuận, AS có thể lưu grant để những lần sử dụng tiếp theo không phải hỏi lại cùng một quyền.

Một grant thường có thể gắn với:

- **Subject:** người dùng đã chấp thuận.
- **Client:** ứng dụng được cấp quyền.
- **Resource hoặc audience:** API/tài nguyên mà ứng dụng được phép truy cập.
- **Scope:** tập quyền được chấp thuận, ví dụ `calendar.read` hoặc `files.read`.
- **Thời điểm và trạng thái:** lúc cấp, lần sử dụng gần nhất, trạng thái còn hiệu lực hoặc đã bị thu hồi.

Đây là mô hình khái niệm; cách lưu và quản lý grant cụ thể phụ thuộc nhà cung cấp. OAuth 2.0 không quy định một giao diện người dùng chung để quản lý mọi consent. Nhiều nhà cung cấp cung cấp trang “Connected apps”, “Third-party access” hoặc “Ứng dụng đã kết nối” để người dùng xem và thu hồi quyền.

Ví dụ, một ứng dụng lịch được cấp:

```text
client: calendar-assistant
subject: user-184
resource: https://api.example.com/calendar
scopes: calendar.read calendar.events.write
```

Người dùng có thể quyết định thu hồi toàn bộ grant của ứng dụng hoặc, nếu nhà cung cấp hỗ trợ, chỉ rút một phần scope. Sau khi grant không còn hiệu lực, ứng dụng không được giả định rằng các quyền đã cấp trước đây vẫn có thể dùng để truy cập trong tương lai.

## 2. Người dùng thu hồi consent như thế nào?

Một quy trình phổ biến diễn ra trong trang quản lý tài khoản của OP:

1. Người dùng mở trang bảo mật hoặc quyền riêng tư của tài khoản.
2. Người dùng xem danh sách ứng dụng bên thứ ba đã được cấp quyền.
3. Người dùng chọn ứng dụng và xem nhà phát hành, tài nguyên hoặc quyền đã cấp nếu nhà cung cấp hiển thị.
4. Người dùng chọn thu hồi quyền hoặc ngắt kết nối ứng dụng.
5. OP cập nhật trạng thái grant theo chính sách của mình và có thể vô hiệu hóa refresh token hoặc các quyền liên quan.

Tên màn hình, cách xác nhận và phạm vi thu hồi khác nhau giữa các OP. Một số hệ thống thu hồi toàn bộ grant của client cho người dùng; một số cho phép thu hồi theo resource hoặc scope. Ứng dụng không nên giả định người dùng có thể thu hồi từng scope nếu nhà cung cấp không hỗ trợ.

### Không có một API quản lý consent người dùng chung cho mọi OP

OAuth 2.0 định nghĩa token revocation endpoint trong RFC 7009 để client yêu cầu thu hồi token mà client đang nắm giữ. Endpoint này không đồng nghĩa với một API phổ quát cho người dùng quản lý mọi grant của họ. Việc người dùng rút consent thường được thực hiện qua giao diện hoặc cơ chế riêng của OP.

Nếu sản phẩm cần hiển thị trạng thái quyền đã cấp, hãy dùng API quản trị hoặc API consent do nhà cung cấp công bố và được cấp quyền phù hợp. Không tự suy đoán endpoint quản lý grant hoặc gọi token revocation endpoint thay cho chức năng quản lý consent của OP.

## 3. Phân biệt thu hồi consent, thu hồi token và logout

Ba hành động này có liên quan nhưng xử lý những lớp khác nhau:

| Hành động | Điều gì bị tác động? | Điều gì không tự động được đảm bảo? |
| --- | --- | --- |
| **Thu hồi consent/grant** | Quyền mà client được phép yêu cầu hoặc tiếp tục sử dụng theo grant đã lưu tại AS. | Không nhất thiết kết thúc phiên cục bộ của ứng dụng, xóa dữ liệu đã tải hoặc làm mọi access token lập tức vô hiệu. |
| **Thu hồi token** | Một token cụ thể, thường là refresh token hoặc access token được gửi đến revocation endpoint. | Không nhất thiết xóa toàn bộ grant của người dùng hoặc kết thúc phiên SSO tại OP. |
| **Logout ứng dụng** | Phiên đăng nhập cục bộ do ứng dụng quản lý, chẳng hạn cookie hoặc server-side session. | Không nhất thiết thu hồi grant, refresh token, access token hoặc phiên SSO của OP. |
| **Logout tại OP/SSO** | Phiên đăng nhập của người dùng tại OpenID Provider theo cơ chế logout được hỗ trợ. | Không tự động xóa mọi phiên ứng dụng hoặc thu hồi mọi token đã phát hành. |

Ví dụ: người dùng thu hồi quyền của ứng dụng lịch trong trang tài khoản OP. Phiên web của ứng dụng có thể vẫn còn cookie đăng nhập; tuy nhiên, lần gọi API tiếp theo có thể thất bại nếu access token đã mất hiệu lực hoặc API kiểm tra trạng thái quyền. Nếu ứng dụng chỉ xóa cookie của mình, grant tại OP vẫn có thể còn nguyên và người dùng có thể cấp lại quyền trong lần đăng nhập sau.

## 4. Ảnh hưởng đến refresh token và access token

Khi grant bị thu hồi, AS có thể từ chối các yêu cầu dùng refresh token để cấp access token mới. Client có thể nhận lỗi `invalid_grant` hoặc lỗi tương ứng theo nhà cung cấp. Nếu refresh token rotation được bật, việc thu hồi có thể làm mất hiệu lực token hiện tại và có thể ảnh hưởng cả token family liên quan.

Access token đã được phát hành trước khi thu hồi có thể có hành vi khác nhau tùy kiến trúc:

- **Token opaque với introspection:** resource server hỏi AS về trạng thái token. Nếu trạng thái được cập nhật kịp thời, token đã thu hồi có thể bị từ chối ở lần introspection tiếp theo.
- **JWT được xác minh cục bộ:** resource server thường kiểm tra chữ ký và claim mà không gọi AS ở mỗi request. JWT vẫn có thể được chấp nhận đến `exp` nếu không có cơ chế kiểm tra trạng thái bổ sung.
- **Cơ chế thu hồi hoặc sự kiện riêng:** một số hệ thống dùng denylist, session/version check, back-channel event hoặc cơ chế nội bộ để chặn token sớm hơn. Khả năng và độ trễ phụ thuộc triển khai.

Do đó, không nên hứa với người dùng rằng thu hồi consent luôn ngắt quyền truy cập ngay tức thì. Hệ thống cần thiết kế thời hạn access token, introspection hoặc cơ chế thu hồi phù hợp với mức độ nhạy cảm của dữ liệu.

### Ví dụ chuỗi sự kiện

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant OP as Authorization server / OP
    participant App as Ứng dụng
    participant API as Resource server
    U->>OP: Thu hồi grant của ứng dụng
    OP->>OP: Cập nhật grant và chính sách token
    App->>OP: Dùng refresh token để xin access token mới
    OP-->>App: Từ chối refresh (ví dụ invalid_grant)
    App->>API: Request với access token cũ (nếu còn giữ)
    API->>OP: Introspection / kiểm tra trạng thái (nếu có)
    OP-->>API: Token inactive
    API-->>App: Từ chối truy cập
```

Sơ đồ thể hiện trường hợp hệ thống có introspection. Nếu API chỉ xác minh JWT cục bộ, token cũ có thể còn được chấp nhận đến khi hết hạn. Vì vậy, ứng dụng và API phải phối hợp chính sách token thay vì chỉ dựa vào giao diện thu hồi grant.

## 5. Ứng dụng cần phản ứng ra sao khi quyền bị rút lại?

Ứng dụng cần coi việc không thể refresh hoặc API từ chối token là tín hiệu quyền truy cập không còn hợp lệ. Cách xử lý nên rõ ràng và không lặp lại request vô hạn.

Một quy trình thực tế:

1. **Nhận biết lỗi xác thực/ủy quyền:** phân biệt lỗi token hết hạn, token bị thu hồi, scope thiếu, lỗi mạng và lỗi tạm thời của API.
2. **Dừng retry vô hạn:** nếu refresh trả `invalid_grant` hoặc OP xác nhận grant không còn hiệu lực, đánh dấu credential liên quan là không dùng được.
3. **Xóa thông tin xác thực không còn hợp lệ:** xóa refresh token và access token tương ứng khỏi kho lưu trữ an toàn; không tiếp tục dùng lại token cũ.
4. **Cập nhật phiên ứng dụng:** tùy chính sách, kết thúc phiên có phụ thuộc vào quyền đã mất hoặc giữ phiên ở chế độ giới hạn nếu người dùng vẫn có thể sử dụng các tính năng khác.
5. **Thông báo cụ thể:** giải thích rằng quyền truy cập đã bị thu hồi và tính năng nào không còn hoạt động; tránh thông báo chung chung như “lỗi hệ thống”.
6. **Cho phép cấp quyền lại khi cần:** chỉ khởi tạo authorization request mới khi người dùng chủ động dùng tính năng cần scope đó; hiển thị yêu cầu quyền rõ ràng.
7. **Ghi nhận sự kiện an toàn:** lưu thời điểm, client, resource, mã lỗi và hành động xử lý; không ghi token hoặc bí mật vào log.

Không tự động chuyển người dùng qua luồng consent liên tục chỉ vì một API trả lỗi. Nếu người dùng đã chủ động rút quyền, ứng dụng cần tôn trọng quyết định đó và chờ hành động cấp quyền lại của họ.

## 6. Ảnh hưởng đến UserInfo Endpoint và dữ liệu hồ sơ

Trong OIDC, client gọi UserInfo Endpoint bằng access token để lấy các claim về người dùng. Scope được cấp quyết định phần thông tin mà OP có thể trả về, ví dụ `profile` hoặc `email`.

Khi người dùng thu hồi grant hoặc quyền liên quan:

- Access token dùng cho UserInfo có thể bị từ chối nếu đã mất hiệu lực hoặc không còn quyền phù hợp.
- UserInfo Endpoint có thể trả lỗi như `401 Unauthorized` khi token không hợp lệ; cách phản hồi cụ thể theo đặc tả và nhà cung cấp.
- Client có thể không lấy được claim mới hoặc không thể cập nhật hồ sơ từ OP.
- Dữ liệu hồ sơ ứng dụng đã lưu trước đó không tự động biến mất chỉ vì grant bị thu hồi.

Ứng dụng nên chỉ lưu các claim cần cho chức năng, ghi nhận nguồn và thời điểm đồng bộ, đồng thời có chính sách xử lý khi không còn quyền cập nhật. Không được tiếp tục gọi UserInfo bằng token đã biết là không hợp lệ hoặc tìm cách lấy claim qua scope khác để né quyết định của người dùng.

### Dữ liệu đã tải trước đó

Thu hồi consent thường kiểm soát quyền truy cập tiếp theo. Nó không tự động xóa bản sao dữ liệu đã được ứng dụng lấy trước đó, chẳng hạn tên, ảnh đại diện, email hoặc lịch đã đồng bộ. Việc lưu, xóa hoặc cung cấp bản sao dữ liệu đã thu thập chịu chính sách quyền riêng tư, điều khoản dịch vụ và quy định pháp luật áp dụng.

Ứng dụng cần:

- Xác định dữ liệu nào được lưu sau khi lấy từ UserInfo/API và mục đích lưu.
- Dừng đồng bộ hoặc truy cập dữ liệu mới khi quyền tương ứng bị thu hồi.
- Xóa hoặc ẩn dữ liệu khi có yêu cầu hợp lệ hoặc khi chính sách lưu trữ yêu cầu.
- Giữ lại dữ liệu tối thiểu khi có nghĩa vụ pháp lý hoặc yêu cầu kiểm toán, đồng thời thông báo rõ cơ sở lưu giữ nếu cần.
- Không tuyên bố “đã xóa dữ liệu khỏi OP” nếu ứng dụng chỉ xóa bản sao của mình, hoặc ngược lại.

## 7. Thu hồi một phần scope và suy giảm chức năng

Một số OP cho phép người dùng hoặc quản trị viên thu hồi một phần quyền. Ví dụ, ứng dụng được cấp `calendar.read` và `calendar.events.write`; người dùng chỉ rút quyền ghi nhưng vẫn giữ quyền đọc.

Ứng dụng không nên coi grant là một quyền duy nhất bật/tắt cho mọi tính năng. Hãy ánh xạ scope sang chức năng:

| Scope | Tính năng phụ thuộc | Khi scope bị thu hồi |
| --- | --- | --- |
| `calendar.read` | Xem lịch | Không tải hoặc hiển thị lịch mới từ OP; tính năng khác không phụ thuộc scope này có thể tiếp tục. |
| `calendar.events.write` | Tạo/cập nhật sự kiện | Tắt thao tác ghi; có thể vẫn cho xem lịch nếu `calendar.read` còn hiệu lực. |
| `profile` | Lấy claim hồ sơ | Ngừng đồng bộ claim cần scope; dùng dữ liệu cục bộ theo chính sách hiện hành. |
| `email` | Lấy claim email | Ngừng yêu cầu hoặc cập nhật email từ OP nếu không còn quyền. |

Scope trong access token có thể được biểu diễn dưới dạng chuỗi `scope`, quyền dạng claim hoặc một mô hình riêng của nhà cung cấp. Resource server vẫn phải kiểm tra quyền thực tế. Việc ứng dụng ẩn một nút trên giao diện không thay thế kiểm tra quyền tại API.

Nếu OP chỉ hỗ trợ thu hồi toàn bộ grant, ứng dụng phải xử lý theo phạm vi thực tế đó và thông báo các chức năng bị ảnh hưởng. Không giả định có thể xin lại một scope nhỏ hơn nếu nhà cung cấp không hỗ trợ mô hình đó.

## 8. Consent của người dùng và quyền quản trị cấp trước

Trong môi trường doanh nghiệp, quyền có thể được cấp bởi quản trị viên thay mặt tenant, thay vì do từng người dùng chấp thuận. Khi đó, người dùng cuối có thể không có quyền tự thu hồi grant ở cấp tổ chức.

Phân biệt:

- **User consent:** người dùng cấp quyền cho client trong phạm vi họ có thể cho phép.
- **Admin consent:** quản trị viên phê duyệt quyền theo chính sách tenant; có thể áp dụng cho nhiều người dùng hoặc workload.
- **Application permission:** dịch vụ hoạt động bằng danh tính ứng dụng, không nhất thiết gắn với một người dùng đang đăng nhập.

Nếu quyền được cấp ở cấp tenant, người dùng có thể cần liên hệ quản trị viên để yêu cầu thu hồi. Việc người dùng logout khỏi ứng dụng không thu hồi application permission. Quản trị viên cần dùng công cụ quản lý ứng dụng/consent của OP để thu hồi quyền tổ chức, sau đó phối hợp với resource server và hệ thống token.

Ứng dụng nên thông báo đúng chủ thể có thể xử lý yêu cầu. Không hiển thị nút “Thu hồi quyền” cho người dùng nếu thao tác thực tế cần quyền quản trị tenant mà họ không có.

## 9. Thiết kế trải nghiệm khi người dùng rút quyền

Thông báo phù hợp giúp người dùng hiểu tác động và giữ quyền kiểm soát. Ví dụ:

```text
Bạn đã thu hồi quyền truy cập lịch cho Calendar Assistant.

Calendar Assistant không thể đồng bộ lịch hoặc tạo sự kiện mới.
Các dữ liệu lịch đã đồng bộ trước đây có thể vẫn được lưu trong tài khoản
ứng dụng theo chính sách dữ liệu của dịch vụ.

Bạn có thể kết nối lại khi muốn sử dụng các tính năng lịch.
```

Thông báo cần nói rõ:

- Ứng dụng hoặc nhà cung cấp nào bị ảnh hưởng.
- Quyền/tính năng nào không còn khả dụng.
- Phiên ứng dụng có bị kết thúc hay chỉ một tích hợp bị ngắt.
- Dữ liệu đã đồng bộ được giữ hay xóa theo chính sách nào.
- Cách cấp quyền lại nếu người dùng chủ động muốn tiếp tục.

Ứng dụng không nên gây áp lực hoặc làm người dùng hiểu rằng phải cấp lại quyền để tiếp tục sử dụng các chức năng không liên quan. Hãy thiết kế graceful degradation: phần nào không cần scope bị thu hồi vẫn hoạt động bình thường nếu chính sách cho phép.

## 10. Ví dụ thực tế: người dùng ngắt kết nối ứng dụng lưu trữ tệp

Một người dùng cấp cho ứng dụng quản lý tài liệu hai scope `files.read` và `files.write`. Sau một thời gian, họ mở trang quản lý tài khoản tại OP và thu hồi quyền của ứng dụng.

1. OP cập nhật grant theo chính sách của nhà cung cấp.
2. Lần refresh tiếp theo của ứng dụng bị từ chối vì grant hoặc refresh token không còn hiệu lực.
3. Ứng dụng đánh dấu kết nối lưu trữ là disconnected, xóa token không còn dùng được và dừng tác vụ đồng bộ nền.
4. Nếu API kiểm tra trạng thái token qua introspection, access token cũ có thể bị từ chối ngay sau khi trạng thái được cập nhật. Nếu API chỉ xác minh JWT cục bộ, token cũ có thể còn hiệu lực đến `exp`.
5. Giao diện ứng dụng thông báo người dùng đã ngắt kết nối và các chức năng đọc/ghi tệp từ nhà cung cấp không còn hoạt động.
6. Các bản sao tệp hoặc metadata đã lưu trong ứng dụng được xử lý theo chính sách lưu trữ/xóa dữ liệu riêng; thu hồi grant không tự xóa chúng.
7. Nếu người dùng muốn kết nối lại, ứng dụng bắt đầu authorization request mới và yêu cầu đúng scope cần thiết.

Ví dụ này cho thấy thu hồi quyền là một thay đổi trong quan hệ cấp quyền giữa người dùng, client và tài nguyên. Ứng dụng phải xử lý cả token, phiên, tác vụ nền và dữ liệu đã lưu.

## 11. Checklist cho ứng dụng

- [ ] Phân biệt consent/grant với token revocation, logout cục bộ và logout tại OP.
- [ ] Biết nhà cung cấp quản lý consent qua trang tài khoản hay API quản trị riêng.
- [ ] Xử lý lỗi refresh token bị thu hồi, chẳng hạn `invalid_grant`, mà không retry vô hạn.
- [ ] Xóa token không còn hợp lệ khỏi kho lưu trữ an toàn và dừng tác vụ nền liên quan.
- [ ] Hiểu access token cũ có thể còn hiệu lực đến `exp` nếu API không có introspection hoặc cơ chế thu hồi bổ sung.
- [ ] Kiểm tra quyền tại resource server; không chỉ ẩn tính năng ở giao diện.
- [ ] Xử lý UserInfo/API từ chối token và ngừng đồng bộ claim khi quyền không còn.
- [ ] Phân biệt user consent với admin consent và application permission.
- [ ] Thông báo rõ chức năng bị ảnh hưởng, phiên ứng dụng và trạng thái dữ liệu đã đồng bộ.
- [ ] Có quy trình xóa dữ liệu đã lưu theo chính sách quyền riêng tư; không giả định thu hồi grant tự xóa dữ liệu.
- [ ] Chỉ yêu cầu consent lại khi người dùng chủ động dùng chức năng cần quyền.
- [ ] Ghi audit event nhưng không ghi access token, refresh token hoặc ID Token vào log.

Khi người dùng rút lại consent, ứng dụng cần tôn trọng quyết định đó ở các lần truy cập tiếp theo. Grant, token, phiên ứng dụng và dữ liệu đã lưu có vòng đời khác nhau; xử lý đúng từng lớp giúp ứng dụng ngừng truy cập phù hợp, giải thích rõ tác động và cho phép người dùng chủ động cấp quyền lại khi cần.
