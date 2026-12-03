# Đo exposed component theo boundary

## 1. Mục tiêu: đo đúng thứ đang mở ra bên ngoài ranh giới tin cậy

**Attack surface (bề mặt tấn công)** là tập hợp các điểm mà một tác nhân có thể tương tác với hệ thống và tạo ra nguy cơ bảo mật: giao diện mạng, API, chức năng quản trị, luồng dữ liệu, tài khoản, tích hợp, bộ xử lý tệp, hàng đợi và các phụ thuộc có thể bị lợi dụng. Trong chương **Giảm attack surface**, việc **đo exposed component theo boundary** là xác định **thành phần nào đang nhận yêu cầu hoặc dữ liệu vượt qua một ranh giới tin cậy**, ghi nhận bằng chứng về phạm vi phơi lộ, theo dõi thay đổi và tìm cách loại bỏ đường truy cập không cần thiết.

Đây là nội dung của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**: vận dụng các nguyên tắc thiết kế an toàn gồm **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**. Một phép đo có ích phải giúp nhóm **xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai**.

**Exposed component** trong bài là một thành phần triển khai hoặc chức năng có **ít nhất một điểm vào** có thể bị tác nhân ở phía ít tin cậy hơn của một boundary tiếp cận theo một đường tương tác đang tồn tại. “Tiếp cận” có thể là kết nối mạng, gửi yêu cầu API, xuất bản sự kiện, tải tệp, hoặc gửi dữ liệu qua một cổng trung gian. Không đồng nghĩa với “đã khai thác được”, “có lỗ hổng” hoặc “truy cập không cần đăng nhập”.

Sau bài học, người học có thể:

1. Vẽ ranh giới tin cậy, phân biệt các loại nguồn truy cập và đường dữ liệu đi qua ranh giới.
2. Tạo danh mục thành phần, entry point và bằng chứng reachability theo từng boundary.
3. Định nghĩa chỉ số đếm thành phần phơi lộ, số điểm vào và mức bao phủ kiểm kê mà không đếm trùng hoặc đánh đồng kết quả đo với rủi ro.
4. Phân biệt **truy cập trực tiếp**, **truy cập qua điểm trung gian** và **dữ liệu ít tin cậy lan truyền vào thành phần nội bộ**.
5. Đánh giá hiệu quả giảm bề mặt tấn công trước/sau thay đổi cấu hình, chính sách hoặc kiến trúc.
6. Viết tiêu chí kiểm thử và bản ghi quyết định kiến trúc dựa trên bằng chứng đo được.

## 2. Một boundary là gì và vì sao phải đếm theo từng boundary?

**Trust boundary (ranh giới tin cậy)** là nơi yêu cầu, dữ liệu hoặc quyền thực thi đi giữa hai vùng có giả định tin cậy khác nhau. Vùng ở phía bên kia thường có nguy cơ hoặc khả năng kiểm soát khác. Ví dụ:

| Boundary | Phía ít tin cậy hơn | Phía được bảo vệ | Ví dụ thành phần tiếp nhận |
| --- | --- | --- | --- |
| B1: Internet → Edge | Trình duyệt, client, đối tác qua Internet | WAF, gateway, dịch vụ công khai | Public API, website, webhook |
| B2: Edge → Private service | Yêu cầu bắt nguồn từ edge hoặc payload của client | Các dịch vụ trong mạng ứng dụng riêng | Order service, payment worker |
| B3: Private service → Data | Workload ứng dụng có thể lỗi hoặc bị chiếm quyền | Kho dữ liệu, queue, secret store | DB, message broker, secret manager |
| B4: Management → Production | Máy trạm quản trị, hệ thống CI/CD hoặc tài khoản vận hành | Mặt phẳng điều khiển production | Admin API, deployment controller |
| B5: External partner → Integration | Webhook hoặc dữ liệu do đối tác điều khiển | Hệ thống xử lý tích hợp | Webhook receiver, import worker |

Các boundary trên là **ví dụ minh họa**, không phải mọi hệ thống bắt buộc có đúng năm lớp. Định nghĩa boundary theo kiến trúc thực tế, loại danh tính, đường mạng và trách nhiệm bảo vệ. Một dịch vụ có thể tiếp xúc với **nhiều boundary**; vì vậy cần đếm theo từng boundary trước khi tổng hợp.

**Cùng một thành phần có thể được phép truy cập từ vùng quản trị nhưng không được phép trực tiếp từ Internet.** Nếu chuyển admin console từ đường public sang mạng quản trị có xác thực mạnh, số thành phần phơi lộ ở B1 giảm, còn B4 vẫn có entry point. Kết quả này có ý nghĩa; không nên tuyên bố đã “loại bỏ hoàn toàn bề mặt tấn công”.

### Sơ đồ tình huống xuyên suốt: nền tảng đơn hàng

Giả sử hệ thống gồm website, API đơn hàng, cổng nhận webhook, giao diện quản trị, các dịch vụ nghiệp vụ và kho dữ liệu. Trước khi cải tiến, giao diện quản trị bị cấu hình có thể đi tới trực tiếp từ Internet.

~~~mermaid
flowchart LR
    I[Internet / bên thứ ba] -->|B1| WEB[Web frontend]
    I -->|B1| API[Public orders API]
    I -->|B1| WH[Payment webhook]
    I -->|B1: không cần thiết| ADM[Ops console]
    API -->|B2| ORD[Order service]
    WH -->|B2| PAY[Payment worker]
    ADM -->|B2: đường quản trị| CFG[Config service]
    ORD -->|B3| DB[(Orders DB)]
    ORD -->|B3| Q[(Event queue)]
    PAY -->|B3| DB
    CFG -->|B3| SEC[(Secret manager)]
~~~

Trong sơ đồ, một lệnh **GET /orders/{id}** do khách hàng gửi đi qua Internet → API → order service → DB. Mỗi ranh giới có **điểm kiểm soát riêng**. Không thể chỉ đo bề mặt Internet rồi giả định toàn bộ đường bên trong đã an toàn.

Một vùng “private” không tự động đáng tin tuyệt đối. Service bị chiếm quyền có thể gọi DB; thông điệp từ bên ngoài có thể được webhook chuyển vào payment worker. Vì vậy vẫn phải áp dụng **phân quyền theo tác vụ và tài nguyên**, mặc định từ chối và phòng vệ chiều sâu tại các boundary bên trong.

## 3. Phân biệt thành phần, điểm vào, luồng và tài nguyên

Nếu không thống nhất đơn vị đếm, số liệu thay đổi theo cách đặt tên DNS hoặc cách đội triển khai chia service thay vì phản ánh thay đổi bảo mật.

