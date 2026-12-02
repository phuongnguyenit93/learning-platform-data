# Trust boundary

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích ranh giới tin cậy (*trust boundary*), nhận diện nơi dữ liệu, danh tính hoặc quyền đi qua các miền có mức tin cậy khác nhau, và mô hình hóa những điểm chuyển tiếp đó trong ứng dụng, API, cloud, mạng và chuỗi cung ứng phần mềm. Bạn cũng sẽ biết cách đặt kiểm soát tại ranh giới, kiểm tra hiệu lực của chúng và cập nhật mô hình khi kiến trúc thay đổi.

## 1. Trust boundary là gì?

**Ranh giới tin cậy** là điểm hoặc vùng chuyển tiếp nơi một thành phần phải xem xét lại mức độ tin cậy đối với dữ liệu, danh tính, yêu cầu hoặc quyền đến từ một miền khác. Khi đi qua ranh giới, hệ thống cần xác minh những giả định quan trọng: ai đang thực hiện yêu cầu, dữ liệu đến từ đâu, người gọi được phép làm gì, dữ liệu có đúng định dạng và có thể gây tác động gì.

Ranh giới tin cậy không nhất thiết là một thiết bị mạng, một firewall hay một đường biên vật lý. Nó có thể nằm tại:

- API nhận yêu cầu từ trình duyệt hoặc ứng dụng di động.
- Webhook nhận sự kiện từ đối tác.
- Dịch vụ chuyển dữ liệu từ tenant này sang tenant khác.
- Điểm một workload sử dụng danh tính để gọi dịch vụ cloud.
- Cổng quản trị cho phép người dùng chuyển từ quyền thông thường sang quyền đặc biệt.
- Pipeline nhận mã nguồn hoặc dependency rồi tạo artifact được triển khai lên production.
- Thành phần giải mã, phân tích hoặc thực thi tệp do người dùng tải lên.

Một ranh giới xuất hiện khi hệ thống không thể tiếp tục dựa vào giả định tin cậy của miền trước đó. Ví dụ, dữ liệu nhận từ một đối tác đã ký hợp đồng vẫn cần được xác thực chữ ký, kiểm tra schema và giới hạn quyền xử lý. Quan hệ kinh doanh hoặc vị trí mạng không tự chứng minh rằng từng yêu cầu đều hợp lệ.

Ranh giới có thể bảo vệ nhiều loại tài sản và thuộc tính khác nhau:

- **Danh tính:** ai hoặc workload nào đang gọi?
- **Quyền:** chủ thể đó được phép đọc, sửa, xóa hoặc thực hiện hành động nào?
- **Dữ liệu:** dữ liệu có nguồn gốc, cấu trúc, tính toàn vẹn và mức phân loại phù hợp không?
- **Mã thực thi:** chương trình, thư viện, image hoặc artifact có được tin cậy để chạy không?
- **Kết nối:** thành phần nào được phép giao tiếp với thành phần nào, theo giao thức và phạm vi nào?

Điểm quan trọng là phải xác định điều gì đang chuyển qua ranh giới. Một luồng có thể chỉ truyền dữ liệu công khai, nhưng một luồng khác có thể mang token quản trị hoặc yêu cầu thay đổi cấu hình production. Hai luồng không nên nhận cùng mức kiểm soát chỉ vì chúng đi qua một gateway.

## 2. Trust zone và ranh giới giữa các miền

**Miền tin cậy** (*trust zone/domain*) là một nhóm thành phần có chung một số giả định và chính sách bảo mật. Một tổ chức có thể chia hệ thống thành các miền như Internet, thiết bị người dùng, vùng ứng dụng, vùng dữ liệu, vùng quản trị, môi trường build và môi trường production. Ranh giới tin cậy nằm ở nơi thông tin hoặc quyền đi từ miền này sang miền khác.

Ví dụ, một kiến trúc web đơn giản có thể gồm:

```mermaid
flowchart LR
    U[Người dùng và thiết bị] -->|HTTPS request| E[Edge / API gateway]
    E -->|Yêu cầu đã xác thực| A[Miền ứng dụng]
    A -->|Truy vấn với quyền giới hạn| D[Miền dữ liệu]
    P[Đối tác bên ngoài] -->|Webhook| W[Webhook receiver]
    W -->|Sự kiện đã xác minh| Q[Hàng đợi nội bộ]
    Q --> A
    O[Quản trị viên] -->|MFA và quyền đặc biệt| M[Miền quản trị]
    M --> A
```

Trong sơ đồ này có nhiều ranh giới: thiết bị người dùng sang gateway, gateway sang ứng dụng, ứng dụng sang dữ liệu, đối tác sang webhook receiver, receiver sang hàng đợi, và quản trị viên sang miền quản trị. Mỗi ranh giới có loại chủ thể, dữ liệu, quyền và hậu quả khác nhau nên cần chính sách riêng.

Không nên mặc định mọi thành phần trong cùng một mạng hoặc cùng một tài khoản cloud có mức tin cậy như nhau. Một máy chủ ứng dụng có thể bị xâm nhập; một container có thể chạy mã không đáng tin cậy; một tài khoản dịch vụ có thể bị lộ. Vì vậy, cần giới hạn quyền và xác minh ở cấp dịch vụ, danh tính và tài nguyên, ngay cả khi lưu lượng đi qua mạng nội bộ.

### 2.1. Ranh giới mạng

Ranh giới mạng thường được thể hiện bằng subnet, firewall, security group, network policy, VPN, ingress/egress gateway hoặc kết nối riêng. Chúng quyết định nguồn nào có thể thiết lập kết nối đến đích nào. Đây là lớp quan trọng để giảm khả năng tiếp cận và giới hạn di chuyển ngang.

Tuy nhiên, cho phép kết nối mạng không đồng nghĩa với cho phép thao tác nghiệp vụ. Một dịch vụ có thể kết nối được đến database nhưng vẫn phải xác thực danh tính và kiểm tra quyền trước mỗi truy vấn. Tương tự, chặn kết nối từ Internet không xử lý được trường hợp một workload nội bộ bị chiếm rồi sử dụng quyền hợp lệ để truy cập dữ liệu.

### 2.2. Ranh giới danh tính và quyền

Ranh giới danh tính xuất hiện khi người dùng, dịch vụ hoặc workload yêu cầu truy cập tài nguyên dưới một danh tính cụ thể. Ví dụ gồm đăng nhập, liên kết danh tính qua OAuth/OIDC, sử dụng service account, nhận token từ identity provider và chuyển từ vai trò thông thường sang vai trò đặc quyền.

Kiểm soát tại đây cần xác minh danh tính, thời hạn và đối tượng nhận của token, scope hoặc role, ngữ cảnh truy cập và quyền trên tài nguyên cụ thể. Một token hợp lệ chỉ chứng minh một số thông tin về phiên hoặc chủ thể; ứng dụng vẫn cần kiểm tra quyền cho hành động và đối tượng được yêu cầu.

### 2.3. Ranh giới dữ liệu

Ranh giới dữ liệu xuất hiện khi dữ liệu đi giữa các hệ thống, tenant, mức phân loại hoặc bên kiểm soát khác nhau. Ví dụ: dữ liệu cá nhân được gửi cho nhà cung cấp phân tích, dữ liệu từ webhook được đưa vào hàng đợi nội bộ, hoặc dữ liệu từ tenant được truy vấn qua dịch vụ dùng chung.

Các kiểm soát thường gồm phân loại dữ liệu, kiểm tra schema, xác thực nguồn, mã hóa khi truyền và lưu trữ, giới hạn trường dữ liệu được chia sẻ, kiểm tra quyền theo tenant và ghi nhận mục đích xử lý. Cần xem xét cả bản sao, cache, log, bản xuất và dữ liệu trong môi trường thử nghiệm.

### 2.4. Ranh giới thực thi và chuỗi cung ứng

