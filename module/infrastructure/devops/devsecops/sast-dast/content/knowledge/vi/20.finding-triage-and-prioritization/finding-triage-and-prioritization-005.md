# Sử dụng CVSS cùng ngữ cảnh ứng dụng để ưu tiên xử lý

Trong một hệ thống có hàng trăm cảnh báo từ **Semgrep**, **CodeQL**, **OWASP ZAP**, kiểm tra phụ thuộc và các báo cáo thủ công, đội kỹ thuật không thể sửa tất cả ngay lập tức. Tuy nhiên, chỉ sắp xếp từ **CVSS 10.0 xuống 0.0** cũng dễ tạo quyết định sai: một thư viện có CVSS rất cao nhưng không được sử dụng trong bản triển khai hiện tại có thể ít khẩn cấp hơn một lỗi phân quyền nghiêm trọng trong API thanh toán đang công khai trên Internet.

Bài **“Sử dụng CVSS cùng ngữ cảnh ứng dụng để ưu tiên xử lý”** thuộc chương **Phân loại và ưu tiên** của module **DEVSECOPS_SAST_DAST**. Mục tiêu của module là phân biệt **SAST** với **DAST**, chọn kỹ thuật thích hợp, đọc và xác minh finding, xử lý cảnh báo sai, rồi đưa các phép kiểm vào CI/CD. Bài này tập trung vào **bước quyết định sau khi có kết quả**: kết hợp thước đo CVSS với tính áp dụng của điểm yếu, tình trạng phơi lộ, bằng chứng khai thác, tác động nghiệp vụ, độ tin cậy của finding và kiểm soát thực tế.

Một quyết định ưu tiên tốt không chỉ trả lời “điểm CVSS bao nhiêu?” mà phải trả lời rõ:

1. **Có lỗ hổng hoặc điểm yếu thật sự trên phiên bản đang triển khai không?**
2. **Đối tượng nào, với điều kiện gì, có thể tiếp cận và lợi dụng nó?**
3. **Nếu xảy ra, hệ thống, dữ liệu, người dùng và nghiệp vụ chịu tác động gì?**
4. **Có bằng chứng bị khai thác, đang bị nhắm tới, hay đã có cách phòng vệ đáng tin không?**
5. **Cần làm gì ngay: vá, cô lập, hạn chế quyền, triển khai kiểm soát bù, hoặc tiếp tục xác minh?**

> **Nguyên tắc chính:** **CVSS là một đầu vào đánh giá mức nghiêm trọng của lỗ hổng, không phải danh sách công việc tự động.** Độ ưu tiên xử lý phải được đưa ra với **bằng chứng, ngữ cảnh ứng dụng và chính sách rủi ro của tổ chức**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **CWE, CVE, CVSS, EPSS, CISA KEV**, độ nghiêm trọng của scanner và độ ưu tiên khắc phục.
2. Đọc các nhóm metric của **CVSS v3.1 và CVSS v4.0**, hiểu các mức định tính và giới hạn của Base score.
3. Đánh giá **finding chưa xác minh**, finding đã xác minh, false positive, not applicable và coverage gap trước khi sắp thứ tự sửa.
4. Kết hợp **khả năng truy cập, quyền cần có, dữ liệu/tenant bị tác động, vai trò nghiệp vụ, bằng chứng khai thác và kiểm soát bù**.
5. Thiết lập các mức ưu tiên xử lý như **P0/P1/P2/P3** theo chính sách nội bộ, không gán máy móc theo một con số CVSS.
6. Lập hồ sơ triage có **evidence, owner, affected assets, vector/score provenance, kế hoạch xử lý, thời hạn và kiểm thử lại**.
7. Phân biệt cách ưu tiên findings từ **Semgrep, CodeQL, ZAP** và báo cáo lỗ hổng thư viện có CVE.
8. Viết kiểm thử hồi quy/CI gate phù hợp và không cho phép **scanner không chạy** bị diễn giải thành “0 lỗi”.
9. Thực hành ra quyết định trên các tình huống minh họa và kiểm tra quy tắc ưu tiên bằng một mô hình Python thuần dữ liệu.

## 1. Các khái niệm dễ bị đánh đồng

| Khái niệm | Trả lời câu hỏi nào? | Ví dụ | Điều không tự chứng minh |
| --- | --- | --- | --- |
| **CWE** | Điểm yếu thuộc loại nào? | `CWE-89` — SQL injection | Không phải một lỗ hổng cụ thể trên hệ thống |
| **CVE** | Một lỗ hổng được định danh là gì? | Một mã `CVE-YYYY-NNNN` trong sản phẩm/thư viện | Mã đó có áp dụng cho bản triển khai của bạn hay không |
| **CVSS** | Đặc điểm khai thác và tác động kỹ thuật được chấm thế nào? | Điểm và vector CVSS v3.1/v4.0 | Khả năng bị khai thác ngoài thực tế ở một tổ chức cụ thể |
| **EPSS** | Với CVE này, mô hình ước tính xác suất bị khai thác ngoài thực tế trong khoảng dự báo như thế nào? | EPSS score và percentile theo ngày | Hậu quả nghiệp vụ hoặc xác suất bị khai thác chính xác trên asset của bạn |
| **CISA KEV** | CVE có nằm trong danh mục lỗ hổng đã có bằng chứng bị khai thác ngoài thực tế không? | CVE xuất hiện trong KEV catalog | Nó có được triển khai hoặc tiếp cận được trong hệ thống của bạn không |
| **Scanner severity** | Công cụ phân loại độ nghiêm trọng của finding ra sao? | ZAP High, Semgrep WARNING, CodeQL security-severity | Đây là một điểm CVSS đã được đánh giá đầy đủ |
| **Confidence** | Mức chắc chắn của bằng chứng phát hiện tới đâu? | CodeQL path evidence, ZAP response pair | Mức độ tác động nghiệp vụ |
| **Priority** | Đội cần làm việc gì trước? | P0 xử lý khẩn, P1 sửa sớm, P2 theo sprint | Một điểm CVSS duy nhất |
| **Risk acceptance** | Ai chấp nhận rủi ro còn lại theo quy trình? | Ngoại lệ có owner, lý do, hết hạn | Lỗ hổng đã biến mất |

Một **CVE** có thể được gán **CVSS Base**, nhưng một finding SAST như “controller thiếu kiểm tra quyền” thường **không có CVE**. Ta vẫn phải đánh giá tác động và ưu tiên; **không tự gán CVE giả hoặc CVSS không có cơ sở**.

### 1.1. Severity và priority là hai trục khác nhau

**Severity** mô tả mức nghiêm trọng của tình huống an ninh theo một quy tắc đánh giá. **Priority** là thứ tự hành động trong **môi trường hiện tại**.

Ví dụ:
- Thư viện có điểm CVSS rất cao, nhưng phiên bản bị ảnh hưởng **không hiện diện trong image đang chạy**: sau khi xác minh, có thể là **not applicable** cho image đó.
- Một lỗi **BOLA/IDOR** làm lộ dữ liệu khách hàng ở API production, scanner đánh giá Medium do không biết quy mô dữ liệu: có thể cần **P0/P1** theo thực tế.
- Một lỗi XSS trong giao diện admin nội bộ, yêu cầu người dùng nhấn link và có CSP phù hợp: có thể khác mức ưu tiên so với XSS không cần tương tác ở trang public, dù cùng CWE.

**Không hạ severity kỹ thuật chỉ để phù hợp backlog**. Nếu cần thay đổi priority, hãy ghi **lý do môi trường**.

## 2. CVSS là gì và dùng để làm gì?

**Common Vulnerability Scoring System (CVSS)** là một hệ thống chấm điểm dựa trên các đặc tính khai thác và tác động của lỗ hổng. Nó cung cấp:
- **Vector string**: tập các metric và giá trị được chọn.
- **Numerical score**: điểm tính theo phiên bản tương ứng.
- **Qualitative severity rating**: nhóm None, Low, Medium, High hoặc Critical.
- Các nhóm metric bổ sung để diễn giải bối cảnh trong những phiên bản có hỗ trợ.

Trong bài này, cần phân biệt **CVSS v3.1** (còn phổ biến trong nhiều cơ sở dữ liệu và báo cáo) với **CVSS v4.0** (có cấu trúc metric được cập nhật). Khi đánh giá phải giữ **version** của vector/score, không so điểm giữa hai phiên bản như thể dùng cùng một phép tính.

### 2.1. Các khoảng điểm định tính thường dùng

| Điểm CVSS | Nhóm định tính |
| --- | --- |
| **0.0** | None |
| **0.1–3.9** | Low |
| **4.0–6.9** | Medium |
| **7.0–8.9** | High |
| **9.0–10.0** | Critical |

Các khoảng trên là phân nhóm **độ nghiêm trọng theo CVSS**, **không phải lịch sửa bắt buộc**. Một CVSS 9.8 không có nghĩa mọi hệ thống đều phải có cùng deadline; một CVSS 6.5 không có nghĩa có thể bỏ qua nếu ứng dụng đang bị khai thác.

### 2.2. Base score và ngữ cảnh triển khai

**Base** là một điểm khởi đầu giúp so sánh những đặc tính kỹ thuật được mô tả theo chuẩn. Tuy nhiên:
- Không biết tổ chức của bạn có dùng sản phẩm/tính năng bị ảnh hưởng không.
- Không tự biết endpoint có Internet-facing, VPN-only hay chỉ trong môi trường test.
- Không tự biết dữ liệu là công khai, nội bộ hay cực kỳ nhạy cảm.
- Không tự biết WAF/gateway/mTLS/feature flag có hạn chế đường khai thác không.
- Không tự biết một CVE đã có sự kiện khai thác ở môi trường của bạn.
- Không tự biết scan có false positive, route unreachable hoặc build artifact không phù hợp.

**CVSS Base cao là tín hiệu cần chú ý**, nhưng bước ưu tiên phải bổ sung những chiều trên.

## 3. CVSS v3.1: đọc Base vector

Các nhóm metric **Base** của CVSS v3.1:

| Mã | Metric | Câu hỏi thực tế |
| --- | --- | --- |
| **AV** | Attack Vector | Kẻ tấn công cần tiếp cận qua Network, Adjacent, Local hay Physical? |
| **AC** | Attack Complexity | Điều kiện kỹ thuật khai thác có phức tạp không? |
| **PR** | Privileges Required | Cần quyền gì trước khi khai thác? |
| **UI** | User Interaction | Có cần người dùng khác tương tác không? |
| **S** | Scope | Tác động có vượt security authority của vulnerable component không? |
| **C** | Confidentiality | Mức ảnh hưởng tới bảo mật thông tin? |
| **I** | Integrity | Mức ảnh hưởng tới tính toàn vẹn? |
| **A** | Availability | Mức ảnh hưởng tới tính sẵn sàng? |

Ví dụ minh họa vector CVSS v3.1:

```text
CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H
```

