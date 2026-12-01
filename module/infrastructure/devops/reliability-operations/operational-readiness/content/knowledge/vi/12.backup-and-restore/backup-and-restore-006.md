# Tách miền lỗi của bản sao lưu với hệ thống được bảo vệ

Một bản sao lưu chỉ có giá trị khi tổ chức vẫn có thể truy cập và khôi phục nó sau sự cố của hệ thống chính. Nếu production và backup cùng nằm trong một tài khoản quản trị, cùng miền danh tính, cùng khóa mã hóa hoặc cùng vùng lưu trữ có thể bị xóa bởi một thao tác, một cuộc tấn công hoặc một lỗi cấu hình, chúng có thể cùng mất khả năng sử dụng. Khi đó, số lượng bản backup nhiều không đồng nghĩa với khả năng phục hồi độc lập.

**Tách miền lỗi của bản sao lưu (backup failure-domain isolation)** là thiết kế và vận hành các bản sao lưu sao cho những nguyên nhân có thể làm hỏng, xóa, mã hóa hoặc làm mất quyền truy cập hệ thống được bảo vệ không đồng thời phá hủy hoặc vô hiệu hóa bản backup cần dùng để phục hồi. Việc tách biệt có thể áp dụng ở cấp tài khoản, quyền quản trị, danh tính, mạng, vùng địa lý, nền tảng lưu trữ, khóa mã hóa, control plane và quy trình con người.

Trong module DevOps Reliability Operations, mục tiêu là đánh giá khả năng phục hồi của dịch vụ trước ransomware, lỗi quản trị, sự cố region, hỏng dữ liệu, mất credential và lỗi nhà cung cấp. Bản backup cần có miền lỗi độc lập đủ phù hợp với mức criticality, RPO/RTO và mô hình đe dọa của dịch vụ. Operational Readiness Review (ORR) phải xem xét cả khả năng tạo backup lẫn khả năng giữ, truy cập và restore nó khi production hoặc control plane chính không còn tin cậy.

## 1. Vì sao backup cần miền lỗi độc lập?

Backup thường được tạo từ hệ thống production, nhưng không nên phụ thuộc hoàn toàn vào cùng các tài nguyên có thể bị sự cố. Nếu production và backup có chung điểm quản trị hoặc cùng chịu một nguyên nhân lỗi, chúng có thể thất bại đồng thời.

Ví dụ, một tổ chức lưu snapshot database trong cùng cloud account với production. Một credential quản trị bị đánh cắp có quyền xóa database, snapshot và bucket backup. Snapshot có thể được tạo đúng lịch, kiểm tra job thành công và vẫn không bảo vệ được tổ chức trước cuộc tấn công đó.

Các tình huống khác gồm:

- Một lỗi cấu hình retention được áp dụng đồng thời lên production và bucket backup.
- Ransomware sử dụng credential có quyền đọc và xóa cả dữ liệu chính lẫn bản sao lưu.
- Một tài khoản cloud bị khóa hoặc bị xâm nhập khiến cả ứng dụng và backup không thể truy cập.
- Một region gặp sự cố làm production, snapshot và catalog backup cùng mất khả năng sử dụng.
- Khóa mã hóa duy nhất bị xóa hoặc hết quyền truy cập, khiến các bản backup còn nguyên byte nhưng không thể giải mã.
- DNS, identity provider hoặc network control plane dùng chung gặp lỗi, chặn cả thao tác quản trị production lẫn restore.
- Một nhân viên thao tác nhầm trên storage dùng chung và xóa cả bản chính lẫn bản backup.

Tách miền lỗi giúp giảm xác suất một sự cố đơn lẻ làm mất cả dữ liệu đang hoạt động và đường phục hồi. Nó không loại bỏ mọi rủi ro. Cần xác định các nguyên nhân lỗi chung còn lại, đo khả năng restore và ghi rõ giới hạn.

### Backup job thành công chưa chứng minh khả năng phục hồi

Trạng thái backup job thành công chỉ chứng minh quy trình tạo bản sao đã hoàn thành theo cách công cụ báo cáo. Nó chưa chứng minh:

- Bản backup đã được ghi sang miền lỗi độc lập.
- Tài khoản production không thể xóa hoặc sửa nội dung backup.
- Retention và immutability được thực thi.
- Khóa mã hóa còn tồn tại và có thể truy cập trong tình huống khẩn cấp.
- Catalog, metadata và thông tin cần thiết để tìm đúng bản backup còn nguyên.
- Có thể tải dữ liệu ra khỏi môi trường production.
- Restore hoàn tất trong RTO và dữ liệu đáp ứng RPO.
- Ứng dụng có thể khởi động và hoạt động sau khi restore.

Do đó, bằng chứng backup phải bao gồm cả kiểm tra tính độc lập và thử phục hồi thực tế.

## 2. Hiểu miền lỗi và shared fate giữa production với backup

**Miền lỗi (failure domain)** là nhóm thành phần có thể cùng bị ảnh hưởng bởi một nguyên nhân hoặc sự kiện. **Shared fate** xảy ra khi hai hệ thống tưởng như tách biệt nhưng vẫn phụ thuộc vào một thành phần, quyền hạn hoặc điều kiện chung khiến chúng có thể cùng thất bại.

Một backup chỉ độc lập khi những nguyên nhân lỗi quan trọng của production không thể dễ dàng tác động đến bản backup hoặc khả năng restore. Không nhất thiết phải tách mọi thứ tuyệt đối; mức tách biệt cần tương xứng với tác động kinh doanh và kịch bản cần chịu đựng.

### Các lớp miền lỗi cần xem xét

