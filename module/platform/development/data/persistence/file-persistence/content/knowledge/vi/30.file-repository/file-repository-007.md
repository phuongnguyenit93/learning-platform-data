# Tạo bản chụp và phục hồi bằng phát lại nhật ký

Một repository ghi dữ liệu vào file thường dùng nhật ký chỉ ghi nối tiếp (write-ahead log, WAL) làm nguồn sự thật và một bản chụp (snapshot) làm điểm bắt đầu để khôi phục nhanh. Nhật ký giữ lại các thay đổi theo thứ tự; snapshot lưu trạng thái đã áp dụng đến một sequence xác định. Khi ứng dụng khởi động lại, nó nạp snapshot rồi phát lại những bản ghi nhật ký đứng sau sequence đó.

Snapshot và WAL phải mô tả cùng một lịch sử. Nếu snapshot chứa một phần thay đổi nhưng manifest lại khai báo sequence thấp hơn, recovery sẽ áp dụng lặp. Nếu manifest khai báo sequence cao hơn trạng thái thật, recovery bỏ sót dữ liệu. Nếu xóa log trước khi snapshot được publish bền vững, có thể mất nguồn để dựng lại state.

Bài học này xây dựng một quy trình có thể kiểm tra: chụp một state nhất quán tại sequence S, lưu snapshot và manifest theo protocol ghi an toàn, giữ WAL bắt đầu từ S+1, sau đó phục hồi vào một generation tạm bằng cách replay đến high-watermark H. Chỉ publish state phục hồi sau khi kiểm tra đầy đủ sequence, checksum và invariant. Các ví dụ dùng Java 17 trở lên và tập trung vào một repository có một writer được điều phối.

## 1. Kịch bản và mục tiêu

Giả sử ứng dụng quản lý số dư ví. Mỗi thay đổi được ghi thành một event trong WAL:

- Nạp tiền vào ví.
- Trừ tiền khi thanh toán.
- Hoàn tiền.
- Đóng băng hoặc mở khóa ví.

Repository duy trì một state projection để đọc nhanh. Nếu process dừng, projection trong RAM mất đi. Thay vì đọc toàn bộ WAL từ đầu, ứng dụng nạp snapshot gần nhất rồi replay phần log còn lại.

Quy trình phải bảo đảm:

- Snapshot biểu diễn state nhất quán tại một sequence S.
- Manifest ghi chính xác S và nhận diện đúng snapshot generation.
- Snapshot chỉ được xem là hoàn tất sau khi payload, manifest và CURRENT đã được publish theo durability policy.
- WAL từ S+1 trở đi được giữ nguyên cho đến khi snapshot mới đã durable.
- Replay áp dụng các event theo sequence liên tục và xác minh checksum.
- Event đã áp dụng không bị áp dụng hai lần khi recovery chạy lại.
- Log thiếu, hỏng giữa chừng hoặc có sequence gap làm recovery dừng an toàn.
- State phục hồi được xác minh trước khi thay CURRENT hoặc mở writer.

## 2. Phân biệt ba sequence

Ba mốc sau có ý nghĩa khác nhau:

| Mốc | Ý nghĩa |
|---|---|
| durableSequence | Khi process còn chạy, sequence cao nhất mà lệnh force đã trả về thành công |
| appliedSequence | Sequence cao nhất đã được áp liên tục vào state projection |
| snapshotSequence | Sequence cao nhất được bao phủ trong snapshot đã xác minh |
| replayHighWatermark H | Sau restart, sequence cao nhất của dải frame/transaction liên tục, đầy đủ và hợp lệ được recovery chấp nhận |

Ví dụ:

~~~text
WAL durable:       1 ... 1200
State applied:    1 ... 1187
Snapshot contains: 1 ... 1100
~~~

Snapshot tại 1100 có thể được phục hồi bằng cách replay 1101 đến 1200. State projection hiện tại mới áp đến 1187 vì writer có thể đã force log nhưng chưa áp hết event vào projection. Snapshot mới nếu được chụp từ state projection chỉ được khai báo sequence 1187 sau khi state đã thực sự bao gồm toàn bộ event đến đó. Sau process crash, durableSequence trong RAM không còn; recovery tính H từ WAL và transaction marker đã kiểm tra. H không chứng minh caller đã nhận ACK.

Không lấy kích thước file WAL hoặc thời gian sửa file làm sequence. Sequence là metadata thuộc protocol ghi và được kiểm tra bằng nội dung record.

## 3. WAL là nguồn sự thật

WAL là nhật ký append-only. Mỗi record đại diện cho một thay đổi logic đã được serialize:

~~~text
magic
formatVersion
frameLength
sequence
operationId
eventType
payloadLength
payload
crc32c
~~~

