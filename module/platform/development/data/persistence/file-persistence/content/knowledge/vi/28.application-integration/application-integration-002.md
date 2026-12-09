# Thiết kế giao diện kho dữ liệu độc lập với định dạng lưu

Một ứng dụng thường bắt đầu bằng vài lời gọi đọc và ghi file trực tiếp. Khi số lượng chức năng tăng, controller, service và domain model dần biết quá nhiều chi tiết: tên file, thư mục, byte order, checksum, format version, cách ghi tạm, khóa và recovery. Khi muốn đổi định dạng hoặc cách lưu, thay đổi lan ra toàn bộ ứng dụng.

Cách giải quyết là thiết kế một **giao diện kho dữ liệu theo nhu cầu nghiệp vụ**, rồi đặt phần chuyển đổi định dạng và thao tác filesystem phía sau một adapter. Service chỉ yêu cầu đọc, tạo, cập nhật hoặc xóa một đối tượng theo hợp đồng đã định nghĩa. Adapter chịu trách nhiệm ánh xạ đối tượng sang bytes, tổ chức đường dẫn, kiểm tra format, khóa và ghi bền vững.

Giao diện cần ổn định về ý nghĩa, không chỉ ổn định về chữ ký hàm. Nếu adapter file bảo đảm cập nhật một record theo kiểu atomic và kiểm tra version, adapter mới cũng phải giữ đúng những semantics đó hoặc phải công bố rõ giới hạn tương thích. Một abstraction che giấu tên file nhưng không định nghĩa hành vi lỗi, đồng thời hay durability thì chưa đủ.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Trong chương **Tích hợp ứng dụng**, mục tiêu là tách hợp đồng truy cập dữ liệu khỏi cách mã hóa và tổ chức file để domain, application service và test không bị khóa vào một file format cụ thể.

## 1. Vì sao cần tách giao diện kho dữ liệu khỏi định dạng lưu?

Giả sử một service đọc tài khoản trực tiếp:

~~~java
Path path = root.resolve(accountId + ".dat");
byte[] bytes = Files.readAllBytes(path);
Account account = AccountCodec.decode(bytes);
~~~

Đoạn code ngắn nhưng service đang phụ thuộc vào nhiều quyết định hạ tầng:

- Dữ liệu được lưu thành một file cho mỗi tài khoản.
- Tên file được tạo từ accountId.
- File format được xử lý bởi AccountCodec.
- Dữ liệu được đọc toàn bộ vào bộ nhớ.
- Không có semantics rõ cho file không tồn tại, file hỏng hoặc format version mới.
- Không thể biết writer khác có đang thay file hay không.
- Không thể hiện atomicity, durability hoặc concurrency policy.

Khi chuyển từ một file cho mỗi record sang segment, journal hoặc database, service phải thay đổi theo. Unit test cũng cần tạo thư mục và file đúng format chỉ để kiểm tra nghiệp vụ.

Tách giao diện giúp:

- Service phụ thuộc vào hành vi nghiệp vụ thay vì Path và byte layout.
- Codec có thể thay đổi mà không làm đổi application service.
- Có thể thay file adapter bằng adapter khác nếu adapter mới thực hiện đúng contract.
- Kiểm thử nghiệp vụ không cần biết format lưu.
- Chính sách atomic write, lock, version và recovery được tập trung.
- Dễ quan sát, audit và xử lý lỗi ở một ranh giới thống nhất.

## 2. Kiến trúc các lớp

Một cấu trúc phổ biến:

~~~text
HTTP / CLI / Background Job
            |
            v
     Application Service
            |
            v
    Domain Repository Port
            |
            v
    File Repository Adapter
            |
       +----+------------------+
       |                       |
       v                       v
  Record Codec           Atomic File Writer
       |                       |
       v                       v
  File Format             Path / Files /
  Version / Checksum      FileChannel / Lock
       |                       |
       +-----------+-----------+
                   |
                   v
              Filesystem
~~~

Các lớp có trách nhiệm riêng:

| Lớp | Trách nhiệm | Không nên quyết định |
|---|---|---|
| Application service | Điều phối use case, authorization và transaction nghiệp vụ | Byte order, tên file |
| Domain model | Quy tắc và trạng thái hợp lệ của đối tượng | Đường dẫn vật lý |
| Repository port | Hợp đồng đọc/ghi theo nghiệp vụ | CRC, header, temp suffix |
| Repository adapter | Ánh xạ repository contract sang storage | Quy tắc nghiệp vụ tùy tiện |
| Codec | Encode/decode, version và validation cấu trúc | Quyền user trong ứng dụng |
| File writer | Atomic replace, force và publish | Ý nghĩa của Account |
| Filesystem | Lưu byte và cung cấp primitive của hệ điều hành | Business authorization |

