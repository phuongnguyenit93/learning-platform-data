# Viết tiêu chí đạt cho sổ tay trước lần phát hành thử

> **Học phần:** Chiến lược kiểm thử  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình theo ViewModel, StateFlow và luồng dữ liệu; lưu ghi chú trong Room; đồng bộ offline bằng WorkManager; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
> **Trọng tâm:** Biến yêu cầu “ứng dụng sổ tay đã đủ tốt để phát hành thử” thành **tiêu chí nghiệm thu cụ thể, đo được, có người chịu trách nhiệm, có bằng chứng và điều kiện chặn phát hành**.

## 1. Tình huống: nhóm chuẩn bị phát hành thử Sổ Tay

Giả sử nhóm đang xây dựng ứng dụng **Sổ Tay**, dự kiến đưa bản **Beta 0.9.0** đến nhóm người thử nội bộ. Đây là **tình huống minh họa**, không khẳng định là phiên bản hoặc roadmap của một ứng dụng có thật.

Tính năng nằm trong phạm vi thử nghiệm:

- Đăng nhập, đăng xuất và chuyển giữa tài khoản A/B.
- Tạo, sửa, tìm và xóa ghi chú bằng Jetpack Compose.
- Lưu nội dung ở Room ngay khi người dùng thao tác, không bắt buộc có mạng.
- Lưu hàng đợi đồng bộ (outbox) và dùng WorkManager thử gửi khi đủ điều kiện mạng.
- Nhận thay đổi từ backend, tránh cập nhật trùng hoặc làm mất chỉnh sửa local.
- Hiển thị trạng thái đang lưu, đã lưu trên máy, chờ đồng bộ và lỗi.
- Bảo vệ dữ liệu riêng của từng tài khoản, bao gồm khi app bị kill hoặc chuyển phiên.
- Phát hành bản test thông qua kênh thử nghiệm được Google Play hỗ trợ.

Những chức năng **không mặc định có trong phạm vi**: thanh toán, App Widget, chỉnh sửa cộng tác đồng thời, mã hóa đầu cuối, chia sẻ public link, đồng bộ ảnh nặng. Nếu release thực tế có các tính năng này, nhóm **phải bổ sung tiêu chí riêng trước khi coi bản beta đạt**.

**Vấn đề:** “Tất cả màn hình đã chạy” không chứng minh rằng ghi chú không mất, dữ liệu A không rò sang B, thao tác offline không sinh bản ghi trùng, hoặc file AAB đã sẵn sàng cho người thử. Cần một **release acceptance contract** rõ ràng.

## 2. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **acceptance criterion**, test case, test plan, quality gate và điều kiện triển khai.
2. Viết tiêu chí bằng mẫu **Given – When – Then** có điều kiện đầu vào, hành động và kết quả quan sát được.
3. Gắn mỗi tiêu chí với mã ID, mức độ nghiêm trọng, môi trường, người phụ trách và bằng chứng.
4. Xây dựng bộ tiêu chí riêng cho ghi chú offline-first, Room, WorkManager, ViewModel/Compose và tài khoản A/B.
5. Phân biệt việc **lưu local thành công** với việc **server đã xác nhận đồng bộ**.
6. Thiết kế test không mất dữ liệu qua offline, retry, process death, migration và chuyển tài khoản.
7. Viết tiêu chí hiệu năng, khả năng tiếp cận và an toàn bằng **ngưỡng đã thống nhất**, không giả làm tiêu chuẩn cứng của Android.
8. Phân tầng unit, integration, instrumentation, end-to-end, thiết bị thực và kiểm thử phát hành.
9. Tổ chức ma trận thiết bị/phiên bản Android và bằng chứng chạy test có thể truy ngược.
10. Tổng hợp pass/fail/blocked, quản lý ngoại lệ và ra quyết định **GO / CONDITIONAL GO / NO-GO** có căn cứ.
11. Chuẩn bị checklist trước khi đưa AAB lên kênh thử nghiệm Google Play.
12. Dùng kết quả beta để điều chỉnh tiêu chí cho vòng phát hành tiếp theo.

## 3. “Tiêu chí đạt” khác với “đã chạy test”

Bốn khái niệm liên quan nhưng không thay thế nhau:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Yêu cầu** | Ứng dụng phải làm được gì? | “Ghi chú dùng được khi không có mạng.” |
| **Tiêu chí nghiệm thu (AC)** | Điều kiện quan sát nào chứng minh yêu cầu đạt? | “Tắt mạng, tạo note, đóng/mở app: note vẫn có trong Room và hiện trong danh sách.” |
| **Test case / thủ tục test** | Thực hiện các bước nào để kiểm tiêu chí? | Bật airplane mode, nhập “Bài 1”, bấm lưu, force-stop như một ca riêng, mở lại, kiểm UI/DB. |
| **Release gate** | Khi nào được phép đưa bản build cho tester? | “Tất cả AC-P0/P1 PASS, không có lỗi mất dữ liệu hoặc rò tài khoản chưa xử lý.” |

Một AC tốt đủ rõ để **developer, QA và chủ sản phẩm đi tới cùng một kết luận**. Test case có thể có nhiều biến thể để chứng minh một AC (mạng tốt/xấu, tài khoản A/B, process death, API khác nhau).

**Không nhầm:** số lượng test pass cao không tự chứng minh các yêu cầu quan trọng được phủ. Một bộ 500 test layout pass vẫn có thể bỏ lọt lỗi xóa nhầm ghi chú của người dùng.

## 4. Quy tắc viết AC có thể kiểm chứng

Mỗi tiêu chí nên có:

- **ID ổn định:** ví dụ `AC-NOTE-01`, không đổi chỉ vì chuyển thứ tự bảng.
- **Một điều kiện nghiệp vụ chính:** tránh gộp quá nhiều khẳng định không liên quan.
- **Given:** thiết bị, account, dữ liệu, trạng thái mạng, build.
- **When:** thao tác của user hoặc sự kiện hệ thống.
- **Then:** hành vi và dữ liệu cần quan sát, có thể assert.
- **Tầng kiểm thử:** unit, Room integration, Compose UI, end-to-end, device, release verification.
- **Mức ưu tiên/nguy cơ:** P0/P1/P2/P3 (quy ước của nhóm).
- **Bằng chứng:** test report, ID testcase, log đã redact, ảnh, DB assertion, metric.
- **Owner:** ai xác nhận kết quả và ai chịu trách nhiệm sửa lỗi.
- **Trạng thái:** NOT_RUN, PASS, FAIL, BLOCKED, có chính sách waiver rõ.

Dạng chuẩn:

```gherkin
Feature: Ghi chú hoạt động khi không có mạng

Scenario: Tạo ghi chú local không bị mất sau khi mở lại app
  Given người dùng A đã đăng nhập và mạng đang offline
  And cơ sở dữ liệu có 0 ghi chú tiêu đề "Đi chợ"
  When A tạo ghi chú "Đi chợ" và xác nhận lưu
  And ứng dụng bị đóng và mở lại khi vẫn offline
  Then danh sách của A hiển thị đúng một ghi chú "Đi chợ"
  And Room chứa đúng một bản ghi thuộc account A
  And có một yêu cầu đồng bộ pending tương ứng trong outbox
  And UI không hiển thị "Đã đồng bộ lên máy chủ"
```

**Given phải có dữ liệu xác định**; “thử trên điện thoại bình thường” không đủ để người khác tái hiện.

## 5. Ví dụ AC mơ hồ và bản viết lại

| Mơ hồ | Tại sao không đạt chất lượng | Bản viết lại có thể test |
|---|---|---|
| “App chạy mượt.” | Không có thiết bị/tải/ngưỡng. | “Trên thiết bị test M, p95 thời gian mở danh sách 100 ghi chú không vượt ngưỡng N đã phê duyệt.” |
| “Đồng bộ tốt.” | Không phân biệt mất mạng, ACK, retry, conflict. | “Hai lần retry cùng commandId chỉ tạo một thay đổi trên server; outbox chỉ ACK sau phản hồi xác thực.” |
| “Không lộ dữ liệu.” | Thiếu ranh giới chủ sở hữu. | “Sau A→B, mọi truy vấn ghi chú từ màn B không chứa note của A kể cả khi trùng noteId.” |
| “Test đủ thiết bị.” | Không nêu ma trận. | “Chạy smoke suite trên API thấp nhất, API gần target và tối thiểu hai kích thước màn như ma trận đã duyệt.” |
| “Không còn bug.” | Khó chứng minh và không thực tế. | “Không còn P0/P1 mở; mọi P2 được xử lý hoặc có waiver ký bởi người chịu trách nhiệm.” |
| “Mua được trên Play.” | Có thể lẫn bản production và beta. | “Build ký đúng, upload lên test track, tester được cấp quyền cài và mở app qua Play.” |

Đừng biến ngưỡng tùy chọn của nhóm thành “yêu cầu của Google Play”. **Chính sách Play, chỉ số Android vitals và threshold nội bộ là ba thứ cần phân biệt**.

## 6. Định danh release candidate trước khi nghiệm thu

Bộ test phải gắn với **một artifact cụ thể**. Ví dụ record của đợt beta:

```yaml
release:
  name: "So Tay Beta 0.9.0"    # Tên minh họa
  applicationId: "com.example.notebook"
  versionName: "0.9.0"
  versionCode: 90
  commitSha: "<sha-of-tested-commit>"
  artifactSha256: "<sha256-of-tested-aab>"
  track: "internal-testing"
  targetSdk: "<actual-target-sdk>"
  minSdk: "<actual-min-sdk>"
  testEnvironment: "staging-isolated"
  catalogVersion: "<accepted-criteria-revision>"
  approvalOwner: "release-owner"
```

Đây là **template**, không phải tệp cần tạo trong dự án được giao. Những chuỗi nằm trong dấu ngoặc nhọn phải được lấy từ build và môi trường thực lúc phát hành.

**Không được phép:** test APK debug vào thứ Hai rồi báo AAB release khác commit/feature flags là “đã được chứng minh PASS” mà không có kiểm tra tương đương.

### Thay đổi sau khi đã sign-off

Nếu có fix chạm tới Room migration, login, sync, permission hoặc minification sau khi QA đạt, hãy tạo release candidate mới và **chạy lại nhóm regression liên quan cùng smoke suite phát hành**. Không copy nguyên trạng thái PASS từ artifact cũ sang artifact mới.

## 7. Định nghĩa dữ liệu thử nghiệm để test tái lập

Sử dụng một bộ dữ liệu nhỏ nhưng có tình huống gây lỗi:

| Đối tượng | Giá trị minh họa | Mục đích |
|---|---|---|
| Account A | `account-A`, session generation 41 | Owner chính. |
| Account B | `account-B`, session generation 42 | Kiểm cô lập đa tài khoản. |
| Note A/N42 | “Kế hoạch A” | Kiểm sửa, conflict, offline. |
| Note B/N42 | “Báo cáo B” | Cố ý trùng `noteId` giữa hai account. |
| Note A/N43 | “Tài liệu tiếng Việt – Ước tính” | Unicode/diacritics/search. |
| Outbox R1 | A/N42, update title, sequence 1 | Retry/idempotency. |
| Outbox R2 | A/N42, update title tiếp, sequence 2 | Thứ tự và immutable payload. |
| Server revision | S7 cho N42 tại thời điểm chuẩn | Kiểm conflict và ACK. |

**Dữ liệu thử phải có thể reset**; không dùng account thật, token production hay ghi chú cá nhân trong screenshot/bug report.

Nếu backend có dữ liệu dùng chung, test case chạy song song phải dùng namespace/run ID riêng, không cleanup bừa dữ liệu của người khác.

## 8. Đánh giá nguy cơ để chọn thứ tự kiểm thử

Quy ước nội bộ tham khảo:

| Mức | Định nghĩa cho beta Sổ Tay | Chính sách gate minh họa |
|---|---|---|
| **P0 / Blocker** | Mất dữ liệu ghi chú không thể phục hồi, truy cập chéo account, lộ secret, không cài/khởi động được trên thiết bị mục tiêu. | **NO-GO** nếu còn lỗi chưa giải quyết. |
| **P1 / Critical** | Luồng tạo/sửa/lưu/sync cơ bản thất bại, migration làm app crash diện rộng, logout còn dữ liệu A trong B, retry gây trùng dữ liệu. | **NO-GO** nếu chưa PASS sau fix. |
| **P2 / Major** | Tính năng phụ lỗi có workaround, chậm vượt ngưỡng, accessibility hạn chế nhưng không làm mất an toàn/quyền. | Chỉ được xem xét waiver có owner, phạm vi ảnh hưởng và kế hoạch sửa. |
| **P3 / Minor** | Chính tả, khoảng cách UI không làm sai dữ liệu, lỗi thẩm mỹ nhỏ. | Có thể ghi backlog khi không vi phạm contract phát hành. |

Đây là **thang phân loại nhóm tự đặt**, không phải severity chuẩn bắt buộc của Google. Lỗi accessiblity ngăn người dùng thực hiện chức năng cốt lõi có thể **nâng thành P1** thay vì mặc định P2.

## 9. Release acceptance map: mỗi tiêu chí có bằng chứng

Bảng này là danh mục nền tảng cho bài:

| ID | Nhóm | Kỳ vọng chính | Mức | Kiểm bằng |
|---|---|---|---|---|
| AC-NOTE-01 | Tạo local | Tạo offline, mở lại còn đúng một note. | P0 | Room + UI. |
| AC-NOTE-02 | Sửa | Sửa nhanh rồi background/reopen không mất draft đã cam kết. | P0 | Integration + device. |
| AC-NOTE-03 | Xóa | Xóa sinh tombstone/command, không hồi sinh sau sync. | P1 | Room + E2E. |
| AC-NOTE-04 | Tìm kiếm | Tìm đúng tiếng Việt và dữ liệu thuộc account hiện tại. | P2 | DAO + Compose UI. |
| AC-UI-05 | State | Loading/empty/error không giả danh “đã đồng bộ”. | P1 | ViewModel reducer + UI. |
| AC-SESSION-06 | Multi-account | A/B độc lập kể cả N42 trùng ID. | P0 | Room + E2E. |
| AC-SESSION-07 | Logout | Dữ liệu A được ẩn khi logout/switch. | P0 | Instrumentation. |
| AC-SYNC-08 | Outbox | Edit local + frozen command cùng transaction. | P0 | Room integration. |
| AC-SYNC-09 | Retry | Gửi trùng commandId không tạo hai thay đổi. | P0 | Backend contract/E2E. |
| AC-SYNC-10 | ACK | Chỉ đánh dấu synced khi server ACK hợp lệ. | P1 | Worker + fake server. |
| AC-SYNC-11 | Conflict | Conflict xử lý theo policy, không silently overwrite. | P0 | E2E hai client. |
| AC-SYNC-12 | Reconnect | Pending còn khi offline, được thử lại khi có mạng. | P1 | WorkManager test. |
| AC-DATA-13 | Migration | DB phiên bản cũ lên mới không mất note. | P0 | Room migration test. |
| AC-DATA-14 | Process death | Ghi chú đã commit vẫn còn sau restart. | P0 | Device test. |
| AC-PRIV-15 | PII | Log/backup/share không rò token/title ngoài policy. | P0 | Security review. |
| AC-ACCESS-16 | A11y | Luồng chính dùng được với TalkBack/phóng chữ. | P1 | Device manual + UI. |
| AC-COMPAT-17 | Thiết bị | Không crash layout trên ma trận đã duyệt. | P1 | Multi-device smoke. |
| AC-PERF-18 | Hiệu năng | Các chỉ số đạt ngưỡng nội bộ theo thiết bị. | P2 hoặc P1 theo sản phẩm | Macrobenchmark/vitals. |
| AC-STABLE-19 | Ổn định | Không có crash/ANR tái hiện trong luồng cốt lõi. | P1 | Test report + monitoring. |
| AC-RELEASE-20 | Artifact | AAB/ký/version/Play test track hợp lệ. | P0 | Release checklist. |
| AC-OBS-21 | Theo dõi beta | Có kênh nhận lỗi và khả năng rollback/halt. | P1 | Operational drill. |
| AC-RECOVERY-22 | Bản ghi lỗi | DB/outbox không bị mất sau lỗi giữa commit và enqueue. | P0 | Fault injection. |

Đừng cố chứng minh hết 22 AC bằng một loại test. Mỗi hàng cần một **đường kiểm chứng phù hợp** và môi trường rõ ràng.

## 10. AC-NOTE-01: tạo ghi chú khi mất mạng

**Điều kiện đạt:**

```gherkin
Scenario: Tạo ghi chú offline rồi khởi động lại
  Given A đã đăng nhập và thiết bị không có mạng
  And Room chưa có ghi chú "Bản nháp offline"
  When A tạo và lưu "Bản nháp offline"
  Then UI hiển thị "Đã lưu trên máy" hoặc tương đương
  And Room có đúng một note mới thuộc A
  And outbox có một command tương ứng, state PENDING

  When người dùng đóng rồi mở lại app trong lúc vẫn offline
  Then ghi chú vẫn hiện đúng nội dung
  And không có command duplicate do chỉ mở lại màn hình
  And UI không được hiển thị "Đã đồng bộ"
```

**Bằng chứng tối thiểu:** assertion Room (owner, note ID, payload, sequence), ảnh màn sau restart, kết quả test ID và commit/build. **PASS không phụ thuộc backend đang online.**

Test không đạt nếu UI nói “Đã lưu” nhưng chưa commit Room, hoặc note chỉ nằm trong `rememberSaveable`/`SavedStateHandle` nên mất sau process death.

## 11. AC-NOTE-02: sửa, autosave và thao tác rời màn

Một app có thể dùng nút Lưu hoặc autosave có debounce. Tiêu chí phải mô tả **hợp đồng thực của sản phẩm**, không để QA tự đoán.

Ví dụ nếu UI có nút Lưu:

```gherkin
Scenario: Lưu phiên bản mới sau khi sửa nhanh
  Given A đang sửa ghi chú N42 có title "Kế hoạch A"
  And thiết bị đang offline
  When A đổi title thành "Kế hoạch A2"
  And A nhấn Lưu
  Then Room lưu localRevision lớn hơn revision trước
  And outbox có command với payload title "Kế hoạch A2" đã chốt
  And UI chỉ hiện "Đã lưu trên máy" sau commit thành công

  When Android kết thúc tiến trình sau commit
  And người dùng mở ứng dụng lại
  Then N42 vẫn có title "Kế hoạch A2"
```

Nếu sản phẩm là **autosave**, cần bổ sung ngưỡng được nhóm quyết định: ví dụ “sau khi ngừng gõ 500 ms hoặc rời màn hợp lệ, bản sửa được commit”. `500 ms` chỉ là **giá trị ví dụ do nhóm phải chốt**, không phải quy tắc Android.

Cần test nhanh: bấm Home ngay sau thay đổi, quay màn hình, mở app khác, nhấn Back trong lúc save, I/O error và storage full. Không được im lặng mất nội dung đã báo lưu.

## 12. AC-NOTE-03: xóa và đồng bộ không làm “hồi sinh” ghi chú

Với hệ thống offline-first, xóa thường cần tombstone/command để server biết về thao tác:

```gherkin
Scenario: Xóa ghi chú offline và sync sau
  Given A có ghi chú N42 local và server revision S7
  When A xóa N42 trong lúc offline
  Then danh sách chính của A không còn hiển thị N42
  And Room lưu trạng thái xóa/tombstone phù hợp
  And outbox có command DELETE đúng A/N42

  When mạng trở lại và server xác nhận DELETE
  Then command được ACK đúng sequence
  And lần đồng bộ kế tiếp không phục hồi N42 từ dữ liệu server cũ
```

Nếu UI có `Undo`:

- Trong cửa sổ Undo đã được định nghĩa, thao tác hoàn tác phải tạo trạng thái/command nhất quán.
- Sau khi DELETE đã ACK, Undo có thể là lệnh tạo/sửa mới theo contract, không âm thầm sửa lịch sử server.
- Không xóa vĩnh viễn ngay khi đang offline nếu hệ thống còn cần tombstone để tránh zombie notes.

**Bằng chứng:** test Room transaction + E2E backend sync + so sánh số note trước/sau.

## 13. AC-NOTE-04: tìm và lọc bằng tiếng Việt

Một tiêu chí tìm kiếm phải có tập dữ liệu rõ:

```text
A/N43: "Ước tính chi phí" (có dấu)
A/N44: "Hoc Kotlin"        (không dấu)
A/N45: "Kotlin coroutine"
B/N43: "Ước tính mật khẩu B"
```

Tiêu chí:

- Nếu sản phẩm hỗ trợ **không phân biệt hoa/thường**, tìm “kotlin” phải trả A/N44, A/N45 đúng thứ tự được định nghĩa.
- Nếu sản phẩm hỗ trợ **bỏ dấu tiếng Việt**, phải ghi rõ kỳ vọng: tìm “uoc” có trả “Ước” không. Không giả định SQLite mặc định làm đủ normalization Unicode.
- Không bao giờ tìm ra B/N43 khi session A active.
- Danh sách trống có UI `Empty` rõ; không đổi sang dữ liệu cached của tài khoản cũ.
- Với số lượng dữ liệu theo ngưỡng đã chốt, việc tìm kiếm phải không treo main thread.