| Khái niệm | Đơn vị ví dụ | Có thể thay đổi số đếm thế nào? |
| --- | --- | --- |
| **Component** | Public orders API, admin console, orders DB | Một component có nhiều endpoint nhưng là một thành phần |
| **Entry point** | Cặp HTTP method + route, cổng giao thức, topic nhận message, chức năng import | Một component có nhiều điểm vào |
| **Exposure path** | Internet → gateway → API; workstation → VPN → admin API | Một điểm vào có thể có nhiều đường tiếp cận |
| **Trust boundary** | Internet → Edge, Service → Data | Cùng component có thể xuất hiện ở nhiều boundary |
| **Principal/actor class** | Anonymous user, authenticated customer, partner, operator, workload | Phạm vi có thể khác theo loại nguồn |
| **Resource/asset** | Đơn hàng, dữ liệu cá nhân, khóa bí mật | Một entry point có thể ảnh hưởng nhiều tài sản |
| **Control** | Xác thực, phân quyền, mTLS, firewall, rate limit, validation | Kiểm soát hạn chế truy cập nhưng không nhất thiết làm entry point biến mất |

Một hostname có thể trỏ đến nhiều instance; nhiều hostname có thể trỏ về cùng gateway. Một component có hàng trăm bản sao để mở rộng tải. **Không nên đếm instance hoặc hostname thành component mới** nếu mục tiêu là đo số thành phần kiến trúc có thể tương tác; hãy lưu số instance và hostname thành thuộc tính bổ sung.

Ngược lại, nếu hai dịch vụ độc lập cùng nằm sau một gateway và nhận các route khác nhau, chúng có thể là **hai component riêng** nếu bản đồ cấu trúc đã định nghĩa như vậy. Quy tắc nhận dạng phải được nêu rõ và giữ ổn định qua các kỳ đo.

### Ba loại phơi lộ cần báo cáo riêng

1. **Direct reachability:** tác nhân có đường kết nối đến listener hoặc endpoint của component qua boundary, ví dụ cổng quản trị được mở Internet.
2. **Mediated reachability:** tác nhân dùng điểm trung gian hợp lệ như gateway hoặc API; yêu cầu vẫn đến component ở phía sau, nhưng component không có listener công khai riêng.
3. **Untrusted-input propagation:** tác nhân không kết nối trực tiếp đến component, nhưng dữ liệu do họ điều khiển đi qua gateway, queue hoặc worker rồi được component xử lý.

Với phép đo thành phần **trực tiếp phơi lộ trên Internet**, không mặc nhiên gán DB ở sâu bên trong là “Internet reachable” chỉ vì API có thể truy vấn DB. Tuy nhiên DB thuộc **đường tác động của dữ liệu Internet** và là thành phần phơi lộ qua B3 từ workload ứng dụng. Ghi rõ kiểu phơi lộ giúp không đếm trùng lẫn không che giấu nguy cơ lan truyền.

**Xác thực không xóa trạng thái exposed.** Một trang admin public có yêu cầu MFA vẫn có thể nhận kết nối từ Internet, chỉ là mức độ kiểm soát tốt hơn. Chỉ khi thay đổi đường reachability (ví dụ không còn tuyến công khai) mới có thể nói thành phần không còn directly exposed ở B1.

## 4. Định nghĩa chỉ số có thể lặp lại và kiểm chứng

Giả sử ta khảo sát một khoảng thời gian T và một boundary b, với danh mục component C đã chuẩn hóa. Đặt:

- **E(b,T):** số component duy nhất có ít nhất một entry point **có thể tiếp cận qua b** trong T; ghi rõ nguồn tác nhân và loại direct/mediated.
- **P(b,T):** số cặp **component–entry point** duy nhất qua b; với HTTP có thể là component + method + normalized route.
- **F(b,T):** số **luồng từ vùng nguồn sang thành phần đích** đã xác định, có thể dùng để phân biệt một entry point được nhiều loại actor tiếp cận.
- **U(b,T):** số thành phần có dấu hiệu phơi lộ nhưng **chưa xác minh được owner, phạm vi hoặc kiểm soát**; nên theo dõi riêng như phần chưa được kiểm soát.

Về mặt tập hợp:

~~~text
Exposed(b,T) =
  { c thuộc C | tồn tại entry point e của c,
    có bằng chứng e tiếp cận được qua boundary b trong T }

E(b,T) = số phần tử duy nhất của Exposed(b,T)

EntryPairs(b,T) =
  { (c,e) | e là entry point đang phơi lộ của component c qua b }

P(b,T) = số cặp duy nhất trong EntryPairs(b,T)

Delta_E = E_after - E_before
Reduction_E_percent =
  100 * (E_before - E_after) / E_before   nếu E_before > 0
~~~

**Nếu E_before bằng 0**, tỷ lệ giảm không xác định; hãy báo “không áp dụng” và ghi số tuyệt đối. Không dùng tỷ lệ phần trăm để che việc mẫu đo quá nhỏ hoặc định nghĩa component đã thay đổi.

Một trường nên có trong mỗi bản ghi là **exposure_type**: direct, mediated hoặc propagated-input. Có thể trình bày E_direct, E_mediated và số lượng luồng dữ liệu không tin cậy riêng; tránh cộng các loại vào một chỉ số không rõ nghĩa.

### Vì sao E không đủ để kết luận về rủi ro?

Hai hệ thống đều có E(B1)=3 nhưng mức rủi ro khác nhau: một hệ thống công khai website tài liệu, public API đọc hạn chế và webhook có xác minh; hệ thống còn lại công khai console quản trị, API xuất dữ liệu và endpoint debug. **Số lượng thành phần không phản ánh độ nhạy, quyền hạn hay hiệu quả biện pháp kiểm soát**.

Khi cần ưu tiên xử lý, ghi các thuộc tính định tính:

| Thuộc tính | Gợi ý phân loại | Vì sao hữu ích? |
| --- | --- | --- |
| Độ nhạy tài sản | Công khai / nội bộ / nhạy cảm / đặc biệt nhạy cảm | Phân biệt hậu quả khi bị truy cập |
| Khả năng tác động | Chỉ đọc / ghi dữ liệu / quản trị / thay chính sách | Thể hiện sức mạnh của entry point |
| Loại tác nhân | Anonymous / partner / user có phiên / operator / workload | Xác định ai có cơ hội tương tác |
| Kiểm soát quyền | Không cần auth theo thiết kế / authn / authz theo tài nguyên / step-up | Hiểu mức hạn chế truy cập |
| Mức lan truyền | Một dịch vụ / nhiều tenant / toàn hệ thống | Phạm vi ảnh hưởng tiềm năng |
| Trạng thái owner, lifecycle | Có owner / không owner / tạm thời / đã ngừng dùng | Khả năng quản lý và xử lý |
| Bằng chứng reachability | Đã xác minh / chỉ suy từ config / chưa xác minh | Chất lượng đo lường |

