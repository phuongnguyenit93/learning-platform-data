# SSO session khác với phiên của từng client

Trong Keycloak, một người dùng có thể đăng nhập một lần rồi mở nhiều ứng dụng mà không nhập lại mật khẩu. Trải nghiệm đó dựa trên SSO session, nhưng mỗi client tham gia vẫn có trạng thái riêng. Ngoài ra, từng ứng dụng còn có thể tạo cookie và phiên riêng ngoài Keycloak.

Nếu gộp mọi trạng thái này thành một khái niệm `phiên đăng nhập`, hệ thống dễ gặp các vấn đề như đăng xuất một ứng dụng nhưng mở lại vẫn vào được, một client hết thời gian chờ trong khi client khác tiếp tục hoạt động, hoặc API vẫn chấp nhận token sau khi phiên SSO đã kết thúc.

Bài học thuộc chương **Token và phiên**, phân biệt SSO session, client session trong Keycloak và phiên ứng dụng, cùng tác động tới timeout, logout và vận hành nhiều thiết bị. Nội dung áp dụng cho nhiều nền tảng ứng dụng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Ba lớp trạng thái cần tách riêng

| Lớp | Nơi quản lý | Trách nhiệm |
|---|---|---|
| SSO user session | Keycloak | Đại diện ngữ cảnh đăng nhập của người dùng trong realm |
| Client session trong Keycloak | Keycloak | Gắn một client với ngữ cảnh user session và trạng thái giao thức liên quan |
| Phiên riêng của ứng dụng | Ứng dụng hoặc hạ tầng của ứng dụng | Quản lý trải nghiệm đã đăng nhập và trạng thái riêng của ứng dụng |

Một quan hệ khái quát:

```text
SSO user session của An
├── Client session: learning-web
│   └── Phiên/cookie riêng của learning-web theo kiến trúc
└── Client session: report-web
    └── Phiên/cookie riêng của report-web theo kiến trúc
```

Nhánh phiên ứng dụng không phải một bản ghi con được Keycloak tự quản lý trong mọi triển khai. Nó có thể nằm trong cơ sở dữ liệu, cache, cookie hoặc bộ nhớ của chính ứng dụng.

## 2. SSO user session là gì?

SSO user session là trạng thái giúp Keycloak ghi nhận người dùng đã xác thực trong ngữ cảnh một phiên của realm. Khi một client khác gửi yêu cầu đăng nhập, Keycloak có thể sử dụng phiên đang phù hợp để hoàn tất mà không yêu cầu nhập lại cùng thông tin xác thực.

Điều này còn phụ thuộc các điều kiện như:

- Phiên vẫn còn hợp lệ.
- Yêu cầu của client không đòi xác thực lại hoặc mức xác thực khác.
- Chính sách, consent và required action được đáp ứng.
- Trình duyệt có thể gửi trạng thái/cookie phù hợp với luồng.

SSO không có nghĩa mọi yêu cầu luôn bỏ qua MFA hoặc không bao giờ có tương tác tiếp theo.

### 2.1. Một tài khoản có thể có nhiều SSO session

Ví dụ An đăng nhập trên laptop và điện thoại. Hai môi trường có thể tạo hai user session độc lập:

```text
Tài khoản An
├── SSO session trên trình duyệt laptop
│   ├── learning-web
│   └── report-web
└── SSO session trên điện thoại
    └── learning-mobile theo luồng sử dụng
```

Đóng một session không tự đồng nghĩa đóng mọi session của cùng tài khoản. Phải xác định phạm vi thao tác.

Nhiều tab trong cùng hồ sơ trình duyệt thường có thể dùng chung trạng thái SSO, nhưng không nên coi tab là đơn vị phiên độc lập. Cửa sổ riêng tư, trình duyệt khác hoặc cookie policy có thể làm quan hệ này khác đi.

### 2.2. SSO session thuộc phạm vi realm

Không mặc định hai realm dùng chung một user session chỉ vì chạy trên cùng cụm Keycloak. Nếu chúng cùng liên kết tới một IdP, người dùng có thể có trải nghiệm ít phải nhập lại mật khẩu nhờ phiên upstream; đó là một lớp SSO khác.

## 3. Client session trong Keycloak là gì?

Client session ghi nhận sự tham gia của một client trong ngữ cảnh user session, cùng dữ liệu giao thức cần thiết cho hoạt động của client đó.

Ví dụ An đã đăng nhập `learning-web`, sau đó mở `report-web`:

