# Giới hạn dữ liệu cá nhân và quyền xem nhật ký

Nhật ký Keycloak giúp phát hiện lỗi đăng nhập, điều tra thay đổi quyền và nhận diện hành vi bất thường. Cũng chính nhật ký có thể tập trung username, email, địa chỉ IP, định danh người dùng, phiên và cấu hình bảo mật ở một nơi dễ tìm kiếm. Nếu ghi cả credential hoặc token, hệ thống quan sát còn có thể trở thành một đường truy cập trái phép vào nền tảng danh tính.

Mục tiêu không phải giữ mọi dữ liệu rồi chỉ khóa giao diện xem. Cần giới hạn dữ liệu từ lúc thu thập, bảo vệ các bản sao trong pipeline và cấp quyền xem theo công việc, realm, tenant và thời gian cần thiết. Bài học này trình bày cách làm đó cho Keycloak và các kho log, event, trace liên quan.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện dữ liệu trực tiếp, gián tiếp và bí mật xuất hiện trong các nguồn nhật ký.
- Thiết kế danh sách trường được giữ, trường phải loại và cách giả danh hóa phù hợp.
- Phân biệt quyền xem event trong Keycloak với quyền truy cập nền tảng log bên ngoài.
- Xây dựng quyền xem theo realm/tenant, mục đích công việc và thời gian.
- Quản lý thời gian lưu, export, backup và truy cập khẩn cấp.
- Kiểm thử việc phân quyền ở API, truy vấn, dashboard và đường xuất dữ liệu.

## 2. Xác định toàn bộ đường đi của dữ liệu

Nhật ký danh tính không chỉ nằm trong giao diện quản trị Keycloak.

```mermaid
flowchart LR
    K[Keycloak] --> E[User event và admin event]
    K --> R[Runtime log]
    P[Ingress hoặc reverse proxy] --> A[Access log]
    C[Ứng dụng và API] --> L[Log và trace tích hợp]
    E --> G[Collector hoặc pipeline]
    R --> G
    A --> G
    L --> G
    G --> S[Kho log và SIEM]
    G --> T[Kho trace]
    S --> D[Dashboard, tìm kiếm và cảnh báo]
    S --> X[Export, báo cáo và backup]
    T --> X
```

Một trường đã được che trong Keycloak vẫn có thể bị lộ ở proxy hoặc ứng dụng. Ví dụ:

- Authorization code xuất hiện trong query string callback mà access log ghi nguyên văn.
- Authorization header bị HTTP client instrumentation đưa vào trace.
- Email nằm trong chi tiết user event hoặc request quản trị.
- Admin event lưu biểu diễn tài nguyên chứa nhiều thuộc tính người dùng.
- Cảnh báo gửi nguyên một bản ghi nhạy cảm tới kênh có nhiều người đọc.
- Người điều tra export kết quả về máy cá nhân rồi chia sẻ ngoài phạm vi ban đầu.

Vì vậy, chính sách phải bao phủ các nguồn, nơi trung chuyển, kho lưu, công cụ đọc và bản sao xuất ra.

## 3. Phân loại dữ liệu trước khi quyết định giữ

### 3.1 Không chỉ email mới có thể nhận diện người dùng

| Nhóm | Ví dụ trong hệ thống danh tính | Cách đánh giá ban đầu |
|---|---|---|
| Định danh trực tiếp | Email, số điện thoại, username có tên thật | Giữ khi có mục đích rõ; hạn chế người đọc |
| Định danh gián tiếp | User ID, session reference, IP, trace ID liên kết hành vi | Vẫn có thể nhận diện hoặc theo dõi; cần bảo vệ |
| Ngữ cảnh bảo mật | Realm, client, role, group, flow, thiết bị | Có thể tiết lộ tổ chức, quyền và hành vi |
| Nội dung người dùng | Thuộc tính hồ sơ, giá trị form, tên hiển thị | Không thu toàn bộ chỉ để thuận tiện |
| Vật liệu bí mật | Password, OTP, secret, token, code, cookie | Loại khỏi log thông thường |
| Dữ liệu vận hành | Thời gian, node, phiên bản, giai đoạn, nhóm lỗi | Thường hữu ích nhưng vẫn cần xét ngữ cảnh |

Realm hoặc client name cũng có thể chứa tên khách hàng hay người dùng nếu tổ chức đặt tên như vậy. Không tự coi mọi metadata kỹ thuật là công khai.

