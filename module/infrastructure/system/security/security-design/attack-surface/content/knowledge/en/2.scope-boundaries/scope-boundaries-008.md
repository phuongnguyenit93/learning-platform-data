# Ranh giới bên thứ ba (Third-party boundary)

Một hệ thống hiện đại hiếm khi hoạt động độc lập. Ứng dụng có thể dùng dịch vụ đăng nhập của nhà cung cấp, gửi email qua nền tảng SaaS, lưu tệp trên cloud, nhận thanh toán qua API đối tác, lấy thư viện từ kho package và triển khai bằng dịch vụ CI/CD bên ngoài. Mỗi kết nối như vậy tạo ra một ranh giới giữa tổ chức và một bên khác. Ranh giới này có thể đưa dữ liệu, danh tính, mã hoặc quyền vận hành ra khỏi phạm vi kiểm soát trực tiếp của tổ chức.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, ranh giới bên thứ ba là một phần của bề mặt tấn công cần được kiểm kê và quản lý. Mục tiêu là xác định tổ chức đang tin cậy ai, tin cậy điều gì, dữ liệu và quyền nào đi qua kết nối, thành phần nào nằm ngoài phạm vi quản trị trực tiếp, và một sự cố ở bên ngoài có thể ảnh hưởng tới hệ thống nội bộ theo đường nào. Việc này giúp xác định phạm vi gia cố, kiểm thử có thẩm quyền và theo dõi thay đổi.

## 1. Ranh giới bên thứ ba là gì?

**Bên thứ ba (third party)** là tổ chức, nhà cung cấp, đối tác hoặc dịch vụ bên ngoài tổ chức đang vận hành hệ thống được xem xét. Bên thứ ba có thể cung cấp sản phẩm, hạ tầng, phần mềm, nhân lực, dữ liệu hoặc khả năng tích hợp.

**Ranh giới bên thứ ba (third-party boundary)** là điểm hoặc vùng mà dữ liệu, danh tính, yêu cầu, mã, cấu hình hay trách nhiệm vận hành đi qua giữa hệ thống của tổ chức và một bên thứ ba. Ranh giới có thể được thể hiện bằng API, kết nối mạng, tài khoản liên kết, tenant SaaS, kho package, pipeline triển khai, hợp đồng dịch vụ hoặc quy trình hỗ trợ.

Ranh giới này không nhất thiết trùng với ranh giới mạng. Một dịch vụ SaaS có thể được truy cập qua HTTPS nhưng vẫn nhận quyền đọc thư, tệp hoặc hồ sơ nhân viên thông qua OAuth. Một nhà cung cấp hỗ trợ có thể không kết nối trực tiếp vào mạng nhưng lại có tài khoản quản trị từ xa. Một thư viện phần mềm có thể được tải vào lúc build, sau đó chạy với quyền của ứng dụng trong production. Cả ba trường hợp đều tạo ra sự phụ thuộc và đường tác động tới hệ thống.

Một số thuật ngữ cần phân biệt:

| Khái niệm | Ý nghĩa trong quản lý bề mặt tấn công |
|---|---|
| Bên thứ ba | Đơn vị bên ngoài trực tiếp cung cấp hoặc vận hành dịch vụ mà tổ chức sử dụng |
| Bên thứ tư (fourth party) | Nhà cung cấp hoặc phụ thuộc mà bên thứ ba sử dụng để cung cấp dịch vụ cho tổ chức |
| Tích hợp | Cơ chế kỹ thuật hoặc quy trình kết nối hai bên, như API, SSO, webhook, VPN hoặc đồng bộ tệp |
| Ranh giới tin cậy | Điểm mà dữ liệu, danh tính hoặc quyền đi qua giữa hai miền có mức tin cậy khác nhau |
| Phạm vi trách nhiệm | Những hoạt động, thành phần và kiểm soát do mỗi bên chịu trách nhiệm thực hiện |

