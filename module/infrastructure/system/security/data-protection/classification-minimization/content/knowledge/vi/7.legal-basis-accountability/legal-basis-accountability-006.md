# Accountability

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **accountability (trách nhiệm giải trình)** trong quản trị và bảo vệ dữ liệu: tổ chức phải xác định trách nhiệm, thực thi kiểm soát phù hợp và **có bằng chứng chứng minh** việc đó.
- Phân biệt accountability với **responsibility**, **auditability**, **compliance** và **căn cứ xử lý dữ liệu**, tránh hiểu rằng có một chính sách trên giấy đã đủ.
- Xây dựng ma trận vai trò, đầu mối quyết định và bằng chứng cho hoạt động data inventory, data classification, data minimization, masking, chia sẻ, retention, xóa và quản lý log, backup, test.
- Liên kết **mục đích xử lý**, điều kiện/căn cứ pháp lý đã được đánh giá, tài sản dữ liệu, người nhận và kiểm soát thực tế vào một hồ sơ có thể truy vết.
- Thiết kế chu trình kiểm tra, phát hiện sai lệch, khắc phục, phê duyệt ngoại lệ và duy trì trách nhiệm trong toàn bộ vòng đời dữ liệu.
- Phân tích một tình huống triển khai mới để xác định ai phê duyệt, ai thực hiện, lưu bằng chứng gì và khi nào cần đánh giá lại.

## 1. Accountability là gì?

Trong bảo vệ dữ liệu, **accountability** là nguyên tắc và cơ chế bảo đảm một tổ chức **chịu trách nhiệm về những quyết định xử lý dữ liệu và có khả năng chứng minh các biện pháp bảo vệ đã được thực hiện trong thực tế**.

Ví dụ, một công ty có chính sách: “Dữ liệu liên hệ khách hàng chỉ được chia sẻ với đối tác vận chuyển để giao đơn đang xử lý”. Để có trách nhiệm giải trình, công ty không thể chỉ đưa ra câu chính sách đó. Công ty phải chỉ ra được:

1. Ai đã phê duyệt mục đích và phạm vi chia sẻ?
2. Bộ trường nào thực sự được chuyển và tới đối tác nào?
3. Những vai trò hoặc service nào có quyền thực hiện thao tác?
4. Hệ thống đã áp dụng giới hạn trường, quyền và log redaction ra sao?
5. Retention của bản gốc, bản xuất, queue, log và dữ liệu tại bên nhận được quản lý thế nào?
6. Ai kiểm tra, khi nào kiểm tra, kết quả và ngoại lệ còn tồn tại là gì?
7. Nếu phát hiện chia sẻ vượt mục đích, ai quyết định dừng, khắc phục và theo dõi đến khi hoàn tất?

**Trách nhiệm giải trình gồm cả quyết định, thực thi, kiểm chứng và điều chỉnh.** Nó không chỉ là xác định người chịu trách nhiệm khi xảy ra sự cố.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, accountability xuyên suốt các hoạt động kiểm kê, gắn nhãn, xác định mục đích, giảm thu thập, masking, kiểm soát chia sẻ, thời hạn lưu giữ, xóa dữ liệu và quản trị bản sao tại log, backup, test. Những hoạt động này cần owner và bằng chứng riêng nhưng phải liên kết được với nhau.

> Câu hỏi cốt lõi: **“Chúng ta đã quyết định làm gì với dữ liệu, ai chịu trách nhiệm, đã triển khai ra sao và có thể chứng minh điều đó bằng gì?”**

### 1.1. Trách nhiệm giải trình gắn với bối cảnh pháp lý

Nhiều khuôn khổ bảo vệ dữ liệu sử dụng khái niệm accountability để nhấn mạnh trách nhiệm của tổ chức và khả năng chứng minh việc tuân thủ các nguyên tắc áp dụng. Tuy nhiên, **nghĩa vụ, phạm vi, vai trò và bằng chứng bắt buộc** thay đổi theo quốc gia, loại dữ liệu, quan hệ giữa các bên và hoạt động xử lý.

Bài này trình bày mô hình quản trị và kỹ thuật có thể dùng để học và thiết kế. Các tên vai trò như controller, processor, data protection officer hoặc các yêu cầu về căn cứ xử lý, thông báo, lưu hồ sơ, thời hạn phản hồi và báo cáo sự cố phải được bộ phận có trách nhiệm đánh giá **theo văn bản pháp luật và chính sách thực sự áp dụng**; không coi ví dụ minh họa là quy định pháp lý chung cho mọi tổ chức.

## 2. Accountability khác gì những khái niệm gần nó?

| Khái niệm | Câu hỏi | Ví dụ trong hệ thống đặt hàng |
|---|---|---|
| **Responsibility** (trách nhiệm thực hiện) | Ai được giao làm công việc cụ thể? | SRE thiết lập retention của log; backend sửa DTO giao hàng |
| **Accountability** (trách nhiệm giải trình) | Ai chịu trách nhiệm đối với kết quả và ai chứng minh được việc thực thi? | Data owner phê duyệt phạm vi; người chịu trách nhiệm kiểm soát theo dõi kết quả và ngoại lệ |
| **Compliance** (tuân thủ) | Hoạt động có đáp ứng yêu cầu pháp luật, chính sách, hợp đồng áp dụng không? | Rà soát điều kiện chia sẻ và lưu giữ theo các yêu cầu liên quan |
| **Auditability** (khả năng kiểm tra) | Có thể truy vết và kiểm chứng hoạt động bằng bằng chứng không? | Change record, cấu hình access, test log redaction, báo cáo job xóa |
| **Transparency** (minh bạch) | Những người liên quan được thông báo, có thể hiểu điều gì? | Mô tả mục đích sử dụng dữ liệu chính xác và phù hợp |
| **Lawful basis / điều kiện xử lý** | Cơ sở/điều kiện nào cho phép hoạt động xử lý theo khung áp dụng? | Hồ sơ đánh giá điều kiện xử lý của hoạt động giao hàng |
| **Security control** (biện pháp kỹ thuật) | Hệ thống thực thi bảo vệ ra sao? | RBAC, mã hóa, masking, rate limit, log redaction |

