# Phân tích nguyên nhân sai dương và bỏ sót

## 1. Vì sao kết quả quét SAST phải được kiểm chứng?

**SAST (Static Application Security Testing)** phân tích mã nguồn hoặc biểu diễn trung gian của chương trình mà không cần thực thi toàn bộ ứng dụng. Công cụ như **Semgrep** và **CodeQL** phát hiện những mẫu mã, cách gọi API hoặc đường truyền dữ liệu có thể dẫn tới lỗ hổng. Tuy nhiên, kết quả phụ thuộc vào **quy tắc, mô hình thư viện/framework, phạm vi mã, cấu hình phân tích và các giả định của công cụ**.

Một cảnh báo bảo mật chưa được xác minh không tự động đồng nghĩa có lỗ hổng có thể khai thác. Tương tự, báo cáo **không có cảnh báo** không chứng minh mã an toàn. Có hai dạng sai lệch trọng tâm:

- **Sai dương (*false positive*, FP):** công cụ báo có vấn đề bảo mật, nhưng khi đối chiếu với chính sách và ngữ cảnh thực tế, trường hợp đó không mắc loại lỗi đã được báo.
- **Bỏ sót (*false negative*, FN):** trường hợp có lỗi thuộc phạm vi mục tiêu nhưng công cụ không báo.

Trong chương **Kiểm chứng SAST** của module `DEVSECOPS_SAST_DAST`, người học cần biết đọc phát hiện, xác minh bằng mã nguồn và hành vi, xử lý cảnh báo sai, cải tiến độ phủ của Semgrep/CodeQL và phối hợp **DAST** (ví dụ OWASP ZAP) cùng các phép kiểm thử khác trong CI/CD.

**Mục tiêu học tập:** sau bài này, bạn có thể phân biệt FP với FN và các trạng thái chưa kết luận; phân tích nguyên nhân theo rule, luồng dữ liệu và cấu hình công cụ; thiết kế tập thử nghiệm dương/âm; đo chất lượng phát hiện một cách có giới hạn; lập phương án xử lý và kiểm tra hồi quy trước khi đưa rule vào quality gate.

## 2. Phân biệt kết quả công cụ và sự thật đã xác minh

### 2.1. Ma trận bốn trường hợp

Giả sử đã xác định rõ **loại lỗ hổng cần tìm**, cùng phạm vi mã cần đánh giá, và có kết luận độc lập từ chuyên gia hoặc kiểm thử đáng tin cậy:

| Thực tế đã xác minh | Công cụ **báo** lỗi | Công cụ **không báo** |
| --- | --- | --- |
| Có lỗi thuộc phạm vi quy tắc | **True positive (TP)** – phát hiện đúng | **False negative (FN)** – bỏ sót |
| Không có lỗi thuộc phạm vi quy tắc | **False positive (FP)** – báo nhầm | **True negative (TN)** – không báo, đúng |

**Chú ý quan trọng:** một dòng mã chưa được kiểm tra không thể tự động xem là TN. Một cảnh báo chưa đủ chứng cứ không nên vội gắn nhãn FP hoặc TP; hãy dùng trạng thái **needs investigation**. Việc xây dựng “sự thật” (*ground truth*) cần căn cứ vào loại lỗ hổng cụ thể, cấu hình, phiên bản mã và điều kiện vận hành.

### 2.2. Các khái niệm thường bị nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **False positive** | Rule báo một lỗi không tồn tại trong ngữ cảnh được xác minh | Báo SQL injection dù ứng dụng bind giá trị bằng parameter binding |
| **False negative** | Lỗi tồn tại nhưng không được rule/cấu hình phát hiện | Dữ liệu HTTP tới câu SQL ghép chuỗi qua helper nội bộ mà taint model chưa theo được |
| **Not applicable** | Một tiêu chí rủi ro không áp dụng trong phạm vi đã xác minh | Đoạn mã chỉ dùng ở test, không nằm trong artifact runtime của chính finding được đánh giá |
| **Accepted risk** | Lỗi/rủi ro có thật nhưng được chấp nhận có kiểm soát | Chấp nhận tạm thời do hạn chế nghiệp vụ, có owner, người duyệt và hạn xem lại |
| **Duplicate** | Hai cảnh báo mô tả cùng một nguyên nhân trên một đường mã | Hai rule báo cùng một đoạn SQL ghép chuỗi |
| **Tool failure / incomplete coverage** | Phép phân tích không chạy hoặc thiếu phạm vi nên không thể đánh giá | CodeQL không build được module Java, nhưng dashboard vẫn hiển thị “0 alerts” |

**Severity cao** là nhận định về mức độ ảnh hưởng tiềm năng, không phải bằng chứng độ chính xác. **Confidence cao** cũng không thay thế việc xác minh. Một finding có thể là TP nhưng tác động thấp vì tuyến khó tiếp cận; một FN có thể rất nghiêm trọng nếu liên quan đầu vào công khai và dữ liệu nhạy cảm.

## 3. Mô hình phát hiện SAST: source, propagation, sanitizer, sink

Để giải thích nguyên nhân FP/FN, cần hiểu công cụ đang tìm điều gì.

```mermaid
flowchart LR
    A["Source<br/>HTTP request, file, queue"] --> B["Propagation<br/>gán biến, tham số, helper"]
    B --> C{"Kiểm soát phù hợp<br/>với sink?"}
    C -->|"Không"| D["Sink nhạy cảm<br/>SQL, shell, file, HTTP client"]
    C -->|"Có"| E["Dữ liệu được dùng an toàn<br/>trong ngữ cảnh đã xét"]
    D --> F["Rule/data-flow có nhận diện đường đi?"]
    F -->|"Có"| G["Finding → xác minh thực tế"]
    F -->|"Không"| H["Nguy cơ false negative"]
    E -. "Nếu rule không hiểu sanitizer" .-> I["Nguy cơ false positive"]
```