1. `report-web` khởi tạo yêu cầu OIDC.
2. Keycloak nhận diện SSO session còn phù hợp.
3. Keycloak xử lý điều kiện của `report-web`.
4. Client này có trạng thái phiên tương ứng và nhận kết quả theo giao thức.

Hai client không cần có cùng scope, role trong token hoặc timeout. SSO tái sử dụng trạng thái xác thực, không hợp nhất mọi cấu hình ứng dụng.

### 3.1. Một client session không phải mỗi access token

Trong quá trình sử dụng, một client có thể nhận nhiều access token do refresh hoặc các lần phát hành phù hợp. Không coi mỗi token là một SSO session mới.

Cũng không mặc định mỗi tab tạo một client session độc lập có thể đóng riêng. Cần xem mô hình và trạng thái thực tế của triển khai.

### 3.2. Client session không tự là cookie ứng dụng

Keycloak có thể biết client tham gia một user session, nhưng ứng dụng vẫn có thể giữ cookie của riêng mình. Nếu ứng dụng không kiểm tra hoặc xử lý thông báo phiên phù hợp, trạng thái `đã đăng nhập` tại ứng dụng có thể tiếp tục tồn tại sau thay đổi ở IAM.

## 4. Phiên ứng dụng là lớp thứ ba

Một backend web có thể đổi code lấy token rồi tạo session nội bộ:

```text
Cookie của ứng dụng → bản ghi phiên ứng dụng → token/định danh được giữ tại backend
```

Một SPA có thể giữ trạng thái và token theo thư viện trong trình duyệt. Native app có cách lưu dữ liệu riêng. Những lớp này có thời hạn và hành vi dọn dẹp do ứng dụng quyết định.

Ví dụ cookie ở:

```text
sso.example.com   → phục vụ tương tác với Keycloak
learn.example.com → phục vụ phiên learning-web
reports.example.com → phục vụ phiên report-web
```

Không cần và không nên cho mọi ứng dụng đọc trực tiếp cookie nội bộ của Keycloak để tự xác định quyền. Tích hợp phải đi qua giao thức và cơ chế phiên được hỗ trợ.

### 4.1. SSO hoạt động không đồng nghĩa cookie được chia sẻ mọi nơi

Keycloak nhận biết phiên khi trình duyệt tương tác với Keycloak theo luồng. Ứng dụng không nhất thiết nhận hoặc đọc cookie SSO đó.

Các hạn chế cookie của trình duyệt, nhất là trong ngữ cảnh nhúng hoặc không tương tác, có thể ảnh hưởng việc kiểm tra phiên im lặng. Một kiểm tra im lặng thất bại không tự chứng minh mọi trạng thái đăng nhập đã bị xóa.

## 5. Authentication session và các mã giao thức là chuyện khác

Trước khi đăng nhập hoàn tất, Keycloak còn có trạng thái tạm phục vụ quá trình xác thực. Không nên nhầm trạng thái giao dịch đang đăng nhập với SSO user session đã được thiết lập.

Tương tự:

| Thành phần | Không nên đồng nhất với |
|---|---|
| Authorization code | Phiên dài hạn hoặc access token |
| State/nonce của OIDC | Mã định danh phiên dùng chung cho mọi ứng dụng |
| Access token | Bản ghi phiên SSO |
| Refresh token | Toàn bộ phiên ứng dụng |
| Cookie của ứng dụng | Cookie SSO của Keycloak |

Lỗi state tại callback thường thuộc quản lý giao dịch của client, không phải bằng chứng user session đã hết hạn.

## 6. Timeout SSO và timeout client có phạm vi khác nhau

### 6.1. SSO Session Idle

Đây là giới hạn không hoạt động của user session theo cơ chế Keycloak. Hoạt động mà Keycloak ghi nhận có thể cập nhật trạng thái phiên theo luồng và cấu hình.

Người dùng liên tục đọc dữ liệu trong một ứng dụng không đồng nghĩa SSO idle luôn được gia hạn. Nếu ứng dụng không liên hệ Keycloak theo cách cập nhật phiên, Keycloak có thể không thấy hoạt động đó.

### 6.2. SSO Session Max

Đây là giới hạn thời gian tối đa của user session theo chính sách. Hoạt động đều đặn không nên được hiểu là có thể kéo dài phiên vượt mọi giới hạn tối đa.

Các thiết lập Remember Me, nếu sử dụng, có thể tạo chính sách thời hạn khác. Chúng không biến phiên thành vĩnh viễn hoặc thay thế yêu cầu bảo vệ thiết bị.

