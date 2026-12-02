# International transfer

## 1. International transfer là gì?

**International transfer** (chuyển dữ liệu quốc tế/xuyên biên giới) là hoạt động chuyển, cung cấp quyền truy cập, cho phép xử lý hoặc làm cho dữ liệu có thể được sử dụng bởi một bên/hệ thống ở **quốc gia hoặc vùng tài phán khác**. Tùy luật áp dụng, định nghĩa pháp lý của “transfer” có thể khác: có nơi chú trọng việc tiết lộ cho một **tổ chức nhận riêng biệt** ở nước ngoài, có nơi áp thêm nghĩa vụ đối với **xử lý, lưu trữ hoặc truy cập từ ngoài lãnh thổ**. Không được suy một quy tắc pháp lý duy nhất cho mọi khu vực chỉ từ sơ đồ mạng.

Ví dụ, ứng dụng đặt database tại quốc gia A nhưng vendor hỗ trợ tại quốc gia B có thể **truy cập từ xa để đọc hồ sơ khách hàng**, một cloud provider ở A có thể **replicate backup sang C**, và dịch vụ AI tại D có thể nhận **prompt chứa tên/số điện thoại**. Mỗi đường dữ liệu cần được lập bản đồ và kiểm **tính cần thiết, purpose, loại dữ liệu, quyền actor, bên nhận, địa điểm xử lý thực tế, bảo đảm hợp đồng, biện pháp kỹ thuật và vòng đời**.

Bài **“International transfer”** thuộc chương **Third-party** trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ tới **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ logs, bản sao, dữ liệu kiểm thử trong toàn vòng đời**. Ở bài này, nguyên tắc then chốt là **giảm tối đa dữ liệu phải đi qua biên giới** và không coi **một hợp đồng hoặc một cài đặt region** là bằng chứng mọi recipient và bản sao đã được kiểm soát.

**Phạm vi pháp lý:** các ví dụ về GDPR, adequacy, Standard Contractual Clauses (SCCs), Binding Corporate Rules (BCRs), transfer impact assessment (TIA) hay quy định Việt Nam chỉ dùng để giải thích khái niệm và cách tổ chức quy trình. **Nghĩa vụ, cơ chế hợp lệ, biểu mẫu, thủ tục, mốc thời gian, ngoại lệ, quốc gia được công nhận và yêu cầu lưu trữ nội địa phải được Legal/Privacy kiểm tra theo văn bản đang có hiệu lực, vai trò từng bên và loại dữ liệu cụ thể.** Bài này không là tư vấn pháp lý cho một giao dịch cụ thể.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **data residency, sovereignty, international transfer, remote access, onward transfer và localization**.
2. Lập bản đồ **source → field/category → purpose → recipient/processor/subprocessor → region → copy/lifecycle**.
3. Nhận diện transfer qua **API, cloud, SaaS, support, CI, logs, telemetry, AI, analytics, DR và backups**.
4. Phân biệt **legal basis for processing** với **transfer mechanism/safeguard** và nghĩa vụ transparency.
5. Mô tả khái niệm **adequacy, contractual safeguards, SCCs, BCRs, derogations/TIA** mà không suy áp dụng tự động.
6. Chọn giải pháp **no transfer, aggregate, field minimization, tokenize, encrypt, restricted access** tùy mục đích.
7. Thiết kế **vendor/subprocessor due diligence**, hợp đồng, audit rights, incident notification và onward-transfer review.
8. Phân tích **quyền truy cập remote, support, key management, region failover, provider logs, AI/model routing**.
9. Thiết kế **policy-as-code, transfer register, authorization gate, evidence ledger, retry/exception workflow**.
10. Kiểm **retention, deletion, legal holds, backfill, DR restore và external copies**.
11. Xây dựng test plan/KPI chứng minh actual enforcement thay vì chỉ dashboard/cam kết.
12. Giải quyết case study chuyển dữ liệu cho đối tác và đánh giá đúng phạm vi còn UNKNOWN.

## 2. Những khái niệm cần tách bạch

| Khái niệm | Ý nghĩa thực hành | Dễ nhầm |
| --- | --- | --- |
| **International transfer** | Dữ liệu được chuyển/tiết lộ/tiếp cận xuyên biên giới theo quy định áp dụng | Chỉ xem IP outbound |
| **Data residency** | Nơi lưu/nhân bản/đặt hệ thống xử lý dữ liệu | Nghĩ lưu A thì không ai ở B được đọc |
| **Data localization** | Một số luật/chính sách đòi xử lý/lưu tại địa điểm nhất định | Tưởng mọi dataset đều phải localize |
| **Data sovereignty** | Quyền tài phán và kiểm soát pháp lý gắn với dữ liệu/hệ thống | Nghĩ chỉ cần dùng cloud region nội địa |
| **Onward transfer** | Bên nhận tiếp tục chuyển tới bên xử lý/nhận khác | Chỉ kiểm vendor cấp một |
| **Remote support access** | Nhân viên/vendor khác lãnh thổ truy cập dữ liệu | Không có export file nên không có transfer |
| **Processing purpose** | Tác vụ hợp lệ cần dữ liệu | Transfer mechanism tự tạo purpose |
| **Legal basis** | Cơ sở xử lý dữ liệu theo luật áp dụng | Đồng nhất với cơ chế chuyển quốc tế |
| **Transfer mechanism** | Cơ sở/bảo đảm đáp ứng quy định chuyển quốc tế tương ứng | Một cơ chế áp tự động cho mọi quốc gia |
| **Technical safeguards** | Encryption, field minimization, IAM, access gates | Kỹ thuật thay hết nghĩa vụ hợp đồng/pháp lý |
| **Transfer impact assessment** | Đánh giá rủi ro và hiệu quả safeguards trong bối cảnh chuyển | Tích chọn checkbox là xong |
| **Data processing agreement** | Thỏa thuận vai trò, mục đích, bảo vệ và nghĩa vụ xử lý | DPA có nghĩa vendor được phép mọi use case |
| **Data transfer register** | Sổ quản lý đường dữ liệu, quyết định và bằng chứng | Chỉ là danh sách tên nhà cung cấp |

### 2.1. Residency không xác nhận người có thể đọc

Một cloud bucket ở A có thể được **admin tại B, support tại C hoặc attacker mượn compromised credentials** đọc; sao lưu có thể sang D. Cần map **storage location, runtime compute, control plane, support access, key access, backup/replication và telemetry** riêng.

### 2.2. HTTPS/TLS không quyết định tính hợp lệ

HTTPS bảo vệ dữ liệu trên đường truyền trước một số đối thủ. Khi vendor đã nhận plaintext hoặc có quyền decrypt, vẫn cần **purpose, field necessity, contract, recipient, retention và quốc gia có thẩm quyền**. `TLS=true` không tự cấp phép transfer.

### 2.3. Dữ liệu có thể được chuyển không cần gửi toàn bản

Truy vấn API trả một trường `customer_status` sang foreign SaaS có thể vẫn thuộc phạm vi đánh giá nếu trường hoặc safe ref có khả năng liên kết tới cá nhân. Ngược lại, một số aggregate đủ bảo vệ có thể giảm rủi ro đáng kể; việc có còn là personal data cần **đánh giá khả năng tái định danh và ngữ cảnh**, không tự suy từ tên cột.

## 3. Xác định đối tượng dữ liệu, nhãn và category

Một module phân loại và tối thiểu hóa phải bắt đầu từ **data inventory**, không từ danh sách region của provider.

| Ví dụ data asset | Category | Nhãn minh họa | Rủi ro transfer |
| --- | --- | --- | --- |
| Product catalog đã công bố | published_content | PUBLIC | License, IP, integrity |
| Internal deployment metadata | operational_internal | INTERNAL | Security architecture leakage |
| Customer email/phone | personal_contact | CONFIDENTIAL | Direct identifiers |
| Shipping address | personal_location | CONFIDENTIAL | Physical location/linkability |
| Financial account details | financial_record | CONFIDENTIAL/RESTRICTED tùy policy | Financial harm, regulated processing |
| Identity document/scan | identity_document | RESTRICTED | Identity misuse/high sensitivity |
| API key/private signing key | authentication_secret | RESTRICTED | Credential compromise |
| Support ticket free text | unstructured_personal_content | UNKNOWN→classify | Hidden PII/credentials |
| Analytics cohorts | derived_aggregate | Theo inference risk | Small-group disclosure |
| Pseudonymous customer ref | linkable_identifier | CONFIDENTIAL tùy context | Joinability/reidentification |
| Model prompt/vector | derived_sensitive | Theo source và content | Embedding/memory risk |
| System query logs | audit_telemetry | Có thể mixed | Leaked params/IDs |
| Backup/snapshot | mixed_source_data | Inherits effective categories | Long-lived copies |
| Test fixtures generated | synthetic | INTERNAL | Nếu thật sự không linkable |
| Encrypted archive | underlying_category/UNKNOWN | Không tự giảm nhãn | Key recipient/scan blind spots |

### 3.1. Một nhãn không xác định đầy đủ điều kiện transfer

Hai records đều CONFIDENTIAL nhưng **purpose, quốc gia của subject, controller/processor, retention, lawful basis và hợp đồng** khác nhau. Policy cần **label + category + purpose + jurisdiction + recipient + lifecycle**, không rule “CONFIDENTIAL chỉ được gửi tới châu Á”.

### 3.2. Metadata cũng có thể là dữ liệu cá nhân

Một trường `customer_ref`, `device_id`, location bucket hoặc HMAC email có thể **linkable** dù không hiển thị tên. Một dashboard thống kê theo nhóm nhỏ có thể tiết lộ trạng thái của cá nhân. Không tự đổi nhãn thành PUBLIC vì đã hash/tokenize.

### 3.3. UNKNOWN/UNSCANNABLE

Một encrypted ZIP, free-text, audio/video hoặc PDF không đọc được không được đánh giá “không có PII”. Chuyển qua quốc gia khác phải theo **restricted review hoặc block/highest plausible category** theo chính sách và loại hành động; không dùng mất khả năng quét làm bypass.

## 4. Transfer mapping: một hoạt động có nhiều hop

Đơn vị phân tích hợp lý là **transfer flow** chứ không chỉ vendor. Mỗi flow cần nắm **source, data elements, actor, origin, destination, action, purpose, recipient, subprocessor, keys, retention và copies**.

~~~mermaid
flowchart LR
    SRC[(Source records and verified category)] --> APP[Source-side purpose and field projection]
    APP --> POLICY[Transfer authorization + legal/safeguard gate]
    POLICY -->|Allowed| API[Approved gateway/transport]
    POLICY -->|Denied/unknown| STOP[Block, restrict or review]
    API --> VENDOR[Named third-party recipient]
    VENDOR --> SUB[Approved subprocessor]
    VENDOR --> SUPPORT[Remote support access]
    VENDOR --> LOGS[Telemetry and support logs]
    VENDOR --> BACKUP[Backup, DR and replica]
    VENDOR --> AI[Model/API/tool if approved]
    SUB --> COPIES[Additional derived copies]
    LOGS --> COPIES
    BACKUP --> COPIES
    AI --> COPIES
    COPIES --> LIFE[Retention/deletion/hold ledger]
~~~

### 4.1. Những câu hỏi với mỗi mũi tên

1. **Ai** gửi, ai nhận, tổ chức hay nhân sự nào, theo role nào?
2. **Cái gì**: field/category, record count, raw content hay aggregate?
3. **Vì sao**: intended purpose/task, lawful basis và necessity?
4. **Từ đâu tới đâu**: jurisdictions và **actual execution/storage/access locations**?
5. **Bằng cách nào**: API, secure file, SaaS UI, support remote, model prompt, replication?
6. **Cơ chế nào**: legal transfer pathway, contract, safeguards, vendor approvals?
7. **Bao lâu**: purpose window, retention, deletion/hold và provider-specific backups?
8. **Bằng chứng nào**: contracts, policy version, recipient identity, logs đã tối thiểu hóa, readback?
9. **Đi tiếp đâu**: onward transfers, analytics, training, logs, support và processors?
10. **Khi đổi**: new recipient/region/scope/version có trigger review không?

### 4.2. Một vendor có thể có nhiều flows

Một CRM SaaS có thể nhận **contact upload** ở region A, gửi **billing telemetry** tới B và cho **support** tại C truy cập. Một flow “CRM → A” không đủ; cần ít nhất các đường có **recipient/purpose/location/retention** khác nhau.

### 4.3. Bản đồ hai chiều

Ghi cả **outbound** (data của tổ chức sang third party) và **inbound** (third-party data được tổ chức nhận rồi xử lý/chuyển tiếp). Dữ liệu nhập về có thể kèm **restrictions theo license, contract, source jurisdiction hoặc purpose**; không mặc định có quyền chuyển cho cloud AI khác.

## 5. Những kiểu chuyển quốc tế thường bị bỏ sót

| Đường dữ liệu | Ví dụ | Điều phải kiểm |
| --- | --- | --- |
| Cloud object replication | Bucket A replicate C | Destination region, key/ACL, copies |
| Multi-region DB/DR | Replica ở vùng khác | Scope/version/retention/restore |
| Vendor remote support | Support B đọc live records A | Access, authority, session controls |
| SaaS API webhook | CRM gửi event tới partner | Exact tenant, fields, endpoint |
| Analytics export | Raw rows sang warehouse B | Source projection, recipient, purpose |
| AI prompt/tool call | Customer case đưa vào model D | Provider/tenant, retention, tool telemetry |
| Embedded SDK | Third-party SDK gửi device data | Hidden recipient, consent/purpose |
| Browser/app telemetry | Error reports có request params | Field/log minimization |
| Email/attachments | CS team gửi workbook | Approver, recipient, DLP |
| Developer support ticket | Screenshot/log raw ở SaaS | Restricted evidence process |
| Collaboration suite | Share file với guest ở nước khác | Effective ACL/onward sharing |
| CDN/cache | Cached previews multi-region | Edge locations và invalidation |
| DNS/message metadata | Query strings/customer refs | Data categories, logs |
| CI/CD diagnostics | Real data trong build artifact | Runners/providers/regions |
| Backup vendor | Snapshots retained elsewhere | Copy register, recovery, expiry |
| LLM RAG index | Embeddings/docs lưu provider | Linkability, model memory, deletion |
| Data labeling vendor | Contractors xem documents | Workforce location, access windows |
| Fraud screening API | Payment signals gửi provider | Necessary fields/roles/legal basis |
| Payment processor | Card/payment data to provider | Role/contract/sectoral controls |
| Contracting data | External partner export raw records | Contract, onward transfer, TTL |

### 5.1. Remote access có thể có ý nghĩa pháp lý riêng

Việc một nhân viên ở nước ngoài truy cập dữ liệu trên server tại chỗ không phải lúc nào cũng được phân loại là “transfer” theo mọi đạo luật, nhưng **luôn là một access path cần đánh giá**. Với quy định áp dụng, Legal phải quyết định phạm vi chuyển và biện pháp bắt buộc. Kỹ thuật vẫn kiểm **who, where, when, why, what fields, downloaded bytes**.

### 5.2. Vendor log của chúng ta không phải “ngoài phạm vi”

A/B testing, APM, crash reporting, network proxy, CDN và support telemetry đôi khi giữ **raw request URL, headers, body hoặc SQL params**. Cần xác định chúng là **derived copies/recipient processing** và áp data minimization ngay từ nguồn; không đợi DLP đọc lại ở vendor.

### 5.3. Failover tự động là chuyển tiềm ẩn

Một provider “region A” có thể tự failover hoặc chuyển support ticket tới region khác tùy contract/config. Cần **đọc actual deployment choices và subprocessor/service terms**, không khẳng định điều xảy ra ở mọi provider. Test **failover routes, backup restore và emergency operations** trong phạm vi quyền.

## 6. Vai trò pháp lý và trách nhiệm các bên

Quyền/nghĩa vụ có thể phụ thuộc việc các tổ chức là **controller, joint controller, processor, subprocessor, bên thứ ba độc lập hoặc vai trò tương ứng theo luật địa phương**. Một vendor không tự là processor chỉ vì cung cấp API.