Không nên coi việc ký hợp đồng hoặc sử dụng một nhà cung cấp nổi tiếng là bằng chứng rằng mọi thành phần kết nối đều an toàn. Rủi ro phụ thuộc vào dữ liệu được chia sẻ, quyền được cấp, mức kết nối, cấu hình thực tế, cách vận hành và khả năng ứng phó khi có sự cố.

## 2. Những loại ranh giới bên thứ ba thường gặp

Khi lập bản đồ, hãy tìm cả nhà cung cấp nhìn thấy rõ trong kiến trúc lẫn phụ thuộc xuất hiện trong quy trình phát triển, vận hành và hỗ trợ.

| Loại phụ thuộc | Ví dụ về ranh giới | Rủi ro cần xem xét |
|---|---|---|
| Hạ tầng cloud và hosting | Tài khoản cloud, tenant, vùng lưu trữ, managed database, CDN | Cấu hình chia sẻ tài nguyên, quyền quản trị, vị trí dữ liệu, khả năng truy cập và phụ thuộc vào mặt phẳng điều khiển của nhà cung cấp |
| SaaS và dịch vụ nghiệp vụ | CRM, hệ thống ticket, email, phân tích, lưu trữ tài liệu | Quyền OAuth, dữ liệu đồng bộ, tài khoản quản trị, liên kết giữa các tenant và việc lưu giữ dữ liệu |
| Danh tính và xác thực | Identity provider, SSO, MFA, dịch vụ xác minh danh tính | Khả năng đăng nhập, ánh xạ nhóm và vai trò, vòng đời tài khoản, token và quy trình khôi phục |
| API và đối tác dữ liệu | Cổng thanh toán, vận chuyển, tra cứu, trao đổi dữ liệu | Xác thực hai chiều, quyền API, kiểm tra dữ liệu, phát lại sự kiện, giới hạn tốc độ và tính sẵn sàng |
| Phần mềm và chuỗi cung ứng | Thư viện, package registry, container image, công cụ build, plugin | Mã độc hoặc thành phần bị xâm nhập, dependency không được kiểm soát, artifact không xác minh được nguồn gốc |
| Vận hành và hỗ trợ | Nhà thầu quản trị, dịch vụ giám sát, hỗ trợ từ xa, trung tâm vận hành | Tài khoản đặc quyền, thiết bị của nhà thầu, truy cập kéo dài, phiên hỗ trợ và hoạt động khó truy vết |
| Thiết bị và kết nối vật lý | Thiết bị IoT, hệ thống tại địa điểm đối tác, kết nối site-to-site | Mạng nối thông, firmware, tài khoản mặc định, quản lý bản vá và quyền truy cập vật lý |
| Dữ liệu và nội dung | Nhà cung cấp dữ liệu, mô hình AI bên ngoài, dịch vụ xử lý tệp | Dữ liệu nhạy cảm bị gửi đi, dữ liệu đầu vào không đáng tin, thời hạn lưu trữ và quyền tái sử dụng dữ liệu |

Một nhà cung cấp có thể xuất hiện trong nhiều nhóm. Ví dụ, nền tảng cloud vừa là nơi lưu trữ dữ liệu, vừa cung cấp IAM, logging, key management và pipeline. Hãy ghi nhận từng quan hệ và quyền cụ thể thay vì chỉ lưu tên nhà cung cấp ở một danh sách tổng quát.

## 3. Xác định phạm vi và mức độ tin cậy

Không nên đánh giá một nhà cung cấp bằng một nhãn duy nhất như “được tin cậy”. Mức tin cậy phải gắn với mục đích, dữ liệu, quyền và kết nối cụ thể. Một dịch vụ có thể được phép nhận địa chỉ email để gửi thông báo nhưng không cần quyền đọc toàn bộ hộp thư hoặc truy cập hệ thống quản trị.

### 3.1. Xác định ranh giới của từng quan hệ

Với mỗi nhà cung cấp hoặc đối tác, xác định:

- Dịch vụ nào được sử dụng, trong môi trường nào và cho mục đích nghiệp vụ gì.
- Thành phần nào thuộc tổ chức và thành phần nào do nhà cung cấp vận hành.
- Ai khởi tạo kết nối, kết nối theo chiều nào và có được duy trì thường trực không.
- Dữ liệu nào được gửi, nhận, lưu trữ hoặc xử lý; dữ liệu có nhạy cảm hay có yêu cầu lưu trú không.
- Danh tính, token, khóa API hoặc chứng thư nào được trao đổi hay sử dụng.
- Quyền của nhà cung cấp và quyền tổ chức cấp cho tích hợp là gì.
- Nhà cung cấp phụ thuộc vào bên thứ tư nào có thể ảnh hưởng tới dịch vụ.
- Ai chịu trách nhiệm cấu hình, vá lỗi, giám sát, sao lưu, điều tra và thông báo sự cố.

Phạm vi cần phản ánh cả môi trường không phải production nếu môi trường đó có dữ liệu thật, secrets, kết nối nội bộ hoặc đường triển khai lên production. Một tenant thử nghiệm có thể trở thành đường vào đáng kể nếu nó dùng chung danh tính, khóa hoặc pipeline với môi trường thật.

### 3.2. Phân loại dữ liệu và quyền

Đánh giá dữ liệu và quyền riêng biệt. Một tích hợp có thể chỉ xử lý dữ liệu ít nhạy cảm nhưng lại có quyền gọi thao tác quản trị; một tích hợp khác có quyền đọc dữ liệu nhạy cảm nhưng không thể thay đổi hệ thống.

| Khía cạnh | Câu hỏi kiểm tra |
|---|---|
| Dữ liệu đầu vào | Tổ chức gửi loại dữ liệu nào cho nhà cung cấp? Có trường nào không cần thiết không? |
| Dữ liệu đầu ra | Dịch vụ trả về dữ liệu, sự kiện hay chỉ trạng thái? Có thể chứa nội dung do người dùng kiểm soát không? |
| Quyền truy cập | Tích hợp được đọc, ghi, xóa, quản trị hoặc tạo danh tính ở phạm vi nào? |
| Thông tin xác thực | Token có thời hạn không? Có thể giới hạn audience, scope, nguồn gọi và môi trường không? |
| Tính toàn vẹn | Làm sao xác minh nguồn gửi, chữ ký, phiên bản và tính toàn vẹn của dữ liệu hoặc artifact? |
| Lưu giữ và xóa | Dữ liệu tồn tại bao lâu, bản sao lưu được xử lý thế nào và việc xóa được xác nhận ra sao? |
| Truy vết | Có log đủ để xác định ai đã truy cập, thao tác gì và vào thời điểm nào không? |

Hãy áp dụng nguyên tắc tối thiểu: chỉ chia sẻ dữ liệu cần thiết và chỉ cấp quyền cần thiết cho mục đích đã xác định. Quyền rộng hoặc kéo dài phải có lý do, người phê duyệt, thời hạn và biện pháp giám sát.

### 3.3. Phân biệt trách nhiệm của hai bên

Việc nhà cung cấp vận hành một dịch vụ không có nghĩa là họ chịu trách nhiệm cho mọi cấu hình và cách sử dụng dịch vụ đó. Với mỗi thành phần, cần làm rõ ai chịu trách nhiệm:

- Bảo vệ hạ tầng vật lý và lớp nền tảng.
- Cấu hình tenant, mạng, quyền và chính sách chia sẻ.
- Quản lý tài khoản, MFA, token và khóa.
- Bảo vệ dữ liệu trong quá trình truyền, xử lý và lưu trữ.
- Cập nhật phần mềm, thư viện, image và thiết bị.
- Thu thập log, cảnh báo và điều tra hoạt động bất thường.
- Sao lưu, khôi phục, thông báo sự cố và hỗ trợ ứng phó.

