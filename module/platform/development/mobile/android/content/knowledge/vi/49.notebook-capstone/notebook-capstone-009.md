# Đối chiếu kiểm thử cùng số đo trên bản release của sổ tay

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế bước **nghiệm thu cuối dự án (capstone)** cho ứng dụng Android sổ tay bằng Kotlin/Jetpack Compose, ViewModel/Flow, Room, WorkManager và một bản phát hành có thể kiểm chứng nguồn gốc.
2. Phân biệt **unit/integration/UI test pass**, **release candidate chạy đúng nghiệp vụ** và **số đo hiệu năng trên release-like artifact**; không lấy một loại bằng chứng thay cho loại khác.
3. Lập **release identity contract** gồm `applicationId`, `versionCode`, build ID, git commit, variant, SHA-256 của AAB/APK, R8 mapping và signing identity.
4. Kiểm **đúng bản được cài** trên thiết bị thử, không đo trên debug APK rồi ghi kết quả cho Play-delivered release.
5. Xây ma trận kiểm thử offline-first: tài khoản A/B, ghi chú N01, transaction Room + outbox, WorkManager, HTTP 401/503, cập nhật ứng dụng, deep link, notification và attachment.
6. Định nghĩa **bất biến dữ liệu** trước khi chạy: local save không tự đồng nghĩa synced; ACK phải đúng command/revision; chuyển tài khoản không được rò dữ liệu.
7. Dùng `MacrobenchmarkRule` và các thước đo thích hợp (TTID/TTFD, frame timing); phân biệt kiểm hiệu năng end-to-end với đo một hàm/DAO.
8. Thiết kế **lặp nhiều lần trong cùng điều kiện** và giữ raw samples, trace, thông tin thiết bị, chế độ compilation, Baseline Profile và dữ liệu thử giống nhau.
9. Tính **median, P90, MAD, paired delta** trên bảng số giả lập được kiểm tra; biết giới hạn suy luận nhân quả khi dữ liệu không thực sự ghép cặp.
10. Đối chiếu một thay đổi có thể **đạt ngưỡng startup nhưng fail nghiệp vụ**, hoặc **pass nghiệp vụ nhưng hồi quy jank/write latency**, rồi đưa ra quyết định có căn cứ.
11. Thiết lập **GO / NO-GO / INCONCLUSIVE** với ngưỡng trước khi xem kết quả, các điều kiện bắt buộc và đường xử lý lỗi.
12. Tạo release evidence pack đủ để người khác tái lập: test case ID, artifact ID, thiết bị, log/trace đã làm sạch, kết quả và người phê duyệt.
13. Phân biệt số liệu **giả định trong bài học** với bằng chứng có được từ **build/thiết bị/Google Play thật**.
14. Viết một biên bản nghiệm thu kỹ thuật không tiết lộ tài khoản người dùng, khóa ký, token hoặc nội dung ghi chú riêng tư.
15. Biết các giới hạn của STEP 4: tài liệu được viết xong không đồng nghĩa đã chạy Gradle, benchmark, Play release hay Content QA STEP 6.

## 1. Bối cảnh: hoàn thiện sổ tay không kết thúc ở màn hình chạy được

Dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** hướng tới xây ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức UI qua ViewModel và luồng dữ liệu, lưu cục bộ bằng Room, đồng bộ lúc mạng mất bằng WorkManager, kiểm trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Trong chương **Hoàn thiện sổ tay**, bài này đặt câu hỏi:

> **Làm sao đối chiếu kết quả kiểm thử cùng số đo hiệu năng trên đúng bản release của sổ tay trước khi cho phép mở rộng phát hành?**

Một app có thể vượt unit tests trên JVM và Compose tests ở `debug`, nhưng khi build `release` bật R8, resource shrinking, ký AAB và phân phối qua Play, một số đường runtime khác đi:

- DTO JSON dùng reflection bị đổi tên trường khi R8.
- Worker đang chờ từ phiên bản trước không khởi tạo được.
- Một icon `R.drawable` tra cứu bằng tên động bị shrink.
- Room migration hỏng sau cập nhật dù cài mới vẫn hoạt động.
- Deep link mở đúng Activity nhưng note của account A lọt sang màn B.
- Cold startup nhanh hơn nhưng danh sách ghi chú chưa có dữ liệu.
- Một bản QA khác AAB cuối được đem đo, dẫn đến báo cáo không truy vết được.

**Capstone này không chỉ “chạy mọi test”**; nó chứng minh **đúng artifact → đúng nghiệp vụ → đúng phương pháp đo → quyết định release có bằng chứng**.

## 2. Dữ kiện xuyên suốt: release 207 và candidate 208

Để bài tự chứa, quy ước một fixture học tập. **Đây đều là dữ liệu giả**, không phải thông số app hoặc benchmark đã thực hiện:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Package / applicationId | `com.example.offlinenotebook` |
| Baseline version | `2.7.0` / `versionCode=207` |
| Candidate version | `2.8.0-rc1` / `versionCode=208` |
| Candidate build ID | `NOTEBOOK-RC208-abc1234` |
| Source commit | `abc1234` (giả) |
| Candidate artifact | `notebook-208-release.aab` |
| Signing | Upload key khi nộp Play; Play App Signing cho APK giao thiết bị |
| Tài khoản app đang dùng | **A** |
| Ghi chú | `N01`, “Kế hoạch tuần” |
| Tài khoản app khác | **B**, có `B01` |
| Revision ban đầu của N01 | 7 |
| Sau chỉnh sửa khi offline | Revision 8, trạng thái `PENDING` |
| Outbox command | `C01`, owner A/N01/revision 8 |
| Backend test | Môi trường thử hoặc fake gateway riêng, không chứa production data |
| Khi ACK C01 hợp lệ | Room đổi `SYNCED`, UI nhận Flow |
| Khối lượng benchmark | 2.000 ghi chú tổng hợp của A |
| Metric chính | Cold-start **time to full display** của Home, ms |
| Dữ liệu đo minh họa | 12 block so sánh 207/208, được ghi ở mục 25 |

**Google Account được thêm làm tester trên Play** là một khái niệm khác với **tài khoản A/B trong Notebook**. Khi phân tích một lỗi, luôn ghi rõ hai loại tài khoản nếu chúng ảnh hưởng đến khả năng tái hiện.

Các tình huống thực hành cuối bài **độc lập**, không cộng dồn các thao tác giữa câu này và câu khác.

## 3. Bốn câu hỏi bắt buộc trước khi nói “release đạt”

| Câu hỏi | Bằng chứng | Vì sao cần |
| --- | --- | --- |
| **Đúng artifact?** | app ID, versionCode, build ID, commit, SHA-256 file upload, signer | Debug APK hay build cũ có thể chạy được |
| **Đúng chức năng?** | Test case + assertion UI/Room/outbox/HTTP + device matrix | UI không crash không có nghĩa dữ liệu đúng |
| **Đúng số đo?** | Metric, startup mode, device, compilation, raw iterations, trace | Một lần đo có thể nhanh do nhiễu |
| **Đủ điều kiện phát hành?** | Ngưỡng đã chốt, guardrails, lỗi tồn đọng, người phê duyệt | Số đẹp không bù cho mất note hoặc lộ account |

Mỗi câu hỏi là **một gate riêng**. Nếu ba gate pass nhưng account A lộ note sang B, quyết định vẫn là **NO-GO**.

Ngược lại, nếu chức năng pass nhưng chưa lấy đủ số đo trên artifact đã minify, kết luận là **INCONCLUSIVE / cần đo thêm**, không nên tự ghi “performance pass”.

## 4. Sơ đồ nối mã nguồn đến quyết định nghiệm thu

```mermaid
flowchart TD
    C["Reviewed commit abc1234"] --> A["CI tạo AAB 208 + manifest + hash"]
    A --> P["Upload / phân phối Play test track"]
    P --> I["Thiết bị QA cài đúng build 208"]
    I --> F["Kiểm chức năng F01–F18"]
    I --> M["Thí nghiệm hiệu năng trên artifact tương đương"]
    F --> E["Lưu kết quả + dữ liệu bất biến"]
    M --> D["Raw samples + trace + thống kê"]
    E --> G{"Identity + correctness + perf + safety đạt?"}
    D --> G
    G -->|"Có"| Y["GO theo phê duyệt"]
    G -->|"Không"| N["NO-GO và xử lý lỗi"]
    G -->|"Thiếu bằng chứng"| X["INCONCLUSIVE: đo hoặc kiểm thêm"]
```

**Cần phân biệt:** thiết bị kiểm qua Play thường cài APK/split APK đã ký Play, còn AndroidX Macrobenchmark hay chạy một **target build release-like** với cấu hình profileable/non-debuggable phù hợp. Không tự tuyên bố chúng là **cùng bytes** chỉ vì cùng source commit. Nếu không đo trực tiếp được Play-installed APK, phải ghi rõ giới hạn tương đương của build, signer, shrinker, resources, compilation và dữ liệu.

## 5. Đóng băng định danh candidate trước khi kiểm thử

Một manifest phát hành chỉ chứa thông tin không bí mật:

```yaml
releaseId: NOTEBOOK-RC-208
applicationId: com.example.offlinenotebook
versionCode: 208
versionName: 2.8.0-rc1
commit: abc1234
buildId: NOTEBOOK-RC208-abc1234
artifact:
  file: notebook-208-release.aab
  sha256: <HASH_THUC_TE_TU_CI>
  variant: prodRelease
  minified: true
  shrinkResources: true
  baselineProfilePolicy: <GHI_CHINH_SACH_THUC_TE>
signing:
  uploadCertSha256: <CERT_PUBLIC>
  playAppSigningCertSha256: <CERT_PUBLIC_TU_CONSOLE>
distribution:
  track: internal
  status: NOT_YET_VERIFIED
evidence:
  functional: PENDING
  performance: PENDING
  onDevice: PENDING
decision: INCONCLUSIVE
```

Đây **chỉ là mẫu YAML đặt trong bài học**, không phải một file được tạo trên ổ đĩa.