### 6.3. Client Session Idle và Client Session Max

Các giới hạn client session áp dụng cho sự tham gia của client trong Keycloak. Realm có thể có thiết lập mặc định và client có khả năng ghi đè theo phiên bản.

Client A hết idle không buộc client B hết idle cùng lúc. Tuy nhiên, các client session trực tuyến liên quan vẫn phụ thuộc user session cha còn đáp ứng điều kiện.

### 6.4. Timeout phiên ứng dụng

Ứng dụng có thể tự đặt:

```text
App session idle: 15 phút
App session max: 4 giờ
```

Đây không tự là Client Session Idle/Max trong Keycloak. Nếu thời hạn hai bên khác nhau, sản phẩm phải biết điều gì xảy ra khi một bên hết trước.

Không tự sao chép một con số vào mọi lớp rồi kết luận hành vi giống nhau. Mỗi lớp có cách ghi nhận hoạt động và kiểm tra thời gian riêng.

## 7. Ví dụ hai client dưới một user session

Giả sử chính sách minh họa:

```text
SSO idle: 30 phút
SSO max: 8 giờ

learning-web client idle: 10 phút
report-web client idle: 20 phút
```

An mở cả hai ứng dụng, sau đó chỉ tiếp tục dùng `report-web`. Nếu hoạt động của ứng dụng này cập nhật phiên phù hợp, SSO user session có thể còn hoạt động trong khi trạng thái của `learning-web` đạt giới hạn idle riêng.

Khi An quay lại `learning-web`, có hai việc cần phân biệt:

- Phiên/trạng thái cũ của client có thể không còn được tiếp tục bằng refresh như trước.
- Một authorization request mới có thể sử dụng SSO session cha còn phù hợp để thiết lập lại ngữ cảnh mà không nhập mật khẩu.

Do đó, `client hết phiên` không đồng nghĩa lần mở tiếp theo chắc chắn hiện form mật khẩu. Nếu ứng dụng cần chứng minh xác thực gần đây hoặc mức xác thực cao hơn, phải yêu cầu điều kiện đó qua thiết kế giao thức/chính sách.

Các con số là ví dụ, không phải mặc định của Keycloak. Mốc quan sát thực tế còn phụ thuộc luồng, kiểm tra thời gian và cấu hình triển khai; không suy ra cam kết chính xác từng giây chỉ từ sơ đồ khái niệm.

## 8. Access token có vòng đời riêng

Một access token đã phát là ảnh chụp được ký theo thời điểm phát hành. Kết thúc session không sửa nội dung token đang nằm trên client.

```text
14:00  Access token được phát
14:01  Phiên bị kết thúc theo một thao tác
14:02  Client gửi token cũ tới API
```

Nếu API chỉ xác minh JWT cục bộ, kết quả còn phụ thuộc thời hạn token và cơ chế thu hồi bổ sung. Không mặc định API sẽ biết ngay mọi thay đổi session ở Keycloak.

Bởi vậy cần phân biệt:

- Có thể tiếp tục lấy token mới không?
- Token cũ còn được API chấp nhận không?
- Cookie phiên ứng dụng còn cho mở giao diện không?
- SSO session cha có thể hỗ trợ một lần authorization mới không?

Bốn câu hỏi có thể cho kết quả khác nhau trong cùng thời điểm.

## 9. Đăng xuất một ứng dụng hay toàn SSO?

### 9.1. Đăng xuất cục bộ của ứng dụng

Ứng dụng dọn cookie và trạng thái của chính nó. SSO session ở Keycloak có thể vẫn tồn tại.

Khi người dùng mở lại ứng dụng, nó có thể chuyển tới Keycloak và được đăng nhập lại dựa trên SSO. Đây là hành vi phù hợp nếu sản phẩm chỉ thực hiện logout cục bộ.

Nhãn giao diện phải nói rõ mục đích. Nếu sản phẩm hứa đăng xuất toàn bộ môi trường, chỉ xóa cookie ứng dụng là chưa đủ.

### 9.2. Kết thúc trạng thái của một client trong IAM

Một tác vụ có thể nhắm tới sự tham gia của client hoặc các token liên quan theo khả năng được hỗ trợ. Cần xác nhận phạm vi chính xác của UI/API trước khi thực hiện.

Không coi một thao tác có chữ `session` là chắc chắn chỉ ảnh hưởng một client. Xóa user session cha có thể tác động tới nhiều client liên quan.

### 9.3. Kết thúc SSO user session

