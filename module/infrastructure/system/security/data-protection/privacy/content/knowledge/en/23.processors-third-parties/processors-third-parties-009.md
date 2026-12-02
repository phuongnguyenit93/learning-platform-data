# Kết thúc hợp tác và hoàn trả dữ liệu

Một nền tảng học tập thuê nhà cung cấp SaaS để gửi email và chăm sóc học viên. Sau hai năm, tổ chức chuyển sang nhà cung cấp mới. Hợp đồng cũ đã hết hiệu lực; tài khoản quản trị bị đóng; nhà cung cấp gửi email “Đã hoàn tất hủy dịch vụ”. Nhưng dữ liệu học viên vẫn có thể nằm trong hệ thống CRM, bản sao lưu, tệp export, log, bộ nhớ đệm, hàng đợi, subprocessor và dữ liệu huấn luyện hoặc sản phẩm phân tích nếu trước đó từng được sử dụng ngoài phạm vi. Nếu tài khoản đã đóng trước khi tải lại dữ liệu, tổ chức còn có thể **mất khả năng thực hiện quyền của chủ thể hoặc phục hồi thông tin học tập hợp lệ**.

**Kết thúc hợp tác và hoàn trả dữ liệu** (*vendor/processor offboarding, data return and deletion*) là quy trình có kiểm soát để chấm dứt quyền xử lý, chuyển lại dữ liệu được phép cho bên có thẩm quyền, ngăn sử dụng tiếp ngoài phạm vi, xử lý bản sao còn tồn tại và có bằng chứng đối soát. Đó không phải một thao tác “Cancel Subscription”, không phải một lệnh `DELETE` duy nhất và cũng không phải giấy phép giữ bản sao vô thời hạn chỉ vì cần phòng trường hợp sau này.

Bài thuộc chương **Bên xử lý và bên thứ ba** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Toàn bộ quá trình phải gắn với quyền riêng tư trong vòng đời dữ liệu cá nhân: xác định mục đích và vai trò, giảm thu thập, thông báo minh bạch, Privacy by Design, giới hạn sử dụng/chia sẻ, quyền của chủ thể, lưu giữ và xóa, cũng như đánh giá tác động khi có thay đổi lớn.

> **Nguyên tắc:** **Hết hợp đồng ≠ hết dữ liệu; hoàn trả ≠ đã xóa mọi bản sao; xác nhận nhận yêu cầu ≠ đã thực hiện xong.** Phải biết **dữ liệu nào, của ai, do ai quyết định, nằm ở đâu, được trả về đâu, còn được giữ vì lý do gì, khi nào ngừng sử dụng, ai xác nhận và bằng chứng nào đủ để đóng việc**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt việc chấm dứt dịch vụ, ngừng xử lý, hoàn trả dữ liệu, xóa/hủy, hạn chế xử lý và giữ lại theo nghĩa vụ hợp lệ.
2. Xác định vai trò thực của **bên kiểm soát dữ liệu, bên kiểm soát và xử lý, bên xử lý, bên kiểm soát độc lập và subprocessor**; biết khi nào chỉ dẫn hoàn trả/xóa áp dụng.
3. Giải thích trách nhiệm cơ bản của các bên theo **Luật Bảo vệ dữ liệu cá nhân Việt Nam** và các yêu cầu hợp đồng xử lý theo **GDPR Điều 28(3)(g)** khi có phạm vi áp dụng.
4. Lập **exit plan** và data inventory xuyên database, SaaS, object store, log, queue, cache, export, analytics, AI, subprocessor và backup.
5. Quyết định theo từng tập dữ liệu: **trả lại, xóa, trả rồi xóa bản sao, giữ hạn chế vì nghĩa vụ, hoặc xử lý dạng tổng hợp/khử nhận dạng theo điều kiện**.
6. Thiết kế hợp đồng và điều khoản chấm dứt có lựa chọn của bên kiểm soát, định dạng, SLA, quyền truy cập giai đoạn chuyển tiếp, phương pháp xóa, xác nhận và quyền kiểm tra.
7. Thực hiện export/migration an toàn, bảo đảm tính đầy đủ, toàn vẹn, độ chính xác, provenance và khả năng nhập vào nhà cung cấp mới.
8. Ngắt quyền IAM/API, token, webhook, service account, network route, subprocessor và dòng dữ liệu chưa được phép tiếp diễn.
9. Xử lý quyền chủ thể, thay đổi/rút đồng ý, yêu cầu sửa/xóa và sự cố chưa hoàn tất trong giai đoạn chuyển tiếp.
10. Kiểm thử, thu thập bằng chứng độc lập, theo dõi ngoại lệ retention và báo cáo tình trạng **partial/verified/blocked** thay vì khẳng định đã xóa xong khi chưa kiểm chứng.

## 2. Các khái niệm không được đánh đồng

| Khái niệm | Điều xảy ra thực tế | Điều **không** tự xảy ra |
| --- | --- | --- |
| Chấm dứt hợp đồng | Quan hệ cung cấp dịch vụ thay đổi/kết thúc theo thỏa thuận | Dữ liệu không tự biến mất |
| Đóng tài khoản SaaS | Người dùng không còn đăng nhập được | Backup/log/subprocessor không tự bị xóa |
| Ngừng gửi dữ liệu mới | Connector bị tắt hoặc endpoint chặn | Dữ liệu cũ ở đích chưa bị xử lý |
| Hoàn trả dữ liệu | Bên có thẩm quyền nhận bản dữ liệu đúng phạm vi | Bản sao phía nhà cung cấp chưa chắc đã xóa |
| Xóa/hủy | Xử lý bản ghi/bản sao theo phương pháp được đánh giá | Không tự có nghĩa đã tác động mọi nơi |
| Hạn chế xử lý | Dữ liệu có thể vẫn còn nhưng không dùng cho mục đích bị hạn chế | Không đồng nghĩa xóa toàn bộ |
| Giữ vì nghĩa vụ pháp luật | Giữ phần cần thiết theo căn cứ thực sự áp dụng | Không được dùng tiếp mọi mục đích khác |
| Khử nhận dạng | Áp kỹ thuật giảm/loại khả năng nhận diện theo điều kiện | Đổi tên hoặc hash ID chưa chắc ẩn danh |
| Hoàn tất yêu cầu | Có kết quả kiểm chứng trên các đích thuộc scope | Không thể suy chỉ từ HTTP 200 |
| Chứng nhận xóa | Bên thực hiện cung cấp lời xác nhận/căn cứ kỹ thuật | Không chứng minh tuyệt đối nếu scope không rõ |

### 2.1. Hai câu hỏi mở đầu

**Ai có thẩm quyền quyết định số phận dữ liệu?** Quyền lựa chọn không thể suy từ việc ai đang giữ server hoặc ai trả tiền. Vai trò và điều kiện pháp lý quyết định ai được hướng dẫn, ai phải thực hiện và dữ liệu nào thuộc phạm vi.

**Dữ liệu đang tồn tại ở đâu?** Một bảng `contacts` không đại diện cho toàn bộ bản sao đã xuất. Nếu chưa có data map, không nên ra tuyên bố “đã xóa hết” hoặc ký xác nhận hoàn tất.

## 3. Trước hết phân định đúng vai trò các bên

| Quan hệ | Ví dụ học tập | Khi kết thúc cần xét |
| --- | --- | --- |
| **Bên kiểm soát → bên xử lý** | Trường thuê nền tảng xử lý tài khoản theo chỉ dẫn | Yêu cầu/điều kiện hợp đồng để trả/xóa, kiểm tra các bản sao |
| **Bên kiểm soát và xử lý** | Nền tảng tự quyết định mục đích và trực tiếp vận hành | Tự chịu trách nhiệm với từng hoạt động và dữ liệu liên quan |
| **Controller độc lập ↔ controller độc lập** | Trường và đơn vị chứng chỉ dùng kết quả cho các mục đích riêng | Không áp máy móc điều khoản processor; xét nghĩa vụ riêng và thỏa thuận |
| **Joint controllers (khi có)** | Hai đơn vị cùng quyết định mục đích/phương tiện thiết yếu | Phân chia trách nhiệm, quyền chủ thể và dữ liệu sau chấm dứt |
| **Processor → subprocessor** | Nền tảng thuê email API và cloud storage | Nghĩa vụ/biện pháp truyền xuống chuỗi, chứng cứ hoàn thành |
| **Nhân viên/contractor** | Nhân sự thuê ngoài truy cập ticket | Thu hồi quyền, bản sao trên thiết bị và bảo mật sau hợp tác |
| **Bên bán dữ liệu/đối tác chia sẻ** | Đối tác chuyển hồ sơ để xử lý độc lập | Chứng minh quyền tiếp tục giữ/sử dụng, kênh điều phối theo luật |

**Tên trong hợp đồng không quyết định tất cả.** Một vendor ghi mình là “processor” nhưng tự dùng thông tin học viên để huấn luyện sản phẩm theo mục đích riêng có thể phát sinh vai trò và trách nhiệm khác đối với hoạt động đó. Cần phân loại theo **hoạt động cụ thể**, không một nhãn chung cho toàn bộ vendor.

### 3.1. Ai được đưa ra chỉ dẫn hoàn trả/xóa?

Đối với processor xử lý thay controller theo GDPR, **Điều 28(3)(g)** đặt yêu cầu hợp đồng về việc processor, **theo lựa chọn của controller**, xóa hoặc hoàn trả dữ liệu cá nhân sau khi chấm dứt cung cấp dịch vụ xử lý và xóa các bản sao hiện có, trừ khi pháp luật Liên minh hoặc quốc gia thành viên yêu cầu lưu giữ. Quy định này **không phải quyền tự động ra lệnh xóa dữ liệu của một controller độc lập**.

Đối với Việt Nam, cần xác định thỏa thuận xử lý, mục đích, nghĩa vụ của bên kiểm soát và bên xử lý cùng các quy định hiện hành liên quan đến xóa, hủy, lưu trữ. **Không nên suy rằng điều khoản GDPR áp dụng nguyên xi cho mọi hợp đồng tại Việt Nam**.

## 4. Căn cứ pháp lý Việt Nam và GDPR cần đối chiếu

### 4.1. Luật Bảo vệ dữ liệu cá nhân Việt Nam

**Luật số 91/2025/QH15** có hiệu lực từ **01/01/2026**. Những điểm nên tra cứu cho một kế hoạch offboarding:

- **Điều 4:** quyền của chủ thể dữ liệu cá nhân và các giới hạn/điều kiện liên quan; kết thúc vendor không chấm dứt quyền của chủ thể.
- **Điều 14:** quy định về **xóa, hủy, khử nhận dạng dữ liệu cá nhân**, gồm những trường hợp như hoàn thành mục đích xử lý, hết thời hạn lưu trữ, theo yêu cầu/quyết định/thỏa thuận khi đáp ứng điều kiện pháp luật. Cần đọc đầy đủ các khoản và ngoại lệ trước khi áp dụng từng trường hợp.
- **Điều 15:** các quy định về cung cấp dữ liệu cá nhân; việc chuyển giao trong migration vẫn là hoạt động cần xem điều kiện, mục đích và bên nhận.
- **Điều 19:** những trường hợp xử lý không cần sự đồng ý theo điều kiện; không được tự suy “hết hợp đồng thì được giữ dữ liệu để nghiên cứu” thuộc ngoại lệ.
- **Điều 37:** trách nhiệm của bên kiểm soát, bên xử lý và bên kiểm soát–xử lý; trong đó nhấn mạnh thỏa thuận về xử lý, tuân thủ hợp đồng, biện pháp bảo vệ, phối hợp và bảo đảm quyền chủ thể.

**Nghị định 356/2025/NĐ-CP** hướng dẫn thi hành Luật. Khi triển khai phải đối chiếu điều khoản hiện hành liên quan mục đích, hồ sơ đánh giá tác động, vai trò xử lý, quyền của chủ thể, dữ liệu nhạy cảm, chuyển dữ liệu và biện pháp bảo vệ nếu tình huống thuộc phạm vi áp dụng.

**Điểm học thuật quan trọng:** một số quy định chuyên ngành có thể yêu cầu giữ chứng từ, tài liệu kế toán, giao dịch, chứng nhận hoặc dữ liệu cần thiết cho nghĩa vụ khác. Phải chứng minh **căn cứ và phạm vi giữ từng loại**, không tự mặc định mọi log/vendor backup cần giữ vô thời hạn.

### 4.2. GDPR khi thực sự áp dụng

- **Điều 5:** mục đích, tối thiểu hóa, giới hạn lưu giữ, bảo mật và trách nhiệm giải trình.
- **Điều 6/9:** cơ sở/điều kiện xử lý liên quan nếu hoạt động tiếp diễn hoặc thay đổi.
- **Điều 12–22:** quyền của chủ thể, cần tiếp tục điều phối trong thời gian chuyển tiếp.
- **Điều 17:** quyền xóa theo các điều kiện và ngoại lệ cụ thể; không đồng nhất với xóa dữ liệu do chấm dứt hợp đồng xử lý.
- **Điều 28(3)(a), (e), (g), (h)**: chỉ dẫn có ghi nhận, hỗ trợ quyền, hoàn trả/xóa và cung cấp thông tin để chứng minh tuân thủ, audit.
- **Điều 28(4)**: xử lý qua subprocessor và chuyển nghĩa vụ hợp đồng phù hợp.
- **Điều 32**: an toàn xử lý theo rủi ro, gồm quá trình hoàn trả, xóa và giữ lại có giới hạn.
- **Chương V**: nếu migration/chuyển dữ liệu tới nước thứ ba thuộc phạm vi quy định, cần đánh giá điều kiện chuyển tương ứng.

**Phân biệt hai căn cứ xóa:** xóa dữ liệu ở cuối hợp đồng processor theo Điều 28(3)(g) và đáp ứng yêu cầu xóa từ chủ thể theo Điều 17 là những nghĩa vụ có thể giao nhau nhưng **không thay thế nhau**.

### 4.3. Hướng dẫn cơ quan bảo vệ dữ liệu

**EDPB Guidelines 07/2020 on the concepts of controller and processor** giải thích rằng controller nên xác định lựa chọn trả lại hay xóa trong hợp đồng hoặc chỉ dẫn có ghi nhận; điều khoản nên cho phép thay đổi lựa chọn trước thời điểm kết thúc theo quy trình; nếu xóa, phải thực hiện an toàn và xác nhận trong khoảng thời gian/phương thức đã thỏa thuận. Bản sao còn tồn tại cần được xem xét theo quy định và ngoại lệ lưu giữ bắt buộc. Đó là cơ sở tốt để thiết kế **exit clause có thể kiểm chứng**, không chỉ một dòng “vendor shall delete data on termination”.

## 5. Những nguyên nhân kích hoạt offboarding

Không chỉ hợp đồng hết hạn mới cần kết thúc xử lý. Một số trigger:

1. Hợp đồng hết kỳ hoặc không gia hạn.
2. Một bên chấm dứt trước hạn theo điều khoản.
3. Thay đổi hoặc đóng một mục đích xử lý.
4. Hủy một tính năng, chuyển khỏi vendor do chi phí/chất lượng.
5. Phát hiện vendor không đáp ứng an ninh hoặc quyền riêng tư.
6. Vendor ngừng kinh doanh, sáp nhập hoặc thay chủ sở hữu.
7. Đổi provider cloud, AI API, email, CRM, LMS hoặc nhà khảo thí.
8. Người dùng rút một lựa chọn, hết mục đích của một dataset cụ thể.
9. Chủ thể hoặc cơ quan có thẩm quyền đưa ra yêu cầu/quyết định liên quan.
10. Một subprocessor bị thay thế dù processor chính vẫn hoạt động.
11. Một tenant/trường kết thúc sử dụng trong khi tenant khác tiếp tục.
12. Một hợp đồng vẫn tồn tại nhưng một hạng mục xử lý cần dừng riêng.
13. Có sự cố khiến buộc phải ngừng dùng connector hoặc thu hồi quyền.
14. Một đội ngừng dự án thử nghiệm AI nhưng model/vendor giữ dữ liệu đã gửi.

**Một trigger có thể chỉ ảnh hưởng một purpose/tenant/dataset**, không phải toàn bộ khách hàng hoặc cơ sở dữ liệu. Không xóa nhầm dữ liệu thuộc tổ chức khác khi chỉ một trường ngừng hợp tác.

## 6. Toàn bộ vòng đời: bắt đầu thiết kế exit từ ngày ký hợp đồng

```mermaid
flowchart LR
    A["Đánh giá vendor và mục đích"] --> B["Hợp đồng/DPA + exit clause"]
    B --> C["Go-live và cập nhật inventory"]
    C --> D["Vận hành + quyền chủ thể"]
    D --> E["Thông báo kết thúc/đổi mục đích"]
    E --> F["Chọn trả/xóa/giữ có giới hạn"]
    F --> G["Ngừng luồng mới + khóa scope"]
    G --> H["Export và kiểm tra toàn vẹn"]
    H --> I["Import/cutover ở đích phù hợp"]
    I --> J["Xóa/giới hạn bản cũ, cả subprocessor"]
    J --> K["Đối soát bằng chứng và ngoại lệ"]
    K --> L["Đóng truy cập, theo dõi retention bắt buộc"]
```

**Lỗi thường gặp:** đến ngày hết hợp đồng mới hỏi vendor có chức năng export không; tài khoản đã bị khóa nên không lấy được điểm, lịch sử consent hoặc log cần thiết. Quy trình thoát phụ thuộc nhiều vào **điều khoản/kiến trúc được thiết kế từ đầu**.

### 6.1. Phân biệt mốc

- **Notice date:** thông báo ý định kết thúc.
- **Freeze date:** ngừng phạm vi gửi dữ liệu mới hoặc khóa thay đổi ngoài kế hoạch.
- **Export window:** có quyền lấy dữ liệu theo scope và định dạng.
- **Validation window:** đối chiếu dataset và xác minh có thể khôi phục.
- **Cutover date:** hệ thống mới được chuyển sang nguồn/đích chính.
- **Deletion/return deadline:** kết thúc xử lý bản cũ theo thỏa thuận và luật.
- **Evidence closure:** đã có xác minh, ngoại lệ và owner.
- **Legal retention expiry:** những phần được giữ theo nghĩa vụ riêng hết điều kiện và được xử lý tiếp.

Các mốc phải có **owner, điều kiện thay đổi và SLA có nguồn**, không tự gán một hạn pháp luật cố định cho mọi nhà cung cấp.

## 7. Data inventory trước khi yêu cầu “trả tất cả”

Một danh sách bảng không đủ. Phải biết dữ liệu phát sinh ở mọi đích và dạng dẫn xuất.

| Nhóm dữ liệu | Ví dụ | Đích có thể còn | Cách xử lý cần đánh giá |
| --- | --- | --- | --- |
| Hồ sơ người học | ID, tên, email, lớp | CRM, identity DB, SaaS profile | Trả đúng trường, xóa bản sao khi cần |
| Điểm và chứng chỉ | Điểm, mã chứng nhận, sửa điểm | LMS, exports, data lake | Provenance, version, tính chính xác |
| Consent/preferences | Mục đích, status, timestamp | Preference service, email vendor | Giữ bằng chứng cần thiết, đồng bộ trạng thái |
| Ticket hỗ trợ | Nội dung tự do, attachment | Helpdesk SaaS, search index | Có thể chứa dữ liệu nhiều người/nhạy cảm |
| Giao dịch và chứng từ | Thanh toán, hóa đơn | Payment partner, finance | Nghĩa vụ lưu giữ riêng theo luật |
| Dữ liệu nhạy cảm/trẻ em | Ghi chú sức khỏe hoặc thông tin tuổi | Support, file storage | Giới hạn người nhận và bảo vệ bổ sung |
| Analytics raw/aggregate | Event, tiến độ, phân khúc | Warehouse/BI, caches | Xem linkability, purpose, retention |
| AI features/embeddings | Vectors, scores, training examples | Feature store, model logs | Rà dataflow, deletion/retirement theo khả năng |
| Logs/metrics | IP, email trong lỗi, payload | APM, SIEM, vendor observability | Redaction/TTL và lawful exceptions |
| Bản sao tạm | CSV, ZIP, staging, DLQ | Object buckets, notebook, queue | TTL, rights, kiểm soát quyền |
| Backup/snapshot | Recovery copy và archive | Khu vực cloud, secondary region | Backup lifecycle + restore controls |
| Subprocessor data | Email dispatch, CDN, hosting | Chuỗi vendor phía dưới | Flow-down và xác nhận theo mức có thể |
| Derived output | Báo cáo dự báo, hồ sơ tính toán | Product/marketing/AI | Có thể vẫn là dữ liệu cá nhân |
| Audit/contract evidence | Job IDs, approvals, hash, biên bản | Compliance systems | Minimization và hạn lưu riêng |

### 7.1. Data map phải chứa cả đường về

```mermaid
flowchart TD
    C["Bên kiểm soát / tổ chức sử dụng"] --> P["Processor chính: CRM/LMS"]
    P --> DB[("SaaS operational DB")]
    P --> LOG[("Log, queue, cache")]
    P --> BAK[("Backup / snapshot")]
    P --> S1["Subprocessor email"]
    P --> S2["Subprocessor cloud"]
    P --> S3["Vendor analytics/AI nếu đã tham gia"]
    DB --> EX["Secure scoped export"]
    LOG --> LIFE["Retention/rights controls"]
    BAK --> LIFE
    S1 --> ACK["Subprocessor offboarding evidence"]
    S2 --> ACK
    S3 --> ACK
    EX --> V["Verified destination & import"]
    V --> REC["Reconciliation: returned + remaining copies"]
    LIFE --> REC
    ACK --> REC
```

Nếu vendor không biết subprocessor đã dùng hoặc không biết khu vực backup, đó là **lỗ hổng inventory/contract** cần giải quyết, không thể đánh dấu “deleted in all locations” bằng sự khẳng định không có bằng chứng.

## 8. RACI: ai quyết định, ai thực thi, ai xác nhận?

| Công việc | Người chịu trách nhiệm điều phối | Người hỗ trợ thực hiện | Bằng chứng cần |
| --- | --- | --- | --- |
| Quyết định chấm dứt | Business/vendor owner | Procurement, legal | Termination notice |
| Phân loại mục đích/vai trò | Privacy/legal + data owner | Vendor owner | Role/purpose assessment |
| Chọn hoàn trả hoặc xóa | Bên có thẩm quyền theo hợp đồng/luật | Legal, data owner | Documented instruction |
| Lập inventory/copy map | Data owner + engineering | Vendor, subprocessor | Datasets, locations |
| Freeze/revoke | Security/IAM | Integration owner, vendor | Token/access closure |
| Export & manifest | Data engineering/vendor | Security | Inventory, schema, digest |
| Import/đối soát | New platform owner | Data quality, business users | Reconciliation/UAT |
| Xử lý DSAR đang mở | Privacy/DSAR | Vendor, support | Case mapping/ack |
| Xóa bản cũ | Vendor/lifecycle owner theo vai trò | Subprocessors | Scope-specific completion |
| Ngoại lệ giữ lại | Legal/records/privacy | Vendor, data owner | Specific ground, access, expiry |
| Xác nhận đóng việc | Exit accountable owner | Privacy/security/QA | Evidence bundle and exceptions |

**RACI là công cụ quản trị, không tự quyết định nghĩa vụ pháp lý.** Không để người có quyền chạy lệnh xóa tự thay người xác định ngoại lệ lưu trữ khi phân tách nhiệm vụ cần thiết.

## 9. Ma trận quyết định: trả lại, xóa hay giữ lại có giới hạn

Một bộ dữ liệu có thể cần kết hợp hành động:

| Phạm vi | Quyết định ví dụ | Lý do cần kiểm tra |
| --- | --- | --- |
| Hồ sơ học viên dùng cho khóa hiện tại | **Trả lại** để chuyển nền tảng, sau đó xử lý bản vendor | Continuity, quyền nhận và mục đích |
| Liên hệ phục vụ email của vendor cũ | **Ngừng dùng + xóa** ở processor sau khi xử lý nhiệm vụ còn mở | Không còn mục đích cung cấp dịch vụ |
| Chứng từ phải lưu theo luật áp dụng | **Giữ phần bắt buộc** với quyền hạn chế | Điều khoản/phạm vi/thời hạn cụ thể |
| Dữ liệu dự báo tiếp thị không còn mục đích | **Ngừng và xử lý xóa/hạn chế** theo điều kiện | Không mặc định giữ vì “nghiên cứu” |
| Bản sao quyền chủ thể đã xuất | **Trả đúng người nhận đã xác minh**, file tạm có hạn | DSAR và bảo vệ người thứ ba |
| Log phục vụ sự cố chưa kết thúc | **Giữ giới hạn nếu có căn cứ**, không sử dụng cho quảng cáo | Điều tra/bảo mật, expiry |
| Backup vendor | **Xử lý theo cơ chế backup hợp lệ**, ngăn restore hồi sinh xử lý sai | Khả năng xóa vật lý và retention |
| Tập đã ẩn danh thực sự sau đánh giá | Có thể áp chế độ khác phù hợp luật | Đã kiểm tra khả năng nhận diện chưa? |
| Dữ liệu thuộc controller độc lập | **Không tự áp lệnh processor**; đánh giá nghĩa vụ riêng | Mỗi bên có căn cứ và trách nhiệm |

### 9.1. Lựa chọn của controller phải rõ ràng

Nếu GDPR Điều 28(3)(g) áp dụng cho quan hệ processor, controller lựa chọn **xóa hoặc trả lại dữ liệu cá nhân**, và processor phải xử lý các bản sao còn tồn tại theo yêu cầu đó, ngoại trừ nghĩa vụ lưu theo luật EU hoặc quốc gia thành viên. Trong thực tế, khi chọn hoàn trả, cần yêu cầu **xóa bản sao tại processor sau trả** theo thỏa thuận/quy định, trừ ngoại lệ hợp lệ. Chỉ một email “data exported” không tự hoàn tất trách nhiệm.

### 9.2. Không thể quyết định bằng tên thư mục

Một bucket `archive_2025` có thể chứa học viên ba tenant, consent và attachment. Không được xóa toàn bucket khi chỉ trường X ngừng dịch vụ; cũng không được coi toàn bucket phải giữ chỉ vì một hồ sơ có legal hold. Cần phân vùng và kiểm tra **theo record/tenant/purpose/retention class**.

## 10. Ngoại lệ lưu giữ: giới hạn thật, không phải “để phòng khi cần”

Đôi lúc cần giữ một phần dữ liệu sau chấm dứt để đáp ứng nghĩa vụ pháp luật hoặc yêu cầu có căn cứ khác. Với GDPR Điều 28(3)(g), ngoại lệ được nêu là khi **luật Liên minh hoặc quốc gia thành viên yêu cầu lưu trữ**; không nên biến mong muốn thương mại “hữu ích sau này” thành ngoại lệ của điều khoản này. Với các quan hệ pháp luật khác, phải đối chiếu luật và hợp đồng thực tế.

**Hồ sơ ngoại lệ** nên ghi:

- Loại dữ liệu/bản ghi cụ thể, không “all customer data” mơ hồ;
- Chủ thể/người chịu trách nhiệm, đơn vị pháp lý và tenant;
- Căn cứ quy định hoặc nghĩa vụ, tham chiếu pháp lý đã được kiểm tra;
- Mục đích giới hạn của bản giữ lại;
- Hạn lưu hoặc tiêu chí kết thúc;
- Nơi lưu, người được truy cập và khả năng sử dụng;
- Hạn chế sao chép, onward transfer và hiển thị;
- Cách xử lý quyền chủ thể khi còn nghĩa vụ lưu;
- Lịch rà soát, phương thức xử lý khi ngoại lệ hết hiệu lực;
- Bằng chứng đã cô lập khỏi luồng sử dụng thương mại thông thường.

### 10.1. “Không thể xóa backup ngay” không tự là ngoại lệ pháp lý

Một kiến trúc backup có thể khiến xóa chọn lọc ngay từng file khó thực hiện; đây là **hạn chế kỹ thuật phải có phương án quản lý**, không tự tạo quyền tiếp tục sử dụng bản backup. Cần thiết kế thời hạn rotation phù hợp, biện pháp cô lập, ngăn phục hồi trái phép, và thực hiện lại quyết định quyền/lifecycle sau restore trước khi phục vụ dữ liệu.

## 11. Điều khoản exit trong hợp đồng/DPA cần viết ngay từ đầu

Một điều khoản “Xóa dữ liệu khi kết thúc” quá chung. Thỏa thuận cần đủ để vận hành và kiểm tra.

| Nội dung | Điều khoản/tiêu chí cần xác định | Bằng chứng |
| --- | --- | --- |
| Kích hoạt | Termination, expiry, purpose closure, vendor change | Notice/case ID |
| Vai trò | Processor, controller khác, subprocessor | Role/dataflow appendix |
| Quyền lựa chọn | Ai yêu cầu trả/xóa và cách đổi lựa chọn | Signed documented instruction |
| Phạm vi | Loại dữ liệu, chủ thể, tenant, hệ thống, bản sao | Data inventory/version |
| Định dạng hoàn trả | JSON/CSV/Parquet, schema, attachments, metadata | Data contract và mẫu export |
| Chuyển tiếp | Kênh, mã hóa, xác thực, điểm nhận, ACK | Transfer manifest |
| Tính đầy đủ | Row count, referential integrity, date/version | Reconciliation/UAT |
| Đóng băng | Cửa sổ ngừng ghi hoặc delta sync | Cutover plan |
| Backup/log | Retention, hạn chế, restore, deletion methods | Backup plan, residual register |
| Subprocessor | Flow-down, contact và xác nhận | Offboarding attestations |
| Bảo mật | IAM revoke, key rotation, zero trust access | Access revocation evidence |
| DSAR | Hỗ trợ yêu cầu quyền còn mở | Case ledger, handoff |
| Sự cố | Thông báo, hợp tác điều tra và xử lý sau hết hợp đồng | Contact + incident process |
| Xóa/chứng nhận | Phương thức, scope, thời hạn, người ký, audit | Deletion evidence |
| Kiểm tra | Quyền audit hoặc xác nhận phù hợp hợp đồng/luật | Audit records |
| Ngoại lệ | Trường hợp phải lưu theo luật, cách cô lập và hết hạn | Legal retention schedule |
| Chi phí | Phí export, hỗ trợ migration, quyền truy cập cuối kỳ | Thỏa thuận rõ, không cản quyền bất hợp lý |
| Tranh chấp/không hợp tác | Escalation và continuity fallback | Governance/exit playbook |

