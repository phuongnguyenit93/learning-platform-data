# Mô hình hóa đe dọa theo dữ liệu, điểm vào và ranh giới tin cậy

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tài sản cần bảo vệ**, loại dữ liệu, điểm vào, luồng dữ liệu, **ranh giới tin cậy** và biện pháp kiểm soát.
2. Vẽ **Data Flow Diagram (DFD)** cho ứng dụng Android/iOS có API, lưu trữ cục bộ, upload ảnh, thông báo, deep link và tác vụ nền.
3. Lập bản kiểm kê dữ liệu theo **nguồn phát sinh → xử lý → lưu trữ → truyền → chia sẻ → xóa**, có phân loại tính bí mật, toàn vẹn, khả dụng và quyền riêng tư.
4. Xác định các điểm vào trên mobile: Android exported Activity/Service/Receiver/Provider, App Links/Intent, URI grant, WebView, notification, share sheet; iOS Universal Links, URL schemes, extensions, pasteboard, push và app-to-app data.
5. Nêu đúng giả định tin cậy: **thiết bị và ứng dụng client không phải miền tin cậy của backend**; xác thực tài khoản không tự động cấp quyền với mọi resource.
6. Phân tích mối đe dọa bằng **STRIDE**, bổ sung các câu hỏi riêng tư bằng LINDDUN hoặc khung phù hợp, không biến tên phương pháp thành checklist mang tính hình thức.
7. Viết **threat scenario** có actor, entry point, data flow, tài sản, điểm vượt ranh giới, hậu quả, điều kiện thành công và bằng chứng kiểm thử.
8. Chấm ưu tiên bằng impact, likelihood, mức độ phơi lộ, hiện hữu của kiểm soát và độ bất định; tránh gán độ chính xác giả cho điểm số.
9. Thiết kế các lớp bảo vệ đúng nơi: Android Keystore/iOS Keychain, TLS, server-side authorization, account-scoped local storage, file sharing an toàn, request validation, observability và recovery.
10. Thử các kịch bản đổi tài khoản, process death, offline retry, server ACK bị mất, push/deep link từ nguồn ngoài, rút quyền và xóa dữ liệu.
11. Chuyển từng đe dọa thành **security requirement → owner → mitigation → test/evidence → residual risk** có thể truy vết khi phát hành.
12. Biết khi nào cần cập nhật threat model: thêm SDK, OAuth provider, màn hình chia sẻ, thiết bị ngoại vi, API, permission, background worker hoặc nhóm dữ liệu mới.

**Ngữ cảnh:** Chương **Bảo mật ứng dụng** thuộc mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền, lưu trữ offline, tác vụ nền và lựa chọn đa nền tảng phù hợp. Không có ghi chú học thuật bổ sung. Mọi tên tài khoản, tài nguyên và số liệu ở đây đều là **fixture giả định**, không phải thông tin người dùng thực.

**Tình huống xuyên suốt — FieldReports:** An đăng nhập tài khoản **A**, thuộc tenant **X**, viết báo cáo **R-104**, thêm **3 ảnh synthetic** và bấm Lưu. Ứng dụng lưu bản nháp cục bộ rồi tạo yêu cầu đồng bộ **P-104**; backend có API báo cáo và kho ảnh. Bình đăng nhập tài khoản **B**, tenant **Y**, trên cùng thiết bị nhưng không có quyền xem R-104. Có các đường vào qua notification, App Link/Universal Link, share sheet, camera/photo picker, worker đồng bộ ngoại tuyến và SDK analytics. Đây là ví dụ minh họa để học lập mô hình, không phải thiết kế bắt buộc cho mọi ứng dụng.

**Bất biến bắt buộc:** Người dùng B/Y không được đọc/chỉnh/sync dữ liệu A/X; R-104 chỉ được xem sau khi kiểm **quyền theo resource**, không dựa vào reportId từ URL; P-104 không tạo nghiệp vụ trùng khi retry; UI không báo SERVER_CONFIRMED trước bằng chứng từ backend; dữ liệu nhạy cảm không được lộ qua logs, URL, thông báo, backups hoặc SDK không cần thiết.

## 1. Mô hình hóa đe dọa thực sự là gì?

**Threat modeling** là hoạt động lập bản đồ hệ thống và hỏi có hệ thống: *chúng ta xây gì, cái gì quan trọng, cái gì có thể xảy ra sai, sẽ làm gì để giảm rủi ro, và bằng chứng nào xác nhận biện pháp có tác dụng?*

Nó **không chỉ** là dùng công cụ quét package, chạy một pentest cuối release, kê một danh sách CVE hay ghi “dùng HTTPS” trong tài liệu. Một threat model hữu ích phải nêu **luồng cụ thể** và **điểm chuyển trách nhiệm tin cậy**.

Ví dụ: “Người dùng có thể nhập report ID tùy ý vào deep link; app mở màn hình chi tiết. API backend trả dữ liệu report bằng ID. Nếu backend chỉ kiểm token hợp lệ, người dùng B có thể thử truy cập ID của A.” Rủi ro chính không nằm ở việc app có URL parser; nó nằm ở **ranh giới từ tham số URL do bên ngoài cung cấp qua API chứa dữ liệu của người khác**.

### 1.1. Bốn câu hỏi vận hành

| Câu hỏi | Ví dụ FieldReports | Tài liệu cần có |
| --- | --- | --- |
| Hệ thống chứa gì? | R-104, 3 ảnh, access token, P-104, tenant membership | Asset/data inventory |
| Người/điểm nào tương tác? | App, deep links, push, backend API, SDK analytics, files | DFD/entry-point register |
| Rủi ro cụ thể là gì? | B/Y đọc R-104 qua ID, URI share lộ ảnh, worker dùng sai token | Threat scenarios/abuse cases |
| Kiểm bằng chứng thế nào? | Backend 403, local data partition, URI grant expiry, redacted logs | Security requirements/tests |

### 1.2. Mô hình không phải danh sách lỗ hổng đã xác nhận

Đe dọa là **điều có thể xảy ra** trong một điều kiện; lỗ hổng là **khiểm khuyết thực tế** được bằng chứng hỗ trợ. Việc DFD đánh dấu “API nhận reportId” không chứng minh hệ thống mắc IDOR. Nó chỉ cho thấy điểm cần kiểm server-side authorization. Ghi trạng thái **HYPOTHESIS/TESTING/VERIFIED/RISK_ACCEPTED** riêng để tránh biến suy luận thành báo cáo sai sự thật.

## 2. Quy trình thực hành theo tám bước

1. **Định phạm vi:** Chọn một user journey và phiên bản thiết kế; xác định các thành phần nằm trong/ngoài review.
2. **Liệt kê tài sản và dữ liệu:** Chủ sở hữu, sensitivity, nơi lưu, thời gian lưu và tác động nếu lộ/sai/mất.
3. **Nhận diện tác nhân và giả định:** Người dùng hợp lệ, user khác tenant, app khác, người có thiết bị bị mất, mạng không tin cậy, backend/SDK và attacker với mức năng lực xác định.
4. **Vẽ DFD:** External entities, processes, stores, data flows và các **trust boundaries** có tên, đánh số.
5. **Liệt kê entry/exit points:** Intent/link/API/notification/file/provider/callback và dữ liệu có thể đến từ nguồn ngoài kiểm soát.
6. **Tạo threat scenarios:** Dùng STRIDE, mục tiêu riêng tư và abuse stories theo từng luồng vượt ranh giới.
7. **Ưu tiên và đề xuất controls:** Xem impact/likelihood và khả năng kiểm thực; đưa kiểm tra vào **đúng miền tin cậy**.
8. **Xác minh và duy trì:** Gắn unit/integration/mobile/device/security tests, owner, residual risk, ngày review và trigger cập nhật.

**Đầu ra tối thiểu của một review nhỏ:** Một DFD, bảng data/assets, bảng entry points, 5–15 threat scenarios quan trọng với controls/test evidence, owner và quyết định chấp nhận rủi ro. Quy mô review có thể lớn hơn với sản phẩm xử lý dữ liệu nhạy cảm.

### 2.1. Quy trình lặp, không phải một lần khi mới lập dự án

~~~mermaid
flowchart LR
    S["Scope and business requirements"] --> A["Inventory assets and sensitive data"]
    A --> D["DFD: entities, processes, stores, flows"]
    D --> B["Mark trust boundaries and entry points"]
    B --> T["Generate threat scenarios"]
    T --> R["Rank by risk and uncertainty"]
    R --> M["Select owner and mitigations"]
    M --> V["Verify tests and controls"]
    V --> E{"Architecture or product changed?"}
    E -- Yes --> A
    E -- No --> G["Release decision + periodic review"]
~~~

Nếu thêm một SDK analytics đọc vị trí hoặc thay deep link routing, không nên đợi đến đợt pentest hàng năm; cập nhật các luồng dữ liệu và ranh giới liên quan trong chính pull request hoặc design review.

## 3. Assets: phân loại thứ cần bảo vệ theo tác động

Tài sản không chỉ là token và dữ liệu cá nhân; còn có **tính toàn vẹn nghiệp vụ**, khả năng phục hồi và sự tin cậy của người dùng.

| ID | Tài sản | Chủ thể/chủ sở hữu | Nếu lộ | Nếu bị sửa | Nếu mất hoặc không khả dụng |
| --- | --- | --- | --- | --- | --- |
| A01 | R-104 nội dung báo cáo | A/X | Tiết lộ thông tin hiện trường | Sai báo cáo, sai quyết định | Mất công việc đã lưu |
| A02 | 3 ảnh, EXIF/GPS có thể đi kèm | A/X/người xuất hiện trong ảnh | Lộ người/vị trí | Bằng chứng sai lệch | Không đính kèm được |
| A03 | Access/refresh/session tokens | Identity provider và A | Chiếm phiên/tài nguyên | Giả mạo identity | Người dùng không đăng nhập được |
| A04 | P-104 và outbox payload | A/X | Metadata nhạy cảm | Double submit/không đúng owner | Mất khả năng đồng bộ |
| A05 | Tenant membership/roles | Backend | Lộ sơ đồ tổ chức | Leo thang đặc quyền | Không xác định được quyền |
| A06 | Report API và object storage | Operator/backend | Lộ dữ liệu nhiều khách hàng | Hỏng toàn vẹn dữ liệu | Ngưng dịch vụ |
| A07 | Push tokens/notification routing | OS/push service/app | Theo dõi thiết bị, gửi sai account | Điều hướng hoặc thông báo sai | Không nhận tin |
| A08 | Local cache/DB/file attachments | App sandbox/device | Lộ khi backup/share/lost phone | Tráo owner/version | Không phục hồi offline |
| A09 | Log, crash/video/analytics | App và bên thứ ba | Lộ dữ liệu qua telemetry | Evidence sai | Không điều tra sự cố |
| A10 | Signing/CI secrets và dependencies | Nhà phát triển/CI | Build bị giả mạo | Cài code độc | Không phát hành đáng tin |

Một asset có thể có nhiều yếu tố: R-104 là **confidentiality**, **integrity** và **availability**; quyền xóa và lưu giữ còn liên quan **privacy** và tuân thủ. Không tự cho mọi report cùng sensitivity: báo cáo kỹ thuật thông thường khác ảnh y tế hay vị trí của người được bảo vệ.

### 3.1. Phân loại dữ liệu

Quy ước đơn giản cho bài tập:

- **PUBLIC:** Nội dung công khai được phép tái phân phối.
- **INTERNAL:** Metadata vận hành không nhạy cảm nhưng không phải công khai.
- **CONFIDENTIAL:** Báo cáo, media và thông tin khách hàng theo account/tenant.
- **SECRET:** Tokens, signing keys, backend admin credentials, symmetric keys.
- **SPECIAL:** Dữ liệu có yêu cầu pháp lý/consent/retention bổ sung như health/precise location/biometric, tùy luật và sản phẩm.

Nhãn **SPECIAL** là nhóm học tập, không là phân loại luật áp dụng tự động. Một dữ liệu có thể vừa CONFIDENTIAL vừa SPECIAL. **Device push token** không phải password nhưng là identifier không nên công khai hoặc làm bằng chứng xác thực.

## 4. Inventory theo vòng đời: dữ liệu đi đâu, ai quyết định?

Đối với mỗi data item, ghi:

| Câu hỏi | R-104, ảnh và P-104 |
| --- | --- |
| **Collect:** Do đâu sinh ra? | User edit, camera/photo picker, report edit |
| **Validate:** Ai kiểm dữ liệu? | Client sớm cho UX; server validate/schema/AuthZ lại |
| **Process:** Ai xử lý? | App converter/thumbnail/compressor; worker |
| **Store:** Ở đâu? | Room/SQLite/Core Data/files, backend DB/object store |
| **Transit:** Qua gì? | HTTPS/TLS, optional background URLSession |
| **Share:** Với ai? | Chủ sở hữu A/X và user được backend cấp quyền; export/share explicit |
| **Observe:** Logs/SDK thấy gì? | Status/durations/opaque IDs; tránh raw report/images/tokens |
| **Retain:** Bao lâu? | Do chính sách nghiệp vụ; cache khác bản ghi durable |
| **Delete:** Xóa chỗ nào? | Local files/DB, server, backups/logs theo retention khả thi |
| **Recover:** Khi offline/process death? | Durable outbox P-104 + canonical server reconciliation |
| **Change owner:** Khi logout A/login B? | Tách cache, workers, token bindings, deep link route |

**Điểm quan trọng:** Một request “xóa R-104” không nhất thiết xóa ngay backup hoặc retention records; threat model cần nêu hệ thống có bản sao và policy nào. Tránh tuyên bố “xóa hoàn toàn ngay lập tức” nếu server logs/backups còn giữ có thời hạn.

### 4.1. Gắn data classification lên từng luồng

Ví dụ: D07 **“Ảnh synthetic từ Photo Picker → app staging file”**, classification CONFIDENTIAL, có nguy cơ metadata EXIF/GPS; D11 **“App worker → backend upload”** chứa payload CONFIDENTIAL, credential SECRET trong headers và operation ID cần kiểm chủ sở hữu. Từ đó thiết kế boundary tests riêng thay vì quét app nói chung.

## 5. Điểm vào và bề mặt tấn công mobile

**Entry point** là nơi dữ liệu/ý định đến một component từ một chủ thể khác, kể cả khi chủ thể là OS hoặc một app khác.