Đây là cách tổ chức theo Ports and Adapters hoặc Hexagonal Architecture. Tên pattern không quan trọng bằng việc dependency hướng vào contract ổn định, còn chi tiết file nằm ở phía ngoài.

## 3. Hai loại giao diện cần phân biệt

Có thể cần hai abstraction khác nhau.

**Repository port hướng nghiệp vụ** được application service sử dụng. Nó nhận và trả domain object hoặc kiểu dữ liệu ứng dụng. Ví dụ: AccountRepository, DocumentRepository, EventStore.

**Byte storage port** là abstraction hạ tầng thấp hơn. Nó lưu blob hoặc byte sequence theo key. Ví dụ: ByteStore, BlobStore. Codec dùng giao diện này nếu muốn tách serialization khỏi phương tiện lưu.

| Tiêu chí | Repository port | Byte storage port |
|---|---|---|
| Người gọi | Application service | Codec/repository adapter |
| Đầu vào | Account, Document, ID, version | Key và byte[] hoặc stream |
| Hiểu nghiệp vụ | Có, ở mức use case | Không |
| Hiểu file format | Không | Không |
| Có thể thay file bằng SQL | Có nếu semantics tương thích | Không trực tiếp nếu SQL adapter cần mapping khác |
| Mục tiêu | Ổn định application logic | Tách codec khỏi storage backend |

Không cần tạo cả hai lớp trong mọi dự án. Với kho file nhỏ, repository port và codec riêng có thể đủ. Với hệ thống có nhiều loại format, nhiều storage backend hoặc cần test codec độc lập, byte storage port có thể hữu ích.

Tránh tạo nhiều abstraction chỉ để có thêm interface. Mỗi interface nên có một lý do thay đổi riêng.

## 4. Thiết kế repository contract theo nghiệp vụ

Một repository không nên chỉ là một tập CRUD tổng quát nếu nghiệp vụ có semantics cụ thể. Ví dụ tài khoản cần kiểm tra version khi cập nhật, trong khi event log cần append theo sequence.

Một contract đơn giản:

~~~java
import java.util.Optional;

public interface AccountRepository {
    Optional<Versioned<Account>> find(AccountId id)
        throws StorageException;

    Versioned<Account> insert(Account account)
        throws StorageException;

    Versioned<Account> replace(
        AccountId id,
        Account account,
        long expectedVersion
    ) throws StorageException;

    void delete(AccountId id, long expectedVersion)
        throws StorageException;
}
~~~

Ở đây:

- AccountId là kiểu ID miền nghiệp vụ.
- Account là domain object.
- Versioned<Account> mang version lưu trữ dùng cho optimistic concurrency.
- StorageException biểu diễn lỗi ở ranh giới lưu trữ.
- StorageConflictException có thể là subtype khi ID đã tồn tại hoặc version không khớp.

Contract cũng cần yêu cầu Account.id() phải khớp với tham số id trong replace. Nếu không, adapter có thể ghi nội dung của một account sang storage key của account khác. Quy tắc này nên được kiểm tra trước khi encode.

Không đưa Path, File, FileChannel, byte[] hoặc codec vào chữ ký repository. Những kiểu đó thuộc hạ tầng.

### 4.1. Kiểu dữ liệu mang version

Version nên được trả cùng object nếu ứng dụng cần phát hiện lost update:

~~~java
public final class Versioned<T> {
    private final T value;
    private final long version;

    public Versioned(T value, long version) {
        if (value == null || version < 0) {
            throw new IllegalArgumentException();
        }
        this.value = value;
        this.version = version;
    }

    public T value() {
        return value;
    }

    public long version() {
        return version;
    }
}
~~~

Service đọc version 12, sau đó cập nhật với expectedVersion 12. Nếu một writer khác đã cập nhật lên version 13, adapter phải trả conflict thay vì âm thầm ghi đè.

Không nên để domain object phải biết version của file nếu version chỉ là metadata concurrency. Nếu version là khái niệm nghiệp vụ như revision của tài liệu, có thể đặt nó trong domain model. Hãy xác định rõ hai loại version có giống nhau hay không.

