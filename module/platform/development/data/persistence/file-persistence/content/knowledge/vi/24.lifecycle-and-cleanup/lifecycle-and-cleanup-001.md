# Phân biệt dữ liệu hoạt động, dữ liệu tạm và dữ liệu đã hết hạn

Trong một hệ thống lưu trữ bằng tệp, không phải mọi tệp đều có cùng vai trò hoặc cùng thời hạn tồn tại. Một snapshot đang được ứng dụng sử dụng cần được bảo vệ khỏi cleanup. Một tệp staging mới ghi được một nửa có thể cần giữ lại để recovery hoặc có thể là phần dư sau crash. Một bản export đã hết hạn có thể được xóa, nhưng chỉ sau khi xác minh không còn người dùng, lease, tham chiếu hay yêu cầu lưu giữ.

Nếu chỉ dựa vào tên tệp, thư mục hoặc thời gian sửa đổi để quyết định xóa, cleanup có thể xóa nhầm dữ liệu đang hoạt động. Ngược lại, nếu không phân loại và dọn dẹp, thư mục staging, cache, export và dữ liệu hết hạn sẽ tăng không giới hạn. Cách làm an toàn là mô hình hóa vòng đời dữ liệu bằng metadata và trạng thái rõ ràng, xác định điều kiện chuyển trạng thái, rồi thực hiện cleanup theo quy trình có thể phục hồi.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt dữ liệu hoạt động, dữ liệu tạm, dữ liệu đã hết hạn và dữ liệu đang chờ xóa.
- Thiết kế metadata mô tả owner, generation, thời điểm hết hạn, lease và legal hold.
- Định nghĩa state transition từ staging đến active, expired, quarantine và deleted.
- Dùng retention policy theo loại dữ liệu thay vì một TTL chung.
- Xử lý orphan temporary file sau crash mà không xóa nhầm tác vụ còn sống.
- Ngăn cleanup tranh chấp với writer, reader và recovery.
- Dùng tombstone, quarantine và atomic move để xóa có kiểm soát.
- Dọn cây thư mục an toàn, tránh đi theo symbolic link.
- Tách vòng đời dữ liệu đang dùng khỏi vòng đời backup/snapshot.
- Theo dõi dung lượng và kiểm thử cleanup qua các điểm crash.

## 1. Ba nhóm dữ liệu chính

### Dữ liệu hoạt động (active data)

Dữ liệu hoạt động là dữ liệu đang được hệ thống công bố hoặc tham chiếu như một phần của trạng thái hiện hành. Ví dụ:

- Snapshot đang được pointer `CURRENT` trỏ đến.
- Segment log chứa record đã commit và chưa được compact.
- Index đang được reader sử dụng.
- Tệp dữ liệu thuộc generation đã publish.
- Manifest và metadata cần thiết để mở lại kho dữ liệu.

Dữ liệu active phải được bảo vệ theo protocol lưu trữ. Cleanup không được xóa chỉ vì tệp cũ, ít truy cập hoặc có vẻ không còn cần thiết. Cần xác minh reference graph, generation, reader lease và chính sách retention trước khi thay đổi trạng thái.

### Dữ liệu tạm (temporary data)

Dữ liệu tạm được tạo trong một công việc chưa hoàn tất hoặc chỉ phục vụ một mục đích có thời hạn. Ví dụ:

- File staging khi ghi snapshot mới.
- File tạm dùng để export hoặc import.
- Cache có TTL.
- Scratch file của một phép biến đổi.
- Bản tải xuống chưa được xác nhận.
- Output trung gian của migration.

Dữ liệu tạm không đồng nghĩa với dữ liệu vô giá trị. Một file staging có thể là đầu vào recovery nếu crash xảy ra sau khi ghi xong nhưng trước khi publish. Một WAL segment hoặc checkpoint cũng có thể được đặt trong thư mục mang tên `temporary` nhưng vẫn là dữ liệu recovery-critical. Phải phân loại theo vai trò thực tế, không chỉ theo tên thư mục.

### Dữ liệu đã hết hạn (expired data)

Dữ liệu hết hạn là dữ liệu đã vượt qua thời điểm hoặc điều kiện lưu giữ được quy định. Ví dụ:

- Cache đã quá TTL.
- Export đã qua ngày hết hạn tải xuống.
- Snapshot cũ đã vượt retention window và không còn reader pin.
- Temporary staging đã quá thời gian tối đa và owner không còn hoạt động.

**Expired không có nghĩa là đã xóa.** Nó có nghĩa dữ liệu đủ điều kiện để được xem xét cleanup. Trước khi xóa, hệ thống vẫn phải kiểm tra reference, lease, legal hold, backup policy và trạng thái recovery.

## 2. Mô hình trạng thái vòng đời

Một mô hình thực tế có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Có được reader sử dụng? | Có thể cleanup? |
|---|---|---|---|
| TEMPORARY | Đang được tạo hoặc đang chờ quyết định publish | Chỉ owner/recovery được phép truy cập theo protocol | Không, nếu owner/lease còn hoạt động. |
| ACTIVE | Đã publish và được hệ thống tham chiếu | Có | Không. |
| EXPIRED | Đã qua retention deadline, chờ kiểm tra điều kiện xóa | Không nên cấp lease mới | Chỉ khi mọi điều kiện cleanup đều đạt. |
| QUARANTINED | Đã được claim khỏi vùng active và chuyển vào vùng chờ xóa | Không | Có thể tiếp tục xóa hoặc phục hồi theo policy. |
| DELETED | Nội dung vật lý đã bị xóa; tombstone/audit có thể còn | Không | Không còn payload để xóa. |

