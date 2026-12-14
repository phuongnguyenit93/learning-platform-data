# Cache cũ, baseline rộng hoặc suppression làm che kết quả

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cache của build, cache/cơ sở dữ liệu của analyzer, cache CI và baseline/suppression; xác định lớp nào có thể làm kết quả không phản ánh source hiện tại.
- Nhận biết dấu hiệu stale: finding biến mất sau incremental build, class file cũ, report không khớp commit, cache key thiếu JDK/dependency/config hoặc job đọc nhầm artifact.
- Điều tra baseline quá rộng: fingerprint không ổn định, finding mới bị ghép vào finding cũ, snapshot baseline sai scope hoặc cập nhật baseline từ scan incomplete.
- Phân biệt raw finding, finding bị lọc bởi baseline, finding bị suppression, finding không thuộc reporting scope và finding chưa được analyzer đánh giá.
- Kiểm tra suppression theo rule, vị trí, thời hạn, lý do và owner; phát hiện suppression quá rộng hoặc vô tình che finding mới.
- Tái chạy phân tích có kiểm soát: commit, working tree, JDK, dependency, build task, analyzer version, rule profile, scope và cache state.
- Sử dụng đối chứng clean/full scan, cache-disabled run và positive/negative fixtures để khoanh vùng nguyên nhân.
- Thiết kế CI guardrails để cache invalidation đúng, baseline có review, suppression có thời hạn và scan incomplete không bị coi là sạch.
- Viết báo cáo điều tra có bằng chứng, mức độ ảnh hưởng, nguyên nhân gốc, biện pháp khắc phục và cách ngăn tái diễn.

Bài thuộc chương **Khắc phục sự cố** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tập trung vào phân tích tĩnh mã nguồn và bytecode Java: luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật; đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào build, IDE, CI.

> **Nguyên tắc:** Khi một finding biến mất, chưa thể kết luận bug đã được sửa. Có thể analyzer đã đọc bytecode cũ, tái sử dụng database/cache không phù hợp, baseline đã hấp thụ finding hoặc suppression đã che nó. Trước khi đóng issue, hãy phân biệt **finding không còn tồn tại trong raw analysis** với **finding còn tồn tại nhưng bị ẩn bởi một lớp lọc**.

## 1. Tình huống: cảnh báo biến mất nhưng code không thay đổi

Một PR trước đó có cảnh báo SQL injection ở phương thức UserRepository.unsafeLookup. Sau khi cập nhật pipeline, dashboard báo không còn finding. Developer kiểm tra và thấy đoạn nối chuỗi SQL vẫn nguyên vẹn.

Có nhiều khả năng:

1. **Build cache stale:** analyzer đọc class file cũ hoặc artifact được tạo từ source khác.
2. **Analyzer cache stale:** database, IR, index hoặc summary được tái sử dụng dù source/dependency/config đã thay đổi.
3. **CI cache key quá rộng:** cache không phân biệt commit, JDK, dependency graph hoặc analyzer version.
4. **Baseline quá rộng:** finding mới bị ghép vào fingerprint cũ và phân loại thành existing.
5. **Suppression thay đổi:** rule, file, package hoặc vùng source đã bị suppress.
6. **Reporting filter:** dashboard chỉ hiển thị finding mới, finding mức severity nhất định hoặc finding thuộc changed lines.
7. **Scan scope thay đổi:** module chứa sink không còn được quét.
8. **Scan incomplete:** module bị skip, timeout hoặc capture thất bại nhưng job vẫn xuất report rỗng.

Không thể chọn nguyên nhân chỉ từ màn hình tổng số finding. Cần lần theo dữ liệu từ **source snapshot → build artifact → analyzer input → raw report → filter/baseline → gate/dashboard**.

## 2. Phân biệt các lớp cache

Từ “cache” thường được dùng cho nhiều cơ chế khác nhau:

| Lớp | Ví dụ | Có thể làm gì sai nếu key/invalidation không đúng? |
|---|---|---|
| **Build output cache** | Thư mục build/classes, target/classes | Dùng class file được compile từ source cũ |
| **Incremental compiler state** | Gradle/Maven compiler incremental state | Không biên dịch lại file/callee bị ảnh hưởng |
| **Dependency cache** | Maven local repository, Gradle dependency cache | Dùng dependency khác kỳ vọng hoặc artifact bị thay đổi ngoài lock |
| **Analyzer database/cache** | CodeQL database, index, IR, summaries | Phân tích source/model cũ |
| **Query/checker cache** | Query result cache, memoized summaries | Tái sử dụng kết quả khi dependency của query thay đổi |
| **CI workspace cache** | Cache thư mục build giữa job | Mang artifact từ commit/branch khác |
| **Remote build cache** | Cache output theo task inputs | Key thiếu input làm restore output không tương ứng |
| **Dashboard cache** | Finding list, issue status, branch snapshot | Hiển thị dữ liệu cũ hoặc filter đã thay đổi |

Không phải analyzer nào cũng có tất cả các lớp trên. Hãy dùng đúng tên cơ chế của công cụ đang chạy, không giả định một tool có “cache” theo mọi nghĩa.

### Cache không mặc nhiên là lỗi

Cache hợp lệ phải thỏa hai điều:

- **Key nhận diện đủ input ảnh hưởng kết quả.**
- **Invalidation xảy ra khi một input liên quan thay đổi.**

Nếu hai lần chạy có cùng source, dependency, JDK, analyzer và cấu hình, tái sử dụng kết quả có thể đúng và tiết kiệm thời gian. Vấn đề xuất hiện khi cache coi hai trạng thái khác nhau là tương đương.

## 3. Mô hình đầu vào của một lần phân tích

Có thể mô hình kết quả:

\[
F = Analyze(S, B, D, T, R, C, Q, P)
\]

Trong đó:

- \(S\): source snapshot, commit, patch, generated source.
- \(B\): build output hoặc bytecode/artifact.
- \(D\): dependency graph, classpath, library models.
- \(T\): JDK/compiler/toolchain và môi trường liên quan.
- \(R\): analyzer engine và rule/query/checker revision.
- \(C\): effective configuration, source/sink model, exclusions.
- \(Q\): query/checker execution, scope và resource budget.
- \(P\): post-processing: baseline, suppression, severity mapping, reporting filter.

