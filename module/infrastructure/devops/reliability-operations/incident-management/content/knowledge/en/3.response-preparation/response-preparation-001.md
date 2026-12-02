# Lập danh mục dịch vụ và xác định chủ sở hữu vận hành

> **Chương:** Chuẩn bị ứng phó  
> **Bối cảnh:** Quản lý sự cố dịch vụ (DevOps Incident Management)

Một cảnh báo về tỷ lệ lỗi tăng đột biến chỉ thực sự hữu ích khi người trực biết **dịch vụ nào bị ảnh hưởng, ai có quyền xử lý, phải gọi ai nếu người đầu tiên không phản hồi và những hệ thống nào có thể bị tác động dây chuyền**. Danh mục dịch vụ (service catalog) và cơ chế xác định chủ sở hữu vận hành là phần chuẩn bị giúp biến tín hiệu giám sát thành hành động ứng phó có trách nhiệm.

Sau bài học, người học có thể:

- Xác định ranh giới của một dịch vụ cần quản lý trong quy trình ứng phó sự cố.
- Thiết kế bản ghi danh mục đủ thông tin để nhận diện ảnh hưởng, phân tuyến cảnh báo và phối hợp khôi phục.
- Phân biệt chủ sở hữu vận hành, nhóm trực sự cố, chủ sở hữu sản phẩm và Incident Commander.
- Thiết lập người chịu trách nhiệm chính, phương án dự phòng, tuyến leo thang và quy tắc chuyển giao.
- Duy trì và kiểm thử danh mục để thông tin vẫn sử dụng được khi có sự cố thực tế.

## 1. Vì sao phải chuẩn bị danh mục trước khi có sự cố?

Giả sử lúc 02:15, hệ thống giám sát báo tỷ lệ yêu cầu thất bại của luồng thanh toán tăng lên 30%. Nếu cảnh báo chỉ chứa tên máy chủ hoặc tên container, người trực có thể phải dò từ repository đến nhóm triển khai rồi tìm người có quyền rollback. Trong thời gian đó, các nhóm khác không biết có nên kích hoạt quy trình sự cố mức độ cao hay thông báo cho bộ phận hỗ trợ khách hàng.

Một bản ghi danh mục được chuẩn bị tốt giúp trả lời ngay:

| Câu hỏi lúc xảy ra sự cố | Thông tin cần tìm trong danh mục |
| --- | --- |
| Dịch vụ nào đang lỗi? | Mã dịch vụ ổn định, tên dễ hiểu, môi trường và phạm vi cung cấp |
| Người dùng hoặc hoạt động kinh doanh nào chịu ảnh hưởng? | Năng lực nghiệp vụ, mức độ quan trọng, phụ thuộc và chỉ số chất lượng |
| Ai nhận cảnh báo đầu tiên? | Tuyến trực (on-call), lịch trực còn hiệu lực và kênh gọi khẩn cấp |
| Nếu không ai phản hồi thì sao? | Người hoặc nhóm dự phòng, tuyến leo thang, thời hạn leo thang |
| Ai quyết định thay đổi khẩn cấp cho dịch vụ? | Chủ sở hữu vận hành và quyền quyết định đã được phân định |
| Người xử lý bắt đầu từ đâu? | Dashboard, log, trace, runbook, hướng dẫn rollback và cách kiểm tra khôi phục |
| Cần kéo thêm đội nào vào cuộc? | Phụ thuộc thượng nguồn/hạ nguồn và chủ sở hữu của từng phụ thuộc |

Danh mục dịch vụ là **nguồn tra cứu vận hành**; nó không tự phát hiện sự cố và không thay thế lịch trực, hệ thống giám sát hay runbook. Giá trị của nó nằm ở các liên kết đã được kiểm chứng tới những hệ thống đó.

## 2. Xác định đúng đơn vị được đưa vào danh mục

### 2.1. Phân biệt dịch vụ, thành phần kỹ thuật và tài sản

- **Dịch vụ (service):** Chức năng có đầu ra và kỳ vọng chất lượng xác định được, ví dụ “Đặt hàng”, “Thanh toán”, “Xác thực người dùng”. Có thể là dịch vụ hướng khách hàng hoặc dịch vụ nền tảng nội bộ.
- **Thành phần kỹ thuật (component):** API, worker, job, database, queue hoặc cụm Kubernetes góp phần cung cấp dịch vụ. Một dịch vụ có thể gồm nhiều thành phần.
- **Tài sản/cấu hình (asset/CI):** Máy chủ, tài khoản đám mây, chứng chỉ, kho mã nguồn hoặc cấu hình được quản lý. Các đối tượng này có thể nằm trong CMDB hoặc inventory hạ tầng.
- **Năng lực nghiệp vụ (business capability):** Kết quả mà tổ chức cần, ví dụ “hoàn tất đơn hàng”; có thể được nhiều dịch vụ cùng cung cấp.