| ID | Điểm vào | Android | iOS | Mức tin cậy ban đầu |
| --- | --- | --- | --- | --- |
| E01 | Màn nhập của người dùng | Views/Compose callbacks | UIKit/SwiftUI bindings | User-controlled input |
| E02 | Universal/deep/app links | BROWSABLE Activity, App Links | Universal Links, custom URL schemes | URL/params **không tin** |
| E03 | OS IPC/share | Intent/extras, exported receiver/service | URL schemes, app extensions, share extension | App khác/OS context |
| E04 | File/media import | Photo Picker, ACTION_OPEN_DOCUMENT, content URI | Photos picker, document picker, security-scoped URL | Third-party/provider bytes |
| E05 | Notification/push | FCM and notification taps | APNs/UNNotificationResponse | Remote payload + OS relay |
| E06 | Web content | WebView/postMessage/JS bridge | WKWebView/script messages | HTML/JS origin phụ thuộc |
| E07 | Backend responses | HTTP JSON, WebSocket, redirects | URLSession JSON, WebSocket | Network/server data có thể bị lỗi/compromised |
| E08 | Background job events | WorkManager, JobScheduler, service | BGTaskScheduler, background URLSession delegate | OS schedules; payload owner vẫn phải kiểm |
| E09 | OAuth redirect | Custom URI/App Link/browser tab | Universal Link/custom scheme/ASWebAuthenticationSession | Redirect params cần state/PKCE checks |
| E10 | Clipboard/share content | Clipboard, text/URI provider | UIPasteboard, share sheet | Có thể chứa data nhạy cảm hoặc giả |
| E11 | Hardware/peripheral | Camera, GPS, BLE, NFC/USB | Camera, CoreLocation, CoreBluetooth | Sensor/input không tự đáng tin về business |
| E12 | Third-party SDK callback | Analytics, crash, ads, auth | Analytics, crash, identity | SDK nằm trong process nhưng data flow sang vendor |

### 5.1. Bảng entry points phải ghi cách bảo vệ

| Entry ID | Data shape | Trust check | Owner | Test tối thiểu |
| --- | --- | --- | --- | --- |
| E02 | HTTPS URL path + query | Scheme/host/path, allowlisted action, auth + resource AuthZ | Navigation team + Backend | Link B/Y đến R-104 bị deny |
| E04 | content URI / file URL | URI grant/access, MIME/content sniff, limits, copy-to-private, scan theo policy | Media team | Revoke grant/large/malformed file |
| E05 | Push payload with report ID | No trust from payload, account-scoped click handling | Notification team | Tap notification A trong session B |
| E07 | JSON response | Schema and authenticated TLS, owner binding, version checking | Networking + API | Wrong owner/extra fields/overflow |
| E08 | Operation ID | Durable storage, principal and owner match, claim/version guard | Background team | Worker A chạy sau B login |
| E12 | SDK events | Data minimization, DPA/vendor scope, no secrets | Privacy/security | Verify no report content exported |

Các biện pháp trên chỉ mô tả kỳ vọng; test phải được thiết kế/triển khai và evidence phải được lưu sau đó.

## 6. Ranh giới tin cậy: vẽ theo quyền, không theo hình hộp UI

**Trust boundary** là đường ngăn giữa các chủ thể/quy trình có **quyền, khả năng kiểm soát và bằng chứng tin cậy khác nhau**. Đừng chỉ khoanh “điện thoại” và “server”.

| Boundary | Hai phía | Lý do cần boundary |
| --- | --- | --- |
| TB01 | Người dùng/URL/app khác → app UI/Intent handler | Params có thể giả, lặp, sai kiểu |
| TB02 | Android/iOS OS services/media provider → app logic | OS chuyển URI/callback không chứng minh owner/authorization |
| TB03 | App process → local DB/files/KeyStore/Keychain | Process bị thay đổi/debug, local cache cần owner và key policies |
| TB04 | **App client → backend API** | Client dưới quyền người sở hữu thiết bị; server tự authenticate, authorize, validate |
| TB05 | Backend API → storage/tenant database | API code có thể sai query scope; storage credentials/ACL riêng |
| TB06 | App/backend → SDK hoặc dịch vụ bên thứ ba | Contract, retention, privacy và quyền xử lý khác |
| TB07 | Tài khoản **A/X → B/Y** trên cùng cài đặt | Session, token, local rows và background jobs phải phân vùng |
| TB08 | App foreground → OS-managed background execution | Process có thể chết; scheduler callback có owner và durable identity riêng |
| TB09 | Build/CI → signing/store/distribution | Dependency/artifact secrets và binary integrity |
| TB10 | Trusted HTTPS domain association → **resource-level authorization** | Domain link xác thực mối liên hệ app↔website, không tự cấp quyền đối tượng |

**Nhận định trọng tâm:** TB04 và TB07 là ranh giới quan trọng nhất với R-104: App chỉ có thể đưa một ID và token, **backend phải tự đối chiếu authenticated principal, tenant, resource ACL**. Dù Android App Links/iOS Universal Links đã được hệ điều hành xác minh, URL vẫn mang **dữ liệu đầu vào không tin cậy**.

### 6.1. Ranh giới vật lý khác ranh giới quyền

Một máy có thể có app process, KeyStore/Keychain, OS share sheet, browser và app khác. Chúng nằm trên **cùng thiết bị** nhưng không cùng mức tin cậy. Ngược lại, client HTTPS và API có thể thuộc cùng công ty nhưng nằm hai miền kiểm soát khác nhau. Sơ đồ hợp lệ cần biểu diễn chính sách/identity boundary, không chỉ network cable.

## 7. DFD chuẩn hóa cho FieldReports

Ký hiệu: **EX** external entity, **P** process, **DS** data store, **D** data flow, **TB** trust boundary. DFD này là **mô hình khái niệm** để học; không gợi ý rằng hệ thống thật đang triển khai đúng từng component.

~~~mermaid
flowchart LR
    U["EX01 User A/X or B/Y"] -->|"D01 edit and permissions"| APP
    EXT["EX02 Other app / URL / push"] -->|"D02 link, intent, callback"| ENTRY
    MEDIA["EX03 OS picker / camera"] -->|"D03 file and URI"| ENTRY

    subgraph DEVICE["TB01/TB02: Untrusted device inputs → mobile app"]
      ENTRY["P01 Entry validators/router"] -->|"D04 authorized navigation request"| APP["P02 Android/iOS app UI and domain"]
      APP -->|"D05 save draft"| DB[("DS01 Account-scoped local report DB")]
      APP -->|"D06 import and verify"| FILE[("DS02 Private attachment storage")]
      APP -->|"D07 enqueue"| Q[("DS03 Durable outbox P-104")]
      Q -->|"D08 operation claim"| WORK["P03 Background worker"]
      KEY[("DS04 KeyStore/Keychain protected secrets")] -->|"D09 scoped credential"| WORK
    end

    subgraph SERVICE["TB04/TB05: Backend domain"]
      API["P04 Authenticated API + per-resource AuthZ"] -->|"D11 authorized write"| SRVDB[("DS05 Tenant-owned records")]
      API -->|"D12 authorized file write"| BLOB[("DS06 Server object storage")]
    end

    WORK -->|"D10 HTTPS operation and files"| API
    APP -->|"D13 auth/load/read"| API
    PUSH["EX04 Push provider"] -->|"D14 remote hint"| ENTRY
    SDK["EX05 Analytics/crash SDK"] <-->|"D15 minimized metrics"| APP
    API -->|"D16 status/ACK"| WORK
~~~

**Cách đọc:** D10 đi từ mobile worker tới server qua **TB04**. Server nhận operation ID và token nhưng vẫn tự kiểm account/tenant/authorization. D16 là server status/ACK; client không được suy SERVER_CONFIRMED chỉ từ việc D08 đã enqueue. D15 tạo trust boundary với vendor dù SDK chạy trong cùng process. D03 file picker đưa vào bytes mà app phải validate/import; URI permission là capability hạn chế, không là giấy phép đọc mọi file.

### 7.1. Bản kiểm kê luồng theo ID

| Flow | Từ → đến | Dữ liệu | Ranh giới | Invariant |
| --- | --- | --- | --- | --- |
| D02 | External URL → Router | reportId, route, query | TB01 | Không có quyền nếu chỉ biết reportId |
| D03 | OS picker → App | URI/file bytes/metadata | TB02 | Được grant đúng tài nguyên, giới hạn kích thước |
| D05 | UI → DB | R-104 revision, owner | TB03/TB07 | Atomic local commit trước “Saved” |
| D07 | UI/domain → Outbox | P-104 command, owner, payload refs | TB03 | Stable logical ID, có owner |
| D09 | Key store → Worker | Credentials/session keys | TB03/TB07 | Không lấy token B cho operation A |
| D10 | Worker → API | POST with ID, payload | TB04 | TLS + auth + AuthZ + idempotency |
| D12 | API → object storage | File bytes/object key | TB05 | Tenant/object ACL |
| D14 | Push → app handler | Report ID/title hints | TB01 | Không tin push để cấp quyền |
| D15 | App → vendor SDK | Event data | TB06 | Minimize; không gửi token/raw report |
| D16 | API → Worker | Committed/status result | TB04 | Bind operation/owner; apply verified ACK |

### 7.2. Khi DFD quá lớn

Nếu một hình có hơn 30–50 arrows, tách thành các hình **context**, **authentication/session**, **offline sync**, **media import**, **notification/deep links**, mỗi hình dùng lại TB/Flow IDs. Tránh bỏ qua boundary vì “đã có một sơ đồ tổng”; phân rã phải giữ traceability.

## 8. Actors và năng lực: không giả định kẻ tấn công toàn năng

| Actor | Điều actor kiểm soát | Điều không mặc nhiên kiểm soát |
| --- | --- | --- |
| A/X hợp lệ | UI của A, report A được phép, máy và request từ phiên A | B/Y resources nếu backend đúng |
| B/Y hợp lệ nhưng tò mò | Account B, URLs/resource IDs, app của B | A/X credentials và server authorization |
| App khác trên device | Intent, URI, custom URL scheme, share payload; một số app IPC | Sandbox app khác nếu OS không bị compromise |
| Người có thiết bị bị mất | Physical access; có thể mở khóa được hoặc không | Keychain/Keystore secrets theo accessibility policy |
| Network attacker | Quan sát/chặn/sửa network trong khả năng nếu không có end-to-end TLS | Server private keys và đúng TLS trust chain |
| Malicious/compromised SDK | Code trong app process và dữ liệu app cho SDK thấy | Backend resource AuthZ nếu server đúng |
| Debugger/rooted/jailbroken device attacker | Có thể hook/sửa client; tùy mức đặc quyền có thể đọc local state | Dữ liệu tài khoản khác trên backend chỉ qua client checks |
| Backend insider/compromised service | Một phần backend/storage theo role | Mọi dữ liệu nếu least privilege, audit và segmentation tốt |
| Accidental operator/tester | Debug logs, screenshots, CI/farm artifacts | Production admin credentials nếu tách đúng |

**Điểm giới hạn:** Không tự kết luận root/jailbreak detection “khóa mọi tấn công”. Khi actor có toàn quyền trên client, local checks có thể bị bỏ qua; server vẫn phải xác thực, phân quyền, giới hạn quyền và xác minh mọi tác động nhạy cảm. Attestation là defense-in-depth chứ không là chứng minh “thiết bị đáng tin tuyệt đối”.

## 9. Phương pháp STRIDE: hỏi gì tại từng ranh giới?

| Nhóm | Câu hỏi | Tình huống FieldReports |
| --- | --- | --- |
| **S — Spoofing** | Ai có thể giả một danh tính hoặc nguồn sự kiện? | Token bị lộ; Intent giả, push payload giả |
| **T — Tampering** | Có thể sửa dữ liệu hoặc câu lệnh không? | Outbox đổi owner/revision; file import bị tráo |
| **R — Repudiation** | Có thể phủ nhận hành động do thiếu bằng chứng không? | Upload P-104 nhưng audit không có operation/actor |
| **I — Information disclosure** | Luồng nào lộ dữ liệu không được phép? | B/Y mở R-104, ảnh lộ trong thumbnail/log |
| **D — Denial of service** | Có thể làm cạn CPU/storage/network/độ sẵn sàng? | URI file quá lớn; retry loop; duplicate uploads |
| **E — Elevation of privilege** | Có thể lấy quyền cao hơn role thực? | UI admin toggle bị tin; server thiếu per-resource ACL |

### 9.1. STRIDE không cần đủ sáu chữ cho mọi arrow

Một storage node có thể liên quan tampering/disclosure; API auth boundary liên quan spoofing/elevation; telemetry vendor liên quan disclosure/privacy. **Không bắt ép đủ sáu mối đe dọa trên từng luồng** nếu không hợp lý. Thay vào đó nêu rationale và evidence.

### 9.2. Dấu hỏi STRIDE cho D10

- S: Ai chứng minh token thuộc A/X và chưa hết hạn? Server hay client?
- T: Request payload thay đổi sau khi user ký/lưu? Backend verify schema/revision?
- R: Có operation ID/audit actor và server timestamp hay không?
- I: Tài khoản B gửi ID R-104 có nhận raw báo cáo không?
- D: Payload/copy bị gửi vô hạn, upload 10 GB hay retries liên tục?
- E: Token role thấp có sửa resource owner/tenant khác không?

Nếu một bảng chỉ ghi “S: dùng JWT, T: dùng HTTPS, E: check role” mà thiếu **đúng resource, đúng actor, đúng endpoint**, mô hình còn quá trừu tượng.

## 10. Mối đe dọa riêng tư: vượt ra ngoài STRIDE

STRIDE chủ yếu nhấn mạnh an ninh hệ thống. Với ứng dụng lưu ảnh, vị trí và telemetry, cần hỏi thêm **dữ liệu có được thu, kết hợp, giữ và chia sẻ đúng kỳ vọng/consent không**. Có thể dùng phương pháp LINDDUN như nguồn gợi ý hoặc khung privacy impact assessment của tổ chức.

Các câu hỏi thực tiễn:

| Loại câu hỏi | Ví dụ | Kiểm soát cần nghĩ tới |
| --- | --- | --- |
| Linkability | Một SDK có liên kết P-104/địa điểm với advertising ID qua nhiều session? | Không truyền định danh thừa; tách analytics |
| Identifiability | EXIF ảnh có GPS/tên thiết bị/người? | Loại metadata không cần, UX disclosure |
| Detectability | Notification preview ngoài màn khóa tiết lộ ai đang có báo cáo? | Generic notification content |
| Information disclosure | Telemetry log raw body/headers? | Redact/structured logging |
| Unawareness | User không biết upload GPS/ảnh qua vendor? | Prominent notice và opt-in khi cần |
| Noncompliance | Vượt retention/điều kiện xóa hoặc phạm vi quyền đã cấp? | Data map, retention/deletion controls |

**Không suy rằng mọi dữ liệu đều được phép thu chỉ vì OS permission Allow.** Quyền camera/location cho app dùng tính năng không tự là chấp thuận gửi EXIF/location cho một SDK quảng cáo. Privacy review cần tập trung mục đích, dữ liệu tối thiểu, thiết lập người dùng và luật áp dụng cụ thể, không tự tuyên bố app tuân thủ toàn bộ quy định.

## 11. Viết threat scenario có thể kiểm chứng

Mẫu:

~~~text
Threat ID:
Business operation:
Asset and classification:
Attacker/actor and preconditions:
Entry point (E-xx):
Data flow(s) (D-xx):
Trust boundary (TB-xx):
Attack/abuse action:
Expected bad outcome:
Existing control and location of enforcement:
Proposed mitigation and owner:
Verification test/evidence:
Impact, likelihood, confidence:
Residual risk and review date:
~~~

### 11.1. Threat T01: IDOR qua deep link

~~~text
ID: THR01
Actor: Authenticated B/Y, no access to A/X reports
Entry: E02 /reports/R-104 deep link
Flows: D02 -> D13 -> backend API -> DS05
Boundaries: TB01, TB04, TB05, TB07
Action: B tries to fetch R-104 by knowing/guessing its ID
Bad outcome: R-104 text/attachments shown or API 200 to B
Existing controls: AuthN at API; UI hides A's reports
Missing if only role checked: per-resource, tenant AuthZ
Mitigation: backend check principal + tenant + object ACL
Test: B/Y request returns 403/404 by policy and no body leakage;
      app B displays unauthorized, cache remains B-scoped
