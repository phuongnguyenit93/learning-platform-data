# Data custodian

Trong chương **Inventory dữ liệu**, một bản kiểm kê chỉ hữu ích khi mỗi tài sản dữ liệu có người chịu trách nhiệm rõ ràng. Biết hệ thống chứa dữ liệu gì, đặt ở đâu và có nhãn nhạy cảm nào mới trả lời được một phần câu hỏi. Để chính sách phân loại, tối thiểu hóa, masking, retention và xóa dữ liệu thực sự hoạt động, tổ chức còn phải biết **ai quản lý kỹ thuật và có khả năng thực thi các biện pháp bảo vệ trên từng nơi dữ liệu tồn tại**. Đây là vai trò **Data custodian**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Data custodian là mắt xích nối yêu cầu quản trị với các hoạt động vận hành cụ thể: cấu hình truy cập, mã hóa, log, backup, bản sao dữ liệu, dữ liệu kiểm thử, lịch giữ và cơ chế xóa. Vai trò này phải phối hợp với người quyết định mục đích và phạm vi sử dụng dữ liệu; bản thân quyền quản trị máy chủ hay cơ sở dữ liệu không đồng nghĩa với quyền tự quyết dữ liệu được thu thập hoặc chia sẻ cho ai.

> **Data custodian** là cá nhân hoặc nhóm được giao trông coi và vận hành kỹ thuật một tài sản dữ liệu hay môi trường lưu trữ, chịu trách nhiệm triển khai, duy trì, giám sát và cung cấp bằng chứng cho các kiểm soát dữ liệu trong phạm vi được phân công.

Tên chức danh có thể khác nhau giữa các tổ chức: database administrator, data platform team, application operations, cloud operations, analytics platform hay một nhóm kỹ thuật chuyên trách. Điều quan trọng trong inventory là **trách nhiệm và phạm vi thao tác có thể xác định, có đầu mối liên hệ, có khả năng bàn giao**, thay vì chỉ ghi một chức danh.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò Data custodian và phân biệt với Data owner, Data steward, Security/Privacy và bên cung cấp dịch vụ lưu trữ.
2. Xác định Data custodian cho một tài sản dữ liệu từ nguồn phát sinh tới database, cache, log, export, backup, phân tích và test.
3. Thiết kế các trường inventory mô tả trách nhiệm lưu ký, hệ thống, quyền truy cập, dữ liệu sao chép và điểm liên hệ.
4. Chuyển quyết định về classification, purpose limitation và retention thành cấu hình kỹ thuật và quy trình vận hành.
5. Xử lý tình huống nhiều đội cùng vận hành một tập dữ liệu hoặc dữ liệu được chuyển qua bên thứ ba.
6. Xây dựng bằng chứng kiểm soát, quy trình thay đổi custodian, xử lý sự cố và xác nhận xóa dữ liệu.

## 2. Data custodian thực sự chịu trách nhiệm gì?

Một tài sản dữ liệu cần được quản trị theo cả **giá trị nghiệp vụ** và **nơi tồn tại kỹ thuật**.

Ví dụ, bộ phận bán hàng quyết định dữ liệu nào là cần thiết để hoàn tất đơn hàng; bộ phận đó có thể là Data owner của dữ liệu đơn. Nhưng dữ liệu thực tế được lưu trong PostgreSQL, chỉ mục tìm kiếm, kho log, một bản xuất CSV và hệ thống backup. Đội hạ tầng hoặc ứng dụng có quyền cấu hình những nơi này là Data custodian trong phạm vi hệ thống của họ.

Các trách nhiệm cốt lõi của custodian:

- **Xác định và duy trì vị trí dữ liệu:** ghi nhận nơi lưu, luồng đưa vào/đưa ra, các bản sao kỹ thuật và các hệ thống phụ thuộc.
- **Triển khai kiểm soát truy cập:** cấu hình RBAC/ABAC, vai trò dịch vụ, quyền quản trị, cơ chế xác thực, thu hồi quyền và kiểm tra quyền đặc biệt theo chính sách được phê duyệt.
- **Bảo vệ khi lưu trữ và truyền tải:** thực hiện mã hóa phù hợp, quản lý tích hợp khóa, phân tách môi trường, bảo vệ cấu hình mạng và các bản snapshot.
- **Hạn chế dữ liệu được xử lý:** triển khai lọc trường, giới hạn export, masking/redaction, giảm dữ liệu trong log và pipeline kỹ thuật.
- **Thực thi vòng đời:** thiết lập retention, archival, TTL, xóa, xử lý bản sao, restore và ngoại lệ được phê duyệt.
- **Theo dõi và cung cấp bằng chứng:** lưu thay đổi cấu hình, kết quả job, cảnh báo truy cập bất thường, xác nhận xóa, kiểm thử phục hồi.
- **Phối hợp sự cố:** khoanh vùng tài sản bị ảnh hưởng, hỗ trợ điều tra, khắc phục và phục hồi trong phạm vi quyền kỹ thuật.
- **Duy trì khả năng bàn giao:** tài liệu hóa hệ thống, chủ sở hữu nghiệp vụ, runbook, cảnh báo và đầu mối trực vận hành.

**Giới hạn quyền hạn:** Custodian không tự đặt mục đích xử lý mới, không tự quyết định chia sẻ dữ liệu cho đối tác, không tự hạ mức phân loại hay kéo dài thời hạn lưu mà thiếu quyết định hợp lệ của chủ sở hữu dữ liệu và các bên có thẩm quyền.

## 3. Phân biệt các vai trò dễ nhầm

Các tổ chức có thể gộp hoặc chia nhỏ trách nhiệm, nhưng khi triển khai inventory nên phân biệt rõ vai trò, dù một cá nhân kiêm nhiều vị trí.

| Vai trò | Câu hỏi vai trò này giải quyết | Trọng tâm trách nhiệm | Ví dụ trong hệ thống đơn hàng |
|---|---|---|---|
| **Data owner** | Vì sao có dữ liệu, dùng vào việc gì, ai được phép dùng? | Chịu trách nhiệm nghiệp vụ, mục đích, phân loại, quyết định về sử dụng và chính sách giữ dữ liệu | Trưởng nghiệp vụ quản lý đơn hàng |
| **Data steward** | Dữ liệu được định nghĩa và ghi nhận thống nhất thế nào? | Metadata, từ điển dữ liệu, chất lượng, chuẩn đặt tên, hoàn thiện catalog và phối hợp quản trị | Nhân sự phụ trách chất lượng dữ liệu đơn hàng |
| **Data custodian** | Dữ liệu hiện ở đâu và biện pháp kỹ thuật nào đang được thực thi? | Vận hành database, storage, API, quyền, mã hóa, backup, retention, bằng chứng kỹ thuật | Nhóm vận hành cơ sở dữ liệu và dịch vụ đơn hàng |
| **Security/Privacy** | Kiểm soát nào là cần thiết và việc xử lý có phù hợp yêu cầu liên quan không? | Tiêu chuẩn bảo vệ, đánh giá an ninh/riêng tư, giám sát, tư vấn hoặc phê duyệt theo thẩm quyền | Nhóm bảo mật và phụ trách bảo vệ dữ liệu |
| **Data user/consumer** | Tôi được dùng dữ liệu nào cho công việc nào? | Sử dụng trong phạm vi được cấp quyền, không chuyển tiếp trái mục đích | Nhân viên hỗ trợ tra cứu đơn hàng |
| **Service provider** | Nhà cung cấp vận hành phần hạ tầng/dịch vụ nào theo hợp đồng? | Các nghĩa vụ kỹ thuật được thỏa thuận cho dịch vụ được cung cấp | Đơn vị cung cấp cloud storage |