**Trường hợp không hỗ trợ tìm không dấu:** ghi rõ đây là limitation trong beta và test theo hợp đồng đã công bố, thay vì bắt QA PASS một tính năng chưa cam kết.

## 14. AC-UI-05: ViewModel/Compose thể hiện đúng luồng dữ liệu

Một màn danh sách nên có trạng thái typed, thay vì boolean `isLoading`/`hasError`/`isEmpty` có thể tạo tổ hợp mâu thuẫn.

```kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState
    data object Empty : NotesUiState
    data class Ready(
        val notes: List<NoteSummary>,
        val sync: SyncSummary
    ) : NotesUiState
    data class Error(
        val message: String,
        val localDataStillAvailable: Boolean
    ) : NotesUiState
}

data class NoteSummary(
    val noteId: String,
    val title: String
)

data class SyncSummary(
    val pendingCommands: Int,
    val isSyncing: Boolean
)
```

Tiêu chí quan sát được:

1. Khi khởi tạo chưa có snapshot: Loading hoặc placeholder đúng policy, không nháy dữ liệu A cũ.
2. Khi query Room trả danh sách rỗng của account hiện hành: Empty.
3. Khi có local notes nhưng mất mạng: vẫn hiển thị notes và pending count; không biến thành lỗi “mất dữ liệu”.
4. Khi backend lỗi mà Room vẫn đọc được: không che tất cả ghi chú bằng màn trắng.
5. Khi chuyển A→B: state trung tính/Loading rồi render đúng B, không re-use list A dù ViewModel chưa bị hủy.
6. Khi Compose recomposition/rotation: không tạo duplicate note hoặc enqueue sync chỉ vì render lại UI.

Ví dụ trên là **domain model minh họa**, không phải API SDK có sẵn.

## 15. AC-SESSION-06: dữ liệu A/B không lẫn nhau

```gherkin
Scenario: Hai tài khoản có cùng noteId
  Given A/N42 có title "Kế hoạch A"
  And B/N42 có title "Báo cáo B"
  And user đang Active(A, generation 41)
  When app hiển thị danh sách ghi chú
  Then chỉ thấy N42 có title "Kế hoạch A"

  When user chuyển sang Active(B, generation 42)
  Then không còn thấy nội dung của A
  And chỉ thấy N42 có title "Báo cáo B"
  And mọi thao tác sửa N42 tiếp theo ghi vào account B
```

**Điều kiện kỹ thuật cần kiểm:**

- Room DAO dùng khóa ghép/account predicate: `WHERE accountId = :accountId AND noteId = :noteId`.
- Outbox command mang owner account và session/generation hợp lệ.
- Sync Worker không dùng token A để gửi command B hoặc ngược lại.
- Caches, saved state, search index và backup không tạo đường truy cập chéo.
- Server kiểm user/tenant ownership bất chấp client tự gửi `accountId`.

**Đây là P0:** bất kỳ dữ liệu A xuất hiện trong màn/HTTP request của B đều phải chặn beta, kể cả “chỉ xảy ra một lần”.

## 16. AC-SESSION-07: logout/switch không giữ dữ liệu nhạy cảm

Bên cạnh việc đổi query, app cần chính sách hiển thị và thao tác đang chạy:

```gherkin
Scenario: Logout trong lúc màn đang tải ghi chú
  Given A đang Active(A, generation 41)
  And một query/HTTP response của A đang chờ
  When user logout A và chuyển sang B
  Then màn hiển thị state trung tính trong giai đoạn Switching
  And các phản hồi muộn của A không được ghi vào state/Room của B
  And app không tiếp tục gửi token A cho request mới dưới account B
  And khi B active chỉ dữ liệu B được render
```

Test thêm:

- A→B→A trong khoảng thời gian ngắn: kết quả A/gen41 không được ghi đè A/gen43.
- Đổi tài khoản khi WorkManager còn work A: worker phải đọc owner cố định và policy session thích hợp, không dùng `currentAccountId` mutable.
- Notification/widget/deep link nếu nằm trong phạm vi release phải được xác minh khả năng hiển thị private data sau logout; nếu chưa phát hành các tính năng đó, ghi **not applicable** với lý do rõ.
- Dữ liệu đã hiển thị ở các surface ngoài Activity có thể cần chính sách che riêng; logout không tự thu hồi pixel đã gửi tới host khác.

**Không chỉ assert UI:** kiểm request logs đã redact, account scoping trong Room và giao dịch backend.

## 17. AC-SYNC-08: lưu note và outbox trong một transaction

Sổ Tay offline-first không nên cho hai kết quả khác nhau:

- Local note đã đổi nhưng không có command chờ sync.
- Outbox có command nhưng local note chưa được commit hoặc bị rollback.

Mẫu thiết kế:

```kotlin
import androidx.room.withTransaction

suspend fun updateNoteOffline(
    db: NotebookDatabase,
    scope: AccountScope,
    edit: NoteEdit
) {
    db.withTransaction {
        val current = db.notesDao().findByOwnerAndId(
            scope.accountId,
            edit.noteId
        ) ?: error("Note not found")

        // Chụp payload từ dữ liệu hợp lệ và sequence tăng dần.
        val frozenCommand = buildFrozenCommand(
            owner = scope,
            current = current,
            edit = edit
        )

        db.notesDao().applyLocalEdit(
            scope.accountId,
            edit
        )
        db.outboxDao().insert(frozenCommand)
    }
}
```

`NotebookDatabase`, `AccountScope`, `NoteEdit`, các DAO và `buildFrozenCommand` là lớp của ứng dụng cần triển khai. Đoạn này cho thấy **ranh giới transaction**, không là file Kotlin tự chạy khi chưa có dependency.

**AC đạt nếu:** inject lỗi tại insert outbox sẽ rollback cả sửa note; inject lỗi khi sửa note sẽ không để lại orphan command. SQL/Room test phải kiểm cả hai trạng thái.

## 18. AC-SYNC-09: retry idempotent và command payload bất biến

Đặt một command ổn định:

```text
commandId = R1
accountId = A
noteId = N42
baseServerRevision = S7
payload = { title: "Kế hoạch A2" }
sequence = 1
state = PENDING
```

**Điều kiện đạt:**

```gherkin
Scenario: Server commit nhưng phản hồi bị mất
  Given backend chưa từng nhận command R1
  And Room có R1 với payload bất biến "Kế hoạch A2"
  When Worker gửi R1 và backend commit thành công
  And HTTP response bị giả lập timeout trước khi client nhận
  And Worker retry cùng R1
  Then backend chỉ áp dụng R1 đúng một lần
  And không tạo hai bản ghi hoặc tăng serverRevision hai lần
  And Room chỉ ACK R1 khi nhận bằng chứng server phù hợp
```

Không tạo `commandId` mới hoặc đọc title hiện hành “A3” thay vào payload R1 trong lần retry. Nếu user sửa tiếp, đó là **R2** với sequence và frozen payload mới, không sửa R1.

**Vì sao phải test cả server?** Một unit test WorkManager có thể xác nhận “retry được gọi”, nhưng **exactly-once effect** cần contract idempotency ở backend; HTTP transport có thể at-least-once.

## 19. AC-SYNC-10: trạng thái “Đã đồng bộ” chỉ khi ACK hợp lệ

Ba trạng thái cần tách:

```text
LOCAL_COMMITTED   : Room đã lưu ghi chú và outbox.
UPLOAD_IN_FLIGHT  : Worker đã gửi HTTP nhưng chưa biết kết quả.
SERVER_ACKED      : Backend xác nhận command ID/sequence đã xử lý.
```

Tiêu chí:

- `WorkInfo.State.SUCCEEDED` **không tự** là bằng chứng mỗi note đã được ACK nếu Worker logic còn lỗi hoặc đã bỏ qua command.
- Timeout/HTTP 503/connection reset không được chuyển note sang “Đã đồng bộ”.
- Nếu server trả ACK R1 nhưng outbox hiện đã có R2 pending, UI vẫn hiển thị có thay đổi đang chờ.
- ACK từ phiên A/gen41 không được cập nhật trạng thái của B.
- Một response cũ không đánh dấu ACK cho một sequence mới hơn.
- Pending counter được định nghĩa: đếm command hay distinct note, không dùng lẫn.

**Bằng chứng:** test Worker với fake HTTP ACK/timeout, truy vấn Room outbox sau mỗi nhánh và ảnh UI state tương ứng.

## 20. AC-SYNC-11: xử lý conflict, không silently overwrite

Một tình huống:

```text
Server: A/N42 revision S7, title "Kế hoạch A"
Điện thoại 1 offline: A sửa title "Kế hoạch A2", base S7
Điện thoại 2 online : A sửa title "Kế hoạch A3", server thành S8
Điện thoại 1 online : gửi R1 base S7 tới server S8
```

Hai thiết bị có chỉnh sửa khác nhau, không thể coi “mạng có lại” là đủ để ghi đè.

Tiêu chí nghiệm thu phải chọn **chính sách conflict đã được sản phẩm phê duyệt**, ví dụ:

- Server trả `409/CONFLICT` hoặc domain status phù hợp khi base revision cũ.
- Client giữ local edit A2 và metadata xung đột, không âm thầm xóa A2.
- User được thông báo/đưa ra lựa chọn merge hoặc lưu bản sao nếu sản phẩm có UI xử lý.
- Nếu áp quy tắc last-write-wins đã được duyệt, ghi rõ timebase, ưu/nhược, điều kiện chấp nhận mất thay đổi; test chính xác.
- Khi resolve, command mới có base revision và payload hợp lệ; R1 không bị rewrite ngầm thành dữ liệu mới.

**P0 trong ví dụ** vì mất ghi chú/ghi đè im lặng là mất dữ liệu. Không được “pass” bằng cách cho một thiết bị thắng ngẫu nhiên.

## 21. AC-SYNC-12: mất mạng, retry và WorkManager

```gherkin
Scenario: Outbox chờ mạng rồi đồng bộ
  Given A có command R1 state PENDING trong Room
  And thiết bị offline
  When Worker được enqueue với NetworkType.CONNECTED
  Then dữ liệu local A/N42 vẫn đọc được
  And UI báo chưa đồng bộ
  And không xóa R1 do mạng chưa sẵn sàng

  When mạng trở lại và WorkManager có cơ hội chạy
  And backend trả ACK hợp lệ cho R1
  Then Room ghi ACK và UI không còn pending cho R1
```

**Điểm không nên hứa:** `NetworkType.CONNECTED` chỉ là điều kiện scheduler, không có nghĩa backend reachable hoặc Worker chạy **ngay** khi bật Wi-Fi. Vì vậy acceptance nên dùng **eventually trong cửa sổ test được kiểm soát** hoặc test driver/bơm network event có giám sát, không viết “chắc chắn trong 1 giây” trừ khi sản phẩm có giải pháp thích hợp và đo được.

