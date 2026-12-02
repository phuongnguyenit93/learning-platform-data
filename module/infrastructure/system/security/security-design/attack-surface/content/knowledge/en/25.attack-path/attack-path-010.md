# Attack path likelihood: ước lượng khả năng một đường tấn công xảy ra

**Attack path likelihood** là mức độ có khả năng một chuỗi bước tấn công cụ thể được thực hiện thành công trong bối cảnh hệ thống, đối thủ, thời điểm và các biện pháp kiểm soát đang tồn tại. Một attack path mô tả cách attacker có thể đi từ điểm vào ban đầu đến tài sản hoặc mục tiêu có giá trị, thông qua các bước như khai thác lỗ hổng, chiếm danh tính, vượt trust boundary, di chuyển ngang, lấy quyền cao hơn và truy cập dữ liệu.

Ước lượng likelihood giúp đội bảo mật phân biệt đường tấn công chỉ tồn tại trên lý thuyết với đường có điều kiện khai thác thực tế. Một dịch vụ có lỗ hổng nghiêm trọng nhưng không thể truy cập từ vị trí attacker và được cô lập tốt có thể có likelihood thấp hơn một API cấu hình sai đang public, dùng credential có quyền rộng và không có kiểm soát bổ sung. Ngược lại, một đường tấn công có xác suất thấp nhưng dẫn đến mất dữ liệu lớn vẫn có thể cần xử lý ưu tiên do impact rất cao.

Likelihood không phải lời tiên đoán chắc chắn hay một con số khách quan tuyệt đối. Nó là đánh giá có căn cứ, gắn với giả định, evidence, thời hạn và mức độ không chắc chắn. Giá trị của nó nằm ở khả năng giải thích vì sao một path dễ hoặc khó thực hiện, yếu tố nào làm thay đổi đánh giá và kiểm soát nào có thể cắt đường tấn công.

## Attack path và likelihood trong attack surface

Attack path thường gồm các node và edge. Node có thể là identity, endpoint, workload, host, cloud account, database hoặc dữ liệu. Edge mô tả khả năng chuyển từ node này sang node khác thông qua một điều kiện như network reachability, credential, trust relationship, permission, vulnerability hoặc thao tác nghiệp vụ.

~~~mermaid
flowchart LR
    A[External attacker] -->|Public endpoint| B[Internet-facing API]
    B -->|Exploit or weak auth| C[Application identity]
    C -->|Overprivileged role| D[Cloud control plane]
    D -->|Read permission| E[Customer data store]
    E -->|Export path| F[Data exfiltration]
    B -.->|WAF / rate limit| X[Preventive control]
    C -.->|Least privilege| Y[Privilege boundary]
    D -.->|Audit / alert| Z[Detection control]
~~~

Sơ đồ chỉ là ví dụ. Mỗi edge cần điều kiện và evidence cụ thể. Chẳng hạn, "Application identity có thể truy cập cloud control plane" phải được xác minh bằng trust policy, permission, token issuance và resource scope; không thể suy ra chỉ từ tên role.

### Phân biệt các khái niệm

| Khái niệm | Câu hỏi |
|---|---|
| Attack path | Attacker cần đi qua những bước nào để đạt mục tiêu? |
| Attack path likelihood | Trong bối cảnh hiện tại, path có khả năng được thực hiện đến mức nào? |
| Impact | Nếu path thành công, hậu quả là gì? |
| Risk | Mức rủi ro tổng hợp từ likelihood, impact và bối cảnh |
| Exploitability | Điều kiện và độ khó kỹ thuật để khai thác một điểm yếu cụ thể |
| Exposure | Attacker có thể tiếp cận tài sản hoặc điểm yếu từ đâu? |
| Threat capability | Năng lực, quyền truy cập và nguồn lực của nhóm attacker được xét |
| Control effectiveness | Biện pháp kiểm soát có ngăn, phát hiện hoặc giới hạn path hiệu quả đến đâu? |

Likelihood không đồng nghĩa với CVSS, severity hoặc impact. CVSS có thể hỗ trợ đánh giá mức độ nghiêm trọng của một vulnerability, nhưng không tự tính likelihood của toàn bộ đường tấn công trong môi trường cụ thể. Một vulnerability có exploitability cao vẫn có thể không tạo được path đến mục tiêu nếu có boundary hiệu quả; một chuỗi nhiều điểm yếu nhỏ có thể tạo thành path khả thi khi kết hợp.

## Vì sao cần ước lượng likelihood theo path?

Đánh giá từng lỗ hổng riêng lẻ có thể bỏ qua cách attacker kết hợp nhiều điều kiện. Một quyền đọc metadata có thể không nghiêm trọng khi đứng riêng, nhưng nếu nó cho phép lấy token, token đó assume được role khác và role mới đọc được dữ liệu production, chuỗi này tạo ra một path đáng chú ý.

Ước lượng theo path giúp:

