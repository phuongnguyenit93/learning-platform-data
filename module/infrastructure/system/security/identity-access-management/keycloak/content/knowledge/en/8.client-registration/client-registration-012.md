# Client Policies để áp dụng yêu cầu bảo mật nhất quán

Khi một realm có nhiều client, hướng dẫn cấu hình thủ công không đủ để duy trì yêu cầu bảo mật. Một đội có thể bật PKCE, đội khác quên bật; một client mới có redirect URI quá rộng; một lần cập nhật vô tình thay phương thức xác thực đã được phê duyệt.

Client Policies trong Keycloak cung cấp cơ chế chọn những client/ngữ cảnh phù hợp và áp dụng các bộ yêu cầu bằng profile cùng executor. Mục tiêu là đưa một phần tiêu chuẩn cấu hình thành kiểm soát tại hệ thống danh tính, giúp phát hiện hoặc từ chối những thao tác và request không đáp ứng yêu cầu.

Cơ chế này cần được thiết kế theo loại client và điểm kiểm tra thực tế. **Một policy được bật không tự chứng minh mọi client đã an toàn, mọi cấu hình cũ đã được sửa hoặc mọi yêu cầu của một tiêu chuẩn đã được đáp ứng.**

## 1. Phân biệt Client Policies với những lớp kiểm soát khác

Client Policies bảo vệ một số đặc tính của client và tương tác giao thức được cơ chế hỗ trợ. Nó không thay thế toàn bộ mô hình quản trị và phân quyền.

| Cơ chế | Câu hỏi chính |
|---|---|
| Quyền đăng ký/quản trị client | Ai được tạo, sửa hoặc xóa client? |
| Client Policies | Client và request có đáp ứng yêu cầu áp dụng cho chúng không? |
| Client authentication | Client chứng minh danh tính bằng phương thức nào? |
| Role và scope | Chủ thể/client được cấp và trình bày những quyền nào? |
| Xác minh tại API | Token có hợp lệ cho API và hành động này không? |
| Quy trình vận hành | Ai sở hữu, phê duyệt, rotation và xử lý sự cố? |

Một client xác thực bằng private key nhưng có quyền service account quá rộng vẫn là rủi ro. Một client đáp ứng profile đăng nhập nhưng API không kiểm tra audience vẫn có thể bị dùng sai mục đích.

Các cơ chế chính sách riêng cho client registration, khi phiên bản cung cấp, cũng cần được phân biệt với Client Policies. Quyền sử dụng initial access token, registration access token hoặc Admin REST API không phải cùng một vấn đề với yêu cầu bảo mật của client đã đăng ký.

## 2. Mô hình condition, policy, profile và executor

Bốn khái niệm có vai trò khác nhau:

| Thành phần | Trách nhiệm | Ví dụ theo ý nghĩa |
|---|---|---|
| Condition | Xác định khi nào một policy áp dụng | Client thuộc nhóm công khai hoặc ngữ cảnh cập nhật phù hợp |
| Policy | Kết nối điều kiện với các profile và trạng thái bật/tắt | Áp dụng hồ sơ trình duyệt cho tập client đã chọn |
| Profile | Gom một bộ executor có thể sử dụng lại | Bộ yêu cầu cho client dùng Authorization Code |
| Executor | Thực hiện kiểm tra hoặc hành động được hỗ trợ tại sự kiện tương ứng | Yêu cầu PKCE hoặc kiểm tra redirect URI |

```mermaid
flowchart LR
    E[Sự kiện đăng ký, cập nhật hoặc request được hỗ trợ] --> C[Đánh giá conditions]
    C --> P[Policy đang bật và phù hợp]
    P --> F[Profile được tham chiếu]
    F --> X[Executor hỗ trợ sự kiện đó]
    X --> R[Chấp nhận, từ chối hoặc hành động cấu hình theo executor]
```

Sơ đồ không có nghĩa mọi executor chạy ở mọi sự kiện. Có executor phục vụ đăng ký/cập nhật, executor kiểm tra request và executor có hành vi vòng đời riêng. Phải biết yêu cầu được thực thi ở đâu.

