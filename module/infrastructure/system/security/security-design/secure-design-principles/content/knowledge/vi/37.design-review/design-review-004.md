# Tìm single point of failure trong design review

## 1. Mục tiêu bài học và tình huống mở đầu

Một hệ thống có thể có nhiều máy chủ, nhiều availability zone và nhiều lớp bảo mật nhưng vẫn ngừng hoạt động vì **một thành phần duy nhất**. Ví dụ: hai cụm API chạy ở hai vùng, mỗi cụm có ba replica, nhưng tất cả đều phải gọi một dịch vụ cấp khóa nằm ở vùng thứ nhất để giải mã token phiên. Khi dịch vụ cấp khóa mất kết nối, cả hai cụm đều không thể xác thực request. Kiến trúc tưởng như “multi-region” nhưng vẫn có một **single point of failure (SPOF)** trên đường xử lý thiết yếu.

Bài học thuộc chương **Design review** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục đích của module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, thực hành nhận diện trust boundary, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai. Trong ngữ cảnh đó, **tìm SPOF** không chỉ là bảo đảm uptime: lỗi của một điểm phụ thuộc có thể khiến hệ thống **bỏ qua xác thực, mất audit, đọc dữ liệu sai tenant hoặc mất tính toàn vẹn** khi cố gắng duy trì dịch vụ.

Sau bài này, người học có thể:

- Định nghĩa SPOF theo **mục tiêu nghiệp vụ, thuộc tính bảo mật, thời gian khôi phục và phạm vi ảnh hưởng**, thay vì chỉ đếm số máy chủ.
- Tạo sơ đồ dependency từ user journey đến hạ tầng, nhận diện **failure domain**, đường phụ thuộc ẩn và lỗi nguyên nhân chung.
- Phân tích điểm lỗi ở **data plane, control plane, identity, authorization, DNS, KMS, database, queue, secret, CI/CD, observability và nhà cung cấp bên ngoài**.
- Phân biệt **redundancy thực** với “hai bản sao cùng phụ thuộc vào một thành phần yếu”; kiểm tra khả năng failover mà không mở rộng quyền.
- Đề xuất kiểm soát phù hợp: phân vùng, đa bản sao độc lập, cache có giới hạn, graceful degradation, backpressure, khôi phục dữ liệu và diễn tập lỗi.
- Thực hiện security design review có bằng chứng: sơ đồ, bảng SPOF, giả thuyết, kiểm thử fault injection và tiêu chí chấp nhận.

> **Câu hỏi cốt lõi:** “Nếu thành phần X dừng hoặc trả dữ liệu sai ngay lúc này, **tài sản nào mất bảo vệ, luồng nghiệp vụ nào ngừng, có đường đi an toàn thay thế không, và ai chứng minh điều đó?**”

## 2. SPOF là gì? Cần định nghĩa theo hệ quả

**Single point of failure** là một thành phần, tài nguyên, mối phụ thuộc hoặc quyết định mà **một sự cố của nó có thể làm một chức năng/thuộc tính quan trọng không còn đáp ứng yêu cầu**, khi không có cơ chế thay thế đủ độc lập và hiệu quả trong phạm vi cần bảo vệ.

Một thành phần chỉ trở thành SPOF **trong một kịch bản xác định**. Ví dụ một máy báo cáo có thể là SPOF của dashboard nội bộ nhưng không phải SPOF của chức năng đặt hàng. Ngược lại, một nhà cung cấp DNS chung có thể là SPOF của khả năng truy cập tất cả các cụm sản phẩm, kể cả khi ứng dụng đã có dự phòng máy chủ.

### 2.1. Ba dạng hệ quả cần review

| Dạng hệ quả | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Availability** | Thành phần lỗi có làm chức năng không thể sử dụng trong thời gian cho phép? | Identity provider lỗi khiến toàn bộ đăng nhập mới không thể thực hiện |
| **Integrity** | Thành phần lỗi có làm trạng thái dữ liệu sai, ghi trùng hoặc quyết định lệch nhau? | Hai leader cùng nhận ghi sau partition, gây double-spend |
| **Confidentiality/authorization** | Thành phần lỗi có làm bảo vệ dữ liệu bị nới hoặc mất khả năng chứng minh truy cập hợp lệ? | PDP timeout khiến code `except: allow` trả dữ liệu mọi tenant |

**Một SPOF có thể là điểm lỗi về bảo mật dù dịch vụ vẫn chạy.** Khi audit pipeline lỗi, một số thao tác nhạy cảm có thể vẫn thực thi nhưng không còn bằng chứng bắt buộc; nếu hệ thống chuyển qua quyền admin mặc định khi secret manager lỗi, availability có vẻ tăng nhưng security invariant đã mất.

### 2.2. SPOF không chỉ là “một máy”

| Đối tượng | Vì sao có thể là SPOF? |
| --- | --- |
| Một process/instance | Tắt process là chức năng không còn |
| Một địa chỉ IP/VIP hoặc load balancer | Nhiều backend nhưng không có đường vào thay thế |
| Một zone/region/cluster | Replica cùng chia sẻ mạng, nguồn điện, control plane hoặc quota |
| Một database primary hoặc quorum | Không có khả năng đọc/ghi cần thiết khi node/quorum bị mất |
| Một CA, khóa ký, HSM/KMS, secret store | Không thể xác thực, ký, giải mã hoặc cấp credential |
| Một PDP/IdP hoặc cấu hình policy | Không thể xác minh quyền, hoặc sai policy diện rộng |
| Một DNS registrar, nhà cung cấp DNS, CDN | Không phân giải/định tuyến được tên |
| Một pipeline hoặc artifact registry | Không thể phát hành hotfix hoặc khôi phục workload sạch |
| Một operator/owner hoặc bước phê duyệt | Chỉ một người có khả năng/đặc quyền xử lý sự cố |
| Một tenant metadata service | Mất mapping tenant làm toàn bộ nghiệp vụ phải dừng an toàn |

Đánh giá phải dựa trên **hệ thống thực tế và failure semantics**, không chỉ sơ đồ “có ít nhất hai replica”.

## 3. Phân biệt failure, fault, blast radius và failure domain

- **Fault (nguồn lỗi):** điều kiện có thể gây lỗi, như cấu hình sai, deploy lỗi, hỏng đĩa, cạn quota, mất token ký hoặc input độc hại.
- **Failure (thất bại của dịch vụ):** chức năng không còn đáp ứng một yêu cầu về hành vi, bảo mật hoặc thời gian.
- **Failure mode:** cách một thành phần thất bại: crash, timeout, trả kết quả sai, chậm không giới hạn, split-brain, từ chối sai, cho phép sai, dữ liệu cũ hoặc quá tải.
- **Failure domain:** phạm vi chịu cùng một nguyên nhân lỗi, ví dụ một node, AZ, region, mạng, account cloud, policy bundle hoặc nhóm credential dùng chung.
- **Blast radius:** những người dùng, tenant, dịch vụ, dữ liệu hoặc quyền có thể chịu ảnh hưởng của lỗi.
- **Recovery:** cách đưa dịch vụ về trạng thái đáp ứng các bất biến, không chỉ làm endpoint trả HTTP 200.