Một hệ thống có thể có log truy cập đầy đủ nhưng **không có ai chịu trách nhiệm xem xét quyền truy cập**. Khi đó có khả năng truy vết nhưng thiếu quản trị accountability. Tương tự, một người có chức danh “data owner” không làm phát sinh bằng chứng rằng retention đã được thực thi.

**Accountability không tự thay thế đánh giá pháp lý**. Có owner, tài liệu và audit trail vẫn chưa đủ kết luận một hoạt động xử lý được phép. Ngược lại, xác định được điều kiện pháp lý cũng không tự tạo ra quy tắc kiểm soát và bằng chứng trong hệ thống.

### 2.1. “Có chính sách” và “chứng minh việc thực thi” là hai mức khác nhau

Xét câu chính sách: “Không ghi thông tin cá nhân trực tiếp vào application log”.

| Mức | Ví dụ | Có thể kết luận gì? |
|---|---|---|
| **Intent** | Tài liệu cấm ghi số điện thoại vào log | Tổ chức đã nêu mong muốn và nguyên tắc |
| **Design** | Thiết kế log dùng request ID, mã lỗi và redaction filter | Đã thiết kế biện pháp đáp ứng yêu cầu |
| **Implementation** | Mã nguồn và cấu hình triển khai áp dụng filter | Có cơ chế thực thi dự kiến |
| **Validation** | Kiểm tra đường log bình thường, lỗi và timeout không chứa dữ liệu nhạy cảm | Có bằng chứng cho những trường hợp đã kiểm tra |
| **Operation** | Giám sát cấu hình và kiểm tra lại sau thay đổi | Có khả năng duy trì kiểm soát theo thời gian |
| **Remediation** | Phát hiện một thư viện mới ghi raw body, tạo issue, sửa và xác minh lại | Có quy trình khắc phục sai lệch |

Không nên lấy việc có “quy định cấm log” làm bằng chứng đã ngăn được mọi log rò dữ liệu. Ngược lại, một kiểm thử đạt hôm nay cũng không chứng minh mọi môi trường và mọi tương lai đều an toàn.

## 3. Đối tượng nào phải có trách nhiệm rõ ràng?

Phân công trách nhiệm có thể dựa theo nhóm và quy mô tổ chức. Dù mô hình cụ thể khác nhau, cần phân biệt **người quyết định mục đích/quy tắc**, **người triển khai**, **người giám sát/đánh giá** và **bên nhận dữ liệu**.

| Vai trò vận hành minh họa | Phạm vi trách nhiệm thường gặp | Bằng chứng hoặc quyết định họ phụ trách |
|---|---|---|
| **Business/Data Owner** | Xác nhận lý do thu thập, mục đích, đối tượng nhận và nhu cầu giữ dữ liệu | Purpose statement, phê duyệt phân loại và phạm vi chia sẻ |
| **Technical Custodian / Engineering Owner** | Quản lý hệ thống, schema, API, kho lưu, quyền, job và bản sao | Config, thay đổi code, flow map, kết quả kiểm thử |
| **Security Team** | Đặt tiêu chí bảo vệ, rà soát rủi ro, theo dõi sai lệch và kiểm soát truy cập | Chính sách kỹ thuật, review bảo mật, phát hiện và khắc phục |
| **Privacy / Legal / Compliance** | Đánh giá nghĩa vụ, điều kiện xử lý, thông báo, thỏa thuận và quyền của chủ thể dữ liệu | Hồ sơ đánh giá và quyết định theo quy định áp dụng |
| **SRE / Infrastructure** | Bảo vệ vận hành: log, backup, restore, khóa, retention hạ tầng | Cấu hình backup/log, thử nghiệm restore, retention report |
| **Data Governance / Steward** | Duy trì inventory, chuẩn metadata, taxonomy nhạy cảm, chất lượng hồ sơ | Catalog, phiên bản phân loại, tần suất review, dữ liệu chưa có owner |
| **Product / Process Owner** | Định nghĩa tính năng, yêu cầu nghiệp vụ, thay đổi mục đích và phạm vi | Yêu cầu chức năng, quyết định dùng trường/đối tác |
| **Vendor / Processor / Partner** | Thực hiện nghĩa vụ và kiểm soát thuộc phạm vi đã thống nhất | Thỏa thuận xử lý, xác nhận biện pháp/xóa và đầu mối hỗ trợ |

Các vai trò có tên giống nhau ở những tổ chức khác nhau có thể có **quyền quyết định khác nhau**. Trong luật bảo vệ dữ liệu, khái niệm “controller/processor” thường được xác định theo **vai trò thực tế và khung pháp lý liên quan**, không đơn thuần theo chức danh “Data Owner” hay “Vendor”. Cần đánh giá quan hệ pháp lý riêng khi sử dụng thuật ngữ này.

Không nên giao **toàn bộ trách nhiệm** cho nhóm pháp lý hoặc một cá nhân phụ trách quyền riêng tư. Nhóm kỹ thuật vẫn phải triển khai và chứng minh controls; người phê duyệt mục đích vẫn phải xác nhận dữ liệu cần thiết; người quản lý nhà cung cấp vẫn phải theo dõi trách nhiệm bên nhận.

### 3.1. Một việc phải có người chịu trách nhiệm kết quả

Khi nhiều đội cùng tham gia, chỉ ghi “do Engineering và Security phụ trách” khiến việc xử lý tồn đọng mơ hồ. Nên xác định ít nhất một **đầu mối chịu trách nhiệm kết quả rõ ràng theo từng quyết định hoặc hoạt động**, cùng nhóm triển khai, nhóm tư vấn và các bên cần được thông báo.

Ví dụ, đối với việc giảm trường gửi nhà vận chuyển:

- Data Owner chịu trách nhiệm phê duyệt bộ trường theo mục đích giao hàng.
- Engineering triển khai DTO và mapping request.
- Security xác nhận bảo vệ đường truyền, quyền và log.
- Đơn vị quản lý nhà cung cấp xác minh phạm vi xử lý và nghĩa vụ bên nhận.
- SRE vận hành queue và log theo cấu hình được phê duyệt.