Nếu một input có ảnh hưởng thay đổi mà cache key không phản ánh, kết quả được tái sử dụng có thể stale. Nếu \(P\) thay đổi, raw finding có thể không đổi nhưng dashboard/gate vẫn đổi.

**Điểm quan trọng:** baseline và suppression thường thuộc lớp xử lý kết quả/policy. Chúng không phải bằng chứng analyzer đã phân tích lại code.

## 4. Chẩn đoán trước khi xóa cache

Khi finding biến mất bất thường, đừng xóa toàn bộ cache ngay lập tức. Việc xóa cache có thể làm triệu chứng biến mất nhưng phá mất bằng chứng về cache key/invalidation sai.

Thu thập trước:

1. Commit và trạng thái working tree của run có finding.
2. Commit và trạng thái working tree của run không có finding.
3. Lệnh build và analyzer thực tế.
4. JDK, build tool, analyzer version và rule pack.
5. Dependency lock/resolved classpath.
6. Artifact hash hoặc timestamp của class/JAR liên quan.
7. Cache key, cache hit/miss và cache restore source.
8. Raw report trước baseline/suppression, nếu có.
9. Effective baseline và suppression state.
10. Module/file đã capture, skipped, timeout hoặc excluded.

### Bảng so sánh hai lần chạy

| Dữ kiện | Run có finding | Run không có finding |
|---|---|---|
| Git commit | Ghi SHA | Ghi SHA |
| Dirty state | Clean/dirty | Clean/dirty |
| JDK/toolchain | Vendor/version/build | Vendor/version/build |
| Dependency digest | Hash/lock revision | Hash/lock revision |
| Artifact digest | Class/JAR hash | Class/JAR hash |
| Analyzer/rule pack | Version/revision | Version/revision |
| Effective config | Digest/profile | Digest/profile |
| Cache | Key/hit/miss | Key/hit/miss |
| Scope/completion | Modules completed | Modules completed |
| Raw findings | Count + rule/path | Count + rule/path |
| Baseline/suppression | Revision/state | Revision/state |

Khác biệt trong bảng là manh mối. Chưa đủ bằng chứng để kết luận cache là nguyên nhân nếu chưa kiểm tra input thực sự của analyzer.

## 5. Dùng raw findings để tách analyzer khỏi reporting

Một pipeline có thể có chuỗi:

```text
Source / bytecode
       |
       v
  Static analyzer
       |
       v
   Raw findings
       |
       +----> Baseline matching
       |
       +----> Suppression / waiver
       |
       +----> Severity / changed-code filter
       |
       v
 Dashboard / PR summary / Quality gate
```

Khi finding không xuất hiện ở dashboard:

- Nếu **raw report vẫn có finding**, vấn đề nằm ở baseline, suppression, filter, fingerprint hoặc cách hiển thị.
- Nếu **raw report không có finding**, cần kiểm tra source/artifact, rule, scope, analyzer cache và completion.
- Nếu **không có raw report**, chưa thể kết luận analyzer không tìm thấy lỗi.
- Nếu **scan incomplete**, kết quả không thể được xem như một lần phân tích đầy đủ.

### Những số liệu cần phân biệt

| Số liệu | Ý nghĩa |
|---|---|
| Raw findings | Analyzer phát hiện trước các lớp lọc |
| Baseline matches | Finding được nhận diện là đã tồn tại |
| Suppressed findings | Finding bị ẩn theo suppression |
| Waived findings | Finding được chấp nhận theo policy có quản lý |
| Visible findings | Finding được hiển thị trong giao diện |
| Gating findings | Finding thực sự tác động PASS/FAIL |
| Unanalyzed scope | Phần mã chưa được analyzer xử lý |

Một report chỉ có visible findings = 0 không chứng minh raw findings = 0.

## 6. Cache build cũ: analyzer đang đọc bytecode nào?

Với analyzer dựa trên bytecode, câu hỏi đầu tiên là: **class file hiện tại được tạo từ source snapshot nào?**

Ví dụ Java:

```java
final class UserRepository {
    void lookup(String id, java.sql.Statement statement)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = '" + id + "'";
        statement.executeQuery(sql);
    }
}
```

Nếu source đã đổi sang PreparedStatement nhưng thư mục build/classes vẫn chứa class cũ, một bytecode analyzer có thể tiếp tục báo finding từ code cũ. Ngược lại, nếu source hiện tại có lỗi nhưng analyzer đọc class mới hơn từ artifact khác, finding có thể không phản ánh working tree.

### Kiểm tra artifact

Ghi:

- Đường dẫn class/JAR được analyzer đọc.
- Timestamp và hash của artifact.
- Commit/source snapshot tạo artifact.
- Task compile có thực sự chạy hay được restore từ cache.
- Task analyzer phụ thuộc đúng compile output không.
- Artifact có đến từ branch, job hoặc workspace khác không.

Ví dụ hash trên Linux:

```bash
sha256sum build/classes/java/main/demo/UserRepository.class
sha256sum build/libs/application.jar
```

