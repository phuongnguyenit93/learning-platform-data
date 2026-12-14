# Phân loại cảnh báo, sửa nguyên nhân và thêm kiểm thử hồi quy

Analyzer cung cấp bằng chứng về những đường đi hoặc trạng thái đáng ngờ trong chương trình. Finding chưa tự động là bug đã được xác minh. Để biến cảnh báo thành cải thiện chất lượng code, reviewer cần hiểu rule đang khẳng định điều gì, lần theo luồng dữ liệu hoặc luồng điều khiển, kiểm tra hợp đồng API và caller, quyết định trạng thái có căn cứ, rồi sửa nguyên nhân gốc và bổ sung kiểm thử hồi quy.

Bài học **“Phân loại cảnh báo, sửa nguyên nhân và thêm kiểm thử hồi quy”** thuộc chương **Thực hành tổng hợp** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Module giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, control-flow, data-flow, abstract interpretation, quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào IDE, build, CI.

Trong bài thực hành này, ta xử lý một service Java có repository truy vấn cơ sở dữ liệu, thành phần đọc thư mục và adapter gọi API nội bộ. Báo cáo giả lập có lỗi thật, finding cần xác minh và cảnh báo có thể là false positive do hợp đồng chuyển giao quyền sở hữu resource. Rule ID và report chỉ là dữ liệu huấn luyện, không đại diện cho một sản phẩm analyzer cụ thể.

Quy trình xuyên suốt:

1. Đọc claim của rule và xác định đúng vị trí/symbol.
2. Lần theo source, propagation, sink hoặc lifecycle liên quan.
3. Kiểm tra caller, contract, exception path và cấu hình thực tế.
4. Gán disposition có bằng chứng: confirmed issue, false positive, unknown, duplicate hoặc out of scope.
5. Sửa nguyên nhân gốc, giữ nguyên hành vi nghiệp vụ hợp lệ.
6. Viết regression test tái hiện lỗi và xác nhận hành vi mong muốn.
7. Chạy test và analyzer lại trên cùng scope, kiểm tra report và CI.

## 1. Phân biệt cảnh báo, finding và bug đã xác minh

Các khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Alert / diagnostic | Thông báo do công cụ phát ra | Dòng 42 có cảnh báo SQL injection |
| Finding | Kết quả cụ thể của rule trên code và cấu hình xác định | Input từ HTTP đi tới câu SQL qua hai method |
| Defect / bug | Hành vi thực tế vi phạm yêu cầu hoặc thuộc tính đã xác định | Người dùng có thể làm thay đổi cú pháp truy vấn |
| False positive (FP) | Claim của finding không đúng trong phạm vi và điều kiện đã xác minh | Analyzer không hiểu API chuyển ownership resource cho caller |
| False negative (FN) | Có lỗi thực tế nhưng analyzer không báo | Input đi qua wrapper nội bộ tới SQL sink chưa được model |
| Unknown / needs review | Chưa đủ bằng chứng để kết luận | Chưa biết validator nội bộ có thể trả null không |

Một finding có thể đúng theo rule nhưng không phải lỗi nghiệp vụ nghiêm trọng. Ví dụ, rule complexity báo method quá phức tạp là vi phạm maintainability theo ngưỡng đã chọn; nhóm vẫn cần quyết định mức ưu tiên. Ngược lại, finding bảo mật có thể nghiêm trọng dù chỉ xuất hiện ở một nhánh ít được gọi.

**Không gán FP chỉ vì chưa tái hiện được bằng test.** Lỗi concurrency, path traversal hoặc injection có thể cần điều kiện hiếm mới xảy ra. Khi thiếu bằng chứng, giữ trạng thái UNKNOWN hoặc NEEDS_REVIEW và ghi rõ điều cần xác minh.

## 2. Đọc report và lập hồ sơ finding

Một report hữu ích thường có các trường sau:

| Trường | Câu hỏi khi review |
| --- | --- |
| Rule ID / rule name | Rule đang kiểm tra thuộc tính nào? |
| Severity | Hậu quả tiềm tàng theo policy là gì? |
| Confidence | Engine tự tin đến mức nào về đường phân tích? |
| File, line, symbol | Vị trí và method nào bị ảnh hưởng? |
| Primary location | Đây là source, sink, dereference hay điểm vi phạm? |
| Code flow / trace | Dữ liệu hoặc điều khiển đi tới đây bằng đường nào? |
| Source / sink / sanitizer | Điểm vào, điểm sử dụng và thao tác làm sạch nào được nhận diện? |
| Message / rationale | Vì sao rule cho rằng đây là vấn đề? |
| Analyzer version / ruleset | Kết quả được tạo bởi cấu hình nào? |
| Baseline / fingerprint | Finding mới, cũ hay đã được ghép với kết quả trước? |

Severity và confidence là hai trục khác nhau. Severity mô tả tác động nếu claim đúng; confidence mô tả độ chắc chắn của phân tích. Finding High severity nhưng Medium confidence vẫn cần triage sớm, nhưng không nên trình bày như bug đã xác nhận.