### Policy chọn đối tượng, profile mô tả yêu cầu

Tách hai phần này giúp tái sử dụng:

```text
Policy A -> chọn nhóm client trình duyệt -> Profile browser-code
Policy B -> chọn nhóm client tương tự ở phạm vi khác -> Profile browser-code
```

Nhưng việc sửa một profile dùng chung có thể ảnh hưởng tất cả policy và client tham chiếu nó. Profile là cấu hình có phạm vi tác động, không chỉ là tài liệu mẫu.

### Nhiều condition và nhiều policy

Các condition trong một policy được dùng kết hợp theo ngữ nghĩa của cơ chế, thông thường cần cùng thỏa mãn để policy đó phù hợp. Nếu loại condition hỗ trợ phủ định, phải đánh giá cả lựa chọn đó khi đọc cấu hình.

Muốn diễn đạt các tập đối tượng khác nhau có cùng yêu cầu, có thể cần nhiều policy cùng tham chiếu một profile hoặc một thiết kế condition được hỗ trợ. Không tự hiểu danh sách condition như một biểu thức OR tùy ý.

Nhiều policy có thể cùng áp dụng cho một client/request. Không coi chúng là chuỗi luật tường lửa mà “luật cụ thể hơn thắng” hoặc “luật cuối cho phép là đủ”. Các yêu cầu có thể chồng lên nhau; xung đột phải được giải quyết trong thiết kế và kiểm chứng.

## 3. Xác định sự kiện thực thi trước khi viết yêu cầu

Một yêu cầu có thể cần nhiều điểm kiểm soát:

| Yêu cầu | Khi đăng ký/cập nhật | Khi có request |
|---|---|---|
| Chỉ cho phép redirect URI theo quy tắc | Kiểm tra cấu hình lưu vào client | Có thể cần kiểm tra sử dụng trong luồng theo cơ chế hỗ trợ |
| Yêu cầu PKCE S256 | Có thể đặt/ràng buộc cấu hình | Kiểm tra authorization/token flow tương ứng |
| Yêu cầu phương thức xác thực client | Kiểm tra phương thức đã chọn | Xác minh bằng chứng của request |
| Thuật toán chữ ký cho phép | Kiểm tra thuật toán cấu hình | Kiểm tra dữ liệu ký thực tế theo executor/luồng |
| Vòng đời client secret | Kiểm soát các thao tác liên quan đến credential | Hành vi sử dụng/hết hạn theo cơ chế đã cấu hình |

Bảng là cách phân tích yêu cầu, không khẳng định một executor duy nhất luôn xử lý cả hai cột.

Đối với mỗi executor, cần xác nhận:

```text
nó hỗ trợ sự kiện nào?
nó kiểm tra, tự đặt giá trị hay từ chối?
những đường đăng ký/cập nhật nào phát sinh sự kiện đó?
đối tượng đã tồn tại chịu ảnh hưởng khi nào?
lỗi trả về và bằng chứng vận hành là gì?
```

Nếu chưa trả lời được, câu “đã bật policy” còn quá mơ hồ để dùng làm bằng chứng kiểm soát.

## 4. Phân loại client trước khi áp dụng profile

Một yêu cầu chung cho mọi client dễ làm hỏng các luồng hợp lệ. Cần phân loại theo mô hình bảo mật, không chỉ theo tên đội sở hữu.

| Nhóm client | Đặc tính | Yêu cầu điển hình cần đánh giá |
|---|---|---|
| SPA/public client | Không giữ được secret tĩnh an toàn | Authorization Code, PKCE phù hợp, callback/origin chặt chẽ |
| Backend đăng nhập người dùng | Có khả năng giữ credential máy chủ | Client authentication, redirect URI, bảo vệ luồng code |
| Worker máy–máy | Không có người dùng trình duyệt trong luồng chính | Phương thức xác thực máy, grant, role và scope tối thiểu |
| Client có hồ sơ bảo mật nghiêm ngặt | Có tập yêu cầu bắt buộc riêng | Thuật toán, signed request, ràng buộc token hoặc yêu cầu khác của hồ sơ |
| Client SAML | Dùng cấu trúc và luồng khác OIDC | Entity ID, endpoint, chữ ký và assertion theo giao thức |