Một trace ID ngẫu nhiên không chứa tên người dùng, nhưng nếu nó nối được nhiều thao tác của một tài khoản, nó vẫn có giá trị liên kết hành vi. Bảo vệ nó theo mục đích và quyền truy cập thực tế.

### 3.2 Những dữ liệu cần loại khỏi đường quan sát thông thường

- Mật khẩu, OTP, recovery code và secret của authenticator.
- Access token, ID token, refresh token và assertion SAML.
- Authorization header, client secret và credential của nguồn danh tính.
- Authorization code, code verifier và cookie phiên.
- Request/response body chứa credential hoặc dữ liệu hồ sơ không cần thiết.
- URL, query string hoặc referrer có thể mang code, trạng thái hoặc dữ liệu cá nhân.
- Khóa riêng và mật khẩu mở keystore.
- Dữ liệu giải mã token hoặc credential được đưa vào thông báo lỗi tùy chỉnh.

Base64 hoặc giải mã JWT không làm dữ liệu mất tính nhạy cảm. Mã hóa một file log có credential cũng không biến việc ghi credential thành thiết kế đúng; người có quyền mở file vẫn có thể dùng chúng.

## 4. Tối thiểu hóa theo câu hỏi cần trả lời

### 4.1 Bắt đầu từ mục đích

Ví dụ, để trả lời “client nào có code exchange lỗi sau triển khai?”, thường cần thời gian, realm/client, giai đoạn, kết quả, nhóm lỗi và phiên bản. Không cần password, token hoặc toàn bộ hồ sơ người dùng.

Để điều tra một tài khoản bị chiếm dụng, có thể cần định danh và IP chi tiết hơn trong khoảng thời gian xác định. Đây là phạm vi khác với dashboard vận hành thường ngày.

| Mục đích | Trường thường có ích | Trường không tự động cần |
|---|---|---|
| Theo dõi lỗi sau triển khai | Giai đoạn, nhóm lỗi, phiên bản, node, realm/client theo phạm vi | Email, token, nội dung form |
| Đo độ trễ | Thời gian, duration, route chuẩn hóa, phụ thuộc | Cookie, query đầy đủ, hồ sơ |
| Hỗ trợ một lần đăng nhập | Mã lần thử, thời gian, client, kết quả được chuẩn hóa | Credential và dữ liệu của mọi người dùng |
| Điều tra truy cập bất thường | Chủ thể phù hợp, IP theo policy, thời điểm, loại hành vi | Thu toàn bộ body của mọi request |
| Kiểm toán thay đổi quyền | Người thực hiện, đối tượng, loại thay đổi, thời gian, kết quả | Mọi thuộc tính không liên quan của đối tượng |

Danh sách trường cần được rà soát khi thêm flow, provider hoặc tích hợp mới. Những trường an toàn ở một endpoint có thể không an toàn ở endpoint khác.

### 4.2 Dùng danh sách cho phép

Thiết kế theo danh sách trường được phép giữ thường dễ kiểm soát hơn “ghi tất cả rồi tìm secret để xóa”. Một trường mới do nâng cấp thêm vào sẽ không tự được xuất ra ngoài.

Ví dụ **schema chính sách tự thiết kế**, không phải cấu hình Keycloak đọc trực tiếp:

```yaml
dataset: identity-events-normalized
allowed_fields:
  - occurred_at
  - event_type
  - stage
  - outcome
  - error_group
  - realm_reference
  - client_reference
  - node_reference
  - runtime_version
  - support_reference
conditional_fields:
  actor_reference: pseudonymize_and_restrict
  source_ip: restricted_short_retention
drop_categories:
  - credentials
  - tokens
  - session_cookies
  - raw_request_body
  - raw_response_body
  - unfiltered_query_string
```

Policy minh họa cần được ánh xạ sang pipeline cụ thể. Không chỉ ghi một file chính sách rồi cho rằng collector đã áp dụng nó.

### 4.3 Lọc càng sớm càng tốt

Ưu tiên ngăn dữ liệu nhạy cảm được ghi ở nguồn. Lọc thêm ở collector và kho lưu để phòng vệ, nhưng dữ liệu đã ghi vào file cục bộ hoặc stdout có thể đã được agent khác sao chép trước khi collector trung tâm lọc.