### 6.1. Vai trò phải được xác minh cho từng purpose

| Quan hệ minh họa | Câu hỏi cần làm rõ |
| --- | --- |
| Controller → processor | Instructions, contract, technical/organizational controls |
| Processor → subprocessor | Authorization, flow-down obligations, onward transfers |
| Controller → independent controller | Mỗi bên quyết định purpose/basis gì? |
| Joint controllers | Phân bổ trách nhiệm/notice và rights |
| Internal group entities | Có tổ chức nhận độc lập/cross-border rights? |
| Remote workforce | Ai là employer/controller, nơi truy cập thực tế? |
| Hosting provider | Có quyền nội dung, logs, support access? |
| AI provider | Xử lý như processor hay mục đích riêng theo terms? |

### 6.2. Vai trò có thể thay đổi theo service feature

Một platform có thể là processor đối với nội dung ứng dụng, nhưng **controller độc lập** đối với một số account/telemetry/security data theo hợp đồng/luật áp dụng. Không đọc một DPA chung rồi cho rằng mọi feature là cùng vai trò.

### 6.3. Data owner và transfer owner

Mỗi flow nên có **business owner** giải thích necessity, **data owner** phê duyệt fields, **Privacy/Legal** xác định chuyển hợp lệ, **Security** kiểm safeguards, **Vendor/Procurement** quản lý hợp đồng, **Platform/IAM** triển khai controls và **Records** giám sát lifecycle.

## 7. Legal basis cho xử lý khác cơ chế chuyển quốc tế

Một tổ chức có thể xử lý dữ liệu cho một mục đích hợp lệ nhưng vẫn thiếu **cơ chế/bảo đảm thích hợp để chuyển quốc tế**. Ngược lại một SCC/contractual safeguard không tạo quyền xử lý dữ liệu cho bất kỳ mục đích nào.

### 7.1. Hai lớp quyết định độc lập

1. **Processing lawfulness/purpose:** được phép thu thập/xử lý field này cho tác vụ này theo luật/notice/contract áp dụng hay không?
2. **International transfer compliance:** có đường chuyển quốc tế hợp lệ và safeguards/assessment cần thiết cho exporter–importer–jurisdiction–data này không?

Cần thêm **security controls và retention/deletion obligations**, chứ không chọn một trong hai lớp.

### 7.2. Consent không là câu trả lời mặc định

Trong một số chế độ pháp luật, consent có thể liên quan tới xử lý hoặc một ngoại lệ chuyển nhất định, nhưng **không được tự xem mọi consent chung là phép chuyển dữ liệu lâu dài tới mọi đối tác**. Xác định **tính cụ thể, điều kiện hợp lệ, thông tin đã cung cấp, khả năng rút lại/giới hạn, service necessity và cơ chế chuyển** theo luật liên quan.

### 7.3. Chuyển dữ liệu không cho phép purpose expansion

Nếu carrier chỉ nhận **contact để giao hàng**, họ không được tự dùng dữ liệu để marketing nếu không có một cơ sở/quyền riêng hợp lệ. Truyền qua biên giới phải đi kèm **purpose-bound recipient contract**, không chỉ country whitelist.

### 7.4. Các tình huống ngoại lệ phải được xem xét chặt

Một số khuôn khổ có **derogations/exceptions** trong điều kiện cụ thể; chúng có thể hẹp, không dành cho transfer thường kỳ/quy mô lớn. Không biến một exception được viện dẫn cho incident khẩn cấp thành allowlist vĩnh viễn.

## 8. Những mô hình cơ chế chuyển quốc tế thường gặp

Bảng dưới đây trình bày **khái niệm**, không kết luận luật nào áp dụng cho mọi giao dịch.

| Cơ chế/nhóm bảo đảm | Ý tưởng chung | Cần xác minh |
| --- | --- | --- |
| **Adequacy** | Một số luật công nhận mức bảo vệ phù hợp tại destination | Phạm vi quyết định, quốc gia/tổ chức/ngành và ngày hiệu lực |
| **Standard Contractual Clauses (SCCs)** | Điều khoản mẫu được công nhận theo khuôn khổ áp dụng | Correct module/parties, annexes, effectiveness và supplementary measures |
| **Binding Corporate Rules (BCRs)** | Quy tắc ràng buộc trong nhóm doanh nghiệp theo cơ chế được công nhận | Approval, entities, transfers thực tế trong scope |
| **Approved codes/certification + commitments** | Một số cơ chế theo luật cho phép | Điều kiện, recognition và enforceable commitments |
| **Specific derogation/exception** | Áp cho trường hợp rất cụ thể | Purpose, necessity, frequency, notifications và limits |
| **Local law-specific assessment/filing/approval** | Một số quốc gia yêu cầu tài liệu/thủ tục riêng | Law effective date, regulator, scope và exemptions |
| **Data localization** | Có thể hạn chế transfer hoặc đòi local copy/process | Loại dữ liệu, hoạt động và áp dụng thực tế |
| **Contractual DPA/security clauses** | Bổ sung nghĩa vụ xử lý/an toàn | Có đủ cho transfer mechanism tương ứng không |
| **Technical/organizational safeguards** | Encryption, pseudonymization, access restrictions | Giải quyết rủi ro thực tế đến mức nào |

### 8.1. Ví dụ trong khung GDPR

Đối với một số transfers trong phạm vi GDPR, hệ thống pháp lý có thể xét **adequacy decisions**, các **appropriate safeguards** như **SCCs/BCRs**, và **derogations** trong điều kiện phù hợp, cùng các đánh giá về hiệu lực bảo vệ và **supplementary measures** khi cần. **Không lấy ví dụ này làm mô tả đầy đủ mọi tình huống** hoặc bỏ qua cập nhật pháp luật/quyết định. Phải xác định cụ thể **exporter/importer, vai trò, nơi nhận, data categories và onward transfers**.

### 8.2. Không suy phép chuyển chỉ từ vendor quốc tế

Một vendor đặt pháp nhân ở quốc gia có cơ chế thuận lợi chưa đủ nếu **actual processing, subprocessor, onward transfer hoặc remote support** diễn ra ở nơi khác ngoài coverage. Xác định **tổ chức nhận cụ thể và nơi xử lý/truy cập**, không chỉ billing address.

### 8.3. Đánh giá tại Việt Nam

Với personal data có liên hệ Việt Nam, cần **tra cứu và áp dụng các văn bản hiện hành, hiệu lực và hướng dẫn liên quan đến bảo vệ dữ liệu cá nhân, chuyển dữ liệu ra nước ngoài, đánh giá tác động/hồ sơ, vai trò bên xử lý và các hạn chế chuyên ngành nếu có**. Không suy rằng một DPA/SCC nước ngoài thay thế hoàn toàn nghĩa vụ tại Việt Nam. Bài này **không khẳng định biểu mẫu/thời hạn hoặc điều kiện pháp lý cụ thể** vì chúng cần được Legal xác minh theo thời điểm giao dịch và phạm vi dữ liệu.

### 8.4. Xung đột nghĩa vụ

Một đối tác có thể chịu **yêu cầu cung cấp dữ liệu của cơ quan nhà nước nơi họ hoạt động** và đồng thời phải tuân nghĩa vụ bảo vệ theo hợp đồng. Cần **risk/legal assessment, challenge/notification clauses where lawful, technical feasibility và fallback**; không hứa tuyệt đối không có quyền truy cập theo mọi pháp luật.

## 9. Transfer Impact Assessment (TIA) và đánh giá rủi ro

TIA là thuật ngữ thường được dùng trong bối cảnh một số cơ chế chuyển, nhưng bản chất là **đánh giá thực tế đường dữ liệu và việc safeguards có hiệu quả khi dữ liệu nằm/truy cập ở destination**. Nó không thay assessment riêng như **DPIA, regulatory filing hoặc vendor security assessment** nếu luật yêu cầu.

### 9.1. Cấu trúc đánh giá

1. **Data flow facts:** exporter/importer roles, data categories, subjects, purpose, volume, destination, onward parties.
2. **Transfer mechanism:** căn cứ pháp lý/điều khoản đã xác minh, đúng phạm vi.
3. **Destination legal/practical context:** những rủi ro có thể ảnh hưởng bảo vệ và quyền của chủ thể.
4. **Technical controls:** encryption, key custody, pseudonymization, plaintext access, logging, region/isolation.
5. **Organizational/contractual controls:** access approval, transparency, incident, audit, subprocessors, government requests procedure.
6. **Residual risk:** các điều không giải quyết được, unknowns và giới hạn kiểm chứng.
7. **Decision:** approve with scope, require safeguards, suspend, deny hoặc choose no-transfer alternative.
8. **Review triggers:** law/provider/location/recipient/data categories/keys changed.

### 9.2. Risk assessment phải dựa actual architecture

Đánh giá không thể chỉ viết “cloud compliant, encrypted at rest”. Hỏi **ai giữ keys, ai có quyền decrypt, support team ở đâu, backups có access path nào, logging có raw values không và liệu provider có cần plaintext để cung cấp dịch vụ**.

### 9.3. Không tự tính rủi ro theo quốc gia đơn lẻ

Country risk có ý nghĩa nhưng không thay **data category, purpose, type of service, access rights, encryption state, safeguards và actual subprocessor map**. Một country allowlist global có thể vừa quá chặt cho data public vừa quá lỏng cho identity documents.

### 9.4. Assessment cần còn hiệu lực

Một TIA/approval từ phiên bản dịch vụ cũ có thể không còn đúng sau khi provider mở **new AI feature, support location, subprocessor, failover region hoặc logging default**. Ghi **approval version, evidence review date và trigger-based reassessment**, không xem assessment là chứng chỉ vĩnh viễn.

## 10. Data minimization trước chuyển quốc tế

Cách giảm rủi ro hiệu quả nhất thường là **tránh gửi dữ liệu không cần**. Một contract dù đầy đủ không biến việc chuyển full dataset thành tối thiểu.

### 10.1. Thang ưu tiên chuyển

1. **No transfer:** xử lý tại nguồn và chỉ trả kết quả không còn yêu cầu truyền dữ liệu cá nhân nếu có thể.
2. **Aggregate/coarse output:** chỉ counts, status categories, anonymized statistical output sau risk review.
3. **Field projection:** lấy đúng cột/phạm vi record/time cần cho task.
4. **Pseudonym/token:** gửi opaque scoped token để recipient gọi resolver có quyền khi cần.
5. **Protective transformation:** redaction, masking, generalization, encryption nếu phù hợp.
6. **Restricted minimal raw subset:** chỉ khi business purpose đòi và mechanisms/safeguards verified.
7. **Reject/redirect:** nếu không thể bảo vệ đủ hoặc không có căn cứ transfer.

### 10.2. Source-side projection thay “gửi full rồi xóa”

Nếu delivery provider cần **shipment ID, delivery window và contact trong ca giao**, không gửi **full CRM profile, payment history, KYC scan, support notes** rồi yêu cầu họ bỏ sau đó. Dữ liệu đã xuất hiện tại recipient/network/log trước khi xóa.

### 10.3. Quyền chọn rows quan trọng như chọn fields

Một exporter được quyền xem đúng field `phone` không có nghĩa được xuất **100.000 contacts** khi chỉ 200 shipments đang xử lý. Giới hạn **actor–tenant–record–purpose, approved time window, recipient, volume và cumulative budgets**.

### 10.4. Trường tính từ dữ liệu nhạy

Một status code như `FRAUD_REJECTED`, insurance eligibility hoặc health risk group có thể nhạy dù output ngắn. Data minimization phải xét **semantic category và inference**, không chỉ số bytes.

### 10.5. Tránh free-text và attachments mặc định

Free-text tickets, PDFs, images và audio có thể chứa nhiều PII/secret không thấy qua schema. Chỉ gửi **specialized approved evidence** khi cần; otherwise use **safe reason codes, redacted excerpts, scoped document viewer** và verify content/media metadata.

## 11. Pseudonymization, encryption và key custody

**Pseudonymization** và **encryption** giúp giảm rủi ro theo điều kiện, nhưng không tự làm mất tính dữ liệu cá nhân hay hoàn thành mọi nghĩa vụ transfer.

### 11.1. Pseudonymization có boundary

Nếu provider chỉ nhận `opaque_customer_ref` và không có mapping, có thể giảm nguy cơ so với raw email. Nhưng nếu provider có các attributes khác, lookup API, predictable IDs hoặc quyền join, vẫn có thể tái định danh. Cần đánh giá **linkability, frequency, key/mapping custody và onward recipient data**.

### 11.2. Encryption at rest và TLS

Hai cơ chế này bảo vệ bytes trong một số trạng thái, nhưng một SaaS cần hiển thị/chấm điểm customer records có thể decrypt plaintext. Khi provider có keys hoặc admin access tới plaintext, **rủi ro transfer không biến mất**. Kiểm **who can decrypt, key grants, backups, support sessions và plaintext logs**.

### 11.3. Encryption trước transfer khi recipient không cần plaintext

Với một số workflow lưu trữ hoặc truyền file, **client-side encryption và keys không nằm trong tầm kiểm soát của recipient** có thể là safeguard có hiệu quả hơn. Phải phân tích **metadata leakage, searchable fields, key management, restore, authorized recipients và cryptographic feasibility**; không đánh đồng mọi “BYOK” với provider không thể giải mã.

### 11.4. Một chìa khóa dùng chung quá rộng

Nếu một KMS key mở cả dataset, một processor có key hoặc grant quá rộng có thể decrypt cả records không thuộc purpose. Dùng **scoped key domains/authorization, envelope encryption và audited grants** theo mô hình khi phù hợp, không để thuật ngữ “encryption enabled” che mất access paths.

### 11.5. Data disposal và cryptographic erasure

Disable key không tự xóa **downloaded plaintext, decrypted caches, vendor logs và backups**. Cryptographic erasure chỉ có ý nghĩa khi kiểm **key exclusivity, copies/replicas, surviving plaintext và legal hold**. Kết quả báo theo **scope và evidence**, không tuyên bố erasure toàn cầu nếu chưa xác minh.

## 12. Vendor và subprocessor due diligence

**Vendor due diligence** là quá trình xác định vendor có thể nhận dữ liệu gì, xử lý tại đâu, theo quyền nào, có bên xử lý phụ nào và có khả năng thực hiện nghĩa vụ hợp đồng/kỹ thuật hay không.

### 12.1. Bộ câu hỏi thực hành

| Chủ đề | Câu hỏi chứng cứ |
| --- | --- |
| Legal identity | Chính xác legal entity/account/tenant nào nhận dữ liệu? |
| Role | Controller/processor/subprocessor theo từng purpose? |
| Destination | Storage, compute, support và DR ở đâu? |
| Subprocessors | Danh sách, purpose, countries, change notice? |
| Purpose | Có dùng riêng cho analytics/training/marketing không? |
| Categories | Chấp nhận PII, identity evidence, secrets, derived data? |
| Access | Workforce roles, privileged support, JIT/JEA sessions? |
| Encryption | Key holder/decrypt capability, transit and backup |
| Audit | Access logs, export events, retention evidence? |
| Deletion | Request, SLA, backups/restore, confirmations? |
| Security incidents | Notification path, timelines, evidence, cooperation? |
| Government requests | Transparency/challenge/notification where legally possible? |
| Data subject rights | Correction, access, deletion and assistance? |
| Exit/portability | Return/export in minimal safe form, no orphan copies? |
| Product changes | New AI features, regions, subprocessor update triggers? |
| Independent assurance | Relevant audits/certifications and their *scope*? |

### 12.2. Vendor risk không chỉ check chứng chỉ

SOC 2/ISO hoặc chứng chỉ khác có thể giúp đánh giá một phần bảo mật, nhưng phải xem **scope, thời kỳ đánh giá, controls được kiểm và gaps**. Chứng chỉ không tự xác nhận transfer mechanism, data minimization, purpose hoặc tất cả subprocessors được duyệt.

### 12.3. Sự thay đổi subprocessor