Không áp yêu cầu PKCE của OIDC cho một client SAML. Không yêu cầu SPA giữ client secret. Cũng không suy ra mọi confidential client đều là máy–máy: một backend đăng nhập người dùng và một worker có nhu cầu khác nhau.

Một baseline chung có thể tồn tại, nhưng cần dùng những yêu cầu thật sự có nghĩa với toàn bộ tập được chọn. Các profile bổ sung áp dụng cho nhóm đặc thù.

## 5. Conditions cũng là một ranh giới bảo mật

Condition sai có thể làm policy không bao giờ áp dụng hoặc áp dụng quá rộng. Đây là lỗi nghiêm trọng tương đương chọn sai executor.

Ví dụ một policy yêu cầu private_key_jwt chỉ khi client tự khai báo thuộc nhóm “nhạy cảm”. Nếu người đăng ký được bỏ nhãn đó mà vẫn xin cùng quyền API, họ có thể đi vòng yêu cầu.

Phân loại cần dựa trên dữ liệu và quy trình được quản trị:

- Ai được thay đổi thuộc tính hoặc cấu hình dùng để chọn policy?
- Có baseline nào vẫn áp dụng khi client chưa được phân loại?
- Nếu client đổi loại hoặc bỏ một scope, nó có thoát khỏi yêu cầu dù vẫn giữ quyền không?
- Quản trị viên có quyền rộng có thể tạo cấu hình ngoài đường được kiểm tra không?
- Các condition dựa trên người cập nhật có áp dụng đúng ở request đăng nhập về sau không?

Một condition chỉ có ý nghĩa trong ngữ cảnh đăng ký/cập nhật có thể không có cùng dữ liệu khi xử lý token request. Không tái sử dụng nó cho mọi sự kiện mà chưa kiểm chứng.

Điều kiện theo client scope cũng phải được đánh giá cẩn thận. Việc gắn hoặc bỏ một scope có thể thay đổi tập policy được chọn; scope không nên trở thành nút tự tắt yêu cầu bảo mật ngoài quyền cho phép.

## 6. Ví dụ thiết kế các hồ sơ của tổ chức

Bảng sau là đặc tả thiết kế, không phải danh sách executor ID hay cấu hình có thể import trực tiếp.

| Profile nội bộ | Đối tượng | Các yêu cầu cần triển khai bằng cơ chế hỗ trợ |
|---|---|---|
| `org-browser-code` | Client trình duyệt dùng code flow | PKCE S256 theo hồ sơ, redirect URI được kiểm soát, không dùng luồng ngoài chính sách |
| `org-server-confidential` | Backend có credential | Phương thức client authentication được phê duyệt, thuật toán phù hợp khi có chữ ký |
| `org-machine-sensitive` | Worker truy cập nghiệp vụ nhạy cảm | Phương thức xác thực máy theo hồ sơ, hạn chế grant, ràng buộc token nếu bắt buộc |

Một số yêu cầu có executor tích hợp phù hợp; một số phải thực hiện ở cấu hình khác, API, hạ tầng hoặc quy trình cấp quyền. Không đặt một câu trong profile rồi coi nó đã được server thực thi.

Ví dụ yêu cầu “worker chỉ được đọc hóa đơn tenant A” cần role/scope cùng kiểm tra tenant tại API. Client Policies không tự biến câu đó thành quy tắc lọc dữ liệu.

### Bảng truy vết yêu cầu đến kiểm soát

| Yêu cầu | Nơi thực hiện | Bằng chứng |
|---|---|---|
| Client trình duyệt gửi PKCE đúng | Executor/cấu hình luồng phù hợp | Request thiếu hoặc sai bị từ chối |
| Worker dùng phương thức xác thực đã duyệt | Authenticator và executor hỗ trợ | Method khác không được chấp nhận |
| Không có quyền xuất hóa đơn | Role assignment và role scope mapping | Token/API không cho xuất |
| Không truy cập tenant khác | Policy dữ liệu tại API | Request đúng role nhưng sai tenant bị từ chối |
| Rotation credential | Cơ chế credential và vận hành consumer | Bản mới hoạt động, bản cũ bị loại đúng hạn |