### Mẫu ghi nhận khi triage

```text
Finding ID:
Rule:
Commit / analyzer version:
Module / symbol:
Claim:
Evidence inspected:
Caller / contract / environment:
Disposition:
Root cause:
Fix:
Regression test:
Reviewer / review date:
```

Mẫu này giúp người khác hiểu quyết định sau vài tuần hoặc khi nâng phiên bản analyzer. Tránh ghi disposition một từ như ignore mà không có lý do.

## 3. Bối cảnh thực hành và report giả lập

Giả sử ứng dụng có ba thành phần:

- `CustomerRepository`: tìm khách hàng theo email trong database.
- `DirectoryCounter`: đếm entry trong một thư mục.
- `ProfileAdapter`: chuẩn hóa tên thông qua API nội bộ.

Báo cáo analyzer minh họa:

| ID | Rule | Severity | Vị trí | Trạng thái ban đầu |
| --- | --- | --- | --- | --- |
| F-01 | SQL injection | High | `CustomerRepository.findByEmail` | Cần triage |
| F-02 | Resource leak | Medium | `DirectoryCounter.count` | Cần triage |
| F-03 | Possible null dereference | Medium | `ProfileAdapter.displayName` | Chưa rõ contract |
| F-04 | Resource not closed in callee | Medium | `StreamProvider.open` | Có thể là ownership transfer |

Mục tiêu không phải đóng tất cả finding bằng mọi giá. Ta xác minh từng claim và chỉ sửa khi có bằng chứng. F-01/F-02 sẽ là lỗi thật; F-03 giữ unknown cho đến khi xác minh contract; F-04 có thể là false positive ở callee nếu ownership được chuyển hợp lệ và caller đóng resource.

## 4. F-01 — Xác minh SQL injection bằng source-to-sink trace

Code ban đầu:

```java
final class CustomerRepository {
    private final DataSource dataSource;

    CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<String> findByEmail(String email) throws SQLException {
        String sql =
            "SELECT email FROM customers WHERE email = '" + email + "'";

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            List<String> result = new ArrayList<>();
            while (rows.next()) {
                result.add(rows.getString("email"));
            }
            return result;
        }
    }
}
```

Analyzer báo dữ liệu email không tin cậy được nối trực tiếp vào câu SQL rồi truyền tới executeQuery.

### Đọc đường dữ liệu

| Thành phần | Trong ví dụ | Câu hỏi |
| --- | --- | --- |
| Source | Tham số email nhận từ request/caller | Caller có thể kiểm soát giá trị không? |
| Propagation | Nối chuỗi vào biến sql | Dữ liệu có ảnh hưởng tới cú pháp query không? |
| Sink | Statement.executeQuery(sql) | API này thực thi SQL đã ghép như thế nào? |
| Sanitizer/parameterization | Không có | Có thao tác nào tách dữ liệu khỏi cú pháp không? |

Đừng chỉ nhìn dòng executeQuery. Cần lần ngược tới source và xem input có thể thay đổi cấu trúc câu lệnh hay chỉ là giá trị được bind an toàn.

### Xác minh điều kiện khai thác

- Email có đến từ HTTP, message, file hoặc API caller không đáng tin không?
- Query có nối giá trị trực tiếp vào chuỗi SQL không?
- Có placeholder và PreparedStatement hay không?
- Có helper hoặc sanitizer nào thực sự thay đổi semantics không?
- Database driver có thực thi câu lệnh này theo cách thông thường không?
- Có giới hạn đầu vào ở controller không, và giới hạn đó có ngăn thay đổi cú pháp SQL không?

Regex kiểm tra email không thay thế parameterized query. Dữ liệu hợp lệ theo cú pháp email vẫn phải được truyền như dữ liệu, không được ghép vào cú pháp SQL.

Disposition: CONFIRMED_ISSUE. Claim có bằng chứng: dữ liệu caller điều khiển được nối vào SQL sink. Đây là lỗi cần sửa ở tầng tạo query.

## 5. Sửa nguyên nhân gốc: parameterized query và quản lý resource

Bản sửa:

```java
final class CustomerRepository {
    private final DataSource dataSource;

    CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<String> findByEmail(String email) throws SQLException {
        String sql = "SELECT email FROM customers WHERE email = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, email);

            try (ResultSet rows = statement.executeQuery()) {
                List<String> result = new ArrayList<>();
                while (rows.next()) {
                    result.add(rows.getString("email"));
                }
                return result;
            }
        }
    }
}
```

Hai thay đổi có ý nghĩa:

1. Placeholder ? giữ giá trị email tách khỏi cú pháp SQL; setString bind dữ liệu theo JDBC.
2. Connection, PreparedStatement và ResultSet đều được quản lý bằng try-with-resources, nên được đóng khi thoát bình thường hoặc khi có exception.