Ranh giới thực thi xuất hiện khi hệ thống chuyển từ nhận dữ liệu sang diễn giải hoặc thực thi dữ liệu đó như mã hay lệnh. Ví dụ: giải nén tệp tải lên, chạy script, cài dependency, build container image hoặc triển khai artifact. Nguồn đầu vào có thể không đáng tin cậy ngay cả khi được lấy qua một kho lưu trữ quen thuộc.

Hãy kiểm tra nguồn gốc và tính toàn vẹn của dependency, quyền của tiến trình build, cách quản lý secret, khả năng ghi vào artifact registry và điều kiện để một artifact được đưa lên production. Tách biệt runner, giới hạn quyền deploy và xác minh artifact giúp giảm hậu quả nếu một bước trong chuỗi cung ứng bị xâm nhập.

## 3. Phân tích một ranh giới tin cậy

Để mô tả ranh giới một cách hữu ích, hãy trả lời các câu hỏi sau:

| Thành phần cần xác định | Câu hỏi cần trả lời |
|---|---|
| Miền nguồn | Yêu cầu hoặc dữ liệu đến từ người dùng, thiết bị, dịch vụ, tenant hay nhà cung cấp nào? |
| Miền đích | Thành phần nào tiếp nhận và xử lý? Nó có thể truy cập tài sản nào? |
| Chủ thể | Ai hoặc workload nào đang thực hiện hành động? Danh tính được chứng minh bằng cách nào? |
| Dữ liệu | Trường dữ liệu nào đi qua? Có bí mật, dữ liệu cá nhân, token hay chỉ thị có thể thực thi không? |
| Quyền | Yêu cầu có thể đọc, sửa, xóa, phát hành hoặc cấp thêm quyền ở phạm vi nào? |
| Kiểm soát | Xác thực, phân quyền, kiểm tra đầu vào, mã hóa, giới hạn lưu lượng và ghi log được áp dụng ở đâu? |
| Thất bại | Nếu kiểm soát bị bỏ qua hoặc thành phần nguồn bị chiếm, tác động tối đa có thể là gì? |
| Chủ sở hữu | Ai chịu trách nhiệm thiết kế, vận hành và rà soát ranh giới? |

Phân tích cần đi sâu hơn việc đánh dấu một đường trên sơ đồ. Ví dụ, “API gateway là ranh giới” chưa đủ. Cần biết gateway xác thực bằng cách nào, có kiểm tra audience của token không, thông tin danh tính có được truyền an toàn đến backend không, backend có tự kiểm tra quyền không, và log có thể liên kết yêu cầu với chủ thể hay không.

Một cách ghi nhận ngắn gọn cho từng ranh giới là:

```text
Boundary ID: B-API-01
Source: Internet / client application
Destination: Orders API
Principal: authenticated customer
Data: order ID, request parameters, session token
Allowed action: read orders belonging to the caller
Controls: TLS, token validation, object-level authorization,
          schema validation, rate limit, audit log
Failure impact: cross-customer data disclosure or service abuse
Owner: Orders service team
```

Ví dụ trên là mẫu minh họa. Trong hệ thống thực tế, hãy dùng tên tài sản, danh tính, chính sách và chủ sở hữu đã được xác minh. Không đưa token, secret hoặc dữ liệu cá nhân thật vào tài liệu mô hình.

## 4. Xác định ranh giới trong luồng dữ liệu

Một luồng dữ liệu thường đi qua nhiều thành phần và nhiều miền tin cậy. Hãy vẽ luồng từ nguồn đến đích, ghi lại thao tác tại từng bước và đánh dấu nơi giả định về nguồn gốc, danh tính, quyền hoặc độ tin cậy thay đổi.

Ví dụ một đối tác gửi sự kiện thanh toán:

```mermaid
flowchart TD
    P[Hệ thống đối tác] -->|1. HTTPS webhook| R[Webhook receiver]
    R -->|2. Xác minh chữ ký, timestamp, event ID| V{Hợp lệ?}
    V -->|Không| X[Từ chối và ghi log an toàn]
    V -->|Có| Q[Hàng đợi sự kiện]
    Q -->|3. Danh tính worker giới hạn quyền| W[Payment worker]
    W -->|4. Kiểm tra trạng thái và idempotency| O[Order service]
    O -->|5. Quyền truy cập theo đơn hàng| D[Cơ sở dữ liệu đơn hàng]
```

Ranh giới thứ nhất là từ hệ thống đối tác vào webhook receiver. Receiver cần xác minh chữ ký theo cơ chế đã thỏa thuận, kiểm tra thời điểm hoặc mã sự kiện để chống phát lại, giới hạn kích thước và kiểm tra cấu trúc dữ liệu. Chỉ kiểm tra IP nguồn thường không đủ để xác minh từng sự kiện.

Ranh giới tiếp theo là từ receiver sang hàng đợi. Sự kiện chỉ nên được đưa vào luồng nội bộ sau khi qua các bước xác minh cần thiết. Hàng đợi phải giới hạn quyền gửi và nhận, đồng thời bảo vệ dữ liệu nhạy cảm trong thông điệp.

Worker xử lý sự kiện là một danh tính riêng. Nó cần quyền tối thiểu để thực hiện nhiệm vụ thanh toán, không nên kế thừa toàn bộ quyền của receiver hoặc quyền quản trị cơ sở dữ liệu. Khi gọi Order service, worker tiếp tục phải được xác thực và chỉ được phép thực hiện thao tác đã định.

Cuối cùng, Order service phải kiểm tra trạng thái nghiệp vụ, chống xử lý lặp và giới hạn quyền truy cập theo đơn hàng. Nếu một ranh giới trước đó bị vượt qua, các lớp kiểm soát phía sau vẫn giúp ngăn sự kiện giả mạo gây thay đổi trái phép.

## 5. Đặt kiểm soát phù hợp tại ranh giới

Không có một bộ kiểm soát duy nhất phù hợp cho mọi ranh giới. Hãy chọn kiểm soát dựa trên loại dữ liệu, danh tính, quyền và hậu quả nếu ranh giới bị vượt qua.

### 5.1. Xác thực danh tính và nguồn gốc

Xác thực trả lời câu hỏi “Ai hoặc thành phần nào đang gửi yêu cầu?”. Có thể dùng phiên đăng nhập, token, chứng thư, chữ ký số hoặc danh tính workload tùy kiến trúc. Cần kiểm tra chữ ký, issuer, audience, thời hạn và các thuộc tính liên quan; không chấp nhận token chỉ vì nó có định dạng hợp lệ.

Với dữ liệu từ bên ngoài, xác minh nguồn gốc theo giao thức phù hợp. Webhook có thể dùng chữ ký HMAC hoặc chữ ký bất đối xứng; artifact có thể dùng chữ ký và metadata nguồn gốc; thông điệp nội bộ có thể dùng danh tính workload. Chữ ký xác minh nguồn và tính toàn vẹn, nhưng không thay thế kiểm tra quyền nghiệp vụ.

### 5.2. Phân quyền theo hành động và tài nguyên

Phân quyền trả lời câu hỏi “Chủ thể này được phép làm gì trên tài nguyên nào?”. Dùng nguyên tắc quyền tối thiểu, scope hẹp, quyền có thời hạn và phân tách nhiệm vụ. Kiểm tra quyền ở phía máy chủ tại nơi thực hiện thao tác, đặc biệt với API có ID của tài nguyên do người gọi cung cấp.

Với hệ thống nhiều tenant, mọi truy vấn và thao tác cần ràng buộc với tenant của chủ thể đã xác thực. Không tin tenant ID do client tự gửi nếu chưa đối chiếu với danh tính và chính sách. Kiểm thử cả trường hợp đổi ID, dùng token của tenant khác và gọi trực tiếp endpoint mà giao diện không hiển thị.

### 5.3. Kiểm tra và xử lý dữ liệu

