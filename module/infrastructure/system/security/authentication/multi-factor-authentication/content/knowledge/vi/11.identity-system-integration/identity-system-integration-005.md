# Ranh giới tin cậy và ngăn truy cập trực tiếp để bỏ qua MFA

Một tổ chức đặt **MFA tại cổng đăng nhập tập trung**. Nhân viên truy cập địa chỉ chính thức, được chuyển đến hệ thống định danh (Identity Provider – IdP), hoàn thành MFA rồi mới vào ứng dụng nội bộ. Nhìn từ giao diện, mọi thứ đều được bảo vệ. Tuy nhiên, nếu ứng dụng còn một địa chỉ IP công khai, tên miền cũ hoặc API có thể gọi thẳng mà **không đi qua cổng xác thực**, kẻ tấn công có thể thử tiếp cận tài nguyên mà không gặp bước MFA đó.

Đây là vấn đề **ranh giới tin cậy và đường vòng thực thi chính sách** (*trust boundaries and MFA bypass paths*), không chỉ là vấn đề người dùng có đăng ký yếu tố thứ hai hay chưa. **Một luồng đăng nhập có MFA không đồng nghĩa toàn bộ đường truy cập vào hệ thống đều bắt buộc có MFA.**

Bài thuộc chương **Tích hợp hệ thống định danh** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là **bảo mật tổng quát**, không gắn với ngôn ngữ lập trình, framework, hãng cloud hay một nền tảng IdP cụ thể.

Sau bài, bạn có thể:

1. Vẽ ranh giới tin cậy giữa **người dùng, IdP, reverse proxy/identity-aware proxy, ứng dụng, API và dữ liệu**.
2. Giải thích cách **truy cập trực tiếp vào origin/backend**, API hoặc giao diện quản trị có thể bỏ qua điểm áp MFA.
3. Phân biệt **kiểm soát ở mạng**, **xác thực danh tính**, **kiểm chứng phiên/token** và **phân quyền tại tài nguyên**.
4. Thiết kế đường truy cập không thể tự ý bỏ qua cơ chế xác thực đã chọn, kể cả qua host cũ hoặc endpoint phụ.
5. Kiểm tra sự an toàn của **header danh tính, phiên SSO, OIDC/SAML, dịch vụ nội bộ và đường khôi phục/khẩn cấp**.
6. Xây ma trận kiểm thử chứng minh rằng **mọi đường vào nhạy cảm đều thực thi cùng yêu cầu bảo đảm**.

## 1. Cốt lõi của bài toán: MFA được cưỡng chế ở đâu?

MFA là cách kết hợp nhiều bằng chứng xác thực thuộc các nhóm phù hợp, ví dụ kiến thức, sở hữu và sinh trắc học. Nhưng để MFA thực sự có tác dụng, hệ thống phải **buộc người truy cập chứng minh đủ mức xác thực trước khi sử dụng tài nguyên**.

Giả sử có ba thành phần:

- **IdP:** xác thực người dùng, có thể yêu cầu MFA.
- **Gateway/proxy:** chặn truy cập và chuyển người dùng tới IdP khi cần.
- **Ứng dụng/backend:** cung cấp dữ liệu và thực hiện hành động nghiệp vụ.

Nếu gateway là nơi **duy nhất** kiểm tra MFA, nhưng backend chấp nhận request từ bên ngoài **không qua gateway**, đường trực tiếp đó có thể không chịu chính sách MFA.

~~~mermaid
flowchart LR
    U[Người dùng] -->|Luồng chính thức| G[Gateway kiểm MFA]
    G --> A[Ứng dụng / backend]
    G --> I[IdP / MFA]
    T[Kẻ tấn công] -.->|Đường trực tiếp chưa chặn| A
    A --> D[(Dữ liệu nhạy cảm)]
~~~

**Tuyên bố bảo mật cần chứng minh:** không có đường truy cập nào được phép tới tài nguyên nhạy cảm mà **không trải qua một cơ chế thực thi chính sách tương đương**, theo đúng loại danh tính và mức bảo đảm yêu cầu.

Điều này **không nhất thiết có nghĩa mọi packet đều phải đi qua cùng một proxy**. Một kiến trúc có thể đặt xác thực và phân quyền ngay tại ứng dụng hoặc API, miễn không tồn tại đường cho phép tiếp cận trái chính sách.

### MFA không thay thế các lớp khác

| Lớp kiểm soát | Câu hỏi |
| --- | --- |
| **Network reachability** | Client nào có thể mở kết nối tới dịch vụ? |
| **Authentication** | Chủ thể gửi yêu cầu là ai, được chứng minh bằng cách nào? |
| **MFA/assurance policy** | Danh tính đó đã xác thực đủ mạnh và đủ mới chưa? |
| **Authorization** | Danh tính được phép đọc/sửa **tài nguyên cụ thể** nào? |
| **Session/token controls** | Bằng chứng đang dùng có còn hiệu lực, đúng audience/phạm vi và chưa bị thu hồi không? |
| **Audit/monitoring** | Có thể chứng minh đường truy cập thực sự đã qua kiểm soát không? |

Một địa chỉ IP nằm trong mạng riêng chỉ trả lời một phần về **đường kết nối**, không tự chứng minh người gọi đã hoàn thành MFA.

## 2. Xác định ranh giới tin cậy bằng sơ đồ luồng thật

**Ranh giới tin cậy** là chỗ dữ liệu hoặc danh tính đi từ vùng ít tin cậy hơn sang vùng được phép thực hiện hành động quan trọng. Mỗi lần vượt ranh giới cần có **bằng chứng và kiểm tra rõ ràng**, thay vì giả định “đã nằm phía trong mạng thì an toàn”.

~~~mermaid
flowchart TD
    C[Trình duyệt / thiết bị người dùng] --> E[Điểm vào công khai: WAF / LB / proxy]
    E --> P[Policy enforcement / identity-aware proxy]
    P <-->|Chuyển hướng và xác minh| I[IdP]
    P --> R[Ứng dụng RP]
    R --> API[API nội bộ]
    API --> DB[(Kho dữ liệu)]
    SA[Workload/service identity] --> API
    ADM[Đường quản trị] --> R
~~~

Trong thực tế có thể có nhiều lớp proxy, ingress, API gateway, cân bằng tải, mạng riêng, dịch vụ định danh và kho dữ liệu. **Vẽ tất cả các đường vào thật**, không chỉ tên miền mà người dùng nhìn thấy.

### Sáu câu hỏi cho mỗi mũi tên