Các giá trị trong `<...>` phải được điền bằng kết quả thực tế từ pipeline/Console. Không ghi SHA-256 hoặc trạng thái “active” tưởng tượng để làm đẹp biên bản.

### Những metadata cần ổn định

- `versionCode` là số phiên bản để Android/Play chọn bản nâng cấp; `versionName` có thể trùng nhau.
- **Build ID** nên sinh từ commit/artifact thực; không hardcode rồi quên đổi.
- **SHA-256 AAB** dùng để đối chiếu đúng file AAB đã build/upload, không so trực tiếp với `base.apk` mà Play tạo từ AAB.
- **App signing certificate** khi kiểm installed APK phân phối qua Play có thể **khác upload certificate**.
- **R8 mapping** phải ứng với đúng artifact/code shrink, giữ để retrace lỗi.
- Tester chỉ dùng backend/test tenant với dữ liệu tổng hợp; không đưa signing password/API tokens vào manifest.

## 6. Xác minh chính artifact được cài trên thiết bị

Một bản local QA cài bằng `adb install` không tự là bản tester đã nhận qua Google Play.

Để nói **đã xác minh bản Play-delivered**, ghi lại:

1. Console app/track/release active và `versionCode=208`.
2. Google Account tester thuộc nhóm đúng và đã opt in.
3. Thao tác **Install/Update từ Play Store**, không sideload chèn vào giữa.
4. `applicationId = com.example.offlinenotebook` trên thiết bị.
5. `versionCode = 208` và Build ID khớp manifest/commit.
6. Signer SHA-256 APK khớp **Play App Signing certificate** theo tình trạng key rotation.
7. Installer/install source như `com.android.vending` là **bằng chứng bổ sung**, không đủ một mình xác định track.
8. Khi cần, kiểm `pm path` để thấy split APK cho ABI/density/locale và đối chiếu Play bundle delivery.

### Vì sao không so bytes AAB với base.apk?

Play có thể tối ưu, tách resources/ABI và **ký APK phân phối bằng app signing key**. `sha256(notebook-208-release.aab)` không được kỳ vọng bằng `sha256(base.apk)`.

### Kể cả khi app đang có đúng versionCode 208

Nếu không có record tester/track/nguồn cài, chỉ kết luận **“thiết bị có app versionCode 208”**, không tự ghi **“đã kiểm đúng đường phân phối Internal testing”**.

## 7. Một release-like target dành cho kiểm thử và benchmark

AndroidX Macrobenchmark thường cần **target app không debuggable** và package được benchmark đúng. Instrumentation Compose có thể cần một target QA có testing hooks riêng.

| Loại artifact | Mục đích | Có được coi giống release cuối? |
| --- | --- | --- |
| `mockDebug` | Unit/UI tests nhanh, fake data | **Không**, thường chưa R8 |
| `mockMinifiedQa` | Test UI/Room/Worker trên DEX/resources đã shrink | **Gần hơn**, nhưng có thể debug/test hooks khác |
| `benchmarkReleaseLike` | Non-debuggable, profileable, cùng compiler/optimizer/fixtures | Phù hợp đo; cần đối chiếu config |
| `prodRelease.aab` | Candidate upload Play | Artifact phân phối gốc |
| **Play-installed 208** | Kiểm end-to-end đúng đường delivery | Bằng chứng mạnh cho app trên thiết bị cụ thể |

**Không trộn số đo của `mockDebug` với kết quả của `prodRelease`.** Thay process debuggability, minification, Baseline Profiles hoặc codepaths có thể thay thời gian.

### Cách tiếp cận tốt hơn

- Dùng **một reviewed source commit** và chung cấu hình code/resource optimizer cho release candidate.
- Chuẩn bị **fake test gateway/config an toàn** mà không đưa production credentials cho benchmark/PR test.
- Ghi mọi điểm khác biệt thực giữa benchmark target và Play-installed APK.
- Test **chức năng trên Play-installed APK** và **đo trên artifact được cấu hình cho benchmark** theo contract; kết luận performance gắn đúng artifact.
- Nếu có khả năng đo trực tiếp bản Play-installed qua công cụ được hỗ trợ, giữ metadata/trace và bảo đảm setup không đổi trạng thái release app.

## 8. Quy tắc ký, R8 và lưu trữ report

Ví dụ `release` build type trong Kotlin DSL:

```kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }
    }
}
```

Đây là cấu hình mẫu cho **app module**, không phải bản patch cho project thật; không chứa signing credentials.

### Những thứ cần kiểm trước khi xem số liệu

- Room entity/DAO migration và JSON converter vẫn hoạt động sau R8.
- WorkManager có thể khởi tạo worker lưu từ phiên bản trước (nếu app update).
- Dynamic drawable/XML/locale resources không bị shrink sai.
- Deep link/FileProvider authority khớp applicationId cuối.
- AAB/split APK Play sinh tương thích thiết bị tester.
- Mapping đúng build được archive với quyền thích hợp; stack trace minified được retrace.
- Upload key và app signing key phân biệt đúng, không để lộ private keys.

**Giảm APK size không tự đồng nghĩa startup nhanh hơn hoặc nghiệp vụ đúng.**

## 9. Seed dữ liệu kiểm thử có thể tái lập

Bài capstone dùng hai nhóm fixture để tránh nhầm scale:

| Fixture | Mục đích | Quy tắc |
| --- | --- | --- |
| `CAPSTONE_FUNCTIONAL_V1` | Kiểm N01/A, B01/B, outbox C01 | Ít dữ liệu, chủ động điều khiển |
| `CAPSTONE_PERF_2000_V1` | Benchmark Home 2.000 notes account A | Deterministic, timestamps/order/size cố định |

Không dùng dữ liệu người dùng thật làm fixture. Nếu một benchmark chạy với 2.000 note nhưng ứng dụng candidate chỉ có 50 note, phép đo không còn so sánh cùng workload.

### Hàm tạo fixture benchmark

```kotlin
data class SeedNote(
    val accountId: String,
    val noteId: String,
    val title: String,
    val updatedAtMillis: Long,
    val body: String
)

fun createPerfNotes(
    count: Int = 2_000,
    accountId: String = "A"
): List<SeedNote> {
    require(count > 0)
    return (1..count).map { i ->
        SeedNote(
            accountId = accountId,
            noteId = "N" + i.toString().padStart(4, '0'),
            title = "Ghi chú thử nghiệm " + i,
            updatedAtMillis = 1_700_000_000_000L +
                i * 60_000L,
            body = "x".repeat(256)
        )
    }
}
```

Không dùng `Random.Default` không seed hay `System.currentTimeMillis()` để sinh timestamp mỗi run. Kiểm `COUNT(*)=2000` và thứ tự 50 note đầu trước khi đo.

### Dữ liệu F05/F09 cần tách khỏi perf fixture

Khi kiểm C01, đảm bảo command đó có thể được ACK chủ động. Khi đo cold startup, **không** để WorkManager bất chợt gửi C01 hoặc backend thực thay đổi dataset. Hai phép thử hỏi hai câu khác nhau.

## 10. Định nghĩa bất biến dữ liệu trước khi chạy test

Các bất biến sau là tiêu chuẩn của app sổ tay trong bài:

**I01 — Account isolation.** Mọi query/command phải gắn owner A hoặc B; B không thấy/sửa N01 của A.

**I02 — Atomic local save.** Khi A sửa N01 rev7→rev8 trong offline mode, Room **ghi note và command C01 trong cùng transaction**. Nếu tạo C01 thất bại thì note update phải rollback hoặc có cơ chế giao dịch đã được chứng minh không mất lệnh.

**I03 — Local commit ≠ cloud ACK.** UI có thể báo `SavedLocal` sau commit; không được nói `Synced` trước khi server xác nhận revision/command phù hợp.

**I04 — Idempotency.** Gửi lại C01 sau timeout không được tạo sửa đổi lặp không mong muốn; server/test gateway phải dùng command ID hoặc cơ chế idempotency tương đương.

**I05 — Conflict handling.** Nếu local rev8 và remote revision thay đổi cùng lúc, app không được âm thầm ghi lùi mà bỏ sửa của user.

**I06 — Session generation.** Response/worker của A không được dùng credentials của B hoặc cập nhật UI B sau logout; kể cả khi user logout rồi đăng nhập lại A, generation vẫn phải được kiểm.

**I07 — Recovery.** Process death/reboot hoặc WorkManager retry không làm mất note/outbox. Work state `SUCCEEDED` riêng lẻ không chứng minh C01 đã ACK.

**I08 — Observability/privacy.** Logs và trace không chứa token, nội dung note thật hoặc attachment thật.

**I09 — Release reproducibility.** Mọi test và số đo có `versionCode`/`buildId` và fixture ID, không gắn kết quả debug vào release một cách suy đoán.

**I10 — Resource correctness.** R8/resource shrinking không làm mất Compose route, icons, strings, notification, FileProvider hoặc Worker.

Các bất biến này là **acceptance contract** của bài, không phải một chính sách mặc định do Android/Google Play áp đặt cho mọi ứng dụng.

## 11. Ma trận kiểm thử end-to-end F01–F18

| ID | Luồng | Assertion bắt buộc |
| --- | --- | --- |
| **F01** | Mở Play-installed release 208 | Không crash; đúng Build ID |
| **F02** | Đăng nhập A bằng test account | Session A; không có dữ liệu B |
| **F03** | Home tải từ Room | N01 hiển thị đúng; loading→ready |
| **F04** | Navigation vào N01 | Route/noteId đúng và owner A |
| **F05** | Offline save | N01 rev8 + C01 PENDING cùng local transaction |
| **F06** | Compose StateFlow update | Home/title/badge hiển thị dữ liệu mới |
| **F07** | Process recreate | Room/outbox vẫn chứa N01/C01 |
| **F08** | WorkManager schedule | Worker đúng class, constraints, owner |
| **F09** | Backend test ACK | Chỉ ACK hợp lệ mới SYNCED trong Room/UI |
| **F10** | Fake 503/timeout/401 | Retry/auth state đúng, không mất C01 |
| **F11** | Logout A → login B | N01 không lọt vào B; token không dùng sai |
| **F12** | Remote conflict rev | Giữ hoặc giải quyết sửa đổi theo policy |
| **F13** | Deep link N01 | Session guard, noteId, back stack đúng |
| **F14** | Notification/action | Icon, PendingIntent, permission đúng |
| **F15** | Attachment share | FileProvider URI/grant/MIME đúng |
| **F16** | Upgrade 207→208 | Room migration, pending WorkSpec và data không mất |
| **F17** | Locale/orientation/font scale | Resources và state phục hồi đúng |
| **F18** | Release artifact/splits | Đúng signing, ABI, locale và package |