Không nên chỉ thay Statement bằng PreparedStatement nhưng vẫn nối input vào một phần query động. Placeholder dùng cho **giá trị**; tên bảng, tên cột, keyword hoặc đoạn SQL động thường không thể bind như giá trị. Nếu cần chọn identifier, dùng allowlist cố định hoặc mapping từ enum nội bộ, không nối trực tiếp chuỗi tùy ý từ caller.

### Kiểm tra hành vi không bị thay đổi ngoài ý muốn

- Email thường vẫn trả về đúng khách hàng.
- Email không tồn tại trả về danh sách rỗng.
- Chuỗi có dấu nháy hoặc ký tự SQL được coi là dữ liệu bình thường.
- Exception từ JDBC vẫn được truyền/xử lý theo contract hiện tại.
- Resource được đóng ở mọi exit path.

## 6. Thêm regression test cho SQL injection

Một regression test phải thất bại với code cũ và pass với code mới. Giả sử test fixture tạo database có một khách hàng alice@example.test.

```java
@Test
void treatsSqlMetacharactersAsLiteralEmailData() throws Exception {
    assertEquals(
        List.of("alice@example.test"),
        repository.findByEmail("alice@example.test")
    );

    assertTrue(
        repository.findByEmail("' OR '1'='1").isEmpty()
    );
}
```

Test cần chạy với database test thực tế hoặc test database tương thích JDBC mà dự án đã cấu hình. Fixture phải bảo đảm chỉ có bản ghi Alice và dữ liệu được reset giữa các test. Với code nối chuỗi ban đầu, payload có thể làm điều kiện WHERE đúng ngoài ý muốn; với placeholder, payload chỉ là một giá trị cần so khớp.

### Bổ sung các ca biên

- Email rỗng hoặc null theo contract của repository.
- Chuỗi dài hơn giới hạn nghiệp vụ.
- Ký tự Unicode.
- Dấu nháy đơn và ký tự wildcard.
- Database trả về nhiều hàng.
- Exception khi execute query.

Không nhất thiết tạo hàng chục test trùng nhau. Chọn ca đại diện cho contract và đường lỗi đã xác minh.

## 7. F-02 — Phân tích resource leak theo mọi đường thoát

Code ban đầu:

```java
final class DirectoryCounter {
    long count(Path directory) throws IOException {
        Stream<Path> entries = Files.list(directory);
        return entries.count();
    }
}
```

Files.list trả về một Stream giữ resource hệ thống và phải được đóng. Gọi count là terminal operation, nhưng **terminal operation không tự đóng stream**. Nếu method được gọi nhiều lần, resource có thể bị giữ lại.

### Lần theo lifecycle

| Giai đoạn | Câu hỏi |
| --- | --- |
| Acquire | API nào tạo resource? |
| Use | Có thao tác nào tiêu thụ stream? |
| Close | Có try-with-resources hoặc close trong finally không? |
| Exceptional path | Nếu count ném exception, resource có được đóng không? |
| Ownership | Method này giữ resource hay chuyển cho caller? |

Ở đây method tạo stream và dùng nó nội bộ; không trả stream cho caller. Vì vậy method sở hữu resource và phải đóng tại chỗ.

### Bản sửa

```java
final class DirectoryCounter {
    long count(Path directory) throws IOException {
        try (Stream<Path> entries = Files.list(directory)) {
            return entries.count();
        }
    }
}
```

Try-with-resources đóng stream ngay cả khi terminal operation ném exception. Nếu cần xử lý nhiều resource, có thể khai báo nhiều resource trong cùng header; chúng được đóng theo thứ tự ngược lại.

## 8. Kiểm thử hồi quy cho resource closure

Một test chỉ kiểm tra số lượng file có thể xác nhận kết quả nghiệp vụ nhưng chưa trực tiếp chứng minh stream đã được đóng. Có thể tách thao tác liệt kê thành dependency nhỏ để kiểm tra lifecycle.

```java
@FunctionalInterface
interface DirectoryLister {
    Stream<Path> list(Path directory) throws IOException;
}

final class DirectoryCounter {
    private final DirectoryLister lister;

    DirectoryCounter(DirectoryLister lister) {
        this.lister = lister;
    }

    long count(Path directory) throws IOException {
        try (Stream<Path> entries = lister.list(directory)) {
            return entries.count();
        }
    }
}
```

Test dùng callback onClose:

```java
@Test
void closesDirectoryStreamAfterCounting() throws Exception {
    AtomicBoolean closed = new AtomicBoolean(false);
    DirectoryLister lister = ignored ->
        Stream.of(Path.of("a"), Path.of("b"))
            .onClose(() -> closed.set(true));

    DirectoryCounter counter = new DirectoryCounter(lister);

    assertEquals(2L, counter.count(Path.of(".")));
    assertTrue(closed.get());
}
```

Ví dụ dùng JUnit Jupiter và Java có Path.of. Nếu dự án dùng Java cũ hơn, thay bằng API tương thích. Test kiểm tra trực tiếp callback đóng stream; một integration test với filesystem thật vẫn hữu ích để xác minh wiring của adapter Files.list.

### Kiểm tra exception path

