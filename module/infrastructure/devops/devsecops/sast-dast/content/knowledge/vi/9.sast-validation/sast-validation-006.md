# Phân biệt cảnh báo trùng lặp với các đường đi có rủi ro riêng

Trong một lần quét SAST, cùng một đoạn mã có thể tạo ra nhiều cảnh báo: Semgrep phát hiện phép nối chuỗi vào SQL, CodeQL chỉ ra đường dữ liệu HTTP đi tới lời gọi query, và một quy tắc khác lại đánh dấu cùng sink theo CWE tương ứng. **Ba cảnh báo không nhất thiết là ba lỗ hổng độc lập.** Nhưng nếu cùng một hàm nguy hiểm được gọi qua hai API với cơ chế phân quyền khác nhau, việc gộp mọi kết quả thành một dòng rồi bỏ qua đường thứ hai cũng có thể che giấu rủi ro quan trọng.

Bài thuộc chương **Kiểm chứng SAST** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là giúp người học **phân biệt cảnh báo trùng lặp với các đường đi có rủi ro riêng**, đọc bằng chứng nguồn–đích, xác minh điều kiện khai thác, phân loại cảnh báo sai và quản lý kết quả từ **Semgrep, CodeQL**, kết hợp DAST/API test bằng **OWASP ZAP** trong CI/CD.

## 1. Ba đối tượng phải tách biệt: alert, root cause và đường đi

### 1.1. Một cảnh báo (finding instance) là một đơn vị báo cáo của công cụ

Một *finding* thường gồm: công cụ/rule, loại vấn đề, file/dòng, mức độ nghiêm trọng do công cụ gán, mô tả và đôi khi có trace từ *source* tới *sink*. Cùng một lỗi có thể được hai công cụ ghi với file/dòng hoặc rule ID khác nhau.

**Không suy số lỗ hổng bằng cách đếm số dòng trong JSON/SARIF.** Số dòng phụ thuộc cấu hình rule, cách tạo trace, mức độ chi tiết và phạm vi quét.

### 1.2. Nguyên nhân gốc (root cause) là điều cần sửa

*Root cause* là quyết định thiết kế hoặc đoạn mã khiến lỗi có thể xảy ra, chẳng hạn:

- Hàm xây câu SQL bằng phép nối đầu vào không tin cậy.
- API trả tài nguyên mà không kiểm tra quyền theo tenant/owner.
- Hàm dựng lệnh hệ điều hành nhận đối số từ HTTP rồi dùng shell.
- Template render nội dung do người dùng nhập mà bỏ qua encoding theo ngữ cảnh.
- Client HTTP tới dịch vụ khác bỏ qua xác minh TLS khi cần xác thực server.

**Một lần sửa ở đúng điểm gốc có thể loại bỏ nhiều phát hiện.** Tuy nhiên, tính chất “sửa chung một dòng” không tự động chứng minh mọi tình huống khai thác là giống nhau.

### 1.3. Đường đi có rủi ro (risk/exploit path) là cách lỗi được kích hoạt

Một đường đi cần mô tả ít nhất:

```text
Entry point / Source
    → bước truyền dữ liệu (controller → service → repository)
    → điều kiện nhánh, quyền truy cập, guard/sanitizer
    → Sink / thao tác nhạy cảm
    → dữ liệu hoặc tài nguyên có thể bị ảnh hưởng
```

Ví dụ: cùng một `ReportRepository.searchUnsafe()` có thể được gọi từ API tìm kiếm công khai và API xuất báo cáo chỉ cho quản trị viên. Hai đường có **đầu vào, danh tính, điều kiện truy cập và mức phơi lộ khác nhau**, dù cùng một nguyên nhân gốc ở repository.

Cách ghi nhận hữu ích:

```mermaid
flowchart LR
    A["Alert Semgrep"] --> R["Root cause\nSQL ghép chuỗi"]
    B["Alert CodeQL"] --> R
    R --> P1["Path 1\nGET /reports/search\nuser thường"]
    R --> P2["Path 2\nPOST /reports/export\nadmin"]
    P1 --> T1["Kiểm thử hồi quy\nquyền thấp"]
    P2 --> T2["Kiểm thử hồi quy\nquyền cao"]
```

Khi triage, **gộp cảnh báo trùng về cùng root cause khi có đủ bằng chứng, nhưng không đánh mất danh sách đường đi và phép thử tương ứng**.

## 2. Năm loại quan hệ giữa hai cảnh báo

| Phân loại | Đặc trưng | Hướng xử lý |
|---|---|---|
| **Trùng lặp thực sự (duplicate reporting)** | Hai alert mô tả cùng một lỗi, cùng luồng và cùng điều kiện khai thác; khác công cụ/rule/vị trí hiển thị | Hợp nhất báo cáo, giữ tham chiếu và bằng chứng của cả hai |
| **Cùng root cause, nhiều đường đi** | Cùng sink hoặc hàm lỗi nhưng có nhiều entry point/role/tenant/branch | Có thể một ticket sửa gốc, **giữ từng path và test** |
| **Lỗi độc lập dù cùng file hoặc sink** | Khác điều kiện, dữ liệu, biện pháp sửa hoặc tác động; không được xử lý đầy đủ bằng một sửa chung | Theo dõi thành vấn đề riêng hoặc các mục sửa tách biệt |
| **Cảnh báo sai/không khả thi** | Trace do xấp xỉ phân tích; đường không reachable hoặc bảo vệ phù hợp đã được xác minh | Phân loại false positive với bằng chứng; không gộp để “giấu” |
| **Chưa đủ chứng cứ / thiếu phạm vi** | Không có code flow, thiếu quyền test, profile chưa xác định, scan bỏ sót module | Giữ `INCONCLUSIVE` hoặc `COVERAGE_GAP`; thu thập thêm |

**Quan hệ “cùng CWE”, “cùng rule ID”, “cùng dòng” hay “cùng mức severity” không đủ để xác định duplicate.** Ngược lại, khác rule ID hoặc khác file/dòng hiển thị không chứng minh hai lỗi độc lập.

### 2.1. “Một ticket” không đồng nghĩa “một đường khai thác”

Tổ chức có thể chọn **một ticket sửa chung** cho một root cause, kèm nhiều đường đi dưới dạng subtask, test case hoặc bằng chứng. Đây là quyết định quản lý công việc, **không phải phép khử trùng lặp làm mất dữ liệu bảo mật**.

Nên giữ ba chỉ số riêng:

1. **Raw alerts:** số báo cáo được công cụ xuất.
2. **Unique root causes:** số nguyên nhân gốc đã xác minh và cần xử lý.
3. **Distinct risk paths:** số đường vào/ngữ cảnh khai thác khác nhau cần được xem xét và kiểm tra hồi quy.