Với F05/F09/F11 cần **assert data state**, không chỉ “UI có chữ Đã lưu”. Với F16 phải **giữ dữ liệu app sandbox** khi update, không uninstall rồi cài mới.


## 12. Room transaction: một lần lưu phải tạo cả ghi chú lẫn outbox

Trong app offline-first, lời khẳng định “N01 đã lưu” chỉ chính xác khi **dữ liệu trên thiết bị được commit theo contract**. Việc sửa note mà không tạo command tương ứng có thể làm đồng bộ bị mất vĩnh viễn.

Một adapter minh họa:

```kotlin
data class NoteRecord(
    val accountId: String,
    val noteId: String,
    val title: String,
    val localRevision: Long,
    val syncState: String
)

data class OutboxRecord(
    val commandId: String,
    val accountId: String,
    val noteId: String,
    val revision: Long,
    val status: String
)

class NotebookLocalWriter(
    private val db: NotebookDatabase,
    private val noteDao: NoteDao,
    private val outboxDao: OutboxDao
) {
    suspend fun saveOffline(
        accountId: String,
        noteId: String,
        expectedRevision: Long,
        newTitle: String,
        commandId: String
    ) {
        db.withTransaction {
            val note = requireNotNull(
                noteDao.findById(accountId, noteId)
            )
            check(note.localRevision == expectedRevision) {
                "LOCAL_REVISION_CONFLICT"
            }

            val nextRevision = expectedRevision + 1

            noteDao.update(
                note.copy(
                    title = newTitle,
                    localRevision = nextRevision,
                    syncState = "PENDING"
                )
            )

            outboxDao.insert(
                OutboxRecord(
                    commandId = commandId,
                    accountId = accountId,
                    noteId = noteId,
                    revision = nextRevision,
                    status = "PENDING"
                )
            )
        }
    }
}
```

`NotebookDatabase`, `NoteDao` và `OutboxDao` là **abstractions/DAO do dự án định nghĩa**; ví dụ minh họa transaction, không phải toàn bộ file compile sẵn. Import `androidx.room.withTransaction` cần có trong project.

### Hai điều cần test ở release-like build

- Khi `outboxDao.insert()` thất bại, phần cập nhật title/revision **phải rollback**.
- Khi local save hoàn tất, Room đọc `(A,N01)` có `localRevision=8`, `syncState=PENDING`, và command C01 owner A/revision 8 cũng PENDING.

Đừng dùng `SELECT` theo `noteId` mà bỏ `accountId` trong hệ thống nhiều tài khoản; N01 có thể là khóa logic trùng giữa A và B.

### Vì sao minified release vẫn cần DAO test?

Room sử dụng generated code, nhưng JSON mapper, migration, Hilt graph, saved-state hoặc dữ liệu khác theo variant có thể lỗi trong APK release dù DAO unit test trên JVM vẫn xanh. Ma trận nghiệm thu phải gồm **DAO integration tests** và **on-device release behavior**.

## 13. WorkManager: đo sự hoàn thành nghiệp vụ, không chỉ WorkInfo

WorkManager chịu trách nhiệm kích hoạt đồng bộ bền bỉ theo điều kiện thiết bị. Tuy nhiên:

```text
WorkManager reports SUCCEEDED
  != server đã ACK C01
  != Room N01 đang SYNCED
  != người dùng thấy dữ liệu nhất quán
```

Các bước đúng:

1. Worker đọc outbox C01 theo owner **A**.
2. Session/gateway được scope đúng với A; nếu user đang B, phải park hoặc xử lý theo thiết kế an toàn, không dùng token B.
3. Gửi C01 với idempotency key tới **backend test**.
4. Với HTTP 503 hoặc mất mạng, C01 giữ trạng thái cần retry, không đánh dấu SYNCED.
5. Với 401, ghi `AUTH_REQUIRED`/park theo policy, tránh vòng lặp retry vô hạn.
6. Chỉ sau **ACK đúng command/revision** và transaction Room, đánh dấu C01 thành ACKED và N01 SYNCED.
7. Flow phát trạng thái, Compose hiển thị nhãn mới.
8. Nếu process bị kết thúc giữa ACK và commit, retry phải kiểm trạng thái idempotent, không tạo dữ liệu trùng.

### Mô hình cổng đồng bộ (không mạng production)

```kotlin
sealed interface PushResult {
    data class Ack(
        val commandId: String,
        val acceptedRevision: Long
    ) : PushResult
    data object TransientFailure : PushResult
    data object AuthRequired : PushResult
}

interface SyncGateway {
    suspend fun push(
        command: OutboxRecord
    ): PushResult
}

class FakeSyncGateway(
    private val resultForC01: PushResult
) : SyncGateway {
    override suspend fun push(
        command: OutboxRecord
    ): PushResult {
        check(command.commandId == "C01")
        check(command.accountId == "A")
        return resultForC01
    }
}
```

Với test độc lập, dùng `FakeSyncGateway(PushResult.Ack("C01", 8))`. Nếu backend trả ACK của `C99` hay revision 7, repository **không được** đổi N01 rev8 sang SYNCED.

Trong **WorkManager integration test**, sử dụng test initialization, `TestDriver` và WorkerFactory fake theo cấu hình được project hỗ trợ. Trên **APK thực cài từ Play**, không dùng TestDriver để chứng minh WorkManager hệ thống hoạt động; thực hiện một kịch bản điều kiện mạng/backend thử có giám sát.

## 14. Session A/B và callback bất đồng bộ

Ứng dụng vẫn có thể đạt F05–F10 nhưng lỗi bảo mật khi người dùng chuyển tài khoản:

```text
T0: A đăng nhập (generation=41), mở N01
T1: A tạo command C01, đang chờ ACK
T2: A logout; session generation đổi
T3: B đăng nhập (generation=42), mở B01
T4: ACK C01 đến sau
Expected:
  - B không thấy dữ liệu N01.
  - C01 không dùng credential B.
  - Callback A không cập nhật state UI B.
  - DB vẫn phân vùng owner A/B rõ ràng.
```

Một kỹ thuật cho presentation layer:

```kotlin
data class SessionIdentity(
    val accountId: String,
    val generation: Long
)

interface SessionProvider {
    fun current(): SessionIdentity?
}

fun isStillSameSession(
    captured: SessionIdentity,
    active: SessionIdentity?
): Boolean = captured == active
```

Không chỉ so `accountId`: user có thể logout rồi login lại A; response của phiên A cũ vẫn cần bị invalidated nếu không còn hợp lệ.

### Kiểm hai tầng

- **UI/ViewModel:** response không còn thuộc active generation không được hiển thị.
- **Repository/DB/Worker:** command gắn owner và idempotency; token/gateway thuộc đúng account hoặc bị park khi không hợp lệ.

UI guard không sửa được lỗi worker gửi note A bằng token B. Với capstone, **F11 là blocker**, không phải warning nhỏ.

## 15. HTTP contract, network faults và fake backend

Để test Retrofit/JSON/retry mà không đụng production, dùng MockWebServer local hoặc test tenant riêng. Một hợp đồng ACK minh họa:

```json
{
  "command_id": "C01",
  "account_id": "A",
  "note_id": "N01",
  "accepted_revision": 8,
  "status": "ACKED"
}
```

### Các failure modes cần test

| Mã | Response từ fake gateway | Kỳ vọng |
| --- | --- | --- |
| H01 | 200 ACK C01/rev8 | Transaction đổi SYNCED |
| H02 | 503 | Giữ PENDING, retry theo policy |
| H03 | Timeout trước ACK | Giữ lệnh idempotent để retry |
| H04 | 401 | Park/auth-required; không dùng token khác |
| H05 | ACK C99/rev8 | **Không** đánh dấu C01 ACKED |
| H06 | ACK C01/rev7 | **Không** ACK N01 rev8 |
| H07 | 409 conflict | Áp conflict-resolution policy, không ghi lùi |
| H08 | Response của A tới khi B active | Không update UI/cache của B |

Đối với các test HTTP:

- Client test phải dùng URL **MockWebServer động**, không fallback production.
- Tắt hoặc kiểm strict redirects ra host khác.
- Dùng synthetic token/test data; không đưa header Authorization vào log.
- Khi cần kiểm backend thật ở staging, tenant/credentials/storage phải tách với production, có cleanup và quyền phù hợp.
- Một RequestCount ở MockWebServer **không tự chứng minh mọi SDK/worker không gửi mạng thật**; audit DI/manifest/SDK và egress policy khi cần.

## 16. Compose UI: biểu hiện đúng trạng thái thật

Một màn Note Editor có thể có nhiều trạng thái:

```kotlin
sealed interface NoteSaveUiState {
    data object Idle : NoteSaveUiState
    data object SavingLocal : NoteSaveUiState
    data object SavedLocalPendingSync : NoteSaveUiState
    data object Synced : NoteSaveUiState
    data object Conflict : NoteSaveUiState
    data object AuthRequired : NoteSaveUiState
    data class Error(val messageCode: String) : NoteSaveUiState
}
```

`SavedLocalPendingSync` dùng khi transaction local đã commit N01/C01; `Synced` chỉ có khi ACK đã được chấp nhận, không suy ra từ `WorkerResult.success` một mình.

### Pattern Compose lifecycle