**Data custodian không đương nhiên là “data controller” hoặc “data processor” theo pháp luật bảo vệ dữ liệu cá nhân.** Controller/processor là các tư cách pháp lý hoặc chức năng xử lý được xác định theo quy định áp dụng; Data custodian thường là vai trò phân công nội bộ hoặc vận hành. Không suy ra tư cách pháp lý chỉ từ quyền quản trị hệ thống.

Tương tự, trong môi trường cloud, nhà cung cấp chịu trách nhiệm cho phần dịch vụ theo mô hình trách nhiệm được chia sẻ, nhưng tổ chức sử dụng dịch vụ vẫn cần chỉ định custodian nội bộ để cấu hình, kiểm tra và giám sát dữ liệu thuộc phạm vi của mình.

### 3.1. Ví dụ về phân công quyết định và thực thi

Một đội sản phẩm đề nghị giữ bản ghi hỗ trợ khách hàng thêm một năm để phân tích.

- **Data owner** xem xét liệu mục đích có hợp lệ và cần dữ liệu nào.
- **Data steward** kiểm tra định nghĩa trường, nguồn dữ liệu, bản sao và dữ liệu đang được dùng cho mục đích nào.
- **Security/Privacy** đánh giá nghĩa vụ và rủi ro, đưa ra yêu cầu kiểm soát hoặc phê duyệt theo quy trình tổ chức.
- **Data custodian** xác nhận hệ thống có thể tách dữ liệu nào, chi phí vận hành, quyền truy cập, lịch xóa và cách kiểm chứng.
- Chỉ sau khi có quyết định được phê duyệt, **custodian mới triển khai thay đổi** và lưu bằng chứng.

Cách phân công này tránh tình huống quản trị viên có quyền kéo dài retention nên bị hiểu nhầm là người có quyền ra quyết định giữ dữ liệu.

## 4. Đưa Data custodian vào data inventory

Inventory không chỉ là danh sách tên bảng. Với mỗi **tài sản dữ liệu**, cần liên kết chủ sở hữu nghiệp vụ với **đơn vị lưu ký kỹ thuật**, các nơi chứa và quan hệ dòng dữ liệu.

Một record kiểm kê tối thiểu có thể gồm:

| Nhóm metadata | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | asset_id, tên, loại tài sản, mô tả | Nhận diện duy nhất và tránh trùng lặp |
| Giá trị nghiệp vụ | data_owner, mục đích, data_subjects | Xác định lý do dữ liệu tồn tại, ai chịu ảnh hưởng |
| Lưu ký | primary_custodian, supporting_custodians, team_contact | Biết đội thực thi và nơi chuyển yêu cầu |
| Hệ thống | storage_system, environment, region, service_name | Xác định nơi dữ liệu hiện diện và ranh giới kỹ thuật |
| Dòng dữ liệu | source_assets, downstream_assets, exports | Tìm bản sao, nơi nhận, đường truyền và phụ thuộc |
| Nhạy cảm | classification, confidentiality/integrity/availability | Áp kiểm soát theo mức tác động |
| Quyền dùng | authorized_roles, sharing_scope, processors | Xác định người đọc, người ghi và nơi được phép chia sẻ |
| Tối thiểu hóa | required_fields, derived_fields, excluded_fields | Biết trường thực sự cần và trường phải loại bỏ |
| Vòng đời | retention_policy_id, trigger, expiry_action, hold_reference | Kết nối chính sách lưu và xóa |
| Kiểm soát | encryption, key_owner, masking, audit, backup_policy | Biết chính sách đã được áp dụng bằng cơ chế nào |
| Quản trị | last_verified_at, reviewer, runbook, evidence | Rà soát, liên hệ, kiểm toán và bàn giao |

Đối với thông tin liên hệ, nên ưu tiên **nhóm, hàng đợi hỗ trợ hoặc vai trò trực vận hành** hơn là chỉ ghi tên một nhân sự. Người phụ trách cụ thể có thể thay đổi mà tài sản vẫn cần được quản lý liên tục.

### 4.1. Một tài sản có thể có nhiều custodian

Một bảng trong database do nhóm Platform quản lý, nhưng pipeline sao chép sang kho phân tích do nhóm Analytics vận hành. Hai nhóm có trách nhiệm thực thi khác nhau.

Nên ghi:

- **Primary custodian:** đầu mối chính cho tài sản hoặc hệ thống nguồn, chịu trách nhiệm điều phối các yêu cầu liên quan.
- **Supporting custodian(s):** đội vận hành bản sao, công cụ hoặc tầng kỹ thuật được nêu rõ.
- **Technical control boundary:** quyền truy cập/configuration nào nằm trong tay mỗi nhóm.
- **Owner của từng bản sao:** người quyết định mục đích dùng bản sao nếu mục đích đã thay đổi, có thể cần chỉ định một owner nghiệp vụ riêng.

Một nhãn “đã có custodian” cho cả hệ thống là chưa đủ nếu không biết **ai xóa dữ liệu khỏi cache, search index, log và backup**.

### 4.2. Kiểm kê theo nơi lưu hay theo tài sản nghiệp vụ?

Có thể kết hợp hai góc nhìn:

- **Tài sản nghiệp vụ:** “Thông tin liên hệ người nhận” giúp owner xác định mục đích, phân loại và quy tắc retention.
- **Tài sản kỹ thuật:** bảng trong database, topic sự kiện, chỉ mục tìm kiếm, file export hoặc backup chỉ ra nơi custodian phải thực thi kiểm soát.

Nên có liên kết giữa hai góc nhìn. Không nhất thiết một tài sản nghiệp vụ ánh xạ 1–1 với bảng hay bucket. Một tập thông tin có thể được lưu ở nhiều nơi, và một bảng có thể chứa nhiều nhóm dữ liệu có chính sách khác nhau.

## 5. Lập bản đồ trách nhiệm theo luồng dữ liệu