Với URL, có thể giữ route/path chuẩn hóa và những tham số đã được cho phép rõ ràng. Với header, giữ metadata cần thiết thay vì toàn bộ tập header.

Lỗi nội bộ và exception cũng cần kiểm tra: một thông báo tùy chỉnh có thể chèn request body hoặc giá trị người dùng vào message dù cấu hình access log đã an toàn.

### 4.4 Chuẩn hóa dữ liệu đầu vào

Username hoặc trường lỗi có thể do người gọi cung cấp. Giới hạn kích thước, xử lý ký tự điều khiển và sử dụng định dạng log cấu trúc phù hợp để tránh log injection hoặc phá dòng.

Việc chuẩn hóa phải giữ ý nghĩa điều tra cần thiết nhưng không tạo thêm bản sao thô không kiểm soát. Nếu có nhu cầu giữ artifact đặc biệt cho một vụ việc, đặt nó ở kho điều tra riêng theo phạm vi đã định.

## 5. Che, băm, giả danh hóa và ẩn danh khác nhau

### 5.1 Che hiển thị không bảo vệ bản gốc

Dashboard hiển thị `a***@example.test` có thể hữu ích cho hỗ trợ, nhưng nếu API tìm kiếm vẫn trả email đầy đủ hoặc export chứa bản gốc, quyền truy cập dữ liệu chưa thực sự được giới hạn.

Che dữ liệu phải được áp dụng ở lớp phù hợp với mục tiêu. Khi mục tiêu là người xem không nhận được trường gốc, server phải thực thi việc đó cho cả giao diện và API.

### 5.2 Băm thông thường có giới hạn

Email, số điện thoại và username thường có không gian giá trị có thể đoán. Một hash không có khóa có thể bị đối chiếu bằng danh sách giá trị dự đoán.

Đối với nhu cầu liên kết một chủ thể mà không hiển thị ID gốc, có thể dùng giả danh hóa có khóa hoặc một dịch vụ ánh xạ được kiểm soát. Ví dụ khái niệm:

```text
actor_reference =
    keyed_pseudonym(
        protected_key,
        environment || realm_identifier || stable_subject_identifier
    )
```

Đây là mô tả thiết kế. Dùng thư viện và cơ chế quản lý khóa phù hợp; không đặt khóa trong log hoặc repository cấu hình công khai.

Kết hợp môi trường và realm giúp tránh nối nhầm hai chủ thể có cùng ID ở hai phạm vi. Việc dùng chung hay tách khóa giữa tenant và các giai đoạn thời gian phải được quyết định theo nhu cầu điều tra và giới hạn liên kết.

### 5.3 Giả danh hóa vẫn cho phép theo dõi hành vi

Một mã ổn định giúp nối nhiều sự kiện của cùng chủ thể. Vì thế, nó vẫn cần quyền truy cập, thời gian lưu và giới hạn mục đích.

Nếu có bảng ánh xạ hoặc dịch vụ tra ngược, quyền dùng nó nên tách khỏi quyền đọc log thường ngày. Việc mở danh tính phải gắn với công việc cụ thể và được ghi nhận.

Xoay khóa giả danh hóa có thể hạn chế khả năng liên kết dài hạn, nhưng cũng ảnh hưởng truy vấn lịch sử. Cần quản lý phiên bản và cách điều tra qua các giai đoạn, thay vì đổi khóa tùy ý rồi mất liên kết cần thiết.

### 5.4 IP và dữ liệu tổng hợp

Có thể lưu IP đầy đủ ở tập hạn chế trong thời gian ngắn rồi chuyển sang dữ liệu thô hơn hoặc thống kê, nếu đáp ứng mục đích vận hành. Việc cắt bớt địa chỉ không tự bảo đảm dữ liệu đã không thể nhận diện, nhất là khi kết hợp nhiều thuộc tính.

Dữ liệu tổng hợp theo nhóm quá nhỏ cũng có thể tiết lộ một người dùng hoặc tenant. Khi chia sẻ báo cáo rộng, cần đánh giá kích thước nhóm, độ chi tiết thời gian và khả năng nối với nguồn khác.

Không gọi dữ liệu là “ẩn danh” chỉ vì đã thay email bằng một chuỗi hash.

## 6. Quyền xem trong Keycloak và ngoài Keycloak là hai miền riêng

### 6.1 Quyền xem event của realm

