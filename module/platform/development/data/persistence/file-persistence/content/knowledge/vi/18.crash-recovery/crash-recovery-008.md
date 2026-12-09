# Thiết kế chế độ chỉ đọc khi chưa thể bảo đảm tính nhất quán

Khi ứng dụng phát hiện dữ liệu có thể không nhất quán sau crash, nó cần quyết định có tiếp tục phục vụ hay không. Tiếp tục ghi trong lúc chưa biết trạng thái nào đã commit có thể làm hỏng thêm dữ liệu, ghi đè bằng một phiên bản cũ hoặc biến một lỗi có thể phục hồi thành mất dữ liệu lâu dài. Một lựa chọn an toàn là chuyển kho dữ liệu sang **chế độ chỉ đọc (read-only degraded mode)**: chặn mọi thay đổi, giữ nguyên bằng chứng để điều tra và chỉ cho phép đọc từ một trạng thái đã được xác minh.

Điểm quan trọng là read-only không tự làm dữ liệu trở nên nhất quán. Nếu ứng dụng không thể chứng minh một snapshot hoặc một prefix log hợp lệ, nó không nên trả dữ liệu một phần như thể đó là trạng thái đầy đủ. Khi không có view đáng tin cậy, trạng thái đúng là unavailable: từ chối cả đọc nghiệp vụ lẫn ghi cho đến khi phục hồi được dữ liệu.

Vì vậy, thiết kế cần phân biệt ba tình huống:

1. **Đã xác minh đầy đủ:** kho nhất quán, có thể phục vụ đọc và ghi.
2. **Có một view nhất quán đã xác minh nhưng không thể ghi an toàn:** phục vụ đọc từ view đó, chặn ghi.
3. **Không thể xác minh view nhất quán:** không phục vụ dữ liệu nghiệp vụ; giữ kho ở trạng thái cách ly/unavailable để phục hồi.

## Vì sao cần read-only degraded mode?

Giả sử ứng dụng dùng append-only log, index và manifest. Sau một lần mất điện, quá trình khởi động phát hiện:

- Log có một frame cuối bị cắt cụt.
- Index snapshot có checksum hợp lệ nhưng checkpoint vượt quá durable log tail.
- Manifest hiện hành tham chiếu một generation thiếu một tệp.

Nếu ứng dụng vẫn mở writer và nhận lệnh cập nhật, nó có thể append sau một tail không hợp lệ, làm mất khả năng phân biệt byte cũ và byte mới. Nếu nó tự dựng lại index bằng dữ liệu chưa xác minh, nó có thể công bố trạng thái sai rồi ghi tiếp. Một khi dữ liệu mới đã được append hoặc index đã được publish, việc khôi phục về trạng thái trước sự cố khó hơn nhiều.

Read-only mode bảo vệ kho khỏi các thay đổi tiếp theo trong khi:

- Cho phép quản trị viên hoặc hệ thống giám sát xem trạng thái đã xác minh.
- Giữ log, snapshot, manifest và tệp tạm để phục vụ recovery.
- Cho phép xuất dữ liệu đáng tin cậy hoặc tạo bản sao phục vụ chẩn đoán theo chính sách.
- Trả lời rõ rằng dịch vụ đang degraded và ghi bị tạm dừng.
- Ngăn background job, compaction hoặc cleanup vô tình thay đổi bằng chứng.

Nó đặc biệt hữu ích khi ứng dụng có thể đọc một generation đã commit trước đó, nhưng chưa thể bảo đảm rằng generation mới nhất có thể được publish an toàn.

## Read-only không có nghĩa là “đọc bất kỳ dữ liệu nào”

Một chế độ chỉ đọc chỉ an toàn khi dữ liệu được phục vụ có ranh giới tin cậy rõ ràng. Không được chỉ bắt lỗi ghi rồi tiếp tục đọc mọi tệp đang có.

Ví dụ:

| Tình trạng sau crash | Có thể phục vụ read-only? | Điều kiện |
|---|---|---|
| CURRENT trỏ đến generation cũ đã xác minh; generation mới chỉ là staging | Có | Reader pin đúng generation cũ; staging bị bỏ qua |
| Snapshot hợp lệ tại sequence S; log sau S có tail cuối chưa hoàn chỉnh | Có thể | Dùng snapshot S và chỉ prefix log sau S đã xác minh; không áp dụng frame dở dang |
| Log có checksum sai ở giữa, snapshot cũ hợp lệ | Có thể ở checkpoint cũ | Snapshot cũ và mọi dependency của nó vẫn còn, được xác minh độc lập |
| Index hỏng nhưng log đầy đủ và hợp lệ | Có thể sau rebuild an toàn | Rebuild index trong vùng riêng hoặc bản sao; không sửa kho gốc khi đang degraded |
| Manifest hiện hành hỏng, không có manifest/commit record nào chứng minh generation active | Không | Không đoán generation dựa vào tên file hoặc timestamp |
| Nhiều tệp đang ở các phiên bản khác nhau, không có commit point chung | Không | Không thể chứng minh một bộ dữ liệu nhất quán |
| Không xác định được writer khác còn đang ghi hay không | Chưa thể | Phải fence hoặc xác minh quyền sở hữu trước khi đọc snapshot ổn định |

Nếu chỉ có một phần dữ liệu hợp lệ, có thể cung cấp một API chẩn đoán riêng để trả thông tin về phần đó. Không được trả kết quả nghiệp vụ thiếu bản ghi mà không đánh dấu rõ phạm vi và checkpoint. Với API thông thường, tốt hơn là từ chối thay vì tạo cảm giác dữ liệu đầy đủ.

## Phân biệt lỗi consistency và lỗi availability

Read-only mode giải quyết khả năng ghi khi chưa an toàn. Nó không bảo đảm mọi truy vấn đọc đều có kết quả đúng.

- **Consistency uncertainty:** chưa xác định được trạng thái nào đã commit hoặc các tệp có khớp nhau không.
- **Write safety uncertainty:** trạng thái đọc đã xác minh, nhưng không thể bảo đảm thao tác ghi mới sẽ không làm hỏng kho.
- **Availability failure:** không có snapshot/prefix nào đủ tin cậy để phục vụ truy vấn.
- **Durability uncertainty:** thao tác publish có thể đã xảy ra trong tiến trình đang chạy nhưng độ bền sau power loss chưa được xác nhận.

Một ví dụ là CURRENT đã được atomic move sang generation mới, nhưng thao tác đồng bộ directory metadata sau đó thất bại. Trong tiến trình đang chạy, pointer mới đã được publish về mặt logic; tuy nhiên, sau mất điện không thể khẳng định directory entry mới bền vững theo hợp đồng. Không nên trả “chưa commit” rồi retry như transaction mới. Hãy tra transaction ID, giữ read-only hoặc outcome-unknown cho đến khi xác minh trạng thái.

## Mô hình trạng thái của storage service

Không nên biểu diễn toàn bộ trạng thái bằng một boolean readOnly. Ứng dụng cần phân biệt giai đoạn khởi động, recovery, hoạt động bình thường, degraded và unavailable:

| Trạng thái | Đọc nghiệp vụ | Ghi nghiệp vụ | Ý nghĩa |
|---|---|---|---|
| STARTING | Chưa | Chưa | Đang mở kho và kiểm tra cấu hình |
| RECOVERING | Chưa, trừ API chẩn đoán riêng | Chưa | Đang scan log, xác minh snapshot/journal |
| READY_READ_WRITE | Có | Có | Đã xác minh consistency và write protocol |
| READY_READ_ONLY | Có, từ view đã xác minh | Không | Có committed view an toàn nhưng không thể ghi an toàn |
| UNAVAILABLE | Không | Không | Không có view đủ tin cậy để phục vụ |
| STOPPING | Theo chính sách shutdown | Không nhận ghi mới | Đang đóng kho |

Các chuyển trạng thái điển hình:

~~~text
STARTING
   |
   v
RECOVERING
   |
   +-- full consistency + writer safe --> READY_READ_WRITE
   |
   +-- verified view, writer unsafe ---> READY_READ_ONLY
   |
   +-- no verified view --------------> UNAVAILABLE