Hợp đồng có thể quy định **thông báo/thời gian phản đối/approval** khác nhau tùy luật và negotiated terms. Thiết lập **subprocessor register và change watch** gắn với classification/purpose/region. Không chỉ lưu PDF danh sách một lần lúc mua.

### 12.4. Đối tác có thể có mục đích riêng

Nếu đối tác dùng dữ liệu cho quyết định độc lập hoặc sản phẩm riêng, họ có thể không là processor trong use case đó. Legal cần xem **data use, decision authority và notice/rights**; technical owner không tự gắn “processor” để dùng DPA generic.

## 13. Hợp đồng, phụ lục chuyển và nghĩa vụ thực thi

Một hợp đồng hiệu quả cần nối **lời hứa** với **kiến trúc/controls có thể test**.

### 13.1. Những nhóm điều khoản cần review

- **Categories, subjects, purposes và documented instructions**.
- **Roles và permitted recipient entities/locations**, scope các trường hợp onward transfer.
- **Required transfer mechanism và annexes**, khi áp dụng.
- **Technical/organizational safeguards**, encryption, key/access management.
- **Data minimization và prohibition of secondary use** ngoài quyền được cấp.
- **Subprocessor authorization, change notice, flow-down obligations**.
- **Incident notification/cooperation**, evidence và time handling theo luật/hợp đồng.
- **Data subject request assistance** và correction/deletion.
- **Retention, return/delete on termination, backup residuals, legal holds**.
- **Audit/assurance, documentation và dispute/escalation process**.
- **Government access request process**, khi luật cho phép.
- **Service change notification** cho region, logging, AI feature, data use.
- **Exit plan, portability, reverse transfer và validated disposition**.

### 13.2. DPA/SCC đúng giấy tờ vẫn cần deployment đúng

Nếu hợp đồng cấm support access ngoài approved region nhưng IAM vẫn cho group support toàn cầu xem decrypted records, **actual implementation không phù hợp**. Cần kiểm **effective permissions, support location, service identities và runtime configuration**.

### 13.3. Bằng chứng hợp đồng có vòng đời

Một hợp đồng hết hạn, subprocessor thay đổi hoặc purpose mở rộng có thể khiến transfer plan cũ không còn đủ. Transfer registry lưu **contract version, effective window, parties và periodic reassessment**; không chỉ dấu `approved=true`.

## 14. Kiến trúc enforcement: trước, trong và sau transfer

Một cổng phê duyệt hiệu quả nên xuất hiện **trước hành động publish/share/export**, không chỉ phát hiện rò rỉ sau khi vendor đã lưu dữ liệu.

~~~mermaid
flowchart TD
    TASK[Verified actor/task/purpose] --> SCOPE[Source record, tenant, classification, lifecycle]
    SCOPE --> PROJECT[Select minimum fields, rows, precision]
    PROJECT --> LEGAL[Legal/transfer mechanism and risk decision]
    LEGAL --> RECIPIENT[Exact recipient, region, processor, subprocessor]
    RECIPIENT --> CONTROL[API/egress/identity enforcement policy]
    CONTROL -->|Allow scoped| TRANSFER[Secure transport and approved destination]
    CONTROL -->|Unknown/deny| STOP[Block or restricted review]
    TRANSFER --> ACK[Transport acknowledgment and operation record]
    ACK --> VERIFY[Recipient/copy/access confirmation where available]
    VERIFY --> LIFE[Retention, access revoke, deletion, hold, exit]
    LIFE --> AUDIT[Metadata-only evidence and residual status]
~~~

### 14.1. Những điểm thực thi thường thấy

| PEP | Chặn được | Giới hạn |
| --- | --- | --- |
| Source API/repository | Field/row/category projection | Không tự chặn vendor dùng sai dữ liệu đã nhận |
| Export service | Approved record scope/recipient | Direct database scripts có thể bypass |
| API gateway | Routes, authn, headers/body theo khả năng | Service-to-service egress khác |
| Egress proxy/SWG | Một số traffic/upload | Encrypted/native apps và API blind spots |
| SaaS/CASB connector | Share permissions, discovered files | Có thể scan/remediate trễ |
| Cloud IAM/region policy | Region/account/resource access | Không tự hiểu semantic PII |
| KMS/key grants | Decrypt ability | Không xóa surviving plaintext copies |
| AI tool gateway | Prompt/tool projection, provider route | App SDK direct calls khác |
| Broker/queue ACL | Publish/subscribe principals | Không kiểm từng record field |
| Recipient agreement/audit | Purpose/onward use obligations | Cần evidence và enforcement ở vendor |

### 14.2. App-level minimization là ưu tiên

Nếu một ứng dụng chỉ cần trả `delivery_status`, không dùng model prompt hay customer profile trong outbound payload. Cổng egress DLP có thể là **lớp bổ sung**; không trông nó phát hiện mọi thông tin nhạy trong hàng nghìn bản ghi nested.

### 14.3. Action-specific authorization

READ trong production khác **EXPORT, WEBHOOK_SEND, REMOTE_SUPPORT_VIEW, AI_PROMPT, REPLAY, BACKUP_REPLICATION**. Một role có quyền đọc không tự được phép chuyển ra ngoài. Policy phải có **actor, action, resource, purpose, recipient và location**.

### 14.4. Fail closed theo risk không là “mất mọi nghiệp vụ”

Khi registry chưa xác minh recipient hoặc legal mechanism, flow chứa RESTRICTED/personal data nên **deny/review** thay vì tự allow. Hệ thống có thể có **synthetic route, aggregate/no-transfer fallback hoặc local processing alternative** cho nghiệp vụ, thay vì đơn giản tắt toàn bộ dịch vụ.

## 15. Cloud region, compute, support và control plane

Một region trong cloud thường mô tả **nơi vận hành một số tài nguyên**. Không tự suy rằng tất cả bản sao và quyền truy cập đều ở region đó.

### 15.1. Bảng vị trí cần tách

| Thành phần | Câu hỏi |
| --- | --- |
| Primary database | Physical/logical region của bảng và replicas? |
| Object storage | Bucket region, versioning, cross-region replication? |
| Compute/serverless | Region chạy code xử lý plaintext? |
| Managed analytics | Nơi query engine xử lý và lưu kết quả/temp? |
| Logging/APM | Logs/traces/crash dumps có ở region khác? |
| Key management | KMS region, who can invoke decrypt, external key support? |
| Support/control plane | Admin/support operators ở đâu; remote session audited? |
| Backup/DR | Region, cross-account replicas, immutable copies, restore target? |
| CDN/edge | Cache contents và logs được phân tán địa điểm nào? |
| SaaS tenant | Chọn data residency cho những tính năng nào? |
| AI inference | Model serving, prompt logs, vector stores, tool calls ở đâu? |
| CI/build | Artifact và test data được lưu trên runner/registry nào? |

### 15.2. Kiểm actual effective configuration

IaC có thể chỉ định region A nhưng một plugin/managed service có **default region B**, hoặc DR job đã được cấu hình cross-region. Kiểm **provider resource inventory, policy, effective account/project/tenant, observed runtime routing và restore tests**; không chỉ đọc tài liệu marketing của service.

### 15.3. Data plane và control plane

Data plane là nơi xử lý bytes nghiệp vụ; control plane cung cấp quản lý/config/admin. Một số control-plane logs, API requests, resource names và support cases cũng có thể chứa **personal/linkable identifiers**. Cần map cả **metadata categories** và tính năng support remote.

### 15.4. Multi-region vì resilience không tự được miễn chuyển dữ liệu

Disaster recovery là mục đích quan trọng nhưng vẫn có thể cần **necessity, contract, transfer mechanism, residency requirements, encryption, key/permission controls, backup retention và restore validation**. Không dùng nhãn “DR” để bypass.

### 15.5. Cloud-native cross-account copy

Một service principal có quyền `CopyObject` hoặc snapshot sharing sang account khác có thể thực hiện export mà không qua browser. Thiết kế **IAM restrictions, resource policies, allowed destinations, guardrails and audit**. Nội dung nhạy trong object không được tự bảo vệ chỉ bằng route security group.

## 16. SaaS multi-tenant, account và tính năng region

Một provider SaaS có thể có nhiều **legal entities, tenants, workspaces, projects và product features** với data use khác nhau.

### 16.1. Exact recipient quan trọng hơn domain

Một đối tác có thể có workspace enterprise và personal account trên cùng domain provider. Không allow **all uploads to vendor.com** nếu chỉ một tenant/account/project được phê duyệt. Xác minh **recipient account, tenant ID trong trust registry, purpose, configured data region, actual share permissions và onward apps**.

### 16.2. SaaS apps kết nối với nhau

Một CRM có thể tích hợp helpdesk, email automation, file storage, analytics, AI summarizer và ticket export. Quyền OAuth ở một app có thể cho phép sao chép **toàn bộ contact list**, dù transfer register chỉ ghi CRM. Inventory **authorized integrations, OAuth scopes, tokens, external developers và API export paths**.

### 16.3. User-level sharing

Public link, guest invitations, export CSV và “anyone with link” có thể tạo transfer không nằm trong scheduled integration. Kết hợp **classification-aware share gate, tenant-specific allowlist, DLP, expiration và effective permission readback**. Một link đã thu hồi không chứng minh bản download biến mất.

### 16.4. SaaS feature bật mặc định

Một bản cập nhật feature có thể gửi raw ticket tới AI summarization hoặc diagnostics pipeline. Thiết lập **change review trigger** khi bật new features, provider subprocessors hoặc updated data use terms; kiểm đúng **feature/tenant settings**, không dựa cấu hình cũ.

### 16.5. Chấm điểm SaaS không chỉ bằng nơi đặt server

Bên nhận có thể sử dụng data cho **model improvement, product analytics hoặc independent business purpose** theo terms khác. Data owner/Legal phải kiểm scope, không coi EU region hay enterprise plan tự giải quyết toàn bộ.

## 17. Third-party remote support và privileged access

Một đường rủi ro đáng kể là **support engineer/vendor specialist ở nước ngoài có quyền xem production customer data** để giải quyết ticket.

### 17.1. Thiết kế quyền hỗ trợ tối thiểu

1. Xác minh ticket/task đang mở và business necessity.
2. Thử **synthetic reproduction hoặc safe metadata** trước.
3. Chỉ cấp **case-scoped identity, least privilege, JIT/JEA session**.
4. Hạn **record/field access, time window, downloads, clipboard/file transfer** nếu công nghệ hỗ trợ.
5. Kiểm **supporter identity, contractual location scope và subprocessor**.
6. Mask/redact fields không cần trong UI/log.
7. Ghi **safe session refs, operations, approvals và outcome**.
8. Kết thúc session, thu hồi quyền, kiểm **export/clipboard/attachments**.
9. Với raw evidence, dùng **restricted evidence store và reviewed retention**.
10. Đánh giá **legal transfer obligations** nếu remote access thuộc phạm vi luật áp dụng.

### 17.2. Screenshot là một transfer surface

Chia sẻ ảnh màn hình để support có thể lộ **tên, địa chỉ, số hồ sơ, tokens và các tab khác**. Dùng synthetic screenshot hoặc crop/redact trước khi gửi; không paste full HTTP response vào ticket vendor.

### 17.3. Quyền support có thể gián tiếp

Vendor support có thể được cấp quyền **diagnostic telemetry, DB query logs, runbook exports hoặc access to backups**. Kiểm **effective access**, không chỉ UI permission “view-only”. View-only trên một số công cụ vẫn có thể **copy hoặc snapshot bằng đường khác**.

### 17.4. Emergency access

Sự cố nghiêm trọng có thể cần truy cập nhanh nhưng vẫn phải có **documented break-glass, restricted fields, post-event review, session recording policy và revocation**, với pháp lý xác minh khung chuyển hợp lệ. Không coi nhãn “incident” là giấy phép vô điều kiện.

## 18. AI/model providers và transfer của prompt, tools, embeddings

Một ứng dụng AI có thể chuyển dữ liệu quốc tế qua **prompt, retrieval context, tool request/results, file attachment, audio/image input, embeddings, cached prompts, evaluation sets, feedback, trace và model provider operations**.

### 18.1. Data paths cần map

~~~mermaid
flowchart TD
    USER[Authorized task] --> GATE[Purpose and data policy gate]
    GATE --> RETRIEVE[ACL and version-filtered retrieval]
    RETRIEVE --> PROJ[Minimal fields/chunks + redaction]
    PROJ --> MODEL[Approved model/tenant/region]
    MODEL --> OUTPUT[Output classification and safe response]
    MODEL --> TEL[Provider telemetry/retention per contract]
    RETRIEVE --> INDEX[(Vector index / embedding store)]
    INDEX --> BACKUP[(Replicas and backup)]
    OUTPUT --> LOGS[Local app traces: metadata-only]
    TEL --> LIFE[Copies/retention/requests ledger]
    BACKUP --> LIFE
    LOGS --> LIFE
~~~

### 18.2. Mô hình không cần full identity data

Nếu tác vụ là trả lời “đơn hàng giao khi nào”, tool chỉ cần **order safe ref, status, delivery window, error reason code** theo quyền. Không gửi **full contact, KYC scan, payment token, notes** vào model chỉ vì SDK nhận một JSON object lớn.

### 18.3. Model routing và fallback

Một router có thể chuyển requests từ provider/region A sang B khi load cao. Điều này có thể thay **recipient, lawful mechanism, data use terms và logs**. Đặt **approved destination policies và fail-safe**, không fallback sang unapproved provider để giữ latency.

### 18.4. Embedding không mặc định anonymous

Embedding của tickets, resumes hoặc medical notes có thể tiết lộ/cho phép suy luận source. Index và vector store ở quốc gia khác có thể thuộc transfer scope theo luật áp dụng. Cần **source classification, access controls, retention, deletion/correction propagation, model/provider contract**.

### 18.5. Training/data use là mục đích khác inference

Dữ liệu được gửi để **inference cho user task** không tự được phép dùng cho **model training, evaluation, human review hoặc marketing**. Xem **exact product/account settings, contract, processor role và onward transfers**; không tự khẳng định không dùng cho training nghĩa là zero retention hoặc data never leaves region.

### 18.6. Developer tools cũng là recipient

Một AI coding assistant đọc **production SQL logs, support tickets hoặc source repo** có thể tạo transfer. Áp **synthetic-first, approved tenant/provider, workspace scoping và safe diagnostic snippets**, không gửi raw customer evidence qua personal account.

## 19. Logs, security monitoring và diagnostic transfers

Công cụ quan sát hệ thống có thể xuất những dữ liệu mà nhóm phát triển không coi là business payload: **query params, error details, request bodies, headers, IP/device identifiers, user IDs, tokens và signed URLs**.

### 19.1. Nguyên tắc log trước transfer

| Nhu cầu điều tra | Nên gửi | Không gửi mặc định |
| --- | --- | --- |
| API latency | Route template, status, latency bucket | Full URL có email/query PII |
| DLP enforcement | Safe policy/decision/category codes | Raw matched customer values |
| Database performance | Query fingerprint, row-count bucket | SQL bind params đầy đủ |
| Authentication failure | Event class, safe principal ref | Password, token, cookie |
| Support incident | Error class, synthetic reproduction | Heap/core dumps toàn bộ |
| Cloud object operation | Safe asset ref, region/action | Full signed object URL |
| AI request diagnostics | Model route, token count, safe error | Raw prompt, tool rows, file bytes |
| Data transfer audit | Origin/destination/recipient refs, outcome | Raw source records |

### 19.2. Collector-side redaction chưa đủ

Nếu application log full HTTP body rồi collector ở quốc gia B redact, **dữ liệu đã được gửi sang B trước redaction**. Tối thiểu hóa **ngay ở app/SDK/sidecar trong vùng nguồn được duyệt**, kiểm actual logging defaults, error paths và tracing.

### 19.3. Security monitoring cần cân bằng

Một số logs phục vụ **phát hiện gian lận/incident** có thể cần identifiers. Dùng **scoped secure audit domain, allowed fields, access restriction và retention**; không bỏ hoàn toàn evidence một cách không cần thiết, nhưng cũng không copy toàn customer DB vào general SIEM.