Có thể xây **risk-weighted exposure score** nội bộ bằng trọng số minh bạch, nhưng phải tuyên bố đó là **thước đo ưu tiên do nhóm tự xây**, không phải chuẩn đo rủi ro tuyệt đối. Cần xem xét riêng khả năng bị khai thác, kiểm soát phòng vệ, đe dọa và ảnh hưởng. Đừng tuyên bố an toàn chỉ vì tổng số exposed component giảm.

## 5. Xây danh mục exposed component theo boundary

Danh mục nên sử dụng **một bản ghi cho mỗi component–boundary–đường/phạm vi phơi lộ**; giữ thêm danh sách entry point để drill down. Với môi trường nhiều tenant và nhiều vùng mạng, có thể cần tách theo environment, zone, nguồn truy cập hoặc loại actor.

| Trường danh mục | Ví dụ minh họa | Vì sao cần? |
| --- | --- | --- |
| inventory_time, environment | 2026-12-03, production | Biết dữ liệu thuộc thời điểm và môi trường nào |
| component_id, owner | orders-api, team-orders | Định danh ổn định và người chịu trách nhiệm |
| source_zone → target_zone | Internet → Edge | Định nghĩa boundary |
| exposure_type | direct hoặc mediated | Không đánh đồng truy cập trực tiếp với luồng qua trung gian |
| entry_point | POST /orders | Đếm và kiểm thử điểm vào cụ thể |
| protocol, listener, route | HTTPS 443, gateway route | Bằng chứng đường đi |
| actor_class | Anonymous, customer, partner | Ai có thể gửi yêu cầu tới điểm vào |
| trust_controls | TLS, authn, resource authz, webhook signature | Các lớp kiểm soát hiện tại |
| allowed_purpose | Tạo đơn hàng | Tại sao đường này tồn tại |
| asset, impact | Đơn hàng, thông tin khách hàng | Đánh giá tác động |
| observed_evidence | IaC, gateway config, access log, kiểm thử reachability | Có thể đối chiếu |
| validation_state | verified / unresolved / retired | Phân biệt sự thật với giả định |
| lifecycle/expiry | permanent / temporary đến ngày X | Loại bỏ đường tạm bị quên |
| planned_action | giữ, giới hạn, chuyển vùng hoặc bỏ | Liên kết đo lường với cải tiến |

**Phải xác định quy tắc định danh trước khi đo:** chuẩn hóa chữ hoa/thường với hostname nếu thích hợp, route parameter như /orders/{id}, phương thức HTTP và trùng lặp giữa các gateway. Một cặp hostname alias không thành hai component chỉ vì có hai DNS record. Ngược lại, **GET** và **DELETE** của cùng một route là hai điểm hành động khác nhau và có thể mang rủi ro rất khác.

### Nguồn bằng chứng có thể kết hợp

1. **Thiết kế/IaC:** sơ đồ luồng, bản kê service, load balancer, firewall, security group, route ingress, service mesh, broker topic và IAM policy.
2. **Trạng thái triển khai:** danh sách listener, service được publish, API gateway routes, DNS/TLS, tài nguyên cloud đang tồn tại, config ở đúng môi trường.
3. **Dữ liệu quan sát:** access log có giới hạn thông tin nhạy cảm, kết nối mạng, flow log, metrics, bản ghi job/webhook, dấu vết đường quản trị.
4. **Kiểm chứng có phạm vi được phép:** thử từ phía actor/zone thực sự tương ứng, xác minh khả năng tiếp cận, authn/authz, phương thức và thông điệp lỗi.
5. **Danh mục của chủ hệ thống:** lý do nghiệp vụ, tài sản, chủ sở hữu và mốc hết hạn của exception.

**Không có log truy cập chưa chứng minh endpoint không exposed**; có thể endpoint chưa ai dùng hoặc log bị thiếu. Tương tự, một route xuất hiện trong IaC nhưng chưa triển khai không tự chứng minh nó đang reachable. Đối chiếu nhiều nguồn và gắn trạng thái bằng chứng.

Giới hạn kiểm chứng vào hệ thống được phép quản lý hoặc được ủy quyền kiểm thử; ưu tiên kiểm tra cấu hình và test không phá hoại. Nếu không thể tiếp cận một vùng, ghi trạng thái **chưa xác minh** thay vì tùy tiện kết luận vùng đó không có exposure.

## 6. Ví dụ đo trước và sau khi giảm bề mặt tấn công

Giả định ban đầu có bốn thành phần nhận kết nối từ Internet qua B1. Để dễ tính, mỗi cặp **HTTP method + normalized route** được xem là một entry point, với route website xem như một entry point tổng hợp. Dữ liệu dưới đây là **ví dụ học tập**, không phải kết quả rà quét hệ thống thật.

| Component ở B1: Internet → Edge | Entry point minh họa | Số entry point | Tình trạng ban đầu |
| --- | --- | ---: | --- |
| Web frontend | GET / | 1 | Cần công khai |
| Public orders API | GET /orders/{id}, POST /orders, POST /orders/{id}/cancel | 3 | Cần công khai qua API gateway và kiểm soát quyền |
| Payment webhook | POST /payment/events | 1 | Cần nhận sự kiện đối tác, phải xác minh nguồn |
| Ops console | GET /admin, POST /admin/restart | 2 | Bị expose Internet ngoài nhu cầu |
| **Tổng** | | **7** | **4 component trực tiếp reachable qua B1** |

Ở thời điểm đầu:

~~~text
E_direct(B1, before) = 4
P_direct(B1, before) = 1 + 3 + 1 + 2 = 7
~~~

Sau rà soát, đội vận hành **gỡ hoàn toàn đường public** tới Ops console, chuyển quyền truy cập sang mạng quản trị qua B4 với điều kiện được duyệt, đồng thời xác minh Internet không còn kết nối tới listener hoặc route admin.

~~~text
E_direct(B1, after) = 3
P_direct(B1, after) = 1 + 3 + 1 = 5
Delta_E = 3 - 4 = -1 component
Reduction_E_percent = 100 * (4 - 3) / 4 = 25%
Delta_P = 5 - 7 = -2 entry point
~~~

Số **component phơi lộ trực tiếp qua Internet giảm 25%** trong phạm vi định nghĩa B1 và mẫu đo này. Đây **không** phải tuyên bố rủi ro toàn hệ thống giảm đúng 25%: một thành phần quản trị có thể mang rủi ro lớn hơn nhiều component đọc dữ liệu công khai. Sau khi chuyển, Ops console vẫn cần được kiểm tra tại **B4: Management → Production**.

### Phân biệt kết quả theo các boundary