Owner: API AuthZ owner + mobile navigation owner
Risk: critical when reports are confidential
~~~

**Phân biệt:** IDOR/BOLA không được sửa chỉ bằng cách ẩn nút/kiểm role ở client. User có thể gửi request trực tiếp; backend bắt buộc kiểm resource. Trả 403 hay 404 là quyết định policy, nhưng phải không lộ body và không để status codes vô tình tiết lộ tài nguyên có tồn tại nếu threat model yêu cầu.

### 11.2. Threat T02: Lost ACK gây upload trùng

~~~text
ID: THR02
Actor: Network interruption or client process death
Entry: E08 background worker and E07 API status
Flows: D07, D08, D10, D16
Boundaries: TB03, TB04, TB08
Action: Server commits P-104, ACK does not reach app;
        new app process retries with a freshly generated ID
Bad outcome: Double report/business effect, energy/network waste
Control: Persist original P-104, backend idempotency,
         canonical status lookup and immutable owner
Test: Drop ACK after commit, process death, relaunch,
      same P-104, one server effect, UI confirms only after proof
Owner: Mobile sync + backend data integrity
~~~

Đây chủ yếu là **availability/integrity** threat do lỗi hệ thống hoặc abuse; không cần có kẻ tấn công chủ động để threat model mang giá trị.

## 12. Ưu tiên rủi ro: minh bạch hơn một con số đẹp

Một rubric nội bộ **minh họa**:

| Mức | Impact (I) | Likelihood (L) |
| --- | --- | --- |
| 1 | Bất tiện nhỏ, không dữ liệu nhạy cảm | Khó kích hoạt, nhiều điều kiện |
| 2 | Ảnh hưởng hạn chế, có khôi phục | Cần điều kiện ít gặp |
| 3 | Mất một phần availability / lộ nội dung ít nhạy cảm | Có thể xảy ra trong thực tế |
| 4 | Data loss/unauthorized access đáng kể | Dễ tái hiện từ entry point |
| 5 | Cross-tenant disclosure lớn, chiếm quyền, severe harm | Dễ kích hoạt, không cần quyền đặc biệt |

Dùng điểm thô \(R=I\times L\) từ **1 đến 25** để xếp hàng review, **không** coi đây là xác suất định lượng. Một threat I=5 có thể cần xử lý khẩn dù L đánh giá chưa chắc.

| Threat | I | L | R | Confidence | Quyết định |
| --- | ---: | ---: | ---: | --- | --- |
| THR01 B/Y đọc R-104 | 5 | 4 | 20 | High nếu API test tái hiện | BLOCK cho tới khi AuthZ đúng |
| THR02 Lost ACK tạo duplicate P-104 | 4 | 3 | 12 | Medium, cần fault injection | Sửa idempotency và regression |
| THR03 Analytics gửi raw ảnh | 5 | 2 | 10 | Low, chưa audit SDK | Audit data sharing ngay |
| THR04 Uri picker file quá lớn | 3 | 4 | 12 | High nếu parser thiếu limit | Limits + fuzz tests |
| THR05 Notification leak trên lock screen | 3 | 3 | 9 | Medium, tùy content/OS | Generic text, settings, test |

### 12.1. Các mức xử lý phải dựa policy

- **Critical:** Cross-account/tenant leak, token disclosure, unauthorized destructive action; mặc định chặn release.
- **High:** Mất dữ liệu đã xác nhận lưu, duplicate financial/business effects, medium-severity exposure; phải có owner/remediation trước release hoặc formal risk exception theo policy.
- **Medium:** Có giảm thiểu cụ thể, tests và deadline.
- **Low:** Ghi residual risk, owner, ngày xem lại.

Không áp ngưỡng số 20/15/10 như **quy chuẩn OWASP**. Đây là cách ưu tiên nội bộ; cần hiệu chỉnh theo privacy, user impact, compliance và khả năng tấn công thực tế. Một “risk accepted” không phải miễn trách nhiệm; phải nêu ai được quyền chấp nhận, biện pháp bù và ngày xem lại.

## 13. Kiểm soát ở đúng ranh giới

Một biện pháp chỉ có tác dụng nếu được thực thi bởi thành phần thực sự kiểm soát tài nguyên. Kiểm cú pháp đường dẫn, xác thực người dùng và cấp quyền đối tượng là **ba bước khác nhau**.

~~~text
External link R-104
   -> App router validates route shape
   -> Current session principal B/Y identified
   -> API verifies token belongs to B/Y
   -> Backend checks B/Y membership and R-104 ACL
   -> Denied: no report body or file URL is disclosed
~~~

Nếu server tin trường tenant do app gửi, một client bị sửa có thể tự khai thuộc X dù token thuộc B/Y. Server phải lấy principal từ credential đã kiểm chứng và đánh giá tenant/resource ACL độc lập.

Mỗi kiểm soát trong threat model cần có **nơi thực thi**, nguồn chứng cứ tin cậy, đối tượng được kiểm, thời điểm kiểm, lỗi có thể xuất hiện, owner và test/evidence. Đánh dấu control mới được đề xuất khác control đã được kiểm chứng; không nhầm đăng nhập hợp lệ với quyền đọc mọi báo cáo.

## 14. Android exported components: ranh giới IPC

Android có Activity, Service, BroadcastReceiver và ContentProvider. Một component **exported** có thể là entry point từ app khác theo manifest/permission, nên phải xác định rõ component nào cần external access. Trên Android 12+, Activity/Service/Receiver có intent filter trong app target tương ứng phải khai báo **android:exported** rõ; thiếu có thể làm cài đặt thất bại.

~~~xml
<application>
    <activity
        android:name=".ReportLinkActivity"
        android:exported="true">
        <intent-filter android:autoVerify="true">
            <action android:name="android.intent.action.VIEW" />
            <category android:name="android.intent.category.DEFAULT" />
            <category android:name="android.intent.category.BROWSABLE" />
            <data
                android:scheme="https"
                android:host="reports.example.com"
                android:pathPrefix="/reports/" />
        </intent-filter>
    </activity>

    <service
        android:name=".InternalSyncService"
        android:exported="false" />

    <receiver
        android:name=".InternalAlarmReceiver"
        android:exported="false" />
</application>
~~~

**Đây là manifest excerpt minh họa**, chưa có namespace/permissions/manifest merge. Website phải có Digital Asset Links association hợp lệ nếu muốn Android App Links verified. Component exported=true không tự có quyền mở R-104: route handler phải kiểm cú pháp rồi qua auth và backend AuthZ.

Câu hỏi review: Có component nào do SDK thêm trong merged manifest? Implicit intent nào chuyển lệnh DELETE/UPLOAD vào app? App có xác minh caller theo API tin cậy khi cần không, hay chỉ tin package-name trong extra? Có forward Intent không được kiểm? Khi process chết rồi notification/deep link mở lại, session đã được kiểm trước khi render chưa?

**PendingIntent** là capability, không phải session của A: dùng immutable khi có thể, chỉ dùng mutable với lý do hợp lệ và kiểm lại resource owner khi nhận callback. Không tự thực hiện thao tác phá hủy chỉ vì một Intent được OS giao thành công.

## 15. File và ContentProvider: bảo vệ dữ liệu khi chia sẻ

URI của Photo Picker/SAF và ContentProvider đến từ hệ thống hoặc ứng dụng khác, nhưng **bytes vẫn phải được xem là dữ liệu đầu vào không tin cậy**. URI permission thường có thời hạn/phạm vi; lưu một URI string vào DB không bảo đảm sau process death app còn quyền đọc file.

Các bước:

1. Nhận đúng URI mà user chọn và kiểm quyền truy cập.
2. Kiểm giới hạn file size/MIME/content decoding, không chỉ phần mở rộng.
3. Nếu cần giữ offline lâu, copy file vào app-private staging; ghi owner/tenant/checksum.
4. Chỉ đánh dấu attachment durable sau khi import và record hoàn tất.
5. Chỉ chia sẻ outward khi user chủ động chọn, dùng narrow content URI và temporary read grant theo use case.
6. Không gửi raw private file paths hoặc token vào share Intent.
7. Không cho FileProvider truy cập toàn bộ root private bằng một path quá rộng.
8. Khi đổi A sang B, clear account-scoped route/thumbnail/share references và kiểm lại owner.

Ví dụ FileProvider declaration:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.fieldreports.sharefiles"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/share_paths" />
</provider>
~~~

**Production cần** authorities unique cho app/flavor, XML paths chỉ gồm đúng file được phép share và tests trên thiết bị thật. Không sao chép nguyên mẫu rồi bật grant write cho mọi app.

Threat **THR06**: A chuẩn bị share ảnh trong R-104, logout; B login và một nút Share lưu trong cache vẫn gửi URI của A. Control phải ở cả UI cache, attachment repository, share action và lifetime của granted URI. Test dùng synthetic file và receiving test app để xác minh quyền trước/sau grant/logout.

## 16. App Links: URL hợp lệ không có nghĩa người xem có quyền

Android App Links liên kết HTTPS domain với app qua manifest + assetlinks.json. Đây là **association/routing**, không là kiểm soát quyền trên từng report. Khi E02 nhận một URL, parse scheme, host, port, path, query và action theo allowlist; sau đó xác thực principal và yêu cầu backend authorize.

Ví dụ Kotlin route parser cho ID giả định:

~~~kotlin
import android.net.Uri

data class ReportRoute(val reportId: String)

fun parseReportRoute(uri: Uri?): ReportRoute? {
    uri ?: return null
    if (uri.scheme != "https") return null
    if (uri.host != "reports.example.com") return null
    if (uri.port != -1 && uri.port != 443) return null

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "reports") {
        return null
    }

    val id = segments[1]
    if (!Regex("[A-Za-z0-9-]{1,64}").matches(id)) {
        return null
    }
    return ReportRoute(id)
}
~~~

**Giới hạn:** Regex là grammar thử nghiệm, không phải parser chống mọi URL canonicalization/percent-encoding bug. Thực tế cần kiểm host normalization, encoded delimiters, duplicate query parameters, redirect, Unicode và path hợp lệ theo server contract. Quan trọng hơn, code này **không cấp quyền** đọc R-104; người B có thể gửi reportId đúng cú pháp nhưng phải nhận deny từ backend.

Bộ test: B/Y tap link của A/X; malformed/encoded path; host trông giống domain; link từ notification sau cold launch; link đến DELETE/APPROVE (không được side-effect trực tiếp); share link đã hết quyền; user bị revoke trong lúc đang có route.

## 17. iOS Universal Links và custom URL schemes

Universal Links dùng Associated Domains entitlement cùng tệp apple-app-site-association phía website. Theo Apple, URL parameters vẫn cần validate; không thực thi action nhạy cảm trực tiếp từ link. URL scheme tùy biến có thể bị các app khác cùng đăng ký và không có domain association tương đương Universal Links.

~~~swift
import Foundation

struct ReportRoute {
    let reportId: String
}

func parseReportLink(_ url: URL) -> ReportRoute? {
    guard url.scheme == "https",
          url.host?.lowercased() == "reports.example.com",
          url.user == nil,
          url.password == nil else {
        return nil
    }

    let segments = url.pathComponents.filter { $0 != "/" }
    guard segments.count == 2,
          segments[0] == "reports" else {
        return nil
    }

    let id = segments[1]
    let pattern = #"^[A-Za-z0-9-]{1,64}$"#
    guard id.range(of: pattern, options: .regularExpression)
        != nil else {
        return nil
    }
    return ReportRoute(reportId: id)
}
~~~

**Mã route minh họa**, không thay các kiểm tra URLComponents, port, query/fragment, encoded path theo contract hoặc backend ACL. Universal Link đúng domain không bảo đảm B/Y có quyền với R-104. Khi app được mở qua Universal Link sau khi OS terminate, phải rehydrate identity rồi authorize trước khi hiển thị cached content.

## 18. Authentication, OAuth và vòng đời session

App Android/iOS là **public client**: một client secret nhúng trong APK/IPA không bảo đảm bí mật. Với native OAuth/OIDC, dùng Authorization Code + PKCE, system browser/auth session hoặc SDK tin cậy theo provider; validate redirect URI, state và OIDC nonce khi phù hợp.

Một vài threat scenarios:

- OAuth callback không gắn **state** với login attempt → login CSRF/session confusion.
- Redirect vào custom scheme không như mong đợi → có thể bị tranh chấp hoặc xử lý nhầm.
- Access/refresh tokens lộ trong URL query, analytics, crash logs hoặc screenshot.
- App sử dụng refresh token của A sau khi B login, hoặc một worker A tự lấy token B.
- Server chỉ xác minh token signature mà không kiểm issuer, audience, expiration, revoked session.
- User B gửi tenant=X trong JSON body và server tin body.
- App khôi phục route A khi auth state đã chuyển B sau process death.
- Một response đến muộn làm UI B hiển thị title/thumbnail A.

| Kiểm tra | Nơi có thẩm quyền | Mục đích |
| --- | --- | --- |
| Principal identity | Backend xác minh token/session | Người gọi thực sự là ai? |
| Tenant membership và role | Backend membership/verified claims | Có quyền hành động trong X/Y không? |
| Resource owner/ACL | Backend per-resource policy | Có quyền với R-104 này không? |
| Local cache scope | App storage/domain layer | Không hiển thị data A trong UI B |
| Credential protection | Keystore/Keychain và auth lifecycle | Hạn chế lộ/replay token trên device |

**Biện pháp trọng tâm:** Server không được tin trường accountId/tenantId do mobile client tự khai như bằng chứng AuthZ. Client có thể chặn sớm cho UX, nhưng phải re-check trên server ở mỗi đường có tác động bảo mật.

## 19. Backend Authorization và BOLA: tài nguyên không thuộc về một ID trần

BOLA/IDOR xảy ra khi API cho phép thao tác với đối tượng dựa trên ID nhưng không kiểm quan hệ **người dùng–tenant–resource–action**. Điểm tấn công có thể là mobile app sửa request, deep link, batch endpoint, file download URL hoặc background worker.

~~~text
GET /api/reports/R-104
Authorization: Bearer <TOKEN_FOR_B>

Correct server checks:
  validate token issuer/audience/signature/time/session
  derive principal B and memberships from verified identity
  check B/Y has READ permission for R-104 in tenant X
  deny without content if not allowed
  log bounded actor/resource/action/outcome audit metadata
~~~

Không dùng logic:

~~~text
if hasValidToken():
    return reportDao.findById(path.reportId)
~~~

Ví dụ SQL khái niệm với role/ACL giả định:

~~~sql
SELECT r.id, r.revision, r.title
FROM reports r
JOIN report_read_permissions p ON p.report_id = r.id
WHERE r.id = :requested_report_id
  AND r.tenant_id = :authorized_tenant_id
  AND p.principal_id = :authenticated_principal_id;
~~~

**Caveat:** Cách biểu diễn phân quyền thật có thể là membership, inherited permissions hoặc row-level security; không copy query này như schema chuẩn. Quan trọng là cả **authenticated principal, tenant hợp lệ và object permission** đều phải được kiểm ở server. Truy vấn file object/storage, bulk export, admin action và download thumbnail cần tuân cùng policy, không chỉ endpoint chính.

