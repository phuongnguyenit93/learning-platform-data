# Chuẩn bị bộ hồ sơ phát hành và dashboard theo dõi chất lượng

Một bản ứng dụng được build thành công vẫn còn nhiều câu hỏi trước khi đến tay người dùng:
đó có phải binary đã kiểm thử, dữ liệu cũ có nâng cấp được, quyền truy cập có đúng mô tả,
và đội vận hành sẽ biết bằng cách nào nếu người dùng không lưu được ghi chú?
Bài thực hành này biến những câu hỏi ấy thành một bộ hồ sơ có thể kiểm chứng
và một dashboard giúp quyết định tiếp tục, giữ nguyên hay dừng mở rộng phát hành.

Dự án xuyên suốt là **FieldLog**, ứng dụng Android và iOS cho phép ghi chú,
đính kèm ảnh, lưu ngoại tuyến rồi đồng bộ khi điều kiện cho phép.
Bài không triển khai lại database migration hoặc so sánh framework.
Kết quả của các công việc đó trở thành đầu vào có định danh trong hồ sơ phát hành.
Trọng tâm ở đây là chuỗi **bằng chứng → quyết định → phân phối → quan sát → xử lý**.

**Mọi ID, số đo, dashboard, kế hoạch chạy thử và kết quả tình huống trong bài đều tổng hợp.**
Không có AAB, archive iOS, store submission hoặc lượt chạy trên thiết bị thật được tạo ở đây.
Code và SQL là mẫu thiết kế cần tích hợp, kiểm tra phiên bản và thực thi trong dự án riêng.
Trạng thái mặc định của các ca kiểm thử là **NOT_RUN**; một bảng kỳ vọng không phải báo cáo PASS.
Các ngưỡng vận hành mang nhãn FieldLog là lựa chọn giả định của sản phẩm,
không phải chuẩn chất lượng chung hay ngưỡng bắt buộc của Apple và Google.

## 1. Kết quả người học cần tạo

Sau bài này, người học cần giải thích được vì sao một release candidate đủ hoặc chưa đủ bằng chứng.
Người khác phải truy được từ một ô dashboard về cohort, cửa sổ dữ liệu và build cụ thể,
rồi từ build về test reports, cấu hình, source revision và người chịu trách nhiệm.
Một quyết định dừng phát hành phải dẫn đến thao tác có thể thực hiện và một tiêu chí hồi phục.

Bộ sản phẩm thực hành gồm:

1. Hồ sơ ứng viên phát hành cho Android và iOS với inventory, manifest và lịch sử quyết định.
2. Ma trận điều kiện chặn phát hành, evidence links, trường hợp ngoại lệ và người xác minh.
3. Từ điển metric cùng quy tắc mẫu số, cửa sổ, khử trùng lặp và dữ liệu đến muộn.
4. Dashboard có phân tầng release, platform, OS, thiết bị và trạng thái nguồn dữ liệu.
5. Kế hoạch mở rộng phân phối, cảnh báo và runbook cho lỗi ứng dụng hoặc lỗi quan sát.
6. Báo cáo diễn giải fixture và bài tập với phép tính có thể kiểm tra lại.

Đánh giá không dựa vào số biểu đồ hay độ đẹp của ảnh chụp.
Một biểu đồ crash bằng không nhưng nguồn đã ngừng gửi dữ liệu là bằng chứng yếu.
Một dashboard chỉ có một bảng nhỏ nhưng ghi đúng mẫu số, độ trễ và hành động
có thể giúp đội ra quyết định tốt hơn.

## 2. Phạm vi FieldLog và những điều không được đánh đổi

Release giả định **R24** cập nhật tính năng đính kèm ảnh và thay đổi schema cục bộ.
Android và iOS có pipeline, mã build và lịch phân phối riêng.
Hai nền tảng dùng chung yêu cầu nghiệp vụ nhưng không được ép vào cùng một bộ đếm kỹ thuật.
Một nền tảng có thể HOLD trong khi nền tảng còn lại tiếp tục nếu không có phụ thuộc chung gây rủi ro.

| Yêu cầu | Bằng chứng trước phát hành | Tín hiệu sau phát hành |
|---|---|---|
| Lưu note ngoại tuyến bền vững | Commit/relaunch test với fixture synthetic | Local-save outcome và phản hồi mất dữ liệu |
| Đồng bộ không tạo note trùng | Lost-ACK/retry integration report | Logical operation receipt và backlog |
| Không lộ dữ liệu giữa tài khoản | Account-switch, callback trễ, backend authorization | Báo cáo sự cố và kiểm tra invariant có kiểm soát |
| Nâng cấp không phá dữ liệu cũ | Migration/upgrade reports từ mọi schema hỗ trợ | Migration outcome theo source schema |
| Quyền ảnh/camera đúng hành vi | Deny, revoke, cancel, process death tests | Outcome category của luồng ảnh |
| Người dùng tiếp cận được tác vụ chính | TalkBack/VoiceOver, chữ lớn, navigation evidence | Feedback đã phân loại và hỗ trợ tái hiện |
| Crash có thể điều tra | Mapping/symbol association và test thiết kế | Tỷ lệ symbolication và issue clusters |

Không cho phép điểm trung bình cao bù cho lỗi mất dữ liệu hoặc lộ dữ liệu.
Một test critical BLOCKED là khoảng trống bằng chứng, không phải PASS tạm thời.
Nếu một lỗi chỉ ảnh hưởng một source schema cũ, không được xóa schema đó khỏi báo cáo
sau khi đã cam kết hỗ trợ người dùng ở phiên bản ấy.

Các nội dung migration chi tiết được học trong [bài database và migration](practice-projects-005.md).
Hồ sơ ở đây cần nhận report, fixture hash, source/target schema và recovery limitations từ bài đó.
Quyết định kiến trúc được học trong [bài bảo vệ native hay đa nền tảng](practice-projects-016.md).
Dashboard phát hành theo dõi phiên bản được chọn; nó không tự chứng minh framework nào ưu việt.

## 3. Phân biệt candidate, release và quan sát thực tế

**Candidate** là tập artifact cùng cấu hình được đề nghị phân phối.
**Release record** là bản ghi quyết định đưa candidate vào một kênh và phạm vi người dùng.
**Observation** là dữ liệu phát sinh từ một bản cài với môi trường và hành vi cụ thể.
Ba đối tượng liên quan nhưng không thể thay thế nhau.

```text
Source revision + locked dependencies + build configuration
                        |
                        v
              Candidate R24-RC2
               /              \
       Android artifact     iOS archive/build
               |              |
       Track/distribution   Store distribution
               \              /
                Installed app instances
                        |
       Runtime config + account state + backend revision
                        |
             Version-attributed observations
```

Nếu đổi endpoint hoặc bật feature flag sau kiểm thử, binary có thể giữ nguyên hash
nhưng hành vi phân phối đã khác. Hồ sơ phải có revision của runtime configuration.
Nếu rebuild cùng commit, không mặc nhiên coi đó là cùng candidate:
compiler, dependency resolution, resource generation hoặc signing input có thể khác.
Tạo candidate mới và nối lịch sử bằng trường `supersedes`, không ghi đè evidence cũ.

Một `releaseId` như R24 không đủ phân biệt mọi binary.
Dashboard cần khóa nền tảng và build, chẳng hạn `android:2402` hoặc `ios:2402`.
Hai chuỗi build giống nhau trên hai nền tảng vẫn là hai đối tượng riêng.
Cùng marketing version `2.4.0` có thể chứa RC1 và RC2 nên không dùng một mình để join logs.

## 4. Danh tính artifact và provenance

Một manifest tốt trả lời bốn câu: cái gì được tạo, từ đâu, bằng công cụ nào,
và bằng chứng nào áp dụng cho đúng cái đó.
Hash giúp nhận biết bytes; hash không chứng minh chất lượng, quyền sở hữu hay tính an toàn.
Một hash của file giả vẫn là hash hợp lệ về định dạng.

| Nhóm trường | Android | iOS |
|---|---|---|
| App identity | application ID, variant, versionName/versionCode | Bundle ID, version/build, targets |
| Source | commit, dependency locks, submodule revisions | commit, package locks, target revisions |
| Toolchain | JDK, Gradle/AGP, SDK/NDK khi dùng | Xcode, SDK, Swift/compiler options |
| Artifact | Upload AAB hash, artifact ID | Archive/build ID và hash inventory |
| Distribution | Track, store processing/release record | TestFlight/App Store build record |
| Signing | Certificate fingerprints và key references | Team/profile/certificate references, entitlements |
| Configuration | Endpoint class, flag revision, log level | Endpoint class, flag revision, log level |
| Diagnostics | Mapping/native symbols references | dSYM UUID inventory cho app/extension/framework |

Chỉ ghi tham chiếu kho bí mật hoặc fingerprint công khai phù hợp.
Không đưa private key, mật khẩu keystore, signing credentials hay token store vào manifest.
Người review chất lượng thường cần biết danh tính chứng chỉ và quyền kiểm tra,
không cần có khả năng ký một bản ứng dụng tùy ý.

