# Ma trận rủi ro cho hệ thống OAuth 2.0 sử dụng opaque access token

Trong chương **Threat model** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Ma trận rủi ro** hướng dẫn cách nhận diện, chấm điểm, ưu tiên và kiểm chứng các rủi ro bảo mật khi xây dựng hệ thống sử dụng **opaque access token trong OAuth 2.0**. Trọng tâm không chỉ là liệt kê tấn công mà còn là trả lời: **Rủi ro nào phải xử lý trước? Kiểm soát nào thực sự làm giảm rủi ro? Phần rủi ro còn lại do ai chấp nhận, dựa trên bằng chứng gì?**

Trong kiến trúc này, Authorization Server (AS) phát hành và quản lý trạng thái token; OAuth client trình bày token tại Resource Server (RS); RS thường dùng **RFC 7662 Token Introspection** để kiểm tra hiệu lực, rồi xác minh **issuer, audience, scope, thời hạn, thu hồi và quyền trên tài nguyên**. Token opaque không tiết lộ claims bằng cách tự giải mã nhưng, nếu dùng theo kiểu Bearer, **bản sao chuỗi token còn hiệu lực vẫn là credential**.

Một ma trận rủi ro hữu ích phải bao phủ **lộ token, lạm dụng quyền, sai logic xác minh, độ trễ trạng thái, hạ tầng phụ thuộc, dữ liệu log, xác thực client, sender binding và sự cố vận hành**. Nó cũng phải tính đến hệ quả khi một biện pháp bảo vệ làm giảm bảo mật hoặc khả dụng ở nơi khác, chẳng hạn cache introspection quá lâu hoặc rate limiting chặn mọi RS hợp lệ.

**Kết quả học tập:**

1. Xác định tài sản, đối tượng đe dọa, giả định và ranh giới tin cậy của luồng OAuth sử dụng opaque token.
2. Biến các mối đe dọa thành **risk scenario** cụ thể: tác nhân → điều kiện → sự kiện → tài sản bị ảnh hưởng → hậu quả.
3. Dùng **STRIDE** làm công cụ gợi ý mối đe dọa, không nhầm STRIDE với công thức chấm điểm rủi ro.
4. Định nghĩa thang **Likelihood (L)**, **Impact (I)**, ngưỡng chấp nhận và cách ưu tiên.
5. Lập bảng **inherent risk** (trước kiểm soát) và **residual risk** (sau kiểm soát) có owner, bằng chứng, hạn xử lý.
6. Phân tích tối thiểu các mối đe dọa đặc thù: lộ bearer token, sai audience/scope, introspection fail-open, revoked cache, sender binding bị bỏ qua.
7. Liên kết mỗi rủi ro với **mitigation, detection, test, monitoring và incident response**.
8. Hiểu giới hạn của phép nhân điểm định tính và biết khi nào cần đánh giá sâu hơn về thiệt hại nghiêm trọng.

---

## 1. Ma trận rủi ro là gì — và không phải là gì?

**Risk matrix** là công cụ xếp loại mức ưu tiên của các **kịch bản gây hậu quả** dựa trên hai trục thường dùng:

- **Khả năng xảy ra** (*Likelihood*): một kịch bản có thể xảy ra trong bối cảnh hệ thống hiện tại đến mức nào?
- **Mức tác động** (*Impact*): nếu kịch bản xảy ra, hậu quả đối với tính bảo mật, toàn vẹn, khả dụng, pháp lý và nghiệp vụ nghiêm trọng tới đâu?

Với thang 1–5, một cách tính đơn giản là:

\[
R = L \times I
\]

Ví dụ: rủi ro lộ opaque access token qua log có **L = 4**, **I = 5** thì điểm minh họa là **20/25**, được xếp vào nhóm *Rất cao* theo ngưỡng sẽ định nghĩa ở phần sau.

**Đây là mô hình ưu tiên định tính, không phải xác suất thống kê.** Điểm 20 không có nghĩa xác suất bị tấn công là 80%, và rủi ro 10 không nhất thiết “bằng một nửa” rủi ro 20 theo nghĩa kinh tế. Thang 1–5 là **ordinal scale** được tổ chức quy ước; phép nhân giúp nhóm thảo luận nhất quán hơn chứ không tạo độ chính xác giả.

### Ba đầu ra phải có

| Đầu ra | Câu hỏi cần trả lời |
| --- | --- |
| **Risk register** | Có những kịch bản nào, chủ sở hữu nào, phạm vi nào, bằng chứng nào? |
| **Risk matrix** | Kịch bản nào ở mức Thấp / Trung bình / Cao / Rất cao? |
| **Treatment plan** | Ai sẽ làm gì, đến khi nào, đo hiệu quả bằng cách nào, ai chấp nhận phần còn lại? |

Nếu chỉ tô màu nhiều ô đỏ mà **không có owner, kiểm soát và điều kiện xác minh**, ma trận hầu như không giúp nhóm kỹ thuật giảm rủi ro.

## 2. Xác định phạm vi hệ thống trước khi chấm điểm

Hãy dùng một hệ thống ví dụ xuyên suốt:

- **Authorization Server (AS)**: `https://auth.example.test`.
- **OAuth client**: `inventory-worker-prod` và một Web App được cấp quyền người dùng.
- **Resource Servers**: Orders API, Billing API, Reports API.
- **Access token**: opaque, thường sử dụng theo Bearer; có token mTLS/DPoP-bound cho workload nhạy cảm.
- **Introspection**: RS gọi AS qua TLS với credential đã đăng ký.
- **Token/grant store**: lưu thời hạn, trạng thái revoked, issuer, client, subject, scope, audience.
- **Gateway, cache, logs, APM, SIEM**: những lớp hỗ trợ nhưng có trust boundary và quyền truy cập khác nhau.

### 2.1. Sơ đồ dữ liệu và ranh giới tin cậy

```mermaid
flowchart LR
    CLIENT["OAuth Client / Workload"] -->|"1. Token request"| AS["Authorization Server"]
    AS -->|"2. Opaque token"| CLIENT
    CLIENT -->|"3. Access token"| GW["API Gateway / TLS Edge"]
    GW -->|"4. Trusted request context"| RS["Resource Server"]
    RS -->|"5. Introspection"| AS
    AS -->|"6. Token/grant state"| STORE[("Token / Grant Store")]
    AS -->|"7. active, scope, aud, exp, cnf"| RS
    RS -->|"8. Authorized operation"| DATA[("Business Data")]
    GW -. "Telemetry" .-> LOG[("Logs / Traces / SIEM")]
    RS -. "Telemetry" .-> LOG
    AS -. "Telemetry" .-> LOG
```

Mỗi mũi tên là một điểm phải hỏi:

1. **Ai có thể gửi dữ liệu qua ranh giới này?**
2. **Bên nhận xác minh điều gì trước khi tin?**
3. **Nếu dữ liệu bị giả mạo hoặc mất, tác động là gì?**
4. **Nếu thành phần chậm/không sẵn sàng, hệ thống trả lời như thế nào?**
5. **Có bản sao credential nào bị đẩy sang log, queue hoặc bên thứ ba không?**

### 2.2. Những gì nằm ngoài phạm vi

Ví dụ bài học chủ yếu phân tích **token security** và đường xác minh OAuth. Hệ thống thật vẫn cần threat model riêng cho SQL injection, supply chain, host compromise, secret management, phishing và nghiệp vụ thanh toán. Nếu chúng làm thay đổi khả năng token bị lộ hoặc quyền bị lạm dụng, phải đưa chúng trở lại ma trận dưới dạng **đường tấn công liên quan**.

Không suy luận rằng “Opaque token bảo vệ mọi vấn đề xác thực”. Opaque token giải quyết cách biểu diễn/thẩm tra token; **nó không tự định nghĩa toàn bộ phân quyền, bảo vệ dữ liệu hay quy trình phát hiện xâm nhập**.

## 3. Tài sản cần bảo vệ

Một risk scenario phải nêu được **tài sản nào đang có nguy cơ mất**.

| ID | Tài sản | Vì sao nhạy cảm? | Chủ sở hữu điển hình |
| --- | --- | --- | --- |
| A01 | Opaque access token còn active | Là credential để truy cập RS theo quyền đã cấp | Đội AS/OAuth client |
| A02 | Refresh token và token family | Có thể dùng để xin access token mới; thời hạn riêng | AS + client platform |
| A03 | OAuth client secret/private key | Có thể giả danh confidential client để xin hoặc quản lý token | Client platform / IAM |
| A04 | TLS private key / DPoP private key | Bằng chứng sở hữu khóa cho sender-constrained token | Workload / Device owner |
| A05 | Introspection credential của RS | Có thể gọi API tra trạng thái/metadata token | IAM / RS owner |
| A06 | Token và grant state store | Nguồn quyết định active, expiry, revocation, client, subject | AS / Data platform |
| A07 | HMAC lookup key, encryption key, KMS | Bảo vệ định danh tra cứu và dữ liệu lưu trữ | Security / Key management |
| A08 | Scope, audience, issuer, subject, `cnf` | Claims/metadata dùng để kiểm tra quyền và binding | AS / RS |
| A09 | Dữ liệu Orders/Billing/Reports | Tài sản nghiệp vụ mà token có thể cho phép truy cập | Business data owner |
| A10 | Tính sẵn sàng của introspection | RS phụ thuộc vào AS khi cache miss | SRE / IAM |
| A11 | Logs/traces/APM/SIEM | Có thể chứa PII/credential nếu thiết kế sai | Observability / Security |
| A12 | Kết quả audit và bằng chứng sự cố | Cần đủ tin cậy để điều tra, tuân thủ và phản ứng | Security Operations |

**Tính bảo mật, toàn vẹn và khả dụng đều là tài sản.** Một endpoint introspection bị DoS có thể không làm lộ token nhưng vẫn khiến nhiều API quan trọng ngừng phục vụ.

## 4. Đối tượng đe dọa, năng lực và giả định

Không thể chấm Likelihood có nghĩa nếu không biết attacker có thể làm gì.

### 4.1. Nhóm tác nhân ví dụ

| Tác nhân | Khả năng thực tế cần mô hình hóa |
| --- | --- |
| Người dùng Internet chưa xác thực | Gửi request, thử token tùy ý, tạo tải, sửa headers/query |
| OAuth client bị chiếm | Trình bày token thật, xin token mới trong quyền client |
| Kẻ có bản sao bearer token | Replay credential trong scope/audience còn hiệu lực |
| Kẻ có token nhưng **không** có khóa DPoP/mTLS | Thử hạ cấp hoặc bỏ qua binding tại gateway/RS |
| Đối tượng có quyền đọc log | Trích token, metadata hoặc secret bị log sai |
| Nội bộ có quyền quá rộng | Đọc state store, thay policy hoặc giả mạo audit nếu kiểm soát thiếu |
| Dịch vụ nội bộ bị compromise | Mạo danh RS introspection caller hoặc lợi dụng trust nội bộ |
| Nguồn lỗi phi chủ đích | Deploy sai cấu hình, retry storm, replica lag, cache stale |
| Bên thứ ba telemetry/backup | Có bản sao dữ liệu nếu export không giới hạn |