| Thành phần | Ví dụ trong Java/Spring | Điều kiện dẫn tới sai lệch |
| --- | --- | --- |
| **Source** | `@RequestParam`, `@RequestBody`, webhook, message queue | Mô hình hóa mọi biến là input ngoài → FP; không nhận diện wrapper nhận input → FN |
| **Propagation** | DTO mapper, gọi Service, trả về từ helper | Tưởng dữ liệu vẫn đi qua một đường không khả thi → FP; không theo được nhiều tệp/hàm → FN |
| **Sanitizer/control** | SQL parameter binding, allowlist URL/tên cột, output encoding theo ngữ cảnh | Không biết sanitizer hợp lệ → FP; tin nhầm `trim()`/regex là sanitizer chung → FN |
| **Sink** | `EntityManager.createNativeQuery`, `Runtime.exec`, `Files.readString` | Xem mọi lệnh gọi là nguy hiểm → FP; không mô hình API wrapper hoặc overload → FN |
| **Framework/build** | Spring MVC, JPA, generated source, module Maven/Gradle | Sai giả định cấu hình hoặc thiếu code path → cả FP và FN |

Một hàm có tên `sanitize()` không tự động an toàn với mọi mục đích. Ví dụ **HTML encoding** dành cho HTML output, **parameter binding** dành cho giá trị truy vấn SQL, còn **kiểm tra quyền đối tượng** phải dựa vào danh tính và quan hệ nghiệp vụ; các kiểm soát này không thay thế cho nhau.

## 4. Vì sao xảy ra sai dương?

### 4.1. Rule theo cú pháp quá rộng

Một rule tìm mọi `createNativeQuery(...)` hoặc `Runtime.exec(...)` có thể báo nhiều nơi không có dữ liệu không tin cậy. Rule nhận diện **cách gọi nhạy cảm** là tín hiệu để review, chưa phải kết luận có thể khai thác. Nếu thông điệp nói “SQL injection đã xảy ra” thay vì “cần kiểm tra dữ liệu đến query”, nó dễ tạo ấn tượng sai.

### 4.2. Bỏ qua kiểm soát phù hợp

Ví dụ, dữ liệu từ người dùng được truyền đến query **dưới dạng parameter binding**. Nếu mô hình taint nhận biết source và API query nhưng bỏ qua `setParameter(...)`, kết quả có thể bị báo nhầm. Tương tự, một giá trị URL đã được chọn từ danh sách allowlist ở máy chủ có thể khác với URL tùy ý mà người dùng gửi.

### 4.3. Đường mã hoặc điều kiện thực thi không khả thi

Phân tích tĩnh có thể cố ý bảo thủ: gộp nhiều nhánh, nhiều kiểu runtime hoặc cách dispatch động để tránh bỏ sót. Nó có thể báo một đường dữ liệu không thể xảy ra đồng thời trong chạy thật. Ví dụ, Service đã từ chối một role trước khi gọi Repository, nhưng rule không mô hình hóa được điều kiện chặn đó. Cần chứng minh bằng luồng điều khiển và cấu hình thực tế; không tự mặc định mọi đường khó tái hiện đều là FP.

### 4.4. Hiểu thiếu kiến trúc và framework

- Tham số được lấy từ hằng nội bộ nhưng tên biến trông giống input client.
- Framework thực hiện escaping/binding ở API phù hợp mà rule chưa mô hình hóa.
- Hàm custom validator thực sự đảm bảo ràng buộc phù hợp, nhưng rule không biết đến nó.
- Công cụ báo một dependency/API ở mã thử nghiệm hoặc mã không được đóng gói vào bản triển khai đang đánh giá.
- Một sink giả được dùng trong unit test nhằm kiểm tra chính rule hoặc cơ chế phát hiện.

### 4.5. Cảnh báo trùng và kết quả đã lỗi thời

Hai rule có thể báo một nguyên nhân hoặc báo lại lỗi đã sửa vì kết quả gắn với commit cũ. Đây là vấn đề **deduplication/staleness**, cần phân loại chính xác trước khi đánh dấu FP: alert đúng tại commit cũ vẫn có thể là TP lịch sử. Luôn đối chiếu **commit, vị trí code, cấu hình scanner và thời điểm build**.

## 5. Vì sao công cụ bỏ sót?

### 5.1. Ngôn ngữ, thư mục hoặc module chưa được quét

Một monorepo có Java và TypeScript nhưng chỉ chạy bộ rule Java; một thư mục `backend/` bị đưa vào `exclude`; hoặc CodeQL xây database không bao gồm một module Maven/Gradle. Khi đó, không có finding ở module bị thiếu là **coverage gap**, chưa đủ cơ sở nói rule không phát hiện đúng.

### 5.2. Source/sink không được định nghĩa

Ví dụ dữ liệu HTTP được nhận qua wrapper `RequestContext.userInput()`, nhưng rule chỉ xem `HttpServletRequest.getParameter(...)` là source. Hoặc code gọi hàm `DbHelper.rawSql(...)` thay vì `EntityManager.createNativeQuery(...)`, khiến sink không được nhận diện. Cần xây hoặc cập nhật model cho abstraction nội bộ sau khi hiểu semantics thật.

### 5.3. Giới hạn theo dấu dữ liệu

Một rule chỉ so khớp trong cùng biểu thức không thấy giá trị được gán vào biến rồi truyền qua Controller → Service → Repository. Khả năng theo dõi liên phương thức/liên tệp, alias, collection, interface dispatch và reflection phụ thuộc công cụ, rule, ngôn ngữ và chế độ phân tích. Với CodeQL, chất lượng database/build và thư viện truy vấn ảnh hưởng kết quả; với Semgrep, phạm vi phân tích taint khác nhau theo khả năng của cấu hình/ấn bản được dùng.