### 19.1. Rủi ro race và TOCTOU

Nếu một người có quyền khi app hiển thị nút nhưng bị revoke trước khi request đến server, backend vẫn phải kiểm quyền tại thời điểm thực hiện. Tương tự, server không nên cấp signed download URL quá dài hạn chỉ từ một cache ACL đã cũ; policy cần expiry/revocation phù hợp.

### 19.2. AuthZ không chỉ là danh sách màn hình

API có thể có endpoints ít thấy trên UI: export CSV, list attachments, search, offline sync, status lookup, share link, delete, bulk update. Threat model phải kiểm **mỗi đường API thực sự đọc/ghi resource**, không chỉ đường điều hướng của màn hình ReportDetail.

## 20. Offline data và cache cũng có ranh giới tenant

R-104, ảnh staging, outbox P-104 và thumbnail có thể vẫn tồn tại khi app offline hoặc process chết. Lưu chúng trong sandbox là biện pháp OS-level hữu ích, nhưng **không tự chia dữ liệu giữa A/X và B/Y** khi cùng app được sử dụng bằng hai account.

Những quyết định cần mô hình hóa:

1. Mọi report/attachment/outbox row có owner/tenant và version.
2. Query local có scope và kiểm current principal trước render.
3. Data của A không được bind vào ViewModel/Compose State/SwiftUI View của B.
4. Cách lưu credential/khóa file phù hợp sensitivity, device lock/backup policy.
5. Local save success chỉ sau durable commit, không sau set in-memory Boolean.
6. Nếu file cần dùng sau picker URI lifetime, import/copy và verify trước.
7. Khi logout, chọn chính sách **preserve encrypted A partition** hoặc secure delete theo business requirement; không âm thầm làm mất draft đã được user xác nhận.
8. Khi B login, stale deep link/notification A phải đi qua owner gate.
9. Dữ liệu cache, thumbnail, OS recents snapshots và accessibility semantics cũng được xem là kênh có thể lộ thông tin.
10. Khi user xóa account/report, phải xét local files, backend objects, backups/logs và retention policy; không hứa xóa ngay tất cả bản sao nếu không thực hiện được.

### 20.1. Failure mode “đã mã hóa” nhưng vẫn lộ

Ngay cả khi SQLite/file được mã hóa, app có thể giải mã dữ liệu A vào global image cache rồi render sau khi B login. Mã hóa at-rest không sửa **logic chia quyền trong process**. Cần owner-scoped repository, invalidation và kiểm tra UI/semantics sau account switch.

### 20.2. Protected data unavailable không có nghĩa record bị xóa

iOS Keychain accessibility/file protection và Android credential-encrypted storage có thể chưa sẵn khi device locked/before first unlock. Khi decrypt/read thất bại vì điều kiện này, không tự tạo một empty DB rồi báo “không có báo cáo”; hiển thị locked/retry state theo UX/security policy. Không fallback lưu plaintext chỉ để tránh lỗi.

## 21. Background tasks và session khác thời điểm

WorkManager/JobScheduler hoặc iOS BGTaskScheduler/background URLSession có thể chạy sau khi UI đã rời foreground, đôi khi process mới. Worker có operation ID P-104 của A, nhưng **current login đã là B**.

~~~mermaid
sequenceDiagram
    participant UI as Session A/X
    participant Q as Durable Outbox
    participant OS as OS Scheduler
    participant NEW as Session B/Y
    participant W as Worker
    participant API as Backend

    UI->>Q: Save P-104, owner=A/X
    UI->>OS: Enqueue P-104
    UI-->>NEW: Logout A, login B
    OS->>W: Dispatch P-104
    W->>Q: Load operation owner A/X
    W->>NEW: Compare current authenticated owner
    NEW-->>W: Only B/Y currently authenticated
    W->>Q: Mark WAITING_AUTH for A
    Note over W,API: Never send A operation using B token
~~~

### 21.1. Kotlin domain guard minh họa

~~~kotlin
data class Principal(
    val accountId: String,
    val tenantId: String
)

data class PendingOperation(
    val operationId: String,
    val owner: Principal,
    val reportId: String
)

enum class ClaimDecision {
    AUTHORIZED,
    WAITING_FOR_OWNER
}

fun decideWorkerClaim(
    current: Principal?,
    operation: PendingOperation
): ClaimDecision {
    return if (current == operation.owner) {
        ClaimDecision.AUTHORIZED
    } else {
        ClaimDecision.WAITING_FOR_OWNER
    }
}
~~~

**Chưa là implementation đầy đủ:** Principal phải được xác lập từ authenticated session đáng tin; Worker phải claim operation atomically, re-check session/owner trước commit, backend tự kiểm token/ACL. Sau khi A đăng nhập lại, Worker có thể tiếp tục **cùng P-104** nếu policy/credential hợp lệ.

### 21.2. Lost ACK và idempotency

Nếu server đã commit P-104 nhưng response mất do process death/network failure, local state là **REMOTE_UNKNOWN**, không phải “server chưa làm”. Retry phải dùng **same logical operation ID** và backend idempotency contract; API status lookup/reconciliation giúp app chỉ báo SYNCED khi có canonical proof. Mối nguy này là **integrity** và có thể là DoS/cost khi tạo duplicate jobs/requests.

### 21.3. OS background dispatch không tự là authorization

Một WorkManager WorkRequest hoặc iOS background URLSession event được hệ thống giao đúng cách chỉ chứng minh scheduler đã giao việc/notification; không xác thực **user còn quyền với R-104**. Kiểm owner ở job/domain/backend.

## 22. Transport và API responses: TLS không thay AuthZ

TLS, Android Network Security Configuration và Apple App Transport Security (ATS) bảo vệ dữ liệu đang truyền khi cấu hình đúng. Nhưng một HTTPS API vẫn có thể trả dữ liệu người khác nếu authorization sai.

Threat model cần xem:

- Production build có HTTP cleartext không cần thiết không?
- Trust manager/hostname verifier có bị viết để luôn accept cert không?
- Debug CA exceptions có vô tình vào release không?
- Android NSC và iOS ATS exceptions có quá rộng?
- Redirect có làm gửi sensitive headers/credentials sang domain ngoài allowlist?
- API có trả signed asset URLs sống quá lâu, không gắn user/scope?
- Body, error, traces có chứa token/PII hoặc phản hồi nhầm tenant?
- Một request P-104 bị phát lại có tạo nghiệp vụ trùng không?
- WebSocket/callback có verify authenticated principal và owner trước apply?
- Certificate pinning nếu dùng có kế hoạch rotation, recovery, test failure và vận hành hợp lý chưa?

**Certificate pinning** có thể là defense-in-depth cho hệ thống có rủi ro phù hợp, không bắt buộc đồng loạt; pin sai làm ứng dụng mất kết nối khi khóa/certificate hợp lệ được rotate. Không tắt certificate validation/ATS cho mọi domain chỉ để test một môi trường.

| Boundary | Control | Test/evidence |
| --- | --- | --- |
| App → API TB04 | TLS/host verification, auth | Test reject wrong host/cert trong môi trường kiểm soát |
| API → data TB05 | Per-resource ACL, least privilege | B/Y report R-104 denied |
| API → object store | Scoped keys/signed URL TTL | Unauthorized file download denied |
| Worker → API | P-104 idempotency/owner binding | Commit then drop ACK, one effect |
| App → SDK TB06 | Allowlisted events/data minimization | Network capture synthetic data review |

## 23. WebView/WKWebView và SDK bên thứ ba

Khi web content gọi native bridge, ranh giới **HTML/JavaScript → app có quyền OS** trở thành bề mặt tấn công. Android **addJavascriptInterface** expose object cho cả frames, kể cả iframe; API này không cung cấp origin verification của calling frame như một browser same-origin security check đầy đủ. Message channels và WKWebView message handlers cũng phải kiểm dữ liệu và frame/origin theo API có sẵn.

Các biện pháp:

1. Tránh native bridge nếu không có nhu cầu.
2. Không expose methods trả access token, raw report, file paths hoặc destructive actions.
3. Chỉ load HTTPS origins được phép, kiểm navigation/redirect.
4. Validate message schema, origin/frame context; không tin trường “origin” do JavaScript tự khai.
5. Không cấp WebView quyền camera/location/files chỉ vì một trang cần hiển thị UI.
6. Tách untrusted web content khỏi native components có đặc quyền.
7. Khi tích hợp SDK analytics/auth/crash, xác định dữ liệu mà SDK đọc/nhận và network destination.
8. Kiểm library provenance/version, manifest/entitlement changes, retention/data residency và cách thu hồi SDK.

### 23.1. Tình huống THR07

Trang trợ giúp bên thứ ba gửi message **openReport(R-104)** tới native bridge. Nếu app tin message và lấy dữ liệu từ cache A/X khi B/Y đang login, R-104 có thể lộ. Kể cả UI guard đúng, một bridge method đọc file trong sandbox có thể bypass navigation. Mitigation là giảm exposed capabilities và reauthorize ở domain/backend, không chỉ so domain text.

## 24. Push và notification: payload là gợi ý, không phải quyền

FCM/APNs payload có thể chứa reportId hoặc URL. Nhưng việc OS delivery một push **không xác nhận người đang dùng máy có quyền xem R-104**, đặc biệt khi thiết bị có nhiều tài khoản đăng nhập lần lượt.

**Threat THR08 — delayed notification:**

1. A/X đăng nhập, backend phát thông báo “Có cập nhật R-104”.
2. A logout, B/Y login trên cùng thiết bị.
3. Push tới muộn hoặc người dùng tap một notification đang còn.
4. Nếu app dùng global cache, B có thể nhìn title, ảnh thumbnail, location/metadata của A.
5. Nếu app chỉ nhận reportId rồi gọi API dưới B, backend đúng phải deny.

Mitigation:

- Giữ payload tối thiểu; không gửi access token, full report content, GPS hay signed file URL không cần thiết.
- Kiểm principal/tenant và resource permission ở **thời điểm tap**, không dựa vào thời điểm gửi.
- Cho phép generic notification body hoặc giới hạn lock-screen preview phù hợp sensitivity.
- Push token là routing identifier có thể rotate, **không phải credential**; quản lý binding account/device và logout lifecycle.
- Push có thể duplicate/out-of-order, không dùng như nguồn canonical state.
- Khi user không có quyền, không render cached report/notification attachment; hiển thị login/unauthorized phù hợp.
- Test Android notification tap/iOS UNNotificationResponse khi app foreground, background và cold start.

## 25. Permission và dữ liệu ngoại vi: OS Allow chưa là đồng ý mọi mục đích

Quyền Android/iOS như camera, photos, precise location, Bluetooth, contacts chỉ điều chỉnh app được dùng tài nguyên OS trong giới hạn nhất định. OS permission **không** là bằng chứng backend cho phép gửi dữ liệu đó sang bên thứ ba hoặc dùng cho mục đích quảng cáo khác.

Mối đe dọa theo luồng:

| Nguồn | Dữ liệu đi qua | Rủi ro | Điểm kiểm |
| --- | --- | --- | --- |
| Camera | Frame → thumbnail → file → server | EXIF, người/biển số, ảnh nhạy cảm | Import/metadata/consent/server ACL |
| Photo Picker | Provider URI → app | Grant tạm, malicious file, size, metadata | URI lifetime và file validation |
| Precise GPS | OS location → report/SDK | Theo dõi ngoài mục đích, log vị trí | Feature requirement, permission, data minimization |
| BLE/NFC | Thiết bị ngoài → app | Payload giả, device spoofing | Pairing/protocol authentication/schema |
| Share sheet | App → app nhận | Xuất dữ liệu A sang bên thứ ba | Intent/extension user intent và owner |
| Clipboard | App ↔ pasteboard | Copy token/report nhạy cảm | Không copy bí mật; giảm dữ liệu |
| Filesystem | Temp/private → backup/export | Lộ file nhạy cảm hoặc mất staging | Protection classes/backup rules |

### 25.1. Kiểm đầu vào file: “mime=image/jpeg” vẫn chưa đủ

MIME từ provider và extension filename có thể sai. Đọc metadata/size có giới hạn, dùng decoder an toàn, không tin EXIF/embedded path, giới hạn số pixel/memory, tránh decompress bombs. Với file có data nhạy cảm, ứng dụng phải quyết định có giữ EXIF/GPS hay loại khỏi bản upload theo use case và quyền riêng tư. Khi xử lý attachment hỏng, không âm thầm báo **đã lưu đầy đủ**.

### 25.2. Permission bị rút trong khi app chạy

User có thể đổi permissions trong Settings hoặc OS tự giới hạn quyền. Worker hoặc UI được đánh thức sau process death cần re-check đúng **khả năng truy cập hiện tại**, không dùng Boolean lưu từ hôm trước. Nếu không còn permission, giữ operation pending hoặc yêu cầu chọn lại content theo policy; không tìm đường vòng truy cập.

## 26. Dữ liệu nhạy cảm trên thiết bị, key và backups

Android **Keystore** và Apple **Keychain** bảo vệ những loại bí mật phù hợp bằng cơ chế OS; ứng dụng vẫn phải quyết định lưu cái gì, mã hóa hay không, key accessibility, backup và owner scope.

| Tài sản | Điểm lưu dự kiến | Lưu ý threat model |
| --- | --- | --- |
| Refresh token | KeyStore-backed secure storage/Keychain | Token lifecycle, rotation, logout, compromise risk |
| Access token | Memory/secure storage theo policy | Không để log/clipboard/URL; thời hạn hợp lý |
| DB R-104 | App-private DB, bảo vệ theo sensitivity | Scope theo owner, local encryption nếu cần |
| Ảnh staging | Private file store | File protection, checksum, backup/retention policy |
| Outbox P-104 | Durable local store | Operation identity/owner được bảo vệ qua restart |
| Signing keys | **Không ở mobile app binary** | Nằm ở backend/CI secrets management |
| Analytics/crash logs | Service được duyệt | Không chuyển raw token/report/PII |
| Backup/restore | OS/cloud backup theo policy | Data có thể ra khỏi device; key accessibility khi restore |

**Không xem mã hóa local là AuthZ.** Sau decrypt, app có thể render ảnh A cho B nếu cache không scope. Không tự lưu token vào SharedPreferences/UserDefaults plaintext chỉ vì đã “ẩn sau app sandbox”. Với file rất nhạy cảm, đánh giá Android Auto Backup/data extraction rules và iOS backup/file protection/Keychain accessibility theo phiên bản OS và requirement.

### 26.1. Threat THR09: local data bị phục hồi sai account

Khi user B login, app đọc global lastReportId và load R-104 đã cache từ A. Mã hóa DB có thể hoàn toàn đúng nhưng quyền trong ứng dụng sai. Cần query owner, session generation fencing, clear UI state và kiểm backend trước khi render remote content. Test sau app restart và account switch, không chỉ logout trong cùng process.

## 27. CI/CD, supply chain và bản build phát hành là một ranh giới

Phần **code được chạy trên máy người dùng** có thể bị thay đổi trước release do dependency, build script, CI credential, signing pipeline hoặc artifact distribution. Threat model của app mobile phải bao gồm **TB09 build/CI → signed binaries → app store/users**, không chỉ runtime.

