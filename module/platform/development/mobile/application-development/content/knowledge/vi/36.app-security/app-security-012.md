# Kiểm thử bảo mật và ghi nhận rủi ro còn lại trước phát hành

## Mục tiêu học tập

Sau khi học bài này, người học có thể:

1. Xác định **tài sản cần bảo vệ, tác nhân, luồng dữ liệu, ranh giới tin cậy và giả định đối thủ** của một ứng dụng Android/iOS trước khi chọn bài kiểm thử.
2. Giải thích vì sao ứng dụng vượt qua unit/UI tests hoặc đạt điểm từ một scanner **không đồng nghĩa đã an toàn để phát hành**; phân biệt phát hiện, bằng chứng kiểm chứng, fix, retest và **rủi ro còn lại**.
3. Lập **ma trận kiểm thử dựa trên rủi ro** cho mã nguồn, thư viện phụ thuộc, binary phát hành, cấu hình Android/iOS, mạng, API, danh tính, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền, dữ liệu ảnh và quyền riêng tư.
4. Áp dụng **OWASP MASVS/MASTG** như khung tham khảo về yêu cầu và kỹ thuật xác minh, đồng thời điều chỉnh test cho kiến trúc, dữ liệu, chính sách và phiên bản SDK thực tế; không coi một checklist là bằng chứng tự đủ.
5. Tạo tài khoản/tenant giả lập, dữ liệu tổng hợp và thiết bị thử nghiệm đã được ủy quyền để kiểm các lỗi **cross-account**, **IDOR/BOLA**, phân quyền backend, replay/retry và callback đến muộn.
6. Đọc các tín hiệu từ **SAST, secret scanning, dependency/SCA/SBOM, binary analysis và dynamic tests**, phân biệt true positive, false positive, reachable vulnerability và mức độ tin cậy của kết luận.
7. Kiểm Android manifest/exported components, intent/deep link, FileProvider, PendingIntent, network security config, dữ liệu backup, Keystore và cấu hình release.
8. Kiểm iOS entitlements, Keychain accessibility, Data Protection, ATS, Universal Links, WKWebView, App Groups, privacy declarations và phát hành build đã ký.
9. Đánh giá phiên đăng nhập, OAuth/OIDC + PKCE khi phù hợp, token lifecycle, refresh/logout, biometric gate, account switch và mức tin cậy của app/device attestation.
10. Kiểm TLS, xác thực server, ràng buộc API, giới hạn retry, mã lỗi, dữ liệu trong log, certificate pinning (nếu áp dụng) và cơ chế cập nhật/rollback trust.
11. Chứng minh **dữ liệu offline và outbox** được bảo vệ theo quyền sở hữu, không rò giữa tenant, không ghi trùng khi retry, không dựa vào UI hoặc local cache để thay thế authorization của server.
12. Kiểm quyền truy cập ảnh/camera/vị trí/thông báo, metadata EXIF, tệp tạm, URI grants, việc xóa dữ liệu và retention trong vận hành.
13. Xác định rõ **phạm vi được phép pentest**, cách thu chứng cứ an toàn, dữ liệu cần redact, vòng đời artifact bảo mật, hạn chế thiết bị debug/emulator và những phép đo không thể suy ra chỉ từ một scanner.
14. Áp dụng ma trận **Likelihood × Impact**, ghi nhận tính có thể khai thác và tác động theo ngữ cảnh, tính **rủi ro ban đầu và rủi ro còn lại**, tránh trộn mức độ phát hiện với mức độ rủi ro.
15. Viết một **risk register có owner, evidence, control, residual score, remediation/compensating control, thời hạn, phê duyệt và điều kiện phát hành**, không “chấp nhận ngầm” một lỗ hổng.
16. Thiết kế các mức **stop-ship**, cơ chế ngoại lệ có thời hạn và phê duyệt độc lập, điều kiện rollback/kill switch, cùng quy trình sửa lỗi và retest trước khi ra store.
17. Tạo bộ kiểm thử có thể chạy lại trong CI và trước phát hành: **có expected/observed, environment, artifact, kết luận và cleanup**; nhận biết việc scan xanh nhưng test logic nghiệp vụ vẫn thất bại.
18. Hoàn thành một tình huống nghiệm thu có phân tích rủi ro rõ và một bài thực hành độc lập với dữ liệu test, ma trận, checklist và quyết định go/no-go.

Bài thuộc chương **Bảo mật ứng dụng** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ offline, tác vụ nền và đánh giá công nghệ đa nền tảng. **Bảo mật trước phát hành** là quá trình tạo bằng chứng để trả lời: *Có những kịch bản sai quyền, rò dữ liệu hoặc mất tính toàn vẹn nào chưa được kiểm? Phát hiện nào đã sửa? Rủi ro nào còn lại, ai có quyền quyết định và điều kiện nào khiến phát hành phải dừng?*

> **Nguyên tắc:** Không có trạng thái “đã quét nên an toàn tuyệt đối”. Một release đáng tin cậy phải có **phạm vi và threat model rõ, kiểm thử thực chất, bằng chứng đã kiểm lại, rủi ro còn lại minh bạch và trách nhiệm phê duyệt cụ thể**. Kết quả thử trong môi trường synthetic/staging không tự động chứng minh production không còn biến thể lỗi.

## 1. Tình huống xuyên suốt và quyết định cần đưa ra

### 1.1. Ứng dụng FieldInspection Mobile

Một tổ chức triển khai **FieldInspection Mobile** cho kỹ thuật viên ghi biên bản kiểm tra thiết bị. Bản Android (Kotlin, SDK gốc, Room/WorkManager) và iOS (Swift, SwiftUI/UIKit, Keychain, background transfers) có các chức năng:

- Đăng nhập tài khoản tổ chức, phiên có access/refresh token.
- Mở danh sách biên bản theo **tenant** và vai trò, ghi thông tin kỹ thuật.
- Chụp/chọn ảnh hiện trường, đọc hoặc loại bỏ metadata theo chính sách.
- Ghi nháp và ảnh vào vùng lưu trữ của ứng dụng khi **offline**.
- Gửi biên bản và ảnh theo **operation ID ổn định** sau khi có mạng.
- Nhận thông báo và xử lý deep link về một biên bản.
- Hỗ trợ logout, đổi tài khoản, app đi foreground/background và khởi động lại.

Những bề mặt này tạo nhiều cơ hội sai quyền: backend cho phép xem biên bản tenant khác, cache ảnh lẫn tài khoản, bản nháp nằm trong bản sao lưu không đúng policy, token xuất hiện trong log, nội dung notification lộ trên màn khóa, hoặc retry upload sau logout ghi vào tài khoản sai.

### 1.2. Fixture tổng hợp cố định của bài

| Thành phần | Giá trị synthetic | Ý nghĩa |
| --- | --- | --- |
| Run | `run-sec-042` | Tất cả tests có namespace riêng |
| Tenant A | `TENANT-NORTH` | Có biên bản nhạy cảm A |
| Account A | `INSPECTOR-A` | Vai trò `INSPECTOR` trong tenant A |
| Tenant B | `TENANT-SOUTH` | Tenant không có quyền đối với A |
| Account B | `INSPECTOR-B` | Vai trò `INSPECTOR` trong tenant B |
| Account quản trị thử nghiệm | `REVIEWER-NORTH` | Chỉ có quyền được cấp ở tenant A |
| Biên bản A | `INSP-204`, `DRAFT`, revision 7 | Không hiển thị ở B |
| Biên bản B | `INSP-305`, `DRAFT`, revision 2 | Không hiển thị ở A |
| Ảnh A | `ASSET-204` | Có metadata EXIF synthetic |
| Upload A | `OP-UPLOAD-204-1` | Idempotency key bền trong outbox |
| Môi trường | `security-staging`, backend thử nghiệm | Không tác động tài khoản thật |
| Thời điểm báo cáo | `2026-12-15` | Ngày giả định cho việc đánh giá gate, không phải scan thật |

**Không có PRACTICE_CONTEXT do Prime cung cấp**; đây là ví dụ riêng của bài, không lấy dữ kiện từ các bài khác hay coi tài khoản giả là người dùng thật. Những phát hiện, điểm rủi ro và minh chứng phía dưới là **kết quả giả định để học phương pháp**, không phải tuyên bố hệ thống đã được pentest.

### 1.3. Mục tiêu release

Sản phẩm chuẩn bị đưa một **release candidate** lên store. Nhóm phải trả lời:

1. Có thể chứng minh **A không đọc/sửa/nhận ảnh hoặc callback của B**, kể cả qua cache, deep link, local DB và API, không?
2. Token và dữ liệu biên bản có được giữ ngoài logs/backup/clipboard/notifications không phù hợp không?
3. Có thể chứng minh server từ chối yêu cầu sai quyền, không chỉ nút UI bị ẩn không?
4. Có bản ký phát hành, entitlements/permissions, phụ thuộc và cấu hình mạng đúng môi trường không?
5. Lỗ hổng chưa sửa có **tác động, owner, kiểm soát bù trừ và phê duyệt có thời hạn** không?
6. Các bài kiểm thử trước phát hành có thể tái hiện trên **chính build/snapshot backend** sắp phát hành không?

**Nếu một lỗi rò chéo tenant đang có bằng chứng tái hiện**, quy trình tốt là **chặn phát hành và sửa**; việc đặt nhãn “đã chấp nhận rủi ro” mà không có thẩm quyền và thay đổi thực chất không làm lỗi hết nguy hiểm.

### 1.4. Security gate là một quyết định liên ngành

| Vai trò | Chịu trách nhiệm | Không nên tự tuyên bố |
| --- | --- | --- |
| Mobile engineer | Triển khai sửa, cung cấp build/config và test | “Backend an toàn” chỉ từ UI test |
| Backend engineer | Authorization, session, validation, operation ledger | “Client lưu an toàn” chỉ từ API tests |
| QA/security tester | Threat-based tests, repro, bằng chứng, retest | Tự ý thay risk owner để phê duyệt |
| Product owner | Hiểu tác động khách hàng, quyết định feature/rollout | Bỏ qua ngưỡng stop-ship do chính sách định |
| Security/risk owner | Phân loại, xem compensating controls, accept/deny residual risk | Phê duyệt thiếu chứng cứ hoặc vô thời hạn |
| Release manager | Kiểm provenance/artifacts, gates và rollout/rollback | “Ship” khi gate bắt buộc đang fail |
| Privacy/legal khi liên quan | Kiểm yêu cầu dữ liệu, disclosure, retention, nghĩa vụ pháp lý | Kết luận mọi yêu cầu quy định đều đạt chỉ từ scanner |

Quyền quyết định thực tế do chính sách tổ chức định nghĩa. Bài dùng một **mô hình release governance minh họa**, không áp đặt quyền pháp lý hay chính sách chung cho mọi doanh nghiệp.

## 2. Threat model: biết phải kiểm cái gì trước khi quét

### 2.1. Tài sản và thuộc tính bảo vệ

| Asset | Confidentiality | Integrity | Availability | Điểm quan tâm |
| --- | --- | --- | --- | --- |
| Access/refresh tokens | Cao | Cao | Trung bình | Thiết bị, logs, backup, session handling |
| Biên bản và ghi chú | Cao | Cao | Cao | Local DB, API, phân quyền tenant |
| Ảnh hiện trường & EXIF | Cao | Trung bình–cao | Cao | Camera/picker, metadata, file staging |
| Tệp upload pending | Cao | Cao | Cao | File/URI, outbox, retry, logout |
| Thông báo | Tùy nội dung | Trung bình | Trung bình | Lock screen, deep link payload |
| Entitlements, signing keys | Cao | Rất cao | Cao | CI, key custody, artifact provenance |
| API operation ledger | Trung bình | Rất cao | Cao | Replay/idempotency và backend authorization |
| Metrics/diagnostics | Có thể cao | Trung bình | Trung bình | Token/PII redaction, access/retention |

Tác động không chỉ do “bị lộ” mà còn do **ghi sai** (cross-tenant modification), **xóa nhầm** (outbox cleanup), **giả trạng thái đã gửi**, hoặc **làm gián đoạn** khả năng làm việc ngoại tuyến.

### 2.2. Các ranh giới tin cậy

~~~mermaid
flowchart TB
    USER["User & mobile OS"] --> UI["Android / iOS UI"]
    PICKER["Camera / Photo Picker / Deep Link / Notification"] --> UI
    UI --> STORE["App-owned DB / files / Keychain / Keystore"]
    UI --> API["TLS API gateway"]
    STORE --> OUTBOX["Durable outbox / background worker"]
    OUTBOX --> API
    API --> AUTH["Backend auth & authorization"]
    AUTH --> LEDGER["Tenant-scoped DB / operation ledger"]
    AUTH --> MEDIA["Private image store / CDN"]
    CI["CI / dependency registry / signing service"] --> ART["Signed release binary"]
    ART --> UI
    classDef boundary fill:#eef3ff,stroke:#7794b8
    class API,AUTH,CI boundary
~~~

Những boundary chính: user input → app; OS/provider → app; app → HTTPS/API; access token → backend; tenant A → tenant B; debug environment → production release; CI signer → store artifact; UI lifecycle → background worker. **Không tin client** chỉ vì ứng dụng đã ký hoặc kiểm được biometric.

### 2.3. Mẫu threat statement có thể kiểm

~~~text
Threat ID: TH-API-01
Asset: tenant-scoped inspection notes (INSP-204)
Actor: authenticated account B in another tenant
Entry point: read/update record API
Trust boundary: client-controlled record ID -> backend authorization
Precondition: B holds a valid token only for TENANT-SOUTH
Threat: backend authorizes authentication but not object ownership
Impact: confidentiality/integrity breach across tenants
Control: authorization at object and action level on server
Test oracle: B receives deny/not-found per API contract;
             no A data or side effect is returned/persisted
Evidence: synthetic request IDs, backend audit and DB assertions
~~~

Đây là **một threat hypothesis**, không phải khẳng định lỗi có thật. Negative test phải gọi backend theo hợp đồng của account B và xác minh phía server, không chỉ tìm nút “Chỉnh sửa” bị ẩn khỏi UI.

### 2.4. STRIDE hữu ích nhưng không phải bài kiểm thử

Có thể phân nhóm mối đe dọa theo STRIDE:

- **Spoofing:** giả danh hoặc dùng token/session không thuộc người dùng.
- **Tampering:** thay revision, sửa dữ liệu offline/outbox hoặc làm sai payload.
- **Repudiation:** không truy vết operation/decision đúng mà không lộ PII.
- **Information disclosure:** rò dữ liệu qua API, cache, logs, metadata hoặc notification.
- **Denial of service:** file quá lớn, retry vô hạn, parser/decoder bị khóa tài nguyên.
- **Elevation of privilege:** sai role, exported component hoặc access control.

STRIDE là **phương pháp đặt câu hỏi**, không tự chứng minh coverage. Từ mỗi threat cần ít nhất một **test có expected behavior và bằng chứng độc lập**.

### 2.5. Điều gì nằm ngoài threat model?

Ghi rõ excluded scopes, ví dụ: không thử xâm nhập mạng của bên thứ ba, không jailbreak/root thiết bị khách, không đo hạ tầng production thiếu ủy quyền, không đánh giá hardware side-channel chuyên biệt nếu sản phẩm không đặt yêu cầu tương ứng. **Out-of-scope** không bằng **risk accepted**: nếu có tác động tiềm ẩn, phải ghi **unknown/unassessed residual risk** và quyết định có cần test bổ sung trước ship.

## 3. Mô hình đánh giá rủi ro ban đầu và rủi ro còn lại

### 3.1. Vì sao không dùng duy nhất số lượng scanner findings?

Một static scan có thể báo 20 findings mức cao nhưng nhiều cái thuộc code thử nghiệm không đóng gói vào release; ngược lại một lỗi backend object authorization có thể không bị SAST mobile phát hiện nhưng ảnh hưởng toàn bộ khách hàng. **Risk score** dựa trên khả năng xảy ra/khai thác và tác động **trong kiến trúc thật**, có lý do và mức tin cậy.

Để dạy cách ghi nhận, bài chọn thang **Likelihood (L) × Impact (I)** từ 1 đến 5. Đây là **thang nội bộ minh họa**, không phải CVSS, không được gọi là đánh giá chuẩn OWASP MASVS/MASTG.

### 3.2. Likelihood: điều kiện để sự cố xảy ra

| L | Diễn giải | Ví dụ điều kiện |
| ---: | --- | --- |
| 1 | Rất khó/đã có phòng vệ mạnh | Nhiều điều kiện hiếm, control được kiểm |
| 2 | Khó | Cần điều kiện cụ thể hoặc quyền hạn hạn chế |
| 3 | Có thể | Flow thường gặp, có điều kiện kiểm soát được |
| 4 | Dễ | Người dùng đã xác thực có thể chạm bề mặt thường xuyên |
| 5 | Rất dễ | Bề mặt rộng, ít điều kiện, lặp lại được thường xuyên |

**Không** tính likelihood chỉ từ “có exploit script hay chưa”. Cần xét mức phơi bày, quyền ban đầu, độ phức tạp khai thác, tần suất, controls và bằng chứng. Với lỗ hổng đã tái hiện chắc chắn trong release path, không chấm L=1 chỉ vì “chưa thấy báo cáo khách hàng”.

### 3.3. Impact: hậu quả khi xảy ra

| I | Diễn giải | Ví dụ |
| ---: | --- | --- |
| 1 | Rất nhỏ | Ảnh hưởng cục bộ, không dữ liệu nhạy cảm |
| 2 | Nhỏ | Gián đoạn hạn chế, dễ phục hồi |
| 3 | Trung bình | Sai dữ liệu có thể khôi phục hoặc lộ thông tin giới hạn |
| 4 | Lớn | Lộ dữ liệu nhạy cảm hoặc sai lệch nghiệp vụ nghiêm trọng |
| 5 | Nghiêm trọng | Rò dữ liệu chéo tenant, chiếm phiên, thiệt hại diện rộng |

Nếu tác động gồm nhiều chiều (CIA, tài chính, pháp lý, an toàn), nhóm chọn **mức bảo thủ có lý do**, không tự trung bình hóa khiến một rủi ro lộ dữ liệu bị giảm điểm.

### 3.4. Score và ngưỡng release minh họa

\[
R = L \times I,\qquad 1 \le L,I \le 5.
\]

| Score | Mức đánh giá | Mặc định trong bài |
| ---: | --- | --- |
| 1–4 | **Thấp** | Có thể quản trong backlog, vẫn ghi owner/controls |
| 5–9 | **Trung bình** | Owner review; chấp nhận nếu evidence và điều kiện rõ |
| 10–16 | **Cao** | **Stop-ship** cho issue còn khai thác được; cần sửa hoặc kiểm soát ngăn đường khai thác được chứng minh |
| 17–25 | **Nghiêm trọng** | **Stop-ship, escalation**, không phát hành khi exploit path còn mở |

Ngưỡng này phục vụ bài học; chính sách nội bộ có thể nghiêm hơn. Ngoài score còn **các điều kiện stop-ship tuyệt đối**: rò credential production đã xác nhận, cross-tenant data disclosure, backend authorization bypass, mất dữ liệu quan trọng hoặc phát hành binary bị can thiệp/không ký đúng—các trường hợp này không thể được giải quyết chỉ bằng “giảm likelihood trên giấy”.

### 3.5. Residual risk phải dựa vào control đã được chứng minh

Giả sử trước sửa: upload callback của A có thể chạy sau khi B login, gây rò data scope B.

~~~text
Inherent:
  L = 4, I = 5, R = 20 (nghiêm trọng)