Không nên tạo một bản ghi dịch vụ riêng cho mỗi pod tạm thời; cũng không nên gom toàn bộ nền tảng vào một bản ghi “Backend” nếu các nhóm trực và cơ chế khôi phục khác nhau. Một ranh giới dịch vụ phù hợp có **đầu ra, khả năng đo lường, người chịu trách nhiệm và quy trình ứng phó** tương đối độc lập.

### 2.2. Quy tắc chọn ranh giới

Hãy đặt các câu hỏi sau cho từng ứng viên:

1. Khi thành phần này hỏng, có xác định được **ảnh hưởng thực tế** và cách kiểm tra đã phục hồi chưa?
2. Có **một nhóm chịu trách nhiệm vận hành chính** và tuyến trực rõ ràng không?
3. Có thể chỉ ra dashboard, cảnh báo và runbook cho nó không?
4. Nó có vòng đời triển khai/khôi phục đủ độc lập để người trực hành động không?
5. Các thành phần con có cùng chủ sở hữu và cùng quy trình ứng phó hay cần tách riêng?

Ví dụ, “Checkout API” và “Checkout Queue Consumer” có thể là hai thành phần trong dịch vụ “Checkout” nếu cùng đội trực, cùng SLO và được khôi phục theo một runbook. Nếu consumer xử lý bất đồng bộ, có đội vận hành riêng và sự cố có biểu hiện/biện pháp khắc phục khác, tách thành hai bản ghi dịch vụ rồi liên kết chúng sẽ hữu ích hơn.

**Nguyên tắc thực dụng:** Danh mục phải đủ chi tiết để định tuyến đúng người xử lý, nhưng đủ ổn định để không đổi mã dịch vụ mỗi lần thay tên container, repository hoặc nhà cung cấp.

## 3. Thiết kế bản ghi danh mục phục vụ ứng phó

Không phải thông tin nào cũng cần có ngay ngày đầu. Có thể bắt đầu bằng bộ trường **bắt buộc để ứng phó**, sau đó bổ sung trường để đánh giá rủi ro và tối ưu vận hành.

| Nhóm thông tin | Trường cốt lõi | Mục đích khi xảy ra sự cố |
| --- | --- | --- |
| Nhận diện | **service_id**, tên, mô tả, môi trường, phạm vi vùng triển khai | Tra cứu thống nhất giữa cảnh báo, log, tài liệu và ticket |
| Ảnh hưởng | Chức năng/người dùng phục vụ, mức độ quan trọng, chỉ báo sức khỏe | Đánh giá mức độ ảnh hưởng ban đầu |
| Sở hữu | **operational_owner_team**, đầu mối chịu trách nhiệm, đội hỗ trợ | Xác định bên chịu trách nhiệm cuối cùng cho khả năng vận hành |
| Trực và leo thang | **oncall_route**, backup route, điều kiện và thời hạn leo thang | Gọi được người có khả năng xử lý ngoài giờ |
| Thao tác | Dashboard, log/trace, **runbook**, hướng dẫn rollback hoặc failover | Rút ngắn thời gian điều tra, giảm thiểu và phục hồi |
| Quan hệ hệ thống | Phụ thuộc đi/đến, hệ thống bên thứ ba, đội phụ trách từng phụ thuộc | Dự đoán ảnh hưởng lan truyền và gọi đúng đội |
| Quản trị | Nguồn dữ liệu chuẩn, người xác minh, ngày xác minh gần nhất | Phát hiện thông tin lỗi thời và truy vết thay đổi |

Các trường mở rộng thường có giá trị:

- **SLI/SLO:** Chỉ số đo trải nghiệm và mục tiêu chất lượng, như tỷ lệ yêu cầu thành công hoặc độ trễ. Có ích để phát hiện suy giảm và xác nhận khôi phục.
- **RTO/RPO:** Mục tiêu thời gian khôi phục và mức mất dữ liệu có thể chấp nhận đối với các kịch bản cần khôi phục thảm họa. Đây là mục tiêu khác SLO; không nên dùng thay thế cho nhau.
- **Dữ liệu nhạy cảm và nghĩa vụ tuân thủ:** Phân loại ở mức đủ cho quyết định ứng phó, tránh đưa thông tin mật hoặc khóa truy cập vào danh mục.
- **Lịch bảo trì và phụ thuộc hạ tầng:** Giúp đối chiếu sự cố với thay đổi đã lên kế hoạch.
- **Liên kết tới quy trình giao tiếp:** Nhóm cập nhật tình trạng, đầu mối liên hệ với khách hàng, trang trạng thái nếu có.

### 3.1. Quy ước mã và dữ liệu chuẩn

Mỗi dịch vụ cần một **mã duy nhất, ổn định**, ví dụ **checkout-api**, được tái sử dụng trong nhãn metric, log, tracing, alert rule, hệ thống trực và ticket. Tên hiển thị được phép thay đổi mà không làm mất lịch sử. Nếu một mã được dùng cho nhiều môi trường, phải bổ sung nhãn môi trường như **production**, **staging**; cảnh báo phải chỉ rõ cả mã dịch vụ lẫn môi trường.