| Lớp | Shared fate có thể gặp | Cách giảm phụ thuộc chung |
|---|---|---|
| Account / subscription / project | Production identity có quyền xóa bucket hoặc snapshot backup trong cùng account | Tách account, subscription hoặc project quản trị |
| Identity / IAM | Cùng một admin, role hoặc federation có quyền sửa production và backup | Tách role, giới hạn quyền, dùng danh tính backup độc lập |
| Credential / secret | Credential ứng dụng hoặc pipeline có quyền xóa backup | Dùng credential riêng, quyền ghi hạn chế và không cấp quyền xóa |
| Storage | Backup nằm cùng volume, cluster hoặc storage account có thể bị xóa cùng | Dùng storage target độc lập, retention lock và bản sao khác nền tảng khi cần |
| Region / zone | Production và backup cùng vùng địa lý hoặc cùng miền sự cố | Sao chép sang region khác theo yêu cầu DR |
| Network / DNS | Restore phụ thuộc DNS, VPN, gateway hoặc route chỉ có ở production | Có đường quản trị và kết nối phục hồi được kiểm thử |
| Control plane | Cùng một control plane quản lý cả production và backup | Tách quyền quản trị, bảo vệ policy và chuẩn bị quy trình truy cập độc lập |
| Encryption / KMS | Cùng một key hoặc key administrator có thể làm mất khả năng giải mã | Tách key domain, bảo vệ key và kiểm thử quyền restore |
| Catalog / metadata | Mất catalog backup làm không tìm được bản cần restore | Sao lưu catalog, cấu hình và metadata độc lập |
| People / process | Chỉ một nhóm hoặc một người có thể phê duyệt và thực hiện restore | Phân vai, backup operator, break-glass và runbook |
| Provider / supply chain | Cùng nhà cung cấp hoặc công cụ backup gặp lỗi diện rộng | Xem xét bản sao độc lập ngoài nền tảng hoặc export format phù hợp |

### Vẽ dependency map cho đường phục hồi

Cần lập bản đồ cả đường tạo backup và đường restore. Hai đường này có thể có các phụ thuộc khác nhau.

Đường tạo backup thường gồm:

1. Production database hoặc filesystem.
2. Backup agent hoặc API export.
3. Scheduler và orchestration.
4. Credential có quyền đọc dữ liệu.
5. Network path đến backup target.
6. Backup storage và retention policy.
7. Encryption key và metadata catalog.
8. Monitoring, alert và job history.

Đường restore có thể cần:

1. Người được ủy quyền và danh tính khẩn cấp.
2. Kênh quản trị và network độc lập.
3. Catalog hoặc bản kê vị trí backup.
4. Khóa giải mã.
5. Công cụ restore và image/package cần thiết.
6. Hạ tầng sạch để khởi tạo môi trường phục hồi.
7. Quy trình xác minh tính toàn vẹn.
8. DNS, certificate, identity và các dependency để đưa dịch vụ hoạt động lại.

Nếu đường restore phụ thuộc vào chính production đang bị sự cố, khả năng phục hồi có thể bị chặn. Ví dụ, runbook yêu cầu đăng nhập vào identity provider production để lấy backup credential, nhưng identity provider đó đang bị xâm nhập. Thiết kế phải có cách truy cập khẩn cấp độc lập và được kiểm soát.

## 3. Xác định kịch bản đe dọa và mức độ tách biệt cần thiết

Không phải dịch vụ nào cũng cần cùng một kiến trúc backup. Trước tiên cần xác định sự cố cần chống chịu, phạm vi thiệt hại và thời gian phục hồi.

### Threat model cho backup

Các nhóm kịch bản thường gặp:

| Kịch bản | Tài sản có nguy cơ | Câu hỏi cần đánh giá |
|---|---|---|
| Xóa nhầm | Database, volume, snapshot, bucket | Có thể xóa bản backup ngoài retention window không? |
| Ransomware | Production và backup có thể truy cập từ credential bị chiếm | Kẻ tấn công có thể mã hóa hoặc xóa backup không? |
| Credential compromise | IAM role, service account, access key | Credential bị lộ có quyền gì trên backup target? |
| Insider threat | Dữ liệu và policy retention | Một người có thể vừa tạo vừa xóa hoặc rút ngắn retention không? |
| Malicious / faulty automation | IaC, CI/CD, backup policy | Một thay đổi tự động có thể xóa hàng loạt backup không? |
| Region outage | Production, snapshot, KMS, catalog | Có bản backup ngoài failure domain của region không? |
| Provider outage | Storage, API quản trị, control plane | Có cách truy cập hoặc export dữ liệu qua đường khác không? |
| Key loss | Encrypted backup | Có thể khôi phục key và quyền giải mã không? |
| Data corruption | Database, backup chain, replicated copy | Có điểm phục hồi sạch trước thời điểm hỏng không? |
| Catalog loss | Backup index, manifest, metadata | Có thể tìm và dựng lại danh mục backup không? |
| Network isolation | Production network, VPN, private endpoint | Restore có đường kết nối thay thế không? |
| Process failure | Người trực, approver, runbook | Có đội thay thế và quyền khẩn cấp không? |

Threat model nên xác định tác nhân, quyền họ có thể chiếm, thành phần họ có thể tác động và mục tiêu phục hồi. Ví dụ, ransomware thường có thể dùng quyền ghi của ứng dụng và credential quản trị đã bị đánh cắp; một lỗi region lại có thể ảnh hưởng đến toàn bộ dịch vụ nền tảng trong cùng vùng. Biện pháp phòng vệ phải phù hợp với nguyên nhân.

### Xác định mức độc lập theo criticality

Có thể chia dịch vụ thành các mức tham khảo:

- Dịch vụ có thể tái tạo dữ liệu từ nguồn khác và chịu được thời gian phục hồi dài hơn có thể dùng backup trong cùng nền tảng nhưng vẫn cần chống xóa nhầm và lỗi credential.
- Dịch vụ nghiệp vụ quan trọng cần bản sao ở account hoặc project riêng, retention được khóa và restore được kiểm thử.
- Dịch vụ có tác động nghiêm trọng khi mất dữ liệu hoặc cần phục hồi khi region/provider bị sự cố có thể cần bản sao cross-region, cross-account, immutable hoặc offline, cùng một đường restore độc lập.