## 5. Contract phải mô tả semantics, không chỉ method name

Hai adapter có thể cùng có method save nhưng hành vi khác nhau. Contract cần trả lời:

- Khi record chưa tồn tại, find trả Optional.empty hay ném exception?
- Insert có ghi đè record hiện có không?
- Replace có yêu cầu expectedVersion không?
- Delete là soft delete hay physical delete?
- Khi method trả về, dữ liệu đã nhìn thấy bởi reader khác chưa?
- Khi method trả về thành công, dữ liệu bền vững tới mức nào?
- Một thao tác áp dụng cho một record hay nhiều record?
- Retry sau timeout có thể thực hiện thao tác hai lần không?
- List/query có thứ tự và pagination ổn định không?
- Format version không hỗ trợ được xử lý ra sao?

Một contract có thể ghi rõ:

| Hành động | Semantics tối thiểu |
|---|---|
| find | Không tồn tại trả empty; dữ liệu hỏng trả corruption error |
| insert | Chỉ tạo mới; không ghi đè ID đã tồn tại |
| replace | So sánh expectedVersion; mismatch trả conflict |
| delete | Có semantics được công bố; không xóa nhầm version mới hơn |
| success return | Operation đã commit theo durability level đã định nghĩa |
| retry | Dùng operation ID hoặc idempotency rule nếu kết quả lần trước chưa rõ |

Không được chuyển file corruption thành “không tìm thấy”. Hai trạng thái đó có ý nghĩa hoàn toàn khác nhau.

## 6. Tách domain model khỏi persistence model

Domain model mô tả nghiệp vụ. Persistence model mô tả cách dữ liệu được biểu diễn trong một phiên bản file format.

Ví dụ domain model:

~~~java
public final class Account {
    private final AccountId id;
    private final OwnerId ownerId;
    private final Money balance;
    private final AccountStatus status;

    public Account(
            AccountId id,
            OwnerId ownerId,
            Money balance,
            AccountStatus status) {
        this.id = id;
        this.ownerId = ownerId;
        this.balance = balance;
        this.status = status;
    }

    public AccountId id() { return id; }
    public OwnerId ownerId() { return ownerId; }
    public Money balance() { return balance; }
    public AccountStatus status() { return status; }
}
~~~

Persistence DTO có thể chứa các field phục vụ format:

~~~java
final class AccountFileRecord {
    String accountId;
    String ownerId;
    long amountMinorUnits;
    String currencyCode;
    String statusCode;
    int schemaVersion;
}
~~~

Adapter chuyển đổi hai chiều:

~~~text
Account domain object
        |
        v
AccountFileRecord
        |
        v
AccountCodec
        |
        v
Bytes in versioned file format
~~~

Nếu thay đổi format từ amountMinorUnits sang decimal string, chỉ mapper và codec cần thay đổi. Domain vẫn dùng Money với quy tắc precision của nghiệp vụ.

Không đưa annotation hoặc class serialization cụ thể vào domain model nếu mục tiêu là domain không phụ thuộc format. Cũng không để DTO của file được trả trực tiếp cho controller.

## 7. Đặt codec phía sau adapter

Codec nên có contract nhỏ, dễ kiểm thử:

~~~java
public interface RecordCodec<T> {
    byte[] encode(T value) throws FormatException;
    T decode(byte[] bytes) throws FormatException;
}
~~~

Có thể có codec riêng cho persistence DTO thay vì domain object:

~~~java
interface AccountRecordMapper {
    AccountFileRecord toFileRecord(Account account);
    Account toDomain(AccountFileRecord record) throws FormatException;
}
~~~

Luồng ghi:

1. Repository nhận Account.
2. Mapper chuyển Account sang AccountFileRecord.
3. Codec encode record thành bytes.
4. File writer ghi bytes theo atomic/durability protocol.
5. Repository trả Versioned<Account> sau commit.

Luồng đọc:

1. Repository resolve ID thành storage key.
2. File reader đọc bytes.
3. Codec kiểm tra magic, version, length, checksum và decode.
4. Mapper tạo domain object.
5. Domain validation kiểm tra bất biến nghiệp vụ.
6. Repository trả kết quả cho service.

Codec không được tự quyết định user có quyền đọc record hay không. Authorization thuộc application boundary. Codec chịu trách nhiệm format và cấu trúc dữ liệu.

