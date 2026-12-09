# Xây dựng chỉ mục trong bộ nhớ khi khởi động

Khi dữ liệu được lưu thành nhiều tệp, mỗi lần tra cứu không nên phải duyệt toàn bộ thư mục rồi mở từng tệp để tìm bản ghi cần thiết. Ứng dụng có thể xây dựng một **chỉ mục trong bộ nhớ (in-memory index)** khi khởi động: đọc dữ liệu lưu bền vững, xác thực bản ghi, tạo các cấu trúc tra cứu như map theo ID hoặc danh sách theo loại, rồi công bố một snapshot chỉ mục cho các request.

Chỉ mục giúp tra cứu nhanh trong thời gian ứng dụng chạy. Dữ liệu gốc trên đĩa vẫn là nguồn có thể phục hồi; chỉ mục trong heap là cấu trúc dẫn xuất và có thể được xây dựng lại sau restart. Vì vậy, ứng dụng cần kiểm soát thứ tự khởi động, tính nhất quán của lần quét, việc công bố snapshot, lỗi dữ liệu và cập nhật phát sinh sau khi chỉ mục đã được tạo.

Bài học này tập trung vào module lưu trữ bền vững bằng tệp trong Java. Nội dung trình bày cách quét và phân tích dữ liệu khi khởi động, thiết kế khóa và secondary index, xây dựng snapshot bất biến, phát hành an toàn cho reader, xử lý dữ liệu thay đổi trong lúc quét và kiểm thử để tránh công bố một chỉ mục thiếu hoặc cũ.

## 1. Chỉ mục trong bộ nhớ giải quyết vấn đề gì?

Giả sử ứng dụng lưu mỗi khách hàng thành một tệp:

~~~text
data/
├── customer-001.json
├── customer-002.json
├── customer-003.json
└── ...
~~~

Nếu mỗi request cần tìm khách hàng theo ID bằng cách duyệt thư mục, chi phí tăng theo số lượng tệp. Nếu cần tìm theo email hoặc loại khách hàng, ứng dụng có thể phải mở và phân tích nhiều tệp hơn nữa.

Khi khởi động, ứng dụng có thể đọc các bản ghi một lần và xây dựng:

- Map từ ID sang bản ghi hoặc metadata của bản ghi.
- Map từ email chuẩn hóa sang ID.
- Map từ loại dữ liệu sang tập ID.
- Map từ trạng thái sang số lượng hoặc danh sách ID.
- Cấu trúc sắp xếp theo thời gian tạo hoặc thời gian cập nhật.

Sau khi index sẵn sàng, tra cứu theo khóa thường gần O(1) với HashMap; tra cứu theo thứ tự có thể dùng TreeMap hoặc cấu trúc phù hợp khác. Chi phí khởi động và bộ nhớ tăng lên, đổi lại request không phải quét lại toàn bộ kho dữ liệu.

Chỉ mục không phải bản sao tùy ý của mọi byte. Chỉ đưa vào những trường cần cho truy vấn. Nếu lưu toàn bộ payload của hàng triệu tệp trong heap, ứng dụng có thể tốn quá nhiều bộ nhớ và thời gian GC.

## 2. Dữ liệu gốc và chỉ mục có vai trò khác nhau

Thiết kế phải phân biệt:

| Thành phần | Vai trò | Vòng đời |
|---|---|---|
| Data files | Dữ liệu nghiệp vụ lưu bền vững | Tồn tại qua restart |
| Manifest/catalog | Mô tả generation, schema hoặc tập tệp | Được cập nhật theo giao thức lưu trữ |
| In-memory index | Cấu trúc tra cứu dẫn xuất | Được tạo khi startup và cập nhật khi chạy |
| Optional index snapshot | Bản cache index lưu trên đĩa để tăng tốc startup | Có thể bỏ và xây dựng lại nếu không hợp lệ |

Nếu chỉ mục trong bộ nhớ bị mất khi process dừng, ứng dụng vẫn phải có khả năng tái tạo nó từ dữ liệu gốc hoặc một snapshot index có thể xác minh. Không nên coi HashMap trong heap là nguồn chân lý duy nhất.

Một tệp index cache trên đĩa có thể rút ngắn startup, nhưng phải có version, checksum, generation của dữ liệu nguồn và schema. Nếu không khớp, bỏ cache và rebuild từ nguồn có thẩm quyền.

## 3. Xác định truy vấn trước khi chọn cấu trúc index

Không nên tạo index cho mọi trường theo thói quen. Hãy liệt kê các truy vấn thực tế:

| Truy vấn | Cấu trúc có thể dùng |
|---|---|
| Tìm theo ID duy nhất | Map<ID, Entry> |
| Tìm theo email duy nhất | Map<NormalizedEmail, ID> |
| Tìm mọi bản ghi theo type | Map<Type, Set<ID>> |
| Tìm theo trạng thái | Map<Status, Set<ID>> |
| Duyệt theo thời gian | NavigableMap<Instant, Set<ID>> |
| Tìm theo prefix | Trie, sorted map hoặc cấu trúc chuyên biệt |

