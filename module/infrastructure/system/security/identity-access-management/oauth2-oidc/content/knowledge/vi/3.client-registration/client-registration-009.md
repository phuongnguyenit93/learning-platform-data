# Xoay credential client và xử lý khi bị lộ

Trong OAuth 2.0 và OpenID Connect (OIDC), **client credential** là thông tin hoặc bằng chứng mà ứng dụng dùng để chứng minh danh tính của chính nó với Authorization Server (AS). Credential có thể là `client_secret`, khóa riêng dùng để ký, chứng thư TLS hoặc cơ chế xác thực client khác được AS hỗ trợ. Nếu credential bị lộ, người khác có thể giả mạo client, xin token hoặc duy trì quyền truy cập ngoài dự kiến.

Quản lý credential vì vậy cần có vòng đời rõ ràng: tạo và đăng ký an toàn, lưu giữ đúng nơi, giới hạn quyền, xoay định kỳ hoặc khi có sự kiện, thu hồi credential cũ và xử lý sự cố khi nghi ngờ bị lộ. Với OAuth/OIDC, việc này phải gắn với cấu hình client, token, phiên đăng nhập và quyền tại resource server.

Phạm vi bài học là các nguyên tắc chung cho ứng dụng web, SPA, mobile và dịch vụ. Một điểm cần nhớ: **public client không thể giữ bí mật client lâu dài**. Không thể làm cho `client_secret` được nhúng trong ứng dụng trình duyệt hoặc gói cài đặt di động trở thành bí mật bằng cách mã hóa hay làm rối mã nguồn. Các client này cần dùng cơ chế phù hợp như Authorization Code + PKCE và bảo vệ token theo mô hình đe dọa của nền tảng.

## 1. Client credential là gì?

Trong OAuth 2.0, `client_id` định danh client đã đăng ký với AS. Giá trị này thường không phải bí mật. **Client authentication** là bước chứng minh client đang gửi yêu cầu thực sự sở hữu credential tương ứng, khi loại client và luồng yêu cầu cần xác thực.

Một số credential và phương thức thường gặp:

| Loại | Cách hoạt động | Đặc điểm quản lý |
|---|---|---|
| `client_secret` | Client và AS cùng biết một chuỗi bí mật; client dùng nó theo phương thức xác thực đã đăng ký | Cần tạo ngẫu nhiên, đủ mạnh, lưu ở phía tin cậy và thay thế khi hết hạn hoặc có nguy cơ lộ |
| Private key dùng với `private_key_jwt` | Client ký JWT assertion bằng khóa riêng; AS xác minh chữ ký bằng khóa công khai đã đăng ký | Giữ khóa riêng trong kho khóa/HSM phù hợp; công bố và luân chuyển khóa công khai an toàn |
| Chứng thư mTLS | Client chứng minh quyền kiểm soát khóa riêng tương ứng với chứng thư TLS khi kết nối | Theo dõi thời hạn chứng thư, chuỗi tin cậy, gia hạn và giai đoạn chồng lấn khi thay chứng thư |
| Khóa hoặc credential phần cứng | Khóa được bảo vệ bởi phần cứng hoặc dịch vụ ký tập trung | Kiểm soát quyền gọi dịch vụ ký, audit và quy trình thay khóa theo nền tảng |
| Không có client secret (public client) | Client không thực hiện xác thực bằng bí mật dùng chung lâu dài | Dùng PKCE cho Authorization Code Flow; bảo vệ token, redirect URI và giao dịch đăng nhập |

Không phải mọi AS đều hỗ trợ mọi phương thức. Khi đăng ký client, cần thống nhất phương thức xác thực tại token endpoint, định dạng credential, thuật toán, khóa công khai hoặc chứng thư, thời hạn và quy trình thay thế. Client không được tự ý đổi phương thức gửi credential so với cấu hình đã đăng ký.

### Confidential client và public client

**Confidential client** có môi trường thực thi mà tổ chức kiểm soát đủ để giữ credential bí mật, ví dụ backend của ứng dụng web hoặc dịch vụ nền. Client có thể xác thực tại token endpoint bằng `client_secret`, `private_key_jwt` hoặc mTLS tùy khả năng AS.