### 5.4. Mô hình sanitizer quá rộng

Nếu rule coi `trim()`, `replace()` hoặc regex bất kỳ là “đã làm sạch”, nó có thể **ngắt nhầm** đường source → sink. Một chuỗi đã xóa dấu nháy vẫn có thể gây lỗi theo loại truy vấn hoặc encoding; kể cả một validator đúng về định dạng vẫn có thể không liên quan tới authorization. Tương tự, một hàm chỉ bảo vệ HTML không được dùng như sanitizer SQL.

### 5.5. Bộ quy tắc không bao trùm loại lỗi

SAST dựa trên rule/query sẽ không tự phát hiện mọi lỗ hổng. **BOLA/IDOR**, thao tác liên tenant, điều kiện nghiệp vụ, trạng thái đa bước và các lỗi đòi hỏi dữ liệu runtime thường cần API/integration test theo quyền. Nếu ruleset chỉ có rule SQL injection mà ứng dụng chứa lỗi phân quyền, kết quả 0 findings là **thiếu coverage theo risk**, không phải FP hay TP.

### 5.6. Cấu hình làm mất tín hiệu

- Rule đúng bị tắt, severity bị lọc, suppression/comment suppression quá rộng.
- Quét sai nhánh hoặc commit khác với bản triển khai.
- Phân tích không hoàn tất do timeout, lỗi extractor/build hoặc memory limit nhưng pipeline vẫn gắn nhãn pass.
- Đường source/sink đi qua generated code, library hoặc phần mã ngoài phạm vi mà không có mô hình thay thế.
- Tập rule được nâng/hạ phiên bản khiến hành vi khác trước nhưng chưa cập nhật expected results.

Khi phát hiện FN, hãy xác định **công cụ không nhìn thấy mã**, **rule không có mục tiêu**, hay **rule có mục tiêu nhưng bỏ lỡ đường dữ liệu**. Ba nguyên nhân này có cách khắc phục rất khác nhau.

## 6. Ví dụ 1: sai dương khi đọc mã SQL an toàn

Xét một repository Spring/JPA:

```java
@Repository
class StudentRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    List<Student> findByEmail(String email) {
        return entityManager
            .createNativeQuery(
                "SELECT * FROM students WHERE email = ?1",
                Student.class)
            .setParameter(1, email)
            .getResultList();
    }
}
```

Nếu một rule báo **SQL injection chỉ vì có `createNativeQuery` và tham số `email` đến từ request**, đây là ứng viên FP. Giá trị `email` được đưa vào query bằng **parameter binding**, giúp phân biệt dữ liệu với cấu trúc SQL trong cách sử dụng API này.

Để xác minh:

1. Đọc đầy đủ chuỗi lời gọi `createNativeQuery(...).setParameter(...)` và nơi xây câu query.
2. Kiểm tra **mọi giá trị có thể điều khiển cấu trúc SQL**: ví dụ tên cột, tên bảng hoặc mảnh `ORDER BY` lấy từ client vẫn có thể nguy hiểm nếu được nối trực tiếp.
3. Xác nhận giá trị từ Controller/Service thực sự đi tới **placeholder**, không bị ghép ở lớp wrapper trước đó.
4. Kiểm tra cách query được thực thi trong framework/driver đang dùng; dùng test tích hợp nếu cần.
5. Chỉ đánh dấu **FP cho loại lỗi SQL injection tại luồng cụ thể** khi có đủ chứng cứ. Điều này không chứng minh endpoint đã đúng authorization hoặc không có lỗi khác.

### 6.1. Phản ví dụ gần giống nhưng có rủi ro thật

```java
String sql = "SELECT * FROM students WHERE email = '" + email + "'";
return entityManager.createNativeQuery(sql, Student.class)
                    .getResultList();
```

Ở đây, giá trị được ghép vào **cú pháp** câu SQL. `trim()` hoặc giới hạn độ dài không sửa nguyên nhân. Biện pháp phù hợp là parameter binding; nếu cần xây cấu trúc SQL động, hãy dùng allowlist cho các trường/ký hiệu hợp lệ từ phía server.

Điểm cần nhớ: cùng tên API có thể xuất hiện trong cả trường hợp an toàn và nguy hiểm. **Ngữ cảnh source → transformation → sink** mới quyết định cách triage.

## 7. Ví dụ 2: bỏ sót luồng nguy hiểm qua nhiều lớp Spring

Giả sử code sau nằm ở **ba tệp khác nhau** trong dự án thực hành:

```java
// Controller
@RestController
class SearchController {
    private final SearchService service;

    SearchController(SearchService service) {
        this.service = service;
    }

    @GetMapping("/api/search")
    List<?> search(@RequestParam String q) {
        return service.find(q);
    }
}

// Service
@Service
class SearchService {
    private final RawSearchStore store;

    SearchService(RawSearchStore store) {
        this.store = store;
    }

    List<?> find(String q) {
        String keyword = q.trim();  // Không phải SQL sanitizer
        return store.lookup(keyword);
    }
}

// Repository-like wrapper
@Repository
class RawSearchStore {
    @PersistenceContext
    private EntityManager em;

    List<?> lookup(String keyword) {
        String statement =
            "SELECT * FROM materials WHERE title = '" + keyword + "'";
        return em.createNativeQuery(statement).getResultList();
    }
}
```

