# Xác minh bản sửa giải quyết vấn đề mà không mất ghi chú

> **Chương:** Theo dõi sau phát hành  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển Android bằng Kotlin và Jetpack Compose, ViewModel và Flow, Room cho ghi chú cục bộ, WorkManager cho tác vụ nền/đồng bộ offline, kiểm thử thiết bị, đo hiệu năng và phát hành trên Google Play.

**Tình huống:** Ứng dụng ghi chú offline-first **NotePocket** có bản `2.8.0` gây crash khi người dùng mở lại màn chỉnh sửa sau khi lưu trong lúc mất mạng. Nhóm sửa lỗi và chuẩn bị phát hành `2.8.1`. Sau vài giờ, Android vitals cho thấy crash có xu hướng giảm, nhưng một số người dùng phản ánh: “Ứng dụng hết crash, song ghi chú vừa viết không còn trong danh sách.”

Một bản hotfix **không thành công** nếu chỉ làm exception biến mất nhưng xóa dữ liệu Room, ghi đè thay đổi offline bằng bản server cũ, bỏ outbox chưa đồng bộ hoặc hiển thị nhầm ghi chú của tài khoản khác. Ta cần **hai lớp bằng chứng song song**:

- **Ổn định ứng dụng:** lỗi cần sửa thực sự giảm theo đúng version, cohort, thiết bị, thao tác và thời gian; không gây crash/ANR/performance regression mới.
- **Toàn vẹn dữ liệu:** những ghi chú người dùng đã lưu vẫn có thể đọc lại và tiếp tục đồng bộ đúng chủ sở hữu, kể cả khi offline, process bị kill, ứng dụng upgrade, WorkManager retry hoặc tài khoản đổi.

```mermaid
flowchart TD
    A["Sự cố: crash khi mở lại ghi chú offline"] --> B["Khoanh bản lỗi + xác định dữ liệu có nguy cơ"]
    B --> C["Tạo fixture + test bản cũ và bản sửa"]
    C --> D{"Room giữ note + outbox qua upgrade/restart?"}
    D -->|Không| Z["STOP: chưa phát hành"]
    D -->|Có| E{"Sync retry + account + UI có đúng?"}
    E -->|Không| Z
    E -->|Có| F["Phát hành canary / staged rollout"]
    F --> G["Theo dõi crash/ANR + dữ liệu + phản hồi"]
    G --> H{"Cả 2 nhóm guardrail đều đạt?"}
    H -->|Không| I["Halt rollout + bảo vệ dữ liệu + hotfix mới"]
    H -->|Có| J["Mở rộng rollout có kiểm soát"]
    I --> C
```

> **Phạm vi:** Bài hướng dẫn **xác minh sau phát hành**, không chỉ cấu hình các công cụ theo dõi. Các tên version, note ID, tỷ lệ, số lượng và mốc thời gian của NotePocket là **dữ liệu học tập giả định**, không phải số đo production thật. Ngưỡng chấp nhận nội bộ sẽ do nhóm đặt dựa trên rủi ro sản phẩm; các chỉ số và chính sách chính thức của Play có thể thay đổi theo thời gian. Không có bản build, thiết bị, sự kiện telemetry hay thao tác Play Console thực tế nào được chạy khi soạn tài liệu.

## Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Viết **tiêu chí thành công có thể kiểm chứng** cho một bản sửa lỗi: không còn triệu chứng mục tiêu, không mất ghi chú và không tạo lỗi mới.
2. Phân biệt **note bị ẩn bởi UI/filter/session** với **bản ghi Room thực bị xóa**, **thay đổi offline chưa sync** và **xung đột server ghi đè dữ liệu**.
3. Xác định các bất biến của ghi chú: `noteId`, `ownerAccountId`, revision, local commit, sync status, outbox/tombstone và nội dung.
4. Dựng dữ liệu fixture trước upgrade để kiểm **Room migration**, giữ file database qua app update và không dùng destructive migration cho dữ liệu người dùng quan trọng.
5. Kiểm thao tác lưu offline trong **một Room transaction** gồm note + outbox; chỉ hiện “Đã lưu trên thiết bị” sau commit thành công.
6. Kiểm **WorkManager** retry, network constraints, request idempotency, ACK đúng revision và bảo vệ pending edits trước response cũ.
7. Kiểm Compose/ViewModel/StateFlow sau restart, xoay màn, process death, logout/login và các tình huống đọc nhầm account.
8. Thiết kế **test matrix** gồm offline/online, upgrade, app kill, Room/Worker/SQL failure và lỗi dữ liệu đã báo cáo.
9. Theo dõi **Android vitals** crash/ANR theo version, device, Android API, khoảng thời gian, số người chịu ảnh hưởng và stack trace.
10. Ghép crash metrics với **tín hiệu toàn vẹn dữ liệu** có quyền riêng tư; không lấy crash giảm làm bằng chứng note được giữ.
11. Thiết kế **staged rollout**, thời gian quan sát/guardrails và quyết định mở rộng, dừng, khắc phục hoặc điều tra thêm.
12. Phân biệt **halt rollout** với rollback: dừng phát thêm bản lỗi không hạ APK đã cài và không tự phục hồi dữ liệu đã mất.
13. Đọc bảng số liệu canary, tính user-perceived crash rate và tỉ lệ bất thường, phát hiện sai lệch denominator/cohort.
14. Chuẩn bị kế hoạch bảo vệ dữ liệu, xử lý người dùng bị ảnh hưởng, backup/export và báo cáo hậu kiểm mà không làm lộ nội dung ghi chú.
15. Giải một bài thực hành với timeline cụ thể và đáp án kiểm chứng được, không cộng dồn các ca độc lập.

## 1. Định nghĩa “đã sửa” bằng hai hợp đồng, không chỉ bằng một chart

Ở NotePocket, người dùng nhấn **Lưu**, thấy dấu xác nhận rồi tắt mạng. Họ có quyền kỳ vọng mở lại ghi chú sau khi đóng app; việc gửi lên server có thể chờ. Do đó **không crash** và **không mất note** là hai điều kiện độc lập.

### 1.1. Hợp đồng thứ nhất: lỗi mục tiêu biến mất

Ví dụ issue `NP-428`: bản `2.8.0` bị `IllegalStateException` khi mở `EditNoteScreen` từ danh sách sau chuỗi “lưu offline → back → mở lại”. Một bằng chứng hợp lệ gồm:

- **Reproduce before fix:** cùng fixture và đường thao tác tạo lỗi được kiểm lại trên bản cũ trong môi trường an toàn.
- **Regression test after fix:** cùng thao tác trên bản mới không crash; editor còn đúng nội dung.
- **Field data:** số người gặp **stack signature cùng nguồn** giảm ở version mới, có đủ thời gian và số lượng người tiếp xúc.
- **No substitution:** không thấy crash biến thành ANR, màn trắng, vòng lặp loading hoặc silent save failure.

Không kết luận từ “không còn exception trong Logcat” khi một nhánh UI đã **nuốt lỗi** và bỏ luôn nội dung draft. Crash-free không đồng nghĩa app làm đúng chức năng.

### 1.2. Hợp đồng thứ hai: ghi chú còn đúng và có thể dùng

Một invariant cốt lõi:

```text
Với mỗi note người dùng đã nhận xác nhận local save
và không chủ ý xóa:

- Bản ghi local vẫn tồn tại sau process restart/upgrade.
- Chủ sở hữu (ownerAccountId) không đổi.
- Nội dung/revision người dùng đã lưu không bị đảo ngược.
- Khi chưa ACK server, mutation chưa mất khỏi durable outbox.
- Khi mạng trở lại, retry không tạo duplicate/làm mất bản mới hơn.
- Trạng thái UI phản ánh local commit ≠ server synchronization.
```

Để xác nhận “không mất ghi chú”, **đếm số note không đủ**: nếu n101 biến mất nhưng n999 được thêm vào, tổng count vẫn giữ nguyên. Trong test có thể so **tập ID + owner + content hash hoặc content fixture + revision** theo từng note, phân biệt **xóa có chủ đích** với biến mất bất thường.

### 1.3. Chia các trạng thái lưu rõ nghĩa

| Trạng thái | Điều đã được chứng minh | Điều **chưa** được chứng minh |
| --- | --- | --- |
| **Đang chỉnh sửa** | Người dùng gõ text trong UI state. | Chưa có durable write. |
| **Đã lưu trên thiết bị** | Room transaction commit thành công. | Chưa chắc server đã nhận. |
| **Chờ đồng bộ** | Note + outbox op còn ở local sau commit. | Không bảo đảm có mạng/Worker đã chạy. |
| **Đang gửi** | Worker gửi/có request in flight. | Không bảo đảm server ACK hoặc app đã nhận ACK. |
| **Đã đồng bộ** | ACK của mutation tương ứng đã được xử lý an toàn. | Chưa bảo đảm các thay đổi mới hơn đã ACK. |
| **Cần xử lý xung đột** | Local/server không thể tự reconcile theo policy. | Không được xóa local draft để “sửa”. |
| **Lưu thất bại** | Local transaction không commit hoặc bị từ chối. | UI không được nói “Đã lưu”. |

**Nguyên tắc:** Nếu bản sửa tránh crash bằng cách luôn chuyển mọi note thành `SYNCED` khi app khởi động, người dùng có thể mất dữ liệu offline vì outbox bị bỏ. Điều này còn nguy hiểm hơn một crash dễ nhận thấy.

## 2. Khoanh phạm vi sự cố và lập baseline trước hotfix

### 2.1. Incident timeline có version và giờ

Ví dụ được **định nghĩa cho bài học**, múi giờ **UTC+7**:

```text
2026-12-09 09:00  Bản 2.8.0 (versionCode 410) phát hành 20%.
2026-12-09 13:00  Bắt đầu có report crash trên màn editor offline.
2026-12-09 15:00  Phát hiện một số note pending không hiện lại sau restart.
2026-12-09 17:00  Dừng mở rộng bản 410, chuẩn bị bản sửa.
2026-12-10 10:00  Bản 2.8.1 (versionCode 411) qua local/upgrade tests.
2026-12-10 14:00  Bản 411 canary 5%, theo dõi tối thiểu 24h.
2026-12-11 14:00  Đánh giá crash + data guardrails cho cohort canary.
```

Mốc thời gian chỉ làm **fixture**, không đại diện một release đã xảy ra. Việc phân tích dữ liệu theo ngày phải kiểm timezone thực tế của Play/Crashlytics và độ trễ báo cáo; một bảng UTC+7 tự tạo không buộc mọi dashboard đồng bộ theo cùng ranh giới ngày.

### 2.2. Ghi rõ những gì đang bị ảnh hưởng

| Trục phân tích | Cần ghi | Tại sao? |
| --- | --- | --- |
| `versionCode`/`versionName` | `410 / 2.8.0` so với `411 / 2.8.1`. | Không trộn bản trước/sau fix. |
| Feature path | EditNote → Save → Back → Reopen. | Lỗi có thể chỉ xảy ra ở một route. |
| Connectivity | Offline, Wi-Fi, mạng chập chờn. | Trigger liên quan sync path. |
| Device/API | Model, RAM, Android API level. | ANR/crash có thể tập trung theo OS/device. |
| DB schema | Trước/sau Room migration, DB version. | Upgrade có thể tạo lỗi lưu/truy vấn. |
| Account scope | Account A/B, logout/login, local-only. | Không được lộ note của account khác. |
| Worker state | `ENQUEUED/RUNNING/RETRY/SUCCEEDED` và outbox. | Định vị mất pending operation. |
| Người dùng có update | App version đang cài, không chỉ rollout %. | Play staged rollout không có nghĩa mọi người đủ điều kiện đã nhận bản. |
| Release gates | Lint/test, migration, artifact ID và approval. | Kết quả phải truy nguyên được về một build. |

**Dấu vết cần bảo vệ:** stack trace, màn hình/cấu hình, Note ID giả trong test, các tín hiệu tổng hợp; **không thu nội dung ghi chú người dùng, token, email hay password vào logs/crash attachments** chỉ để debug.

### 2.3. Baseline phải đúng denominator

**Android vitals** phân biệt crash rate và **user-perceived crash rate**. Chỉ số thứ hai đếm phần trăm **daily active users** gặp ít nhất một crash khi đang dùng app theo định nghĩa của Play, không phải số exception chia số phiên làm việc. ANR có chỉ số tương tự. Bảng release cần ghi:

```text
Date window (theo dashboard):
  appVersion/versionCode
  country/device/API/cohort
  eligible + actually observed DAU
  affected DAU (perceived crash / ANR)
  error signatures
  session/operation counters (nếu có, nguồn riêng)
  data-integrity anomalies (nếu được thiết kế)
```

Nếu baseline 200 crash events/10.000 sessions còn canary 50 crash events/3.000 users thì không được nói đã giảm 75%: **đơn vị đo và mẫu số khác**. Chỉ so các tỷ lệ có định nghĩa tương đồng, phân khúc tương đương và thời gian đủ dài.

### 2.4. Vì sao crash chart có thể giảm mà lỗi chưa hết?

- Bản mới mới đến một nhóm nhỏ ít đi offline.
- Lỗi vẫn tồn tại ở Android API/thiết bị chưa nằm trong canary.
- Người dùng crash nặng không mở app lại nên bị thiếu trong tín hiệu session-specific.
- Stack signature cũ biến mất vì code mới bắt exception, nhưng lưu local không commit.
- Số người active và phân bố hành vi khác giữa trước và sau; có độ trễ ingest.
- Crash giảm nhưng **pending outbox tăng**, note bị ẩn vì filter hay server trả về bản cũ.

Do đó **monitor crash và data integrity cùng lúc**, và đòi regression test trước khi phát hành rộng. Android vitals/Crashlytics **không tự quan sát nội dung Room** nên không thể chứng minh “không mất note” chỉ bằng số liệu của chúng.

## 3. Phân loại “mất ghi chú” trước khi khắc phục

Một câu “ghi chú biến mất” có thể có nhiều cơ chế. Nếu phân loại sai, nhóm dễ đưa ra một bản sửa tiếp tục hại dữ liệu.

| Hiện tượng | Dữ liệu thực ra ở đâu? | Phép kiểm xác nhận | Bước khắc phục phù hợp |
| --- | --- | --- | --- |
| Search/filter/sort ẩn item | Room còn note, UI state không include. | DAO query theo ID/owner, clear filter rồi quan sát Flow. | Sửa filter/state; không reset DB. |
| Đăng nhập account B thay vì A | Note A vẫn thuộc A; B không được thấy. | Query theo `ownerAccountId` cho từng account. | Sửa session/route, không copy note A vào B. |
| Room migration xóa bảng | File DB sau upgrade thiếu record. | Pre/post migration fixture, schema history, backup. | Dừng rollout, sửa migration; khôi phục từ nguồn tin cậy nếu có. |
| Write chỉ ở `remember` | Draft trong UI chưa bao giờ commit. | Kill process rồi kiểm DB/Local save result. | Chỉ báo saved sau transaction, cần draft recovery policy. |
| Outbox op biến mất trước ACK | Note local có thể còn, server chưa biết sửa. | Kiểm outbox và server ACK theo op ID/revision. | Đảm bảo atomic note+outbox và retry bền. |
| Server snapshot cũ ghi đè pending edit | Local revision mới bị downgrade. | Log metadata/revision trong test, so trước/sau sync. | Guard sync conflict, không blind replace. |
| Tombstone/delete được xử lý sai | Note bị xóa/ẩn mà user không xóa. | Kiểm delete intent, tombstone và source mutation. | Tách intentional delete khỏi accidental disappearance. |
| File/attachment URI không còn quyền | Note metadata còn, ảnh/tệp không mở. | Kiểm URI grant, DocumentProvider, file existence. | Sửa quyền/backup URI, không gọi note bị xóa. |
| Lưu thất bại do disk full | Room transaction rollback, draft mất sau kill. | Inject disk/write failure, kiểm UI không báo saved. | Hiện lỗi, giữ draft khi có thể, không false success. |
| Dữ liệu chỉ có trên server | Local mất nhưng backend có bản synced. | So server snapshot theo user/ID/revision. | Tái đồng bộ có kiểm soát, tránh overwrite edit chưa sync. |