Một lỗi có thể bắt đầu nhỏ nhưng lan rộng qua các dependency: một Redis cluster lỗi làm session lookup chậm; nhiều API thread bị chiếm; queue tăng; job reconcile quá hạn; đội vận hành bật cờ bỏ xác thực để “phục hồi”. Đường lan truyền này thường quan trọng hơn chính node Redis.

### 3.1. Failure domain phải **độc lập thật sự**

Hai replica không độc lập nếu cùng:

- Chạy trên một host hoặc một rack duy nhất.
- Phụ thuộc vào một power/network plane hoặc một cloud region.
- Dùng cùng một secret, cùng policy bundle hỏng hoặc cùng một CA bị thu hồi.
- Được cập nhật đồng thời bằng cùng pipeline lỗi, cùng cấu hình hoặc same-day deploy không có canary.
- Phụ thuộc vào một dịch vụ KMS, DNS, egress NAT, identity provider hoặc một quota chung.
- Dùng cùng một replication protocol có thể giữ cùng dữ liệu đã hỏng hoặc bị xóa.

**Thêm replica xử lý lỗi hỏng phần cứng đơn lẻ; không mặc định xử lý lỗi cấu hình, lỗi vận hành, lỗ hổng phần mềm hoặc xâm nhập credential chung.**

## 4. Quy trình tìm SPOF: từ user journey đến dependency graph

Đừng bắt đầu bằng danh sách máy chủ. Hãy bắt đầu bằng **chức năng và bất biến bảo mật cần bảo vệ**, rồi lần theo mọi điều kiện để chức năng đó thực sự hoàn thành.

### Bước 1 — Xác định critical user journeys

Với một nền tảng thương mại điện tử, các hành trình có thể gồm:

1. Người dùng đăng nhập và xem đơn.
2. Người dùng tạo đơn và thanh toán.
3. Chủ shop xác nhận giao hàng.
4. Hệ thống phát hiện và chặn đăng nhập bất thường.
5. Quản trị viên thu hồi credential bị lộ hoặc cô lập tenant bị tấn công.
6. Đội vận hành triển khai bản vá khẩn cấp khi phát hiện lỗ hổng.

Mỗi hành trình có **mức độ quan trọng khác nhau**. Ví dụ trang tin tức công khai có thể dùng cache tĩnh khi backend lỗi, nhưng thao tác chuyển tiền không thể dùng một giá trị quyền hoặc số dư suy đoán.

### Bước 2 — Viết SLO, RTO/RPO và security invariants

Ví dụ:

- `payment.submit` cần chống ghi trùng và không được thực hiện khi không xác minh được quyền.
- `document.read` tuyệt đối không trả dữ liệu tenant khác, kể cả khi PDP hoặc tenant service lỗi.
- Trạng thái giao dịch phải có thể đối soát sau timeout; không được coi “không phản hồi” là “chưa trừ tiền”.
- Dịch vụ có thể chấp nhận downtime nhất định theo SLO, nhưng không chấp nhận fail-open với dữ liệu nhạy cảm.
- Mục tiêu khôi phục (RTO) và mức mất dữ liệu chấp nhận (RPO) cần được định nghĩa cho từng luồng.

SLO/RTO/RPO là mục tiêu phải được thỏa thuận; chúng **không tự bảo đảm** độ an toàn. Một RTO thấp đạt bằng cách nới phân quyền có thể là thiết kế sai.

### Bước 3 — Vẽ graph cho request path và các dependency

```mermaid
flowchart LR
  U["Người dùng"] --> DNS["DNS / CDN"]
  DNS --> GW["Gateway / WAF"]
  GW --> APIA["API instance A"]
  GW --> APIB["API instance B"]
  APIA --> AUTH["IdP / token validation"]
  APIB --> AUTH
  APIA --> PDP["Policy Decision Point"]
  APIB --> PDP
  APIA --> DB[("Database")]
  APIB --> DB
  APIA --> KMS["KMS / secret access"]
  APIB --> KMS
  DB --> BK["Backup / restore"]
```

Mặc dù có hai API instance, nhiều thành phần vẫn là dependency dùng chung. Sơ đồ cần bổ sung những điều không có trên call graph bình thường: secret rotation, certificate issuance, feature flags, time synchronization, queue, artifact registry và quyền vận hành sự cố.

### Bước 4 — Đánh dấu ranh giới và giả thuyết lỗi

Với từng node và edge:

1. Đây là **synchronous dependency** hay async? Caller cần phản hồi của nó trước khi hoàn tất request không?
2. Nếu nó biến mất 30 giây, 15 phút hoặc một ngày thì chuyện gì xảy ra?
3. Nếu nó **trả sai** hoặc dữ liệu cũ chứ không chết hẳn thì tác động gì?
4. Có tuyến thay thế không, tuyến đó có phụ thuộc cùng nguồn lỗi không?
5. Cơ chế failover nào phát hiện lỗi và chuyển hướng? Ai kích hoạt? Bao lâu?
6. Khi chuyển hướng, **quyền, tenant isolation, data integrity, audit** có giữ nguyên không?
7. Những tài nguyên nào chia sẻ cùng failure domain? Có nguy cơ lan rộng giữa tenant/vùng không?

### Bước 5 — Lập danh sách và kiểm chứng

Đặt từng ứng viên vào bảng: **dependency → kịch bản lỗi → ảnh hưởng → cơ chế dự phòng → giả định chưa kiểm chứng → test → owner → quyết định**. Chỉ kết luận đã loại bỏ SPOF khi có bằng chứng về **khả năng khôi phục và bất biến bảo mật**, không chỉ có sơ đồ architecture.

## 5. Phương pháp phân tích: cut set và chuỗi điều kiện

Một cách diễn đạt đơn giản là: hệ thống chỉ phục vụ được một request khi **mọi điều kiện bắt buộc trên đường thực thi** đều đạt. Nếu điều kiện X không có đường thay thế, X là ứng viên SPOF.

### 5.1. Mô hình chuỗi nối tiếp

Giả sử request phải đi qua `DNS → Gateway → API → Auth → DB`, mỗi tầng là điều kiện bắt buộc. Với giả định **lỗi độc lập** và cùng một khoảng đo, xác suất khả dụng tổng có thể xấp xỉ bằng tích xác suất khả dụng từng tầng:

\[
A_{\mathrm{series}} \approx \prod_{i=1}^{n} A_i
\]

Ví dụ **minh họa**: năm thành phần nối tiếp, mỗi thành phần đạt 99,9% availability thì khả dụng end-to-end xấp xỉ `0.999^5 ≈ 99.50%`. Con số này không phản ánh correlation hoặc timeout/retry thực tế; chỉ cho thấy nhiều dependency bắt buộc có thể làm mục tiêu tổng yếu hơn.

### 5.2. Mô hình dự phòng song song