- Ưu tiên các chuỗi có thể dẫn đến crown jewels hoặc trust boundary quan trọng.
- Xác định điểm vào và điều kiện cần thiết để attacker tiến sâu.
- Phát hiện quyền hoặc cấu hình nhỏ nhưng có thể kết hợp thành privilege escalation.
- So sánh nhiều phương án giảm thiểu theo khả năng cắt edge hoặc phá vỡ prerequisite.
- Đánh giá tác dụng thực tế của MFA, segmentation, least privilege, hardening và detection.
- Gắn mức ưu tiên với threat intelligence và bằng chứng exploitation hiện có.
- Giải thích cho chủ tài sản vì sao một đường cần xử lý trước.

Path likelihood cũng giúp tránh tập trung quá mức vào số lượng CVE. Một hệ thống có nhiều finding severity cao nhưng không reachable có thể ít cấp bách hơn một path gồm misconfiguration, credential exposure và quyền truy cập rộng đang hoạt động.

## Xây dựng attack path trước khi chấm likelihood

Không thể đánh giá path nếu các bước, điều kiện và mục tiêu chưa được mô tả rõ. Path nên bắt đầu từ một attacker profile hoặc điểm vào cụ thể và kết thúc tại một mục tiêu có ý nghĩa.

### Thành phần của path

- **Initial access:** vị trí hoặc quyền ban đầu, ví dụ Internet, tài khoản người dùng, VPN, endpoint hoặc repository.
- **Prerequisite:** điều kiện phải có trước khi thực hiện bước tiếp theo.
- **Technique/action:** hành động như exploit, phishing, token theft, abuse trust hoặc lateral movement.
- **Intermediate asset:** service, host, identity, queue, control plane hoặc workload trung gian.
- **Privilege transition:** thay đổi quyền hoặc trust context.
- **Target asset:** dữ liệu, hệ thống quản trị, production environment hoặc business function.
- **Success condition:** trạng thái quan sát được cho biết attacker đã đạt mục tiêu.
- **Control:** preventive, detective hoặc response control ảnh hưởng đến edge.

### Mô tả edge có thể kiểm chứng

Một edge tốt cần chỉ rõ:

| Trường | Nội dung |
|---|---|
| From / To | Node nguồn và node đích |
| Action | Attacker phải thực hiện gì |
| Required access | Network, identity, role hoặc session cần có |
| Preconditions | Vulnerability, misconfiguration hoặc trust condition |
| Evidence | Log, policy, scan, test hoặc configuration reference |
| Control | Biện pháp ngăn/chặn/phát hiện đang áp dụng |
| Time window | Điều kiện có hiệu lực trong khoảng thời gian nào |
| Confidence | Mức độ chắc chắn của bằng chứng |
| Owner | Nhóm chịu trách nhiệm xác minh |

Không tạo edge chỉ vì hai service có kết nối. Kết nối network không đồng nghĩa có quyền đọc dữ liệu; quyền gọi API không đồng nghĩa có quyền thực hiện mọi action; và một identity tồn tại không đồng nghĩa attacker có thể chiếm hoặc sử dụng identity đó.

## Các yếu tố ảnh hưởng đến likelihood

Likelihood nên được phân tích từ nhiều yếu tố có quan hệ với nhau. Không phải path nào cũng cần cùng một bộ yếu tố, nhưng đánh giá cần nêu rõ yếu tố nào làm path dễ hơn hoặc khó hơn.

### 1. Khả năng tiếp cận điểm vào

Xem xét attacker có thể tiếp cận điểm vào từ Internet, mạng đối tác, endpoint người dùng, VPN, tenant khác hoặc môi trường nội bộ hay không.

Các dấu hiệu làm likelihood tăng:

- Endpoint public hoặc không yêu cầu xác thực phù hợp.
- Dịch vụ quản trị mở rộng đến mạng không tin cậy.
- API cho phép truy cập từ nhiều tenant mà không có boundary rõ.
- DNS, routing hoặc firewall mở rộng ngoài dự kiến.
- Thiết bị hoặc tài khoản có thể truy cập từ xa với kiểm soát yếu.

Các dấu hiệu làm likelihood giảm:

- Network segmentation được xác minh.
- Private endpoint và egress allowlist phù hợp.
- Access gateway yêu cầu identity mạnh và device posture.
- Điểm vào không reachable từ attacker profile đang xét.

Không kết luận "không thể truy cập" chỉ dựa trên sơ đồ network. Cần đối chiếu route, firewall, security group, DNS, proxy và kiểm thử reachability có phạm vi.

### 2. Mức độ dễ khai thác

Xem xét exploit có công khai hay không, cần xác thực hay không, có yêu cầu tương tác người dùng không, độ phức tạp, điều kiện môi trường và khả năng lặp lại.

Evidence có thể gồm:

- Advisory của nhà cung cấp và mô tả điều kiện khai thác.
- Exploit maturity và hoạt động exploitation đã quan sát.
- Kết quả kiểm tra phiên bản, cấu hình và exposure.
- Kiểm thử có kiểm soát trên bản sao hoặc môi trường staging.
- Dữ liệu threat intelligence có nguồn và thời điểm.

Một PoC tồn tại không có nghĩa mọi hệ thống đều bị khai thác dễ dàng. Cần xác minh phiên bản, cấu hình, feature flag, network reachability và prerequisite của đúng tài sản.

### 3. Khả năng chiếm hoặc sử dụng identity

Nhiều path phụ thuộc vào việc attacker lấy được credential hoặc token. Cần đánh giá:

- MFA và phishing resistance.
- Credential có nằm trong repository, log, image hoặc artifact không.
- Token lifetime, audience, scope và binding.
- OIDC trust condition và workload identity policy.
- Quyền của service account và khả năng impersonation.
- Secret rotation, revocation và detection.
- Khả năng dùng credential từ thiết bị hoặc network khác.

Không xem một secret bị lộ là path hoàn chỉnh nếu chưa xác minh secret còn hiệu lực, audience phù hợp và quyền đích. Ngược lại, credential ngắn hạn vẫn có thể tạo path nghiêm trọng nếu attacker có thể lấy token liên tục.

### 4. Quyền và trust relationship

Path dễ thành công hơn khi quyền rộng hoặc trust boundary lỏng:

- Wildcard permission hoặc quyền quản trị quá mức.
- Cross-account role trust không giới hạn principal.
- Service account có thể impersonate identity khác.
- Owner hoặc tenant context do client kiểm soát.
- Role assignment không có approval hoặc expiry.
- Network service có thể gọi control plane không cần kiểm tra bổ sung.
- Database role có quyền đọc nhiều schema không liên quan.

Đánh giá cần xét cả quyền trực tiếp và quyền có thể kế thừa qua group, role chaining, delegation, federation và policy combination.

### 5. Mức độ sẵn có của mục tiêu và dữ liệu

Attacker cần biết tài sản ở đâu, cách xác định nó và điều kiện truy cập. Asset inventory, naming convention, metadata endpoint, error response, public bucket listing hoặc API enumeration có thể làm giảm công sức khám phá. Tuy nhiên, không nên dùng tính khó đoán của ID hoặc tên tài nguyên làm control chính.

### 6. Biện pháp kiểm soát

Phân biệt:

- **Preventive controls:** chặn edge hoặc prerequisite, như MFA, patch, network segmentation, least privilege và admission policy.
- **Detective controls:** phát hiện hành vi, như audit, anomaly detection, EDR, SIEM và alert.
- **Responsive controls:** giảm thời gian hoặc hậu quả, như revoke credential, isolate host, disable key và incident runbook.

Control có thể làm giảm likelihood bằng cách chặn path, tăng khả năng phát hiện sớm hoặc làm attacker khó duy trì hoạt động. Tuy nhiên, detective control không tự động làm path không thể xảy ra. Cần đánh giá độ bao phủ, độ trễ, chất lượng alert và khả năng phản ứng thực tế.

### 7. Năng lực và mục tiêu của attacker

Xác định attacker profile rõ ràng:

- Attacker không xác thực từ Internet.
- Người dùng đã xác thực với quyền thấp.
- Nhân viên nội bộ hoặc contractor.
- Đối tác có kết nối được tin cậy.
- Attacker đã chiếm một workload hoặc service account.
- Nhóm có nguồn lực, kỹ năng và khả năng duy trì truy cập cao.

Likelihood thay đổi theo profile. Một path cần quyền VPN nội bộ có thể khó với attacker Internet nhưng khả thi với tài khoản contractor bị chiếm. Không gộp mọi attacker thành một giả định chung.

## Đánh giá likelihood cho từng bước và toàn path

Path nhiều bước cần được phân tích theo điều kiện. Nếu một bước bắt buộc có xác suất thấp, nó có thể là điểm nghẽn; nhưng không nên nhân các xác suất đơn giản khi các bước phụ thuộc nhau hoặc dùng chung nguyên nhân.

### Cách tiếp cận định tính

Một thang định tính dễ dùng:

| Mức | Diễn giải | Dấu hiệu điển hình |
|---|---|---|
| Rất thấp | Khó thực hiện trong bối cảnh hiện tại; prerequisite hiếm hoặc boundary mạnh | Không reachable từ attacker profile; cần nhiều điều kiện đặc biệt; control đã được kiểm thử hiệu quả |
| Thấp | Có thể xảy ra nhưng cần điều kiện hoặc kỹ năng đáng kể | Exposure hạn chế, exploit khó, identity mạnh hoặc có nhiều bước xác minh |
| Trung bình | Có đường thực hiện thực tế với một số prerequisite phổ biến | Endpoint reachable, một số control còn thiếu hoặc quyền tương đối rộng |
| Cao | Dễ tiếp cận và có cách thực hiện đã biết, control yếu hoặc thiếu | Public exposure, exploit đáng tin cậy, credential dễ lấy, quyền đích rộng |
| Rất cao | Đang bị khai thác hoặc path gần như trực tiếp với attacker profile | Exploitation được xác nhận trong môi trường tương tự/đích; điều kiện gần như sẵn có |