Ma trận trách nhiệm cần được đối chiếu với hợp đồng, tài liệu dịch vụ và cấu hình đang triển khai. Nếu một hoạt động không có bên chịu trách nhiệm rõ ràng, đó là khoảng trống cần xử lý.

## 4. Lập bản đồ kết nối và đường tác động

Danh mục nhà cung cấp chỉ trả lời “đang dùng ai”. Bản đồ ranh giới cần trả lời thêm “kết nối bằng cách nào”, “điều gì đi qua” và “sự cố ở bên ngoài có thể lan tới đâu”.

Với mỗi quan hệ, mô tả:

1. **Nguồn và đích:** hệ thống, tenant, tài khoản hoặc dịch vụ nào khởi tạo và nhận kết nối.
2. **Kênh:** API, HTTPS, webhook, VPN, SSO, đồng bộ tệp, package hoặc thao tác hỗ trợ.
3. **Danh tính:** người dùng, service account, workload identity, token hoặc chứng thư được dùng.
4. **Dữ liệu:** loại dữ liệu và chiều truyền.
5. **Quyền:** hành động mà bên nhận có thể thực hiện.
6. **Ranh giới:** nơi dữ liệu hoặc quyền đi từ miền này sang miền khác.
7. **Kiểm soát:** xác thực, phân quyền, mã hóa, xác minh tính toàn vẹn, logging và giới hạn tác động.
8. **Chủ sở hữu:** nhóm chịu trách nhiệm và cách liên hệ khi có thay đổi hoặc sự cố.

Sơ đồ khái niệm sau minh họa một dịch vụ đặt hàng sử dụng nhiều nhà cung cấp:

```mermaid
flowchart LR
    U["Người dùng"] --> APP["Ứng dụng đặt hàng"]
    APP -->|"API, dữ liệu đơn hàng"| PAY["Nhà cung cấp thanh toán"]
    APP -->|"Địa chỉ giao hàng"| SHIP["Đối tác vận chuyển"]
    APP -->|"Email thông báo"| MAIL["Dịch vụ email SaaS"]
    IDP["Identity provider"] -->|"Danh tính và xác thực"| APP
    CI["Dịch vụ CI/CD"] -->|"Artifact và triển khai"| APP
    PAY -->|"Webhook trạng thái"| APP
    classDef org fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef vendor fill:#fff4e5,stroke:#b7791f,color:#553300
    class U,APP org
    class PAY,SHIP,MAIL,IDP,CI vendor
```

Trong triển khai thực tế, mỗi mũi tên cần có chủ sở hữu, giao thức, dữ liệu, danh tính, quyền và kiểm soát tương ứng. Đừng giả định rằng một kết nối chỉ truyền dữ liệu theo một chiều: webhook, callback hoặc đồng bộ hai chiều có thể tạo đường vào bổ sung.

### Ví dụ: webhook từ nhà cung cấp thanh toán

Ứng dụng gửi yêu cầu tạo giao dịch tới cổng thanh toán. Sau đó, nhà cung cấp gọi webhook để thông báo giao dịch hoàn tất. Ranh giới nằm ở cả yêu cầu gửi đi và callback gửi về.

Những câu hỏi cần xác minh gồm:

- Ứng dụng xác minh chứng thư hoặc danh tính của dịch vụ đích như thế nào?
- Webhook được xác thực bằng chữ ký hoặc cơ chế phù hợp nào?
- Ứng dụng có kiểm tra thời điểm, mã giao dịch và tính duy nhất để hạn chế phát lại hoặc xử lý lặp không?
- Dữ liệu callback có được kiểm tra cấu trúc và đối chiếu với giao dịch đã tạo không?
- Webhook chỉ có thể cập nhật trạng thái thanh toán hay còn có quyền thực hiện thao tác khác?
- Secrets dùng để xác minh webhook được lưu, xoay vòng và thu hồi ra sao?
- Log có đủ thông tin để điều tra mà không ghi lộ dữ liệu thanh toán hoặc secrets không?

