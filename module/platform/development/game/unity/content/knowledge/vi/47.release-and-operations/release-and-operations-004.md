# Tổ chức kiểm thử nội bộ, beta và thu thập phản hồi cho trò chơi Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, đội ngũ phát triển trò chơi bằng Unity phải quản lý scene, GameObject, prefab, hành vi C# với `MonoBehaviour`, vật lý, đồ họa, âm thanh, tài nguyên và hiệu năng trên thiết bị đích. Khi gameplay đã chạy được, câu hỏi tiếp theo không còn là “nút Play có hoạt động không?”, mà là **“ai đã kiểm thử đúng phiên bản trên thiết bị nào, đã phát hiện vấn đề gì và bằng chứng nào cho phép mở rộng phát hành?”**

Chương **Phát hành và vận hành** xem kiểm thử là một quá trình liên tục giữa nhóm phát triển và người chơi. Bài này tập trung vào **tổ chức kiểm thử nội bộ, beta và thu thập phản hồi**: lựa chọn người thử, phát bản dựng có thể truy vết, đưa nhiệm vụ rõ ràng, nhận dữ liệu và báo lỗi có kiểm soát, ưu tiên sửa, rồi xác minh lại trên cùng loại Player build.

Sau bài, bạn có thể:

1. Phân biệt **kiểm thử nội bộ**, **alpha**, **closed beta**, **open beta**, **release candidate** và vận hành sau phát hành.
2. Lập kế hoạch kiểm thử từ **câu hỏi cần trả lời**, không chỉ mở form “Bạn có thích game không?”.
3. Tạo **build manifest**, đặt build ID và content revision giúp tester/QA luôn mô tả đúng bản đang chạy.
4. Chọn kênh phân phối phù hợp cho PC, Android, iOS và các nền tảng khác mà không giả định mọi kênh có cùng quyền, hạn mức hay cách cài.
5. Tuyển nhóm người thử có độ phủ về thiết bị, kinh nghiệm, khả năng tiếp cận và điều kiện mạng.
6. Tổ chức vòng test có owner, checklist, điều kiện bắt đầu/kết thúc, thời hạn triage và tiêu chí dừng.
7. Thu phản hồi định tính, bug report, telemetry và crash diagnostics **có giới hạn, minh bạch, đúng consent/chính sách**.
8. Phân biệt **severity, priority, frequency, reproducibility và ảnh hưởng người chơi**.
9. Viết hai công cụ C# đơn giản: **hiển thị build identity** và **tạo bản nháp phản hồi có người dùng kiểm tra trước khi chia sẻ**.
10. Tính funnel tuyển người thử, tỷ lệ hoàn thành tutorial, tỷ lệ phản hồi và crash impact bằng mẫu số đúng.
11. Thiết lập ma trận QA và quyết định **go / hold / rollback** dựa trên evidence thay vì trực giác.

**Phạm vi:** tập trung vào quy trình và công cụ tối thiểu để điều phối beta cho game Unity. Các cửa hàng, SDK analytics, dịch vụ crash reporting và cơ chế phân phối có thể đổi chính sách/API theo thời gian; cần kiểm tra tài liệu của **phiên bản Unity, package và kênh phân phối thực** trước khi phát hành. Không coi ví dụ học tập là kết quả đã được kiểm thử trên store hoặc thiết bị.

## 1. Các vòng kiểm thử giải quyết những rủi ro khác nhau

Không nên gọi mọi bản chưa phát hành là “beta”. Mỗi vòng có người tham gia, mục tiêu và ngưỡng chấp nhận khác nhau.

| Vòng | Người thử chủ yếu | Câu hỏi trọng tâm | Kết quả mong đợi |
| --- | --- | --- | --- |
| **Internal smoke test** | Developer/QA | App có mở, vào game, chơi, lưu và thoát được không? | Chặn lỗi khởi động và blocker rõ ràng |
| **Internal functional test** | QA, gameplay, art, engineering | Các hệ thống đáp ứng test cases/acceptance criteria không? | Danh sách regression và defects có thể tái hiện |
| **Alpha** | Nhóm nhỏ, có thể gồm người ngoài theo dự án | Core gameplay có hợp lý, hệ còn thiếu gì? | Học về thiết kế, ưu tiên những phần chưa hoàn chỉnh |
| **Closed beta** | Tester được mời, đại diện cho nhóm người chơi | Game hoàn chỉnh tới đâu trên thiết bị và điều kiện thật? | Phản hồi UX, stability, performance và balancing |
| **Open/public beta** | Nhóm người thử rộng hơn khi phù hợp | Hệ phân phối, backend, tải, hỗ trợ và gameplay chịu được quy mô nào? | Đánh giá coverage, scale, vận hành và vấn đề hiếm |
| **Release candidate (RC)** | QA/phê duyệt phát hành | Chính xác artifact nào sẽ đến người dùng? | Release gate được xác minh trên artifact cuối |
| **Post-release monitoring** | Người dùng thật, đội vận hành | Có regression, outage hoặc sự cố cần khắc phục? | Triage, hotfix, rollback và thông báo phù hợp |

Các tên **alpha, beta, RC** không tự bảo đảm mức hoàn thiện. Một “closed beta” có thể chỉ 20 người hoặc hàng nghìn người; hãy định nghĩa bằng **độ phủ, câu hỏi, tính năng, điều kiện và mục tiêu**, không chỉ nhãn.

### Phân biệt QA tìm lỗi với playtest đánh giá trải nghiệm

- **QA chức năng:** “Bấm Continue sau khi restart có khôi phục checkpoint 3 không?” — kết quả có tiêu chí đúng/sai.
- **Playtest UX:** “Người chơi có nhận ra nút Continue không, vì sao họ do dự?” — cần quan sát, phỏng vấn và diễn giải.
- **Performance test:** “p95 frame time trên thiết bị tầm trung là bao nhiêu?” — cần số liệu/điều kiện nhất quán.
- **Load/scale test:** “Dịch vụ session và matchmaking xử lý số kết nối tăng ra sao?” — cần môi trường và phương pháp riêng, không chỉ nhiều người vào một trận.

Một vòng beta tốt kết hợp các góc nhìn nhưng **không lấy ý kiến chủ quan thay kiểm thử kỹ thuật**, hoặc ngược lại.

## 2. Bắt đầu bằng mục tiêu đo được và giả thuyết

Ví dụ nhóm có game co-op hai người gồm các scene `Bootstrap`, `MainMenu`, `Tutorial`, `Arena` và `Result`. Mục tiêu beta không nên là “đưa game cho 200 người xem”.

Hãy xác định trước:

| Câu hỏi | Phương pháp chính | Tiêu chí quan sát |
| --- | --- | --- |
| Người mới có hiểu tutorial không? | Test có quan sát + funnel sự kiện | Số người tới bước nào, hành vi do dự |
| Join game bằng mã có dễ không? | Task-based playtest trên hai thiết bị | Tỷ lệ vào cùng session, lỗi nhập mã, thời gian thực hiện |
| Vòng chơi có đủ hấp dẫn? | Quan sát replay + phỏng vấn | Lý do tiếp tục/dừng, mức hiểu mục tiêu |
| Bản Android chạy ổn không? | Device QA + Profiler + crash | Frame time, memory, thermal, crash được ghi nhận |
| Tiến trình có bị mất khi update không? | Migration test bằng tài khoản/save QA | Save và inventory khôi phục đúng |
| Người dùng có thể đọc phụ đề không? | Accessibility checks và người thử phù hợp | Font size, contrast, tốc độ đọc, focus |
| Game mất mạng rồi phục hồi ra sao? | Network interruption tests | Thông báo, timeout, reconnect/return menu |
| Người chơi gặp lỗi có báo lại được không? | Feedback flow rehearsal | Biết kênh gửi, gửi đúng build ID và bước tái hiện |

### Mẫu “test brief” một trang

```text
Tên đợt: Closed Beta 02
Build mục tiêu: beta-02 / content-R17
Câu hỏi: Người chơi có tự tạo/nhập mã phiên hai người?
Nhóm thử: Người chưa chơi bản cũ; các thiết bị đã xác định
Nhiệm vụ: Tạo phòng, gửi mã, join, chơi một vòng, thoát
Đo: task success, duration, lỗi, phản hồi về mức khó hiểu
Phạm vi: PC + Android; không bao gồm xếp hạng competitive
Dữ liệu: Chỉ thu theo policy/consent đã công bố
Stop condition: mất save, leak credential, crash blocker, outage
Owner: QA lead + gameplay engineer + build/release owner
Output: Bug backlog, metric summary, quyết định đợt tiếp
```

Bảng này giúp tránh lỗi thường gặp: tester gửi phản hồi hay nhưng nhóm không biết **quyết định nào cần được rút ra** từ thông tin ấy.