**Không tự động “khắc phục” bằng** `fallbackToDestructiveMigration()`, `clearAllTables()`, xóa storage hoặc uninstall app. Với ghi chú **chưa từng được đồng bộ lên server** và không có backup, thao tác xóa local có thể khiến dữ liệu **không thể phục hồi**.

### 3.1. Bảo vệ dữ liệu trước khi điều tra thiết bị thật

Với người dùng báo mất note:

1. Hỏi phiên bản, cách tái hiện, app có offline không và có chuyển tài khoản không; không yêu cầu họ gửi raw note text vào kênh hỗ trợ công khai.
2. **Không** hướng dẫn gỡ cài đặt, Clear storage, reset database hoặc “đăng xuất để xóa cache” khi còn dữ liệu chưa đồng bộ.
3. Nếu app có **xuất ghi chú an toàn qua Storage Access Framework/backup được mã hóa**, hướng dẫn tạo bản sao có kiểm tra, không công khai file backup.
4. Nếu có pending local edits, ưu tiên giữ app/DB/thiết bị trong trạng thái không bị ghi đè bởi một thao tác “sync all” chưa an toàn; phối hợp support/security theo quy trình.
5. Có server sync và backup thì chỉ dùng khi biết rõ **server revision không cũ hơn edit local**; không tuyên bố khôi phục 100% nếu không có bản sao.
6. Xin đồng ý rõ trước khi thu logs chẩn đoán hoặc bất kỳ metadata nhận diện nào, theo chính sách riêng tư và quyền truy cập tối thiểu.

**Không có phép đo nào hồi sinh được dữ liệu đã bị xóa khỏi thiết bị mà không có bản sao.** Việc đầu tiên là **ngăn thiệt hại tiếp tục** và xác định nguồn dữ liệu còn lại.

## 4. Thiết kế bộ ghi chú mẫu có bất biến rõ ràng

Để xác minh bản sửa, nhóm cần bộ dữ liệu có thể **kiểm trước update, sau update, sau process death và sau sync**. Không dùng dữ liệu cá nhân thật làm fixture CI.

### 4.1. Snapshot T0 trước khi cài hotfix

Giả định account `A` và `B` được quản lý độc lập; app hiện dùng Room schema **v7**, chuẩn bị nâng lên **v8**. Các nội dung dưới đây hoàn toàn giả định.

| Owner | Note ID | Tiêu đề | Body rút gọn | localRevision | Sync state | Ý nghĩa |
| --- | --- | --- | --- | ---: | --- | --- |
| A | `a01` | Ôn Kotlin | Flow và State | 5 | `SYNCED` | Đã đồng bộ lên server. |
| A | `a02` | Sửa offline | Đừng mất dòng này | 3 | `PENDING` | **Chỉ mới lưu local**, chưa ACK v3. |
| A | `a03` | Checklist | Test migration | 1 | `SYNCED` | Không được biến mất khi update. |
| B | `b01` | Ghi chú riêng B | Không thuộc A | 4 | `SYNCED` | Kiểm phân vùng tài khoản. |

Trước upgrade, outbox có **một operation**:

```text
operationId: op-a02-v3
ownerId:     A
noteId:      a02
revision:    3
kind:        UPSERT
state:       PENDING
```

**Bất biến T0:** account A có `{a01,a02,a03}`, B có `{b01}`; `a02` revision 3 vẫn có body **“Đừng mất dòng này”** và `op-a02-v3` chưa mất. Tổng toàn DB có **bốn note**, nhưng dùng count 4 một mình không đủ để chứng minh mọi ID/owner còn đúng.

### 4.2. Timeline kiểm chứng bản sửa v8

```text
T0  Bản 410 / Room schema v7.
    A có a01,a02,a03; B có b01.
    Outbox còn op-a02-v3.

T1  Cài update bản 411 / Room schema v8
    giữ nguyên applicationId, signing identity phù hợp.
    Offline, không cho server can thiệp.

T2  Force-stop/kết thúc process có kiểm soát,
    mở app lại ở account A.
    Đọc Room và danh sách Compose.

T3  A sửa a02 thành "Đừng mất dòng này - bản mới".
    Lưu local thành revision 4 và thêm op-a02-v4.
    Vẫn offline. Tắt/mở lại app.

T4  Có mạng, Worker gửi các op.
    ACK cũ v3 có thể đến sau khi local đã lên v4.
    ACK v3 tuyệt đối không mark a02 v4 là SYNCED.

T5  ACK đúng op-a02-v4 được xử lý.
    A vẫn có a01,a02,a03, body a02 là bản mới.
    B login chỉ thấy b01, không thấy note của A.
```

Đây là **timeline chính** dùng trong bài tập. Những ca “xóa ghi chú có chủ đích”, “thiếu disk” hoặc “xung đột server” ở các mục sau là **ca độc lập**, không tự thay dữ kiện T0–T5.

### 4.3. Mỗi điểm phải kiểm gì?

| Điểm | Room/DB | Outbox/sync | Compose/UI | Bằng chứng |
| --- | --- | --- | --- | --- |
| T0 | Đúng ID, owner, body, revision. | `op-a02-v3` tồn tại. | A thấy a01/a02/a03. | Snapshot fixture. |
| T1 | v7→v8 không làm mất ID/body. | Operation pending còn. | App khởi động không crash. | Migration test + file DB query. |
| T2 | Dữ liệu sống qua process death. | Pending còn sau reopen. | A nhìn thấy a02 với body cũ. | File-backed DB + Activity launch. |
| T3 | `a02.localRevision=4`, body mới. | `op-a02-v4` tồn tại, v3 chưa bị drop trước ACK. | “Đã lưu trên thiết bị”, “Chờ đồng bộ”. | Transaction assertions. |
| T4 | Local rev4 **không bị đổi về rev3**. | ACK v3 chỉ giải quyết op v3. | Không nói “Đã đồng bộ” khi v4 pending. | Fake backend + reorder ACK. |
| T5 | Local body/rev đúng, owner giữ nguyên. | Khi ACK v4 hợp lệ, pending op v4 được xóa. | UI báo synced sau ACK đúng rev. | Worker integration + UI state. |

**Không đợi tất cả các test này chạy trong một UI test**: tách test Room migration, repository transaction, Worker/HTTP idempotency, ViewModel state và end-to-end upgrade. Sau đó giữ vài E2E đại diện để chứng minh các lớp kết nối đúng.

### 4.4. Chụp snapshot và đối chiếu thông minh

Trong **test fixture**, có thể đọc trực tiếp nội dung để đối chiếu:

```kotlin
data class NoteSnapshot(
    val ownerId: String,
    val id: String,
    val body: String,
    val localRevision: Long,
    val syncState: String
)

fun assertNoteUnchanged(
    before: NoteSnapshot,
    after: NoteSnapshot
) {
    check(before.ownerId == after.ownerId)
    check(before.id == after.id)
    check(before.body == after.body)
    check(before.localRevision == after.localRevision)
}
```

Đoạn này chỉ là helper cho **fixture trước/sau upgrade**, không thể dùng `assertNoteUnchanged` để so T0 với T3 vì **người dùng cố ý sửa body/revision**. Khi có mutation chủ đích, so theo **đường lịch sử hợp lệ** (revision tăng, body mới theo event, outbox tương ứng), không ép tất cả fields bất biến tuyệt đối.

Trong production telemetry, **không đẩy toàn bộ snapshot hoặc hash của nội dung note** lên server chỉ để đo. Hash của văn bản ngắn có thể bị đoán nội dung bằng dictionary attack, còn note ID/account ID có thể là dữ liệu nhận diện. Chỉ giữ nội dung thật trong kho dữ liệu chính đáng của sản phẩm, không trong crash logs hoặc analytics.

## 5. Room migration và process death: kiểm bản ghi còn trên đĩa

### 5.1. Đừng nhầm giữ UI state với giữ dữ liệu

Compose `remember`/`rememberSaveable` và `SavedStateHandle` phục hồi **trạng thái giao diện nhỏ**, không phải kho lưu trữ bền cho hàng nghìn ghi chú. Room là nguồn dữ liệu cục bộ mà repository/Flow đọc lại sau app restart.

Sau khi cài phiên bản mới:

- `SQLite/Room` phải mở được database file cũ.
- Schema mới phải chứa đủ dữ liệu, đúng quan hệ khóa và semantics.
- Outbox/tombstone/revision chưa ACK không bị lọc hoặc delete.
- ViewModel khởi tạo lại phải đọc Room theo **đúng owner/session**, không tạo list giả trống rồi coi dữ liệu đã mất.
- Khi database đang migrate, UI phải hiển thị loading/error một cách trung thực; không nói “Không có ghi chú” khi query chưa chạy.

### 5.2. Ví dụ schema nâng v7→v8 an toàn

Giả sử bản v8 chỉ **bổ sung** trường metadata tùy chọn `lastSyncedAt` vào bảng `notes`. Vì dữ liệu cũ không có timestamp này, kiểu mới nên nullable:

```sql
-- SQL minh họa cho một migration v7 -> v8
ALTER TABLE notes
ADD COLUMN lastSyncedAt INTEGER;
```

Trong Kotlin entity phiên bản mới:

```kotlin
// Một phần Entity, chỉ để chỉ ra default của column mới.
val lastSyncedAt: Long? = null
```

**Không** gán cùng một timestamp hiện tại cho tất cả bản ghi cũ rồi coi chúng đã sync. Với `a02` đang pending, `lastSyncedAt=null` là hợp lý cho phần metadata mới, nhưng **syncState=PENDING** và outbox vẫn phải giữ nguyên. Nếu migration thêm cột `NOT NULL`, phải có default SQL tương thích với entity/schema export và policy nghiệp vụ; đừng dùng `0` như một dấu `SYNCED` khi không có ACK.

Đoạn triển khai Room migration (minh họa **Room 2.x API dựa trên SupportSQLiteDatabase**):

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_7_8 = object : Migration(7, 8) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes ADD COLUMN lastSyncedAt INTEGER"
        )
    }
}
```

**Tương thích phiên bản:** Room 2.7/2.8 có API migration mới dựa trên `SQLiteConnection` và những biến thể constructor cũ có thể deprecated; **Room 3.x/room3** dùng API/dependency namespace khác. Không trộn code hai thế hệ và mong biên dịch. Chọn snippet tương ứng Room đang dùng; đây là logic SQL minh họa, **không phải patch cho một project chưa biết schema**. Sau migration phải dùng exported schema để kiểm tra đúng hình dạng bảng, index, foreign keys và data.

### 5.3. Test migration phải so từng ID/owner và outbox

Room cung cấp **MigrationTestHelper** cùng schema export/history để mở database ở schema cũ rồi chạy migration/validate. Với NotePocket:

```text
1. Tạo file database fixture v7 (không dùng dữ liệu thật).
2. Insert a01,a02,a03 của A, b01 của B.
3. Insert outbox op-a02-v3 với owner A/rev3.
4. Đóng v7 database.
5. Mở bằng Room v8 và MIGRATION_7_8.
6. Xác nhận schema hợp lệ, không destructive fallback.
7. Query đúng các note ID/owner/body/revision.
8. Kiểm op-a02-v3 vẫn còn, syncState=PENDING.
9. Đóng/mở lại file DB để chứng minh dữ liệu bền trên đĩa.
```

Một test chỉ có `assertEquals(4, notesDao.count())` là **không đủ**, vì có thể note của B bị copy sang A hoặc a02 bị thay body. Kiểm **tập khóa ghép (ownerId, noteId)** và trạng thái/outbox.

### 5.4. Destructive migration và fallback recovery không phải fix

```kotlin
// PHẢN MẪU đối với dữ liệu ghi chú người dùng:
Room.databaseBuilder(
    context,
    NotePocketDatabase::class.java,
    "notes.db"
).fallbackToDestructiveMigration()
```

Khi không có đường migrate hợp lệ, fallback có thể **xóa bảng/dữ liệu** để dựng schema mới. Cách này có thể chấp nhận trong **test DB thuần cache có thể tái tạo**, nhưng không nên dùng cho **ghi chú offline chưa backup**.

Tương tự, đừng sửa crash `SQLiteException` bằng:

```kotlin
// Không dùng như chiến lược khôi phục note thật:
context.deleteDatabase("notes.db")
```

Nếu dữ liệu đã mất ở bản 410, hãy xác minh có backup/server version hợp lệ và kế hoạch phục hồi có consent; bản 411 **không thể bảo đảm tái tạo** note local-only đã bị xóa nếu không có bản sao.

### 5.5. Phải thử cả “đóng mở app” lẫn “process death”

- **Configuration change:** quay màn, Activity recreate, ViewModel có thể giữ state tùy scope.
- **App process death:** hệ thống kill process, mọi object in-memory/CoroutineScope biến mất; database file vẫn phải tồn tại.
- **Force-stop:** có ảnh hưởng đến scheduling background work; sau force-stop, cần app được mở lại và WorkManager scheduling khôi phục theo hành vi hệ thống, không đoán Worker sẽ tự chạy ngay lập tức.
- **App update:** APK được nâng đúng package/signing lineage; database file được giữ, Room migration chạy.
- **Uninstall/Clear storage:** **khác hoàn toàn** update; có thể xóa local DB. Không dùng thao tác này để chứng minh dữ liệu được giữ sau upgrade.

Một **Room in-memory DB** phù hợp kiểm transaction/DAO nhanh, nhưng **không thể** chứng minh note sống qua process death hay version upgrade. Dùng **file-backed database** riêng và giữ dữ liệu fixture từ bản cũ tới bản mới khi kiểm nội dung “không mất note”.

## 6. Lưu note và outbox trong cùng Room transaction

Bản sửa crash ở `EditNoteScreen` cần chứng minh lưu **bền và nguyên tử**: khi người dùng thấy “Đã lưu trên thiết bị”, cả note mới lẫn operation cần đồng bộ đã được commit cùng nhau. Không được có trạng thái “note đã ghi, outbox mất” do app crash giữa hai lệnh độc lập.

### 6.1. Mô hình dữ liệu minh họa đủ để kiểm bất biến

Đây là **khung Room 2.x có `@Upsert`**. App thật cần schema/DAO và version dependencies phù hợp, indexes, encryption/backup policy, account source và các fields nghiệp vụ khác. Tên table/column và data classes được định nghĩa đồng nhất trong ví dụ.

```kotlin
// data/NoteEntity.kt — mô hình giả cho bài học
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["ownerId", "id"]
)
data class NoteEntity(
    val ownerId: String,
    val id: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val serverRevision: Long?,
    val syncState: String,       // "PENDING" / "SYNCED"
    val deleted: Boolean = false,
    val lastSyncedAt: Long? = null
)

