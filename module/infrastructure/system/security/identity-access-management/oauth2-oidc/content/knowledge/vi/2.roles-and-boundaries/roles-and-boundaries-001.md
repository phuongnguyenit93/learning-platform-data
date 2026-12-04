# Resource owner và tài nguyên được bảo vệ

Trong OAuth 2.0, một ứng dụng thường cần truy cập dữ liệu hoặc chức năng thuộc quyền kiểm soát của người dùng. Ví dụ, ứng dụng lịch muốn đọc sự kiện trong lịch cá nhân; ứng dụng quản lý ảnh muốn tải ảnh lên kho lưu trữ; hoặc một dịch vụ cần gọi API của dịch vụ khác. OAuth 2.0 mô tả cách cấp quyền truy cập có giới hạn cho ứng dụng mà không buộc người dùng giao mật khẩu của mình cho ứng dụng đó.

Để hiểu luồng cấp quyền, trước hết cần phân biệt **resource owner** (chủ thể có quyền cấp quyền truy cập), **protected resource** (tài nguyên được bảo vệ), **client** (ứng dụng yêu cầu truy cập), **authorization server** (máy chủ cấp quyền) và **resource server** (máy chủ cung cấp tài nguyên). Đây là những vai trò logic trong mô hình OAuth; một hệ thống triển khai có thể gộp nhiều vai trò vào cùng một sản phẩm hoặc phân tách chúng thành nhiều dịch vụ.

## Resource owner là ai?

Theo mô hình OAuth 2.0, resource owner là thực thể có khả năng cấp quyền truy cập vào một tài nguyên được bảo vệ. Trong ứng dụng hướng đến người dùng, resource owner thường là người dùng cuối. Người đó có thể cho phép một ứng dụng đọc lịch, xem hồ sơ hoặc tải tệp lên thay mặt mình.

Resource owner không nhất thiết luôn là một cá nhân. Tùy mô hình nghiệp vụ, quyền cấp truy cập có thể thuộc về một tổ chức, một tài khoản dịch vụ hoặc một thực thể khác được hệ thống nhận diện. Điều quan trọng là xác định rõ ai hoặc thực thể nào có thẩm quyền cho phép truy cập tài nguyên. Tên gọi “owner” trong OAuth mô tả vai trò cấp quyền trong giao thức; nó không tự quyết định quyền sở hữu pháp lý đối với dữ liệu.

Resource owner cũng không đồng nghĩa với client. Người dùng có thể sở hữu hoặc kiểm soát dữ liệu, trong khi client là phần mềm muốn thực hiện thao tác trên dữ liệu đó. Client chỉ được phép hành động trong phạm vi đã được cấp và các chính sách của resource server.

Trong luồng có người dùng, người dùng xác thực với authorization server bằng cơ chế đăng nhập mà hệ thống hỗ trợ. Sau đó, người dùng xem và chấp thuận yêu cầu cấp quyền nếu cần. Client không nên thu thập hoặc lưu mật khẩu của người dùng để tự đăng nhập vào hệ thống tài nguyên. Việc xác thực người dùng và việc cấp quyền cho client là hai trách nhiệm khác nhau.

## Tài nguyên được bảo vệ là gì?

Protected resource là dữ liệu hoặc chức năng mà hệ thống chỉ cho phép truy cập khi yêu cầu đáp ứng các điều kiện bảo mật. Tài nguyên có thể là:

- Dữ liệu cá nhân như hồ sơ, danh bạ, lịch và ảnh.
- Tài liệu, bản ghi hoặc đối tượng trong một không gian làm việc của tổ chức.
- Chức năng API như đọc báo cáo, tạo đơn hàng, cập nhật cấu hình hoặc khởi chạy một tác vụ.
- Tập dữ liệu hoặc thao tác thuộc một dịch vụ nội bộ.

Resource server là thành phần lưu trữ, cung cấp hoặc kiểm soát việc truy cập các tài nguyên đó. Ví dụ, một Calendar API là resource server; từng lịch và sự kiện mà API cung cấp là protected resources. Một resource server có thể quản lý nhiều loại tài nguyên và nhiều endpoint. Ngược lại, cùng một tài nguyên có thể được cung cấp qua nhiều API hoặc giao diện, miễn là các đường truy cập đều thực thi chính sách bảo vệ tương ứng.

Phân biệt hai khái niệm này giúp tránh nhầm lẫn: **tài nguyên là thứ cần bảo vệ; resource server là thành phần thực thi việc bảo vệ và cung cấp tài nguyên**. Authorization server cấp token thể hiện quyền đã được cấp, còn resource server quyết định có chấp nhận token cho yêu cầu cụ thể hay không.

## Bốn vai trò trong mô hình OAuth 2.0

