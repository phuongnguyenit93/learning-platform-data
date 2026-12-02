# Keycloak server, cơ sở dữ liệu và lớp bộ nhớ đệm

Một hệ thống Keycloak thường gồm ba thành phần phối hợp: Keycloak server xử lý nghiệp vụ danh tính và giao thức đăng nhập, cơ sở dữ liệu lưu trạng thái bền vững, còn lớp bộ nhớ đệm giảm độ trễ và hỗ trợ phối hợp giữa các node. Hiểu ranh giới của ba thành phần giúp thiết kế triển khai có tính sẵn sàng cao, phân tích sự cố đăng nhập và tránh giả định rằng chỉ cần thêm nhiều server là hệ thống đã an toàn trước mọi lỗi.

Bài học tập trung vào kiến trúc quản lý danh tính dùng chung cho nhiều loại ứng dụng. Các nguyên tắc áp dụng cho ứng dụng web, ứng dụng di động, API và hệ thống liên kết danh tính mà không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Mô hình tổng thể

```mermaid
flowchart TB
    Browser[Trình duyệt hoặc ứng dụng di động]
    API[Ứng dụng và API nghiệp vụ]
    LB[Reverse proxy / Load balancer]
    KC1[Keycloak node A]
    KC2[Keycloak node B]
    DB[(Cơ sở dữ liệu dùng chung)]
    IDP[LDAP / Active Directory / Identity Provider]
    Browser -->|HTTPS: đăng nhập, đăng xuất| LB
    API -->|HTTPS: token, introspection hoặc quản trị| LB
    LB --> KC1
    LB --> KC2
    KC1 <-->|Giao tiếp cụm và cache| KC2
    KC1 --> DB
    KC2 --> DB
    KC1 --> IDP
    KC2 --> IDP
```

Trong mô hình này:

- Reverse proxy hoặc load balancer cung cấp điểm truy cập công khai và phân phối yêu cầu đến các node khỏe mạnh.
- Mỗi Keycloak node có thể phục vụ nhiều realm và client; realm không mặc nhiên tương ứng với một tiến trình hay một database riêng.
- Các node thuộc cùng một triển khai sử dụng cùng dữ liệu bền vững và cơ chế phối hợp cụm phù hợp với cấu hình triển khai.
- Dữ liệu cần tồn tại sau khi khởi động lại phải được lưu trong một thành phần bền vững, thường là database; không được suy rằng mọi trạng thái đều bền vững chỉ vì có nhiều node.
- LDAP hoặc một identity provider bên ngoài tạo thêm phụ thuộc trong các luồng sử dụng liên kết danh tính. Cache không tự loại bỏ phụ thuộc này.

Sơ đồ thể hiện một cụm trong một phạm vi triển khai. Thiết kế nhiều trung tâm dữ liệu có thêm yêu cầu về độ trễ, đồng bộ trạng thái, cơ sở dữ liệu và cách phục hồi; không thể suy rộng trực tiếp bằng cách nối các node qua mạng diện rộng.

## 2. Keycloak server chịu trách nhiệm gì?

Keycloak server là thành phần thực thi nghiệp vụ quản lý danh tính. Server tiếp nhận yêu cầu HTTP, xác định realm và client, chạy luồng xác thực, kiểm tra chính sách rồi tạo phản hồi theo giao thức tương ứng.

### 2.1. Các nhóm chức năng chính

| Nhóm chức năng | Ví dụ | Phụ thuộc trạng thái |
| --- | --- | --- |
| Xác thực người dùng | Mật khẩu, MFA, liên kết nhà cung cấp danh tính | Người dùng, credential, authentication flow, phiên đang đăng nhập |
| Cấp token và SSO | Authorization endpoint, token endpoint, đăng nhập giữa các client | Client, phiên người dùng, phiên client, khóa ký, chính sách |
| Quản trị danh tính | Tạo user, gán role, quản lý group, cấu hình realm | Cấu hình và dữ liệu bền vững trong database |
| Quản trị phiên | Liệt kê phiên, kết thúc phiên, xử lý refresh token | Trạng thái phiên theo chế độ lưu trữ được cấu hình |
| Liên kết danh tính | Truy vấn LDAP, chuyển hướng đến identity provider | Cấu hình cục bộ và tình trạng hệ thống bên ngoài |