Nếu callback được xử lý với quyền rộng, dữ liệu từ bên ngoài có thể tác động tới nhiều thành phần hơn chức năng thanh toán. Thu hẹp quyền của bộ xử lý, giới hạn dữ liệu và tách luồng xử lý giúp giới hạn tác động khi ranh giới bị lạm dụng.

## 5. Đánh giá rủi ro và ưu tiên kiểm soát

Mức độ quan trọng của một ranh giới phụ thuộc vào khả năng tiếp cận, dữ liệu, quyền, mức kết nối và khả năng phát hiện hoặc cô lập. Có thể dùng các yếu tố sau để đánh giá:

| Yếu tố | Dấu hiệu cần chú ý |
|---|---|
| Mức phơi bày | Kết nối công khai, webhook nhận từ Internet, VPN liên tổ chức hoặc cổng hỗ trợ từ xa |
| Độ nhạy dữ liệu | Dữ liệu cá nhân, bí mật kinh doanh, thông tin xác thực hoặc dữ liệu tài chính được chia sẻ |
| Mức đặc quyền | Nhà cung cấp có thể quản trị tenant, truy cập dữ liệu rộng hoặc triển khai mã |
| Mức phụ thuộc | Dịch vụ là thành phần thiết yếu, có nhiều hệ thống phụ thuộc hoặc có bên thứ tư chưa rõ |
| Khả năng kiểm soát | Thiếu MFA, phân quyền chi tiết, xác minh chữ ký, giới hạn mạng hoặc log |
| Khả năng phục hồi | Khó thu hồi quyền, chuyển nhà cung cấp, khôi phục dữ liệu hoặc duy trì hoạt động khi dịch vụ ngừng |
| Tính minh bạch | Không rõ vị trí xử lý dữ liệu, lịch sử thay đổi, trách nhiệm hoặc quy trình thông báo sự cố |

Không nên chỉ dựa vào chứng nhận hoặc bảng câu hỏi do nhà cung cấp cung cấp. Chúng là nguồn bằng chứng hữu ích nhưng cần đối chiếu với phạm vi dịch vụ thực tế, cấu hình tích hợp và yêu cầu của tổ chức. Một chứng nhận ở cấp công ty không tự động chứng minh rằng tenant của tổ chức đã được cấu hình đúng.

Ví dụ, có thể ưu tiên xử lý như sau:

| Tình huống | Vì sao cần ưu tiên | Hướng xử lý |
|---|---|---|
| Công cụ hỗ trợ bên ngoài có quyền quản trị production thường trực | Quyền cao và có đường truy cập trực tiếp tới hệ thống trọng yếu | Chuyển sang truy cập theo yêu cầu, MFA, phê duyệt, thời hạn ngắn và ghi log phiên |
| SaaS có quyền OAuth đọc toàn bộ thư và tệp dù chỉ cần gửi thông báo | Phạm vi dữ liệu và quyền vượt quá mục đích | Thu hẹp scope, loại bỏ quyền không dùng, rà soát token và dữ liệu đã đồng bộ |
| Webhook đối tác không xác minh chữ ký | Nguồn dữ liệu không được xác thực đáng tin cậy | Xác minh nguồn, chữ ký và tính mới của sự kiện; kiểm tra dữ liệu và giới hạn chức năng |
| Pipeline phụ thuộc package không ghim phiên bản hoặc nguồn | Thành phần bên ngoài có thể thay đổi mà không được kiểm soát | Ghim phiên bản, kiểm tra nguồn và tính toàn vẹn, rà soát dependency và xác minh artifact |
| Nhà cung cấp phụ thuộc bên thứ tư chưa được làm rõ | Có thể tồn tại thêm nơi xử lý dữ liệu hoặc điểm truy cập | Yêu cầu làm rõ chuỗi phụ thuộc, phạm vi dữ liệu và trách nhiệm liên quan |