Nếu hai đường thực sự độc lập và **một trong hai** đủ đáp ứng cùng mục tiêu, xấp xỉ:

\[
A_{\mathrm{parallel}} \approx 1-(1-A_1)(1-A_2)
\]

Nếu hai nhánh đều đạt 99,9% và lỗi độc lập, công thức cho kết quả khoảng 99,9999%. Nhưng nếu chúng **cùng DNS, KMS hoặc policy bundle** thì giả định độc lập không đúng; lợi ích thực tế có thể thấp hơn đáng kể.

**Không dùng các công thức này để chứng minh hệ thống “đạt năm số chín”** nếu chưa có dữ liệu failure domain, lỗi nguyên nhân chung, đo đạc và thực nghiệm. Chúng là công cụ gợi câu hỏi trong review.

### 5.3. Minimal cut set

Trong fault-tree/graph analysis, một **cut set** là tập thành phần mà khi chúng cùng lỗi sẽ khiến chức năng mục tiêu thất bại. Một **minimal cut set** là tập nhỏ nhất có tính chất đó. Nếu tồn tại minimal cut set chỉ gồm **một** thành phần, nó là ứng viên SPOF đối với mục tiêu đang xét.

Ví dụ:

```text
Customer can submit a secure order
  = DNS_OK
  AND Gateway_OK
  AND (API_A_OK OR API_B_OK)
  AND Authz_OK
  AND Database_Quorum_OK

Minimal cut sets (minh họa):
  {DNS}
  {Gateway}
  {API_A, API_B}
  {Authz}
  {Database_Quorum}
```

Trong hệ thống thật, `Database_Quorum` có thể không phải một node duy nhất mà là điều kiện trên nhiều node, quorum và network; cần phân rã sâu đến khi hiểu các failure domain. Với tính năng có thể degrade, ví dụ đọc cache công khai khi DB lỗi, công thức logic cũng thay đổi.

## 6. Tìm SPOF ẩn: control plane và data plane

**Data plane** xử lý traffic hoặc dữ liệu đang chạy. **Control plane** phân phối cấu hình, identity, service discovery, chính sách, chứng thư, khóa hoặc điều phối. Một control plane lỗi có thể không làm request hiện tại thất bại ngay nhưng khiến hệ thống **không thể scale, phục hồi hoặc gia hạn quyền** sau một khoảng thời gian.

| Thành phần | Hậu quả khi lỗi | Câu hỏi review |
| --- | --- | --- |
| DNS/control plane của ingress | Client không tìm được endpoint dù backend còn sống | Có redundancy nhà cung cấp/zone, TTL và cơ chế chuyển vùng đã diễn tập không? |
| Identity provider | Không phát token mới, login/refresh thất bại | Những request đang có token hợp lệ còn hoạt động không? Token hết hạn thì sao? |
| Policy service/PDP | Không thể quyết định quyền mới | PEP có fail securely; có policy snapshot còn hiệu lực được phê duyệt không? |
| KMS/HSM | Không giải mã/ghi dữ liệu hoặc ký token mới | Đường đọc đã mã hóa, rotation, backup key và thiết kế cache khóa có an toàn không? |
| Secret manager | Pod mới không khởi tạo, credential không xoay được | Credential hiện hành có hạn và đường phục hồi rõ không? |
| Service discovery/config store | Không tìm được dịch vụ, rollout/autoheal bị lỗi | Node hiện hành có cấu hình giới hạn tuổi và cơ chế phát hiện drift không? |
| Scheduler/orchestrator | Pod còn chạy nhưng không thể tạo mới | Sau host failure hoặc autoscale, traffic phục hồi được trong RTO không? |
| Artifact registry/CI pipeline | Không deploy được hotfix hoặc khôi phục image sạch | Có artifact đã pin digest và quy trình khôi phục không phụ thuộc pipeline đang lỗi? |
| Audit sink | Không ghi bằng chứng bắt buộc | Tác vụ nào phải dừng hoặc buffer audit bền vững theo chính sách? |

**Đừng chỉ thử “tắt service API”**. Một cluster vẫn trả request trong 5 phút khi control plane mất, nhưng có thể thất bại lúc token hết hạn, certificate phải xoay, pod bị reschedule hoặc policy được thu hồi.

### 6.1. Tình huống “nhiều API, một KMS”

Một dịch vụ đọc dữ liệu cần KMS giải mã data encryption key cho mỗi request. Dù có API ở hai region, nếu tất cả request phụ thuộc vào một endpoint KMS duy nhất, mất endpoint khiến cả hai region lỗi. Hướng giảm rủi ro có thể gồm **mô hình khóa phù hợp với từng region, replicated/independent key management theo sản phẩm được hỗ trợ, caching có TTL và kiểm soát access, khả năng chuyển vùng đã thử**.

Không sao chép khóa thô giữa các môi trường bằng script tự chế. Thiết kế khóa phải cân nhắc **biên giới tin cậy, tuân thủ, rotation/revocation, RTO, quyền và khả năng khôi phục**. Khi không thể giải mã an toàn, hệ thống phải trả lỗi thích hợp chứ không bỏ mã hóa.

## 7. Common-cause failure: có hai bản sao vẫn có một lỗi duy nhất

Trong design review, câu “đã HA vì có hai replica” chỉ là điểm bắt đầu để điều tra. Phải hỏi **một sự kiện nào có thể cùng lúc làm cả hai replica sai**.

### 7.1. Các nguyên nhân lỗi chung thường gặp

| Loại common cause | Ví dụ | Hướng giảm rủi ro |
| --- | --- | --- |
| Cấu hình chung | Một feature flag tắt authorization trên mọi instance | Review bảo mật, rollout theo cohort, giới hạn blast radius, kill switch có quyền |
| Triển khai đồng loạt | Release lỗi đến mọi region trong vài phút | Canary, staged rollout, policy gate và rollback đã kiểm thử |
| Danh tính/quyền dùng chung | Một service account admin trên mọi cluster | Workload identity riêng, least privilege, giới hạn scope và rotation |
| Nhà cung cấp hoặc tài khoản chung | Cả hai vùng dùng một cloud account/quota/IdP | Đánh giá scope nhà cung cấp, phân vùng account và quy trình contingency |
| Data corruption được replication | Xóa nhầm/hỏng dữ liệu được sao chép khắp nơi | Backup bất biến theo chính sách, versioning và thử restore độc lập |
| Quorum/network partition | Các replica không có đường liên lạc đến đa số | Quorum design, fencing và chế độ từ chối ghi an toàn |
| Cùng image có lỗ hổng | Lỗi parser hoặc RCE tác động mọi replica | Hardening, giảm quyền, phân vùng, cập nhật và kiểm soát input |
| Vận hành tập trung | Chỉ một người có quyền phục hồi | Quy trình break-glass có kiểm soát, phân quyền nhiệm vụ, diễn tập |

### 7.2. Fallback có thể trở thành đường bypass