Test thêm:

- Đổi nhanh online/offline.
- Server 429/503, retry-after/backoff theo client policy.
- Đồng bộ một command đã được server xử lý trước timeout.
- Work cũ đang chạy và edit mới đến đúng lúc work gần hoàn tất: unique work `KEEP` có thể bỏ lỡ request mới; phải có reconciliation/outbox sweep.
- Force-stop ứng dụng là ca riêng, không giả định WorkManager tự chạy khi app vẫn ở stopped state.

## 22. AC-DATA-13: migration Room trên bản đã có dữ liệu

Bản beta có thể đã cài một schema cũ. **Không chỉ test install sạch**.

Ví dụ release hiện tại đổi:

```text
Schema v1:
  notes(id, title, body)

Schema v2:
  notes(accountId, noteId, title, body, localRevision, pendingSync)
  sync_outbox(accountId, commandId, sequence, frozenPayload, status)
```

Để nghiệm thu:

1. Tạo database v1 từ **schema exported của version cũ thực tế**, có unicode, note dài, note rỗng, dữ liệu A/B theo lịch sử app.
2. Mở bằng version mới có migrations được khai báo.
3. Không crash/lỗi `RoomOpenHelper`, không fallback destructive migration đối với dữ liệu người dùng.
4. Đếm note trước/sau phù hợp chính sách; title/body/owner được giữ chính xác.
5. Notes cũ nhận account/owner theo migration policy rõ ràng, không tự gán sang B.
6. Outbox/state phiên mới không tự tạo duplicate upload cho note đã sync.
7. Mở màn Compose và sửa một note sau migration thành công.
8. Lặp lại với upgrade chain v1→v2→v3 nếu release phải hỗ trợ.

**Rollback không đồng nghĩa downgrade database**: khi release bị hủy, app cũ có thể không đọc schema mới. Phải có chiến lược hậu cần/khả năng phát hành bản sửa tương thích, **không khuyên người dùng cài ngược APK cũ** như bước phục hồi dữ liệu mặc định.

## 23. AC-DATA-14: process death và dữ liệu đã commit

Test hai thời điểm độc lập:

| Tình huống | Kỳ vọng |
|---|---|
| Android kill app **sau** Room commit và outbox commit. | Note và command được đọc lại, không mất. |
| Android kill app **trước** Room transaction commit. | Transaction rollback, không có trạng thái nửa vời; UI không được đã hứa “đã lưu”. |
| App được đưa ra Home, Activity bị hủy/tạo lại. | Note bền vững; UI state được tái tạo từ repository. |
| User **Force stop** trong Settings. | Dữ liệu đã commit vẫn còn, nhưng không kỳ vọng background workers/broadcasts chạy ngay khi app stopped. |
| App đang sync, process chết sau HTTP commit nhưng trước ACK Room. | Retry cùng commandId, backend idempotent, không upload kép. |

Đừng gọi cùng một phép thử “app restart” cho cả process death và force-stop. Chúng có ý nghĩa khác nhau.

Khi kiểm trên máy test, có thể dùng ADB để yêu cầu kill process đang background và **xác nhận PID đổi**. `adb shell am force-stop` dùng cho ca riêng, không thay thế mặc định test process death.

## 24. AC-RECOVERY-22: crash giữa Room commit và enqueue WorkManager

Một khoảng đua đặc trưng:

```mermaid
sequenceDiagram
    participant UI as Compose/ViewModel
    participant DB as Room
    participant OS as Android
    participant WM as WorkManager
    participant API as Backend
    UI->>DB: Transaction note + outbox R1
    DB-->>UI: Commit thành công
    OS--xUI: Kill process trước enqueue
    Note over DB: R1 vẫn PENDING bền vững
    UI->>WM: (Không chạy được trong phiên này)
    Note over WM: Sau lần khởi động hợp lệ
    WM->>DB: Reconcile pending commands
    WM->>API: Gửi R1 idempotently
    API-->>WM: ACK
    WM->>DB: Commit ACK R1
```

**Tiêu chí đạt:** nếu process chết sau commit nhưng trước enqueue, một điểm đối soát đáng tin (app startup, work bootstrap, periodic/best-effort maintenance khi được phép hoặc một trigger khác theo kiến trúc) cuối cùng phải phát hiện pending R1 và lập lịch sync, không mất lệnh. Test dùng fault injection đúng ranh giới để tái tạo.

Không cố “sửa” bằng cách đặt HTTP call trong Room transaction. Công việc nền và DB là hai hệ thống, phải xử lý bằng **durable outbox + reconciliation**.

## 25. AC-PRIV-15: bảo vệ thông tin người dùng

Tiêu chí bảo mật **không thể** chỉ viết “không có lỗ hổng”; hãy nêu mặt tấn công và dữ liệu cụ thể:

```gherkin
Scenario: Đăng xuất không để lộ nội dung A
  Given A đã tạo ghi chú "Mật khẩu nội bộ của A"
  And người dùng đang Active(A, generation 41)
  When A đăng xuất
  And B đăng nhập hợp lệ
  Then màn của B không có title/body của A
  And search history, cache và Recent UI không truy cập note A
  And mọi API request tạo sau switch dùng đúng quyền B
  And logs/analytics của lượt test không chứa token hoặc body A
```

Checklist theo ranh giới:

| Bề mặt | Bằng chứng cần xem | Điều không được xảy ra |
|---|---|---|
| Room | Query/account predicate, DB test A/B. | B query được row A do trùng ID. |
| HTTP | Request test với token A/B; backend authorizes owner. | Client đổi accountId JSON rồi đọc được A. |
| Logs/crash reports | Log đã redact trong môi trường QA. | Ghi token, note body hoặc email thật. |
| Backup | Cấu hình backup/restore và dữ liệu có thể backup. | Khôi phục token đã logout để bypass login. |
| Share Intent/FileProvider | Test các URI nếu beta hỗ trợ chia sẻ. | Grant cả thư mục nội bộ thay vì item đã chọn. |
| Manifest/exported | Review merged manifest của release variant. | Export component private không có quyền phù hợp. |
| Local UI cache | Account-switch screenshot/test. | Frame/route mới dùng dữ liệu A như B. |

**Bất biến quan trọng:** một test không thấy token trong **một đoạn log** chưa chứng minh tất cả logging an toàn. Cần review các nhánh lỗi, redaction policy và scanner/quy tắc code review. Nếu demo chưa có chia sẻ file, ghi `N/A – ngoài phạm vi beta` thay vì bỏ hàng không dấu vết.

## 26. AC-ACCESS-16: khả năng tiếp cận là điều kiện nghiệm thu

Một màn có thể đúng dữ liệu nhưng không sử dụng được bằng TalkBack hoặc khi font được phóng lớn.

Với các luồng **tạo → sửa → lưu → tìm → xóa**, xác minh:

1. Các trường nhập có nhãn được công cụ hỗ trợ truy cập hiểu, không chỉ icon trống nghĩa.
2. Các nút Lưu, Xóa, Quay lại có `contentDescription`/semantics phù hợp; không lặp nội dung gây nhiễu.
3. Thứ tự focus và điều hướng bàn phím/hardware keyboard hợp lý.
4. Các thao tác nguy hiểm như Xóa ghi chú có xác nhận rõ khi phù hợp, nút dễ nhận diện.
5. Khi Dynamic Type/font scale tăng, nội dung chính không bị cắt làm mất khả năng thực hiện tác vụ.
6. Trạng thái “Chờ đồng bộ” và lỗi lưu được diễn đạt bằng **text/semantics**, không chỉ màu đỏ/xanh.
7. Mức tương phản và kích thước vùng tương tác theo quy định thiết kế/accessibility của dự án; không tự lấy một ngưỡng bất kỳ làm toàn bộ quy chuẩn.
8. Khi người dùng thay đổi orientation/screen reader, dữ liệu chưa lưu không tự biến mất.

Một test case:

```gherkin
Scenario: Lưu ghi chú với TalkBack và phóng chữ
  Given TalkBack đang bật và font scale ở mức lớn theo ma trận QA
  And A đang ở màn tạo ghi chú
  When user dùng TalkBack để tìm ô tiêu đề, nhập "Học Android"
  And user điều hướng tới nút Lưu và kích hoạt
  Then ghi chú được commit và phản hồi lưu dễ hiểu bằng lời
  And không có control bắt buộc bị che không thể tiếp cận
```

**Không chỉ dựa vào Compose testTag:** `testTag` phục vụ automation, không tự làm UI có nhãn đọc màn hình tốt. Cần kiểm manual với TalkBack/Accessibility Scanner và semantics tree.

Nguồn: [Android accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing).

## 27. AC-COMPAT-17: ma trận thiết bị, phiên bản và cấu hình

Một ma trận **ví dụ để nhóm điều chỉnh theo minSdk/targetSdk thực tế**:

| Nhóm | Thiết bị/hệ điều hành | Mục tiêu |
|---|---|---|
| C1 — API thấp | Một emulator/device đúng `minSdk` hoặc bản thấp nhất được hỗ trợ. | Migration, permissions, Room/WorkManager, layout cơ bản. |
| C2 — API gần hiện tại | Thiết bị Android phiên bản đang phổ biến trong tệp beta của sản phẩm. | Luồng user cốt lõi, keyboard, navigation, notifications nếu có. |
| C3 — API cao | Emulator/device trên API mới nhất dự án có thể kiểm thử. | Thay đổi target/API behavior, background limits. |
| C4 — Nhỏ | Màn nhỏ và font scale lớn. | Keyboard che input, nút Lưu/Xóa vẫn bấm được. |
| C5 — Lớn | Tablet/foldable hoặc cấu hình màn rộng phù hợp. | Adaptive layout, không mất state khi resize. |
| C6 — Resource-constrained | Thiết bị RAM/CPU trung bình thấp có trong mục tiêu beta. | Startup, Room search, OOM/ANR. |
| C7 — Offline/poor network | Thiết bị hoặc emulator có latency/drop/airplane mode. | Outbox/ACK/retry và UX offline. |

**Không cố định “Android phải hỗ trợ API 26, 29, 33, 35…” chỉ vì ví dụ bài học.** Lấy minSdk và thiết bị mục tiêu từ bản build thực; chọn lớp thiết bị được team phê duyệt. Ma trận phải có cả **cold install và upgrade install**.

Các tình huống giao diện bắt buộc: xoay màn, mở keyboard, đổi chủ đề sáng/tối, font scale lớn, split-screen nếu hỗ trợ, bấm Back liên tục, màn hình lớn và trạng thái lưu khi process recreate.