Đây là khung định hướng, không phải phân loại bắt buộc. Service owner và business owner phải xác định yêu cầu theo BIA, RPO, RTO, nghĩa vụ lưu giữ và mô hình đe dọa.

## 4. Tách biệt tài khoản, subscription và quyền quản trị

Tách account hoặc project là một cách quan trọng để giảm blast radius. Nếu production administrator có quyền quản trị toàn bộ backup target, việc tạo account riêng nhưng dùng chung quyền quản trị sẽ không tạo ra sự độc lập thực chất.

### Mô hình tách account

Một mô hình tham khảo:

~~~mermaid
flowchart TD
    subgraph PROD["Production account / subscription"]
        APP["Application"]
        DB["Production database"]
        AGENT["Backup exporter / agent"]
    end

    subgraph BACKUP["Backup account / subscription"]
        VAULT["Backup vault"]
        LOCK["Retention / immutability policy"]
        CATALOG["Backup catalog"]
    end

    subgraph RECOVERY["Recovery account / clean environment"]
        RESTORE["Restore tooling"]
        TARGET["Isolated restore environment"]
        VERIFY["Integrity and application validation"]
    end

    DB --> AGENT
    AGENT -->|"Write-only / scoped backup path"| VAULT
    VAULT --> LOCK
    VAULT --> CATALOG
    RESTORE -->|"Authorized restore read"| VAULT
    RESTORE --> TARGET
    TARGET --> VERIFY
~~~

Trong mô hình này:

- Production có thể gửi dữ liệu backup qua một đường được cấp quyền giới hạn.
- Production workload không có quyền xóa backup, thay đổi retention hoặc quản trị vault.
- Backup account sở hữu storage, retention và audit.
- Recovery account hoặc môi trường sạch có công cụ để restore khi production không đáng tin cậy.
- Quyền truy cập restore được cấp theo quy trình khẩn cấp và ghi audit.

Tách account không đủ nếu một organization administrator, identity federation hoặc automation role vẫn có quyền xóa tất cả account. Cần phân tích quyền ở cấp cao nhất và quy trình khôi phục quyền quản trị.

### Tách quyền ghi, đọc và xóa

Nên phân biệt các quyền:

| Vai trò | Quyền phù hợp | Quyền cần hạn chế |
|---|---|---|
| Backup writer | Ghi backup vào target hoặc prefix được chỉ định | Không xóa, không sửa retention, không quản trị account |
| Backup operator | Theo dõi job, kiểm tra kết quả, quản lý lịch theo quyền | Không tự phá immutability hoặc xóa bản còn retention |
| Restore operator | Đọc và restore bản backup được phép | Không thay đổi retention hoặc xóa vault |
| Backup security administrator | Quản lý policy và quyền backup | Dùng tài khoản riêng, MFA, approval và audit |
| Emergency approver | Phê duyệt hành động đặc quyền theo quy trình | Không dùng quyền thường trực rộng hơn nhu cầu |
| Production application identity | Đọc/ghi dữ liệu ứng dụng | Không có quyền quản trị backup |

Cần dùng least privilege và tách nhiệm vụ. Người hoặc service account tạo backup không nên mặc nhiên có quyền xóa backup. Người vận hành production không nên có khả năng rút ngắn retention hoặc phá khóa immutability chỉ bằng credential ứng dụng.

### Kiểm soát thay đổi policy

Retention, immutability, replication và encryption policy là cấu hình có tác động lớn. Cần:

- Version hóa policy và lưu audit.
- Yêu cầu phê duyệt cho thay đổi có thể giảm bảo vệ.
- Có thời gian chờ hoặc approval bổ sung cho thao tác xóa.
- Cảnh báo khi retention bị rút ngắn, lock bị thay đổi hoặc replication bị tắt.
- Bảo vệ IaC state, pipeline và quyền deploy policy.
- Kiểm thử rằng role production không thể thay đổi policy backup.

## 5. Tách biệt danh tính và credential

Một trong các nguyên nhân shared fate phổ biến nhất là dùng chung danh tính hoặc credential. Nếu credential của production bị chiếm, kẻ tấn công có thể dùng chính nó để xóa backup hoặc thay đổi policy.

### Credential chuyên dụng cho backup

Credential tạo backup nên:

- Chỉ đọc dữ liệu nguồn cần thiết.
- Chỉ ghi vào target hoặc namespace được chỉ định.
- Không có quyền xóa object hoặc vault.
- Không có quyền thay đổi retention, immutability hoặc encryption policy.
- Có thời hạn hoặc cơ chế luân chuyển phù hợp.
- Được lưu trong secret manager với quyền truy cập tối thiểu.
- Có audit cho lần sử dụng và thay đổi quyền.

Không nhúng backup admin key trong image, source code, script hoặc file cấu hình production. Không chia sẻ credential restore rộng rãi giữa nhiều đội.

### Danh tính restore độc lập

Khi production identity provider bị xâm nhập hoặc ngừng hoạt động, restore vẫn cần thực hiện được. Tổ chức có thể chuẩn bị:

- Emergency identity riêng trong phạm vi backup/recovery.
- MFA và quy trình break-glass.
- Hai người phê duyệt cho hành động có tác động lớn.
- Credential khẩn cấp được lưu và kiểm soát theo chính sách.
- Cơ chế thu hồi và luân chuyển sau khi sử dụng.
- Kiểm thử đăng nhập trong diễn tập mà không dựa vào identity path production.

Break-glass không nên trở thành tài khoản quản trị dùng chung. Cần gán người chịu trách nhiệm, bảo vệ thông tin xác thực, giới hạn thời gian quyền được cấp và rà soát audit sau khi sử dụng.

### Tách biệt quyền KMS và quyền dữ liệu

Khóa mã hóa có thể là điểm phụ thuộc chung. Nếu cùng một key administrator có quyền xóa key được dùng bởi production và backup, dữ liệu backup có thể trở nên không thể giải mã dù object vẫn còn.

Cần xác định:

- Key nào mã hóa backup và key nào mã hóa production.
- Ai có quyền sử dụng key, ai có quyền quản trị key và ai có quyền xóa key.
- Backup key có được bảo vệ khỏi credential production không.
- Key có chính sách retention, recovery hoặc deletion protection phù hợp không.
- Có bản sao hoặc quy trình phục hồi key theo chính sách không.
- Quyền giải mã có thể được cấp trong recovery environment không.
- Việc luân chuyển key ảnh hưởng thế nào đến bản backup cũ.

Tách key không có nghĩa lưu bản key thô cạnh backup. Cần tuân thủ quy trình quản lý khóa, kiểm soát truy cập và yêu cầu bảo mật. Việc khôi phục key phải được diễn tập vì backup không thể restore nếu key hoặc metadata cần thiết bị mất.

## 6. Tách biệt vùng địa lý, storage và nền tảng

Tách biệt vật lý hoặc logic ở lớp lưu trữ giúp chống lại một số sự cố hạ tầng và provider. Tuy nhiên, cần hiểu chính xác phạm vi mà nhà cung cấp bảo đảm.

### Cross-zone và cross-region

- **Cross-zone** có thể bảo vệ trước sự cố cục bộ của zone, nhưng không nhất thiết chống được lỗi region hoặc control plane toàn vùng.
- **Cross-region** giúp giảm shared fate ở cấp region, nhưng có thể vẫn phụ thuộc cùng account, identity, KMS hoặc organization.
- **Cross-account và cross-region** kết hợp hai lớp tách biệt, giảm nguy cơ một quyền quản trị hoặc sự cố vùng tác động cả hai.
- **Cross-provider** có thể giảm phụ thuộc vào một nhà cung cấp, nhưng làm tăng chi phí, độ phức tạp, thời gian truyền dữ liệu và yêu cầu kiểm thử restore.

Không nên coi một bản sao cross-region tự động là immutable hoặc độc lập về quyền. Nếu production account có quyền xóa replica ở region khác, backup vẫn có thể bị phá hủy bởi cùng credential.

### Storage độc lập và bản sao offline

Các lựa chọn có thể gồm:

- Backup vault hoặc storage account chuyên dụng.
- Object storage với retention lock hoặc write-once-read-many.
- Bản sao được replicate sang account khác.
- Bản sao offline hoặc air-gapped theo quy trình.
- Export định kỳ sang định dạng có thể đọc bởi công cụ độc lập.
- Bản sao trên nền tảng hoặc provider khác khi rủi ro yêu cầu.

Offline hoặc air-gapped copy có thể bảo vệ trước credential và malware có thể truy cập mạng production, nhưng tạo thêm yêu cầu vận hành: quy trình gắn kết, kiểm tra media, bảo quản vật lý, mã hóa, kiểm kê và kiểm thử đọc. Không nên tạo bản offline rồi bỏ quên không kiểm tra khả năng đọc.

### Hiểu rõ giới hạn của snapshot và replication

Snapshot và replication thường hữu ích cho availability hoặc khôi phục nhanh, nhưng không tự động thay thế backup độc lập:

- Snapshot có thể bị xóa cùng quyền quản trị với volume nguồn.
- Replication có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu bị mã hóa.
- Replica có thể chứa dữ liệu đã hỏng trước khi phát hiện.
- Snapshot phụ thuộc cùng storage service hoặc account có thể cùng chịu sự cố provider.
- Replication lag có thể khiến bản sao không đáp ứng RPO.

Cần phân biệt high availability, replication, point-in-time recovery và backup. Chúng giải quyết các loại lỗi khác nhau và cần được kết hợp theo yêu cầu.

## 7. Immutability, retention và bảo vệ khỏi ransomware

**Immutability** là khả năng ngăn nội dung backup bị sửa hoặc xóa trong một khoảng thời gian được bảo vệ. Cơ chế này thường được triển khai bằng retention lock, object lock hoặc write-once-read-many policy.

Immutability giúp giảm nguy cơ ransomware hoặc credential bị chiếm xóa các bản backup, nhưng chỉ có hiệu lực nếu policy và quyền quản trị được bảo vệ đúng cách.

### Retention lock

Cần xác định:

- Thời gian retention tối thiểu và tối đa.
- Lock ở chế độ governance hay compliance theo khả năng nền tảng.
- Ai có thể thay đổi hoặc bypass lock.
- Khi nào object được phép hết hạn.
- Cách xử lý dữ liệu pháp lý cần giữ lâu hơn.
- Chi phí lưu trữ và lifecycle transition.
- Quy trình kiểm tra policy sau thay đổi.

Một policy chỉ ghi “backup immutable” mà không có bằng chứng cấu hình và test quyền xóa là chưa đủ.

### Chống ransomware

Một thiết kế chống ransomware nên xem xét:

- Credential production không thể xóa hoặc ghi đè backup.
- Bản backup có retention lock và account riêng.
- Có bản sao ở failure domain khác.
- Backup catalog và log được bảo vệ.
- Có khả năng nhận diện bản backup bị nhiễm hoặc chứa dữ liệu đã bị mã hóa.
- Có điểm phục hồi trước thời điểm xâm nhập.
- Có môi trường restore sạch, không tự động đưa malware hoặc cấu hình bị xâm nhập trở lại.
- Quy trình xác nhận an toàn trước khi reconnect production.

Ransomware có thể tồn tại trong hệ thống một thời gian trước khi được phát hiện. Nếu chỉ giữ bản backup mới nhất, mọi bản gần nhất có thể đã chứa dữ liệu bị mã hóa hoặc đã bị sửa sai. Retention cần đủ lịch sử để chọn một điểm phục hồi sạch, theo mô hình đe dọa và chính sách dữ liệu.

### Không đánh đồng immutability với tính đúng đắn

Immutability bảo vệ bản backup khỏi thay đổi sau khi ghi. Nó không chứng minh dữ liệu được backup là hợp lệ tại thời điểm tạo. Nếu database đã bị corruption hoặc attacker đã thay đổi dữ liệu trước khi backup chạy, bản immutable vẫn lưu dữ liệu hỏng.