### 19.4. Vendor breach telemetry

Khi điều tra sự cố, vendor có thể yêu cầu HAR/PCAP/core dumps. Đây là **new data transfer activity**; chỉ tạo **minimal sanitized artifact hoặc restricted transfer** với approval, purpose, recipient, retention và evidence. Việc vendor “cần debug” không là quyền nhận mọi dữ liệu.

## 20. Encryption, key grants và người có thể truy cập plaintext

Đánh giá technical safeguards phải xét **actual ability to access/decrypt**, không chỉ trạng thái encrypt checkbox.

### 20.1. Ba câu hỏi về key

1. **Ai sở hữu hoặc kiểm soát key/grants?** Exporter, processor, cloud provider hay key service?
2. **Ai có thể yêu cầu decrypt ở runtime?** API role, support admin, integration, model processing?
3. **Keys và plaintext copies tồn tại ở đâu?** Backups, memory, logs, temp, DR, derived stores?

### 20.2. Key ở quốc gia A chưa đủ

Nếu compute ở B có quyền gọi KMS A để decrypt raw personal data, provider/recipient ở B vẫn có thể nhìn thấy plaintext. AAD/encryption context và KMS grants cần bind **tenant, purpose, resource class**, nhưng cũng không thay legal transfer mechanism.

### 20.3. Field-level encrypted payload

Một số fields có thể encrypt riêng trước khi chuyển. Nếu bên nhận không cần plaintext, kỹ thuật này có thể giảm exposure; nếu bên nhận cần decrypt để xử lý, **decryption boundary** vẫn phải review. Metadata như identifiers, lengths, timing, sender, partition keys có thể còn linkable.

### 20.4. Confidential computing/TEE và technical claims

Một số công nghệ hạn chế access trong runtime, nhưng **remote attestation, key release, side-channel, debug features và provider control plane** cần kiểm cụ thể. Không tự suy công nghệ này loại bỏ mọi transfer obligations.

### 20.5. Biện pháp bổ sung phải phù hợp rủi ro

Tùy luật và TIA, technical/organizational measures có thể cần **encryption với key custody thích hợp, pseudonymization, access restrictions, audit, transparency, split processing hoặc no-transfer architecture**. Không có một “SCC + AES-256” công thức cố định cho mọi mục đích.

## 21. Cross-border APIs, webhooks và message queues

Một message nhỏ có thể là transfer nếu nó chứa personal/linkable data, hoặc nếu key/header/route tiết lộ dữ liệu.

### 21.1. Webhook tối thiểu

Anti-pattern: sự kiện `ShipmentStatusChanged` gửi full CustomerEntity với tên, số điện thoại, địa chỉ, payment data và fraud notes. Thiết kế tốt hơn là **status, safe shipment ref, time window, approved reason code** cho subscriber chung; tạo **recipient-specific restricted handoff** nếu carrier cần contact.

### 21.2. Message envelope

| Thành phần | Rủi ro | Biện pháp |
| --- | --- | --- |
| Topic/queue | Tenant/user name trong tên | Static approved naming |
| Partition key | Email/phone | Scoped opaque key |
| Headers | Token, user ID, trace baggage | Strict allowlist, no secrets |
| Payload | Full entity/free text | Explicit projection/categories |
| Retry/DLQ | Raw duplicated content | Restricted TTL and sanitized errors |
| Broker replica | Cross-region byte copies | Region/access/backup mapping |
| Consumer bridge | Unknown fields forwarded | Reconstruct approved projection |
| Connector | Onward transfer to SaaS | Exact consumer/processor review |

### 21.3. Authentication vs record authorization

mTLS/OAuth service-to-service xác nhận principal, nhưng không chứng minh event là **đúng tenant/record/purpose**. Producer phải có **source-side business authorization**, consumer kiểm **approved purpose và current source state** khi cần, không forward tất cả data do topic read.

### 21.4. Retry có thể thay destination

Một webhook thất bại có thể được **replayed sau khi vendor đổi endpoint/region**, trong khi data subject đã yêu cầu xóa. Retry/redrive phải kiểm **current recipient, contract, source lifecycle, expiry và action scope**, không chỉ nguyên payload cũ.

### 21.5. Delivery ACK không là xác nhận xử lý

HTTP 202/200 có thể chỉ cho biết server nhận request. Không tự nói vendor đã **xóa hoặc dùng đúng purpose**. Lưu **sent, acknowledged, processed, confirmed disposition và unknown** riêng nếu quy trình cần.

## 22. Third-party exports và bulk data transfers

Bulk exports có **blast radius** lớn hơn một API response, cần **action-specific authorization và review of necessity**.

### 22.1. Mẫu chống over-export

Một đối tác finance yêu cầu báo cáo settlement, nhưng application xuất **toàn bảng orders với phone, full address, identity scan URL**. Một contract cho settlement chỉ cần **invoice ref, amount/currency, settlement date/status và approved minimal reconciliation key**. Nên tạo **dedicated export projection**, không tái dùng admin CSV toàn năng.

### 22.2. Giới hạn không chỉ mỗi request

Nếu limit mỗi API 1.000 rows nhưng có thể gọi 10.000 lần, tổng transfer vẫn toàn dataset. Cần **per-task window/cumulative count/byte budgets, purpose token, recipient restrictions và anomaly detection**, với ngoại lệ được phê duyệt cho legitimate bulk processes.

### 22.3. Staging cũng là transfer surface

Export pipeline có thể tạo file tạm ở **warehouse, object bucket, CI runner hoặc personal drive** trước khi gửi đối tác. Staging phải có **approved location, encryption, IAM, TTL, owner và copy inventory**; ưu tiên source-side minimization trước khi ghi bản tạm.

### 22.4. Khi endpoint vendor có lỗi

Không fallback sang **personal email, public file link hoặc unapproved region** để hoàn thành deadline. Có thể **queue minimal approved artifact in restricted store**, tiếp tục khi recipient được xác nhận hoặc chọn business workaround không dùng dữ liệu nhạy.

## 23. Onward transfer và thay đổi subprocessors

Một flow đã được phép tới vendor A có thể phát sinh flow A→B khi vendor dùng **subprocessor, analytics SDK, customer support, offsite backup hoặc AI service**.

### 23.1. Registry dữ liệu đi tiếp

| Field | Lý do |
| --- | --- |
| Primary recipient legal entity | Ai ban đầu chịu trách nhiệm |
| Subprocessor legal entity | Ai tiếp tục nhận |
| Subprocessor purpose | Tác vụ cụ thể và data necessity |
| Data categories/fields | Những gì đi qua hop này |
| Destination/access locations | Storage, processing, support |
| Mechanism/safeguards | Đã được Legal review ở hop phù hợp chưa |
| Contract/authorization version | Có hiệu lực thời điểm nào |
| Retention/return-delete rule | Bản sao được giữ bao lâu |
| Onward-sharing restriction | Có được chia tiếp không |
| Change notification/approval | Khi entity/region/feature đổi |
| Evidence status | Verified, pending, unknown |

### 23.2. Một vendor có thể thêm bên thứ ba mà không đổi API

External API endpoint và JSON schema vẫn như cũ, nhưng vendor bật **new monitoring provider hoặc data labeling subcontractor**. Chỉ test API không phát hiện. Cần **contractual notification, provider registry, periodic review và actual processing evidence**.

### 23.3. Cấm onward transfer chung chung có thể không thực tế

Một số chức năng cần cloud hosting, email delivery hoặc fraud checks. Thiết kế hợp lệ là **approved, flow-down obligations, scoped categories, destination and retention**, không nói “không subprocessor” trong khi kiến trúc đã dùng nhiều third parties.

### 23.4. Phạm vi audit

Quyền audit có thể giới hạn theo hợp đồng; chứng cứ có thể là báo cáo, certifications, access logs, attestations hoặc targeted testing. Nếu không quan sát được actual subprocessor copies, báo **provider-attested/pending** chứ không claim verified physical deletion.

## 24. Data subject rights, transparency và transfer

Các yêu cầu **truy cập, chỉnh sửa, hạn chế, xóa hoặc phản đối** có thể liên quan tới dữ liệu đã đi qua nhiều quốc gia và processors, tùy luật áp dụng.

### 24.1. Rights workflow gắn copy graph

1. Xác minh request/identity qua kênh phù hợp.
2. Xác định **record classes và data owners**.
3. Tìm source và **recipients/subprocessors/derived copies** trong transfer register.
4. Phân biệt **normal processing vs scoped preservation/holds**.
5. Gửi yêu cầu correction/deletion/restriction tới processors theo contract/legal duty.
6. Theo dõi **request received, acknowledged, actioned, verified, unable/exception và unknown**.
7. Ngăn **new transfer/replay** dữ liệu đã không còn purpose/authorization.
8. Áp deletion/correction ledger khi **cache rebuild/DR restore**.
9. Cung cấp response/records theo privacy/legal process; không lộ dữ liệu người khác.

### 24.2. Data subject notice khác consent kỹ thuật

Nếu luật yêu cầu thông báo về recipients/countries/categories, thông tin cần **đúng actual flows và thay đổi**. Không dùng tên vendor chung rồi giấu subprocessor đi tiếp khi nghĩa vụ yêu cầu minh bạch. Phạm vi notice và cơ chế hợp lệ phải do Legal đánh giá.

### 24.3. Correction không chỉ ở source

Một score/AI embedding/warehouse export có thể tiếp tục phản ánh địa chỉ hoặc trạng thái cũ dù source đã sửa. Cần **lineage và propagation**, không chỉ update DB primary.

### 24.4. Tránh log raw dữ liệu trong request handling

Một privacy case có thể chứa **documents/ID/third-party responses**. Audit thường chỉ cần **safe request ref, records/categories, processor actions, timestamps và evidence status**, raw evidence nếu bắt buộc được lưu restricted theo retention/hold riêng.

## 25. Retention, deletion, legal holds và DR restore

Chuyển dữ liệu ra quốc tế tạo các bản sao có retention khác nhau: **primary store, cache, search index, analytics extract, retry/DLQ, log, support attachment, AI/vector index, backup và external download**.

### 25.1. Retention theo record class và purpose

| Copy | Rủi ro | Governance |
| --- | --- | --- |
| Primary recipient store | Lưu lâu sau task | Contract retention/expiry |
| Application/cache | Stale authorization | TTL/invalidations |
| Search/analytics | Re-identification và copies | Lineage/row deletion |
| Message retries/DLQ | Payload duplicate | Restricted TTL/readback |
| Support logs | Raw request content | Source minimization, scoped audit |
| AI prompt/trace | Derived sensitive data | Contract, retention, deletion |
| Provider backups | Historical versions | Backup lifecycle and restore obligations |
| External exports | Recipient-owned CSV | Processor follow-up/evidence |
| Immutable archives | Không xóa từng record ngay | Hold/records exception and eventual disposition |
| DR replica | Old source/permissions | Restore-time current policy checks |

### 25.2. Hold không cho phép secondary use

Một record có legal hold có thể cần **preserved access restrictions**, nhưng không vì thế được đưa vào marketing, model training hay partner export. Hold có **scope, authority và review**, không là wildcard permission.

### 25.3. Delete ACK khác xóa tất cả bản sao

Một API delete response có thể chỉ xác nhận **request accepted hoặc primary row removed**. Kết quả nên có **per-copy/provider disposition evidence**, phân biệt backup retention, external downloads và unknown processors. Không hứa toàn bộ byte đã bị xóa khỏi mọi nơi khi không có khả năng xác minh.

### 25.4. Restore có thể hồi sinh data đã xóa

Một backup ở region C được restore khi disaster xảy ra có thể chứa **old consents, revoked access grants, expired records và outdated transfer scopes**. Restore vào **isolated environment**, áp current deletion/consent/ACL/label/retention ledger, scan trước khi mở quyền truy cập hoặc bật consumer replay.

### 25.5. Crypto erasure có giới hạn

Khi key domain dùng chung cho nhiều datasets, xóa key có thể phá phục hồi các records phải giữ. Với plaintext exports/caches còn tồn tại, xóa key không giải quyết. Cần chọn **per-data/tenant key design, retention operations và evidence** theo hệ thống thật.

## 26. Incident response cho chuyển dữ liệu sai quốc gia/recipient

Một sự cố có thể là **upload customer CSV lên personal workspace, DR backup replicate sang unapproved region, AI fallback gửi prompt ngoài contract hoặc support account đọc restricted case sai scope**.

### 26.1. Các bước điều tra

1. **Detect and preserve safe evidence:** source refs, categories, policy, time window, region/recipient.
2. **Contain:** dừng new transfer, revoke share/API credentials, restrict recipient access nếu có thể.
3. **Classify actual payload:** raw PII, secrets, financial, identity document, derived categories.
4. **Map exposure:** broker logs, region replicas, support downloads, AI prompt traces, backups, subprocessors.
5. **Check legal/contract response duties:** Legal/Privacy/IR đánh giá notification/reporting theo luật và hợp đồng đang áp dụng.
6. **Credential-specific response:** validate/revoke/rotate secrets nếu cần.
7. **Request recipient action:** restrict, delete, secure return, investigate onward transfer; track acknowledgment and verification.
8. **Fix root cause:** egress allowlist, source projection, IAM, region policy, feature routing.
9. **Review controls:** change tests, transfer register, TIA, vendor terms và exceptions.
10. **Report residuals:** không khẳng định toàn bộ downloaded copies đã bị thu hồi nếu không có evidence.

### 26.2. Không tự suy “wrong region” bằng IP lookup

IP geo-location, proxy endpoints và cloud service front doors có thể khác **actual storage/processing/access jurisdiction**. Dùng **provider resource/config/evidence, contracts, observed traffic và vendor confirmation**; xử lý những phần chưa xác minh là UNKNOWN.

### 26.3. Sự cố có thể phát sinh từ label sai

Nếu một file identity scan bị đánh nhãn INTERNAL, share policy có thể allow dù destination được duyệt cho INTERNAL. Root-cause gồm **classification provenance, source integrity, policy enforcement, human approval và recipient scope**, không chỉ rule về country.

### 26.4. Báo cáo có phạm vi

Có thể nói “đã chặn outbound API từ service X tới tenant không duyệt và xác minh permission revoke trên current object”. Không nói “dữ liệu không bị truy cập” nếu trước revoke có request logs chưa đầy đủ hoặc bên nhận đã download file.

## 27. Transfer register: hồ sơ bắt buộc cho quản trị

Một transfer register tốt không phải danh sách tên vendor mà là **mối liên hệ versioned giữa mục đích, nguồn dữ liệu, quyền bên nhận, quốc gia, safeguards và vòng đời**.

### 27.1. Mô hình record tối thiểu

~~~json
{
  "transfer_id": "xf-safe-2026-001",
  "business_task_ref": "approved-shipment-handoff",
  "exporter_entity_ref": "trusted-exporter-entity",
  "importer_entity_ref": "verified-carrier-processor",
  "role_relationship": "controller_to_processor_illustrative",
  "source_asset_ref": "shipment-contact-projection",
  "source_version_ref": "v12",
  "label": "CONFIDENTIAL",
  "categories": ["personal_contact", "linkable_identifier"],
  "purpose_ref": "active-delivery-only",
  "origin_jurisdiction_ref": "jurisdiction-a",
  "destination_jurisdiction_refs": ["jurisdiction-b"],
  "storage_region_refs": ["region-b-approved"],
  "support_location_refs": ["approved-support-scope"],
  "subprocessor_register_ref": "carrier-subprocessor-v4",
  "mechanism_ref": "legal-reviewed-transfer-mechanism-v7",
  "impact_assessment_ref": "risk-review-v3",
  "contract_ref": "approved-processor-agreement-v6",
  "technical_safeguards_ref": "minimal-contact-tokenized-access-v2",
  "field_projection_ref": "active-shipment-contact-v3",
  "approval_ref": "approval-with-expiry-v2",
  "retention_rule_ref": "carrier-handoff-purpose-retention",
  "deletion_followup_ref": "copy-ledger-current",
  "evidence_status": "VERIFIED_IN_APPROVED_SCOPE"
}
~~~