1. **Ai được tạo request?** Trình duyệt, ứng dụng khác, service account hay quản trị viên?
2. **Request đến từ đâu?** Internet, VPN, mạng nội bộ, workload khác, cụm quản trị?
3. **Danh tính được xác minh ở đâu?** IdP, gateway, API hay tại chính ứng dụng?
4. **Bằng chứng gì đi qua ranh giới?** Cookie, access token, mTLS identity, assertion hay header?
5. **Bên nhận kiểm tra điều gì?** Chữ ký, issuer, audience, expiry, quyền, assurance, trạng thái phiên?
6. **Có đường thay thế nào?** IP trực tiếp, DNS cũ, cổng phụ, API, job, kênh hỗ trợ, tài khoản local?

Nếu không thể trả lời, chưa đủ cơ sở để khẳng định ứng dụng được MFA bảo vệ toàn diện.

## 3. Những đường vòng dễ bị bỏ sót

| Đường vào | Cơ chế có thể xảy ra | Hậu quả |
| --- | --- | --- |
| **IP công khai của origin** | Truy cập backend không qua gateway | Bỏ qua kiểm tra MFA ở gateway |
| **Tên miền cũ / subdomain phụ** | Bản deploy cũ trỏ tới cùng ứng dụng | Đi qua ingress thiếu chính sách |
| **Cổng trực tiếp khác** | Dịch vụ có port quản trị hoặc API riêng | Truy cập chức năng chưa được bảo vệ |
| **API/GraphQL/gRPC** | Giao diện web qua SSO nhưng API chỉ kiểm mật khẩu/token yếu | Thao tác dữ liệu không cần MFA |
| **WebSocket / kết nối lâu dài** | Kiểm tra lúc mở kết nối không đầy đủ hoặc quyền thay đổi | Tiếp tục thao tác sau khi trạng thái xác thực đổi |
| **Tải/xuất tệp** | Link download, object storage URL hoặc endpoint phụ không theo policy | Đọc dữ liệu dù màn hình chính bị chặn |
| **Hệ thống cũ (legacy)** | Form đăng nhập local vẫn hoạt động | Có đường thay thế yếu hơn SSO/MFA |
| **Giao diện quản trị/bảo trì** | Dashboard, SSH, RDP, console cloud, kênh rescue | Vượt đường truy cập người dùng thông thường |
| **Tài khoản dự phòng/khôi phục** | Quy trình hỗ trợ tắt MFA hoặc đổi yếu tố không kiểm chứng | Chiếm quyền bằng đường recovery |
| **Đường nội bộ hoặc bên thứ ba** | Dịch vụ khác được phép gọi backend nhưng thiếu authorization | Lateral movement hoặc deputy confused |

Các mục trên là **kịch bản đánh giá**; không có nghĩa mọi hệ thống đều mắc lỗi đó. Mục tiêu là **kiểm tra và loại bỏ đường bypass bằng bằng chứng**, không chỉ dựa trên sơ đồ kiến trúc mong muốn.

### Hỏi đúng một câu

Thay vì chỉ hỏi **“Người dùng có thấy trang yêu cầu MFA không?”**, hãy hỏi **“Nếu ai đó không bao giờ đi qua trang ấy thì còn đường nào chạm tới tài nguyên không?”**

## 4. Origin bypass: gateway an toàn nhưng backend vẫn mở

Một triển khai thường gặp:

~~~text
Trình duyệt
    |
    v
https://app.example.test
    |
    v
Identity-aware proxy (kiểm SSO/MFA)
    |
    v
http://backend.internal:8080
~~~

Luồng này chỉ an toàn nếu backend **không thể bị gọi trái chính sách** từ đường khác hoặc backend có lớp xác minh độc lập tương đương.

### Một rủi ro cụ thể

Trong quá trình triển khai, backend còn IP công khai hoặc một ingress phụ. Tên miền chính thức đã có SSO, nhưng đường trực tiếp vẫn truy cập trang quản trị hoặc endpoint dữ liệu.

**Biện pháp ưu tiên:**

1. **Giảm bề mặt kết nối:** đặt backend trong mạng riêng, không có public listener ngoài nhu cầu được phê duyệt.
2. **Chỉ cho nguồn gọi cần thiết:** firewall, security group, network policy và ACL tới backend.
3. **Xác minh bên gọi ở lớp ứng dụng/giao thức:** mTLS, xác thực origin-to-proxy hoặc token dịch vụ đúng mục đích khi phù hợp.
4. **Không dựa duy nhất vào Host header hoặc DNS:** việc chỉ đổi tên miền không chặn truy cập trực tiếp tới IP.
5. **Không đặt trust vào một header tự khai** như username do client gửi.
6. **Kiểm thử liên tục** những đường host/IP/port phụ sau thay đổi hạ tầng.

### Chặn bằng firewall đã đủ chưa?

Firewall giúp **giảm đường tiếp cận**, nhưng chưa tự chứng minh MFA. Nếu attacker chiếm một workload có quyền tới backend hoặc một đường nội bộ không được kiểm soát, backend vẫn cần **xác thực và phân quyền dựa trên danh tính dịch vụ/người dùng** theo yêu cầu.

**Nguyên tắc:** kiểm soát mạng hạn chế **ai có thể gọi tới**, còn kiểm soát xác thực/phân quyền xác định **request có được thực hiện hành động hay không**.

## 5. Ba kiểu kiến trúc cưỡng chế MFA

Không tồn tại một kiến trúc duy nhất phù hợp mọi hệ thống. Cần xác định **điểm thực thi chính sách (Policy Enforcement Point – PEP)** và **bên ra quyết định (Policy Decision Point – PDP)**.

| Kiến trúc | Điểm cưỡng chế chính | Điểm mạnh | Điều kiện an toàn cần chứng minh |
| --- | --- | --- | --- |
| **Ứng dụng tự tích hợp SSO/MFA** | Chính ứng dụng/RP | Kiểm được từng endpoint và hành động | Không có local auth/fallback yếu; token/session đúng mức bảo đảm |
| **Identity-aware proxy trước ứng dụng** | Gateway/proxy | Bao bọc ứng dụng cũ, tập trung chính sách truy cập | Backend chỉ nhận request từ proxy tin cậy; danh tính truyền xuống không thể giả |
| **API gateway + xác thực tại service** | Gateway và từng API | Phù hợp hệ thống nhiều dịch vụ | Mọi API kiểm identity/audience/scope/assurance; đường nội bộ không bỏ authorization |

**Không lẫn PEP với IdP.** IdP xác thực và có thể cung cấp kết quả MFA, nhưng **chính nơi có quyền cho phép hoặc từ chối request tới tài nguyên** phải thực thi chính sách dựa trên bằng chứng đáng tin.

### Defense in depth

Một thiết kế tốt có thể dùng:

- Gateway để chặn request không có xác thực phù hợp.
- Ứng dụng để kiểm phiên, trạng thái MFA hoặc claims do IdP xác nhận.
- API để kiểm access token và quyền tài nguyên.
- Mạng riêng/mTLS để xác minh dịch vụ gọi vào backend.
- Giám sát để phát hiện request đi ngoài đường chính thức.

Các lớp bổ sung nhau. **Không nên giả định vì gateway đã kiểm MFA thì mọi backend có thể tin mọi yêu cầu nội bộ.**

## 6. Header danh tính: không để client tự xưng đã đăng nhập

Một số hệ thống proxy chuyển danh tính xuống backend qua HTTP header như:

~~~http
X-Authenticated-User: user@example.test
X-Authenticated-Groups: operators
~~~

Đây chỉ là ví dụ tên header, **không phải chuẩn chứng minh danh tính**. Nếu backend tin hai header này từ **bất kỳ request nào**, client có thể tự khai danh tính/nhóm mà không qua IdP.

### Mẫu sai

~~~text
Backend:
  nếu header X-Authenticated-User tồn tại
      coi là người dùng đã được SSO xác thực
~~~

Mẫu này không có bằng chứng rằng **proxy đã xác thực người dùng và đặt header**.

### Cần những bảo vệ nào?

- Backend **chỉ chấp nhận kết nối** từ proxy/gateway đã được xác thực hoặc ranh giới mạng đã kiểm soát.
- Proxy **xóa/ghi đè toàn bộ header danh tính** do client gửi trước khi thêm giá trị tin cậy.
- Nếu có nhiều proxy hop, xác định rõ **hop cuối cùng được tin** và nơi header được tạo.
- Xác thực kênh proxy → backend, ví dụ **mTLS** hoặc cơ chế bảo đảm tương đương phù hợp.
- Cân nhắc **signed identity assertion/token** với audience, issuer, expiry và cơ chế xác minh tại backend khi kiến trúc yêu cầu.
- Không tin các header như **X-Forwarded-For, X-Forwarded-User, X-Original-URL** làm bằng chứng MFA chỉ vì chúng có tên quen thuộc.
- Phân quyền tại backend dựa trên **thông tin đã được xác minh**, không phải một chuỗi nhóm do client tự đặt.

**mTLS xác minh bên gọi là proxy/dịch vụ**; nó không tự chứng minh người dùng cuối đã hoàn tất MFA. Backend còn phải có **bằng chứng danh tính người dùng và mức xác thực** được truyền qua một kênh tin cậy.

### Tránh confused deputy

Một service có đặc quyền có thể gọi backend thay người dùng. Nếu backend chỉ thấy **service identity** rồi cấp mọi quyền, service có thể vô tình trở thành bên thực thi yêu cầu trái phép.

Cần xác định **service được phép làm gì**, có đang **đại diện cho người dùng nào**, quyền ủy quyền nào được kiểm tra và có cần step-up/MFA ở bước hành động không.

## 7. Xác minh kết quả từ IdP trước khi cấp phiên ứng dụng

Khi người dùng đăng nhập qua IdP, ứng dụng **không thể chỉ tin rằng trình duyệt đã quay lại từ trang SSO**. RP/SP phải kiểm chứng thông điệp hoặc token theo giao thức.

### Với OpenID Connect (OIDC)

Những kiểm tra tiêu biểu gồm:

- **issuer** có đúng IdP được tin không?
- **audience/client ID** có dành cho ứng dụng này không?
- Chữ ký và **thuật toán** có hợp lệ theo cấu hình không?
- **exp, nbf, iat** và thời hạn có phù hợp không?
- **nonce, state, PKCE và authorization code binding** được xử lý đúng theo luồng tương ứng không?
- Chủ thể **sub** có được liên kết đúng với tài khoản ứng dụng không?
- Nếu chính sách yêu cầu MFA/step-up, bằng chứng **acr/amr/auth_time** có đáp ứng hợp đồng bảo đảm và độ mới không?

**OIDC ID token không phải access token tùy ý dùng để gọi API.** API cần xác minh loại token, audience, scope và các điều kiện riêng.

### Với SAML

SP cần kiểm chữ ký, issuer, audience, recipient/destination, thời gian, điều kiện assertion, correlation như **InResponseTo** khi áp dụng, và **AuthnContext** nếu dùng để đánh giá mức bảo đảm.

**Một assertion đã ký không tự đủ** nếu nó được cấp cho ứng dụng khác, hết hạn, sai yêu cầu hoặc không có mức xác thực ứng dụng cần.

### Sau khi xác thực IdP thành công

Ứng dụng phải **tự tạo/luân chuyển phiên của mình** và gắn danh tính, mức bảo đảm, thời điểm xác thực, quyền và thời hạn theo chính sách. Phiên IdP và phiên RP là **hai ranh giới riêng**; việc IdP đã dùng MFA không tự cập nhật mọi cookie hoặc token của ứng dụng.

## 8. Không suy luận “đã MFA” từ claim mơ hồ

Không phải IdP nào cũng dùng cùng một chuỗi biểu diễn MFA. Các khái niệm cần nắm:

| Claim/thông tin | Ý nghĩa thường gặp | Sai lầm cần tránh |
| --- | --- | --- |
| **acr** | Ngữ cảnh hoặc mức xác thực do IdP công bố | Tự coi mọi giá trị acr là mức bảo đảm cao |
| **amr** | Các phương thức xác thực được dùng, khi IdP cung cấp | Coi một chuỗi **mfa** bất kỳ là chứng nhận phishing-resistant |
| **auth_time** | Thời điểm người dùng được xác thực theo IdP | Chỉ kiểm token mới phát, không kiểm độ mới xác thực |
| **exp** | Hạn token | Đồng nhất hạn token với thời gian MFA còn đủ mới |
| **aud** | Bên nhận token được phép | Nhận token của ứng dụng khác |
| **scope/roles** | Phạm vi/đặc quyền theo giao thức và chính sách | Coi có quyền là có MFA hoặc ngược lại |

Một ứng dụng cần có **hợp đồng rõ với IdP** về giá trị nào biểu thị đúng chính sách, chẳng hạn xác thực đa yếu tố phù hợp hoặc **phishing-resistant MFA**. Nếu không hiểu phương thức thật và thời điểm, một token hợp lệ có thể **không đạt yêu cầu bảo mật của tài nguyên**.

### Step-up đối với API nhạy cảm

Một phiên đăng nhập có thể đủ cho việc xem hồ sơ nhưng không đủ cho **đổi MFA, thêm khóa, cấp quyền quản trị hoặc xuất dữ liệu lớn**. Khi đó RP/API phải yêu cầu một mức bảo đảm **mạnh hơn hoặc mới hơn** và **kiểm kết quả phía server**.