## 8. File adapter là nơi Path và Files xuất hiện

File adapter biết root directory, path mapping và file layout. Đây là nơi hợp lý để dùng Java NIO.

~~~java
final class FileAccountRepository implements AccountRepository {
    private final Path root;
    private final RecordCodec<AccountFileRecord> codec;
    private final AccountRecordMapper mapper;
    private final AtomicFileWriter writer;
    private final AccountPathResolver paths;

    FileAccountRepository(
            Path root,
            RecordCodec<AccountFileRecord> codec,
            AccountRecordMapper mapper,
            AtomicFileWriter writer,
            AccountPathResolver paths) {
        this.root = root;
        this.codec = codec;
        this.mapper = mapper;
        this.writer = writer;
        this.paths = paths;
    }

    // find, insert, replace and delete implement the repository contract.
}
~~~

Đoạn code thể hiện dependency của adapter. Các method thực tế phải áp dụng lock, version check, corruption mapping và commit protocol. Không đặt toàn bộ logic đọc/ghi vào constructor.

Không để service gọi Files.exists, Files.readAllBytes hoặc Files.delete trực tiếp. Nếu service làm vậy, abstraction bị phá vỡ và chính sách lưu trữ lại phân tán.

## 9. Ánh xạ ID sang storage key an toàn

Repository nhận AccountId, không nhận path tùy ý từ request. Adapter chuyển ID thành key và key thành path.

Ví dụ:

~~~java
final class AccountPathResolver {
    private final Path root;

    AccountPathResolver(Path root) {
        this.root = root.toAbsolutePath().normalize();
    }

    Path pathFor(AccountId id) {
        if (id == null || id.value() == null || id.value().isEmpty()) {
            throw new IllegalArgumentException("AccountId không hợp lệ");
        }
        String safeKey = encodeStableId(id.value());
        Path target = root.resolve(safeKey + ".acct").normalize();

        if (!target.startsWith(root)) {
            throw new IllegalArgumentException("ID ngoài storage root");
        }
        return target;
    }

    private String encodeStableId(String value) {
        byte[] bytes = value.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        return java.util.Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }
}
~~~

Ví dụ dùng Base64 URL-safe, có từ Java 8. Cần giới hạn chiều dài AccountId để tên file không vượt giới hạn filesystem. Có thể dùng digest ổn định nếu ID dài; khi dùng digest, phải giữ ID gốc trong record và xử lý collision theo cách an toàn.

Không nối chuỗi ID do caller cung cấp trực tiếp vào path. Cần bảo vệ root khỏi symlink/junction và kiểm soát quyền ghi thư mục để giảm path traversal và TOCTOU.

Storage key là chi tiết adapter. Không trả path vật lý ra API hoặc log không kiểm soát.

## 10. Ghi an toàn là trách nhiệm của adapter

Repository contract cần nói rõ khi nào thao tác được coi là thành công. File adapter thường dùng temp file cùng thư mục, ghi đủ bytes, force file rồi move để publish.

Một primitive hạ tầng có thể là:

~~~java
interface AtomicFileWriter {
    void createNew(Path target, byte[] content) throws IOException;
    void replace(Path target, byte[] content) throws IOException;
}
~~~

Hai thao tác có semantics khác nhau:

- createNew không được ghi đè target đã tồn tại.
- replace thay nội dung target theo quy tắc atomic replacement được hỗ trợ.

Không triển khai createNew bằng check-then-write đơn giản vì hai process có thể cùng thấy target chưa tồn tại rồi cùng ghi. Cần CREATE_NEW, lock theo protocol hoặc cơ chế publish không ghi đè có tính nguyên tử.

Atomic move không tự bảo đảm durability khi mất điện. FileChannel.force(true) đồng bộ nội dung và metadata của file theo provider, còn đồng bộ directory entry sau rename phụ thuộc nền tảng. Contract phải ghi rõ mức bảo đảm thực tế và adapter không được tuyên bố mạnh hơn khả năng của filesystem.

## 11. Định nghĩa durability và visibility

Một repository contract tốt nên mô tả ít nhất ba thuộc tính:

**Visibility:** sau khi replace trả về thành công, những reader tuân thủ cùng protocol nhìn thấy version mới từ thời điểm nào?

**Atomicity:** reader có thể nhìn thấy file bị ghi một nửa hay chỉ thấy version cũ hoặc version mới?