Liên kết trong danh mục nên trỏ tới địa chỉ chuẩn đang được quản lý. Không sao chép lịch trực thủ công thành tên một cá nhân cố định: sau mỗi lần đổi ca hoặc nhân sự, danh mục sẽ sai. Trường **oncall_route** nên dẫn tới lịch trực đang hoạt động; thông tin **operational_owner_team** vẫn phải là đội có trách nhiệm dài hạn.

### 3.2. Phân loại mức độ quan trọng

Mức độ quan trọng của dịch vụ (**service criticality**) là thuộc tính phục vụ lập kế hoạch. Nó **không tự động bằng mức độ nghiêm trọng của một incident cụ thể**: một lỗi nhỏ trên dịch vụ rất quan trọng có thể gây ảnh hưởng thấp, trong khi lỗi diện rộng trên dịch vụ thông thường có thể cần phản ứng khẩn cấp.

Có thể dùng phân loại tham khảo sau và điều chỉnh theo chính sách tổ chức:

| Nhóm | Tiêu chí tham khảo | Kỳ vọng chuẩn bị |
| --- | --- | --- |
| **C1 – Tối quan trọng** | Gián đoạn trực tiếp giao dịch cốt lõi, bảo mật hoặc nghĩa vụ pháp lý với tác động lớn | Phân tuyến 24/7 khi cần, diễn tập, backup rõ ràng, kiểm thử khôi phục định kỳ |
| **C2 – Quan trọng** | Làm suy giảm đáng kể chức năng chính hoặc nhiều dịch vụ khác | Có trực/leo thang theo cam kết, SLI và runbook |
| **C3 – Hỗ trợ** | Ảnh hưởng có giới hạn, có phương án thủ công hoặc thời gian xử lý linh hoạt | Đầu mối vận hành, mức giám sát và thời hạn xử lý rõ ràng |

Đánh giá dựa trên số người dùng bị ảnh hưởng, tác động doanh thu, tính toàn vẹn dữ liệu, nghĩa vụ bảo mật, phụ thuộc dây chuyền và thời gian có thể chấp nhận gián đoạn. Cần ghi **lý do phân loại** để người tiếp nhận hiểu được, thay vì chỉ gắn nhãn “critical”.

## 4. Xác định chủ sở hữu vận hành và quyền hạn

Một dịch vụ có thể do nhiều nhóm đóng góp mã nguồn, nhưng phải có **một nhóm chủ sở hữu vận hành chính** chịu trách nhiệm bảo đảm có người tiếp nhận và phối hợp khi xảy ra sự cố. “Chủ sở hữu” ở đây là **trách nhiệm có thể kiểm chứng**, không nhất thiết là người viết nhiều mã nhất.

| Vai trò | Trách nhiệm chính | Điều cần tránh nhầm lẫn |
| --- | --- | --- |
| **Chủ sở hữu vận hành (operational owner)** | Duy trì khả năng vận hành, lịch trực, dashboard, runbook, phương án khôi phục và bản ghi danh mục; bảo đảm đội xử lý được gọi đúng | Không phải lúc nào cũng là người đang trực hoặc người chỉ huy toàn bộ incident |
| **Người/đội trực (on-call responder)** | Nhận cảnh báo, xác minh, giảm thiểu, thực hiện thao tác trong phạm vi được ủy quyền và leo thang kịp thời | Không mặc nhiên chịu trách nhiệm một mình về mọi dịch vụ liên đới |
| **Chủ sở hữu sản phẩm/nghiệp vụ (product/business owner)** | Xác định tác động tới khách hàng, mức ưu tiên nghiệp vụ, quyết định chấp nhận rủi ro theo thẩm quyền | Không thay đội kỹ thuật thao tác hạ tầng khi chưa có quyền/năng lực |
| **Incident Commander (IC)** | Điều phối mục tiêu khôi phục, phân công, duy trì nhận thức tình huống, quyết định khi cần leo thang và tổ chức liên lạc theo quy trình | Không đồng nhất với chủ sở hữu vận hành; một incident có thể ảnh hưởng nhiều dịch vụ |
| **Đội phụ thuộc hoặc nhà cung cấp** | Xử lý phần dịch vụ trong phạm vi sở hữu; cung cấp dữ kiện, phương án thay thế và tiến độ | Không xóa trách nhiệm điều phối của đội nội bộ sở hữu dịch vụ |

### 4.1. Làm rõ trách nhiệm bằng RACI

Trong RACI: **R** (Responsible) thực hiện, **A** (Accountable) chịu trách nhiệm cuối cùng, **C** (Consulted) được tham vấn, **I** (Informed) được thông báo. Bảng dưới là ví dụ và phải thích nghi với cấu trúc thực tế; mỗi hoạt động cần một đầu mối **A** rõ ràng.