Mỗi secondary index làm tăng bộ nhớ và chi phí cập nhật. Nếu một trường ít được truy vấn hoặc có cardinality rất lớn, có thể thực hiện truy vấn chậm hơn từ primary index hoặc một catalog phân trang.

Đặt tên rõ ràng cho primary key và secondary key. Chuẩn hóa email, mã vùng hoặc chuỗi tìm kiếm theo một quy tắc duy nhất khi ghi và khi tra cứu. Không chuẩn hóa tùy tiện đường dẫn thành chữ thường vì filesystem có thể phân biệt hoa/thường.

## 4. Thiết kế entry của chỉ mục

Một entry nên chứa dữ liệu tối thiểu cần để tra cứu hoặc mở bản ghi:

~~~java
import java.nio.file.Path;
import java.time.Instant;

record IndexEntry(
        String id,
        String type,
        String normalizedEmail,
        Path relativePath,
        long generation,
        Instant updatedAt) {
}
~~~

Ví dụ dùng Java record, yêu cầu Java 16 trở lên. Với Java 8 hoặc Java 11, có thể dùng class bất biến có constructor và getter. Các trường như String, Path và Instant đều bất biến; nếu entry chứa mảng byte hoặc collection, phải sao chép phòng vệ khi nhận và khi trả ra.

Nên lưu relative path so với root đã cấu hình thay vì đường dẫn tuyệt đối của máy đang chạy. Khi mở lại dữ liệu, ứng dụng ghép root với relative path và xác minh đường dẫn vẫn nằm trong phạm vi được phép.

Generation cho biết entry thuộc phiên bản dữ liệu nào. Nếu một file được thay thế, entry cũ có thể trỏ tới nội dung không còn tương ứng; generation giúp phát hiện index đã cũ.

## 5. Quét thư mục và xây dựng primary index

Với dữ liệu được tổ chức thành tệp, Files.walkFileTree có thể duyệt cây thư mục. Trong lúc duyệt, ứng dụng phân tích từng tệp và thêm entry vào một map cục bộ:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.Map;

static Map<String, IndexEntry> scanPrimaryIndex(
        Path root, long generation) throws IOException {
    Path absoluteRoot = root.toAbsolutePath().normalize();
    Map<String, IndexEntry> candidate = new HashMap<>();

    Files.walkFileTree(
            absoluteRoot,
            new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs)
                        throws IOException {
                    if (!attrs.isRegularFile()) {
                        return FileVisitResult.CONTINUE;
                    }

                    Path relative = absoluteRoot.relativize(file);
                    IndexEntry entry = readIndexEntry(
                            file, relative, generation);

                    IndexEntry previous =
                            candidate.putIfAbsent(entry.id(), entry);
                    if (previous != null) {
                        throw new IOException(
                                "Trùng ID " + entry.id()
                                + " tại " + previous.relativePath()
                                + " và " + relative);
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path file, IOException error) throws IOException {
                    throw new IOException(
                            "Không thể kiểm kê " + file, error);
                }
            });

    return candidate;
}
~~~

Hàm readIndexEntry là parser của ứng dụng: đọc file, xác minh schema, checksum hoặc header, rồi trả về entry hợp lệ. Ví dụ trên dùng chính sách strict: nếu một tệp không đọc được hoặc có ID trùng, toàn bộ lần build thất bại. Chính sách khác có thể ghi nhận lỗi và khởi động ở chế độ hạn chế, nhưng không được âm thầm bỏ qua lỗi rồi tuyên bố index đầy đủ.

Files.walkFileTree mặc định không đi theo symbolic link. Đây thường là lựa chọn phù hợp cho kho dữ liệu có root được kiểm soát. Nếu ứng dụng cho phép link, cần chính sách containment và vòng lặp riêng.

## 6. Phát hiện dữ liệu trùng khóa

Primary index thường giả định ID duy nhất. Nếu hai file cùng khai báo một ID, không nên để HashMap ghi đè entry trước mà không báo lỗi:

~~~java
IndexEntry previous = byId.putIfAbsent(entry.id(), entry);
if (previous != null) {
    throw new DuplicateRecordIdException(
            entry.id(),
            previous.relativePath(),
            entry.relativePath());
}
~~~

Trùng khóa có thể do:

- Một lần ghi bị retry và tạo file mới mà chưa dọn file cũ.
- File được copy thủ công.
- Hai writer tạo cùng ID do thiếu khóa hoặc thiếu kiểm tra uniqueness.
- Một lần restore kết hợp nhầm hai generation.
- Parser đọc nhầm ID do schema hoặc encoding không nhất quán.

