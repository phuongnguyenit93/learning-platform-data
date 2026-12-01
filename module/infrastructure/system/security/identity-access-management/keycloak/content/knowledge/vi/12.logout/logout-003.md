# Front-channel logout và phụ thuộc hành vi trình duyệt

Front-channel logout dùng trình duyệt để chuyển thông báo đăng xuất từ Keycloak đến các ứng dụng đã tham gia phiên SSO. Cơ chế này thuận tiện vì không cần Keycloak mở kết nối trực tiếp đến từng ứng dụng, nhưng kết quả phụ thuộc vào việc trình duyệt có tải được các endpoint, có cho truy cập trạng thái phiên và có tiếp tục thực hiện trang đăng xuất hay không.

Trong một nền tảng danh tính tập trung, “đã đăng xuất khỏi Keycloak” và “mọi ứng dụng đã vô hiệu hóa phiên cục bộ” là hai kết quả cần kiểm tra riêng. Bài này tập trung vào front-channel logout của OIDC trong Keycloak, giải thích giới hạn của trình duyệt và cách thiết kế endpoint ứng dụng có thể kiểm chứng. Các nguyên tắc không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Ba loại trạng thái cần phân biệt

Giả sử một người dùng đăng nhập vào cổng học tập và hệ thống báo cáo thông qua cùng một realm Keycloak.

| Trạng thái | Đơn vị quản lý | Điều xảy ra nếu chỉ xóa trạng thái này |
|---|---|---|
| Phiên SSO tại Keycloak | Keycloak | Các ứng dụng có thể vẫn giữ phiên cục bộ đang dùng |
| Phiên ứng dụng | Từng ứng dụng hoặc session store của nó | Ứng dụng khác và phiên SSO chưa chắc bị ảnh hưởng |
| Token hoặc dữ liệu trong trình duyệt | Mã frontend và cơ chế lưu trữ của browser | Chưa chứng minh session server đã bị vô hiệu hóa |

Ví dụ, ứng dụng báo cáo sử dụng một cookie trỏ đến session trong database. Keycloak kết thúc SSO không tự xóa bản ghi đó. Ứng dụng phải nhận được thông báo hoặc áp dụng một cơ chế khác để chấm dứt quyền sử dụng phiên.

Ngược lại, một tab vẫn hiển thị tên người dùng có thể chỉ đang giữ giao diện cũ. Cần gọi một tài nguyên thực sự yêu cầu xác thực để biết phiên còn được chấp nhận hay không. Giao diện, cookie và quyết định cấp quyền ở server là các bằng chứng khác nhau.

## 2. Front-channel logout vận chuyển thông báo như thế nào?