| Hoạt động | Chủ sở hữu vận hành | Đội trực | Chủ sở hữu nghiệp vụ | IC |
| --- | --- | --- | --- | --- |
| Duy trì bản ghi, runbook, quy tắc phân tuyến | A | R | C | I |
| Xác minh cảnh báo, thu thập dấu hiệu ban đầu | A | R | I | I |
| Phê duyệt phương án thay đổi khẩn cấp trong phạm vi dịch vụ | A | R | C | C |
| Đánh giá ảnh hưởng đối với khách hàng và ưu tiên nghiệp vụ | C | I | A/R | C |
| Điều phối incident nhiều đội và cập nhật tình trạng chung | C | R | C | A |
| Theo dõi biện pháp phòng ngừa tái diễn thuộc dịch vụ | A | R | C | I |

Trong ca trực đơn giản, một người có thể kiêm nhiều vai trò. Khi sự cố lan rộng, nên **chỉ định IC riêng** để người kỹ thuật tập trung điều tra. Quyền thực hiện rollback, cô lập traffic, tắt tính năng hoặc thay đổi cấu hình cần được diễn đạt trong runbook và chính sách vận hành; không suy đoán chỉ từ nhãn “owner”.

### 4.2. Chủ sở hữu chính, dự phòng và leo thang

Mỗi dịch vụ production cần trả lời được bốn câu hỏi:

1. **Ai được gọi đầu tiên?** Một tuyến trực gắn với lịch thực tế và kênh báo động có xác nhận nhận việc.
2. **Bao lâu không phản hồi thì leo thang?** Có ngưỡng cụ thể, dựa trên mức quan trọng và chính sách trực.
3. **Ai nhận việc kế tiếp?** Đội trực dự phòng hoặc quản lý kỹ thuật có khả năng huy động người xử lý.
4. **Nếu có tranh chấp ranh giới thì ai giữ trách nhiệm?** Chủ sở hữu của dịch vụ đang phát cảnh báo tiếp tục điều phối cho đến khi bên nhận mới xác nhận chuyển giao.

Ví dụ chính sách nội bộ cho dịch vụ C1 có thể là: hệ thống gọi tuyến trực chính; sau **5 phút** chưa xác nhận thì gọi tuyến dự phòng; tiếp tục **5 phút** chưa có người nhận thì báo người quản lý trực và kích hoạt quy trình incident theo chính sách. Các mốc này **chỉ là ví dụ thiết kế**, phải điều chỉnh theo khả năng tổ chức và cam kết hỗ trợ. Đo lường tỷ lệ xác nhận và thời gian phản hồi để biết tuyến leo thang có hoạt động hay không.

Một địa chỉ email nhóm thường phù hợp cho trao đổi thông thường, nhưng có thể không đủ làm kênh gọi khẩn cấp. Cần kiểm thử từ sự kiện cảnh báo tới thiết bị và người đang trực, bao gồm ngày nghỉ, thời gian ngoài giờ và tình huống người trực không phản hồi.

## 5. Ghi nhận phụ thuộc để biết cần gọi thêm ai

Sự cố không tuân theo ranh giới tổ chức. Danh mục nên mô tả ít nhất **phụ thuộc trực tiếp**, chiều phụ thuộc, tác dụng khi phụ thuộc lỗi và đội sở hữu. Nên phân biệt:

- **Upstream (bên gọi/tiêu thụ):** Những dịch vụ phụ thuộc vào dịch vụ đang xét; chúng có thể bị ảnh hưởng khi dịch vụ này lỗi.
- **Downstream (bên được gọi/phụ thuộc):** Những dịch vụ mà dịch vụ đang xét cần để hoạt động; chúng có thể là nguyên nhân gây lỗi dây chuyền.
- **Phụ thuộc dùng chung:** DNS, identity provider, network, cache, nền tảng sự kiện, công cụ triển khai và dịch vụ bên thứ ba. Một sự cố ở đây có thể tác động nhiều đội.

Ví dụ bản đồ phụ thuộc của luồng đặt hàng:

~~~mermaid
flowchart LR
    UI["Web / Mobile"] --> CHECKOUT["Checkout API"]
    CHECKOUT --> AUTH["Identity"]
    CHECKOUT --> PAY["Payment Gateway Adapter"]
    CHECKOUT --> STOCK["Inventory"]
    PAY --> PSP["Nhà cung cấp thanh toán"]
    CHECKOUT --> EVENTS["Order Events"]
    EVENTS --> NOTIFY["Notification Worker"]
~~~

Nếu tỷ lệ lỗi Checkout API tăng, người trực có thể kiểm tra tình trạng của Identity, Inventory và Payment Gateway Adapter, rồi gọi chủ sở hữu tương ứng. Việc có đường nối **không chứng minh nguyên nhân gốc**; nó là danh sách giả thuyết ưu tiên và giúp xác định phạm vi ảnh hưởng. Với các phụ thuộc quan trọng, nên ghi thêm **triệu chứng điển hình, cách giảm phụ thuộc** (circuit breaker, hàng đợi, chế độ suy giảm chức năng) và điều kiện phục hồi.