Một root cause có thể có **nhiều** path; một path có thể chứa **nhiều** điểm yếu. Không tồn tại quy tắc toán học đơn giản “2 alerts = 1 vulnerability” áp dụng cho mọi hệ thống.

## 3. Ví dụ Java/Spring: cùng sink, hai entry point

Giả sử ứng dụng Spring có repository dùng truy vấn nối chuỗi:

```java
@Repository
class ReportRepository {
    private final JdbcTemplate jdbcTemplate;

    ReportRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    List<Map<String, Object>> searchUnsafe(String title) {
        String sql =
            "SELECT id, title FROM reports WHERE title = '" + title + "'";
        return jdbcTemplate.queryForList(sql);
    }
}
```

Dữ liệu `title` có thể làm thay đổi cấu trúc câu SQL. Đây là mẫu code **cần sửa** bằng tham số hóa. Giả sử có hai controller method gọi cùng repository:

```java
@RestController
@RequestMapping("/reports")
class ReportController {
    private final ReportRepository repository;

    ReportController(ReportRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/search")
    List<Map<String, Object>> search(@RequestParam String q) {
        return repository.searchUnsafe(q);
    }

    @PreAuthorize("hasRole('ADMIN')")
    @PostMapping("/export")
    List<Map<String, Object>> export(@RequestParam String filter) {
        return repository.searchUnsafe(filter);
    }
}
```

**Giả định để phân tích:** method security đã bật và hoạt động đúng; route `GET /reports/search` cho phép người dùng thường, `POST /reports/export` chỉ dành cho admin. Phải kiểm tra thực tế vì annotation `@PreAuthorize` không tự chứng minh cấu hình method security hợp lệ ở runtime.

### 3.1. Những cảnh báo có thể xuất hiện

| ID | Công cụ/rule (minh họa) | Source | Sink hiển thị | Nhận định ban đầu |
|---|---|---|---|---|
| A-01 | Semgrep, rule tìm nối SQL không an toàn | `q` qua `search()` | `queryForList(sql)` | Có đường từ API search |
| A-02 | CodeQL, SQL-injection query | `q` qua `search()` | `queryForList(sql)` | **Ứng viên duplicate** với A-01 |
| A-03 | CodeQL, SQL-injection query | `filter` qua `export()` | Cùng `queryForList(sql)` | **Cùng root cause, path khác** |
| A-04 | Rule cục bộ đánh dấu raw SQL | Vị trí nối chuỗi trong repository | Dòng tạo `sql` | Có thể là báo cáo bổ sung về cùng root cause |
| A-05 | Rule authorization ở controller | `POST /reports/export` | `@PreAuthorize` hoặc route | Loại vấn đề khác, phải đánh giá độc lập |

A-01 và A-02 **có thể** gộp nếu trace thật sự tương đương (cùng entry point, cùng biến, cùng sink, cùng điều kiện và biện pháp sửa). A-03 không nên bị xóa chỉ vì sink trùng A-02: dù cùng vị trí cần sửa, đường vào và cơ chế phân quyền khác nhau.

A-05 không trở thành “SQL injection duplicate” chỉ vì cùng handler. Nếu alert liên quan authorization, phải kiểm tra riêng quyền thực thi, phạm vi security filter, tenant và side effect. Một request bị chặn do thiếu quyền **không chứng minh** đoạn SQL bên dưới đã an toàn cho người dùng hợp lệ.

### 3.2. Sơ đồ hai đường đi

```mermaid
flowchart TD
    S1["HTTP GET\n/reports/search?q=..."] --> C1["Controller.search(q)\nngười dùng thường"]
    S2["HTTP POST\n/reports/export?filter=..."] --> G{"Method security\nADMIN?"}
    G -->|"Đủ quyền"| C2["Controller.export(filter)"]
    G -->|"Không đủ quyền"| DENY["Từ chối"]
    C1 --> REPO["ReportRepository.searchUnsafe(title)"]
    C2 --> REPO
    REPO --> SQL["JdbcTemplate.queryForList\nSQL nối chuỗi"]
```

**Rủi ro phơi lộ:** đường search dành cho nhiều người có thể cần ưu tiên cao hơn, nhưng đường export dành cho admin vẫn đáng kiểm tra vì admin có thể bị lừa thực hiện hành động, tài khoản admin bị chiếm quyền hoặc API export được mở rộng về sau. Mức độ ưu tiên phải dựa trên tác động, quyền, khả năng khai thác và dữ liệu thực tế; không tự coi đường admin là an toàn.

### 3.3. Sửa root cause, xác minh tất cả path

Ví dụ dùng bind parameter của `JdbcTemplate`:

```java
List<Map<String, Object>> searchByTitle(String title) {
    String sql = "SELECT id, title FROM reports WHERE title = ?";
    return jdbcTemplate.queryForList(sql, title);
}
```

Đây là cách sửa **cùng một root cause**. Sau sửa:

- Chạy unit test repository xác minh query dùng bind parameter.
- Kiểm thử `GET /reports/search` bằng người dùng hợp lệ và dữ liệu giả.
- Kiểm thử `POST /reports/export` bằng admin hợp lệ; user không đủ quyền phải bị từ chối.
- Chạy lại Semgrep và CodeQL trên đúng build/source.
- Kiểm tra không còn đường raw SQL khác trong repository.

**Không đóng A-03 chỉ vì A-01 không còn xuất hiện**: cần xác nhận endpoint export thực sự gọi implementation đã sửa và không tồn tại nhánh/overload khác.

## 4. Cùng sink nhưng lỗi độc lập: khi nào phải tách?

Hai đường gọi tới **một hàm sink** chưa chắc là cùng lỗi. Cần xem giá trị, điều kiện, loại thao tác và cơ chế bảo vệ thực tế.

### 4.1. Hai nguồn dữ liệu vào hai truy vấn khác nhau

```java
List<Map<String, Object>> byTitle(String title) {
    String sql = "SELECT * FROM reports WHERE title = '" + title + "'";
    return jdbcTemplate.queryForList(sql);
}

List<Map<String, Object>> byOwner(String owner) {
    String sql = "SELECT * FROM reports WHERE owner = '" + owner + "'";
    return jdbcTemplate.queryForList(sql);
}
```

Cả hai dùng `queryForList` và có thể nằm cùng file, nhưng **có hai vị trí xây SQL riêng**. Sửa một method không loại bỏ rủi ro trong method kia. Vì thế cần giữ hai root cause hoặc tối thiểu hai hạng mục sửa không thể đóng thay nhau.

### 4.2. Cùng lệnh xử lý nhưng khác sink nhạy cảm