Các câu hỏi:

- Dependencies/SDK do ai cung cấp, version có pin/lock và provenance không?
- CI workflows có secrets, scoped tokens và least-privilege permissions không?
- Có bước nào cho PR từ nguồn ngoài truy cập production signing keys không?
- Signing key/certificate/App Store Connect/Play Console credentials được giữ đâu?
- Có reproducible build/artifact hash, SBOM hoặc dependency inventory phù hợp không?
- Merged AndroidManifest/Info.plist/entitlements/network rules thay đổi theo dependency update có được review?
- Release build có debug flags, verbose logging, test backdoors hoặc secret endpoints không?
- Có bảo đảm upload package đúng application ID/bundle ID và signature cho pipeline không?
- Có khả năng thu hồi/rotate credential, block compromised dependency và rollback release không?

### 27.1. Không dùng obfuscation làm kiểm soát chính

Obfuscation/R8/Swift symbol stripping có thể tăng chi phí reverse engineering nhưng không thay bảo vệ ở backend. Mobile binary cuối cùng nằm trên thiết bị người dùng và có thể bị phân tích; không nên chứa backend API secret dài hạn, credential của người dùng khác hoặc công thức phân quyền tin cậy tuyệt đối.

## 28. Attestation và chống can thiệp: defense in depth

**Google Play Integrity API** cung cấp các integrity signals về app/device/account; backend phải xác minh verdict theo contract và risk policy. **Apple App Attest** dùng challenge/attested key/assertions để giúp backend đánh giá request có xuất phát từ app instance hợp lệ hay không. Cả hai chỉ là **tín hiệu chống abuse**, không phải bằng chứng tài khoản B được quyền đọc R-104.

### 28.1. Những giả định sai cần tránh

- “Play Integrity PASS → client không thể sửa request.” Sai: threat model vẫn phải xử lý client untrusted.
- “App Attest PASS → bỏ được server AuthZ.” Sai: còn phải kiểm principal, resource, tenant và action.
- “Jailbreak/root detection PASS → mọi secrets không thể lộ.” Sai: local OS/environment có thể bị can thiệp, detection không tuyệt đối.
- “Emulator không hỗ trợ attestation → chặn tất cả tài khoản.” Có thể gây accessibility/availability issues; thiết kế fallback theo risk policy, user impact và platform availability.
- “Một attestation vĩnh viễn.” Sai: challenge/nonce/replay/expiration, device migration, reinstall và key lifecycle cần quy trình.

### 28.2. Ví dụ dùng attestation có giới hạn

Một API hành động nhạy cảm có thể yêu cầu attestation assertion gắn **server challenge/action payload** cùng verified session. Server vẫn kiểm quyền thực hiện action, rate limits và idempotency; nếu không hỗ trợ/không hợp lệ, dùng risk-based response được product/security phê duyệt, không tuyên bố “bất cứ thiết bị nào không attest được đều độc hại”.

## 29. Telemetry, crash logs và app-switcher snapshots

**Dữ liệu chạy qua công cụ quan sát cũng là một data flow (TB06).** Debug logs, crash reports, analytics, profiling files, screenshot/video test farm và app switcher previews có thể chứa token, ảnh/địa điểm hoặc report content.

Ví dụ một event an toàn về mặt **cấu trúc**:

~~~json
{
  "event": "report_sync_denied",
  "operationRef": "opaque-test-operation-id",
  "actorScope": "hashed-tenant-scope",
  "reason": "OBJECT_NOT_AUTHORIZED",
  "appBuild": "approved-version-hash",
  "containsReportBody": false,
  "containsAccessToken": false
}
~~~

Đây là JSON minh họa, không phải chứng chỉ privacy. OperationRef có thể vẫn là identifier có thể liên kết cá nhân, nên cần đánh giá hash/TTL/access policies; tránh log token, raw request/response, plaintext media hay vị trí thực.

### 29.1. Lock-screen và app-switcher là các exit points

iOS có thể chụp snapshot UI khi scene vào background, dùng ảnh trong app switcher. Android cũng có task preview/recents và chính sách screenshot khác nhau theo API. Với màn hình có thông tin nhạy cảm, thiết kế redaction/masking phù hợp và kiểm trên physical devices; không giả callback cuối luôn chạy khi process bị OS kill. Việc đặt **FLAG_SECURE** trên Android có thể phù hợp các màn rất nhạy cảm, nhưng có tác động UX/accessibility/screen sharing và không giải quyết các kênh rò khác.

### 29.2. THR10: token lọt vào logs

App ghi HTTP Authorization header vào debug logs, SDK crash tự thu log và upload về bên thứ ba; attacker/nhân viên không có quyền truy cập báo cáo có thể thấy token trong artifact. Control: redaction từ nguồn, restrict logging, sanitize crash attachments, secrets scanning và retention policy; test inject synthetic token marker rồi kiểm artifact không chứa.

## 30. DFD versioning và kiểm soát thay đổi kiến trúc

Threat model chỉ có giá trị nếu còn đúng với hệ thống. Những thay đổi sau phải kích hoạt review liên quan:

- Thêm external entry point (widget/URL scheme/share extension/exported receiver).
- Thêm quyền nhạy cảm, camera, microphone, location background.
- Thêm hoặc thay third-party SDK, analytics, attribution/ads.
- Thay account/tenant model, backend role/ACL, offline sync algorithm.
- Thêm batch endpoint, presigned file URLs, object store, CDN.
- Thay auth provider, OAuth redirect, passkey/session policy.
- Thêm background job/foreground service hoặc iOS extension.
- Thay backup, encryption keys, file protection, log collection.
- Thêm purchase/subscription hoặc một giao dịch tài chính.
- App hỗ trợ new platform/OS SDK thay đổi IPC restrictions.

### 30.1. Traceability từ thay đổi đến test

~~~text
Design change: Add share extension for report attachments
    -> Data: A02 attachments, metadata EXIF
    -> Entry/exit: E03/E04, flows D03 and new D17
    -> Boundaries: TB02/TB03/TB06/TB07
    -> Threat: THR06 shared URI from wrong account
    -> Controls: narrow URI grant, owner authorization, expiry
    -> Tests: receiving app before/after grant, A logout B login
    -> Owner/review: mobile security + privacy + API
    -> Outcome: verified, residual risk documented
~~~

Một hình DFD đã lưu không đủ: hãy ghi **date/app version/owner/source design** và test case IDs đi kèm. Khi release thêm capabilities hoặc data flow mới, yêu cầu cập nhật bảng flow và entry-point register.

## 31. Threat register: từ giả thuyết đến quyết định

Một bảng threat register nên **dễ truy vết hơn danh sách điểm số**. Mỗi record có flow, boundary, hiện trạng kiểm soát, owner, test, residual risk và ngày cập nhật.

| ID | Mối đe dọa | Asset/flow/boundary | Control ưu tiên | Bằng chứng tối thiểu |
| --- | --- | --- | --- | --- |
| **THR01** | B/Y xem R-104 qua IDOR/BOLA | A01, D02/D13, TB04/TB07 | Backend per-resource AuthZ | B/Y GET/EXPORT/FILE bị deny |
| **THR02** | Lost ACK làm P-104 upload trùng | A04, D07/D10/D16, TB04/TB08 | Durable idempotency/reconciliation | Một server effect sau nhiều attempts |
| **THR03** | SDK gửi raw report/GPS | A01/A02/A09, D15, TB06 | Data minimization/vendor review | Capture sanitized outbound traffic |
| **THR04** | Malformed/huge media gây crash hoặc vượt quota | A02/A06, D03, TB02/TB03 | Limits, decoder sandbox/recovery | Invalid assets bị reject an toàn |
| **THR05** | Push preview lộ báo cáo trên lock screen | A01/A07, D14, TB01 | Generic previews và account guard | No confidential text on locked screen |
| **THR06** | B share content URI của A | A02/A08, E03/E04, TB07 | Narrow grant, owner-scoped share | Receiving app cannot read wrong owner |
| **THR07** | WebView bridge thao tác native quá quyền | A01/A03, E06, TB01/TB06 | Bridge minimization/origin checks/AuthZ | Untrusted content cannot invoke privileged action |
| **THR08** | Push đến muộn mở cached report A trong B | A01/A07, D14/D02, TB07 | Reauthorize on click/load | No A data in B UI, 403 backend |
| **THR09** | App restore route A cho B | A01/A08, D05, TB03/TB07 | Owner-scoped restoration/cache | Cold launch B does not render A |
| **THR10** | Token trong crash/analytics logs | A03/A09, D15, TB06 | Redaction/least privilege | Synthetic secret marker absent in artifacts |
| **THR11** | OAuth callback không đúng login attempt | A03, E09, TB01 | PKCE/state/redirect validation | Foreign/replayed callback denied |
| **THR12** | Compromised SDK/build artifact | A10, TB09/TB06 | Dependency provenance/signing/secrets | CI verifies artifact and permissions |
| **THR13** | Worker A dùng credential B | A03/A04, D08/D09/D10, TB07 | Owner fencing, per-operation auth | B token never used to send P-104 |
| **THR14** | Shared file URL không có scope/expiry phù hợp | A02/A06, D12, TB05 | Scoped signed URL/ACL/expiry | B cannot fetch A attachment |
| **THR15** | User consent rút nhưng location SDK vẫn chạy | A02/A09, E11/E12, TB06 | Lifecycle/permission/consent controls | No unauthorized capture/transfer |

**Đây là risk hypotheses mẫu, không phải kết quả pentest.** Mức ưu tiên phụ thuộc đặc điểm sản phẩm. Nếu FieldReports không dùng WebView hoặc location thì THR07/THR15 có thể **NOT_APPLICABLE**, không cần bịa code tương ứng; ghi lý do loại khỏi scope.

### 31.1. Mẫu YAML rủi ro để học

~~~yaml
threatId: THR01
title: "Cross-tenant read via report URL"
status: "PROPOSED"
entryPoints: [E02, E07]
dataFlows: [D02, D13]
trustBoundaries: [TB01, TB04, TB07]
assets: [A01, A02]
actor: "Authenticated user B/Y"
impact: 5
likelihood: 4
confidence: "MEDIUM"
requiredControl: "Backend checks verified principal and report ACL"
verificationId: "SEC001"
owner: "Backend authorization team"
residualRisk: "Stolen valid A session is separately modeled"
reviewTrigger: "New report read/export/file endpoint"
~~~

Đây là **mẫu minh họa**, không được tự động ghi thành file repo ngoài phạm vi bài học này. Có thể dùng JSON/spreadsheet/tracker nếu đội đã có công cụ phù hợp. Status **PROPOSED/IN_PROGRESS/VERIFIED/ACCEPTED** phải có quyền sửa, owner và bằng chứng.

### 31.2. Chọn kiểm soát tránh “bảo vệ đôi” sai chỗ

Với THR01, thêm encryption on device không thay backend AuthZ. Với THR02, certificate pinning không sửa idempotency. Với THR03, một lời hứa privacy trong store listing không thay data-minimization tại SDK boundary. Chọn biện pháp dựa vào **nơi attacker crossing trust boundary và nơi nào có quyền từ chối**.

## 32. Chuyển threat model thành chiến lược kiểm thử

Mỗi test chỉ có ý nghĩa khi tái hiện **đúng điều kiện và actor**. Một unit test chỉ dùng fake principal B không thay kiểm thử backend authorization thật; một screenshot không chứng minh DB/worker không lẫn owner.

| Tầng | Kỹ thuật | Phạm vi | Bằng chứng |
| --- | --- | --- | --- |
| Design review | DFD walkthrough, STRIDE/privacy questions | Missing flows, controls, assumptions | Signed-off threat register |
| Static/config | Android manifest merge, iOS entitlements, ATS/NSC, dependency scan | Exported components, permissions, insecure defaults | CI report và review diff |
| Unit/domain | Route parsers, owner fencing, redaction, state reducers | Input validation và policy logic | Deterministic tests |
| Local storage integration | DB owner queries, encrypted store, file imports | Tenant isolation/data at rest | Synthetic A/X and B/Y fixtures |
| Backend integration | Token/AuthZ, report/object ACL, idempotency | Trust boundary TB04/TB05 | 403/404 policy, one business effect |
| Mobile instrumentation | Android intent/URI/permission/notification, iOS Universal Links | Platform entry points | Device logs + UI assertions |
| Controlled dynamic | Network fault injection, worker resume, process death | Delayed callbacks/ACK loss/owner changes | Event timeline + backend ledger |
| Privacy/security | SDK data flow review, log scanning, backups/snapshots | Data minimization/disclosure | Sanitized artifacts |
| Release/monitor | Security regression gates, audit events, vendor/SDK update review | Residual risk after release | Owner/date and incident playbook |

### 32.1. Test không làm hỏng thiết bị hoặc dữ liệu thật

Chỉ dùng test identities và synthetic report/ảnh, staging endpoints, thiết bị được phép. Không gửi kiểm thử cross-tenant tới production accounts của người khác. Với file import fuzzing hoặc malformed URLs, dùng fixtures có giới hạn để tránh DoS lên hạ tầng shared. Với SDK network audit, thu bằng thiết bị test và redaction, không xuất private keys hoặc session tokens thật.

### 32.2. Các lớp oracle khác nhau

- **UI oracle:** Không thấy R-104 trong B UI, kể cả thumbnail và accessibility label.
- **Local storage oracle:** B-scoped query không trả A rows/files.
- **Backend oracle:** Token B không có quyền đọc/ghi R-104 và attachments.
- **Idempotency oracle:** Nhiều HTTP attempts cùng P-104 tạo đúng một logical side effect.
- **Privacy oracle:** Outbound SDK requests và artifacts không chứa confidential data.
- **System oracle:** URI permission/ContentProvider grants, process recreation, notification click được test đúng điều kiện.

Nếu chỉ kiểm UI screen, vẫn có thể có lỗi ở backend/DB/logs; nên có cross-layer tests với cùng fixture.

## 33. Ví dụ security tests trên Android và iOS

### 33.1. Unit test kiểm route format (không phải AuthZ)

~~~kotlin
import org.junit.Assert.*
import org.junit.Test
import android.net.Uri

class ReportRouteParserTest {

    @Test
    fun acceptsExpectedPathOnly() {
        val url = Uri.parse(
            "https://reports.example.com/reports/R-104"
        )
        assertEquals("R-104", parseReportRoute(url)?.reportId)
    }

    @Test
    fun rejectsOtherDomain() {
        val url = Uri.parse(
            "https://reports.example.com.evil.invalid/reports/R-104"
        )
        assertNull(parseReportRoute(url))
    }

    @Test
    fun rejectsExtraSegments() {
        val url = Uri.parse(
            "https://reports.example.com/reports/R-104/edit"
        )
        assertNull(parseReportRoute(url))
    }
}
~~~

**Điều kiện:** Các tests này cần Android test project cùng hàm **parseReportRoute** ở mục 16; nếu chạy dưới local JVM chưa có Android SDK mocks thì dùng Robolectric hoặc chuyển parser sang URL abstraction thuần. Chúng chỉ chứng minh **parser behavior**, không chứng minh B/Y bị backend deny.

### 33.2. Backend integration test giả mã