Danh mục có thể liên kết tới CMDB hoặc sơ đồ kiến trúc hiện có; không cần nhân bản mọi chi tiết tài sản. Đặc biệt, với dịch vụ SaaS hoặc nhà cung cấp ngoài, vẫn phải chỉ định **một chủ sở hữu nội bộ**, người nắm hợp đồng hỗ trợ, đường liên hệ khẩn cấp, phương án giảm ảnh hưởng và trách nhiệm cập nhật tình trạng.

## 6. Quy trình lập danh mục từng bước

### Bước 1 — Khám phá các dịch vụ thật sự đang chạy

Lập danh sách ứng viên từ hệ thống triển khai, kho mã, API gateway, service discovery, hạ tầng cloud, dashboard APM, DNS và tài liệu kiến trúc. Đối chiếu thêm với nhóm nghiệp vụ để tìm dịch vụ ít thay đổi nhưng vẫn quan trọng, cron job hoặc tích hợp bên thứ ba dễ bị bỏ sót.

Kết quả cần có **một danh sách dịch vụ**, không đơn thuần là danh sách máy chủ. Với mỗi ứng viên, xác định production hay non-production, người dùng/năng lực phục vụ và dấu hiệu đo lường sức khỏe.

### Bước 2 — Xác nhận ranh giới và mã dịch vụ

Phỏng vấn đội triển khai hoặc người hiểu hệ thống: “Khi cái này lỗi, ai bị ảnh hưởng?”, “Đội nào khôi phục?”, “Có thể kiểm thử độc lập không?”. Gộp hoặc tách bản ghi theo tiêu chí tại mục 2. Dùng mã ổn định, chuẩn hóa tên môi trường và mối quan hệ thành phần.

### Bước 3 — Gán chủ sở hữu có xác nhận

Đề xuất một nhóm chủ sở hữu vận hành chính cho từng dịch vụ, xác nhận với đại diện nhóm và người quản lý chịu trách nhiệm. Ghi lại nhóm hỗ trợ và bên cung cấp phụ thuộc. Dịch vụ **chưa có owner** phải nằm trong danh sách rủi ro có người được giao xử lý; không được lặng lẽ đặt “DevOps”, “Platform” hoặc “Unknown” làm owner mặc định nếu nhóm đó chưa chấp nhận.

### Bước 4 — Nối tới lịch trực và quy tắc leo thang

Kết nối bản ghi với hệ thống quản lý on-call, định nghĩa primary/backup và các mốc leo thang. Kiểm tra người trực thực tế có quyền truy cập dashboard, log, hạ tầng và công cụ giảm thiểu hay không. Với dịch vụ chỉ hỗ trợ giờ hành chính, phải ghi rõ **khung thời gian**, cách xử lý khẩn ngoài giờ và người ra quyết định.

### Bước 5 — Liên kết các tài liệu ứng phó

Mỗi bản ghi nên trỏ tới:

- Dashboard có thể quan sát triệu chứng và mức ảnh hưởng.
- Runbook về điều tra bước đầu, giảm thiểu, rollback/failover và kiểm tra khôi phục.
- Nguồn log/trace và cách truy vấn bằng mã dịch vụ, môi trường, request ID.
- Biểu đồ phụ thuộc và đầu mối liên hệ với các hệ thống liên đới.
- Hướng dẫn giao tiếp khi phải cập nhật trạng thái cho khách hàng hoặc bộ phận kinh doanh.

Nên lưu **đường dẫn và quyền truy cập**, không lưu mật khẩu, token hoặc dữ liệu cá nhân nhạy cảm ngay trong danh mục.

### Bước 6 — Kiểm thử bằng một tình huống giả định

Chọn một dịch vụ và giả lập sự kiện: “Ở production, 20% yêu cầu trả 5xx trong 10 phút lúc 02:00”. Đưa cảnh báo cho người không thuộc đội triển khai và yêu cầu họ dùng danh mục để:

1. Nhận diện mã dịch vụ và đối tượng bị ảnh hưởng.
2. Tìm tuyến trực, gọi người nhận việc và kiểm tra nhánh dự phòng.
3. Mở dashboard/runbook có quyền truy cập phù hợp.
4. Xác định ít nhất hai phụ thuộc đáng kiểm tra.
5. Chỉ ra ai quyết định giảm thiểu, ai điều phối nếu incident ảnh hưởng nhiều đội.
6. Đề xuất tín hiệu cần quan sát để công bố dịch vụ đã khôi phục.

Nếu người tham gia không tìm được một thông tin trong thời gian chấp nhận được, đó là **lỗi chất lượng danh mục** cần sửa ngay.

### Bước 7 — Công bố, đồng bộ và duy trì

Chọn **một nguồn dữ liệu chuẩn** và chủ sở hữu cập nhật. Nguồn đó có thể là tệp cấu hình được review trong Git, hệ thống service catalog hoặc CMDB có trường phù hợp. Khi cần nhiều hệ thống, xác định rõ nguồn chuẩn cho từng thuộc tính: catalog cho owner và metadata, hệ thống on-call cho lịch trực hiện tại, dashboard cho số liệu thời gian thực.