READY_READ_WRITE
   |
   +-- detected write-safety issue ---> READY_READ_ONLY
   |
   +-- consistency cannot be proven --> UNAVAILABLE

READY_READ_ONLY
   |
   +-- restart/explicit verified recovery --> RECOVERING
~~~

Trong một tiến trình, READY_READ_ONLY nên là trạng thái fail-closed: không tự chuyển về read-write chỉ vì lỗi I/O tạm thời biến mất. Việc mở ghi lại cần một quy trình recovery hoặc restart đã xác minh đầy đủ. Nếu hệ thống hỗ trợ phục hồi trực tuyến, nó phải có protocol riêng để xác minh lại mọi invariant trước khi bật writer.

## Điều kiện để vào read-only mode

Có thể kích hoạt read-only khi một trong các điều kiện sau xảy ra:

- Recovery không thể hoàn tất write-ahead log hoặc xác định transaction commit, nhưng có snapshot cũ đã xác minh.
- Có lỗi I/O khi force, rename hoặc publish manifest khiến kết quả commit không xác định.
- Không lấy được lock liên tiến trình cần thiết để bảo đảm một writer duy nhất.
- FileStore chuyển sang trạng thái read-only, đầy dung lượng hoặc báo lỗi ghi.
- Index cần rebuild nhưng thao tác rebuild tại chỗ không an toàn; có thể đọc từ log hoặc snapshot đã xác minh.
- Một consistency check phát hiện invariant không khớp, nhưng một generation trước đó vẫn được chứng minh hợp lệ.
- Phiên bản schema mới chưa thể migrate an toàn, nhưng reader tương thích vẫn đọc được snapshot cũ.

Không phải mọi lỗi đều cho phép read-only. Nếu checksum sai ở giữa log và không có snapshot cũ hợp lệ, ứng dụng phải chuyển sang UNAVAILABLE. Nếu không chắc process khác có thể ghi vào cùng tệp, cần fence process đó trước khi coi một snapshot là ổn định.

### Chuyển read-only càng sớm càng tốt

Khi phát hiện lỗi có thể làm mất consistency, trình tự nên là:

1. Ngừng nhận request ghi mới.
2. Chặn các đường ghi nền như compaction, index rebuild tại chỗ, cleanup, migration và scheduled job.
3. Chờ hoặc hủy an toàn các thao tác đang chạy; xác định kết quả của từng transaction in-flight.
4. Đóng writer channel hoặc đưa writer vào trạng thái fenced.
5. Phối hợp với process khác để bảo đảm không còn writer bên ngoài.
6. Chốt reason code và checkpoint/generation cuối đã xác minh.
7. Chuyển trạng thái sang READY_READ_ONLY nếu có view đọc tin cậy; nếu không, chuyển UNAVAILABLE.
8. Phát health/metrics/alert để người vận hành biết dịch vụ đang degraded.

Không chỉ đổi một biến readOnly = true trong khi một writer khác vẫn có thể append. Chuyển mode phải đồng bộ với admission gate và vòng đời writer.

## Những thao tác phải bị chặn

Read-only phải áp dụng ở cấp storage service, không chỉ ẩn nút hoặc tắt endpoint ghi. Tất cả đường dẫn thay đổi dữ liệu phải đi qua cùng một gate:

- Tạo, cập nhật và xóa entity.
- Append log, ghi journal và commit marker.
- Cập nhật index hoặc metadata checkpoint.
- Compaction, segment rotation và snapshot publish.
- Migration schema hoặc format.
- Cleanup tệp tạm, generation cũ hoặc tombstone.
- Background retry và repair job.
- Đồng bộ dữ liệu từ replica hoặc import batch.
- Tác vụ quản trị có thể thay đổi nội dung kho.

Các thao tác đọc như query, export snapshot đã xác minh và health check có thể tiếp tục theo chính sách. Một API chẩn đoán có thể đọc raw file nhưng phải đánh dấu là dữ liệu thô, không phải kết quả nghiệp vụ đã được xác minh.