Thang này cần được điều chỉnh theo tổ chức. Mỗi mức phải có mô tả và evidence expectation để hai nhóm không gán mức khác nhau cho cùng một path.

### Đánh giá từng edge

Có thể chấm từng edge theo các chiều:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Reachability | Attacker có thể tiếp cận bước này không? |
| Prerequisite availability | Điều kiện cần có phổ biến hay hiếm? |
| Exploit maturity | Kỹ thuật khai thác đã biết, dễ lặp lại hay còn lý thuyết? |
| Required skill/resources | Cần kỹ năng, thiết bị, thời gian hoặc quyền gì? |
| Identity barrier | MFA, token binding, approval hoặc device trust có cản không? |
| Control strength | Control có chặn hoặc phát hiện edge trong thực tế không? |
| Evidence quality | Có bằng chứng runtime/test hay chỉ là giả định thiết kế? |
| Time sensitivity | Điều kiện có đang tồn tại và còn hiệu lực không? |

Sau đó xác định edge nào là prerequisite bắt buộc, edge nào có thể thay thế và edge nào là nhánh song song. Path có nhiều nhánh thay thế có thể vẫn có likelihood cao dù một edge cụ thể khó khai thác.

### Không nhân xác suất một cách máy móc

Nếu các bước độc lập và xác suất đã được ước lượng đúng, phép nhân có thể là mô hình tham khảo. Trong thực tế, các bước thường phụ thuộc:

- Một credential bị lộ có thể đồng thời mở nhiều bước tiếp theo.
- Một control như MFA có thể ảnh hưởng nhiều edge cùng lúc.
- Một exploit thành công có thể cung cấp quyền hoặc thông tin làm bước sau dễ hơn.
- Các bước có thể dùng chung một prerequisite hoặc cùng bị ảnh hưởng bởi một sự cố.
- Attacker có thể chọn một trong nhiều nhánh thay thế.

Vì vậy, không nên lấy điểm số từng bước rồi nhân để tạo ra một xác suất có vẻ chính xác. Với path phức tạp, dùng attack graph, conditional scenario hoặc đánh giá định tính có giải thích thường phù hợp hơn.

## Mô hình điểm số có thể hiệu chỉnh

Một tổ chức có thể dùng scorecard để tạo tính nhất quán. Scorecard là công cụ hỗ trợ quyết định, không phải xác suất thống kê trừ khi đã có dữ liệu và mô hình hiệu chỉnh phù hợp.

Ví dụ thang điểm mỗi chiều từ 1 đến 5:

| Yếu tố | 1 điểm | 3 điểm | 5 điểm |
|---|---|---|---|
| Reachability | Không reachable trong scope | Reachable qua boundary hạn chế | Public hoặc dễ tiếp cận |
| Exploit maturity | Chưa có phương thức khả thi | Có kỹ thuật nhưng cần điều kiện | Exploit tin cậy hoặc exploitation đã xác nhận |
| Prerequisite | Nhiều điều kiện hiếm | Một số điều kiện có thể đạt | Điều kiện phổ biến hoặc đã sẵn có |
| Identity barrier | Strong auth và binding hiệu quả | Có MFA nhưng còn điểm yếu | Credential/token dễ lấy hoặc kiểm soát yếu |
| Privilege transition | Quyền bị giới hạn và tách biệt | Có quyền mở rộng một phần | Dễ đạt quyền cao hoặc cross-boundary |
| Control effectiveness | Preventive control đã test | Control một phần hoặc coverage không đều | Thiếu control hoặc bypass dễ |

Điểm 2 và 4 có thể dùng cho trạng thái trung gian. Tổ chức cần quy định chiều nào là bắt buộc, cách xử lý dữ liệu thiếu và cách hiệu chỉnh score bằng incident/test history.

### Ví dụ cách tổng hợp

Có thể dùng quy tắc đơn giản:

- Gán mức từng yếu tố theo rubric.
- Xác định prerequisite bắt buộc và edge thay thế.
- Đặt mức path theo edge bottleneck và khả năng có nhánh khác.
- Tăng mức khi có exploitation evidence đáng tin.
- Giảm mức chỉ khi preventive control được xác minh trên đúng path.
- Ghi confidence và uncertainty riêng.

Không lấy trung bình cộng mọi điểm một cách máy móc. Một edge bắt buộc rất khó có thể giới hạn path, nhưng một nhánh bypass song song có thể làm path vẫn dễ. Một control mạnh ở ingress không có ý nghĩa nếu attacker có một initial access khác.

## Likelihood, impact và risk