Cần kết hợp backup với integrity check, malware scanning khi phù hợp, point-in-time recovery, anomaly detection, nhiều điểm phục hồi và quy trình chọn bản sạch.

## 8. Bảo vệ catalog, metadata và cấu hình phục hồi

Để restore, tổ chức cần biết bản backup nằm ở đâu, thuộc workload nào, được tạo khi nào, dùng key nào và cần thứ tự khôi phục nào. Catalog hoặc manifest bị mất có thể khiến dữ liệu còn tồn tại nhưng không thể tìm hoặc giải mã.

Các thông tin cần bảo vệ gồm:

- Backup ID, timestamp và nguồn dữ liệu.
- Database/schema version hoặc application version.
- Backup type: full, incremental, differential, log/WAL hoặc snapshot.
- Dependency giữa các phần trong backup chain.
- Encryption key identifier và metadata cần giải mã.
- Checksum, manifest và integrity status.
- Retention, region, account, storage location.
- Restore order và dependency order.
- Cấu hình ứng dụng, network, identity và infrastructure cần thiết.
- Kết quả kiểm thử restore và bản runbook tương ứng.

### Sao lưu chính catalog và cấu hình backup

Catalog cần có bản sao độc lập, versioning và khả năng dựng lại từ manifest nếu nền tảng hỗ trợ. Cấu hình backup policy, IaC, script và runbook cũng cần được lưu ở nơi không phụ thuộc duy nhất vào production repository hoặc account bị bảo vệ.

Nếu backup catalog chứa thông tin nhạy cảm, cần mã hóa và kiểm soát quyền. Không nên đưa credential hoặc secret thô vào catalog.

### Restore không nên phụ thuộc vào production control plane

Một số công cụ backup cần control plane của provider để liệt kê vault, tạo restore job hoặc cấp quyền. Nếu control plane gặp sự cố, restore có thể bị chặn dù object còn nguyên.

Cần đánh giá:

- Có API hoặc quy trình truy cập thay thế được nhà cung cấp hỗ trợ không?
- Có thể export backup sang định dạng khác không?
- Có công cụ restore độc lập được lưu ở recovery account không?
- Image, package, plugin và license của công cụ restore có sẵn không?
- Có thể dựng network và identity tối thiểu mà không dùng production control plane không?
- Đường hỗ trợ nhà cung cấp và quyền mở ticket khẩn cấp có rõ không?

Không phải mọi dịch vụ managed backup đều cho phép restore hoàn toàn độc lập với control plane của provider. Nếu còn phụ thuộc, cần ghi nhận đây là rủi ro và có phương án dự phòng phù hợp, thay vì giả định đã tách biệt hoàn toàn.

## 9. Thiết kế đường restore độc lập và môi trường sạch

Khả năng restore phải được thiết kế cùng lúc với backup. Một bản sao ở account riêng nhưng không có người có quyền truy cập, công cụ giải mã hoặc hạ tầng đích vẫn không thể giúp phục hồi.

### Recovery environment

Môi trường phục hồi nên có khả năng được khởi tạo khi production không đáng tin cậy. Có thể chuẩn bị:

- Recovery account hoặc subscription.
- Network segment riêng, có route và DNS được kiểm soát.
- Identity khẩn cấp và MFA.
- Restore tooling, image và package đã kiểm tra.
- Truy cập backup vault và encryption key theo quyền được phê duyệt.
- IaC hoặc cấu hình nền tảng có bản sao độc lập.
- Scanner và quy trình kiểm tra malware/integrity.
- Cơ chế kiểm thử ứng dụng trước khi mở kết nối trở lại production.
- Kênh liên lạc sự cố và runbook có thể truy cập ngoài production.

Môi trường sạch cần được tách khỏi tài nguyên có thể bị xâm nhập. Không restore trực tiếp vào một host hoặc network đã bị ransomware kiểm soát nếu chưa có quy trình làm sạch và xác minh.

### Restore dependency graph

~~~mermaid
flowchart TD
    A["Incident được xác nhận"] --> B["Kích hoạt recovery authority"]
    B --> C["Truy cập recovery identity và network"]
    C --> D["Đọc backup catalog / manifest"]
    D --> E["Lấy quyền giải mã key"]
    E --> F["Chọn recovery point sạch"]
    F --> G["Restore vào môi trường cô lập"]
    G --> H["Kiểm tra checksum và tính toàn vẹn"]
    H --> I["Kiểm thử schema và ứng dụng"]
    I --> J["Đối soát dữ liệu và phê duyệt"]
    J --> K["Mở kết nối theo từng bước"]
~~~

Nếu một bước phụ thuộc vào production đang lỗi, cần tìm cách thay thế hoặc ghi rõ giới hạn RTO. Ví dụ, nếu DNS quản trị chỉ tồn tại trong production, recovery environment cần DNS resolver hoặc cách truy cập theo địa chỉ đã được kiểm soát.

### Chọn recovery point

Không phải bản backup mới nhất luôn là bản tốt nhất. Cần xem:

- Thời điểm dữ liệu bắt đầu bị hỏng hoặc bị xâm nhập.
- RPO và transaction log có đủ để phục hồi đến điểm cần thiết không.
- Integrity check của bản backup.
- Kết quả malware scanning hoặc kiểm tra bất thường khi phù hợp.
- Tính tương thích giữa backup, schema và phiên bản ứng dụng.
- Khả năng khôi phục key và catalog.
- Rủi ro mất dữ liệu phát sinh sau recovery point.

Quyết định chọn điểm phục hồi cần có owner nghiệp vụ và incident authority theo chính sách. Nếu không xác định được thời điểm corruption, có thể cần restore nhiều điểm để kiểm tra hoặc phối hợp điều tra trước khi mở dịch vụ.

## 10. Đánh giá RPO, RTO và độ độc lập của backup

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa mà nghiệp vụ có thể chấp nhận, thường biểu diễn bằng khoảng thời gian giữa điểm dữ liệu gần nhất có thể khôi phục và thời điểm sự cố. **RTO (Recovery Time Objective)** là thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng về mức hoạt động đã định.