| Boundary | E trước | E sau | Diễn giải |
| --- | ---: | ---: | --- |
| B1 Internet → Edge, direct | 4 | 3 | Gỡ console khỏi Internet, giữ ba chức năng cần công khai |
| B2 Public edge → Private service | 3 | 2 | Đường từ console công khai đến config service bị loại khỏi vùng edge; chỉ còn order service và payment worker |
| B3 Private service → Data | 3 | 3 | Vẫn tồn tại Orders DB, Event queue, Secret manager ở phía dữ liệu; cần quyền workload riêng |
| B4 Management → Production | Theo bản đồ quản trị | Theo bản đồ quản trị | Console chuyển sang đường quản trị được bảo vệ; phải đo độc lập |

**Lưu ý:** B2 giảm theo định nghĩa “public edge → private service”. Nếu quản trị đi qua mạng quản trị nội bộ, đường đến config service vẫn tồn tại ở một boundary khác. Không gộp các boundary rồi khẳng định đã loại bỏ đường quản trị hoặc dependency.

### Một thay đổi giảm P nhưng chưa giảm E

Nếu Public orders API xóa **POST /orders/{id}/cancel** nhưng vẫn phục vụ hai route còn lại, P_direct(B1) giảm một, còn E_direct(B1) giữ nguyên vì **API vẫn exposed**. Hai chỉ số phản ánh hai kiểu cải thiện khác nhau; nếu chỉ theo dõi E, nhóm có thể bỏ qua giá trị của việc giảm phương thức nguy hiểm.

## 7. Quy trình đo lường có thể lặp lại

Để kết quả trước/sau có ý nghĩa, thực hiện quy trình theo một **cửa sổ đo nhất quán**.

1. **Chốt phạm vi:** môi trường, địa chỉ hoặc zone, trust boundary, loại actor, component definition, direct/mediated và thời điểm đo.
2. **Dựng sơ đồ:** liệt kê điểm vào, thành phần đích, luồng dữ liệu, kho dữ liệu và đường quản trị; đánh dấu nơi có kiểm soát bắt buộc.
3. **Lập candidate inventory:** hợp nhất IaC, runtime config, API gateway, service catalog, DNS, IAM, log và thông tin từ owner; chuẩn hóa định danh.
4. **Xác minh reachability:** bằng bằng chứng cấu hình và kiểm tra có thẩm quyền từ phía nguồn của từng boundary; phân biệt reachable với bị chặn và không xác minh được.
5. **Gắn thuộc tính:** mục đích, tài sản, độ nhạy, actor, authn/authz, owner, vòng đời và exception.
6. **Đếm các tập hợp:** E cho component duy nhất, P cho entry point, F cho luồng, U cho mục chưa xác minh; phân tách direct/mediated.
7. **Đánh giá ưu tiên:** xác định đường không cần thiết hoặc có quyền vượt phạm vi; chọn tắt, thu hẹp, cô lập hoặc chuyển sang boundary phù hợp.
8. **Kiểm thử sau thay đổi:** xác nhận đường ngoài ý muốn không còn reachable hoặc không còn thực thi chức năng, đồng thời kiểm tra luồng hợp lệ vẫn hoạt động.
9. **Lưu baseline và bằng chứng:** version, thời điểm, nguồn dữ liệu, kết quả test, người chịu trách nhiệm, thay đổi được duyệt và rủi ro còn lại.

**Thiếu phạm vi hoặc thay quy tắc đếm giữa hai kỳ** là nguồn sai lệch lớn. Ví dụ, lần đầu chỉ kiểm tra IPv4, lần sau cộng thêm IPv6 và quản lý từ xa: số exposure tăng có thể do phép đo hoàn thiện, không hẳn do kiến trúc mở thêm. Hãy ghi lại thay đổi coverage và đo lại baseline nếu cần.

### Ví dụ cấu trúc dữ liệu đo (minh họa)

~~~yaml
measurement:
  environment: production
  boundary_id: B1-internet-edge
  source_zone: internet
  target_zone: edge
  window: snapshot-2026-12-03
  exposure_type: direct
  counting_rule: distinct_component_id
  total_components: 4
  exposed_entry_pairs: 7
  unresolved_components: 0
components:
  - component_id: public-orders-api
    owner: team-orders
    reachable: true
    actor_classes: [anonymous, authenticated_customer]
    entry_points:
      - "GET /orders/{id}"
      - "POST /orders"
      - "POST /orders/{id}/cancel"
    evidence: [gateway-route, runtime-listener, authorized-reachability-test]
    purpose: customer-order-operations
    decision: keep-with-controls
  - component_id: ops-console
    owner: team-operations
    reachable: true
    entry_points: ["GET /admin", "POST /admin/restart"]
    evidence: [load-balancer-route, authorized-reachability-test]
    purpose: operations-only
    decision: remove-public-route
~~~

Dữ liệu YAML chỉ trình bày **hai trong bốn component** để minh họa schema; tổng ở phần measurement đại diện cho ví dụ đầy đủ ở bảng trước. Khi triển khai công cụ đo thật, tổng hợp phải được tính tự động từ **toàn bộ danh sách**, tránh giữ số tổng thủ công không khớp nguồn chi tiết.

## 8. Đo theo nhiều chiều: ai tiếp cận, tiếp cận cách nào, tác động tới đâu?

Chỉ đếm exposed component mà không ghi **actor class** dễ dẫn đến kết luận nhầm. Một endpoint chỉ các workload có danh tính mTLS hợp lệ truy cập được khác đáng kể với endpoint chấp nhận request nặc danh từ Internet. Cả hai có thể là điểm vào qua một boundary, nhưng **nguồn có thể tiếp cận và yêu cầu kiểm soát khác nhau**.

Hãy lập ma trận:

| Component | Internet anonymous | Internet authenticated | Partner được xác minh | Workload nội bộ | Operator quản trị |
| --- | --- | --- | --- | --- | --- |
| Website công khai | Reachable, chỉ nội dung public | Reachable | Không có đặc quyền riêng | Tùy thiết kế | Quản trị qua kênh riêng |
| Orders API | Đến được endpoint; thao tác bảo vệ cần xác thực | Chỉ thao tác trên đơn được cấp quyền | Không có quyền mặc nhiên | Gọi bằng service identity theo scope | Không có wildcard permission |
| Payment webhook | Đến được listener nhưng chỉ xử lý sự kiện được xác minh | Không cấp quyền của customer | Cho phép sự kiện đúng nguồn/chữ ký | Worker tiếp tục kiểm tra nghiệp vụ | Chỉ giám sát và cấu hình phù hợp |
| Ops console sau cải tiến | Không có đường kết nối public | Không có đường kết nối public | Không có đường kết nối public | Chỉ đường nội bộ được duyệt | Truy cập qua ranh giới quản trị với kiểm soát |
| Orders DB | Không có listener trực tiếp từ Internet | Không có listener trực tiếp từ Internet | Không có đường trực tiếp | Chỉ workload có quyền DB phù hợp | Qua đường quản trị dữ liệu có kiểm soát |