## 3. Quy trình chuyển giai đoạn: internal → closed beta → RC

Một lỗi được chấp nhận ở alpha chưa chắc được chấp nhận ở RC.

```mermaid
flowchart TD
    A["Build + content + manifest"] --> B["Internal smoke / automated tests"]
    B --> C{"Blocker còn mở?"}
    C -->|"Có"| D["Fix, build mới, regression"]
    D --> B
    C -->|"Không"| E["Closed beta theo cohort"]
    E --> F["Feedback + crash/perf + triage"]
    F --> G{"Rủi ro beta được chấp nhận?"}
    G -->|"Không"| D
    G -->|"Có"| H["Release candidate"]
    H --> I["Final artifact / install-update / privacy QA"]
    I --> J{"Release gate PASS?"}
    J -->|"Không"| D
    J -->|"Có"| K["Phát hành theo rollout plan"]
    K --> L["Monitoring + support + hotfix/rollback policy"]
```

### Entry criteria và exit criteria

**Để bắt đầu closed beta:**

- Có một **artifact được đóng gói, ký/cài được** theo kênh tương ứng.
- Smoke test qua **Bootstrap → Menu → Gameplay → Result → Exit** ít nhất trên những target bắt buộc.
- Không có **blocker đã biết** làm mất save hay phơi lộ credential.
- Có bản thông tin giới hạn beta, mục tiêu, kênh hỗ trợ và cách gửi phản hồi.
- Backend/staging services có quota, timeout, kiểm soát chi phí và quyền truy cập thích hợp.
- Người tham gia đã hiểu và có lựa chọn riêng tư cần thiết.

**Để kết thúc closed beta:**

- Những test tasks và nhóm thiết bị đã dự kiến có bằng chứng.
- Các bug mức chặn đã được sửa hoặc có quyết định không triển khai được ghi rõ.
- Phân tích UX/telemetry đi kèm **mẫu số, phiên bản, phương pháp đo và giới hạn dữ liệu**.
- Các bản fix quan trọng đã **regression tested trên Player build mới**.
- Có quyết định chuyển RC, thử thêm hoặc thu hẹp phạm vi target.

Không cần mọi bug cosmetic được đóng trước RC, nhưng phải biết **lỗi nào còn mở, ai chấp nhận rủi ro và người dùng bị ảnh hưởng thế nào**.

## 4. Quản lý build: người thử đang dùng chính xác bản nào?

Một lỗi mất save chỉ có ý nghĩa nếu biết **bản build, dữ liệu đã cài và bước cập nhật**. Việc gửi link `GameBetaLatest.zip` nhiều lần sẽ phá khả năng tái hiện.

### Build identity tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| `build_id` | ID duy nhất cho artifact cụ thể, không tái sử dụng |
| `app_version` | Version người dùng thấy |
| `source_revision` | Commit/revision được CI build |
| `unity_version` | Phiên bản Unity Editor |
| `package_lock_revision` | Dependency/source lock tương ứng |
| `channel` | internal, closed-beta, RC, public... |
| `target` và `architecture` | Windows x64, Android ARM64, iOS... |
| `content_revision` | Addressables/catalog/bundle revision nếu có |
| `backend_environment` | staging/production ID không bí mật |
| `graphics_quality` | Graphics API/quality profile |
| `artifact_checksum` | Phát hiện file không đúng artifact |
| `distribution_method` | Store test track, direct install, device lab |

Một **build manifest** không chứa private signing keys, service tokens, email người thử hoặc đường dẫn bí mật. Tài khoản QA và thông tin định danh của người thử phải được quản lý riêng, không đính vào manifest công khai.

### Không trộn Player và Addressables content

Giả sử bản Player `beta-02` cần catalog `content-R17` nhưng tester còn cache `R16`. Gameplay có thể báo thiếu prefab dù C# hoàn toàn đúng. Nhóm cần:

1. Ghi content revision tương thích với Player.
2. Test clean install, update và cache state.
3. Không thay catalog remote của bản beta trong khi vẫn gọi build đó là **cùng một binary+content revision** mà không lưu thay đổi.
4. Khi phát hotfix content, có manifest/change record riêng.
5. Tạo một đường rollback phù hợp, không chỉ copy file build cũ.

**Một artifact đã PASS thì không sửa asset/config/code rồi giữ nguyên build ID.** Hãy build lại và chạy các kiểm thử liên quan.

## 5. Kênh phân phối beta theo nền tảng

Không có một cách cài beta chung cho mọi thiết bị.

| Nền tảng | Kênh thử thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| **Windows/macOS/Linux** | Gói build riêng, launcher nội bộ, kênh test của nền tảng phân phối | Installer, updater, thư viện native, checksum, code signing |
| **Steam (PC)** | Beta branches hoặc Steam Playtest theo chương trình phù hợp | Quyền tester, branch/password policy, Steamworks config, build depot |
| **Android** | Google Play internal/closed/open testing hoặc sideload hợp lệ | Package ID, signing, version code, APK/AAB, tester access |
| **iOS/iPadOS** | TestFlight/internal/external test theo khả năng của Apple | Xcode/archive, code signing, build processing, tester eligibility |
| **WebGL** | Hosting URL QA có access controls | HTTPS, MIME/compression, cache/CDN, browser và device support |
| **Console/XR** | Nhà cung cấp SDK và chương trình kiểm thử riêng | Developer entitlement, certification, thiết bị và phân phối được cấp quyền |

**Tên gói thử, hạn mức người thử, thời gian hiệu lực, điều kiện review và chính sách store có thể thay đổi.** Kiểm tra tài liệu đang áp dụng thay vì sao chép các con số cũ từ blog.

### Checklist phân phối một beta build

1. Xác minh artifact thật với build ID và checksum.
2. Ký/đóng gói bằng bộ credential **thích hợp cho kênh QA**, không đưa password vào source.
3. Test cài trên **thiết bị chưa từng có app**.
4. Test **update từ phiên bản trước** trên QA profile có dữ liệu.
5. Kiểm tra người được mời mới có thể truy cập; không phát link công khai ngoài ý định.
6. Cung cấp hướng dẫn cài và gỡ/cập nhật, kèm những giới hạn đã biết.
7. Ghi build nào đã phát đến cohort nào, thời điểm nào.
8. Có nút/kênh để báo “không cài được”, không buộc tester phải vào game mới gửi được lỗi.
9. Khi thay build, giữ quyền truy cập vào artifact cũ/manifest đủ để reproduce.
10. Khi kết thúc thử nghiệm, thu hồi quyền tester và xử lý dữ liệu theo chính sách.

**Không dùng production user data để “test thật” nếu không có quy trình được phép.** Dùng QA accounts, staging backend hoặc phân tách environment rõ, nhất là với thanh toán, cloud save và multiplayer.

## 6. Tuyển người thử: đại diện theo mục tiêu, không chỉ dễ mời

Người trong đội phát triển đã quá quen cách chơi; họ thường bỏ qua những hướng dẫn mà người mới không hiểu. Tuy nhiên, chỉ tuyển người hoàn toàn mới cũng có thể bỏ sót lỗi trên thiết bị hiếm hoặc lối chơi chuyên sâu.

### Phân lớp theo câu hỏi

| Nhóm thử | Giá trị | Lưu ý |
| --- | --- | --- |
| **Developer/QA** | Reproduce nhanh, xác định root cause | Có thiên lệch vì đã biết game |
| **Người mới hoàn toàn** | Kiểm tra onboarding, icon, UI, nhiệm vụ | Không hướng dẫn trước câu trả lời |
| **Người chơi có kinh nghiệm thể loại** | Đánh giá chiều sâu, cân bằng, thao tác | Không đại diện mọi người dùng mới |
| **PC cấu hình thấp** | Phát hiện memory/GPU/loading | Xác minh spec và driver có đủ hỗ trợ |
| **Android/iOS nhiều đời máy** | Phát hiện thermal, permissions, safe area | Không chọn chỉ một flagship |
| **Người dùng thiết bị hỗ trợ accessibility** | Font scaling, điều khiển, tương phản, phụ đề | Tôn trọng nhu cầu và ý kiến chuyên môn |
| **Mạng chập chờn/độ trễ cao** | Multiplayer, Addressables, auth | Test có kiểm soát, không buộc người chơi tiết lộ vị trí |
| **Người dùng nhiều ngôn ngữ** | Translation, layout, RTL/CJK, subtitles | Có người đọc ngôn ngữ thật để xác minh |

### Cách tuyển đủ chủ đích