Cách này ngăn việc giao cho Client Policies những trách nhiệm nằm ngoài khả năng của nó.

## 7. Cấu hình profile và policy trên Keycloak

Tên mục và tập executor phụ thuộc phiên bản. Khu vực Client Policies/Client Profiles thường nằm trong phần quản trị realm tương ứng.

### Bước 1: Kiểm kê khả năng triển khai

Xác định phiên bản Keycloak, các executor/condition sẵn có và cơ chế quản lý cấu hình. Nếu có built-in profile theo một hồ sơ tiêu chuẩn, đọc cấu hình thực tế của profile đó trong môi trường trước khi sử dụng.

Built-in profile có thể là cấu hình dùng chung hoặc có giới hạn chỉnh sửa theo phiên bản. Nếu cần tùy biến, sử dụng cách tạo profile của realm được hỗ trợ thay vì giả định sửa trực tiếp bản tích hợp là phương án ổn định.

### Bước 2: Tạo profile có mục đích rõ ràng

Đặt tên theo trách nhiệm, mô tả phạm vi và chủ sở hữu. Thêm từng executor cần thiết, thiết lập tham số theo hồ sơ đã thống nhất.

Với mỗi executor, ghi rõ một trường hợp được chấp nhận và một trường hợp bị từ chối. Nếu executor có thể tự đặt cấu hình, xác định kết quả sau ghi thay vì chỉ dự đoán rằng request sẽ bị chặn.

### Bước 3: Tạo policy và chọn condition

Tạo policy, chọn condition nhận diện đúng tập client/ngữ cảnh và tham chiếu profile. Kiểm tra trạng thái bật/tắt của policy.

Không chỉ thử client nằm trong tập mục tiêu. Phải thử client gần giống nhưng không thuộc tập đó, client chưa phân loại và client thay đổi phân loại.

### Bước 4: Kiểm tra policy chồng lấn

Liệt kê mọi policy có thể áp dụng cho cùng đối tượng. Kiểm tra có executor đưa ra yêu cầu khác nhau về method, thuật toán hoặc giá trị cấu hình không.

Không để tên profile “baseline” che giấu một yêu cầu mạnh hơn hoặc mâu thuẫn với profile đặc thù. Mỗi yêu cầu cần có ngữ nghĩa rõ ràng khi kết hợp.

### Bước 5: Thử các đường quản trị đang sử dụng

Kiểm tra Admin Console, Admin REST API, dynamic client registration và các đường import/triển khai thực tế trong phạm vi hệ thống. Không giả định một kết quả trên Console chứng minh mọi đường thay đổi cấu hình đều qua cùng hook.

Nếu một đường nhập cấu hình không phát sinh điểm kiểm tra tương ứng, cần bổ sung kiểm tra ở pipeline hoặc bước kiểm kê sau triển khai. Không dùng sự thiếu kiểm tra ở một đường như một cách lách policy cho vận hành thường ngày.

## 8. Quản lý cấu hình bằng API và mã nguồn

Có thể đọc cấu hình qua các tài nguyên quản trị tương ứng, chẳng hạn:

```http
GET /admin/realms/{realm}/client-policies/profiles
Authorization: Bearer <admin-access-token>
```

```http
GET /admin/realms/{realm}/client-policies/policies
Authorization: Bearer <admin-access-token>
```

Kiểm tra hợp đồng endpoint và schema của phiên bản triển khai trước khi tự động hóa cập nhật. Không tự bịa executor ID, tên tham số hoặc payload từ một bảng thiết kế nghiệp vụ.

Một quy trình quản trị cấu hình nên:

1. Đọc trạng thái hiện tại và xác định phần do pipeline sở hữu.
2. So sánh với cấu hình mong muốn đã được duyệt.
3. Kiểm tra profile được tham chiếu thực sự tồn tại.
4. Cập nhật theo cách API hỗ trợ và thứ tự phụ thuộc phù hợp.
5. Đọc lại để xác minh trạng thái sau ghi.
6. Chạy các request kiểm chứng có ý nghĩa.