Trong các phiên bản dùng mô hình quyền quản trị `realm-management`, `view-events` là một quyền liên quan đến tác vụ xem sự kiện. Cần kiểm chứng phạm vi thực tế trên phiên bản và giao diện/API đang sử dụng, bao gồm loại sự kiện người đọc có thể xem.

Không cấp một tập quyền quản trị rộng chỉ để người hỗ trợ xem lịch sử đăng nhập. Quyền xem sự kiện khác quyền thay đổi cấu hình lưu event, thay đổi người dùng, sửa client hoặc quản trị realm.

Một tài khoản ở realm mục tiêu, tài khoản quản trị trung tâm và tài khoản có quyền trên nhiều realm có thể có phạm vi rất khác nhau. Phải kiểm tra quyền hiệu lực của chủ thể cụ thể thay vì chỉ nhìn tên role.

### 6.2 Quyền không tự đi theo bản sao

Khi event được đưa vào kho log hoặc SIEM, quyền của Keycloak không tự bảo vệ bản sao đó. Nền tảng ngoài cần cơ chế xác thực và phân quyền riêng.

Ví dụ, một người chỉ có quyền xem event của realm A trong Keycloak vẫn có thể đọc mọi realm nếu được cấp role tìm kiếm toàn bộ index ở kho log. Ngược lại, việc thu hồi role ở Keycloak chưa chắc thu hồi phiên đăng nhập hoặc quyền đã cấp riêng ở công cụ quan sát.

Cần quản lý vòng đời quyền cho cả hai miền, bao gồm nghỉ việc, đổi vai trò, hết nhiệm vụ và thu hồi truy cập khẩn cấp.

### 6.3 Quyền cấu hình và quyền đọc nên được tách

Các quyền cần đánh giá riêng gồm:

- Đọc dữ liệu vận hành tổng hợp.
- Tìm kiếm event chi tiết.
- Xem định danh gốc hoặc IP đầy đủ.
- Export kết quả.
- Dùng dịch vụ mở danh tính từ mã giả.
- Thay đổi pipeline, bộ lọc và retention.
- Xóa dữ liệu hoặc thay đổi chính sách bất biến.
- Quản trị tài khoản, khóa và kho lưu.

Người sửa pipeline có thể vô tình hoặc cố ý làm lộ dữ liệu dù không có quyền đọc hiện tại. Người xóa log có thể ảnh hưởng điều tra. Không xem đây chỉ là các biến thể của quyền “viewer”.

## 7. Thiết kế quyền theo công việc và phạm vi

### 7.1 Ma trận quyền minh họa

| Nhóm công việc | Phạm vi dữ liệu mặc định | Hạn chế cần giữ |
|---|---|---|
| Vận hành dịch vụ | Metrics và event đã chuẩn hóa theo hệ thống phụ trách | Không mặc định xem credential, định danh đầy đủ hoặc mọi tenant |
| Hỗ trợ người dùng | Sự kiện của vụ việc/realm được giao và trường tối thiểu | Không tìm kiếm toàn bộ lịch sử mọi người dùng |
| Đội an ninh điều tra | Dữ liệu chi tiết cần cho vụ việc trong khoảng thời gian xác định | Có mục đích, giới hạn phạm vi và ghi nhận truy cập |
| Quản trị tenant | Dữ liệu được phép của tenant đó | Không suy ra dữ liệu tenant khác qua tìm kiếm hoặc tổng hợp |
| Kiểm toán | Bản ghi và khoảng thời gian theo nhiệm vụ | Quyền đọc, kiểm soát export và dữ liệu không liên quan |
| Quản trị nền tảng log | Chức năng vận hành kho lưu theo nhiệm vụ | Tách quyền nội dung/khóa khi có thể và giám sát quyền đặc biệt |

Đây là ma trận thiết kế, không phải các role có sẵn của Keycloak. Cần ánh xạ sang quyền thật của các công cụ đang dùng.

Một platform administrator có quyền rất cao có thể có khả năng vượt qua giới hạn giao diện hoặc đọc dữ liệu ở storage. Thiết kế cần thừa nhận giới hạn này, giảm số người có quyền đó, tách khóa khi phù hợp và tăng kiểm toán. Không tuyên bố rằng một bộ lọc dashboard bảo vệ dữ liệu trước mọi quản trị viên hạ tầng.

### 7.2 Realm không luôn bằng tenant

