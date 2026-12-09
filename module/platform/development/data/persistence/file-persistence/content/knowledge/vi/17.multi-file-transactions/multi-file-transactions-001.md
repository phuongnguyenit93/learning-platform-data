# Vì sao ghi thành công từng tệp chưa đủ cho giao dịch nhiều tệp

Một ứng dụng lưu dữ liệu bằng nhiều tệp có thể cần cập nhật chúng như một thao tác nghiệp vụ duy nhất. Ví dụ, khi chuyển tiền, hệ thống phải giảm số dư tài khoản nguồn, tăng số dư tài khoản đích và ghi nhận giao dịch. Khi cập nhật một đối tượng, ứng dụng có thể phải thay tệp dữ liệu, chỉ mục tra cứu và metadata checkpoint. Nếu chỉ một tệp được cập nhật, trạng thái lưu trữ có thể không còn nhất quán.

Việc mỗi lệnh ghi tệp trả về thành công không có nghĩa toàn bộ thao tác nhiều tệp đã thành công như một giao dịch. write() thành công chỉ nói rằng API đã chấp nhận byte theo hợp đồng của nó. force() trên từng tệp yêu cầu đồng bộ dữ liệu của từng tệp, nhưng không tạo một điểm commit nguyên tử chung cho tất cả các tệp. Nếu tiến trình dừng giữa các bước, một số tệp có thể chứa phiên bản mới, còn các tệp khác vẫn giữ phiên bản cũ.

Để có giao dịch nhiều tệp, ứng dụng cần một ranh giới commit chung và một giao thức phục hồi. Một cách thực tế là ghi tất cả dữ liệu vào generation mới, xác minh và đồng bộ từng thành phần, sau đó công bố một manifest hoặc con trỏ duy nhất bằng thao tác nguyên tử. Reader chỉ sử dụng generation được manifest công bố. Khi crash trước commit, generation mới vẫn chưa được nhìn thấy; khi crash sau commit, reader có thể xác định chính xác bộ tệp thuộc giao dịch đã commit.

## Một lần ghi thành công không phải một transaction

Giả sử dữ liệu đơn hàng được lưu ở ba tệp:

- orders.dat: trạng thái và tổng tiền của đơn hàng.
- orders.idx: ánh xạ order ID đến vị trí bản ghi.
- orders.meta: sequence cuối đã commit.

Một cập nhật cần thay cả ba:

~~~text
Transaction T:
  1. ghi orders.dat
  2. ghi orders.idx
  3. ghi orders.meta
~~~

Nếu từng lệnh ghi trả về thành công, ứng dụng vẫn chưa có bảo đảm rằng ba tệp đại diện cùng một phiên bản. Ví dụ:

~~~text
orders.dat   -> phiên bản mới
orders.idx   -> phiên bản cũ
orders.meta  -> phiên bản cũ
~~~

Reader có thể đọc dữ liệu mới nhưng tra cứu bằng index cũ, hoặc thấy metadata nói rằng sequence đã commit trong khi dữ liệu tương ứng chưa được ghi. Trạng thái này có thể làm mất bản ghi khỏi truy vấn, trả dữ liệu cũ hoặc khiến recovery bỏ qua một thay đổi.

### Tình huống crash giữa các tệp

~~~text
T0  ghi orders.dat thành công
T1  force orders.dat thành công
T2  tiến trình crash
T3  orders.idx chưa được cập nhật
T4  orders.meta chưa được cập nhật
~~~

Sau khi khởi động, orders.dat đã chứa phiên bản mới, nhưng index và metadata vẫn cũ. Không có cách nào chỉ nhìn vào việc lệnh ghi đầu tiên trả về thành công để kết luận transaction đã commit.

Nếu thứ tự ghi ngược lại, ví dụ cập nhật metadata trước dữ liệu, rủi ro còn nghiêm trọng hơn: metadata có thể khiến reader tin rằng dữ liệu mới đã tồn tại trong khi nó chưa được ghi đầy đủ.

## Phân biệt các bảo đảm