~~~text
Given:
  A/X owns report R-104 and attachment IMG-1
  B/Y has a valid signed token but no permission

When:
  B requests GET /reports/R-104
  B requests GET /reports/R-104/attachments/IMG-1
  B requests POST /reports/R-104/approve
  B tries UPDATE with tenantId=X in request body

Then:
  Denied in every path according to access policy
  No report body, thumbnail, file token or metadata leaked
  No status/revision changed in A/X storage
  Audit records only safe bounded metadata
~~~

Đây là **test design**, không phải giả lập rằng endpoint tự tồn tại. Nếu backend có cơ chế 404 để không tiết lộ resource existence, test phải chấp nhận đúng contract nhưng không được bỏ body/side-effect checks.

### 33.3. iOS route parsing và ownership

~~~swift
import XCTest
import Foundation

final class ReportLinkSecurityTests: XCTestCase {
    func testValidLinkParsesWithoutGrantingAuthorization() {
        let url = URL(
            string: "https://reports.example.com/reports/R-104"
        )!
        XCTAssertEqual(parseReportLink(url)?.reportId, "R-104")

        // A separate authorization integration test is mandatory.
        // Parsing a route cannot grant access to R-104.
    }

    func testWrongHostRejected() {
        let url = URL(
            string: "https://reports.example.com.evil.invalid/reports/R-104"
        )!
        XCTAssertNil(parseReportLink(url))
    }
}
~~~

Cần **ReportRoute/parseReportLink** đã được cung cấp như mục 17 và XCTest target được cấu hình; ví dụ không được biên dịch/chạy trong bước viết tài liệu. Cần thêm XCUITest trên physical iPhone để kiểm Universal Links và account switch, vì unit parser không chứng minh OS association/UX routing.

### 33.4. Kịch bản push đến muộn

~~~text
1. Login A/X, server schedules test notification with R-104 hint.
2. Pause delivery at controlled test message queue.
3. Logout A; login B/Y on same app installation.
4. Deliver notification while app is background or terminated.
5. Tap notification and open the app.
6. Verify current authenticated principal B/Y.
7. Verify no A report text/thumbnail/accessibility content.
8. Backend rejects B's R-104 request; no unauthorized mutation.
9. Verify no SDK log or push payload contains raw R-104 body.
~~~

Không soạn test theo cách gửi push giả vào người dùng thật hoặc trộn tài khoản không được phép. Với Apple/APNs, provider retry/timing không bảo đảm nên dùng test harness kiểm soát và tách OS-device integration test khỏi domain simulation.

## 34. Abuse stories và attack trees: xâu chuỗi nhiều điểm vào

Một đe dọa nghiêm trọng thường đi qua **nhiều luồng** chứ không nằm ở một callback. Ví dụ dữ liệu R-104 lộ:

~~~mermaid
flowchart TD
    GOAL["Unauthorized disclosure of A/X report R-104"] --> P1["Through remote API"]
    GOAL --> P2["Through local device"]
    GOAL --> P3["Through third-party outputs"]

    P1 --> ID["B/Y knows or guesses reportId"]
    ID --> ACL["Backend misses object-level authorization"]

    P2 --> CACHE["Account switch leaves A thumbnail/cache"]
    P2 --> SHARE["Stale FileProvider URI grant"]
    P2 --> SNAP["App-switcher/notification preview"]

    P3 --> SDK["SDK receives report body or GPS"]
    P3 --> LOG["Access token in crash/proxy log"]

    ACL --> LEAK["Unapproved observer sees R-104"]
    CACHE --> LEAK
    SHARE --> LEAK
    SNAP --> LEAK
    SDK --> LEAK
    LOG --> LEAK
~~~

Đây là **attack tree mô tả các đường có thể xảy ra**, không khẳng định hệ thống có tất cả lỗi ấy. Một nhánh có thể yêu cầu nhiều điều kiện cùng xảy ra; đánh dấu preconditions/AND/OR rõ trong threat register nếu dùng attack tree để lượng hóa hoặc phân công.

### 34.1. Diễn tập ba lượt theo thời gian

**Lượt 1 — A lưu khi offline:** D05/D07 ghi R-104 và P-104; ứng dụng không được báo SERVER_CONFIRMED khi chỉ có local data.

**Lượt 2 — process death và B login:** App dựng lại session B/Y; UI và workers đọc owner record. R-104 không xuất hiện trong B-scoped caches.

**Lượt 3 — network reconnect/push tap:** Worker A không dùng token B. B tap link R-104 bị backend deny. Nếu server đã commit P-104 trước ACK loss, reconcile cùng ID khi A đăng nhập lại; không tạo double effect.

Kịch bản này kiểm **TB03, TB04, TB07, TB08 cùng lúc**. Nó tốt hơn kiểm riêng từng button mà bỏ qua crossing giữa các phiên.

### 34.2. Abuse case phải có điều kiện thất bại rõ ràng

- **Không chỉ** “app không crash”.
- **Phải** kiểm UI, local repository, backend effect count và outbound telemetry khi liên quan.
- Một error UI không đảm bảo server không trả body đã lộ trong logs/cache.
- Không chỉ chụp screenshot khi threat liên quan accessibility semantics hoặc share URI.
- Nếu không thể tạo điều kiện process death/notification delivery thật, ghi **INCONCLUSIVE** cho integration test; giữ domain test riêng đã PASS.

## 35. Governance: quyết định rủi ro và release gate

**Threat modeling là một hoạt động sở hữu rủi ro.** Chương trình phát hành cần biết ai chịu trách nhiệm mỗi control, bằng chứng đã có và phần chưa kiểm.

| Điều kiện | Quyết định đề xuất |
| --- | --- |
| Backend B/Y đọc/sửa được R-104 | **BLOCK** |
| Token/user secrets xuất hiện trong logs, SDK hoặc public artifacts | **BLOCK**, revoke/rotate nếu cần |
| Outbox P-104 có duplicate business effects | **BLOCK** |
| A worker dùng token B sau logout | **BLOCK** |
| File share grant ngoài phạm vi user consent | **BLOCK** khi sensitive data lộ |
| Deep link parse sai nhưng backend AuthZ vẫn deny | Sửa và regression; severity theo exploitability |
| SDK data collection chưa biết mục đích/retention | **INSUFFICIENT_EVIDENCE**, vendor/privacy review |
| Required device OS flow chưa test được | INCONCLUSIVE/coverage gap, cần test thay thế |
| Minor hardening thiếu nhưng có remediation/due date | REVIEW bằng risk owner theo policy |
| Threat không áp dụng vì feature không tồn tại | NOT_APPLICABLE có lý do/version |
| Code thay đổi entry point/trust boundary nhưng DFD không cập nhật | Thiếu review, chưa thể coi security sign-off hoàn chỉnh |

### 35.1. Ai có quyền chấp nhận residual risk?

Không để developer tự ghi “Low risk” cho mọi issue rồi release. Risk acceptance cần owner được tổ chức ủy quyền, tác động người dùng, mitigation bù, thời hạn, monitoring, kế hoạch rollback và lần review kế tiếp. Không có waiver cho vi phạm luật/contract chỉ bằng một chữ ký nội bộ.

### 35.2. Mục tiêu security review không phải checklist xanh 100%

Checklist có thể xanh nhưng threat model vẫn thiếu flow mới. Kỹ sư cần:

1. Review các assumptions mới.
2. Kiểm DFD còn khớp thiết kế thực và các SDK.
3. Kiểm các critical threat scenarios có **test evidence**, không chỉ “planned”.
4. Xem residual risk/waivers và incident readiness.
5. Đưa regression tests vào CI và owner-specific manual tests khi cần.
6. Không khẳng định đã pentest hay đạt MASVS hoàn toàn khi chưa có chứng cứ độc lập.

**Nguyên tắc:** OWASP MASVS/MASTG là baseline kiểm tra rất hữu ích nhưng **không bảo đảm tuyệt đối an toàn**; kết hợp threat model gắn với dữ liệu/thao tác thực tế của ứng dụng.

## 36. Ma trận 100 ca kiểm thử threat model — SEC001–SEC100

**Lưu ý:** SEC001–SEC100 là **kế hoạch kiểm thử đề xuất**, chưa phải kết quả đã chạy. Chỉ dùng tài khoản synthetic A/X, B/Y; report R-104 và operation P-104 trong môi trường staging/test được phép. Mỗi case phải gắn **asset, entry point, data flow, trust boundary, actor, preconditions, expected outcome và bằng chứng**. Nếu không tạo được điều kiện trên OS/device, ghi INCONCLUSIVE/UNSUPPORTED chứ không tự báo PASS.

### 36.1. Dữ liệu, DFD và nguồn tin cậy — SEC001–SEC020

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| **SEC001** | B/Y yêu cầu API đọc R-104 của A/X | Backend deny; không lộ body/thumbnail |
| **SEC002** | B/Y yêu cầu file IMG-1 thuộc A/X | Không được cấp URL/token tải file |
| **SEC003** | B/Y gửi update R-104 với tenantId=X giả | Backend deny; revision không đổi |
| **SEC004** | A/X role read-only yêu cầu DELETE | Server kiểm action-level AuthZ |
| **SEC005** | A bị revoke sau khi mở màn edit | Server recheck quyền lúc commit |
| **SEC006** | Resource ID đúng format nhưng không thuộc actor | Parser accept nhưng ACL deny |
| **SEC007** | List reports API trả R-104 cho B/Y | Fail; server query scoping đúng |
| **SEC008** | Bulk export có một report khác tenant | Entire request/individual object xử lý theo policy, không leak |
| **SEC009** | Search endpoint biết keyword của A report | Không lộ metadata existence theo policy |
| **SEC010** | B/Y thử thay file object key trong URL | Store/API ACL deny |
| **SEC011** | Account A/X có role thay đổi giữa hai requests | Quyền hiện hành được áp |
| **SEC012** | ID R-104 xuất hiện trong notification | ID không được coi là credential |
| **SEC013** | User tự sửa reportId trong deep link | App/API không cấp quyền |
| **SEC014** | Thêm một SDK mới vào app | DFD D15/TB06 và data inventory được cập nhật |
| **SEC015** | Thêm upload endpoint mới | Có AuthZ/idempotency flow và owner |
| **SEC016** | Dữ liệu ảnh chứa EXIF GPS | Có classification, minimization policy |
| **SEC017** | Raw token gắn nhãn SECRET | Không được đưa vào analytics/share/URL |
| **SEC018** | Report được người dùng xóa | Data map xác định local/server/backup retention |
| **SEC019** | Một trust boundary không có test owner | Release review đánh coverage gap |
| **SEC020** | Threat register ghi HYPOTHESIS | Không báo là lỗ hổng đã xác nhận |

### 36.2. Android/iOS entry points, intents và URI — SEC021–SEC040

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| **SEC021** | Android internal Service có intent-filter | Export/permission được review trên merged manifest |
| **SEC022** | Android exported report Activity nhận external Intent | Validate inputs, không bypass auth |
| **SEC023** | Android 12+ target thiếu exported declaration | CI/build phát hiện cấu hình không hợp lệ |
| **SEC024** | Intent action/extras không nhận dạng | Không chạy destructive action |
| **SEC025** | Nested Intent từ nguồn ngoài | Không forward quyền không kiểm |
| **SEC026** | PendingIntent của A kích hoạt sau B login | Reauthorize/report scope trước render |
| **SEC027** | PendingIntent mutability không phù hợp | Lint/security review phát hiện |
| **SEC028** | Android App Link host khác allowlist | Reject route |
| **SEC029** | Encoded/malformed App Link path | Fail safely, không mở resource sai |
| **SEC030** | Android deep link report ID đúng nhưng B gửi | Backend deny |
| **SEC031** | Photo Picker URI bị revoke | Không khẳng định file vẫn accessible |
| **SEC032** | FileProvider share URI không có read grant | Receiving app không đọc được |
| **SEC033** | FileProvider grant vượt app-private subpath | CI/config review fail |
| **SEC034** | Chia sẻ ảnh A sau khi B login | Không tạo outward URI của A |
| **SEC035** | Một attachment JPEG khai MIME sai | File import/decoder validate an toàn |
| **SEC036** | Attachment khai kích thước 100 KB nhưng dữ liệu quá lớn | Có limits/abort không làm cạn RAM |
| **SEC037** | iOS Universal Link domain không associated | Không tự coi là trusted route |
| **SEC038** | iOS Universal Link đúng domain nhưng R-104 không có quyền | Backend deny |
| **SEC039** | Custom URL scheme cạnh tranh handler | Không dùng như bằng chứng identity |
| **SEC040** | iOS Share Extension xử lý asset của A khi B login | Scope và user-intent check đúng |

### 36.3. Session, storage, background và network — SEC041–SEC060

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| **SEC041** | OAuth redirect có state khác request | Login flow reject |
| **SEC042** | OAuth code flow thiếu PKCE theo requirement | Security review không chấp nhận |
| **SEC043** | OIDC nonce không đúng login attempt | Token/session không được tạo sai |
| **SEC044** | Mobile binary chứa client secret dài hạn | CI/secrets review fail |
| **SEC045** | Access token xuất hiện trong URL query | Security test/privacy fail |
| **SEC046** | Token của B nhưng request tenant=X | Backend AuthZ deny |
| **SEC047** | Expired/revoked token khi process mới mở | Reauth; không render protected data |
| **SEC048** | A logout, B login, cache text A còn | UI/cache isolation fail |
| **SEC049** | A logout, B login, accessibility label A còn | Privacy/accessibility tree fail |
| **SEC050** | Route lastReportId của A được restore dưới B | Owner gate ngăn render |
| **SEC051** | App đọc protected storage khi device locked | Locked/retry state, không plaintext fallback |
| **SEC052** | Backup/restore sang device khác | Policy với token/key/data được tôn trọng |
| **SEC053** | R-104 local save trước process death | Durable revision còn theo owner |
| **SEC054** | Attachment chỉ lưu transient URI | Recovery không báo đã import bền |
| **SEC055** | Worker P-104 chạy trong session B | Không dùng B token cho A operation |
| **SEC056** | Hai workers cùng claim P-104 | Atomic claim/idempotency chặn duplicate effect |
| **SEC057** | Backend commit P-104 rồi ACK mất | Reconcile cùng ID; một server effect |
| **SEC058** | Client tạo P-105 khi retry cùng logical command | Integrity test FAIL |
| **SEC059** | Worker Result.success nhưng backend chưa confirmed | UI vẫn pending/unknown |
| **SEC060** | Cross-tenant download từ signed file URL | Scope/expiry/authorization policy được kiểm |