Nếu mỗi tenant có realm riêng, realm thường là một ranh giới phân vùng dễ áp dụng hơn. Tuy nhiên, tài khoản quản trị trung tâm hoặc pipeline chung vẫn có thể tạo đường truy cập xuyên realm.

Nếu nhiều tenant dùng chung realm, lọc theo realm chưa đủ. Client cũng không luôn tương đương tenant vì một client có thể phục vụ nhiều tenant và một hành trình có thể liên quan tài nguyên chung.

Tenant reference dùng cho phân quyền phải lấy từ ánh xạ hoặc ngữ cảnh được tin cậy. Không dùng một trường do người gọi tự gửi, một query parameter hoặc một thuộc tính chưa kiểm chứng làm căn cứ duy nhất để cho phép đọc log.

### 7.3 Thực thi ở phía máy chủ

Luồng đọc dữ liệu cần kiểm soát:

```mermaid
flowchart TD
    U[Người đọc đã xác thực] --> P[Kiểm tra quyền hiện tại và phạm vi công việc]
    P --> Q[Áp ràng buộc realm hoặc tenant ở phía máy chủ]
    Q --> F[Giới hạn trường và khoảng thời gian]
    F --> S[Thực thi truy vấn với quyền kho lưu phù hợp]
    S --> R[Lọc kết quả và kiểm soát export]
    R --> A[Ghi nhận việc đọc dữ liệu]
```

Bộ lọc trong URL dashboard không phải ranh giới phân quyền. Người dùng có thể sửa URL, gọi API, dùng công cụ truy vấn hoặc mở dashboard khác.

Áp dụng giới hạn tương ứng ở query service và kho lưu theo khả năng nền tảng. Nếu kho log không thực thi tốt giới hạn theo bản ghi/trường, có thể cần tách tập dữ liệu, index, data stream hoặc tài khoản truy cập.

Chọn cách tách dựa trên khả năng bảo vệ và vận hành, không mặc định một index chung luôn an toàn hoặc một index cho mỗi tenant luôn là lựa chọn tối ưu.

### 7.4 Những đường dễ bị bỏ sót

Kiểm tra cả:

- Tự động hoàn thành giá trị khi gõ truy vấn.
- Danh sách realm/client hoặc số lượng bản ghi.
- Thống kê toàn cục và biểu đồ so sánh.
- Download, CSV export và API tìm kiếm.
- Link chia sẻ dashboard hoặc snapshot.
- Email, chat, webhook nhận cảnh báo.
- Báo cáo được tạo bằng tài khoản dịch vụ có quyền rộng.
- Cache kết quả tìm kiếm sau khi người đọc bị thu hồi quyền.

Một người có thể không xem được nội dung event của tenant khác nhưng vẫn suy ra hoạt động qua số lượng kết quả hoặc tên client xuất hiện trong gợi ý tìm kiếm.

## 8. Truy cập dữ liệu chi tiết khi có vụ việc

### 8.1 Truy cập theo thời gian và mục đích

Trong điều tra, người có nhiệm vụ có thể cần phạm vi rộng hơn thường ngày. Cấp quyền theo:

- Mã vụ việc hoặc mục đích công việc.
- Dataset, realm/tenant và nhóm trường.
- Khoảng thời gian sự kiện cần đọc.
- Thời gian quyền có hiệu lực.
- Người hoặc vai trò chịu trách nhiệm.
- Quyền export nếu thực sự cần.

Đây là thiết kế kiểm soát vận hành, không phải yêu cầu mọi lần xem dashboard đều phải xin lại quyền. Các nhiệm vụ thường xuyên nên có quyền ổn định tối thiểu; phần mở rộng nhạy cảm cần được quản lý theo mức rủi ro.

### 8.2 Truy cập khẩn cấp

Cần một đường truy cập khẩn cấp có thể dùng khi hệ thống danh tính hoặc tích hợp SSO bị lỗi. Quyền này phải có phạm vi rõ, thời hạn, bảo vệ credential và audit phù hợp.

Một tài khoản khẩn cấp tồn tại nhưng không thể lấy credential khi Keycloak hỏng không đáp ứng mục đích. Ngược lại, một tài khoản không hết hạn được chia sẻ rộng để “phòng khi cần” tạo ra quyền khó kiểm soát.

Sau sử dụng, xác nhận quyền mở rộng đã bị thu hồi, phiên hoặc thông tin truy cập liên quan được xử lý và những export phát sinh đã được đưa vào quản lý.