**Durability:** nếu process hoặc máy dừng sau khi method trả về, mức dữ liệu nào được đảm bảo tồn tại?

Ví dụ contract cho một record:
- Reader chỉ nhận một frame đã commit và checksum hợp lệ.
- Replace publish toàn bộ file mới như một lần thay thế theo semantics filesystem đã kiểm thử.
- Method chỉ trả thành công sau khi file được force theo cấu hình durability.
- Bảo đảm sau mất điện phụ thuộc filesystem/provider và bước đồng bộ metadata thư mục của nền tảng.

Không dùng một từ “save” để che giấu khác biệt giữa buffered write, atomic visibility và power-loss durability.

## 12. Concurrency và optimistic version

Nếu hai request cùng đọc version 4 và cập nhật, một request không được âm thầm ghi đè request kia.

Luồng:

~~~text
Writer A reads version 4
Writer B reads version 4
       |                 |
       v                 v
A replace(expected=4)  B replace(expected=4)
       |                 |
       v                 v
A commits version 5    B gets conflict
~~~

File adapter có thể phối hợp:
- Lock trong JVM để serialize thread cùng process.
- FileLock hoặc lock file để phối hợp process nếu mọi writer tuân thủ protocol.
- Expected version để phát hiện stale update.
- Atomic replace để publish file hoàn chỉnh.

FileLock là advisory trên nhiều nền tảng và chỉ hiệu quả khi các process cùng tuân thủ. Không xem nó là authorization boundary hoặc cơ chế chống process không hợp tác.

Không giữ lock lâu trong khi gọi dịch vụ mạng hoặc xử lý công việc không liên quan. Giữ critical section đủ để đọc version, xác minh và commit.

## 13. Transaction nhiều record phải được công bố rõ

Một repository method replace một account có thể bảo đảm atomic cho một file. Điều đó không tự tạo transaction atomic cho nhiều account.

Ví dụ chuyển tiền:
1. Trừ tiền từ tài khoản A.
2. Cộng tiền vào tài khoản B.
3. Ghi transaction record.

Nếu process crash sau bước 1, kho có thể mất cân bằng nếu không có transaction protocol.

Có ba lựa chọn:
- Thiết kế một journal/transaction log để commit nhiều thay đổi như một đơn vị.
- Lưu các record liên quan trong một aggregate file có atomic replacement.
- Chuyển sang storage engine có transaction phù hợp.

Không thêm method transfer vào interface rồi giả định adapter nào cũng có thể thực hiện atomic multi-record transaction. Nếu use case yêu cầu transaction, contract phải mô tả isolation, atomicity, recovery và durability của transaction đó.

## 14. Không biến generic CRUD thành abstraction quá rộng

Một interface kiểu:

~~~java
interface Repository<T, ID> {
    T get(ID id);
    void save(T value);
    void delete(ID id);
}
~~~

có thể hữu ích cho một số CRUD đơn giản nhưng thường thiếu semantics quan trọng:
- Save là insert hay replace?
- Có kiểm tra version không?
- Delete là tombstone hay physical delete?
- Có uniqueness constraint không?
- Có transaction không?
- Có idempotency không?
- Có query theo nghiệp vụ không?

Một repository cụ thể như AccountRepository có thể đặt tên method theo hành vi rõ hơn. Với event log, dùng EventStore.append hoặc readAfter(sequence) sẽ phản ánh semantics tốt hơn save/delete.

Tránh generic interface buộc mọi adapter giả vờ hỗ trợ một capability mà nó không có.

## 15. Query và pagination cũng là một phần contract

Nếu service cần tìm record theo owner, status hoặc thời gian, contract phải mô tả:
- Bộ lọc có semantics nào?
- Kết quả có thứ tự ổn định không?
- Pagination dùng offset hay cursor?
- Khi dữ liệu thay đổi giữa hai page, có thể trùng hoặc bỏ record không?
- Có giới hạn page size không?
- Query có nhất quán theo một snapshot/generation không?

Offset pagination dễ triển khai nhưng có thể bỏ hoặc lặp record khi dữ liệu thay đổi. Cursor pagination dựa trên stable key hoặc sequence thường phù hợp hơn với kho file append-only.

Không trả toàn bộ file hoặc toàn bộ kho nếu dữ liệu có thể tăng lớn. Dùng iterator/stream có lifecycle rõ hoặc page có giới hạn.