Giả sử hệ thống đặt hàng nhận địa chỉ giao hàng, xử lý đơn, gửi sự kiện sang dịch vụ giao vận và ghi log. Sơ đồ sau minh họa nơi nào cần khai báo custodian:

~~~mermaid
flowchart TD
    A["Ứng dụng nhận đơn\nOwner: nghiệp vụ đơn hàng"] --> B["API xử lý đơn\nCustodian: ứng dụng"]
    B --> C["Database giao hàng\nCustodian: database/platform"]
    B --> D["Event / queue\nCustodian: messaging team"]
    C --> E["Search index / cache\nCustodian: search/platform"]
    D --> F["Đối tác giao vận\nĐầu mối tích hợp + bên nhận"]
    B --> G["Log / telemetry\nCustodian: observability"]
    C --> H["Backup / snapshot\nCustodian: backup/platform"]
    C --> I["Kho phân tích\nCustodian: analytics"]
    C -. "Chỉ tạo bản dữ liệu giả lập được phép" .-> J["Môi trường test\nCustodian: QA/dev platform"]
~~~

Sơ đồ không hàm ý tên đội là một tiêu chuẩn bắt buộc; đây là cách phân công minh họa. Ở mỗi mũi tên, cần biết dữ liệu gì được chuyển đi, mục đích của việc chuyển, căn cứ chia sẻ, chính sách bảo vệ và người liên hệ khi phát sinh yêu cầu thu hồi hoặc xóa.

### 5.1. Cách tìm các custodian chưa được ghi nhận

1. Bắt đầu từ dịch vụ hoặc dataset đã biết, ghi owner nghiệp vụ.
2. Hỏi nhóm ứng dụng nơi dữ liệu được ghi xuống, được đọc lên và xuất ra.
3. Kiểm tra tuyến dữ liệu ở mức kiến trúc: API, event bus, ETL/ELT, storage, search, BI, log, cache, snapshot, backup.
4. Tại mỗi điểm, xác định **đơn vị có quyền kỹ thuật** cấu hình quyền, bảo vệ, TTL hoặc xóa.
5. Xác minh bằng người vận hành thực tế, runbook và hệ thống quản lý dịch vụ; không đoán từ tên thư mục hoặc tên tài khoản.
6. Ghi các khoảng trống trách nhiệm và giao đầu mối xử lý. Nếu không có custodian, coi đó là vấn đề quản trị cần giải quyết trước khi mở rộng chia sẻ hoặc dùng dữ liệu.

Khi một bản sao đang nằm trên máy cá nhân hoặc trong spreadsheet xuất thủ công, quy trình phải xác định người chịu trách nhiệm quản lý bản sao và hạn xóa. Đừng mặc định rằng nhóm database có thể thực thi chính sách lên thiết bị cá nhân hoặc ứng dụng ngoài phạm vi họ quản trị.

## 6. Trách nhiệm của custodian xuyên suốt vòng đời

| Giai đoạn | Custodian cần làm | Bằng chứng điển hình |
|---|---|---|
| **Thiết kế/thu thập** | Kiểm tra luồng nhận trường dữ liệu; tham gia xác minh trường không cần thiết; ngăn ghi payload dư vào log | Schema, cấu hình API, kiểm tra trường, tài liệu data flow |
| **Gắn nhãn** | Nhận classification được phê duyệt; ánh xạ nhãn vào kho, policy và quyền | Record catalog, policy IAM/RBAC, ma trận quyền |
| **Lưu và xử lý** | Mã hóa, phân tách môi trường, kiểm soát service account và secret, giám sát bất thường | Cấu hình hạ tầng, audit về truy cập và thay đổi |
| **Chia sẻ/xuất** | Hạn chế field/row, phạm vi người nhận, giới hạn export và kênh chuyển | Quyền API, cấu hình export, lịch sử phê duyệt/kết quả |
| **Dùng dữ liệu test** | Ưu tiên dữ liệu giả lập, xử lý dữ liệu thật có ngoại lệ được duyệt và ngày hết hạn | Kế hoạch test, nguồn dữ liệu test, báo cáo xóa |
| **Retention** | Cấu hình trigger, TTL, lịch archive, trạng thái hold và quyền kho hạn chế | Policy version, job execution, số bản ghi quá hạn |
| **Xóa/tiêu hủy** | Thực thi và xác minh xóa ở nguồn cùng bản sao thuộc phạm vi kiểm soát; điều phối với custodians khác | Job ID, phạm vi xử lý, kết quả xác nhận, lỗi còn tồn tại |
| **Phục hồi/sự cố** | Kiểm soát restore, xác thực trạng thái dữ liệu, tái áp lệnh xóa, cung cấp log kỹ thuật phù hợp | Kết quả drill restore, biên bản sự cố, trạng thái khắc phục |
| **Bàn giao** | Cập nhật đầu mối, quyền đặc biệt, tài liệu hạ tầng, lịch job và cảnh báo | Bản giao nhận và ngày xác minh trong inventory |

Trong các giai đoạn trên, custodian thường **Responsible** đối với hoạt động thực thi. Ai **Accountable** cho từng quyết định còn phụ thuộc mô hình quản trị của tổ chức; các quyết định về mục đích, phạm vi dữ liệu và chính sách lưu thường thuộc chủ sở hữu hoặc người có thẩm quyền tương ứng.

## 7. Dùng RACI để tránh vùng trách nhiệm mơ hồ

RACI là một cách ghi nhận vai trò:

- **R (Responsible):** người/nhóm trực tiếp thực hiện.
- **A (Accountable):** người/nhóm chịu trách nhiệm cuối cùng và phê duyệt kết quả; với mỗi quyết định nên có một A rõ ràng.
- **C (Consulted):** bên được tham vấn trước khi quyết định.
- **I (Informed):** bên được thông tin sau quyết định hoặc khi trạng thái thay đổi.

Ma trận sau chỉ là **ví dụ phân công**. Khi áp dụng cần xác nhận thẩm quyền thực tế và các yêu cầu pháp lý/hợp đồng liên quan.

| Hoạt động | Data owner | Data steward | Data custodian | Security/Privacy |
|---|---|---|---|---|
| Phê duyệt mục đích thu thập và chia sẻ | **A/R** | C | C | C |
| Đề xuất và ghi metadata nghiệp vụ trong catalog | A | **R** | R (metadata kỹ thuật) | C |
| Quyết định nhãn classification | **A** | R (đề xuất/ghi nhận) | C | C |
| Thiết kế tiêu chuẩn kiểm soát bảo mật | C | C | R (đầu vào kỹ thuật) | **A** |
| Triển khai IAM, masking, mã hóa | A (phạm vi sử dụng) | I | **R** | C |
| Phê duyệt hạn giữ theo căn cứ hợp lệ | **A/R** | C | C | C |
| Cấu hình job retention, backup và deletion | A (kết quả theo chính sách) | I | **R** | C |
| Cập nhật inventory khi thay đổi hệ thống | C | **A** | **R** | I |
| Ứng phó sự cố an ninh | C | I | R (kỹ thuật) | **A** |
| Bàn giao nhiệm vụ custodian | A (xác nhận đầu mối) | C | **R** | I |