### 4.2. Giả định kiểm thử được

Những giả định nên ghi rõ:

- **AS đã được cấu hình tin cậy**, không chọn introspection URL từ dữ liệu user gửi.
- Tất cả kênh mang token sử dụng TLS và xác minh peer đúng.
- Access token được sinh có entropy cao từ CSPRNG, không thể dự đoán có tính thực tế.
- RS có contract xác minh `active` và metadata; không suy grants từ chuỗi opaque.
- AS có trạng thái revocation có thẩm quyền và read path đạt consistency đã công bố.
- Service identity truyền qua gateway/service mesh **được xác thực**, không dựa trên một header công khai.
- Token trong ví dụ có vòng đời hữu hạn; refresh token có chính sách riêng.

Mỗi giả định phải có người chịu trách nhiệm chứng minh bằng **config, test hoặc kiểm tra vận hành**. Một giả định sai có thể làm nhiều điểm Likelihood cùng tăng.

## 5. STRIDE giúp tìm mối đe dọa như thế nào?

**STRIDE** là một kỹ thuật gợi ý nhóm mối đe dọa, không phải công thức tính điểm rủi ro.

| Nhóm | Câu hỏi đối với opaque token | Kịch bản ví dụ |
| --- | --- | --- |
| **S — Spoofing** | Ai có thể giả danh client/RS/issuer hoặc token holder? | Credential RS bị lộ, gọi introspection trái phép |
| **T — Tampering** | Trạng thái nào bị sửa hoặc ghi đè? | Revoked token bị hồi sinh sau rollback store |
| **R — Repudiation** | Ai có thể phủ nhận thao tác mà audit không đủ tin cậy? | Log thiếu request ID và actor, không xác minh revoke được |
| **I — Information Disclosure** | Credential/metadata có thể lộ qua đâu? | Access token trong Authorization header được ghi vào log |
| **D — Denial of Service** | Có thể làm hệ thống ngừng xác minh token không? | Token spraying gây cache miss, AS quá tải |
| **E — Elevation of Privilege** | Có thể vượt quyền mà token không cấp không? | RS bỏ qua audience, scope hoặc object-level policy |

**Một kịch bản có thể thuộc nhiều nhóm STRIDE.** Ví dụ tấn công bằng bearer token lấy từ log thuộc *Information Disclosure* ở bước lộ và *Spoofing/Elevation* ở bước dùng token. Risk register nên mô tả **chuỗi hậu quả** thay vì nhân đôi rủi ro không cần thiết.

## 6. Viết kịch bản rủi ro đúng cấu trúc

Kịch bản tốt có cấu trúc:

```text
[Threat actor / nguồn lỗi]
  lợi dụng [điểm yếu + trust boundary]
  để thực hiện [sự kiện cụ thể]
  ảnh hưởng [tài sản + điều kiện]
  dẫn tới [tác động được mô tả rõ].
```

Ví dụ yếu:

> Token có thể bị hack.

Ví dụ đủ cụ thể:

> Người có quyền đọc log không được phép gọi Reports API phát hiện logger đang ghi nguyên `Authorization: Bearer ...`. Họ sao chép một opaque access token còn active và dùng nó tới Reports API trong thời hạn còn lại, gây nguy cơ đọc báo cáo ngoài thẩm quyền.

Ví dụ thứ hai xác định được:

- **Actor:** người đọc log trái với nhu cầu API.
- **Vulnerability:** raw bearer token trong log.
- **Boundary:** từ RS protected request sang centralized log.
- **Asset:** access token và dữ liệu Reports.
- **Precondition:** token còn active, là bearer và đủ quyền.
- **Hậu quả:** truy cập trái phép, có thể xâm phạm dữ liệu.
- **Mitigation:** log allowlist, revoke, audience/scope hẹp, sender constraint khi cần.
- **Evidence:** test marker không lọt log, RBAC log, đo revocation propagation.

### 6.1. Phân biệt vulnerability, threat event và risk

| Thuật ngữ | Ví dụ |
| --- | --- |
| **Vulnerability** | Logger serialize toàn bộ request headers |
| **Threat event** | Token còn active được xuất sang log store |
| **Risk scenario** | Người đọc log lấy token và sử dụng để truy cập API |
| **Impact** | Rò rỉ dữ liệu, thiệt hại nghiệp vụ và chi phí điều tra |
| **Control** | Không log raw credential; phát hiện secret leak; revoke |
| **Residual risk** | Token vẫn có thể lộ qua client compromise hoặc support artifact ngoài vùng kiểm soát |

Không nên coi **một dòng log có secret** đã tự tương đương **toàn bộ dữ liệu bị đánh cắp**. Likelihood và Impact phải mô tả hậu quả trong bối cảnh; tuy vậy, credential exposure vẫn cần phản ứng sự cố theo chính sách.

## 7. Thang Likelihood 1–5 cho hệ thống OAuth

Đây là một **rubric minh họa để nhóm cùng dùng**; hãy điều chỉnh theo tài sản, ngành và thời gian đánh giá. Không tự diễn dịch thành xác suất tuyệt đối.

| Điểm L | Nhãn | Tiêu chí tham khảo |
| ---: | --- | --- |
| **1** | Rất hiếm | Cần nhiều điều kiện khó đồng thời; kiểm soát đã kiểm thử, có bằng chứng ổn định |
| **2** | Ít khả năng | Có đường tấn công nhưng cần vị trí/đặc quyền/tiền điều kiện tương đối khó |
| **3** | Có thể xảy ra | Điểm yếu phù hợp kiến trúc; một số kiểm soát chưa chứng minh đầy đủ |
| **4** | Khả năng cao | Exposure rõ, nhiều client/thành phần, có lịch sử lỗi/biến cố hoặc kiểm soát yếu |
| **5** | Rất thường gặp | Điều kiện tấn công dễ lặp lại và đang diễn ra/đã quan sát có tính hệ thống |

### 7.1. Bằng chứng dùng để chấm L

- Dịch vụ có public ingress hay chỉ ở mạng cách ly?
- Actor cần raw token, client secret hoặc quyền admin database?
- Token có entropy đủ cao hay có dấu hiệu dự đoán?
- Cơ chế xác minh đang được **test end-to-end** hay chỉ kiểm tra unit?
- Log có từng ghi credential? Gần đây secret scanner phát hiện gì?
- Cache revocation lag đo được bao nhiêu?
- AS/RS có nhiều replica với consistency chưa được chứng minh?
- Gateway có bypass path tới RS hoặc header spoofing không?
- Kịch bản từng có incident/near miss trong hệ thống này chưa?

**Không xếp L=1 chỉ vì “chúng ta dùng OAuth” hoặc vì “opaque token khó đọc”.** Một rủi ro cấu hình RS sai có thể khá khả thi dù token được sinh bằng CSPRNG rất mạnh.

## 8. Thang Impact 1–5 và các chiều thiệt hại

Cần đánh giá tác động theo **kịch bản tấn công thành công**, không chấm điểm dựa trên việc có hay không một exception trong log.

| Điểm I | Nhãn | Hậu quả minh họa |
| ---: | --- | --- |
| **1** | Không đáng kể | Lỗi cô lập trong môi trường kiểm thử, không có dữ liệu hoặc gián đoạn đáng kể |
| **2** | Nhỏ | Một chức năng không quan trọng bị chậm, ít người dùng, dễ khôi phục |
| **3** | Đáng kể | Lộ metadata giới hạn hoặc gián đoạn một dịch vụ có ảnh hưởng khách hàng |
| **4** | Nghiêm trọng | Truy cập dữ liệu nhạy cảm, gián đoạn nhiều hệ thống hoặc chi phí khắc phục lớn |
| **5** | Rất nghiêm trọng | Vượt quyền diện rộng, lộ dữ liệu trọng yếu, thao tác tài chính trái phép hoặc hệ thống xác thực bị chiếm ở quy mô lớn |

### 8.1. Đừng chỉ xem xét dữ liệu đọc được

Dùng các trục:

- **Confidentiality:** dữ liệu user, tenant, token, private key.
- **Integrity:** sửa/xóa đơn hàng, thanh toán, policy, grant hoặc revocation state.
- **Availability:** AS introspection mất khả năng phục vụ khiến API phụ thuộc không xác minh được.
- **Privacy/compliance:** PII bị xuất sang logs/vendor hoặc retention sai.
- **Operational/reputation:** incident response, thu hồi hàng loạt token, mất niềm tin, SLA.

Tổ chức có thể dùng **Impact cao nhất trong các trục** hoặc một công thức do risk policy riêng định nghĩa, nhưng phải nhất quán.

### 8.2. Lưu ý trường hợp tác động thảm họa nhưng khó xảy ra

Ví dụ **L=1, I=5 => điểm 5 (Trung bình)** theo phép nhân. Tuy nhiên, nếu hậu quả là truy cập toàn bộ dữ liệu thanh toán hoặc khóa ký/secret quan trọng bị compromise, nhóm cần có **quy tắc escalation** riêng: rủi ro Impact 5 vẫn phải được security owner xem xét dù điểm R chưa nằm vùng đỏ.

**Không dùng score để tự động bỏ qua tail risk có tác động quá lớn.**

## 9. Xác định ngưỡng phân loại rủi ro

Chọn trước ngưỡng để tránh điều chỉnh theo kết quả mong muốn. Ví dụ:

| Điểm `L × I` | Nhóm | Hành động tối thiểu minh họa |
| ---: | --- | --- |
| **1–4** | Thấp | Owner theo dõi, giữ bằng chứng, xem lại theo chu kỳ |
| **5–9** | Trung bình | Lập backlog giảm thiểu, có owner/hạn xử lý theo policy |
| **10–16** | Cao | Ưu tiên remediation; yêu cầu security review trước phát hành |
| **17–25** | Rất cao | Đề xuất chặn phát hành/đường rủi ro; xử lý khẩn hoặc chấp nhận ngoại lệ qua cấp có thẩm quyền |

Ngưỡng trên **không phải chuẩn RFC OAuth, ISO hay NIST bắt buộc**. Đây là **mô hình đào tạo** để xây quy trình ra quyết định. Tổ chức cần tự ban hành risk appetite, deadline, authority và điều kiện ngoại lệ.

### 9.1. Ma trận 5×5

Cột là **Likelihood**, hàng là **Impact**; mỗi ô ghi `điểm / nhóm`.

| Impact ↓ / Likelihood → | **1** Rất hiếm | **2** Ít khả năng | **3** Có thể | **4** Cao | **5** Rất thường |
| --- | --- | --- | --- | --- | --- |
| **5 — Rất nghiêm trọng** | 5 / Trung bình | 10 / Cao | 15 / Cao | 20 / Rất cao | 25 / Rất cao |
| **4 — Nghiêm trọng** | 4 / Thấp | 8 / Trung bình | 12 / Cao | 16 / Cao | 20 / Rất cao |
| **3 — Đáng kể** | 3 / Thấp | 6 / Trung bình | 9 / Trung bình | 12 / Cao | 15 / Cao |
| **2 — Nhỏ** | 2 / Thấp | 4 / Thấp | 6 / Trung bình | 8 / Trung bình | 10 / Cao |
| **1 — Không đáng kể** | 1 / Thấp | 2 / Thấp | 3 / Thấp | 4 / Thấp | 5 / Trung bình |