**Public client** chạy trong môi trường người dùng có thể kiểm tra hoặc kiểm soát, như SPA chạy trong trình duyệt và ứng dụng di động phân phối đến thiết bị người dùng. Mã nguồn, gói cài đặt hoặc dữ liệu lưu cục bộ có thể bị kiểm tra; do đó một secret nhúng trong client có thể bị trích xuất. `client_id` vẫn được dùng để định danh ứng dụng nhưng không chứng minh bí mật. Public client dùng Authorization Code + PKCE, redirect URI được đăng ký chặt chẽ và biện pháp bảo vệ token phù hợp.

## 2. Vòng đời credential

Vòng đời credential bắt đầu từ lúc tạo và kết thúc khi credential bị thu hồi, hết hạn hoặc không còn được tin cậy. Mỗi credential cần có chủ sở hữu, mục đích, client ID, môi trường, nơi lưu, thời điểm tạo, thời điểm hết hạn và quy trình thu hồi.

Một vòng đời có thể được tổ chức như sau:

1. **Đăng ký client:** xác định chủ sở hữu, loại client, redirect URI, grant/response type, scope và phương thức xác thực client.
2. **Tạo credential:** sinh secret hoặc khóa bằng bộ sinh ngẫu nhiên/nguồn khóa tin cậy; không dùng mật khẩu dễ đoán hoặc giá trị cố định trong mã nguồn.
3. **Phân phối:** chuyển credential qua kênh bảo mật đến đúng người hoặc workload được phép; hạn chế việc hiển thị lại sau khi tạo.
4. **Lưu trữ:** dùng secret manager, hệ thống quản lý khóa hoặc HSM phù hợp; cấp quyền đọc/ký tối thiểu và ghi nhận truy cập.
5. **Sử dụng:** chỉ gửi credential đến endpoint đúng, qua TLS; không đưa vào URL, log, telemetry hoặc dữ liệu lỗi.
6. **Xoay vòng:** phát hành credential mới, cập nhật client, xác minh hoạt động rồi vô hiệu hóa credential cũ.
7. **Thu hồi và hủy:** xóa hoặc vô hiệu hóa credential cũ, xóa bản sao không cần thiết và cập nhật kiểm kê.

Mỗi môi trường như development, staging và production nên có client registration và credential riêng. Dùng chung một secret giữa nhiều ứng dụng hoặc môi trường khiến sự cố ở một nơi có thể ảnh hưởng toàn hệ thống và làm việc thu hồi khó hơn.

## 3. Tạo, lưu và sử dụng credential an toàn

### Tạo credential đủ mạnh

Với `client_secret`, sử dụng bộ sinh số ngẫu nhiên mật mã an toàn và độ dài phù hợp với yêu cầu của AS. Không tạo secret từ tên ứng dụng, ngày tháng, UUID không được sinh cho mục đích bảo mật hoặc chuỗi dễ đoán. Với khóa bất đối xứng, chọn thuật toán và kích thước khóa theo tiêu chuẩn hiện hành cùng khả năng của AS; ưu tiên sinh và giữ khóa riêng trong kho khóa an toàn khi có thể.

Không tự đặt credential giống nhau cho nhiều client. Mỗi client và môi trường cần một credential riêng để có thể thu hồi độc lập. `client_id` không cần che giấu, nhưng không được nhầm nó với credential xác thực.

### Lưu trữ và phân phối

- Lưu secret và khóa riêng trong secret manager, vault hoặc HSM có kiểm soát truy cập; không commit vào Git, file cấu hình mẫu, container image hay artifact build.
- Cấp quyền truy cập theo workload và vai trò; tránh tài khoản dùng chung có quyền đọc toàn bộ secret.
- Hạn chế hiển thị secret sau khi tạo; khi cần cấp lại, dùng kênh phân phối được bảo vệ và xác minh người nhận.
- Không gửi secret qua email, chat, ticket hoặc URL thông thường. Nếu tổ chức buộc phải dùng một kênh trao đổi, phải có cơ chế bảo vệ và thời hạn xóa rõ ràng.
- Với hệ thống tự động, ưu tiên workload identity hoặc cơ chế lấy secret ngắn hạn thay vì nhúng credential tĩnh vào pipeline.
- Kiểm soát bản sao và backup: mã hóa, giới hạn người truy cập, theo dõi truy xuất và xóa theo chính sách lưu giữ.