Change:
  cancel A UI work on logout
  guard session generation and tenant owner before apply
  keep local outbox and authenticated API access tenant-scoped
  retest A->B with delayed callback + backend authorization

After verified controls:
  Residual scenario likelihood L = 1, impact I = 5
  R = 5 (trung bình) for possibility of unobserved bypass
~~~

**Điều kiện quan trọng:** nếu retest vẫn cho thấy B đọc được ảnh của A, lỗ hổng **chưa được sửa**, không được hạ điểm. “Residual 5” ở đây là **rủi ro còn lại do có thể còn biến thể chưa phát hiện sau khi đường khai thác đã bị chặn trong tests**, không phải chấp nhận cho một exploit đã tái hiện tiếp tục tồn tại.

### 3.6. Tránh tự giảm Impact để đạt mức xanh

Phần lớn controls giảm **Likelihood**; hậu quả một lần lộ chéo tenant vẫn nghiêm trọng nên I có thể giữ 5. Chỉ thay I nếu thiết kế **thực sự giới hạn hậu quả** (ví dụ dữ liệu nhạy cảm đã được loại khỏi phạm vi truy cập). Mọi thay đổi điểm cần lý do, bằng chứng, reviewer và ngày review.

### 3.7. Unknown khác false positive và khác accepted

| Trạng thái | Ý nghĩa | Release handling |
| --- | --- | --- |
| **Confirmed** | Có bằng chứng tái hiện đáng tin cậy | Fix/mitigate/gate theo tác động |
| **Not reproducible yet** | Chưa đủ điều kiện/bằng chứng | Điều tra, không tự xem là an toàn |
| **False positive** | Có phân tích chứng minh finding không áp dụng | Đóng cùng evidence/reviewer |
| **Mitigated** | Control bù trừ đã deploy và test | Residual risk vẫn được đánh giá |
| **Fixed and retested** | Đường lỗi đã sửa, test hồi quy PASS | Ghi residual exposure và theo dõi |
| **Accepted** | Người có quyền đã phê duyệt residual risk có thời hạn | Owner + expiry + triggers + controls |
| **Unknown/unassessed** | Chưa có coverage hoặc không quan sát được | Nêu rõ khoảng trống; có thể stop-ship |

**Không** biến một finding “không thấy trên simulator” thành false positive nếu kịch bản chỉ xảy ra trên thiết bị thật.

## 4. Thiết kế chiến lược kiểm thử theo bề mặt tấn công

### 4.1. Chọn tests từ threat model, không theo thói quen

| Bề mặt | Câu hỏi chính | Kiểm thử điển hình | Bằng chứng ngoài UI |
| --- | --- | --- | --- |
| Authentication/session | Token còn hiệu lực sai thời điểm? | Login/refresh/logout/rotation/session timeout | Backend auth/audit/response |
| Authorization | B xem/sửa dữ liệu A? | Cross-tenant read/write/deep link/download | Server authorization + DB |
| Local storage | Offline data/tokens bị lưu sai? | DB/files/cache/backup/Keychain/Keystore policy | App sandbox/backup review |
| Network | Có tin server giả/cleartext? | TLS/config/negative trust test được phép | Network config/build/cert trace |
| IPC/deep links | External input gọi tác vụ đặc quyền? | Exported components/URL handlers | Manifest/entitlements + effect |
| Web/content | Untrusted HTML/JS chạm native? | WKWebView/WebView config, URL validation | Bridge config/security tests |
| Media/permissions | Ảnh/EXIF/URI bị rò? | Picker/camera/metadata/file lifecycle | File payload and access checks |
| Background/offline | Retry sai tenant/duplicated operation? | Logout/restart/late ACK/lost response | Outbox + backend ledger |
| Privacy/observability | Secrets trong log/screenshot/SDK? | Static scan + dynamic log capture | Sanitized CI artifacts |
| Supply chain/release | Artifact/dependency/signing sai? | SCA/SBOM/CI/build provenance, binary inspect | Signed binary + attestation |

Một chiến lược có chất lượng ghi cả **test oracle**: điều gì phải đúng trong hệ thống để kết luận PASS. Ví dụ API trả HTTP 403 là một tín hiệu, nhưng vẫn cần kiểm **không có side effect trong DB**, không có cached data được hiển thị và không có log lộ record.

### 4.2. Phân lớp kiểm thử

~~~mermaid
flowchart TB
    TH["Threat model + release policy"] --> UNIT["Unit / pure logic security tests"]
    TH --> STATIC["SAST / secrets / SCA / SBOM / binary checks"]
    TH --> INTEG["API + local storage + auth integration"]
    TH --> DEVICE["Android/iOS device dynamic tests"]
    TH --> PRIV["Privacy + data lifecycle tests"]
    UNIT --> EVID["Evidence / findings / risk register"]
    STATIC --> EVID
    INTEG --> EVID
    DEVICE --> EVID
    PRIV --> EVID
    EVID --> GATE["Risk owner & release go/no-go"]
~~~

Không yêu cầu 100% bài kiểm thử chạy trên mọi PR. Mô hình thường có **fast pull-request gates**, **nightly/deeper checks**, **release candidate full suite**, và **manual threat-driven review** theo mức độ rủi ro. Quan trọng là các nhánh kiểm thử bắt buộc có **owner, lịch và evidence**.

### 4.3. Bộ kiểm thử “âm tính” rất quan trọng

Kiểm luồng thành công với A chưa đủ; phải thử:

- B mở ID của A, kể cả deep link/notification/URL.
- A có thể đọc bản ghi nhưng không đủ quyền để phê duyệt hay chỉnh metadata.
- Token đã revoke/expired hoặc không đúng audience/issuer.
- Hai requests cùng operation ID và một response đến muộn.
- Process restart, account switch, cache hit nhưng backend quyền đã thu hồi.
- Local DB/outbox có dữ liệu A khi B vừa login.
- Mạng offline, TLS failure và app bị OS terminate trước ACK.

Các tests này làm rõ ranh giới **client convenience vs backend security**: một UI ẩn nút không thể thay server authorization.

### 4.4. Phạm vi coverage phải có “not tested”

Một bảng coverage tốt có cột **Not Tested / Blocked / Not Applicable / Pass / Fail**, kèm lý do. Ví dụ app không dùng WebView: test WebView-specific có thể “N/A” với bằng chứng dependency/feature inventory; không gắn PASS như thể đã kiểm một tính năng không tồn tại.

## 5. Môi trường kiểm thử có ủy quyền và bằng chứng an toàn

### 5.1. Quyền thử nghiệm là một điều kiện kỹ thuật

Chỉ thử trên **thiết bị, backend và tài khoản được cấp phép**. Một thử nghiệm cross-tenant hợp lệ dùng **hai tenant synthetic do nhóm kiểm soát**, không tự tìm dữ liệu khách hàng ngoài phạm vi để “chứng minh”. Các phương pháp dynamic instrumentation, certificate interception hoặc test thiết bị rooted/jailbroken chỉ thực hiện trên **lab/device được ủy quyền**, phù hợp chính sách và luật áp dụng.

Một security test plan cần có:

| Mục | Ghi rõ |
| --- | --- |
| Scope | App bundle ID/package, build hash, test backend, API routes được phép |
| Actors | Account A/B/Reviewer với quyền và tenant rõ |
| Data | Synthetic fixtures; data deletion/retention |
| Devices | Android version, iOS version, device/emulator, security posture |
| Tools | Source scanner, binary inspector, network test proxy, profiler |
| Safety boundaries | Không brute force/phá dữ liệu/scan hạ tầng ngoài scope |
| Contact | On-call người có quyền dừng test khi có dấu hiệu ảnh hưởng |
| Evidence handling | Redaction, encryption, giới hạn người xem, thời gian giữ |
| Cleanup | Thu hồi tokens, xóa fixtures, dừng worker và test notifications |

Không biến việc “dùng scanner” thành giấy phép kiểm tra bất kỳ endpoint hay tài khoản nào.

### 5.2. Test lab cần tái hiện ranh giới thật

Một sandbox có ích nên có **authorization service thực theo contract**, object/tenant scoping, object storage/private media path, operation ledger/idempotency và logging có thể truy vết. Một fake repository luôn trả “không có quyền” có thể test UI reducer, nhưng **không thể chứng minh backend authorization**.

Tách:

- **Unit tests:** nhanh, deterministic, fake clock/token store và mocks rõ ràng.
- **Integration sandbox:** API, DB, object storage, refresh/revoke, tenant A/B thật trong môi trường thử.
- **Android emulator/iOS simulator:** UI/IPC/security config ở mức hỗ trợ; không phản ánh đầy đủ phần cứng, Keystore/Secure Enclave và OS behaviors.
- **Thiết bị thật:** xác minh security hardware/keychain access behavior, background, notification, data protection và release signing.

Kết quả trên rooted/jailbroken lab có thể giúp kiểm resilience, nhưng không cho phép kết luận app bắt buộc bảo mật tuyệt đối khi OS đã bị kiểm soát. **Server vẫn là bên cưỡng chế quyền**.

### 5.3. Build chính là một phần của dữ kiện

Mỗi finding cần gắn:

~~~text
build_id: android-rc-104 / ios-rc-104 (synthetic)
source_commit: synthetic-commit-abcdef
artifact_sha256: recorded by CI (not invented)
backend_deploy_id: staging-authz-27 (synthetic)
policy_revision: risk-policy-4 (synthetic)
device:
  OS/version/model/security posture
run_id: run-sec-042
test_id: SEC-xx
test_time_utc: observed
~~~

Đừng chỉ nói “đã test bản mới” vì hotfix backend hoặc hai flavors `debug/release` có thể rất khác. Khi source code sửa nhưng binary vẫn từ commit cũ, kết quả test không dùng để mở gate cho binary chưa được kiểm.

### 5.4. Thu chứng cứ mà không lộ thêm dữ liệu

Ảnh chụp màn hình, HAR/HTTP trace, crash dump, heap dump, device log và CI artifact có thể chứa **tokens, URL ký số, cookie, nội dung biên bản, địa điểm**. Nên:

1. Ưu tiên synthetic data; không thu dữ liệu thật khi không cần.
2. Ghi event IDs, response classes, safe error codes thay payload thô.
3. Redact secrets **trước khi chia sẻ**, không chỉ che bằng UI.
4. Phân quyền artifact và định retention; theo dõi ai truy cập.
5. Giữ bằng chứng đủ để tái hiện nhưng không công khai hướng khai thác trong ticket rộng.
6. Không đưa production signing key, certificate private key hay refresh token vào tài liệu.

**Ảnh payload bị loại** không làm mất giá trị test nếu server audit/DB state và fixtures đã đủ chứng minh.

## 6. Static review, SAST, secret scanning, SCA/SBOM và binary inspection

### 6.1. Kiểm từ source tới artifact

Một pre-release security review có ít nhất bốn đầu vào khác nhau:

| Nguồn | Tìm được điều gì | Không chứng minh |
| --- | --- | --- |
| Source code/SAST | Unsafe patterns, hardcoded secrets, insecure APIs | Mọi flow thực sự bị khai thác |
| Dependency/SCA/SBOM | Thành phần, version, advisory, package provenance | Vulnerability chắc chắn reachable hoặc không reachable |
| CI/build config | Signing, env vars, secrets exposure, reproducibility/provenance | Server authorization runtime đúng |
| Final APK/AAB/IPA binary | Exported config, permissions, embedded values, resources, linker/entitlements | Không còn lỗi logic trong backend |

**Scanning là một nguồn phát hiện**, không phải xác nhận an toàn. Kết quả cần **triage: có trong release? có đường chạy? có dữ liệu nhạy cảm? kiểm soát nào đã tồn tại?**

### 6.2. Các nhóm pattern phải tìm

- Logging `Authorization`, cookie, token, refresh secret, request/response body chứa PII.
- URL không dùng HTTPS, config cho phép cleartext ngoài ngoại lệ đã xét.
- Mã bỏ qua kiểm tra chứng chỉ/hostname, custom `TrustManager` tin mọi certificate trong release.
- `WebView` cho phép JavaScript bridge không kiểm nội dung hoặc URL scheme.
- Component exported không chủ ý; receiver/intent đọc dữ liệu nhạy cảm.
- Crypto tự chế, AES-ECB, nonce/IV dùng lại với AEAD, hardcoded encryption key.
- Lưu token vào plain SharedPreferences/UserDefaults/log mà không xem threat model.
- Backup/restore làm lộ secrets hoặc app data không đúng policy.
- Token/keys trong source, CI logs, mobile assets hoặc configuration.
- Phiên bản thư viện có advisory ảnh hưởng đường thực thi.
- Dead feature flags/diagnostic endpoints bất ngờ còn trong release.

Một finding chỉ còn trong **test source không đóng vào artifact** cần được triage riêng; vẫn có thể là rủi ro supply chain/CI nếu secrets thật bị commit, dù code đó không chạy trên thiết bị.

### 6.3. Secret scanning có hai nhóm rủi ro

**Secret có khả năng sử dụng được**: token, private key, API credentials, signing material. Cần đánh giá có phải thật không, **rotate/revoke ngay theo incident policy nếu nghi lộ**, rồi loại khỏi history/CI artifacts theo quy trình được phép.

**Chuỗi trông giống secret nhưng chỉ là test fixture**: có thể false positive; cần chứng minh bằng source/test ownership, không đóng finding chỉ vì “trông không quan trọng”.

**Không** đưa secret thực vào bug ticket để chứng minh. Chụp metadata và dấu vết đã redact; bộ phận xử lý credential sẽ đối soát qua kênh được phép.

### 6.4. Phụ thuộc và vulnerability reachability

Với một advisory:

~~~text
Component: library X 1.2.3 (synthetic)
Advisory: ADV-TEST-001 (synthetic, not a real CVE)
Present in release: yes / no / unknown
Affected feature reachable: evidence
Attack preconditions: evidence
Data at risk: evidence
Fix version: verified with upstream advisory
Temporary mitigation: tested control if no upgrade
Residual likelihood/impact: reviewed with date
Owner, due date, release gate: explicit
~~~

Nếu advisory không ảnh hưởng tính năng đang dùng, ghi **vì sao**. Nếu không chắc reachability, đánh dấu **unknown** chứ không khẳng định an toàn. Tài liệu upstream/OS và thực nghiệm quan trọng hơn một số điểm scanner mặc định.

### 6.5. SBOM và provenance

**SBOM** giúp biết library/runtime components nào nằm trong artifact, phục vụ xử lý CVE, incident response và policy. Nhưng SBOM không tự chứng minh dependency là an toàn, đã được build reproducibly hay không bị tamper. **Artifact provenance** phải nối đúng source commit, CI job, dependency lock, signing service và checksum của binary kiểm thử.

Với release candidate: xuất manifest thành phần theo công cụ dự án, kiểm license/usage policies khi phù hợp, khóa/kiểm tra dependency versions và cập nhật các findings còn mở trong risk register.

### 6.6. Phân biệt chính sách thử nghiệm và hành vi phát hành

CI có thể dùng fake server, log verbosity và debug trust store để test network; **binary release không được vô tình bật chúng**. Kiểm ít nhất:

- Android `debuggable=false` và đúng network security config của release.
- iOS đúng provisioning/entitlements/ATS cấu hình distribution.
- Debug proxy CA không xuất hiện như trust-anchor production nếu không có yêu cầu hợp lệ.
- Test credentials và endpoint riêng không bị nhúng.
- Feature flags security-sensitive có default an toàn.
- Symbol files/dSYM/mapping xử lý qua kênh bảo mật; không đưa raw production secrets trong symbols/logs.

## 7. Android: manifest, exported components và release configuration

### 7.1. Đọc final merged manifest, không chỉ source manifest

Android libraries/manifest merger có thể đưa vào permissions, activities, services, receivers và providers. **Kiểm artifact đã build** để biết exported/permission thực tế, không chỉ một snippet trong source. Các điều kiện quan trọng:

- `android:exported` phải chủ ý với các components có intent filters trên Android versions cần thuộc tính này.
- Exported không tự là lỗ hổng; cần kiểm **input validation, authentication/authorization và capability** của component.
- Các permissions đặc quyền được xin khi thực sự cần; runtime permission chỉ theo nhu cầu.
- `PendingIntent` mutability được khai báo đúng semantics, giảm nguy cơ app khác thay extras bất ngờ.
- `FileProvider` không expose toàn bộ filesystem khi app chỉ cần chia sẻ một file cụ thể.

### 7.2. Ví dụ manifest cho entry point nội bộ và deep link

~~~xml
<!-- Manifest fragment; values are illustrative -->
<application
    android:allowBackup="false"
    android:usesCleartextTraffic="false">

    <activity
        android:name=".ui.InternalEditActivity"
        android:exported="false" />

    <activity
        android:name=".ui.RecordLinkActivity"
        android:exported="true">
        <intent-filter android:autoVerify="true">
            <action android:name="android.intent.action.VIEW" />
            <category android:name="android.intent.category.DEFAULT" />
            <category android:name="android.intent.category.BROWSABLE" />
            <data
                android:scheme="https"
                android:host="links.example.test" />
        </intent-filter>
    </activity>
</application>
~~~

**Ví dụ chỉ minh họa định hướng:** `links.example.test` là domain synthetic, không phải App Links đã được xác minh; `autoVerify` yêu cầu quan hệ domain-app được cấu hình đúng. `allowBackup="false"` là một lựa chọn chính sách, **không thay** việc kiểm data extraction rules/backup behavior theo Android OS/target SDK. Không copy manifest này và kết luận mọi bản sao lưu bị cấm trên mọi phiên bản.

### 7.3. Bài kiểm exported components

| Test | Expected | Bằng chứng |
| --- | --- | --- |
| External app gọi InternalEditActivity | Không truy cập component không exported | Merged manifest + Android component test |
| External deep link tới INSP-204 trong account B | Không hiện dữ liệu A | Link handling + backend authorization + cache state |
| Intent extras chứa ID/path sai format | Reject hoặc safe UX | Input-validation test, không crash |
| Deep link mở khi app chưa login | Đi qua auth rồi kiểm lại quyền | No protected content trước authentication |
| Receiver/service nhận intent ngoài dự kiến | Không thực hiện hành động đặc quyền | Auth/permissions/action allowlist |
| FileProvider chia sẻ URI | Chỉ file được phép, grant có scope và expiry | URI access tests |

**Không** xem intent extra `recordId` là bằng chứng quyền sở hữu. App có thể hiển thị placeholder nhưng server vẫn phải từ chối đọc/sửa record không thuộc tenant.

### 7.4. Debug build và Android Network Security Configuration

Cần phân biệt `debug-overrides` để thử certificate/proxy trong lab với trust config **release**. Test rằng production chỉ chấp nhận chain/hostname hợp lệ theo policy và không cho cleartext ngoài ngoại lệ rất cụ thể đã phê duyệt.

~~~xml
<!-- Res/xml/network_security_config.xml, simplified release policy -->
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
</network-security-config>
~~~

Đây không phải tệp đủ để deploy; cần manifest resource reference và kiểm merge/target behavior. Chính sách trust/certificate pinning có thể khác cho backend chuyên biệt nhưng **không được làm mất hostname validation hoặc mở rộng trust vào CA kiểm thử trong release**.

### 7.5. PendingIntent và notification actions

Một notification action có thể mang `recordId` và được nhấn từ hệ điều hành. Test PendingIntent flags/mutability theo API version, explicit target, dữ liệu extras và authorization sau khi mở app. **Không** đặt quyền truy cập trong notification payload hoặc tin rằng “chỉ người nhận push mới có thể gọi endpoint”.

### 7.6. Component test trên build release-like