Một rule cú pháp chỉ tìm biểu thức trực tiếp `createNativeQuery($A + $B)` sẽ **bỏ sót** đoạn trên: phép ghép chuỗi nằm ở lệnh gán `statement`, còn sink nhận một biến. Một taint rule chỉ xét trong một phương thức cũng có thể không theo được source ở Controller sang Repository. Một query SQL injection có khả năng phân tích liên phương thức **có thể** bắt được đường này, nhưng chỉ khi cấu hình, mô hình và database phân tích hỗ trợ những API đó.

Đường dữ liệu để so với phát hiện của công cụ:

```text
SearchController.search(q)              [SOURCE: HTTP @RequestParam]
  └─ SearchService.find(q)               [truyền tham số]
      └─ keyword = q.trim()              [biến đổi nhưng vẫn không tin cậy]
          └─ RawSearchStore.lookup(keyword)
              └─ statement = prefix + keyword + suffix
                  └─ em.createNativeQuery(statement) [SINK]
```

### 7.1. Khoanh vùng nguyên nhân FN

- **Rule không có logic data flow:** bổ sung rule truy vết hoặc query phù hợp; cân nhắc rule cú pháp ở điểm ghép SQL để hỗ trợ rà soát.
- **Source chưa được nhận diện:** kiểm tra `@RequestParam` hoặc wrapper của framework trong model.
- **Sink chưa được nhận diện:** kiểm tra overload `createNativeQuery` và những wrapper DB nội bộ.
- **Không theo được phương thức/tệp:** xem khả năng phân tích liên tệp và giới hạn tool version/config; thêm kiểm thử khi static analysis chưa phủ được.
- **Mã không nằm trong scan:** sửa phạm vi quét, build và indexing trước khi chỉnh rule.
- **Có suppression nhầm:** gỡ suppression quá rộng, bổ sung lý do và kiểm tra case tái hiện.

Không nên mặc định FN được giải quyết chỉ bằng cách tăng severity hoặc bật mọi quy tắc; cần sửa đúng **điểm gãy của đường phát hiện**.

## 8. Quy trình triage đáng tin cậy cho sai dương

| Bước | Hành động | Bằng chứng cần có |
| --- | --- | --- |
| 1. Đóng băng ngữ cảnh | Ghi commit, scanner/rule version, build target, đường dẫn và finding ID | Có thể tái tạo cùng kết quả |
| 2. Hiểu giả thuyết | Đọc message, rule/query, CWE, source/sink và assumptions | Biết công cụ muốn chứng minh điều gì |
| 3. Theo dấu mã | Mở lời gọi, biến trung gian, nhánh, kiểm soát và cách xây sink | Code path cụ thể, không chỉ dòng bị đánh dấu |
| 4. Kiểm tra môi trường | Module có build/deploy không, route/role có tới được không? | Phạm vi đã xác minh |
| 5. Kiểm tra phòng vệ | Parameter binding, allowlist, kiểm tra quyền, parser an toàn hoặc cách dùng API | Lý do kỹ thuật loại bỏ nguy cơ |
| 6. Kết luận có điều kiện | TP / FP / duplicate / not applicable / needs investigation | Phân loại và lý do, người duyệt |
| 7. Duy trì kết quả | Ghi test cho rule hoặc regression test cho code | Không tái tạo cùng cảnh báo sai khi nâng rule |

### 8.1. Khi nào không được vội gắn FP?

- Chỉ vì không thể tái hiện lỗ hổng bằng một payload DAST duy nhất.
- Chỉ vì input được validate độ dài hoặc định dạng.
- Chỉ vì function có tên `sanitize` hoặc dữ liệu đã được escape ở một ngữ cảnh khác.
- Chỉ vì đoạn code thuộc hệ thống “nội bộ”; nguồn dữ liệu vẫn có thể đến từ tenant khác, queue hoặc người dùng có quyền thấp.
- Chỉ vì finding có severity thấp, thuộc mã cũ hoặc nhóm chưa có thời gian sửa.

Nếu nguy cơ có thật nhưng khó khai thác, cần mô tả **mức độ ảnh hưởng và điều kiện khai thác**. Nếu tổ chức quyết định chấp nhận, dùng trạng thái **risk accepted** với người phê duyệt và thời hạn; không đánh dấu FP để làm sạch dashboard.

### 8.2. Mẫu ghi nhận một FP

```yaml
finding_id: "SAST-QUERY-014"
classification: "false_positive"
commit: "example-commit-under-review"
tool: "static-scanner"
rule_id: "java.sql-injection"
code_location: "StudentRepository.findByEmail"
claim: "user-controlled data reaches SQL execution"
evidence:
  query: "SELECT ... WHERE email = ?1"
  binding: "setParameter(1, email)"
  reviewed_path: "Controller -> Service -> Repository"
reason: "Data value is bound as query parameter; no SQL structure from input"
reviewer: "security-reviewer"
reviewed_at: "YYYY-MM-DD"
revisit_when: "query construction or framework binding changes"
```

Đây là **mẫu minh họa**, không phải bản ghi finding có thật. Không lưu giá trị token, dữ liệu cá nhân hoặc thông tin sản xuất nhạy cảm trong báo cáo; các đường dẫn và đoạn SQL nên được khử nhạy cảm theo chính sách.

## 9. Quy trình tìm và xác minh bỏ sót

Tìm FN khó hơn FP vì **không có alert để bắt đầu**. Cần chủ động xác định những lỗi đã biết, luồng có nguy cơ cao hoặc thay đổi mà rule đáng ra phải phát hiện.

### 9.1. Tạo các ca kiểm thử có chủ đích