Biến môi trường có thể thuận tiện cho một số nền tảng triển khai nhưng không tự động là kho bí mật an toàn. Cần xem xét khả năng biến môi trường bị lộ qua dump tiến trình, log chẩn đoán, crash report hoặc quyền quản trị máy chủ. Ưu tiên tích hợp secret manager trực tiếp nếu nền tảng hỗ trợ.

### Sử dụng đúng nơi

Credential xác thực client chỉ gửi đến AS hoặc hệ thống quản lý credential đã được chỉ định. Không gửi `client_secret` đến resource server như thể đó là access token; không đặt secret trong query string; không ghi credential vào log request/response. Khi client cần gọi API, client gửi access token dành cho API, thường trong header `Authorization: Bearer`, còn API xác minh token theo hợp đồng đã thống nhất.

Đối với `private_key_jwt`, khóa riêng chỉ dùng để ký assertion ở phía client; AS xác minh bằng khóa công khai tương ứng. Đối với mTLS, client dùng chứng thư và khóa riêng theo cấu hình kết nối TLS. Việc bảo vệ credential phải bao gồm cả quyền sử dụng khóa, không chỉ quyền đọc file: một dịch vụ có thể không xuất được khóa nhưng vẫn bị lạm dụng để ký nếu quyền gọi dịch vụ ký quá rộng.

## 4. Xoay credential định kỳ

Xoay credential (credential rotation) là thay credential đang được sử dụng bằng credential mới theo kế hoạch. Mục tiêu là giới hạn thời gian một credential có thể bị lạm dụng, giảm rủi ro do bản sao cũ và chứng minh rằng hệ thống có thể thay đổi credential mà không làm gián đoạn dịch vụ.

Chính sách xoay cần xét loại credential, mức độ nhạy cảm, khả năng AS hỗ trợ nhiều credential cùng lúc, thời gian triển khai và thời gian tối đa để mọi instance cập nhật. Không có một chu kỳ duy nhất phù hợp cho mọi hệ thống; tổ chức cần xác định thời hạn theo rủi ro, tiêu chuẩn nội bộ và khả năng vận hành.

### Quy trình xoay có giai đoạn chồng lấn

Với hệ thống cho phép đồng thời credential cũ và mới, có thể dùng quy trình sau:

1. Tạo credential mới và đăng ký với AS trong khi credential cũ vẫn còn hiệu lực.
2. Phân phối credential mới qua secret manager hoặc kênh tin cậy đến các workload được phép.
3. Cập nhật từng instance hoặc nhóm dịch vụ; tránh đưa secret vào log hoặc lệnh triển khai có thể lưu lịch sử.
4. Kiểm tra client có thể xác thực và hoàn thành yêu cầu token bằng credential mới. Theo dõi lỗi xác thực và lưu lượng trong thời gian chuyển đổi.
5. Xác nhận mọi instance đã dùng credential mới; kiểm tra job nền, bản triển khai dự phòng và quy trình khôi phục có còn tham chiếu credential cũ không.
6. Thu hồi hoặc xóa credential cũ tại AS và kho lưu trữ; xác nhận nó không còn được chấp nhận.
7. Cập nhật kiểm kê, thời hạn xoay tiếp theo và bằng chứng vận hành.

```mermaid
flowchart TD
    A[Credential cũ đang hoạt động] --> B[Tạo và đăng ký credential mới]
    B --> C[Phân phối credential mới an toàn]
    C --> D[Cập nhật các workload]
    D --> E{Xác thực bằng credential mới thành công?}
    E -- Chưa --> F[Điều tra lỗi và giữ credential cũ trong giới hạn an toàn]
    F --> D
    E -- Rồi --> G[Xác nhận mọi instance và job đã cập nhật]
    G --> H[Thu hồi credential cũ]
    H --> I[Kiểm tra credential cũ bị từ chối và cập nhật kiểm kê]
```

Giai đoạn chồng lấn cần có giới hạn thời gian. Nếu giữ credential cũ hoạt động vô thời hạn để tiện rollback, việc xoay vòng không giảm được rủi ro. Nếu AS chỉ cho phép một secret tại một thời điểm, cần phối hợp thứ tự thay đổi và cửa sổ triển khai; có thể cần lịch bảo trì hoặc một phương án xác thực thay thế được chuẩn bị trước.