## 28. AC-PERF-18: hiệu năng phải có baseline và thiết bị đo

“Không lag” không đủ. Viết performance AC theo **đối tượng đo, tải, công cụ, phương pháp và ngưỡng**.

Ví dụ **ngưỡng nội bộ đề xuất để thảo luận**, tuyệt đối **không phải cam kết/giới hạn chính thức của Android hoặc Google Play**:

| Phép đo | Điều kiện đề xuất | Ngưỡng ví dụ cần phê duyệt |
|---|---|---|
| Cold start | Thiết bị M đã xác định, release-like build, app không có process. | p95 ≤ **3,0 s** qua ≥ 20 lượt đo hợp lệ. |
| Mở danh sách | Room có 1.000 ghi chú thuộc A, warm state. | p95 ≤ **700 ms** từ thao tác tới danh sách usable. |
| Tìm kiếm | 1.000 notes, query phổ biến, warm DB. | p95 ≤ **500 ms** tới kết quả ổn định. |
| Lưu note | 10 KB nội dung, Room trên thiết bị M. | p95 commit ≤ **300 ms** trong điều kiện chuẩn. |
| ANR | Toàn smoke + stress có giám sát. | Không phát hiện **ANR tái hiện** ở luồng P0/P1. |
| Memory | Lặp mở/sửa 100 lần trên thiết bị M. | Không tăng memory vô hạn; không OOM. |

Con số ở bảng trên là **đầu vào minh họa** để học cách ghi acceptance. Team cần đo baseline, xác định mức biến thiên thiết bị và chốt threshold phù hợp trước khi test; không sửa threshold sau khi thấy kết quả xấu chỉ để đạt PASS.

### Phương pháp đo

- Dùng **Macrobenchmark** cho startup và end-to-end UI performance trên bản build gần release, thiết bị ổn định.
- Dùng **JankStats**/Perfetto hoặc công cụ profiler phù hợp để tìm frame jank, main-thread blocking và phân bổ CPU.
- Thử nhiều lượt, bỏ giai đoạn warm-up theo quy trình, tính p50/p95 và ghi số sample.
- Dùng cùng thiết bị, version, seed data và điều kiện mạng khi so trước/sau.
- Báo riêng trạng thái **chưa đủ số lượt đo** thay vì PASS vì có một lần nhanh.