Tích hợp thay đổi danh mục vào quy trình tạo dịch vụ, chuyển đội sở hữu, thay đổi lịch trực, triển khai vùng mới và ngừng dịch vụ. Khi một dịch vụ ngừng hoạt động, đánh dấu vòng đời, giữ lịch sử để phục vụ postmortem và xóa tuyến cảnh báo đã hết hiệu lực theo quy trình.

## 7. Ví dụ bản ghi dịch vụ có thể dùng làm mẫu

Ví dụ dưới đây là **dữ liệu minh họa** cho một dịch vụ giả định; đường dẫn và tên nhóm cần thay bằng nguồn thật trong tổ chức. Cấu trúc YAML chỉ là một schema tham khảo, không hàm ý phần mềm nào tự hiểu toàn bộ trường này.

~~~yaml
service_id: checkout-api
display_name: Checkout API
description: Tiep nhan va xac nhan yeu cau tao don hang
lifecycle: production
environment: production
regions:
  - ap-southeast-1

business_capability: Hoan tat don hang
criticality: C1
criticality_reason: Loi tren checkout co the chan giao dich truc tiep

operational_owner_team: commerce-reliability
product_owner_team: commerce-product
supporting_teams:
  - platform-runtime

oncall:
  primary_route: commerce/checkout-primary
  backup_route: commerce/checkout-backup
  escalation_after_minutes: 5
  manager_escalation_after_additional_minutes: 5
  coverage: 24x7

observability:
  health_indicator: ty_le_checkout_thanh_cong
  availability_slo: "99.95% trong cua so 30 ngay"
  dashboard: catalog://checkout-api/dashboard
  logs: catalog://checkout-api/logs
  traces: catalog://checkout-api/traces

response:
  runbook: docs://runbooks/checkout-api
  rollback_guide: docs://runbooks/checkout-api#rollback
  recovery_check: docs://runbooks/checkout-api#verify
  communication_guide: docs://incidents/communication

dependencies:
  downstream:
    - service_id: identity
      owner_team: identity-operations
    - service_id: payment-adapter
      owner_team: payments-reliability
    - service_id: inventory
      owner_team: fulfillment-platform
  upstream:
    - service_id: storefront
      owner_team: web-platform

catalog_maintainer: commerce-reliability
last_verified_on: "2026-11-20"
~~~

**Cách đọc bản ghi khi nhận cảnh báo:** Dựa vào **checkout-api** và **production** để mở đúng hồ sơ; dùng **primary_route** để gọi đội trực; kiểm tra **dashboard**, log và runbook; nếu không ai xác nhận trong ngưỡng quy định thì chuyển **backup_route**; đối chiếu ba downstream để thu hẹp giả thuyết; dùng **recovery_check** để xác nhận khôi phục. Trường **last_verified_on** cho biết thời điểm đã rà soát metadata, không chứng minh lịch trực hiện tại còn chính xác; lịch trực phải được truy vấn từ hệ thống vận hành.

### 7.1. Khi chưa đủ dữ liệu

Không nên trì hoãn toàn bộ danh mục chỉ vì chưa có đầy đủ phụ thuộc hay SLO. Có thể ghi trạng thái **cần bổ sung** cho các trường chưa được xác minh, kèm người nhận việc và hạn xử lý. Tuy nhiên, bản ghi được coi là **sẵn sàng ứng phó production** tối thiểu phải có **mã dịch vụ, người chịu trách nhiệm, tuyến tiếp nhận cảnh báo hoạt động, tuyến dự phòng và cách bắt đầu điều tra**. Nếu thiếu các mục này, cần xem đó là rủi ro vận hành hiện hữu và có phương án tạm thời được chấp thuận.

## 8. Tình huống thực hành: Sự cố thanh toán ngoài giờ

**Bối cảnh:** Lúc 02:15, cảnh báo từ **checkout-api** ở production báo tỷ lệ lỗi 5xx trên 25% trong 10 phút. Bộ phận hỗ trợ nhận nhiều phản ánh “không tạo được đơn hàng”.

| Thời điểm minh họa | Hành động dựa trên danh mục | Kết quả cần đạt |
| --- | --- | --- |
| 02:15 | Hệ thống cảnh báo gắn service_id và environment, định tuyến tới **commerce/checkout-primary** | Cảnh báo tới đúng lịch trực |
| 02:17 | Người trực xác nhận; mở dashboard, log, trace và runbook | Nhận biết ảnh hưởng và thu thập dấu hiệu |
| 02:20 | Kiểm tra **payment-adapter**, **identity**, **inventory**; liên hệ đội sở hữu phụ thuộc có tín hiệu bất thường | Tạo giả thuyết có bằng chứng, tránh quy lỗi cảm tính |
| 02:23 | Khi ảnh hưởng lớn, theo chính sách tổ chức kích hoạt incident và chỉ định IC | Có người điều phối, đầu mối thông tin và mục tiêu khôi phục |
| 02:30 | Đội có quyền áp dụng biện pháp giảm thiểu đã được mô tả trong runbook; IC ghi mốc hành động và cập nhật tình trạng | Giảm tác động và giữ diễn biến sự kiện rõ ràng |
| Sau giảm thiểu | Theo dõi tỷ lệ giao dịch thành công, độ trễ và kiểm thử luồng đặt hàng từ góc nhìn người dùng | Xác nhận dịch vụ **đã thực sự khôi phục**, không chỉ process đã chạy |
| Sau sự cố | Chủ sở hữu cập nhật phụ thuộc/runbook, tham gia postmortem không đổ lỗi, giao hành động phòng ngừa | Cải tiến khả năng chuẩn bị cho lần sau |