Nếu interface trả Stream, cần xác định ai đóng resource và exception phát sinh giữa lúc consume được xử lý thế nào. Stream không nên giữ file handle lâu mà caller không biết.

## 16. Phân loại lỗi ở repository boundary

Lỗi filesystem và lỗi format cần được chuyển thành error model có ý nghĩa với application service.

| Lỗi gốc | Error ở repository | Cách xử lý điển hình |
|---|---|---|
| File không tồn tại | Empty result hoặc NotFound theo contract | Trả 404 hoặc xử lý tạo mới |
| Permission denied | StorageAccessException | Alert vận hành, không retry vô hạn |
| Disk full | StorageCapacityException | Dừng write, cảnh báo capacity |
| File truncate/CRC sai | DataCorruptionException | Quarantine, recovery hoặc điều tra |
| Format version mới | UnsupportedFormatException | Nâng cấp reader hoặc từ chối rõ |
| Expected version mismatch | StorageConflictException | Đọc lại và xử lý conflict |
| I/O tạm thời | StorageUnavailableException | Retry có giới hạn nếu operation an toàn |
| Lock timeout | StorageBusyException | Backoff hoặc trả conflict/busy |

Không bắt mọi IOException rồi trả Optional.empty. Không chuyển corruption thành NotFound. Không retry mọi exception vì retry một write có kết quả chưa rõ có thể tạo duplicate hoặc ghi đè dữ liệu mới.

Giữ nguyên cause chain cho log nội bộ. Thông báo cho caller không nên lộ absolute path, tên thư mục nhạy cảm hoặc cấu trúc hạ tầng.

## 17. Idempotency khi caller retry

Một request có thể timeout sau khi file đã được commit nhưng trước khi caller nhận response. Caller gửi lại request; nếu adapter tạo record lần nữa, dữ liệu có thể bị nhân đôi.

Có thể dùng operation ID hoặc idempotency key:
- Caller tạo ID ổn định cho một yêu cầu nghiệp vụ.
- Repository ghi nhận kết quả đã commit gắn với ID đó.
- Retry cùng ID trả kết quả đã có hoặc báo trạng thái đang xử lý.
- Dùng ID khác cho thao tác nghiệp vụ mới.

Idempotency record cần được commit cùng transaction nghiệp vụ hoặc có recovery protocol. Nếu lưu riêng rồi crash giữa hai file, vẫn có thể tạo trạng thái mâu thuẫn.

Không coi method replace là idempotent chỉ vì ghi cùng bytes hai lần. Version, audit event, counter hoặc side effect có thể khác nhau.

## 18. Schema evolution không được rò rỉ lên service

Format file có thể thay đổi theo thời gian:
- Thêm field.
- Đổi enum representation.
- Thay decimal encoding.
- Thêm checksum.
- Chuyển từ file đơn sang segment.
- Tách index khỏi record data.

Repository contract nên giữ domain semantics ổn định. Adapter có thể:
- Đọc nhiều format version.
- Migrate dữ liệu khi đọc hoặc bằng migration job.
- Ghi format version mới.
- Dùng mapper giữa domain và persistence DTO.
- Từ chối version không hỗ trợ bằng error cụ thể.

Service không nên có điều kiện như “nếu formatVersion == 2 thì đọc field khác”. Đó là chi tiết của adapter.

Không tự động ghi lại toàn bộ kho khi chỉ đọc một record nếu migration có thể gây write amplification hoặc thay đổi durability. Chọn lazy migration, background migration hoặc offline migration theo policy.

## 19. Configuration và lifecycle của adapter

File adapter cần cấu hình riêng:
- Storage root.
- Giới hạn kích thước record.
- Lock timeout.
- Durability policy.
- Retention và quarantine directory.
- Format version được ghi.
- Format version được đọc.
- Quyền filesystem mong đợi.

Kiểm tra cấu hình lúc khởi động:
1. Root tồn tại hoặc được tạo theo policy.
2. Root là thư mục hợp lệ, không phải symlink ngoài dự kiến.
3. Service account có quyền cần thiết.
4. Filesystem/provider hỗ trợ các thao tác bắt buộc.
5. Lock mechanism hoạt động.
6. Có đủ capacity headroom.
7. Format reader có thể đọc generation hiện hành.
8. Không có migration dang dở cần recovery trước khi phục vụ traffic.