Một input `fileName` có thể đi đến cả `Files.readString(path)` lẫn `Files.delete(path)`. Cả hai thao tác có thể có lỗi path traversal, nhưng **tác động khác nhau**: đọc dữ liệu trái phép so với xóa dữ liệu. Ngay cả khi dùng chung helper dựng đường dẫn, phải xác minh từng thao tác và các quyền riêng.

### 4.3. Cùng vị trí cảnh báo nhưng điều kiện nhánh khác nhau

Ví dụ hàm xử lý dữ liệu theo loại báo cáo:

```java
String buildQuery(String key, boolean adminMode) {
    if (adminMode) {
        return "SELECT * FROM reports ORDER BY " + key;
    }
    return "SELECT * FROM reports WHERE title = '" + key + "'";
}
```

Ở đây có **hai cơ chế xây SQL**: tên cột dùng trong `ORDER BY` và giá trị trong `WHERE`. Bind parameter thông thường dùng để truyền **giá trị dữ liệu**, không thay thế an toàn mọi **identifier** như tên cột; nhánh `ORDER BY` cần allowlist identifier hoặc query cố định, còn nhánh `WHERE` cần bind parameter.

Một cảnh báo ở vị trí caller sau khi nhận chuỗi SQL có thể gộp hai nhánh thành một trace, nhưng **biện pháp sửa khác nhau**. Không đánh “đã sửa” chỉ vì một nhánh dùng placeholder nếu nhánh còn lại vẫn nối tên cột từ client.

### 4.4. Khác role, tenant hoặc trust boundary

Khi cùng repository được gọi từ một API chỉ cho tenant Alpha và API công khai, cần xem:

- Source của dữ liệu đến từ khách hàng nào, có bị kiểm soát hay không?
- Đường nào yêu cầu authentication hoặc role cụ thể?
- Bộ lọc quyền/middleware/method security có thực sự chạy ở runtime không?
- Dữ liệu hoặc thao tác tác động đến tenant nào?
- Có path bị chặn bởi guard đúng ngữ cảnh hay không?
- Một đường có side effect khác hoặc có thể vượt qua kiểm soát quyền không?

**Khác exposure không nhất thiết là hai lỗi gốc**, nhưng chắc chắn là **hai ngữ cảnh cần bảo toàn trong hồ sơ** cho tới khi có bằng chứng cách gộp.

## 5. Nhận diện duplicate theo trace, không theo vị trí dòng

### 5.1. Dữ liệu tối thiểu của một trace

Dù định dạng báo cáo khác nhau, hãy cố gắng chuẩn hóa mỗi finding thành:

| Thuộc tính | Ví dụ | Dùng để làm gì? |
|---|---|---|
| **Commit / build** | `abc1234` | So sánh trong cùng trạng thái source |
| **Tool / rule** | `Semgrep/rule-x`, `CodeQL/query-y` | Ghi nguồn phát hiện; không làm khóa duy nhất |
| **Weakness** | `CWE-89` hoặc nhóm injection | Lọc nhóm ứng viên, chưa đủ để dedup |
| **Source** | `ReportController.search#q` | Nhận diện đầu vào và trust boundary |
| **Propagation** | Controller → Service → Repository | Hiểu biến đi qua lớp nào |
| **Sink** | `ReportRepository.searchUnsafe` / `queryForList` | Nhận diện thao tác nhạy cảm |
| **Path conditions** | Route, role, feature flag, nhánh | Phân biệt đường khả thi |
| **Sanitizer / guard** | Bind parameter, `@PreAuthorize`, kiểm tra tenant | Xác minh hiệu quả bảo vệ |
| **Resource / impact** | SQL database, thông tin khách hàng | Đánh giá tác động |
| **Fix locus** | `ReportRepository.searchUnsafe` | Biết sửa ở đâu |
| **Evidence status** | `CONFIRMED`, `INCONCLUSIVE`, `FALSE_POSITIVE` | Quản lý sự chắc chắn |

**Sự vắng mặt của source hoặc trace không có nghĩa đường đi giống với finding khác.** Có rule chỉ báo sink mà không xác định input; nếu không đủ dữ liệu để so sánh, phải ghi “candidate duplicate” và review thêm.

### 5.2. Bốn phép so sánh quan trọng

Khi hai alert trỏ đến cùng sink:

1. **Đầu vào:** cùng tham số HTTP hay hai nguồn khác nhau (API, message queue, file upload)?
2. **Đường truyền:** cùng gọi method/overload và nhánh? Có một đường qua sanitizer khác?
3. **Điều kiện truy cập:** cùng route, HTTP method, role, tenant, profile và feature flag?
4. **Kết quả sửa:** một thay đổi có loại bỏ **cả hai đường lỗi** mà không cần xử lý bổ sung không?

Nếu câu trả lời cho một điểm trọng yếu là “khác” hoặc “chưa biết”, **không tự động gộp thành duplicate xác nhận**.

### 5.3. Chuẩn hóa đường dẫn trước khi đối chiếu

Thông thường cần:

- Chuyển về đường dẫn tương đối từ repository root, không giữ khác biệt đường dẫn tuyệt đối giữa runner.
- Chuẩn hóa dấu phân cách thư mục phù hợp, không xóa phân biệt chữ hoa/thường nếu filesystem/ngôn ngữ cần.
- Phân biệt file do người viết với generated source; tìm nguồn sinh nếu cùng lỗi được hiển thị ở interface/stub và implementation.
- Dùng hàm/biểu thức hoặc symbol làm mốc ổn định hơn số dòng khi refactor dịch chuyển mã.
- Phân biệt **cùng finding qua hai lần chạy** với **hai findings trong cùng một lần chạy**.

Một fingerprint dựa tuyệt đối vào số dòng dễ thay đổi sau khi chèn comment. Ngược lại, chỉ dùng tên hàm có thể gộp nhầm hai sink/nhánh cùng method.

## 6. Cách đọc kết quả Semgrep và CodeQL/SARIF

### 6.1. Semgrep: rule, location và context

Tùy phiên bản và chế độ chạy, kết quả JSON Semgrep thường có các thông tin như:

```json
{
  "results": [
    {
      "check_id": "example.sql-concat",
      "path": "services/report/src/ReportRepository.java",
      "start": { "line": 18, "col": 10 },
      "end": { "line": 18, "col": 50 },
      "extra": {
        "message": "Review dynamic SQL construction"
      }
    }
  ]
}
```

**Đây là JSON minh họa, không phải schema hoàn chỉnh của mọi bản Semgrep.** Tùy engine/rule, có thể có metavariables, metadata, fingerprint, trace hoặc thông tin taint. Một finding pattern chỉ nói “có một lời gọi/biểu thức tương ứng với mẫu”; **không nên tự suy source→sink từ một rule chỉ dựa cú pháp**.