Tất cả refs/countries trên là **giá trị minh họa**, không phải bằng chứng một transfer thật đã được duyệt. `evidence_status` chỉ nên dùng sau **contract/config/runtime/readback** thực, không đặt sẵn giá trị verified cho production.

### 27.2. Tách transfer register và raw payload

Register cần **data categories/field codes/safe asset refs**, không cần lưu raw phone, passport, account numbers hoặc full model prompts. Một register chứa raw data sẽ tạo một central sensitive dataset mới và có thể phải quản trị transfer riêng.

### 27.3. Versioned approvals

Một flow được duyệt với **recipient A, region B, field set C và contract D** không cho phép tự thay recipient E hoặc gửi thêm identity docs. Bind approval tới **schema, purpose, scope, version, recipient, contract và expiry**.

### 27.4. Một cửa sổ kiểm chứng

Lưu **approved/active/expired, observed action, recipient ACK, verified disposition, residual/unknown** tách biệt. Nhân sự audit cần biết **what happened vs what was authorized**, không chỉ checkbox “SCC signed”.

## 28. Policy-as-code cho chuyển dữ liệu quốc tế

Policy YAML này là **mô hình nội bộ minh họa** để liên kết business authorization, classification, transfer review và runtime controls. Đây **không phải văn bản pháp luật, không phải cấu hình có thể nạp trực tiếp vào DLP/CASB/SWG/cloud IAM**, và không phải một cơ chế chuyển quốc tế hợp lệ tự thân. Những `*_ref` phải được xác minh bởi các chủ sở hữu phù hợp và điều kiện pháp lý cụ thể.

~~~yaml
policy_id: international-transfer-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Third-party
topic: International transfer

sources_of_truth:
  data_catalog: verified-field-record-category-and-label-registry
  actor_identity: current-actor-and-service-identity
  authorization: trusted-tenant-resource-action-and-purpose-policy
  processor_register: approved-entity-role-and-subprocessor-catalog
  jurisdiction: current-legal-jurisdiction-and-transfer-register
  transfer_mechanisms: legal-reviewed-mechanism-per-flow
  assessments: current-transfer-risk-and-impact-assessments
  contracts: effective-versioned-dpa-and-transfer-agreements
  cloud_inventory: actual-account-resource-location-configurations
  keys_and_access: verified-decrypt-support-and-iam-grants
  retention: reviewed-record-class-purpose-retention-registry
  deletion: current-correction-erasure-revocation-ledger
  legal_hold: approved-scoped-hold-registry

default_decisions:
  absent_business_purpose: DENY
  absent_actor_or_resource_authorization: DENY
  unknown_classification_or_source: RESTRICT_AND_REVIEW
  unknown_destination_entity_or_tenant: DENY
  unapproved_destination_location: DENY_FOR_SENSITIVE_DATA
  unverified_transfer_mechanism: REVIEW_OR_DENY
  expired_contract_or_assessment: REVIEW_OR_DENY
  unresolved_onward_subprocessor: REVIEW_OR_DENY
  expired_source_or_purpose: DENY_NEW_TRANSFER
  client_asserted_public_label: DO_NOT_TRUST
  unable_to_scan_sensitive_content: UNKNOWN_NOT_CLEAN
  failover_to_unapproved_region: DENY_FOR_SENSITIVE_DATA
  raw_secrets_in_business_payload: DENY_AND_INCIDENT_REVIEW
  transport_acknowledgment: NOT_DISPOSITION_PROOF
  unsupported_scope: RESTRICT_AND_ESCALATE

taxonomy:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - published_content
    - operational_metadata
    - pseudonymous_identifier
    - personal_contact
    - personal_location
    - financial_record
    - identity_document
    - authentication_secret
    - unstructured_personal_content
    - derived_sensitive
  mixed_data:
    policy: evaluate-effective-categories-and-combined-inference
  encrypted_data:
    policy: retain-underlying-classification
  reclassification:
    require_verified_owner_provenance: true

flow_contracts:
  - id: shipment-status-api
    owner_ref: shipping-service-owner
    action: API_RESPONSE
    source_ref: shipment-status-projection
    purpose_ref: customer-authorized-status-view
    field_allowlist:
      - shipment_safe_ref
      - status_code
      - delivery_window
    required_conditions:
      - authenticated_actor
      - trusted_tenant
      - current_shipment_relationship
      - source_not_deleted
    allowed_recipient_refs:
      - approved-status-service-tenant
    categories:
      - pseudonymous_identifier
      - operational_status
    max_records_per_request: 1
    consent_processing_basis_review_ref: applicable-basis-reviewed
    international_transfer_review_ref: flow-specific-reviewed
    no_raw_customer_profile: true

  - id: carrier-contact-handoff
    owner_ref: approved-delivery-data-owner
    action: PARTNER_EXPORT
    source_ref: active-shipment-contact-projection
    purpose_ref: deliver-assigned-active-shipment
    required_conditions:
      - exact_carrier_assignment
      - current_delivery_window
      - trusted_tenant_and_record_authorization
      - approved_necessity_and_field_projection
      - exact_processor_entity_and_tenant
      - approved_storage_support_and_subprocessor_locations
      - current_contract_transfer_assessment_and_mechanism
    allowed_field_classes:
      - safe_shipment_reference
      - approved_delivery_contact_token
      - coarse_delivery_window
    forbidden_field_classes:
      - identity_document
      - payment_token
      - fraud_investigation_notes
      - unrelated_customer_history
    special_controls:
      - explicit_export_action_authorization
      - recipient_contract_and_onward-transfer-binding
      - transfer_byte_record_and_time_budget
      - token_scoped_resolver_or_source_side_minimization
      - short_access_expiry
      - local_and_recipient_copy_registry
      - access_and_disposition_readback_when_available
    fallback: NO_TRANSFER_OR_RESTRICTED_REVIEW

  - id: telemetry-international
    owner_ref: platform-observability-owner
    action: OBSERVABILITY_EXPORT
    purpose_ref: approved-operational-health-monitoring
    allowed_categories:
      - operational_metadata
    approved_fields:
      - service_operation_code
      - error_class
      - safe_policy_version
      - latency_bucket
      - result_size_bucket
    forbidden_fields:
      - raw_http_request
      - full_sql_bind_parameters
      - credentials_and_cookies
      - real_customer_contact
      - signed_data_urls
    pre-export_redaction_required: true
    sink_and_region_review_required: true

  - id: ai-support-summary
    owner_ref: approved-ai-support-product-owner
    action: AI_MODEL_REQUEST
    purpose_ref: explain-current-support-case
    required_conditions:
      - current_case_assignment
      - tenant_and_record_acl
      - exact_model_provider_tenant_and_region
      - training_and_retention_terms_reviewed
      - approved_derived_data_classification
      - no_raw_case_history_by_default
    approved_fields:
      - case_safe_ref
      - approved_issue_type_code
      - allowed_case_summary
      - current_status_code
    denied_fields:
      - identity_document
      - live_authentication_secret
      - full_customer_profile
      - unrelated_private_notes
    failover:
      unapproved_provider_or_region: DENY

transfer_mechanism:
  per_flow_legal_review_required: true
  no_global_mechanism_from_provider_brand: true
  legal_basis_not_equal_transfer_mechanism: true
  processing_and_transfer_requirements_independent: true
  contract_safeguards_and_impact_assessment_versioned: true
  derogations_require_case_specific_legal_approval: true
  applicable_local_requirements_reviewed: true
  reassess_if_relevant_jurisdiction_or_role_changes: true

recipients_and_onward:
  identity: exact_legal_entity_tenant_account
  prohibit_personal_workspace_fallback: true
  approved_subprocessors_only: true
  country_region_support_and_backup_locations_checked: true
  recipient_purpose_and_field_class_whitelist: true
  new_subprocessor_change_requires_review: true
  recipient_readback_and_audit_as_contractually_available: true

enforcement:
  before_export:
    - authenticate_actor_and_trusted_service
    - verify_task_resource_tenant_and_purpose
    - verify_classification_source_version_and_lifecycle
    - build_minimum_field_row_time_projection
    - verify_transfer_review_mechanism_and_current_contract
    - verify_exact_recipient_and_onward_destinations
    - verify_technical_and_organizational_safeguards
    - enforce_max_rows_bytes_time_and_destination
  during_transfer:
    - approved_network_and_identity_route
    - encryption_and_key_controls_for_risk
    - no_sensitive_fields_in_headers_urls_or_logs
    - stable_operation_and_idempotency_refs
  after_transfer:
    - record_actual_destination_and_safe_result
    - reconcile_recipient_copies_and_external_acknowledgment
    - apply_retention_and_restriction
    - track_deletion_corrected_source_and_restore
    - report_pending_and_unknown_residuals

telemetry:
  allowed:
    - safe_flow_ref
    - transfer_policy_version
    - label_and_category_codes
    - purpose_code
    - approved_recipient_ref
    - approved_jurisdiction_code
    - dataset_projection_ref
    - safe_operation_ref
    - row_count_and_byte_size_buckets
    - enforcement_outcome
    - evidence_state
  prohibited:
    - raw_customer_values
    - identity_document_bytes
    - live_authentication_secret
    - entire_export_payload
    - raw_signed_url
    - unrestricted_error_snippets

lifecycle:
  track:
    - source_and_export_artifact
    - destination_store_and_index
    - vendor_support_copy_and_download
    - logs_and_error_reports
    - model_prompt_vector_and_tool_context
    - retries_dlq_and_warehouse_exports
    - replicas_and_backups
  restore_rechecks_current_deletion_acl_label_retention: true
  hold_preservation_separate_from_new_use: true
  no_unverified_global_erasure_claim: true

review_triggers:
  - source_field_category_or_volume_change
  - new_legal_entity_or_contract_role
  - new_country_region_processor_or_subprocessor
  - new_support_or_admin_access_location
  - cloud_failover_or_replication_change
  - model_provider_routing_or_data_use_change
  - new_export_webhook_or_oauth_integration
  - changed_key_custody_or_decrypt_grant
  - transfer_related_incident_or_law_change
  - retention_deletion_or_hold_change
~~~

### 28.1. “APPROVED_POLICY” không có nghĩa mọi transfer đã hợp lệ

Khi policy chưa được triển khai ở source/gateway/IAM, một SDK có thể vẫn gửi raw JSON tới vendor. Cần **effective runtime configuration, data contract tests, recipient review và observed flow evidence**, không chỉ versioned YAML.

### 28.2. Legal review là dịch vụ thực, không là flag client

Một HTTP request chứa `transferApproved=true` do user cung cấp không được thay **current approved flow review**. Authorization engine cần tra **trusted transfer register**, check version/expiry/roles/recipient và fail-safe khi missing.

### 28.3. Cơ chế thay thế phải giảm dữ liệu thực

Nếu không có authorized transfer mechanism hoặc recipient chưa approved, nên **không chuyển, xử lý tại nguồn, trả aggregate hoặc safe status** khi đáp ứng business need; không mã hóa raw dump rồi đưa lên personal cloud với giả định mọi điều kiện đã đủ.

## 29. Pseudocode: quyết định trước khi gửi dữ liệu xuyên biên giới

Đây là **Python-like pseudocode**: interface giả định cho data catalog, authz, contract, transfer review, recipient và gateway. Mục tiêu là diễn tả logic quyết định, **không phải mã triển khai thực hoặc kết luận tuân thủ pháp luật**. Production phải xem concurrency, failure modes, provider SDK, transaction isolation và governance chi tiết.

~~~python
def evaluate_international_transfer(actor, task_ref, source_ref, dest_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved(task_ref, identity)
    if task is None:
        return {"decision": "DENY", "safe_reason": "task_unavailable"}

    source = services.catalog.current_asset(
        source_ref, tenant_scope=identity.tenant_safe_ref
    )
    if source is None or source.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "safe_reason": "source_unavailable"}

    if not services.authz.can_transfer_for_purpose(
        identity=identity,
        task=task,
        asset=source,
        action="INTERNATIONAL_TRANSFER",
    ):
        return {"decision": "DENY", "safe_reason": "no_export_authority"}

    classification = services.classification.verified_for_version(
        source.safe_ref, source.version
    )
    if classification is None or classification.state != "VERIFIED":
        return {"decision": "REVIEW", "safe_reason": "unverified_category"}

    destination = services.recipients.verified_exact_entity_tenant(dest_ref)
    if destination is None:
        return {"decision": "DENY", "safe_reason": "recipient_not_verified"}

    # Processing purpose, legal basis, international mechanism và
    # các nghĩa vụ địa phương là các kiểm độc lập, không hoán đổi.
    if not services.purpose.processing_permitted(
        task, classification.categories, source, destination
    ):
        return {"decision": "DENY", "safe_reason": "processing_not_permitted"}

    review = services.transfer_register.active_review_for(
        source=source,
        task=task,
        classification=classification,
        recipient=destination,
        origin=source.jurisdiction_ref,
        destinations=destination.verified_locations,
        current_contract=destination.current_contract_ref,
    )
    if review is None or not review.covers_actual_flow:
        return {"decision": "REVIEW", "safe_reason": "transfer_review_missing"}

    if not services.legal_policy.is_transfer_mechanism_effective(
        review, task, source, destination
    ):
        return {"decision": "DENY", "safe_reason": "mechanism_not_approved"}

    if not services.security.safeguards_satisfy_review(
        review=review,
        source=source,
        recipient=destination,
    ):
        return {"decision": "DENY", "safe_reason": "safeguards_insufficient"}

    if not services.subprocessors.current_chain_is_approved(
        review, destination
    ):
        return {"decision": "REVIEW", "safe_reason": "onward_transfer_change"}

    projection = services.data_contracts.approved_minimal_projection(
        task, source, destination, classification.categories
    )
    if projection is None:
        return {"decision": "DENY", "safe_reason": "no_minimal_projection"}

    if not services.budgets.within_authorized_flow_limits(
        task, projection, destination
    ):
        return {"decision": "DENY", "safe_reason": "data_scope_exceeded"}

    services.audit.metadata_only(
        event_code="TRANSFER_EVALUATED",
        safe_source_ref=source.safe_ref,
        flow_ref=review.safe_flow_ref,
        policy_version=review.policy_version,
        recipient_safe_ref=destination.safe_ref,
        category_codes=classification.categories,
        decision="ALLOW_SCOPED",
    )
    return {
        "decision": "ALLOW_SCOPED",
        "approved_flow_ref": review.safe_flow_ref,
        "source_version": source.version,
        "projection_ref": projection.safe_ref,
        "recipient_ref": destination.safe_ref,
        "approval_version": review.version,
        "expires_at": review.valid_until,
    }
~~~

### 29.1. Không dùng country heuristic thay legal review

Logic trên không có `if region in [X,Y]: ALLOW`. Country có thể là một yếu tố nhưng một transfer cần **đúng legal entity, roles, data fields, tasks, onward parties và cơ chế được review**. Luật thay đổi phải kích hoạt review, không hardcode vĩnh viễn vào code.

### 29.2. Kiểm nguồn và content trước khi xuất

Một source record có thể chứa **free-text PII/secret** không được registry phát hiện. Quyết định chỉ hợp lệ trong **scope coverage của classification/projection controls**. Khi data không inspect được, **REVIEW/RESTRICT**; không cho raw export để downstream tự phân loại.

### 29.3. Authorization không được dựa trên tên account

Nếu tên `trusted-vendor-asia` nhưng account thực thuộc personal tenant hoặc auto-failover sang region khác, decision sai. Verify **immutable trusted identifiers, effective deployment configuration và contract identity**.

## 30. Pseudocode: xuất dữ liệu tối thiểu, chuyển và ghi nhận kết quả

Một plan được phê duyệt vẫn có thể trở nên stale trước khi gửi. Cần **revalidate và ràng buộc source version, recipient, projection, policy and operation idempotency**.