Nguồn: [Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview), [Android vitals](https://developer.android.com/topic/performance/vitals).

## 29. AC-STABLE-19: crash, ANR, leak và khả năng hồi phục

Một tiêu chí “không crash” nên có tập hành vi:

```text
Sổ Tay Beta smoke:
  Login A
  Create 3 notes
  Edit N42 20 lần
  Search 2 keyword tiếng Việt
  Offline / reconnect 3 lần
  Logout / login B
  Force-stop (ca riêng) / relaunch
  Upgrade DB từ schema cũ
  Swipe Back / rotate / resize
  Repeat trên device matrix
```

**Điều kiện đạt:**

- Không có crash/ANR tái hiện trong đường P0/P1 theo ma trận đã duyệt.
- Không có leak listener/collector làm UI gửi lặp command khi màn tạo lại.
- Các thao tác Room/WorkManager lỗi phải có retry/UX phù hợp, không âm thầm xóa outbox.
- App không bị treo vĩnh viễn ở Loading khi offline hoặc server trả lỗi.
- Log lỗi không chứa body của ghi chú hoặc access token.
- Nếu đo qua beta telemetry, phân biệt **crash-free sessions** và **crash-free users**; không đánh đồng với “không có crash ở môi trường phòng lab”.

Ví dụ ngưỡng **sau khi đã có đủ mẫu beta**, như mục tiêu “crash-free users ≥ 99,5%” chỉ nên được dùng khi nhóm thống nhất **cách tính, số user tối thiểu, thời gian quan sát và baseline**. Một đợt beta 5 tester với không crash **không** chứng minh tỉ lệ 99,5% cho production.

## 30. AC-RELEASE-20: build và Google Play test track

Trước khi gửi bản thử nghiệm, cần kiểm cả **artifact**, không chỉ source code.

Một checklist release candidate:

1. `applicationId`, versionName/versionCode đúng đợt thử; số versionCode không trùng với bản đã upload theo chính sách Play.
2. Build **release-like** được ký bằng cấu hình phù hợp; khoá ký và service-account secrets không nằm trong repository/APK.
3. AAB/APK build thành công và được kiểm trên thiết bị mục tiêu sau R8/minification.
4. Kiểm **merged manifest**, exported components, permission, package visibility và feature declarations.
5. Chạy smoke khi cài mới, update từ phiên bản đang có và fresh install khi mạng yếu.
6. Xác nhận migration Room được chạy đúng trên **upgrade path** thực, không chỉ in-memory DB.
7. Cài bản thử qua **Google Play testing track** phù hợp (internal/closed theo mục tiêu), tester được mời/có quyền và thực sự cài mở được.
8. Trang danh sách ứng dụng, chính sách quyền riêng tư/Data safety/SDK declarations và form phát hành được review theo yêu cầu Play **tại thời điểm upload**.
9. Không vô tình đưa debug endpoint, log verbose hoặc backend production vào bản thử nếu đang dùng staging.
10. Lưu artifact hash, commit SHA, kết quả kiểm thử và người duyệt.

**Không có một lệnh Gradle duy nhất chứng minh đã phát hành thử thành công**; Play Console còn có quy trình review/phê duyệt/phân phối riêng. Điều kiện về target SDK và các khai báo Play có thể thay đổi, nên nhóm phải tra cứu chính sách hiện hành thay vì copy một số API target cố định từ bài học.

Nguồn: [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348), [Android app bundle](https://developer.android.com/guide/app-bundle).

## 31. AC-OBS-21: đo lường và phản hồi trong beta

Một bản beta chưa hoàn tất nếu không có cách biết tester gặp vấn đề.

**Tiêu chí vận hành cần kiểm được:**

- Có kênh báo lỗi, version/commit/test account rõ và mẫu mô tả tái hiện.
- Có monitoring crash/ANR phù hợp quyền riêng tư và thông tin người thử.
- Có dashboard tối thiểu theo phiên bản: installs, active testers, crash/ANR, thất bại sync, pending outbox lâu bất thường, sign-in failures.
- Có cảnh báo cho dữ liệu không đồng bộ kéo dài, nhưng không upload raw note content vào telemetry.
- Có người trực nhận sự cố P0 trong cửa sổ beta đã công bố.
- Có phương án tạm dừng rollout/loại build khỏi luồng phân phối hoặc phát hành bản sửa, tùy khả năng thực tế của test track.
- Có quy trình giữ bằng chứng, thông báo tester và bảo toàn dữ liệu khi gặp sự cố.

**Lưu ý:** tạm dừng rollout không tự thu hồi một bản đã cài trên điện thoại tester. Với lỗi dữ liệu nghiêm trọng cần phương án **server-side mitigation, feature flag hoặc hotfix** phù hợp, không hứa “bấm halt là sửa máy người dùng”.

## 32. Một ma trận test cho 22 AC

Thay vì một danh sách phẳng, chia thành các tầng để giảm chi phí và tăng độ tin cậy.

| Tầng | Chủ yếu kiểm | Ví dụ AC | Đầu ra |
|---|---|---|---|
| **Unit/JVM** | Quy tắc thuần Kotlin, reducer, phân loại error, token/sequence policy. | UI-05, SYNC-10 một phần. | JUnit test report. |
| **Room integration** | Query ownership, transaction, outbox, migration. | NOTE-01, SESSION-06, SYNC-08, DATA-13. | Instrumentation/JVM with SQLite, DB assertions. |
| **WorkManager integration** | Constraints, retry, worker lifecycle, pending sweep. | SYNC-12, RECOVERY-22. | Worker + fake API + test driver report. |
| **Compose UI** | Empty/Loading/Error, save, search, permission UX, semantics. | NOTE-04, UI-05, ACCESS-16 một phần. | Screenshot/semantics assertions. |
| **Backend contract/E2E** | Idempotency, account ownership, ACK, conflict. | SYNC-09, SYNC-11, SESSION-07. | Request/response trace đã redact + server DB. |
| **Device/manual** | Process kill, force-stop, TalkBack, keyboard, orientation, offline. | DATA-14, ACCESS-16, COMPAT-17. | Device matrix + tester signoff. |
| **Release/Play** | AAB, signing, manifest, tester install, telemetry. | RELEASE-20, OBS-21. | Release bundle + test track evidence. |

**Tầng thấp không thay tầng cao:** test ViewModel pass không chứng minh Play tester cài được AAB; chạy E2E 1 lần cũng không thay unit test hàng loạt tổ hợp retry/sequence.

## 33. Mẫu traceability: từ yêu cầu đến bằng chứng

Một record nên có cả **rủi ro và bản build**:

```yaml
acceptanceCase:
  id: "AC-SYNC-09"
  requirement: "Retry không gây thay đổi server hai lần"
  priority: "P0"
  scenario: "Timeout sau server commit, Worker retry cùng R1"
  environment: "Staging API + Room test database"
  build: "<artifactSha256>"
  executor: "<qa-owner>"
  implementationOwner: "<feature-owner>"
  testIds:
    - "SYNC-INTEG-003"
    - "API-IDEMPOTENCY-012"
  result: "NOT_RUN"
  evidence:
    ciJob: "<ci-job-url-or-id>"
    serverTraceId: "<redacted-trace-id>"
  waiver: null
  validatedAt: null
```

Đây là **ví dụ dữ liệu quản trị**, không yêu cầu tạo thêm YAML ngoài hai tệp được giao. Với một bug mới, trace từ `AC-SYNC-09` tới test, source change, build và evidence phải rõ; “tester bảo đã thử” không đủ.

**Chứng cứ tốt:** timestamp, build SHA, test suite version, thiết bị/API, dữ liệu test, trạng thái expected/actual và link output. Screenshot không thể chứng minh database atomicity; cần assertion DB/backend.

## 34. Mô hình Given–When–Then có thể chia thành nhiều test

Một yêu cầu “offline không mất dữ liệu” thường cần nhiều ca:

```gherkin
Feature: Offline note durability

Scenario: Commit trong airplane mode
  Given app đã đăng nhập A và không có mạng
  When user lưu note N51
  Then note N51 và outbox R51 tồn tại cùng transaction

Scenario: Không mất sau process death
  Given note N51 và R51 đã commit
  When process bị hệ thống kết thúc
  And app khởi động lại
  Then note N51 vẫn đọc được và R51 vẫn PENDING

Scenario: Retry server idempotent
  Given backend đã commit R51 nhưng client timeout
  When client gửi lại cùng R51
  Then server chỉ thực thi hiệu lực của R51 một lần

Scenario: Chuyển account giữa lúc retry
  Given R51 thuộc A và đang retry
  When user chuyển sang B
  Then worker không gửi R51 với token B
```

Một AC umbrella có thể được chứng minh bởi nhiều case; quan trọng là **coverage mapping**, không phải số lượng dòng Given–When–Then.

## 35. Unit test release gate: lỗi P0/P1 không thể bị “pass nhờ điểm trung bình”

Một cách diễn đạt gate trong Kotlin thuần để đưa vào CI:

```kotlin
enum class AcceptanceResult {
    PASS, FAIL, NOT_RUN, BLOCKED
}

enum class Priority {
    P0, P1, P2, P3
}

data class AcceptanceRecord(
    val id: String,
    val priority: Priority,
    val result: AcceptanceResult
)

fun basicBetaGate(
    records: List<AcceptanceRecord>,
    requiredIds: Set<String>
): Boolean {
    val byId = records.associateBy { it.id }

    // Duplicates là lỗi dữ liệu báo cáo.
    if (byId.size != records.size) return false

    // Một AC bắt buộc thiếu hoặc chưa PASS => không GO.
    if (requiredIds.any {
            byId[it]?.result != AcceptanceResult.PASS
        }
    ) return false

    // P0/P1 không được FAIL, BLOCKED hoặc NOT_RUN.
    if (records.any {
            (it.priority == Priority.P0 ||
             it.priority == Priority.P1) &&
            it.result != AcceptanceResult.PASS
        }
    ) return false

    return true
}
```

Bài học quan trọng: không dùng công thức “95% test pass là được” để bỏ qua một tiêu chí P0. `requiredIds` phải lấy từ **acceptance baseline đã đóng băng**, không lấy từ chính những case đã chạy (vì bỏ sót test thì vẫn PASS sai).

Unit test:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BasicBetaGateTest {
    private val required =
        setOf("AC-NOTE-01", "AC-SESSION-06")

    @Test
    fun allMandatoryCasesPass() {
        val records = listOf(
            AcceptanceRecord(
                "AC-NOTE-01",
                Priority.P0,
                AcceptanceResult.PASS
            ),
            AcceptanceRecord(
                "AC-SESSION-06",
                Priority.P0,
                AcceptanceResult.PASS
            )
        )

        assertTrue(basicBetaGate(records, required))
    }

    @Test
    fun accountLeakBlocksRelease() {
        val records = listOf(
            AcceptanceRecord(
                "AC-NOTE-01",
                Priority.P0,
                AcceptanceResult.PASS
            ),
            AcceptanceRecord(
                "AC-SESSION-06",
                Priority.P0,
                AcceptanceResult.FAIL
            )
        )

        assertFalse(basicBetaGate(records, required))
    }

    @Test
    fun missingEvidenceCannotBecomePass() {
        val records = listOf(
            AcceptanceRecord(
                "AC-NOTE-01",
                Priority.P0,
                AcceptanceResult.PASS
            )
        )

        assertFalse(basicBetaGate(records, required))
    }
}
```

**Giới hạn code mẫu:** hàm chỉ xét một phần gate. Nó không tự xác nhận bằng chứng, tính ngưỡng hiệu năng, thẩm định waiver P2 hay đảm bảo release artifact không đổi. Một hệ thống thực nên bổ sung metadata + approval policy, nhưng giữ thuật toán cốt lõi đơn giản để dễ audit.

## 36. Compose UI test: kiểm người dùng thấy đúng trạng thái

Giả sử ứng dụng gắn test tags cho màn editor và repository được thay bằng fake trong test build:

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import org.junit.Rule
import org.junit.Test

class OfflineSaveUiTest {

    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun savedLocallyStateIsVisible() {
        // Test setup phải inject fake repo offline,
        // cung cấp account A và reset dữ liệu mỗi test.
        rule.onNodeWithTag("note_title")
            .performTextInput("Bản nháp offline")

        rule.onNodeWithTag("save_note")
            .performClick()

        rule.onNodeWithTag("locally_saved")
            .assertExists()
            .assertIsDisplayed()
    }
}
```

**Điều kiện tiên quyết:** `MainActivity`, test tags, DI/fake repo, màn editor và localization phải được chuẩn bị. Đây là **mẫu kiểm UI**, không phải code copy-paste bảo đảm chạy trên mọi dự án; tag names là hợp đồng của ví dụ.

Một Compose test như vậy **không chứng minh dữ liệu đã commit Room** nếu fake repo luôn trả thành công. Phải ghép với test repository/DB và device smoke.

## 37. Test Room: lỗi giữa hai thao tác phải rollback

Dùng Room test database với DAO thực và fault injection. Cấu trúc pseudo-test:

```text
Arrange:
  db = test Room database, seed account A/N42
  notesDao + outboxDao chạy trong transaction thật
  inject outboxDao.insert(R1) lỗi có kiểm soát

Act:
  call updateNoteOffline(A, edit title="Kế hoạch A2")

Assert:
  transaction thất bại
  note A/N42 vẫn giữ title cũ
  outbox không có orphan command R1
  note B/N42 (nếu tồn tại) không đổi

Then retry với DAO hoạt động:
  title A/N42="Kế hoạch A2"
  outbox có đúng R1 với frozen payload và owner A
```

**Không chỉ mock `withTransaction`**: mock không thể chứng minh SQLite rollback. Dùng Room database thực, MigrationTestHelper cho migration path, và test source of truth của UI sau restart.

Nếu gặp kiểm thử không ổn định do coroutine dispatcher/thread, phải dùng test dispatcher/clock có thể điều khiển và assertion chờ trạng thái, không thêm `Thread.sleep` ngẫu nhiên.

## 38. WorkManager testing: dùng driver, fake API và dữ liệu bền

Kịch bản có thể thực thi bằng AndroidX WorkManager testing tools:

```text
Given:
  R1 thuộc A, state PENDING trong Room
  Fake API có 2 response:
    1: timeout sau khi server ghi nhận R1
    2: ACK R1 cùng commandId
  WorkRequest có constraint NetworkType.CONNECTED

When:
  Enqueue work bằng WorkManager trong môi trường test
  Driver báo constraints satisfied
  Worker chạy và nhận timeout

Then:
  R1 vẫn còn PENDING/RETRYABLE theo policy
  Worker có thể được retry với backoff thích hợp

When:
  Worker retry và nhận ACK R1

Then:
  Server fake đếm 1 effective side effect
  Room R1 được ACK đúng một lần
  UI có thể phản ánh không còn command pending
```

Có thể dùng `WorkManagerTestInitHelper` và `TestDriver` trong môi trường test phù hợp; chúng giúp kiểm điều kiện và lifecycle work mà không trông vào mạng thật. Nhưng **không thể dùng fake API để chứng minh backend production idempotency**; cần contract/E2E test cho phía server.

Để test race unique work `KEEP`/`REPLACE`, giả lập “worker sắp kết thúc nhưng edit mới vừa commit”, sau đó assert reconciliation vẫn tìm được R2 pending.

## 39. Test migration: không dùng destructive fallback để “pass”

Một setup điển hình dùng `MigrationTestHelper`:

```text
createDatabase(name, schemaVersion=1)
  insert dữ liệu legacy:
    A/N42, title Việt có dấu, body lớn
    B/N42, title khác, nếu schema hỗ trợ owner
    notes với special chars

runMigrationsAndValidate(name, targetVersion, true, migrationSteps...)
  verify rows preserved / mapped đúng owner
  verify constraints/indexes
  verify outbox migration không duplicate

open AppDatabase bằng code release
  query ghi chú của A và B
  test sửa note rồi enqueue outbox
```

Với nhiều đường upgrade, liệt kê **tất cả schema version còn được hỗ trợ nâng cấp** (ví dụ v1→v4, v2→v4, v3→v4). Không “PASS” chỉ vì v3→v4 thành công nếu user beta còn ở v1.

**Destructive migration xóa dữ liệu người dùng là lỗi P0 trong trường hợp này**, trừ khi sản phẩm công bố chính sách dữ liệu tạm rõ ràng và đã được phê duyệt trước khi test.

## 40. Thiết kế test sử dụng đồng hồ và scheduler có điều khiển

Phần lớn flakiness khi kiểm sync xảy ra do test phụ thuộc thời gian thật:

- Dùng fake clock cho `updatedAt`, backoff và expiry logic khi test unit.
- Dùng coroutine test dispatcher/virtual time cho debounce/autosave.
- Giả lập network state/ACK/timeout bằng fake HTTP hoặc mock server.
- Không dùng `Thread.sleep(5_000)` làm điều kiện “đã đủ 5 giây thì chắc work chạy”.
- Đặt timeout **của test harness** và báo rõ nếu state không đạt trong cửa sổ điều khiển, thay vì treo vô hạn.
- Với device E2E, clock giả có giới hạn: platform WorkManager/Doze không bị chi phối hoàn toàn bởi app fake clock; cần tách test integration và kiểm thực tế.

Nguyên tắc: **đo cái cần đo**. Không kiểm điều kiện eventually bằng cách đếm thời gian một cách mơ hồ.

## 41. Báo cáo chứng cứ: đủ để người khác lặp lại

Mẫu một record kết quả:

```text
CASE: AC-SYNC-09 / API-IDEMPOTENCY-012
BUILD: commit=abc123, artifactSha256=...
TIME: 2026-xx-xxTxx:xx:xxZ (giờ test thực tế)
DEVICE: Pixel emulator / API xx
ACCOUNT: fake-A / session-generation=41
NETWORK: timeout AFTER server commit on first request
DATA: commandId=R1, noteId=N42, baseRevision=S7
EXPECTED: one server-side effect; one ACK; no duplicate note
ACTUAL: one effective effect; ACK sequence=1
RESULT: PASS
EVIDENCE: CI job + redacted backend trace + DB assertion
EXECUTOR: QA-1
APPROVER: release-owner
```

Không đưa tài khoản thật, access token, note body cá nhân, URL có secret hoặc log raw server payload vào báo cáo.

Nếu một assertion fail, kết quả phải là `FAIL` dù ảnh cuối nhìn đúng. Nếu không có bằng chứng kiểm được, để `NOT_RUN`/`BLOCKED`; không đánh dấu PASS vì reviewer tin code.

## 42. Định nghĩa “release gate” bằng các điều kiện cụ thể

Một bản **Sổ Tay Beta 0.9.0 minh họa** có thể áp chính sách:

1. **AC bắt buộc:** tất cả P0/P1 trong baseline đã duyệt đều PASS trên artifact đang phát hành.
2. **Không còn bug P0/P1 mở**, bao gồm crash cản trở luồng cốt lõi, mất dữ liệu, rò tài khoản, cấp quyền sai hoặc migration phá DB.
3. **Migration/restore:** mọi upgrade path trong phạm vi hỗ trợ đã chạy PASS bằng database seed từ phiên bản cũ.
4. **Offline/outbox:** create/edit/delete offline, process death và retry server idempotent được kiểm bằng DB + E2E.
5. **Khả năng tiếp cận:** các luồng cốt lõi thực hiện được theo thiết bị và chế độ hỗ trợ trong ma trận.
6. **Tương thích:** smoke PASS trên toàn bộ device matrix bắt buộc.
7. **Performance:** đủ số đo và đạt các ngưỡng nội bộ đã phê duyệt hoặc có quyết định P2 waiver đúng thẩm quyền.
8. **Privacy:** review logs, manifest, permission, tenant isolation và data handling được sign-off.
9. **Release:** ký, cài từ Play test track, tester permissions và build identity khớp với kết quả QA.
10. **Monitoring:** có người trực sự cố, kênh phản hồi, kế hoạch dừng/khắc phục khi gặp lỗi.

**Một bản build không có đủ kết quả do thiếu thiết bị phải là BLOCKED, không phải PASS.** Nếu rút bớt device matrix vì scope beta, cần quyết định rủi ro **trước** khi gắn nhãn GO.

## 43. GO, CONDITIONAL GO và NO-GO

| Quyết định | Khi nào phù hợp | Ai quyết |
|---|---|---|
| **GO** | Các AC bắt buộc đều PASS; không còn P0/P1; artifact và monitoring đạt. | Owner sản phẩm + QA/release owner theo quy trình. |
| **CONDITIONAL GO** | Chỉ tồn tại P2/P3 được khoanh vùng, có waiver bằng văn bản, giới hạn tập tester, có rollback/mitigation. | Chủ sở hữu rủi ro ký duyệt theo quy trình nhóm. |
| **NO-GO** | Có P0/P1 chưa xử lý; thiếu kết quả kiểm cần thiết; build không đúng; mất dữ liệu/rò account; không cài được qua Play track. | Release gate tự chặn, chủ sở hữu xác nhận. |

**Không cho CONDITIONAL GO khi còn lỗi P0/P1** chỉ vì “đợt này là beta”. Người thử nội bộ vẫn có thể bị mất ghi chú hoặc rò thông tin.

Ví dụ quyết định:

```text
Release Candidate: Beta 0.9.0 / SHA abc123
P0: 8 PASS, 0 FAIL, 0 BLOCKED
P1: 10 PASS, 0 FAIL, 0 BLOCKED
P2: 3 PASS, 1 FAIL có waiver WB-02
P3: 2 open cosmetic
Migration: PASS trên supported upgrade paths
Release artifact: PASS
Privacy/A11y: PASS
Decision: CONDITIONAL GO (chỉ 20 tester nội bộ)
Waiver WB-02: chỉ ảnh hưởng tìm kiếm không dấu, không mất dữ liệu
Monitoring owner: QA-1
Decision owner: release-owner
```

**Con số chỉ là ví dụ**; không cộng chúng như dữ liệu thật của một ứng dụng. Waiver phải mô tả hiện tượng, điều kiện kích hoạt, người chịu trách nhiệm, hạn khắc phục và thông báo tester nếu cần.

## 44. Phát hành thử theo vòng nhỏ, quan sát rồi mở rộng

Một chu trình có trách nhiệm:

```mermaid
flowchart TD
    A["Đóng băng phạm vi + AC baseline"] --> B["Build release candidate + artifact hash"]
    B --> C["Chạy unit / Room / UI / E2E / device"]
    C --> D{"P0/P1 + AC bắt buộc đều PASS?"}
    D -->|Không| E["NO-GO: fix, tạo RC mới, regression"]
    E --> B
    D -->|Có| F["Security/a11y/performance/release signoff"]
    F --> G["Google Play test track: nhóm nhỏ"]
    G --> H["Quan sát crash/ANR/sync/backlog + feedback"]
    H --> I{"Đạt tiêu chí mở rộng?"}
    I -->|Không| J["Halt/mitigate/hotfix/support"]
    I -->|Có| K["Mở rộng tester hoặc chuẩn bị vòng tiếp"]
```

Trong thời gian beta:

- Theo dõi số tester **thực sự cài/open** bản cần đo.
- Thu report crash/ANR theo version, device và scenario.
- Theo dõi pending outbox quá lâu mà không ghi body/tokens.
- Tách lỗi do test environment/server staging khỏi lỗi client, nhưng vẫn đánh giá tác động UX của tester.
- Chốt chu kỳ đánh giá theo giờ/ngày dựa trên quy mô nhóm và khả năng hỗ trợ, không giả định mọi metric có đủ mẫu trong một ngày.
- Nếu phát hiện mất dữ liệu hoặc quyền truy cập chéo account, **ngưng mở rộng** và xử lý như P0, không đợi hết đợt thử.

Tài liệu nên có điều kiện mở rộng cụ thể, ví dụ “không còn P0/P1 mới trong cửa sổ quan sát đã thống nhất và đủ số tester mẫu”, thay vì “cảm thấy ổn thì phát rộng”.

## 45. Bug report để khép vòng nghiệm thu

Một bug hữu ích phải nối được tới AC:

```text
BUG-ID: BUG-SYNC-014
LINKED AC: AC-SYNC-09
SEVERITY: P0
BUILD: Beta 0.9.0 (SHA ...), device API ...
PRECONDITION: A có outbox R1 pending; server staging reset
STEPS:
  1. Bật mạng, cho Worker gửi R1
  2. Fake server commit nhưng bỏ response
  3. Worker retry R1
EXPECTED: Backend có một side effect cho R1
ACTUAL: Backend sinh hai version/note duplicate
EVIDENCE: Redacted server trace, DB assertion, worker log ID
ROOT CAUSE (sau điều tra): Idempotency missing / key mismatch
FIX COMMIT: ...
REGRESSION: API-IDEMPOTENCY-012 + AC-SYNC-09 + beta smoke
STATUS: OPEN
```

Lỗi được đánh dấu “Fixed” khi có commit chưa đồng nghĩa “Verified”: QA phải test **artifact chứa fix**, xác minh không ảnh hưởng lân cận và cập nhật report.

Không đổi severity để hợp lý hóa quyết định GO. Nếu bug ảnh hưởng ranh giới quyền/mất dữ liệu, phải giữ hoặc nâng mức đúng.

## 46. Bài tập thực hành

### Bài 1 — Viết lại yêu cầu mơ hồ

Chuyển câu “Sổ Tay phải hoạt động tốt khi mất mạng” thành hai AC Given–When–Then: một cho lưu note và một cho sync sau khi reconnect. Nêu bằng chứng của từng AC.

### Bài 2 — Lưu sau process death

User A nhấn Lưu, app báo “Đã lưu trên máy”, sau đó Android kill process. Khi mở lại offline, note biến mất. Hãy xác định AC, mức nghiêm trọng và vì sao UI test chỉ kiểm text “Đã lưu” chưa đủ.

### Bài 3 — Account A/B

A/N42 và B/N42 có cùng ID. Sau A→B, màn hiển thị “Kế hoạch A” trong 1 giây. Theo chính sách beta của bài, đây có phải P0? Vì sao?

### Bài 4 — Retry duplicate

Backend đã commit R1 nhưng response timeout. Worker tạo R1b với payload mới lấy từ note hiện tại rồi retry. Nêu hai lỗi hợp đồng và viết expected result đúng.

### Bài 5 — ACK và outbox

R1 được ACK, R2 vẫn PENDING. UI hiển thị “Đã đồng bộ”. AC nào thất bại, và nên hiển thị thế nào?

### Bài 6 — Conflict

Client 1 sửa offline từ server revision S7, client 2 đã cập nhật lên S8. Client 1 reconnect và ghi đè im lặng S8. Viết một AC ngăn mất thay đổi.

### Bài 7 — Migration

Ứng dụng mới cài sạch PASS, nhưng người dùng nâng từ schema v1 lên v3 mất toàn bộ notes do fallback destructive migration. Vì sao test “fresh install” không đủ? Cần những ca upgrade nào?

### Bài 8 — Unit test gate

Có ba AC: P0 PASS, P1 NOT_RUN, P2 PASS. Hàm `basicBetaGate` cần trả gì? Nếu một AC bắt buộc không nằm trong report, điều gì xảy ra?

### Bài 9 — Performance

Bài báo cáo “App mượt vì mở danh sách hết 200 ms một lần trên điện thoại cao cấp”. Tối thiểu cần bổ sung những yếu tố nào để trở thành AC đo được?

### Bài 10 — Accessibility

Một nút xóa chỉ có icon, không có nhãn TalkBack và bị che khi font scale lớn. Hãy viết các điều kiện đạt và cách thu evidence.

### Bài 11 — Device matrix

Nhóm chỉ test emulator API mới nhất và bỏ qua phiên bản minSdk, orientation và upgrade install. Ghi ba rủi ro có thể bỏ sót và đề xuất ma trận tối thiểu.

### Bài 12 — Force-stop

Một tester dùng `adb shell am force-stop` rồi chờ WorkManager tự sync R1 trong khi app chưa được mở lại. Hãy đánh giá kỳ vọng test và thiết kế case đúng.

### Bài 13 — Evidence và waiver

Một lỗi P2 về tìm kiếm không dấu đang OPEN. Điều kiện nào cho phép CONDITIONAL GO? Những thông tin nào phải có trong waiver?

### Bài 14 — Artifact thay đổi

RC1 đã được QA PASS, sau đó developer sửa Room migration và tạo RC2 AAB. Nhóm định copy status PASS của RC1 sang RC2. Có được không? Cần chạy lại gì?

### Bài 15 — Play test track

Ứng dụng chạy ổn khi cài APK bằng ADB, nhưng tester không thể tải bản AAB trên Google Play test track. AC nào chưa đạt? Tại sao file build thành công chưa chứng minh phát hành thử được?

### Bài 16 — Quyền riêng tư của bằng chứng

QA gửi screenshot ghi chú thật và full access token trong bug report. Việc này ảnh hưởng tiêu chí nào? Hãy thiết kế bằng chứng an toàn hơn.

### Bài 17 — Khởi động lại giữa commit và enqueue

Một edit đã commit Room + outbox, process chết trước lệnh enqueue WorkManager. Đưa ra ít nhất hai cơ chế reconciliation và expected result.

### Bài 18 — Beta không đủ mẫu

Nhóm có 5 tester không crash trong một ngày và tuyên bố crash-free users 99,9% cho production. Nêu vì sao kết luận này không đủ căn cứ và cách ghi tiêu chí ổn định phù hợp.

## 47. Lời giải gợi ý và tự đối chiếu

**Bài 1.** Một AC: Given offline và A active, When tạo/lưu note, Then Room có note và outbox pending, UI báo lưu local. AC thứ hai: Given pending R1, When mạng trở lại và server ACK, Then outbox ACK và UI hết pending R1; cần DB assertion và fake/E2E server evidence. Không cam kết chạy đúng 1 giây nếu scheduler không bảo đảm.

**Bài 2.** AC-NOTE-01/02 và AC-DATA-14 FAIL, P0 vì app đã thông báo commit nhưng dữ liệu mất. UI test chỉ kiểm text có thể pass dù Room không lưu, nên cần integration/kill process test.

**Bài 3.** Có. Đó là rò dữ liệu A sang bề mặt tài khoản B dù chỉ xuất hiện trong một frame; P0 với tiêu chí riêng tư của release. Không chấp nhận workaround “đợi một giây”.

**Bài 4.** Hai lỗi: đổi commandId làm mất idempotency; thay payload đang retry làm lệnh R1 không bất biến. Phải retry cùng R1/payload, server chỉ có một hiệu lực và ACK đúng sequence.

**Bài 5.** AC-SYNC-10 FAIL. UI vẫn phải hiển thị “Còn thay đổi chờ đồng bộ” hoặc số pending vì R2 chưa ACK.

**Bài 6.** Given R1 base S7 và server đang S8, When R1 được gửi, Then backend phát hiện conflict; client giữ local edit và có chính sách resolve rõ, không silent overwrite.

**Bài 7.** Fresh install không chạy migration. Phải test nâng từ mọi version cũ còn hỗ trợ (ví dụ v1→v3, v2→v3), giữ dữ liệu/tombstones/owner/indices, không dùng destructive fallback làm PASS.

**Bài 8.** Trả **false**: P1 NOT_RUN không được GO. Nếu AC bắt buộc thiếu, `requiredIds.any` phát hiện không PASS và trả false; cần baseline độc lập.

**Bài 9.** Cần thiết bị xác định, cấu hình/tải 1.000 notes, build release-like, điều kiện warm/cold, công cụ đo, ≥N lần, p50/p95, ngưỡng đã duyệt và tolerance; một lần 200 ms không đủ.

**Bài 10.** TalkBack đọc được tên nút/ý nghĩa, người dùng dùng được keyboard/gesture khi font lớn, contrast/target phù hợp policy. Evidence gồm semantics tree, test manual trên device, ảnh/video bằng dữ liệu giả và test report.

**Bài 11.** Bỏ sót API behavior cũ, keyboard/resize lỗi, migration hỏng. Cần API thấp nhất/cận target, màn nhỏ/lớn, cài mới/nâng cấp và ít nhất một thiết bị thực phù hợp.

**Bài 12.** Force-stop đưa app vào stopped state; không được mặc định kỳ vọng job/broadcast đánh thức trước khi user mở lại. Kiểm dữ liệu Room còn sau force-stop, mở lại rồi quan sát reschedule/reconciliation; test process death thường dùng phương pháp khác.

**Bài 13.** Chỉ cân nhắc khi không có P0/P1, lỗi P2 không phá luồng trọng yếu, đã có người sở hữu rủi ro, workaround/tác động tester/khả năng rollback, hạn fix và sign-off bằng văn bản.

**Bài 14.** Không. RC2 là artifact khác; phải test migration path/Room regression và smoke release liên quan, ghi build/hash mới. Có thể reuse test design, không reuse kết quả thực thi một cách mù quáng.

**Bài 15.** AC-RELEASE-20 chưa đạt. Cần kiểm ký, versionCode, app ID, Play Console, tester invitation, rollout availability và thực sự cài/mở bản từ track.

**Bài 16.** AC-PRIV-15 FAIL; bug artifacts cũng là dữ liệu có thể lộ. Dùng test accounts, dữ liệu giả, redaction token, trace ID không chứa secret, quyền truy cập hạn chế và retention policy.

**Bài 17.** App startup sweep, WorkManager reconciliation khi app được chạy hợp lệ, các trigger sync khác hoặc periodic best-effort. Kết quả: R1 pending không mất, được gửi idempotently và ACK khi có backend response; không có lệnh trùng.

**Bài 18.** Mẫu 5 users/1 ngày không đủ để ước lượng chuẩn xác crash-free rate cho tệp production rộng. Báo “không có crash trong X phiên/Y người thử” cùng phạm vi/mẫu; đặt ngưỡng beta khi có đủ sample và theo dõi Android vitals sau mở rộng.

## 48. Checklist chốt trước lần phát hành thử

- [ ] Có scope release và danh sách tính năng có/không có, versionCode/commit/artifact hash.
- [ ] Mỗi yêu cầu cốt lõi có AC-ID, Given–When–Then, expected, priority, owner.
- [ ] Có dữ liệu giả lập có thể reset, trong đó A/N42 và B/N42 cố ý trùng ID.
- [ ] Đã xác định P0/P1/P2/P3 cùng quy tắc gate/waiver trước khi test.
- [ ] AC-NOTE-01/02: tạo/sửa offline và mở lại không mất dữ liệu đã commit.
- [ ] AC-NOTE-03: xóa/Undo/tombstone không hồi sinh note do sync.
- [ ] AC-NOTE-04: search/Unicode/account scoping đúng hợp đồng hỗ trợ.
- [ ] AC-UI-05: Loading/Empty/Error/Ready/Sync không sai hoặc lộ dữ liệu cũ.
- [ ] AC-SESSION-06/07: A/B isolation, logout, late response, A→B→A.
- [ ] AC-SYNC-08: Room note+outbox được commit/rollback trong cùng transaction.
- [ ] AC-SYNC-09: server idempotency với commandId/payload bất biến.
- [ ] AC-SYNC-10: UI báo Synced chỉ khi ACK hợp lệ và không còn pending liên quan.
- [ ] AC-SYNC-11: conflict xử lý theo policy; không mất local edit im lặng.
- [ ] AC-SYNC-12: offline/reconnect/retry/backoff/WorkManager reconciliation.
- [ ] AC-DATA-13: migrations từ mọi schema version còn hỗ trợ, không xóa dữ liệu.
- [ ] AC-DATA-14/RECOVERY-22: process kill, force-stop và crash commit→enqueue test riêng.
- [ ] AC-PRIV-15: log/redaction/manifest/backup/share/account access review PASS.
- [ ] AC-ACCESS-16: TalkBack, focus, font scale lớn, semantics và text trạng thái.
- [ ] AC-COMPAT-17: device matrix có API thấp/cao, màn nhỏ/lớn, release variant.
- [ ] AC-PERF-18: đo Macrobenchmark/perf theo baseline và ngưỡng đã duyệt.
- [ ] AC-STABLE-19: không có crash/ANR tái hiện trên luồng P0/P1.
- [ ] AC-RELEASE-20: AAB ký đúng, version hợp lệ, cài từ test track thành công.
- [ ] AC-OBS-21: có crash monitoring, sync backlog telemetry, feedback/support.
- [ ] Tất cả P0/P1 AC có bằng chứng PASS **trên đúng artifact** sẽ phát hành.
- [ ] Các P2/P3 còn lại có risk/waiver/hạn xử lý/sign-off theo quy trình.
- [ ] Không có case cần thiết bị nhưng được đánh PASS chỉ từ unit test.
- [ ] Không ghi dữ liệu cá nhân/token trong screenshot, logs, bug ticket.
- [ ] Báo cáo release gate ghi GO/CONDITIONAL GO/NO-GO và người duyệt.
- [ ] Sau thay đổi code/feature flag có rủi ro, tạo RC mới và chạy regression liên quan.
- [ ] Chỉ mở rộng beta sau khi quan sát đủ mẫu và không có sự cố P0/P1 mới.

## 49. Tài liệu Android và Google Play chính thức

Khi chốt tiêu chí cho release thực tế, đối chiếu tài liệu theo phiên bản nền tảng, thư viện và chính sách tại thời điểm phát hành:

1. [Android Developers — Test your app](https://developer.android.com/studio/test) — test Android và công cụ.
2. [Testing your Compose layout](https://developer.android.com/develop/ui/compose/testing) — semantics và Compose UI tests.
3. [Guide to app architecture](https://developer.android.com/topic/architecture) — ViewModel, repository, state/data layers.
4. [Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions) — schema migration, auto/manual migration và kiểm thử.
5. [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — test workers, constraint và TestDriver.
6. [Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing) — automated/manual accessibility checks.
7. [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — đo hiệu năng end-to-end.
8. [Android vitals](https://developer.android.com/topic/performance/vitals) — crash, ANR và chỉ số chất lượng sau phân phối.
9. [Android App Bundles](https://developer.android.com/guide/app-bundle) — release artifacts.
10. [Google Play — Prepare and roll out releases](https://support.google.com/googleplay/android-developer/answer/9859348) — testing tracks và phát hành.
11. [Google Play — Testing and quality](https://support.google.com/googleplay/android-developer/answer/9845334) — quy trình testing trên Play Console.

**Lưu ý:** tiêu chí nghiệm thu trong bài là **mẫu minh họa có thể điều chỉnh**, không thay thế yêu cầu phát hành và chính sách Google Play mới nhất. Mỗi sản phẩm phải chốt phạm vi, thiết bị mục tiêu, ngưỡng đo và rủi ro của riêng mình trước khi kết luận GO.

## 50. Tổng kết

**Viết tiêu chí đạt cho sổ tay trước lần phát hành thử** là chuyển câu “ứng dụng đã dùng được” thành một **hợp đồng chất lượng có điều kiện kiểm chứng**, không phải tích thêm số lượng test pass. Với ứng dụng Android offline-first, trọng tâm là **dữ liệu Room không mất**, **outbox/WorkManager không gửi trùng**, **ACK không bị giả**, **conflict không xóa mất chỉnh sửa**, **cô lập tài khoản A/B**, **migration an toàn** và **giao diện Compose hiển thị đúng trạng thái** trong cả tình huống bình thường lẫn process death.

Bộ tiêu chí có giá trị khi mỗi AC có Given–When–Then, cấp độ rủi ro, tầng test đúng, thiết bị/API và bằng chứng gắn **đúng artifact được ký và đưa lên kênh thử nghiệm**. Các ngưỡng hiệu năng hay tỉ lệ ổn định phải được nhóm phê duyệt dựa trên dữ liệu, không trộn với giới hạn Google Play. Chỉ đưa bản beta cho tester khi release gate đã được đánh giá minh bạch: **GO nếu các điều kiện bắt buộc đạt; CONDITIONAL GO chỉ cho ngoại lệ cấp thấp được phê duyệt; NO-GO khi còn nguy cơ mất dữ liệu, rò quyền hoặc thiếu bằng chứng cốt lõi**.