Không có quy tắc “một cá nhân chịu trách nhiệm mọi khía cạnh” cho cả hệ thống; trách nhiệm phải gắn với **quyết định cụ thể và phạm vi kiểm soát thực tế**.

## 4. Phân công bằng ma trận RACI

**RACI** là cách mô tả ai *Responsible* (thực hiện), *Accountable* (chịu trách nhiệm cuối cùng với kết quả của hoạt động), *Consulted* (được tham vấn) và *Informed* (được thông báo). Đây là công cụ quản trị công việc, không phải cách xác định tư cách pháp lý của controller hay processor.

Ví dụ ma trận đơn giản cho hệ thống bán hàng:

| Hoạt động | Data Owner | Engineering | Security | Privacy/Legal | SRE |
|---|---|---|---|---|---|
| Phê duyệt purpose statement | **A** | C | C | C | I |
| Kiểm kê schema, cache, luồng và bản sao | A | **R** | C | I | R |
| Gắn nhãn nhạy cảm theo chính sách | **A** | R | R | C | I |
| Giới hạn field trong API và event | **A** | **R** | C | C | I |
| Thiết lập masking và quyền truy cập | A | **R** | C | C | I |
| Xác định điều kiện pháp lý của một hoạt động | C | I | C | **A/R** | I |
| Cấu hình retention cho log và backup | A | C | C | C | **R** |
| Đánh giá việc chia sẻ đối tác mới | **A** | R | C | R | I |
| Kiểm tra hiệu quả job xóa | **A** | R | C | C | R |

Trong một số hàng, A được gán cho người phê duyệt phạm vi nghiệp vụ, còn trách nhiệm đối với quyết định kỹ thuật hoặc nghĩa vụ pháp lý có thể cần **ma trận riêng** với A tương ứng. Nếu dùng một RACI chính thức, tổ chức thường đặt **một A rõ ràng cho từng đầu việc đã phân rã đủ nhỏ**; ví dụ “quyết định retention” và “vận hành job retention” nên là hai đầu việc khác nhau.

**Cách đọc:** Ma trận trên là mô hình đào tạo. Không tự áp dụng tên bộ phận hoặc quyền phê duyệt khi tổ chức chưa xác định thực tế. RACI giúp giao công việc và nhận diện khoảng trống, nhưng **không tự động chứng minh quyền truy cập, mục đích hoặc việc xử lý là phù hợp pháp luật**.

## 5. Hồ sơ bằng chứng accountability nên có gì?

Có thể kết nối các chứng cứ thành một **chuỗi truy vết** từ yêu cầu đến triển khai và kiểm tra.

```mermaid
flowchart TD
    P[Purpose statement và nhu cầu nghiệp vụ] --> L[Đánh giá điều kiện, chính sách và rủi ro]
    L --> I[Inventory, classification và data map]
    I --> D[Thiết kế kiểm soát và người chịu trách nhiệm]
    D --> C[Code, cấu hình và quyền thực tế]
    C --> T[Test, review và bằng chứng vận hành]
    T --> M[Giám sát, phát hiện sai lệch]
    M --> R[Khắc phục, phê duyệt ngoại lệ và rà soát]
    R --> P
```

Để chứng minh việc xử lý theo mục đích và quản trị vòng đời, có thể lưu:

| Nhóm bằng chứng | Ví dụ kiểm tra thực tế | Điều kiện để hữu ích |
|---|---|---|
| **Quyết định và phê duyệt** | Purpose ID, owner, biên bản/record phê duyệt bộ trường, kết quả đánh giá điều kiện xử lý | Có phiên bản, người phê duyệt, thời điểm và phạm vi |
| **Inventory và classification** | Asset ID, nơi lưu, data categories, nhãn, bản sao và owner | Được đối chiếu với hệ thống thực, không chỉ tự khai |
| **Data map / lineage** | Flow ID, nguồn–đích, trường gửi, biến đổi, người nhận | Gắn với API, queue, export và luồng thủ công quan trọng |
| **Cấu hình bảo vệ** | RBAC/IAM, encryption configuration, log redaction, data masking | Có thể liên kết với phiên bản triển khai và phạm vi áp dụng |
| **Kiểm chứng** | Test contract giới hạn field, kiểm tra quyền, test log, kiểm thử deletion và restore | Có kết quả, thời điểm, môi trường và phạm vi thử |
| **Vận hành vòng đời** | Retention schedule, job outcome, xác nhận dọn cache/export, report backup | Thể hiện trạng thái thực thi, retry và ngoại lệ |
| **Chia sẻ bên thứ ba** | Danh sách bên nhận, hợp đồng/điều kiện xử lý, bằng chứng xác nhận | Người chịu trách nhiệm quản lý đối tác và trạng thái còn hiệu lực |
| **Rà soát và khắc phục** | Change request, issue, phát hiện audit, quyết định xử lý và xác nhận đóng | Có owner, hạn xử lý, tiêu chí nghiệm thu và lịch sử |

### 5.1. Chỉ giữ bằng chứng đủ để chứng minh

Accountability **không có nghĩa lưu càng nhiều dữ liệu càng tốt**. Bản thân hệ thống lưu bằng chứng có thể trở thành nguồn dữ liệu nhạy cảm nếu chứa raw request, email, địa chỉ hoặc thông tin xác thực.

Ví dụ, chứng minh job xóa thành công có thể dùng:

- Mã yêu cầu nội bộ hoặc mã tham chiếu được kiểm soát.
- Asset ID và flow ID đã xử lý.
- Thời điểm, trạng thái, số lượng đối tượng xử lý nếu phù hợp.
- Job version, người/cơ chế thực hiện, kết quả xác minh.
- Mã lỗi và tham chiếu tới ngoại lệ, không chứa dữ liệu khách hàng thô.

Hồ sơ bằng chứng cũng cần **quyền truy cập, retention và bảo vệ tính toàn vẹn**. Tránh ghi token, secret, connection string chứa mật khẩu hoặc bản sao đầy đủ của dữ liệu cá nhân vào ticket/audit evidence.