Các field giúp reader xác định ranh giới frame, version, thứ tự và tính toàn vẹn. CRC32C phát hiện frame bị hỏng do ghi thiếu hoặc corruption ngẫu nhiên; nó không phải chữ ký chống sửa đổi có chủ đích. Nếu cần chống giả mạo, dùng MAC hoặc chữ ký với khóa được quản lý riêng.

Một frame phải có length giới hạn trước khi cấp phát bộ nhớ. Reader từ chối length âm, length vượt giới hạn, version không hỗ trợ, payload vượt frame hoặc sequence không hợp lệ. Không cấp phát byte array theo length chưa được validate.

## 4. Thứ tự append, force, apply và ACK

Với một writer duy nhất, protocol cho một event có thể là:

1. Xác thực command và operationId.
2. Gán sequence kế tiếp.
3. Serialize frame hoàn chỉnh.
4. Append toàn bộ frame vào WAL.
5. Gọi FileChannel.force(true) theo durability policy.
6. Áp event vào state projection và cập nhật appliedSequence.
7. Trả ACK cho caller.

ACK chỉ được gửi sau khi WAL đã force thành công và operation được ghi nhận theo contract. Nếu process dừng sau force nhưng trước ACK, event có thể được replay dù caller chưa biết kết quả. Caller phải retry bằng cùng operationId hoặc truy vấn receipt để reconcile.

Một frame hoàn chỉnh và CRC hợp lệ chứng minh byte có cấu trúc hợp lệ; nó không chứng minh caller đã nhận ACK. Không bỏ một frame hợp lệ chỉ vì không tìm thấy ACK ở client. Cũng không kết luận một operation thất bại chỉ vì kết nối bị ngắt trước khi phản hồi.

Với group commit, writer append nhiều frame rồi force một lần. Chỉ ACK những operation trong batch sau khi force thành công. Nếu process dừng trước force, một số byte vẫn có thể còn trên storage; frame hoàn chỉnh còn tồn tại vẫn có thể được replay theo protocol. Vì vậy client vẫn cần operationId để giải quyết kết quả chưa rõ. Không thể suy ra lệnh force đã trả về hay ACK đã được gửi chỉ từ việc frame còn đọc được sau restart.

## 5. Sequence và operationId

Sequence xác định thứ tự toàn cục trong một WAL. operationId xác định một yêu cầu nghiệp vụ để retry không tạo ra tác động thứ hai.

Ví dụ:

~~~java
import java.util.UUID;

record WalletCredited(
        long sequence,
        UUID operationId,
        String walletId,
        long amountMinor) {}
~~~

Writer phải kiểm tra operationId đã tồn tại hay chưa. Nếu operationId đã có cùng request digest, trả lại receipt cũ; nếu cùng ID nhưng payload khác, từ chối vì conflict. Snapshot nên giữ idempotency index hoặc receipt đủ để nhận biết các operation đã được xử lý.

Sequence vẫn tiến nếu WAL có một event hợp lệ nhưng event đó là retry đã được nhận diện như no-op theo operationId. Recovery phải ghi nhận sequence đã đọc để không tạo gap, dù business state không đổi.

## 6. Chụp state nhất quán tại sequence S

Snapshot phải lấy từ một state view nhất quán. Không copy tùy ý từng map trong khi writer đang sửa vì snapshot có thể chứa số dư mới nhưng thiếu event liên quan.

Có hai cách phổ biến:

**Cách đơn giản: pause ngắn.** Khóa vùng apply state, chờ mọi event đã chọn được áp liên tục, lấy appliedSequence làm S và serialize/copy state trong khi writer bị chặn. Cách này dễ hiểu nhưng thời gian pause có thể dài nếu state lớn.

**Cách online: immutable view hoặc copy-on-write.** Dưới apply lock, tạo một view bất biến của state tại S và pin các segment WAL cần thiết. Sau khi view được tạo, writer tiếp tục; snapshot serializer đọc view bất biến ở background.

Ví dụ hợp đồng:

~~~java
interface SnapshotOutput extends AutoCloseable {
    void write(byte[] bytes) throws java.io.IOException;
    long bytesWritten();
    String sha256();
    void force() throws java.io.IOException;
    @Override
    void close() throws java.io.IOException;
}

interface StateView extends AutoCloseable {
    long sequence();
    void writeTo(SnapshotOutput output) throws java.io.IOException;
    @Override
    void close();
}

interface StateProjector {
    StateView freezeAtAppliedSequence() throws java.io.IOException;
}
~~~

freezeAtAppliedSequence phải trả về một view bất biến và sequence tương ứng. Nếu implementation không có MVCC/copy-on-write, nó phải giữ lock trong suốt thời gian đọc state. Không trả một reference đến map mutable rồi giả định snapshot vẫn nhất quán.

## 7. Pin WAL trong lúc tạo snapshot