Một số hoạt động của hệ điều hành như cập nhật access time có thể xảy ra khi đọc; đó không phải thao tác ghi nghiệp vụ do storage engine chủ động thực hiện. Nếu yêu cầu pháp lý hoặc forensic cần giữ byte-for-byte metadata, cần cấu hình mount/FileStore phù hợp và làm việc trên bản sao forensic.

## Chặn writer trong cùng JVM

Để chuyển từ read-write sang read-only an toàn, cần đợi mọi mutation đang chạy hoàn tất hoặc được xử lý outcome. Một ReentrantReadWriteLock có thể đóng vai trò admission gate:

- Mỗi mutation giữ read lock của gate trong suốt thời gian chờ commit.
- Chuyển sang read-only lấy write lock; thao tác này đợi các mutation đã vào trước đó thoát.
- Khi đã lấy được write lock, cập nhật mode và reason.
- Mutation mới chỉ có thể tiếp tục sau khi nhả gate; lúc đó chúng thấy mode read-only và bị từ chối.

Khóa gate không thay thế single-writer queue hoặc FileLock. Nó chỉ điều phối các đường mutation trong một JVM.

~~~java
import java.io.IOException;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

enum StoreMode {
    STARTING,
    RECOVERING,
    READY_READ_WRITE,
    READY_READ_ONLY,
    UNAVAILABLE,
    STOPPING
}

final class ReadOnlyStoreException extends IOException {
    ReadOnlyStoreException(String message) {
        super(message);
    }
}

record VerifiedReadView(String generationId, long checkpointSequence) {}

final class StoreAdmission {
    private final ReentrantReadWriteLock gate =
        new ReentrantReadWriteLock(true);
    private final Lock mutationPermit = gate.readLock();
    private final Lock observationPermit = gate.readLock();
    private final Lock transitionPermit = gate.writeLock();

    private volatile StoreMode mode = StoreMode.STARTING;
    private volatile String reason = "startup";
    private volatile VerifiedReadView readView;

    void beginRecovery() {
        transitionPermit.lock();
        try {
            if (mode != StoreMode.STARTING
                    && mode != StoreMode.READY_READ_ONLY) {
                throw new IllegalStateException(
                    "Không thể bắt đầu recovery từ mode=" + mode);
            }
            mode = StoreMode.RECOVERING;
            reason = "recovery_in_progress";
            readView = null;
        } finally {
            transitionPermit.unlock();
        }
    }

    void completeVerifiedRecovery() {
        transitionPermit.lock();
        try {
            if (mode != StoreMode.RECOVERING) {
                throw new IllegalStateException(
                    "Store không ở trạng thái RECOVERING");
            }
            mode = StoreMode.READY_READ_WRITE;
            reason = "verified";
            readView = null;
        } finally {
            transitionPermit.unlock();
        }
    }

    <T> T mutate(IoSupplier<T> operation) throws IOException {
        mutationPermit.lock();
        try {
            if (mode != StoreMode.READY_READ_WRITE) {
                throw new ReadOnlyStoreException(
                    "Store không nhận ghi: mode=" + mode
                    + ", reason=" + reason);
            }
            // Phải đợi đến khi transaction hoàn tất/đã biết outcome
            // trước khi nhả permit.
            return operation.get();
        } finally {
            mutationPermit.unlock();
        }
    }

    void enterReadOnly(
            String failureReason,
            VerifiedReadView verifiedView) {
        if (verifiedView == null
                || verifiedView.generationId() == null
                || verifiedView.generationId().isBlank()
                || verifiedView.checkpointSequence() < 0) {
            throw new IllegalArgumentException(
                "Cần một read view đã xác minh");
        }
        transitionPermit.lock();
        try {
            if (mode != StoreMode.READY_READ_WRITE
                    && mode != StoreMode.RECOVERING) {
                throw new IllegalStateException(
                    "Không thể chuyển sang read-only từ mode=" + mode);
            }
            readView = verifiedView;
            mode = StoreMode.READY_READ_ONLY;
            reason = failureReason;
        } finally {
            transitionPermit.unlock();
        }
    }