Backup có miền lỗi độc lập nhưng tạo mỗi ngày một lần có thể không đáp ứng RPO 15 phút. Một bản sao cross-region có thể đáp ứng RPO nhưng restore quá chậm, không đạt RTO. Cần đánh giá cả hai.

### Những yếu tố ảnh hưởng RPO

- Tần suất full/incremental backup.
- Transaction log, WAL hoặc continuous data protection.
- Replication lag và thời gian truyền dữ liệu.
- Lịch snapshot và cửa sổ backup.
- Thời gian phát hiện job lỗi.
- Khoảng trống giữa các recovery point.
- Khả năng truy cập bản sao khi production account hoặc region lỗi.

### Những yếu tố ảnh hưởng RTO

- Thời gian phát hiện và tuyên bố sự cố.
- Thời gian cấp quyền recovery và truy cập vault.
- Thời gian tìm catalog và chọn recovery point.
- Thời gian lấy key, tải và giải mã dữ liệu.
- Throughput mạng và dung lượng cần restore.
- Thời gian dựng hạ tầng, database và ứng dụng.
- Kiểm tra integrity, schema, application và reconciliation.
- Thời gian phê duyệt và chuyển traffic.

Một phép tính RTO nên tính cả bước con người và kiểm chứng, không chỉ thời gian công cụ restore dữ liệu.

### Bảng kiểm tra RPO/RTO

| Câu hỏi | Bằng chứng |
|---|---|
| Recovery point gần nhất cách thời điểm sự cố bao lâu? | Backup timestamp, log position, restore test |
| Có bản sao ngoài failure domain của production không? | Account/region/storage architecture |
| Bản backup có thể được truy cập khi production identity lỗi không? | Diễn tập recovery identity |
| Key và catalog có sẵn không? | Key recovery test, catalog restore |
| Restore mất bao lâu ở kích thước dữ liệu thực tế? | Timed restore report |
| Ứng dụng hoạt động được sau restore không? | Functional validation |
| Dữ liệu có đúng và đầy đủ không? | Checksums, invariants, reconciliation |
| Mục tiêu RPO/RTO có đạt trong kịch bản đã thử không? | Report so sánh actual và objective |

## 11. Kiểm chứng miền lỗi bằng thử nghiệm

Một sơ đồ kiến trúc hoặc policy document chưa đủ để chứng minh backup được cô lập. Cần thử các quyền và đường phụ thuộc thực tế.

### Kiểm thử quyền và khả năng xóa

- Dùng production application identity thử ghi backup vào target đúng phạm vi.
- Xác nhận identity này không thể xóa object, vault hoặc thay retention.
- Xác nhận role production không thể tắt immutability hoặc xóa encryption key.
- Thử policy change trong môi trường an toàn để xác nhận approval và audit.
- Xác nhận backup account có thể từ chối thao tác xóa từ credential production.
- Kiểm tra quyền của organization administrator và automation role ở cấp cao nhất.

Các phép thử phải được thực hiện trong môi trường kiểm thử hoặc với đối tượng thử được phê duyệt. Không thử xóa backup production thật để chứng minh policy.

### Kiểm thử restore độc lập

- Ngắt hoặc giả lập không truy cập được production identity provider.
- Dùng recovery identity theo quy trình break-glass.
- Truy cập backup vault từ recovery environment.
- Khôi phục catalog hoặc sử dụng manifest độc lập.
- Lấy key và giải mã backup theo quy trình được phê duyệt.
- Restore sang môi trường sạch, không dùng storage hoặc host production.
- Xác minh checksum, schema, dữ liệu và chức năng ứng dụng.
- Đo thời gian từng bước và tổng RTO.
- Ghi lại bước nào còn phụ thuộc control plane hoặc nhân sự bên ngoài.

### Kịch bản failure-domain test

| Kịch bản | Điều cần xác minh |
|---|---|
| Production account bị khóa | Backup account và recovery access vẫn hoạt động |
| Production credential bị lộ | Credential đó không xóa hoặc sửa được backup |
| Production region unavailable | Có thể truy cập bản sao ngoài region và restore |
| Backup job ghi dữ liệu lỗi | Integrity check phát hiện bản backup không hợp lệ |
| Ransomware trong production | Bản immutable/offline không bị thay đổi và có recovery point sạch |
| KMS hoặc key admin unavailable | Có quy trình khôi phục key độc lập, được kiểm soát |
| Backup catalog mất | Có thể dựng lại catalog hoặc dùng manifest dự phòng |
| Network production bị cô lập | Recovery network vẫn truy cập được backup |
| Backup provider control plane lỗi | Đã xác định được giới hạn và phương án thay thế |
| Recovery operator vắng mặt | Có backup operator và approver thay thế |
| Restore từ bản incremental | Chuỗi full/incremental/log đầy đủ và đúng thứ tự |
| Recovery environment bị nhiễm | Có cách dựng môi trường sạch và kiểm tra trước khi restore |

### Bằng chứng cần lưu

Một báo cáo thử nghiệm nên ghi:

- Kịch bản, phạm vi và giả thuyết.
- Backup ID, recovery point và nguồn dữ liệu.
- Account, region, storage và identity được sử dụng.
- Quyền đã kiểm tra và kết quả allow/deny.
- Key, catalog và công cụ restore cần thiết.
- Thời gian truy cập, tải, giải mã, restore và validation.
- RPO/RTO mục tiêu và kết quả thực tế.
- Lỗi, giới hạn, bước thủ công và phụ thuộc còn lại.
- Người thực hiện, approver và liên kết runbook.
- Hành động khắc phục, owner và thời hạn.

## 12. Tích hợp backup isolation vào quy trình vận hành

Backup isolation không phải cấu hình làm một lần rồi bỏ quên. Account, IAM, key, storage policy, region, nhà cung cấp và yêu cầu nghiệp vụ đều có thể thay đổi.