Giả sử snapshot bắt đầu tại S=1100. Trong khi serializer ghi snapshot, writer tiếp tục append sequence 1101, 1102 và các event mới. WAL từ S+1 phải được giữ lại cho đến khi snapshot publish thành công.

Log retention manager tạo một pin:

~~~text
snapshot job: snap-2026-04
base sequence: 1100
required WAL starts at: 1101
pin state: ACTIVE
~~~

Pin ngăn cleanup xóa segment cần thiết. Khi snapshot đã được xác minh và CURRENT mới đã được publish bền vững, pin của job có thể được giải phóng theo retention policy. Nếu snapshot thất bại, giữ WAL và hủy candidate; không tiến low watermark.

## 8. Cấu trúc thư mục

Một store có thể được tổ chức như sau:

~~~text
store/
  CURRENT
  CURRENT.previous
  snapshots/
    snap-0001000/
      state.bin
      manifest.yml
    snap-0001100/
      state.bin
      manifest.yml
  wal/
    wal-index
    segment-0001001-0002000.log
    segment-0002001-0003000.log
  recovery/
    restore-2026-04.tmp/
  locks/
    writer.lock
    snapshot.lock
~~~

CURRENT trỏ đến snapshot generation đang được dùng làm recovery base. Manifest chứa snapshotSequence và digest. WAL index mô tả các segment và dải sequence. Tên file chỉ mang tính minh họa; reader phải xác minh metadata bên trong thay vì tin tên file.

Không để snapshot mới ghi đè snapshot đang active. Mỗi snapshot tạo một generation ID duy nhất. CURRENT được cập nhật sau khi generation mới đã hoàn tất.

## 9. Snapshot manifest

Manifest phải đủ thông tin để xác định snapshot và WAL cần replay:

~~~yaml
manifestVersion: 1
storeId: wallet-store-01
snapshotId: snap-0001100
schemaVersion: 3
snapshotSequence: 1100
recordCount: 25000
payloadFile: state.bin
payloadBytes: 824192
payloadSha256: 4f...
walStartSequence: 1101
createdAt: 2026-04-12T10:30:00Z
state: COMPLETE
~~~

Manifest thật có thể chứa nhiều payload file, mỗi file có relative path, size và checksum. Path phải được validate để không thoát khỏi snapshot root. Không chấp nhận path tuyệt đối hoặc thành phần .. trong manifest không tin cậy.

storeId ngăn dùng nhầm snapshot của môi trường khác. Nếu restore để tạo clone, operator phải cấp storeId mới theo quy trình clone; không tự thay identity khi recovery tại chỗ.

## 10. Ghi snapshot bằng temp file

Với snapshot một file:

1. Tạo thư mục generation duy nhất.
2. Sync directory cha theo policy nếu việc tạo generation cần được bảo đảm qua crash.
3. Tạo state.bin.tmp bằng CREATE_NEW.
4. Serialize state view theo định dạng xác định.
5. Ghi hết ByteBuffer; xử lý short write.
6. Tính digest trên đúng byte được ghi.
7. Gọi force(true) trên file temp.
8. Đóng channel.
9. Đọc lại và validate header, record count, length và digest.
10. Atomic move temp thành state.bin.
11. Sync directory generation theo capability/policy của nền tảng.

Không ghi trực tiếp vào state.bin của snapshot đã publish. Nếu process dừng giữa lúc ghi temp, snapshot cũ vẫn còn nguyên và file temp có thể được nhận diện khi recovery.

Với snapshot nhiều file, force từng payload trước khi ghi manifest COMPLETE. Sau đó đồng bộ directory chứa payload và manifest theo thứ tự phụ thuộc của filesystem/provider. Java NIO không cung cấp directory sync portable cho mọi nền tảng; cần adapter đã được kiểm thử. FileChannel.force yêu cầu provider đẩy nội dung/metadata theo semantics API, nhưng không phải bằng chứng phổ quát rằng mọi thiết bị hoặc network storage đã ghi xuống media vật lý.

## 11. Publish manifest và CURRENT

Sau khi payload đã durable:

1. Ghi manifest tạm.
2. Force manifest file.
3. Atomic move thành manifest.yml.
4. Sync snapshot generation directory.
5. Lưu bản sao CURRENT hiện tại vào CURRENT.previous.<snapshotId>, force file và sync root directory.
6. Ghi CURRENT.next.<snapshotId> chứa snapshotId và manifest digest.
7. Force pointer tạm.
8. Atomic replace CURRENT theo semantics đã kiểm thử.
9. Sync root directory theo policy.
10. Chỉ lúc này báo snapshot published.

Nếu directory sync không được hỗ trợ nhưng policy yêu cầu, không tuyên bố snapshot durable. Nếu lỗi xảy ra sau khi CURRENT đã được thay, outcome là published-but-unconfirmed; phải đọc lại CURRENT và reconcile thay vì giả định snapshot cũ vẫn active.