Không gửi một danh sách chỉ chứa policy mới rồi mặc định API sẽ giữ toàn bộ policy khác. Cần hiểu cập nhật đang thay thế tập cấu hình hay cập nhật một phần.

Có thể lưu cấu hình policy/profile trong kho mã nguồn nếu đã loại bỏ thông tin nhạy cảm và áp dụng quy trình review. Thay đổi policy là thay đổi hành vi bảo mật của realm nên cần diff đủ rõ cho người xem đánh giá phạm vi ảnh hưởng.

Không để pipeline tự ghi đè những thay đổi ngoài phạm vi quản lý mà không phát hiện drift. Nếu cho phép thay đổi khẩn cấp tại Console, cần quy trình đưa thay đổi đó trở lại nguồn cấu hình chính thức.

## 9. Áp dụng cho client đã tồn tại

Đây là nơi dễ đánh giá quá mức tác dụng của policy.

Bật policy không mặc nhiên:

- Quét và sửa mọi client hiện có.
- Tự thay credential tại các ứng dụng.
- Đổi payload token đã phát hành.
- Chấm dứt mọi phiên không đáp ứng hồ sơ mới.
- Cập nhật thư viện của bên tích hợp.

Tác động phụ thuộc sự kiện mà executor xử lý. Một yêu cầu tại thời điểm cập nhật có thể chỉ xuất hiện khi client được sửa. Một yêu cầu tại authorization hoặc token request có thể khiến client cũ bị từ chối ở lần sử dụng tiếp theo.

Vì vậy cần tách:

```text
Kiểm kê: client hiện tại có đáp ứng không?
Ngăn thay đổi sai: thao tác mới có bị kiểm soát không?
Thực thi request: request không đáp ứng có bị từ chối không?
Khắc phục: client và consumer được sửa bằng quy trình nào?
```

Một client cũ có thể vẫn đăng nhập được hôm nay nhưng không cập nhật được ngày mai vì cấu hình cũ vi phạm yêu cầu kiểm tra khi ghi. Cần thử cả cập nhật một field không liên quan để hiểu toàn bộ hành vi kiểm tra, thay vì chỉ thử tạo client mới.

## 10. Triển khai tăng cường bảo mật có kiểm soát

### Giai đoạn 1: Kiểm kê và phân loại

Lập danh sách client, chủ sở hữu, loại luồng, phương thức xác thực, thư viện, callback và mức độ nhạy cảm. Xác định client nội bộ phục vụ quản trị để tránh một policy bao quát làm mất đường vận hành.

Không coi các client không có chủ sở hữu là ngoại lệ vĩnh viễn. Chúng cần được xác định trách nhiệm hoặc xử lý theo vòng đời ứng dụng.

### Giai đoạn 2: Thử trong môi trường tương đương

Dùng cấu hình và thư viện đại diện. Kiểm tra hành vi đúng và sai của từng nhóm. Nếu dùng cụm, kiểm tra hành vi qua những node/đường định tuyến thực tế.

Công cụ đánh giá hoặc so sánh cấu hình có thể giúp chuẩn bị, nhưng không giả định có một chế độ monitor-only thống nhất cho mọi executor. Nếu executor từ chối request khi được bật, cần coi đó là tác động thật.

### Giai đoạn 3: Chuẩn bị consumer

Cập nhật thư viện, PKCE, phương thức xác thực hoặc credential ở ứng dụng trước khi yêu cầu bắt buộc làm gián đoạn luồng cũ. Với khóa/chứng thư, chuẩn bị nguồn public key, trust và rotation theo hồ sơ.

### Giai đoạn 4: Áp dụng theo tập nhỏ

Chọn condition đủ hẹp và đáng tin để triển khai trước. Theo dõi lỗi, xác nhận những client ngoài tập không bị ảnh hưởng và giữ kế hoạch hoàn tác cụ thể.

Nếu có nhiều policy chồng lấn, kiểm tra tập thực sự được áp dụng thay vì chỉ nhìn policy mới.

### Giai đoạn 5: Mở rộng và kết thúc ngoại lệ