Likelihood trả lời "có khả năng xảy ra đến mức nào?". Impact trả lời "nếu thành công thì hậu quả ra sao?". Risk kết hợp hai yếu tố cùng bối cảnh tổ chức.

Ví dụ:

| Path | Likelihood | Impact | Nhận định |
|---|---|---|---|
| Public API đến dữ liệu marketing đã công khai | Cao | Thấp | Cần xem xét abuse, nhưng tác động dữ liệu hạn chế |
| Tài khoản nội bộ đến production admin qua role trust | Trung bình | Rất cao | Có thể cần ưu tiên cao do impact |
| Lỗ hổng trên host cô lập, không có route đến dữ liệu quan trọng | Thấp | Trung bình | Cần xử lý theo exposure và khả năng thay đổi |
| Credential CI bị lộ, có thể phát hành image và deploy production | Cao khi credential còn hiệu lực | Rất cao | Cần xử lý khẩn cấp và điều tra supply chain |

Không nên dùng một ma trận likelihood-impact mà bỏ qua uncertainty, control dependency, asset criticality và thời gian. Một path likelihood thấp nhưng impact thảm khốc có thể cần preventive control mạnh. Một path likelihood cao nhưng impact thấp vẫn cần rate limit hoặc abuse control.

## Confidence và uncertainty

Confidence mô tả mức độ tin cậy của evidence dùng để đưa ra đánh giá. Nó không phải likelihood. Hai path cùng được đánh giá likelihood cao có thể có confidence khác nhau nếu một path được xác minh bằng test/runtime evidence còn path kia chỉ dựa trên sơ đồ và giả định.

### Thang confidence gợi ý

| Mức | Diễn giải | Evidence điển hình |
|---|---|---|
| Cao | Nhiều nguồn độc lập, mới và phù hợp với path | Runtime configuration, audit, test có kiểm soát và owner xác nhận |
| Trung bình | Có một số evidence đáng tin nhưng còn khoảng trống | Config snapshot và một phần telemetry; chưa test toàn path |
| Thấp | Chủ yếu dựa vào giả định hoặc tài liệu cũ | Diagram, scan cũ hoặc mô tả chưa được xác minh |

Ghi rõ:

- Giả định về attacker profile.
- Thời điểm và môi trường evidence được thu thập.
- Tài sản hoặc edge chưa quan sát được.
- Sampling, log gap và collector failure.
- Control chưa được test hoặc có thể bị bypass.
- Thông tin threat intelligence đã cũ hoặc chưa xác minh.
- Nhánh thay thế chưa được đánh giá.

Khi evidence thiếu, không tự động đặt likelihood thấp. Có thể đặt mức tạm thời bảo thủ hoặc ghi "unknown" cho đến khi có thêm bằng chứng. Unknown là trạng thái hợp lệ, giúp tổ chức nhìn thấy blind spot.

## Evidence dùng để hiệu chỉnh likelihood

### Exposure và reachability

- Network topology, route table, firewall/security group.
- DNS, WAF, proxy, load balancer và egress configuration.
- Internet exposure scan và asset inventory.
- Kiểm thử reachability trong phạm vi được phép.

### Vulnerability và exploitability

- Version và patch inventory.
- Vulnerability advisory, vendor bulletin và exploit maturity.
- Scan result, configuration check và test result.
- Bằng chứng về prerequisite và điều kiện khai thác.

### Identity và privilege

- IAM policy, trust relationship và role assignment.
- MFA, conditional access, token audience/scope/lifetime.
- Service account, workload identity và secret exposure.
- Audit event, access review và privilege graph.

### Control effectiveness

- Kết quả kiểm thử preventive control.
- Alert coverage, detection latency và incident history.
- EDR/identity/network telemetry.
- Firewall deny, policy evaluation và admission decision.
- Incident exercise và response runbook test.

### Threat context

- Threat intelligence có nguồn, thời điểm và mức độ tin cậy.
- Hoạt động exploitation được xác nhận trong ngành hoặc môi trường tương tự.
- Attacker objective và năng lực được giả định.
- Tần suất tiếp xúc với attacker và giá trị mục tiêu.

Evidence cần gắn với path edge cụ thể. Một báo cáo scan toàn hệ thống không tự chứng minh edge đang reachable; một alert không tự chứng minh attacker đã vượt qua control.

## Attack graph và các nhánh thay thế

Attack graph biểu diễn nhiều path có thể dẫn đến cùng một mục tiêu. Nó giúp nhận diện điểm hội tụ, node có nhiều kết nối và control có thể cắt nhiều đường cùng lúc.

~~~mermaid
flowchart TD
    INTERNET[Internet attacker] --> API[Public API]
    PHISH[Compromised employee] --> IDP[Identity provider session]
    API --> APP[Application workload]
    IDP --> VPN[Remote access]
    VPN --> ADMIN[Admin workstation]
    APP --> ROLE[Cloud workload role]
    ADMIN --> ROLE
    ROLE --> DATA[Production data]
    ROLE --> KMS[Key management]
    KMS --> DATA
    DATA --> GOAL[Data exfiltration]