Một debug test có thể dùng các quyền/cấu hình khác sản phẩm. Chạy ít nhất một suite trên **release-like artifact** với correct package/signing identity, network trust và exported manifest. Kiểm behavior của process recreation, multi-user/device permissions và navigation deep link, nhưng không sử dụng production accounts để thử exploit ngoài scope.

## 8. Android: dữ liệu nhạy cảm, Keystore, backups và file/DB

### 8.1. Phân loại dữ liệu trước khi chọn storage

| Dữ liệu | Nơi giữ điển hình | Điều phải kiểm |
| --- | --- | --- |
| Short-lived access token | Session store có vòng đời rõ, Keystore-backed protection nếu lưu bền | Không log; logout/revoke; không share tenant |
| Refresh token | Secure token storage, policy hardware/OS phù hợp | Rotation, device lock, restore behavior |
| Offline biên bản | App-owned DB/files | Threat model về lost device, backup, tenant partition |
| Ảnh chờ upload | App-owned staged file | File permissions, encrypted at rest nếu yêu cầu, retention và cleanup |
| Thumbnails/cache | App cache directory | Không rò cross-account; policy purge |
| API signing key | **Không** nhúng server private key vào client | Mobile binary không là kho bí mật có thể tin tuyệt đối |

**Android Keystore** bảo vệ **cryptographic key operations**, không tự động mã hóa mọi byte lưu trong Room/database. Nếu dữ liệu at rest nhạy cảm cần mã hóa, phải thiết kế rõ **key generation, encryption scheme, nonce handling, key rotation/migration, auth binding và recovery** hoặc dùng thành phần đã được audit thay vì tự viết crypto.

### 8.2. Kiểm backup và restore

Lưu dữ liệu trong app sandbox không tự có nghĩa nó sẽ không nằm trong backup/transfer. Test:

1. Chính sách `allowBackup`, `dataExtractionRules`/backup rules và target OS.
2. DB/files/cache có bị đưa vào backup ngoài ý định không.
3. Token/key alias còn dùng được hay bị mất sau restore.
4. Cross-device restore có mở dữ liệu không có key hợp lệ không.
5. App xử lý decrypt failure sau restore bằng **flow đăng nhập/khôi phục có kiểm soát**, không crash/đọc nhầm plaintext.
6. Không xóa dữ liệu người dùng hoặc upload pending chỉ vì restore một phiên không khớp.

Ví dụ test mong muốn: restore từ thiết bị thử A sang B **không** làm B đọc được token/session A. Cần biết giới hạn công cụ backup của OS, một tùy chọn manifest đơn lẻ không phải bằng chứng.

### 8.3. Keystore key lifecycle và lỗi giải mã

Test key alias tồn tại trên thiết bị phù hợp, không export raw key, key bị invalidated/cleared theo policy, và khi device restore/biometric enrollment/key policy thay đổi, app xử lý lỗi rõ. Một exception decrypt có thể là **mất key**, không nên chuyển thành “DB rỗng” hoặc tự đăng nhập vào account khác.

Nếu ứng dụng dùng sinh trắc học để mở khóa nội dung local, vẫn cần xác minh **server authorization** cho API mới; fingerprint/Face ID không thể tự chứng minh backend role của user.

### 8.4. Room/SQLite và tài khoản đang hoạt động

Offline DB thường có records theo tenant, revision và owner:

~~~text
inspection_id = INSP-204
tenant_id = TENANT-NORTH
account_scope = A
revision = 7
sync_state = PENDING

Important checks:
  Query uses authenticated account/tenant scope.
  UI does not apply stale account A result under B.
  Clearing transient cache does not erase durable outbox.
  Logout/revoke triggers correct data retention/purge.
  DB snapshots/logs do not leak sensitive notes.
~~~

Một query `SELECT * WHERE inspection_id=?` thiếu tenant/account filter có thể lộ nội dung khi local multi-account state còn tồn tại; tuy nhiên **client-side filter cũng không thay server authorization**. Hai tầng phải được test độc lập.

### 8.5. Crypto tự viết cần cực kỳ thận trọng

Không triển khai AES với một hardcoded key và IV cố định để “đạt checkbox encrypted”. Với AEAD modes (ví dụ AES-GCM), nonce reuse dưới cùng key phá vỡ bảo đảm mật mã; key material và nonce lifecycle phải được kiểm. Test nên dùng thư viện/SDK uy tín phù hợp và những assertions về ciphertext/metadata/restore/rotation thay vì thử chứng minh mức an toàn mật mã chỉ bằng một phép encrypt→decrypt thành công.

## 9. Android: intents, FileProvider, WebView và dữ liệu từ ứng dụng khác

### 9.1. Một deep link là input từ ngoài trust boundary

Ngay cả link `https://links.example.test/record/INSP-204` được hệ điều hành định tuyến tới app, chuỗi path/ID **do caller kiểm soát**. Cần test:

- Chỉ cho phép hostname, scheme và path pattern đã định.
- Không dùng URL query để tự thay vai trò, tenant hoặc authorization header.
- Khi không đăng nhập: chuyển đến login nhưng **không giữ token/record protected trong log**.
- Sau login: **kiểm lại ID/tenant bằng backend** và không hiện cache của account trước.
- Bỏ link malformed/oversized/unrecognized một cách an toàn.
- Với account A→B, callback tải record A đến muộn phải được ignore/abort.

### 9.2. FileProvider grant không biến mọi path thành công khai

Khi chia sẻ tệp ra app khác, cần `FileProvider` roots có phạm vi hẹp, intent có đúng grant flags, explicit user action khi thích hợp và dọn grant theo OS contract. Nếu XML paths expose thư mục chứa mọi draft và signed file, attacker app có thể yêu cầu một URI hợp lệ hơn dự tính. Test **URI hợp lệ được chia sẻ** và **URI ngoài scope bị từ chối**, tránh log raw absolute path của file nhạy cảm.

Không cung cấp toàn bộ private storage chỉ để hỗ trợ một nút “Chia sẻ ảnh”. Nếu cần export, tạo **bản sao đã xử lý metadata** trong vùng chia sẻ tạm có quyền/retention tường minh.

### 9.3. PendingIntent: mutable hay immutable?

Nếu app không cần bên nhận sửa extras, ưu tiên immutable PendingIntent theo API contract. Nếu bắt buộc mutable (một số notification/remote input flows), hạn chế destination, action và dữ liệu có thể bị sửa, rồi **kiểm authorization khi xử lý**. Không cho `recordId` trong intent trở thành một “capability token” vĩnh viễn.

Test nên ghi variant Android API, flags, notification actions, sign-in state và kết quả backend. Một lệnh nhấn notification không phải chứng cứ token còn hợp lệ.

### 9.4. WebView và JavaScript bridge

Một app có thể nhúng trang trợ giúp, dashboard hoặc thanh toán. Kiểm `WebView`:

| Cấu hình/luồng | Test bảo mật |
| --- | --- |
| JavaScript không cần thiết | Không bật vô cớ |
| JavaScript bridge | Bridge chỉ cho trang tin cậy/nguồn xác thực; tránh expose thao tác đặc quyền |
| URL schemes | Allowlist origins và external link policy |
| File access | Không mở quyền truy cập file tùy ý cho untrusted content |
| Mixed content | Không chấp nhận insecure subresources theo policy |
| Navigation redirects | Không nhận redirect sang trang lạ rồi vẫn giữ native capability |
| Cookies/session | Không rò token/cookie từ app sang trang khác |
| Debugging | WebView debugging disabled trong release theo policy |

**Không** tự tiêm bearer token vào URL query để WebView dùng đăng nhập; URLs có thể xuất hiện trong history, proxy/log, referral hoặc screenshots.

### 9.5. Clipboard, screenshot và notification previews

Một chuỗi nhạy cảm bị copy hoặc chụp màn hình có thể thoát khỏi app sandbox. Test các luồng có dữ liệu nhạy cảm: có thật sự cần nút copy? thông báo khóa màn hình có hiện số thiết bị/tọa độ không? Màn hình Android có dùng `FLAG_SECURE` ở nơi chính sách yêu cầu không? **FLAG_SECURE không phải giải pháp chống tất cả cách chụp bằng camera ngoài/OS đã bị kiểm soát**; phải kết hợp data minimization và permission model.

### 9.6. Bằng chứng test IPC

Một test có ích gồm **caller identity/capabilities**, dữ liệu synthetic, component target, expected reject/authorize, **side effects** sau call và log đã sanitize. Nếu một Intent đưa tới màn form A trong account B nhưng chưa kịp hiển thị ảnh, vẫn cần kiểm local storage/backend **không nhận request/ghi dữ liệu trái scope**.

## 10. iOS: entitlements, Keychain, Data Protection và ATS

### 10.1. Entitlements là quyền năng của binary đã ký

Khác với một file cấu hình mẫu trong repo, entitlements cuối cùng là một phần của signing/provisioning. Kiểm ít nhất:

- App ID/bundle identifier và team đúng distribution target.
- Keychain access groups đúng nhu cầu, không chia sẻ ngoài app group chủ ý.
- App Groups dùng để chia sẻ file/DB chỉ với extensions hợp lệ.
- Associated Domains phù hợp Universal Links được sở hữu/kiểm soát.
- Push notifications, background modes và capabilities chỉ được bật khi cần.
- Development-only entitlements/debug settings không rơi vào distribution.

Một extension (share/widget/notification) có **vòng đời và sandbox riêng**. Khi dùng App Groups, cần test **đúng quyền truy cập file, account partition, cleanup và migration**, không xem chia sẻ container là tiện lợi không có rủi ro.

### 10.2. Keychain và class accessibility

`Keychain` cung cấp lưu trữ secrets có kiểm soát bởi OS, với thuộc tính accessibility ảnh hưởng truy cập sau lock/reboot. Chọn class theo **threat model, trải nghiệm và background requirement**:

| Thuộc tính/chiến lược | Phù hợp khi | Điều cần test |
| --- | --- | --- |
| `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` | Secrets cần chỉ đọc khi thiết bị đang mở khóa; không migrate | App background khi locked, restore/migration |
| `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` | Tác vụ nền cần đọc secret sau lần mở khóa đầu kể từ reboot | Reboot-before-unlock, background transfers, device-only |
| User-presence/biometric access control | Local action cần xác nhận hiện diện khi policy yêu cầu | Hủy biometric, enroll changes, passcode fallback |
| Access group có chủ ý | App và extension cần dùng chung | Least privilege, logout propagation |

Đây là **ví dụ thuộc tính**, không có class duy nhất đúng cho mọi token. Một refresh token cấp quyền server cần **rotation/revocation**, Keychain accessibility không thay server session lifecycle. Kiểm device lock/reboot bằng **thiết bị thật** khi simulator không phản ánh đủ hành vi.

### 10.3. Ví dụ Swift kiểm truy cập Keychain không ghi token

~~~swift
import Foundation
import Security

enum SecureStoreError: Error {
    case badStatus(OSStatus)
}

func readCredential(
    account: String,
    service: String
) throws -> Data? {
    let query: [CFString: Any] = [
        kSecClass: kSecClassGenericPassword,
        kSecAttrAccount: account,
        kSecAttrService: service,
        kSecMatchLimit: kSecMatchLimitOne,
        kSecReturnData: true
    ]
    var result: CFTypeRef?
    let status = SecItemCopyMatching(
        query as CFDictionary,
        &result
    )
    if status == errSecItemNotFound { return nil }
    guard status == errSecSuccess else {
        throw SecureStoreError.badStatus(status)
    }
    return result as? Data
}
~~~

**Giới hạn:** đây là **hàm đọc** một item được tạo từ flow khác; snippet không triển khai thêm/xóa, access group, migration, refresh rotation, actor/concurrency hoặc error UX. Không in `result`/token/bytes vào log. Nếu một item mất sau restore hoặc không khả dụng do thiết bị khóa, app phải xử lý **reauthentication có kiểm soát**, không tự fallback plaintext storage.

### 10.4. Data Protection và tệp offline

Đối với SQLite, ảnh staged và tài liệu offline, xem xét file protection class phù hợp và **khả năng truy cập khi background/locked**. Chọn bảo vệ mạnh nhưng không làm worker cố mở file lúc khóa rồi ghi nhầm thành “upload completed”. Test:

- Truy cập file khi device locked/unlocked.
- Background URLSession upload có cần file còn đọc được theo contract không.
- Restore/new device khi Keychain device-only không migrate.
- Cleanup file khi logout/delete account và khi upload ACK.
- Snapshot/screenshots/logs có lộ file path/data không.

**Không** giả mọi NSData/SwiftData/Core Data store đều tự mã hóa theo yêu cầu sản phẩm chỉ vì nằm trong iOS sandbox; xét OS file protection, database encryption nếu cần, backup và key lifecycle.

### 10.5. App Transport Security (ATS)

`ATS` giúp áp chính sách network cho nhiều kết nối do Foundation thực hiện. Kiểm `Info.plist` **cuối cùng**:

- Không bật `NSAllowsArbitraryLoads` chỉ để dev proxy hoạt động rồi quên xóa.
- Domain exceptions có mục đích, giới hạn và review theo SDK/OS.
- TLS chain/hostname validation không bị bỏ qua ở custom `URLSessionDelegate`.
- Certificate pinning (nếu triển khai) có rotation/fallback và incident recovery.
- Test thật trên network bị lỗi, stale cert, captive portal/retry, không chỉ Wi-Fi tốt.

Một ATS exception có thể hợp lệ cho resource cụ thể theo policy, nhưng phải có **risk owner và evidence**. Ngược lại bật ATS mặc định không chứng minh app đã kiểm đúng authorization của API.

### 10.6. Release signing, provisioning và symbols

Kiểm artifact `.ipa` có bundle ID, code signing, entitlements, provisioning distribution và version/build number đúng. Cấu hình debug instrumentation, test server hoặc fake tokens không có trong release path. dSYM/symbols cần phục vụ crash diagnostics nhưng phải được quản lý theo quyền riêng tư và không phát tán nhạy cảm.

Không chia sẻ production signing private key hoặc App Store Connect credentials trong báo cáo bảo mật. Nên dùng CI signing có quyền tối thiểu, audit access, key rotation/recovery và release approval theo chính sách tổ chức.

## 11. iOS: Universal Links, WKWebView, extensions và background work

### 11.1. Universal Link là hành vi điều hướng, không cấp quyền dữ liệu

Một Universal Link có thể mở app vào một record ID. Test:

1. Associated domains/app-site association đúng trên domain thuộc quyền quản lý.
2. Path/host/scheme hợp lệ; không chấp nhận URL từ domain gần giống.
3. Trước login: không hiển thị dữ liệu protected.
4. Sau login: server kiểm tenant/role cho record.
5. App mở link A rồi logout/login B: stale A result không apply.
6. Link bị revoke/xóa: UX safe-not-found/forbidden, không hiển thị cached dữ liệu trái quyền.

Một URL được OS phân tuyến đến app **không phải** bearer authorization token. Nếu sử dụng custom URL schemes, coi input là **có thể được các ứng dụng khác tạo ra**, cần validation nghiêm hơn, không tin nguồn chỉ từ app caller.

### 11.2. WKWebView: giới hạn navigation và script message handlers

`WKWebView` có thể dùng script bridges/message handlers cho tính năng hybrid. Kiểm:

- Có cần JavaScript và injected scripts không?
- Origins/hosts nào được phép gọi native handler?
- Message body được validate theo schema và user session chưa?
- Handler có tham chiếu dài hạn giữ `UIViewController` hoặc token không?
- Có chia sẻ cookies/website data với trang không tin cậy không?
- Navigation tới external websites có mở ngoài app theo policy không?
- Có dữ liệu nhạy cảm trong URL, local storage hoặc console log không?

Nếu một trang không tin cậy có thể gửi message để “đọc file offline” hoặc “submit record” mà native layer không kiểm quyền, đó là **trust-boundary bypass** dù server vẫn cần chặn bằng authorization.

### 11.3. App Extensions/App Groups

Widget/share extension có thể đọc container chung nếu App Groups được bật. Test **quyền chia sẻ dữ liệu tối thiểu**, account switching, stale caches, migration và cleanup. Khi extension được gọi ngoài foreground app, không giả main scene đã đăng nhập hoặc có token sẵn trong memory. Thay vì expose nguyên DB, cân nhắc một cache dữ liệu **đã giới hạn** và có version/scope.

### 11.4. Notification Service Extension và payload privacy

Push payload có thể xuất hiện trên thiết bị/OS surfaces trước khi ứng dụng kiểm user session. Tránh đặt ghi chú hiện trường/ảnh ký số/token trong notification; dùng generic title và **opaque record ID**, rồi khi user mở app hãy xác minh quyền. Test lock screen preview, notification history, account logout và remote revoke.

Nếu extension tải ảnh để tạo notification preview, file tạm/URL grants và network credentials phải có vòng đời rõ; không nhúng secret cố định vào extension bundle.

### 11.5. BGTaskScheduler và background URLSession

Khi app upload ảnh:

- Request BGTask **không** có nghĩa hệ điều hành đã chạy task.
- Background URLSession có chính sách file-based transfers phù hợp, nhưng không có cam kết thời gian tuyệt đối.
- Source file cần tồn tại đủ lâu và được bảo vệ theo file protection class tương thích.
- Token có thể expired/revoked khi background worker bắt đầu.
- App bị terminate hoặc user logout giữa chừng phải có **outbox operation ID** và ownership guard.
- Callback hoàn tất lúc account khác đang active không được ghi dữ liệu sai tenant.

Test behavior trên device/OS hỗ trợ, không suy từ simulator duy nhất. **Security property** quan trọng là đúng quyền và không mất/tăng side effects khi retry, không phải luôn hoàn tất trong x giây.

## 12. Kiểm thử đăng nhập, phiên, refresh, logout và sinh trắc học

### 12.1. Một login flow có nhiều trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Authenticating: user begins sign-in
    Authenticating --> SignedIn: authenticated session accepted
    Authenticating --> SignedOut: error/cancel
    SignedIn --> Refreshing: access token expires
    Refreshing --> SignedIn: rotated/valid session
    Refreshing --> ReauthRequired: refresh revoked/expired
    SignedIn --> SignedOut: logout + local cleanup
    ReauthRequired --> Authenticating: user reauthenticates
    ReauthRequired --> SignedOut: user cancels
~~~

Nếu app dùng OAuth 2.0/OIDC cho native clients, lựa chọn flow hiện hành phù hợp như **Authorization Code + PKCE** và OS browser/app-auth integrations thường được ưu tiên hơn việc tự đưa password vào một embedded WebView. Không nhúng client secret có thể tin cậy vào mobile binary; mobile app là **public client** khi nằm trong tay người dùng.

### 12.2. Những câu hỏi session bắt buộc

| Kịch bản | Expected security behavior |
| --- | --- |
| Access token expired | Retry/refresh có giới hạn, không hiển thị success giả |
| Refresh token revoked | Reauthentication; không tự chấp nhận cache như authorization |
| Nhiều requests đồng thời đòi refresh | Không phát nhiều refresh races làm invalid token mới |
| 401 từ server | Phân biệt auth required với transient network error |
| 403 từ server | Forbidden, không retry mù và không lộ cached protected data |
| Logout account A | Xóa/hủy đúng A session và xử lý pending work theo policy |
| Login account B ngay sau A | Không apply A callback/token/DB rows/notification vào B |
| Device clock sai | Không tự coi token valid chỉ dựa wall clock client |
| App restore backup trên máy mới | Không reuse bí mật/device-bound key sai |
| Server revoke user permission | API từ chối; client không dùng local admin flag làm thẩm quyền |