| Vai trò | Trách nhiệm chính | Ví dụ trong ứng dụng lịch |
|---|---|---|
| Resource owner | Có thẩm quyền cho phép truy cập tài nguyên | Người dùng kiểm soát lịch cá nhân |
| Client | Yêu cầu quyền và dùng quyền được cấp để gọi API | Ứng dụng lịch trên điện thoại |
| Authorization server | Xác thực người dùng khi cần, thu thập consent và phát hành token | Dịch vụ định danh và cấp quyền |
| Resource server | Nhận yêu cầu, kiểm tra token và chính sách, rồi trả về hoặc từ chối tài nguyên | Calendar API |

Các vai trò này có ranh giới trách nhiệm riêng:

- **Resource owner quyết định có ủy quyền hay không.** Quyết định này có thể bị giới hạn bởi chính sách của tổ chức hoặc hệ thống.
- **Client đại diện cho ứng dụng.** Client phải khai báo danh tính của mình theo cách hệ thống yêu cầu, chỉ xin những quyền cần thiết và bảo vệ token được cấp.
- **Authorization server quản lý việc cấp quyền.** Máy chủ này xác định client, xử lý yêu cầu ủy quyền, áp dụng chính sách consent và phát hành token.
- **Resource server bảo vệ dữ liệu và chức năng.** Máy chủ này kiểm tra token, phạm vi quyền, đối tượng đích và các quy tắc truy cập của tài nguyên trước khi thực hiện thao tác.

Authorization server và resource server có thể do cùng một nhà cung cấp vận hành, nhưng hai vai trò vẫn cần được phân biệt về mặt trách nhiệm. Việc một token được phát hành thành công không có nghĩa mọi API đều phải chấp nhận token đó.

## Quyền được chuyển từ resource owner đến resource server như thế nào?

Trong một luồng ủy quyền có người dùng, client chuyển người dùng đến authorization server để yêu cầu quyền. Authorization server xác thực người dùng theo cơ chế đăng nhập của mình, hiển thị yêu cầu và ghi nhận quyết định cấp quyền. Nếu yêu cầu được chấp thuận, authorization server cấp thông tin ủy quyền cho client. Client dùng access token tương ứng để gọi resource server.

```mermaid
sequenceDiagram
    actor RO as Resource owner
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    RO->>C: Yêu cầu dùng chức năng
    C->>AS: Yêu cầu ủy quyền
    AS->>RO: Xác thực và xin consent khi cần
    RO->>AS: Chấp thuận quyền được yêu cầu
    AS-->>C: Cấp authorization code
    C->>AS: Đổi code lấy token
    AS-->>C: Access token
    C->>RS: Gọi API kèm access token
    RS->>RS: Kiểm tra token và chính sách tài nguyên
    RS-->>C: Trả dữ liệu hoặc từ chối
```

Sơ đồ mô tả các vai trò và quan hệ ủy quyền ở mức khái quát. Trong luồng Authorization Code hiện đại, PKCE ràng buộc việc đổi authorization code với client đã khởi tạo yêu cầu. Cách chuyển hướng, lưu token và bảo vệ phiên sẽ khác nhau theo loại ứng dụng web, mobile hay dịch vụ, nhưng ranh giới giữa client, authorization server và resource server vẫn giữ nguyên.

Access token là thông tin xác thực quyền truy cập dành cho resource server. Token có thể biểu diễn các quyền như đọc sự kiện hoặc cập nhật hồ sơ. Resource server phải kiểm tra token theo định dạng và chính sách đã thỏa thuận với authorization server. Với token dạng JWT, việc kiểm tra thường bao gồm chữ ký, issuer, audience và thời hạn; với token opaque, resource server có thể dùng cơ chế introspection. Sau đó, server vẫn phải kiểm tra scope và quyền trên chính tài nguyên được yêu cầu.

## Scope không thay thế quyền trên từng tài nguyên

Scope mô tả nhóm thao tác mà client được phép yêu cầu, chẳng hạn `calendar.events.read` hoặc `files.upload`. Ý nghĩa và cách đặt tên scope do hệ thống API xác định. Authorization server có thể cấp ít quyền hơn client yêu cầu, hoặc từ chối yêu cầu theo chính sách. Resource server phải thực thi scope đã được cấp; không được xem việc client gửi một scope trong request là bằng chứng rằng scope đó đã được chấp thuận.

Scope thường có phạm vi khái quát. Một token có scope đọc sự kiện lịch không tự động cho phép đọc lịch của mọi người dùng. Resource server còn phải kiểm tra quyền trên đối tượng cụ thể, quan hệ giữa người gọi và tài nguyên, tenant hoặc workspace, trạng thái tài khoản và các quy tắc nghiệp vụ khác. Ví dụ, token có quyền đọc sự kiện vẫn có thể bị từ chối khi client yêu cầu sự kiện thuộc lịch mà người dùng không được phép xem.