Vector này thường tương ứng **Base 9.8** theo bộ tính CVSS v3.1: tiếp cận qua mạng, độ phức tạp thấp, không cần đặc quyền hoặc tương tác, Scope Unchanged, tác động cao tới C/I/A. Đây là **mô hình metric**, không có nghĩa mọi lỗi “remote” đều có điểm 9.8.

### 3.1. Những cách diễn giải sai thường gặp

- **AV:N** không nhất thiết nghĩa endpoint **hiện đang public trên Internet**. Một service chỉ truy cập trong mạng doanh nghiệp vẫn có thể có đường khai thác qua mạng theo cách đánh giá Base, còn mức phơi lộ deployment cần xét riêng.
- **PR:N** không có nghĩa endpoint không dùng auth; nó biểu diễn đặc quyền yêu cầu **trước khi khai thác** trong tình huống được chấm. Một lỗi authorization cho người dùng đăng nhập có thể có PR:L.
- **UI:R** không tự làm finding vô hại; một thao tác xã hội dễ thực hiện vẫn có thể tạo tác động lớn.
- **S:C** không chỉ có nghĩa “ảnh hưởng hệ thống khác trên mạng”; nó liên quan thay đổi phạm vi security authority theo định nghĩa v3.1.
- **C:H/I:H/A:H** là đánh giá tác động kỹ thuật, không tự phản ánh số lượng khách hàng cụ thể trong môi trường doanh nghiệp.

### 3.2. Temporal và Environmental v3.1

CVSS v3.1 ngoài Base còn có:
- **Temporal metrics**, gồm yếu tố như exploit code maturity, remediation level và report confidence.
- **Environmental metrics**, gồm yêu cầu bảo mật C/I/A và các metric Base đã được điều chỉnh theo môi trường.

Điểm Environmental có thể giúp thể hiện **đặc trưng của một môi trường triển khai** nhưng không tự thay **quyết định ưu tiên công việc**. Phải ghi rõ score là **Base, Temporal hay Environmental**, version và ai đã đánh giá.

**Không gọi một số tự đặt theo cảm tính là “CVSS Environmental”** nếu không dùng đúng công thức, metric và công cụ tính tương ứng.

## 4. CVSS v4.0: những thay đổi cần chú ý

CVSS v4.0 tiếp tục sử dụng bộ metric để phản ánh điều kiện khai thác và tác động, nhưng tổ chức nhóm metric khác v3.1.

### 4.1. Base metrics v4.0

| Nhóm | Mã | Nội dung |
| --- | --- | --- |
| Exploitability | **AV** | Attack Vector |
| Exploitability | **AC** | Attack Complexity |
| Exploitability | **AT** | Attack Requirements |
| Exploitability | **PR** | Privileges Required |
| Exploitability | **UI** | User Interaction |
| Vulnerable System Impact | **VC, VI, VA** | Confidentiality, Integrity, Availability của hệ thống có lỗ hổng |
| Subsequent System Impact | **SC, SI, SA** | Confidentiality, Integrity, Availability của hệ thống chịu tác động tiếp theo |

**Không còn metric `S` (Scope) theo cấu trúc v3.1**; v4.0 dùng phần đánh giá **Vulnerable System** và **Subsequent System** để diễn đạt tác động. **AT** tách một số điều kiện bổ sung khỏi AC; **UI** có phân loại chi tiết hơn. Hai phiên bản **không thể chuyển vector bằng thay tên đơn giản**.

Ví dụ cú pháp **chỉ để minh họa**:

```text
CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N
```

Không tự gắn một số điểm cho chuỗi trên trong bài; hãy dùng **calculator/specification đúng CVSS v4.0** khi cần tính. Nếu một trang chỉ cung cấp CVSS v3.1, không tự coi Base 3.1 là Base 4.0.

### 4.2. Threat, Environmental và Supplemental v4.0

- **Threat metrics** giúp biểu diễn tình trạng trưởng thành/hoạt động khai thác theo nhóm metric được chuẩn hóa của v4.0.
- **Environmental metrics** giúp điều chỉnh các đặc điểm và yêu cầu bảo mật của môi trường.
- **Supplemental metrics** cung cấp thông tin bổ sung có ích cho xử lý, ví dụ những khía cạnh liên quan khả năng tự động hóa, phục hồi hoặc mức khẩn theo thông tin bên cung cấp. **Supplemental metrics không phải một phép cộng tùy ý vào Base score.**

Khi đọc báo cáo, cần ghi cả **version, loại score, vector** và nguồn chấm. Không trộn:
- CVSS v3.1 Temporal với CVSS v4.0 Threat như hai trường đồng nhất.
- Điểm Base từ vendor A và Environmental nội bộ mà không ghi nguồn.
- Supplemental metrics như thể chúng luôn thay đổi một giá trị CVSS Base.

### 4.3. Chính sách khi có nhiều score của cùng CVE

Một CVE có thể có:
- Vendor CVSS v3.1.
- Nguồn phân tích khác có v3.1 hoặc v4.0.
- Điểm Environmental do đội nội bộ tính.
- EPSS theo ngày.
- Trạng thái KEV và advisory của vendor.

**Đừng lấy trung bình các điểm**. Hãy giữ từng bản ghi:
1. Ai chấm?
2. Version và vector?
3. Áp dụng cho sản phẩm/build nào?
4. Có giả định nào về quyền, tính năng hay đường khai thác?
5. Khác biệt giữa các vector có lý do gì?
6. Quyết định ưu tiên dựa trên bằng chứng nào?

Nếu hai nguồn mâu thuẫn, cần **review assumptions**, không chỉ chọn số cao nhất hoặc thấp nhất một cách máy móc.

## 5. CVSS, CVE và CWE trong findings SAST/DAST

Một scanner có thể báo:
- Semgrep: rule gắn `CWE-89` vì thấy đường mã tạo SQL không an toàn.
- CodeQL: đường `source → sink` có bằng chứng dataflow.
- ZAP: request/response gợi ý SQL injection hoặc cấu hình thiếu bảo vệ.
- SCA: phiên bản thư viện có **CVE** công bố, kèm CVSS của nguồn dữ liệu.
- Penetration test: exploit chain trong ứng dụng, không có CVE vì đây là lỗi app-specific.

Những nguồn này **không có cùng đơn vị thông tin**.

| Finding | Thường có CWE? | Thường có CVE? | Có nên tự suy CVSS? |
| --- | --- | --- | --- |
| Mẫu SQL nguy hiểm do Semgrep | Có thể | Thường không | Chỉ khi có đánh giá chi tiết có cơ sở |
| CodeQL phát hiện XSS dataflow | Có thể | Thường không | Không tính từ severity label đơn lẻ |
| ZAP báo thiếu `HttpOnly` | Có thể | Thường không | Xem cookie có mang credential và tác động thực |
| Dependency có CVE | Có thể có mapping | Có | Dùng score/vector có provenance, kiểm tính áp dụng |
| BOLA ở endpoint đơn hàng | Có thể gắn `CWE-639` hoặc CWE phù hợp | Thường không | Đánh giá riêng theo ngữ cảnh và bằng chứng |
| Lỗi xác thực trong sản phẩm thương mại | Có thể | Có thể | Dùng CVSS nếu có đánh giá đúng weakness/version |

**Không phải finding nào cũng cần có CVSS** để được ưu tiên. Khi chưa đủ dữ liệu để chấm đúng CVSS, dùng trạng thái **needs assessment** và ma trận rủi ro nội bộ được mô tả rõ, không bịa vector.

## 6. Bước đầu của triage: xác minh finding trước khi xếp ưu tiên

Một finding chưa xác minh có thể là:
- **True positive:** phản ánh điểm yếu thật trong code/runtime.
- **False positive:** pattern/response không chứng minh điểm yếu trong bối cảnh thật.
- **Inconclusive:** thiếu data, quyền, session, log hoặc kiểm soát môi trường.
- **Not applicable:** CVE/đường mã không tồn tại hoặc điều kiện áp dụng không đúng ở artifact cụ thể.
- **Duplicate/root cause shared:** nhiều alerts cùng bắt nguồn từ một lỗi và cần một sửa đổi chung.
- **Suppressed/accepted:** đã xử lý theo policy có owner và lý do, không đồng nghĩa lỗi biến mất.

### 6.1. “Triage trước, sửa sau” không có nghĩa chậm trễ khi khẩn cấp

Nếu có **bằng chứng đang bị khai thác** hoặc dữ liệu nhạy cảm đang bị lộ, cần kích hoạt **quy trình incident response/kiểm soát bù ngay**, đồng thời tiếp tục xác minh phạm vi. Không đợi một cuộc họp scoring đầy đủ mới chặn đường nguy hiểm.

Mặt khác, nếu scanner chỉ gắn nhãn Critical cho một mẫu chưa đến sink và không tồn tại ở bản deploy, không nên lập tức chạy một thay đổi production rủi ro chỉ vì label.

### 6.2. Sáu câu hỏi xác minh

1. **Có đúng commit/image và môi trường bị ảnh hưởng không?**
2. **Source/sink hoặc request/response có chứng minh đường tác động?**
3. **Có kiểm soát bù/thẩm quyền nào đã chặn đường khai thác?**
4. **Scanner có được phép và thật sự kiểm tới handler/service không?**
5. **Finding có trùng với root cause hoặc advisory khác không?**
6. **Có bằng chứng độc lập từ test, code review hoặc observability không?**

Với DAST, nên dùng **phép kiểm không phá hoại**, tài khoản test và fixture riêng. Không vì ưu tiên cao mà tự thực hiện exploit gây thay đổi dữ liệu hoặc gián đoạn.

## 7. Khả năng áp dụng (applicability) của CVE phải được xác minh

Một vulnerability advisory cho biết một phiên bản sản phẩm hoặc thư viện **có thể** bị ảnh hưởng trong những điều kiện cụ thể. Một dependency scanner nhìn thấy package name/version chưa chắc đã chứng minh code dễ bị khai thác đang chạy.

### 7.1. Chuỗi xác minh cho lỗ hổng thư viện

```mermaid
flowchart TD
    A["CVE trong thông báo / SCA report"] --> B{"Đúng sản phẩm và version bị ảnh hưởng?"}
    B -- "Không" --> X["NOT_APPLICABLE cho artifact này"]
    B -- "Có" --> C{"Component có trong image/deployment?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Tính năng/đường code lỗi được sử dụng?"}
    D -- "Chưa rõ" --> R["NEEDS_ASSESSMENT"]
    D -- "Có" --> E{"Attacker có đạt được điều kiện khai thác?"}
    E -- "Có" --> F["Đánh giá exposure + tác động + bằng chứng khai thác"]
    E -- "Không, có bằng chứng" --> G["Ghi điều kiện hạn chế và risk còn lại"]
    R --> F
```