Nếu ID được phép xuất hiện nhiều lần, cấu trúc phải thể hiện điều đó, chẳng hạn Map<Key, List<Entry>>. Không nên dùng Map<Key, Entry> rồi âm thầm chọn file cuối cùng theo thứ tự duyệt vì thứ tự filesystem không phải quy tắc nghiệp vụ ổn định.

## 7. Xây dựng secondary index

Sau khi có primary map, có thể tạo secondary index trong một lượt:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static Map<String, List<String>> buildTypeIndex(
        Map<String, IndexEntry> byId) {
    Map<String, List<String>> mutable = new HashMap<>();

    for (IndexEntry entry : byId.values()) {
        mutable.computeIfAbsent(
                entry.type(), ignored -> new ArrayList<>())
                .add(entry.id());
    }

    Map<String, List<String>> result = new HashMap<>();
    mutable.forEach((type, ids) -> {
        ids.sort(String::compareTo);
        result.put(type, List.copyOf(ids));
    });
    return Map.copyOf(result);
}
~~~

Ví dụ tạo Map từ type sang danh sách ID đã sắp xếp. Việc sắp xếp giúp kết quả tra cứu ổn định giữa các lần khởi động, không phụ thuộc thứ tự duyệt thư mục hoặc thứ tự iteration của HashMap.

Với secondary index có tính duy nhất như email, hãy dùng putIfAbsent và báo lỗi khi hai ID cùng có email chuẩn hóa. Với index nhiều giá trị, dùng Set hoặc List tùy yêu cầu thứ tự và khả năng trùng lặp.

Ví dụ kiểm tra uniqueness khi build index email:

~~~java
Map<String, String> idByEmail = new HashMap<>();
for (IndexEntry entry : byId.values()) {
    String email = entry.normalizedEmail();
    if (email == null || email.isBlank()) {
        continue;
    }

    String previousId = idByEmail.putIfAbsent(email, entry.id());
    if (previousId != null) {
        throw new IOException(
                "Email bị trùng giữa ID "
                + previousId + " và " + entry.id());
    }
}
~~~

Đoạn mã giả định email rỗng không tham gia index. Nếu nghiệp vụ yêu cầu email bắt buộc, hãy từ chối entry thiếu email thay vì continue.

## 8. Chuẩn hóa khóa tra cứu

Khóa được chuẩn hóa khi build phải giống hệt cách chuẩn hóa khi request tra cứu:

~~~java
import java.text.Normalizer;
import java.util.Locale;

static String normalizeEmail(String email) {
    String trimmed = email.trim();
    String normalized = Normalizer.normalize(
            trimmed, Normalizer.Form.NFKC);
    return normalized.toLowerCase(Locale.ROOT);
}
~~~

Đây chỉ là ví dụ chuẩn hóa kỹ thuật; quy tắc email thực tế cần phù hợp với chính sách nghiệp vụ và không phải mọi hệ thống đều được phép coi phần local-part không phân biệt hoa/thường. Điều quan trọng là quy tắc phải nhất quán, có version và được áp dụng ở cả lúc ghi lẫn lúc tra cứu.

Khi thay đổi quy tắc chuẩn hóa, index cũ có thể không còn hợp lệ. Ghi indexSchemaVersion hoặc normalizationVersion để buộc rebuild sau khi nâng cấp.

## 9. Tạo một snapshot bất biến hoàn chỉnh

Không nên để reader nhìn thấy một map đang được build hoặc cập nhật từng phần. Tạo toàn bộ cấu trúc ở biến cục bộ, sau đó đóng gói thành snapshot:

~~~java
import java.util.List;
import java.util.Map;

record IndexSnapshot(
        long generation,
        Map<String, IndexEntry> byId,
        Map<String, List<String>> idsByType,
        Map<String, String> idByEmail) {
}
~~~

Khi tạo snapshot, cần sao chép mọi map và collection lồng bên trong:

~~~java
static IndexSnapshot freeze(
        long generation,
        Map<String, IndexEntry> byId,
        Map<String, List<String>> idsByType,
        Map<String, String> idByEmail) {

    Map<String, List<String>> frozenTypes = new HashMap<>();
    idsByType.forEach((type, ids) ->
            frozenTypes.put(type, List.copyOf(ids)));

    return new IndexSnapshot(
            generation,
            Map.copyOf(byId),
            Map.copyOf(frozenTypes),
            Map.copyOf(idByEmail));
}
~~~

Map.copyOf và List.copyOf có từ Java 10. Chúng tạo collection không sửa được qua reference trả ra; entry bên trong cũng cần bất biến. Nếu dùng Java 8, có thể sao chép map và bọc bằng Collections.unmodifiableMap, đồng thời sao chép và bọc các list con.

Snapshot bất biến làm cho nhiều reader có thể truy vấn cùng lúc mà không cần khóa đọc cho từng map. Writer xây snapshot mới rồi công bố một reference mới.