Không phải mọi yêu cầu vào Keycloak đều tạo một lần truy vấn database giống nhau. Một yêu cầu có thể dùng nhiều dữ liệu đã cache; một yêu cầu khác cần ghi giao dịch, kiểm tra nguồn danh tính bên ngoài hoặc xử lý trạng thái phiên.

### 2.2. Tách vai trò xác thực và xử lý nghiệp vụ

Keycloak thường cấp bằng chứng danh tính để ứng dụng sử dụng. Ứng dụng và API vẫn chịu trách nhiệm thực thi chính sách truy cập tài nguyên nghiệp vụ theo thiết kế của mình.

Ví dụ, Keycloak xác thực một nhân viên và cấp token có role `invoice-reader`. API hóa đơn kiểm tra token rồi xác định nhân viên đó được đọc hóa đơn nào. Việc Keycloak có một role không tự tạo ra bộ lọc dữ liệu theo phòng ban trong API.

Với access token dạng JWT được xác minh cục bộ, API có thể kiểm tra chữ ký, issuer, audience và thời hạn mà không gọi Keycloak trên từng yêu cầu. Điều này giảm phụ thuộc thời gian thực của API vào cụm Keycloak. Ngược lại, các luồng lấy token mới, refresh hoặc introspection vẫn cần liên lạc với Keycloak.

## 3. Cơ sở dữ liệu là nền tảng lưu trữ bền vững

Database giữ những dữ liệu mà các node cần dùng chung và cần bảo toàn qua việc khởi động lại. Trong một cụm thông thường, không triển khai mỗi node với một database độc lập rồi kỳ vọng cache sẽ hợp nhất chúng thành một hệ thống nhất quán.

### 3.1. Những dữ liệu thường được lưu

Các nhóm dữ liệu bền vững bao gồm:

- Realm, client, cấu hình protocol, redirect URI và các chính sách liên quan.
- Người dùng cục bộ, thuộc tính người dùng, group, role và quan hệ gán quyền.
- Credential của người dùng do Keycloak quản lý. Mật khẩu được xử lý theo chính sách băm mật khẩu; không nên diễn đạt database này chỉ chứa dữ liệu cấu hình ít nhạy cảm.
- Cấu hình federation và liên kết với các identity provider.
- Cấu hình các luồng xác thực, chính sách phiên và các thành phần khác của realm.
- Những loại phiên, sự kiện hoặc trạng thái khác mà phiên bản và cấu hình đang sử dụng chọn lưu bền vững.

Thông tin khóa và bí mật có thể nằm trong database hoặc một kho bên ngoài tùy loại provider và cách cấu hình. Vì vậy, kiểm kê dữ liệu và kế hoạch phục hồi phải xét cả các kho khóa, secret và cấu hình triển khai bên ngoài database.

### 3.2. Dữ liệu người dùng liên kết không nhất thiết nằm toàn bộ trong database

Khi dùng LDAP hoặc một nguồn người dùng bên ngoài, Keycloak có thể lưu liên kết và một phần dữ liệu cục bộ, trong khi nguồn bên ngoài vẫn giữ vai trò quyết định đối với các thuộc tính hoặc credential nhất định. Hành vi cụ thể phụ thuộc chế độ import, mapper và cấu hình provider.

Do đó, câu “database Keycloak là nguồn dữ liệu chuẩn” phải được đặt trong phạm vi: database là nền tảng bền vững cho dữ liệu do triển khai Keycloak quản lý, không mặc nhiên thay thế mọi nguồn danh tính được liên kết.

### 3.3. Giao dịch và connection pool

Các thao tác thay đổi dữ liệu cần giao dịch database phù hợp. Khi một quản trị viên thay đổi group hoặc cấu hình client, thành công của thao tác không chỉ phụ thuộc CPU của Keycloak mà còn phụ thuộc khả năng lấy kết nối và thực hiện giao dịch.

Mỗi node thường duy trì một connection pool. Giới hạn kết nối phải được tính cho cả cụm:

```text
Tổng giới hạn pool của các node Keycloak
+ Kết nối dành cho vận hành và các thành phần khác
+ Khoảng dự phòng khi thay node hoặc triển khai thêm replica
<= Khả năng kết nối an toàn của database
```