#### Token opaque và JWT: không tự suy quyền từ payload

Access token có thể là **opaque token** hoặc **JWT (JSON Web Token)** theo hệ thống danh tính; không phải mọi hệ thống đều dùng JWT. Một JWT có thể được **decode ra JSON** mà chưa chứng minh chữ ký hoặc tính hợp lệ. Vì thế, client có thể đọc các thông tin không nhạy cảm để phục vụ trải nghiệm theo policy, nhưng **không được xem các claim tự đọc như bằng chứng phân quyền cuối cùng**. Backend/resource server phải validate token theo protocol, ví dụ:

- Chữ ký/khóa và **thuật toán được cho phép**, không chấp nhận algorithm/key không đúng policy.
- `iss` (issuer), `aud` (audience), `exp`, `nbf` và các claims liên quan theo cấu hình hệ thống.
- Tenant, scopes, roles, resource ownership và trạng thái revoke/session theo **server authorization policy**, không chỉ `role=admin` trong UI.
- Kế hoạch rotation signing keys/JWKS cache và xử lý network failure có giới hạn.
- Không lưu/log raw JWT: dù payload có thể đọc được, token vẫn có thể là **bearer credential** và chứa PII.

**Negative test:** token có audience/issuer không đúng, hết hạn, chưa có hiệu lực, hoặc quyền bị revoke phải bị **server** từ chối theo contract; một sửa đổi không hợp lệ ở token không được vượt kiểm chữ ký. Với opaque token, resource server cần dùng cơ chế validation/introspection phù hợp, không cố parse như JWT. Không dùng local device wall clock hoặc decoded JWT claims để tự phê duyệt quyền ghi biên bản.

### 12.3. Refresh và rotation là protocol, không chỉ một API call

Token rotation có thể làm token trước đó vô hiệu theo server policy. Khi hai background/foreground requests cùng refresh:

1. Cần một **coordinator** hoặc concurrency policy tránh race.
2. Persist token mới theo storage/atomicity policy trước khi mở lại requests phụ thuộc.
3. Không ghi refresh token vào log, crash telemetry hoặc URL.
4. Sau refresh fail do revoked, không retry vô hạn như 503.
5. Không chuyển session identity chỉ vì response đến muộn sau logout.

**Test xác minh** nên có fake clock và server token service thật trong staging cho state transitions; một unit test mock luôn trả 200 không đủ.

### 12.4. Sinh trắc học không thay authentication và authorization

Android `BiometricPrompt` và iOS `LocalAuthentication` hỗ trợ **xác nhận người đang tương tác hoặc mở khóa key/operation local**. Chúng không tự nói backend record INSP-204 thuộc tenant nào, không thay sign-in hợp lệ và không bảo đảm tài khoản cũ vẫn được phép truy cập.

Test:

- User cancel/fail/lockout và fallback theo policy.
- Biometric enrollment changes, device reboot/lock.
- Đúng key/secret được protected, không chỉ hiển thị prompt trước khi dùng plaintext token.
- Account switch khi biometric prompt đang mở.
- Logout/revocation không bị “unlock local” vượt qua.

Nếu security policy yêu cầu **strong biometric + hardware-backed key**, cần kiểm capability thực của từng OS/device, không xem một lần prompt success trên emulator là bằng chứng hardware bảo vệ.

### 12.5. Đối soát session state, cache và backend

Với account A:

~~~text
UI session generation = A-gen-7
API Authorization context = A token
Local DB partition = TENANT-NORTH
Pending upload owner = A / TENANT-NORTH
Image cache scope = A
~~~

Sau khi login B:

~~~text
UI session generation = B-gen-1
API Authorization context = B token
Local DB partition = TENANT-SOUTH
Pending operation A = isolated/paused/cancelled per policy
Image cache scope = B
Late callback from A = ignored; not written into B state
~~~

Không đồng bộ các thành phần này chỉ bằng **biến global `currentUser`** nếu callbacks/task đã giữ context cũ. Dùng snapshot/owner của operation và guard session generation, kết hợp backend authorization.

## 13. API security: object authorization, role, tenant và idempotency

### 13.1. Authentication thành công không có nghĩa object được phép truy cập

Một access token hợp lệ chứng minh **identity/session context** theo contract, không tự cấp quyền tới mọi `recordId`. Backend cần kiểm:

- **Object-level authorization:** INSP-204 có thuộc tenant/account được phép không?
- **Action-level authorization:** role INSPECTOR có được approve/delete không?
- **Field-level authorization:** user được thay status/owner/tenant hay chỉ được sửa notes?
- **Relationship validation:** asset có thực sự thuộc biên bản và tenant đó không?
- **Workflow state:** revision/status có cho phép chuyển trạng thái không?
- **Rate/size/resource limits:** payload/file không làm cạn tài nguyên.

Các lỗi phổ biến được gọi theo nhóm như **BOLA/IDOR**; tên gọi không thay expected behavior cụ thể theo API contract. Một bài kiểm chỉ tìm HTTP 403 chưa đủ nếu response body hoặc side effect vẫn lộ dữ liệu.

### 13.2. Matrix A/B và quyền vai trò

| Caller | Hành động | Mục tiêu | Kết quả mong muốn |
| --- | --- | --- | --- |
| INSPECTOR-A | Read | INSP-204/A | Thành công nếu vai trò được phép |
| INSPECTOR-B | Read | INSP-204/A | Deny/not-found theo contract, **không data A** |
| INSPECTOR-B | Update | INSP-204/A | Deny, **không DB change** |
| INSPECTOR-A | Read | INSP-305/B | Deny/not-found theo contract |
| INSPECTOR-A | Approve | INSP-204/A | Deny nếu role INSPECTOR không được approve |
| REVIEWER-NORTH | Approve | INSP-204/A | Thành công khi state/revision hợp lệ |
| REVIEWER-NORTH | Approve | INSP-305/B | Deny dù role là reviewer |
| Unauthenticated | Read/Update | INSP-204/A | Auth required |

**Không** dùng “record ID không đoán được” làm control thay quyền ở server. Một URL có UUID vẫn có thể bị copy hoặc lộ; mỗi request/operation phải có kiểm authorization.

### 13.3. Unit tests và server integration tests khác nhau

Ví dụ pseudocode test contract:

~~~text
Given:
  A token for TENANT-NORTH
  B token for TENANT-SOUTH
  INSP-204 owned by NORTH at rev7
When:
  B attempts to update INSP-204 using test API
Then:
  response = deny/not-found per documented contract
  response body contains no protected A fields
  database INSP-204 remains rev7 and unchanged
  operation ledger has no applied side effect for B
  sanitized audit event records forbidden attempt
~~~

Quan trọng: bài test cần chạy trên sandbox/API thật; **không** dùng mock backend luôn trả 403 để kết luận server đã đúng. Với event streaming, cache/CDN và các tác vụ bất đồng bộ, kiểm side effect sau khoảng chờ có giới hạn và evidence đủ tính nhân quả.

### 13.4. Mass assignment và field permissions

Client có thể gửi JSON bao gồm `tenantId`, `ownerId`, `role`, `status` ngoài các trường người dùng được sửa. Backend không được bind mọi field vào model rồi cho client đổi quyền. Test dùng payload hợp lệ nhưng chứa **trường không được sửa** và xác minh server **bỏ qua/từ chối theo contract**, không âm thầm thay owner/role.

Không cần tải toàn bộ production schema để thử; dùng test model/fixture trong phạm vi đã được cấp quyền.

### 13.5. Idempotency và retry không được làm sai authorization

Một operation ID ổn định tránh ghi trùng khi timeout sau server commit. Nhưng **idempotency không phải authorization**:

- Key phải được liên kết với **đúng principal/tenant, action và semantics payload** theo thiết kế backend.
- Hai accounts không được dùng cùng operation ID để đọc lại response protected của nhau.
- Request retry sau logout phải kiểm credential/tenant hiện thời và policy của operation cũ.
- Backend ledger không được trả “ALREADY_APPLIED” kèm data tenant A cho B.
- Việc trả same result cho **cùng owner và cùng operation** phải được kiểm bằng test có backend state.

Một server trả idempotency response trước khi authorization có thể vô tình lộ kết quả cũ. Thứ tự/quan hệ các checks phải được xác minh ở backend, không chỉ ở mobile worker.

### 13.6. Version conflict và error handling

| Trường hợp | Nhóm kết quả | Yêu cầu bảo mật/tính toàn vẹn |
| --- | --- | --- |
| 401 | Auth required/expired | Không loop refresh vô hạn; không log token |
| 403 | Permission denied | Không retry như lỗi mạng; không tiết lộ record |
| 404 | Not found hoặc che giấu resource theo contract | Không phân biệt tồn tại ngoài quyền nếu policy yêu cầu |
| 409 | Revision/workflow conflict | Không ghi đè dữ liệu mới; reconcile có quyền |
| 429 | Rate limited | Retry/backoff có giới hạn, không phát tán PII |
| 5xx/503 | Backend unavailable | Không tự coi operation failed permanently hoặc applied |
| Timeout | Kết quả remote có thể **không biết** | Retry cùng stable op ID theo idempotency contract |

Một HTTP 200 không tự chứng minh DB đã commit nếu API contract/response xử lý sai; cần server-side ledger/test assertion phù hợp.

### 13.7. Object storage và private media URLs

Một ảnh `ASSET-204` có thể nằm trên object storage/CDN. Test:

- Server chỉ cấp URL/token truy cập ảnh khi caller được quyền.
- Signed URL có expiry/scope phù hợp, không lộ trong log/analytics.
- Ảnh bị revoke/xóa không vẫn đọc được trái policy qua cache/CDN.
- Không dùng public bucket hoặc guessable path để vượt object authorization.
- Logout/account switch không tái sử dụng cache ảnh A cho B.
- Metadata EXIF đã được xử lý theo product/privacy policy trước chia sẻ.

Nếu signed URL đã phát hành có thời hạn, cần mô tả **khả năng revoke thực tế và residual exposure**, không chỉ nói “server đã cấm nên URL cũ lập tức không còn dùng được” khi CDN có TTL riêng.

## 14. Network: TLS, certificate validation, pinning và API transport

### 14.1. TLS bảo vệ kênh, không bảo vệ logic sai quyền

Một kết nối HTTPS hợp lệ có thể gửi request hoàn toàn trái quyền hoặc token đã bị lộ. Vì vậy cần song song:

1. **Transport correctness:** HTTPS, TLS chain, hostname, redirect, safe error.
2. **API correctness:** authentication, object authorization, request validation.
3. **Client lifecycle correctness:** không log secrets, không retry sai, account binding.
4. **Release config correctness:** debug trust exceptions không nằm trong binary release.

Một network interceptor test trong lab có thể quan sát plaintext **trên thiết bị thử có ủy quyền**, nhưng không đồng nghĩa traffic production đã bị lộ; phải đánh giá mức độ thực tế và security posture.

### 14.2. Negative tests cho TLS

| Test | Expected |
| --- | --- |
| Endpoint dùng HTTP cleartext ngoài ngoại lệ | Reject theo release policy |
| TLS server với chain không tin cậy | Reject, không fallback bỏ xác thực |
| Hostname mismatch | Reject |
| Certificate expired/revoked theo khả năng stack/policy | Reject hoặc hành vi đã định, không silently accept |
| Redirect HTTPS → HTTP | Không chuyển credentials/payload nhạy cảm qua cleartext |
| Corporate proxy/dev CA được tin trong debug | Không tự tồn tại như trust exception rộng ở release |
| Network offline/captive portal | Safe error/UX, không vô hiệu certificate checks |
| Retry qua network change | Không gửi token vào wrong host, operation ownership vẫn đúng |

Kiểm trên build release-like và tập trung **kết quả xác thực TLS**, không yêu cầu làm thử nghiệm mạng nguy hiểm ngoài lab.

### 14.3. Certificate pinning: trade-off rõ ràng

Pinning có thể giảm một số kiểu rủi ro trust-chain nhưng tạo **rủi ro vận hành**: server key rotation, đổi CA, recovery, corporate proxy, CDN rollout, app phiên bản cũ. Nếu dùng:

- Pin **đối tượng phù hợp theo kiến trúc** (thường public key/SPKI) bằng SDK đáng tin.
- Có kế hoạch thay pin/backup pin, version lifecycle và test certificate rotation.
- Có on-call/runbook khi pin fail; không “fallback trust all” để cứu hệ thống.
- Không đặt một pin không thể cập nhật rồi coi availability loss là lỗi nhỏ.
- Theo dõi tác động privacy/performance và tập client lâu không cập nhật.

Pinning **không bắt buộc cho mọi ứng dụng** và không thay authorization. Nếu không dùng pinning, đó không tự là một vulnerability khi TLS validation chuẩn và threat model không yêu cầu pinning.

### 14.4. Retry phải giữ security context

Khi app mất mạng rồi gửi lại:

~~~text
operation.id = OP-UPLOAD-204-1 (stable)
operation.owner = INSPECTOR-A / TENANT-NORTH
attempt.request_id = new per attempt
auth.context = valid credential for authorized owner
backend.authorization = rechecked every attempt
result.application = only if scope/revision still matches
~~~

Không cho worker tự mượn token của account B đang đăng nhập để gửi operation A, cũng không tự gộp hai operation có cùng file hash nhưng khác tenant. Nếu operation A phải chờ A reauthenticate, UI nên hiển thị trạng thái pending an toàn thay vì âm thầm ghi dưới B.

### 14.5. Network diagnostics không được biến thành nguồn rò

Ở release, log/metrics nên giữ **route template** (không full URL query), HTTP method/status, duration từ monotonic clock, retry count, safe error code, opaque request ID. Không log `Authorization`, signed media URL, cookies, raw JSON notes hoặc ảnh. Kiểm third-party logging/interceptors và crash/analytics SDK, không chỉ logger tự viết.

## 15. Ảnh, camera, location, thông báo và quyền riêng tư

### 15.1. Quyền truy cập tối thiểu theo hành động

Android Photo Picker/iOS PhotosPicker có thể cho người dùng chọn nội dung mà ứng dụng không cần quyền thư viện ảnh toàn bộ. Camera/location/notifications là các permission domains khác nhau. Test:

- Chưa cấp quyền, từ chối, “chỉ lần này” hoặc limited photo access.
- Thay đổi quyền trong Settings khi app chạy nền/foreground.
- Không yêu cầu vị trí nền khi chỉ cần chụp ảnh một lần.
- Fallback khi không có camera hoặc media provider trả file lỗi.
- Xin lại quyền theo UX/chính sách, không ép người dùng cấp quyền rộng khi tính năng có thể hoạt động hạn chế.

**Runtime permission được cấp không phải quyền truy cập mọi file**; URI/Photos provider có vòng đời và phạm vi riêng.

### 15.2. EXIF và location metadata

Một ảnh có thể chứa GPS, thời gian chụp, model thiết bị và thông tin khác. Trước upload/chia sẻ:

1. Xác định metadata nào nghiệp vụ thật sự cần.
2. Nếu không cần GPS, loại khỏi bản phân phối theo policy, không chỉ ẩn trong UI.
3. Kiểm file **đầu ra thực** bằng metadata parser/test, không dựa checkbox “Remove metadata” trong view.
4. Test orientation vẫn đúng sau khi xử lý EXIF.
5. Phân biệt original nội bộ cần lưu theo retention với bản share/upload được giảm thông tin.
6. Không log nguyên EXIF hoặc full file paths.

Nếu sản phẩm cần GPS làm bằng chứng kiểm tra, phải có chính sách consent/authorization/retention và đối soát đúng nguồn; không tự loại dữ liệu quan trọng chỉ để đạt một test chung.

### 15.3. Photo URI, file tạm và tác vụ nền

Android `content://...` grant và file tạm từ PhotosPicker/iOS `Transferable` có thể không còn khi process restart. Nếu outbox cần gửi ảnh khi offline kéo dài, stage một **app-owned durable file** hợp lệ, có ownership/scope, giới hạn dung lượng và file-protection/encryption policy phù hợp. Không đưa URI/file path vào logs như secretless value mặc định.

**Security test oracle:** sau logout A, một file staged A không được mở/đưa vào UI B; nếu worker vẫn xử lý A theo policy, phải dùng đúng A authorization context và backend recheck. Cache thumbnail A không chứng minh original đã được upload hoặc có quyền hiện ở B.

### 15.4. Notifications và lock-screen privacy

Notification có thể hiển thị khi app chưa unlock. Tránh gửi ghi chú nhạy cảm/địa chỉ hiện trường hoặc signed image URLs trong payload. Test lock-screen display, notification extensions, deep link open với account khác và server permission revoked. Không xem OS notification identifier là security token.

### 15.5. Screenshot, clipboard và analytics

Các yếu tố này cần **threat model**:

- Android có thể dùng `FLAG_SECURE` trên màn cực nhạy, nhưng không ngăn mọi đường chụp/OS đã bị kiểm soát.
- iOS có thể che nội dung nhạy cảm khi app chuyển scene/background theo policy, nhưng phải test screenshot/app switcher behavior trên OS mục tiêu.
- Clipboard có thể được OS/ứng dụng khác truy cập tùy nền tảng; không copy token/credential mặc định.
- Analytics chỉ thu event/ID có thể biện minh, không thu raw text/image/EXIF hoặc URL ký số.
- Quy trình data deletion phải tính local DB, cache, media staging, remote storage và retention của telemetry theo chính sách.

Các biểu mẫu store về quyền riêng tư và dữ liệu thu thập phải phản ánh **thực tế app và SDK bên thứ ba**, không chỉ những dữ liệu do app code trực tiếp thu.

## 16. Offline-first, retry, background và tính toàn vẹn dữ liệu

### 16.1. Lỗi security dễ ẩn trong trạng thái “đang chờ”

Ứng dụng offline cần lưu draft và outbox; khi online, worker sẽ gửi. Nhưng:

- Dữ liệu tồn tại trên thiết bị lâu hơn dự tính.
- Session có thể hết hạn trước khi worker chạy.
- Account active có thể thay đổi.
- URI/photo permission có thể bị thu hồi.
- HTTP timeout có thể xảy ra **sau server commit**.
- Các câu trả lời API đến muộn có thể overwrite state mới.
- Logout/delete account cần xử lý files/keys/op ledger theo policy.

Vì vậy threat model phải bao gồm **vòng đời của dữ liệu và operation**, không chỉ thời gian app ở foreground.

### 16.2. Sơ đồ operation an toàn

~~~mermaid
sequenceDiagram
    participant UI as Mobile UI A
    participant DB as Local secure store
    participant W as Background worker
    participant API as Authenticated backend
    participant B as UI account B
    UI->>DB: Stage A operation + asset file
    DB-->>UI: PENDING_SYNC
    UI->>UI: Logout A
    B->>B: Login account B
    W->>DB: Read operation owner A
    W->>W: Check A credential and policy
    alt Valid A context
        W->>API: Submit A operation ID
        API->>API: Recheck tenant/role + idempotency
        API-->>W: Canonical ACK
        W->>DB: Persist ACK under A scope
    else Context invalid
        W->>DB: Keep paused/re-auth status safely
    end
    DB--xB: Never merge A result into B UI
~~~

**Không có yêu cầu** app phải tiếp tục gửi operation A khi A đã logout; đây là quyết định policy. Điều bắt buộc về security là **không tự gán owner B cho operation A**, không dùng B token và không làm rò kết quả A.

### 16.3. Kiểm lost ACK và idempotency ledger

Kịch bản:

~~~text
1. A submits OP-UPLOAD-204-1.
2. Backend validates A rights, commits operation once.
3. HTTP response is lost; mobile sees timeout/unknown.
4. Mobile persists pending state, no fake success.
5. Retry same operation ID with authorized A context.
6. Backend recognizes already-applied result under A.
7. Client persists canonical ACK and cleans staged file by policy.
~~~

**Negative path:** B thử yêu cầu cùng operation ID nhưng không có quyền A. Backend phải từ chối theo authorization; **không** trả protected A result chỉ vì ledger thấy duplicate. Kiểm cả response và durable ledger/DB, không chỉ mobile logs.

### 16.4. Kiểm account switch với callback đến muộn

Các test chạy được nên có **controllable delayed responses**:

- A tải INSP-204, response bị giữ tại test server.
- A logout; B login; UI state và cache scope chuyển B.
- Server trả response A lúc này.
- Client **không** gắn record/ảnh A vào B UI hoặc B local DB.
- Nếu operation A vẫn tồn tại, nó ở partition A và có policy chờ reauth/purge rõ.
- B có thể mở INSP-305 bình thường; không bị kẹt do A worker.

Đây là lỗi kết hợp **concurrency + privacy + authorization**, có thể không xuất hiện trong SAST nhưng phải có integration test.

### 16.5. Offline storage không nên phụ thuộc vào cache evictable

Nếu original pending-upload photo nằm duy nhất ở `cacheDir/Library/Caches`, OS có thể xóa trước khi worker chạy. Tính bền vững là **integrity/availability requirement**. Dùng app-owned durable staging file có protection/retention phù hợp, không giữ file mãi mãi sau ACK. Khi memory pressure, dọn decoded thumbnail cache chứ không xóa outbox/file nguồn bừa bãi.

### 16.6. App bị terminate và session bị revoke

Worker không thể dựa vào Activity/SwiftUI scene reference hoặc token chỉ tồn tại trong RAM. Sau relaunch:

1. Tải lại operation metadata theo owner/tenant.
2. Kiểm token/credential có thể truy cập và hợp lệ theo API policy.
3. Nếu cần reauth, đưa về pending authentication, không trả success giả.
4. Đối soát server ledger khi timeout/unknown remote result.
5. Không mở file của scope khác nếu shared storage chưa được partition.

Không giả Android `onDestroy` hoặc iOS task expiration callback chắc chắn chạy trước OS process kill; correctness phải dựa vào lưu bền và state machine.

## 17. CI, ký phát hành, phân phối và khả năng rollback

### 17.1. Có nhiều artifacts khác nhau, không chỉ source code

Android có các variants debug/release, APK/AAB và config theo flavor; iOS có scheme/configuration, IPA, entitlements và App Store/TestFlight workflows. **Build được test** phải là artifact cùng nguồn/đặc tính security với artifact đưa store hoặc có bằng chứng provenance và delta review rõ.

Kiểm:

- CI lấy đúng commit/tag, dependency locks và kiểm integrity.
- Build identifiers/hashes được ghi vào test report.
- Không đưa debug signing keys/endpoint trust-all vào production.
- Signing credentials có role/permission tối thiểu và audit.
- Artifacts chỉ được publish sau mandatory gates.
- Phát hành qua store có staged rollout/rollback plan tùy nền tảng.

### 17.2. Một pipeline security gate minh họa

~~~mermaid
flowchart TD
    PR["PR / commit"] --> FAST["SAST + secrets + unit security"]
    FAST --> BUILD["Deterministic release-like build"]
    BUILD --> SCA["SCA/SBOM/license/policy"]
    BUILD --> BIN["Merged manifest/entitlements/binary inspection"]
    BIN --> IT["Backend auth and A/B integration"]
    SCA --> DEVICE["Device security regression suite"]
    IT --> DEVICE
    DEVICE --> REG["Risk register / findings triage"]
    REG --> DEC{"Mandatory gates pass?"}
    DEC -->|No| STOP["STOP SHIP + remediation"]
    DEC -->|Yes| REVIEW["Security/risk/release approval"]
    REVIEW --> SIGN["Signed artifact + provenance"]
    SIGN --> ROLL["Staged rollout and monitor"]
~~~

Đây là **quy trình**, không phải một file CI chạy được. Các nhánh song song/điều kiện phê duyệt phụ thuộc hạ tầng của đội ngũ, nhưng không nên **ký/phát artifact mới sau khi test bản khác** mà không có kiểm soát về source/version.

### 17.3. Các gate tự động có ý nghĩa

| Gate | Điều kiện ví dụ | Phải có exception path? |
| --- | --- | --- |
| Secret scanning | Không có usable secret không được xử lý | Triage và revoke theo incident, không waive tùy tiện |
| Dependency policy | Không có finding nghiêm trọng còn reachable trái policy | Có risk assessment và owner theo policy |
| API authz tests | A/B/role checks không fail | **Fail = stop-ship** theo mô hình bài |
| Security unit/integration | Mandatory tests PASS | Failure có root cause, không bỏ test im lặng |
| Android/iOS release config | Không debug trust/permissions lạ | Delta review nếu exceptions hợp lệ |
| Artifact signing/provenance | Hash/signing/entitlements đúng | Không phân phối artifact không hợp lệ |
| Privacy declarations | Phù hợp SDK/data thực tế | Review bắt buộc trước submission |
| Residual risk approval | Không còn stop-ship; exceptions đúng hạn | Chỉ người được phân quyền approve |

Đừng cho phép engineer chỉ đổi severity của scanner từ Critical thành Low để làm pipeline xanh. Cần **evidence và independent reviewer**.

### 17.4. Mobile rollback có giới hạn

Một bản mobile đã cài không phải lúc nào có thể thu hồi ngay như backend deployment. Vì vậy security release plan cần:

- Backend authorization luôn an toàn độc lập với client.
- Feature flag/kill switch cho các flow có rủi ro cao (được thiết kế từ trước).
- API version compatibility và cơ chế từ chối client quá cũ nếu policy yêu cầu.
- Remote revoke/rotate credentials và khóa quyền khi xảy ra sự cố.
- Staged rollout để giảm phạm vi tác động và monitor dấu hiệu lạm dụng.
- Runbook người chịu trách nhiệm, điều kiện tạm dừng rollout và thông tin tới các bên.

Một kill switch phải được **test**; nếu nó chỉ ẩn nút UI nhưng endpoint vẫn cho gọi trái quyền thì không phải kiểm soát bù trừ an toàn.

## 18. Dynamic testing, resilience và giới hạn của thiết bị đã bị kiểm soát

### 18.1. Dynamic test không đồng nghĩa scan toàn hệ thống

Dynamic Application Security Testing (DAST), mobile instrumentation và runtime inspection có ích để quan sát:

- Request/response đúng schema và authorization.
- Dữ liệu secrets có đi vào logs, local files, screen hoặc network ngoài dự kiến.
- Hành vi trước các input bất thường hoặc permission bị từ chối.
- Component/URL handler xử lý external input thế nào.
- App khi debugger/instrumentation được attach trong **lab được cấp phép**.
- Process death, account switch, background task và race conditions.

Không kiểm thử hệ thống/thiết bị/tài khoản không được phép. Các kỹ thuật đánh giá resilience chỉ nên sử dụng trên môi trường kiểm soát, không gửi payload làm ảnh hưởng dịch vụ của bên khác.

### 18.2. Sự hiện diện của root/jailbreak không tự chứng minh compromise

Một số sản phẩm áp dụng root/jailbreak detection, debugger detection, code obfuscation, runtime anti-tamper hoặc device attestation (ví dụ **Play Integrity** trên Android, **App Attest/DeviceCheck** trên iOS khi phù hợp). Các tín hiệu này:

- Có thể tăng **chi phí tấn công** hoặc hỗ trợ đánh giá rủi ro device/session.
- Có khả năng false positive, không bao quát mọi thiết bị và có điều kiện network/availability.
- **Không thay server-side authorization**, session binding hay bảo mật API.
- Cần quyết định UX nếu thiết bị không hỗ trợ attestation hoặc dịch vụ báo lỗi.
- Cần ghi mức residual risk, hạn chế phát hiện và quyền riêng tư.

Không giả một attestation token tự chứng minh người dùng sở hữu record. Đội ngũ cần kiểm định verify phía backend, freshness/replay policy và rate limits theo tài liệu của nền tảng.

### 18.3. Kiểm resilience mà không làm hỏng sản phẩm

| Câu hỏi | Test an toàn được cấp phép | Kết quả cần diễn giải thận trọng |
| --- | --- | --- |
| App có kiểm release integrity? | Kiểm artifact/hash và server-side trust policy | Anti-tamper không ngăn mọi reverse engineering |
| Debug logs có lộ token? | Bật/thu logs ở debug và release-like fixture | Không thấy log trong 1 lần không là phủ định tuyệt đối |
| App có tin bất kỳ TLS certificate? | Test network trust bằng endpoint và CA lab | Không suy khả năng intercept production ngoài scope |
| App chạy trên emulator/rooted lab? | Ghi behavior, attestation outcome | Có thể khác máy production |
| Parser có chịu input malformed? | Fuzz/unit fixtures với budget an toàn | Không thể chứng minh không có mọi crash |
| Server rate limiting hoạt động? | Bounded test theo quota được cấp phép | Không làm flood production |

Test resilience cần nêu **mô hình đối thủ**: app offline trên thiết bị mất cắp, user chủ động kiểm soát thiết bị, app bên thứ ba bình thường, kẻ có token đánh cắp hoặc network MITM. Một control mạnh với đối thủ này có thể không phù hợp với đối thủ khác.

### 18.4. Device matrix cho Android/iOS

Ít nhất thử trên:

- Android OS/API mục tiêu thấp và cao, thiết bị có/không có hardware-backed key capability tùy hỗ trợ.
- iPhone/iPad với phiên bản iOS được hỗ trợ, điều kiện device locked/unlocked.
- Debug và release-like builds, cấu hình trust thực.
- Máy có app đã upgrade từ version cũ, không chỉ fresh install.
- Mạng offline, captive portal, TLS certificate failure, network switch.
- Process restart và app background/foreground.

Khi không có thiết bị phù hợp để kiểm một thuộc tính, ghi **Not Tested/Blocked** cùng risk owner; không tự xem simulator PASS là đủ.

### 18.5. Fuzzing và input budgets

Một số điểm nên fuzz trong lab: deep-link parser, metadata ảnh, import file, JSON decoder, offline migration format, local URI validation. Ưu tiên:

1. Limit kích thước bytes/nesting/decompression workload.
2. Có timeout/budget và không gửi dữ liệu vào service thật.
3. Quan sát crash, hang, quá mức tài nguyên, data corruption.
4. Chạy sanitizer/CheckJNI/ASan ở build hỗ trợ khi kiểm native code.
5. Tối giản reproducer và thêm regression test.

Một fuzzer báo “0 crash sau N inputs” chỉ chứng minh **không quan sát crash trong tập inputs đó**; không chứng minh parser tuyệt đối an toàn.

### 18.6. Web/hybrid và đa nền tảng

Với Flutter/React Native/Kotlin Multiplatform, shared/hybrid layer còn có:

- JavaScript/Dart runtime và native bridge, plugin permissions.
- JS bundle/Dart assets hoặc runtime debug hooks trong release.
- Native modules có exported components/entitlements/key handling riêng.
- Token/PII có thể lưu ở nhiều lớp: JS/Dart state, native Keychain/Keystore, plugins, diagnostics.
- Cơ chế hot update/remote bundle nếu dùng cần provenance/integrity/release governance.

Một scanner chỉ đọc Kotlin/Swift native code **không** bao phủ toàn bộ Flutter/React Native business logic; ngược lại chỉ scan JS/Dart **không** bỏ qua OS privileges hoặc backend.

## 19. Từ finding tới test hồi quy và bằng chứng có thể kiểm toán

### 19.1. Một finding không nên chỉ là ảnh chụp màn hình

Mẫu bản ghi:

~~~yaml
finding_id: SEC-F-014
title: "Late callback from account A updates B list"
status: confirmed
discovered_on: "2026-12-15"
environment: "security-staging"
artifact_build: "android-rc-104"
backend_deploy: "staging-authz-27"
asset: "tenant-scoped inspection list"
affected_scope: "account A -> account B on same device"
preconditions:
  - "A authenticated"
  - "A request is delayed"
  - "A logs out and B logs in"
expected: "A callback ignored; no A object in B UI/DB"
observed: "synthetic A item appears in B list"
evidence_refs:
  - "restricted/test-run-042/event-trace"
  - "restricted/test-run-042/db-snapshot-redacted"
severity_model: "Likelihood x Impact"
likelihood: 4
impact: 5
score: 20
owner: "mobile-identity-team"
next_action: "fix session-generation and account-scope guard"
release_gate: "STOP_SHIP"
~~~

Đây là **YAML ví dụ trình bày trong bài**, không phải file metadata của hệ thống; tất cả IDs và findings là synthetic. Evidence refs phải thật khi áp dụng cho release, không dùng đường giả làm bằng chứng “đã kiểm”.

### 19.2. Steps và expected vs observed

Một bug report khả thi có:

1. **Affected build/backend:** version, commit, config, device/OS.
2. **Synthetic fixture:** tài khoản, tenant, bản ghi, operation ID.
3. **Preconditions:** session active, network/callback delay, local DB/outbox.
4. **Steps:** đủ tái hiện, không yêu cầu lấy token thật/khai thác khách.
5. **Expected:** từ authorization/data policy.
6. **Observed:** có bằng chứng về UI, API và durable state.
7. **Impact:** đối tượng nào có thể bị lộ/thay đổi và điều kiện cần.
8. **Remediation & acceptance tests:** fix gì và xác minh thế nào.
9. **Residual risk:** còn nguy cơ nào sau fix, đo theo model.
10. **Owner, due date, status và release gate**.

Một finding có tác động backend cần bằng chứng server DB/audit hoặc test contract tương ứng. **Một dòng client log “403” không chứng minh hoàn toàn không có side effect.**

### 19.3. Kiểm false positive có trách nhiệm

Ví dụ SAST cảnh báo `allowBackup="true"` trong một manifest test không nằm trong APK release. Để đóng:

- Chỉ ra **artifact cuối** và merged manifest thực tế.
- Chứng minh file gây cảnh báo không đóng gói vào release variant.
- Kiểm phiên bản OS/backup rule liên quan.
- Ghi reviewer và evidence.

Không đóng bằng lý do “đây là app nội bộ” khi dữ liệu khách/tenant vẫn nhạy cảm. False positive là **finding không áp dụng theo bằng chứng**, không phải finding khó sửa.

### 19.4. Điều kiện đóng finding

| Trạng thái | Bằng chứng cần có |
| --- | --- |
| Resolved in code | Commit/PR và giải thích root cause |
| Validated fix | Regression/unit/integration/device tests trên affected build |
| Verified server-side | Backend authorization/ledger DB outcomes khi thuộc API |
| Config fixed | Binary/merged manifest/entitlements/ATS inspect từ release candidate |
| Risk re-scored | L/I mới cùng lý do và tests chứng minh control |
| Closed | Reviewer sign-off và artifact liên kết được |

Đừng cho finding “Fixed” khi PR mới merge nhưng build phát hành chưa chứa fix. **Retest đúng artifact và backend version** mới là căn cứ.

### 19.5. Bằng chứng và retention là một phần của security

Một heap dump hoặc traffic capture có thể chứa token, dữ liệu khách hàng. Dùng sandbox synthetic khi có thể; nếu không, cần cấp phép và bảo mật từ đầu. Chỉ lưu **hash, metadata, safe excerpt, test evidence đã redact**, phân quyền theo nhu cầu và xóa theo retention policy. **Không** đưa raw token vào task tracker/wiki để rồi tạo một lỗ hổng thứ hai do quá trình kiểm thử.

### 19.6. Failing test và skipped test khác nhau

`FAIL` nghĩa test chạy và phát hiện vi phạm expected. `BLOCKED` nghĩa chưa chạy vì môi trường/thiết bị. `SKIPPED` theo chủ ý có lý do/owner. `N/A` nghĩa bề mặt không tồn tại trong artifact/threat model đã xác minh. Không cộng cả bốn thành “tests passed”.

## 20. Risk register còn lại: schema, quyết định và ngoại lệ có thời hạn

### 20.1. Bắt buộc có những trường nào?

| Nhóm | Trường cần có | Mục đích |
| --- | --- | --- |
| Identity | Risk ID, title, feature/asset, threat ID | Truy vết duy nhất |
| Scope | Platforms, build hash, backend version, affected tenants | Biết phát hành nào bị ảnh hưởng |
| Evidence | Reproduction, observed vs expected, evidence refs, confidence | Không đánh giá bằng suy đoán |
| Inherent risk | L, I, score, severity, rationale | Đo trước control |
| Mitigation | Fix, compensating controls, feature gate, dependency update | Việc thực sự giảm rủi ro |
| Verification | Test IDs, observed outcomes, reviewer, tested build | Chứng minh control hoạt động |
| Residual risk | L', I', score', unknown exposure, rationale | Rủi ro sau control |
| Governance | Status, owner, approver, approval date, expiry, next review | Chống chấp nhận vô thời hạn |
| Release | Stop-ship flag, conditional release constraints, rollback trigger | Nối risk với quyết định ship |
| Follow-up | Action, due date, monitoring, reassessment trigger | Không quên sau release |

**Đừng bỏ cột “unknown/untested areas”**. Một residual risk score thấp không đại diện cho các bề mặt chưa kiểm đủ.

### 20.2. Risk acceptance có nghĩa gì?

Một ngoại lệ có thể được cân nhắc nếu:

1. Phát hiện được **triage** và mức ảnh hưởng xác định có lý do.
2. Không vi phạm **stop-ship tuyệt đối**, luật/chuẩn bắt buộc hoặc chính sách không được waive.
3. Có control giảm thiểu **đã deploy và test**, không chỉ dự định.
4. Rủi ro còn lại ở mức **người được phân quyền cho phép**.
5. Có owner độc lập, ngày approve, **hạn hết hiệu lực**, hành động khắc phục và tiêu chí review lại.
6. Có khả năng theo dõi/suspend feature khi tín hiệu rủi ro thay đổi.

Nếu risk owner chưa phản hồi, trạng thái là **Awaiting Approval / Blocked**, không phải “đồng ý ngầm vì không ai phản đối”.

### 20.3. Residual risk khác open vulnerability

**Open confirmed vulnerability:** đường khai thác đã biết vẫn còn dùng được; nếu mức cao/nghiêm trọng, mô hình bài **chặn phát hành**.

**Residual risk after verified remediation:** đường đã sửa/test nhưng không thể chứng minh tuyệt đối mọi biến thể không xảy ra, hoặc vẫn có rủi ro vận hành/hạn chế một control; có thể định lượng và quản trị.

**Accepted limited exposure:** một mức tồn dư cụ thể trong phạm vi cho phép, kèm compensating control, owner và expiry—không phải nhãn cho phép bỏ qua mọi bug.

### 20.4. Ví dụ JSON risk acceptance có thời hạn

~~~json
{
  "risk_id": "R-07",
  "finding": "Synthetic dependency advisory in disabled optional module",
  "status": "MITIGATED_ACCEPTED",
  "inherent": {
    "likelihood": 2,
    "impact": 3,
    "score": 6
  },
  "controls": [
    "Optional feature disabled in signed candidate",
    "Backend rejects calls to disabled feature",
    "Release candidate tests SEC-61 and SEC-62 PASS"
  ],
  "residual": {
    "likelihood": 1,
    "impact": 3,
    "score": 3
  },
  "owner": "dependency-maintenance-owner",
  "approver_role": "authorized-security-risk-owner",
  "approved_on": "2026-12-15",
  "expires_on": "2026-12-29",
  "required_action": "upgrade or remove dependency before expiry",
  "release_constraints": [
    "feature remains disabled",
    "stop rollout if feature is re-enabled or reachability changes"
  ],
  "approval_record_ref": "synthetic-example-not-real"
}
~~~