**Có package trong SBOM** là bằng chứng về **sự hiện diện**, không tự là bằng chứng **reachability**. Ngược lại, “không thấy gọi hàm trực tiếp” chưa chắc là không khai thác được nếu có reflection, dynamic loading, framework autoconfiguration hoặc entrypoint qua dữ liệu.

### 7.2. Những bằng chứng hữu ích

- SBOM/version của **image đang chạy**.
- Manifest lockfile và dependency resolution.
- Runtime artifact/package hierarchy.
- Feature flags và config đúng environment.
- Call graph/code path hoặc integration test.
- Advisory nêu điều kiện ảnh hưởng.
- Gateway/filter/firewall policy.
- URL, method và principal đạt được.
- Confirmation bằng phép kiểm an toàn nếu được duyệt.
- Control bù: mTLS, allowlist, WAF rule, quyền tối thiểu, hardening.

Khi chưa rõ reachability, không tự đóng finding; ghi **unknown** và xử lý theo chính sách thận trọng.

## 8. Đánh giá exposure: “trên mạng” không đủ để mô tả rủi ro

**Exposure** mô tả ai có khả năng chạm tới entrypoint liên quan trong **deployment thực**.

| Mức bề mặt | Ví dụ | Câu hỏi cần kiểm |
| --- | --- | --- |
| Public Internet | API public, login service | Có auth, WAF, rate limit, route trực tiếp không? |
| Partner-access | API qua mTLS/VPN đối tác | Bao nhiêu principal/partner và mức tin cậy nào? |
| Internal corporate | Dashboard nội bộ | Ai có network access, có lateral movement risk không? |
| Service mesh | RPC chỉ các service được cấp identity | Authorization service-to-service có thực thi không? |
| Local-only | CLI, developer tool, bind loopback | Có thể bị kích hoạt qua file/input/email/integration không? |
| Disabled/unreachable | Tính năng tắt, port không publish | Có bằng chứng runtime chắc chắn không? |
| Non-production | Local/test/staging | Có credentials hoặc data thật, shared dependencies không? |

Exposure là dữ liệu **thực tế hiện thời**, cần timestamp/revision. Một endpoint VPN-only vẫn có thể cực kỳ nhạy cảm khi bị compromise từ user nội bộ; không tự đánh dấu low chỉ vì “không public”.

### 8.1. “Không public” không có nghĩa lỗ hổng không đáng xử lý

Rủi ro có thể đến từ:
- Tài khoản nội bộ bị đánh cắp.
- Chuyển động ngang từ một service bị xâm nhập.
- Developer workstation hoặc CI runner.
- Nội dung không tin cậy được tải qua hệ thống.
- Webhook hoặc background job chấp nhận dữ liệu từ Internet.
- Một tenant/customer có quyền truy cập nhưng không tin cậy hoàn toàn.

Cần đánh giá **đường vào gián tiếp**, không chỉ cổng mở ra Internet.

## 9. Tác động nghiệp vụ: bối cảnh khác nhau làm thứ tự thay đổi

Một lỗ hổng có thể tác động:
- **Confidentiality:** tiết lộ dữ liệu cá nhân, khóa API, hợp đồng hoặc bí mật nội bộ.
- **Integrity:** thay đổi đơn hàng, chuyển tiền, quyền truy cập hoặc dữ liệu kiểm toán.
- **Availability:** gián đoạn thanh toán, đăng nhập, API hoặc worker.
- **Safety:** thiệt hại tới con người, vận hành thực tế khi liên quan hệ thống điều khiển.
- **Trust/compliance:** mất niềm tin khách hàng, nghĩa vụ báo cáo theo quy định.
- **Business continuity:** trì hoãn xử lý đơn hàng, khóa tài khoản, mất khả năng vận hành.
- **Blast radius:** ảnh hưởng một user, một tenant, nhiều tenant hay toàn hệ thống.
- **Recovery:** dữ liệu có phục hồi được không và mất bao lâu?

### 9.1. Asset criticality là gì?

Một số tài sản đáng ưu tiên:
- Identity provider và hệ thống cấp quyền.
- Hệ thống thanh toán hoặc ledger.
- Data warehouse có dữ liệu nhạy cảm.
- API quản lý tài khoản, tenant hoặc khóa.
- Pipeline CI/CD có credential triển khai.
- Core backend phụ thuộc của nhiều sản phẩm.

**Business criticality không giống mức độ public**. Một API chỉ nội bộ nhưng chứa khả năng cấp token production có thể ảnh hưởng hệ sinh thái lớn hơn một trang public chỉ chứa nội dung marketing.

### 9.2. Đặt câu hỏi tác động cụ thể

Thay vì ghi “Confidentiality: High” chung chung, hãy hỏi:
- Có thể lộ **loại dữ liệu nào**?
- Một request có thể lộ bao nhiêu bản ghi trong điều kiện thực?
- Có vượt **tenant boundary** không?
- Có thể sửa/hủy/duyệt hành động nào?
- Quyền hệ thống của service account có rộng không?
- Có thể tạo token/đổi role không?
- Có audit trail và cơ chế thu hồi/phục hồi không?
- Tác động lan sang hệ thống khác qua queue/event không?

Không đưa dữ liệu thật vào ticket để chứng minh phạm vi; dùng ID/alias đã che và dữ liệu test.

## 10. Bằng chứng khai thác: KEV và EPSS giúp gì?

### 10.1. CISA Known Exploited Vulnerabilities (KEV)

Danh mục **CISA KEV** tập hợp những CVE được xác định có bằng chứng bị khai thác ngoài thực tế. Nếu CVE áp dụng cho component đang chạy và có đường tiếp cận, đây là **tín hiệu ưu tiên mạnh**.

Nhưng:
- KEV là thông tin ở **cấp CVE**, không chứng minh một host cụ thể đang bị khai thác.
- Có thể một tính năng/phiên bản không áp dụng cho sản phẩm của bạn.
- Deadline của CISA có nghĩa vụ áp dụng cho một số tổ chức thuộc phạm vi chính sách tương ứng; không tự áp dụng cùng mốc pháp lý cho mọi công ty.
- Một lỗ hổng **không nằm trong KEV** vẫn có thể nguy hiểm hoặc đang bị khai thác mà chưa được ghi nhận.

**Không dùng “không có trong KEV” làm kết luận an toàn.**

### 10.2. Exploit Prediction Scoring System (EPSS)

EPSS cung cấp một **dự báo xác suất lỗ hổng CVE sẽ bị khai thác ngoài thực tế trong khoảng thời gian dự báo**, thường được diễn giải là 30 ngày tới. Có thể gặp:
- **EPSS probability/score:** giá trị dự báo xác suất.
- **EPSS percentile:** vị trí tương đối so với các CVE khác trong tập mô hình.

Không nhầm:
- EPSS cao **không phải mức tác động kỹ thuật cao**.
- EPSS percentile 95 không nghĩa có **95% xác suất** bị khai thác.
- EPSS là mô hình theo CVE/thời điểm, không phải xác suất cá nhân hóa cho một máy chủ cụ thể.
- EPSS không thay CVSS hoặc kiểm tra applicability.

Khi dùng EPSS phải lưu **ngày dữ liệu, giá trị probability và percentile**, cùng nguồn và phiên bản theo khả năng có thể kiểm. Một con số cũ có thể thay đổi theo thời gian.

### 10.3. Advisory, PoC và threat intelligence

Các tín hiệu khác:
- Vendor security advisory và bản vá.
- Bằng chứng exploit đã được quan sát trong logs/IDS.
- Threat intelligence đáng tin và chiến dịch nhắm đúng sản phẩm.
- Có proof-of-concept được công bố, nhưng **PoC tồn tại không đồng nghĩa exploitation phổ biến**.
- Kỹ thuật khai thác có thể tự động hóa và được quan sát ở nhiều hệ thống.
- Có cảnh báo cụ thể về đường tấn công đối với triển khai của tổ chức.

Không cần tải hoặc chạy exploit công khai để ưu tiên. Sử dụng **bằng chứng phòng vệ** và bản mô tả đã được xác minh.

## 11. Kiểm soát bù: bằng chứng thực thi, không phải “có WAF”

Một tổ chức có thể có:
- WAF rule hoặc API gateway policy.
- mTLS/service identity.
- IP allowlist.
- Rate limit/quota.
- Phân quyền ở service.
- Feature flag tắt chức năng.
- Network segmentation.
- Input validation, SQL parameterization, output encoding.
- Monitoring/alerting và khả năng phát hiện khai thác.

Những kiểm soát này có thể **giảm likelihood hoặc phạm vi tác động**, nhưng mức giảm phải được xác minh.

### 11.1. Phân biệt điều kiện hạn chế và kiểm soát chắc chắn

| Phát biểu | Bằng chứng cần |
| --- | --- |
| “Không public Internet” | Network path/proxy config, kiểm reachability đúng thời điểm |
| “WAF chặn payload” | Rule thực chạy, không chỉ config; test an toàn và log đã che |
| “Không có user thường gọi route admin” | Authorization negative test với principal đúng |
| “Feature đã tắt” | Feature flag runtime cho tất cả entrypoint và deployments |
| “Không dùng hàm bị lỗi” | Call graph, reflection/framework behavior, test phù hợp |
| “Dữ liệu được mã hóa nên không tác động” | Threat model, vị trí giải mã/keys và quyền service |
| “Rate limit giảm DoS” | Validation trước backend work, quota theo tenant, concurrency/cancellation |

Một thông tin cấu hình tự khai không đủ để hạ priority nếu **không có bằng chứng runtime** hoặc có đường bypass khả thi.

### 11.2. Không để kiểm soát bù thay bản vá vĩnh viễn

Ví dụ nếu cần giảm rủi ro khẩn cấp:
- Chặn route tại gateway hoặc tạm tắt tính năng.
- Rút quyền đặc biệt.
- Hạn chế mạng và egress.
- Giám sát exploit indicators.

Những việc đó có thể làm **mitigation ngắn hạn**. Vẫn phải có **remediation plan** và kiểm tra lại khi cập nhật phần mềm hoặc chính sách. Một WAF rule có thể không bao phủ tất cả payload/entrypoint.

## 12. Confidence khác severity và priority

Một tool có thể phân loại finding với:
- **Severity:** tác động ước lượng.
- **Confidence/precision:** độ chắc chắn của phát hiện.
- **Status:** chưa xác minh/đã xác minh/false positive.
- **Priority:** mức khẩn xử lý sau triage.

Ví dụ:
- ZAP báo **High risk, Low confidence**: có thể cần **triage nhanh** vì impact cao nhưng bằng chứng yếu; không tự cấp P0 remediation trước khi kiểm điều kiện.
- CodeQL báo **High precision** về đường dữ liệu: đáng tin hơn trong dạng pattern được mô hình hóa, nhưng chưa biết endpoint reachable production.
- Semgrep rule rất rộng báo **ERROR**: severity trong YAML rule có thể do người viết rule đặt, không thay CVSS.
- Manual test chứng minh BOLA trong staging: confidence cao cho test đó, nhưng phải kiểm image/feature/version tương ứng production.