**Không nên khóa dữ liệu trong định dạng độc quyền mà chỉ vendor đọc được** nếu có cách bảo đảm chuyển đổi hợp lệ, khả thi và giảm rủi ro. Ngay từ procurement, cần chứng minh có thể xuất mẫu, kiểm tra tính đầy đủ và kiểm thử nhập lại.

## 12. Kế hoạch thoát (Exit Plan) và mốc thực hiện

Ví dụ timeline **minh họa nội bộ**, không phải thời hạn luật:

| Giai đoạn | Đầu ra | Điều kiện trước khi chuyển |
| --- | --- | --- |
| T−60 ngày | Thông báo, owner, scope, data map, contract review | Vai trò và quyền quyết định rõ |
| T−45 ngày | Thử export trên dữ liệu giả hoặc subset hợp lệ | Schema/manifest/import kiểm tra được |
| T−30 ngày | Kế hoạch cutover, subprocessor và retention | Dữ liệu ở mọi đích có owner |
| T−14 ngày | Đồng bộ dữ liệu, chứng cứ cập nhật quyền | Delta sync và DSAR mapping rõ |
| T−7 ngày | Freeze thay đổi không thiết yếu, giảm tích hợp | Không mất cập nhật quan trọng |
| T0 | Chuyển luồng dịch vụ, xác nhận người nhận | Không gián đoạn nghiệp vụ trái yêu cầu |
| T+7 ngày | Reconcile, xử lý phần thiếu, hạn chế luồng cũ | Không cấp quyền mới trên vendor cũ |
| T+30 ngày | Xử lý xóa/giới hạn theo hợp đồng và luật | Evidence đầy đủ/ngoại lệ ghi rõ |
| Sau T | Theo dõi ngoại lệ backup/legal retention tới hạn | Không tuyên bố closed trước khi phù hợp |

Các mốc cần thay theo khả năng hệ thống, hợp đồng, luật, quy mô và rủi ro. **Đừng đợi hết hợp đồng mới bắt đầu export**, nhưng cũng không tạo bản sao sớm hơn nhu cầu chỉ để “phòng ngừa”, làm tăng bề mặt dữ liệu.

## 13. Hợp đồng dữ liệu hoàn trả: schema và metadata phải đủ dùng

Khi vendor hoàn trả điểm, consent và ticket, một file CSV duy nhất có thể làm mất **quan hệ, phiên bản, lịch sử và ngữ nghĩa**.

Một export contract nên định nghĩa:

1. **Dữ liệu nào**: danh sách dataset, table/object, nhóm chủ thể và data class.
2. **Định danh**: tenant, source ID, user ID theo scope, mapping và quy tắc trùng/merge.
3. **Nguồn có thẩm quyền**: record này do ai tạo/sửa, phiên bản nào.
4. **Schema**: kiểu, trường bắt buộc, enum, encoding và timezone.
5. **Quan hệ**: học viên ↔ khóa ↔ bài nộp ↔ điểm ↔ chứng chỉ.
6. **Lịch sử**: thay đổi điểm, consent, trạng thái quyền khi cần cho mục đích hợp lệ.
7. **Attachment**: tên an toàn, MIME thực, checksum, association, kích thước.
8. **Data minimization**: không thêm trường không thuộc dữ liệu cần hoàn trả.
9. **Batch/delta**: full snapshot, thay đổi sau snapshot, watermark và idempotency.
10. **Quyền/vòng đời**: restriction, deletion marker và retention metadata thích hợp.
11. **Đối tượng nhận**: bên có thẩm quyền và endpoint/khóa.
12. **Hạn hoàn trả**: mốc/cách đối soát, hạn xóa file tạm và access.
13. **Lỗi/exception**: missing rows, orphan files, null values, duplicated IDs.
14. **Chứng thực**: manifest, chữ ký/hash, nguồn và thời gian export.

### 13.1. Không xuất thêm dữ liệu khác để “chứng minh đầy đủ”

Nếu bên nhận chỉ cần **kết quả học vụ đang hợp lệ**, không tự xuất toàn bộ `healthNote`, ghi chú support, API token hoặc hàng triệu sự kiện debug. Đầy đủ phải đo so với **scope đúng**, không phải copy mọi bytes trong SaaS.

## 14. Mô hình dữ liệu cho một gói hoàn trả

```yaml
returnPackageId: VENDOR-EXIT-DEMO-2026-001
source:
  organizationRef: outgoing-provider-demo
  role: processor
  contractRef: DPA-EXAMPLE
  sourceSystem: learning-crm
controllerInstruction:
  instructionRef: EXIT-INSTRUCTION-001
  decision: return_then_delete_existing_copies
  approvalStatus: pending_real_review
scope:
  tenants: [school-A]
  subjectGroups: [enrolled_learners]
  purposes: [course_delivery, essential_support]
  excludedPurposes: [unapproved_marketing]
  datasets:
    - name: learners
      schemaVersion: "learners-v3"
      key: scopedLearnerRef
    - name: enrollments
      schemaVersion: "enrollment-v2"
      key: scopedEnrollmentRef
    - name: grades
      schemaVersion: "grades-v4"
      key: scopedGradeRef
    - name: consent_preferences
      schemaVersion: "preferences-v2"
      key: scopedPreferenceRef
security:
  recipientRegistryRef: authorized-controller-destination
  transport: authenticated_encrypted_transfer
  manifestSignaturePolicyRef: RETURN-MANIFEST-SIGNING
  objectExpiryPolicyRef: RETURN-TEMP-TTL
validation:
  checks:
    - schema_allowlist
    - exact_tenant_scope
    - referential_integrity
    - count_and_digest_reconciliation
    - corrections_and_rights_version
lifecycle:
  downstreamInventoryRef: VENDOR-SUBPROCESSOR-MAP
  deletionInstructionRef: DELETE-OLD-COPIES-AFTER-ACCEPTANCE
  backupExceptionReviewRef: REQUIRED_WHERE_APPLICABLE
  caseHandoffRef: OPEN-DSAR-LEDGER
governance:
  dataOwner: learning-operations
  privacyReviewer: privacy-governance
  securityOwner: security-team
  exceptionRegisterRef: EXIT-EXCEPTIONS
```

**Chỉ là mẫu học tập.** Một YAML có `decision: return_then_delete_existing_copies` không tự xác minh việc controller đã chỉ dẫn hoặc bên nhận có thẩm quyền; thông tin này phải được xác thực từ quy trình quản trị. Trong production, không lưu chứng cứ/khóa bí mật dưới dạng plaintext trong một file cấu hình dễ chia sẻ.

## 15. Chọn định dạng: đọc được, nhập được và không lộ thừa

| Dạng dữ liệu | Định dạng có thể cân nhắc | Rủi ro cần xử lý |
| --- | --- | --- |
| Hồ sơ cơ bản | JSON Lines hoặc CSV schema rõ | Encoding, field thừa, formula injection |
| Quan hệ nhiều bảng | CSV/JSONL + manifest + keys | Orphan rows, mapping, thiếu phiên bản |
| File bài nộp | Object export + metadata có cấu trúc | Tệp nhiều người, malware, MIME, đường dẫn |
| Dữ liệu phân tích | Parquet/Avro theo scope | Row groups, metadata, liên kết định danh |
| Consent và lịch sử thay đổi | Event/JSON với version và purpose | Ngữ nghĩa rút/chỉnh, thứ tự, bằng chứng |
| Chứng chỉ đã ký | PDF/bản chứng thực phù hợp | Chữ ký, attachment, redaction và metadata |
| Dữ liệu hành chính | Record chuẩn có version và nguồn | Sai đơn vị, timezone, ngày, enum |
| Bảng số lượng/đối soát | Manifest có count/hash, không chứa PII | Hash của dữ liệu nhỏ có thể suy luận |

**Không có định dạng “tự an toàn”.** JSON vẫn có thể chứa toàn bộ PII; Parquet không mặc định được mã hóa; CSV có nguy cơ công thức khi mở bằng spreadsheet; PDF có thể lộ metadata hoặc text sau lớp che. Cần **schema allowlist và kiểm tra bytes/file thực**.

### 15.1. Tính di động không đồng nghĩa quyền cung cấp vô hạn

Việc trả bản sao cho controller trong quan hệ xử lý và yêu cầu cung cấp dữ liệu cho chủ thể là **những quy trình khác nhau**. Không dùng một tệp export toàn tenant cho học viên chỉ vì học viên có quyền truy cập dữ liệu của mình; không đưa dữ liệu người khác vào bản sao cá nhân.

## 16. Truyền dữ liệu hoàn trả: bí mật, toàn vẹn, xác thực

Một kênh có thể dùng **HTTPS/TLS, SFTP hoặc cổng tải riêng**, tùy năng lực bên nhận và rủi ro. Bảo đảm:

- Người nhận được xác minh từ **recipient registry**, không tự đổi endpoint qua một email chưa kiểm chứng.
- Token/mTLS/SSH host key và hostname verification được áp dụng phù hợp.
- Mã hóa và quản lý khóa phù hợp dữ liệu cá nhân/nhạy cảm và đường đi.
- File tạm/private bucket có TTL, không đưa link vào log/chat công khai.
- Manifest gắn batch, schema, source/destination và checksum/signature khi cần.
- Có cơ chế xác minh **thực thể nhận** khác chỉ biết URL; signed URL đơn thuần có thể là bearer link.
- Không giữ password file trong cùng email gửi file nếu không có bảo vệ độc lập.
- Dữ liệu không được gửi nhầm tenant/recipient khi batch có nhiều tổ chức.
- Không đưa email, danh tính hoặc token trong path/filename khi không cần.
- Sender/receiver có quy trình lỗi/retry an toàn và idempotency.

### 16.1. Phân biệt các mức xác nhận

| Trạng thái | Được chứng minh | Chưa chứng minh |
| --- | --- | --- |
| `transport_received` | Endpoint đã nhận bytes | Dữ liệu có đúng/đủ không |
| `integrity_verified` | Bytes và manifest khớp theo mô hình tin cậy | Đủ mọi bản ghi hợp lệ chưa |
| `schema_validated` | Cấu trúc, field, tenant được kiểm | Tất cả quan hệ/phiên bản đúng chưa |
| `import_reconciled` | Đích phục hồi được dataset đúng phạm vi | Bản sao vendor đã xóa chưa |
| `source_deletion_verified` | Phần nguồn thuộc scope đã xử lý theo bằng chứng | Bản sao subprocessor/backup đã xử lý chưa |
| `offboarding_closed` | Tất cả điều kiện đóng việc đạt hoặc ngoại lệ được duyệt, có kế hoạch theo dõi | Không có nghĩa chứng minh tuyệt đối không một byte nào tồn tại trên thế giới |

**HTTP 200 không phải biên bản bàn giao**. File xuất thành công nhưng không import được có thể làm tổ chức mất dữ liệu hợp lệ nếu vendor xóa quá sớm.

## 17. Kiểm tra tính đầy đủ, độ chính xác và quan hệ

Một bộ dữ liệu trả về có thể hợp lệ về cú pháp nhưng thiếu **một tháng kết quả thi** hoặc sai gán tenant.

Các kiểm tra quan trọng:

1. **Snapshot version:** nguồn và thời điểm chốt rõ.
2. **Row/object count:** thống kê từng dataset/tenant/kỳ trong scope.
3. **Hash/manifest:** phát hiện bytes sai hoặc file thiếu, theo mô hình nguồn tin cậy.
4. **Key uniqueness:** không mất hoặc tạo trùng mã trong quá trình chuyển.
5. **Referential integrity:** điểm thuộc bài thi, chứng chỉ thuộc học viên đúng khóa.
6. **Field-level validation:** kiểu, enum, timezone, decimal/precision, Unicode.
7. **Attachment integrity:** file đủ, không symlink/path traversal, MIME hợp lệ.
8. **Consent/right state:** hiện trạng và lịch sử cần thiết được khôi phục có đúng mốc.
9. **Correction state:** điểm đã đính chính không bị thay bằng bản cũ.
10. **Cross-tenant isolation:** không có bản ghi của trường khác.
11. **Small data edge cases:** lớp không có người học, một người có nhiều khóa/ID.
12. **Performance:** import đủ khả năng phục vụ trong hạn chuyển.
13. **Reconciliation exceptions:** thiếu/trùng/sai có owner, mốc và phương án giải quyết.
14. **Sampled business UAT:** kiểm chứng hành vi thật trên dữ liệu test hoặc phạm vi được phép.
15. **No over-collection:** không nhận thêm cột/đối tượng ngoài scope chỉ vì vendor có.

### 17.1. Hai dạng đối soát

**Đối soát kỹ thuật:** count, digest, schema, dữ liệu tham chiếu. **Đối soát nghiệp vụ:** đăng nhập, tiến độ, cấp chứng chỉ, DSAR, điểm đã sửa, hạn lưu và chức năng khách hàng có hoạt động đúng không. Cả hai cần trong migration quan trọng.

## 18. Cutover: chuyển từ nguồn cũ sang nguồn mới mà không mất quyền

```mermaid
sequenceDiagram
    participant O as Vendor cũ
    participant C as Controller/Data Owner
    participant N as Vendor mới / Destination
    participant P as Privacy/Rights Service
    C->>O: Hướng dẫn được xác minh: scope và lựa chọn
    O->>N: Snapshot qua kênh an toàn
    N->>C: Count/digest/schema check
    O->>N: Delta sync theo watermark
    P->>N: Consent/rights/correction states
    C->>N: UAT và nghiệm thu theo mục đích
    alt Chưa đạt
        N-->>C: Danh sách exception, rollback plan
        C-->>O: Giữ xử lý cần thiết trong phạm vi chuyển tiếp
    else Đạt
        C->>O: Xác nhận chuyển, yêu cầu xử lý bản cũ
        O-->>P: Deletion/retention evidence
        P-->>C: Reconciliation + residual exceptions
    end
```

### 18.1. Freeze và delta đồng bộ

- Chốt snapshot tại watermark, sau đó đồng bộ thay đổi tới cutover để không mất bài nộp/điểm được sửa.
- Hạn chế đồng bộ **hai chiều không có source of truth**: cùng một bản ghi bị ghi đồng thời tại hai vendor dễ lệch.
- Tránh phản hồi yêu cầu xóa khi một vendor còn nhận sự kiện cũ và có thể hồi sinh dữ liệu.
- Thử **rollback** theo phạm vi hợp lệ và tác động với quyền chủ thể.
- Không cắt credential của vendor cũ trước khi dữ liệu và nghĩa vụ hỗ trợ còn cần thiết đã bàn giao.
- Nhưng cũng không giữ quyền truy cập rộng không hạn “chờ hết tranh chấp”; quyền chuyển tiếp phải **just-in-time, có hạn, có giám sát**.