### 9.2. Công thức không phải bằng chứng

Đừng cố làm ma trận “có vẻ an toàn” bằng cách:

- Hạ điểm Likelihood mà **không có test, thay đổi kiến trúc hoặc bằng chứng triển khai**.
- Hạ Impact chỉ vì phát hiện tấn công nhanh hơn, dù dữ liệu có thể bị lộ ngay.
- Xếp mọi outage về Thấp chỉ vì không trực tiếp làm lộ token.
- Chấm các nhóm theo tiêu chuẩn khác nhau mà không ghi lại lý do.
- Dùng điểm thấp làm lý do chấp nhận lỗ hổng có Impact 5 chưa được review.

## 10. Inherent risk và residual risk

**Inherent risk**: mức rủi ro trước khi tính hiệu quả của các biện pháp giảm thiểu đã đề xuất hoặc trong trạng thái baseline được mô tả.

**Residual risk**: rủi ro còn lại **sau khi các biện pháp cụ thể đã được triển khai và kiểm chứng**.

Giữa chúng là **treatment plan**:

```mermaid
flowchart LR
    S["Risk scenario có actor và hậu quả"] --> IN["Chấm L/I ban đầu"]
    IN --> CT["Chọn kiểm soát + owner + deadline"]
    CT --> EV["Triển khai, test, vận hành, evidence"]
    EV --> RE["Chấm lại L/I còn lại"]
    RE --> DEC{"Trong risk appetite?"}
    DEC -->|Có| MON["Theo dõi + review định kỳ"]
    DEC -->|Không| ACT["Giảm thêm / tránh / chuyển giao / quyết định ngoại lệ"]
    ACT --> CT
```

**Không chấm residual dựa trên biện pháp mới chỉ nằm trong backlog.** Nếu mTLS binding hoặc fail-closed chưa được bật ngoài production, Likelihood không được giảm chỉ vì có ticket “sẽ làm”.

### 10.1. Ví dụ hai trạng thái

**Risk R07 — RS fail-open khi AS introspection timeout:**

- Baseline: middleware `catch` trả `next()`, request được vào handler.
- Inherent: `L=4, I=5, R=20` (**Rất cao**).
- Mitigation: thay lỗi không xác minh bằng `503`, timeout/circuit breaker có giới hạn, cache chỉ dùng khi còn hạn, test AS outage.
- Evidence: CI test, staging chaos, production config review và theo dõi `verification_unavailable`.
- Residual giả định sau chứng minh: `L=1, I=5, R=5` (**Trung bình**, vẫn cần review Impact 5).

Nếu chỉ sửa một instance trong khi một gateway route khác vẫn fail-open, **chưa được** chấm rủi ro toàn hệ thống xuống L=1.

## 11. Ma trận rủi ro tham chiếu — nhóm credential và metadata

Bảng dưới đây là **risk register minh họa**, dùng rubric tại phần 7–9. Đây **không phải số đo của bất kỳ tổ chức nào**. Các điểm **sau kiểm soát** chỉ có giá trị khi kiểm soát được triển khai và có bằng chứng đạt yêu cầu.

Viết tắt: **L/I/R** là Likelihood / Impact / Risk score. Mỗi kịch bản có một ID ổn định để liên kết với issue, test và dashboard.