Các mốc thời gian trong bảng chỉ minh họa diễn biến, không phải cam kết SLA. Nếu tuyến trực chính không xác nhận, quy trình leo thang ở mục 4.2 phải được kích hoạt **mà không phụ thuộc vào việc tìm người quen trong chat**.

Tình huống cũng cho thấy sự khác nhau giữa **owner của dịch vụ bị ảnh hưởng** và **owner của nguyên nhân kỹ thuật**. Nếu nguyên nhân nằm ở Payment Gateway Adapter, đội checkout vẫn phải theo dõi tác động tới luồng đặt hàng và phối hợp giao tiếp cho đến khi có chuyển giao rõ ràng; đội payments chịu trách nhiệm khôi phục phần thuộc phạm vi của họ.

## 9. Quy tắc kiểm soát chất lượng và vòng đời danh mục

Danh mục chỉ đáng tin khi được sử dụng và cập nhật. Có thể áp dụng các kiểm soát sau:

| Thời điểm | Kiểm soát | Bằng chứng |
| --- | --- | --- |
| **Tạo dịch vụ mới** | Có owner được xác nhận, mã dịch vụ, phân tuyến cảnh báo và hướng dẫn xử lý ban đầu trước khi tiếp nhận traffic quan trọng | Bản ghi được review, alert route thử thành công |
| **Đổi đội hoặc lịch trực** | Nhóm cũ và nhóm mới xác nhận trách nhiệm, quyền truy cập và thời điểm hiệu lực | Biên bản/bản thay đổi, chạy thử gọi tuyến mới |
| **Thay đổi kiến trúc** | Cập nhật phụ thuộc, nơi phát tín hiệu và phương án khôi phục | Sơ đồ phụ thuộc và runbook được cập nhật |
| **Sau incident** | So lại người đã nhận cảnh báo, tuyến leo thang thực tế và chỗ tra cứu bị thiếu | Hành động cải tiến có owner và hạn hoàn thành |
| **Rà soát định kỳ** | Đội sở hữu xác nhận dịch vụ vẫn chạy, quyền truy cập còn đủ, link còn hoạt động và backup còn hiệu lực | Ngày xác minh mới, kết quả thử nghiệm |
| **Ngừng dịch vụ** | Xác nhận không còn traffic/phụ thuộc, lưu lịch sử và xử lý tuyến cảnh báo cũ | Trạng thái retired và ghi nhận phê duyệt |

Những chỉ số theo dõi chất lượng danh mục có thể gồm:

- **Độ phủ sở hữu:** Số dịch vụ production có owner đã xác nhận / tổng số dịch vụ production.
- **Độ phủ phân tuyến:** Số dịch vụ production có primary và backup route đã kiểm thử / tổng số dịch vụ production.
- **Độ phủ hướng dẫn:** Số dịch vụ quan trọng có runbook truy cập được và bước xác minh khôi phục / tổng số dịch vụ quan trọng.
- **Độ mới metadata:** Tỷ lệ bản ghi được rà soát trong kỳ quy định và tỷ lệ liên kết lỗi.
- **Khả năng gọi được người:** Tỷ lệ thử gọi tuyến trực được xác nhận trong thời hạn mục tiêu.
- **Sai lệch phát hiện qua incident:** Số lần cảnh báo gửi nhầm đội, owner không rõ hoặc thiếu phụ thuộc làm trì hoãn điều tra.

Các tỷ lệ có mẫu số rõ ràng sẽ giúp phát hiện vấn đề sớm. Không nên tối ưu số lượng bản ghi đơn thuần: một danh mục 100% “đã điền owner” nhưng không gọi được ai lúc 02:00 vẫn thất bại.

### Các lỗi thường gặp