Khi thiết kế lưu trữ nhiều tệp, cần phân biệt các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Write completion | API ghi đã chấp nhận byte chưa? | FileChannel.write() trả về |
| File durability | Nội dung một tệp đã được yêu cầu đồng bộ chưa? | FileChannel.force(true) |
| Atomic replacement | Reader thấy tên cũ hay tên mới của một tệp? | Files.move(..., ATOMIC_MOVE) |
| Transaction atomicity | Tất cả tệp cùng chuyển từ trạng thái cũ sang trạng thái mới chưa? | Manifest đổi generation sau khi mọi tệp đã sẵn sàng |
| Isolation | Reader/writer khác có thể quan sát trạng thái trung gian không? | Reader chỉ mở generation được manifest chỉ định |
| Consistency | Các ràng buộc nghiệp vụ còn đúng sau commit không? | Tổng ghi nợ bằng tổng ghi có |
| Recovery | Sau crash, làm sao xác định transaction nào đã commit? | Journal, commit marker và manifest |

Atomic move thường chỉ bảo vệ một thao tác đổi tên trong phạm vi hệ thống tệp hỗ trợ. Nếu gọi atomic move riêng cho orders.dat, orders.idx và orders.meta, giữa ba lần move vẫn tồn tại khoảng thời gian mà reader có thể thấy một số tệp mới và một số tệp cũ. Ba lần atomic move không tự hợp thành một transaction.

Tương tự, gọi force(true) trên cả ba tệp chỉ yêu cầu đồng bộ từng tệp. Nó không cung cấp một thao tác nguyên tử đồng bộ cả ba. Độ bền của tên tệp và directory entry sau mất điện còn phụ thuộc hệ điều hành, hệ thống tệp và khả năng đồng bộ metadata thư mục.

## Ví dụ: chuyển tiền qua hai tệp tài khoản

Giả sử hai tài khoản được lưu ở hai tệp riêng:

~~~json
{
  "accounts/A.json": {"id":"A","balance":1000},
  "accounts/B.json": {"id":"B","balance":500}
}
~~~

Giao dịch chuyển 200:

~~~json
{
  "accounts/A.json": {"id":"A","balance":800},
  "accounts/B.json": {"id":"B","balance":700}
}
~~~

Nếu cập nhật A trước rồi crash trước khi cập nhật B, hệ thống mất 200 khỏi tổng số dư. Nếu cập nhật B trước rồi crash trước khi cập nhật A, hệ thống tạo thêm 200. Mỗi lần ghi riêng lẻ có thể hoàn tất, nhưng invariant tổng số dư không còn đúng.

Với giao dịch này, ứng dụng cần một commit point chung để reader không thấy trạng thái chỉ có một nửa giao dịch. Nó cũng cần transactionId để xử lý trường hợp giao dịch đã commit nhưng response bị mất và caller retry.

## Mô hình transaction nhiều tệp

Một transaction có thể được mô tả bằng các giai đoạn:

~~~text
PREPARE
  |
  v
WRITE ALL NEW DATA
  |
  v
VERIFY ALL FILES
  |
  v
FORCE ALL FILES
  |
  v
COMMIT POINT
  |
  v
ACKNOWLEDGE
~~~

Trước commit point, dữ liệu mới chỉ là dữ liệu chuẩn bị. Sau commit point, toàn bộ transaction được xem là đã công bố. Commit point phải là một thay đổi có thể nhận diện và phục hồi được, ví dụ:

- Một manifest mới trỏ đến generation chứa toàn bộ tệp mới.
- Một commit record đã được append và force trong journal, cùng giao thức reader/recovery tuân thủ record đó.
- Một root pointer hoặc metadata commit duy nhất được cập nhật nguyên tử.

Nếu không có commit point, recovery phải suy đoán dựa trên sự tồn tại của từng tệp và có thể đưa kho dữ liệu vào trạng thái sai.

## Cách 1: generation bất biến và manifest chung

Đây là cách dễ kiểm chứng khi dữ liệu có thể ghi thành một bộ tệp mới. Thay vì sửa trực tiếp các tệp đang hoạt động, ứng dụng tạo một generation mới:

~~~text
store/
  CURRENT
  generations/
    gen-0041/
      accounts-A.json
      accounts-B.json
      accounts.idx
      manifest.json
    gen-0042/
      accounts-A.json
      accounts-B.json
      accounts.idx
      manifest.json
~~~

CURRENT là con trỏ nhỏ chứa ID generation đang hoạt động. Các tệp trong một generation là bất biến sau khi publish.

Quy trình transaction:

1. Đọc generation hiện tại và tạo transactionId/generation ID mới.
2. Tạo thư mục generation mới, chưa được CURRENT tham chiếu.
3. Ghi từng tệp dữ liệu vào generation mới bằng tệp tạm; ghi hết byte và force.
4. Xác minh kích thước, checksum, schema và các invariant nghiệp vụ giữa các tệp.
5. Ghi manifest của generation, gồm transaction ID, generation ID, file list, kích thước, checksum và sequence.
6. Force manifest và các tệp liên quan; đồng bộ directory metadata theo khả năng nền tảng nếu hợp đồng yêu cầu.
7. Công bố generation mới bằng cách thay CURRENT nguyên tử.
8. Chỉ sau khi commit point hoàn tất mới trả ACK thành công.
9. Giữ generation cũ đủ lâu cho reader đang sử dụng; dọn sau theo retention/lease.

Điểm commit logic là lần publish CURRENT. Trước thời điểm đó, reader vẫn đọc generation cũ. Sau thời điểm đó, reader mới đọc generation mới. Các tệp thành phần không bị thay từng cái trong thư mục đang hoạt động.

### Vì sao manifest tạo được điểm commit chung?

Reader không tự mở accounts-A.json, rồi sau đó mở accounts-B.json bằng cách tra một thư mục mutable có thể thay đổi giữa hai lần mở. Thay vào đó, reader:

1. Đọc CURRENT đúng một lần.
2. Lấy generation ID từ nội dung con trỏ.
3. Mở manifest của generation đó.
4. Xác minh manifest và mở tất cả tệp trong cùng generation.

Vì generation bất biến, reader không thể vô tình trộn một tệp từ gen-0041 với một tệp từ gen-0042 nếu nó tuân thủ quy trình này.

~~~text
Reader R1 đọc CURRENT -> gen-0041
Writer publish CURRENT -> gen-0042
Reader R1 tiếp tục đọc mọi file từ gen-0041
Reader R2 đọc CURRENT -> gen-0042
Reader R2 đọc mọi file từ gen-0042
~~~

Reader đang dùng generation cũ vẫn có thể hoàn tất. Vì vậy, không xóa generation cũ ngay sau khi đổi CURRENT; cần lease, reference count liên tiến trình hoặc một khoảng retention an toàn.

### Nội dung manifest

Manifest nên có ít nhất:

| Trường | Ý nghĩa |
|---|---|
| formatVersion | Phiên bản định dạng manifest |
| storeId | Định danh kho dữ liệu |
| generationId | Generation mà manifest mô tả |
| transactionId | ID transaction tạo generation |
| parentGeneration | Generation trước đó |
| commitSequence | Sequence cuối đã áp dụng |
| files | Danh sách file, kích thước và checksum |
| createdAt | Thời gian chẩn đoán, không dùng làm thứ tự commit |
| manifestChecksum | Kiểm tra tính toàn vẹn manifest |

Manifest phải được kiểm tra trước khi reader tin đường dẫn file. Tên file nên là tên tương đối đã được ứng dụng kiểm soát; không cho phép ../ hoặc đường dẫn tuyệt đối tùy ý thoát khỏi thư mục generation.

## Cách 2: journal/WAL và commit record

Một cách khác là ghi ý định transaction vào journal trước khi cập nhật các tệp dữ liệu:

~~~text
BEGIN tx-77
  WRITE accounts/A.json -> new hash A2
  WRITE accounts/B.json -> new hash B2
  WRITE accounts.idx    -> new hash I2
PREPARED tx-77
COMMIT tx-77
~~~

Journal ghi lại transaction ID, danh sách tệp, generation/offset cũ, dữ liệu mới hoặc vị trí tệp staging, checksum và trạng thái commit. Sau crash, recovery đọc journal để xác định transaction đã prepare, commit hay cần rollback.

Một WAL có thể hỗ trợ hai cách:

- **Redo log:** lưu đủ thông tin để áp dụng lại thay đổi sau khi commit.
- **Undo log:** lưu thông tin cần thiết để khôi phục trạng thái cũ nếu transaction chưa commit.
- **Undo/redo log:** kết hợp cả hai khi cần khôi phục các thay đổi đã ghi một phần.

Chỉ thêm một dòng COMMIT không tự làm các tệp dữ liệu hiện hành nguyên tử. Nếu sau commit writer thay thế ba tệp riêng lẻ, reader vẫn có thể quan sát một phần tệp mới trong lúc publish. Để có atomic visibility, reader cũng phải tuân thủ journal/manifest hoặc dùng generation bất biến. Với cập nhật in-place, cần protocol khóa và recovery đủ mạnh để reader không đọc trạng thái đang phục hồi.