Sơ đồ chuyển trạng thái:

~~~text
    TEMPORARY -- validate + publish --> ACTIVE
        |                                |
        | orphan + grace period          | retired + retention deadline
        v                                v
                 EXPIRED
        |
        | no references, no leases,
        | no legal hold; claim under lock
        v
   QUARANTINED
        |
        | physical deletion completed
        v
     DELETED
~~~

Tùy hệ thống, trạng thái có thể được lưu trong manifest, metadata sidecar hoặc journal. Điều quan trọng là có một nguồn sự thật được cập nhật theo quy trình bền vững. Không suy ra trạng thái chỉ từ việc file nằm trong thư mục `tmp` hoặc `archive`.

## 3. Trạng thái và retention policy là hai khái niệm khác nhau

State trả lời: dữ liệu đang ở giai đoạn nào của lifecycle? Retention policy trả lời: dữ liệu thuộc loại nào, phải giữ đến khi nào và điều kiện nào cho phép xóa?

Ví dụ:

| Data class | State có thể gặp | Retention rule minh họa |
|---|---|---|
| Current snapshot | ACTIVE | Giữ cho đến khi generation khác được publish và mọi reader đã unpin. |
| Previous snapshot | ACTIVE hoặc EXPIRED | Giữ ít nhất 7 ngày và giữ thêm số generation rollback tối thiểu. |
| Export link | ACTIVE hoặc EXPIRED | Hết hạn sau 24 giờ nếu không có legal hold. |
| Rebuildable cache | ACTIVE hoặc EXPIRED | TTL 30 phút; có thể rebuild khi cần. |
| Staging output | TEMPORARY hoặc EXPIRED | Giữ khi owner còn lease; orphan chỉ xét sau grace period. |
| Audit record | ACTIVE | Giữ theo retention policy riêng; không xóa cùng payload chỉ vì payload hết hạn. |
| Backup | ACTIVE hoặc EXPIRED | Tuân theo backup retention và quy tắc khôi phục độc lập. |

Các con số trong bảng chỉ là ví dụ. Thời hạn thực tế phải xuất phát từ yêu cầu nghiệp vụ, hợp đồng, pháp lý, khả năng rollback, chi phí storage và chính sách backup.

Không dùng một TTL duy nhất cho mọi file. Cache có thể hết hạn nhanh, snapshot cần giữ lâu hơn, audit record có thể phải giữ theo lịch riêng, còn WAL không được xóa trước khi checkpoint/recovery xác nhận rằng nó không còn cần thiết.

## 4. Metadata cần có để quản lý lifecycle

Một metadata record có thể chứa:

| Trường | Mục đích |
|---|---|
| dataId | ID ổn định của đối tượng dữ liệu. |
| dataClass | Loại dữ liệu: snapshot, cache, export, staging, audit... |
| state | TEMPORARY, ACTIVE, EXPIRED, QUARANTINED hoặc DELETED. |
| generation | Phiên bản/generation của nội dung. |
| createdAt | Thời điểm tạo, lưu theo UTC. |
| publishedAt | Thời điểm nội dung trở thành active. |
| expiresAt | Deadline hết hạn nếu có. |
| cleanupAfter | Thời điểm sớm nhất được phép claim để cleanup. |
| ownerToken | Token định danh owner/job đã tạo dữ liệu tạm. |
| leaseUntil | Hạn lease/heartbeat của owner hoặc reader nếu mô hình dùng lease. |
| legalHold | Cờ ngăn xóa theo yêu cầu lưu giữ. |
| checksum | Kiểm tra nội dung/metadata không bị thay đổi ngoài dự kiến. |
| referenceCount hoặc references | Thông tin tham chiếu, nếu hệ thống quản lý theo reference. |
| schemaVersion | Version của metadata format. |

Không phải mọi hệ thống đều cần mọi trường. Tuy nhiên, cleanup phải có đủ bằng chứng để trả lời: dữ liệu thuộc ai, được publish chưa, generation nào, đã hết hạn chưa, còn được tham chiếu không, có ai đang dùng không và có bị giữ lại theo policy không?

### Ví dụ metadata

~~~yaml
schemaVersion: 1
dataId: export-7f9a2
dataClass: USER_EXPORT
state: ACTIVE
generation: 12
createdAt: 2026-12-01T02:00:00Z
publishedAt: 2026-12-01T02:00:05Z
expiresAt: 2026-12-02T02:00:00Z
cleanupAfter: 2026-12-02T02:15:00Z
ownerToken: job-4c91
legalHold: false
checksum: sha256:...
~~~

Metadata trên là ví dụ để minh họa cấu trúc, không phải schema YAML bắt buộc. Nếu metadata là một phần của commit protocol, phải ghi và publish nó nguyên tử hoặc dùng journal để recovery.

## 5. Không dùng mtime làm nguồn sự thật duy nhất

`Files.getLastModifiedTime(path)` hữu ích cho quan sát và heuristic, nhưng không nên là căn cứ duy nhất để xóa dữ liệu:

- Copy/restore có thể thay đổi modification time.
- Một tác vụ có thể đang hoạt động nhưng không ghi thêm byte trong thời gian dài.
- Cache có thể được đọc nhiều lần mà không cập nhật mtime.
- Clock của máy có thể bị điều chỉnh.
- File timestamp có độ phân giải phụ thuộc filesystem.
- Một file được tạo trước nhưng vừa được publish sau có thể có mtime cũ.