ATOMIC_MOVE bảo đảm hành vi nguyên tử theo provider contract, nhưng semantics khi target đã tồn tại phụ thuộc implementation. Test replacement của CURRENT trên filesystem thực tế. Temp pointer phải nằm cùng filesystem với CURRENT. Nếu CURRENT.next.<snapshotId> đã tồn tại sau crash, đọc và xác minh nội dung; chỉ tái sử dụng khi khớp snapshotId và manifest digest.

## 12. Mẫu API cho snapshot coordinator

~~~java
import java.io.IOException;

record SnapshotResult(
        String snapshotId,
        long snapshotSequence,
        String manifestDigest) {}

interface SnapshotRepository {
    SnapshotResult createSnapshot(StateView view) throws IOException;
    SnapshotManifest loadAndVerify(String snapshotId) throws IOException;
}

record SnapshotManifest(
        String storeId,
        String snapshotId,
        int schemaVersion,
        long snapshotSequence,
        long recordCount,
        String payloadSha256,
        long payloadBytes) {}
~~~

SnapshotRepository chịu trách nhiệm serialize, force, manifest và publish. SnapshotCoordinator chịu trách nhiệm freeze state, pin WAL, theo dõi job và giải phóng pin sau khi commit. Không để StateProjector tự cập nhật CURRENT.

## 13. WAL segment và rotation

WAL thường được chia thành segment có giới hạn dung lượng. Mỗi segment có header gồm storeId, segmentId, firstSequence và formatVersion. Index hoặc manifest log ghi segment range và checksum.

Khi rotate:

1. Dừng append vào segment hiện tại dưới writer lock.
2. Force segment cũ và chốt lastSequence.
3. Tạo segment mới với firstSequence kế tiếp.
4. Ghi header, force file và sync WAL directory.
5. Cập nhật WAL index theo atomic replace.
6. Cho phép append vào segment mới.

Nếu crash giữa các bước, recovery đọc index và header thực tế để xác định segment hợp lệ. Không xóa segment cũ chỉ vì đã tạo file mới.

## 14. Xác định high-watermark H

Khi restore, cần biết sẽ replay đến đâu. H là sequence cao nhất của dải frame/transaction liên tục, đầy đủ và hợp lệ mà recovery chấp nhận. Đây là replay high-watermark sau restart, không phải bằng chứng caller đã nhận ACK hoặc lệnh force đã trả về trước crash.

Trong startup recovery, writer phải đang bị khóa. Reader quét WAL, xác minh segment index, frame và sequence để xác định H. Trong live restore, pause writer, drain operation đang chạy, force WAL, rồi chốt H. Với event một frame, frame hoàn chỉnh có CRC hợp lệ có thể được replay dù caller chưa nhận ACK. Với transaction nhiều frame, chỉ đưa transaction vào H sau COMMIT marker hợp lệ. Nếu H nhỏ hơn snapshotSequence S, source snapshot và WAL range không khớp; recovery phải dừng.

Không lấy H từ file size, modification time hoặc sequence lớn nhất trong tên segment. H phải được suy ra từ frame hợp lệ và metadata segment đã xác minh.


## 15. Quy trình phục hồi tổng thể

Phục hồi không ghi đè snapshot nguồn. Tạo một recovery generation riêng:

1. Đóng write gate và lấy recovery/writer lock.
2. Đọc CURRENT và chọn snapshot manifest hợp lệ.
3. Kiểm tra storeId, schemaVersion, payload size và checksum.
4. Nạp snapshot vào state trống của recovery generation.
5. Xác định H từ WAL đã xác minh.
6. Replay tuần tự từ S+1 đến H.
7. Kiểm tra sequence liên tục, CRC, operationId và invariant.
8. Persist state phục hồi thành generation mới có manifest sequence H.
9. Verify generation mới và publish CURRENT.
10. Chỉ mở writer sau khi directory sync và commit metadata hoàn tất.

Nếu recovery process dừng giữa chừng, có thể xóa recovery generation chưa publish và chạy lại từ snapshot S. Nếu muốn resume replay nhanh, checkpoint phải gắn với một state projection đã được persist bền vững; chỉ lưu lastSequence trong file riêng là không đủ.

## 16. Replay theo sequence

Giả sử snapshotSequence S=1100 và H=1187. Recovery phải đọc đúng các frame 1101 đến 1187 theo thứ tự.

~~~text
Snapshot state at 1100
       |
       v
WAL frame 1101
       |
       v
WAL frame 1102
       |
      ...
       |
       v
WAL frame 1187
       |
       v
Recovered state at 1187
~~~

Quy tắc:

- sequence = lastApplied + 1: áp dụng event.
- sequence lớn hơn lastApplied + 1: có gap, dừng recovery.
- sequence nhỏ hơn hoặc bằng lastApplied: chỉ bỏ qua khi protocol xác định đó là replay duplicate và identity/digest khớp; nếu không, báo corruption.
- Cùng operationId nhưng request digest khác: dừng vì conflict.
- CRC sai ở giữa log: dừng, không nhảy qua frame.
- Hết log trước H: báo thiếu dữ liệu, không mở writer.

## 17. Replay engine

Ví dụ dưới đây mô tả thuật toán, không phải một WAL decoder hoàn chỉnh:

~~~java
interface EventFrame {
    long sequence();
    String operationId();
    String requestDigest();
    boolean checksumValid();
}

interface EventReader {
    EventFrame next() throws java.io.IOException;
}

interface ReplayState {
    long lastAppliedSequence();
    void applyIdempotently(EventFrame frame)
            throws java.io.IOException;
}

static void replay(
        EventReader reader,
        ReplayState state,
        long highWatermark) throws java.io.IOException {

    while (state.lastAppliedSequence() < highWatermark) {
        EventFrame frame = reader.next();
        if (frame == null) {
            throw new java.io.IOException("WAL ended before high-watermark");
        }
        if (!frame.checksumValid()) {
            throw new java.io.IOException("WAL checksum mismatch");
        }

        long expected = state.lastAppliedSequence() + 1;
        if (frame.sequence() != expected) {
            throw new java.io.IOException(
                    "WAL sequence gap or duplicate at " + frame.sequence());
        }

        state.applyIdempotently(frame);
    }
}
~~~

ReplayState phải cập nhật business state, operation receipt và lastAppliedSequence như một thao tác logic nhất quán trong recovery generation. Nếu state được lưu trên nhiều file, implementation cần transaction/staging protocol riêng để crash không làm sequence tiến trước projection.

## 18. Idempotency trong replay

Có hai cấp chống lặp:

**Sequence.** Một recovery generation chỉ áp sequence kế tiếp. Sau khi state đã ở 1101, frame 1101 không được áp thêm lần nữa.

**OperationId.** Nếu client retry cùng command và writer đã ghi event trước đó, repository trả receipt đã có thay vì tạo event mới. Receipt cần chứa request digest và kết quả. Cùng operationId nhưng payload khác phải là conflict.

Snapshot phải giữ idempotency index đủ lâu theo retry window. Nếu xóa receipt quá sớm, một client retry cũ có thể tạo tác động lần hai dù sequence mới.

## 19. Transaction gồm nhiều frame

Nếu một transaction nghiệp vụ cần nhiều frame, không coi từng frame dữ liệu là một transaction hoàn chỉnh. Dùng marker:

~~~text
BEGIN txn-42
DATA txn-42 part-1
DATA txn-42 part-2
COMMIT txn-42
~~~

Replay chỉ áp các DATA sau khi gặp COMMIT hợp lệ cho cùng transaction và đã xác minh toàn bộ frame. Nếu crash trước COMMIT, transaction chưa được áp vào state. Nếu COMMIT tồn tại nhưng client chưa nhận ACK, recovery vẫn có thể áp transaction; caller reconcile bằng operationId.

Không để một transaction kéo qua segment mà không có quy tắc recovery rõ. Nếu cho phép, manifest segment và parser phải nhận diện transaction continuation.

## 20. Partial tail và torn write

Crash có thể xảy ra khi frame cuối đang được ghi. Reader phải phân biệt:

- EOF đúng tại ranh giới frame: không có tail dở.
- Chưa đủ byte header/prefix: PARTIAL_PREFIX_UNVERIFIED; chưa đủ dữ liệu để kiểm tra CRC của prefix.
- Prefix đầy đủ nhưng length không hợp lệ: frame malformed.
- Header đầy đủ nhưng payload/trailer chưa đủ: partial frame.
- Frame đầy đủ nhưng CRC sai: corruption; không replay.

Chỉ kiểm tra prefix CRC khi đã đọc đủ toàn bộ byte prefix mà CRC bao phủ. Không kết luận CRC sai khi một phần prefix còn thiếu.

Có thể truncate một partial tail chỉ khi chứng minh đó là phần ghi cuối chưa được commit/ACK theo protocol và không có receipt xác nhận operation đã được ACK. Nếu ACK status không rõ hoặc log có bằng chứng operation đã được commit, giữ nguyên file và chuyển sang NEEDS_REVIEW. Không cắt bỏ một frame hợp lệ chỉ vì caller nói chưa nhận được response.

## 21. Frame hợp lệ nhưng ACK chưa đến

Giả sử writer append frame 1188, force thành công rồi process dừng trước khi gửi ACK. Sau restart, frame 1188 hợp lệ và được replay. Client không biết operation đã thành công hay chưa.