### Xoay `client_secret`

Nếu AS hỗ trợ nhiều secret đồng thời, tạo secret mới, cập nhật secret manager, chuyển toàn bộ instance sang secret mới, xác minh token request thành công rồi thu hồi secret cũ. Nếu AS chỉ hỗ trợ một secret, cần biết thời điểm secret mới có hiệu lực và cách triển khai đồng bộ để tránh các instance cũ bị lỗi xác thực. Không giả định mọi nhà cung cấp đều hỗ trợ giai đoạn chồng lấn.

### Xoay khóa ký với `private_key_jwt`

Client dùng khóa riêng để ký JWT assertion gửi đến token endpoint; AS cần khóa công khai tương ứng để xác minh. Một quy trình an toàn thường gồm:

1. Sinh cặp khóa mới trong kho khóa tin cậy.
2. Đăng ký hoặc công bố khóa công khai mới qua cơ chế mà AS hỗ trợ, ví dụ JWKS; gắn định danh khóa (`kid`) rõ ràng.
3. Chờ AS nhận biết khóa mới và xác minh được assertion ký bằng khóa đó.
4. Chuyển client sang ký bằng khóa mới; theo dõi lỗi xác thực và xử lý các instance còn dùng khóa cũ.
5. Sau khi hết thời gian chuyển tiếp và mọi assertion cũ đã hết hiệu lực, gỡ khóa công khai cũ khỏi cấu hình tin cậy của AS.
6. Hủy hoặc lưu trữ khóa riêng cũ theo chính sách quản lý khóa và điều tra nếu có nghi ngờ bị lộ.

Không xóa khóa công khai cũ quá sớm khi còn assertion hợp lệ được ký bằng khóa đó; cũng không giữ khóa công khai cũ lâu hơn nhu cầu. Nếu khóa riêng bị lộ, phải coi việc xoay là sự cố khẩn cấp và đánh giá các assertion/token được tạo trong thời gian phơi nhiễm.

### Xoay chứng thư mTLS

Với mTLS, cần phối hợp gia hạn chứng thư, khóa riêng, chuỗi CA và cấu hình trust tại AS. Có thể triển khai chứng thư mới song song nếu AS và hạ tầng hỗ trợ. Kiểm tra client certificate được AS chấp nhận, cập nhật các instance, rồi loại bỏ chứng thư cũ và thu hồi theo quy trình PKI nếu cần. Theo dõi cả thời hạn chứng thư và thời hạn của CA trung gian/gốc; một chứng thư còn hạn vẫn có thể mất tin cậy nếu CA bị thu hồi hoặc cấu hình trust thay đổi.

## 5. Khi nào cần xoay credential?

Xoay định kỳ giúp giảm thời gian phơi nhiễm nhưng không thay thế xoay theo sự kiện. Cần đánh giá thay credential ngay khi có một trong các dấu hiệu sau:

- Secret, khóa riêng hoặc chứng thư xuất hiện trong repository, artifact, log, ticket, chat hoặc URL ngoài phạm vi được phép.
- Nhân sự hoặc workload có quyền truy cập credential rời khỏi vai trò, bị xóa quyền hoặc thay đổi trách nhiệm.
- Có cảnh báo truy cập bất thường vào secret manager, hệ thống ký hoặc token endpoint.
- Credential được chia sẻ sai người, gửi nhầm môi trường hoặc dùng chung giữa các client ngoài thiết kế.
- Thiết bị, máy chủ, pipeline hoặc kho lưu trữ có quyền truy cập credential bị xâm nhập.
- Credential hết hạn, sắp hết hạn, không còn đáp ứng tiêu chuẩn hoặc thuật toán bị đánh giá yếu.
- AS, nhà cung cấp PKI hoặc tổ chức yêu cầu thay đổi phương thức xác thực hay thu hồi khóa/chứng thư.

Không phải mọi lỗi đăng nhập đều chứng minh credential bị lộ. Trước khi thay hàng loạt, hãy xác định client, phương thức xác thực, thời điểm và phạm vi lỗi. Tuy nhiên, khi có bằng chứng credential đã xuất hiện ở nơi không tin cậy, cần ưu tiên cô lập và thu hồi theo quy trình sự cố, sau đó mới hoàn tất phân tích nguyên nhân.