Trong ma trận, **reachable** mô tả khả năng đưa yêu cầu đến điểm vào, **authorized** mô tả quyết định cho thực hiện hành động. Cần kiểm thử cả hai: endpoint trả 401 vẫn có thể chứng minh nó *reachable*, nhưng chưa chứng minh người gửi đọc được dữ liệu; endpoint trả 200 công khai có thể hợp lệ nếu nội dung đã được chủ động phân loại public.

**Các đường gián tiếp cũng có thể quan trọng:** người ngoài gửi trường dữ liệu vào Orders API, trường này được chuyển qua queue và xử lý tại worker. Worker không có listener Internet trực tiếp, nhưng vẫn nhận **dữ liệu do bên ngoài kiểm soát**. Rủi ro đầu vào, deserialization, kiểm tra tính toàn vẹn và quyền thao tác cần được đánh giá tại boundary của worker. Do đó báo cáo nên có cột **data-origin boundary** bên cạnh reachability.

### Xác định loại phơi lộ theo tác động

Một mô hình phân loại đơn giản:

- **Không có đường truy cập:** phía nguồn của boundary không thể tiếp cận entry point qua cấu hình và đường mạng được xác minh.
- **Có thể tiếp cận, không có quyền thực thi:** listener hoặc route nhận request nhưng PEP từ chối thao tác khi thiếu danh tính/quyền.
- **Có thể tiếp cận và có chức năng được phép:** ví dụ khách hàng đọc đơn của mình sau xác thực và phân quyền.
- **Có thể tiếp cận với quyền rộng ngoài mục đích:** ví dụ API debug hoặc admin public ngoài yêu cầu đã duyệt.
- **Chưa có bằng chứng kết luận:** chưa kiểm thử hoặc dữ liệu nguồn mâu thuẫn.

Không gộp nhóm cuối thành “không exposed”. Hãy giao người chịu trách nhiệm xác minh và mốc hoàn tất, đặc biệt với tài sản nhạy cảm.

## 9. Mẫu giảm bề mặt tấn công theo boundary

Sau khi biết component nào phơi lộ và vì sao, chọn biện pháp xử lý phù hợp. **Giảm số lượng** là một cách, nhưng **thu hẹp chức năng, loại actor và phạm vi quyền** cũng là kết quả thiết kế có giá trị khi component vẫn cần tồn tại.

| Phát hiện | Thay đổi kiến trúc | Chỉ số chịu tác động | Kiểm chứng |
| --- | --- | --- | --- |
| Admin console trực tiếp từ Internet | Bỏ route/listener public, đặt ở vùng quản trị có xác thực mạnh | E_direct và P_direct tại B1 giảm | Thử từ Internet không còn tới console; đường quản trị hợp lệ vẫn chạy |
| API thử nghiệm còn publish | Gỡ deployment/ingress và route liên quan | E hoặc P giảm tùy còn endpoint khác không | Runtime route, listener và đường truy cập thực đã biến mất |
| API công khai quá nhiều method | Chỉ giữ method nghiệp vụ cần thiết, từ chối method chưa khai báo | P giảm, E có thể không đổi | DELETE/PUT không cần thiết bị chặn, route hợp lệ còn chạy |
| DB lộ trực tiếp ra mạng người dùng | Thu hồi listener public, hạn chế ở private data zone | E_direct trên ranh giới người dùng giảm | Kiểm tra listener và quy tắc mạng từ cả nguồn được/không được phép |
| Webhook chấp nhận mọi loại sự kiện | Giới hạn loại event, kiểm tra chữ ký và idempotency | Phạm vi xử lý giảm, E có thể không đổi | Event giả, thiếu chữ ký hoặc ngoài danh mục không đổi trạng thái |
| Role cloud cấp quyền wildcard | Thu hẹp policy theo tài nguyên và hành động | Scope/quyền hiệu lực giảm, E mạng có thể không đổi | Test quyền tối thiểu và quyền bị rút |
| Tài khoản dịch vụ dùng chung nhiều workload | Tách danh tính theo workload, thu hồi key thừa | Quyền lan truyền và đường tác động giảm | Workload cũ không dùng được key/role ngoài phạm vi |
| Import worker đọc dữ liệu từ mọi nguồn | Chỉ nhận topic, bucket, loại tệp và nguồn đã duyệt | F hoặc phạm vi dữ liệu không tin cậy giảm | Thông điệp từ nguồn lạ bị từ chối |
| Tính năng hỗ trợ chỉ dùng trong đợt | Đặt thời hạn, owner và ngày gỡ | Exposure hours và số entry point tồn đọng giảm | Quá hạn tự đóng hoặc bị thu hồi, có bằng chứng |

**Mặc định an toàn:** route hoặc phương thức mới không tự công khai; workload mới không tự kế thừa quyền DB toàn bộ. **Đặc quyền tối thiểu:** thành phần dù exposed vẫn chỉ được thực hiện việc cần thiết. **Phòng vệ chiều sâu:** một sai sót tại gateway không đủ để đọc dữ liệu nếu API kiểm tra quyền theo tài nguyên và DB dùng quyền hạn phù hợp. **Fail secure:** khi policy, khóa hoặc cấu hình bảo vệ thiếu, đường thao tác nhạy cảm phải dừng.

### Chuyển boundary không phải biến mất rủi ro

Trong ví dụ Ops console, việc chuyển sang mạng quản trị làm giảm exposure với Internet, nhưng vẫn cần đánh giá:

1. Ai có thể vào mạng quản trị và có quyền dùng console?
2. Có truy cập được từ VPN bị cấu hình quá rộng hoặc từ workload không cần thiết không?
3. Console có phân quyền theo hành động và có audit không?
4. Nếu tài khoản operator hoặc máy trạm bị chiếm quyền, lớp nào còn ngăn thay đổi nhạy cảm?
5. Nếu đường quản trị lỗi, cơ chế khẩn cấp có bị biến thành cổng public lâu dài không?

Đó là lý do **báo cáo theo boundary** thể hiện cải thiện rõ hơn một tổng số exposure toàn hệ thống.

## 10. Sai lệch đo lường dễ gặp