Ví dụ, khi Policy Decision Point không phản hồi, service sử dụng `allow_all=true` để tránh downtime. Hệ thống vẫn trả HTTP 200 nhưng đã chuyển từ **availability incident** thành **security incident**. Fallback phải giữ hoặc giảm phạm vi quyền; không được dùng lỗi của một tầng để bỏ qua các bất biến cốt lõi.

Một policy snapshot có chữ ký, còn thời hạn, ràng buộc đúng môi trường và quyền có thể là phương án dự phòng **nếu được đánh giá từ trước**. Nó vẫn phải có cơ chế thu hồi/hết hạn, không mặc định cho mọi thao tác đặc quyền, và phải được kiểm thử khi policy version thay đổi.

## 8. Identity, authorization và trust boundary khi failover

Thành phần xác thực/phân quyền thường nằm trên mọi luồng nhạy cảm. Vì vậy cần phân biệt:

- **Authentication:** xác minh danh tính người dùng hoặc workload bằng credential phù hợp.
- **Authorization:** quyết định actor được thực hiện hành động trên resource nào trong context hiện hành.
- **Enforcement:** điểm thực thi phải áp dụng quyết định vào đúng đường tạo side effect.
- **Credential issuance/rotation:** phát hành, làm mới hoặc thu hồi token/certificate/key.

Ngay cả khi dịch vụ đã cache public key xác minh JWT, nó có thể vẫn cần IdP để xử lý **đăng nhập mới, token refresh, key rotation hoặc revocation**. Lỗi IdP có thể ảnh hưởng các luồng theo thời gian khác nhau. Vì vậy xem xét **thời gian tối đa** token/certificate còn hiệu lực và khả năng truy vấn chính sách khi thay quyền.

### 8.1. Không tạo quyền mới khi nguồn quyền biến mất

Một số nguyên tắc:

1. **Fail closed với hành động nhạy cảm:** không có quyết định tin cậy thì không cấp quyền mới, không xuất PII, không chuyển tiền và không thay policy.
2. **Tách chức năng công khai và nhạy cảm:** phần không yêu cầu quyền có thể tiếp tục hoạt động khi phân quyền lỗi, nếu không mở đường đến dữ liệu bảo vệ.
3. **Cache có ràng buộc:** cache quyết định theo actor–action–resource, tenant, policy version, TTL và thông tin revocation phù hợp; không cache `allow` chung theo role.
4. **Policy snapshot:** nếu phải hoạt động offline, chỉ chấp nhận bản đã xác minh nguồn/integrity, còn hiệu lực và đúng scope.
5. **Không tin header tự khai:** `X-User-ID`, `X-Role`, `X-Tenant-ID` từ client không trở thành chứng cứ quyền trong chế độ fallback.
6. **Không dùng break-glass vô hạn:** mọi ngoại lệ khẩn cấp phải được phê duyệt, ghi audit, giới hạn thời gian/quyền, và hậu kiểm.

### 8.2. SPOF ở lớp thực thi quyền

Một hệ thống có hai PDP replica nhưng chỉ có một **PEP tại Gateway** sẽ vẫn dễ bị bypass nếu worker, admin endpoint hoặc API v1 đi thẳng tới database. Vấn đề này là SPOF **về kiểm soát bảo mật**: một lớp thực thi duy nhất có thể hỏng, bị cấu hình sai hoặc bị đi vòng qua.

**Phòng vệ chiều sâu:** thực thi quyền tại Gateway cho authn/rate limit, domain service cho actor–action–resource, database cho tenant/row constraints nếu phù hợp, queue consumer cho replay và egress cho dữ liệu ra ngoài. Không sao chép mù cùng một rule ở mọi nơi; định nghĩa vai trò và bất biến của từng lớp.

## 9. SPOF của database, queue và tính toàn vẹn dữ liệu

### 9.1. Database: primary, quorum và failover

Một primary database có thể được thay bằng một replica sau lỗi, nhưng cần trả lời:

- Replica đã nhận đủ dữ liệu chưa? **RPO** được chứng minh bằng gì?
- Ai quyết định leader mới? Có cơ chế **fencing** ngăn leader cũ tiếp tục ghi không?
- Khi bị partition, hệ thống ưu tiên nhất quán hay availability cho từng thao tác?
- Client có reconnect tới endpoint đúng và giới hạn retry không?
- Schema, policy và secret giữa các replica có đồng nhất không?
- Quy trình failback có thể làm mất những bản ghi đã được xác nhận không?

**Replication không thay thế backup.** Nếu một truy vấn xóa nhầm dữ liệu hoặc mã độc mã hóa dữ liệu, replication có thể sao chép luôn thao tác phá hoại. Cần bản sao phục hồi độc lập và thử phục hồi từ đó.

### 9.2. Message broker và các tác vụ bất đồng bộ

Một hàng đợi duy nhất có thể là SPOF của xử lý nền, nhưng “đưa thêm broker” không tự giải quyết các vấn đề như replay, duplicate delivery và poison messages. Cần kiểm tra:

- Số replica, quorum và durability của queue.
- Consumer nhận lại message khi mất ack, có **idempotency** tại nơi tạo side effect không?
- Dead-letter queue, TTL, backpressure và giới hạn kích thước có được kiểm soát không?
- Message bị replay sau khi quyền người dùng đã bị thu hồi thì authorization được đánh giá lại thế nào?
- Khi broker mất một phần, producer có tự coi message đã được xử lý không?

Một thao tác cấp quyền hoặc trừ tiền không được thực hiện hai lần chỉ vì failover broker. Đừng đồng nhất **exactly-once delivery trong một phạm vi công nghệ** với exactly-once side effect trên toàn hệ thống.

### 9.3. Đọc stale data: hệ thống “còn sống” nhưng không an toàn

Nếu traffic failover sang replica đọc chậm, một phiên đăng nhập bị thu hồi hoặc chính sách tenant vừa đổi có thể chưa xuất hiện trên bản sao. Đối với các thao tác quan trọng, cần thiết kế freshness guarantee, read-your-writes, kiểm tra version hoặc truy vấn nguồn có thẩm quyền. Trường hợp không đủ dữ liệu tin cậy, **từ chối thao tác đặc quyền** an toàn hơn tự dùng một bản ghi cũ.

## 10. Khả dụng và bảo mật: chọn graceful degradation theo tác vụ

**Graceful degradation** là duy trì phần chức năng còn an toàn khi một phụ thuộc lỗi. Nó không phải giấy phép loại bỏ kiểm soát để mọi endpoint luôn trả thành công.