@Entity(
    tableName = "outbox_ops",
    indices = [
        Index(
            value = ["ownerId", "noteId", "revision"],
            unique = true
        )
    ]
)
data class OutboxOperation(
    @PrimaryKey val operationId: String,
    val ownerId: String,
    val noteId: String,
    val revision: Long,
    val kind: String,           // "UPSERT", "DELETE"...
    val payload: String         // protected, not sent to logs
)
```

`ownerId` được đặt trong primary key note để khóa `id` chỉ có nghĩa trong phạm vi tài khoản; cần bổ sung unique constraints/foreign keys/business rules nếu product yêu cầu. `payload` trong DB là dữ liệu người dùng, **không log hoặc đẩy vào crash reporting**. Ở production, có thể chọn cách xây payload khi gửi từ snapshot/changeset thay vì lưu toàn bộ body ở outbox; vẫn phải bảo đảm mỗi op có nội dung ổn định khi retry và đủ dữ liệu để đồng bộ.

Trong schema minh họa, `notes.syncState` lưu bền hai trạng thái **PENDING/SYNCED**. `SENDING` ở UI/WorkManager là trạng thái **tạm thời**; nếu sản phẩm thật ghi `SENDING` xuống DB, điều kiện `syncState = 'PENDING'` ở DAO xử lý ACK phía dưới phải được điều chỉnh tương ứng và cần recovery khi Worker chết giữa chừng. Không được để note kẹt vĩnh viễn ở `SENDING` rồi bỏ outbox.

### 6.2. DAO phục vụ truy vấn theo chủ sở hữu và ACK đúng revision

```kotlin
// data/NoteDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE ownerId = :ownerId AND id = :id LIMIT 1"
    )
    suspend fun find(ownerId: String, id: String): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "UPDATE notes SET syncState = 'SYNCED', " +
            "serverRevision = :serverRevision, " +
            "lastSyncedAt = :syncedAt " +
            "WHERE ownerId = :ownerId AND id = :id " +
            "AND localRevision = :expectedLocalRevision " +
            "AND syncState = 'PENDING'"
    )
    suspend fun markSyncedIfCurrent(
        ownerId: String,
        id: String,
        expectedLocalRevision: Long,
        serverRevision: Long,
        syncedAt: Long
    ): Int

    @Query("SELECT * FROM notes WHERE ownerId = :ownerId")
    suspend fun allForOwner(ownerId: String): List<NoteEntity>
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(op: OutboxOperation)

    @Query(
        "SELECT * FROM outbox_ops " +
            "WHERE ownerId = :ownerId " +
            "ORDER BY noteId ASC, revision ASC"
    )
    suspend fun pending(ownerId: String): List<OutboxOperation>

    @Query(
        "DELETE FROM outbox_ops " +
            "WHERE ownerId = :ownerId AND operationId = :opId"
    )
    suspend fun deleteAcked(ownerId: String, opId: String): Int
}
```

`markSyncedIfCurrent` dùng điều kiện **owner + ID + local revision**. Nếu Worker nhận ACK `op-a02-v3` sau khi A đã lưu rev4, update sẽ trả **0** và không đổi rev4 thành `SYNCED`. Sau khi server đã xác nhận op v3, vẫn có thể xóa **đúng outbox op v3**, nhưng **không xóa op v4**.

### 6.3. Database và transaction giữ hai bảng nhất quán

```kotlin
// data/NotePocketDatabase.kt
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxOperation::class],
    version = 8,
    exportSchema = true
)
abstract class NotePocketDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
```

```kotlin
// data/LocalNoteRepository.kt
import androidx.room.withTransaction

data class LocalSaveResult(
    val ownerId: String,
    val noteId: String,
    val revision: Long,
    val operationId: String
)

class LocalNoteRepository(
    private val db: NotePocketDatabase,
    private val currentOwner: () -> String,
    private val newOperationId: () -> String
) {
    suspend fun save(
        noteId: String,
        title: String,
        body: String
    ): LocalSaveResult {
        // Owner đến từ session đã xác thực trong repository,
        // KHÔNG lấy tùy ý từ tham số Compose UI.
        val owner = currentOwner()

        return db.withTransaction {
            // Trong app thật còn phải khóa/kiểm session epoch
            // nếu user có thể logout trong khi save đang chạy.
            require(currentOwner() == owner)

            val old = db.noteDao().find(owner, noteId)
            val nextRevision = (old?.localRevision ?: 0L) + 1L
            val operationId = newOperationId()

            db.noteDao().upsert(
                NoteEntity(
                    ownerId = owner,
                    id = noteId,
                    title = title,
                    body = body,
                    localRevision = nextRevision,
                    serverRevision = old?.serverRevision,
                    syncState = "PENDING",
                    deleted = false,
                    lastSyncedAt = old?.lastSyncedAt
                )
            )

            db.outboxDao().insert(
                OutboxOperation(
                    operationId = operationId,
                    ownerId = owner,
                    noteId = noteId,
                    revision = nextRevision,
                    kind = "UPSERT",
                    payload = body
                )
            )

            LocalSaveResult(
                ownerId = owner,
                noteId = noteId,
                revision = nextRevision,
                operationId = operationId
            )
        }
    }
}
```

**Ý nghĩa kiểm thử:**

- Nếu `outboxDao.insert()` lỗi, Room `withTransaction` **rollback cả note upsert và outbox insert**. UI không được báo “đã lưu” khi transaction thất bại.
- Nếu app/process kết thúc **sau commit**, note và operation phải tồn tại trên file DB khi app mở lại.
- `operationId` phải được tạo **một lần mỗi local mutation**, lưu vào outbox và **giữ nguyên** cho mọi retry của mutation đó. `newOperationId()` chỉ chạy trong tạo op mới, không chạy mỗi HTTP retry.
- `ownerId` phải đến từ active session/repository có xác thực; cần cơ chế **session epoch/cancel** để callback của account A không áp vào UI của B. Điều kiện `currentOwner()==owner` ở đầu transaction giảm một lớp rủi ro nhưng **không phải** giải pháp toàn diện cho mọi race logout.
- Mô hình `payload=body` chỉ minh họa. Để sync đúng **title, body, deleted, attachments**, operation payload/schema thật phải có đủ dữ liệu **của revision đó** hoặc có snapshot versioned phù hợp; không gửi một payload body thiếu field rồi ghi đè toàn bộ bản server.
- Nếu đồng thời có delete, dùng **tombstone và operation DELETE** có định danh; không phục hồi note xóa có chủ đích chỉ vì bài kiểm count.

**Vấn đề chính của câu hỏi bài học là tính nguyên tử và giữ revision, không phải bắt học viên copy nguyên mô hình giản lược này vào production.** Sản phẩm thật cần kiểm schema export/migrations, API contract, encryption/retention và cách xử lý multi-device conflict.

### 6.4. Phân biệt lỗi save thật với lỗi hiển thị

Một test giả lập `outbox insert` thất bại cần assert:

```text
Before: note a02 revision=3, outbox có op-a02-v3.
Action:  lưu sửa body mới, insert outbox cho rev4 lỗi.
After:  Room a02 vẫn rev3/body cũ;
        không có op-a02-v4;
        UI báo Lưu thất bại và giữ nội dung draft.
Không được: UI báo "Đã lưu trên thiết bị".
```

Trong UI, draft chưa commit có thể giữ trong ViewModel/`SavedStateHandle` cho trải nghiệm ngắn hạn theo policy, nhưng **không được hứa đã lưu bền** nếu database chưa ghi. Nếu UI muốn hỗ trợ khôi phục draft sau process death, cần **một lưu trữ bền riêng** có kiểm quyền/dung lượng, không chỉ `remember`.

## 7. WorkManager: chứng minh retry không xóa bản sửa mới

Bản 411 cần chứng minh khi mạng trở lại, Worker không làm mất ghi chú đã được sửa offline. Worker là **cơ chế điều phối tác vụ bền**, nhưng không thay transaction/revision/idempotency của dữ liệu.

### 7.1. Các giai đoạn cần chứng minh

```mermaid
sequenceDiagram
    participant UI as Compose / ViewModel
    participant DB as Room (note + outbox)
    participant WM as WorkManager
    participant API as Backend

    UI->>DB: Save a02 rev3 + op-a02-v3 (atomic)
    DB-->>UI: Local commit success
    UI-->>UI: Đã lưu trên thiết bị / Chờ đồng bộ
    UI->>DB: Save a02 rev4 + op-a02-v4 (atomic)
    DB-->>UI: Local commit success
    WM->>DB: Read pending op v3
    WM->>API: Send v3, idempotencyKey=op-a02-v3
    API-->>WM: ACK v3
    WM->>DB: Consume op v3; do not mark rev4 SYNCED
    WM->>DB: Read pending op v4
    WM->>API: Send v4, idempotencyKey=op-a02-v4
    API-->>WM: ACK v4
    WM->>DB: Mark rev4 SYNCED + consume op v4 (atomic)
    DB-->>UI: Flow emits latest state
```

**Nếu server ACK v3 đến rất muộn**, tuyệt đối không cho nó ghi đè body/revision v4 của local. Nếu server nhận request v3 rồi response bị mất, retry lại **cùng operationId v3** phải có kết quả idempotent từ backend; không tạo hai ghi chú mới hoặc tăng revision server tùy ý.

### 7.2. Áp ACK với điều kiện đúng revision

Phác thảo đường xử lý khi backend **đã trả ACK hợp lệ cho đúng operationId**:

```kotlin
import androidx.room.withTransaction

data class ServerAck(
    val operationId: String,
    val serverRevision: Long,
    val accepted: Boolean
)

suspend fun applyAcceptedAck(
    db: NotePocketDatabase,
    op: OutboxOperation,
    ack: ServerAck,
    syncedAt: Long
) {
    require(ack.operationId == op.operationId)
    require(ack.accepted)

    db.withTransaction {
        val updated = db.noteDao().markSyncedIfCurrent(
            ownerId = op.ownerId,
            id = op.noteId,
            expectedLocalRevision = op.revision,
            serverRevision = ack.serverRevision,
            syncedAt = syncedAt
        )
        // updated = 0 có thể đúng nếu user đã sửa lên
        // revision mới hơn trong lúc request cũ in flight.
        check(updated in 0..1)

        // Chỉ xóa operation đã được server ACK.
        val removed = db.outboxDao().deleteAcked(
            ownerId = op.ownerId,
            opId = op.operationId
        )
        check(removed == 1)
    }
}
```

Cần phân biệt **ACK accepted** với **409 Conflict, 401 Unauthorized, 5xx**: đoạn trên **chỉ được gọi khi ACK thành công đã xác thực**. Với response conflict cần policy merge/resolve; không tự đánh dấu `SYNCED`. Trong production, serverRevision có thể gắn với **một event/aggregate** có version semantics riêng, phải xác thực với API contract.

### 7.3. Network constraint, retry và outbox bền

```kotlin
// Mẫu enqueue worker (nhớ import các WorkManager APIs).
val request = OneTimeWorkRequestBuilder<NotesSyncWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30,
        TimeUnit.SECONDS
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "notes-sync",
    ExistingWorkPolicy.KEEP,
    request
)
```

Đoạn này chỉ minh họa **lệnh enqueue**; `NotesSyncWorker`, `TimeUnit`, `BackoffPolicy`, `ExistingWorkPolicy` và các class cần import/version dependencies đúng trong dự án. Chạy một unique Worker giúp tránh nhiều lệnh drain đồng thời, **không thay** dữ liệu outbox bền. Nếu app có multi-account/sync scopes, thiết kế unique work và owner isolation cho phù hợp, không để account B drain outbox A.

**Race khi dùng `ExistingWorkPolicy.KEEP`:** một local save mới có thể thêm op vào Room **đúng lúc Worker đang chạy**. Lệnh enqueue kế tiếp với `KEEP` có thể không tạo WorkRequest mới trong khi request cũ còn active; nếu Worker vừa đọc hết queue rồi kết thúc, op mới có thể bị bỏ chờ rất lâu. Cần thiết kế **drain-loop có kiểm tra queue lại**, trigger đáng tin khi save/startup/connectivity và cơ chế schedule lại khi còn pending operations. Dữ liệu outbox trong Room mới là nguồn sự thật, không dựa vào số WorkRequests đã enqueue để chứng minh mọi note đã sync.

Các bất biến:

- **Offline:** WorkRequest chờ network; user vẫn đọc/sửa note local.
- **Retryable failure:** `IOException`/5xx → `Result.retry()` với backoff, outbox vẫn còn; không xóa operation chỉ vì request đã được gửi.
- **Permanent auth error:** không retry mù vô hạn; giữ op local, yêu cầu login hoặc xử lý quyền, không chuyển note sang SYNCED.
- **Cancellation:** giữ `CancellationException`, không nuốt để báo `Result.success()` giả. Nếu bị stop giữa request và ACK, retry cùng op ID phải an toàn.
- **Server accepts, response lost:** có idempotency key, retry cùng key cho cùng nội dung/revision; server không nhân đôi mutation.
- **Newer local edit while in flight:** ACK cũ không ghi đè `localRevision` mới; operation mới phải còn và được gửi sau.
- **No session:** không xử lý outbox của tài khoản không xác thực; sau login thích hợp hãy lên lịch lại mà **không xóa pending data**.

### 7.4. Tại sao `Result.success()` chưa đủ?

Một Worker có thể trả `Result.success()` vì không thấy mạng cần xử lý, nhưng dữ liệu local vẫn còn `PENDING`. Để xác minh end-to-end:

```text
Expected a02 localRevision=4
→ outbox op-a02-v4 persisted
→ request op-a02-v4 sent
→ backend ACK op-a02-v4 + serverRevision
→ local DB updates ONLY a02 rev4
→ op-a02-v4 removed after ACK
→ Compose observes Room Flow and shows SYNCED
```

Nếu một bước không được chứng minh, không kết luận “đã đồng bộ”. Đừng đánh đồng **WorkRequest state SUCCEEDED** với **backend mutation đã lưu bền và đúng nội dung**.

### 7.5. Pull response cũ không được xóa pending local edit

Một bug khác thường gặp sau hotfix: Worker fetch server snapshot, sau đó chạy `dao.clearAndInsert(serverNotes)`. Nếu a02 chỉ có local rev4 còn server đang rev3, thao tác này sẽ ghi **server bản cũ đè local** và xóa op rev4.

Policy an toàn phải định nghĩa trước:

- Nếu local có pending mutation, **giữ local draft** và outbox khi pull server snapshot.
- Server conflict (ví dụ hai thiết bị sửa cùng note) phải đi qua **conflict resolution** có version/causal order; không blind last-write-wins theo đồng hồ điện thoại thiếu tin cậy.
- Nếu có delete tombstone, không reintroduce note đã bị xóa chủ đích chỉ vì server snapshot cũ.
- Sau merge, UI có thể hiển thị **Cần giải quyết xung đột** thay vì âm thầm mất một phiên bản.

**Không có một policy merge đúng cho mọi sản phẩm.** Bài yêu cầu học viên nhận ra **giữ dữ liệu cục bộ chưa ACK là guardrail bắt buộc**; còn chọn server-authoritative, CRDT, revision check hay merge thủ công là quyết định API/UX riêng.

## 8. Compose, ViewModel và Flow: không hiển thị “rỗng” khi note vẫn còn

Dữ liệu Room có thể tồn tại nhưng màn hình trả empty state vì filter, lifecycle, session hoặc bug mapping. Kiểm UI là **một tầng riêng**.

### 8.1. Một trạng thái UI có nguồn dữ liệu rõ

```kotlin
data class NoteEditorUiState(
    val noteId: String = "",
    val draftBody: String = "",
    val isLoading: Boolean = true,
    val localSaveStatus: LocalSaveStatus =
        LocalSaveStatus.UNSAVED,
    val syncState: SyncUiState = SyncUiState.PENDING,
    val errorMessage: String? = null
)

enum class LocalSaveStatus {
    UNSAVED,
    SAVING,
    SAVED,
    FAILED
}