Nếu adapter giữ FileChannel, executor hoặc lock manager, cần lifecycle rõ ràng. Có thể triển khai AutoCloseable để application container đóng adapter khi shutdown. Không mở channel cho mỗi object rồi quên đóng.

## 20. Dependency injection và thay adapter

Application service nhận repository qua constructor:

~~~java
final class AccountQueryService {
    private final AccountRepository accounts;

    AccountQueryService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    Optional<Versioned<Account>> find(AccountId id)
            throws StorageException {
        return accounts.find(id);
    }
}
~~~

Ở composition root, ứng dụng chọn adapter:

~~~java
AccountRepository accounts = new FileAccountRepository(
    config.storageRoot(),
    accountCodec,
    accountMapper,
    atomicFileWriter,
    pathResolver
);

AccountQueryService queryService = new AccountQueryService(accounts);
~~~

Nếu chuyển sang adapter khác, chỉ composition root cần thay implementation, với điều kiện adapter mới đáp ứng contract về transaction, version, consistency và error semantics.

Không chọn adapter bằng cách kiểm tra class name bên trong application service. Dùng dependency injection hoặc factory ở composition root.

## 21. Kiểm thử contract độc lập với adapter

Một bộ contract test mô tả hành vi repository mà mọi adapter phải đáp ứng.

Ví dụ các test:
- find ID không tồn tại trả empty.
- insert ID mới tạo version ban đầu theo contract.
- insert ID trùng trả conflict.
- replace đúng expectedVersion thành công.
- replace stale version trả conflict và giữ dữ liệu mới.
- delete không xóa nhầm version mới.
- corruption không bị coi là NotFound.
- dữ liệu đọc lại tương đương object đã ghi.
- operation retry theo idempotency contract không tạo duplicate.
- query pagination giữ thứ tự/cursor theo quy định.

Có thể chạy phần contract test chung trên in-memory adapter và file adapter. In-memory adapter giúp test nhanh các semantics như insert, version conflict và query; nó không thể chứng minh durability, atomic move, FileLock hoặc recovery sau restart. Những bảo đảm đó cần test riêng trên file adapter và filesystem thật.

## 22. Kiểm thử riêng cho file adapter

File adapter cần thêm test đặc thù:
- Atomic replacement không để reader thấy file nửa ghi.
- Crash trước/sau force và move được recovery đúng.
- Temp file được cleanup hoặc quarantine.
- Path traversal và symlink bị chặn.
- Permission denied được ánh xạ đúng.
- Disk full không publish record dở dang.
- File format version cũ vẫn đọc được.
- Checksum sai trả corruption error.
- Hai process cùng cập nhật không làm mất dữ liệu.
- FileLock timeout được xử lý.
- Restart mở lại đúng generation.
- Manifest và index nhất quán với data.

Chạy test trên filesystem và hệ điều hành triển khai thực tế khi semantics phụ thuộc provider. Một test trên in-memory filesystem không chứng minh atomic move, force hoặc lock hoạt động giống NTFS/POSIX.

## 23. Decorator cho logging, metrics và audit

Có thể bọc repository bằng decorator mà không sửa domain adapter:

~~~java
final class ObservedAccountRepository implements AccountRepository {
    private final AccountRepository delegate;
    private final StorageMetrics metrics;
    private final StorageAudit audit;

    ObservedAccountRepository(
            AccountRepository delegate,
            StorageMetrics metrics,
            StorageAudit audit) {
        this.delegate = delegate;
        this.metrics = metrics;
        this.audit = audit;
    }

    @Override
    public Optional<Versioned<Account>> find(AccountId id)
            throws StorageException {
        long started = System.nanoTime();
        try {
            Optional<Versioned<Account>> result = delegate.find(id);
            String outcome = result.isPresent() ? "found" : "not_found";
            metrics.recordFind(System.nanoTime() - started, outcome);
            audit.recordRead(id, outcome);
            return result;
        } catch (StorageException ex) {
            String outcome = classify(ex);
            metrics.recordFind(System.nanoTime() - started, outcome);
            audit.recordReadFailure(id, outcome);
            throw ex;
        }
    }

    // insert, replace and delete use the same observation pattern.
}
~~~

Decorator có thể ghi:
- Latency theo operation.
- Số success, not-found, conflict và failure.
- Bytes đọc/ghi.
- Lock wait time.
- Corruption count.
- Format version đang đọc.
- Commit và recovery duration.