~~~python
def execute_scoped_transfer(approved_plan, actor, services):
    if not services.transfer_gate.revalidate_plan(approved_plan, actor):
        return {"status": "DENIED_OR_REVIEW"}

    with services.operations.idempotent_operation(approved_plan) as operation:
        if operation.completed:
            return services.responses.safe_status(operation.safe_ref)

        source = services.catalog.current_version(approved_plan.source_ref)
        if source is None or source.version != approved_plan.source_version:
            return {"status": "REVIEW_SOURCE_VERSION_CHANGED"}

        recipient = services.recipients.current_verified(
            approved_plan.recipient_ref
        )
        if recipient is None or not services.transfer_gate.approved_route_matches(
            approved_plan, recipient
        ):
            return {"status": "DENIED_RECIPIENT_CHANGED"}

        # Source-side projection: không gửi nguyên CustomerEntity
        # rồi đợi vendor loại fields.
        data = services.query_engine.read_minimum_approved_dataset(
            source=source,
            projection_ref=approved_plan.projection_ref,
            authorized_task=approved_plan.task_ref,
        )

        if not services.projection_validator.passes_schema_category_limits(
            data, approved_plan
        ):
            return {"status": "REVIEW_DATA_OUTSIDE_APPROVED_SCOPE"}

        artifact = services.secure_transfer.stage_minimal_if_required(
            data=data,
            approved_region=approved_plan.staging_region_ref,
            lifecycle_rule=approved_plan.staging_retention_ref,
            key_policy_ref=approved_plan.key_policy_ref,
        )
        # Staging artifact là một bản sao cần owner/TTL/copy ledger riêng.
        services.copy_ledger.register_safe_metadata(
            artifact, approved_plan, source.version
        )

        transport_receipt = services.egress.send_to_exact_recipient(
            artifact=artifact,
            recipient=recipient,
            route_ref=approved_plan.egress_route_ref,
            operation_ref=operation.safe_ref,
        )

        services.operations.record_transport_ack_only(
            operation.safe_ref, transport_receipt.safe_status_code
        )

    # ACK mạng không là bằng chứng recipient đã xóa hay xử lý xong.
    return {
        "status": "TRANSFER_ACK_PENDING_RECIPIENT_OUTCOME",
        "operation_ref": operation.safe_ref,
    }


def reconcile_transfer_and_copies(flow_ref, services):
    for copy in services.copy_ledger.current_copies(flow_ref):
        observed = services.recipients_or_stores.readback_if_authorized(copy)
        if observed is None:
            services.copy_ledger.mark_unknown(copy.safe_ref)
            continue
        if services.lifecycle.confirmed_disposition_within_scope(copy, observed):
            services.copy_ledger.mark_verified_in_scope(copy.safe_ref)
        else:
            services.copy_ledger.mark_pending_or_residual(copy.safe_ref)
~~~

### 30.1. Không giả tính nguyên tử xuyên nhà cung cấp

Giữa source read, object stage và partner API có thể có **race, timeout, duplicate sends, partial failures và unknown acknowledgments**. Dùng **operation IDs, idempotency keys, source version checks, bounded retries và reconciliation**, không báo tất cả hoàn tất ngay khi SDK trả `success`.

### 30.2. Staging phải tối thiểu

Nếu một API hỗ trợ streaming trực tiếp source-side projection, có thể giảm copy. Nếu cần artifact, lưu ở **approved jurisdiction, protected store, scoped IAM, encryption and short lifecycle**. Không để file CSV trong shared bucket hoặc developer Downloads không có purpose.

### 30.3. Nếu recipient thay đổi trong lúc chạy

Một DNS redirect, failover, vendor tenant switch hoặc contract expiry có thể làm plan cũ không còn hợp lệ. Revalidate **actual destination account/route/capabilities**, không chỉ URL substring. Traffic được mã hóa không tự giải quyết wrong recipient.

## 31. Reconciliation: kiểm soát khác nhau giữa intention, execution và outcome

Một flow được **approved** không chứng minh việc thực hiện đã đúng; một operation **accepted** không chứng minh recipient đã xóa; một dashboard có **0 violations** không chứng minh coverage đầy đủ.

### 31.1. State model

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: purpose, risk and legal review pass
    PROPOSED --> DENIED: no lawful/scoped path
    APPROVED --> EXECUTING: exact route/payload revalidated
    APPROVED --> EXPIRED: contract or task window ends
    EXECUTING --> ACKNOWLEDGED: transport accepted
    EXECUTING --> FAILED_OR_UNKNOWN: timeout/partial failure
    ACKNOWLEDGED --> PROCESSING_CONFIRMED: trusted recipient evidence
    ACKNOWLEDGED --> FOLLOWUP_PENDING: outcome not known
    PROCESSING_CONFIRMED --> DISPOSITION_PENDING: retention or deletion due
    FOLLOWUP_PENDING --> DISPOSITION_PENDING: recipient action requested
    DISPOSITION_PENDING --> VERIFIED_IN_SCOPE: readback/confident evidence
    DISPOSITION_PENDING --> RESIDUAL_UNKNOWN: outstanding copies/backup
    FAILED_OR_UNKNOWN --> FOLLOWUP_PENDING
    VERIFIED_IN_SCOPE --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
~~~

### 31.2. Bằng chứng theo từng bước

| Trạng thái | Có thể nói | Không thể suy |
| --- | --- | --- |
| Approved | Flow có approval trong scope | Data đã gửi hoặc vendor đã bảo vệ |
| Executing | Operation đang thực hiện | Không có duplicate partial send |
| Accepted/ACK | Recipient/transport nhận ở mức được báo | Dùng đúng purpose hoặc xóa |
| Processed confirmed | Recipient xác nhận processing trong scope | Không còn derivatives/backups |
| Disposition requested | Đã gửi yêu cầu xử lý bản sao | Đã xóa hết |
| Verified in scope | Một số copies có readback/evidence | Mọi external download không còn |
| Unknown/residual | Chưa xác minh đầy đủ | Không nhất thiết đã vi phạm |
| Denied | Control từ chối operation tại PEP | Không có đường khác bypass |

### 31.3. Evidence tối thiểu

Audit có thể ghi **safe flow/operation/source refs, approved field codes/categories, recipient legal entity code, jurisdiction code, contract/review version, enforcement result, timestamps, copy-state counts**. Không log raw phone, passport, full webhook payload hoặc live signed URLs để “chứng minh”.

### 31.4. Kiểm consumer và subprocessors

Trong một số trường hợp evidence chỉ là **vendor attestation** hoặc hợp đồng; trong trường hợp khác có thể kiểm **effective ACL, external share link, provider deletion status, scoped audit report**. Báo mức độ tin cậy, không biến tất cả thành `VERIFIED`.

## 32. CI/CD, IaC và runtime change gates

Một transfer policy cần được kiểm khi **schema, deployment, vendor, region, route hoặc credential quyền thay đổi**.

### 32.1. Hai tầng kiểm chính

1. **Static/config checks:** IaC regions, cloud policy, egress destination, API schemas, field labels, vendor allowlist, secret/log settings.
2. **Runtime checks:** actual tenant/account/region, effective IAM, outbound payload projection, key grants, provider failover route, access logs và recipient readback khi có.

Static PASS không bảo đảm **vendor changed support location** hoặc app dùng feature khác khi chạy.

### 32.2. Change pipeline minh họa

~~~mermaid
flowchart TD
    CHANGE[New integration / region / field / vendor feature] --> MAP[Map actor, source, categories and recipient]
    MAP --> PURPOSE[Verify purpose, field necessity and contract]
    PURPOSE --> LEGAL[Applicable-law and transfer mechanism review]
    LEGAL --> RISK[Risk/TIA and safeguards assessment]
    RISK --> STATIC[Schema, IaC, IAM, region and egress checks]
    STATIC --> TEST[Synthetic positive/negative integration tests]
    TEST --> SIGN[Owner, Security, Privacy approvals]
    SIGN --> CANARY[Canary limited scoped transfer]
    CANARY --> OBSERVE[Observe effective route/payload/access]
    OBSERVE --> RELEASE[Versioned release and evidence]
    PURPOSE -->|Outside purpose| BLOCK[Block/revise]
    LEGAL -->|No valid pathway| BLOCK
    RISK -->|Unmitigated risk| BLOCK
    TEST -->|FAIL/UNKNOWN high-risk| BLOCK
~~~

### 32.3. IaC không tự phân loại content

Chặn public buckets, chỉ cho approved regions và yêu cầu encryption là điều tốt, nhưng không chứng minh event payload không chứa **passport scan hoặc API token**. Thêm **schema field allowlist/source projection/data contract tests**.

### 32.4. Runtime drift

Có thể có **unmanaged vendor integrations, temporary support grants, OAuth apps, direct model SDK calls hoặc manual CSV exports**. Kiểm từng surface với owner và signal; ghi **unobserved/unknown** thay vì suy rằng không có transfer.

### 32.5. Rollback khi policy chặn nghiệp vụ

Nếu transfer gate lỗi, rollback nên chuyển sang **approved minimal local alternative, queued restricted store hoặc scoped time-bound exception**, không tắt global cross-border restrictions cho mọi customer data. Việc cấp exception vẫn cần legal basis và mechanisms trong scope, không phải một `skipLegal=true` tạm thời.

## 33. Test catalogue: negative, positive và resilience

Mọi kiểm thử nên sử dụng **synthetic records/tenants, fake credentials và vendor sandbox được duyệt**. Không gửi PII/credential production sang quốc gia khác để thử xem DLP có chặn hay không.

| ID | Test case | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Customer record không có business purpose | Deny |
| T02 | Actor có READ nhưng không EXPORT | Deny international transfer |
| T03 | User giả `classification=PUBLIC` | Trusted effective label wins |
| T04 | Label/category UNKNOWN | Review/restrict, không clean |
| T05 | Transfer mechanism chưa legal review | Deny/review |
| T06 | Processing basis phù hợp nhưng transfer mechanism thiếu | Deny/review |
| T07 | Transfer mechanism có nhưng purpose hết hạn | Deny |
| T08 | DPA hết hiệu lực, app retry tự động | Stop/hold/review |
| T09 | Approved entity nhưng sai SaaS tenant/account | Deny |
| T10 | Personal account cùng vendor domain | Deny unapproved recipient |
| T11 | Cloud region mặc định khác IaC | Detect and block config drift |
| T12 | Primary storage đúng, backup region sai | Flag backup transfer scope |
| T13 | Cross-region replication bật mới | Trigger review |
| T14 | DR restore vào unapproved country | Deny/restrict pre-serve |
| T15 | Support staff ngoài approved location đọc raw | Deny/session control and review |
| T16 | Support case screenshot có passport scan | Redact/restricted evidence |
| T17 | Active secret trong exported log | Block and incident/rotation assessment |
| T18 | HTTP URL query chứa customer email | Remove/minimize route logging |
| T19 | Model router fallback tới unapproved provider | Fail-safe or local alternative |
| T20 | AI prompt chỉ cần status nhưng có full CustomerEntity | Projection test FAIL |
| T21 | Vector index lưu wrong tenant chunks | ACL/recipient policy deny |
| T22 | SaaS OAuth app được cấp bulk contacts export | Scope/recipient review |
| T23 | New subprocessor region chưa review | Block new/onward flow where enforceable |
| T24 | Vendor agreement ghi approved nhưng technical ACL global | Effective access test FAIL |
| T25 | CLI export 100.000 rows thay 200 cần | Cumulative budget deny |
| T26 | 1000-row pagination lặp 500 lần | Per-task export budget |
| T27 | Partner webhook header có bearer token | Header allowlist deny |
| T28 | Message key là raw email | Key classification test FAIL |
| T29 | CDC before/after full personal record | Business event projection |
| T30 | DLQ replicate sang location chưa approved | Retention/location review |
| T31 | API SDK auto-captures request body trong traces | Metadata-only control FAIL |
| T32 | Analytics report group size 1 | Inference/small-group review |
| T33 | Encrypted PDF không inspect được | UNKNOWN/RESTRICTED review |
| T34 | BYOK key vẫn decryptable qua vendor compute | Key-access exposure assessment |
| T35 | Field-level encrypted payload nhưng metadata chứa phone | Content envelope check FAIL |
| T36 | Destination legal entity đổi khi vendor hợp nhất | Trigger legal/contract review |
| T37 | Acknowledgment 202 nhưng processor chưa xử lý | PENDING, not processed |
| T38 | Vendor delete ACK nhưng cached file còn | Disposition incomplete |
| T39 | External recipient đã download trước revoke | Record residual/incident follow-up |
| T40 | Data subject delete source, backup restore replays old event | Current deletion ledger blocks |
| T41 | Legal hold record đưa vào new marketing export | Preservation not authorization |
| T42 | Scan finds zero matches nhưng connector lost rights | Coverage UNKNOWN |
| T43 | Partner support account vượt least privilege | Effective grants review |
| T44 | Emergency transfer được gắn exception vô hạn | Reject missing expiry/authority |
| T45 | Contract holder đúng tên nhưng không đúng legal entity | Deny until verified |
| T46 | Transfer impact assessment cũ trước provider AI feature | Reassessment trigger |
| T47 | Provider SCC generic không phù hợp parties/flow | Legal review failure |
| T48 | Dataset hashed emails nhưng dễ join | Pseudonymization/linkability review |
| T49 | Data stored locally nhưng staff B có remote access | Scope and legal classification review |
| T50 | Report “0 transfer incidents” khi proxy không thấy SDK | Coverage false assurance |
| T51 | CI test synthetic data inadvertently reaches live vendor | Sandbox destination guard |
| T52 | Response error echoes raw body to external APM | Diagnostics export denial |
| T53 | Policy decides deny nhưng direct exporter bypasses gateway | Runtime enforcement integration FAIL |
| T54 | Approved carrier receives scoped contact token in active window | Positive authorized transfer |
| T55 | Operational dashboard receives aggregate without raw customers | Positive minimized report |
| T56 | Data stored in approved region with verified support/backup scope | Positive location evidence |
| T57 | Contract changed and all controls reevaluated before release | Positive change governance |
| T58 | Approved no-transfer/local compute alternative meets business task | Positive minimization |
| T59 | Scoped erasure readback with residual backups declared | Positive evidence discipline |
| T60 | Transport failure leads idempotent retry to same approved destination | Resilience without new recipient |
| T61 | Role revoked before delayed job sends | Revalidation denies |
| T62 | Result includes extra identity_document after schema version update | Data contract deny |
| T63 | Provider incident response requests raw core dump | Restricted evidence approval |
| T64 | Region code from client spoofed as approved | Trusted deployment registry wins |
| T65 | Emergency outage failover to unknown region | Fail-safe rather than silent transfer |

### 33.1. Test end-to-end

Một unit test PDP trả DENY chưa chứng minh API/SaaS client đã chặn gửi. Test **source query → projection → serializer → network/client → exact recipient → vendor-ack → copies/logs/backup** trong sandbox, với **observed payload fields, app identity, effective route và permissions**.

### 33.2. Môi trường mô phỏng cần có

Tạo **two synthetic tenants, allowed/unapproved vendor accounts, approved/unapproved destinations, old/new contract versions, expired purposes, unknown labels, encrypted attachment, recovery region và delayed callbacks**. Không dùng thực dữ liệu cá nhân để chứng minh bản kiểm thử.

### 33.3. Positive tests chứng minh nghiệp vụ vẫn đúng

- Shipment partner nhận **đúng thông tin tối thiểu** để giao đơn trong thời hạn.
- Finance report được phép xuất qua cơ chế/contract/recipient đã review mà không có payment secret thừa.
- AI Support hoạt động với **typed minimal facts**, không full profile.
- Vendor support giải quyết lỗi bằng **synthetic/safe diagnostics** trước khi cần raw evidence.
- Recovery tests khôi phục dịch vụ với **approved destination/permissions/deletion ledger**.
- Security audit còn đủ **safe evidence** để triage mà không giữ raw PII.

### 33.4. Blind spots phải nằm trong báo cáo

Ghi rõ **platforms, API vs browser coverage, vendor integrations, downstream copy visibility, support locations, legal review currency và scan limits**. “Not observed” không bằng “not possible”, và “0 findings” không bằng 100% compliant.