Dùng metadata có ý nghĩa nghiệp vụ như `expiresAt`, `publishedAt`, lease và generation. Mtime chỉ nên là tín hiệu phụ để tìm orphan khi metadata thiếu, và khi đó cần grace period cùng kiểm tra owner/lock trước khi xóa.

## 6. Thời gian hết hạn và clock

Lưu deadline dưới dạng thời gian UTC, ví dụ `Instant` trong Java. Không lưu thời gian dạng chuỗi phụ thuộc locale hoặc timezone máy.

Phân biệt:

- `Instant.now()`/wall clock: phù hợp để lưu thời điểm tuyệt đối và deadline qua restart.
- `System.nanoTime()`: phù hợp để đo thời lượng trong một tiến trình; không có ý nghĩa làm timestamp bền vững qua restart.
- Lease/heartbeat: dùng thời điểm UTC hoặc protocol có sequence/version và timeout được xác định rõ.

Clock có thể bị chỉnh lùi hoặc tiến nhanh. Nếu clock không đáng tin, cleanup nên fail closed: trì hoãn xóa thay vì xóa sớm. Có thể áp dụng grace period để giảm tác động của clock skew giữa các máy. Trong môi trường nhiều host, cần đồng bộ clock và thống nhất timezone/format.

Với sliding TTL, mỗi lần gia hạn phải cập nhật metadata theo cách atomic và có version để tránh hai request ghi đè deadline mới bằng deadline cũ. Không cập nhật expiry chỉ trong memory nếu nó quyết định quyền được xóa sau restart.

## 7. Ví dụ phân loại bằng Java

Đoạn code sau minh họa metadata tối thiểu và điều kiện cleanup. Đây là Java 11, nên dùng class thay cho `record`:

~~~java
import java.time.Instant;

enum DataState {
    TEMPORARY,
    ACTIVE,
    EXPIRED,
    QUARANTINED,
    DELETED
}

final class LifecycleMetadata {
    final String dataId;
    final DataState state;
    final Instant expiresAt;
    final Instant cleanupAfter;
    final boolean legalHold;

    LifecycleMetadata(String dataId, DataState state,
                      Instant expiresAt, Instant cleanupAfter,
                      boolean legalHold) {
        this.dataId = dataId;
        this.state = state;
        this.expiresAt = expiresAt;
        this.cleanupAfter = cleanupAfter;
        this.legalHold = legalHold;
    }
}

boolean isCleanupEligible(LifecycleMetadata metadata,
                          Instant now,
                          boolean hasReferences,
                          boolean hasActiveLease) {
    if (metadata.state != DataState.EXPIRED) {
        return false;
    }
    if (metadata.legalHold || hasReferences || hasActiveLease) {
        return false;
    }
    if (metadata.cleanupAfter == null) {
        return false;
    }
    return !now.isBefore(metadata.cleanupAfter);
}
~~~

Hàm chỉ trả lời một câu hỏi: metadata đã đủ điều kiện để được xem xét claim hay chưa. Nó không tự xóa file. `hasReferences` phải đến từ nguồn tham chiếu có thẩm quyền; `hasActiveLease` phải được kiểm tra qua lock/lease protocol, không suy đoán từ tên process hoặc file có tồn tại.

Nếu metadata thiếu hoặc parse lỗi, kết quả an toàn là không xóa và đưa đối tượng vào hàng đợi điều tra/recovery.

## 8. Dữ liệu tạm phải có owner và mục đích

Khi tạo temporary data, ghi lại:

- ID của job/request tạo dữ liệu.
- Owner token không trùng lặp.
- Loại artifact và mục đích.
- Thời điểm tạo và deadline tối đa.
- Lease/heartbeat nếu tác vụ có thể kéo dài.
- Cách recovery quyết định tiếp tục, publish hay xóa.

Ví dụ cấu trúc thư mục:

~~~text
store/
  active/
    generation-104/
    generation-105/
  staging/
    job-4c91/
      snapshot.part
      manifest.part
  quarantine/
  tombstones/
  locks/
~~~

Tên thư mục giúp vận hành dễ hiểu nhưng metadata mới là nguồn sự thật. Một thư mục `staging/job-4c91` có thể chứa dữ liệu cần recovery nếu crash xảy ra sau khi ghi xong. Không xóa chỉ vì tên thư mục có chữ `staging`.

Temporary file nên được tạo với tên duy nhất và quyền truy cập phù hợp. Không dùng một tên cố định như `data.tmp` cho nhiều writer nếu chưa có lock/ownership rõ.

## 9. Orphan temporary data sau crash

Một job có thể chết sau khi tạo file staging. Khi process dừng, file vẫn còn trên disk. Cleanup cần phân biệt:

- Job còn hoạt động và đang ghi.
- Job bị treo nhưng lease vẫn còn hiệu lực.
- Job đã crash và lease hết hạn.
- Job đã ghi xong, chờ recovery publish.
- File là artifact cần giữ để điều tra lỗi.

Không dựa vào PID duy nhất để kết luận owner đã chết: PID có thể được tái sử dụng sau khi process kết thúc. Dùng owner token ngẫu nhiên, lease/heartbeat, process identity nếu có và lock protocol.

Quy trình orphan cleanup:

1. Tìm temporary data đã quá grace period.
2. Đọc metadata và xác định owner token.
3. Thử lấy lock ổn định của job/data.
4. Nếu lock đang bị giữ, bỏ qua.
5. Khi đã có lock, đọc lại metadata vì trạng thái có thể vừa thay đổi.
6. Kiểm tra recovery có thể tiếp tục/publish không.
7. Nếu không còn cần thiết, chuyển trạng thái EXPIRED và ghi cleanup evidence.
8. Chuyển vào quarantine rồi xóa theo policy.