Trong những dòng có hai vai trò **R**, trách nhiệm phải được tách cụ thể: ví dụ steward duy trì mô tả nghiệp vụ, custodian cung cấp vị trí lưu và đường truyền. Đặt R/A ở mức nhiệm vụ đủ nhỏ giúp các đội biết phải làm việc gì thay vì chỉ được “tag” tên trong tài liệu.

Một số tổ chức giao Security/Privacy quyền phê duyệt nhãn hoặc retention cụ thể; khi đó cần sửa RACI theo chính sách thực tế. Không dùng bảng ví dụ để vượt qua thẩm quyền đã được thiết lập.

## 8. Custodian và thực thi classification

Giả sử dữ liệu liên hệ khách hàng được owner phân loại là “Mật” với tác động lớn về bí mật. Custodian nhận yêu cầu bảo vệ và biến nó thành kiểm soát ở các tầng có thể thực thi:

**Ở API:** chỉ trả các trường cần cho tác vụ, kiểm tra quyền ở server, giới hạn truy vấn hàng loạt, không tin rằng masking phía giao diện đủ bảo vệ.

**Ở database:** phân quyền tài khoản ứng dụng, tách quyền đọc và sửa, bảo vệ người quản trị, dùng audit phù hợp, mã hóa dữ liệu và sao lưu.

**Ở pipeline:** lọc trường trước khi chuyển tới kho phân tích, kiểm soát người nhận, giữ nhãn hoặc ghi quyết định phân loại mới đối với dữ liệu dẫn xuất.

**Ở log/telemetry:** ngăn ghi số điện thoại, token, địa chỉ nếu không cần thiết; phân loại log thực tế theo khả năng liên kết hoặc thông tin đã bị ghi nhầm.

**Ở export:** xác định ai được tạo file, loại trường được xuất, hạn tồn tại và người phải quản lý file sau xuất.

Ví dụ, nhân viên hỗ trợ chỉ cần xác nhận bốn chữ số cuối số điện thoại:

~~~text
Dữ liệu nguồn:       0901234567
Giá trị API trả về:  ******4567
Audit tối thiểu:     ticket_id=T-1042; customer_ref=C-82; action=verify_phone_suffix
~~~

Data custodian đảm bảo lớp truy cập thực thi yêu cầu được Data owner phê duyệt. Nếu UI hiển thị giá trị đã che nhưng API vẫn trả số đầy đủ, custodian cần sửa tại điểm có thể truy cập, không chỉ sửa giao diện.

### 8.1. Khi custodian phát hiện nhãn không còn phù hợp

Một bảng ban đầu chỉ có mã đơn và trạng thái. Sau đó tích hợp mới bổ sung địa chỉ, ghi chú giao hàng và lịch sử vị trí. Dù owner chưa đổi nhãn, custodian phải:

1. Ghi nhận thay đổi schema và các nơi dữ liệu mới được đồng bộ.
2. Báo owner/steward/security để đánh giá lại tác động, phạm vi sử dụng và thời hạn lưu.
3. Áp biện pháp bảo vệ tạm thời phù hợp theo quy trình tổ chức trong thời gian đánh giá.
4. Chỉ thực hiện thay đổi nhãn/chính sách chính thức theo phê duyệt.
5. Cập nhật inventory, lịch rà soát và kiểm tra các bản sao.

Custodian **không nên tự hạ nhãn** vì cơ sở dữ liệu đã mã hóa hoặc người dùng ít truy cập. Classification phản ánh hậu quả và nghĩa vụ; biện pháp bảo vệ làm giảm rủi ro chứ không xóa hậu quả tiềm tàng.

## 9. Custodian và tối thiểu hóa dữ liệu

Tối thiểu hóa là yêu cầu **chỉ thu thập, xử lý, chia sẻ và giữ dữ liệu cần thiết cho mục đích hợp lệ**. Data owner xác định mục đích và trường cần thiết; custodian giúp phát hiện trường dư, thiết kế kỹ thuật và xác minh dữ liệu thực tế lưu trữ.

Ví dụ, dịch vụ thống kê số đơn theo ngày chỉ cần ngày, danh mục sản phẩm và tổng số lượng. Nếu pipeline chuyển cả tên, số điện thoại và địa chỉ rồi mới bỏ ở báo cáo cuối, dữ liệu nhạy cảm đã xuất hiện không cần thiết trong nhiều nơi trung gian.

Thiết kế phù hợp:

~~~sql
-- Dataset cho báo cáo tổng hợp, ví dụ minh họa.
SELECT
    CAST(order_created_at AS DATE) AS order_day,
    product_category,
    COUNT(*) AS order_count
FROM approved_orders_view
GROUP BY CAST(order_created_at AS DATE), product_category;
~~~

Ví dụ SQL chỉ thể hiện cách chọn các trường tối thiểu và tổng hợp dữ liệu. Trước khi công bố đầu ra, vẫn cần kiểm tra nhóm quá nhỏ hoặc khả năng kết hợp dữ liệu khác để suy ra thông tin cá nhân. Không mặc định mọi tập tổng hợp đều an toàn để công khai.

Custodian nên xem xét bốn cấp độ minimization:

1. **Thu thập:** request/schema không cho phép trường không cần thiết; dữ liệu nhạy cảm không bị ghi tự động.
2. **Xử lý:** service, job và tài khoản chỉ đọc tập trường/phân đoạn dữ liệu phục vụ tác vụ.
3. **Chia sẻ:** hợp đồng/API/export chỉ cho phép các trường được duyệt đến bên nhận.
4. **Lưu giữ:** trường đã hết mục đích được xóa, giảm độ chi tiết hoặc chuyển đổi được đánh giá phù hợp, thay vì giữ toàn bộ payload.

**Masking**, **pseudonymization** và **anonymization** không đồng nghĩa. Masking chỉ che khi hiển thị; giả danh vẫn có thể liên kết lại với cá nhân; ẩn danh thực chất đòi hỏi đánh giá khả năng tái nhận diện trong bối cảnh. Custodian phải hiểu biến đổi nào đã thực hiện để mô tả trung thực dữ liệu đầu ra.

## 10. Custodian và retention, xóa dữ liệu

Một tài sản có thể cần được lưu để giao hàng trong một giai đoạn và được giữ lại một số trường để đối soát trong giai đoạn khác. Data custodian **không đặt thời hạn chỉ theo nhãn dữ liệu**; thời hạn do mục đích và nghĩa vụ được phê duyệt quyết định.

Custodian cần nhận được bản đặc tả đủ rõ:

| Thành phần | Ý nghĩa |
|---|---|
| Asset và field scope | Bảng/trường/hồ sơ nào bị ảnh hưởng |
| Mục đích | Tại sao được giữ |
| Retention trigger | Sự kiện bắt đầu tính hạn: tạo bản ghi, đóng ticket, hoàn thành đơn... |
| Retention duration/condition | Thời lượng hoặc sự kiện kết thúc có căn cứ |
| Expiry action | Xóa, chuyển archive hạn chế hoặc giảm trường |
| Legal/approved hold | Trường hợp nào tạm hoãn xóa và ai phê duyệt |
| Copies | Kho chính, cache, search index, export, log, backup, đối tác |
| Verification | Chứng cứ thực thi, cách xử lý lỗi, kiểm tra sau restore |

Cần đặc biệt chú ý **trigger**. Dùng cột cập nhật gần nhất để tính lại hạn có thể kéo dài lưu giữ vô thời hạn vì tác vụ kỹ thuật vẫn đang sửa record. Phải dùng mốc nghiệp vụ được phê duyệt.

### 10.1. Một yêu cầu xóa đi qua nhiều custodians

Giả sử khách hàng có yêu cầu xóa hợp lệ. Dữ liệu nằm trong database, chỉ mục tìm kiếm, cache và kho phân tích. Các bước phối hợp có thể là:

~~~mermaid
sequenceDiagram
    participant O as Data owner / đầu mối yêu cầu
    participant C as Custodian hệ thống nguồn
    participant S as Custodian search/cache
    participant A as Custodian analytics
    O->>C: Yêu cầu đã duyệt + phạm vi + căn cứ
    C->>C: Kiểm tra hold và retention còn hiệu lực
    C->>C: Xóa/giảm trường tại nguồn
    C->>S: Gửi lệnh xóa hoặc invalidate
    C->>A: Gửi yêu cầu xử lý dữ liệu dẫn xuất
    S-->>C: Xác nhận + mã kết quả
    A-->>C: Xác nhận + mã kết quả
    C-->>O: Báo cáo trạng thái + ngoại lệ + lỗi còn mở
~~~

Sơ đồ minh họa trách nhiệm kỹ thuật, không nói rằng custodian có quyền tự quyết yêu cầu xóa. Quy trình bắt đầu từ quyết định có căn cứ, xét các nghĩa vụ giữ lại, sau đó **phân phối lệnh có phạm vi chính xác** đến các hệ thống nằm trong catalog.

Một hệ thống thực tế cần hỗ trợ retry, idempotency, xử lý sự kiện đến muộn, xóa theo nhóm trường, giám sát lỗi, đối chiếu hệ thống downstream và bảo đảm bản ghi đã xóa không bị tạo lại từ queue hay backup. Không ghi nguyên giá trị nhạy cảm vào bằng chứng xóa.

### 10.2. Backup: trách nhiệm không kết thúc sau khi xóa ở database

Custodian backup cần biết:

- Backup chứa những dữ liệu và nhãn nào, có thể gồm nhiều nhóm tác động khác nhau.
- Lịch tạo, chu kỳ quay vòng, nơi lưu, quyền tải và quyền restore.
- Cơ chế mã hóa, quản lý khóa, phân tách môi trường và log truy cập.
- Khi nào backup hết hạn và cách xác nhận đã được xử lý.
- Nếu backup bất biến không hỗ trợ xóa một bản ghi, biện pháp hạn chế truy cập, lịch hết hạn và quy trình tái áp yêu cầu xóa sau restore.

Không mặc định backup được miễn mọi nghĩa vụ xử lý dữ liệu. Cách tiếp cận phải được xác minh theo quy định, hợp đồng và tính năng kỹ thuật thực tế. **Một bản restore phải được kiểm tra trạng thái xóa trước khi phục vụ người dùng hoặc pipeline khác.**

### 10.3. Ngoại lệ giữ dữ liệu

Nếu có yêu cầu bảo tồn hợp lệ (ví dụ phục vụ tranh chấp), custodian cần nhận mã yêu cầu, phạm vi, người duyệt, ngày rà soát và điều kiện giải tỏa. Giữ lại dữ liệu do ngoại lệ không cho phép tiếp tục dùng cho mọi mục đích trước đây.

Custodian phải giới hạn quyền truy cập, tránh xóa nhầm phạm vi được bảo tồn và tiếp tục xử lý phần **không thuộc ngoại lệ** theo lịch. Khi ngoại lệ kết thúc, dữ liệu đã quá hạn phải được đánh giá và xử lý, không tự động bắt đầu một kỳ lưu mới.

## 11. Data custodian với log, bản sao và dữ liệu test

Ba nơi thường bị bỏ sót trong inventory là hệ thống log, file xuất ngoài quy trình và môi trường phát triển/kiểm thử.

### 11.1. Log và hệ thống quan sát

Đội observability có thể quản lý nền tảng log, nhưng nhóm ứng dụng mới có khả năng sửa thông tin được ghi từ code. Vì vậy cần ghi rõ:

- Ai chịu trách nhiệm **không phát sinh** payload dư và bí mật vào log?
- Ai vận hành **kho log**, quyền tìm kiếm, thời hạn lưu và index?
- Ai xử lý dữ liệu đã ghi nhầm, nhận diện các bản sao và đánh giá sự cố?
- Ai xác nhận job xóa và hạn dùng ở các tầng lưu trữ log?

Ví dụ:

~~~text
Không nên ghi:
WARN order request failed phone=0901234567 token=abc... address=...

Nên ghi:
WARN order request failed order_ref=ORD-58231 error_code=INVALID_INPUT
~~~

Ngay cả order_ref vẫn có thể được liên kết tới khách hàng; custodian không được tự cho rằng log an toàn vì không có tên trực tiếp. Đội ứng dụng và đội vận hành log cần cùng xác nhận việc lọc/truy cập/retention.

### 11.2. Bản export

Một nhân viên tải CSV từ hệ thống quản trị rồi lưu trên thư mục dùng chung. File này trở thành **bản sao có đời sống riêng**. Custodian nguồn có thể đặt giới hạn xuất, gắn nhãn, hạn tải và watermark theo chính sách; bên nhận file hoặc đội vận hành nơi lưu cần chịu trách nhiệm về quyền truy cập và hạn xóa sau đó.

Inventory nên ghi các kênh xuất chính thức, người nhận, mục đích, chính sách hết hạn và biện pháp phát hiện export bất thường. Một bản sao không còn trong quyền kiểm soát kỹ thuật của custodian gốc cần có đầu mối tiếp nhận hoặc cơ chế ràng buộc rõ ràng.

### 11.3. Môi trường dev/test

Không được suy ra rằng môi trường test ít nhạy cảm vì không phục vụ khách hàng thật. Nếu dùng dữ liệu production, hậu quả lộ lọt có thể gần giống nguồn trong khi cơ chế bảo vệ yếu hơn.