## 10. Công bố index an toàn cho reader

Dùng AtomicReference để thay snapshot hiện hành:

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class IndexRegistry {
    private final AtomicReference<IndexSnapshot> current =
            new AtomicReference<>();

    void publish(IndexSnapshot completeSnapshot) {
        current.set(completeSnapshot);
    }

    IndexSnapshot snapshot() {
        IndexSnapshot snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException(
                    "Index chưa sẵn sàng");
        }
        return snapshot;
    }

    boolean compareAndSet(
            IndexSnapshot expected, IndexSnapshot update) {
        return current.compareAndSet(expected, update);
    }
}
~~~

Reader gọi snapshot một lần cho mỗi thao tác logic rồi dùng cùng reference xuyên suốt truy vấn:

~~~java
IndexSnapshot snapshot = registry.snapshot();
IndexEntry entry = snapshot.byId().get(requestedId);
~~~

Không gọi registry.snapshot() nhiều lần giữa một truy vấn cần nhất quán, vì một rebuild có thể công bố snapshot mới ở giữa. Giữ reference cũ cho tới khi thao tác hoàn tất giúp toàn bộ truy vấn dùng cùng generation.

AtomicReference.set công bố reference mới với các bảo đảm visibility của Java Memory Model. Reader thấy toàn bộ snapshot đã được xây xong trước khi set, không thấy map đang được thêm dở.

Có thể dùng volatile IndexSnapshot thay AtomicReference nếu chỉ cần thay reference và không cần compare-and-set. Không dùng HashMap mutable chia sẻ giữa các thread rồi hy vọng volatile trên một field khác sẽ bảo vệ mọi thao tác cập nhật.

## 11. Trình tự startup có kiểm soát

Một trình tự khởi động có thể chia thành các giai đoạn:

~~~text
Process starts
     |
     v
Load configuration and storage root
     |
     v
Run storage recovery / validate manifest
     |
     v
Select a consistent data generation
     |
     v
Scan and parse source records
     |
     v
Build primary and secondary indexes
     |
     v
Validate counts, uniqueness and references
     |
     v
Freeze immutable IndexSnapshot
     |
     v
Publish snapshot
     |
     v
Mark service READY
~~~

Không đánh dấu service READY trước khi index cần thiết đã được công bố. Nếu request tới quá sớm, trả trạng thái chưa sẵn sàng hoặc để readiness probe giữ service khỏi nhận traffic.

Recovery phải chạy trước index build. Nếu journal cho biết một replace đang ở trạng thái chưa xác định, ứng dụng cần hoàn tất reconciliation hoặc đánh dấu conflict trước khi index quét dữ liệu. Nếu không, index có thể đọc một tập tệp chưa được phục hồi đầy đủ.

## 12. Bảo đảm dữ liệu không thay đổi giữa lúc quét

Một lần walk thư mục không tự tạo snapshot giao dịch. Writer khác có thể tạo, xóa hoặc thay thế file trong khi startup đang duyệt. Khi đó index có thể chứa entry của nhiều thời điểm khác nhau.

Có ba chiến lược thường dùng:

### Chiến lược A: Khóa trong lúc build

Ứng dụng lấy shared lock trên một lock file ổn định trong toàn bộ quá trình quét. Mọi writer phải lấy exclusive lock trên cùng lock file. Điều này tạo ra một khoảng dữ liệu ổn định theo giao thức hợp tác.

Nhược điểm là startup có thể giữ khóa lâu, làm writer phải chờ. Với kho dữ liệu lớn, đây có thể là thời gian đáng kể.

### Chiến lược B: Dữ liệu theo generation bất biến

Writer ghi một generation mới vào thư mục riêng, xác minh hoàn tất rồi công bố manifest trỏ tới generation đó. Startup đọc manifest một lần và build index từ generation bất biến đã chọn.

Reader không bị trộn file giữa generation cũ và mới. Đây thường là lựa chọn tốt khi có thể tổ chức dữ liệu theo snapshot.

### Chiến lược C: Kiểm tra generation trước và sau khi quét

Startup đọc generation hiện hành trước khi quét, build index, rồi đọc lại generation. Nếu hai giá trị khác nhau, bỏ candidate và thử lại theo chính sách.

Chiến lược này chỉ có tác dụng nếu mọi writer cập nhật generation một cách đồng bộ với việc công bố dữ liệu. Nếu writer thay file mà không tăng generation, phép kiểm tra không phát hiện được thay đổi.

## 13. Build từ manifest hoặc generation bất biến

Một manifest có thể mô tả generation hiện hành:

~~~json
{
  "schemaVersion": 1,
  "activeGeneration": 42,
  "directory": "generations/g-000042",
  "recordCount": 125000
}
~~~

Khi startup:

1. Đọc và xác minh manifest.
2. Ghi nhớ generation 42.
3. Chỉ quét thư mục generations/g-000042.
4. Kiểm tra số bản ghi thực tế bằng recordCount.
5. Xác minh checksum hoặc manifest con nếu có.
6. Build và công bố snapshot trong heap với generation 42.

Writer có thể tạo generation 43 riêng biệt trong khi startup vẫn đọc generation 42. Khi generation 43 đã hoàn tất, writer công bố manifest mới. Index generation 42 vẫn nhất quán nhưng đã cũ; ứng dụng có thể rebuild hoặc áp dụng thay đổi tăng dần để bắt kịp.

Không xóa generation cũ khi startup hoặc reader còn có thể đang sử dụng nó. Cần retention hoặc cơ chế reference tracking để dọn các generation không còn được tham chiếu.

## 14. Kiểm tra generation sau khi build

Nếu dữ liệu nguồn có thể thay đổi trong lúc build, dùng vòng kiểm tra:

~~~java
static IndexSnapshot buildStableSnapshot(
        Path root, int maxAttempts) throws IOException {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        long before = readActiveGeneration(root);
        IndexSnapshot candidate = buildSnapshot(root, before);
        long after = readActiveGeneration(root);

        if (before == after
                && candidate.generation() == after) {
            return candidate;
        }
    }
    throw new IOException(
            "Dữ liệu thay đổi liên tục trong lúc xây index");
}
~~~

readActiveGeneration và buildSnapshot là hàm của ứng dụng. Nếu mỗi lần thử đều phát hiện generation thay đổi, không nên lặp vô hạn và làm startup treo. Hãy giới hạn số lần, ghi metric và chuyển sang trạng thái not-ready hoặc retry nền theo chính sách.

Nếu manifest có thể thay đổi trong lúc đọc, phải đọc manifest theo giao thức an toàn, chẳng hạn immutable manifest versioned hoặc atomic replace. Không đọc từng field bằng nhiều lần mở có thể lấy các giá trị từ hai manifest khác nhau.

## 15. Xử lý bản ghi không hợp lệ

Một tệp sai định dạng có thể làm toàn bộ index không build được. Chính sách phụ thuộc mức quan trọng của dữ liệu:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Strict startup | Dừng startup nếu có bất kỳ bản ghi lỗi | Dữ liệu cần đầy đủ và nhất quán |
| Degraded read-only | Bỏ qua hoặc cô lập entry lỗi, service không cho ghi | Có thể phục vụ một phần dữ liệu trong khi chờ sửa |
| Quarantine | Di chuyển/cách ly file lỗi theo quy trình riêng rồi rebuild | Có cơ chế audit và phục hồi rõ ràng |
| Repair from backup | Khôi phục bản ghi hoặc generation hợp lệ | Có backup đã xác minh |

Không tự động xóa file lỗi trong lúc build index. Quarantine hoặc repair là thao tác thay đổi dữ liệu, cần lock, journal, audit và chính sách backup.

Nếu chọn degraded mode, index phải ghi nhận số lượng entry lỗi, đường dẫn hoặc ID bị ảnh hưởng và giới hạn truy vấn. Không báo READY như thể index đầy đủ.

## 16. Index duy nhất và index nhiều giá trị

Secondary index cần quy định cardinality:

~~~java
Map<String, String> idByEmail;
Map<String, List<String>> idsByType;
~~~

idByEmail giả định email chuẩn hóa là duy nhất. Khi build, nếu phát hiện hai ID cùng email, phải báo conflict thay vì chọn một bản ghi. idsByType cho phép nhiều bản ghi thuộc cùng type.

Nếu thứ tự kết quả quan trọng, lưu List đã sắp xếp hoặc dùng cấu trúc có thứ tự. Nếu thứ tự không quan trọng và cần thao tác membership nhanh, Set có thể phù hợp hơn. Khi freeze, sao chép cả collection lồng bên trong để reader không thể thay đổi snapshot.

Đối với index theo thời gian, có thể dùng NavigableMap<Instant, Set<String>>. Cần xác định cách xử lý hai bản ghi cùng timestamp và độ phân giải thời gian của nguồn dữ liệu.

## 17. Tính bộ nhớ cần thiết

Index làm tăng heap sử dụng. Chi phí không chỉ là số byte của ID và value; HashMap, node, object header, reference, String và collection lồng nhau cũng tiêu tốn bộ nhớ.

Ước lượng ban đầu:

1. Đo heap delta khi build một tập dữ liệu có kích thước đã biết.
2. Tính mức trung bình trên mỗi entry.
3. Nhân với số entry dự kiến ở production.
4. Cộng chi phí secondary indexes và snapshot cũ còn được reader giữ.
5. Dự phòng cho GC, request đang chạy và quá trình rebuild song song.

Không nên build snapshot mới trong khi snapshot cũ vẫn được nhiều request giữ nếu heap không đủ cho hai bản. Có thể giới hạn thời gian truy vấn, tránh giữ reference lâu và đo peak heap khi rebuild.