### 12.1. “Chưa chắc chắn” không đồng nghĩa “ưu tiên thấp”

Nếu một finding **có khả năng gây tác động rất lớn**, nhưng chưa xác minh, có thể ưu tiên **điều tra ngay** thay vì ưu tiên **vá ngay**. Hai loại công việc khác nhau:
- **Verification priority:** bao lâu phải xác minh?
- **Remediation priority:** nếu xác nhận, bao lâu phải khắc phục?

Một báo cáo tốt có thể ghi `verify_by` trước khi ấn định `fix_by`. Không đưa một finding nghiêm trọng nhưng inconclusive vào backlog thấp một cách im lặng.

## 13. Từ phát hiện đến quyết định: một quy trình bảy bước

```mermaid
flowchart TD
    A["Finding SAST / DAST / SCA / manual"] --> B["B1: Provenance + scan coverage"]
    B --> C["B2: Đúng artifact và áp dụng?"]
    C --> D["B3: Confirm / FP / inconclusive"]
    D --> E["B4: CVSS vector + technical severity"]
    E --> F["B5: Exposure, impact, KEV/EPSS, compensating controls"]
    F --> G["B6: Priority + action + owner + due date"]
    G --> H["B7: Fix / mitigate / retest / close"]
```

1. **Nhận finding và kiểm nguồn:** tool/version, commit, target, rule, scanner errors và coverage.
2. **Xác định asset:** component/route/package/version đang triển khai và business owner.
3. **Xác minh tính đúng:** dữ liệu source–sink, request–response, principal/object, applicability.
4. **Đánh giá kỹ thuật:** CWE/CVE/CVSS version, vector và impact; nếu không đủ dữ kiện, ghi unknown.
5. **Đánh giá ngữ cảnh:** Internet exposure, tenant, data class, critical business, exploit activity, controls và blast radius.
6. **Quyết định ưu tiên hành động:** vá, mitigation, cô lập, xác minh thêm, thay thế dependency hoặc accept risk có owner.
7. **Kiểm sửa và đóng:** regression SAST/DAST, kiểm deployment mới, ghi bằng chứng và kiểm nguy cơ tái phát.

**Quy trình không bắt buộc tuần tự trong sự cố đang xảy ra**; containment có thể phải thực hiện song song với bước 2–5.

## 14. Định nghĩa mức P0–P3 theo chính sách nội bộ

Một tổ chức có thể xây chính sách như sau. **Các mức bên dưới chỉ là ví dụ đào tạo**, không phải thang điểm CVSS, tiêu chuẩn pháp lý hay SLA bắt buộc.

| Priority | Diễn giải | Ví dụ yếu tố quyết định | Hành động |
| --- | --- | --- | --- |
| **P0 — Khẩn cấp** | Đang có rủi ro nghiêm trọng đòi containment/incident response ngay | Bằng chứng khai thác ở production; lộ credential có thể gây chiếm quyền rộng; KEV áp dụng và đường public nguy hiểm | Kích hoạt on-call/incident, giảm phơi lộ và lên phương án vá |
| **P1 — Rất cao** | Cần ưu tiên trong kế hoạch phát hành gần nhất | Lỗ hổng xác nhận có tác động lớn trên dịch vụ quan trọng, Internet-reachable, exploitability đáng kể | Owner rõ, sửa/mitigate sớm, retest bắt buộc |
| **P2 — Cao/vừa theo backlog bảo mật** | Có rủi ro thực nhưng ít khẩn hơn P0/P1 | Tác động giới hạn hoặc điều kiện khai thác chặt, không có tín hiệu khai thác khẩn | Fix trong kế hoạch được duyệt, theo dõi controls |
| **P3 — Theo dõi/cải tiến** | Tác động thấp hoặc điều kiện áp dụng hạn chế có bằng chứng | Lỗi cấu hình không nhạy cảm, exposure thấp và control hiệu lực | Tạo backlog, review định kỳ |

Một số tổ chức còn dùng P4 hoặc tách riêng **INFO/ACCEPTED**. Quan trọng là quy tắc **có owner, nhất quán, được rà soát và phản ánh ngữ cảnh**.

### 14.1. Ví dụ SLA nội bộ — không phải mốc chuẩn

Để hiểu quy trình quản trị, có thể dùng ví dụ:

| Priority | Phản hồi | Mốc khắc phục mục tiêu minh họa |
| --- | --- | --- |
| P0 | Kích hoạt điều phối ngay | Containment trong ngày; patch theo kế hoạch sự cố |
| P1 | Owner nhận việc sớm | Trong vài ngày làm việc hoặc bản vá gần nhất |
| P2 | Triaged và lên lịch | Trong một hoặc vài sprint |
| P3 | Theo dõi backlog | Theo chu kỳ cải tiến/risk review |

Mốc thực phải do tổ chức phê duyệt dựa trên năng lực, rủi ro, loại hệ thống, nghĩa vụ hợp đồng và pháp luật áp dụng. Không dùng bảng này để biện minh trì hoãn một sự cố khai thác đang xảy ra.

### 14.2. Quy tắc “override” cần có lý do rõ ràng

Một score CVSS Medium có thể thành P0 nếu:
- Lỗi cho phép chỉnh sửa dữ liệu thanh toán quan trọng.
- Có bằng chứng khai thác hiện tại.
- Ảnh hưởng nhiều tenant.
- Không có control hoặc rollback đáng tin.

Một CVSS Critical có thể thành **not applicable** nếu:
- Component/version bị ảnh hưởng không nằm trong image deploy, được chứng minh bằng inventory.
- Route lỗi không tồn tại trong sản phẩm và dependency không được dùng trong đường đó.
- Advisory chỉ áp dụng cho feature không có và không thể bật trong hệ thống thực.

**Not applicable khác “P3 để khỏi sửa”**: phải ghi bằng chứng applicability. Nếu chỉ chưa rõ, không được tự đóng.

## 15. Một mô hình risk matrix minh họa

Nhiều tổ chức dùng ma trận **likelihood × impact** để ra quyết định. Nó hữu ích cho trao đổi nghiệp vụ, nhưng không được tự nhận là công thức CVSS.

| Likelihood (theo bằng chứng hiện có) | Impact thấp | Impact vừa | Impact cao |
| --- | --- | --- | --- |
| **Thấp** | Theo dõi | Backlog có owner | Điều tra/giảm rủi ro |
| **Trung bình** | Backlog | Ưu tiên xử lý | Sửa sớm |
| **Cao/đang bị khai thác** | Sửa sớm | Ưu tiên khẩn | Incident/containment |

**Không nhân số CVSS với EPSS để coi là risk score chuẩn.** CVSS không phải xác suất; EPSS không mô tả tác động; các thang điểm và phân phối khác nhau. Một công thức nội bộ nếu có phải:
- Được mô tả như **heuristic/decision support**.
- Được kiểm định trên dữ liệu và policy của tổ chức.
- Không che các điều kiện override như active exploitation hoặc safety risk.
- Giữ raw inputs để reviewer giải thích kết quả.
- Cho phép quyết định của owner với lý do và audit trail.

### 15.1. Khi thiếu dữ liệu

Nếu reachability, data sensitivity hoặc controls **chưa rõ**, chọn trạng thái `NEEDS_ASSESSMENT`. Không tự coi “unknown = low”. Đội có thể gán một **thời hạn xác minh ngắn** dựa trên mức tác động có thể có.

## 16. Ma trận bằng chứng tối thiểu cho mỗi finding

| Chiều thông tin | Trường nên có | Ví dụ dữ liệu test |
| --- | --- | --- |
| Identity | Finding ID, tool, rule ID, version | `SAST-2026-123` |
| Location | Repo path/line, route, API operation | `OrderController.java:87` |
| Artifact | Commit SHA, image digest, deployment | `build-xyz` |
| Technical | CWE, CVE nếu có, CVSS version/vector/score | `CWE-862`, CVSS unknown |
| Confidence | Confirmed/FP/inconclusive và lý do | Có regression test |
| Affected assets | Service, tenant, environment, owner | `orders-api`, tenant test |
| Exposure | Public, partner, internal, local | `public-api` |
| Preconditions | Auth role, feature flags, data state | Buyer, order A1 |
| Business impact | C/I/A, data class, blast radius | Có thể đọc đơn tenant khác |
| Threat | KEV/EPSS nếu là CVE, incident signals | `not-applicable-to-non-CVE` |
| Controls | WAF, authorization, mTLS, feature gating | Đã xác minh/chưa xác minh |
| Decision | P0–P3, verify/fix/mitigate/accept | P1 pending confirmation |
| Ownership | Team, due, status và exception | `team-orders` |
| Evidence | Sanitized request/response, trace, code path | Không chứa token thật |
| Closure | Fix commit, deployment, retest | DAST regression pass |

**Thông tin chưa biết phải được ghi “unknown”**, không để trống rồi suy ra an toàn.

## 17. Ưu tiên findings từ Semgrep

Semgrep thường phát hiện pattern hoặc đường mã theo các rule có độ tinh vi khác nhau. Rule metadata có thể mang:
- `id`.
- `severity` của Semgrep (ví dụ ERROR/WARNING/INFO theo cơ chế đang dùng).
- `metadata.cwe`, `owasp` hoặc tags nội bộ.
- Mức confidence nếu nhóm rule tự xây.
- Message và remediation guidance.

### 17.1. Ví dụ rule review Java

```yaml
rules:
  - id: training.spring.review-admin-only-authenticated
    languages: [java]
    severity: WARNING
    message: >-
      Review handler quản trị chỉ kiểm authentication.
      Xác minh permission cấp chức năng tại service/gateway.
    metadata:
      category: security
      cwe:
        - "CWE-862"
      triage_hints:
        - "Check function-level authorization"
        - "Confirm production entrypoint"
    patterns:
      - pattern: |
          @PostMapping(...)
          @PreAuthorize("isAuthenticated()")
          $RET $METHOD(...) {
            ...
          }
```

Rule **chỉ là heuristic cần review**, không phải detector BFLA tổng quát:
- Authorization có thể nằm ở `SecurityFilterChain`, service hoặc gateway.
- POST handler có thể hợp lệ cho mọi user đăng nhập.
- Annotation/order/style có thể làm pattern bỏ sót.
- Một route không dùng `@PostMapping` sẽ không match.
- Pattern không tự xác định business impact.

**Không chuyển `severity: WARNING` thành “CVSS Medium”**. Muốn ưu tiên, phải xem đường gọi thực, policy và asset.

### 17.2. Chuỗi triage Semgrep

1. Đọc rule ID và message; hiểu nó phát hiện cú pháp/dataflow gì.
2. Kiểm file, language và scanner scope đã đầy đủ.
3. Xác định handler/service có deploy không.
4. Đọc permission check ở các tầng khác.
5. Dùng test principal đủ/thiếu quyền trên sandbox khi được phép.
6. Xác định blast radius, asset, data class.
7. Ghi FP hoặc confirmed với code/DAST evidence.
8. Ra priority và thêm regression.
9. Không chỉ suppress để dashboard thành 0.