Custodian của test cần:

1. Ưu tiên dữ liệu giả lập hoặc tổng hợp được kiểm chứng.
2. Xác nhận mục đích và phê duyệt ngoại lệ khi thật sự cần dữ liệu thật.
3. Cấu hình quyền, mã hóa, cách giới hạn người dùng và kết nối ra ngoài.
4. Xác định thời điểm xóa bản test, snapshot, artifact và log.
5. Xác nhận hoàn thành xóa sau khi đợt kiểm thử kết thúc.

Việc chỉ “mask tên” trên bản sao production không đủ nếu địa chỉ, định danh, lịch sử hành vi hoặc bảng ánh xạ vẫn cho phép nhận diện người thật.

## 12. Minh họa một record trong data catalog

Dưới đây là **mẫu YAML minh họa cho metadata inventory**, không phải định dạng bắt buộc và không phải file YAML bài học. Các nhãn và tên đội trong ví dụ là giả định.

~~~yaml
asset_id: customer_delivery_contact
name: Thong_tin_lien_he_giao_hang
description: Thong tin nguoi nhan dung trong quy trinh giao hang
data_owner:
  team: order_business
  role: order_data_owner
data_steward:
  team: data_governance
primary_custodian:
  team: order_platform
  contact: order-platform-operations
  responsibility:
    - database_access_controls
    - application_api_controls
    - lifecycle_orchestration
supporting_custodians:
  - team: search_platform
    assets:
      - search_delivery_index
      - delivery_cache
  - team: observability
    assets:
      - delivery_service_logs
  - team: backup_platform
    assets:
      - orders_db_backup
purpose:
  - fulfill_approved_deliveries
  - handle_delivery_support
fields:
  - recipient_name
  - recipient_phone
  - shipping_address
  - delivery_note
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  label: T2
  scheme: internal_example
locations:
  primary: orders_db.delivery_contact
  replicas:
    - search_delivery_index
    - delivery_cache
  derived_outputs:
    - delivery_metrics_aggregated
controls:
  access: approved_roles_only
  api_fields: minimum_required_by_task
  masking: enabled_for_support_views
  logs: redact_sensitive_fields
  test_data: synthetic_preferred
retention:
  policy_id: delivery-contact-policy
  trigger: approved_delivery_support_window_closed
  action: delete_or_minimize
  backup_rule: verified_rotation_and_restore_revalidation
sharing:
  external_parties: approved_delivery_processors_only
  require_purpose_and_deletion_terms: true
governance:
  review_trigger:
    - new_field
    - new_processor
    - schema_change
    - retention_change
    - custodian_handoff
  last_verified_at: "2026-11-30"
  review_status: illustrative
~~~

Mẫu cho thấy có thể liên kết mỗi bản sao với nhóm trông coi cụ thể. Trong hệ thống thật, cần có ID bất biến, liên hệ hợp lệ, chính sách retention đã duyệt, thông tin môi trường và vùng lưu thực tế, phiên bản chính sách, dữ liệu phân loại theo quy ước tổ chức và ngày rà soát có thể kiểm chứng.

**Không đưa mật khẩu, token, khóa mã hóa hoặc thông tin định danh khách hàng vào catalog.** Data inventory mô tả dữ liệu và quyền xử lý; nó không cần giữ các giá trị nhạy cảm mà mình đang quản lý.

### 12.1. Phân công theo cấp hệ thống không có nghĩa mọi dữ liệu giống nhau

Một database có thể chứa bảng đơn hàng, token tích hợp, dữ liệu tổng hợp và thông tin công khai. Cùng một đội platform có thể là custodian cho tất cả, nhưng chính sách kỹ thuật phải phân biệt theo từng tập dữ liệu hoặc trường nếu tác động và mục đích khác nhau.

Tương tự, một hệ thống có thể lưu dữ liệu từ nhiều owner. Custodian có thể quản trị hạ tầng chung nhưng **không thay mặt mọi owner phê duyệt mọi mục đích sử dụng**.

## 13. Đường đi của một thay đổi có ảnh hưởng đến dữ liệu

Xét yêu cầu thêm đối tác giao vận để nhận số điện thoại và địa chỉ giao hàng. Custodian cần được tham gia trước khi dữ liệu bắt đầu chảy qua tích hợp mới.

~~~mermaid
flowchart TD
    A["Đề xuất tích hợp hoặc thay đổi dữ liệu"] --> B["Owner xác nhận mục đích, trường và bên nhận"]
    B --> C["Steward cập nhật inventory và lineage dự kiến"]
    C --> D["Security/Privacy đánh giá yêu cầu và kiểm soát"]
    D --> E["Custodian thiết kế API, phân quyền, lọc trường, log"]
    E --> F["Phê duyệt theo chính sách tổ chức"]
    F --> G["Triển khai, kiểm tra, ghi bằng chứng"]
    G --> H["Cập nhật catalog, lịch rà soát và đầu mối xử lý"]
~~~

Custodian phải đặt các câu hỏi kỹ thuật cụ thể:

- API có gửi dư các trường không liên quan tới giao hàng không?
- Có tách quyền đọc khỏi quyền sửa và quyền xuất hàng loạt không?
- Log API gateway, middleware hoặc công cụ giám sát có lưu payload nhạy cảm không?
- Có quy định thời hạn lưu và cơ chế xóa tại bên nhận không?
- Ai tiếp nhận yêu cầu xóa, khiếu nại và sự cố?
- Dữ liệu ở môi trường staging và test có được xử lý phù hợp không?
- Việc mở tích hợp có tạo bản sao mới mà inventory chưa ghi nhận không?

Nếu quyền kỹ thuật hiện có không đáp ứng chính sách, custodian cần báo khoảng trống và đề xuất biện pháp, không triển khai rồi bỏ qua sự khác biệt.

## 14. Custodian trong hệ thống cloud và bên thứ ba

Trong mô hình cloud, một phần trách nhiệm được nhà cung cấp thực hiện, như bảo vệ lớp hạ tầng hoặc tính năng lưu trữ, tùy dịch vụ. Nhưng nhiều quyết định thuộc đơn vị sử dụng dịch vụ:

| Phạm vi | Trách nhiệm custodian phía tổ chức sử dụng |
|---|---|
| Phân quyền cloud | Thiết kế, rà soát và thu hồi IAM role, service account và quyền export |
| Cấu hình lưu trữ | Bucket policy, mã hóa, versioning, đường truy cập, vùng lưu, lifecycle phù hợp |
| Dữ liệu đưa lên cloud | Gắn nhãn, kiểm tra loại dữ liệu, phạm vi chia sẻ và cách xử lý |
| Backup/restore | Lịch lưu, nơi lưu, thử khôi phục và xác minh trạng thái xóa |
| Kết nối nhà cung cấp khác | Kiểm soát luồng dữ liệu, danh sách bên nhận, chính sách hợp đồng và giám sát |
| Sự cố | Phối hợp cung cấp log, cô lập tài sản, thu hồi khóa/quyền và xử lý dữ liệu bị ảnh hưởng |