Ví dụ PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\application.jar"
```

Hash chỉ giúp đối chiếu nội dung. Muốn xác minh source nào tạo ra artifact, cần liên kết hash với build manifest/log và commit.

### Kiểm tra task graph

Với Gradle, có thể xem task được chọn:

```bash
./gradlew :app:classes --dry-run
./gradlew :app:spotbugsMain --info
```

Tên task phụ thuộc plugin và dự án. dry-run cho biết task graph dự kiến, không chứng minh task đã chạy hoặc output mới được tạo. info cung cấp thêm log nhưng cần kiểm tra thông tin nhạy cảm trước khi chia sẻ.

Với Maven, xem log execution và module selection; chọn một phần reactor có thể bỏ các module khác. Không giả định verify đã compile mọi module nếu profile/skip property hoặc module selection thay đổi.

## 7. Build cache và incremental compilation

Incremental build hợp lệ có thể bỏ qua compiler nếu input/output chưa đổi. Tuy nhiên, nếu task dependency hoặc input tracking không đầy đủ, một thay đổi ở source/callee có thể không làm task downstream chạy lại.

### Dấu hiệu cần điều tra

- Compiler task được đánh dấu UP-TO-DATE dù source liên quan vừa thay đổi.
- Analyzer task chạy nhưng class output không đổi.
- Clean build và incremental build cho finding khác nhau.
- Finding ở caller biến mất khi sửa callee hoặc contract ở module khác.
- Remote cache restore artifact có hash không tương ứng build manifest mong đợi.
- Task analyzer không khai báo đúng input là classpath, generated source hoặc config.

### Phép thử đối chứng

Trên một checkout sạch và commit đã ghi nhận:

1. Chạy build/analyzer theo cách incremental như CI.
2. Lưu log, artifact hash, raw report và completion.
3. Chạy lại với build output sạch trong workspace tách biệt.
4. So class/JAR hash và raw finding.
5. Nếu khác, xác định task nào đã skip/restore và input nào bị bỏ khỏi tracking.

Không nên chỉ chạy clean trên workspace đang điều tra rồi xóa log cũ. Giữ hai lần chạy để so sánh.

### Không nhầm hai câu hỏi

- **Clean build có tìm lại finding không?** Kiểm tra bytecode stale/cache build.
- **Clean analyzer database có tìm lại finding không?** Kiểm tra analyzer extraction/index/IR/summary cache.

Hai phép thử tác động đến các lớp khác nhau.

## 8. Analyzer database và cache nội bộ

Một số công cụ tạo database/index/IR từ source hoặc bytecode. Nếu database được tái sử dụng sai, nó có thể không phản ánh source, dependency hoặc build hiện tại.

Với database analyzer, kiểm tra:

- Database ID/path và thời điểm tạo.
- Source root/commit đã dùng khi tạo.
- Build command hoặc extraction log.
- JDK và classpath.
- Các file/module được capture.
- Engine/extractor version.
- Database có được cập nhật incremental hay tạo mới.
- Query/checker version và config dùng lúc analyze.

### Ví dụ với CodeQL CLI

Một quy trình minh họa:

```bash
# Ví dụ tạo database mới trong một thư mục riêng.
codeql database create codeql-db-fresh \
  --language=java \
  --build-mode=manual \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"

# Chạy query pack đã pin.
codeql database analyze codeql-db-fresh codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-fresh.sarif
```

Các tùy chọn phụ thuộc CodeQL CLI, build mode và dự án. Tên query pack là ví dụ; cần pin phiên bản pack thật. Lệnh trên **không được chạy trong bài học này**.

Đối chiếu database cũ và mới trên cùng source/dependency/config:

- Nếu database mới có finding, database cũ có thể stale hoặc capture thiếu.
- Nếu cả hai không có finding nhưng rule/source model không match, vấn đề có thể là cấu hình hoặc rule.
- Nếu database mới incomplete, chưa thể dùng kết quả rỗng để kết luận.

**Tạo database mới không tự sửa source/sink model sai.**

## 9. Cache key: những input nào cần tham gia?

Một cache key quá đơn giản như branch name không đủ để phân biệt nhiều trạng thái khác nhau. Branch có thể di chuyển sang commit mới; JDK, dependency và rule pack cũng có thể đổi.

Một cache key hợp lý hơn có thể bao gồm:

```text
hash(
  source snapshot / relevant inputs,
  build scripts and compiler flags,
  JDK/toolchain,
  resolved dependency graph,
  generated-source inputs,
  analyzer/extractor version,
  rule/query/checker revision,
  effective configuration,
  scope and mode
)
```

Đây là **mô hình thiết kế**, không phải định dạng cache key bắt buộc của Gradle, Maven, CodeQL hay CI provider.

### Khi nào phải invalidation?

| Input thay đổi | Cache có thể cần invalidation? | Lý do |
|---|---|---|
| Java source/callee | Có | Bytecode, call graph hoặc flow thay đổi |
| Generated source/schema | Có | Output compile có thể đổi |
| JDK/compiler flags | Có | Bytecode/semantics có thể đổi |
| Dependency version | Có | Method body/API/model/classpath đổi |
| Analyzer/extractor version | Có | IR/extraction semantics có thể đổi |
| Rule/query revision | Có cho query result cache | Logic finding thay đổi |
| Source/sink model | Có | Tập luồng được xét thay đổi |
| Exclusions/scope | Có | Phạm vi phân tích thay đổi |
| Baseline revision | Không nhất thiết cho raw analyzer cache; có cho filtered result | Post-processing thay đổi |
| Suppression policy | Không nhất thiết cho raw cache; có cho visible/gate result | Finding bị ẩn/hiện thay đổi |

Phân biệt cache **raw analysis** với cache **filtered report** để không invalidation quá rộng hoặc giữ kết quả lọc cũ.

## 10. Baseline là gì và vì sao có thể che finding?

Baseline thường lưu một tập finding đã biết ở một snapshot hoặc một lần phân tích. Khi chạy mới, hệ thống so sánh finding hiện tại với baseline để xác định finding cũ/mới.

Mục đích hợp lý:

- Không buộc dự án cũ sửa toàn bộ backlog trước khi bắt đầu kiểm soát mã mới.
- Tập trung review finding mới.
- Theo dõi tiến độ giảm nợ.

Nhưng baseline **không phải danh sách an toàn**, và không chứng minh finding cũ là false positive.

### Ví dụ

```text
Baseline at commit A:
  JAVA.SQL.DYNAMIC_QUERY
  UserRepository.java / lookup / sink fingerprint X

Current commit B:
  Same unsafe SQL flow still exists

Baseline matcher:
  Matches fingerprint X

PR display:
  "0 new findings"