Không đưa accountId hoặc path không giới hạn vào metric label. Không log payload, secret hoặc dữ liệu cá nhân. Audit event và metric có mục tiêu khác nhau: metric đo xu hướng; audit truy vết hành động cụ thể.

## 24. Những điều không nên đưa vào repository contract

Tránh:
- Trả Path hoặc File cho application service.
- Cho service truyền tên file tùy ý.
- Trả byte[] nếu service chỉ cần domain object.
- Cho service chọn CRC algorithm hoặc compression codec.
- Bắt caller tự quản lý FileLock.
- Expose suffix .tmp hoặc cấu trúc thư mục.
- Để service kiểm tra format version.
- Dùng exception IOException trực tiếp trong domain model.
- Đưa tên class của adapter vào business rule.
- Hứa transaction nhiều record khi adapter chỉ atomic một file.

Nếu một use case thực sự cần stream dữ liệu lớn, định nghĩa một streaming port riêng với lifecycle, backpressure và close semantics rõ ràng thay vì làm rò rỉ FileChannel.

## 25. Khi nào abstraction làm tăng độ phức tạp?

Không phải mọi thao tác file đều cần repository tổng quát. Một script nội bộ chỉ đọc một file cấu hình bất biến có thể dùng Files trực tiếp. Abstraction hữu ích khi:
- Có nhiều caller cùng dùng một kho.
- Có nghiệp vụ cần transaction hoặc version.
- Format có thể thay đổi.
- Cần nhiều adapter hoặc test double.
- Cần chính sách lỗi, concurrency và durability thống nhất.
- Storage code bắt đầu lặp lại.

Nếu chỉ tạo interface một method rồi adapter chuyển tiếp nguyên xi tới Files.readAllBytes, lợi ích thấp. Hãy thiết kế contract quanh những semantics mà ứng dụng thực sự cần.

## 26. Checklist thiết kế giao diện kho dữ liệu

- Application service phụ thuộc repository port.
- Domain model không chứa Path hoặc file-format class.
- Persistence DTO tách khỏi domain model khi format có thể thay đổi.
- Codec chịu trách nhiệm encode/decode và version.
- Adapter chịu trách nhiệm mapping key, path, lock và atomic write.
- Insert, replace và delete có semantics riêng.
- Version check ngăn lost update.
- Durability, visibility và atomicity được mô tả.
- Multi-record transaction chỉ được công bố khi có protocol hỗ trợ.
- Error model phân biệt not-found, conflict, corruption, capacity và unavailable.
- Retry có idempotency rule.
- Query và pagination có ordering/consistency semantics.
- Format migration nằm trong adapter.
- Configuration và lifecycle được kiểm tra lúc khởi động.
- Contract test chạy trên mọi adapter.
- File-specific integration test chạy trên filesystem thật.
- Logging và metrics không làm lộ payload hoặc tạo cardinality không giới hạn.

## 27. Những nguyên tắc cần giữ trong mã nguồn

- Giữ dependency từ application service hướng vào interface ổn định.
- Không để Path, Files, FileChannel và byte layout lan vào domain.
- Định nghĩa repository contract theo hành vi nghiệp vụ.
- Phân biệt insert, replace, delete và append.
- Tách domain model, persistence DTO và codec.
- Đặt format version và migration phía sau adapter.
- Công bố atomicity, durability, visibility và transaction scope.
- Dùng expected version hoặc lock để xử lý concurrent update.
- Không chuyển corruption thành not-found.
- Không retry write mơ hồ nếu thiếu idempotency.
- Không hứa multi-file atomicity khi chỉ có atomic replace một file.
- Kiểm tra path và storage root tại adapter.
- Test contract chung và test filesystem riêng.
- Thay adapter chỉ khi semantics của nó đáp ứng contract.
- Đưa logging, metrics và audit vào decorator hoặc boundary phù hợp.

Thiết kế giao diện kho dữ liệu độc lập với định dạng lưu giúp ứng dụng phụ thuộc vào hành vi mà nghiệp vụ cần, còn cách mã hóa và tổ chức file được giữ ở adapter. Repository contract phải nói rõ semantics đọc, tạo, cập nhật, xóa, version, lỗi, concurrency và durability. Khi domain model, persistence DTO, codec và file writer có ranh giới rõ, hệ thống có thể thay đổi format hoặc storage backend mà không kéo chi tiết filesystem vào toàn bộ ứng dụng.