Semgrep **no finding** không bảo đảm không có lỗi; nếu scanner không nạp rule hoặc quét 0 file, đó là **analysis incomplete**.

## 18. Ưu tiên findings từ CodeQL

CodeQL có thể đưa ra **đường dữ liệu từ nguồn không tin cậy tới sink**, trường hợp query phù hợp có thể tăng độ tin cậy so với một pattern đơn. Nhưng đường mã có thể:
- Chỉ là đường lý thuyết chưa có runtime entrypoint.
- Có sanitizer/validation không được query nhận diện.
- Bị hạn chế bởi auth/feature flags.
- Không có trong image đang chạy.
- Dùng dữ liệu trong bối cảnh không nhạy cảm.

### 18.1. Severity trong CodeQL/SARIF

Một số query CodeQL cung cấp metadata như **security-severity**; SARIF có thể có `level`, `ruleId`, `message`, `locations` và đôi khi codeflow. **Không suy mọi giá trị numeric trông giống CVSS đều là một bản đánh giá CVSS vector đầy đủ.** Cần xem:
- Query documentation và công cụ/version.
- Có vector CVSS thực sự không?
- Severity dựa trên giả định nào?
- Bằng chứng source/sink và sanitizer?
- Source file/module đã extract đủ chưa?

SARIF `results: []` chỉ nói không có kết quả xuất ra trong run; có thể database build/query suite gặp vấn đề. **Scan integrity là điều kiện trước khi dùng score để ưu tiên**.

### 18.2. Một CodeQL finding có thể cần nâng hoặc hạ priority

Ví dụ một đường `user input → SQL sink`:
- Nếu chỉ nằm trong test fixture chưa deploy: **not applicable** cho production.
- Nếu từ unauthenticated public API tới query trên bảng khách hàng: có thể **P0/P1** khi xác nhận.
- Nếu parameterized query/sanitizer đã chặn đường tác động: có thể false positive.
- Nếu reachable chỉ qua admin role nội bộ: điều kiện khai thác khác; không tự gọi vô hại.

CodeQL cho biết **điểm cần xem**, không tự biết đầy đủ quy mô dữ liệu hoặc tenant.

## 19. Ưu tiên findings từ ZAP và DAST

ZAP có thể gắn **risk** (ví dụ High/Medium/Low/Informational) và **confidence** theo rule/scanner. Đây là metadata của **phát hiện runtime**, không tự đồng nhất với CVSS Base.

### 19.1. Chỉ khi request đã đến đúng logic thì bằng chứng mới có giá trị

Một ZAP finding XSS hoặc SQL injection cần kiểm:
- Request gửi tới host, route và method nào?
- Scanner có dùng principal đúng?
- Có bị redirect tới login hoặc chặn CSRF trước handler không?
- Response có phản ánh chính xác dấu hiệu hay chỉ echo text vô hại?
- Có điều kiện dữ liệu/encoding nào làm kết luận thay đổi?
- Có cần thêm test chuyên biệt với owner approval không?
- Endpoint có ảnh hưởng production hoặc sandbox?

### 19.2. Ví dụ risk và confidence không cùng thứ tự

| Finding | Risk trong scanner | Confidence | Trọng tâm triage |
| --- | --- | --- | --- |
| Cookie theme thiếu `HttpOnly` | Có thể Low/Medium theo rule | High về thiếu flag | Có phải credential không? |
| Response phản chiếu chuỗi test | Có thể Medium | Low/Medium | Có vào executable context không? |
| BOLA được xác nhận qua hai tài khoản test | Có thể không được ZAP tự phát hiện | High theo test manual | Data scope, tenant blast radius |
| Header thiếu CSP | Có thể Medium | High về header | XSS sinks, bối cảnh trang, policy |
| API export thiếu quyền | Có thể có finding manual | High nếu test chứng minh | Tác động data exfiltration |

**Không chấm CVSS từ chỉ một ZAP risk level**. Trước tiên xác minh khả năng tác động và phạm vi.

### 19.3. DAST không có alert không làm giảm priority của lỗi đã xác nhận từ source

Ví dụ CodeQL xác nhận đường code nghiêm trọng, nhưng ZAP không phát hiện vì:
- Scanner chưa login.
- Endpoint không được crawl.
- Rule không hỗ trợ payload/bối cảnh.
- WAF đang chặn các request scanner nhưng đường khác còn.
- Tính năng chưa bật trên staging nhưng đã bật production.

Đây là **coverage issue**, không phải chứng cứ phủ định finding CodeQL.

## 20. SAST và DAST bổ sung nhau trong quyết định

```mermaid
flowchart LR
    S["SAST: Semgrep / CodeQL"] --> T["Triage: source/sink và code guards"]
    D["DAST: ZAP + tests có kiểm soát"] --> T
    C["CVE/SBOM/advisories"] --> T
    T --> A["Applicability + confidence"]
    A --> R["CVSS + asset context + threat evidence"]
    R --> P["Priority P0–P3 / verify now"]
    P --> F["Fix / mitigate / accept / defer có owner"]
    F --> V["Regression + deploy + retest"]
```

Ví dụ:
- SAST nhận diện `@PreAuthorize("isAuthenticated()")` ở export.
- DAST dùng tài khoản giả không có `REPORT_EXPORT` gọi route trong staging được phê duyệt.
- Nếu dữ liệu giả được xuất trái policy, có **bằng chứng BFLA**.
- Khi đó priority dựa vào dữ liệu production, exposure, tenant scope và blast radius.
- Fix tại service/gateway, thêm regression, triển khai đúng image và test lại.
- Không tự ép finding thành CVE hay lấy severity của scanner làm CVSS.

## 21. Tránh ưu tiên sai vì không hiểu SAST/DAST coverage

Một report rỗng **không đồng nghĩa các lỗ hổng đã được loại bỏ**.

| Vấn đề | Hệ quả đối với ưu tiên |
| --- | --- |
| Semgrep 0 files scanned | Không dùng “0 new finding” để hạ rủi ro |
| CodeQL database không extract module auth | Những vấn đề auth trong module vẫn chưa được kiểm |
| ZAP chỉ thấy public login | Không suy private API không có BOLA |
| Report bị severity filter/suppression | Visible 0 không bằng raw 0 |
| Scan staging image cũ | Không dùng kết quả để đóng finding ở release mới |
| DAST bị 403 do CSRF | Không nói function authorization đã pass |
| Tools có findings nhưng job timeout | Phải triage findings đã thấy, đồng thời ghi scan partial |

**Analysis integrity gate** là một phần của quy trình ưu tiên: nếu scanner không chạy đúng, cần ưu tiên **khắc phục độ bao phủ**, không hạ priority của các findings khác.

## 22. Ma trận tình huống: cùng CVSS, khác thứ tự

Giả sử ba vấn đề đều được các nguồn kỹ thuật đánh giá cao, nhưng khác bối cảnh:

| Trường hợp | Thông tin kỹ thuật | Bối cảnh ứng dụng | Quyết định minh họa |
| --- | --- | --- | --- |
| A | CVE có CVSS Critical | Phiên bản ảnh hưởng không nằm trong image đang chạy | **Not applicable** sau khi xác minh inventory |
| B | CVE có CVSS Critical | Component đang chạy ở API public, KEV applicable, không có mitigation | **P0/P1**, đánh giá containment ngay |
| C | CVE có CVSS Critical | Component hiện diện nhưng tính năng nguy hiểm bị tắt có bằng chứng, chỉ trên sandbox | **Needs assessment / thấp hơn** tùy policy, vẫn theo dõi |
| D | BOLA chưa có CVSS | User có thể đọc đơn tenant khác ở production | **P0/P1** nếu dữ liệu và phạm vi nghiêm trọng |
| E | XSS scanner Medium | Chỉ phản chiếu chuỗi trong JSON an toàn, không executable | **False positive** nếu được xác minh |
| F | SQL pattern SAST High | Path thật tới DB chứa dữ liệu tài chính, public và không được parameterize | **P0/P1** sau xác minh, dù tool không có CVSS |

Bảng này **không tự tạo score** cho từng tình huống. Mục tiêu là nhận ra **context và evidence thay đổi hành động**.

## 23. Sự khác biệt giữa xác minh, giảm thiểu và sửa triệt để

| Hành động | Ý nghĩa | Điều cần kiểm |
| --- | --- | --- |
| **Verify** | Xác định lỗ hổng có thật/applicable | Không làm hại dữ liệu hoặc availability |
| **Contain** | Ngăn đường khai thác khẩn cấp | Chặn đúng entrypoint và không phá luồng hợp lệ ngoài dự kiến |
| **Mitigate** | Giảm khả năng/tác động khai thác | Control thật hoạt động, có owner và thời hạn |
| **Remediate** | Sửa nguyên nhân gốc | Regression tests, deploy đúng revision |
| **Monitor** | Theo dõi dấu hiệu khai thác và biến động | Alert chính xác, log đã che, ownership |
| **Accept risk** | Tổ chức chấp nhận rủi ro còn lại theo policy | Người phê duyệt có thẩm quyền, lý do, review date |
| **Close FP/NA** | Đóng finding không phù hợp/không đúng | Evidence đủ, không chỉ comment “won't fix” |

### 23.1. Ví dụ containment cho API export thiếu quyền

Khi phát hiện một API export dữ liệu nhạy cảm cho principal không có permission:
1. Xác nhận đường sai trên test fixture hoặc bằng chứng có sẵn.
2. Nếu có dấu hiệu khai thác thực, kích hoạt incident response.
3. Có thể tạm **disable operation hoặc siết gateway** theo phê duyệt.
4. Sửa **authorization trước side effect** ở service boundary.
5. Test role thiếu/đủ quyền và object/tenant.
6. Đảm bảo mọi entrypoint gọi cùng chức năng dùng policy.
7. Xác minh bản vá đã deploy và không có đường bypass tương đương.
8. Thu hồi artifact/export job trái quyền nếu cần theo runbook.

**Không cần tự xuất dữ liệu thật** để chứng minh finding.

## 24. Kết hợp nhiều findings thành root cause

Một lỗi có thể tạo nhiều cảnh báo:
- Semgrep báo 8 chỗ nối chuỗi SQL.
- CodeQL báo 4 dataflow paths.
- ZAP cho 2 request nghi vấn.
- Pen-test chỉ ra một query builder chung.

Nếu tất cả cùng xuất phát từ một hàm `buildUnsafeSql()`, có thể ưu tiên **sửa root cause** trước rồi kiểm các entrypoint.

Nhưng **không gộp mọi finding cùng CWE thành một bug**. Có thể có:
- Những sink khác nhau.
- Permission/tenant khác nhau.
- Dependency/version khác nhau.
- Một phần đã được vá, phần khác chưa.
- Hai routes có blast radius khác nhau.

