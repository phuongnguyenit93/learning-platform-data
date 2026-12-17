# So sánh một feature native với bản đa nền tảng bằng tiêu chí đã định

Một feature giống nhau trên ảnh chụp chưa chắc có cùng hành vi khi người dùng hủy,
đổi tài khoản, chọn ảnh từ đám mây hoặc đóng ứng dụng giữa lúc ghi file.
Muốn so bản native với bản đa nền tảng, trước hết phải biến “giống nhau” thành
một hợp đồng có đầu vào, trạng thái, kết quả bền vững và điều kiện lỗi có thể kiểm.
Sau đó mới so độ trễ, bộ nhớ, khả dụng và effort trong đúng phạm vi feature.

Bài thực hành dùng **FieldLog Photo Attachment**, một lát cắt của ứng dụng ghi chú:
người dùng chọn **một ảnh có sẵn bằng picker hệ thống**, xem preview,
xác nhận gắn ảnh vào một note đã tồn tại, rồi mở lại note khi không có mạng.
Bản **N** dùng Kotlin/Jetpack Compose trên Android và Swift/SwiftUI trên iOS.
Bản **F** dùng Flutter/Dart cho UI và điều phối, kết nối các adapter Kotlin/Swift.
Kết quả F trong bài chỉ nói về cấu hình này, không đại diện mọi giải pháp đa nền tảng.

**Mọi ID, ảnh fixture, số đo, effort và phản hồi trong bài đều tổng hợp để học.**
Không có Android/iOS build, thiết bị, người thử hoặc benchmark thực tế nào được chạy.
Code là mẫu triển khai cần hoàn thiện trong dự án độc lập; test designs mặc định **NOT_RUN**.
Không suy các bảng giả định thành chứng nhận phát hành hay benchmark phổ quát của framework.
Các budget là tiêu chí FieldLog chốt cho bài tập, không phải giới hạn bắt buộc của store.

## 1. Câu hỏi hẹp và đơn vị so sánh

Câu hỏi là: **với cùng hợp đồng gắn một ảnh offline, N và F đáp ứng điều kiện nào,
khác nhau ở pha nào, và effort để giữ hành vi ấy đáng đổi lấy phần dùng chung nào?**
Đơn vị so sánh là một implementation của feature trên **cùng nền tảng và thiết bị**.
Android N được so với Android F; iOS N được so với iOS F.
Không lấy Kotlin trên điện thoại Android thấp so trực tiếp Swift trên iPhone mới
rồi diễn giải chênh lệch thành chi phí framework.

| Trong phạm vi | Ngoài phạm vi của thí nghiệm này |
|---|---|
| Mở system picker, chọn/hủy một ảnh | Chụp ảnh camera, quay video, chọn nhiều ảnh |
| Nhận representation và tạo bản app sở hữu | Chỉnh sửa ảnh đầy đủ, OCR, bộ lọc AI |
| Preview đúng hướng và xác nhận gắn note | Share Extension hoặc import từ app ngoài |
| File/metadata bền, account isolation | Toàn bộ hệ thống sync/conflict/backend |
| Khôi phục hoặc dừng an toàn khi gián đoạn | Thử mọi khả năng OS/plugin trên thị trường |
| Đo feature latency, memory, UI responsiveness | Đánh giá kiến trúc toàn bộ ứng dụng |

Bài [hồ sơ phát hành và dashboard](practice-projects-013.md) nhận bằng chứng feature
để quyết định phân phối và quan sát sau phát hành.
Bài [bảo vệ lựa chọn native hay đa nền tảng](practice-projects-016.md)
đưa nhiều feature, chi phí và phản hồi vào quyết định kiến trúc toàn dự án.
Bài hiện tại tạo một **thí nghiệm feature** đủ chi tiết để hai công việc ấy có đầu vào tốt.

Một kết quả “F đạt feature này” không chứng minh F phù hợp mọi feature còn lại.
Một kết quả “N ít bộ nhớ hơn trong pha preview” cũng không tự chọn kiến trúc cả ứng dụng.
Phạm vi nhỏ giúp tìm nguyên nhân cụ thể và kiểm hypothesis với chi phí vừa phải.

## 2. Hợp đồng feature FP-1

FieldLog có hai tài khoản synthetic **ACCOUNT-A** và **ACCOUNT-B**,
mỗi tài khoản có note riêng. Người thử bắt đầu ở note **NOTE-A1** của ACCOUNT-A.
Ảnh gốc do fixture cung cấp; không dùng thư viện ảnh cá nhân của người học làm test data.
Không có upload mạng trong success path của feature này.

| Mã | Hành vi chấp nhận được |
|---|---|
| FP01 | Nút “Thêm ảnh” mở picker hệ thống theo adapter của platform |
| FP02 | Hủy picker giữ nguyên note và attachment đã commit trước đó |
| FP03 | Chọn một ảnh hỗ trợ tạo preview đúng hướng, không tự gắn vào note |
| FP04 | Trong lúc nạp có trạng thái tiến trình và có thể hủy theo policy |
| FP05 | Chỉ nút “Gắn ảnh” mới xác nhận liên kết bền vững với note |
| FP06 | Sau xác nhận thành công, relaunch offline vẫn đọc được ảnh đã gắn |
| FP07 | Retry xác nhận cùng request không tạo hai attachment links |
| FP08 | Tài khoản/note đã đổi làm kết quả cũ mất quyền cập nhật UI hoặc commit |
| FP09 | Lỗi đọc/decode/storage có category và giữ note cũ nguyên vẹn |
| FP10 | Nội dung EXIF không cần thiết không xuất hiện trong output/diagnostics |
| FP11 | Core actions dùng được với TalkBack/VoiceOver và chữ lớn trong supported scope |
| FP12 | Request đang dở khi process chết được reconcile, không hiện thành công giả |

### 2.1. Định nghĩa success

Success là **file ảnh chuẩn hóa đã tồn tại trong vùng app sở hữu,
metadata/link của đúng owner/note đã commit và có thể đọc lại sau relaunch**.
Có preview không đủ làm success. Picker trả URI/item không đủ làm success.
Một spinner kết thúc hoặc callback không lỗi cũng chưa đủ nếu chưa kiểm durable result.

Một request có thể kết thúc bằng **CANCELLED**, **REJECTED**, **FAILED** hoặc **COMMITTED**.
CANCELLED do người dùng chủ động dừng không phải crash và không bị đếm như product failure.
REJECTED do ảnh vượt hợp đồng đầu vào cũng là kết quả nghiệp vụ được thiết kế,
nhưng UI phải giải thích và cho chọn lại mà không mất note.

### 2.2. Output ảnh được chuẩn hóa thế nào?

Trong FP-1, ảnh được chấp nhận là JPEG/PNG tĩnh mà adapter nhận representation đọc được.
Output là một ảnh JPEG sRGB, không alpha, cạnh dài tối đa **1.600 pixels**,
giữ tỷ lệ, áp orientation và không giữ metadata vị trí/thiết bị từ ảnh gốc.
PNG có alpha được flatten trên nền trắng theo policy đã nêu cho cả hai candidate.
Animated/unsupported formats nhận category `UNSUPPORTED_REPRESENTATION`.

Kích thước compressed input tối đa **20 MiB**, số pixels khai báo tối đa **24 megapixels**.
Đây là giới hạn bài tập; representation thực tế còn cần decoder validation,
không tin filename hoặc header đơn lẻ làm bằng chứng file an toàn.
Nếu provider không biết kích thước trước, reader vẫn đếm bytes và dừng khi vượt quota.
Không đọc hết một file lớn rồi mới áp giới hạn 20 MiB.

### 2.3. Không yêu cầu bytes output giống tuyệt đối

JPEG encoders/metadata libraries khác có thể tạo bytes khác dù ảnh tương đương.
So đúng dimensions, orientation, color/alpha policy, metadata allowlist và visual quality
bằng oracle đã định; không bắt SHA256 output N bằng F nếu pipeline cho phép khác encoder.
Hash vẫn hữu ích để nhận biết cùng artifact ở lần mở lại,
nhưng không phải oracle duy nhất cho equivalence thị giác.

## 3. Thiết kế hai candidate và phần native dùng chung

Để câu hỏi có thể quy nguyên nhân, thí nghiệm chính dùng cùng source của
**native image service trong từng platform** cho cả N và F.
Android N/F cùng dùng adapter Android đã pin; iOS N/F cùng dùng adapter iOS đã pin.
F thêm channel boundary và Dart coordinator/UI; N gọi service trực tiếp từ native coordinator.

```text
Android N: Compose -> Kotlin coordinator -> Android image service
Android F: Flutter -> Dart coordinator -> typed channel -> Android image service

iOS N: SwiftUI -> Swift coordinator -> iOS image service
iOS F: Flutter -> Dart coordinator -> typed channel -> iOS image service

Image service: receive selected representation -> bounded copy -> normalize
              -> prepared asset descriptor -> commit/reconcile API
```

Mục tiêu là so **cách đóng gói/điều phối/render feature với cùng native work**.
Đây không phải phép đo “mọi logic viết Dart so với mọi logic viết Kotlin/Swift”.
Nếu muốn F dùng plugin xử lý ảnh riêng, đó là **candidate F2** với dependency,
normalization policy và evidence riêng; không trộn timings F2 vào F mà giữ tên cũ.

| Phần | N | F | Cần ghi trong báo cáo |
|---|---|---|---|
| System picker | Gọi trực tiếp theo platform | Gọi qua native adapter | Picker API và version thực tế |
| Image service | Kotlin/Swift | Cùng Kotlin/Swift source theo platform | Service revision và build linkage |
| Coordinator | Kotlin/Swift riêng | Dart dùng chung | State/epoch/persistence behavior |
| Preview UI | Compose/SwiftUI | Flutter image widget/rendering | Decode target/cache và marker |
| Storage adapter | Native service | Cùng native service qua API | Commit semantics, access checks |
| Glue/interop | Native call boundary | Generated typed binding/channel | Serialization và lifecycle cost |

### 3.1. Kiểm phần dùng chung thật sự được dùng

Hai binary có thể vô tình đóng gói hai revision image service khác nhau.
Ghi service revision trong evidence và xác minh ở test build.
Không dùng một constant “SERVICE-V1” hardcode giống nhau để che dependency drift.
Nếu native service đã tồn tại trước dự án, effort reuse phải ghi là giả định,
không cộng chi phí tạo service cho N nhưng coi F được nhận miễn phí.

### 3.2. Những khác biệt UI được phép

Cả hai có cùng các tác vụ “Thêm ảnh”, “Hủy”, “Chọn lại”, “Gắn ảnh”,
trạng thái loading, lỗi có thể phục hồi và xác nhận thành công.
Navigation/back theo convention nền tảng có thể khác,
nhưng không được để F auto-commit ngay khi chọn trong khi N cần xác nhận.
Số bước/tác vụ khác nhau làm phép đo end-to-end không còn cùng hợp đồng.

## 4. Tiêu chí chốt trước khi triển khai

Nhóm lập **PROTOCOL-FP1-v1** trước khi nhìn số đo.
Mỗi tiêu chí có scope, oracle, evidence cần thu và xử lý khi thiếu evidence.
Một criterion ghi “mượt” hoặc “ít code” chưa đủ vì không có phép kiểm nhất quán.

| Tiêu chí | Điều kiện FieldLog của bài tập | Kiểu |
|---|---|---|
| C01 — Durable attachment | Relaunch offline đọc đúng asset đã commit, không mất note cũ | Hard gate |
| C02 — Ownership | Không nhận/commit kết quả stale sang owner/note khác | Hard gate |
| C03 — Cancel/retry | Cancel không commit; retry cùng request không duplicate | Hard gate |
| C04 — Representation/privacy | Output đúng FP-1, không EXIF ngoài allowlist | Hard gate |
| C05 — Accessibility | Hoàn thành core task trên matrix được hỗ trợ | Hard gate |
| C06 — Preview latency | A-small local fixture median ≤650 ms từ selection accepted đến preview ready | Product budget |
| C07 — Commit latency | Median ≤180 ms từ confirm accepted đến durable acknowledgement, same fixture | Product budget |
| C08 — Memory | A-small incremental peak PSS ≤45 MiB trong feature window theo protocol | Product budget |
| C09 — Responsiveness | Không critical UI hang; frame evidence theo window ứng dụng kiểm soát | Investigation/gate theo scope |
| C10 — Effort | Person-hours cho cùng WBS, review/test/integration được tính | Optimization |
| C11 — Maintainability | Một change request chuẩn có impact map và regression evidence | Optimization |
| C12 — Reproducibility | Build/service/fixture/protocol/raw runs truy được | Evidence gate |