Ví dụ, sáu node với pool tối đa 40 kết nối có thể tạo ra tối đa 240 kết nối từ Keycloak. Đây là giới hạn cấu hình cần dự trù, không có nghĩa database luôn nhận 240 kết nối đang chạy truy vấn đồng thời. Nếu database chỉ chịu được một mức thấp hơn, thêm replica có thể làm tình hình xấu đi.

Pool quá nhỏ làm yêu cầu chờ kết nối; pool quá lớn có thể gây tranh chấp tài nguyên ở database. Cần dựa vào số truy vấn đang thực thi, thời gian chờ pool, độ trễ giao dịch và năng lực database để điều chỉnh.

## 4. Lớp bộ nhớ đệm giải quyết vấn đề gì?

Cache giữ những dữ liệu cần truy cập nhanh và có cơ chế phối hợp thích hợp giữa các node. Keycloak sử dụng công nghệ cache dựa trên Infinispan trong kiến trúc của mình; các loại cache, vị trí lưu phiên và topology được hỗ trợ cần được đối chiếu với phiên bản đang triển khai.

Cache không có một ý nghĩa duy nhất. Có cache giữ bản sao của cấu hình đã lưu trong database, cache hỗ trợ quản lý phiên và cơ chế truyền thông tin vô hiệu hóa giữa các node. Không nên gộp tất cả thành một “Redis dùng chung” hoặc mặc định thay công nghệ cache bằng một sản phẩm khác.

### 4.1. Các nhóm dữ liệu cần phân biệt

| Nhóm | Vai trò kiến trúc | Hệ quả khi mất nội dung cache |
| --- | --- | --- |
| Cấu hình realm, client và dữ liệu người dùng được cache | Giảm số lần đọc nguồn bền vững hoặc nguồn liên kết | Có thể cần nạp lại; phụ thuộc tính sẵn sàng của nguồn và chính sách cache |
| Authentication session | Lưu trạng thái của quá trình đăng nhập chưa hoàn tất | Luồng đăng nhập đang diễn ra có thể phải bắt đầu lại |
| User session và client session | Hỗ trợ SSO, refresh và quản trị phiên | Hành vi phụ thuộc chế độ lưu phiên bền vững hay trong bộ nhớ |
| Thông tin phối hợp và invalidation | Thông báo dữ liệu đã thay đổi để node khác bỏ bản sao cũ | Nếu truyền thông gặp lỗi, có thể phát sinh dữ liệu cache cũ hoặc gián đoạn xử lý |
| Trạng thái bảo vệ và trạng thái tạm khác | Hỗ trợ các chức năng như kiểm soát đăng nhập hoặc xử lý luồng | Phải đánh giá theo chức năng; không được coi mọi dữ liệu tạm đều không quan trọng |

Bảng mô tả vai trò, không phải danh sách tên cache hay cam kết cấu hình mặc định của mọi phiên bản.

### 4.2. Cache hit và cache miss

Một lần đọc cấu hình có thể diễn ra như sau:

1. Node nhận yêu cầu và xác định dữ liệu cần dùng.
2. Node kiểm tra bản sao đang có trong cache.
3. Nếu có bản sao hợp lệ, node sử dụng dữ liệu đó.
4. Nếu không có, node đọc từ nguồn phù hợp, chẳng hạn database hoặc provider.
5. Dữ liệu được đưa vào cache theo chính sách áp dụng rồi phục vụ yêu cầu.

Cache hit giúp giảm độ trễ nhưng không bảo đảm toàn bộ luồng đăng nhập không cần database. Một yêu cầu có thể đọc cấu hình từ cache rồi vẫn ghi phiên hoặc thực hiện một giao dịch khác.

### 4.3. Cache cục bộ và cache phân tán

Cache cục bộ giữ dữ liệu trong một node. Khi dữ liệu nền thay đổi, các node khác cần nhận tín hiệu để bỏ hoặc cập nhật bản sao không còn hợp lệ.

Cache phân tán chia trách nhiệm lưu dữ liệu giữa các thành viên của cụm và có thể duy trì bản sao theo cấu hình. Không phải mọi node đều phải chứa toàn bộ dữ liệu. Vì vậy, node nhận HTTP request có thể cần liên lạc với node khác để xử lý trạng thái liên quan.