## 6. Phát hiện credential bị lộ

Phát hiện sớm dựa trên việc kết hợp kiểm soát kho bí mật, giám sát AS và rà soát mã nguồn/pipeline.

### Dấu hiệu kỹ thuật

- Nhiều yêu cầu token thất bại từ IP, vùng mạng, thiết bị hoặc workload không quen thuộc.
- Một client đột nhiên tạo token với tần suất, thời gian hoặc địa điểm khác thường.
- Scope, grant, audience hoặc loại yêu cầu thay đổi bất thường so với hành vi thông thường của client.
- Xuất hiện yêu cầu token ngoài lịch triển khai, ngoài cửa sổ vận hành hoặc sau khi credential được cho là đã thay.
- Có truy cập secret manager hoặc dịch vụ ký từ principal không thuộc workload dự kiến.
- Một credential cũ vẫn được sử dụng sau khi đã có kế hoạch thu hồi.

Các dấu hiệu này là tín hiệu điều tra, không phải bằng chứng độc lập. Ví dụ, IP thay đổi có thể do NAT hoặc hạ tầng cloud; tần suất token tăng có thể do tải hợp lệ. Cần đối chiếu log AS, log workload, thay đổi triển khai, quyền truy cập kho bí mật và thời gian phát hành token.

### Kiểm soát phòng ngừa và giám sát

- Bật audit cho việc tạo, đọc, cập nhật, xoay và thu hồi secret/khóa.
- Theo dõi client authentication failures, token issuance, scope, audience và các thay đổi client registration.
- Quét secret trong repository và pipeline trước khi merge hoặc phát hành; xử lý kết quả như sự cố nếu phát hiện secret đang có hiệu lực.
- Cảnh báo khi credential sắp hết hạn hoặc còn được dùng gần/sau thời điểm thu hồi.
- Gắn credential với chủ sở hữu và workload cụ thể để điều tra có thể xác định phạm vi nhanh.
- Giới hạn thời hạn access token và quyền được cấp để giảm tác động nếu token bị đánh cắp.

Log cần đủ thông tin để điều tra nhưng không chứa giá trị credential hoặc token. Có thể ghi client ID, loại xác thực, thời điểm, kết quả, định danh khóa (`kid`) và mã giao dịch; cần làm sạch dữ liệu nhạy cảm khỏi URL và header trước khi ghi.

## 7. Quy trình xử lý khi credential bị lộ

Khi phát hiện hoặc có cơ sở hợp lý để nghi ngờ credential bị lộ, xử lý theo quy trình sự cố đã được tổ chức phê duyệt. Mục tiêu ban đầu là ngăn credential tiếp tục được dùng, xác định phạm vi và khôi phục hoạt động với credential mới.

### Bước 1: Xác nhận và phân loại

Ghi nhận thời điểm phát hiện, nguồn cảnh báo, client ID, môi trường, loại credential và hệ thống có thể bị ảnh hưởng. Phân biệt các trường hợp:

- `client_secret` hoặc private key của confidential client bị lộ.
- Chứng thư/khóa mTLS bị lộ hoặc bị mất tin cậy.
- Access token hoặc refresh token bị lộ.
- Secret của một public client bị nhúng trong ứng dụng và bị trích xuất.
- Client registration, redirect URI hoặc phương thức xác thực bị thay đổi trái phép.

Những trường hợp này có biện pháp thu hồi khác nhau. Không nhầm `client_id` công khai với secret bị lộ; chỉ biết client ID không đồng nghĩa có thể xác thực client.

### Bước 2: Cô lập và hạn chế sử dụng

Hạn chế ngay khả năng credential bị lạm dụng. Tùy hệ thống, có thể tạm dừng workload, chặn nguồn truy cập đáng ngờ, vô hiệu hóa phương thức xác thực, khóa client hoặc giảm scope. Cần cân nhắc tác động đến dịch vụ đang chạy và ưu tiên bảo vệ dữ liệu/tài nguyên nhạy cảm.