### 24.1. Cách nhóm có kiểm soát

Một group có thể dựa vào:
- Source root cause và commit.
- Thư viện hoặc policy chung.
- Dataflow source→sink.
- Service và các entrypoint tương ứng.
- Nguyên nhân cấu hình chung.
- Bản vá dự kiến cùng thay đổi.

Ghi **child findings** và evidence của từng route để regression tests không bỏ sót. Group giúp phân bổ công việc, **không dùng để che các tác động riêng**.

## 25. Fix feasibility và priority không đồng nghĩa

Một bản vá dễ làm không tự làm finding thành P0. Ngược lại, một lỗi cần thay kiến trúc không được hạ priority chỉ vì khó sửa.

Có thể tách:
- **Risk-based priority:** cần xử lý gấp đến đâu?
- **Delivery sequencing:** nhóm có thể hoàn thành việc nào trước?
- **Mitigation sequencing:** nếu chưa thể sửa triệt để, dùng kiểm soát tạm nào?
- **Resource allocation:** team nào và dependency nào cần phối hợp?

Ví dụ lỗi authorization P0 mất hai sprint để sửa kiến trúc:
- Có thể tạm tắt chức năng trong ngày.
- Giới hạn network/role và giám sát.
- Phân giai đoạn sửa service boundary.
- Giữ P0 tới khi giảm rủi ro ở mức policy chấp nhận, rồi đánh giá lại **có bằng chứng**.

**Không tự kéo SLA chỉ bằng chuyển label P0 thành P3.**

## 26. Risk acceptance phải có owner và ngày xem lại

Một exception nên ghi:
- Finding/CVE, asset, version và tính áp dụng.
- Severity kỹ thuật và priority hiện tại.
- Lý do chưa sửa và tác động nếu xảy ra.
- Kiểm soát bù được xác minh.
- Người quyết định có quyền chấp nhận rủi ro.
- Thời hạn hết hiệu lực hoặc review trigger.
- Điều kiện kích hoạt đánh giá lại: exploit mới, KEV, EPSS tăng, exposure thay đổi, incident.
- Kế hoạch thay thế hoặc fix dài hạn.
- Bằng chứng và phê duyệt.

### 26.1. Không dùng “risk accepted” để ẩn điểm yếu

Một finding được chấp nhận rủi ro **vẫn là tồn tại**. Báo cáo nên phân biệt:
- **Open confirmed**.
- **Mitigated but unpatched**.
- **Accepted until date**.
- **Remediated and verified**.
- **False positive**.
- **Not applicable**.

Đối với một số vấn đề, nghĩa vụ hợp đồng/quy định có thể không cho phép chấp nhận rủi ro chỉ bằng phê duyệt nội bộ. Cần theo policy và tư vấn chuyên môn khi áp dụng.

## 27. Một mẫu hồ sơ triage đầy đủ

```yaml
# Mẫu báo cáo nội bộ, KHÔNG phải schema chuẩn của CVSS/SARIF/ZAP.
finding:
  id: "AUTHZ-ORDER-2026-005"
  title: "Buyer có thể đọc đơn của tenant khác"
  detection:
    sources:
      - "CodeQL review"
      - "authorized API regression"
    tool_versions: "record-from-run"
    scanner_coverage: "verified-for-tested-operation"
  source:
    path: "src/main/java/.../OrderService.java"
    sink: "readOrderById"
  runtime:
    environment: "isolated-staging"
    deployment_revision: "record-actual-image-digest"
    route: "GET /api/orders/{id}"
    principal_alias: "buyer-a-test"
    object_alias: "order-b-test"
  classification:
    cwe: "CWE-639"
    cve: null
    cvss:
      version: null
      type: null
      score: null
      vector: null
      rationale: "not formally assessed"
    scanner_severity: "record-original-label"
    confidence: "confirmed-in-test-scope"
  context:
    affected_service: "orders-api"
    owner_team: "orders-team"
    exposure: "internet-facing-authenticated"
    auth_required: true
    tenant_boundary_crossed: true
    data_classification: "customer-order-data"
    business_criticality: "high"
    blast_radius: "needs-production-scope-verification"
    exploitation_observed: "unknown"
    compensating_controls: "none-verified"
  priority:
    level: "P1"
    rationale: "confirmed cross-tenant read in approved test"
    verify_production_applicability: true
    immediate_action: "review containment and access controls"
    fix_due: "set-under-approved-policy"
    accountable_owner: "orders-team"
  evidence:
    redacted_request_response: "attach-securely"
    regression_test: "buyer-a-cannot-read-order-b"
    production_customer_data_used: false
  closure:
    status: "OPEN"
    remediation_commit: null
    deployment_verified: false
    retest: "pending"
```

**Mọi dữ liệu mẫu được ghi giả định**. Đừng sao chép `confidence: confirmed`, `P1` hoặc `exposure: internet-facing` sang một finding thật nếu chưa có bằng chứng tương ứng.

### 27.1. Vì sao ghi CVSS null là chấp nhận được?

BOLA trong API riêng của ứng dụng thường không có CVE và có thể chưa có đánh giá CVSS chính thức. Nếu tự gán số mà không có vector và phương pháp, ta tạo **độ chính xác giả**. Vẫn có thể xử lý ngay dựa trên:
- Bằng chứng tác động trái quyền.
- Tenant/data sensitivity.
- Exposure.
- Blast radius.
- Threat signals.
- Chính sách ứng phó rủi ro.

Một score có thể được chấm sau đó nếu tổ chức cần và có đủ dữ kiện; **không trì hoãn containment chỉ vì thiếu con số**.

## 28. Đọc dữ liệu CVSS trong SBOM/SCA mà không tạo false precision

Một lỗ hổng dependency có thể được nguồn dữ liệu đính kèm:
- CVE ID, description.
- Affected version range.
- Fixed version hoặc mitigation.
- CVSS v3.1 Base và/hoặc v4.0.
- EPSS theo ngày nếu nguồn có.
- KEV membership.
- Exploit/advisory links.
- Package name, ecosystem và installed version.

Để ưu tiên cần thêm **runtime applicability**:
- Image nào đang chạy package?
- Có transitive dependency hay duplicate version không?
- Module có được load khi chạy không?
- Đường dễ bị ảnh hưởng có được dùng không?
- Package thuộc build/test-only hay runtime?
- Có nhiều deployment với version khác nhau không?
- Bản vá có tương thích và có regression không?
- Có kiểm soát bù nào đã xác minh?

### 28.1. Không hạ ưu tiên chỉ vì “dependency không gọi trực tiếp”

Framework có thể gọi library thông qua reflection, hooks, deserialization hoặc auto-configuration. **Không tìm thấy callsite đơn giản chưa đủ chứng minh unreachable**.

### 28.2. Không tự nâng mọi transitive CVE thành P0

Nếu package tồn tại nhưng không có điều kiện bị ảnh hưởng, đội cần phân tích **affectedness**. Có thể ưu tiên xác minh nhanh rồi điều chỉnh theo chứng cứ; không làm production update đột ngột gây availability risk chỉ vì một dòng advisory.

## 29. Bài tập Python: mô phỏng quy tắc priority minh bạch

Đoạn mã sau là **mô hình đào tạo thuần dữ liệu**, không gọi mạng, không đọc KEV/EPSS, không chạy exploit. Nó minh họa **override có bằng chứng, trạng thái unknown và lựa chọn priority**; **không phải CVSS calculator, risk model chuẩn hoặc chính sách production**.

```python
# training_priority_triage.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class Finding:
    identified: bool
    confirmed: bool
    false_positive: bool
    applicable: Optional[bool]
    exploited_in_our_environment: bool
    known_exploited_cve: bool
    reachable: Optional[bool]
    internet_exposed: bool
    business_critical: bool
    high_impact: bool
    verified_compensating_control: bool
    cvss_base: Optional[float]


def decide(f: Finding) -> str:
    # Các nhãn đều do bài học đặt để minh họa policy, không phải CVSS.
    if not f.identified:
        return "NEEDS_ASSESSMENT"
    if f.false_positive:
        return "FALSE_POSITIVE"
    if f.applicable is False:
        return "NOT_APPLICABLE"

    # Quan sát khai thác tại môi trường thật là tín hiệu ứng phó khẩn,
    # kể cả khi chưa hoàn tất việc chấm điểm.
    if f.exploited_in_our_environment:
        return "P0_INCIDENT_RESPONSE"

    if (
        not f.confirmed
        or f.applicable is None
        or f.reachable is None
    ):
        return "VERIFY_URGENTLY"

    # Ví dụ áp ưu tiên KEV cho CVE có thật trên component reachable.
    if f.known_exploited_cve and f.reachable:
        return "P0" if f.business_critical else "P1"

    # Các rule sau hoàn toàn là heuristic đào tạo:
    if f.reachable and f.internet_exposed and f.high_impact:
        if not f.verified_compensating_control:
            return "P1"

    if f.reachable and f.high_impact:
        return "P2"

    # Một số CVSS score có thể cao, nhưng khi impact chưa xác minh
    # hoặc component unreachable, vẫn cần đánh giá thêm ngữ cảnh.
    if f.cvss_base is not None and f.cvss_base >= 9.0:
        return "REVIEW_CRITICAL_SCORE_CONTEXT"

    return "P3_OR_REVIEW"


def example(**overrides) -> Finding:
    params = {
        "identified": True,
        "confirmed": True,
        "false_positive": False,
        "applicable": True,
        "exploited_in_our_environment": False,
        "known_exploited_cve": False,
        "reachable": True,
        "internet_exposed": True,
        "business_critical": True,
        "high_impact": True,
        "verified_compensating_control": False,
        "cvss_base": None,
    }
    params.update(overrides)
    return Finding(**params)


class PriorityDecisionTests(unittest.TestCase):
    def test_confirmed_public_high_impact(self):
        self.assertEqual(decide(example()), "P1")

    def test_actual_exploitation_triggers_incident(self):
        self.assertEqual(
            decide(example(exploited_in_our_environment=True)),
            "P0_INCIDENT_RESPONSE",
        )

    def test_false_positive_not_prioritized_as_vulnerability(self):
        self.assertEqual(
            decide(example(false_positive=True)),
            "FALSE_POSITIVE",
        )

    def test_non_applicable_cve(self):
        self.assertEqual(
            decide(example(applicable=False)),
            "NOT_APPLICABLE",
        )

    def test_unknown_applicability_requires_verification(self):
        self.assertEqual(
            decide(example(applicable=None)),
            "VERIFY_URGENTLY",
        )

    def test_unconfirmed_high_impact_requires_verification(self):
        self.assertEqual(
            decide(example(confirmed=False)),
            "VERIFY_URGENTLY",
        )

    def test_known_exploited_reachable_critical_asset(self):
        self.assertEqual(
            decide(example(known_exploited_cve=True)),
            "P0",
        )

    def test_known_exploited_on_noncritical_asset(self):
        self.assertEqual(
            decide(example(
                known_exploited_cve=True,
                business_critical=False,
            )),
            "P1",
        )

    def test_verified_control_can_change_path(self):
        self.assertEqual(
            decide(example(verified_compensating_control=True)),
            "P2",
        )

    def test_internal_high_impact_still_needs_fix(self):
        self.assertEqual(
            decide(example(internet_exposed=False)),
            "P2",
        )

    def test_cvss_critical_alone_not_automatic_p0(self):
        f = example(
            reachable=False,
            high_impact=False,
            business_critical=False,
            cvss_base=9.8,
        )
        self.assertEqual(
            decide(f), "REVIEW_CRITICAL_SCORE_CONTEXT"
        )

    def test_low_impact_is_not_auto_emergency(self):
        self.assertEqual(
            decide(example(high_impact=False)), "P3_OR_REVIEW"
        )


if __name__ == "__main__":
    unittest.main()
```