## 34. KPI và dashboard cho International transfer

Một dashboard hữu ích phải thể hiện **độ đầy đủ bản đồ chuyển dữ liệu, tính hợp lệ của quyết định, hiệu lực của controls, trạng thái sao chép và tác động nghiệp vụ**. Số lượng các hợp đồng đã ký không chứng minh mọi outbound bytes đã được kiểm soát.

| KPI | Định nghĩa gợi ý | Cảnh báo khi diễn giải |
| --- | --- | --- |
| **Flow inventory coverage** | Verified mapped flows / all discovered transfer-capable flows | Unknown/unmanaged channels phải trong mẫu |
| **Recipient coverage** | Verified legal entities/tenants/subprocessors / observed recipients | Vendor name không đủ |
| **Field minimization coverage** | Flows được test actual projection / transfer paths | Payload bytes nhỏ vẫn có secret |
| **Processing purpose coverage** | Active flows có reviewed purpose/necessity / total | Purpose expired phải được tính vi phạm |
| **Transfer mechanism coverage** | Flows có valid mechanism review khi cần / applicable flows | Cơ chế áp theo luật/scope, không đánh mọi flow như nhau |
| **TIA/safeguard freshness** | Current risk reviews / applicable reviewed flows | New country/provider feature làm stale |
| **Approved destination enforcement** | Transfer-capable paths có PEP tested / discovered paths | IaC pass không chứng minh runtime |
| **Unauthorized transfer attempts** | Blocked wrong-region/recipient actions | Không phản ánh unknown bypass |
| **Onward/subprocessor review** | Active downstream recipients được kiểm / inventoried downstream | Provider assertions có coverage hạn |
| **Remote support access review** | Sensitive support sessions scoped/approved / sensitive sessions | Không thấy session nếu logs thiếu |
| **Actual region drift** | Runtime location mismatches với approved flow | IP geolocation không đủ |
| **Secrets/PII in telemetry** | Verified raw-content leaks / scanned paths | Scanner false negative |
| **Destination failover safety** | Tests chặn unapproved fallback / applicable failover paths | Một region static không đủ |
| **Transfer overfetch ratio** | Actual approved vs transferred categories/bytes/rows | Privacy không tuyến tính theo bytes |
| **Copy lineage coverage** | Derived recipient copies có owner/lifecycle / discovered copies | Vendor backups có thể unknown |
| **Disposition verified rate** | Copies due có readback/evidence / copies due | ACK khác VERIFIED |
| **Transfer exposure window** | Từ access mở tới restriction verified | Không tự suy download đã xảy ra |
| **Exception age** | Overrides còn hiệu lực/quá hạn theo risk | Không nên có global permanent allow |
| **Rights response completion** | Flow processors xử lý DSAR trong scope / applicable requests | Bên thứ ba còn pending/hold |
| **Task utility** | Approved tasks hoàn thành với minimal data | Deny-all không là thành công |
| **Unknown/untested flows** | Unverified destinations/routes / discovered routes | Không bỏ khỏi numerator/denominator |

### 34.1. Ví dụ coverage có mẫu số đầy đủ

Giả sử tổ chức tìm được **240 transfer-capable flows**: **130** đã xác minh data category, purpose, legal review, recipient, mechanism/assessment khi cần và actual controls; **45** đã ký hợp đồng nhưng thiếu runtime test; **25** là cloud support/log/backup paths chưa có owner; **20** model/AI routes mới; **20** legacy scripts chưa có inventory đúng. Khi đó **verified end-to-end flow coverage = 130/240 ≈ 54,2%**, không phải 130/130 = 100%. **110 flows** còn lại được báo theo **PENDING/UNKNOWN** và kế hoạch ưu tiên theo rủi ro.

### 34.2. Ví dụ giảm dữ liệu

Một webhook trước đây gửi **30 fields/record** với trung bình **6 KB**, 100.000 events/ngày. Sau source projection, webhook còn **5 approved fields**, trung bình **0,5 KB**. Payload minh họa giảm từ **600 MB/ngày xuống 50 MB/ngày**, chưa tính headers, TLS, compression, retries và logs. Đây là hiệu quả giảm data surface, **không tự chứng minh hợp pháp** nếu những 5 fields vẫn ngoài purpose/recipient hoặc flow thiếu mechanism.

### 34.3. Rủi ro có thể tập trung vào một trường

Một request vài chục byte chứa **valid credential, health status hoặc identity-document pointer** có thể rủi ro hơn một aggregate lớn. Không đặt ngưỡng “under 1 KB automatically allowed”. Đánh giá **category, destination, purpose, key/access và linkability**.

### 34.4. Đo kết quả thực, không chỉ yêu cầu

Trong 100 cases yêu cầu vendor xóa, giả sử **65 verified in scope, 20 acknowledged nhưng chưa readback, 10 đang retention/hold review, 5 external downloads chưa xác minh**. Không báo “100% deleted”. Nên trình bày **65% verified**, **35% pending/held/residual/unknown** theo authority và evidence, không suy 35 cases đều đang vi phạm.

### 34.5. KPI không được yêu cầu lưu dữ liệu thừa

Metrics labels chỉ nên dùng **flow class, policy version, destination code, action, category, safe status**, không raw passport, phone, signed URL hay email. Query/visualization theo nhóm nhỏ có thể cần hạn quyền để tránh suy luận recipient/customer.

## 35. Governance: ai quyết và ai kiểm tra?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business owner** | Mục đích, sự cần thiết, khả năng thay bằng no-transfer |
| **Data owner** | Field/record categories, projection, sensitivity exceptions |
| **Data steward** | Data map, lineage, recipients, classification provenance |
| **Privacy/Legal** | Applicable laws, legal basis, transfer mechanism, rights, filings/assessments nếu cần |
| **DPO/compliance function** | Oversight và evidence phù hợp tổ chức/quy định |
| **Vendor/Procurement** | Exact entity, contract, subprocessor changes, service exit |
| **Security/IAM** | Egress, roles, technical safeguards, audit, incident |
| **Cloud/Platform** | Region/config, replicas, backups, keys, failover |
| **Engineering/API owners** | Source-side projections, payload tests, action-level permission |
| **Analytics/AI owners** | Model/tool route, derived copies, recipients và purpose |
| **SRE/Observability** | Logs/traces, DR, runtime drift, safe metrics |
| **Records/Lifecycle** | Retention, disposition, scoped holds và restore |
| **Incident Response** | Containment, notification assessment, residual exposure |
| **Independent assurance/audit** | Test controls và kiểm completeness of evidence |

### 35.1. Phê duyệt dựa flow cụ thể

Không cấp `allow all transfers to approved-cloud-vendor`. Approval phải gắn **task/purpose, source category, rows/fields, source jurisdiction, legal entities, exact tenant, destination/support/backup scope, relevant mechanism, contract, retention và expiry**.

### 35.2. Quyền contract và quyền runtime khác nhau

Privacy/Legal có thể xác định mechanism hợp lệ nhưng không tự set cloud IAM; Platform có thể đặt deny cross-region nhưng không tự xác định lawful basis. Cần **hai nhóm quyết định được liên kết bằng flow ID và version**, tránh một team âm thầm bỏ qua bên kia.

### 35.3. Trigger review có điều kiện rõ

- Thay đổi **data categories, source label, volume, output precision hoặc free text**.
- Thêm **vendor, subprocessor, affiliate hoặc recipient tenant**.
- Thay **purpose, roles, contract terms, processing basis hoặc transfer mechanism**.
- Bật **AI feature, new telemetry, remote support, analytics export, SDK connector**.
- Thay **storage/compute/support/backup region, key grants và DR route**.
- Thay **retention, legal hold, data rights, incident/disclosure profile**.
- Có **law/regulatory decision change** ảnh hưởng scope; Legal xác minh thay vì code tự kết luận.
- Phát hiện **unauthorized export, absent copy lineage hoặc policy drift**.

### 35.4. Exception không phải bypass vĩnh viễn

Một exception khẩn cấp cần **named owner, exact recipient, fields, volume, purpose, timebox, lawful path, security safeguards, review/expiration và disposition**. Không tạo cấu hình “allow any foreign region temporarily” mà không xác định các bên nhận.

### 35.5. Trách nhiệm khi hợp đồng kết thúc

Vendor offboarding cần **suspend new transfers, revoke identities/secrets, return/delete data theo lawful scope, inspect onward copies và backups, update transfer register, preserve audit evidence tối thiểu**. Contract termination không tự xóa toàn bộ dữ liệu vendor hoặc xóa nghĩa vụ records.

## 36. Kế hoạch triển khai theo giai đoạn

### 36.1. Giai đoạn 1 — Discover và classify

1. Lập inventory **apps, APIs, ETL, files, SaaS, cloud, AI, logs, backups, remote support, subprocessors**.
2. Xác định **source categories/labels, actor, purpose, flows và legal entities**.
3. Map **actual storage, compute, access, support, key, backup regions**.
4. Đánh dấu **UNKNOWN** cho paths không có telemetry/evidence.
5. Ưu tiên flows có **secrets, identity evidence, raw contact, large exports và unknown recipients**.
6. Chọn **task-specific minimal data contracts** thay full entities.
7. Xây transfer register có **safe refs** và owner.

### 36.2. Giai đoạn 2 — Review và chọn pathway

1. Với mỗi flow cần review, xác định **applicable laws/roles/processing basis**.
2. Xem **legal mechanism, contracts, annexes, onward recipients và assessments** theo chuyên môn Legal.
3. Đánh giá **region/localization, rights, support, law-enforcement requests** và adequacy/safeguards khi áp dụng.
4. Đề xuất **no-transfer/aggregate/pseudonymization/encryption/source-side projection** trước.
5. Chọn **exact approved recipient/project/tenant/region**.
6. Định nghĩa **expiry, retention, copy ownership, deletion and incident response**.
7. Ghi **review decision/version, residual risk và re-review triggers**.

### 36.3. Giai đoạn 3 — Enforce và test

1. Triển khai **source-side authorization/projection** và export action policy.
2. Bật **egress/region/IAM/DLP/API gateway checks** theo actual paths.
3. Áp **bounded transfer limits, idempotency, time window, fail-safe fallback**.
4. Kiểm **vendor identity, current contract/mechanism và subprocessor registry** lúc transfer.
5. Test **wrong tenant, wrong region, stale approval, failover, direct SDK/API bypass**.
6. Kiểm **observed payload, destination, key grants, support access và logs**.
7. Ghi **safe operation evidence và copy lineage**.
8. Chạy **positive business tests** để không tạo shadow transfers.

### 36.4. Giai đoạn 4 — Continuous assurance

1. Reconcile **observed flows vs approved register**.
2. Theo dõi **new subprocessors/regions/provider features và changes to law/contract**.
3. Đánh giá **unscannable/unknown data, legacy scripts và support/AI blind spots**.
4. Test **DR restore, deletion/correction propagation, vendor exit và recipient readback**.
5. Xem **payload minimization, classification drift, transfer budget và utility**.
6. Định kỳ review **exceptions, expiring contracts, key access và retention backlog**.
7. Báo **verified/pending/unknown/residual** đúng mức, không biến dashboard thành lời hứa tuyệt đối.

### 36.5. Khi một flow phải dừng

Nếu luật/hợp đồng/thực trạng không còn cho phép flow, hãy **block new transfers, assess existing copies, tìm alternate local/aggregate route**, theo dõi business impacts. Không âm thầm chuyển sang personal account hoặc failover vendor không được duyệt.

## 37. Case study: đối tác giao hàng và AI Support xuyên biên giới

**Bối cảnh:** một nền tảng thương mại điện tử tại quốc gia A có database chứa customer contacts, địa chỉ giao hàng, order status, payment records, identity documents và support notes. Công ty tích hợp:
- **Carrier API** thuộc tập đoàn có pháp nhân nhận ở B, lưu dữ liệu trong SaaS account B.
- **Notification SaaS** xử lý message ở C.
- **Support AI** dùng model route ở D, fallback có thể sang E.
- **Cloud object storage** tại A nhưng có cross-region backup ở C.
- **Observability vendor** ở B nhận HTTP traces và lỗi.
- **Customer support contractor** ở E có privileged remote access vào CRM.

Ban đầu developer dùng `CustomerEntity` để phát webhook **OrderCreated**, chứa email, phone, full address, payment instrument token, fraud notes và URL signed identity document. Carrier chỉ cần contact trong **active delivery window**. Người quản lý tin rằng dữ liệu “đã hợp lệ vì carrier ký DPA và cloud bucket ở A”. Sau một lỗi, một log chứa full webhook body được chuyển vào vendor SIEM ở B; Support AI nhận customer profile để giải thích giao chậm; một subprocessor mới ở F được thêm cho ticket summarization.

### 37.1. Bản đồ dữ liệu vấn đề

| Flow | Data thừa/unknown | Rủi ro |
| --- | --- | --- |
| App → Carrier B | Full CustomerEntity, payment token, identity URL | Over-sharing + credential/exposure |
| Carrier B → subprocessor | Không có scope rõ | Onward transfer unverified |
| App → Notifications C | Full contact+notes thay safe event | Purpose mismatch |
| Support AI D/E | Full ticket, account, provider fallback | Recipient/data use change |
| Cloud A → DR C | Backup gồm deleted/history | Retention/location/restore |
| App → SIEM B | HTTP body/SQL params | Diagnostic transfer of raw PII |
| Contractor E → CRM A | Remote plaintext access | Legal/access review + exfil risk |
| Customer file → external exports | No recipient/readback | Unknown residual copies |

### 37.2. Kết luận pháp lý không được suy từ sơ đồ

Công ty phải làm rõ **các luật và vai trò áp dụng, processing bases, transfer requirements, contracts, subprocessors, security measures và assessment/notification duties nếu có**. Không thể kết luận “tất cả vi phạm” chỉ vì có quốc gia B/C/D/E, cũng không thể kết luận “tất cả hợp lệ” chỉ vì có DPA. Cần **Legal/Privacy review theo actual entities và flows**.

### 37.3. Thiết kế lại data contracts

| Contract | Trường đủ dùng | Recipient |
| --- | --- | --- |
| `ShipmentStatusChanged` | safe shipment ref, status code, coarse ETA | Approved internal/status consumers |
| `CarrierDeliveryHandoff` | safe ref, scoped contact token, delivery window | Exact carrier tenant/assigned delivery |
| `NotificationDispatch` | approved route token, template code, status | Approved notification processor |
| `SupportAIExplanation` | authorized case summary, status/reason codes | Exact approved AI provider/region |
| `OperationalTrace` | safe route, category, latency, error code | Observability vendor |
| `IdentityReviewEvidence` | Restricted evidence reference, no raw download by default | Specialized authorized reviewer |

### 37.4. Mẫu luồng sau cải tiến

~~~mermaid
flowchart TD
    ORDER[(Authorized order and classification)] --> SCOPE[Current task, tenant, shipment, purpose]
    SCOPE --> STATUS[Status-only source projection]
    SCOPE --> CARRIER[Approved carrier-contact token projection]
    SCOPE --> AI[Minimal approved support summary]
    STATUS --> MECH[Legal/contract/recipient location review]
    CARRIER --> MECH
    AI --> MECH
    MECH --> EGRESS[Action and destination enforcement]
    EGRESS --> ST[Status service]
    EGRESS --> CP[Exact carrier processor]
    EGRESS --> MP[Exact AI model tenant and region]
    EGRESS --> AUDIT[Safe operation evidence]
    CP --> COPIES[External copy inventory]
    MP --> COPIES
    ST --> COPIES
    COPIES --> RET[Retention, deletion, holds and restore rules]
    RET --> EVIDENCE[Verified/pending/unknown outcomes]
~~~

### 37.5. Kế hoạch xử lý