Có thể thêm test mà stream ném lỗi khi terminal operation chạy hoặc dùng resource wrapper có callback close. Mục tiêu là bảo đảm close vẫn được gọi khi xử lý thất bại. Tránh viết test chỉ xác nhận method trả về số đúng mà bỏ qua thuộc tính lifecycle đang sửa.

## 9. F-03 — Không kết luận nullness khi chưa biết contract

Code:

```java
final class ProfileAdapter {
    private final NameNormalizer normalizer;

    ProfileAdapter(NameNormalizer normalizer) {
        this.normalizer = normalizer;
    }

    String displayName(String rawName) {
        String normalized = normalizer.normalize(rawName);
        return normalized.trim();
    }
}
```

Analyzer báo normalized có thể null tại trim. Đây là finding cần điều tra. Cần đọc contract và implementation của NameNormalizer, xem tất cả implementation, caller và dữ liệu đầu vào.

Các câu hỏi:

- normalize có được phép trả null không?
- Có implementation khác nhau theo môi trường không?
- Annotation nullness hiện tại có được analyzer hiểu không?
- Có reflection, proxy hoặc dependency injection thay implementation không?
- Hợp đồng được kiểm tra bằng test nào?
- Method displayName nên trả null, chuỗi rỗng hay ném exception khi không có tên?

### Hai cách sửa tùy contract

**Trường hợp A — Contract cho phép null:** xử lý rõ ràng theo nghiệp vụ, ví dụ trả chuỗi rỗng hoặc báo lỗi validation. Không tự chọn fallback nếu yêu cầu sản phẩm chưa quy định.

```java
String displayName(String rawName) {
    String normalized = normalizer.normalize(rawName);
    if (normalized == null) {
        return "";
    }
    return normalized.trim();
}
```

Chỉ dùng fallback này nếu chuỗi rỗng đúng với contract. Nếu null là dữ liệu không hợp lệ, ném exception phù hợp hoặc trả kết quả lỗi theo thiết kế.

**Trường hợp B — Contract đảm bảo non-null:** thể hiện contract bằng annotation mà tool hỗ trợ, tài liệu API hoặc model của analyzer; kiểm tra implementation thực sự tuân thủ. Có thể thêm assertion/guard ở ranh giới nếu muốn fail fast. Không thêm suppression chỉ để che cảnh báo trong khi contract vẫn chưa được chứng minh.

### Test contract

Nếu normalize được phép trả null, test phải xác nhận cách displayName xử lý trường hợp đó. Nếu contract bắt buộc non-null, test implementation để bảo đảm không trả null với input hợp lệ và test vi phạm contract được xử lý rõ. Giữ trạng thái UNKNOWN cho đến khi contract và implementation được xác minh.

## 10. F-04 — Phân biệt resource leak với ownership transfer

Một API có thể mở resource rồi trả cho caller:

```java
final class StreamProvider {
    InputStream open(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
```

Analyzer có thể báo stream chưa được đóng trong method open. Tuy nhiên, method trả InputStream cho caller và có thể **chuyển quyền sở hữu**. Nếu contract nói caller phải đóng, việc không đóng trong callee là chủ ý.

Không được gán FP chỉ từ tên method hoặc việc nó return resource. Cần kiểm tra:

- Tài liệu API có nói ownership được chuyển không?
- Tất cả caller trong scope có đóng stream không?
- Có caller bỏ qua hoặc giữ stream vô thời hạn không?
- Exception sau khi nhận resource có được xử lý không?
- Analyzer có hiểu annotation/contract ownership của API không?

Nếu contract rõ ràng và callers tuân thủ, finding ở callee có thể là false positive do thiếu model ownership. Nếu một caller không đóng, lỗi thật nằm ở caller hoặc đường truyền ownership. Nếu không xem được mọi caller, giữ UNKNOWN.

### Caller đúng cách

```java
try (InputStream input = streamProvider.open(path)) {
    return input.readAllBytes();
}
```

Try-with-resources đặt trách nhiệm đóng ở caller. Với nhiều caller hoặc API công khai, cần tài liệu/annotation nhất quán và test lifecycle. Suppression nếu cần phải giới hạn đúng rule/method, kèm lý do về ownership contract và bằng chứng callers.

## 11. Bảng disposition sau khi điều tra

Sau khi xem xét bốn finding, một kết quả minh họa:

| Finding | Bằng chứng | Disposition | Hành động |
| --- | --- | --- | --- |
| F-01 SQL injection | Caller kiểm soát input; input nối vào SQL sink | CONFIRMED_ISSUE | Dùng PreparedStatement, test payload |
| F-02 Resource leak | Method tạo và giữ Stream, không đóng | CONFIRMED_ISSUE | Try-with-resources, test close |
| F-03 Possible null | Chưa xác minh contract của normalizer | UNKNOWN | Kiểm tra implementation, annotation và test |
| F-04 Resource ownership | API chuyển ownership; callers đã được review và đóng | FALSE_POSITIVE tại callee, nếu đủ bằng chứng | Thêm contract/model; suppression hẹp nếu cần |