Nếu người học lưu file trong lab riêng có thể chạy:

```bash
python -m unittest -v training_priority_triage
```

**Bước soạn bài không chạy mã.** Đây là bài tập về **tính minh bạch của decision policy**, không phải thang điểm có thể triển khai trực tiếp. Phần kiểm soát bù và KEV trong mô hình cũng đã được **giản lược mạnh**; một control chỉ có hiệu quả nếu được xác minh, và một CVE không áp dụng thì không mặc nhiên thành P0.

### 29.1. Những giới hạn của mô hình

- Không tính CVSS Base/Threat/Environmental bằng công thức chuẩn.
- Không tải EPSS/KEV hay threat intel mới.
- Không có lịch deadline hoặc response ownership.
- Không mô hình hóa nhiều asset/deployments.
- Không đánh giá blast radius, data classification hoặc safety bằng thang đầy đủ.
- Không phân biệt remediation effort và risk treatment ngoài một nhãn.
- Không biết các quy định/nghĩa vụ của từng sản phẩm.
- Không chứng minh một mitigation có thể bị bypass.
- Không thay phê duyệt bởi security owner.

Một hệ thống production phải dùng **policy được phê duyệt**, có audit trail và kiểm định lại theo dữ liệu vận hành.

## 30. Các tình huống thường gặp khi ưu tiên

### Tình huống A — CVSS 9.8 nhưng không có package trong image

SCA báo CVE Critical từ lockfile; image production đã loại package này trước khi build.

**Phân tích:** Kiểm SBOM/runtime artifact và deployment. Nếu xác nhận không có component, ghi **not applicable** cho image đó. Không dùng lockfile cũ làm bằng chứng ảnh hưởng production.

### Tình huống B — CVSS 9.8, package hiện diện và được khai thác ngoài thực tế

CVE nằm trong KEV, ứng dụng public dùng chức năng bị ảnh hưởng, chưa có patch hoặc mitigation đáng tin.

**Phân tích:** Ưu tiên khẩn theo chính sách P0/P1, containment/patch, kiểm exposure, theo dõi indicators. Không cần tự chạy exploit lên production.

### Tình huống C — BOLA không có CVE

Buyer A có thể dùng API đọc đơn của tenant B trong một test được phê duyệt.

**Phân tích:** Đây là finding ứng dụng riêng, không có CVE vẫn có thể rất nghiêm trọng. Cần xem dữ liệu khách hàng, số tenant, mức public và scope bị ảnh hưởng.

### Tình huống D — ZAP High nhưng confidence thấp

Scanner nghi SQL injection vì phản hồi lỗi, nhưng response không khác khi dùng control.

**Phân tích:** Verification ưu tiên cao nếu impact tiềm năng cao; không tự gọi confirmed. Dùng code review/SAST và phép kiểm không phá hoại theo phạm vi.

### Tình huống E — Semgrep WARNING trên API admin

Rule thấy `@PreAuthorize("isAuthenticated()")`, nhưng service gọi `requirePermission("USER_ADMIN_CREATE")` bắt buộc.

**Phân tích:** Nếu kiểm chứng mọi đường gọi đều áp quyền, có thể false positive của heuristic rule. Ghi bằng chứng; không chỉ nhìn annotation.

### Tình huống F — CodeQL dataflow nhưng service không deploy

Một test-only module chứa đường dữ liệu không an toàn, không có trong runtime image.

**Phân tích:** Phân loại theo scope phát hành; vẫn có thể sửa test utilities, nhưng không tự gán rủi ro production bằng route không tồn tại.

### Tình huống G — Không public nhưng liên quan IAM

Một endpoint nội bộ có quyền cấp token/cập nhật role cho nhiều service.

**Phân tích:** Asset criticality và blast radius lớn, cần ưu tiên; không tự hạ xuống P3 chỉ vì VPN/internal.

### Tình huống H — EPSS percentile cao

EPSS percentile của CVE nằm trong nhóm cao, nhưng probability rất khác một con số phần trăm lớn.

**Phân tích:** Dùng **cả score và percentile, cùng ngày**; không đọc percentile thành xác suất khai thác. Kết hợp KEV và exposure thực.

### Tình huống I — Không có trong KEV

Một lỗi SQL injection app-specific được xác nhận trong API public.

**Phân tích:** KEV chỉ liệt kê một tập CVE có bằng chứng khai thác; không có nghĩa lỗi chưa được công bố hay không nguy hiểm. Không hạ priority vì KEV không có entry.

### Tình huống J — WAF được khai báo, chưa có bằng chứng

Đội vận hành nói WAF ngăn mọi payload.

**Phân tích:** Cần kiểm rule thực thi, scope và đường bypass, không mặc định control hiệu quả. Không dùng marketing claim để hạ priority.

### Tình huống K — Đã có hotfix nhưng staging chưa deploy

Source đã sửa lỗi phân quyền, CI SAST pass; DAST vẫn thử image cũ.

**Phân tích:** Không đóng finding cho runtime. Kiểm artifact/revision rồi retest.

### Tình huống L — Nhiều findings chung root cause

Semgrep 10 alerts, CodeQL 3 paths và DAST 2 routes cùng gọi một unsafe SQL builder.

**Phân tích:** Có thể nhóm một remediation root cause nhưng giữ mapping các entrypoint và regression tests riêng.

### Tình huống M — CVSS v3.1 và v4.0 khác điểm

Hai nguồn cung cấp score/version khác nhau cho cùng CVE.

**Phân tích:** Giữ version, vector, nguồn, loại score; phân tích metric khác biệt. Không lấy trung bình hoặc chọn điểm thấp để giảm deadline.

### Tình huống N — Severity Medium nhưng đang bị khai thác

Một lỗi cấu hình mức Medium theo scanner đang bị lạm dụng để thay đổi dữ liệu khách hàng.

**Phân tích:** Bằng chứng khai thác thực đòi incident/containment; priority có thể P0 dù scanner không ghi Critical.

### Tình huống O — False positive do JSON reflection

ZAP thấy chuỗi test phản chiếu trong JSON với content type phù hợp, không có executable HTML/JS context theo môi trường kiểm.

**Phân tích:** Cần kiểm ngữ cảnh render và consumer, không đóng false positive chỉ vì “JSON”. Nếu được xác minh không thể khai thác theo mô hình, ghi FP và bằng chứng.

### Tình huống P — CVE chỉ ảnh hưởng tính năng tắt

Một advisory yêu cầu một feature cụ thể, không được bật trong deployment hiện tại.

**Phân tích:** Xác minh feature flags, library behavior và mọi entrypoint. Có thể giảm priority hoặc not applicable với evidence; theo dõi khi feature được bật.

### Tình huống Q — Scanner báo 0 findings ở một module quan trọng

CodeQL database không trích xuất module auth; team muốn dùng report sạch để giảm backlog.

**Phân tích:** Đây là coverage failure, không là finding remediation success. Sửa extraction và quét lại.

### Tình huống R — Finding chưa xác minh nhưng tác động tiềm năng rất lớn

Một source-to-sink path gợi ý rò secret trong CI/CD, chưa có phép thử runtime.

**Phân tích:** Đặt **verification priority cao**, xem logs/secrets và containment theo policy; không cần chủ động xuất secret để chứng minh.

### Tình huống S — Risk acceptance không có ngày hết hạn

Một lỗi export được chấp nhận rủi ro “tạm thời” nhưng không owner hay review date.

**Phân tích:** Đây không phải một exception quản trị tốt. Cần owner, reason, control evidence, expiry và re-evaluation triggers.

### Tình huống T — API có auth nhưng thiếu tenant guard

Authenticated user chỉ đọc được dữ liệu nếu biết ID; scanner giảm severity vì phải đăng nhập.

**Phân tích:** PR:L hoặc yêu cầu auth không tự làm BOLA vô hại. Xem số lượng users, khả năng biết ID và dữ liệu cross-tenant; ưu tiên dựa trên impact thực.

## 31. Tích hợp ưu tiên vào CI/CD

Một pipeline không nên “tính P0 từ CVSS rồi fail build” mà bỏ qua applicability và scan integrity. Có thể chia thành các cổng:

```mermaid
flowchart TD
    A["PR / build"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Scan integrity: rules/source/execution OK?"]
    C -- "Không" --> X["ANALYSIS_INCOMPLETE"]
    C -- "Có" --> D["Findings + CVE/SCA/advisory data"]
    D --> E["Triage: confirm + applicability + context"]
    E --> F{"Có khai thác/threat critical?"}
    F -- "Có" --> G["Incident / urgent mitigation"]
    F -- "Không" --> H["Priority policy + owner + due"]
    G --> I["Fix + regression + deploy"]
    H --> I
    I --> J["DAST ZAP/API tests có kiểm soát"]
    J --> K["Verify asset/revision + close"]
```

### 31.1. Các gate khác nhau

| Gate | Mục tiêu | Failure minh họa |
| --- | --- | --- |
| **Scan integrity** | Quét đúng scope/rule và hoàn tất | Semgrep 0 files, CodeQL extract thiếu module |
| **Finding confirmation** | Có bằng chứng điểm yếu/applicability | Route không có, false positive |
| **Priority policy** | Rủi ro nào cần block/mitigate theo deadline | Applicable KEV/public critical asset |
| **Regression security** | Bản sửa có ngăn đường lỗi không | Buyer vẫn đọc được object tenant khác |
| **Deployment verification** | Build/deploy đúng revision được retest | ZAP chạy image cũ |

Không phải mọi finding mới đều cần block PR tự động; nhưng **scanner failure** không được biến thành report `0 findings`. Findings đã xác minh/được phê duyệt mitigation phải có traceability tới issue và owner.

### 31.2. Có nên fail build theo CVSS threshold?