1. Chọn một **hạng mục rủi ro** rõ: SQL injection, command injection, SSRF, path traversal, XSS hay một quy tắc cấu hình cụ thể.
2. Tạo **ca dương** (*positive case*) chứa mã cố ý có lỗi trong một repository thực hành cô lập, không triển khai cho người dùng thật.
3. Tạo **ca âm** (*negative case*) gần giống về cú pháp nhưng có kiểm soát phù hợp; ví dụ ghép SQL nguy hiểm so với parameter binding.
4. Chạy đúng phiên bản tool, ruleset, chế độ build và phạm vi dự định dùng trong CI.
5. So sánh các vị trí đã gắn nhãn với những vị trí được báo; kiểm tra những lỗi đã gắn nhãn nhưng không được cảnh báo.
6. Cải thiện rule/model/cấu hình, bổ sung test cho từng ca bỏ sót và chạy lại cả ca dương lẫn âm.

Test phải bao gồm biến thể **cùng phương thức, khác phương thức, qua interface/wrapper, nullable, branch, collections, DTO mapper và phương thức thư viện** theo nhu cầu của ngôn ngữ. Không nên xem một mẫu duy nhất là bằng chứng scanner phủ toàn bộ rủi ro.

### 9.2. Đối chiếu với kiểm thử hành vi

**DAST** hoặc kiểm thử tích hợp/API có thể cung cấp bằng chứng về một lỗi đang chạy mà SAST không phát hiện. Với module `DEVSECOPS_SAST_DAST`, có thể dùng ZAP trên môi trường staging **đã được phê duyệt**, với tài khoản/dữ liệu mẫu và phạm vi mục tiêu xác định.

Ví dụ: test API với học viên A và B cho thấy A có thể đọc bản ghi điểm của B. Nếu SAST không báo lỗi ủy quyền, đây là **lỗ hổng bảo mật được test xác nhận**, nhưng chỉ gọi là FN của một **quy tắc cụ thể** khi quy tắc đó được thiết kế để phát hiện loại lỗi này trong đúng phạm vi. Nếu rule SAST không hỗ trợ logic quyền theo bản ghi, hãy ghi **coverage gap / cần security test bổ sung**, không gán nhãn sai cho một rule chỉ dò SQL injection.

Ngược lại, ZAP không thấy gì **không chứng minh SAST sai**: crawler có thể chưa xác thực, thiếu role, không đi qua nhánh mã hoặc không kích hoạt điều kiện lỗi. SAST và DAST có độ phủ khác nhau; phải truy vết giữa nguồn, sink, phiên bản triển khai và test case trước khi kết luận.

## 10. Thiết kế test cho quy tắc Semgrep

Ví dụ rule **dựa trên cú pháp** muốn đánh dấu biểu thức ghép chuỗi đưa trực tiếp vào `createNativeQuery`:

```yaml
# rules/java-inline-sql.yml
rules:
  - id: java.inline-sql-concat
    languages: [java]
    severity: WARNING
    message: "Review dynamic SQL concatenation for untrusted input."
    metadata:
      category: security
      cwe: "CWE-89"
    pattern: $EM.createNativeQuery($A + $B)
```

Ví dụ mẫu test minh họa cú pháp:

```java
class QueryExamples {
    void unsafe(EntityManager em, String name) {
        // ruleid: java.inline-sql-concat
        em.createNativeQuery("SELECT * FROM students WHERE name = '" + name + "'");
    }

    void bound(EntityManager em, String name) {
        // ok: java.inline-sql-concat
        em.createNativeQuery("SELECT * FROM students WHERE name = ?1")
          .setParameter(1, name);
    }

    void indirect(EntityManager em, String name) {
        String query = "SELECT * FROM students WHERE name = '" + name + "'";
        // HẠN CHẾ CÓ CHỦ ĐÍCH: rule inline có thể bỏ sót trường hợp này.
        em.createNativeQuery(query);
    }
}
```

Đây là một rule hẹp có mục đích minh họa. Nó không mô hình hóa đường source → sink, không đánh giá tính tin cậy của `name` và **có thể báo cả phép ghép các hằng**, nên không nên triển khai như quy tắc xác nhận lỗi hoàn chỉnh. Cần chạy bộ test rule trên CLI/version thực tế, thêm ca dương/âm rồi mở rộng thành taint analysis hoặc dùng query/data-flow phù hợp. Với những API overloaded, cần test thêm biến thể đối số và method chaining.

Ví dụ chạy thử khi đã cài Semgrep và có các tệp trong bộ test độc lập:

```bash
# Dùng các file rules/test trong kho thực hành.
semgrep scan --config rules/java-inline-sql.yml --json .

# Semgrep CLI có cơ chế test rule; đối chiếu cú pháp lệnh
# với phiên bản cài đặt, chẳng hạn:
semgrep test --config rules/
```

Không tự động coi **test rule pass** là chứng nhận scanner không có FN ngoài tập mẫu. Test chỉ đánh giá những tình huống đã được thiết kế. Đặt tên rule, mô tả và mức confidence phù hợp với khả năng phát hiện thật.

### 10.1. Khi chuyển sang taint rule

Xác định riêng:

- **Source:** các giá trị HTTP request, file upload, webhook hoặc queue thực sự không tin cậy.
- **Sink:** lời gọi SQL không bind, thực thi lệnh, file path, HTTP client hoặc DOM sink tùy lỗ hổng.
- **Propagation:** gán biến, getter, mapper, helper, service và repository mà chế độ công cụ có thể xử lý.
- **Sanitizer:** kiểm soát **phù hợp ngữ cảnh sink** và chính xác về điều kiện áp dụng.
- **Test:** ít nhất một ca dương có đường nhiều lớp, một ca âm có binding/allowlist và một ca chống ngắt taint nhầm.

Không khai báo `String.trim()`, `toLowerCase()` hay validator chung là sanitizer của mọi nguồn dữ liệu. Khi sử dụng taint mode Semgrep, khả năng truy vết liên tệp và thư viện tùy cấu hình/phiên bản; hãy xác minh bằng chính test và kết quả trên repo mục tiêu.