enum class SyncUiState {
    PENDING,
    SENDING,
    SYNCED,
    NEEDS_ACTION
}
```

Trong ViewModel, UI state được cập nhật **sau kết quả repository**, không giả định nhấn nút là đã commit:

```kotlin
// Mảnh ViewModel minh họa, cần viewModelScope,
// StateFlow và repository ở dự án thật.
fun onSaveClicked() {
    val draft = uiState.value.draftBody
    val id = uiState.value.noteId
    val eventVersion = ++saveEventVersion

    viewModelScope.launch {
        uiState.update {
            it.copy(
                localSaveStatus = LocalSaveStatus.SAVING,
                errorMessage = null
            )
        }
        try {
            repository.save(
                noteId = id,
                title = "Tiêu đề đã nhập",
                body = draft
            )
            uiState.update {
                // Không ghi đè draft vừa thay đổi trong
                // lúc coroutine save cũ đang chạy.
                if (saveEventVersion != eventVersion ||
                    it.draftBody != draft
                ) {
                    it
                } else {
                    it.copy(
                        localSaveStatus = LocalSaveStatus.SAVED,
                        syncState = SyncUiState.PENDING
                    )
                }
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            uiState.update {
                // Lỗi từ một lượt save cũ không được ghi
                // đè trạng thái của lượt save/draft mới.
                if (saveEventVersion != eventVersion ||
                    it.draftBody != draft
                ) {
                    it
                } else {
                    it.copy(
                        localSaveStatus = LocalSaveStatus.FAILED,
                        errorMessage = "Không lưu được trên thiết bị"
                    )
                }
            }
        }
    }
}
```

Đây là **khung giải thích event race**, không phải ViewModel copy độc lập: cần định nghĩa `uiState`, `repository`, `saveEventVersion` và source title thật. `saveEventVersion` phải được cập nhật/quan sát đúng **một luồng sự kiện hoặc cơ chế đồng bộ**; nếu cho các coroutine đồng thời sửa biến thiếu đồng bộ sẽ tạo bug khác. Lệnh save hoàn thành lúc người dùng đã gõ tiếp không nên tự gắn chữ “SAVED” cho **draft chưa được lưu**. Trong app thật, dùng **revision của draft** để chứng minh UI trạng thái ứng với đúng payload.

### 8.2. Phân biệt empty state và loading/error

Một Composable route minh họa:

```kotlin
@Composable
fun NotesListBody(
    state: NotesListUiState
) {
    when {
        state.isLoading -> Text("Đang tải ghi chú…")
        state.loadError != null -> Text(
            "Không đọc được ghi chú, thử lại"
        )
        state.visibleNotes.isEmpty() -> Text(
            "Không có ghi chú khớp bộ lọc"
        )
        else -> LazyColumn {
            items(
                items = state.visibleNotes,
                key = { it.id }
            ) { note ->
                Text(note.title)
            }
        }
    }
}
```

`NotesListUiState` là model cần định nghĩa trong dự án, ít nhất có `isLoading`, `loadError`, `visibleNotes`. Dùng `collectAsStateWithLifecycle()` cho StateFlow ở Android Compose route phù hợp. Không biến `IOException`/migration error thành `emptyList()` rồi thông báo “Không có ghi chú”: người dùng có thể tưởng dữ liệu đã mất trong khi database chỉ đang lỗi đọc.

### 8.3. Bộ kiểm UI gắn với dữ liệu thật và fixture

Với timeline T0–T5:

- Khi mở danh sách ở **A**, trong trạng thái không filter, phải thấy `a01,a02,a03`.
- Mở editor `a02`, nội dung sau upgrade/restart là **“Đừng mất dòng này”** ở T1/T2.
- Sau local save T3, editor vẫn có **“Đừng mất dòng này - bản mới”** khi process restart; trạng thái **SAVED / PENDING**.
- ACK rev3 ở T4 không được đổi `PENDING` của rev4 thành `SYNCED`.
- Khi ACK rev4 ở T5, UI báo synced, content vẫn nguyên.
- Logout A/login B: B thấy `b01`, không thấy `a01,a02,a03`; trở lại A vẫn thấy note A.
- Empty-state sau search không được chứng minh mất note nếu filter đang bật; khi cần xác minh data, test DAO query trực tiếp.

Sử dụng `testTag` để định danh các row theo note ID giả và dùng semantics assertions trong Compose UI test. Tuy nhiên **`LazyColumn` chỉ compose các item trong viewport**; `assertDoesNotExist()` trên item chưa cuộn không chứng minh dữ liệu không tồn tại trong Room. Test data integrity phải kiểm repository/DAO riêng.

## 9. Ma trận kiểm thử trước phát hành: lỗi cũ và rủi ro mất note

Bản sửa cần được kiểm **ở đúng lớp**, chứ không tập trung tất cả vào một test UI dài và flaky. Có ít nhất năm tầng: unit, Room migration/repository, Worker/backend, Compose UI và device upgrade end-to-end.

### 9.1. Những công cụ và giới hạn

| Tầng | Công cụ Android | Chứng minh được | Không tự chứng minh |
| --- | --- | --- | --- |
| Domain/unit | JUnit, `kotlinx-coroutines-test`, fake clock. | Revision, conflict policy, state transitions. | DB commit sống qua kill. |
| Room DAO/transaction | Room in-memory hoặc file-backed DB, instrumentation. | Local atomicity, owner query, outbox. | Server idempotency nếu chưa fake/contract-test. |
| Migration | Room `MigrationTestHelper`, exported schemas. | v7→v8 schema hợp lệ và dữ liệu preserved. | Toàn bộ app flows sau install. |
| Worker/integration | `work-testing`, fake backend và constraints. | Retry/ACK, operationId, queued work. | Real Play distribution và mọi network environment. |
| Compose | `createComposeRule`, `createAndroidComposeRule`. | UI phản hồi state, lưu lỗi, filter, session. | DB file survival nếu chỉ fake repository. |
| End-to-end upgrade | Thiết bị/emulator có file DB từ bản cũ, APK update signer tương thích. | App upgrade/relaunch, UI+DB+sync integration. | Mọi thiết bị/người dùng thực. |
| Canary production | Android vitals/Crashlytics, aggregate signals, support reports. | Tỷ lệ lỗi và xu hướng khi thật có người sử dụng. | Không thể chứng minh không mất **bất kỳ** note nào. |

### 9.2. Các trường hợp bắt buộc (test matrix)

| ID | Tình huống / dữ kiện | Điều phải assert | Tầng chính |
| --- | --- | --- | --- |
| `V01` | Reproduce crash `NP-428` ở bản 410. | Crash xuất hiện với fixture kiểm soát. | Device regression baseline. |
| `V02` | Cùng flow trên 411. | Không crash/ANR; editor vẫn có nội dung. | Device + UI. |
| `V03` | Upgrade Room v7→v8 khi offline. | Không mất `a01,a02,a03,b01`. | Migration/file DB. |
| `V04` | `a02` pending rev3 trước upgrade. | `op-a02-v3` vẫn tồn tại sau migration. | Migration + outbox. |
| `V05` | App khởi động lại, không có mạng. | Đọc `a02` body cũ trực tiếp từ Room. | File-backed DB. |
| `V06` | Kill process sau transaction commit. | Note và outbox đều tồn tại. | File-backed DB. |
| `V07` | Crash trước commit transaction. | Không có trạng thái ghi **nửa note/nửa op**. | Repository/transaction. |
| `V08` | Inject outbox insert failure. | Rollback note upsert; UI không báo SAVED. | Repository + ViewModel. |
| `V09` | T3 sửa `a02` rev4 offline. | Body mới + op rev4, local saved/pending. | Repository + UI. |
| `V10` | Sau T3, kill/reopen vẫn offline. | Body rev4 đúng, outbox v4 còn. | Device/process death. |
| `V11` | ACK v3 đến sau local rev4. | Không đánh dấu rev4 SYNCED. | Worker/DAO. |
| `V12` | ACK v4 thành công. | Chỉ op v4 được consume; rev4 SYNCED. | Worker/DAO. |
| `V13` | Server accept v4 nhưng response mất. | Retry cùng `operationId` không duplicate mutation. | Fake backend/contract. |
| `V14` | HTTP 503/timeout. | `Result.retry()` phù hợp; không xóa op. | Worker. |
| `V15` | Auth 401 sau logout. | Giữ outbox đúng owner, chờ login/khắc phục. | Session + Worker. |
| `V16` | A logout, B login. | UI B không thấy note A, DB A vẫn nguyên. | DAO + UI. |
| `V17` | Callback search request A trả sau login B. | Không render dữ liệu A cho B. | ViewModel/Flow. |
| `V18` | Filter search ẩn a02. | Clearing filter hiện lại, DB không thay. | Compose + DAO. |
| `V19` | DB read lỗi. | UI hiển thị load error, không nói “0 ghi chú”. | ViewModel/UI. |
| `V20` | Pull server rev3 trong khi local rev4 pending. | Không overwrite local rev4/body. | Repository conflict. |
| `V21` | Intentional delete của a03 (ca độc lập). | Tombstone/outbox DELETE, không coi là leak data. | Repository/Worker. |
| `V22` | Worker chạy lại sau process stop. | Durable outbox còn cho retry, không drop. | File DB + WorkManager. |
| `V23` | Điều kiện mạng metered/offline. | Không yêu cầu mạng để save/read local. | Device. |
| `V24` | Storage full khi save. | Không false “Đã lưu”; draft còn khi còn khả năng. | Repository/UI. |
| `V25` | Nhiều lần nhấn Lưu liên tiếp. | Revision tăng tuần tự, ACK cũ không override mới. | Transaction/race test. |
| `V26` | Content chứa dấu, emoji và Unicode dài. | Body vẫn đúng sau migration/restart. | DB/device. |
| `V27` | Import/backup có version cũ (ca độc lập). | Đọc/validate trước write, không wipe ghi chú hiện có. | Data transfer tests. |
| `V28` | App không có external storage permission. | Ghi chú local vẫn đọc/lưu; export SAF theo URI. | Device. |
| `V29` | Release R8/minification khác debug. | Không lỗi mapping/serialization/Room do shrink. | Release-like test. |
| `V30` | Update bằng package/signing tương thích. | In-place upgrade giữ app data, không cần uninstall. | Play track/device. |
| `V31` | Android API/thiết bị RAM thấp. | Không thêm crash/ANR/mất state. | Device matrix. |
| `V32` | Crash analytics disabled/không consent. | Logic save vẫn đúng, telemetry không là điều kiện ghi. | Privacy + repository. |
| `V33` | Canary có crash giảm nhưng integrity anomaly. | Release decision **HALT/INVESTIGATE**, không GO. | Release gate. |
| `V34` | Gate pass, artifact đổi sau approval. | Không cho upload artifact chưa audit. | CI/release integrity. |
| `V35` | Save op mới ngay khi unique sync Worker đang kết thúc. | Pending op được Worker drain hoặc được schedule lại, không mắc kẹt vì `KEEP`. | WorkManager + Room race test. |

**Tối thiểu để xét GO:** `V01–V20` quan trọng nhất với sự cố này, đặc biệt `V03/V04/V08/V10/V11/V13/V16/V20`. Những ca độc lập không được làm mất trạng thái fixture timeline T0–T5.

### 9.3. Device upgrade đúng cách

Với bản cũ đã cài chứa dữ liệu fixture:

1. Chạy test trên máy/emulator riêng, cài build `410` **được ký bằng certificate tương thích** với bản `411`.
2. Khởi tạo các note, xác nhận local transaction và outbox ở v7.
3. **Cập nhật app lên 411 bằng đường update**, không uninstall/clear storage.
4. Khởi chạy lại, mở Room v8, đọc file DB và kiểm note IDs/owners/revisions.
5. Thử tắt process rồi mở lại; kiểm pending note vẫn còn.
6. Cho mạng trở lại với fake/test backend có kiểm soát; chạy các ca ACK cũ/mới.
7. Quan sát Compose, state và user interactions.
8. Lặp trên ít nhất một thiết bị low-memory/Android API phù hợp với users thật.

Nếu certificate cũ và mới không tương thích, `adb install -r` thất bại **trước khi đến bước migration**. Đừng xóa app để ép cài rồi tuyên bố đã kiểm upgrade. Dùng **internal testing track** hoặc bộ APK test cùng signing identity hợp lệ.

### 9.4. Test kết quả và expected value không được gắn cứng vào giờ thực

Trong asynchronous tests:

- Dùng fake clock khi cần `lastSavedAt`/`lastSyncedAt` thay vì `System.currentTimeMillis()` ngoài kiểm soát.
- Dùng test dispatcher/virtual time cho debounce/backoff logic tùy abstraction.
- Dùng WorkManager testing utilities để điều khiển constraints và worker execution; không `Thread.sleep(30000)` mong mạng thay đổi.
- Không xóa/recreate database giữa hai pha **before upgrade** và **after upgrade**; nếu cần fixture mới, dùng database/file **khác** cho ca độc lập.
- Không thực hiện restore server snapshot thật trong test khi muốn bảo đảm **note local-only** sống sót.

## 10. Staged rollout: giới hạn thiệt hại và tăng mức tiếp xúc có kiểm soát

Sau khi pre-release tests PASS, việc theo dõi production phải được thiết kế cho đúng câu hỏi “lỗi cũ đã giảm và ghi chú còn an toàn?”. Với NotePocket, một ca rủi ro mất dữ liệu phải có **mức ưu tiên cao hơn** việc một metric crash giảm đẹp.

### 10.1. Quy trình triển khai mẫu

Tỷ lệ sau là **chính sách giả định của nhóm**, không phải ngưỡng mặc định của Google Play:

| Giai đoạn | Tỷ lệ đủ điều kiện nhận update | Cửa sổ kiểm ban đầu | Quyết định |
| --- | ---: | --- | --- |
| Internal/closed testing | Nhóm test được chọn. | Trước production. | Test upgrade/data integrity đã PASS. |
| Canary production | **5%** | Tối thiểu **24 giờ** và đủ exposed users. | Chỉ tăng nếu crash/ANR/data guardrails đạt. |
| Mở rộng 1 | **20%** | Tối thiểu một cửa sổ giám sát mới. | So với baseline và canary. |
| Mở rộng 2 | **50%** | Có coverage thiết bị/country tốt hơn. | Tăng khi cả lỗi chính và dữ liệu ổn. |
| Hoàn tất | **100%** | Tiếp tục giám sát sau rollout. | Không ngừng theo dõi ngay khi full. |

Google Play hỗ trợ **staged rollout cho app updates**, không áp dụng như bước cập nhật cho lần phát hành app đầu tiên. Tỷ lệ là tỷ lệ **người dùng đủ điều kiện** theo cơ chế chọn/rollout của Play; không có nghĩa từng người trong 5% đã thực sự cài app trong đúng 24 giờ đó. Người dùng có thể nhận bản ở thời điểm khác nhau, nên khi so metric cần biết **version thực tế**.

### 10.2. Mỗi bước mở rộng cần gate kép

**Gate A — kỹ thuật:**

- Stack signature `NP-428` giảm trong cohort sử dụng flow liên quan.
- User-perceived crash/ANR không vượt ngưỡng nội bộ hoặc xu hướng xấu mới.
- Không có fatal startup crash, key device regression, privacy/security incident.
- Performance chính (open/reopen note, save latency) không xuống mức gây hại.

**Gate B — dữ liệu:**

- Pre-release Room migration test và device upgrade vẫn PASS cho artifact được rollout.
- Không có báo cáo đáng tin về **note đã được xác nhận saved nhưng biến mất** mà chưa triage.
- Không có production integrity anomaly tin cậy theo định nghĩa sản phẩm.
- Outbox không bị drop/đếm giảm chỉ vì xóa dữ liệu hoặc sync marking sai.
- Owner isolation, revision conflict và recovery behavior đúng.
- Support có phương án **bảo vệ local data** nếu người dùng đã bị ảnh hưởng.

Nếu Gate A PASS nhưng Gate B FAIL thì **không mở rộng rollout**. Ngược lại, note vẫn còn mà crash/ANR tăng gây gián đoạn nghiêm trọng cũng chưa phải GO.

### 10.3. Hành động khi thấy vấn đề

| Hành động | Ý nghĩa | Điều nó **không làm** |
| --- | --- | --- |
| **Pause/halt staged rollout** | Ngăn tiếp tục cung cấp bản đang rollout đến nhóm mới theo Play settings. | Không tự uninstall/hạ version trên thiết bị đã nhận. |
| **Halt fully rolled-out release** (nếu track/UI hỗ trợ) | Play Console hiện có khả năng halt bản đã 100% trên các track đủ điều kiện; bản live trước có thể được phục vụ cho người chưa dùng bản bị halt. | Không tự trả DB của người đã nâng cấp về schema cũ. |
| **Server-side feature flag** | Tắt một luồng server/feature không an toàn nếu được thiết kế sẵn. | Không sửa code đã cài hoặc tự phục hồi local note bị xóa. |
| **Hotfix mới với versionCode cao hơn** | Phát bản sửa mới đến người đã cài bản lỗi qua đường update hợp lệ. | Không tự bảo đảm dữ liệu cũ còn nếu bản lỗi đã xóa không backup. |
| **Khôi phục từ backup hợp lệ** | Có thể phục hồi dữ liệu khi còn nguồn đáng tin và có consent. | Không thể tạo lại note chưa từng sao lưu một cách kỳ diệu. |
| **Support guidance** | Giúp người dùng tránh thao tác xóa app/reset storage, hướng dẫn backup. | Không thay logic sửa nguồn lỗi trong app. |

Theo Play Console Help, hiện có hành động **halt cả release đã rolled out 100%** với điều kiện track được hỗ trợ; loại trừ internal testing track. Điều này khác với quan niệm cũ “100% rồi là không thể halt”. Nhưng **halt vẫn không downgrade các bản đã cài**; cần hotfix, biện pháp server hoặc kế hoạch hỗ trợ riêng. Tính năng/menu/điều kiện có thể thay đổi: kiểm trang [staged rollout](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en) và [halt fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429?hl=en) trước thao tác thật.

### 10.4. Không dùng rolling “rollback” làm lý do bỏ migration tests

Một khi bản 411 đã mở DB schema v8 trên thiết bị, gửi APK versionCode 410/schema v7 **không tự bảo đảm downgrade** vì Android/Play version rules, schema và signing compatibility. Nếu thiết bị đã bị bản 411 sửa/hủy DB, Play halt không trả lại local file như trước.

Đặc biệt, không thực hiện **remote kill-switch xóa local caches** khi caches đó chứa **local-only unsynced notes**. Với NotePocket, phần dữ liệu đó không phải cache có thể tái tải.

### 10.5. Ai có quyền quyết định?

Các vai trò có thể khác theo tổ chức; mẫu trách nhiệm:

| Vai trò | Đầu việc |
| --- | --- |
| Incident owner | Điều phối sự cố, trạng thái release và thời điểm quyết định. |
| Android lead | Điều tra stack, Room migrations, local write, Compose/Worker. |
| Backend owner | Xem server ACK/version/conflict/recovery theo user có quyền. |
| Release manager | Xác thực versionCode/artifact/track, thao tác Play halt/resume. |
| QA/device testing | Bảo đảm fixture upgrade/restart/canary reproductions. |
| Security/privacy/support | Bảo vệ dữ liệu, hỗ trợ người bị ảnh hưởng, quy trình consent. |

Trước khi mở rộng canary, xác định **người có quyền halt**, kênh cảnh báo và điều kiện no-go. Không để tình huống ai cũng nhìn thấy crash giảm nhưng không ai chịu trách nhiệm xác minh dữ liệu.

## 11. Theo dõi bản sửa bằng Android vitals và crash reports

Một dashboard ổn định không đủ để quyết định 411 đã an toàn. Nhưng **Android vitals** và hệ thống crash reporting giúp xác định bản mới có giảm lỗi mục tiêu, phát sinh ANR hoặc tập trung lỗi ở thiết bị nào.

### 11.1. Chọn đúng tỷ lệ: affected users, không phải exception count

Android vitals định nghĩa:

- **Crash rate:** tỷ lệ **daily active users** gặp ít nhất một crash (tùy phạm vi chỉ số) trong ngày.
- **User-perceived crash rate:** tỷ lệ **daily active users** gặp ít nhất một crash khi họ đang trực tiếp dùng app theo định nghĩa Play.
- **ANR rate:** tỷ lệ **daily active users** gặp ANR; **user-perceived ANR** hiện tập trung vào những ANR có thể nhận thấy như input dispatch timeout.
- **Multiple crash/ANR rate:** nhóm daily active users có ít nhất hai sự cố tương ứng.

Trong Android vitals, **daily active users theo thiết bị/ngày** không đồng nhất với số account, số session hay số lượt nhấn nút Lưu. Một người dùng app trên hai thiết bị có thể được tính hai lần theo cách định nghĩa của dashboard; xem hướng dẫn Play khi giải thích số người chịu ảnh hưởng.

Ví dụ:

```text
Version 410: 240/12.000 daily active users gặp
 ít nhất một user-perceived crash → 2,00%.

Version 411: 30/3.000 daily active users gặp
 ít nhất một user-perceived crash → 1,00%.
```

Đây là **số liệu giả định**, chưa khẳng định quan hệ nhân quả vì có thể khác cohort, exposure, khu vực, Android API, offline usage và thời gian. Tính giảm tương đối chỉ có nghĩa khi **cùng metric/định nghĩa denominator**.

### 11.2. Xem đúng issue signature và cohort

Khi triage bản sửa:

1. Mở **Google Play Console → Android vitals → Crashes/ANRs**, chọn khoảng ngày và versionCode/versionName tương ứng.
2. So **user-perceived crash rate**, **ANR rate**, affected users và trend; không chỉ nhìn tổng events.
3. Tìm **stack signature** của issue `NP-428` ở bản 410, kiểm xem có xuất hiện tiếp ở 411 hay không.
4. Phân đoạn theo **Android version/API, device model, country, app version** khi UI/dữ liệu cho phép.
5. Xem các issue mới do migration, `SQLiteException`, OutOfMemoryError, startup ANR, binder I/O hoặc Worker callback.
6. Đối chiếu với **thời điểm người dùng thực sự đã update**, tránh so ngày phát hành 411 với một ngày 410 có cohort khác.
7. Kiểm độ trễ ingestion và số mẫu; không dùng “0 reports trong 30 phút” để khẳng định một crash hiếm đã biến mất.
8. Gắn issue với **full Git commit/AAB versionCode/proguard mapping** đã upload, tránh điều tra stack của bản debug khác.

Các **Play core vitals threshold** (ví dụ user-perceived crash rate) phục vụ chất lượng/discoverability toàn hệ sinh thái. **Chúng không phải ngưỡng duy nhất** cho việc bảo vệ ghi chú: một tỷ lệ crash dưới ngưỡng Play vẫn có thể có **data loss critical** và cần dừng ngay.

Nguồn: [Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash) và [ANRs](https://developer.android.com/google/play/vitals/anr). Các threshold/play policy cụ thể cần kiểm theo tài liệu hiện hành, không hardcode làm luật sản phẩm mãi mãi.

### 11.3. Crashlytics hoặc hệ thống tương đương là công cụ bổ sung

Nếu app đã tích hợp **Firebase Crashlytics** hay công cụ crash reporting tương đương và có cơ sở thu thập dữ liệu hợp lệ, có thể thêm **custom keys ít nhạy cảm** để phân loại:

```kotlin
// Minh họa nếu dự án đã dùng Firebase Crashlytics SDK.
// Các giá trị là nhóm hữu hạn, KHÔNG là nội dung note.
FirebaseCrashlytics.getInstance().apply {
    setCustomKey("db_schema_version", 8)
    setCustomKey("screen_class", "note_editor")
    setCustomKey("network_mode", "offline")
    setCustomKey("sync_phase", "pending")
}
```

Đây là đoạn tham khảo **không tự cài SDK**; cần dependency/import và cấu hình phù hợp sản phẩm. Các giá trị không phản ánh `noteId`, `ownerId`, tên người dùng hay nội dung note. Nếu hệ thống có consent/opt-out, phải tôn trọng: **không buộc telemetry bật để tính năng lưu note hoạt động**.

**Không log:**

```kotlin
// PHẢN MẪU — KHÔNG đưa vào crash reporting:
crashlytics.log("noteBody=${note.body}")
crashlytics.setCustomKey("access_token", token)
crashlytics.setCustomKey("owner_email", email)
```

Crashlytics có thể ghi non-fatal exceptions, nhưng việc **record exception** không thay xử lý lỗi. Nếu `save()` thất bại, ViewModel vẫn phải hiện lỗi và giữ draft theo khả năng. Không “nuốt exception, log rồi báo saved”.

### 11.4. Crash signature biến mất nhưng issue thực chưa hết

Giả sử `NP-428` trước sửa có `IllegalStateException` khi editor khởi tạo. Sau sửa:

```kotlin
// PHẢN MẪU: chỉ làm crash không còn, nhưng che lỗi:
try {
    repository.loadNote(noteId)
} catch (_: Exception) {
    emptyNote() // UI nhìn như ghi chú đã bị xóa
}
```

Android vitals có thể cho thấy **crash giảm**, nhưng logic “emptyNote()” khiến người dùng nghĩ mất dữ liệu. Đường đúng là **state lỗi đọc riêng**, log thông tin ít nhạy cảm, giữ file DB không bị reset và cho phép retry. Nếu migration thất bại, cần fail theo hướng **bảo toàn dữ liệu**, không destructive fallback.

### 11.5. Mapping/symbols và phiên bản build

Trong release minified, stack trace Kotlin/Java có thể bị obfuscate; cần upload hoặc giữ **R8/ProGuard mapping** tương ứng với **chính versionCode/build** theo toolchain crash reporting. Native crash cần symbols phù hợp. Map sai version có thể khiến issue bị gán nhầm function. Không công khai mapping/trace dumps nếu chứa đường dẫn/metadata nhạy cảm.

Một issue chỉ được coi là resolved khi **reproduction trước/sau, stack trend và dữ liệu người dùng** cùng hỗ trợ kết luận — không chỉ vì issue tracker được bấm nút “Closed”.

## 12. Quan sát toàn vẹn dữ liệu nhưng bảo vệ quyền riêng tư

Android vitals không có quyền tự đọc từng dòng Room để nói ghi chú đã mất. Muốn phát hiện silent data loss, nhóm phải thiết kế **assertions trong test**, **self-check trong ứng dụng nếu phù hợp**, và **tín hiệu tổng hợp ít nhạy cảm** riêng. Tránh biến hệ thống monitoring thành nơi sao chép toàn bộ ghi chú.

### 12.1. Phân biệt quan sát trên máy test và production

| Môi trường | Có thể so trực tiếp | Không nên làm |
| --- | --- | --- |
| **Test fixture / CI** | Note ID giả, body giả, owner giả, revision, pending ops, server ACK. | Dùng note thật rồi upload logs/fixtures. |
| **Device QA có consent** | Export/inspect DB thử nghiệm, logs kỹ thuật, app version. | Xóa/reset storage trên máy có dữ liệu người dùng thật. |
| **Production app (local self-check)** | Kiểm nội bộ invariant và tạo **nhãn lỗi tổng hợp**. | Gửi raw contents, note IDs, tokens hoặc toàn bộ Room DB. |
| **Telemetry backend** | Tỷ lệ lỗi commit, op retry/ACK, anomaly classes đã aggregate. | Đồng bộ hóa trái phép tất cả drafts vào hệ thống analytics. |
| **Customer support** | Tình huống, version, thời gian, có backup/không, hướng dẫn bảo toàn dữ liệu. | Yêu cầu gửi password hoặc note text trong ticket public. |

### 12.2. Những event/counter nên được định nghĩa rõ

```text
local_save_attempt
local_save_commit_success
local_save_commit_failure
local_saved_ui_confirmed
outbox_enqueued
outbox_acknowledged
outbox_retryable_failure
outbox_auth_blocked
stale_ack_ignored
sync_conflict_requires_action
local_note_read_failure
owner_scope_mismatch_detected
migration_failed_without_destructive_reset
```

**Các event chỉ là ví dụ taxonomy, không phải SDK tự tạo.** Một số event phải được phát **sau Room transaction commit**, không trước; event không được dùng làm outbox bền. Nếu app offline hoặc người dùng không cho phép analytics, event có thể không tới server: **absence of telemetry ≠ success**.

Đừng ghi “Mất note” chỉ vì `outbox_retryable_failure` tăng: WorkManager có thể đang chờ mạng như thiết kế. Ngược lại, đừng coi `outbox_acknowledged` nhiều là chứng minh không mất ghi chú: server có thể ACK mutation cũ trong khi local revision mới bị drop.

### 12.3. Một self-check cục bộ có thể làm gì?

Ví dụ tại thời điểm xử lý server ACK:

```kotlin
// Câu lệnh logic giả định, trả kết quả cảnh báo
// nội bộ, không gửi nội dung note ra ngoài.
data class IntegrityCheck(
    val staleAckIgnored: Boolean,
    val pendingMutationStillExists: Boolean,
    val ownerMatchesSession: Boolean
)

fun verifyAckAgainstLocal(
    pendingRevision: Long,
    acknowledgedRevision: Long,
    ownerMatches: Boolean,
    outboxContainsPending: Boolean
): IntegrityCheck =
    IntegrityCheck(
        staleAckIgnored =
            acknowledgedRevision < pendingRevision,
        pendingMutationStillExists = outboxContainsPending,
        ownerMatchesSession = ownerMatches
    )
```

Đây chỉ là **một cách biểu diễn các thuộc tính cần check**, không tự bảo vệ dữ liệu nếu code update DAO sai. Bảo vệ thực đến từ **transaction, SQL điều kiện revision và test**. Với account B đang login, còn outbox account A là bình thường; “ownerMatchesSession=false” có thể là tín hiệu **không được chạy op A dưới session B**, không phải permission để chuyển owner của note.

### 12.4. Chỉ số dữ liệu đáng tin phải có định nghĩa rõ

| Chỉ số giả định | Tử số | Mẫu số | Giới hạn |
| --- | --- | --- | --- |
| **Local commit failure rate** | Số save attempt thất bại trước commit. | Tổng save attempts quan sát hợp lệ. | Không tính người chưa gửi event; không là tỉ lệ note mất. |
| **False saved confirmation** | Số lần UI báo saved nhưng DB không có revision tương ứng trong test. | Số trường hợp kiểm bằng fixture. | Cần instrumented test/verification chính xác; mục tiêu **0**. |
| **Outbox retry share** | Số op có retry do lỗi tạm. | Số op đã thử gửi. | Offline nhiều không tự là data loss. |
| **Stale ACK guard hits** | Số ACK cũ bị SQL condition từ chối. | Số ACK được xử lý. | Có thể là guard hoạt động đúng, không tự là bug. |
| **Verified lost-note anomaly** | Số lần test/case có note đã commit nhưng bị biến mất ngoài intent. | Tổng số test/case có so snapshot hợp lệ. | Không thay số người dùng production bị mất note. |
| **Recovery completion** | Case đã phục hồi dữ liệu thành công và xác minh lại. | Case đủ điều kiện phục hồi được theo dõi. | Không bao gồm những note không có bản sao. |

Đặc biệt, “người dùng có ít note hơn hôm qua” **không là bộ phát hiện mất dữ liệu**: họ có thể xóa note có chủ đích, chuyển account, bật filter hoặc dữ liệu đang tải. Một detection đáng tin cần event history/version/owner và đường xác minh, không chỉ count.

### 12.5. Bảo vệ telemetry với dữ liệu ghi chú nhạy cảm

- Không ghi `note.body`, title, attachments, account email, access token hoặc raw SQLite statements chứa nội dung user vào crash reports/analytics.
- Cân nhắc liệu ngay cả **note count nhỏ, timestamps chính xác hoặc noteId hash** có thể gián tiếp nhận diện người dùng; dùng bucket/tổng hợp đủ lớn, hạn chế retention và access.
- Respect consent và cơ sở pháp lý/chính sách thu thập; với app có dữ liệu sức khỏe/tài chính nhạy cảm phải siết chính sách.
- Cho phép telemetry không hoạt động mà **local save vẫn bền**; không đặt analytics request trong Room save transaction chờ network.
- Logs lưu trong thiết bị cần tránh lộ thông tin qua `Logcat` ở debug builds; không lấy database thật gửi CI artifacts.
- Support và incident response chỉ xin dữ liệu cần thiết, có quyền và thời gian lưu hạn chế.

Tài liệu Firebase có khuyến cáo tránh PII trong custom logs; dữ liệu crash có thể bị gửi ở phiên mở app sau nên sự thiếu vắng report trong một cửa sổ ngắn không chứng minh người dùng không gặp lỗi. [Nguồn: Customize Crashlytics](https://firebase.google.com/docs/crashlytics/android/customize-crash-reports).

## 13. Đọc số liệu canary: crash giảm nhưng có được mở rộng không?

Bảng sau là **số liệu giả định** cho bài học. Các hàng tổng hợp theo **cùng loại user-perceived metric**, nhưng hai cohort không chắc đã có cùng hành vi, vùng địa lý và thiết bị. Số lượng **bài kiểm dữ liệu** là kết quả synthetic QA, **không phải số người dùng production**.

### 13.1. Bảng baseline và bản sửa

| Chỉ số | Bản 410 (baseline) | Bản 411 (canary 5%) | Giải thích |
| --- | ---: | ---: | --- |
| Daily active users được quan sát | **12.000** | **3.000** | Theo dữ liệu dashboard của từng version/window. |
| DAU gặp user-perceived crash | **240** | **30** | Ít nhất một crash được người dùng nhận thấy. |
| DAU gặp user-perceived ANR | **12** | **9** | Đơn vị là DAU, không phải số ANR events. |
| Số synthetic upgrade/data checks | **Không có mẫu so cùng điều kiện** | **400** | Bài kiểm mới đã chạy sau canary. |
| Verified unexpected note disappearance trong checks | **Chưa có baseline phù hợp** | **2** | Đã so ID/owner/revision, không phải filter. |

Công thức:

\[
\text{User-perceived crash rate}
=\frac{\text{DAU có ≥1 crash cảm nhận}}{\text{DAU được quan sát}}
\times100\%
\]

Kết quả:

```text
Crash 410: 240 / 12.000 × 100 = 2,00%
Crash 411:  30 /  3.000 × 100 = 1,00%

Giảm tuyệt đối: 2,00% - 1,00% = 1,00 điểm phần trăm
Giảm tương đối: (2,00 - 1,00) / 2,00 × 100 = 50%

ANR 410: 12 / 12.000 × 100 = 0,10%
ANR 411:  9 /  3.000 × 100 = 0,30%

ANR tăng tuyệt đối: 0,20 điểm phần trăm
ANR tăng tương đối: (0,30 - 0,10)/0,10 × 100 = 200%
= tỷ lệ ANR mới gấp 3 lần baseline.

Synthetic anomaly rate 411:
2 / 400 × 100 = 0,50% (theo lượt test)
```

**Quyết định theo chính sách bảo vệ dữ liệu của bài:** **HALT/INVESTIGATE, không mở rộng 5% lên 20%.** Lý do: mặc dù crash rate giảm một nửa, ANR rate tăng trong mẫu này và **hai test đã xác minh ghi chú biến mất ngoài ý muốn**. Không thể lấy 0,50% synthetic test anomaly nhân với người dùng production để suy tỷ lệ người mất note; nhưng **một anomaly dữ liệu tái hiện được đã đủ là vấn đề chất lượng nghiêm trọng**.

### 13.2. Breakdown để tránh kết luận từ trung bình

Trong 3.000 DAU bản 411, giả sử:

| Android API nhóm | DAU | DAU gặp crash | User-perceived crash rate |
| --- | ---: | ---: | ---: |
| API 34 | 1.800 | 9 | **0,50%** |
| API 35 | 1.200 | 21 | **1,75%** |
| **Tổng** | **3.000** | **30** | **1,00%** |

Trung bình 1% **che** nhóm API 35 có tỷ lệ cao hơn nhiều. Chưa thể nói “fix cải thiện mọi thiết bị” nếu không biết baseline cùng API, country và sử dụng feature. Có thể API 35 gặp một crash mới trong bản 411 và cần điều tra riêng.

Nếu một segment quá nhỏ, tỉ lệ phần trăm có thể biến động lớn hoặc không nên công khai vì rủi ro nhận diện. Cần tổng hợp đủ mẫu, review access/retention và xem thống kê theo policy của dashboard.

### 13.3. Vì sao phải so cùng khoảng và cùng người đã thực sự update?

**Staged rollout 5%** không có nghĩa **5% tổng DAU đã chạy bản mới ngay sau khi bật rollout**. Một người thuộc nhóm eligible có thể chưa cài update, chưa mở app hoặc đang offline. Vì vậy:

- So theo **app version đang chạy** thay vì chỉ timestamp Play rollout.
- Ghi **exposure window** (đã update bao lâu) và ngày/giờ dữ liệu được thu, tránh một bản cũ có thời gian nhiều gấp mười.
- So cohort cùng Android API, thiết bị, quốc gia, phương thức mạng hoặc nhóm thao tác có thể ảnh hưởng bug.
- Các event có thể **đến muộn**; không chốt “PASS 0 crash” chỉ từ 30 phút dữ liệu.
- App version 411 có thể chứa **một bug mới** làm giảm tần suất dùng editor; crash rate giảm có thể do ít dùng feature, không phải logic đã sửa.

Với crash hiếm, mẫu nhỏ và hành vi không đồng đều, phải thận trọng với khoảng tin cậy/độ biến động. **Một con số gần 0% không chứng minh xác suất thực bằng 0.**

### 13.4. Tối thiểu cần hai bảng riêng trong release dashboard

**Bảng ổn định (production):**

```text
versionCode, date/window, exposure
active users (theo định nghĩa của nguồn)
user-perceived crash affected DAU / DAU
user-perceived ANR affected DAU / DAU
top issue signatures + device/API breakdown
startup/save/reopen latency nếu có nguồn phù hợp
```

**Bảng toàn vẹn dữ liệu (test + privacy-safe signals):**

```text
migration fixture pass/fail
file-backed DB survival pass/fail
noteId + owner + body + revision checks (chỉ fake)
outbox pending preservation and ACK conditions
false saved UI confirmations (test)
verified production anomalies đã triage / unresolved
recovery outcomes có consent, không lưu raw content
```

Không cộng tử số từ hai bảng: **30 DAU gặp crash** và **2 synthetic test failures** là hai đơn vị khác nhau. Có thể cùng khiến release NO-GO, nhưng không phép tính nào cho “32 người dùng bị ảnh hưởng”.

## 14. Phản ứng sự cố: bảo vệ note trước, rồi mới mở rộng bản sửa

Khi một bản hotfix có dấu hiệu làm mất ghi chú, việc đầu tiên là **giảm thiểu thiệt hại**, không chạy nhanh một release tiếp theo chưa kiểm định.

### 14.1. Play halt, hotfix và khôi phục là ba trục khác nhau

```mermaid
flowchart TD
    A["Alert: note đã SAVED nhưng không đọc lại được"] --> B["Xác minh không phải filter/session/loading"]
    B --> C{"Có thể tái hiện / có bằng chứng DB?"}
    C -->|Chưa| D["Giữ bằng chứng, điều tra thêm, không mở rộng"]
    C -->|Có| E["Incident owner quyết định HALT release"]
    E --> F["Đóng băng thay đổi phá dữ liệu / feature flag an toàn"]
    F --> G["Kiểm local+server+backup trên fixture có consent"]
    G --> H{"Có nguồn khôi phục hợp lệ?"}
    H -->|Có| I["Quy trình restore có review + bảo vệ revision"]
    H -->|Không| J["Minh bạch giới hạn; ngăn mất thêm, không hứa khôi phục"]
    I --> K["Build hotfix mới + migration/Worker tests"]
    J --> K
    K --> L["Canary lại với guardrails kép"]
```

**Halt rollout** không chạy lệnh SQL nào trên thiết bị đã cài bản lỗi. Nếu Room local-only note bị xóa từ phiên bản lỗi và không có backup/server copy thì hotfix mới có thể **ngăn mất thêm** nhưng **không thể tự hồi sinh** note đó.

### 14.2. Severity và hành động theo bằng chứng

| Mức tình huống | Ví dụ | Mặc định xử lý mẫu |
| --- | --- | --- |
| **Khẩn cấp — data loss có bằng chứng** | Note đã commit rev4 bị sync rev3 ghi đè và không có bản sao. | Halt không mở rộng, triage bảo toàn data, incident response và hotfix có kiểm. |
| **Nghiêm trọng — không thể truy cập dữ liệu** | Migration fail, user không đọc DB nhưng file còn. | Halt, bảo vệ DB/backup và sửa migration; không destructive fallback. |
| **Quan ngại — note bị ẩn/UI sai** | Filter/owner route sai làm list rỗng. | Không suy dữ liệu mất, sửa UI/session, rà privacy; quyết định rollout theo severity. |
| **Ổn định giảm** | ANR tăng 0,10%→0,30% trong sample canary. | Halt/điều tra thread/lock, không mở rộng chỉ vì crash giảm. |
| **Sync đang chờ hợp lệ** | Offline 12 giờ, outbox PENDING còn. | Không báo mất note; xác nhận local và xử lý retry khi có mạng. |
| **Telemetry thiếu dữ liệu** | Dashboard chưa đủ DAU/ingestion lag. | Giữ rollout, thu đủ bằng chứng, không kết luận PASS. |

Các mức chỉ là **ví dụ chính sách**; doanh nghiệp cần escalation path và người phê duyệt tương ứng với mức rủi ro. **Phát hiện nghi mất dữ liệu** phải được ưu tiên cao kể cả khi crash rate chưa vượt ngưỡng cảnh báo Play.

### 14.3. Quy trình triage trên một thiết bị test có giả lập vấn đề

1. Ghi **versionCode, device/API, network state, owner account ở dạng test**, thời điểm và thao tác.
2. Xem app có filter/search/pagination/owner routing bất thường không.
3. Query **file Room database** theo `ownerId/noteId`; nếu note có, vấn đề có thể nằm ở Flow/UI.
4. Nếu note thiếu, kiểm trước/ sau migration và lịch sử event/save; đừng tạo thêm write làm ghi đè nguồn dữ liệu.
5. Kiểm outbox `opId/revision` và server ACK cho đúng owner; xác định có stale ACK, conflict hay delete tombstone.
6. Kiểm backup/restore nếu có, xác minh tính đầy đủ và thứ tự revision, không import bản cũ ghi đè local mới.
7. Reproduce trong fake backend/fixture trước khi sửa, viết regression test.
8. Sửa một nguyên nhân có bằng chứng, test upgrade + process death + offline + sync.
9. Audit release artifact/Play track, canary và theo dõi lại.
10. Tổng hợp tác động và khuyến nghị hỗ trợ người dùng, **không đưa nội dung note vào incident report công khai**.

### 14.4. Không vô hiệu hóa đồng bộ bằng cách xóa outbox

Trong khẩn cấp, nhóm có thể cần **ngừng tạm một nhánh sync nguy hiểm** qua server config hoặc app feature flag đã thiết kế trước. Nhưng:

- **Không** xóa outbox chỉ vì Worker tạm không chạy.
- **Không** đánh dấu tất cả pending operations là SYNCED để dashboard “hết pending”.
- **Không** bỏ hết note local-only khi account bị log out.
- Nếu cần ngừng send, vẫn giữ khả năng **local read/write** khi app thiết kế offline-first; chỉ khóa chức năng thực sự không thể thực hiện an toàn.
- Khi bật lại sync, phải thực hiện reconcile có idempotency/revision checks và tests.

Một kill-switch nguy hiểm có thể **không lập tức đến thiết bị offline**, nên mitigation phải tính cả trường hợp app vẫn chạy code cũ không có mạng.

### 14.5. Người dùng thực bị ảnh hưởng: hỗ trợ với sự thật có kiểm chứng

Mẫu thông điệp hỗ trợ:

> Chúng tôi đang điều tra một sự cố có thể ảnh hưởng đến việc hiển thị hoặc đồng bộ ghi chú ở một số phiên bản. Nếu bạn đang có ghi chú chưa đồng bộ, vui lòng **không gỡ cài đặt hoặc xóa dữ liệu ứng dụng**. Nếu tính năng xuất sao lưu vẫn hoạt động, hãy lưu một bản theo hướng dẫn bảo mật trong ứng dụng. Chúng tôi sẽ xác nhận cách khôi phục phù hợp cho từng trường hợp sau khi kiểm tra dữ liệu còn trên thiết bị và bản đồng bộ.

Đây là **ví dụ lời nhắn**, không khẳng định mọi trường hợp được khôi phục. Không hứa “mọi ghi chú an toàn” khi chưa chứng minh. Không yêu cầu người dùng gửi trực tiếp token, mật khẩu, file DB chưa bảo vệ hoặc toàn bộ note text qua email công khai.

## 15. Những kết luận sai thường gặp sau hotfix

| Cách kết luận/việc làm sai | Vì sao nguy hiểm? | Cách xác minh đúng |
| --- | --- | --- |
| “Crash còn 0 nên đã sửa 100%” | Dashboard có độ trễ và coverage giới hạn. | Reproduction test + đủ affected DAU theo version/cohort. |
| “Không thấy note ở UI = DB đã xóa” | Filter/search/account/loading có thể ẩn. | Query DAO theo owner/ID, xem state. |
| “Room note count không đổi nên không mất note” | Một ID mất, ID khác thêm vào vẫn cùng count. | So ID/owner/body/revision/intent. |
| “Worker SUCCEEDED nên server đã sync đúng” | WorkRequest state không chứng minh ACK đúng op. | Outbox/ACK/revision/DB verification. |
| “ACK rev3 nghĩa a02 rev4 đã SYNCED” | ACK cũ không xác nhận edit mới. | SQL condition revision; op v4 vẫn pending. |
| “Server có rev3 nên pull về ghi đè local rev4” | Dẫn đến lost edit offline. | Conflict policy giữ pending local. |
| “Fix crash bằng `clearAllTables()`” | Xóa note local-only. | Sửa migration/DAO, dùng backup có kiểm. |
| “`fallbackToDestructiveMigration()` giải quyết mọi schema lỗi” | Có thể drop dữ liệu thật. | Export schemas/test migrations, không destructive data. |
| “Cứ uninstall/reinstall để test update” | Không còn là in-place upgrade, mất file DB. | Cài bản mới tương thích mà không xóa storage. |
| “Cho Worker retry vô hạn trên 401” | Không giải quyết auth, tốn pin/quota. | Giữ op, yêu cầu login/action thích hợp. |
| “Gửi note body lên Crashlytics để phân tích” | Lộ thông tin cá nhân và nhạy cảm. | Log enum/state/bucket, dùng fixture. |
| “Giảm số outbox PENDING = đã sync tốt” | Có thể do drop queue/sai SQL. | Kiểm op đã được ACK hợp lệ. |
| “ANR tăng không sao vì crash giảm” | Người dùng vẫn không dùng được app. | Gate hai metric riêng, triage ANR. |
| “100% rollout là không thể halt” | Play hiện hỗ trợ halt full release ở track đủ điều kiện. | Kiểm Play Console hiện hành, lưu giới hạn. |
| “Halt sẽ rollback máy đã cài” | Không tự hạ app/database của thiết bị đã update. | Hotfix và recovery riêng. |
| “5% rollout = chính xác 5% users đã update” | Eligibility không bằng exposure thực. | Filter appVersion và active users theo window. |
| “Cohort 411 tốt hơn vì ít crash events hơn” | Mẫu số và định nghĩa khác. | So user-perceived rates có denominator tương đương. |
| “Một báo cáo đã đóng = đã phục hồi mọi ghi chú” | Incident closure là quy trình; dữ liệu có thể còn mất. | Recovery case evidence và phản hồi có consent. |
| “Có server backup = chắc chắn cứu mọi draft” | Offline edit có thể chưa sync. | So per-note revision và local-only sources. |
| “Key export bằng hash nội dung note là ẩn danh” | Hash ngắn có thể bị suy đoán, noteId vẫn nhận diện. | Aggregate metadata tối thiểu, privacy review. |
| “Tắt analytics thì không cho save” | Telemetry không phải dữ liệu nghiệp vụ. | Save local độc lập và tôn trọng opt-out. |
| “Room in-memory test chứng minh process death” | In-memory DB không sống qua process restart. | File-backed update/relaunch test. |
| “Có canary 24h là đủ mọi lỗi hiếm” | Không đủ mẫu hoặc chưa có users đúng điều kiện offline. | Kiểm exposure, device mix, behavioral coverage. |
| “Rollback về code cũ sẽ tự hạ Room schema” | App/database downgrade không được bảo đảm. | Hotfix forward và migration/recovery tương thích. |
| “B cứ thấy note A là vì cache ấm” | Đây có thể là rò rỉ dữ liệu cross-account. | Owner scope và session epoch guard; privacy incident. |
| “Không đổi code nào khác nên chắc chắn không có regression” | Toolchain, schema, flags và network có thể thay. | Release-like tests + actual artifact audit. |

### 15.1. Câu hỏi quyết định trước khi bấm “Increase rollout”

1. Đã chứng minh **issue cụ thể** được sửa bằng test trước/sau trên cùng fixture chưa?
2. Đã nâng DB thật qua đường **upgrade không uninstall** chưa?
3. Đã so **ID/owner/body/revision** chứ không chỉ note count chưa?
4. Outbox và bản sửa offline sống qua process death chưa?
5. ACK cũ/đến muộn có thể làm mất edit mới không?
6. Crash/ANR trends có đủ DAU, đúng version, đủ device coverage chưa?
7. Có báo cáo data loss nào unresolved hoặc synthetic test còn FAIL không?
8. Phạm vi Play staged rollout có đúng và có **halt owner** sẵn chưa?
9. Nếu halt, bản đã cài có đường **hotfix/recovery** an toàn không?
10. Có thể giải thích quyết định với bằng chứng mà **không công khai dữ liệu người dùng** không?

Nếu câu 3–5 hoặc 7 không PASS, **không tăng rollout chỉ vì crash đã giảm**.

## 16. Bài thực hành: kết luận bản sửa 411 có an toàn cho ghi chú không?

**Bối cảnh:** Bạn là kỹ sư trong nhóm phát hành NotePocket. Lỗi `NP-428` ở bản `2.8.0 (versionCode 410)` khiến editor crash sau một số lần lưu offline rồi mở lại. Nhóm xây bản `2.8.1 (versionCode 411)` nhằm sửa lỗi, nâng Room schema v7→v8 và đưa vào staged rollout.

**Dữ liệu sau đây chỉ dùng để giải bài tập.** Các mốc T0–T5 là **trạng thái tuần tự cùng một fixture**, còn bảng S1–S12 là **ca độc lập**, không tự biến đổi fixture chính. Tất cả note IDs, người dùng, thông tin thiết bị và metrics là giả định.

### 16.1. Fixture dữ liệu chính

Trước upgrade T0:

| Owner | Note | Body | Revision | Sync state |
| --- | --- | --- | ---: | --- |
| **A** | `a01` | Flow và State | 5 | SYNCED |
| **A** | `a02` | Đừng mất dòng này | 3 | PENDING |
| **A** | `a03` | Test migration | 1 | SYNCED |
| **B** | `b01` | Không thuộc A | 4 | SYNCED |

Outbox ở T0:

```text
op-a02-v3 | owner=A | note=a02 | revision=3 | UPSERT
```

Timeline:

```text
T0: App 410, Room v7, offline; fixture ở bảng trên.
T1: Cài đè app 411 / Room v8, không uninstall.
    Migration chỉ thêm lastSyncedAt nullable.
T2: App process kết thúc và khởi động lại, vẫn offline.
T3: A sửa a02 thành "Đừng mất dòng này - bản mới",
    Room commit localRevision=4; enqueue op-a02-v4.
T4: Worker nhận ACK op-a02-v3 (server accepted rev3).
    Local a02 vẫn rev4, op-v4 chưa ACK.
T5: Worker nhận ACK op-a02-v4 hợp lệ.
    A vẫn có 3 note, B vẫn có 1 note.
    A logout, B login, xem danh sách.
```

Giả định request/ACK backend của `op-v3` và `op-v4` đã được kiểm idempotency; **không có delete có chủ ý** trên timeline chính.

### 16.2. Bảng số liệu canary (ca độc lập với transaction timeline)

| Chỉ số | 410 baseline | 411 canary |
| --- | ---: | ---: |
| Daily active users | 12.000 | 3.000 |
| DAU user-perceived crash | 240 | 30 |
| DAU user-perceived ANR | 12 | 9 |
| Synthetic post-upgrade note integrity checks | — | 400 |
| Verified unexpected note disappearance trong checks | — | 2 |

Breakdown **riêng của 3.000 DAU bản 411**:

| Nhóm | DAU | DAU gặp crash |
| --- | ---: | ---: |
| Android API 34 | 1.800 | 9 |
| Android API 35 | 1.200 | 21 |

Nhóm có chính sách giả định: **bất kỳ mất note đã commit được tái hiện** thì phải halt/investigate; không mở rộng trong khi unresolved. ANR tăng cũng kích hoạt điều tra. Bản 411 đang ở **5% staged rollout**, dự định lên 20%.

### 16.3. Ca độc lập

| Ca | Dữ kiện khác với timeline chính | Phép kiểm cần chọn |
| --- | --- | --- |
| **S1 — UI filter** | Note a02 còn trong DAO, nhưng query search “xyz” không match. | Đây có phải data loss? |
| **S2 — Cross account** | A logout, B login; UI B bất ngờ thấy body a02. | Đây là lỗi gì? |
| **S3 — Disk full** | `outboxDao.insert` throw, Room transaction chưa commit. | UI có được báo SAVED? |
| **S4 — Crash after commit** | Room transaction note + outbox đã commit, process kill. | Điều gì phải còn sau restart? |
| **S5 — Stale server pull** | Local a02 rev4 pending, server snapshot rev3. | Có được replace local bằng server? |
| **S6 — Old ACK** | ACK op-a02-v3 đến khi local rev4 pending. | `markSyncedIfCurrent` nên update bao nhiêu row? |
| **S7 — Network retry** | Backend nhận op v4 rồi response mất do timeout. | Retry tạo op ID mới hay dùng op cũ? |
| **S8 — Auth expired** | Worker nhận 401 khi account A đã logout. | Có xóa pending op A? |
| **S9 — Intentional deletion** | Người dùng A chủ động xóa a03 qua UI. | Note count giảm có tự là data loss? |
| **S10 — Destructive migration** | Một developer thêm `fallbackToDestructiveMigration()` để tránh crash. | Có chấp nhận cho DB note thật? |
| **S11 — Empty screen** | DB query thất bại, ViewModel trả `emptyList()`. | Có đang che dữ liệu/exception không? |
| **S12 — Play halted** | Release 411 đã đến vài nghìn thiết bị, Play halt rollout. | Bản 411 đã cài có tự hạ về 410 không? |

### 16.4. Câu hỏi

1. Nêu **hai điều kiện độc lập** để được xem bản 411 đã sửa an toàn issue `NP-428`.
2. Ở T0, account A có bao nhiêu note? B có bao nhiêu? Tổng count là bao nhiêu, và tại sao count thôi chưa đủ?
3. Ở T0, vì sao `a02` dù đang PENDING vẫn phải mở lại được khi offline?
4. Ở T1, cột `lastSyncedAt` mới nên có kiểu/default gì để không gán sai trạng thái sync cho note v7?
5. Viết các trường quan trọng phải so **trước và sau Room migration** chứ không chỉ note count.
6. Tại sao test **Room in-memory** không thể chứng minh dữ liệu tồn tại sau T2?
7. Ở T2, trạng thái local và outbox nào phải tồn tại khi app mở lại mà chưa có mạng?
8. Ở T3, body/revision của a02 là gì và nên có bao nhiêu outbox op liên quan a02 trước khi có ACK?
9. Nếu sau T3 UI hiển thị “Đã đồng bộ” mặc dù chỉ có local commit, điều gì sai?
10. Ở T4, ACK v3 có được đánh dấu `a02` rev4 SYNCED không? Điều kiện SQL nào bảo vệ?
11. Sau ACK v3 hợp lệ ở T4, outbox op nào có thể được xóa và op nào **phải giữ**?
12. Sau T5 và ACK v4, kiểm những gì để chứng minh a02 không bị rollback về body rev3?
13. T5 B login: UI B phải hiển thị note nào, và query Room phải ràng buộc điều kiện gì?
14. **S1:** Note bị filter ẩn có là mất bản ghi không? Cần phép kiểm nào?
15. **S2:** Nếu B nhìn thấy body A, có thể gọi đó là cache harmless không? Hướng xử lý?
16. **S3:** Outbox insert lỗi giữa transaction: điều gì xảy ra với note update, và UI phải báo gì?
17. **S4:** Nếu kill process **sau commit**, có thể chỉ giữ note mà mất outbox không? Vì sao?
18. **S5:** Giữ bản rev4 local hay thay bằng rev3 server? Nếu có conflict đa thiết bị, cần chính sách gì?
19. **S6/S7:** Đối với ACK cũ và HTTP retry, tại sao cần `expectedRevision` và `operationId` ổn định?
20. **S8:** Worker nhận 401 sau logout A, có nên xóa tất cả outbox A rồi trả `success` cho “sạch queue” không?
21. **S9/S10:** Phân biệt xóa do intent và accidental loss; tại sao destructive migration nguy hiểm?
22. **S11:** Nếu DB read thất bại, nên hiển thị empty state hay error/retry? Vì sao?
23. Tính **user-perceived crash rate** cho bản 410 và 411; tính chênh lệch **điểm phần trăm**.
24. Tính **mức giảm crash tương đối** giữa 410 và 411. Có thể kết luận mọi thiết bị được cải thiện không?
25. Tính **user-perceived ANR rate** của 410 và 411; tính mức tăng theo điểm phần trăm và mức tương đối.
26. Tính **tỉ lệ synthetic note anomaly** của bản 411 và giải thích vì sao không được coi đó là tỉ lệ người dùng bị mất note.
27. Tính crash rate riêng cho API 34 và API 35 trong canary. Nhóm nào cần điều tra kỹ hơn?
28. Với crash giảm nhưng ANR tăng và hai integrity anomalies, nên **tăng 5% lên 20%, giữ nguyên, hay halt/investigate** theo chính sách đề bài? Giải thích.
29. **S12:** Nêu sự khác biệt giữa Play halt (staged hoặc full nếu hỗ trợ), app downgrade, và khôi phục note đã mất.
30. Viết ít nhất **mười bước** của một kế hoạch kiểm bản fix trước và sau rollout, gồm Room, WorkManager, Play, privacy và incident response.
31. Có nên đưa `note.body`, token hoặc raw DB backup vào custom crash logs để xác minh lỗi không? Đề xuất tín hiệu đủ hữu ích mà không lộ dữ liệu.
32. Một kỹ sư đề xuất “tắt hết sync để giảm ANR, xóa outbox còn tồn để tránh duplicate”. Đề xuất này có bảo vệ dữ liệu không? Điều kiện gì phải được giữ?
33. Với một người dùng **chỉ có note local-only và không backup**, nếu bản 410 đã xóa file DB, có thể hứa bản 411 khôi phục mọi note không? Nêu giới hạn.
34. Trước khi thông báo “đã sửa”, cần so sánh **cùng loại denominator và cohort** ra sao? Vì sao 5% staged rollout không có nghĩa 5% DAU đã cài 411?

## 17. Tự đối chiếu: lời giải bài thực hành

**1. Hai điều kiện:** (i) lỗi crash/reopen `NP-428` không tái xuất trong regression test và có tín hiệu cải thiện đáng tin theo cohort/version; (ii) **note đã local-commit vẫn tồn tại/đọc được**, revision, owner và outbox đúng sau upgrade/restart/sync. Cần thêm không có regression ANR/privacy nghiêm trọng.

**2. T0:** A có **3 note: a01,a02,a03**; B có **1 note: b01**; tổng **4**. Count có thể giữ 4 ngay cả khi a02 bị mất và một note khác được chèn, hoặc owner bị đổi sai. So **owner + ID + body + revision** và outbox.

**3. a02 PENDING vẫn phải đọc được:** Note đã ghi **local Room** nên không phụ thuộc mạng để mở. `PENDING` chỉ nói server chưa xác nhận revision đó. Nếu offline mà không mở được note, app vi phạm kỳ vọng local-first và cần điều tra repository/UI/DB, không đợi WorkManager mới hiển thị.

**4. lastSyncedAt:** Với migration v7→v8 thêm metadata mới, dùng **`Long?` nullable** và SQL `ADD COLUMN lastSyncedAt INTEGER` để hàng cũ có `NULL`. Không gán tất cả một timestamp hay đổi `PENDING` thành `SYNCED`. Nếu schema yêu cầu non-null, phải có default/semantic đúng trong entity và SQL migration.

**5. So migration:** Ít nhất tập `(ownerId,noteId)`, `title/body`, `localRevision`, `serverRevision` nếu có, `syncState`, delete/tombstone intent, outbox `operationId/noteId/revision` và schema/index/foreign keys. Với T0 phải giữ a01/a02/a03/b01 và op-a02-v3.

**6. In-memory DB:** Dữ liệu chỉ nằm trong bộ nhớ process; khi process chết test DB mất. Muốn xác minh T2 cần **file-backed DB** lưu qua hai vòng app launch và test nâng bản 410→411 mà không uninstall/clear storage.

**7. T2:** A vẫn có a01 rev5, a02 rev3/body **“Đừng mất dòng này”/PENDING**, a03 rev1; B có b01; outbox vẫn có **op-a02-v3**. Không có mạng không được khiến note a02 biến mất.

**8. T3:** a02 có body **“Đừng mất dòng này - bản mới”**, localRevision **4**, syncState **PENDING**. Trước ACK có **hai pending ops** của a02 là `op-a02-v3` và `op-a02-v4` (theo fixture); queue phải giữ đúng versioned payload của từng op.

**9. UI nói SYNCED sai:** Local commit chứng minh note được lưu trên thiết bị, **không chứng minh server đã ACK rev4**. UI nên hiển thị “Đã lưu trên thiết bị” và “Chờ đồng bộ”, tránh báo trạng thái khiến người dùng cho rằng dữ liệu đã ở nhiều thiết bị.

**10. T4 stale ACK:** **Không** mark rev4 SYNCED. SQL dùng `WHERE ownerId=:ownerId AND id=:id AND localRevision=:expectedRevision`, trong đó expectedRevision của ACK v3 là **3**; DB đã rev4 nên `UPDATE` **0 rows**. Không đổi body/revision mới khi xử lý ACK cũ.

**11. Outbox T4:** Sau khi server thật sự ACK thành công op v3, có thể consume **`op-a02-v3`**. Phải giữ **`op-a02-v4`** chưa ACK. Xóa cả outbox vì “đã xử lý a02” là mất durable mutation rev4.

**12. T5:** Khi ACK đúng v4 hợp lệ, `markSyncedIfCurrent` nên update **1 row** cho a02 rev4, gắn serverRevision/lastSyncedAt, xóa **chỉ op v4** trong cùng transaction. Query lại a02 vẫn body **“Đừng mất dòng này - bản mới”**, owner A, revision4, syncState SYNCED; a01/a03 vẫn có, B b01 không đổi.

**13. B login:** B chỉ thấy **b01**, không thấy a01/a02/a03. DAO query cần điều kiện `WHERE ownerId=:currentOwner`; ViewModel/Flow phải bỏ kết quả async của session A khi B đã active, nhờ session epoch/`flatMapLatest` và guards phù hợp.

**14. S1 filter:** **Không phải chứng minh data loss** khi a02 vẫn ở DAO. Bỏ search/filter, query trực tiếp theo owner+noteId, kiểm ViewModel mapping/Compose list và state. Một `LazyColumn` chưa compose item cũng không đồng nghĩa DB thiếu.

**15. S2 cross-account:** **Không harmless**. B thấy nội dung A là lỗi **privacy/authorization boundary**, cần ưu tiên điều tra và có thể kích hoạt incident response riêng. Không chuyển ownership record để “sửa UI”; bảo vệ session scoping và backend auth.

**16. S3 insert lỗi:** Vì note upsert + outbox insert trong `withTransaction`, lỗi outbox khiến **cả transaction rollback**. Không có trạng thái note mới được commit riêng; UI phải báo lỗi lưu, giữ draft nếu có thể, **không** ghi `SAVED`.

**17. S4 after commit:** Không được chỉ giữ note rồi mất outbox nếu transaction đã commit cả hai vào **file DB**. Nếu op biến mất khi chưa ACK là bug khác trong cleanup/Worker/migration. Test file-backed sau process kill xác nhận cả hai durable.

**18. S5 server snapshot cũ:** Giữ **local a02 rev4 PENDING** và outbox, không blind replace bằng rev3. Nếu hai thiết bị sửa thật, dùng policy conflict có version/causal order/merge/UX do sản phẩm quyết định, tránh silent overwrite.

**19. S6/S7:** `expectedRevision` ngăn ACK cũ v3 đánh dấu note rev4 đã SYNCED. `operationId` ổn định cho một mutation giúp server deduplicate retry nếu request đã được nhận nhưng response mất. Không tạo op ID mới mỗi retry vì có thể ghi đúp.

**20. S8 auth 401:** Không xóa outbox A. Giữ mutation local, xử lý session/auth, chỉ chạy lại khi có quyền đúng; không fake `SUCCEEDED` rồi drop data. Nếu WorkManager request dừng vì auth, outbox vẫn phải được phát hiện và schedule lại sau login.

**21. S9/S10:** Intentional delete cần event/tombstone/DELETE op hợp lệ, nên count giảm **không tự là lỗi**. Ngược lại, `fallbackToDestructiveMigration()` có thể xóa note/outbox khi schema thiếu migration, đặc biệt nguy hiểm với note chỉ lưu trên thiết bị.

**22. S11 DB read failed:** Hiện **trạng thái lỗi và Retry** thay vì `emptyList()`/“Không có ghi chú”; otherwise UI che exception và gây hiểu nhầm bị mất. Không reset DB chỉ vì query fail.

**23. Crash rates:** `240/12.000=2,00%` ở bản 410; `30/3.000=1,00%` ở 411. Giảm **1,00 điểm phần trăm** theo cùng metric. Không nói chỉ giảm 1% theo nghĩa tương đối.

**24. Giảm tương đối:** `(2%-1%)/2%=50%`. Đây là **quan sát** trên hai cohort giả định, không chứng minh mọi thiết bị đều cải thiện hay fix là nguyên nhân duy nhất. Phải xem behavior/exposure, stack signature và phân khúc API/device.

**25. ANR rates:** `12/12.000=0,10%`; `9/3.000=0,30%`. Tăng **0,20 điểm phần trăm**, tăng tương đối **200%**, tức gấp **3 lần** baseline. Cần điều tra ANR mới dù crash giảm.

**26. Synthetic anomaly:** `2/400×100=0,50%` theo **lượt kiểm synthetic**, không phải user-perceived note-loss rate, cũng không là tỷ lệ production users mất note. Nhưng hai ca data loss đã **xác minh** theo invariant là lý do để dừng/điều tra theo release policy đề bài.

**27. API breakdown:** API 34: `9/1.800=0,50%`; API 35: `21/1.200=1,75%`; tổng `30/3.000=1,00%`. Nhóm **API 35** cần ưu tiên drill-down và so với baseline cùng API, vì tỷ lệ cao hơn dù trung bình thấp.

**28. Release decision:** **HALT/INVESTIGATE, không tăng 5%→20%.** Có hai confirmed synthetic note anomalies chưa được xử lý và ANR tăng; crash cải thiện không bù mất dữ liệu. Cần xác định nguyên nhân, hotfix/re-test, thu đủ exposure rồi cân nhắc staged rollout mới.

**29. S12 Play halt:** Halt ngăn cung cấp bản lỗi thêm theo điều kiện Play, bản trước có thể được phục vụ cho users chưa dùng bản lỗi ở track đủ điều kiện. **Không tự downgrade** ứng dụng/DB của người đã cài 411. **Khôi phục note đã mất** là vấn đề dữ liệu riêng, cần local/server/backup còn hợp lệ; nếu không có bản sao, không thể hứa phục hồi.

**30. Mười bước tối thiểu:** (1) ghi issue signature và reproduction của 410; (2) tạo fixture note/outbox hai account; (3) audit artifact 411/signature/versionCode/Room schema; (4) test migration v7→v8 với file DB; (5) test local save atomicity, fault injection; (6) test process death/offline reopen; (7) test Worker retry + ACK cũ/mới + backend idempotency; (8) test UI state/owner privacy; (9) test release-like thiết bị/API/R8; (10) mở canary có owner/halt policy; (11) theo dõi vitals theo version/cohort và data guards; (12) quyết định GO/NO-GO có bằng chứng, phương án support/restore; (13) giữ logs không có note content và viết hậu kiểm.

**31. Không log nội dung:** Không gửi `note.body`, email, account ID/token hoặc raw backup vào crash analytics. Dùng `versionCode`, `db_schema_version`, screen/operation type, network mode, sync state/enum, số liệu aggregated của failures/ACK/conflict đã kiểm tính riêng tư; test fixture nội dung giả mới được so trực tiếp.

**32. Không xóa outbox:** Tắt tạm một nhánh sync có rủi ro có thể chấp nhận **nếu** giữ note local và durable queue, giữ khả năng lưu/đọc offline và có kế hoạch bật lại an toàn. Xóa tất cả outbox để “giảm ANR” có thể làm mất những thay đổi chưa ACK. Điều tra CPU/lock và retry policy thay vì hủy dữ liệu.

**33. Không hứa phục hồi không có nguồn:** Nếu bản 410 đã xóa file DB chứa note local-only và không có backup/server copy, bản 411 **không tự tái tạo** nội dung. Hotfix mới có thể ngăn thiệt hại tương lai và hỗ trợ còn nguồn dữ liệu, nhưng phải nói thật giới hạn phục hồi.

**34. So cohort/exposure:** Cùng định nghĩa **user-perceived crash/ANR affected DAU ÷ DAU**, cùng cửa sổ thời gian hợp lý, app version thực tế, device/API, country/behavior nếu có; chú ý delay/mẫu nhỏ. **5% staged rollout** là tỷ lệ nhóm đủ điều kiện nhận update theo Play, không đồng nhất với số users đã cài và đang active trên 411 trong cửa sổ đo.

**Nhắc lại:** Những lời giải về T0–T5 và rates ở đây chỉ đúng với **fixture giả định**. Việc không crash trong một test hay tỷ lệ giảm trong một canary **không phải chứng cứ** không người dùng nào có thể mất ghi chú. Bản sửa chỉ được mở rộng sau khi **đường dữ liệu và rủi ro dữ liệu** được đánh giá song song với chỉ số ổn định.

## 18. Checklist xác minh bản sửa trước khi kết luận “đã giải quyết”

Dùng checklist này cho một bản sửa lỗi có khả năng ảnh hưởng dữ liệu NotePocket. Những mục liên quan dữ liệu người dùng là **guardrails** chứ không phải nhiệm vụ tùy chọn sau khi crash đã giảm.

### 18.1. Bản sửa thực sự sửa lỗi

- **Issue rõ:** có stack signature, đường thao tác, versionCode, Android API/device và trạng thái online/offline lúc xảy ra.
- **Reproduce trước:** trên bản cũ 410, test fixture xác nhận lỗi `NP-428` đúng điều kiện.
- **Pass sau:** bản 411 không crash, editor không màn trắng/treo và vẫn đọc đúng note.
- **Không nuốt lỗi:** lỗi database/Worker không bị chuyển thành `emptyList()`/`SYNCED` giả.
- **Artifact đúng:** build và CI tests gắn với Git commit/versionCode/AAB thực đã phát hành.
- **Release configuration:** migration, R8, Compose, Room, WorkManager và permissions chạy trong release-like variant.
- **Các regressions khác:** theo dõi ANR, startup, save latency và privacy, không chỉ crash.

### 18.2. Ghi chú được bảo vệ

- **Bản cũ thật:** fixture file-backed Room v7 được cài và nâng lên v8 không uninstall.
- **Migration:** exported schema + test, không destructive fallback đối với note người dùng.
- **Bản ghi:** so ID, owner, title/body, localRevision, syncState và delete intent; không chỉ count.
- **Outbox:** pending ops không bị mất khi process kill, offline hoặc retry Worker.
- **Transaction:** note write + outbox operation commit/rollback cùng nhau.
- **UI confirmation:** chỉ báo local saved sau commit; chỉ báo synced sau ACK đúng revision.
- **ACK cũ:** không thay body/status của edit local mới hơn.
- **HTTP retry:** dùng cùng operationId/idempotency key, không nhân đôi mutation.
- **Auth/session:** B không đọc note A; logout/login không xóa pending A.
- **Server conflict:** pull snapshot không xóa pending local edit; có policy xử lý conflict.
- **Intentional delete:** dùng tombstone/event phân biệt với note biến mất bất thường.
- **Process death:** mở lại vẫn thấy note đã commit và outbox còn.
- **Recovery:** backup/restore có thể xác minh, không hứa khôi phục note không có nguồn dữ liệu.

### 18.3. Monitoring, Play rollout và bảo mật

- **Có baseline:** cùng user-perceived crash/ANR definitions, denominator và cohort phù hợp.
- **Có đủ exposure:** version thực đã cài, đủ người/thiết bị và thời gian; cân nhắc delay analytics.
- **Issue segmentation:** check riêng stack cũ, issue mới, Android API/device/country liên quan.
- **Data signals:** synthetic integration checks, anomaly triage và privacy-safe aggregate metrics.
- **Halt policy:** incident owner/release manager biết khi nào tạm dừng, tăng, hoặc halt full nếu khả dụng.
- **Không downgrade giả:** Play halt không tự hạ app/Room trên thiết bị đã update.
- **Support:** người dùng được cảnh báo không xóa app/clear storage khi còn note local-only.
- **Telemetry privacy:** không note body, token, raw DB hoặc user identity trong crash logs.
- **Tính minh bạch:** thông báo “đã sửa” chỉ sau khi hai hợp đồng được kiểm, ghi rõ giới hạn/cases chưa bao phủ.
- **Hậu kiểm:** có bảng nguyên nhân gốc, ảnh hưởng, guardrail đã thất bại, công việc ngăn tái phát và người chịu trách nhiệm.

### 18.4. Phiếu GO / NO-GO sau canary

```text
RELEASE CHECK — NotePocket / bản sửa NP-428

VersionCode:         411
VersionName:         2.8.1
Commit/artifact SHA: <approved full values>
Rollout stage:       5% canary
Observation window:  <start/end + timezone>
App version actually active: verified

REGRESSION:
  Pre-fix reproduction:  PASS
  Post-fix no-crash:     PASS
  Crash affected DAU:   30 / 3.000 = 1,00%
  ANR affected DAU:      9 / 3.000 = 0,30%
  New crash/ANR issues: REVIEW

DATA INTEGRITY:
  Room v7->v8:          PASS in test fixture
  File-backed restart: PASS in test fixture
  Outbox/ACK:           REVIEW/FAIL until all tests pass
  Synthetic anomalies: 2 / 400 confirmed
  Production anomalies: not inferred from synthetic count

DECISION:             HALT / INVESTIGATE
REASON:               Confirmed integrity anomalies,
                      plus increased ANR rate.
PLAY HALT OWNER:      <release owner>
DATA INCIDENT OWNER:  <incident owner>
NEXT:                 isolate cause -> fix -> retest
                      -> approve new canary
```

**Đây là phiếu ví dụ** với số liệu bài tập. `<...>` là placeholder, không phải artifact hash hay lịch sử phát hành thật. Quyết định HALT ở đây dựa trên **chính sách giả định** của sản phẩm và dữ kiện được cho, không phải hành động đã được thực hiện trong Play Console.

### Ghi nhớ

**Một hotfix chỉ thành công khi lỗi được sửa và dữ liệu người dùng vẫn đúng.** Với app offline-first, “Đã lưu trên thiết bị” là cam kết Room transaction đã commit; “Đã đồng bộ” cần ACK đúng mutation. Ghi chú chưa ACK phải tồn tại sau khi app restart, mất mạng hoặc WorkManager retry.

Theo dõi crash/ANR theo version và cohort giúp phát hiện xu hướng, nhưng **Android vitals không tự chứng minh không mất ghi chú**. Cần migration tests, file-backed DB, owner/revision checks, outbox idempotency và post-release incident triage. Nếu crash giảm nhưng còn dữ liệu bị mất hoặc ANR tăng, **đừng mở rộng rollout** chỉ vì tỷ lệ crash nhìn đẹp.

Play staged rollout/halt giúp hạn chế người dùng mới tiếp xúc bản lỗi, nhưng **không tự trả lại ghi chú đã bị mất**. Bảo vệ local data, kiểm nguồn backup hợp lệ và hỗ trợ minh bạch là một phần của công việc phát hành Android, không phải phần việc “sau khi đóng ticket”.

## 19. Tài liệu tham khảo chính thức

Các tài liệu dưới đây hỗ trợ đối chiếu kiến trúc dữ liệu, kiểm thử và quy trình phát hành Android. Các màn hình Play Console, ngưỡng vitals, phiên bản Room/WorkManager và policy Google Play có thể thay đổi; **kiểm tra theo phiên bản dự án và chính sách đang có hiệu lực**.

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, write policies, outbox, WorkManager, conflict resolution và bảo vệ thay đổi offline.
- [Android Developers — Room database migration](https://developer.android.com/training/data-storage/room/migrating-db-versions): schema history, migration và `MigrationTestHelper`.
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room): Entity/DAO/transaction/Flow và lưu trữ cục bộ.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc bền, network constraints, retry và scheduling.
- [Android Developers — WorkManager integration testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing): test driver, constraints và Worker behavior.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): phân tầng UI–ViewModel–Repository–data source.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state hoisting, reactive UI và lifecycle integration.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): Compose UI test với semantics/fixtures.
- [Android Developers — Android vitals crashes](https://developer.android.com/google/play/vitals/crash): crash metrics và user-perceived crash rate.
- [Android Developers — Android vitals ANRs](https://developer.android.com/google/play/vitals/anr): ANR metrics và user-perceived ANR.
- [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en): eligibility, partial rollout và tăng/halt.
- [Google Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429?hl=en): halt bản 100% ở track hỗ trợ; bản cài sẵn không tự hạ version.
- [Google Play Console Help — Monitor your app's technical quality](https://support.google.com/googleplay/android-developer/answer/9844486?hl=en): Play Console, Android vitals và theo dõi chất lượng.
- [Firebase — Customize Crashlytics crash reports](https://firebase.google.com/docs/crashlytics/android/customize-crash-reports): custom keys, non-fatals, logs và tránh PII.
- [Android Developers — App Bundle/App signing](https://developer.android.com/studio/publish/app-signing): khóa ký, update identity, tránh cài đè bằng sai certificate.
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): versionCode và update behavior.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): dữ liệu ổn định/chất lượng sau release và giới hạn nguồn quan sát.
- [Android Developers — Data backup](https://developer.android.com/identity/data/backup): cơ chế backup, điều kiện áp dụng và lưu ý dữ liệu.
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files): export/import qua `content://` URI thay vì đường dẫn file giả định.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ dữ liệu người dùng, logging và quyền tối thiểu.