Consent cũng cần được hiểu đúng. Consent là quyết định cho phép client thực hiện một nhóm thao tác trong ngữ cảnh được hiển thị cho người dùng. Consent không thay thế việc kiểm tra quyền ở mỗi yêu cầu, không đảm bảo tài nguyên sẽ luôn tồn tại và không vô hiệu hóa chính sách bảo vệ của resource server. Hệ thống có thể giới hạn hoặc thu hồi quyền theo thay đổi tài khoản, chính sách tổ chức hoặc quyết định bảo mật.

## Ví dụ: ứng dụng lịch đọc sự kiện

Giả sử người dùng An kết nối một ứng dụng lịch bên thứ ba với tài khoản lịch của mình:

1. An là resource owner vì An có thẩm quyền cấp quyền cho ứng dụng truy cập lịch của An.
2. Ứng dụng lịch là client. Ứng dụng yêu cầu scope chỉ đọc sự kiện vì tính năng hiện tại không cần sửa hoặc xóa dữ liệu.
3. Authorization server xác thực An và ghi nhận việc An chấp thuận yêu cầu theo chính sách consent.
4. Authorization server cấp access token cho client. Token giới hạn theo client, resource server, thời hạn và quyền đã được cấp theo cấu hình của hệ thống.
5. Client gửi access token đến Calendar API. Calendar API kiểm tra token, scope đọc sự kiện và quyền của An đối với lịch được yêu cầu.
6. Nếu mọi điều kiện đều hợp lệ, API trả về các sự kiện mà An được phép xem. Nếu token hợp lệ nhưng lịch thuộc người khác hoặc nằm ngoài phạm vi truy cập của An, API vẫn phải từ chối.

Ví dụ này cho thấy quyền truy cập hình thành từ nhiều lớp: quyền được ủy quyền cho client, phạm vi của token và chính sách trên tài nguyên cụ thể. Không lớp nào trong số đó có thể được bỏ qua chỉ vì một lớp khác đã thành công.

## Những ranh giới bảo mật cần giữ

- **Không để client thay resource owner quyết định quyền.** Client có thể yêu cầu scope, nhưng authorization server và chính sách cấp quyền quyết định quyền nào được phát hành.
- **Không để access token đi sai nơi nhận.** Access token được gửi đến resource server phù hợp với audience của token. ID token trong OpenID Connect cung cấp thông tin xác thực cho client; nó không phải access token để gọi API.
- **Không chỉ kiểm tra token ở mức tổng quát.** Resource server cần kiểm tra tính hợp lệ của token, scope và quyền truy cập đối với đối tượng cụ thể. Bỏ qua bước cuối có thể dẫn đến lỗi truy cập trực tiếp đối tượng (IDOR/BOLA).
- **Không cấp scope rộng hơn chức năng cần dùng.** Quyền tối thiểu làm giảm hậu quả nếu client hoặc token bị lộ.
- **Không giả định mọi luồng đều có người dùng tương tác.** Với client credentials, client có thể hoạt động thay mặt chính nó hoặc theo quyền dịch vụ đã được cấu hình trước; khi đó không có bước consent tương tác của một resource owner là con người trong mỗi lần cấp token.
- **Không coi việc xác thực là ủy quyền.** OpenID Connect bổ sung lớp xác thực danh tính trên OAuth 2.0. Việc biết người dùng đã đăng nhập không tự động chứng minh người dùng hoặc client có quyền truy cập một tài nguyên cụ thể.

Các nguyên tắc này áp dụng cho ứng dụng web, ứng dụng mobile và giao tiếp giữa các dịch vụ. Công nghệ hoặc framework có thể cung cấp thư viện hỗ trợ, nhưng trách nhiệm bảo vệ tài nguyên vẫn thuộc về các thành phần thực hiện vai trò tương ứng trong kiến trúc.

## Tự kiểm tra

1. Một ứng dụng muốn đọc lịch của người dùng. Ai là resource owner, ai là client và thành phần nào bảo vệ các sự kiện lịch?
2. Vì sao một access token có scope đọc lịch hợp lệ vẫn chưa đủ để cho phép đọc mọi lịch trong hệ thống?
3. Khi authorization server đã cấp token, resource server còn phải kiểm tra những gì trước khi trả dữ liệu?
4. Trong luồng client credentials, vì sao không nên mặc định rằng có một người dùng cuối đang trực tiếp chấp thuận từng yêu cầu?

Nếu có thể trả lời các câu hỏi này, người học đã nắm được ranh giới cơ bản giữa chủ thể cấp quyền, ứng dụng yêu cầu quyền và thành phần chịu trách nhiệm bảo vệ tài nguyên trong OAuth 2.0/OIDC.