1. **Dùng tên người làm owner duy nhất:** Dữ liệu lỗi thời khi nhân sự nghỉ phép hoặc chuyển đội. Giải pháp: nhóm sở hữu ổn định và lịch trực theo ca.
2. **Mọi thứ thuộc chung nhóm “DevOps”:** Không rõ ai hiểu hệ thống để quyết định khôi phục. Giải pháp: một owner chính cho từng dịch vụ, DevOps/Platform đóng vai trò hỗ trợ nếu phù hợp.
3. **Có owner nhưng không có quyền xử lý:** Người nhận cảnh báo không xem được log hoặc không thể thực hiện runbook. Giải pháp: kiểm thử quyền truy cập trong diễn tập.
4. **Danh mục chỉ có phụ thuộc kỹ thuật, thiếu ảnh hưởng kinh doanh:** Khó phân cấp incident và chọn thứ tự ưu tiên. Giải pháp: gắn dịch vụ với năng lực nghiệp vụ và chỉ báo người dùng.
5. **Bản đồ phụ thuộc được vẽ một lần rồi bỏ:** Dẫn người trực điều tra sai hướng sau các lần tái cấu trúc. Giải pháp: yêu cầu cập nhật khi thay đổi kiến trúc và đối chiếu bằng telemetry.
6. **Cho rằng vendor tự chịu mọi trách nhiệm:** Không ai trong tổ chức liên hệ hỗ trợ hoặc cập nhật khách hàng. Giải pháp: chỉ định owner nội bộ cho tích hợp ngoài.
7. **Nhầm criticality với severity:** Mọi lỗi của dịch vụ C1 đều bị gán cùng mức incident. Giải pháp: dùng criticality để chuẩn bị; dùng **ảnh hưởng đang xảy ra** và chính sách phân cấp để đánh giá severity.

## 10. Bài tập áp dụng

**Đề bài:** Một nền tảng có ba dịch vụ: **Identity** (đăng nhập), **Checkout** (đặt hàng) và **Email Notification** (gửi thông báo sau đơn hàng). Checkout gọi Identity; Email Notification tiêu thụ sự kiện đặt hàng. Hiện Checkout có dashboard nhưng chưa có backup on-call; Email Notification có repository nhưng chưa ai nhận owner. Lúc nửa đêm, tỷ lệ checkout thất bại tăng 15% và hàng đợi email tồn đọng.

Hãy thực hiện:

1. Lập bản ghi tối thiểu cho ba dịch vụ, xác định upstream/downstream và nêu những thông tin **chưa được xác minh**.
2. Chỉ ra hai lỗ hổng sẵn sàng ứng phó cần xử lý trước, người chịu trách nhiệm giải quyết và cách kiểm thử sau khi sửa.
3. Đề xuất cách xác định owner cho Email Notification mà không tự động gán cho đội có repository hoặc một nhóm vận hành chung.
4. Giải thích vì sao chưa thể kết luận lỗi Email Notification là nguyên nhân khiến Checkout thất bại chỉ từ việc hai cảnh báo xuất hiện cùng lúc.
5. Mô tả bằng chứng cần có để xác nhận Checkout và Email Notification đã khôi phục từ góc nhìn người dùng hoặc kết quả nghiệp vụ.

**Gợi ý đối chiếu:** Backup on-call thiếu ở Checkout và owner chưa được xác nhận ở Email Notification là hai lỗ hổng trực tiếp. Cần ghi nhận owner theo trách nhiệm vận hành có xác nhận, dùng metric và trace để kiểm tra quan hệ nhân quả; trạng thái pod “Running” không đủ chứng minh giao dịch và thông báo hoạt động đúng.

## 11. Checklist nghiệm thu một dịch vụ sẵn sàng ứng phó

- [ ] Có **service_id** ổn định, mô tả ngắn, môi trường và nhóm người dùng/năng lực nghiệp vụ phục vụ.
- [ ] Có **một nhóm owner vận hành chính đã xác nhận**, cùng quy tắc chuyển giao trách nhiệm.
- [ ] Có **tuyến trực chính và dự phòng**; thử gọi thành công theo khung hỗ trợ đã công bố.
- [ ] Có **điều kiện và thời hạn leo thang** khi cảnh báo không được xác nhận.
- [ ] Có **dashboard, log/trace và runbook** mà người trực truy cập được.
- [ ] Có cách **giảm thiểu/rollback** phù hợp quyền hạn và cách **xác minh khôi phục** bằng SLI hoặc giao dịch mẫu.
- [ ] Có **mức độ quan trọng cùng lý do phân loại**, và biết cách đánh giá ảnh hưởng của incident thực tế.
- [ ] Có **phụ thuộc quan trọng, nhóm sở hữu phụ thuộc và phương án liên hệ nhà cung cấp** khi cần.
- [ ] Có **nguồn dữ liệu chuẩn, người duy trì, ngày xác minh** và quy trình cập nhật khi thay đổi.
- [ ] Ít nhất một người ngoài đội xây dựng dịch vụ đã **thử tra cứu và mô phỏng tuyến ứng phó** thành công.

Khi checklist này có bằng chứng kiểm chứng được, đội vận hành có cơ sở để tiếp nhận cảnh báo, xác định mức ảnh hưởng, tổ chức Incident Command, phối hợp giảm thiểu và xác nhận khôi phục. Những thiếu sót lộ ra trong diễn tập hoặc postmortem cần quay lại cập nhật danh mục, lịch trực và runbook để lần ứng phó sau nhanh và nhất quán hơn.