### 8.3 Ghi nhận người xem nhật ký

Nhật ký truy cập kho log nên cho biết ai đọc dataset nào, khi nào, phạm vi truy vấn hoặc mục đích, thao tác export và kết quả. Không nhất thiết lưu nguyên query nếu query chứa email hoặc thông tin cá nhân; có thể lưu dạng chuẩn hóa và tham chiếu an toàn theo thiết kế.

Người đọc event nhạy cảm không nên tùy ý xóa audit về việc đọc đó. Kho audit cần quyền bảo vệ tương ứng và giám sát truy cập đặc biệt.

Kiểm toán việc đọc log không thay thế phân quyền: phát hiện sau khi dữ liệu đã bị lấy vẫn có chi phí và tác động.

## 9. Retention phải theo dataset và bản sao

### 9.1 Không dùng một thời hạn cho mọi dữ liệu

Dữ liệu chi tiết, dữ liệu đã chuẩn hóa và thống kê có mục đích khác nhau. Có thể thiết kế vòng đời khác nhau theo nhu cầu điều tra, yêu cầu tổ chức và nghĩa vụ áp dụng.

Ví dụ giả định để minh họa cách phân lớp:

| Dataset | Thời gian minh họa | Người được đọc |
|---|---:|---|
| Event có IP đầy đủ phục vụ điều tra gần | 7 ngày | Nhóm điều tra được giới hạn |
| Event chuẩn hóa có mã chủ thể giả danh | 30 ngày | Đội vận hành theo phạm vi |
| Thống kê đã đánh giá nguy cơ nhận diện | 90 ngày | Nhóm cần báo cáo xu hướng |

Các con số trên không phải thời hạn mặc định của Keycloak hoặc khuyến nghị áp dụng cho mọi tổ chức. Phải đặt thời gian dựa trên mục đích và yêu cầu cụ thể, đồng thời kiểm tra khối lượng và khả năng phục hồi.

### 9.2 Hết hạn ở Keycloak không xóa bản ngoài

Chính sách hết hạn user event trong realm, nếu dùng, không tự động xóa dữ liệu ở:

- Kho log tập trung và SIEM.
- Trace backend.
- Object storage.
- Search cache hoặc dashboard snapshot.
- Export của người điều tra.
- Backup và bản sao phục hồi.
- Kênh cảnh báo hoặc hệ thống ticket.

Lập danh mục nơi đến và xác định cơ chế hết hạn thực tế cho từng nơi. Kiểm tra bằng dữ liệu thử đã đánh dấu, không chỉ đọc cấu hình.

### 9.3 Backup và kho bất biến

Kho bất biến giúp bảo vệ bằng chứng khỏi sửa/xóa, nhưng có thể làm việc xóa chọn lọc từng bản ghi phức tạp. Thời gian giữ phải được thiết kế trước và phù hợp yêu cầu dữ liệu.

Không hứa rằng xóa ở hệ thống chính sẽ lập tức xóa mọi backup. Cần biết bản sao nào vẫn tồn tại, bị giới hạn truy cập ra sao, khi nào hết hạn và khi phục hồi phải áp dụng lại chính sách nào.

Xóa khóa mã hóa có thể làm một tập dữ liệu không đọc được trong một số thiết kế, nhưng không tự đem lại khả năng xóa chọn lọc một người dùng nếu mọi dữ liệu dùng chung khóa. Cũng cần kiểm kê bản sao khóa và dữ liệu đã export.

### 9.4 Dữ liệu giữ phục vụ vụ việc

Khi một phần dữ liệu cần được giữ theo quy trình điều tra, tạo phạm vi và nơi lưu riêng có chủ sở hữu, lý do, quyền đọc và ngày rà soát. Không âm thầm tắt retention của toàn bộ kho log vì một vụ việc.

Khi kết thúc, xử lý dữ liệu theo policy đã chốt và ghi nhận kết quả. Các yêu cầu lưu hoặc xóa cụ thể cần được đối chiếu với quy định thực sự áp dụng cho tổ chức, thay vì tự suy từ một mốc thời gian chung.

## 10. Export, cảnh báo và chia sẻ

### 10.1 Export là một lần cấp bản sao dữ liệu

Quyền xem không tự đồng nghĩa quyền tải xuống hàng loạt. Export có thể mất các bộ lọc hoặc kiểm soát của hệ thống nguồn sau khi file được mở bằng công cụ khác.