1. Liệt kê **rủi ro ưu tiên**: startup Android, controller layout, join code, save update, ngôn ngữ.
2. Chọn nhóm thử tương ứng, **ghi số lượng mong muốn và số tham gia thực**.
3. Mời tester với thông tin game còn lỗi, thời gian thử và những dữ liệu sẽ thu.
4. Không áp lực người tham gia chia sẻ dữ liệu sức khỏe, vị trí hay thông tin nhạy cảm để “phân nhóm”.
5. Cho người tham gia đường từ chối/ngừng thử và liên hệ hỗ trợ.
6. Nếu có người chưa thành niên, thực hiện quy trình đồng ý và phân phối phù hợp thị trường/nền tảng.
7. Ghi **self-selection bias**: người chủ động đăng ký beta có thể nhiệt tình/kiên nhẫn hơn người chơi đại trà.
8. Khi phân tích, phân tách cohort nếu nhóm rất khác nhau; không lấy bình quân chung che lỗi của device tier thấp.

Một nhóm **20 người có đúng thiết bị và nhiệm vụ** đôi khi giúp phát hiện vấn đề tốt hơn 200 người không biết phải thử gì. Ngược lại, 20 người không đại diện đủ để đo độ hiếm của crash trên hàng chục cấu hình thiết bị.

## 7. Thiết kế kịch bản kiểm thử: tự do và có hướng dẫn

Để hiểu trải nghiệm người dùng, nên phối hợp hai cách:

- **Task-based test:** đưa mục tiêu rõ, đo người chơi có hoàn thành không.
- **Free-play test:** để người chơi tự khám phá, ghi những hành vi và vấn đề không dự kiến.

### Một buổi playtest tham khảo

```text
00 — Giải thích scope, thông tin/consent, kiểm tra build ID
01 — Mở app lần đầu, không hướng dẫn trước
02 — Tìm nút bắt đầu và hoàn tất tutorial
03 — Chơi một vòng bình thường
04 — Thử tạo/join phiên hai người (nếu game có)
05 — Vào Settings, chỉnh âm lượng/phụ đề
06 — Thoát game; mở lại, thử Continue
07 — Dành thời gian free play theo lựa chọn
08 — Thu phản hồi có cấu trúc + hỏi "vì sao"
09 — Ghi bug blockers, xác nhận có thể liên hệ lại không
```

Đây là **thứ tự nhiệm vụ**, không phải mốc thời gian cố định. Tùy buổi có thể dừng sớm khi game không thể khởi chạy hoặc có nguy cơ mất dữ liệu.

### Phân biệt ba loại quan sát

| Loại | Ví dụ | Cách ghi |
| --- | --- | --- |
| **Observed behavior** | Người thử bấm Settings 3 lần trước khi tìm ra New Game | Video/sổ quan sát với sự cho phép phù hợp |
| **Player interpretation** | “Tôi tưởng biểu tượng này là bản đồ” | Phát biểu gần nghĩa, rõ ngữ cảnh |
| **Researcher inference** | “Icon thiếu affordance” | Giả thuyết cần kiểm chứng tiếp |

Không đổi lời người thử thành kết luận tuyệt đối. Ví dụ “năm tester không thấy nút Ready” là một **phát hiện đáng điều tra**, chưa chứng minh “mọi người dùng đều không thấy”.

## 8. Những đường chơi bắt buộc phải qua trong beta

Ngay cả khi beta ưu tiên feedback UX, **không bỏ qua functional smoke**.

| Nhóm | Test tối thiểu trên Player |
| --- | --- |
| **Startup** | First-run, cold start, warm resume, không có mạng nếu được hỗ trợ |
| **Scene** | Bootstrap → Menu → Tutorial/Gameplay → Result → Menu |
| **Gameplay** | Input, movement, physics, spawn, win/lose, replay |
| **Resources** | Prefab, shader, fonts, audio, Addressables/catalog |
| **Save** | Lưu/đọc, restart, update, file hỏng trên **bản sao QA** |
| **Multiplayer** | Hai identity, join code, disconnect, host leaves, scene/network ready |
| **UI/accessibility** | Font scale, keyboard/gamepad navigation, localization |
| **Performance** | Frame time, memory, load time, thermal trên thiết bị |
| **Distribution** | Cài mới, update, app permissions, signing, launch |
| **Operations** | Beta feedback form, support response, telemetry opt-out |

### Vì sao cần chạy cùng release-like configuration?

Một bug xuất hiện với **IL2CPP, code stripping, Graphics API hoặc shader variants** có thể không xuất hiện trong Editor. Nếu tester dùng Development Build có instrumentation khác Release, phải ghi chính xác chênh lệch. Những lỗi blocker cần **reproduce hoặc xác minh lại trên artifact release-like** trước khi chốt RC.

### Không làm “destructive test” trên save thật

Để thử migration, corrupt file hoặc quota, dùng **QA profile/thiết bị riêng và bản sao save được cho phép**. Không bảo người chơi beta tự xóa `persistentDataPath`, reset cloud save hoặc cố tình tắt nguồn khi ứng dụng đang ghi nếu không có quy trình đảm bảo an toàn và hiểu rõ rủi ro.

## 9. Tổ chức đội ngũ: ai nhận phản hồi và ai quyết định?

Một luồng phản hồi thất bại nếu form nhận được 100 bug nhưng không có người chịu trách nhiệm.

### Ranh giới trách nhiệm

| Vai trò | Chịu trách nhiệm chính |
| --- | --- |
| **Release owner** | Xác định artifact/channel, quyết định tạm dừng rollout, quản lý build provenance |
| **QA lead** | Test brief, coverage matrix, chất lượng bug reports, regression sign-off |
| **Community/support owner** | Thông báo beta, tiếp nhận phản hồi, phản hồi người thử |
| **Gameplay designer** | Hiểu ý nghĩa UX/balance, đề xuất thay đổi và acceptance criteria |
| **Engineer/feature owner** | Reproduce, root cause, fix, unit/integration tests |
| **Data/analytics owner** | Event contract, báo metric có mẫu số và missingness |
| **Privacy/security owner** | Consent/retention/incident handling và quyền truy cập dữ liệu |
| **Build/CI owner** | Build artifact, signing/channel, automated checks và release manifest |

Một dự án nhỏ có thể gộp nhiều vai trò ở một người, nhưng **trách nhiệm phải được ghi rõ**. Bug nghiêm trọng cần một người **quyết định thời hạn và bước xử lý**, không nằm mãi trong chat.

### Chu kỳ beta khả thi

1. **Trước buổi thử:** QA phát build ID, mục tiêu, known issues và hướng dẫn.
2. **Trong buổi thử:** theo dõi sự cố chặn, hỗ trợ cài/đăng nhập, ghi evidence.
3. **Sau buổi thử:** loại duplicate, ẩn dữ liệu nhạy cảm, phân loại bug/feature request/UX finding.
4. **Triage:** owner, severity, priority, phạm vi thiết bị, bước tái hiện.
5. **Fix:** PR/commit và unit/integration tests tương ứng.
6. **Verify:** QA thử build mới, so nguyên nhân cũ và các đường liên quan.
7. **Communicate:** trả lời tester vấn đề đã nhận/xử lý hoặc lý do chưa sửa.
8. **Close stage:** báo coverage, backlog và quyết định vòng sau.

Không xóa phản hồi “không tái hiện được” chỉ vì một developer thử một lần không thấy. Ghi **cannot reproduce yet** và thu thêm dữ kiện phù hợp thay vì đóng sai.

## 10. Thu phản hồi: hỏi đúng, tránh chỉ nhận một điểm số

Một form chỉ có “Chấm game từ 1 đến 5” thiếu ngữ cảnh để sửa lỗi. Nên có phần **cấu trúc** để phân loại và phần **tự do có giới hạn** để người chơi mô tả.

### Bộ câu hỏi thực dụng

| Trường | Câu hỏi/nguyên tắc | Có bắt buộc? |
| --- | --- | --- |
| Build ID / channel | Tự điền từ artifact, cho xem trước | Có để reproduce |
| Loại vấn đề | Bug / performance / UX / accessibility / balance / other | Có |
| Mức ảnh hưởng | Không cản trở / khó dùng / không hoàn thành được / mất tiến trình | Nên có |
| Tình huống | Đang ở scene/chức năng nào? | Nên có, dùng mã scene khi được |
| Steps | Làm thế nào để xảy ra? | Cho phép bỏ trống nếu là cảm nhận chung |
| Expected vs observed | Người thử mong gì, thấy gì? | Quan trọng khi báo bug |
| Frequency | 1/1, 2/5, luôn luôn, chưa rõ | Nên có |
| Nền tảng/thiết bị | Có thể hỏi nhóm thiết bị hoặc tự điền theo policy | Chỉ thu cần thiết |
| Screenshot/video/log | Có giá trị khi đã được người dùng xem và cho phép gửi | Tùy chọn |
| Liên hệ lại | Nếu muốn QA hỏi thêm | Tùy chọn riêng biệt |

### Câu hỏi sau nhiệm vụ

