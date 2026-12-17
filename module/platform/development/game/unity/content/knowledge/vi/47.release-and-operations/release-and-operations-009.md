# Chuẩn bị hotfix, phương án khôi phục và hỗ trợ người chơi

## Mục tiêu học tập

Một bản game Unity mới có thể vượt qua QA nhưng gây lỗi trên thiết bị hoặc hồ sơ thật sau khi phát hành: màn hình đen khi tải scene, crash ở một loại GPU, mất tiến trình save sau migration, hoặc sự kiện mùa giải vô tình phát thưởng gấp đôi. **Hotfix** là thay đổi có phạm vi hẹp nhằm khắc phục vấn đề cấp bách; **khôi phục** là kế hoạch giảm tác hại và đưa hệ thống về trạng thái an toàn; **hỗ trợ người chơi** là phần không thể tách rời, vì người bị ảnh hưởng cần biết đang xảy ra gì và cách bảo toàn dữ liệu.

Bài thuộc chương **Phát hành và vận hành** trong module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **quy trình ứng phó sau khi phát hành**, không chỉ sửa một bug trong Editor.

Sau bài học, bạn có thể:

1. Phân biệt **incident, hotfix, mitigation, rollback, roll-forward, data recovery** và **compensation**.
2. Phân loại mức độ theo **ảnh hưởng người chơi, mất dữ liệu, tính khả dụng và bảo mật**, không chỉ theo số lượng crash.
3. Thiết lập **incident owner, timeline, release freeze và bằng chứng** để nhóm không triển khai sửa lỗi mù.
4. Chọn biện pháp nhanh nhất có **rủi ro chấp nhận được**: dừng rollout, tắt tính năng, chặn thao tác ghi có hại, đổi cấu hình server hay phát hành bản sửa.
5. Hiểu **giới hạn rollback Android/iOS**, WebGL/CDN, Remote Config và cách giữ tính tương thích save.
6. Bảo vệ tiến trình người chơi bằng **backup, schema version, migration, reconciliation và write locks** khi có cloud.
7. Lập **release gate** cho hotfix, kiểm cả lỗi gốc và các luồng không liên quan.
8. Thiết kế thông điệp in-game/support và cách thu logs **theo consent, tối thiểu dữ liệu**.
9. Dùng mã C# minh họa **kill switch cho chức năng không nhạy cảm, kiểm invariant của save và tạo phiếu chẩn đoán**.
10. Tự ra quyết định **GO / PAUSE / BLOCK** từ dữ kiện mô phỏng, rồi lập phương án xác minh trên Player thực.

> **Nguyên tắc:** mục tiêu đầu tiên của incident response là **ngăn tác hại tiếp diễn**, không phải “đẩy bản sửa nhanh bằng mọi giá”. Không coi việc dừng rollout là tự động hạ phiên bản hoặc tự động lấy lại dữ liệu đã mất.

---

## 1. Từ “bug” đến “incident”: gọi đúng tên hành động

| Khái niệm | Ví dụ trong game Unity | Điểm cần phân biệt |
| --- | --- | --- |
| **Bug** | Camera shake làm UI rung quá mạnh trên một model. | Có thể sửa trong đợt phát hành kế tiếp nếu ảnh hưởng nhỏ. |
| **Incident** | Bản 62 làm 2 người chơi xác nhận bị mất tiến trình. | Cần ứng phó, owner, bằng chứng và theo dõi tác động đang diễn ra. |
| **Hotfix** | Bản 63 chỉ sửa migration và lỗi camera. | Vẫn phải build, ký, test, review theo kênh tương ứng. |
| **Mitigation** | Tắt sự kiện gây lỗi bằng flag đã tồn tại hoặc khóa thao tác nguy hiểm phía server. | Giảm tác hại **trước khi** bản binary mới được cài. |
| **Halt / pause rollout** | Ngừng phân phối thêm bản có lỗi. | Không có nghĩa máy đã cài được downgrade. |
| **Rollback** | Chuyển cấu hình dịch vụ về snapshot cũ; khôi phục asset WebGL cũ nếu còn tương thích. | Phải biết **đang rollback thành phần nào**: server, content, config hay client. |
| **Roll-forward** | Phát hành versionCode/build number **mới** chứa bản sửa. | Thường là cách thực tế để sửa binary mobile đã cài. |
| **Data recovery** | Khôi phục 20 pha lê từ bản sao/giao dịch đã xác minh. | Không tạo thưởng trùng hoặc ghi đè thay đổi hợp lệ. |
| **Compensation** | Tặng quà xin lỗi sau khi backend đối chiếu. | Là quyết định kinh tế/support riêng, **không thay khôi phục dữ liệu thật**. |

Một lỗi cosmetic không được sửa bằng thao tác reset save; ngược lại, một lỗi mất dữ liệu không thể “giải quyết” chỉ bằng thông báo trấn an.

### 1.1. Phân loại severity có thể dùng để điều phối

| Mức minh họa | Dấu hiệu | Hướng ứng phó |
| --- | --- | --- |
| **SEV-1 — Critical** | Đang xóa/mất save, thu tiền/trả thưởng sai, lộ dữ liệu, không thể vào game trên phần lớn thiết bị. | Incident ngay; stop rollout, đóng nguồn gây hại an toàn, phối hợp backend/security/support. |
| **SEV-2 — High** | Crash đáng kể trên phân khúc máy, không vào được scene quan trọng, regression input/accessibility nghiêm trọng. | Dừng mở rộng, cách ly affected cohort, hotfix và test gấp. |
| **SEV-3 — Moderate** | Feature phụ lỗi, workaround rõ, không mất tiến trình. | Đánh giá feature flag/cập nhật có kế hoạch, giám sát. |
| **SEV-4 — Low** | Sai label, animation phụ hơi lệch. | Chuyển backlog hoặc bản bảo trì thường lệ. |

Bảng chỉ là **quy ước đội ngũ**, không phải mức độ do Unity/Apple/Google định nghĩa. **Một trường hợp mất tiền hoặc dữ liệu cá nhân** có thể nghiêm trọng dù số người bị ảnh hưởng ít; không xếp nhẹ vì tổng crash rate thấp.

## 2. Vòng ứng phó tổng thể

~~~mermaid
flowchart TD
    A["Signal: crash, support ticket, telemetry"] --> B["Triage: xác thực build/cohort/ảnh hưởng"]
    B --> C{"Có nguy cơ gây hại tiếp?"}
    C -- "Có" --> D["Pause rollout / server-safe mitigation"]
    C -- "Chưa rõ" --> E["Khoanh vùng và quan sát có hạn"]
    D --> F["Freeze evidence & bảo toàn dữ liệu"]
    E --> F
    F --> G["Reproduce bằng bản phát hành thực"]
    G --> H["Chọn hotfix / rollback / server change"]
    H --> I["Build + tests + save compatibility"]
    I --> J{"Release gate PASS?"}
    J -- "Không" --> K["BLOCK: sửa & thử lại"]
    J -- "Có" --> L["Internal → canary → staged expansion"]
    L --> M["Monitor theo build/cohort/device"]
    M --> N{"Tái phát hoặc regression?"}
    N -- "Có" --> D
    N -- "Không" --> O["Close incident + support + postmortem"]
~~~

**Đường tắt nguy hiểm:** phát hành hotfix ngay sau khi QA thấy một lần crash mà chưa lưu artifact bị lỗi, chưa tái hiện được save migration và không có đường dừng rollout. Khi bản mới cũng lỗi, nhóm mất căn cứ để so sánh.

### Tách hai dòng công việc

- **Kỹ thuật:** xác nhận ảnh hưởng, giảm tác hại, sửa code/config, kiểm regression, triển khai, giám sát.
- **Người chơi:** thông báo vấn đề, hướng dẫn giữ dữ liệu, nhận yêu cầu hỗ trợ, xác minh giao dịch, phản hồi và cập nhật trạng thái.

Hai dòng phải chia sẻ **incident ID và thời điểm cập nhật**, nhưng support không cần truy cập signing key, backend admin token hay bản dump save thô.

## 3. Phát hiện sự cố bằng tín hiệu, không bằng cảm giác

### 3.1. Số liệu nên phân đoạn