## 11. Kiểm tra giới hạn CodeQL trước khi kết luận FN

CodeQL phân tích dữ liệu trích xuất vào **CodeQL database** cho ngôn ngữ được hỗ trợ. Đối với Java/Spring, kết quả còn phụ thuộc build Maven/Gradle, source roots, generated code và query suite đang chạy. Một báo cáo không có đường dữ liệu chỉ có ý nghĩa nếu mã và đường rủi ro tương ứng **nằm trong phạm vi phân tích**.

| Điểm kiểm tra | Triệu chứng | Hành động |
| --- | --- | --- |
| Database/extractor | Thiếu module, generated source hoặc annotation processing cần thiết | Kiểm tra log build/extraction và danh mục mã được đưa vào database |
| Query suite | Không bật query cho loại lỗi cần tìm | Chọn suite/query có mục tiêu, ghi phiên bản và thử bằng case dương |
| Source model | Wrapper nhận input HTTP không được nhận diện | Bổ sung/điều chỉnh model nguồn theo API thực tế |
| Sink model | Wrapper database/HTTP client tự viết không được nhận diện | Thêm sink phù hợp, test với đường dữ liệu đã gắn nhãn |
| Library/framework model | Data flow dừng qua ORM/helper/mapper | Kiểm tra semantics, khả năng mở rộng mô hình và giới hạn công cụ |
| Sanitizer/barrier | Dữ liệu bị coi là đã an toàn quá sớm | Xác minh ràng buộc của sanitizer, điều kiện và đường đi từng nhánh |
| Kết quả hiển thị | SARIF/upload bị lọc hoặc suppression | Đối chiếu đầu ra phân tích gốc với dashboard; kiểm tra cấu hình loại trừ |

Các truy vấn security mặc định và mở rộng cung cấp mức độ bao phủ khác nhau; thêm query pack có thể tăng số finding và yêu cầu triage. **Không sửa một FN đã xác minh bằng cách tắt bớt rule hoặc gắn cứng ngoại lệ**. Cần điều chỉnh model, rule hoặc thêm kiểm thử bổ sung để khôi phục phát hiện.

## 12. Đo chất lượng phát hiện bằng tập dữ liệu có nhãn

Khi nhóm có tập ca đã xác minh độc lập, có thể dùng các chỉ số sau:

\[
\text{Precision} = \frac{TP}{TP+FP}
\qquad
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{Specificity} = \frac{TN}{TN+FP}
\qquad
\text{F1} = \frac{2 \times \text{Precision} \times \text{Recall}}{\text{Precision}+\text{Recall}}
\]

**Ví dụ giả định:** kiểm thử một rule trên 20 ca đã gắn nhãn độc lập:

| Sự thật trong tập thử | Báo | Không báo | Tổng |
| --- | ---: | ---: | ---: |
| Có lỗi | TP = 7 | FN = 2 | 9 |
| Không lỗi | FP = 3 | TN = 8 | 11 |
| **Tổng** | 10 | 10 | 20 |

Từ đó:

- **Precision = 7 / (7 + 3) = 70%**: trong 10 cảnh báo, 7 cảnh báo đúng theo nhãn.
- **Recall = 7 / (7 + 2) ≈ 77,8%**: công cụ tìm được 7 trong 9 ca lỗi đã gắn nhãn.
- **Specificity = 8 / (8 + 3) ≈ 72,7%**: công cụ không báo ở 8 trong 11 ca an toàn.
- **F1 ≈ 73,7%** là trung bình điều hòa của precision và recall cho tập thử này.

Những số này **không phải hiệu năng đo được của Semgrep hoặc CodeQL**, chỉ là phép tính mẫu. Một tập thử vài chục ca có thể không đại diện cho mã production, framework, độ phức tạp, phân bố loại lỗ hổng hoặc tỉ lệ thực tế của lỗi. Nếu tập nhãn chưa xác minh đủ các trường hợp **không báo**, không thể tính recall hoặc TN đáng tin.

### 12.1. Những chỉ số vận hành bổ trợ

| Chỉ số | Cách đo | Dùng để quyết định |
| --- | --- | --- |
| **Validation rate** | Finding đã triage / finding cần triage | Nhóm có đủ năng lực đánh giá đầu ra không? |
| **FP rate theo rule** | FP đã xác minh / finding đã được xác minh của rule | Rule nào gây nhiễu cần chỉnh mô hình? |
| **Missed-case count** | Ca dương có ground truth nhưng rule không báo | Cần sửa source/sink/coverage nào? |
| **Language/module coverage** | Module được phân tích thành công / module thuộc phạm vi | Có lỗi build/exclude khiến kết quả không đầy đủ? |
| **Time to triage** | Thời gian từ alert đến quyết định có bằng chứng | Rule có gây chậm PR/khắc phục không? |
| **Regression stability** | Số ca test vẫn đúng qua các lần nâng rule/tool | Nâng cấp có tạo FP hoặc FN mới không? |

Không tối ưu duy nhất precision bằng cách tắt mọi rule khó xác minh: cách đó có thể khiến recall và khả năng phát hiện rủi ro cao giảm mạnh. Chọn điểm cân bằng theo mức nguy hiểm, chi phí điều tra và yêu cầu sản phẩm.

## 13. Kết hợp SAST, DAST và kiểm thử thủ công khi xác minh