Việc đánh giá nên ghi rõ bằng chứng và độ tin cậy của kết luận. Nếu chưa biết nhà cung cấp lưu dữ liệu ở đâu hoặc có bên thứ tư nào tham gia, hãy ghi nhận đó là khoảng trống thông tin và xác định người chịu trách nhiệm làm rõ.

## 6. Kiểm soát ranh giới bên thứ ba

Các kiểm soát nên được áp dụng theo mục đích và khả năng của từng tích hợp:

### Danh tính và quyền truy cập

- Dùng tài khoản hoặc workload identity riêng cho từng tích hợp; tránh chia sẻ tài khoản giữa nhiều nhà cung cấp.
- Bật MFA cho truy cập tương tác và đặc quyền khi dịch vụ hỗ trợ.
- Cấp quyền tối thiểu, giới hạn theo tài nguyên và hành động, tách quyền đọc với quyền ghi.
- Dùng token có thời hạn và scope giới hạn; ưu tiên cơ chế cấp quyền ngắn hạn khi khả thi.
- Rà soát người dùng, nhóm, ứng dụng OAuth, service account và khóa theo lịch.
- Thu hồi ngay quyền, token và chứng thư khi quan hệ hoặc nhu cầu truy cập kết thúc.

### Mạng và kết nối

- Chỉ cho phép nguồn, đích, cổng và giao thức cần thiết.
- Tách kết nối của nhà cung cấp khỏi vùng quản trị hoặc dữ liệu nhạy cảm khi có thể.
- Dùng kênh mã hóa và xác thực đầu cuối phù hợp; xác minh danh tính máy chủ hoặc hai phía theo yêu cầu.
- Tránh kết nối mạng rộng chỉ vì một tích hợp cần truy cập một dịch vụ cụ thể.
- Theo dõi thay đổi địa chỉ, chứng thư, endpoint và cấu hình kết nối.

### Dữ liệu và API

- Chỉ gửi trường dữ liệu cần thiết cho mục đích đã phê duyệt.
- Xác thực cấu trúc, kích thước, định dạng và nguồn của dữ liệu nhận vào.
- Xác minh chữ ký hoặc cơ chế xác thực của webhook; xử lý sự kiện lặp và phát lại an toàn.
- Giới hạn tốc độ, số lượng và phạm vi thao tác của API.
- Quy định thời hạn lưu giữ, vị trí xử lý, sao lưu và xóa dữ liệu.
- Không ghi token, khóa, mật khẩu hoặc dữ liệu nhạy cảm không cần thiết vào log.

### Phần mềm và chuỗi cung ứng

- Kiểm soát nguồn package, dependency, container image và plugin được sử dụng.
- Ghim phiên bản phù hợp, rà soát lỗ hổng và cập nhật theo quy trình.
- Xác minh chữ ký, checksum, provenance hoặc bằng chứng nguồn gốc artifact khi có hỗ trợ.
- Giới hạn quyền của runner và pipeline; không để mã hoặc dependency không tin cậy truy cập secrets triển khai.
- Duy trì danh mục thành phần phần mềm và theo dõi thông báo ảnh hưởng từ nhà cung cấp.

### Giám sát và ứng phó

- Thu thập log xác thực, cấp quyền, thay đổi cấu hình, truy cập dữ liệu và thao tác quản trị liên quan.
- Gắn hoạt động với nhà cung cấp, danh tính, tích hợp và chủ sở hữu cụ thể.
- Đặt cảnh báo cho quyền mới, token bất thường, truy cập ngoài lịch hoặc thay đổi endpoint.
- Thống nhất kênh liên hệ, thời hạn thông báo, cách bảo toàn bằng chứng và trách nhiệm phối hợp khi xảy ra sự cố.
- Chuẩn bị khả năng vô hiệu hóa tích hợp, thu hồi thông tin xác thực hoặc chuyển sang phương án dự phòng.

## 7. Quản lý vòng đời nhà cung cấp và tích hợp

Ranh giới bên thứ ba cần được kiểm soát từ lúc đề xuất sử dụng đến khi chấm dứt. Quy trình nên gắn với thay đổi kỹ thuật và trách nhiệm nghiệp vụ.