Nếu không thể xác minh owner hoặc metadata, giữ lại và báo cảnh báo. Chi phí giữ thêm một file tạm thường thấp hơn chi phí xóa nhầm dữ liệu đang cần để khôi phục.

## 10. Lease và heartbeat

Lease cho biết một actor đang có quyền sử dụng hoặc tiếp tục thao tác trên dữ liệu trong một khoảng thời gian. Heartbeat gia hạn lease định kỳ.

Một lease nên có:

- `ownerToken` duy nhất.
- `leaseUntil` hoặc thời điểm heartbeat cuối.
- Version/sequence để chống cập nhật cũ ghi đè mới.
- Quy tắc gia hạn và timeout.
- Quy tắc xử lý khi owner mất kết nối.

Cleanup chỉ xem lease là hết hạn khi deadline đã qua và đã áp dụng grace period theo clock policy. Với nhiều process, lease file phải được cập nhật atomic; không ghi đè metadata đang dùng theo kiểu nhiều writer không khóa.

Lease không tự ngăn một process cũ tiếp tục ghi sau khi lease hết hạn. Nếu actor có thể sống lại hoặc bị pause lâu, cần fencing token/generation tăng dần: mọi lần ghi phải chứng minh token vẫn là token mới nhất. Nếu không có fencing, một writer cũ có thể tiếp tục sửa dữ liệu sau khi cleanup đã cấp quyền cho writer mới.

## 11. Reader lease và generation pin

Snapshot hoặc index cũ có thể không còn là CURRENT nhưng reader vẫn đang sử dụng. Vì vậy, cleanup không được chỉ nhìn pointer hiện hành rồi xóa ngay generation cũ.

Một cách quản lý:

1. Reader đọc `CURRENT` một lần.
2. Reader lấy lease cho generation cụ thể.
3. Reader mở file thuộc generation đó.
4. Khi hoàn tất, reader release lease.
5. Cleanup chỉ xét generation không còn lease và đã qua retention window.

Lease có thể được quản lý qua lock file, registry hoặc metadata có heartbeat. Mỗi cách có tradeoff:

- Lock file giữ lock trong suốt thời gian reader sử dụng; phù hợp khi provider/OS có semantics đã kiểm thử.
- Lease metadata hỗ trợ quan sát nhưng cần xử lý stale lease và clock skew.
- Reference registry trong process chỉ có tác dụng trong một JVM, không đủ nếu nhiều process cùng đọc.

Nếu reader bị crash, lock hệ điều hành thường được giải phóng khi process/channel đóng, còn lease metadata có thể tồn tại đến khi timeout. Cleanup cần phân biệt hai cơ chế và không giả định file lock tồn tại đồng nghĩa lease còn sống.

## 12. Active data và reference graph

Một tệp có thể còn cần thiết dù không được mở thường xuyên. Ví dụ:

- Manifest tham chiếu đến segment log.
- Index trỏ đến offset trong data file.
- Snapshot dùng làm base cho incremental backup.
- CURRENT trỏ đến generation.
- Checkpoint yêu cầu giữ WAL từ một sequence nhất định.

Cleanup cần tính toán reachability từ root có thẩm quyền. Một file chỉ được xem là không còn reference khi mọi pointer/manifest/index/backup dependency đã được cập nhật và commit.

Nếu dùng reference count, cập nhật count và reference graph phải nhất quán với transaction. Reference count bị sai có thể làm xóa nhầm hoặc rò rỉ dữ liệu. Với cấu trúc generation bất biến, có thể định kỳ mark-and-sweep từ manifest/root thay vì tin một counter đơn lẻ.

Ví dụ mark-and-sweep:

1. Đọc một snapshot nhất quán của các root (CURRENT, manifest, checkpoint).
2. Đánh dấu mọi generation/segment/index reachable.
3. Lấy tập file đã hết retention và không được đánh dấu.
4. Kiểm tra lease và legal hold.
5. Claim các candidate bằng lock.
6. Quét lại references trước khi quarantine.

Không chạy mark-and-sweep trên metadata đang thay đổi mà không có snapshot/generation pin. Nếu root thay đổi giữa mark và sweep, file vừa được tham chiếu có thể bị xóa nhầm.

## 13. Chuyển ACTIVE sang EXPIRED

Khi retention deadline đến, không nên xóa ngay. Hãy thực hiện một chuyển trạng thái logic:

1. Kiểm tra policy của data class.
2. Kiểm tra deadline và legal hold.
3. Kiểm tra dữ liệu có còn là CURRENT hoặc dependency của checkpoint không.
4. Ngừng cấp reader lease mới nếu generation đã được retire.
5. Ghi trạng thái EXPIRED cùng `cleanupAfter`.
6. Publish metadata/tombstone một cách bền vững.
7. Chờ grace period và các lease cũ kết thúc.

Sau khi EXPIRED, ứng dụng không nên tiếp tục coi dữ liệu là active. Tuy nhiên payload vẫn còn trên disk để rollback, recovery hoặc audit trong khoảng chờ.

Nếu state metadata và pointer nằm ở các file riêng, cần xác định thứ tự commit. Một protocol phổ biến là publish root/manifest mới trước, xác minh không còn reference, rồi ghi retirement/tombstone cho generation cũ. Tránh trạng thái trong đó metadata nói EXPIRED nhưng CURRENT vẫn trỏ đến payload.