- “Bạn nghĩ mục tiêu tiếp theo là gì?”
- “Bạn có tìm thấy cách chơi cùng bạn trong lần thử đầu tiên không?”
- “Ở bước nào bạn cần ai đó giải thích?”
- “Điều gì khiến bạn muốn chơi lại hoặc dừng?”
- “Nếu được sửa đúng một điều trước bản tiếp theo, bạn chọn gì? Vì sao?”

Tránh hỏi dẫn dắt: “Bạn thấy màn hướng dẫn tuyệt vời chứ?” hoặc “Màu nút có đẹp không?” khi thực ra muốn biết **người dùng có nhận ra hành động chính**.

### Phản hồi có thể chứa dữ liệu cá nhân

Người dùng có thể tự gõ tên, email, đường dẫn máy, nội dung chat, thông tin tài khoản hoặc ảnh có người khác. Dù không tự thu trường PII, **free-text và media vẫn có rủi ro**. Cần thông báo, giới hạn, hướng dẫn xóa dữ liệu nhạy cảm trước khi gửi và chính sách truy cập/lưu giữ.

## 11. Severity không phải priority

**Severity** đo tác hại của lỗi. **Priority** là thứ tự nhóm quyết định xử lý. Hai khái niệm liên quan nhưng không đồng nhất.

| Severity | Minh họa | Hướng xử lý |
| --- | --- | --- |
| **S0 – Critical** | Mất save hàng loạt, lộ credential, app không mở trên target bắt buộc | Dừng rollout/kiểm tra incident ngay |
| **S1 – High** | Crash lặp lại ở gameplay cốt lõi, không vào được trận, mất quyền điều khiển | Ưu tiên rất cao, thường chặn mở rộng beta/RC |
| **S2 – Medium** | UI một ngôn ngữ bị tràn, VFX lỗi, một đường ít dùng không hoạt động | Ưu tiên theo phạm vi và workaround |
| **S3 – Low** | Lỗi mỹ thuật nhỏ không chặn gameplay | Ghi nhận, sửa theo lịch |

Mỗi team cần định nghĩa ngưỡng cụ thể; bảng là ví dụ. **Privacy, accessibility, thanh toán và dữ liệu tiến trình** có thể khiến một lỗi nhỏ về hình thức trở thành vấn đề chặn phát hành tùy sản phẩm.

### Priority chịu ảnh hưởng bởi gì?

1. Severity.
2. **Affected users/sessions** và platform cohort.
3. Có workaround hoặc đường thay thế không.
4. Tính tái hiện, bằng chứng và khả năng kiểm chứng.
5. Feature quan trọng hay tính năng tùy chọn.
6. Chi phí/sự phụ thuộc để sửa và nguy cơ regression.
7. Thời điểm rollout và khả năng rollback.
8. Yêu cầu an toàn/quyền riêng tư/store/platform.

Ví dụ một icon sai màu có thể được sửa ngay nếu chỉ tốn vài phút, nhưng một crash hiếm làm **hỏng save vĩnh viễn** vẫn có mức ưu tiên chặn release dù chỉ xảy ra trên một thiết bị.

### Mẫu bug report

```text
ID: BETA-ISSUE-017
Title: [Android/Closed Beta] Resume game duplicates music
Build ID: beta-02-android-arm64-017
Content revision: R17
Device class/OS: Android mid-tier / OS version
Install state: Update from beta-01 with QA save
Network state: Wi-Fi
Steps:
  1. Start a new game in Arena.
  2. Background app for 20 seconds.
  3. Resume and return to Menu.
Observed: Two background tracks play simultaneously.
Expected: Exactly one music track after resume.
Reproduction: 4/5 attempts.
Impact: Audio distracting; gameplay still possible.
Evidence: Screen recording + sanitized logs.
Privacy: No account token, real player name or save attached.
Owner/Status: Audio engineer / New.
```

Báo cáo cần đủ để một người khác làm lại; không phải dài dòng, cũng không nên đính kèm toàn bộ Player log có thông tin nhạy cảm khi chỉ cần 20 dòng error đã lọc.

## 12. Telemetry, crash reports và playtest notes bổ sung cho nhau

Trong beta có ba nhóm evidence:

| Nhóm | Ví dụ | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Qualitative** | Phỏng vấn, quan sát, feedback form | Hiểu “vì sao” người chơi hành động | Mẫu nhỏ và thiên lệch người quan sát |
| **Analytics/telemetry** | `tutorial_started`, `tutorial_completed`, thời gian tải | Đo “bao nhiêu, ở đâu, khi nào” theo cohort | Thiếu lý do, thiếu event vì offline/consent |
| **Diagnostics** | Managed exception, native crash, ANR, memory snapshot | Tìm sự cố và dấu vết kỹ thuật | Không quan sát mọi crash; có rủi ro dữ liệu nhạy cảm |

**Không gọi `Debug.Log` là crash reporting hoàn chỉnh.** Native crash, OS termination và lỗi trước khi SDK khởi tạo có thể không đến hệ thống. Dùng crash/OS diagnostics phù hợp platform, symbolication theo đúng build ID và data policy.

### Event contract ví dụ

```json
{
  "schema_version": 1,
  "event_name": "tutorial_completed",
  "event_id": "random-event-id",
  "session_id": "random-session-id",
  "build_id": "beta-02-017",
  "channel": "closed_beta",
  "tutorial_version": 2,
  "elapsed_ms": 84250
}
```

Đây là **payload minh họa**, không phải API bắt buộc của Unity Analytics. Dữ liệu không gồm user email/chat/GPS hay raw invitation codes.

### Quy tắc trước khi bật telemetry

- Có **mục đích xác định** và sự minh bạch phù hợp với người thử.
- Kiểm tra cơ sở pháp lý/consent theo loại dữ liệu, độ tuổi, thị trường và nền tảng.
- Với dữ liệu tùy chọn cần consent: **không tự gửi trước khi được phép**, kể cả SDK tự động.
- Có **event schema, build ID, units, sampling policy** và data retention.
- Không sử dụng telemetry client làm nguồn authoritative để cấp thưởng/xếp hạng.
- Có giới hạn queue, batching, retry/backoff và chi phí.
- Có cách ngừng thu, quản lý dữ liệu đã gửi và phân quyền truy cập.
- Dashboard phải báo **số người/phiên được quan sát, tỷ lệ thiếu dữ liệu và độ trễ nhận**.

**Một sự kiện không được ghi nhận không có nghĩa người chơi không thực hiện hành động.** Có thể họ offline, không consent, app crash trước flush hoặc event được instrument sai.

## 13. C# lab A: hiển thị build identity trong bản beta

Một lỗi vận hành thường gặp là tester chụp màn hình từ bản build cũ nhưng ghi “bản mới nhất”. Hãy đưa **build ID và channel** vào một khu vực UI của bản thử, để screenshot/feedback có thể đối chiếu với manifest.

Mẫu dùng **ScriptableObject asset** để lưu build metadata không bí mật và một `MonoBehaviour` hiển thị bằng TextMeshPro. Trong sản phẩm thật, CI nên tạo/cập nhật metadata này từ pipeline và kiểm tra không thể phát hành với giá trị placeholder.

### 13.1. Asset mô tả bản build

Tạo `BetaBuildIdentity.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Beta Build Identity")]
public sealed class BetaBuildIdentity : ScriptableObject
{
    [SerializeField]
    private string buildId = "UNSET";

    [SerializeField]
    private string channel = "internal";

    [SerializeField]
    private string contentRevision = "UNSET";

    [SerializeField]
    private string sourceRevision = "UNSET";

    public string BuildId => buildId;
    public string Channel => channel;
    public string ContentRevision => contentRevision;
    public string SourceRevision => sourceRevision;

    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(buildId) &&
        buildId != "UNSET" &&
        !string.IsNullOrWhiteSpace(contentRevision) &&
        contentRevision != "UNSET";
}
```

ScriptableObject chứa thông tin **có thể công khai cho QA**, không phải secret store. Đừng đưa signing keys, backend admin tokens, private URLs hoặc thông tin người thử vào asset.

### 13.2. Nhãn hiển thị

Tạo `BetaBuildBanner.cs`:

```csharp
using TMPro;
using UnityEngine;

public sealed class BetaBuildBanner : MonoBehaviour
{
    [SerializeField]
    private BetaBuildIdentity identity;

    [SerializeField]
    private TMP_Text buildInfoText;

    private void Start()
    {
        if (buildInfoText == null)
        {
            Debug.LogWarning(
                "[BETA-QA] Build label is not assigned.",
                this);
            return;
        }

        if (identity == null || !identity.IsConfigured)
        {
            buildInfoText.text =
                "QA BUILD METADATA MISSING";

            // Để QA thấy thiếu thông tin; không
            // thay bằng một ID tưởng tượng.
            Debug.LogWarning(
                "[BETA-QA] Invalid build identity.",
                this);
            return;
        }

        buildInfoText.text =
            "Build " + identity.BuildId + "\n" +
            "Channel " + identity.Channel + "\n" +
            "Content " + identity.ContentRevision + "\n" +
            "App " + Application.version;
    }
}
```