Budget C06/C07 không áp dụng thời gian người dùng duyệt ảnh trong picker.
Cloud representation không được dùng để kết luận local-processing budget fail
nếu contract đã tách network wait; cần scenario cloud riêng.
Ngược lại, không được loại local read chậm thành cloud wait nếu không có phase evidence.

### 4.1. Chênh lệch nhỏ có đáng đổi kiến trúc?

Trong pilot, nhóm coi **50 ms median preview delta** là mức đáng điều tra trên A-small,
chưa phải ngưỡng con người luôn cảm nhận được.
Một delta dưới mức ấy không bị gọi là “bằng nhau tuyệt đối”;
chỉ ghi chưa có khác biệt đủ ý nghĩa theo criterion hiện tại.
Hard gate vẫn ưu tiên ngay cả khi delta latency nhỏ hoặc effort giảm nhiều.

### 4.2. Không đổi tiêu chí sau khi biết kết quả

Nếu input limits hoặc supported devices cần đổi vì sản phẩm đổi,
tạo protocol revision và đo lại cả hai theo scope mới.
Giữ kết quả protocol cũ cùng lý do thay đổi.
Không nâng C06 từ 650 lên 800 ms chỉ để một candidate vừa đủ PASS,
rồi tiếp tục trình bày như đây là budget đã thống nhất ban đầu.

## 5. State machine cho một request gắn ảnh

Một request có identity riêng trước khi mở picker.
Không lưu activity/view/controller hoặc picker item làm durable state.
Lưu những gì đủ để xác định request thuộc ai, note nào và đang ở phase nào,
rồi reconcile với filesystem/metadata sau restart.

```text
IDLE
  -> PICKING(requestId, ownerId, noteId, sessionEpoch)
  -> IMPORTING
  -> PREPARED(assetDescriptor)
  -> PREVIEW_READY
  -> COMMITTING
  -> COMMITTED(attachmentId)

PICKING -> CANCELLED
IMPORTING/PREPARED/PREVIEW_READY -> CANCELLED + cleanup uncommitted asset
Any active phase -> FAILED(category) + safe cleanup/reconciliation
Old request callback -> STALE_IGNORED + cleanup only its uncommitted resources
```

`PREPARED` nghĩa file đã sẵn sàng để preview/commit, chưa có link nghiệp vụ.
`PREVIEW_READY` nghĩa ảnh đúng request đã được trình bày theo marker UI đã định.
`COMMITTED` nghĩa service đã xác minh owner/note, ghi link bền và trả receipt.
UI có thể bị dispose trong lúc commit; receipt vẫn phải tồn tại để lần mở sau reconcile.

### 5.1. Tách request epoch và account epoch

`requestGeneration` đổi khi chọn lại/cancel request hiện tại.
`sessionEpoch` đổi khi login/logout/account switch làm context quyền truy cập thay đổi.
Hai giá trị không thay thế nhau: một owner có thể tạo nhiều requests,
và một request cũ không được sống lại chỉ vì người dùng đăng nhập lại cùng owner ID.

```text
RequestContext:
  requestId       = random opaque ID
  ownerId         = internal authenticated owner scope
  noteId          = existing note identity
  sessionEpoch    = persisted/reconciled session context token
  requestGeneration = coordinator generation for this feature
```

Trong dự án thật, `ownerId` client khai không tự tạo quyền.
Commit service/repository cần xác minh note thuộc current authenticated scope,
và backend cần authorization riêng nếu sau này upload.
Epoch bảo vệ race cục bộ, không thay credential validation hay data partitioning.

### 5.2. Mọi đường callback cần cùng guard

Kết quả ảnh có thể đến sau khi người dùng chọn lại, rời màn hình hoặc logout.
Guard phải áp cho SUCCESS, FAILURE và progress events,
không chỉ success cuối cùng.
Một lỗi stale hiển thị trên note mới vẫn là UI bug dù chưa có data leak.

```text
accept callback only if:
  callback.requestId == active.requestId
  callback.sessionEpoch == currentSessionEpoch
  active.ownerId == currentOwnerId
  active.noteId == currentVisibleTarget
  active phase allows that transition
```

Cleanup cần thận trọng: callback stale chỉ xóa tài nguyên uncommitted của request cũ.
Không gọi `deleteAllTemporaryFiles()` khiến request mới mất preview.
Không xóa asset đã commit chỉ vì UI không còn mounted khi receipt trở về.

## 6. Dữ liệu bền và protocol file–metadata

Filesystem và database không tự có một transaction chung.
FP-1 chọn protocol **prepare trước, commit link sau** với reconciliation.
Nguyên tắc là metadata đã báo committed không được trỏ vào file staging chưa hoàn chỉnh.
Một crash để lại file không được link có thể dọn theo policy;
một link đã commit nhưng file thiếu là lỗi invariant cần phát hiện.

| Phase bền | File state | Metadata/link | Reconcile sau restart |
|---|---|---|---|
| REQUESTED | Có thể chưa có file | Request ledger đã có target/context | Dừng/khôi phục picker theo khả năng adapter |
| COPYING | Staging partial theo request | Chưa có attachment link | Xóa partial hoặc retry từ source còn hợp lệ |
| PREPARED | Normalized final asset ở app-owned path | Descriptor/ledger, chưa link note | Cho tiếp tục preview hoặc cleanup theo policy |
| COMMITTED | Final asset tồn tại và đọc được | Owner-scoped link + receipt | Hiển thị attachment, không tạo link thứ hai |
| ABANDONED | File chưa link có thể còn | Request terminal cancel/fail | Cleanup idempotent sau kiểm reference |

Không ghi absolute path nguồn picker như asset lâu dài của note.
Trong mô hình này, source được đọc vào vùng app sở hữu trước khi commit;
note lưu asset key tương đối/opaque được resolver kiểm dưới trusted root.
Điều đó giúp relaunch offline không phụ thuộc một handle tạm của picker.

### 6.1. Commit idempotent theo request

```text
commitPreparedAsset(context, assetToken):
  validate session/owner and target note still accessible
  validate assetToken belongs to context.requestId and owner scope
  validate prepared file and output contract
  within local metadata transaction:
    if receipt exists for (ownerId, requestId):
      verify same asset identity and return prior receipt
    create attachment link with stable attachmentId
    create receipt for (ownerId, requestId)
    mark request COMMITTED
  return receipt
```

Receipt lookup không được trả success nếu cùng request ID đi kèm asset khác.
Conflict đó cần fail rõ, không silently chọn file mới.
Idempotency bảo vệ double tap/retry sau lost callback;
không được deduplicate mọi ảnh có cùng content hash nếu sản phẩm cho phép gắn cùng ảnh hai lần.
Logical request identity và content identity là hai khái niệm khác nhau.

### 6.2. Khi file đã chuẩn bị nhưng chưa commit

Nếu process chết, app mở lại có thể hiển thị “Có ảnh chưa gắn” theo policy sản phẩm,
hoặc bỏ request và dọn file uncommitted sau xác minh.
FP-1 chọn **khôi phục prepared request khi owner/note còn hợp lệ**,
nhưng không tự mở lại picker hay tự confirm thay người dùng.
Nếu không còn quyền, abandon request và dọn theo reference check.

### 6.3. Quota và cleanup

Giới hạn tổng bytes staging, số prepared requests và tuổi tài nguyên bỏ dở.
Dùng ledger/reference check để tránh xóa file đang commit hoặc đã được note tham chiếu.
Cleanup fail không được làm UI báo note đã mất;
ghi category và retry bounded, đồng thời không che storage pressure ảnh hưởng lần import sau.
Không dùng tên file gốc do người dùng chọn để dựng đường dẫn đích trực tiếp.

## 7. Android adapter: picker chỉ là đầu đường đi