Khi so sánh hai Semgrep alerts:

- Kiểm tra `check_id` và rule version/metadata.
- Đọc đoạn code và loại vấn đề mà từng rule tìm.
- Kiểm tra xem hai pattern đang trỏ vào **cùng phép nối SQL** hay hai điểm khác nhau.
- Với taint finding, đối chiếu source, sink, propagation và khả năng thực thi.
- Nếu muốn suppress một finding, ghi lý do cụ thể; **không ignore cả file hoặc cả rule** chỉ để giảm số lượng.

### 6.2. CodeQL/SARIF: rule ID, primary location và code flows

Kết quả CodeQL thường được xuất dạng SARIF; các trường quan trọng có thể gồm:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [{ "id": "java/sql-injection" }]
        }
      },
      "results": [
        {
          "ruleId": "java/sql-injection",
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/ReportRepository.java"
                },
                "region": { "startLine": 20 }
              }
            }
          ],
          "codeFlows": []
        }
      ]
    }
  ]
}
```

**Ví dụ là bản rút gọn.** Với path query, `codeFlows`/`threadFlows` có thể mô tả chuỗi vị trí dòng dữ liệu; một số findings không có path đầy đủ. SARIF cũng có `partialFingerprints` hoặc các định danh hỗ trợ theo dõi kết quả, nhưng **không có fingerprint nào được phép thay thế việc đánh giá source/sink/ngữ cảnh**.

Cần phân biệt:

- **Primary location:** nơi tool chọn để hiển thị cảnh báo.
- **Related locations:** vị trí bổ sung có liên quan.
- **Code flow:** các bước dữ liệu/kiểm soát theo khả năng mô hình hóa của công cụ.
- **Fingerprint/tracking ID:** phục vụ đối chiếu giữa các lần quét; không chứng minh hai đường khai thác giống nhau.

CodeQL có thể báo một số path chung source/sink với trace khác nhau do modeling. **Đường dataflow trong báo cáo chưa chắc là chứng minh path conditions đều khả thi**; cần kiểm tra các nhánh mâu thuẫn, reachability và cấu hình framework.

### 6.3. Khác công cụ không đồng nghĩa khác lỗi

Nếu Semgrep và CodeQL cùng chỉ ra:

```text
Source: GET /reports/search, parameter q
Flow: ReportController.search → ReportRepository.searchUnsafe
Sink: JdbcTemplate.queryForList(sql concatenated from q)
Fix: Replace concatenation with bind parameter
```

đây là ứng viên duplicate rất mạnh về **cùng đường và cùng gốc**. Có thể tạo một finding hợp nhất với **hai tham chiếu bằng chứng độc lập**, thay vì hai ticket sửa khác nhau.

Nhưng nếu CodeQL còn chỉ ra `POST /reports/export` đi qua cùng repository, phải giữ path này như bằng chứng bổ sung, ngay cả khi đội phát triển chọn một ticket sửa chung.

## 7. Quy tắc phân nhóm: candidate trước, xác nhận sau

### 7.1. Không dùng một trường duy nhất để dedup

Những khóa đơn giản sau dễ gộp sai:

| Khóa gộp | Sai lệch có thể xảy ra |
|---|---|
| Chỉ `ruleId` | Gộp mọi lỗi cùng loại thành một |
| Chỉ `file + line` | Hai đường/nguồn độc lập kết thúc ở cùng dòng bị xóa |
| Chỉ `CWE` | Gộp mọi SQL injection trong cả ứng dụng |
| Chỉ `sink symbol` | Gộp các route, nhánh và dữ liệu khác nhau |
| Chỉ `message` | Thông điệp chuẩn hóa của rule giống nhau dù code khác |
| Chỉ `fingerprint` do một tool tạo | Phụ thuộc thuật toán/phiên bản tool; cross-tool không tương thích |
| Chỉ `severity` | Không mang thông tin nguyên nhân hay khai thác |

Thay vào đó, tạo **nhóm ứng viên** bằng sự tương đồng của loại rủi ro và vị trí gốc, sau đó đánh giá sâu hơn để xác nhận duplicate hay independent paths.

### 7.2. Mô hình hai cấp để tránh mất dữ liệu

```mermaid
flowchart TD
    A["Raw findings\nSemgrep, CodeQL, rule khác"] --> B["Normalize\ncommit, file, rule, source, sink"]
    B --> C["Candidate clusters\nCWE + fix locus + sink"]
    C --> D["Review equivalence\nsource, conditions, role, impact"]
    D --> E["Root-cause record\nđầu mối sửa"]
    E --> F["Path A\nroute, identity, conditions"]
    E --> G["Path B\nroute, identity, conditions"]
    F --> H["Regression test A"]
    G --> I["Regression test B"]
```

Trong ticket, mỗi path cần được giữ dù cùng root cause: ID, entry point, role/tenant, dữ liệu nhận, sink, điều kiện, evidence, expected result và trạng thái kiểm chứng.

### 7.3. Pseudocode cho thuật toán phân nhóm bảo thủ

```python
def candidate_key(finding):
    # Chỉ tạo nhóm ứng viên, KHÔNG xác nhận duplicate.
    return (
        finding.weakness_family,
        finding.normalized_fix_locus,
        finding.normalized_sink_symbol
    )

groups = group_by(raw_findings, candidate_key)

for candidates in groups.values():
    for a, b in candidate_pairs(candidates):
        if confirmed_equivalent_path(
            source=a.source,
            other_source=b.source,
            entrypoint=a.entrypoint,
            other_entrypoint=b.entrypoint,
            guards=a.guards,
            other_guards=b.guards,
            conditions=a.path_conditions,
            other_conditions=b.path_conditions,
            impact=a.impact,
            other_impact=b.impact
        ):
            mark_same_path_duplicate(a, b)
        else:
            keep_both_paths_for_review(a, b)