### Thực hành

1. Cài TextMeshPro đúng workflow Unity đang dùng.
2. Tạo một `BetaBuildIdentity` asset trong project và gán thông tin do **build pipeline quản lý**.
3. Thêm một panel QA trên menu hoặc settings, đặt `TextMeshProUGUI`.
4. Gắn `BetaBuildBanner` vào GameObject và kéo asset/label trong Inspector.
5. Build hai artifact có build ID khác nhau; cài lần lượt trên QA device.
6. Chụp ảnh build banner và đối chiếu với manifest và checksum.
7. Thử để `buildId = UNSET`: nhãn phải cảnh báo thay vì nhận một giá trị giả.
8. Trước Release production, xác định có giữ “Version/About” nhỏ hay **loại bỏ phần QA overlay**, nhưng vẫn nên có đường đọc version cho hỗ trợ.

**Giới hạn:** script chỉ **hiển thị** metadata được gán; nó không chứng minh CI đã build đúng commit hoặc catalog thực sự tương thích. Release gate phải đối chiếu **artifact checksum, build ID, source revision, content revision và kết quả Player test** từ nguồn build đáng tin.

## 14. C# lab B: bản nháp phản hồi để người chơi tự xem trước

Một UI phản hồi có thể **tự gửi toàn bộ log, tên máy hoặc nội dung người dùng** mà không rõ permission. Với bài học, ta dùng giải pháp bảo thủ: tạo **bản nháp JSON trong bộ nhớ**, cho người thử đọc lại, rồi **chỉ sao chép vào clipboard khi họ chủ động chọn**, để tự gửi qua kênh QA đã công bố.

Mẫu **không có network request, không ghi file, không tự gửi telemetry**. Nhưng text do người dùng nhập vẫn có thể chứa thông tin nhạy cảm; cần hướng dẫn và chính sách xử lý ở kênh người dùng tự gửi.

Tạo `BetaFeedbackDraft.cs`:

```csharp
using System;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

[Serializable]
public sealed class BetaFeedbackRecord
{
    public int schemaVersion = 1;
    public string buildId;
    public string channel;
    public string appVersion;
    public string sceneCode;
    public string category;
    public string description;
    public string clientTimeUtc;
}

public sealed class BetaFeedbackDraft : MonoBehaviour
{
    private static readonly string[] CategoryCodes =
    {
        "bug",
        "performance",
        "usability",
        "accessibility",
        "other"
    };

    [SerializeField]
    private BetaBuildIdentity buildIdentity;

    [SerializeField]
    private TMP_InputField descriptionInput;

    [SerializeField]
    private TMP_Dropdown categoryDropdown;

    [SerializeField]
    private Toggle reviewedAndAgreedToggle;

    [SerializeField]
    private TMP_Text previewText;

    [SerializeField]
    private TMP_Text statusText;

    private string preparedJson;
    private string preparedDescription;
    private int preparedCategoryIndex = -1;

    private void Awake()
    {
        if (previewText != null)
            previewText.richText = false;
    }

    // Gắn vào Button "Xem bản nháp".
    public void PrepareDraft()
    {
        preparedJson = null;
        preparedDescription = null;
        preparedCategoryIndex = -1;

        // Một bản nháp mới phải được xem/xác nhận lại.
        if (reviewedAndAgreedToggle != null)
            reviewedAndAgreedToggle.isOn = false;

        if (previewText != null)
            previewText.text = string.Empty;

        if (buildIdentity == null ||
            !buildIdentity.IsConfigured ||
            descriptionInput == null ||
            categoryDropdown == null)
        {
            ShowStatus("Thiếu cấu hình bản thử hoặc form.");
            return;
        }

        string description =
            descriptionInput.text.Trim();

        if (description.Length == 0 ||
            description.Length > 1200)
        {
            ShowStatus(
                "Mô tả phải dài 1–1200 ký tự UTF-16.");
            return;
        }

        int index = categoryDropdown.value;

        if (index < 0 ||
            index >= CategoryCodes.Length)
        {
            ShowStatus("Danh mục phản hồi không hợp lệ.");
            return;
        }

        var record = new BetaFeedbackRecord
        {
            buildId = buildIdentity.BuildId,
            channel = buildIdentity.Channel,
            appVersion = Application.version,
            sceneCode =
                SceneManager.GetActiveScene().name,
            category = CategoryCodes[index],
            description = description,
            clientTimeUtc =
                DateTime.UtcNow.ToString("O")
        };

        preparedJson = JsonUtility.ToJson(record, true);
        preparedDescription = descriptionInput.text;
        preparedCategoryIndex = index;

        if (previewText != null)
            previewText.text = preparedJson;

        ShowStatus(
            "Kiểm tra bản nháp, xóa thông tin " +
            "nhạy cảm trước khi chọn Sao chép.");
    }

    // Gắn vào Button "Sao chép sau khi xác nhận".
    public void CopyReviewedDraft()
    {
        if (string.IsNullOrEmpty(preparedJson) ||
            reviewedAndAgreedToggle == null ||
            !reviewedAndAgreedToggle.isOn)
        {
            ShowStatus(
                "Hãy xem bản nháp và xác nhận trước.");
            return;
        }

        // Ngăn copy bản nháp đã cũ nếu người dùng
        // thay mô tả/danh mục sau lần xem trước.
        if (descriptionInput == null ||
            categoryDropdown == null ||
            descriptionInput.text !=
                preparedDescription ||
            categoryDropdown.value !=
                preparedCategoryIndex)
        {
            ShowStatus(
                "Nội dung đã đổi. Hãy xem lại bản nháp.");
            return;
        }

        // Chỉ sao chép khi người thử bấm nút.
        // Clipboard có thể không được hỗ trợ
        // hoặc hành xử khác trên một số platform.
        GUIUtility.systemCopyBuffer = preparedJson;

        ShowStatus(
            "Đã sao chép. Hãy tự gửi qua kênh " +
            "QA chính thức; ứng dụng không tự gửi.");
    }

    private void ShowStatus(string message)
    {
        if (statusText != null)
            statusText.text = message;
    }
}
```

### Kết nối UI

1. Trên scene beta, thêm ô `TMP_InputField` cho mô tả.
2. Thêm `TMP_Dropdown` với đúng **5 lựa chọn theo thứ tự** tương ứng `CategoryCodes`; nhãn người dùng có thể bản địa hóa, mã nội bộ không đổi.
3. Thêm `Toggle` cho xác nhận: “Tôi đã xem và loại bỏ thông tin nhạy cảm; tôi muốn tự chia sẻ bản nháp”.
4. Thêm hai nút gọi `PrepareDraft()` và `CopyReviewedDraft()`.
5. Hiển thị preview trong TMP_Text với rich text tắt để không diễn giải chuỗi người dùng thành style tags.
6. Thử mô tả rỗng, trên 1.200 UTF-16 code units, đổi nội dung sau preview và không tick xác nhận.
7. Kiểm tra clipboard trên **platform thực**; nếu không hỗ trợ, cung cấp đường xuất/copy thủ công phù hợp.
8. Không đưa người dùng tới một form web hoặc endpoint chưa được cung cấp chính sách dữ liệu và bảo vệ.

### Giới hạn quan trọng

- `string.Length`/`description.Length` đếm **UTF-16 code units**, không phải số grapheme người dùng nhìn thấy; giới hạn minh họa nhằm khống chế kích thước, không phải chuẩn đếm Unicode hoàn chỉnh.
- Script **không tự phát hiện/loại PII** trong free text; người thử và quy trình hỗ trợ phải kiểm tra dữ liệu.
- Clipboard không phải kho lưu bảo mật, có thể được app khác đọc tùy OS/policy. **Không sao chép token, password, save của người thật hoặc dữ liệu người khác**.
- `clientTimeUtc` là thời gian đồng hồ thiết bị, có thể sai; nếu gửi lên backend, nên có received timestamp phía server.
- `sceneCode` dùng tên Unity scene cho QA; nếu project tạo scene name từ dữ liệu người dùng, phải thay bằng allowlisted code.
- Một người bấm Copy chưa có nghĩa kênh QA đã nhận dữ liệu. Cần phân biệt **draft prepared / copied / submitted / received / triaged**.
- Không tích hợp phần này vào production nếu chưa có data policy, accessibility/UI review và bài test phù hợp.

## 15. Triage phản hồi thành quyết định sửa và phát hành

Sau vòng test, đội ngũ có thể nhận:

- 60 form phản hồi, trong đó 15 báo cùng một lỗi.
- 20 lời phàn nàn “game khó”, nhưng ở những bước khác nhau.
- Một native crash chỉ xuất hiện ở thiết bị được hỗ trợ có RAM thấp.
- Một yêu cầu tính năng mới rất hấp dẫn nhưng nằm ngoài scope beta.

Không nên biến mỗi form thành một task riêng rồi chọn theo số phiếu mà không phân loại.

### Pipeline xử lý

```text
Feedback / crash / QA finding
          │
          ▼
Sanitize + remove secrets / PII
          │
          ▼
Match build ID + platform + affected feature
          │
          ▼
Deduplicate / link related reports
          │
          ▼
Classify: bug / UX / perf / balance / request
          │
          ▼
Reproduce or investigate with evidence
          │
          ▼
Severity + frequency + owner + priority
          │
          ▼
Fix or explicit decision to defer
          │
          ▼
Verification on new Player build + regression
          │
          ▼
Communicate status to tester
```

### Trạng thái ticket hữu ích

`New → Triaged → In Progress → Ready for QA → Verified → Closed`.

Có thể thêm `Needs More Info`, `Cannot Reproduce Yet`, `Duplicate` hoặc `Deferred with Reason`. Một issue không nên bị đóng vì “bạn tester không biết chơi” khi nguyên nhân có thể là UI onboarding khó hiểu.

### Ví dụ loại trùng

Ba tester báo “màn đen sau khi bấm Start” nhưng:

- Tester A: trên Android, AR camera permission bị từ chối.
- Tester B: trên PC, scene `Gameplay` bị thiếu trong build.
- Tester C: màn đen kéo dài 5 giây vì shader warm-up.

Cùng triệu chứng không có nghĩa cùng bug. Khi deduplicate, xét **build, target, bước tái hiện, stack/error code và root cause**, không chỉ tiêu đề phản hồi.

## 16. Theo dõi một đợt beta mà không bóp méo số liệu

Các chỉ số hữu ích có thể gồm:

| Chỉ số | Đơn vị và mẫu số | Bẫy thường gặp |
| --- | --- | --- |
| Invitation acceptance | Người nhận lời / người được mời | Không biết lời mời có tới đúng người không |
| Install rate | Tester cài / tester được mời hoặc đã nhận lời | Phải nêu rõ mẫu số |
| Activation rate | Tester khởi chạy / tester được mời | App crash trước telemetry có thể bị bỏ sót |
| Tutorial completion | Tester hoàn tất / tester bắt đầu, cùng cohort | Người vào muộn chưa kịp hoàn tất |
| Task success | Tester hoàn thành nhiệm vụ / tester đã thử nhiệm vụ | Bị ảnh hưởng bởi mức trợ giúp |
| Feedback participation | Tester đã gửi / tester có cơ hội gửi | Nhóm tự chọn tham gia có thiên lệch |
| Observed crash impact | Tester hoặc sessions có crash / population quan sát được | OS kill và crash trước SDK init có thể mất |
| p95 startup time | Đo trên đúng phân khúc thiết bị/điều kiện | Không lấy trung bình p95 thành p95 tổng |
| p95 gameplay frame time | ms/frame, cần sample count và thiết bị | Không dùng chỉ FPS trung bình |
| Defect escape | Defects xuất hiện sau phát hành / nhóm xác định | Định nghĩa classification/window nhất quán |
| Triage lead time | Từ received đến triaged | Phân biệt giờ làm việc và giờ lịch |
| Verified fix rate | Lỗi được QA xác minh / lỗi được sửa trong kỳ | Không tính “developer says fixed” như Verified |

### Bộ số liệu giả định để thực hành

Trong một vòng **closed beta**:

- **240 người** được mời, tất cả là tester distinct theo danh sách QA được quản lý phù hợp.
- **180 người** cài được game.
- **150 người** mở game ít nhất một lần.
- **120 người** bắt đầu tutorial.
- **96 người** hoàn tất tutorial trong cửa sổ quan sát.
- **45 người** tự gửi ít nhất một feedback.
- Trong 150 người đã mở game mà hệ báo cáo có thể quan sát, **9 người được ghi nhận gặp ít nhất một crash**.

#### Tỷ lệ cài từ người được mời

\[
180/240\times100\%=75\%
\]

#### Tỷ lệ vào game từ người được mời

\[
150/240\times100\%=62{,}5\%
\]

Nếu chỉ xét những người cài, tỷ lệ mở game là:

\[
150/180\times100\%\approx83{,}33\%
\]

**62,5% và 83,33% đều có thể đúng**, nhưng chúng trả lời hai câu hỏi khác nhau vì mẫu số khác.

#### Tỷ lệ hoàn tất tutorial trong nhóm bắt đầu

\[
96/120\times100\%=80\%
\]

Không được chia 96 cho 240 rồi gọi đó là tutorial completion rate của **những người đã bắt đầu tutorial**.

#### Tỷ lệ người có phản hồi trong nhóm đã mở game

\[
45/150\times100\%=30\%
\]

30% không phản ánh tỷ lệ hài lòng, vì người thấy lỗi có thể chủ động gửi phản hồi nhiều hơn.

#### Tỷ lệ người không có crash được ghi nhận trong nhóm quan sát

\[
(150-9)/150\times100\%=94\%
\]

Cụm từ quan trọng là **“không có crash được ghi nhận”**; không thể kết luận chắc chắn 94% người chơi thực sự không gặp crash. Những người offline, không consent, bị kill trước khi SDK kịp ghi hoặc thiếu symbols có thể khiến dữ liệu không đầy đủ.

### Phân tích phải có cohort và bất định

Để so hai bản build, cần bảo đảm:

1. Số liệu cùng **định nghĩa event/task**.
2. Cohort cùng điều kiện hoặc có điều chỉnh phù hợp.
3. Thời gian quan sát đủ để hoàn thành nhiệm vụ.
4. Không lẫn attempts với distinct testers/sessions.
5. Không bỏ qua telemetry opt-out và offline upload loss.
6. Các crash và lỗi phân phối trước lần mở đầu cũng được lưu ở hệ hỗ trợ/QA khi phù hợp.
7. Không suy quan hệ nhân quả từ một tuần trước/sau release nếu không có thiết kế kiểm chứng.

## 17. Quyền riêng tư, bảo mật và phản hồi có trách nhiệm

Beta thường dùng người chơi thật ở môi trường chưa hoàn chỉnh. Điều đó **không miễn trừ** yêu cầu về quyền riêng tư, bảo mật và minh bạch.

### Quy tắc tối thiểu

- Cho tester biết **trò chơi là bản thử, có thể lỗi và dữ liệu tiến trình có thể chịu ảnh hưởng** theo chính sách.
- Công bố rõ **loại dữ liệu, mục đích, bên nhận, thời hạn giữ, lựa chọn từ chối/rút lại** phù hợp điều kiện.
- Với analytics không thiết yếu cần consent: không tự thu/truyền trước khi có lựa chọn hợp lệ.
- Không mặc định thu toàn bộ game chat, microphone, màn hình, save files, account tokens hay hardware identifiers.
- Chỉ yêu cầu screenshot/video/log sau khi có **sự đồng ý cần thiết và hướng dẫn xóa thông tin riêng tư**.
- Lưu bug reports với quyền truy cập theo vai trò, retention/delete process và audit nếu phù hợp.
- Nếu tester tự nguyện gửi email liên hệ, dùng nó chỉ cho mục đích đã thông báo, tách khỏi analytics khi không cần.
- Không nhúng service admin credentials, store signing passwords hoặc access tokens vào Player build.
- Có kênh báo vấn đề **security/privacy nghiêm trọng** và quy trình phản ứng ưu tiên, không công khai bug chứa secrets.
- Với trẻ em hoặc thị trường có yêu cầu bổ sung, sử dụng quy trình phù hợp trước khi tuyển và thu dữ liệu.

### Nếu phát hiện một log chứa token

Không đăng nguyên log lên issue công khai. Cần **giới hạn phân phối, xóa/redact bản sao có thể, thông báo người phụ trách security và rotate/revoke credential** theo quy trình. Không cho rằng hash log hoặc xóa một message trong chat có nghĩa token đã an toàn.

### Beta NDA và nội dung người dùng tạo

Có thể có thỏa thuận bảo mật với tester trong một số chương trình, nhưng nó không thay **phần giải thích dữ liệu và quyền riêng tư**. Với game có multiplayer/chat, thu logs hoặc video gameplay có thể bao gồm nội dung của **người chơi khác**; nên thiết kế quyền/consent và tối thiểu hóa phù hợp.

## 18. Mở rộng beta, tạm dừng và rollback

Một số vấn đề chỉ xuất hiện khi số người thử tăng, nhưng mở rộng beta không phải mục tiêu bằng mọi giá.

### Nhịp mở rộng tham khảo