| ID | Risk scenario | Trước kiểm soát | Kiểm soát chủ yếu | Sau kiểm soát giả định |
| --- | --- | --- | --- | --- |
| **R01** | Bearer access token bị log nguyên Authorization, người đọc log dùng lại | 4/5/**20 Rất cao** | Logging allowlist, redaction, RBAC log, incident revoke | 2/5/**10 Cao** |
| **R02** | Access token ở URL/query bị lưu trong proxy log hoặc browser history | 3/4/**12 Cao** | Chỉ nhận Authorization header, sanitize URL, test ingress | 1/4/**4 Thấp** |
| **R03** | Access token dự đoán được do RNG/entropy yếu | 2/5/**10 Cao** | CSPRNG, code review, regression, thu hồi token lỗi | 1/5/**5 Trung bình** |
| **R04** | Refresh token bị lộ, attacker xin access token mới | 4/5/**20 Rất cao** | Client storage, rotation/reuse detection, sender constraint tùy profile, revoke | 2/5/**10 Cao** |
| **R05** | Client secret/private key lộ trong CI/APM/support bundle | 4/5/**20 Rất cao** | Secret manager, redaction, rotation, least privilege, access audit | 2/5/**10 Cao** |
| **R06** | RS introspection credential bị lộ, metadata token bị truy vấn trái phép | 3/4/**12 Cao** | RS caller auth mạnh, authorization introspection, rate limit và data minimization | 1/4/**4 Thấp** |
| **R07** | AS trả introspection metadata quá mức chứa PII cho caller không đủ quyền | 4/4/**16 Cao** | Per-caller metadata policy, minimization, contract tests | 2/3/**6 Trung bình** |
| **R08** | Token state/backup lưu raw bearer token và bị đọc bởi bên không cần quyền | 3/5/**15 Cao** | HMAC lookup ID, encryption, RBAC, backup access control | 1/5/**5 Trung bình** |

### Diễn giải R01: vì sao residual vẫn Cao?

Đã redaction tốt vẫn có thể còn đường rò qua crash dump, HAR, browser extension hoặc dịch vụ bên thứ ba. Nếu token bị lộ thật, **Impact vẫn có thể 5**, nên giảm Likelihood chứ không tự giảm hậu quả. Có thể cần thêm sender-constrained token, TTL ngắn, audience hẹp và phân quyền object để giảm tiếp rủi ro.

### Diễn giải R03: entropy yếu không sửa bằng cache

Nếu AS từng phát hành token dễ đoán, việc thêm rate limit chỉ làm giảm số lần thử. **Cần dừng cấp token yếu, thu hồi hoặc chờ hết hạn theo kế hoạch, rồi phát hành lại bằng nguồn ngẫu nhiên đủ mạnh**. Không coi chuỗi “trông ngẫu nhiên” là chứng minh entropy.

## 12. Ma trận rủi ro tham chiếu — nhóm xác minh và phân quyền

| ID | Risk scenario | Trước kiểm soát | Kiểm soát chủ yếu | Sau kiểm soát giả định |
| --- | --- | --- | --- | --- |
| **R09** | RS coi HTTP 200 introspection là token hợp lệ, bỏ qua `active:false` | 3/5/**15 Cao** | Schema validation, bắt buộc `active===true`, negative tests | 1/5/**5 Trung bình** |
| **R10** | RS fail-open khi AS timeout/5xx hoặc cache hết hạn | 4/5/**20 Rất cao** | Fail closed, bounded cache, circuit breaker, chaos test | 1/5/**5 Trung bình** |
| **R11** | RS bỏ qua audience, dùng token Billing tại Orders | 3/5/**15 Cao** | Audience/resource checks cho từng RS, issuer binding | 1/5/**5 Trung bình** |
| **R12** | RS kiểm scope bằng chuỗi con, cho `write` không được cấp | 3/5/**15 Cao** | Scope parsing chính xác theo token list, route policy tests | 1/5/**5 Trung bình** |
| **R13** | BOLA/IDOR: token có scope read nhưng đọc object khác tenant | 4/5/**20 Rất cao** | Object/tenant authorization tại handler/query, contract tests | 2/4/**8 Trung bình** |
| **R14** | Client giả metadata `sub/client_id/issuer` qua header, RS xây principal sai | 3/5/**15 Cao** | Chỉ xây principal từ kết quả AS tin cậy, gateway sanitize | 1/5/**5 Trung bình** |
| **R15** | RS nhận introspection endpoint do attacker cung cấp và gửi token ra ngoài | 3/5/**15 Cao** | Trusted issuer config, TLS peer validation, SSRF controls | 1/5/**5 Trung bình** |
| **R16** | Token active nhưng RS không kiểm expiry/`nbf` đúng đơn vị hoặc contract | 3/5/**15 Cao** | Test boundary, Unix seconds vs ms, cache TTL theo `exp` | 1/5/**5 Trung bình** |

### Phân biệt R11, R12 và R13

- **Audience**: token được cấp cho **Resource Server nào**?
- **Scope**: token được cấp quyền **loại thao tác nào**?
- **Object/tenant authorization**: principal có quyền trên **bản ghi nghiệp vụ cụ thể này** không?

Một token có `aud=orders-api`, `scope=orders:read` vẫn không cho User A đọc đơn hàng của User B. **Không gộp ba phép kiểm thành một ô “authorization OK”** mà không có test riêng.

### R15 không chỉ là SSRF thông thường

Nếu RS lấy introspection URL từ token, `iss` chưa tin cậy hoặc một header client gửi, attacker có thể khiến RS **gửi raw opaque token và credential caller** tới endpoint của attacker. Đây vừa là SSRF vừa là **credential exfiltration**. Phải kiểm trust endpoint từ cấu hình có thẩm quyền, không thử “introspect mọi issuer” để tìm nơi chấp nhận token.

## 13. Ma trận rủi ro tham chiếu — nhóm trạng thái, cache và rotation

| ID | Risk scenario | Trước kiểm soát | Kiểm soát chủ yếu | Sau kiểm soát giả định |
| --- | --- | --- | --- | --- |
| **R17** | RS giữ `active:true` trong cache quá `exp` hoặc quá policy | 3/5/**15 Cao** | TTL ≤ hạn còn lại; không dùng stale expired cache | 1/5/**5 Trung bình** |
| **R18** | Token đã revoke vẫn được RS chấp nhận tới khi cache active hết hạn | 4/4/**16 Cao** | TTL ngắn, invalidation, đo end-to-end revoke lag | 2/4/**8 Trung bình** |
| **R19** | AS replica trả `active:true` cho token đã revoke ở primary | 3/5/**15 Cao** | Read consistency, version/tombstone, propagation monitoring | 2/5/**10 Cao** |
| **R20** | Token mới cấp bị trả `active:false` do read-after-write lag | 3/3/**9 Trung bình** | Issuance commit barrier, read-your-writes, limited negative cache | 1/3/**3 Thấp** |
| **R21** | Rollback token store dùng snapshot cũ làm hồi sinh token revoked | 3/5/**15 Cao** | Fencing writer, CDC barrier, state version, failback rules | 1/5/**5 Trung bình** |
| **R22** | Rotate HMAC lookup key nhưng retire khóa cũ khi token còn hạn | 3/3/**9 Trung bình** | Dual-read keyring, xét cả refresh lifetime, rollback tests | 1/3/**3 Thấp** |
| **R23** | Thu hồi refresh token nhưng AS/RS vẫn cho access token cùng grant hoạt động trái policy | 3/4/**12 Cao** | Cascade contract, RFC 7009 test, cache invalidation | 2/4/**8 Trung bình** |
| **R24** | Cleanup token record bị dùng làm “điều kiện hết hạn”; row tồn tại nên token expired vẫn active | 3/5/**15 Cao** | Đánh giá `expires_at` tại mỗi read, test trước cleanup | 1/5/**5 Trung bình** |

### R18 và R19 cần đánh giá tách biệt

Độ trễ thu hồi có thể có nhiều lớp:

```text
AS commit revoke
   -> AS replica / AS internal cache
   -> RS introspection cache
   -> API request enforcement
```

Giảm RS cache TTL từ 30 giây xuống 5 giây không chắc làm giảm rủi ro nếu **AS replica vẫn stale 2 phút**. Cần kiểm tra nguồn trạng thái đã hội tụ, không suy đoán từ một cấu hình cache.

### R22: rủi ro availability khác với privilege escalation

Nếu retire HMAC lookup key cũ quá sớm, token còn hạn có thể trở thành **false inactive** — chủ yếu ảnh hưởng **availability**. Không nên tự chấm như chắc chắn lộ dữ liệu. Ngược lại, **fallback vào state store cũ** để cố cứu availability có thể tạo R21 làm token revoked active trở lại, tác động **integrity/confidentiality** rất cao.

## 14. Ma trận rủi ro tham chiếu — nhóm sender binding và chống replay

| ID | Risk scenario | Trước kiểm soát | Kiểm soát chủ yếu | Sau kiểm soát giả định |
| --- | --- | --- | --- | --- |
| **R25** | Gateway tin `X-Client-Cert` do client tự khai, bỏ qua mTLS peer verification | 3/5/**15 Cao** | TLS terminator trusted, sanitize headers, chặn direct backend | 1/5/**5 Trung bình** |
| **R26** | RS cho token DPoP/mTLS-bound đi qua như Bearer khi thiếu `cnf` hoặc proof | 3/5/**15 Cao** | Strict sender-bound route policy, contract + downgrade tests | 1/5/**5 Trung bình** |
| **R27** | DPoP proof được replay vì thiếu/không atomic `jti` cache trên nhiều RS | 3/5/**15 Cao** | `jti` replay checks, atomic store, nonce/window, concurrency test | 1/5/**5 Trung bình** |
| **R28** | DPoP proof đúng chữ ký nhưng sai `ath`/`htm`/`htu` được chấp nhận | 3/5/**15 Cao** | Verify signature + claims + access-token hash + trusted URI | 1/5/**5 Trung bình** |
| **R29** | Sender private key bị lộ cùng access token; attacker đáp ứng binding | 2/5/**10 Cao** | Protected key storage, rapid revoke/rotation, scope/aud controls | 1/5/**5 Trung bình** |
| **R30** | API có side effect bị thực thi lại dù DPoP proof mỗi lần đều hợp lệ | 3/4/**12 Cao** | Idempotency key/transaction semantics, business replay tests | 1/4/**4 Thấp** |

### Điểm đặc biệt của R26

Nếu endpoint bắt buộc token có binding mà mã triển khai viết:

```typescript
// SAI: cnf thiếu thì cho qua như bearer.
if (introspection.cnf) {
  verifySenderBinding();
}
return businessHandler();
```

thì toàn bộ lợi ích chống token replay bằng proof-of-possession có thể bị vô hiệu. Đúng hơn:

```text
if endpoint.requires_sender_bound_token:
    require introspection active=true
    require correct binding metadata
    require verified proof/certificate for THIS request
    otherwise DENY
```

### R27 không thể sửa chỉ bằng rate limiting

Một kẻ dùng lại cùng DPoP proof **hai lần** vẫn có thể nằm dưới quota 100 request/phút. Muốn phát hiện replay phải kiểm tra **`jti` chưa được dùng trong miền thời gian phù hợp**, với khả năng atomicity nhiều instance. Rate limit giảm tải, **không thay thế proof replay detection**.

## 15. Ma trận rủi ro tham chiếu — nhóm khả dụng và vận hành

| ID | Risk scenario | Trước kiểm soát | Kiểm soát chủ yếu | Sau kiểm soát giả định |
| --- | --- | --- | --- | --- |
| **R31** | Token spraying làm mỗi request thành introspection cache miss, AS cạn công suất | 5/4/**20 Rất cao** | Pre-auth budget, per-RS fair share, concurrency cap, cache/single-flight | 3/3/**9 Trung bình** |
| **R32** | Retry storm khi AS chậm khiến Billing/Orders/Reports mất khả năng xác minh | 4/4/**16 Cao** | Bounded retry/backoff, circuit breaker, capacity isolation | 2/3/**6 Trung bình** |
| **R33** | Negative cache theo từng token rác tăng vô hạn, RS/Redis hết RAM | 4/4/**16 Cao** | Size bound, short TTL/eviction, pre-auth throttling | 2/3/**6 Trung bình** |
| **R34** | Telemetry vendor nhận token/PII ngoài vùng dữ liệu được phép | 3/4/**12 Cao** | Source allowlist, collector redaction, vendor DPA/RBAC/retention | 2/3/**6 Trung bình** |
| **R35** | Revocation endpoint cho caller A vô hiệu token client B | 3/4/**12 Cao** | Client authentication **và** revocation authorization | 1/4/**4 Thấp** |
| **R36** | Audit thiếu actor/checkpoint/decision, không chứng minh thời điểm revoke | 3/3/**9 Trung bình** | Structured audit, protected event pipeline, correlation ID | 1/3/**3 Thấp** |

Các bảng từ R01 tới R36 mô tả **36 kịch bản tiêu biểu**, không phải checklist toàn vẹn của mọi OAuth deployment. Độ ưu tiên và điểm số phải được **chấm lại trên hệ thống thực tế** sau khi biết exposure, grant, tài sản nghiệp vụ, profile sender-constrained, mức độ chấp nhận outage và bằng chứng kiểm soát.

## 16. Chọn kiểm soát theo loại: ngăn ngừa, phát hiện, ứng phó

Không nên coi mọi control có tác dụng giống nhau.

| Loại | Ví dụ trong opaque token | Tác dụng chính |
| --- | --- | --- |
| **Preventive** | Scope/audience validation, fail-closed introspection, gateway TLS auth | Giảm khả năng kịch bản thành công |
| **Detective** | Secret scanning logs, metrics `invalid_token`, DPoP replay alerts | Phát hiện dấu hiệu hoặc sự cố |
| **Corrective** | Revoke access/refresh token, rotate client credential, invalidate cache | Chặn/giảm tác động sau sự cố |
| **Compensating** | TTL ngắn, route isolation, token audience hẹp trong thời gian remediation | Giới hạn blast radius khi control chính chưa hoàn chỉnh |
| **Resilience** | HA AS, timeout, circuit breaker, fair-share quotas | Giảm tác động availability, nhưng không mở quyền |
| **Governance** | Risk owner, review, expiry ngoại lệ, audit trail | Bảo đảm kiểm soát được duy trì và ra quyết định có trách nhiệm |

### 16.1. Defense in depth cho lộ Bearer token

```mermaid
flowchart TD
    A["Bearer token bị lộ"] --> B{"Token còn active?"}
    B -->|Không| STOP["RS từ chối"]
    B -->|Có| C{"Đúng issuer/audience?"}
    C -->|Không| STOP
    C -->|Có| D{"Scope đủ?"}
    D -->|Không| STOP
    D -->|Có| E{"Sender proof nếu profile yêu cầu?"}
    E -->|Không| STOP
    E -->|Có| F{"Quyền object/tenant?"}
    F -->|Không| STOP
    F -->|Có| G["Có thể xảy ra truy cập trong quyền token"]
```

Những phép kiểm **không xóa việc token bị lộ**; chúng giới hạn đường lạm dụng. Nếu token thuần Bearer, nhánh sender proof **không có yêu cầu bổ sung** và attacker giữ token có thể đi tiếp nếu những điều kiện khác đúng.

### 16.2. Phân biệt control “đã cài” và “đã hiệu quả”

Một gateway có cấu hình `strip Authorization from logs` nhưng APM phía sau vẫn ghi `req.headers` thì **kiểm soát R01 chưa hoàn chỉnh**.

Một RS có TTL cache 10 giây nhưng introspection AS đọc replica stale 90 giây thì **kiểm soát revocation lag chưa đạt**.

Một hệ thống có DPoP `jti` cache trong từng pod nhưng không đồng bộ giữa pod thì **replay protection nhiều replica chưa chứng minh được**.

## 17. Cách gán owner, deadline và lựa chọn xử lý

Ma trận chỉ có giá trị khi mỗi risk scenario có **người chịu trách nhiệm** và quyết định xử lý.

### 17.1. Những vai trò cần phân biệt

- **Risk owner:** chịu trách nhiệm về hậu quả và quyết định trạng thái rủi ro.
- **Control owner:** đội triển khai một hoặc nhiều biện pháp (IAM, RS, Gateway, SRE, Security).
- **Business/data owner:** đánh giá tác động dữ liệu và nghiệp vụ.
- **Security reviewer:** kiểm chứng threat assumptions, test và ngoại lệ.
- **Incident commander/SOC:** xử lý khi sự cố đã xảy ra.

Một risk owner có thể phối hợp nhiều control owners. Không đẩy rủi ro “giữa các đội” mà không ai sở hữu.

### 17.2. Bốn hướng xử lý

| Hướng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Mitigate** | Bổ sung kiểm soát để hạ Likelihood/Impact | Thêm introspection fail-closed và test |
| **Avoid** | Bỏ chức năng/đường tấn công tạo rủi ro | Ngừng cho access token đi qua query URL |
| **Transfer/share** | Chuyển một phần tổn thất/trách nhiệm hợp đồng | Dịch vụ quản lý có SLA hoặc bảo hiểm phù hợp |
| **Accept** | Cấp có thẩm quyền chấp nhận phần còn lại có hạn | Tạm chấp nhận revocation lag đã đo được cho route thấp rủi ro |

**Transfer không làm mối đe dọa biến mất**, và hợp đồng với nhà cung cấp không thay thế kiểm tra kỹ thuật. **Accept** không phải “bỏ quên”: cần thời hạn, người duyệt, bằng chứng và điều kiện xem xét lại.

### 17.3. Quy tắc escalation minh họa

- **Rất cao:** mặc định không phát hành thay đổi rủi ro mới; risk owner và security leadership quyết định.
- **Cao:** phải có mitigation và review/ngoại lệ được ghi nhận trước rollout.
- **Trung bình:** quản lý qua backlog có hạn, theo dõi hiệu quả.
- **Thấp:** chấp nhận có trách nhiệm và xem lại định kỳ.
- **Impact 5:** cần review ngay cả khi tổng điểm nằm nhóm Trung bình.

Các SLA “trong 24 giờ” hoặc “trong một sprint” không phải OAuth tiêu chuẩn. Nếu tổ chức đặt deadline, phải xét severity của rủi ro **cùng khả năng xử lý thực tế**.

## 18. Mẫu Risk Register có thể sử dụng trong dự án

Một bản ghi đầy đủ có thể là:

```yaml
risk_id: R10
title: "Introspection fail-open khi AS unavailable"
system: "Orders Resource Server"
asset_ids: ["A01", "A09", "A10"]
threat_actor: "Internet attacker hoặc lỗi hạ tầng"
trust_boundary: "Resource Server -> Authorization Server"
scenario: >-
  RS không nhận được trạng thái token từ AS và middleware
  vẫn cho request vào business handler.
preconditions:
  - "Đường xử lý exception trả next()/allow khi timeout"
  - "Không có introspection cache còn hạn"
impact_description: >-
  Request không được xác minh có thể được xử lý,
  dẫn tới truy cập trái phép hoặc sửa dữ liệu.
inherent:
  likelihood: 4
  impact: 5
  score: 20
  band: "Rất cao"
treatment:
  strategy: "mitigate"
  controls:
    - "Không cấp quyền khi verification unavailable"
    - "Cache chỉ dùng trong TTL/exp được phép"
    - "Timeout + circuit breaker + bounded retry"
    - "Fault-injection tests với AS outage"
  control_owner: "Orders API team"
  due_date: "YYYY-MM-DD"
evidence:
  - "CI test ID THREAT-R10-FAIL-CLOSED"
  - "Staging chaos experiment run ID"
residual_target:
  likelihood: 1
  impact: 5
  score: 5
  band: "Trung bình"
status: "verification_pending"
risk_owner: "Orders service owner"
security_reviewer: "Security Engineering"
last_reviewed: "YYYY-MM-DD"
review_trigger:
  - "AS failover/routing thay đổi"
  - "Introspection cache policy thay đổi"
  - "Lỗi fail-open/incident mới"
```

**Đây là nội dung ví dụ trong Markdown**, không phải schema bắt buộc và không phải tệp YAML bài học. Giá trị ngày/owner/evidence phải được thay bằng bằng chứng thật khi dùng.

### 18.1. Vì sao có `residual_target` thay vì `residual_actual`?

Nếu các test chưa hoàn tất, chỉ có thể ghi **mục tiêu residual**. Sau khi triển khai và xác minh mới có thể đặt `residual_actual` cùng evidence.

Một trường như `status: verification_pending` giúp ngăn dashboard tự coi residual target là rủi ro đã được giảm trong production.

## 19. Quy trình lập ma trận từ một sơ đồ kiến trúc

### Bước A — Chốt context và tài sản

Xác định issuer, token types, flow OAuth, RS audiences, AS/RS endpoints, trust zones, data classes, logging sinks, phụ thuộc storage và tài khoản vận hành.

### Bước B — Vẽ luồng và trust boundaries

Không vẽ chỉ các server; phải vẽ **dữ liệu mang credential**:

- `Authorization: Bearer ...` từ client tới RS.
- `token=...` trong introspection form body từ RS tới AS.
- Client authentication secret/mTLS/private-key assertion của RS tại AS.
- `active, aud, scope, exp, cnf` từ AS về RS.
- Token/grant state và revoke event qua store/replica/cache.
- Logs, traces, APM, backups và support artifacts.

### Bước C — Dùng STRIDE và các checklist OAuth để sinh scenario

Mỗi boundary ít nhất một câu hỏi về **giả mạo, sửa đổi, tiết lộ, từ chối dịch vụ hoặc tăng quyền**.

### Bước D — Gán L/I với lý do và mức tin cậy

Ghi lại:

- Evidence ủng hộ Likelihood.
- Điều kiện làm Impact tăng hoặc giảm.
- Phần chưa biết: “Chưa kiểm tra CDN WAF log có ghi Authorization không”.
- Owner chịu trách nhiệm tìm bằng chứng.

Đừng chấm L thấp khi chỉ thiếu thông tin. Nếu không đủ bằng chứng, đặt **confidence thấp** và nhiệm vụ xác minh; có thể ưu tiên dựa trên Impact trước.

### Bước E — Gán control, test và signal

Ví dụ: R26 “RS hạ cấp DPoP token” → route profile strict + E2E request `Bearer` thay DPoP + monitoring `missing_binding`.

### Bước F — Chấm residual sau khi chứng minh control

Tính lại Likelihood/Impact, ghi evidence và ngày đánh giá. Nếu residual vẫn ngoài appetite, bổ sung control hoặc trình ngoại lệ.

### Bước G — Theo dõi thay đổi hệ thống

Threat model không được “đóng băng” khi triển khai thêm RS, đổi issuer, chuyển gateway, thay TTL hoặc mở telemetry export mới.

## 20. Ma trận kiểm soát đối chiếu trực tiếp với bài kiểm thử

Mỗi risk ID nên có **ít nhất một test tự động hoặc validation procedure** và một nguồn monitoring phù hợp.

| Risk ID | Kiểm soát cần chứng minh | Test có thể thực hiện | Monitoring |
| --- | --- | --- | --- |
| R01 | Không log credential | Gửi synthetic token marker qua RS/proxy/APM rồi tìm bản sao | Secret leak detection, export audit |
| R03 | Token không đoán được | Code review RNG + kiểm tra entropy contract và sampling an toàn | Token issuance anomaly |
| R06 | Introspection caller bị kiểm soát | Caller không có quyền không nhận metadata token | Invalid caller/403 counters |
| R09 | Bắt buộc `active===true` | HTTP 200 + `{"active":false}` phải từ chối | Invalid-token/active-false rate |
| R10 | Không có fail-open | Fault inject AS timeout, cache expired; assert business handler không chạy | Verification unavailable, 503 |
| R11 | Audience đúng | Token có `aud=billing-api` gửi vào Orders | Wrong-audience reason |
| R12 | Scope chính xác | `orders:reader` không được dùng như `orders:read` | Insufficient-scope |
| R13 | Object/tenant policy | User/client tenant A yêu cầu object tenant B | Authorization denied |
| R15 | Introspection endpoint tin cậy | Gửi user-controlled URL/`iss` và chứng minh RS không gọi | Unexpected egress, SSRF alert |
| R17 | TTL cache không vượt `exp` | Token còn 3s, cache max 30s; assert TTL ≤ 3s | Cache TTL/expiry violations |
| R18 | Revoke lag trong giới hạn | Revoke token thử nghiệm, đo tới request cuối được nhận | Revocation enforcement lag |
| R19 | AS replica state nhất quán | Revoke ở primary, introspect mọi vùng | Replica stale responses |
| R21 | Rollback không hồi sinh | Tạo revoke sau snapshot, failback thử và assert inactive | State-version mismatch |
| R25 | Gateway không tin cert header giả | Client cert B + `X-Client-Cert=A` | TLS binding mismatch |
| R26 | Không hạ cấp DPoP/mTLS | `active:true` nhưng thiếu `cnf`/proof phải từ chối | Missing-binding |
| R27 | DPoP proof replay bị chặn | Cùng `jti` đồng thời ở hai replicas | Replay rejected / store error |
| R28 | `ath/htu/htm` chính xác | Proof ký đúng nhưng token/URL/method khác | Proof-claim mismatch |
| R31 | AS được bảo vệ khi cache miss | Load test token rác với quota/concurrency | Introspection p99, 429, inflight |
| R35 | Không revoke token client khác | Auth client A gửi token B tới revocation | Authorization denied/anomaly |

**Test sai nguyên nhân không chứng minh control.** Nếu muốn kiểm tra sai audience, phải giữ token active, scope và binding đúng; nếu test bị từ chối do token expired thì chưa chứng minh audience validation.

## 21. Cách xác minh rủi ro R10: introspection fail-open

Đây là một rủi ro nghiêm trọng vì có thể làm mọi kiểm soát OAuth phía RS mất ý nghĩa.

### 21.1. HTTP exchange hợp lệ

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

RS chỉ tiếp tục khi response đã được xác thực qua AS đáng tin, `active` đúng boolean, policy metadata hợp lệ và cache chưa hết hạn.

### 21.2. Ma trận lỗi introspection

| Tình huống | Kết luận token state | Hành vi RS |
| --- | --- | --- |
| `active:true`, đủ quyền, cache/response mới | Verified active | Tiếp tục kiểm tra object/tenant |
| `active:false` | Verified inactive | Từ chối, thường 401 |
| HTTP 200 nhưng thiếu `active` | Invalid protocol evidence | Không cấp quyền |
| `active:"true"` là chuỗi | Invalid protocol evidence | Không cấp quyền |
| AS timeout, cache hết hạn | Unknown/unavailable | Không cấp quyền; có thể 503 |
| AS HTTP 429 | Throttled, không có kết luận token | Không cấp quyền; hạn chế retry |
| AS HTTP 5xx | Unavailable | Không cấp quyền |
| Cache active có `exp` đã qua | Evidence expired | Không cấp quyền |
| AS trả token active sai issuer/aud | Sai ngữ cảnh | Không cấp quyền |
| DPoP proof sai dù token active | Binding failed | Không cấp quyền |

**Không được coi HTTP 200 của introspection là token active**, và không được giả lập `active:true` khi kết nối AS lỗi.

### 21.3. Test bằng pseudocode

```typescript
type IntrospectionResult =
  | { kind: "active"; audience: string[]; scope: string[]; exp?: number }
  | { kind: "inactive" }
  | { kind: "unavailable"; reason: "timeout" | "http_5xx" | "throttled" }
  | { kind: "invalid_response" };

function canProceedToAuthorization(result: IntrospectionResult): boolean {
  // Đây mới là điều kiện cần, chưa phải quyền gọi API hoàn chỉnh.
  return result.kind === "active";
}
```

Đối với `kind==="active"`, RS vẫn phải kiểm tra issuer context, audience, scope, expiry, sender binding và quyền object/tenant. **Pseudocode này không phải một middleware production.**

### 21.4. Bằng chứng để hạ residual

- Unit tests cho `active:false`, `active` thiếu hoặc sai kiểu.
- Integration test AS timeout/HTTP 429/5xx.
- Test cache expired và expired token.
- Test gateway route không được bỏ authentication middleware.
- Staging chaos test đúng đường production.
- Production dashboard phân biệt `invalid_token` và `verification_unavailable`.

## 22. Cách xác minh rủi ro R18–R19: thu hồi và trạng thái cũ

Giả sử opaque token `T` được cấp tại 10:00, hết hạn 10:15. RS cache `active:true` trong 20 giây; AS có replica dùng cho introspection.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant P as Token primary
    participant R as State replica

    C->>RS: Request token T
    RS->>AS: Introspection T
    AS->>R: Read token state
    R-->>AS: active=true
    AS-->>RS: active=true
    Note over RS: Cache active theo TTL
    C->>AS: Revoke T theo quyền
    AS->>P: Commit revoked=true
    P-->>AS: Commit OK
    AS-->>C: 200 OK
    Note over P,R: Replica cần hội tụ
    C->>RS: Request lại với T
    Note over RS: Có thể còn cache active
    RS->>AS: Introspect khi cache hết hạn
    AS->>R: Read token state
    R-->>AS: Revocation có thể chưa tới
    AS-->>RS: Rủi ro trả stale active
```

### 22.1. Đo đúng đại lượng

**Revocation enforcement lag** nên được định nghĩa là khoảng thời gian giữa:

1. **Thời điểm có thẩm quyền** AS đã commit revocation; và
2. **Thời điểm tất cả các đường request được kiểm thử không còn chấp nhận token**.

Chỉ đo “`POST /revoke` trả 200 mất 40 ms” **không chứng minh** RS ngừng chấp nhận token trong 40 ms.

### 22.2. Kịch bản test bắt buộc

- Revoke ở primary, introspect qua mọi AS region.
- Cache active trước revoke, kiểm tra thời điểm hết TTL.
- Cache TTL không vượt `exp` nếu AS cung cấp.
- Invalidation event mất hoặc đảo thứ tự.
- Failover về replica cũ không được hồi sinh token revoked.
- AS outage sau revoke: RS không dùng cache đã hết hạn.
- Grant bị thu hồi: các access token liên quan bị xử lý theo contract.
- Revoke refresh token: cascade policy theo RFC 7009 được kiểm tra thực tế.

### 22.3. Khi residual vẫn Cao

Nếu đo được AS replica có thể stale lâu hơn ngưỡng yêu cầu cho Billing API, **không hạ L dựa trên TTL RS cache**. Hướng xử lý có thể là read primary/quorum, invalidation có bảo đảm, đánh dấu grant epoch hoặc route nhạy cảm không dùng stale state; mọi lựa chọn cần đo latency và tính sẵn sàng.

## 23. Cách xác minh R25–R28: sender constraint và replay

Nếu token chỉ là **Bearer thuần**, một bản sao token thường đủ để thử trình bày tại RS. Với yêu cầu giảm tác động khi token bị lộ, hệ thống có thể dùng **sender-constrained access tokens**.

### 23.1. mTLS certificate-bound token — RFC 8705

AS có thể trả:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_OF_DER_CLIENT_CERT"
  }
}
```

RS phải kiểm tra `x5t#S256` khớp **X.509 leaf certificate DER** của client đã được xác minh qua mTLS. Không tin `X-Client-Cert` do client public tự gửi.

Test:

1. Token bound cert A, request cert A → có thể qua binding.
2. Token bound cert A, request cert B → từ chối.
3. Token bound cert A, không có cert → từ chối.
4. Cert header giả A nhưng TLS peer B → từ chối.
5. AS chỉ dùng mTLS để xác thực client nhưng token **không** có binding metadata → route bắt buộc binding phải từ chối.

**mTLS client authentication ở AS không tự bảo đảm token được certificate-bound ở RS.**

### 23.2. DPoP-bound token — RFC 9449

AS có thể trả `cnf.jkt`, là **JWK thumbprint theo RFC 7638**. RS kiểm:

- Chữ ký DPoP proof bằng public JWK.
- `cnf.jkt` khớp thumbprint của key.
- `htm`, `htu` đúng HTTP method/URI.
- `iat` trong cửa sổ thời gian được chấp nhận.
- `jti` chưa được dùng lại trong miền replay prevention.
- `ath` khớp access token đang trình bày tại resource endpoint.
- Nonce nếu yêu cầu.

Một test dễ bỏ sót: **cùng DPoP proof được gửi đồng thời tới hai RS replicas**. Nếu mỗi instance giữ `jti` cache riêng không đồng bộ, cả hai có thể chấp nhận proof. Cần atomicity hoặc hợp đồng replay detection tương đương.

### 23.3. Không giả định sender constraint loại bỏ mọi rủi ro

Nếu attacker lấy được **cả access token và private key**, sender constraint không còn chặn attacker chỉ bằng cơ chế đó. Các lớp expiry, revocation, audience, scope và quyền object vẫn phải được thực thi.

## 24. Rủi ro Availability: giới hạn tải xác minh mà không mở quyền

Opaque token giúp AS giữ quyền quyết định theo trạng thái nhưng tạo phụ thuộc vào introspection khi cache miss.

### 24.1. Một yêu cầu ngoài có thể gây nhiều công việc bên trong

```text
HTTP request (token ngẫu nhiên)
  -> Gateway parse request
  -> RS introspection cache miss
  -> AS client auth / authorization
  -> Token store lookup
  -> Grant/policy lookup
  -> Introspection response
```

Nếu attacker thay token mỗi request, cache hit thấp và AS có thể bị DoS dù không đoán trúng một token nào.

### 24.2. Các lớp control

| Lớp | Cơ chế | Giới hạn |
| --- | --- | --- |
| Gateway | Pre-auth rate limit, header size bound, WAF signals | IP-based limit có thể false positive |
| RS | Validation budget, concurrency cap, single-flight | Single-flight không giúp token ngẫu nhiên khác nhau |
| AS | Caller authentication, quota theo RS caller, fair-share | Quota quá thấp có thể cản client hợp lệ |
| Token store | Indexed/HMAC lookup, DB pool bounds, HA | Replica stale có thể ảnh hưởng correctness |
| Client | Bounded retry, exponential backoff/jitter | Không được retry vô hạn |
| Cache | Introspection TTL phù hợp, negative cache có giới hạn | Dữ liệu stale làm revoke trễ |

**Nếu AS bị throttled hoặc timeout, RS không được “tạm cho qua để giữ SLO”.** Fail closed có thể gây outage nghiệp vụ, nhưng là lựa chọn bảo mật phải được đánh giá rõ. Mọi degraded mode cần giữ điều kiện xác minh đầy đủ từ cache còn hạn và policy.

## 25. Rủi ro log, PII và quyền xem telemetry

Một bản sao token có thể đi qua nhiều nơi hơn đường API:

```text
Application logs
  -> agent / collector
  -> SIEM / APM / searchable index
  -> dashboard / support export
  -> archive / backups / vendor
```

### 25.1. Kiểm soát tối thiểu

- **Allowlist structured logging tại nguồn**, không serialize `req.headers`, `req.body` hay HTTP error object.
- Không ghi `Authorization`, `access_token`, `refresh_token`, `client_secret`, raw introspection `token` hoặc private key.
- Dùng route template thay vì URL/query có thể chứa credential.
- Cấu hình redaction tại gateway và collector làm **lưới an toàn thứ hai**.
- RBAC log, kiểm soát export/retention, bảo vệ backup và third-party APM.
- Dùng synthetic token marker test để phát hiện dữ liệu lọt qua pipeline.
- Nếu lộ token, **revoke/rotate credential và xử lý bản sao log** theo hai luồng độc lập.

### 25.2. Audit an toàn

```json
{
  "event": "oauth.validation_denied",
  "request_id": "req-214",
  "service": "orders-api",
  "route": "GET /v1/orders/{id}",
  "reason": "wrong_audience",
  "status_code": 401
}
```

Không dùng raw token hoặc HMAC token fingerprint làm metric label có cardinality cao. Nếu phải tương quan theo token vì mục đích điều tra, dùng audit ID có quyền hạn rõ hoặc HMAC fingerprint với khóa riêng và retention phù hợp.

## 26. Risk matrix khác vulnerability scan như thế nào?

Một vulnerability scanner có thể phát hiện:

- Dependency chứa lỗ hổng đã công bố.
- Container image thiếu cập nhật.
- HTTP headers hoặc TLS cấu hình sai.
- Secret xuất hiện trong repository.

Nhưng một số rủi ro OAuth quan trọng là **lỗi logic**, ví dụ:

- RS đọc `active:false` thành hợp lệ vì HTTP introspection trả 200.
- RS bỏ qua audience.
- Resource handler chỉ kiểm scope nhưng bỏ object/tenant policy.
- Gateway tin header certificate giả.
- AS revoke nhưng replica vẫn trả active và RS cache kéo dài.
- RS fail-open khi introspection timeout.

Những lỗi này cần **threat modeling, contract tests và integration/chaos tests**, không thể trông đợi vulnerability scanner phát hiện đầy đủ.

**Threat model không thay thế pentest; pentest không thay thế quản lý rủi ro liên tục.** Chúng bổ sung nhau và cung cấp các loại bằng chứng khác nhau.

## 27. Mẫu tính điểm minh họa bằng TypeScript

Nếu tổ chức muốn tự động phân loại các giá trị được risk reviewer nhập vào, có thể dùng hàm thuần sau:

```typescript
type Score = 1 | 2 | 3 | 4 | 5;
type Band = "low" | "medium" | "high" | "critical";

type RiskAssessment = {
  likelihood: Score;
  impact: Score;
  score: number;
  band: Band;
  requiresImpactEscalation: boolean;
};

function classifyRisk(likelihood: Score, impact: Score): RiskAssessment {
  const valid = (n: number): n is Score =>
    Number.isInteger(n) && n >= 1 && n <= 5;

  if (!valid(likelihood) || !valid(impact)) {
    throw new Error("Risk scale must be an integer from 1 to 5");
  }

  const score = likelihood * impact;
  const band: Band =
    score >= 17 ? "critical" :
    score >= 10 ? "high" :
    score >= 5 ? "medium" : "low";

  return {
    likelihood,
    impact,
    score,
    band,
    // Policy minh họa: mọi Impact 5 đều cần security review.
    requiresImpactEscalation: impact === 5
  };
}
```

Dùng với R10:

```typescript
const before = classifyRisk(4, 5);
// {likelihood:4, impact:5, score:20, band:"critical", ...}

const afterTarget = classifyRisk(1, 5);
// {likelihood:1, impact:5, score:5, band:"medium",
//  requiresImpactEscalation:true}
```

Hàm **không tự quyết định Likelihood hay Impact**, không thực hiện test bảo mật và không xác nhận residual risk. Nó chỉ tính theo **rubric đã được nhóm thông qua**. Cần lưu người đánh giá, phương pháp, phiên bản rubric và evidence ở risk register.

### 27.1. Kiểm thử tính nhất quán của rubric

```typescript
import { describe, expect, it } from "vitest";

describe("qualitative risk matrix", () => {
  it("marks a 4x5 scenario critical", () => {
    expect(classifyRisk(4, 5).band).toBe("critical");
  });

  it("marks 3x5 high", () => {
    expect(classifyRisk(3, 5).score).toBe(15);
    expect(classifyRisk(3, 5).band).toBe("high");
  });

  it("escalates impact 5 even when product is medium", () => {
    const r = classifyRisk(1, 5);
    expect(r.band).toBe("medium");
    expect(r.requiresImpactEscalation).toBe(true);
  });

  it("rejects an input outside the agreed range at runtime", () => {
    expect(() => classifyRisk(0 as Score, 5)).toThrow();
  });
});
```

Đoạn code là ví dụ độc lập; không gắn vào dự án nào nếu chưa xác nhận chính sách đánh giá rủi ro của dự án.

## 28. Theo dõi confidence và bất định thay vì giả vờ chính xác

Hai rủi ro cùng điểm 15 có thể khác nhau rất lớn về độ tin cậy của bằng chứng:

| Risk | Score | Confidence | Ví dụ evidence |
| --- | ---: | --- | --- |
| R09: đọc sai `active` | 15 | Cao | Unit/integration tests tìm thấy code sai |
| R19: replica stale sau revoke | 15 | Trung bình | Chỉ đo staging một vùng, chưa chaos đa vùng |
| R08: raw token trong backup | 15 | Thấp | Chưa kiểm định quy trình backup/vendor export |

Nên thêm trường:

```yaml
assessment_confidence: "low"
unverified_assumptions:
  - "Chưa kiểm tra APM có bắt Authorization header không"
  - "Chưa đo propagation lag khi primary failover"
next_evidence:
  owner: "SRE / Security Engineering"
  method: "Staging probe và configuration review"
  due_date: "YYYY-MM-DD"
```

Khi confidence thấp và Impact cao, ưu tiên **đi tìm bằng chứng** thay vì tự động giảm điểm. Nếu không biết một ranh giới có an toàn không, **unknown không đồng nghĩa safe**.

## 29. Chuyển ma trận thành kế hoạch theo tuần/sprint

Một bảng treatment plan rút gọn:

| Risk | Ưu tiên | Công việc có thể kiểm chứng | Owner minh họa | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- |
| R10 | Rất cao | Sửa fail-open + fault-injection test | Orders API team | AS timeout không vào handler |
| R01 | Rất cao | Xóa log raw headers, kiểm tra APM và log archives | Observability/IAM | Test token marker không xuất log |
| R13 | Rất cao | Object/tenant checks trên API truy vấn | Business API team | Cross-tenant tests đều fail |
| R19 | Cao | Cải thiện replica consistency cho revoke | AS/Data/SRE | Đạt revoke lag contract đa vùng |
| R26 | Cao | Enforce sender-bound policy, cấm downgrade | IAM/RS | Không chấp nhận missing `cnf`/proof |
| R31 | Rất cao | Pre-auth limit + per-RS fairness | Gateway/AS SRE | Flood một RS không làm đói RS khác |
| R18 | Cao | Invalidation hoặc giảm TTL cache | AS/RS | Revoke lag đo được trong ngưỡng |
| R34 | Cao | DLP/redaction trước vendor telemetry | Security/Observability | Export kiểm tra không chứa secret |
| R22 | Trung bình | Dual-read lookup key + retirement plan | AS Storage | Token cũ còn hạn vẫn xác minh đúng |

**“Hoàn tất” phải mô tả kết quả có thể test**, không chỉ “merge PR”. Để giảm rủi ro production cần xác minh code đã rollout ở đúng service/region và telemetry phản ánh hiệu quả.

### 29.1. Không nên xử lý mọi risk ID như các công việc độc lập

Một control có thể giảm nhiều rủi ro:

- **Trusted issuer configuration** giảm rủi ro introspection SSRF, issuer confusion và cache cross-tenant.
- **Strict principal construction** giảm spoofing metadata, scope/audience bypass và authorization sai.
- **Structured logging allowlist** giảm bearer exposure, client secret exposure và PII leakage.
- **Read consistency** giảm stale revocation và false inactive sau issuance.
- **Sender constraint** giảm khả năng dùng token bị sao chép đơn lẻ.

Tuy vậy, không cộng dồn “điểm giảm rủi ro” cơ học giữa các dòng vì các rủi ro có thể phụ thuộc lẫn nhau.

## 30. Case study: chọn ưu tiên cho một hệ thống có ba API

**Hệ thống minh họa:**

- Orders API xử lý dữ liệu đơn hàng theo tenant.
- Billing API có thao tác tài chính, tác động rất nghiêm trọng.
- Reports API cung cấp dữ liệu tổng hợp nội bộ.
- AS cấp opaque access token TTL 15 phút.
- RS cache introspection tối đa 30 giây.
- AS có hai vùng, một vùng có replica read.
- Gateway chấm dứt TLS và chuyển tiếp request.
- APM cloud đang bật chế độ capture request metadata.

### 30.1. Những phát hiện sau kiến trúc review

1. Billing API có middleware `catch (e) { return next(); }` khi introspection timeout.
2. Reports API log nguyên `req.headers` khi ở `DEBUG`.
3. Orders API kiểm `scope=orders:read` nhưng không kiểm owner của `order_id`.
4. AS có revoke event bất đồng bộ tới vùng dự phòng.
5. Gateway của Billing chấp nhận `X-Client-Cert` từ client mà không xóa/ghi đè trước backend.

### 30.2. Ghi risk scenarios, không ghi “lỗi chung chung”

| Risk | Likelihood | Impact | Score | Lý do |
| --- | ---: | ---: | ---: | --- |
| Billing introspection fail-open (R10) | 4 | 5 | **20 Rất cao** | Có code path bypass, API tài chính |
| Reports raw token log (R01) | 4 | 5 | **20 Rất cao** | Log central có quyền đọc rộng |
| Orders BOLA (R13) | 4 | 5 | **20 Rất cao** | Cross-tenant data risk |
| AS revocation replica stale (R19) | 3 | 5 | **15 Cao** | Chưa đo propagation lag |
| Gateway cert header spoof (R25) | 3 | 5 | **15 Cao** | Bypass sender constraint có thể xảy ra |

**Đây chỉ là giả định của case study**, không phải kết quả quét bất kỳ hệ thống thực tế nào.

### 30.3. Quyết định ưu tiên

Thay vì xử lý theo thứ tự “file nào dễ sửa”:

1. **Chặn fail-open của Billing** và kiểm thử outage.
2. **Dừng phát tán raw token trong Reports logs**, xác định phạm vi đã lộ, revoke credential nếu cần.
3. **Sửa object-level authorization của Orders** và bổ sung cross-tenant tests.
4. **Đóng đường header spoof** tại gateway/backend cùng test TLS thật.
5. **Đo và giới hạn revoke lag đa vùng** trước khi tuyên bố đạt yêu cầu.

Những remediation đang triển khai không được tính là hoàn tất. Với các rủi ro Impact 5 chưa giảm và đã có đường tấn công, security owner cần đánh giá việc chặn phát hành, tạm vô hiệu route hoặc giới hạn quyền trong thời gian xử lý.

### 30.4. Điều gì có thể làm thay đổi điểm số?

- Nếu Billing chỉ chạy sandbox không dữ liệu thật, Impact có thể thấp hơn.
- Nếu Reports token đều sender-bound và log không bao giờ chứa khóa/proof, khả năng replay chỉ bằng token giảm, nhưng credential leak vẫn cần xử lý.
- Nếu AS revocation read path có quorum mạnh và đã đo end-to-end tốt, Likelihood của stale state có thể giảm.
- Nếu Orders handler đã áp dụng policy ở database row level đáng tin và có tests, R13 có thể giảm.

**Bằng chứng cụ thể mới được phép thay đổi điểm**, không phải cảm giác chủ quan rằng “đội đã biết vấn đề”.

## 31. Ma trận kiểm thử threat model đầu-cuối

Bảng dưới đây giúp review ma trận sau khi triển khai control:

| Tình huống | Assertion bảo mật cần đạt |
| --- | --- |
| Access token hết hạn đúng deadline | RS không chấp nhận tại hoặc sau `exp` theo contract |
| Token bị revoke và cache RS đã hết | Introspection mới dẫn tới `active:false`, API từ chối |
| AS timeout khi không có cache hợp lệ | Không vào business handler |
| Introspection HTTP 200 + `active:false` | Không coi là token active |
| Introspection body sai kiểu `active` | Không cấp quyền |
| Token issuer/audience sai | RS từ chối cross-issuer/resource |
| Token scope gần giống chuỗi cần thiết | Không nhầm `read:all` với `read` |
| Token đúng scope nhưng sai tenant | Không đọc/sửa object ngoài quyền |
| Client giả `X-Client-ID` hoặc `sub` | RS không tin metadata chưa xác minh |
| Client chọn introspection URL tùy ý | RS không gửi credential ra endpoint ngoài trust list |
| Token trong Authorization header đi qua logs/APM | Không có raw token trong sink |
| Token trong query dù API không hỗ trợ | Không log raw URL chứa credential |
| Client secret trong HTTP exception | Error logs đã redact |
| OAuth client A gọi introspection ngoài quyền | AS từ chối metadata |
| OAuth client A cố revoke token của B | AS không thu hồi token B |
| Revoke rồi AS replica/RS cache bị chậm | Đo và giới hạn end-to-end lag |
| Snapshot cũ được áp vào store mới | Không hồi sinh token revoked |
| HMAC lookup key rotation K1→K2 | Token chưa hết hạn vẫn xác minh đúng trong keyring |
| DPoP-bound token trình bày như Bearer | RS từ chối downgrade |
| DPoP proof sai `ath` hoặc `htu` | RS từ chối |
| Cùng DPoP `jti` tới hai replicas đồng thời | Replay policy ngăn chấp nhận hai lần |
| mTLS token A dùng cert B | Từ chối |
| Client giả `X-Client-Cert=A` | Gateway không chuyển thành verified peer |
| Token spraying tạo vô số cache miss | Quota/concurrency bảo vệ AS |
| AS trả HTTP 429 | RS không biến thành `active:false` hay `active:true` |
| Redis quota store bị lỗi | Không bỏ token validation |
| API Billing POST được retry | Idempotency policy ngăn side effect kép |
| Access token bị lộ + attacker gọi dưới quota | Risk model không tuyên bố rate limit ngăn replay |
| Logging vendor xuất file archive | Dữ liệu nhạy cảm đã được kiểm soát/export audit |
| Production rollout thay introspection cache TTL | Risk owner xem lại revoke lag và expiry guarantees |

### Given–When–Then mẫu

```gherkin
Feature: Ma trận rủi ro cho opaque token

  Scenario: Không hạ điểm residual khi fail-closed chưa được xác minh
    Given rủi ro R10 có inherent score là 20
    And kế hoạch sửa middleware đã được tạo nhưng chưa triển khai
    When risk register được cập nhật
    Then residual actual không được mặc định là 5
    And trạng thái phải thể hiện verification_pending

  Scenario: Không chấp nhận token khi AS không thể xác minh
    Given RS không có introspection cache còn hiệu lực
    And AS introspection không sẵn sàng
    When client gửi opaque bearer token
    Then RS không cấp quyền cho protected resource
    And RS phát sự kiện verification_unavailable không chứa raw token

  Scenario: Dùng một token của Billing tại Orders
    Given token active có audience billing-api
    And token có scope billing:read
    When client gửi token đó tới Orders API
    Then Orders API từ chối request
    And response không tiết lộ token state ngoài mức cần thiết

  Scenario: Token revoked không hồi sinh khi store rollback
    Given token T bị revoke tại authoritative store
    And bản snapshot cũ vẫn chứa T active
    When một thao tác rollback được thử nghiệm
    Then system từ chối failback không nhất quán
    And mọi read path hợp lệ đều không kết luận T active

  Scenario: Sender-bound token không được hạ cấp
    Given access token DPoP-bound có cnf.jkt đã xác minh
    When request trình bày D như bearer token không có proof
    Then RS từ chối binding
    And token active không thay đổi kết luận đó
```

Các kịch bản chỉ minh họa hành vi; một test thật cần fixtures, dữ liệu issuer/RS kiểm thử, cách tạo token, isolation và assertion trên side effects.

## 32. Risk review khi hệ thống thay đổi

Ma trận rủi ro nên được xem là một **living artifact**. Những trigger cần review:

- Thêm Resource Server, audience hoặc scope mới.
- Chuyển từ opaque sang JWT hoặc ngược lại.
- Thay AS issuer/tenant mapping, introspection endpoint hoặc caller authentication.
- Thay TTL access/refresh token hoặc chính sách cache introspection.
- Bật/đổi mTLS/DPoP sender constraint hoặc gateway termination.
- Di chuyển/rotate token store, lookup key, certificate, secret.
- Mở thêm logging, APM, WAF capture hoặc vendor export.
- Tăng số vùng, failover mode hoặc mô hình replica consistency.
- Có incident, audit finding, phát hiện token lộ hoặc DPoP replay.
- Thay đổi độ nhạy dữ liệu hoặc quy định retention/tuân thủ.

### 32.1. Review không chỉ cập nhật “ngày kiểm tra”

Với mỗi trigger, hỏi:

1. Attack surface hoặc trust boundary nào đổi?
2. Risk ID hiện tại đã đủ hay cần scenario mới?
3. Bằng chứng kiểm soát có còn đúng ở đường triển khai mới?
4. Likelihood/Impact thay đổi thế nào?
5. Có residual mới ngoài risk appetite không?
6. Owner và deadline có còn phù hợp không?
7. Có phải cập nhật CI tests, alerts, runbook và incident playbook không?

## 33. Các sai lầm thường gặp khi lập ma trận rủi ro

| Sai lầm | Vì sao gây hại | Cách khắc phục |
| --- | --- | --- |
| Chấm điểm trước khi vẽ trust boundaries | Bỏ sót gateway, AS replica và logs | Vẽ luồng credential/state trước |
| Viết “OAuth có rủi ro” thay vì scenario | Không tìm được control/test | Actor + weakness + event + impact |
| Chỉ xem hacker Internet | Bỏ qua insider, compromised RS, vận hành lỗi | Xét cả con người, workload và failure |
| Nghĩ opaque token khó đọc nên ít nguy cơ lộ | Bearer vẫn là credential dùng được | Đánh giá replay trong thời hạn token |
| Coi HTTP introspection 200 là active | Dẫn tới privilege bypass | Kiểm tra boolean `active` |
| Coi authentication và authorization là một | Bỏ qua audience/scope/object | Tách từng phép kiểm |
| Coi AS revoke thành công là RS dừng ngay | Cache/replica lag còn tồn tại | Đo enforcement end-to-end |
| Dùng TTL cache cấu hình như bằng chứng revoke SLA | AS replica có thể stale lâu hơn | Đo mọi read path |
| Hạ điểm residual vì control đã có ticket | Kết quả chưa được triển khai | Chỉ giảm khi có evidence |
| Hạ Impact vì có alert | Lộ dữ liệu có thể xảy ra trước alert | Đánh giá thiệt hại nếu scenario thành công |
| Cho Impact 5/L 1 tự động bỏ qua | Tail risk bị bỏ sót | Quy tắc escalation riêng |
| Dùng phép nhân L×I như xác suất | Tạo độ chính xác giả | Nêu rõ ordinal qualitative scale |
| Chỉ chấm confidentiality | Bỏ qua DoS, integrity, revoke | Đánh giá nhiều chiều tác động |
| Một owner cho tất cả risk IDs | Không ai chịu trách nhiệm cụ thể | Tách risk owner và control owner |
| Không ghi assumptions/confidence | Điểm dễ bị hiểu là sự thật | Lưu evidence/uncertainty/next checks |
| Dùng cùng control “rate limit” cho mọi replay | Không chặn token bị đánh cắp dùng chậm | Sender constraint/revoke/authorization |
| Chấp nhận token bound nếu thiếu `cnf` | Downgrade thành Bearer | Strict binding profile |
| Lưu raw token trong risk evidence | Tạo credential exposure mới | Dùng synthetic fixtures và IDs an toàn |
| Chỉ pentest một instance | Bỏ sót race replay/replica lag | Concurrency/chaos đa instance |
| Không cập nhật matrix sau migration | Residual không còn đúng | Review theo change triggers |

## 34. Checklist để hoàn tất một ma trận có thể hành động

### Phạm vi và dữ liệu

- [ ] Đã xác định issuer, OAuth clients, AS, RS, audiences và token types.
- [ ] Đã vẽ luồng raw token, introspection, revoke, logs và trust boundaries.
- [ ] Đã liệt kê tài sản gồm token, client secrets, state store, metadata, business data và availability.
- [ ] Đã xác định tác nhân, khả năng và giả định kiểm thử được.
- [ ] Có kịch bản cho token leakage, refresh token theft và client credential compromise.

### Đánh giá và ưu tiên

- [ ] Có rubric Likelihood/Impact thống nhất, có version và reviewer.
- [ ] Mỗi scenario nêu actor, weakness, event, asset và impact.
- [ ] Có inherent score và lý do/nguồn bằng chứng.
- [ ] Có chủ sở hữu, control owner, treatment, deadline và trạng thái.
- [ ] Residual **target** tách với residual **actual**.
- [ ] Các Impact 5 có quy tắc escalation riêng.
- [ ] Unknown/low-confidence được ghi rõ thay vì mặc định an toàn.

### Kiểm soát OAuth cụ thể

- [ ] RS kiểm `active`, issuer, audience, scope, expiry/revocation và object policy.
- [ ] AS introspection yêu cầu caller authentication/authorization phù hợp.
- [ ] RS không chấp nhận khi introspection unavailable và cache không còn hạn.
- [ ] TTL cache không vượt `exp` nếu có; đo revoke lag đa vùng.
- [ ] Không log raw access/refresh token hoặc introspection form body.
- [ ] Revocation endpoint không cho client A revoke token B trái quyền.
- [ ] Sender-bound token được kiểm proof mỗi request, không hạ cấp.
- [ ] DPoP proof replay `jti` được kiểm tra atomically theo profile.
- [ ] Gateway/service mesh không tin identity header public tự khai.
- [ ] Token store rollback/rotation không hồi sinh token revoked.
- [ ] Rate limit/concurrency bảo vệ AS mà không mở quyền.

### Bằng chứng và vận hành

- [ ] Có test âm tính **đúng nguyên nhân**, không chỉ assert HTTP 401 chung.
- [ ] Có staging/chaos tests cho AS outage, replica lag và revoked cache.
- [ ] Có metrics 401/403/429/503 và phân loại lỗi đúng.
- [ ] Có evidence sản xuất từ config, rollout, dashboard và audit phù hợp.
- [ ] Có đường xử lý sự cố token lộ: revoke/rotate, redaction, kiểm tra bản sao logs.
- [ ] Có quy trình review risk khi thêm API, đổi token profile hoặc hạ tầng.
- [ ] Người có thẩm quyền đã xem xét residual ngoài appetite và ghi quyết định.

## 35. Câu hỏi tự kiểm tra

1. Ma trận rủi ro khác risk register và treatment plan thế nào?
2. Vì sao opaque token vẫn có thể là credential nguy hiểm nếu bị đưa vào log?
3. Những ranh giới tin cậy nào cần xuất hiện trong sơ đồ OAuth + introspection?
4. STRIDE giúp tìm scenario nhưng vì sao không tự cho điểm L/I?
5. Cấu trúc tối thiểu của một risk scenario tốt gồm những yếu tố nào?
6. Với thang đề xuất, `L=4, I=5` thuộc nhóm nào? Có nghĩa xác suất 80% không?
7. Tại sao `L=1, I=5` vẫn cần security review theo một số policy?
8. Inherent và residual risk khác nhau ở thời điểm và bằng chứng nào?
9. Vì sao không được hạ residual khi code mới chỉ nằm trong PR chưa deploy?
10. Audience, scope và object authorization giải quyết ba câu hỏi riêng nào?
11. Làm sao phân biệt `active:false` với AS introspection timeout?
12. Tại sao rollback token store có thể làm revoked token active trở lại?
13. Giảm RS cache từ 30 xuống 5 giây có bảo đảm revoke lag ≤5 giây không?
14. Khi nào negative cache có thể làm token vừa cấp bị false inactive?
15. DPoP/mTLS có loại bỏ hoàn toàn rủi ro bearer token leakage không? Vì sao?
16. Vì sao một DPoP `jti` cache per-instance có thể không chống replay xuyên cụm?
17. Rate limit có ngăn kẻ dùng stolen token một lần mỗi giờ không?
18. Kiểm thử R15 phải chứng minh RS **không làm gì** với URL do client đưa vào?
19. Một alert secret leak có đủ làm Impact của R01 giảm từ 5 xuống 2 không?
20. Ma trận cần thay đổi thế nào khi bổ sung Billing API có nghiệp vụ tài chính?
21. Owner của risk và owner của mitigation có thể khác nhau không?
22. Làm sao nhận biết một test từ chối token vì lý do đúng thay vì vì nó đã expired?
23. Dữ liệu nào có thể dùng trong audit mà không lộ raw token?
24. Khi nào chấp nhận residual risk là phù hợp, và phải ghi nhận những điều gì?
25. Những sự kiện kiến trúc/vận hành nào bắt buộc review ma trận?

## 36. Ghi nhớ

**Ma trận rủi ro là công cụ ra quyết định**, không phải phép tính thay thế hiểu biết hệ thống. Với **OAuth 2.0 opaque access token**, hãy bắt đầu từ **tài sản, luồng token, trust boundaries, actor và kịch bản hậu quả cụ thể**, rồi chấm **Likelihood × Impact** bằng rubric nhất quán và ghi rõ mức độ tin cậy của bằng chứng.

**Rủi ro lớn thường nằm ở đường xác minh và quyền**, không chỉ ở chuỗi token: RS bỏ qua `active`, issuer/audience/scope; fail-open khi introspection lỗi; cache stale sau revoke; lộ bearer token qua logs; token store rollback làm hồi sinh revoked state; gateway/RS bỏ binding mTLS/DPoP; hoặc API thiếu object-level authorization.

**Không tính một kiểm soát là đã giảm rủi ro trước khi nó được kiểm chứng trên đúng đường production.** Tách inherent score, residual target và residual actual; gắn mỗi risk ID với owner, test, monitoring, incident response và lịch review. Nếu có tác động rất nghiêm trọng, cần security escalation dù tích điểm L×I không thuộc nhóm đỏ.

Một ma trận tốt kết nối **threat model → ưu tiên → engineering action → kiểm thử → vận hành → xem lại rủi ro**. Đó mới là giá trị thực tế của “Ma trận rủi ro” đối với một hệ thống token an toàn.

### Tài liệu chuẩn tham khảo

**Chuẩn OAuth và token validation:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, grants, scope, token endpoint và access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): credential Bearer, replay/exposure và lỗi `invalid_token`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, xác minh opaque token và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi credential và hệ quả với các token liên quan.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo tài nguyên/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực mTLS và `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, proof và replay detection.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): thumbprint khóa công khai cho DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth hiện đại.

**Phương pháp threat/risk modeling tham khảo:**

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): cách tìm tài sản, luồng dữ liệu, trust boundaries, threats và mitigations.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): ví dụ rủi ro API như Broken Object Level Authorization.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): khung đánh giá rủi ro dựa trên threats, vulnerabilities, likelihood, impact.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): danh mục kiểm soát bảo mật/quyền riêng tư làm nguồn đối chiếu.
- [Microsoft STRIDE threat modeling](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats): phân loại Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service và Elevation of Privilege.

*Thang L/I 1–5, ngưỡng 1–4/5–9/10–16/17–25, bảng R01–R36, các mốc thời gian và risk treatment trong bài là **ví dụ đào tạo**, không phải chuẩn định lượng hoặc đánh giá rủi ro thực tế của một hệ thống cụ thể. Khi áp dụng cần dùng tài sản, bằng chứng, risk appetite và người có thẩm quyền của tổ chức.*