| Tín hiệu | Phân đoạn cần có | Mục tiêu |
| --- | --- | --- |
| Crash-free users/sessions | App version, OS, GPU, device model/cohort, kênh phân phối. | Phát hiện lỗi chỉ xuất hiện trên Android B hoặc driver cụ thể. |
| ANR/hang | Android version, scene/asset loading, threading. | Phân biệt crash với đứng hình. |
| P95/P99 frame time | Scene, session age, graphics API, quality, build type. | Tìm regression phút 20 không thấy ở phút đầu. |
| Peak memory, OOM | OS/device, scene transition, content packs. | Phát hiện rò rỉ/asset không release. |
| Save migration errors | old/new schema, build, error code và số lần fail. | Ưu tiên bảo toàn save trước khi tính thưởng. |
| Data invariants | Unlocked levels, inventory counts, currency ledger. | Tìm số liệu bất hợp lý, không chỉ exception. |
| UGS/Backend failures | Auth/Cloud Save/Leaderboards/Remote Config status. | Phân biệt offline, service outage với lỗi Unity client. |
| Support contacts | Incident ID, loại lỗi, phiên bản, OS, độ nghiêm trọng. | Tìm ca ảnh hưởng chưa phát hiện qua telemetry. |

**Không mặc định có mọi tín hiệu.** Một game offline, không consent analytics hoặc không có crash SDK sẽ có khoảng trống. Ghi **UNKNOWN / NOT INSTRUMENTED** rõ thay vì tính tỷ lệ từ dữ liệu không tồn tại.

### 3.2. Mẫu số phải đúng

Giả sử nhóm đo **crash sessions**:

\[
CrashSessionRate=\frac{\text{Sessions có ít nhất một crash}}
{\text{Tổng số sessions trong cùng cohort}}\times100\%.
\]

Đừng so **30 crash events / 3.000 sessions** với **4 crash users / 4.000 users** rồi kết luận gấp 10 lần: đó là **hai mẫu số khác nhau**. Với canary nhỏ, tỷ lệ có thể biến động; phải xem số mẫu và hậu quả thực tế, không áp threshold một cách vô suy nghĩ.

### 3.3. Dữ kiện cần lưu trước khi sửa

- Incident ID, **thời điểm UTC + timezone trình bày**, người nhận xử lý, mức độ và trạng thái.
- SHA-256 của artifact xấu, Unity version, Build Profile, Gradle/Xcode variant, package/plugin versions.
- Mã build trong UI/telemetry, channel, release cohort, backend environment/config revision.
- Stack trace/crash symbol mapping phù hợp IL2CPP và native crash.
- Scene/route/tài nguyên, bước trước khi gặp lỗi, điều kiện network, OS, bộ nhớ/thermal **nếu có số đo**.
- Ảnh/video hoặc bản sao save **đã xin phép và được bảo vệ**, không thu nguyên user data nếu chỉ cần thông số.
- Các lần pause/rollback/config change: **ai làm, khi nào, phạm vi nào**.

Không sử dụng file log của **bản khác** hoặc build debug làm bằng chứng kết luận lỗi của AAB production nếu chưa chứng minh có cùng code/path.

## 4. Tổ chức incident và quyền ra quyết định

Một đội nhỏ cũng cần xác định ai được làm gì:

| Vai trò | Trách nhiệm chính | Không nên làm |
| --- | --- | --- |
| **Incident commander** | Quyết định mức sự cố, thứ tự giảm tác hại, lịch cập nhật, go/no-go. | Tự sửa code mà bỏ qua người giữ hệ thống. |
| **Gameplay/Unity owner** | Repro, stack trace, patch, test scene/save, build candidate. | Tự upload production nếu không có quyền/approval. |
| **Backend/LiveOps owner** | Config/feature flags, save/transactions, API/version compatibility. | Cấp thưởng hàng loạt dựa trên suy đoán client. |
| **Release engineer** | Artifact hashes, signing, store track, rollout controls và rollback runbook. | Chia sẻ keys/password qua chat/ticket. |
| **QA owner** | Tách clean install/upgrade, lỗi gốc/regression, bằng chứng thiết bị. | Gắn PASS dựa vào Editor Simulator. |
| **Support/community** | Triage ticket, thông báo theo mẫu đã duyệt, theo dõi trường hợp mất dữ liệu. | Hứa bồi thường/khôi phục chưa được backend xác minh. |
| **Security/privacy nếu cần** | Đánh giá sự cố dữ liệu nhạy cảm, access/revoke/audit và obligations. | Đưa PII vào kênh incident công khai. |

**Một điểm liên lạc** cho release status. Trong sự cố lớn, channel chính nên có **một timeline** thay vì vài cuộc chat đưa ra phiên bản hoặc ETA mâu thuẫn.

## 5. Chọn phương án giảm tác hại theo loại lỗi

| Lỗi | Can thiệp nhanh có thể áp | Khi nào cần hotfix binary? | Cảnh báo |
| --- | --- | --- | --- |
| VFX làm tụt FPS | Tắt VFX qua config đã tồn tại, hạ setting trên affected cohort. | Nếu code không có flag hoặc bị crash trước khi fetch. | Offline/cached có thể chưa nhận config. |
| Event tạo quá nhiều quái | Disable **phát sinh wave mới** ở server/config và đóng event entry. | Nếu spawner lỗi nền vẫn chạy dù flag false. | Flag client không đủ bảo vệ economy. |
| UI button không bấm được | Tắt trang optional, thay entry flow nếu app đã hỗ trợ. | Sửa anchors/InputSystem, build lại. | Không ép client tải scene bị lỗi. |
| Save migration xóa pha lê | **Dừng các đường ghi gây hại**, bảo toàn bản sao, server-side block nếu có. | Sửa migration/loader, thêm recovery path. | Không “rollback save schema” mù. |
| Store API/signing/ABI lỗi | Dừng rollout, đóng kênh phân phối thêm. | Build mới đúng signer/toolchain/version. | Ký không tương thích không sửa bằng xóa app. |
| Backend outage | Graceful offline/read-only, queue nếu nghiệp vụ an toàn. | Nếu client không có fallback hoặc retry gây spam. | Mất ACK có thể nghĩa **đã commit**. |
| WebGL cache phục vụ bundle lỗi | Đổi CDN routing/manifest/versioned URLs và purge có kiểm soát. | Nếu binary wasm đã gây crash không có bản tương thích. | HTML/loader và cache có thể lệch phiên bản. |
| Leak credential | Revoke/rotate trên server, khóa tác vụ nhạy cảm, bảo toàn audit. | Nếu app chứa secret cần bản mới để loại/đổi hành vi. | Không chỉ xóa token khỏi Git rồi coi đã xử lý. |

**Ngăn tác hại trước, tối ưu trải nghiệm sau**. Nếu phát hiện logic có thể ghi hỏng save, tạm chuyển **read-only** theo policy có thể an toàn hơn tiếp tục chơi và overwrite. Nhưng read-only cũng có hệ quả: người chơi cần biết **tiến trình mới có được lưu không**, và feature chủ động báo rõ trạng thái để tránh mất dữ liệu mới.

## 6. Các tầng rollback: không phải tất cả đều “quay lại bản cũ”

~~~text
         Nội dung / cấu hình / backend / client binary
                      ↓
         Mỗi tầng có chủ sở hữu & cách trở về khác
                      ↓
     Không tự động đảo ngược save schema, giao dịch hay
      các session/client đã chạy phiên bản bị lỗi
~~~

| Tầng | Phương án giảm tác hại | Khả năng quay lại |
| --- | --- | --- |
| **Remote Config / Game Overrides** | Tắt cờ thử nghiệm, trả threshold an toàn. | Chỉ khi client fetch và apply được; có cache/offline. |
| **Backend service** | Rollback deployment, chuyển feature off, chặn write endpoint. | Cần API/database tương thích với client đang chạy. |
| **Addressables/content CDN** | Phục vụ manifest/bundle đã được kiểm, điều khiển cache. | Asset version cũ phải tương thích code/schema mới. |
| **WebGL** | Phục vụ bộ `.wasm/.js/.data`/HTML nhất quán, purge/revalidation. | Browser/service worker có thể cache file cũ; không ghép nửa version. |
| **Android/iOS app binary** | Halt/pause mở rộng; build hotfix version mới. | Không ép downgrade mọi máy đã nhận bản lỗi bằng một nút. |
| **Save / cloud data** | Backup/restore/reconcile bản ghi có chứng cứ. | **Không** tự xóa thay đổi hợp lệ hoặc giao dịch đã xảy ra. |