### Ownership

Cần phân định:

- Service owner xác nhận dữ liệu cần bảo vệ, criticality và RPO/RTO.
- Backup platform owner quản lý vault, retention, immutability và job.
- Security owner đánh giá threat model, IAM, encryption và ransomware controls.
- Recovery owner duy trì recovery environment, tooling và runbook.
- Operations/SRE theo dõi job, cảnh báo, lag, dung lượng và kết quả kiểm thử.
- Business owner xác nhận dữ liệu và chức năng sau phục hồi đáp ứng nhu cầu.

Một đội có thể kiêm nhiều vai trò, nhưng cần ghi rõ ai chịu trách nhiệm cuối cùng và ai được phép phê duyệt hành động đặc quyền.

### Cảnh báo vận hành

Nên theo dõi:

- Backup job failure hoặc không có recovery point mới.
- Replication lag hoặc copy job bị dừng.
- Thay đổi retention, object lock hoặc immutability.
- Thao tác delete/overwrite bị từ chối hoặc được thực hiện.
- Quyền IAM bất thường hoặc credential mới có quyền xóa.
- Key sắp hết hạn, bị disable hoặc có yêu cầu deletion.
- Catalog/manifest không đồng bộ.
- Storage capacity hoặc quota gần đầy.
- Restore test thất bại hoặc vượt RTO.
- Bản backup không qua integrity check.
- Recovery account hoặc break-glass access chưa được kiểm tra.

Cảnh báo cần gửi đến owner phù hợp. Nếu backup job lỗi mà chỉ thông báo trong production monitoring đang bị sự cố, đội có thể không nhận được cảnh báo. Cần có kênh giám sát độc lập hoặc cơ chế thông báo ngoài miền lỗi chính.

### Runbook

Runbook backup/restore cần nêu:

- Điều kiện kích hoạt backup incident hoặc recovery.
- Cách xác định bản backup gần nhất và bản sạch.
- Cách truy cập backup account và recovery identity.
- Cách lấy catalog, key và công cụ restore.
- Thứ tự restore dữ liệu và dependency.
- Cách kiểm tra integrity và application behavior.
- Cách đối soát dữ liệu và xác nhận RPO.
- Người có quyền phê duyệt mở lại traffic.
- Kênh liên lạc nếu control plane hoặc provider gặp sự cố.
- Cách thu hồi break-glass và rà soát audit sau sự cố.

Runbook phải được lưu ở nơi có thể truy cập khi production documentation system hoặc identity provider chính không hoạt động.

## 13. Ví dụ tổng hợp: bảo vệ backup của dịch vụ thanh toán

Một dịch vụ thanh toán chạy trên cloud với database managed, object storage, KMS và backup vault. Ban đầu, production database và backup vault cùng nằm trong một account; role của pipeline có quyền ghi và xóa backup. Key dùng để mã hóa production cũng được dùng cho backup. Đội vận hành phát hiện thiết kế này có shared fate lớn.

### Phân tích rủi ro

| Thành phần | Thiết kế ban đầu | Rủi ro | Hướng xử lý |
|---|---|---|---|
| Account | Production và backup cùng account | Credential account có thể xóa cả hai | Chuyển vault sang backup account |
| IAM | Pipeline có quyền ghi và xóa | Credential bị chiếm có thể phá backup | Tách writer role chỉ được ghi |
| Retention | Có thể sửa bằng role production | Attacker rút ngắn retention | Retention lock và approval riêng |
| Region | Backup cùng region | Region outage ảnh hưởng cả hai | Copy sang region khác theo RPO |
| KMS | Dùng chung key và admin | Key bị xóa làm mất khả năng giải mã | Tách key domain và bảo vệ key lifecycle |
| Catalog | Chỉ lưu trong production | Mất production làm mất chỉ dẫn restore | Backup catalog/manifest độc lập |
| Recovery | Restore bằng production identity | Không restore được khi identity bị xâm nhập | Recovery identity và network riêng |
| Monitoring | Alert gửi vào production dashboard | Không nhận cảnh báo khi production down | Kênh alert độc lập |

### Kiến trúc sau cải thiện

- Production database gửi backup bằng writer identity giới hạn quyền.
- Backup account sở hữu vault, retention và audit.
- Backup copy được chuyển sang region khác theo mục tiêu phục hồi.
- Object lock hoặc immutable retention ngăn xóa trong thời hạn đã phê duyệt.
- Backup key được bảo vệ bằng quy trình key management riêng.
- Catalog và runbook có bản sao ngoài production.
- Recovery account có identity, network và restore tooling độc lập.
- Restore test được thực hiện định kỳ trên môi trường cô lập.

### Kiểm tra trong ORR

ORR yêu cầu bằng chứng rằng production credential không thể xóa backup; retention lock có hiệu lực; recovery identity truy cập được vault; key và catalog có thể lấy; bản sao ngoài region có thể restore; và ứng dụng thanh toán hoạt động sau validation. Đội cũng cần xác định cách xử lý giao dịch đang pending tại thời điểm recovery và đối soát với provider trước khi mở lại xử lý giao dịch mới.

Không nên đánh dấu Ready chỉ vì backup account đã được tạo. Phải chứng minh đường restore độc lập hoạt động và các giới hạn còn lại đã được owner chấp nhận.

## 14. Mẫu hồ sơ backup isolation

Mẫu dưới đây minh họa thông tin nên quản lý trong service profile hoặc tài liệu vận hành. Đây không phải schema chuẩn của một nền tảng cụ thể.