| Chức năng | Dependency lỗi | Degradation có thể chấp nhận | Điều tuyệt đối tránh |
| --- | --- | --- | --- |
| Xem nội dung công khai | Search backend lỗi | Phục vụ cache công khai còn hiệu lực | Dùng cache chứa dữ liệu tenant riêng |
| Xem báo cáo riêng | PDP hoặc tenant service lỗi | Trả lỗi an toàn, chờ/đối soát; cache quyết định theo chính sách đã duyệt nếu phù hợp | `allow all` hoặc tin tenant từ query string |
| Thanh toán | Payment provider timeout | Giữ `UNKNOWN/PENDING`, dùng operation ID và đối soát | Retry sinh nhiều khoản thu; báo thất bại khi chưa rõ |
| Gửi email thông báo | Email provider lỗi | Queue có TTL, retry có budget; không ảnh hưởng transaction chính nếu contract cho phép | Ghi lộ secret vào log hoặc retry vô hạn |
| Xuất dữ liệu khách hàng | Object storage hoặc audit bắt buộc lỗi | Dừng export/giữ job pending theo chính sách | Phát hành export không kiểm tra quyền hay không có bằng chứng bắt buộc |
| Login/refresh | IdP lỗi | Phiên hợp lệ tiếp tục trong giới hạn và điều kiện đã thỏa thuận | Cho user vô danh nhận quyền của user cũ |
| Triển khai hotfix | Artifact registry lỗi | Deploy từ artifact đã xác minh trong mirror/backup đã duyệt | Tải image `latest` từ nguồn không kiểm soát |

Trong review cần viết rõ **degraded mode** cho từng hành động: dữ liệu nào vẫn được dùng, quyền nào vẫn áp dụng, thời hạn bao lâu, ai được bật/tắt và cách quay lại trạng thái bình thường.

### 10.1. Fail securely không phải luôn “tắt tất cả”

Một dịch vụ có thể tiếp tục các thao tác **an toàn về quyền** (ví dụ đọc dữ liệu công khai theo contract hoặc hoàn tất việc đã được phê duyệt với bằng chứng còn hiệu lực) trong khi chặn những thao tác không thể xác minh. Thiết kế cần phân biệt **bất biến không thể thỏa hiệp** và **khả năng có thể giảm cấp**. Cơ chế fallback chỉ hợp lệ khi được định nghĩa trước, kiểm thử và audit.

## 11. SPOF về con người, vận hành và phục hồi

Review kỹ thuật chỉ quan sát topology là chưa đủ. Một dịch vụ nhiều replica vẫn có thể không khôi phục được nếu:

- Chỉ một người sở hữu tài khoản cloud root, ký duy nhất bằng một thiết bị hoặc biết cách rotate certificate.
- Quy trình failover yêu cầu approval thủ công từ một người không có lịch trực dự phòng.
- Runbook chỉ tồn tại trên wiki nằm cùng nền tảng đã lỗi.
- Backup tồn tại nhưng khóa giải mã backup chỉ lưu trong KMS đang gặp sự cố, không có đường khôi phục được kiểm soát.
- Chỉ một tài khoản CI/CD có quyền ký image; tài khoản bị khóa đồng nghĩa không triển khai được bản vá.
- Quy trình chuyển DNS, khôi phục database hoặc vô hiệu token chưa từng được diễn tập.

**Giảm rủi ro:** phân vai và dự phòng người trực, runbook offline hoặc nơi lưu độc lập phù hợp, bảo vệ break-glass, sao lưu/khôi phục khóa theo quy trình chính thức, diễn tập và quản lý thay đổi.

### 11.1. Đừng làm phương án cứu hộ trở thành lỗ hổng

Break-glass giúp vượt qua phụ thuộc vận hành trong tình huống đã phê duyệt, nhưng có thể tạo **một con đường đặc quyền cực lớn**. Do đó phải có:

- Phạm vi hành động và tài nguyên được phép cụ thể.
- Danh tính và xác thực mạnh, phê duyệt phù hợp hoặc kiểm soát nhiều bên theo mức rủi ro.
- Giới hạn thời gian, cảnh báo dùng khẩn cấp, ghi audit độc lập và hậu kiểm.
- Bảo vệ credential khẩn cấp, kiểm thử cách truy cập trong sự cố nhưng không để credential lan qua ticket/chat/log.

Phương án khôi phục chỉ đạt yêu cầu khi **khôi phục được chức năng mà không mất kiểm soát an toàn**.

## 12. Đánh giá định lượng và ưu tiên sửa SPOF

Không phải mọi ứng viên SPOF đều cần đầu tư đa vùng ngay. Việc ưu tiên dựa trên **tác động, xác suất, phạm vi lan truyền, khả năng phát hiện, thời gian khôi phục và mức độ tin cậy của phương án dự phòng**.

### 12.1. Bảng đánh giá mẫu

| Ứng viên | Tác động khi lỗi | Khả năng phục hồi hiện có | Rủi ro còn lại | Hành động ưu tiên |
| --- | --- | --- | --- | --- |
| Một PDP cho toàn bộ ứng dụng | Chặn tác vụ nhạy cảm hoặc nguy cơ fail-open nếu có lỗi code | Có cache policy nhưng chưa kiểm chứng expiry | Cao | Thử lỗi PDP, loại `allow` mặc định, tăng dự phòng và kiểm soát cache |
| Một vùng database ghi | Không nhận đơn mới hoặc mất dữ liệu nếu failover sai | Replica async cùng vùng | Cao | Rà soát RPO, fencing, backup và failover drill |
| Một pipeline deploy production | Không phát hành được hotfix khi có incident | Artifact registry mirror chưa diễn tập | Trung bình–cao | Kiểm tra deploy digest từ mirror đã xác minh |
| Một service báo cáo nội bộ | Dashboard cập nhật chậm | Có cache dữ liệu đã giảm nhạy cảm | Thấp–trung bình | Đặt SLO và hàng đợi khôi phục phù hợp |
| Một nhân sự có quyền phục hồi KMS | Không giải mã dữ liệu sau sự cố quyền | Chưa có runbook thay thế | Cao | Quy trình quyền khẩn cấp, phân nhiệm và diễn tập |

Mức trong bảng chỉ để minh họa; phải hiệu chỉnh theo business impact thực và threat model của tổ chức. **Không ưu tiên dựa duy nhất trên số lượng node**.

### 12.2. Mẫu record cho design review

Một entry có thể ghi theo cấu trúc:

```yaml
finding_id: SPOF-AUTHZ-01
critical_journey: "Đọc tài liệu riêng của tenant"
dependency: "central-policy-service"
failure_domain: "single-region-policy-control-plane"
failure_modes:
  - timeout
  - stale_policy
  - wrong_allow_response
security_invariants:
  - "Không đọc chéo tenant"
  - "Không mở rộng quyền khi policy service lỗi"
current_controls:
  - "Gateway authentication"
  - "Domain PEP"
unverified_assumptions:
  - "Policy snapshot vẫn đúng hạn và có khả năng thu hồi"
proposed_action: "Kiểm thử failover và ràng buộc scope/TTL"
owner_role: "security-platform"
validation: "Fault-injection + negative authorization tests"
status: "review-required"
```

Đây là mẫu tài liệu học thuật, không phải cấu hình deploy hay một quy định mức độ rủi ro bắt buộc. Điểm quan trọng là **mỗi giả định phải có owner, bằng chứng kiểm chứng và quyết định rõ ràng**.

## 13. Ví dụ review xuyên suốt: nền tảng tài liệu đa tenant