Nếu index quá lớn:

- Chỉ lưu trường cần truy vấn.
- Dùng primitive collections hoặc cấu trúc compact nếu thư viện và chính sách dự án cho phép.
- Chia partition và nạp theo nhu cầu.
- Giữ index phụ ở dạng persistent hoặc truy vấn theo trang.
- Cân nhắc database hoặc search engine thay vì buộc toàn bộ dữ liệu vào heap.

## 18. Giảm thời gian startup

Với kho dữ liệu lớn, build index có thể làm thời gian readiness tăng. Các biện pháp:

- Dùng manifest để tránh quét các thư mục không thuộc generation hiện hành.
- Đọc metadata trước và chỉ parse payload cần cho index.
- Ghi catalog compact chứa các trường index cần thiết.
- Parse theo batch để giới hạn bộ nhớ tạm.
- Giới hạn số luồng I/O và CPU theo đặc tính filesystem.
- Dùng index cache có version và checksum như một điểm tăng tốc có thể rebuild.
- Đo thời gian từng giai đoạn: scan, parse, validate, secondary index và publish.

Không tăng số thread vô hạn. Nhiều tác vụ metadata đồng thời có thể làm filesystem hoặc network storage quá tải, khiến startup chậm hơn. Đo trên cùng loại volume và kích thước dữ liệu dự kiến.

## 19. Dùng persisted index cache một cách an toàn

Nếu startup rebuild quá lâu, có thể lưu một snapshot index xuống đĩa. Cache cần chứa:

- Index schema version.
- Normalization version.
- Data generation mà cache được xây từ đó.
- Số entry và checksum.
- Thông tin về kiểu index hoặc partition.

Khi khởi động:

1. Đọc manifest cache.
2. Kiểm tra schema và normalization version.
3. So sánh data generation với generation hiện hành.
4. Xác minh checksum và kích thước.
5. Chỉ nạp cache nếu mọi điều kiện phù hợp.
6. Nếu cache thiếu hoặc sai, rebuild từ dữ liệu gốc.

Cache không được phép ghi đè dữ liệu gốc hoặc trở thành nguồn duy nhất. Khi không thể xác minh cache, coi nó là không hợp lệ.

## 20. Cập nhật index sau khi startup

Sau khi snapshot được công bố, mọi thay đổi dữ liệu phải cập nhật index theo cùng một giao thức. Một cách là xây một snapshot mới từ snapshot hiện tại:

~~~java
IndexSnapshot old = registry.snapshot();
Map<String, IndexEntry> nextById =
        new HashMap<>(old.byId());

nextById.put(updated.id(), updated);
IndexSnapshot next = rebuildSecondaryIndexes(
        old.generation() + 1, nextById);

registry.publish(next);
~~~

Ví dụ minh họa copy-on-write. Với index lớn, sao chép toàn bộ map cho mỗi update có thể tốn bộ nhớ và CPU. Có thể dùng partition, persistent data structure hoặc một writer thread duy nhất để gom nhiều thay đổi thành batch.

Điều quan trọng là thứ tự commit dữ liệu và publish index. Nếu dữ liệu đã được ghi bền vững nhưng index chưa được cập nhật, request có thể không tìm thấy bản ghi mới. Nếu index được publish trước khi data commit, reader có thể tìm thấy entry chưa tồn tại trên đĩa.

Một trình tự an toàn thường là:

1. Lấy khóa tài nguyên.
2. Ghi và commit data file theo giao thức.
3. Xác minh commit.
4. Tạo snapshot index mới có generation tương ứng.
5. Publish snapshot mới.
6. Nhả khóa.

Nếu process crash sau bước 3 nhưng trước bước 5, startup tiếp theo rebuild index từ dữ liệu đã commit. Đây là lý do index phải có thể tái tạo.

## 21. Tránh publish index một phần

Không cập nhật nhiều map đang được reader dùng trực tiếp:

~~~java
byId.put(id, entry);
idsByType.computeIfAbsent(type, key -> new ArrayList<>()).add(id);
idByEmail.put(email, id);
~~~

Nếu reader chạy giữa ba thao tác, nó có thể thấy primary index đã có entry nhưng secondary index chưa có, hoặc ngược lại. Dùng candidate snapshot riêng, cập nhật đầy đủ mọi cấu trúc rồi publish một reference duy nhất.

Với hệ thống có nhiều writer, cần tuần tự hóa việc tạo snapshot hoặc dùng compareAndSet để không một writer ghi đè snapshot mới hơn bằng candidate xây từ snapshot cũ. Ví dụ:

~~~java
IndexSnapshot base = registry.snapshot();
IndexSnapshot candidate = applyChange(base, change);
if (!registry.compareAndSet(base, candidate)) {
    // Đọc snapshot mới và tính lại thay đổi.
}
~~~