| Loại vấn đề | SAST hỗ trợ | DAST/test hành vi hỗ trợ | Không nên kết luận |
| --- | --- | --- | --- |
| SQL injection | Theo đường input → query, kiểm tra binding | Test tích hợp trên dữ liệu mẫu, quan sát lỗi và kết quả truy vấn trong staging | Không thấy phản hồi lỗi SQL nghĩa là không có injection |
| XSS | Tìm dữ liệu đến HTML/DOM sink | Xem dữ liệu được render trong đúng ngữ cảnh | `HttpOnly` loại bỏ hoàn toàn nguy cơ XSS |
| SSRF | Theo URL không tin cậy đến HTTP client | Test tới đích kiểm soát trong môi trường được phép | Không truy cập được dịch vụ ngoài nghĩa là luồng mã an toàn |
| BOLA/IDOR | Rà nơi thiếu kiểm tra quyền, nguồn danh tính | Dùng tài khoản A/B, kiểm tra đối tượng của nhau | Có đăng nhập là đã phân quyền đúng |
| Command injection | Tìm dữ liệu đến shell/process API | Test với input mẫu an toàn và quan sát xử lý | Chuỗi không chứa metacharacter trong một test là bảo đảm an toàn |
| Worker/queue | Phân tích consumer, parser, sink | Integration test sự kiện mẫu hoặc kiểm thử hệ thống | ZAP spider phủ được code không có HTTP endpoint |

**Kiểm thử runtime chỉ thực hiện trên mục tiêu được cấp phép**, ưu tiên staging, dữ liệu tổng hợp và tài khoản thử nghiệm. Nếu cần kết quả HTTP để xác minh, lưu request/response đã ẩn token và dữ liệu nhạy cảm; một phép thử không thành công chưa đủ để phân loại FP nếu không chứng minh được đường chạy và điều kiện.

## 14. Xử lý FP/FN trong CI/CD và quản trị ngoại lệ

### 14.1. Quy trình phản hồi theo từng loại

```mermaid
flowchart TD
    A["SAST scan trên commit xác định"] --> B{"Quét đủ scope và thành công?"}
    B -->|"Không"| C["Coverage incomplete → sửa cấu hình/build"]
    B -->|"Có"| D["Triaging finding mới và test hồi quy"]
    D --> E{"Có bằng chứng lỗ hổng?"}
    E -->|"Có"| F["TP → sửa code, test lại"]
    E -->|"Không"| G["FP/duplicate/not applicable → ghi lý do"]
    E -->|"Chưa đủ"| H["Needs investigation → phân công bổ sung bằng chứng"]
    D --> I["Đối chiếu ca dương đã gắn nhãn"]
    I --> J{"Có ca dương bị bỏ sót?"}
    J -->|"Có"| K["FN → sửa rule/model/coverage, thêm test"]
    J -->|"Không"| L["Theo dõi coverage và nâng cấp"]
```

### 14.2. Nguyên tắc triển khai quality gate

| Giai đoạn | Hành động | Mục tiêu |
| --- | --- | --- |
| **Trước khi bật gate** | Chạy baseline, xác minh mẫu finding, test FP/FN trên tập có nhãn | Biết rủi ro và chi phí nhiễu |
| **Pull request** | Quét rule phù hợp ngôn ngữ/framework; ưu tiên lỗi mới có độ tin cậy cao | Phản hồi nhanh và khả năng sửa sớm |
| **Build chính / theo lịch** | Quét bộ rule rộng hơn, rà coverage, phát hiện thay đổi kết quả sau nâng version | Tìm khoảng trống và nợ bảo mật |
| **Sau chỉnh rule** | Chạy test rule dương/âm và quét lại những module đại diện | Tránh giải quyết FP bằng cách tạo FN mới |
| **Sau sửa lỗi mã** | Unit/integration/security test và SAST/DAST theo ngữ cảnh | Xác nhận nguyên nhân đã được khắc phục |

Khi một finding được xác minh là FP, trước tiên ưu tiên **chỉnh đúng rule/model hoặc logic phân loại**. Nếu cần suppression, giới hạn theo finding/đường code cụ thể, ghi lý do, người duyệt và thời hạn kiểm tra lại. Suppression toàn thư mục hoặc toàn rule có thể giấu FN thực tế. Với rủi ro có thật được chấp nhận, dùng quy trình **risk acceptance** riêng.

Khi phát hiện FN, tạo **regression test không bị scanner bắt** trước khi sửa, sau đó kiểm tra rằng phiên bản rule mới bắt được case đó **và không báo nhầm các ca an toàn**. Nếu FN do build hoặc phạm vi quét, pipeline phải có trạng thái **scan incomplete/failed** để nhóm nhìn thấy, không gộp vào “zero findings”.

### 14.3. Thông tin tối thiểu của một phiếu cải tiến rule

```yaml
case_id: "SAST-RULE-IMPROVEMENT-027"
scanner: "semgrep-or-codeql"
language: "java"
rule_or_query_id: "example-rule-id"
tool_version: "record-actual-version"
ruleset_version: "record-actual-version"
commit: "commit-under-test"
classification: "false_negative"
expected:
  vulnerability: "SQL injection via request input"
  source: "SearchController.search(q)"
  sink: "EntityManager.createNativeQuery(statement)"
observed: "No finding in analyzed module"
root_cause: "Rule only matched direct string concatenation at sink"
fix:
  action: "Add data-flow coverage or supplementary rule"
  regression_tests: ["cross-method-positive", "parameter-bound-negative"]
owner: "security-tooling-team"
retest: "pending"
```

Các trường trên là ví dụ; đối với FP, thay `classification`, `observed` và `root_cause` bằng chứng cứ phù hợp. Không ghi dữ liệu cá nhân, cookie, secret hay payload sản xuất chưa khử nhạy cảm vào phiếu.

## 15. Bài thực hành tổng hợp: điều tra hai kết quả trái ngược

**Bối cảnh:** một ứng dụng Java/Spring quản lý bài nộp đang chạy Semgrep cho PR và CodeQL ở build chính. Trên staging, nhóm có quyền chạy API test với hai tài khoản học viên mẫu và database riêng. Bản build gồm Controller, Service và Repository.