Mở rộng khi các điều kiện đã được chứng minh. Ngoại lệ cần có lý do, chủ sở hữu, phạm vi, thời hạn và kế hoạch khắc phục.

Không tạo một nhóm ngoại lệ mà người đăng ký tự thêm mình vào. Đường thoát policy phải được bảo vệ ít nhất tương xứng với yêu cầu mà nó cho phép bỏ qua.

## 11. Rotation và ràng buộc token vẫn cần vận hành bên ngoài

### Secret rotation

Nếu dùng executor liên quan vòng đời client secret, cần hiểu trigger, mốc thời gian, cách sinh/tái tạo và việc chấp nhận secret cũ theo cấu hình thực tế.

Policy không tự cập nhật secret tại mọi replica, worker hoặc kho bí mật của ứng dụng. Có thể xuất hiện tình trạng Keycloak đã chuyển credential nhưng consumer chưa nạp lại cấu hình.

Bằng chứng cần bao gồm cả server và consumer, không chỉ trạng thái profile.

### Private key và chứng thư

Một yêu cầu về signed JWT hoặc X.509 phải đi cùng quản lý private key, public key/JWKS, trust store, cache và hết hạn. Chọn phương thức mạnh nhưng không vận hành được rotation có thể gây gián đoạn hoặc tạo ngoại lệ bảo mật kéo dài.

### Token có ràng buộc bên gửi

Nếu hồ sơ yêu cầu token ràng buộc chứng thư hoặc cơ chế tương ứng, việc phát hành đúng chỉ là một phần. API/gateway nhận token phải thực thi ràng buộc với bằng chứng thực tế.

Không xem một executor yêu cầu client authentication mạnh là bằng chứng mọi access token đã trở thành sender-constrained. Hai mục tiêu này cần được kiểm tra riêng.

## 12. Theo dõi lỗi và điều tra nguyên nhân

Khi một request bắt đầu thất bại sau thay đổi policy, cần phân biệt:

```text
condition đã chọn sai đối tượng?
profile tham chiếu sai hoặc thiếu?
executor không hỗ trợ sự kiện kỳ vọng?
request thật đang vi phạm yêu cầu?
consumer chưa được cập nhật?
policy khác cũng đang áp dụng?
```

Các dữ liệu hữu ích gồm realm, Client ID, thời điểm, loại thao tác, request correlation, phiên bản cấu hình và lỗi liên quan. Khả năng quan sát chi tiết policy/executor phụ thuộc log và cơ chế phiên bản; không mặc định mọi quyết định đều có sẵn dưới một event schema thống nhất.

Cấu hình user/admin events và log phù hợp với nhu cầu điều tra, đồng thời kiểm tra dữ liệu thực sự được phát hành. Giữ bằng chứng thay đổi profile/policy và bản cấu hình trước–sau để nối lỗi với nguyên nhân.

Không ghi client secret, private key, client assertion, authorization code hoặc token đầy đủ vào log để “xem vì sao policy từ chối”. Các giá trị đó vẫn là bằng chứng nhạy cảm.

### Khi cần hoàn tác

Hoàn tác phải xác định rõ policy/profile và tập đối tượng cần khôi phục. Không tắt toàn bộ kiểm soát của realm chỉ vì một client chưa được chuẩn bị.

Sau hoàn tác, kiểm tra cả đường đăng nhập mới, refresh và máy–máy đang dùng. Nếu executor đã làm thay đổi cấu hình hoặc credential, chỉ tắt policy có thể không hoàn nguyên tác động trước đó. Phải có kế hoạch khôi phục tương ứng với hành vi của executor.

## 13. Những giới hạn cần ghi vào thiết kế

| Giới hạn | Hệ quả thực tế |
|---|---|
| Executor chỉ xử lý những sự kiện được hỗ trợ | Không suy ra mọi đường nhập/cập nhật đều được kiểm tra giống nhau |
| Điều kiện có thể dựa vào dữ liệu bị thay đổi | Phải bảo vệ nguồn phân loại và có baseline phù hợp |
| Profile được dùng lại | Một thay đổi có thể tác động nhiều client |
| Client hiện hữu không tự được khắc phục toàn bộ | Cần kiểm kê và kế hoạch migration |
| Token/phiên cũ vẫn có vòng đời riêng | Cần xử lý thu hồi theo cơ chế thực tế |
| Hồ sơ bảo mật gồm nhiều lớp | Client Policies không thay API authorization và hạ tầng |
| Tính năng thay đổi theo phiên bản | Cần kiểm chứng khi nâng cấp Keycloak |