Không được coi việc user interface có nút “Xác minh thêm” là bảo đảm API đã cưỡng chế step-up.

## 9. API trực tiếp: giao diện có MFA không bảo đảm API có MFA

Một ứng dụng web có thể gọi các API:

~~~text
GET  /api/profile
POST /api/change-recovery-email
POST /api/create-admin-token
POST /api/export-data
~~~

Nếu giao diện chỉ hiển thị nút sau khi MFA, nhưng API tin rằng **ai gọi được endpoint thì đã qua giao diện**, người gửi request trực tiếp có thể bypass lớp kiểm soát phía client.

**Nguyên tắc:** endpoint thực hiện hành động phải kiểm **authentication + authorization + mức bảo đảm cần thiết**, không chỉ dựa vào trạng thái màn hình.

### Với những giao thức/API khác

- **REST/GraphQL:** mọi resolver/action nhạy cảm cần chính sách bảo vệ; GraphQL có thể gom nhiều thao tác trong một request.
- **gRPC:** xác minh metadata/credentials và authorization cho đúng method; không tin mạng nội bộ tự động.
- **WebSocket:** kiểm tại handshake và bảo vệ **mỗi loại message/action** theo phiên, quyền và thời hạn; trạng thái thu hồi phải có hiệu lực.
- **Object storage/download:** signed URL hoặc temporary credential cần scope, TTL và điều kiện phát hành thích hợp; không cho API web yêu cầu MFA nhưng đường object lại công khai.
- **Background jobs/webhooks:** dùng **workload identity** và authorization phù hợp; không áp dụng MFA người dùng một cách máy móc cho machine-to-machine.
- **Mobile/desktop clients:** không giả định chúng đi qua đúng trang SSO web; bảo vệ các token, redirect và luồng OAuth/OIDC tương ứng.

### Ví dụ lỗi thường gặp

Ứng dụng buộc người dùng MFA trước khi bấm **“Tạo API token quản trị”**, nhưng endpoint phát token chỉ kiểm session login bình thường.

Hậu quả là attacker có session cũ/ít bảo đảm có thể gọi endpoint trực tiếp. Biện pháp là **server kiểm step-up evidence và quyền quản trị tại chính endpoint phát token**, đồng thời giới hạn scope/lifetime của token mới.

## 10. Tài khoản local và phương thức đăng nhập phụ

Nhiều tổ chức tích hợp SSO nhưng vẫn giữ **đăng nhập local** vì lịch sử, tích hợp cũ hoặc hỗ trợ khẩn cấp.

Cần kiểm kê:

- Form đăng nhập bằng mật khẩu nội bộ.
- Basic authentication hoặc API key cũ.
- Tài khoản admin mặc định.
- Đường hỗ trợ bỏ qua SSO.
- Cơ chế mời/đăng ký tài khoản tự phục vụ.
- Kênh khôi phục mật khẩu hoặc MFA.
- Phiên đăng nhập từ thiết bị cũ và token lâu hạn.
- Hệ thống đối tác có thể đăng nhập trực tiếp.

**Nếu một phương thức yếu có quyền truy cập tương đương, kẻ tấn công thường sẽ nhắm vào phương thức đó.** Chỉ yêu cầu MFA trên trang SSO không có tác dụng nếu local login vẫn cấp được quyền cao với mật khẩu đơn.

### Các lựa chọn bảo vệ

1. **Tắt các đường đăng nhập không cần thiết**, sau khi xác minh không làm gián đoạn nghiệp vụ.
2. **Áp cùng mức bảo đảm** cho phương thức phụ nếu phải giữ.
3. Phân quyền và thu hẹp phạm vi tài khoản local; không mặc định mọi tài khoản là admin.
4. Có chính sách rõ cho **break-glass**: kích hoạt, bảo vệ bí mật, giám sát, thời hạn và rà soát sau sử dụng.
5. Đảm bảo recovery/enrollment **không yếu hơn đáng kể** so với chính sách truy cập thông thường.
6. Kiểm thử độc lập đường local/fallback thay vì chỉ xem cấu hình IdP.

## 11. Đường quản trị, máy chủ và thiết bị mạng

MFA bảo vệ website chính **không tự bảo vệ** những đường vận hành khác như:

- SSH, RDP, console hypervisor hoặc giao diện quản trị cloud.
- VPN, bastion/jump host và công cụ quản trị từ xa.
- Dashboard quản trị database, message broker, CI/CD.
- Cổng quản lý thiết bị mạng và hệ thống lưu trữ.
- Kênh khôi phục ngoài băng (out-of-band management).
- Tài khoản dịch vụ có quyền cấu hình hệ thống.

### Xây chính sách theo loại chủ thể

**Người dùng quản trị tương tác:** ưu tiên xác thực chống phishing hoặc MFA theo mức bảo đảm chính sách, qua một đường quản trị có kiểm soát và kiểm tra đặc quyền. Có thể cần **PAM/JIT access** và ghi nhận phiên.

**Workload/service account:** thường không có người để nhập OTP mỗi lần gọi API. Dùng **workload identity, certificate/mTLS, token ngắn hạn, quyền tối thiểu và luân chuyển bí mật**, không tìm cách “bắt robot bấm MFA”. Nguy cơ cần giảm là token/chứng thư bị đánh cắp hoặc quyền quá rộng.

**Tài khoản khẩn cấp:** có thể cần vận hành khi IdP không sẵn sàng, nhưng phải được **tách biệt, bảo vệ mạnh, giới hạn số lượng, cảnh báo ngay khi sử dụng và kiểm toán**. Không để chúng trở thành lối vào thông thường không qua MFA.

**Không kết luận “VPN đã MFA” nên mọi service phía sau VPN được phép bỏ xác thực/phân quyền.** VPN chỉ thiết lập một ranh giới truy cập mạng; người dùng/thiết bị vẫn có thể bị chiếm hoặc không có quyền với tài nguyên cụ thể.

## 12. Đường recovery/enrollment là một phần ranh giới tin cậy

Kẻ tấn công không nhất thiết phải vượt MFA bằng kỹ thuật trên giao diện đăng nhập. Họ có thể thử **thay yếu tố, đổi email/số khôi phục hoặc lạm dụng hỗ trợ** rồi đăng nhập bằng phương thức của mình.

Các hành động đặc biệt nhạy cảm:

- Đăng ký thêm passkey/khóa bảo mật hoặc seed TOTP.
- Xóa/đặt lại phương thức MFA cũ.
- Đổi số điện thoại/email có quyền khôi phục.
- Phát lại recovery codes.
- Tắt chính sách bảo vệ tài khoản.
- Chuyển tài khoản sang một IdP hoặc danh tính liên kết khác.