~~~

Trong ví dụ, có hai initial access path: public API và tài khoản nhân viên. Cả hai có thể hội tụ tại workload role. Chỉ vá public API không loại bỏ path qua identity provider; chỉ tăng MFA không giải quyết quyền workload quá rộng. Attack graph giúp tìm control chung như giảm quyền role, giới hạn KMS access và kiểm soát egress.

### Cut set và điểm kiểm soát

Cut set là tập node/edge mà nếu được chặn hiệu quả, các path đã mô hình hóa không thể đến mục tiêu qua các tuyến đó. Một control ở điểm hội tụ có thể giảm nhiều path hơn control chỉ bảo vệ một điểm vào.

Ví dụ:

- Giới hạn quyền của workload role có thể chặn nhiều initial access path cùng hội tụ.
- Tách admin identity khỏi workload identity giảm khả năng dùng một credential để đi qua nhiều boundary.
- Egress allowlist có thể giới hạn data exfiltration dù attacker đã đọc được dữ liệu.
- Immutable backup và separation of duties giảm tác động của path phá hoại dữ liệu.

Không nên giả định một cut set là tuyệt đối. Attacker có thể tìm node hoặc edge thay thế; cần rà soát path mới sau khi thay đổi kiến trúc và kiểm thử control.

## Ví dụ: từ credential CI đến production data

Một pipeline CI có quyền phát hành container image và dùng workload identity để triển khai production. Nếu credential hoặc workflow bị chiếm, attacker có thể sửa artifact, triển khai mã độc và dùng quyền của workload để truy cập dữ liệu.

### Path giả định

1. Attacker lấy được quyền ghi vào repository hoặc workflow.
2. Attacker sửa pipeline hoặc build input.
3. CI chạy workflow bằng identity có quyền phát hành.
4. Artifact độc hại được ký hoặc đẩy vào registry.
5. Deployment pipeline chấp nhận artifact và triển khai.
6. Workload dùng service identity có quyền đọc dữ liệu.
7. Attacker điều khiển workload và lấy dữ liệu.

### Đánh giá từng bước

| Bước | Điều kiện cần | Evidence cần có | Control ảnh hưởng likelihood |
|---|---|---|---|
| Repository compromise | Quyền ghi hoặc token bị chiếm | Branch protection, audit, identity event | MFA phishing-resistant, protected branch, review |
| Workflow tampering | Có thể sửa workflow hoặc build input | Workflow history, code review, policy | CODEOWNERS, signed commit, protected environment |
| CI identity abuse | Workflow nhận được quyền phát hành | OIDC trust policy, token claims, IAM audit | Subject/audience restriction, short-lived token |
| Artifact substitution | Có thể phát hành artifact không được duyệt | Digest, signature, provenance, registry audit | Attestation verification, immutable digest |
| Unauthorized deployment | Deployment chấp nhận artifact không hợp lệ | Admission event, deployment manifest | Admission policy, approval, environment separation |
| Workload data access | Runtime identity có quyền đọc dữ liệu | IAM policy, DB audit, runtime identity | Least privilege, resource scope, segmentation |
| Exfiltration | Workload có thể gửi dữ liệu ra ngoài | Egress logs, proxy, DLP, storage audit | Egress allowlist, alert, response control |

### Đánh giá tổng thể

Giả sử repository được bảo vệ tốt nhưng CI identity có trust condition rộng, registry cho phép tag mutable và deployment chỉ kiểm tra tag. Path vẫn có thể ở mức trung bình hoặc cao tùy attacker profile, vì một điểm yếu ở CI có thể vượt qua nhiều bước.

Nếu workflow identity được giới hạn vào protected branch, artifact cần provenance và signature hợp lệ, deployment dùng digest bất biến và workload chỉ có quyền đọc một tập dữ liệu nhỏ, likelihood của path giảm đáng kể. Tuy nhiên, cần kiểm tra các đường khác như runner compromise, dependency substitution, secret trong build log và quyền quản trị registry.

## Ví dụ: path từ public API đến dữ liệu tenant khác

Một API public có chức năng export báo cáo. Attacker đã xác thực bằng tài khoản tenant A và gửi tenant ID của tenant B. Nếu backend dùng tenant ID từ request thay vì xác minh membership, attacker có thể đọc dữ liệu tenant B.

Các yếu tố likelihood:

- Endpoint public và dễ tiếp cận.
- Attacker chỉ cần tài khoản thường, không cần quyền admin.
- API nhận tenant ID từ client.
- Query không có tenant-scoped authorization.
- Response trả dữ liệu đầy đủ.
- Không có alert cho cross-tenant access.

Path có ít prerequisite và dễ lặp lại, nên likelihood có thể cao. Một control hiệu quả cần enforce tenant context server-side và row-level authorization trong backend. WAF hoặc rate limit có thể hỗ trợ giảm abuse nhưng không sửa lỗi authorization gốc.