    void enterUnavailable(String failureReason) {
        transitionPermit.lock();
        try {
            readView = null;
            mode = StoreMode.UNAVAILABLE;
            reason = failureReason;
        } finally {
            transitionPermit.unlock();
        }
    }

    StoreMode mode() {
        return mode;
    }

    String reason() {
        return reason;
    }

    VerifiedReadView readView() {
        observationPermit.lock();
        try {
            if (mode != StoreMode.READY_READ_ONLY || readView == null) {
                throw new IllegalStateException(
                    "Không có read view chỉ đọc đã xác minh");
            }
            return readView;
        } finally {
            observationPermit.unlock();
        }
    }

    @FunctionalInterface
    interface IoSupplier<T> {
        T get() throws IOException;
    }
}
~~~

Ví dụ là gate ở mức tiến trình. Trong triển khai thực tế, operation.get() phải đợi future/receipt commit thay vì chỉ enqueue request rồi trả về. Nếu nhả permit ngay sau enqueue, chuyển mode có thể xảy ra trong khi request vẫn đang chờ và writer vẫn có thể ghi sau khi store đã báo read-only.

enterReadOnly yêu cầu một VerifiedReadView đã xác minh và lưu generation/checkpoint mà reader được phép sử dụng. Nếu không có view như vậy, supervisor phải gọi enterUnavailable; không được tạo một read view rỗng để tiếp tục phục vụ.

Không gọi enterReadOnly() đồng bộ từ bên trong operation đang giữ mutationPermit vì đó là thao tác nâng read lock lên write lock và có thể tự deadlock. Hãy gửi tín hiệu cho supervisor; sau khi mutation thoát gate, supervisor mới thực hiện transition. completeVerifiedRecovery() chỉ được gọi sau khi recovery đã xác minh đầy đủ manifest, log, index, invariant và quyền sở hữu writer; không gọi nó chỉ vì lỗi I/O đã biến mất.

Nếu writer là thread riêng, transition phải đóng admission, chờ các command đã nhận hoàn tất hoặc phân loại outcome, rồi dừng writer. Các request đang pending nhưng chưa commit phải được từ chối hoặc trả trạng thái retryable/outcome-unknown theo transaction ID.

Khi mở file để phục vụ read-only, chỉ cấp quyền đọc cho channel và không giữ một channel ghi mở ở background:

~~~java
try (FileChannel channel = FileChannel.open(
        verifiedGenerationFile,
        StandardOpenOption.READ)) {
    // Đọc từ generation đã xác minh.
}
~~~

Quyền mở READ trên channel không tự chặn process khác sửa file. Generation được phục vụ phải bất biến theo protocol, và mọi writer khác phải được fence hoặc điều phối bằng lock/coordinator. Nếu cần rebuild index hay truncate log, hãy ghi kết quả vào staging/bản sao riêng; không biến thao tác repair thành một đường ghi ngầm vào store đang báo read-only.

## Phối hợp writer ở process khác

Khóa JVM không ngăn process khác ghi cùng tệp. Nếu nhiều process có thể mở kho, read-only mode chỉ có hiệu lực khi mọi writer được fence.

Các cách phối hợp:

- Dùng một lock file ổn định với FileLock; mọi writer phải giữ exclusive lock trong suốt vòng đời ghi hoặc vùng commit được định nghĩa.
- Có một storage coordinator/service duy nhất sở hữu quyền ghi; các process khác chỉ gửi request qua IPC/RPC.
- Dùng lease có fencing token/epoch tăng đơn điệu để writer cũ không thể tiếp tục commit sau khi quyền sở hữu đã chuyển.
- Khi recovery không lấy được quyền sở hữu, không tự giả định process khác đã chết; chuyển unavailable hoặc chờ theo deadline.

FileLock là advisory và chỉ phối hợp các process tuân thủ. Nếu một writer không dùng lock, nó vẫn có thể sửa file. Khi cần read-only vì nghi ngờ consistency, hãy xác minh lock ownership và fencing trước khi mở generation để phục vụ.