Nếu credential bị lộ trong repository hoặc log, xóa bản sao ở nơi không cần thiết và hạn chế truy cập tiếp tục. Tuy nhiên, xóa chuỗi khỏi commit mới hoặc xóa log nhìn thấy được không làm credential cũ mất hiệu lực; phải thu hồi hoặc thay credential tại nơi xác thực.

### Bước 3: Thu hồi hoặc vô hiệu hóa credential bị lộ

Thực hiện tại AS, hệ thống quản lý khóa hoặc PKI:

- Thu hồi `client_secret` cũ hoặc vô hiệu hóa phương thức xác thực bị lộ.
- Gỡ khóa công khai cũ khỏi tập khóa tin cậy của AS khi private key tương ứng bị lộ; xử lý assertion còn hiệu lực theo chính sách.
- Thu hồi chứng thư mTLS và cập nhật trust nếu chứng thư/khóa riêng bị xâm phạm.
- Tạm khóa client registration nếu không thể cô lập một credential riêng hoặc có dấu hiệu client bị chiếm quyền toàn diện.
- Thu hồi refresh token và các quyền cấp phát liên quan khi có khả năng bị sử dụng trái phép.

Nếu không thể thu hồi credential độc lập, có thể phải vô hiệu hóa toàn bộ client và triển khai lại sau khi xác minh cấu hình. Không chờ đến lịch xoay định kỳ khi đã có bằng chứng lộ credential.

### Bước 4: Đánh giá token và phiên có thể bị ảnh hưởng

Thu hồi client credential không tự động làm mọi access token đã phát hành mất hiệu lực. Cần xác định token được phát hành trong khoảng thời gian nào, cho audience nào, có scope gì và API xác minh token theo cách nào.

- **JWT tự chứa:** nếu API chỉ xác minh chữ ký và claim tại chỗ, access token có thể còn được chấp nhận đến `exp` dù credential đã bị thu hồi. Cân nhắc thời hạn ngắn, denylist, introspection hoặc cơ chế kiểm tra trạng thái khi cần vô hiệu hóa nhanh.
- **Opaque token:** API có thể gọi introspection endpoint để kiểm tra trạng thái; kết quả cache cần có thời hạn phù hợp với yêu cầu thu hồi.
- **Refresh token:** thu hồi refresh token hoặc token family để ngăn cấp access token mới. Với rotation, điều tra việc sử dụng lại refresh token cũ.
- **Phiên ứng dụng và phiên IdP:** xóa hoặc chấm dứt phiên bị ảnh hưởng theo chính sách. Xóa phiên ứng dụng không nhất thiết thu hồi token, và thu hồi token không nhất thiết xóa mọi cookie phiên.

Nếu nghi ngờ access token hoặc refresh token bị lộ, phải xử lý chính token đó; chỉ xoay client secret có thể không đủ. Nếu client credential bị lộ, cần kiểm tra token mà kẻ tấn công có thể đã xin được và các API đã bị gọi bằng token đó.

### Bước 5: Tạo và triển khai credential thay thế

Tạo credential mới theo quy trình tin cậy, giới hạn quyền và phạm vi như trước hoặc hẹp hơn. Phân phối đến workload hợp lệ, cập nhật cấu hình, xác minh client authentication và hoạt động API. Với khóa ký hoặc chứng thư, xác minh AS đã nhận đúng khóa công khai/chứng thư mới trước khi chuyển toàn bộ lưu lượng.

Không tái sử dụng secret bị lộ hoặc chỉ đổi một vài ký tự. Không gửi credential mới qua chính kênh đã bị xâm phạm. Nếu pipeline hoặc secret manager bị xâm nhập, phải khôi phục niềm tin vào hệ thống phân phối credential trước khi phát hành credential thay thế.

### Bước 6: Điều tra và khôi phục

Rà soát log AS, token issuance, API access, audit secret manager, pipeline và các thay đổi client registration trong khoảng thời gian có thể bị phơi nhiễm. Xác định:

- Credential bị lộ ở đâu, từ khi nào và ai hoặc workload nào có thể truy cập.
- Có token nào được cấp bất thường, scope/audience nào bị sử dụng và API/tài nguyên nào bị truy cập.
- Có refresh token, phiên ứng dụng hoặc client khác bị ảnh hưởng do dùng chung credential hay không.
- Credential cũ đã bị từ chối ở tất cả endpoint/instance hay chưa.
- Có cần thông báo cho chủ dữ liệu, đội vận hành, bộ phận ứng phó sự cố hoặc bên liên quan theo chính sách hay không.