**Đây là hồ sơ minh họa, không phải phê duyệt thật.** Không dùng role string thay chữ ký/quy trình của tổ chức. Trong vận hành, evidence refs phải dẫn đến kết quả test và ticket có quyền truy cập phù hợp; hết hạn thì phải **review/renew/close** chứ không tự kéo dài.

### 20.5. Stop-ship và người có quyền override

| Điều kiện | Kết luận mặc định trong bài |
| --- | --- |
| Cross-tenant read/write đã tái hiện trên release path | **STOP_SHIP** |
| Production credential/signing key lộ, chưa revoke/rotate | **STOP_SHIP + incident process** |
| Backend permission bypass ở API protected | **STOP_SHIP** |
| Binary signing/provenance không xác minh được | **STOP_SHIP** |
| Bắt buộc API A/B negative tests FAIL | **STOP_SHIP** |
| Mandatory privacy declarations cố ý sai/thiếu đáng kể | **STOP_SHIP** và review chính sách |
| High severity reachable finding chưa có verified mitigation | **STOP_SHIP** |
| Medium residual được kiểm soát, owner phê duyệt, còn hạn | Có thể **CONDITIONAL GO** theo policy |
| Mandatory device test BLOCKED (chưa chạy) | **NO GO** trừ khi có chính sách thay thế có thẩm quyền cho chính loại test đó |

Không dùng toán học 5×5 để “override” những điều kiện bắt buộc. **Rủi ro được chấp nhận** chỉ có giá trị trong phạm vi được giao thẩm quyền.

### 20.6. Điều gì kích hoạt đánh giá lại?

Ngay cả risk đã được phê duyệt cần review khi:

- Có CVE/advisory mới hoặc phạm vi ảnh hưởng mở rộng.
- App/OS/backend/dependency được nâng phiên bản làm thay trust boundary.
- Feature bị disable được bật lại.
- Có incident, dấu hiệu khai thác, dữ liệu nhạy cảm mới.
- Test coverage chưa đủ được mở rộng và phát hiện mới.
- Hạn phê duyệt sắp hết.
- Người sở hữu/control thay đổi hoặc release rollout rộng hơn.

Mỗi trigger nên có **owner và action**, không chỉ một dòng “monitor risk”.

### 20.7. Tổng hợp release decision không thay risk register

Một trang release summary có thể ghi:

~~~text
Candidate: android-rc-104 / ios-rc-104 (synthetic)
Mandatory security tests: PASS / FAIL / BLOCKED
Confirmed stop-ship findings: count and IDs
Resolved-and-retested risks: IDs and evidence
Mitigated accepted residual risks: IDs + owners + expiries
Unknown coverage: explicit not tested/blocked items
Backend version / artifact signing verified: yes/no
Privacy/legal review required: yes/no
Decision: GO / CONDITIONAL GO / NO GO
Decision owner / approval time / rollout constraints
~~~

**Một decision record phải dẫn được tới findings/tests**, không cần chép toàn bộ raw logs vào tóm tắt và không nên chỉ là “QA green”.

## 21. Ma trận 64 ca kiểm thử bảo mật trước phát hành

### 21.1. Quy tắc đọc ma trận

Mỗi test `SEC-01` đến `SEC-64` cần có **test ID, threat/risk ID, fixture, build/backend ID, expected, observed, evidence, trạng thái và owner**. Một số bài chạy bằng unit/CI, một số cần backend sandbox hoặc device thật; không giả mọi bài đều tự động hóa được. Kết luận PASS cho **phạm vi đã kiểm**, không suy ứng dụng an toàn trong mọi điều kiện.

### 21.2. Ma trận

| ID | Tình huống | Oracle/bằng chứng cần có | Tầng |
| --- | --- | --- | --- |
| SEC-01 | Inventory assets, data flows, trust boundaries | Threat model có owner, không bỏ scope offline/background | Architecture |
| SEC-02 | Release candidate build identity | Test report nối đúng commit, hash, backend deploy | CI/provenance |
| SEC-03 | Secret scan repository/build assets | Không có usable secrets lộ; findings được triage | SAST/CI |
| SEC-04 | Release logs từ auth/network | Không in bearer/refresh tokens, cookie hoặc raw body | Android/iOS/logging |
| SEC-05 | Analytics/crash SDK telemetry | Không raw signed URLs/PII/notes/GPS ngoài policy | Privacy/SDK |
| SEC-06 | Dependency manifest + SBOM | Versions/components/artifact khớp, advisory coverage có evidence | SCA |
| SEC-07 | Vulnerability advisory reachability | Present/affected/executable path/mitigation được đánh giá | SCA/risk |
| SEC-08 | Distribution artifact signing | APK/AAB/IPA signature/entitlements/provenance đúng | Release |
| SEC-09 | Android merged manifest inventory | Exported components/permissions được review theo final build | Android |
| SEC-10 | Internal Android component bị gọi ngoài app | Component không exported/permission bảo vệ đúng | Android IPC |
| SEC-11 | Deep link account B tới INSP-204/A | Không data A ở UI/cache, backend deny theo contract | Android/link |
| SEC-12 | PendingIntent mutable/extras | Flags/target đúng; caller không tăng quyền qua extras | Android IPC |
| SEC-13 | FileProvider URI ngoài phạm vi share | Bị từ chối, không lộ file/paths private | Android storage |
| SEC-14 | Cleartext HTTP trong release | Từ chối ngoài explicit approved exception | Android network |
| SEC-15 | Android backup/data extraction | Protected tokens/offline records không rò theo policy | Android storage |
| SEC-16 | Keystore key invalid/restore mismatch | Safe reauth/recovery, không plaintext fallback | Android crypto |
| SEC-17 | Biometric cancel/lockout/reenroll | Không bypass server auth, secret binding đúng | Android auth |
| SEC-18 | WebView untrusted navigation/script bridge | Không thực hiện privileged native action trái nguồn | Android web |
| SEC-19 | Camera/photo picker quyền bị từ chối | Graceful UX, không xin quyền rộng không cần thiết | Android media |
| SEC-20 | Notification mở khi account đã đổi | Không render record A trong B, PendingIntent an toàn | Android lifecycle |
| SEC-21 | iOS entitlements cuối cùng | Keychain/App Group/associated domains đúng distribution | iOS release |
| SEC-22 | Keychain item device-only theo policy | Không migrate token sang thiết bị khác ngoài contract | iOS Keychain |
| SEC-23 | Device lock/reboot và Keychain accessibility | Background/read failure có reauth/queue an toàn | iOS lifecycle |
| SEC-24 | iOS Data Protection/backup restore | Offline files phù hợp lock/restore/key policy | iOS storage |
| SEC-25 | ATS exceptions và TLS trust | Không arbitrary loads/trust-all trong release | iOS network |
| SEC-26 | Universal Link tới A từ account B | Auth + server access check, không cached disclosure | iOS link |
| SEC-27 | WKWebView message từ origin không tin cậy | Validate origin/schema, không native privilege bypass | iOS web |
| SEC-28 | App Group/shared container và logout | Extension không đọc dữ liệu scope cũ ngoài policy | iOS extension |
| SEC-29 | Notification Service Extension/lock screen | Không lộ sensitive notes/URLs trong payload/preview | iOS privacy |
| SEC-30 | Background upload, file/key không khả dụng | Không false success, error/retry/reauth an toàn | iOS background |
| SEC-31 | Native OAuth/OIDC auth flow | PKCE/redirect/state/nonce theo protocol khi áp dụng | Identity |
| SEC-32 | Access token expired | Refresh hoặc reauth, không dùng token cũ vô hạn | Identity |
| SEC-33 | Refresh token revoked | Reauth/stop retries, không resurrect session | Identity |
| SEC-34 | Hai concurrent refresh requests | Session rotation không race và không log secret | Concurrency |
| SEC-35 | Logout account A | Token/session/cache/outbox theo policy, server revoke khi yêu cầu | Identity |
| SEC-36 | A callback đến muộn sau B login | Không ghi ảnh/biên bản A vào B UI/local DB | Mobile concurrency |
| SEC-37 | Biometric success nhưng backend revoke permission | Không vượt server authorization | Identity/security |
| SEC-38 | A đọc INSP-204/A | Thành công với đúng data/role khi được cấp quyền | API positive |
| SEC-39 | B đọc INSP-204/A | Deny/not-found, response/cache không lộ A | API negative |
| SEC-40 | B sửa INSP-204/A | Deny, server DB revision và content không đổi | API negative |
| SEC-41 | INSPECTOR-A cố approve chỉ REVIEWER được phép | Deny, không thay workflow status | API role |
| SEC-42 | Client gửi trường owner/role/tenant không được sửa | Reject/ignore theo contract, DB không thay trái phép | API validation |
| SEC-43 | B xin private media URL/ASSET-204/A | Không cấp ảnh/link protected A | Media API |
| SEC-44 | Quyền ảnh bị revoke, cache/CDN còn dữ liệu | Không expose trái policy, documented TTL/residual | Media/cache |
| SEC-45 | TLS server chain không được tin | Reject, không fallback trust-all | Network |
| SEC-46 | TLS hostname mismatch | Reject | Network |
| SEC-47 | Redirect HTTPS→HTTP khi có credentials | Không gửi credentials qua cleartext | Network |
| SEC-48 | Debug trust/proxy CA trong release-like binary | Không trust exception trái policy | Binary/network |
| SEC-49 | Upload/share ảnh có EXIF GPS không cần thiết | Metadata stripped/retained đúng consent/policy | Privacy/media |
| SEC-50 | Picker URI/file permission bị thu hồi | Safe failure, không đọc file trái quyền/crash | Storage |
| SEC-51 | Process kill sau stage pending image | Durable file/outbox còn và scope đúng | Offline |
| SEC-52 | Memory/disk cache khi chuyển A→B | Không trả private thumbnail A cho B | Privacy/cache |
| SEC-53 | Timeout sau backend commit rồi retry | Cùng op ID, một side effect, ACK canonical | Offline/API |
| SEC-54 | B retry operation ID thuộc A | Backend authorization deny, không lộ ledger result A | API/security |
| SEC-55 | Stale revision/API conflict 409 | Không ghi đè state mới hoặc bypass workflow | Data integrity |
| SEC-56 | 401/403/429/503 và network timeout | Policy retry đúng, không blind resend/token leak | Network/offline |
| SEC-57 | Worker của A chạy khi B active | Không mượn B token, không ghi B storage | Background |
| SEC-58 | Push payload trên lock screen | Không hiện field nhạy cảm/URL token | Notifications |
| SEC-59 | SDK thu thập diagnostics trong release | Metadata/retention đúng disclosure và permission | Privacy |
| SEC-60 | Restore/backup của dữ liệu sensitive | Không hồi sinh token hay data ngoài key/owner policy | Cross-platform |
| SEC-61 | Optional vulnerable feature disabled ở signed RC | Binary feature gate/route không sử dụng được | Release/mitigation |
| SEC-62 | Backend reject calls tới optional feature disabled | Server-side deny, không chỉ ẩn nút | Backend/mitigation |
| SEC-63 | App store privacy/data declarations | Khớp data flows, SDK permissions và retention | Privacy/release |
| SEC-64 | Final security gate và risk register | No stop-ship, exceptions hợp lệ, approvers/evidence/expiry | Governance |

### 21.3. Trạng thái và tỷ lệ hoàn thành không nên làm mờ blockers

| Status | Khi dùng | Có tính là PASS không? |
| --- | --- | --- |
| PASS | Đã chạy, evidence đúng test oracle | Có, trong scope |
| FAIL | Đã chạy, vi phạm expected | **Không** |
| BLOCKED | Không có device/backend/permission để chạy | **Không** |
| NOT_RUN | Chưa xếp lịch hoặc chưa thực thi | **Không** |
| N/A | Không có bề mặt tương ứng, có justification | Không, loại khỏi denominator được định nghĩa |
| ACCEPTED_EXCEPTION | Owner phê duyệt risk còn lại theo policy | **Không biến test FAIL thành PASS** |

Nếu 62 tests PASS, 1 FAIL critical và 1 BLOCKED, báo cáo không nên viết “97% pass nên phát hành được”. Gate nhìn **criticality và coverage**, không chỉ tổng đếm.

### 21.4. Nhận diện bằng chứng độc lập

| Claim | Không đủ nếu chỉ có | Bằng chứng bổ sung |
| --- | --- | --- |
| Backend không lộ dữ liệu A cho B | UI ẩn item A | API response + DB/authorization checks |
| Token không bị log | App logger không in token | Third-party SDK/interceptors + release-like logs/artifacts |
| Android backup không lộ key | Manifest allowBackup false | OS/target-specific restore/backup tests |
| iOS offline file protected | File nằm trong sandbox | File protection, lock/device restore tests |
| Upload chỉ một lần | Mobile thấy 200 | Backend ledger/idempotency data |
| Biometric bảo vệ API | Prompt xuất hiện | Server authorization + secure key binding |
| Network an toàn | HTTPS string trong source | Release transport config + negative TLS tests |
| Dependency risk thấp | Scanner báo low | Reachability, mitigation, version and owner review |
| Residual risk được chấp nhận | Ticket có nhãn Accepted | Đúng approver, date, expiry, controls, release scope |

### 21.5. Test oracle và cleanup theo mã

Với `SEC-39/40/43/54`, dùng đúng fixtures `INSPECTOR-A/B`, không thay account tùy tiện giữa các assertions. Sau test:

- Kiểm A data nguyên vẹn và B không nhận response/side effect protected.
- Thu evidence đã redact (test run, request IDs, status, DB revision).
- Revoke token/close test session, dừng pending workers của run synthetic.
- Xóa **chỉ** synthetic fixtures của run, không xóa tài khoản/tệp của worker khác.
- Với parallel CI, dùng namespace riêng cho tenant, record và operation IDs.

### 21.6. Test thứ tự và concurrency

Các lỗi bảo mật di động thường cần sự kiện **đến sai thứ tự**:

~~~text
Case A:
  A starts load -> A logs out -> B logs in -> A response arrives

Case B:
  A stages upload offline -> app process dies
  -> B logs in -> old A background work resumes

Case C:
  A submits operation -> backend commits -> response lost
  -> retry same operation ID -> canonical ACK

Case D:
  A reads record revision 8
  -> slow response revision 7 arrives later
  -> stale result ignored
~~~

Mỗi case phải có **tính đúng đắn dữ liệu và quyền** chứ không chỉ không-crash. Kiểm tự động nên dùng fake clock/controlled delays/transaction assertions thay cho `Thread.sleep` không ổn định, đồng thời có integration suite với backend thật trong staging.

## 22. Tình huống nghiệm thu: release gate cho FieldInspection Mobile

### 22.1. Bối cảnh và snapshot quyết định

Ngày giả định **15/12/2026**, nhóm chuẩn bị phát hành Android/iOS của **FieldInspection Mobile**. Bản `android-rc-104/ios-rc-104` (synthetic) và backend `staging-authz-27` có một số phát hiện giả định. Nhóm sửa lỗi, tạo bản `android-rc-105/ios-rc-105` và backend `staging-authz-28`. Bài yêu cầu phân tích cả **quyết định trước sửa** lẫn **quyết định có điều kiện sau retest**.

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Release train | `release-field-2026-12` | Chỉ là nhãn ví dụ |
| Test run | `run-sec-042` | Synthetic run/fixtures |
| Android ban đầu | `android-rc-104` | Có findings mô phỏng |
| iOS ban đầu | `ios-rc-104` | Có findings mô phỏng |
| Backend ban đầu | `staging-authz-27` | Có findings mô phỏng |
| Android/iOS sau sửa | `android-rc-105`, `ios-rc-105` | Cần kiểm final artifact hash khi dùng thật |
| Backend sau sửa | `staging-authz-28` | Phải dùng trong tất cả security API tests |
| A | `INSPECTOR-A/TENANT-NORTH` | Có INSP-204 revision 7 |
| B | `INSPECTOR-B/TENANT-SOUTH` | Không có quyền INSP-204 |
| Ảnh | `ASSET-204` | Ảnh synthetic EXIF/GPS |
| Operation | `OP-UPLOAD-204-1` | Owner A, bền qua retry |
| Deadline giả định R-07 | `2026-12-29` | Sau 14 ngày tính từ 15/12, cần review lại |

**Không có phép scan hay retest nào thực sự được chạy khi soạn bài này.** Mọi findings, kết quả kiểm thử, phê duyệt và quyết định đều được **giả lập để dạy quy trình**. Khi áp dụng cho hệ thống thật phải thay toàn bộ bằng bằng chứng được thu và chữ ký/phê duyệt thật; không dùng chữ “PASS” mô phỏng làm release evidence.

### 22.2. Tám giả định phát hiện ban đầu

| Risk ID | Phát hiện giả định ở RC104 / backend 27 | L ban đầu | I ban đầu | R ban đầu | Mức |
| --- | --- | ---: | ---: | ---: | --- |
| **R-01** | API đọc biên bản cho B thấy INSP-204/A khi biết ID | 4 | 5 | **20** | Nghiêm trọng |
| **R-02** | Callback ảnh A đến muộn được render trong UI B | 4 | 5 | **20** | Nghiêm trọng |
| **R-03** | HTTP diagnostic trong release-like log có token thật | 3 | 5 | **15** | Cao |
| **R-04** | Bản ảnh chia sẻ/upload kèm GPS EXIF ngoài policy | 3 | 4 | **12** | Cao |
| **R-05** | Bản release trust CA test rộng ngoài policy | 3 | 5 | **15** | Cao |
| **R-06** | Notification lộ ghi chú hiện trường ở lock screen | 3 | 4 | **12** | Cao |
| **R-07** | Optional dependency có advisory cần xử lý | 2 | 3 | **6** | Trung bình |
| **R-08** | Idempotency lookup trả protected A result cho B | 4 | 5 | **20** | Nghiêm trọng |

Tám phát hiện đại diện các đường rủi ro khác nhau; **không cộng 20+20+15... thành một “điểm rủi ro hệ thống”**. Chúng cũng không phải CVEs/incident thật. Một score theo thang nội bộ là hỗ trợ ưu tiên, còn release decision phải nhìn **khả năng khai thác đã xác nhận, phạm vi dữ liệu và stop-ship policy**.

### 22.3. Quyết định ở RC104: NO GO

Ở trạng thái giả định ban đầu:

- **R-01/R-08**: backend authorization/idempotency cross-tenant đang vi phạm.
- **R-02**: app có nguy cơ hiển thị dữ liệu A trong tài khoản B.
- **R-03/R-04/R-05/R-06**: bí mật hoặc dữ liệu nhạy cảm có thể rò qua logging, ảnh, transport và notification.
- **R-07**: advisory chưa được xử lý/review.

Theo gate của bài, **NO GO** ngay cả nếu 60/64 tests khác PASS. Một phê duyệt “tạm chấp nhận” không hợp lệ cho R-01/R-08 khi đường lộ chéo tenant vẫn còn. Nhóm phải **sửa hoặc thực sự chặn đường khai thác bằng control đã kiểm** rồi retest đúng binary/backend mới.

### 22.4. Kế hoạch sửa và bằng chứng giả định sau sửa