```

Đây là **pseudocode thiết kế**, không phải thư viện/câu lệnh chạy trực tiếp. Hàm `confirmed_equivalent_path` đòi bằng chứng; không thể viết một phép so sánh chuỗi đơn giản mà tự động chứng minh đúng mọi nhánh và chính sách nghiệp vụ.

**Đừng tự động chuyển `keep_both_paths_for_review` thành “hai lỗ hổng đã xác nhận”.** Kết quả có thể là cùng root cause nhưng khác đường, hai lỗi độc lập, false positive hoặc chưa đủ chứng cứ.

### 7.4. Tính đối xứng và tính bắc cầu không phải lúc nào cũng hiển nhiên

Ví dụ A và B cùng sink; B và C cùng source; điều đó **không chứng minh A và C tương đương về đường khai thác**. Nếu thuật toán gộp theo quan hệ “có chung ít nhất một trường”, dùng union-find trên chuỗi liên kết có thể tạo **siêu nhóm sai**.

Chỉ gộp **same-path duplicate** khi tiêu chí tương đương đã được xác minh cho mọi thành viên; nếu không, dùng phân cấp root cause → paths → raw alerts thay vì một nhãn “trùng” phẳng.

## 8. Xác minh false positive trước khi gộp hoặc bỏ cảnh báo

Trước khi quyết định một đường là trùng hoặc không rủi ro, cần phân biệt:

- **True positive:** tồn tại cấu trúc/dòng dữ liệu không an toàn đã được xác minh theo mục tiêu rule và ngữ cảnh.
- **False positive:** tool báo một vấn đề nhưng bằng chứng cho thấy vi phạm đó không xảy ra trong phạm vi đã xét.
- **Inconclusive:** thiếu dữ liệu về nhánh, quyền, cấu hình hoặc luồng để kết luận.
- **Coverage gap:** file, module, route, rule, build hoặc environment cần kiểm tra chưa được bao phủ.
- **Same issue, new occurrence:** một finding cũ được quét lại trên commit mới, không nhất thiết là một lỗ hổng mới.

### 8.1. Ví dụ hai đường, một bị guard chặn

Giả sử helper có hai caller:

```java
@GetMapping("/public/search")
Object publicSearch(@RequestParam String q) {
    return repo.searchUnsafe(q);
}

@GetMapping("/internal/report")
Object internalReport(@RequestParam String q) {
    if (!currentUser.canManageReports()) {
        throw new AccessDeniedException("No permission");
    }
    return repo.searchUnsafe(q);
}
```

Đường `publicSearch` có thể được gọi với quyền thấp; đường `internalReport` yêu cầu quyền cao nếu guard hoạt động đúng. **Guard phân quyền không khử SQL injection** khi người dùng đủ quyền gọi endpoint nội bộ. Vì thế không đóng alert nội bộ là false positive chỉ vì có `canManageReports()`.

Ngược lại, nếu một trace đi qua hai điều kiện **mâu thuẫn và bất biến** (ví dụ cùng flag phải vừa true vừa false) thì có thể là false positive do path-insensitive analysis. Phải kiểm tra biến có bị gán lại, config runtime, side effect và cách framework dispatch trước khi suppress.

### 8.2. Sanitizer chỉ có ý nghĩa đúng sink

Một hàm `htmlEscape()` không phải biện pháp khử SQL injection; bind parameter không thay thế authorization; kiểm tra `isAuthenticated()` không chứng minh người dùng có quyền trên tài nguyên tenant B.

Hai alert có sink tương tự nhưng một đường được bind tham số và một đường ghép chuỗi **không nên gộp thành hai true positives**. Cần xác minh từng đường: một có thể là false positive, đường kia là lỗi thật.

### 8.3. “Không khai thác được trong staging” không có nghĩa duplicate hay false positive

Một route không được ZAP crawler tiếp cận có thể do authentication, feature flag, thiếu dữ liệu hoặc mạng chặn. Đây thường là **thiếu bao phủ**, không phải bằng chứng rằng route đó tương đương với route khác hoặc không tồn tại.

Nếu yêu cầu chứng minh khả năng khai thác, thực hiện test trong môi trường được phép, với dữ liệu giả, và ghi rõ hạn chế của kết quả. Không thử payload nguy hiểm trên production hoặc tài nguyên không thuộc quyền kiểm thử.

## 9. Đối chiếu SAST và DAST để xác minh từng path

SAST nhìn mã có thể thực thi theo mô hình phân tích; DAST gửi request tới một ứng dụng đang chạy. Khi có nhiều đường vào cùng sink, DAST/API test có thể xác minh **những entry point được phép truy cập thực tế** và mức quyền áp dụng.

### 9.1. Ma trận kiểm thử cho ví dụ Reports

| Path ID | Danh tính | Request | Kỳ vọng bảo mật | Bằng chứng |
|---|---|---|---|---|
| P-SEARCH | User thường | `GET /reports/search?q=...` | Giá trị q được bind, không thay cấu trúc SQL | Query/bind behavior từ test harness, response hợp lệ |
| P-EXPORT-ADMIN | Admin hợp lệ | `POST /reports/export` | Có quyền, dữ liệu filter cũng được bind | Auth context, query/bind, kết quả chức năng |
| P-EXPORT-USER | User không có role admin | `POST /reports/export` | Bị từ chối, không gọi thao tác nhạy cảm | HTTP status, log an toàn/spy phù hợp |
| P-SEARCH-ANON | Anonymous | `GET /reports/search` | Theo chính sách công khai/đăng nhập thực tế | Đối chiếu route với policy đã phê duyệt |

**Không cần mô phỏng exploit SQL injection để chứng minh query đã được tham số hóa:** unit/integration test có thể kiểm tra lệnh query và tham số truyền vào. Nếu cần DAST xác minh hành vi rủi ro, chỉ dùng môi trường cô lập, payload thử nghiệm được phê duyệt và dữ liệu giả.

### 9.2. ZAP cho biết gì và không cho biết gì?

- **ZAP passive scan:** giúp phát hiện một số vấn đề trong response/request được quan sát; không tự chứng minh tất cả đường source→sink đều an toàn.
- **ZAP active scan có ủy quyền:** có thể thử một số lớp lỗi ở endpoint được tiếp cận, nhưng vẫn phụ thuộc context, đăng nhập, loại dữ liệu và phạm vi.
- **Kiểm thử API/integration theo nghiệp vụ:** phù hợp để khẳng định các đường cần role/tenant, branch, side effect hoặc ràng buộc dữ liệu đặc thù.
- **SAST/CodeQL trace:** hỗ trợ định vị code gốc và đường dữ liệu; scanner chưa chắc hiểu toàn bộ guard/framework.

**Không dùng một kết quả “ZAP không báo SQL injection” để đóng mọi cảnh báo có chung sink.** Có thể ZAP chỉ chạm được đường search nhưng không đăng nhập được vào đường export; hai path vẫn cần quản lý riêng.

### 9.3. Bằng chứng tối thiểu của mỗi path

Ghi theo mẫu:

```yaml
pathId: P-EXPORT-ADMIN
environment: staging
buildId: reports-build-1234
entrypoint: POST /reports/export
identity: qa-admin
role: ADMIN
input: filter
flow: ReportController.export -> ReportRepository.searchByTitle
sink: JdbcTemplate.queryForList
rootCauseId: RC-SQL-001
expected: "Query uses bind parameter and authorized user can export"
observed: "Validated by integration test; attach redacted artifact"
status: VERIFIED_AFTER_FIX
evidenceRef: "secure-artifacts/P-EXPORT-ADMIN-redacted.json"
```

Đây là ví dụ tài liệu, **không phải kết quả đã chạy**. Đối với báo cáo thật, phải có log/test artifact có thể kiểm chứng và không chứa token, cookie, dữ liệu cá nhân, thông tin khách hàng thật hay bí mật cấu hình.

## 10. Quy trình triage theo từng bước

### Bước 1 — Xác nhận scan có hiệu lực

Trước khi dedup, kiểm tra:

- Đúng commit, build, source root, ngôn ngữ và rule/query version.
- Semgrep/CodeQL thực sự bao phủ controller, service, repository, generated code cần thiết.
- Không có lỗi parser, extractor hoặc exclude làm mất path.
- Không gộp báo cáo từ commit khác nhau mà không có cơ chế tracking đã được xác minh.

**Thiếu phạm vi không phải trùng lặp.** Nếu một path không xuất hiện vì scanner không phân tích đúng file, không thể lấy “chỉ có một alert” để khẳng định ứng dụng chỉ có một đường rủi ro.

### Bước 2 — Chuẩn hóa raw findings

Chuyển về cùng ngôn ngữ dữ liệu: normalized path, rule/CWE, source, sink, method, entry point, role, branch, sanitizer, metadata và reference tới raw artifact. Dữ liệu không có trong báo cáo phải được để là **unknown**, không tự điền.

### Bước 3 — Gom nhóm ứng viên

Dùng kết hợp **weakness family + root-cause/fix locus + sink** để gom các alert cần đọc chung. Có thể dùng fingerprint được tool cung cấp để hỗ trợ tracking trong cùng tool.

### Bước 4 — Kiểm tra tương đương về đường đi

So sánh từng cặp theo source, route, method, propagation, guard, role/tenant, branch, sink và tác động. Nếu cùng trace về mặt bảo mật, đánh dấu `DUPLICATE_REPORT` và nối hai nguồn chứng cứ vào path chung.

Nếu cùng root cause nhưng **khác entry point hoặc điều kiện**, giữ các path riêng trong cùng root-cause ticket. Nếu code cần sửa khác nhau, tạo issue riêng hoặc các subtask không thể đóng thay nhau.

### Bước 5 — Xác minh reachability và mức rủi ro

Kiểm tra request có tới được handler trong đúng profile/build không; điều kiện nhánh có khả thi không; guard/sanitizer có đúng loại rủi ro không; lỗi có side effect hay lộ dữ liệu không. Cần tránh hai kết luận cực đoan:

- “Có trace từ source đến sink nên chắc chắn khai thác được”.
- “Có auth guard hoặc không reproduce được trong ZAP nên không còn rủi ro”.

### Bước 6 — Chọn nơi sửa và test hồi quy

Một bản sửa gốc có thể được triển khai một lần, nhưng **điều kiện đóng issue phải bao gồm tất cả path còn hiệu lực**. Nếu một path chưa kiểm tra được, để trạng thái `INCONCLUSIVE` hoặc `NOT_RUN` và ghi owner, không đánh PASS nhờ kết quả đường khác.

### Bước 7 — Tạo báo cáo hai cấp và theo dõi qua CI/CD

```text
Root cause RC-SQL-001: Query uses concatenated user data
  Raw alerts: A-01 (Semgrep), A-02 (CodeQL), A-03 (CodeQL)
  Path P-SEARCH: GET /reports/search, ordinary user
    Evidence: SAST trace + integration test
    Status: Fixed and verified
  Path P-EXPORT: POST /reports/export, ADMIN
    Evidence: CodeQL trace + admin API test
    Status: Fixed and verified
  Closure rule:
    Both paths verified AND no unsupported implementation remains