1. **Internal:** hoàn thành smoke và blocker checklist.
2. **Closed beta nhỏ:** kiểm tra UX, crash và tính đúng đắn trên từng target bắt buộc.
3. **Closed beta lớn hơn:** tăng độ phủ device, locale, network và hành vi.
4. **Public/open beta (nếu phù hợp):** kiểm tra onboarding/support/distribution và khả năng backend ở quy mô mới.
5. **RC:** cố định tính năng, chỉ thay đổi có kiểm soát; release gate trên artifact cuối.
6. **Staged rollout:** nếu kênh hỗ trợ, mở theo cohort/cấp độ đã định và giám sát.
7. **Production:** monitoring, hỗ trợ, hotfix và backup/rollback.

### Khi nào phải HOLD?

Ví dụ những điều kiện chặn:

- Mất save/mất giao dịch đã commit.
- Một nền tảng bắt buộc **không thể khởi động hoặc hoàn tất vòng chơi**.
- Crash blocker có tác động lớn hoặc đang tăng nhanh.
- Rò rỉ secret, thu dữ liệu không đúng policy, nguy cơ an toàn.
- Multiplayer/session service lỗi khiến người dùng không vào game mà không có fallback.
- Asset catalog/bundle update không tương thích Player.
- Khả năng rollback/recovery chưa được xác minh với thay đổi save schema quan trọng.

Một số mức threshold (ví dụ p95 frame time, crash-free sessions, startup time) phải do nhóm định nghĩa theo **thiết bị mục tiêu, refresh rate và game design**, không áp một con số cố định cho mọi game.

### Rollback không phải chỉ cài lại binary cũ

Nếu bản mới đã:

- **Migrate save** sang schema mới;
- Cập nhật **remote Addressables catalog**;
- Thay đổi **backend data/schema**;
- Ghi trạng thái multiplayer/cloud theo protocol mới;

thì Player cũ có thể không đọc được dữ liệu mới. Cần chiến lược **forward/backward compatibility, backups, feature flags và release sequencing**. Có khi phải dùng **hotfix forward** thay vì rollback binary.

**Không đưa rollback ra production chưa kiểm thử**. Trước mỗi beta/RC có thay đổi dữ liệu, hãy chạy **update và recovery tests trên QA save**.

## 19. Ma trận kiểm thử nội bộ/beta: BETA-01 đến BETA-26

Mỗi ca cần build ID, platform, tester cohort, kết quả **PASS / FAIL / BLOCKED / NOT RUN** và bằng chứng. Không biến “đã gửi lời mời” thành “đã thử thành công”.

| Mã | Nội dung kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| **BETA-01** | Phát hành đúng artifact/manifest | Build ID, revision, checksum khớp |
| **BETA-02** | Tester cài mới trên thiết bị hỗ trợ | Cài và mở được đúng channel |
| **BETA-03** | Tester update từ build cũ | Không mất tiến trình QA, đúng signing/app ID |
| **BETA-04** | First-run/cold start/warm resume | Không blocker; thời gian có số đo |
| **BETA-05** | Bootstrap → Menu → Tutorial/Gameplay | Scene đúng và input hoạt động |
| **BETA-06** | Hoàn thành một vòng chơi + Result | State và reward commit đúng |
| **BETA-07** | Save/Continue sau restart | QA save restore đúng |
| **BETA-08** | Save migration từ bản cũ | Không mất hoặc corrupt dữ liệu QA |
| **BETA-09** | Offline/mất mạng trong loading | Timeout, retry hoặc fallback rõ |
| **BETA-10** | Addressables/catalog tương thích build | Không missing key/bundle/dependency |
| **BETA-11** | Graphics/audio/font trên target | Không shader hồng, glyph lỗi, audio mất |
| **BETA-12** | Device tier thấp và 20–30 phút chơi | Frame time, thermal, memory có bằng chứng |
| **BETA-13** | Multiplayer 2 người qua network thật nếu có | Join, disconnect và game readiness đúng |
| **BETA-14** | Tutorial không có hỗ trợ của moderator | Đo task success và vấn đề UX |
| **BETA-15** | Người mới/đã chơi/nhóm thiết bị khác nhau | Coverage theo mục tiêu, không gộp mù |
| **BETA-16** | Accessibility/font scale/gamepad navigation | Các thao tác cốt lõi dùng được |
| **BETA-17** | Form feedback còn hoạt động khi game lỗi | Có kênh hỗ trợ ngoài ứng dụng |
| **BETA-18** | Build ID tự điền trong feedback | Không nhầm artifact/locale/channel |
| **BETA-19** | Form từ chối text rỗng/quá dài | Giới hạn và thông báo rõ |
| **BETA-20** | Không tự gửi text khi chưa consent | Privacy gate/SDK auto collection đúng |
| **BETA-21** | Lỗi S0/S1 phát hiện và triage | Có owner, escalation và quyết định HOLD |
| **BETA-22** | Duplicate reports khác nguyên nhân | Không gộp sai symptom thành một bug |
| **BETA-23** | Fix verification trên build mới | Repro cũ fail/behavior mới PASS, regression đạt |
| **BETA-24** | Telemetry cohort/sampling/event contract | Mẫu số và missingness được báo |
| **BETA-25** | Rollback/hotfix với content/save update | Recovery khả thi theo policy đã thử |
| **BETA-26** | RC final artifact và release gate | Không thay code/content sau PASS mà chưa retest |

**Không chấm BETA-12/13/20/25/26 PASS chỉ vì đọc code hoặc một screenshot.** Những ca liên quan device, backend, consent, migration và release cần evidence thực; khi thiếu môi trường, ghi **BLOCKED** hoặc **NOT RUN**.

### Biên bản cuối một vòng beta

Nên có: mục tiêu, build IDs/channels, số người mời/cài/mở, coverage thiết bị, số task hoàn thành, bug theo severity, tỷ lệ crash được quan sát và giới hạn, top UX findings, tình trạng consent/thu thập, các bản fix đã verify, risks còn mở, quyết định **go/hold/next beta** với owner.

## 20. Troubleshooting: các vấn đề vận hành beta thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Bước xử lý |
| --- | --- | --- |
| Tester không cài được build | Sai signing/profile/store access/OS version | Xác minh kênh và thông báo cài đặt |
| Tester báo “bản mới” nhưng ảnh cũ | Cache/link cũ, không có build ID | Xác minh banner và checksum |
| Game chạy trên Editor nhưng crash beta | IL2CPP/stripping/native plugin/graphics | Reproduce Player, đọc crash diagnostics |
| Một số người không thấy content | Catalog/Addressables cache revision lệch | Ghi Player/content versions, test clean/update |
| Feedback rất ít dù người thử nhiều | Form khó tìm, lỗi gửi, người thử không biết nhiệm vụ | Kiểm tra funnel đến form, hướng dẫn rõ |
| Người thử chỉ nói “lag” | Không có scene/build/device context | Hỏi bước, điều kiện; đo Profiler trên device |
| Bug nhiều nhưng không sửa kịp | Không triage, duplicate, scope không rõ | Group root cause, severity, owner và cutoff |
| Crash dashboard không thấy lỗi được báo | Report không được gửi, crash sớm, không consent | Kiểm tra coverage, OS crash logs theo policy |
| Bản beta có FPS tốt nhưng RC giật | Khác render/backend/quality/flags | So manifest và profile trên target |
| Tỷ lệ completion thay đổi bất thường | Event contract đổi, cohort khác, data loss | Kiểm tra definition và mẫu số |
| Một user gửi 20 lần lỗi giống nhau | Duplicate retries hoặc liên tục tái hiện | Đếm affected users/sessions riêng raw reports |
| Video/log làm lộ account info | Không có redaction/access control | Hạn chế quyền, redact, xử lý incident |
| Update beta làm mất save | Migration/signing/app ID hoặc storage path sai | HOLD, bảo vệ QA sample, kiểm tra rollback |
| Tester bị khóa ở màn đăng nhập | Backend staging/Authentication quota/outage | Triage dịch vụ và fallback |
| Người thử phàn nàn không nhận phản hồi | Không có support owner/status update | Gửi ack và cập nhật có căn cứ |
| Merge fix rồi bug vẫn xuất hiện | Chưa build mới, cache cũ hoặc fix chưa verify | Gắn commit/build ID, thực hiện regression |
| Public beta quá tải backend | Capacity/quota/load chưa chuẩn bị | Tạm dừng rollout, rate limits, scale policy |
| Rollback cũ làm hỏng data mới | Save/backend schema không tương thích ngược | Recovery plan, hotfix forward khi cần |

Đường chẩn đoán hiệu quả là: **đúng artifact? → cài/permission? → scene/assets? → logic? → network/backend? → telemetry/feedback capture?**. Đừng sửa gameplay khi vấn đề thực nằm ở link phân phối cũ hoặc content revision không khớp.