Chỉ khôi phục đầy đủ khi đã loại bỏ đường truy cập bị xâm phạm, credential mới hoạt động, credential cũ bị từ chối và việc giám sát tăng cường đã sẵn sàng.

### Bước 7: Rút kinh nghiệm và phòng tái diễn

Ghi lại dòng thời gian, phạm vi, nguyên nhân gốc, hành động thu hồi, token/phiên liên quan, ảnh hưởng và quyết định khôi phục. Cập nhật quyền truy cập secret manager, thời hạn credential, cảnh báo, hướng dẫn triển khai và quy trình ứng phó. Nếu credential bị lộ do một hệ thống dùng chung, hãy tách credential theo client và môi trường để giới hạn tác động lần sau.

## 8. Sơ đồ xử lý sự cố

```mermaid
flowchart TD
    A[Phát hiện hoặc nghi ngờ credential bị lộ] --> B[Phân loại credential, client và phạm vi]
    B --> C[Cô lập nguồn lộ và hạn chế sử dụng]
    C --> D[Thu hồi credential hoặc khóa client tại AS/PKI]
    D --> E[Đánh giá access token, refresh token và phiên]
    E --> F[Tạo credential mới và triển khai an toàn]
    F --> G[Kiểm tra credential mới hoạt động]
    G --> H[Xác nhận credential cũ bị từ chối]
    H --> I[Điều tra truy cập, khôi phục và cập nhật biện pháp phòng vệ]
```

Trong sự cố thực tế, các bước có thể diễn ra song song giữa đội IAM, vận hành, bảo mật và chủ dịch vụ. Cần có người điều phối, nhật ký hành động và quyết định rõ ràng để tránh nhiều nhóm thay đổi credential hoặc client registration đồng thời gây mất kiểm soát.

## 9. Những tình huống cần xử lý khác nhau

### `client_secret` bị commit lên repository

Giả sử một secret production xuất hiện trong repository nội bộ hoặc công khai. Việc xóa file hoặc viết lại commit không đủ vì secret có thể đã được sao chép, cache hoặc tải xuống. Cần:

1. Xác định client ID, môi trường, thời điểm commit và phạm vi truy cập repository.
2. Thu hồi secret tại AS hoặc thay bằng secret mới theo quy trình có kiểm soát.
3. Kiểm tra token issuance và API access trong thời gian secret có thể bị lộ.
4. Xóa secret khỏi lịch sử/release artifact theo quy trình quản trị repository, đồng thời rà soát bản sao và log.
5. Chuyển secret sang secret manager, bổ sung secret scanning và ngăn pipeline phát hành khi phát hiện credential.

### Private key ký client assertion bị lấy cắp

Nếu khóa riêng dùng cho `private_key_jwt` bị lấy cắp, kẻ tấn công có thể ký assertion giả mạo client trong phạm vi AS còn tin cậy khóa công khai đó. Cần gỡ khóa công khai tương ứng khỏi cấu hình tin cậy, phát hành cặp khóa mới, cập nhật `kid`, kiểm tra assertion và token được tạo trong thời gian phơi nhiễm. Đồng thời đánh giá quyền truy cập kho khóa hoặc dịch vụ ký để xác định liệu khóa khác có cùng nguy cơ hay không.

### Chứng thư mTLS sắp hết hạn hoặc bị xâm phạm

Nếu chỉ sắp hết hạn, có thể lên lịch gia hạn và triển khai chồng lấn để tránh gián đoạn. Nếu khóa riêng bị lộ hoặc chứng thư bị thu hồi, cần vô hiệu hóa chứng thư cũ và cập nhật trust theo quy trình PKI; việc chờ chứng thư hết hạn là không đủ.

### Secret nhúng trong SPA hoặc ứng dụng di động