Một lease hết hạn không tự ngăn process cũ tiếp tục chạy. Fencing token cần được kiểm tra ở commit point; writer mang token cũ phải bị từ chối. Với file store đơn giản, một writer daemon duy nhất thường dễ kiểm soát hơn nhiều process cùng ghi.

## Chọn dữ liệu nào được phép đọc?

Khi vào read-only, ứng dụng phải xác định một read view cụ thể:

### View từ generation đã commit

Nếu CURRENT trỏ đến generation đã được publish và mọi tệp trong generation xác minh được, pin generation đó và chỉ đọc từ nó. Các generation staging hoặc generation chưa được manifest tham chiếu phải bị bỏ qua.

### View từ snapshot checkpoint

Nếu log tail bị cắt cụt nhưng snapshot tại S còn hợp lệ, có thể phục vụ snapshot tại S. Nếu có prefix log hợp lệ sau S, có thể replay prefix đó vào một view tạm; chỉ phục vụ khi mọi frame trong prefix được xác minh và không có lỗ hổng sequence/transaction.

### View từ backup

Backup chỉ được dùng nếu có manifest/checkpoint và quy trình xác minh tính toàn vẹn. Ghi rõ thời điểm và sequence của backup để API/ops biết dữ liệu có thể stale đến đâu. Không trộn backup của index với log hiện tại nếu không chứng minh được chúng cùng generation.

### Không có view đáng tin cậy

Chuyển UNAVAILABLE. Không trả danh sách rỗng, số dư bằng 0 hoặc NOT_FOUND chỉ vì reader không thể mở dữ liệu. Những giá trị giả có thể khiến client thực hiện hành động nghiệp vụ sai.

## Hợp đồng API khi ở read-only

Client cần biết dịch vụ đang chỉ đọc và có thể thử lại sau. Không được trả thành công cho lệnh ghi đã bị từ chối.

Ví dụ với HTTP:

| Request | Hành vi |
|---|---|
| GET trên view đã xác minh | Trả dữ liệu cùng trạng thái degraded/checkpoint nếu cần |
| POST/PUT/PATCH/DELETE | Từ chối trước side effect; thường dùng 503 Service Unavailable hoặc mã domain riêng |
| Lệnh ghi đã được nhận trước khi chuyển mode | Trả receipt nếu đã commit; nếu chưa rõ outcome, yêu cầu tra transaction ID |
| Health/liveness | Process còn sống có thể trả healthy về liveness |
| Health/readiness | Báo not-ready hoặc degraded theo policy triển khai |
| Export dữ liệu | Chỉ export generation/checkpoint đã xác minh và gắn metadata nguồn |

503 thường phù hợp khi dịch vụ tạm thời không thể nhận ghi; Retry-After có thể hướng dẫn client chờ. 423 Locked đôi khi được dùng cho tài nguyên bị khóa, nhưng read-only do recovery không nhất thiết là một lock HTTP. Hãy chọn mã ổn định theo hợp đồng API hiện có và trả error code máy đọc được, ví dụ STORE_READ_ONLY.

Response đọc có thể mang metadata:

~~~json
{
  "data": {"...": "..."},
  "storeMode": "READ_ONLY",
  "consistency": "VERIFIED_SNAPSHOT",
  "checkpointSequence": 120450,
  "generation": "gen-0042",
  "degradedReason": "LOG_TAIL_INCOMPLETE"
}
~~~

Không trả consistency VERIFIED_SNAPSHOT nếu trạng thái chỉ là dữ liệu salvage chưa được xác minh. Nếu dữ liệu có thể stale, cung cấp checkpoint/age để client không hiểu nhầm là trạng thái mới nhất.

## Ghi nhận reason code và khả năng quan sát

Không nên chỉ log một thông báo chung “storage read-only”. Hãy lưu reason code ổn định và metadata phục vụ chẩn đoán:

| Reason code | Ý nghĩa | Hướng xử lý |
|---|---|---|
| RECOVERY_INCOMPLETE | Recovery chưa xác định xong trạng thái | Tiếp tục recovery trên bản sao hoặc dừng service |
| LOG_TAIL_INCOMPLETE | Frame cuối bị cắt cụt | Xác minh prefix hợp lệ và truncate trên maintenance copy |
| CHECKSUM_MISMATCH | Checksum frame/snapshot không khớp | Cách ly, so sánh backup |
| MANIFEST_MISMATCH | Manifest và generation không khớp | Xác minh commit point/backup |
| INDEX_REBUILD_REQUIRED | Index không đáng tin cậy | Rebuild trong staging hoặc bản sao |
| LOCK_UNAVAILABLE | Không chứng minh được quyền sở hữu writer | Fence writer hoặc chuyển unavailable |
| FORCE_FAILED | Không xác nhận được durability | Outcome unknown; tra transaction ID |
| FILESYSTEM_READ_ONLY | FileStore không cho ghi | Chỉ đọc view đã xác minh |
| DISK_FULL | Không đủ dung lượng để ghi an toàn | Chặn ghi, giải phóng dung lượng theo quy trình |
| SCHEMA_UNSUPPORTED | Không có writer/reader tương thích | Giữ read-only nếu reader cũ vẫn hợp lệ |

Metrics nên gồm:

- Số lần chuyển sang read-only/unavailable.
- Thời điểm và reason code gần nhất.
- Generation/checkpoint đang được phục vụ.
- Số request ghi bị từ chối.
- Số transaction in-flight tại thời điểm transition.
- Số reader đang pin generation cũ.
- Thời gian ở degraded mode.
- Số lần recovery/rebuild thất bại.
- Dung lượng đĩa và lỗi force/rename.

Không ghi payload nhạy cảm hoặc toàn bộ dữ liệu record vào log chẩn đoán. Giữ lại offset, sequence, transaction ID và checksum cần thiết để điều tra.

## Bảo vệ bằng chứng và quy trình sửa chữa

Khi đã chuyển read-only vì nghi ngờ hỏng dữ liệu, không nên tự động sửa file gốc trong lúc đang phục vụ reader. Một quy trình sửa chữa an toàn thường là:

1. Ngừng writer và xác minh không có process nào còn giữ quyền ghi.
2. Ghi lại reason code, generation, sequence, offset và trạng thái lock.
3. Tạo bản sao forensic hoặc backup của toàn bộ store, gồm log, index, manifest, journal và file tạm.
4. Tính checksum bản sao và lưu metadata thời điểm thu thập.
5. Chạy scan/recovery trên bản sao hoặc thư mục staging riêng.
6. So sánh với backup/replica và xác định prefix/generation cuối đã commit.
7. Tạo generation phục hồi mới, xác minh invariant xuyên tệp.
8. Force dữ liệu, publish manifest theo protocol.
9. Chạy consistency checks và restart thử trên bản phục hồi.
10. Chỉ mở lại read-write sau khi recovery report xác nhận đầy đủ.

Nếu cần truncate tail, rebuild index hoặc migrate format, hãy thực hiện trên bản sao/staging trước. Không xóa byte hỏng hoặc file orphan trước khi đã lưu evidence, trừ khi quy trình vận hành có căn cứ rõ ràng và được phê duyệt.

## Không tự động chuyển lại read-write

Một lỗi ghi tạm thời biến mất không chứng minh kho đã nhất quán. Ví dụ, force() thất bại có thể để lại outcome không xác định; retry ghi mới ngay có thể tạo event trùng. Một manifest có checksum sai không trở nên hợp lệ chỉ vì lần đọc sau không còn báo lỗi.

Quy trình trở lại read-write nên yêu cầu:

- Xác minh store ID và generation.
- Xác minh manifest, snapshot, log frame và checksum.
- Xác định sequence/offset cuối đã commit.
- Replay đầy đủ phần log cần thiết.
- Kiểm tra index khớp dữ liệu và các invariant nghiệp vụ.
- Xác minh không còn writer cũ hoặc lease/fencing token lỗi thời.
- Xác minh FileStore có thể ghi, force và publish theo durability contract.
- Ghi recovery report và mở writer mới với checkpoint đã xác định.