Thao tác ở phạm vi user session ảnh hưởng tới ngữ cảnh SSO chung. Các client có thể cần nhận và xử lý thông báo logout để kết thúc phiên riêng.

Back-channel/front-channel logout, nếu được sử dụng, phải được cấu hình và kiểm thử. Gửi thông báo không có nghĩa mọi ứng dụng đã nhận và xử lý thành công.

### 9.4. Đăng xuất mọi thiết bị

Đây thường là phạm vi rộng hơn một user session trên trình duyệt hiện tại. Phải kiểm kê các session khác của cùng tài khoản, khả năng truy cập ngoại tuyến và phiên ứng dụng liên quan theo chính sách.

Không mô tả nút đăng xuất hiện tại là `đăng xuất mọi thiết bị` nếu thực tế chỉ đóng một ngữ cảnh SSO.

## 10. Offline session không phải client session trực tuyến thông thường

Khi hệ thống cấp offline access, có thể tồn tại user/client session ngoại tuyến theo cơ chế của Keycloak. Chúng phục vụ khả năng tiếp tục hoạt động theo chính sách ngoại tuyến và cần được quản lý riêng.

Không mặc định logout phiên trực tuyến luôn thu hồi mọi offline token. Cũng không coi danh sách online session bằng không là bằng chứng không còn truy cập nền.

Cần kiểm tra riêng thời hạn, thu hồi và client nào được phép dùng offline access. Mô hình cha–con trực tuyến trong bài giúp hiểu quan hệ cơ bản nhưng không thay thế cấu hình phiên ngoại tuyến.

Với client credentials, không mặc định có một phiên SSO trình duyệt của người dùng cuối. Một số cơ chế nội bộ có thể dùng trạng thái phiên theo cấu hình, nhưng ngữ cảnh danh tính máy vẫn khác trải nghiệm SSO của con người.

## 11. Định danh người dùng, phiên và token

| Định danh | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| `sub` trong OIDC | Subject theo issuer và cấu hình | Mọi thiết bị của subject cùng một phiên |
| Session identifier khi giao thức/cấu hình phát | Liên hệ tới ngữ cảnh session tương ứng | Luôn xuất hiện hoặc có thể dùng thay mọi ID nội bộ |
| `jti` khi có | Định danh token theo cách phát hành | Đồng nhất với user session |
| Mã session trong Admin API | Định danh quản trị của session được biểu diễn | Có thể bỏ qua quyền kiểm tra hoặc phạm vi thao tác |

Các claim như `sid` hoặc trường session liên quan có thể xuất hiện tùy luồng và cấu hình. Không tự ghép một chuỗi không rõ hợp đồng để điều khiển logout.

Khi điều tra, ghi rõ loại định danh đang dùng. Đối chiếu tài khoản, client và thời điểm trước khi kết luận hai token thuộc cùng hoặc khác session.

## 12. Kiểm tra trạng thái qua giao diện và Admin API

### 12.1. Admin Console và Account Console

Giao diện quản trị có thể hiển thị session của người dùng và các client tham gia theo phiên bản. Account Console có thể cung cấp khả năng tự xem/kết thúc phiên trong phạm vi được phép.

Đọc đúng đơn vị được hiển thị: một dòng hoạt động không nhất thiết là một thiết bị vật lý độc lập. Trình duyệt, địa chỉ IP và tên thiết bị chỉ là dấu hiệu hỗ trợ nhận biết.

### 12.2. Liệt kê session của người dùng

Ví dụ hình dạng yêu cầu đọc:

```http
GET /admin/realms/{realm}/users/{user-id}/sessions HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Kết quả có thể cung cấp thông tin session và client liên quan theo representation của phiên bản. Kiểm tra đơn vị thời gian và cấu trúc field thay vì suy đoán từ tên.

### 12.3. Quan sát theo client

Có endpoint quản trị để liệt kê user session liên quan tới client, ví dụ:

```http
GET /admin/realms/{realm}/clients/{client-uuid}/user-sessions HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

`client-uuid` là mã nội bộ của client, không mặc định là Client ID hiển thị. Công cụ cần xử lý phân trang nếu API sử dụng.

Danh sách user session được lọc theo client không có nghĩa mọi thao tác tiếp theo trên session đó sẽ chỉ ảnh hưởng client này. Phải đọc đúng phạm vi của endpoint thay đổi trạng thái.

Các yêu cầu trên không kiểm kê cookie phiên riêng của ứng dụng và không tự bao phủ mọi phiên ngoại tuyến.

## 13. Vận hành trong cụm có tính sẵn sàng cao