Nếu những endpoint này có đường trực tiếp không qua chính sách, hệ thống có thể bị chiếm **ngay cả khi login thông thường được bảo vệ tốt**.

**Cần bảo vệ quyền thay đổi yếu tố**, không chỉ bảo vệ bước sử dụng yếu tố. Việc chứng minh **quyền kiểm soát authenticator mới** không chứng minh người đó có quyền **thêm authenticator mới vào tài khoản nạn nhân**.

Khi người dùng mất authenticator, phải có quy trình recovery được kiểm chứng, có giới hạn và kiểm toán, thay vì mặc định cho nhân viên hỗ trợ **tắt MFA qua cuộc gọi không có xác minh đủ mạnh**.

## 13. Chọn biện pháp mạng và định danh phù hợp

Một số lớp được dùng cùng nhau:

| Lớp | Có thể giúp gì? | Không tự giải quyết gì? |
| --- | --- | --- |
| **Private networking** | Backend không lộ trực tiếp trên Internet | Lateral movement trong mạng |
| **Firewall/security group/ACL** | Chỉ cho nguồn kết nối được duyệt | Không chứng minh danh tính người dùng cuối |
| **Network policy / segmentation** | Giới hạn workload có thể gọi service | Không thay per-user authorization |
| **mTLS giữa gateway và backend** | Xác thực và mã hóa kênh giữa các service | Không tự chứng minh người dùng đã MFA |
| **Identity-aware proxy** | Kiểm soát truy cập người dùng tại cửa vào | Có thể bị bypass nếu origin mở và tin header |
| **OIDC/SAML ở ứng dụng** | Ứng dụng kiểm kết quả xác thực của IdP | Cần bảo vệ mọi endpoint, phiên và fallback |
| **API token validation** | Kiểm audience/scope/expiry/issuer | Không tự đảm bảo token được cấp sau MFA đúng mức |
| **Authorization tại tài nguyên** | Chặn hành động sai quyền | Cần danh tính và assurance đã xác minh |

### Quy tắc zero trust

**Không trao niềm tin chỉ vì request đến từ “mạng nội bộ”**. Mỗi truy cập cần được đánh giá theo danh tính, quyền, trạng thái và ngữ cảnh cần thiết.

Tuy nhiên, zero trust **không có nghĩa mọi request phải kích hoạt MFA tương tác**. Một session hợp lệ hoặc workload credential được kiểm chứng có thể được dùng trong phạm vi/thời hạn chính sách. MFA được yêu cầu **ở đúng điểm xác thực người dùng và khi cần step-up**.

## 14. Chống bypass bằng host, đường dẫn và cấu hình proxy

Các biến thể cấu hình rất dễ gây sai:

- Một hostname chính đi qua SSO, hostname cũ đi trực tiếp tới origin.
- Một ingress áp MFA cho **/** nhưng bỏ sót **/admin**, **/api**, **/export** hoặc đường dẫn được rewrite.
- HTTP và HTTPS lắng nghe các cấu hình khác nhau.
- Cổng admin khác có chính sách xác thực cũ.
- Cấu hình gateway chỉ kiểm GET, nhưng POST/PUT/DELETE tới backend còn mở.
- Reverse proxy chuyển request đến backend theo Host header do client kiểm soát.
- Endpoint health/debug vô tình cung cấp thao tác thay đổi trạng thái.
- DNS/CDN/proxy được bảo vệ nhưng dịch vụ cloud origin có địa chỉ công khai độc lập.

### Rà soát theo tài sản, không chỉ theo URL chính

Với mỗi ứng dụng, liệt kê **tất cả listener, host, cổng, ingress, API routes, giao thức và endpoint đặc quyền**. Cập nhật khi deploy, migrate hoặc mở rộng hệ thống.

Trong hệ thống định tuyến nhiều tầng, cần hiểu rõ **URL normalization và path rewriting**. Một endpoint có thể bị coi là public ở gateway nhưng được backend diễn giải là route nhạy cảm sau rewrite. Vì vậy, **kiểm soát trên backend** là lớp bảo vệ quan trọng khi chính sách ở proxy không bao phủ chính xác mọi đường.

Không dùng danh sách hostname “theo trí nhớ” làm bằng chứng. Cần dữ liệu cấu hình và **kiểm thử đường truy cập thực tế**.

## 15. Khi IdP hoặc gateway gặp sự cố: fail-safe chứ không bỏ MFA

Một sai lầm vận hành là đặt cơ chế:

~~~text
Nếu IdP lỗi / gateway không kiểm được token:
    bỏ kiểm MFA để ứng dụng vẫn hoạt động
~~~

Với tài nguyên yêu cầu MFA bắt buộc, đây là **fail-open** không an toàn: attacker có thể khai thác sự cố hoặc trạng thái lỗi để vào đường ít bảo vệ hơn.

### Phương án an toàn

- Nếu không thể kiểm tính hợp lệ của bằng chứng, **từ chối thao tác nhạy cảm** hoặc chỉ cho chức năng thực sự được chính sách cho phép khi không xác thực.
- Phân biệt lỗi IdP với **phiên còn hợp lệ** đã được kiểm chứng trước đó; quy định rõ phạm vi và thời hạn có thể dùng.
- Không tự tạo tài khoản admin local không MFA chỉ để vượt sự cố.
- Dùng cache khóa/chính sách hoặc cơ chế chịu lỗi **được thiết kế và kiểm thử**, không tự bỏ signature/audience/expiry check.
- Có **break-glass** độc lập, kiểm soát mạnh và giám sát để xử lý tình huống khẩn cấp.
- Ghi rõ sự kiện giảm cấp, thất bại xác minh, lý do và người phê duyệt thay đổi.

**An toàn không đồng nghĩa phải ngừng mọi hệ thống ngay khi IdP mất kết nối**; nhưng bất kỳ chế độ tiếp tục nào cũng phải được **thiết kế trước với ranh giới quyền rõ**, không tùy tiện nâng quyền cho request chưa được xác thực.

## 16. Kiểm kê và chuyển đổi hệ thống cũ mà không tạo đường vòng

Khi bổ sung SSO/MFA cho một ứng dụng đang chạy, dễ có hai hệ thống xác thực **cùng tồn tại**.

### Quy trình chuyển đổi thực tế