```kotlin
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.material3.Text

@Composable
fun NoteSyncStatus(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.saveUiState
        .collectAsStateWithLifecycle()

    when (state) {
        NoteSaveUiState.Idle -> Unit
        NoteSaveUiState.SavingLocal -> Text("Đang lưu")
        NoteSaveUiState.SavedLocalPendingSync ->
            Text("Đã lưu trên thiết bị, chờ đồng bộ")
        NoteSaveUiState.Synced -> Text("Đã đồng bộ")
        NoteSaveUiState.Conflict -> Text("Có xung đột")
        NoteSaveUiState.AuthRequired -> Text("Cần đăng nhập lại")
        is NoteSaveUiState.Error -> Text("Không thể lưu")
    }
}
```

`NoteEditorViewModel` và property `saveUiState` do project định nghĩa, giữ `StateFlow<NoteSaveUiState>`. Đây là mẫu UI contract; muốn run cần đầy đủ Gradle dependencies/imports/ViewModel.

### Một anti-pattern về trạng thái

```kotlin
// Dễ lỗi: ghi đè trạng thái thật bằng remember không có key.
val shownStatus = remember { uiState.syncState }
```

Khi Room Flow emit `SYNCED`, UI có thể vẫn hiển thị `PENDING`. Debug bằng state emission và composition semantics, không quy ngay cho performance optimizer.

## 17. Bộ kiểm thử trên bản release không được dùng dữ liệu thật

Các nguồn dữ liệu test phải được cách ly:

| Nguồn | Dùng trong test | Không làm |
| --- | --- | --- |
| Room | In-memory/file sandbox riêng và fixture N01/C01 | Copy DB production |
| DataStore/session | Fake A/B, token không có ý nghĩa xác thực | Đọc refresh token thật |
| HTTP | MockWebServer/test tenant có kiểm soát | Fallback production |
| Worker | TestWorkerFactory/test scheduler trong integration tests | Dùng token prod để “thử cho chắc” |
| Analytics/Crash | No-op/recording test SDK nếu cần | Gửi PII/notes vào telemetry prod |
| Attachments | Tệp giả được tạo trong sandbox | Xin URI tới file riêng của user |
| Play account | Tester Google Account có quyền theo track | Chia sẻ thông tin đăng nhập thật |
| Screenshots/logs | Synthetic data và event codes | Ghi title/body private notes |

Nếu kiểm trực tiếp **release candidate có production backend**, vẫn cần tài khoản thử tổng hợp, quyền được hạn chế và cách kiểm để không làm nhiễm dữ liệu thật. Một bản “release” không đương nhiên được phép phát sinh tác vụ nguy hiểm trong môi trường sản phẩm.

### Test flags không là giải pháp bảo mật

Không nhúng một switch có thể bật từ bên ngoài trong production để thay server/credentials tùy ý. Backend selection phải theo thiết kế có kiểm soát, không làm giảm bảo mật của bản người dùng thật.

## 18. Thực hiện kiểm thử theo cấp độ bằng chứng

| Lớp test | Môi trường | Bằng chứng đạt | Không đủ để chứng minh |
| --- | --- | --- | --- |
| JVM unit | Kotlin/JUnit + fake | State machine/mapper/retry đúng | R8, Room thật, Play installed |
| Room integration | Instrumentation/in-memory | SQL/Flow/transaction/migration đúng | UI và HTTP production |
| HTTP contract | MockWebServer | JSON/headers/HTTP codes đúng | Mọi SDK đều không outbound |
| WorkManager test | TestDriver + fake factory | Constraints, worker result, owner đúng | OS scheduling trên mọi thiết bị |
| Compose UI | Android test + test graph | Semantics/loading/navigation đúng | Performance release thực |
| Minified QA smoke | APK R8/resources shrink | Code/resources runtime chạy đúng | Play signing/splits đều đúng |
| Play-installed E2E | Tester + device + backend thử | Luồng F01–F18 trên bản phân phối | Benchmark trên toàn bộ thiết bị |
| Macrobenchmark | Release-like non-debug target | Raw startup/frame latency/trace | Data correctness trên mọi account |
| Release monitoring | Play/vitals và telemetry hợp lệ | Crash/ANR theo phiên bản sau rollout | Không crash nếu chưa có samples |

**Một đường smoke test không thể phủ toàn bộ ứng dụng.** Mỗi gate cần người và công cụ phù hợp.

## 19. Chọn metric gắn với việc người dùng chờ đợi

| Câu hỏi | Metric chính phù hợp | Guardrail bổ sung |
| --- | --- | --- |
| Mở app tới Home chậm? | `timeToFullDisplayMs` khi 50 note đầu sẵn sàng | TTID, crash, ready semantics |
| Frame đầu chậm? | `timeToInitialDisplayMs` | TTFD để tránh chỉ vẽ skeleton |
| Cuộn `LazyColumn` giật? | `FrameTimingMetric` (frame duration/overrun) | Correctness, gesture/dataset |
| Room query N01 chậm? | DAO query latency với fixture cố định | Write cost, migration, Flow emissions |
| Lưu offline lâu? | Click→local transaction commit latency | Outbox invariant và UI pending |
| Sync tới ACK chậm? | C01 enqueue→valid ACK+Room commit | Retry policy, network control |
| Memory pressure? | Peak/steady-state memory theo scenario | GC, jank, process death |
| Pin tụt nhanh? | Power/energy trong protocol phù hợp | Background work frequency |

**Không dùng cùng một số để trả lời mọi câu hỏi.** Startup TTID nhanh hơn không chứng minh danh sách ghi chú hiện đầy đủ nhanh hơn; server ACK nhanh hơn không chứng minh Room đã commit.

### Điểm “full display” phải có nghĩa nghiệp vụ

Với Home 2.000 ghi chú, **fully drawn** chỉ báo sau khi data đầu tiên đã tải và nội dung quan trọng sẵn sàng. Có thể dùng AndroidX Activity Compose `ReportDrawnWhen` theo phiên bản phù hợp:

```kotlin
@Composable
fun HomeScreen(ui: HomeUiState) {
    ReportDrawnWhen {
        ui is HomeUiState.Ready &&
            ui.firstPageLoaded
    }
    HomeContent(ui)
}
```

`HomeUiState`/`HomeContent` là kiểu của app; cần AndroidX Activity Compose import và `reportFullyDrawn()` contract đúng. Không dùng `ui.items.size == 50` nếu legitimately màn có ít hơn 50 note; nên dựa **load complete** và content đúng.


## 20. AndroidX Macrobenchmark: đo cold start trên target release-like

Ví dụ kiểm Home startup bằng AndroidX Macrobenchmark:

```kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
@LargeTest
class NotebookStartupBenchmark {
    @get:Rule
    val rule = MacrobenchmarkRule()

    @Test
    fun coldStartHome() = rule.measureRepeated(
        packageName = "com.example.offlinenotebook",
        metrics = listOf(StartupTimingMetric()),
        compilationMode = CompilationMode.Partial(),
        startupMode = StartupMode.COLD,
        iterations = 12,
        setupBlock = { pressHome() },
        measureBlock = { startActivityAndWait() }
    )
}
```

### Phạm vi chứng minh

- Benchmark thao tác mở app trên package target, thu nhiều iterations. Dùng **module benchmark riêng** với dependencies/test runner đúng phiên bản.
- `StartupTimingMetric` báo TTID và TTFD khi ứng dụng phát **`reportFullyDrawn()` đúng lúc**. Không thay TTFD bằng TTID khi Home chỉ hiện skeleton.
- Target thường cần **non-debuggable** và cấu hình `profileable` phù hợp. Không attach debugger/profiler nặng.
- `CompilationMode.Partial()` là lựa chọn bài học; với 207/208 phải **cố định compilation mode/Baseline Profile policy** và kiểm thực tế trên phiên bản AndroidX.
- Công cụ quản lý process startup theo `StartupMode.COLD`, nhưng cold process **không bảo đảm mọi OS/disk cache đều cold**.
- Code trên **không seed Room**. Hãy chuẩn bị và xác minh fixture 2.000 note ngoài vùng đo.
- Một benchmark timing không xác nhận app đã commit outbox C01 đúng; F01–F18 vẫn là gate riêng.

### Không đo bằng Debug APK rồi ghi là số của Release

Nếu build 207 `debuggable=true` còn 208 `release` có R8, chênh lệch không chỉ do code thay đổi. Phải dùng hai target release-like **cùng mức optimizer/profile/config** và ghi khác biệt thật với Play-delivered artifact.

## 21. Độ mượt LazyColumn là bài đo riêng

Sau khi Home hiển thị, người dùng có thể cuộn danh sách 2.000 ghi chú. `FrameTimingMetric` đánh giá thời gian frame/overrun, không thay bằng thời gian startup.

Một test skeleton:

```kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.junit4.MacrobenchmarkRule

fun benchmarkHomeScroll(rule: MacrobenchmarkRule) =
    rule.measureRepeated(
        packageName = "com.example.offlinenotebook",
        metrics = listOf(FrameTimingMetric()),
        iterations = 12,
        setupBlock = {
            pressHome()
            startActivityAndWait()
            // Đợi LazyColumn và data fixture sẵn sàng.
        },
        measureBlock = {
            // UIAutomator thực hiện cùng thao tác fling.
        }
    )
```

**Khối này là ví dụ cấu trúc**, chưa có selector/gesture cụ thể nên không đại diện bài test hoàn chỉnh. Với Compose, `Modifier.testTag("notes-list")` không tự thành UiAutomator resource ID trong mọi cấu hình; nếu cần `By.res`, phải bật `testTagsAsResourceId` trong semantics hoặc dùng locator được UIAutomator hỗ trợ.

Cố định chiều dài gesture, vị trí list, dataset, refresh rate, ảnh/cache, animation scale và điều kiện tải nền. **TTFD giảm nhưng P90 frame overrun tăng** là tình huống cần giữ guardrail, không tự công nhận UI đã mượt hơn.

## 22. Tốc độ Room query và local save: guardrail của release

Một tối ưu index có thể giúp đọc Home nhưng tăng chi phí ghi. Query minh họa:

```sql
SELECT *
FROM notes
WHERE accountId = :accountId
ORDER BY updatedAt DESC, noteId DESC
LIMIT 50;
```

Để so 207/208, cần:

- Xác minh cùng 2.000 note, account A, title lengths, updatedAt, index/schema phiên bản.
- Đo độ trễ truy vấn Room hoặc `EXPLAIN QUERY PLAN` như một **thí nghiệm phụ**.
- Đo click Lưu→transaction local commit (note rev8 + outbox C01), không tính server ACK trong metric **local save**.
- Đo ACK→Room commit→Flow/UI riêng khi cần.
- Kiểm migration từ 207 sang 208 không làm mất note/outbox và chi phí upgrade lần đầu được báo **tách** cold startup thường ngày.
- Nếu 208 bỏ enqueue outbox khiến local save nhanh hơn, đó là **hồi quy nghiệp vụ**, không phải tối ưu hợp lệ.

## 23. Đóng băng điều kiện trước khi lấy số liệu

| Biến | Phải giữ/ghi | Tác động khi lệch |
| --- | --- | --- |
| Device/OS | Cùng máy vật lý, API/OS build/ABI | CPU/ART/I/O khác |
| Variant | Hai bản cùng mức R8/resource shrink | Debug/release bias |
| Compilation | Cùng mode và Baseline Profile policy | JIT/AOT khác |
| Startup | `StartupMode.COLD` ở hai bản | Cold/hot mix |
| Data | 2.000 note fixture deterministic | Query cost khác |
| Network | Offline ở startup Home | Latency backend làm nhiễu |
| WorkManager | Không chạy sync bất chợt | CPU/I/O contention |
| Session | Account A, same setup | Cache/permissions khác |
| Display | Cùng refresh/density/font/locale | Frame/layout khác |
| Power | Battery, charging policy nhất quán | CPU governor |
| Thermal | Theo dõi trạng thái, có cooling policy | Throttling |
| Tooling | Không attach debugger/verbosity khác | Tracing overhead |
| Identity | Build ID, hash và run ID mỗi lần | Không biết đo bản nào |

**Không tồn tại “chế độ benchmark thần kỳ” tự loại hết nhiễu.** Khi thấy một giá trị chậm bất thường, giữ sample, kiểm trace, và chỉ loại nếu có **quy tắc loại trừ định nghĩa trước**, kèm lý do.

## 24. Thiết kế repeated runs: ghép cặp khi thật sự matching

Một giao thức lý tưởng nếu môi trường cho phép cài/chuyển build có kiểm soát:

| Block | Thứ tự | Yêu cầu |
| --- | --- | --- |
| 1 | 207 → 208 | Seed và compilation như nhau |
| 2 | 208 → 207 | Cùng device/thermal protocol |
| 3 | 207 → 208 | Cùng cold-start marker |
| 4 | 208 → 207 | Reset fixture hợp lệ |
| ... | Xen kẽ/cân bằng | Ghi thời điểm và thứ tự |
| 12 | 208 → 207 | Lưu raw output/traces |

Nếu không thể cài luân phiên (do mất thời gian, signing/update constraints), có thể đo **207 một loạt rồi 208 một loạt**, nhưng lúc đó **không được coi hàng i là matched pair** chỉ vì cùng số thứ tự. Báo hai phân phối độc lập và giới hạn **order/thermal bias**.

### Quy trình cho một block

1. Đối chiếu artifact/Build ID.
2. Tạo fixture 2.000 note, kiểm count và sample IDs.
3. Cố định network, background jobs, temperature/power.
4. Chạy benchmark đã chốt trước.
5. Lưu giá trị **per iteration**, không chỉ dòng tổng kết.
6. Ghi runId, blockId, variant, order, device, compilation mode.
7. Chỉ loại lần đo theo **exclusion rules trước khi xem số**, không cherry-pick.
8. Đo bản còn lại với protocol tương đương.
9. Kiểm xu hướng tăng/giảm theo thời gian.
10. Tính thống kê theo đúng loại dữ liệu (paired hay independent).

**12 block là con số phục vụ tính toán trong bài**, không phải ngưỡng mặc định đủ bằng chứng cho mọi app. Khi nhiễu lớn hoặc hiệu ứng nhỏ, cần nhiều quan sát, thiết bị và giả định thống kê rõ ràng.

## 25. Bảng 12 cặp TTFD minh họa: 207 so với 208

**Toàn bộ số liệu trong bảng là GIẢ ĐỊNH để học phân tích, không phải benchmark đã chạy.** Giả sử mỗi hàng là một matched block hợp lệ. Metric: cold-start **Home time to full display**, đơn vị **mili giây (ms)**, thấp hơn tốt.

| Block | 207 baseline (ms) | 208 candidate (ms) | Giảm 207 − 208 (ms) |
| ---: | ---: | ---: | ---: |
| 1 | 902 | 867 | 35 |
| 2 | 924 | 882 | 42 |
| 3 | 915 | 871 | 44 |
| 4 | 948 | 895 | 53 |
| 5 | 933 | 878 | 55 |
| 6 | 909 | 863 | 46 |
| 7 | 941 | 903 | 38 |
| 8 | 921 | 886 | 35 |
| 9 | 937 | 874 | 63 |
| 10 | 956 | 897 | 59 |
| 11 | 918 | 869 | 49 |
| 12 | 947 | 889 | 58 |

Nếu một block cho hiệu âm, bản candidate đã chậm hơn trong block đó. Việc tất cả hiệu trong **bảng minh họa** dương không đủ suy ra hiệu ứng thật trên thiết bị vì số liệu chưa được thu.

## 26. Tính median, P90, MAD và paired delta

### Median

Sắp xếp 207:

```text
902, 909, 915, 918, 921, 924, 933, 937, 941, 947, 948, 956
```

\[
\operatorname{median}(207)=\frac{924+933}{2}=\boxed{928{,}5\ \mathrm{ms}}
\]

Sắp xếp 208:

```text
863, 867, 869, 871, 874, 878, 882, 886, 889, 895, 897, 903
```

\[
\operatorname{median}(208)=\frac{878+882}{2}=\boxed{880\ \mathrm{ms}}
\]

**Hiệu hai median**: 928,5 − 880 = **48,5 ms**.

Tỷ lệ giảm thời gian median:

\[
\frac{928{,}5-880}{928{,}5}\times100\%
\approx \boxed{5{,}22\%}
\]

### P90

Theo **nearest-rank** với n=12: `ceil(0.9×12)=11`, lấy phần tử thứ 11 sau sắp xếp:

- `P90(207) = 948 ms`.
- `P90(208) = 897 ms`.
- P90 giảm **51 ms** trong bảng giả.

Các thư viện dùng quy tắc percentile có thể khác (nội suy thay vì nearest-rank), nên phải ghi phương pháp.

### MAD

`MAD(X) = median(abs(X_i − median(X)))`:

- `MAD(207) = 13 ms`.
- `MAD(208) = 10 ms`.

MAD nói về độ phân tán, **không tự là confidence interval/p-value**.

### Paired improvement

Hiệu theo từng block:

```text
35, 42, 44, 53, 55, 46, 38, 35, 63, 59, 49, 58
Sắp xếp:
35, 35, 38, 42, 44, 46, 49, 53, 55, 58, 59, 63
```

**Median của hiệu từng cặp = (46+49)/2 = 47,5 ms**.

Như vậy:

- **Hiệu hai median = 48,5 ms**.
- **Median các paired deltas = 47,5 ms**.

Hai phép tính không cần bằng nhau: median không tuyến tính theo việc trừ từng cặp.

## 27. Đặt ngưỡng chấp nhận trước khi nhìn số

Một **bộ tiêu chí do bài học giả định**, không phải ngưỡng bắt buộc của Android hay Google Play:

| Gate | Ngưỡng minh họa | Vai trò |
| --- | --- | --- |
| Identity | App ID, versionCode, Build ID và signer khớp | **Bắt buộc** |
| Functional | F01–F18 áp dụng pass | **Bắt buộc** |
| Account privacy | Không lộ dữ liệu A/B | **Blocker tuyệt đối** |
| Data integrity | Rev8 + C01 PENDING; chỉ ACK hợp lệ mới SYNCED | **Bắt buộc** |
| Startup | Median TTFD candidate giảm **ít nhất 5%** | Metric chính |
| P90 | Không xấu đi >5% | Tail guardrail |
| Write latency | Median local-save không tăng >10% | Guardrail |
| Scroll | Không tăng jank vượt budget đã chốt | Guardrail |
| Reliability | Không crash/ANR/test failures nghiêm trọng | **Bắt buộc** |
| Evidence | Raw samples, traces, test ID, artifact/version | **Bắt buộc** |

### Áp với dữ liệu giả

- Median giảm **5,22%** → vượt ngưỡng **5%** minh họa.
- P90 giảm 948 → 897 ms → không hồi quy trong bảng này.
- MAD giảm 13 → 10 ms → số liệu giả phân tán ít hơn.

**Chưa có bằng chứng thật về write latency, jank, correctness, crash và Play-installed identity.** Quyết định hiện tại là **INCONCLUSIVE**, không GO.

Nếu F11 thất bại (B thấy dữ liệu A), kết luận **NO-GO** bất kể startup giảm bao nhiêu phần trăm.

## 28. A/A control và độ bất định

**A/A test:** đo **cùng một build** dưới hai nhãn A1/A2 với setup giống thiết kế 207/208. Nếu chỉ do order/thermal mà A/A cho chênh 8%, kết quả 5,22% của thí nghiệm chính chưa đáng tin.

**Paired bootstrap:** khi có matched blocks đúng nghĩa, lấy mẫu có hoàn lại từ vector 12 hiệu `d_i`, tính median nhiều lần và lấy percentile interval. Nhưng:

- 10.000 bootstrap resamples vẫn chỉ dựa trên **12 blocks gốc**, không phải 10.000 lần chạy thật.
- Run liên tiếp có thể tương quan do thermal/cache; resampling thường có thể đánh giá độ bất định quá lạc quan.
- P90 của 12 samples rất không ổn định.
- Không gọi “statistically significant” khi chưa có phương pháp/assumptions đúng.
- Nếu A/B là **hai nhóm độc lập**, resample từng nhóm riêng, không dùng paired analysis.