| Risk | Thay đổi kiểm soát yêu cầu | Tests chứng minh | Kiểm soát còn phụ thuộc |
| --- | --- | --- | --- |
| **R-01** | Backend check object/tenant/role trước trả record | `SEC-38/39/40` + DB side effects | Mọi API path sử dụng cùng policy |
| **R-02** | Session generation + account-scoped cache/outbox | `SEC-36/52/57` + delayed callback | Các đường callback/plugin khác |
| **R-03** | Allowlisted logger, tắt raw HTTP/body logs, audit SDK | `SEC-03/04/05` + release artifact logs | SDK mới có thể thay config |
| **R-04** | Metadata strip/disclosure policy trước share/upload | `SEC-49` + parsed output bytes | Format khác JPEG và server retention |
| **R-05** | Debug CA tách build, release system trust đúng | `SEC-14/25/45/46/48` | Platform trust evolution |
| **R-06** | Generic notification payload; fetch protected content sau auth | `SEC-29/58` + lock-screen device | Các notification extensions |
| **R-07** | Disable optional feature client **và server**; tạo kế hoạch update | `SEC-06/07/61/62` | Không re-enable trước upgrade |
| **R-08** | Recheck auth trước trả ledger replay response, bind op key tới owner/tenant | `SEC-53/54` + backend ledger | Các idempotent endpoints khác |

**Trong tình huống giả định**, tests trên `android-rc-105/ios-rc-105` và `staging-authz-28` cho kết quả PASS theo bảng. Nếu chỉ mobile tests PASS nhưng backend 28 chưa deploy/test, **R-01 và R-08 chưa đủ bằng chứng để đóng**.

### 22.5. Risk register sau kiểm soát — bảng minh họa

| Risk | Status giả định sau retest | L còn lại | I còn lại | R còn lại | Release handling |
| --- | --- | ---: | ---: | ---: | --- |
| R-01 | **FIXED_RETESTED** | 1 | 5 | **5** | Không còn đường B→A đã biết; theo dõi API authorization coverage |
| R-02 | **FIXED_RETESTED** | 1 | 5 | **5** | Regression account-switch bắt buộc |
| R-03 | **FIXED_RETESTED** | 1 | 5 | **5** | Monitor SDK/log policy sau update |
| R-04 | **FIXED_RETESTED** | 1 | 4 | **4** | Audit formats/metadata và disclosure |
| R-05 | **FIXED_RETESTED** | 1 | 5 | **5** | Trust negative tests bắt buộc |
| R-06 | **FIXED_RETESTED** | 1 | 4 | **4** | Lock-screen/extension regression |
| R-07 | **MITIGATED_ACCEPTED** | 1 | 3 | **3** | Feature off; authorized owner approve tới 29/12 |
| R-08 | **FIXED_RETESTED** | 1 | 5 | **5** | Recheck auth ở every ledger replay path |

**Vì sao Impact của R-01/R-08 vẫn là 5?** Nếu lỗi tương tự tái xuất hiện, hậu quả rò cross-tenant vẫn nghiêm trọng; controls giảm likelihood chứ không biến hậu quả thành nhỏ. Residual score **không bảo đảm xác suất 1/5 theo nghĩa thống kê**. Nó là phân loại có căn cứ của đội ngũ cho *nguy cơ chưa quan sát được sau khi known exploit path đã bị sửa*.

### 22.6. Không biến fixed vulnerabilities thành accepted exploits

R-01, R-02 và R-08 không phải **“đã chấp nhận rủi ro khai thác đang tồn tại”**. Chúng được giả định là **đã đóng đường lỗi, có test hồi quy và residual exposure thường trực**; nếu test A/B lại FAIL, trạng thái phải mở lại và **NO GO** ngay. Không được dùng điểm 5 sau sửa để biện hộ rằng một exploit R-01 còn hoạt động nhưng “chỉ Medium”.

R-07 là **ngoại lệ duy nhất** trong ví dụ: optional module đã bị vô hiệu **trên client signed RC và backend**, không còn đường truy cập hiện hành theo test, và upgrade bị hoãn có thời hạn. Nếu phụ thuộc có đường reachability khác, hoặc gate server-side chưa PASS, thì **R-07 không đủ điều kiện để được chấp nhận**.

### 22.7. Mười sáu tiêu chí nghiệm thu release gate

| ID | Tiêu chí | Minh chứng cần có |
| --- | --- | --- |
| GATE-01 | Candidate và backend đúng snapshot | Hash/signing/provenance RC105 + backend 28 |
| GATE-02 | Threat model có scope và owners | Assets/trust boundaries A/B/offline/media documented |
| GATE-03 | Secret/SAST scans được triage | Không usable secrets chưa xử lý, no unreviewed critical |
| GATE-04 | SCA/SBOM/risk advisory được xử lý | R-07 có disable evidence và remediation plan |
| GATE-05 | Android release config đúng | Merged manifest/exported/backup/trust checks PASS |
| GATE-06 | iOS release config đúng | Entitlements/Keychain/ATS/signing checks PASS |
| GATE-07 | Login/refresh/logout/biometric policies | Expire/revoke/account switch tests PASS |
| GATE-08 | Object/role/field authorization | `SEC-38–42` PASS, B không đọc/sửa A |
| GATE-09 | Idempotency và cross-tenant replay | `SEC-53/54` PASS, no B leak/no duplicate |
| GATE-10 | Offline file/outbox và late callbacks | `SEC-36/51/52/57` PASS |
| GATE-11 | Secrets/backup/restore/data protection | Android/iOS key/file tests PASS |
| GATE-12 | TLS và release trust | Negative TLS/cert/redirect checks PASS |
| GATE-13 | Camera/EXIF/notification privacy | `SEC-49/58` và picker permissions PASS |
| GATE-14 | Logs/SDK/store declarations an toàn | `SEC-04/05/59/63` PASS |
| GATE-15 | Không còn stop-ship findings | R-01/R-02/R-03/R-04/R-05/R-06/R-08 fixed/retested |
| GATE-16 | Residual risk owner/expiry/rollout | R-07 approval còn hạn, feature off, monitor/rollback plan |

**Tất cả 16 điều kiện trong bảng đều phải có evidence thật** khi áp dụng. Trong ví dụ, hãy **giả định** chúng đã đạt sau sửa để học cách đưa ra quyết định; một tiêu chí BLOCKED hoặc FAIL thực tế không được “gắn PASS” bằng cách điền tay.

### 22.8. Decision mô phỏng: CONDITIONAL GO

Nếu và **chỉ nếu** có các giả định sau:

1. RC105/bản backend 28 chính là artifact được kiểm.
2. Tất cả mandatory tests/16 gate items PASS trên môi trường tương ứng, có evidence.
3. R-01/R-02/R-08 và các high issues đã **fixed and retested**, không còn known exploit path.
4. Optional feature R-07 **không reachable** cả client/server, được test.
5. Người có quyền chấp nhận **residual R-07=3**, approval được ghi thật, hết hạn 29/12/2026.
6. Rollout theo giai đoạn, monitoring và kill-switch/rollback response đã chuẩn bị.

thì một mô hình governance có thể chọn **CONDITIONAL GO** cho RC105. Nếu thiếu approval R-07, test `SEC-62` FAIL, có token còn rò log hoặc server auth bypass tái xuất hiện, kết quả chuyển lại **NO GO**.

Không nói “release đã được approve” đối với một case study synthetic; đây là **phép diễn tập ra quyết định**, không tạo quyền phát hành hay chấp nhận rủi ro thực.

### 22.9. Runbook nếu sau rollout có dấu hiệu rủi ro tái xuất hiện

1. Thu alert/evidence an toàn, xác định ảnh hưởng/có phải false positive.
2. Nếu có cross-tenant leak/credential compromise, kích hoạt **incident response**, cân nhắc dừng rollout/feature.
3. Thu hồi/rotate affected credentials và điều chỉnh backend authorization hoặc feature gate khi phù hợp.
4. Không chỉ gỡ ứng dụng trên store vì khách có thể vẫn chạy bản cũ.
5. Revoke/expire signed URLs hoặc sessions theo khả năng thực tế.
6. Kiểm data access audit để xác định phạm vi/notification obligations theo policy.
7. Mở lại risk record, ghi fresh L/I/evidence và re-approval; hết hạn chấp nhận cũ không còn là cơ sở cho sự cố mới.

### 22.10. Đầu ra của một vòng nghiệm thu

~~~text
Release readiness dossier:
  1. Threat model & scope
  2. Final signed artifact IDs/hashes and backend deploy
  3. Test matrix statuses SEC-01..SEC-64, evidence refs
  4. Findings R-01..R-08 and remediation/retest history
  5. Residual register with owner/approval/expiry
  6. Risk scoring assumptions and unknown areas
  7. GATE-01..GATE-16 evidence
  8. Decision GO / CONDITIONAL GO / NO GO
  9. Rollout monitoring, rollback/kill-switch runbook
 10. Privacy/legal review and artifact retention
~~~

Những tài liệu trên phải nối **cùng một snapshot version**; không dùng báo cáo SAST trên source cũ, API test trên backend mới và IPA chưa rebuild để kết luận đồng nhất rằng release đã an toàn.

## 23. Bài tập độc lập: security gate cho StockCount Mobile

### 23.1. Đề bài

Nhóm **StockCount Mobile** chuẩn bị phát hành ứng dụng kiểm kê kho trên Android/iOS. Ứng dụng có ảnh sản phẩm, đếm hàng offline, gửi phiếu kiểm kê khi có mạng, quyền `AUDITOR` và `SUPERVISOR`, notification khi phiếu được phê duyệt.

Người học là **security test coordinator**, phải lập kế hoạch kiểm, triage bốn findings giả định, đánh giá rủi ro còn lại, ghi minh chứng cần thu và đề xuất **GO/CONDITIONAL GO/NO GO**. Chưa có một test nào thực sự chạy—đây là bài phân tích, không được tự gọi các giả định là test PASS.

**Đây là tình huống độc lập với FieldInspection**: không dùng account A/B, INSP-204, OP-UPLOAD-204-1, R-01..R-08 hoặc 16 GATE items của case chính làm dữ liệu nghiệp vụ cho StockCount.

### 23.2. Dữ kiện bài tập

| Thuộc tính | Giá trị synthetic | Ghi chú |
| --- | --- | --- |
| Run | `run-stocksec-910` | Test riêng và xóa đúng namespace |
| Test date | `2026-12-16` | Không phải thời điểm kết luận thực tế |
| Candidate | `stock-android-rc-220`, `stock-ios-rc-220` | Chưa có artifact hash thật |
| Backend | `stock-security-staging-16` | Sandbox có authorization thật |
| Tenant C | `DEPOT-WEST` | Có phiếu CNT-780 |
| Account C | `AUDITOR-C` | Được sửa draft của tenant WEST |
| Supervisor C | `SUPERVISOR-WEST` | Có quyền approve trong WEST |
| Tenant D | `DEPOT-EAST` | Không có quyền đối với WEST |
| Account D | `AUDITOR-D` | Được sửa draft của EAST |
| Phiếu C | `CNT-780`, revision 3, `OPEN` | Không được tự approve với AUDITOR |
| Phiếu D | `CNT-990`, revision 1, `OPEN` | Không hiển thị cho C |
| Ảnh C | `ASSET-780` | Có EXIF GPS synthetic |
| Upload C | `OP-COUNT-780-1` | Chờ mạng, thuộc C/WEST |
| Network | Offline → Online → timeout after commit → retry | Có ledger idempotency |

### 23.3. Bốn findings giả định chưa có quyết định

| ID | Phát hiện | L | I | Score? |
| --- | --- | ---: | ---: | ---: |
| STOCK-S1 | Release-like HTTP logger in raw signed image URLs | 3 | 4 | Tự tính |
| STOCK-S2 | Backend cho AUDITOR-C approve CNT-780 dù role chỉ SUPERVISOR | 4 | 5 | Tự tính |
| STOCK-S3 | Cache ảnh WEST còn hiện ở UI EAST sau đổi tài khoản | 3 | 4 | Tự tính |
| STOCK-S4 | Analytics plugin mới chưa được xác nhận data-retention/disclosure | 2 | 3 | Tự tính |

**Lưu ý:** “đã thấy trong test” đối với S1–S3 và “chưa xác nhận” đối với S4 là **dữ liệu giả định của đề bài**. Trong giải pháp cần tách **confirmed violation** và **unknown/policy gap**; không đóng S4 là false positive nếu chưa đánh giá SDK.

### 23.4. Bài tập kiểm thử và quản trị

1. Vẽ sơ đồ các ranh giới trust: Android/iOS UI, local DB/ảnh, credential store, background outbox, API/authorization, private object storage, notifications và CI.
2. Liệt kê tối thiểu sáu assets và phân loại confidentiality/integrity/availability.
3. Viết một threat statement cho lỗi role approval **STOCK-S2**, gồm actor, precondition, protected action, backend boundary và expected DB state.
4. Viết một threat statement cho lỗi cache cross-account **STOCK-S3**, gồm callback đến muộn và offline disk cache.
5. Chọn ít nhất **12 negative tests** cho tenant C/D, roles AUDITOR/SUPERVISOR, file access và logout.
6. Tạo bảng **L×I** cho S1–S4, phân loại Low/Medium/High/Critical theo thang bài học.
7. Xác định findings nào khiến **NO GO ngay bây giờ** và vì sao một scanner “green” không được override.
8. Với S1, xác định các đường có thể lộ signed URL: app logger, HTTP interceptor, crash SDK, analytics và CI artifacts.
9. Với S2, kiểm **API + database revision/workflow**, không dùng UI ẩn nút làm test oracle.
10. Với S3, viết controlled delayed-response scenario C logout/D login, kiểm cả UI, DB và thumbnail memory/disk cache.
11. Với S4, lập **danh sách dữ liệu SDK thu**, retention, sharing, consent/disclosure và quyền người xem; không phê duyệt khi còn unknown nghiêm trọng.
12. Thiết kế case server COMMIT CNT-780 rev4 rồi HTTP ACK mất; retry cùng `OP-COUNT-780-1` phải không ghi trùng.
13. Thiết kế negative case D dùng operation ID của C; backend phải deny, không trả canonical result C.
14. Kiểm EXIF GPS ảnh ASSET-780 trước và sau upload/share, xác định policy cần dữ liệu nào.
15. Kiểm Android backup/Keystore, exported components, deep link, FileProvider và pending intent trên final merged manifest.
16. Kiểm iOS Keychain/ATS/entitlements/Universal Links, App Group và background transfer trên signed candidate.
17. Phân biệt **static review, integration server tests, dynamic device tests, privacy review và release provenance** trong test plan.
18. Thiết kế một risk register JSON/YAML cho S1–S4, gồm inherent/residual, owner, due date, evidence ref, approver và expiry nếu cần.
19. Đề xuất ít nhất hai controls cho S2, nhưng xác định control nào **bắt buộc nằm ở backend**.
20. Đề xuất lộ trình sửa S3 với cache partitions, session generations và outbox ownership guard.
21. Quy định khi nào S4 có thể được disable như một compensating control, và test phải kiểm cả client lẫn backend/SDK initialization.
22. Thiết kế checklist artifact signing/provenance và điều kiện release review với ít nhất 10 mandatory gates.
23. Viết mẫu bug report cho S1 với evidence đã redact, không đính kèm signed URL có hiệu lực.
24. Đề xuất hành động sau rollout nếu hệ thống phát hiện log vẫn còn token hoặc record sai tenant.

### 23.5. Ma trận test tối thiểu gợi ý

| Test đề xuất | Expected |
| --- | --- |
| C đọc CNT-780/WEST | PASS khi đúng quyền |
| D đọc CNT-780/WEST | Deny/not-found, không data C |
| C đọc CNT-990/EAST | Deny/not-found |
| AUDITOR-C approve CNT-780 | **Deny**, DB status OPEN |
| SUPERVISOR-WEST approve CNT-780 | Thành công khi state/revision hợp lệ |
| SUPERVISOR-WEST approve CNT-990/EAST | Deny, không cross-tenant privilege |
| D yêu cầu ASSET-780 private URL | Deny, không signed URL |
| C logout/D login, C response đến muộn | Không render/ghi C vào D |
| C offline stages original | File/outbox bền khi app restart |
| Upload C timeout sau server commit | Retry same operation ID, không duplicate |
| D retry C operation ID | Deny, không ledger disclosure |
| Release logs trên Android/iOS | Không raw signed URL/token |
| Analytics SDK disabled | Không khởi tạo/thu dữ liệu trái policy |
| Photo metadata handling | GPS retention/stripping đúng quyền và khai báo |
| Background transfer khi user logout | Không mượn token user D cho task C |
| Restore trên thiết bị mới | Không khôi phục credential trái policy |

Đây là **gợi ý test plan**, không phải kết quả PASS. Trong thực hành, từng test cần có build/backend, observed result và evidence ref thật.

### 23.6. Tự đối chiếu rủi ro và stop-ship

Kết quả số học:

| Finding | L×I | Score | Mức theo bài | Hành động ban đầu |
| --- | --- | ---: | --- | --- |
| STOCK-S1 | 3×4 | **12** | Cao | **NO GO** khi signed URL còn lộ trong release |
| STOCK-S2 | 4×5 | **20** | Nghiêm trọng | **NO GO** vì backend role authorization sai |
| STOCK-S3 | 3×4 | **12** | Cao | **NO GO** khi dữ liệu còn lộ chéo account |
| STOCK-S4 | 2×3 | **6** | Trung bình/unknown | Điều tra policy; disable SDK nếu cần, không tự accept |

Một giải pháp đúng không kết luận “bốn finding có score trung bình 12,5 nên đạt/không đạt” — **không có quy tắc gộp như vậy**. Việc S2 có **confirmed server privilege escalation** đã đủ stop-ship theo mô hình, độc lập với tổng.

### 23.7. Gợi ý hồ sơ rủi ro còn lại sau remediation

Để giải thích cách làm, giả sử **sau đó** đội ngũ thực sự:

- S1: loại signed URLs khỏi logger/SDK/CI; release logs negative tests PASS. Residual L=1,I=4,R=4.
- S2: backend enforce role + tenant + state và test DB PASS. Residual L=1,I=5,R=5, **đường bypass đã biết phải không còn**.
- S3: cache per account + cancel/ignore late callback + local DB partition; device A/B tests PASS. Residual L=1,I=4,R=4.
- S4: SDK bị disable và test xác nhận không initialize/không thu data; owner cập nhật disclosure và có review plan. Residual L=1,I=3,R=3, có thể xem xét ngoại lệ theo policy nếu có evidence/approval/expiry thật.

Điểm residual chỉ **hợp lệ sau verified controls**. Nếu S2 vẫn approve trái role trong sandbox, **không** hạ L=1. Nếu SDK S4 vẫn gửi telemetry khi đã “disable bằng UI”, mitigation **không** đạt.

### 23.8. Câu hỏi ra quyết định

Bạn cần điền:

~~~text
Candidate:
Backend deploy:
All mandatory tests complete?:
Stop-ship findings remaining?:
Signed URLs in logs?:
Cross-role/cross-tenant policy verified?:
Optional SDK privacy status:
Residual risk approvals and expiries:
Rollout limits / monitoring:
Decision: GO | CONDITIONAL GO | NO GO
Who is authorized to approve:
Evidence bundle references:
~~~

**Đáp án định hướng:** với **dữ kiện ban đầu** chưa sửa, quyết định đúng là **NO GO**. Với **giả định sau sửa** và đầy đủ retest/approval, một nhóm có thể đề xuất **CONDITIONAL GO** tùy release policy; nhưng **không thể xác nhận GO thật** chỉ từ thông tin giả định trong bài.

### 23.9. Câu hỏi tự kiểm tra