**Tình huống A:** scanner cảnh báo SQL injection tại một `createNativeQuery(...)`, nhưng code dùng placeholder `?1` và `setParameter(1, input)`.

**Tình huống B:** chức năng tìm kiếm dùng `@RequestParam q`, gọi helper `SqlFragmentMaker.compose(q)`, sau đó đưa chuỗi vào `createNativeQuery(statement)`. Không scanner nào báo.

Hãy lập bảng điều tra:

| Nội dung | Tình huống A | Tình huống B |
| --- | --- | --- |
| Nhận định ban đầu | **Nghi FP**, cần kiểm tra cách query được tạo đầy đủ | **Nghi FN**, cần chứng minh có đường dữ liệu không tin cậy đến câu SQL |
| Cần đọc | Toàn bộ query, biến thay thế, wrapper trước khi bind | Controller, Service, helper, SQL string và sink |
| Bằng chứng quyết định | Mọi giá trị ngoài đều được bind đúng; không ghép cấu trúc SQL từ input | Input client tạo mảnh cú pháp SQL; không có kiểm soát phù hợp |
| Nguyên nhân rule có thể có | Chỉ dò API call, không hiểu parameter binding | Không mô hình hóa `SqlFragmentMaker` hoặc không theo được nhiều hàm |
| Hành động mã | Nếu xác minh an toàn, không cần đổi query chỉ để dập alert | Sửa bằng parameter binding/allowlist đúng ngữ cảnh |
| Hành động scanner | Cải thiện sanitizer/sink model, test âm, ghi FP có lý do | Thêm source/sink/propagation, test dương và quét lại |
| Kiểm thử bổ sung | Test input đặc biệt hợp lệ để xác nhận query trả đúng | Test input đặc biệt hợp lệ, đối chiếu trước/sau sửa và quyền truy cập |

### Câu hỏi tự đánh giá

1. Nếu không có alert nhưng ứng dụng có lỗi phân quyền được test A/B xác nhận, đó có luôn là FN của rule SQL injection? **Không.** Chỉ gọi FN nếu có rule/kiểm tra dự kiến phát hiện chính loại lỗi đó trong phạm vi; nếu không là khoảng trống coverage.
2. Nếu một finding chỉ xuất hiện ở commit cũ và đã sửa ở commit mới, có nên gọi FP? **Không.** Cần phân biệt finding đúng theo thời điểm, tình trạng đã sửa và dữ liệu quét đã cũ.
3. Nếu scanner bỏ qua `generated/**` và lỗi nằm trong tệp sinh ra được đóng gói, nên sửa rule trước hay kiểm tra scope? **Kiểm tra phạm vi và cơ chế sinh/đóng gói trước**, rồi đánh giá liệu mã cần phân tích hoặc có model thay thế.
4. Nếu tăng độ phủ khiến số cảnh báo sai tăng, có nên tắt mọi rule mới? **Không.** Đánh giá rủi ro, precision/recall trên tập có nhãn, ưu tiên nhóm rule giá trị cao và cải tiến model.
5. Nếu Semgrep/CodeQL không tìm thấy lỗi qua wrapper, có thể kiểm chứng bằng ZAP không? **Có thể**, nếu lỗi có biểu hiện ở HTTP, đạt điều kiện, được phép kiểm thử; các luồng worker không HTTP cần test tương ứng.

## 16. Checklist trước khi công bố kết luận kiểm chứng SAST

- [ ] Đã xác định **loại lỗ hổng** rule đang tìm và phạm vi được kỳ vọng.
- [ ] Có commit, module, ngôn ngữ, framework, version tool/ruleset và log quét thành công.
- [ ] Mã, source, sink, phép biến đổi và kiểm soát được đọc trong ngữ cảnh; không chỉ đọc một dòng alert.
- [ ] Một ca không có alert không bị gắn nhầm TN nếu chưa có ground truth.
- [ ] FP có chứng cứ kỹ thuật (API an toàn, binding/allowlist phù hợp, path không khả thi...) và người xác minh.
- [ ] FN có ca dương tái hiện được và đã xác định nguyên nhân: thiếu scope, source, sink, propagation, sanitizer sai hoặc rule không hỗ trợ.
- [ ] Đã thử các biến thể source–sink qua helper, DTO, nhiều phương thức và thư viện liên quan.
- [ ] Rule mới/chỉnh sửa có test dương/âm; các suppression và ngoại lệ có lý do và thời hạn.
- [ ] Chỉ số precision/recall được tính trên tập có nhãn và nêu rõ tính đại diện/giới hạn.
- [ ] DAST/API/integration test dùng staging, tài khoản thử nghiệm và mục tiêu có quyền kiểm thử; không lộ dữ liệu nhạy cảm trong bằng chứng.
- [ ] CI/CD phân biệt “scan complete, 0 findings” với “scan incomplete/failed”.
- [ ] Sau sửa, kiểm tra lại cả lỗi mã lẫn hành vi rule để không sinh FN/FP mới.

**Điểm mấu chốt:** Phân tích nguyên nhân sai dương và bỏ sót đòi hỏi hiểu **giả thuyết phát hiện** của rule và **đường đi thực tế của dữ liệu**. Sai dương thường gắn với rule quá rộng, thiếu hiểu biết về kiểm soát hoặc điều kiện chạy; bỏ sót thường gắn với thiếu phạm vi, model chưa đủ và giới hạn truy vết. Semgrep/CodeQL mang lại tín hiệu tĩnh; các ca kiểm thử có nhãn, review mã và DAST/API test phù hợp giúp biến tín hiệu đó thành kết luận có bằng chứng và nâng dần chất lượng kiểm tra trong CI/CD.