Xác thực dữ liệu theo schema và ngữ cảnh sử dụng: kiểu, độ dài, miền giá trị, encoding, kích thước và cấu trúc lồng nhau. Dùng truy vấn tham số hóa, API an toàn và thư viện phù hợp để tránh biến dữ liệu thành lệnh ngoài ý muốn. Khi hiển thị dữ liệu, mã hóa đầu ra theo ngữ cảnh.

Không dùng kiểm tra định dạng đơn giản như bằng chứng rằng dữ liệu là đáng tin cậy. Một chuỗi đúng schema vẫn có thể chứa nội dung độc hại hoặc tham chiếu đến tài nguyên mà người gọi không được phép truy cập. Cần kiểm tra cả ý nghĩa nghiệp vụ và quyền.

### 5.4. Bảo vệ kết nối và dữ liệu

Mã hóa khi truyền giúp bảo vệ tính bí mật và toàn vẹn trên đường truyền; mã hóa khi lưu trữ giảm rủi ro khi thiết bị hoặc bản sao lưu bị truy cập trái phép. Quản lý khóa cần phân tách quyền sử dụng và quyền quản trị, có quy trình xoay vòng và thu hồi.

Firewall, network policy, private endpoint và egress filtering giới hạn khả năng kết nối. Hãy chỉ mở luồng cần thiết và ghi rõ mục đích, chủ sở hữu, giao thức, đích đến. Với kết nối dịch vụ đến dịch vụ, xác thực ở cấp dịch vụ giúp giảm phụ thuộc vào vị trí mạng.

### 5.5. Giới hạn tác động và xử lý thất bại

Giới hạn kích thước, thời gian, tốc độ, số lần thử và tài nguyên tiêu thụ giúp ngăn một điểm vào bị lạm dụng gây cạn kiệt dịch vụ. Tách tiến trình xử lý tệp không đáng tin cậy, dùng sandbox khi phù hợp và không cấp quyền truy cập mạng hoặc filesystem vượt nhu cầu.

Khi xác thực, phân quyền hoặc xác minh nguồn gốc thất bại, hệ thống nên từ chối hành động nhạy cảm theo mặc định (*fail closed*). Thông báo lỗi cho người dùng cần đủ hữu ích nhưng không làm lộ secret, thông tin nội bộ hoặc chi tiết có thể hỗ trợ kẻ tấn công. Log cần ghi được nguyên nhân và ngữ cảnh cần thiết mà không lưu token hay dữ liệu nhạy cảm nguyên dạng.

### 5.6. Giám sát và truy vết

Ghi nhận ai đã gọi, gọi tài nguyên nào, hành động gì, kết quả ra sao và qua ranh giới nào. Dùng request ID hoặc correlation ID để nối sự kiện giữa gateway, dịch vụ, hàng đợi và kho dữ liệu. Đồng bộ thời gian, giới hạn quyền đọc log và bảo vệ log khỏi bị sửa trái phép.

Theo dõi các dấu hiệu như token sai audience, truy cập chéo tenant, thay đổi role bất thường, webhook bị phát lại, workload gọi đích ngoài dự kiến và artifact không rõ nguồn gốc. Cảnh báo nên gắn với người xử lý và quy trình phản ứng cụ thể.

## 6. Ranh giới tin cậy trong cloud và môi trường nhiều dịch vụ

Cloud thường có nhiều lớp ranh giới cùng tồn tại: tổ chức, tài khoản hoặc subscription, project, virtual network, subnet, workload, service identity, secret store và dữ liệu. Một cấu hình mạng chặt không tự giới hạn quyền IAM; một role IAM hẹp cũng không ngăn dữ liệu bị lộ qua endpoint công khai nếu chính sách lưu trữ sai.

Khi thiết kế cloud, cần xem xét:

- Tài khoản, project hoặc subscription nào sở hữu tài nguyên và ai có quyền quản trị chúng?
- Workload dùng danh tính nào, token có thời hạn và scope ra sao?
- Dịch vụ có thể gọi đến những đích nào, bao gồm cả metadata service và control plane?
- Secret được cấp cho workload nào, có thể đọc hoặc thay đổi bởi ai, và được xoay vòng thế nào?
- Ranh giới giữa môi trường phát triển, kiểm thử và production được thực thi bằng quyền, tài khoản và quy trình nào?
- Log và dữ liệu sao lưu có cùng mức bảo vệ với hệ thống chính không?

Với kiến trúc microservices, tránh dùng một credential chung cho nhiều dịch vụ. Mỗi dịch vụ nên có danh tính riêng, quyền gọi dịch vụ khác được xác định rõ và dữ liệu trả về chỉ chứa trường cần thiết. Nếu dùng service mesh hoặc mutual TLS, cần hiểu rõ danh tính được xác minh ở đâu và chính sách phân quyền được áp dụng ở đâu; mã hóa kết nối không tự quyết định quyền nghiệp vụ.

## 7. Ranh giới trong ứng dụng nhiều tenant

Trong ứng dụng SaaS, ranh giới tenant là một trong những ranh giới dữ liệu và quyền quan trọng nhất. Một lỗi ở ranh giới này có thể làm khách hàng đọc hoặc thay đổi dữ liệu của khách hàng khác dù cả hai đều đăng nhập hợp lệ.

Giả sử API có endpoint `GET /tenants/{tenantId}/invoices/{invoiceId}`. Khi xử lý, backend cần xác định tenant từ danh tính đã xác thực, xác minh người gọi có quyền trong tenant đó, rồi kiểm tra hóa đơn thuộc đúng tenant. Chỉ so sánh `tenantId` với tham số URL hoặc ẩn liên kết trên giao diện là chưa đủ.

Các nguyên tắc thiết kế hữu ích:

- Ràng buộc tenant vào ngữ cảnh danh tính ở phía máy chủ.
- Kiểm tra quyền trên từng tài nguyên và từng hành động.
- Đưa điều kiện tenant vào truy vấn dữ liệu hoặc lớp truy cập dữ liệu phù hợp.
- Cách ly cache, file, hàng đợi, chỉ mục tìm kiếm và bản xuất theo tenant.
- Tránh đưa dữ liệu hoặc định danh nhạy cảm của tenant khác vào log và thông báo lỗi.
- Dùng kiểm thử tự động với nhiều tenant và nhiều vai trò để phát hiện truy cập chéo.

Ranh giới tenant cũng cần được xem xét ở các tác vụ nền, báo cáo, hỗ trợ khách hàng, công cụ quản trị và luồng chia sẻ dữ liệu. Một API chính có thể kiểm tra quyền đúng nhưng tác vụ export hoặc trang hỗ trợ nội bộ vẫn có thể vượt ranh giới nếu dùng quyền rộng.

## 8. Quy trình mô hình hóa trust boundary

Có thể áp dụng quy trình sau khi thiết kế tính năng mới hoặc đánh giá một hệ thống đang vận hành.

### Bước 1: Xác định tài sản và mục tiêu bảo vệ

Liệt kê dữ liệu, chức năng, danh tính, mã thực thi và hạ tầng quan trọng. Ghi nhận yêu cầu về tính bí mật, toàn vẹn, sẵn sàng và phân tách tenant. Xác định hậu quả nếu từng tài sản bị đọc, sửa, xóa hoặc sử dụng sai mục đích.

### Bước 2: Vẽ thành phần, miền và luồng

Đặt người dùng, thiết bị, dịch vụ, nhà cung cấp, pipeline và kho dữ liệu lên sơ đồ. Vẽ luồng dữ liệu và quyền giữa chúng. Đánh dấu miền có chủ sở hữu hoặc chính sách khác nhau, không chỉ những miền được ngăn cách bởi mạng.

### Bước 3: Đánh dấu từng điểm chuyển tiếp

Với mỗi luồng, xác định nơi nhận dữ liệu, xác thực danh tính, cấp quyền, biến đổi dữ liệu, giải mã, thực thi mã hoặc chuyển dữ liệu sang tenant/bên khác. Mỗi nơi có thay đổi giả định tin cậy là một ứng viên ranh giới cần phân tích.