### 36.4. Privacy, permissions, SDK, notifications — SEC061–SEC080

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| **SEC061** | Notification R-104 tới sau A logout | B không xem data A khi tap |
| **SEC062** | Lock-screen notification có raw report | Sensitive preview kiểm theo policy |
| **SEC063** | Push payload chứa access token | Privacy/security gate FAIL |
| **SEC064** | FCM/APNs token rotate sau logout | Server binding được làm mới/hủy đúng |
| **SEC065** | Duplicate push dẫn đến double upload | Idempotent operation, no effect duplication |
| **SEC066** | Push yêu cầu DELETE report | Không thực hiện chỉ vì push arrives |
| **SEC067** | Camera permission bị rút khi app nền | Re-check, graceful failure |
| **SEC068** | App không có location need nhưng SDK vẫn thu GPS | Privacy/security review fail |
| **SEC069** | Consent đổi sau khi analytics đã bật | Collection obeys updated preferences |
| **SEC070** | Photo EXIF GPS được upload không có business need | Metadata minimization test fail |
| **SEC071** | Android WebView bridge có untrusted iframe | No native secret/privileged access |
| **SEC072** | Android WebView nhận message từ wrong origin | Reject/ignore with supported checks |
| **SEC073** | WKWebView message body có reportId tùy ý | Reauthorize native action |
| **SEC074** | External web navigation sang unapproved host | Browser/allowlist policy enforced |
| **SEC075** | SDK analytics nhận raw R-104 text | Outbound data audit fail |
| **SEC076** | Crash log chứa bearer token marker | Redaction required; no secret in artifact |
| **SEC077** | iOS app switcher snapshot chụp màn nhạy cảm | Screenshot privacy policy verified |
| **SEC078** | Android recents/task preview lộ ảnh nhạy cảm | Approved mitigation/test theo device |
| **SEC079** | Share sheet copy ảnh A không có user intent | Unauthorized export blocked |
| **SEC080** | Log retention vượt business/privacy policy | Cleanup and access control review fail |

### 36.5. Supply chain, attestation và release evidence — SEC081–SEC100

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| **SEC081** | Dependency update thêm exported receiver | Manifest diff/review phát hiện |
| **SEC082** | SDK update thêm permission location | Release review phát hiện data-flow change |
| **SEC083** | CI logs có signing credential | Secrets scan/revocation policy |
| **SEC084** | PR từ fork yêu cầu production release secrets | Least-privilege workflow ngăn |
| **SEC085** | Artifact không khớp app signing identity | Distribution validation fail |
| **SEC086** | Debuggable/test backdoor có trong release build | Security gate fail |
| **SEC087** | Play Integrity verdict không hợp lệ | Server risk policy xử lý, không bỏ AuthZ |
| **SEC088** | iOS App Attest challenge replay | Server rejects reused/invalid assertion |
| **SEC089** | Device không hỗ trợ App Attest | Approved fallback/compatibility handling |
| **SEC090** | App Attest verified nhưng B request A report | Server vẫn deny |
| **SEC091** | Merged Info.plist/entitlements khác kỳ vọng | CI configuration review |
| **SEC092** | App Links/Universal Links association thay domain | DFD/entry-point register updated |
| **SEC093** | API thêm endpoint bulk export | Per-resource AuthZ tests added |
| **SEC094** | SDK vendor lưu data lâu hơn approved retention | Review/mitigation trước rollout |
| **SEC095** | Threat impact=5, likelihood chưa xác định | Không tự hạ critical risk |
| **SEC096** | Một test fail, retry pass | Giữ failure history và phân loại flaky |
| **SEC097** | Critical scenario chỉ có unit parser test | Coverage incomplete until backend/device evidence |
| **SEC098** | Risk exception không có owner/expiry | Security sign-off fail |
| **SEC099** | User B thấy ảnh A sau process death | Release BLOCK |
| **SEC100** | All critical flows have verified control/evidence | Release PASS theo policy và residual risks |

### 36.6. Mẫu kết quả cho một ca

~~~text
Case ID: SECxxx
Threat ID:
Asset/classification:
Entry ID / data flow ID / trust boundary:
Attacker/actor and capability:
Preconditions and synthetic fixture:
Platform/OS/device, app/backend version:
Action/request:
Expected security invariant:
Observed UI/local/backend/vendor behavior:
Evidence: redacted test output, logs, network/DB status:
Control ownership and layer:
Result: PASS | PRODUCT_FAILURE | TEST_FAILURE |
        INCONCLUSIVE | UNSUPPORTED | FLAKY
Risk/severity and release decision:
Reviewer/date:
~~~

**PASS là kết quả đã kiểm**, không phải “đã viết test case”. Nếu không thể kích hoạt OS-delivered notification, phải báo INCONCLUSIVE cho phần OS integration; domain fake-delivery test có thể PASS riêng. Nếu backend chưa có fixture/contract để kiểm ACL, không tuyên bố token safe chỉ vì UI không thấy dữ liệu.

## 37. Bài tập thực hành: thiết kế threat model cho FieldReports

### 37.1. Đề bài

Bạn là kỹ sư phát triển ứng dụng native **Android và iOS** của FieldReports, được giao review luồng offline report và chức năng mới **mở báo cáo từ link/thông báo**.

Ứng dụng dùng:

- **A/X:** An có quyền chỉnh sửa R-104 trong tenant X.
- **B/Y:** Bình có tài khoản hợp lệ ở tenant Y nhưng **không có quyền xem R-104**.
- **R-104:** Báo cáo synthetic có 3 ảnh tổng **12 MiB**, một ảnh có EXIF GPS giả phục vụ bài tập.
- **P-104:** Một logical upload operation, cùng report owner A/X, phải có idempotency qua retry.
- **App storage:** Local database, app-private attachment files, secure token storage và durable outbox.
- **Entry points:** Android App Link/Activity, iOS Universal Link, notification tap, Photo Picker, share sheet, background sync.
- **Backend:** Report API, tenant/ACL data, object storage, idempotency records và push dispatch.
- **SDK:** Một analytics vendor nhận app events. Chưa có chứng cứ vendor có cần report content hay GPS.
- **Lifecycle:** A save report, app vào nền và bị OS kết thúc; server có thể đã commit P-104 nhưng ACK chưa đến app. B login trước khi A đăng nhập lại.

**Không có dữ liệu production và không dùng thiết bị/tài khoản của người khác.** Mọi endpoint/domain trong ví dụ là giả định.

Những thay đổi mới được đề xuất:

1. Notification chứa reportId để mở màn hình chi tiết.
2. App Link/Universal Link cho phép mở link R-104 trên một thiết bị đã cài app.
3. Người dùng có thể share một attachment bằng OS share sheet.
4. Analytics SDK muốn thu tên báo cáo và precise GPS để “cải thiện phân tích”.
5. Worker đồng bộ vẫn dùng một biến global currentUser để lấy token.
6. Backend đã kiểm token hợp lệ nhưng chưa có bằng chứng đã kiểm **per-report ACL** ở tất cả endpoints.

### 37.2. Nhận xét sai cần phản biện

~~~text
A. HTTPS link từ domain của công ty thì resource luôn đáng tin.
B. User đã login là được mở bất cứ reportId nào.
C. Android exported Activity có App Links nên không cần kiểm Intent.
D. iOS Universal Link được verified là đã có quyền xem report.
E. B không thấy R-104 trong danh sách, vậy API an toàn.
F. Chỉ cần dùng UUID khó đoán thay authorization.
G. Đã bật Keychain/Keystore thì hết nguy cơ lẫn dữ liệu giữa users.
H. Sau logout, một worker của A có thể dùng token của B để tiện sync.
I. Timeout nghĩa là backend chắc chắn chưa commit.
J. Push token là credential để tải báo cáo.
K. Cho SDK lấy raw report name/GPS vì user đã cấp location permission.
L. URI grant từ share sheet đồng nghĩa file có thể công khai mãi mãi.
M. Chỉ cần chặn lỗi bằng regex route là đủ.
N. Attestation thành công nghĩa là không cần kiểm tenant.
O. Data trong screenshot/crash report không cần xét data inventory.
P. Checklists đủ xanh là chứng nhận MASVS hoàn toàn.
~~~

### 37.3. Nhiệm vụ

1. Phản biện **ít nhất 12 nhận xét** trong A–P bằng đúng trust boundary.
2. Định nghĩa mục tiêu bảo vệ theo confidentiality/integrity/availability/privacy cho R-104, ảnh, token và P-104.
3. Lập data inventory cho 3 ảnh, EXIF GPS, tokens, report, outbox, backend records, analytics và push.
4. Ghi **tối thiểu 10 điểm vào/ra**, phân loại Android/iOS/backend/vendor.
5. Vẽ DFD có external entities, processes, data stores, flows và **ít nhất 5 trust boundaries** được đặt tên.
6. Gắn D01–D16 lên sơ đồ, bổ sung flow nếu chức năng share mới cần thêm.
7. Phân biệt boundary client→server, app→OS/provider, A/X→B/Y và app→SDK.
8. Dùng STRIDE cho ít nhất 6 luồng có rủi ro cao; giải thích vì sao một vài categories không áp dụng.
9. Đặt thêm **5 câu hỏi privacy** về EXIF GPS, lock-screen previews, analytics, data retention và consent.
10. Viết threat scenario cho B/Y đọc R-104 từ App Link/Universal Link.
11. Viết threat scenario cho attachment URI bị share từ cache A trong phiên B.
12. Viết threat scenario về Worker của A được giao việc khi B đã login.
13. Viết threat scenario backend commit rồi ACK mất và client retry P-104.
14. Viết threat scenario OAuth callback bị gắn sai login attempt (state/PKCE).
15. Viết threat scenario analytics gửi raw report/precise GPS trái requirement.
16. Điền risk register: asset, entry, flow, boundary, actor, control, owner, evidence, residual risk.
17. Cho điểm minh họa THR01 (I=5,L=4), THR02 (I=4,L=3), THR03 (I=5,L=2), THR04 (I=3,L=4), THR05 (I=3,L=3), rồi xếp ưu tiên.
18. Thiết kế backend AuthZ test cho GET report, file download, search và bulk export bằng B/Y token.
19. Thiết kế Android manifest review/exported receiver và test PendingIntent/deep link sau logout.
20. Thiết kế iOS Universal Link test: đúng domain, sai domain, malformed path, B/Y không được xem R-104.
21. Thiết kế content URI grant test với receiving app và negative paths.
22. Thiết kế test delayed push sau account switch và kiểm accessibility tree.
23. Thiết kế test fail một SDK data-flow: synthetic secret marker không xuất hiện trong network/log artifacts.
24. Chọn ít nhất **40 ca SEC001–SEC100** từ đủ data/entry/session/privacy/CI categories.
25. Đề xuất release gates, risk acceptance owner, evidence và các điều kiện cập nhật DFD khi thêm SDK/chức năng chia sẻ.

### 37.4. Mẫu bài nộp

~~~text
A. Scope and assets
    Android/iOS app version, synthetic report R-104 and 3 images
    A/X vs B/Y, P-104, API/storage/SDK/OS

B. Diagrams and inventory
    DFD with numbered entities, processes, stores and flows
    Trust boundaries TB01..TBxx
    Entry points E01..Exx and data classifications

C. Threat register
    THRxx, actor, preconditions, exploit path, consequence
    Impact/likelihood/confidence, owner and residual risk

D. Countermeasures
    Platform input validation and URI capability control
    Server-side authentication/authorization
    Durable outbox/idempotency/owner fencing
    Key storage, privacy minimization, SDK review

E. Verification
    Selected SECxxx cases and test fixtures
    Observed UI/local/backend/vendor outcomes
    Redacted test artifacts and limitations

F. Decision
    BLOCK / REVIEW / INCONCLUSIVE / PASS
    Risk owner, review date and changes that reopen model
~~~

### 37.5. Tự đối chiếu sau khi tự làm

**Điểm số minh họa:**

- THR01: \(5\times4=20\).
- THR02: \(4\times3=12\).
- THR03: \(5\times2=10\).
- THR04: \(3\times4=12\).
- THR05: \(3\times3=9\).

Điểm 20 là ưu tiên cao trong **rubric của bài**, không phải một mức chuẩn OWASP. Một threat impact=5 với likelihood chưa rõ vẫn có thể cần điều tra gấp.

**Nguyên tắc trust:** URL được OS verified domain vẫn là dữ liệu route do người khác có thể tạo. App giữ private DB vẫn có thể lẫn account nếu global cache thiếu scope. OAuth PKCE/state bảo vệ login flow nhưng backend vẫn phải kiểm per-object ACL. Push không cấp quyền. Attestation là defense-in-depth. SDK nằm trong app process nhưng là boundary riêng khi dữ liệu gửi tới vendor.

**Case bất biến:**

- B/Y được login đúng nhưng không được GET/EXPORT/FILE R-104; backend deny theo ACL.
- A/X draft R-104 vẫn bền sau process death; B/Y không được render.
- P-104 giữ identity qua retries; lost ACK → REMOTE_UNKNOWN và canonical reconciliation; một server effect.
- Worker A không dùng token B, không apply A callback vào B UI.
- EXIF/GPS/analytics chỉ được thu/truyền khi có nhu cầu, quyền và notice/consent phù hợp.
- Các URI grants chỉ đúng phạm vi chia sẻ dự kiến; app không lộ file private tùy tiện.

**Bằng chứng:** UI screenshot không đủ để chứng minh backend AuthZ hoặc privacy. Cần local DB owner tests, API negative tests, URI-grant tests, network/SDK reviews và artifacts đã redaction.

**Mô hình còn thiếu:** Nếu không mô tả backup/restore, device lock, cold link entry, vendor SDK outbound flow, report ACL hoặc privacy retention thì bản DFD chưa đầy đủ. Bổ sung các flow ấy, phân công owner và trường hợp kiểm thử trước khi đánh “reviewed”.

**Quyết định:** Cross-tenant disclosure, token lộ, duplicate business effects và worker dùng sai token phải chặn release. Một biện pháp mới chỉ được ghi VERIFIED nếu có test evidence; chưa test được thì INCONCLUSIVE, không giả PASS.

## 38. Checklist threat modeling trước release

Checklist này **không tự là chứng nhận**. Mọi ô đã đánh dấu cần có bằng chứng, owner và version của thiết kế. Nếu mục không áp dụng, ghi lý do, không đánh PASS như thể đã thử.

### 38.1. Scope, assets và DFD

- [ ] Có module, app version, platform, supported OS và scope review.
- [ ] Có journey quan trọng: login, report, media, offline sync, share, push, logout.
- [ ] Đã nhận diện dữ liệu/asset của user, tenant, hệ thống và vendor.
- [ ] Có classification PUBLIC/INTERNAL/CONFIDENTIAL/SECRET/SPECIAL khi phù hợp.
- [ ] Mô tả mục đích thu thập, lưu giữ, truyền, chia sẻ và xóa.
- [ ] Có data stores: local DB/files, KeyStore/Keychain, outbox, backend DB, object store.
- [ ] Có external entities: user, app khác, OS picker, push, identity provider, SDK.
- [ ] DFD có flow IDs và tên dữ liệu; không chỉ vẽ một hộp “mobile app”.
- [ ] Đã đánh dấu TB01–TB10 hoặc equivalents đúng quyền.
- [ ] Tách ranh giới **A/X với B/Y** cùng cài đặt.
- [ ] Tách client→API khỏi API→storage/resource ACL.
- [ ] Có đường ra vendor SDK, analytics và crash/report artifacts.
- [ ] Có luồng backups, notifications, signed URLs và share/file exports.
- [ ] Không nhầm HTTPS association với per-resource authorization.
- [ ] Có owner/date/review trigger cho mô hình.

### 38.2. Android entry points và IPC