Có thể triển khai bằng restart có kiểm soát: process khởi động ở RECOVERING, hoàn tất toàn bộ checks rồi mới chọn READY_READ_WRITE. Nếu không đạt, nó tiếp tục ở read-only hoặc unavailable. Không để một health check đơn giản tự đổi mode.

## Kiểm thử read-only mode

Các ca kiểm thử cần chứng minh rằng khi consistency chưa được bảo đảm, không có đường ghi nào lọt qua:

1. Recovery tìm thấy snapshot hợp lệ nhưng log tail bị cắt; chỉ đọc snapshot/prefix được xác minh và từ chối ghi.
2. Manifest hiện hành thiếu file; nếu có generation trước đã xác minh thì phục vụ generation đó read-only; nếu không thì unavailable.
3. Checksum sai giữa log và không có snapshot phù hợp; không trả dữ liệu nghiệp vụ một phần.
4. Một request ghi đang chạy khi transition bắt đầu; transition chờ transaction hoàn tất hoặc xác định outcome trước khi báo read-only.
5. Request ghi mới đến sau transition; bị từ chối trước khi enqueue hoặc thay đổi byte.
6. Background compaction, cleanup, index rebuild và migration đều bị chặn.
7. Process thứ hai cố ghi; lock/fencing ngăn writer cũ tiếp tục.
8. Lỗi force sau append; transaction được đánh dấu outcome unknown và retry tra cùng ID.
9. API GET trả checkpoint/generation đúng; API write trả error code ổn định.
10. Readiness báo degraded/unavailable đúng policy; liveness vẫn phản ánh process còn chạy.
11. Restart từ read-only mode chạy recovery lại và chỉ bật read-write sau khi mọi invariant đạt.
12. Export trong read-only chỉ lấy generation đã xác minh, không sửa store nguồn.

Nên dùng fault injection để gây lỗi tại từng điểm ghi/force/rename và kiểm tra byte trên đĩa sau khi mở process mới. Test chỉ mock readOnly=true không đủ chứng minh writer queue, background task và process khác đều bị fence.

## Quy trình quyết định chế độ

1. **Dừng nhận ghi:** đóng admission gate ngay khi phát hiện lỗi ảnh hưởng consistency hoặc durability.
2. **Đợi transaction in-flight:** xác định đã commit, chưa commit hay outcome unknown.
3. **Fence mọi writer:** gồm thread trong JVM, process khác và background task.
4. **Xác minh read view:** tìm generation/snapshot/prefix cuối đã commit và kiểm tra mọi dependency.
5. **Chọn mode:** view hợp lệ thì READY_READ_ONLY; không có view đáng tin cậy thì UNAVAILABLE.
6. **Thông báo rõ:** reason code, checkpoint, generation và giới hạn dữ liệu được phục vụ.
7. **Bảo vệ evidence:** giữ log, journal, manifest, file tạm và backup.
8. **Sửa trên staging:** rebuild/truncate/restore mà không làm thay đổi view đang phục vụ.
9. **Kiểm tra lại:** consistency, durability, lock ownership và schema.
10. **Mở ghi có kiểm soát:** chỉ chuyển read-write sau recovery được xác minh.

## Kết luận

Read-only degraded mode là hàng rào bảo vệ khi ứng dụng chưa thể bảo đảm ghi mới sẽ giữ được tính nhất quán. Nó chỉ nên phục vụ dữ liệu từ một generation, snapshot hoặc prefix đã xác minh; nếu không có read view đáng tin cậy thì phải chuyển unavailable thay vì trả dữ liệu thiếu như thể đầy đủ. Chuyển mode cần chặn admission, xử lý transaction in-flight, dừng background writer và fence process khác. Hãy gắn reason code/checkpoint vào health và response, giữ bằng chứng để phục hồi trên staging, và chỉ mở lại read-write sau khi xác minh manifest, log, index, invariant và durability. Như vậy, một sự cố được giới hạn trong trạng thái degraded có kiểm soát thay vì lan thành hỏng dữ liệu do tiếp tục ghi.