1. **Liệt kê đường vào cũ:** hostname, IP, port, API, local auth, mobile clients, người quản trị và các tích hợp tự động.
2. **Ghi chính sách từng loại chủ thể:** nhân viên, đối tác, quản trị viên, workload và khách hàng.
3. **Chọn nơi thực thi:** gateway, RP, API hoặc kết hợp; đặt owner rõ cho từng kiểm soát.
4. **Bảo vệ origin trước khi tuyên bố MFA bắt buộc:** kiểm firewall, ingress, mTLS/nguồn gọi và authorization tại backend.
5. **Tắt hoặc giới hạn đường yếu:** local login, API key cũ, tài khoản mặc định, cổng phụ.
6. **Chuyển tiếp danh tính đáng tin:** không để client giả header hay server chấp nhận token sai audience.
7. **Kiểm thử mọi đường vào**, kể cả phương thức HTTP khác, app mobile và recovery.
8. **Giám sát vận hành:** phát hiện request trực tiếp hoặc từ đường chưa qua policy.
9. **Thu hồi quyền cũ:** session/token còn sống, secret cũ và tài khoản legacy không dùng.
10. **Tái kiểm tra sau thay đổi hạ tầng:** cân bằng tải, CDN, cloud exposure, route mới hoặc migration.

Một hệ thống chỉ hoàn thành chuyển đổi khi **mọi đường truy cập tới tài nguyên quan trọng đã có chính sách được chứng minh**, không phải khi trang chủ đã hiển thị nút “Đăng nhập SSO”.

## 17. Ranh giới cho dịch vụ gọi dịch vụ và quyền người dùng ủy quyền

Trong microservices, một dịch vụ A có thể nhận yêu cầu người dùng sau MFA rồi gọi dịch vụ B. B cần biết **ai đang gọi** và **đang làm thay cho ai**.

Ba mẫu cần phân biệt:

1. **Service identity thuần túy:** service A được phép thực hiện chức năng máy–máy theo quyền được cấp. Không gắn giả tạo trạng thái MFA của một con người.
2. **Delegated user access:** service A được phép thực hiện thay người dùng với token có audience, scope, subject và thời hạn phù hợp; B kiểm thêm authorization.
3. **Elevated user action:** B cần mức bảo đảm hoặc step-up mới cho một thao tác nhạy cảm; A không được tự khai người dùng đã MFA đủ mạnh.

### Ví dụ ranh giới

~~~text
Client đã MFA
   |
   v
Service A (nhận identity đã kiểm chứng)
   |
   | token ủy quyền có phạm vi, audience và thời hạn
   v
Service B (kiểm token, role và assurance cần thiết)
   |
   v
Dữ liệu hoặc hành động nhạy cảm
~~~

Không nên gửi nguyên cookie phiên trình duyệt qua nhiều service không cần thiết, cũng không nên cho mọi microservice tin một header **user_is_admin=true**. Cần **token exchange, service identity hoặc cơ chế delegation** được đánh giá phù hợp kiến trúc.

**MFA thuộc luồng xác thực người dùng, nhưng authorization phải được cưỡng chế ở điểm thực hiện hành động.**

## 18. Ghi nhận bằng chứng và phát hiện truy cập ngoài cổng

Cần biết request đã đi qua đường nào và được xác minh ra sao.

| Dữ liệu sự kiện | Mục đích |
| --- | --- |
| **correlation/request ID** | Ghép các hop mà không ghi bí mật |
| **Tên tài nguyên và endpoint** | Biết tài nguyên nào đang được truy cập |
| **Trusted entry point** | Phân biệt gateway chính thức, proxy nội bộ và đường khác |
| **Identity được kiểm chứng** | Tài khoản hoặc service principal |
| **Phương thức, assurance, auth_time** | Biết yêu cầu MFA/step-up có được đáp ứng |
| **Policy decision** | Allow/deny và reason code |
| **Audience/scope được đánh giá** | Phân biệt token sai mục đích/quyền |
| **Nguồn kết nối** | Phát hiện ingress ngoài dự kiến; không coi IP là danh tính |
| **Hành động nhạy cảm và trạng thái** | Điều tra quyền bị lạm dụng |
| **Thay đổi cấu hình** | Nắm khi origin/route mới xuất hiện |

### Tín hiệu đáng cảnh báo

- Backend nhận request từ **nguồn không thuộc danh sách gateway/service được phép**.
- Có request chứa **header danh tính** nhưng không qua kênh proxy đáng tin.
- API nhận token **sai issuer, audience, scope hoặc assurance**.
- Một hostname/IP mới có thể truy cập cùng origin nhưng không có sự kiện xác thực tương ứng.
- Có đăng nhập local cho tài khoản vốn bắt buộc SSO.
- Endpoint thêm/yếu tố MFA hoặc cấp quyền chạy mà không có step-up hợp lệ.
- Chính sách proxy chuyển từ chặn sang **allow** khi IdP lỗi.
- Đường quản trị khẩn cấp được sử dụng ngoài tình huống đã được phê duyệt.
- Nhiều request từ tài khoản hoặc token vừa bị thu hồi.

**Không log mật khẩu, OTP, seed MFA, cookie phiên, refresh/access token hay assertion SSO nguyên bản.** Log nên ghi **metadata và kết quả kiểm tra**, có quyền truy cập/retention phù hợp.

## 19. Ma trận kiểm thử không còn đường bypass

Các phép thử dưới đây dùng **môi trường, tài khoản và địa chỉ được ủy quyền**. Mục tiêu là kiểm chứng chính sách, không hướng dẫn truy cập trái phép vào hệ thống khác.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Truy cập hostname chính chưa đăng nhập | Chuyển tới xác thực hoặc từ chối theo chính sách |
| Đăng nhập chỉ bằng mật khẩu khi tài nguyên yêu cầu MFA | Không cấp quyền truy cập |
| Truy cập trực tiếp origin bằng IP/host phụ | Không tới được backend hoặc bị kiểm xác thực tương đương |
| Hostname cũ trỏ cùng ứng dụng | Không mở đường yếu hơn |
| Cổng backend hoặc admin phụ | Bị giới hạn mạng và xác thực/authorization đúng |
| API trực tiếp không có token/session | Từ chối |
| API dùng ID token thay access token | Không chấp nhận sai loại/mục đích |
| API dùng token sai **audience** | Từ chối |
| API dùng token hết hạn/sai issuer | Từ chối |
| API dùng token hợp lệ nhưng **không đủ MFA assurance** | Từ chối hoặc yêu cầu step-up |
| API dùng session đã MFA nhưng không có quyền tài nguyên | Từ chối |
| Client tự gửi **X-Authenticated-User** | Không được coi là danh tính đã xác minh |
| Gateway nhận header danh tính do client cung cấp | Xóa/ghi đè trước khi gửi backend |
| Backend nhận request không phải từ proxy/service tin cậy | Từ chối |
| Header được gửi từ kết nối nội bộ nhưng thiếu bằng chứng user delegation | Không cấp quyền người dùng |
| GraphQL/gRPC method nhạy cảm không đi qua giao diện | Vẫn bị kiểm chính sách |
| WebSocket mở trước khi token hết hạn, sau đó token/phiên bị thu hồi | Quyền được kiểm lại hoặc kết nối bị xử lý theo policy |
| URL tải tệp hoặc object storage | Không công khai dữ liệu và không phát URL quyền rộng |
| Local login cũ với mật khẩu đơn | Không vượt chính sách MFA bắt buộc |
| Thêm/xóa MFA qua API trực tiếp | Cần đúng quyền và step-up |
| Recovery qua kênh hỗ trợ | Không bỏ qua kiểm chứng danh tính phù hợp |
| IdP không sẵn sàng | Không mở quyền nhạy cảm cho request chưa được xác minh |
| OIDC acr/amr/auth_time không đạt hợp đồng | RP không nâng assurance |
| SAML assertion sai audience/recipient | SP từ chối |
| Workload token không đủ scope hoặc service identity không được phép | Từ chối |
| Thay đổi ingress/route sau deploy | Bộ test phát hiện đường mới chưa được bảo vệ |