**Thống kê không sửa được việc đo 207 debug với 208 release**, hay dữ liệu Room khác nhau. Phải thiết kế lại phép đo trước.

## 29. Đọc traces để hiểu vì sao số đo thay đổi

Khi 208 có median tốt hơn, đối chiếu các iterations tương đương:

1. TTID giảm, TTFD giảm hay chỉ một trong hai?
2. Room query có thật sự chiếm critical path của Home-ready?
3. ViewModel Flow thu theo lifecycle đúng không?
4. Compose composition/layout/draw, image loading, GC có khác?
5. ART compilation/Profiles có thực sự giống nhau?
6. WorkManager có chạy đồng thời trong một bản không?
7. Thermal/CPU frequency/I/O wait có drift theo thứ tự?
8. ReportFullyDrawn marker có báo sớm hơn do code thay đổi?
9. Missing measurements/failed iterations được ghi đủ chưa?
10. Trace được gắn đúng versionCode/Build ID và tool settings chưa?

| Quan sát | Cách diễn giải |
| --- | --- |
| TTID giảm, TTFD không đổi | Skeleton nhanh hơn, nội dung chưa cải thiện |
| TTFD giảm, TTID không đổi | Data/list-ready path có thể nhanh hơn |
| DAO nhanh hơn, TTFD không đổi | DAO có thể không phải bottleneck end-to-end |
| Median giảm, P90 tăng | Cần điều tra tail regressions |
| UI startup nhanh nhưng F05 mất C01 | **NO-GO** vì dữ liệu sai |
| A/A cũng lệch nhiều | Protocol có bias, sửa setup |
| Một trace rất nhanh | Không đủ đại diện toàn phân phối |

Một trace là **manh mối**, không thay nhiều lần đo hoặc correctness tests.

## 30. Đối chiếu đa thiết bị và độ bao phủ

Một máy vật lý không đại diện tất cả Android devices:

| Nhóm thiết bị | Rủi ro cần kiểm |
| --- | --- |
| Low-end | Cold startup/Room I/O/memory pressure |
| Tầm trung | Background scheduling, scroll jank |
| High-end | Bottleneck chuyển sang UI/network |
| API level khác | Notifications, background restrictions |
| ABI/density khác | Native libs, split APK/resources |
| Locale/font scale khác | Compose layout, strings/plurals |
| Offline/online | WorkManager constraints, retries |
| Fresh install/update | Room migration, pending Worker |

Đừng gộp **12 runs trên máy mạnh + 12 runs máy yếu** thành “24 observations độc lập trên một máy”. Báo **per-device distributions** và nếu tổng hợp, áp dụng thiết kế/thống kê theo nhóm thiết bị.

“Không thấy crash” khi mới có 3 lượt mở app không bằng “không có crash”; báo số mẫu, thời gian theo dõi và coverage.


## 31. Hàm Kotlin đối chiếu phép tính từ raw samples

Có thể viết các hàm phân tích số liệu thuần Kotlin; chạy trong **JVM test/tool phân tích riêng**, không đưa chúng vào `measureBlock` đang đo app.

```kotlin
import kotlin.math.abs
import kotlin.math.ceil

fun medianMs(samples: List<Double>): Double {
    require(samples.isNotEmpty())
    val sorted = samples.sorted()
    val n = sorted.size

    return if (n % 2 == 0) {
        (sorted[n / 2 - 1] + sorted[n / 2]) / 2.0
    } else {
        sorted[n / 2]
    }
}

fun p90NearestRankMs(samples: List<Double>): Double {
    require(samples.isNotEmpty())
    val sorted = samples.sorted()
    val rank = ceil(sorted.size * 0.90).toInt()
    return sorted[rank - 1]
}

fun madMs(samples: List<Double>): Double {
    val center = medianMs(samples)
    return medianMs(samples.map { abs(it - center) })
}

fun pairedDeltasMs(
    baseline: List<Double>,
    candidate: List<Double>
): List<Double> {
    require(baseline.isNotEmpty())
    require(baseline.size == candidate.size)
    return baseline.zip(candidate) { a, b -> a - b }
}
```

Unit test đối chiếu đúng số liệu giả:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class CapstoneMetricsSummaryTest {
    private val old = listOf(
        902.0, 924.0, 915.0, 948.0,
        933.0, 909.0, 941.0, 921.0,
        937.0, 956.0, 918.0, 947.0
    )
    private val next = listOf(
        867.0, 882.0, 871.0, 895.0,
        878.0, 863.0, 903.0, 886.0,
        874.0, 897.0, 869.0, 889.0
    )

    @Test
    fun syntheticSummariesMatchHandCalculations() {
        assertEquals(928.5, medianMs(old), 0.001)
        assertEquals(880.0, medianMs(next), 0.001)
        assertEquals(948.0, p90NearestRankMs(old), 0.001)
        assertEquals(897.0, p90NearestRankMs(next), 0.001)
        assertEquals(13.0, madMs(old), 0.001)
        assertEquals(10.0, madMs(next), 0.001)

        val paired = pairedDeltasMs(old, next)
        assertEquals(47.5, medianMs(paired), 0.001)
        assertEquals(
            48.5,
            medianMs(old) - medianMs(next),
            0.001
        )
    }
}
```

**Đây là kiểm thử tính toán trên mảng giả**, không phải bằng chứng đã chạy benchmark hay kiểm app 208. Nếu dữ liệu thật **không phải matched pairs**, không được gọi `pairedDeltasMs()` rồi diễn giải kết quả như hiệu ghép cặp hợp lệ.

### Khi raw data có missing iteration

Không điền missing value thành `0` hoặc xóa các sample chậm sau khi xem kết quả. Ghi rõ iteration bị lỗi, lý do, test runner output và quy tắc thay thế/loại đã định trước.

## 32. CI và release gates: không để kết quả test mất nguồn gốc

Một pipeline capstone có thể có các stages:

```mermaid
flowchart TD
    S["Reviewed commit"] --> U["JVM unit + static checks"]
    U --> IN["Room / HTTP / WorkManager integration"]
    IN --> UI["Minified QA Android tests"]
    UI --> ART["Build signed AAB + hash + mapping"]
    ART --> ID["Track/device installed identity"]
    ID --> PERF["Release-like Macrobenchmark + trace"]
    PERF --> JOIN["Join artifacts by buildId/version/fixture"]
    JOIN --> G{"Functional + performance + security pass?"}
    G -->|"No"| STOP["Block / repair / retest"]
    G -->|"Insufficient"| MORE["Collect missing evidence"]
    G -->|"Yes"| AP["Protected release approval"]
```

### Những task Gradle mang tính minh họa

```text
./gradlew :app:testMockDebugUnitTest
./gradlew :app:connectedMockMinifiedQaAndroidTest
./gradlew :app:bundleProdRelease
./gradlew :benchmark:connectedAndroidTest
```

**Không phải mọi project có các task này.** `mockMinifiedQa`, module `benchmark` và test variants phải được định nghĩa đúng theo Gradle/AGP. Lệnh chỉ minh họa đường kiểm, **chưa được thực thi ở STEP 4**.

### Các quy tắc bảo vệ pipeline

- PR jobs không được cấp production signing/publishing credentials.
- Test HTTP phải dùng fixture/fake/staging tenant được cho phép.
- Build release được cấp khóa ở workflow riêng có quyền hạn thích hợp; không commit keystore/password.
- Artifact AAB và R8 mapping lưu cùng git commit, Build ID và checksum.
- Không deploy/publish tự động chỉ từ kết quả một suite unit tests.
- Device tests/benchmark phải chỉ rõ target Build ID, variant và device/OS.
- Nếu một gate chưa có dữ liệu, đặt **PENDING/INCONCLUSIVE**, không auto-pass.
- Nếu một gate phát hiện mất dữ liệu hoặc lộ account, **block release** bất kể performance.

## 33. Release evidence pack: nối “test pass” với “đã đo đúng bản”

Một hồ sơ có thể dùng bảng sau:

| Evidence ID | Nội dung | Nguồn | Giá trị cần ghi |
| --- | --- | --- | --- |
| E01 | Build provenance | CI | commit, Build ID, variant |
| E02 | AAB identity | CI artifacts | filename, SHA-256, versionCode |
| E03 | R8 metadata | CI artifacts | mapping/version, shrink flags |
| E04 | Distribution | Play Console | app, track, release status |
| E05 | Installed identity | PackageManager/ADB | app ID, versionCode, Build ID |
| E06 | Signing/source | Device + Console | app signing cert, install source |
| E07 | Functional results | Android/JVM/QA reports | F01–F18 pass/fail/skip |
| E08 | DB invariants | Room/DAO tests | rev8, C01 PENDING, ACK |
| E09 | Account isolation | UI/backend tests | không lẫn A/B |
| E10 | Startup samples | Macrobenchmark | per-iteration TTFD + traces |
| E11 | Scroll/write guardrails | Benchmarks/instrumentation | distributions và thresholds |
| E12 | Device coverage | Lab/Play QA | model, API, locale/ABI |
| E13 | Known limitations | QA review | missing tests/caveats |
| E14 | Decision | Release owner | GO/NO-GO/INCONCLUSIVE |

**E01–E14 là danh sách bằng chứng cần thu**, không phải xác nhận chúng đã tồn tại. Đặt link ID hoặc path nội bộ đã kiểm tra khi chạy thật; không bịa file hoặc URL.

### Mẫu bản ghi máy đọc được

```yaml
experiment: NOTEBOOK-CAPSTONE-RC208
observedAt: <ACTUAL_TIMESTAMP>
release:
  packageName: com.example.offlinenotebook
  versionCode: 208
  buildId: NOTEBOOK-RC208-abc1234
  commit: abc1234
  aabSha256: <ACTUAL_HASH>
  signerSha256: <ACTUAL_PLAY_APP_SIGNER>
  track: <ACTUAL_TRACK>
  distributionVerified: false
device:
  model: <ACTUAL>
  apiLevel: <ACTUAL>
  abi: <ACTUAL>
  locale: <ACTUAL>