```

Hồ sơ rõ hai cấp giúp tránh **đếm phồng alert** mà vẫn không **đếm thiếu đường rủi ro**.

## 11. Hướng xử lý generated code, wrapper và nhiều rule cùng phát hiện

### 11.1. Mã sinh làm thay đổi vị trí báo lỗi

Ví dụ OpenAPI Generator sinh controller interface; implementation của nhóm gọi repository. Một tool đánh dấu generated stub, tool khác đánh dấu implementation. Hai cảnh báo có thể cùng nguồn HTTP và cùng lỗi SQL, nhưng **phải truy về source tạo mã** để xác nhận.

- Không vội sửa file `target/generated-sources` bị ghi đè mỗi lần build.
- Tìm schema/template, handler hoặc method do nhóm thực sự kiểm soát.
- Xem generated code có được phân tích ở thời điểm scanner chạy không.
- Ghi mapping từ vị trí generated sang vị trí gốc trong ticket.

### 11.2. Wrapper làm thay đổi tên sink

Một công cụ có thể báo `customDb.executeUnsafe(sql)` trong service; công cụ khác đi sâu và báo `JdbcTemplate.queryForList(sql)` trong wrapper. **Khác tên sink hiển thị chưa chắc khác root cause**. Cần xem chúng có cùng lời gọi và cùng đường dữ liệu hay không.

Ngược lại, cùng wrapper có thể gọi **hai driver/overload khác nhau** theo điều kiện runtime; việc gộp tất cả vào một dòng có thể bỏ sót đường chỉ tồn tại ở một profile.

### 11.3. Nhiều CWE/rule IDs trên một dòng

Một API có thể đồng thời thiếu **authorization** và ghép dữ liệu vào **raw SQL**. Cùng vị trí code nhưng cơ chế, tác động và cách sửa khác nhau: thêm `@PreAuthorize` không khử SQL injection cho người được phép; tham số hóa SQL không bảo vệ tenant B khỏi đọc trái phép.

**Không gộp những vấn đề khác bản chất chỉ vì cùng dòng hoặc cùng file.** Có thể liên kết các ticket bằng quan hệ “cùng component” hoặc “cùng luồng nghiệp vụ”, nhưng không xóa hạng mục sửa độc lập.

## 12. Quy tắc chất lượng cho gộp cảnh báo trong CI/CD

Số lượng raw alerts có thể tăng giảm sau khi nâng engine hoặc rule pack, dù số root cause thực tế không đổi. Vì vậy, gate bảo mật nên đánh giá **vấn đề mới, tác động, bằng chứng và coverage**, không đơn thuần so sánh số cảnh báo trước/sau.

### 12.1. Pipeline gợi ý

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep + CodeQL\nđúng source và build"]
    B --> C["Chuẩn hóa SARIF/JSON\nlưu raw artifacts"]
    C --> D["Kiểm tra phạm vi scan\nlỗi extraction/skip"]
    D --> E["Cluster candidate\nrule, source, sink, fix locus"]
    E --> F["Triage\ntrùng vs riêng vs chưa đủ"]
    F --> G["Root-cause tickets\nkèm mọi risk path"]
    G --> H["Sửa + unit/integration tests"]
    H --> I["DAST/API test được phép\nđúng role/tenant/path"]
    I --> J["Re-scan + closure gate\nkhông mất coverage"]
```