### 5.2. Một bằng chứng phải có ngữ cảnh

Ảnh chụp màn hình “log redaction bật” không cho biết cấu hình chạy trên môi trường nào, phiên bản nào hoặc có bao phủ error path không. Báo cáo “100% trường đã được phân loại” thiếu ý nghĩa nếu kiểm kê còn bỏ sót một queue hoặc hệ thống đối tác.

Vì vậy, bằng chứng tốt cần mô tả **phạm vi, thời điểm, nguồn, người xác nhận, điều kiện và giới hạn kết luận**. Một test PASS trên staging chưa chứng minh tất cả production pipeline đều đáp ứng; kế hoạch xác minh nên nêu các khác biệt có tác động.

## 6. Liên kết trách nhiệm giải trình với vòng đời dữ liệu

### 6.1. Giai đoạn thu thập: lý do và phạm vi

Trước khi thêm trường `date_of_birth` vào form đặt hàng, nhóm sản phẩm phải nêu mục đích cụ thể, người xác nhận nhu cầu và điều kiện xử lý liên quan. Engineering thiết kế form và API chỉ nhận dữ liệu cần thiết; Security/Privacy rà soát những yêu cầu tương ứng.

**Bằng chứng:** purpose statement phiên bản mới, field-to-purpose mapping, quyết định phê duyệt, API contract, kiểm thử trường không hợp lệ và kiểm thử giới hạn thu thập.

Một trường được đánh dấu “optional” không mặc nhiên đáp ứng data minimization. Nếu không cần cho bất kỳ mục đích đã xác định, vẫn phải hỏi vì sao hệ thống thu thập và lưu giữ trường đó.

### 6.2. Giai đoạn sử dụng: mục đích, quyền và masking

Data Owner xác định nhóm sử dụng hợp lệ; Engineering và Security triển khai quyền theo vai trò, đối tượng dữ liệu và mục đích. Masking có thể hạn chế hiển thị số điện thoại cho nhân viên hỗ trợ nhưng **không thay thế** kiểm tra quyền tại API hay truy vấn dữ liệu.

**Bằng chứng:** chính sách truy cập, cấu hình hoặc code kiểm tra quyền, kết quả kiểm thử cả trường hợp từ chối truy cập, review quyền định kỳ, log truy cập an toàn ở mức cần thiết.

### 6.3. Giai đoạn chia sẻ: người nhận và giới hạn

Khi bổ sung nhà vận chuyển hoặc dịch vụ email, cần chủ thể chịu trách nhiệm đánh giá mục đích, trường cần truyền, điều kiện chia sẻ, nghĩa vụ của bên nhận, quyền và thời hạn. Nhóm kỹ thuật triển khai giới hạn bộ trường, bảo vệ đường truyền, cơ chế retry và log không lộ dữ liệu.

**Bằng chứng:** danh sách bên nhận, data map, hợp đồng hoặc hồ sơ đánh giá phù hợp, mapping DTO, thử nghiệm request, thay đổi cấu hình và đầu mối quản lý bên nhận.

### 6.4. Giai đoạn sao chép: log, cache, backup và test

Cùng một trường nhạy cảm có thể đi vào hệ thống phụ trợ vì mục đích vận hành. Cần chỉ rõ **mục đích riêng**, người quản lý, thời hạn và biện pháp bảo vệ của từng bản sao.

| Nơi xử lý | Trách nhiệm cần xác định | Bằng chứng minh họa |
|---|---|---|
| Log và trace | Ai phê duyệt nội dung log; ai vận hành redaction, retention và quyền xem? | Log schema, cấu hình filter, test log của đường xử lý lỗi |
| Cache | Ai xác định trường cache, TTL và cách invalidation sau thay đổi/xóa? | Config TTL, test cập nhật/xóa, danh sách nơi nhân bản cache |
| Queue/retry/DLQ | Ai chịu trách nhiệm payload, retention, replay và dữ liệu tồn đọng? | Event schema, consumer ACL, cấu hình queue/DLQ, kiểm tra retry |
| Backup/snapshot | Ai duyệt mục tiêu khôi phục, retention, quyền restore và ngoại lệ? | Backup policy, restore test, danh sách snapshot, deletion/expiry report |
| Staging/test | Ai cho phép dùng production data và xác minh biến đổi? | Test-data policy, synthetic data generation, biên bản ngoại lệ và thời hạn |
| Export/BI | Ai quyết định bộ trường, người nhận, hạn tồn tại và quyền tải? | Job config, field mapping, quyền download, expiry report |

Lưu ý: backup là một dạng bản sao phục vụ khôi phục và có thể cần theo RPO/RTO hoặc nghĩa vụ lưu giữ. Accountability ở đây không đồng nghĩa xóa ngay mọi backup, mà là **có chủ sở hữu, lý do giữ, quyền và quy trình hết hạn/khôi phục phù hợp**.

### 6.5. Giai đoạn hết hạn và xóa

Khi mục đích không còn hoặc có yêu cầu xóa hợp lệ, workflow phải tìm và xử lý các bản sao theo inventory, phân loại và nghĩa vụ áp dụng. Một trách nhiệm giải trình có thể kiểm tra cần làm rõ:

1. Ai xác minh điều kiện, phạm vi và ngoại lệ của yêu cầu?
2. Ai tìm dữ liệu ở database, cache, log, export, queue, analytics, test và bên nhận?
3. Hệ thống nào xóa, hết hạn hoặc hạn chế truy cập; hệ thống nào phải chờ lịch lưu giữ?
4. Ai kiểm tra job, retry lỗi và xác nhận kết quả phía đối tác?
5. Nếu dữ liệu được khôi phục từ backup cũ, quy trình nào tái áp dụng các yêu cầu xóa cần thiết?
6. Ai lưu bằng chứng đủ dùng và không chứa dữ liệu nhạy cảm thô?

Không được báo “đã xóa ở mọi nơi” nếu chỉ có bằng chứng xóa hàng chính trong database. Khi chưa thể xóa một bản sao vì nghĩa vụ hoặc giới hạn kỹ thuật, cần ghi rõ ngoại lệ, owner, thời hạn và biện pháp bảo vệ trong lúc chờ.