```

Kết quả 0 new findings có thể đúng theo policy new-code, nhưng không có nghĩa SQL flow đã biến mất. Muốn biết mã còn vi phạm không, phải xem **raw findings và baseline disposition**.

## 11. Baseline quá rộng: các kiểu lỗi thường gặp

Baseline có thể che quá nhiều vì:

1. Được tạo từ **toàn bộ report** mà chưa triage.
2. Được tạo từ scan incomplete hoặc chỉ một phần module.
3. Matcher dùng file/rule quá rộng thay vì finding identity ổn định.
4. Fingerprint bị collision giữa nhiều finding trong cùng method.
5. Baseline được tạo lại tự động sau mỗi lần scan, hấp thụ finding mới.
6. Branch/commit snapshot sai hoặc không rõ.
7. Baseline của tool/rule pack version cũ được dùng cho semantics mới.
8. Finding mới do dependency/model thay đổi bị coi là cũ vì cùng anchor.
9. Baseline được merge từ branch khác mà không review diff.
10. Baseline filter áp dụng trước khi report raw được lưu, làm mất khả năng điều tra.

### Dấu hiệu baseline rộng

- Tỷ lệ finding bị đánh dấu existing tăng mạnh dù source thay đổi nhiều.
- Nhiều finding mới cùng file/method bị gộp vào một record cũ.
- Raw report có finding nhưng PR summary nói không có finding mới.
- Baseline chứa module/branch không nằm trong scope hiện tại.
- Baseline timestamp/revision không khớp commit đã scan.
- Sau khi xóa baseline, số finding tăng đột ngột nhưng raw report trước đó không có bản lưu.

## 12. Fingerprint và identity của finding

Để nhận diện finding qua các lần chạy, hệ thống có thể dùng fingerprint dựa trên rule ID, repository-relative path, method/symbol, AST/bytecode location, source/sink hoặc dataflow path và một phần nội dung/anchor.

Không có fingerprint nào hoàn hảo cho mọi refactor.

### Ví dụ va chạm

Một method có hai sink:

```java
void search(String first, String second, Statement statement)
        throws SQLException {
    statement.executeQuery("SELECT * FROM users WHERE id = '" + first + "'");
    statement.executeQuery("SELECT * FROM audit WHERE id = '" + second + "'");
}
```

Nếu fingerprint chỉ dựa vào rule ID + file + method, hai finding có thể bị gộp nhầm. Một thay đổi sửa sink thứ nhất nhưng giữ sink thứ hai có thể bị baseline matcher hiểu sai.

### Ví dụ fingerprint bị dịch

Thêm comment hoặc refactor làm line number thay đổi. Nếu identity chỉ dựa vào line number, finding cũ có thể bị xem là finding mới. Nếu identity quá rộng, finding mới lại bị xem là finding cũ.

**Mục tiêu là fingerprint đủ ổn định qua thay đổi vô nghĩa, nhưng đủ phân biệt hai vi phạm độc lập.**

## 13. Phân biệt raw finding, baseline match và suppression

Một finding có thể đi qua nhiều trạng thái:

```text
Analyzer emits raw finding
          |
          v
    Fingerprint match?
       /       \
     yes        no
      |          |
   Existing     New
      |          |
      +----+-----+
           |
           v
    Suppression applies?
       /       \
     yes        no
      |          |
   Suppressed   Visible
                   |
                   v
               Gate policy
```

Sơ đồ là mô hình khái niệm; thứ tự thực tế phụ thuộc sản phẩm. Một số hệ thống áp suppression trước baseline hoặc có nhiều lớp filter.

Khi triage, cần lưu:

- Raw finding ID/rule/path.
- Baseline match ID và lý do match.
- Suppression rule/annotation/file và phạm vi.
- Visible state.
- Gate disposition.

Nếu chỉ có dashboard cuối cùng, rất khó phân biệt finding **không được phát hiện** với finding **đã bị lọc**.

## 14. Suppression: ngoại lệ hẹp hay tấm màn che rộng?

Suppression có thể hữu ích khi finding đã được xác minh là false positive hoặc được chấp nhận có kiểm soát. Nhưng suppression không nên trở thành cách làm dashboard sạch.

Các dạng phổ biến:

- Suppression annotation trên class/method/field.
- Suppression comment trên dòng hoặc block.
- File/package exclusion.
- Rule-level disable.
- Server-side issue disposition hoặc ignore pattern.
- Waiver trong hệ thống governance.

### Ví dụ Java với suppression annotation

Một số analyzer hỗ trợ annotation riêng, chẳng hạn:

```java
@SuppressWarnings("tool-specific-rule-id")
void legacyAdapter() {
    // Code có finding đã được review.
}
```

Đây chỉ là ví dụ về cú pháp Java; **không phải mọi analyzer hiểu cùng annotation hoặc rule ID**. Phải kiểm tài liệu của tool cụ thể.

### Vì sao suppression ở scope rộng nguy hiểm?

- Suppress trên class có thể che finding mới ở method khác.
- Suppress trên package có thể che code vừa thêm.
- Disable rule toàn CI có thể làm mất positive detection.
- Suppression không có expiry có thể tồn tại lâu hơn giả định ban đầu.
- Suppression được copy khi refactor có thể áp dụng nhầm vào code mới.

## 15. Hồ sơ suppression cần có gì?

Một ngoại lệ có thể quản lý nên ghi:

| Trường | Ý nghĩa |
|---|---|
| Rule ID | Rule nào bị ảnh hưởng |
| Finding identity | Finding cụ thể hoặc phạm vi chính xác |
| Location/scope | Method, biểu thức, file hay module |
| Disposition | False positive, accepted risk hay temporary exception |
| Reason/evidence | Vì sao ngoại lệ hợp lệ |
| Owner | Người chịu trách nhiệm |
| Approver | Người duyệt theo policy |
| Created date | Ngày tạo |
| Expiry/review date | Khi nào phải xem lại |
| Tracking issue | Ticket hoặc hành động liên quan |
| Rule/tool revision | Semantics tại thời điểm quyết định |

### Phân biệt disposition

- **False positive:** finding không vi phạm thuộc tính của rule trong phạm vi đã chứng minh.
- **Accepted risk:** vi phạm/rủi ro có thật nhưng tổ chức chấp nhận có điều kiện.
- **Temporary exception:** chưa thể sửa ngay, cần thời hạn và kế hoạch.
- **Out of scope:** rule không được thiết kế để đánh giá trường hợp đó.

Không chuyển accepted risk thành false positive chỉ để làm giảm số cảnh báo.

## 16. Tìm suppression ẩn trong source và cấu hình

Một quy trình inventory:

1. Tìm annotation suppression trong source.
2. Tìm comment suppression theo cú pháp tool.
3. Kiểm tra file exclusion/ignore.
4. Kiểm tra rule disabled và severity override.
5. Kiểm tra dashboard issue disposition và waiver.
6. So suppression list giữa local, PR, release profile.
7. Đếm suppression theo rule/module/owner/expiry.
8. Tìm suppression không có lý do, owner hoặc ngày review.

Lệnh tìm kiếm ví dụ trong repository:

```bash
rg -n -i "suppresswarnings|nosec|spotbugs|pmd|ignore|exclude" \
  src config .github