### 12.2. Không để dedup làm giảm mức ưu tiên sai

Một nhóm gồm public API và admin API cùng dùng sink lỗi **không được lấy trung bình** mức độ nghiêm trọng để tạo ticket “thấp” hơn. Cách an toàn là đánh giá mỗi path theo khả năng truy cập và tác động, rồi ưu tiên root-cause ticket ít nhất theo **path có rủi ro đáng kể nhất** và policy của tổ chức.

Nếu có findings mới với entry point mới nhưng cùng root cause cũ, cần:

1. Cập nhật root-cause ticket với path mới.
2. Đánh giá mức phơi lộ của path mới.
3. Thêm test hồi quy tương ứng.
4. Xem lại trạng thái “fixed” của root cause nếu path mới chứng minh bản sửa chưa bao phủ hết.

### 12.3. Các chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| `raw_alerts` | Tổng findings scanner xuất | Dễ biến động theo rule/tool |
| `candidate_groups` | Số nhóm đang chờ review | Chưa phải số root cause xác nhận |
| `confirmed_root_causes` | Nguyên nhân gốc đã kiểm chứng | Phản ánh khối lượng sửa gốc |
| `distinct_risk_paths` | Số path cần bảo toàn để test | Không nhất thiết bằng số ticket |
| `duplicate_report_instances` | Findings gộp vì thật sự cùng path | Phải có trace/evidence |
| `false_positives` | Alerts đã chứng minh không vi phạm mục tiêu rule | Không được trộn với duplicate |
| `inconclusive_paths` | Path thiếu bằng chứng | Không đánh PASS |
| `coverage_gaps` | Module/file/route không được kiểm chứng | Không suy từ 0 findings |
| `verified_paths_after_fix` | Path đã có kiểm thử hồi quy đạt | Cơ sở đóng ticket |

**Không dùng “tỷ lệ duplicate cao” làm KPI thành công độc lập.** Càng gộp mạnh càng có thể giảm số alert trên dashboard nhưng làm mất đường có rủi ro riêng; chất lượng phải được đánh giá bằng khả năng truy vết và kiểm thử hồi quy.

### 12.4. Mẫu dữ liệu root cause + paths

```yaml
rootCauseId: RC-SQL-001
weakness: CWE-89
fixLocus: ReportRepository.searchUnsafe
status: IN_PROGRESS
rawFindingRefs:
  - semgrep:A-01
  - codeql:A-02
  - codeql:A-03

paths:
  - id: P-SEARCH
    source: ReportController.search.q
    entrypoint: GET /reports/search
    access: ordinary-user
    sink: ReportRepository.searchUnsafe
    rawFindingRefs: [semgrep:A-01, codeql:A-02]
    duplicateReportsConfirmed: true
    verification: PENDING

  - id: P-EXPORT
    source: ReportController.export.filter
    entrypoint: POST /reports/export
    access: admin
    sink: ReportRepository.searchUnsafe
    rawFindingRefs: [codeql:A-03]
    duplicateReportsConfirmed: false
    verification: PENDING

closurePolicy: "All applicable paths tested after root-cause fix"
```

Lưu ý `duplicateReportsConfirmed: false` cho P-EXPORT **không nghĩa là false positive**: nó là một path riêng, có chung root cause nhưng không trùng hẳn với P-SEARCH.

## 13. Những sai lầm cần tránh

1. **“Cùng dòng mã thì chắc chắn duplicate.”** Sai nếu một sink nhận dữ liệu qua nhiều route, điều kiện và quyền khác nhau.
2. **“Hai công cụ báo thì chắc chắn là hai lỗ hổng.”** Sai nếu hai báo cáo mô tả cùng source→sink→path.
3. **“Khác CWE thì không liên quan.”** Một số quy tắc có thể phân loại khác nhau; cần đọc ý nghĩa thực tế của từng cảnh báo.
4. **“Một lần sửa chung nên chỉ cần một test.”** Không đủ nếu có nhiều đường vào hoặc chức năng chịu ảnh hưởng.
5. **“Có xác thực nên cảnh báo injection là false positive.”** Authentication giới hạn người gọi; không làm an toàn truy vấn ghép chuỗi đối với người được phép.
6. **“Không reproduce được qua ZAP nghĩa là trùng hoặc vô hại.”** Có thể ZAP thiếu quyền, request, dữ liệu hoặc đường truy cập.
7. **“Fingerprint giống nhau thì không cần xem trace.”** Fingerprint hỗ trợ tracking, không tự chứng minh equivalence bảo mật.
8. **“Sau khi gộp còn 1 ticket nghĩa là còn 1 path.”** Ticket và path là hai chiều dữ liệu khác nhau.
9. **“Không thấy alert ở lần scan mới nghĩa là fix thành công.”** Cần kiểm tra source coverage, rule, build và test hồi quy.
10. **“Bỏ qua generated code sẽ giảm duplicate mà không mất gì.”** Có thể mất entry point/model quan trọng; cần kiểm chứng ảnh hưởng.
11. **“False positive là duplicate.”** Hai trạng thái khác nhau: duplicate nói về quan hệ báo cáo; false positive nói về tính đúng của cáo buộc bảo mật.
12. **“Đường ít khả thi có thể xóa.”** Cần ghi giả định về profile, quyền và điều kiện; nhiều đường chỉ hiếm nhưng vẫn có thể xảy ra.

## 14. Bài tập thực hành

### Bài 1 — Phân loại bốn cảnh báo SQL

Cho danh sách minh họa:

```text
F1: Semgrep, GET /reports/search?q
    → ReportRepository.searchUnsafe → JdbcTemplate.queryForList
F2: CodeQL, GET /reports/search?q
    → ReportRepository.searchUnsafe → JdbcTemplate.queryForList
F3: CodeQL, POST /reports/export?filter (ADMIN)
    → ReportRepository.searchUnsafe → JdbcTemplate.queryForList
F4: Semgrep, GET /users?name
    → UserRepository.lookupUnsafe → JdbcTemplate.queryForList
```

**Câu hỏi:** Có bao nhiêu ứng viên root cause, bao nhiêu đường rủi ro? Có thể gộp F1–F4 thành một ticket vì cùng `queryForList` không?