| Giai đoạn | Việc cần thực hiện | Bằng chứng cần lưu |
|---|---|---|
| Trước khi sử dụng | Xác định mục đích, dữ liệu, quyền, phụ thuộc, yêu cầu pháp lý và mức quan trọng | Đánh giá nhà cung cấp, phê duyệt nghiệp vụ và bảo mật |
| Thiết kế tích hợp | Xác định luồng dữ liệu, ranh giới, danh tính, quyền và kiểm soát | Sơ đồ luồng, cấu hình dự kiến, ma trận trách nhiệm |
| Kích hoạt | Cấu hình tenant, secrets, mạng, scope và log; kiểm tra bằng tài khoản thử phù hợp | Biên bản kiểm tra, danh sách quyền, chủ sở hữu |
| Vận hành | Theo dõi truy cập, thay đổi dịch vụ, sự cố và quyền; rà soát định kỳ | Nhật ký, cảnh báo, đánh giá lại và ngoại lệ |
| Thay đổi | Đánh giá lại khi thêm dữ liệu, quyền, endpoint, bên thứ tư hoặc môi trường | Hồ sơ thay đổi và kết quả phê duyệt |
| Chấm dứt | Thu hồi tài khoản, token, khóa, VPN, quyền OAuth; xử lý dữ liệu và bản sao | Xác nhận thu hồi, xác nhận xóa hoặc phương án lưu trữ hợp lệ |

Chấm dứt hợp đồng không tự động đóng mọi đường truy cập. Token có thể còn hiệu lực, tài khoản nhà thầu có thể chưa bị khóa, webhook vẫn có thể gọi endpoint, và dữ liệu có thể còn trong bản sao lưu. Vì vậy, cần có danh sách kỹ thuật để kiểm tra và xác nhận từng loại kết nối đã được xử lý.

## 8. Theo dõi thay đổi và kiểm thử có phạm vi

Ranh giới bên thứ ba có thể thay đổi khi nhà cung cấp cập nhật API, chuyển vùng xử lý dữ liệu, thay đổi chứng thư, bổ sung bên thứ tư hoặc điều chỉnh quyền mặc định. Tổ chức cần có cách phát hiện và đánh giá những thay đổi đó.

Nên theo dõi:

- Nhà cung cấp, dịch vụ, tenant, endpoint và chủ sở hữu mới.
- Thay đổi scope OAuth, role IAM, tài khoản dịch vụ, khóa và chứng thư.
- Thay đổi luồng dữ liệu, loại dữ liệu, vị trí xử lý hoặc thời hạn lưu giữ.
- Thay đổi kết nối mạng, webhook, package registry và pipeline.
- Thông báo sự cố, lỗ hổng, ngừng dịch vụ và thay đổi trong chuỗi phụ thuộc.
- Ngoại lệ bảo mật, quyền truy cập quá hạn và tích hợp không còn chủ sở hữu.

Kiểm thử cần nằm trong phạm vi được tổ chức và bên liên quan cho phép. Xác minh cấu hình tenant, kiểm tra quyền tích hợp, thử webhook trong môi trường phù hợp hoặc đánh giá khả năng thu hồi token là những cách kiểm tra có thể lên kế hoạch rõ ràng. Không tự ý quét, khai thác hoặc thử xâm nhập hạ tầng của nhà cung cấp hay khách hàng khác khi chưa có ủy quyền và phạm vi cụ thể.

Sau kiểm thử, ghi lại mục tiêu, môi trường, thời điểm, phương pháp, kết quả, bằng chứng và hành động khắc phục. Nếu một kiểm soát phụ thuộc vào nhà cung cấp và tổ chức không thể tự xác minh, hãy ghi rõ bằng chứng nhận được, giới hạn của nó và trách nhiệm theo dõi tiếp.

## 9. Ví dụ thực tế: tích hợp dịch vụ phân tích SaaS