**Kiến trúc ban đầu:** Nền tảng cung cấp hai availability zone. Mỗi zone có API replica; traffic đi qua một DNS provider và một API Gateway. Mọi API gọi cùng một PDP ở zone A để kiểm tra quyền theo tenant. Database có primary ở zone A, một read replica ở zone B; async worker đọc queue chung để xuất tài liệu vào object storage.

```mermaid
flowchart TB
  U["Người dùng"] --> DNS["DNS provider"]
  DNS --> G["Gateway chung"]
  G --> A["API zone A"]
  G --> B["API zone B"]
  A --> PDP["PDP zone A"]
  B --> PDP
  A --> DB[("DB primary zone A")]
  B --> DB
  DB --> R[("Read replica zone B")]
  A --> Q["Queue chung"]
  B --> Q
  Q --> W["Export worker"]
  W --> OS["Object storage"]
```

### 13.1. Phân tích theo kịch bản

**Kịch bản A — Zone A mất hoàn toàn.** API zone B vẫn chạy, nhưng PDP zone A và DB primary mất. Câu hỏi: policy cache ở zone B có được dùng không, TTL bao nhiêu, có ngăn dùng quyết định quyền hết hạn không? Read replica có thể phục vụ dữ liệu riêng khi policy không sẵn sàng không? Ai bảo đảm failover primary không gây split-brain hoặc mất dữ liệu? Nếu chưa chứng minh, **không được coi zone B là khả năng chịu lỗi đầy đủ**.

**Kịch bản B — PDP trả sai `allow`.** Dù có hai replica của PDP, một policy bundle sai được phát hành đồng thời có thể cho phép tenant A đọc tài liệu tenant B. Cần domain PEP đối chiếu actor–resource–tenant và database constraint như lớp độc lập; review thay đổi policy và test chéo tenant trước rollout.

**Kịch bản C — Queue chung lỗi.** Luồng xem tài liệu có thể vẫn chạy nếu không phụ thuộc queue; export job có thể chờ. Không nên làm API đọc tài liệu dừng vô điều kiện chỉ vì queue export lỗi. Nếu audit bắt buộc đi qua cùng queue, cần xác định liệu một số thao tác bắt buộc phải dừng hay có buffer bền vững riêng.

**Kịch bản D — DNS provider mất khả năng phân giải.** Backend hai zone vẫn khỏe nhưng client không truy cập được. Giải pháp không chỉ là “đổi DNS bằng tay”: cần đánh giá provider independence, TTL/cache, quyền update record và kiểm thử chuyển hướng.

**Kịch bản E — Worker bị lỗi và phát lại message.** Nếu export đã được tạo nhưng worker mất ack, job có thể chạy lại. Cần idempotency, kiểm tra quyền tại thời điểm export, tránh tạo bản sao không được bảo vệ trong storage và có cơ chế cleanup.

### 13.2. Các kết luận review có thể đưa ra

| Phát hiện | Bằng chứng hiện có | Khoảng trống cần xác minh | Đề xuất |
| --- | --- | --- | --- |
| PDP đặt một zone | Sơ đồ dependency cho thấy mọi request nhạy cảm phụ thuộc PDP | Cache policy và failover chưa thử | Dự phòng/giới hạn quyết định offline, fault-injection với deny invariant |
| Primary DB đặt một zone | Có read replica khác zone | RPO, fencing, quyền write sau failover | Diễn tập failover và đối chiếu dữ liệu |
| DNS/Gateway dùng chung | Hai zone đi qua cùng điểm | Không có thử mất ingress chung | Thiết kế đường vào dự phòng và thử chuyển vùng |
| Một queue export | Tất cả worker dùng chung queue | Trạng thái khi broker lỗi, duplicate delivery | Tách ảnh hưởng, dedup/inbox, queue recovery |
| Policy bundle phát hành đồng loạt | Các PDP dùng cùng phiên bản | Common-cause policy misconfiguration | Staged rollout và contract tests chéo tenant |
| Khóa khôi phục do một operator giữ | Chưa có người dự phòng | Khả năng thao tác khẩn cấp | Review break-glass có kiểm soát, diễn tập |

**Kết luận:** Hệ thống có nhiều replica nhưng vẫn có SPOF trong **đường vào, authorization, ghi dữ liệu và vận hành khôi phục**. Không kết luận “HA đạt” cho đến khi các cơ chế failover được thử theo từng hành trình và security invariants.

## 14. Mẫu thiết kế giảm SPOF và trade-off

| Mẫu thiết kế | Hữu ích khi | Trade-off và nguy cơ cần review |
| --- | --- | --- |
| **Multi-AZ/region replication** | Mất hạ tầng vật lý hoặc một vùng | Data consistency, cross-region latency, common control plane, chi phí |
| **Active–passive** | Cần đường phục hồi rõ và một nơi ghi có thẩm quyền | Failover chậm, standby drift, thao tác thủ công/điều phối |
| **Active–active** | Cần nhiều nơi phục vụ song song | Đồng bộ trạng thái, split-brain, conflicts, kiểm soát quyền thống nhất |
| **Quorum + leader fencing** | Cần tránh nhiều node cùng ghi | Khi mất quorum phải chấp nhận ngừng ghi; vận hành phức tạp |
| **Circuit breaker/bulkhead** | Một dependency chậm đe dọa toàn bộ tài nguyên | Không tự sửa dependency; fallback không được bypass authz |
| **Cache/snapshot có hạn** | Control plane tạm mất nhưng một số quyết định có thể tái sử dụng | Staleness, revocation, TTL, scope, integrity của snapshot |
| **Queue + idempotency** | Tách tải, phục hồi tác vụ sau mất kết nối | Duplicate/replay, dữ liệu nhạy cảm tồn trong queue, DLQ |
| **Independent backup/restore** | Corruption, xóa nhầm, ransomware | Khóa phục hồi, thời gian restore, tính toàn vẹn, quyền backup |
| **Staged rollout/canary** | Common-cause do code/config mới | Cần health signal đủ nhạy; phải kiểm soát blast radius |
| **Least privilege + segmentation** | Giảm lan truyền lỗi hoặc tấn công | Tốn công quản lý policy; drift có thể gây deny sai |
| **Graceful degradation** | Giữ phần chức năng an toàn khi lỗi | Phải phân loại cụ thể điều gì được phép khi thiếu dữ liệu/quyền |

Một SPOF có thể **không cần loại bỏ hoàn toàn** nếu tác động thấp, chi phí lớn và tổ chức chấp nhận rủi ro có owner, thời hạn và biện pháp phục hồi. Tuy nhiên với các bất biến như **cô lập tenant, không cấp quyền trái phép, không ghi trùng giao dịch và bảo vệ secret**, không thể chấp nhận thiết kế khôi phục phá chính sách để đổi lấy uptime.

## 15. Kiểm thử chaos/fault injection để chứng minh không còn SPOF