## 7. Hồ sơ accountability tối thiểu cho một hoạt động xử lý

Không có một biểu mẫu duy nhất phù hợp mọi tổ chức. Một hồ sơ quản trị có thể được lưu trong catalog, hệ thống quản lý yêu cầu hoặc metadata registry, miễn là liên kết được với code, cấu hình và bằng chứng.

### 7.1. Ví dụ YAML minh họa

```yaml
record_id: processing.shipping.delivery
purpose_id: P-DELIVERY
purpose_statement: >-
  Su dung thong tin nguoi nhan va don dang xu ly de dieu phoi giao hang.
business_owner: logistics-operations
technical_owner: order-platform
privacy_review: review-required
review_status: owner-reviewed

assets:
  - orders.shipping_details
  - shipping.dispatch_event
  - shipping.retry_queue
  - partner.shipping_request
data_categories:
  - recipient_contact
  - delivery_address
classification_reference: classification-policy-v1

approved_recipients:
  - contracted-shipping-partner
fields_shared:
  - shipment_id
  - recipient_name
  - recipient_phone
  - delivery_address

legal_basis_review_reference: legal-review-ticket-123
retention_reference: shipping-retention-policy
deletion_workflow_reference: shipping-data-lifecycle
controls:
  - access-control-by-order
  - minimum-field-dto
  - transit-encryption
  - redact-request-body-from-logs

evidence:
  - dto-contract-test-2026-11
  - shipping-access-review-2026-11
  - log-redaction-test-2026-11
open_findings:
  - item: confirm-partner-retention
    owner: vendor-management
    status: pending

last_verified_at: "2026-11-30"
review_triggers:
  - new-data-field
  - new-recipient
  - changed-purpose
  - retention-change
  - new-storage-or-log-copy
```

Các giá trị ở đây đều giả định. `legal_basis_review_reference` là **tham chiếu tới đánh giá cần có**, không phải kết luận rằng hoạt động đã có điều kiện xử lý hợp lệ. `review_status: owner-reviewed` cho thấy đã có owner rà soát, chưa phải chứng nhận tuân thủ. Các chuỗi `evidence` là ví dụ về mã tài liệu/bằng chứng, không phải chứng cứ thực tế.

### 7.2. Yêu cầu về tính nhất quán

Hồ sơ chỉ hữu ích khi những liên kết quan trọng còn đúng:

- `purpose_id` ánh xạ tới một phát biểu mục đích đang có hiệu lực và owner.
- `assets` liệt kê đúng các điểm dữ liệu được dùng, bao gồm bản sao quan trọng.
- `fields_shared` khớp API contract hoặc cấu hình export thực tế.
- Nhãn phân loại phản ánh tập trường và ngữ cảnh kết hợp.
- Quyền truy cập và log redaction đã được kiểm tra trên phiên bản triển khai phù hợp.
- Tham chiếu retention/xóa dẫn tới quy trình có người chịu trách nhiệm.
- Các finding chưa giải quyết có owner, ưu tiên, hạn xử lý và trạng thái.
- Dấu thời gian xác minh đủ gần với thay đổi gần nhất.

**Một register có đầy đủ ô nhưng không liên kết vận hành** chỉ chứng minh đã nhập metadata, chưa chứng minh yêu cầu bảo vệ đang được thực thi.

## 8. Ví dụ xuyên suốt: tích hợp đối tác vận chuyển mới

Một nền tảng bán hàng tích hợp đối tác vận chuyển mới. Ban đầu service xuất toàn bộ object khách hàng, gồm tên, điện thoại, địa chỉ, ngày sinh và tùy chọn tiếp thị. Nhóm phát triển dự định bật log request body để gỡ lỗi và sao chép payload thực vào staging.

### 8.1. Xác định mục đích và ranh giới quyết định

**Purpose statement minh họa:** “Sử dụng tên người nhận, thông tin liên hệ và địa chỉ của những đơn cần giao để tổ chức vận chuyển và cập nhật trạng thái giao hàng.”

Người chịu trách nhiệm nghiệp vụ phải chứng minh vì sao từng trường được chia sẻ. Từ mục đích trên, ngày sinh và tùy chọn tiếp thị không có lý do hiển nhiên để gửi cho đối tác; nhóm triển khai đề xuất loại chúng khỏi DTO. Bên phụ trách pháp lý/chính sách đánh giá các điều kiện chia sẻ và nghĩa vụ liên quan.

### 8.2. Phân công và bằng chứng theo hành động

| Hành động | Người phụ trách/đầu mối chịu trách nhiệm | Bằng chứng có thể kiểm tra |
|---|---|---|
| Phê duyệt purpose và bộ trường | Logistics Data Owner | Decision record, field-to-purpose matrix |
| Xác định điều kiện chia sẻ và nghĩa vụ đối tác | Privacy/Legal và Vendor Management theo phân công | Hồ sơ đánh giá, điều khoản phù hợp và đầu mối liên hệ |
| Cập nhật data map và inventory | Data Governance cùng Engineering | Asset/Flow ID, schema, nơi nhận, retention và version |
| Loại trường không cần khỏi request | Backend Engineering | DTO/schema diff, contract test không còn các trường dư |
| Phân quyền và bảo vệ đường truyền | Security và Engineering | Policy/config, test từ chối truy cập, xác nhận transport |
| Không log payload nhạy cảm | Engineering và SRE | Redaction config, test normal/error/retry path |
| Kiểm soát staging/test | QA và Engineering | Synthetic fixtures hoặc hồ sơ ngoại lệ, kiểm tra quyền |
| Theo dõi retention và yêu cầu xóa | Logistics/Platform/Vendor theo phạm vi | Quy trình hết hạn, xác nhận bên nhận, kết quả kiểm tra |
| Đóng finding và phê duyệt phát hành | Người có quyền phê duyệt trong quy trình thay đổi | Review record, issue resolution, release evidence |