## 14. Tombstone và xóa vật lý

Tombstone là metadata ghi nhận một ID/generation đã bị xóa logic. Nó giúp:

- Ngăn một bản backup/replica cũ làm dữ liệu đã xóa xuất hiện lại.
- Giữ bằng chứng về quyết định xóa.
- Phân biệt ID chưa từng tồn tại với ID đã bị xóa.
- Hỗ trợ đồng bộ hoặc recovery sau khi payload đã bị dọn.

Tombstone có thể cần retention dài hơn payload. Không xóa tombstone cùng lúc với file dữ liệu nếu hệ thống còn có thể restore backup cũ hoặc đồng bộ dữ liệu trễ.

Một quy trình:

~~~text
ACTIVE
  |
  | retire and verify no references
  v
EXPIRED + durable tombstone
  |
  | grace period + no lease + no legal hold
  v
QUARANTINED
  |
  | physical deletion
  v
DELETED (tombstone retained)
~~~

Xóa logic và xóa vật lý là hai bước khác nhau. Nếu sản phẩm có yêu cầu xóa dữ liệu cá nhân hoặc dữ liệu nhạy cảm, phải xác định cả bản sao, cache, backup, export và tombstone theo policy phù hợp; không mặc định xóa file active là đã xóa hết mọi bản.

## 15. Quarantine trước khi xóa

Quarantine là vùng riêng để chuyển các candidate đã được claim khỏi vùng active trước khi xóa vật lý. Nó tạo một ranh giới rõ:

- Reader thông thường không tìm dữ liệu trong quarantine.
- Cleanup worker sở hữu dữ liệu đã claim.
- Nếu xóa lỗi hoặc cần phục hồi, có thể điều tra hoặc khôi phục theo policy.
- Một lần crash giữa rename và delete không làm mất dấu candidate.

Quarantine nên nằm trên cùng filesystem với vùng dữ liệu để có cơ hội dùng atomic move. Dùng tên duy nhất, ghi audit event và giữ metadata đủ để biết candidate đến từ đâu.

Nếu `ATOMIC_MOVE` không được hỗ trợ, không âm thầm fallback sang copy-then-delete cho thao tác claim an toàn. Copy-then-delete có thể để hai bản cùng tồn tại hoặc chỉ có một phần dữ liệu. Có thể hoãn cleanup và báo vận hành để chọn protocol phù hợp với filesystem.

## 16. Khóa cleanup để tránh race với writer

Một cleanup worker và writer có thể cùng thao tác một data ID:

~~~text
Writer                         Cleanup
  |                               |
  | checks state ACTIVE           | reads EXPIRED
  | starts write                  | tries to delete
  |                               |
  +----------- race --------------+
~~~

Để tránh race:

- Writer và cleanup phải tuân theo cùng lock protocol.
- Dùng lock path ổn định theo data ID hoặc generation.
- Cleanup lấy exclusive lock trước khi re-read metadata và claim.
- Writer phải kiểm tra state/fencing token sau khi lấy lock.
- Không xóa lock file khi có khả năng process khác đang mở hoặc chờ lock trên cùng path.

Lock file có thể còn tồn tại lâu dài dù không ai đang giữ lock. Sự tồn tại của file không chứng minh lock đang được giữ. Ngược lại, xóa lock file trong lúc một process đang khóa có thể khiến process khác tạo file mới cùng tên và khóa một file object khác, tạo split-brain. Với lock file ổn định, thường giữ file nhỏ đó và chỉ đóng channel/giải phóng lock.

`FileLock` thường là advisory. Mọi writer, recovery, maintenance tool và cleanup worker phải tuân thủ. Trên network filesystem, semantics có thể khác local filesystem; cần kiểm thử provider thực tế.

## 17. Thử lấy lock bằng Java NIO

Ví dụ sau minh họa exclusive lock không chặn. Nếu lock đã bị giữ, cleanup bỏ qua candidate và thử lại ở vòng sau:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

boolean tryCleanupLock(Path lockPath, RunnableWithLock action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath, StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {
        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException alreadyLockedInThisJvm) {
            return false;
        }

        if (lock == null) {
            return false;
        }

        try (FileLock held = lock) {
            action.run();
            return true;
        }
    }
}

@FunctionalInterface
interface RunnableWithLock {
    void run() throws IOException;
}
~~~

Trong code production, action phải thực hiện việc re-read metadata, xác minh state và kiểm tra references/leases sau khi đã lấy lock. Đoạn code minh họa lifecycle của channel và lock; nó không tự bảo đảm writer tuân thủ cùng protocol.

Không xóa `lockPath` sau khi đóng channel. Giữ lock file ổn định để mọi process tiếp tục khóa cùng một file object.

## 18. Xóa cây thư mục mà không đi theo symbolic link

Nếu một candidate là thư mục, cleanup có thể cần xóa toàn bộ cây. Mặc định `Files.walkFileTree` không theo symbolic link trừ khi truyền `FOLLOW_LINKS`. Điều này giúp visitor xử lý symlink như một entry và xóa link thay vì duyệt vào target.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