Một finding false positive tại method này không có nghĩa toàn bộ API an toàn. Cần ghi rõ claim, phạm vi và bằng chứng. Nếu chưa review toàn bộ callers, không nâng nhãn lên false positive chắc chắn.

## 12. Severity, confidence và thứ tự ưu tiên

Có thể dùng ma trận ưu tiên:

| Severity | Confidence | Cách xử lý |
| --- | --- | --- |
| Critical/High | High | Điều tra ngay, sửa hoặc kích hoạt quy trình bảo mật |
| Critical/High | Medium/Low | Triage khẩn, xác minh đường dữ liệu và điều kiện khai thác |
| Medium | High | Đưa vào sprint hoặc gate theo policy |
| Medium | Low | Thu thập thêm bằng chứng, kiểm tra model/contract |
| Low | High | Xử lý theo thay đổi liên quan hoặc backlog |
| Bất kỳ | Unknown | Gán owner và hạn review; không tự động suppress |

Không nên chỉ sort theo severity. Một finding Medium có thể chạm code xử lý mọi request; một finding High có thể nằm trong code không được triển khai. Exposure, reachability, data sensitivity, caller, exploitability và chi phí sửa đều ảnh hưởng quyết định.

## 13. Sửa nguyên nhân gốc, không chỉ làm analyzer im lặng

Một bản sửa tốt xử lý cơ chế tạo ra lỗi:

| Finding | Sửa bề mặt | Sửa nguyên nhân gốc |
| --- | --- | --- |
| SQL injection | Escape một số ký tự | Parameterized query; allowlist cho identifier động |
| Resource leak | Gọi close ở cuối method | Try-with-resources để bảo đảm mọi exit path |
| Null dereference | Bọc try/catch NullPointerException | Xác định contract nullness và xử lý tại boundary |
| Path traversal | Xóa chuỗi ../ bằng replace | Chuẩn hóa path, kiểm tra containment và policy |
| Weak authorization | Ẩn nút UI | Kiểm tra quyền ở server-side entrypoint |
| Concurrency defect | Thêm sleep để test pass | Sửa synchronization, ownership hoặc state model |

Một bản sửa có thể làm finding biến mất nhưng vẫn giữ bug. Escape SQL bằng replace thủ công có thể bỏ sót encoding/database semantics. Bắt NullPointerException có thể che lỗi khác trong method. Gọi close chỉ ở đường return bình thường vẫn rò resource khi exception xảy ra.

### Xem xét tác động phụ

Sau mỗi sửa đổi, kiểm tra:
- Contract public có đổi không?
- Caller có phụ thuộc hành vi cũ không?
- Exception type/message có đổi không?
- Transaction hoặc resource lifecycle có thay đổi không?
- Performance có giảm đáng kể không?
- Có tạo false positive mới hoặc làm analyzer mất trace không?
- Có cần migration dữ liệu/configuration không?

## 14. Thiết kế regression test có giá trị

Regression test tốt cần mô tả **hành vi từng bị lỗi và điều kiện khiến lỗi xuất hiện**.

| Loại test | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test | Kiểm tra logic và contract của method | Null input, empty input, boundary value |
| Integration test | Kiểm tra API/framework/database thực tế | PreparedStatement với test database |
| Resource lifecycle test | Kiểm tra acquire/use/close | onClose callback hoặc tracking stream |
| Security regression test | Bảo đảm input không đổi cấu trúc query/path/command | Payload SQL injection không trả về mọi hàng |
| Contract test | Kiểm tra implementation tuân thủ API contract | Normalizer không trả null nếu đã cam kết non-null |
| Negative control | Bảo đảm ca an toàn không bị rule báo sai | PreparedStatement bind value, ownership transfer hợp lệ |

### Test phải thất bại với code lỗi

Một test chỉ pass sau khi sửa chưa chắc là regression test. Hãy tự hỏi:

- Nếu đưa code cũ trở lại, test có fail không?
- Assertion có kiểm tra đúng thuộc tính cần bảo vệ không?
- Test có phụ thuộc thứ tự hoặc trạng thái ngoài kiểm soát không?
- Fixture có phản ánh caller, contract và environment thực tế không?
- Test có phân biệt lỗi cần bắt với exception hợp lệ không?

Với lỗi bảo mật, test nên kiểm tra tác động quan sát được, không chỉ assert rằng method không ném exception.

## 15. Thêm test trước hay sửa code trước?

Cách làm thường hiệu quả:

1. Tạo test tối thiểu tái hiện lỗi trên code hiện tại.
2. Chạy test để xác nhận nó thất bại vì đúng nguyên nhân.
3. Sửa code.
4. Chạy lại test và các test liên quan.
5. Chạy analyzer để xác nhận finding được xử lý.
6. Review diff và kiểm tra hành vi lân cận.