Số bản sao, khả năng chịu mất node và chi phí mạng có quan hệ với nhau. Tăng bản sao có thể tăng khả năng chịu lỗi, nhưng cũng tăng tài nguyên và lượng dữ liệu đồng bộ. Không nên tự chọn con số chỉ bằng cách nhìn số replica của dịch vụ.

## 5. Một luồng đăng nhập đi qua ba thành phần như thế nào?

Giả sử một cổng nhân viên dùng OpenID Connect Authorization Code Flow, có PKCE ở loại client cần sử dụng. Người dùng bắt đầu đăng nhập và có thể phải nhập thêm mã MFA.

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant A as Ứng dụng
    participant L as Load balancer
    participant K as Keycloak node
    participant C as Lớp cache / cụm
    participant D as Database hoặc nguồn danh tính
    U->>A: Truy cập chức năng cần đăng nhập
    A-->>U: Chuyển hướng đến authorization endpoint
    U->>L: Gửi yêu cầu đăng nhập
    L->>K: Chọn node khỏe mạnh
    K->>C: Đọc cấu hình và trạng thái đăng nhập
    opt Dữ liệu chưa có hoặc cần giao dịch
        K->>D: Đọc dữ liệu / xác minh qua provider / ghi trạng thái
        D-->>K: Kết quả
    end
    K-->>U: Yêu cầu xác thực theo flow
    U->>L: Hoàn thành bước xác thực
    L->>K: Chuyển tiếp yêu cầu
    K->>C: Truy cập hoặc cập nhật trạng thái phiên
    K-->>U: Chuyển hướng về ứng dụng kèm authorization code
    U->>A: Truy cập redirect URI
    A->>L: Đổi code lấy token theo loại client
    L->>K: Token request
    K-->>A: Token response