```

Đây chỉ là tìm kiếm từ khóa sơ bộ; cú pháp suppression cụ thể tùy tool. Kết quả có thể chứa nhiều false match, và không bao quát suppression được lưu trên server.

### Không xóa hàng loạt suppression

Xóa suppression mà không phân loại có thể làm build fail hoặc tái xuất hiện hàng nghìn finding đã được đánh giá. Thay vào đó:

- Thu hẹp suppression quá rộng.
- Chuyển false positive đã xác minh thành disposition có bằng chứng nếu tool hỗ trợ.
- Đặt expiry cho ngoại lệ tạm thời.
- Tạo ticket cho accepted risk.
- Xóa suppression khi code được sửa và regression xác nhận finding không còn.

## 17. Quy trình chẩn đoán: finding biến mất

Thực hiện theo thứ tự để tránh thay đổi quá nhiều yếu tố cùng lúc.

### Bước 1 — Xác nhận cùng code

So commit, patch, generated source, submodule và working tree. Nếu source khác, trước tiên chuẩn hóa snapshot.

### Bước 2 — Xác nhận cùng build input

So JDK, compiler flags, dependencies, classpath, profile, build scripts và artifact hash.

### Bước 3 — Xác nhận analyzer có quét module

Kiểm module planned/completed, source files/procedures, exclusions, timeout và capture logs.

### Bước 4 — Kiểm raw report

Tìm rule ID và location trong report trước baseline/suppression. Nếu không có raw report, không suy ra analyzer đã không phát finding.

### Bước 5 — Kiểm baseline

Xem baseline revision, scope, fingerprint match và thời điểm tạo. Kiểm finding hiện tại có bị phân loại existing không.

### Bước 6 — Kiểm suppression

Tìm annotation, ignore pattern, disabled rule, waiver và server-side disposition.

### Bước 7 — So cache

Kiểm cache key, cache hit, restore source, task up-to-date, analyzer database timestamp và input digest.

### Bước 8 — Chạy đối chứng

Tạo workspace riêng, checkout đúng commit, build sạch, analyzer database mới, profile cố định và baseline/suppression tắt hoặc xuất raw report theo chế độ được hỗ trợ.

### Bước 9 — So kết quả

So raw findings, artifact hash, scope và completion. Chỉ thay một yếu tố giữa các run tiếp theo.

### Bước 10 — Xác định nguyên nhân và sửa guardrail

Sửa cache key/invalidation, baseline matcher, suppression scope hoặc capture task. Thêm regression để lỗi không quay lại.

## 18. Quy trình chẩn đoán: finding mới xuất hiện sau clean build

Đôi khi clean build làm finding **xuất hiện**, trong khi incremental build không có. Điều này có thể cho thấy incremental state stale hoặc thiếu dependency.

Kiểm tra:

- Source/callee nào đã thay đổi?
- Compile task có chạy khi incremental không?
- Artifact hash trước/sau có khác?
- Analyzer có dùng classpath đúng không?
- Summary/call graph có được invalidation?
- Clean run có thêm module/source generated không?
- Có thay đổi thứ tự classpath hoặc dependency resolution?

### Ví dụ

Một method ban đầu luôn trả non-null, sau đó được đổi để có thể trả null. Caller không thay đổi:

```java
final class NameProvider {
    static String find(boolean found) {
        return found ? "An" : null;
    }
}

final class NameConsumer {
    static int length(boolean found) {
        return NameProvider.find(found).length();
    }
}
```

Nếu analyzer cache method summary cũ nói find luôn non-null, nó có thể không báo NPE ở caller. Khi summary được tạo lại từ source mới, finding xuất hiện.

Đây là ví dụ về **summary invalidation**. Một clean build/analysis có thể là đối chứng hữu ích, nhưng nguyên nhân gốc vẫn là dependency giữa method summary và callee chưa được cập nhật đúng.

## 19. Baseline quá rộng: cách điều tra và thu hẹp

### Bước 1 — Giữ lại raw report

Không sửa baseline trước khi lưu report hiện tại và revision baseline đang dùng.

### Bước 2 — So identity của finding

Kiểm rule, path, symbol, sink/source, fingerprint và các finding khác trong cùng method.

### Bước 3 — Kiểm scope baseline

Baseline được tạo cho branch, module, profile, tool version và rule pack nào? Có bao gồm module không được quét trong run hiện tại không?

### Bước 4 — Xác minh từng nhóm

Chia thành:

- Finding cũ đã review.
- Finding mới bị match nhầm.
- Finding chưa review nhưng bị baseline hấp thụ.
- Finding đã được sửa nhưng baseline còn record.
- Finding chuyển location do refactor.

### Bước 5 — Tạo baseline mới có kiểm soát

Chỉ khi scan đầy đủ và rule/profile được pin:

1. Chọn snapshot đại diện.
2. Xuất raw findings.
3. So baseline cũ và mới.
4. Triage các finding được thêm/xóa/ghép.
5. Review người có thẩm quyền.
6. Lưu revision, scope, tool version và lý do.

### Bước 6 — Thử trên positive control

Tạo fixture mới có finding chắc chắn. Xác nhận baseline không che finding mới này. Đây là kiểm tra quan trọng trước khi đưa baseline vào gate.

## 20. Suppression quá rộng: cách thu hẹp an toàn

Một suppression package-wide có thể che finding ở nhiều class không liên quan.

Quy trình:

1. Xác định tất cả finding đang bị suppression đó tác động.
2. Phân loại từng finding, không giả định chúng có cùng nguyên nhân.
3. Chuyển sang suppression ở method/expression nếu tool hỗ trợ.
4. Ghi owner, reason, ticket và expiry.
5. Thêm fixture kiểm tra một finding mới ở cùng package vẫn được phát hiện.
6. Xóa suppression khi code được sửa và finding không còn ở raw report.

### Regression chống suppression lan rộng

```text
Fixture A:
  Existing reviewed false positive in LegacyAdapter
  Expected: suppressed according to exact exception