Đối với lỗi khó tái hiện hoặc có nguy cơ làm test phá hoại môi trường, có thể tạo test trên fixture cô lập trước rồi mới sửa. Với race condition, không nên dựa vào một test timing mong manh; dùng concurrency primitive/test harness phù hợp và bổ sung lập luận về happens-before.

### Không viết test trùng với implementation

Nếu code sửa dùng PreparedStatement, một test chỉ kiểm tra source text chứa dấu hỏi là mong manh. Test integration xác nhận payload được coi như dữ liệu và không làm thay đổi tập kết quả sẽ có giá trị hơn. Với resource leak, kiểm tra close callback trực tiếp tốt hơn chỉ kiểm tra số phần tử trả về.

## 16. Chạy analyzer lại và xác minh đúng finding

Sau khi sửa, chạy lại cùng analyzer/ruleset trên commit mới. Kiểm tra:

- F-01 không còn đường dữ liệu từ source tới SQL sink không an toàn.
- F-02 không còn resource leak trên mọi exit path.
- F-03 đã được giải quyết bằng contract/guard có test, hoặc vẫn được giữ unknown.
- F-04 có contract ownership rõ và quyết định disposition được ghi nhận.
- Finding mới do refactor không bị bỏ qua.
- Module/source set/bytecode đã được phân tích đầy đủ.
- Report mới được tạo và parse thành công.

Đừng chỉ nhìn số warning giảm. Số lượng có thể giảm vì rule bị tắt, module bị skip hoặc source set bị exclude.

### So sánh report trước và sau

| Trạng thái | Diễn giải |
| --- | --- |
| RESOLVED | Finding cũ không còn sau scan đầy đủ và tương thích |
| UNCHANGED | Finding vẫn tồn tại |
| NEW | Finding mới xuất hiện |
| REINTRODUCED | Finding đã sửa trước đây xuất hiện lại |
| CHANGED | Severity, trace hoặc claim thay đổi |
| UNKNOWN | Không đủ cơ sở so sánh |
| NOT_SCANNED | Scope tương ứng không được quét |

Chỉ đánh dấu RESOLVED nếu rule, module, bytecode và report đều hợp lệ. Nếu task bị timeout hoặc skipped, giữ UNKNOWN/NOT_SCANNED.

## 17. Xác minh ở build và CI

Ví dụ với Gradle Wrapper:

```bash
./gradlew clean test check
```

Đây là lệnh tổng quát. Các task analyzer cụ thể phụ thuộc plugin đã cài; có thể là task riêng cho SpotBugs, PMD, Checkstyle hoặc analyzer khác. Kiểm tra task list và build configuration của dự án trước khi dùng tên task cụ thể.

Với Maven:

```bash
mvn -B clean verify
```

Nếu analyzer được gắn vào lifecycle, verify có thể chạy nó; nếu không, phải gọi goal/profile phù hợp. Không giả định mọi plugin tự chạy chỉ vì build thành công.

### CI cần lưu gì?

- Commit SHA và branch.
- JDK, build tool, analyzer/plugin version.
- Ruleset/config hash.
- Module/source set và exclusions.
- Exit code và task outcomes.
- Raw report, SARIF/XML/JSON nếu có.
- Diff với baseline.
- Test report.
- Scan completeness manifest.

Quality gate phải thất bại hoặc ghi incomplete khi analyzer bắt buộc không chạy, report invalid hoặc module quan trọng bị skip. Không để pipeline xanh chỉ vì task không được gắn vào lifecycle.

## 18. Khi nào dùng suppression và cách viết lý do

Suppression phù hợp khi claim đã được xác minh là không áp dụng hoặc analyzer không hiểu một contract hợp lệ. Trước khi suppress, cần có:

- Rule ID cụ thể.
- Finding identity hoặc symbol chính xác.
- Lý do kỹ thuật có thể kiểm chứng.
- Contract/annotation/model liên quan.
- Owner và ngày review.
- Ticket hoặc bằng chứng.
- Phạm vi hẹp nhất.

Ví dụ minh họa:

```java
@SuppressWarnings("AnalyzerRule:OwnershipTransferred")
InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Tên rule và annotation chỉ là ví dụ; dùng cú pháp thực của analyzer. Comment hoặc metadata suppression cần nói ownership được chuyển cho caller và chỉ ra contract. Nếu tool hỗ trợ custom model/summary, cách khai báo contract tập trung có thể tốt hơn suppress từng callsite.

Không dùng suppression cho:
- Finding chưa review.
- Bug thật chưa có thời gian sửa.
- Cảnh báo gây nhiễu do cấu hình scope sai.
- Toàn bộ package/module chỉ vì nhiều warning.
- Finding đã biến mất sau khi code sửa.

## 19. Xử lý khi finding vẫn còn sau bản sửa

Nếu analyzer vẫn báo sau khi đã sửa, không vội suppress. Kiểm tra theo thứ tự:

1. Analyzer đang đọc đúng source/bytecode của commit mới chưa?
2. Build có tạo class file mới không?
3. Cache có stale hoặc task up-to-date sai không?
4. Có module/callsite khác chứa cùng đường lỗi không?
5. Finding fingerprint có ghép nhầm kết quả cũ không?
6. Rule có claim khác với điều nhóm nghĩ không?
7. Custom sanitizer/contract đã được tool nhận diện chưa?
8. Có path khác vẫn tới sink không?
9. Finding có phải issue mới ở caller sau khi ownership chuyển không?

Nếu cần, tạo minimal reproducer gồm source, dependency, JDK, tool version và config. Đừng sửa report thủ công để làm biến mất finding.

## 20. Bảng kiểm review cho một finding

Trước khi quyết định, hãy tự hỏi:

| Nhóm | Câu hỏi |
| --- | --- |
| Rule claim | Rule nói chính xác điều gì có thể xảy ra? |
| Reachability | Đường gọi có thể được kích hoạt từ entrypoint nào? |
| Data flow | Input có kiểm soát được dữ liệu tới sink không? |
| Control flow | Guard/branch/exception path nào chi phối kết quả? |
| Contract | API có guarantee nullness, ownership hoặc validation không? |
| Environment | Cấu hình production khác test ở điểm nào? |
| Evidence | Có trace, test, caller review hoặc semantics làm căn cứ không? |
| Disposition | TP, FP, unknown, duplicate hay out of scope? |
| Fix | Đã sửa nguyên nhân gốc chưa? |
| Regression | Test có fail với code cũ và pass với code mới không? |
| Re-scan | Analyzer đã chạy đầy đủ trên revision mới chưa? |
| Governance | Suppression/waiver có owner và expiry không? |

## 21. Bài thực hành tổng hợp theo nhóm

Chia nhóm thành reviewer, developer và người phụ trách CI.

### Vai trò reviewer

- Đọc bốn finding F-01 đến F-04.
- Ghi claim và evidence cho từng finding.
- Phân loại severity, confidence và disposition.
- Nêu điều gì còn unknown.
- Không dùng số warning làm tiêu chí duy nhất.

### Vai trò developer

- Sửa F-01 bằng parameterized query.
- Sửa F-02 bằng try-with-resources.
- Chọn cách xử lý F-03 dựa trên contract đã thống nhất.
- Viết test tái hiện trước/sau cho từng lỗi được xác nhận.
- Không thêm suppression rộng.

### Vai trò CI owner

- Xác minh analyzer được gắn vào build lifecycle.
- Chạy test và analyzer trên cùng commit.
- Lưu raw report và scan manifest.
- So sánh finding trước/sau.
- Đặt gate để task skipped/partial không được xem là pass.
- Kiểm tra suppression có owner và thời hạn.

### Tiêu chí hoàn thành

- Mỗi finding có disposition và bằng chứng.
- Lỗi thật được sửa tại nguyên nhân gốc.
- Regression test bảo vệ hành vi đã sửa.
- Test suite liên quan pass.
- Analyzer rerun đầy đủ và report hợp lệ.
- Finding chưa xác minh vẫn được quản lý như unknown.
- CI thể hiện đúng trạng thái scan.

## 22. Bài tập tự kiểm tra

### Bài 1 — Cảnh báo không đồng nghĩa bug

Analyzer báo PossibleNullDereference ở value.trim(). Bạn cần xem những gì trước khi gán TP hoặc FP?

### Bài 2 — SQL injection

Một method validate input bằng regex email rồi nối vào SQL. Vì sao regex chưa đủ? Cách sửa nào bảo vệ cú pháp query?

### Bài 3 — Resource lifecycle

Files.list(path).count() đã chạy terminal operation. Vì sao vẫn có thể leak resource? Viết cách đóng đúng.

### Bài 4 — Ownership transfer

Một method mở InputStream và return cho caller. Khi nào cảnh báo ở callee có thể là false positive? Bằng chứng nào cần kiểm tra?

### Bài 5 — Test hồi quy

Một test chỉ assert method không ném exception với payload SQL injection. Vì sao assertion này yếu? Nên kiểm tra điều gì?

### Bài 6 — Unknown

Custom normalizer chưa có annotation và chưa xem implementation. Có nên suppress warning nullness không? Nên ghi trạng thái nào?

### Bài 7 — Root cause

Analyzer báo resource leak ở một nhánh exception. Vì sao gọi close trước câu return bình thường chưa đủ?

### Bài 8 — Report sau sửa

Finding cũ biến mất nhưng module bị skip trong lần scan mới. Có thể đánh dấu resolved không? Vì sao?

### Bài 9 — Severity và confidence

Finding High severity nhưng confidence thấp. Có nên bỏ qua cho tới khi tool chắc chắn hơn không? Cách triage phù hợp?

### Bài 10 — Regression sau refactor

Sau refactor, F-01 biến mất nhưng một finding SQL mới xuất hiện ở repository khác. Cần kiểm tra gì trước khi đóng issue cũ?

### Bài 11 — Suppression

Một finding được xác minh là FP do analyzer không hiểu ownership contract. Suppression nên chứa những thông tin nào?

### Bài 12 — CI xanh nhưng analyzer không chạy

Build và test pass, nhưng task analyzer bị SKIPPED. Có thể tuyên bố quality gate pass không? Cần sửa wiring hoặc trạng thái thế nào?

### Bài 13 — Regression test cho resource

Vì sao assertEquals(2, counter.count(path)) chưa trực tiếp chứng minh stream đã được đóng? Hãy nêu một cách test lifecycle.

### Bài 14 — Finding vẫn còn

Sau khi đổi sang PreparedStatement, analyzer vẫn báo SQL injection. Nêu ít nhất bốn nguyên nhân có thể và cách xác minh.

### Gợi ý đáp án

1. Đọc contract của value, implementation/callers, nullness annotation, guard và branch trước dereference; xem môi trường có thể thay implementation không. Nếu thiếu dữ liệu, giữ unknown.
2. Regex không tách dữ liệu khỏi cú pháp SQL và có thể bỏ sót encoding/semantics. Dùng placeholder trong PreparedStatement cho giá trị; allowlist cho identifier động.
3. Stream từ Files.list giữ resource hệ thống; terminal operation không tự close. Dùng try-with-resources.
4. Contract nói ownership chuyển cho caller, mọi caller đóng resource và analyzer thiếu model ownership. Cần API docs/annotation, review callers và test lifecycle.
5. Test có thể pass dù query trả về mọi hàng hoặc dữ liệu sai. Assert tập kết quả chính xác và payload chỉ được coi là literal data.
6. Không. Giữ UNKNOWN/NEEDS_REVIEW, xem implementation và contract, thêm annotation/model hoặc guard/test khi đã hiểu semantics.
7. Exception có thể xảy ra trước return và bỏ qua câu close; try-with-resources bảo đảm đóng trên cả normal và exceptional exit.
8. Không. Module skipped là NOT_SCANNED/UNKNOWN; scan chưa đủ để xác nhận finding đã biến mất.
9. Triage sớm theo tác động tiềm tàng, xác minh source/sink/entrypoint và điều kiện khai thác; không trình bày như bug đã xác nhận khi evidence chưa đủ.
10. Xác minh code path, source/sink, module và scan scope; finding mới có thể là đường lỗi khác hoặc cùng nguyên nhân đã di chuyển. Không đóng issue chỉ dựa vào fingerprint biến mất.
11. Rule/finding identity, symbol/scope hẹp, lý do ownership, contract/annotation, evidence, owner, ngày tạo và hạn review.
12. Không. Gate phải báo incomplete/fail theo policy. Sửa build wiring để task chạy trên đúng module; lưu task outcome và report hợp lệ.
13. Test chỉ kiểm tra giá trị trả về, không quan sát close. Inject Stream có onClose callback hoặc wrapper tracking để assert callback đã chạy.
14. Build dùng class file cũ; một query khác vẫn nối chuỗi; source/sink model chưa cập nhật; report/fingerprint cũ; module khác có cùng path; rule claim khác. Kiểm tra commit, bytecode, trace, mọi sink và report metadata.

## 23. Checklist hoàn tất triage, sửa lỗi và regression

- [ ] Đã đọc rule ID, claim, severity, confidence và code flow.
- [ ] Đã xác định source, propagation, sink hoặc lifecycle liên quan.
- [ ] Đã xem caller, contract, annotation và exception path.
- [ ] Đã phân biệt confirmed issue, false positive và unknown.
- [ ] Đã ghi bằng chứng, commit, analyzer version và reviewer.
- [ ] Đã sửa nguyên nhân gốc, không chỉ làm warning biến mất.
- [ ] Đã xem xét API contract và hành vi caller bị ảnh hưởng.
- [ ] Đã viết test có thể thất bại với code lỗi.
- [ ] Đã kiểm tra positive case, negative control và boundary case phù hợp.
- [ ] Đã chạy test suite liên quan.
- [ ] Đã chạy analyzer lại trên đúng revision và scope.
- [ ] Đã xác minh task không skipped/partial/timeout.
- [ ] Đã kiểm tra report hợp lệ và trạng thái finding sau đối chiếu.
- [ ] Suppression (nếu có) hẹp, có lý do, owner và review date.
- [ ] CI gate không coi scan incomplete là pass.
- [ ] Finding unknown còn lại có owner và thời hạn điều tra.

**Ghi nhớ:** Phân loại cảnh báo là một quyết định dựa trên claim và bằng chứng. Hãy lần theo đường dữ liệu/luồng điều khiển, kiểm tra contract và caller, phân biệt lỗi thật với false positive hoặc unknown; sửa nguyên nhân gốc và viết regression test tái hiện đúng hành vi đã lỗi. Sau đó chạy analyzer lại trên đúng commit, module và ruleset, kiểm tra report cùng trạng thái scan. **Một finding chỉ được đóng khi có bằng chứng sửa lỗi và lần xác minh đầy đủ**; cảnh báo biến mất vì task bị skip, rule bị tắt hoặc scope bị thu hẹp không phải là kết quả sửa lỗi.