Một ứng dụng web muốn gửi sự kiện sử dụng tới dịch vụ phân tích SaaS. Nhóm phát triển tạo một tích hợp để gửi mã người dùng, tên trang và một số thuộc tính sự kiện. Dịch vụ SaaS yêu cầu quyền đọc hồ sơ người dùng để bổ sung thông tin.

Khi rà soát ranh giới, nhóm nhận thấy mục tiêu chỉ cần thống kê hành vi tổng hợp nhưng scope được yêu cầu cho phép đọc nhiều trường hồ sơ. Đây là dấu hiệu quyền vượt quá mục đích. Nhóm lập bản đồ:

| Thành phần | Dữ liệu hoặc quyền | Câu hỏi kiểm soát |
|---|---|---|
| Ứng dụng web | Sự kiện sử dụng và mã định danh | Có thể loại bỏ hoặc giả danh hóa định danh trực tiếp không? |
| SDK phân tích | Thu thập và gửi sự kiện | Có gửi dữ liệu nhạy cảm vô tình qua thuộc tính sự kiện không? |
| Tenant SaaS | Nhận và lưu sự kiện | Ai có quyền quản trị, dữ liệu lưu ở đâu và bao lâu? |
| OAuth integration | Scope đọc hồ sơ | Có thể bỏ scope không cần thiết và dùng token giới hạn hơn không? |
| Nhà cung cấp phụ trợ | Hạ tầng và dịch vụ xử lý của SaaS | Có thông tin về bên thứ tư và cách họ xử lý dữ liệu không? |

Nhóm sau đó thu hẹp dữ liệu gửi, bỏ scope đọc hồ sơ, giới hạn quyền quản trị tenant, thiết lập thời hạn lưu dữ liệu, bật log truy cập và ghi nhận đầu mối thông báo sự cố. Nhóm kiểm tra lại rằng báo cáo phân tích vẫn đáp ứng mục đích nghiệp vụ. Danh mục tích hợp được cập nhật với chủ sở hữu, dữ liệu, quyền và ngày rà soát tiếp theo.

Ví dụ này cho thấy ranh giới bên thứ ba cần được đánh giá theo cấu hình tích hợp thực tế. Chỉ ghi “đã dùng nhà cung cấp SaaS được phê duyệt” sẽ bỏ sót dữ liệu, quyền và đường tác động được tạo ra bởi chính cấu hình của tổ chức.

## 10. Danh sách tự kiểm tra

Trước khi coi một ranh giới bên thứ ba đã được quản lý, hãy kiểm tra:

1. Đã xác định đúng nhà cung cấp, dịch vụ, tenant, chủ sở hữu và mục đích sử dụng chưa?
2. Đã biết dữ liệu nào đi qua ranh giới, theo chiều nào và được lưu trong bao lâu chưa?
3. Đã xác định danh tính, token, khóa, scope và quyền mà tích hợp sử dụng chưa?
4. Đã làm rõ thành phần nào do tổ chức, nhà cung cấp và bên thứ tư chịu trách nhiệm chưa?
5. Đã có kiểm soát cho xác thực, phân quyền, mạng, dữ liệu, logging và ứng phó chưa?
6. Đã có quy trình rà soát thay đổi và thu hồi quyền khi kết thúc quan hệ chưa?
7. Phạm vi kiểm thử đã được ủy quyền, ghi nhận và giới hạn rõ ràng chưa?
8. Có bằng chứng đủ mới để xác nhận cấu hình hiện tại phù hợp với mục đích không?

Nếu chưa trả lời được, hãy ghi rõ khoảng trống, tác động tiềm tàng, người phụ trách và thời hạn xử lý. Bản đồ ranh giới bên thứ ba tốt phải cho thấy tổ chức đang phụ thuộc vào ai, tin cậy điều gì, đường nào nối tới tài sản quan trọng và cách giới hạn tác động khi một bên hoặc một tích hợp gặp sự cố.