**Kết quả mong đợi:** API tích hợp chỉ gửi những trường phục vụ giao hàng, các nơi phát sinh bản sao được ghi nhận, trách nhiệm đối tác được xác định và có bằng chứng vận hành. Mục đích nghiệp vụ không cho phép bỏ qua đánh giá về điều kiện xử lý hoặc phê duyệt theo chính sách.

### 8.3. Trạng thái quyết định phải được nói rõ

Giả sử contract test PASS và log redaction PASS, nhưng thời gian lưu của đối tác vẫn chưa được xác nhận. Khi đó hồ sơ có thể ghi:

- Hai kiểm soát kỹ thuật đã được xác minh trong phạm vi thử nghiệm.
- Mục retention đối tác đang `pending`, có người phụ trách và hạn giải quyết.
- Quyết định phát hành hoặc chia sẻ phụ thuộc vào quy trình phê duyệt rủi ro và nghĩa vụ áp dụng.
- Không được tuyên bố “mọi điều kiện bảo vệ đã hoàn tất” dựa trên hai bài test đã đạt.

Accountability bao gồm **thể hiện trung thực những gì chưa biết hoặc chưa xong**.

## 9. Thực thi trong vòng đời phát triển phần mềm

Nên đưa trách nhiệm giải trình vào luồng công việc có sẵn để các thay đổi kỹ thuật không làm sai lệch hồ sơ quản trị.

### 9.1. Ở giai đoạn thiết kế

Khi xuất hiện một yêu cầu mới về thu thập hoặc sử dụng dữ liệu:

- Xác định purpose statement, owner, nhóm dữ liệu và điều kiện xử lý cần đánh giá.
- Lập hoặc cập nhật inventory, data map, nguồn và nơi nhận.
- Đánh giá nhu cầu từng trường, nhãn nhạy cảm và các bản sao phụ.
- Đưa yêu cầu về quyền, masking, retention, xóa và log vào tiêu chí chấp nhận.
- Ghi các quyết định và ngoại lệ bằng ID ổn định để truy vết.

### 9.2. Trong code review và triển khai

Những thay đổi cần kích hoạt review gồm: thêm trường chứa dữ liệu cá nhân, mở endpoint/export mới, thêm consumer event, mở quyền đọc, bật log payload, tích hợp vendor, tăng retention hoặc sao chép production sang test.

Checklist code review có thể yêu cầu link tới `purpose_id` và `asset_id` khi thay đổi dữ liệu nhạy cảm. Tuy nhiên, việc thêm link vào pull request **không tự thực thi** yêu cầu. Người review cần kiểm tra payload thực tế, quyền và luồng phát sinh.

### 9.3. Trong vận hành

- Theo dõi owner của các asset mới hoặc chưa phân loại.
- Giám sát sự thay đổi bất thường của payload, export, IAM và cấu hình log.
- Kiểm tra kết quả job retention/xóa và số ngoại lệ chưa xử lý.
- Rà soát vendor, thông tin chia sẻ và phiên bản điều kiện xử lý khi có thay đổi.
- Ghi nhận sự cố, điều tra nguyên nhân và xác nhận khắc phục dựa trên bằng chứng.

Có thể dùng tự động hóa hỗ trợ: so sánh schema với inventory, phát hiện trường mới trong log, chạy contract test, kiểm tra TTL hoặc phát hiện tài sản không có owner. Công cụ là nguồn **tín hiệu và bằng chứng có giới hạn**, vẫn cần người có trách nhiệm xử lý kết quả.

## 10. Quản lý sai lệch, ngoại lệ và sự cố

Một chương trình accountability thực tế sẽ phát hiện những trường hợp không đáp ứng yêu cầu. Điều quan trọng là **có cơ chế phản hồi rõ ràng**, thay vì dùng tình trạng “chưa có finding” để khẳng định hoàn hảo.

### 10.1. Workflow xử lý một finding

```mermaid
flowchart TD
    D[Phát hiện sai lệch] --> C[Phân loại tác động và phạm vi]
    C --> O[Giao owner và thời hạn]
    O --> R{Có thể khắc phục ngay?}
    R -->|Có| F[Thực hiện sửa]
    R -->|Chưa| E[Đánh giá ngoại lệ và kiểm soát tạm thời]
    E --> F
    F --> T[Kiểm chứng trong phạm vi phù hợp]
    T --> V{Đã đạt tiêu chí?}
    V -->|Không| O
    V -->|Có| H[Đóng finding và lưu bằng chứng tối thiểu]
    H --> A[Rà soát nguyên nhân và cập nhật chính sách]
```

Ví dụ một collector log mới ghi số điện thoại khách hàng. Nhóm phụ trách cần xác định nơi đã nhận log, ai có quyền đọc, bản sao nào được giữ và thời gian tồn tại; triển khai redaction tại nguồn; xử lý dữ liệu đã ghi theo chính sách áp dụng; kiểm tra lại trên luồng bình thường/lỗi và cập nhật inventory.

### 10.2. Ngoại lệ phải có giới hạn

Một ngoại lệ kỹ thuật có thể cần thời gian, ví dụ backup bất biến chưa thể xóa riêng một bản ghi ngay. Hồ sơ ngoại lệ nên ghi:

- Chính sách hoặc kiểm soát nào đang chưa đáp ứng đầy đủ.
- Lý do và phạm vi tài sản/dữ liệu bị ảnh hưởng.
- Tác động và các điều kiện xử lý/pháp lý có liên quan.
- Người có thẩm quyền quyết định; thời hạn hiệu lực.
- Biện pháp giảm rủi ro tạm thời, owner và kế hoạch kết thúc.
- Cơ chế giám sát và điều kiện thu hồi ngoại lệ.

**Không dùng ngoại lệ như cách mặc định cho phép một hoạt động bị pháp luật cấm.** Nếu có vấn đề về tính hợp lệ của xử lý dữ liệu, cần chuyển tới người có thẩm quyền và đánh giá theo quy định áp dụng trước khi tiếp tục.

### 10.3. Khi xảy ra sự cố

Quy trình xử lý sự cố cần gắn bảo mật và quyền riêng tư: nhận diện phạm vi dữ liệu, kho và bên nhận, bảo toàn bằng chứng cần thiết, hạn chế lan rộng, đánh giá nghĩa vụ thông báo/báo cáo theo pháp luật, khắc phục và phòng ngừa tái diễn.