Evidence cần thu thập gồm API contract, code path, tenant membership source, query plan, authorization decision, access log, test với hai tenant giả lập và audit event. Không thử truy cập dữ liệu tenant thật ngoài scope.

## Phân biệt likelihood trước và sau kiểm soát

Đánh giá inherent likelihood mô tả path trước khi tính đến các control đang có hoặc theo giả định baseline. Residual likelihood mô tả khả năng còn lại sau khi xét control đã triển khai và hiệu quả được xác minh.

Không phải tổ chức nào cũng cần hai score riêng, nhưng nếu sử dụng thì phải định nghĩa rõ:

- **Inherent likelihood:** điều kiện path nếu không tính control đang xét.
- **Residual likelihood:** điều kiện path sau control thực tế.
- **Target likelihood:** mức tổ chức muốn đạt sau remediation.

Chỉ giảm residual likelihood khi có evidence cho thấy control hoạt động trên đúng edge. Một policy được cấu hình nhưng không enforce ở runtime không phải control hiệu quả. Một alert tồn tại nhưng không có owner hoặc không được xử lý trong thời gian phù hợp cũng không đủ để giảm likelihood đáng kể.

## Khi nào cần cập nhật likelihood?

Likelihood thay đổi theo thời gian. Đánh giá cũ có thể mất giá trị khi:

- Tài sản được public hoặc chuyển sang network zone khác.
- Có exploit mới hoặc exploitation được xác nhận.
- Credential, token hoặc key bị lộ.
- IAM trust, role hoặc permission thay đổi.
- Thêm vendor, partner, integration hoặc service account.
- Control bị tắt, bypass, lỗi hoặc hết coverage.
- Deployment, image, schema hoặc feature flag thay đổi.
- Attacker profile và threat intelligence thay đổi.
- Có incident, near miss hoặc kết quả red team/pentest mới.
- Một path thay thế được phát hiện.

Đặt review cadence theo criticality và volatility. Path đến production control plane, identity provider, payment, key management hoặc dữ liệu nhạy cảm cần được xem xét thường xuyên hơn. Sự kiện thay đổi có thể kích hoạt đánh giá ngay, không chờ đến kỳ review.

## Thiết kế Attack path likelihood inventory

Mỗi path cần một record có thể truy nguyên:

| Trường | Nội dung |
|---|---|
| Path ID | Định danh ổn định |
| Path name | Tên mô tả mục tiêu và hướng đi |
| Objective | Dữ liệu/hệ thống/hành động attacker muốn đạt |
| Attacker profile | Initial access và năng lực giả định |
| Start node | Điểm vào ban đầu |
| Target node | Tài sản/mục tiêu cuối |
| Nodes and edges | Chuỗi bước, prerequisite và action |
| Required access | Network, identity, role và token |
| Evidence | Config, audit, scan, test và threat intel |
| Existing controls | Preventive, detective và response |
| Likelihood | Mức đánh giá và rationale |
| Confidence | Cao, trung bình, thấp hoặc unknown |
| Impact | Hậu quả nếu path thành công |
| Residual risk | Mức rủi ro sau control |
| Alternatives | Nhánh thay thế hoặc bypass |
| Owner | Team quản lý path/node |
| Mitigation | Control cần triển khai |
| Review trigger | Thay đổi cần đánh giá lại |
| Last verified | Thời điểm evidence được xác minh |

Không chỉ lưu một score. Rationale, evidence, assumptions và owner mới giúp người khác có thể kiểm tra hoặc cập nhật đánh giá.

## Quy trình khám phá và đánh giá Attack path likelihood

### 1. Chọn mục tiêu và attacker profile

Xác định tài sản quan trọng, mục tiêu attacker và điểm xuất phát. Mô tả rõ attacker là bên ngoài, người dùng đã xác thực, insider, partner hay attacker đã chiếm một workload.

### 2. Dựng attack graph

Liệt kê node, edge, prerequisite, identity, trust boundary và nhánh thay thế. Chỉ giữ path có điều kiện kỹ thuật và nghiệp vụ có thể giải thích.

### 3. Xác minh reachability và prerequisite

Đối chiếu network route, endpoint, IAM, token, resource policy, vulnerability và runtime state. Ghi rõ điều kiện đã xác minh và điều kiện còn giả định.

### 4. Đánh giá từng edge

Xem xét exposure, exploit maturity, required skill, identity barrier, privilege transition, control effectiveness và thời gian hiệu lực. Không suy rộng một điểm yếu sang mọi node.

### 5. Ước lượng likelihood toàn path

Xác định prerequisite bắt buộc, dependency, nhánh thay thế và điểm nghẽn. Dùng rubric định tính hoặc scorecard đã hiệu chỉnh; không nhân điểm một cách máy móc.

### 6. Ghi confidence và uncertainty