fixture:
  functional: CAPSTONE_FUNCTIONAL_V1
  performance: CAPSTONE_PERF_2000_V1
  account: A
benchmark:
  metric: timeToFullDisplayMs
  startupMode: COLD
  compilationMode: <ACTUAL>
  baselineProfilePolicy: <ACTUAL>
  samples: <ACTUAL_RAW_SAMPLES>
  quantile: nearest-rank
functionalResults: PENDING
securityResults: PENDING
perfResults: PENDING
decision: INCONCLUSIVE
notes: Template only; no actual app/device test executed
```

Đây chỉ là định dạng **minh họa** để người học chuẩn bị. Chỉ điền `<ACTUAL>` bằng giá trị quan sát từ công cụ thật, và không lưu token/password/note body riêng tư trong file.

## 34. Điều tra sự cố trước khi chấp nhận bản 208

Một cuộc họp triage nên phân loại lỗi thay vì chỉ nhìn tỷ lệ pass tổng:

### Tình huống 1: mọi JVM test xanh, Play release crash lúc mở

Kiểm bản đã cài và stack trace được retrace bằng **mapping của đúng 208**. Xác định Hilt/Room/serialization/manifest/resource lỗi ở minified runtime. Đừng lấy debug test pass làm phản chứng.

### Tình huống 2: Home TTFD giảm, lưu offline mất C01

**NO-GO** do I02/I03 sai. Kiểm Room transaction và Outbox DAO, sửa nghiệp vụ rồi benchmark lại cùng chức năng; không chấp nhận một tối ưu bỏ bớt công việc.

### Tình huống 3: WorkManager chạy nhưng state luôn PENDING

Phân biệt worker đã chạy, HTTP đã ACK, DB đã commit và UI đã collect. Kiểm C01 owner/revision, idempotency, session, constraint/retry. Không coi `WorkInfo.SUCCEEDED` bằng `Synced`.

### Tình huống 4: đo hai phiên bản với Baseline Profile khác

Đây là một biến thực nghiệm. Nếu mục tiêu là đo **tổng hiệu quả release** (bao gồm profile thay đổi), có thể báo đó là **release-level comparison**, không quy riêng cho index/Compose. Nếu muốn cô lập một tối ưu, giữ profile policy giống nhau hoặc thiết kế thử nghiệm nhân tố.

### Tình huống 5: bản Play-installed không đúng build ID

**Dừng kết luận release**. Kiểm opt-in, eligibility, versionCode precedence, draft/managed publishing, sideload cũ, signing, install source. Không dùng số benchmark của một artifact khác để lấp bằng chứng thiếu.

### Tình huống 6: phiên bản 208 có median giảm nhưng jank tăng

Đối chiếu metric guardrail và slow frame traces. Nếu quá budget đã chốt, vẫn **NO-GO hoặc cần sửa** dù primary startup đạt.

### Tình huống 7: A/A baseline cũng chênh mạnh

Đánh giá thermal/order/cache, giảm nhiễu bằng fixture và block design trước khi tăng số samples. Không tự xóa outliers hợp lệ để ép kết quả.

### Tình huống 8: update 207→208 làm mất pending Work

Kiểm Worker class-name compatibility, DB migration, WorkManager initialization/WorkerFactory và signing/update path. Test fresh install pass không bao phủ pending work của bản trước.

## 35. Bài thực hành: ra quyết định GO/NO-GO từ ba loại bằng chứng

### Dữ kiện chung

Dùng release candidate giả **208**, baseline **207**, cùng dữ liệu tại mục 2, ma trận F01–F18, bảng 12 cặp TTFD ở mục 25 và ngưỡng minh họa ở mục 27. Trong **mỗi câu A–L**, điều kiện bổ sung là **độc lập**, không tích lũy sự cố hoặc trạng thái giữa các câu.

**Câu A — Sai artifact:** JVM/Compose tests đều xanh nhưng thiết bị Play tester có `versionCode=207`, trong khi bảng báo cáo ghi 208. Có được ký nghiệm thu 208 chưa?

**Câu B — Median:** Tính median TTFD của 207/208, chênh lệch hai median và tỷ lệ giảm thời gian so với 207.

**Câu C — P90 và MAD:** Với định nghĩa nearest-rank, tính P90 của 207/208 và MAD mỗi nhóm. Kết quả mô tả gì, **chưa chứng minh được gì**?

**Câu D — Ghép cặp:** Median của 12 hiệu `207_i−208_i` bằng bao nhiêu? Nó có nhất thiết bằng hiệu hai median không?

**Câu E — Không có matching thật:** Trong một phép đo khác, team chạy 207 cả ngày đầu và 208 ngày sau, không lưu thermal/order. Có hợp lệ gọi các hàng i là paired trial?

**Câu F — Offline save sai:** Trên bản 208, UI báo “Đã lưu trên thiết bị” nhưng Room có N01 revision 8 mà **không có C01**. Quyết định nghiệm thu?

**Câu G — ACK sai revision:** Fake gateway ACK C01/revision 7 trong khi N01 local revision 8; worker đổi SYNCED. Gate nào sai?

**Câu H — Rò tài khoản:** User A logout, B login; callback muộn ghi N01 của A vào màn B. Startup 208 giảm hơn 5%. Quyết định?

**Câu I — Không có benchmark thật:** Tất cả functional tests giả định pass, bảng số liệu duy nhất là 12 cặp ở mục 25, không có trace/APK/device records. Có thể ghi performance PASS?

**Câu J — Jank hồi quy:** Startup median đạt ngưỡng, nhưng FrameTimingMetric vượt budget jank đã định. Có được bỏ guardrail vì startup là metric chính?

**Câu K — Test cài mới, quên nâng cấp:** 208 mới cài chạy tốt; trên update từ 207 giữ pending WorkSpec, worker không khởi tạo. Cần kiểm và sửa gì?

**Câu L — Hồ sơ cuối:** Identity bản 208 khớp, F01–F18 pass, tất cả perf guardrails đo thật đạt trên thiết bị mục tiêu, CI lưu raw traces và không có blocker. Trong giả định này có thể ký quyết định gì, và phải ghi giới hạn nào?

## 36. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Chưa.** Thiết bị đang chạy 207, không phải 208; cần kiểm track/opt-in/version precedence rồi cài/xác minh lại candidate. |
| **B** | Median 207 = **928,5 ms**, 208 = **880 ms**; giảm **48,5 ms**, khoảng **5,22% thời gian**. |
| **C** | P90 nearest-rank 207 = **948 ms**, 208 = **897 ms**; MAD 207 = **13 ms**, 208 = **10 ms**. Đây là mô tả tập số **giả**, chưa xác nhận hiệu ứng trên thiết bị thật. |
| **D** | Median paired deltas = **47,5 ms**, khác hiệu hai median **48,5 ms**; median không tuyến tính. |
| **E** | **Không.** Đây là hai nhóm theo thứ tự/ngày khác nhau; chỉ nên so như independent distributions kèm giới hạn order/thermal bias hoặc đo lại matched blocks đúng. |
| **F** | **NO-GO.** Vi phạm transaction note+outbox; sửa Room atomic save rồi chạy lại correctness và performance. |
| **G** | **NO-GO.** ACK không khớp revision, vi phạm I03/I04; C01 phải còn chờ/conflict theo policy, không Synced. |
| **H** | **NO-GO ngay.** Lộ dữ liệu A/B là lỗi bảo mật; performance cải thiện không bù được. |
| **I** | **Không.** Bảng ở mục 25 là bài toán, không phải raw benchmark từ thiết bị. Ghi INCONCLUSIVE cho perf, thu đo thật. |
| **J** | **Không.** Jank là guardrail đã chốt; phải phân tích slow frames/khắc phục rồi kiểm lại. |
| **K** | Kiểm migration, WorkSpec class name/R8, WorkerFactory, signing/update path; test **207→208 giữ data**, không chỉ reinstall. |
| **L** | Có thể đề xuất **GO có phạm vi** và chờ phê duyệt release theo quy trình; ghi rõ devices, OS, workload, bản/track, thời gian/coverage, limitations và monitoring sau rollout. |

### Bài lập trình thực hành

1. Viết fixture `CAPSTONE_FUNCTIONAL_V1` cho A/N01, B/B01 và C01.
2. Viết test Room transaction đảm bảo N01 update + C01 insert atomic.
3. Viết HTTP contract test ACK C01/rev8, reject ACK C99/rev7.
4. Dựng Compose semantics tests cho Idle/Loading/SavedLocal/Synced/Error.
5. Test WorkManager fake gateway với 503/401 và session A→B.
6. Kiểm release identity trước khi chạy F01–F18 trên thiết bị.
7. Viết Macrobenchmark cold start với fixture 2.000 note đã seed.
8. Thu raw metrics từ tool; không copy số giả vào report thật.
9. Tính median/P90/MAD và điều kiện validity bằng hàm Kotlin mục 31.
10. Kiểm jank/write latency là guardrails tách khỏi startup.
11. Tạo release evidence pack E01–E14 với trạng thái PENDING theo mặc định.
12. Viết quyết định GO/NO-GO/INCONCLUSIVE cùng bằng chứng/giới hạn.

**Tiêu chí đạt:** người học chứng minh được **cùng bản cài, cùng dữ liệu, kiểm thử đúng bất biến, phép đo có phương pháp và kết luận release có thể audit**, thay vì chỉ có một báo cáo test xanh.

## 37. Mẫu biên bản duyệt cuối của capstone

Một decision record ngắn gọn nhưng đủ dữ kiện:

```text
Release: NOTEBOOK-RC-208
App: com.example.offlinenotebook
Version: 2.8.0-rc1 (208)
Source: abc1234
Artifact SHA-256: <ACTUAL>
Installed signer: <ACTUAL>
Track / device / OS: <ACTUAL>
Functional coverage: F01-F18 <PASS/FAIL/SKIP + evidence>
Critical invariants: I01-I10 <PASS/FAIL>
Performance:
  Startup median 207/208: <ACTUAL>
  P90 + MAD: <ACTUAL>
  Scroll frame guardrail: <ACTUAL>
  Write latency guardrail: <ACTUAL>
  Raw samples/trace IDs: <ACTUAL>
  Exclusions/thermal/compilation: <ACTUAL>