### 6.1. Vì sao Remote Config không phải nút “cứu mọi thiết bị”?

- Client có thể **offline** hoặc dùng config cached.
- Cờ phải **có trong binary đã phát hành** và code thật phải kiểm.
- Một sự kiện đã spawned/transaction đã commit không tự bị hoàn tác khi chuyển flag false.
- Nếu fetch thành công nhưng game chỉ apply ở **checkpoint**, thời điểm hiệu lực có thể chậm.
- Tính năng có giá trị kinh tế phải được **server** đóng quyền, không tin cờ client.

**Có đường fall back local an toàn**, log config origin/revision và kiểm phiên bản client nào đã quan sát mitigation. Unity Remote Config mô tả việc fetch bất đồng bộ và dùng giá trị cache khi offline; không cam kết thay đổi tức thì trên mọi client.

Tài liệu: [Unity Remote Config](https://docs.unity.com/en-us/remote-config), [Game Overrides and updates](https://docs.unity.com/en-us/remote-config/game-overrides-and-settings).

## 7. Giới hạn dừng rollout trên Google Play và App Store

### 7.1. Google Play: staged rollout, halt và điều gì **không** xảy ra

Theo Google Play Console Help tại thời điểm soạn bài (15/12/2026):

- **Staged rollout** cho bản **cập nhật** trên các track phù hợp, không phải lần phát hành đầu tiên. Có thể giảm tác động bằng rollout nhỏ và tăng từng bước.
- Chọn **Halt rollout** để ngừng phát hành bản lỗi tới thêm người dùng. **Những người đã nhận bản đó vẫn giữ phiên bản đang cài**.
- Với **fully rolled-out release (100%)**, Play hiện cũng có cơ chế **halt** trên các track hỗ trợ, **ngoại trừ internal testing**. Nếu có **bản trước đó đã phát hành đầy đủ** và đủ điều kiện, bản trước có thể được phục vụ cho người chưa dùng bản bị halt.
- Không thể halt **bản phát hành đầu tiên của một track** nếu không có bản trước để quay về; bản trước vi phạm policy cũng không được dùng thay thế.
- **Halt một bản 100% không tự downgrade người chơi đã cài nó**. Những người ấy vẫn cần mitigation trong app/backend hoặc **một bản hotfix có versionCode mới**.
- Nếu mục tiêu là sửa bundle bị lỗi, Google Play khuyến nghị tạo **new release với fixed bundle** và rollout theo kênh phù hợp.

**Điểm rất dễ nhầm:** việc Google Play phục vụ phiên bản trước cho một số người dùng **không đồng nghĩa** Play hạ versionCode của máy đã cài bản mới; Android thường không cho upgrade bằng versionCode thấp hơn theo đường cài bình thường.

Nguồn: [Staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149), [Halt fully rolled-out releases](https://support.google.com/googleplay/android-developer/answer/16285429).

### 7.2. Apple: phased release và bản đã tải

Theo App Store Connect Help:

- **Phased release** cho **bản cập nhật**, phân phối theo các ngày cho nhóm người bật automatic updates.
- Apple mô tả lịch mặc định **7 ngày**: **1%, 2%, 5%, 10%, 20%, 50%, 100%** cho các ngày 1–7.
- Có thể **pause phased release** với tổng thời gian pause tối đa **30 ngày** theo hướng dẫn hiện hành.
- Người dùng vẫn có thể **tự tải bản cập nhật thủ công** dù phased release đang giới hạn tự động.
- Pause **không hạ version** trên máy đã cập nhật. Đối với hotfix binary, cần bản mới được App Review chấp nhận và người chơi cài bản đó.
- Apple có đường **request expedited App Review** cho trường hợp khẩn cấp như sửa lỗi nghiêm trọng, nhưng đó là **yêu cầu được xét duyệt**, **không phải lời hứa duyệt ngay**.

Khi có vấn đề pháp lý/usability và bản đã phát hành, các tùy chọn về availability/last-compatible version khác với pause phased release; phải đọc chính sách chính thức trước khi chọn, tránh làm app biến mất không cần thiết.

Nguồn: [Apple phased release](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases), [Expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-expedited-review), [Version availability](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/make-a-version-unavailable-for-download).

### 7.3. PC, WebGL và các cửa hàng khác

- **Steam/PC launcher:** có thể có branches/channels/depots, nhưng rollback phụ thuộc quyền/SDK và sự tương thích save; không hứa launcher sẽ hạ bản mọi máy ngay.
- **macOS direct:** có thể thay bản tải trên website nhưng còn cache/installer và signing/notarization đúng. Không dùng release unsigned để hotfix nhanh.
- **WebGL/CDN:** thay origin build/versioned asset và headers, kiểm ít nhất hai browser + cache mới và reload. Không trộn asset manifest v62 với wasm v61.
- **Console:** mỗi hãng có quy trình hotfix/certification riêng; dùng cổng developer của vendor, không suy từ Play/iOS.

**Không có một lệnh Unity universal `RollbackAllPlayers()`.**

## 8. Thiết kế hotfix binary có phạm vi nhỏ

### 8.1. Branch và artifact

Một cách đặt nhánh/mốc:

~~~text
main
├── release/2.6.2             ← commit/tag đang có trên store
│   └── hotfix/save-guard     ← chọn chính xác bản lỗi cần sửa
└── develop                   ← nhiều tính năng chưa sẵn sàng
~~~

1. **Freeze** commit và hash artifact của bản đang lỗi.
2. Tạo hotfix từ **release/tag tương ứng**, không tự merge toàn bộ `develop` có tính năng chưa QA.
3. Sửa **nguyên nhân gốc** có test tái hiện trước và test hết lỗi sau.
4. Ghi rõ file/script/scene/prefab/package nào bị sửa; thay đổi dependency/Unity patch phải được review.
5. Không đổi save schema hay API contract trừ khi thực sự cần; nếu cần, phải kiểm bản cũ và bản mới cùng tồn tại.
6. Build **Release-like candidate** theo từng target; ký đúng channel/identity, tăng build number/versionCode theo nền tảng.
7. Lưu SHA-256 artifact, Build Profile, scripting backend, IL2CPP/ABI và build log.
8. Chạy kiểm regression tối thiểu cả **fresh install lẫn upgrade** từ bản phổ biến ngay trước đó.
9. Đưa lên internal/TestFlight/limited cohort, **không phát toàn bộ ngay sau một lần smoke test**.

Hotfix có thể là một commit, nhưng **release evidence không được cắt bớt chỉ vì commit ít**. Những thay đổi Unity/package nhỏ vẫn có thể làm thay đổi Android Manifest, iOS entitlements, AssetBundles hoặc serialization.

### 8.2. Cổng kiểm nên giữ bất biến

| Cổng | Một hotfix vẫn phải chứng minh |
| --- | --- |
| **Identity/signing** | Đúng package/bundle ID, signing cert/Team và upgrade path. |
| **Data** | Không mất tiến trình trên profile có thật; hỗ trợ schema cũ khi cần. |
| **Gameplay** | Sửa lỗi gốc và không vô tình đổi rewards/input/physics. |
| **Performance** | Không vượt frame/memory budget ở affected cohort. |
| **Services** | Client cũ/mới dùng backend API an toàn, có fallback. |
| **Privacy/security** | Không lộ secret/log user data, không thêm quyền runtime vô cớ. |
| **Store/review** | Metadata/SDK/policy của ngày submit vẫn đúng. |
| **Support** | Bản release note rõ tình trạng, hướng xử lý người chơi có lỗi cũ. |

## 9. C# ví dụ 1: cờ giảm tác hại có kiểu và checkpoint

Trong một game Unity Arena PvE, bản build đã có một VFX phụ và một **bonus wave offline**. Để giảm ảnh hưởng khi lỗi performance, có thể tắt các chức năng **đã tồn tại trong binary** mà không sửa toàn gameplay. Mã mẫu **không tự fetch cloud**; lớp UGS/HTTP riêng phải **validate nguồn và dữ liệu** trước khi gọi `TryStage`.

Tạo `HotfixSwitchboard.cs`:

~~~csharp
using System;
using UnityEngine;

[Serializable]
public readonly struct HotfixSettings
{
    public readonly int SchemaVersion;
    public readonly int Revision;
    public readonly bool AllowCosmeticTrails;
    public readonly bool AllowOfflineBonusWave;

    public HotfixSettings(
        int schemaVersion,
        int revision,
        bool allowCosmeticTrails,
        bool allowOfflineBonusWave)
    {
        SchemaVersion = schemaVersion;
        Revision = revision;
        AllowCosmeticTrails = allowCosmeticTrails;
        AllowOfflineBonusWave = allowOfflineBonusWave;
    }

    // An toàn cho lần chạy đầu hoặc khi offline.
    public static HotfixSettings Defaults =>
        new HotfixSettings(
            schemaVersion: 1,
            revision: 0,
            allowCosmeticTrails: false,
            allowOfflineBonusWave: false);

    public bool IsValid()
    {
        return SchemaVersion == 1 &&
               Revision >= 0;
    }
}

public sealed class HotfixSwitchboard : MonoBehaviour
{
    public static HotfixSwitchboard Instance
    {
        get;
        private set;
    }

    public HotfixSettings Active { get; private set; } =
        HotfixSettings.Defaults;

    private HotfixSettings? pending;

    public event Action<HotfixSettings> Applied;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    // Chỉ lớp tích hợp config đáng tin và đã validate
    // mới được gọi; đây KHÔNG phải API network/RPC.
    public bool TryStage(HotfixSettings candidate)
    {
        if (!candidate.IsValid())
            return false;

        // Dùng revision để không lấy lại snapshot
        // cũ đã cache. Rollback phải xuất bản revision
        // MỚI chứa giá trị an toàn.
        if (candidate.Revision <= Active.Revision ||
            (pending.HasValue &&
             candidate.Revision <= pending.Value.Revision))
            return false;

        pending = candidate;
        return true;
    }

    // Gọi khi bắt đầu wave mới, không giữa một wave.
    public bool ApplyAtWaveBoundary()
    {
        if (!pending.HasValue)
            return false;

        Active = pending.Value;
        pending = null;

        Applied?.Invoke(Active);
        return true;
    }

    // Biện pháp LỌC TẠI CLIENT: chỉ ngăn tạo VFX mới,
    // không giải quyết quyền thưởng/tài sản online.
    public void DisableCosmeticTrailsLocally()
    {
        HotfixSettings current = Active;

        Active = new HotfixSettings(
            current.SchemaVersion,
            current.Revision,
            allowCosmeticTrails: false,
            current.AllowOfflineBonusWave);

        Applied?.Invoke(Active);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
~~~

### Đọc đúng giới hạn của mẫu

- `Active` dùng cho **những wave tiếp theo**, không để Enemy đã spawn giữa wave nhận pha trộn bản cũ/mới.
- `Defaults` tắt chức năng thử nghiệm khi không có cấu hình hợp lệ; game offline vẫn chơi được.
- `TryStage` không tự chứng minh config đến từ nguồn đáng tin. Nó chỉ kiểm **schema/revision**; phần tích hợp UGS phải quản lý environment, origin và quyền.
- **Rollback config** trong quy trình này cần **revision mới** với giá trị cũ, vì code từ chối revision thấp hơn. Đây là quy ước riêng của mẫu; không phải yêu cầu của Unity.
- `DisableCosmeticTrailsLocally` chỉ giảm VFX mới trên client đang chạy, không tác động asset/particle đã tồn tại nếu hệ VFX không xử lý dọn dẹp.
- **Không dùng class này cấp tiền, item premium, score hay quyền đăng nhập.** Quy tắc có giá trị kinh tế phải khóa tại backend/server.
- Cài đặt client đã offline không nhận config ngay; không dùng cơ chế này như giải pháp khẩn cấp duy nhất khi có nguy cơ phá hủy save.

## 10. Bảo toàn tiến trình: điều không được phép làm trong hotfix

Một bug save nghiêm trọng có thể khiến người chơi mất vật phẩm, level hoặc tiền. Trước khi thử “sửa” hồ sơ:

1. **Khoanh vùng:** local save, Cloud Save, nền tảng iCloud/Play Saved Games, transaction ledger hay client cache?
2. **Dừng nguồn gây hại:** server chặn write mutation nguy hiểm nếu có; client không tự overwrite bản save chưa đọc được.
3. **Bảo toàn:** sao lưu save bản lỗi **và** bản trước khi lỗi nếu tồn tại, có version/hash/timestamp/backup chain.
4. **Đọc chứng cứ:** transaction/receipt/quest completion, bản sao, write lock, schema version, log migration.
5. **Phục hồi an toàn:** so sánh một profile cụ thể và quyết định restore/merge theo quy tắc đã review.
6. **Đối soát:** đảm bảo không làm mất cập nhật hợp lệ hoặc nhân đôi phần thưởng/giao dịch.
7. **Xác nhận với người chơi:** trường hợp nhạy cảm cần human review; không cấp “20 pha lê cho mọi người” từ một log không đầy đủ.
8. **Chạy lại regression:** đóng/mở app, cài đè, mất mạng, đa thiết bị và lỗi khi kill giữa ghi.

### 10.1. Một số anti-pattern phải tránh

| Anti-pattern | Rủi ro |
| --- | --- |
| `DeleteAll()` khi đọc save schema mới thất bại. | Xóa profile người chơi và cả cài đặt khác. |
| Ghi `PlayerPrefs.SetInt("crystals", 0)` trong constructor migration. | Overwrite trước khi đọc được giá trị cũ. |
| Nếu thiếu field mới thì tạo **cả profile mặc định**. | Mất unlocked levels, inventory, quest state. |
| Restore bản sao cũ toàn phần không hỏi giao dịch sau đó. | Mất phần thưởng/tiến trình hợp lệ vừa nhận. |
| Server cộng thêm toàn bộ reward mỗi lần retry request. | Trùng thưởng khi response bị mất. |
| Sử dụng `OnApplicationQuit()` làm nơi duy nhất ghi save. | Mobile có thể bị kill/pause mà callback không chạy đáng tin. |
| Gọi “rollback schema” bằng cách mở save v2 với loader v1. | Có thể bỏ field, ghi hỏng dữ liệu hoặc crash. |

### 10.2. Cloud Save: write locks và xung đột

UGS Cloud Save hỗ trợ **write locks** để tránh ghi đè khi dữ liệu đã được cập nhật bởi tác nhân khác. Đọc trả `writeLock`; khi save kèm lock, nếu lock đã lỗi thời, service trả conflict. Khi đó **re-read và merge theo luật** hoặc điều phối backend, **không tự bỏ writeLock/null để ép overwrite** vì “hotfix đang gấp”.

Quy trình tốt:

~~~text
Read cloud profile + writeLock
  → Validate account/schema/transactions
  → Migrate to candidate in memory
  → Check invariants; do not mutate old snapshot
  → Write with expected lock / version
  → Conflict? Re-read and reconcile, DO NOT blind overwrite
  → Read back + receipt / audit
~~~

Nguồn: [Unity Cloud Save write locks](https://docs.unity.com/en-us/cloud-save/concepts/write-locks), [Cloud Code write lock example](https://docs.unity.com/en-us/cloud-save/tutorials/cloud-code).

### 10.3. Lưu cục bộ

- `Application.persistentDataPath` chứa dữ liệu bền của app trên platform phù hợp, nhưng **không chống được uninstall, corruption hay xung đột logic**.
- Migration nên đọc → validate → chuyển đổi **trong memory** → ghi file tạm/bản sao → commit theo cơ chế filesystem được kiểm → đọc lại.
- **Không khẳng định rename file luôn atomic trên mọi target**; kiểm khả năng của hệ file, flush/durability, crash giữa ghi và backup rotation.
- Không log nguyên JSON save, email, token, purchase receipts. Dùng **invariant codes** và metadata tối thiểu.

Nguồn: [Unity Application.persistentDataPath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html).

## 11. C# ví dụ 2: kiểm invariant upgrade trước khi ghi

Một tình huống QA giả định: bản trước có **3 màn đã mở, 20 pha lê**. Phiên bản hotfix chỉ thêm cờ hình ảnh, và đường đi thử **không tiêu hoặc nhận pha lê**. Vì vậy kết quả hợp lệ phải giữ nguyên hai giá trị.

Tạo `ProgressUpgradeInvariant.cs` dưới dạng **C# thuần**. Đây là **validator của kịch bản không phát sinh giao dịch**, không phải luật “tiền tệ không bao giờ được giảm” áp cho mọi gameplay.

~~~csharp
using System;

public readonly struct ProgressSnapshot
{
    public readonly int SaveSchema;
    public readonly int UnlockedLevels;
    public readonly int Crystals;

    public ProgressSnapshot(
        int saveSchema, int unlockedLevels, int crystals)
    {
        SaveSchema = saveSchema;
        UnlockedLevels = unlockedLevels;
        Crystals = crystals;
    }
}

public enum UpgradeCheckStatus
{
    Pass,
    InvalidData,
    UnsupportedSchema,
    ProgressMismatch
}

public static class ProgressUpgradeInvariant
{
    // Chỉ dùng cho tuyến QA mà giữa hai checkpoint
    // KHÔNG có giao dịch nào làm thay đổi các số liệu.
    public static UpgradeCheckStatus CheckNoGameplayChanges(
        ProgressSnapshot before,
        ProgressSnapshot after)
    {
        if (before.SaveSchema < 1 ||
            before.SaveSchema > 2 ||
            after.SaveSchema != 2)
            return UpgradeCheckStatus.UnsupportedSchema;

        if (!IsValid(before) || !IsValid(after))
            return UpgradeCheckStatus.InvalidData;

        if (after.UnlockedLevels != before.UnlockedLevels ||
            after.Crystals != before.Crystals)
            return UpgradeCheckStatus.ProgressMismatch;

        return UpgradeCheckStatus.Pass;
    }

    private static bool IsValid(ProgressSnapshot data)
    {
        return data.UnlockedLevels >= 0 &&
               data.UnlockedLevels <= 100 &&
               data.Crystals >= 0 &&
               data.Crystals <= 1000000;
    }
}
~~~

### Test bằng dữ kiện

~~~csharp
var baseline = new ProgressSnapshot(1, 3, 20);
var migrated = new ProgressSnapshot(2, 3, 20);
var corrupted = new ProgressSnapshot(2, 3, 10);

UpgradeCheckStatus ok =
    ProgressUpgradeInvariant.CheckNoGameplayChanges(
        baseline, migrated);

UpgradeCheckStatus fail =
    ProgressUpgradeInvariant.CheckNoGameplayChanges(
        baseline, corrupted);

// ok   == UpgradeCheckStatus.Pass
// fail == UpgradeCheckStatus.ProgressMismatch
~~~

**Điểm quan trọng:**

- Validator **không đọc file và không ghi**; nó có thể dùng trong unit tests/editor hoặc trong pipeline migration sau khi đã load dữ liệu hợp lệ.
- `10` là số pha lê trong phạm vi hợp lệ; điều làm nó **FAIL** là **giảm so với checkpoint 20** trong một đường đi **không phát sinh tiêu/nhặt**.
- Nếu người chơi mua hoặc tiêu pha lê giữa hai thời điểm, cần **transaction ledger + reconciliation**. Không dùng test invariant này để tự động gán lại `Crystals=20`.
- Khi phát hiện `ProgressMismatch`, **không overwrite save cũ**. Chuyển sang xử lý bảo toàn/khôi phục theo chính sách, cảnh báo user nếu có nguy cơ mất dữ liệu.
- Mẫu chỉ hỗ trợ schema 1→2; nếu production có nhiều bản hoặc schema mới, cần migration graph và test đầy đủ từng lộ trình.

## 12. Client–backend compatibility trong giai đoạn nhiều phiên bản

Sau khi dừng rollout, một hệ game trực tuyến thường đồng thời có:

~~~text
Client v61  (chưa update)
Client v62  (đã cài bản lỗi)
Client v63  (hotfix dần phát ra)
       │
       └── Cùng truy cập Backend / Cloud Save / Leaderboards
~~~

Những câu hỏi bắt buộc:

| Vấn đề | Chính sách cần xác định |
| --- | --- |
| **API contract** | Backend có chấp nhận cả payload v61/v62/v63 không? Chặn schema không hỗ trợ bằng error code rõ. |
| **Network/NGO** | Có cho join multiplayer match khác version? Nếu không, trả thông báo nâng cấp/tương thích, không disconnect mù. |
| **Save schema** | v63 đọc được dữ liệu v61 và v62 không? v61 có thể tiếp tục ghi sau khi v62 đã nâng schema không? |
| **Content Addressables** | Bundle hash/catalog version cũ còn được phục vụ cho client cũ không? |
| **Economy/rewards** | Entitlements và điểm server-authoritative, không lấy client feature flag làm chứng cứ. |
| **Remote Config** | Build cũ không đọc được key/schema mới; fallback phải an toàn. |
| **Account identity** | Support lookup dựa trên identity được xác thực, không theo `ClientId` phiên NGO. |
| **Forced update** | Chỉ bật khi đúng thật sự không thể chạy an toàn; store availability và offline UX phải được cân nhắc. |

### 12.1. “Rollback server” cũng có thể làm hỏng game

Nếu server v62 ghi schema mà server v61 không đọc được, quay server về v61 có thể khiến save/transaction lỗi. Trước khi rollback server:

1. Check backward/forward-compatible schema.
2. Thử rollback trên staging với **bản sao dữ liệu được ẩn danh**.
3. Xác định client cohort hiện có.
4. Giữ đường **read-only** nếu chưa chắc chắn.
5. Nếu schema đã migrate không tương thích, chọn **roll-forward** hoặc **compatibility adapter** thay vì cố ép binary cũ.

Mục tiêu là **an toàn dữ liệu**, không phải “phiên bản có số nhỏ hơn” bằng mọi giá.

## 13. Hotfix QA tối thiểu nhưng có chiều sâu

**Không chạy toàn bộ QA của một major release có thể không khả thi**, nhưng không vì thế được bỏ qua các cổng quan trọng. Dùng **risk-based regression**:

| Nhóm QA | Kiểm cụ thể |
| --- | --- |
| **Reproduce** | Bản lỗi v62 tái hiện crash/loss được trên thiết bị/profile; lưu artifact và steps. |
| **Fix verification** | Bản hotfix v63 không còn lỗi theo **cùng scene/route/device**. |
| **Fresh install** | Hồ sơ sạch v63 chơi được, tạo save mới đúng. |
| **Upgrade** | v61→v63 và v62→v63 giữ tiến trình; không uninstall/clear data. |
| **Persistence** | App pause/resume/kill giữa scene loading hoặc save write. |
| **Network/offline** | UGS auth/cloud timeout, retry, partial failure và cache stale. |
| **Performance** | P95 frame time và peak memory trên device/cohort chịu ảnh hưởng. |
| **UI/accessibility** | Safe area sau orientation, Reduce Motion, labels, input/touch. |
| **Audio/input** | Keyboard/gamepad/touch và âm thanh trước/sau gesture/resume. |
| **Security** | Không lộ secrets hoặc mở client-authoritative economy vì hotfix. |
| **Services** | Config environment, leaderboard/saved data, server-version matrix. |
| **Release** | Android signing/versionCode/AAB, iOS Xcode/provisioning/App Review, WebGL asset cache. |

### 13.1. Điều kiện go/no-go phải được định nghĩa trước

Ví dụ chính sách giả định cho một game target 30 FPS:

- P95 frame time **≤33,3 ms** trên tập máy mục tiêu, cả đầu session và sau 20 phút.
- Peak process memory **≤800 MB** theo metric đã chọn.
- **0 trường hợp mất tiến trình** trong bộ thử upgrade bắt buộc.
- Crash-session rate trong canary không vượt **0,5%** (ngưỡng minh họa; phải xét sample size).
- Không có lỗi thanh toán, quyền riêng tư hoặc server authority chưa khép.
- Support content/known issues và rollback owner đã sẵn sàng.

Các ngưỡng **là ví dụ học tập**, không phải tiêu chuẩn bắt buộc của Unity hay store. **Mất dữ liệu là hard blocker** dù tỷ lệ thấp hơn 0,5%.

### 13.2. Kiểm hai đường nâng cấp

| Tuyến | Điểm bắt đầu | Phải chứng minh |
| --- | --- | --- |
| **F** | Cài mới v63 trên profile/thiết bị sạch. | Không lỗi first run, tạo save, onboarding và input đúng. |
| **U1** | Profile v61 **chưa từng cài v62**. | v61→v63 được, save schema/migration hợp lệ. |
| **U2** | Profile v61 đã được v62 mở/ghi rồi cài v63. | v62→v63 xử lý được **dữ liệu có thể đã hỏng**; không ghi đè bằng default. |
| **U3** | Tài khoản cloud có dữ liệu mới hơn local. | Write lock/version conflict đúng, không last-write-wins mù. |

Mỗi tuyến dùng **bản sao baseline độc lập**, đặc biệt U2. Không sử dụng hồ sơ đã bị corruption như “profile gốc” cho lần thử kế tiếp nếu không có bằng chứng chuỗi thay đổi.

## 14. Thông tin hỗ trợ người chơi trong incident

### 14.1. Thông báo phải trung thực theo trạng thái

Một mẫu status update hiệu quả cần:

- **Điều đã xác nhận:** phiên bản/khu vực/thiết bị bị ảnh hưởng và triệu chứng.
- **Hành động đội ngũ đã làm:** pause rollout, tắt feature, điều tra save.
- **Hành động người chơi nên/không nên làm:** tránh thao tác có nguy cơ ghi đè, **không tự uninstall/clear storage** khi chưa có phương án bảo toàn.
- **Điều chưa biết:** chưa xác định root cause, chưa xác nhận dữ liệu có thể phục hồi.
- **Kênh hỗ trợ chính thức:** nơi người chơi gửi ticket, version/OS/error code tối thiểu.
- **Lần cập nhật tiếp theo:** mốc cập nhật theo quy trình nhóm **nếu có khả năng cam kết**, không bịa ETA sửa xong.

Không công bố “đã khôi phục toàn bộ tiến trình” chỉ vì hotfix upload thành công. Upload → review → rollout → install → migration/readback là **nhiều bước khác nhau**.

### 14.2. Mẫu thông báo sự cố (giả định)

> Chúng tôi đang điều tra lỗi lưu tiến trình ảnh hưởng một số người chơi sau khi cập nhật lên bản 62. Nhóm đã tạm dừng mở rộng bản cập nhật và đang kiểm tra phương án bảo vệ dữ liệu. Trong khi chờ thông báo mới, vui lòng **không xóa ứng dụng hoặc dữ liệu trò chơi** nếu bạn thấy tiến trình không chính xác. Bạn có thể gửi báo cáo qua mục **Hỗ trợ** với phiên bản ứng dụng, hệ điều hành và mô tả ngắn về sự cố. Chúng tôi sẽ cập nhật tình trạng khi có kết quả xác minh thêm.

Đây là **văn mẫu hỗ trợ**, không phải thông báo về một sự cố thật. Với game có logout/cloud sync, có thể cần hướng dẫn riêng theo từng loại ảnh hưởng; một hướng dẫn chung không được trái chính sách restore/backup của sản phẩm.

### 14.3. Đừng hứa bồi thường khi chưa đối soát

Với mất item/pha lê:

1. Ticket chứa **incident ID + account reference đã xác thực qua kênh hỗ trợ**, không yêu cầu mật khẩu.
2. Backend kiểm transaction/receipt và snapshot hợp lệ.
3. Chỉ khi có bằng chứng, quyết định **restore đúng dữ liệu**, bồi hoàn hay escalations theo policy.
4. Với lệnh cấp vật phẩm/credit, dùng **idempotency key** và audit để không phát hai lần khi ACK bị mất.
5. Người chơi nhận thông báo trạng thái/biên nhận, không nhận dữ liệu nội bộ của người khác.

Hỗ trợ không nên yêu cầu người chơi gửi ảnh thẻ, mật khẩu, mã xác thực hoặc save dump chứa PII qua kênh công khai.

## 15. C# ví dụ 3: tạo phiếu hỗ trợ đã tối giản dữ liệu

Tạo `SupportDiagnosticDraft.cs`. Mục đích là **tập hợp thông tin kỹ thuật được cho phép**, không phải tự upload logs. Người chơi phải **xem lại và chọn gửi** qua một API hỗ trợ đã được cấp quyền riêng.

~~~csharp
using System;
using UnityEngine;

public enum PublicIssueCode
{
    CrashOnLoading = 1,
    ProgressMismatch = 2,
    MissingEntitlement = 3,
    NetworkUnavailable = 4,
    Other = 5
}

[Serializable]
public sealed class SupportDiagnosticDraft
{
    public string reportId;
    public string appVersion;
    public string unityVersion;
    public string platform;
    public string buildChannel;
    public string incidentCode;
    public string issueCode;

    // Không thu account/email/serial/IP/log thô.
    public static SupportDiagnosticDraft Create(
        PublicIssueCode issue,
        string publicIncidentCode,
        string channel)
    {
        return new SupportDiagnosticDraft
        {
            reportId = Guid.NewGuid().ToString("N"),
            appVersion = Application.version,
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            buildChannel = NormalizeChannel(channel),
            incidentCode = NormalizeIncidentCode(
                publicIncidentCode),
            issueCode = issue.ToString()
        };
    }

    public string PreviewJson()
    {
        // UI có thể hiển thị preview để player
        // quyết định có đồng ý gửi hay không.
        return JsonUtility.ToJson(this, true);
    }

    private static string NormalizeChannel(string value)
    {
        switch (value)
        {
            case "play-internal":
            case "play-production":
            case "testflight":
            case "appstore":
            case "web":
                return value;
            default:
                return "unknown";
        }
    }

    private static string NormalizeIncidentCode(string value)
    {
        if (string.IsNullOrEmpty(value) ||
            value.Length > 32)
            return "unspecified";

        foreach (char c in value)
        {
            if (!char.IsLetterOrDigit(c) &&
                c != '-' && c != '_')
                return "unspecified";
        }

        return value;
    }
}
~~~

### Gắn vào UI Support

~~~csharp
// Snippet trong nút "Tạo báo cáo" của UI,
// KHÔNG phải lệnh gửi mạng.
SupportDiagnosticDraft draft =
    SupportDiagnosticDraft.Create(
        PublicIssueCode.ProgressMismatch,
        "INC-2026-017",
        "play-production");

string preview = draft.PreviewJson();
// Hiện preview; đợi người chơi đồng ý trước khi
// gọi support API của dự án.
~~~

**Về bảo mật/quyền riêng tư:**

- `reportId` là mã **ngẫu nhiên của lần lập báo cáo**, **không phải player/account ID**.
- `Unity version`, app version, platform/channel vẫn là thông tin có thể được coi là dữ liệu chẩn đoán; **giải thích mục đích và consent** trước khi gửi.
- Không đính kèm tự động `Debug.Log` toàn bộ, token, email, hóa đơn, microphone sample, save JSON hoặc device serial.
- Hệ support thật cần **authentication/authorization, rate limit, retention, encryption và audit** phù hợp; mã này **không triển khai backend**.
- `publicIncidentCode` không mang nội dung người dùng tùy ý; code chỉ giữ ký tự chữ/số/gạch và giới hạn 32 ký tự.
- Với hỗ trợ mất tiến trình, backend phải liên kết ticket với account được xác thực bằng **luồng riêng**, không tin reportId/issueCode như chứng cứ quyền sở hữu tài sản.

## 16. Một bài toán quyết định từ dữ liệu giả lập

### 16.1. Bối cảnh

Game Unity 6 `ArenaLab` đang phát hành **v62** của game PvE qua Google Play staged rollout **10%**. iOS cũng đang ở **phased release ngày 2**; WebGL đã cập nhật asset/CDN. Bản trước là **v61**. Một sự kiện offline bonus-wave mới được bật trong v62, đồng thời code migration save thay đổi.

Tập số liệu **giả lập** dùng để luyện quyết định:

| Chỉ tiêu (cùng cách thu) | v61 / baseline | v62 / canary | Ngưỡng bài tập |
| --- | ---: | ---: | --- |
| Số sessions quan sát | **4.000** | **3.000** | Ghi mẫu số rõ ràng. |
| Sessions có crash | **4** | **30** | Crash-session rate ≤**0,5%**. |
| P95 frame time phút 20 | **29 ms** | **42 ms** | ≤**33,3 ms**. |
| Peak memory theo cùng metric | **730 MB** | **910 MB** | ≤**800 MB**. |
| Hồ sơ có mất tiến trình **đã xác minh** | **0** | **2** | **0**. |

Các con số **không phải dữ liệu store/Profiler thực tế**, và chưa cho biết một lỗi hay nhiều lỗi cùng nguyên nhân. Có thể phải chạy nhiều luồng giảm tác hại đồng thời.

### 16.2. Hướng dẫn tính

\[
CrashRate_{61}=4/4000\times100\%=0{,}1\%,
\]

\[
CrashRate_{62}=30/3000\times100\%=1{,}0\%.
\]

Như vậy v62 có tỷ lệ crash-session cao hơn **10 lần** trên dữ liệu mẫu và vượt ngưỡng 0,5% thêm **0,5 điểm phần trăm**. Đây là **so sánh mô tả**, không tự chứng minh nguyên nhân do bonus-wave; cần phân loại crash stack/device.

P95 vượt ngân sách:

\[
42-33{,}3=8{,}7\ \text{ms}.
\]

Bộ nhớ vượt:

\[
910-800=110\ \text{MB}.
\]

Và **2 hồ sơ mất tiến trình** đã xác minh là **hard blocker**, ngay cả khi crash rate không vượt ngưỡng.

### 16.3. Nhiệm vụ thực hành

1. Đặt incident ID, severity, owner, mô tả tác động và evidence cần giữ.
2. Xác định ngay các lý do **PAUSE rollout** từ bảng, không đợi root cause.
3. Với Android, nêu cách **halt staged rollout 10%** và điều gì xảy ra với người đã cài v62.
4. Với iOS, nêu **pause phased release** và giới hạn manual download; nếu thật sự khẩn cấp, tìm hiểu **expedited review request**, không hứa ETA.
5. Với WebGL, liệt kê các thành phần cần kiểm khi chuyển asset version: `index.html`, loader, `.wasm/.js/.data`, CDN cache, service worker, backend compatibility.
6. Tách **lỗi bonus-wave FPS/memory** với **lỗi save migration** và viết hai hướng mitigation riêng.
7. Dùng `HotfixSwitchboard` làm mô hình tắt hiệu ứng không thiết yếu; nêu vì sao không dùng client flag để sửa lỗi tiền tệ/server authority.
8. Viết quy tắc bảo toàn hồ sơ đã lỗi, snapshot/backup, read-only và Cloud Save write locks; không tự “bù 20 pha lê” cho mọi tài khoản.
9. Chạy ví dụ `ProgressUpgradeInvariant.CheckNoGameplayChanges`: trước 3 màn/20 pha lê; sau 3 màn/10 pha lê; nêu tại sao fail.
10. Đề xuất hotfix binary **v63** có version/build number mới, bắt đầu từ release branch v62 và chỉ chứa phạm vi sửa đã test.
11. Dựng ma trận **v61→v63 fresh/upgrade và v62→v63**; kiểm cả người đã có save có thể bị hỏng.
12. Viết mẫu thông báo người chơi **không bịa nguyên nhân hoặc ETA** và một phiếu hỗ trợ không đòi mật khẩu/PII.
13. Chọn điều kiện mở rollout từng mức và thời điểm rollback lần nữa nếu metrics xấu.
14. Hoàn thành bảng kiểm ở mục 17, ghi rõ phần nào chỉ chạy được khi có Play/App Store Connect/Cloud Save/device thật.

### 16.4. Đáp án tự đối chiếu

- Crash v61: **0,1%**; v62: **1,0%**, tức cao hơn **10×** theo dữ liệu.
- v62 P95 phút 20 **42 ms >33,3 ms** (vượt **8,7 ms**); memory **910 >800 MB** (vượt **110 MB**).
- **2 ca mất tiến trình là hard blocker** và cần cứu dữ liệu riêng, không đợi hotfix cosmetic.
- **NO-GO / PAUSE** phát hành rộng; giữ evidence v62, ngăn phát tán thêm, khóa luồng gây hại khi an toàn, hotfix mới phải test.
- Người đã cài v62 **không tự trở lại v61** vì Android/Apple pause hoặc halt.
- Ngăn phát sinh bonus wave mới bằng server/config có thể giảm ảnh hưởng **trong tương lai**, không hoàn tác một phần thưởng đã commit.
- Migration v61→v63 và v62→v63 là **hai tuyến**, không dùng một test fresh install để thay.
- Thông báo support không nên khẳng định “đã sửa và lấy lại đầy đủ save” khi chưa có receipt/restore evidence.
- Các số liệu chỉ là **mẫu học tập**; không có chứng cứ root cause hoặc thermal state nên chưa quy trách nhiệm cho nhiệt.

## 17. Ma trận kiểm thử hotfix, rollback và support

| ID | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **H01** | v62 reproduces issue trên artifact được lưu. | Có hash/build/device/steps; không đổi sang bản debug khác rồi suy. |
| **H02** | Crash cohort phân chia theo version/OS/GPU. | Mẫu số và định nghĩa crash session nhất quán. |
| **H03** | Detected confirmed save loss. | Incident SEV phù hợp; bảo toàn backup, dừng đường ghi nguy hiểm. |
| **H04** | Google Play staged halt. | Không phân phối thêm theo track; bản đã cài **không tự downgrade**. |
| **H05** | Google Play fully rolled-out halt nếu áp dụng. | Kiểm track/previous release eligibility, không dùng cơ chế sai. |
| **H06** | Apple phased pause. | Manual download caveat được ghi, không suy máy đã cài bị hạ. |
| **H07** | Unity Remote Config offline/cached. | Local defaults an toàn, không coi feature flag là instant push. |
| **H08** | Feature off giữa wave. | Không trộn snapshot; chỉ đổi ở checkpoint hoặc policy tức thời rõ. |
| **H09** | Client giả mạo config/economy. | Không thể tự cấp entitlement/reward trên backend. |
| **H10** | Restore local save khi crash giữa ghi. | Chọn bản an toàn đã xác minh, không xóa dữ liệu tốt. |
| **H11** | Cloud Save write-lock conflict. | Re-read/merge, không overwrite tự động bằng lock null. |
| **H12** | v61→v63 upgrade. | Save progress vẫn đúng và app chạy. |
| **H13** | v62→v63 upgrade. | Save đã qua migration xấu được xử lý/giữ lại để support. |
| **H14** | Fresh v63. | Không lỗi first-run/new profile. |
| **H15** | Android signature/versionCode. | Hotfix cài đè được qua đúng track/installer. |
| **H16** | iOS Xcode/App Review. | Đúng Team/signing/build number, evidence review. |
| **H17** | WebGL manifest/CDN/browser cache. | Không pha trộn bundle v61/v63; ít nhất hai browser. |
| **H18** | Client/backend version skew. | v61/v62/v63 có quy tắc API/schema rõ và mã lỗi hữu ích. |
| **H19** | P95/memory sau hotfix. | Không vượt ngân sách trên affected cohort và bài test dài. |
| **H20** | Pause/resume giữa scene loading/save. | Không treo, không ghi hỏng, audio/input trở lại đúng. |
| **H21** | Revoke token/credential nếu incident bảo mật. | Logs redact, token vô hiệu và audit hợp lệ. |
| **H22** | Báo cáo hỗ trợ người chơi. | Không thu secret/raw save/PII không cần; có consent và identity verification riêng. |
| **H23** | Retry cấp lại vật phẩm khi ACK mất. | Backend idempotency, không trùng reward/transaction. |
| **H24** | Expansion/reopen rollout. | Incident owner phê duyệt sau regression + metrics + support readiness PASS. |

**Không đánh dấu PASS theo mô tả** nếu chưa chạy build, device, backend hoặc quyền truy cập console. Ghi `BLOCKED`, `NOT RUN` hoặc `NOT APPLICABLE` đúng nguyên nhân và kế hoạch bổ sung bằng chứng.

## 18. Runbook 10 bước khi hotfix thật sự xảy ra

### Bước 1 — Mở incident và ngăn tác hại

Ghi incident ID và người chịu trách nhiệm; xác minh **người chơi đang bị ảnh hưởng**. Nếu nghi mất dữ liệu/payment/security, ưu tiên giảm tác hại và liên hệ owner chuyên trách. Phân biệt nhu cầu **ngắt ghi server** với **dừng phát hành client**.

### Bước 2 — Chụp ảnh hiện trạng

Lưu version, artifact hash, config revision, cohort, số liệu, stack traces/analytics đã ẩn danh, timestamp, scripts/scene liên quan. Không sửa sample save gốc hoặc xóa log.

### Bước 3 — Thông báo trạng thái ban đầu

Support/community dùng mẫu đã duyệt: điều xác nhận, hành động tạm thời, kênh hỗ trợ, điều chưa biết. Tránh phỏng đoán nguyên nhân hoặc hứa thời gian hoàn tất.

### Bước 4 — Phân loại tầng có thể rollback

Kiểm **server**, **Remote Config**, **AssetBundles/CDN**, **WebGL client**, **store binary** và **save data**. Với mỗi tầng, ghi owner, phương án, rollback giới hạn và rủi ro version skew.

### Bước 5 — Tái hiện ở bản lỗi

Dùng **đúng build** trên thiết bị/cohort tương ứng và bản sao save đủ điều kiện; xác định điều kiện gây lỗi. Nếu không tái hiện, vẫn có thể giảm tác hại khi chứng cứ hậu quả đáng tin, nhưng ghi rõ nguyên nhân **chưa xác minh**.

### Bước 6 — Viết bản sửa nhỏ và test chống tái phát

Tạo failing regression test rồi fix. Kiểm client v61/v62/v63, save schema, backend APIs, auth và content. Không kéo cả đợt tính năng đang phát triển vào hotfix.

### Bước 7 — Build, ký và qua release gate

Đúng Android app signing/versionCode, Apple Team/Xcode/provisioning và App Store review, WebGL cache/CDN, SDK permissions/privacy. Có artifacts/hash và approval trước khi ra ngoài.

### Bước 8 — Canary có tiêu chí dừng

Triển khai cohort nhỏ theo khả năng store; xác định sẵn crash/P95/memory/save criteria và cách dừng. Với lỗi mất dữ liệu, không đợi tỷ lệ cao mới dừng; giữ backout owner trực tuyến.

### Bước 9 — Theo dõi và trả lời support

Ghi trạng thái client nào đã nhận v63; backend có còn nhận v61/v62 không; có ticket mất dữ liệu nào cần xử lý riêng. Cập nhật status page/in-game notice theo bằng chứng, không quảng bá “100% fixed” từ một build upload.

### Bước 10 — Đóng incident và phòng ngừa

Sau khi đã xác minh phục hồi và các ticket quan trọng được xử lý, tổ chức **blameless postmortem**: thời gian phát hiện, vì sao test chưa bắt lỗi, cổng release nào thiếu, telemetry nào không có, cải tiến runbook và owner/deadline. Không chuyển incident sang “đã đóng” nếu còn dữ liệu người chơi đang chờ đối soát mà không có kế hoạch/hồ sơ theo dõi.

## 19. Checklist trước khi tuyên bố “hotfix đã xong”

- [ ] Có incident ID, severity, owner, timeline và link bằng chứng.
- [ ] Tính năng gây hại đã được tắt/chặn **tại đúng tầng** với verification rõ.
- [ ] Biết chính xác ai đã nhận build lỗi; không giả định halt làm downgrade.
- [ ] Đã giữ artifact xấu và backup profile/transactions cần thiết.
- [ ] Có root-cause hypothesis và test reproducer đủ tin cậy.
- [ ] Hotfix branch không chứa thay đổi unrelated từ develop.
- [ ] Android/iOS/WebGL release gate và store requirements đã kiểm theo kênh.
- [ ] Unity/package changes có review, không gây serialization/plugin regression.
- [ ] Đã chạy **fresh + upgrade**, gồm từ bản đã làm hỏng dữ liệu nếu áp dụng.
- [ ] Data migration có version, validation, backup, lock/concurrency và readback.
- [ ] Không dùng config client để cấp reward hoặc chống gian lận.
- [ ] Backend version skew đã được kiểm với các client còn đang sử dụng.
- [ ] Hệ Content/Addressables/CDN không phục vụ bundle lẫn phiên bản.
- [ ] P95/memory/crash metrics đủ trên affected device/cohort để quyết định.
- [ ] Server retry/compensation dùng idempotency khi nghiệp vụ có giá trị.
- [ ] Support có lời giải thích chính xác và đường gửi ticket ít dữ liệu.
- [ ] Không ghi secrets, receipts, save thô hoặc PII vào kênh public.
- [ ] Rollout có người phê duyệt, rollback plan và threshold dừng.
- [ ] Các ticket mất dữ liệu còn mở có owner và đường khôi phục/đối soát.
- [ ] Chỉ kết luận PASS khi có bằng chứng thực, không phải mẫu giả lập.

## 20. Kết luận và tài liệu tham khảo

**Hotfix không kết thúc tại lúc build một APK/AAB mới.** Vòng ứng phó tốt phải **phát hiện đúng, giảm tác hại, giữ dữ liệu, xác minh nguyên nhân, kiểm bản sửa, triển khai có kiểm soát và hỗ trợ người chơi đến khi khôi phục được**. Trong Unity, người phát hành cần nhìn song song **scene/UI/gameplay, device performance, save schema, Addressables, UGS services và store-specific release controls**. Không có nút rollback chung: Google Play/Apple có thể hạn chế phát thêm bản lỗi nhưng **người đã cài thường không tự quay về bản cũ**, còn save/transactions chỉ được phục hồi bằng bằng chứng và quy tắc riêng.

**Nguồn chính thức để tra cứu lại tại ngày phát hành:**

1. [Google Play — Staged rollout & halt](https://support.google.com/googleplay/android-developer/answer/6346149): staged update, halt/resume và cohort.
2. [Google Play — Halt a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429): phạm vi 100%, track exceptions, previous release eligibility.
3. [Apple — Phased release of a version update](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases): lịch 7 ngày, pause và manual download.
4. [Apple — Request expedited App Review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-expedited-review): yêu cầu xem xét nhanh cho lỗi nghiêm trọng, không đảm bảo tự động được duyệt.
5. [Apple — Make a version unavailable for download](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/make-a-version-unavailable-for-download): hạn chế phân phối phiên bản có lỗi legal/usability.
6. [Unity — Remote Config](https://docs.unity.com/en-us/remote-config): đổi tham số từ xa và giới hạn thực tế.
7. [Unity — Game Overrides](https://docs.unity.com/en-us/remote-config/game-overrides-and-settings): environments, cached configuration và asynchronous refresh.
8. [Unity Cloud Save — Write locks](https://docs.unity.com/en-us/cloud-save/concepts/write-locks): kiểm conflict khi nhiều nguồn ghi dữ liệu.
9. [Unity Cloud Save — Cloud Code write locks](https://docs.unity.com/en-us/cloud-save/tutorials/cloud-code): phối hợp server/cloud và xử lý conflict.
10. [Unity 6 — Application.persistentDataPath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html): dữ liệu local trên từng platform.
11. [Unity 6 — Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/GPU/memory/frame time, so build/player.
12. [Unity 6 — Android build process](https://docs.unity3d.com/6000.0/Documentation/Manual/android-BuildProcess.html): APK/AAB/export ký và build target.
13. [Unity 6 — WebGL deployment](https://docs.unity3d.com/6000.0/Documentation/Manual/webgl-deploying.html): compression, headers và deployment.
14. [Apple — Respond to App Store reviews](https://developer.apple.com/help/app-store-connect/monitor-ratings-and-reviews/respond-to-reviews): vai trò customer support và phản hồi review.
15. [Unity — Cloud Diagnostics](https://docs.unity.com/en-us/cloud-diagnostics): crash/error reporting khi sản phẩm và consent cho phép.

> **Phạm vi và giới hạn:** các phiên bản v61/v62/v63, tỷ lệ crash, memory, P95, incident IDs và ca mất save là **dữ liệu giả định phục vụ luyện quyết định**. Ba ví dụ C# chỉ minh họa hướng kiến trúc; chưa biên dịch, triển khai backend, tạo store release hoặc thử trên máy người chơi. Chính sách Play/Apple được tra cứu cho mốc 15/12/2026, phải kiểm lại khi phát hành thật. Nội dung **chưa qua Content QA chuyên môn**; STEP 6 sẽ kiểm tra tính chính xác và tính đầy đủ.