compareAndSet chỉ giải quyết cạnh tranh trên reference trong JVM. Việc persist dữ liệu và phối hợp giữa nhiều process vẫn cần lock file hoặc giao thức liên tiến trình.

## 22. Readiness, liveness và phục hồi khi index build thất bại

Không nên dùng một trạng thái READY duy nhất cho mọi ý nghĩa:

- **Liveness:** process còn hoạt động và có thể tiếp tục.
- **Readiness:** index cần thiết đã build và có thể nhận request.
- **Degraded readiness:** service chỉ phục vụ một tập truy vấn hạn chế hoặc dữ liệu đã biết.

Nếu index build thất bại vì filesystem tạm thời không truy cập được, process có thể còn sống nhưng chưa sẵn sàng. Readiness probe nên phản ánh điều đó để load balancer không gửi request vào service chưa có index.

Nếu có thể giữ snapshot cũ trong một lần rebuild nền, service tiếp tục phục vụ snapshot cũ và ghi rõ generation. Chỉ publish snapshot mới khi build hoàn tất và validate đạt. Nếu dữ liệu cũ không còn đáng tin, chuyển service về not-ready thay vì giữ một index đã biết là sai.

## 23. Cập nhật tăng dần và đối soát

Sau startup, ứng dụng có thể nhận sự kiện từ WatchService hoặc từ chính writer trong process để cập nhật index. Sự kiện chỉ là tín hiệu cần kiểm tra; nó không thay thế nguồn dữ liệu bền vững.

Một luồng cập nhật:

1. Nhận resource ID hoặc relative path thay đổi.
2. Đưa sự kiện vào queue có giới hạn.
3. Gộp nhiều sự kiện cùng resource.
4. Đọc lại entry từ nguồn đã commit.
5. Xác minh generation/checksum.
6. Tạo snapshot index mới.
7. Publish snapshot.

Nếu queue tràn hoặc nhận OVERFLOW, đánh dấu index cần reconciliation. Quét lại generation hoặc root theo chính sách để sửa sự kiện bị bỏ lỡ.

Định kỳ so sánh số entry, generation và checksum giữa catalog với index. Không cần đọc lại toàn bộ payload mỗi request; reconciliation có thể chạy nền theo batch.

## 24. Kiểm tra tính nhất quán của index

Trước khi publish, xác minh các invariant:

- Mỗi ID trong primary index là duy nhất.
- Mỗi relative path thuộc root hợp lệ.
- Mọi secondary index chỉ tham chiếu ID tồn tại trong primary map.
- Index duy nhất không chứa hai ID cho cùng một key.
- Generation của tất cả entry phù hợp với generation snapshot.
- Số entry khớp manifest hoặc catalog nếu có.
- Không có file lỗi chưa được xử lý theo chính sách.
- Các giá trị dùng làm key đã được chuẩn hóa theo cùng version.

Ví dụ kiểm tra tham chiếu:

~~~java
static void validateTypeIndex(
        Map<String, IndexEntry> byId,
        Map<String, List<String>> idsByType) throws IOException {
    for (Map.Entry<String, List<String>> group
            : idsByType.entrySet()) {
        for (String id : group.getValue()) {
            IndexEntry entry = byId.get(id);
            if (entry == null) {
                throw new IOException(
                        "Secondary index tham chiếu ID thiếu: " + id);
            }
            if (!entry.type().equals(group.getKey())) {
                throw new IOException(
                        "Type index không khớp cho ID: " + id);
            }
        }
    }
}
~~~

Chạy validation trước publish để lỗi cấu trúc không lọt tới request path. Với kho rất lớn, có thể validate theo batch hoặc kết hợp invariant đã kiểm tra trong lúc build để tránh quét lặp không cần thiết.

## 25. Kiểm thử startup index

Một bộ test nên bao phủ:

- Root rỗng và root có một bản ghi.
- Nhiều thư mục con và số lượng tệp lớn.
- Tệp 0 byte, tệp hỏng, thiếu field hoặc sai schema.
- Hai file có cùng ID.
- Hai file có cùng email ở index duy nhất.
- Tên file Unicode và relative path sâu.
- Symbolic link và đường dẫn trỏ ra ngoài root.
- Generation thay đổi trong lúc scan.
- Manifest trỏ tới generation thiếu hoặc chưa hoàn tất.
- Process crash trước khi publish snapshot.
- Reader gọi index trong lúc rebuild snapshot mới.
- Cache index có schema cũ hoặc checksum sai.
- Một update commit xuống đĩa nhưng process dừng trước khi publish index.
- Queue sự kiện tràn và reconciliation khôi phục index.

Test cạnh tranh cần xác nhận reader chỉ thấy snapshot cũ hoàn chỉnh hoặc snapshot mới hoàn chỉnh, không thấy map đang build. Sau restart, index phải khớp với dữ liệu đã commit.