**Kiểm thử cả từ đường công khai lẫn các vùng mạng có quyền thấp**, bởi một backend không lộ Internet vẫn có thể bị gọi sai chính sách từ dịch vụ nội bộ bị chiếm.

### Tiêu chí nghiệm thu rõ ràng

Không chỉ xác nhận trang chính **hiện form MFA**. Cần có bằng chứng rằng:

1. Tất cả đường vào đã được **kiểm kê**.
2. Request từ đường ngoài PEP **không thể hưởng quyền**.
3. Danh tính và mức xác thực **được kiểm ở bên nhận**.
4. Tài khoản/token đúng danh tính nhưng **thiếu quyền** vẫn bị từ chối.
5. Cơ chế recovery, local auth và quản trị **không tạo đường vòng yếu hơn**.
6. Chính sách vẫn có hiệu lực khi xảy ra lỗi và thay đổi hạ tầng.

## 20. Bảy tình huống phân tích

### Tình huống A — Ứng dụng cũ còn IP công khai

Tên miền chính có SSO, nhưng người triển khai phát hiện IP origin nhận request trực tiếp.

**Phân tích:** điểm kiểm soát ở gateway có thể bị bỏ qua. Trước tiên giảm exposure của origin, giới hạn nguồn gọi, kiểm bằng chứng proxy/backend và xác minh các endpoint nhạy cảm vẫn từ chối request không được xác thực.

### Tình huống B — API tin header username

Proxy thêm header định danh sau MFA. API cho rằng hễ có header là người dùng đã đăng nhập.

**Phân tích:** header tự nó không phải chứng cứ. Cần xóa giá trị client tự gửi, chỉ tin hop đã xác thực và kiểm authorization theo danh tính đã được kiểm chứng.

### Tình huống C — Website yêu cầu MFA, mobile API thì không

Ứng dụng web dùng OIDC MFA; ứng dụng mobile có endpoint đăng nhập cũ cấp token sau mật khẩu đơn.

**Phân tích:** có đường xác thực yếu cấp cùng quyền. Cần thống nhất mức bảo đảm theo tài nguyên, bảo vệ token và chuyển đổi/thu hồi luồng legacy.

### Tình huống D — IdP MFA hợp lệ, API vẫn bị lạm dụng

Người dùng xác thực bằng khóa FIDO và có access token hợp lệ, nhưng API cho phép họ truy cập dữ liệu của người khác.

**Phân tích:** vấn đề là **authorization**, không phải thiếu MFA. API phải kiểm quyền đối với tài nguyên cụ thể; MFA mạnh không cấp quyền tùy ý.

### Tình huống E — MFA thành công nhưng không có bước xác minh khi thêm yếu tố

Sau khi đăng nhập một lần, endpoint quản lý MFA cho phép thêm authenticator mới chỉ với cookie phiên cũ.

**Phân tích:** rủi ro **chiếm quyền lâu dài**. Hành động enrollment cần step-up/reauth phù hợp, thông báo và audit, kể cả nếu endpoint chỉ truy cập được từ nội bộ.

### Tình huống F — Sự cố IdP khiến proxy bỏ xác thực

Đội vận hành bật cờ cho phép mọi request trong lúc IdP không sẵn sàng.

**Phân tích:** tạo bypass khi lỗi. Phải có chính sách fail-safe và đường break-glass được kiểm soát từ trước; không chấp nhận “allow all” cho hệ thống có MFA bắt buộc.

### Tình huống G — Đăng nhập SSO nhưng ứng dụng giữ local admin

Ứng dụng đã chuyển cho nhân viên đăng nhập OIDC, nhưng tài khoản local admin mặc định vẫn hoạt động.

**Phân tích:** tài khoản và phương thức đăng nhập này nằm ngoài luồng SSO. Cần tắt nếu không cần, hoặc quản lý như ngoại lệ đặc quyền có bảo vệ, giám sát và đánh giá riêng.

## 21. Bài tập tự đánh giá

**Bài 1.** Giải thích vì sao một hệ thống có màn hình MFA tại gateway vẫn có thể có API không được bảo vệ.

**Bài 2.** Vẽ ranh giới tin cậy giữa người dùng, IdP, proxy, ứng dụng, API và cơ sở dữ liệu. Đánh dấu điểm nào cần kiểm danh tính, assurance và authorization.

**Bài 3.** Backend chỉ chấp nhận request từ IP của gateway. Điều đó đã chứng minh người dùng cuối hoàn thành MFA chưa? Vì sao?

**Bài 4.** Một proxy gửi header **X-Authenticated-User**. Hãy nêu các điều kiện khiến backend có thể tin thông tin đó và những gì vẫn phải kiểm.

**Bài 5.** Có hai hostname cùng trỏ tới một ứng dụng; một hostname qua SSO, hostname kia không. Đề xuất quy trình kiểm kê và xử lý.

**Bài 6.** API nhận một OIDC ID token hợp lệ nhưng token có audience là web client, không phải API. API nên làm gì?

**Bài 7.** RP có claim **acr** nhưng không biết IdP định nghĩa nó thế nào. Có thể dùng nó để cấp quyền quản trị với phishing-resistant MFA không?

**Bài 8.** Dịch vụ A gọi B bằng service credential. B có thể coi đó là “người dùng đã MFA” không? Khi nào cần bằng chứng ủy quyền theo người dùng?

**Bài 9.** Người dùng đăng nhập SSO bằng MFA nhưng endpoint đổi số khôi phục chỉ kiểm session. Nên thêm kiểm soát nào?