## 19. Subprocessor: chuỗi xử lý không dừng ở nhà cung cấp chính

Nếu processor cũ dùng hosting, email delivery, analytics hoặc helpdesk subprocessor, việc chấm dứt có thể cần xử lý ở **mọi nhánh liên quan**.

| Quan hệ | Dữ liệu có thể còn | Việc cần hỏi |
| --- | --- | --- |
| Processor chính | Database, export, log, backup | Có toàn bộ scope và exit instruction chưa |
| Email subprocessor | Contact, template, delivery log | Lưu contact đến khi nào, có kênh xóa/cấm dùng lại? |
| Cloud hosting | Snapshot, volume, object, debug | Rotation/retention, restore guard và key management |
| Support subprocessor | Ticket, attachment, chat transcripts | Có dữ liệu nhiều người hoặc nhạy cảm không |
| Analytics provider | Pseudonymous event, profiles | Có linkability, purpose riêng hoặc onward sharing? |
| AI subprocessor | Prompt, logs, embeddings, training data | Xem contract, nguồn và giới hạn xóa/retraining thật |
| Backup provider | Immutable archive và replica | Hạn lưu, cô lập, xóa khi hết hạn, chứng cứ |
| Incident responder | Tệp phục vụ điều tra | Lý do/phạm vi giữ và mốc kết thúc |

Theo GDPR **Điều 28(4)**, khi processor sử dụng một processor khác cho hoạt động xử lý cụ thể, phải chuyển các nghĩa vụ bảo vệ dữ liệu liên quan theo các điều kiện quy định; processor chính vẫn có trách nhiệm đối với hoạt động của subprocessor theo điều khoản đó. **Không để processor chính khẳng định “đã xóa” chỉ dựa trên DB của mình** khi còn luồng subprocessor cần xử lý.

### 19.1. Không cần yêu cầu mọi subprocessor gửi toàn bộ log chứa PII

Bằng chứng nên gồm dataset/purpose/recipient, trạng thái xóa hay thời hạn giữ, cơ chế và người có thẩm quyền xác nhận; không cần tạo thêm bản sao toàn bộ hồ sơ học viên chỉ để “minh chứng”.

## 20. Bên kiểm soát độc lập: không áp dụng máy móc chỉ dẫn processor

Giả sử nền tảng A gửi dữ liệu xác nhận chứng chỉ tới tổ chức B, và B dùng chúng để xác nhận giá trị chứng chỉ theo mục đích độc lập, có nghĩa vụ riêng. Khi hợp tác chấm dứt, A **không được tự tuyên bố** B phải xóa mọi hồ sơ như một processor nếu quan hệ pháp lý thực không phải như vậy. Cần xem:

- Dữ liệu B đã nhận theo điều kiện nào và vì mục đích cụ thể gì;
- B có phải controller độc lập, đồng kiểm soát hay processor cho hoạt động đó;
- Thỏa thuận chia sẻ, thông báo tới chủ thể, quyền và nghĩa vụ của B;
- Phần nào không còn mục đích/điều kiện xử lý và cần xóa, hạn chế hoặc chấm dứt;
- Phần nào B có nghĩa vụ độc lập phải giữ trong phạm vi hợp lệ;
- Ai xử lý yêu cầu truy cập, sửa, phản đối hoặc xóa tại mỗi bên;
- Cách bảo đảm không chuyển tiếp hoặc tiếp thị lại ngoài mục đích;
- Các bản sao/cross-reference nào phải xử lý theo quyền của chủ thể.

### 20.1. Phân định trong cùng một vendor

Một SaaS vừa có thể **xử lý email theo chỉ dẫn của tổ chức** vừa là **controller cho dữ liệu thanh toán hoặc nghĩa vụ pháp lý riêng**. Offboarding phải tách các dòng xử lý:

| Dòng xử lý | Ví dụ | Nguyên tắc kết thúc |
| --- | --- | --- |
| Dữ liệu dịch vụ theo chỉ dẫn | Nội dung email học tập, danh sách người nhận | Theo DPA/luật; trả/xóa và bản sao |
| Dữ liệu billing riêng của vendor | Người liên hệ thanh toán, hóa đơn của vendor | Xác định vai trò, điều kiện và thời hạn riêng |
| Dữ liệu bảo mật phục vụ nghĩa vụ thật | Một số audit event cần điều tra | Giới hạn scope/expiry và quyền theo luật |
| Dữ liệu huấn luyện/model nếu phát sinh | Prompt, ticket, embedding | Xác minh thỏa thuận/mục đích; không tự cho giữ |
| Dữ liệu của tenant khác | Khách hàng khác vẫn dùng SaaS | Không đụng tới khi offboard tenant đang xét |

**Không gán cùng một mệnh lệnh xóa cho mọi dòng** chỉ vì cùng nhà cung cấp. Đồng thời, không cho phép vendor viện cớ “một phần dữ liệu controller riêng” để tiếp tục giữ mọi dữ liệu dịch vụ nếu không có điều kiện.

## 21. Exit với SaaS/cloud khi tài khoản sẽ bị khóa

Các nền tảng SaaS có thể tự xóa tài khoản sau thời hạn ngừng dịch vụ hoặc giới hạn cửa sổ export. Một kế hoạch phải bảo đảm **business continuity và quyền riêng tư cùng lúc**.

### 21.1. Checklist cửa sổ truy cập

1. Tìm hiểu **chính sách export**, format, API, giới hạn rate và chi phí theo hợp đồng.
2. Kiểm thử export bằng dataset nhỏ, chưa phụ thuộc dữ liệu thật.
3. Xác minh có thể xuất **attachments, lịch sử chỉnh sửa, consent, ticket, metadata** chứ không chỉ CSV contacts.
4. Xác định lúc tài khoản bị chuyển sang read-only và lúc thực sự mất quyền truy cập.
5. Kiểm soát người có quyền export và lưu file, không mở rộng role “superadmin”.
6. Thiết kế destination đã được duyệt trước khi chuyển.
7. Đối soát row, schema, bản ghi thiếu, attachment và trạng thái quyền.
8. Có plan rollback/retry theo hợp đồng nếu export lỗi; không tự kéo dài sử dụng trái phạm vi.
9. Thu hồi API key, webhook secret, OAuth grants và service account sau giai đoạn cần thiết.
10. Có bằng chứng vendor đã xử lý bản sao còn lại/ngoại lệ theo quy định.

### 21.2. Đặc điểm cloud IaaS/PaaS

Khi xóa một cloud VM hoặc bucket, cần xét:

- Object versions, replication, lifecycle rules và snapshot riêng;
- KMS keys, service principals, cross-account grants và presigned URLs;
- Managed database backups, point-in-time recovery và read replicas;
- Search indexes, caches, logs, monitoring, traces và container layers;
- Data region, disaster recovery, remote support và subprocessor;
- Các môi trường staging/test từng copy production data;
- Cloud provider shared-responsibility model: thao tác của khách hàng và nghĩa vụ provider **không giống nhau**.

**Xóa resource trên console không chứng minh mọi bản sao ở phía provider đã xóa ngay**, cũng không chứng minh dữ liệu đã được khôi phục ở đích mới.

## 22. Bản sao backup và giới hạn xóa tức thì

Trong hệ thống sao lưu, các bản immutable hoặc đã lưu bằng cơ chế chỉ thêm có thể không hỗ trợ xóa chọn lọc một bản ghi ngay lập tức. Giải pháp phải đáp ứng **nghĩa vụ pháp lý áp dụng, chính sách retention và bảo vệ việc xử lý tiếp**; không tự mặc định khả năng kỹ thuật thay nghĩa vụ.

### 22.1. Một phương án cần đánh giá

- Phân tách **active data** với **offline/inaccessible backup** theo kiến trúc thực.
- Không truy vấn hoặc dùng backup cho phân tích/marketing.
- Có giới hạn truy cập, mã hóa, giám sát, thời hạn và lịch xóa/rotation.
- Không mở backup cho vendor/subprocessor không cần.
- Ghi rõ không thể xóa chọn lọc tại đâu, lý do và biện pháp giảm tác động.
- Khi restore, áp dụng lại **rights decisions, corrections, restrictions và deletion markers** có hiệu lực sau snapshot **trước khi dữ liệu được dùng/đưa ra ngoài**.
- Có diễn tập restore thật bằng dữ liệu giả hoặc môi trường được phê duyệt.
- Kiểm tra thời gian tồn tại thực tế của replica/snapshot; không nhầm nhãn TTL với xóa thành công.
- Có owner và deadline cho phần dư, không kết thúc ticket bằng chữ “backup tồn tại theo tiêu chuẩn công ty” không rõ luật.

### 22.2. Bảng theo dõi bản sao

| Bản sao | Xóa chọn lọc? | Thời hạn | Biện pháp ngăn dùng | Kiểm chứng |
| --- | --- | --- | --- | --- |
| SaaS active table | Có thể qua API/workflow | Theo điều kiện | Tenant/purpose deny | Query/ack |
| Search index | Có thể purge/reindex | Theo policy | Chặn serving | Search probe |
| Cache | Invalidate/TTL | Ngắn theo thiết kế | Scope key/purge | Cache probes |
| Object version | Theo lifecycle/object API | Theo version/retention | Private ACL, deny download | Version inventory |
| Immutable backup | Có thể bị hạn chế tùy hệ thống | Chu kỳ đã duyệt | Không phục vụ thường, restore controls | Rotation/restore drills |
| DLQ/event log | TTL/purge theo nền tảng | Theo nhu cầu | Consumer ACL/replay policy | Queue retention metrics |
| Subprocessor backup | Phụ thuộc hợp đồng/kiến trúc | Hạn có thể đối soát | Flow-down/rights controls | Attestation/audit |

**Không khẳng định “đã xóa mọi nơi” nếu một nhóm bản sao chưa được kiểm chứng**. Báo cáo có thể phân biệt “active copies removed; backups isolated pending scheduled expiry” khi điều đó phù hợp điều kiện thực tế, kèm hạn và quyền kiểm tra.

## 23. Cryptographic erasure và giới hạn của việc hủy khóa

**Cryptographic erasure** dùng việc hủy/không còn truy cập khóa để khiến dữ liệu đã mã hóa không thể giải mã trong một mô hình kỹ thuật phù hợp. Đó là một **biện pháp có điều kiện**, không phải cách “đổi trạng thái key=deleted” để mặc nhiên chứng minh đã xóa mọi dữ liệu.

Cần kiểm tra:

- Data encryption keys có thật sự riêng theo tenant/dataset/batch hay dùng chung nhiều dữ liệu?
- Có bản plaintext hoặc bản đã giải mã ở cache/log/export không?
- Có bản sao DEK/KEK trong backup, HSM, escrow hoặc snapshot không?
- Thuật toán, chế độ mã hóa và việc hủy khóa có đáp ứng mô hình bảo mật không?
- Có tác động tới dữ liệu của tenant khác hoặc dữ liệu cần giữ hợp lệ không?
- Chứng cứ hủy khóa và quyền quản lý khóa có đáng tin không?
- Nếu key bị mất trước khi hoàn trả, tổ chức có mất khả năng phục hồi hồ sơ hợp lệ không?

**Xóa khóa có thể làm dữ liệu không thể đọc được**, nhưng không tự chứng minh dữ liệu đã được xử lý đúng pháp luật, đúng phạm vi hoặc mọi nơi đều không còn bản plaintext.

## 24. IAM, secret và tuyến dữ liệu: offboarding không dừng ở dataset

Ngay cả khi dữ liệu đã trả, các credential cũ có thể vẫn cho phép vendor gọi API và thu thập dữ liệu mới.

| Kiểu truy cập | Phải xét | Bằng chứng |
| --- | --- | --- |
| Vendor SSO/member | Deprovision account, group, session | IAM audit |
| OAuth grant/refresh token | Revoke grants, refresh tokens và app registration | Auth audit |
| API key/webhook secret | Rotate/revoke và update destination | Secret registry/version |
| mTLS certificate/SSH key | Xóa trust mapping/rotate khi cần | Trust store updates |
| IAM role/service account | Least privilege, revoke service tokens | Cloud audit |
| Bucket share/signed URL | ACL, object, expiry, recipient | Storage access test |
| Network allowlist/VPN/private link | Gỡ route, tunnel, firewall rule | Network config diff |
| BI/warehouse share | Thu hồi query/export quyền | Access review |
| Event consumer/topic ACL | Disable subscription/replay | Broker ACL |
| Backup/remote support | Thu hồi quyền console/support sessions | Provider logs |
| Application integration | Tắt connector/SDK và scheduled job | Runtime dataflow verification |

### 24.1. Thứ tự thao tác quan trọng

Nếu thu hồi mọi khóa **trước khi hoàn trả và đối soát**, có thể không còn cách lấy dữ liệu hoặc xử lý yêu cầu đang mở. Nếu giữ khóa **sau khi chuyển thành công quá lâu**, vendor cũ có thể tiếp tục đọc dữ liệu mới. Hãy dùng cửa sổ **transition privilege có hạn**, scoped readonly/export khi phù hợp, giám sát và **revoke final** khi điều kiện hoàn trả/đối soát đã đạt.

Một lệnh “disable vendor” cần tính cả **scheduler, retry queue, webhook callback và app registration**. Kẻ tấn công có token còn sống hoặc pipeline tự retry có thể tạo luồng dữ liệu mới sau ngày hợp đồng.

## 25. Yêu cầu quyền của chủ thể đang mở khi kết thúc vendor

Một chủ thể có thể yêu cầu truy cập, chỉnh sửa, rút đồng ý hoặc xóa ngay trong tuần chuyển đổi. Nếu tổ chức đổi hệ thống nhưng mất mapping giữa ID cũ và ID mới, khả năng thực thi quyền có thể bị suy giảm.

### 25.1. Handoff ledger nên chứa

- Reference của yêu cầu đã xác minh, **không** chứa bản scan ID tùy tiện;
- Chủ thể/tenant theo khóa có bảo vệ;
- Loại quyền, mục đích, data classes và phạm vi;
- Controller/processor chịu trách nhiệm ở từng giai đoạn;
- Mốc nhận yêu cầu và hạn theo pháp luật thực sự áp dụng;
- Trạng thái `received/verified/in_progress/partial/completed` và ngoại lệ;
- Đích xử lý source/vendor cũ/vendor mới/processor phụ;
- Bằng chứng và thời gian thực thi từng nhánh;
- Kênh phản hồi hợp lệ cho chủ thể;
- Owner và escalation khi vendor cũ không đáp ứng;
- Quyết định giữ lại có căn cứ, nếu có, được tách riêng.

### 25.2. Khi nhận yêu cầu xóa giữa cutover