Không nên chờ có sự cố rồi mới xác định owner, bản sao và người nhận. Inventory, data map và hồ sơ accountability được duy trì giúp thu hẹp phạm vi điều tra và giảm thời gian phối hợp.

## 11. Đo lường hiệu quả accountability

Không thể đánh giá bằng số trang chính sách đã xuất bản. Nên dùng chỉ số phản ánh **khả năng giao trách nhiệm và kiểm chứng thực thi**.

| Chỉ số minh họa | Cách đo/ý nghĩa | Giới hạn khi diễn giải |
|---|---|---|
| **Asset ownership coverage** | Tỷ lệ tài sản trong phạm vi có owner được xác nhận | Một tên owner không chứng minh họ hiểu và chấp nhận trách nhiệm |
| **Purpose traceability** | Tỷ lệ hoạt động/luồng quan trọng liên kết tới purpose statement | Mục đích được ghi nhưng vẫn có thể quá rộng hoặc chưa được phê duyệt |
| **Classification coverage** | Tỷ lệ tài sản nhạy cảm có nhãn và người đánh giá | Cần kiểm tra chất lượng phát hiện và nhãn sau thay đổi |
| **Control verification coverage** | Tỷ lệ kiểm soát ưu tiên có bằng chứng kiểm tra còn hiệu lực | PASS ở staging chưa bao phủ toàn bộ production |
| **Retention/deletion evidence** | Tỷ lệ tài sản có cơ chế hết hạn/xóa và kết quả kiểm chứng | Không suy ra đã xóa hết backup hoặc dữ liệu của bên nhận |
| **Access review completion** | Số/ tỷ lệ quyền nhạy cảm được rà soát trong kỳ | Hoàn tất review chưa chắc quyền thực tế đã được sửa |
| **Open findings by age/severity** | Tồn đọng sai lệch và thời gian xử lý | Không nên giảm số finding bằng cách giảm hoạt động phát hiện |
| **Copy and third-party coverage** | Tỷ lệ bản sao và bên nhận được đưa vào inventory, có owner | Cần đối chiếu với luồng thực tế, không chỉ danh mục tự khai |
| **Change review compliance** | Tỷ lệ thay đổi nhạy cảm được đánh giá về purpose và data map | Đánh giá hình thức chưa phản ánh chất lượng quyết định |

Chọn chu kỳ kiểm tra theo độ nhạy dữ liệu, rủi ro, tần suất thay đổi và chính sách. Không có ngưỡng phần trăm phổ quát cho mọi tổ chức. Bảng điều khiển tốt cần cho thấy **tồn đọng, ngoại lệ, trạng thái kiểm chứng và giới hạn phạm vi** để người có trách nhiệm ra quyết định.

## 12. Các sai lầm thường gặp

| Cách hiểu hoặc triển khai sai | Hậu quả | Cách cải thiện |
|---|---|---|
| “Có chính sách là đã có accountability.” | Không chứng minh hệ thống đang thực thi chính sách | Gắn quyết định với code, cấu hình, test, vận hành và review |
| “Đã có log nghĩa là đã giải trình.” | Không biết ai xem log, ai quyết định và xử lý sai lệch | Xác định owner, quy trình review, scope và kết quả |
| “Security/Legal chịu trách nhiệm toàn bộ dữ liệu.” | Product/Engineering/Vendor thiếu trách nhiệm ở các bước riêng | Lập ma trận quyết định và vai trò theo hoạt động |
| “Có sự đồng ý hoặc căn cứ xử lý là đủ.” | Có thể vẫn thu thập quá mức, chia sẻ rộng hoặc giữ quá lâu | Đánh giá mục đích, minimization và biện pháp vòng đời riêng |
| “Mọi dữ liệu đã nằm trong inventory.” | Bỏ sót log, export, queue, backup, test và đối tác | Discovery định kỳ, đối chiếu pipeline, owner review |
| “Trường đã masking thì không còn dữ liệu nhạy cảm.” | Bản gốc ở API, DB, log hoặc bản sao vẫn có thể lộ | Kiểm soát nơi lưu, quyền, log redaction và mục đích sử dụng |
| “Đã xóa ở database nên đóng yêu cầu.” | Các downstream copy còn tồn tại | Dùng deletion map, bằng chứng theo từng nơi và ghi ngoại lệ |
| “Cứ lưu toàn bộ log và request làm bằng chứng.” | Tạo thêm kho nhạy cảm và tăng rủi ro lộ dữ liệu | Lưu metadata tối thiểu, phân quyền, retention và tính toàn vẹn |
| “Tất cả vai trò trong RACI giống vai trò controller/processor.” | Lẫn lộn phân công nội bộ với nghĩa vụ pháp lý | Xác định tư cách pháp lý theo hoạt động và luật áp dụng |
| “Một kiểm thử PASS là đủ cho mọi môi trường.” | Bỏ qua cấu hình production, đường lỗi và thay đổi sau release | Ghi scope, phiên bản, môi trường, lập lịch kiểm tra lại |
| “Đã đánh dấu ngoại lệ nên có thể tiếp tục vô hạn.” | Sai lệch tồn đọng, không rõ chủ thể quyết định | Thời hạn, điều kiện, người phê duyệt và phương án khắc phục |

## 13. Bài thực hành: xây dựng hồ sơ accountability cho tính năng gửi biên nhận

**Tình huống:** Ứng dụng bán hàng tạo PDF biên nhận chứa tên khách, mã đơn, danh sách hàng, tổng tiền và địa chỉ nhận. PDF được giữ trong object storage để tải lại; Receipt Service gửi file tới một email provider. Hệ thống ghi log gửi, lưu backup và dùng dữ liệu gần production ở staging. Nhóm hỗ trợ đề nghị bổ sung quyền tải tất cả PDF để tra cứu nhanh.

### 13.1. Yêu cầu