Nếu một nhà cung cấp SaaS giữ thông tin khách hàng, cần ghi **owner nội bộ** của mục đích xử lý, **đầu mối custodian/integration nội bộ** và **bên cung cấp dịch vụ** cùng ranh giới trách nhiệm. Việc nhà cung cấp giữ dữ liệu vật lý không làm tổ chức được miễn kiểm kê, đánh giá phạm vi chia sẻ và theo dõi yêu cầu xóa theo trách nhiệm áp dụng.

Nếu bên cung cấp có quyền truy cập và xử lý dữ liệu, thỏa thuận và quy trình phải nêu rõ điều kiện xử lý, lưu giữ, xóa, thông báo sự cố và hỗ trợ kiểm chứng, phù hợp với bối cảnh pháp lý/hợp đồng thực tế. Không suy luận rằng mọi nhà cung cấp có cùng mô hình trách nhiệm.

## 15. Dấu hiệu một custodian đang thực hiện tốt vai trò

Một tên nhóm trong catalog chưa phải bằng chứng đủ. Data custodian cần duy trì khả năng vận hành thực tế và có thể chứng minh.

Các câu hỏi kiểm tra:

- Có thể trả lời dữ liệu của tài sản đang nằm ở kho, môi trường và bản sao nào không?
- Có thể xác định người quản trị, service account và vai trò được đọc/ghi/xuất không?
- Có biết chính sách classification và retention nào đang hiệu lực không?
- Có thể kiểm tra log, cache, backup, export và môi trường test đối với dữ liệu nhạy cảm không?
- Có thể thu hồi quyền hay dừng pipeline trong phạm vi của mình khi có yêu cầu hợp lệ không?
- Có thể hoàn tất yêu cầu xóa và trả kết quả theo từng nơi lưu, kể cả hệ thống downstream không?
- Có kiểm thử restore để phát hiện dữ liệu đã xóa xuất hiện trở lại không?
- Có biết phải liên hệ ai khi một trường hợp vượt quyền hoặc vượt hệ thống của nhóm không?

### 15.1. Chỉ số đo lường khả thi

| Chỉ số | Mục đích | Cách đọc kết quả |
|---|---|---|
| Tỷ lệ tài sản có custodian đã xác minh | Phát hiện nơi chưa rõ trách nhiệm | Chỉ tính khi có đầu mối còn hoạt động và phạm vi được xác nhận |
| Tỷ lệ bản sao có custodian được xác định | Bao phủ cache/log/backup/export/test | So sánh với sơ đồ data lineage và nơi lưu thực tế |
| Số tài sản quá hạn rà soát | Duy trì inventory chính xác | Ưu tiên nhóm nhạy cảm và hệ thống thay đổi thường xuyên |
| Quyền đặc biệt chưa được rà soát | Giảm đường truy cập không cần thiết | Kết hợp danh sách IAM thực tế và phê duyệt owner |
| Số job retention/xóa lỗi hoặc quá hạn | Đo khả năng thực thi chính sách | Có owner xử lý, retry và báo cáo tiến độ |
| Kết quả restore test | Chứng minh khả năng khôi phục và duy trì yêu cầu xóa | Không chỉ kiểm tra dữ liệu khôi phục, còn kiểm tra dữ liệu đáng lẽ đã xóa |
| Thời gian phản hồi yêu cầu thay đổi | Đánh giá phối hợp owner–custodian | Dùng mục tiêu nội bộ và mức ưu tiên sự cố hợp lý |

Không nên đặt KPI khuyến khích “xóa nhanh bằng mọi giá” trong khi vẫn có nghĩa vụ giữ lại. Mục tiêu là **thực thi chính xác chính sách được phê duyệt, ghi rõ ngoại lệ và xác minh kết quả**.

## 16. Bàn giao trách nhiệm custodian

Trách nhiệm lưu ký thay đổi khi tổ chức tái cấu trúc, chuyển hệ thống lên cloud, di chuyển database hoặc thuê ngoài. Nếu danh mục chỉ ghi tên cá nhân, việc nghỉ việc hoặc đổi đội có thể khiến tài sản trở thành “không ai quản lý”.

Quy trình bàn giao tối thiểu:

1. **Xác định phạm vi:** tài sản, bảng, bucket, topic, pipeline, index, log, backup, test và các bên nhận liên quan.
2. **Ghi chủ sở hữu và người tiếp nhận:** owner nghiệp vụ xác nhận nhóm custodian mới và thời điểm có hiệu lực.
3. **Chuyển kiến thức vận hành:** sơ đồ dòng dữ liệu, mức phân loại, mục đích, chính sách retention, runbook sự cố/restore/xóa và các ngoại lệ đang mở.
4. **Chuyển quyền kỹ thuật:** cấp quyền đúng mức cho nhóm mới, kiểm tra và thu hồi quyền không còn cần của nhóm cũ.
5. **Bàn giao cảnh báo và job:** xác nhận lịch xóa, backup, giám sát, ticket đang mở và các lệnh xóa chưa hoàn thành có đầu mối tiếp tục xử lý.
6. **Cập nhật inventory:** thay custodian, điểm liên hệ, thời điểm rà soát và đường dẫn đến bằng chứng phê duyệt.
7. **Kiểm tra thực tế:** thử một yêu cầu truy xuất metadata, một yêu cầu đổi quyền và một trường hợp retention/xóa trong môi trường phù hợp để xác nhận nhóm mới vận hành được.

Ví dụ, khi chuyển quản lý Elasticsearch index từ đội ứng dụng sang đội Search Platform, không chỉ đổi trường “team” trong catalog. Cần bàn giao query access, index lifecycle, cấu hình redaction, quyền xuất, bản snapshot và trách nhiệm xử lý yêu cầu xóa.