```mermaid
sequenceDiagram
    participant U as Chủ thể
    participant C as Controller / Privacy
    participant O as Vendor cũ
    participant N as Vendor mới
    participant R as Rights Ledger
    U->>C: Yêu cầu quyền được xác minh
    C->>R: Ghi scope, loại quyền, trạng thái
    R->>O: Điều phối phần thuộc vendor cũ
    R->>N: Điều phối phần đã chuyển tới vendor mới
    O-->>R: Trạng thái và bằng chứng theo scope
    N-->>R: Trạng thái và bằng chứng theo scope
    alt Một đích chưa xử lý
        R-->>C: PARTIAL, owner và mốc khắc phục
    else Các đích cần xử lý đã xác minh
        R-->>C: Scope verified
    end
    C-->>U: Phản hồi trung thực theo điều kiện
```

Không để quyền xử lý tự động bị **reset** khi chuyển vendor. Trường hợp có nghĩa vụ giữ độc lập, việc dừng xử lý một mục đích không đồng nghĩa xóa mọi dữ liệu hoặc vô hiệu toàn bộ chứng từ học tập.

## 26. Consent, provenance và lựa chọn tiếp tục xử lý

Một nhà cung cấp email có thể giữ cột `subscribed=true` nhưng không lưu phiên bản thông báo hoặc trạng thái rút gần nhất. Nếu chuyển `subscribed=true` sang vendor mới mà không đối soát, tổ chức có thể **khôi phục việc gửi** cho người đã từ chối.

- **Nguồn tin cậy của consent:** hệ thống nào có trạng thái có hiệu lực và bằng chứng theo mục đích?
- **Scope:** đồng ý cho thông báo dịch vụ, tiếp thị hay một chiến dịch riêng?
- **Thời điểm/version:** bản mới hơn có ghi đè dữ liệu lịch sử đã import không?
- **Withdrawal events:** queue cũ có thể chạy sau khi rút không?
- **Suppression lists:** danh sách không gửi cần được xử lý có bảo vệ, không dùng cho mục đích mới.
- **Legality of migration:** bên nhận mới có được xử lý các trường đó không?
- **Identity mapping:** người có hai email/ID có bị nhận thông báo nhầm không?
- **Bản sao cũ:** khi ngừng dịch vụ, processor có tiếp tục dùng contact cho quảng cáo riêng không?

**Không suy từ việc đổi nhà cung cấp rằng consent cũ hợp lệ cho mọi mục đích hoặc bên nhận mới**; cần đánh giá đúng thông tin, vai trò và điều kiện xử lý theo luật áp dụng. Đồng thời không tự yêu cầu xin lại consent cho tất cả hoạt động nếu có điều kiện khác được pháp luật công nhận.

## 27. Sự cố dữ liệu, tranh chấp và điều tra chưa hoàn tất

Kết thúc hợp tác không làm biến mất nghĩa vụ phối hợp khi có vụ việc đang mở.

| Loại sự việc | Rủi ro khi offboard | Biện pháp |
| --- | --- | --- |
| Đang điều tra rò rỉ dữ liệu | Mất audit/forensic evidence | Bảo toàn phần có căn cứ, quyền hạn chế, chain of custody |
| Yêu cầu xóa chưa hoàn thành | Vendor cũ mất quyền trước khi xử lý | Case handoff, exception và escalation |
| Tranh chấp điểm/chứng chỉ | Mất lịch sử hiệu chỉnh | Export version/source provenance |
| Phát hiện vendor dùng dữ liệu sai mục đích | Bản sao đã lan sang nơi khác | Inventory, containment và audit |
| Xử lý lệnh của cơ quan có thẩm quyền | Xóa chứng cứ hoặc giữ quá rộng | Legal review theo thẩm quyền/phạm vi |
| Khiếu nại về consent | Mất version/notice evidence | Chuyển bằng chứng cần thiết có bảo vệ |
| Nhà cung cấp mất khả năng thanh toán | Dữ liệu khó truy cập, risk từ administrator | Continuity, escrow/exit rights, risk review |
| Chuyển dịch vụ vì sự cố an ninh | Token/vendor cũ nguy hiểm | Quy trình revoke khẩn cấp, giảm quyền, phục hồi có kiểm soát |

### 27.1. Legal hold phải có phạm vi

**Legal hold** không có nghĩa một tổ chức được giữ mọi dữ liệu ở mọi hệ thống vô hạn. Cần xác định chủ thể, tập dữ liệu, lý do, quyền/nghĩa vụ pháp lý, thời hạn/điều kiện kết thúc, người có quyền xem và trạng thái đối với hoạt động khác. Khi legal hold được giải tỏa, phải rà lại retention và lệnh xử lý phù hợp.

**Không tự xóa chứng cứ của sự cố hoặc tranh chấp** để đạt chỉ số “100% deletion”, cũng không sao chép toàn bộ dữ liệu nhạy cảm vào ticket điều tra.

## 28. Vendor AI: training data, embedding và mô hình không phải file CSV

Nếu vendor AI đã nhận prompt, tài liệu học, transcript hỗ trợ hoặc dữ liệu học viên, các bản sao có thể nằm trong:

- Request/response logs, caches và backup;
- Vector database, embeddings và search index;
- Training/fine-tuning datasets;
- Tập kiểm thử chất lượng, đánh giá mô hình hoặc bộ dữ liệu con;
- Artifacts/model checkpoints;
- Các subprocessor cung cấp compute, giám sát, lưu trữ;
- Bản trích xuất trong notebook, experiment tracking và object storage.

### 28.1. Những câu hỏi buộc phải làm rõ

1. Vendor **có được phép dùng dữ liệu cho huấn luyện** hay chỉ xử lý inference theo chỉ dẫn?
2. Data classes nào đã chuyển, ở region/subprocessor nào?
3. Có record-level provenance và khả năng tìm/xóa dữ liệu trong dataset không?
4. Có thể xóa prompt, vector, feature, fine-tuning input và logs theo phạm vi nào?
5. **Model artifact** có còn biểu hiện/tiết lộ thông tin cá nhân không, và biện pháp nào khả thi để xử lý?
6. Vendor có cung cấp chứng cứ kiểm tra được thay vì tuyên bố “AI tự quên” không?
7. Nếu không thể hoàn nguyên tác động của training, các giới hạn kỹ thuật, rủi ro và nghĩa vụ pháp lý đã được xác định chưa?
8. Có ngừng pipeline ingestion và API key trước khi được gửi thêm dữ liệu không?

**Không hứa có thể xóa ảnh hưởng của một bản ghi khỏi mọi mô hình chỉ bằng xóa tệp đầu vào.** Cần thẩm định phương pháp, phạm vi, model version, tính tái nhận diện và biện pháp phù hợp theo luật/quan hệ thực.

## 29. Bằng chứng hoàn trả và xóa: đo theo phạm vi, không theo lời khẳng định

Một “certificate of deletion” có thể hữu ích, nhưng giá trị tùy **scope, người ký, phương pháp, thời gian và tính xác minh**.

| Bằng chứng | Cho biết điều gì | Không thay thế |
| --- | --- | --- |
| Documented controller instruction | Ai quyết định trả/xóa và phạm vi | Bằng chứng đã thực thi |
| Return manifest | Dataset/file/schema/count/digest | Dữ liệu được import đúng |
| Recipient ACK | Đích nhận và xác minh từng giai đoạn | Bản sao vendor đã xóa |
| Import/reconciliation report | Đúng số lượng/quan hệ và version | Phần giữ lại tại vendor |
| Revocation evidence | Key/account/connector đã bị vô hiệu | Sao chép cũ hoặc backup |
| Deletion job evidence | Thực thi từng store và kết quả | Chứng minh toàn bộ subprocessor đã xử lý |
| Subprocessor attestations | Trạng thái xử lý ở nhà cung cấp phụ | Độc lập toàn bộ nếu scope thiếu |
| Backup lifecycle evidence | Snapshot/expiry/restore controls | Thực hiện xóa dữ liệu active |
| Exception register | Phần còn giữ, lý do, hạn, owner | Quyền giữ tự động hợp pháp |
| Audit/inspection result | Đánh giá độc lập/phù hợp hợp đồng | Cam kết không còn rủi ro |
| Closure report | Tổng hợp đầy đủ trạng thái | Quyền chủ thể tiếp tục phát sinh sau đó |

### 29.1. Cấu trúc một xác nhận xóa cần thiết

- Legal entity và vai trò thực hiện;
- Contract/processing activity/purpose IDs;
- Tenant và nhóm chủ thể, dataset/field/đích;
- Phương thức và thời điểm xử lý;
- Phạm vi bản sao (active, search, cache, vendor, backup);
- Kết quả đã xác minh và phương pháp kiểm tra;
- Ngoại lệ retention hợp lệ theo luật hoặc tình trạng chưa hoàn tất;
- Thời hạn/biện pháp cô lập đối với ngoại lệ;
- Người có thẩm quyền xác nhận, kênh liên hệ và điều kiện audit;
- Không để dữ liệu cá nhân chi tiết ngoài cần thiết trong bản xác nhận.

**Một văn bản “mọi dữ liệu đã bị xóa” nhưng thực tế còn snapshot không được nêu là chưa đủ trung thực**. Ngược lại, không yêu cầu vendor gửi các bản ghi đã xóa làm “bằng chứng” nếu gây tạo bản sao trái mục đích.

## 30. State machine cho một kế hoạch offboarding

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Reviewed: Vai trò / purpose / data map được kiểm
    Proposed --> Blocked: Thiếu quyền / không hợp lệ
    Reviewed --> InstructionIssued: Chỉ dẫn được phê duyệt
    InstructionIssued --> TransferRunning: Kênh và scope đã xác minh
    InstructionIssued --> DeletionRunning: Chọn xóa, không cần trả
    TransferRunning --> TransferValidated: Import/reconciliation PASS
    TransferRunning --> Partial: Thiếu hoặc lỗi
    TransferValidated --> DeletionRunning: Xử lý bản sao cũ
    DeletionRunning --> Partial: Có đích chưa hoàn tất
    Partial --> TransferRunning: Bổ sung dữ liệu đúng scope
    Partial --> DeletionRunning: Khắc phục nhánh xóa
    DeletionRunning --> EvidenceReview: Kết quả đã đối soát
    EvidenceReview --> Closed: Không còn nghĩa vụ chưa xử lý hoặc phần dư đã được quản trị đúng
    EvidenceReview --> Partial: Bằng chứng chưa đạt
    Blocked --> Reviewed: Khắc phục điều kiện
    Closed --> [*]
```

**Không nên có một trạng thái DONE ngay sau `ExportComplete`.** Hệ thống cần phản ánh riêng việc nhận dữ liệu ở đích, tính đầy đủ, phần xóa, subprocessor, ngoại lệ backup và trạng thái quyền chủ thể.

### 30.1. Trạng thái kỹ thuật không thay thế thẩm quyền

Một workflow có thể tự động chuyển từ `TransferValidated` sang `DeletionRunning` nếu controller đã có **chỉ dẫn hợp lệ được ghi trước và điều kiện nghiệm thu cụ thể**. Không cho kỹ sư tự đổi `approvalStatus=true` trong payload rồi chạy xóa khi chưa được phép.

## 31. Bản ghi audit và bằng chứng tối thiểu

```yaml
exitCaseId: EXIT-LEARNING-CRM-2026-DEMO
contract:
  id: DPA-DEMO-001
  processingRole: processor
  controllerRef: school-A-controller
scope:
  tenantRef: school-A
  datasetRefs: [learners, enrollments, course_grades]
  purposeRefs: [course_delivery]
instruction:
  controllerAuthorizationRef: INSTRUCTION-VERIFY-SERVER-SIDE
  choice: return_then_delete
  status: pending_real_approval
handover:
  snapshotVersion: not_set
  schemaContractRef: RETURN-SCHEMA-V4
  manifestRef: not_set
  verifiedRecipientRef: not_set
  transferState: not_started
  importValidationState: not_started
deletion:
  activeCopies: pending
  cachedCopies: pending
  analyticsCopies: pending
  subprocessors: pending
  backups: review_required
  exceptionRegisterRef: EXIT-EXCEPTION-REGISTER
rights:
  openRequestsRef: VERIFIED-DSAR-LEDGER
  propagationState: pending
security:
  revokePlanRef: IAM-REVOCATION-PLAN
  privilegedTransitionExpiry: not_set
governance:
  businessOwner: vendor-management
  dataOwner: learning-operations
  privacyOwner: privacy-governance
  securityOwner: security-team
  outcome: proposed_only
```

**Đây là record giả lập.** Trường `controllerAuthorizationRef` phải trỏ tới quyết định có thẩm quyền từ hệ thống quản trị, không phải giá trị do vendor/client tự điền. Các ID có thể là dữ liệu cá nhân khi có thể liên kết và cần có quyền/hạn lưu riêng.

## 32. TypeScript: cổng quyết định chuyển trạng thái offboarding

Đoạn mã sau minh họa **phần policy kỹ thuật** cho một lệnh đã được phê duyệt và cập nhật từ nguồn tin cậy. Nó không tự xác lập nghĩa vụ pháp lý, không phải mã production, và không thực hiện xóa thật.

```ts
type ExitChoice = "return_then_delete" | "delete_without_return";

type ExitInstruction = {
  caseId: string;
  sourceVendorId: string;
  controllerId: string;
  tenantId: string;
  purposeId: string;
  choice: ExitChoice;
  approvedScopeDigestRef: string;
  approved: boolean;
  expiresAtMs: number;
  policyVersion: number;
};

type ExecutionRequest = {
  caseId: string;
  authenticatedVendorId: string;
  authenticatedControllerId: string;
  tenantId: string;
  purposeId: string;
  requestedOperation: "export" | "delete";
  scopeDigestRef: string;
};

type TrustedImportReceipt = {
  caseId: string;
  scopeDigestRef: string;
  status: "verified" | "pending" | "failed";
};

type ExitDecision =
  | { allow: true; policyVersion: number }
  | { allow: false; reason: string };