SSO/client session là trạng thái logic của hệ thống IAM, không nên được coi là tài sản riêng của một process. Cách lưu, đồng bộ và phục hồi phụ thuộc phiên bản cùng cấu hình triển khai Keycloak.

Cần kiểm tra:

- Request qua load balancer có kết quả nhất quán không?
- Session còn hoạt động sau failover theo mục tiêu triển khai không?
- Dữ liệu phiên của chính ứng dụng có dùng được giữa các instance không?
- Thông báo logout có đến đúng endpoint ứng dụng không?
- Các node có cùng cấu hình timeout và hostname liên quan không?

Session affinity có thể là một phần topology, nhưng không tự thay thế thiết kế lưu trữ/đồng bộ trạng thái. Tương tự, Keycloak HA không bảo đảm session cục bộ của một backend chưa được thiết kế HA sẽ tự tồn tại sau khi backend đó mất.

## 14. Những hiểu nhầm cần loại bỏ

**Đăng nhập một lần nghĩa là mọi client có cùng quyền.** SSO tái sử dụng xác thực; role scope, mapper, audience và quyền tài nguyên vẫn khác nhau.

**Đóng một tab là logout.** Tab không phải ranh giới phiên tin cậy; cookie và trạng thái có thể vẫn tồn tại.

**Người dùng đang thao tác ứng dụng nên SSO idle luôn được cập nhật.** Keycloak chỉ ghi nhận hoạt động theo những tương tác và cơ chế nó thực sự xử lý.

**Client hết idle nghĩa là phải nhập mật khẩu.** SSO cha còn phù hợp có thể hỗ trợ authorization mới không cần nhập lại.

**Xóa cookie ứng dụng nghĩa là hết SSO.** Đây là hai kho trạng thái khác nhau.

**Kết thúc SSO nghĩa là mọi JWT bị sửa hoặc mất chữ ký.** Token cũ giữ nguyên; tài nguyên cần cơ chế thời hạn/thu hồi phù hợp.

**Không thấy online session nghĩa là không còn truy cập nền.** Offline access và các credential/token khác cần được kiểm tra riêng.

## 15. Ma trận kiểm thử

| Tình huống | Điều cần quan sát |
|---|---|
| Mở client A rồi B trong cùng ngữ cảnh trình duyệt | Khả năng tái sử dụng SSO và trạng thái client tương ứng |
| Chỉ logout cục bộ A | Cookie A hết, SSO/B có thể vẫn hoạt động theo thiết kế |
| Mở lại A khi SSO còn | Có thể đăng nhập lại không nhập mật khẩu nếu mọi điều kiện phù hợp |
| A hết client idle, B tiếp tục hoạt động | Trạng thái từng client và user session cha |
| SSO đạt giới hạn max | Khả năng tiếp tục cấp token/authorization theo chính sách |
| Ứng dụng hoạt động mà không gọi Keycloak | SSO idle có thể khác app idle |
| Kết thúc một user session | Các client trong session, phiên ứng dụng và token cũ được kiểm tra riêng |
| Cùng tài khoản trên trình duyệt khác | Không nhầm một session với mọi thiết bị |
| Có offline access | Kiểm tra vòng đời ngoại tuyến riêng |
| Failover node Keycloak hoặc ứng dụng | Trạng thái tồn tại và logout hoạt động theo mục tiêu HA |

## 16. Bài thực hành

Trong realm thử nghiệm, dùng hai client tương tác và hai ngữ cảnh trình duyệt:

1. Đăng nhập A, sau đó mở B để quan sát SSO.
2. Liệt kê session quản trị và các client liên quan.
3. Thực hiện logout cục bộ ở A rồi mở lại.
4. Kết thúc user session trong một ngữ cảnh thử nghiệm và quan sát B.
5. Kiểm tra trình duyệt khác của cùng tài khoản để xác định phạm vi.
6. Đặt timeout thử nghiệm khác nhau cho SSO/client/app và theo dõi hoạt động thật.
7. Thử access token đã cấp trước khi session bị kết thúc để hiểu giới hạn xác minh JWT cục bộ.
8. Nếu có offline access, kiểm tra riêng thay vì suy từ kết quả online.

Kết quả cần đạt là giải thích được trạng thái nào thuộc Keycloak, trạng thái nào thuộc ứng dụng và thao tác nào ảnh hưởng tới phạm vi nào. Khi ba lớp phiên được tách rõ, hệ thống có thể thiết kế timeout và logout đúng với điều sản phẩm hứa với người dùng.