Giới hạn:

- Số bản ghi và khoảng thời gian.
- Những trường được xuất.
- Người và nơi nhận.
- Thời hạn tồn tại.
- Phương thức lưu và truyền.
- Audit của lần xuất.

Bản export cần tiếp tục áp dụng phạm vi realm/tenant của người yêu cầu. Tài khoản dịch vụ tạo báo cáo không được bỏ qua giới hạn của người nhận chỉ vì nó có quyền đọc rộng.

### 10.2 Cảnh báo nên mang dữ liệu tối thiểu

Một cảnh báo có thể chứa nhóm lỗi, phạm vi dịch vụ, thời gian và link tới giao diện yêu cầu xác thực. Không cần chèn toàn bộ event với IP, email và chi tiết phiên vào kênh chung.

Link đến dữ liệu cũng cần quyền đọc; việc biết URL hoặc mã hỗ trợ không phải quyền truy cập. Link chia sẻ có khả năng mở dữ liệu cần thời hạn và chính sách tương ứng.

Hệ thống ticket hoặc chat có retention và nhóm người đọc riêng. Một sự kiện được bảo vệ tốt trong SIEM có thể bị lộ nếu nội dung cảnh báo được sao chép nguyên sang nơi khác.

### 10.3 Hỗ trợ người dùng

Có thể cung cấp một mã hỗ trợ không mang bí mật để người dùng báo lỗi. Người hỗ trợ dùng mã đó tra cứu trong phạm vi quyền của mình.

Không yêu cầu người dùng gửi password, OTP hoặc token để “tìm log chính xác”. Nếu cần ảnh chụp, cần hướng dẫn tránh phần URL, cookie hoặc nội dung có credential; bản thân công cụ hỗ trợ cũng nên có cơ chế hạn chế dữ liệu nhạy cảm.

## 11. Kiểm thử quyền xem và tối thiểu hóa

### 11.1 Bộ kiểm thử truy cập

Dùng tài khoản thử có quyền khác nhau và dữ liệu thử của ít nhất hai realm/tenant:

| Ca kiểm thử | Kết quả cần có |
|---|---|
| Viewer của realm A tìm realm B | Không nhận dữ liệu ngoài phạm vi |
| Người xem thay tham số dashboard | Server vẫn áp dụng quyền |
| Gọi API trực tiếp thay vì UI | Cùng giới hạn dữ liệu và trường |
| Export kết quả | Giữ nguyên giới hạn và quyền export |
| Xem gợi ý truy vấn/thống kê | Không lộ tên hoặc hoạt động ngoài phạm vi |
| Quyền mở rộng hết hạn | Không còn đọc hoặc export theo quyền cũ |
| Thu hồi quyền khi còn phiên mở | Hành vi thu hồi đáp ứng policy đã định |
| Dùng link chia sẻ bằng tài khoản khác | Phải vượt qua kiểm tra quyền tương ứng |
| Viewer thử sửa retention hoặc xóa log | Bị từ chối |
| Người đọc log thử xóa audit đọc log | Không được vượt quyền |

Kiểm tra ở phía máy chủ và nơi lưu thực tế. Một ảnh chụp menu đã ẩn không đủ chứng minh người dùng không thể gọi API.

### 11.2 Bộ kiểm thử dữ liệu

Trong môi trường kiểm soát, dùng marker không phải secret thật để kiểm tra:

- Query string callback có bị ghi nguyên không.
- Header/body có được lọc ở source và collector không.
- Exception tùy chỉnh có đưa giá trị form vào message không.
- Admin event representation có chứa những trường không cần thiết không.
- Trace có ghi request/response của token endpoint không.
- Alert và export có giữ trường đã bị cấm không.
- Dữ liệu hết hạn có thực sự biến mất khỏi các tập cần xóa không.
- Pipeline có xử lý trường mới sau nâng cấp theo danh sách cho phép không.

Không dùng password hoặc token sản xuất thật để kiểm tra bộ lọc. Marker mô phỏng giúp phát hiện rò rỉ mà không tự tạo sự cố credential.

### 11.3 Rà soát định kỳ và sau thay đổi

Kiểm tra lại khi nâng cấp Keycloak, thay listener, bật debug, thêm provider, đổi collector, thêm dashboard hoặc thay hệ thống cảnh báo. Những thay đổi này có thể làm xuất hiện trường mới hoặc đường xuất mới.