function canExecuteExitStep(
  instruction: ExitInstruction,
  request: ExecutionRequest,
  receipt: TrustedImportReceipt | null,
  nowMs: number,
): ExitDecision {
  if (!instruction.approved || nowMs >= instruction.expiresAtMs) {
    return { allow: false, reason: "instruction_inactive" };
  }
  if (request.caseId !== instruction.caseId) {
    return { allow: false, reason: "case_mismatch" };
  }
  if (
    request.authenticatedVendorId !== instruction.sourceVendorId ||
    request.authenticatedControllerId !== instruction.controllerId
  ) {
    return { allow: false, reason: "principal_mismatch" };
  }
  if (request.tenantId !== instruction.tenantId) {
    return { allow: false, reason: "tenant_mismatch" };
  }
  if (request.purposeId !== instruction.purposeId) {
    return { allow: false, reason: "purpose_mismatch" };
  }
  if (
    !request.scopeDigestRef ||
    request.scopeDigestRef !== instruction.approvedScopeDigestRef
  ) {
    return { allow: false, reason: "scope_not_bound" };
  }
  if (request.requestedOperation === "export") {
    return instruction.choice === "return_then_delete"
      ? { allow: true, policyVersion: instruction.policyVersion }
      : { allow: false, reason: "export_not_authorized" };
  }
  if (
    instruction.choice === "return_then_delete" &&
    (!receipt ||
      receipt.caseId !== instruction.caseId ||
      receipt.scopeDigestRef !== instruction.approvedScopeDigestRef ||
      receipt.status !== "verified")
  ) {
    return { allow: false, reason: "return_not_verified" };
  }
  return { allow: true, policyVersion: instruction.policyVersion };
}
```

### 32.1. Các giới hạn bảo mật cần bổ sung

- `approvedScopeDigestRef` được đặt trong **chỉ dẫn tin cậy** và phải lấy từ registry phía server hoặc chữ ký đã xác minh; không được đọc lại từ payload bên gọi. `scopeDigestRef` của request chỉ là giá trị cần đối chiếu, không tự mang quyền.
- `TrustedImportReceipt` phải lấy từ **nguồn kiểm chứng độc lập phía server**, không từ JSON do caller tự gửi. Đảm bảo trạng thái `verified` có nghĩa import/UAT đủ phạm vi thật, thay vì chỉ nhận đủ bytes.
- `approved`, `controllerId`, `tenantId`, `expiresAtMs` phải là thông tin tin cậy có version, không từ payload tự khai.
- `canExecuteExitStep` chỉ kiểm tra quyết định mẫu cho một scope; **không xác nhận** trường hợp pháp lý phải lưu, các dòng dịch vụ còn mở hoặc DSAR chưa hoàn tất.
- Một lệnh xóa cần giới hạn **đúng dataset, tenant, row IDs, destinations và phiên bản**, chống replay và bảo vệ idempotency.
- Việc đáp ứng `return_then_delete` **không tự xóa dữ liệu**: còn phải kiểm tra thực thi và bản sao/subprocessor.
- Nếu vendor độc lập quyết định mục đích cho một dữ liệu riêng, cần workflow và căn cứ khác; không dùng hàm này để cưỡng chế mọi dataset của vendor.
- Không lấy hash của tập dễ đoán làm bằng chứng độc lập nếu không bảo vệ manifest/scope registry.
- Worker phải re-check policy và trạng thái quyền ở **điểm thực hiện**, không dùng mã approval cũ từ queue như giấy phép vĩnh viễn.

### 32.2. Những trường hợp cần chặn

1. Một tenant khác được gắn vào export.
2. Người gửi giả danh vendor đã được duyệt.
3. Chọn xóa nhưng đối tác yêu cầu export thêm vì mục đích mới.
4. Vendor yêu cầu xóa ngay khi import chưa xác minh đối với lựa chọn trả rồi xóa.
5. Job hết hạn hoặc controller thu hồi chỉ dẫn.
6. Scope/batch thay đổi sau khi được duyệt.
7. Chưa phân loại dữ liệu thuộc nghĩa vụ lưu riêng.
8. Subprocessor chưa nhận chỉ dẫn phù hợp nhưng workflow muốn đóng.
9. Vendor còn connector phát dữ liệu sau ngày ngừng.
10. Có DSAR đang xử lý mà chuyển trạng thái không điều phối.

## 33. Vitest minh họa: kiểm tra điều kiện trước hoàn trả/xóa

Ví dụ kiểm thử cùng các kiểu trong mục trước. Các tình huống dùng **dữ liệu giả**, không có thao tác lên nhà cung cấp hay database thật.

```ts
import { describe, expect, it } from "vitest";

const instruction: ExitInstruction = {
  caseId: "EXIT-001",
  sourceVendorId: "vendor-old",
  controllerId: "school-A-controller",
  tenantId: "school-A",
  purposeId: "course_delivery",
  choice: "return_then_delete",
  approvedScopeDigestRef: "approved-scope-demo",
  approved: true,
  expiresAtMs: 2000000000000,
  policyVersion: 4,
};

const exportRequest: ExecutionRequest = {
  caseId: "EXIT-001",
  authenticatedVendorId: "vendor-old",
  authenticatedControllerId: "school-A-controller",
  tenantId: "school-A",
  purposeId: "course_delivery",
  requestedOperation: "export",
  scopeDigestRef: "approved-scope-demo",
};

const receipt: TrustedImportReceipt = {
  caseId: "EXIT-001",
  scopeDigestRef: "approved-scope-demo",
  status: "verified",
};

const nowMs = 1900000000000;

describe("vendor exit execution gate", () => {
  it("allows scoped return under a valid instruction", () => {
    expect(
      canExecuteExitStep(instruction, exportRequest, null, nowMs),
    ).toEqual({ allow: true, policyVersion: 4 });
  });

  it("does not delete before verified return when required", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, requestedOperation: "delete" },
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "return_not_verified" });
  });

  it("allows scoped deletion only with trusted receipt", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, requestedOperation: "delete" },
        receipt,
        nowMs,
      ),
    ).toEqual({ allow: true, policyVersion: 4 });
  });

  it("denies another tenant even if source is valid", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, tenantId: "school-B" },
        receipt,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "tenant_mismatch" });
  });

  it("denies changed scope and invalid approval", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, scopeDigestRef: "unapproved-batch" },
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "scope_not_bound" });

    expect(
      canExecuteExitStep(
        { ...instruction, approved: false },
        exportRequest,
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "instruction_inactive" });
  });

  it("denies use of a wrong vendor identity", () => {
    expect(
      canExecuteExitStep(
        instruction,
        { ...exportRequest, authenticatedVendorId: "another-vendor" },
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "principal_mismatch" });
  });

  it("denies export if documented choice was delete only", () => {
    expect(
      canExecuteExitStep(
        { ...instruction, choice: "delete_without_return" },
        exportRequest,
        null,
        nowMs,
      ),
    ).toEqual({ allow: false, reason: "export_not_authorized" });
  });

  it("denies an expired exit instruction", () => {
    expect(
      canExecuteExitStep(
        instruction,
        exportRequest,
        null,
        instruction.expiresAtMs,
      ),
    ).toEqual({ allow: false, reason: "instruction_inactive" });
  });
});
```

**Lưu ý:** Các ví dụ chưa được chạy trong repository. Trong production, phải có **server-side authorization**, chứng cứ quyết định từ controller, token thực thi có hạn và scope, bảo vệ job queue khỏi giả mạo/replay, kiểm tra từng record, xác thực trạng thái import từ nguồn tin cậy và thực thi xóa tại đích đúng quyền. Test logic trên không thay thế test API, database, cloud, subprocessor và restore.

## 34. SQL và quy trình đối soát dữ liệu hoàn trả

**Không dùng một truy vấn tổng số hàng** làm chứng cứ hoàn trả đủ. Cần phân vùng theo tenant/dataset và phiên bản, đồng thời kiểm tra các liên kết học viên–khóa–điểm.

### 34.1. Ví dụ truy vấn đối soát theo scope

```sql
-- Query minh họa trên kho được phép, dùng biến backend tin cậy.
-- Không trả về hồ sơ cá nhân cho người chỉ có quyền xem thống kê.
SELECT
    e.tenant_id,
    e.course_id,
    COUNT(*) AS enrollment_rows,
    COUNT(DISTINCT e.learner_ref) AS distinct_learners,
    MIN(e.updated_at) AS oldest_update,
    MAX(e.updated_at) AS latest_update
FROM migration_validated.enrollments AS e
WHERE e.tenant_id = :authorized_tenant_id
  AND e.export_batch_id = :approved_batch_id