**Đáp án định hướng:** F1/F2 có thể là duplicate của **cùng path**. F3 thuộc cùng root cause với F1/F2 nhưng là **path riêng** theo route/quyền. F4 có root cause tại một repository khác; không được gộp chỉ vì cùng API sink. Theo giả định, có ít nhất **hai root causes** và **ba paths** (P-SEARCH, P-EXPORT, P-USERS), cần xác minh cụ thể.

### Bài 2 — Một dòng, hai cách sửa

Hàm `buildQuery` có hai nhánh: `ORDER BY` nhận tên cột do người dùng chọn; `WHERE` nhận giá trị tìm kiếm. Scanner trỏ cả hai trace tới cùng lời gọi execute.

**Câu hỏi:** Có nên đóng cả hai nếu chỉ thay `WHERE` thành bind parameter?

**Đáp án định hướng:** Không. Tên cột động cần allowlist identifier hoặc query cố định; giá trị `WHERE` dùng bind parameter. Hai đường có yêu cầu sửa khác nhau; giữ cả hai cho tới khi được test.

### Bài 3 — Alert không có trace

Semgrep báo `subprocess.run(..., shell=True)` tại một dòng; CodeQL báo command injection ở cùng dòng với trace HTTP input.

**Câu hỏi:** Có thể khẳng định chúng là duplicate không?

**Đáp án định hướng:** Chưa đủ. Rule Semgrep có thể chỉ kiểm tra việc dùng shell, còn query CodeQL kiểm tra input không tin cậy; mục tiêu rule không hoàn toàn giống nhau. Có thể quản lý trong một root-cause ticket nếu phù hợp, nhưng phải ghi rõ hai loại bằng chứng và kiểm tra không bỏ sót chính sách dùng shell độc lập.

### Bài 4 — Chạy qua hai tenant

Một service gọi `findById(id)` cho tenant Alpha và Beta. Một alert báo BOLA từ `GET /api/orders/{id}`, alert khác từ `GET /api/admin/orders/{id}`.

**Yêu cầu:** Lập bảng entry point, role, tenant/owner, resource, kiểm soát quyền đang có và dữ liệu đầu ra. Quyết định có thể sửa chung repository/service không, nhưng giữ cả hai đường nếu chính sách/điều kiện khác nhau. Thiết kế test Alpha viewer, Beta viewer và tenant admin với fixture giả.

### Bài 5 — Dashboard sau dedup

Một lần scan có 24 raw alerts. Sau review, nhóm xác nhận 7 cảnh báo trùng cùng path, 3 false positives, 2 inconclusive và các phát hiện còn lại thuộc 5 root causes với nhiều path.

**Câu hỏi:** Có thể ghi “còn 5 lỗ hổng chắc chắn” không?

**Đáp án định hướng:** Không nên. Phải xem cách gộp, trạng thái xác minh từng path, nguồn dữ liệu các thống kê và tính độc lập của root causes. Có thể báo **5 nhóm root cause đang được theo dõi**, kèm số distinct paths, false positives và inconclusive; không suy “5 lỗ hổng có thể khai thác” nếu còn path chưa được xác minh.

### Bài 6 — Thiết kế quality gate

Viết quy trình CI tối thiểu: chạy Semgrep và CodeQL → kiểm tra scan scope → normalize findings → group candidates → review đường đi → sửa nguồn gốc → test mọi path → chạy lại. Nêu điều kiện không cho đóng ticket khi một path chưa được test và cách xử lý finding mới có fingerprint khác sau refactor.

## 15. Checklist cho mỗi lần gộp cảnh báo SAST

- [ ] Đã xác nhận cùng commit/build hoặc có cơ chế so sánh giữa phiên bản được kiểm chứng.
- [ ] Đã xác nhận các công cụ quét đúng source, không bỏ module/route quan trọng.
- [ ] Đã phân biệt rule pattern audit với rule taint/injection theo mục đích.
- [ ] Đã lưu nguyên raw alerts và liên kết đến nhóm; không xóa bằng chứng gốc.
- [ ] Đã chuẩn hóa repository path, vị trí code và tên method/sink phù hợp.
- [ ] Đã so sánh source, propagation, sink và điều kiện nhánh thay vì chỉ xem rule ID/dòng.
- [ ] Đã xem role, tenant, HTTP method, profile, feature flag và trust boundary.
- [ ] Đã phân biệt cùng root cause với trùng **cùng path**.
- [ ] Đã xác minh sanitizer và guard phù hợp với đúng loại rủi ro.
- [ ] Đã kiểm tra reachability; không coi “DAST chưa chạm” là “đường không khả thi”.
- [ ] Đã giữ path có impact hoặc cách sửa khác nhau như đơn vị kiểm chứng riêng.
- [ ] Có danh sách entry point/path và owner rõ trong root-cause ticket.
- [ ] Có positive và negative test cho quyền; kiểm tra response và side effect khi phù hợp.
- [ ] Khi sửa, đã chạy lại Semgrep/CodeQL và xác minh không giảm scan coverage.
- [ ] Đã test hồi quy **mọi path còn hiệu lực** trước khi đóng root cause.
- [ ] Đã phân loại duplicate, true positive, false positive, inconclusive và coverage gap tách biệt.
- [ ] Báo cáo CI/CD thể hiện raw alerts, unique root causes và distinct paths riêng.
- [ ] Không hạ severity bằng cách lấy trung bình các path hoặc ẩn path nguy cơ cao.

**Kết luận:** **Cảnh báo trùng lặp** là nhiều bản báo cáo về cùng một vấn đề và cùng ngữ cảnh đường đi; **đường đi có rủi ro riêng** là những cách nguồn dữ liệu tới thao tác nhạy cảm có điều kiện, quyền, điểm xử lý hoặc tác động cần xác minh độc lập. Một root cause có thể được sửa một lần nhưng cần nhiều bài test hồi quy. Việc giữ được cả **danh sách cảnh báo gốc – nguyên nhân gốc – các đường đi** giúp giảm nhiễu SAST mà không che mất lỗi thật, đồng thời tạo dữ liệu tốt cho triage và chất lượng CI/CD.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) — cấu trúc kết quả, pattern/taint rules và quản lý phát hiện.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow, path queries, truy vấn và phương thức đọc trace.
- [SARIF 2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — mô hình `runs`, `results`, `locations`, `codeFlows` và `partialFingerprints`.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — triage và xác minh điểm yếu dựa trên mã nguồn.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — quan sát hành vi runtime và xây thử nghiệm được phép.
- [OWASP API Security Top 10:2023 – Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — ví dụ rủi ro kiểm tra quyền theo đối tượng.