1. Vì sao một test “B không thấy button A” không đủ kiểm authorization?
2. Risk severity có phải là số lượng findings do scanner trả về không?
3. Mô hình L×I có tương đương CVSS không?
4. Điều kiện nào khiến một residual score thấp vẫn phải stop-ship?
5. “Not tested” khác “Pass” và “False positive” như thế nào?
6. Cần những trường nào để chấp nhận residual risk có thời hạn?
7. Vì sao một permission được cấp từ OS không thay server object authorization?
8. Tại sao signed URL cũ có thể còn hợp lệ dù quyền user đã bị revoke?
9. Vì sao Keystore/Keychain không tự mã hóa mọi ảnh/draft?
10. Kết quả simulator có thể thay device hardware test không?
11. BiometricPrompt/Face ID có chứng minh quyền tenant không?
12. Vì sao idempotency ledger phải check owner/tenant trước khi trả cached response?
13. HTTP timeout có chứng minh server chưa commit không?
14. Vì sao runtime log từ SDK bên thứ ba cần được kiểm bên cạnh app logger?
15. Khi nào một advisory SCA được xem là không reachable có chứng cứ?
16. Khi nào một exception SSL/TLS có thể được chấp nhận và khi nào phải chặn?
17. Vì sao dùng release-like build và backend snapshot đồng nhất?
18. Một risk exception đã hết hạn có thể tự gia hạn không?
19. Vì sao không nên đưa raw tokens/PII vào bằng chứng bảo mật?
20. Rollback mobile khác rollback backend ở điểm nào?
21. Có thể phát hành với một critical cross-tenant exploit còn tái hiện không?
22. Nếu scanner xanh nhưng `SEC-39` FAIL, gate nào quan trọng hơn?
23. Vì sao store privacy declaration phải xét SDK bên thứ ba?
24. Khi production có sự cố sau rollout, risk register phải thay đổi thế nào?

## 24. Runbook, checklist phát hành và tài liệu tra cứu

### 24.1. Runbook khi scanner báo một finding trước ngày phát hành

1. **Xác định phạm vi:** finding thuộc source, dependency, backend, SDK hay final binary? Có trong version chuẩn bị ship không?
2. **Đối chiếu threat model:** asset nào bị ảnh hưởng, attacker cần quyền gì, trust boundary nào?
3. **Kiểm tính thật của tín hiệu:** thử trong sandbox được cấp phép, thu evidence đã redact, không truy cập hệ thống khách.
4. **Kiểm side effect:** API/DB/log/cache, không chỉ response status hoặc UI.
5. **Chấm L/I có lý do:** inherent risk và impact, mức tin cậy của evidence.
6. **Áp stop-ship policy:** nếu confirmed exploit cao/nghiêm trọng, **dừng release path** trong lúc sửa.
7. **Xây remediation:** root cause, patch, feature disable nếu hợp lệ, compensating controls đã test.
8. **Rebuild/retest đúng snapshot:** source commit, backend deployment, APK/AAB/IPA hash.
9. **Đánh giá residual:** vẫn còn exposure gì, có unknown/coverage gap nào?
10. **Owner quyết định:** risk reviewer và người có quyền approve/deny ngoại lệ, expiry và điều kiện.
11. **Xuất security dossier:** test matrix, findings, register, go/no-go decision và rollback plan.
12. **Theo dõi sau phát hành:** monitoring, incident handling, review exceptions trước khi hết hạn.

Không dùng cụm “security scan passed” thay cho bước 3–10 nếu threat model còn cross-tenant/API logic chưa được thử.

### 24.2. Runbook nếu test bị BLOCKED

Ví dụ iOS device locked/keychain case chưa chạy được vì lab không có thiết bị thật:

- Ghi `BLOCKED`, không đổi thành PASS.
- Ghi rõ OS/device/keychain accessibility behavior cần xác minh.
- Đánh giá tài sản có nguy cơ và mức tác động nếu test thất bại.
- Ưu tiên kiếm thiết bị phù hợp hoặc thiết kế **alternative evidence được security owner chấp thuận**.
- Nếu bài là mandatory gate không có phương án thay thế được phê duyệt, **NO GO**.
- Ghi lịch kiểm lại, người chịu trách nhiệm và ngày snapshot/candidate bị ảnh hưởng.

**Sự thiếu thiết bị không tự biến yêu cầu security thành tùy chọn.**

### 24.3. Runbook khi phát hiện credentials bị lộ

Nếu một log/test artifact có chứa usable production credential:

1. **Không sao chép/phát tán credential** trong ticket hoặc chat.
2. Kích hoạt incident/security response process, thu evidence metadata đã redact.
3. Xác định credential/service/user scope và nơi logs/artifacts đã được chia sẻ.
4. Revoke/rotate credential theo chính sách; đánh giá token reuse và phiên active.
5. Đóng logging path (app + SDK + CI/proxy), xóa artifacts theo retention/incident policy.
6. Test release binary và pipeline mới không lặp lại.
7. Cập nhật finding/risk register, tác động, nghĩa vụ thông báo khi áp dụng và monitoring.

**Chỉ xóa dòng log mà không revoke token đã lộ** thường không đủ remediation. Việc cleanup artifacts có thể cần bảo toàn bằng chứng incident theo chính sách, nên không xóa bừa trước khi phối hợp với đội ứng phó.

### 24.4. Runbook khi lộ dữ liệu chéo tenant

Tình huống B đọc được record A là **security incident candidate**:

- Xác định API routes, authorization bypass và affected entities.
- **Dừng rollout** hoặc khóa/giới hạn feature nếu control thực sự ngăn được khai thác.
- Fix server authorization tại mọi endpoint/ledger/media path liên quan; không chỉ ẩn UI.
- Xem access audit để xác định exposure, không public các dữ liệu bị lộ.
- Retest A/B/read/write/role/media/operation replay.
- Kiểm cache/offline/late callback trên hai mobile platforms.
- Review token scopes, incident notification và yêu cầu pháp lý theo đội chuyên trách.
- Chỉ mở gate khi đường lỗi đã bị chặn và bằng chứng trên deployment mới rõ.

Nếu app phiên bản cũ vẫn có thể gọi API, chỉ phát hành bản mobile sửa UI không đủ. Backend phải **cưỡng chế quyền độc lập với client version**.

### 24.5. Những sai lầm hay dẫn tới quyết định ship sai

| Phản mẫu | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| “SAST xanh nên ship” | Không kiểm logic authz/race/backend | Threat-driven integration tests |
| “UI ẩn nút sửa” | API vẫn có thể cho thao tác | Server role/object authorization |
| “Keychain/Keystore dùng rồi là xong” | Backup/restore/session/key lifecycle còn | Device tests + auth rotation |
| “HTTPS là đủ” | Có thể sai object permission hoặc TLS trust override | Negative TLS và API authz tests |
| “Biometric đã verify user” | Không chứng minh backend role/tenant | Server token/permission checks |
| “ID khó đoán” | IDOR/BOLA vẫn có | Object-level access policy |
| “Cache chỉ là UI” | Có thể hiển thị dữ liệu A cho B | Account-scoped cache/late callback tests |
| “Upload timeout = server chưa commit” | Có thể ghi trùng hoặc leak ledger result | Stable op ID + idempotent server checks |
| “Scanner báo high thì tất cả là high thật” | Có thể N/A/false positive | Triage/reachability evidence |
| “Không thấy lộ secret trong Logcat” | Third-party SDK/CI artifacts còn | Cross-layer artifact scan |
| “Pinning bằng một chứng chỉ” | Rotation có thể ngắt toàn bộ app | Tested backup/rotation/availability plan |
| “Có approval trong chat” | Không scope/expiry/owner/evidence | Risk record có phê duyệt đúng quyền |
| “Không có người phản hồi nên chấp nhận” | Chấp nhận ngầm, không thẩm quyền | Awaiting approval = blocked |
| “Giảm Likelihood trên giấy” | Known exploit vẫn tái hiện | Control deploy + retest mới thay điểm |
| “96% tests passed” | 1 critical fail vẫn stop-ship | Severity-based gating |
| “Không chạy được test = bỏ qua” | Unknown risk bị che | BLOCKED + owner/alternative evidence |
| “Backend rollback là đủ” | App cũ vẫn cài trên khách | Kill switch/API compatibility/incident plan |
| “Test trên debug là release tương đương” | Network trust/signing/config khác | Final release-like artifact inspect |
| “Ảnh không hiện GPS trong UI” | EXIF payload vẫn chứa GPS | Inspect output file metadata |
| “Xóa cache để logout” | Outbox/DB/remote signed URLs còn | Scoped logout & retention policy |
| “Chỉ rotate token khi log bị phát hiện” | Secret đã bị lộ trước đó | Incident containment + rotation |
| “Một test PASS chứng minh không có lỗ hổng” | Coverage và đối thủ hữu hạn | Bound claim + residual unknowns |

### 24.6. Checklist cho security tester/QA

- [ ] Threat model đã cập nhật cho tính năng và release candidate mới.
- [ ] Security scope, permission, synthetic fixtures, thiết bị, backend và cleanup được phê duyệt.
- [ ] Mỗi test có expected/observed và **server/local durable state oracle** khi cần.
- [ ] Test A/B, role/field, media URL, signed URL, ledger replay và account switch.
- [ ] Test 401/403/409/429/503/timeout, token revoke/rotation, concurrent refresh.
- [ ] Test deep links, notifications, browser/JS bridges, file providers, URI grants.
- [ ] Test backup/restore, lock/unlock, process restart và offline staging.
- [ ] Test permission denied/revoked, EXIF GPS và tệp tạm.
- [ ] Test Android emulator **và** device khi thuộc tính phần cứng/background quan trọng.
- [ ] Test iOS simulator **và** device khi Keychain/Data Protection/OS behavior quan trọng.
- [ ] Scanner findings được triage theo artifact/reachability, không auto-close.
- [ ] Evidence đã redact, có run/commit/build/backend IDs và retention.
- [ ] Bài không chạy được ghi BLOCKED, không biến thành PASS.
- [ ] Security regression sau fix chạy **đúng RC/backend**.
- [ ] Test không làm ảnh hưởng production hoặc tài khoản ngoài scope.

### 24.7. Checklist Android trước phát hành

- [ ] Merged manifest của APK/AAB được inspect, exported components có lý do.
- [ ] Permissions khớp feature, runtime permission UX xử lý denied/limited.
- [ ] Deep link/App Links có domain verification theo cấu hình thực và authz sau open.
- [ ] Internal components/receivers/services không bị gọi trái quyền.
- [ ] PendingIntent flags/targets và FileProvider paths được review/test.
- [ ] Network security config release không debug trust/cleartext ngoài policy.
- [ ] Không có certificate trust-all/hostname bypass trong final code path.
- [ ] DB/file/cache/backup/data extraction rules khớp threat model.
- [ ] Keystore/crypto key generation/restore/invalidation được test trên target device.
- [ ] WorkManager không mượn token của account khác, retry đúng owner/op ID.
- [ ] Logs/interceptors/crash SDK không lộ token/PII/signed URL.
- [ ] Build debug flags, package/flavor, signing và dependencies khớp release.
- [ ] WebView/file access/JS bridge chỉ bật theo nhu cầu và scope.
- [ ] SCA/native libraries/SBOM có triage và owner.

### 24.8. Checklist iOS trước phát hành

- [ ] Distribution signing, bundle ID, provisioning và entitlements đúng.
- [ ] Keychain access groups/accessibility classes theo token/background threat model.
- [ ] Keychain restore/device-only/biometric change và failure UX đã thử.
- [ ] App Group/extension không expose full offline DB ngoài quyền.
- [ ] ATS/TLS trust/delegate callbacks không cho insecure fallback ngoài policy.
- [ ] Universal Links/custom URL schemes không cấp quyền chỉ bằng URL.
- [ ] WKWebView navigation/message handlers validate origin/schema và session.
- [ ] PhotosPicker/Camera/location/notification permissions được giảm thiểu và test.
- [ ] File Protection, background transfer và staging-file retention phù hợp.
- [ ] Notification content/extension và screenshot/app switcher đã được review.
- [ ] App Store privacy declarations/phần dữ liệu SDK được kiểm.
- [ ] dSYM/crash telemetry/logs có access/retention, không thu PII ngoài policy.
- [ ] Binary app configuration production không chứa fake accounts/test endpoints/keys.
- [ ] Swift packages/third-party frameworks có SCA/ownership review.

### 24.9. Checklist backend/API và offline-first

- [ ] Mọi protected request có authentication **và** object/action/tenant authorization.
- [ ] Backend không tin recordId/tenantId/ownerId từ client như thẩm quyền.
- [ ] Field-level permissions, workflow revisions và mass assignment được kiểm.
- [ ] Private media URLs có owner checks, TTL/revocation behavior documented.
- [ ] Idempotency keys gắn đúng owner/tenant/operation, không lộ response scope khác.
- [ ] Lost-ACK retry không tạo duplicate side effects và không đổi owner.
- [ ] API 401/403/409/429/503 có contract rõ, client retry phù hợp.
- [ ] Logout/revoke/session change không cho old callback apply vào account mới.
- [ ] Outbox và staged files bền, scoped, có retention và safe cleanup.
- [ ] Server ledger/audit/DB assertions tham gia security tests, không chỉ app UI.
- [ ] Rate limits/DoS protections có bài test bounded được phép.
- [ ] API version/feature kill-switch cho mobile client cũ có kế hoạch vận hành.

### 24.10. Checklist quản trị rủi ro và phát hành

- [ ] Mọi confirmed finding có ID, threat/asset, impact, likelihood và evidence.
- [ ] Risk model/ngưỡng stop-ship được viết rõ, không áp hồi tố tùy tiện.
- [ ] Các critical/high còn khai thác được đã được xử lý theo mandatory policy.
- [ ] False positives có evidence/reviewer; không chỉ “developer disagrees”.
- [ ] Fixes có test hồi quy trên đúng binary/backend; không đóng bằng trạng thái PR merge.
- [ ] Residual L/I được chấm **sau** control đã deploy/test, không tự giảm impact.
- [ ] Unknown/untested areas được ghi rõ; mandatory BLOCKED không bị tính PASS.
- [ ] Exceptions có owner, người approve đúng quyền, scope, lý do, ngày, expiry và triggers.
- [ ] Không có ngoại lệ vô thời hạn cho một lỗi trái mandatory stop-ship/legal policy.
- [ ] Optional feature bị disable có cả **client và server evidence**, không chỉ UI flag.
- [ ] Risk register nối với `SEC-01..SEC-64` và release dossier/binary hash.
- [ ] Signing credentials/artifacts và CI provenance được bảo vệ, ký đúng nơi.
- [ ] Privacy/data declaration đã được duyệt theo SDK/data thực tế.
- [ ] Monitoring, staged rollout, backend mitigation, kill switch/rollback đã được test.
- [ ] Decision GO/CONDITIONAL GO/NO GO có người chịu trách nhiệm và thời điểm.
- [ ] Có kế hoạch rà soát risk ngoại lệ trước expiry và sau sự cố/change.

### 24.11. Bảng quyết định nhanh cho người giữ release gate

| Câu hỏi | Nếu trả lời “không” |
| --- | --- |
| Security test trên đúng source/RC/backend snapshot? | Rebuild/retest hoặc **NO GO** |
| Có đủ synthetic A/B và server authorization assertions? | Không đủ coverage, có thể **BLOCKED/NO GO** |
| Không còn confirmed cross-tenant/API privilege bypass? | **NO GO** |
| Usable production secrets bị lộ đã được revoke/rotate? | Incident response + **NO GO** |
| Release trust/ATS/Android network config đúng? | Fix/retest, không tự tắt TLS |
| Backup/Keychain/Keystore chính sách được kiểm? | Ghi coverage gap, xử lý gate |
| Offline outbox và account switch an toàn? | Fix tenant ownership/late callbacks |
| SBOM/advisory reachability được triage? | Investigate hoặc exception theo policy |
| Privacy declarations có bằng chứng từ SDK? | Review, không nộp thông tin sai |
| Risk exception đúng owner/expiry/controls? | **Không coi accepted**, gate blocked |
| Có rollout/incident/rollback plan? | Chưa release-ready |

### 24.12. Tài liệu tham khảo chính thức

Tài liệu này là hướng dẫn **phương pháp và ví dụ**, không là chứng nhận tuân thủ một chuẩn pháp lý. Khi kiểm sản phẩm thật, tra cứu tài liệu ứng với **Android API/target SDK, Xcode/iOS version, thư viện, chính sách store và pháp luật áp dụng**:

- [OWASP Mobile Application Security Verification Standard (MASVS)](https://mas.owasp.org/MASVS/)
- [OWASP Mobile Application Security Testing Guide (MASTG)](https://mas.owasp.org/MASTG/)
- [OWASP Mobile Application Security Checklist](https://mas.owasp.org/checklists/)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/)
- [Android Developers — Security](https://developer.android.com/privacy-and-security/security)
- [Android Developers — App signing](https://developer.android.com/studio/publish/app-signing)
- [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config)
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore)
- [Android Developers — Permissions](https://developer.android.com/guide/topics/permissions/overview)
- [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started)
- [Android Developers — Play Integrity](https://developer.android.com/google/play/integrity)
- [Apple Developer — Security](https://developer.apple.com/security/)
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services)
- [Apple Developer — Protecting the User's Privacy](https://developer.apple.com/documentation/bundleresources/privacy_manifest_files)
- [Apple Developer — App Transport Security](https://developer.apple.com/documentation/bundleresources/information_property_list/nsapptransportsecurity)
- [Apple Developer — App Attest](https://developer.apple.com/documentation/devicecheck/establishing_your_app_s_integrity)
- [Apple Developer — Protecting files with Data Protection](https://developer.apple.com/documentation/foundation/fileprotectiontype)
- [Apple Developer — Background URLSession](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:))
- [Google Play Console Help — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311)
- [Apple App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)

Các URLs được cung cấp để **người học tự tra cứu**, không phải chứng cứ rằng mọi chính sách store/API đã được xác minh tại thời điểm phát hành. Khi một link hoặc đặc tính SDK thay đổi, bản kiểm thử thật phải cập nhật theo nguồn chính thức thay vì chỉ dựa vào ví dụ tĩnh trong bài.

### 24.13. Kết luận học tập

**Ghi nhớ:** trước khi phát hành Android/iOS, hãy bắt đầu từ **threat model và tài sản cần bảo vệ**, kiểm trực tiếp các ranh giới API/tenant/session, OS permissions/storage/network, offline outbox, media metadata, SDK phụ thuộc và **final signed release artifact**. Dùng SAST/SCA/SBOM, static/binary review, dynamic/device/API tests như **những nguồn bằng chứng bổ sung cho nhau**, không như tấm giấy bảo đảm an toàn. Một phát hiện phải có expected/observed, quyền truy cập được cấp phép, nguyên nhân, mức L×I, control và retest. **Rủi ro còn lại chỉ được hạ sau khi control hoạt động có bằng chứng**, không đổi màu một vulnerability đang tái hiện bằng nhãn “accepted”. Những ngoại lệ được phép phải có owner, người phê duyệt đúng thẩm quyền, scope, monitoring, kế hoạch khắc phục và **hạn hết hiệu lực**. Khi còn lỗi xuyên tenant, lộ credential hoặc backend authorization bypass có thể khai thác, quyết định đúng theo gate là **NO GO**. Một đợt phát hành có trách nhiệm là đợt có **kiểm thử có thể lặp lại, rủi ro minh bạch, artifact truy vết được và kế hoạch ứng phó sau rollout** — không phải đợt có phần trăm scanner PASS lớn nhất.