Một ngưỡng CVSS có thể là **tín hiệu sơ bộ**, đặc biệt với CVE có score nguồn. Nhưng **không đủ** khi:
- Dependency không được deploy.
- Source finding chưa có CVSS.
- Có exploit đang diễn ra ở lỗi điểm thấp.
- Một điểm cao ảnh hưởng phần không nhạy cảm và có control xác minh.
- SCA report có false positives hoặc thiếu data.
- CVSS của vendor và NVD khác phiên bản/vector.
- Build production và scan artifact khác nhau.

Nếu tổ chức đặt ngưỡng, nên có **applicability check, exception policy và manual triage** cho trường hợp có tác động lớn; không viết “CVSS <7 nghĩa chắc chắn cho qua”.

## 32. Đề xuất YAML workflow nội bộ cho prioritization

```yaml
# Mô tả thiết kế; KHÔNG phải YAML chạy trực tiếp của ZAP/GitHub Actions.
vulnerability_prioritization:
  preconditions:
    scan_integrity: required
    source_revision_matches_release: required
    deployment_inventory: required
    business_owner_known: required

  technical_inputs:
    cwe: optional
    cve: optional
    cvss:
      version_and_vector: required_if_score_claimed
      base_threat_environmental: distinguish
      score_source: required
    scanner:
      tool_version_and_rule_id: required
      severity_and_confidence: keep_raw

  contextual_inputs:
    applicability: verified_or_unknown
    exposure: required
    business_criticality: required
    data_classification: required
    object_and_tenant_scope: required_if_relevant
    exploitation_observed: required
    kev_and_epss: evaluate_for_cves_when_available
    compensating_controls: evidence_required

  decisions:
    actual_exploitation: incident_response
    unknown_applicability: verify_with_deadline
    confirmed_high_risk: prioritize_per_policy
    not_applicable: close_with_evidence
    false_positive: close_with_evidence
    partial_scan: analysis_incomplete

  ownership:
    remediation_owner: required
    due_date: required_for_open_findings
    risk_acceptance:
      approver: required
      justification: required
      expiry_and_review_trigger: required

  closure:
    source_regression: required
    runtime_retest_if_relevant: required
    deployment_revision_verified: required
    evidence_redacted: true
```

Các trường ở trên là **yêu cầu nội bộ**. Chúng chỉ thực thi nếu được ánh xạ thành ticket workflow, data ingestion và CI checks có nguồn dữ liệu thật. Không tự coi file cấu hình mô tả này đã biến một risk decision thành tự động đúng.

## 33. Đo kết quả của quá trình ưu tiên

Một dashboard hiệu quả nên có ít nhất:

| Chỉ số | Mục đích | Cạm bẫy |
| --- | --- | --- |
| Open confirmed findings theo P0–P3 | Theo dõi backlog theo rủi ro | Chỉ đúng nếu triage đầy đủ |
| Time to triage | Tốc độ xác minh | Đừng ép đóng FP cho nhanh |
| Time to mitigation | Tốc độ giảm exposure | Phải xác minh control đã hoạt động |
| Time to remediation | Tốc độ sửa root cause | Không tính patch chưa deploy là fixed |
| Overdue by owner | Phát hiện trách nhiệm chưa xử lý | SLA cần phù hợp policy |
| Applicable KEV count | Ưu tiên những CVE có bằng chứng khai thác | Phải kiểm installed version/feature |
| EPSS distribution/date | Tín hiệu exploit likelihood theo ngày | Không so percentile với probability |
| Vulnerable Internet assets | Blast radius và exposure | Inventory phải cập nhật |
| Coverage gaps | Bộ phận chưa được scanner kiểm | 0 alerts khi không scan là nguy hiểm |
| FP/NA with rationale | Chất lượng triage | Không coi FP tăng là tốt mặc định |
| Retest passed on deployed version | Xác nhận khắc phục | Test phải đúng route/role/image |
| Risk acceptances expiring | Ngăn ngoại lệ không thời hạn | Cần owner và review date |

### 33.1. Không tối ưu “giảm số finding” bằng cách bỏ kiểm

Một nhóm có thể có dashboard ít findings vì:
- Tắt rules.
- Bỏ module khỏi scan.
- Chỉ hiển thị high severity.
- Đọc SARIF lỗi thành danh sách rỗng.
- Không đăng nhập được trong ZAP.
- Đóng FP không có evidence.

Vì vậy dashboard **phải hiển thị cả scan health và coverage** bên cạnh số findings. **Số 0 không đủ** để chứng minh đã giảm rủi ro.

## 34. Bài thực hành: xếp thứ tự bốn finding

Giả sử một hệ thống đặt hàng có:
- API public `orders-api`.
- Trang admin chỉ qua VPN, nhưng có quyền sửa user roles.
- Worker tạo PDF/email.
- Một thư viện Java cũ ở lockfile, chưa biết image production có dùng không.

### 34.1. Thông tin

| Finding | Kỹ thuật | Ngữ cảnh | Điều chưa rõ |
| --- | --- | --- | --- |
| F1 | SCA CVE có Base CVSS Critical | Package được phát hiện ở lockfile | Có trong runtime image và reachable không? |
| F2 | BOLA tại `GET /orders/{id}`, không có CVE | Đã xác minh trong staging với hai user, API public | Quy mô production bị ảnh hưởng |
| F3 | Semgrep warning cho admin role update | Có `@PreAuthorize` ở controller | Service/gateway có guard khác không? |
| F4 | ZAP Low cho cookie `theme` không HttpOnly | Cookie chỉ chọn giao diện, JS cần đọc | Có nhầm session cookie không? |

### 34.2. Câu hỏi người học

1. Finding nào cần **verification priority** cao ngay, và vì sao?
2. Có thể xếp F1 là P0 chỉ vì CVSS Critical không?
3. F2 có thể cần P1 dù không có CVSS không?
4. F3 nên được xác minh qua những lớp nào?
5. Điều gì làm F4 thành FP về rủi ro phiên đăng nhập?
6. Cần thêm thông tin gì để phân biệt F1 “applicable”, “not applicable” và “unknown”?
7. Nếu production có bằng chứng F2 đã bị khai thác, phải thay đổi quy trình gì?
8. Làm sao giảm số tickets trùng nhau mà không che các entrypoint?
9. Một PR sửa F2 cần những regression tests gì?
10. Trong báo cáo cuối, làm sao mô tả F1 chưa xác minh mà không lạc quan giả?

### 34.3. Gợi ý đáp án

1. F2 đã có bằng chứng BOLA cần xử lý sớm; F1 cần xác minh applicability nhanh; F3 cần tìm guard thực; F4 cần phân biệt loại cookie.
2. Không. CVSS Critical không tự chứng minh component chạy và reachable.
3. Có. Cross-tenant data exposure và tính public có thể làm rủi ro cao.
4. Filter chain, method annotation, service permission, tenant guard, principal tests.
5. `theme` không mang credential, JS cần đọc, session cookie riêng có flags phù hợp; ghi phạm vi finding.
6. Runtime SBOM, dependency graph, feature usage, advisory conditions, network path và build image.
7. Kích hoạt incident/containment theo quy trình, không đợi CVSS.
8. Nhóm theo root cause, giữ child findings/test coverage.
9. Negative/positive authorization với buyer A/B, đúng data state, verify deployment revision.
10. `NEEDS_ASSESSMENT` + owner + verify-by + evidence còn thiếu; không tự đóng hoặc P3.

## 35. Checklist sử dụng CVSS và ngữ cảnh ứng dụng

### Xác minh nguồn

- [ ] Đúng tool, rule/query, scan ID, commit và deployment.
- [ ] Scanner quét đủ source/operations dự kiến, không có coverage gap bị che.
- [ ] Finding được phân loại confirmed, FP, NA, inconclusive hoặc duplicate có bằng chứng.
- [ ] Có CWE và CVE nếu thực sự áp dụng, không tự tạo ID.
- [ ] Với score CVSS, có **version, loại score, vector, nguồn và thời điểm**.
- [ ] Không xem scanner severity/confidence là CVSS tự động.
- [ ] Không coi `0 finding` là kết quả an toàn nếu analysis chưa hoàn tất.

### Đánh giá ngữ cảnh

- [ ] Package/code/feature có trong bản triển khai thực không?
- [ ] Entry point có reachable với principal nào?
- [ ] Đã kiểm cả đường trực tiếp và gián tiếp (queue, service, admin, tenant)?
- [ ] Xác định dữ liệu/operation nhạy cảm và blast radius.
- [ ] Đã phân biệt CVSS impact kỹ thuật với hậu quả nghiệp vụ.
- [ ] Có thông tin KEV/EPSS theo **ngày** khi finding là CVE phù hợp.
- [ ] Không đồng nhất EPSS percentile với xác suất.
- [ ] Kiểm soát bù được xác minh, không chỉ tuyên bố.
- [ ] Unknown được để là unknown, không mặc định low risk.
- [ ] Có dấu hiệu khai thác thực không, có cần incident response không?

### Quyết định và xử lý

- [ ] Có priority P0–P3 theo **chính sách nội bộ**, không chỉ CVSS threshold.
- [ ] Có tách verification priority và remediation priority.
- [ ] Priority thay đổi được giải thích bằng ngữ cảnh và bằng chứng.
- [ ] Owner, SLA/due date, mitigation và kế hoạch fix rõ ràng.
- [ ] Risk acceptance có approver, lý do, ngày hết hạn và trigger đánh giá lại.
- [ ] Root-cause grouping không làm mất child findings.
- [ ] Không dùng mức độ khó sửa để hạ rủi ro ghi nhận.
- [ ] Có regression SAST/integration/DAST được phép, kiểm trên **artifact đã deploy**.
- [ ] Report tổng hợp hiển thị findings **và scan integrity/coverage**.
- [ ] Không công bố “không có lỗ hổng” chỉ vì báo cáo ít findings.

### Ghi nhớ

- **CVSS không phải priority.** Nó hỗ trợ so sánh đặc tính kỹ thuật; quyết định hành động cần **applicability, exposure, business impact, threat signals và controls**.
- **CVSS v3.1 và v4.0 không hoán đổi tùy ý**. Luôn giữ version, vector, loại score và nguồn.
- **EPSS dự báo khả năng khai thác CVE**, **KEV cho biết bằng chứng đã bị khai thác ngoài thực tế**; cả hai không thay xác minh bản triển khai.
- **SAST Semgrep/CodeQL** giúp nhận diện đường code và điểm yếu; **DAST ZAP/tests** giúp kiểm một số hành vi runtime. Kết quả và confidence của chúng không phải CVSS Base.
- **Finding chưa xác minh** có thể cần xác minh ngay nếu tác động tiềm năng lớn; không âm thầm xếp thấp vì thiếu dữ liệu.
- **Priority là quyết định có trách nhiệm**: cần owner, hạn xử lý, mitigation, bằng chứng, kiểm thử lại và review định kỳ.
- **Một kế hoạch tốt ưu tiên giảm rủi ro thực, không chỉ làm giảm số lượng cảnh báo.**