GROUP BY e.tenant_id, e.course_id;
```

So sánh với thống kê nguồn tạo **trong cùng snapshot/version và tiêu chí đếm**. Số enrollment không bằng số người học duy nhất nếu một người đăng ký nhiều khóa. Kết quả 100% row count có thể vẫn sai khi dữ liệu bị hoán đổi người, thiếu attachment hoặc cập nhật consent mới nhất chưa được áp dụng.

### 34.2. Đối soát không tạo thêm kho PII

Ưu tiên checksum/manifest về dữ liệu thực đã được bảo vệ, các metric theo scope, ID record giả/được mã hóa tham chiếu có kiểm soát và **sample UAT được phép**. Không gửi CSV đầy đủ đến Slack/ticket để “đối chiếu thủ công”. Những bản tạm hoặc hash của tập dễ đoán cũng cần retention và quyền.

### 34.3. Tránh xóa trước khi đối soát đạt

Nếu chọn `return_then_delete`, chỉ dẫn thực thi có thể chờ **acceptance gate**: dataset có thể nhập, row/relationship phù hợp, trạng thái quyền được chuyển, người nhận được xác minh và các lỗi còn mở được phân loại. Gate này **không tự kéo dài vô hạn việc xử lý tại vendor cũ**; phải có mốc/escalation khi import lỗi và tuân thủ nghĩa vụ hợp đồng/pháp luật.

## 35. Kế hoạch khẩn cấp khi vendor mất khả năng hợp tác

Offboarding bình thường giả định vendor còn hoạt động. Thực tế có thể xảy ra:

- Vendor bị phá sản, sáp nhập hoặc dừng hạ tầng;
- Tài khoản bị khóa do tranh chấp hóa đơn;
- Sự cố ransomware khiến export không an toàn;
- Người phụ trách vendor rời công ty, mất quyền vào dữ liệu;
- Dữ liệu đã được giao cho subprocessor mà không thể liên lạc trực tiếp;
- Nhà cung cấp ngừng hỗ trợ định dạng dữ liệu cũ;
- Dữ liệu bị mã hóa bằng khóa chỉ vendor quản lý;
- Vendor từ chối cung cấp chứng cứ xóa.

### 35.1. Tính sẵn sàng từ trước

Tại giai đoạn ký/gia hạn nên xác định:

1. **Periodic scoped export** hoặc cơ chế backup có quyền và điều kiện phù hợp để không bị khóa dữ liệu.
2. Định dạng có tài liệu, manifest, khả năng import độc lập và khóa giải mã.
3. Người liên hệ escalation, bên thay thế, access rights và time window.
4. Nếu có escrow, phân loại rõ **nguồn, khóa, phần mềm và quyền được phép giải ngân**, tránh escrow tự tạo rủi ro privacy.
5. Phương án duy trì dịch vụ cốt lõi khi kết nối vendor bị cắt.
6. Kịch bản ứng phó sự cố/vi phạm dữ liệu, preservation có căn cứ và revocation.
7. Biện pháp đối soát subprocessor khi primary vendor không còn đáp ứng.
8. Kế hoạch xử lý dữ liệu còn thiếu, không tự bịa trạng thái “đã xóa” khi không xác minh được.

### 35.2. Trạng thái “không thể kiểm chứng”

Nếu không còn khả năng xác minh xóa bản sao phía vendor, cần ghi **UNVERIFIED/PARTIAL**, dữ liệu và đích bị ảnh hưởng, nỗ lực/biện pháp đã thực hiện, đánh giá rủi ro, nghĩa vụ thông báo theo luật và owner tiếp tục xử lý. **Không xóa trạng thái chưa chắc chắn bằng cách đổi ticket thành CLOSED**.

## 36. Ma trận kiểm thử toàn bộ vòng đời kết thúc hợp tác

Bộ kiểm thử nên dùng **dữ liệu tổng hợp/giả lập**, ít nhất hai tenant và nhiều mục đích. Các ca **EXIT-01 đến EXIT-80** nhằm phát hiện cả việc thiếu hoàn trả lẫn dữ liệu/bản sao tiếp tục tồn tại ngoài phạm vi.

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| EXIT-01 | Hết hợp đồng nhưng CRM vẫn nhận contact mới | Connector bị ngừng theo phạm vi và mốc |
| EXIT-02 | Vendor báo tài khoản đóng, DB vẫn còn bản sao | Chưa công nhận deletion completed |
| EXIT-03 | Processor được yêu cầu trả dữ liệu nhưng tự chọn chỉ xóa | Chặn sai chỉ dẫn, xử lý theo lựa chọn hợp lệ |
| EXIT-04 | Controller muốn xóa nhưng vendor cứ giữ “để phân tích” | Không lấy lợi ích thương mại làm ngoại lệ |
| EXIT-05 | Hai controller độc lập bị xử lý như controller–processor | Phân vai lại, không áp lệnh sai mô hình |
| EXIT-06 | SaaS vừa có dữ liệu processor vừa có billing data riêng | Tách mục đích/vai trò/retention mỗi dataset |
| EXIT-07 | Một trường rời nền tảng, trường khác vẫn hoạt động | Không trả/xóa chéo tenant |
| EXIT-08 | Exit instruction không có chủ thể phê duyệt | Không thực thi thao tác quan trọng |
| EXIT-09 | Vendor tự gửi `approved=true` | Không công nhận quyền từ payload không tin cậy |
| EXIT-10 | Scope đổi sau khi controller đã duyệt | Digest/version guard từ chối |
| EXIT-11 | Export được chuyển đến endpoint bên thứ ba mới | Recipient review và kênh xác thực chặn |
| EXIT-12 | File export qua plaintext HTTP | Bảo mật đường truyền theo policy fail |
| EXIT-13 | TLS certificate sai hostname | Client không bỏ qua xác minh certificate |
| EXIT-14 | SFTP host key đổi bất thường | Kiểm tra lại identity ngoài băng |
| EXIT-15 | Signed URL hết hạn nhưng bucket vẫn giữ file | Object retention/cleanup tiếp tục |
| EXIT-16 | Link bearer được forward cho người khác | Portal auth/recipient scoping khi cần |
| EXIT-17 | JSON export tự thêm trường sức khỏe mới | Field allowlist chặn |
| EXIT-18 | Một batch chứa ID học viên của tenant khác | Query/validator từng record fail |
| EXIT-19 | File CSV có công thức khi mở bằng spreadsheet | Format-specific sanitization/test fail |
| EXIT-20 | XLSX có hidden sheet còn dữ liệu người khác | Không phát hành file chưa làm sạch |
| EXIT-21 | PDF báo cáo chỉ che ID bằng hình chữ nhật | Redaction validation fail |
| EXIT-22 | ZIP giải nén có path traversal hoặc bomb | Sandbox/quota từ chối |
| EXIT-23 | Export chỉ có contacts, thiếu attachments đã duyệt | Reconciliation nêu dataset thiếu |
| EXIT-24 | Điểm đã sửa bị ghi thành điểm cũ | Version/source-of-truth check fail |
| EXIT-25 | Học viên có hai enrollment nhưng count distinct không đúng | Phân biệt row và người duy nhất |
| EXIT-26 | Ngày tháng bị đảo vùng giờ | Schema/precision/timezone validation fail |
| EXIT-27 | Mã học viên mất số 0 đầu | Bảo toàn khóa dạng text |
| EXIT-28 | Chứng chỉ không còn tham chiếu người học sau import | Referential-integrity check fail |
| EXIT-29 | Dữ liệu của trẻ em bị export sang recipient không được duyệt | Data class/recipient gate chặn |
| EXIT-30 | Snapshot trả đủ, delta cập nhật cuối kỳ bị thiếu | Không nghiệm thu trước delta reconciliation |
| EXIT-31 | Import được HTTP 200 nhưng schema chưa kiểm | Không đánh dấu returned verified |
| EXIT-32 | Vendor báo đã gửi file nhưng destination chưa nhận | Chưa xác minh transfer |
| EXIT-33 | Digest của file và manifest không khớp | Từ chối/điều tra toàn vẹn |
| EXIT-34 | Chữ ký số đúng nhưng không phủ file phụ | Kiểm tra phạm vi chữ ký/manifest |
| EXIT-35 | Job export chạy lại với version/recipient mới | Recheck và idempotency chặn |
| EXIT-36 | Vendor tự xóa nguồn trước khi controller nghiệm thu return | Guard và xử lý breach/exception |
| EXIT-37 | Bộ lọc export thiếu trường consent đã phê duyệt | Data contract/rights validation fail |
| EXIT-38 | Consent vừa bị rút nhưng vendor mới dùng snapshot cũ | Rights/version check tại điểm sử dụng |
| EXIT-39 | Chỉnh sửa điểm ở vendor cũ không chuyển sang mới | Correction sync/reconciliation |
| EXIT-40 | Yêu cầu truy cập đang mở khi hợp đồng chấm dứt | Handoff có owner, scope, deadline |
| EXIT-41 | Học viên yêu cầu xóa, processor chỉ xác nhận đã nhận | Không tuyên bố xóa xong |
| EXIT-42 | Một bài nhóm chứa nội dung nhiều người | Không xóa/xuất trái phạm vi người khác |
| EXIT-43 | Legal hold hợp lệ cho tập nhỏ nhưng vendor giữ cả tenant | Thu hẹp exception theo đối tượng |
| EXIT-44 | Hết hạn retention, data exception không được rà lại | Trigger xử lý đúng hạn |
| EXIT-45 | DB active đã xóa nhưng search index còn | Reconciliation chưa hoàn tất |
| EXIT-46 | File tạm vẫn nằm trong laptop nhân viên vendor | Device/offboarding controls xử lý |
| EXIT-47 | DLQ giữ payload trong nhiều tháng không có lý do | TTL/ACL audit fail |
| EXIT-48 | Analytics/feature store còn profile cá nhân | Xử lý tiếp theo provenance và scope |
| EXIT-49 | Vector index còn dữ liệu được yêu cầu xử lý | Rights/technical limitation review |
| EXIT-50 | AI vendor nói “đã untrain” không có mô tả phương pháp | Yêu cầu bằng chứng/giới hạn kỹ thuật |
| EXIT-51 | Subprocessor email còn danh bạ sau vendor chính chấm dứt | Flow-down/attestation và đối soát |
| EXIT-52 | Vendor dùng thêm subprocessor chưa kê khai | Inventory/contract review và xử lý |
| EXIT-53 | Backup immutable chưa tới kỳ rotation | Có plan retention/isolation/restore guard phù hợp |
| EXIT-54 | Backup restore làm hồi sinh dữ liệu đã xóa | Reapply rights trước serving |
| EXIT-55 | Cryptographic erase xóa khóa chung nhiều tenant | Không cho hủy ảnh hưởng dữ liệu ngoài scope |
| EXIT-56 | Khóa đã bị xóa nhưng plaintext log vẫn còn | Không coi cryptographic erase là đủ |
| EXIT-57 | API key vendor vẫn truy cập được sau cutover | Final credential revoke test fail |
| EXIT-58 | Refresh token còn hiệu lực sau xóa user | Revoke OAuth grant/session |
| EXIT-59 | Webhook cũ vẫn gửi data sau ngày dừng | Subscription/endpoints bị tắt |
| EXIT-60 | Topic ACL vẫn cho vendor cũ subscribe | Broker permissions phải thu hồi |
| EXIT-61 | Vendor bị ngừng tài khoản trước khi lấy export | Exit windows/fallback được kích hoạt |
| EXIT-62 | Nhà cung cấp mới không đọc được định dạng độc quyền | Import test/UAT fail trước cutover |
| EXIT-63 | Một người có hai ID ở nguồn khác nhau | Identity mapping theo scope, không merge ẩu |
| EXIT-64 | Học viên bị nhập nhầm sang trường khác | Cross-tenant correction và audit |
| EXIT-65 | File export/manifest chứa API token hoặc bí mật | Secret minimization/security scan fail |
| EXIT-66 | Log audit lưu toàn bộ CSV “làm chứng cứ” | Audit minimization fail |
| EXIT-67 | Ticket vendor xóa không có dataset/tenant cụ thể | Chưa đủ chứng cứ cho phạm vi |
| EXIT-68 | Signed deletion certificate do người không có thẩm quyền | Xác minh người ký và scope |
| EXIT-69 | Deletion job hoàn thành một store, subprocessor chưa trả lời | Workflow PARTIAL, không CLOSED |
| EXIT-70 | Vendor giữ dữ liệu vì “có thể dùng bán hàng sau” | Không chấp nhận mục đích mới mặc định |
| EXIT-71 | Backup đủ hạn nhưng không chạy rotation | Alert/cleanup/owner và evidence |
| EXIT-72 | Rights request đến sau ngày chấm dứt nhưng dữ liệu còn giữ hợp lệ | Vẫn có kênh phối hợp/thực hiện quyền khi áp dụng |
| EXIT-73 | Vendor mới nhận cả dữ liệu ngoài mục đích | Recipient minimization kiểm tra lại |
| EXIT-74 | Một loại dữ liệu có nghĩa vụ lưu, loại khác phải xóa | Phân loại theo purpose/retention riêng |
| EXIT-75 | Phí export cao gây trì hoãn không có phương án | Escalation theo hợp đồng/luật và continuity |
| EXIT-76 | Hợp đồng hết nhưng có sự cố dữ liệu đang điều tra | Preservation có căn cứ, không xóa chứng cứ trái quy trình |
| EXIT-77 | Vendor không hợp tác hoặc mất khả năng thanh toán | Trạng thái UNVERIFIED, contingency và risk response |
| EXIT-78 | Bộ kiểm thử đơn vị PASS nhưng storage share public | Runtime/object ACL test fail |
| EXIT-79 | DSAR đã đánh dấu completed trước khi hết pending branch | Case reconciliation chặn |
| EXIT-80 | Chứng cứ return/xóa đầy đủ nhưng quyền tạm vẫn còn | Không close trước khi revoked/exception documented |

### 36.1. Khung test case chuẩn

Mỗi test có: **initial role/purpose/tenant/data class, trạng thái hợp đồng, controller instruction, scope version, kỳ vọng, điều kiện retention, tác vụ, các sink, bằng chứng thực tế và người xử lý lỗi**. Dùng dữ liệu giả; khi kiểm thử hệ thống production phải có phê duyệt/scope phù hợp. **Một test `delete=success` của một bảng không thay thế test subprocessor, object versions, backup và DSAR**.

## 37. Case study: chuyển hệ thống hỗ trợ và CRM của trường học

### 37.1. Bối cảnh

Nền tảng A hỗ trợ ba trường X, Y, Z qua nhà cung cấp CRM cũ V. V được thuê để vận hành ticket và gửi email dịch vụ; email marketing có quy trình lựa chọn riêng. Dữ liệu từng được lưu:

- `contacts`: ID, email, số điện thoại;
- `enrollments`: mã khóa, tiến độ;
- `support_tickets`: nội dung và attachment;
- `email_events`: delivery và trạng thái chọn nhận;
- `customer_properties`: segment, ghi chú và một số dữ liệu dẫn xuất;
- `crm_exports`: báo cáo CSV do Support tải;
- `provider_logs`: request/response, account audit;
- `subprocessor_mail`: dispatch log/danh sách liên hệ;
- `backup_snapshots`: phiên bản định kỳ tại vendor.

Trường X ngừng dùng dịch vụ V, Y và Z vẫn dùng. A muốn chuyển hoạt động của X sang nhà cung cấp N mà không gián đoạn hỗ trợ và không tạo bản sao dữ liệu trái mục đích.

### 37.2. Yêu cầu phân loại

| Luồng/dữ liệu | Hành động gợi ý để đánh giá | Cảnh báo |
| --- | --- | --- |
| Contact của X | Trả cho bên có thẩm quyền, xác minh trạng thái mới | Không gửi kèm Y/Z |
| Ticket X | Trả đúng scope, kiểm tra tệp nhiều người và nhạy cảm | Không gửi log debug thừa |
| Email service preference | Chuyển lựa chọn có version, không reset | Không bật tiếp thị mặc định |
| Email marketing riêng | Review mục đích/điều kiện cho vendor mới | Không tự dùng consent cũ ngoài phạm vi |
| CRM feature derived | Phân loại có còn liên kết người không | Không mặc định ẩn danh |
| Contact Y/Z | Không đổi/sửa/xóa | Tránh shared account/backup hủy chéo |
| Backup chung V | Rà cách tách scope và retention có kiểm soát | Không hứa xóa ngay mọi snapshot |
| Vendor billing độc lập | Đánh giá vai trò và nghĩa vụ riêng | Không áp nhãn processor cho mọi dòng |
| DSAR của học viên X đang mở | Điều phối V và N cho đúng dữ liệu | Không để lạc ticket khi chuyển |
| Subprocessor email | Chấm dứt luồng X theo hợp đồng và vai trò | Phối hợp evidence |

### 37.3. Quy trình cải tiến

**Bước A — thiết lập phạm vi.** Business Owner lập `EXIT-X-2026`, Privacy/Legal xác định vai trò V cho từng hoạt động, Data Owner phê duyệt danh mục dữ liệu và ngoại lệ có căn cứ. Không tự lấy quyền toàn bộ DB vì account của V được share giữa ba trường.

**Bước B — chọn dữ liệu và kênh.** Nhóm kỹ thuật thiết kế export theo `tenant=X` và field whitelist, kèm các relation keys, schema version, attachment digests, watermark. Recipient của N được xác thực, contract xử lý và location/region được đánh giá khi liên quan.

**Bước C — thử chuyển và đối soát.** Trên dữ liệu giả, kiểm thử import ticket, tình trạng consent, email suppression, sửa/đính chính, bài nhóm và mapping ID. Trong lần chạy được phép, xuất snapshot, sau đó delta; không xóa V trước khi nghiệm thu dữ liệu N nếu chỉ dẫn yêu cầu trả rồi xóa.

**Bước D — cutover và ngăn dòng mới.** Tắt luồng `X → V`, bật `X → N` sau khi đủ điều kiện; không đụng Y/Z. Revoke key/consumer/role của X tại V theo thẩm quyền; giữ support quyền tạm đúng hạn nếu còn công việc chuyển tiếp hợp lệ.

**Bước E — xử lý bản cũ.** V thực hiện các bước trong chỉ dẫn trả/xóa, phối hợp subprocessor, cache, log, export và backup. Nếu snapshot chung Y/Z không thể xóa chọn lọc, cần đánh giá biện pháp giữ hạn chế, retention và restore guards chứ không xóa sạch snapshot gây mất Y/Z.

**Bước F — đóng việc dựa trên bằng chứng.** Có manifest, import report, trạng thái DSAR, IAM revoke, deletion/exception register và xác nhận từ V/subprocessor. Ticket có thể ở trạng thái **PARTIAL/EXCEPTION_MANAGED** nếu phần dư chưa được xử lý theo điều kiện; không nói “đã xóa mọi dữ liệu” khi không xác minh được.

### 37.4. Điều kiện chấp nhận

1. Không có bản ghi Y/Z trong gói X hoặc ở đích N.
2. Những tài liệu, ticket, chứng cứ quyền cần thiết có thể dùng đúng nghĩa.
3. Không khôi phục đồng ý nhận marketing đã rút.
4. File export không chứa thêm ghi chú sức khỏe hoặc dữ liệu ngoài scope.
5. Kết quả import và quyền chủ thể được đối soát theo snapshot + delta.
6. Subprocessor và backups có kế hoạch xử lý, người chịu trách nhiệm và hạn theo điều kiện.
7. Không còn connector đang gửi dữ liệu X sang V sau cutover.
8. Những ngoại lệ giữ lại có căn cứ và bị hạn chế quyền/mục đích.
9. Báo cáo kết quả nói rõ đã hoàn thành và những hạng mục chưa được kiểm chứng.
10. Những mô hình/hệ thống AI/analytics đã từng dùng dữ liệu được kiểm tra riêng.

## 38. KPI và bằng chứng vận hành

| KPI/đầu ra | Cách hiểu phù hợp | Điều cần tránh |
| --- | --- | --- |
| % datasets inventoried | Những nhóm dữ liệu đã có nguồn/đích/owner | Nhầm catalog chỉ gồm DB chính |
| % exports schema-validated | File đáp ứng data contract | Không bảo đảm hợp lệ pháp lý |
| % return packages reconciled | Dữ liệu được nhận/nhập đúng scope | Không tự bằng % đã xóa vendor |
| % downstream destinations accounted | Có tình trạng ở mọi đích đã biết | Không tự tuyên bố không còn đích lạ |
| % privileged access revoked | IAM/keys/tokens đã thu hồi | Token/session stale cần test runtime |
| % DSAR handoffs resolved | Quyền chủ thể không bị bỏ quên | Ticket đóng không có evidence |
| % deletion scopes verified | Tập dữ liệu đã có bằng chứng xử lý | Không gộp pending backup vào verified |
| Open retention exceptions | Phần giữ lại có lý do/expiry/owner | Không để “permanent until further notice” |
| Data age in staging | Bản tạm có TTL/cleanup | Không sao chép bản để lưu KPI |
| Number of unresolved mismatches | Số row/relationship/attachment sai | Không chữa bằng sửa tay thiếu audit |
| Vendor response/ack quality | Nguồn cung cấp chứng cứ và thẩm quyền | Đếm HTTP 200 thành completion |
| Restore drill effectiveness | Rights state không bị đảo sau restore | Chỉ test restore file có tồn tại |

**Một KPI 100% “data deleted” không đáng tin nếu denominator bỏ qua subprocessor, export, backup và log.** Cần định nghĩa rõ phạm vi tính, bằng chứng và điều chưa biết.

## 39. Phản mẫu và cách thay thế

| Phản mẫu | Hậu quả | Thay bằng |
| --- | --- | --- |
| “Cancel subscription là xóa xong” | Dữ liệu còn ở backend/bản sao | End-to-end exit workflow |
| “Vendor là processor trong mọi hoạt động” | Xóa nhầm/giữ sai theo vai trò | Phân vai theo mục đích |
| “Không cần exit clause, để đến ngày cuối” | Vendor lock-in, mất dữ liệu | Định dạng và rehearsal từ lúc ký |
| “Trả CSV tức hoàn trả đầy đủ” | Thiếu quan hệ/attachment/version | Data contract + reconciliation |
| “Đếm row bằng nhau là đủ” | Hoán đổi người/trạng thái cũ | Referential/quality/rights checks |
| “Controller không nhận thì cứ xóa” | Mất dữ liệu hợp lệ | Theo đúng lựa chọn và workflow |
| “Trả rồi giữ bản sao phục vụ quảng cáo” | Vượt mục đích/điều kiện | Xóa/giới hạn theo DPA/luật |
| “Legal hold cho cả database” | Giữ quá nhiều và quá lâu | Exception theo data class/scope |
| “Backup không xóa được nên giữ mãi” | Kéo dài dữ liệu vô điều kiện | Rotation, isolation, restore rights |
| “Xóa KMS key là đã xóa mọi nơi” | Plaintext/cache còn tồn tại | Sanitation scope và verification |
| “Vendor chính nói đã xóa, không hỏi subprocessor” | Bản sao phụ còn dùng | Flow-down và audit |
| “Xóa database trước khi import nghiệm thu” | Mất dịch vụ và chứng từ | Cutover acceptance gate |
| “Chỉ cần export contacts, bỏ consent evidence” | Reset trạng thái, gửi nhầm | Rights/preferences handoff |
| “Bật lại pipeline cũ để kiểm tra” | Tái phát dữ liệu đã hạn chế | Dataflow guard và test synthetic |
| “Chấm dứt thì DSAR không còn ai trả lời” | Bỏ quyền chủ thể | Case ledger và trách nhiệm rõ |
| “Đã xóa thì không cần audit” | Không giải trình được | Metadata tối thiểu có hạn |
| “Cứ copy full vendor dump vào Slack” | Phát sinh rò rỉ | Portal có xác thực và data minimization |
| “Không thấy trong UI là không còn dữ liệu” | Ẩn, cache và backup tồn tại | Data map và store-level verification |
| “Role admin cũ vẫn để dự phòng” | Tài khoản dư quyền | Scoped temporary privilege + revoke |
| “Vendor không trả lời thì đóng ticket” | Báo cáo sai, rủi ro âm thầm | UNVERIFIED, escalation và risk owner |
| “AI vendor nói đã untrain là xong” | Hiểu sai giới hạn kỹ thuật | Đánh giá artifacts, logs, scope |
| “Tài liệu chứng nhận xóa không nêu ngoại lệ” | Gây hiểu nhầm về bảo đảm | Attestation có scope và residual register |

## 40. Checklist kết thúc hợp tác và hoàn trả dữ liệu

- [ ] Xác định trigger chấm dứt và phạm vi: vendor, tenant, dataset, mục đích, dịch vụ.
- [ ] Xác minh vai trò controller/processor/subprocessor/controller độc lập cho từng hoạt động.
- [ ] Đối chiếu pháp luật và thỏa thuận, không áp một điều khoản GDPR cho mọi quan hệ.
- [ ] Có documented instruction đúng thẩm quyền để trả, xóa hoặc phối hợp.
- [ ] Kiểm tra điều khoản xuất dữ liệu, định dạng, chi phí, hạn truy cập và tranh chấp.
- [ ] Lập inventory gồm dữ liệu active, derived, log, export, cache, queue, backup, subprocessor, AI.
- [ ] Có lineage/recipient map và owner cho từng dữ liệu và nơi xử lý.
- [ ] Tách dữ liệu của tenant/đối tượng khác, không xóa hoặc gửi nhầm.
- [ ] Không dùng file dump quá rộng khi nhiệm vụ chỉ cần dataset nhỏ.
- [ ] Có contract schema/version, khóa định danh theo scope, quan hệ và attachments.
- [ ] Có nguồn/phiên bản chính xác cho consent, rút đồng ý, DSAR, hạn chế và sửa điểm.
- [ ] Có kế hoạch snapshot và delta để không mất cập nhật cuối kỳ.
- [ ] Có recipient registry, xác thực/mã hóa transfer, manifest và integrity checks phù hợp.
- [ ] Export file tạm được lưu riêng, private ACL, có TTL và chỉ đúng người tải.
- [ ] Có nghiệm thu kỹ thuật và nghiệp vụ tại đích, không dựa trên HTTP 200.
- [ ] Không xóa trước khi nghiệm thu nếu lựa chọn/điều kiện yêu cầu trả rồi xóa.
- [ ] Có quy trình xử lý dữ liệu có nghĩa vụ giữ, phạm vi hạn chế và expiry rõ.
- [ ] Có danh sách subprocessor, nghĩa vụ truyền xuống và attestation theo scope.
- [ ] Có kế hoạch xử lý backup/immutable, key và restore rights.
- [ ] Không nhầm mã hóa/xóa khóa với xóa tất cả plaintext và bản sao.
- [ ] Có chuỗi điều phối DSAR/consent/rectification giữa vendor cũ và mới.
- [ ] Có xử lý đúng dữ liệu trẻ em/nhạy cảm/người thứ ba khi liên quan.
- [ ] Có kiểm tra đặc biệt đối với AI prompt/vector/training/model logs khi từng gửi.
- [ ] Có runbook về sự cố và điều tra đang mở, không hủy chứng cứ trái điều kiện.
- [ ] Có IAM/SSO/OAuth/API key/certificate/webhook/service account revocation plan.
- [ ] Có thử phát hiện dataflow cũ vẫn phát dữ liệu sau mốc cutover.
- [ ] Có giới hạn quyền chuyển tiếp theo thời gian và đủ theo nhiệm vụ.
- [ ] Có quyền audit/đối soát chứng nhận xóa và ngoại lệ tồn tại.
- [ ] Không chứa payload nhạy cảm trong ticket, log, manifest công khai.
- [ ] Có ma trận negative tests cross-tenant, source, role, purpose, export, delete và restore.
- [ ] Có trạng thái PARTIAL/BLOCKED/UNVERIFIED, owner và hạn khắc phục.
- [ ] Báo cáo hoàn tất nêu rõ những dataset/đích đã kiểm và các phần còn dư.
- [ ] Khi kết thúc hợp đồng, quyền của chủ thể vẫn có đầu mối đáp ứng đúng luật áp dụng.

## 41. Câu hỏi tự kiểm tra và bài tập

### 41.1. Câu hỏi

1. Vì sao đóng tài khoản SaaS không chứng minh dữ liệu đã bị xóa?
2. Phân biệt hoàn trả, xóa, xóa bản sao sau hoàn trả và giữ hạn chế theo nghĩa vụ.
3. GDPR Điều 28(3)(g) áp dụng tới mối quan hệ nào và ai chọn trả/xóa?
4. Khi vendor là controller độc lập cho một hoạt động, điều gì khác đi?
5. Tại sao cần lập data map bao gồm backup và subprocessor trước khi ban hành lệnh xóa?
6. Những dữ liệu nào dễ bị bỏ sót khi chỉ export danh sách contacts?
7. Khi nào nên dùng snapshot + delta thay vì một file export tĩnh?
8. Vì sao row count bằng nhau chưa đủ xác nhận hoàn trả?
9. Tại sao consent preferences phải chuyển kèm phiên bản và mục đích?
10. Làm sao không kích hoạt lại marketing khi chuyển vendor email?
11. Vai trò của manifest, checksum, chữ ký và ACK trong bàn giao?
12. Khi nào một backup không thể xóa chọn lọc cần giới hạn sử dụng và restore guard?
13. Cryptographic erasure cần kiểm tra điều kiện nào trước khi coi là hiệu quả?
14. Vì sao một legal hold không nên bao trùm tất cả dữ liệu?
15. Tại sao quyền truy cập tạm cần còn tới khi nghiệm thu nhưng phải được thu hồi sau?
16. Những quyền nào phải thu hồi ngoài tài khoản người dùng?
17. Nếu một subprocessor chưa gửi xác nhận xóa, trạng thái ticket nên thế nào?
18. Vì sao model embedding hoặc AI artifact có thể cần rà soát sau chấm dứt?
19. Điều gì phân biệt “vendor nhận lệnh xóa” với “đã xóa theo scope”?
20. Khi vendor không trả lời và không thể kiểm chứng bản sao, có được báo hoàn tất không?
21. Vì sao không nên lưu toàn bộ dữ liệu cũ trong hồ sơ audit tuân thủ?
22. Những dữ liệu nào được giữ để đáp ứng nghĩa vụ hợp lệ và quyền truy cập bị hạn chế ra sao?
23. Ai có trách nhiệm trả lời chủ thể khi vendor đang được chuyển đổi?
24. Khác biệt giữa cutover date và deletion deadline là gì?
25. Làm sao chứng minh một tenant rời đi mà không ảnh hưởng tenant còn lại?

### 41.2. Bài tập tổng hợp

Một nền tảng học tập A dùng CRM cũ V (processor) cho trường X và Y. Dữ liệu của X gồm email, điểm, ticket, consent status, chứng chỉ, marketing segments và lịch sử sửa điểm. V dùng subprocessor E gửi email và subprocessor C lưu backup; một SDK AI bên ngoài từng nhận một số ticket. A chuẩn bị chuyển dịch vụ của X sang N, còn Y tiếp tục dùng V.

V tuyên bố:

- “Khi đóng tenant X, toàn bộ dữ liệu sẽ tự biến mất.”
- “Có thể xuất danh sách contacts CSV; lịch sử consent nằm trong bản export khác không hỗ trợ.”
- “Backup giữ theo chính sách nội bộ, không rõ hạn.”
- “Subprocessor tự chịu trách nhiệm; chúng tôi không kiểm chứng.”
- “Tài khoản admin sẽ ngừng ở T0, nhưng API key cũ có thể tiếp tục dùng tới hết quý.”
- “AI model đã học thì không thể làm gì thêm.”

**Yêu cầu người học:**

1. Phân tích **vai trò thực và nghĩa vụ** của A, V, E, C và AI vendor theo từng hoạt động.
2. Vẽ dữ liệu từ nguồn tới tất cả đích (SaaS, export, cache, log, E, C, AI).
3. Chỉ ra điểm thiếu trong DPA/exit clause và đề xuất điều khoản cụ thể.
4. Lập **ma trận return/delete/restrict/legal retention** cho các tập dữ liệu.
5. Xây timeline T−30/T−7/T0/T+7/T+30 chỉ để minh họa, có owner và gate.
6. Thiết kế schema export có `tenantRef`, `learnerRef`, quan hệ, version, consent purpose.
7. Phân biệt những trường cần thực sự hoàn trả với trường thừa/ngoài mục đích.
8. Lập manifest với dataset count, digest, schema version và recipient được duyệt.
9. Thiết kế cách kiểm tra không có bản ghi Y trong dữ liệu của X.
10. Mô tả hai giai đoạn kiểm tra import: kỹ thuật và nghiệp vụ.
11. Đề xuất phương án **không mất consent history và trạng thái rút mới nhất** khi N không hỗ trợ file cũ.
12. Thiết kế DSAR handoff và correction event khi học viên gửi yêu cầu giữa cutover.
13. Lập kế hoạch xóa bản V và xác nhận xử lý của E/C; nêu ngoại lệ backup phải đánh giá.
14. Đề xuất cơ chế ngăn restore hoặc replay tái khởi động xử lý đã bị hạn chế.
15. Thiết kế IAM revoke cho token, OAuth, webhook, cloud storage và BI share.
16. Phân tích giới hạn xử lý đối với ticket đã dùng cho AI, không hứa xóa mọi ảnh hưởng bằng một lệnh.
17. Viết tối thiểu **15 negative test cases** có initial state, action, expected deny/partial, evidence.
18. Viết báo cáo closure trung thực nếu backup C còn chưa kiểm chứng.
19. Đề xuất chỉ số theo dõi tiến độ mà không thu thêm hồ sơ cá nhân vào audit.
20. Nêu kế hoạch nếu V mất khả năng thanh toán hoặc khóa tài khoản trước khi export.

**Tiêu chí:** Lời giải phải chứng minh **dữ liệu nào được trả đủ, ai được phép nhận, điều kiện nào cho phép chuyển, các bản sao nào còn tồn tại, dữ liệu nào được phép giữ, những quyền nào đã thu hồi, các DSAR nào đã đối soát và bằng chứng nào đủ để kết luận**. Không chấp nhận “vendor hứa đã xóa” thay cho bằng chứng có phạm vi.

## 42. Ghi nhớ và nguồn đối chiếu

- **Kết thúc hợp tác là chuyển trạng thái xử lý và quyền**, không chỉ ngừng trả tiền hoặc khóa đăng nhập.
- **Phải phân đúng vai trò:** processor theo chỉ dẫn khác với bên kiểm soát độc lập hoặc nhiều bên cùng quyết định mục đích.
- **GDPR Điều 28(3)(g)** quy định lựa chọn xóa hoặc hoàn trả của controller khi kết thúc dịch vụ xử lý và xử lý bản sao hiện có theo các ngoại lệ luật được nêu.
- **Việt Nam có các quy định về xóa/hủy/khử nhận dạng, cung cấp dữ liệu và trách nhiệm của bên kiểm soát/xử lý**; phải xem từng hoạt động và nghĩa vụ theo Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP.
- **Hoàn trả phải kiểm tra được:** schema, danh tính người nhận, tính toàn vẹn, quan hệ, nguồn/version và trạng thái quyền.
- **Không xóa quá sớm hoặc giữ vô hạn:** cutover cần nghiệm thu, retention exceptions cần căn cứ và giới hạn.
- **Không quên chuỗi subprocessor, backup, log, AI và bản sao đã xuất.** Tài khoản SaaS đóng không tự xóa chúng.
- **Rights/consent đi qua cửa sổ chuyển dịch vụ:** không reset tùy chọn, không bỏ yêu cầu chưa hoàn thành.
- **Chứng nhận xóa cần scope, phương pháp, người chịu trách nhiệm, thời điểm và ngoại lệ**, không phải câu khẳng định chung chung.
- **Kiểm thử âm tính và diễn tập restore** giúp thấy các đường dữ liệu có thể hồi sinh sau chấm dứt.

**Nguồn pháp lý và tài liệu kỹ thuật tham khảo:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — xem đặc biệt Điều 4, 14, 15, 19, 37 và các quy định chuyên biệt liên quan.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân, đối chiếu điều khoản khi lập hồ sơ và quy trình.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Điều 5, 6, 17, 28(3)(g), 28(3)(h), 28(4), 32 và Chương V.
4. [EDPB Guidelines 07/2020 on the concepts of controller and processor in the GDPR](https://www.edpb.europa.eu/public-consultations/guidelines-072020-on-the-concepts-of-controller-and-processor-in-the-gdpr_en) — bản cuối, phần kết thúc hoạt động xử lý và hợp đồng giữa các bên.
5. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — bản chính thức 09/2025, hướng dẫn chương trình và biện pháp làm sạch môi trường lưu trữ.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — tham chiếu tự nguyện quản trị rủi ro quyền riêng tư theo vòng đời.
7. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền theo tài nguyên/hành động và deny by default.
8. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — kiểm tra tập tin, định dạng, độ lớn và cách ly trong nhận/trả dữ liệu.
9. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — chuẩn bảo vệ kết nối truyền dữ liệu.

Đây là **bài học thiết kế và quản trị thực hành**, không phải ý kiến pháp lý cho hợp đồng/vendor cụ thể. Khi áp dụng phải xác minh **luật, tư cách các bên, chỉ dẫn có thẩm quyền, dữ liệu liên quan, ngoại lệ giữ, bên nhận, quy trình thực tế và bằng chứng kỹ thuật** trước khi đưa ra xác nhận.

**Câu hỏi cuối cùng khi đóng một hợp đồng xử lý:** “Nếu ngày mai một học viên hỏi *dữ liệu của tôi đã được trả cho ai, còn bản sao nào ở vendor cũ/subprocessor, vì sao được giữ, tới khi nào, ai có thể truy cập và ai chịu trách nhiệm thực hiện quyền*, tổ chức có thể **trả lời dựa trên bằng chứng**, hay chỉ dựa trên dòng email ‘dịch vụ đã hủy thành công’?”