void deleteTreeNoFollowLinks(Path root) throws IOException {
    if (!Files.exists(root, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attributes) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path directory, IOException failure) throws IOException {
            if (failure != null) {
                throw failure;
            }
            Files.deleteIfExists(directory);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

Chỉ gọi hàm này với path đã được xác minh là candidate thuộc quarantine do cleanup sở hữu. Không truyền root dữ liệu hoặc path lấy trực tiếp từ request. Nếu có lỗi khi thăm một entry, mặc định `visitFileFailed` của visitor ném exception và dừng; không bỏ qua lỗi rồi báo đã xóa xong.

Trên môi trường có actor không tin cậy có thể thay đổi thư mục đồng thời, cần thêm kiểm soát race/path traversal, quyền thư mục chặt chẽ và có thể dùng `SecureDirectoryStream` nếu provider hỗ trợ. Không dựa riêng vào `normalize()` để chống symbolic link hoặc TOCTOU.

## 19. Xác minh path thuộc storage root

Không nhận đường dẫn tùy ý từ metadata hoặc người dùng rồi xóa trực tiếp. Ưu tiên data ID có tập ký tự cho phép và resolve bên dưới root đã cấu hình:

~~~java
import java.io.IOException;
import java.nio.file.Path;

Path resolveDataDirectory(Path configuredRoot, String dataId)
        throws IOException {
    if (dataId == null || !dataId.matches("[A-Za-z0-9_-]{1,100}")) {
        throw new IOException("Invalid data ID");
    }

    Path root = configuredRoot.toRealPath();
    Path candidate = root.resolve(dataId).normalize();
    if (!root.equals(candidate.getParent())) {
        throw new IOException("Data path escapes storage root");
    }
    return candidate;
}
~~~

Đây là kiểm tra cơ bản cho ID là một path segment. Nếu dữ liệu nằm trong thư mục lồng nhau hoặc có symbolic link, cần kiểm tra thêm theo policy và filesystem provider. `normalize()` chỉ xử lý thành phần `.`/`..` trong chuỗi path; nó không tự giải quyết mọi symbolic link hoặc race khi path bị thay đổi sau kiểm tra.

Storage root và thư mục quarantine/lock phải được tạo với quyền truy cập phù hợp, không cho người dùng không tin cậy tạo entry tùy ý bên trong.

## 20. Quy trình cleanup hai pha

Một quy trình cleanup có thể chia thành hai pha:

### Pha A: claim

1. Lấy candidate từ metadata/index.
2. Lấy lock ổn định cho data ID/generation.
3. Đọc lại metadata sau khi có lock.
4. Xác minh EXPIRED, `cleanupAfter` đã qua, không legal hold.
5. Xác minh không còn reference hoặc reader lease.
6. Ghi tombstone/cleanup intent bền vững.
7. Atomic move candidate vào quarantine.
8. Ghi audit event cho trạng thái QUARANTINED.

### Pha B: physical delete

1. Quét quarantine.
2. Xác minh candidate thuộc cleanup worker và đã có claim record.
3. Xác minh policy không yêu cầu restore.
4. Xóa cây file không theo symbolic link.
5. Ghi kết quả xóa và giữ tombstone theo retention.
6. Cập nhật metric dung lượng đã thu hồi.

Nếu crash sau khi ghi tombstone/cleanup intent nhưng trước atomic move, recovery đọc intent và tiếp tục claim. Nếu crash sau atomic move, quarantine sweeper tiếp tục xóa. Nếu crash giữa lúc xóa cây, lần chạy sau tiếp tục xóa các entry còn lại. Mọi bước cần idempotent: gọi lại không làm hỏng trạng thái đã hoàn tất.

## 21. Ví dụ claim vào quarantine bằng atomic move

Đoạn code sau giả định candidate đã được xác minh EXPIRED, không còn reference/lease và caller đang giữ exclusive lock của data ID:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

Path moveToQuarantine(Path candidate, Path quarantineRoot,
                      String dataId) throws IOException {
    Files.createDirectories(quarantineRoot);

    String claimName = dataId + "-" + UUID.randomUUID();
    Path destination = quarantineRoot.resolve(claimName);

    try {
        return Files.move(candidate, destination,
                StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
                "Atomic quarantine move is not supported; defer cleanup",
                unsupported);
    }
}
~~~

Quarantine nên ở cùng filesystem với candidate; nếu khác filesystem, atomic move thường không thực hiện được. Tên đích dùng token duy nhất để giảm khả năng đụng tên. Caller vẫn cần giữ lock và ghi claim/audit metadata theo protocol. Nếu move thất bại vì file đang mở hoặc provider từ chối, không xóa trực tiếp candidate; để lần cleanup sau thử lại.

`ATOMIC_MOVE` có chi tiết phụ thuộc provider khi target đã tồn tại. Dùng thư mục quarantine có quyền truy cập chặt, tên claim duy nhất và xử lý collision như lỗi cần điều tra. Không giả định mọi provider có cùng semantics.

Atomic move bảo đảm thay đổi tên/path được thực hiện như một thao tác nguyên tử theo hỗ trợ của provider; nó không tự chứng minh directory entry đã bền vững qua mất điện. Nếu durability của việc rename là yêu cầu, cần đồng bộ dữ liệu và metadata theo protocol của filesystem/OS triển khai. Java NIO không cung cấp cách force directory portable trên mọi provider, vì vậy phải kiểm thử và ghi rõ giới hạn durability của nền tảng.

## 22. Crash recovery cho lifecycle và cleanup

Các điểm crash điển hình:

| Crash point | Trạng thái có thể còn lại | Recovery |
|---|---|---|
| Sau khi tạo staging, trước khi ghi xong | TEMPORARY dở dang | Kiểm tra owner/lease; resume nếu protocol cho phép, nếu không thì expire sau grace period. |
| Sau khi ghi xong staging, trước publish | TEMPORARY hoàn chỉnh | Validate checksum/manifest rồi publish hoặc giữ để điều tra. |
| Sau khi publish ACTIVE, trước cleanup staging | ACTIVE cùng staging dư | Xác minh staging không còn là source cần recovery rồi cleanup. |
| Sau khi ghi EXPIRED, trước quarantine move | EXPIRED còn ở vị trí cũ | Cleanup worker thử claim lại dưới lock. |
| Sau khi ghi tombstone, trước move | Tombstone có, payload còn | Recovery tiếp tục move hoặc rollback theo quyết định đã ghi. |
| Sau atomic move, trước physical delete | QUARANTINED | Quarantine sweeper tiếp tục xóa. |
| Giữa lúc xóa cây | Một phần entry đã mất | Xóa tiếp các entry còn lại; thao tác phải idempotent. |
| Sau xóa payload, trước cập nhật metric | Payload mất, metric chưa cập nhật | Reconcile metric từ audit/tombstone; không tạo lại payload. |

Không dựa vào việc file có tồn tại hay không để suy ra commit. Cần commit marker, manifest, tombstone hoặc journal có thứ tự bền vững.

## 23. Backup, snapshot và retention độc lập

Dữ liệu active hết hạn không có nghĩa mọi bản backup của nó cũng hết hạn. Backup có thể cần tồn tại lâu hơn để đáp ứng recovery point, retention hoặc yêu cầu audit. Ngược lại, một yêu cầu xóa dữ liệu có thể cần được lan truyền đến backup theo chính sách riêng.

Tách ít nhất các vòng đời:

- Live data retention.
- Snapshot/generation retention.
- Incremental backup dependency.
- WAL/checkpoint retention.
- Export/download retention.
- Audit/tombstone retention.

Không xóa WAL chỉ vì segment đã cũ; cần xác minh checkpoint và recovery boundary. Không xóa base snapshot khi incremental backup mới vẫn phụ thuộc nó. Không xóa backup chỉ vì live generation đã bị cleanup.

Nếu restore backup cũ có thể làm dữ liệu đã xóa xuất hiện lại, recovery phải áp dụng tombstone/deletion log sau restore trước khi phục vụ traffic.

## 24. Legal hold và policy override

Một data item có thể đã hết TTL nhưng phải giữ lại do legal hold, tranh chấp, điều tra hoặc yêu cầu nghiệp vụ. Cleanup phải kiểm tra hold trước khi claim và kiểm tra lại ngay trước khi quarantine.

Legal hold nên có:

- ID/yêu cầu tạo hold.
- Người hoặc hệ thống phê duyệt.
- Thời điểm bắt đầu và kết thúc (nếu có).
- Phạm vi data ID/generation.
- Audit trail khi bật/tắt.

Nếu trạng thái hold không đọc được hoặc metadata mâu thuẫn, fail closed: không xóa. Không để một file sidecar mất hoặc lỗi parse làm hệ thống mặc định `legalHold=false`.

## 25. Phân biệt cache, temporary artifact và dữ liệu có thể rebuild

Ba loại này thường bị gộp nhầm:

| Loại | Đặc điểm | Quy tắc cleanup |
|---|---|---|
| Cache | Bản sao có thể tái tạo từ nguồn có thẩm quyền | Có thể expire theo TTL; rebuild khi cần; kiểm tra cache key/generation. |
| Temporary artifact | Kết quả trung gian của một job | Chỉ xóa khi job kết thúc/lease hết hạn và recovery không cần. |
| Rebuildable index | Dữ liệu phụ có thể dựng lại từ source generation | Chỉ xóa khi source vẫn còn và rebuild path đã được kiểm chứng. |

Không gọi một file là cache nếu nó là bản duy nhất của dữ liệu. Nếu nguồn có thẩm quyền đã bị xóa, cache tưởng như rebuildable có thể trở thành bản dữ liệu duy nhất còn lại.

## 26. Dọn dẹp định kỳ và quota

Cleanup thường chạy theo lịch hoặc khi storage vượt ngưỡng:

- Theo lịch: xử lý candidate theo batch, giới hạn tốc độ và tránh giờ tải cao.
- Theo quota: ưu tiên cache/temp đã hết hạn, sau đó xử lý expired data theo policy.
- Theo sự kiện: khi job hoàn tất, chuyển staging không cần thiết sang expired.

Không xóa active data chỉ để giải phóng dung lượng khi quota chạm ngưỡng. Nếu không có candidate an toàn, trả lỗi capacity, giảm nhận job mới hoặc mở rộng storage theo vận hành.

Một cleanup worker nên có:

- Batch size giới hạn.
- Rate limit để không tranh I/O với request.
- Retry/backoff khi lock bận hoặc filesystem lỗi.
- Dead-letter/quarantine cho metadata lỗi.
- Checkpoint để tiếp tục sau restart.
- Metric bytes scanned, candidates, skipped, deleted, reclaimed bytes và errors.

## 27. Quan sát và cảnh báo

Theo dõi:

- Tổng dung lượng ACTIVE theo data class.
- Dung lượng TEMPORARY/STAGING và tuổi của item cũ nhất.
- Số EXPIRED đang chờ cleanup.
- Dung lượng QUARANTINED và thời gian tồn tại.
- Số item bị skip do lease, legal hold hoặc references.
- Số lỗi lock/move/delete.
- Thời gian từ expire đến physical delete.
- Tỷ lệ cleanup thành công và số lần retry.
- Số orphan temporary file sau crash.
- Dung lượng backup và tombstone theo retention riêng.

Một hệ thống có nhiều dữ liệu EXPIRED không nhất thiết bị lỗi nếu cleanup bị pause theo policy; nhưng backlog tăng liên tục hoặc quarantine không giảm có thể báo hiệu thiếu quota, lock bị giữ, lỗi filesystem hoặc bug lifecycle.

Không chỉ đo số file. Một số ít file snapshot lớn có thể chiếm phần lớn dung lượng; metric nên có cả count và bytes.

## 28. Kiểm thử lifecycle và cleanup

Các test quan trọng:

1. ACTIVE không bao giờ bị cleanup dù mtime cũ.
2. TEMPORARY có lease hợp lệ được giữ lại.
3. TEMPORARY orphan chỉ expire sau grace period.
4. EXPIRED nhưng còn reference không bị claim.
5. EXPIRED có legal hold không bị xóa.
6. EXPIRED còn reader lease không bị xóa.
7. Clock bị lùi hoặc metadata timestamp lỗi khiến cleanup trì hoãn.
8. Hai cleanup worker cùng candidate chỉ một worker claim được.
9. Writer và cleanup tranh chấp cùng data ID không tạo trạng thái split-brain.
10. Crash trước/sau tombstone và atomic move có thể recovery.
11. Crash giữa recursive delete có thể chạy lại idempotent.
12. Symlink trong quarantine không dẫn cleanup ra ngoài root.
13. Atomic move không hỗ trợ khiến candidate được giữ lại và báo lỗi.
14. Backup restore áp dụng tombstone để không resurrect dữ liệu đã xóa.
15. Legal hold được bật trong lúc candidate chờ cleanup sẽ chặn claim.

Dùng `Clock` injectable để test thời gian mà không phải chờ TTL thật. Dùng thư mục test riêng và fault injection tại mỗi bước commit. Không test bằng cách xóa dữ liệu thật hoặc làm cạn storage của môi trường dùng chung.

## 29. Lỗi thường gặp

### Xóa file chỉ vì nằm trong thư mục temp

Tên thư mục không chứng minh owner đã dừng hoặc recovery không cần file. Kiểm tra metadata, lease và recovery state.

### Xóa ngay khi TTL vừa hết

Reader hoặc backup có thể còn phụ thuộc. Dùng EXPIRED, grace period, reference check và lease.

### Dùng mtime làm expiry duy nhất

Copy/restore và tác vụ không ghi byte làm mtime không phản ánh lifecycle. Dùng deadline trong metadata.

### Dùng PID làm bằng chứng owner đã chết

PID có thể được tái sử dụng. Dùng owner token, lease và lock protocol.

### Xóa lock file sau khi cleanup

Process khác có thể khóa một file object mới cùng tên trong khi process cũ vẫn giữ lock object cũ. Giữ lock path ổn định.

### Xóa backup cùng live data

Incremental backup hoặc recovery có thể còn phụ thuộc. Quản lý backup retention riêng.

### Dùng delete trực tiếp trên active directory

Crash giữa lúc xóa có thể làm trạng thái hiện hành bị thiếu một phần. Claim vào quarantine trước.

### Dùng recursive walk có FOLLOW_LINKS

Symlink có thể trỏ ra ngoài storage root. Không theo link khi cleanup nếu không có policy đặc biệt.

### Bỏ qua lỗi delete và vẫn đánh dấu DELETED

Payload có thể còn sót. Chỉ ghi hoàn tất sau khi xác minh xóa; giữ quarantine để retry.

## 30. Quy trình triển khai

1. Liệt kê data class và phân biệt active, temporary, cache, expired, backup, audit.
2. Định nghĩa state machine và nguồn metadata có thẩm quyền.
3. Xác định retention deadline, grace period, legal hold và backup policy.
4. Gắn owner token/lease cho temporary data.
5. Publish dữ liệu mới theo staging, validation và atomic pointer.
6. Khi retire, gỡ reference và ghi EXPIRED/tombstone theo commit protocol.
7. Chờ reader lease, recovery dependency và grace period.
8. Claim candidate bằng lock ổn định; đọc lại metadata sau khi lấy lock.
9. Atomic move vào quarantine trên cùng filesystem.
10. Xóa quarantine không theo symbolic link; giữ tombstone/audit.
11. Reconcile cleanup backlog và metric sau restart.
12. Kiểm thử crash, race, clock skew, backup restore và legal hold.

## Bài tập thực hành

Thiết kế lifecycle cho một kho snapshot có ba loại dữ liệu: snapshot hiện hành, staging snapshot và snapshot cũ. Định nghĩa metadata gồm data ID, generation, state, createdAt, expiresAt, cleanupAfter, owner token, reader lease và legal hold. Vẽ state transition và ghi rõ điều kiện để một snapshot được chuyển sang EXPIRED.

Viết Java service dùng `Clock` để tìm candidate đã hết hạn. Dùng `FileLock` trên lock file ổn định, re-read metadata sau khi lấy lock, kiểm tra references/lease/legal hold, ghi tombstone và chuyển candidate sang quarantine bằng `ATOMIC_MOVE`. Viết hàm xóa quarantine bằng `Files.walkFileTree` mặc định không theo symbolic link.

Chèn lỗi giả lập sau từng bước: ghi tombstone, move vào quarantine, xóa một phần cây thư mục và ghi audit completion. Restart cleanup worker và chứng minh mỗi trạng thái có thể tiếp tục an toàn, không xóa ACTIVE data, không xóa dữ liệu còn lease/legal hold và không resurrect payload khi restore backup cũ.