Fixture B:
  New unsafe call in another class of the same package
  Expected: visible finding

Fixture C:
  New unsafe call in the same class but another method
  Expected: visible unless the documented scope includes it
```

Nếu Fixture B hoặc C bị ẩn, suppression có thể rộng hơn policy dự định.

## 21. Cách chạy đối chứng mà không phá bằng chứng

Khi cần clean/full run, dùng workspace tách biệt hoặc checkout mới. Giữ nguyên run ban đầu.

Một recipe minh họa:

```bash
# Tại một checkout sạch của đúng commit.
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all

# Ví dụ Gradle: build sạch module đã xác định.
./gradlew --no-daemon clean :app:classes

# Chạy analyzer task đã cấu hình trong dự án.
./gradlew --no-daemon :app:spotbugsMain
```

Task app:spotbugsMain chỉ là ví dụ, cần plugin và task thực tế. Để kiểm analyzer database cache, phải dùng cách tạo database mới hoặc invalidate theo hướng dẫn của công cụ; Gradle clean không xóa mọi cache analyzer.

### Matrix đối chứng

| Run | Build output | Analyzer database/cache | Baseline/suppression | Mục đích |
|---|---|---|---|---|
| A | Incremental | Reused | Enabled | Tái hiện kết quả CI |
| B | Clean | Reused nếu tương thích | Enabled | Kiểm stale build output |
| C | Clean | Fresh | Enabled | Kiểm stale analyzer input |
| D | Clean | Fresh | Raw/no post-filter | Kiểm baseline/suppression |
| E | Clean | Fresh | Enabled | Xác minh lại policy cuối cùng |

Không phải mọi tool cho phép tắt baseline/suppression cùng một cách. Nếu không có chế độ raw, cần xuất log/issue data trước filter hoặc dùng fixture riêng.

### Chỉ thay một yếu tố mỗi lần

Nếu Run A khác Run D ở cả JDK, dependency, rule pack, cache và baseline, kết quả không chỉ ra được nguyên nhân. Giữ các yếu tố khác cố định và thay một lớp theo từng bước.

## 22. Kiểm tra CI cache key và restore source

Với CI, hãy ghi:

- Key được tính từ những file/input nào?
- Restore key có fallback prefix quá rộng không?
- Cache có dùng chung giữa branch/PR không?
- Cache có phân biệt OS/JDK/tool version không?
- Artifact được restore từ job/commit nào?
- Cache save có xảy ra trước khi scan/build hoàn tất không?
- Có lưu build output và analyzer database chung một cache không?

### Dấu hiệu restore nhầm

- Cache hit cao nhưng artifact hash không tương ứng commit.
- Một branch nhận cache từ branch khác với dependency khác.
- Cache key chỉ gồm OS hoặc branch name.
- Cache được restore nhưng build task không xác minh input/output.
- Analyzer database được chia sẻ giữa các commit mà không cập nhật source snapshot.

### Guardrail

- Key phải phản ánh input có ảnh hưởng.
- Restore fallback chỉ dùng cho cache có thể tái sử dụng an toàn.
- Không cache report đã lọc theo baseline nếu baseline không nằm trong key.
- Không cache analyzer result khi rule/model/config đổi mà key không đổi.
- Lưu provenance: cache key, cache producer, source commit, artifact digest.
- Định kỳ so sánh incremental với clean/full run.

## 23. Kiểm tra dashboard và server-side profile

Nếu raw report đúng nhưng dashboard khác:

- Kiểm branch/project/PR đang xem.
- Kiểm report upload có thành công không.
- Kiểm report có bị thay thế bởi run khác không.
- Kiểm server-side profile và quality gate revision.
- Kiểm severity mapping và new-code definition.
- Kiểm issue state: open, resolved, accepted, false positive, won't fix.
- Kiểm suppression/ignore rule ở server.
- Kiểm thời điểm đồng bộ/index và quyền người xem.

Một dashboard có thể giữ issue status qua nhiều lần scan. “Resolved” trên giao diện không nhất thiết có nghĩa raw analyzer không còn phát finding; có thể issue đã được đóng theo trạng thái quản lý.

## 24. Phân biệt stale cache với false positive/false negative

| Quan sát | Khả năng | Cách xác minh |
|---|---|---|
| Finding biến mất chỉ ở incremental run | Build/analyzer cache stale | Clean + fresh database trên cùng commit |
| Raw finding có, dashboard không có | Baseline/suppression/filter | So raw report và disposition |
| Finding ở caller mất sau sửa callee nhưng source caller không đổi | Summary/call graph invalidation | Fresh analysis và dependency trace |
| Finding mới xuất hiện sau nâng rule pack | Semantics/model thay đổi | Pin hai pack và so cùng database |
| Finding biến mất vì module bị exclude | Scope drift | Planned/completed module inventory |
| Không có finding, scan incomplete | Thiếu phân tích | Không phân loại là TN |
| Finding xuất hiện ở safe fixture | Có thể FP hoặc model quá rộng | Kiểm path condition và ground truth |
| Finding không xuất hiện ở unsafe fixture | Có thể FN hoặc source/sink chưa model | Kiểm positive control và capture |

**False positive/false negative mô tả sai lệch của kết quả so với ground truth trong phạm vi rule. Stale cache, scope drift và incomplete scan là các nguyên nhân vận hành có thể tạo ra sai lệch, nhưng cần xác định chính xác trước khi gắn nhãn.**

## 25. Một bộ fixture nhỏ để chống che kết quả

Khi điều tra SQL rule, giữ ít nhất:

```java
final class CacheAndBaselineFixtures {
    void unsafe(String input, java.sql.Statement statement)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = '" + input + "'";
        statement.executeQuery(sql); // MUST-FIND
    }

    void safe(String input, java.sql.Connection connection)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = ?";
        try (var statement = connection.prepareStatement(sql)) {
            statement.setString(1, input);
            statement.executeQuery(); // MUST-NOT-FIND for SQL syntax rule
        }
    }
}
```

Test harness cần xác định input là source không tin cậy. Comment MUST-FIND và MUST-NOT-FIND chỉ là ký hiệu minh họa, không tự làm analyzer hiểu test.

Thêm biến thể:

- unsafe qua helper method.
- unsafe sau trim().
- Một sink thứ hai trong cùng method.
- Một sink mới ở class khác cùng package với suppression cũ.
- Một finding mới trên branch khác baseline.
- Một finding cũ được sửa nhưng baseline vẫn còn record.

Các biến thể này kiểm tra **flow, identity, suppression scope và baseline matching**.

## 26. Báo cáo điều tra: mẫu có thể bàn giao

Một báo cáo ngắn nên có:

```markdown
# Investigation: finding disappeared