Đây là outcome unknown ở phía client, không phải lý do bỏ frame. Client retry bằng operationId cũ; repository tìm receipt trong state đã replay và trả lại kết quả. Nếu client tạo operationId mới, có nguy cơ thực hiện nghiệp vụ hai lần.

Nếu ACK đã được gửi nhưng sau đó recovery không tìm thấy frame tương ứng, đây là vi phạm durability contract. Dừng writer, giữ WAL artifacts, thu thập evidence và phục hồi từ backup/replica; không tự sửa sequence để tiếp tục.

## 22. Replay checkpoint

Với WAL rất dài, replay lại từ snapshot S mỗi lần có thể tốn thời gian. Có thể tạo checkpoint replay tại C, nhưng checkpoint phải gồm state đã persist:

~~~text
snapshot S
   |
   v
replay S+1 ... C
   |
   v
persist recovery-state-C + manifest
   |
   v
publish recovery checkpoint C
   |
   v
resume replay C+1
~~~

Không lưu riêng lastAppliedSequence=C trong khi state projection chỉ durable đến C-1. Nếu crash, cursor nói đã tiến nhưng state thiếu event. State generation và checkpoint pointer phải được publish như một đơn vị nhất quán.

Một cách đơn giản hơn là bỏ recovery generation dở khi process crash và replay lại từ snapshot S. Chọn cách này nếu WAL ngắn và RTO cho phép.

## 23. Snapshot và WAL retention

Sau khi snapshot tại S đã được verify và CURRENT trỏ đến nó bền vững, các segment có lastSequence <= S không còn cần cho recovery từ snapshot này. Tuy nhiên có thể vẫn cần chúng cho backup lịch sử, point-in-time restore, audit hoặc replica chậm.

Quy trình retention:

1. Xác minh snapshot manifest và CURRENT mới.
2. Xác minh mọi backup/replica cần thiết có watermark phù hợp.
3. Ghi retention low-watermark mới bằng atomic replace và force.
4. Sync WAL directory theo policy.
5. Xóa segment đã hết hạn.
6. Sync directory sau delete nếu contract yêu cầu.

Không xóa segment chứa S+1 trở đi. Nếu snapshot job thất bại hoặc CURRENT chưa commit, giữ nguyên các segment đã pin. Cleanup là bước sau commit, không phải điều kiện để snapshot được publish.

## 24. Backup nhất quán gồm snapshot và log tail

Một backup có thể khôi phục đến H phải chứa:

- Snapshot generation tại S và manifest.
- WAL đầy đủ từ S+1 đến H.
- WAL segment index hoặc manifest.
- Store ID, schema version và high-watermark H.
- Digest/checksum của từng file.

Pin WAL trong khi backup copy. Nếu writer tiếp tục chạy, chốt H trước khi hoàn tất backup và bảo đảm mọi segment cần đến H đã được copy. Backup chỉ có snapshot S mà thiếu log tail không thể khôi phục state mới hơn S.

Sau khi copy, verify inventory, byte length, digest và thử replay trên một root độc lập. Backup chưa được restore thử không phải bằng chứng phục hồi.

## 25. Phục hồi snapshot hỏng

Nếu CURRENT trỏ snapshot không đọc được:

1. Không ghi đè snapshot lỗi.
2. Giữ nguyên CURRENT và artifacts để điều tra.
3. Kiểm tra manifest digest, payload size và checksum.
4. Thử previous pointer nếu nó trỏ đến snapshot đã verify.
5. Nếu không có snapshot hợp lệ, chọn backup đã verify và WAL tail tương ứng.
6. Restore vào generation mới, replay đến H và verify.
7. Chỉ publish CURRENT sau khi state phục hồi hoàn chỉnh.

Không chọn snapshot có modification time mới nhất. Timestamp không phải commit record. Chỉ dùng manifest/pointer đã xác minh.

## 26. Cutover recovery generation

Sau replay đến H:

1. Kiểm tra lastAppliedSequence == H.
2. Kiểm tra record count, checksum và business invariants.
3. Persist projection thành recovery generation mới.
4. Force payload, manifest và directory metadata theo policy.
5. Lưu CURRENT.previous.
6. Ghi CURRENT.next với generation mới và sequence H.
7. Force pointer tạm.
8. Atomic replace CURRENT.
9. Sync root directory.
10. Mở writer ở sequence H+1.

Nếu crash sau move CURRENT nhưng trước directory sync, startup phải đọc lại CURRENT và verify generation. Nếu CURRENT trỏ đến generation mới, chạy lại directory sync theo policy trước khi mở writer. Nếu pointer cũ còn active, có thể thử cutover lại sau khi verify target.

## 27. Nhiều file và index phụ

Snapshot có thể chứa record chính, index và metadata. Có hai lựa chọn:

- Snapshot chỉ lưu dữ liệu chuẩn; rebuild index từ record sau khi load.
- Snapshot lưu cả index; verify index bằng cách đối chiếu với record chuẩn.

Không để index phụ quyết định tính đúng đắn nếu record chính chưa được verify. Nếu index rebuild thất bại, giữ recovery generation ở trạng thái chưa publish.

Manifest phải liệt kê từng payload file, relative path, byte length và digest. Reader từ chối symlink hoặc path thoát khỏi snapshot root nếu threat model yêu cầu chống thay thế file.

## 28. Snapshot định kỳ và lựa chọn chu kỳ

Snapshot quá thưa làm WAL dài, tăng thời gian recovery và dung lượng log. Snapshot quá dày tăng I/O, force latency và ảnh hưởng writer.

Theo dõi:

- WAL bytes kể từ snapshot gần nhất.
- Số event kể từ snapshot.
- Thời gian replay thực tế.
- Snapshot duration và bytes written.
- Force và directory sync latency.
- Dung lượng trống và tốc độ tăng log.
- RTO mục tiêu và thời gian restore đo được.

Chọn chu kỳ dựa trên RTO/RPO và workload. Có thể tạo snapshot khi WAL vượt ngưỡng byte/event hoặc khi replay estimate vượt ngân sách, đồng thời giới hạn số snapshot job chạy song song.

## 29. Lock và phối hợp writer/snapshot

Một writer duy nhất đơn giản hóa sequence assignment và log ordering. Dùng ReentrantLock trong JVM cho critical section và FileLock trên lock file ổn định để phối hợp process trên filesystem đã kiểm thử.

FileLock không phải distributed lock portable. Nếu nhiều host cùng ghi một store, dùng writer service hoặc coordinator có lease/fencing. Snapshot worker không được xóa lock file hoặc giả định lock advisory tự chặn mọi chương trình khác.

Snapshot view và WAL pin phải có lifecycle rõ ràng. Nếu snapshot process chết, startup cleanup chỉ được giải phóng pin hết hạn sau khi xác nhận owner không còn hoạt động và không có recovery job dùng segment đó.

## 30. Fault injection

Tiêm lỗi tại các ranh giới:

| Điểm lỗi | Trạng thái cần kiểm tra |
|---|---|
| Khi freeze state | Snapshot chưa có manifest |
| Sau tạo generation directory | Snapshot cũ vẫn active |
| Giữa ghi payload | Temp partial không được publish |
| Sau force payload, trước manifest | Candidate chưa active |
| Sau manifest, trước CURRENT | Snapshot mới chưa active |
| Sau CURRENT move, trước directory sync | Outcome chưa xác nhận; recovery reconcile pointer |
| Trong WAL append | Partial tail được phân loại, không bỏ frame đã ACK |
| Sau force WAL, trước ACK | Replay event; retry bằng operationId trả receipt |
| Giữa replay | Recovery generation dở không được active |
| Sau replay H, trước CURRENT | Snapshot nguồn vẫn active |
| Sau CURRENT move, trước mở writer | Startup verify generation rồi mới mở |
| Khi cleanup WAL | Không xóa segment còn nằm trong retention pin |

Fault injection nên chạy trong test riêng. Không thêm endpoint production cho người dùng tự chọn điểm crash.

## 31. Bộ test tối thiểu

- Snapshot tại S có đúng state sau khi áp tất cả event đến S.
- Writer append đồng thời không làm snapshot chứa state nửa chừng.
- Snapshot manifest sequence khớp payload.
- Payload checksum sai làm snapshot verification fail.
- Replay S+1 đến H tạo đúng state tham chiếu.
- Sequence gap làm recovery fail closed.
- CRC sai giữa WAL không bị bỏ qua.
- Partial prefix không bị đánh giá CRC trước khi đủ byte.
- Partial tail chỉ được truncate khi policy xác nhận chưa commit/ACK.
- Frame hợp lệ nhưng ACK chưa đến vẫn được replay và reconcile bằng operationId.
- Retry cùng operationId không tạo event mới.
- Snapshot publish lỗi không làm xóa WAL đã pin.
- CURRENT cũ vẫn dùng được nếu candidate chưa publish.
- Recovery generation chỉ được active sau verify và directory sync.
- Cleanup không xóa log cần cho backup hoặc replica.

## 32. Ví dụ kiểm tra snapshot/replay bằng oracle

Tạo một model tham chiếu đơn giản chỉ dùng trong test:

1. Sinh danh sách command có sequence và operationId.
2. Áp command vào model tham chiếu trong bộ nhớ.
3. Ghi WAL qua writer thật.
4. Tạo snapshot tại một sequence S được chọn.
5. Ghi thêm event đến H.
6. Khởi chạy recovery từ snapshot và WAL.
7. So sánh toàn bộ state với model tham chiếu tại H.