## 21. Bài tập tình huống và đáp án tự đối chiếu

### Bối cảnh

Một nhóm phát triển game co-op trong **GAME_UNITY** chuẩn bị closed beta thứ hai, có:

- Scene Bootstrap, MainMenu, Tutorial, Arena, Result.
- Player build Windows và Android, Addressables catalog được version.
- Chơi hai người qua Multiplayer Services Sessions/Relay theo cấu hình dự án.
- Save local checkpoint, Settings và một số dữ liệu cloud theo tài khoản QA.
- Form phản hồi trong game và kênh báo lỗi khi app không mở.
- Một số tester dùng màn hình nhỏ và thiết bị cấu hình thấp.

Dữ liệu giả định một đợt thử:

| Giai đoạn | Người thử distinct |
| --- | ---: |
| Được mời | 240 |
| Cài được bản thử | 180 |
| Mở game ít nhất một lần | 150 |
| Bắt đầu tutorial | 120 |
| Hoàn tất tutorial | 96 |
| Gửi ít nhất một feedback | 45 |
| Được ghi nhận gặp ít nhất một crash (trong 150 người mở game) | 9 |

Nhóm phát hiện ba vấn đề:

- **Vấn đề A:** Ở Android cấu hình thấp, một số phiên mất tiến trình sau khi update từ beta-01.
- **Vấn đề B:** Khi host rời trận, guest nhìn spinner không kết thúc.
- **Vấn đề C:** Màu nút Settings chưa nhất quán với giao diện còn lại.

Dữ liệu có giới hạn: crash reporting không bao phủ mọi process kill, một số tester không đồng ý analytics, và các tester tự chọn tham gia.

### Yêu cầu

1. Lập **test brief** cho closed beta với ít nhất ba câu hỏi có thể trả lời.
2. Lập build manifest và chỉ ra dữ liệu không được đưa vào file manifest.
3. Chọn phân nhóm tester để đánh giá Android cấu hình thấp, chơi hai người, onboarding và accessibility.
4. Đề xuất smoke checklist trước khi mời tester mới.
5. Tính tỷ lệ cài từ người được mời.
6. Tính tỷ lệ mở game từ người được mời và từ người đã cài; phân biệt ý nghĩa hai kết quả.
7. Tính tỷ lệ hoàn tất tutorial từ số đã bắt đầu.
8. Tính tỷ lệ người có gửi feedback trong số đã mở game.
9. Tính tỷ lệ **không ghi nhận crash** trong nhóm 150 người mở game, kèm giới hạn.
10. Phân loại severity/priority tương đối cho A/B/C; xác định lỗi nào có thể chặn rollout.
11. Viết mẫu bug report cho vấn đề B, có steps và build ID.
12. Đề xuất cơ chế xác nhận đúng Addressables catalog khi rollout beta-02.
13. Áp dụng `BetaBuildBanner` để tester báo chính xác build; thử metadata thiếu.
14. Áp dụng `BetaFeedbackDraft`: input rỗng, input dài, đổi text sau preview, copy khi chưa xác nhận và copy khi đã xác nhận.
15. Giải thích vì sao feedback form không thể thay thế crash diagnostics.
16. Thiết kế kế hoạch verify sau khi sửa A/B, rồi cân nhắc mở rộng beta hoặc giữ nguyên cohort.
17. Chọn 15 ca từ BETA-01–BETA-26, ghi evidence cần có; ca không thể thử phải ghi BLOCKED/NOT RUN.

### Đáp án tự đối chiếu

**A. Tỷ lệ cài đặt**

\[
\frac{180}{240}\times100\%=75\%
\]

Mẫu số là tất cả người được mời.

**B. Tỷ lệ mở game**

Từ toàn bộ người được mời:

\[
\frac{150}{240}\times100\%=62{,}5\%
\]

Từ người đã cài:

\[
\frac{150}{180}\times100\%\approx83{,}33\%
\]

Không dùng hai kết quả thay nhau. Tỷ lệ 83,33% phù hợp khi nghiên cứu **đã cài rồi có mở hay không**; 62,5% phù hợp khi nghiên cứu **từ lời mời đến có chạy game**.

**C. Tutorial completion rate**

\[
\frac{96}{120}\times100\%=80\%
\]

Giả định 120 và 96 là **distinct testers cùng cohort/cửa sổ**, không cộng số lần thử lại.

**D. Feedback participation trong nhóm đã mở**

\[
\frac{45}{150}\times100\%=30\%
\]

Đây không phải 30% người chơi hài lòng hoặc không hài lòng; người tự gửi feedback không phải mẫu ngẫu nhiên.

**E. Người không có crash được ghi nhận**

\[
\frac{150-9}{150}\times100\%=94\%
\]

Chỉ có thể diễn giải trong phạm vi **những người có dữ liệu quan sát đủ theo giả định**. Không thể gọi là “94% users chắc chắn crash-free” nếu logging bị thiếu, không consent hoặc ứng dụng chết trước khi gửi.

**F. Severity và rollout**

- **A – mất save khi update:** thường là **S0/S1 hoặc blocker** tùy phạm vi, cần HOLD rollout trên target/đường update chịu ảnh hưởng; bảo vệ bản sao QA save để reproduce.
- **B – guest spinner vô hạn:** thường **S1/high** nếu multiplayer là vòng chơi chính; cần timeout, xử lý host-disconnect và một đường quay menu, sau đó verify 2 Player instances.
- **C – màu nút không đồng nhất:** thường **S3/low** nếu không gây accessibility/contrast failure; có thể deferred với owner và lý do.

Không để nhiều phiếu góp ý về C làm lu mờ A; **mức ảnh hưởng và nguy cơ dữ liệu** quan trọng hơn số phiếu đơn thuần.

**G. Bug report cho B cần gì?**

Build/channel/content revision, hai danh tính/thiết bị QA riêng, ai host, bước tạo/join, thời điểm host rời, trạng thái guest quan sát, expected timeout/fallback, tần suất và log đã lọc. Không đính kèm mã tham gia hoặc access token.

**H. Sau khi sửa A/B thì làm gì?**

Tạo **build mới với ID mới**, bảo đảm content revision tương thích; test A qua update từ beta-01 với bản sao save QA, test B bằng hai thiết bị/instances qua Internet và host disconnect, sau đó chạy regression cho gameplay/save/network và kiểm tra hiệu năng. Chỉ mở rộng beta khi **release gate của cohort mục tiêu** đạt.

## 22. Ghi nhớ

- **Internal QA, closed beta, open beta và RC có mục tiêu khác nhau**; mỗi vòng cần entry/exit criteria và owner.
- **Test brief phải có câu hỏi đo được, đối tượng, kịch bản và bằng chứng**, không chỉ form “thích hay không”.
- **Build ID + revision + channel + content catalog** là điều kiện đầu tiên để tái hiện lỗi.
- **Tuyển tester theo rủi ro cần quan sát**: người mới, thiết bị thấp, multiplayer, locale và accessibility.
- **Kết hợp task-based và free play** để thấy cả lỗi dự kiến lẫn trải nghiệm không ngờ tới.
- **Feedback form phải có cấu trúc**, nhưng free text, screenshot và logs vẫn có thể chứa thông tin riêng tư.
- **Severity và priority khác nhau**; mất save/security và crash cốt lõi có thể chặn mở rộng beta dù ít người báo.
- **Telemetry, crash diagnostics và qualitative feedback bổ sung nhau**, không thay thế nhau hoặc cho phép suy kết luận vượt dữ liệu.
- **Tạo bản nháp/hiển thị build metadata không đồng nghĩa đã gửi dữ liệu**; phải định nghĩa rõ trạng thái submitted/received/triaged.
- **Triage cần ownership và regression verify**; “fixed in code” chưa phải “verified on Player”.
- **Các tỷ lệ phải nêu đúng mẫu số** và lưu ý self-selection, consent, offline và crash-report coverage.
- **Rollback cần xét cả Player, save schema, content catalog và backend**, không chỉ thay binary.
- **Không sửa artifact đã QA PASS rồi giữ nguyên build ID**; build mới cần evidence mới.
- **Go/hold/rollback là quyết định có trách nhiệm** dựa trên target, severity, coverage và kênh phân phối.

Câu hỏi cần trả lời trước khi mời thêm người chơi beta trong **GAME_UNITY** là: **“Chúng ta muốn học điều gì, có thể chứng minh người thử chạy đúng bản không, họ có cách gửi phản hồi an toàn không, và ai sẽ sửa/xác minh những vấn đề làm game không thể chơi hoặc mất dữ liệu?”** Khi quy trình trả lời được bốn điều đó, mỗi vòng thử nghiệm sẽ tạo kiến thức thực dụng giúp game tiến gần hơn tới bản phát hành ổn định trên thiết bị đích.