**Bài 10.** Khi IdP không hoạt động, dịch vụ có thể duy trì những hoạt động nào theo chính sách và hành động nào phải chặn? Giải thích nguyên tắc fail-safe.

**Bài 11.** Liệt kê ít nhất sáu đường vào ít được chú ý ngoài trang web chính: API, cổng quản trị, local auth, recovery, v.v.

**Bài 12.** Soạn ma trận test cho **origin IP trực tiếp, host phụ, token sai audience, header giả, local admin, API bước MFA, logout và nhánh IdP lỗi**.

### Gợi ý kết luận

- **Một PEP được cấu hình đúng** không giúp gì nếu request có thể đi đến tài nguyên qua đường không qua PEP **và không có kiểm soát tương đương**.
- **IP và network location** là điều kiện kết nối/rủi ro, không phải bằng chứng MFA của người dùng.
- **Header danh tính** chỉ đáng tin khi nguồn tạo và kênh truyền được bảo vệ, cùng với kiểm tra quyền tại backend.
- **Token hợp lệ** phải đúng **issuer, audience, thời hạn, scope và mức assurance** theo chính sách của từng tài nguyên.
- **Đăng nhập SSO thành công** không tự bảo vệ local auth, API legacy, kênh quản trị hoặc recovery.
- **Không bỏ qua MFA khi IdP lỗi** chỉ để duy trì tính sẵn sàng.

## 22. Checklist kiểm tra ranh giới tin cậy

- [ ] Đã kiểm kê **tất cả đường vào**: hostname, IP, port, LB, ingress, API, WebSocket, admin và đường legacy.
- [ ] Xác định rõ PEP/PDP và **tài nguyên** mà mỗi chính sách bảo vệ.
- [ ] Không có origin/backend công khai nào cho quyền tương đương mà không qua MFA hoặc kiểm soát tương đương.
- [ ] Backend chỉ nhận kết nối từ nguồn được phép và có xác thực bên gọi phù hợp.
- [ ] Gateway xóa/ghi đè **header danh tính do client cung cấp**.
- [ ] Backend không tin username/groups/assurance tự khai; có cơ chế xác minh ranh giới.
- [ ] RP/SP kiểm kết quả OIDC/SAML đúng issuer, audience, signature, thời hạn và correlation theo giao thức.
- [ ] Giá trị **acr/amr/auth_time** được diễn giải theo hợp đồng IdP, không suy đoán mức MFA.
- [ ] Ứng dụng quản lý phiên riêng, session rotation và trạng thái assurance đúng khi cần.
- [ ] Mọi API/resolver/method nhạy cảm kiểm authentication, authorization và step-up phía server.
- [ ] ID token không bị sử dụng nhầm làm API access token.
- [ ] Access token có audience/scope/expiry đúng và có chính sách thu hồi phù hợp.
- [ ] Workload/service identity không được coi là bằng chứng người dùng đã MFA.
- [ ] Local login, default admin, legacy token, app mobile và tài khoản bên thứ ba được đánh giá.
- [ ] Thêm/xóa MFA, đổi kênh khôi phục và cấp quyền không thể bỏ qua bằng request trực tiếp.
- [ ] Đường quản trị (SSH/RDP/VPN/bastion/console) có chính sách bảo vệ riêng.
- [ ] Tài khoản break-glass được giới hạn, giám sát, kiểm toán và không dùng làm lối vào thường xuyên.
- [ ] Sự cố IdP/gateway không tự chuyển tài nguyên nhạy cảm sang **allow all**.
- [ ] Có phân tách mạng, mTLS hoặc bảo vệ kênh giữa các service khi phù hợp.
- [ ] Log đủ chứng minh yêu cầu đã qua chính sách nhưng không ghi token, mật khẩu, OTP hay session cookie.
- [ ] Có cảnh báo khi origin nhận request trực tiếp, xuất hiện endpoint phụ hoặc token không đủ bảo đảm.
- [ ] Sau deploy/migration, kiểm thử từ các vùng mạng khác nhau và xác minh không còn đường bypass.

## 23. Tổng kết

**MFA chỉ bảo vệ được những đường truy cập thực sự bắt buộc thực thi MFA.** Một tổ chức có thể triển khai SSO rất tốt nhưng vẫn để lộ dữ liệu nếu ứng dụng, API, origin IP, cổng quản trị hoặc cơ chế khôi phục còn một đường vào không chịu chính sách tương đương.

Để không có đường vòng, cần kết hợp:

1. **Kiểm kê toàn bộ điểm vào và ranh giới tin cậy**, thay vì chỉ nhìn tên miền chính.
2. **Chặn truy cập trực tiếp tới origin** khi chính sách dựa vào gateway, đồng thời xác thực bên gọi và danh tính được chuyển tiếp.
3. **Kiểm chứng kết quả IdP ở RP/API**, gồm token, phiên và mức bảo đảm, không chỉ tin giao diện SSO.
4. **Cưỡng chế authorization tại nơi thực hiện hành động**, với step-up cho thao tác nhạy cảm.
5. **Bảo vệ đường phụ**: local auth, quản trị, service-to-service, enrollment/recovery và break-glass.
6. **Kiểm thử bằng chứng thực tế** rằng request đi ngoài đường được phép không thể hưởng quyền.

**Thông điệp cốt lõi:** *Có MFA ở cửa trước không đủ nếu còn cửa sau mở. Ranh giới tin cậy chỉ có ý nghĩa khi mọi đường tới tài nguyên đều được kiểm soát, danh tính được xác minh và quyền được cưỡng chế đúng nơi sử dụng.*

### Tài liệu định hướng

- **NIST SP 800-207 — Zero Trust Architecture:** tư duy ranh giới tin cậy, policy decision và policy enforcement.
- **NIST Digital Identity Guidelines (SP 800-63):** authenticator, mức bảo đảm, phiên và liên kết định danh.
- **OWASP Authentication Cheat Sheet và Multifactor Authentication Cheat Sheet:** MFA, bypass, reauthentication và recovery.
- **OWASP API Security Top 10:** kiểm soát authentication, authorization và bề mặt API.
- **OpenID Connect Core, OAuth 2.0 và OASIS SAML 2.0:** xác thực liên kết, token, audience, scopes và assertion.

Khi áp dụng thực tế, cần đối chiếu **phiên bản tiêu chuẩn hiện hành**, tài liệu nền tảng IdP/gateway và mô hình đe dọa của tổ chức. Các sơ đồ và ví dụ là kiến thức học tập, không phải cấu hình có thể áp dụng nguyên vẹn cho mọi hệ thống.