~~~yaml
backup_protection:
  service: payment-service
  owner: payments-service-owner
  criticality: high

  protected_assets:
    - payment-database
    - transaction-ledger
    - backup-catalog
    - service-configuration

  objectives:
    rpo_minutes: 15
    rto_minutes: 120

  failure_domain:
    production_account: prod-account
    backup_account: isolated-backup-account
    recovery_account: clean-recovery-account
    backup_region: secondary-region
    storage_type: immutable-object-vault

  access:
    production_backup_role: write-only-scoped
    restore_role: recovery-only
    delete_permission: separate-approval
    break_glass: enabled
    mfa_required: true

  protection:
    immutable_retention_days: 35
    cross_region_copy: enabled
    encryption_key_domain: backup-key-domain
    catalog_copy: independent
    integrity_validation: enabled

  recovery:
    environment: isolated-recovery-network
    runbook: "link-to-approved-runbook"
    last_restore_test: "YYYY-MM-DD"
    measured_rpo_minutes: 10
    measured_rto_minutes: 95

  review:
    owner: payments-service-owner
    next_review: "YYYY-MM-DD"
~~~

Các giá trị trong mẫu chỉ minh họa. RPO, RTO, retention, region, account, quyền truy cập và loại storage phải được xác định theo yêu cầu thực tế, hợp đồng nhà cung cấp và chính sách bảo mật. Không dùng tên account hoặc key minh họa như giá trị triển khai.

## 15. Đưa kết quả vào Operational Readiness Review

ORR cần xem xét backup isolation như một thuộc tính kiến trúc và năng lực vận hành, không chỉ là một job định kỳ.

Các câu hỏi cần trả lời:

- Production và backup có dùng chung account, identity, credential hoặc quyền xóa không?
- Production workload có thể thay đổi retention, immutability hoặc encryption policy không?
- Bản backup có nằm ngoài failure domain region/provider cần chịu đựng không?
- Backup key và catalog có thể truy cập khi production control plane lỗi không?
- Có bản sao immutable/offline phù hợp với threat model không?
- Có recovery identity, network và environment sạch không?
- Runbook có thể truy cập ngoài production không?
- Restore test có đo actual RPO/RTO và xác minh application/data correctness không?
- Monitoring backup và alert có độc lập với miền lỗi chính không?
- Rủi ro shared fate còn lại có owner và người phê duyệt không?

Có thể sử dụng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến backup isolation |
|---|---|
| **Ready** | Các miền lỗi quan trọng đã được tách phù hợp; quyền, key, catalog và đường restore được kiểm chứng |
| **Ready with actions** | Còn phụ thuộc chung trong giới hạn được chấp nhận, có biện pháp bù, owner, thời hạn và phê duyệt |
| **Not ready** | Production có thể xóa hoặc vô hiệu hóa mọi backup; không truy cập được bản sao khi production lỗi; hoặc restore chưa được chứng minh |

Một dịch vụ có thể không cần cross-provider nếu threat model và yêu cầu phục hồi không đòi hỏi. Tuy nhiên, lý do chọn mức tách biệt phải được ghi rõ. Việc không có cross-provider không tự động là blocker; việc không có bất kỳ bản backup nào độc lập với credential production có thể là rủi ro nghiêm trọng.

## 16. Những sai lầm thường gặp

**Coi snapshot cùng account là backup độc lập.** Snapshot có thể bị xóa bởi cùng credential quản trị. Cần tách quyền và đánh giá account-level failure.

**Chỉ tách storage mà không tách IAM.** Bucket riêng nhưng production admin có quyền xóa bucket vẫn có shared fate. Cần kiểm tra quyền hiệu lực ở mọi cấp.

**Dùng chung key cho production và backup mà không có kế hoạch recovery.** Key bị xóa hoặc mất quyền có thể làm cả hai không sử dụng được. Cần quản lý key lifecycle và thử restore.

**Cho rằng cross-region đủ chống ransomware.** Attacker có thể xóa replica ở region khác nếu quyền quản trị vẫn dùng chung. Cần account isolation và immutability.

**Coi replication là backup.** Replication có thể sao chép dữ liệu bị hỏng hoặc bị xóa. Cần recovery point lịch sử và integrity validation.

**Có immutable copy nhưng không kiểm tra dữ liệu sạch.** Bản immutable có thể chứa corruption hoặc malware đã tồn tại trước thời điểm backup. Cần nhiều recovery point và quy trình chọn bản sạch.

**Không backup catalog và metadata.** Object còn nhưng không biết thứ tự, key hoặc dependency để restore. Cần bản sao catalog độc lập.

**Restore phụ thuộc production identity và network.** Khi production bị xâm nhập hoặc ngừng hoạt động, đường phục hồi cũng bị chặn. Cần recovery identity và network được diễn tập.

**Không tính chi phí và thời gian restore.** Bản sao ở xa có thể có egress cost, quota hoặc throughput thấp làm vượt RTO. Cần thử ở quy mô dữ liệu thực.

**Không kiểm thử quyền xóa và retention.** Policy trên giấy không chứng minh credential thực tế không thể phá backup. Cần kiểm thử allow/deny và audit.

**Chỉ kiểm thử tạo backup.** Job thành công không chứng minh dữ liệu có thể giải mã, restore và chạy ứng dụng. Cần restore test đầu cuối.

**Không cập nhật thiết kế sau thay đổi.** Thêm account, region, provider, key hoặc pipeline mới có thể tạo shared fate mới. Cần rà soát sau thay đổi và incident.

## Kết luận

Tách miền lỗi của bản sao lưu với hệ thống được bảo vệ nhằm bảo đảm production không thể dễ dàng phá hủy hoặc làm mất khả năng sử dụng bản backup cần cho phục hồi. Cần xem xét đồng thời account, identity, credential, storage, region, network, control plane, encryption key, catalog, con người và quy trình.

Một thiết kế tốt tách quyền ghi với quyền xóa, bảo vệ retention và key, giữ bản sao ở failure domain phù hợp, đồng thời chuẩn bị recovery identity, network và môi trường sạch. Giá trị của thiết kế chỉ được chứng minh khi tổ chức có thể truy cập, giải mã, restore và xác minh dữ liệu trong kịch bản production hoặc control plane chính không còn tin cậy. Các bằng chứng đó giúp ORR đánh giá đúng RPO/RTO, shared fate còn lại và khả năng bàn giao dịch vụ an toàn.