Open blockers: <LIST>
Decision: GO / NO-GO / INCONCLUSIVE
Owner: <AUTHORIZED_REVIEWER>
```

Trong bài học này, khi chưa có phép đo/thao tác thực, mọi mục có `<ACTUAL>` vẫn **chưa xác minh**. Quyết định mặc định là **INCONCLUSIVE**, không phải GO.

### Một quyết định có tính điều kiện

Giả sử 208 qua tất cả tests trong một nhóm máy tầm trung, có thể ghi “GO cho Internal testing trên nhóm máy đã thử, với monitoring/rollback plan”, chứ không hứa “mọi Android device luôn đúng”. Nếu release owner yêu cầu thêm low-end device, đó là **điều kiện còn thiếu**, không được tự coi đã đạt.

## 38. Bảng lỗi thường gặp khi đối chiếu test và số đo

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Test debug, đo release | Không cùng artifact/config | Release-like target + identity |
| Không ghi Build ID | Không truy vết được kết quả | Commit/manifest/checksum |
| Dùng hash AAB so base.apk | Khác bytes/định dạng | So metadata/signer đúng |
| Coi Play Store “Open” là đã có 208 | App có thể là bản cũ | Đọc installed versionCode |
| So upload cert với installed cert | Hai vai trò ký khác | Dùng app signing cert |
| Test Home rồi gọi toàn bộ app đạt | Thiếu luồng offline/account | F01–F18 matrix |
| Báo SavedLocal là Synced | Bỏ qua server ACK | Kiểm C01/revision và DB |
| WorkInfo SUCCEEDED coi là ACK | Work result không là business state | Assert outbox/SYNCED |
| Chỉ kiểm mới cài | Bỏ Room/WorkSpec upgrade bugs | Test 207→208 |
| Fake app nhưng Worker real network | Có thể dùng production | WorkerFactory/test tenant |
| Dùng dữ liệu người dùng thật | Privacy/side effects | Synthetic fixtures |
| Khác dữ liệu 207/208 | Không so workload | Deterministic seed |
| Cold vs hot startup | Không cùng scenario | Fixed StartupMode |
| ART/profile khác nhưng quy công cho code | Confounding | Chốt profile hoặc báo release-level |
| Một lần đo đã nói nhanh hơn | Dễ do noise | Nhiều iterations |
| Chỉ lưu p50 summary | Không thấy drift/outlier | Raw per-iteration metrics |
| Xóa outlier sau khi xem số | Selection bias | Exclusion policy trước đo |
| Ghép hai chuỗi độc lập thành cặp | Paired inference sai | Matched blocks thật |
| P90 mà không nêu định nghĩa | Các tool khác nhau | Ghi nearest-rank/interpolation |
| 10k bootstrap = 10k lần đo | Overclaim independence | Ghi số blocks thật |
| Chỉ benchmark startup | Bỏ jank/write regression | Guardrails riêng |
| TTID thay TTFD | Skeleton nhanh nhưng data chậm | Correct fully drawn marker |
| Gộp kết quả nhiều máy như một máy | Pseudo-replication | Per-device analysis |
| “Không có crash” từ ít samples | Thiếu coverage | Ghi observation window |
| Functional fail nhưng startup pass | Mất dữ liệu/bảo mật | **NO-GO** |
| Thiếu proof mà ghi PASS | Không audit được | **INCONCLUSIVE** |
| STEP 4 viết xong coi đã test | Nhầm quy trình | STEP 6/QA/build riêng |

## 39. Checklist nghiệm thu trước khi mở rộng phát hành

- [ ] Đúng **một** source commit/Build ID được duyệt cho candidate 208.
- [ ] app ID, versionCode, versionName, commit, SHA-256 AAB được ghi.
- [ ] R8/resource shrinking và mapping đúng variant đã kiểm.
- [ ] Signing identity phù hợp; upload cert không bị nhầm app signing cert.
- [ ] Play Console track/release/tester opt-in được xác minh nếu kiểm Play delivery.
- [ ] Installed app ID/versionCode/Build ID khớp release manifest.
- [ ] Cùng phiên bản/thiết bị được gắn vào test case và metric.
- [ ] Có fixture tổng hợp A/N01, B/B01, C01.
- [ ] Không lấy dữ liệu/credentials/attachments của người dùng thật.
- [ ] F01–F18 áp dụng có kết quả và evidence IDs.
- [ ] I01–I10 không có blocker về account/data integrity.
- [ ] Note rev7→8 và outbox C01 được ghi atomically khi offline.
- [ ] `SavedLocal` không bị báo thành `Synced` trước ACK.
- [ ] ACK command/revision sai không được commit.
- [ ] 503/timeout/401 và retry được kiểm với fake/test gateway.
- [ ] WorkManager không dùng token B cho command C01 của A.
- [ ] Session generation loại callback cũ khi đổi tài khoản.
- [ ] Process restart và upgrade 207→208 không mất note/outbox.
- [ ] Compose Flow/lifecycle/navigation/deep links hoạt động trên minified build.
- [ ] Resource shrink không làm mất drawable/XML/locale/notification.
- [ ] FileProvider/URI permissions được test với file giả.
- [ ] Performance metric chính và guardrails được chốt **trước khi đo**.
- [ ] Startup target non-debuggable/profileable theo yêu cầu benchmark.
- [ ] TTID và TTFD được định nghĩa đúng, fully drawn marker không báo sớm.
- [ ] Fixture 2.000 note và network/background state cố định cho perf.
- [ ] Cùng compilation mode/Baseline Profile policy hoặc ghi rõ thay đổi.
- [ ] Device/API/ABI/refresh/font/power/thermal được ghi nhận.
- [ ] Có repeated runs và raw per-iteration results, không chỉ screenshot summary.
- [ ] Có kiểm xu hướng theo thời gian và outliers/failed runs.
- [ ] Chỉ dùng paired deltas nếu matched blocks thật.
- [ ] Median/P90/MAD được tính với phương pháp/đơn vị rõ.
- [ ] Có A/A noise check hoặc mô tả giới hạn tương đương khi cần.
- [ ] Scroll jank, Room write latency và reliability guardrails được xét.
- [ ] Khi có nhiều thiết bị, báo theo từng nhóm máy.
- [ ] Trace/profiling evidence gắn đúng version/build/metric.
- [ ] Không để token/nội dung private notes lọt vào logs/traces/CI artifacts.
- [ ] E01–E14 được chuẩn bị với evidence thực, không tự PASS mục chưa chạy.
- [ ] Mọi blocker được xử lý và có test regression trước khi mở rộng rollout.
- [ ] Có người phê duyệt, phạm vi GO và kế hoạch monitoring/hotfix.
- [ ] Kết luận ghi rõ **GO / NO-GO / INCONCLUSIVE** với lý do.
- [ ] Không dùng số giả ở mục 25 để chứng nhận release thật.
- [ ] Không coi STEP 4 viết Markdown là đã thực thi Gradle/benchmark/Play/STEP 6.

## 40. Ghi nhớ

- **Capstone đòi nối kiểm thử và số đo với đúng bản release**: app ID/version/build ID, signing, track, fixture và thiết bị.
- **Test pass không tự chứng minh performance đạt; metric đẹp không tự chứng minh nghiệp vụ đúng.** Cả hai đều cần gate riêng.
- **Room local save và outbox phải nhất quán**, không có chuyện note rev8 thành SYNCED trước ACK C01 hợp lệ.
- **WorkManager, session A/B, process restart và nâng cấp ứng dụng** là các luồng quan trọng, không thể chỉ test Home.
- **Release-like benchmark khác debug test**. Phải ghi khác biệt thật nếu đo không trực tiếp trên Play-installed artifact.
- **TTID khác TTFD**, và startup khác scroll jank/Room write/network sync.
- **Đo lặp trong điều kiện kiểm soát**, giữ raw samples/traces; median, P90, MAD chỉ mô tả dữ liệu đúng scenario.
- **Paired delta đòi matched blocks có thật**, không ghép hai dãy theo chỉ số cho tiện.
- **Bảng giả trong bài** có median 207 **928,5 ms**, 208 **880 ms**, giảm **48,5 ms (~5,22%)**, P90 948/897 ms; không phải kết quả đo thật.
- **Không có bằng chứng thì ghi INCONCLUSIVE**; sai account/dữ liệu thì NO-GO dù startup giảm.
- **Ký GO chỉ cho phạm vi đã xác minh**, có release evidence pack, người phê duyệt và kế hoạch theo dõi sau rollout.
- **STEP 4 chỉ ghi nội dung Knowledge**. Chạy benchmark, kiểm artifact thật, phát hành Play và Content QA STEP 6 là các bước riêng.

### Tài liệu tham khảo chính thức

- [Android Developers — Benchmark your app](https://developer.android.com/topic/performance/benchmarking/overview): chọn công cụ và định nghĩa metric.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): setup, startup/frames, target constraints.
- [Android Developers — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-write): `MacrobenchmarkRule`, `StartupTimingMetric` và repeat.
- [Android Developers — Benchmark metrics](https://developer.android.com/topic/performance/benchmarking/metrics): TTID/TTFD, frame timing.
- [Android Developers — App startup time](https://developer.android.com/topic/performance/vitals/launch-time): full display marker và startup reporting.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): compilation/profile policy.
- [Android Developers — Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance): UI recomposition, tracing và rendering.
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing): semantics và instrumentation.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): database, DAO, transaction và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): scheduling và durable work.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): TestDriver/WorkerFactory.
- [Android Developers — Shrink your app](https://developer.android.com/build/shrink-code): R8 và resource shrinking.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): signing identity và Play App Signing.
- [Android Developers — App Bundle](https://developer.android.com/guide/app-bundle): release AAB và split APK.
- [Google Play Console Help — Set up a test](https://support.google.com/googleplay/android-developer/answer/9845334): testing tracks/opt-in.
- [Google Play Console Help — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348): release states.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): dữ liệu và secrets.