| Sai lệch | Ví dụ | Cách tránh |
| --- | --- | --- |
| Đếm hostname như component | Hai DNS alias cùng trỏ Orders API | Dùng component_id ổn định; lưu alias riêng |
| Đếm mỗi bản sao triển khai | 20 replica của cùng API bị tính thành 20 component | Chỉ đếm replica nếu có mục tiêu đo instance riêng |
| Chỉ đếm cổng mạng | Một cổng HTTPS phục vụ nhiều route nhạy cảm | Đo cả component và method + route |
| Chỉ nhìn tên route | GET và DELETE trên cùng đường dẫn bị coi là một | Chuẩn hóa cặp method + route |
| Bỏ qua IPv6 hoặc vùng khác | IPv4 đã chặn nhưng IPv6 vẫn mở | Định nghĩa phạm vi nguồn, giao thức và mọi stack được triển khai |
| Chỉ dựa trên sơ đồ thiết kế | Route debug đã được bật trong runtime | Đối chiếu trạng thái thực tế và IaC |
| Chỉ dựa trên traffic log | Endpoint ít người dùng không có log | Kiểm tra route và reachability; coi “không quan sát thấy” là bằng chứng giới hạn |
| Nhầm 401/403 với không reachable | API vẫn nhận request, sau đó mới từ chối | Phân biệt reachability và authorization |
| Tính mọi DB là Internet exposed | DB chỉ nhận kết nối từ service | Báo propagated input và boundary service → data, không gắn direct Internet sai |
| Bỏ qua dữ liệu qua queue | Worker không có listener Internet | Vẽ nguồn dữ liệu và luồng đi qua nhiều boundary |
| Đo staging rồi suy ra production | Network policy khác nhau | Gắn environment và xác minh đúng môi trường |
| Đổi định nghĩa component giữa kỳ | Tách microservice khiến E tăng dù chức năng không đổi | Ghi lại thay đổi mô hình, đánh giá theo entry point và rescope baseline |
| Chỉ tính tài sản có owner | Shadow service không ai nhận trách nhiệm bị bỏ | Đưa vào unresolved, điều tra nguồn và ownership |
| Đánh giá bằng phép thử độc nhất | Firewall hoặc gateway thay đổi sau đo | Kết hợp snapshot, drift detection và đo lặp theo sự kiện |

**Số đo có tính bao phủ hạn chế phải có chú thích.** Tỷ lệ đã xác minh trên tổng các *candidate đã biết* có thể tính như sau:

~~~text
Known_candidate_verification_rate =
    verified_candidate_count / all_known_candidate_count * 100%
    (nếu all_known_candidate_count > 0)
~~~

Đây là tỷ lệ **xác minh danh mục hiện biết**, không chứng minh mọi thành phần ngoài thực tế đã được phát hiện. Hãy ghi thêm **nguồn inventory**, các vùng chưa được kiểm tra và số trường hợp bằng chứng mâu thuẫn. Một báo cáo “100% verified” vẫn không bảo đảm không có shadow assets.

## 11. Đo tại một thời điểm và theo thời gian

Một snapshot E(b,T) hữu ích cho review kiến trúc, nhưng attack surface có thể thay đổi sau vài giờ do deploy, autoscaling, thử nghiệm, công cụ quản trị hoặc route tạm. Vì vậy cần kết hợp **đo tức thời** và **phát hiện thay đổi theo thời gian**.

### Các chỉ số theo dõi

| Chỉ số | Câu hỏi trả lời | Lưu ý |
| --- | --- | --- |
| Exposed component count theo boundary | Có bao nhiêu component có thể tiếp cận? | Luôn nêu direct/mediated và cách chuẩn hóa |
| Exposed entry-pair count | Bao nhiêu method/route/listener đang mở? | Phù hợp theo dõi việc gỡ endpoint |
| Newly exposed components | Có component mới nào mở qua boundary? | Dẫn đến review trước khi triển khai hoặc cảnh báo drift |
| Unapproved exposure count | Bao nhiêu exposure không có owner/mục đích/phê duyệt? | Nên xử lý theo mức nhạy cảm, không đợi báo cáo cuối kỳ |
| Exposure duration | Entry point nhạy cảm đã mở bao lâu? | Cần định nghĩa thời gian bắt đầu/kết thúc và gap quan sát |
| Remediation verification | Bao nhiêu mục “đã gỡ” được kiểm chứng từ phía nguồn? | Chỉ đóng issue khi có bằng chứng |
| Inventory verification coverage | Bao nhiêu candidate đã xác minh? | Không đồng nghĩa độ phủ 100% của tài sản thật |
| Failed authorization attempts | Có dấu hiệu lạm dụng endpoint exposed? | Là tín hiệu vận hành, không phải số lượng component |

Nếu một endpoint quản trị bị mở ngoài dự kiến trong 20 phút rồi đóng, snapshot cuối ngày có thể ghi E=0, che mất sự kiện. Có thể sử dụng **exposure duration**:

~~~text
Exposure_duration_for_entry =
  Tổng thời lượng đã biết entry point reachable trong cửa sổ đo

Unapproved_exposure_hours =
  Tổng số giờ phơi lộ của các entry point chưa được chấp thuận
  (định nghĩa rõ cách cộng khi entry point cùng component trùng thời gian)
~~~

Đây không phải thước đo khả năng bị xâm nhập. Một exposure ngắn vẫn có thể đủ để bị lạm dụng, còn một dịch vụ public lâu năm có kiểm soát tốt có thể phục vụ nghiệp vụ hợp lệ.

### Trigger đo lại

Nên cập nhật danh mục khi có thay đổi ingress, listener, gateway routes, API version, mạng, IAM, chính sách service mesh, tích hợp mới, kho dữ liệu mới, feature flag, cấu hình debug hoặc thay đổi ranh giới tenant. Đo định kỳ giúp tìm drift; đo **trong pipeline/ trước triển khai** giúp ngăn exposure ngoài ý muốn xuất hiện ngay từ đầu.

Một quy trình triển khai có thể đặt điều kiện: “Nếu mở entry point mới từ Internet đến production, phải có owner, lý do, kiểm soát, kiểm thử và chấp thuận”. Nếu thiếu dữ liệu hoặc bước xác minh bị lỗi, pipeline không được tự mặc định chấp thuận endpoint nhạy cảm.

## 12. Kiểm chứng an toàn từ phía mỗi boundary

Để xác nhận đường truy cập bị loại bỏ, cần thử **từ đúng phía nguồn của boundary**, với những điều kiện mạng và danh tính đại diện. Chỉ nhìn một security group đã thay đổi có thể bỏ sót route qua load balancer, VPN, IPv6 hoặc cấu hình khác.

### Bằng chứng tốt cho thay đổi Ops console

- **Trước:** có route/listener public đến console, có test kết nối được từ vùng Internet được ủy quyền.
- **Thay đổi:** route public bị gỡ; cấu hình quản trị được chuyển qua vùng quản trị có danh tính và quyền riêng.
- **Sau:** từ vùng Internet không có đường tới console qua cả các hostname/địa chỉ đã biết trong phạm vi; từ vùng quản trị đủ quyền vẫn truy cập được.
- **Bổ sung:** người không đủ quyền trong vùng quản trị bị PEP từ chối; hành động quản trị nhạy cảm có kiểm tra quyền và dấu vết.
- **Theo dõi:** có kiểm tra để phát hiện route public vô tình được mở lại sau deploy tiếp theo.

**Không thể chứng minh tuyệt đối “không có mọi con đường” bằng một phép thử duy nhất.** Kết hợp kiểm tra trạng thái định tuyến/firewall/IaC với phép thử từ vùng nguồn, danh mục DNS và quan sát cấu hình. Ghi phạm vi và giới hạn rõ trong báo cáo.