Định kỳ rà quyền theo vai trò hiện tại, chủ sở hữu dataset và các quyền khẩn cấp chưa đóng. Không giữ quyền lịch sử chỉ vì tài khoản vẫn còn tồn tại.

## 12. Xử lý khi phát hiện secret đã vào log

Một chuỗi token trong log không chỉ là vấn đề “quá nhiều dữ liệu”. Nó có thể là credential đã bị lộ.

Quy trình cần xử lý cả nguồn phát và những bản sao:

1. Ngăn việc ghi tiếp ở nơi phát sinh và pipeline.
2. Giới hạn truy cập những dataset bị ảnh hưởng.
3. Xác định loại secret, phạm vi thời gian và nơi đã sao chép/xuất/cảnh báo.
4. Thực hiện xoay, thu hồi hoặc biện pháp ứng phó phù hợp với loại credential.
5. Xử lý các bản sao theo quy trình và yêu cầu giữ bằng chứng.
6. Xác minh cấu hình lọc đã hoạt động bằng dữ liệu thử an toàn.
7. Rà lại người có khả năng truy cập và audit liên quan.

Xóa dòng log không làm token hoặc secret tự mất hiệu lực. Với access token được API xác minh tại chỗ, hiệu lực còn phụ thuộc thời hạn và cơ chế thu hồi/kiểm tra của kiến trúc. Cần phối hợp đúng nơi tiêu thụ token.

Không giữ nguyên credential thô trong ticket để “làm bằng chứng” nếu không cần thiết. Lưu dấu vết điều tra tối thiểu trong nơi được kiểm soát.

## 13. Tình huống thực tế

Một nền tảng dùng ba realm cho ba nhóm khách hàng. Keycloak cấp quyền xem event theo realm, nhưng pipeline đưa mọi event vào một index chung. Dashboard hỗ trợ chỉ có bộ lọc realm trong URL.

Một nhân viên hỗ trợ đổi tham số URL và thấy username, IP của realm khác. Khi export, file còn có thêm trường mà dashboard đã che. Vấn đề nằm ở quyền kho log và đường export, dù quyền trong Keycloak ban đầu được cấp đúng.

Thiết kế được sửa bằng cách thực thi phạm vi realm ở query service/kho lưu, giới hạn trường ở phía máy chủ, tách quyền export và thử bằng tài khoản của từng realm. Nhóm hỗ trợ thường ngày dùng mã chủ thể giả danh và mã hỗ trợ; danh tính chi tiết chỉ mở trong nhiệm vụ phù hợp.

Sau đó đội vận hành phát hiện access log của callback vẫn chứa authorization code. Họ sửa cấu hình ở proxy và ứng dụng, kiểm kê bản sao, đánh giá credential đã lộ và dùng marker kiểm thử để xác nhận query nhạy cảm không còn được ghi.

Hai vấn đề độc lập cần hai lớp xử lý: giới hạn dữ liệu được thu và giới hạn người được đọc dữ liệu còn lại.

## 14. Bài tập áp dụng

Thiết kế chính sách nhật ký cho một hệ thống Keycloak có hai realm riêng và một realm dùng chung nhiều tenant. Dữ liệu được đưa tới SIEM, trace backend và hệ thống cảnh báo.

Chuẩn bị:

1. Bảng nguồn dữ liệu, trường nhạy cảm và nơi bản sao có thể xuất hiện.
2. Danh sách trường được phép giữ cho vận hành thường ngày.
3. Cách giả danh hóa chủ thể và quyền mở danh tính khi cần.
4. Ma trận quyền cho vận hành, hỗ trợ, tenant owner và điều tra an ninh.
5. Ranh giới tenant đáng tin trong realm dùng chung.
6. Vòng đời của dữ liệu chi tiết, dữ liệu chuẩn hóa, export và backup.
7. Bộ thử UI/API/export/link chia sẻ và quyền hết hạn.
8. Kế hoạch xử lý nếu refresh token xuất hiện trong trace.

Một thiết kế đạt yêu cầu phải trả lời được dữ liệu nào được giữ, giữ vì mục đích gì, ai thực sự có thể đọc qua từng đường và khi nào dữ liệu hoặc quyền truy cập hết hiệu lực. Các câu trả lời này phải được kiểm chứng bằng hành vi hệ thống, không chỉ bằng nhãn “viewer” hoặc một dashboard đã che email.