```

Đây là sơ đồ khái quát, không thể hiện mọi bước ghi database, tương tác MFA hoặc xác thực client. Với ứng dụng công khai như ứng dụng di động hay trình duyệt, token request có thể do chính ứng dụng gửi thay vì một backend.

Những điểm cần rút ra:

- Quá trình đăng nhập gồm nhiều HTTP request. Các request liên tiếp không nhất thiết đến cùng một node.
- Trạng thái đang đăng nhập phải có thể được xử lý theo topology cache đã thiết kế.
- Cấp token và refresh token có thể phát sinh tải ghi cũng như tải đọc.
- Sau khi có access token, API xác minh JWT cục bộ thường không cần lặp lại toàn bộ luồng này.

Với SAML, thông điệp và endpoint khác OIDC, nhưng server vẫn cần đọc cấu hình client, xác thực người dùng và xử lý trạng thái phiên. Nguyên tắc tách server, lưu trữ bền vững và trạng thái tạm vẫn hữu ích.

## 6. Tính nhất quán: thay đổi đã lưu chưa chắc mọi token đã thay đổi

Giả sử một quản trị viên xóa role `report-exporter` khỏi người dùng. Có ba lớp cần phân biệt:

1. **Dữ liệu bền vững:** quan hệ role đã được cập nhật thành công trong database.
2. **Bản sao trong cache:** các node cần loại bỏ dữ liệu cũ thông qua cơ chế cache và invalidation.
3. **Bằng chứng đã cấp:** access token đã phát hành trước thay đổi có thể vẫn chứa role cũ đến khi hết hạn, trừ khi hệ thống có cơ chế kiểm tra và thực thi thu hồi phù hợp.

Ngay cả khi cache đã nhất quán, một API chỉ xác minh JWT cục bộ cũng không tự biết rằng role trong database vừa bị xóa. Đây là khác biệt giữa cập nhật trạng thái danh tính và kiểm soát hiệu lực của token đã cấp.

Vì vậy, khi thiết kế thời gian thu hồi quyền, cần kết hợp thời hạn token, xử lý phiên, chính sách refresh và cách API kiểm tra quyền. Xóa cache đơn thuần không phải cơ chế thu hồi toàn bộ access token.

Không cập nhật trực tiếp bảng database để quản lý user hoặc client. Cách làm này có thể bỏ qua kiểm tra nghiệp vụ, quan hệ dữ liệu và cơ chế invalidation. Dùng giao diện quản trị hoặc API quản trị được hỗ trợ để thay đổi trạng thái.

## 7. Nhiều node và tính sẵn sàng cao

### 7.1. Điều kiện để một cụm phục vụ ổn định

Một triển khai nhiều node cần ít nhất các yếu tố sau:

- Load balancer chỉ chuyển yêu cầu đến node sẵn sàng phục vụ.
- Các node có cấu hình tương thích, cùng cơ sở dữ liệu và cùng nhận diện triển khai.
- Cơ chế khám phá thành viên và giao tiếp cụm hoạt động trong môi trường mạng thực tế.
- Database có khả năng chịu lỗi và có quy trình phục hồi được kiểm chứng.
- Đủ tài nguyên dự phòng để các node còn lại tiếp nhận tải khi một node mất.
- Cấu hình hostname, HTTPS và proxy nhất quán để redirect URI, issuer và cookie hoạt động đúng.

Một cụm ba node trước một database đơn lẻ vẫn có điểm lỗi tập trung ở tầng dữ liệu. Ngược lại, database có bản sao dự phòng nhưng mạng cụm bị chặn vẫn có thể làm việc xử lý phiên gặp sự cố.

### 7.2. Sticky session có ích nhưng không thay thế khả năng chịu lỗi

Sticky session giúp các request liên tiếp của một trình duyệt ưu tiên cùng node. Trong topology phù hợp, điều này có thể giảm truy cập cache qua mạng và cải thiện hiệu năng.

Tuy nhiên, load balancer vẫn cần chuyển lưu lượng sang node khỏe khác khi node cũ mất. Nếu trạng thái cần thiết không tồn tại ở nơi có thể tiếp cận được sau sự cố, sticky session không thể cứu luồng đó. Cần hiểu chính xác loại phiên nào được lưu bền vững và loại trạng thái nào chỉ tồn tại tạm thời.

### 7.3. Session bền vững và session trong bộ nhớ

Khả năng sống sót của phiên phụ thuộc chế độ lưu trữ, không chỉ số node:

- Khi một loại phiên được lưu bền vững và có thể khôi phục, việc mất bản sao cache không đồng nghĩa phiên đó đã bị xóa vĩnh viễn.
- Với trạng thái chỉ nằm trong bộ nhớ, mất tất cả bản sao tương ứng có thể làm mất trạng thái.
- Authentication session đang chạy có thể có vòng đời và cách bảo toàn khác user session đã hoàn tất đăng nhập.

Không suy rằng “database còn thì mọi màn hình đăng nhập đang mở đều tiếp tục được”, cũng không suy rằng “restart cụm sẽ luôn đăng xuất mọi người”. Phải kiểm tra phiên bản, cấu hình và từng loại phiên.

### 7.4. Khởi động lại và nâng cấp

Khi node mới khởi động, cache có thể chưa nóng và việc tham gia cụm cần thời gian. Mở lưu lượng quá sớm có thể làm tăng lỗi hoặc tải đột biến lên database.

Nâng cấp còn có thể liên quan schema database và tương thích giữa các node. Không mặc định mọi cặp phiên bản có thể chạy chung trong một lần rolling update. Quy trình cần theo đúng đường nâng cấp được hỗ trợ và có kế hoạch sao lưu, phục hồi tương thích.

## 8. Chẩn đoán theo ranh giới thành phần

| Triệu chứng | Giả thuyết nên kiểm tra | Bằng chứng hữu ích |
| --- | --- | --- |
| Đăng nhập chậm trên mọi node | Database chậm, pool cạn, provider bên ngoài chậm | Độ trễ truy vấn, thời gian chờ pool, độ trễ LDAP/IdP |
| Chỉ một node có lỗi tăng cao | Tài nguyên node, kết nối DB, cấu hình hoặc kết nối cụm của node đó | Tỷ lệ lỗi theo node, log, trạng thái thành viên, tài nguyên |
| Đổi node giữa luồng làm đăng nhập thất bại | Trạng thái authentication session hoặc giao tiếp cache không hoạt động đúng | Lỗi phiên không tồn tại, topology, lỗi truyền thông cụm |
| Sau restart, database chịu tải lớn | Cache lạnh, nhiều phiên hoặc cấu hình cần nạp lại | Cache miss, tốc độ truy vấn, độ trễ trong giai đoạn warm-up |
| Thêm node nhưng hiệu năng giảm | Tổng pool quá lớn, nghẽn DB hoặc tăng chi phí giao tiếp cache | Số kết nối, tải database, lưu lượng mạng, độ trễ cache |
| Đã bỏ role nhưng API vẫn cho phép | Access token cũ hoặc cơ chế kiểm tra quyền của API | Thời điểm cấp/hết hạn token, claim, phương thức xác minh |
| Đăng nhập mới lỗi nhưng một số API vẫn chạy | Keycloak hoặc một phụ thuộc đang lỗi; API còn token hợp lệ | Token endpoint, hạn token, loại kiểm tra của API |

Không kết luận “lỗi cache” chỉ từ việc đăng nhập không ổn định. Cần đối chiếu thời điểm, node, realm, luồng và phụ thuộc liên quan. Khi thu thập log, tránh ghi mật khẩu, mã OTP, authorization code hoặc token đầy đủ vào nhật ký.

Một bộ quan sát tối thiểu nên trả lời được:

- Yêu cầu đang lỗi ở endpoint nào và trên node nào?
- Thời gian chờ xảy ra ở HTTP, kết nối database, truy vấn hay provider bên ngoài?
- Thành viên cụm có thay đổi bất thường không?
- Có đợt restart, scale hoặc thay đổi cấu hình trùng thời điểm không?
- Tỷ lệ cache miss và độ trễ đọc nguồn có tăng cùng nhau không?

Chỉ số cụ thể và tên metric phụ thuộc phiên bản. Cần hiểu ý nghĩa đo lường trước khi đặt ngưỡng cảnh báo.

## 9. Bảo vệ từng tầng

Ba thành phần tạo thành một chuỗi tin cậy và đều có dữ liệu nhạy cảm.

### Keycloak server và cổng truy cập

Dùng HTTPS cho các kết nối cần bảo vệ, cấu hình hostname chính xác và chỉ tin các header do proxy hợp lệ cung cấp. Hạn chế quyền truy cập quản trị bằng các biện pháp phù hợp với tổ chức. Tài khoản quản trị và service account phải có quyền đúng nhu cầu.

### Database

Chỉ cho phép các nguồn mạng cần thiết kết nối vào database. Bảo vệ credential kết nối bằng cơ chế quản lý secret và phân quyền phù hợp. Tài khoản database phải đáp ứng yêu cầu vận hành và nâng cấp nhưng không được dùng chung một cách tùy tiện cho các ứng dụng khác.

Bảo vệ bản sao lưu như dữ liệu sản xuất. Bản sao chứa thông tin danh tính, cấu hình và dữ liệu nhạy cảm; việc có password hash không làm nó trở thành dữ liệu công khai.

### Cache và mạng cụm

Cache có thể chứa danh tính và trạng thái xác thực đang hoạt động. Giao tiếp cụm cần được giới hạn trong mạng được phép và được bảo vệ theo topology hỗ trợ. Không mở cổng cluster cho mạng công khai hoặc cho các workload không liên quan.

Không coi ranh giới realm là ranh giới vật lý của CPU, bộ nhớ hoặc database. Một realm có tải bất thường có thể ảnh hưởng realm khác trong cùng triển khai. Khi cần cách ly tài nguyên hoặc yêu cầu vận hành mạnh hơn, phải đánh giá tách triển khai, bên cạnh việc tách realm.

## 10. Ví dụ thiết kế: cổng nhân viên của doanh nghiệp

Doanh nghiệp có 8.000 nhân viên, giờ cao điểm là đầu ngày làm việc. Hệ thống dùng một realm nội bộ, nhiều client cho cổng nhân viên, hệ thống báo cáo và ứng dụng di động. Người dùng được liên kết với nguồn danh tính của doanh nghiệp.

Một thiết kế khởi đầu có thể gồm ba node Keycloak sau load balancer, database có cơ chế dự phòng và các kết nối cụm được giới hạn trong mạng nội bộ. Số node này chỉ là ví dụ; năng lực thực tế cần đo bằng tải đại diện cho hệ thống.

Các quyết định quan trọng gồm:

1. **Tính tải theo nghiệp vụ.** Đo đăng nhập có MFA, refresh token, truy cập quản trị và đợt đăng nhập tập trung; không chỉ đo một endpoint trả dữ liệu tĩnh.
2. **Dự trù khi mất node.** Hai node còn lại phải đáp ứng mức tải được cam kết nếu một node ngừng hoạt động.
3. **Dự trù database.** Tính tổng pool, độ trễ giao dịch và khả năng phục hồi sau failover.
4. **Kiểm tra nguồn danh tính.** LDAP hoặc IdP bên ngoài phải đủ năng lực và có chính sách phù hợp khi gián đoạn.
5. **Xác định hành vi phiên.** Ghi rõ loại phiên nào được lưu bền vững, có thể phục hồi đến đâu và luồng nào người dùng phải bắt đầu lại.
6. **Xác định thời gian thu hồi quyền.** Chọn thời hạn token và cách API thực thi quyền để đáp ứng yêu cầu tổ chức.

Một kịch bản diễn tập có giá trị là: trong khi người dùng đang đăng nhập và người khác đang refresh token, dừng một node; kiểm tra tỷ lệ thành công, thời gian phục hồi, lỗi luồng đang chạy và tải tăng trên database. Sau đó diễn tập database failover riêng để phân biệt khả năng chịu lỗi của tầng ứng dụng với tầng dữ liệu.

## 11. Những ngộ nhận cần tránh

**“Keycloak là ứng dụng stateless nên có thể bỏ qua cache.”** Mỗi tiến trình có thể được thay thế, nhưng hệ thống vẫn cần quản lý trạng thái danh tính, luồng đăng nhập và phiên. Khả năng thay node phụ thuộc kiến trúc lưu trữ và phối hợp trạng thái.

**“Cache chứa bản sao nên xóa toàn bộ lúc nào cũng an toàn.”** Một số cache hỗ trợ trạng thái tạm quan trọng. Ngay cả khi dữ liệu có thể nạp lại, xóa hàng loạt vẫn có thể tạo tải lớn và làm gián đoạn luồng đang hoạt động.

**“Ba replica tương đương HA hoàn chỉnh.”** Replica không giải quyết tự động lỗi database, IdP bên ngoài, load balancer hoặc mạng cụm.

**“Tăng bộ nhớ cache sẽ giải quyết mọi vấn đề hiệu năng.”** Nghẽn có thể đến từ ghi database, pool kết nối, nguồn danh tính, CPU xử lý xác thực hoặc mạng. Cần có bằng chứng trước khi chỉnh tài nguyên.

**“Cập nhật database hoặc cache là đủ để đổi hiệu lực mọi token.”** Token đã cấp có vòng đời và cơ chế kiểm tra riêng. Phải xét cách ứng dụng sử dụng token.

## 12. Tự kiểm tra kiến trúc

Trước khi chốt thiết kế, người vận hành cần giải thích được những câu hỏi sau:

- Khi mất một node, dữ liệu nào có thể lấy từ node khác, dữ liệu nào lấy từ database và dữ liệu nào có thể mất?
- Khi database gián đoạn, những luồng nào chắc chắn cần database và những thao tác nào chỉ có thể tiếp tục trong điều kiện nhất định?
- Tổng số kết nối database tối đa khi scale và khi thay node là bao nhiêu?
- Cụm phát hiện thành viên bằng cách nào, và mạng nào cho phép các node liên lạc?
- Khi thay role, bằng chứng nào xác nhận thay đổi đã có hiệu lực ở database, cache và API?
- Kế hoạch sao lưu có bao gồm database, secret, cấu hình và các kho khóa bên ngoài cần thiết không?
- Sau phục hồi, người dùng và ứng dụng sẽ thấy hành vi gì đối với phiên và token đã cấp?

Nắm được các câu trả lời này giúp lựa chọn cấu hình dựa trên yêu cầu thực tế: Keycloak server thực thi nghiệp vụ, database giữ trạng thái bền vững, còn cache hỗ trợ truy cập nhanh và phối hợp trạng thái. Tính sẵn sàng của hệ thống phụ thuộc cách cả ba lớp hoạt động cùng các thành phần mạng và nguồn danh tính liên quan.