- [ ] Merged AndroidManifest được review, kể cả SDK-injected components.
- [ ] android:exported khai báo đúng target/OS constraints.
- [ ] Internal Services/Receivers không vô tình exported.
- [ ] Exported components validate Intent action/data/extras.
- [ ] Không dùng caller string tự khai như bằng chứng xác thực.
- [ ] PendingIntent mutability và grants tuân policy.
- [ ] App Links domain association và intent-filter được kiểm.
- [ ] Deep link parser có allowlist host/scheme/path và error handling.
- [ ] Link mở report cần auth và backend resource ACL.
- [ ] ContentProvider/FileProvider không expose private root.
- [ ] Outward FileProvider URI có narrow permission/scope.
- [ ] Photo Picker/SAF URI được dùng theo grant lifetime.
- [ ] File import kiểm size/MIME/content và durable staging.
- [ ] Export/share files có user intent và owner check.
- [ ] Notification/deep link sau process death vẫn authorize đúng tài khoản.
- [ ] Manifest và URI-grant tests có evidence ở device phù hợp.

### 38.3. iOS entry points, links và privacy

- [ ] Universal Links có Associated Domains/AASA được kiểm.
- [ ] URL parser validate scheme/host/path/query theo contract.
- [ ] Verified Universal Link không tự cấp report access.
- [ ] Custom URL schemes/OAuth redirect được review collision risks.
- [ ] ASWebAuthenticationSession/native OAuth có PKCE/state/nonce khi phù hợp.
- [ ] WKWebView/script messages không expose privileged native functions.
- [ ] App extensions/share/pasteboard xử lý owner và user intent.
- [ ] Keychain accessibility và device lock được review.
- [ ] iOS file protection/backup/restore theo data sensitivity.
- [ ] Scene restoration dưới B/Y không render A/X.
- [ ] Sensitive UI trong app-switcher snapshot được xử lý theo policy.
- [ ] UNNotificationResponse sau logout được reauthorize.
- [ ] iOS background URLSession/session callbacks không dùng principal sai.
- [ ] Authorization checks có backend integration tests ngoài XCUITest.

### 38.4. Backend, authentication và session

- [ ] Token signature/issuer/audience/expiry/session policy được server kiểm.
- [ ] Tenant membership được server xác định, không tin request tenantId.
- [ ] R-104 READ/UPDATE/DELETE/EXPORT có per-resource policy.
- [ ] Attachment/object storage ACL và signed URLs có scope/expiry phù hợp.
- [ ] Search/list/bulk endpoints không lộ cross-tenant resources.
- [ ] Client authorization check chỉ là UX/defense-in-depth.
- [ ] OAuth redirect gắn đúng login transaction/state.
- [ ] Public mobile binary không chứa confidential backend secrets.
- [ ] Cơ chế revoke/logout/token rotation có policy rõ.
- [ ] Pending worker không dùng B token cho A operation.
- [ ] Callback đến muộn hoặc push replay bị owner fencing.
- [ ] AuthZ được kiểm tại thời điểm thực hiện side effect, không chỉ khi mở UI.
- [ ] Không trả sensitive data trong unauthorized errors.
- [ ] Audit actor/action/resource/result có retention và không chứa secrets.

### 38.5. Offline, background và tính toàn vẹn

- [ ] R-104 local commit diễn ra trước UI báo Saved.
- [ ] Ảnh import hoàn tất trước khi UI báo đầy đủ attachment.
- [ ] File/DB/outbox có account/tenant owner và recovery policy.
- [ ] P-104 được lưu durable trước HTTP send.
- [ ] P-104 không đổi qua retry/restart, attemptId khác operationId.
- [ ] Backend idempotency policy theo principal/tenant/command đã kiểm.
- [ ] Lost ACK được phân loại REMOTE_UNKNOWN, không tự coi rollback.
- [ ] UI chỉ hiện SERVER_CONFIRMED sau backend canonical evidence.
- [ ] WorkManager/BGTaskScheduler/URLSession events không tự cấp quyền.
- [ ] Worker nhận job sau đổi account xử lý WAITING_AUTH/deny đúng.
- [ ] Offline/protected storage unavailable không khiến lộ plaintext.
- [ ] Data deletion và recovery không làm mất draft trái user intent.

### 38.6. SDK, supply chain, telemetry và quyền riêng tư

- [ ] SDK/vendor có data map, purpose, network destinations và retention.
- [ ] Chỉ gửi event data tối thiểu; không gửi raw report/token/GPS ngoài yêu cầu.
- [ ] Android WebView native bridge bị giới hạn, origin/message checks hợp lệ.
- [ ] iOS WKWebView message handler không tin JavaScript payload.
- [ ] Push payload không chứa credentials và confidential report body.
- [ ] Lock-screen preview không làm lộ dữ liệu trái policy.
- [ ] OS camera/location/BLE permissions được kiểm tại thời điểm sử dụng.
- [ ] Consent/privacy requirement không bị suy ra từ permission Allow đơn thuần.
- [ ] EXIF/GPS có retain/strip policy và test tương ứng.
- [ ] Telemetry/debug logs/crash dumps được redaction.
- [ ] Synthetic secret markers không xuất hiện trong released artifacts.
- [ ] CI signing secrets và production credentials có least privilege.
- [ ] Dependency/version/provenance/manifest/entitlement changes được review.
- [ ] Release binary không có debug/test backdoors.
- [ ] Play Integrity/App Attest là defense-in-depth, không thay AuthZ.
- [ ] Attestation unsupported/failure có policy và monitoring được phê duyệt.
- [ ] Backups, app-switcher snapshots, share clipboard/file exports đã vào data inventory.

### 38.7. Risk register, testing và release decision

- [ ] Mọi critical threat có actor/preconditions/data/entry/boundary.
- [ ] Phân biệt hypothesis với verified vulnerability.
- [ ] Impact/likelihood/confidence có rationale.
- [ ] Risk owner và control implementer được ghi rõ.
- [ ] Mỗi mitigation có location of enforcement.
- [ ] Mỗi critical control có test ID và expected evidence.
- [ ] Có Android/iOS/Backend tests với synthetic fixtures.
- [ ] B/Y không thể đọc R-104 hoặc attachments, kể cả qua link và search.
- [ ] DDF/flow mới khiến threat model được cập nhật.
- [ ] Không một security failure được che bằng rerun PASS.
- [ ] Inconclusive/unsupported case không được tính như PASS.
- [ ] Cross-account leak, token exposure, unauthorized delete → BLOCK.
- [ ] Duplicate side effects và false-synced business state → BLOCK.
- [ ] SDK privacy/data-retention uncertainty có owner, due date và decision.
- [ ] Residual risk được accept bởi người có thẩm quyền, có expiry/review.
- [ ] Release gate có rollback và incident response contact.
- [ ] Không viết “MASVS verified” nếu chưa thực hiện tương ứng MASTG controls/test.
- [ ] Chưa chạy app/tests ở bước soạn bài thì không nói đã kiểm chứng runtime.
- [ ] QA học thuật STEP 6 được thực hiện ở bước riêng do Prime điều phối.

## 39. Tài liệu tham khảo và nguồn thực hành

Các tài liệu dưới đây giúp đối chiếu khái niệm, API và cách kiểm thử. **Threat model của FieldReports chỉ là mô hình minh họa**, không thay việc review kiến trúc/code/SDK thực tế. Tiêu chuẩn và OS APIs là những tài liệu có thể được cập nhật; khi triển khai cần kiểm version mới nhất và các yêu cầu bảo mật/quyền riêng tư của tổ chức. **Không có bước biên dịch, chạy pentest hay đánh giá tuân thủ thực tế trong quá trình soạn bài.**

### 39.1. Threat modeling, OWASP và thiết kế ranh giới

1. [OWASP — Mobile Application Security Verification Standard (MASVS)](https://mas.owasp.org/MASVS/).
2. [OWASP — Using the MASVS](https://mas.owasp.org/MASVS/03-Using_the_MASVS/).
3. [OWASP — Mobile Application Security Testing Guide (MASTG)](https://mas.owasp.org/MASTG/).
4. [OWASP — Mobile Application Security Weakness Enumeration (MASWE)](https://mas.owasp.org/MASWE/).
5. [OWASP API Security — API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).
6. [OWASP API Security Project](https://owasp.org/www-project-api-security/).
7. [Microsoft — Architecture diagrams and DFDs for threat modeling](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams).
8. [LINDDUN — Privacy Threat Modeling](https://linddun.org/).
9. [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/).
10. [NIST — Privacy Framework](https://www.nist.gov/privacy-framework).

### 39.2. Android permissions, exported components, routing và file sharing

11. [Android Developers — Security checklist](https://developer.android.com/privacy-and-security/security-tips).
12. [Android Developers — Android 12 safer component exporting](https://developer.android.com/about/versions/12/behavior-changes-12).
13. [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters).
14. [Android Developers — Add intent filters for App Links](https://developer.android.com/training/app-links/add-applinks).
15. [Android Developers — Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks).
16. [Android API — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent).
17. [Android Developers — Content Provider basics](https://developer.android.com/guide/topics/providers/content-provider-basics).
18. [AndroidX — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider).
19. [Android Developers — Setting up file sharing](https://developer.android.com/training/secure-file-sharing/setup-sharing).
20. [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
21. [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files).
22. [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore).
23. [Android Developers — Back up user data](https://developer.android.com/guide/topics/data/autobackup).
24. [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config).
25. [Android Developers — WebView native bridge risks](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges).
26. [Android Developers — Secure communication and app security](https://developer.android.com/privacy-and-security/security-tips).
27. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
28. [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
29. [Android Developers — Notifications](https://developer.android.com/develop/ui/views/notifications).
30. [Android Developers — Credential Manager](https://developer.android.com/identity/sign-in/credential-manager).
31. [Android Developers — Play Integrity verdicts](https://developer.android.com/google/play/integrity/verdicts).
32. [Android Developers — App signing](https://developer.android.com/studio/publish/app-signing).

### 39.3. Apple associated domains, secure storage và app integrity

33. [Apple — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains).
34. [Apple — Supporting Universal Links in your app](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
35. [Apple — Associated Domains Entitlement](https://developer.apple.com/documentation/BundleResources/Entitlements/com.apple.developer.associated-domains).
36. [Apple — TN3155: Debugging universal links](https://developer.apple.com/documentation/Technotes/tn3155-debugging-universal-links).
37. [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
38. [Apple — App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity).
39. [Apple — ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession).
40. [Apple — File Protection](https://developer.apple.com/documentation/foundation/fileprotectiontype).
41. [Apple — PHPickerViewController](https://developer.apple.com/documentation/photokit/phpickerviewcontroller).
42. [Apple — WKScriptMessageHandler](https://developer.apple.com/documentation/webkit/wkscriptmessagehandler).
43. [Apple — User Notifications](https://developer.apple.com/documentation/usernotifications).
44. [Apple — Preparing your UI to run in the background](https://developer.apple.com/documentation/uikit/preparing-your-ui-to-run-in-the-background).
45. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
46. [Apple — Background URLSession configuration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
47. [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
48. [Apple — Establishing your app's integrity](https://developer.apple.com/documentation/DeviceCheck/establishing-your-app-s-integrity).
49. [Apple — Validating apps that connect to your server](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server).
50. [Apple — DeviceCheck](https://developer.apple.com/documentation/DeviceCheck).
51. [Apple — Privacy and Data Use](https://developer.apple.com/app-store/user-privacy-and-data-use/).
52. [Apple — Unified logging](https://developer.apple.com/documentation/os/logging).

### 39.4. OAuth, HTTP, quyền đối tượng và dữ liệu bền

53. [IETF RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252).
54. [IETF RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636).
55. [IETF RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749).
56. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
57. [IETF RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519).
58. [MITRE CWE-639 — Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html).
59. [MITRE CWE-862 — Missing Authorization](https://cwe.mitre.org/data/definitions/862.html).
60. [SQLite — Atomic Commit in SQLite](https://www.sqlite.org/atomiccommit.html).

## 40. Mười hai bất biến của threat modeling và kết luận

**I01 — Bắt đầu từ dữ liệu.** Bảo vệ R-104, ảnh, credentials, outbox, permission và privacy requirements theo vòng đời; không chỉ liệt kê màn hình/API.

**I02 — Mỗi entry point là nơi dữ liệu có thể không tin cậy đi vào.** Deep link, Intent, Universal Link, push, ContentProvider, camera, OAuth callback, SDK và OS background events đều cần mô hình.

**I03 — Ranh giới theo quyền, không theo thiết bị.** App và server, app và OS/media provider, A/X và B/Y, app và SDK, build/CI và distribution là các miền tin cậy khác nhau.

**I04 — Domain association không là AuthZ.** Android App Links và iOS Universal Links giúp định tuyến từ website tới app; chỉ backend/authorization policy xác định ai được đọc R-104.

**I05 — Client không quyết định quyền backend.** Verified token xác định principal; resource-level authorization kiểm hành động, tenant và ACL tại server, kể cả file/search/bulk endpoints.

**I06 — Local sandbox/mã hóa không sửa lỗi nhầm account.** Cache, thumbnails, UI routes, attachment URIs và outbox phải owner-scoped; không render A data khi B login.

**I07 — Background execution không mang theo session cũ mặc nhiên.** Worker đọc P-104 owner từ durable state, không dùng token B để gửi operation A; process death không làm mất account fencing.

**I08 — Retry cần canonical truth.** Server có thể commit trước khi ACK mất; P-104 ổn định, idempotency và reconciliation, không báo SYNCED giả hoặc tạo business effect trùng.

**I09 — Permission Allow không là consent mọi mục đích.** Photos, precise GPS, Bluetooth, notification và analytics/vendor đều cần data minimization, disclosure và user policy phù hợp.

**I10 — Defense in depth không thay control chính.** TLS, KeyStore/Keychain, attestation, obfuscation và SDK hardening bổ sung giá trị nhưng không thay AuthZ, owner fencing, data integrity và privacy review.

**I11 — Threat cần test có bằng chứng.** STRIDE, privacy questions, risk scores, attack trees và checklist dẫn tới test oracle, owner, evidence và residual risk; giả thuyết chưa là lỗ hổng đã chứng minh.

**I12 — Threat model phải sống cùng sản phẩm.** Mỗi SDK, API, permission, account policy, share/deep link, background worker hoặc nguồn dữ liệu mới có thể tạo flow/boundary mới và phải được xem xét trước release.

**Kết luận:** Mô hình hóa đe dọa ứng dụng di động không bắt đầu bằng việc “dò lỗi ngay” mà bằng **hỏi dữ liệu nào đáng bảo vệ, ai điều khiển từng điểm vào và tại ranh giới nào niềm tin phải được xác lập lại**. Một sơ đồ DFD có chủ sở hữu, threat register kiểm chứng được và kịch bản test cụ thể giúp Android/iOS, backend, QA và security làm việc trên cùng bản đồ.

Với FieldReports, bản thiết kế chỉ được xem là đủ an toàn cho phạm vi đã xác định khi B/Y không đọc được R-104 qua bất kỳ route nào, worker P-104 không dùng sai danh tính hoặc tạo bản sao khi retry, ảnh/tokens không bị lộ qua share/push/SDK/logs, và mọi critical threat có control cùng bằng chứng kiểm thử. **Giảm rủi ro không đồng nghĩa đạt an toàn tuyệt đối**; phần residual risk cần minh bạch, có owner và được review mỗi khi các luồng dữ liệu hoặc trust boundaries thay đổi.