### Bước 4: Ghi rõ giả định và quyền

Nêu cụ thể điều gì được tin cậy và vì sao. Ví dụ: “Webhook chỉ được chấp nhận khi chữ ký hợp lệ và sự kiện chưa được xử lý”, hoặc “Worker chỉ được cập nhật trạng thái thanh toán cho đơn hàng gắn với sự kiện đã xác minh”. Tránh ghi chung chung như “nội bộ là đáng tin cậy”.

### Bước 5: Chọn kiểm soát theo rủi ro

Kết hợp xác thực, phân quyền, xác minh nguồn gốc, kiểm tra dữ liệu, phân đoạn, mã hóa, giới hạn tài nguyên và giám sát. Đặt kiểm soát ở nơi có đủ ngữ cảnh để ra quyết định; kiểm tra lại ở dịch vụ đích khi thao tác có tác động lớn.

### Bước 6: Phân tích tình huống thất bại

Giả định một danh tính bị đánh cắp, một dịch vụ bị xâm nhập, một thông điệp bị giả mạo hoặc một dependency bị thay thế. Xác định kẻ tấn công có thể đi qua ranh giới nào, đạt quyền gì và kiểm soát nào còn có thể ngăn hoặc phát hiện hành vi.

### Bước 7: Kiểm chứng và cập nhật

Đối chiếu sơ đồ với cấu hình, chính sách, log và hành vi thực tế. Ghi chủ sở hữu, nguồn bằng chứng, ngày rà soát và các giả định chưa xác minh. Cập nhật khi thêm dịch vụ, API, tenant, nhà cung cấp, luồng dữ liệu, quyền hoặc đường triển khai.

## 9. Kiểm thử hiệu lực của ranh giới

Ranh giới được vẽ trên sơ đồ chưa chắc đã được thực thi trong hệ thống. Kiểm thử cần xác minh rằng kiểm soát hoạt động ở đúng vị trí, bao phủ đúng trường hợp và không thể bị bỏ qua qua một đường gọi khác.

Một số tình huống kiểm thử tiêu biểu:

| Tình huống | Điều cần xác minh |
|---|---|
| Gọi API không có token hoặc token hết hạn | Yêu cầu bị từ chối trước khi thực hiện thao tác nhạy cảm |
| Token có issuer hoặc audience không đúng | Dịch vụ không chấp nhận token dành cho hệ thống khác |
| Người dùng thay ID tài nguyên trên URL | Backend vẫn kiểm tra quyền và không trả dữ liệu của người khác |
| Người dùng tenant A gọi tài nguyên tenant B | Không đọc, sửa hoặc suy ra dữ liệu ngoài tenant được phép |
| Webhook có chữ ký sai hoặc sự kiện cũ | Sự kiện bị từ chối hoặc xử lý an toàn theo chính sách chống phát lại |
| Workload gọi đích mạng ngoài danh sách | Kết nối bị giới hạn và hành vi được ghi nhận |
| Dependency hoặc artifact không xác minh được nguồn | Pipeline không đưa artifact đó vào môi trường nhạy cảm |
| Người dùng thông thường thử thao tác quản trị | Quyền đặc biệt được yêu cầu và kiểm tra độc lập |

Chỉ thực hiện kiểm thử chủ động trên tài sản, môi trường và kỹ thuật nằm trong phạm vi được phê duyệt. Dùng dữ liệu thử nghiệm, giới hạn cường độ và ghi lại bằng chứng đủ để tái hiện kết quả mà không làm lộ secret hoặc dữ liệu thật.

Kết quả kiểm thử nên ghi rõ ranh giới, giả thuyết, điều kiện, bằng chứng, kết quả mong đợi, kết quả thực tế, mức ảnh hưởng, chủ sở hữu và hành động khắc phục. Sau khi sửa, kiểm thử lại cả đường chính và các đường gọi thay thế có thể bỏ qua kiểm soát.