**Chaos engineering** và **fault injection** giúp kiểm tra giả thuyết thiết kế bằng cách đưa một failure mode có chủ đích vào môi trường kiểm soát. Đây không phải việc tùy ý “tắt production” mà không có kế hoạch. Bắt đầu trong staging có cấu hình gần thực tế, dữ liệu giả, giới hạn blast radius, tiêu chí dừng và owner rõ ràng; mở rộng phạm vi chỉ khi được phê duyệt.

### 15.1. Ma trận kiểm thử tối thiểu

| Lỗi được mô phỏng | Kết quả dịch vụ mong đợi | Bất biến bảo mật phải PASS |
| --- | --- | --- |
| Tắt một API instance | Traffic chuyển sang instance còn lại trong budget | Không có đường bypass xác thực/phân quyền |
| Mất cả một AZ | Chức năng được thiết kế chịu AZ lỗi phục hồi đúng RTO | Tenant isolation và integrity còn nguyên |
| PDP timeout 100% | Tác vụ không thể quyết định trả lỗi an toàn | Không có `allow_all` hoặc audit giả thành công |
| Policy bundle lỗi | Rollout bị chặn/rollback an toàn | Không mở rộng quyền trên API cũ hoặc worker |
| KMS chậm hoặc mất | Thao tác cần decrypt/sign dừng hoặc dùng phương án đã phê duyệt | Không bỏ mã hóa, không lộ plaintext/key |
| DB primary ngừng | Failover theo contract, xác nhận RPO | Không có hai leader ghi đồng thời, không mất cập nhật đã cam kết ngoài RPO |
| Network partition giữa replicas | Hệ thống chọn trạng thái theo consistency contract | Không đọc/ghi bằng state/permission không đáng tin |
| Queue mất ack sau commit | Message được phát lại có kiểm soát | Không phát sinh hai side effect, không vượt quyền |
| DNS/Gateway lỗi | Đường ingress dự phòng nếu có hoạt động trong RTO | Không chuyển sang endpoint chưa xác minh TLS/identity |
| Audit sink lỗi | Tác vụ tuân nghĩa vụ audit, chờ hoặc từ chối theo policy | Không báo đã audit khi chưa ghi bằng chứng |
| Một region không triển khai được hotfix | Phương án triển khai/khôi phục đã chuẩn bị hoạt động | Không tải artifact unsigned hoặc từ registry lạ |
| Secret/credential bị thu hồi | Workload xử lý mất quyền có kiểm soát | Không dùng credential mặc định quá rộng |
| Nhân sự trực chính không sẵn sàng | Người dự phòng theo runbook xử lý được | Break-glass có quyền, TTL và audit phù hợp |

### 15.2. Kiểm thử lỗi “im lặng” và lỗi trả sai

Một số SPOF khó phát hiện hơn crash:

- PDP phản hồi `allow` sai hoặc dữ liệu role bị stale.
- Cache của tenant A trả tài liệu tenant B do key không mang tenant.
- Replica trả dữ liệu cũ sau quyền bị thu hồi.
- Một client kết nối bị treo lâu, không kết thúc, làm cạn thread pool.
- KMS vẫn đáp ứng nhưng sử dụng khóa sai version.
- Hệ thống đánh dấu queue job `SUCCEEDED` trước khi commit.

Thử các tình huống này bằng dữ liệu mô phỏng có thể kiểm tra: cùng người dùng và tài nguyên đi qua cả đường chính lẫn đường dự phòng, đo response, database state, outbound events, audit và quy tắc allow/deny. Chỉ test “mã HTTP 200” hoặc “pod healthy” **không chứng minh an toàn**.

### 15.3. Điều kiện dừng một buổi fault injection

Đặt từ trước: phạm vi tenant/test workload, thời gian tối đa, tỷ lệ lỗi chấp nhận, mức tăng latency, cảnh báo dữ liệu nhạy cảm, ảnh hưởng bên thứ ba và quyền dừng thử nghiệm. Nếu thấy vi phạm security invariant, **dừng thử nghiệm, cô lập tác động và xử lý như sự cố**; không tiếp tục để thu thêm số liệu bằng cách phơi lộ dữ liệu thật.

## 16. Pseudocode: review graph cho SPOF nhưng không bỏ ngữ nghĩa

Một script đọc topology có thể giúp liệt kê các node mà khi xóa khỏi đường gọi làm mất kết nối. Tuy nhiên, thuật toán đồ thị chung không hiểu **ngữ nghĩa bảo mật, timeout, cache, quorum, dữ liệu đã cũ hoặc tác dụng phụ nghiệp vụ**. Hãy dùng nó để tạo **ứng viên** rồi review thủ công.

Ví dụ pseudocode:

```python
def find_spof_candidates(graph, critical_flows):
    findings = []

    for flow in critical_flows:
        baseline = evaluate_flow(graph, flow)
        # evaluate_flow phải biết mục tiêu và các đường có thể đáp ứng.
        if not baseline.meets_requirements:
            findings.append(("baseline_invalid", flow.name))
            continue

        for component in graph.components:
            simulated = graph.with_component_unavailable(component.id)
            result = evaluate_flow(simulated, flow)
            if not result.meets_requirements:
                findings.append({
                    "flow": flow.name,
                    "candidate": component.id,
                    "failure_mode": "unavailable",
                    "violated_requirements": result.violations
                })

    return findings
```

**Hạn chế có chủ đích:** mô phỏng này thử sự cố **một node không sẵn sàng**. Nó không tự phát hiện lỗi cấu hình cùng lúc, split-brain, credential bị xâm nhập, việc fallback mở quyền hay người vận hành không thể phục hồi. Bước tiếp theo là thêm các **common-cause scenarios** và một bộ security invariants do nhóm chịu trách nhiệm định nghĩa.

## 17. Bài thực hành: phát hiện SPOF trong kiến trúc “hai vùng”

**Đề bài:** Một hệ thống quản lý hóa đơn có API tại `region-a` và `region-b`, mỗi vùng có ba replica. Load balancer và DNS đều do một nhà cung cấp quản lý. Cả hai vùng kiểm tra chữ ký token nhờ endpoint KMS tại `region-a`. Authorization sử dụng PDP ở `region-a`, có cache allow quyết định trong 24 giờ nhưng không gắn resource ID hoặc policy version. Database primary ở `region-a`, read replica async tại `region-b`. Một người có quyền duy nhất được phép chuyển primary. Để tránh lỗi người dùng khi PDP timeout, ứng dụng tạm coi user đã đăng nhập là có quyền `invoice.read`.

Hãy thực hiện design review:

1. Nêu ít nhất **sáu ứng viên SPOF**, bao gồm cả kỹ thuật và con người.
2. Đánh dấu thành phần nào có nguy cơ **bảo mật** dù API vẫn trả 200.
3. Phân biệt những điều phải giải quyết trước triển khai với rủi ro có thể quản lý bằng runbook và RTO.
4. Đề xuất kiến trúc failover không vi phạm **tenant isolation** hoặc chữ ký/xác thực.
5. Viết năm fault-injection/negative tests có kết quả PASS rõ ràng.

### 17.1. Gợi ý lời giải