Với realm nhiều tenant, điều kiện và quyền sửa policy cũng cần được coi là tài nguyên quản trị nhạy cảm. Một người sửa profile dùng chung có thể làm thay đổi yêu cầu cho nhiều tenant, dù không trực tiếp sửa từng client.

## 14. Tình huống áp dụng

Một doanh nghiệp có 80 client OIDC. Phần lớn dùng code flow nhưng một số SPA chưa gửi PKCE theo yêu cầu. Đội nền tảng muốn áp dụng hồ sơ trình duyệt nhất quán.

Một cách triển khai thiếu chuẩn bị là tạo profile yêu cầu PKCE, gắn vào policy bao phủ mọi client rồi bật ngay. Kết quả có thể là một số ứng dụng ngừng đăng nhập, worker bị đưa vào phạm vi không phù hợp và đội vận hành không biết policy nào gây lỗi.

Thiết kế phù hợp hơn cần:

1. Phân loại SPA, backend đăng nhập và máy–máy bằng nguồn dữ liệu được quản trị.
2. Xác định executor và điểm kiểm tra thực sự hỗ trợ yêu cầu.
3. Cập nhật consumer, thử request đúng/sai và client cũ/cập nhật mới.
4. Áp dụng trước cho tập client đã chuẩn bị.
5. Theo dõi lỗi cùng phiên bản cấu hình và giới hạn ngoại lệ có thời hạn.
6. Mở rộng sau khi chứng minh những client còn lại đáp ứng.

Yêu cầu PKCE được chứng minh bằng việc request thiếu hoặc không đáp ứng bị từ chối theo hồ sơ và request đúng tiếp tục hoạt động. Việc tên profile xuất hiện trên Console chỉ là bằng chứng cấu hình, chưa phải bằng chứng hành vi.

## 15. Ma trận kiểm chứng

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Client thuộc tập mục tiêu và đáp ứng yêu cầu | Luồng hợp lệ hoạt động |
| Client mục tiêu gửi request vi phạm | Bị từ chối tại điểm kiểm tra đã xác định |
| Client ngoài tập nhưng gần giống tên/cấu hình | Không bị chọn ngoài dự kiến |
| Client bỏ nhãn hoặc scope dùng để phân loại | Không đi vòng yêu cầu nhạy cảm ngoài quyền cho phép |
| Hai policy cùng áp dụng | Yêu cầu kết hợp có nghĩa, không dựa vào “luật cuối thắng” |
| Tạo và cập nhật qua Console/API | Hành vi được kiểm tra theo từng đường thực tế |
| Dynamic registration/import đang sử dụng | Biết điểm kiểm tra có chạy hay cần kiểm soát bổ sung |
| Client cũ chưa sửa | Biết khi nào bắt đầu chịu tác động và cách khắc phục |
| Cập nhật field không liên quan | Không bất ngờ vì toàn cấu hình cũ bị kiểm tra lại |
| Profile dùng chung được sửa | Tập client ảnh hưởng được xác định |
| Consumer chưa nạp credential mới | Phát hiện và xử lý được trong kế hoạch rotation |
| Token đã phát hành trước thay đổi | Hiệu lực được đánh giá riêng |
| Hoàn tác policy | Khôi phục hành vi mong muốn, tính cả tác động đã ghi trước đó |
| Nâng cấp Keycloak | Bộ kiểm chứng hành vi xác nhận hồ sơ vẫn đúng |

Client Policies giúp chuyển những yêu cầu lặp lại thành cơ chế thực thi nhất quán. Thiết kế đạt yêu cầu khi biết rõ đối tượng được chọn, sự kiện được kiểm tra, executor thực hiện điều gì và những lớp kiểm soát nào vẫn phải được triển khai bên ngoài.