Nếu một `client_secret` được nhúng trong mã JavaScript hoặc gói ứng dụng, hãy coi nó là đã có thể bị trích xuất. Thu hồi secret khỏi AS và cấu hình client thành public client nếu phù hợp. Dùng Authorization Code + PKCE, kiểm tra redirect URI, bảo vệ token và xem xét BFF cho ứng dụng web. Không phát hành một secret mới rồi nhúng lại vào bản build tiếp theo; điều đó chỉ lặp lại cùng lỗi kiến trúc.

### Refresh token bị lộ

Refresh token bị lộ cho phép kẻ khác có thể xin access token mới cho đến khi token bị thu hồi hoặc hết hiệu lực theo chính sách. Thu hồi token hoặc token family, điều tra việc rotation/reuse, xác minh client/device liên quan và yêu cầu xác thực lại khi cần. Đồng thời đánh giá access token đã được cấp từ refresh token đó; chúng có thể tiếp tục hợp lệ cho đến khi hết hạn nếu API không kiểm tra trạng thái trực tuyến.

## 10. Kiểm tra sau khi xoay hoặc thu hồi

Sau mỗi lần xoay credential hoặc xử lý sự cố, cần xác minh cả credential mới và credential cũ:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Client xác thực bằng credential mới | Thành công tại đúng token endpoint và đúng phương thức đã đăng ký |
| Yêu cầu với credential cũ | Bị AS từ chối sau thời điểm thu hồi |
| Scope và audience của token mới | Chỉ bao gồm quyền và resource cần thiết |
| API xác minh access token | Đúng issuer, audience, chữ ký/introspection, thời hạn và quyền |
| Refresh token cũ hoặc token family bị thu hồi | Không thể tiếp tục cấp token mới |
| Các instance, job và môi trường | Đều dùng credential đúng môi trường; không còn tham chiếu credential cũ |
| Secret manager và audit | Quyền truy cập đúng, có log thay đổi và chủ sở hữu rõ ràng |
| Giám sát sau thay đổi | Không có lỗi xác thực hoặc lưu lượng bất thường chưa được giải thích |

Không kiểm tra bằng cách gửi credential thật vào ticket, chat hoặc lệnh có thể lưu lịch sử. Dùng môi trường thử nghiệm, kiểm tra trạng thái qua công cụ quản trị được phê duyệt và chỉ hiển thị kết quả đã làm sạch.

## 11. Nguyên tắc thiết kế để giảm tác động khi credential bị lộ

- **Một client, một credential riêng:** tránh chia sẻ secret giữa dịch vụ hoặc môi trường.
- **Quyền tối thiểu:** scope, audience và quyền API chỉ đáp ứng nhu cầu thực tế.
- **Thời hạn có giới hạn:** đặt thời hạn credential, token và phiên phù hợp; có cảnh báo trước khi hết hạn.
- **Có thể xoay mà không gián đoạn:** thử quy trình xoay định kỳ, quản lý giai đoạn chồng lấn và biết cách rollback an toàn.
- **Thu hồi được:** biết endpoint, quyền quản trị và chủ sở hữu có thể vô hiệu hóa credential, refresh token, client hoặc phiên.
- **Giữ bí mật ở đúng ranh giới:** confidential client giữ credential ở phía tin cậy; public client không chứa secret.
- **Theo dõi được:** audit việc đọc và thay đổi credential, token issuance và truy cập API nhưng không ghi giá trị bí mật.
- **Tách biệt token với client credential:** secret xác thực client tại AS; access token cấp quyền cho API; refresh token dùng xin token mới. Mỗi loại cần vòng đời và cách thu hồi riêng.

## 12. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** định nghĩa client, client authentication, token endpoint và các grant.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** mô tả xác thực client bằng mTLS và token ràng buộc chứng thư.
- **JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants – RFC 7523:** mô tả việc dùng JWT assertion cho xác thực client và authorization grant.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** các khuyến nghị bảo mật OAuth hiện đại.
- **OpenID Connect Core 1.0:** mô tả client OIDC, token và kiểm tra kết quả xác thực.

Khả năng tạo nhiều secret, xoay khóa, introspection, revocation và vô hiệu hóa client phụ thuộc AS và hạ tầng triển khai. Trước khi vận hành, cần xác minh chính xác hành vi của nhà cung cấp, thử quy trình trong môi trường không production và ghi rõ người chịu trách nhiệm cùng thời hạn xử lý sự cố.