Trong OIDC, Keycloak đóng vai trò OpenID Provider, gọi tắt là OP; ứng dụng là Relying Party, gọi tắt là RP. OP tạo trang chứa iframe trỏ đến logout URI đã đăng ký của từng RP. Browser tải các URI đó và ứng dụng xử lý việc đăng xuất cục bộ. Cơ chế được định nghĩa trong [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant K as Keycloak
    participant A as Cổng học tập
    participant R as Hệ thống báo cáo
    U->>B: Chọn đăng xuất
    B->>K: Yêu cầu kết thúc phiên SSO
    K-->>B: Trang điều phối logout chứa iframe
    par Tải endpoint ứng dụng A
        B->>A: GET /oidc/frontchannel-logout?iss=...&sid=...
        A->>A: Xác định và vô hiệu hóa phiên liên quan
        A-->>B: Phản hồi tối giản, không cache
    and Tải endpoint ứng dụng R
        B->>R: GET /oidc/frontchannel-logout?iss=...&sid=...
        R->>R: Xác định và vô hiệu hóa phiên liên quan
        R-->>B: Phản hồi tối giản, không cache
    end
```

Sơ đồ thể hiện luồng thành công mong muốn. Các iframe là những yêu cầu riêng, không tạo thành một giao dịch phân tán có tính nguyên tử. Một ứng dụng thành công không suy ra ứng dụng khác cũng đã thành công.

Địa chỉ logout của ứng dụng phải truy cập được từ browser người dùng. Điều này khác với yêu cầu “Keycloak server truy cập được địa chỉ đó”. Một URL chỉ tồn tại trong mạng container có thể phù hợp với kết nối nội bộ nhưng không phù hợp làm URL cho browser tải.

### Phân biệt với những cơ chế gần tên

| Cơ chế | Vai trò chính |
|---|---|
| RP-Initiated Logout | Ứng dụng đề nghị OP kết thúc phiên |
| Front-channel logout | OP thông báo cho RP qua browser |
| Back-channel logout | OP gửi thông báo trực tiếp đến RP qua kết nối server |
| Kiểm tra trạng thái phiên bằng iframe | Ứng dụng phát hiện thay đổi phiên theo một cơ chế riêng |

Một lần đăng xuất có thể bắt đầu bằng RP-Initiated Logout rồi sử dụng front-channel để thông báo cho ứng dụng khác. `post_logout_redirect_uri` là nơi điều hướng sau logout, không phải endpoint nhận thông báo cho mọi RP. Xem [đặc tả RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Việc dùng iframe cũng không có nghĩa hai cơ chế iframe thực hiện cùng công việc. Iframe được tạo khi đăng xuất để gọi RP khác với iframe kiểm tra trạng thái phiên định kỳ của một adapter.

## 3. Cấu hình client trong Keycloak

Trong phần logout của một client OIDC, cần hiểu ba thiết lập:

| Thiết lập | Ý nghĩa cần kiểm tra |
|---|---|
| Front channel logout | Chọn cách nhận logout qua front-channel cho client |
| Front-channel logout URL | Endpoint ứng dụng được browser tải để xử lý logout |
| Front-channel logout session required | Yêu cầu đưa `iss` và `sid` vào thông báo để nhận diện phiên |

Tài liệu Keycloak cho biết URL front-channel mặc định dùng Home URL nếu không khai báo riêng. Một trang chủ không có xử lý logout sẽ không trở thành endpoint logout chỉ vì được dùng làm giá trị mặc định. Hãy cấu hình URL chuyên biệt và kiểm tra hành vi của nó. Xem [Logout settings trong Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Ví dụ thiết kế:

```text
Realm: employees
Client: learning-portal
Front channel logout: bật
Front-channel logout URL:
  https://learn.example.com/oidc/frontchannel-logout
Front-channel logout session required: bật
```

Các giá trị trên minh họa một hợp đồng giữa Keycloak và ứng dụng. Bật thiết lập ở Keycloak không tự tạo route, session store hoặc mã vô hiệu hóa phiên cho ứng dụng.

Không dùng trang có nút “Xác nhận đăng xuất” làm endpoint thông báo. Endpoint này được tải trong iframe và cần hoàn thành công việc mà không yêu cầu người dùng tương tác với giao diện ẩn. Nó cũng không nên bị middleware chuyển sang trang đăng nhập nếu session đã mất.

## 4. Nhận diện phiên bằng `iss` và `sid`

`iss` xác định issuer; `sid` xác định phiên trong quan hệ với issuer. Khi gửi một trong hai tham số, đặc tả yêu cầu gửi cả hai. RP có thể đối chiếu chúng với các claim tương ứng của ID token của phiên hiện tại hoặc phiên gần đây và bỏ qua thông báo không khớp. Đặc tả cũng khuyến nghị phản hồi `Cache-Control: no-store`. Xem [quy tắc xử lý tại RP](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

Một thiết kế session phía server có thể lưu ánh xạ sau khi đã xác minh ID token bằng quy trình OIDC thông thường:

```text
(issuer, client cấu hình của ứng dụng, sid từ ID token hợp lệ)
                         ↓
                tập session cục bộ liên quan
```

Đây là thiết kế minh họa. Không giả định `sid` là giá trị cookie của ứng dụng, cũng không giả định có thể lấy tùy ý một claim khác trong access token để thay thế.

### Vì sao ánh xạ phía server có ích?

Nếu ứng dụng chỉ tìm session bằng cookie đi kèm request, một iframe thiếu cookie có thể làm endpoint không biết cần đăng xuất ai. Nếu ứng dụng đã có ánh xạ `iss` và `sid`, endpoint có thể vô hiệu hóa session phía server mà không cần cookie hiện diện trong request đó.

Đây là suy luận thiết kế từ mô hình ánh xạ, không phải bảo đảm rằng mọi thư viện hoặc ứng dụng tự làm như vậy. Browser vẫn phải gửi được request; dữ liệu frontend trong những tab khác cũng chưa chắc đã được xóa ngay.

Pseudocode cho một endpoint nhận diện phiên bằng ánh xạ:

```text
on GET /oidc/frontchannel-logout:
    yêu cầu iss và sid theo hợp đồng client đã chọn
    từ chối tham số thiếu, quá dài hoặc sai định dạng
    đối chiếu iss chính xác với issuer được cấu hình

    localSessions = lookup(issuer, configuredClient, sid)
    vô hiệu hóa mọi session cục bộ phù hợp trong session store
    bỏ refresh token hoặc thông tin xác thực server gắn với chúng

    nếu browser gửi cookie ứng dụng:
        yêu cầu browser xóa cookie theo đúng phạm vi đã đặt

    trả HTML tối giản
    đặt Cache-Control: no-store
    không trả thông tin người dùng hoặc tiết lộ session có tồn tại
```

Các thuộc tính quan trọng của thiết kế này là xử lý lặp an toàn, giới hạn đúng phạm vi và thực sự thay đổi trạng thái xác thực ở server. Session đã bị vô hiệu hóa không làm lần nhận thông báo tiếp theo trở thành lỗi nghiệp vụ.

`iss` và `sid` trong query không phải một logout token có chữ ký. Chúng không tự chứng minh request được Keycloak ký hoặc được gửi qua một kênh đã xác thực. Không dựa vào tên người dùng, email hoặc một tham số tùy ý để cho phép đăng xuất tài khoản khác. Cần kiểm soát phạm vi ánh xạ, bảo vệ định danh phiên và đánh giá nguy cơ logout giả mạo theo đặc tính giao thức.

## 5. Cookie: top-level navigation và iframe là hai bối cảnh khác nhau

Một endpoint hoạt động khi mở trực tiếp trong tab chưa chứng minh nó hoạt động khi được nhúng dưới trang logout của Keycloak.

Cookie với `SameSite=Lax` thường được gửi trong một số điều hướng top-level an toàn nhưng không trong iframe cross-site; `SameSite=Strict` hạn chế hơn. Với nhu cầu gửi cookie cross-site, `SameSite=None` đi cùng `Secure` là thiết lập liên quan, nhưng vẫn chịu chính sách cookie của browser. Xem [tham chiếu Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Ví dụ cần tách rõ:

```text
Tình huống A:
  Browser mở trực tiếp https://reports.example.net/logout

Tình huống B:
  Trang https://sso.example.com chứa iframe trỏ đến
  https://reports.example.net/logout
```

Trong A, browser ở top-level của ứng dụng. Trong B, ứng dụng nằm trong ngữ cảnh nhúng cross-site. Vì vậy, việc endpoint nhìn thấy cookie ở A nhưng không thấy ở B là một giả thuyết chẩn đoán hợp lý, cần được xác nhận bằng DevTools.

Hai ứng dụng khác origin chưa chắc khác site. Chẳng hạn hai hostname con của cùng một miền đăng ký có thể là same-site khi scheme phù hợp, dù vẫn khác origin. Origin được xác định bằng scheme, host và port; không dùng thuật ngữ “cross-origin” như đồng nghĩa với “cookie bên thứ ba”. Xem [same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy).

Không đổi toàn bộ cookie sang `SameSite=None` chỉ để làm một bài kiểm tra logout thành công. Việc đó thay đổi những bối cảnh cookie được gửi và cần phù hợp thiết kế bảo vệ request của ứng dụng. Nếu có thể vô hiệu hóa session bằng ánh xạ server, hãy đánh giá cách đó trước khi làm ứng dụng phụ thuộc thêm vào cookie cross-site.

## 6. Chặn cookie và phân vùng storage

Thuộc tính cookie đúng chưa loại bỏ được chính sách chống theo dõi. Browser, chế độ riêng tư, thiết lập người dùng hoặc extension có thể chặn cookie bên thứ ba. Vì vậy `SameSite=None; Secure` không phải lệnh buộc browser phải cho phép cookie. Xem [hướng dẫn cookie bên thứ ba](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies).

Browser cũng có thể phân vùng storage theo site top-level. Khi đó, dữ liệu của ứng dụng trong iframe dưới Keycloak có thể khác vùng dữ liệu mà ứng dụng nhìn thấy khi mở ở top-level. Việc xóa dữ liệu trong iframe không chứng minh vùng dữ liệu của tab ứng dụng đã bị xóa. Xem [State Partitioning](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/State_Partitioning).

Đặc biệt cần chú ý `sessionStorage`: dữ liệu được phân theo origin và tab. Một trang logout trong iframe không phải công cụ có quyền truy cập mọi `sessionStorage` của các tab khác. Xem [Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API).

Hệ quả thực tế là nên tách hai kết quả:

- **Mất quyền sử dụng phiên:** server từ chối yêu cầu được bảo vệ vì session đã bị vô hiệu hóa.
- **Đồng bộ giao diện:** tab đang mở xóa dữ liệu hiển thị và chuyển về trạng thái đã đăng xuất.

Ứng dụng có thể bổ sung thông báo giữa các tab hoặc kiểm tra lại trạng thái khi tab được kích hoạt, nhưng các biện pháp đó cần được thiết kế riêng. Không coi việc một iframe chạy JavaScript thành công là bằng chứng tất cả tab đã dọn trạng thái.

## 7. CSP và chính sách nhúng có thể tác động ở hai phía

Có hai câu hỏi khác nhau:

| Vị trí chính sách | Câu hỏi |
|---|---|
| Trang cha chứa iframe | Trang này được phép tải iframe từ địa chỉ ứng dụng nào? |
| Phản hồi endpoint ứng dụng | Endpoint này được phép bị nhúng bởi trang cha nào? |

`frame-src` kiểm soát nguồn iframe của trang cha; nếu không khai báo, có thể áp dụng fallback qua `child-src` rồi `default-src`. Xem [CSP frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src).

`frame-ancestors` kiểm soát các trang được phép nhúng phản hồi. Nó khác với `frame-src` và không kế thừa từ `default-src`. Một endpoint bị chính sách chống nhúng như `frame-ancestors 'none'` hoặc `X-Frame-Options` chặn có thể không chạy được phần frontend như thiết kế. Xem [CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

Ví dụ một response policy cho **riêng endpoint logout** chỉ cho trang Keycloak dự kiến nhúng:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors https://sso.example.com
Cache-Control: no-store
Content-Type: text/html; charset=utf-8
```

Ví dụ này giả định endpoint không cần JavaScript hoặc tài nguyên phụ. Nó không phải chính sách để sao chép cho toàn bộ ứng dụng. Khi triển khai, kiểm tra thêm những header do reverse proxy hoặc gateway chèn vào; một cấu hình route không phản ánh chắc chắn toàn bộ header browser nhận.

Không kết luận “logout chưa chạy” chỉ từ một lỗi chặn hiển thị iframe. Nếu việc vô hiệu hóa phiên xảy ra ngay khi server xử lý GET, request có thể đã đến server trước khi browser từ chối nhúng response. Cần ghép Network, log xử lý và kết quả session để biết tác động thật sự.

Cũng không thêm CORS wildcard như biện pháp chung. Tải tài liệu trong iframe và cho JavaScript đọc response cross-origin là hai việc khác nhau. Sửa sai tầng kiểm soát vừa không giải quyết nguyên nhân, vừa có thể mở rộng quyền truy cập ngoài nhu cầu.

## 8. Đóng tab, lỗi mạng và điều hướng sớm

Tài liệu Keycloak lưu ý rằng người dùng đóng browser trước khi trang logout được render hoặc trước khi thông báo được gửi có thể khiến session ứng dụng chưa bị vô hiệu hóa. Tài liệu cũng khuyến nghị cân nhắc back-channel để có cách chấm dứt phiên client đáng tin cậy hơn. Xem [Front-channel Logout trong hướng dẫn quản trị](https://www.keycloak.org/docs/latest/server_admin/index.html).

Một trang điều phối có thể gặp:

- Endpoint của một ứng dụng không phản hồi hoặc có lỗi DNS/TLS.
- Browser hủy request khi người dùng đóng tab hay chuyển trang.
- Endpoint chuyển hướng sang login rồi bị chính sách nhúng chặn.
- Request được xử lý nhưng response bị mất, khiến người quan sát không biết chắc kết quả.

Thiết kế endpoint nên làm ít công việc và hoàn thành vô hiệu hóa phiên trước khi dựng giao diện. Không phụ thuộc vào thao tác click, thư viện frontend lớn hoặc nhiều request phụ để thực hiện phần cốt lõi.

Trong một cụm ứng dụng, thao tác vô hiệu hóa phải có hiệu lực ở nơi các request tiếp theo được kiểm tra. Nếu chỉ xóa session trong bộ nhớ của node vừa nhận iframe, load balancer có thể đưa request sau sang node khác vẫn giữ phiên. Đây là vấn đề thiết kế session của ứng dụng, không thể giải quyết bằng cách tăng thời gian chờ của trang Keycloak.

## 9. Access token còn hiệu lực và giới hạn của kết luận logout

Một API kiểm tra JWT cục bộ có thể tiếp tục chấp nhận access token chưa hết hạn dù phiên SSO đã kết thúc. Do đó, cần xác định yêu cầu nghiệp vụ là chấm dứt phiên web, ngăn lấy token mới hay chặn ngay mọi truy cập API.

Đối với ứng dụng browser dùng adapter JavaScript của Keycloak, tài liệu nêu rằng khi browser hạn chế cookie bên thứ ba, phát hiện logout qua session-status iframe có thể bị vô hiệu hóa; ứng dụng phát hiện khi thử refresh token thay vì được báo ngay. Đây là một giới hạn khác của cơ chế kiểm tra phiên, cần phân biệt với thông báo front-channel đang học. Xem [giới hạn browser của JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Ví dụ, sau logout:

```text
T0: Keycloak kết thúc phiên SSO
T1: Ứng dụng A vô hiệu hóa session server
T2: Tab B vẫn hiển thị dữ liệu đã tải trước đó
T3: API B nhận access token cũ và kiểm tra chữ ký, thời hạn cục bộ
T4: Lần refresh token của B bị từ chối
```

Các mốc này có thể phản ánh những cơ chế khác nhau, không nhất thiết là cùng một lỗi. Khi yêu cầu chặn ngay API, phải thiết kế cơ chế kiểm tra và thu hồi thích hợp ở tầng cấp quyền; front-channel logout đơn lẻ không tạo ra bảo đảm đó.

## 10. Quy trình kiểm tra thực tế

Chuẩn bị hai ứng dụng kiểm thử A và B có session riêng, cùng đăng nhập qua một realm. Mỗi lần chạy ghi rõ phiên bản browser, chế độ riêng tư, thiết lập cookie và topology hostname; không dựa vào nhãn chung “đã thử trên Chrome”.

### Các bước

1. Đăng nhập A rồi B trong cùng một browser profile. Xác nhận cả hai thực sự có quyền gọi tài nguyên được bảo vệ.
2. Bật Preserve log trong Network. Xóa dữ liệu ghi lại của lần thử trước nhưng giữ phiên cần kiểm tra.
3. Khởi tạo logout từ A theo luồng đã thiết kế.
4. Kiểm tra trang logout có tạo request đến endpoint của B hay không; ghi URL, trạng thái, redirect và lý do browser báo chặn.
5. Kiểm tra có cookie trong request không nếu endpoint dựa vào cookie; nếu dựa vào `iss` và `sid`, kiểm tra ánh xạ và số session bị vô hiệu hóa ở server.
6. Mở lại một tài nguyên được bảo vệ của B. Phân biệt trang cũ từ cache với một request mới đến server.
7. Kiểm tra riêng khả năng refresh và kết quả của access token đã phát hành nếu chúng thuộc phạm vi yêu cầu.

Không ghi token, cookie hoặc `sid` nguyên văn vào báo cáo dùng chung. Dùng correlation ID và định danh đã rút gọn hoặc băm theo quy trình quan sát của hệ thống.

### Ma trận thử nghiệm tối thiểu

| Biến thể | Kết quả cần quan sát |
|---|---|
| Cookie bên thứ ba được cho phép | Luồng tham chiếu khi browser ít hạn chế |
| Cookie bên thứ ba bị chặn | Endpoint còn nhận diện đúng phiên không? |
| Chế độ riêng tư | Khác biệt về cookie/storage và mức bảo vệ |
| Ứng dụng same-site và cross-site | Phân biệt nguồn ảnh hưởng của cookie |
| Đóng tab ngay sau logout | Ứng dụng nào chưa nhận hoặc chưa xử lý thông báo? |
| Endpoint trả lỗi hoặc timeout | Giao diện và trạng thái server phản ánh ra sao? |
| Thông báo lặp hoặc phiên đã mất | Endpoint có xử lý an toàn và ổn định không? |
| Session ứng dụng trên nhiều node | Node khác có tiếp tục chấp nhận phiên cũ không? |

### Đọc bằng chứng theo mức độ

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Keycloak hiển thị trang hoàn tất | Luồng tại OP đã đi đến trang đó | Mọi RP đã hủy phiên |
| Network có GET tới RP | Browser đã khởi tạo request đó | Đúng session đã bị vô hiệu hóa |
| RP trả HTTP 200 | Endpoint đã trả thành công ở tầng HTTP | Session store đã đổi đúng |
| Session store ghi vô hiệu hóa | Trạng thái server đã được cập nhật | Mọi tab đã xóa token/giao diện |
| Tài nguyên được bảo vệ từ chối phiên | Quyền dùng phiên đó đã bị chặn | Mọi token khác của người dùng đều mất hiệu lực |

## 11. Khi nào nên chọn cơ chế khác?

Front-channel phù hợp khi ứng dụng thực sự hỗ trợ endpoint nhúng và đội vận hành chấp nhận giới hạn truyền thông qua browser. Nếu yêu cầu chấm dứt session server không phụ thuộc việc người dùng giữ tab mở, cân nhắc back-channel.

Back-channel dùng request server đến server mang logout token; RP phải xác minh token theo đặc tả trước khi xử lý. Cách này tránh phụ thuộc cookie iframe nhưng vẫn cần kết nối, xử lý lỗi và session store phù hợp. Nó cũng không tự xóa dữ liệu hiển thị trong mọi tab. Xem [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Với từng client, kiểm tra đúng lựa chọn cơ chế của Keycloak thay vì giả định đã bật cả hai và một cơ chế sẽ tự cứu mọi lỗi của cơ chế kia. Ngoài ra, thông báo đăng xuất không thay thế việc đặt thời hạn phiên, thời hạn token và xử lý refresh bị từ chối.

## 12. Bài tập tình huống

Một hệ thống báo cáo có endpoint logout hoạt động khi mở trực tiếp. Khi đăng xuất từ Keycloak, browser gọi endpoint trong iframe, nhận HTTP 200 nhưng ứng dụng báo cáo vẫn truy cập được. Endpoint hiện chỉ tìm phiên bằng cookie; Network cho thấy request iframe không gửi cookie ứng dụng.

Hãy giải thích vì sao HTTP 200 chưa đủ và chọn cách điều tra tiếp theo.

Một lời giải hợp lý là xác minh endpoint đã trả “không tìm thấy phiên” mà không vô hiệu hóa bản ghi nào. Sau đó kiểm tra bối cảnh same-site/cross-site, thuộc tính cookie và chính sách browser. Nếu hợp đồng client sử dụng `iss` và `sid`, đánh giá bổ sung ánh xạ session phía server để giảm phụ thuộc cookie. Cuối cùng, lặp lại kiểm tra bằng tài nguyên được bảo vệ trên mọi node liên quan.

Nếu sau thay đổi session server đã mất nhưng tab cũ vẫn hiện tên người dùng, tiếp tục kiểm tra request mới thay vì kết luận thao tác vô hiệu hóa thất bại. Đó có thể là phần đồng bộ giao diện còn thiếu, cần xử lý bằng thiết kế frontend riêng.