## 17. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu tên Data owner mà thiếu custodian | Không biết ai có thể triển khai quyền, xóa hoặc khôi phục | Ghi riêng owner, primary custodian và support theo hệ thống |
| Coi DBA là custodian cho mọi bản sao | Cache, log, export, test nằm ngoài quyền DBA | Ghi trách nhiệm theo nơi lưu và lineage |
| Để custodian tự chọn mục đích, nhãn và retention | Quyết định nghiệp vụ/pháp lý không được phê duyệt | Tách quyết định với thực thi trong RACI |
| Ghi tên cá nhân nhưng không có nhóm hoặc người thay thế | Mất liên hệ khi chuyển công tác | Dùng đầu mối nhóm, runbook và quy trình bàn giao |
| Nhầm nhà cung cấp cloud với toàn bộ trách nhiệm nội bộ | Bỏ sót cấu hình IAM, vòng đời và quyền export | Ghi ranh giới trách nhiệm chia sẻ và custodian phía tổ chức |
| Xóa ở database nhưng không kiểm tra bản sao | Dữ liệu vẫn còn ở cache, log, backup hoặc BI | Kiểm kê đường lan truyền và ghi xác nhận theo nơi lưu |
| Chỉ masking ở giao diện | API, export hoặc log vẫn để lộ giá trị gốc | Thực thi kiểm soát ở server và các điểm truy xuất |
| Cho rằng dữ liệu tổng hợp luôn công khai | Có thể suy ra cá nhân từ nhóm nhỏ | Đánh giá lại dữ liệu dẫn xuất và khả năng liên kết |
| Không cập nhật catalog khi schema/pipeline thay đổi | Nhãn và chính sách không còn phản ánh thực tế | Tạo trigger rà soát trong quy trình thay đổi |
| Chỉ đo “đã có policy” mà không kiểm tra job | Chính sách trên giấy không hoạt động | Đo kết quả kỹ thuật, lỗi, backlog và kiểm thử restore |

## 18. Bài tập tình huống và gợi ý giải

### Tình huống 1 — Ai là custodian của bản export?

Nhân viên kinh doanh tải danh sách khách hàng từ CRM, lưu file CSV trên công cụ chia sẻ tài liệu của nhóm rồi gửi cho đối tác. CRM do đội Application Platform vận hành.

**Câu hỏi:** Đội Application Platform có phải custodian duy nhất của CSV không?

**Gợi ý:** Không. Custodian CRM chịu trách nhiệm chính trong phạm vi nguồn và khả năng kiểm soát export. Với CSV ngoài CRM, phải chỉ rõ đội/người chịu trách nhiệm quản lý nơi lưu, quyền chia sẻ, mục đích, retention và xóa; bên nhận cũng có nghĩa vụ theo thỏa thuận liên quan. Inventory cần mô tả kênh xuất và ranh giới trách nhiệm.

### Tình huống 2 — Owner yêu cầu lưu toàn bộ payload vô thời hạn

Data owner muốn giữ đầy đủ request và response API để debug tương lai. Custodian phát hiện payload có token phiên và địa chỉ cá nhân.

**Câu hỏi:** Custodian nên làm gì?

**Gợi ý:** Nêu rõ rủi ro và các dữ liệu không cần thiết, đề xuất dùng request ID, error code, chỉ số tổng hợp và lọc thông tin nhạy cảm. Chủ sở hữu xác định mục đích debug và thời hạn phù hợp; Security/Privacy tham vấn theo quy trình. Không cấu hình ghi mọi payload chỉ vì owner yêu cầu nếu điều đó xung đột với chính sách và nghĩa vụ đang áp dụng.

### Tình huống 3 — Yêu cầu xóa sau restore

Khách hàng đã được xử lý yêu cầu xóa tại nguồn. Một bản restore backup sau sự cố khiến dữ liệu của khách xuất hiện lại trên dịch vụ tìm kiếm.

**Câu hỏi:** Custodian nào cần phối hợp, và dữ liệu inventory nào giúp xử lý?

**Gợi ý:** Custodian nguồn, backup, search và pipeline đồng bộ phải có đầu mối. Inventory cần có quan hệ nguồn–bản sao, retention policy, trạng thái xóa và phương thức tái áp lệnh xóa sau restore. Kiểm chứng trên các điểm phục hồi trước khi phục vụ dữ liệu ra ngoài.

### Tình huống 4 — Chuyển kho phân tích cho đội mới

Nhóm Data Platform bàn giao kho phân tích cho nhóm Analytics Operations. Có một job sao chép dữ liệu khách hàng T2 từ production vào kho phân tích mỗi đêm.

**Câu hỏi:** Những gì cần bàn giao ngoài quyền truy cập kho?

**Gợi ý:** Mục đích pipeline, trường được phép sao chép, phân loại, lịch retention, dữ liệu historical, người nhận báo cáo, cách kiểm soát export, log, backup, secret, cảnh báo thất bại và quyền xử lý/xóa. Owner cần xác nhận nhóm nhận mới; inventory cập nhật phạm vi và lịch kiểm chứng.

### Tình huống 5 — Một tài sản, hai mục đích

Hồ sơ khách hàng được dùng để hỗ trợ đơn hàng và đối soát. Đội vận hành muốn đặt một TTL duy nhất lên toàn bộ bảng.

**Câu hỏi:** Custodian có thể cấu hình TTL ngay không?

**Gợi ý:** Cần nhận quyết định về mục đích và trường còn phải giữ. Có thể tách bảng, nhóm trường, trạng thái active/archive hoặc pipeline lưu chứng từ tối thiểu. TTL cho toàn bảng có nguy cơ xóa thiếu hoặc giữ dư dữ liệu. Owner phê duyệt chính sách, custodian triển khai và kiểm chứng.

## 19. Checklist đưa Data custodian vào vận hành

- [ ] Mỗi tài sản dữ liệu có Data owner và primary custodian rõ ràng.
- [ ] Mỗi bản sao kỹ thuật quan trọng có đội thực thi được xác định.
- [ ] Đã biết nơi lưu, môi trường, đường dữ liệu và bên nhận liên quan.
- [ ] Đã gắn classification và mô tả tác động C/I/A phù hợp.
- [ ] Đã có mục đích sử dụng, phạm vi chia sẻ và trường dữ liệu cần thiết.
- [ ] Custodian có quyền kỹ thuật hoặc quy trình phối hợp để triển khai chính sách.
- [ ] Đã cấu hình truy cập, masking/redaction, mã hóa và audit theo yêu cầu.
- [ ] Đã xác định retention trigger, điều kiện hết hạn, trường ngoại lệ và cách xóa.
- [ ] Log, cache, export, test, backup và restore có đầu mối trách nhiệm riêng.
- [ ] Có bằng chứng kiểm tra quyền, lệnh xóa, kết quả job và lỗi cần xử lý.
- [ ] Có quy trình thay đổi schema, tích hợp bên thứ ba và cập nhật inventory.
- [ ] Có lịch rà soát, đầu mối dự phòng, runbook và cách bàn giao custodian.

---

**Điểm cần ghi nhớ:** Data custodian biến chính sách quản trị dữ liệu thành các kiểm soát kỹ thuật có thể vận hành và kiểm chứng. Trong data inventory, tên custodian phải đi kèm phạm vi trách nhiệm, hệ thống/bản sao được quản lý, đầu mối và khả năng thực thi. Data owner quyết định mục đích và chính sách theo thẩm quyền; custodian thực hiện các yêu cầu về classification, tối thiểu hóa, masking, truy cập, retention, xóa và bảo vệ log, backup, dữ liệu test trong toàn bộ vòng đời dữ liệu.