## 10. Những lỗi thiết kế thường gặp

- **Đồng nhất mạng nội bộ với miền đáng tin cậy:** thiết bị, tài khoản hoặc workload nội bộ vẫn có thể bị xâm nhập. Hãy xác thực và phân quyền tại dịch vụ đích.
- **Chỉ xác thực ở gateway:** backend có thể bị gọi qua đường nội bộ hoặc endpoint khác. Các dịch vụ thực hiện thao tác nhạy cảm cần xác minh danh tính và quyền phù hợp.
- **Tin dữ liệu vì nguồn gửi quen thuộc:** đối tác hoặc dịch vụ cùng tổ chức có thể gửi dữ liệu lỗi, bị giả mạo hoặc bị xâm nhập. Luôn xác minh nguồn, schema và quyền xử lý.
- **Dùng một danh tính hoặc secret cho nhiều dịch vụ:** khi credential bị lộ, phạm vi ảnh hưởng lan rộng. Tách danh tính và giới hạn quyền theo nhiệm vụ.
- **Chỉ kiểm tra quyền ở giao diện:** API có thể được gọi trực tiếp. Kiểm tra quyền phải nằm ở phía máy chủ và gắn với tài nguyên cụ thể.
- **Bỏ qua tác vụ nền và luồng phụ:** export, báo cáo, webhook, hỗ trợ khách hàng, cache và pipeline cũng đi qua ranh giới tin cậy.
- **Không kiểm soát egress:** workload bị xâm nhập có thể gửi dữ liệu ra ngoài hoặc gọi dịch vụ không cần thiết. Giới hạn đích đến và theo dõi lưu lượng ra.
- **Ghi log quá nhiều dữ liệu nhạy cảm:** log có thể trở thành một đường rò rỉ mới. Ghi ngữ cảnh cần thiết, che hoặc loại bỏ token và dữ liệu nhạy cảm.
- **Không cập nhật mô hình:** dịch vụ, quyền và tích hợp thay đổi liên tục. Ranh giới cần được rà soát cùng thay đổi kiến trúc và triển khai.

## 11. Checklist rà soát nhanh

- [ ] Đã xác định các miền tin cậy, chủ sở hữu và tài sản quan trọng chưa?
- [ ] Đã đánh dấu mọi điểm chuyển tiếp dữ liệu, danh tính, quyền và mã thực thi chưa?
- [ ] Đã ghi rõ nguồn, đích, chủ thể, dữ liệu và hành động được phép ở từng ranh giới chưa?
- [ ] Đã xác minh danh tính và nguồn gốc bằng cơ chế phù hợp chưa?
- [ ] Đã kiểm tra quyền ở cấp hành động, tài nguyên và tenant chưa?
- [ ] Đã kiểm tra schema, kích thước, encoding và ngữ cảnh sử dụng dữ liệu chưa?
- [ ] Đã giới hạn kết nối mạng, quyền egress, secret và quyền của workload chưa?
- [ ] Đã xác định hành vi khi kiểm soát thất bại và giới hạn tác động chưa?
- [ ] Log có đủ thông tin truy vết mà không lưu secret hoặc dữ liệu nhạy cảm nguyên dạng không?
- [ ] Đã kiểm thử đường chính, đường gọi thay thế và trường hợp truy cập trái phép chưa?
- [ ] Đã có chủ sở hữu, bằng chứng và lịch cập nhật cho từng ranh giới chưa?

## Kết luận

Trust boundary là nơi hệ thống phải xác minh lại danh tính, quyền, nguồn gốc và dữ liệu khi chúng đi giữa các miền có giả định tin cậy khác nhau. Khi mô hình hóa ranh giới cùng luồng dữ liệu và đường tấn công, đội ngũ có thể đặt kiểm soát đúng nơi, giới hạn quyền và khả năng lan rộng, bảo vệ dữ liệu giữa các tenant, kiểm thử hiệu lực trong phạm vi rõ ràng và phát hiện thay đổi làm dịch chuyển ranh giới của hệ thống.