### Thứ tự WAL cơ bản

1. Ghi BEGIN và mô tả đầy đủ các thay đổi.
2. Force journal để ý định transaction bền vững.
3. Ghi các tệp staging hoặc dữ liệu mới.
4. Force và xác minh mọi tệp dữ liệu.
5. Ghi COMMIT record vào journal.
6. Force journal chứa COMMIT.
7. Công bố trạng thái cho reader theo giao thức đã định nghĩa.
8. Dọn journal/segment cũ chỉ sau checkpoint an toàn.

Recovery:

- Không có BEGIN hoặc transaction record không đầy đủ: bỏ qua tail chưa commit theo framing.
- Có BEGIN/PREPARED nhưng không có COMMIT: bỏ generation staging; nếu đã ghi đè dữ liệu tại chỗ thì phải có undo information để rollback an toàn.
- Có COMMIT: redo/công bố đầy đủ theo journal; không rollback transaction đã commit chỉ vì một bước cleanup thất bại.
- Journal hỏng giữa log: dừng và phục hồi từ backup hoặc bản sao hợp lệ; không tự bỏ qua record giữa chừng.

WAL phù hợp khi cần cập nhật cấu trúc dữ liệu tại chỗ hoặc giảm chi phí ghi toàn bộ generation. Đổi lại, nó cần framing, sequence, checksum, undo/redo, locking, checkpoint và quy trình recovery được kiểm thử kỹ.

## Vì sao chỉ force từng tệp vẫn chưa đủ?

Giả sử ứng dụng thực hiện:

~~~java
write(fileA);
force(fileA);
write(fileB);
force(fileB);
write(fileC);
force(fileC);
~~~

Sau khi force A thành công nhưng trước khi force B, crash vẫn có thể để lại A mới, B/C cũ. Force từng tệp cải thiện durability của từng thành phần, không tạo atomicity xuyên tệp.

Ngay cả khi force cả A, B và C thành công, crash trước commit marker vẫn cần quy tắc để reader biết có nên sử dụng bộ tệp mới hay không. Nếu reader tự đọc từng tên file hiện hành, nó có thể thấy một hỗn hợp. Cần một con trỏ/manifest chung làm điểm chọn generation.

Thứ tự an toàn cho generation-based commit là:

~~~text
write all generation files
  -> force each file
  -> verify cross-file invariants
  -> write and force generation manifest
  -> publish CURRENT atomically
  -> sync directory metadata if required
  -> ACK according to durability contract
~~~

Đừng ACK durable trước khi commit point và các yêu cầu durability liên quan hoàn tất. Nếu response bị mất sau commit, caller phải retry cùng transaction ID để nhận kết quả cũ.

## Java: ghi một file thành phần an toàn

Hàm sau minh họa ghi một tệp mới trong thư mục generation. Tệp tạm nằm cùng thư mục với tệp cuối để rename nội bộ có thể atomic trên provider hỗ trợ:

~~~java
static void writeFileForced(Path target, byte[] bytes)
        throws IOException {
    Path parent = target.getParent();
    if (parent == null) {
        throw new IOException("Target phải có thư mục cha");
    }
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, ".part-", ".tmp");
    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Hàm này chỉ hoàn tất một file thành phần. Nó chưa commit transaction nhiều tệp. target nên là tên mới trong generation staging; không dùng hàm này để lần lượt thay các tệp đang được reader sử dụng rồi tuyên bố toàn bộ transaction atomic.

Nếu ATOMIC_MOVE không được hỗ trợ, hàm báo lỗi và không chuyển sang copy trực tiếp vào tên cuối. Trong một generation chưa được publish, ứng dụng có thể bỏ generation staging và thử lại theo chính sách. Với hợp đồng yêu cầu durability sau mất điện, cần đồng bộ directory metadata theo khả năng nền tảng; force(true) trên file không tự đảm bảo tên file mới tồn tại sau power loss.

## Java: publish generation bằng CURRENT

Ví dụ dưới đây minh họa ranh giới commit chung. Các hàm encodeManifest, verifyGeneration, syncDirectoryIfSupported là thành phần cần triển khai theo file format và nền tảng thực tế.