Android Photo Picker cho phép người dùng chọn media mà không cần cấp quyền
truy cập toàn bộ thư viện ảnh trên các thiết bị hỗ trợ.
Adapter phải ghi API/path thực tế và fallback được dùng trong supported matrix.
Không giả định mọi OS đều hiển thị cùng UI hoặc trả cùng provider behavior.
Xem [Android — Photo picker](https://developer.android.com/training/data-storage/shared/photo-picker).

Đoạn Kotlin sau minh họa phần UI kết nối callback; không phải app hoàn chỉnh.
Coordinator phải persist request context trước khi `launch`,
và Activity Result registration phải tồn tại theo lifecycle phù hợp.
Không giữ một closure chứa owner hiện tại rồi coi đó là owner của request cũ.

```kotlin
@Composable
fun AddPhotoAction(coordinator: PhotoCoordinator) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        coordinator.onPickerReturned(uri)
    }

    Button(onClick = {
        // beginRequest persists context before the external UI opens.
        if (coordinator.beginRequest()) {
            picker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia.ImageOnly
                )
            )
        }
    }) {
        Text("Thêm ảnh")
    }
}
```

API imports, AndroidX versions, lifecycle owner và saved-state integration cần hoàn thiện.
Callback không tự cho biết request owner; coordinator lấy context đã đăng ký,
kiểm session/target và state transition trước khi nhận URI.
Nếu không tìm thấy active context sau recreation, không gán URI cho note đang mở mới nhất.
Trả recovery category và xử lý source handle an toàn.

### 7.1. Đọc URI bằng stream có giới hạn

`content://` không phải đường dẫn file để truyền vào mọi thư viện tùy ý.
Dùng ContentResolver mở stream/descriptor phù hợp và xử lý provider lỗi,
unknown size, short read, EOF, cancellation và SecurityException theo category.
Không dùng conversion “lấy real path” như yêu cầu bắt buộc của feature.

```kotlin
suspend fun copyBounded(
    input: InputStream,
    output: OutputStream,
    byteLimit: Long,
    ensureActive: () -> Unit
): Long = withContext(Dispatchers.IO) {
    require(byteLimit > 0)
    val buffer = ByteArray(64 * 1024)
    var total = 0L
    while (true) {
        ensureActive()
        val count = input.read(buffer)
        if (count < 0) break
        if (count == 0) continue
        if (count.toLong() > byteLimit - total) {
            throw ImportLimitExceeded()
        }
        output.write(buffer, 0, count)
        total += count
    }
    output.flush()
    total
}
```

Đây là helper minh họa; caller dùng `use`/finally để đóng resources,
xóa partial file khi thất bại và dùng cancellation của coroutine đúng cách.
`flush()` không tự chứng minh crash-durable filesystem commit trên mọi môi trường;
service thật phải định nghĩa hoàn tất file theo protocol đã chọn và kiểm interruption.
Zero-byte input hoặc provider không tiến triển cần timeout/progress policy riêng.

### 7.2. Quyền đọc source và bản copy app sở hữu

Photo Picker có cơ chế grant URI; công việc kéo dài có thể cần persist grant
qua API được hỗ trợ. Tuy nhiên FP-1 vẫn copy representation vào app-owned storage,
không dựa vào grant để coi ảnh đã gắn luôn tồn tại.
Xem phần persist access trong [hướng dẫn Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker#persist-media-file-access).

Nếu source access mất trước khi copy xong, request fail/recover có giải thích;
không commit một link trỏ tới file partial.
Nếu app đã copy/normalize/commit thành công, mất quyền source sau đó
không được làm ảnh của note biến mất trong mô hình ownership của bài này.

### 7.3. UI lifecycle và process death

Rotation/recreation cần phục hồi request metadata, không serialize bitmap lớn vào saved state.
SavedStateHandle/rememberSaveable không thay database/file ledger cho dữ liệu bền.
Nếu OS trả kết quả cho callback được đăng ký lại, cần map về request context hợp lệ.
Nếu không thể phục hồi external interaction, giữ note cũ và cung cấp chọn lại;
không tạo COMMITTED bằng cách suy đoán từ việc app vừa foreground.

## 8. iOS adapter: selection item chưa phải ảnh đã nạp

SwiftUI PhotosPicker trả selection placeholder; app nạp representation bất đồng bộ.
Ảnh ở iCloud có thể cần tải xuống và thất bại khi mạng không sẵn sàng.
Vì thế selection callback và preview-ready phải là hai mốc khác nhau.
Xem [Apple — Bringing Photos picker to your SwiftUI app](https://developer.apple.com/documentation/photokit/bringing-photos-picker-to-your-swiftui-app).

Không yêu cầu broad PhotoKit library access chỉ để giữ hai candidate có dialog giống nhau.
Feature dùng system picker theo contract, không duyệt toàn bộ album qua PhotoKit.
Nếu một adapter/library bắt đầu xin thêm quyền, ghi đó là parity/privacy difference,
kiểm nguyên nhân và không bỏ qua vì “plugin yêu cầu vậy”.

```swift
struct PhotoActionView: View {
    @State private var selection: PhotosPickerItem?
    @ObservedObject var coordinator: PhotoCoordinator

    var body: some View {
        PhotosPicker(
            selection: $selection,
            matching: .images
        ) {
            Text("Thêm ảnh")
        }
        .onChange(of: selection) { _, item in
            guard let item else { return }
            // A real coordinator owns context, cancellation and persistence.
            coordinator.acceptSelection(item)
        }
    }
}
```

Đoạn này minh họa selection binding trên API phù hợp deployment target,
chưa triển khai hủy picker/request, reset selection hay persistence đầy đủ.
Một app thật phải tạo request context trước interaction,
không tạo request mới sau callback rồi mất khả năng xác định owner lúc mở picker.
Selection `nil` và hủy UI cần adapter contract rõ, không coi mọi nil là decoder failure.

### 8.1. File representation cho input lớn

Với ảnh lớn, ưu tiên luồng file/stream có giới hạn theo adapter,
tránh tải cả compressed bytes rồi decode full-size nhiều bản đồng thời.
File URL provider cung cấp có lifetime theo API;
copy vào app directory trong scope hợp lệ trước khi giữ reference lâu dài.
Không lưu URL tạm như attachment path bền vững của note.

```text
load selected representation
  -> temporary provider file in valid callback/transfer scope
  -> bounded copy to request staging root
  -> validate type, byte count and image dimensions
  -> normalize/downsample into prepared asset
  -> return small descriptor to coordinator
```

Custom Transferable/FileRepresentation và security/file access details
phải theo API của deployment target thực tế.
Không dùng `Data(contentsOf:)` trên main actor cho một file không giới hạn.
Các bước blocking I/O/decoding chạy trên worker phù hợp;
UI publication và state guard chạy theo isolation policy nhất quán.

### 8.2. Downsample trước khi tạo preview lớn

Image I/O hỗ trợ tạo thumbnail từ image source với giới hạn kích thước pixels.
Cần đặt options theo contract, gồm transform orientation và target dimension,
rồi kiểm output hợp lệ thay vì giữ một full-resolution UIImage trong toàn pipeline.
Xem [Apple — kCGImageSourceThumbnailMaxPixelSize](https://developer.apple.com/documentation/imageio/kcgimagesourcethumbnailmaxpixelsize).

```swift
func makeThumbnail(sourceURL: URL, maxPixel: Int) -> CGImage? {
    guard maxPixel > 0 else { return nil }
    guard let source = CGImageSourceCreateWithURL(
        sourceURL as CFURL,
        [kCGImageSourceShouldCache: false] as CFDictionary
    ) else { return nil }

    let options: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixel
    ]
    return CGImageSourceCreateThumbnailAtIndex(
        source, 0, options as CFDictionary
    )
}
```

Helper chưa thực hiện JPEG output, color conversion, alpha flatten,
metadata allowlist, cancellation hay bytes/pixel validation.
Không dùng snippet này để tuyên bố C04 PASS.
Gọi helper trên worker phù hợp và kiểm peak memory trên thiết bị hỗ trợ;
khả năng downsample không có nghĩa mọi decoder/path đều dùng ít bộ nhớ như nhau.

### 8.3. Cancellation và MainActor

Task bị cancel không bảo đảm provider/codec lập tức dừng mọi công việc.
Sau mỗi async boundary, kiểm task/request/session trước khi publish hoặc commit.
Nếu một worker đã tạo asset nhưng result stale,
cleanup tài nguyên của request đó sau reference check.
Không đặt toàn bộ importer vào MainActor chỉ để tránh race UI.

```text
receive result -> hop to coordinator isolation
  -> compare request/session identity
  -> if stale: abandon uncommitted descriptor
  -> if active: transition PREPARED then render preview
```

iOS scene background/foreground là tín hiệu lifecycle, không tự là user cancel.
Nếu process bị terminate, task trong memory không tiếp tục sống;
lần mở sau đọc request ledger và reconcile file/reference.
Không hứa một loading task sẽ hoàn tất trong background nếu OS không cho thời gian chạy.

## 9. Flutter boundary: điều phối chung, tài nguyên theo platform

F sử dụng typed contract cho native image service thay vì truyền tùy tiện Map ở mọi nơi.
Có thể dùng code generation như Pigeon hoặc một lớp binding được review,
nhưng protocol phải có version và failure semantics ổn định.
Không tự coi generated types là bằng chứng nghiệp vụ đúng.

Flutter platform channels truyền message bất đồng bộ giữa Dart và host.
Thread/isolate rules và Task Queue support phụ thuộc hướng gọi, API và platform,
nên host I/O/codec không được chạy nặng trên main thread chỉ vì call trả Future.
Xem [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels).

```dart
// Domain-facing contract; illustrative, not generated bindings.
abstract interface class PhotoHost {
  Future<PickReply> beginPick(RequestContext context);
  Future<PreparedAsset> prepare(RequestContext context, PickToken token);
  Future<CommitReceipt> commit(RequestContext context, AssetToken asset);
  Future<void> abandon(RequestContext context, AssetToken? asset);
  Future<RecoveryReply> reconcile(RequestContext context);
}

final class PreparedAsset {
  final String assetToken;
  final String previewToken;
  final int width;
  final int height;
  final int encodedBytes;
  final int contractRevision;

  const PreparedAsset({
    required this.assetToken,
    required this.previewToken,
    required this.width,
    required this.height,
    required this.encodedBytes,
    required this.contractRevision,
  });
}
```

Types `PickReply`, `RequestContext` và tokens cần schema đầy đủ trong project.
Token ở đây là capability/opaque reference do host registry kiểm,
không phải một absolute path do Dart tùy ý cung cấp để host mở file.
Host vẫn validate owner/request/note tại commit,
không tin một descriptor từ UI để bỏ qua access check.

### 9.1. Không gửi ảnh lớn qua channel nhiều lần

Truyền byte buffers có thể tạo allocation/copy/codec overhead tùy path.
Thí nghiệm F dùng descriptor nhỏ và app-owned preview resource theo platform adapter,
không gửi full-resolution RGBA qua channel cho mỗi progress event.
Nếu candidate khác chọn bytes transport, đo riêng serialized bytes và peak memory,
không gán mọi chênh lệch của cách đóng gói ấy cho Flutter nói chung.

Preview token được resolve theo contract để Flutter đọc asset đã chuẩn bị,
với scope/lifetime và cleanup coordination rõ.
Không trả source URI Android rồi giả Dart có thể xử lý nó như file path iOS.
Không dùng path người dùng nhập để vượt trusted root.

### 9.2. Guard trong Dart coordinator

```dart
Future<void> prepareSelection(PickToken token) async {
  final captured = activeContext;
  if (captured == null) return;
  state = PhotoState.importing(captured.requestId);
  notifyListeners();

  PreparedAsset? prepared;
  try {
    prepared = await host.prepare(captured, token);
    if (!isCurrent(captured)) {
      await host.abandon(captured, AssetToken(prepared.assetToken));
      return;
    }
    state = PhotoState.prepared(captured, prepared);
    notifyListeners();
  } on PhotoFailure catch (failure) {
    if (!isCurrent(captured)) return;
    state = PhotoState.failed(captured.requestId, failure.category);
    notifyListeners();
  }
}
```

Đây là skeleton; production code cần generic error boundary,
cancellation, disposal, cleanup failure và ledger persistence.
`isCurrent` kiểm request/session/target/phase, không chỉ `mounted` của một widget.
`mounted` tránh cập nhật widget đã dispose nhưng không bảo vệ owner isolation ở host.
Không gọi abandon asset đã commit khi callback receipt đến muộn.

### 9.3. Double completion và missing reply

Host callback phải hoàn tất một request reply theo contract đúng một lần.
Nếu engine detach/activity recreate, pending call có thể không còn UI receiver;
request ledger và reconcile API phải giúp lần sau biết outcome.
Timeout ở Dart không chứng minh host đã dừng commit;
retry cần cùng request ID để nhận prior receipt thay vì tạo link mới.

Error categories typed gồm `CANCELLED`, `SOURCE_UNAVAILABLE`, `LIMIT_EXCEEDED`,
`UNSUPPORTED_REPRESENTATION`, `DECODE_FAILED`, `STORAGE_FULL`,
`STALE_CONTEXT`, `TARGET_UNAVAILABLE`, `INTERNAL_FAILURE`.
Không gửi raw exception text/absolute source path vào UI hoặc telemetry.
Giữ category ổn định, diagnostics có redaction và evidence synthetic khi điều tra.

## 10. Preview là một phần workload cần kiểm soát

File prepared giống nhau chưa bảo đảm preview UI có cùng chi phí.
N/F cần cùng kích thước hiển thị, scale policy, placeholder và cache state,
đồng thời tránh một bên decode thumbnail còn bên kia full-size original.
Không gọi sự khác biệt workload đó là rendering overhead thuần framework.

| Điều kiện preview | Quy ước FP-1 |
|---|---|
| Logical display box | Cùng kích thước hiển thị theo device fixture |
| Image content | Cùng normalized asset contract, orientation và nền alpha |
| Decode target | Đủ cho preview box theo device scale, không full original vô cớ |
| Cache cold test | Xóa đúng cache feature theo protocol trước mỗi lượt |
| Cache warm test | Giữ cache theo sequence đã định, báo riêng |
| Animation | Cùng duration/interaction contract hoặc không dùng ở microbenchmark |
| Ready marker | Ảnh đúng request đã render theo hook, không chỉ file tồn tại |

### 10.1. Budget bộ nhớ có cơ chế phía sau

Ảnh compressed 4 MiB không đồng nghĩa bitmap chỉ dùng 4 MiB.
Một buffer 4.000 × 3.000 pixels với 4 bytes/pixel cần khoảng **48.000.000 bytes**,
tức **45,78 MiB**, trước các copies, encoder buffers hoặc GPU resources khác.
Nếu giữ source bitmap, normalized bitmap và channel bytes đồng thời,
peak có thể lớn hơn nhiều dù file output nhỏ.

Không cộng mọi logical buffer size rồi khẳng định đó là PSS thực tế;
allocator sharing, decoder representation và đo process có semantics riêng.
Phép tính giúp đặt hypothesis, còn profiler/trace kiểm allocation thực.
Android PSS và iOS physical footprint được báo riêng trong bài.

### 10.2. Preview-ready cần identity

Nếu người dùng chọn A rồi nhanh chóng chọn B,
image widget có thể còn hiển thị A trong một frame khi B bắt đầu load.
Marker của B chỉ được fire sau khi output B được render trong đúng target view.
Không fire khi `setState`/state publication vừa được gọi,
vì điều đó chỉ đo scheduling, không chứng minh frame chứa ảnh B đã hiện.

Với automated measurement, dùng test hook/renderer callback có semantics rõ,
đối chiếu bằng screenshot/hash logic ở môi trường synthetic khi cần.
Giữ instrumentation tương đương và ghi overhead.
Không dựa vào text “Đã xong” được set trước decode để làm oracle preview latency.

## 11. Đo theo phase để tránh quy sai nguyên nhân

Feature end-to-end gồm thời gian do người dùng, system picker/provider,
application service, bridge/coordinator và renderer đóng góp.
Một số pha có thể chồng lấn; không cộng medians các pha rồi coi đó là median tổng.
Ghi timestamps/run identity để phân tích critical path trên từng lượt.

| Marker | Điểm bắt đầu/kết thúc | Tác dụng |
|---|---|---|
| T0 — OPEN_ACCEPTED | App nhận action mở picker | Đo app phản ứng với action |
| T1 — PICKER_VISIBLE | Picker thực sự có thể tương tác theo test hook/tool | Tách presentation khỏi user dwell |
| T2 — SELECTION_ACCEPTED | Host nhận kết quả chọn hợp lệ | Bắt đầu application import path |
| T3 — SOURCE_READY | Representation đọc được trong scope hợp lệ | Tách provider/cloud wait khi quan sát được |
| T4 — NORMALIZED_READY | Output theo FP-1 chuẩn bị xong | Đo I/O/normalization service |
| T5 — PREVIEW_READY | UI đúng request hiển thị ảnh và thao tác được | Kết thúc preview latency |
| T6 — CONFIRM_ACCEPTED | App nhận xác nhận gắn ảnh | Bắt đầu commit path |
| T7 — DURABLE_ACK | Link/receipt bền được xác minh | Kết thúc commit latency |

**Preview latency C06 = T5 − T2** cho local representation fixture.
**Commit latency C07 = T7 − T6**.
**Picker dwell = T2 − T1** có thể chứa thời gian người dùng lựa chọn,
nên không dùng để xếp hạng runtime khi thao tác người dùng không được kiểm soát.
Nếu T3 không quan sát được đáng tin, báo phase unavailable thay vì bịa timing.

### 11.1. Một trace minh họa cùng đơn vị clock

```text
RUN-DEMO-01 / Android N / local input
T2  selection accepted       0 ms
T3  representation ready    35 ms
T4  normalized ready       430 ms
T5  preview ready          520 ms
T6  confirm accepted      5000 ms
T7  durable ack           5120 ms

Preview = 520 - 0 = 520 ms
Commit  = 5120 - 5000 = 120 ms
User dwell between preview and confirm = 4480 ms, not compute overhead
```

Các số này là trace tổng hợp có arithmetic tự chứa, không phải output Perfetto.
Không trừ timestamp wall clock của Dart khỏi monotonic clock host rồi gọi đó là bridge cost.
Mỗi duration phải dùng clock domain phù hợp; cross-boundary markers cần correlation/alignment
hoặc đo round-trip tại cùng một phía với giới hạn diễn giải rõ.

### 11.2. Channel round-trip không bằng toàn bộ interop cost

Một echo call descriptor nhỏ đo codec/scheduling trong setup cụ thể,
không đại diện ảnh lớn, UI publication hoặc native service lifecycle.
Ngược lại, total feature delta không thể quy hết cho channel khi renderer/cache khác.
Thu cả channel payload size, service phase timings và UI traces,
rồi thay đổi một yếu tố trong nhánh tối ưu có kiểm soát.

### 11.3. Android trace và Macrobenchmark

Android có TraceSectionMetric cho named trace regions và công cụ trace để điều tra.
Async work cần marker begin/end tương ứng request,
không dùng synchronous section kéo qua coroutine suspension tùy tiện.
Pin AndroidX version và ghi output aggregation mode khi áp dụng.
Xem [Android — Capture Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics).

```kotlin
// Conceptual instrumentation wrapper; project integration is required.
val cookie = requestTraceCookie(context.requestId)
Trace.beginAsyncSection("FP1_IMPORT_TO_PREVIEW", cookie)
try {
    val prepared = imageService.prepare(context, source)
    coordinator.publishPreparedIfCurrent(context, prepared)
    // The actual end marker belongs to the verified preview-ready hook.
} catch (error: Throwable) {
    coordinator.recordTerminalCategory(context, error)
    Trace.endAsyncSection("FP1_IMPORT_TO_PREVIEW", cookie)
    throw error
}
```

Snippet cố ý không gọi end ở success của service vì preview còn chưa render.
Project thật phải kết thúc đúng một lần ở UI-ready/cancel/error,
đồng thời ghi terminal kind để failed/cancelled durations không lẫn success latency.
Kiểm missing/unmatched regions; một metric không có output không được hiểu là 0 ms.

### 11.4. iOS signposts và XCTest

XCTOSSignpostMetric đo region giữa begin/end signpost có tên/subsystem/category phù hợp.
Không có cặp matching thì metric không cung cấp kết quả tương ứng.
Xem [Apple — XCTOSSignpostMetric](https://developer.apple.com/documentation/xctest/xctossignpostmetric).

```swift
// Test outline for a project that emits the matching signpost region.
let metric = XCTOSSignpostMetric(
    subsystem: "example.fieldlog",
    category: "PhotoFeature",
    name: "ImportToPreview"
)
measure(metrics: [metric]) {
    // Drive a prepared local fixture through the UI/test seam.
    // Assert preview identity and ready marker before the iteration ends.
}
```

Outline chưa có app launch/reset hooks, fixtures hay UI automation.
Không đổi signpost boundary giữa N/F vì một path khó instrument hơn.
Nếu system picker automation không ổn định, tách service seam benchmark khỏi device UI tests,
ghi rõ seam không kiểm UI hệ thống và vẫn giữ end-to-end checks riêng.

## 12. Thiết kế thử nghiệm có thể tái lập

Bốn device codes dưới đây là **fixture classes**, không phải thiết bị đã được sử dụng.
Dự án thật chọn model/OS cụ thể theo audience và supported range,
ghi stable lab identity được quản lý, refresh rate và thermal condition.
Không lấy emulator speed làm performance conclusion cho điện thoại thật.

| Code | Platform scope | Vai trò | Cặp so |
|---|---|---|---|
| A-small | Android tài nguyên thấp, OS supported | C06/C08 budget chịu áp lực | N vs F trên cùng máy |
| A-main | Android phổ biến, OS supported mới hơn | Regression/compatibility | N vs F trên cùng máy |
| I-base | iOS thiết bị cũ còn hỗ trợ | Memory/loading/accessibility | N vs F trên cùng máy |
| I-main | iOS thiết bị mới trong audience | New OS/provider paths | N vs F trên cùng máy |

Mỗi cặp giữ OS build, refresh rate, brightness, charging state,
locale/font scale, source library fixture, target note/account và service revision.
Ghi thermal state trước/sau, background interference và exclusion reason.
Không hạ resolution fixture của F để giúp memory đạt budget.

### 12.1. Build và mức tối ưu

N dùng cấu hình release-like có instrumentation được mô tả.
F dùng profile cho trace và release verification cho trải nghiệm phân phối dự kiến.
Flutter khuyến nghị phân tích performance trên thiết bị thật ở profile mode,
đặc biệt thiết bị yếu trong audience; debug overhead có thể làm phép so sai.
Xem [Flutter — Performance profiling](https://docs.flutter.dev/perf/ui-performance).

Không so một candidate bật verbose logs/profiler allocations nặng với candidate còn lại không bật.
Cố định tuning budget cho cả hai: ví dụ cùng số giờ điều tra theo protocol,
đồng thời ghi công việc đã thực hiện. “Chưa tối ưu” không được dùng như lý do
để bỏ số xấu khỏi báo cáo, nhưng có thể dẫn đến vòng tối ưu/retest mới.

### 12.2. Thứ tự và reset

Protocol pilot có **20 cặp local-import trials** trên A-small,
10 cặp chạy N→F, 10 cặp F→N, đổi thứ tự đã đăng ký.
Mỗi lượt reset note target, request ledger chưa commit và cache theo mode cold/warm.
Không xóa dữ liệu toàn app giữa một bên nhưng giữ cache đã decode của bên kia.

User dwell trong picker được tách khỏi latency C06.
Một fixture seam có thể chọn input xác định để giảm sai số automation,
nhưng phải ghi đó là service/application path benchmark;
kiểm picker UI thật/cancel/lifecycle được thực hiện ở suite khác.
Không lặng lẽ dùng seam ở F nhưng bấm picker thật ở N.

### 12.3. Exclusions và failures

Một run có OS update hoặc fixture hash sai là INVALID theo rule chốt trước.
Một run OOM hoặc decode fail do candidate xử lý ảnh kém là failure cần giữ,
không xóa nó khỏi mẫu chỉ vì không có latency success.
Báo số success samples dùng tính latency và số failure/cancel/invalid riêng.
Không cho candidate fail nhiều nhưng chỉ còn vài lượt nhanh nhất thắng latency.

### 12.4. Unit của sample

20 runs trên một điện thoại không phải 20 điện thoại độc lập.
20 thao tác của một tester không phải 20 người dùng.
Frame observations trong cùng một run có dependence theo workload,
không tạo confidence cao bằng cách gọi 10.000 frames là 10.000 independent users.
Báo replication level và giới hạn pilot trước khi tổng quát hóa.

## 13. Dataset và oracle ảnh

FP-1 dùng ảnh synthetic hoặc ảnh có quyền sử dụng cho test,
không có EXIF vị trí thật hay mặt người không được phép đưa vào evidence.
Hash input nhận biết fixture bytes; metadata oracle kiểm output hợp đồng.
Mỗi file có expected dimensions, orientation, format, bytes và handling category.

| Fixture | Dữ kiện tổng hợp | Expected theo FP-1 |
|---|---|---|
| IMG-J12 | JPEG 4.000×3.000, local, 4 MiB, orientation thường | Output cạnh dài 1.600, preview đúng tỷ lệ |
| IMG-ROT | JPEG 3.000×4.000 có orientation xoay | Nội dung hiển thị đúng hướng sau normalize |
| IMG-ALPHA | PNG 1.200×800 có alpha, local | JPEG flatten nền trắng theo policy |
| IMG-META | JPEG có EXIF GPS/device synthetic | Output không giữ metadata ngoài allowlist |
| IMG-CLOUD | Placeholder cần provider tải representation | Loading/cancel/fail theo availability; không giả local |
| IMG-LARGE | Compressed source vượt 20 MiB | Reject bounded, không commit partial |
| IMG-PIXELS | Header khai >24 MP | Reject theo limit sau validation phù hợp |
| IMG-BROKEN | File truncated/corrupt | DECODE_FAILED, note cũ nguyên vẹn |
| IMG-WRONG | File đổi extension .jpg nhưng nội dung không hỗ trợ | Reject type/representation, không tin extension |
| IMG-SLOW | Provider đọc chậm theo test double | Progress/cancel và cleanup đúng |

### 13.1. Oracle không chỉ là screenshot

Screenshot chứng minh một frame nhìn như thế nào, không chứng minh file đã bền.
Đối chiếu descriptor, output dimensions, orientation test pattern,
metadata allowlist, file readback và owner-scoped attachment link.
Với JPEG lossy, dùng reference visual criteria/tolerance đã chốt,
không so bytes bằng nhau rồi fail một encoder hợp lệ.

### 13.2. Fixtures cho interruption

Tạo fault hooks sau request persist, giữa copy, sau normalize,
trước metadata transaction, sau commit và trước callback về UI.
Hooks chỉ có trong test infrastructure có kiểm soát,
không để production người dùng nhập một flag tùy ý gây kill/cleanup.
Mỗi fault case lưu before/after logical snapshots không chứa note thật.

Một test double source giúp ép lỗi ở byte offset xác định,
nhưng không thay device test cho grant, picker lifecycle hoặc storage behavior.
Test plan ghi tầng kiểm: pure reducer, host service, UI integration, real-device scenario.
Không gom mọi PASS từ một tầng thành chứng nhận cả feature.

## 14. Fixture timing thô: A-small local import

Bảng sau có **20 paired synthetic observations** cho IMG-J12,
đo C06 từ selection accepted đến preview-ready.
Giả định trong fixture mọi cặp dùng cùng device/OS/service/cache protocol,
không có actual trace hoặc actual binary. Số ms chỉ giúp học phép tính.
Không lấy số của bài vệ tinh làm số đo feature này.

| Cặp | N (ms) | F (ms) | F − N (ms) | Thứ tự giả định |
|---|---:|---:|---:|---|
| 01 | 500 | 560 | 60 | N→F |
| 02 | 520 | 580 | 60 | F→N |
| 03 | 510 | 565 | 55 | N→F |
| 04 | 530 | 590 | 60 | F→N |
| 05 | 515 | 575 | 60 | N→F |
| 06 | 525 | 585 | 60 | F→N |
| 07 | 505 | 570 | 65 | N→F |
| 08 | 540 | 600 | 60 | F→N |
| 09 | 535 | 595 | 60 | N→F |
| 10 | 545 | 610 | 65 | F→N |
| 11 | 520 | 580 | 60 | N→F |
| 12 | 530 | 590 | 60 | F→N |
| 13 | 510 | 575 | 65 | N→F |
| 14 | 550 | 615 | 65 | F→N |
| 15 | 525 | 585 | 60 | N→F |
| 16 | 535 | 600 | 65 | F→N |
| 17 | 515 | 580 | 65 | N→F |
| 18 | 560 | 630 | 70 | F→N |
| 19 | 540 | 605 | 65 | N→F |
| 20 | 530 | 595 | 65 | F→N |

### 14.1. Median và paired differences

N sorted: **500,505,510,510,515,515,520,520,525,525,
530,530,530,535,535,540,540,545,550,560**.
Median N = **(525+530)/2 = 527,5 ms**.
F sorted: **560,565,570,575,575,580,580,580,585,585,
590,590,595,595,600,600,605,610,615,630**.
Median F = **(585+590)/2 = 587,5 ms**.

Difference of medians là **60 ms**, tương đối N khoảng **11,37%**.
Paired differences gồm một giá trị 55, mười giá trị 60,
tám giá trị 65 và một giá trị 70 ms.
Median paired difference **60 ms**; tổng **1.245 ms**,
mean paired difference **1.245/20 = 62,25 ms**.
Sự bằng nhau giữa median difference và difference of medians ở đây không là định luật chung.

Cả N/F đạt C06 ≤650 ms trong fixture: margins lần lượt **122,5 ms** và **62,5 ms**.
F chậm hơn mức điều tra 50 ms của protocol nên cần trace giải thích,
nhưng không được nói “F fail C06” khi median của nó vẫn dưới budget.
Budget tuyệt đối và delta đáng điều tra là hai criteria khác nhau.

### 14.2. Tail với mẫu nhỏ

Nếu dùng nearest-rank trên đúng 20 samples, vị trí p95 là `ceil(0,95×20)=19`:
N là **550 ms**, F là **615 ms** trong bảng này.
Đây là sample quantiles của fixture, không phải production p95 ổn định.
Chỉ một run khác có thể làm thứ hạng tail thay đổi đáng kể.
Cần thêm runs/devices và phương pháp uncertainty phù hợp trước quyết định dựa vào tail.

Không ghép mỗi N nhanh nhất với F chậm nhất để làm delta lớn hơn.
Paired comparison giữ cùng điều kiện; invalid pair cần xử lý theo rule đã chốt.
Không loại những cặp F chậm nhất chỉ vì khác median nhiều hơn mong đợi.
Bảng raw phải còn đủ để người khác tính lại mọi summary.

## 15. Fixture tổng hợp theo phase và nền tảng

Các bảng mục 15 là **SYNTHETIC_AGGREGATE**, không có raw device traces đi kèm.
Chỉ preview A-small có raw fixture ở mục 14; các hàng khác là dữ liệu minh họa riêng.
Không suy đã chạy đủ matrix hoặc dùng aggregate để khẳng định nguyên nhân chắc chắn.

### 15.1. Preview và commit medians

| Device | N preview (ms) | F preview (ms) | N commit (ms) | F commit (ms) |
|---|---:|---:|---:|---:|
| A-small | 527,5 | 587,5 | 118 | 132 |
| A-main | 330 | 355 | 75 | 83 |
| I-base | 410 | 440 | 96 | 108 |
| I-main | 270 | 290 | 65 | 73 |

A-small C07: N118/F132 đều ≤180 ms, margin **62/48 ms**.
A-main preview delta **25 ms**, I-base **30 ms**, I-main **20 ms**.
Không cộng bốn device medians rồi gọi đó là “feature trung bình mọi người dùng”.
Cần audience weights và comparable measurement semantics nếu muốn summary khác,
đồng thời vẫn giữ per-device gates để không che cohort yếu.

### 15.2. Bóc phase trên một run minh họa

```text
RUN-PHASE-DEMO / A-small / IMG-J12 / same service revision
                         N        F
Representation wait     35       35 ms
Service normalize      395      395 ms
Post-service to ready   90      150 ms
Total this run         520      580 ms
```

Trong **run tổng hợp này**, chênh 60 ms nằm sau native service,
nhưng chưa biết bao nhiêu do channel, coordinator scheduling, decode cache hoặc renderer.
Không gọi cả 60 ms là bridge cost.
Cần trace thêm markers ở host reply, Dart receive, state publication và frame ready,
đồng thời kiểm clock alignment hoặc round-trip tại một clock domain.

Tổng các phase của một run có thể cộng nếu chúng không chồng lấn và chung boundary.
Không cộng median 395 của một tập run với median 150 tập khác
rồi ép bằng median tổng 587,5.
Nếu service/copy/preview decode pipeline chồng lấn, dùng critical path thay vì tổng thời gian CPU.

### 15.3. Memory theo OS, baseline và increment

| Device/metric | N idle baseline | N peak feature | N increment | F idle baseline | F peak feature | F increment |
|---|---:|---:|---:|---:|---:|---:|
| A-small Android PSS | 90 MiB | 124 MiB | 34 MiB | 112 MiB | 152 MiB | 40 MiB |
| A-main Android PSS | 108 MiB | 140 MiB | 32 MiB | 130 MiB | 167 MiB | 37 MiB |
| I-base physical footprint | 82 MiB | 113 MiB | 31 MiB | 101 MiB | 137 MiB | 36 MiB |
| I-main physical footprint | 96 MiB | 125 MiB | 29 MiB | 114 MiB | 148 MiB | 34 MiB |

A-small C08 dùng **incremental peak PSS**: N34/F40 đều ≤45 MiB.
Total peak F152 cao hơn N124 **28 MiB**,
nhưng feature increment chỉ chênh **6 MiB** vì idle baselines khác.
Cả hai số hữu ích; không chọn increment để giấu total process pressure,
không chọn total delta để nói feature tự gây thêm toàn bộ 28 MiB.

Baseline/peak phải cùng measurement process scope và sampling policy.
Nếu sampling thưa bỏ lỡ spike, ghi limitation và tăng độ phân giải trong investigation phù hợp.
Không lấy Android PSS trừ iOS footprint như hai metric đồng nhất.
Không suy MiB thành phần trăm pin hoặc crash probability khi chưa có evidence.

### 15.4. UI responsiveness trong application-controlled window

Giả định mỗi candidate/device có 2.000 frame observations trong script preview,
ở cùng 60 Hz; chỉ app window được gắn scope, không trộn system picker process.

| Device | N missed deadlines /2.000 | F missed /2.000 | N fraction | F fraction |
|---|---:|---:|---:|---:|
| A-small | 18 | 26 | 0,90% | 1,30% |
| A-main | 8 | 12 | 0,40% | 0,60% |
| I-base | 10 | 14 | 0,50% | 0,70% |
| I-main | 6 | 8 | 0,30% | 0,40% |

A-small delta **0,40 điểm phần trăm**, chưa tự là một critical hang.
Đọc frame distributions, duration of stalls và task impact;
một burst dài lúc Confirm có thể đáng chú ý hơn nhiều misses rải rác.
Không dùng nominal 60 FPS làm bằng chứng tất cả frame đều đúng deadline.
Nếu refresh rate khác 60 Hz, frame budget và protocol phải ghi lại.

## 16. Fixture correctness: hai revision của F

Mục này dùng một tập **24 mandatory scenario outcomes/candidate** giả định,
độc lập với ma trận test designs ở mục 22.
N-v1 và F-v1 cùng hợp đồng chức năng nhưng một implementation có bug race;
đó là kết quả thực thi giả định, không phải một tính năng bị bỏ khỏi scope.
Nếu candidate cố ý không implement owner guard, phải ghi parity gap trước benchmark.

| Candidate | Planned | PASS | FAIL | BLOCKED | NOT_RUN | Executed |
|---|---:|---:|---:|---:|---:|---:|
| N-v1 | 24 | 24 | 0 | 0 | 0 | 24 |
| F-v1 | 24 | 22 | 1 | 1 | 0 | 23 |
| F-v2 — nhánh sửa giả định | 24 | 24 | 0 | 0 | 0 | 24 |

F-v1 FAIL ở **late callback sau account switch**: prepared result của ACCOUNT-A
được publish vào preview của ACCOUNT-B vì Dart chỉ kiểm widget mounted.
Host commit đã chặn sai owner nên fixture không có link sai account được tạo,
nhưng việc hiển thị ảnh A cho B vẫn vi phạm C02 và là critical owner leak.
Không hạ severity vì “chỉ preview, chưa lưu”.

F-v1 BLOCKED ở VoiceOver chữ lớn trên I-base do chưa có môi trường chạy hợp lệ.
Không gán PASS dựa trên semantics tree ở desktop hoặc screenshot.
Coverage F-v1 **23/24 ≈95,83%**, pass among executed **22/23 ≈95,65%**,
pass among planned **22/24 ≈91,67%**; cả C02 FAIL và C05 unresolved chặn chấp nhận.
Một tỷ lệ trên 95% không bù critical gate.

### 16.1. F-v2 sửa gì và bằng chứng nào cần làm lại?

Nhánh F-v2 giả định thêm guard request/session/target trên progress/result/error,
host API từ chối context stale và cleanup chỉ asset uncommitted đúng request.
Revision mới cần rerun race/cancel/retry/process-death,
kiểm privacy của stale resources và screen-reader task trong scope.
Không chỉ thêm một `if (mounted)` rồi sửa report cũ thành PASS.

Bảng F-v2 24/24 PASS là **HYPOTHETICAL_RESULT** để học quyết định sau sửa,
không phải test đã chạy ở đây.
Performance tables ở mục 14–15 thuộc N-v1/F-v1 theo fixture,
không tự gán nguyên xi cho F-v2 sau khi code đổi.
F-v2 cần measurement run mới trước khi kết luận C06/C07/C08 vẫn đạt.

### 16.2. Tách mô tả bug và kết luận framework

Kết luận đúng: **F-v1 coordinator hiện có stale-result bug**.
Kết luận sai: “Flutter không bảo vệ được account isolation”.
N cũng có thể mắc race nếu native coordinator thiếu guard.
Contract tests và host authorization áp cùng invariant cho cả hai,
không đặt expected rằng một framework luôn được ưu tiên.

## 17. Tám kịch bản gián đoạn cần giải thích được

Các nhánh dưới đây độc lập, không cộng failure counts vào fixture correctness.
Mỗi nhánh đòi before/after oracle và tài nguyên được giữ/dọn rõ ràng.
Một screenshot UI ổn sau restart chưa đủ nếu file rác tăng hoặc attachment cũ bị đổi.

### 17.1. Hủy picker trước khi chọn

ACCOUNT-A mở picker rồi Back/Cancel.
Expected: request CANCELLED, note/link cũ không đổi, không tạo file chuẩn hóa mới.
UI quay về trạng thái có thể mở picker tiếp; không hiển thị lỗi quyền ảnh.
Nếu adapter trả null, mapping phải phân biệt cancellation với malformed callback.

Test sau đó mở lại picker và chọn IMG-J12.
Request mới có ID/generation mới, không tái sử dụng pending completer cũ.
Một cancellation terminal chỉ áp request cũ;
không được đến muộn rồi xóa loading state của request mới.

### 17.2. Cloud asset không tải được

Người dùng chọn IMG-CLOUD nhưng provider không có representation local và mạng mất.
Expected: loading có thể hủy, category source unavailable khi API báo lỗi,
không có committed link hoặc “preview thành công” với ảnh placeholder.
Không đòi feature offline phải tự tạo ảnh không có sẵn trên thiết bị.

Báo thời gian chờ provider riêng khỏi local normalization khi có phase evidence.
Cả N/F cần cùng provider state/fixture; cache cloud đã tải ở một bên làm phép so sai.
Nếu không kiểm soát được cloud cache, ghi scenario exploratory,
không trộn vào 20 paired local trials.

### 17.3. Chọn A rồi B, callback A về sau

Request-A đang normalize; người dùng chọn lại thành request-B.
Expected: chỉ B có quyền publish preview và Confirm.
Khi A hoàn tất, abandon A nếu chưa commit và không xóa file của B.
UI progress/error của A cũng bị ignore theo guard, không chỉ success callback.

Test source delays cố định để ép thứ tự B hoàn tất trước A.
Oracle kiểm preview identity bằng pattern synthetic và active request ID,
không chỉ kiểm có bất kỳ ảnh nào hiện.
Sau cleanup, asset B còn đọc được; A không còn unreferenced file quá retention policy.

### 17.4. Account switch trong lúc import

Request của ACCOUNT-A mở ở NOTE-A1; trước khi import xong, logout rồi login ACCOUNT-B.
Expected: không hiển thị ảnh A ở UI B, không commit vào note B,
không dùng lại source handle dưới một context được tạo lại sai owner.
Host service kiểm commit authorization độc lập với Dart/native UI guard.

Nếu policy cho giữ prepared request của A để dùng sau login lại,
asset nằm trong owner scope A và không được list/resolve bởi B.
Nếu policy abandon khi logout, cleanup idempotent và không đụng committed assets của A.
Bài không cho tự chuyển ownership asset vì tài khoản hiện tại thay đổi.

### 17.5. Process chết giữa copy

Copy được một phần staging rồi process bị terminate theo fault hook test.
Expected sau relaunch: ledger cho biết COPYING chưa hoàn tất,
không có attachment link trỏ file partial, note cũ nguyên vẹn.
Reconciliation xóa partial hoặc cho retry khi source còn hợp lệ theo policy.

Không dùng file existence làm dấu hiệu prepared: partial file cũng tồn tại.
Cần completion marker/descriptor được ghi theo protocol sau validation.
Không cập nhật phase PREPARED trước khi normalization/output verification hoàn tất.
Test nhiều điểm cut, không chỉ một vị trí thuận lợi cuối loop.

### 17.6. Process chết sau commit, trước UI callback

Metadata transaction đã commit receipt/link; process chết trước khi UI nhận acknowledgement.
Expected: relaunch đọc receipt, thấy một attachment đúng owner/note,
không yêu cầu người dùng confirm lại để tạo link thứ hai.
Nếu UI retry cùng request ID, service trả prior receipt.

Đây là lý do timeout/callback failure không đồng nghĩa business failure.
Báo UI “đang xác minh kết quả” khi outcome chưa rõ theo policy,
không tự xóa final asset để “rollback” sau khi link đã bền.
Cleanup chỉ chạy sau reference/receipt reconciliation.

### 17.7. Storage đầy trong normalization

Input đọc được nhưng output không ghi hoàn tất do quota/storage pressure.
Expected: STORAGE_FULL, không báo success, note/link cũ không đổi,
partial output được dọn hoặc quarantine theo recovery policy.
Có thông điệp có thể hành động mà không bảo người dùng xóa app.

Đo memory/latency của success path không được bỏ failure scenario này.
Test double IOException kiểm service logic; device storage-pressure scenario
kiểm behavior thực và giới hạn môi trường lab.
Không tạo áp lực storage trên dữ liệu người dùng thật để chạy bài học.

### 17.8. Background rồi foreground giữa preview

App background lúc PREVIEW_READY, sau đó foreground.
Nếu process còn sống, state/asset identity vẫn đúng và Confirm còn có access check.
Nếu process chết, recovery đọc ledger rồi kiểm prepared file trước khi hiện preview.
Không coi foreground như một selection mới hoặc tự commit để tránh “mất bước”.

F cần xét engine lifecycle và host pending calls;
N cần xét Activity/scene/view lifecycle tương ứng.
Cả hai có cùng expected user outcome dù cơ chế khôi phục khác nhau.
Đó là behavioral equivalence, không phải yêu cầu code giống nhau.

## 18. Effort cho cùng một feature và một change request

Effort đo bằng **person-hours** theo cùng quy ước: triển khai, review,
rework, integration và verification được tính trong work package.
Các giá trị dưới đây là estimate tổng hợp, chưa phải timesheet thật.
Không suy calendar duration bằng cách chia tổng cho số người khi dependency không song song được.

### 18.1. Baseline effort với service đã có sẵn

Giả định tổ chức đã có Android/iOS image services đúng FP-1 cho cả N/F.
Chi phí làm mới/kiểm lại service được tính cùng cách ở hai phương án,
không tự coi phần native của F là công việc “ngoài feature”.

| Work package | N person-hours | F person-hours |
|---|---:|---:|
| Coordinator/state/lifecycle | 20 | 14 |
| UI/preview/accessibility | 18 | 12 |
| Native service integration hoặc channel binding | 6 | 14 |
| Contract/integration/device tests | 16 | 18 |
| Build packaging/evidence documentation | 6 | 8 |
| Tổng baseline | 66 | 66 |

F giảm coordinator/UI **12 giờ** (38 xuống26),
nhưng integration/test/packaging tăng **12 giờ** (28 lên40).
Tổng cùng **66 giờ** trong fixture, không thể kết luận F tiết kiệm 31,58% toàn feature
chỉ vì slice coordinator/UI giảm 12/38.
Đó là giảm khoảng **31,58% trong slice cụ thể**, không phải total saving.

Nếu service chưa tồn tại, thêm WBS tạo service cho cả hai theo reuse thực tế.
Nếu F dùng plugin có sẵn còn N viết codec mới, phải ghi khác biệt và risk,
không gọi đó là phép so cùng service như thí nghiệm chính.
Effort estimate phụ thuộc kỹ năng đội, codebase hiện có và tiêu chuẩn review.

### 18.2. Chi phí sửa F-v1 không được biến mất

Nhánh độc lập giả định lỗi stale preview cần **8 giờ** fix/review
và **6 giờ** rerun verification theo scope, làm F total thành **80 giờ**.
Không gán N thêm cùng 14 giờ nếu N không có cùng issue trong dữ kiện,
nhưng cũng không suy N tương lai không thể có lifecycle bug.
Giữ baseline estimate và remediation effort thành hai dòng có provenance.

Nếu lỗi đã nằm trong risk reserve của estimate, không cộng hai lần.
Bài chọn baseline66 chưa gồm incident remediation14 để phép tính rõ.
Chênh F80−N66 = **14 giờ**, khoảng **21,21% cao hơn N** theo fixture này.
Đó không là bằng chứng mức chênh ngành hoặc chi phí mọi Flutter feature.

### 18.3. Change request CR-1

Sản phẩm giả định đổi cạnh dài output **1.600→2.048 pixels**,
giữ metadata policy, thêm progress percentage khi source có total bytes đáng tin.
Cả hai phải sửa service constants/contracts/fixtures,
kiểm memory, preview decode và output visual quality trên device matrix.
Không chỉ sửa một label UI rồi ghi feature đã hỗ trợ output mới.

| Hạng mục CR-1 | N estimate | F estimate | Evidence cần cập nhật |
|---|---:|---:|---|
| Service policy + fixture oracle | 6 h | 6 h | Dimensions/output/metadata tests |
| UI/progress presentation | 4 h | 3 h | Accessibility/unknown-total behavior |
| Binding/schema compatibility | 0 h | 3 h | Typed contract/old-host error handling |
| Device/performance regression | 8 h | 8 h | Memory/preview/commit measurements |
| Tổng CR-1 | 18 h | 20 h | Candidate/protocol revision mới |

Nếu source không biết total bytes, hiển thị indeterminate progress,
không chia bytesCopied cho 0 hoặc đoán 100% trước khi validation xong.
Progress100% của copy không có nghĩa normalization/commit đã hoàn tất.
Báo phase labels có ý nghĩa thay vì một percentage giả cho toàn pipeline.

### 18.4. Reuse có giới hạn và điểm dễ drift

Dart coordinator dùng chung giảm một chỗ cần thay state rule,
nhưng native services vẫn có hai platform implementations.
N có hai coordinators/UI nên cần contract tests giữ expected transitions tương đương.
F có binding schema/version và engine/host lifecycle surface cần bảo trì.
Không dùng số dòng code shared làm số đo effort trực tiếp.

## 19. Đọc kết quả theo tiêu chí đã định

Đánh hard gates trước, rồi product budgets, sau đó effort/maintenance.
Không cần weighted score cho một feature khi criterion đã đủ để phân loại.
Nếu muốn dùng điểm trong bài toàn dự án, gửi evidence và uncertainty sang ADR,
không tự ép mọi metric thành một “điểm native” hoặc “điểm Flutter”.

| Criterion | N-v1 trong fixture | F-v1 trong fixture | Kết luận hợp lệ |
|---|---|---|---|
| C01/C03/C04 | Giả định đạt trong 24-case fixture | Không nêu failure ở các ca tương ứng | Scope test có giới hạn, chưa actual evidence |
| C02 ownership | Không fail trong fixture | Critical stale preview leak | F-v1 không được chấp nhận |
| C05 accessibility | Fixture PASS | Một case BLOCKED | F-v1 thiếu evidence bắt buộc |
| C06 preview | Median527,5≤650 ms | Median587,5≤650 ms | Cả hai đạt budget trong timing fixture |
| C07 commit | 118≤180 ms A-small | 132≤180 ms A-small | Cả hai đạt aggregate budget giả định |
| C08 memory | Increment34≤45 MiB | Increment40≤45 MiB | Cả hai đạt, total pressure vẫn khác |
| C10 effort | Baseline66 h | Baseline66 h; remediation riêng14 h | Không có baseline saving tổng |
| C12 reproducibility | Raw synthetic timing tự tính được | Raw synthetic timing tự tính được | Chưa có real traces/builds để áp dụng thật |

### 19.1. Quyết định feature-level mẫu

> Với FP-1 và fixture hiện tại, N-v1 là reference implementation cho bước tích hợp tiếp;
> F-v1 cần sửa C02 và hoàn tất C05 trước chấp nhận. Timing F-v1 đạt budget tuyệt đối
> nhưng chậm hơn N 60 ms median trên A-small, cần điều tra phase sau service.
> F-v2 giả định sửa correctness chưa có performance evidence mới nên chưa được gán
> kết quả v1. Quyết định này chỉ áp feature gắn một ảnh theo contract FP-1.

Đây là kết luận học từ dữ kiện tổng hợp, không phải approval phát hành thật.
Không kết luận native luôn tốt hơn hoặc Flutter không phù hợp ứng dụng ảnh.
Nếu F-v2 đạt gates và budgets với evidence mới, F có thể được xem lại
cùng effort/maintenance/team fit trong scope tính năng.

### 19.2. Khi không có winner

Giả sử N/F đều đạt hard gates, delta không đáng kể và total effort nằm trong uncertainty,
kết luận “cả hai khả dụng cho FP-1; cần thêm evidence về maintenance” là hợp lệ.
Không bịa một điểm thập phân để buộc có winner.
Quyết định tiếp theo có thể là chọn phương án phù hợp codebase hiện có,
nhưng phải ghi lý do tổ chức ấy riêng khỏi benchmark performance.

## 20. Kế hoạch tối ưu có kiểm soát

Một kết quả chậm cần hypothesis và can thiệp có phạm vi,
không thay tất cả cache/codec/UI cùng lúc rồi quy cải thiện cho channel.
Mỗi nhánh tối ưu có candidate/run ID mới, giữ nguyên protocol hoặc ghi revision khi đổi.
Performance gain không được làm hỏng C01…C05.

### 20.1. Nhánh O1 — giảm duplicate decode

Hypothesis: F giữ preview full-size ở Dart path trong khi native service đã tạo thumbnail.
Can thiệp: dùng đúng prepared preview descriptor và decode target tương đương N.
Evidence: allocations/peak memory, renderer cache keys, preview identity,
20 paired runs mới và output oracle không đổi.
Không gọi O1 là “tối ưu Flutter engine” nếu thực tế chỉ sửa workload sai.

### 20.2. Nhánh O2 — descriptor thay bytes transport

Hypothesis: một candidate F2 truyền compressed bytes và copy buffers qua channel nhiều lần.
Can thiệp: API trả token nhỏ, host quản lý app-owned asset theo scope.
Evidence: message payload sizes, allocation trace, channel timing và lifecycle recovery.
So F2 trước/sau riêng; không thay số liệu F-v1 descriptor-based bằng số của F2.

### 20.3. Nhánh O3 — main-thread I/O

Hypothesis: một host handler mở file/decode trên main thread gây stall lúc preview.
Can thiệp: đưa blocking work sang executor/dispatcher phù hợp,
giữ UI callbacks theo platform isolation/thread rules.
Evidence: main-thread trace, frame timing, cancellation/account-switch races,
không chỉ một lần chạy latency nhanh hơn.

### 20.4. Nhánh O4 — encode output nhỏ hơn

Giảm cạnh dài hoặc quality có thể làm latency/memory đẹp hơn,
nhưng nếu đổi output contract thì đó là product trade-off,
không phải tối ưu giữ nguyên FP-1.
Cần protocol revision, visual-quality acceptance và rerun cả candidates.
Không để một bên xuất 800 px còn bên kia 1.600 px trong cùng bảng so.

### 20.5. Bảng theo dõi thí nghiệm

```text
Experiment: O1-DEMO
Hypothesis: duplicate preview decode increases F memory
Baseline candidate: F-v1
Treatment candidate: F-v1-O1
Changed variable: preview decode source/target only
Unchanged contract: FP-1-v1
Runs: NOT_RUN
Correctness retest: NOT_RUN
Latency/memory/frame evidence: NOT_AVAILABLE
Decision: INSUFFICIENT_EVIDENCE
```

Không điền expected gain như actual result.
Nếu treatment giảm memory nhưng tăng latency quá budget,
đánh trade-off theo criteria chốt trước, không chỉ chọn metric thắng.
Một negative result vẫn hữu ích khi nó loại hypothesis mà không phá lịch sử đo.

## 21. Hồ sơ feature để nhóm khác sử dụng

Feature packet nhỏ hơn release packet nhưng phải nối được provenance.
Người review cần biết source/service/binding revisions, fixture, markers,
known failures và scope chưa đo trước khi dùng kết quả vào kiến trúc hoặc release.
Không gửi một screenshot so ms mà thiếu context.

```yaml
schemaVersion: 1
isSynthetic: true
studyId: STUDY-FP1
featureContract: FP-1-v1
protocol: PROTOCOL-FP1-v1
question: "Native and Flutter wrappers for one offline photo attachment"
candidates:
  native:
    revision: N-v1
    androidBuild: TO_BE_CAPTURED
    iosBuild: TO_BE_CAPTURED
  flutter:
    revision: F-v1
    dartRevision: TO_BE_CAPTURED
    bindingRevision: BINDING-1
    androidBuild: TO_BE_CAPTURED
    iosBuild: TO_BE_CAPTURED
nativeServices:
  androidRevision: TO_BE_CAPTURED
  iosRevision: TO_BE_CAPTURED
  sharedWithinPlatform: true
fixtures:
  localPrimary: IMG-J12
  inputDigest: TO_BE_CALCULATED
measurements:
  previewBoundary: "selection accepted -> identity-verified preview ready"
  commitBoundary: "confirm accepted -> durable receipt"
  aSmallPairedTrials: 20
  rawTiming: SYNTHETIC_TABLE_IN_LESSON
  realTraceReferences: NOT_AVAILABLE
correctness:
  fixture: "N24pass; F22pass/1fail/1blocked of24"
  knownCritical: "F-v1 stale preview after account switch"
  actualRuns: NOT_RUN
conclusion:
  scope: FEATURE_ONLY
  realReleaseApproval: false
  nextAction: "Fix guards, verify accessibility, rerun affected measurements"
```

Placeholder làm packet thực tế INCOMPLETE, dù YAML parse được.
Có thể gửi bản thiết kế cho review phương pháp,
nhưng không đưa nó vào release gate như report đã chạy.
Bài 013 sẽ cần artifact/config/test evidence thực tế thay các nhãn synthetic này.

### 21.1. Mẫu run record

| Trường | Nội dung tối thiểu |
|---|---|
| Run identity | Study/candidate/platform/build/service/binding revisions |
| Device | Model/OS build/lab identity/refresh/thermal/charging |
| Input | Fixture ID/digest/provider local-cloud/cache policy |
| Target | Synthetic owner/note/request và reset method |
| Instrumentation | Tool/version/marker contract/clock domain |
| Outcomes | Success/cancel/failure/invalid, không chỉ timing success |
| Measurements | Raw timestamps/trace refs, memory scope, frame window |
| Exclusions | Rule ID và lý do thực tế, không xóa raw record |
| Verification | Output contract, durable readback, owner/link assertions |
| Limitations | Missing phase/sample/device/accessibility scope |

Một reviewer khác cần tính lại được 527,5/587,5 ms từ raw fixture,
và cần biết vì sao chưa được áp số ấy cho F-v2.
Đó là khả năng truy evidence, không phải yêu cầu báo cáo thật dài.
Giữ raw diagnostics ở nơi có quyền truy cập phù hợp, không đưa ảnh private vào slide.

## 22. Ma trận 48 ca kiểm thử feature comparison

Các mã **CMP-01…CMP-48** là thiết kế chưa thực thi, mặc định **NOT_RUN**.
Mỗi ca có candidate/platform/build, fixture, expected/actual,
run/evidence ID và owner khi chạy thật.
Test phát hiện setup sai có thể PASS về phương pháp nhưng phép so vẫn INVALID/BLOCKED.

### 22.1. Contract và thí nghiệm (CMP-01…CMP-12)

| Mã | Trigger/input | Oracle |
|---|---|---|
| CMP-01 | N/F cùng FP-1 nhưng F auto-commit sau chọn | Parity fail, sửa interaction contract |
| CMP-02 | N chuẩn hóa1.600px, F800px | Không so latency như cùng workload |
| CMP-03 | Native service revision khác nhau | Detect drift; xác minh lại candidate identity |
| CMP-04 | F Debug so N Release | Reject performance comparison |
| CMP-05 | Một bên cloud cache warm, một bên cold | Scenario không matched; đo lại/ghi limitation |
| CMP-06 | Thiếu fixture digest | Evidence incomplete, không chứng nhận reproducible |
| CMP-07 | 20 trials cùng một device | Báo replication đúng, không gọi20 devices |
| CMP-08 | User dwell được tính vào processing cost | Tách boundary, không quy cho runtime |
| CMP-09 | T5 fire tại state publication trước render | Marker invalid, cần identity-verified ready |
| CMP-10 | Trừ hai clock domains chưa align | Không nhận đó là bridge latency |
| CMP-11 | OOM run bị xóa để tính median success | Giữ failure count và loại kết luận thiên lệch |
| CMP-12 | F-v2 dùng lại raw timings F-v1 | Evidence EXPIRED/không đủ, cần run mới |

### 22.2. Source và output (CMP-13…CMP-24)

| Mã | Trigger/input | Oracle |
|---|---|---|
| CMP-13 | IMG-J12 local | Output đúng dimensions/tỷ lệ và durable readback |
| CMP-14 | IMG-ROT | Orientation đúng theo test pattern |
| CMP-15 | IMG-ALPHA | Flatten nền trắng đúng policy hai candidates |
| CMP-16 | IMG-META | EXIF ngoài allowlist không còn ở output/log |
| CMP-17 | IMG-LARGE unknown-size stream | Dừng bounded khi vượt quota, không commit |
| CMP-18 | IMG-PIXELS | Reject limit sau validation, không full decode vô hạn |
| CMP-19 | IMG-BROKEN | DECODE_FAILED, note/attachment cũ không đổi |
| CMP-20 | IMG-WRONG đổi extension | Không tin extension, reject representation |
| CMP-21 | IMG-CLOUD mất mạng | Loading/cancel/fail rõ, không success giả |
| CMP-22 | Source grant/temporary handle hết hiệu lực | Recover/fail an toàn trước commit |
| CMP-23 | Source bị xóa sau app-owned commit | Attachment vẫn đọc được theo ownership model |
| CMP-24 | Hai encoder output bytes khác hợp lệ | Đánh semantics/visual oracle, không fail chỉ vì hash |

### 22.3. Lifecycle và persistence (CMP-25…CMP-36)

| Mã | Trigger/input | Oracle |
|---|---|---|
| CMP-25 | Hủy picker | Không có link/file committed mới |
| CMP-26 | Hủy giữa bounded copy | Partial cleanup/reconcile, request CANCELLED |
| CMP-27 | Chọn A rồi B, A về sau | Chỉ B publish, cleanup không xóa B |
| CMP-28 | Logout/login B trong import A | Không preview/commit ảnh A trong B |
| CMP-29 | Stale error/progress callback | Không thay UI request mới |
| CMP-30 | Double tap Confirm | Một receipt/link theo request |
| CMP-31 | Same request ID khác asset | Conflict rõ, không silently thay file |
| CMP-32 | Kill giữa copy | Không link partial, ledger recover đúng |
| CMP-33 | Kill sau prepared trước confirm | Khôi phục prepared khi context hợp lệ, không auto-commit |
| CMP-34 | Kill sau commit trước callback | Một link/readback, retry trả prior receipt |
| CMP-35 | Storage full lúc encode | Failure category, note cũ còn nguyên |
| CMP-36 | Engine/activity/scene recreate | Request identity/reconcile đúng, không gán target mới |

### 22.4. UI, số đo và maintenance (CMP-37…CMP-48)

| Mã | Trigger/input | Oracle |
|---|---|---|
| CMP-37 | TalkBack/VoiceOver core task | Label/focus/Confirm/Cancel hoàn thành được |
| CMP-38 | Chữ lớn tại preview/error screen | Không mất action/nội dung quan trọng |
| CMP-39 | Progress không biết total bytes | Indeterminate, không % giả/chia0 |
| CMP-40 | 20 paired values mục14 | Median527,5/587,5 và mean diff62,25 đúng |
| CMP-41 | Memory baseline/peak khác | Báo total và increment, không quy sai28MiB |
| CMP-42 | Frames từ system picker trộn app window | Scope invalid, tách process/window |
| CMP-43 | Trace region thiếu end | Missing/invalid metric, không0ms |
| CMP-44 | Idle baseline chưa reset đúng | Không so C08 đến khi protocol matched |
| CMP-45 | Cleanup chạy khi asset đã commit | Reference/receipt check ngăn xóa asset |
| CMP-46 | Channel reply bị mất/timeout sau commit | Reconcile/idempotent retry, không duplicate |
| CMP-47 | CR-1 đổi2.048px | Update contracts/fixtures và performance evidence |
| CMP-48 | Packet chỉ có placeholders | NOT_RUN/INCOMPLETE, không release approval |

48 designs khác tập 24 outcomes/candidate trong fixture.
Pure reducer tests phủ transitions/guards; host integration phủ stream/file/receipt;
device UI tests phủ picker/lifecycle/accessibility; performance runs phủ phase/peak.
Không dùng một tầng để thay toàn bộ tầng còn lại.

## 23. Bài thực hành P1–P9

Các nhánh độc lập trừ khi yêu cầu dùng bảng cụ thể trong bài.
Không cộng fixtures với nhau thành một study lớn hơn.
Giải bài trước, rồi dùng mục 24 để tự đối chiếu reasoning và phép tính.
Nếu cần evidence thật mới kết luận, đáp án phù hợp là INSUFFICIENT_EVIDENCE kèm phép kiểm cần làm.

### 23.1. P1 — Chốt một phép so có thể dùng

N dùng Photo Picker/PhotosPicker, copy ảnh rồi xuất JPEG1.600px.
F dùng một plugin trả thumbnail800px, auto-commit khi chọn và không có nút Confirm.
Một nhóm đo picker-open→toast xong trên F Debug và N Release.
Hãy tìm tối thiểu sáu khác biệt làm phép so không hợp lệ,
rồi viết lại contract, boundary, build mode và evidence cần có trước benchmark.

### 23.2. P2 — Tính paired timings

Dùng đúng20 cặp mục14, tính median N/F, median/mean paired differences,
difference of medians và relative delta theo N.
Kiểm C06 và mức điều tra50ms; có được gọi F fail budget không?
Tính nearest-rank sample p95 và giải thích giới hạn sample/device của kết luận.

### 23.3. P3 — Tách baseline memory

A-small có N idle90/peak124MiB và F idle112/peak152MiB.
Tính increment từng candidate, total-peak delta và incremental delta.
Kiểm C08≤45MiB và giải thích tại sao không thể nói feature F tự thêm28MiB.
Đề xuất hai trace/allocation checks giúp tìm duplicate buffers.

### 23.4. P4 — Stale preview và guard hai lớp

ACCOUNT-A chọn IMG-J12 ở NOTE-A1 rồi logout/login B.
Callback A về muộn; widget F còn mounted nên hiển thị ảnh A,
nhưng host commit từ chối owner mismatch.
Đánh C02, mô tả guard UI/host cần có và cleanup resources đúng scope.
Host đã chặn link có đủ để hạ vấn đề thành cosmetic warning không?

### 23.5. P5 — Lost reply sau commit

File final đã tồn tại, transaction đã tạo link/receipt,
nhưng Dart timeout trước khi nhận result rồi gọi Confirm lần nữa.
Thiết kế outcome/reconcile và idempotency key để không duplicate.
Nếu retry gửi cùng request ID nhưng assetToken khác, expected phải là gì?
Nêu vì sao không được xóa asset như rollback chỉ vì call timeout.

### 23.6. P6 — Cloud và bounded input

Nhánh A: iOS picker trả placeholder cloud, thiết bị offline.
Nhánh B: Android provider không biết size và stream vượt20MiB.
Nhánh C: PNG alpha hợp lệ nhưng F giữ alpha còn N flatten trắng.
Áp dụng FP-1 và chỉ ra outcome, metric scope, cleanup và test oracle từng nhánh.
Không gộp lỗi cloud thành local-normalization regression.

### 23.7. P7 — Đọc correctness coverage

Dùng N-v1:24PASS; F-v1:22PASS/1FAIL/1BLOCKED trong24 planned.
Tính executed coverage, pass among executed và pass among planned.
Quyết định chấp nhận feature và nêu gate quyết định thực sự.
F-v2 giả định24PASS có được dùng luôn latency F-v1 để kết luận sẵn sàng không?

### 23.8. P8 — Effort và change request

Dùng WBS baseline66h mỗi candidate, nhánh F remediation14h,
CR-1 N18h/F20h. Tính coordinator/UI saving của F và total baseline saving.
Tính total khi thêm remediation trong nhánh đã định, không double-count reserve.
Nêu ba việc phải xác minh khi đổi output1.600→2.048px ngoài sửa một constant.

### 23.9. P9 — Báo cáo feature một trang

Viết report cho FP-1 gồm: câu hỏi, N/F architectures, parity,
criteria đã chốt, fixture/build/device/markers, kết quả kèm uncertainty,
known failures, effort và next experiment.
Đề xuất một treatment để điều tra60ms post-service delta,
nêu evidence nào giữ nguyên và evidence nào phải thu mới.
Không viết ADR chọn framework cả app từ một feature.

## 24. Tự đối chiếu P1–P9

### 24.1. P1 — Sửa workload trước khi so

Có khác output dimensions, normalization/alpha/metadata chưa đồng nhất,
auto-commit khác confirm, timing boundary/toast chưa durable,
build Debug/Release khác, plugin/service revision khác và chưa xác minh lifecycle.
Cần cùng FP-1, cùng provider/input/cache/device, cùng phase semantics,
release-like verification và correctness suite trước khi diễn giải performance.
Không điều chỉnh số ms bằng một hệ số “debug chậm gấp đôi” để cứu bảng đo.

### 24.2. P2 — Kết quả từ raw fixture

Median N527,5ms; F587,5ms; difference of medians60ms.
Paired median60ms; mean62,25ms từ tổng1.245/20.
Relative median delta60/527,5≈11,37% so N.
Cả hai đạt≤650ms; F chênh trên mức điều tra50ms nhưng không fail C06.
Sample nearest-rank p95 N550/F615ms, chỉ là quantile20 observations cùng một device fixture.

### 24.3. P3 — Hai góc nhìn bộ nhớ

N increment34MiB, F40MiB; total peaks chênh28MiB,
feature increments chênh6MiB. Cả hai đạt C08 theo fixture.
F có idle baseline cao hơn22MiB nên không quy mọi28MiB cho feature.
Kiểm decode source/target/caches và channel payload/copies,
đồng thời đo peak với sampling/process scope nhất quán.

### 24.4. P4 — Leak ở preview vẫn vi phạm ownership

C02 FAIL critical vì B thấy ảnh A; host chặn commit không xóa leak đã xảy ra.
UI guard request/session/target/phase trên mọi callbacks,
host kiểm owner/note/asset capability khi prepare/commit,
cleanup chỉ uncommitted tài nguyên request A sau reference check.
Không xóa asset B hoặc committed asset A để dọn một callback stale.

### 24.5. P5 — Business outcome khác call outcome

Timeout làm caller chưa biết outcome, không đảo transaction đã bền.
Reconcile theo owner/request ID và nhận prior receipt; retry cùng identity trả một link.
Cùng request với asset khác là conflict, không thay silent hoặc tạo link thứ hai.
Xóa asset đã commit sẽ làm metadata trỏ file thiếu và vi phạm C01.
Cần kiểm receipt/reference trước bất kỳ cleanup nào.

### 24.6. P6 — Ba nhánh riêng

A cần loading/cancel/source-unavailable, không giả preview thành công;
cloud/provider wait báo riêng khi quan sát được, không trộn local benchmark.
B đọc bounded và reject khi vượt quota, dọn partial, không commit.
C không parity theo FP-1: phải thống nhất flatten policy/output oracle trước so latency.
Không giải quyết C bằng cách bỏ ảnh alpha khỏi báo cáo sau khi đã đăng ký fixture.

### 24.7. P7 — Gate không được thay bằng rate

N coverage/pass-executed/pass-planned đều100% trong fixture.
F executed23; coverage23/24≈95,83%; pass22/23≈95,65%; pass-planned22/24≈91,67%.
F-v1 không chấp nhận vì C02 FAIL và C05 BLOCKED.
F-v2 hypothetical correctness PASS cho phép tiến tới measurement/review mới,
không tự thừa kế latency/memory v1 khi implementation đã đổi.

### 24.8. P8 — Tính đúng slice và total

Coordinator/UI N38h, F26h, F giảm12/38≈31,58% trong slice.
Baseline totals cùng66h nên saving tổng0h/0%.
Nhánh remediation F80h, cao hơn N66h14h≈21,21% theo giả định.
CR-1 cần output/visual oracle, memory/preview regression và binding/progress compatibility,
đồng thời giữ metadata/ownership/cancellation invariants.

### 24.9. P9 — Report có giới hạn rõ

Một report tốt nêu C02/C05 trước timing, chỉ rõ native service được dùng chung theo platform,
và phân biệt raw synthetic20pairs với aggregate không có real traces.
Treatment chỉ đổi một yếu tố, chẳng hạn duplicate preview decode,
giữ FP-1/fixture/device protocol và tạo candidate/run mới.
Không gọi60ms là channel cost khi chưa tách host reply/Dart/UI/render phases.
Kết luận chỉ ở feature-level, gửi evidence cho bước kiến trúc/phát hành rộng hơn.

## 25. Milestones và rubric sản phẩm nộp

| Mốc | Sản phẩm | Exit criterion |
|---|---|---|
| M0 | FP-1 và criteria sheet | Inputs/output/cancel/failure/ownership/budgets rõ |
| M1 | N/F design và adapters | Native service/binding/UI boundaries được định danh |
| M2 | State/persistence implementation plan | Request epochs, receipt, file reconciliation có oracle |
| M3 | Test/measurement protocol | Fixtures/device/build/cache/markers/exclusions chốt trước |
| M4 | Results interpretation | Raw arithmetic, limits, hard gates và effort đúng |
| M5 | Feature report và next experiment | Người khác truy được evidence và biết việc cần làm tiếp |

Sản phẩm nộp gồm contract, criteria, state diagram,
adapter/interop outline, fixture manifest, phase-marker specification,
48-case test plan, raw/aggregate analysis, WBS, report và lời giải P1–P9.
Nếu có dự án thật, thêm actual builds/runs/traces và outputs synthetic được phép lưu.
Không nộp ảnh cá nhân, tokens hoặc filesystem paths nhạy cảm từ thiết bị thật.

| Tiêu chí | Trọng số |
|---|---:|
| Feature parity và criteria chốt trước | 20% |
| Lifecycle/ownership/durability và failure recovery | 25% |
| Android/iOS/Flutter boundary đúng bối cảnh | 15% |
| Measurement methodology và phép tính | 20% |
| Effort/change analysis và evidence provenance | 10% |
| Report, giới hạn và next experiment | 10% |

Tổng100%; score không bù owner leak, mất dữ liệu đã commit hoặc giả mạo evidence.
Nhiều code chưa đủ nếu không có oracle cho process death hoặc stale result.
Một bản thiết kế hoàn chỉnh được ghi DESIGNED/NOT_RUN,
không bị chấm như thể đã build/đo trên thiết bị khi chưa thực thi.

## 26. Câu hỏi tự kiểm trước khi kết thúc

1. Hai candidate có cùng output/interaction contract hay chỉ trông giống nhau?
2. Native image service được pin và dùng cùng revision trong mỗi platform chưa?
3. Picker selection khác source-ready/preview-ready/durable-ack ở đâu?
4. Thời gian người dùng chọn ảnh có bị tính thành runtime processing không?
5. Có callback stale nào được phép đổi preview/error/progress sau account switch không?
6. Một call timeout sau commit được reconcile thế nào để không duplicate?
7. File partial, prepared và committed có cleanup rules khác nhau ra sao?
8. Memory report cho biết baseline, peak và increment bằng metric OS nào?
9. Failed/OOM runs và blocked accessibility có còn trong báo cáo không?
10. Sau sửa F-v1 thành F-v2, những evidence nào cần thu mới?
11. Shared code có thật làm total effort giảm trong WBS hay chỉ một slice?
12. Kết luận đang áp dụng cho FP-1 hay đã vượt sang toàn kiến trúc ứng dụng?

So sánh một feature tốt bắt đầu từ hành vi người dùng và invariant,
đi qua implementation boundaries rồi mới đến số đo.
State/receipt và file protocol giúp cả native lẫn Flutter có cùng cơ hội đạt chuẩn,
trong khi phase traces giúp giải thích chênh lệch mà không quy lỗi theo định kiến framework.

**Trạng thái thực hành:** các snippets, 48 test designs, 9 bài tập,
20 cặp timing và toàn bộ outcomes/effort là thiết kế hoặc dữ liệu tổng hợp.
Không có build, device execution, benchmark hay release thực tế đã chạy trong bài này.
Muốn áp dụng kết luận vào sản phẩm, người học cần hiện thực hợp đồng,
thu evidence đúng candidate và kiểm lại các gate trong phạm vi thiết bị hỗ trợ.