Lặp lại với crash tại từng failpoint. Oracle phải kiểm tra số dư, trạng thái ví, receipt, sequence và invariant nghiệp vụ. Chỉ so số lượng file không đủ để phát hiện lỗi replay.

## 33. Runbook phục hồi

Khi ứng dụng không khởi động được:

1. Giữ writer gate đóng và lấy recovery lock.
2. Sao lưu nguyên trạng CURRENT, snapshot, manifest và WAL trước khi sửa.
3. Xác định storeId và schemaVersion.
4. Verify snapshot hiện tại và các backup candidate.
5. Chọn snapshot có manifest hợp lệ theo recovery policy.
6. Xác định WAL range liên tục bắt đầu từ S+1.
7. Replay đến H, ghi log sequence và checksum lỗi.
8. Nếu có gap/corruption giữa log, dừng và restore backup/replica; không skip frame.
9. Persist recovery generation và verify business invariants.
10. Publish CURRENT, sync directory và mở writer ở H+1.
11. Lưu recovery report, thời gian replay và các segment đã dùng.

Không chỉnh CURRENT hoặc xóa log bằng text editor trong production. Dùng recovery tool có validation, backup và audit log.

## 34. Bài tập thực hành

Thực hiện trong store test:

1. Tạo WAL với 500 event có sequence liên tục.
2. Tạo snapshot sau sequence 200.
3. Ghi tiếp event 201 đến 500.
4. Dừng process khi đang ghi snapshot candidate và xác minh CURRENT cũ vẫn hợp lệ.
5. Tạo lại snapshot tại một sequence nhất quán.
6. Khôi phục snapshot và replay 201 đến 500 vào recovery generation.
7. Tiêm crash sau replay sequence 350 rồi chạy lại recovery.
8. Làm hỏng CRC một frame ở giữa log; xác minh recovery dừng.
9. Tạo partial tail ở cuối segment; xác minh parser báo trạng thái incomplete và áp dụng đúng tail policy.
10. Giả lập frame hợp lệ nhưng ACK bị mất; retry cùng operationId và xác minh không duplicate.
11. Publish recovery generation bằng CURRENT và verify sequence 500.
12. Tạo backup snapshot + WAL tail và thử restore vào root mới.

Kết quả cần nộp gồm snapshot manifest, CURRENT, WAL range, recovery report, state digest trước/sau và log các failpoint đã thử.

## 35. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Snapshot consistency | Snapshot state và snapshotSequence khớp |
| WAL ordering | Sequence liên tục, frame được validate |
| Durability | Payload, manifest và pointer theo đúng sync policy |
| Replay | Nạp S rồi áp đúng S+1 đến H |
| Idempotency | Retry operationId không tạo tác động lặp |
| Tail recovery | Phân biệt partial prefix, partial frame và corruption |
| Retention | Không xóa WAL trước khi snapshot commit |
| Cutover | CURRENT chỉ trỏ generation đã verify |
| Backup | Snapshot và WAL tail restore được |
| Recovery safety | Không mở writer khi có gap hoặc corruption chưa xử lý |

## 36. Checklist vận hành

- Writer append WAL theo một thứ tự sequence rõ ràng.
- WAL được force trước ACK.
- State projection theo dõi appliedSequence riêng.
- Snapshot freeze một immutable view tại S.
- WAL từ S+1 được pin trong suốt snapshot job.
- Payload file được force và verify.
- Manifest ghi đúng snapshotSequence, storeId và digest.
- CURRENT chỉ được thay sau khi generation hoàn chỉnh.
- Directory sync được thực hiện theo capability/policy đã kiểm thử.
- Recovery nạp snapshot rồi replay tuần tự đến H.
- Gap và corruption giữa log làm recovery fail closed.
- Partial tail chỉ được truncate theo điều kiện an toàn đã định nghĩa.
- operationId và receipt giải quyết ACK bị mất.
- Replay checkpoint luôn gắn với state projection đã persist.
- WAL retention giữ segment cần cho recovery, backup và replica.
- Recovery generation được verify trước khi mở writer.

Snapshot là điểm xuất phát của recovery, còn WAL cung cấp phần thay đổi sau snapshot. Hai thành phần phải liên kết bằng sequence chính xác: snapshot chứa state đến S và recovery replay liên tục từ S+1 đến H. Hãy giữ WAL cần thiết cho đến khi snapshot và CURRENT đã durable, phân biệt frame hợp lệ với ACK đã nhận, và dùng operationId để giải quyết kết quả chưa rõ. Khi log có gap hoặc corruption không thể chứng minh an toàn, dừng recovery và giữ nguyên artifacts để restore từ backup/replica. Quy trình này giúp snapshot, replay, retention và cutover cùng tuân theo một durability contract có thể kiểm thử.