Đánh giá chất lượng evidence, sampling, thời điểm, coverage, giả định và khoảng trống. Nếu chưa đủ dữ liệu, ghi unknown hoặc đánh giá tạm thời có giải thích.

### 7. Đánh giá impact và chọn control

Đánh giá hậu quả ở target, xác định cut point và chọn preventive/detective/response control. Ưu tiên control cắt nhiều path hoặc giảm quyền ở điểm hội tụ.

### 8. Kiểm thử, ghi nhận và cập nhật

Dùng test có phạm vi để xác minh edge/control, cập nhật inventory, residual likelihood, owner và review trigger. Đánh giá lại khi topology, identity, exploit hoặc threat context thay đổi.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh path đã bị chặn hoặc likelihood đã giảm theo rationale:

- Initial access được kiểm tra từ attacker profile đúng scope.
- Reachability và trust boundary được xác minh từ cấu hình và runtime.
- Prerequisite khai thác được kiểm tra trên phiên bản/môi trường liên quan.
- Identity, token, role và permission được kiểm tra theo principal thực tế.
- Control được test trên đúng edge thay vì chỉ xem cấu hình.
- Nhánh thay thế và bypass được rà soát.
- Detection có event, alert, owner và response time phù hợp.
- Credential revoke, isolation hoặc response action được diễn tập khi cần.
- Evidence có thời điểm, nguồn, version và confidence.
- Residual likelihood được giải thích sau khi kiểm tra control.
- Impact và risk được đánh giá riêng.
- Path inventory có owner, mitigation và review trigger.

Thực hiện trong môi trường thử nghiệm hoặc theo phạm vi kiểm thử được phê duyệt. Không khai thác production, lấy credential thật, di chuyển ngang hoặc truy cập dữ liệu khách hàng để xác minh likelihood nếu chưa có authorization cụ thể.

## Những nhầm lẫn thường gặp

- **Severity cao đồng nghĩa likelihood cao.** Severity mô tả mức nghiêm trọng; likelihood còn phụ thuộc exposure, prerequisite, attacker và control.
- **Có PoC nghĩa là path chắc chắn thành công.** Cần xác minh phiên bản, cấu hình, reachability và prerequisite.
- **Không có incident nghĩa là likelihood thấp.** Có thể thiếu telemetry hoặc chưa phát hiện.
- **Một edge khó nghĩa là toàn path khó.** Có thể có nhánh thay thế hoặc prerequisite đã có sẵn.
- **Điểm trung bình của các edge là likelihood của path.** Dependency và bottleneck có thể khiến phép trung bình sai lệch.
- **Detective control ngăn path xảy ra.** Detection có thể giảm thời gian attacker hoạt động nhưng không nhất thiết chặn bước đầu.
- **MFA làm mọi identity path an toàn.** Token theft, workload identity, session hijack và privilege delegation vẫn cần xem xét.
- **Network connection chứng minh có quyền truy cập dữ liệu.** Reachability và authorization là hai điều kiện khác nhau.
- **Score là xác suất thống kê.** Scorecard thường là rubric tương đối, không phải probability đã hiệu chỉnh.
- **Likelihood thấp thì không cần xử lý.** Impact cao hoặc uncertainty lớn vẫn có thể yêu cầu control.
- **Đánh giá một lần dùng mãi.** Attack path thay đổi khi tài sản, identity, exploit và control thay đổi.
- **Một control chặn path trên sơ đồ là đủ.** Cần kiểm thử control và tìm bypass/alternate path.

## Tự kiểm tra

1. Attack path likelihood khác vulnerability severity và impact như thế nào?
2. Một attack path cần những node, edge và prerequisite nào?
3. Vì sao attacker profile làm thay đổi likelihood?
4. Những yếu tố nào ảnh hưởng reachability, exploitability và identity barrier?
5. Vì sao không nên nhân xác suất từng edge một cách máy móc?
6. Phân biệt likelihood và confidence.
7. Attack graph và cut set giúp chọn control như thế nào?
8. Inherent likelihood và residual likelihood khác nhau ra sao?
9. Evidence nào giúp xác minh một path từ CI credential đến production data?
10. Những sự kiện nào cần kích hoạt đánh giá lại likelihood?

## Kết luận

Attack path likelihood ước lượng khả năng attacker đi qua một chuỗi điều kiện để đạt mục tiêu trong bối cảnh cụ thể. Đánh giá đáng tin cần mô tả attacker profile, node, edge, prerequisite, reachability, identity, exploit maturity, control và nhánh thay thế. Dùng evidence mới, ghi confidence và uncertainty, phân biệt likelihood với impact, rồi chọn control ở điểm có thể cắt nhiều path. Khi attack graph và inventory được cập nhật theo thay đổi của tài sản, identity, exploit và telemetry, tổ chức có thể ưu tiên xử lý dựa trên đường tấn công thực tế thay vì chỉ nhìn từng finding riêng lẻ.