## 26. Đo và quan sát quá trình build

Ghi các metric:

| Metric | Mục đích |
|---|---|
| index_build_duration | Tổng thời gian build |
| files_scanned | Số tệp đã duyệt |
| records_indexed | Số bản ghi hợp lệ |
| records_rejected | Số bản ghi bị từ chối |
| duplicate_keys | Số xung đột khóa |
| bytes_read | Lượng dữ liệu đã đọc |
| index_heap_estimate | Ước lượng bộ nhớ index |
| active_generation | Generation đang được publish |
| rebuild_attempts | Số lần retry do dữ liệu thay đổi |
| readiness_state | Trạng thái phục vụ request |

Không ghi toàn bộ nội dung bản ghi vào log. Dùng ID đã che hoặc correlation ID nếu dữ liệu có thông tin cá nhân.

Metric giúp phát hiện startup chậm dần khi số tệp tăng, memory pressure, lỗi dữ liệu hoặc generation thay đổi liên tục. Có thể đặt ngưỡng cảnh báo dựa trên baseline của môi trường triển khai.

## 27. Những sai lầm thường gặp

- **Quét thư mục ở mỗi request:** chi phí tăng theo số tệp và gây I/O lặp lại. Build index khi startup và cập nhật theo giao thức.
- **Coi index là nguồn dữ liệu gốc:** heap mất khi restart. Rebuild từ dữ liệu bền vững hoặc cache có thể xác minh.
- **Publish map ngay khi đang build:** reader có thể thấy cấu trúc một phần. Dùng candidate snapshot và publish một reference.
- **Bỏ qua file lỗi:** index trông hợp lệ nhưng thiếu bản ghi. Dùng strict hoặc degraded policy có báo cáo.
- **Để HashMap ghi đè ID trùng:** kết quả phụ thuộc thứ tự duyệt. Kiểm tra uniqueness rõ ràng.
- **Chuẩn hóa key không nhất quán:** build và lookup có thể tạo hai khóa khác nhau. Version hóa quy tắc chuẩn hóa.
- **Quét dữ liệu mutable mà không có snapshot/lock/generation:** index trộn nhiều thời điểm. Chọn một consistency strategy.
- **Tạo secondary index không cần thiết:** tăng heap và chi phí update. Bắt đầu từ truy vấn thực tế.
- **Build lại vô hạn khi generation thay đổi:** startup có thể không bao giờ READY. Giới hạn retry và quan sát trạng thái.
- **Publish index trước khi data commit:** reader có thể tìm thấy bản ghi chưa bền vững. Commit data trước rồi publish.
- **Xóa generation cũ quá sớm:** reader hoặc startup đang dùng generation đó có thể thất bại. Dùng retention an toàn.

## 28. Quy trình vận hành đề xuất

Một quy trình khởi động có thể thực hiện theo thứ tự:

1. Nạp cấu hình root, schema và chính sách index.
2. Chạy recovery cho journal và các lần replace chưa rõ kết quả.
3. Đọc manifest và chọn generation nguồn nhất quán.
4. Kiểm tra index cache nếu có; chỉ dùng khi schema, generation và checksum hợp lệ.
5. Nếu cache không hợp lệ, duyệt source generation và phân tích từng bản ghi.
6. Xây primary index và secondary indexes trong bộ nhớ riêng.
7. Kiểm tra uniqueness, tham chiếu, path containment, số entry và generation.
8. Freeze snapshot thành các collection bất biến.
9. Publish snapshot bằng AtomicReference hoặc cơ chế tương đương.
10. Đánh dấu readiness READY và bắt đầu nhận request.
11. Áp dụng update đã commit vào snapshot mới theo copy-on-write hoặc batch.
12. Chạy reconciliation định kỳ và rebuild nếu phát hiện sai lệch.

Nếu build thất bại, giữ snapshot cũ nếu nó còn được xác nhận hợp lệ; nếu không, service phải ở trạng thái not-ready hoặc degraded có giới hạn rõ ràng. Không công bố một candidate chưa validate chỉ để startup hoàn tất nhanh hơn.

## Kết luận

Chỉ mục trong bộ nhớ giúp tra cứu dữ liệu lưu bằng tệp nhanh hơn bằng cách xây primary và secondary indexes một lần khi khởi động. Hãy build candidate từ dữ liệu đã phục hồi và thuộc một generation nhất quán, kiểm tra khóa trùng và tham chiếu, đóng gói thành snapshot bất biến rồi publish một reference duy nhất cho reader. Dữ liệu gốc vẫn là nguồn có thể phục hồi; index cache chỉ là tối ưu có thể xác minh và rebuild. Kết hợp readiness, generation check, cập nhật copy-on-write, reconciliation và test cạnh tranh giúp ứng dụng không phục vụ một chỉ mục thiếu, trộn phiên bản hoặc bị cập nhật một phần.