1. Viết một **purpose statement** cụ thể cho việc gửi và hỗ trợ tải biên nhận.
2. Lập danh sách tối thiểu bảy tài sản hoặc nơi nhận: Order DB, Receipt Service, PDF object storage, email provider, log, backup, staging và đường tải của hỗ trợ nếu áp dụng.
3. Với mỗi nơi, xác định owner nghiệp vụ, người phụ trách kỹ thuật, nhóm dữ liệu, quyền và retention/cơ chế xóa cần xác minh.
4. Dùng RACI hoặc bảng tương đương phân công quyết định bộ trường trong PDF, quyền truy cập của hỗ trợ, điều kiện chia sẻ, bảo vệ log, cấu hình retention và bằng chứng xóa.
5. Chỉ ra ba bằng chứng cụ thể cần kiểm tra để chứng minh **thực thi**: ví dụ test truy cập trái quyền, kiểm tra log không có raw PDF, kết quả job hết hạn ở storage.
6. Đánh giá đề nghị “hỗ trợ được tải toàn bộ PDF”: tại sao phát biểu mục đích không tự cấp quyền, và có thể thu hẹp theo đơn/yêu cầu thế nào?
7. Ghi các thông tin **chưa thể khẳng định** nếu chưa có đánh giá: thời hạn bên email provider, xử lý bản backup, điều kiện pháp lý và trách nhiệm khi có yêu cầu xóa.

### 13.2. Lời giải tham khảo

**Purpose statement mẫu:** “Sử dụng dữ liệu giao dịch và địa chỉ email cần thiết để tạo, gửi và cho phép người mua truy xuất biên nhận tương ứng với đơn đã hoàn tất, trong phạm vi và thời hạn được phê duyệt.”

| Vị trí hoặc quyết định | Đầu mối chịu trách nhiệm | Bằng chứng và giới hạn |
|---|---|---|
| Trường trong PDF | Product/Data Owner và Receipt Engineering | Danh sách field đã phê duyệt; test PDF không chứa field không phục vụ biên nhận |
| Tải PDF từ storage | Platform và Security, theo quyết định nghiệp vụ | Kiểm tra chỉ chủ đơn hoặc vai trò được phép mới truy cập; link có giới hạn phù hợp |
| Gửi qua email provider | Owner và bộ phận quản lý đối tác | Mapping dữ liệu, điều kiện chia sẻ, người nhận, retention phía provider cần xác minh |
| Log gửi biên nhận | Engineering và SRE | Test log normal/error/retry không chứa raw PDF, token hay nội dung liên hệ dư |
| Backup PDF | Infrastructure/SRE và owner retention | Mục tiêu khôi phục, quyền restore, retention và cách xử lý PDF hết hạn sau khôi phục |
| Staging/test | QA và Engineering | Dữ liệu tổng hợp hoặc bản biến đổi được kiểm chứng, quyền và thời gian tồn tại |
| Hỗ trợ khách hàng | Support Owner và Security | Quyền theo đơn/yêu cầu cụ thể; truy cập được kiểm tra và audit với metadata tối thiểu |
| Hồ sơ pháp lý/chính sách | Privacy/Legal theo phân công | Kết quả đánh giá điều kiện xử lý, nghĩa vụ thông báo, ngoại lệ và quyết định phù hợp |

Một kết quả bài tập tốt ghi rõ **ai quyết định, ai làm, kiểm tra bằng gì, phạm vi bằng chứng ra sao và việc gì chưa hoàn tất**. Không tự đặt thời hạn hoặc giả định nghĩa vụ xóa cho mọi bên chỉ dựa vào ví dụ.

### 13.3. Tình huống mở rộng: phát hiện vấn đề

Giả sử log sau một bản release mới chứa URL tải PDF có token. Người học phải:

1. Khoanh vùng các hệ thống đã nhận log và phân loại mức độ ảnh hưởng.
2. Giao owner xử lý việc ngăn ghi token, đánh giá các bản log hiện có và khôi phục quyền truy cập đúng phạm vi.
3. Kiểm tra điều kiện xử lý sự cố, nghĩa vụ thông báo/báo cáo theo quy trình thích hợp.
4. Chạy test ngăn lỗi lặp lại trên các code path bình thường và lỗi.
5. Lưu bằng chứng tối thiểu, cập nhật inventory và đóng finding sau khi xác minh.

## 14. Checklist áp dụng accountability

- [ ] Mỗi hoạt động xử lý có mục đích, owner và trạng thái phê duyệt rõ ràng.
- [ ] Các điều kiện pháp lý, chính sách và nghĩa vụ áp dụng được đánh giá bởi người có trách nhiệm.
- [ ] Dữ liệu, trường, luồng, bản sao và bên nhận được ghi trong inventory/data map.
- [ ] Có nhãn nhạy cảm, yêu cầu bảo vệ và người phê duyệt cho từng phạm vi quan trọng.
- [ ] Có phân công ai quyết định, ai triển khai, ai kiểm tra và ai được thông báo.
- [ ] Việc giảm thu thập, chia sẻ và lưu giữ gắn với mục đích cụ thể.
- [ ] Quyền, masking, mã hóa, redaction và cấu hình log được kiểm tra thực tế.
- [ ] Cache, queue, export, backup, test và đối tác có owner và quy tắc vòng đời.
- [ ] Có bằng chứng retention, xóa, ngoại lệ và xử lý khi khôi phục backup.
- [ ] Mọi finding có chủ sở hữu, mức ưu tiên, hạn xử lý và bằng chứng đóng.
- [ ] Quy trình thay đổi kích hoạt review khi thêm field, người nhận, mục đích hoặc bản sao.
- [ ] Bằng chứng giải trình chỉ chứa thông tin cần thiết, có quyền và thời hạn lưu riêng.

**Ghi nhớ:** Accountability biến các mục tiêu về bảo vệ dữ liệu thành **trách nhiệm có người sở hữu, quyết định có căn cứ, kiểm soát được triển khai và bằng chứng có thể kiểm tra**. Khi gắn những yếu tố này với mục đích xử lý, phân loại, tối thiểu hóa và toàn bộ bản sao dữ liệu, tổ chức có cơ sở thực chất để phát hiện sai lệch, khắc phục và chứng minh phạm vi tuân thủ đã được kiểm tra.