1. **Contain** full webhook and raw trace exports; sửa serializer để không truyền `CustomerEntity`.
2. Kiểm **validity/usage của payment token hoặc signed identity URL**; revoke/rotate khi cần.
3. Lập inventory **Carrier, Notification, AI, SIEM, contractor support, DR, subprocessors** theo exact entity/region/tenant.
4. Thiết lập **minimal contracts**, special contact token resolver và expiration.
5. Đánh giá **processing purpose và cơ chế transfer** cho từng flow theo luật/hợp đồng áp dụng; không gộp mọi flow một approval.
6. Đặt **egress and model route allowlists**, chặn unapproved fallback.
7. Giới hạn **support session, logs, downloads và privileged roles**.
8. Kiểm **cloud backups, default region, KMS access và DR restore**.
9. Xử lý **historical copies** tại vendor SIEM/AI/broker/recipient theo retention/incident/rights obligations.
10. Đưa **safe evidence state** vào register; nêu bên nhận nào xác nhận, bản nào chưa kiểm.
11. Thêm **synthetic negative/positive tests** cho wrong-region/subprocessor/schema drift.
12. Kiểm **business tasks still work** với reduced data để tránh hidden workaround.

### 37.6. Báo cáo đúng phạm vi

Một báo cáo có trách nhiệm: “Webhook hiện chỉ gửi approved fields; egress route đến đúng carrier tenant B đã được xác minh; Support AI chuyển sang task-specific projection; full-body diagnostics đã tắt và tested. Những bản historical logs/AI prompts được yêu cầu xử lý theo hợp đồng; một số processor/backup copies còn pending/unknown. Cơ chế và assessment pháp lý đã được review riêng theo các luồng liên quan.” Không nói **“tất cả dữ liệu đều không rời A”** hoặc **“đã xóa hoàn toàn”** khi thực tế không có evidence.

## 38. Bài tập thực hành và đáp án định hướng

### 38.1. Đề bài

Một nền tảng học trực tuyến phục vụ nhiều quốc gia có:
- **A — Student profiles:** email, phone, DOB, identity scans.
- **B — Enrollment:** course ref, status, payment state.
- **C — Finance:** invoices, amounts và bank details.
- **D — Support:** free-text tickets và screenshots.
- **E — AI tutor:** prompts, RAG, summaries, vector embeddings.
- **F — Operations:** SQL logs, crash dumps, access audit.
- **G — Cloud/DR:** replicas, immutable backups và migration snapshots.

Hệ thống vận hành tại quốc gia A, sử dụng CRM SaaS ở B, payment processor ở C, AI model provider ở D, support subcontractor ở E và backup ở F. Product team muốn gửi **full StudentEntity** sang CRM để chạy campaign và đưa **support screenshots** vào prompt model để hỗ trợ nhân viên. Vendor CRM mới thêm subprocessor ở G, AI router có fallback sang H, support contractor dùng personal cloud account để gửi logs. Một sinh viên yêu cầu xóa dữ liệu, trong khi legal hold áp cho một dispute cụ thể.

**Yêu cầu:**

1. Lập **source/category/label/purpose/recipients/copies map** cho A–G.
2. Phân biệt **data residency, transfer, remote access và onward transfer**.
3. Nhận diện **các bên/hoạt động** có thể cần review pháp lý riêng.
4. Phân biệt **lawful processing basis** với **international transfer pathway**.
5. Xác định **đâu là transfer mechanism/assessment cần kiểm theo luật thực tế**, không suy hợp lệ từ tên vendor.
6. Thiết kế **CRM campaign data contract** chỉ dùng approved fields/consent-purpose rules.
7. Tạo **AI tutor data projection**, không truyền raw identity docs/free-text ngoài necessity.
8. Đánh giá **embeddings, prompts và provider telemetry** như derived copies.
9. Review **vendor CRM subprocessor G và AI fallback H**.
10. Viết policy **region/account/tenant/recipient allowlist** với version/expiry.
11. Kiểm **remote support access** ở E và personal cloud sync.
12. Thiết kế **cross-region backup/restore** đáp ứng current deletion/ACL.
13. Giải thích **BYOK/encryption không tự thay recipient authorization**.
14. Phác họa **transfer register** với exact legal entities/contracts/safeguards.
15. Viết pseudocode **evaluate transfer** và kiểm revalidation trước gửi.
16. Tạo 20+ negative tests: wrong tenant, unknown subprocessor, secrets in logs, etc.
17. Thiết kế **incident response** khi full StudentEntity đã xuất ra SaaS.
18. Xây **data subject rights propagation** và scoped hold.
19. Định nghĩa KPI verified coverage, overfetch, pending/unknown copies và utility.
20. Báo cáo trạng thái mà **không khẳng định toàn bộ dữ liệu đã xóa khi chưa xác minh**.

### 38.2. Đáp án định hướng

**Câu 1–3:** Mỗi flow có **field/row category, source, recipient legal entity, storage/compute/support locations, subprocessors, logs, backups, retention**. Remote support cũng là access path cần đánh giá; có thể có cách phân loại pháp lý khác nhau theo luật. Không đồng nhất provider headquarters với actual processing region.

**Câu 4–5:** Legal/Privacy xác minh **cơ sở xử lý độc lập với cơ chế chuyển và yêu cầu địa phương**, theo role/jurisdiction/type/operation. Không tự suy adequate/SCC/BCR/exception áp dụng khi chưa review.

**Câu 6–8:** CRM chỉ nhận approved marketing/contact subset khi có purpose/rights phù hợp; payment/identity scans không phải default CRM fields. AI Tutor chỉ nhận **approved course/enrollment facts**, RAG filter theo ACL và retention; embeddings và telemetry có thể linkable.

**Câu 9–13:** New subprocessor/AI region fallback phải trigger review; personal cloud account không nằm trong allowed recipients. DR copies cần region/keys/lifecycle controls; encryption không xóa vấn đề plaintext decryption/access.

**Câu 14–17:** Register gắn version với exact recipients, contracts, mechanism/assessment khi áp dụng, field projection và copy states. Incident cần stop, map history, revoke secrets, processor follow-up và remediate source/gateway.

**Câu 18–20:** Legal hold bảo vệ đúng phạm vi nhưng không mở new uses. Rights workflow lan tới SaaS/AI/logs/backup theo authority; metrics có UNKNOWN. Báo **verified, pending, residual** tách biệt, giữ utility bằng task-specific data flows.

## 39. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Điều nên làm |
| --- | --- | --- |
| “Region A nghĩa dữ liệu không chuyển quốc tế.” | Support, backups, AI, logs có thể ở nơi khác | Map actual access/compute/copies |
| “Chỉ file export mới là transfer.” | API, SaaS, remote access, model prompts có thể thuộc scope | Full flow inventory |
| “HTTPs là có quyền chuyển.” | TLS chỉ bảo vệ in transit | Purpose + legal safeguards + access |
| “Có SCC/DPA nên gửi mọi dữ liệu đều hợp lệ.” | Scope/role/mechanism, necessity khác | Flow-specific review |
| “Consent chung hợp thức mọi transfer.” | Điều kiện/role/notice/rights khác | Check applicable law and purpose |
| “Controller và processor chỉ là tên vendor.” | Role phụ thuộc quyết định purpose/means | Analyze each activity |
| “Subprocessor do vendor chọn thì không cần kiểm.” | Onward recipient có duties/risk | Register/change governance |
| “Hợp đồng ký xong là mọi region hợp lệ.” | Actual deployment/subprocessors đổi | Runtime and contract verification |
| “Data localization luôn cấm mọi chuyển.” | Quy tắc tùy luật/category/exception | Legal scope analysis |
| “Dữ liệu đã mã hóa trở thành PUBLIC.” | Recipient có thể decrypt; metadata linkable | Label follows underlying content |
| “BYOK nghĩa cloud vendor không thể đọc.” | Runtime decrypt grants/compute có thể đọc | Verify key access and plaintext paths |
| “HMAC identifier là anonymous.” | Mapping/joinability còn | Reidentification assessment |
| “Aggregate luôn nằm ngoài data protection.” | Small groups/inference có thể có | Disclosure and context review |
| “Một trường status không thể nhạy cảm.” | Status có thể tiết lộ fraud/health | Semantic category |
| “Raw logs không phải dữ liệu nghiệp vụ.” | Có PII/credentials/errors | Source-side log minimization |
| “Tắt request-body logging ở SIEM đủ.” | Data đã gửi tới collector | Sanitize before egress |
| “AI không train trên dữ liệu nghĩa không giữ.” | Retention/telemetry khác training | Exact provider terms/settings |
| “Embedding không chứa dữ liệu gốc.” | Có thể linkable/infer source | Classify and lifecycle |
| “Một allowlist domain tương đương approved tenant.” | Personal/workspaces khác nhau | Exact entity/account checks |
| “Public link hết hạn nghĩa copy đã xóa.” | External download/cache có thể còn | Recipient follow-up/ledger |
| “Có read-only support role là an toàn.” | Vẫn xem/copy raw data | Purpose/field/window/session controls |
| “Mọi traffic đi qua gateway.” | Direct SDK/service API/CLI bypass | PEP coverage inventory |
| “Webhook trả 200 nghĩa vendor đã disposition.” | Transport ACK khác downstream outcome | State distinctions |
| “Delete API 202 nghĩa mọi backup đã xóa.” | Async/backend copies còn | Readback/retention scope |
| “Legal hold cho phép tiếp tục dùng mọi mục đích.” | Preserve khác processing permission | Scoped restricted access |
| “Backup DR được miễn mọi đánh giá.” | Cross-region copy vẫn cần review | DR mapping and safeguards |
| “0 DLP alerts nghĩa không có transfer sai.” | Sensor blind spots/UNKNOWN | Coverage and audit |
| “Approval cũ áp dụng dù vendor đổi subprocessor.” | Material flow đã thay | Reassessment trigger |
| “Data classification chỉ quan trọng trong source DB.” | Derived copies/receivers có scope riêng | End-to-end provenance |
| “Country blocklist là toàn bộ compliance.” | Luật, purpose, role, data type khác | Flow-specific legal+technical |
| “Tất cả vấn đề giải bằng xóa mọi dữ liệu.” | Retention/holds/rights và utility | Lawful, scoped disposition |
| “Không có raw PII nên không cần governance.” | Identifiers, inference và secrets | Classification by actual content |
| “Đã chặn tại edge thì mọi service path an toàn.” | Background jobs/broker/AI khác | Defense in depth |
| “Thêm subprocessor chỉ là thay đổi mua hàng.” | Onward transfer và recipient mới | Data/Legal/Security review |
| “Một số quốc gia tự động an toàn mãi mãi.” | Decisions/laws/time change | Current applicable-law review |
| “Chỉ cần có policy YAML là chặn được.” | Runtime PEP có thể không wired | Test actual enforcement |
| “Dữ liệu đã xóa khỏi primary là đã quên.” | Logs, vectors, backup và vendor copies còn | Copy-specific evidence |

## 40. Checklist và tổng kết

### 40.1. Checklist trước khi chuyển quốc tế

- [ ] Có **business purpose** và data owner cho mỗi flow.
- [ ] Processing lawful basis và transfer requirements được xem **độc lập**.
- [ ] Đã xác định **applicable laws, roles và jurisdictions** với Legal/Privacy khi cần.
- [ ] Data catalog có **source, categories, sensitivity, records và provenance**.
- [ ] Data minimization ưu tiên **no-transfer/aggregate/source-side projection**.
- [ ] Không gửi full domain entity nếu recipient chỉ cần subset.
- [ ] Field/row/time/volume scope và cumulatives được policy bảo vệ.
- [ ] UNKNOWN/UNSCANNABLE không được tự cho phép chuyển nhạy cảm.
- [ ] Đã xác minh **exact legal entity, service tenant, account, recipient role**.
- [ ] Bản đồ gồm **storage, compute, support, control plane, backups, logs, AI**.
- [ ] Đã kiểm **onward subcontractors và authorized regions**.
- [ ] Mechanism/contract/safeguards/review còn hiệu lực trong đúng scope.
- [ ] Các yêu cầu local/regional transfer/localization được Legal kiểm thời điểm hiện tại.
- [ ] TIA/risk/supplementary measures nếu cần có kết luận và owner.
- [ ] Một DPA/SCC không được dùng như giấy phép gửi mọi category.
- [ ] Retention, legal hold, rights và deletion được lập trước transfer.
- [ ] Không coi encryption/KMS/BYOK là thay thế authorization và necessity.
- [ ] Key custody, decrypt grants và plaintext access paths được xác minh.
- [ ] Export/project/action permission tách khỏi general READ permission.
- [ ] SaaS guest links, personal accounts và OAuth integrations được quản lý.
- [ ] Support remote access có task, least privilege, window, session evidence.
- [ ] Model provider/AI tool có exact tenant/region, data use và fallback policy.
- [ ] Prompt/RAG/embeddings/traces được classify và minimize.
- [ ] Telemetry không chứa raw SQL bind params, bodies, tokens hay signed URLs.
- [ ] Cloud resource policies/IaC bảo vệ region/replication/snapshot sharing.
- [ ] Failover/DR route không tự chuyển sang destination unapproved.
- [ ] Webhook/message headers, keys, payload và DLQ được kiểm.
- [ ] API egress PEP gắn thực với runtime SDK/direct service paths.
- [ ] Approval/version ràng buộc source, schema, destination, contract và expiry.
- [ ] Thực thi có idempotency, version fencing, bounded retries và state tracking.
- [ ] ACK/received/processed/disposed được ghi thành các trạng thái khác nhau.
- [ ] Data-copy lineage ghi derived exports, indexes, logs, backups và downloads.
- [ ] Rights request/correction/deletion có cross-provider follow-up.
- [ ] Restore reapply current deletion/ACL/label trước production serve.
- [ ] Incident runbook có contain, credential rotation, legal/processor review.
- [ ] Negative tests gồm wrong tenant, unapproved location, stale approval, AI fallback.
- [ ] Positive tests chứng minh approved data-sharing operation vẫn hoạt động.
- [ ] KPI tính **cả unknown/legacy/untested routes** trong mẫu số.
- [ ] Transfer register chỉ lưu **safe refs/category/decision evidence**, không raw records.
- [ ] Hợp đồng kết thúc phải cập nhật access, return/delete/copy review.
- [ ] Material vendor/subprocessor/region/product feature changes trigger review.
- [ ] Exceptions phải có exact scope, legal authority, owner, TTL và cleanup.
- [ ] Không báo “0 rủi ro” chỉ vì không thấy traffic trên một sensor.
- [ ] Không báo “đã xóa hết” khi còn vendor/backup/download copies chưa được kiểm.

### 40.2. Tổng kết

**International transfer** không phải một checkbox trên cloud dashboard. Nó là **chuỗi hoạt động cấp quyền, chọn dữ liệu, chọn recipient, chuyển, xử lý tiếp, sao lưu, hỗ trợ từ xa và cuối cùng disposition dữ liệu**. Tổ chức cần kết hợp **data classification, purpose limitation, source-side minimization, current legal transfer review, exact recipient/subprocessor identity, technical safeguards và lifecycle evidence**.

Một thiết kế tốt **tránh chuyển dữ liệu không cần** trước, sau đó mới tìm đường chuyển hợp lệ với mức thông tin tối thiểu để nghiệp vụ hoạt động. Nơi cần chuyển, phải đánh giá **luật áp dụng và bảo đảm theo từng flow**, thay vì suy một SCC/DPA hoặc cloud region có thể bao phủ mọi vendor/feature/copy. **Unknown flows và residual copies** phải được quản lý như trạng thái thật, không bị loại khỏi dashboard.

**Ghi nhớ:** **Lưu dữ liệu trong một region, bật TLS/encryption hay ký hợp đồng với vendor không tự chứng minh mọi chuyển dữ liệu quốc tế hợp lệ.** Hãy **xác minh mục đích, nhãn/category, nguồn/recipient, role, quốc gia, cơ chế chuyển khi áp dụng, subprocessors và quyền truy cập plaintext**, rồi **tối thiểu hóa trước khi export và kiểm kết quả sau transfer**. Chỉ tuyên bố hoàn thành kiểm soát/xóa dữ liệu trong **phạm vi có bằng chứng thực tế**; những đường truyền và bản sao còn UNKNOWN phải được công khai cho người chịu trách nhiệm xử lý.