**Finding:** JAVA.SQL.DYNAMIC_QUERY
**Location:** module/repository/UserRepository.java
**Last seen:** commit EXAMPLE_COMMIT_A
**Not visible:** commit EXAMPLE_COMMIT_B

## Ground truth
Unsafe SQL concatenation remains in current source.

## Evidence
- Current commit and working tree:
- Build command and JDK:
- Dependency/classpath digest:
- Class/JAR digest:
- Analyzer and rule-pack revision:
- Cache key/hit/producer:
- Database/source snapshot:
- Scan scope and completion:
- Raw finding:
- Baseline match:
- Suppression/disposition:

## Reproduction
Exact command and workspace requirements:

## Root cause
Confirmed / suspected / unknown, with evidence.

## Fix
Cache invalidation / baseline correction / suppression narrowing /
scope correction / analyzer model correction.

## Regression
Positive fixture, negative fixture and CI guardrail.

## Owner and follow-up
Owner, tracking issue and review date.
```

Các trường chưa biết ghi UNKNOWN, không điền theo suy đoán. Nếu chưa có raw report, phải nói rõ đây là giới hạn bằng chứng.

## 27. CI guardrails để sự cố không tái diễn

### Guardrail cho cache

- Cache key phản ánh source/build/JDK/dependency/analyzer/rule/config inputs.
- Artifact được gắn provenance và hash.
- Analyzer task phụ thuộc đúng compile/extraction task.
- Có kiểm tra clean/full định kỳ.
- Incomplete/timeout không được biến thành PASS.

### Guardrail cho baseline

- Chỉ tạo từ scan COMPLETE với scope đã xác minh.
- Pin rule/profile/tool version và source snapshot.
- Review diff finding trước khi cập nhật.
- Không tự động hấp thụ toàn bộ finding mới.
- Kiểm positive control để baseline không che lỗi mới.

### Guardrail cho suppression

- Rule/finding/scope rõ.
- Reason, owner, approver và expiry/review date.
- Suppression rộng cần review.
- Thêm fixture chứng minh finding mới vẫn hiển thị.
- Định kỳ rà soát waiver đã hết hạn.

### Guardrail cho report

- Lưu raw report và filtered report riêng nếu công cụ hỗ trợ.
- Hiển thị raw/existing/suppressed/visible/gating counts.
- Ghi scan scope, completion và skipped modules.
- Ghi effective config và revision.
- Liên kết report với commit/job/artifact.

## 28. Bài tập tự kiểm tra

Với mỗi tình huống, hãy xác định **lớp có thể gây lỗi**, **bằng chứng cần thu** và **phép thử đối chứng**.

### Bài A — Finding biến mất nhưng source không đổi

Một SQL injection finding có ở run A, không có trên dashboard run B. Hãy nêu ít nhất năm nguyên nhân có thể.

### Bài B — Clean build khôi phục finding

Incremental build không báo NPE, clean build báo NPE trên cùng commit. Điều này gợi ý điều gì?

### Bài C — Raw finding vẫn tồn tại

Raw SARIF có finding nhưng PR summary ghi 0 new. Cần kiểm tra những lớp nào?

### Bài D — Cache key chỉ dùng branch

Vì sao cache key theo branch name không đủ an toàn?

### Bài E — JDK thay đổi

Source không đổi nhưng JDK/compiler đổi. Vì sao class output hoặc analyzer result có thể đổi?

### Bài F — Baseline từ scan partial

Baseline được tạo khi 4/12 module bị skip. Có thể dùng làm baseline full repository không?

### Bài G — Fingerprint quá rộng

Fingerprint chỉ gồm rule ID, file và method. Method có hai SQL sink độc lập. Rủi ro nào xảy ra?

### Bài H — Fingerprint chỉ dựa line number

Thêm comment làm line number đổi, finding bị xem là mới. Vì sao?

### Bài I — Suppression package-wide

Một suppression package-wide được tạo cho một FP. Sau đó có sink nguy hiểm mới trong class khác. Điều gì có thể xảy ra?

### Bài J — Rule disabled ở server

File config trong Git bật rule nhưng dashboard không có finding. Nên kiểm tra gì?

### Bài K — Analyzer database cũ

Database CodeQL được tạo ở commit A và query ở commit B. Khi nào kết quả có thể không phản ánh B?

### Bài L — Build output cache

Analyzer đọc class file cũ. Hash JAR giống run A nhưng source hiện tại khác. Cần provenance nào?

### Bài M — Baseline hấp thụ finding mới

Một finding mới có cùng method và rule với finding cũ, baseline matcher đánh dấu existing. Làm thế nào điều tra?

### Bài N — Suppression hết hạn

Một waiver accepted-risk hết hạn nhưng dashboard vẫn ẩn finding. Cần kiểm tra những gì?

### Bài O — Incomplete scan

Scanner timeout sau khi quét một phần module nhưng exit code 0. Gate nên xử lý ra sao?

### Bài P — Xóa toàn bộ cache

Vì sao xóa cache ngay từ đầu có thể làm mất bằng chứng cần cho root-cause analysis?

### Bài Q — Clean build khác clean analyzer database

Hai thao tác này kiểm tra hai lớp nào khác nhau?

### Bài R — False positive hay stale result?

Một finding không thể tái hiện sau khi clean scan, nhưng raw report cũ có path. Có đủ kết luận FP không?

### Bài S — Positive control bị baseline che

Fixture unsafe mới không xuất hiện ở PR vì baseline match. Cần thêm guardrail nào?

### Bài T — Điều tra local và CI khác nhau

Hãy liệt kê ít nhất tám dữ kiện cần so sánh để tái lập kết quả.

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | Build/analyzer cache stale, baseline, suppression, reporting filter, scope drift, incomplete scan, rule/config/version thay đổi. Kiểm raw report và completion trước. |
| **B** | Có thể incremental compiler/task dependency hoặc analyzer summary không invalidation đúng. So task log, artifact hash và fresh analysis. |
| **C** | Baseline matcher, fingerprint, suppression, changed-code filter, severity/gate policy và branch/PR identity. |
| **D** | Cùng branch name có nhiều commit, JDK, dependency, tool/rule/config khác nhau; key không phân biệt input ảnh hưởng kết quả. |
| **E** | Compiler/toolchain và class library có thể đổi bytecode, method resolution, language semantics và model của analyzer. |
| **F** | **Không.** Baseline partial không đại diện full scope; phải scan đầy đủ và review raw finding trước khi tạo baseline. |
| **G** | Hai sink có thể bị gộp; sửa một sink có thể làm matcher coi finding còn lại là existing hoặc biến mất sai. |
| **H** | Dòng chỉ là vị trí vật lý, dễ dịch khi thêm comment/refactor; fingerprint cần symbol/semantic location/flow phù hợp. |
| **I** | Suppression có thể che sink mới ở class khác. Thu hẹp scope và thêm positive control trong cùng package. |
| **J** | Effective server profile, CLI override, branch profile, disabled rule, scope, raw report và upload job. |
| **K** | Database chứa source/extraction của A; nếu source/build/dependency thay đổi ở B mà database không được cập nhật, query có thể chạy trên dữ liệu cũ. |
| **L** | Cần commit/source digest, build command, JDK, dependency/classpath, task/cache provenance, artifact hash và job tạo artifact. |
| **M** | So raw path/source/sink, finding identity, baseline revision, fingerprint algorithm và scope; tạo fixture cho hai sink để kiểm matcher. |
| **N** | Kiểm expiry enforcement, timezone, server-side state/cache, rule disposition và đồng bộ policy; lưu owner/approval. |
| **O** | **INCOMPLETE/FAIL**, không PASS dù exit code 0; kiểm completion metadata và fail gate khi module/rule bắt buộc chưa được phân tích. |
| **P** | Xóa cache làm mất cache key, producer, artifact cũ và khả năng tái hiện lỗi invalidation; lưu bằng chứng trước khi clean. |
| **Q** | Clean build kiểm build output/compiler state; clean analyzer database kiểm extraction/index/IR/summary cache. |
| **R** | **Chưa đủ.** Cần kiểm ground truth, source snapshot, rule/model/scope và điều kiện runtime; có thể stale result hoặc model khác nhau. |
| **S** | Positive control phải được kiểm trên raw findings trước baseline; thêm test xác nhận baseline không che finding mới và review baseline diff. |
| **T** | Commit/dirty state, JDK, build tool/command, dependencies/classpath, artifact hash, analyzer version, rule/config, scope/completion, cache key/producer, raw report, baseline và suppression. |

## 29. Checklist đóng sự cố

Trước khi đóng một ticket “finding biến mất”:

1. Đã xác nhận đúng source snapshot và working tree?
2. Đã xác định artifact/class files mà analyzer đọc?
3. Đã đối chiếu JDK, compiler, dependency và classpath?
4. Đã kiểm cache key, cache hit/producer và invalidation?
5. Đã kiểm analyzer database/extraction timestamp và source snapshot?
6. Đã xác nhận module/file/rule thực sự được phân tích?
7. Đã kiểm trạng thái COMPLETE/INCOMPLETE/timeout/skip?
8. Đã xem raw report trước baseline/suppression?
9. Đã xác minh baseline revision, scope và fingerprint match?
10. Đã kiểm suppression/waiver, owner, reason và expiry?
11. Đã tái chạy trên workspace sạch với input được pin?
12. Đã thay một yếu tố mỗi lần để khoanh vùng nguyên nhân?
13. Đã tạo positive control và negative control phù hợp?
14. Đã sửa guardrail/cache key/baseline/suppression ở đúng lớp?
15. Đã lưu log, report, manifest và artifact provenance?
16. Đã xác minh finding không còn trong raw analysis sau khi sửa code (nếu mục tiêu là sửa bug)?
17. Đã bảo đảm finding mới trong cùng scope vẫn được phát hiện?
18. Đã ghi root cause, owner và cách ngăn tái diễn?

**Ghi nhớ:** Cache giúp phân tích nhanh, baseline giúp quản lý nợ cũ và suppression giúp xử lý ngoại lệ; cả ba đều có thể làm kết quả khó hiểu nếu phạm vi hoặc identity không rõ. Khi finding biến mất, hãy kiểm tra theo chuỗi **source → build artifact → analyzer input → raw finding → baseline/suppression → dashboard/gate**. Chỉ đóng issue khi có bằng chứng cho biết finding **đã được sửa, không còn vi phạm theo rule, hoặc được quản lý bằng một ngoại lệ có phạm vi và thời hạn rõ ràng**; không coi một report rỗng hay một dashboard sạch là bằng chứng đầy đủ.