### Kịch bản kiểm thử gợi ý

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| V01 | Public orders API hoạt động đúng | Người dùng hợp lệ chỉ gọi được chức năng/đơn hàng được phép |
| V02 | Người dùng đổi order ID sang đơn tenant khác | Không lộ thông tin hoặc thay đổi đơn; authz theo tài nguyên vẫn chạy |
| V03 | Cố tiếp cận Ops console từ Internet sau cải tiến | Không còn đường public đến console trong phạm vi đã xác minh |
| V04 | Operator được duyệt truy cập từ mạng quản trị | Chức năng quản trị hợp lệ hoạt động với kiểm soát danh tính/quyền |
| V05 | Người không đủ quyền trong mạng quản trị | Không thực hiện được thao tác nhạy cảm |
| V06 | Route admin alias hoặc hostname cũ | Không tạo lại đường đến console |
| V07 | Kiểm tra tất cả giao thức/address family triển khai | Không còn listener public ngoài dự kiến, gồm cả IPv4/IPv6 theo phạm vi |
| V08 | Endpoint hoặc method đã ngừng dùng | Không còn route hoặc không thực thi phương thức bị loại |
| V09 | Webhook có chữ ký không hợp lệ | Không chuyển trạng thái thanh toán |
| V10 | Dữ liệu Internet đi đến queue/worker | Được kiểm tra nguồn, schema, quyền và tính idempotent phù hợp |
| V11 | Workload ứng dụng gọi DB ngoài scope | Bị từ chối bởi quyền dữ liệu và kiểm soát đường mạng |
| V12 | Một API được thêm trong triển khai mới | Chưa phê duyệt thì không tự công khai |
| V13 | Thành phần không owner bị phát hiện trong runtime | Được đưa vào unresolved và giao người xử lý, không bị bỏ qua |
| V14 | Gateway/PDP/secret config bị thiếu | Không mở quyền vì lỗi, giữ fail secure |
| V15 | So sánh số liệu baseline và after | Quy tắc đếm giữ nguyên, số được truy về danh mục chi tiết |
| V16 | Số liệu từ IaC và runtime khác nhau | Mâu thuẫn được ghi nhận và điều tra trước khi kết luận |
| V17 | Chức năng ở staging khác production | Không trộn vào số đo production |
| V18 | Route tạm hết hạn sau sự kiện | Có bằng chứng route đã đóng và không bị tái mở |

Với test bảo mật, xác minh **tác động nghiệp vụ**: không trả dữ liệu nhạy cảm, không thay đổi trạng thái, không phát sinh tác vụ trái quyền; với kiểm tra mạng, nêu rõ nguồn, đích, giao thức, thời điểm và cách xác minh. Các phép thử chủ động cần giới hạn vào tài sản, phạm vi và môi trường được phép kiểm thử.

## 13. Bài thực hành: kiểm kê và giảm exposure của nền tảng đơn hàng

### Dữ kiện

Nhóm kiến trúc đang xem xét một bản phát hành của hệ thống đơn hàng. Các quan sát ban đầu:

1. Website công khai và Orders API nằm sau gateway public.
2. Payment webhook được đối tác gửi từ Internet.
3. Ops console có hai route quản trị mà Internet vẫn tiếp cận được.
4. Orders service gọi Orders DB và Event queue bằng tài khoản riêng.
5. Một worker nhận dữ liệu từ webhook và thay trạng thái thanh toán.
6. Có một endpoint debug mới xuất hiện trong cấu hình runtime nhưng chưa có owner.
7. Đội phát triển muốn chuyển Ops console sang mạng quản trị và gỡ endpoint debug trước triển khai.

**Nhiệm vụ:**

1. **Vẽ boundary:** xác định ít nhất Internet → Edge, Edge → Private, Private → Data và Management → Production. Đánh dấu dữ liệu từ bên ngoài truyền qua queue/worker.
2. **Lập danh mục:** với mỗi component nêu owner, entry point, actor, kiểu exposure, boundary, tài sản, lý do tồn tại và bằng chứng.
3. **Định nghĩa quy tắc đếm:** giải thích khi nào hai hostname được gộp, khi nào hai route khác phương thức được tách và cách xử lý endpoint chỉ có trong staging.
4. **Tính baseline:** đếm E và P tại B1 trước khi xử lý; ghi endpoint debug vào phạm vi với giả định rõ nó thuộc component mới hay route của component hiện hữu.
5. **Ưu tiên:** phân tích Ops console và endpoint debug dựa trên quyền hạn, độ nhạy tài sản, phạm vi actor và khả năng phòng vệ.
6. **Thiết kế cải tiến:** chỉ ra thay đổi ở gateway, network policy, xác thực, phân quyền, quyền DB và cấu hình triển khai.
7. **Tính lại sau thay đổi:** không chỉ báo số tuyệt đối mà còn mô tả đường phơi lộ chuyển sang boundary nào và khả năng dữ liệu ít tin cậy vẫn tới worker.
8. **Kiểm thử:** lập ít nhất tám ca gồm đường public cần giữ, admin public bị gỡ, admin management hợp lệ, truy cập trái quyền, debug bị loại, IPv6 hoặc alias, webhook sai chữ ký và DB quyền tối thiểu.
9. **Lập bằng chứng:** nêu nguồn IaC/runtime, kết quả phép thử, mốc thời gian và người xác nhận.
10. **Viết ADR:** ghi lựa chọn kiến trúc, đánh đổi về vận hành, rủi ro tồn dư và điều kiện triển khai.

### Bảng đầu ra mẫu

| Boundary | Component | Loại exposure | Quyết định | Bằng chứng nghiệm thu |
| --- | --- | --- | --- | --- |
| B1 Internet → Edge | Orders API | Direct, endpoint public cần thiết | Giữ, kiểm tra authz theo đơn/tenant | Yêu cầu hợp lệ chạy, cross-tenant bị chặn |
| B1 Internet → Edge | Ops console | Direct, ngoài nhu cầu | Gỡ route public | Không còn reachable từ Internet |
| B4 Management → Production | Ops console | Qua đường quản trị được duyệt | Giữ với quyền tối thiểu và audit | Operator đủ quyền thành công, người khác bị từ chối |
| B2 Edge → Private | Payment worker | Nhận sự kiện qua webhook | Giữ, xác minh sự kiện và trạng thái | Webhook sai chữ ký/bị lặp không làm sai thanh toán |
| B3 Private → Data | Orders DB | Chỉ workload được phép | Giữ quyền DB tối thiểu | Workload sai phạm vi bị từ chối |
| Chưa xác định rõ | Debug endpoint | Cần xác minh route, owner, environment | Đưa vào unresolved rồi gỡ nếu không cần | Runtime không còn expose sau thay đổi |