Với Play App Signing, upload key và app signing key có vai trò khác nhau.
Hồ sơ phải phân biệt chứng chỉ của vật tải lên và chứng chỉ của bản cài phân phối,
đặc biệt khi tích hợp dịch vụ kiểm certificate fingerprint.
Xem [Android — Sign your app](https://developer.android.com/studio/publish/app-signing).

Không đòi hash AAB bằng hash APK được cài trên thiết bị.
Store có quá trình xử lý và tạo gói phù hợp thiết bị; cần lưu quan hệ phân phối,
versionCode, certificate identity và store record để nối artifact với bản cài.
Kiểm smoke qua kênh phân phối là một evidence riêng, không sửa hash cho chúng trông giống nhau.

## 5. Manifest hồ sơ phát hành minh họa

Mẫu dưới đây là schema học tập, không phải cấu hình CI có thể chạy nguyên vẹn.
Các placeholder bắt buộc chưa điền khiến hồ sơ thực tế ở trạng thái INCOMPLETE.
`isSynthetic` giúp tránh sao chép ví dụ thành chứng nhận phát hành thật.

```yaml
schemaVersion: 1
isSynthetic: true
project: FieldLog
releaseId: R24
candidateId: R24-RC2
supersedes: R24-RC1
source:
  commit: TO_BE_CAPTURED
  dependencyLockDigest: TO_BE_CALCULATED
  buildConfigurationRevision: CONFIG-R24-2
runtime:
  environmentClass: production
  backendContractRevision: API-7
  featureFlagSnapshot: FLAGS-18
  schemaTarget: 4
platforms:
  android:
    applicationId: example.fieldlog
    versionName: 2.4.0
    versionCode: 2402
    uploadArtifact: ART-A-2402
    uploadSha256: TO_BE_CALCULATED
    signingCertificateReference: CERT-A-REFERENCE
    distributionRecord: STORE-A-TO_BE_CAPTURED
    mappingReference: MAP-A-2402
  ios:
    bundleId: example.fieldlog
    version: 2.4.0
    build: "2402"
    archiveReference: ART-I-2402
    archiveInventoryDigest: TO_BE_CALCULATED
    distributionRecord: STORE-I-TO_BE_CAPTURED
    entitlementsReference: ENT-I-2402
    symbolInventoryReference: SYM-I-2402
evidence:
  functional: REPORT-FUNC-RC2
  migration: REPORT-UPGRADE-RC2
  privacy: REVIEW-PRIVACY-RC2
  accessibility: REPORT-A11Y-RC2
  storeSmoke: NOT_RUN
operations:
  metricDictionaryRevision: METRIC-3
  dashboardRevision: DASH-8
  alertPolicyRevision: ALERT-5
  runbookRevision: OPS-4
  rolloutPlanRevision: PLAN-6
decision:
  state: HOLD
  reason: "Synthetic example; real artifact evidence absent"
  owner: ROLE-RELEASE-OWNER
  recordedAtUtc: TO_BE_CAPTURED
actualExecution: NOT_RUN
```

Không dùng tên tệp “latest-report.html” như định danh bất biến.
Một link thay nội dung mỗi lần CI chạy có thể khiến quyết định cũ trỏ sang kết quả mới.
Lưu run ID và digest, đồng thời phân quyền đọc artifact theo người cần sử dụng.
Manifest có thể trỏ đến index riêng tư; dashboard tổng hợp không phải công khai mọi log.

## 6. Inventory của bộ hồ sơ

Mỗi dòng inventory có `artifactId`, loại, producer, thời điểm, candidate scope,
trạng thái, digest khi phù hợp, nơi lưu và retention class.
Evidence không phải file nào cũng hash được trực tiếp như AAB:
một dashboard snapshot cần query revision, nguồn, thời gian chụp và cửa sổ dữ liệu.

| Mã hồ sơ | Nội dung | Điều cần kiểm khi nhận |
|---|---|---|
| PK01 | Candidate manifest | Mọi platform/build/config liên kết đúng |
| PK02 | Binary/archive inventory | Artifact tồn tại, digest và quyền truy cập đúng |
| PK03 | Signing/entitlements review | Không nhầm app, team, environment hoặc target |
| PK04 | Functional test reports | Exact candidate, device matrix và actual outcomes |
| PK05 | Upgrade/migration reports | Source schemas đầy đủ, preservation và recovery |
| PK06 | Privacy/SDK inventory | Thu thập thực tế khớp lời khai và cấu hình |
| PK07 | Accessibility evidence | Core tasks, screen reader và chữ lớn có scope |
| PK08 | Store metadata/reviewer notes | Nội dung chính xác, account hỗ trợ hoạt động |
| PK09 | Symbols/mapping inventory | Khớp binary tương ứng, tra cứu được |
| PK10 | Dashboard/alert validation | Data dictionary, fixture calculations, freshness |
| PK11 | Rollout/runbooks | Điều kiện chuyển bước, owner và thao tác xác minh |
| PK12 | Decision and exceptions | Ai quyết định, dựa vào gì, hiệu lực đến khi nào |

Một packet có đủ 12 folder nhưng chứa placeholder vẫn chưa đủ điều kiện.
Đánh giá tính sử dụng được: người trực có tìm được symbol cho build đang lỗi không,
người hỗ trợ có đọc được recovery limitation không,
và reviewer có xác định được test nào chưa chạy trên thiết bị không?

## 7. Cơ chế trạng thái bằng chứng

Dùng trạng thái ổn định và định nghĩa trước khi đếm tỷ lệ hoàn thành.
Không dùng cùng từ “xong” cho đã thiết kế test, đã chạy test và đã khắc phục lỗi.

| Trạng thái | Nghĩa | Có được tính là actual PASS? |
|---|---|---|
| DESIGNED | Có expected và kế hoạch, chưa thực thi | Không |
| NOT_RUN | Chưa có lượt chạy hợp lệ | Không |
| BLOCKED | Có điều kiện ngăn thực thi, cần owner gỡ | Không |
| PASS | Lượt chạy hợp lệ đạt oracle đã chốt | Có, chỉ trong scope đã chạy |
| FAIL | Lượt chạy hợp lệ vi phạm oracle | Không |
| INVALID | Thiết lập sai hoặc evidence không dùng được | Không |
| NOT_APPLICABLE | Ngoài scope theo lý do được duyệt | Không nằm trong planned applicable |
| EXPIRED | Evidence không còn áp dụng sau thay đổi liên quan | Không |

Sau khi sửa code, FAIL cũ không đổi thành PASS.
Tạo run mới liên kết issue và candidate mới; giữ run cũ để giải thích quyết định trước.
Sau khi đổi SDK ảnh, report quyền ảnh có thể EXPIRED dù source UI không đổi.
Release owner cần dependency map: thay đổi nào làm evidence nào phải xác minh lại.

## 8. Điều kiện chặn phát hành và phạm vi bằng chứng

Gate phải trả lời được bằng một phép kiểm, không chỉ một cảm nhận như “app có vẻ ổn”.
Đặt gate trước khi xem số liệu để tránh đổi chuẩn theo áp lực ngày phát hành.
Nếu chấp nhận một ngoại lệ, ghi riêng người chấp nhận rủi ro và thời hạn;
không đổi outcome của test từ FAIL thành PASS.

| Gate | Điều kiện FieldLog giả định | Khi thiếu hoặc vi phạm |
|---|---|---|
| G01 — Danh tính | Artifact/config đã kiểm trùng candidate đề nghị | HOLD và sửa provenance |
| G02 — An toàn dữ liệu | Không còn critical loss, duplicate effect hoặc owner leak | NO-GO cho scope ảnh hưởng |
| G03 — Upgrade | Mọi source schema hỗ trợ có evidence hợp lệ | HOLD/NO-GO theo failure |
| G04 — Core tasks | Mandatory functional và accessibility cases đã chạy, không critical fail | HOLD khi BLOCKED, NO-GO khi fail |
| G05 — Privacy | Runtime/SDK behavior khớp review và nội dung khai báo | HOLD đến khi xác minh |
| G06 — Điều tra lỗi | Mapping/symbol association và truy cập đã kiểm | HOLD theo policy dự án |
| G07 — Quan sát | Dictionary, pipeline, dashboard và alert routing có evidence | HOLD nếu không đủ quan sát |
| G08 — Vận hành | Owner, cửa sổ quan sát, mitigation và recovery rõ | HOLD trước phân phối |

Đây là policy bài học. Với ứng dụng thật, đội phải định nghĩa mức bắt buộc theo rủi ro,
đặc biệt cho tác vụ thanh toán, sức khỏe hoặc dữ liệu nhạy cảm.
Không sao chép ngưỡng hay quyết định trong bài thành quy định chung.

### 8.1. Gate còn hiệu lực hay đã hết hiệu lực?

Mỗi evidence khai báo áp dụng cho `candidateId`, platform/build, config revision,
backend contract, test fixture và device/OS scope.
Một test repository trên Android không phủ nhận lỗi Share Extension iOS.
Một test với database rỗng không đủ cho người nâng cấp từ schema v1.
Một report ở staging không tự chứng minh endpoint production đã cấu hình đúng.

Quy tắc hết hiệu lực có thể là:

- Đổi binary làm artifact-level smoke và symbol association phải xác minh lại.
- Đổi schema làm upgrade evidence liên quan phải chạy lại trên candidate mới.
- Đổi SDK telemetry làm privacy review và telemetry smoke phải cập nhật.
- Đổi remote flag làm các đường đi được bật mới cần evidence theo revision flag.
- Đổi store listing không làm unit test hết hiệu lực, nhưng cần metadata review mới.

Không bắt mọi thay đổi đều chạy lại mọi thứ một cách máy móc.
Dependency map phải giải thích phạm vi cần retest, đồng thời không bỏ qua tác động gián tiếp.
Nếu chưa biết phạm vi, ghi uncertainty và xác minh trước khi quyết định GO.

## 9. Tập hợp báo cáo kiểm thử từ các nhóm

Mỗi nhóm gửi report theo cùng một contract tối thiểu.
Release coordinator không cần copy toàn bộ log vào một tài liệu dài;
cần index đủ để kiểm tính phù hợp và truy bằng chứng gốc.
Report thiếu candidate identity không thể được ghép chỉ vì tên branch giống nhau.

```text
Evidence ID: REPORT-UPGRADE-RC2
Candidate/platform/build: R24-RC2 / android / 2402
Scope: source schemas 1, 2, 3 -> target 4
Fixture references: FIX-V1, FIX-V2, FIX-V3
Expected: IDs, ownership, attachments and pending operations preserved
Execution environment: TO_BE_CAPTURED
Run IDs and raw artifacts: TO_BE_CAPTURED
Actual outcomes: NOT_RUN
Excluded cases: NONE_DECLARED
Known limitations: physical-device storage-pressure path not executed
Producer: ROLE-PERSISTENCE
Verifier: ROLE-QA
```

Khi áp dụng thật, `NOT_RUN` và placeholder không được giữ trong report dùng để thông qua gate.
Cần ghi cả FAILED, BLOCKED và INVALID runs liên quan,
không chỉ các lần chạy cuối cùng đã xanh.
Run mới có thể đóng một issue khi evidence đủ, nhưng lịch sử lỗi vẫn cần được giữ.

### 9.1. Coverage khác pass rate

Giả định một tập nghiệm thu riêng có **40 planned applicable cases**:
**37 PASS, 1 FAIL, 1 BLOCKED, 1 NOT_RUN**.
Executed là **38**, coverage **38/40 = 95%**,
pass among executed **37/38 ≈ 97,37%**,
và pass among planned **37/40 = 92,5%**.
Ba số trả lời ba câu hỏi khác nhau; không tùy ý chọn số đẹp nhất làm “độ sẵn sàng”.

Nếu FAIL thuộc owner isolation, tỷ lệ 97,37% không tạo quyền phát hành.
Nếu BLOCKED là screen-reader core task trong supported scope,
không đổi thành NOT_APPLICABLE để coverage tăng.
Tập 40 ca ở ví dụ này độc lập với ma trận test designs ở phần sau.

### 9.2. Evidence thừa cũng có thể gây hiểu sai

Một report 2.000 unit tests xanh không bao phủ tất cả hành vi nền, quyền và signing.
Tổ chức index theo invariant và trigger chứ không theo số lượng file log.
Mỗi critical requirement cần ít nhất một oracle có thể phát hiện đúng loại lỗi liên quan,
và cần loại môi trường phù hợp khi lỗi phụ thuộc hệ điều hành hoặc thiết bị.

## 10. Store metadata, tài khoản review và hỗ trợ

Store metadata là một phần hành vi phát hành vì nó định hình kỳ vọng người dùng.
FieldLog không được mô tả “đồng bộ nền ngay lập tức trong mọi điều kiện”
nếu việc chạy nền phụ thuộc scheduler và điều kiện hệ điều hành.
Ảnh chụp phải tương ứng tính năng có trong candidate và không chứa dữ liệu người thật.

| Hạng mục | Câu hỏi review cụ thể |
|---|---|
| Tên và mô tả | Có hứa chức năng chưa bật hoặc unsupported devices không? |
| Release notes | Có giải thích thay đổi người dùng nhìn thấy, hạn chế và cách hỗ trợ không? |
| Screenshots | Đúng UI/language, dữ liệu giả, không lộ account hoặc token? |
| Permission purpose | Có giải thích đúng dữ liệu được truy cập và tác vụ cần quyền không? |
| Privacy links | URL hoạt động, nội dung phản ánh SDK/cấu hình phát hành? |
| Support links | Người dùng báo lỗi mà không phải gửi toàn bộ database riêng tư? |
| Reviewer instructions | Đường đăng nhập, dữ liệu demo, thao tác offline và luồng cần kiểm? |
| Review account | Quyền tối thiểu, không dùng tài khoản production thật hoặc admin? |
| Backend availability | Môi trường review và endpoint dự kiến hoạt động trong thời gian review? |
| Localizations | Nội dung tiếng Việt không mâu thuẫn bản ngôn ngữ khác? |

Bài không cố định mọi yêu cầu store hiện hành.
Trước một submission thật, người phụ trách phải kiểm checklist trong store console
và tài liệu chính thức áp dụng cho account, loại app và thị trường của mình.
Hồ sơ lưu ngày đối chiếu và revision review; không suy từ một submission cũ đã được duyệt.

### 10.1. Ví dụ release note sản phẩm

```text
FieldLog 2.4.0 — nội dung minh họa
- Thêm lựa chọn ảnh để đính kèm vào ghi chú.
- Cải thiện thông báo trạng thái khi ghi chú chờ đồng bộ.
- Giữ ghi chú đã lưu trên thiết bị khi kết nối bị gián đoạn.
Nếu gặp lỗi, mở Trợ giúp và gửi mã chẩn đoán đã được ẩn dữ liệu cá nhân.
```

Không viết release note như danh sách commit chứa class names, build IDs và SQL.
Người dùng cần hiểu tác động với tác vụ của họ.
Ngược lại, reviewer notes nội bộ cần đủ kỹ thuật để tìm được luồng khó thấy,
chẳng hạn cần tạo note offline rồi reconnect mới thấy trạng thái pending chuyển thành synced.

## 11. Privacy review cho cả ứng dụng và SDK

Telemetry phục vụ chất lượng vẫn là dữ liệu cần được thiết kế có chủ đích.
Bắt đầu từ câu hỏi vận hành, rồi chọn trường ít nhạy cảm nhất đủ trả lời câu hỏi ấy.
Không mặc định gửi note body, tên ảnh, đường dẫn cục bộ hoặc account email
chỉ vì SDK cho phép thêm custom attributes.

Apple yêu cầu mô tả thực hành dữ liệu của ứng dụng, bao gồm code đối tác bên thứ ba
được tích hợp. SDK thêm mới hoặc cấu hình SDK thay đổi có thể làm hồ sơ cần cập nhật.
Xem [Apple — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/).

| Nhu cầu quan sát | Trường phù hợp trong ví dụ | Trường nên loại khỏi telemetry chất lượng |
|---|---|---|
| Tìm build lỗi | platform, build ID, config revision | Access token, signing secret |
| Tìm migration failure | source/target schema, error category | Database rows hoặc SQL có values |
| Đếm local-save outcome | Opaque operation ID, result, duration bucket | Note title/body, nội dung clipboard |
| Tìm ảnh lỗi | MIME category, size bucket, failure code | Ảnh raw, EXIF vị trí, tên file người dùng |
| Phân tích cohort | OS major, device tier đã định nghĩa | Fingerprint thiết bị tự xây |
| Điều tra request | Correlation ID ngẫu nhiên, error category | Authorization header, full URL có PII |

Opaque ID không tự làm dữ liệu vô danh.
Nếu vẫn join được về một người hoặc thiết bị, cần xử lý theo classification tương ứng.
Chỉ giữ granular events trong thời gian có mục đích;
quyền xem raw diagnostics khác quyền xem dashboard aggregate.

### 11.1. Review một SDK theo hành vi thực tế

Ghi SDK/version, chức năng đang bật, dữ liệu nó thu thập, destination,
retention/deletion support và consent/configuration prerequisites nếu áp dụng.
Đối chiếu cấu hình app với inventory thay vì chỉ đọc quảng cáo vendor.
Kiểm request/log trong môi trường synthetic có kiểm soát để phát hiện trường ngoài allowlist.
Nếu không xác định được dữ liệu SDK gửi, ghi BLOCKED cho review liên quan.

Một crash report có thể chứa breadcrumbs hoặc message do app tự thêm.
Redact ngay ở nguồn khi có thể, rồi kiểm lại ở ingestion.
Redaction phía server giúp giảm lan truyền nhưng không thay được việc tránh gửi dữ liệu nhạy cảm.
Không yêu cầu support gửi nguyên file dữ liệu người dùng để chứng minh một lỗi đã xảy ra.

## 12. Mapping, native symbols và dSYM

Dashboard cho biết lỗi tăng; symbols giúp tìm vị trí gây lỗi.
Inventory phải nối diagnostics artifact với binary cụ thể,
không chỉ theo marketing version hoặc thời điểm tạo file.
Nếu rebuild RC2, symbols của RC1 có thể không dùng được dù mã nguồn khác ít.

Trên iOS, binary và dSYM liên kết bằng build UUID.
Giữ inventory cho app chính, extension và framework liên quan,
rồi kiểm UUID và đường dẫn truy cập khi chuẩn bị packet.
Xem [Apple — Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information).

```text
Diagnostic artifact inventory — minh họa, chưa có binary thật
ART-A-2402 -> mapping reference MAP-A-2402
ART-A-2402 -> native symbols reference NATIVE-A-2402, if applicable
ART-I-2402 -> main app UUID TO_BE_CAPTURED -> DSYM-I-MAIN-2402
ART-I-2402 -> share extension UUID TO_BE_CAPTURED -> DSYM-I-SHARE-2402
Verification run -> NOT_RUN
Access check -> NOT_RUN
```

Một file tên `app.dSYM.zip` không chứng minh nó khớp build đang phát hành.
Một upload task CI xanh không chứng minh dịch vụ crash đã nhận và dùng được file.
Thiết kế test chẩn đoán trong kênh thử nghiệm, kiểm stack trace được khôi phục đúng,
và lưu run ID cùng thời điểm upload/processing.
Không cố ý gây crash trên người dùng production để tạo evidence.

### 12.1. Metric về khả năng điều tra

Theo dõi **symbolicated eligible reports / eligible reports** với định nghĩa rõ.
“Eligible” phải loại các report ngoài scope hoặc chưa qua thời gian processing đã công bố,
nhưng không được loại report thiếu symbols chỉ để đạt tỷ lệ đẹp.
Nếu 80 report thuộc build hỗ trợ, 60 symbolicated và 20 thiếu symbols,
tỷ lệ là **75%**, không phải 100% trên 60 report có sẵn tên hàm.

Missing symbols thường là incident của khả năng quan sát,
không tự chứng minh app không crash hoặc lỗi ít nghiêm trọng.
Nếu crash tăng đồng thời symbols thiếu, xử lý cả rủi ro ứng dụng lẫn luồng diagnostics.

## 13. Quyết định GO, HOLD và NO-GO

**GO** chỉ có nghĩa được phép sang bước phân phối đã xác định,
không phải chứng nhận mọi người dùng sẽ không gặp lỗi.
**HOLD** dùng khi cần chờ bằng chứng hoặc điều kiện quan sát.
**NO-GO** dùng khi candidate vi phạm gate cần sửa hoặc thay scope có kiểm soát.
Mỗi quyết định có platform scope, thời điểm, evidence snapshot và người chịu trách nhiệm.

```text
Decision ID: DEC-R24-A-02
Scope: Android build 2402, first staged expansion only
State: HOLD
Evidence snapshot: PACK-R24-RC2-REV3
Unresolved item: production-channel smoke NOT_RUN
Required next evidence: install/update, login, save and sync smoke through track
Decision owner: ROLE-RELEASE-OWNER
Next review condition: required evidence available and verified
Synthetic example: true
```

Không ghi “QA đã đồng ý” nếu không có identity, scope và thời điểm review.
Không dùng deadline thay bằng chứng; deadline chỉ giúp ưu tiên việc gỡ blocker.
Nếu ngoại lệ được cho phép, quyết định ghi điều kiện, mức ảnh hưởng, biện pháp giảm nhẹ,
người nhận rủi ro và ngày hết hiệu lực. Critical data loss/owner leak vẫn không được bỏ qua
trong policy FieldLog của bài thực hành này.

## 14. Từ điển metric là hợp đồng của dashboard

Tên metric ngắn như “crash rate” thường giấu nhiều giả định.
Một bên chia số crashes cho sessions, bên khác đếm người dùng có ít nhất một crash mỗi ngày.
Hai giá trị khác nhau có thể đều đúng theo định nghĩa riêng.
Vì vậy dashboard phải hiển thị source và semantic revision bên cạnh tên.

Mỗi metric trong FieldLog cần tối thiểu:

| Thuộc tính | Ví dụ ý nghĩa |
|---|---|
| metricId/revision | `observed_crash_free_session.v1` |
| Câu hỏi | Bao nhiêu session quan sát được không có crash được ghi nhận? |
| Numerator | Distinct eligible sessions không có crash đã nối được |
| Denominator | Distinct eligible observed sessions trong cùng cohort/window |
| Event/record source | Session ledger và crash ingestion cụ thể |
| Time basis | Session start time, fixed UTC window |
| Dedup key | Source, platform, build, session ID |
| Eligibility | Production config, supported builds, consent/policy đúng scope |
| Maturity | Chờ cửa sổ đến muộn và crash processing theo policy |
| Dimensions | Platform/build/config/OS major/device tier |
| Missing behavior | UNKNOWN khi nguồn mất; không tự fill 0 |
| Owner/action | Mobile reliability; HOLD expansion khi đủ điều kiện cảnh báo |

Nếu metric đổi từ session-based sang user-day-based, tăng revision và ghi chú đường biểu đồ.
Không nối hai semantics thành một đường liên tục rồi diễn giải là cải thiện chất lượng.
Nếu thay SDK làm coverage thay đổi, đánh dấu ngày chuyển và xem lại baseline.

### 14.1. Bốn loại mẫu số thường bị trộn

**Session** là đơn vị tương tác do một nguồn định nghĩa.
**Installation** là một bản cài được quan sát, có thể mất danh tính sau cài lại.
**User-day** là đơn vị người dùng hoặc thiết bị hoạt động trong một ngày theo source cụ thể.
**Logical operation** là ý định nghiệp vụ ổn định qua nhiều network attempts.

Một người có thể có nhiều thiết bị, mỗi thiết bị nhiều sessions,
mỗi session nhiều save operations, mỗi operation nhiều attempts.
Không có ánh xạ một-một mặc định giữa các đơn vị này.
Không đổi nhãn `observed_installations` thành “người dùng duy nhất” nếu chưa có identity semantics phù hợp.

### 14.2. Android vitals khác custom session dashboard

Android vitals dùng dữ liệu hệ thống trong phạm vi thu thập của Google Play,
và các issue rates có thể dùng daily active users thay vì sessions.
Nguồn và độ bao phủ có thể khác SDK của ứng dụng.
Do đó không lấy chênh lệch hai nguồn làm bằng chứng một bên tính sai.
Xem [Android — Android vitals](https://developer.android.com/google/play/vitals).

Trong bài, metric session tự định nghĩa luôn mang tiền tố **observed**.
Nó mô tả mẫu đã quan sát, không tự nhận là user-perceived crash rate của Play.
Panel Android vitals giữ riêng source label, reporting interval và định nghĩa chính thức.
Panel iOS không được đặt nhãn ANR chỉ để hai cột Android/iOS trông đối xứng.

## 15. Metric chất lượng cho FieldLog

Tập metric nên bao phủ kết quả người dùng, độ ổn định và chất lượng quan sát.
Không có một số duy nhất tổng hợp mọi rủi ro.
Mất dữ liệu có thể không tạo crash; server trả 200 có thể chưa làm note hiện đúng owner.
Vì vậy crash-free tốt không thay được kiểm chứng tác vụ lưu và đồng bộ.

| Metric FieldLog | Tử số / mẫu số | Giới hạn diễn giải |
|---|---|---|
| Observed crash-free sessions | Sessions không có crash nối được / eligible sessions | Có thể bỏ sót trước SDK init hoặc crash đến muộn |
| Local-save success | Operations có durable local commit / matured eligible save operations | Không chứng minh sync đã xong |
| Eligible sync completed within budget | Logical ops ACKED trong budget / matured eligible sync ops | Chỉ tính khi điều kiện eligibility được đáp ứng |
| Migration completed | Completed upgrades / matured eligible upgrade attempts | Cần source schema và incomplete riêng |
| Launch-to-usable p95 | Quantile trên valid samples theo platform/device tier | Coverage và sampling có thể thiên lệch |
| Oldest eligible pending age | Tuổi operation eligible còn pending lâu nhất | Không dùng tuổi mọi offline operations để báo backend lỗi |
| New-build observed adoption | Installations thấy build mới / active installations thấy được | Không bằng store rollout percentage |
| Telemetry invalid fraction | Rejected schema records / received candidate records | Chất lượng pipeline, không phải product failure rate |
| Diagnostic symbolication | Symbolicated eligible reports / eligible reports | Thiếu report hoặc processing delay cần ghi riêng |

Một operation chưa đủ thời gian chờ budget không nằm trong matured denominator.
Nhưng nó vẫn phải xuất hiện trong bucket PENDING_IMMATURE,
tránh để người xem tưởng mọi operation đã hoàn tất.
Nếu quá deadline mà không có terminal record, phân loại UNKNOWN_TIMEOUT hoặc failure theo contract,
không âm thầm loại khỏi mẫu số.

### 15.1. Local save: thành công khi nào?

Trong FieldLog, `save_requested` sinh một opaque operation ID.
`local_commit_succeeded` chỉ phát sau khi dữ liệu và metadata cần thiết đã commit bền vững.
Nhấn nút Save, hiển thị toast hoặc enqueue một coroutine chưa đủ làm thành công.
Nếu process chết trước khi gửi telemetry, quan sát có thể thiếu dù dữ liệu đã commit.
Do đó event result cần cơ chế reconcile từ local operation ledger khi app hoạt động lại.

```text
save_requested
    -> durable local transaction
        -> local_commit_succeeded
        -> telemetry queued separately
    -> local_commit_failed(category)

Không có terminal quan sát được sau maturity deadline:
    -> unknown outcome, cần reconciliation hoặc điều tra
```

Telemetry queue không được làm rollback note đã lưu chỉ vì mạng metrics không hoạt động.
Tính đúng của sản phẩm và khả năng quan sát là hai luồng cần phối hợp,
nhưng telemetry outage không được biến thành yêu cầu online để lưu ngoại tuyến.

### 15.2. Sync: attempts khác logical outcomes

Giả định 300 logical operations sinh 420 requests do retry.
Nếu 294 operations ACKED, 3 failed và 3 unknown,
logical completion là **294/300 = 98%**, không phải 294/420.
Request success ratio vẫn hữu ích cho hạ tầng nhưng là metric khác.
Một backend receipt theo stable operation ID giúp phân biệt lost ACK với duplicate effect.

Định nghĩa eligibility rõ: app có quyền tiếp tục operation, owner/session còn hợp lệ,
backend contract tương thích và điều kiện mạng đã đạt theo policy đo.
Không gọi ghi chú offline trong vùng mất sóng là lỗi backend chỉ vì chưa sync sau hai phút.
Đồng thời đừng loại mọi operation chậm thành “offline” nếu không có evidence connectivity.

## 16. Cohort, thời gian và dữ liệu đến muộn

Mỗi panel phải cho biết **event window**, **ingestion cutoff** và **last successful refresh**.
Event xảy ra lúc 10:00 nhưng chỉ được upload lúc 14:00 sau offline
thuộc event window 10:00 nếu đó là time basis đã chọn.
Thời điểm backend nhận nó phục vụ freshness và pipeline latency, không thay event time tùy ý.

```text
Window W1: [2026-12-16T00:00:00Z, 2026-12-17T00:00:00Z)
Initial query cutoff: 2026-12-17T00:15:00Z
Maturity policy: late arrivals accepted for 48h in this exercise
Finalized snapshot: no earlier than 2026-12-19T00:00:00Z
Display timezone: Asia/Ho_Chi_Minh (UTC+07:00)
Metric revision: METRIC-3
Synthetic schedule: true
```

Khoảng `[start,end)` nhận start và loại end để tránh đếm trùng ở ranh giới ngày.
UTC dùng để join; giao diện có thể hiển thị giờ Việt Nam nhưng phải ghi timezone.
Không dùng một ngày calendar local của store ghép với một ngày UTC custom
mà coi đó là cùng population chính xác.

### 16.1. Không tin tuyệt đối đồng hồ thiết bị

Wall clock thiết bị có thể lệch hoặc bị người dùng đổi.
Duration nên dùng monotonic clock trong cùng process/measurement scope khi phù hợp.
Event cần `clientOccurredAt`, `serverReceivedAt` và cờ chất lượng thời gian.
Nếu clock skew vượt giới hạn policy, đưa record vào bucket time-untrusted,
không tự ép vào giờ hiện tại rồi tuyên bố latency bằng không.

Một operation kéo qua restart cần persisted timing semantics được thiết kế,
không lấy hai monotonic timestamps từ hai boot sessions để trừ nhau.
Với bài học này, budget được xác định theo ledger có server/client reconciliation rõ;
code mẫu không giả định mọi timestamp client có thể so trực tiếp.

### 16.2. Freshness, completeness và availability

**Freshness**: dữ liệu mới nhất đã cập nhật đến đâu.
**Completeness**: dự kiến có bao nhiêu, hiện đã nhận được bao nhiêu theo contract.
**Availability**: nguồn/query có đang hoạt động và truy cập được không.
Một nguồn có refresh mới nhưng mất một platform vẫn có completeness kém.
Một query trả nhanh từ cache có thể available nhưng stale.

| Trạng thái panel | Cách hiển thị | Hành động |
|---|---|---|
| HEALTHY_DATA | Giá trị, denominator, window, refresh | Dùng theo policy |
| INSUFFICIENT_SAMPLE | Giá trị thăm dò hoặc dấu “—”, sample count | Chờ/thu thêm, không tự mở rộng |
| STALE | Giá trị cuối kèm thời gian và cảnh báo | HOLD quyết định phụ thuộc nguồn |
| PARTIAL | Coverage thiếu và cohort ảnh hưởng | Điều tra, không gộp thành toàn bộ |
| UNKNOWN | Không tính được vì nguồn/semantics thiếu | Không thay bằng 0 |
| ZERO_OBSERVED | Có denominator hợp lệ, numerator bằng 0 | Nêu “0 được ghi nhận”, giới hạn vẫn còn |

MetricKit phân phối metric reports theo chu kỳ tổng hợp, không phải mọi panel đều có dữ liệu tức thì.
Hồ sơ cần giữ khoảng thời gian report và thời điểm app/backend nhận được,
đồng thời phân biệt metric reports với diagnostic reports theo API/OS đang dùng.
Xem [Apple — MetricKit](https://developer.apple.com/documentation/metrickit).

Ngay cả khi một API giao diagnostic sớm, pipeline upload, consent, connectivity
và processing riêng của đội vẫn có thể làm dashboard chậm.
Độ mới ở thiết bị không đồng nghĩa độ mới ở warehouse.
Không đặt promise cảnh báo trong năm phút chỉ dựa trên tên “diagnostic”.

## 17. Event contract và ledger tối thiểu

Event schema phải ngăn cả sai phép tính lẫn rò dữ liệu không cần thiết.
Dùng allowlist cho event names, fields và category values.
Producer cũ không hiểu schema mới cần strategy tương thích;
ingestion không được đoán một unknown result thành success.

```json
{
  "schemaVersion": 3,
  "isSynthetic": true,
  "eventId": "evt-demo-0001",
  "eventType": "local_save_terminal",
  "platform": "android",
  "buildId": "2402",
  "candidateId": "R24-RC2",
  "configRevision": "FLAGS-18",
  "environmentClass": "production",
  "sessionId": "session-demo-a",
  "operationId": "operation-demo-17",
  "clientOccurredAt": "2026-12-16T10:02:03Z",
  "serverReceivedAt": "2026-12-16T10:04:00Z",
  "result": "SUCCESS",
  "durationBucket": "LE_500_MS",
  "osMajor": "DEMO_SUPPORTED_OS",
  "deviceTier": "A_LOW",
  "privacyClass": "QUALITY_MINIMAL"
}
```

`operationId` ở đây là opaque key cho reconciliation trong phạm vi được phép,
không phải primary key của note được dùng công khai hoặc account ID.
Không gửi `candidateId` do client tự khai rồi tin tuyệt đối:
server cần registry mapping platform/build/config và kiểm giá trị hợp lệ.
Sai mapping được quarantine để điều tra, không gán tự động về release mới nhất.

### 17.1. Những contract cần phiên bản hóa

| Contract | Bất biến cần giữ |
|---|---|
| Event identity | Retry cùng event giữ cùng key trong retention dedup scope |
| Operation identity | Một ý định lưu/sync không đổi key khi retry |
| Terminal result | Conflict giữa SUCCESS và FAILURE phải được reconcile, không chọn ngẫu nhiên |
| Environment | Test/synthetic traffic không vào production aggregates |
| Build registry | Unknown build có bucket riêng, không mất vào release “khác” |
| Time | Duration unit và timestamp format không thay âm thầm |
| Error category | Category bounded, không dùng exception text làm dimension |
| Privacy | Field ngoài allowlist bị reject/redact theo policy |

Terminal report đến trước request report là khả năng bình thường trong pipeline bất đồng bộ.
Ledger cần join theo identity và chờ maturity, không bỏ terminal chỉ vì request chưa đến.
Nếu request không bao giờ đến, giữ orphan bucket và data-quality count để tìm lỗi instrumentation.
Không sửa thứ tự thời gian bằng cách bịa một request event.

## 18. Pipeline dữ liệu và kiểm soát chất lượng

Một pipeline minh họa có năm lớp:
producer → durable buffer → ingestion validation → canonical ledger → aggregate/dashboard.
Mỗi lớp có failure mode riêng và cần một tín hiệu quan sát tối thiểu.
Đừng chỉ kiểm chart cuối, vì chart đẹp có thể đang đọc dữ liệu test hoặc cache cũ.

```text
App / platform export / backend receipts
                  |
          Versioned ingestion
          - schema allowlist
          - environment check
          - build registry check
                  |
       Accepted records + quarantine
                  |
       Dedup and reconciliation ledger
          - event retry dedup
          - logical operation terminal state
          - late arrivals / conflicting outcomes
                  |
       Versioned aggregate snapshots
                  |
       Dashboard + alert evaluator
          - metric revision
          - query snapshot
          - freshness and sample status
```

Durable buffer của telemetry phải bounded theo dung lượng và retention.
Nếu buffer đầy, bỏ dữ liệu theo policy có counter phù hợp,
không xóa database nghiệp vụ hoặc chặn Save vô thời hạn.
Nếu người dùng thu hồi lựa chọn thu thập áp dụng, xử lý queued data theo policy rõ,
không tự gửi hết queue trước khi tắt chỉ để giữ continuity dashboard.

### 18.1. Kiểm tra ingestion trước aggregate

- Kiểm schemaVersion được hỗ trợ và eventType hợp lệ.
- Kiểm platform/build thuộc registry; unknown build giữ riêng để triage.
- Kiểm environment synthetic/staging không lẫn production.
- Kiểm timestamps, duration unit và giá trị số ngoài miền.
- Kiểm ID không rỗng, dedup key đúng và retry không nhân đôi denominator.
- Kiểm result thuộc enum, unknown values không map sang SUCCESS.
- Kiểm field nhạy cảm ngoài allowlist và lỗi redaction.
- Kiểm received/accepted/rejected/quarantined counts có đối soát theo ingestion batch.

### 18.2. Đối soát count không có nghĩa đối soát con người

Nếu một batch nhận 1.000 records, 950 accepted và 50 quarantined,
phải giải thích được cả 1.000 ở ingestion accounting.
Sau dedup chỉ còn 900 distinct events không phải mất 50 users;
đó có thể là 50 retries trùng ID.
Sau join còn 850 logical operations cũng không phải có thêm 50 lỗi,
vì nhiều events có thể thuộc một operation.

Lưu các tầng count riêng với tên cụ thể.
Không tạo một panel “events dropped” bằng cách lấy raw event count trừ operation count.
Muốn kiểm loss, cần contract của producer/batch hoặc reconciliation phù hợp,
không chỉ trừ hai đơn vị khác nhau.

## 19. SQL mẫu trên ledger đã được chuẩn hóa

Các truy vấn sau minh họa logic, không gắn với warehouse đang tồn tại.
Dialect dùng cú pháp gần PostgreSQL; dự án thật cần điều chỉnh kiểu thời gian,
partition, access control và engine semantics.
Không thực thi những snippet này trên production chỉ vì chúng xuất hiện trong bài.

Giả định `session_ledger` có một row canonical cho mỗi session,
đã nối crash reports và đánh dấu maturity theo ingestion contract.
`has_observed_crash` không có nghĩa hệ điều hành bảo đảm không còn crash nào khác.
Không chạy COUNT trực tiếp trên event stream nhiều rows rồi gọi đó là session count.

```sql
SELECT
    platform,
    build_id,
    COUNT(*) AS eligible_sessions,
    SUM(CASE WHEN has_observed_crash THEN 1 ELSE 0 END)
        AS crashed_sessions,
    100.0 * SUM(
        CASE WHEN NOT has_observed_crash THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS observed_crash_free_pct
FROM session_ledger
WHERE session_started_at >= :window_start
  AND session_started_at < :window_end
  AND environment_class = 'production'
  AND is_synthetic = FALSE
  AND is_eligible = TRUE
  AND is_mature = TRUE
  AND ingestion_snapshot_id = :snapshot_id
GROUP BY platform, build_id;
```

`NULLIF` tránh chia cho không nhưng không quyết định trạng thái panel.
Không có row hoặc denominator bằng 0 phải được kết hợp với source status:
no eligible usage, missing ingestion và query failure là ba tình huống khác nhau.
Ứng dụng hiển thị không được dùng `COALESCE(rate,100)` để tô xanh.

### 19.1. Local-save outcome không bỏ unknown

```sql
SELECT
    platform,
    build_id,
    COUNT(*) AS matured_save_operations,
    SUM(CASE WHEN outcome = 'SUCCESS' THEN 1 ELSE 0 END)
        AS success_operations,
    SUM(CASE WHEN outcome = 'FAILURE' THEN 1 ELSE 0 END)
        AS failure_operations,
    SUM(CASE WHEN outcome = 'UNKNOWN' THEN 1 ELSE 0 END)
        AS unknown_operations,
    100.0 * SUM(
        CASE WHEN outcome = 'SUCCESS' THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS success_pct
FROM operation_ledger
WHERE operation_type = 'LOCAL_SAVE'
  AND operation_started_at >= :window_start
  AND operation_started_at < :window_end
  AND environment_class = 'production'
  AND is_synthetic = FALSE
  AND is_eligible = TRUE
  AND is_mature = TRUE
  AND ingestion_snapshot_id = :snapshot_id
GROUP BY platform, build_id;
```

Ledger contract của ví dụ yêu cầu outcome matured thuộc đúng ba giá trị trên.
Invariant `success + failure + unknown = denominator` được kiểm trước công bố.
Nếu có status mới mà aggregate chưa hiểu, đánh PARTIAL/INVALID theo policy,
không bỏ row ra khỏi mẫu số mà không báo.

### 19.2. Khử trùng lặp không được giấu conflict

Event retries cùng ID và payload có thể dedup.
Cùng ID nhưng payload khác cần quarantine/conflict record;
không chọn row mới nhất theo `received_at` rồi gọi đó là sự thật nghiệp vụ.
Logical operation có nhiều terminal events cần reconcile bằng state machine/version,
không dùng MAX chuỗi `SUCCESS`/`FAILURE` hoặc thứ tự alphabet.

```text
Input demo:
  evt-1 / op-7 / SUCCESS / payload hash H1
  evt-1 / op-7 / SUCCESS / payload hash H1  -> transport retry
  evt-2 / op-7 / SUCCESS / payload hash H2 -> distinct event, same operation

Expected canonical count:
  distinct event identities = 2
  logical save operations = 1
  successful logical save operations = 1
```

Một hash H1 trong ví dụ chỉ là nhãn tổng hợp, không phải digest đã tính.
Nếu `evt-1` xuất hiện lại với FAILURE và payload khác,
expected là conflict được phát hiện, không silently accepted success.
Test này bảo vệ dashboard khỏi tăng tỷ lệ vì retry hoặc thứ tự arrival.

## 20. Fixture chất lượng W1: dữ liệu để tính và ra quyết định

Toàn bộ bảng W1 là **SYNTHETIC_AGGREGATE**, không có người dùng hay thiết bị thật.
Cửa sổ là một ngày UTC cố định, cùng snapshot đã mature theo policy bài học.
Các cohort cũ/mới là quan sát đồng thời trong cùng platform,
nhưng chưa được ngẫu nhiên hóa nên không tự chứng minh causal effect của release.
Mọi counts là đơn vị đã chuẩn hóa, không phải raw transport records.

### 20.1. Sessions và crash sessions

| Platform/build | Eligible observed sessions | Sessions có ≥1 observed crash | Sessions không observed crash |
|---|---:|---:|---:|
| Android 2309 — cũ | 10.000 | 40 | 9.960 |
| Android 2402 — mới | 2.000 | 20 | 1.980 |
| iOS 2309 — cũ | 8.000 | 24 | 7.976 |
| iOS 2402 — mới | 1.000 | 2 | 998 |

Android cũ: **9.960/10.000 = 99,60%** observed crash-free sessions.
Android mới: **1.980/2.000 = 99,00%**, giảm **0,60 điểm phần trăm**.
Crash-session fraction tăng từ **0,40% lên 1,00%**,
tức tăng **0,60 điểm phần trăm**, hoặc **150% tương đối** so baseline 0,40%.
Không viết “crash tăng 150 điểm phần trăm”.

iOS cũ: **7.976/8.000 = 99,70%**; iOS mới: **998/1.000 = 99,80%**.
Chênh **+0,10 điểm phần trăm** chưa đủ để tuyên bố mọi người dùng được cải thiện.
Cần xem device/OS mix, sample, coverage và confidence.
Không lấy iOS cải thiện để bù Android đang xấu đi trong một “điểm chung R24”.

### 20.2. Local-save outcomes

| Platform/build | Matured eligible saves | SUCCESS | FAILURE | UNKNOWN |
|---|---:|---:|---:|---:|
| Android 2309 | 4.000 | 3.980 | 12 | 8 |
| Android 2402 | 1.000 | 970 | 20 | 10 |
| iOS 2309 | 3.000 | 2.985 | 9 | 6 |
| iOS 2402 | 500 | 498 | 1 | 1 |

Android cũ **3.980/4.000 = 99,50%**; Android mới **970/1.000 = 97,00%**.
Nếu sai lầm bỏ UNKNOWN, người xem tính **970/990 ≈ 97,98%**
và che mất 10 operations chưa xác định kết quả.
Bảng đúng vẫn giữ 1.000 làm denominator matured và cho thấy unknown fraction **1%**.

Success iOS cũ **99,50%**, mới **99,60%**.
Một failure và một unknown ở iOS cần triage, dù tỷ lệ aggregate nhìn tốt.
Đặc biệt, failure category về dữ liệu bền vững có thể quan trọng hơn số lượng.
Không dùng crash-free 99,80% để kết luận local save không có vấn đề.

### 20.3. Sync outcomes trên logical operations

| Platform/build | Matured eligible sync ops | ACKED trong budget | FAILED | UNKNOWN/timeout |
|---|---:|---:|---:|---:|
| Android 2309 | 3.000 | 2.940 | 30 | 30 |
| Android 2402 | 800 | 760 | 24 | 16 |
| iOS 2309 | 2.000 | 1.960 | 20 | 20 |
| iOS 2402 | 400 | 392 | 4 | 4 |

Android cũ đạt **98%**, Android mới **95%**, giảm **3 điểm phần trăm**.
iOS cũ và mới đều **98%** theo fixture.
Không chia 760 cho tổng HTTP requests vì request attempts không phải đơn vị metric này.
Không cộng local-save SUCCESS với sync ACKED thành “tổng thành công”
vì một note có thể đóng góp vào cả hai tập.

### 20.4. Migration Android mới theo source schema

| Source → target | Matured eligible upgrades | Completed | Failed | Unknown |
|---|---:|---:|---:|---:|
| v1 → v4 | 100 | 90 | 8 | 2 |
| v2 → v4 | 150 | 145 | 3 | 2 |
| v3 → v4 | 250 | 245 | 1 | 4 |
| Tổng Android 2402 | 500 | 480 | 12 | 8 |

Tổng **480/500 = 96%** có thể làm vấn đề v1 bị che mờ.
Riêng v1 chỉ **90/100 = 90% completed**, với 8 failed cần phân loại.
Không suy 10% mất dữ liệu vì failure/unknown có thể là recovery an toàn;
nhưng không được coi đó là không có tác động.
Cần source schema, error category, durable-state checks và support evidence để quyết định.

Fixture iOS độc lập có **250 upgrades: 245 completed, 3 failed, 2 unknown**,
completion **98%**. Không gộp thành 725/750 để cho rằng cả hai platform đạt chung.
Fresh installs không thuộc upgrade denominator; báo riêng số fresh-install starts/success nếu cần.
Một app không mở được sau upgrade có thể không gửi terminal event,
nên missing outcome phải được quan sát bằng maturity/reconciliation phù hợp.

### 20.5. Adoption khác rollout fraction

Giả định trong W1, Android có **8.000 observed active installations** chạy build cũ,
**1.800** chạy build mới, và **200** xuất hiện ở cả hai vì đã cập nhật trong ngày.
Union là **8.000 + 1.800 − 200 = 9.600**.
Observed adoption của build mới theo định nghĩa “đã thấy dùng build mới trong W1” là
**1.800/9.600 = 18,75%**.
Không cộng 8.000+1.800 làm denominator rồi quên overlap.

iOS có **6.000 cũ, 900 mới, overlap 100**, union **6.800**,
adoption **900/6.800 ≈ 13,24%**.
Tỷ lệ này không phải phần trăm toàn bộ store users đã nhận update.
Store eligibility, auto-update, manual update, active usage và telemetry coverage đều ảnh hưởng.
Nếu dashboard muốn “build cuối cùng trong ngày”, cần metric khác và quy tắc last-seen rõ.

## 21. Đọc fixture mà không vượt quá bằng chứng

Kết luận hợp lệ từ W1 là Android 2402 có các tín hiệu xấu hơn cohort cũ
trong mẫu quan sát: observed crash-free, local-save và sync completion đều giảm.
Migration v1 là nhánh cần ưu tiên điều tra.
Kết luận chưa hợp lệ là “một framework gây lỗi cho đúng 3% mọi người dùng”,
vì dữ liệu không có framework comparison, randomization hoặc population coverage đầy đủ.

Các bước triage ban đầu:

1. Xác minh build/config attribution và freshness trước khi tin chênh lệch.
2. Drill down Android 2402 theo OS/device tier/source schema, giữ sample count.
3. Đọc issue clusters và failures có severity cao, tránh chỉ nhìn average.
4. Đối chiếu backend receipts và local ledger với dữ liệu synthetic tái hiện.
5. Giữ nguyên phạm vi phân phối trong khi chưa đủ căn cứ mở rộng.
6. Nếu xác minh critical loss/owner leak, kích hoạt incident runbook ngay.

W1 một ngày không tự đáp ứng policy “hai cửa sổ 30 phút liên tiếp” ở phần cảnh báo.
Muốn đánh giá policy đó phải có hai cửa sổ đúng độ dài, maturity và sample condition.
Không chia số đếm ngày cho 48 để bịa số liệu mỗi nửa giờ.
Bài phân biệt **analysis signal** và **alert firing evidence** để tránh quyết định sai.

### 21.1. Quantile từ histogram

Một fixture timing khác có 100 valid launch samples trong một cohort:
90 mẫu ≤800 ms, 8 mẫu trong (800,1.500] ms và 2 mẫu trong (1.500,3.000] ms.
Vị trí nearest-rank p95 là `ceil(0,95 × 100) = 95`, nằm trong bucket (800,1.500].
Không đủ dữ liệu để khẳng định p95 chính xác bằng 1.100 ms.
Có thể báo p95 bucket hoặc upper bound theo định nghĩa dashboard, với nhãn rõ.

Không lấy trung bình p95 của hai OS hay hai thiết bị làm p95 tổng.
Muốn aggregate quantile cần raw observations hoặc histogram tương thích cùng semantics,
và vẫn phải giữ phân tầng quan trọng để tránh che thiết bị yếu.
Đoạn này là phép tính fixture, chưa phải launch measurements trên thiết bị.

## 22. Bố trí dashboard theo quyết định cần thực hiện

Dashboard FieldLog có một thanh lọc cố định: platform, build, environment,
config revision, time window, timezone và data snapshot.
Mặc định không gộp Android với iOS.
Một người mở link incident cần thấy đúng filter snapshot mà người gửi đang nói đến.

| Vùng | Nội dung | Quyết định được hỗ trợ |
|---|---|---|
| A — Release identity | Candidate, store record, rollout state, owner | Có đang nhìn đúng phiên bản không? |
| B — Data health | Last refresh, coverage, lag, rejected records | Dữ liệu đủ dùng để quyết định chưa? |
| C — User outcomes | Local save, sync, migration, pending/unknown | Người dùng hoàn thành tác vụ bền vững không? |
| D — Stability | Crash sessions, native platform diagnostics, clusters | Có regression cần giữ/dừng phân phối không? |
| E — Performance | Launch/rendering theo platform/device tier | Cohort nào vượt budget sản phẩm? |
| F — Drill-down | OS/device/source schema/config/error category | Phạm vi cần tái hiện và mitigation là gì? |
| G — Operations | Active alert, incident, decision log, runbook | Ai đang xử lý và bước tiếp theo nào? |

Data health ở gần đầu vì các ô bên dưới phụ thuộc nó.
Đừng để người trực phải mở một dashboard khác mới biết metric đã stale sáu giờ.
Mỗi ô tỷ lệ phải có numerator/denominator khi hover hoặc hiển thị phụ,
không chỉ một số 99,9% được làm tròn.

### 22.1. Mock dashboard bằng văn bản

```text
FIELDLOG R24 / ANDROID 2402 / FLAGS-18
Window: W1 UTC | Snapshot: DEMO-FINAL | Data: SYNTHETIC
Release state: HOLD EXPANSION | Owner: ROLE-MOBILE-ONCALL

DATA HEALTH
  Custom events: mature in exercise | Store diagnostics: separate source
  Unknown save outcomes: 10 / 1,000 | Build attribution: demo registry

USER OUTCOMES
  Local-save success: 970 / 1,000 = 97.00%
  Sync in budget:    760 /   800 = 95.00%
  Migration done:   480 /   500 = 96.00%
  Migration v1:      90 /   100 = 90.00%

STABILITY
  Observed crash-free sessions: 1,980 / 2,000 = 99.00%
  Comparison Android 2309: 99.60% | Delta: -0.60 pp

NEXT ACTION
  Verify data and triage source-schema v1 + local-save failures.
  This mock is not evidence that any real rollout was halted.
```

Màu chỉ là tín hiệu phụ; cần nhãn văn bản để người mù màu hoặc screen reader hiểu.
Trạng thái UNKNOWN không có cùng ý nghĩa với FAIL, nên không dùng một màu đỏ cho mọi thứ.
Một ô “không đủ sample” nên giải thích cần thêm gì, không chỉ hiển thị dấu chấm hỏi.
Dashboard phải dùng được trên màn hình trực nhỏ và liên kết được đến runbook.

### 22.2. Drill-down có giới hạn

Dimensions phải bounded và có mục đích.
OS major/device tier thường giúp tìm scope; raw exception message hoặc note ID làm dimension
có thể tăng cardinality, chi phí và rủi ro riêng tư.
Với cohort nhỏ, áp dụng suppression/aggregation policy trước khi hiển thị.
Không dùng một cell 1/1 để xác định công khai một người dùng gặp lỗi gì.

Drill-down tốt giữ metric semantics và filter context.
Nếu bấm ô Android 2402 mà issue list mặc định mở mọi phiên bản,
người trực có thể điều tra nhầm lỗi cũ.
Link cần mang build/config/window/source phù hợp và hiển thị rõ khi tool đích không hỗ trợ filter ấy.

## 23. Thiết kế cảnh báo có người nhận và hành động

Một cảnh báo hữu ích có điều kiện, scope, sample floor, maturity,
owner, runbook và điều kiện đóng.
“Crash tăng” mà không chỉ ra build hoặc hành động là một thông báo gây nhiễu.
Tách cảnh báo an toàn dữ liệu khỏi cảnh báo tỷ lệ có sample floor.

| Policy giả định | Trigger | Hành động ban đầu |
|---|---|---|
| A01 — Critical invariant | Verified owner leak hoặc loss của dữ liệu đã commit | Incident ngay, dừng mở rộng scope ảnh hưởng |
| A02 — Crash regression | Observed crash-free <99,30%, ≥1.000 sessions/cửa sổ, hai cửa sổ 30 phút không chồng lấn, dữ liệu mature | HOLD/kiểm dữ liệu và triage |
| A03 — Save regression | Success <99%, ≥500 matured operations/cửa sổ, hai cửa sổ 30 phút không chồng lấn | HOLD, xem failure/unknown categories |
| A04 — Stale pipeline | Custom-event freshness vượt budget 20 phút trong cửa sổ dự kiến có traffic | HOLD quyết định phụ thuộc nguồn, kiểm ingestion |
| A05 — Symbol gap | Eligible reports thiếu symbol association sau processing window | Mở ticket/incident observability theo mức ảnh hưởng |

Các con số trên là **ALERT-5 của fixture**, không phải ngưỡng store.
Budget freshness chỉ áp dụng custom pipeline giả định được thiết kế cho độ trễ ấy,
không áp cho nguồn aggregate theo ngày như một số platform metrics.
Một sample floor chỉ tránh diễn giải rate từ quá ít mẫu;
nó không cho phép bỏ qua một sự cố critical đã được xác minh.

### 23.1. Ví dụ hai cửa sổ đúng policy

Nhánh cảnh báo độc lập có Android 2402 với:
**W2: 1.200 matured sessions, 12 crashed sessions → 99,00% crash-free**;
**W3: 1.400 matured sessions, 14 crashed sessions → 99,00%**.
Hai cửa sổ dài 30 phút, không chồng lấn, data health hợp lệ trong giả định.
A02 được kích hoạt vì cả hai đều dưới 99,30% và mỗi cửa sổ đủ 1.000 sessions.

Nếu W3 chỉ có 100 sessions, A02 chưa đáp ứng sample condition.
Không bù bằng 1.200 sessions của W2 để gọi mỗi cửa sổ đủ mẫu.
Nếu W3 stale, trạng thái là data-quality blocker;
không tính số lỗi bằng 0 để làm trung bình vượt threshold.
Critical incident từ A01 vẫn có đường kích hoạt riêng dù W3 chưa đủ sample.

### 23.2. Payload cảnh báo đủ cho người trực

```text
Alert: A02 / observed crash-free regression
Scope: android / build 2402 / config FLAGS-18
Windows: W2 and W3, non-overlapping 30-minute windows
Values: 99.00% (1188/1200), 99.00% (1386/1400)
Data state: mature and healthy in synthetic fixture
Policy revision: ALERT-5
Owner: ROLE-MOBILE-ONCALL; backup: ROLE-RELEASE-OWNER
Action: hold expansion, verify attribution, triage new crash clusters
Runbook: OPS-CRASH-01
Dedup key: A02:android:2402:FLAGS-18
Execution: DESIGNED / NOT_RUN
```

Dedup key giúp nhiều lần evaluator chạy không tạo hàng chục incidents giống nhau.
Cập nhật incident hiện có khi scope/counter tăng; tạo incident riêng nếu root cause hoặc scope khác.
Không đưa token, raw account ID hay note text vào payload qua chat/email.
Bài chỉ thiết kế payload; không gửi thông báo cho bất kỳ người thật nào.

### 23.3. Đóng và mở lại cảnh báo

Đóng alert cần evidence recovery trong cửa sổ mature mới,
không chỉ vì người trực đã acknowledge.
Có thể dùng recovery threshold/hysteresis đã chốt để tránh dao động quanh ngưỡng.
Tách `acknowledged`, `mitigated`, `resolved` và `verified` trong incident timeline.
Nếu pipeline ngừng dữ liệu, không auto-resolve application alert thành healthy.

## 24. Kế hoạch phân phối theo từng nền tảng

Kế hoạch phải ghi mục tiêu giới hạn ảnh hưởng, điều kiện bước tiếp theo,
thời gian quan sát tối thiểu và nguồn nào phải đủ mới.
Không tăng fraction chỉ vì một giờ đã trôi qua khi traffic chưa đủ hoặc dữ liệu còn thiếu.
Không bắt iOS đi đúng cùng các phần trăm tùy chọn của Android.

Google Play staged rollout dùng cho bản cập nhật và có thể tăng phạm vi hoặc halt.
Người đã nhận bản mới vẫn ở bản đó khi rollout bị halt;
vì thế halt giới hạn phân phối tiếp theo, không sửa ngay mọi bản cài đã bị ảnh hưởng.
Xem [Google Play — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en).

App Store phased release áp dụng lịch tự động tăng dần cho automatic updates,
và người dùng vẫn có thể tải thủ công trong thời gian phased release.
Pause không phải rào chắn tuyệt đối cho mọi bản cài mới.
Xem [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).

### 24.1. Plan minh họa, chưa được thực hiện

| Mốc | Android update | iOS update | Điều kiện trước bước kế |
|---|---|---|---|
| P0 — Internal validation | Kênh thử nghiệm phù hợp, đúng candidate | TestFlight/build thử nghiệm phù hợp | Smoke, symbols, telemetry và upgrade evidence |
| P1 — Production start | Fraction ban đầu theo plan được duyệt | Bắt đầu phased release nếu phù hợp | Data health, critical invariants, support readiness |
| P2 — Observe | Giữ fraction hiện tại đến đủ evidence | Theo dõi lịch phased và pause nếu cần | Mẫu đủ, metrics mature, không unresolved blocker |
| P3 — Expand | Tăng fraction có quyết định riêng | Tiếp tục phased theo cơ chế store | Snapshot + owner decision cho bước tiếp |
| P4 — Broad availability | Hoàn tất khi điều kiện đạt | Hoàn tất theo plan/store | Tiếp tục monitor, không kết thúc trách nhiệm |

Bảng không hứa một lịch phát hành cụ thể vì fixture không có store account hoặc traffic thật.
Trước thao tác thật phải kiểm quyền account, trạng thái release và UI/API hiện hành.
Cơ chế store có thể thay đổi; runbook lưu ngày đối chiếu và người đã kiểm tra.
Không dùng một bài viết cũ để kết luận mọi release 100% đều không thể halt,
vì các khả năng kiểm soát store thay đổi theo thời gian và trạng thái.

### 24.2. Store fraction, exposure và usage

Fraction là phạm vi store cho phép phân phối theo cơ chế của nó.
Exposure là số bản cài/người dùng thực sự có khả năng gặp hành vi mới,
phụ thuộc build, flag, account eligibility và usage.
Observed adoption là tập được telemetry nhìn thấy theo định nghĩa metric.
Ba thứ cần panel riêng và đơn vị riêng.

Nếu flag ảnh chỉ bật cho một cohort nhỏ trong build mới,
đừng chia số lỗi ảnh cho mọi session của build rồi nói feature rất an toàn.
Đồng thời phải giữ metric toàn build để phát hiện tác động init SDK hoặc migration
xảy ra trước khi người dùng vào tính năng ảnh.

## 25. Halt, mitigation và forward fix

Mobile release không có phép rollback tương đương thay một container server trong vài giây.
Một số người đã cài binary mới, database đã nâng schema và dữ liệu mới đã được tạo.
Bất kỳ kế hoạch phục hồi nào cũng phải xét backward/forward compatibility.
Không chỉ viết một dòng “rollback về bản trước” trong checklist.

| Biện pháp | Có thể giảm điều gì | Giới hạn cần ghi |
|---|---|---|
| Halt/pause distribution | Số người tiếp tục nhận update qua cơ chế tương ứng | Không thay binary đã cài |
| Tắt feature flag đã thiết kế | Đường tính năng có guard và đã nhận config mới | Không sửa startup/migration chạy trước flag; offline app có thể chưa nhận |
| Backend mitigation | Giảm tác động API hoặc giữ compatibility | Không phục hồi dữ liệu local tự động |
| Forward fix | Đưa binary mới sửa lỗi tới người dùng | Cần build/test/review/distribution và thời gian adoption |
| Recovery flow | Giúp bản cài bị ảnh hưởng giữ/khôi phục dữ liệu an toàn | Cần bằng chứng, hỗ trợ và policy rõ |

Kill switch phải được thiết kế, kiểm thử và có safe default trước release.
Không thể thêm nó từ xa nếu binary không có guard tương ứng.
Một flag tắt upload không được xóa pending operations;
queue phải được giữ theo invariant và tiếp tục an toàn khi điều kiện thay đổi.

### 25.1. Runbook OPS-CRASH-01

1. Xác nhận scope platform/build/config, source health và metric revision.
2. Giữ nguyên hoặc halt/pause mở rộng theo quyền và policy đang áp dụng.
3. Ghi thời điểm quyết định, store state, fraction/phased stage và người thao tác.
4. Xem cluster mới, onset theo release, OS/device tier và symbols availability.
5. Tái hiện trên dữ liệu synthetic bằng đúng configuration/path liên quan.
6. Chọn mitigation có guard đã kiểm; ghi giới hạn với các bản cài offline.
7. Tạo candidate forward fix mới, chạy evidence liên quan và smoke kênh phân phối.
8. Chỉ tiếp tục mở rộng sau recovery evidence và quyết định owner mới.

Nếu lỗi xảy ra trước telemetry init, custom dashboard có thể không thấy đầy đủ.
Đối chiếu diagnostics của platform, support signal và kênh thử nghiệm tái hiện.
Không suy “SDK không báo crash” là “người dùng không crash”.

### 25.2. Runbook OPS-DATA-01 cho save/migration

Verified loss của dữ liệu đã commit hoặc owner leak kích hoạt critical path.
Ưu tiên hạn chế ảnh hưởng, giữ dữ liệu cần phục hồi và bảo vệ thông tin nhạy cảm.
Không hướng dẫn người dùng uninstall/clear storage như một cách chữa chung,
vì offline notes chưa sync có thể mất theo thao tác ấy.

Các bước kỹ thuật: ghi affected builds/source schemas/config,
ngăn mở rộng, kiểm recovery mode, giữ nguyên bản dữ liệu theo policy,
reproduce bằng fixture synthetic, xác minh nguyên nhân và tạo recovery/forward-fix plan.
Bất kỳ thu thập diagnostics bổ sung nào phải có scope và redaction phù hợp.
Đóng incident cần chứng minh invariant được phục hồi trong phạm vi kiểm,
không chỉ thấy crash count giảm sau khi người dùng không còn mở app.

### 25.3. Runbook OPS-OBS-01 khi dashboard mất dữ liệu

Xem lần refresh thành công cuối, ingestion backlog, credentials/permissions,
producer version, schema rejects, query failures và dependency của dashboard.
Đánh STALE/PARTIAL/UNKNOWN cho panel liên quan và giữ snapshot cuối có nhãn thời điểm.
HOLD các quyết định mở rộng dựa vào nguồn đó; dùng nguồn khác chỉ khi hiểu coverage khác biệt.
Không sửa chart bằng cách fill 0 và không tự gắn HEALTHY khi job đã chạy lại.

Sau phục hồi, backfill theo event time, dedup và maturity policy.
Đánh dấu snapshot được chỉnh bởi late arrivals; giữ snapshot đã dùng cho quyết định cũ.
Kiểm lại alert có missed windows hay false recovery trong thời gian outage.
Đây là phục hồi quan sát; nếu app incident đồng thời tồn tại thì tiếp tục xử lý riêng.

## 26. Ma trận 40 ca nghiệm thu hồ sơ và dashboard

Các mã **REL-01…REL-40** là test designs, trạng thái ban đầu **NOT_RUN**.
Mỗi ca cần environment, platform/build/config, input fixture, expected, actual,
run ID, evidence link và người xác minh khi thực thi thật.
Negative test PASS nghĩa cơ chế phát hiện lỗi hoạt động; candidate lỗi vẫn có thể NO-GO.

### 26.1. Hồ sơ và danh tính (REL-01…REL-10)

| Mã | Input hoặc trigger | Oracle cần kiểm |
|---|---|---|
| REL-01 | Candidate có đủ app/build/config identity | Manifest nối đúng mọi artifact và report |
| REL-02 | Report Android 2401 gắn cho candidate 2402 | Gate phát hiện mismatch, không dùng report làm PASS |
| REL-03 | Rebuild cùng commit nhưng artifact mới | Tạo identity mới, không tái sử dụng hash cũ |
| REL-04 | Store-installed package khác bytes AAB | Kiểm distribution relation; không đòi hashes bằng nhau |
| REL-05 | Upload certificate khác app signing certificate | Registry phân biệt vai trò và tích hợp đúng fingerprint |
| REL-06 | iOS extension thiếu entitlements evidence | HOLD scope liên quan, không suy từ app chính |
| REL-07 | dSYM tên đúng nhưng UUID sai | Association fail; report thiếu symbols không bị loại |
| REL-08 | Evidence link trỏ file “latest” đã bị thay | Detect digest/run mismatch, giữ snapshot bất biến |
| REL-09 | Privacy inventory chưa có SDK mới | Review INCOMPLETE, gate không tự thông qua |
| REL-10 | Critical upgrade test BLOCKED | Coverage và gate giữ blocker, không đổi thành N/A |

### 26.2. Event, ledger và phép tính (REL-11…REL-20)

| Mã | Input hoặc trigger | Oracle cần kiểm |
|---|---|---|
| REL-11 | Retry cùng event ID/payload hai lần | Một canonical event, denominator không tăng |
| REL-12 | Cùng event ID nhưng payload trái nhau | Conflict/quarantine, không chọn ngẫu nhiên |
| REL-13 | Nhiều attempts cho một operation | Logical denominator chỉ một operation |
| REL-14 | Terminal event đến trước start event | Join/reconcile, không mất terminal vì arrival order |
| REL-15 | Unknown result enum từ producer mới | Không map thành SUCCESS; có data-quality signal |
| REL-16 | W1 Android mới 20 crash sessions/2.000 | Crash-free 99%, đúng session semantics |
| REL-17 | W1 save 970 success/20 fail/10 unknown | Denominator 1.000, success 97%, unknown hiện riêng |
| REL-18 | Adoption 8.000 cũ/1.800 mới/200 overlap | Union 9.600, new observed adoption 18,75% |
| REL-19 | Không có denominator hợp lệ | Không fill rate 100% hoặc numerator 0 để tô xanh |
| REL-20 | Timestamp ở đúng window end | Thuộc window kế tiếp theo [start,end) |

### 26.3. Pipeline, privacy và giao diện (REL-21…REL-30)

| Mã | Input hoặc trigger | Oracle cần kiểm |
|---|---|---|
| REL-21 | Synthetic traffic có environment production | Registry/policy chặn khỏi production aggregate |
| REL-22 | Clock client lệch lớn | Time-untrusted bucket và xử lý đúng duration contract |
| REL-23 | Source mất refresh | Panel STALE và giữ thời điểm cuối, không ZERO_OBSERVED |
| REL-24 | Android có dữ liệu, iOS ingestion mất | PARTIAL theo platform, không gộp thành đủ coverage |
| REL-25 | Late crash report vào session cũ | Snapshot mới điều chỉnh rate; giữ snapshot quyết định cũ |
| REL-26 | Telemetry queue đầy khi Save offline | Save nghiệp vụ không bị xóa/chặn bởi metrics outage |
| REL-27 | Event chứa note body ngoài allowlist | Reject/redact theo policy, có kiểm tra dữ liệu không lan truyền |
| REL-28 | Bấm drill-down Android 2402 | Tool đích giữ đúng build/config/window hoặc báo giới hạn |
| REL-29 | Dashboard chỉ nhìn bằng màu | Có nhãn trạng thái và nội dung đọc được bằng accessibility |
| REL-30 | Cohort quá nhỏ theo privacy policy | Suppression/aggregation, không lộ chi tiết một bản cài |

### 26.4. Cảnh báo và phục hồi (REL-31…REL-40)

| Mã | Input hoặc trigger | Oracle cần kiểm |
|---|---|---|
| REL-31 | W2/W3 đủ mẫu và đều crash-free 99% | A02 firing với scope và payload đúng |
| REL-32 | W3 chỉ có 100 sessions | Không thỏa rate-alert sample floor; không bịa dữ liệu |
| REL-33 | Verified owner leak chỉ một case | A01 critical path không chờ sample floor của A02 |
| REL-34 | Evaluator lặp cùng alert key | Cập nhật incident, không spam nhiều incidents giống nhau |
| REL-35 | Alert acknowledged nhưng metric vẫn xấu | Không tự chuyển resolved/healthy |
| REL-36 | Pipeline outage sau application alert | Không auto-resolve app alert bằng missing data |
| REL-37 | Halt/pause phân phối khi có người đã cài | Runbook nêu giới hạn, có mitigation/forward fix |
| REL-38 | Kill switch chưa được binary hỗ trợ | Không nhận là biện pháp khả dụng |
| REL-39 | Forward fix nhưng local schema mới đã tồn tại | Compatibility/recovery được kiểm, không giả downgrade DB |
| REL-40 | Quyết định tiếp tục rollout sau fix | Có candidate, evidence, mature window và owner decision mới |

Kiểm toán ma trận theo lớp: REL-01…10 kiểm provenance/gates,
REL-11…20 kiểm semantics/phép tính, REL-21…30 kiểm data quality/privacy/UI,
REL-31…40 kiểm vận hành. Không gọi 40 designs này là 40 lượt chạy đã PASS.
Test arithmetic có thể chạy thuần dữ liệu; signing, store installation, offline lifecycle
và accessibility cần môi trường chuyên biệt tương ứng.

## 27. Bài thực hành P1–P8

Các bài độc lập trừ khi nêu rõ lấy số liệu W1.
Không cộng sessions, operations hoặc lỗi giữa các nhánh.
Nộp lời giải trước khi đọc tự đối chiếu ở mục 28.
Nếu chưa có actual evidence, ghi DESIGNED/NOT_RUN hoặc INSUFFICIENT_EVIDENCE đúng chỗ.

### 27.1. P1 — Packet sai danh tính

Manifest ghi Android 2402 nhưng functional report là 2401.
Một build mới từ cùng commit đã đổi dependency resolution; team muốn dùng lại báo cáo cũ.
Hãy xác định gate, những evidence có thể còn áp dụng và những evidence cần xác minh lại.
Viết decision record HOLD có next evidence cụ thể, không chỉ ghi “cần test thêm”.

### 27.2. P2 — Tỷ lệ đẹp do bỏ unknown

Dùng W1 Android 2402: 1.000 saves, 970 SUCCESS, 20 FAILURE, 10 UNKNOWN.
Tính success, failure và unknown fractions; so với cách bỏ unknown khỏi denominator.
Giải thích vì sao UNKNOWN không chứng minh mất dữ liệu,
và vì sao vẫn không được loại nó khỏi matured denominator của metric đã định nghĩa.

### 27.3. P3 — Adoption và session khác nhau

Dùng Android 8.000 old installations, 1.800 new, overlap 200.
Tính union và observed new-build adoption.
Một đồng nghiệp chia 2.000 sessions mới cho 12.000 tổng sessions rồi gọi đó là adoption users.
Chỉ ra đơn vị metric thực tế của phép chia ấy và điều kiện để đặt tên chính xác.

### 27.4. P4 — Dashboard bằng không sau outage

Custom events ngừng vào lúc 09:00; dashboard refresh lúc 12:00 từ cache.
Chart hiển thị 0 failures vì query không nhận rows và UI fill 0.
Đề xuất trạng thái panel, quyết định rollout và những bước kiểm pipeline cần làm.
Nêu cách backfill late events mà vẫn tái lập được quyết định đã đưa ra lúc 10:00.

### 27.5. P5 — Cảnh báo hai cửa sổ

Nhánh A dùng W2/W3 ở mục 23.1.
Nhánh B giữ W2 nhưng W3 chỉ 100 sessions, một crashed session.
Nhánh C có một owner leak đã xác minh bằng fixture nhưng rate samples chưa đủ.
Áp dụng A01/A02 riêng từng nhánh, không gộp dữ kiện, và soạn một payload cảnh báo phù hợp.

### 27.6. P6 — Halt không sửa bản cài

Android update đã tới một số người; migration nâng schema lên v4.
iOS đang phased release; người dùng có thể cập nhật thủ công.
Team đề xuất “pause cả hai rồi mọi người trở về schema v3”.
Hãy phản biện bằng cơ chế phân phối, local compatibility và recovery,
rồi chọn một chuỗi containment → mitigation → forward fix với điều kiện xác minh.

### 27.7. P7 — Metric tổng che cohort v1

Dùng bảng upgrade Android W1.
Tính completion tổng và theo từng source schema; xác định nhánh ưu tiên triage.
Có đủ bằng chứng nói 10 người dùng v1 mất dữ liệu không?
Đề xuất ba evidence cần thêm và mô tả panel drill-down không làm lộ dữ liệu riêng tư.

### 27.8. P8 — Hồ sơ vận hành một trang

Soạn packet index và dashboard specification cho R24-RC2, Android/iOS 2402.
Cần có identity/config, gates, evidence status, metric semantics,
freshness, rollout decision, owner, runbook và unknowns.
Tạo một negative test về sai symbols và một test về alert mất dữ liệu.
Không dùng placeholder như evidence PASS; phân biệt bản mẫu với hồ sơ đã được thực thi.

## 28. Tự đối chiếu P1–P8

### 28.1. P1

G01 chưa đạt vì report không trùng artifact. Cùng commit không bảo đảm bytes hoặc dependency giống.
Giữ report 2401 làm lịch sử, tạo candidate identity mới và dependency diff.
Xác định tác động để retest; ít nhất artifact identity, relevant regression,
symbol association và distribution smoke phải được kiểm trong scope mới.
Decision HOLD cần chỉ rõ candidate, mismatched report, owner và run IDs cần thu.

### 28.2. P2

SUCCESS **97%**, FAILURE **2%**, UNKNOWN **1%**, tổng **100%**.
Cách bỏ unknown tạo **970/990 ≈97,98%** cho metric khác,
và không được trình bày như success của toàn 1.000 matured operations.
Unknown có thể do telemetry thiếu/restart, nên cần reconcile ledger và durable-state evidence.
Không tự map unknown thành loss hoặc success để hoàn thành báo cáo.

### 28.3. P3

Union **9.600**, observed adoption **18,75%** theo “đã thấy build mới trong W1”.
**2.000/12.000 ≈16,67%** là share của eligible observed sessions thuộc build mới,
không phải user adoption. Một installation có thể tạo nhiều sessions.
Tên panel và denominator phải nói đúng đơn vị; không suy total store population.

### 28.4. P4

Panel STALE/UNKNOWN theo mức tính được, kèm lần dữ liệu mới nhất và refresh cache.
HOLD quyết định cần custom pipeline; kiểm ingestion, producer, credentials, rejects và query.
Backfill theo event time, dedup rồi tạo snapshot mới.
Snapshot 10:00 giữ nguyên ID/inputs để giải thích quyết định lúc đó,
đồng thời ghi rằng dữ liệu đến muộn làm kết luận hiện tại thay đổi.

### 28.5. P5

A thỏa A02: mỗi window đủ ≥1.000 sessions và crash-free 99% <99,30%.
B không thỏa sample condition dù W3 cũng có rate 99%; hiển thị INSUFFICIENT_SAMPLE.
C kích hoạt A01 vì critical invariant đã được xác minh, không cần đủ mẫu của rate alert.
Payload cần scope, windows, numerator/denominator, source health, policy, owner và runbook.

### 28.6. P6

Halt/pause không đổi binary của người đã nhận, không đảo schema đã nâng.
iOS phased release cũng không chặn mọi manual download.
Containment giới hạn phân phối; mitigation chỉ dùng guard/backend path đã hỗ trợ và kiểm;
forward fix cần candidate mới cùng upgrade/recovery evidence cho database v4 hiện có.
Không yêu cầu xóa app hoặc clear storage như giải pháp mặc định cho offline notes.

### 28.7. P7

Tổng **96%**; v1 **90%**; v2 **145/150 ≈96,67%**; v3 **98%**.
v1 cần ưu tiên vì tỷ lệ hoàn tất thấp và failure category có thể nghiêm trọng.
Không suy “10 người mất dữ liệu”: 8 failed +2 unknown là operations theo contract,
chưa chứng minh unique users hoặc data loss.
Cần error categories, durable-state/recovery checks và reproduction evidence theo source schema.

### 28.8. P8

Packet phải nối source/artifact/config → evidence → decision → observations.
Negative symbols test PASS khi mismatch được phát hiện; G06 của candidate vẫn chưa đạt.
Missing-data alert cần source-specific freshness, scope, owner và không fill 0.
Bản nộp tốt ghi mọi execution chưa chạy là NOT_RUN và nêu điều kiện đủ để chuyển trạng thái.
Một file manifest có đủ khóa nhưng thiếu actual artifact/report không phải release-ready.

## 29. Milestones, sản phẩm nộp và rubric

| Mốc | Sản phẩm | Điều kiện hoàn tất mốc |
|---|---|---|
| M0 | Scope và invariant list | Hai nền tảng, source schemas và critical outcomes rõ |
| M1 | Packet manifest/inventory | Reviewer truy được artifact, config và evidence identities |
| M2 | Gate matrix/evidence ledger | PASS/FAIL/BLOCKED/EXPIRED có semantics và owners |
| M3 | Dictionary/pipeline design | Denominators, timing, dedup, unknown và privacy rõ |
| M4 | Dashboard/alert specification | Tính lại fixture đúng và xử lý stale/small sample |
| M5 | Rollout/runbook và review | Quyết định có scope, thao tác, giới hạn và recovery evidence |

Bài nộp gồm manifest, inventory, gate matrix, evidence ledger, metric dictionary,
event/ledger schema, dashboard mock, fixture calculations, alert policies,
rollout plan, ba runbooks và lời giải P1–P8.
Nếu thực hiện bằng dự án thật, bổ sung actual runs, raw artifacts phù hợp,
store distribution records và quyết định người có quyền; không bịa để lấp placeholder.

| Tiêu chí | Trọng số |
|---|---:|
| Danh tính/provenance và khả năng truy evidence | 20% |
| Gates, coverage và lịch sử quyết định | 15% |
| Metric semantics, phép tính và cohort attribution | 25% |
| Data health, privacy và diagnostics readiness | 15% |
| Rollout, alerts, containment và recovery | 20% |
| Tính rõ ràng và giới hạn bằng chứng | 5% |

Tổng 100%; điểm số không bù critical data loss/owner leak hoặc evidence bị giả mạo.
Chấm theo nội dung kiểm chứng được, không theo số dòng code hoặc số ảnh dashboard.
Trong bài học, hoàn thành bản thiết kế không đồng nghĩa đã phát hành ứng dụng thật.

## 30. Tự kiểm trước khi bàn giao

Người nhận bàn giao cần trả lời được những câu dưới đây từ hồ sơ, không phải hỏi lại tác giả:

1. Dashboard đang nói về platform/build/config nào và nguồn nào?
2. Một ô tỷ lệ có numerator, denominator và time basis gì?
3. Giá trị 0 là zero observed hay missing data bị điền thành 0?
4. Các sessions/operations đã mature chưa, và unknown outcomes nằm ở đâu?
5. Android vitals, custom crash sessions và iOS diagnostics khác nhau thế nào?
6. Migration source schema nào đang có dấu hiệu xấu dù tổng nhìn tốt?
7. Symbols/mapping có đúng binary và truy cập được khi incident không?
8. Ai có quyền quyết định HOLD/halt/pause, và giới hạn của thao tác là gì?
9. Nếu binary đã nâng schema, recovery/forward fix bảo vệ dữ liệu ra sao?
10. Evidence nào còn NOT_RUN/BLOCKED/EXPIRED và cần gì để gỡ?

Bộ hồ sơ đáng tin cậy làm rõ cả bằng chứng lẫn khoảng trống.
Dashboard đáng tin cậy giúp nhận biết khi nào có thể dùng một con số để quyết định,
và khi nào cần giữ phạm vi phân phối để xác minh thêm.
Với FieldLog, bảo vệ dữ liệu đã lưu, ownership và khả năng phục hồi
là trách nhiệm xuyên suốt từ release candidate đến các bản cài đang hoạt động.

**Phạm vi thực hành:** 40 test designs và 8 bài tập ở đây chưa được thực thi;
SQL, JSON và manifest là mẫu tổng hợp. Không có build, device run, store submission,
rollout hoặc cảnh báo thật nào đã được thực hiện. Người học chỉ tuyên bố release-ready
khi đã thay ví dụ bằng evidence hợp lệ, kiểm toàn bộ gates và có quyết định đúng thẩm quyền.