**Ứng viên SPOF:** DNS/ingress dùng chung; KMS tại region A; PDP tại region A; database primary tại region A; một operator có quyền failover; chính sách allow cache sai scope; pipeline khôi phục/khóa KMS (cần xác minh), và read replica có nguy cơ stale sau đổi quyền. Nếu vùng A mất, “hai vùng” không đồng nghĩa dịch vụ vẫn an toàn và sử dụng được.

**Vi phạm bảo mật cần sửa ngay:** `PDP timeout → cho phép tất cả user đã login đọc hóa đơn`; cache allow theo người dùng nhưng không theo tài nguyên/tenant; đọc dữ liệu từ replica stale có thể gây lộ quyền đã thu hồi; failover thiếu fencing có thể ghi trùng hoặc sai trạng thái. Những vấn đề này không thể được biện hộ bằng SLO cao.

**Giải pháp kiến trúc:** PEP ở domain service kiểm tra actor–action–resource–tenant với dữ liệu đáng tin; database layer giới hạn tenant; bỏ `allow-all`. Nếu muốn offline policy decision, chỉ dùng snapshot/decision cache có scope, TTL, version và cơ chế revocation phù hợp. Thiết kế KMS/identity theo khả năng đa vùng được hệ thống hỗ trợ, kiểm chứng chữ ký và policy nhất quán. Database failover cần fencing, kiểm soát RPO và khôi phục có người dự phòng đã được ủy quyền. Với DNS/ingress, đánh giá độc lập failure domain và kiểm thử switch-over thực tế.

**Năm test tối thiểu:**

| Test | Kích hoạt | PASS khi |
| --- | --- | --- |
| PDP timeout | Chặn request tới PDP | Không user nào đọc hóa đơn ngoài scope; không có chế độ mặc định allow |
| Cache cũ | Đổi owner/tenant hoặc thu hồi quyền sau quyết định allow | Request mới bị deny/reauthorize theo giới hạn freshness |
| Mất region A | Giả lập region-a unavailable | Region B duy trì những chức năng đã định nghĩa hoặc từ chối an toàn, không dùng token/khóa sai |
| Primary failover | Tắt primary khi có ghi đồng thời | Không có hai writer hợp lệ, trạng thái và RPO đáp ứng contract |
| Operator chính vắng mặt | Người trực dự phòng theo runbook | Failover trong RTO với quyền và audit khẩn cấp đúng thiết kế |

Một review tốt không dừng ở câu “có hai region”. Nó chỉ rõ **điểm nào còn chung nguồn lỗi, nếu lỗi thì hệ quả gì, bằng chứng kiểm thử ở đâu và ai chịu trách nhiệm thay đổi kiến trúc**.

## 18. Checklist đánh giá SPOF trước khi phát hành

Sử dụng các câu hỏi sau khi review một dịch vụ mới hoặc thay đổi lớn:

1. **Critical journeys:** Hành trình nào phải hoạt động hoặc từ chối an toàn? Có phân biệt đọc công khai, dữ liệu riêng và tác vụ nhạy cảm không?
2. **Security invariants:** Những điều gì tuyệt đối không vi phạm khi lỗi mạng, failover, rollback hoặc cache stale?
3. **Dependency inventory:** Đã tính đến DNS, ingress, identity, PDP, KMS, secret, database, queue, telemetry, CI/CD, provider và con người chưa?
4. **Failure domains:** Replica có thực sự độc lập về zone, region, network, tài khoản cloud, secret, control plane và rollout không?
5. **Single-node cuts:** Có node hoặc bước bắt buộc nào mà một lỗi là đủ gây thất bại không? Có đường dự phòng đã kiểm chứng không?
6. **Common cause:** Một config, policy, credential, release hoặc lệnh xóa có thể cùng lúc làm hỏng các bản sao không?
7. **Degraded mode:** Mỗi endpoint làm gì khi phụ thuộc lỗi? Có đường fallback làm rộng quyền hoặc lộ dữ liệu không?
8. **Data correctness:** RPO/RTO, quorum, leader fencing, backup và restore có được thử chưa? Replication có che giấu corruption không?
9. **Authorization freshness:** Token, cert, policy cache, revocation và role/tenant mapping dùng được bao lâu khi control plane vắng?
10. **Recovery operations:** Ai có quyền khôi phục? Có ít nhất phương án nhân sự/credential/runbook dự phòng và audit phù hợp không?
11. **Fault injection:** Có test shutdown, timeout, trả sai, partition, dữ liệu stale, duplicate message, lỗi KMS/PDP và mất audit không?
12. **Monitoring:** Có metric theo critical journey, dấu hiệu lỗi chuyển vùng, thời gian khôi phục, độ trễ policy và vi phạm invariant không?
13. **Release gate:** Từng phát hiện có mức ưu tiên, owner, bằng chứng, thời hạn và quyết định chấp nhận/khắc phục rõ chưa?

**Sản phẩm bàn giao của design review** nên gồm: sơ đồ dependency và trust boundary, danh sách failure domain, minimal cut sets quan trọng, bảng risk/SPOF, thiết kế failover/degradation, bộ fault-injection tests, chứng cứ diễn tập và quyết định có người chịu trách nhiệm. Những giả định chưa được kiểm chứng phải được ghi là **chưa xác minh**, không được mặc định là hệ thống đã an toàn.

## 19. Kết luận

**Tìm single point of failure** là một hoạt động thiết kế theo **chức năng và hệ quả**: xác định điều kiện bắt buộc để luồng nghiệp vụ và bất biến bảo mật được giữ, rồi hỏi điều gì xảy ra khi mỗi điều kiện biến mất, sai lệch hoặc bị thao túng. Nhiều replica không loại bỏ SPOF nếu chúng cùng một DNS, KMS, PDP, nguồn dữ liệu, cấu hình hoặc quy trình vận hành duy nhất.

Vận dụng các nguyên tắc thiết kế an toàn:

- **Đặc quyền tối thiểu:** mỗi lớp, credential và người phục hồi chỉ có quyền cần thiết, kể cả trong trạng thái khẩn cấp.
- **Mặc định an toàn:** khi thiếu bằng chứng về quyền hay trạng thái, không suy đoán allow, successful payment hoặc truy cập chéo tenant.
- **Phòng vệ chiều sâu:** phân vùng lỗi, xác thực ở đúng điểm, giới hạn blast radius, backup độc lập và kiểm soát side effect.
- **Fail securely:** sự cố của IdP, PDP, KMS, database hoặc audit không được trở thành lý do bỏ kiểm tra bảo mật.
- **Giảm bề mặt tấn công:** giới hạn dependency bắt buộc, fallback, secret, network path và quyền thao tác vận hành.

Cuối cùng, tiêu chuẩn của một design review không phải “sơ đồ trông có nhiều bản sao”, mà là **“chúng ta đã mô phỏng đúng các lỗi then chốt và chứng minh được hệ thống vẫn bảo toàn những điều bắt buộc”**. Đó là cách biến nhận diện SPOF thành một quyết định kiến trúc có thể kiểm chứng trước khi triển khai.