**Tiêu chí đạt:** người học có bảng đếm nhất quán theo boundary, phân biệt direct với luồng dữ liệu lan truyền, có bằng chứng việc giảm exposure và chứng minh chức năng hợp lệ vẫn hoạt động. Đề xuất phải chỉ ra rủi ro còn lại, đặc biệt việc lộ quyền quản trị thông qua vùng quản trị hoặc truyền dữ liệu không tin cậy đến worker.

## 14. Mẫu bản ghi quyết định kiến trúc (ADR)

~~~text
ADR-SEC-EXPOSURE-01 — Giảm exposed component tại Internet boundary

Bối cảnh:
  Orders API, website, webhook và Ops console đang có đường vào public.
Tài sản:
  Thông tin đơn hàng, dữ liệu khách hàng, cấu hình và bí mật production.
Boundary:
  B1 Internet -> Edge; B2 Edge -> Private;
  B3 Private -> Data; B4 Management -> Production.
Phạm vi đo:
  Production, snapshot được chốt thời điểm, direct reachable;
  đếm component_id duy nhất và cặp component-method-route.
Baseline minh họa:
  E_direct(B1)=4; P_direct(B1)=7.
Quyết định:
  Gỡ public route của Ops console.
  Duy trì giao diện quản trị qua vùng management có kiểm soát.
  Giữ API và webhook cần công khai với xác thực và phân quyền phù hợp.
  Thêm điều kiện review cho mọi entry point production mới.
Kết quả mục tiêu:
  E_direct(B1)=3; P_direct(B1)=5, nếu scope và quy tắc đếm giữ nguyên.
Đánh đổi:
  Quản trị viên cần đường truy cập riêng; vận hành thêm chính sách mạng.
Rủi ro còn lại:
  Danh tính operator có thể bị chiếm quyền; route alias, IPv6 hoặc
  cấu hình mới có thể tái mở; dữ liệu ngoài vẫn đi qua webhook/queue.
Bằng chứng:
  Bản đồ đường đi, cấu hình gateway và mạng, phép thử từ Internet
  và management, test authz theo tenant, test webhook/DB.
Chủ sở hữu:
  Nhóm platform, application security, chủ dịch vụ và vận hành.
Điều kiện phát hành:
  Không còn public route quản trị trong phạm vi xác minh;
  các luồng nghiệp vụ hợp lệ vẫn chạy, mọi đường chưa rõ có owner.
~~~

ADR phải dùng **số liệu từ môi trường thực tế của dự án**, không sao chép số minh họa nếu bản đồ kiến trúc khác. Một quyết định tốt có cả thay đổi định lượng **và** hậu quả về quyền, khả năng vận hành, luồng dữ liệu cùng các điều kiện cần kiểm chứng.

## 15. Checklist đo exposed component theo boundary

- [ ] Định nghĩa rõ vùng nguồn, vùng đích, actor, environment và khoảng thời gian đo.
- [ ] Vẽ được thành phần, điểm vào, luồng dữ liệu và các boundary chính.
- [ ] Có quy tắc ổn định để gộp hostname/replica và tách method/route.
- [ ] Phân biệt direct, mediated và dữ liệu không tin cậy lan truyền qua nhiều lớp.
- [ ] Không dùng “đã xác thực”, 401/403 hoặc WAF làm bằng chứng rằng component không còn exposed.
- [ ] Kiểm kê từ nhiều nguồn: thiết kế, IaC, runtime, API gateway, log và owner.
- [ ] Ghi lại các ứng dụng không có owner, route chưa xác minh và độ phủ của phép đo.
- [ ] Có E, P, F hoặc các chỉ số thích hợp cho từng boundary; không cộng các loại khác nhau mà không giải thích.
- [ ] Báo cả số lượng, mức nhạy cảm, tác động, actor và phạm vi quyền của thành phần.
- [ ] Có bằng chứng trước/sau, chốt cùng phương pháp, và ghi thay đổi scope nếu có.
- [ ] Kiểm thử từ vùng nguồn phù hợp, bao gồm những hostname, address family, protocol và method nằm trong phạm vi.
- [ ] Khi thu hẹp hoặc gỡ điểm vào, xác nhận không còn tác động trái quyền; luồng được phép vẫn hoạt động.
- [ ] Quyền của workload, DB, webhook và policy ở những boundary phía trong được đánh giá riêng.
- [ ] Có cơ chế phát hiện route mới, drift và endpoint tạm hết hạn sau triển khai.
- [ ] Các rủi ro tồn dư, quyền ngoại lệ và quyết định chuyển sang vùng quản trị có người chịu trách nhiệm.
- [ ] Kiến trúc và chỉ số được ghi trong ADR với điều kiện nghiệm thu rõ ràng.

## 16. Câu hỏi tự kiểm tra

1. Exposed component khác entry point và exposure path như thế nào? Vì sao phải nêu rõ đơn vị đếm?
2. Một API có năm route công khai, sau thay đổi chỉ còn ba route. E và P có thể thay đổi ra sao?
3. Vì sao endpoint yêu cầu MFA vẫn có thể được xem là directly exposed trên Internet?
4. Khi API public có thể truy vấn DB riêng, có nên tính DB là directly Internet-exposed không? Cần ghi luồng dữ liệu thế nào?
5. Một thành phần có hai DNS alias và ba replica. Trong phép đo component duy nhất nên tính bao nhiêu và vì sao?
6. Khi gỡ Ops console khỏi Internet và chuyển sang VPN quản trị, boundary nào giảm exposure, boundary nào còn phải đo?
7. Vì sao E giảm 25% không có nghĩa rủi ro bị khai thác đã giảm đúng 25%?
8. Cần kết hợp những nguồn bằng chứng nào để xác nhận một route debug thực sự không còn reachable?
9. Vì sao snapshot cuối ngày có thể bỏ sót endpoint chỉ exposed trong 20 phút? Chỉ số nào giúp theo dõi?
10. Nếu hôm qua chỉ đo IPv4 nhưng hôm nay đo thêm IPv6, có thể so sánh E trực tiếp không?
11. Một webhook nhận sự kiện có chữ ký hợp lệ. Điều gì còn phải kiểm tra để bảo vệ dữ liệu và trạng thái nghiệp vụ?
12. Những bài kiểm thử nào cần có để chứng minh việc giảm exposed component vẫn giữ nguyên các luồng hợp lệ và bảo vệ những tài sản phía trong?

**Ghi nhớ:** muốn **giảm attack surface có thể kiểm chứng**, trước tiên phải đo đúng **thành phần nào, phơi lộ với ai, ở boundary nào, qua entry point nào và trong khoảng thời gian nào**. Số lượng E/P giúp theo dõi tiến triển; quyền, tài sản, dữ liệu và bằng chứng kiểm thử giúp hiểu ý nghĩa bảo mật. Mọi thay đổi cần duy trì **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**.