~~~java
static void publishGeneration(
        Path storeRoot,
        String generationId,
        Map<String, byte[]> files,
        long commitSequence) throws IOException {

    Path generations = storeRoot.resolve("generations");
    Files.createDirectories(generations);

    // generationId phải duy nhất, do ứng dụng tạo và đã validate.
    Path generationDir = generations.resolve(generationId);
    Files.createDirectory(generationDir);

    Map<String, FileDigest> digests = new LinkedHashMap<>();

    for (var entry : files.entrySet()) {
        String safeName = validateSimpleFileName(entry.getKey());
        Path target = generationDir.resolve(safeName);
        byte[] content = entry.getValue();

        writeFileForced(target, content);
        digests.put(safeName, digestOfFile(target));
    }

    verifyCrossFileInvariants(generationDir, digests);

    byte[] manifest = encodeManifest(
        generationId, commitSequence, digests);
    Path manifestPath = generationDir.resolve("manifest.bin");
    writeFileForced(manifestPath, manifest);

    // Đồng bộ directory entries trong generation nếu nền tảng hỗ trợ.
    syncDirectoryIfSupported(generationDir);
    syncDirectoryIfSupported(generations);
    // Nếu generations vừa được tạo, lưu directory entry của nó trước
    // khi CURRENT bắt đầu tham chiếu đến generation mới.
    syncDirectoryIfSupported(storeRoot);

    Path pointerTemp = Files.createTempFile(
        storeRoot, ".CURRENT-", ".tmp");
    boolean pointerPublished = false;
    try {
        byte[] pointer = encodeCurrentPointer(
            generationId, digestOfFile(manifestPath));
        try (FileChannel channel = FileChannel.open(
                pointerTemp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(pointer);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(pointerTemp, storeRoot.resolve("CURRENT"),
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
        pointerPublished = true;
    } finally {
        if (!pointerPublished) {
            Files.deleteIfExists(pointerTemp);
        }
    }

    try {
        syncDirectoryIfSupported(storeRoot);
    } catch (IOException syncFailure) {
        // CURRENT đã được thay thế: transaction đã publish về mặt logic,
        // nhưng durability của directory entry chưa được xác nhận.
        throw new CommitOutcomeUnknownException(
            "Generation đã publish; cần tra cứu transaction " + generationId,
            syncFailure);
    }
}

final class CommitOutcomeUnknownException extends IOException {
    CommitOutcomeUnknownException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Điểm commit logic là khi CURRENT được thay thế thành công bằng atomic move. Tất cả file trong generation đã được ghi và xác minh trước thời điểm đó. Reader đọc CURRENT một lần rồi dùng đúng generation ID cho toàn bộ transaction.

Ví dụ là skeleton minh họa, không phải thư viện hoàn chỉnh. Cần bổ sung:

- Kiểm tra generationId và file name để chống path traversal.
- Từ chối tên file dành riêng như manifest.bin và CURRENT trong map file đầu vào.
- transactionId, store ID, schema version và checksum trong manifest.
- Khóa writer hoặc compare-and-swap logic để hai transaction không cùng publish dựa trên một parent generation cũ.
- Xử lý AtomicMoveNotSupportedException; nếu provider không hỗ trợ atomic replacement của CURRENT, không được âm thầm copy đè file pointer.
- Kiểm tra checksum thực tế sau khi ghi, không chỉ checksum của mảng byte trong RAM.
- Xử lý kết quả không xác định bằng cách đọc lại CURRENT và đối chiếu transactionId/generationId trước khi retry nếu lời gọi publish bị lỗi.
- Triển khai syncDirectoryIfSupported theo nền tảng; Java NIO không bảo đảm cách portable để force directory.
- Chính sách cleanup orphan generation và giữ generation cũ cho reader.

Nếu đồng bộ thư mục sau khi thay CURRENT thất bại, không được trả kết quả đơn giản là transaction chưa commit. Pointer mới đã được publish khi hệ thống đang chạy, nhưng độ bền của directory entry sau power loss chưa được xác nhận. Caller phải tra transaction ID/generation để xác định kết quả trước khi retry; đây là trạng thái outcome-unknown.

Nếu lỗi xảy ra trước khi CURRENT được publish, generation mới chưa được tham chiếu và có thể giữ lại làm orphan để recovery/diagnostics hoặc dọn theo chính sách. Không xóa generation cũ trong đường xử lý lỗi này.

Khi nhiều writer cùng publish, cần khóa ổn định cho store. Sau khi lấy khóa, writer phải đọc lại CURRENT và xác nhận parent generation vẫn là generation mà transaction dựa vào. Nếu đã thay đổi, transaction phải rebase hoặc báo conflict; không được ghi đè transaction mới hơn bằng một pointer cũ.

## Reader phải tuân thủ commit protocol

Generation + manifest chỉ tạo atomic visibility nếu mọi reader dùng đúng quy trình. Reader không được tự ghép tệp bằng cách đọc từng đường dẫn mutable ở root.

Quy trình đọc:

1. Đọc toàn bộ CURRENT một lần.
2. Xác minh format, checksum và generation ID.
3. Mở manifest của generation đó.
4. Xác minh manifest và danh sách file.
5. Mở các file thuộc cùng generation.
6. Kiểm tra checksum/kích thước theo mức cần thiết.
7. Giữ generation được pin cho đến khi hoàn tất thao tác đọc.

Nếu reader đọc CURRENT lần đầu để mở A rồi đọc lại CURRENT lần hai để mở B, writer có thể publish generation mới ở giữa; reader có thể trộn A cũ với B mới. Vì vậy phải chụp pointer đúng một lần cho mỗi read transaction.

Reader có thể giữ generation ID và lease trong suốt thao tác. Garbage collector không được xóa generation đang có reader sử dụng. Nếu chỉ có một process, reference count trong JVM có thể đủ; nếu nhiều process, cần lease liên tiến trình hoặc một khoảng retention có giới hạn và được chứng minh an toàn.

## Isolation và khóa khi có nhiều writer

Atomic pointer publish giải quyết việc reader chọn một generation hoàn chỉnh, nhưng không tự ngăn hai writer cạnh tranh. Ví dụ W1 và W2 cùng đọc CURRENT = gen-10, cùng tạo gen-11a và gen-11b. W1 publish trước, sau đó W2 publish dựa trên gen-10 và làm mất thay đổi của W1.

Các cách phối hợp:

- Một single-writer queue cho toàn store.
- Một FileLock trên lock file ổn định, bao quanh việc đọc parent generation và publish.
- Kiểm tra parent generation ngay trước commit; nếu đã đổi, từ chối/rebase.
- Phân vùng dữ liệu nếu các transaction độc lập và không cần một thứ tự toàn cục.

Lock file là advisory; mọi writer phải tuân thủ. Reader generation bất biến thường không cần khóa để đọc nội dung, nhưng vẫn cần bảo vệ vòng đời generation khỏi cleanup quá sớm.

## Retry và transaction ID

Một tình huống thường gặp: transaction đã publish CURRENT, nhưng process crash trước khi gửi response. Caller timeout và gửi lại yêu cầu. Nếu retry tạo generation mới mà không kiểm tra, một giao dịch nghiệp vụ có thể được áp dụng hai lần.

Mỗi transaction nên có ID ổn định:

- Lưu transactionId trong manifest và journal.
- Ghi parent generation và commit sequence.
- Khi retry, kiểm tra transaction ID đã commit chưa.
- Nếu đã commit, trả receipt cũ.
- Nếu cùng ID nhưng nội dung khác, báo conflict.
- Nếu chưa commit, tiếp tục hoặc tạo lại generation staging theo chính sách.

Kiểm tra transaction ID phải được phối hợp với publish để hai retry đồng thời không cùng commit hai lần. Chỉ lưu ID trong RAM không đủ vì nó mất khi restart.

## Crash recovery theo từng giai đoạn

| Điểm crash | Trạng thái có thể còn lại | Cách recovery |
|---|---|---|
| Trước khi tạo generation | Chỉ generation cũ | Dùng CURRENT cũ |
| Trong khi ghi một file staging | Generation thiếu hoặc file .tmp dở dang | Không publish; dọn/cách ly generation chưa tham chiếu |
| Sau khi ghi một số file | Bộ tệp staging chưa hoàn chỉnh | Giữ generation cũ; bỏ generation staging |
| Sau khi force mọi file, trước manifest | Dữ liệu đủ byte nhưng chưa có commit descriptor | Xác minh rồi tiếp tục hoặc dọn theo journal |
| Sau manifest, trước publish CURRENT | Generation hoàn chỉnh nhưng chưa active | CURRENT cũ vẫn là commit point |
| Trong khi ghi CURRENT.tmp | Pointer tạm dở dang | Bỏ pointer temp; dùng CURRENT cũ |
| Sau atomic move CURRENT | Generation mới đã được công bố logic | Xác minh generation mới và phục hồi theo durability contract |
| Sau commit, trước ACK | Transaction có thể đã commit nhưng caller không biết | Retry cùng transaction ID và trả receipt cũ |
| Sau commit, trước cleanup generation cũ | Hai generation còn tồn tại | Giữ cả hai; cleanup sau khi reader/retention cho phép |

Không chọn generation có số lớn nhất chỉ dựa trên tên thư mục. CURRENT hoặc journal commit là nguồn xác định generation active. Một generation lớn hơn có thể chỉ là dữ liệu staging còn sót lại.

Nếu CURRENT trỏ đến generation thiếu hoặc checksum sai, không âm thầm chọn generation cũ hơn rồi báo thành công. Điều đó có thể làm mất transaction đã được ACK. Hãy dừng phục vụ ghi, giữ nguyên evidence, xác minh journal/backup và phục hồi theo quy trình sự cố.

## Atomic visibility khác với durability sau mất điện

Hai khái niệm này thường bị nhầm:

- **Atomic visibility:** tiến trình đang chạy thấy pointer cũ hoặc pointer mới, không thấy nội dung pointer bị ghi dở.
- **Durability:** sau khi hệ thống hoặc máy mất điện, pointer và các tệp được nó tham chiếu vẫn tồn tại theo hợp đồng đã cam kết.

Atomic move trên cùng FileStore có thể cung cấp atomic visibility cho tên file. force(true) trên từng file yêu cầu đồng bộ nội dung/metadata file. Để bảo đảm directory entry và rename bền vững sau power loss, có thể cần đồng bộ thư mục theo API nền tảng. Java NIO không cung cấp một bảo đảm portable cho thao tác này trên mọi hệ điều hành/provider.

Nếu nền tảng không thể cung cấp mức directory durability cần thiết, hãy mô tả rõ giới hạn, kiểm thử crash/power-loss trên môi trường đích và cân nhắc một storage engine hoặc database có transaction semantics phù hợp hơn.

## Transaction trải qua nhiều FileStore

Nếu các tệp nằm trên các hệ thống tệp khác nhau, không thể dựa vào một atomic rename duy nhất để công bố tất cả. Một manifest đặt ở một FileStore không tự làm dữ liệu ở FileStore khác trở thành bền vững.

Một giao thức coordinator có thể:

1. Tạo generation staging riêng ở từng FileStore.
2. Ghi, force và xác minh dữ liệu tại từng nơi.
3. Ghi prepare record ở từng participant.
4. Coordinator ghi quyết định commit bền vững.
5. Công bố manifest/coordinator state để reader biết transaction đã commit.
6. Participant hoàn tất publish và báo trạng thái.

Đây là bài toán gần với distributed transaction/two-phase commit. Coordinator failure, participant mất kết nối và trạng thái in-doubt cần được xử lý rõ. Nếu không có một commit point được mọi reader và participant tuân thủ, transaction có thể bị commit một phần.

Khi có thể, hãy đặt các file thành phần của cùng một transaction trong một generation trên cùng FileStore để dùng một manifest pointer. Nếu phải trải qua nhiều FileStore, cân nhắc database hoặc transaction coordinator chuyên dụng thay vì tự giả định filesystem cung cấp transaction đa volume.

## Khi nào dùng generation, khi nào dùng WAL?

| Tiêu chí | Generation + manifest | WAL/journal |
|---|---|---|
| Cách ghi | Tạo bộ tệp mới, publish một pointer | Ghi ý định/redo/undo rồi cập nhật dữ liệu |
| Commit point | Atomic publish manifest/pointer | Commit record bền vững theo protocol |
| Reader | Đọc một generation bất biến | Phải tuân thủ lock/journal hoặc snapshot protocol |
| Chi phí ghi | Có thể ghi lại nhiều dữ liệu | Có thể ghi delta nhỏ hơn |
| Recovery | Chọn generation đã commit, dọn orphan | Replay redo hoặc rollback undo |
| Độ phức tạp | Thấp hơn khi bộ dữ liệu vừa phải | Cao hơn do journal, checkpoint và in-place recovery |
| Phù hợp | Snapshot/config/index hoặc bộ tệp có thể version hóa | Log/database nhỏ cần cập nhật thường xuyên |

Hai cách có thể kết hợp: WAL ghi transaction và generation/manifest công bố snapshot/checkpoint. Dù chọn cách nào, cần một điểm commit duy nhất và reader phải biết cách xác định nó.

## Kiểm thử giao dịch nhiều tệp

Không chỉ kiểm tra từng file tồn tại và có nội dung. Cần kiểm tra trạng thái tổng thể sau crash:

1. Ghi transaction thành công; tất cả file trong generation có checksum đúng.
2. Làm lỗi sau file đầu tiên; CURRENT vẫn trỏ generation cũ.
3. Làm lỗi sau từng file, sau manifest, trước và sau pointer publish.
4. Dừng process sau commit nhưng trước ACK; retry cùng transaction ID không tạo giao dịch trùng.
5. Hai writer cùng publish từ một parent generation; một writer phải conflict/rebase thay vì ghi đè.
6. Reader mở generation cũ trong lúc writer publish generation mới; reader vẫn đọc nhất quán.
7. Reader đọc pointer một lần; không trộn file từ hai generation.
8. Cleanup chạy trong lúc reader đang sử dụng generation cũ; generation chưa bị xóa.
9. ATOMIC_MOVE không được hỗ trợ; hệ thống không copy đè pointer và tuyên bố atomic.
10. Một file bị cắt cụt hoặc checksum sai; manifest/generation bị từ chối.
11. Crash trong lúc dọn generation cũ; generation active vẫn nguyên vẹn.
12. Dữ liệu ở nhiều FileStore; recovery xử lý trạng thái participant in-doubt.
13. Kiểm thử mất điện hoặc crash trên hệ thống tệp thực tế nếu hợp đồng yêu cầu durability vật lý.

Một test hữu ích là so sánh toàn bộ invariant trước và sau restart: tổng số dư, số record, index-to-data mapping, sequence và transaction ID đã commit. Kết quả phải tương ứng với toàn bộ trạng thái cũ hoặc toàn bộ trạng thái mới, không phải một tổ hợp từng phần.

## Quy trình thiết kế transaction nhiều tệp

1. **Liệt kê mọi thành phần:** dữ liệu, index, manifest, metadata, tombstone và journal.
2. **Định nghĩa invariant:** những điều kiện nào phải đúng đồng thời sau transaction?
3. **Chọn commit point:** manifest/pointer chung hay commit record trong WAL?
4. **Chuẩn bị dữ liệu mới:** staging/generation bất biến hoặc redo/undo record.
5. **Xác minh trước commit:** checksum, schema, sequence và invariant xuyên tệp.
6. **Force theo thứ tự:** dữ liệu thành phần phải bền vững trước commit marker.
7. **Công bố nguyên tử:** reader chỉ nhìn thấy trạng thái đã commit theo protocol.
8. **Xử lý retry:** transaction ID ổn định và idempotency.
9. **Recovery:** phân biệt staging, prepared, committed và cleanup pending.
10. **Retention:** giữ generation/journal cũ cho reader và backup đến khi an toàn.
11. **Kiểm thử:** crash injection tại mọi ranh giới và xác minh trạng thái tổng thể.

## Kết luận

Ghi thành công từng tệp chỉ chứng minh các thao tác ghi riêng lẻ đã hoàn tất theo hợp đồng API; nó không tạo atomicity, isolation hoặc recovery cho một giao dịch nhiều tệp. force() từng tệp cũng không cung cấp một commit point chung, còn nhiều atomic move liên tiếp vẫn để lộ trạng thái trung gian. Hãy gom các tệp vào generation bất biến và công bố bằng manifest/pointer duy nhất, hoặc dùng WAL với commit record cùng giao thức reader/recovery đầy đủ. Chỉ ACK sau commit point và các yêu cầu durability đã định nghĩa; dùng transaction ID để retry an toàn, giữ generation cũ cho reader và kiểm thử crash ở mọi giai đoạn. Nhờ vậy, ứng dụng có thể bảo đảm một transaction nhiều tệp được nhìn thấy như một trạng thái hoàn chỉnh, thay vì một tập hợp các lần ghi thành công rời rạc.
